"""Pydantic domain models for OKF v0.2/v0.3 + OKF-Gov Domain-Sharded Merkle Ledgers & Two-Tier Attesters."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class EpistemicStatus(str, Enum):
    """Orthogonal epistemic status classification (Jorgensen & Ma, 2026)."""

    ASSERTED = "asserted"
    OBSERVED = "observed"
    INFERRED = "inferred"
    PROPOSED = "proposed"
    INVALIDATED = "invalidated"


class GovernanceState(str, Enum):
    """Five-stage Bounded-Autonomy execution lifecycle."""

    PROPOSED = "PROPOSED"
    VALIDATED = "VALIDATED"
    AUTHORISED = "AUTHORISED"
    EXECUTED = "EXECUTED"
    OBSERVED = "OBSERVED"


class GovernanceTier(str, Enum):
    """Differential semantic-impact governance approval tiers."""

    TIER_A_AUTO = "TIER_A_AUTO"
    TIER_B_STEWARD = "TIER_B_STEWARD"


class DeltaType(str, Enum):
    """Immutable temporal delta operation type (effective_until derived dynamically)."""

    UPSERT = "upsert"
    REVOKE = "revoke"


class AttesterContract(BaseModel):
    """OKF v0.2/v0.3 Two-Tier Attested Computation contract.

    - Default declarative runtime: ``cel`` (Common Expression Language via ``cel-python``).
    - Optional advanced sandboxed runtime: ``wasm32-wasi`` (``wasmtime`` hermetic runner).
    - Extensible to ``opa/rego`` and ``shacl`` in future deployments.
    """

    runtime: str = "cel"
    expression: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    computation: str | None = None
    computation_sha256: str | None = None
    executor: str = "cel-python-runner"
    attester: str


class SourceRecord(BaseModel):
    """Source credibility and freshness metadata.

    Volatile operational telemetry (e.g., ``usage_count``) is explicitly forbidden
    inside signed canonical Markdown files and resides strictly in external ephemeral indexes.
    """

    author: str
    last_modified: str
    license: str | None = None
    usage_window: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _reject_volatile_telemetry(cls, data: Any) -> Any:
        if isinstance(data, dict) and "usage_count" in data:
            raise ValueError(
                "Volatile telemetry field 'usage_count' is prohibited inside signed "
                "canonical Markdown files; store usage counters in external ephemeral read indexes."
            )
        return data


class ConceptFrontmatter(BaseModel):
    """OKF v0.2/v0.3 + OKF-Gov Tier 2a lightweight YAML frontmatter contract.

    Uses ``extra='allow'`` to preserve custom producer-defined keys across lossless
    push/pull round-trips while rejecting volatile telemetry keys.
    """

    model_config = ConfigDict(extra="allow")

    type: str
    title: str | None = None
    resource: str | None = None
    canonical_domain: str = "enterprise.example.com"
    tags: list[str] = Field(default_factory=list)
    epistemic_status: EpistemicStatus = EpistemicStatus.PROPOSED
    status: str = "active"
    generated: str | None = None
    verified: str | None = None
    stale_after: str | None = None
    usage_window: str | None = None
    sources: list[SourceRecord] = Field(default_factory=list)
    attester: AttesterContract | None = None
    content_sha256: str | None = None
    last_delta_id: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _reject_top_level_volatile_telemetry(cls, data: Any) -> Any:
        if isinstance(data, dict) and "usage_count" in data:
            raise ValueError(
                "Volatile telemetry field 'usage_count' is prohibited inside signed "
                "canonical Markdown frontmatter."
            )
        return data


class Triplet(BaseModel):
    """Normalized relational assertion extracted from a concept node."""

    subject: str
    predicate: str
    obj: str
    concept_path: str
    canonical_domain: str
    epistemic_status: EpistemicStatus
    delta_id: str
    effective_from: str
    source_type: str = "canonical"


class ConceptNode(BaseModel):
    """Atomic conceptual Markdown node mapped as a vertex in TAG G = (V, E)."""

    path: str
    frontmatter: ConceptFrontmatter
    body: str
    links: list[str] = Field(default_factory=list)
    triplets: list[Triplet] = Field(default_factory=list)


class FieldDiff(BaseModel):
    """Structured field-level transition in a temporal delta record."""

    field: str
    old_value: Any = None
    new_value: Any = None


class TemporalDeltaRecord(BaseModel):
    """Tier 2b strictly append-only Merkle Temporal Delta entry stored in ``<domain>/log.md``.

    Omits mutable ``effective_until`` from the signed preimage; half-open validity intervals
    ``[effective_from, effective_until)`` are derived dynamically at query time from subsequent
    ``upsert`` or ``revoke`` deltas targeting the same ``concept_path``.
    """

    delta_id: str
    concept_path: str
    delta_type: DeltaType = DeltaType.UPSERT
    supersedes_delta_id: str | None = None
    effective_from: str
    prev_delta_sha256: str
    shard_merkle_root: str
    concept_content_sha256: str
    epistemic_status: EpistemicStatus
    governance_tier: GovernanceTier
    workflow_state: GovernanceState
    author: str
    proposed_by: str
    approved_by: str | None = None
    rationale: str = ""
    diff: list[FieldDiff] = Field(default_factory=list)
    delta_sha256: str = ""
    signing_key_id: str = ""
    ed25519_signature: str = ""
    concept_snapshot: dict[str, Any] | None = None


class ShardHeadSummary(BaseModel):
    """Latest verified head state for a single domain shard ``<domain>/log.md``."""

    domain: str
    head_delta_id: str
    head_delta_sha256: str
    shard_merkle_root: str
    index_sha256: str
    delta_count: int


class RootManifestRecord(BaseModel):
    """Periodic global Bundle Root Manifest (``root_manifest.md``) reconciling all domain shards."""

    manifest_id: str
    generated_at: str
    canonical_domain: str
    bundle_merkle_root: str
    shard_heads: dict[str, ShardHeadSummary] = Field(default_factory=dict)
    external_anchor: dict[str, Any] | None = None
    manifest_sha256: str = ""
    signing_key_id: str = ""
    ed25519_signature: str = ""


class DidWebKeyEntry(BaseModel):
    """Authorized Ed25519 public key entry with temporal PKI lifecycle inside ``.well-known/okf-manifest.json``."""

    key_id: str
    algorithm: str = "Ed25519"
    role_scope: str
    public_key_multibase: str
    tier_authority: GovernanceTier
    valid_from: str = "2025-01-01T00:00:00Z"
    valid_until: str = "2030-01-01T00:00:00Z"
    revoked_at: str | None = None


class OkfDomainManifest(BaseModel):
    """Tier 1 Domain Key Discovery Manifest & DNSSEC TXT anchor."""

    id: str
    canonical_domain: str
    dnssec_txt_anchor: str
    keys: list[DidWebKeyEntry] = Field(default_factory=list)


@dataclass
class LoadedOkfBundle:
    """In-memory representation of a loaded domain-sharded OKF-Gov repository."""

    bundle_dir: Path
    manifest: OkfDomainManifest
    dns_txt_record: str
    nodes: dict[str, ConceptNode]
    index_summaries: dict[str, str]
    ledger: Any
    root_manifest: RootManifestRecord | None = None
