"""Two-Tier Portable Attested Computation: official cel-python (CEL default) + optional hermetic wasmtime."""

from __future__ import annotations

import math
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any

import celpy
from celpy import celtypes

from okf_gov.core.models import ConceptNode
from okf_gov.core.wasm_attester import ALLOWED_WASM_RUNTIMES, execute_wasm_attester

ALLOWED_CEL_RUNTIMES = {"cel"}
MAX_CEL_PROGRAM_CACHE = 256

_CEL_LOCK = threading.RLock()
_CEL_ENV: celpy.Environment | None = None
_CEL_PROGRAM_CACHE: OrderedDict[str, celpy.Runner] = OrderedDict()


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
    """Fail closed if any numeric parameter contains NaN or +/-Infinity."""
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
    """Normalize ints/floats consistently so mixed CEL comparisons (e.g. 250000 >= 250000.0) work smoothly."""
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


def _to_cel_activation(parameters: dict[str, Any]) -> dict[str, Any]:
    """Build CEL activation exposing both ``policy.<key>`` and top-level ``<key>`` bindings."""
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
    """Evaluate a Common Expression Language (CEL) boolean policy rule via official ``cel-python``."""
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
            return True, "All attested policy bounds verified by Common Expression Language (CEL)"
        return False, f"CEL policy constraint evaluated to false: {expr}"

    return (
        False,
        f"CEL attester must return a boolean value, got {type(result).__name__} (fail-closed)",
    )


def execute_cel_attester(node: ConceptNode) -> tuple[bool, str]:
    """Execute the default terminating CEL Attested Computation contract on ``node``."""
    contract = node.frontmatter.attester
    if contract is None:
        return True, "No attester contract configured"

    if contract.runtime.strip().lower() not in ALLOWED_CEL_RUNTIMES:
        return (
            False,
            f"Expected CEL runtime, got {contract.runtime!r}",
        )

    if not contract.expression or not contract.expression.strip():
        return False, "Mandatory CEL attester.expression is missing (fail-closed)"

    return evaluate_cel_expression(contract.expression, contract.parameters or {})


def execute_attester_contract(
    node: ConceptNode,
    bundle_dir: Path | None = None,
) -> tuple[bool, str]:
    """Unified Two-Tier Attested Computation dispatcher (CEL default + optional Wasmtime sandbox).

    - ``runtime == 'cel'``: evaluates declarative terminating CEL expression via ``cel-python``.
    - ``runtime in {'wasm32', 'wasm32-wasi'}``: executes hash-pinned ``.wasm`` inside hermetic ``wasmtime``.
    - Any other runtime (e.g., ``python3.11``, ``bash``) fails closed.
    """
    contract = node.frontmatter.attester
    if contract is None:
        return True, "No external attester contract required"

    rt = contract.runtime.strip().lower()
    if rt in ALLOWED_CEL_RUNTIMES:
        return execute_cel_attester(node)
    if rt in ALLOWED_WASM_RUNTIMES:
        return execute_wasm_attester(node, bundle_dir)

    allowed = sorted(ALLOWED_CEL_RUNTIMES | ALLOWED_WASM_RUNTIMES)
    return (
        False,
        f"Unsupported or non-hermetic attester runtime {contract.runtime!r}; "
        f"only {allowed} are permitted (OPA/Rego and SHACL reserved for future extensions)",
    )
