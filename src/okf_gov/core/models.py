"""Pydantic domain models for the OKF-Gov Alpha Profile (100% pure OKF v0.2 concepts + cryptographic sidecar)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


from okf_gov.core.config import utc_now_iso


class EpistemicStatus(str, Enum):
    """Orthogonal epistemic status classification (Jorgensen & Ma, 2026)."""

    ASSERTED = "asserted"
    OBSERVED = "observed"
    INFERRED = "inferred"
    PROPOSED = "proposed"
    INVALIDATED = "invalidated"


class GovernanceState(str, Enum):
    """Five-stage Bounded-Autonomy execution lifecycle (Section 2.4 & 3.3)."""

    PROPOSED = "proposed"
    VALIDATED = "validated"
    AUTHORISED = "authorised"
    EXECUTED = "executed"
    OBSERVED = "observed"


class GovernanceTier(str, Enum):
    """Fail-closed Tier A (structural maintenance only) vs. Tier B (all substantive mutations)."""

    TIER_A = "Tier A"
    TIER_B = "Tier B"


class DeltaType(str, Enum):
    """Immutable bitemporal delta operation type (effective_until derived dynamically)."""

    UPSERT = "upsert"
    REVOKE = "revoke"


class AttesterContract(BaseModel):
    """Native OKF v0.2 declarative Attested Computation contract (CEL or JSON/YAML Schema)."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    runtime: str = "cel"
    expression: str | None = None
    schema_rules: dict[str, Any] | None = Field(default=None, alias="schema")
    parameters: dict[str, Any] = Field(default_factory=dict)
    executor: str | None = None
    attester: str


class SourceRecord(BaseModel):
    """OKF v0.2 source provenance and freshness entry.

    Volatile operational telemetry (e.g., ``usage_count``) is prohibited inside signed
    canonical Markdown files and belongs strictly in external ephemeral indexes.
    """

    model_config = ConfigDict(extra="allow")

    author: str
    last_modified: str
    license: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _reject_volatile_telemetry(cls, data: Any) -> Any:
        if isinstance(data, dict) and "usage_count" in data:
            raise ValueError(
                "Volatile telemetry field 'usage_count' is prohibited inside canonical "
                "OKF concept files; store usage counters in external ephemeral indexes."
            )
        return data


class ConceptFrontmatter(BaseModel):
    """100% Pure OKF v0.2 YAML frontmatter contract (Appendix A.2, zero cryptographic clutter).

    - Canonical asserted ``<concept>.md`` files carry zero hashes or ledger pointers.
    - Uses ``extra='allow'`` to guarantee lossless round-trip preservation of custom
      producer-defined keys (e.g., Dataplex metadata).
    - ``epistemic_status`` is omitted in canonical files (tracked authoritatively in
      ``.okf/ledger.jsonl``) and set explicitly to ``proposed`` on Skill Plugin PR drafts.
    """

    model_config = ConfigDict(extra="allow")

    type: str
    title: str | None = None
    status: str = "active"
    stale_after: str | None = None
    generated: str | None = None
    verified: str | None = None
    sources: list[SourceRecord] = Field(default_factory=list)
    attester: AttesterContract | None = None
    tags: list[str] = Field(default_factory=list)
    resource: str | None = None
    epistemic_status: EpistemicStatus | None = None

    @model_validator(mode="before")
    @classmethod
    def _reject_volatile_or_crypto_clutter(cls, data: Any) -> Any:
        if isinstance(data, dict) and "usage_count" in data:
            raise ValueError(
                "Volatile telemetry field 'usage_count' is prohibited inside canonical "
                "OKF concept frontmatter."
            )
        return data


class Triplet(BaseModel):
    """Normalized relational assertion extracted from a concept node."""

    subject: str
    predicate: str
    obj: str
    concept_path: str
    canonical_domain: str = ""
    epistemic_status: EpistemicStatus = EpistemicStatus.ASSERTED
    delta_id: str = "uncommitted"
    effective_from: str = "1970-01-01T00:00:00Z"
    source_type: str = "canonical"


class ConceptNode(BaseModel):
    """Atomic conceptual Markdown node mapped as a vertex in TAG G = (V, E)."""

    path: str
    frontmatter: ConceptFrontmatter
    body: str
    links: list[str] = Field(default_factory=list)
    triplets: list[Triplet] = Field(default_factory=list)


class TemporalDeltaRecord(BaseModel):
    """Append-only cryptographic sidecar entry in ``.okf/ledger.jsonl`` (Eq. 1a & Appendix A.4).

    Exact 15-field RFC 8785 (JCS) signed preimage separating transaction time (``recorded_at``)
    from valid time (``effective_from``). Half-open validity intervals ``[effective_from, effective_until)``
    are derived dynamically at query time from subsequent superseding or revoking deltas.
    """

    delta_id: str
    concept_path: str
    delta_type: DeltaType = DeltaType.UPSERT
    effective_from: str
    recorded_at: str
    supersedes_delta_id: str | None = None
    content_sha256: str
    prev_delta_sha256: str
    epistemic_status: EpistemicStatus
    governance_tier: GovernanceTier
    author: str
    proposed_by: str
    approved_by: str | None = None
    rationale: str = ""
    signing_key_id: str = ""
    delta_sha256: str = ""
    ed25519_signature: str = ""


class ManifestKeyEntry(BaseModel):
    """Authorized Ed25519 public key entry inside ``.well-known/okf-manifest.json`` (Appendix A.1)."""

    key_id: str
    algorithm: str = "Ed25519"
    role_scope: str
    public_key: str
    valid_from: str = Field(default_factory=utc_now_iso)
    revoked_at: str | None = None

    @property
    def tier_authority(self) -> GovernanceTier:
        """Derive authoritative governance tier from ``role_scope`` without extra manifest clutter."""
        scope_lower = self.role_scope.lower()
        if "tier b" in scope_lower or "steward" in scope_lower or "board" in scope_lower:
            return GovernanceTier.TIER_B
        return GovernanceTier.TIER_A


class OkfDomainManifest(BaseModel):
    """Lightweight Domain Key Discovery Manifest (``.well-known/okf-manifest.json``, Appendix A.1)."""

    canonical_domain: str
    keys: list[ManifestKeyEntry] = Field(default_factory=list)

    def list_active_keys(
        self,
        tier: GovernanceTier | None = None,
        *,
        at_time: str | None = None,
    ) -> list[ManifestKeyEntry]:
        """Return non-revoked manifest keys (optionally filtered by governance tier and validity time)."""
        active: list[ManifestKeyEntry] = []
        for entry in self.keys:
            if tier is not None and entry.tier_authority != tier:
                continue
            if entry.revoked_at is not None:
                if at_time is None or at_time >= entry.revoked_at:
                    continue
            if at_time is not None and entry.valid_from and at_time < entry.valid_from:
                continue
            active.append(entry)
        return active

    def resolve_active_key_id(
        self,
        tier: GovernanceTier,
        *,
        at_time: str | None = None,
    ) -> str | None:
        """Resolve the primary active signing key ID for ``tier`` directly from the manifest."""
        candidates = self.list_active_keys(tier=tier, at_time=at_time)
        return candidates[0].key_id if candidates else None


@dataclass
class LoadedOkfBundle:
    """In-memory representation of a loaded OKF-Gov Alpha repository."""

    bundle_dir: Path
    manifest: OkfDomainManifest
    nodes: dict[str, ConceptNode]
    index_summaries: dict[str, str]
    ledger: Any
    template_spec: Any = None
