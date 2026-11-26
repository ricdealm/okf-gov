"""End-to-end verification of the OKF-Gov Alpha Four-Suite Empirical Evaluation Protocol (Table 3)."""

from __future__ import annotations

from pathlib import Path

from okf_gov.evaluation.benchmark import run_alpha_evaluation


def test_alpha_four_suite_evaluation_end_to_end_offline(tmp_path: Path) -> None:
    report = run_alpha_evaluation(
        tmp_path / "artifacts",
        num_concepts=50,
        num_queries=50,
        prefer_live=False,
        save_report=True,
    )
    assert report.concepts_count == 50
    assert report.queries_count == 50
    assert len(report.suites) == 4
    assert (tmp_path / "artifacts" / "benchmark_report.json").exists()
    assert (tmp_path / "artifacts" / "benchmark_report.md").exists()
    html_report = tmp_path / "artifacts" / "evaluation_report.html"
    assert html_report.exists()
    html_text = html_report.read_text(encoding="utf-8")
    assert "OKF-Gov Empirical Evaluation" in html_text
    assert "50 concepts" in html_text
    assert html_text.strip().endswith("</html>")

    by_id = {s.suite_id: s for s in report.suites}
    assert by_id["Suite 1"].passed is True
    assert by_id["Suite 2"].passed is True
    assert by_id["Suite 3"].passed is True
    assert by_id["Suite 4"].passed is True

    # Suite 2: sub-second local T_PiT & 100% OKF v0.2 backward compatibility
    assert by_id["Suite 2"].metrics["p95_pit_ms"] < 100.0
    assert by_id["Suite 2"].metrics["okf_v02_backward_compat_pct"] == 100.0

    # Suite 3: 100% fail-closed tamper rejection & historical audit preservation
    assert by_id["Suite 3"].metrics["fail_closed_rejection_pct"] == 100.0
    assert by_id["Suite 3"].metrics["historical_audit_preservation_pct"] == 100.0

    # Suite 4: 0 unauthorized substantive edits passing Tier A & 100% lossless round-trip
    assert by_id["Suite 4"].metrics["substantive_false_positives_tier_a"] == 0
    assert by_id["Suite 4"].metrics["lossless_roundtrip_pct"] == 100.0

    assert report.h1_validated is True
    assert report.h2_validated is True
