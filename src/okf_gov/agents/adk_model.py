"""Google ADK BaseLlm adapter supporting offline deterministic execution, Agents Platform (Vertex AI), and Gemini API."""

from __future__ import annotations

import json
import os
from collections.abc import AsyncGenerator, Callable
from pathlib import Path
from typing import Any

import google.auth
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


class OkfDeterministicLlm(BaseLlm):
    """Offline-capable deterministic ``BaseLlm`` for Google ADK ``LlmAgent`` & ``SequentialAgent``.

    Executes real ADK tool-calling loops (FunctionCall -> Runner tool execution ->
    FunctionResponse -> grounded synthesis) inside ``InMemoryRunner`` without requiring
    network access or API keys during deterministic S1–S10 CI evaluations.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    model: str = "okf-deterministic-grounded-v1"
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

        # Turn 1: If tools exist and no tool response has arrived yet in this turn sequence,
        # emit a deterministic FunctionCall into the ADK Runner.
        last_content = llm_request.contents[-1] if llm_request.contents else None
        last_has_fr = bool(
            last_content
            and any(getattr(p, "function_response", None) is not None for p in (last_content.parts or []))
        )

        if has_tools and not last_has_fr and self.tool_selector is not None:
            selected = self.tool_selector(llm_request)
            if selected is not None:
                tool_name, tool_args = selected
                yield LlmResponse(
                    content=types.Content(
                        role="model",
                        parts=[types.Part.from_function_call(name=tool_name, args=tool_args)],
                    ),
                    partial=False,
                    turn_complete=True,
                )
                return

        if has_tools and not last_has_fr and self.tool_selector is None:
            first_tool = next(iter(llm_request.tools_dict.keys()))
            user_text = self._latest_user_text(llm_request)
            yield LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[
                        types.Part.from_function_call(
                            name=first_tool, args={"input_text": user_text}
                        )
                    ],
                ),
                partial=False,
                turn_complete=True,
            )
            return

        # Turn 2: Synthesize grounded response strictly from FunctionResponse outputs
        if self.response_synthesizer is not None:
            text_out = self.response_synthesizer(llm_request, func_responses)
        elif func_responses:
            text_out = json.dumps(func_responses[-1]["response"], ensure_ascii=False, indent=2)
        else:
            text_out = self._latest_user_text(llm_request)

        yield LlmResponse(
            content=types.Content(
                role="model",
                parts=[types.Part.from_text(text=text_out)],
            ),
            partial=False,
            turn_complete=True,
        )


def build_agents_platform_gemini(cfg: LlmRuntimeConfig) -> Gemini:
    """Instantiate Google ADK ``Gemini`` configured for Agents Platform (Vertex AI) with ADC."""
    ap = cfg.agents_platform
    quota_project = ap.quota_project_id or ap.project_id
    client_kwargs: dict[str, Any] = {
        "enterprise": ap.enterprise,
        "project": ap.project_id,
        "location": ap.normalized_location,
    }
    try:
        creds, _ = google.auth.default(quota_project_id=quota_project)
        client_kwargs["credentials"] = creds
    except DefaultCredentialsError:
        # Allow lazy client initialization / unit test inspection when ADC is not present on disk
        pass

    return Gemini(
        model=cfg.model,
        api_version=ap.api_version,
        client_kwargs=client_kwargs,
    )


def resolve_adk_model(
    *,
    prefer_live: bool | None = None,
    provider: str | None = None,
    config_path: Path | None = None,
    tool_selector: Callable[[LlmRequest], tuple[str, dict[str, Any]] | None] | None = None,
    response_synthesizer: Callable[[LlmRequest, list[dict[str, Any]]], str] | None = None,
) -> BaseLlm | str:
    """Resolve Google ADK model according to ``config/llm_config.yaml`` and runtime overrides.

    - When ``prefer_live`` is ``None``, obeys ``default_mode`` from ``config/llm_config.yaml``
      (or ``OKF_GOV_LLM_MODE``).
    - When ``prefer_live`` is ``True`` (or ``default_mode == 'live'``), initializes either
      Google Cloud **Agents Platform / Vertex AI** (using ``gcloud`` ADC credentials) or
      **Gemini Developer API** (using ``GOOGLE_API_KEY``).
    """
    cfg = load_llm_config(config_path=config_path)
    use_live = (
        prefer_live
        if prefer_live is not None
        else (cfg.default_mode == LlmExecutionMode.LIVE)
    )

    if use_live:
        target_provider = (
            LlmRuntimeConfig.model_validate(
                {**cfg.model_dump(), "live_provider": provider}
            ).live_provider
            if provider is not None
            else cfg.live_provider
        )

        if target_provider == LiveLlmProvider.AGENTS_PLATFORM and cfg.agents_platform.enabled:
            return build_agents_platform_gemini(cfg)

        if target_provider == LiveLlmProvider.GEMINI_API:
            api_key = os.environ.get(cfg.gemini_api.api_key_env)
            if api_key:
                return Gemini(
                    model=cfg.model,
                    client_kwargs={"api_key": api_key},
                )
            if cfg.agents_platform.enabled:
                return build_agents_platform_gemini(cfg)

    return OkfDeterministicLlm(
        tool_selector=tool_selector,
        response_synthesizer=response_synthesizer,
    )


def describe_adk_model(model_obj: BaseLlm | str) -> str:
    """Return a concise human-readable identifier for the resolved ADK LLM backend."""
    if isinstance(model_obj, OkfDeterministicLlm):
        return f"deterministic ({model_obj.model})"
    if isinstance(model_obj, Gemini):
        ckw = getattr(model_obj, "client_kwargs", None) or {}
        if ckw.get("enterprise") or ckw.get("vertexai"):
            proj = ckw.get("project", "unknown")
            loc = ckw.get("location", "global")
            return f"agents_platform ({model_obj.model} @ {proj}/{loc})"
        return f"gemini_api ({model_obj.model})"
    return str(model_obj)
