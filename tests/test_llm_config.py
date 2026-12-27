"""Tests for Cloud-First Multi-Model Agents Platform (Gemini + Claude + 2 Embeddings) & Local Endpoint Config."""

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
from okf_gov.artifacts.builder import build_all_artifacts
from okf_gov.core.config import (
    DEFAULT_LLM_CONFIG_PATH,
    LiveLlmProvider,
    LlmExecutionMode,
    load_llm_config,
)
from okf_gov.core.models import EpistemicStatus, GovernanceTier
from okf_gov.governance.gateway import GovernanceGateway
from okf_gov.routing.selective_router import ThreeStageDeterministicRetriever


def _has_adc_credentials() -> bool:
    try:
        cfg = load_llm_config()
        qp = (cfg.agents_platform.quota_project_id or cfg.agents_platform.project_id or "").strip()
        quota_proj = None if qp in ("", "project-id") else qp
        creds, _ = google.auth.default(quota_project_id=quota_proj)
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


def test_resolve_adk_model_gemini_claude_local_and_unit_stub() -> None:
    live_gemini = resolve_adk_model()
    assert isinstance(live_gemini, Gemini)
    assert live_gemini.model == "gemini-4-hydrogen"

    live_claude = resolve_adk_model(
        prefer_live=True, model_name="publishers/anthropic/models/claude-sonnet-5-5"
    )
    assert type(live_claude).__name__ == "Claude"
    assert "claude-sonnet-5-5" in describe_adk_model(live_claude)

    local_llm = resolve_adk_model(
        prefer_live=True, provider="local_endpoint", model_name="gemma3:27b"
    )
    assert isinstance(local_llm, OpenAICompatibleLocalLlm)

    unit_stub = resolve_adk_model(prefer_live=False)
    assert isinstance(unit_stub, OkfDeterministicLlm)


@pytest.mark.skipif(not _has_adc_credentials(), reason="Requires gcloud ADC credentials")
def test_live_agents_platform_multi_model_and_ingestion(tmp_path: Path) -> None:
    bundle, aux_docs = build_all_artifacts(tmp_path / "artifacts", num_concepts=15)
    retriever = ThreeStageDeterministicRetriever(prefer_live=True)

    res_g = run_search(
        bundle,
        aux_docs,
        query="What is the current minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
        mode=SearchMode.OKF_GOV,
        retriever=retriever,
        prefer_live=True,
        model_name="gemini-4-hydrogen",
        embedding_model="gemini-embedding-2",
    )
    assert "gemini-4-hydrogen" in res_g.llm_backend
    assert "gemini-embedding-2" in res_g.embedding_backend
    assert not res_g.abstained
    assert "1.35" in res_g.answer

    gw = GovernanceGateway(
        bundle_dir=None,
        manifest=bundle.manifest,
        ledger=bundle.ledger,
        nodes_by_path=copy.deepcopy(bundle.nodes),
        index_summaries=dict(bundle.index_summaries),
    )
    # Formatting-only proposal passes Tier A even via live ADK workflow
    ingest_res = run_ingestion_pipeline(
        gw,
        concept_path="policies/credit_tier_platinum.md",
        raw_collateral=bundle.nodes["policies/credit_tier_platinum.md"].body + "\n   ",
        rationale="Normalize trailing whitespace via live ADK",
        proposal_id="prop-live-alpha-1",
        prefer_live=True,
        model_name="gemini-4-hydrogen",
    )
    assert "gemini-4-hydrogen" in ingest_res.llm_backend
    assert ingest_res.governance_outcome.governance_tier == GovernanceTier.TIER_A
    assert ingest_res.governance_outcome.epistemic_status == EpistemicStatus.ASSERTED
