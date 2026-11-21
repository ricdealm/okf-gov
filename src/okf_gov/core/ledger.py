"""OKF-Gov Markdown AST-block parser, Ephemeral O(log D) SQLite Index, and Append-Only Merkle Ledger."""

from __future__ import annotations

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
    canonical_concept_hash,
    compute_delta_hash,
    compute_merkle_root,
    sign_digest_hex,
    verify_delta_with_manifest,
)
from okf_gov.core.models import (
    ConceptFrontmatter,
    ConceptNode,
    EpistemicStatus,
    FieldDiff,
    GovernanceState,
    GovernanceTier,
    OkfDomainManifest,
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


class LedgerImmutabilityError(ValueError):
    """Raised when an operation attempts to truncate or mutate historical log.md entries."""


class ConcurrencyConflictError(LedgerImmutabilityError):
    """Raised on compare-and-swap (CAS) head_hash mismatch during concurrent delta commits."""


class ConceptIntegrityError(ValueError):
    """Raised when a concept file fails SHA-256 or Merkle ledger provenance checks."""


def parse_iso8601(ts: str) -> datetime:
    """Parse an RFC 3339 / ISO 8601 timestamp string into a UTC-aware datetime."""
    normalized = ts.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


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

        # Detect Markdown GFM table block (header row + separator row + data rows)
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
    """Thread-safe, incremental Zero-Authority SQLite B-tree read index (O(log D) lookup & update)."""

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
                        epistemic_status TEXT NOT NULL,
                        t_start_us INTEGER NOT NULL,
                        t_end_us INTEGER
                    )
                    """
                )
                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_pit_lookup "
                    "ON deltas(concept_path, epistemic_status, t_start_us DESC)"
                )
                self._conn = conn
            return self._conn

    @staticmethod
    def _to_epoch_us(iso_ts: str) -> int:
        return int(parse_iso8601(iso_ts).timestamp() * 1_000_000)

    def sync(self, records: list[TemporalDeltaRecord], head_hash: str) -> None:
        """Synchronize B-tree intervals against ``head_hash`` incrementally in O(log D) per append."""
        with self._lock:
            if self.indexed_head_hash == head_hash and self.indexed_count == len(records):
                return

            conn = self._ensure_conn()

            # Fast O(delta_k * log D) incremental append path: ZERO DELETE FROM deltas, ZERO empty window
            if (
                self.indexed_count > 0
                and len(records) > self.indexed_count
                and records[self.indexed_count - 1].delta_sha256 == self.indexed_head_hash
            ):
                with conn:
                    for idx in range(self.indexed_count, len(records)):
                        rec = records[idx]
                        t_start_us = self._to_epoch_us(rec.effective_from)
                        explicit_end_us = (
                            self._to_epoch_us(rec.effective_until)
                            if rec.effective_until
                            else None
                        )
                        # Check if a later asserted record already supersedes this timestamp
                        later_row = conn.execute(
                            """
                            SELECT t_start_us FROM deltas
                            WHERE concept_path = ? AND epistemic_status = ? AND t_start_us > ?
                            ORDER BY t_start_us ASC LIMIT 1
                            """,
                            (rec.concept_path, EpistemicStatus.ASSERTED.value, t_start_us),
                        ).fetchone()
                        later_us = later_row[0] if later_row else None
                        if explicit_end_us is not None and later_us is not None:
                            t_end_us: int | None = min(explicit_end_us, later_us)
                        else:
                            t_end_us = explicit_end_us if explicit_end_us is not None else later_us

                        # Tighten t_end_us on the immediately preceding asserted record for this concept
                        if rec.epistemic_status == EpistemicStatus.ASSERTED:
                            prev_row = conn.execute(
                                """
                                SELECT record_idx, t_end_us FROM deltas
                                WHERE concept_path = ? AND epistemic_status = ? AND t_start_us <= ?
                                ORDER BY t_start_us DESC, record_idx DESC LIMIT 1
                                """,
                                (rec.concept_path, EpistemicStatus.ASSERTED.value, t_start_us),
                            ).fetchone()
                            if prev_row is not None:
                                prev_idx, prev_end = prev_row
                                new_prev_end = (
                                    t_start_us if prev_end is None else min(prev_end, t_start_us)
                                )
                                conn.execute(
                                    "UPDATE deltas SET t_end_us = ? WHERE record_idx = ?",
                                    (new_prev_end, prev_idx),
                                )

                        conn.execute(
                            "INSERT OR REPLACE INTO deltas"
                            "(record_idx, concept_path, epistemic_status, t_start_us, t_end_us) "
                            "VALUES (?, ?, ?, ?, ?)",
                            (idx, rec.concept_path, rec.epistemic_status.value, t_start_us, t_end_us),
                        )
                self.indexed_head_hash = head_hash
                self.indexed_count = len(records)
                return

            # Cold-load or history-reset atomic full build inside single transaction under RLock
            next_asserted_start_by_path: dict[str, int] = {}
            rows_to_insert: list[tuple[int, str, str, int, int | None]] = []

            for idx in range(len(records) - 1, -1, -1):
                rec = records[idx]
                t_start_us = self._to_epoch_us(rec.effective_from)
                explicit_end_us = (
                    self._to_epoch_us(rec.effective_until) if rec.effective_until else None
                )
                superseded_us = next_asserted_start_by_path.get(rec.concept_path)
                if explicit_end_us is not None and superseded_us is not None:
                    t_end_us = min(explicit_end_us, superseded_us)
                else:
                    t_end_us = explicit_end_us if explicit_end_us is not None else superseded_us

                rows_to_insert.append(
                    (idx, rec.concept_path, rec.epistemic_status.value, t_start_us, t_end_us)
                )
                if rec.epistemic_status == EpistemicStatus.ASSERTED:
                    next_asserted_start_by_path[rec.concept_path] = t_start_us

            with conn:
                conn.execute("DELETE FROM deltas")
                conn.executemany(
                    "INSERT INTO deltas(record_idx, concept_path, epistemic_status, t_start_us, t_end_us) "
                    "VALUES (?, ?, ?, ?, ?)",
                    rows_to_insert,
                )
            self.indexed_head_hash = head_hash
            self.indexed_count = len(records)

    def query_candidate_indices(self, concept_path: str, target_dt: datetime) -> list[int]:
        """Return candidate asserted delta indices covering ``target_dt`` in O(log D) B-tree lookup."""
        with self._lock:
            conn = self._ensure_conn()
            target_us = int(target_dt.timestamp() * 1_000_000)
            cur = conn.execute(
                """
                SELECT record_idx
                FROM deltas
                WHERE concept_path = ?
                  AND epistemic_status = ?
                  AND t_start_us <= ?
                  AND (t_end_us IS NULL OR ? < t_end_us)
                ORDER BY t_start_us DESC, record_idx DESC
                """,
                (concept_path, EpistemicStatus.ASSERTED.value, target_us, target_us),
            )
            return [row[0] for row in cur.fetchall()]

    def query_latest_asserted_index(self, concept_path: str) -> int | None:
        """Return the latest asserted delta index for ``concept_path`` in O(log D) time."""
        with self._lock:
            conn = self._ensure_conn()
            row = conn.execute(
                """
                SELECT record_idx
                FROM deltas
                WHERE concept_path = ? AND epistemic_status = ?
                ORDER BY record_idx DESC LIMIT 1
                """,
                (concept_path, EpistemicStatus.ASSERTED.value),
            ).fetchone()
            return int(row[0]) if row is not None else None


class MerkleLedger:
    """Strictly append-only RFC 6962 + RFC 8785 Merkle Temporal Delta Ledger backed by ``log.md``."""

    HEADER = (
        "# OKF-Gov Merkle Temporal Delta Ledger (`log.md`)\n\n"
        "> Strictly append-only provenance ledger. Historical records are immutable;\n"
        "> inline overwrites or truncations are prohibited.\n\n"
    )

    def __init__(self, records: list[TemporalDeltaRecord] | None = None) -> None:
        self.records: list[TemporalDeltaRecord] = list(records or [])
        self._ephemeral_index = EphemeralTemporalIndex()
        self._persisted_path: Path | None = None
        self._persisted_count: int = 0
        self._persisted_file_size: int = 0
        self._persisted_head_hash: str = GENESIS_PREV_HASH
        self._persisted_record_digests: list[str] = []

    def __deepcopy__(self, memo: dict[int, Any]) -> MerkleLedger:
        import copy

        return MerkleLedger(copy.deepcopy(self.records, memo))

    @staticmethod
    def _record_fingerprint(rec: TemporalDeltaRecord) -> str:
        raw = json.dumps(
            rec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    @classmethod
    def load(cls, log_path: Path) -> MerkleLedger:
        """Load and parse all delta records from a ``log.md`` file."""
        if not log_path.exists():
            return cls([])
        raw = log_path.read_text(encoding="utf-8")
        records: list[TemporalDeltaRecord] = []
        for _, yaml_block in DELTA_BLOCK_RE.findall(raw):
            data = safe_load_yaml_no_aliases(yaml_block)
            records.append(TemporalDeltaRecord.model_validate(data))
        ledger = cls(records)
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
        """Render the complete ``log.md`` document from the ordered delta sequence."""
        chunks = [self.HEADER]
        for rec in self.records:
            chunks.append(self._format_delta_block(rec))
        return "".join(chunks)

    def save(self, log_path: Path) -> None:
        """Persist ``log.md`` via O(1) locked incremental append (with fsync & immutability guard)."""
        log_path.parent.mkdir(parents=True, exist_ok=True)
        resolved = log_path.resolve()

        if log_path.exists():
            disk_size = log_path.stat().st_size
            # Fast O(1) incremental path when extending a known synchronized ledger file
            if (
                self._persisted_path == resolved
                and self._persisted_file_size == disk_size
                and len(self.records) >= self._persisted_count
            ):
                # Verify O(1) head continuity + O(1) tail check; verify no historical record mutated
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

            # Full disk verification path when saving from an external/cloned ledger instance
            existing = self.load(log_path)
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
        """Reject any truncation or historical modification (Scenario S10)."""
        if len(candidate) < len(previous):
            raise LedgerImmutabilityError(
                f"Truncation prohibited: existing log has {len(previous)} deltas, got {len(candidate)}"
            )
        for idx, old_rec in enumerate(previous):
            if candidate[idx].model_dump(mode="json") != old_rec.model_dump(mode="json"):
                raise LedgerImmutabilityError(
                    f"Historical delta at index {idx} ({old_rec.delta_id}) cannot be modified"
                )

    @property
    def head_hash(self) -> str:
        """Return H(Delta_{k-1}) for chaining the next delta."""
        if not self.records:
            return GENESIS_PREV_HASH
        return self.records[-1].delta_sha256

    def prepare_unsigned_delta(
        self,
        *,
        delta_id: str,
        concept_node: ConceptNode,
        bundle_hashes: dict[str, str],
        effective_from: str,
        governance_tier: GovernanceTier,
        workflow_state: GovernanceState,
        author: str,
        proposed_by: str,
        approved_by: str,
        rationale: str,
        diff: list[FieldDiff],
        signing_key_id: str,
        effective_until: str | None = None,
        expected_prev_hash: str | None = None,
    ) -> TemporalDeltaRecord:
        """Build preimage-complete delta record (Eq. 1a) ready for KMS or out-of-band signing."""
        prev_hash = self.head_hash
        if expected_prev_hash is not None and expected_prev_hash != prev_hash:
            raise ConcurrencyConflictError(
                f"CAS conflict on log.md head_hash: expected {expected_prev_hash}, got {prev_hash}"
            )

        concept_digest = compute_node_digest(concept_node)
        updated_bundle_hashes = dict(bundle_hashes)
        updated_bundle_hashes[concept_node.path] = concept_digest
        merkle_root = compute_merkle_root(updated_bundle_hashes)
        delta_hash = compute_delta_hash(
            prev_delta_sha256=prev_hash,
            bundle_merkle_root=merkle_root,
            concept_content_sha256=concept_digest,
            effective_from=effective_from,
            concept_path=concept_node.path,
            diff_items=diff,
            delta_id=delta_id,
            effective_until=effective_until,
            epistemic_status=concept_node.frontmatter.epistemic_status.value,
            governance_tier=governance_tier.value,
            signing_key_id=signing_key_id,
            approved_by=approved_by,
        )

        concept_node.frontmatter.content_sha256 = concept_digest
        concept_node.frontmatter.last_delta_id = delta_id

        return TemporalDeltaRecord(
            delta_id=delta_id,
            concept_path=concept_node.path,
            effective_from=effective_from,
            effective_until=effective_until,
            prev_delta_sha256=prev_hash,
            bundle_merkle_root=merkle_root,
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
            concept_snapshot={
                "frontmatter": concept_node.frontmatter.model_dump(mode="json", exclude_none=True),
                "body": concept_node.body.strip(),
            },
        )

    def append_signed_delta(
        self,
        *,
        delta_id: str,
        concept_node: ConceptNode,
        bundle_hashes: dict[str, str],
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
        effective_until: str | None = None,
        expected_prev_hash: str | None = None,
    ) -> TemporalDeltaRecord:
        """Compute RFC 6962 Merkle root, Eq. (1a) w/ H(x_v^(k)), sign or attach out-of-band sig, and append."""
        if private_key is None and not ed25519_signature:
            raise ValueError("Either private_key or out-of-band ed25519_signature must be supplied")

        record = self.prepare_unsigned_delta(
            delta_id=delta_id,
            concept_node=concept_node,
            bundle_hashes=bundle_hashes,
            effective_from=effective_from,
            governance_tier=governance_tier,
            workflow_state=workflow_state,
            author=author,
            proposed_by=proposed_by,
            approved_by=approved_by,
            rationale=rationale,
            diff=diff,
            signing_key_id=signing_key_id,
            effective_until=effective_until,
            expected_prev_hash=expected_prev_hash,
        )
        record.ed25519_signature = (
            ed25519_signature
            if ed25519_signature
            else sign_digest_hex(private_key, record.delta_sha256)
        )
        self.records.append(record)
        self._ephemeral_index.sync(self.records, self.head_hash)
        return record

    def verify_bundle(
        self,
        manifest: OkfDomainManifest,
        dns_txt_record: str | None,
        nodes_by_path: dict[str, ConceptNode],
    ) -> tuple[bool, list[str]]:
        """Verify full hash chain, Ed25519 signatures, historical snapshots, RFC 6962 Merkle roots, and disk tampering."""
        errors: list[str] = []
        expected_prev = GENESIS_PREV_HASH

        for idx, rec in enumerate(self.records):
            if rec.prev_delta_sha256 != expected_prev:
                errors.append(
                    f"Broken hash chain at index {idx} ({rec.delta_id}): "
                    f"expected prev={expected_prev}, got {rec.prev_delta_sha256}"
                )
            node = nodes_by_path.get(rec.concept_path)
            domain = node.frontmatter.canonical_domain if node else manifest.canonical_domain
            res = verify_delta_with_manifest(manifest, dns_txt_record, rec, domain)
            if not res.valid:
                errors.append(f"Delta {rec.delta_id} failed crypto check: {res.reason}")
            expected_prev = rec.delta_sha256

        latest_by_path: dict[str, TemporalDeltaRecord] = {}
        for rec in self.records:
            if rec.epistemic_status == EpistemicStatus.ASSERTED:
                latest_by_path[rec.concept_path] = rec

        active_hashes: dict[str, str] = {}
        for path, node in nodes_by_path.items():
            actual_digest = compute_node_digest(node)
            if node.frontmatter.content_sha256 != actual_digest:
                errors.append(
                    f"Inline overwrite detected on {path}: "
                    f"computed SHA-256 {actual_digest} != frontmatter {node.frontmatter.content_sha256}"
                )
            latest_rec = latest_by_path.get(path)
            if latest_rec is None:
                errors.append(f"Unlogged concept {path}: no asserted delta in log.md")
            elif latest_rec.concept_content_sha256 != actual_digest:
                errors.append(
                    f"Concept {path} digest mismatch against signed ledger delta {latest_rec.delta_id}"
                )
            active_hashes[path] = actual_digest

        if self.records and active_hashes:
            expected_root = compute_merkle_root(active_hashes)
            if self.records[-1].bundle_merkle_root != expected_root:
                errors.append(
                    f"Final bundle Merkle root mismatch: expected {expected_root}, "
                    f"got {self.records[-1].bundle_merkle_root}"
                )

        return len(errors) == 0, errors

    def latest_asserted_record(self, concept_path: str) -> TemporalDeltaRecord | None:
        """Resolve the most recent asserted delta for ``concept_path`` in O(log D) via SQLite index."""
        self._ephemeral_index.sync(self.records, self.head_hash)
        idx = self._ephemeral_index.query_latest_asserted_index(concept_path)
        return self.records[idx] if idx is not None else None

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

        # Fail-closed: NEVER silently downgrade to an older version if the governing delta at tau is tampered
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
        # Mandatory H(x_hat_v(tau)) == H(x_v^(k)) snapshot integrity verification
        if compute_node_digest(reconstructed_node) != matched_record.concept_content_sha256:
            if raise_on_tamper:
                raise ConceptIntegrityError(
                    f"Historical snapshot digest mismatch for {matched_record.delta_id}"
                )
            return None, None

        return reconstructed_node, matched_record
