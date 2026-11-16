"""Deterministic Google ADK BaseLlm adapter enabling offline ADK tool orchestration and optional Gemini live mode."""

from __future__ import annotations

import json
import os
from collections.abc import AsyncGenerator, Callable
from typing import Any

from google.adk.models.base_llm import BaseLlm, LlmCapabilities
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import ConfigDict, Field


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


def resolve_adk_model(
    *,
    prefer_live: bool = False,
    tool_selector: Callable[[LlmRequest], tuple[str, dict[str, Any]] | None] | None = None,
    response_synthesizer: Callable[[LlmRequest, list[dict[str, Any]]], str] | None = None,
) -> str | OkfDeterministicLlm:
    """Return live Gemini model string when requested and API key is set, else deterministic ADK BaseLlm."""
    if prefer_live and os.environ.get("GOOGLE_API_KEY"):
        return os.environ.get("OKF_GOV_GEMINI_MODEL", "gemini-2.5-flash")
    return OkfDeterministicLlm(
        tool_selector=tool_selector,
        response_synthesizer=response_synthesizer,
    )
