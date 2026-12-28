"""Unit tests for v6.1.0 additions: JATA 4-layer audit, QueryAuditLogger, margin abstention, and reranker calibration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from okf_gov.agents.search_orchestrator.search_agent import SearchMode, run_search
from okf_gov.artifacts.builder import build_auxiliary_corpus, build_okf_wiki_alpha
from okf_gov.cli import main as cli_main
from okf_gov.core.config import LlmRuntimeConfig, OkfRepositoryConfig
from okf_gov.core.crypto import generate_ephemeral_keypair
from okf_gov.core.query_audit import QueryAuditLogger, verify_query_audit_log
from okf_gov.evaluation.benchmark import run_alpha_evaluation
from okf_gov.evaluation.reranker_calibration import (
    CalibrationSample,
    calibrate_reranker_thresholds,
    load_calibration_samples_from_audit_jsonl,
)
from okf_gov.routing.selective_router import (
    CandidateReranker,
    ThreeStageDeterministicRetriever,
)


def test_jata_4layer_audit_fields_exported(tmp_path: Path) -> None:
    run_alpha_evaluation(
        tmp_path,
        num_concepts=10,
        num_queries=10,
        prefer_live=False,
        save_report=True,
        save_per_query_audit=True,
    )
    audit_path = tmp_path / "per_query_audit.jsonl"
    lines = [ln for ln in audit_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert lines
    valid_layers = {
        None,
        "retrieval_miss",
        "governance_rejection",
        "admission_failure",
        "generation_error",
    }
    for ln in lines:
        rec = json.loads(ln)
        for key in (
            "expected_paths",
            "stage1_recall_hit",
            "stage2_valid_hit",
            "stage3_admitted_hit",
            "failure_layer",
        ):
            assert key in rec
        assert rec["failure_layer"] in valid_layers


def test_query_audit_config_defaults_disabled_and_margin_zero() -> None:
    repo_cfg = OkfRepositoryConfig()
    assert repo_cfg.query_audit.enabled is False
    assert repo_cfg.query_audit.audit_path == ".okf/query_audit.jsonl"
    assert repo_cfg.query_audit.signing_mode == "ed25519"

    llm_cfg = LlmRuntimeConfig()
    assert llm_cfg.decisions_tau_margin == 0.0
    assert llm_cfg.decision.tau_margin == 0.0
    assert llm_cfg.resolved_decisions_tau_margin == 0.0


def test_query_audit_logger_all_modes_and_tamper_detection(tmp_path: Path) -> None:
    # 1. Ed25519 mode + chain continuation across reopen
    priv, _pub, pub_mb = generate_ephemeral_keypair()
    ed_path = tmp_path / "ed_audit.jsonl"
    logger1 = QueryAuditLogger(
        ed_path,
        signing_mode="ed25519",
        ed25519_private_key=priv,
        signing_key_id="k-audit-1",
    )
    r1 = logger1.append(
        actor="user:alice",
        query="What is the minimum LCR?",
        mode="okf_gov",
        tau="2026-12-01T00:00:00Z",
        abstained=False,
        selected_segments=["liquidity/lcr.md"],
        prompt_tokens=420,
        latency_ms=12.4,
    )
    logger2 = QueryAuditLogger(
        ed_path,
        signing_mode="ed25519",
        ed25519_private_key=priv,
        signing_key_id="k-audit-1",
    )
    r2 = logger2.append(
        actor="user:bob",
        query="Unverified rumor?",
        mode="okf_gov",
        tau="2026-12-01T00:00:00Z",
        abstained=True,
        abstention_reason="Negative Rejection",
    )
    assert r2.prev_event_sha256 == r1.event_sha256
    ok, errs = verify_query_audit_log(ed_path, public_key_multibase=pub_mb)
    assert ok, errs

    # Tamper detection on Ed25519 log
    _, _, other_pub_mb = generate_ephemeral_keypair()
    ok_bad_key, _ = verify_query_audit_log(ed_path, public_key_multibase=other_pub_mb)
    assert not ok_bad_key

    tampered_path = tmp_path / "ed_tampered.jsonl"
    lines = ed_path.read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    first["actor"] = "user:mallory"
    tampered_path.write_text(json.dumps(first) + "\n" + lines[1] + "\n", encoding="utf-8")
    ok_tamp, tamp_errs = verify_query_audit_log(tampered_path, public_key_multibase=pub_mb)
    assert not ok_tamp and tamp_errs

    # 2. HMAC-SHA256 mode
    hmac_path = tmp_path / "hmac_audit.jsonl"
    h_logger = QueryAuditLogger(
        hmac_path,
        signing_mode="hmac_sha256",
        hmac_secret="test-secret-key-xyz",
    )
    h_logger.append(
        actor="svc:bot",
        query="Check policy",
        mode="okf_gov",
        tau="2026-12-01T00:00:00Z",
        abstained=False,
    )
    ok_h, h_errs = verify_query_audit_log(hmac_path, hmac_secret="test-secret-key-xyz")
    assert ok_h, h_errs
    ok_h_bad, _ = verify_query_audit_log(hmac_path, hmac_secret="wrong-secret")
    assert not ok_h_bad

    # 3. Hash-only mode
    ho_path = tmp_path / "hash_only.jsonl"
    ho_logger = QueryAuditLogger(ho_path, signing_mode="hash_only")
    ho_logger.append(
        actor="anon",
        query="Check hash only",
        mode="okf_gov",
        tau="2026-12-01T00:00:00Z",
        abstained=True,
    )
    ok_ho, ho_errs = verify_query_audit_log(ho_path)
    assert ok_ho, ho_errs


def test_run_search_optional_audit_logger(tmp_path: Path) -> None:
    bundle = build_okf_wiki_alpha(tmp_path / "repo", num_concepts=10)
    aux = build_auxiliary_corpus(tmp_path / "aux")
    audit_path = tmp_path / ".okf" / "query_audit.jsonl"
    q_logger = QueryAuditLogger(audit_path, signing_mode="hash_only")

    res = run_search(
        bundle,
        aux,
        query="What is the minimum LCR threshold?",
        mode=SearchMode.OKF_GOV,
        prefer_live=False,
        audit_logger=q_logger,
        actor="human:auditor",
    )
    assert res.mode == SearchMode.OKF_GOV
    assert audit_path.is_file()
    ok, errs = verify_query_audit_log(audit_path)
    assert ok, errs
    rec = json.loads(audit_path.read_text(encoding="utf-8").splitlines()[0])
    assert rec["actor"] == "human:auditor"
    assert rec["mode"] == "okf_gov"


class _BorderlineReranker(CandidateReranker):
    name = "mock_borderline"

    def score_batch(self, query: str, candidates: list[str]) -> list[float]:
        # Borderline top1=0.52, top2=0.50 (margin=0.02)
        if not candidates:
            return []
        out = [0.52] + [0.50] * (len(candidates) - 1)
        return out


def test_margin_abstention_parity_and_borderline_rejection(tmp_path: Path) -> None:
    bundle = build_okf_wiki_alpha(tmp_path / "repo", num_concepts=12)
    retriever = ThreeStageDeterministicRetriever(
        prefer_live=False,
        reranker=_BorderlineReranker(),
    )
    sample_query = "Specific metric threshold for entity"

    # Default tau_margin=0.0 keeps borderline top1=0.52 >= tau_rr=0.50 admitted
    res_default = retriever.route(
        bundle,
        sample_query,
        tau="2026-12-01T00:00:00Z",
        tau_rr=0.50,
        tau_margin=0.0,
        prefer_live=False,
    )
    assert res_default.abstained is False

    # tau_margin=0.08 rejects borderline top1=0.52, top2=0.50 (margin=0.02 < 0.08)
    res_margin = retriever.route(
        bundle,
        sample_query,
        tau="2026-12-01T00:00:00Z",
        tau_rr=0.50,
        tau_margin=0.08,
        prefer_live=False,
    )
    assert res_margin.abstained is True
    assert "AegisRAG margin gate" in (res_margin.abstention_reason or "")


def test_calibrate_reranker_thresholds_and_cli(tmp_path: Path, capsys: Any) -> None:
    samples = [
        CalibrationSample("q1", top1_score=0.90, top2_score=0.40, should_abstain=False),
        CalibrationSample("q2", top1_score=0.82, top2_score=0.35, should_abstain=False),
        CalibrationSample("q3", top1_score=0.60, top2_score=0.42, should_abstain=False),
        CalibrationSample("n1", top1_score=0.53, top2_score=0.51, should_abstain=True, category="negative_rejection"),
        CalibrationSample("n2", top1_score=0.38, top2_score=0.35, should_abstain=True, category="negative_rejection"),
    ]
    res = calibrate_reranker_thresholds(
        samples,
        hallucination_penalty=2.0,
        abstention_penalty=1.0,
    )
    assert res["best_cost"] == 0.0
    assert res["negative_rejection_rate"] == 1.0
    assert res["answerable_retention_rate"] == 1.0

    # End-to-end CLI smoke check over a real exported per_query_audit.jsonl
    report = run_alpha_evaluation(
        tmp_path,
        num_concepts=10,
        num_queries=10,
        prefer_live=False,
        save_report=True,
        save_per_query_audit=True,
    )
    audit_path = tmp_path / "per_query_audit.jsonl"
    loaded = load_calibration_samples_from_audit_jsonl(audit_path, mode="okf_gov")
    assert len(loaded) == report.queries_count

    rc = cli_main(
        [
            "calibrate-reranker",
            "--audit-jsonl",
            str(audit_path),
            "--mode",
            "okf_gov",
        ]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert "best_tau_rr" in out and "best_tau_margin" in out
    assert out["total_samples"] == report.queries_count
