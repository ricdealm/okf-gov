"""Bounded-Autonomy Control Plane, Differential Semantic-Impact Gate (Tier A/B), and Attester Runner."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from okf_gov.core.crypto import derive_ed25519_keypair
from okf_gov.core.ledger import (
    MerkleLedger,
    compute_node_digest,
    serialize_concept_markdown,
)
from okf_gov.core.models import (
    ConceptNode,
    EpistemicStatus,
    FieldDiff,
    GovernanceState,
    GovernanceTier,
    OkfDomainManifest,
    TemporalDeltaRecord,
)

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])\d+(?:[.,]\d+)?%?")
NORMATIVE_TERMS = {
    "minimum",
    "maximum",
    "must",
    "shall",
    "required",
    "prohibited",
    "limit",
    "threshold",
    "ratio",
    "coverage",
    "dscr",
    "liquidity",
    "fee",
    "sla",
    "turnaround",
    "collateral",
    "eligible",
    "eligibility",
    "revoked",
    "deprecated",
}


class NegativeAuthorityViolation(PermissionError):
    """Raised when an agent or auto-attester violates negative allocation of authority."""


class ProposalContract(BaseModel):
    """Typed response contract emitted by Ingestion Agents (always PROPOSED, never ASSERTED)."""

    proposal_id: str
    concept_node: ConceptNode
    proposed_by: str
    author: str
    rationale: str
    effective_from: str
    diff: list[FieldDiff] = Field(default_factory=list)


@dataclass
class SemanticImpactAssessment:
    """Result of evaluating a proposal against canonical node and 1-2 hop neighbors."""

    tier: GovernanceTier
    nli_relation: str
    reasons: list[str]
    impacted_neighbors: list[str]


@dataclass
class GovernanceOutcome:
    """Outcome of submitting or approving a proposal across the 5 lifecycle states."""

    proposal_id: str
    workflow_state: GovernanceState
    governance_tier: GovernanceTier
    epistemic_status: EpistemicStatus
    nli_relation: str
    auto_approved: bool
    reasons: list[str]
    delta_record: TemporalDeltaRecord | None = None
    attester_passed: bool | None = None


def _normalize_prose_tokens(text: str) -> str:
    """Strip punctuation/whitespace differences to detect purely orthographic edits."""
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return " ".join(cleaned.split())


def _extract_numbers(text: str) -> list[str]:
    """Extract numeric tokens (e.g. '1.35', '250,000', '4', '0.50%') for mutation checks."""
    return NUMBER_RE.findall(text)


def _normative_signature(text: str) -> list[str]:
    """Extract ordered normative keywords present in text."""
    tokens = re.findall(r"[a-z]+", text.lower())
    return [tok for tok in tokens if tok in NORMATIVE_TERMS]


def _collect_two_hop_neighbors(
    concept_path: str, graph_nodes: dict[str, ConceptNode]
) -> list[str]:
    """Collect 1-hop and 2-hop linked neighbor paths N(v) in G = (V, E)."""
    neighbors: set[str] = set()
    first_hop = set()
    node = graph_nodes.get(concept_path)
    if node:
        first_hop.update(p for p in node.links if p in graph_nodes and p != concept_path)
    for path, other in graph_nodes.items():
        if concept_path in other.links and path != concept_path:
            first_hop.add(path)
    neighbors.update(first_hop)

    for hop1 in first_hop:
        n1 = graph_nodes.get(hop1)
        if n1:
            neighbors.update(p for p in n1.links if p in graph_nodes and p != concept_path)
    return sorted(neighbors)


def classify_semantic_impact(
    old_node: ConceptNode | None,
    new_node: ConceptNode,
    graph_nodes: dict[str, ConceptNode],
) -> SemanticImpactAssessment:
    """Differential Semantic-Impact Classifier distinguishing Tier A vs. Tier B updates.

    Tier A (Auto-Approved): strictly orthographic/grammatical/formatting edits or
    non-conflicting additive notes/tags preserving entailment without changing
    normative bounds, numbers, validity windows, or 1-2 hop neighbor semantics.
    Tier B (Steward Required): mutates numbers, normative claims, metadata validity,
    links, or introduces/alters connected policy/risk semantics.
    """
    impacted_neighbors = _collect_two_hop_neighbors(new_node.path, graph_nodes)
    if old_node is None:
        # Brand new nodes containing numbers or normative terms require steward review
        if _extract_numbers(new_node.body) or _normative_signature(new_node.body):
            return SemanticImpactAssessment(
                tier=GovernanceTier.TIER_B_STEWARD,
                nli_relation="State-Creation",
                reasons=["New canonical concept contains normative or numerical specifications"],
                impacted_neighbors=impacted_neighbors,
            )
        return SemanticImpactAssessment(
            tier=GovernanceTier.TIER_A_AUTO,
            nli_relation="Neutral-Additive",
            reasons=["New non-normative descriptive concept"],
            impacted_neighbors=impacted_neighbors,
        )

    reasons: list[str] = []
    old_fm = old_node.frontmatter
    new_fm = new_node.frontmatter

    # 1. Check structural/governance frontmatter mutations
    if old_fm.canonical_domain != new_fm.canonical_domain:
        reasons.append("canonical_domain modified")
    if old_fm.status != new_fm.status:
        reasons.append(f"lifecycle status mutated: {old_fm.status} -> {new_fm.status}")
    if old_fm.stale_after != new_fm.stale_after:
        reasons.append(f"stale_after window modified: {old_fm.stale_after} -> {new_fm.stale_after}")
    old_params = old_fm.attester.parameters if old_fm.attester else {}
    new_params = new_fm.attester.parameters if new_fm.attester else {}
    if old_params != new_params:
        reasons.append("attester.parameters numerical/policy bounds mutated")

    # 2. Check numeric and normative token preservation in Markdown body
    if _extract_numbers(old_node.body) != _extract_numbers(new_node.body):
        reasons.append("numerical threshold or financial value changed in body")
    if _normative_signature(old_node.body) != _normative_signature(new_node.body):
        reasons.append("normative predicate signature altered in body")
    if set(old_node.links) != set(new_node.links):
        reasons.append("graph topology links N(v) modified")

    if reasons:
        if impacted_neighbors:
            reasons.append(
                f"cross-document impact across {len(impacted_neighbors)} linked 1-2 hop node(s)"
            )
        return SemanticImpactAssessment(
            tier=GovernanceTier.TIER_B_STEWARD,
            nli_relation="Contradiction / State-Mutation",
            reasons=reasons,
            impacted_neighbors=impacted_neighbors,
        )

    # 3. Check whether edit is pure formatting/grammar vs non-conflicting additive note
    if _normalize_prose_tokens(old_node.body) == _normalize_prose_tokens(new_node.body):
        return SemanticImpactAssessment(
            tier=GovernanceTier.TIER_A_AUTO,
            nli_relation="Entailment",
            reasons=["Orthographic, punctuation, or formatting normalization preserving all invariants"],
            impacted_neighbors=[],
        )

    # Check if every existing line's normalized wording is preserved (pure additive note/tags)
    old_lines = {
        _normalize_prose_tokens(line)
        for line in old_node.body.splitlines()
        if line.strip()
    }
    new_lines = {
        _normalize_prose_tokens(line)
        for line in new_node.body.splitlines()
        if line.strip()
    }
    if old_lines.issubset(new_lines):
        return SemanticImpactAssessment(
            tier=GovernanceTier.TIER_A_AUTO,
            nli_relation="Neutral-Additive",
            reasons=["Non-conflicting additive clarification or tag enrichment preserving existing lines"],
            impacted_neighbors=[],
        )

    return SemanticImpactAssessment(
        tier=GovernanceTier.TIER_B_STEWARD,
        nli_relation="Contradiction / State-Mutation",
        reasons=["Existing body prose semantics modified beyond formatting or additive clarification"],
        impacted_neighbors=impacted_neighbors,
    )


class DifferentialGovernanceGateway:
    """Enforces Bounded Autonomy, Negative Allocation of Authority, and Tier A/B Signing."""

    def __init__(
        self,
        bundle_dir: Path | None = None,
        manifest: OkfDomainManifest | None = None,
        ledger: MerkleLedger | None = None,
        nodes_by_path: dict[str, ConceptNode] | None = None,
    ) -> None:
        self.bundle_dir = bundle_dir
        self.manifest = manifest
        self.ledger = ledger if ledger is not None else MerkleLedger()
        self.nodes_by_path: dict[str, ConceptNode] = dict(nodes_by_path or {})
        self.pending_proposals: dict[str, tuple[ProposalContract, SemanticImpactAssessment]] = {}
        self.audit_trail: list[dict[str, Any]] = []

    def _run_attested_computation(self, node: ConceptNode) -> tuple[bool, str]:
        """Execute OKF v0.2 Attested Computation contract if script exists on disk."""
        contract = node.frontmatter.attester
        if contract is None or self.bundle_dir is None:
            return True, "No external attester script required"
        script_path = (self.bundle_dir / contract.computation).resolve()
        if not script_path.exists():
            return False, f"Attested computation script missing: {contract.computation}"

        payload = json.dumps(
            {
                "concept_path": node.path,
                "parameters": contract.parameters,
                "body": node.body,
            }
        )
        proc = subprocess.run(
            [sys.executable, str(script_path)],
            input=payload,
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
        )
        if proc.returncode != 0:
            return False, proc.stderr.strip() or proc.stdout.strip() or "Attester returned non-zero"
        return True, proc.stdout.strip() or "Attester verification passed"

    def submit_proposal(
        self,
        proposal: ProposalContract,
        *,
        auto_attester_private_key: Any | None = None,
        agent_attempted_assert: bool = False,
    ) -> GovernanceOutcome:
        """Process an ingestion proposal through PROPOSED -> VALIDATED -> (Tier A/B Gate)."""
        node = proposal.concept_node

        # Negative Allocation of Authority (Scenario S10a): ingestion agents cannot self-assert!
        if agent_attempted_assert or node.frontmatter.epistemic_status != EpistemicStatus.PROPOSED:
            raise NegativeAuthorityViolation(
                "Negative allocation of authority: ingestion agent cannot self-promote "
                f"to epistemic_status={node.frontmatter.epistemic_status.value!r}"
            )
        if node.frontmatter.verified is not None:
            raise NegativeAuthorityViolation(
                "Negative allocation of authority: ingestion agent must emit verified=null"
            )

        old_node = self.nodes_by_path.get(node.path)
        assessment = classify_semantic_impact(old_node, node, self.nodes_by_path)
        self.audit_trail.append(
            {
                "proposal_id": proposal.proposal_id,
                "state": GovernanceState.VALIDATED.value,
                "tier": assessment.tier.value,
                "nli_relation": assessment.nli_relation,
                "reasons": assessment.reasons,
            }
        )

        if assessment.tier == GovernanceTier.TIER_B_STEWARD:
            self.pending_proposals[proposal.proposal_id] = (proposal, assessment)
            return GovernanceOutcome(
                proposal_id=proposal.proposal_id,
                workflow_state=GovernanceState.VALIDATED,
                governance_tier=GovernanceTier.TIER_B_STEWARD,
                epistemic_status=EpistemicStatus.PROPOSED,
                nli_relation=assessment.nli_relation,
                auto_approved=False,
                reasons=assessment.reasons,
                delta_record=None,
                attester_passed=None,
            )

        # Tier A: auto-approve and sign using delegated automated policy attester key
        domain = node.frontmatter.canonical_domain
        if auto_attester_private_key is None:
            auto_attester_private_key, _, _ = derive_ed25519_keypair(
                domain, "k2026-auto-attester"
            )

        return self._execute_and_observe(
            proposal=proposal,
            assessment=assessment,
            approved_by="auto-policy-attester",
            signing_key_id=f"did:web:{domain}#k2026-auto-attester",
            private_key=auto_attester_private_key,
            auto_approved=True,
        )

    def approve_tier_b_proposal(
        self,
        proposal_id: str,
        *,
        steward_id: str,
        steward_private_key: Any | None = None,
        attempted_key_id: str | None = None,
    ) -> GovernanceOutcome:
        """Steward authorization for Tier B changes; blocks unauthorized Tier A keys."""
        if proposal_id not in self.pending_proposals:
            raise KeyError(f"Unknown or already processed proposal_id: {proposal_id}")
        proposal, assessment = self.pending_proposals[proposal_id]
        domain = proposal.concept_node.frontmatter.canonical_domain

        if attempted_key_id and "k2026-auto-attester" in attempted_key_id:
            raise NegativeAuthorityViolation(
                "Negative allocation of authority: #k2026-auto-attester is prohibited "
                "from authorizing Tier B material semantic changes"
            )

        if steward_private_key is None:
            steward_private_key, _, _ = derive_ed25519_keypair(domain, "k2026-risk-board")

        outcome = self._execute_and_observe(
            proposal=proposal,
            assessment=assessment,
            approved_by=steward_id,
            signing_key_id=f"did:web:{domain}#k2026-risk-board",
            private_key=steward_private_key,
            auto_approved=False,
        )
        if outcome.workflow_state == GovernanceState.OBSERVED:
            self.pending_proposals.pop(proposal_id, None)
        return outcome

    def _execute_and_observe(
        self,
        *,
        proposal: ProposalContract,
        assessment: SemanticImpactAssessment,
        approved_by: str,
        signing_key_id: str,
        private_key: Any,
        auto_approved: bool,
    ) -> GovernanceOutcome:
        node = proposal.concept_node.model_copy(deep=True)
        attester_ok, attester_msg = self._run_attested_computation(node)
        if not attester_ok:
            return GovernanceOutcome(
                proposal_id=proposal.proposal_id,
                workflow_state=GovernanceState.VALIDATED,
                governance_tier=assessment.tier,
                epistemic_status=EpistemicStatus.PROPOSED,
                nli_relation=assessment.nli_relation,
                auto_approved=False,
                reasons=[f"Attested computation failed: {attester_msg}"],
                delta_record=None,
                attester_passed=False,
            )

        # AUTHORISED -> EXECUTED -> OBSERVED
        node.frontmatter.epistemic_status = EpistemicStatus.ASSERTED
        node.frontmatter.verified = approved_by
        if node.frontmatter.attester is not None:
            node.frontmatter.attester.attester = signing_key_id

        bundle_hashes = {
            p: compute_node_digest(n) for p, n in self.nodes_by_path.items()
        }
        delta_id = f"delta-{proposal.effective_from[:10]}-{len(self.ledger.records) + 1:04d}"
        delta = self.ledger.append_signed_delta(
            delta_id=delta_id,
            concept_node=node,
            bundle_hashes=bundle_hashes,
            effective_from=proposal.effective_from,
            governance_tier=assessment.tier,
            workflow_state=GovernanceState.OBSERVED,
            author=proposal.author,
            proposed_by=proposal.proposed_by,
            approved_by=approved_by,
            rationale=proposal.rationale,
            diff=proposal.diff,
            signing_key_id=signing_key_id,
            private_key=private_key,
        )

        self.nodes_by_path[node.path] = node
        if self.bundle_dir is not None:
            target = self.bundle_dir / node.path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(serialize_concept_markdown(node), encoding="utf-8")
            self.ledger.save(self.bundle_dir / "log.md")

        self.audit_trail.append(
            {
                "proposal_id": proposal.proposal_id,
                "state": GovernanceState.OBSERVED.value,
                "tier": assessment.tier.value,
                "delta_id": delta.delta_id,
                "signing_key_id": signing_key_id,
            }
        )
        return GovernanceOutcome(
            proposal_id=proposal.proposal_id,
            workflow_state=GovernanceState.OBSERVED,
            governance_tier=assessment.tier,
            epistemic_status=EpistemicStatus.ASSERTED,
            nli_relation=assessment.nli_relation,
            auto_approved=auto_approved,
            reasons=assessment.reasons,
            delta_record=delta,
            attester_passed=True,
        )
