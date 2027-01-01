"""Google ADK multi-model adapter supporting Agents Platform (Gemini + Claude on Vertex AI), Gemini API, and local OpenAI-compatible endpoints."""

from __future__ import annotations

import json
import os
import time
from collections.abc import AsyncGenerator, Callable
from pathlib import Path
from typing import Any

import google.auth
import httpx
from google import genai
from google.adk.models import Gemini
from google.adk.models.base_llm import BaseLlm, LlmCapabilities
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.auth.exceptions import DefaultCredentialsError
from google.genai import types
from pydantic import ConfigDict, Field

from okf_gov.core.config import (
    LiveLlmProvider,
    LlmExecutionMode,
    LlmRuntimeConfig,
    load_llm_config,
)
from okf_gov.core.decision_provider import evaluate_decisions_via_provider


def is_anthropic_model(model_name: str) -> bool:
    """Return True when ``model_name`` targets an Anthropic Claude model."""
    lower = model_name.strip().lower()
    return "claude" in lower or lower.startswith("publishers/anthropic/")


def normalize_vertex_anthropic_model(model_name: str) -> str:
    """Extract the bare Vertex AI Anthropic model identifier from a publisher resource path."""
    cleaned = model_name.strip()
    marker = "publishers/anthropic/models/"
    if marker in cleaned:
        return cleaned.split(marker, 1)[1].strip()
    return cleaned


def _build_usage_metadata(
    prompt_tokens: int, output_tokens: int
) -> types.GenerateContentResponseUsageMetadata:
    """Construct Gemini-compatible usage metadata so ADK telemetry never warns on missing counts."""
    p_tok = max(1, int(prompt_tokens))
    o_tok = max(1, int(output_tokens))
    return types.GenerateContentResponseUsageMetadata(
        prompt_token_count=p_tok,
        candidates_token_count=o_tok,
        total_token_count=p_tok + o_tok,
    )


def _estimate_request_prompt_tokens(llm_request: LlmRequest) -> int:
    """Estimate prompt token count from request system instruction and content parts."""
    total_chars = 0
    sys_inst = getattr(getattr(llm_request, "config", None), "system_instruction", None)
    if sys_inst:
        total_chars += len(str(sys_inst))
    for content in llm_request.contents or []:
        for part in content.parts or []:
            if getattr(part, "text", None):
                total_chars += len(part.text)
            elif getattr(part, "function_call", None):
                total_chars += len(str(part.function_call.name or "")) + len(
                    json.dumps(part.function_call.args or {}, ensure_ascii=False)
                )
            elif getattr(part, "function_response", None):
                total_chars += len(str(part.function_response.name or "")) + len(
                    json.dumps(part.function_response.response or {}, ensure_ascii=False)
                )
    return max(1, total_chars // 4)


class OkfDeterministicLlm(BaseLlm):
    """Lightweight unit-test state-machine ``BaseLlm`` for offline non-LLM ADK plumbing tests.

    NOTE: Benchmarks and evaluation suites execute against real live models (Google Cloud
    Agents Platform / Vertex AI or configured local endpoints), never against this test stub.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    model: str = "okf-unit-test-stub"
    tool_selector: Callable[[LlmRequest], tuple[str, dict[str, Any]] | None] | None = Field(
        default=None, exclude=True
    )
    response_synthesizer: Callable[[LlmRequest, list[dict[str, Any]]], str] | None = Field(
        default=None, exclude=True
    )

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(output_schema_and_tools=True)

    @staticmethod
    def _extract_function_responses(llm_request: LlmRequest) -> list[dict[str, Any]]:
        responses: list[dict[str, Any]] = []
        for content in llm_request.contents or []:
            for part in content.parts or []:
                fr = getattr(part, "function_response", None)
                if fr is not None:
                    responses.append(
                        {
                            "name": fr.name,
                            "response": dict(fr.response) if fr.response else {},
                        }
                    )
        return responses

    @staticmethod
    def _latest_user_text(llm_request: LlmRequest) -> str:
        for content in reversed(llm_request.contents or []):
            if content.role == "user":
                texts = [p.text for p in (content.parts or []) if getattr(p, "text", None)]
                if texts:
                    return "\n".join(texts)
        return ""

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        func_responses = self._extract_function_responses(llm_request)
        has_tools = bool(llm_request.tools_dict)
        last_content = llm_request.contents[-1] if llm_request.contents else None
        last_has_fr = bool(
            last_content
            and any(getattr(p, "function_response", None) is not None for p in (last_content.parts or []))
        )
        prompt_toks = _estimate_request_prompt_tokens(llm_request)

        if has_tools and not last_has_fr and self.tool_selector is not None:
            selected = self.tool_selector(llm_request)
            if selected is not None:
                tool_name, tool_args = selected
                out_toks = max(1, (len(tool_name) + len(json.dumps(tool_args, ensure_ascii=False))) // 4)
                yield LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[types.Part.from_function_call(name=tool_name, args=tool_args)],
                    ),
                    model_version=self.model,
                    usage_metadata=_build_usage_metadata(prompt_toks, out_toks),
                    partial=False,
                    turn_complete=True,
                )
                return

        if has_tools and not last_has_fr and self.tool_selector is None:
            first_tool = next(iter(llm_request.tools_dict.keys()))
            user_text = self._latest_user_text(llm_request)
            tool_args = {"input_text": user_text}
            out_toks = max(1, (len(first_tool) + len(json.dumps(tool_args, ensure_ascii=False))) // 4)
            yield LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part.from_function_call(
                            name=first_tool, args=tool_args
                        )
                    ],
                ),
                model_version=self.model,
                usage_metadata=_build_usage_metadata(prompt_toks, out_toks),
                partial=False,
                turn_complete=True,
            )
            return

        if self.response_synthesizer is not None:
            text_out = self.response_synthesizer(llm_request, func_responses)
        elif func_responses:
            text_out = json.dumps(func_responses[-1]["response"], ensure_ascii=False, indent=2)
        else:
            text_out = self._latest_user_text(llm_request)

        out_toks = max(1, len(text_out) // 4)
        yield LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=text_out)],
            ),
            model_version=self.model,
            usage_metadata=_build_usage_metadata(prompt_toks, out_toks),
            partial=False,
            turn_complete=True,
        )


class OpenAICompatibleLocalLlm(BaseLlm):
    """Google ADK ``BaseLlm`` adapter for user-configured local OpenAI-compatible endpoints (Ollama/vLLM)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    model: str
    base_url: str = "http://127.0.0.1:11434/v1"
    api_key: str | None = None
    timeout_s: float = 120.0

    @property
    def capabilities(self) -> LlmCapabilities:
        return LlmCapabilities(output_schema_and_tools=True)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        messages: list[dict[str, Any]] = []
        sys_inst = getattr(getattr(llm_request, "config", None), "system_instruction", None)
        if sys_inst:
            messages.append({"role": "system", "content": str(sys_inst)})

        for content in llm_request.contents or []:
            role = "assistant" if content.role == "model" else "user"
            text_parts: list[str] = []
            for part in content.parts or []:
                if getattr(part, "text", None):
                    text_parts.append(part.text)
                elif getattr(part, "function_response", None):
                    fr = part.function_response
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": fr.id or fr.name,
                            "name": fr.name,
                            "content": json.dumps(fr.response or {}, ensure_ascii=False),
                        }
                    )
            if text_parts:
                messages.append({"role": role, "content": "\n".join(text_parts)})

        tools_payload: list[dict[str, Any]] = []
        for tool_name, tool_obj in (llm_request.tools_dict or {}).items():
            desc = getattr(tool_obj, "description", "") or f"Invoke {tool_name}"
            tools_payload.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool_name,
                        "description": desc,
                        "parameters": {"type": "object", "properties": {}},
                    },
                }
            )

        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0,
        }
        if tools_payload:
            body["tools"] = tools_payload

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        endpoint = f"{self.base_url.rstrip('/')}/chat/completions"
        async with httpx.AsyncClient(timeout=self.timeout_s) as client:
            resp = await client.post(endpoint, json=body, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        choice = data["choices"][0]["message"]
        parts: list[types.Part] = []
        for tc in choice.get("tool_calls") or []:
            fn = tc.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError:
                parsed_args = {}
            part = types.Part.from_function_call(name=fn["name"], args=parsed_args)
            if part.function_call is not None and tc.get("id"):
                part.function_call.id = tc["id"]
            parts.append(part)
        if choice.get("content"):
            parts.append(types.Part.from_text(text=str(choice["content"])))
        if not parts:
            parts.append(types.Part.from_text(text=""))

        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        est_prompt = _estimate_request_prompt_tokens(llm_request)
        est_out = max(1, len(str(choice.get("content") or "")) // 4)
        p_toks = int(usage.get("prompt_tokens") or est_prompt)
        o_toks = int(usage.get("completion_tokens") or est_out)

        yield LlmResponse(
            content=types.Content(role="model", parts=parts),
            model_version=str(data.get("model") or self.model),
            usage_metadata=_build_usage_metadata(p_toks, o_toks),
            partial=False,
            turn_complete=True,
        )


def build_agents_platform_gemini(
    cfg: LlmRuntimeConfig, *, model_name: str | None = None
) -> Gemini:
    """Instantiate Google ADK ``Gemini`` configured for Agents Platform (Vertex AI) with ADC."""
    ap = cfg.agents_platform
    target_model = (model_name or cfg.model).strip()
    quota_project = ap.quota_project_id or ap.project_id
    client_kwargs: dict[str, Any] = {
        "enterprise": ap.enterprise,
        "project": ap.project_id,
        "location": ap.normalized_location,
        "http_options": types.HttpOptions(timeout=90_000),
    }
    try:
        creds, _ = google.auth.default(quota_project_id=quota_project)
        client_kwargs["credentials"] = creds
    except DefaultCredentialsError:
        pass

    return Gemini(
        model=target_model,
        api_version=ap.api_version,
        client_kwargs=client_kwargs,
    )


def build_agents_platform_claude(
    cfg: LlmRuntimeConfig, *, model_name: str | None = None
) -> BaseLlm:
    """Instantiate Google ADK ``Claude`` backed by Vertex AI (``AsyncAnthropicVertex``) with ADC."""
    from anthropic import AsyncAnthropicVertex
    from google.adk.models.anthropic_llm import Claude

    ap = cfg.agents_platform
    raw_model = (model_name or cfg.model).strip()
    bare_model = normalize_vertex_anthropic_model(raw_model)
    quota_project = ap.quota_project_id or ap.project_id
    vertex_kwargs: dict[str, Any] = {
        "project_id": ap.project_id,
        "region": ap.normalized_anthropic_region,
        "timeout": 120.0,
    }
    try:
        creds, _ = google.auth.default(quota_project_id=quota_project)
        vertex_kwargs["credentials"] = creds
    except DefaultCredentialsError:
        pass

    client = AsyncAnthropicVertex(**vertex_kwargs)
    return Claude(model=bare_model, client=client, max_tokens=2048)


def resolve_adk_model(
    *,
    prefer_live: bool | None = None,
    provider: str | None = None,
    model_name: str | None = None,
    config_path: Path | None = None,
    tool_selector: Callable[[LlmRequest], tuple[str, dict[str, Any]] | None] | None = None,
    response_synthesizer: Callable[[LlmRequest, list[dict[str, Any]]], str] | None = None,
) -> BaseLlm | str:
    """Resolve Google ADK model according to ``config/llm_config.yaml`` and runtime overrides.

    Live-first by default: resolves ``gemini-4-hydrogen`` (ADK ``Gemini``),
    ``publishers/anthropic/models/claude-sonnet-5-5`` (ADK ``Claude`` via Vertex AI),
    or a user-configured local OpenAI-compatible endpoint.
    """
    cfg = load_llm_config(config_path=config_path)
    use_live = (
        prefer_live
        if prefer_live is not None
        else (cfg.default_mode == LlmExecutionMode.LIVE)
    )
    resolved_model_name = (model_name or cfg.model).strip()

    if use_live:
        target_provider = (
            LlmRuntimeConfig.model_validate(
                {**cfg.model_dump(), "live_provider": provider}
            ).live_provider
            if provider is not None
            else cfg.live_provider
        )

        if target_provider == LiveLlmProvider.LOCAL_ENDPOINT or (
            cfg.local_endpoint.enabled and target_provider == LiveLlmProvider.LOCAL_ENDPOINT
        ):
            local_model = model_name or cfg.local_endpoint.model or resolved_model_name
            api_key = os.environ.get(cfg.local_endpoint.api_key_env)
            return OpenAICompatibleLocalLlm(
                model=local_model,
                base_url=cfg.local_endpoint.base_url,
                api_key=api_key,
            )

        if target_provider == LiveLlmProvider.AGENTS_PLATFORM and cfg.agents_platform.enabled:
            if is_anthropic_model(resolved_model_name):
                return build_agents_platform_claude(cfg, model_name=resolved_model_name)
            return build_agents_platform_gemini(cfg, model_name=resolved_model_name)

        if target_provider == LiveLlmProvider.GEMINI_API:
            api_key = os.environ.get(cfg.gemini_api.api_key_env)
            if api_key and not is_anthropic_model(resolved_model_name):
                return Gemini(
                    model=resolved_model_name,
                    client_kwargs={"api_key": api_key},
                )
            if cfg.agents_platform.enabled:
                if is_anthropic_model(resolved_model_name):
                    return build_agents_platform_claude(cfg, model_name=resolved_model_name)
                return build_agents_platform_gemini(cfg, model_name=resolved_model_name)

    return OkfDeterministicLlm(
        tool_selector=tool_selector,
        response_synthesizer=response_synthesizer,
    )


def generate_live_text(
    prompt: str,
    *,
    system_instruction: str | None = None,
    model_name: str | None = None,
    temperature: float = 0.0,
    max_tokens: int = 1024,
    config_path: Path | None = None,
    json_mode: bool = False,
    thinking_budget: int | None = None,
    thinking_level: str | None = None,
) -> str:
    """Invoke the configured live LLM (Gemini, Vertex Claude, or Local Endpoint) for direct inference.

    Used by live LLM-as-a-Judge RAGAS Faithfulness and pluggable Tier A Semantic Entailment.
    """
    cfg = load_llm_config(config_path=config_path)
    target_model = (model_name or cfg.model).strip()

    if cfg.live_provider == LiveLlmProvider.LOCAL_ENDPOINT:
        local_model = model_name or cfg.local_endpoint.model or target_model
        api_key = os.environ.get(cfg.local_endpoint.api_key_env)
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        messages: list[dict[str, str]] = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})
        resp = httpx.post(
            f"{cfg.local_endpoint.base_url.rstrip('/')}/chat/completions",
            json={
                "model": local_model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            headers=headers,
            timeout=120.0,
        )
        resp.raise_for_status()
        return str(resp.json()["choices"][0]["message"]["content"]).strip()

    ap = cfg.agents_platform
    quota_project = ap.quota_project_id or ap.project_id

    if is_anthropic_model(target_model):
        from anthropic import AnthropicVertex

        bare_model = normalize_vertex_anthropic_model(target_model)
        creds, _ = google.auth.default(quota_project_id=quota_project)
        client = AnthropicVertex(
            project_id=ap.project_id,
            region=ap.normalized_anthropic_region,
            credentials=creds,
        )
        eff_system = (system_instruction or "").strip()
        if json_mode:
            json_dir = (
                "Return ONLY a single valid JSON object with no markdown fences, "
                "no preamble, and no trailing commentary."
            )
            eff_system = f"{eff_system}\n\n{json_dir}".strip()
        import inspect as _inspect

        kwargs: dict[str, Any] = {
            "model": bare_model,
            "max_tokens": max(1024, max_tokens),
            "messages": [{"role": "user", "content": prompt}],
        }
        try:
            _sig_params = _inspect.signature(client.messages.create).parameters
            if "temperature" in _sig_params or any(
                p.kind == _inspect.Parameter.VAR_KEYWORD for p in _sig_params.values()
            ):
                kwargs["temperature"] = float(temperature)
        except (TypeError, ValueError):
            pass
        if eff_system:
            kwargs["system"] = eff_system
        last_exc: Exception | None = None
        for attempt in range(5):
            try:
                msg = client.messages.create(**kwargs)
                texts = [
                    getattr(block, "text", "")
                    for block in msg.content
                    if getattr(block, "text", None)
                ]
                return "\n".join(texts).strip()
            except Exception as exc:
                last_exc = exc
                err_txt = str(exc).lower()
                is_transient = any(
                    tok in err_txt
                    for tok in ("429", "529", "rate", "overload", "timeout", "timed out", "temporar", "unavailable")
                )
                if attempt < 4 and (is_transient or attempt < 2):
                    import random as _random
                    import time as _time

                    delay = min(16.0, (1.2 * (2**attempt)) + _random.uniform(0.0, 0.6))
                    _time.sleep(delay)
                    continue
                raise
        assert last_exc is not None
        raise last_exc

    if cfg.live_provider == LiveLlmProvider.GEMINI_API:
        api_key = os.environ.get(cfg.gemini_api.api_key_env)
        if api_key:
            gclient = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=90_000),
            )
        else:
            creds, _ = google.auth.default(quota_project_id=quota_project)
            gclient = genai.Client(
                enterprise=ap.enterprise,
                project=ap.project_id,
                location=ap.normalized_location,
                credentials=creds,
                http_options=types.HttpOptions(timeout=90_000),
            )
    else:
        creds, _ = google.auth.default(quota_project_id=quota_project)
        gclient = genai.Client(
            enterprise=ap.enterprise,
            project=ap.project_id,
            location=ap.normalized_location,
            credentials=creds,
            http_options=types.HttpOptions(timeout=90_000),
        )

    # Reasoning/thinking models (e.g., gemini-4-hydrogen) share max_output_tokens with internal
    # thinking tokens; enforce a >=4096 floor so JSON judge/reranker outputs never truncate.
    cfg_kwargs: dict[str, Any] = {
        "temperature": temperature,
        "max_output_tokens": max(4096, max_tokens),
        "system_instruction": system_instruction,
    }
    if json_mode:
        cfg_kwargs["response_mime_type"] = "application/json"
    if thinking_level:
        lvl_str = thinking_level.strip().upper()
        if lvl_str:
            cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level=lvl_str)
    elif thinking_budget is not None:
        cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=thinking_budget)
    gen_cfg = types.GenerateContentConfig(**cfg_kwargs)
    last_g_exc: Exception | None = None
    for attempt in range(3):
        try:
            resp = gclient.models.generate_content(
                model=target_model,
                contents=prompt,
                config=gen_cfg,
            )
            return (resp.text or "").strip()
        except Exception as exc:
            last_g_exc = exc
            if "thinking_config" in cfg_kwargs and "thinking" in str(exc).lower():
                cfg_kwargs.pop("thinking_config", None)
                gen_cfg = types.GenerateContentConfig(**cfg_kwargs)
                continue
            if attempt < 2:
                import time as _time
                _time.sleep(1.0 * (attempt + 1))
                continue
            raise
    assert last_g_exc is not None
    raise last_g_exc


def evaluate_decisions(
    input_text: str,
    questions: dict[str, dict[str, Any]],
    *,
    model_name: str | None = None,
    provider_override: str | None = None,
    config_path: Path | None = None,
    timeout_seconds: float | None = 20.0,
) -> dict[str, Any]:
    """Evaluate typed questions (noul/choice/score) via the configured pluggable ``DecisionProvider``.

    Delegates to ``okf_gov.core.decision_provider.evaluate_decisions_via_provider`` (supporting
    Vertex AI / Gemini Decisions API, OpenAI-compatible JSON classifiers, HTTP webhooks, or
    custom registered Python plugins).
    """
    return evaluate_decisions_via_provider(
        input_text,
        questions,
        model_name=model_name,
        provider_override=provider_override,
        config_path=config_path,
        timeout_seconds=timeout_seconds,
    )


def describe_adk_model(model_obj: BaseLlm | str) -> str:
    """Return a concise human-readable identifier for the resolved ADK LLM backend."""
    if isinstance(model_obj, OkfDeterministicLlm):
        return f"deterministic ({model_obj.model})"
    if isinstance(model_obj, OpenAICompatibleLocalLlm):
        return f"local_endpoint ({model_obj.model} @ {model_obj.base_url})"
    if isinstance(model_obj, Gemini):
        ckw = getattr(model_obj, "client_kwargs", None) or {}
        if ckw.get("enterprise") or ckw.get("vertexai"):
            proj = ckw.get("project", "unknown")
            loc = ckw.get("location", "global")
            return f"agents_platform ({model_obj.model} @ {proj}/{loc})"
        return f"gemini_api ({model_obj.model})"
    # Vertex AI Claude (ADK AnthropicLlm / Claude)
    cls_name = type(model_obj).__name__
    if cls_name in ("Claude", "AnthropicLlm"):
        m_name = getattr(model_obj, "model", "claude")
        client = getattr(model_obj, "client", None)
        proj = getattr(client, "project_id", "vertex")
        reg = getattr(client, "region", "global")
        return f"agents_platform (publishers/anthropic/models/{m_name} @ {proj}/{reg})"
    return str(model_obj)
