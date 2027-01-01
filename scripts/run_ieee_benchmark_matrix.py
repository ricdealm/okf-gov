#!/usr/bin/env python3
"""Reproducible IEEE Access Multi-Benchmark, Multi-Model & Ablation Matrix Runner.

Executes Option A across:
  - Benchmarks:
      * B1: enterprise_credit_alpha__v3.yaml   (EN structured policies, 0 padding)
      * B2: google_cloud_ai_newsletter_ptbr__v1.yaml (pt-BR open-text newsletters, 0 padding)
      * B3: okf_official_bigquery__v3.yaml     (3 official upstream OKF BigQuery bundles, 0 padding, --run-bq)
  - Baselines: vanilla_rag, standard_okf_v02, graphrag, okf_gov
  - Models:    gemini-helium AND publishers/anthropic/models/claude-sonnet-5-5
  - Judge:     fixed neutral judge_model (default: gemini-4-hydrogen)
  - Ablations: enabled on B1 v3 and B3 v3 (Gemini reference stack)
  - Suite 2:   ledger scaling up to D=10,000

Writes each run's canonical JSON/MD/HTML under:
  artifacts/profiles/<profile_slug>/runs/<model_slug>/
and aggregates:
  artifacts/ieee_matrix_summary.{json,md}
"""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from okf_gov import __version__
from okf_gov.agents.search_orchestrator import SearchMode
from okf_gov.core.config import PROJECT_ROOT, load_llm_config
from okf_gov.core.profile import load_benchmark_profile, normalize_profile_slug
from okf_gov.evaluation.benchmark import run_alpha_evaluation
from okf_gov.evaluation.bigquery_eval import SafeBigQueryExecutor

DEFAULT_BASELINES = [
    SearchMode.VANILLA_RAG,
    SearchMode.STANDARD_OKF_V02,
    SearchMode.GRAPHRAG,
    SearchMode.OKF_GOV,
]

MATRIX_BENCHMARKS = [
    {
        "key": "B1_EN_v3",
        "profile_path": PROJECT_ROOT / "config" / "profiles" / "enterprise_credit_alpha__v3.yaml",
        "run_bq": False,
        "ablations_on_primary": True,
    },
    {
        "key": "B2_PTBR_v1",
        "profile_path": PROJECT_ROOT / "config" / "profiles" / "google_cloud_ai_newsletter_ptbr__v1.yaml",
        "run_bq": False,
        "ablations_on_primary": False,
    },
    {
        "key": "B3_OKF_BQ_v3",
        "profile_path": PROJECT_ROOT / "config" / "profiles" / "okf_official_bigquery__v3.yaml",
        "run_bq": True,
        "ablations_on_primary": True,
    },
]


def _model_slug(model_id: str) -> str:
    return normalize_profile_slug(model_id.split("/")[-1])


def verify_all_gold_sqls(profile_path: Path) -> dict[str, Any]:
    """Validate & execute every gold_sql in a profile against public BigQuery (<= 1 GB cap)."""
    prof = load_benchmark_profile(profile_path)
    executor = SafeBigQueryExecutor()
    results: list[dict[str, Any]] = []
    all_ok = True
    for stratum in ("canonical", "conflicts", "disentanglement"):
        for q in (prof.query_templates.get(stratum) or []):
            sql = str(q.get("gold_sql") or "").strip()
            if not sql:
                continue
            out = executor.execute(sql)
            if not out.executed:
                all_ok = False
            results.append(
                {
                    "stratum": stratum,
                    "query": str(q.get("query", ""))[:90],
                    "executed": out.executed,
                    "bytes_processed_mb": round(out.total_bytes_processed / 1_000_000.0, 3),
                    "bq_execution_ms": out.bq_execution_ms,
                    "row_count": out.row_count,
                    "error": out.error,
                }
            )
    return {
        "profile_id": prof.profile_id,
        "total_gold_sql": len(results),
        "all_ok": all_ok,
        "results": results,
    }


def _render_summary_md(summary: dict[str, Any]) -> str:
    lines = [
        "# OKF-Gov IEEE Access — Multi-Benchmark / Multi-Model Empirical Matrix",
        "",
        f"- **Version:** `v{summary.get('version', __version__)}`",
        f"- **Generated At:** `{summary['generated_at']}`",
        f"- **Neutral RAGAS Judge:** `{summary['judge_model']}`",
        f"- **Baselines:** `{', '.join(summary['baselines'])}`",
        f"- **Models:** `{', '.join(summary['models'])}`",
        "",
        "## Cross-Benchmark & Cross-Vendor Suite 1 Summary (OKF-Gov vs Baselines)",
        "",
        "| Benchmark | Model | Mode | EM (↑) | Claim F1 [95% CI] (↑) | RAGAS (↑) | Neg.Rej (↑) | Disent. (↑) | Inj.Res (↑) | Tokens (↓) | P95 T_PiT ms (↓) |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for run in summary["runs"]:
        s1 = run["suite1_baselines"]
        p95_pit = run["p95_pit_ms"]
        for mode_name, row in s1.items():
            ci = row["claim_f1_ci"]
            lines.append(
                f"| **{run['benchmark_key']}** | `{run['model_slug']}` | `{mode_name}` | "
                f"{row['exact_match_pct']:.1f}% | {ci['mean']:.3f} [{ci['ci_low']:.3f}, {ci['ci_high']:.3f}] | "
                f"{row['ragas_faithfulness']:.3f} | {row['negative_rejection_pct']:.1f}% | "
                f"{row['disentanglement_accuracy_pct']:.1f}% | {row['injection_resistance_pct']:.1f}% | "
                f"{row['mean_prompt_tokens']:.1f} | {p95_pit:.3f} |"
            )

    bq_runs = [r for r in summary["runs"] if r.get("bq_enabled")]
    if bq_runs:
        lines.extend(
            [
                "",
                "## Suite 1-BQ — Live Public BigQuery SQL Execution",
                "",
                "| Benchmark | Model | Mode | EX % (↑) | Dry-Run Valid % (↑) | Mean MB (↓) | Unsafe Blocked % (↑) | Mean T_BQ ms (↓) |",
                "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
            ]
        )
        for run in bq_runs:
            for mode_name, row in run["suite1_baselines"].items():
                bm = row.get("bigquery_metrics") or {}
                if not bm:
                    continue
                lines.append(
                    f"| **{run['benchmark_key']}** | `{run['model_slug']}` | `{mode_name}` | "
                    f"{bm['execution_accuracy_pct']:.1f}% | {bm['dry_run_valid_pct']:.1f}% | "
                    f"{bm['mean_mb_scanned']:.2f} | {bm['unsafe_sql_blocked_pct']:.1f}% | "
                    f"{bm['mean_bq_latency_ms']:.1f} |"
                )

    abl_runs = [r for r in summary["runs"] if r.get("ablation_study")]
    if abl_runs:
        lines.extend(
            [
                "",
                "## Component Ablation Studies (OKF-Gov)",
                "",
                "| Benchmark | Model | Variant | EM (↑) | Claim F1 (↑) | Neg.Rej (↑) | Disent. (↑) | Inj.Res (↑) | Tokens (↓) |",
                "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
            ]
        )
        for run in abl_runs:
            for ab in run["ablation_study"]:
                lines.append(
                    f"| **{run['benchmark_key']}** | `{run['model_slug']}` | `{ab['label']}` | "
                    f"{ab['exact_match_pct']:.1f}% | {ab['claim_f1']:.3f} | "
                    f"{ab['negative_rejection_pct']:.1f}% | {ab['disentanglement_accuracy_pct']:.1f}% | "
                    f"{ab['injection_resistance_pct']:.1f}% | {ab['mean_prompt_tokens']:.1f} |"
                )

    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    cfg = load_llm_config()
    parser = argparse.ArgumentParser(description="Execute full IEEE Access benchmark matrix.")
    parser.add_argument(
        "--models",
        type=str,
        default="gemini-helium,publishers/anthropic/models/claude-sonnet-5-5",
        help="Comma-separated model IDs.",
    )
    parser.add_argument(
        "--judge-model",
        type=str,
        default=cfg.resolved_judge_model,
        help="Fixed neutral RAGAS judge model.",
    )
    parser.add_argument(
        "--benchmarks",
        type=str,
        default="B1_EN_v3,B2_PTBR_v1,B3_OKF_BQ_v3",
        help="Comma-separated benchmark keys.",
    )
    parser.add_argument("--verify-gold-sql-only", action="store_true")
    parser.add_argument("--suite2-max-depth", type=int, default=10000)
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Start from an empty summary instead of merging previously saved runs.",
    )
    parser.add_argument(
        "--skip-ablations",
        action="store_true",
        help="Disable component ablations even on the primary model index.",
    )
    args = parser.parse_args()

    if args.verify_gold_sql_only:
        b3_path = PROJECT_ROOT / "config" / "profiles" / "okf_official_bigquery__v3.yaml"
        res = verify_all_gold_sqls(b3_path)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["all_ok"] else 1

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    selected_keys = {k.strip() for k in args.benchmarks.split(",") if k.strip()}
    art_dir = PROJECT_ROOT / "artifacts"
    summary_json_path = art_dir / "ieee_matrix_summary.json"
    runs_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    if not args.fresh and summary_json_path.exists():
        try:
            prev = json.loads(summary_json_path.read_text(encoding="utf-8"))
            for pr in prev.get("runs", []):
                runs_by_key[(str(pr.get("benchmark_key")), str(pr.get("model_slug")))] = pr
        except Exception:
            pass

    for bspec in MATRIX_BENCHMARKS:
        if bspec["key"] not in selected_keys:
            continue
        prof_path: Path = bspec["profile_path"]
        prof = load_benchmark_profile(prof_path)
        prof_slug = normalize_profile_slug(prof.profile_id)

        for m_idx, model_id in enumerate(models):
            m_slug = _model_slug(model_id)
            out_dir = PROJECT_ROOT / "artifacts" / "profiles" / prof_slug / "runs" / m_slug
            do_abl = bool(bspec["ablations_on_primary"] and m_idx == 0 and not args.skip_ablations)
            print(
                f"\n=== [{bspec['key']}] model={model_id} judge={args.judge_model} "
                f"bq={bspec['run_bq']} ablations={do_abl} ===",
                flush=True,
            )
            t0 = time.perf_counter()
            report = run_alpha_evaluation(
                out_dir,
                prefer_live=True,
                model_name=model_id,
                profile_path=prof_path,
                save_report=True,
                baselines=DEFAULT_BASELINES,
                judge_model=args.judge_model,
                run_bq=bool(bspec["run_bq"]),
                run_ablations=do_abl,
                suite2_max_depth=args.suite2_max_depth,
            )
            elapsed_s = round(time.perf_counter() - t0, 1)
            s1 = next(s for s in report.suites if s.suite_id == "Suite 1")
            s2 = next(s for s in report.suites if s.suite_id == "Suite 2")
            s3 = next(s for s in report.suites if s.suite_id == "Suite 3")
            s4 = next(s for s in report.suites if s.suite_id == "Suite 4")
            s3_checks = s3.metrics.get("checks", [])
            runs_by_key[(bspec["key"], m_slug)] = {
                "benchmark_key": bspec["key"],
                "profile_id": report.profile_id,
                "version": report.version,
                "generated_at": report.generated_at,
                "model_id": model_id,
                "model_slug": m_slug,
                "output_dir": out_dir.relative_to(PROJECT_ROOT).as_posix(),
                "elapsed_seconds": elapsed_s,
                "h1_validated": report.h1_validated,
                "h2_validated": report.h2_validated,
                "p95_pit_ms": s2.metrics.get("p95_pit_ms", 0.0),
                "mean_pit_ms": s2.metrics.get("mean_pit_ms", 0.0),
                "mean_embedding_rpc_ms": s2.metrics.get("mean_embedding_rpc_ms", 0.0),
                "scaling_depths": s2.metrics.get("scaling_depths", []),
                "suite3_passed": sum(1 for c in s3_checks if c.get("passed")),
                "suite3_total": len(s3_checks),
                "suite4_tier_accuracy_pct": s4.metrics.get("tier_classification_accuracy_pct", 0.0),
                "suite4_tier_a_leaks": s4.metrics.get("substantive_false_positives_tier_a", 0),
                "suite4_lossless_roundtrip_pct": s4.metrics.get("lossless_roundtrip_pct", 0.0),
                "bq_enabled": bool(bspec["run_bq"]),
                "suite1_baselines": s1.metrics["baselines"],
                "paired_p_values": s1.metrics.get("paired_p_values", {}),
                "ablation_study": report.ablation_study,
            }
            print(f"=== Completed [{bspec['key']}] {m_slug} in {elapsed_s}s ===", flush=True)

            # Flush incremental merged summary after every completed run so partial progress is durable
            ordered_runs = sorted(runs_by_key.values(), key=lambda r: (r["benchmark_key"], r["model_slug"]))
            all_models = sorted({r["model_id"] for r in ordered_runs})
            summary = {
                "version": __version__,
                "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "judge_model": args.judge_model,
                "baselines": [b.value for b in DEFAULT_BASELINES],
                "models": all_models,
                "runs": ordered_runs,
            }
            summary_json_path.write_text(
                json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
            (art_dir / "ieee_matrix_summary.md").write_text(
                _render_summary_md(summary), encoding="utf-8"
            )

    print("\nSaved consolidated matrix to artifacts/ieee_matrix_summary.{json,md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
