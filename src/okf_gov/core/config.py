"""Configuration models and loader for Gemini (Agents Platform / Vertex AI & Developer API)."""

from __future__ import annotations

import os
from enum import Enum
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LLM_CONFIG_PATH = PROJECT_ROOT / "config" / "llm_config.yaml"


class LlmExecutionMode(str, Enum):
    """Default execution mode for Google ADK agents."""

    DETERMINISTIC = "deterministic"
    LIVE = "live"


class LiveLlmProvider(str, Enum):
    """Supported live Gemini backends for Google ADK."""

    AGENTS_PLATFORM = "agents_platform"
    GEMINI_API = "gemini_api"


class AgentsPlatformConfig(BaseModel):
    """Google Cloud Agents Platform (Vertex AI) project and endpoint configuration."""

    enabled: bool = True
    enterprise: bool = True
    project_id: str = "nonprod-svc-1k9s"
    project_number: str = "952650527262"
    region: str = "Global"
    quota_project_id: str | None = "nonprod-svc-1k9s"
    api_version: str | None = None

    @property
    def normalized_location(self) -> str:
        """Normalize GCP region/location string (e.g. 'Global' -> 'global')."""
        cleaned = self.region.strip().lower()
        return cleaned or "global"


class GeminiApiConfig(BaseModel):
    """Google AI Studio / Gemini Developer API configuration."""

    api_key_env: str = "GOOGLE_API_KEY"


class LlmRuntimeConfig(BaseModel):
    """Top-level configuration: deterministic by default, gemini-4-hydrogen + gemini-embedding-2 when live."""

    default_mode: LlmExecutionMode = LlmExecutionMode.DETERMINISTIC
    live_provider: LiveLlmProvider = LiveLlmProvider.AGENTS_PLATFORM
    model: str = "gemini-4-hydrogen"
    embedding_model: str = "gemini-embedding-2"
    embedding_dimensions: int = 384
    agents_platform: AgentsPlatformConfig = Field(default_factory=AgentsPlatformConfig)
    gemini_api: GeminiApiConfig = Field(default_factory=GeminiApiConfig)

    @field_validator("live_provider", mode="before")
    @classmethod
    def _normalize_provider_alias(cls, value: Any) -> Any:
        if isinstance(value, str):
            norm = value.strip().lower().replace("-", "_")
            if norm in ("vertex_ai", "vertexai", "vertex", "agents_platform", "agent_platform"):
                return LiveLlmProvider.AGENTS_PLATFORM.value
            if norm in ("gemini_api", "ai_studio", "aistudio"):
                return LiveLlmProvider.GEMINI_API.value
        return value

    @field_validator("default_mode", mode="before")
    @classmethod
    def _normalize_mode_alias(cls, value: Any) -> Any:
        if isinstance(value, str):
            norm = value.strip().lower()
            if norm in ("live", "true", "1", "yes"):
                return LlmExecutionMode.LIVE.value
            if norm in ("deterministic", "offline", "false", "0", "no"):
                return LlmExecutionMode.DETERMINISTIC.value
        return value


def _parse_bool_env(raw: str) -> bool:
    return raw.strip().lower() in ("1", "true", "yes", "on", "live")


def load_llm_config(config_path: Path | None = None) -> LlmRuntimeConfig:
    """Load LLM configuration from YAML file and apply environment variable overrides."""
    env_path = os.environ.get("OKF_GOV_CONFIG_PATH")
    resolved_path = (
        Path(config_path)
        if config_path is not None
        else (Path(env_path) if env_path else DEFAULT_LLM_CONFIG_PATH)
    )

    raw_data: dict[str, Any] = {}
    if resolved_path.exists():
        loaded = yaml.safe_load(resolved_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            raw_data = loaded

    cfg = LlmRuntimeConfig.model_validate(raw_data)

    # Environment variable overrides
    mode_env = os.environ.get("OKF_GOV_LLM_MODE")
    use_live_env = os.environ.get("OKF_GOV_USE_LIVE_LLM")
    if mode_env:
        cfg = LlmRuntimeConfig.model_validate(
            {**cfg.model_dump(), "default_mode": mode_env}
        )
    elif use_live_env is not None:
        cfg.default_mode = (
            LlmExecutionMode.LIVE if _parse_bool_env(use_live_env) else LlmExecutionMode.DETERMINISTIC
        )

    provider_env = os.environ.get("OKF_GOV_LLM_PROVIDER")
    if provider_env:
        cfg = LlmRuntimeConfig.model_validate(
            {**cfg.model_dump(), "live_provider": provider_env}
        )

    model_env = os.environ.get("OKF_GOV_GEMINI_MODEL")
    if model_env:
        cfg.model = model_env.strip()

    emb_model_env = os.environ.get("OKF_GOV_EMBEDDING_MODEL")
    if emb_model_env:
        cfg.embedding_model = emb_model_env.strip()

    project_env = os.environ.get("OKF_GOV_GCP_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT")
    if project_env:
        cfg.agents_platform.project_id = project_env.strip()
        if not os.environ.get("OKF_GOV_GCP_QUOTA_PROJECT_ID"):
            cfg.agents_platform.quota_project_id = project_env.strip()

    quota_env = os.environ.get("OKF_GOV_GCP_QUOTA_PROJECT_ID")
    if quota_env:
        cfg.agents_platform.quota_project_id = quota_env.strip()

    project_num_env = os.environ.get("OKF_GOV_GCP_PROJECT_NUMBER")
    if project_num_env:
        cfg.agents_platform.project_number = project_num_env.strip()

    region_env = os.environ.get("OKF_GOV_GCP_REGION") or os.environ.get("GOOGLE_CLOUD_LOCATION")
    if region_env:
        cfg.agents_platform.region = region_env.strip()

    return cfg
