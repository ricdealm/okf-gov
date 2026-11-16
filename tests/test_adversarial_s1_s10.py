"""End-to-end verification of all 10 adversarial testbed scenarios (S1–S10) and H1/H2."""

from __future__ import annotations

from pathlib import Path

from okf_gov.evaluation.benchmark import run_full_benchmark

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts"


def test_all_ten_adversarial_scenarios_s1_to_s10() -> None:
    report = run_full_benchmark(ARTIFACTS_DIR, write_reports=False)
    assert report.total_scenarios == 10
    assert report.passed_scenarios == 10, [
        f"{s.scenario_id}: {s.details}" for s in report.scenarios if not s.passed
    ]
    assert report.h1_validated is True
    assert report.h2_validated is True
    assert report.mean_token_reduction_pct >= 50.0
    assert report.mean_point_in_time_latency_ms < 1000.0
    assert report.lossless_roundtrip_conformance_pct == 100.0
