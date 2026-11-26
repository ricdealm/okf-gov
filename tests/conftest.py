"""Pytest hooks that automatically update artifacts/pytest_report.json and artifacts/evaluation_report.html.

Every pytest invocation records exact pass/fail/skip outcomes and refreshes the
HTML evaluation report while preserving the latest benchmark metrics in
artifacts/benchmark_report.json. Set OKF_GOV_SKIP_HTML_REPORT=1 to disable.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from okf_gov.evaluation.html_report import write_evaluation_html_report

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_ARTIFACTS_DIR = _PROJECT_ROOT / "artifacts"

_SESSION_STATE: dict[str, Any] = {
    "started_at": 0.0,
    "tests": {},
}


def pytest_sessionstart(session: pytest.Session) -> None:
    _SESSION_STATE["started_at"] = time.perf_counter()
    _SESSION_STATE["tests"] = {}


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[Any]):
    outcome = yield
    rep = outcome.get_result()
    tests: dict[str, dict[str, Any]] = _SESSION_STATE["tests"]
    existing = tests.get(item.nodeid)

    # Record setup skips/errors, main call results, and teardown errors
    if rep.when == "call":
        detail = ""
        if rep.failed and getattr(rep, "longreprtext", ""):
            detail = rep.longreprtext.splitlines()[-1][:240]
        elif rep.skipped and isinstance(rep.longrepr, tuple) and len(rep.longrepr) >= 3:
            detail = str(rep.longrepr[2])[:240]
        tests[item.nodeid] = {
            "nodeid": item.nodeid,
            "outcome": rep.outcome,
            "duration_s": round(float(rep.duration), 4),
            "detail": detail,
        }
    elif rep.when == "setup" and rep.outcome in ("skipped", "failed"):
        detail = ""
        if rep.skipped and isinstance(rep.longrepr, tuple) and len(rep.longrepr) >= 3:
            detail = str(rep.longrepr[2])[:240]
        elif rep.failed and getattr(rep, "longreprtext", ""):
            detail = rep.longreprtext.splitlines()[-1][:240]
        tests[item.nodeid] = {
            "nodeid": item.nodeid,
            "outcome": "error" if rep.failed else "skipped",
            "duration_s": round(float(rep.duration), 4),
            "detail": detail,
        }
    elif rep.when == "teardown" and rep.failed and existing is not None:
        existing["outcome"] = "error"
        if getattr(rep, "longreprtext", ""):
            existing["detail"] = rep.longreprtext.splitlines()[-1][:240]


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if os.getenv("OKF_GOV_SKIP_HTML_REPORT", "").strip() in ("1", "true", "yes"):
        return

    duration_s = round(max(0.0, time.perf_counter() - float(_SESSION_STATE["started_at"])), 3)
    records = list(_SESSION_STATE["tests"].values())

    passed = sum(1 for r in records if r["outcome"] == "passed")
    failed = sum(1 for r in records if r["outcome"] == "failed")
    skipped = sum(1 for r in records if r["outcome"] == "skipped")
    errors = sum(1 for r in records if r["outcome"] == "error")

    invoked_args = "pytest " + " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "pytest"
    pytest_payload = {
        "executed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "exit_status": int(exitstatus),
        "duration_s": duration_s,
        "args": invoked_args.strip(),
        "total": len(records),
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "errors": errors,
        "tests": records,
    }

    _ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    (_ARTIFACTS_DIR / "pytest_report.json").write_text(
        json.dumps(pytest_payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    write_evaluation_html_report(_ARTIFACTS_DIR, pytest_data=pytest_payload)
