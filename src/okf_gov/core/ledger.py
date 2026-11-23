"""OKF-Gov Markdown AST-block parser, O(log D) SQLite Temporal Index, Domain-Sharded Merkle Ledgers, and Root Manifest."""

from __future__ import annotations

import copy
import fcntl
import hashlib
import json
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from okf_gov.core.crypto import (
    GENESIS_PREV_HASH,
    Tier1KeyCache,
    canonical_concept_hash,
    compute_delta_hash,
    compute_index_digest,
    compute_merkle_root,
    compute_root_manifest_hash,
    sign_digest_hex,
    verify_delta_with_manifest,
    verify_root_manifest,
)
from okf_gov.core.models import (
    ConceptFrontmatter,
    ConceptNode,
    DeltaType,
    EpistemicStatus,
    FieldDiff,
    GovernanceState,
    GovernanceTier,
    OkfDomainManifest,
    RootManifestRecord,
    ShardHeadSummary,
    TemporalDeltaRecord,
    Triplet,
)
from okf_gov.core.security import safe_load_yaml_no_aliases

FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
BULLET_KV_RE = re.compile(r"^\s*[-*+]\s+\*\*([^*:]+):?\*\*:?\s*(.+)$")
PROSE_KV_RE = re.compile(r"^\s*\*\*([^*:]+):\*\*\s*(.+)$")
HEADING_RE = re.compile(r"^\s*(#{1,6})\s+(.+?)\s*$")
TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?\s*$")
DELTA_BLOCK_RE = re.compile(
    r"###\s+Delta:\s+([^\n]+)\n+```yaml\n(.*?)\n```", re.DOTALL
)
ROOT_MANIFEST_BLOCK_RE = re.compile(r"```yaml\n(.*?)\n```", re.DOTALL)


class LedgerImmutabilityError(ValueError):
    """Raised when an operation attempts to truncate, mutate, or illicitly back-date ledger entries."""


class ConcurrencyConflictError(LedgerImmutabilityError):
    """Raised on compare-and-swap (CAS) head_hash mismatch during concurrent shard delta commits."""


class ConceptIntegrityError(ValueError):
    """Raised when a concept file or domain index fails SHA-256 or Merkle ledger provenance checks."""


def parse_iso8601(ts: str) -> datetime:
    """Parse an RFC 3339 / ISO 8601 timestamp string into a UTC-aware datetime."""
    normalized = ts.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def domain_for_concept_path(concept_path: str) -> str:
    """Extract top-level domain directory name for a bundle-relative concept path."""
    parts = Path(concept_path).parts
    return parts[0] if len(parts) > 1 else "root"


def extract_relative_links(body: str) -> list[str]:
    """Extract relative Markdown hyperlinks (excluding http/https/mailto) from body."""
    links: list[str] = []
    for _, target in MD_LINK_RE.findall(body):
        cleaned = target.split("#", 1)[0].strip()
        if cleaned and not cleaned.startswith(("http://", "https://", "mailto:")):
            if cleaned not in links:
                links.append(cleaned)
    return links


def resolve_link_path(source_concept_path: str, relative_target: str) -> str:
    """Normalize a relative Markdown hyperlink from a concept file to bundle-relative POSIX path."""
    if relative_target.startswith("/"):
        return relative_target.lstrip("/")
    base_dir = Path(source_concept_path).parent
    resolved = (base_dir / relative_target).as_posix()
    parts: list[str] = []
    for part in resolved.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if parts:
                parts.pop()
        else:
            parts.append(part)
    return "/".join(parts)


def _clean_md_inline(raw_text: str) -> str:
    return MD_LINK_RE.sub(r"\1", raw_text).replace("`", "").strip()


def _split_md_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [_clean_md_inline(cell) for cell in stripped.split("|")]


def parse_markdown_ast_blocks(body: str) -> dict[str, Any]:
    """Parse Markdown body into structured AST blocks (headings, key-value bullets, tables, prose)."""
    headings: list[str] = []
    kv_items: list[tuple[str, str]] = []
    tables: list[dict[str, Any]] = []
    prose_lines: list[str] = []
    prose_sections: list[tuple[str, str]] = []
    current_heading = ""

    lines = body.splitlines()
    idx = 0
    in_code_fence = False

    while idx < len(lines):
        line = lines[idx]
        if line.strip().startswith("```"):
            in_code_fence = not in_code_fence
            idx += 1
            continue
        if in_code_fence:
            idx += 1
            continue

        h_match = HEADING_RE.match(line)
        if h_match:
            current_heading = h_match.group(2).strip()
            headings.append(current_heading)
            idx += 1
            continue

        if "|" in line and (idx + 1 < len(lines)) and TABLE_SEP_RE.match(lines[idx + 1]):
            headers = _split_md_table_row(line)
            idx += 2
            rows: list[list[str]] = []
            while idx < len(lines) and "|" in lines[idx] and lines[idx].strip():
                row_cells = _split_md_table_row(lines[idx])
                if len(row_cells) >= 2:
                    rows.append(row_cells)
                idx += 1
            if len(headers) >= 2 and rows:
                tables.append({"headers": headers, "rows": rows})
            continue

        b_match = BULLET_KV_RE.match(line) or PROSE_KV_RE.match(line)
        if b_match:
            kv_items.append(
                (b_match.group(1).strip().rstrip(":"), _clean_md_inline(b_match.group(2)))
            )
            idx += 1
            continue

        if line.strip() and not line.lstrip().startswith(("-", "*")):
            cleaned_prose = _clean_md_inline(line)
            prose_lines.append(cleaned_prose)
            prose_sections.append((current_heading or "overview", cleaned_prose))
        idx += 1

    return {
        "headings": headings,
        "kv_items": kv_items,
        "tables": tables,
        "prose_lines": prose_lines,
        "prose_sections": prose_sections,
    }


def extract_triplets_from_node(
    concept_path: str,
    frontmatter: ConceptFrontmatter,
    body: str,
    effective_from: str | None = None,
) -> list[Triplet]:
    """Extract structured (Subject, Predicate, Object) triplets across Markdown AST blocks & tables."""
    subject = frontmatter.title or Path(concept_path).stem.replace("_", " ").title()
    delta_id = frontmatter.last_delta_id or "uncommitted"
    eff = effective_from or (
        frontmatter.sources[0].last_modified
        if frontmatter.sources
        else "1970-01-01T00:00:00Z"
    )
    ast_blocks = parse_markdown_ast_blocks(body)
    triplets: list[Triplet] = []

    for predicate, clean_obj in ast_blocks["kv_items"]:
        triplets.append(
            Triplet(
                subject=subject,
                predicate=predicate,
                obj=clean_obj,
                concept_path=concept_path,
                canonical_domain=frontmatter.canonical_domain,
                epistemic_status=frontmatter.epistemic_status,
                delta_id=delta_id,
                effective_from=eff,
            )
        )

    for tbl in ast_blocks["tables"]:
        headers = tbl["headers"]
        for row in tbl["rows"]:
            row_key = row[0]
            if not row_key:
                continue
            for col_idx in range(1, min(len(headers), len(row))):
                col_val = row[col_idx]
                if not col_val:
                    continue
                col_header = headers[col_idx] or f"column_{col_idx}"
                triplets.append(
                    Triplet(
                        subject=subject,
                        predicate=f"{col_header} ({row_key})",
                        obj=col_val,
                        concept_path=concept_path,
                        canonical_domain=frontmatter.canonical_domain,
                        epistemic_status=frontmatter.epistemic_status,
                        delta_id=delta_id,
                        effective_from=eff,
                    )
                )

    for sec_heading, prose_stmt in ast_blocks["prose_sections"]:
        triplets.append(
            Triplet(
                subject=subject,
                predicate=sec_heading,
                obj=prose_stmt,
                concept_path=concept_path,
                canonical_domain=frontmatter.canonical_domain,
                epistemic_status=frontmatter.epistemic_status,
                delta_id=delta_id,
                effective_from=eff,
            )
        )

    if frontmatter.attester and frontmatter.attester.parameters:
        existing_objs_lower = {t.obj.lower() for t in triplets}
        for k, v in frontmatter.attester.parameters.items():
            val_str = str(v)
            if any(val_str.lower() in obj for obj in existing_objs_lower):
                continue
            triplets.append(
                Triplet(
                    subject=subject,
                    predicate=f"attested parameter {k.replace('_', ' ')}",
                    obj=val_str,
                    concept_path=concept_path,
                    canonical_domain=frontmatter.canonical_domain,
                    epistemic_status=frontmatter.epistemic_status,
                    delta_id=delta_id,
                    effective_from=eff,
                )
            )

    return triplets


def parse_concept_markdown(concept_path: str, raw_text: str) -> ConceptNode:
    """Parse a Markdown file with YAML frontmatter into a validated ``ConceptNode``."""
    match = FRONTMATTER_RE.match(raw_text)
    if not match:
        raise ValueError(f"Missing valid YAML frontmatter in {concept_path}")
    raw_yaml, body = match.group(1), match.group(2).strip()
    data = safe_load_yaml_no_aliases(raw_yaml) or {}
    frontmatter = ConceptFrontmatter.model_validate(data)
    links = [resolve_link_path(concept_path, lnk) for lnk in extract_relative_links(body)]
    triplets = extract_triplets_from_node(concept_path, frontmatter, body)
    return ConceptNode(
        path=concept_path,
        frontmatter=frontmatter,
        body=body,
        links=links,
        triplets=triplets,
    )


def serialize_concept_markdown(node: ConceptNode) -> str:
    """Serialize a ``ConceptNode`` losslessly back to YAML-frontmatter Markdown."""
    fm_dict = node.frontmatter.model_dump(mode="json", exclude_none=True)
    yaml_text = yaml.safe_dump(
        fm_dict, sort_keys=False, allow_unicode=True, default_flow_style=False
    ).strip()
    return f"---\n{yaml_text}\n---\n\n{node.body.strip()}\n"


def compute_node_digest(node: ConceptNode) -> str:
    """Compute canonical SHA-256 digest H(x_v) for a ``ConceptNode``."""
    fm_dict = node.frontmatter.model_dump(mode="json", exclude_none=True)
    return canonical_concept_hash(fm_dict, node.body)


class EphemeralTemporalIndex:
    """Thread-safe, incremental Zero-Authority SQLite B-tree read index (O(log D) lookup & update).

    Derives half-open validity intervals ``[effective_from, effective_until)`` dynamically from
    immutable ``upsert`` and ``revoke`` deltas, preserving bitemporal precedence on equal
    ``effective_from`` timestamps via append-only ``record_idx`` order.
    """

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path
        self._conn: sqlite3.Connection | None = None
        self._lock = threading.RLock()
        self.indexed_head_hash: str = ""
        self.indexed_count: int = 0

    def _ensure_conn(self) -> sqlite3.Connection:
        with self._lock:
            if self._conn is None:
                if self._db_path is not None:
                    self._db_path.parent.mkdir(parents=True, exist_ok=True)
                    conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
                    conn.execute("PRAGMA journal_mode=WAL")
                    conn.execute("PRAGMA synchronous=NORMAL")
                else:
                    conn = sqlite3.connect(":memory:", check_same_thread=False)
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS deltas (
                        record_idx INTEGER PRIMARY KEY,
                        concept_path TEXT NOT NULL,
                        delta_type TEXT NOT NULL,
                        epistemic_status TEXT NOT NULL,
                        t_start_us INTEGER NOT NULL,
                        t_end_us INTEGER
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_pit_lookup "
                    "ON deltas(concept_path, epistemic_status, t_start_us DESC, record_idx DESC)"
                )
                self._conn = conn
            return self._conn

    @staticmethod
    def _to_epoch_us(iso_ts: str) -> int:
        return int(parse_iso8601(iso_ts).timestamp() * 1_000_000)

    def sync(self, records: list[TemporalDeltaRecord], head_hash: str) -> None:
        """Synchronize derived half-open B-tree intervals against ``head_hash`` incrementally in O(log D)."""
        with self._lock:
            if self.indexed_head_hash == head_hash and self.indexed_count == len(records):
                return

            conn = self._ensure_conn()

            # Incremental append path: O(delta_k * log D) without table flush
            if (
                self.indexed_count > 0
                and len(records) > self.indexed_count
                and records[self.indexed_count - 1].delta_sha256 == self.indexed_head_hash
            ):
                with conn:
                    for idx in range(self.indexed_count, len(records)):
                        rec = records[idx]
                        t_start_us = self._to_epoch_us(rec.effective_from)
                        is_governing = rec.epistemic_status in (
                            EpistemicStatus.ASSERTED,
                            EpistemicStatus.INVALIDATED,
                        )
                        # Check if a strictly later governing delta already exists for this concept
                        later_row = conn.execute(
                            """
                            SELECT t_start_us FROM deltas
                            WHERE concept_path = ?
                              AND epistemic_status IN (?, ?)
                              AND t_start_us > ?
                            ORDER BY t_start_us ASC LIMIT 1
                            """,
                            (
                                rec.concept_path,
                                EpistemicStatus.ASSERTED.value,
                                EpistemicStatus.INVALIDATED.value,
                                t_start_us,
                            ),
                        ).fetchone()
                        t_end_us: int | None = int(later_row[0]) if later_row else None

                        # Close the immediately preceding governing delta's validity window
                        if is_governing:
                            prev_row = conn.execute(
                                """
                                SELECT record_idx, t_end_us, t_start_us FROM deltas
                                WHERE concept_path = ?
                                  AND epistemic_status IN (?, ?)
                                  AND t_start_us < ?
                                ORDER BY t_start_us DESC, record_idx DESC LIMIT 1
                                """,
                                (
                                    rec.concept_path,
                                    EpistemicStatus.ASSERTED.value,
                                    EpistemicStatus.INVALIDATED.value,
                                    t_start_us,
                                ),
                            ).fetchone()
                            if prev_row is not None:
                                prev_idx, prev_end, _ = prev_row
                                new_prev_end = (
                                    t_start_us if prev_end is None else min(prev_end, t_start_us)
                                )
                                conn.execute(
                                    "UPDATE deltas SET t_end_us = ? WHERE record_idx = ?",
                                    (new_prev_end, prev_idx),
                                )

                        conn.execute(
                            "INSERT OR REPLACE INTO deltas"
                            "(record_idx, concept_path, delta_type, epistemic_status, t_start_us, t_end_us) "
                            "VALUES (?, ?, ?, ?, ?, ?)",
                            (
                                idx,
                                rec.concept_path,
                                rec.delta_type.value,
                                rec.epistemic_status.value,
                                t_start_us,
                                t_end_us,
                            ),
                        )
                self.indexed_head_hash = head_hash
                self.indexed_count = len(records)
                return

            # Cold-load atomic full build preserving bitemporal order
            by_path: dict[str, list[tuple[int, TemporalDeltaRecord, int]]] = {}
            for idx, rec in enumerate(records):
                by_path.setdefault(rec.concept_path, []).append(
                    (idx, rec, self._to_epoch_us(rec.effective_from))
                )

            rows_to_insert: list[tuple[int, str, str, str, int, int | None]] = []
            for path, items in by_path.items():
                # Sort by valid-time t_start_us ascending, transaction-time record_idx ascending
                gov_times = sorted(
                    {
                        t_us
                        for _, r, t_us in items
                        if r.epistemic_status
                        in (EpistemicStatus.ASSERTED, EpistemicStatus.INVALIDATED)
                    }
                )
                for idx, rec, t_start_us in items:
                    next_times = [t for t in gov_times if t > t_start_us]
                    t_end_us = next_times[0] if next_times else None
                    rows_to_insert.append(
                        (
                            idx,
                            path,
                            rec.delta_type.value,
                            rec.epistemic_status.value,
                            t_start_us,
                            t_end_us,
                        )
                    )

            with conn:
                conn.execute("DELETE FROM deltas")
                conn.executemany(
                    "INSERT INTO deltas"
                    "(record_idx, concept_path, delta_type, epistemic_status, t_start_us, t_end_us) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    rows_to_insert,
                )
            self.indexed_head_hash = head_hash
            self.indexed_count = len(records)

    def query_candidate_indices(self, concept_path: str, target_dt: datetime) -> list[int]:
        """Return governing delta indices covering ``target_dt`` ordered by valid-time & bitemporal sequence."""
        with self._lock:
            conn = self._ensure_conn()
            target_us = int(target_dt.timestamp() * 1_000_000)
            cur = conn.execute(
                """
                SELECT record_idx
                FROM deltas
                WHERE concept_path = ?
                  AND epistemic_status IN (?, ?)
                  AND t_start_us <= ?
                  AND (t_end_us IS NULL OR ? < t_end_us)
                ORDER BY t_start_us DESC, record_idx DESC
                """,
                (
                    concept_path,
                    EpistemicStatus.ASSERTED.value,
                    EpistemicStatus.INVALIDATED.value,
                    target_us,
                    target_us,
                ),
            )
            return [row[0] for row in cur.fetchall()]

    def query_latest_asserted_index(self, concept_path: str) -> int | None:
        """Return the latest governing delta index for ``concept_path`` in O(log D) time."""
        with self._lock:
            conn = self._ensure_conn()
            row = conn.execute(
                """
                SELECT record_idx
                FROM deltas
                WHERE concept_path = ? AND epistemic_status IN (?, ?)
                ORDER BY t_start_us DESC, record_idx DESC LIMIT 1
                """,
                (
                    concept_path,
                    EpistemicStatus.ASSERTED.value,
                    EpistemicStatus.INVALIDATED.value,
                ),
            ).fetchone()
            return int(row[0]) if row is not None else None


class MerkleLedger:
    """Domain-sharded, strictly append-only RFC 6962 + RFC 8785 Merkle Ledger (``<domain>/log.md``)."""

    def __init__(
        self,
        records: list[TemporalDeltaRecord] | None = None,
        *,
        domain_name: str = "default",
    ) -> None:
        self.domain_name = domain_name
        self.records: list[TemporalDeltaRecord] = list(records or [])
        self._ephemeral_index = EphemeralTemporalIndex()
        self._persisted_path: Path | None = None
        self._persisted_count: int = 0
        self._persisted_file_size: int = 0
        self._persisted_head_hash: str = GENESIS_PREV_HASH
        self._persisted_record_digests: list[str] = []

    def __deepcopy__(self, memo: dict[int, Any]) -> MerkleLedger:
        return MerkleLedger(
            copy.deepcopy(self.records, memo), domain_name=self.domain_name
        )

    @property
    def header_text(self) -> str:
        return (
            f"# OKF-Gov Domain-Sharded Merkle Temporal Delta Ledger (`{self.domain_name}/log.md`)\n\n"
            "> Strictly append-only provenance ledger for this domain shard. Historical records are\n"
            "> immutable; inline overwrites, truncations, or unauthorized back-dating are prohibited.\n\n"
        )

    @staticmethod
    def _record_fingerprint(rec: TemporalDeltaRecord) -> str:
        raw = json.dumps(
            rec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    @classmethod
    def load(cls, log_path: Path, *, domain_name: str | None = None) -> MerkleLedger:
        """Load and parse all delta records from a ``<domain>/log.md`` shard file."""
        resolved_domain = domain_name or log_path.parent.name
        if not log_path.exists():
            return cls([], domain_name=resolved_domain)
        raw = log_path.read_text(encoding="utf-8")
        records: list[TemporalDeltaRecord] = []
        for _, yaml_block in DELTA_BLOCK_RE.findall(raw):
            data = safe_load_yaml_no_aliases(yaml_block)
            records.append(TemporalDeltaRecord.model_validate(data))
        ledger = cls(records, domain_name=resolved_domain)
        ledger._persisted_path = log_path.resolve()
        ledger._persisted_count = len(records)
        ledger._persisted_file_size = log_path.stat().st_size
        ledger._persisted_head_hash = ledger.head_hash
        ledger._persisted_record_digests = [cls._record_fingerprint(r) for r in records]
        return ledger

    @staticmethod
    def _format_delta_block(rec: TemporalDeltaRecord) -> str:
        rec_dict = rec.model_dump(mode="json", exclude_none=False)
        yaml_text = yaml.safe_dump(
            rec_dict, sort_keys=False, allow_unicode=True, default_flow_style=False
        ).strip()
        return f"### Delta: {rec.delta_id}\n\n```yaml\n{yaml_text}\n```\n\n"

    def serialize(self) -> str:
        """Render the complete ``<domain>/log.md`` document from the ordered delta sequence."""
        chunks = [self.header_text]
        for rec in self.records:
            chunks.append(self._format_delta_block(rec))
        return "".join(chunks)

    def save(self, log_path: Path) -> None:
        """Persist ``<domain>/log.md`` via O(1) locked incremental append (with fsync & immutability guard)."""
        log_path.parent.mkdir(parents=True, exist_ok=True)
        resolved = log_path.resolve()

        if log_path.exists():
            disk_size = log_path.stat().st_size
            if (
                self._persisted_path == resolved
                and self._persisted_file_size == disk_size
                and len(self.records) >= self._persisted_count
            ):
                if self._persisted_count > 0:
                    last_persisted = self.records[self._persisted_count - 1]
                    if (
                        last_persisted.delta_sha256 != self._persisted_head_hash
                        or self._record_fingerprint(last_persisted)
                        != self._persisted_record_digests[self._persisted_count - 1]
                    ):
                        raise LedgerImmutabilityError(
                            f"Historical delta at index {self._persisted_count - 1} cannot be modified"
                        )
                new_records = self.records[self._persisted_count :]
                if not new_records:
                    return
                with log_path.open("a", encoding="utf-8") as fh:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                    try:
                        for rec in new_records:
                            fh.write(self._format_delta_block(rec))
                        fh.flush()
                        os.fsync(fh.fileno())
                    finally:
                        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                self._persisted_count = len(self.records)
                self._persisted_file_size = log_path.stat().st_size
                self._persisted_head_hash = self.head_hash
                self._persisted_record_digests.extend(
                    self._record_fingerprint(r) for r in new_records
                )
                return

            existing = self.load(log_path, domain_name=self.domain_name)
            self.assert_append_only_extension(existing.records, self.records)
            new_records = self.records[len(existing.records) :]
            if not new_records:
                return
            with log_path.open("a", encoding="utf-8") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                try:
                    for rec in new_records:
                        fh.write(self._format_delta_block(rec))
                    fh.flush()
                    os.fsync(fh.fileno())
                finally:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            self._persisted_path = resolved
            self._persisted_count = len(self.records)
            self._persisted_file_size = log_path.stat().st_size
            self._persisted_head_hash = self.head_hash
            self._persisted_record_digests = [self._record_fingerprint(r) for r in self.records]
            return

        with log_path.open("w", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                fh.write(self.serialize())
                fh.flush()
                os.fsync(fh.fileno())
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        self._persisted_path = resolved
        self._persisted_count = len(self.records)
        self._persisted_file_size = log_path.stat().st_size
        self._persisted_head_hash = self.head_hash
        self._persisted_record_digests = [self._record_fingerprint(r) for r in self.records]

    @staticmethod
    def assert_append_only_extension(
        previous: list[TemporalDeltaRecord], candidate: list[TemporalDeltaRecord]
    ) -> None:
        """Reject any truncation or historical modification."""
        if len(candidate) < len(previous):
            raise LedgerImmutabilityError(
                f"Truncation prohibited: existing shard log has {len(previous)} deltas, got {len(candidate)}"
            )
        for idx, old_rec in enumerate(previous):
            if candidate[idx].model_dump(mode="json") != old_rec.model_dump(mode="json"):
                raise LedgerImmutabilityError(
                    f"Historical delta at index {idx} ({old_rec.delta_id}) cannot be modified"
                )

    @property
    def head_hash(self) -> str:
        """Return H(Delta_{k-1}) for chaining the next delta in this shard."""
        if not self.records:
            return GENESIS_PREV_HASH
        return self.records[-1].delta_sha256

    def latest_asserted_record(self, concept_path: str) -> TemporalDeltaRecord | None:
        """Resolve the latest governing delta for ``concept_path`` in O(log D) via SQLite index."""
        self._ephemeral_index.sync(self.records, self.head_hash)
        idx = self._ephemeral_index.query_latest_asserted_index(concept_path)
        return self.records[idx] if idx is not None else None

    def prepare_unsigned_delta(
        self,
        *,
        delta_id: str,
        concept_node: ConceptNode,
        shard_hashes: dict[str, str],
        effective_from: str,
        governance_tier: GovernanceTier,
        workflow_state: GovernanceState,
        author: str,
        proposed_by: str,
        approved_by: str,
        rationale: str,
        diff: list[FieldDiff],
        signing_key_id: str,
        delta_type: DeltaType = DeltaType.UPSERT,
        supersedes_delta_id: str | None = None,
        domain_index_sha256: str | None = None,
        expected_prev_hash: str | None = None,
        allow_bitemporal_override: bool = False,
    ) -> TemporalDeltaRecord:
        """Build preimage-complete 16-field Eq. (1a) delta record for this domain shard."""
        prev_hash = self.head_hash
        if expected_prev_hash is not None and expected_prev_hash != prev_hash:
            raise ConcurrencyConflictError(
                f"CAS conflict on {self.domain_name}/log.md head_hash: "
                f"expected {expected_prev_hash}, got {prev_hash}"
            )

        # Enforce monotonic valid-time by default; back-dating requires explicit Tier B bitemporal override
        prior_rec = self.latest_asserted_record(concept_node.path)
        if prior_rec is not None:
            new_dt = parse_iso8601(effective_from)
            prior_dt = parse_iso8601(prior_rec.effective_from)
            if new_dt < prior_dt:
                if not (allow_bitemporal_override and governance_tier == GovernanceTier.TIER_B_STEWARD):
                    raise LedgerImmutabilityError(
                        f"Retroactive back-dating prohibited for {concept_node.path}: "
                        f"effective_from={effective_from} precedes latest governing delta "
                        f"{prior_rec.delta_id} ({prior_rec.effective_from}). "
                        "Explicit Tier B bitemporal steward override is required."
                    )
            elif new_dt == prior_dt and not (
                allow_bitemporal_override and governance_tier == GovernanceTier.TIER_B_STEWARD
            ):
                raise LedgerImmutabilityError(
                    f"Duplicate effective_from={effective_from} for {concept_node.path} requires "
                    "explicit Tier B bitemporal steward override."
                )

        resolved_supersedes = (
            supersedes_delta_id
            if supersedes_delta_id is not None
            else (prior_rec.delta_id if prior_rec is not None else None)
        )

        if delta_type == DeltaType.REVOKE:
            concept_node.frontmatter.epistemic_status = EpistemicStatus.INVALIDATED
            concept_node.frontmatter.status = "revoked"
            concept_digest = hashlib.sha256(
                f"revoked:{concept_node.path}:{effective_from}:{delta_id}".encode("utf-8")
            ).hexdigest()
            updated_shard_hashes = {
                k: v for k, v in shard_hashes.items() if k != concept_node.path
            }
        else:
            concept_digest = compute_node_digest(concept_node)
            updated_shard_hashes = dict(shard_hashes)
            updated_shard_hashes[concept_node.path] = concept_digest

        # Bind <domain>/index.md summary digest inside shard_merkle_root (Denial-of-Retrieval defense)
        if domain_index_sha256 is not None:
            updated_shard_hashes[f"{self.domain_name}/index.md"] = domain_index_sha256

        shard_root = compute_merkle_root(updated_shard_hashes)
        delta_hash = compute_delta_hash(
            prev_delta_sha256=prev_hash,
            shard_merkle_root=shard_root,
            concept_content_sha256=concept_digest,
            effective_from=effective_from,
            concept_path=concept_node.path,
            diff_items=diff,
            delta_id=delta_id,
            delta_type=delta_type.value,
            supersedes_delta_id=resolved_supersedes,
            epistemic_status=concept_node.frontmatter.epistemic_status.value,
            governance_tier=governance_tier.value,
            signing_key_id=signing_key_id,
            author=author,
            proposed_by=proposed_by,
            approved_by=approved_by,
            rationale=rationale,
        )

        concept_node.frontmatter.content_sha256 = concept_digest
        concept_node.frontmatter.last_delta_id = delta_id

        snapshot = (
            None
            if delta_type == DeltaType.REVOKE
            else {
                "frontmatter": concept_node.frontmatter.model_dump(mode="json", exclude_none=True),
                "body": concept_node.body.strip(),
            }
        )

        return TemporalDeltaRecord(
            delta_id=delta_id,
            concept_path=concept_node.path,
            delta_type=delta_type,
            supersedes_delta_id=resolved_supersedes,
            effective_from=effective_from,
            prev_delta_sha256=prev_hash,
            shard_merkle_root=shard_root,
            concept_content_sha256=concept_digest,
            epistemic_status=concept_node.frontmatter.epistemic_status,
            governance_tier=governance_tier,
            workflow_state=workflow_state,
            author=author,
            proposed_by=proposed_by,
            approved_by=approved_by,
            rationale=rationale,
            diff=diff,
            delta_sha256=delta_hash,
            signing_key_id=signing_key_id,
            ed25519_signature="",
            concept_snapshot=snapshot,
        )

    def append_signed_delta(
        self,
        *,
        delta_id: str,
        concept_node: ConceptNode,
        shard_hashes: dict[str, str],
        effective_from: str,
        governance_tier: GovernanceTier,
        workflow_state: GovernanceState,
        author: str,
        proposed_by: str,
        approved_by: str,
        rationale: str,
        diff: list[FieldDiff],
        signing_key_id: str,
        private_key: Any | None = None,
        ed25519_signature: str | None = None,
        delta_type: DeltaType = DeltaType.UPSERT,
        supersedes_delta_id: str | None = None,
        domain_index_sha256: str | None = None,
        expected_prev_hash: str | None = None,
        allow_bitemporal_override: bool = False,
    ) -> TemporalDeltaRecord:
        """Compute domain shard Merkle root, 16-field Eq. (1a) JCS digest, sign, and append."""
        if private_key is None and not ed25519_signature:
            raise ValueError("Either private_key or out-of-band ed25519_signature must be supplied")

        record = self.prepare_unsigned_delta(
            delta_id=delta_id,
            concept_node=concept_node,
            shard_hashes=shard_hashes,
            effective_from=effective_from,
            governance_tier=governance_tier,
            workflow_state=workflow_state,
            author=author,
            proposed_by=proposed_by,
            approved_by=approved_by,
            rationale=rationale,
            diff=diff,
            signing_key_id=signing_key_id,
            delta_type=delta_type,
            supersedes_delta_id=supersedes_delta_id,
            domain_index_sha256=domain_index_sha256,
            expected_prev_hash=expected_prev_hash,
            allow_bitemporal_override=allow_bitemporal_override,
        )
        record.ed25519_signature = (
            ed25519_signature
            if ed25519_signature
            else sign_digest_hex(private_key, record.delta_sha256)
        )
        self.records.append(record)
        self._ephemeral_index.sync(self.records, self.head_hash)
        return record

    def verify_shard(
        self,
        manifest: OkfDomainManifest,
        dns_txt_record: str | None,
        domain_nodes: dict[str, ConceptNode],
        domain_index_text: str | None = None,
    ) -> tuple[bool, list[str]]:
        """Verify hash chain, Ed25519 signatures, active concept digests, ``index.md`` digest, and ``shard_merkle_root``."""
        errors: list[str] = []
        expected_prev = GENESIS_PREV_HASH

        for idx, rec in enumerate(self.records):
            if rec.prev_delta_sha256 != expected_prev:
                errors.append(
                    f"[{self.domain_name}] Broken hash chain at index {idx} ({rec.delta_id}): "
                    f"expected prev={expected_prev}, got {rec.prev_delta_sha256}"
                )
            node = domain_nodes.get(rec.concept_path)
            domain = node.frontmatter.canonical_domain if node else manifest.canonical_domain
            res = verify_delta_with_manifest(manifest, dns_txt_record, rec, domain)
            if not res.valid:
                errors.append(f"[{self.domain_name}] Delta {rec.delta_id} failed crypto check: {res.reason}")
            expected_prev = rec.delta_sha256

        latest_by_path: dict[str, TemporalDeltaRecord] = {}
        for rec in self.records:
            if rec.epistemic_status in (EpistemicStatus.ASSERTED, EpistemicStatus.INVALIDATED):
                latest_by_path[rec.concept_path] = rec

        active_hashes: dict[str, str] = {}
        for path, node in domain_nodes.items():
            latest_rec = latest_by_path.get(path)
            if latest_rec is None:
                errors.append(
                    f"[{self.domain_name}] Unlogged concept {path}: no governing delta in {self.domain_name}/log.md"
                )
                continue
            if latest_rec.delta_type == DeltaType.REVOKE:
                continue
            actual_digest = compute_node_digest(node)
            if node.frontmatter.content_sha256 != actual_digest:
                errors.append(
                    f"[{self.domain_name}] Inline overwrite detected on {path}: "
                    f"computed SHA-256 {actual_digest} != frontmatter {node.frontmatter.content_sha256}"
                )
            elif latest_rec.concept_content_sha256 != actual_digest:
                errors.append(
                    f"[{self.domain_name}] Concept {path} digest mismatch against signed delta {latest_rec.delta_id}"
                )
            active_hashes[path] = actual_digest

        if domain_index_text is not None:
            active_hashes[f"{self.domain_name}/index.md"] = compute_index_digest(domain_index_text)

        if self.records and active_hashes:
            expected_root = compute_merkle_root(active_hashes)
            if self.records[-1].shard_merkle_root != expected_root:
                errors.append(
                    f"[{self.domain_name}] Final shard_merkle_root mismatch (possible concept or index.md tampering): "
                    f"expected {expected_root}, got {self.records[-1].shard_merkle_root}"
                )

        return len(errors) == 0, errors

    def reconstruct_at(
        self,
        concept_path: str,
        tau: str | datetime,
        manifest: OkfDomainManifest | None = None,
        dns_txt_record: str | None = None,
        *,
        raise_on_tamper: bool = False,
    ) -> tuple[ConceptNode | None, TemporalDeltaRecord | None]:
        """Deterministically reconstruct verified concept state at ``tau`` in O(log D) (fail-closed)."""
        target_dt = (
            parse_iso8601(tau) if isinstance(tau, str) else tau.astimezone(timezone.utc)
        )
        self._ephemeral_index.sync(self.records, self.head_hash)
        candidate_indices = self._ephemeral_index.query_candidate_indices(concept_path, target_dt)
        if not candidate_indices:
            return None, None

        # Fail-closed: NEVER silently downgrade to an older version if governing delta at tau is tampered
        matched_record = self.records[candidate_indices[0]]
        if manifest is not None:
            res = verify_delta_with_manifest(
                manifest, dns_txt_record, matched_record, manifest.canonical_domain
            )
            if not res.valid:
                if raise_on_tamper:
                    raise ConceptIntegrityError(
                        f"Delta {matched_record.delta_id} failed verification at tau={tau}: {res.reason}"
                    )
                return None, None

        # Revoked concepts are inactive at and after the revoke delta's effective_from
        if matched_record.delta_type == DeltaType.REVOKE:
            return None, matched_record

        if matched_record.concept_snapshot is None:
            return None, None

        snap = matched_record.concept_snapshot
        fm = ConceptFrontmatter.model_validate(snap["frontmatter"])
        body = snap["body"]
        reconstructed_node = ConceptNode(
            path=concept_path,
            frontmatter=fm,
            body=body,
            links=[resolve_link_path(concept_path, lnk) for lnk in extract_relative_links(body)],
            triplets=extract_triplets_from_node(
                concept_path, fm, body, effective_from=matched_record.effective_from
            ),
        )
        if compute_node_digest(reconstructed_node) != matched_record.concept_content_sha256:
            if raise_on_tamper:
                raise ConceptIntegrityError(
                    f"Historical snapshot digest mismatch for {matched_record.delta_id}"
                )
            return None, None

        return reconstructed_node, matched_record


class ShardedLedgerManager:
    """Manages domain-sharded ``<domain>/log.md`` ledgers and periodic ``root_manifest.md`` reconciliation."""

    ROOT_MANIFEST_HEADER = (
        "# OKF-Gov Bundle Root Manifest (`root_manifest.md`)\n\n"
        "> Periodic global RFC 6962 Merkle reconciliation over all domain-sharded ledgers (`<domain>/log.md`).\n\n"
    )

    def __init__(
        self,
        shards: dict[str, MerkleLedger] | None = None,
        *,
        key_cache: Tier1KeyCache | None = None,
    ) -> None:
        self.shards: dict[str, MerkleLedger] = dict(shards or {})
        self.key_cache = key_cache or Tier1KeyCache()

    def __deepcopy__(self, memo: dict[int, Any]) -> ShardedLedgerManager:
        return ShardedLedgerManager(
            {dom: copy.deepcopy(shard, memo) for dom, shard in self.shards.items()},
            key_cache=Tier1KeyCache(self.key_cache.default_ttl_seconds),
        )

    def get_shard(self, domain_name: str, *, create: bool = True) -> MerkleLedger:
        if domain_name not in self.shards:
            if not create:
                return MerkleLedger([], domain_name=domain_name)
            self.shards[domain_name] = MerkleLedger([], domain_name=domain_name)
        return self.shards[domain_name]

    def shard_for_path(self, concept_path: str, *, create: bool = True) -> MerkleLedger:
        return self.get_shard(domain_for_concept_path(concept_path), create=create)

    @property
    def records(self) -> list[TemporalDeltaRecord]:
        """Flattened chronological view of all deltas across all domain shards."""
        all_recs: list[TemporalDeltaRecord] = []
        for dom in sorted(self.shards.keys()):
            all_recs.extend(self.shards[dom].records)
        all_recs.sort(key=lambda r: (r.effective_from, r.delta_id))
        return all_recs

    @property
    def head_hash(self) -> str:
        """Composite SHA-256 over all domain shard head hashes for O(S) cache invalidation."""
        if not self.shards:
            return GENESIS_PREV_HASH
        payload = "|".join(
            f"{dom}:{self.shards[dom].head_hash}" for dom in sorted(self.shards.keys())
        ).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def shard_head_hash(self, domain_name: str) -> str:
        return self.get_shard(domain_name, create=False).head_hash

    @classmethod
    def load(cls, bundle_dir: Path) -> ShardedLedgerManager:
        """Discover and load all domain-sharded ``<domain>/log.md`` ledgers inside ``bundle_dir``."""
        shards: dict[str, MerkleLedger] = {}
        if bundle_dir.exists():
            for log_path in sorted(bundle_dir.glob("*/log.md")):
                dom = log_path.parent.name
                if dom.startswith(".") or dom == "attesters":
                    continue
                shards[dom] = MerkleLedger.load(log_path, domain_name=dom)
        return cls(shards)

    def save(self, bundle_dir: Path) -> None:
        """Persist every domain shard ``<domain>/log.md`` using O(1) locked appends."""
        for dom, shard in sorted(self.shards.items()):
            shard.save(bundle_dir / dom / "log.md")

    def latest_asserted_record(self, concept_path: str) -> TemporalDeltaRecord | None:
        dom = domain_for_concept_path(concept_path)
        if dom not in self.shards:
            return None
        return self.shards[dom].latest_asserted_record(concept_path)

    def reconstruct_at(
        self,
        concept_path: str,
        tau: str | datetime,
        manifest: OkfDomainManifest | None = None,
        dns_txt_record: str | None = None,
        *,
        raise_on_tamper: bool = False,
    ) -> tuple[ConceptNode | None, TemporalDeltaRecord | None]:
        dom = domain_for_concept_path(concept_path)
        if dom not in self.shards:
            return None, None
        eff_manifest = manifest
        eff_dns = dns_txt_record
        if manifest is not None:
            self.key_cache.put(manifest, dns_txt_record)
            cached = self.key_cache.get(manifest.canonical_domain, allow_stale_airgapped=True)
            if cached is not None:
                eff_manifest, eff_dns = cached
        return self.shards[dom].reconstruct_at(
            concept_path,
            tau,
            manifest=eff_manifest,
            dns_txt_record=eff_dns,
            raise_on_tamper=raise_on_tamper,
        )

    def verify_domain_index(
        self,
        domain_name: str,
        nodes_by_path: dict[str, ConceptNode],
        domain_index_text: str | None,
    ) -> tuple[bool, str]:
        """Verify ``<domain>/index.md`` integrity against the shard's signed ``shard_merkle_root``.

        Defends Stage 1 Level-1 routing against Denial-of-Retrieval poisoning (Scenario S8).
        """
        shard = self.shards.get(domain_name)
        if shard is None or not shard.records:
            return False, f"no_signed_shard_ledger:{domain_name}"
        if domain_index_text is None:
            return False, f"missing_domain_index:{domain_name}/index.md"

        latest_by_path: dict[str, TemporalDeltaRecord] = {}
        for rec in shard.records:
            if rec.epistemic_status in (EpistemicStatus.ASSERTED, EpistemicStatus.INVALIDATED):
                latest_by_path[rec.concept_path] = rec

        active_hashes: dict[str, str] = {}
        for path, node in nodes_by_path.items():
            if domain_for_concept_path(path) != domain_name:
                continue
            latest_rec = latest_by_path.get(path)
            if latest_rec is not None and latest_rec.delta_type == DeltaType.REVOKE:
                continue
            active_hashes[path] = compute_node_digest(node)

        active_hashes[f"{domain_name}/index.md"] = compute_index_digest(domain_index_text)
        expected_root = compute_merkle_root(active_hashes)
        if shard.records[-1].shard_merkle_root != expected_root:
            return False, f"denial_of_retrieval_index_tampered:{domain_name}/index.md"
        return True, "verified_domain_index"

    def build_root_manifest(
        self,
        *,
        canonical_domain: str,
        index_summaries: dict[str, str],
        signing_key_id: str,
        private_key: Any,
        generated_at: str | None = None,
        manifest_id: str | None = None,
        external_anchor: dict[str, Any] | None = None,
    ) -> RootManifestRecord:
        """Build and sign periodic ``root_manifest.md`` aggregating all domain shard heads."""
        ts = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        mid = manifest_id or f"root-manifest-{ts[:10]}-{sum(len(s.records) for s in self.shards.values()):04d}"
        shard_heads: dict[str, ShardHeadSummary] = {}
        for dom, shard in sorted(self.shards.items()):
            if not shard.records:
                continue
            head = shard.records[-1]
            idx_text = index_summaries.get(f"{dom}/index.md", "")
            shard_heads[dom] = ShardHeadSummary(
                domain=dom,
                head_delta_id=head.delta_id,
                head_delta_sha256=head.delta_sha256,
                shard_merkle_root=head.shard_merkle_root,
                index_sha256=compute_index_digest(idx_text) if idx_text else "",
                delta_count=len(shard.records),
            )

        bundle_root = compute_merkle_root(
            {
                f"{dom}/log.md": f"{head.head_delta_sha256}:{head.shard_merkle_root}"
                for dom, head in shard_heads.items()
            }
        )
        rec = RootManifestRecord(
            manifest_id=mid,
            generated_at=ts,
            canonical_domain=canonical_domain,
            bundle_merkle_root=bundle_root,
            shard_heads=shard_heads,
            external_anchor=external_anchor,
            signing_key_id=signing_key_id,
        )
        rec.manifest_sha256 = compute_root_manifest_hash(rec)
        rec.ed25519_signature = sign_digest_hex(private_key, rec.manifest_sha256)
        return rec

    @classmethod
    def save_root_manifest(cls, bundle_dir: Path, root_manifest: RootManifestRecord) -> Path:
        out_path = bundle_dir / "root_manifest.md"
        yaml_text = yaml.safe_dump(
            root_manifest.model_dump(mode="json", exclude_none=False),
            sort_keys=False,
            allow_unicode=True,
            default_flow_style=False,
        ).strip()
        content = f"{cls.ROOT_MANIFEST_HEADER}```yaml\n{yaml_text}\n```\n"
        out_path.write_text(content, encoding="utf-8")
        return out_path

    @classmethod
    def load_root_manifest(cls, bundle_dir: Path) -> RootManifestRecord | None:
        manifest_path = bundle_dir / "root_manifest.md"
        if not manifest_path.exists():
            return None
        raw = manifest_path.read_text(encoding="utf-8")
        m = ROOT_MANIFEST_BLOCK_RE.search(raw)
        if not m:
            return None
        data = safe_load_yaml_no_aliases(m.group(1))
        return RootManifestRecord.model_validate(data)

    def verify_bundle(
        self,
        manifest: OkfDomainManifest,
        dns_txt_record: str | None,
        nodes_by_path: dict[str, ConceptNode],
        index_summaries: dict[str, str] | None = None,
        root_manifest: RootManifestRecord | None = None,
    ) -> tuple[bool, list[str]]:
        """Verify every domain shard ledger, concept digest, ``<domain>/index.md``, and ``root_manifest.md``."""
        errors: list[str] = []
        domains = set(self.shards.keys()) | {
            domain_for_concept_path(p) for p in nodes_by_path.keys()
        }

        for dom in sorted(domains):
            shard = self.shards.get(dom)
            dom_nodes = {
                p: n for p, n in nodes_by_path.items() if domain_for_concept_path(p) == dom
            }
            if shard is None:
                errors.append(f"[{dom}] Missing domain shard ledger {dom}/log.md")
                continue
            dom_index_text = (
                index_summaries.get(f"{dom}/index.md") if index_summaries is not None else None
            )
            ok_shard, shard_errs = shard.verify_shard(
                manifest, dns_txt_record, dom_nodes, domain_index_text=dom_index_text
            )
            if not ok_shard:
                errors.extend(shard_errs)

        if root_manifest is not None:
            rm_res = verify_root_manifest(manifest, dns_txt_record, root_manifest)
            if not rm_res.valid:
                errors.append(f"root_manifest.md failed verification: {rm_res.reason}")
            else:
                for dom, shard in sorted(self.shards.items()):
                    if not shard.records:
                        continue
                    head_entry = root_manifest.shard_heads.get(dom)
                    if head_entry is None:
                        errors.append(f"root_manifest.md missing shard head for domain {dom!r}")
                    elif (
                        head_entry.head_delta_sha256 != shard.head_hash
                        or head_entry.shard_merkle_root != shard.records[-1].shard_merkle_root
                    ):
                        errors.append(
                            f"root_manifest.md out of sync with {dom}/log.md head {shard.head_hash}"
                        )

        return len(errors) == 0, errors
