"""Artifact 1: Google ADK Dual-Index GenAI Search Simulation Orchestrator."""

from okf_gov.agents.search_orchestrator.search_agent import (
    SearchMode,
    SearchSimulationResult,
    build_search_adk_agent,
    run_search,
    run_search_via_adk,
    verify_post_synthesis_grounding,
)

__all__ = [
    "SearchMode",
    "SearchSimulationResult",
    "build_search_adk_agent",
    "run_search",
    "run_search_via_adk",
    "verify_post_synthesis_grounding",
]
