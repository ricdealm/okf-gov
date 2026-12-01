"""OKF-Gov Alpha Cryptography: RFC 8785 JCS (15-field Eq. 1a), SHA-256 content snapshots, Ed25519 signing, and TTL Key Cache."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from okf_gov.core.models import (
    DeltaType,
    EpistemicStatus,
    GovernanceTier,
    ManifestKeyEntry,
    OkfDomainManifest,
    TemporalDeltaRecord,
)

BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
ED25519_MULTICODEC_PREFIX = b"\xed\x01"
GENESIS_PREV_HASH = "0" * 64
DEFAULT_KEY_CACHE_TTL_SECONDS = 86_400.0  # 24 hours


def b58encode(data: bytes) -> str:
    """Encode raw bytes using Base58btc."""
    num = int.from_bytes(data, "big")
    encoded: list[str] = []
    while num > 0:
        num, rem = divmod(num, 58)
        encoded.append(BASE58_ALPHABET[rem])
    for byte in data:
        if byte == 0:
            encoded.append(BASE58_ALPHABET[0])
        else:
            break
    return "".join(reversed(encoded))


def b58decode(encoded: str) -> bytes:
    """Decode a Base58btc string back into raw bytes."""
    num = 0
    for ch in encoded:
        idx = BASE58_ALPHABET.find(ch)
        if idx == -1:
            raise ValueError(f"Invalid Base58 character: {ch!r}")
        num = num * 58 + idx
    decoded = num.to_bytes((num.bit_length() + 7) // 8, "big") if num > 0 else b""
    leading_zeros = len(encoded) - len(encoded.lstrip(BASE58_ALPHABET[0]))
    return (b"\x00" * leading_zeros) + decoded


def encode_public_key_multibase(public_key: ed25519.Ed25519PublicKey) -> str:
    """Encode an Ed25519 public key into W3C ``z6Mk...`` multibase format."""
    raw_pub = public_key.public_bytes(Encoding.Raw, PublicFormat.Raw)
    return "z" + b58encode(ED25519_MULTICODEC_PREFIX + raw_pub)


def decode_public_key_multibase(multibase: str) -> ed25519.Ed25519PublicKey:
    """Decode a W3C ``z6Mk...`` multibase string into an Ed25519 public key."""
    if not multibase.startswith("z"):
        raise ValueError("Multibase key must start with 'z'")
    raw = b58decode(multibase[1:])
    if not raw.startswith(ED25519_MULTICODEC_PREFIX):
        raise ValueError("Invalid Ed25519 multicodec prefix")
    pub_bytes = raw[len(ED25519_MULTICODEC_PREFIX) :]
    return ed25519.Ed25519PublicKey.from_public_bytes(pub_bytes)


def derive_ed25519_keypair(
    domain: str, key_id: str
) -> tuple[ed25519.Ed25519PrivateKey, ed25519.Ed25519PublicKey, str]:
    """Deterministically derive a reproducible sandbox/Appendix A Ed25519 keypair.

    WARNING: Strictly for reproducible Appendix A / CI testbed artifact generation.
    Production deployments MUST inject externally custodied KMS/HSM keys or verify
    out-of-band steward signatures.
    """
    seed = hashlib.sha256(f"okf-gov:{domain}:{key_id}".encode("utf-8")).digest()
    private_key = ed25519.Ed25519PrivateKey.from_private_bytes(seed)
    public_key = private_key.public_key()
    return private_key, public_key, encode_public_key_multibase(public_key)


def generate_ephemeral_keypair() -> (
    tuple[ed25519.Ed25519PrivateKey, ed25519.Ed25519PublicKey, str]
):
    """Generate a cryptographically random Ed25519 keypair."""
    private_key = ed25519.Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    return private_key, public_key, encode_public_key_multibase(public_key)


def normalize_markdown_bytes(raw: bytes | str) -> bytes:
    """Return canonical UTF-8 bytes with normalized LF line endings for content addressing."""
    if isinstance(raw, bytes):
        return raw.replace(b"\r\n", b"\n")
    return raw.replace("\r\n", "\n").encode("utf-8")


def compute_markdown_bytes_sha256(raw: bytes | str) -> str:
    """Compute exact content-addressed digest ``content_sha256 = SHA-256(bytes)`` (Section 3.1)."""
    return hashlib.sha256(normalize_markdown_bytes(raw)).hexdigest()


def _parse_utc_ts(ts: str) -> datetime:
    normalized = ts.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def jcs_canonical_json(obj: Any) -> str:
    """Serialize JSON deterministically following RFC 8785 JCS key ordering and compact separators."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def compute_delta_hash(
    *,
    approved_by: str | None,
    author: str,
    concept_path: str,
    content_sha256: str,
    delta_id: str,
    delta_type: DeltaType | str,
    effective_from: str,
    epistemic_status: EpistemicStatus | str,
    governance_tier: GovernanceTier | str,
    prev_delta_sha256: str,
    proposed_by: str,
    rationale: str,
    recorded_at: str,
    signing_key_id: str,
    supersedes_delta_id: str | None,
) -> str:
    """Compute Equation (1a) via RFC 8785 (JCS) over the exact 15-field governance envelope.

    H(Delta_k) = SHA-256(JCS({
      approved_by, author, concept_path, content_sha256, delta_id,
      delta_type, effective_from, epistemic_status, governance_tier,
      prev_delta_sha256, proposed_by, rationale, recorded_at,
      signing_key_id, supersedes_delta_id
    }))
    """
    envelope = {
        "approved_by": approved_by,
        "author": author,
        "concept_path": concept_path,
        "content_sha256": content_sha256,
        "delta_id": delta_id,
        "delta_type": delta_type.value if isinstance(delta_type, DeltaType) else str(delta_type),
        "effective_from": effective_from,
        "epistemic_status": (
            epistemic_status.value
            if isinstance(epistemic_status, EpistemicStatus)
            else str(epistemic_status)
        ),
        "governance_tier": (
            governance_tier.value
            if isinstance(governance_tier, GovernanceTier)
            else str(governance_tier)
        ),
        "prev_delta_sha256": prev_delta_sha256,
        "proposed_by": proposed_by,
        "rationale": rationale,
        "recorded_at": recorded_at,
        "signing_key_id": signing_key_id,
        "supersedes_delta_id": supersedes_delta_id,
    }
    return hashlib.sha256(jcs_canonical_json(envelope).encode("utf-8")).hexdigest()


def sign_digest_hex(private_key: ed25519.Ed25519PrivateKey, digest_hex: str) -> str:
    """Compute Equation (1b): sigma_k = Sign_sk(H(Delta_k)) as a 128-char hex string."""
    return private_key.sign(bytes.fromhex(digest_hex)).hex()


def verify_digest_signature(
    public_key_multibase: str, digest_hex: str, signature_hex: str
) -> bool:
    """Verify an Ed25519 signature over a SHA-256 hex digest."""
    try:
        pub = decode_public_key_multibase(public_key_multibase)
        pub.verify(bytes.fromhex(signature_hex), bytes.fromhex(digest_hex))
        return True
    except (ValueError, InvalidSignature):
        return False


def build_domain_manifest(
    domain: str | None = None,
    *,
    keys_spec: list[dict[str, Any]] | None = None,
    valid_from: str | None = None,
) -> OkfDomainManifest:
    """Create the lightweight ``.well-known/okf-manifest.json`` dynamically from config or key specs."""
    from okf_gov.core.config import load_repository_config, utc_now_iso

    repo_cfg = load_repository_config()
    resolved_domain = (domain or repo_cfg.canonical_domain or "local.okf").strip()
    specs = keys_spec if keys_spec is not None else [k.model_dump() for k in repo_cfg.keys]
    default_vf = valid_from or utc_now_iso()

    entries: list[ManifestKeyEntry] = []
    for item in specs:
        kid = str(item["key_id"]).strip()
        pub_mb = item.get("public_key")
        if not pub_mb:
            _, _, pub_mb = derive_ed25519_keypair(resolved_domain, kid)
        entries.append(
            ManifestKeyEntry(
                key_id=kid,
                algorithm=str(item.get("algorithm") or "Ed25519"),
                role_scope=str(item.get("role_scope") or "Tier B Steward"),
                public_key=str(pub_mb),
                valid_from=str(item.get("valid_from") or default_vf),
                revoked_at=item.get("revoked_at"),
            )
        )
    return OkfDomainManifest(canonical_domain=resolved_domain, keys=entries)


@dataclass
class _CachedManifestEntry:
    manifest: OkfDomainManifest
    cached_at: float
    ttl_seconds: float


class DomainKeyCache:
    """Local TTL cache for ``.well-known/okf-manifest.json`` (zero hot-path network RPCs)."""

    def __init__(self, default_ttl_seconds: float = DEFAULT_KEY_CACHE_TTL_SECONDS) -> None:
        self.default_ttl_seconds = float(default_ttl_seconds)
        self._lock = threading.RLock()
        self._entries: dict[str, _CachedManifestEntry] = {}
        self.hits: int = 0
        self.misses: int = 0

    def put(
        self, manifest: OkfDomainManifest, *, ttl_seconds: float | None = None
    ) -> None:
        ttl = self.default_ttl_seconds if ttl_seconds is None else float(ttl_seconds)
        with self._lock:
            self._entries[manifest.canonical_domain] = _CachedManifestEntry(
                manifest=manifest,
                cached_at=time.monotonic(),
                ttl_seconds=ttl,
            )

    def get(
        self, canonical_domain: str, *, allow_stale: bool = False
    ) -> OkfDomainManifest | None:
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(canonical_domain)
            if entry is None:
                self.misses += 1
                return None
            if allow_stale or (now - entry.cached_at) < entry.ttl_seconds:
                self.hits += 1
                return entry.manifest
            self.misses += 1
            return None

    def resolve(
        self,
        canonical_domain: str,
        loader_fn: Callable[[], OkfDomainManifest],
        *,
        ttl_seconds: float | None = None,
    ) -> OkfDomainManifest:
        cached = self.get(canonical_domain)
        if cached is not None:
            return cached
        manifest = loader_fn()
        self.put(manifest, ttl_seconds=ttl_seconds)
        return manifest

    def invalidate(self, canonical_domain: str | None = None) -> None:
        with self._lock:
            if canonical_domain is None:
                self._entries.clear()
            else:
                self._entries.pop(canonical_domain, None)

    def stats(self) -> dict[str, Any]:
        with self._lock:
            return {
                "cached_domains": sorted(self._entries.keys()),
                "ttl_seconds": self.default_ttl_seconds,
                "hits": self.hits,
                "misses": self.misses,
            }


@dataclass
class VerificationResult:
    """Outcome of manifest key lifecycle + RFC 8785 JCS + Ed25519 signature verification."""

    valid: bool
    reason: str


def verify_delta_with_manifest(
    manifest: OkfDomainManifest,
    delta: TemporalDeltaRecord,
    canonical_domain: str | None = None,
) -> VerificationResult:
    """Verify Ed25519 signature and key lifecycle bounds against ``recorded_at`` (Section 3.1 & 3.2)."""
    if canonical_domain is not None and manifest.canonical_domain != canonical_domain:
        return VerificationResult(False, "Manifest canonical_domain mismatch")

    key_entry = next((k for k in manifest.keys if k.key_id == delta.signing_key_id), None)
    if key_entry is None:
        return VerificationResult(
            False, f"Signing key {delta.signing_key_id!r} not authorized in manifest"
        )

    if key_entry.algorithm.upper() != "ED25519":
        return VerificationResult(
            False, f"Unsupported signing algorithm {key_entry.algorithm!r}"
        )

    # Key lifecycle evaluated at transaction time (recorded_at) so future revocations
    # invalidate new deltas without breaking historical Point-in-Time audits.
    try:
        recorded_dt = _parse_utc_ts(delta.recorded_at)
        valid_from_dt = _parse_utc_ts(key_entry.valid_from)
        if recorded_dt < valid_from_dt:
            return VerificationResult(
                False,
                f"Signing key {delta.signing_key_id!r} not yet valid at recorded_at={delta.recorded_at} "
                f"(valid_from={key_entry.valid_from})",
            )
        if key_entry.revoked_at is not None:
            revoked_dt = _parse_utc_ts(key_entry.revoked_at)
            if recorded_dt >= revoked_dt:
                return VerificationResult(
                    False,
                    f"Signing key {delta.signing_key_id!r} was revoked at {key_entry.revoked_at} "
                    f"(delta recorded_at={delta.recorded_at})",
                )
    except ValueError as exc:
        return VerificationResult(False, f"Invalid key lifecycle timestamp: {exc}")

    # Negative allocation of authority on key scopes: Tier A CI keys can never sign Tier B deltas
    if (
        delta.governance_tier == GovernanceTier.TIER_B
        and key_entry.tier_authority != GovernanceTier.TIER_B
    ):
        return VerificationResult(
            False,
            f"Tier A key {delta.signing_key_id!r} is prohibited from signing Tier B substantive changes",
        )

    expected_hash = compute_delta_hash(
        approved_by=delta.approved_by,
        author=delta.author,
        concept_path=delta.concept_path,
        content_sha256=delta.content_sha256,
        delta_id=delta.delta_id,
        delta_type=delta.delta_type,
        effective_from=delta.effective_from,
        epistemic_status=delta.epistemic_status,
        governance_tier=delta.governance_tier,
        prev_delta_sha256=delta.prev_delta_sha256,
        proposed_by=delta.proposed_by,
        rationale=delta.rationale,
        recorded_at=delta.recorded_at,
        signing_key_id=delta.signing_key_id,
        supersedes_delta_id=delta.supersedes_delta_id,
    )
    if expected_hash != delta.delta_sha256:
        return VerificationResult(False, "Delta SHA-256 RFC 8785 JCS preimage hash mismatch")

    if not verify_digest_signature(
        key_entry.public_key, delta.delta_sha256, delta.ed25519_signature
    ):
        return VerificationResult(False, "Ed25519 signature verification failed")

    return VerificationResult(True, "Verified Ed25519 signature and key lifecycle bounds")
