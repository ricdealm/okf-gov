"""Tests for Algorithm 1 Two-Level Governed Hierarchical Router, Neighbor Crypto Gate, and Convex MMR."""

from __future__ import annotations

import copy
from pathlib import Path

from okf_gov.artifacts.builder import load_okf_bundle
from okf_gov.routing.selective_router import SelectiveMemoryRouter

ARTIFACTS_WIKI = Path(__file__).resolve().parents[1] / "artifacts" / "okf_wiki_repo"


def test_algorithm1_token_savings_and_stale_suppression() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    router = SelectiveMemoryRouter(prefer_live=False)

    res = router.route(
        bundle,
        "What is the minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
        tau="2026-11-16T12:00:00Z",
        prefer_live=False,
    )
    assert not res.abstained
    assert res.token_reduction_pct >= 50.0
    assert any("1.35" in a.provenance_text for a in res.assertions)

    legacy_diag = next(
        d for d in res.segment_diagnostics if d.concept_path == "policies/legacy_bridge_loan.md"
    )
    assert legacy_diag.i_valid == 0
    assert legacy_diag.grm_weight == 0.0
    assert "stale_after_expired" in legacy_diag.reason


def test_neighbor_crypto_gate_blocks_tampered_1hop_neighbor() -> None:
    bundle = copy.deepcopy(load_okf_bundle(ARTIFACTS_WIKI))
    router = SelectiveMemoryRouter(prefer_live=False)

    # Tamper linked neighbor risk/underwriting_matrix.md on disk without signing a delta
    bundle.nodes["risk/underwriting_matrix.md"].body = bundle.nodes[
        "risk/underwriting_matrix.md"
    ].body.replace("1.50", "0.25")
    bundle.nodes["risk/underwriting_matrix.md"].triplets = []

    res_guarded = router.route(
        bundle,
        "compare platinum corporate credit liquidity ratio underwriting dscr",
        enable_neighbor_crypto_gate=True,
        enable_index_verification=False,
        prefer_live=False,
    )
    assert "0.25" not in res_guarded.grounded_context

    # Ablating neighbor crypto gate exposes the tampered neighbor (S13 ablation proof)
    res_ablated = router.route(
        bundle,
        "compare platinum corporate credit liquidity ratio underwriting dscr",
        enable_neighbor_crypto_gate=False,
        enable_index_verification=False,
        prefer_live=False,
    )
    assert "0.25" in res_ablated.grounded_context or any(
        "0.25" in a.provenance_text for a in res_ablated.assertions
    )


def test_negative_rejection_and_multihop_lowercase_resilience() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    router = SelectiveMemoryRouter(prefer_live=False)

    missing = router.route(
        bundle,
        "What is the LTV ratio for Crypto-Backed Sovereign Credit Line?",
        prefer_live=False,
    )
    assert missing.abstained
    assert len(missing.assertions) == 0

    multihop = router.route(
        bundle,
        "compare platinum corporate credit liquidity ratio underwriting dscr collateral and credit exposure table primary key",
        prefer_live=False,
    )
    assert not multihop.abstained
    assert "1.35" in multihop.grounded_context
    assert "1.50" in multihop.grounded_context
    assert "facility_id" in multihop.grounded_context
