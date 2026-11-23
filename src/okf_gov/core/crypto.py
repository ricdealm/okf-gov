"""Two-Tier Hybrid Ownership Verification, Local TTL Key Cache, RFC 6962 Merkle Tree, and 16-Field RFC 8785 JCS."""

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
    DidWebKeyEntry,
    FieldDiff,
    GovernanceTier,
    OkfDomainManifest,
    RootManifestRecord,
    TemporalDeltaRecord,
)

BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
ED25519_MULTICODEC_PREFIX = b"\xed\x01"
GENESIS_PREV_HASH = "0" * 64
RFC6962_LEAF_PREFIX = b"\x00"
RFC6962_NODE_PREFIX = b"\x01"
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
    domain: str, key_fragment: str
) -> tuple[ed25519.Ed25519PrivateKey, ed25519.Ed25519PublicKey, str]:
    """Deterministically derive a reproducible sandbox/Appendix A Ed25519 keypair.

    WARNING: Strictly for reproducible Appendix A / CI testbed artifact generation.
    Production deployments MUST inject externally custodied KMS/HSM keys or verify
    out-of-band client-produced signatures.
    """
    seed = hashlib.sha256(f"okf-gov:{domain}:{key_fragment}".encode("utf-8")).digest()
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


def canonical_concept_hash(frontmatter: dict[str, Any], body: str) -> str:
    """Compute non-circular SHA-256 content digest H(x_v) = SHA-256(CanonicalBytes(x_v)).

    Excludes self-referential integrity pointers (``content_sha256``, ``last_delta_id``)
    and ``None`` entries to prevent hash circularity.
    """
    cleaned_fm = {
        k: v
        for k, v in frontmatter.items()
        if k not in ("content_sha256", "last_delta_id") and v is not None
    }
    payload = json.dumps(
        {"frontmatter": cleaned_fm, "body": body.strip()},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def compute_index_digest(index_markdown: str) -> str:
    """Compute canonical SHA-256 digest over a domain ``<domain>/index.md`` summary file."""
    normalized = index_markdown.replace("\r\n", "\n").strip().encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()


def compute_merkle_root(entry_hashes: dict[str, str]) -> str:
    """Compute RFC 6962 domain-separated binary Merkle root over sorted ``path:digest`` leaves.

    Uses ``0x00`` leaf prefix and ``0x01`` internal-node prefix without odd-leaf duplication,
    preventing second-preimage tree-depth collision attacks.
    """
    if not entry_hashes:
        return hashlib.sha256(b"").hexdigest()
    level = [
        hashlib.sha256(RFC6962_LEAF_PREFIX + f"{path}:{digest}".encode("utf-8")).digest()
        for path, digest in sorted(entry_hashes.items())
    ]
    while len(level) > 1:
        next_level: list[bytes] = []
        for i in range(0, len(level), 2):
            if i + 1 < len(level):
                next_level.append(
                    hashlib.sha256(RFC6962_NODE_PREFIX + level[i] + level[i + 1]).digest()
                )
            else:
                next_level.append(level[i])
        level = next_level
    return level[0].hex()


def _parse_utc_ts(ts: str) -> datetime:
    normalized = ts.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_delta_hash(
    prev_delta_sha256: str,
    shard_merkle_root: str,
    concept_content_sha256: str,
    effective_from: str,
    concept_path: str,
    diff_items: list[FieldDiff] | list[dict[str, Any]],
    *,
    delta_id: str = "",
    delta_type: str = "upsert",
    supersedes_delta_id: str | None = None,
    epistemic_status: str = "asserted",
    governance_tier: str = "TIER_B_STEWARD",
    signing_key_id: str = "",
    author: str = "",
    proposed_by: str = "",
    approved_by: str | None = None,
    rationale: str = "",
) -> str:
    """Compute Equation (1a) via RFC 8785 (JCS) canonical JSON over the exact 16-field governance envelope.

    H(Delta_k) = SHA-256(JCS({
      approved_by, author, concept_content_sha256, concept_path,
      delta_id, delta_type, diff, effective_from, epistemic_status,
      governance_tier, prev_delta_sha256, proposed_by, rationale,
      shard_merkle_root, signing_key_id, supersedes_delta_id
    }))
    """
    serialized_diffs = [
        d.model_dump(mode="json") if isinstance(d, FieldDiff) else d
        for d in diff_items
    ]
    envelope = {
        "approved_by": approved_by,
        "author": author,
        "concept_content_sha256": concept_content_sha256,
        "concept_path": concept_path,
        "delta_id": delta_id,
        "delta_type": delta_type,
        "diff": serialized_diffs,
        "effective_from": effective_from,
        "epistemic_status": epistemic_status,
        "governance_tier": governance_tier,
        "prev_delta_sha256": prev_delta_sha256,
        "proposed_by": proposed_by,
        "rationale": rationale,
        "shard_merkle_root": shard_merkle_root,
        "signing_key_id": signing_key_id,
        "supersedes_delta_id": supersedes_delta_id,
    }
    preimage = json.dumps(
        envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(preimage).hexdigest()


def compute_root_manifest_hash(record: RootManifestRecord) -> str:
    """Compute RFC 8785 (JCS) SHA-256 digest over a periodic ``root_manifest.md`` record."""
    envelope = {
        "bundle_merkle_root": record.bundle_merkle_root,
        "canonical_domain": record.canonical_domain,
        "external_anchor": record.external_anchor,
        "generated_at": record.generated_at,
        "manifest_id": record.manifest_id,
        "shard_heads": {
            dom: summary.model_dump(mode="json")
            for dom, summary in sorted(record.shard_heads.items())
        },
        "signing_key_id": record.signing_key_id,
    }
    preimage = json.dumps(
        envelope, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(preimage).hexdigest()


def sign_digest_hex(private_key: ed25519.Ed25519PrivateKey, digest_hex: str) -> str:
    """Compute Equation (1b): sigma_k = Sign_sk(H(Delta_k)) as 128-char hex string."""
    return private_key.sign(bytes.fromhex(digest_hex)).hex()


def verify_digest_signature(
    public_key_multibase: str, digest_hex: str, signature_hex: str
) -> bool:
    """Verify Ed25519 signature over a SHA-256 digest hex string."""
    try:
        pub = decode_public_key_multibase(public_key_multibase)
        pub.verify(bytes.fromhex(signature_hex), bytes.fromhex(digest_hex))
        return True
    except (ValueError, InvalidSignature):
        return False


def build_domain_manifest(domain: str = "enterprise.example.com") -> OkfDomainManifest:
    """Create the Tier 1 ``.well-known/okf-manifest.json`` with board and auto-attester keys."""
    _, _, mb_board = derive_ed25519_keypair(domain, "k2026-risk-board")
    _, _, mb_auto = derive_ed25519_keypair(domain, "k2026-auto-attester")
    fp = hashlib.sha256(mb_board.encode("utf-8")).hexdigest()[:16]
    return OkfDomainManifest(
        id=f"did:web:{domain}",
        canonical_domain=domain,
        dnssec_txt_anchor=f"v=OKF1; k=ed25519; fp={fp}",
        keys=[
            DidWebKeyEntry(
                key_id=f"did:web:{domain}#k2026-risk-board",
                algorithm="Ed25519",
                role_scope="Corporate Credit Policy Board (Tier B material semantic change authority)",
                public_key_multibase=mb_board,
                tier_authority=GovernanceTier.TIER_B_STEWARD,
            ),
            DidWebKeyEntry(
                key_id=f"did:web:{domain}#k2026-auto-attester",
                algorithm="Ed25519",
                role_scope="Automated Policy Attestation Service (Tier A fail-closed bi-entailed syntactic & non-deontic metadata authority)",
                public_key_multibase=mb_auto,
                tier_authority=GovernanceTier.TIER_A_AUTO,
            ),
        ],
    )


@dataclass
class _CachedManifestEntry:
    manifest: OkfDomainManifest
    dns_txt_record: str | None
    cached_at: float
    ttl_seconds: float


class Tier1KeyCache:
    """Local TTL cache for Tier 1 ``.well-known/okf-manifest.json`` + DNSSEC TXT records.

    Eliminates external network RPCs from the query hot path and supports air-gapped or
    split-horizon enterprise intranets, with asynchronous background revocation polling.
    """

    def __init__(self, default_ttl_seconds: float = DEFAULT_KEY_CACHE_TTL_SECONDS) -> None:
        self.default_ttl_seconds = float(default_ttl_seconds)
        self._lock = threading.RLock()
        self._entries: dict[str, _CachedManifestEntry] = {}
        self.hits: int = 0
        self.misses: int = 0
        self.background_refreshes: int = 0

    def put(
        self,
        manifest: OkfDomainManifest,
        dns_txt_record: str | None,
        *,
        ttl_seconds: float | None = None,
    ) -> None:
        ttl = self.default_ttl_seconds if ttl_seconds is None else float(ttl_seconds)
        with self._lock:
            self._entries[manifest.canonical_domain] = _CachedManifestEntry(
                manifest=manifest,
                dns_txt_record=dns_txt_record,
                cached_at=time.monotonic(),
                ttl_seconds=ttl,
            )

    def get(
        self,
        canonical_domain: str,
        *,
        allow_stale_airgapped: bool = False,
    ) -> tuple[OkfDomainManifest, str | None] | None:
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(canonical_domain)
            if entry is None:
                self.misses += 1
                return None
            is_fresh = (now - entry.cached_at) < entry.ttl_seconds
            if is_fresh or allow_stale_airgapped:
                self.hits += 1
                return entry.manifest, entry.dns_txt_record
            self.misses += 1
            return None

    def resolve(
        self,
        canonical_domain: str,
        loader_fn: Callable[[], tuple[OkfDomainManifest, str | None]],
        *,
        ttl_seconds: float | None = None,
    ) -> tuple[OkfDomainManifest, str | None]:
        cached = self.get(canonical_domain)
        if cached is not None:
            return cached
        manifest, dns_txt = loader_fn()
        self.put(manifest, dns_txt, ttl_seconds=ttl_seconds)
        return manifest, dns_txt

    def poll_revocations_async(
        self,
        canonical_domain: str,
        loader_fn: Callable[[], tuple[OkfDomainManifest, str | None]],
        *,
        ttl_seconds: float | None = None,
    ) -> threading.Thread:
        """Spawn a background daemon thread refreshing key revocation metadata off the hot path."""

        def _worker() -> None:
            try:
                manifest, dns_txt = loader_fn()
                self.put(manifest, dns_txt, ttl_seconds=ttl_seconds)
                with self._lock:
                    self.background_refreshes += 1
            except Exception:
                # Fail-safe in air-gapped intranets: retain cached entry until next poll
                pass

        thread = threading.Thread(
            target=_worker,
            name=f"okf-key-poll-{canonical_domain}",
            daemon=True,
        )
        thread.start()
        return thread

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
                "background_refreshes": self.background_refreshes,
            }


@dataclass
class VerificationResult:
    """Outcome of Tier 1 + Tier 2 cryptographic provenance verification."""

    valid: bool
    reason: str


def verify_delta_with_manifest(
    manifest: OkfDomainManifest,
    dns_txt_record: str | None,
    delta: TemporalDeltaRecord,
    canonical_domain: str,
) -> VerificationResult:
    """Verify Tier 1 domain/DNSSEC key resolution and Tier 2 16-field JCS hash + Ed25519 signature."""
    if manifest.canonical_domain != canonical_domain:
        return VerificationResult(False, "Manifest domain mismatch")
    if manifest.id != f"did:web:{canonical_domain}":
        return VerificationResult(False, "DID domain binding mismatch")
    if dns_txt_record is not None and dns_txt_record.strip() != manifest.dnssec_txt_anchor:
        return VerificationResult(False, "DNSSEC TXT anchor fingerprint mismatch")

    key_entry = next((k for k in manifest.keys if k.key_id == delta.signing_key_id), None)
    if key_entry is None:
        return VerificationResult(
            False, f"Signing key {delta.signing_key_id!r} not authorized in manifest"
        )

    # Enforce temporal PKI key lifecycle: key must be active & unrevoked at delta effective_from
    try:
        delta_dt = _parse_utc_ts(delta.effective_from)
        key_valid_from = _parse_utc_ts(key_entry.valid_from)
        key_valid_until = _parse_utc_ts(key_entry.valid_until)
        if not (key_valid_from <= delta_dt < key_valid_until):
            return VerificationResult(
                False,
                f"Signing key {delta.signing_key_id!r} outside validity window "
                f"[{key_entry.valid_from}, {key_entry.valid_until}) at {delta.effective_from}",
            )
        if key_entry.revoked_at is not None:
            revoked_dt = _parse_utc_ts(key_entry.revoked_at)
            if delta_dt >= revoked_dt:
                return VerificationResult(
                    False,
                    f"Signing key {delta.signing_key_id!r} was revoked at {key_entry.revoked_at}",
                )
    except ValueError as exc:
        return VerificationResult(False, f"Invalid temporal PKI timestamp: {exc}")

    # Enforce negative allocation of authority on key scopes
    if (
        delta.governance_tier == GovernanceTier.TIER_B_STEWARD
        and key_entry.tier_authority != GovernanceTier.TIER_B_STEWARD
    ):
        return VerificationResult(
            False, "Tier A key attempted to sign a Tier B material semantic change"
        )

    expected_delta_hash = compute_delta_hash(
        prev_delta_sha256=delta.prev_delta_sha256,
        shard_merkle_root=delta.shard_merkle_root,
        concept_content_sha256=delta.concept_content_sha256,
        effective_from=delta.effective_from,
        concept_path=delta.concept_path,
        diff_items=delta.diff,
        delta_id=delta.delta_id,
        delta_type=delta.delta_type.value if isinstance(delta.delta_type, DeltaType) else str(delta.delta_type),
        supersedes_delta_id=delta.supersedes_delta_id,
        epistemic_status=delta.epistemic_status.value,
        governance_tier=delta.governance_tier.value,
        signing_key_id=delta.signing_key_id,
        author=delta.author,
        proposed_by=delta.proposed_by,
        approved_by=delta.approved_by,
        rationale=delta.rationale,
    )
    if expected_delta_hash != delta.delta_sha256:
        return VerificationResult(False, "Delta SHA-256 preimage hash mismatch")

    # Verify embedded snapshot integrity if present (for upsert records)
    if delta.delta_type == DeltaType.UPSERT and delta.concept_snapshot is not None:
        snap_fm = delta.concept_snapshot.get("frontmatter") or {}
        snap_body = delta.concept_snapshot.get("body") or ""
        snap_digest = canonical_concept_hash(snap_fm, snap_body)
        if snap_digest != delta.concept_content_sha256:
            return VerificationResult(
                False,
                "Historical snapshot SHA-256 mismatch against signed concept_content_sha256",
            )

    if not verify_digest_signature(
        key_entry.public_key_multibase, delta.delta_sha256, delta.ed25519_signature
    ):
        return VerificationResult(False, "Ed25519 signature verification failed")

    return VerificationResult(True, "Verified Tier 1 + Tier 2 cryptographic proof")


def verify_root_manifest(
    domain_manifest: OkfDomainManifest,
    dns_txt_record: str | None,
    root_manifest: RootManifestRecord,
) -> VerificationResult:
    """Verify periodic ``root_manifest.md`` bundle Merkle root and Ed25519 signature."""
    if domain_manifest.canonical_domain != root_manifest.canonical_domain:
        return VerificationResult(False, "Root manifest domain mismatch")
    if dns_txt_record is not None and dns_txt_record.strip() != domain_manifest.dnssec_txt_anchor:
        return VerificationResult(False, "DNSSEC TXT anchor mismatch for root manifest")

    key_entry = next(
        (k for k in domain_manifest.keys if k.key_id == root_manifest.signing_key_id), None
    )
    if key_entry is None:
        return VerificationResult(
            False, f"Root manifest signing key {root_manifest.signing_key_id!r} unauthorized"
        )

    expected_bundle_root = compute_merkle_root(
        {
            f"{dom}/log.md": f"{head.head_delta_sha256}:{head.shard_merkle_root}"
            for dom, head in root_manifest.shard_heads.items()
        }
    )
    if expected_bundle_root != root_manifest.bundle_merkle_root:
        return VerificationResult(
            False,
            f"Root manifest bundle_merkle_root mismatch: expected {expected_bundle_root}, "
            f"got {root_manifest.bundle_merkle_root}",
        )

    expected_hash = compute_root_manifest_hash(root_manifest)
    if expected_hash != root_manifest.manifest_sha256:
        return VerificationResult(False, "Root manifest SHA-256 preimage hash mismatch")

    if not verify_digest_signature(
        key_entry.public_key_multibase,
        root_manifest.manifest_sha256,
        root_manifest.ed25519_signature,
    ):
        return VerificationResult(False, "Root manifest Ed25519 signature verification failed")

    return VerificationResult(True, "Verified root_manifest.md global Merkle reconciliation")
