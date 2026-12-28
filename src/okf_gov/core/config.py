"""Configuration models and loaders for multi-model LLMs, embeddings, and repository governance."""

from __future__ import annotations

import logging
import os
import re
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, field_validator

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_LLM_CONFIG_PATH = PROJECT_ROOT / "config" / "llm_config.yaml"
DEFAULT_REPO_CONFIG_PATH = PROJECT_ROOT / "config" / "okf_gov.yaml"

_ENV_VAR_RE = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::-([^}]*))?\}")
_AUTH_ERR_RE = re.compile(
    r"\b(?:401|403|permission_denied|unauthenticated|defaultcredentialserror|refresherror|credentials)\b",
    re.IGNORECASE,
)


def log_cloud_runtime_warning(
    stage: str,
    target: str,
    exc: Exception,
    *,
    logger: logging.Logger | None = None,
) -> str:
    """Log a sanitized cloud/fallback warning to the server console and return the message for UI display."""
    raw = re.sub(r"\s+", " ", str(exc or "")).strip()
    if len(raw) > 260:
        raw = raw[:257] + "..."
    exc_name = type(exc).__name__
    msg = f"[{stage}] {target or 'provider'} failed ({exc_name}: {raw}); falling back."
    if _AUTH_ERR_RE.search(f"{exc_name} {raw}"):
        msg += (
            " Action: run 'gcloud auth application-default login' with an authorized account "
            "(and restart uvicorn if cached)."
        )
    (logger or logging.getLogger("okf_gov")).warning("%s", msg)
    return msg


def utc_now_iso() -> str:
    """Return the current UTC wall-clock timestamp in canonical RFC 3339 Z format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def utc_plus_days_iso(days: int, *, base_iso: str | None = None) -> str:
    """Compute ``base_iso + days`` (or ``now + days``) in canonical RFC 3339 Z format."""
    if base_iso:
        try:
            base_dt = datetime.fromisoformat(base_iso.replace("Z", "+00:00")).astimezone(
                timezone.utc
            )
        except ValueError:
            base_dt = datetime.now(timezone.utc)
    else:
        base_dt = datetime.now(timezone.utc)
    return (base_dt + timedelta(days=int(days))).strftime("%Y-%m-%dT%H:%M:%SZ")


def _expand_env_vars(obj: Any) -> Any:
    """Recursively expand ``${VAR}`` and ``${VAR:-default}`` placeholders inside YAML payloads."""
    if isinstance(obj, str):
        def _repl(match: re.Match[str]) -> str:
            var_name = match.group(1)
            default_val = match.group(2) if match.group(2) is not None else ""
            val = os.environ.get(var_name)
            return val if val is not None else default_val

        return _ENV_VAR_RE.sub(_repl, obj)
    if isinstance(obj, dict):
        return {k: _expand_env_vars(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_expand_env_vars(v) for v in obj]
    return obj


class LlmExecutionMode(str, Enum):
    """Execution mode for Google ADK agents and evaluation."""

    LIVE = "live"
    DETERMINISTIC = "deterministic"


class LiveLlmProvider(str, Enum):
    """Supported live LLM and embedding backends."""

    AGENTS_PLATFORM = "agents_platform"
    GEMINI_API = "gemini_api"
    LOCAL_ENDPOINT = "local_endpoint"


class AgentsPlatformConfig(BaseModel):
    """Google Cloud Agents Platform (Vertex AI) project and endpoint configuration."""

    enabled: bool = True
    enterprise: bool = True
    project_id: str = ""
    project_number: str = ""
    region: str = "Global"
    quota_project_id: str | None = None
    anthropic_region: str = "global"
    api_version: str | None = None

    @property
    def normalized_location(self) -> str:
        """Normalize GCP region/location string (e.g. 'Global' -> 'global')."""
        cleaned = self.region.strip().lower()
        return cleaned or "global"

    @property
    def normalized_anthropic_region(self) -> str:
        """Normalize Vertex AI Anthropic region string."""
        cleaned = self.anthropic_region.strip().lower()
        return cleaned or "global"


class GeminiApiConfig(BaseModel):
    """Google AI Studio / Gemini Developer API configuration."""

    api_key_env: str = "GOOGLE_API_KEY"


class LocalEndpointConfig(BaseModel):
    """OpenAI-compatible local LLM & embedding endpoint (Ollama / vLLM / LM Studio / TEI)."""

    enabled: bool = False
    base_url: str = "http://127.0.0.1:11434/v1"
    api_key_env: str = "LOCAL_LLM_API_KEY"
    model: str | None = None
    embedding_model: str | None = None


class PromptGuardProviderType(str, Enum):
    """Supported prompt and response sanitization backends."""

    GOOGLE_MODEL_ARMOR = "google_model_armor"
    OPENAI_COMPATIBLE_GUARD = "openai_compatible_guard"
    HTTP_WEBHOOK_GUARD = "http_webhook_guard"
    LOCAL_HEURISTIC = "local_heuristic"


class DecisionProviderType(str, Enum):
    """Supported typed decision / classification backends (Passes 1, 2, and 3)."""

    VERTEX_DECISIONS = "vertex_decisions"
    OPENAI_COMPATIBLE_DECISION = "openai_compatible_decision"
    HTTP_WEBHOOK_DECISION = "http_webhook_decision"
    DISABLED = "disabled"


class VertexDecisionsConfig(BaseModel):
    """Google Cloud Agents Platform / Vertex AI Decisions API configuration."""

    location: str = "global"
    model: str = ""
    timeout_seconds: float = 20.0


class OpenAICompatibleDecisionConfig(BaseModel):
    """OpenAI-compatible structured JSON decision classifier (Ollama / vLLM / LM Studio / etc.)."""

    base_url: str = "http://127.0.0.1:11434/v1"
    api_key_env: str = "DECISION_API_KEY"
    model: str = ""
    timeout_seconds: float = 30.0


class HttpWebhookDecisionConfig(BaseModel):
    """Custom HTTP JSON decision, NLI, or Cross-Encoder webhook configuration."""

    url: str = ""
    api_key_env: str = "DECISION_WEBHOOK_KEY"
    auth_header: str = "Authorization"
    auth_scheme: str = "Bearer"
    timeout_seconds: float = 20.0


class DecisionConfig(BaseModel):
    """Pluggable decision / classification provider configuration."""

    enabled: bool = True
    provider: DecisionProviderType = DecisionProviderType.VERTEX_DECISIONS
    tau_rr: float = Field(default=0.50, ge=0.0, le=1.0)
    tau_margin: float = Field(default=0.0, ge=0.0, le=0.5)
    vertex_decisions: VertexDecisionsConfig = Field(default_factory=VertexDecisionsConfig)
    openai_compatible: OpenAICompatibleDecisionConfig = Field(
        default_factory=OpenAICompatibleDecisionConfig
    )
    http_webhook: HttpWebhookDecisionConfig = Field(default_factory=HttpWebhookDecisionConfig)

    @field_validator("provider", mode="before")
    @classmethod
    def _normalize_decision_provider(cls, value: Any) -> Any:
        if isinstance(value, str):
            norm = value.strip().lower().replace("-", "_")
            if norm in (
                "vertex",
                "vertex_decisions",
                "gemini_decisions",
                "decisions_api",
                "agents_platform",
            ):
                return DecisionProviderType.VERTEX_DECISIONS.value
            if norm in (
                "openai",
                "openai_compatible",
                "openai_compatible_decision",
                "local",
                "ollama",
                "vllm",
            ):
                return DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value
            if norm in (
                "webhook",
                "http_webhook",
                "http_webhook_decision",
                "cross_encoder",
                "nli_http",
            ):
                return DecisionProviderType.HTTP_WEBHOOK_DECISION.value
            if norm in ("disabled", "none", "off"):
                return DecisionProviderType.DISABLED.value
        return value


class GoogleModelArmorConfig(BaseModel):
    """Google Cloud Model Armor REST API configuration."""

    project_id: str = ""
    quota_project_id: str | None = None
    location: str = "us-central1"
    prompt_template_id: str = ""
    response_template_id: str = ""
    api_endpoint: str | None = None
    timeout_seconds: float = 10.0
    block_on_sdp: bool = False

    @property
    def resolved_api_endpoint(self) -> str:
        """Return explicit API endpoint or regional/global Model Armor endpoint."""
        if self.api_endpoint and self.api_endpoint.strip():
            return self.api_endpoint.strip()
        loc = self.location.strip().lower() or "us-central1"
        if loc == "global":
            return "modelarmor.googleapis.com"
        return f"modelarmor.{loc}.rep.googleapis.com"


class OpenAICompatibleGuardConfig(BaseModel):
    """Configuration for OpenAI-compatible moderation or classifier guards (Llama Guard, ShieldGemma, etc.)."""

    mode: Literal["chat_classifier", "moderations"] = "chat_classifier"
    base_url: str = "http://127.0.0.1:11434/v1"
    api_key_env: str = "PROMPT_GUARD_API_KEY"
    model: str = "llama-guard3:8b"
    timeout_seconds: float = 10.0


class HttpWebhookGuardConfig(BaseModel):
    """Configuration for Lakera Guard or generic HTTP JSON security webhooks."""

    url: str = ""
    api_key_env: str = "PROMPT_GUARD_WEBHOOK_KEY"
    auth_header: str = "Authorization"
    auth_scheme: str = "Bearer"
    timeout_seconds: float = 10.0


class PromptGuardConfig(BaseModel):
    """Pluggable prompt & response security screening configuration."""

    enabled: bool = True
    provider: PromptGuardProviderType = PromptGuardProviderType.GOOGLE_MODEL_ARMOR
    cache_path: str = ".okf_cache/prompt_guard.sqlite"
    fallback_to_heuristic: bool = True
    fail_closed_on_error: bool = False
    screen_untrusted_context: bool = True
    screen_model_responses: bool = True
    google_model_armor: GoogleModelArmorConfig = Field(default_factory=GoogleModelArmorConfig)
    openai_compatible: OpenAICompatibleGuardConfig = Field(
        default_factory=OpenAICompatibleGuardConfig
    )
    http_webhook: HttpWebhookGuardConfig = Field(default_factory=HttpWebhookGuardConfig)

    @field_validator("provider", mode="before")
    @classmethod
    def _normalize_prompt_guard_provider(cls, value: Any) -> Any:
        if isinstance(value, str):
            norm = value.strip().lower().replace("-", "_")
            if norm in ("model_armor", "google_model_armor", "gcp_model_armor"):
                return PromptGuardProviderType.GOOGLE_MODEL_ARMOR.value
            if norm in (
                "llama_guard",
                "shieldgemma",
                "openai_moderation",
                "openai_compatible",
                "openai_compatible_guard",
            ):
                return PromptGuardProviderType.OPENAI_COMPATIBLE_GUARD.value
            if norm in (
                "lakera",
                "lakera_guard",
                "webhook",
                "http_webhook",
                "http_webhook_guard",
            ):
                return PromptGuardProviderType.HTTP_WEBHOOK_GUARD.value
            if norm in ("heuristic", "local_heuristic", "regex", "local"):
                return PromptGuardProviderType.LOCAL_HEURISTIC.value
        return value

    @property
    def resolved_cache_path(self) -> Path:
        raw = Path(self.cache_path)
        return raw if raw.is_absolute() else (PROJECT_ROOT / raw)


class BigQueryEvalConfig(BaseModel):
    """Declarative configuration for read-only public BigQuery evaluation (Suite 1-BQ)."""

    enabled: bool = False
    project_id: str = ""
    quota_project_id: str | None = None
    location: str = "US"
    allowed_project_prefixes: list[str] = Field(
        default_factory=lambda: ["bigquery-public-data."]
    )
    maximum_bytes_billed: int = Field(default=1_000_000_000, ge=1)
    timeout_seconds: float = Field(default=30.0, gt=0.0)
    use_query_cache: bool = False
    result_cache_path: str = ".okf_cache/bigquery_eval.sqlite"

    @property
    def resolved_cache_path(self) -> Path:
        raw = Path(self.result_cache_path)
        return raw if raw.is_absolute() else (PROJECT_ROOT / raw)


class LlmRuntimeConfig(BaseModel):
    """Top-level multi-model & multi-embedding runtime configuration (loaded from YAML)."""

    default_mode: LlmExecutionMode = LlmExecutionMode.LIVE
    live_provider: LiveLlmProvider = LiveLlmProvider.AGENTS_PLATFORM
    model: str = ""
    architect_model: str | None = None
    reranker_model: str | None = None
    synthesis_model: str | None = None
    judge_model: str | None = None
    synthesis_thinking_budget: int | None = None
    synthesis_thinking_level: str | None = None
    decision_model: str | None = None
    decisions_enabled: bool = True
    decisions_location: str = "global"
    decisions_tau_rr: float = Field(default=0.50, ge=0.0, le=1.0)
    decisions_tau_margin: float = Field(default=0.0, ge=0.0, le=0.5)
    decision: DecisionConfig = Field(default_factory=DecisionConfig)
    available_models: list[str] = Field(default_factory=list)
    embedding_model: str = ""
    available_embedding_models: list[str] = Field(default_factory=list)
    embedding_dimensions: int = 384
    embedding_cache_path: str = ".okf_cache/embeddings.sqlite"
    agents_platform: AgentsPlatformConfig = Field(default_factory=AgentsPlatformConfig)
    gemini_api: GeminiApiConfig = Field(default_factory=GeminiApiConfig)
    local_endpoint: LocalEndpointConfig = Field(default_factory=LocalEndpointConfig)
    prompt_guard: PromptGuardConfig = Field(default_factory=PromptGuardConfig)
    bigquery: BigQueryEvalConfig = Field(default_factory=BigQueryEvalConfig)

    @field_validator("live_provider", mode="before")
    @classmethod
    def _normalize_provider_alias(cls, value: Any) -> Any:
        if isinstance(value, str):
            norm = value.strip().lower().replace("-", "_")
            if norm in ("vertex_ai", "vertexai", "vertex", "agents_platform", "agent_platform"):
                return LiveLlmProvider.AGENTS_PLATFORM.value
            if norm in ("gemini_api", "ai_studio", "aistudio"):
                return LiveLlmProvider.GEMINI_API.value
            if norm in ("local", "local_endpoint", "ollama", "vllm", "openai_compatible"):
                return LiveLlmProvider.LOCAL_ENDPOINT.value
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

    @property
    def resolved_architect_model(self) -> str:
        cand = (self.architect_model or "").strip()
        return cand or self.model

    @property
    def resolved_reranker_model(self) -> str:
        cand = (self.reranker_model or "").strip()
        return cand or self.resolved_architect_model

    @property
    def resolved_synthesis_model(self) -> str:
        cand = (self.synthesis_model or "").strip()
        return cand or self.resolved_architect_model

    @property
    def resolved_judge_model(self) -> str:
        cand = (self.judge_model or "").strip()
        return cand or self.model

    @property
    def resolved_bigquery_project_id(self) -> str:
        cand = (self.bigquery.project_id or "").strip()
        return cand or self.agents_platform.project_id.strip()

    @property
    def resolved_bigquery_quota_project_id(self) -> str | None:
        cand = (self.bigquery.quota_project_id or "").strip()
        if cand:
            return cand
        return (
            (self.agents_platform.quota_project_id or "").strip()
            or self.resolved_bigquery_project_id
            or None
        )

    @property
    def resolved_decision_enabled(self) -> bool:
        return bool(
            self.decisions_enabled
            and self.decision.enabled
            and self.decision.provider != DecisionProviderType.DISABLED
        )

    @property
    def resolved_decision_provider(self) -> str:
        if not self.resolved_decision_enabled:
            return DecisionProviderType.DISABLED.value
        return self.decision.provider.value

    @property
    def resolved_decision_model(self) -> str:
        prov = self.decision.provider
        if prov == DecisionProviderType.VERTEX_DECISIONS:
            cand = (self.decision.vertex_decisions.model or "").strip()
            if cand:
                return cand
        elif prov == DecisionProviderType.OPENAI_COMPATIBLE_DECISION:
            cand = (self.decision.openai_compatible.model or "").strip()
            if cand:
                return cand
        return (self.decision_model or "").strip()

    @property
    def resolved_decisions_location(self) -> str:
        legacy = (self.decisions_location or "").strip().lower()
        nested = (self.decision.vertex_decisions.location or "").strip().lower()
        if legacy and legacy != "global" and (not nested or nested == "global"):
            return legacy
        return nested or legacy or "global"

    @property
    def resolved_decisions_tau_rr(self) -> float:
        if self.decisions_tau_rr != 0.50:
            return self.decisions_tau_rr
        return self.decision.tau_rr

    @property
    def resolved_decisions_tau_margin(self) -> float:
        if self.decisions_tau_margin != 0.0:
            return self.decisions_tau_margin
        return self.decision.tau_margin

    @property
    def is_decision_provider_active(self) -> bool:
        if not self.resolved_decision_enabled:
            return False
        prov = self.decision.provider
        if prov == DecisionProviderType.VERTEX_DECISIONS:
            # Keep returning True whenever a model is configured so monkeypatched unit tests trigger Pass 1/2/3.
            return bool(self.resolved_decision_model)
        if prov == DecisionProviderType.OPENAI_COMPATIBLE_DECISION:
            return bool(
                self.decision.openai_compatible.base_url.strip()
                and (
                    self.decision.openai_compatible.model.strip()
                    or self.resolved_decision_model
                )
            )
        if prov == DecisionProviderType.HTTP_WEBHOOK_DECISION:
            return bool(self.decision.http_webhook.url.strip())
        return False

    @property
    def resolved_embedding_cache_path(self) -> Path:
        raw = Path(self.embedding_cache_path)
        return raw if raw.is_absolute() else (PROJECT_ROOT / raw)


class RepositoryKeyConfig(BaseModel):
    """Declarative signing key specification loaded from ``config/okf_gov.yaml``."""

    key_id: str
    algorithm: str = "Ed25519"
    role_scope: str = "Tier B Steward"
    public_key: str | None = None
    valid_from: str | None = None
    revoked_at: str | None = None


class GitPublishingConfig(BaseModel):
    """Server-side bot & hybrid Git Pull Request publishing configuration."""

    enabled: bool = False
    provider: Literal["github", "gitlab"] = "github"
    api_base_url: str = "https://api.github.com"
    repository: str = ""
    base_branch: str = "main"
    repo_subpath: str = ""
    branch_prefix: str = "okf-kb/"
    token_env_var: str = "OKF_GOV_GIT_TOKEN"
    bot_committer_name: str = "OKF-Gov Governance Bot"
    bot_committer_email: str = "okf-gov-bot@noreply.local"
    allow_user_token_override: bool = True
    pr_labels: list[str] = Field(default_factory=lambda: ["okf-gov", "kb-update"])
    pr_reviewers: list[str] = Field(default_factory=list)

    def resolve_token(self, user_token: str | None = None) -> tuple[str | None, str]:
        """Resolve Git API token without ever persisting secrets; returns ``(token, auth_mode)``."""
        if self.allow_user_token_override and user_token and user_token.strip():
            return user_token.strip(), "user_token"
        env_name = (self.token_env_var or "OKF_GOV_GIT_TOKEN").strip()
        env_val = os.environ.get(env_name, "").strip()
        if env_val:
            return env_val, "service_bot"
        return None, "none"


class PublishingConfig(BaseModel):
    """Local disk persistence and Git Pull Request publishing settings."""

    persist_to_disk: bool = False
    target_repo_dir: str = "artifacts/okf_wiki_repo"
    git: GitPublishingConfig = Field(default_factory=GitPublishingConfig)

    @property
    def resolved_target_repo_dir(self) -> Path:
        p = Path(self.target_repo_dir or "artifacts/okf_wiki_repo")
        return p if p.is_absolute() else (PROJECT_ROOT / p)


class QueryAuditConfig(BaseModel):
    """Optional tamper-evident read-side query audit log configuration (disabled by default)."""

    enabled: bool = False
    audit_path: str = ".okf/query_audit.jsonl"
    signing_mode: Literal["ed25519", "hmac_sha256", "hash_only"] = "ed25519"
    hmac_secret_env: str = "OKF_GOV_QUERY_AUDIT_HMAC_KEY"


class OkfRepositoryConfig(BaseModel):
    """Organization-level OKF-Gov governance configuration (domain, steward, keys, TTL, profile)."""

    okf_version: str = "0.3"
    bundle_title: str = ""
    bundle_description: str = ""
    bundle_license: str = ""
    canonical_domain: str = "local.okf"
    steward_id: str = ""
    steward_actor: str = ""
    steward_actor_scheme: Literal["human", "team"] = "human"
    producer_id: str = "okf-gov-ingestion-skill"
    default_stale_after_days: int = 180
    benchmark_profile: str | None = None
    keys: list[RepositoryKeyConfig] = Field(
        default_factory=lambda: [
            RepositoryKeyConfig(
                key_id="key-steward-primary",
                algorithm="Ed25519",
                role_scope="Tier B Steward",
            ),
            RepositoryKeyConfig(
                key_id="key-ci-structural",
                algorithm="Ed25519",
                role_scope="Tier A Structural Maintenance Only",
            ),
        ]
    )
    publishing: PublishingConfig = Field(default_factory=PublishingConfig)
    query_audit: QueryAuditConfig = Field(default_factory=QueryAuditConfig)

    @property
    def effective_steward_id(self) -> str:
        if self.steward_id.strip():
            return self.steward_id.strip()
        dom = self.canonical_domain.strip() or "local.okf"
        return f"steward@{dom}"

    @property
    def effective_steward_actor(self) -> str:
        if self.steward_actor.strip():
            return self.steward_actor.strip()
        from okf_gov.core.models import normalize_actor_id

        return normalize_actor_id(self.effective_steward_id, default_scheme=self.steward_actor_scheme)

    @property
    def resolved_benchmark_profile_path(self) -> Path | None:
        if not self.benchmark_profile:
            return None
        p = Path(self.benchmark_profile)
        return p if p.is_absolute() else (PROJECT_ROOT / p)


def _parse_bool_env(raw: str) -> bool:
    return raw.strip().lower() in ("1", "true", "yes", "on", "live")


def _load_dotenv_file(dotenv_path: Path | None = None) -> None:
    """Load KEY=VALUE entries from a local `.env` file without overriding existing env vars."""
    if os.environ.get("OKF_GOV_DISABLE_DOTENV", "").strip().lower() in ("1", "true", "yes"):
        return
    path = dotenv_path or (PROJECT_ROOT / ".env")
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if not key or not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key):
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        os.environ.setdefault(key, val)


def load_llm_config(config_path: Path | None = None) -> LlmRuntimeConfig:
    """Load LLM & embedding configuration from YAML file and apply environment variable overrides."""
    _load_dotenv_file()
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
            raw_data = _expand_env_vars(loaded)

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

    model_env = os.environ.get("OKF_GOV_LLM_MODEL") or os.environ.get("OKF_GOV_GEMINI_MODEL")
    if model_env:
        cfg.model = model_env.strip()

    emb_model_env = os.environ.get("OKF_GOV_EMBEDDING_MODEL")
    if emb_model_env:
        cfg.embedding_model = emb_model_env.strip()

    project_env = os.environ.get("OKF_GOV_GCP_PROJECT_ID") or os.environ.get("GOOGLE_CLOUD_PROJECT")
    if project_env:
        p_clean = project_env.strip()
        cfg.agents_platform.project_id = p_clean
        cfg.prompt_guard.google_model_armor.project_id = p_clean
        cfg.bigquery.project_id = p_clean
        if not os.environ.get("OKF_GOV_GCP_QUOTA_PROJECT_ID"):
            cfg.agents_platform.quota_project_id = p_clean
            cfg.prompt_guard.google_model_armor.quota_project_id = p_clean
            cfg.bigquery.quota_project_id = p_clean

    quota_env = os.environ.get("OKF_GOV_GCP_QUOTA_PROJECT_ID")
    if quota_env:
        q_clean = quota_env.strip()
        cfg.agents_platform.quota_project_id = q_clean
        cfg.prompt_guard.google_model_armor.quota_project_id = q_clean
        cfg.bigquery.quota_project_id = q_clean

    bq_project_env = os.environ.get("OKF_GOV_BQ_PROJECT_ID")
    if bq_project_env:
        cfg.bigquery.project_id = bq_project_env.strip()

    bq_quota_env = os.environ.get("OKF_GOV_BQ_QUOTA_PROJECT_ID")
    if bq_quota_env:
        cfg.bigquery.quota_project_id = bq_quota_env.strip()

    ma_prompt_tpl_env = os.environ.get("OKF_GOV_MODEL_ARMOR_PROMPT_TEMPLATE")
    if ma_prompt_tpl_env:
        cfg.prompt_guard.google_model_armor.prompt_template_id = ma_prompt_tpl_env.strip()

    ma_resp_tpl_env = os.environ.get("OKF_GOV_MODEL_ARMOR_RESPONSE_TEMPLATE")
    if ma_resp_tpl_env:
        cfg.prompt_guard.google_model_armor.response_template_id = ma_resp_tpl_env.strip()

    project_num_env = os.environ.get("OKF_GOV_GCP_PROJECT_NUMBER")
    if project_num_env:
        cfg.agents_platform.project_number = project_num_env.strip()

    region_env = os.environ.get("OKF_GOV_GCP_REGION") or os.environ.get("GOOGLE_CLOUD_LOCATION")
    if region_env:
        cfg.agents_platform.region = region_env.strip()

    anth_region_env = os.environ.get("OKF_GOV_ANTHROPIC_REGION")
    if anth_region_env:
        cfg.agents_platform.anthropic_region = anth_region_env.strip()

    local_url_env = os.environ.get("OKF_GOV_LOCAL_BASE_URL")
    if local_url_env:
        cfg.local_endpoint.enabled = True
        cfg.local_endpoint.base_url = local_url_env.strip()

    # Keep available_models / available_embedding_models consistent with active model
    if cfg.model and cfg.model not in cfg.available_models:
        cfg.available_models = [cfg.model, *cfg.available_models]
    if cfg.embedding_model and cfg.embedding_model not in cfg.available_embedding_models:
        cfg.available_embedding_models = [cfg.embedding_model, *cfg.available_embedding_models]

    return cfg


def load_repository_config(config_path: Path | None = None) -> OkfRepositoryConfig:
    """Load organization governance & key configuration from ``config/okf_gov.yaml`` + env overrides."""
    _load_dotenv_file()
    env_path = os.environ.get("OKF_GOV_REPO_CONFIG_PATH")
    resolved_path = (
        Path(config_path)
        if config_path is not None
        else (Path(env_path) if env_path else DEFAULT_REPO_CONFIG_PATH)
    )

    raw_data: dict[str, Any] = {}
    if resolved_path.exists():
        loaded = yaml.safe_load(resolved_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            raw_data = _expand_env_vars(loaded)

    cfg = OkfRepositoryConfig.model_validate(raw_data)

    domain_env = os.environ.get("OKF_GOV_CANONICAL_DOMAIN")
    if domain_env and domain_env.strip():
        cfg.canonical_domain = domain_env.strip()

    steward_env = os.environ.get("OKF_GOV_STEWARD_ID")
    if steward_env and steward_env.strip():
        cfg.steward_id = steward_env.strip()

    producer_env = os.environ.get("OKF_GOV_PRODUCER_ID")
    if producer_env and producer_env.strip():
        cfg.producer_id = producer_env.strip()

    profile_env = os.environ.get("OKF_GOV_BENCHMARK_PROFILE")
    if profile_env and profile_env.strip():
        cfg.benchmark_profile = profile_env.strip()

    persist_env = os.environ.get("OKF_GOV_PERSIST_TO_DISK")
    if persist_env is not None:
        cfg.publishing.persist_to_disk = _parse_bool_env(persist_env)

    target_dir_env = os.environ.get("OKF_GOV_TARGET_REPO_DIR")
    if target_dir_env and target_dir_env.strip():
        cfg.publishing.target_repo_dir = target_dir_env.strip()

    git_enabled_env = os.environ.get("OKF_GOV_GIT_ENABLED")
    if git_enabled_env is not None:
        cfg.publishing.git.enabled = _parse_bool_env(git_enabled_env)

    git_provider_env = os.environ.get("OKF_GOV_GIT_PROVIDER")
    if git_provider_env and git_provider_env.strip().lower() in ("github", "gitlab"):
        cfg.publishing.git.provider = git_provider_env.strip().lower()  # type: ignore[assignment]

    git_api_env = os.environ.get("OKF_GOV_GIT_API_BASE_URL")
    if git_api_env and git_api_env.strip():
        cfg.publishing.git.api_base_url = git_api_env.strip().rstrip("/")

    git_repo_env = os.environ.get("OKF_GOV_GIT_REPOSITORY")
    if git_repo_env and git_repo_env.strip():
        cfg.publishing.git.repository = git_repo_env.strip()

    git_branch_env = os.environ.get("OKF_GOV_GIT_BASE_BRANCH")
    if git_branch_env and git_branch_env.strip():
        cfg.publishing.git.base_branch = git_branch_env.strip()

    git_subpath_env = os.environ.get("OKF_GOV_GIT_SUBPATH")
    if git_subpath_env is not None:
        cfg.publishing.git.repo_subpath = git_subpath_env.strip().strip("/")

    return cfg
