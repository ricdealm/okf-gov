"""Hermetic WebAssembly (wasmtime) runtime for OKF v0.2 Attested Computation validators."""

from __future__ import annotations

import hashlib
import math
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any

import wasmtime

from okf_gov.core.models import ConceptNode
from okf_gov.core.security import PathConfinementError, validate_safe_attester_path

ALLOWED_WASM_RUNTIMES = {"wasm32", "wasm32-wasi"}
DEFAULT_FUEL_LIMIT = 100_000
MAX_LINEAR_MEMORY_BYTES = 1_048_576  # 1 MiB strict sandbox cap
MAX_CACHED_MODULES = 64

ATTESTER_WAT_SOURCE = """(module
  ;; OKF-Gov v0.2 Hermetic WebAssembly Policy Bounds Validator (wasm32-wasi)
  ;; Pure zero-import sandbox: no filesystem, no network, no environment variables, NaN-safe bounds.
  ;; Return codes:
  ;;   0 = All attested policy bounds verified
  ;;   1 = min_liquidity_ratio violates corporate bounds [1.0, 3.0]
  ;;   2 = max_credit_usd violates policy ceiling (0.0, 5_000_000.0]
  ;;   3 = min_dscr below minimum safety threshold 1.0
  (func (export "validate_bounds")
    (param $has_liq i32) (param $min_liq f64)
    (param $has_credit i32) (param $max_credit f64)
    (param $has_dscr i32) (param $min_dscr f64)
    (result i32)

    ;; Check 1: if has_liq != 0, require 1.0 <= min_liq <= 3.0 (rejects NaN/Inf fail-closed)
    (if (local.get $has_liq)
      (then
        (if (i32.eqz
              (i32.and
                (f64.ge (local.get $min_liq) (f64.const 1.0))
                (f64.le (local.get $min_liq) (f64.const 3.0))))
          (then (return (i32.const 1)))
        )
      )
    )

    ;; Check 2: if has_credit != 0, require 0.0 < max_credit <= 5_000_000.0 (rejects NaN/Inf)
    (if (local.get $has_credit)
      (then
        (if (i32.eqz
              (i32.and
                (f64.gt (local.get $max_credit) (f64.const 0.0))
                (f64.le (local.get $max_credit) (f64.const 5000000.0))))
          (then (return (i32.const 2)))
        )
      )
    )

    ;; Check 3: if has_dscr != 0, require min_dscr >= 1.0 (rejects NaN)
    (if (local.get $has_dscr)
      (then
        (if (i32.eqz (f64.ge (local.get $min_dscr) (f64.const 1.0)))
          (then (return (i32.const 3)))
        )
      )
    )

    (i32.const 0)
  )
)
"""

_ENGINE_LOCK = threading.RLock()
_SHARED_ENGINE: wasmtime.Engine | None = None
_MODULE_CACHE: OrderedDict[str, wasmtime.Module] = OrderedDict()


def _get_engine() -> wasmtime.Engine:
    global _SHARED_ENGINE
    with _ENGINE_LOCK:
        if _SHARED_ENGINE is None:
            cfg = wasmtime.Config()
            cfg.consume_fuel = True
            _SHARED_ENGINE = wasmtime.Engine(cfg)
        return _SHARED_ENGINE


def compile_policy_bounds_wasm(wat_source: str = ATTESTER_WAT_SOURCE) -> tuple[bytes, str]:
    """Deterministically assemble WAT source into a binary ``.wasm`` module and return ``(bytes, sha256)``."""
    wasm_bytes = bytes(wasmtime.wat2wasm(wat_source))
    digest = hashlib.sha256(wasm_bytes).hexdigest()
    return wasm_bytes, digest


def _get_or_compile_module(wasm_bytes: bytes, sha256_hex: str) -> wasmtime.Module:
    engine = _get_engine()
    with _ENGINE_LOCK:
        cached = _MODULE_CACHE.get(sha256_hex)
        if cached is not None:
            _MODULE_CACHE.move_to_end(sha256_hex)
            return cached
        module = wasmtime.Module(engine, wasm_bytes)
        if module.imports:
            raise PermissionError(
                f"Hermetic Wasm sandbox rejects modules requesting host imports: {[i.name for i in module.imports]}"
            )
        _MODULE_CACHE[sha256_hex] = module
        while len(_MODULE_CACHE) > MAX_CACHED_MODULES:
            _MODULE_CACHE.popitem(last=False)
        return module


def _coerce_finite_float(val: Any) -> tuple[bool, float]:
    try:
        f = float(val)
    except (TypeError, ValueError):
        return False, float("nan")
    if not math.isfinite(f):
        return False, float("nan")
    return True, f


def execute_wasm_attester(
    node: ConceptNode,
    bundle_dir: Path | None,
    *,
    fuel_limit: int = DEFAULT_FUEL_LIMIT,
) -> tuple[bool, str]:
    """Execute hash-pinned WebAssembly Attested Computation with zero host capabilities.

    Enforces fail-closed invariants:
    1. ``attester.runtime`` must be in ``ALLOWED_WASM_RUNTIMES`` (rejects Python/shell runtimes).
    2. ``attester.computation`` must resolve inside ``<bundle_dir>/attesters/*.wasm``.
    3. ``attester.computation_sha256`` is MANDATORY (never optional).
    4. Reads binary bytes ONCE into memory, validates SHA-256 (zero TOCTOU), and executes in a
       zero-import, fuel-metered, 1 MiB memory-capped ``wasmtime.Store``.
    """
    contract = node.frontmatter.attester
    if contract is None or bundle_dir is None:
        return True, "No external attester module required"

    if contract.runtime.strip().lower() not in ALLOWED_WASM_RUNTIMES:
        return (
            False,
            f"Unsupported or non-hermetic attester runtime {contract.runtime!r}; "
            f"only {sorted(ALLOWED_WASM_RUNTIMES)} allowed",
        )

    if not contract.computation_sha256 or len(contract.computation_sha256) != 64:
        return (
            False,
            "Mandatory attester.computation_sha256 pin is missing or malformed (fail-closed)",
        )

    if not contract.computation:
        return (
            False,
            "Mandatory attester.computation binary path is missing (fail-closed)",
        )

    try:
        wasm_path = validate_safe_attester_path(contract.computation, bundle_dir)
    except PathConfinementError as exc:
        return False, str(exc)

    if not wasm_path.exists():
        return False, f"Attested WebAssembly module missing: {contract.computation}"

    # Single atomic read into RAM eliminates TOCTOU between SHA-256 verification and compilation
    wasm_bytes = wasm_path.read_bytes()
    actual_sha256 = hashlib.sha256(wasm_bytes).hexdigest()
    if actual_sha256 != contract.computation_sha256:
        return (
            False,
            f"Attester computation_sha256 mismatch: expected {contract.computation_sha256}, got {actual_sha256}",
        )

    try:
        module = _get_or_compile_module(wasm_bytes, actual_sha256)
        engine = _get_engine()
        store = wasmtime.Store(engine)
        store.set_fuel(fuel_limit)
        store.set_limits(
            memory_size=MAX_LINEAR_MEMORY_BYTES,
            table_elements=64,
            instances=1,
            tables=1,
            memories=1,
        )
        instance = wasmtime.Instance(store, module, [])
        exports = instance.exports(store)
        validate_fn = exports.get("validate_bounds")
        if validate_fn is None:
            return False, "WebAssembly attester missing required export 'validate_bounds'"

        params = contract.parameters or {}
        has_liq = 1 if "min_liquidity_ratio" in params else 0
        ok_liq, min_liq = (
            _coerce_finite_float(params["min_liquidity_ratio"]) if has_liq else (True, 0.0)
        )
        if has_liq and not ok_liq:
            return False, f"min_liquidity_ratio={params['min_liquidity_ratio']!r} is not a finite number"

        has_credit = 1 if "max_credit_usd" in params else 0
        ok_credit, max_credit = (
            _coerce_finite_float(params["max_credit_usd"]) if has_credit else (True, 0.0)
        )
        if has_credit and not ok_credit:
            return False, f"max_credit_usd={params['max_credit_usd']!r} is not a finite number"

        has_dscr = 1 if "min_dscr" in params else 0
        ok_dscr, min_dscr = (
            _coerce_finite_float(params["min_dscr"]) if has_dscr else (True, 0.0)
        )
        if has_dscr and not ok_dscr:
            return False, f"min_dscr={params['min_dscr']!r} is not a finite number"

        rc = int(validate_fn(store, has_liq, min_liq, has_credit, max_credit, has_dscr, min_dscr))
    except (wasmtime.WasmtimeError, PermissionError, ValueError) as exc:
        return False, f"WebAssembly sandbox execution trapped or rejected: {exc}"

    if rc == 0:
        return True, "All attested policy bounds verified in hermetic WebAssembly sandbox"
    if rc == 1:
        return False, f"min_liquidity_ratio={min_liq} violates corporate bounds [1.0, 3.0]"
    if rc == 2:
        return False, f"max_credit_usd={max_credit} exceeds policy ceiling (0, 5,000,000]"
    if rc == 3:
        return False, f"min_dscr={min_dscr} below minimum safety threshold 1.0"
    return False, f"WebAssembly attester returned non-zero error code {rc}"
