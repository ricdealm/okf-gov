"""Optional append-only, tamper-evident read-side query audit log (RFC 8785 JCS hash chain + Ed25519/HMAC)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import uuid
from pathlib import Path
from typing import Any, Literal

from cryptography.hazmat.primitives.asymmetric import ed25519
from pydantic import BaseModel

from okf_gov.core.config import utc_now_iso
from okf_gov.core.crypto import (
    GENESIS_PREV_HASH,
    jcs_canonical_json,
    sign_digest_hex,
    verify_digest_signature,
)

QueryAuditSigningMode = Literal["ed25519", "hmac_sha256", "hash_only"]


class QueryAuditRecord(BaseModel):
    """Tamper-evident read-side audit record for a single governed search execution."""

    event_id: str
    recorded_at: str
    actor: str
    query_sha256: str
    mode: str
    tau: str
    abstained: bool
    abstention_reason: str | None = None
    selected_segments: list[str] = []
    rejected_segments: list[str] = []
    quarantined_count: int = 0
    prompt_tokens: int = 0
    latency_ms: float = 0.0
    signing_mode: QueryAuditSigningMode = "hash_only"
    signing_key_id: str | None = None
    prev_event_sha256: str = GENESIS_PREV_HASH
    event_sha256: str
    signature: str | None = None


def compute_query_audit_hash(payload: dict[str, Any]) -> str:
    """Compute SHA-256 over the RFC 8785 JCS canonical envelope excluding hash/signature fields."""
    envelope = {
        k: v
        for k, v in payload.items()
        if k not in ("event_sha256", "signature")
    }
    return hashlib.sha256(jcs_canonical_json(envelope).encode("utf-8")).hexdigest()


def _resolve_hmac_secret(
    hmac_secret: bytes | str | None,
    hmac_secret_env: str,
) -> bytes:
    if hmac_secret is not None:
        return hmac_secret if isinstance(hmac_secret, bytes) else hmac_secret.encode("utf-8")
    env_val = os.environ.get(hmac_secret_env, "")
    if not env_val:
        raise ValueError(
            f"HMAC signing secret not provided and env var {hmac_secret_env!r} is empty"
        )
    return env_val.encode("utf-8")


def _compute_hmac_hex(secret: bytes, digest_hex: str) -> str:
    return hmac.new(secret, bytes.fromhex(digest_hex), hashlib.sha256).hexdigest()


class QueryAuditLogger:
    """Thread-safe append-only JSONL query audit logger chained via RFC 8785 JCS SHA-256."""

    def __init__(
        self,
        audit_path: Path | str,
        *,
        signing_mode: QueryAuditSigningMode = "hash_only",
        ed25519_private_key: ed25519.Ed25519PrivateKey | None = None,
        signing_key_id: str | None = None,
        hmac_secret: bytes | str | None = None,
        hmac_secret_env: str = "OKF_GOV_QUERY_AUDIT_HMAC_KEY",
    ) -> None:
        self.audit_path = Path(audit_path)
        self.signing_mode: QueryAuditSigningMode = signing_mode
        self._ed25519_private_key = ed25519_private_key
        self._signing_key_id = signing_key_id
        self._hmac_secret_bytes: bytes | None = None
        if signing_mode == "ed25519" and ed25519_private_key is None:
            raise ValueError("ed25519_private_key is required when signing_mode='ed25519'")
        if signing_mode == "hmac_sha256":
            self._hmac_secret_bytes = _resolve_hmac_secret(hmac_secret, hmac_secret_env)
        self._lock = threading.Lock()
        self._prev_hash = self._load_tail_hash()

    def _load_tail_hash(self) -> str:
        if not self.audit_path.is_file():
            return GENESIS_PREV_HASH
        lines = [
            ln.strip()
            for ln in self.audit_path.read_text(encoding="utf-8").splitlines()
            if ln.strip()
        ]
        if not lines:
            return GENESIS_PREV_HASH
        try:
            last = json.loads(lines[-1])
            tail = str(last.get("event_sha256") or "")
            return tail if len(tail) == 64 else GENESIS_PREV_HASH
        except json.JSONDecodeError:
            return GENESIS_PREV_HASH

    def append(
        self,
        *,
        actor: str,
        query: str,
        mode: str,
        tau: str,
        abstained: bool,
        abstention_reason: str | None = None,
        selected_segments: list[str] | None = None,
        rejected_segments: list[str] | None = None,
        quarantined_count: int = 0,
        prompt_tokens: int = 0,
        latency_ms: float = 0.0,
        recorded_at: str | None = None,
        event_id: str | None = None,
    ) -> QueryAuditRecord:
        """Append a single signed, hash-chained audit record to ``self.audit_path``."""
        with self._lock:
            payload: dict[str, Any] = {
                "event_id": event_id or f"qa-{uuid.uuid4().hex[:16]}",
                "recorded_at": recorded_at or utc_now_iso(),
                "actor": actor or "anonymous",
                "query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
                "mode": mode,
                "tau": tau,
                "abstained": bool(abstained),
                "abstention_reason": abstention_reason,
                "selected_segments": list(selected_segments or []),
                "rejected_segments": list(rejected_segments or []),
                "quarantined_count": int(quarantined_count),
                "prompt_tokens": int(prompt_tokens),
                "latency_ms": round(float(latency_ms), 3),
                "signing_mode": self.signing_mode,
                "signing_key_id": self._signing_key_id,
                "prev_event_sha256": self._prev_hash,
            }
            event_hash = compute_query_audit_hash(payload)
            signature: str | None = None
            if self.signing_mode == "ed25519":
                assert self._ed25519_private_key is not None
                signature = sign_digest_hex(self._ed25519_private_key, event_hash)
            elif self.signing_mode == "hmac_sha256":
                assert self._hmac_secret_bytes is not None
                signature = _compute_hmac_hex(self._hmac_secret_bytes, event_hash)

            payload["event_sha256"] = event_hash
            payload["signature"] = signature
            record = QueryAuditRecord.model_validate(payload)

            self.audit_path.parent.mkdir(parents=True, exist_ok=True)
            with self.audit_path.open("a", encoding="utf-8") as fh:
                fh.write(record.model_dump_json() + "\n")
            self._prev_hash = event_hash
            return record


def verify_query_audit_log(
    audit_path: Path | str,
    *,
    public_key_multibase: str | None = None,
    hmac_secret: bytes | str | None = None,
    hmac_secret_env: str = "OKF_GOV_QUERY_AUDIT_HMAC_KEY",
) -> tuple[bool, list[str]]:
    """Verify hash-chain linkage, JCS digests, and Ed25519/HMAC signatures for a query audit log."""
    path = Path(audit_path)
    if not path.is_file():
        return False, [f"Audit log file not found: {path}"]

    errors: list[str] = []
    expected_prev = GENESIS_PREV_HASH
    lines = [
        ln.strip()
        for ln in path.read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    for idx, line in enumerate(lines, start=1):
        try:
            raw = json.loads(line)
            rec = QueryAuditRecord.model_validate(raw)
        except Exception as exc:
            errors.append(f"Line {idx}: invalid audit record ({exc})")
            continue

        if rec.prev_event_sha256 != expected_prev:
            errors.append(
                f"Line {idx} ({rec.event_id}): prev_event_sha256 mismatch "
                f"(expected {expected_prev[:12]}..., got {rec.prev_event_sha256[:12]}...)"
            )

        recomputed_hash = compute_query_audit_hash(raw)
        if rec.event_sha256 != recomputed_hash:
            errors.append(
                f"Line {idx} ({rec.event_id}): event_sha256 JCS digest mismatch"
            )

        if rec.signing_mode == "ed25519":
            if not public_key_multibase:
                errors.append(
                    f"Line {idx} ({rec.event_id}): public_key_multibase required to verify ed25519 signature"
                )
            elif not rec.signature or not verify_digest_signature(
                public_key_multibase, rec.event_sha256, rec.signature
            ):
                errors.append(
                    f"Line {idx} ({rec.event_id}): Ed25519 signature verification failed"
                )
        elif rec.signing_mode == "hmac_sha256":
            try:
                secret_bytes = _resolve_hmac_secret(hmac_secret, hmac_secret_env)
            except ValueError as exc:
                errors.append(f"Line {idx} ({rec.event_id}): {exc}")
            else:
                expected_sig = _compute_hmac_hex(secret_bytes, rec.event_sha256)
                if not rec.signature or not hmac.compare_digest(rec.signature, expected_sig):
                    errors.append(
                        f"Line {idx} ({rec.event_id}): HMAC-SHA256 signature verification failed"
                    )

        expected_prev = rec.event_sha256

    return (len(errors) == 0), errors
