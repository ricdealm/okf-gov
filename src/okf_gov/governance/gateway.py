"""Fail-Closed Bounded-Autonomy Control Plane, Bi-Entailment Semantic Gate, and Hermetic Wasm Attester."""

from __future__ import annotations

import re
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
    is_production_security_profile,
    normalize_for_security_scan,
    validate_safe_concept_path,
)
from okf_gov.core.wasm_attester import execute_wasm_attester

NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])\d+(?:[.,]\d+)?%?")

# Domain-agnostic deontic modals, normative quantifiers, discretion & multilingual waiver/negation operators
DEONTIC_AND_NORMATIVE_TERMS = {
    "minimum", "maximum", "must", "shall", "should", "may", "required",
    "prohibited", "mandatory", "obligation", "limit", "threshold", "eligible",
    "eligibility", "revoked", "deprecated", "discretion", "flexibility",
    "optional", "voluntary", "binding", "enforceable", "forbidden", "permitted",
    "obrigatorio", "proibido", "permitido", "limite", "minimo", "maximo",
}

NEGATION_AND_EXCEPTION_TERMS = {
    "not", "never", "no", "none", "without", "neither", "except", "exception",
    "unless", "waive", "waived", "waiver", "exempt", "exemption", "override",
    "supersede", "cancel", "cancelled", "canceled", "suspend", "suspended",
    "if", "notwithstanding", "bypass", "disregard", "excluded", "exclusion",
    "nao", "nunca", "nenhum", "sem", "exceto", "excecao", "isento", "isenta",
    "dispensado", "dispensados", "dispensada", "suspenso", "suspensa",
    "suspensas", "suspensos", "renuncia", "salvo", "exento", "exenta",
}

NON_DEONTIC_ANNOTATION_RE = re.compile(
    r"^\s*[-*+]\s+\*\*(?:Clarification Note|Note|Summary|Alias|Description):?\*\*:?\s+.+$",
    re.IGNORECASE,
)

MAX_PENDING_PROPOSALS = 500
MAX_AUDIT_TRAIL = 5_000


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
    cleaned = re.sub(r"[^\w\s]", " ", normalize_for_security_scan(text).lower())
    return " ".join(cleaned.split())


def _extract_numbers(text: str) -> list[str]:
    """Extract numeric tokens (e.g. '1.35', '250,000', '4', '0.50%') for mutation checks."""
    return NUMBER_RE.findall(text)


def _strip_accents(text: str) -> str:
    import unicodedata

    return "".join(
        ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn"
    )


def _normative_and_exception_signature(text: str) -> list[str]:
    """Extract ordered deontic, normative, negation, and exception operators (multilingual)."""
    folded = _strip_accents(normalize_for_security_scan(text).lower())
    tokens = re.findall(r"[a-z]+", folded)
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

    - New Concept Creation (``old_node is None``): ALWAYS escalates to Tier B Steward
      under strict fail-closed Bounded Autonomy.
    - Tier A (Auto-Approved): strictly bidirectional semantic entailment
      (orthographic/formatting normalization or explicitly labelled non-deontic clarification
      annotations) introducing ZERO numbers, negations, waivers, discretion/modal shifts,
      attester changes, or 1-2 hop topological modifications.
    - Tier B (Steward Required): any other change fails closed to human steward approval.
    """
    impacted_neighbors = _collect_two_hop_neighbors(new_node.path, graph_nodes)
    if old_node is None:
        return SemanticImpactAssessment(
            tier=GovernanceTier.TIER_B_STEWARD,
            nli_relation="State-Creation (Fail-Closed)",
            reasons=[
                "Creating a new canonical concept node always requires Tier B Steward authorization"
            ],
            impacted_neighbors=impacted_neighbors,
        )

    reasons: list[str] = []
    old_fm = old_node.frontmatter
    new_fm = new_node.frontmatter

    # 1. Check structural, lifecycle, and pinned WebAssembly attester frontmatter invariants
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
        if old_att.runtime != new_att.runtime:
            reasons.append("attester.runtime modified")
        if old_att.computation != new_att.computation:
            reasons.append("attester.computation binary path modified")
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
        reasons.append("deontic, normative, negation, discretion, or waiver operator altered in body")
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
    """Enforces Fail-Closed Bounded Autonomy, Hermetic Wasmtime Attesters, CAS, and Zero-Trust Signing."""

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
        self.strict_zero_trust_steward = (
            strict_zero_trust_steward or is_production_security_profile()
        )
        self.pending_proposals: dict[str, tuple[ProposalContract, SemanticImpactAssessment]] = {}
        self.audit_trail: list[dict[str, Any]] = []

    def _append_audit(self, entry: dict[str, Any]) -> None:
        self.audit_trail.append(entry)
        if len(self.audit_trail) > MAX_AUDIT_TRAIL:
            del self.audit_trail[: len(self.audit_trail) - MAX_AUDIT_TRAIL]

    def execute_attester(self, node: ConceptNode) -> tuple[bool, str]:
        """Public entry point executing hash-pinned, hermetic WebAssembly (wasmtime) validation."""
        return execute_wasm_attester(node, self.bundle_dir)

    def _build_delta_transition(
        self,
        *,
        proposal: ProposalContract,
        assessment: SemanticImpactAssessment,
        approved_by: str,
        signing_key_id: str,
        expected_prev_hash: str | None = None,
    ) -> tuple[ConceptNode, dict[str, str], str, TemporalDeltaRecord]:
        """Unified pre-commit builder shared by out-of-band challenges and ledger commits."""
        node = proposal.concept_node.model_copy(deep=True)
        node.path = validate_safe_concept_path(node.path, self.bundle_dir)
        node.frontmatter.epistemic_status = EpistemicStatus.ASSERTED
        node.frontmatter.verified = approved_by
        if node.frontmatter.attester is not None:
            node.frontmatter.attester.attester = signing_key_id

        bundle_hashes = {
            p: compute_node_digest(n) for p, n in self.nodes_by_path.items()
        }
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
            approved_by=approved_by,
            rationale=proposal.rationale,
            diff=proposal.diff,
            signing_key_id=signing_key_id,
            expected_prev_hash=expected_prev_hash,
        )
        return node, bundle_hashes, delta_id, unsigned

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
        self._append_audit(
            {
                "proposal_id": proposal.proposal_id,
                "state": GovernanceState.VALIDATED.value,
                "tier": assessment.tier.value,
                "nli_relation": assessment.nli_relation,
                "reasons": assessment.reasons,
            }
        )

        if assessment.tier == GovernanceTier.TIER_B_STEWARD:
            if len(self.pending_proposals) >= MAX_PENDING_PROPOSALS:
                oldest_pid = next(iter(self.pending_proposals))
                self.pending_proposals.pop(oldest_pid, None)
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
            if is_production_security_profile():
                raise NegativeAuthorityViolation(
                    "Production Zero-Trust profile requires KMS-injected Tier A signing key; "
                    "deterministic test key derivation is prohibited"
                )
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
        """Compute exact RFC 8785 Eq. (1a) delta_sha256 challenge for out-of-band KMS/WebCrypto signing."""
        if proposal_id not in self.pending_proposals:
            raise KeyError(f"Unknown or already processed proposal_id: {proposal_id}")
        proposal, assessment = self.pending_proposals[proposal_id]
        domain = proposal.concept_node.frontmatter.canonical_domain
        resolved_key_id = signing_key_id or f"did:web:{domain}#k2026-risk-board"
        if "k2026-auto-attester" in resolved_key_id:
            raise NegativeAuthorityViolation(
                "Negative allocation of authority: #k2026-auto-attester cannot sign Tier B challenges"
            )

        _, _, _, unsigned = self._build_delta_transition(
            proposal=proposal,
            assessment=assessment,
            approved_by=steward_id,
            signing_key_id=resolved_key_id,
        )
        return {
            "proposal_id": proposal_id,
            "delta_id": unsigned.delta_id,
            "prev_delta_sha256": unsigned.prev_delta_sha256,
            "bundle_merkle_root": unsigned.bundle_merkle_root,
            "concept_content_sha256": unsigned.concept_content_sha256,
            "delta_sha256": unsigned.delta_sha256,
            "signing_key_id": resolved_key_id,
        }

    def approve_tier_b_proposal(
        self,
        proposal_id: str,
        *,
        steward_id: str,
        steward_private_key: Any | None = None,
        ed25519_signature: str | None = None,
        attempted_key_id: str | None = None,
        expected_prev_hash: str | None = None,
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
            expected_prev_hash=expected_prev_hash,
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
        expected_prev_hash: str | None = None,
    ) -> GovernanceOutcome:
        attester_ok, attester_msg = self.execute_attester(proposal.concept_node)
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

        cas_prev = expected_prev_hash if expected_prev_hash is not None else self.ledger.head_hash
        node, bundle_hashes, delta_id, candidate_delta = self._build_delta_transition(
            proposal=proposal,
            assessment=assessment,
            approved_by=approved_by,
            signing_key_id=signing_key_id,
            expected_prev_hash=cas_prev,
        )

        if ed25519_signature is not None:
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
            expected_prev_hash=cas_prev,
        )

        self.nodes_by_path[node.path] = node
        if self.bundle_dir is not None:
            serialized = serialize_concept_markdown(node)
            target = (self.bundle_dir / node.path).resolve()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(serialized, encoding="utf-8")
            # Persist deduplicated Content-Addressable Snapshot object (.okf/objects/<sha256>.md)
            obj_dir = self.bundle_dir / ".okf" / "objects"
            obj_dir.mkdir(parents=True, exist_ok=True)
            obj_file = obj_dir / f"{delta.concept_content_sha256}.md"
            if not obj_file.exists():
                obj_file.write_text(serialized, encoding="utf-8")
            self.ledger.save(self.bundle_dir / "log.md")

        self._append_audit(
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
