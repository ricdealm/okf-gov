"""Artifact 3: Google ADK Autonomous Schema Ingestion Skill Plugin."""

from okf_gov.agents.ingestion_skill.plugin_agents import (
    IngestionResult,
    build_ingestion_adk_pipeline,
    run_ingestion_pipeline,
    run_ingestion_via_adk,
    sanitize_and_parse_collateral,
)

__all__ = [
    "IngestionResult",
    "build_ingestion_adk_pipeline",
    "run_ingestion_pipeline",
    "run_ingestion_via_adk",
    "sanitize_and_parse_collateral",
]
