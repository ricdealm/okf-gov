"""End-to-end verification of all 13 evaluation scenarios (S1-S13) and Hypotheses H1/H2."""

from __future__ import annotations

from pathlib import Path

from okf_gov.evaluation.benchmark import run_full_benchmark

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts"


def test_all_thirteen_scenarios_s1_to_s13() -> None:
    report = run_full_benchmark(
        ARTIFACTS_DIR,
        write_reports=False,
        prefer_live=False,
        scale_concepts=1000,
        scale_domains=10,
        scale_queries=100,
        include_scale_s11_s13=True,
    )
    assert report.total_scenarios == 13
    assert report.passed_scenarios == 13, [
        f"{s.scenario_id}: {s.details}" for s in report.scenarios if not s.passed
    ]
    assert report.h1_validated is True
    assert report.h2_validated is True
    assert report.mean_token_reduction_pct >= 50.0
    assert report.mean_point_in_time_latency_ms < 1000.0
    assert report.lossless_roundtrip_conformance_pct == 100.0
    assert len(report.ablation_matrix) == 8
