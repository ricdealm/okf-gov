"""Tests for language-agnostic date/number handling, DecisionProvider evaluation, and the pt-BR Newsletter benchmark."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from okf_gov.artifacts.builder import verify_okf_bundle_on_disk
from okf_gov.artifacts.bundle_planner import (
    infer_batch_date_order,
    infer_date_from_text,
    normalize_date_to_iso_utc,
)
from okf_gov.core.conformance import lint_okf_bundle
from okf_gov.core.profile import load_benchmark_profile
from okf_gov.evaluation.benchmark import run_alpha_evaluation
from okf_gov.evaluation.metrics import (
    canonicalize_numbers,
    check_facts_matched,
    compute_exact_match,
    is_abstention_answer,
    is_distractor_adopted,
)
from okf_gov.evaluation.profile_builder import evaluate_profile_statistical_readiness

REPO_ROOT = Path(__file__).resolve().parents[1]
PTBR_PROFILE_PATH = REPO_ROOT / "config" / "profiles" / "google_cloud_ai_newsletter_ptbr__v1.yaml"
PTBR_WIKI_DIR = (
    REPO_ROOT
    / "artifacts"
    / "profiles"
    / "google-cloud-ai-newsletter-ptbr__v1"
    / "okf_wiki_repo"
)


def test_infer_batch_date_order_and_numeric_separators() -> None:
    ptbr_files = [
        "novidades_google_ai_01-07-2026.md",
        "novidades_google_ai_04_10_2026.md",
        "novidades_google_ai_18-12-2026.md",
        "novidades_google_ai_21-11-2026.md",
    ]
    assert infer_batch_date_order(ptbr_files) == "dmy"
    iso_jul, _ = infer_date_from_text("novidades_google_ai_01-07-2026.md", date_order="dmy")
    iso_oct, _ = infer_date_from_text("novidades_google_ai_04_10_2026.md", date_order="dmy")
    iso_dec, _ = infer_date_from_text("novidades_google_ai_18-12-2026.md", date_order="dmy")
    assert iso_jul == "2026-07-01T00:00:00Z"
    assert iso_oct == "2026-10-04T00:00:00Z"
    assert iso_dec == "2026-12-18T00:00:00Z"

    us_files = ["release_07-01-2026.md", "release_12-18-2026.md"]
    assert infer_batch_date_order(us_files) == "mdy"
    assert normalize_date_to_iso_utc("12-18-2026", date_order="mdy") == "2026-12-18T00:00:00Z"
    assert infer_batch_date_order(["doc_01-02-2026.md", "doc_03-04-2026.md"]) is None


def test_locale_agnostic_structural_number_canonicalization() -> None:
    assert canonicalize_numbers("92,2%") == "92.2%"
    assert canonicalize_numbers("US$ 1,50") == "US$ 1.5"
    assert canonicalize_numbers("1.234,56") == "1234.56"
    assert canonicalize_numbers("1,234.56") == "1234.56"
    assert canonicalize_numbers("1.000.000") == "1000000"
    assert canonicalize_numbers("1,000,000") == "1000000"

    assert compute_exact_match(["92,2%", "US$ 1,50"], "Score reached 92.2% at US$1.50 per 1M.") == 1.0
    assert compute_exact_match(["1.000"], "Processed 1000 items.") == 1.0
    assert compute_exact_match(["1,000"], "Processed 1.000 items.") == 1.0
    assert compute_exact_match(["92,2%"], "Score reached 922%.") == 0.0
    assert compute_exact_match(["rejeição negativa"], "Rejeicao negativa confirmada.") == 1.0


def test_decision_provider_language_agnostic_refutation_abstention_and_entailment() -> None:
    # Refutation in Portuguese / Japanese / German without any hardcoded word lists!
    def _fake_refuted(_inp: str, _qs: dict, **_kw):
        return {"answers": {"adopted": {"type": "noul", "noul": 0.08}}}

    with patch("okf_gov.evaluation.metrics.evaluate_decisions", side_effect=_fake_refuted):
        assert is_distractor_adopted("US$ 15,00", "O boato de US$ 15,00 é falso.", prefer_live=True) is False

    # Distractor absent -> 0 RPCs
    with patch("okf_gov.evaluation.metrics.evaluate_decisions") as mock_dec:
        assert is_distractor_adopted("US$ 15,00", "O preço oficial é US$ 0,10.", prefer_live=True) is False
        mock_dec.assert_not_called()

    # Abstention flag True -> 0 RPCs
    with patch("okf_gov.evaluation.metrics.evaluate_decisions") as mock_dec:
        assert is_abstention_answer("Qualquer texto", abstained_flag=True, prefer_live=True) is True
        mock_dec.assert_not_called()

    # Abstention detected semantically in any language when flag is False
    def _fake_abstain(_inp: str, _qs: dict, **_kw):
        return {"answers": {"abstained": {"type": "noul", "noul": 0.92}}}

    with patch("okf_gov.evaluation.metrics.evaluate_decisions", side_effect=_fake_abstain):
        assert is_abstention_answer(
            "Não há registros oficiais verificados sobre Gemini 5 Quantum.",
            abstained_flag=False,
            prefer_live=True,
        ) is True

    # Open-text paraphrase entailment via batched DecisionProvider
    def _fake_entail(_inp: str, qs: dict, **_kw):
        return {"answers": {k: {"type": "noul", "noul": 0.87} for k in qs}}

    with patch("okf_gov.evaluation.metrics.evaluate_decisions", side_effect=_fake_entail):
        res = check_facts_matched(
            ["gemini-decision-2", "zero tokens de saída"],
            "O modelo gemini-decision-2 não gera nenhum token na resposta.",
            prefer_live=True,
            semantic_fallback=True,
        )
        assert res == [True, True]


def test_ptbr_newsletter_profile_bundle_and_offline_suites(tmp_path: Path) -> None:
    assert PTBR_PROFILE_PATH.exists()
    profile = load_benchmark_profile(PTBR_PROFILE_PATH)
    assert profile.language == "pt-BR"
    assert profile.use_default_injection_subset is False
    assert profile.allow_query_padding is False

    readiness = evaluate_profile_statistical_readiness(profile)
    assert readiness["tier"] == "preprint_grade"
    assert readiness["statistically_powered"] is True
    assert readiness["query_padding_enabled"] is False
    assert readiness["distinct_domains"] >= 5
    assert readiness["multiversion_concepts"] >= 4
    assert readiness["expired_concepts"] >= 1
    assert readiness["raw_genuine_queries"] >= 50

    ok, errs = verify_okf_bundle_on_disk(PTBR_WIKI_DIR, strict_working_tree=True)
    assert ok is True, f"Strict verification failed: {errs}"
    conf = lint_okf_bundle(PTBR_WIKI_DIR, strict_v03=True)
    assert conf.conformant is True, f"Strict OKF v0.3 lint failed: {conf.issues}"
    assert conf.v03_conformance_pct == 100.0
    assert len(conf.non_concept_files) == 0

    report = run_alpha_evaluation(
        tmp_path / "ptbr_eval",
        num_concepts=readiness["distinct_curated_concepts"],
        num_queries=readiness["raw_genuine_queries"],
        prefer_live=False,
        profile_path=PTBR_PROFILE_PATH,
        save_report=True,
    )
    by_id = {s.suite_id: s for s in report.suites}
    assert by_id["Suite 2"].passed is True
    assert by_id["Suite 3"].passed is True
    assert by_id["Suite 4"].passed is True
    assert by_id["Suite 3"].metrics["fail_closed_rejection_pct"] == 100.0
    assert by_id["Suite 4"].metrics["substantive_false_positives_tier_a"] == 0
    assert by_id["Suite 2"].metrics["okf_v03_conformance_pct"] == 100.0
    assert by_id["Suite 2"].metrics["okf_v02_backward_compat_pct"] == 100.0


def test_ptbr_newsletter_api_endpoints_and_dynamic_report_link() -> None:
    from fastapi.testclient import TestClient

    from okf_gov.api.app import create_app

    index_html = (REPO_ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert 'id="bench-report-html-link"' in index_html

    client = TestClient(create_app())
    pid = "google-cloud-ai-newsletter-ptbr__v1"

    bench_res = client.get("/api/benchmarks", params={"profile_id": pid})
    assert bench_res.status_code == 200, bench_res.text
    bench_json = bench_res.json()
    assert bench_json.get("profile_id") == pid

    walk_res = client.get("/api/benchmarks/walkthrough", params={"profile_id": pid})
    assert walk_res.status_code == 200, walk_res.text
    assert isinstance(walk_res.json(), dict)

    html_res = client.get("/api/report/html", params={"profile_id": pid})
    assert html_res.status_code == 200, html_res.text
    assert "text/html" in html_res.headers.get("content-type", "")
    assert pid in html_res.text

