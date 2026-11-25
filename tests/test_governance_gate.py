"""Tests for Bounded Autonomy & Pure Fail-Closed Deterministic Tier A/B AST Gate (Section 3.3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from okf_gov.artifacts.builder import build_okf_wiki_alpha
from okf_gov.core.crypto import derive_ed25519_keypair, sign_digest_hex
from okf_gov.core.index_builder import INDEX_TEMPLATE_REL_PATH, render_directory_index
from okf_gov.core.models import (
    ConceptFrontmatter,
    ConceptNode,
    EpistemicStatus,
    GovernanceState,
    GovernanceTier,
)
from okf_gov.governance.gateway import (
    GovernanceGateway,
    NegativeAuthorityViolation,
    ProposalContract,
)


def _make_gateway(tmp_path: Path, *, strict_zt: bool = False) -> tuple[GovernanceGateway, Path]:
    repo = tmp_path / "repo"
    bundle = build_okf_wiki_alpha(repo, num_concepts=12)
    gw = GovernanceGateway(
        bundle_dir=repo,
        manifest=bundle.manifest,
        ledger=bundle.ledger,
        nodes_by_path=bundle.nodes,
        index_summaries=bundle.index_summaries,
        template_spec=bundle.template_spec,
        strict_zero_trust_steward=strict_zt,
    )
    return gw, repo


def test_tier_a_strictly_structural_and_any_prose_mutation_escalates_tier_b(tmp_path: Path) -> None:
    gw, _ = _make_gateway(tmp_path)

    # 1. Pure whitespace formatting normalization -> Tier A auto-approved via k2026-ci-structural
    plat_ws = gw.nodes_by_path["policies/credit_tier_platinum.md"].model_copy(deep=True)
    plat_ws.body = plat_ws.body.replace("\n\n", "\n\n\n") + "  "
    plat_ws.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
    plat_ws.frontmatter.verified = None
    out_ws = gw.submit_proposal(
        ProposalContract(
            proposal_id="prop-ws",
            concept_node=plat_ws,
            proposed_by="ingestion-skill-v1.2",
            author="CI Formatter",
            rationale="Normalize whitespace",
            effective_from="2026-11-20T10:00:00Z",
        )
    )
    assert out_ws.governance_tier == GovernanceTier.TIER_A
    assert out_ws.auto_approved is True
    assert out_ws.delta_record is not None
    assert out_ws.delta_record.signing_key_id == "k2026-ci-structural"

    # 2. Even a benign prose clarification note MUST escalate fail-closed to Tier B (zero NLI heuristics)
    plat_prose = gw.nodes_by_path["policies/credit_tier_platinum.md"].model_copy(deep=True)
    plat_prose.body = plat_prose.body + "\n* **Clarification Note:** Quarterly audited statements accepted."
    plat_prose.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
    plat_prose.frontmatter.verified = None
    out_prose = gw.submit_proposal(
        ProposalContract(
            proposal_id="prop-prose",
            concept_node=plat_prose,
            proposed_by="ingestion-skill-v1.2",
            author="Analyst",
            rationale="Add prose note",
            effective_from="2026-11-20T11:00:00Z",
        )
    )
    assert out_prose.governance_tier == GovernanceTier.TIER_B
    assert out_prose.auto_approved is False
    assert out_prose.workflow_state == GovernanceState.VALIDATED
    assert out_prose.epistemic_status == EpistemicStatus.PROPOSED

    # 3. Template-only index.md passes Tier A; free-text index.md and .okf/index_template.yaml escalate to Tier B
    pol_nodes = [n for p, n in gw.nodes_by_path.items() if p.startswith("policies/")]
    valid_idx = render_directory_index(
        "policies",
        pol_nodes,
        canonical_domain=gw.manifest.canonical_domain,
        template_spec=gw.template_spec,
    )
    t_ok, _ = gw.validate_index_mutation("policies/index.md", valid_idx)
    t_free, _ = gw.validate_index_mutation("policies/index.md", valid_idx + "\nInjected note\n")
    t_tpl, _ = gw.validate_index_mutation(INDEX_TEMPLATE_REL_PATH, "version: 1\n")
    assert t_ok == GovernanceTier.TIER_A
    assert t_free == GovernanceTier.TIER_B
    assert t_tpl == GovernanceTier.TIER_B


def test_negative_authority_and_out_of_band_zero_trust_steward_signing(tmp_path: Path) -> None:
    gw, repo = _make_gateway(tmp_path, strict_zt=True)

    # Producer attempting self-promotion to asserted or non-null verified is blocked immediately
    forged = gw.nodes_by_path["policies/credit_tier_platinum.md"].model_copy(deep=True)
    forged.frontmatter.epistemic_status = EpistemicStatus.ASSERTED
    with pytest.raises(NegativeAuthorityViolation):
        gw.submit_proposal(
            ProposalContract(
                proposal_id="prop-forged",
                concept_node=forged,
                proposed_by="rogue-agent",
                author="Rogue",
                rationale="Self-promote",
                effective_from="2026-11-20T10:00:00Z",
            )
        )

    # New concept creation always escalates to Tier B
    new_node = ConceptNode(
        path="policies/new_treasury_rule.md",
        frontmatter=ConceptFrontmatter(
            type="Enterprise Product Policy",
            title="New Treasury Rule",
            status="active",
            stale_after="2027-06-01T00:00:00Z",
            generated="ingestion-skill-v1.2",
            verified=None,
            epistemic_status=EpistemicStatus.PROPOSED,
        ),
        body="## New Treasury Rule\n\n* **Minimum Cash Buffer:** 20%",
    )
    out = gw.submit_proposal(
        ProposalContract(
            proposal_id="prop-new",
            concept_node=new_node,
            proposed_by="ingestion-skill-v1.2",
            author="Treasury Board",
            rationale="Introduce treasury buffer policy",
            effective_from="2026-11-21T10:00:00Z",
        )
    )
    assert out.governance_tier == GovernanceTier.TIER_B

    # Tier A CI key CANNOT authorize Tier B
    with pytest.raises(NegativeAuthorityViolation):
        gw.approve_tier_b_proposal("prop-new", signing_key_id="k2026-ci-structural")

    # Strict Zero-Trust requires out-of-band Ed25519 signature
    with pytest.raises(NegativeAuthorityViolation):
        gw.approve_tier_b_proposal("prop-new", signing_key_id="k2026-risk-board")

    # Prepare payload, sign out-of-band, and commit cleanly
    recorded_ts = "2026-11-21T10:05:00Z"
    unsigned, _ = gw.prepare_tier_b_signing_payload(
        "prop-new",
        steward_id="risk-governance-committee@enterprise.example.com",
        signing_key_id="k2026-risk-board",
        recorded_at=recorded_ts,
    )
    priv_board, _, _ = derive_ed25519_keypair(gw.manifest.canonical_domain, "k2026-risk-board")
    sig = sign_digest_hex(priv_board, unsigned.delta_sha256)

    approved = gw.approve_tier_b_proposal(
        "prop-new",
        steward_id="risk-governance-committee@enterprise.example.com",
        signing_key_id="k2026-risk-board",
        ed25519_signature=sig,
        recorded_at=recorded_ts,
    )
    assert approved.workflow_state == GovernanceState.OBSERVED
    assert approved.epistemic_status == EpistemicStatus.ASSERTED
    ok, errs = gw.ledger.verify_bundle(gw.manifest, bundle_dir=repo)
    assert ok is True, errs
