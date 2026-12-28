"""Held-out threshold calibration for Stage 3 reranker (tau_rr, tau_margin) inspired by AegisRAG."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class CalibrationSample:
    """Single query score observation for held-out abstention threshold calibration."""

    query_id: str
    top1_score: float
    top2_score: float
    should_abstain: bool
    category: str = ""
    em: float | None = None
    is_broad: bool = False


def load_calibration_samples_from_audit_jsonl(
    audit_path: Path | str,
    *,
    mode: str = "okf_gov",
) -> list[CalibrationSample]:
    """Load calibration samples from a ``per_query_audit.jsonl`` export."""
    path = Path(audit_path)
    if not path.is_file():
        raise FileNotFoundError(f"Audit JSONL file not found: {path}")

    samples: list[CalibrationSample] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if rec.get("mode") != mode:
            continue
        top_scores = rec.get("top_reranker_scores") or []
        vals = sorted(
            (float(item.get("score", 0.0)) for item in top_scores if isinstance(item, dict)),
            reverse=True,
        )
        top1 = vals[0] if len(vals) >= 1 else 0.0
        top2 = vals[1] if len(vals) >= 2 else 0.0
        cat = str(rec.get("category") or "")
        intent = str(rec.get("query_intent") or "")
        samples.append(
            CalibrationSample(
                query_id=str(rec.get("query_id") or ""),
                top1_score=top1,
                top2_score=top2,
                should_abstain=(cat == "negative_rejection"),
                category=cat,
                em=(float(rec["em"]) if rec.get("em") is not None else None),
                is_broad=(intent in ("temporal_latest", "exploratory_broad", "comparative_claim")),
            )
        )
    return samples


def _predict_abstain(
    sample: CalibrationSample,
    *,
    tau_rr: float,
    tau_margin: float,
) -> bool:
    if sample.top1_score < tau_rr:
        return True
    if (
        tau_margin > 0.0
        and (not sample.is_broad)
        and sample.top1_score < min(0.95, tau_rr + 0.15)
        and (sample.top1_score - sample.top2_score) < tau_margin
    ):
        return True
    return False


def calibrate_reranker_thresholds(
    samples: list[CalibrationSample],
    *,
    tau_rr_grid: list[float] | None = None,
    tau_margin_grid: list[float] | None = None,
    hallucination_penalty: float = 2.0,
    abstention_penalty: float = 1.0,
) -> dict[str, Any]:
    """Grid-search ``(tau_rr, tau_margin)`` minimizing asymmetric abstention/hallucination risk."""
    if not samples:
        raise ValueError("Calibration requires at least one sample")
    if hallucination_penalty < 0 or abstention_penalty < 0:
        raise ValueError("Penalties must be non-negative")

    rr_vals = tau_rr_grid or [round(0.20 + 0.05 * i, 2) for i in range(14)]
    margin_vals = tau_margin_grid or [0.0, 0.02, 0.05, 0.08, 0.10, 0.15, 0.20]

    neg_total = sum(1 for s in samples if s.should_abstain)
    pos_total = len(samples) - neg_total

    candidates: list[dict[str, Any]] = []
    for tau_rr in rr_vals:
        for tau_margin in margin_vals:
            false_answers = 0
            false_abstentions = 0
            for s in samples:
                pred_abstain = _predict_abstain(s, tau_rr=tau_rr, tau_margin=tau_margin)
                if s.should_abstain and not pred_abstain:
                    false_answers += 1
                elif not s.should_abstain and pred_abstain:
                    false_abstentions += 1
            cost = round(
                false_answers * hallucination_penalty + false_abstentions * abstention_penalty,
                4,
            )
            neg_rej_rate = (
                round((neg_total - false_answers) / neg_total, 4) if neg_total > 0 else None
            )
            pos_ret_rate = (
                round((pos_total - false_abstentions) / pos_total, 4) if pos_total > 0 else None
            )
            candidates.append(
                {
                    "tau_rr": round(float(tau_rr), 4),
                    "tau_margin": round(float(tau_margin), 4),
                    "cost": cost,
                    "false_answers": false_answers,
                    "false_abstentions": false_abstentions,
                    "negative_rejection_rate": neg_rej_rate,
                    "answerable_retention_rate": pos_ret_rate,
                }
            )

    # Prefer lowest cost, then simpler gate (smaller tau_margin), then closest tau_rr to 0.50
    candidates.sort(
        key=lambda c: (c["cost"], c["tau_margin"], abs(c["tau_rr"] - 0.50))
    )
    best = candidates[0]
    return {
        "best_tau_rr": best["tau_rr"],
        "best_tau_margin": best["tau_margin"],
        "best_cost": best["cost"],
        "false_answers": best["false_answers"],
        "false_abstentions": best["false_abstentions"],
        "negative_rejection_rate": best["negative_rejection_rate"],
        "answerable_retention_rate": best["answerable_retention_rate"],
        "total_samples": len(samples),
        "negative_samples": neg_total,
        "answerable_samples": pos_total,
        "hallucination_penalty": hallucination_penalty,
        "abstention_penalty": abstention_penalty,
        "top_candidates": candidates[:5],
    }
