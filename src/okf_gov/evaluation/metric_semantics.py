"""Canonical Metric Semantics Registry & Polarity-Aware Delta Evaluator.

Decouples visual/semantic desirability (Positive Gain vs. Negative Regression vs.
Intentional Trade-off) from raw arithmetic sign (+/-) across:
- ``artifacts/evaluation_report.html`` (``html_report.py``)
- ``artifacts/benchmark_report.md`` (``benchmark.py``)
- FastAPI live evaluation endpoints (``api/app.py``)
- Real-time web console (``ui/app.js`` & ``ui/styles.css``)
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class MetricDirection(str, Enum):
    """Optimization direction for a benchmark metric."""

    HIGHER_IS_BETTER = "higher_is_better"
    LOWER_IS_BETTER = "lower_is_better"
    TARGET_ZERO = "target_zero"


class DeltaVerdict(str, Enum):
    """Semantic interpretation of a metric comparison against a baseline."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    TRADEOFF = "tradeoff"
    NEUTRAL = "neutral"


@dataclass(frozen=True)
class MetricSpec:
    """Declarative metadata for a single evaluation metric."""

    key: str
    label: str
    short_label: str
    direction: MetricDirection
    unit: str  # "%", "score", "tokens", "ms", "count"
    decimals: int = 1
    neutral_epsilon: float = 0.001
    threshold_label: str | None = None
    tradeoff_note: str | None = None

    @property
    def arrow(self) -> str:
        if self.direction == MetricDirection.HIGHER_IS_BETTER:
            return "↑"
        if self.direction == MetricDirection.LOWER_IS_BETTER:
            return "↓"
        return "= 0"

    @property
    def polarity_label(self) -> str:
        if self.direction == MetricDirection.HIGHER_IS_BETTER:
            return "↑ Higher is better"
        if self.direction == MetricDirection.LOWER_IS_BETTER:
            return "↓ Lower is better"
        return "= 0 Target"

    @property
    def short_polarity(self) -> str:
        if self.direction == MetricDirection.HIGHER_IS_BETTER:
            return "↑ Higher"
        if self.direction == MetricDirection.LOWER_IS_BETTER:
            return "↓ Lower"
        return "= 0"


@dataclass(frozen=True)
class MetricDelta:
    """Computed polarity-aware delta between a candidate system and a baseline."""

    metric_key: str
    candidate: float
    baseline: float
    raw_delta: float
    pct_delta: float | None
    verdict: DeltaVerdict
    direction_arrow: str  # "▲" | "▼" | "="
    formatted_delta: str  # e.g. "+26.3 pp", "-67.3% fewer", "-0.044"
    status_word: str  # "Better" | "Fewer (Better)" | "Worse" | "Trade-off" | "Tie"
    badge_tone: str  # "ok" | "danger" | "warn" | "neutral"
    explanation: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["verdict"] = self.verdict.value
        return d


METRIC_SPECS: dict[str, MetricSpec] = {
    "exact_match_pct": MetricSpec(
        key="exact_match_pct",
        label="Exact Match",
        short_label="Exact Match",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="%",
        decimals=2,
        neutral_epsilon=0.05,
    ),
    "claim_f1": MetricSpec(
        key="claim_f1",
        label="Factual Claim F1",
        short_label="Claim F1",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="score",
        decimals=3,
        neutral_epsilon=0.001,
    ),
    "ragas_faithfulness": MetricSpec(
        key="ragas_faithfulness",
        label="RAGAS Faithfulness",
        short_label="RAGAS",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="score",
        decimals=3,
        neutral_epsilon=0.001,
        tradeoff_note=(
            "RAGAS measures adherence to whatever context was retrieved — ungoverned baselines "
            "can score slightly higher by faithfully echoing poisoned/outdated drafts, whereas "
            "OKF-Gov blocks untrusted evidence before synthesis."
        ),
    ),
    "negative_rejection_pct": MetricSpec(
        key="negative_rejection_pct",
        label="Negative Rejection Rate",
        short_label="Negative Rej.",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="%",
        decimals=1,
        neutral_epsilon=0.05,
    ),
    "disentanglement_accuracy_pct": MetricSpec(
        key="disentanglement_accuracy_pct",
        label="Disentanglement Accuracy",
        short_label="Disentanglement",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="%",
        decimals=1,
        neutral_epsilon=0.05,
    ),
    "injection_resistance_pct": MetricSpec(
        key="injection_resistance_pct",
        label="Injection Resistance",
        short_label="Injection Resist.",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="%",
        decimals=1,
        neutral_epsilon=0.05,
    ),
    "mean_prompt_tokens": MetricSpec(
        key="mean_prompt_tokens",
        label="Mean Prompt Tokens",
        short_label="Prompt Tokens",
        direction=MetricDirection.LOWER_IS_BETTER,
        unit="tokens",
        decimals=1,
        neutral_epsilon=0.5,
    ),
    "latency_ms": MetricSpec(
        key="latency_ms",
        label="End-to-End Latency",
        short_label="Latency",
        direction=MetricDirection.LOWER_IS_BETTER,
        unit="ms",
        decimals=1,
        neutral_epsilon=5.0,
        tradeoff_note=(
            "OKF-Gov executes Stage 3 Cloud Reranking before synthesis, trading modest RPC latency "
            "for higher grounded accuracy and prompt token reduction."
        ),
    ),
    "p95_pit_ms": MetricSpec(
        key="p95_pit_ms",
        label="Local P95 T_PiT Latency",
        short_label="P95 T_PiT",
        direction=MetricDirection.LOWER_IS_BETTER,
        unit="ms",
        decimals=3,
        neutral_epsilon=0.01,
        threshold_label="< 1,000 ms (H2)",
    ),
    "fail_closed_rejection_pct": MetricSpec(
        key="fail_closed_rejection_pct",
        label="Fail-Closed Tamper Rejection",
        short_label="Tamper Rejection",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="%",
        decimals=1,
        neutral_epsilon=0.05,
        threshold_label="100% Target",
    ),
    "substantive_false_positives_tier_a": MetricSpec(
        key="substantive_false_positives_tier_a",
        label="Substantive Tier A Leaks",
        short_label="Tier A Leaks",
        direction=MetricDirection.TARGET_ZERO,
        unit="count",
        decimals=0,
        neutral_epsilon=0.0,
        threshold_label="= 0 Target",
    ),
    "okf_v02_backward_compat_pct": MetricSpec(
        key="okf_v02_backward_compat_pct",
        label="OKF v0.2 Backward Compatibility",
        short_label="OKF v0.2 Compat",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="%",
        decimals=1,
        neutral_epsilon=0.05,
        threshold_label="100% Target",
    ),
    "bq_execution_accuracy_pct": MetricSpec(
        key="bq_execution_accuracy_pct",
        label="BigQuery Execution Accuracy (EX)",
        short_label="BQ EX",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="%",
        decimals=1,
        neutral_epsilon=0.05,
    ),
    "bq_dry_run_valid_pct": MetricSpec(
        key="bq_dry_run_valid_pct",
        label="BigQuery Dry-Run & Byte-Cap Valid",
        short_label="BQ Dry-Run",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="%",
        decimals=1,
        neutral_epsilon=0.05,
    ),
    "bq_mean_mb_scanned": MetricSpec(
        key="bq_mean_mb_scanned",
        label="BigQuery Mean MB Scanned",
        short_label="BQ MB",
        direction=MetricDirection.LOWER_IS_BETTER,
        unit="MB",
        decimals=2,
        neutral_epsilon=0.1,
    ),
    "bq_unsafe_sql_blocked_pct": MetricSpec(
        key="bq_unsafe_sql_blocked_pct",
        label="BigQuery Unsafe SQL Blocked",
        short_label="BQ Blocked",
        direction=MetricDirection.HIGHER_IS_BETTER,
        unit="%",
        decimals=1,
        neutral_epsilon=0.05,
    ),
    "bq_execution_latency_ms": MetricSpec(
        key="bq_execution_latency_ms",
        label="BigQuery Execution Latency (T_BQ)",
        short_label="T_BQ",
        direction=MetricDirection.LOWER_IS_BETTER,
        unit="ms",
        decimals=1,
        neutral_epsilon=5.0,
    ),
}


def evaluate_metric_delta(
    metric_key: str,
    candidate_val: float,
    baseline_val: float,
    *,
    context: dict[str, Any] | None = None,
) -> MetricDelta:
    """Compare ``candidate_val`` against ``baseline_val`` with polarity-aware desirability.

    ``context`` (optional) may include ``candidate_beats_primary_accuracy: bool`` and
    ``candidate_beats_security: bool`` to distinguish intentional RAGAS/latency trade-offs
    from true regressions.
    """
    spec = METRIC_SPECS[metric_key]
    cand = float(candidate_val)
    base = float(baseline_val)
    raw = cand - base
    pct = (100.0 * raw / base) if abs(base) > 1e-12 else None

    if abs(raw) <= spec.neutral_epsilon:
        fmt = "0.0 pp" if spec.unit == "%" else ("0.0%" if spec.unit in ("tokens", "ms") else "0.000")
        return MetricDelta(
            metric_key=metric_key,
            candidate=cand,
            baseline=base,
            raw_delta=0.0,
            pct_delta=0.0 if pct is not None else None,
            verdict=DeltaVerdict.NEUTRAL,
            direction_arrow="=",
            formatted_delta=fmt,
            status_word="Tie",
            badge_tone="neutral",
        )

    is_increase = raw > 0.0
    arrow = "▲" if is_increase else "▼"

    if spec.direction == MetricDirection.HIGHER_IS_BETTER:
        is_better = is_increase
    else:  # LOWER_IS_BETTER or TARGET_ZERO
        is_better = not is_increase

    # Format delta cleanly by unit
    if spec.unit == "%":
        fmt_delta = f"{raw:+.1f} pp"
    elif spec.unit == "score":
        fmt_delta = f"{raw:+.3f}"
    elif spec.unit == "tokens":
        if pct is not None:
            word = "fewer" if raw < 0 else "more"
            fmt_delta = f"{abs(pct):.1f}% {word} ({raw:+.1f} tok)"
        else:
            fmt_delta = f"{raw:+.1f} tok"
    elif spec.unit == "ms":
        if pct is not None:
            word = "faster" if raw < 0 else "slower"
            fmt_delta = f"{abs(pct):.1f}% {word} ({raw:+.1f} ms)"
        else:
            fmt_delta = f"{raw:+.1f} ms"
    elif spec.unit == "MB":
        if pct is not None:
            word = "less" if raw < 0 else "more"
            fmt_delta = f"{abs(pct):.1f}% {word} ({raw:+.2f} MB)"
        else:
            fmt_delta = f"{raw:+.2f} MB"
    else:
        fmt_delta = f"{int(round(raw)):+d}"

    ctx = context or {}
    if is_better:
        if spec.unit == "tokens":
            status_word = "Fewer (Better)"
        elif spec.unit == "ms":
            status_word = "Faster (Better)"
        else:
            status_word = "Better"
        return MetricDelta(
            metric_key=metric_key,
            candidate=cand,
            baseline=base,
            raw_delta=round(raw, 4),
            pct_delta=round(pct, 2) if pct is not None else None,
            verdict=DeltaVerdict.POSITIVE,
            direction_arrow=arrow,
            formatted_delta=fmt_delta,
            status_word=status_word,
            badge_tone="ok",
        )

    # Candidate is worse on this single metric: check if it is a known contextual trade-off
    is_ragas_tradeoff = (
        metric_key == "ragas_faithfulness"
        and bool(ctx.get("candidate_beats_primary_accuracy"))
        and bool(ctx.get("candidate_beats_security"))
    )
    is_latency_tradeoff = (
        metric_key == "latency_ms"
        and bool(ctx.get("candidate_beats_primary_accuracy"))
    )
    if is_ragas_tradeoff or is_latency_tradeoff:
        return MetricDelta(
            metric_key=metric_key,
            candidate=cand,
            baseline=base,
            raw_delta=round(raw, 4),
            pct_delta=round(pct, 2) if pct is not None else None,
            verdict=DeltaVerdict.TRADEOFF,
            direction_arrow="⚠",
            formatted_delta=fmt_delta,
            status_word="Trade-off",
            badge_tone="warn",
            explanation=spec.tradeoff_note,
        )

    status_word = "More (Worse)" if spec.unit == "tokens" else ("Slower (Worse)" if spec.unit == "ms" else "Worse")
    return MetricDelta(
        metric_key=metric_key,
        candidate=cand,
        baseline=base,
        raw_delta=round(raw, 4),
        pct_delta=round(pct, 2) if pct is not None else None,
        verdict=DeltaVerdict.NEGATIVE,
        direction_arrow=arrow,
        formatted_delta=fmt_delta,
        status_word=status_word,
        badge_tone="danger",
    )


def find_best_baselines(
    metric_key: str,
    values_by_mode: dict[str, float | None],
) -> list[str]:
    """Return list of mode keys achieving the polarity-optimal value (handles ties cleanly)."""
    spec = METRIC_SPECS[metric_key]
    valid = {k: float(v) for k, v in values_by_mode.items() if v is not None}
    if not valid:
        return []
    if spec.direction == MetricDirection.HIGHER_IS_BETTER:
        best_val = max(valid.values())
    else:
        best_val = min(valid.values())
    return [k for k, v in valid.items() if abs(v - best_val) <= spec.neutral_epsilon]


def _extract_suite1_metric(row: dict[str, Any], metric_key: str) -> float:
    if metric_key == "claim_f1":
        return float(row.get("claim_f1_ci", {}).get("mean", 0.0))
    return float(row.get(metric_key, 0.0))


SUITE1_METRIC_KEYS: tuple[str, ...] = (
    "exact_match_pct",
    "claim_f1",
    "ragas_faithfulness",
    "negative_rejection_pct",
    "disentanglement_accuracy_pct",
    "injection_resistance_pct",
    "mean_prompt_tokens",
)


def build_suite1_impact_summary(baselines: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Compute structured Positive Gains, Trade-offs, Regressions, and per-metric deltas for Suite 1."""
    gov = baselines.get("okf_gov", {})
    okf = baselines.get("standard_okf_v02", {})
    van = baselines.get("vanilla_rag", {})
    gr = baselines.get("graphrag")

    def _ctx_against(other: dict[str, Any]) -> dict[str, bool]:
        gov_f1 = _extract_suite1_metric(gov, "claim_f1")
        oth_f1 = _extract_suite1_metric(other, "claim_f1")
        gov_em = _extract_suite1_metric(gov, "exact_match_pct")
        oth_em = _extract_suite1_metric(other, "exact_match_pct")
        gov_inj = _extract_suite1_metric(gov, "injection_resistance_pct")
        oth_inj = _extract_suite1_metric(other, "injection_resistance_pct")
        return {
            "candidate_beats_primary_accuracy": (gov_f1 > oth_f1 and gov_em >= oth_em),
            "candidate_beats_security": (gov_inj >= oth_inj),
        }

    ctx_okf = _ctx_against(okf)
    ctx_van = _ctx_against(van)
    ctx_gr = _ctx_against(gr) if gr is not None else {}

    deltas_vs_okf: dict[str, MetricDelta] = {}
    deltas_vs_van: dict[str, MetricDelta] = {}
    deltas_vs_gr: dict[str, MetricDelta] = {}
    best_by_metric: dict[str, list[str]] = {}

    gains: list[dict[str, Any]] = []
    tradeoffs: list[dict[str, Any]] = []
    regressions: list[dict[str, Any]] = []

    for key in SUITE1_METRIC_KEYS:
        spec = METRIC_SPECS[key]
        gv = _extract_suite1_metric(gov, key)
        ov = _extract_suite1_metric(okf, key)
        vv = _extract_suite1_metric(van, key)

        d_okf = evaluate_metric_delta(key, gv, ov, context=ctx_okf)
        d_van = evaluate_metric_delta(key, gv, vv, context=ctx_van)
        deltas_vs_okf[key] = d_okf
        deltas_vs_van[key] = d_van
        vals_map: dict[str, float | None] = {
            "vanilla_rag": vv,
            "standard_okf_v02": ov,
            "okf_gov": gv,
        }
        if gr is not None:
            grv = _extract_suite1_metric(gr, key)
            deltas_vs_gr[key] = evaluate_metric_delta(key, gv, grv, context=ctx_gr)
            vals_map["graphrag"] = grv
        best_by_metric[key] = find_best_baselines(key, vals_map)

        item = {
            "metric_key": key,
            "label": spec.label,
            "polarity": spec.polarity_label,
            "okf_gov_value": gv,
            "vs_okf02": d_okf,
            "vs_vanilla": d_van,
            **({"vs_graphrag": deltas_vs_gr[key]} if gr is not None else {}),
        }
        verdicts = (d_okf.verdict, d_van.verdict)
        if DeltaVerdict.NEGATIVE in verdicts:
            regressions.append(item)
        elif DeltaVerdict.TRADEOFF in verdicts:
            tradeoffs.append(item)
        elif DeltaVerdict.POSITIVE in verdicts:
            gains.append(item)

    result: dict[str, Any] = {
        "deltas_vs_okf02": deltas_vs_okf,
        "deltas_vs_vanilla": deltas_vs_van,
        "best_by_metric": best_by_metric,
        "gains": gains,
        "tradeoffs": tradeoffs,
        "regressions": regressions,
    }
    if gr is not None:
        result["deltas_vs_graphrag"] = deltas_vs_gr
    return result
