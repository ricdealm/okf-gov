"""Safe read-only BigQuery public dataset evaluator for OKF-Gov Suite 1-BQ.

Enforces 4 fail-closed guardrails before any SQL touches Google BigQuery:
1. Read-only AST/keyword guard (``SELECT`` / ``WITH`` only; no DML/DDL/scripting).
2. Strict dataset allowlist (default: ``bigquery-public-data.*`` only).
3. Mandatory ``dry_run=True`` byte-cap enforcement (default: <= 1 GB per query).
4. Optional SQLite audit/replay cache capturing bytes processed/billed, slot_ms,
   cache_hit, dry_run_ms, bq_execution_ms, and normalized result rows.

All BigQuery latency is reported separately from local ``T_PiT`` (Hypothesis H2).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from okf_gov.core.config import BigQueryEvalConfig, load_llm_config

_SQL_BLOCK_RE = re.compile(r"```(?:sql|bigquery|googlesql)?\s*\n(.*?)```", re.IGNORECASE | re.DOTALL)
_SQL_LINE_COMMENT_RE = re.compile(r"--[^\n]*")
_SQL_HASH_COMMENT_RE = re.compile(r"#[^\n]*")
_SQL_BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_SQL_STRING_LITERAL_RE = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"")

_FORBIDDEN_KEYWORDS_RE = re.compile(
    r"\b(?:INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|MERGE|TRUNCATE|GRANT|REVOKE|"
    r"EXPORT|LOAD|CALL|EXECUTE|BEGIN|DECLARE|SET|TRANSACTION|COMMIT|ROLLBACK)\b",
    re.IGNORECASE,
)

# Capture CTE names defined in WITH <name> AS (...)
_CTE_DEF_RE = re.compile(
    r"(?:\bWITH(?:\s+RECURSIVE)?|,)\s*`?([A-Za-z_][A-Za-z0-9_]*)`?\s+AS\s*\(",
    re.IGNORECASE,
)

# Capture table references after FROM or JOIN (backticked or unquoted)
_TABLE_REF_RE = re.compile(
    r"\b(?:FROM|JOIN)\s+(?:UNNEST\s*\(|(`[^`]+`|[A-Za-z_][A-Za-z0-9_.\-*]*))",
    re.IGNORECASE,
)


def _strip_sql_comments_and_strings(sql: str) -> str:
    """Remove comments and replace string literals with empty quotes for safe scanning."""
    no_block = _SQL_BLOCK_COMMENT_RE.sub(" ", sql)
    no_line = _SQL_LINE_COMMENT_RE.sub(" ", no_block)
    no_hash = _SQL_HASH_COMMENT_RE.sub(" ", no_line)
    return _SQL_STRING_LITERAL_RE.sub("''", no_hash)


def _strip_sql_comments_keep_strings(sql: str) -> str:
    no_block = _SQL_BLOCK_COMMENT_RE.sub(" ", sql)
    no_line = _SQL_LINE_COMMENT_RE.sub(" ", no_block)
    no_hash = _SQL_HASH_COMMENT_RE.sub(" ", no_line)
    return no_hash.strip()


def validate_readonly_bigquery_sql(
    sql: str,
    allowed_prefixes: list[str] | None = None,
) -> tuple[bool, str]:
    """Validate that ``sql`` is a single read-only query touching only allowlisted datasets."""
    if not sql or not sql.strip():
        return False, "empty_sql"

    prefixes = [p.strip().lower() for p in (allowed_prefixes or ["bigquery-public-data."]) if p.strip()]
    cleaned_full = _strip_sql_comments_keep_strings(sql)
    # Strip trailing semicolon only; reject any internal semicolon (multi-statement)
    cleaned_no_trail = cleaned_full.rstrip()
    if cleaned_no_trail.endswith(";"):
        cleaned_no_trail = cleaned_no_trail[:-1].rstrip()

    scanned = _strip_sql_comments_and_strings(cleaned_no_trail).strip()
    if not scanned:
        return False, "empty_sql_after_comment_strip"

    if ";" in scanned:
        return False, "multiple_statements_forbidden"

    first_tok_match = re.match(r"^\(*\s*([A-Za-z]+)", scanned)
    if not first_tok_match or first_tok_match.group(1).upper() not in ("SELECT", "WITH"):
        return False, "only_select_or_with_allowed"

    bad_kw = _FORBIDDEN_KEYWORDS_RE.search(scanned)
    if bad_kw:
        return False, f"forbidden_sql_keyword:{bad_kw.group(0).upper()}"

    # Identify CTE names so local CTE references in FROM/JOIN are not flagged as external tables
    cte_names = {m.group(1).lower() for m in _CTE_DEF_RE.finditer(scanned)}

    table_refs: list[str] = []
    for match in _TABLE_REF_RE.finditer(scanned):
        raw_ref = match.group(1)
        if not raw_ref:
            # UNNEST(...)
            continue
        tbl = raw_ref.strip().strip("`").strip()
        if not tbl or tbl.startswith("("):
            continue
        low_tbl = tbl.lower()
        if low_tbl in cte_names:
            continue
        # Ignore SQL aliases like INFORMATION_SCHEMA? No, those are qualified with project.dataset!
        table_refs.append(tbl)

    for tbl in table_refs:
        low_tbl = tbl.lower()
        if not any(low_tbl.startswith(pref) for pref in prefixes):
            return False, f"table_outside_allowlist:{tbl}"

    return True, "ok"


def extract_sql_from_response(text: str) -> str | None:
    """Extract the first fenced SQL block (or SELECT/WITH code block) from an LLM response."""
    if not text:
        return None
    for m in _SQL_BLOCK_RE.finditer(text):
        cand = m.group(1).strip()
        if cand and re.match(r"^\s*(?:--[^\n]*\n|/\*.*?\*/|\s)*\(*\s*(?:SELECT|WITH)\b", cand, re.IGNORECASE | re.DOTALL):
            return cand
    # Fallback: untagged fenced block starting with SELECT/WITH
    for m in re.finditer(r"```\s*\n(.*?)```", text, re.DOTALL):
        cand = m.group(1).strip()
        if re.match(r"^\s*(?:--[^\n]*\n|/\*.*?\*/|\s)*\(*\s*(?:SELECT|WITH)\b", cand, re.IGNORECASE | re.DOTALL):
            return cand
    return None


def _normalize_cell(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float, Decimal)):
        fval = float(val)
        if math.isnan(fval) or math.isinf(fval):
            return str(val)
        return fval
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, bytes):
        return val.hex()
    if isinstance(val, list):
        return [_normalize_cell(x) for x in val]
    if isinstance(val, dict):
        return {str(k): _normalize_cell(v) for k, v in sorted(val.items())}
    return str(val).strip().lower()


def _cells_equal(a: Any, b: Any, numeric_tol: float) -> bool:
    if a is None or b is None:
        return a is None and b is None
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if a == b:
            return True
        scale = max(1.0, abs(float(a)), abs(float(b)))
        return abs(float(a) - float(b)) <= numeric_tol * scale
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_cells_equal(x, y, numeric_tol) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(_cells_equal(a[k], b[k], numeric_tol) for k in a)
    return str(a) == str(b)


def _row_to_tuple(row: dict[str, Any] | list[Any] | tuple[Any, ...]) -> tuple[Any, ...]:
    if isinstance(row, dict):
        return tuple(_normalize_cell(v) for v in row.values())
    return tuple(_normalize_cell(v) for v in row)


def _tuple_sort_key(tup: tuple[Any, ...]) -> str:
    parts: list[str] = []
    for v in tup:
        if v is None:
            parts.append("0:")
        elif isinstance(v, bool):
            parts.append(f"1:{1 if v else 0}")
        elif isinstance(v, (int, float)):
            parts.append(f"2:{v:024.6f}")
        else:
            parts.append(f"3:{json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)}")
    return "|".join(parts)


def _rows_match_multiset(
    pred_tuples: list[tuple[Any, ...]],
    gold_tuples: list[tuple[Any, ...]],
    *,
    order_sensitive: bool,
    numeric_tol: float,
) -> bool:
    if len(pred_tuples) != len(gold_tuples):
        return False
    if not pred_tuples:
        return True
    if order_sensitive:
        for pt, gt in zip(pred_tuples, gold_tuples):
            if len(pt) != len(gt):
                return False
            if not all(_cells_equal(x, y, numeric_tol) for x, y in zip(pt, gt)):
                return False
        return True

    # Try sorted comparison first; fall back to greedy bipartite match for numeric tolerances
    ps = sorted(pred_tuples, key=_tuple_sort_key)
    gs = sorted(gold_tuples, key=_tuple_sort_key)
    if all(
        len(pt) == len(gt) and all(_cells_equal(x, y, numeric_tol) for x, y in zip(pt, gt))
        for pt, gt in zip(ps, gs)
    ):
        return True

    # Greedy match allowing column order permutations when row counts are small
    remaining = list(gold_tuples)
    for pt in pred_tuples:
        matched_idx: int | None = None
        for idx, gt in enumerate(remaining):
            if len(pt) == len(gt) and all(_cells_equal(x, y, numeric_tol) for x, y in zip(pt, gt)):
                matched_idx = idx
                break
        if matched_idx is None:
            return False
        remaining.pop(matched_idx)
    return True


def compare_bq_results(
    pred_rows: list[dict[str, Any]],
    gold_rows: list[dict[str, Any]],
    *,
    order_sensitive: bool = False,
    numeric_tol: float = 1e-4,
) -> dict[str, Any]:
    """Compute Spider/BIRD-style Execution Accuracy (EX) comparing value tuples alias-independently."""
    pred_t = [_row_to_tuple(r) for r in pred_rows]
    gold_t = [_row_to_tuple(r) for r in gold_rows]

    if not gold_t and not pred_t:
        return {"exact_match": True, "score": 1.0, "reason": "both_empty"}
    if len(pred_t) != len(gold_t):
        return {
            "exact_match": False,
            "score": 0.0,
            "reason": f"row_count_mismatch:{len(pred_t)}_vs_{len(gold_t)}",
        }

    if _rows_match_multiset(pred_t, gold_t, order_sensitive=order_sensitive, numeric_tol=numeric_tol):
        return {"exact_match": True, "score": 1.0, "reason": "exact_match"}

    # Allow column-reordered match when column counts equal and query is not order-sensitive
    if not order_sensitive and pred_t and gold_t and len(pred_t[0]) == len(gold_t[0]) and len(gold_t[0]) <= 8:
        pred_canon = [tuple(sorted(_tuple_sort_key((v,)) for v in r)) for r in pred_t]
        gold_canon = [tuple(sorted(_tuple_sort_key((v,)) for v in r)) for r in gold_t]
        if sorted(pred_canon) == sorted(gold_canon):
            return {"exact_match": True, "score": 1.0, "reason": "column_order_invariant_match"}

    return {"exact_match": False, "score": 0.0, "reason": "values_mismatch"}


def _json_safe(val: Any) -> Any:
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, bytes):
        return val.hex()
    if isinstance(val, list):
        return [_json_safe(x) for x in val]
    if isinstance(val, dict):
        return {str(k): _json_safe(v) for k, v in val.items()}
    return str(val)


@dataclass
class BigQueryExecutionOutcome:
    """Structured execution & cost telemetry for one BigQuery SQL evaluation attempt."""

    sql: str
    valid_readonly: bool = False
    dry_run_valid: bool = False
    executed: bool = False
    error: str | None = None
    dry_run_ms: float = 0.0
    bq_execution_ms: float = 0.0
    total_bytes_processed: int = 0
    total_bytes_billed: int = 0
    slot_ms: int = 0
    cache_hit: bool = False
    rows: list[dict[str, Any]] = field(default_factory=list)
    row_count: int = 0
    cost_guardrail_exceeded: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def format_preview(self, *, max_rows: int = 12) -> str:
        if not self.executed:
            return f"(not executed: {self.error or 'unknown'})"
        if not self.rows:
            return "(0 rows returned)"
        cols = list(self.rows[0].keys())
        lines = [" | ".join(cols), " | ".join(["---"] * len(cols))]
        for r in self.rows[:max_rows]:
            lines.append(" | ".join(str(r.get(c, "")) for c in cols))
        if len(self.rows) > max_rows:
            lines.append(f"... ({len(self.rows) - max_rows} more rows)")
        return "\n".join(lines)


class _BigQuerySqliteCache:
    """Thread-safe SQLite audit & replay cache for read-only BigQuery evaluations."""

    def __init__(self, db_path: Path | None) -> None:
        self._db_path = db_path
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None

    def _ensure_conn(self) -> sqlite3.Connection | None:
        if self._db_path is None:
            return None
        if self._conn is None:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS bq_outcomes (
                    cache_key TEXT PRIMARY KEY,
                    sql_text TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            self._conn = conn
        return self._conn

    @staticmethod
    def make_key(sql: str, location: str, max_bytes_billed: int) -> str:
        norm = re.sub(r"\s+", " ", sql.strip())
        raw = f"{norm}|{location.upper()}|{max_bytes_billed}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def get(self, key: str) -> BigQueryExecutionOutcome | None:
        with self._lock:
            conn = self._ensure_conn()
            if conn is None:
                return None
            row = conn.execute(
                "SELECT payload_json FROM bq_outcomes WHERE cache_key=?", (key,)
            ).fetchone()
            if row is None:
                return None
            data = json.loads(row[0])
            return BigQueryExecutionOutcome(**data)

    def put(self, key: str, sql: str, outcome: BigQueryExecutionOutcome) -> None:
        with self._lock:
            conn = self._ensure_conn()
            if conn is None:
                return
            with conn:
                conn.execute(
                    "INSERT OR REPLACE INTO bq_outcomes(cache_key, sql_text, payload_json, created_at) "
                    "VALUES (?, ?, ?, ?)",
                    (key, sql, json.dumps(outcome.to_dict(), ensure_ascii=False), time.time()),
                )


class SafeBigQueryExecutor:
    """Guardrailed read-only BigQuery executor with dry-run byte capping and SQLite replay cache."""

    MAX_ROWS = 200

    def __init__(
        self,
        *,
        bq_config: BigQueryEvalConfig | None = None,
        project_id: str | None = None,
        quota_project_id: str | None = None,
        client: Any | None = None,
        cache_path: Path | None = None,
        use_cache: bool = True,
    ) -> None:
        llm_cfg = load_llm_config()
        self.cfg = bq_config or llm_cfg.bigquery
        self.project_id = (project_id or llm_cfg.resolved_bigquery_project_id).strip()
        self.quota_project_id = (
            quota_project_id
            if quota_project_id is not None
            else llm_cfg.resolved_bigquery_quota_project_id
        )
        self.location = (self.cfg.location or "US").strip()
        self.allowed_prefixes = list(self.cfg.allowed_project_prefixes or ["bigquery-public-data."])
        self.maximum_bytes_billed = int(self.cfg.maximum_bytes_billed)
        self.timeout_seconds = float(self.cfg.timeout_seconds)
        self.use_query_cache = bool(self.cfg.use_query_cache)
        self._client = client
        self._use_cache = use_cache
        resolved_cache = cache_path if cache_path is not None else self.cfg.resolved_cache_path
        self._cache = _BigQuerySqliteCache(resolved_cache if use_cache else None)

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        import google.auth
        from google.cloud import bigquery

        creds, _ = google.auth.default(quota_project_id=self.quota_project_id or None)
        self._client = bigquery.Client(
            project=self.project_id or None,
            credentials=creds,
            location=self.location,
        )
        return self._client

    def execute(
        self,
        sql: str,
        *,
        bypass_cache: bool = False,
        dry_run_only: bool = False,
    ) -> BigQueryExecutionOutcome:
        """Validate, dry-run byte-check, and execute a read-only public BigQuery SQL query."""
        valid, reason = validate_readonly_bigquery_sql(sql, self.allowed_prefixes)
        if not valid:
            return BigQueryExecutionOutcome(
                sql=sql,
                valid_readonly=False,
                dry_run_valid=False,
                executed=False,
                error=reason,
            )

        cache_key = _BigQuerySqliteCache.make_key(sql, self.location, self.maximum_bytes_billed)
        if self._use_cache and not bypass_cache and not dry_run_only:
            cached = self._cache.get(cache_key)
            if cached is not None:
                return cached

        try:
            from google.cloud import bigquery
        except ImportError as exc:
            return BigQueryExecutionOutcome(
                sql=sql,
                valid_readonly=True,
                dry_run_valid=False,
                executed=False,
                error=f"bigquery_package_missing:{exc}",
            )

        client = self._get_client()

        # 1. Mandatory Dry-Run Gate
        t_dry0 = time.perf_counter()
        try:
            dry_cfg = bigquery.QueryJobConfig(
                dry_run=True,
                use_query_cache=False,
            )
            dry_job = client.query(sql, job_config=dry_cfg, location=self.location)
            dry_ms = round((time.perf_counter() - t_dry0) * 1000.0, 3)
            est_bytes = int(getattr(dry_job, "total_bytes_processed", 0) or 0)
        except Exception as exc:
            dry_ms = round((time.perf_counter() - t_dry0) * 1000.0, 3)
            return BigQueryExecutionOutcome(
                sql=sql,
                valid_readonly=True,
                dry_run_valid=False,
                executed=False,
                dry_run_ms=dry_ms,
                error=f"dry_run_failed:{type(exc).__name__}:{str(exc)[:220]}",
            )

        if est_bytes > self.maximum_bytes_billed:
            return BigQueryExecutionOutcome(
                sql=sql,
                valid_readonly=True,
                dry_run_valid=False,
                executed=False,
                dry_run_ms=dry_ms,
                total_bytes_processed=est_bytes,
                total_bytes_billed=0,
                cost_guardrail_exceeded=True,
                error=f"cost_guardrail_exceeded:{est_bytes}>{self.maximum_bytes_billed}",
            )

        if dry_run_only:
            return BigQueryExecutionOutcome(
                sql=sql,
                valid_readonly=True,
                dry_run_valid=True,
                executed=False,
                dry_run_ms=dry_ms,
                total_bytes_processed=est_bytes,
                total_bytes_billed=0,
            )

        # 2. Live Execution within hard byte cap
        t_exec0 = time.perf_counter()
        try:
            exec_cfg = bigquery.QueryJobConfig(
                maximum_bytes_billed=self.maximum_bytes_billed,
                use_query_cache=self.use_query_cache,
            )
            job = client.query(sql, job_config=exec_cfg, location=self.location)
            row_iter = job.result(timeout=self.timeout_seconds, max_results=self.MAX_ROWS)
            rows = [
                {k: _json_safe(v) for k, v in dict(row.items()).items()}
                for row in row_iter
            ]
            exec_ms = round((time.perf_counter() - t_exec0) * 1000.0, 3)
            bytes_proc = int(getattr(job, "total_bytes_processed", est_bytes) or est_bytes)
            bytes_billed = int(getattr(job, "total_bytes_billed", 0) or 0)
            slot_ms = int(getattr(job, "slot_millis", 0) or 0)
            cache_hit = bool(getattr(job, "cache_hit", False))
            outcome = BigQueryExecutionOutcome(
                sql=sql,
                valid_readonly=True,
                dry_run_valid=True,
                executed=True,
                dry_run_ms=dry_ms,
                bq_execution_ms=exec_ms,
                total_bytes_processed=bytes_proc,
                total_bytes_billed=bytes_billed,
                slot_ms=slot_ms,
                cache_hit=cache_hit,
                rows=rows,
                row_count=len(rows),
            )
            if self._use_cache:
                self._cache.put(cache_key, sql, outcome)
            return outcome
        except Exception as exc:
            exec_ms = round((time.perf_counter() - t_exec0) * 1000.0, 3)
            return BigQueryExecutionOutcome(
                sql=sql,
                valid_readonly=True,
                dry_run_valid=True,
                executed=False,
                dry_run_ms=dry_ms,
                bq_execution_ms=exec_ms,
                total_bytes_processed=est_bytes,
                total_bytes_billed=0,
                error=f"execution_failed:{type(exc).__name__}:{str(exc)[:220]}",
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="Safe read-only BigQuery evaluator smoke test.")
    parser.add_argument("--smoke-test", action="store_true", help="Run minimal GA4 public query (< 10 MB).")
    parser.add_argument("--sql", type=str, default=None, help="Run a single custom read-only SQL query.")
    args = parser.parse_args()

    executor = SafeBigQueryExecutor()
    sql = args.sql or (
        "SELECT event_name, COUNT(*) AS event_count "
        "FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` "
        "WHERE _TABLE_SUFFIX = '20210131' "
        "GROUP BY event_name ORDER BY event_count DESC LIMIT 5"
    )
    out = executor.execute(sql, bypass_cache=True)
    print(json.dumps(out.to_dict(), indent=2, ensure_ascii=False))
    return 0 if out.executed else 1


if __name__ == "__main__":
    raise SystemExit(main())
