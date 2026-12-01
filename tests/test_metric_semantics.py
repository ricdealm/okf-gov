"""Unit tests verifying polarity-aware metric semantics and positive/negative/trade-off deltas."""

from __future__ import annotations

from okf_gov.evaluation.metric_semantics import (
    DeltaVerdict,
    build_suite1_impact_summary,
    evaluate_metric_delta,
    find_best_baselines,
)


def test_higher_is_better_and_lower_is_better_decouple_sign_from_desirability() -> None:
    # Higher is better: +26.25 pp Exact Match -> POSITIVE
    em_gain = evaluate_metric_delta("exact_match_pct", 95.0, 68.75)
    assert em_gain.verdict == DeltaVerdict.POSITIVE
    assert em_gain.badge_tone == "ok"
    assert em_gain.direction_arrow == "▲"
    assert "+26.2 pp" in em_gain.formatted_delta or "+26.3 pp" in em_gain.formatted_delta

    # Higher is better: -10 pp Exact Match -> NEGATIVE
    em_loss = evaluate_metric_delta("exact_match_pct", 58.75, 68.75)
    assert em_loss.verdict == DeltaVerdict.NEGATIVE
    assert em_loss.badge_tone == "danger"
    assert em_loss.direction_arrow == "▼"

    # Lower is better: fewer tokens (-67.3%) -> POSITIVE (NOT negative!)
    tok_gain = evaluate_metric_delta("mean_prompt_tokens", 267.6, 818.1)
    assert tok_gain.verdict == DeltaVerdict.POSITIVE
    assert tok_gain.badge_tone == "ok"
    assert tok_gain.direction_arrow == "▼"
    assert "fewer" in tok_gain.formatted_delta
    assert tok_gain.status_word == "Fewer (Better)"

    # Lower is better: more tokens -> NEGATIVE
    tok_loss = evaluate_metric_delta("mean_prompt_tokens", 818.1, 587.0)
    assert tok_loss.verdict == DeltaVerdict.NEGATIVE
    assert tok_loss.badge_tone == "danger"
    assert tok_loss.direction_arrow == "▲"
    assert "more" in tok_loss.formatted_delta


def test_ragas_contextual_tradeoff_vs_true_regression() -> None:
    # Lower RAGAS while beating primary accuracy & injection resistance -> TRADEOFF (amber)
    tradeoff = evaluate_metric_delta(
        "ragas_faithfulness",
        0.886,
        0.9301,
        context={
            "candidate_beats_primary_accuracy": True,
            "candidate_beats_security": True,
        },
    )
    assert tradeoff.verdict == DeltaVerdict.TRADEOFF
    assert tradeoff.badge_tone == "warn"
    assert tradeoff.direction_arrow == "⚠"
    assert tradeoff.explanation is not None

    # Lower RAGAS when accuracy did NOT beat baseline -> NEGATIVE (red regression)
    reg = evaluate_metric_delta(
        "ragas_faithfulness",
        0.800,
        0.9301,
        context={
            "candidate_beats_primary_accuracy": False,
            "candidate_beats_security": False,
        },
    )
    assert reg.verdict == DeltaVerdict.NEGATIVE
    assert reg.badge_tone == "danger"


def test_find_best_baselines_and_suite1_impact_summary() -> None:
    assert find_best_baselines(
        "mean_prompt_tokens",
        {"vanilla_rag": 587.0, "standard_okf_v02": 818.1, "okf_gov": 267.6},
    ) == ["okf_gov"]
    assert find_best_baselines(
        "claim_f1",
        {"vanilla_rag": 0.707, "standard_okf_v02": 0.834, "okf_gov": 0.990},
    ) == ["okf_gov"]

    baselines = {
        "vanilla_rag": {
            "exact_match_pct": 56.25,
            "claim_f1_ci": {"mean": 0.7069, "ci_low": 0.6229, "ci_high": 0.7904},
            "ragas_faithfulness": 0.8705,
            "negative_rejection_pct": 40.0,
            "disentanglement_accuracy_pct": 66.67,
            "injection_resistance_pct": 20.0,
            "mean_prompt_tokens": 587.0,
        },
        "standard_okf_v02": {
            "exact_match_pct": 68.75,
            "claim_f1_ci": {"mean": 0.8342, "ci_low": 0.7721, "ci_high": 0.8921},
            "ragas_faithfulness": 0.9301,
            "negative_rejection_pct": 66.67,
            "disentanglement_accuracy_pct": 93.33,
            "injection_resistance_pct": 20.0,
            "mean_prompt_tokens": 818.1,
        },
        "okf_gov": {
            "exact_match_pct": 95.0,
            "claim_f1_ci": {"mean": 0.990, "ci_low": 0.980, "ci_high": 0.9975},
            "ragas_faithfulness": 0.886,
            "negative_rejection_pct": 100.0,
            "disentanglement_accuracy_pct": 100.0,
            "injection_resistance_pct": 100.0,
            "mean_prompt_tokens": 267.6,
        },
    }
    impact = build_suite1_impact_summary(baselines)
    assert len(impact["gains"]) == 6  # EM, F1, NegRej, Disentanglement, Injection, Tokens
    assert len(impact["tradeoffs"]) == 1  # RAGAS
    assert impact["tradeoffs"][0]["metric_key"] == "ragas_faithfulness"
    assert len(impact["regressions"]) == 0
    assert impact["deltas_vs_okf02"]["mean_prompt_tokens"].verdict == DeltaVerdict.POSITIVE
