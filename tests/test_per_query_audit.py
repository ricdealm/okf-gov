"""Unit tests for per_query_audit.jsonl export and A/B-aware Stage 3 DecisionsApiReranker."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from okf_gov.evaluation.benchmark import run_alpha_evaluation
from okf_gov.routing import selective_router as sr


REQUIRED_AUDIT_KEYS = {
    "query_idx",
    "query_id",
    "mode",
    "category",
    "tau",
    "query",
    "expected_facts",
    "matched_facts",
    "missing_facts",
    "forbidden_distractors",
    "adopted_distractors",
    "abstained",
    "abstention_reason",
    "selected_segments",
    "rejected_segments",
    "top_reranker_scores",
    "query_intent",
    "seeks_external_perspectives",
    "em",
    "f1",
    "prompt_tokens",
    "e2e_ms",
    "answer_excerpt",
}


def test_per_query_audit_jsonl_written_and_consistent(tmp_path: Path) -> None:
    report = run_alpha_evaluation(
        tmp_path,
        num_concepts=10,
        num_queries=10,
        prefer_live=False,
        save_report=True,
        save_per_query_audit=True,
    )
    audit_path = tmp_path / "per_query_audit.jsonl"
    assert audit_path.exists(), "Expected per_query_audit.jsonl to be created"

    lines = [ln for ln in audit_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    expected_count = len(report.baselines_evaluated) * report.queries_count
    assert len(lines) == expected_count

    for ln in lines:
        rec = json.loads(ln)
        missing_keys = REQUIRED_AUDIT_KEYS - set(rec.keys())
        assert not missing_keys, f"Missing audit keys: {missing_keys}"
        assert rec["mode"] in report.baselines_evaluated
        assert isinstance(rec["top_reranker_scores"], list)
        if rec["em"] == 1.0 and rec["category"] != "negative_rejection":
            assert rec["missing_facts"] == []
            assert rec["adopted_distractors"] == []


def test_per_query_audit_jsonl_can_be_disabled(tmp_path: Path) -> None:
    run_alpha_evaluation(
        tmp_path,
        num_concepts=10,
        num_queries=10,
        prefer_live=False,
        save_report=True,
        save_per_query_audit=False,
    )
    assert not (tmp_path / "per_query_audit.jsonl").exists()


def test_decisions_reranker_adds_ab_instruction_only_when_external_perspectives_requested(
    monkeypatch: Any,
) -> None:
    captured: list[tuple[str, dict[str, dict[str, Any]]]] = []

    def _fake_eval(
        input_text: str,
        questions: dict[str, dict[str, Any]],
        *,
        model_name: str | None = None,
    ) -> dict[str, Any]:
        captured.append((input_text, questions))
        return {"answers": {"cand_0_rel": {"score": 3.0}}}

    monkeypatch.setattr(sr, "evaluate_decisions", _fake_eval)

    # Case 1: seeks_external_perspectives=True
    plan_ext = sr.QueryPlan(
        intent="disentanglement",
        seeks_external_perspectives=True,
    )
    rr_ext = sr.DecisionsApiReranker(query_plan=plan_ext)
    scores_ext = rr_ext.score_batch(
        "Official GA4 schema plus community critiques",
        ["Title: GA4 Events\nOfficial BigQuery schema description."],
    )
    assert scores_ext == [1.0]
    text_ext, qs_ext = captured[-1]
    assert "seeks_external_perspectives=True" in text_ext
    instr_ext = qs_ext["cand_0_rel"]["instructions"]
    assert "separate compartment" in instr_ext
    assert "official/canonical part of QUERY" in instr_ext

    # Case 2: seeks_external_perspectives=False
    plan_canon = sr.QueryPlan(
        intent="factual_specific",
        seeks_external_perspectives=False,
    )
    rr_canon = sr.DecisionsApiReranker(query_plan=plan_canon)
    scores_canon = rr_canon.score_batch(
        "Official GA4 schema",
        ["Title: GA4 Events\nOfficial BigQuery schema description."],
    )
    assert scores_canon == [1.0]
    text_canon, qs_canon = captured[-1]
    assert "seeks_external_perspectives=False" in text_canon
    instr_canon = qs_canon["cand_0_rel"]["instructions"]
    assert "separate compartment" not in instr_canon
