"""Declarative Benchmark & Scenario Profile loader, lineage, and version discovery for OKF-Gov Alpha."""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from okf_gov.core.config import (
    PROJECT_ROOT,
    RepositoryKeyConfig,
    load_repository_config,
)

DEFAULT_PROFILES_DIR = PROJECT_ROOT / "config" / "profiles"
DEFAULT_PROFILE_PATH = DEFAULT_PROFILES_DIR / "enterprise_credit_alpha.yaml"
_TRAILING_VERSION_RE = re.compile(r"(?:__v|-v)\d+$", re.IGNORECASE)


class ProfileImmutabilityError(ValueError):
    """Raised when an operation attempts to overwrite an existing immutable benchmark profile."""


class StatisticalReadinessSpec(BaseModel):
    """Configurable 3D statistical power thresholds separating Evaluators from Benchmarks."""

    min_distinct_concepts_valid: int = 5
    min_distinct_domains_valid: int = 2
    min_multiversion_concepts_valid: int = 1
    min_stratified_queries_valid: int = 30
    min_per_stratum_queries_valid: int = 4
    min_distinct_concepts_preprint: int = 8
    min_total_concepts_preprint: int = 50
    min_distinct_domains_preprint: int = 3
    min_stratified_queries_preprint: int = 50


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
    family_id: str = ""
    version: int = 1
    version_label: str = "v1"
    created_at: str = ""
    created_by: str = ""
    parent_profile_id: str | None = None
    parent_profile_path: str | None = None
    parent_profile_sha256: str | None = None
    changelog_summary: str = ""
    allow_query_padding: bool | None = None
    use_default_injection_subset: bool = True
    language: str = "en"
    statistical_thresholds: StatisticalReadinessSpec = Field(
        default_factory=StatisticalReadinessSpec
    )
    canonical_domain: str = "local.okf"
    steward_id: str = "steward@local.okf"
    steward_actor: str = ""
    producer_id: str = "okf-gov-ingestion-skill"
    okf_version: str = "0.2"
    bundle_title: str = ""
    bundle_description: str = ""
    bundle_license: str = ""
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
    bigquery_eval: dict[str, Any] = Field(default_factory=dict)

    @property
    def effective_family_id(self) -> str:
        raw = (self.family_id or "").strip()
        if raw:
            return normalize_profile_slug(raw)
        stripped = _TRAILING_VERSION_RE.sub("", (self.profile_id or "custom").strip())
        return normalize_profile_slug(stripped or self.profile_id or "custom")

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


def normalize_profile_slug(raw: str) -> str:
    """Normalize a benchmark family or profile identifier into a safe lowercase slug."""
    slug = re.sub(r"[^a-z0-9_-]+", "-", (raw or "").strip().lower()).strip("-_")
    return slug or "custom-benchmark"


def compute_profile_file_sha256(path: Path) -> str:
    """Return the lowercase hex SHA-256 digest of a profile YAML file on disk."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def discover_profile_files(profiles_dir: Path | None = None) -> list[Path]:
    """Return sorted profile YAML paths in ``profiles_dir`` (defaults to ``config/profiles``)."""
    root = profiles_dir or DEFAULT_PROFILES_DIR
    if not root.exists():
        return []
    files = [
        p
        for p in sorted(root.iterdir())
        if p.is_file() and p.suffix.lower() in (".yaml", ".yml")
    ]
    return files


def resolve_benchmark_profile_by_id(
    profile_id_or_path: str,
    profiles_dir: Path | None = None,
) -> tuple[Path, BenchmarkProfileConfig]:
    """Resolve a benchmark profile by ``profile_id``, filename stem, or explicit path."""
    raw = (profile_id_or_path or "").strip()
    if not raw:
        raise FileNotFoundError("Empty benchmark profile identifier.")

    cand_path = Path(raw)
    if cand_path.is_file():
        return cand_path.resolve(), load_benchmark_profile(cand_path)
    if not cand_path.is_absolute():
        rel_proj = PROJECT_ROOT / cand_path
        if rel_proj.is_file():
            return rel_proj.resolve(), load_benchmark_profile(rel_proj)
        if profiles_dir is not None:
            rel_prof = profiles_dir / cand_path
            if rel_prof.is_file():
                return rel_prof.resolve(), load_benchmark_profile(rel_prof)

    search_files = discover_profile_files(profiles_dir)
    if profiles_dir is not None and DEFAULT_PROFILE_PATH.is_file() and DEFAULT_PROFILE_PATH not in search_files:
        search_files = [*search_files, DEFAULT_PROFILE_PATH]

    for fpath in search_files:
        prof = load_benchmark_profile(fpath)
        if prof.profile_id == raw or fpath.stem == raw or fpath.name == raw:
            return fpath.resolve(), prof

    raise FileNotFoundError(f"Benchmark profile not found: {profile_id_or_path}")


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
