"""Tests for Bounded Autonomy, Negative Allocation of Authority, Differential Gate, and Dual CEL/Wasmtime Attesters."""

from __future__ import annotations

from pathlib import Path

import pytest

from okf_gov.artifacts.builder import build_okf_wiki_prototype, verify_okf_bundle_on_disk
from okf_gov.core.crypto import derive_ed25519_keypair
from okf_gov.core.ledger import ShardedLedgerManager
from okf_gov.core.models import EpistemicStatus, GovernanceState, GovernanceTier
from okf_gov.governance.gateway import (
    DifferentialGovernanceGateway,
    NegativeAuthorityViolation,
    ProposalContract,
)


def test_negative_allocation_blocks_agent_self_assert(tmp_path: Path) -> None:
    bundle = build_okf_wiki_prototype(tmp_path / "okf_wiki")
    gateway = DifferentialGovernanceGateway(
        bundle_dir=bundle.bundle_dir,
        manifest=bundle.manifest,
        ledger=bundle.ledger,
        nodes_by_path=bundle.nodes,
        index_summaries=bundle.index_summaries,
    )

    bad_node = bundle.nodes["policies/credit_tier_platinum.md"].model_copy(deep=True)
    bad_node.frontmatter.epistemic_status = EpistemicStatus.ASSERTED

    with pytest.raises(NegativeAuthorityViolation, match="cannot self-promote"):
        gateway.submit_proposal(
            ProposalContract(
                proposal_id="prop-illegal-assert",
                concept_node=bad_node,
                proposed_by="ingestion-skill-v1.2",
                author="Agent",
                rationale="Illegal direct promotion",
                effective_from="2026-11-16T12:00:00Z",
            )
        )


def test_differential_gate_tier_a_auto_vs_tier_b_escalation(tmp_path: Path) -> None:
    wiki_dir = tmp_path / "okf_wiki"
    bundle = build_okf_wiki_prototype(wiki_dir)
    gateway = DifferentialGovernanceGateway(
        bundle_dir=wiki_dir,
        manifest=bundle.manifest,
        ledger=bundle.ledger,
        nodes_by_path=bundle.nodes,
        index_summaries=bundle.index_summaries,
    )

    # Tier A: formatting / additive clarification preserving numbers & invariants (CEL attester)
    tier_a_node = bundle.nodes["policies/credit_tier_platinum.md"].model_copy(deep=True)
    tier_a_node.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
    tier_a_node.frontmatter.verified = None
    tier_a_node.body += "\n- **Clarification Note:** Audited quarterly statements accepted."

    out_a = gateway.submit_proposal(
        ProposalContract(
            proposal_id="prop-tier-a",
            concept_node=tier_a_node,
            proposed_by="ingestion-skill-v1.2",
            author="Ingestion Skill",
            rationale="Additive clarification note",
            effective_from="2026-11-16T12:05:00Z",
        )
    )
    assert out_a.governance_tier == GovernanceTier.TIER_A_AUTO
    assert out_a.auto_approved is True
    assert out_a.epistemic_status == EpistemicStatus.ASSERTED
    assert out_a.workflow_state == GovernanceState.OBSERVED
    assert out_a.delta_record is not None
    assert out_a.delta_record.signing_key_id.endswith("#k2026-auto-attester")

    # Tier B: numerical liquidity threshold mutation (1.35 -> 1.45)
    tier_b_node = gateway.nodes_by_path["policies/credit_tier_platinum.md"].model_copy(deep=True)
    tier_b_node.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
    tier_b_node.frontmatter.verified = None
    tier_b_node.body = tier_b_node.body.replace("1.35", "1.45")
    tier_b_node.frontmatter.attester.parameters["min_liquidity_ratio"] = 1.45

    out_b = gateway.submit_proposal(
        ProposalContract(
            proposal_id="prop-tier-b",
            concept_node=tier_b_node,
            proposed_by="ingestion-skill-v1.2",
            author="Ingestion Skill",
            rationale="Raise liquidity ratio to 1.45",
            effective_from="2026-11-16T12:15:00Z",
        )
    )
    assert out_b.governance_tier == GovernanceTier.TIER_B_STEWARD
    assert out_b.auto_approved is False
    assert out_b.epistemic_status == EpistemicStatus.PROPOSED
    assert out_b.workflow_state == GovernanceState.VALIDATED
    assert "prop-tier-b" in gateway.pending_proposals

    # Attempt signing Tier B using #k2026-auto-attester -> must raise NegativeAuthorityViolation
    with pytest.raises(NegativeAuthorityViolation, match="k2026-auto-attester"):
        gateway.approve_tier_b_proposal(
            "prop-tier-b",
            steward_id="auto-policy-attester",
            attempted_key_id="did:web:enterprise.example.com#k2026-auto-attester",
        )

    # Approve properly as domain steward (#k2026-risk-board)
    approved = gateway.approve_tier_b_proposal(
        "prop-tier-b",
        steward_id="risk-governance-committee@enterprise.example.com",
    )
    assert approved.workflow_state == GovernanceState.OBSERVED
    assert approved.epistemic_status == EpistemicStatus.ASSERTED
    assert approved.attester_passed is True
    assert approved.delta_record is not None
    assert approved.delta_record.signing_key_id.endswith("#k2026-risk-board")

    # Reconcile periodic root_manifest.md after shard updates and verify full bundle on disk
    priv_board, _, _ = derive_ed25519_keypair("enterprise.example.com", "k2026-risk-board")
    rm = gateway.ledger.build_root_manifest(
        canonical_domain="enterprise.example.com",
        index_summaries=gateway.index_summaries,
        signing_key_id="did:web:enterprise.example.com#k2026-risk-board",
        private_key=priv_board,
    )
    ShardedLedgerManager.save_root_manifest(wiki_dir, rm)

    ok, errs = verify_okf_bundle_on_disk(wiki_dir)
    assert ok, f"Post-approval bundle failed verification: {errs}"
