"""Offline unit tests for SafeBigQueryExecutor, SQL read-only guard, and EX comparison."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from okf_gov.evaluation.bigquery_eval import (
    SafeBigQueryExecutor,
    compare_bq_results,
    extract_sql_from_response,
    validate_readonly_bigquery_sql,
)


def test_validate_readonly_sql_allows_valid_public_queries_and_ctes() -> None:
    sql = """
    WITH daily_users AS (
      SELECT user_pseudo_id
      FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
      WHERE _TABLE_SUFFIX = '20210131'
    )
    SELECT COUNT(DISTINCT user_pseudo_id) AS cnt FROM daily_users;
    """
    ok, reason = validate_readonly_bigquery_sql(sql)
    assert ok is True
    assert reason == "ok"


def test_validate_readonly_sql_blocks_dml_ddl_multi_stmt_and_external_tables() -> None:
    bad_cases = [
        ("DROP TABLE `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_20210131`", "only_select_or_with_allowed"),
        ("SELECT 1; SELECT 2", "multiple_statements_forbidden"),
        ("SELECT * FROM `private-corp.secrets.keys`", "table_outside_allowlist"),
        ("SELECT * FROM `bigquery-public-data.stackoverflow.users` WHERE id IN (DELETE FROM x)", "forbidden_sql_keyword"),
        ("EXPORT DATA OPTIONS(uri='gs://b/*') AS SELECT 1", "only_select_or_with_allowed"),
    ]
    for sql, expected_substr in bad_cases:
        ok, reason = validate_readonly_bigquery_sql(sql)
        assert ok is False, f"Expected failure for: {sql}"
        assert expected_substr in reason, f"Got {reason!r} for {sql!r}"


def test_extract_sql_and_compare_bq_results() -> None:
    resp = (
        "Here is the grounded query:\n"
        "```sql\n"
        "SELECT event_name, COUNT(*) AS c FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` "
        "WHERE _TABLE_SUFFIX = '20210131' GROUP BY 1;\n"
        "```\nDone."
    )
    extracted = extract_sql_from_response(resp)
    assert extracted is not None and extracted.startswith("SELECT event_name")

    # Alias-independent & numeric-tolerance EX comparison
    pred = [{"ev": "page_view", "cnt": 100.00001}, {"ev": "scroll", "cnt": 50}]
    gold = [{"event_name": "scroll", "n": 50.0}, {"event_name": "page_view", "n": 100}]
    assert compare_bq_results(pred, gold, order_sensitive=False)["exact_match"] is True
    assert compare_bq_results(pred, gold, order_sensitive=True)["exact_match"] is False


class _FakeBqRow(dict):
    pass


class _FakeBqJob:
    def __init__(self, *, est_bytes: int, rows: list[dict], billed: int = 0) -> None:
        self.total_bytes_processed = est_bytes
        self.total_bytes_billed = billed
        self.slot_millis = 123
        self.cache_hit = False
        self._rows = rows

    def result(self, timeout=None, max_results=None):
        return [_FakeBqRow(r) for r in self._rows[:max_results]]


class _FakeBqClient:
    def __init__(self, est_bytes: int, rows: list[dict]) -> None:
        self.est_bytes = est_bytes
        self.rows = rows
        self.calls: list[bool] = []

    def query(self, sql, job_config=None, location=None):
        is_dry = bool(getattr(job_config, "dry_run", False))
        self.calls.append(is_dry)
        return _FakeBqJob(
            est_bytes=self.est_bytes,
            rows=self.rows,
            billed=(0 if is_dry else self.est_bytes),
        )


def test_safe_bq_executor_enforces_byte_cap_and_caches(tmp_path: Path) -> None:
    sql = "SELECT COUNT(*) AS n FROM `bigquery-public-data.stackoverflow.tags`"
    # Over cap -> aborted at dry_run with 0 billed bytes
    over_client = _FakeBqClient(est_bytes=2_000_000_000, rows=[{"n": 1}])
    ex_over = SafeBigQueryExecutor(
        project_id="demo-proj",
        client=over_client,
        cache_path=tmp_path / "bq1.sqlite",
    )
    out_over = ex_over.execute(sql)
    assert out_over.cost_guardrail_exceeded is True
    assert out_over.executed is False
    assert out_over.total_bytes_billed == 0
    assert over_client.calls == [True]  # Never ran real query!

    # Under cap -> runs dry_run + query once, then hits SQLite cache
    ok_client = _FakeBqClient(est_bytes=12_345, rows=[{"n": 42}])
    ex_ok = SafeBigQueryExecutor(
        project_id="demo-proj",
        client=ok_client,
        cache_path=tmp_path / "bq2.sqlite",
    )
    out1 = ex_ok.execute(sql)
    out2 = ex_ok.execute(sql)
    assert out1.executed is True and out1.rows == [{"n": 42}]
    assert out2.executed is True and out2.rows == [{"n": 42}]
    assert ok_client.calls == [True, False]  # Cached on second call
