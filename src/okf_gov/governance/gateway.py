"""Fail-Closed Bounded-Autonomy Control Plane: Pure Deterministic AST Tier A/B Gate & Native OKF v0.2 Attesters (Section 3.3)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from okf_gov.core.cel_attester import execute_attester_contract
from okf_gov.core.crypto import (
    derive_ed25519_keypair,
    sign_digest_hex,
    verify_delta_with_manifest,
)
from okf_gov.core.index_builder import (
    INDEX_TEMPLATE_REL_PATH,
    IndexTemplateSpec,
    is_template_only_index_update,
    load_index_template_spec,
    write_progressive_indexes,
)
from okf_gov.core.ledger import (
    MD_LINK_RE,
    SidecarLedger,
    extract_relative_links,
    parse_markdown_ast_blocks,
    resolve_link_path,
    serialize_concept_markdown,
)
from okf_gov.core.models import (
    ActorEvent,
    ConceptNode,
    DeltaType,
    EpistemicStatus,
    GovernanceState,
    GovernanceTier,
    OkfDomainManifest,
    TemporalDeltaRecord,
    has_verification,
    normalize_actor_id,
)
from okf_gov.core.security import (
    PathConfinementError,
    is_production_security_profile,
    validate_safe_concept_path,
)

MAX_PENDING_PROPOSALS = 500
MAX_AUDIT_TRAIL = 5_000


class NegativeAuthorityViolation(PermissionError):
    """Raised when an agent, path, or Tier A automation key violates negative allocation of authority."""


class ProposalContract(BaseModel):
    """Typed unsigned proposal emitted by the Skill Plugin (always ``proposed``, never ``asserted``)."""

    proposal_id: str
    concept_node: ConceptNode
    proposed_by: str
    author: str
    rationale: str
    effective_from: str
    recorded_at: str | None = None
    delta_type: DeltaType = DeltaType.UPSERT
    allow_bitemporal_override: bool = False
    moved_paths: dict[str, str] = Field(default_factory=dict)


@dataclass
class StructuralDiffAssessment:
    """Deterministic AST classification outcome (zero probabilistic NLI)."""

    tier: GovernanceTier
    classification: str
    reasons: list[str]
    impacted_neighbors: list[str] = field(default_factory=list)


@dataclass
class GovernanceOutcome:
    """Outcome across the 5 Bounded-Autonomy lifecycle states (proposed -> validated -> authorised -> executed -> observed)."""

    proposal_id: str
    workflow_state: GovernanceState
    governance_tier: GovernanceTier
    epistemic_status: EpistemicStatus
    classification: str
    auto_approved: bool
    reasons: list[str]
    delta_record: TemporalDeltaRecord | None = None
    attester_passed: bool | None = None


def _normalize_whitespace_preserve_words(text: str) -> str:
    """Collapse purely formatting whitespace/line-ending variance without altering any word, punctuation, or number."""
    lines = [" ".join(ln.split()) for ln in text.replace("\r\n", "\n").splitlines()]
    return "\n".join(ln for ln in lines if ln)


def _strip_link_targets_for_prose_check(body: str) -> str:
    """Replace Markdown ``[label](target)`` with ``[label](<LINK>)`` to test whether only link hrefs changed."""
    def _repl(match: re.Match[str]) -> str:
        label, target = match.group(1), match.group(2).strip()
        if target.startswith(("http://", "https://", "mailto:")):
            return match.group(0)
        return f"[{label}](<REL_LINK>)"

    return _normalize_whitespace_preserve_words(MD_LINK_RE.sub(_repl, body))


def _canonical_frontmatter_for_diff(node: ConceptNode) -> dict[str, Any]:
    """Compare semantic OKF v0.2 frontmatter fields (ignoring transient PR proposal flags)."""
    dumped = node.frontmatter.model_dump(mode="json", by_alias=True, exclude_none=True)
    # Ignore transient ingestion-proposal markers when comparing against existing canonical node
    dumped.pop("epistemic_status", None)
    dumped.pop("verified", None)
    dumped.pop("generated", None)
    if dumped.get("tags") == []:
        dumped.pop("tags", None)
    if dumped.get("sources") == []:
        dumped.pop("sources", None)
    if isinstance(dumped.get("attester"), dict) and dumped["attester"].get("parameters") == {}:
        dumped["attester"].pop("parameters", None)
    return dumped


def _collect_two_hop_neighbors(
    concept_path: str, graph_nodes: dict[str, ConceptNode]
) -> list[str]:
    neighbors: set[str] = set()
    first_hop: set[str] = set()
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


def classify_structural_vs_substantive_change(
    old_node: ConceptNode | None,
    new_node: ConceptNode,
    graph_nodes: dict[str, ConceptNode],
    *,
    delta_type: DeltaType = DeltaType.UPSERT,
    moved_paths: dict[str, str] | None = None,
) -> StructuralDiffAssessment:
    """Pure fail-closed deterministic Markdown AST classifier (Section 3.3, zero probabilistic NLI).

    - **Tier A (Non-Substantive Structural Maintenance Only):**
      1. Pure non-factual operational formatting (whitespace / line-ending / YAML key-order
         normalization where semantic frontmatter, prose, numbers, AST blocks, and resolved
         links are 100% identical).
      2. Broken relative Markdown path repair after a file move (when prose/frontmatter/labels
         are 100% identical and every changed relative link replaces a broken target with a
         valid existing target).
      *(Template-only ``index.md`` regeneration is handled by ``validate_index_mutation``.)*
    - **Tier B (All Substantive Content or Topological Mutations):**
      Creation of any new concept, revocation, or **any** modification to concept prose,
      numerical bounds, temporal validity (``stale_after``), ``status``, ``attester``,
      ``sources``, custom metadata, or relational hyperlinks fails closed to Tier B.
    """
    impacted = _collect_two_hop_neighbors(new_node.path, graph_nodes)

    if delta_type == DeltaType.REVOKE:
        return StructuralDiffAssessment(
            tier=GovernanceTier.TIER_B,
            classification="Concept-Revocation",
            reasons=["Concept revocation always requires Tier B Steward authorization"],
            impacted_neighbors=impacted,
        )

    if old_node is None:
        return StructuralDiffAssessment(
            tier=GovernanceTier.TIER_B,
            classification="New-Concept-Creation",
            reasons=["Creating a new canonical concept always requires Tier B Steward authorization"],
            impacted_neighbors=impacted,
        )

    reasons: list[str] = []
    old_fm = _canonical_frontmatter_for_diff(old_node)
    new_fm = _canonical_frontmatter_for_diff(new_node)
    if old_fm != new_fm:
        changed_keys = sorted(
            k for k in (set(old_fm) | set(new_fm)) if old_fm.get(k) != new_fm.get(k)
        )
        reasons.append(f"Substantive YAML frontmatter fields mutated: {changed_keys}")

    old_prose = _normalize_whitespace_preserve_words(old_node.body)
    new_prose = _normalize_whitespace_preserve_words(new_node.body)
    old_ast = parse_markdown_ast_blocks(old_node.body)
    new_ast = parse_markdown_ast_blocks(new_node.body)

    # Exact operational formatting normalization (zero prose, AST, or link changes)
    if not reasons and old_prose == new_prose and old_ast == new_ast:
        return StructuralDiffAssessment(
            tier=GovernanceTier.TIER_A,
            classification="Tier-A-Formatting-Only",
            reasons=[
                "Non-factual operational formatting normalization (100% identical prose, AST, and links)"
            ],
            impacted_neighbors=[],
        )

    # Check if ONLY broken relative Markdown link hrefs were repaired after a file move
    if (
        not reasons
        and old_ast == new_ast
        and _strip_link_targets_for_prose_check(old_node.body)
        == _strip_link_targets_for_prose_check(new_node.body)
    ):
        old_rel_links = [
            resolve_link_path(old_node.path, lnk) for lnk in extract_relative_links(old_node.body)
        ]
        new_rel_links = [
            resolve_link_path(new_node.path, lnk) for lnk in extract_relative_links(new_node.body)
        ]
        if len(old_rel_links) == len(new_rel_links) and old_rel_links != new_rel_links:
            moves = moved_paths or {}
            all_valid_repairs = True
            repaired_pairs: list[str] = []
            for old_target, new_target in zip(old_rel_links, new_rel_links):
                if old_target == new_target:
                    continue
                is_broken_old = old_target not in graph_nodes
                is_explicit_move = moves.get(old_target) == new_target
                is_valid_new = new_target in graph_nodes
                if (is_broken_old or is_explicit_move) and is_valid_new:
                    repaired_pairs.append(f"{old_target} -> {new_target}")
                else:
                    all_valid_repairs = False
                    break
            if all_valid_repairs and repaired_pairs:
                return StructuralDiffAssessment(
                    tier=GovernanceTier.TIER_A,
                    classification="Tier-A-Broken-Link-Repair",
                    reasons=[
                        "Broken relative link repair with zero prose or claim changes: "
                        + ", ".join(repaired_pairs)
                    ],
                    impacted_neighbors=[],
                )
        reasons.append("Relational hyperlink topology mutated (non-repair link change)")

    if old_prose != new_prose and not reasons:
        reasons.append("Concept Markdown prose, numerical values, or structural AST content modified")

    return StructuralDiffAssessment(
        tier=GovernanceTier.TIER_B,
        classification="Substantive-Content-Mutation",
        reasons=reasons or ["Substantive mutation escalated fail-closed to Tier B"],
        impacted_neighbors=impacted,
    )


class GovernanceGateway:
    """Enforces Bounded Autonomy, 5-State Lifecycle, Pure Deterministic Tier A/B Gate, and Native OKF v0.2 Attesters."""

    def __init__(
        self,
        bundle_dir: Path | None = None,
        manifest: OkfDomainManifest | None = None,
        ledger: SidecarLedger | None = None,
        nodes_by_path: dict[str, ConceptNode] | None = None,
        *,
        strict_zero_trust_steward: bool = False,
        index_summaries: dict[str, str] | None = None,
        template_spec: IndexTemplateSpec | None = None,
    ) -> None:
        self.bundle_dir = bundle_dir
        self.manifest = manifest
        self.ledger = ledger or SidecarLedger(bundle_dir=bundle_dir)
        self.nodes_by_path: dict[str, ConceptNode] = dict(nodes_by_path or {})
        self.index_summaries: dict[str, str] = dict(index_summaries or {})
        self.template_spec = template_spec or load_index_template_spec(bundle_dir)
        self.strict_zero_trust_steward = (
            strict_zero_trust_steward or is_production_security_profile()
        )
        self.pending_proposals: dict[str, tuple[ProposalContract, StructuralDiffAssessment]] = {}
        self.audit_trail: list[dict[str, Any]] = []

    def _append_audit(self, entry: dict[str, Any]) -> None:
        self.audit_trail.append(entry)
        if len(self.audit_trail) > MAX_AUDIT_TRAIL:
            del self.audit_trail[: len(self.audit_trail) - MAX_AUDIT_TRAIL]

    def execute_attester(self, node: ConceptNode) -> tuple[bool, str]:
        """Execute native OKF v0.2 declarative attester (CEL or JSON/YAML Schema)."""
        return execute_attester_contract(node)

    def validate_index_mutation(
        self, index_rel_path: str, candidate_text: str
    ) -> tuple[GovernanceTier, str]:
        """Enforce generalizable template-driven ``index.md`` Tier A policy.

        - Mutating ``.okf/index_template.yaml`` ALWAYS escalates to Tier B.
        - Mutating ``index.md`` or ``<dir>/index.md`` passes Tier A iff the candidate equals
          the exact deterministic rendering of verified concepts under ``self.template_spec``.
        """
        cleaned = index_rel_path.strip().lstrip("/")
        if cleaned == INDEX_TEMPLATE_REL_PATH:
            return (
                GovernanceTier.TIER_B,
                f"Modifying {INDEX_TEMPLATE_REL_PATH} changes repository governance policy and requires Tier B Steward approval",
            )
        domain = self.manifest.canonical_domain if self.manifest else "local.okf"
        if is_template_only_index_update(
            cleaned,
            self.nodes_by_path,
            candidate_text,
            canonical_domain=domain,
            template_spec=self.template_spec,
        ):
            return (
                GovernanceTier.TIER_A,
                f"Deterministic template-only regeneration of {cleaned} from verified concepts",
            )
        return (
            GovernanceTier.TIER_B,
            f"Free-text or non-template edit to {cleaned} failed closed to Tier B Steward review",
        )

    def _prepare_canonical_node(
        self,
        node: ConceptNode,
        *,
        verified_by: str,
        recorded_at: str,
        delta_type: DeltaType,
        governance_tier: GovernanceTier = GovernanceTier.TIER_B,
        prior_node: ConceptNode | None = None,
        proposed_by: str | None = None,
    ) -> ConceptNode:
        """Produce a 100% pure OKF v0.3 canonical ConceptNode (zero cryptographic clutter in YAML)."""
        clean = node.model_copy(deep=True)
        clean.frontmatter.epistemic_status = None  # Authoritatively tracked in .okf/ledger.jsonl
        default_scheme = "process" if governance_tier == GovernanceTier.TIER_A else "human"
        actor = normalize_actor_id(verified_by, default_scheme=default_scheme)

        if governance_tier == GovernanceTier.TIER_A and prior_node is not None:
            # Tier A structural maintenance preserves prior generated.at and human-reviewed trust tier
            clean.frontmatter.generated = prior_node.frontmatter.generated
            prior_ver = prior_node.frontmatter.verified
            events: list[ActorEvent] = []
            if isinstance(prior_ver, list):
                events = [ev.model_copy(deep=True) for ev in prior_ver]
            elif isinstance(prior_ver, ActorEvent):
                events = [prior_ver.model_copy(deep=True)]
            elif isinstance(prior_ver, str) and prior_ver.strip():
                events = [
                    ActorEvent(
                        by=normalize_actor_id(prior_ver, default_scheme="human"),
                        at=recorded_at,
                    )
                ]
            events.append(ActorEvent(by=actor, at=recorded_at))
            clean.frontmatter.verified = events
        else:
            gen = clean.frontmatter.generated
            if isinstance(gen, str) and gen.strip():
                clean.frontmatter.generated = ActorEvent(by=gen.strip(), at=recorded_at)
            elif gen is None and proposed_by:
                clean.frontmatter.generated = ActorEvent(by=proposed_by, at=recorded_at)
            clean.frontmatter.verified = [ActorEvent(by=actor, at=recorded_at)]

        if delta_type == DeltaType.REVOKE:
            clean.frontmatter.status = "revoked"
        return clean

    def _persist_committed_state(
        self,
        canonical_node: ConceptNode,
        delta_type: DeltaType,
    ) -> None:
        if delta_type == DeltaType.REVOKE:
            self.nodes_by_path.pop(canonical_node.path, None)
            if self.bundle_dir is not None:
                target = self.bundle_dir / canonical_node.path
                if target.exists():
                    target.unlink()
        else:
            self.nodes_by_path[canonical_node.path] = canonical_node
            if self.bundle_dir is not None:
                target = self.bundle_dir / canonical_node.path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(serialize_concept_markdown(canonical_node), encoding="utf-8")

        domain = self.manifest.canonical_domain if self.manifest else "local.okf"
        if self.bundle_dir is not None:
            self.index_summaries = write_progressive_indexes(
                self.bundle_dir,
                self.nodes_by_path,
                canonical_domain=domain,
                template_spec=self.template_spec,
            )
            self.ledger.save(self.bundle_dir)

    def submit_proposal(self, proposal: ProposalContract) -> GovernanceOutcome:
        """Process a Skill Plugin PR proposal across states: proposed -> validated -> [authorised/executed/observed]."""
        node = proposal.concept_node
        try:
            safe_path = validate_safe_concept_path(node.path, self.bundle_dir)
        except PathConfinementError as exc:
            raise NegativeAuthorityViolation(f"Unsafe concept path rejected: {exc}") from exc
        node.path = safe_path

        # Negative Allocation of Authority: producer proposals can NEVER self-promote to asserted
        if node.frontmatter.epistemic_status == EpistemicStatus.ASSERTED:
            raise NegativeAuthorityViolation(
                "Skill Plugin proposal attempted to self-promote epistemic_status='asserted'"
            )
        if has_verification(node.frontmatter):
            raise NegativeAuthorityViolation(
                "Skill Plugin proposal attempted to forge a non-null 'verified' field"
            )
        node.frontmatter.epistemic_status = EpistemicStatus.PROPOSED

        # Stage: validated — run native OKF v0.2 declarative attester contract
        has_attester = node.frontmatter.attester is not None
        attester_ok, attester_msg = self.execute_attester(node)
        if not attester_ok:
            outcome = GovernanceOutcome(
                proposal_id=proposal.proposal_id,
                workflow_state=GovernanceState.PROPOSED,
                governance_tier=GovernanceTier.TIER_B,
                epistemic_status=EpistemicStatus.PROPOSED,
                classification="Attester-Validation-Failed",
                auto_approved=False,
                reasons=[attester_msg],
                delta_record=None,
                attester_passed=False,
            )
            self._append_audit(
                {
                    "event": "attester_rejected",
                    "proposal_id": proposal.proposal_id,
                    "concept_path": safe_path,
                    "reason": attester_msg,
                }
            )
            return outcome
        resolved_attester_passed: bool | None = True if has_attester else None

        old_node = self.nodes_by_path.get(safe_path)
        assessment = classify_structural_vs_substantive_change(
            old_node,
            node,
            self.nodes_by_path,
            delta_type=proposal.delta_type,
            moved_paths=proposal.moved_paths,
        )

        # Tier B: fail closed and lock proposal awaiting accountable human steward review
        if assessment.tier == GovernanceTier.TIER_B:
            if len(self.pending_proposals) >= MAX_PENDING_PROPOSALS:
                oldest_key = next(iter(self.pending_proposals))
                self.pending_proposals.pop(oldest_key, None)
            self.pending_proposals[proposal.proposal_id] = (proposal, assessment)
            self._append_audit(
                {
                    "event": "escalated_tier_b",
                    "proposal_id": proposal.proposal_id,
                    "concept_path": safe_path,
                    "classification": assessment.classification,
                    "reasons": assessment.reasons,
                }
            )
            return GovernanceOutcome(
                proposal_id=proposal.proposal_id,
                workflow_state=GovernanceState.VALIDATED,
                governance_tier=GovernanceTier.TIER_B,
                epistemic_status=EpistemicStatus.PROPOSED,
                classification=assessment.classification,
                auto_approved=False,
                reasons=assessment.reasons,
                delta_record=None,
                attester_passed=resolved_attester_passed,
            )

        # Tier A: strictly non-substantive structural maintenance signed with restricted CI key
        assert self.manifest is not None, "Domain manifest required to commit Tier A delta"
        domain = self.manifest.canonical_domain
        ci_key_id = self.manifest.resolve_active_key_id(GovernanceTier.TIER_A)
        if not ci_key_id:
            raise NegativeAuthorityViolation(
                "No active Tier A structural automation key is configured in .well-known/okf-manifest.json"
            )
        priv_ci, _, _ = derive_ed25519_keypair(domain, ci_key_id)
        rec_ts = proposal.recorded_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        canonical_node = self._prepare_canonical_node(
            node,
            verified_by="process:ci-structural-automation",
            recorded_at=rec_ts,
            delta_type=proposal.delta_type,
            governance_tier=GovernanceTier.TIER_A,
            prior_node=old_node,
            proposed_by=proposal.proposed_by,
        )
        delta_id = f"delta-{proposal.effective_from[:10]}-{len(self.ledger.records) + 1:04d}"
        rec = self.ledger.append_signed_delta(
            delta_id=delta_id,
            concept_node=canonical_node,
            effective_from=proposal.effective_from,
            recorded_at=rec_ts,
            governance_tier=GovernanceTier.TIER_A,
            author=proposal.author,
            proposed_by=proposal.proposed_by,
            approved_by="process:ci-structural-automation",
            rationale=proposal.rationale,
            signing_key_id=ci_key_id,
            private_key=priv_ci,
            manifest=self.manifest,
            delta_type=proposal.delta_type,
            allow_bitemporal_override=False,
            bundle_dir=self.bundle_dir,
        )
        self._persist_committed_state(canonical_node, proposal.delta_type)
        self._append_audit(
            {
                "event": "committed_tier_a",
                "proposal_id": proposal.proposal_id,
                "delta_id": rec.delta_id,
                "concept_path": safe_path,
                "classification": assessment.classification,
            }
        )
        return GovernanceOutcome(
            proposal_id=proposal.proposal_id,
            workflow_state=GovernanceState.OBSERVED,
            governance_tier=GovernanceTier.TIER_A,
            epistemic_status=EpistemicStatus.ASSERTED,
            classification=assessment.classification,
            auto_approved=True,
            reasons=assessment.reasons,
            delta_record=rec,
            attester_passed=resolved_attester_passed,
        )

    def prepare_tier_b_signing_payload(
        self,
        proposal_id: str,
        *,
        steward_id: str | None = None,
        signing_key_id: str | None = None,
        recorded_at: str | None = None,
        expected_prev_hash: str | None = None,
    ) -> tuple[TemporalDeltaRecord, str]:
        """Prepare exact 15-field Eq. (1a) unsigned delta for out-of-band Steward Ed25519 signing."""
        if proposal_id not in self.pending_proposals:
            raise KeyError(f"Unknown or already processed proposal_id: {proposal_id!r}")
        resolved_steward = steward_id or (
            f"steward@{self.manifest.canonical_domain}" if self.manifest else "steward@local.okf"
        )
        resolved_key = signing_key_id or (
            self.manifest.resolve_active_key_id(GovernanceTier.TIER_B) if self.manifest else None
        )
        if not resolved_key:
            raise NegativeAuthorityViolation(
                "No active Tier B Steward signing key is configured in .well-known/okf-manifest.json"
            )
        proposal, _ = self.pending_proposals[proposal_id]
        resolved_recorded_at = recorded_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        prior_node = self.nodes_by_path.get(proposal.concept_node.path)
        canonical_node = self._prepare_canonical_node(
            proposal.concept_node,
            verified_by=resolved_steward,
            recorded_at=resolved_recorded_at,
            delta_type=proposal.delta_type,
            governance_tier=GovernanceTier.TIER_B,
            prior_node=prior_node,
            proposed_by=proposal.proposed_by,
        )
        raw_md = (
            serialize_concept_markdown(canonical_node)
            if proposal.delta_type == DeltaType.UPSERT
            else None
        )
        delta_id = f"delta-{proposal.effective_from[:10]}-{len(self.ledger.records) + 1:04d}"
        unsigned = self.ledger.prepare_unsigned_delta(
            delta_id=delta_id,
            concept_path=canonical_node.path,
            raw_markdown=raw_md,
            effective_from=proposal.effective_from,
            recorded_at=resolved_recorded_at,
            governance_tier=GovernanceTier.TIER_B,
            author=proposal.author,
            proposed_by=proposal.proposed_by,
            approved_by=resolved_steward,
            rationale=proposal.rationale,
            signing_key_id=resolved_key,
            delta_type=proposal.delta_type,
            expected_prev_hash=expected_prev_hash,
            allow_bitemporal_override=proposal.allow_bitemporal_override,
        )
        return unsigned, (raw_md or "")

    def approve_tier_b_proposal(
        self,
        proposal_id: str,
        *,
        steward_id: str | None = None,
        signing_key_id: str | None = None,
        ed25519_signature: str | None = None,
        recorded_at: str | None = None,
        expected_prev_hash: str | None = None,
    ) -> GovernanceOutcome:
        """Promote a pending Tier B proposal via accountable Steward Ed25519 signature (authorised -> executed -> observed)."""
        if proposal_id not in self.pending_proposals:
            raise KeyError(f"Unknown or already processed proposal_id: {proposal_id!r}")
        assert self.manifest is not None, "Domain manifest required for Tier B approval"

        resolved_key = signing_key_id or self.manifest.resolve_active_key_id(GovernanceTier.TIER_B)
        if not resolved_key:
            raise NegativeAuthorityViolation(
                "No active Tier B Steward signing key is configured in .well-known/okf-manifest.json"
            )
        resolved_steward = steward_id or f"steward@{self.manifest.canonical_domain}"

        # Enforce negative authority allocation on signing key role_scope
        key_entry = next((k for k in self.manifest.keys if k.key_id == resolved_key), None)
        if key_entry is None:
            raise NegativeAuthorityViolation(
                f"Signing key {resolved_key!r} is not authorized in .well-known/okf-manifest.json"
            )
        if key_entry.tier_authority != GovernanceTier.TIER_B:
            raise NegativeAuthorityViolation(
                f"Tier A automation key {resolved_key!r} cannot authorize a Tier B substantive mutation"
            )

        proposal, assessment = self.pending_proposals[proposal_id]
        resolved_recorded_at = recorded_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        prior_node = self.nodes_by_path.get(proposal.concept_node.path)
        unsigned, raw_md = self.prepare_tier_b_signing_payload(
            proposal_id,
            steward_id=resolved_steward,
            signing_key_id=resolved_key,
            recorded_at=resolved_recorded_at,
            expected_prev_hash=expected_prev_hash,
        )

        if ed25519_signature is not None:
            unsigned.ed25519_signature = ed25519_signature
        else:
            if self.strict_zero_trust_steward:
                raise NegativeAuthorityViolation(
                    "Strict Zero-Trust Steward mode active: server-side signing is disabled; "
                    "supply an out-of-band ed25519_signature over delta_sha256."
                )
            priv_board, _, _ = derive_ed25519_keypair(
                self.manifest.canonical_domain, resolved_key
            )
            unsigned.ed25519_signature = sign_digest_hex(priv_board, unsigned.delta_sha256)

        ver = verify_delta_with_manifest(self.manifest, unsigned)
        if not ver.valid:
            raise NegativeAuthorityViolation(f"Steward signature verification failed: {ver.reason}")

        committed = self.ledger.commit_signed_delta(
            unsigned,
            self.manifest,
            raw_markdown=raw_md if proposal.delta_type == DeltaType.UPSERT else None,
            bundle_dir=self.bundle_dir,
        )
        canonical_node = self._prepare_canonical_node(
            proposal.concept_node,
            verified_by=resolved_steward,
            recorded_at=resolved_recorded_at,
            delta_type=proposal.delta_type,
            governance_tier=GovernanceTier.TIER_B,
            prior_node=prior_node,
            proposed_by=proposal.proposed_by,
        )
        self._persist_committed_state(canonical_node, proposal.delta_type)
        self.pending_proposals.pop(proposal_id, None)

        self._append_audit(
            {
                "event": "committed_tier_b",
                "proposal_id": proposal_id,
                "delta_id": committed.delta_id,
                "concept_path": canonical_node.path,
                "steward_id": resolved_steward,
                "signing_key_id": resolved_key,
            }
        )
        return GovernanceOutcome(
            proposal_id=proposal_id,
            workflow_state=GovernanceState.OBSERVED,
            governance_tier=GovernanceTier.TIER_B,
            epistemic_status=committed.epistemic_status,
            classification=assessment.classification,
            auto_approved=False,
            reasons=[f"Approved and signed out-of-band by {resolved_steward} ({resolved_key})"],
            delta_record=committed,
            attester_passed=(
                True if proposal.concept_node.frontmatter.attester is not None else None
            ),
        )

    def deprecate_and_supersede(
        self,
        old_path: str,
        successor_path: str,
        *,
        effective_from: str,
        steward_id: str | None = None,
        signing_key_id: str | None = None,
        author: str = "Governance Steward",
        proposed_by: str = "okf-gov-lifecycle",
        rationale: str | None = None,
        update_successor_supersedes: bool = True,
        recorded_at: str | None = None,
    ) -> GovernanceOutcome:
        """Tier B operation marking ``old_path`` as ``deprecated`` with ``superseded_by: /<successor_path>``."""
        old_node = self.nodes_by_path.get(old_path)
        if old_node is None:
            raise KeyError(f"Concept not found for deprecation: {old_path!r}")
        if successor_path not in self.nodes_by_path:
            raise KeyError(f"Successor concept not found: {successor_path!r}")

        dep_draft = old_node.model_copy(deep=True)
        dep_draft.frontmatter.status = "deprecated"
        dep_draft.frontmatter.superseded_by = f"/{successor_path.lstrip('/')}"
        dep_draft.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
        dep_draft.frontmatter.verified = None

        pid = f"deprecate-{len(self.ledger.records) + 1:04d}"
        out = self.submit_proposal(
            ProposalContract(
                proposal_id=pid,
                concept_node=dep_draft,
                proposed_by=proposed_by,
                author=author,
                rationale=rationale or f"Deprecated {old_path}; superseded by /{successor_path}",
                effective_from=effective_from,
            )
        )
        if out.governance_tier == GovernanceTier.TIER_B and out.attester_passed is not False:
            out = self.approve_tier_b_proposal(
                pid,
                steward_id=steward_id,
                signing_key_id=signing_key_id,
                recorded_at=recorded_at,
            )

        if update_successor_supersedes:
            from datetime import timedelta as _td
            from okf_gov.core.ledger import parse_iso8601

            succ_node = self.nodes_by_path[successor_path].model_copy(deep=True)
            old_ref = f"/{old_path.lstrip('/')}"
            if old_ref not in succ_node.frontmatter.supersedes:
                succ_node.frontmatter.supersedes.append(old_ref)
                succ_node.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
                succ_node.frontmatter.verified = None
                succ_eff = effective_from
                succ_prior = self.ledger.latest_governing_record(successor_path)
                if succ_prior is not None:
                    eff_dt = parse_iso8601(succ_eff)
                    prior_dt = parse_iso8601(succ_prior.effective_from)
                    if eff_dt <= prior_dt:
                        succ_eff = (prior_dt + _td(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
                succ_pid = f"supersedes-{len(self.ledger.records) + 1:04d}"
                s_out = self.submit_proposal(
                    ProposalContract(
                        proposal_id=succ_pid,
                        concept_node=succ_node,
                        proposed_by=proposed_by,
                        author=author,
                        rationale=f"Recorded supersedes link to {old_ref}",
                        effective_from=succ_eff,
                    )
                )
                if s_out.governance_tier == GovernanceTier.TIER_B and s_out.attester_passed is not False:
                    self.approve_tier_b_proposal(
                        succ_pid,
                        steward_id=steward_id,
                        signing_key_id=signing_key_id,
                        recorded_at=recorded_at,
                    )
        return out


# Backward-compatible alias
DifferentialGovernanceGateway = GovernanceGateway
