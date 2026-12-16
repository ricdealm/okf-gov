"""OKF-Gov Alpha Sidecar Ledger (.okf/ledger.jsonl), O(1) Content-Addressed Snapshots (.okf/history/), Human log.md, and O(log D) SQLite Index."""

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

from okf_gov.core.conformance import is_concept_markdown
from okf_gov.core.crypto import (
    GENESIS_PREV_HASH,
    DomainKeyCache,
    compute_delta_hash,
    compute_markdown_bytes_sha256,
    jcs_canonical_json,
    normalize_markdown_bytes,
    sign_digest_hex,
    verify_delta_with_manifest,
)
from okf_gov.core.models import (
    ACTIVE_CONCEPT_STATUSES,
    ActorEvent,
    ConceptFrontmatter,
    ConceptNode,
    DeltaType,
    EpistemicStatus,
    GovernanceTier,
    OkfDomainManifest,
    TemporalDeltaRecord,
    Triplet,
)
from okf_gov.core.paths import resolve_okf_path
from okf_gov.core.security import safe_load_yaml_no_aliases

FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?(.*)\Z", re.DOTALL)
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
BULLET_KV_RE = re.compile(r"^\s*[-*+]\s+\*\*([^*:]+):?\*\*:?\s*(.+)$")
PROSE_KV_RE = re.compile(r"^\s*\*\*([^*:]+):\*\*\s*(.+)$")
HEADING_RE = re.compile(r"^\s*(#{1,6})\s+(.+?)\s*$")
TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?\s*$")

LEDGER_REL_PATH = ".okf/ledger.jsonl"
HISTORY_REL_DIR = ".okf/history"
HUMAN_LOG_REL_PATH = "log.md"


class LedgerImmutabilityError(ValueError):
    """Raised when an operation attempts to truncate, mutate, or illicitly back-date ledger entries."""


class ConcurrencyConflictError(LedgerImmutabilityError):
    """Raised on compare-and-swap (CAS) head_hash mismatch during concurrent commits."""


class ConceptIntegrityError(ValueError):
    """Raised when a concept file or snapshot fails SHA-256 or cryptographic provenance checks."""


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
    """Extract top-level directory segment for a bundle-relative concept path."""
    parts = Path(concept_path).parts
    return parts[0] if len(parts) > 1 else "root"


def extract_relative_links(body: str) -> list[str]:
    """Extract bundle-internal Markdown hyperlinks (excluding external URI schemes) from body."""
    links: list[str] = []
    for _, target in MD_LINK_RE.findall(body):
        cleaned = target.split("#", 1)[0].strip()
        if cleaned and resolve_okf_path("", cleaned).kind != "external_uri":
            if cleaned not in links:
                links.append(cleaned)
    return links


def resolve_link_path(source_concept_path: str, relative_target: str) -> str:
    """Normalize a bundle-internal Markdown hyperlink or OKF path to a bundle-relative POSIX path (§6.2)."""
    res = resolve_okf_path(source_concept_path, relative_target)
    if res.escaped_root:
        raise ValueError(
            f"Relative link {relative_target!r} escapes bundle root from {source_concept_path!r}"
        )
    if res.resolved_posix is None:
        return relative_target.strip()
    return res.resolved_posix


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

        if line.strip() and not line.lstrip().startswith(("-", "*", "+")):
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
    *,
    canonical_domain: str = "",
    delta_id: str = "uncommitted",
    effective_from: str | None = None,
    epistemic_status: EpistemicStatus = EpistemicStatus.ASSERTED,
) -> list[Triplet]:
    """Extract structured (Subject, Predicate, Object) triplets across Markdown AST blocks & tables."""
    subject = frontmatter.title or Path(concept_path).stem.replace("_", " ").title()
    gen_at = (
        frontmatter.generated.at
        if isinstance(frontmatter.generated, ActorEvent)
        else None
    )
    src_mod = (
        frontmatter.sources[0].last_modified
        if (frontmatter.sources and frontmatter.sources[0].last_modified)
        else None
    )
    eff = effective_from or src_mod or gen_at or "1970-01-01T00:00:00Z"
    ast_blocks = parse_markdown_ast_blocks(body)
    triplets: list[Triplet] = []

    for predicate, clean_obj in ast_blocks["kv_items"]:
        triplets.append(
            Triplet(
                subject=subject,
                predicate=predicate,
                obj=clean_obj,
                concept_path=concept_path,
                canonical_domain=canonical_domain,
                epistemic_status=epistemic_status,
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
                        canonical_domain=canonical_domain,
                        epistemic_status=epistemic_status,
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
                canonical_domain=canonical_domain,
                epistemic_status=epistemic_status,
                delta_id=delta_id,
                effective_from=eff,
            )
        )

    return triplets


def parse_concept_markdown(
    concept_path: str,
    raw_text: str,
    *,
    canonical_domain: str = "",
    delta_id: str = "uncommitted",
    effective_from: str | None = None,
    epistemic_status: EpistemicStatus = EpistemicStatus.ASSERTED,
) -> ConceptNode:
    """Parse a pure OKF v0.2 Markdown file with YAML frontmatter into a ``ConceptNode``."""
    normalized = raw_text.replace("\r\n", "\n")
    match = FRONTMATTER_RE.match(normalized)
    if not match:
        raise ValueError(f"Missing valid YAML frontmatter in {concept_path}")
    raw_yaml, body = match.group(1), match.group(2).strip()
    data = safe_load_yaml_no_aliases(raw_yaml) or {}
    frontmatter = ConceptFrontmatter.model_validate(data)
    links = [resolve_link_path(concept_path, lnk) for lnk in extract_relative_links(body)]
    resolved_status = frontmatter.epistemic_status or epistemic_status
    triplets = extract_triplets_from_node(
        concept_path,
        frontmatter,
        body,
        canonical_domain=canonical_domain,
        delta_id=delta_id,
        effective_from=effective_from,
        epistemic_status=resolved_status,
    )
    return ConceptNode(
        path=concept_path,
        frontmatter=frontmatter,
        body=body,
        links=links,
        triplets=triplets,
    )


def serialize_concept_markdown(node: ConceptNode) -> str:
    """Serialize a ``ConceptNode`` losslessly to pure OKF v0.3/v0.2 YAML-frontmatter Markdown.

    Omits empty optional collections (``tags: []``, ``sources: []``, ``supersedes: []``) and ``None``
    fields so canonical files stay minimal and human-readable.
    """
    fm_dict = node.frontmatter.model_dump(mode="json", by_alias=True, exclude_none=True)
    if fm_dict.get("tags") == []:
        fm_dict.pop("tags", None)
    if fm_dict.get("sources") == []:
        fm_dict.pop("sources", None)
    if fm_dict.get("supersedes") == []:
        fm_dict.pop("supersedes", None)
    if isinstance(fm_dict.get("attester"), dict):
        if fm_dict["attester"].get("parameters") == {}:
            fm_dict["attester"].pop("parameters", None)
    yaml_text = yaml.safe_dump(
        fm_dict, sort_keys=False, allow_unicode=True, default_flow_style=False
    ).strip()
    return f"---\n{yaml_text}\n---\n\n{node.body.strip()}\n"


def compute_node_digest(node: ConceptNode) -> str:
    """Compute exact content-addressed SHA-256 digest over serialized pure OKF v0.2 Markdown bytes."""
    return compute_markdown_bytes_sha256(serialize_concept_markdown(node))


class EphemeralTemporalIndex:
    """Thread-safe local SQLite B-tree read cache deriving ``[effective_from, effective_until)`` in O(log D)."""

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
        """Synchronize derived half-open B-tree intervals incrementally in O(log D)."""
        with self._lock:
            if self.indexed_head_hash == head_hash and self.indexed_count == len(records):
                return

            conn = self._ensure_conn()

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

                        if is_governing:
                            prev_row = conn.execute(
                                """
                                SELECT record_idx, t_end_us FROM deltas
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

            by_path: dict[str, list[tuple[int, TemporalDeltaRecord, int]]] = {}
            for idx, rec in enumerate(records):
                by_path.setdefault(rec.concept_path, []).append(
                    (idx, rec, self._to_epoch_us(rec.effective_from))
                )

            rows_to_insert: list[tuple[int, str, str, str, int, int | None]] = []
            for path, items in by_path.items():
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
        """Return governing delta indices covering ``target_dt`` ordered by valid-time & sequence."""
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

    def query_latest_governing_index(self, concept_path: str) -> int | None:
        """Return latest governing delta index for ``concept_path`` in O(log D)."""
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


class SidecarLedger:
    """Strictly append-only cryptographic sidecar (``.okf/ledger.jsonl``) + O(1) snapshots (``.okf/history/``) + human ``log.md``."""

    def __init__(
        self,
        records: list[TemporalDeltaRecord] | None = None,
        *,
        snapshots: dict[str, str] | None = None,
        bundle_dir: Path | None = None,
    ) -> None:
        self.records: list[TemporalDeltaRecord] = list(records or [])
        self._memory_snapshots: dict[str, str] = dict(snapshots or {})
        self.bundle_dir: Path | None = bundle_dir
        self._ephemeral_index = EphemeralTemporalIndex()
        self.key_cache = DomainKeyCache()
        self._persisted_path: Path | None = None
        self._persisted_count: int = 0
        self._persisted_file_size: int = 0
        self._persisted_head_hash: str = GENESIS_PREV_HASH
        self._persisted_record_digests: list[str] = []

    def __deepcopy__(self, memo: dict[int, Any]) -> SidecarLedger:
        cloned = SidecarLedger(
            copy.deepcopy(self.records, memo),
            snapshots=copy.deepcopy(self._memory_snapshots, memo),
            bundle_dir=self.bundle_dir,
        )
        return cloned

    @property
    def head_hash(self) -> str:
        """Return H(Delta_{k-1}) for chaining the next append-only delta."""
        if not self.records:
            return GENESIS_PREV_HASH
        return self.records[-1].delta_sha256

    @staticmethod
    def _record_fingerprint(rec: TemporalDeltaRecord) -> str:
        return hashlib.sha256(
            jcs_canonical_json(rec.model_dump(mode="json")).encode("utf-8")
        ).hexdigest()

    @staticmethod
    def format_jsonl_line(rec: TemporalDeltaRecord) -> str:
        """Serialize a single ledger delta as one compact RFC 8785 JCS JSONL line."""
        return jcs_canonical_json(rec.model_dump(mode="json")) + "\n"

    @staticmethod
    def format_human_log_entry(rec: TemporalDeltaRecord) -> str:
        """Format a human-readable ``log.md`` bullet matching Appendix A.3."""
        date_str = rec.effective_from[:10] if len(rec.effective_from) >= 10 else rec.effective_from
        approver = rec.approved_by or rec.signing_key_id
        action_prefix = "[REVOKED] " if rec.delta_type == DeltaType.REVOKE else ""
        return (
            f"* **{date_str}** | `{rec.concept_path}` | {action_prefix}{rec.rationale} "
            f"(Approved by {approver}; Delta ID: `{rec.delta_id}`)."
        )

    def render_human_log(self) -> str:
        """Render the complete human-readable ``log.md`` narrative (Appendix A.3)."""
        lines = ["## Revision History Log", ""]
        for rec in self.records:
            lines.append(self.format_human_log_entry(rec))
        return "\n".join(lines).rstrip() + "\n"

    @classmethod
    def load(cls, bundle_dir: Path) -> SidecarLedger:
        """Load ``.okf/ledger.jsonl`` and verify append-only structure."""
        ledger_path = bundle_dir / LEDGER_REL_PATH
        records: list[TemporalDeltaRecord] = []
        if ledger_path.exists():
            for line_num, raw_line in enumerate(
                ledger_path.read_text(encoding="utf-8").splitlines(), start=1
            ):
                stripped = raw_line.strip()
                if not stripped:
                    continue
                try:
                    data = json.loads(stripped)
                    records.append(TemporalDeltaRecord.model_validate(data))
                except Exception as exc:
                    raise ConceptIntegrityError(
                        f"Malformed JSONL record at {LEDGER_REL_PATH}:{line_num}: {exc}"
                    ) from exc

        # Preload snapshots from .okf/history/ lazily on read (or keep bundle_dir pointer for O(1) disk lookup)
        ledger = cls(records, bundle_dir=bundle_dir)
        if ledger_path.exists():
            ledger._persisted_path = ledger_path.resolve()
            ledger._persisted_count = len(records)
            ledger._persisted_file_size = ledger_path.stat().st_size
            ledger._persisted_head_hash = ledger.head_hash
            ledger._persisted_record_digests = [cls._record_fingerprint(r) for r in records]
        return ledger

    @staticmethod
    def assert_append_only_extension(
        previous: list[TemporalDeltaRecord], candidate: list[TemporalDeltaRecord]
    ) -> None:
        """Reject any truncation or historical modification."""
        if len(candidate) < len(previous):
            raise LedgerImmutabilityError(
                f"Truncation prohibited: existing ledger has {len(previous)} deltas, got {len(candidate)}"
            )
        for idx, old_rec in enumerate(previous):
            if candidate[idx].model_dump(mode="json") != old_rec.model_dump(mode="json"):
                raise LedgerImmutabilityError(
                    f"Historical delta at index {idx} ({old_rec.delta_id}) cannot be modified"
                )

    def save(self, bundle_dir: Path | None = None) -> None:
        """Persist ``.okf/ledger.jsonl`` via O(1) locked incremental append, write snapshots, and sync ``log.md``."""
        target_dir = bundle_dir or self.bundle_dir
        if target_dir is None:
            return
        self.bundle_dir = target_dir
        ledger_path = target_dir / LEDGER_REL_PATH
        history_dir = target_dir / HISTORY_REL_DIR
        human_log_path = target_dir / HUMAN_LOG_REL_PATH
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        history_dir.mkdir(parents=True, exist_ok=True)
        resolved = ledger_path.resolve()

        # Persist any in-memory content-addressed snapshots immutably (write-once)
        for digest, raw_md in self._memory_snapshots.items():
            snap_path = history_dir / f"{digest}.md"
            if not snap_path.exists():
                snap_path.write_bytes(normalize_markdown_bytes(raw_md))

        if ledger_path.exists():
            disk_size = ledger_path.stat().st_size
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
                if new_records:
                    with ledger_path.open("a", encoding="utf-8") as fh:
                        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                        try:
                            for rec in new_records:
                                fh.write(self.format_jsonl_line(rec))
                            fh.flush()
                            os.fsync(fh.fileno())
                        finally:
                            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                    self._persisted_count = len(self.records)
                    self._persisted_file_size = ledger_path.stat().st_size
                    self._persisted_head_hash = self.head_hash
                    self._persisted_record_digests.extend(
                        self._record_fingerprint(r) for r in new_records
                    )
                    self._append_human_log(human_log_path, new_records)
                return

            existing = self.load(target_dir)
            self.assert_append_only_extension(existing.records, self.records)
            new_records = self.records[len(existing.records) :]
            if new_records:
                with ledger_path.open("a", encoding="utf-8") as fh:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                    try:
                        for rec in new_records:
                            fh.write(self.format_jsonl_line(rec))
                        fh.flush()
                        os.fsync(fh.fileno())
                    finally:
                        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                self._append_human_log(human_log_path, new_records)
            self._persisted_path = resolved
            self._persisted_count = len(self.records)
            self._persisted_file_size = ledger_path.stat().st_size
            self._persisted_head_hash = self.head_hash
            self._persisted_record_digests = [self._record_fingerprint(r) for r in self.records]
            return

        with ledger_path.open("w", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                for rec in self.records:
                    fh.write(self.format_jsonl_line(rec))
                fh.flush()
                os.fsync(fh.fileno())
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        human_log_path.write_text(self.render_human_log(), encoding="utf-8")
        self._persisted_path = resolved
        self._persisted_count = len(self.records)
        self._persisted_file_size = ledger_path.stat().st_size
        self._persisted_head_hash = self.head_hash
        self._persisted_record_digests = [self._record_fingerprint(r) for r in self.records]

    def _append_human_log(
        self, human_log_path: Path, new_records: list[TemporalDeltaRecord]
    ) -> None:
        if not human_log_path.exists():
            human_log_path.write_text(self.render_human_log(), encoding="utf-8")
            return
        with human_log_path.open("a", encoding="utf-8") as fh:
            for rec in new_records:
                fh.write(self.format_human_log_entry(rec) + "\n")

    def store_snapshot(self, raw_markdown: str, *, bundle_dir: Path | None = None) -> str:
        """Store immutable content-addressed snapshot at ``.okf/history/<sha256>.md`` and return digest."""
        norm_bytes = normalize_markdown_bytes(raw_markdown)
        digest = hashlib.sha256(norm_bytes).hexdigest()
        self._memory_snapshots[digest] = norm_bytes.decode("utf-8")
        target_dir = bundle_dir or self.bundle_dir
        if target_dir is not None:
            hist_dir = target_dir / HISTORY_REL_DIR
            hist_dir.mkdir(parents=True, exist_ok=True)
            snap_path = hist_dir / f"{digest}.md"
            if not snap_path.exists():
                snap_path.write_bytes(norm_bytes)
        return digest

    def load_verified_snapshot_bytes(
        self, content_sha256: str, *, bundle_dir: Path | None = None
    ) -> tuple[str | None, str]:
        """O(1) lookup & fail-closed SHA-256 verification of ``.okf/history/<content_sha256>.md``."""
        target_dir = bundle_dir or self.bundle_dir
        raw_bytes: bytes | None = None
        if target_dir is not None:
            snap_path = target_dir / HISTORY_REL_DIR / f"{content_sha256}.md"
            if snap_path.exists():
                raw_bytes = normalize_markdown_bytes(snap_path.read_bytes())
        if raw_bytes is None and content_sha256 in self._memory_snapshots:
            raw_bytes = normalize_markdown_bytes(self._memory_snapshots[content_sha256])

        if raw_bytes is None:
            return None, f"Missing immutable snapshot .okf/history/{content_sha256}.md"

        actual = hashlib.sha256(raw_bytes).hexdigest()
        if actual != content_sha256:
            return (
                None,
                f"Tampered snapshot .okf/history/{content_sha256}.md: "
                f"computed SHA-256 {actual} != expected {content_sha256}",
            )
        return raw_bytes.decode("utf-8"), "ok"

    def latest_governing_record(self, concept_path: str) -> TemporalDeltaRecord | None:
        """Resolve latest governing delta for ``concept_path`` in O(log D)."""
        self._ephemeral_index.sync(self.records, self.head_hash)
        idx = self._ephemeral_index.query_latest_governing_index(concept_path)
        return self.records[idx] if idx is not None else None

    def prepare_unsigned_delta(
        self,
        *,
        delta_id: str,
        concept_path: str,
        raw_markdown: str | None,
        effective_from: str,
        recorded_at: str | None = None,
        governance_tier: GovernanceTier,
        author: str,
        proposed_by: str,
        approved_by: str | None,
        rationale: str,
        signing_key_id: str,
        delta_type: DeltaType = DeltaType.UPSERT,
        supersedes_delta_id: str | None = None,
        expected_prev_hash: str | None = None,
        allow_bitemporal_override: bool = False,
    ) -> TemporalDeltaRecord:
        """Build a preimage-complete 15-field Eq. (1a) delta record awaiting out-of-band Ed25519 signature."""
        prev_hash = self.head_hash
        if expected_prev_hash is not None and expected_prev_hash != prev_hash:
            raise ConcurrencyConflictError(
                f"CAS conflict on .okf/ledger.jsonl head_hash: expected {expected_prev_hash}, got {prev_hash}"
            )

        prior_rec = self.latest_governing_record(concept_path)
        if prior_rec is not None:
            new_dt = parse_iso8601(effective_from)
            prior_dt = parse_iso8601(prior_rec.effective_from)
            if new_dt < prior_dt:
                if not (allow_bitemporal_override and governance_tier == GovernanceTier.TIER_B):
                    raise LedgerImmutabilityError(
                        f"Retroactive back-dating prohibited for {concept_path}: "
                        f"effective_from={effective_from} precedes latest delta {prior_rec.delta_id} ({prior_rec.effective_from})"
                    )
            elif new_dt == prior_dt and not (
                allow_bitemporal_override and governance_tier == GovernanceTier.TIER_B
            ):
                raise LedgerImmutabilityError(
                    f"Duplicate effective_from={effective_from} for {concept_path} requires explicit Tier B override"
                )

        resolved_supersedes = (
            supersedes_delta_id
            if supersedes_delta_id is not None
            else (prior_rec.delta_id if prior_rec is not None else None)
        )
        resolved_recorded_at = recorded_at or datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )

        if delta_type == DeltaType.REVOKE:
            epistemic = EpistemicStatus.INVALIDATED
            content_digest = hashlib.sha256(
                f"revoked:{concept_path}:{effective_from}:{delta_id}".encode("utf-8")
            ).hexdigest()
        else:
            if raw_markdown is None:
                raise ValueError("raw_markdown is required for UPSERT deltas")
            epistemic = EpistemicStatus.ASSERTED
            content_digest = compute_markdown_bytes_sha256(raw_markdown)

        delta_hash = compute_delta_hash(
            approved_by=approved_by,
            author=author,
            concept_path=concept_path,
            content_sha256=content_digest,
            delta_id=delta_id,
            delta_type=delta_type,
            effective_from=effective_from,
            epistemic_status=epistemic,
            governance_tier=governance_tier,
            prev_delta_sha256=prev_hash,
            proposed_by=proposed_by,
            rationale=rationale,
            recorded_at=resolved_recorded_at,
            signing_key_id=signing_key_id,
            supersedes_delta_id=resolved_supersedes,
        )

        return TemporalDeltaRecord(
            delta_id=delta_id,
            concept_path=concept_path,
            delta_type=delta_type,
            effective_from=effective_from,
            recorded_at=resolved_recorded_at,
            supersedes_delta_id=resolved_supersedes,
            content_sha256=content_digest,
            prev_delta_sha256=prev_hash,
            epistemic_status=epistemic,
            governance_tier=governance_tier,
            author=author,
            proposed_by=proposed_by,
            approved_by=approved_by,
            rationale=rationale,
            signing_key_id=signing_key_id,
            delta_sha256=delta_hash,
            ed25519_signature="",
        )

    def commit_signed_delta(
        self,
        signed_record: TemporalDeltaRecord,
        manifest: OkfDomainManifest,
        *,
        raw_markdown: str | None = None,
        bundle_dir: Path | None = None,
    ) -> TemporalDeltaRecord:
        """Verify Ed25519 signature, store immutable snapshot, and append strictly to ``.okf/ledger.jsonl``."""
        if signed_record.prev_delta_sha256 != self.head_hash:
            raise ConcurrencyConflictError(
                f"CAS conflict on .okf/ledger.jsonl: expected prev_delta_sha256={self.head_hash}, "
                f"got {signed_record.prev_delta_sha256}"
            )
        ver = verify_delta_with_manifest(manifest, signed_record)
        if not ver.valid:
            raise ConceptIntegrityError(f"Delta signature verification failed: {ver.reason}")

        if signed_record.delta_type == DeltaType.UPSERT:
            if raw_markdown is None:
                raise ConceptIntegrityError("raw_markdown required to store immutable snapshot")
            digest = self.store_snapshot(raw_markdown, bundle_dir=bundle_dir)
            if digest != signed_record.content_sha256:
                raise ConceptIntegrityError(
                    f"Snapshot SHA-256 mismatch: {digest} != {signed_record.content_sha256}"
                )

        self.records.append(signed_record)
        return signed_record

    def append_signed_delta(
        self,
        *,
        delta_id: str,
        concept_node: ConceptNode,
        effective_from: str,
        recorded_at: str | None = None,
        governance_tier: GovernanceTier,
        author: str,
        proposed_by: str,
        approved_by: str | None,
        rationale: str,
        signing_key_id: str,
        private_key: Any,
        manifest: OkfDomainManifest | None = None,
        delta_type: DeltaType = DeltaType.UPSERT,
        supersedes_delta_id: str | None = None,
        expected_prev_hash: str | None = None,
        allow_bitemporal_override: bool = False,
        bundle_dir: Path | None = None,
    ) -> TemporalDeltaRecord:
        """Prepare, sign (Eq. 1b), store immutable snapshot, and append delta."""
        raw_md = serialize_concept_markdown(concept_node) if delta_type == DeltaType.UPSERT else None
        rec = self.prepare_unsigned_delta(
            delta_id=delta_id,
            concept_path=concept_node.path,
            raw_markdown=raw_md,
            effective_from=effective_from,
            recorded_at=recorded_at,
            governance_tier=governance_tier,
            author=author,
            proposed_by=proposed_by,
            approved_by=approved_by,
            rationale=rationale,
            signing_key_id=signing_key_id,
            delta_type=delta_type,
            supersedes_delta_id=supersedes_delta_id,
            expected_prev_hash=expected_prev_hash,
            allow_bitemporal_override=allow_bitemporal_override,
        )
        rec.ed25519_signature = sign_digest_hex(private_key, rec.delta_sha256)
        if manifest is not None:
            return self.commit_signed_delta(
                rec, manifest, raw_markdown=raw_md, bundle_dir=bundle_dir
            )
        if raw_md is not None:
            self.store_snapshot(raw_md, bundle_dir=bundle_dir)
        self.records.append(rec)
        return rec

    def resolve_governing_delta(
        self, concept_path: str, tau: str
    ) -> TemporalDeltaRecord | None:
        """Resolve the governing delta Δ_k for ``concept_path`` at timestamp ``tau`` in O(log D)."""
        self._ephemeral_index.sync(self.records, self.head_hash)
        target_dt = parse_iso8601(tau)
        indices = self._ephemeral_index.query_candidate_indices(concept_path, target_dt)
        if not indices:
            return None
        return self.records[indices[0]]

    def reconstruct_concept_at(
        self,
        concept_path: str,
        tau: str,
        manifest: OkfDomainManifest,
        *,
        bundle_dir: Path | None = None,
        current_disk_bytes: bytes | str | None = None,
    ) -> tuple[ConceptNode | None, TemporalDeltaRecord | None, str]:
        """Execute Stage 2 fail-closed 5-condition gate I_valid(v, tau) in O(log D) + O(1) snapshot read.

        Conditions (Section 3.2):
          (i)   Governing delta Δ_k with effective_from <= tau < effective_until and delta_type != revoke;
          (ii)  Ed25519 signature σ_k verifies against manifest key valid at recorded_at;
          (iii) Content-addressed snapshot .okf/history/<content_sha256>.md matches SHA-256(bytes);
                (and if evaluating the latest active version with current_disk_bytes supplied, verifies
                the working .md file has not been tampered inline);
          (iv)  YAML metadata satisfies status == 'active' and tau < stale_after;
          (v)   epistemic_status == 'asserted'.
        """
        delta = self.resolve_governing_delta(concept_path, tau)
        if delta is None:
            return None, None, f"no_governing_delta_at_tau:{tau}"

        if delta.delta_type == DeltaType.REVOKE:
            return None, delta, f"revoked_at_tau:{delta.delta_id}"

        if delta.epistemic_status != EpistemicStatus.ASSERTED:
            return None, delta, f"epistemic_status_not_asserted:{delta.epistemic_status.value}"

        ver = verify_delta_with_manifest(manifest, delta)
        if not ver.valid:
            return None, delta, f"crypto_verification_failed:{ver.reason}"

        raw_md, snap_reason = self.load_verified_snapshot_bytes(
            delta.content_sha256, bundle_dir=bundle_dir
        )
        if raw_md is None:
            return None, delta, f"snapshot_integrity_failed:{snap_reason}"

        # Detect inline working-tree tampering when querying the currently active head delta
        if current_disk_bytes is not None:
            latest = self.latest_governing_record(concept_path)
            if latest is not None and latest.delta_id == delta.delta_id:
                disk_sha = compute_markdown_bytes_sha256(current_disk_bytes)
                if disk_sha != delta.content_sha256:
                    return (
                        None,
                        delta,
                        f"inline_tamper_detected:working_md_sha256={disk_sha[:12]}!=ledger={delta.content_sha256[:12]}",
                    )

        try:
            node = parse_concept_markdown(
                concept_path,
                raw_md,
                canonical_domain=manifest.canonical_domain,
                delta_id=delta.delta_id,
                effective_from=delta.effective_from,
                epistemic_status=delta.epistemic_status,
            )
        except Exception as exc:
            return None, delta, f"snapshot_parse_failed:{exc}"

        norm_status = node.frontmatter.status.strip().lower()
        if norm_status == "deprecated":
            return None, delta, f"deprecated_concept:{node.frontmatter.superseded_by or ''}"
        if norm_status not in ACTIVE_CONCEPT_STATUSES:
            return None, delta, f"inactive_status:{node.frontmatter.status}"

        if node.frontmatter.stale_after:
            target_dt = parse_iso8601(tau)
            stale_dt = parse_iso8601(node.frontmatter.stale_after)
            if target_dt >= stale_dt:
                return (
                    None,
                    delta,
                    f"stale_after_expired:tau={tau}>=stale_after={node.frontmatter.stale_after}",
                )

        return node, delta, "verified"

    def verify_bundle(
        self,
        manifest: OkfDomainManifest,
        *,
        bundle_dir: Path | None = None,
        nodes_on_disk: dict[str, ConceptNode] | None = None,
    ) -> tuple[bool, list[str]]:
        """Verify complete hash chain, Ed25519 signatures, .okf/history/ snapshots, and working .md integrity."""
        errors: list[str] = []
        target_dir = bundle_dir or self.bundle_dir
        expected_prev = GENESIS_PREV_HASH
        latest_by_path: dict[str, TemporalDeltaRecord] = {}

        for idx, rec in enumerate(self.records):
            if rec.prev_delta_sha256 != expected_prev:
                errors.append(
                    f"Chain break at record {idx} ({rec.delta_id}): "
                    f"prev_delta_sha256={rec.prev_delta_sha256} != expected {expected_prev}"
                )
            ver = verify_delta_with_manifest(manifest, rec)
            if not ver.valid:
                errors.append(f"Record {rec.delta_id} failed crypto check: {ver.reason}")

            if rec.delta_type == DeltaType.UPSERT:
                snap_text, snap_reason = self.load_verified_snapshot_bytes(
                    rec.content_sha256, bundle_dir=target_dir
                )
                if snap_text is None:
                    errors.append(f"Record {rec.delta_id}: {snap_reason}")

            latest_by_path[rec.concept_path] = rec
            expected_prev = rec.delta_sha256

        # Verify every working concept file on disk matches its latest signed ledger entry
        if target_dir is not None and target_dir.exists():
            human_log = target_dir / HUMAN_LOG_REL_PATH
            if human_log.exists():
                log_raw = human_log.read_text(encoding="utf-8").replace("\r\n", "\n")
                if FRONTMATTER_RE.match(log_raw):
                    errors.append("Reserved file log.md must not contain YAML frontmatter (OKF v0.3)")

            checked_active_paths: set[str] = set()
            for md_path in sorted(target_dir.rglob("*.md")):
                rel_path = md_path.relative_to(target_dir)
                if any(part.startswith(".") for part in rel_path.parts):
                    continue
                if md_path.name in ("log.md", "index.md"):
                    continue
                rel = rel_path.as_posix()
                raw_bytes = md_path.read_bytes()
                raw_text = raw_bytes.decode("utf-8", errors="replace")
                latest = latest_by_path.get(rel)
                if latest is None:
                    # OKF v0.3: non-concept Markdown files (no frontmatter or no `type`) coexist safely
                    if is_concept_markdown(raw_text):
                        errors.append(f"Unregistered concept file on disk (missing ledger delta): {rel}")
                    continue
                if latest.delta_type == DeltaType.REVOKE:
                    continue
                checked_active_paths.add(rel)
                actual_sha = compute_markdown_bytes_sha256(raw_bytes)
                if actual_sha != latest.content_sha256:
                    errors.append(
                        f"Inline tamper detected on {rel}: disk SHA-256 {actual_sha} != "
                        f"signed ledger {latest.content_sha256} ({latest.delta_id})"
                    )

            # Fail-closed anti-stripping defense: every active governed concept must still exist and match hash
            for rel, latest in sorted(latest_by_path.items()):
                if latest.delta_type == DeltaType.REVOKE or latest.epistemic_status != EpistemicStatus.ASSERTED:
                    continue
                if rel in checked_active_paths:
                    continue
                disk_file = target_dir / rel
                if not disk_file.exists():
                    errors.append(f"Missing governed concept file on disk: {rel} ({latest.delta_id})")
                else:
                    actual_sha = compute_markdown_bytes_sha256(disk_file.read_bytes())
                    if actual_sha != latest.content_sha256:
                        errors.append(
                            f"Inline tamper detected on {rel}: disk SHA-256 {actual_sha} != "
                            f"signed ledger {latest.content_sha256} ({latest.delta_id})"
                        )
        elif nodes_on_disk is not None:
            for rel, node in sorted(nodes_on_disk.items()):
                latest = latest_by_path.get(rel)
                if latest is None:
                    errors.append(f"Unregistered concept node in memory: {rel}")
                    continue
                if latest.delta_type == DeltaType.REVOKE:
                    continue
                actual_sha = compute_node_digest(node)
                if actual_sha != latest.content_sha256:
                    errors.append(
                        f"Inline tamper detected on {rel}: node SHA-256 {actual_sha} != "
                        f"signed ledger {latest.content_sha256} ({latest.delta_id})"
                    )

        return (len(errors) == 0), errors
