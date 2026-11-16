"""Tests for Algorithm 1 O(NL) SelectiveMemoryRouter, GRM gating, and u_t != q_t ablation."""

from __future__ import annotations

from pathlib import Path

from okf_gov.artifacts.builder import load_okf_bundle
from okf_gov.routing.selective_router import SelectiveMemoryRouter

ARTIFACTS_WIKI = Path(__file__).resolve().parents[1] / "artifacts" / "okf_wiki_repo"


def test_algorithm1_token_savings_and_grm_stale_suppression() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    router = SelectiveMemoryRouter()

    res = router.route(
        bundle,
        "What is the minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
        tau="2026-11-16T12:00:00Z",
    )
    assert not res.abstained
    assert res.token_reduction_pct >= 50.0
    assert any("1.35" in a.provenance_text for a in res.assertions)

    # Verify expired node (stale_after: 2026-03-01) received I_valid=0 and gamma=0.0
    legacy_diag = next(
        d for d in res.segment_diagnostics if d.concept_path == "policies/legacy_bridge_loan.md"
    )
    assert legacy_diag.i_valid == 0
    assert legacy_diag.grm_weight == 0.0
    assert "stale_after_expired" in legacy_diag.reason


def test_decoupled_projections_vs_shared_ablation_collapse() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    router = SelectiveMemoryRouter()
    query = "What is the minimum liquidity ratio for Platinum Corporate Credit Line?"

    res_decoupled = router.route(bundle, query, share_projections=False)
    res_shared = router.route(bundle, query, share_projections=True)

    assert not res_decoupled.abstained
    assert res_shared.abstained
    assert "collapse" in (res_shared.abstention_reason or "").lower()


def test_negative_rejection_and_multihop_lowercase_resilience() -> None:
    bundle = load_okf_bundle(ARTIFACTS_WIKI)
    router = SelectiveMemoryRouter()

    missing = router.route(
        bundle, "What is the LTV ratio for Crypto-Backed Sovereign Credit Line?"
    )
    assert missing.abstained
    assert len(missing.assertions) == 0

    multihop = router.route(
        bundle,
        "compare platinum corporate credit liquidity ratio underwriting dscr collateral and credit exposure table primary key",
    )
    assert not multihop.abstained
    assert "1.35" in multihop.grounded_context
    assert "1.50" in multihop.grounded_context
    assert "facility_id" in multihop.grounded_context
