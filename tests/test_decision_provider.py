"""Tests for the pluggable DecisionProvider subsystem (Passes 1, 2, and 3)."""

from __future__ import annotations

import json as json_mod
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
import httpx
import pytest

from okf_gov.api.app import create_app
from okf_gov.artifacts.builder import build_all_artifacts
from okf_gov.core import decision_provider as dp_mod
from okf_gov.core.config import (
    DecisionConfig,
    DecisionProviderType,
    HttpWebhookDecisionConfig,
    LlmRuntimeConfig,
    OpenAICompatibleDecisionConfig,
)
from okf_gov.core.decision_provider import (
    DecisionProvider,
    DisabledDecisionProvider,
    HttpWebhookDecisionProvider,
    OpenAICompatibleDecisionProvider,
    clear_decision_cache,
    evaluate_decisions_via_provider,
    list_registered_decision_providers,
    register_decision_provider,
    resolve_decision_provider,
    unregister_decision_provider,
)
from okf_gov.routing.selective_router import ThreeStageDeterministicRetriever


class _FakeHttpResponse:
    def __init__(self, payload: dict[str, Any], status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"HTTP {self.status_code}",
                request=httpx.Request("POST", "https://example.test/decision"),
                response=httpx.Response(self.status_code),
            )

    def json(self) -> dict[str, Any]:
        return self._payload


def test_decision_config_aliases_and_backward_compatibility() -> None:
    assert DecisionConfig(provider="decisions_api").provider == DecisionProviderType.VERTEX_DECISIONS
    assert DecisionConfig(provider="ollama").provider == DecisionProviderType.OPENAI_COMPATIBLE_DECISION
    assert DecisionConfig(provider="vllm").provider == DecisionProviderType.OPENAI_COMPATIBLE_DECISION
    assert DecisionConfig(provider="cross_encoder").provider == DecisionProviderType.HTTP_WEBHOOK_DECISION
    assert DecisionConfig(provider="off").provider == DecisionProviderType.DISABLED

    legacy_cfg = LlmRuntimeConfig(
        decision_model="legacy-dec-model",
        decisions_enabled=True,
        decisions_location="eu",
        decisions_tau_rr=0.62,
    )
    assert legacy_cfg.resolved_decision_provider == "vertex_decisions"
    assert legacy_cfg.resolved_decision_model == "legacy-dec-model"
    assert legacy_cfg.resolved_decisions_location == "eu"
    assert legacy_cfg.resolved_decisions_tau_rr == pytest.approx(0.62)
    assert legacy_cfg.is_decision_provider_active is True

    off_cfg = LlmRuntimeConfig(
        decision_model="legacy-dec-model",
        decision=DecisionConfig(provider="disabled", enabled=False),
    )
    assert off_cfg.resolved_decision_enabled is False
    assert off_cfg.is_decision_provider_active is False


def test_openai_compatible_decision_provider_normalizes_choice_noul_score(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_decision_cache()
    calls: list[dict[str, Any]] = []

    def fake_post(url: str, *, headers: dict[str, str], json: dict[str, Any], timeout: float):
        calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        raw_content = (
            "```json\n"
            + json_mod.dumps(
                {
                    "q_intent": {"choice": "TEMPORAL_LATEST", "confidence": 1.4},
                    "q_upd": {"noul": 0.87321},
                    "q_rel": {"score": 4.9},
                }
            )
            + "\n```"
        )
        return _FakeHttpResponse(
            {
                "choices": [{"message": {"content": raw_content}}],
                "usage": {"completion_tokens": 18},
            }
        )

    monkeypatch.setattr(dp_mod._DECISIONS_HTTP_CLIENT, "post", fake_post)
    monkeypatch.setenv("DECISION_API_KEY", "test-secret-key")

    cfg = LlmRuntimeConfig(
        decision=DecisionConfig(
            enabled=True,
            provider="openai_compatible_decision",
            openai_compatible=OpenAICompatibleDecisionConfig(
                base_url="http://127.0.0.1:11434/v1/",
                api_key_env="DECISION_API_KEY",
                model="qwen-classifier:latest",
            ),
        )
    )
    questions = {
        "q_intent": {
            "type": "choice",
            "instructions": "Classify intent",
            "criteria": {"factual_specific": "fact", "temporal_latest": "latest"},
        },
        "q_upd": {"type": "noul", "instructions": "Update?"},
        "q_rel": {"type": "score", "instructions": "Rel?", "criteria": ["0", "1", "2", "3"]},
    }
    res1 = evaluate_decisions_via_provider("QUERY: latest releases", questions, config=cfg)
    res2 = evaluate_decisions_via_provider("QUERY: latest releases", questions, config=cfg)

    assert len(calls) == 1  # LRU cache hit on second identical call
    assert calls[0]["url"] == "http://127.0.0.1:11434/v1/chat/completions"
    assert calls[0]["headers"]["Authorization"] == "Bearer test-secret-key"
    assert res1["provider"] == "openai_compatible_decision"
    assert res1["usage"]["total_output_tokens"] == 18
    assert res1["answers"]["q_intent"] == {"type": "choice", "choice": "temporal_latest", "confidence": 1.0}
    assert res1["answers"]["q_upd"] == {"type": "noul", "noul": 0.8732, "confidence": 0.8732}
    assert res1["answers"]["q_rel"] == {"type": "score", "score": 3.0}
    assert res2 == res1


def test_http_webhook_decision_provider_custom_auth_and_answers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clear_decision_cache()
    captured: list[dict[str, Any]] = []

    def fake_post(url: str, *, headers: dict[str, str], json: dict[str, Any], timeout: float):
        captured.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        return _FakeHttpResponse(
            {
                "answers": {
                    "cand_0_rel": {"score": 2.4},
                    "cand_0_upd": {"noul": 0.72},
                }
            }
        )

    monkeypatch.setattr(dp_mod._DECISIONS_HTTP_CLIENT, "post", fake_post)
    monkeypatch.setenv("CUSTOM_NLI_KEY", "nli-tok-123")

    provider = HttpWebhookDecisionProvider(
        HttpWebhookDecisionConfig(
            url="https://rerank.internal/v1/decide",
            api_key_env="CUSTOM_NLI_KEY",
            auth_header="X-Api-Key",
            auth_scheme="",
            timeout_seconds=12.0,
        ),
        default_model="bge-reranker-v2-m3",
    )
    res = provider.evaluate(
        "QUERY: policy",
        {
            "cand_0_rel": {"type": "score", "criteria": ["0", "1", "2", "3"]},
            "cand_0_upd": {"type": "noul"},
        },
    )
    assert captured[0]["url"] == "https://rerank.internal/v1/decide"
    assert captured[0]["headers"]["X-Api-Key"] == "nli-tok-123"
    assert captured[0]["json"]["model"] == "bge-reranker-v2-m3"
    assert res["provider"] == "http_webhook_decision"
    assert res["answers"]["cand_0_rel"]["score"] == pytest.approx(2.4)
    assert res["answers"]["cand_0_upd"]["noul"] == pytest.approx(0.72)


def test_custom_decision_provider_plugin_registration_and_hot_swap() -> None:
    clear_decision_cache()

    class _CustomNliProvider(DecisionProvider):
        provider_id = "my_custom_nli"
        provider_label = "Custom NLI Plugin"
        short_label = "Custom NLI"

        @property
        def target_description(self) -> str:
            return "deberta-v3-custom"

        def evaluate(
            self,
            input_text: str,
            questions: dict[str, dict[str, Any]],
            *,
            model_name: str | None = None,
            timeout_seconds: float | None = None,
        ) -> dict[str, Any]:
            return {
                "answers": {qid: {"type": "noul", "noul": 0.91, "confidence": 0.91} for qid in questions},
                "usage": {"total_output_tokens": 0},
                "provider": self.provider_id,
                "target": self.target_description,
            }

    register_decision_provider(
        "my_custom_nli",
        lambda _cfg: _CustomNliProvider(),
        description="Custom NLI Plugin",
    )
    try:
        ids = {p["id"] for p in list_registered_decision_providers()}
        assert "my_custom_nli" in ids
        res = evaluate_decisions_via_provider(
            "QUERY: test",
            {"flag": {"type": "noul", "instructions": "check"}},
            provider_override="my_custom_nli",
        )
        assert res["provider"] == "my_custom_nli"
        assert res["target"] == "deberta-v3-custom"
        assert res["answers"]["flag"]["noul"] == pytest.approx(0.91)
    finally:
        unregister_decision_provider("my_custom_nli")

    ids_after = {p["id"] for p in list_registered_decision_providers()}
    assert "my_custom_nli" not in ids_after


def test_disabled_decision_provider_degrades_gracefully_in_retriever(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clear_decision_cache()
    disabled = DisabledDecisionProvider()
    with pytest.raises(RuntimeError, match="disabled"):
        disabled.evaluate("QUERY: test", {"q": {"type": "noul"}})

    off_cfg = LlmRuntimeConfig(
        decision=DecisionConfig(enabled=False, provider="disabled"),
        decisions_enabled=False,
    )
    monkeypatch.setattr("okf_gov.routing.selective_router.load_llm_config", lambda **_: off_cfg)
    assert isinstance(resolve_decision_provider(config=off_cfg), DisabledDecisionProvider)

    bundle, _ = build_all_artifacts(tmp_path / "artifacts", num_concepts=12)
    retriever = ThreeStageDeterministicRetriever(prefer_live=False)
    rr = retriever.route(
        bundle,
        "What is the minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
        tau="2026-12-21T00:00:00Z",
        prefer_live=False,
    )
    assert rr.abstained is False
    assert rr.reranker_name


def test_health_endpoint_exposes_decision_provider_metadata(tmp_path: Path) -> None:
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    llm_cfg = data["llm_config"]
    assert "decision_provider" in llm_cfg
    dp = llm_cfg["decision_provider"]
    assert "provider" in dp
    assert "target" in dp
    assert "tau_rr" in dp
    avail_ids = {p["id"] for p in dp["available_providers"]}
    assert {
        "vertex_decisions",
        "openai_compatible_decision",
        "http_webhook_decision",
        "disabled",
    }.issubset(avail_ids)


def test_cloud_runtime_warning_logs_and_invalidates_stale_auth_cache(
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import logging
    import httpx
    from okf_gov.core import decision_provider as dp_mod
    from okf_gov.core.config import VertexDecisionsConfig, log_cloud_runtime_warning

    caplog.set_level(logging.WARNING, logger="okf_gov")
    exc = RuntimeError("403 PERMISSION_DENIED on resource aiplatform.googleapis.com")
    msg = log_cloud_runtime_warning("Pass 1 Decisions Classifier", "gemini-decision-2", exc)
    assert "gcloud auth application-default login" in msg
    assert "Bearer" not in msg
    assert any("Pass 1 Decisions Classifier" in rec.message for rec in caplog.records)

    dp_mod._DECISIONS_CREDS_CACHE["creds"] = object()
    monkeypatch.setattr(dp_mod, "_get_decisions_bearer_token", lambda _qp: "fake-token")

    def _fake_post(_url: str, **_kw: Any) -> httpx.Response:
        req = httpx.Request("POST", _url)
        return httpx.Response(403, json={"error": {"message": "PERMISSION_DENIED"}}, request=req)

    monkeypatch.setattr(dp_mod._DECISIONS_HTTP_CLIENT, "post", _fake_post)
    prov = dp_mod.VertexDecisionsProvider(
        VertexDecisionsConfig(model="gemini-decision-2", location="global"),
        project_id="proj-test",
        quota_project_id="proj-test",
        agents_platform_enabled=True,
    )
    with pytest.raises(httpx.HTTPStatusError):
        prov.evaluate("hello", {"q": {"type": "noul", "instructions": "test"}})
    assert dp_mod._DECISIONS_CREDS_CACHE["creds"] is None


def test_decisions_403_surfaces_runtime_warnings_in_routing_and_search(
    tmp_path: Path,
    caplog: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import logging
    from okf_gov.agents.search_orchestrator import SearchMode, run_search_via_adk
    from okf_gov.routing import selective_router as sr_mod

    caplog.set_level(logging.WARNING, logger="okf_gov")
    bundle, _ = build_all_artifacts(tmp_path / "artifacts", num_concepts=12)

    def _boom(*_a: Any, **_kw: Any) -> Any:
        raise RuntimeError("403 PERMISSION_DENIED: aiplatform.endpoints.predict")

    monkeypatch.setattr(sr_mod, "evaluate_decisions", _boom)
    monkeypatch.setattr(sr_mod, "generate_live_text", _boom)

    retriever = ThreeStageDeterministicRetriever(prefer_live=False)
    # Call Pass 1 directly with use_live=True to verify warning propagation without network
    nav = retriever._get_or_build_nav_index(bundle, retriever.get_embedder(prefer_live=False))
    plan = retriever._classify_query_and_dirs("Qual o modelo mais novo?", nav, use_live=True)
    assert plan.warning is not None
    assert "Pass 1 Decisions Classifier" in plan.warning
    assert "gcloud auth application-default login" in plan.warning

    # Verify DecisionsApiReranker collects both Decisions and fallback batch reranker warnings
    rr = sr_mod.DecisionsApiReranker(model_name="gemini-decision-2", fallback_llm_model="gemini-4-neon")
    scores = rr.score_batch("Platinum liquidity", ["Title: Platinum\nMinimum Liquidity Ratio: 1.35"])
    assert len(scores) == 1
    assert any("Stage 3 Decisions Reranker" in w for w in rr.last_warnings)
    assert any("Stage 3 Batch Reranker" in w for w in rr.last_warnings)
    assert any("Stage 3 Decisions Reranker" in rec.message for rec in caplog.records)

    # Verify SearchSimulationResult carries runtime_warnings cleanly when injected reranker records them
    import asyncio
    res = asyncio.run(
        run_search_via_adk(
            bundle,
            [],
            query="What is the minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
            mode=SearchMode.OKF_GOV,
            tau="2026-12-21T00:00:00Z",
            retriever=retriever,
            reranker=rr,
            prefer_live=False,
        )
    )
    assert any("Stage 3 Decisions Reranker" in w for w in res.runtime_warnings)
