"""Declarative Benchmark & Scenario Profile loader for OKF-Gov Alpha."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from okf_gov.core.config import (
    PROJECT_ROOT,
    RepositoryKeyConfig,
    load_repository_config,
)

DEFAULT_PROFILE_PATH = PROJECT_ROOT / "config" / "profiles" / "enterprise_credit_alpha.yaml"


class CuratedRevisionSpec(BaseModel):
    """Single curated concept revision defined in a declarative benchmark profile YAML."""

    delta_id: str
    path: str
    effective_from: str
    recorded_at: str
    author: str
    proposed_by: str
    rationale: str
    supersedes_delta_id: str | None = None
    frontmatter: dict[str, Any]
    body: str


class BenchmarkProfileConfig(BaseModel):
    """Complete declarative domain & evaluation profile loaded from YAML."""

    profile_id: str = "custom"
    canonical_domain: str = "local.okf"
    steward_id: str = "steward@local.okf"
    producer_id: str = "okf-gov-ingestion-skill"
    default_tau: str = ""
    historical_tau: str = ""
    default_stale_after: str = ""
    synthetic_base_timestamp: str = "2026-04-01T08:00:00Z"
    keys: list[RepositoryKeyConfig] = Field(default_factory=list)
    entity_tiers: list[str] = Field(default_factory=list)
    domain_specs: list[dict[str, Any]] = Field(default_factory=list)
    curated_revisions: list[CuratedRevisionSpec] = Field(default_factory=list)
    auxiliary_corpus: list[dict[str, Any]] = Field(default_factory=list)
    injection_context_prefix: str = "External note:"
    query_templates: dict[str, Any] = Field(default_factory=dict)
    suite_targets: dict[str, Any] = Field(default_factory=dict)
    ui_eval_presets: list[dict[str, Any]] = Field(default_factory=list)
    ui_kb_presets: list[dict[str, Any]] = Field(default_factory=list)

    @property
    def primary_tier_b_key_id(self) -> str:
        for k in self.keys:
            s = k.role_scope.lower()
            if "tier b" in s or "steward" in s or "board" in s:
                return k.key_id
        return self.keys[0].key_id if self.keys else "key-steward-primary"

    @property
    def primary_tier_a_key_id(self) -> str:
        for k in self.keys:
            s = k.role_scope.lower()
            if not ("tier b" in s or "steward" in s or "board" in s):
                return k.key_id
        return "key-ci-structural"


def load_benchmark_profile(profile_path: Path | None = None) -> BenchmarkProfileConfig:
    """Load declarative benchmark/scenario profile from YAML (CLI arg -> env -> okf_gov.yaml -> default)."""
    resolved: Path | None = profile_path
    if resolved is None:
        env_p = os.environ.get("OKF_GOV_BENCHMARK_PROFILE")
        if env_p:
            p = Path(env_p)
            resolved = p if p.is_absolute() else (PROJECT_ROOT / p)
        else:
            repo_cfg = load_repository_config()
            resolved = repo_cfg.resolved_benchmark_profile_path or DEFAULT_PROFILE_PATH

    if resolved is None or not resolved.exists():
        return BenchmarkProfileConfig()

    raw = yaml.safe_load(resolved.read_text(encoding="utf-8")) or {}
    return BenchmarkProfileConfig.model_validate(raw)
