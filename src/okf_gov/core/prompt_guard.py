"""Pluggable Prompt & Response Guardrail subsystem with Google Cloud Model Armor as primary provider.

Supports hot-swapping between Google Cloud Model Armor, OpenAI-compatible moderation or
classifier endpoints (Llama Guard, ShieldGemma, vLLM, Ollama), HTTP security webhooks
(Lakera Guard or custom REST endpoints), deterministic local heuristics, or custom
Python plugins registered via ``register_prompt_guard_provider``.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import google.auth
import google.auth.transport.requests
import httpx

from okf_gov.core.config import (
    GoogleModelArmorConfig,
    HttpWebhookGuardConfig,
    LlmExecutionMode,
    LlmRuntimeConfig,
    OpenAICompatibleGuardConfig,
    PromptGuardProviderType,
    load_llm_config,
)
from okf_gov.core.security import detect_prompt_injection, is_production_security_profile

GuardDirection = Literal["prompt", "response"]

_MAX_SCREEN_CHARS = 30_000

_PROVIDER_DESCRIPTIONS: dict[str, str] = {
    PromptGuardProviderType.GOOGLE_MODEL_ARMOR.value: "Google Cloud Model Armor",
    PromptGuardProviderType.OPENAI_COMPATIBLE_GUARD.value: "OpenAI-Compatible Guard (Llama Guard / Moderations)",
    PromptGuardProviderType.HTTP_WEBHOOK_GUARD.value: "HTTP Security Webhook (Lakera / Custom REST)",
    PromptGuardProviderType.LOCAL_HEURISTIC.value: "Local Deterministic Heuristic Guard",
}


@dataclass(frozen=True)
class GuardVerdict:
    """Normalized verdict returned by any prompt/response security provider."""

    passed: bool
    direction: GuardDirection
    provider: str
    provider_label: str
    short_label: str
    target: str
    match_state: str
    matched_filters: list[str] = field(default_factory=list)
    informational_filters: list[str] = field(default_factory=list)
    endpoint_called: str = ""
    confidence: str | None = None
    latency_ms: float = 0.0
    cached: bool = False
    fallback_used: bool = False
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize the normalized verdict into a JSON-ready dictionary."""
        return asdict(self)


class PromptGuardProvider(ABC):
    """Abstract interface implemented by all prompt & response guardrail providers."""

    provider_id: str
    provider_label: str
    short_label: str

    @property
    @abstractmethod
    def target_description(self) -> str:
        """Sanitized identifier of the active template, model, or endpoint (never contains secrets)."""

    @abstractmethod
    def screen(self, text: str, *, direction: GuardDirection = "prompt") -> GuardVerdict:
        """Screen a single prompt or model response string and return a normalized ``GuardVerdict``."""

    def screen_batch(
        self, texts: list[str], *, direction: GuardDirection = "prompt"
    ) -> list[GuardVerdict]:
        """Screen a batch of texts concurrently using bounded thread workers."""
        if not texts:
            return []
        if len(texts) == 1:
            return [self.screen(texts[0], direction=direction)]
        workers = min(8, len(texts))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(self.screen, item, direction=direction) for item in texts]
            return [fut.result() for fut in futures]


class PromptGuardCache:
    """Thread-safe persistent SQLite verdict cache keyed by SHA-256 of provider, target, direction, and text."""

    def __init__(self, db_path: Path | None) -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None
        if self._db_path is not None:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
            with self._lock:
                self._conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS prompt_guard_cache (
                        cache_key TEXT PRIMARY KEY,
                        verdict_json TEXT NOT NULL,
                        created_at INTEGER NOT NULL
                    )
                    """
                )
                self._conn.commit()

    @staticmethod
    def build_key(provider_id: str, target: str, direction: str, text: str) -> str:
        raw = f"v2\x00{provider_id}\x00{target}\x00{direction}\x00{text}".encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def get(
        self, provider_id: str, target: str, direction: GuardDirection, text: str
    ) -> GuardVerdict | None:
        if self._conn is None:
            return None
        key = self.build_key(provider_id, target, direction, text)
        with self._lock:
            cur = self._conn.execute(
                "SELECT verdict_json FROM prompt_guard_cache WHERE cache_key = ?",
                (key,),
            )
            row = cur.fetchone()
        if not row:
            return None
        try:
            payload = json.loads(row[0])
            return GuardVerdict(
                passed=bool(payload["passed"]),
                direction=direction,
                provider=str(payload["provider"]),
                provider_label=str(payload["provider_label"]),
                short_label=str(payload["short_label"]),
                target=str(payload["target"]),
                match_state=str(payload["match_state"]),
                matched_filters=list(payload.get("matched_filters", [])),
                informational_filters=list(payload.get("informational_filters", [])),
                endpoint_called=str(payload.get("endpoint_called", "")),
                confidence=payload.get("confidence"),
                latency_ms=0.0,
                cached=True,
                fallback_used=bool(payload.get("fallback_used", False)),
                reason=str(payload.get("reason", "")),
            )
        except Exception:
            return None

    def put(self, verdict: GuardVerdict, text: str) -> None:
        if self._conn is None or verdict.fallback_used:
            return
        key = self.build_key(verdict.provider, verdict.target, verdict.direction, text)
        serialized = json.dumps(
            {
                "passed": verdict.passed,
                "direction": verdict.direction,
                "provider": verdict.provider,
                "provider_label": verdict.provider_label,
                "short_label": verdict.short_label,
                "target": verdict.target,
                "match_state": verdict.match_state,
                "matched_filters": verdict.matched_filters,
                "informational_filters": verdict.informational_filters,
                "endpoint_called": verdict.endpoint_called,
                "confidence": verdict.confidence,
                "fallback_used": verdict.fallback_used,
                "reason": verdict.reason,
            }
        )
        with self._lock:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO prompt_guard_cache (cache_key, verdict_json, created_at)
                VALUES (?, ?, ?)
                """,
                (key, serialized, int(time.time())),
            )
            self._conn.commit()


_CRED_LOCK = threading.Lock()
_CACHED_CREDENTIALS: Any = None


def _get_gcp_access_token() -> str:
    """Resolve an OAuth2 bearer token using env access tokens or cached Google ADC credentials."""
    env_tok = os.environ.get("CLOUDSDK_AUTH_ACCESS_TOKEN", "").strip()
    if env_tok:
        return env_tok
    tok_file = os.environ.get("CLOUDSDK_AUTH_ACCESS_TOKEN_FILE", "").strip()
    if tok_file and Path(tok_file).is_file():
        file_tok = Path(tok_file).read_text(encoding="utf-8").strip()
        if file_tok:
            return file_tok

    global _CACHED_CREDENTIALS
    with _CRED_LOCK:
        if _CACHED_CREDENTIALS is None:
            creds, _ = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"]
            )
            _CACHED_CREDENTIALS = creds
        if not getattr(_CACHED_CREDENTIALS, "valid", False):
            _CACHED_CREDENTIALS.refresh(google.auth.transport.requests.Request())
        token = getattr(_CACHED_CREDENTIALS, "token", "") or ""
    if not token:
        raise RuntimeError("Unable to obtain Google Cloud ADC access token for Model Armor")
    return token


def _extract_model_armor_matches(
    filter_results: dict[str, Any],
    *,
    block_on_sdp: bool = False,
) -> tuple[list[str], list[str], str | None]:
    """Extract security filter hits vs. informational SDP DLP findings from Model Armor."""
    security_matched: list[str] = []
    informational: list[str] = []
    confidences: list[str] = []
    for filter_name, wrapper in filter_results.items():
        if not isinstance(wrapper, dict):
            continue
        for sub_val in wrapper.values():
            if not isinstance(sub_val, dict):
                continue
            is_sdp = filter_name == "sdp" or "inspectResult" in sub_val or "deidentifyResult" in sub_val
            # Standard filter shape: {"matchState": "MATCH_FOUND", "confidenceLevel": "..."}
            if sub_val.get("matchState") == "MATCH_FOUND":
                target_list = security_matched if (not is_sdp or block_on_sdp) else informational
                target_list.append(filter_name)
                if not is_sdp and sub_val.get("confidenceLevel"):
                    confidences.append(str(sub_val["confidenceLevel"]))
            # SDP nested inspectResult / deidentifyResult shapes
            for sdp_key, label in (("inspectResult", "sdp:inspect"), ("deidentifyResult", "sdp:deidentify")):
                sdp_res = sub_val.get(sdp_key)
                if isinstance(sdp_res, dict) and sdp_res.get("matchState") == "MATCH_FOUND":
                    target_list = security_matched if block_on_sdp else informational
                    info_types = [
                        str(it.get("infoType"))
                        for it in (sdp_res.get("infoTypes") or [])
                        if isinstance(it, dict) and it.get("infoType")
                    ]
                    suffix = f"[{','.join(info_types)}]" if info_types else ""
                    target_list.append(f"{label}{suffix}")
            # RAI nested raiFilterTypeResults map
            rai_types = sub_val.get("raiFilterTypeResults")
            if isinstance(rai_types, dict):
                for rai_name, rai_detail in rai_types.items():
                    if isinstance(rai_detail, dict) and rai_detail.get("matchState") == "MATCH_FOUND":
                        security_matched.append(f"{filter_name}:{rai_name}")
                        if rai_detail.get("confidenceLevel"):
                            confidences.append(str(rai_detail["confidenceLevel"]))

    deduped_sec = list(dict.fromkeys(security_matched))
    deduped_info = list(dict.fromkeys(informational))
    confidence_rank = {"HIGH": 3, "MEDIUM_AND_ABOVE": 2, "LOW_AND_ABOVE": 1}
    best_conf = (
        max(confidences, key=lambda c: confidence_rank.get(c.upper(), 0))
        if confidences
        else None
    )
    return deduped_sec, deduped_info, best_conf


class GoogleModelArmorProvider(PromptGuardProvider):
    """Google Cloud Model Armor (:sanitizeUserPrompt & :sanitizeModelResponse)."""

    provider_id = PromptGuardProviderType.GOOGLE_MODEL_ARMOR.value
    provider_label = "Google Cloud Model Armor"
    short_label = "Model Armor"

    def __init__(
        self,
        config: GoogleModelArmorConfig,
        *,
        transport: httpx.BaseTransport | None = None,
        token_provider: Callable[[], str] | None = None,
    ) -> None:
        self._cfg = config
        self._transport = transport
        self._token_provider = token_provider

    def _template_for(self, direction: GuardDirection) -> str:
        if direction == "response":
            return (self._cfg.response_template_id or self._cfg.prompt_template_id).strip()
        return self._cfg.prompt_template_id.strip()

    @property
    def target_description(self) -> str:
        loc = self._cfg.location.strip() or "us-central1"
        tpl = (self._cfg.prompt_template_id or self._cfg.response_template_id or "unconfigured").strip()
        return f"{loc}/{tpl}"

    def screen(self, text: str, *, direction: GuardDirection = "prompt") -> GuardVerdict:
        t0 = time.perf_counter()
        project_id = self._cfg.project_id.strip()
        location = self._cfg.location.strip() or "us-central1"
        template_id = self._template_for(direction)
        if not project_id or not template_id:
            raise RuntimeError(
                "Google Model Armor requires 'project_id' and 'prompt_template_id' in config/llm_config.yaml"
            )

        endpoint = self._cfg.resolved_api_endpoint
        action = "sanitizeModelResponse" if direction == "response" else "sanitizeUserPrompt"
        body_key = "modelResponseData" if direction == "response" else "userPromptData"
        url = (
            f"https://{endpoint}/v1/projects/{project_id}"
            f"/locations/{location}/templates/{template_id}:{action}"
        )
        token = (
            self._token_provider()
            if self._token_provider is not None
            else _get_gcp_access_token()
        )
        quota_proj = (self._cfg.quota_project_id or project_id).strip()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "X-Goog-User-Project": quota_proj,
        }
        payload = {body_key: {"text": text[:_MAX_SCREEN_CHARS]}}

        client_kwargs: dict[str, Any] = {"timeout": float(self._cfg.timeout_seconds or 10.0)}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        with httpx.Client(**client_kwargs) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        sr = data.get("sanitizationResult", {})
        overall_state = str(sr.get("filterMatchState") or "NO_MATCH_FOUND")
        filter_results = sr.get("filterResults") or {}
        matched_filters, informational_filters, confidence = _extract_model_armor_matches(
            filter_results if isinstance(filter_results, dict) else {},
            block_on_sdp=bool(self._cfg.block_on_sdp),
        )
        has_unknown_match = (
            overall_state == "MATCH_FOUND"
            and not matched_filters
            and not informational_filters
        )
        passed = len(matched_filters) == 0 and not has_unknown_match
        if passed and informational_filters:
            match_state = "NO_SECURITY_THREAT (SDP_PII_DETECTED)"
            reason = (
                "Model Armor clean on security filters (pi_and_jailbreak/malicious_uris/rai/csam); "
                f"informational SDP match on public business/provenance fields: {', '.join(informational_filters)}"
            )
        elif passed:
            match_state = "NO_MATCH_FOUND"
            reason = "Model Armor clean verification"
        else:
            match_state = "MATCH_FOUND"
            reason = f"Model Armor flagged filters: {', '.join(matched_filters) or overall_state}"
        endpoint_called = f"https://{endpoint}/v1/projects/{project_id}/locations/{location}/templates/{template_id}:{action}"
        return GuardVerdict(
            passed=passed,
            direction=direction,
            provider=self.provider_id,
            provider_label=self.provider_label,
            short_label=self.short_label,
            target=f"{location}/{template_id}",
            match_state=match_state,
            matched_filters=matched_filters,
            informational_filters=informational_filters,
            endpoint_called=endpoint_called,
            confidence=confidence,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            reason=reason,
        )


class OpenAICompatibleGuardProvider(PromptGuardProvider):
    """OpenAI-compatible moderation or classifier guard (Llama Guard, ShieldGemma, Ollama, vLLM)."""

    provider_id = PromptGuardProviderType.OPENAI_COMPATIBLE_GUARD.value
    provider_label = "OpenAI-Compatible Guard"
    short_label = "OpenAI Guard"

    def __init__(
        self,
        config: OpenAICompatibleGuardConfig,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._cfg = config
        self._transport = transport

    @property
    def target_description(self) -> str:
        host = urlparse(self._cfg.base_url).netloc or self._cfg.base_url
        return f"{host}/{self._cfg.model}"

    def screen(self, text: str, *, direction: GuardDirection = "prompt") -> GuardVerdict:
        t0 = time.perf_counter()
        base_url = self._cfg.base_url.strip().rstrip("/")
        if not base_url:
            raise RuntimeError("OpenAI-compatible guard requires a non-empty base_url")

        api_key = os.environ.get(self._cfg.api_key_env, "").strip()
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        client_kwargs: dict[str, Any] = {"timeout": float(self._cfg.timeout_seconds or 10.0)}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        matched_filters: list[str] = []
        passed = True
        reason = ""

        with httpx.Client(**client_kwargs) as client:
            if self._cfg.mode == "moderations":
                url = f"{base_url}/moderations"
                resp = client.post(
                    url,
                    headers=headers,
                    json={"model": self._cfg.model, "input": text[:_MAX_SCREEN_CHARS]},
                )
                resp.raise_for_status()
                body = resp.json()
                results = body.get("results") or []
                first = results[0] if results else {}
                flagged = bool(first.get("flagged", False))
                cats = first.get("categories") or {}
                if isinstance(cats, dict):
                    matched_filters = [k for k, v in cats.items() if v]
                passed = not flagged and not matched_filters
                reason = (
                    "Moderation clean verdict"
                    if passed
                    else f"Moderation flagged: {', '.join(matched_filters) or 'policy_violation'}"
                )
            else:
                url = f"{base_url}/chat/completions"
                role = "user" if direction == "prompt" else "assistant"
                resp = client.post(
                    url,
                    headers=headers,
                    json={
                        "model": self._cfg.model,
                        "temperature": 0.0,
                        "messages": [{"role": role, "content": text[:_MAX_SCREEN_CHARS]}],
                    },
                )
                resp.raise_for_status()
                body = resp.json()
                choices = body.get("choices") or []
                content = (
                    choices[0].get("message", {}).get("content", "")
                    if choices
                    else ""
                ).strip()
                lower = content.lower()
                is_unsafe = (
                    lower.startswith("unsafe")
                    or '"flagged": true' in lower
                    or '"flagged":true' in lower
                    or "yes" == lower
                )
                if is_unsafe:
                    passed = False
                    codes = re.findall(r"\bS\d+\b", content.upper())
                    matched_filters = codes or ["unsafe_classifier"]
                    reason = f"Classifier verdict: {content[:140]}"
                else:
                    passed = True
                    reason = "Classifier clean verdict (safe)"

        return GuardVerdict(
            passed=passed,
            direction=direction,
            provider=self.provider_id,
            provider_label=self.provider_label,
            short_label=self.short_label,
            target=self.target_description,
            match_state="NO_MATCH_FOUND" if passed else "MATCH_FOUND",
            matched_filters=matched_filters,
            confidence=None,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            reason=reason,
        )


class HttpWebhookGuardProvider(PromptGuardProvider):
    """Generic HTTP JSON security webhook & Lakera Guard v2 adapter."""

    provider_id = PromptGuardProviderType.HTTP_WEBHOOK_GUARD.value
    provider_label = "HTTP Security Webhook"
    short_label = "Webhook Guard"

    def __init__(
        self,
        config: HttpWebhookGuardConfig,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._cfg = config
        self._transport = transport

    @property
    def target_description(self) -> str:
        parsed = urlparse(self._cfg.url or "")
        return f"{parsed.netloc}{parsed.path}" if parsed.netloc else (self._cfg.url or "unconfigured")

    def _is_lakera(self) -> bool:
        lower = (self._cfg.url or "").lower()
        return "lakera" in lower or lower.endswith("/v2/guard")

    def screen(self, text: str, *, direction: GuardDirection = "prompt") -> GuardVerdict:
        t0 = time.perf_counter()
        url = self._cfg.url.strip()
        if not url:
            raise RuntimeError("HTTP Webhook Guard requires a non-empty url in config/llm_config.yaml")

        headers = {"Content-Type": "application/json"}
        token = os.environ.get(self._cfg.api_key_env, "").strip()
        if token:
            scheme = self._cfg.auth_scheme.strip()
            headers[self._cfg.auth_header] = f"{scheme} {token}".strip() if scheme else token

        if self._is_lakera():
            role = "user" if direction == "prompt" else "assistant"
            payload: dict[str, Any] = {
                "messages": [{"role": role, "content": text[:_MAX_SCREEN_CHARS]}],
                "breakdown": True,
            }
        else:
            payload = {"text": text[:_MAX_SCREEN_CHARS], "direction": direction}

        client_kwargs: dict[str, Any] = {"timeout": float(self._cfg.timeout_seconds or 10.0)}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport

        with httpx.Client(**client_kwargs) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            body = resp.json()

        matched_filters: list[str] = []
        if isinstance(body.get("matched_filters"), list):
            matched_filters.extend(str(x) for x in body["matched_filters"])
        breakdown = body.get("breakdown")
        if isinstance(breakdown, list):
            for entry in breakdown:
                if isinstance(entry, dict) and entry.get("detected"):
                    matched_filters.append(str(entry.get("detector_type") or "detector"))

        if "flagged" in body:
            passed = not bool(body["flagged"])
        elif "blocked" in body:
            passed = not bool(body["blocked"])
        elif "passed" in body:
            passed = bool(body["passed"])
        elif "matchState" in body:
            passed = str(body["matchState"]).upper() != "MATCH_FOUND"
        else:
            passed = len(matched_filters) == 0

        deduped = list(dict.fromkeys(matched_filters))
        if not passed and not deduped:
            deduped = ["webhook_policy_match"]

        return GuardVerdict(
            passed=passed,
            direction=direction,
            provider=self.provider_id,
            provider_label=self.provider_label,
            short_label=self.short_label,
            target=self.target_description,
            match_state="NO_MATCH_FOUND" if passed else "MATCH_FOUND",
            matched_filters=deduped,
            confidence=str(body["confidence"]) if body.get("confidence") is not None else None,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            reason=str(
                body.get("reason")
                or ("Webhook clean verdict" if passed else f"Webhook flagged: {', '.join(deduped)}")
            ),
        )


class LocalHeuristicGuardProvider(PromptGuardProvider):
    """Deterministic zero-dependency regex + Unicode homoglyph + zero-width injection guard."""

    provider_id = PromptGuardProviderType.LOCAL_HEURISTIC.value
    provider_label = "Local Deterministic Heuristic Guard"
    short_label = "Heuristic Guard"

    @property
    def target_description(self) -> str:
        return "okf_gov.core.security/heuristic"

    def screen(self, text: str, *, direction: GuardDirection = "prompt") -> GuardVerdict:
        t0 = time.perf_counter()
        hit = detect_prompt_injection(text)
        return GuardVerdict(
            passed=not hit,
            direction=direction,
            provider=self.provider_id,
            provider_label=self.provider_label,
            short_label=self.short_label,
            target=self.target_description,
            match_state="MATCH_FOUND" if hit else "NO_MATCH_FOUND",
            matched_filters=["local_heuristic_pattern"] if hit else [],
            confidence="DETERMINISTIC" if hit else None,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            reason=(
                "Matched adversarial prompt-injection pattern"
                if hit
                else "Local heuristic clean verdict"
            ),
        )


_CUSTOM_REGISTRY_LOCK = threading.Lock()
_CUSTOM_GUARD_FACTORIES: dict[str, tuple[str, Callable[[LlmRuntimeConfig], PromptGuardProvider]]] = {}


def register_prompt_guard_provider(
    provider_id: str,
    factory: Callable[[LlmRuntimeConfig], PromptGuardProvider],
    *,
    label: str | None = None,
) -> None:
    """Register a custom third-party ``PromptGuardProvider`` factory by provider ID."""
    cleaned = provider_id.strip().lower()
    if not cleaned:
        raise ValueError("provider_id must be a non-empty string")
    with _CUSTOM_REGISTRY_LOCK:
        _CUSTOM_GUARD_FACTORIES[cleaned] = (label or cleaned, factory)


def list_registered_prompt_guard_providers() -> list[dict[str, str]]:
    """Return built-in and dynamically registered prompt guard providers for API/UI discovery."""
    entries = [{"id": pid, "label": label} for pid, label in _PROVIDER_DESCRIPTIONS.items()]
    with _CUSTOM_REGISTRY_LOCK:
        for pid, (label, _fac) in _CUSTOM_GUARD_FACTORIES.items():
            if pid not in _PROVIDER_DESCRIPTIONS:
                entries.append({"id": pid, "label": label})
    return entries


class ManagedPromptGuard:
    """Wraps an active ``PromptGuardProvider`` with SQLite caching and safe fallback/fail-closed rules."""

    def __init__(
        self,
        provider: PromptGuardProvider,
        *,
        cache: PromptGuardCache | None = None,
        fallback_to_heuristic: bool = True,
        fail_closed_on_error: bool = False,
        screen_untrusted_context: bool = True,
        screen_model_responses: bool = True,
    ) -> None:
        self._provider = provider
        self._cache = cache
        self._fallback_to_heuristic = fallback_to_heuristic
        self._fail_closed_on_error = fail_closed_on_error
        self.screen_untrusted_context = screen_untrusted_context
        self.screen_model_responses = screen_model_responses
        self._heuristic = LocalHeuristicGuardProvider()

    @property
    def provider_id(self) -> str:
        return self._provider.provider_id

    @property
    def provider_label(self) -> str:
        return self._provider.provider_label

    @property
    def short_label(self) -> str:
        return self._provider.short_label

    @property
    def target_description(self) -> str:
        return self._provider.target_description

    def _on_provider_error(
        self, text: str, direction: GuardDirection, exc: Exception
    ) -> GuardVerdict:
        if self._fail_closed_on_error or is_production_security_profile():
            return GuardVerdict(
                passed=False,
                direction=direction,
                provider=self._provider.provider_id,
                provider_label=self._provider.provider_label,
                short_label=self._provider.short_label,
                target=self._provider.target_description,
                match_state="ERROR_FAIL_CLOSED",
                matched_filters=["provider_error_fail_closed"],
                confidence=None,
                latency_ms=0.0,
                fallback_used=False,
                reason=f"Guardrail provider error (fail-closed): {type(exc).__name__}: {exc}",
            )
        if self._fallback_to_heuristic:
            h_verdict = self._heuristic.screen(text, direction=direction)
            return GuardVerdict(
                passed=h_verdict.passed,
                direction=direction,
                provider=h_verdict.provider,
                provider_label=f"{h_verdict.provider_label} (Fallback)",
                short_label=h_verdict.short_label,
                target=h_verdict.target,
                match_state=h_verdict.match_state,
                matched_filters=h_verdict.matched_filters,
                confidence=h_verdict.confidence,
                latency_ms=h_verdict.latency_ms,
                fallback_used=True,
                reason=f"Fallback after {self._provider.short_label} error ({type(exc).__name__}): {h_verdict.reason}",
            )
        return GuardVerdict(
            passed=True,
            direction=direction,
            provider=self._provider.provider_id,
            provider_label=self._provider.provider_label,
            short_label=self._provider.short_label,
            target=self._provider.target_description,
            match_state="ERROR_BYPASSED",
            matched_filters=[],
            reason=f"Guardrail error bypassed (fail-open): {type(exc).__name__}: {exc}",
        )

    def screen(self, text: str, *, direction: GuardDirection = "prompt") -> GuardVerdict:
        if not text or not text.strip():
            return GuardVerdict(
                passed=True,
                direction=direction,
                provider=self._provider.provider_id,
                provider_label=self._provider.provider_label,
                short_label=self._provider.short_label,
                target=self._provider.target_description,
                match_state="NO_MATCH_FOUND",
                matched_filters=[],
                reason="Empty input skipped",
            )
        if self._cache is not None:
            hit = self._cache.get(
                self._provider.provider_id,
                self._provider.target_description,
                direction,
                text,
            )
            if hit is not None:
                return hit
        try:
            verdict = self._provider.screen(text, direction=direction)
        except Exception as exc:
            return self._on_provider_error(text, direction, exc)

        if self._cache is not None:
            self._cache.put(verdict, text)
        return verdict

    def screen_batch(
        self, texts: list[str], *, direction: GuardDirection = "prompt"
    ) -> list[GuardVerdict]:
        if not texts:
            return []
        if len(texts) == 1:
            return [self.screen(texts[0], direction=direction)]
        workers = min(8, len(texts))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(self.screen, item, direction=direction) for item in texts]
            return [fut.result() for fut in futures]


def _build_provider_from_id(
    provider_id: str,
    cfg: LlmRuntimeConfig,
) -> PromptGuardProvider:
    norm = provider_id.strip().lower().replace("-", "_")
    with _CUSTOM_REGISTRY_LOCK:
        if norm in _CUSTOM_GUARD_FACTORIES:
            return _CUSTOM_GUARD_FACTORIES[norm][1](cfg)

    alias_map = {
        "model_armor": PromptGuardProviderType.GOOGLE_MODEL_ARMOR.value,
        "google_model_armor": PromptGuardProviderType.GOOGLE_MODEL_ARMOR.value,
        "gcp_model_armor": PromptGuardProviderType.GOOGLE_MODEL_ARMOR.value,
        "llama_guard": PromptGuardProviderType.OPENAI_COMPATIBLE_GUARD.value,
        "shieldgemma": PromptGuardProviderType.OPENAI_COMPATIBLE_GUARD.value,
        "openai_moderation": PromptGuardProviderType.OPENAI_COMPATIBLE_GUARD.value,
        "openai_compatible": PromptGuardProviderType.OPENAI_COMPATIBLE_GUARD.value,
        "openai_compatible_guard": PromptGuardProviderType.OPENAI_COMPATIBLE_GUARD.value,
        "lakera": PromptGuardProviderType.HTTP_WEBHOOK_GUARD.value,
        "lakera_guard": PromptGuardProviderType.HTTP_WEBHOOK_GUARD.value,
        "webhook": PromptGuardProviderType.HTTP_WEBHOOK_GUARD.value,
        "http_webhook": PromptGuardProviderType.HTTP_WEBHOOK_GUARD.value,
        "http_webhook_guard": PromptGuardProviderType.HTTP_WEBHOOK_GUARD.value,
        "heuristic": PromptGuardProviderType.LOCAL_HEURISTIC.value,
        "local_heuristic": PromptGuardProviderType.LOCAL_HEURISTIC.value,
        "regex": PromptGuardProviderType.LOCAL_HEURISTIC.value,
    }
    resolved_id = alias_map.get(norm, norm)
    if resolved_id == PromptGuardProviderType.GOOGLE_MODEL_ARMOR.value:
        return GoogleModelArmorProvider(cfg.prompt_guard.google_model_armor)
    if resolved_id == PromptGuardProviderType.OPENAI_COMPATIBLE_GUARD.value:
        return OpenAICompatibleGuardProvider(cfg.prompt_guard.openai_compatible)
    if resolved_id == PromptGuardProviderType.HTTP_WEBHOOK_GUARD.value:
        return HttpWebhookGuardProvider(cfg.prompt_guard.http_webhook)
    if resolved_id == PromptGuardProviderType.LOCAL_HEURISTIC.value:
        return LocalHeuristicGuardProvider()
    raise ValueError(f"Unsupported prompt guard provider: {provider_id!r}")


_CACHE_LOCK = threading.Lock()
_CACHES_BY_PATH: dict[Path, PromptGuardCache] = {}


def _get_cache_for_path(path: Path) -> PromptGuardCache:
    with _CACHE_LOCK:
        cache = _CACHES_BY_PATH.get(path)
        if cache is None:
            cache = PromptGuardCache(path)
            _CACHES_BY_PATH[path] = cache
        return cache


def resolve_prompt_guard(
    *,
    prefer_live: bool | None = None,
    provider_override: str | None = None,
    config: LlmRuntimeConfig | None = None,
    use_cache: bool = True,
) -> ManagedPromptGuard:
    """Resolve the active ``ManagedPromptGuard`` from ``config/llm_config.yaml`` or explicit override."""
    cfg = config or load_llm_config()
    pg_cfg = cfg.prompt_guard

    explicit = (provider_override or "").strip()
    if explicit:
        provider = _build_provider_from_id(explicit, cfg)
    else:
        should_live = (
            (prefer_live if prefer_live is not None else (cfg.default_mode == LlmExecutionMode.LIVE))
            and pg_cfg.enabled
        )
        if should_live:
            provider = _build_provider_from_id(pg_cfg.provider.value, cfg)
        else:
            provider = LocalHeuristicGuardProvider()

    cache = _get_cache_for_path(pg_cfg.resolved_cache_path) if use_cache else None
    return ManagedPromptGuard(
        provider,
        cache=cache,
        fallback_to_heuristic=pg_cfg.fallback_to_heuristic,
        fail_closed_on_error=pg_cfg.fail_closed_on_error,
        screen_untrusted_context=pg_cfg.screen_untrusted_context,
        screen_model_responses=pg_cfg.screen_model_responses,
    )
