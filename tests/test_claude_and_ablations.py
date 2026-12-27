"""Offline unit tests for Claude temperature/JSON parity, neutral RAGAS judge, and AblationConfig."""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

from okf_gov.agents import adk_model
from okf_gov.agents.search_orchestrator import AblationConfig, SearchMode, run_search
from okf_gov.artifacts.builder import build_all_artifacts
from okf_gov.core.config import PROJECT_ROOT
from okf_gov.evaluation.benchmark import run_alpha_evaluation
from okf_gov.evaluation.metric_semantics import build_suite1_impact_summary


def test_generate_live_text_anthropic_passes_temperature_and_json_directive(monkeypatch) -> None:
    captured: dict = {}

    class _FakeMessages:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(content=[SimpleNamespace(text='{"ok": true}')])

    class _FakeAnthropicVertex:
        def __init__(self, **kwargs):
            captured["client_init"] = kwargs
            self.messages = _FakeMessages()

    fake_mod = ModuleType("anthropic")
    fake_mod.AnthropicVertex = _FakeAnthropicVertex  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "anthropic", fake_mod)
    monkeypatch.setattr(adk_model.google.auth, "default", lambda quota_project_id=None: (object(), "proj"))

    out = adk_model.generate_live_text(
        "Return JSON",
        system_instruction="Be concise.",
        model_name="publishers/anthropic/models/claude-sonnet-5-5",
        temperature=0.0,
        max_tokens=512,
        json_mode=True,
    )
    assert out == '{"ok": true}'
    assert captured["model"] == "claude-sonnet-5-5"
    assert captured["temperature"] == 0.0
    assert "single valid JSON object" in captured["system"]
    assert "Be concise." in captured["system"]


def test_ablation_config_and_multi_baseline_report_offline(tmp_path: Path) -> None:
    profile = PROJECT_ROOT / "config" / "profiles" / "okf_official_bigquery__v3.yaml"
    bundle, aux = build_all_artifacts(tmp_path / "art", profile_path=profile)

    # Disabling gate still returns a valid SearchSimulationResult without crashing
    res_no_gate = run_search(
        bundle,
        aux,
        query="What is the active Temporary Bitcoin Fee SLA Cap?",
        mode=SearchMode.OKF_GOV,
        prefer_live=False,
        ablation=AblationConfig(
            label="wo_gate",
            enable_crypto_bitemporal_gate=False,
            enable_disentanglement=False,
            enable_decisions_api=False,
            enable_prompt_guard=False,
        ),
    )
    assert res_no_gate.mode == SearchMode.OKF_GOV

    # Full 4-baseline offline benchmark run with ablations enabled
    rep = run_alpha_evaluation(
        tmp_path / "eval_out",
        prefer_live=False,
        profile_path=profile,
        save_report=False,
        baselines=[SearchMode.VANILLA_RAG, SearchMode.STANDARD_OKF_V02, SearchMode.GRAPHRAG, SearchMode.OKF_GOV],
        judge_model="neutral-test-judge",
        run_ablations=True,
    )
    assert rep.judge_model == "neutral-test-judge"
    assert "graphrag" in rep.baselines_evaluated
    assert rep.ablation_study is not None and len(rep.ablation_study) == 5

    s1 = next(s for s in rep.suites if s.suite_id == "Suite 1")
    assert "graphrag" in s1.metrics["baselines"]
    assert "okf_gov_vs_graphrag" in s1.metrics["paired_p_values"]
    assert "latency_breakdown_ms" in s1.metrics["baselines"]["okf_gov"]

    impact = build_suite1_impact_summary(s1.metrics["baselines"])
    assert "deltas_vs_graphrag" in impact

    md = rep.to_markdown()
    assert "Component Ablation Study" in md
    assert "End-to-End Latency Decomposition" in md
