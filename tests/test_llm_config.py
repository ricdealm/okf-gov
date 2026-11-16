"""Tests for Gemini / Agents Platform (Vertex AI) YAML configuration and ADK model resolution."""

from __future__ import annotations

import copy
from pathlib import Path

import google.auth
import pytest
from google.adk.models import Gemini
from google.auth.exceptions import DefaultCredentialsError

from okf_gov.agents.adk_model import (
    OkfDeterministicLlm,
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

ARTIFACTS_DIR = Path(__file__).resolve().parents[1] / "artifacts"


def _has_adc_credentials() -> bool:
    try:
        google.auth.default(quota_project_id="nonprod-svc-1k9s")
        return True
    except DefaultCredentialsError:
        return False


def test_default_yaml_config_loads_agents_platform_settings() -> None:
    assert DEFAULT_LLM_CONFIG_PATH.exists()
    cfg = load_llm_config()
    assert cfg.default_mode == LlmExecutionMode.LIVE
    assert cfg.live_provider == LiveLlmProvider.AGENTS_PLATFORM
    assert cfg.model == "gemini-4-hydrogen"
    assert cfg.agents_platform.enabled is True
    assert cfg.agents_platform.enterprise is True
    assert cfg.agents_platform.project_id == "nonprod-svc-1k9s"
    assert cfg.agents_platform.project_number == "952650527262"
    assert cfg.agents_platform.region == "Global"
    assert cfg.agents_platform.normalized_location == "global"
    assert cfg.agents_platform.quota_project_id == "nonprod-svc-1k9s"


def test_resolve_adk_model_deterministic_vs_agents_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    # By default (prefer_live=None), resolves directly to gemini-4-hydrogen on Agents Platform
    default_live_model = resolve_adk_model()
    assert isinstance(default_live_model, Gemini)
    assert default_live_model.model == "gemini-4-hydrogen"
    assert default_live_model.client_kwargs is not None
    assert default_live_model.client_kwargs["enterprise"] is True
    assert default_live_model.client_kwargs["project"] == "nonprod-svc-1k9s"
    assert default_live_model.client_kwargs["location"] == "global"
    assert "agents_platform (gemini-4-hydrogen @ nonprod-svc-1k9s/global)" == describe_adk_model(
        default_live_model
    )

    det_model = resolve_adk_model(prefer_live=False)
    assert isinstance(det_model, OkfDeterministicLlm)
    assert "deterministic" in describe_adk_model(det_model)

    # Verify OKF_GOV_LLM_MODE=deterministic override works when explicitly requested
    monkeypatch.setenv("OKF_GOV_LLM_MODE", "deterministic")
    override_det = resolve_adk_model()
    assert isinstance(override_det, OkfDeterministicLlm)


@pytest.mark.skipif(not _has_adc_credentials(), reason="Requires gcloud ADC credentials")
def test_live_agents_platform_end_to_end_search_and_ingestion() -> None:
    bundle = copy.deepcopy(load_okf_bundle(ARTIFACTS_DIR / "okf_wiki_repo"))
    index_a = load_noisy_corpus(ARTIFACTS_DIR / "noisy_web_corpus")

    # 1. Live Search Orchestrator via Agents Platform (gemini-4-hydrogen by default)
    search_res = run_search(
        bundle,
        index_a,
        query="What is the current minimum liquidity ratio for Platinum Corporate Credit Line Terms?",
        mode=SearchMode.OKF_GOV,
    )
    assert "gemini-4-hydrogen" in search_res.llm_backend
    assert "nonprod-svc-1k9s/global" in search_res.llm_backend
    assert not search_res.abstained
    assert "1.35" in search_res.answer

    # 2. Live 3-stage SequentialAgent Ingestion via Agents Platform (gemini-4-hydrogen by default)
    gw = DifferentialGovernanceGateway(
        bundle_dir=None,
        manifest=bundle.manifest,
        ledger=bundle.ledger,
        nodes_by_path=bundle.nodes,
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
    )
    assert "gemini-4-hydrogen" in ingest_res.llm_backend
    assert ingest_res.governance_outcome.governance_tier == GovernanceTier.TIER_A_AUTO
    assert ingest_res.governance_outcome.epistemic_status == EpistemicStatus.ASSERTED
