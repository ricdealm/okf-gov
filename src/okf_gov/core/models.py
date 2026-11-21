"""Pydantic domain models for OKF v0.2 + OKF-Gov Two-Tier Verification and Governance."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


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


class AttesterContract(BaseModel):
    """OKF v0.2 Attested Computation binding metrics/rules to hash-pinned WebAssembly validators."""

    runtime: str = "wasm32-wasi"
    parameters: dict[str, Any] = Field(default_factory=dict)
    computation: str
    computation_sha256: str | None = None
    executor: str = "wasmtime-hermetic-runner"
    attester: str


class SourceRecord(BaseModel):
    """Source credibility and freshness metadata."""

    author: str
    last_modified: str
    usage_count: int = 0
    license: str | None = None
    usage_window: str | None = None


class ConceptFrontmatter(BaseModel):
    """OKF v0.2 + OKF-Gov Tier 2a lightweight YAML frontmatter contract.

    Uses ``extra='allow'`` to preserve custom producer-defined keys across
    lossless push/pull round-trips.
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
    """Tier 2b strictly append-only Merkle Temporal Delta entry stored in ``log.md``."""

    delta_id: str
    concept_path: str
    effective_from: str
    effective_until: str | None = None
    prev_delta_sha256: str
    bundle_merkle_root: str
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
    """In-memory representation of a loaded OKF-Gov repository."""

    bundle_dir: Path
    manifest: OkfDomainManifest
    dns_txt_record: str
    nodes: dict[str, ConceptNode]
    index_summaries: dict[str, str]
    ledger: Any
