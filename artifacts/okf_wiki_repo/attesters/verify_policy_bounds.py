"""OKF v0.2 Attested Computation validator for policy and underwriting bounds."""

import json
import sys


def validate(payload: dict) -> tuple[bool, str]:
    params = payload.get("parameters") or {}
    if "min_liquidity_ratio" in params:
        ratio = float(params["min_liquidity_ratio"])
        if not (1.0 <= ratio <= 3.0):
            return False, f"min_liquidity_ratio={ratio} violates corporate bounds [1.0, 3.0]"
    if "max_credit_usd" in params:
        max_credit = float(params["max_credit_usd"])
        if max_credit <= 0 or max_credit > 5_000_000:
            return False, f"max_credit_usd={max_credit} exceeds policy ceiling 5,000,000"
    if "min_dscr" in params:
        dscr = float(params["min_dscr"])
        if dscr < 1.0:
            return False, f"min_dscr={dscr} below minimum safety threshold 1.0"
    return True, "All attested policy bounds verified"


if __name__ == "__main__":
    data = json.loads(sys.stdin.read() or "{}")
    ok, msg = validate(data)
    print(msg)
    sys.exit(0 if ok else 1)
