"""OKF-Gov Alpha Four-Suite Empirical Evaluation Protocol (Table 3 & Section 5)."""

from okf_gov.evaluation.benchmark import (
    AlphaBenchmarkReport,
    BenchmarkReport,
    SuiteResult,
    run_alpha_evaluation,
    run_full_benchmark,
)
from okf_gov.evaluation.html_report import (
    render_evaluation_html,
    write_evaluation_html_report,
)
from okf_gov.evaluation.metric_semantics import (
    METRIC_SPECS,
    DeltaVerdict,
    MetricDelta,
    MetricDirection,
    MetricSpec,
    build_suite1_impact_summary,
    evaluate_metric_delta,
    find_best_baselines,
)

__all__ = [
    "AlphaBenchmarkReport",
    "BenchmarkReport",
    "DeltaVerdict",
    "METRIC_SPECS",
    "MetricDelta",
    "MetricDirection",
    "MetricSpec",
    "SuiteResult",
    "build_suite1_impact_summary",
    "evaluate_metric_delta",
    "find_best_baselines",
    "render_evaluation_html",
    "run_alpha_evaluation",
    "run_full_benchmark",
    "write_evaluation_html_report",
]
