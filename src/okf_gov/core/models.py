"""Pydantic domain models for the OKF-Gov Profile (OKF v0.3 / v0.2 backward-compatible concepts + cryptographic sidecar)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from okf_gov.core.config import utc_now_iso

ACTIVE_CONCEPT_STATUSES = frozenset({"stable", "active"})
KNOWN_CONCEPT_STATUSES = frozenset({"stable", "active", "draft", "deprecated", "revoked"})
FORBIDDEN_CRYPTO_FRONTMATTER_KEYS = frozenset(
    {"content_sha256", "last_delta_id", "prev_delta_sha256", "ed25519_signature"}
)
_PRODUCER_VERSION_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")


def _parse_iso_utc(ts: str) -> datetime | None:
    raw = (ts or "").strip()
    if not raw:
        return None
    try:
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


class TrustTier(str, Enum):
    """Advisory OKF v0.3 concept trust tier derived from latest verification vs. generation."""

    UNVERIFIED = "unverified"
    MACHINE_CONFIRMED = "machine-confirmed"
    HUMAN_REVIEWED = "human-reviewed"


class ActorEvent(BaseModel):
    """OKF v0.3 provenance actor + ISO 8601 timestamp record (``generated`` or ``verified[]``)."""

    model_config = ConfigDict(extra="allow")

    by: str
    at: str

    @field_validator("by", "at")
    @classmethod
    def _non_empty_str(cls, val: str) -> str:
        cleaned = (val or "").strip()
        if not cleaned:
            raise ValueError("ActorEvent 'by' and 'at' fields must be non-empty strings")
        return cleaned


class BundleRootMetadata(BaseModel):
    """OKF v0.3 bundle-root ``index.md`` YAML frontmatter metadata."""

    model_config = ConfigDict(extra="allow")

    okf_version: str = "0.3"
    title: str | None = None
    description: str | None = None
    license: str | None = None


def actor_scheme(actor: str) -> str:
    """Classify an OKF actor identifier (``human:``, ``process:``, ``team:``, ``<producer>/<ver>``, or ``legacy``)."""
    cleaned = (actor or "").strip()
    if cleaned.startswith("human:"):
        return "human"
    if cleaned.startswith("process:"):
        return "process"
    if cleaned.startswith("team:"):
        return "team"
    if _PRODUCER_VERSION_RE.match(cleaned):
        return "producer"
    return "legacy"


def normalize_actor_id(raw: str, *, default_scheme: str = "human") -> str:
    """Normalize a steward/process identifier into OKF v0.3 ``<scheme>:<id>`` syntax."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return f"{default_scheme}:unknown"
    if cleaned.startswith(("human:", "process:", "team:")):
        return cleaned
    if _PRODUCER_VERSION_RE.match(cleaned):
        return cleaned
    local = cleaned.split("@", 1)[0] if "@" in cleaned else cleaned
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", local).strip("-._").lower() or "steward"
    return f"{default_scheme}:{slug}"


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
    """Declarative Attested Computation contract (CEL, JSON/YAML Schema, or OKF v0.3 resource)."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    runtime: str = "cel"
    expression: str | None = None
    schema_rules: dict[str, Any] | None = Field(default=None, alias="schema")
    parameters: dict[str, Any] = Field(default_factory=dict)
    executor: str | dict[str, Any] | None = None
    attester: str | dict[str, Any] | None = None
    resource: str | None = None
    receipt: Any = None


class SourceRecord(BaseModel):
    """OKF v0.3 / v0.2 source provenance and freshness entry.

    Supports OKF v0.3 (``id``, ``resource``, ``title``, optional ``author``/``last_modified``)
    and legacy OKF v0.2 (``author``, ``last_modified``). Volatile telemetry (``usage_count``)
    is strictly prohibited inside signed canonical Markdown files.
    """

    model_config = ConfigDict(extra="allow")

    id: str | None = None
    resource: str | None = None
    title: str | None = None
    author: str | None = None
    last_modified: str | None = None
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

    @model_validator(mode="after")
    def _require_resource_or_author(self) -> SourceRecord:
        has_res = bool(self.resource and self.resource.strip())
        has_auth = bool(self.author and self.author.strip())
        if not (has_res or has_auth):
            raise ValueError("SourceRecord must define at least 'resource' (OKF v0.3) or 'author' (OKF v0.2)")
        return self


class ConceptFrontmatter(BaseModel):
    """Pure OKF v0.3 / v0.2 YAML frontmatter contract (zero cryptographic or volatile clutter).

    - Canonical asserted ``<concept>.md`` files carry zero hashes or ledger pointers.
    - Uses ``extra='allow'`` to guarantee lossless round-trip preservation of custom
      producer-defined keys (``x-<producer>-<name>`` and legacy ``x_*``).
    - ``epistemic_status`` is omitted in canonical files (tracked authoritatively in
      ``.okf/ledger.jsonl``) and set explicitly to ``proposed`` on Skill Plugin PR drafts.
    """

    model_config = ConfigDict(extra="allow")

    type: str
    title: str | None = None
    description: str | None = None
    status: str = "stable"
    superseded_by: str | None = None
    supersedes: list[str] = Field(default_factory=list)
    stale_after: str | None = None
    generated: ActorEvent | str | None = None
    verified: list[ActorEvent] | ActorEvent | str | None = None
    sources: list[SourceRecord] = Field(default_factory=list)
    attester: AttesterContract | None = None
    tags: list[str] = Field(default_factory=list)
    resource: str | None = None
    epistemic_status: EpistemicStatus | None = None

    @field_validator("type")
    @classmethod
    def _non_empty_type(cls, val: str) -> str:
        cleaned = (val or "").strip()
        if not cleaned:
            raise ValueError("OKF concept 'type' must be a non-empty string")
        return cleaned

    @model_validator(mode="before")
    @classmethod
    def _reject_volatile_or_crypto_clutter(cls, data: Any) -> Any:
        if isinstance(data, dict):
            if "usage_count" in data:
                raise ValueError(
                    "Volatile telemetry field 'usage_count' is prohibited inside canonical "
                    "OKF concept frontmatter."
                )
            forbidden = sorted(set(data.keys()) & FORBIDDEN_CRYPTO_FRONTMATTER_KEYS)
            if forbidden:
                raise ValueError(
                    f"Cryptographic ledger fields {forbidden} are prohibited inside pure OKF concept frontmatter."
                )
        return data


def has_verification(fm: ConceptFrontmatter) -> bool:
    """Return True if frontmatter contains any verification claim (v0.3 list/object or v0.2 string)."""
    ver = fm.verified
    if ver is None:
        return False
    if isinstance(ver, str):
        return bool(ver.strip())
    if isinstance(ver, ActorEvent):
        return True
    if isinstance(ver, list):
        return len(ver) > 0
    return False


def extract_primary_verifier(fm: ConceptFrontmatter) -> str | None:
    """Return the primary verifier identifier from either OKF v0.3 ``verified[]`` or legacy string."""
    ver = fm.verified
    if ver is None:
        return None
    if isinstance(ver, str):
        return ver.strip() or None
    if isinstance(ver, ActorEvent):
        return ver.by
    if isinstance(ver, list) and ver:
        human_events = [ev for ev in ver if actor_scheme(ev.by) == "human"]
        chosen = human_events[-1] if human_events else ver[-1]
        return chosen.by
    return None


def compute_trust_tier(
    fm: ConceptFrontmatter,
    *,
    at_tau: str | None = None,
) -> TrustTier:
    """Compute OKF v0.3 dynamic Trust Tier (``unverified`` | ``machine-confirmed`` | ``human-reviewed``).

    - Only verification events with ``verified.at >= generated.at`` (and ``<= at_tau`` if given) count.
    - Only ``human:<id>`` earns ``human-reviewed``; ``team:<id>``, ``process:<id>``, and producer
      identifiers evaluate to ``machine-confirmed``.
    """
    ver = fm.verified
    if ver is None:
        return TrustTier.UNVERIFIED

    if isinstance(ver, str):
        cleaned = ver.strip()
        if not cleaned:
            return TrustTier.UNVERIFIED
        if actor_scheme(cleaned) == "human":
            return TrustTier.HUMAN_REVIEWED
        return TrustTier.MACHINE_CONFIRMED

    events: list[ActorEvent] = [ver] if isinstance(ver, ActorEvent) else list(ver)
    if not events:
        return TrustTier.UNVERIFIED

    gen_dt: datetime | None = None
    if isinstance(fm.generated, ActorEvent):
        gen_dt = _parse_iso_utc(fm.generated.at)

    tau_dt: datetime | None = _parse_iso_utc(at_tau) if at_tau else None

    qualifying: list[ActorEvent] = []
    for ev in events:
        ev_dt = _parse_iso_utc(ev.at)
        if ev_dt is None:
            continue
        if gen_dt is not None and ev_dt < gen_dt:
            continue
        if tau_dt is not None and ev_dt > tau_dt:
            continue
        qualifying.append(ev)

    if not qualifying:
        return TrustTier.UNVERIFIED

    if any(actor_scheme(ev.by) == "human" for ev in qualifying):
        return TrustTier.HUMAN_REVIEWED
    return TrustTier.MACHINE_CONFIRMED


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
    """In-memory representation of a loaded OKF-Gov repository."""

    bundle_dir: Path
    manifest: OkfDomainManifest
    nodes: dict[str, ConceptNode]
    index_summaries: dict[str, str]
    ledger: Any
    template_spec: Any = None
    root_metadata: BundleRootMetadata | None = None
