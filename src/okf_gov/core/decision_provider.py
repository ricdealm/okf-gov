"""Pluggable typed decision / classification provider subsystem (Passes 1, 2, and 3).

Decouples OKF-Gov's zero-lexical-hardcoding query intent classification, directory routing,
calibrated Stage 3 rubric scoring / NLI refutation, and open-text auxiliary disentanglement
from any single vendor API.

Built-in providers:
- ``vertex_decisions``: Google Cloud Agents Platform / Vertex AI Decisions API (0 output tokens).
- ``openai_compatible_decision``: OpenAI-compatible ``/chat/completions`` JSON classifier
  (Ollama, vLLM, LM Studio, or hosted OpenAI-compatible endpoints).
- ``http_webhook_decision``: Generic HTTP JSON endpoint (custom Cross-Encoder / NLI microservice).
- ``disabled``: Raises cleanly so callers fall back to ``CandidateReranker`` chain.

Custom Python plugins can be registered via ``register_decision_provider()``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from abc import ABC, abstractmethod
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import google.auth
from google.auth.transport.requests import Request as GoogleAuthRequest
import httpx

from okf_gov.core.config import (
    DecisionProviderType,
    HttpWebhookDecisionConfig,
    LlmRuntimeConfig,
    OpenAICompatibleDecisionConfig,
    VertexDecisionsConfig,
    load_llm_config,
)

_PROVIDER_DESCRIPTIONS: dict[str, str] = {
    DecisionProviderType.VERTEX_DECISIONS.value: "Vertex AI / Gemini Decisions API",
    DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value: (
        "OpenAI-Compatible JSON Decision Classifier (Ollama / vLLM / Hosted)"
    ),
    DecisionProviderType.HTTP_WEBHOOK_DECISION.value: (
        "HTTP Decision / Cross-Encoder Webhook (Custom REST)"
    ),
    DecisionProviderType.DISABLED.value: "Disabled (Fallback Reranker Only)",
}

_CUSTOM_REGISTRY_LOCK = threading.Lock()
_CUSTOM_DECISION_FACTORIES: dict[
    str, tuple[str, Callable[[LlmRuntimeConfig], DecisionProvider]]
] = {}

_DECISIONS_LOCK = threading.RLock()
_DECISIONS_CACHE: OrderedDict[tuple[str, str, str], dict[str, Any]] = OrderedDict()
_DECISIONS_CACHE_MAX = 512
_DECISIONS_CREDS_CACHE: dict[str, Any] = {"creds": None, "quota_project": None}

# Persistent HTTP/1.1 Keep-Alive client (no http2=True since h2 is not a required dependency).
_DECISIONS_HTTP_CLIENT = httpx.Client(
    limits=httpx.Limits(max_keepalive_connections=16, max_connections=32),
    timeout=30.0,
)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def clear_decision_cache() -> None:
    """Clear the in-memory LRU decision cache (useful in unit tests)."""
    with _DECISIONS_LOCK:
        _DECISIONS_CACHE.clear()


def _clamp_unit(value: Any, default: float = 0.0) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, num))


def _clamp_range(value: Any, low: float, high: float, default: float = 0.0) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, num))


def _normalize_decision_answers(
    raw_answers: dict[str, Any],
    questions: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Normalize provider-specific answers into OKF-Gov's canonical noul/choice/score schema."""
    normalized: dict[str, dict[str, Any]] = {}
    for qid, qspec in questions.items():
        qtype = str(qspec.get("type") or "noul").strip().lower()
        raw = raw_answers.get(qid)
        if qtype == "noul":
            if isinstance(raw, dict):
                prob = _clamp_unit(raw.get("noul", raw.get("probability", raw.get("score", 0.0))))
                conf = _clamp_unit(raw.get("confidence", max(prob, 1.0 - prob)), default=max(prob, 1.0 - prob))
            else:
                prob = _clamp_unit(raw, default=0.0)
                conf = max(prob, 1.0 - prob)
            normalized[qid] = {
                "type": "noul",
                "noul": round(prob, 4),
                "confidence": round(conf, 4),
            }
        elif qtype == "choice":
            criteria = qspec.get("criteria")
            allowed = list(criteria.keys()) if isinstance(criteria, dict) else []
            default_choice = allowed[0] if allowed else ""
            if isinstance(raw, dict):
                choice_val = str(raw.get("choice", raw.get("label", default_choice)) or "").strip()
                conf = _clamp_unit(raw.get("confidence", raw.get("probability", 0.0)), default=0.0)
            else:
                choice_val = str(raw or "").strip()
                conf = 0.5 if choice_val else 0.0
            if allowed and choice_val not in allowed:
                lowered = {k.lower(): k for k in allowed}
                choice_val = lowered.get(choice_val.lower(), default_choice)
            normalized[qid] = {
                "type": "choice",
                "choice": choice_val,
                "confidence": round(conf, 4),
            }
        elif qtype == "score":
            criteria = qspec.get("criteria")
            max_level = float(max(1, len(criteria) - 1)) if isinstance(criteria, list) and criteria else 3.0
            if isinstance(raw, dict):
                score_val = _clamp_range(raw.get("score", raw.get("value", 0.0)), 0.0, max_level)
            else:
                score_val = _clamp_range(raw, 0.0, max_level)
            normalized[qid] = {
                "type": "score",
                "score": round(score_val, 4),
            }
        else:
            normalized[qid] = raw if isinstance(raw, dict) else {"value": raw}
    return normalized


def _strip_json_fences(raw_text: str) -> str:
    cleaned = (raw_text or "").strip()
    m = _CODE_FENCE_RE.match(cleaned)
    if m:
        return m.group(1).strip()
    return cleaned


def _decisions_endpoint_url(project_id: str, location: str) -> str:
    loc = (location or "global").strip().lower()
    if loc == "us":
        return f"https://aiplatform.us.rep.googleapis.com/v1beta1/projects/{project_id}/locations/us/decisions"
    if loc == "eu":
        return f"https://aiplatform.eu.rep.googleapis.com/v1beta1/projects/{project_id}/locations/eu/decisions"
    return f"https://aiplatform.googleapis.com/v1beta1/projects/{project_id}/locations/global/decisions"


def _get_decisions_bearer_token(quota_project: str | None) -> str:
    with _DECISIONS_LOCK:
        creds = _DECISIONS_CREDS_CACHE.get("creds")
        cached_qp = _DECISIONS_CREDS_CACHE.get("quota_project")
        if creds is None or cached_qp != quota_project:
            creds, _ = google.auth.default(quota_project_id=quota_project or None)
            _DECISIONS_CREDS_CACHE["creds"] = creds
            _DECISIONS_CREDS_CACHE["quota_project"] = quota_project
        if not getattr(creds, "valid", False) or not getattr(creds, "token", None):
            creds.refresh(GoogleAuthRequest())
        return str(creds.token)


def _sanitized_host_label(url: str) -> str:
    parsed = urlparse((url or "").strip())
    if parsed.netloc:
        return f"{parsed.scheme or 'https'}://{parsed.netloc}{parsed.path}"
    return (url or "unconfigured").strip()


class DecisionProvider(ABC):
    """Abstract contract implemented by all typed decision / classification backends."""

    provider_id: str
    provider_label: str
    short_label: str

    @property
    @abstractmethod
    def target_description(self) -> str:
        """Sanitized identifier of the active model or endpoint (never contains secrets)."""

    @abstractmethod
    def evaluate(
        self,
        input_text: str,
        questions: dict[str, dict[str, Any]],
        *,
        model_name: str | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        """Evaluate typed ``noul`` / ``choice`` / ``score`` questions over ``input_text``."""


class VertexDecisionsProvider(DecisionProvider):
    """Google Cloud Agents Platform / Vertex AI Decisions API provider (0 output tokens)."""

    provider_id = DecisionProviderType.VERTEX_DECISIONS.value
    provider_label = "Vertex AI / Gemini Decisions API"
    short_label = "Vertex Decisions"

    def __init__(
        self,
        cfg: VertexDecisionsConfig,
        *,
        project_id: str,
        quota_project_id: str | None,
        agents_platform_enabled: bool,
        fallback_model: str = "",
        fallback_location: str = "global",
    ) -> None:
        self._cfg = cfg
        self._project_id = (project_id or "").strip()
        self._quota_project_id = (quota_project_id or self._project_id).strip() or None
        self._ap_enabled = agents_platform_enabled
        self._model = (cfg.model or fallback_model or "").strip()
        cfg_loc = (cfg.location or "").strip().lower()
        fb_loc = (fallback_location or "").strip().lower()
        if fb_loc and fb_loc != "global" and (not cfg_loc or cfg_loc == "global"):
            self._location = fb_loc
        else:
            self._location = cfg_loc or fb_loc or "global"

    @property
    def target_description(self) -> str:
        return f"{self._model or 'unconfigured'}@{self._location}"

    def evaluate(
        self,
        input_text: str,
        questions: dict[str, dict[str, Any]],
        *,
        model_name: str | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        target_model = (model_name or self._model).strip()
        if not target_model:
            raise RuntimeError("No decision_model configured for vertex_decisions.")
        if not self._ap_enabled or not self._project_id:
            raise RuntimeError("vertex_decisions requires agents_platform.enabled and project_id.")
        timeout = float(timeout_seconds if timeout_seconds is not None else self._cfg.timeout_seconds)
        url = _decisions_endpoint_url(self._project_id, self._location)
        payload = {
            "model": target_model,
            "input": input_text,
            "questions": questions,
        }
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                token = _get_decisions_bearer_token(self._quota_project_id)
                headers = {
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                }
                if self._quota_project_id:
                    headers["X-Goog-User-Project"] = self._quota_project_id
                resp = _DECISIONS_HTTP_CLIENT.post(
                    url, headers=headers, json=payload, timeout=timeout
                )
                if resp.status_code == 401:
                    with _DECISIONS_LOCK:
                        _DECISIONS_CREDS_CACHE["creds"] = None
                    if attempt < 2:
                        continue
                elif resp.status_code == 403:
                    with _DECISIONS_LOCK:
                        _DECISIONS_CREDS_CACHE["creds"] = None
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                    time.sleep(0.6 * (attempt + 1))
                    continue
                resp.raise_for_status()
                data = resp.json()
                if not isinstance(data, dict) or not isinstance(data.get("answers"), dict):
                    raise RuntimeError("Vertex Decisions API returned an unexpected response payload.")
                return {
                    "answers": _normalize_decision_answers(data["answers"], questions),
                    "usage": data.get("usage") or {"total_output_tokens": 0},
                    "provider": self.provider_id,
                    "target": f"{target_model}@{self._location}",
                }
            except Exception as exc:
                last_exc = exc
                if attempt < 2 and isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
                    time.sleep(0.6 * (attempt + 1))
                    continue
                break
        assert last_exc is not None
        raise last_exc


class OpenAICompatibleDecisionProvider(DecisionProvider):
    """Structured-JSON decision classifier for any OpenAI-compatible ``/chat/completions`` endpoint."""

    provider_id = DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value
    provider_label = "OpenAI-Compatible JSON Decision Classifier"
    short_label = "OpenAI-Compat Decision"

    def __init__(self, cfg: OpenAICompatibleDecisionConfig, *, fallback_model: str = "") -> None:
        self._cfg = cfg
        self._base_url = (cfg.base_url or "").rstrip("/")
        self._model = (cfg.model or fallback_model or "").strip()

    @property
    def target_description(self) -> str:
        host = _sanitized_host_label(self._base_url) if self._base_url else "unconfigured"
        return f"{self._model or 'unconfigured'}@{host}"

    def evaluate(
        self,
        input_text: str,
        questions: dict[str, dict[str, Any]],
        *,
        model_name: str | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        target_model = (model_name or self._model).strip()
        if not self._base_url:
            raise RuntimeError("openai_compatible_decision requires base_url.")
        if not target_model:
            raise RuntimeError("openai_compatible_decision requires model.")
        timeout = float(timeout_seconds if timeout_seconds is not None else self._cfg.timeout_seconds)
        api_key = os.environ.get(self._cfg.api_key_env, "").strip()
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        system_prompt = (
            "You are a deterministic structured classifier. Return ONLY a single valid JSON object "
            "whose top-level keys exactly match every question ID in QUESTIONS. "
            "Formatting rules per question type:\n"
            '- "noul": {"noul": <float in 0.0..1.0>}\n'
            '- "choice": {"choice": "<one exact key from criteria>", "confidence": <float in 0.0..1.0>}\n'
            '- "score": {"score": <float in 0.0..(len(criteria)-1)>}\n'
            "Do not add prose, explanations, or markdown outside the JSON object."
        )
        user_prompt = (
            f"INPUT:\n{input_text}\n\n"
            f"QUESTIONS:\n{json.dumps(questions, ensure_ascii=False)}"
        )
        payload = {
            "model": target_model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        url = f"{self._base_url}/chat/completions"
        resp = _DECISIONS_HTTP_CLIENT.post(url, headers=headers, json=payload, timeout=timeout)
        resp.raise_for_status()
        body = resp.json()
        content = (
            body.get("choices", [{}])[0].get("message", {}).get("content", "")
            if isinstance(body, dict)
            else ""
        )
        parsed = json.loads(_strip_json_fences(str(content)))
        if not isinstance(parsed, dict):
            raise RuntimeError("OpenAI-compatible decision endpoint did not return a JSON object.")
        raw_answers = parsed.get("answers") if isinstance(parsed.get("answers"), dict) else parsed
        usage = body.get("usage") if isinstance(body, dict) else {}
        out_tokens = int((usage or {}).get("completion_tokens", 0) or 0)
        return {
            "answers": _normalize_decision_answers(raw_answers, questions),
            "usage": {"total_output_tokens": out_tokens},
            "provider": self.provider_id,
            "target": f"{target_model}@{_sanitized_host_label(self._base_url)}",
        }


class HttpWebhookDecisionProvider(DecisionProvider):
    """Generic HTTP JSON webhook for external Cross-Encoders, NLI services, or policy classifiers."""

    provider_id = DecisionProviderType.HTTP_WEBHOOK_DECISION.value
    provider_label = "HTTP Decision / Cross-Encoder Webhook"
    short_label = "HTTP Decision Webhook"

    def __init__(self, cfg: HttpWebhookDecisionConfig, *, default_model: str = "") -> None:
        self._cfg = cfg
        self._url = (cfg.url or "").strip()
        self._default_model = (default_model or "").strip()

    @property
    def target_description(self) -> str:
        return _sanitized_host_label(self._url)

    def evaluate(
        self,
        input_text: str,
        questions: dict[str, dict[str, Any]],
        *,
        model_name: str | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        if not self._url:
            raise RuntimeError("http_webhook_decision requires decision.http_webhook.url.")
        timeout = float(timeout_seconds if timeout_seconds is not None else self._cfg.timeout_seconds)
        headers: dict[str, str] = {"Content-Type": "application/json"}
        api_key = os.environ.get(self._cfg.api_key_env, "").strip()
        if api_key:
            scheme = (self._cfg.auth_scheme or "").strip()
            headers[self._cfg.auth_header] = f"{scheme} {api_key}".strip() if scheme else api_key
        target_model = (model_name or self._default_model).strip()
        payload = {
            "model": target_model,
            "input": input_text,
            "questions": questions,
        }
        resp = _DECISIONS_HTTP_CLIENT.post(self._url, headers=headers, json=payload, timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
        if not isinstance(data, dict):
            raise RuntimeError("HTTP decision webhook returned a non-object JSON payload.")
        raw_answers = data.get("answers") if isinstance(data.get("answers"), dict) else data
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {"total_output_tokens": 0}
        return {
            "answers": _normalize_decision_answers(raw_answers, questions),
            "usage": usage,
            "provider": self.provider_id,
            "target": self.target_description,
        }


class DisabledDecisionProvider(DecisionProvider):
    """Sentinel provider that raises cleanly so callers invoke fallback rerankers."""

    provider_id = DecisionProviderType.DISABLED.value
    provider_label = "Decision Provider Disabled (Fallback Reranker)"
    short_label = "Disabled"

    @property
    def target_description(self) -> str:
        return "disabled"

    def evaluate(
        self,
        input_text: str,
        questions: dict[str, dict[str, Any]],
        *,
        model_name: str | None = None,
        timeout_seconds: float | None = None,
    ) -> dict[str, Any]:
        raise RuntimeError("Decision provider is disabled in llm_config.yaml.")


def register_decision_provider(
    provider_id: str,
    factory: Callable[[LlmRuntimeConfig], DecisionProvider],
    *,
    description: str = "",
) -> None:
    """Register a custom ``DecisionProvider`` factory for hot-swapping via config or override."""
    norm = provider_id.strip().lower().replace("-", "_")
    if not norm:
        raise ValueError("provider_id cannot be empty.")
    with _CUSTOM_REGISTRY_LOCK:
        _CUSTOM_DECISION_FACTORIES[norm] = (description or f"Custom ({norm})", factory)


def unregister_decision_provider(provider_id: str) -> None:
    """Remove a previously registered custom ``DecisionProvider``."""
    norm = provider_id.strip().lower().replace("-", "_")
    with _CUSTOM_REGISTRY_LOCK:
        _CUSTOM_DECISION_FACTORIES.pop(norm, None)


def list_registered_decision_providers() -> list[dict[str, str]]:
    """Return built-in and custom registered decision providers."""
    items = [
        {"id": pid, "label": desc, "kind": "builtin"}
        for pid, desc in _PROVIDER_DESCRIPTIONS.items()
    ]
    with _CUSTOM_REGISTRY_LOCK:
        for pid, (desc, _) in sorted(_CUSTOM_DECISION_FACTORIES.items()):
            items.append({"id": pid, "label": desc, "kind": "custom"})
    return items


def _build_decision_provider_from_id(provider_id: str, cfg: LlmRuntimeConfig) -> DecisionProvider:
    norm = provider_id.strip().lower().replace("-", "_")
    with _CUSTOM_REGISTRY_LOCK:
        if norm in _CUSTOM_DECISION_FACTORIES:
            return _CUSTOM_DECISION_FACTORIES[norm][1](cfg)

    alias_map = {
        "vertex": DecisionProviderType.VERTEX_DECISIONS.value,
        "vertex_decisions": DecisionProviderType.VERTEX_DECISIONS.value,
        "gemini_decisions": DecisionProviderType.VERTEX_DECISIONS.value,
        "decisions_api": DecisionProviderType.VERTEX_DECISIONS.value,
        "agents_platform": DecisionProviderType.VERTEX_DECISIONS.value,
        "openai": DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value,
        "openai_compatible": DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value,
        "openai_compatible_decision": DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value,
        "local": DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value,
        "ollama": DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value,
        "vllm": DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value,
        "webhook": DecisionProviderType.HTTP_WEBHOOK_DECISION.value,
        "http_webhook": DecisionProviderType.HTTP_WEBHOOK_DECISION.value,
        "http_webhook_decision": DecisionProviderType.HTTP_WEBHOOK_DECISION.value,
        "cross_encoder": DecisionProviderType.HTTP_WEBHOOK_DECISION.value,
        "nli_http": DecisionProviderType.HTTP_WEBHOOK_DECISION.value,
        "disabled": DecisionProviderType.DISABLED.value,
        "none": DecisionProviderType.DISABLED.value,
        "off": DecisionProviderType.DISABLED.value,
    }
    resolved_id = alias_map.get(norm, norm)
    if resolved_id == DecisionProviderType.VERTEX_DECISIONS.value:
        ap = cfg.agents_platform
        return VertexDecisionsProvider(
            cfg.decision.vertex_decisions,
            project_id=ap.project_id,
            quota_project_id=ap.quota_project_id,
            agents_platform_enabled=ap.enabled,
            fallback_model=(cfg.decision_model or ""),
            fallback_location=cfg.decisions_location,
        )
    if resolved_id == DecisionProviderType.OPENAI_COMPATIBLE_DECISION.value:
        return OpenAICompatibleDecisionProvider(
            cfg.decision.openai_compatible,
            fallback_model=(cfg.decision_model or ""),
        )
    if resolved_id == DecisionProviderType.HTTP_WEBHOOK_DECISION.value:
        return HttpWebhookDecisionProvider(
            cfg.decision.http_webhook,
            default_model=(cfg.decision_model or ""),
        )
    if resolved_id == DecisionProviderType.DISABLED.value:
        return DisabledDecisionProvider()
    raise ValueError(f"Unsupported decision provider: {provider_id!r}")


def resolve_decision_provider(
    *,
    config: LlmRuntimeConfig | None = None,
    config_path: Path | None = None,
    provider_override: str | None = None,
) -> DecisionProvider:
    """Resolve the active ``DecisionProvider`` from config or an explicit override."""
    cfg = config or load_llm_config(config_path=config_path)
    explicit = (provider_override or "").strip()
    if explicit:
        return _build_decision_provider_from_id(explicit, cfg)
    if not cfg.resolved_decision_enabled:
        return DisabledDecisionProvider()
    return _build_decision_provider_from_id(cfg.resolved_decision_provider, cfg)


def evaluate_decisions_via_provider(
    input_text: str,
    questions: dict[str, dict[str, Any]],
    *,
    model_name: str | None = None,
    provider_override: str | None = None,
    config_path: Path | None = None,
    config: LlmRuntimeConfig | None = None,
    timeout_seconds: float | None = None,
) -> dict[str, Any]:
    """Evaluate typed ``noul`` / ``choice`` / ``score`` questions through the active ``DecisionProvider``.

    Applies a thread-safe 512-entry LRU cache keyed by ``(provider_id, target, sha256(input + questions))``.
    """
    if not questions:
        return {"answers": {}, "usage": {"total_output_tokens": 0}}
    provider = resolve_decision_provider(
        config=config,
        config_path=config_path,
        provider_override=provider_override,
    )
    target_key = (model_name or provider.target_description).strip()
    canonical_q = json.dumps(questions, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(f"{input_text}\x00{canonical_q}".encode("utf-8")).hexdigest()
    cache_key = (provider.provider_id, target_key, digest)
    with _DECISIONS_LOCK:
        cached = _DECISIONS_CACHE.get(cache_key)
        if cached is not None:
            _DECISIONS_CACHE.move_to_end(cache_key)
            return cached

    result = provider.evaluate(
        input_text,
        questions,
        model_name=model_name,
        timeout_seconds=timeout_seconds,
    )
    with _DECISIONS_LOCK:
        _DECISIONS_CACHE[cache_key] = result
        _DECISIONS_CACHE.move_to_end(cache_key)
        while len(_DECISIONS_CACHE) > _DECISIONS_CACHE_MAX:
            _DECISIONS_CACHE.popitem(last=False)
    return result
