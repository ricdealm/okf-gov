"""Native OKF v0.2 Declarative Attested Computation: Common Expression Language (CEL) & JSON/YAML Schema."""

from __future__ import annotations

import math
import re
import threading
from collections import OrderedDict
from typing import Any

import celpy
from celpy import celtypes

from okf_gov.core.models import ConceptNode

ALLOWED_CEL_RUNTIMES = {"cel"}
ALLOWED_SCHEMA_RUNTIMES = {"json-schema", "yaml-schema"}
MAX_CEL_PROGRAM_CACHE = 256

_CEL_LOCK = threading.RLock()
_CEL_ENV: celpy.Environment | None = None
_CEL_PROGRAM_CACHE: OrderedDict[str, celpy.Runner] = OrderedDict()

_BULLET_KV_RE = re.compile(r"^\s*[-*+]\s+\*\*([^*:]+):?\*\*:?\s*(.+)$")
_NUMBER_RE = re.compile(r"-?\d+(?:,\d{3})*(?:\.\d+)?")


def _get_cel_env() -> celpy.Environment:
    global _CEL_ENV
    with _CEL_LOCK:
        if _CEL_ENV is None:
            _CEL_ENV = celpy.Environment()
        return _CEL_ENV


def _get_or_compile_cel(expression: str) -> celpy.Runner:
    env = _get_cel_env()
    with _CEL_LOCK:
        cached = _CEL_PROGRAM_CACHE.get(expression)
        if cached is not None:
            _CEL_PROGRAM_CACHE.move_to_end(expression)
            return cached
        ast = env.compile(expression)
        runner = env.program(ast)
        _CEL_PROGRAM_CACHE[expression] = runner
        while len(_CEL_PROGRAM_CACHE) > MAX_CEL_PROGRAM_CACHE:
            _CEL_PROGRAM_CACHE.popitem(last=False)
        return runner


def _validate_finite_values(obj: Any, path: str = "parameters") -> str | None:
    if isinstance(obj, bool):
        return None
    if isinstance(obj, float):
        if not math.isfinite(obj):
            return f"Non-finite float value {obj!r} at {path} rejected (fail-closed)"
        return None
    if isinstance(obj, dict):
        for k, v in obj.items():
            err = _validate_finite_values(v, f"{path}.{k}")
            if err:
                return err
    elif isinstance(obj, (list, tuple)):
        for idx, item in enumerate(obj):
            err = _validate_finite_values(item, f"{path}[{idx}]")
            if err:
                return err
    return None


def _normalize_numeric_for_cel(obj: Any) -> Any:
    if isinstance(obj, bool) or obj is None or isinstance(obj, str):
        return obj
    if isinstance(obj, int):
        return float(obj)
    if isinstance(obj, float):
        return obj
    if isinstance(obj, dict):
        return {str(k): _normalize_numeric_for_cel(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_normalize_numeric_for_cel(v) for v in obj]
    return obj


def _slugify_key(label: str) -> str:
    cleaned = re.sub(r"\([^)]*\)", "", label).strip().lower()
    return re.sub(r"[^a-z0-9]+", "_", cleaned).strip("_")


def extract_body_policy_parameters(node: ConceptNode) -> dict[str, Any]:
    """Deterministically extract structured key-value policy fields from a concept Markdown body.

    Enables concise OKF v0.2 Appendix A.2 concepts (where ``attester.expression`` references
    ``policy.min_liquidity_ratio`` without repeating ``attester.parameters`` in YAML).
    """
    params: dict[str, Any] = {}
    for line in node.body.splitlines():
        m = _BULLET_KV_RE.match(line)
        if not m:
            continue
        raw_key = m.group(1).strip().rstrip(":")
        raw_val = m.group(2).strip().replace("`", "")
        slug = _slugify_key(raw_key)
        if not slug:
            continue

        nums = _NUMBER_RE.findall(raw_val)
        if len(nums) == 1:
            num_val = float(nums[0].replace(",", ""))
            params[slug] = num_val
            # Common deterministic short-prefix alias (minimum_ -> min_, maximum_ -> max_)
            if slug.startswith("minimum_"):
                params["min_" + slug.removeprefix("minimum_")] = num_val
            elif slug.startswith("maximum_"):
                params["max_" + slug.removeprefix("maximum_")] = num_val
        elif len(nums) >= 2:
            lo = float(nums[0].replace(",", ""))
            hi = float(nums[1].replace(",", ""))
            params[f"min_{slug}"] = lo
            params[f"max_{slug}"] = hi
            params[slug] = raw_val
        else:
            params[slug] = raw_val
    return params


def _to_cel_activation(parameters: dict[str, Any]) -> dict[str, Any]:
    normalized = _normalize_numeric_for_cel(parameters)
    policy_map = celpy.json_to_cel(normalized)
    activation: dict[str, Any] = {"policy": policy_map}
    for k, v in normalized.items():
        if k != "policy":
            activation[k] = celpy.json_to_cel(v)
    return activation


def evaluate_cel_expression(
    expression: str,
    parameters: dict[str, Any],
) -> tuple[bool, str]:
    """Evaluate a Common Expression Language (CEL) boolean policy rule via ``cel-python``."""
    expr = (expression or "").strip()
    if not expr:
        return False, "CEL attester expression is empty (fail-closed)"

    finite_err = _validate_finite_values(parameters)
    if finite_err is not None:
        return False, finite_err

    try:
        runner = _get_or_compile_cel(expr)
        activation = _to_cel_activation(parameters)
        result = runner.evaluate(activation)
    except Exception as exc:
        return False, f"CEL evaluation error (fail-closed): {exc}"

    if isinstance(result, (celtypes.BoolType, bool)):
        if bool(result):
            return True, "Declarative CEL policy bounds verified"
        return False, f"CEL policy constraint evaluated to false: {expr}"

    return (
        False,
        f"CEL attester must return a boolean value, got {type(result).__name__} (fail-closed)",
    )


def evaluate_declarative_schema(
    node: ConceptNode,
    schema_rules: dict[str, Any],
    parameters: dict[str, Any],
) -> tuple[bool, str]:
    """Evaluate lightweight deterministic JSON/YAML Schema checks over frontmatter and parameters."""
    if not isinstance(schema_rules, dict) or not schema_rules:
        return False, "Declarative schema attester is missing 'schema' rules (fail-closed)"

    fm_data = node.frontmatter.model_dump(mode="json", exclude_none=True)
    merged = {**fm_data, **parameters}

    required_fields = schema_rules.get("required", [])
    for field in required_fields:
        if field not in merged or merged[field] in (None, ""):
            return False, f"Schema attester failed: missing required field {field!r}"

    properties = schema_rules.get("properties", {})
    for prop, rule in properties.items():
        if prop not in merged:
            continue
        val = merged[prop]
        if isinstance(rule, dict):
            if "minimum" in rule and isinstance(val, (int, float)) and val < rule["minimum"]:
                return False, f"Schema attester failed: {prop}={val} < minimum {rule['minimum']}"
            if "maximum" in rule and isinstance(val, (int, float)) and val > rule["maximum"]:
                return False, f"Schema attester failed: {prop}={val} > maximum {rule['maximum']}"
            if "enum" in rule and val not in rule["enum"]:
                return False, f"Schema attester failed: {prop}={val!r} not in {rule['enum']}"

    return True, "Declarative JSON/YAML Schema bounds verified"


def execute_attester_contract(node: ConceptNode) -> tuple[bool, str]:
    """Execute native OKF v0.2 declarative Attested Computation (``cel`` or ``json-schema``/``yaml-schema``).

    Any non-declarative or arbitrary-code runtime fails closed (OPA/Rego, SHACL, and Wasm are
    explicitly scoped as Future Work in Section 6.3).
    """
    contract = node.frontmatter.attester
    if contract is None:
        return True, "No declarative attester contract configured"

    rt = contract.runtime.strip().lower()
    extracted = extract_body_policy_parameters(node)
    merged_params = {**extracted, **(contract.parameters or {})}

    if rt in ALLOWED_CEL_RUNTIMES:
        if not contract.expression or not contract.expression.strip():
            return False, "Mandatory CEL attester.expression is missing (fail-closed)"
        return evaluate_cel_expression(contract.expression, merged_params)

    if rt in ALLOWED_SCHEMA_RUNTIMES:
        return evaluate_declarative_schema(node, contract.schema_rules or {}, merged_params)

    allowed = sorted(ALLOWED_CEL_RUNTIMES | ALLOWED_SCHEMA_RUNTIMES)
    return (
        False,
        f"Unsupported attester runtime {contract.runtime!r} in Alpha base profile; "
        f"only declarative runtimes {allowed} are permitted (fail-closed)",
    )
