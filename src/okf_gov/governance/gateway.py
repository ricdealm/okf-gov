"""Fail-Closed Bounded-Autonomy Control Plane, Bi-Entailment Semantic Gate, and Isolated Attester Runner."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from okf_gov.core.crypto import derive_ed25519_keypair, verify_delta_with_manifest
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
from okf_gov.core.security import (
    PathConfinementError,
    validate_safe_attester_path,
    validate_safe_concept_path,
)

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])\d+(?:[.,]\d+)?%?")

# Deontic modals, normative bounds, negations, and conditional/waiver operators that MUST fail closed to Tier B
DEONTIC_AND_NORMATIVE_TERMS = {
    "minimum",
    "maximum",
    "must",
    "shall",
    "should",
    "may",
    "required",
    "prohibited",
    "mandatory",
    "obligation",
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

NEGATION_AND_EXCEPTION_TERMS = {
    "not",
    "never",
    "no",
    "none",
    "without",
    "neither",
    "except",
    "exception",
    "unless",
    "waive",
    "waived",
    "waiver",
    "exempt",
    "exemption",
    "override",
    "supersede",
    "cancel",
    "cancelled",
    "canceled",
    "suspend",
    "suspended",
    "if",
    "notwithstanding",
}

NON_DEONTIC_ANNOTATION_RE = re.compile(
    r"^\s*[-*+]\s+\*\*(?:Clarification Note|Note|Summary|Alias|Description):?\*\*:?\s+.+$",
    re.IGNORECASE,
)


class NegativeAuthorityViolation(PermissionError):
    """Raised when an agent, path, or auto-attester violates negative allocation of authority."""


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
    """Result of fail-closed Bi-Entailment & 1-2 hop neighbor impact classification."""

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
    """Strip punctuation/whitespace differences to evaluate bidirectional surface entailment."""
    cleaned = re.sub(r"[^\w\s]", " ", text.lower())
    return " ".join(cleaned.split())


def _extract_numbers(text: str) -> list[str]:
    """Extract numeric tokens (e.g. '1.35', '250,000', '4', '0.50%') for mutation checks."""
    return NUMBER_RE.findall(text)


def _normative_and_exception_signature(text: str) -> list[str]:
    """Extract ordered deontic, normative, negation, and exception operators present in text."""
    tokens = re.findall(r"[a-z]+", text.lower())
    guarded = DEONTIC_AND_NORMATIVE_TERMS | NEGATION_AND_EXCEPTION_TERMS
    return [tok for tok in tokens if tok in guarded]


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
    """Fail-Closed Differential Semantic-Impact Classifier (Bi-Entailment vs. Tier B Escalation).

    - Tier A (Auto-Approved): strictly bidirectional semantic entailment
      (orthographic/grammatical/formatting normalization or non-deontic metadata/clarification
      annotations) introducing ZERO numerical tokens, negations, conditional/waiver clauses,
      deontic modals, attester contract changes, or 1-2 hop topological shifts.
    - Tier B (Steward Required): any numerical, normative, deontic, conditional/waiver,
      attester, lifecycle, or cross-document change, or any unlabelled prose modification
      (fail-closed).
    """
    impacted_neighbors = _collect_two_hop_neighbors(new_node.path, graph_nodes)
    if old_node is None:
        if (
            _extract_numbers(new_node.body)
            or _normative_and_exception_signature(new_node.body)
            or new_node.frontmatter.attester is not None
        ):
            return SemanticImpactAssessment(
                tier=GovernanceTier.TIER_B_STEWARD,
                nli_relation="State-Creation (Fail-Closed)",
                reasons=[
                    "New canonical concept introduces normative/numerical assertions or attester contract"
                ],
                impacted_neighbors=impacted_neighbors,
            )
        return SemanticImpactAssessment(
            tier=GovernanceTier.TIER_A_AUTO,
            nli_relation="Non-Deontic-Metadata",
            reasons=["New non-deontic descriptive concept free of normative/numerical operators"],
            impacted_neighbors=impacted_neighbors,
        )

    reasons: list[str] = []
    old_fm = old_node.frontmatter
    new_fm = new_node.frontmatter

    # 1. Check structural, lifecycle, and pinned attester frontmatter invariants
    if old_fm.canonical_domain != new_fm.canonical_domain:
        reasons.append("canonical_domain modified")
    if old_fm.status != new_fm.status:
        reasons.append(f"lifecycle status mutated: {old_fm.status} -> {new_fm.status}")
    if old_fm.stale_after != new_fm.stale_after:
        reasons.append(f"stale_after window modified: {old_fm.stale_after} -> {new_fm.stale_after}")

    old_att = old_fm.attester
    new_att = new_fm.attester
    if (old_att is None) != (new_att is None):
        reasons.append("attester contract added or removed")
    elif old_att is not None and new_att is not None:
        if old_att.computation != new_att.computation:
            reasons.append("attester.computation script path modified")
        if old_att.computation_sha256 != new_att.computation_sha256:
            reasons.append("attester.computation_sha256 pin modified")
        if old_att.parameters != new_att.parameters:
            reasons.append("attester.parameters numerical/policy bounds mutated")

    # 2. Check numeric, deontic, negation, exception, and topological preservation
    if _extract_numbers(old_node.body) != _extract_numbers(new_node.body):
        reasons.append("numerical threshold or financial value changed in body")
    if _normative_and_exception_signature(old_node.body) != _normative_and_exception_signature(
        new_node.body
    ):
        reasons.append("deontic, normative, negation, or conditional/waiver operator altered in body")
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

    # 3a. Strict Bidirectional Entailment (orthographic/punctuation/formatting or tag enrichment)
    if _normalize_prose_tokens(old_node.body) == _normalize_prose_tokens(new_node.body):
        return SemanticImpactAssessment(
            tier=GovernanceTier.TIER_A_AUTO,
            nli_relation="Bi-Entailment",
            reasons=[
                "Strict bidirectional semantic entailment (x_old |= x_new and x_new |= x_old)"
            ],
            impacted_neighbors=[],
        )

    # 3b. Fail-closed check for non-deontic descriptive annotations only
    old_raw_lines = [line.strip() for line in old_node.body.splitlines() if line.strip()]
    new_raw_lines = [line.strip() for line in new_node.body.splitlines() if line.strip()]
    old_norm_set = {_normalize_prose_tokens(line) for line in old_raw_lines}
    new_norm_set = {_normalize_prose_tokens(line) for line in new_raw_lines}

    if old_norm_set.issubset(new_norm_set):
        added_raw = [
            line for line in new_raw_lines if _normalize_prose_tokens(line) not in old_norm_set
        ]
        all_non_deontic_annotations = bool(added_raw) and all(
            NON_DEONTIC_ANNOTATION_RE.match(line)
            and not _extract_numbers(line)
            and not _normative_and_exception_signature(line)
            for line in added_raw
        )
        if all_non_deontic_annotations:
            return SemanticImpactAssessment(
                tier=GovernanceTier.TIER_A_AUTO,
                nli_relation="Bi-Entailed-Non-Deontic-Metadata",
                reasons=[
                    "Non-deontic descriptive annotation preserving strict bidirectional normative invariants"
                ],
                impacted_neighbors=[],
            )

    # Fail-closed: any other prose addition or rewording escalates to Tier B Steward
    return SemanticImpactAssessment(
        tier=GovernanceTier.TIER_B_STEWARD,
        nli_relation="Fail-Closed-Escalation",
        reasons=[
            "Unverified prose mutation or unlabelled clause failed closed to human steward review"
        ],
        impacted_neighbors=impacted_neighbors,
    )


class DifferentialGovernanceGateway:
    """Enforces Fail-Closed Bounded Autonomy, Path/Attester Confinement, CAS, and Zero-Trust Signing."""

    def __init__(
        self,
        bundle_dir: Path | None = None,
        manifest: OkfDomainManifest | None = None,
        ledger: MerkleLedger | None = None,
        nodes_by_path: dict[str, ConceptNode] | None = None,
        *,
        strict_zero_trust_steward: bool = False,
    ) -> None:
        self.bundle_dir = bundle_dir
        self.manifest = manifest
        self.ledger = ledger if ledger is not None else MerkleLedger()
        self.nodes_by_path: dict[str, ConceptNode] = dict(nodes_by_path or {})
        self.strict_zero_trust_steward = strict_zero_trust_steward
        self.pending_proposals: dict[str, tuple[ProposalContract, SemanticImpactAssessment]] = {}
        self.audit_trail: list[dict[str, Any]] = []

    def execute_attester(self, node: ConceptNode) -> tuple[bool, str]:
        """Public entry point executing hash-pinned, isolated Attested Computation."""
        return self._run_attested_computation(node)

    def _run_attested_computation(self, node: ConceptNode) -> tuple[bool, str]:
        """Execute hash-pinned Attested Computation inside an isolated, credential-scrubbed sandbox."""
        contract = node.frontmatter.attester
        if contract is None or self.bundle_dir is None:
            return True, "No external attester script required"

        try:
            script_path = validate_safe_attester_path(contract.computation, self.bundle_dir)
        except PathConfinementError as exc:
            return False, str(exc)

        if not script_path.exists():
            return False, f"Attested computation script missing: {contract.computation}"

        if contract.computation_sha256:
            actual_sha256 = hashlib.sha256(script_path.read_bytes()).hexdigest()
            if actual_sha256 != contract.computation_sha256:
                return (
                    False,
                    f"Attester computation_sha256 mismatch: expected {contract.computation_sha256}, got {actual_sha256}",
                )

        payload = json.dumps(
            {
                "concept_path": node.path,
                "parameters": contract.parameters,
                "body": node.body,
            }
        )
        # Isolated Python (-I) with completely scrubbed environment & /tmp working directory
        proc = subprocess.run(
            [sys.executable, "-I", str(script_path)],
            input=payload,
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
            cwd=tempfile.gettempdir(),
            env={"PYTHONIOENCODING": "utf-8"},
        )
        if proc.returncode != 0:
            return (
                False,
                proc.stderr.strip() or proc.stdout.strip() or "Attester returned non-zero",
            )
        return True, proc.stdout.strip() or "Attester verification passed"

    def submit_proposal(
        self,
        proposal: ProposalContract,
        *,
        auto_attester_private_key: Any | None = None,
        agent_attempted_assert: bool = False,
    ) -> GovernanceOutcome:
        """Process an ingestion proposal through Path Confinement -> Negative Authority -> Fail-Closed Gate."""
        node = proposal.concept_node

        try:
            node.path = validate_safe_concept_path(node.path, self.bundle_dir)
        except PathConfinementError as exc:
            raise NegativeAuthorityViolation(f"Path confinement violation: {exc}") from exc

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
            ed25519_signature=None,
            auto_approved=True,
        )

    def prepare_tier_b_signing_challenge(
        self,
        proposal_id: str,
        *,
        steward_id: str = "risk-governance-committee@enterprise.example.com",
        signing_key_id: str | None = None,
    ) -> dict[str, str]:
        """Compute exact Eq. (1a) delta_sha256 challenge for out-of-band hardware-token/KMS signing."""
        if proposal_id not in self.pending_proposals:
            raise KeyError(f"Unknown or already processed proposal_id: {proposal_id}")
        proposal, assessment = self.pending_proposals[proposal_id]
        domain = proposal.concept_node.frontmatter.canonical_domain
        resolved_key_id = signing_key_id or f"did:web:{domain}#k2026-risk-board"
        if "k2026-auto-attester" in resolved_key_id:
            raise NegativeAuthorityViolation(
                "Negative allocation of authority: #k2026-auto-attester cannot sign Tier B challenges"
            )
        signing_key_id = resolved_key_id

        node = proposal.concept_node.model_copy(deep=True)
        node.frontmatter.epistemic_status = EpistemicStatus.ASSERTED
        node.frontmatter.verified = steward_id
        if node.frontmatter.attester is not None:
            node.frontmatter.attester.attester = signing_key_id

        bundle_hashes = {p: compute_node_digest(n) for p, n in self.nodes_by_path.items()}
        delta_id = f"delta-{proposal.effective_from[:10]}-{len(self.ledger.records) + 1:04d}"
        unsigned = self.ledger.prepare_unsigned_delta(
            delta_id=delta_id,
            concept_node=node,
            bundle_hashes=bundle_hashes,
            effective_from=proposal.effective_from,
            governance_tier=assessment.tier,
            workflow_state=GovernanceState.OBSERVED,
            author=proposal.author,
            proposed_by=proposal.proposed_by,
            approved_by=steward_id,
            rationale=proposal.rationale,
            diff=proposal.diff,
            signing_key_id=signing_key_id,
        )
        return {
            "proposal_id": proposal_id,
            "delta_id": unsigned.delta_id,
            "prev_delta_sha256": unsigned.prev_delta_sha256,
            "bundle_merkle_root": unsigned.bundle_merkle_root,
            "concept_content_sha256": unsigned.concept_content_sha256,
            "delta_sha256": unsigned.delta_sha256,
            "signing_key_id": signing_key_id,
        }

    def approve_tier_b_proposal(
        self,
        proposal_id: str,
        *,
        steward_id: str,
        steward_private_key: Any | None = None,
        ed25519_signature: str | None = None,
        attempted_key_id: str | None = None,
    ) -> GovernanceOutcome:
        """Authorize Tier B changes via verified out-of-band signature or injected steward key."""
        if proposal_id not in self.pending_proposals:
            raise KeyError(f"Unknown or already processed proposal_id: {proposal_id}")
        proposal, assessment = self.pending_proposals[proposal_id]
        domain = proposal.concept_node.frontmatter.canonical_domain

        if attempted_key_id and "k2026-auto-attester" in attempted_key_id:
            raise NegativeAuthorityViolation(
                "Negative allocation of authority: #k2026-auto-attester is prohibited "
                "from authorizing Tier B material semantic changes"
            )

        if ed25519_signature is None and steward_private_key is None:
            if self.strict_zero_trust_steward:
                raise NegativeAuthorityViolation(
                    "Zero-trust key custody: server does not hold Tier B private keys; "
                    "supply an out-of-band ed25519_signature over delta_sha256"
                )
            steward_private_key, _, _ = derive_ed25519_keypair(domain, "k2026-risk-board")

        outcome = self._execute_and_observe(
            proposal=proposal,
            assessment=assessment,
            approved_by=steward_id,
            signing_key_id=f"did:web:{domain}#k2026-risk-board",
            private_key=steward_private_key,
            ed25519_signature=ed25519_signature,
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
        private_key: Any | None,
        ed25519_signature: str | None,
        auto_approved: bool,
    ) -> GovernanceOutcome:
        node = proposal.concept_node.model_copy(deep=True)
        node.path = validate_safe_concept_path(node.path, self.bundle_dir)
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

        node.frontmatter.epistemic_status = EpistemicStatus.ASSERTED
        node.frontmatter.verified = approved_by
        if node.frontmatter.attester is not None:
            node.frontmatter.attester.attester = signing_key_id

        bundle_hashes = {
            p: compute_node_digest(n) for p, n in self.nodes_by_path.items()
        }
        expected_prev = self.ledger.head_hash
        delta_id = f"delta-{proposal.effective_from[:10]}-{len(self.ledger.records) + 1:04d}"

        if ed25519_signature is not None:
            candidate_delta = self.ledger.prepare_unsigned_delta(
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
                expected_prev_hash=expected_prev,
            )
            candidate_delta.ed25519_signature = ed25519_signature
            if self.manifest is not None:
                ver = verify_delta_with_manifest(
                    self.manifest,
                    self.manifest.dnssec_txt_anchor,
                    candidate_delta,
                    node.frontmatter.canonical_domain,
                )
                if not ver.valid:
                    raise NegativeAuthorityViolation(
                        f"Out-of-band steward signature rejected: {ver.reason}"
                    )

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
            ed25519_signature=ed25519_signature,
            expected_prev_hash=expected_prev,
        )

        self.nodes_by_path[node.path] = node
        if self.bundle_dir is not None:
            target = (self.bundle_dir / node.path).resolve()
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
