"""Tests for Live-First Multi-Model Agents Platform (Gemini + Claude + 2 Embeddings) & Local Endpoint Config."""

from __future__ import annotations

import copy
from pathlib import Path

import google.auth
import pytest
from google.adk.models import Gemini
from google.auth.exceptions import DefaultCredentialsError, RefreshError, TransportError
from google.auth.transport.requests import Request

from okf_gov.agents.adk_model import (
    OkfDeterministicLlm,
    OpenAICompatibleLocalLlm,
    describe_adk_model,
    resolve_adk_model,
)
from okf_gov.agents.ingestion_skill import run_ingestion_pipeline
from okf_gov.agents.search_orchestrator import SearchMode, run_search
from okf_gov.artifacts.builder import load_noisy_corpus, load_okf_bundle
from okf_gov.core.config import (
    DEFAULT_LLM_CONFIG_PATH,
    LiveLlmProvider,
    LlmExecutionMode,
    load_llm_config,
)
from okf_gov.core.models import EpistemicStatus, GovernanceTier
from okf_gov.governance.gateway import DifferentialGovernanceGateway
from okf_gov.routing.selective_router import SelectiveMemoryRouter

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts"


def _has_adc_credentials() -> bool:
    try:
        creds, _ = google.auth.default(quota_project_id="nonprod-svc-1k9s")
        if not creds.valid:
            creds.refresh(Request())
        return True
    except (DefaultCredentialsError, RefreshError, TransportError):
        return False


def test_default_yaml_config_loads_live_multi_model_agents_platform() -> None:
    assert DEFAULT_LLM_CONFIG_PATH.exists()
    cfg = load_llm_config()
    assert cfg.default_mode == LlmExecutionMode.LIVE
    assert cfg.live_provider == LiveLlmProvider.AGENTS_PLATFORM
    assert cfg.model == "gemini-4-hydrogen"
    assert "gemini-4-hydrogen" in cfg.available_models
    assert "publishers/anthropic/models/claude-sonnet-5-5" in cfg.available_models
    assert cfg.embedding_model == "gemini-embedding-2"
    assert "gemini-embedding-2" in cfg.available_embedding_models
    assert "text-embedding-005" in cfg.available_embedding_models
    assert cfg.embedding_dimensions == 384
    assert cfg.agents_platform.enabled is True
    assert cfg.agents_platform.enterprise is True
    assert cfg.agents_platform.project_id == "nonprod-svc-1k9s"
    assert cfg.agents_platform.normalized_location == "global"


def test_resolve_adk_model_gemini_claude_local_and_unit_stub(monkeypatch: pytest.MonkeyPatch) -> None:
    # Default (live-first): gemini-4-hydrogen on Agents Platform
    live_gemini = resolve_adk_model()
    assert isinstance(live_gemini, Gemini)
    assert live_gemini.model == "gemini-4-hydrogen"
    assert "agents_platform (gemini-4-hydrogen @ nonprod-svc-1k9s/global)" == describe_adk_model(live_gemini)

    # Alternative live model: publishers/anthropic/models/claude-sonnet-5-5 via ADK Claude / Vertex AI
    live_claude = resolve_adk_model(
        prefer_live=True, model_name="publishers/anthropic/models/claude-sonnet-5-5"
    )
    assert type(live_claude).__name__ == "Claude"
    assert "claude-sonnet-5-5" in describe_adk_model(live_claude)

    # Open local OpenAI-compatible model configuration
    local_llm = resolve_adk_model(
        prefer_live=True, provider="local_endpoint", model_name="gemma3:27b"
    )
    assert isinstance(local_llm, OpenAICompatibleLocalLlm)
    assert "local_endpoint (gemma3:27b" in describe_adk_model(local_llm)

    # Explicit offline unit-test stub (prefer_live=False)
    unit_stub = resolve_adk_model(prefer_live=False)
    assert isinstance(unit_stub, OkfDeterministicLlm)


@pytest.mark.skipif(not _has_adc_credentials(), reason="Requires gcloud ADC credentials")
def test_live_agents_platform_multi_model_and_multi_embedding() -> None:
    bundle = copy.deepcopy(load_okf_bundle(ARTIFACTS_DIR / "okf_wiki_repo"))
    index_a = load_noisy_corpus(ARTIFACTS_DIR / "noisy_web_corpus")
    router = SelectiveMemoryRouter(prefer_live=True)

    # 1. Primary LLM (gemini-4-hydrogen) + Primary Embedding (gemini-embedding-2)
    res_g = run_search(
        bundle,
        index_a,
        query="What is the current minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
        mode=SearchMode.OKF_GOV,
        router=router,
        prefer_live=True,
        model_name="gemini-4-hydrogen",
        embedding_model="gemini-embedding-2",
    )
    assert "gemini-4-hydrogen" in res_g.llm_backend
    assert "gemini-embedding-2" in res_g.embedding_backend
    assert not res_g.abstained
    assert "1.35" in res_g.answer

    # 2. Alternative LLM (publishers/anthropic/models/claude-sonnet-5-5) + Alternative Embedding (text-embedding-005)
    res_c = run_search(
        bundle,
        index_a,
        query="What is the current minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
        mode=SearchMode.OKF_GOV,
        router=router,
        prefer_live=True,
        model_name="publishers/anthropic/models/claude-sonnet-5-5",
        embedding_model="text-embedding-005",
    )
    assert "claude-sonnet-5-5" in res_c.llm_backend
    assert "text-embedding-005" in res_c.embedding_backend
    assert not res_c.abstained
    assert "1.35" in res_c.answer

    # 3. Live 3-stage Workflow Ingestion
    gw = DifferentialGovernanceGateway(
        bundle_dir=None,
        manifest=bundle.manifest,
        ledger=bundle.ledger,
        nodes_by_path=bundle.nodes,
        index_summaries=bundle.index_summaries,
    )
    ingest_res = run_ingestion_pipeline(
        gw,
        concept_path="policies/credit_tier_platinum.md",
        raw_collateral=(
            bundle.nodes["policies/credit_tier_platinum.md"].body
            + "\n- **Clarification Note:** Audited quarterly statements accepted."
        ),
        rationale="Add clarifying documentation note via live Gemini 4 Hydrogen on Agents Platform",
        proposal_id="prop-live-ap-1",
        prefer_live=True,
        model_name="gemini-4-hydrogen",
    )
    assert "gemini-4-hydrogen" in ingest_res.llm_backend
    assert ingest_res.governance_outcome.governance_tier == GovernanceTier.TIER_A_AUTO
    assert ingest_res.governance_outcome.epistemic_status == EpistemicStatus.ASSERTED
