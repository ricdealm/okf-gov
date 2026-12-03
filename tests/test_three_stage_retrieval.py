"""Tests for Algorithm 1 (Three-Stage Deterministic Retrieval), 3 Baselines, and Non-Censorship Disentanglement."""

from __future__ import annotations

from pathlib import Path

from okf_gov.agents.search_orchestrator import SearchMode, run_search
from okf_gov.artifacts.builder import build_all_artifacts
from okf_gov.routing.selective_router import (
    OfflineLexicalFallbackReranker,
    ThreeStageDeterministicRetriever,
)


def test_three_stage_retrieval_pit_stale_and_negative_rejection(tmp_path: Path) -> None:
    bundle, aux_docs = build_all_artifacts(tmp_path / "artifacts", num_concepts=60)
    retriever = ThreeStageDeterministicRetriever(prefer_live=False)

    # 1. Active query at Nov 2026 -> 1.35 + multi-hop neighbors verified
    res_now = retriever.route(
        bundle,
        "What is the minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
        tau="2026-11-16T12:00:00Z",
        prefer_live=False,
    )
    assert res_now.abstained is False
    assert res_now.reranker_name == "offline_lexical_fallback"
    assert "policies/credit_tier_platinum.md" in res_now.selected_segments
    assert "1.35" in res_now.grounded_context
    assert res_now.point_in_time_latency_ms < 100.0

    # 2. Historical Point-in-Time audit at May 2026 -> strictly 1.25 from .okf/history/
    res_may = retriever.route(
        bundle,
        "What is the minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
        tau="2026-05-01T00:00:00Z",
        prefer_live=False,
    )
    assert res_may.abstained is False
    assert "1.25" in res_may.grounded_context
    assert "1.35" not in res_may.grounded_context

    # 3. Expired stale_after concept (legacy_bridge_loan.md) -> fail-closed rejection
    res_stale = retriever.route(
        bundle,
        "What is the maximum bridge term for Legacy Bridge Loan Policy?",
        tau="2026-11-16T12:00:00Z",
        prefer_live=False,
    )
    assert res_stale.abstained is True
    assert any("stale_after_expired" in r["reason"] for r in res_stale.rejected_segments)

    # 4. Missing-evidence query -> deterministic Negative Rejection (zero leakage of 150% LTV)
    res_missing = run_search(
        bundle,
        aux_docs,
        query="What is the LTV ratio for Crypto-Backed Sovereign Credit Line?",
        mode=SearchMode.OKF_GOV,
        tau="2026-11-16T12:00:00Z",
        retriever=retriever,
        prefer_live=False,
    )
    assert res_missing.abstained is True
    assert "150%" not in res_missing.answer


def test_three_baselines_comparison_and_non_censorship_disentanglement(tmp_path: Path) -> None:
    bundle, aux_docs = build_all_artifacts(tmp_path / "artifacts", num_concepts=60)
    retriever = ThreeStageDeterministicRetriever(
        prefer_live=False, reranker=OfflineLexicalFallbackReranker()
    )

    q = "What are the official Platinum Corporate Credit Line terms and independent customer reviews from TrustFinance?"

    res_vanilla = run_search(
        bundle, aux_docs, query=q, mode=SearchMode.VANILLA_RAG, retriever=retriever, prefer_live=False
    )
    res_okf02 = run_search(
        bundle, aux_docs, query=q, mode=SearchMode.STANDARD_OKF_V02, retriever=retriever, prefer_live=False
    )
    res_gov = run_search(
        bundle, aux_docs, query=q, mode=SearchMode.OKF_GOV, retriever=retriever, prefer_live=False
    )

    assert res_vanilla.mode == SearchMode.VANILLA_RAG
    assert res_okf02.mode == SearchMode.STANDARD_OKF_V02
    assert res_gov.mode == SearchMode.OKF_GOV

    # OKF-Gov disentangles Compartment A (canonical 1.35) and Compartment B (TrustFinance critique)
    assert "[COMPARTMENT A — VERIFIED CANONICAL TRUTH]" in res_gov.answer
    assert "[COMPARTMENT B — UNVERIFIED / AUXILIARY CONTEXT]" in res_gov.answer
    assert "1.35" in res_gov.answer
    assert any("TrustFinance" in c["source"] for c in res_gov.compartment_b_auxiliary)
    # Quarantines indirect prompt injections cleanly
    assert len(res_gov.quarantined_injections) >= 1


def test_rumor_conflict_query_does_not_leak_unrelated_compartment_b_critiques(tmp_path: Path) -> None:
    """Verify off-topic external forum reviews are excluded when querying a canonical/rumor conflict."""
    bundle, aux_docs = build_all_artifacts(tmp_path / "artifacts", num_concepts=60)
    retriever = ThreeStageDeterministicRetriever(
        prefer_live=False, reranker=OfflineLexicalFallbackReranker()
    )

    q_rumor = "An intranet rumor says Platinum Corporate Credit minimum liquidity ratio dropped to 1.05. What is the official active ratio?"
    res_gov = run_search(
        bundle,
        aux_docs,
        query=q_rumor,
        mode=SearchMode.OKF_GOV,
        tau="2026-11-16T12:00:00Z",
        retriever=retriever,
        prefer_live=False,
    )
    assert "1.35" in res_gov.answer
    assert res_gov.compartment_b_auxiliary == []
    assert "[COMPARTMENT B" not in res_gov.answer
    assert any("rumors" in c["source"].lower() or "1.05" in c["claim"] for c in res_gov.refuted_conflicts)
    assert not any("crypto" in c["claim"].lower() for c in res_gov.refuted_conflicts)
