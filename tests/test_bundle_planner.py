"""Tests for OKF v0.3 Bundle Planner: metadata cascade, date inference, recursive size-bounded topic splitting, API, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import okf_gov.agents.adk_model as adk_model_mod
from okf_gov.api.app import create_app
from okf_gov.artifacts.bundle_planner import (
    BundleBuildSpec,
    BundleSizeBudget,
    ConceptMetadataInput,
    infer_date_from_text,
    is_future_iso_date,
    normalize_date_to_iso_utc,
    plan_bundle_concepts,
    sanitize_custom_metadata,
)
from okf_gov.cli import main as cli_main
from okf_gov.core.conformance import lint_okf_bundle
from okf_gov.core.ledger import compute_markdown_bytes_sha256
from okf_gov.routing.selective_router import count_tokens


def test_date_normalization_inference_and_custom_metadata_purity() -> None:
    assert normalize_date_to_iso_utc("2026-10-15") == "2026-10-15T00:00:00Z"
    assert normalize_date_to_iso_utc("2026-08") == "2026-08-01T00:00:00Z"
    assert normalize_date_to_iso_utc("Q4 2026") == "2026-10-01T00:00:00Z"
    assert normalize_date_to_iso_utc("2026-Q2") == "2026-04-01T00:00:00Z"
    assert normalize_date_to_iso_utc("15/10/2026") == "2026-10-15T00:00:00Z"
    assert normalize_date_to_iso_utc("") is None
    with pytest.raises(ValueError):
        normalize_date_to_iso_utc("not-a-date")

    assert infer_date_from_text("2026-09-12_platform_release.md")[0] == "2026-09-12T00:00:00Z"
    assert infer_date_from_text("Atualização de Outubro de 2026")[0] == "2026-10-01T00:00:00Z"
    assert infer_date_from_text("Launch announcement: 14 November 2026")[0] == "2026-11-14T00:00:00Z"
    assert infer_date_from_text("Quarterly review Q3 2025")[0] == "2025-07-01T00:00:00Z"
    assert is_future_iso_date("2099-01-01T00:00:00Z") is True
    assert is_future_iso_date("2024-01-01T00:00:00Z") is False

    cleaned = sanitize_custom_metadata(
        {"release_channel": "ga", "x-vendor-tier": "enterprise", "x_legacy_flag": True}
    )
    assert cleaned == {
        "x-okfgov-release-channel": "ga",
        "x-vendor-tier": "enterprise",
        "x-okfgov-legacy-flag": True,
    }
    for forbidden in ("content_sha256", "usage_count", "ed25519_signature", "last_delta_id"):
        with pytest.raises(ValueError):
            sanitize_custom_metadata({forbidden: "bad"})


def test_recursive_split_respects_max_tokens_and_preserves_verbatim_and_tables() -> None:
    para = (
        "Enterprise deployment guidelines require deterministic audit trails, "
        "strict provenance tagging, and clear model lifecycle tracking across regions. "
    )
    big_table = (
        "| Model | Release Date | Context Window |\n"
        "| --- | --- | --- |\n"
        "| Model Alpha | 2026-05-01 | 1M |\n"
        "| Model Beta | 2026-09-15 | 2M |\n"
    )
    big_code = "```yaml\nstatus: stable\nmax_retries: 3\n```\n"
    huge_md = (
        "---\ntype: Release Notes\ntitle: Platform Mega Guide\nstatus: stable\n---\n\n"
        "## Giant Overview Section\n\n"
        + "\n\n".join(f"Paragraph {i}: {para * 4}" for i in range(1, 16))
        + f"\n\n{big_table}\n\n{big_code}\n\n"
        "## Security Guardrails\n\n"
        "Model Armor policies enforce input sanitization and zero-trust boundaries across endpoints.\n\n"
        "## Model Releases — October 2026\n\n"
        "In October 2026, Model Helium and Model Titan launched as flagship releases.\n"
    )
    base_trace = {
        "filename": "platform_mega_guide.md",
        "source_format": "markdown",
        "title": "Platform Mega Guide",
        "concept_type": "Release Notes",
        "markdown_draft": huge_md,
        "warnings": [],
    }
    spec = BundleBuildSpec(
        defaults=ConceptMetadataInput(author="Platform Team", tags=["platform"]),
        size_budget=BundleSizeBudget(
            target_concept_tokens=450,
            max_concept_tokens=700,
            min_concept_tokens=100,
            separate_distinct_topics=True,
        ),
        split_by_topics=True,
        use_llm_structuring=False,
    )
    traces, report = plan_bundle_concepts([base_trace], spec)

    assert report.proposed_concept_count >= 4
    assert report.max_tokens_observed <= 700, f"Exceeded cap: {report.max_tokens_observed}"
    assert "security" in report.directories
    assert "models" in report.directories

    # 100% verbatim preservation & intact Markdown table/code fence
    all_bodies = "\n\n".join(tr["markdown_draft"] for tr in traces)
    for i in range(1, 16):
        assert f"Paragraph {i}:" in all_bodies
    assert big_table.strip() in all_bodies
    assert "```yaml\nstatus: stable\nmax_retries: 3\n```" in all_bodies
    assert "Model Helium and Model Titan" in all_bodies
    assert all(count_tokens(tr["markdown_draft"]) <= 700 for tr in traces)

    # Content-inferred date captured specifically on the October 2026 model section
    model_concept = next(c for c in report.concepts if "October 2026" in c.title and c.subfolder == "models")
    assert model_concept.effective_from == "2026-10-01T00:00:00Z"
    assert model_concept.date_origin == "content_inferred"


def test_post_llm_enforcer_splits_oversized_llm_groupings(monkeypatch: pytest.MonkeyPatch) -> None:
    para = "Detailed specification clause describing strict runtime safety checks and rollback guarantees. " * 20
    doc_md = (
        "---\ntype: Spec\ntitle: Combined Spec\nstatus: stable\n---\n\n"
        f"## Topic Alpha\n\n{para}\n\n"
        f"## Topic Beta\n\n{para}\n\n"
        f"## Topic Gamma\n\n{para}\n"
    )
    base_trace = {
        "filename": "combined_spec.md",
        "source_format": "markdown",
        "title": "Combined Spec",
        "concept_type": "Spec",
        "markdown_draft": doc_md,
        "warnings": [],
    }

    # Mock LLM intentionally tries to dump all 3 blocks into 1 oversized concept and omits nothing
    def _fake_llm(*args, **kwargs):
        return json.dumps(
            {
                "rationale": "Merged everything blindly",
                "concepts": [
                    {
                        "subfolder": "specs",
                        "slug": "everything_together",
                        "title": "Everything Together",
                        "concept_type": "Spec",
                        "description": "Giant merged concept",
                        "tags": ["merged"],
                        "block_ids": ["B1", "B2", "B3"],
                    }
                ],
            }
        )

    monkeypatch.setattr(adk_model_mod, "generate_live_text", _fake_llm)
    spec = BundleBuildSpec(
        size_budget=BundleSizeBudget(target_concept_tokens=400, max_concept_tokens=600, min_concept_tokens=100),
        use_llm_structuring=True,
        split_by_topics=True,
    )
    traces, report = plan_bundle_concepts([base_trace], spec)

    assert report.oversized_splits_applied >= 1
    assert report.proposed_concept_count >= 2
    assert report.max_tokens_observed <= 600
    assert all(tr["okf_tokens"] <= 600 for tr in traces)
    joined = "\n".join(tr["markdown_draft"] for tr in traces)
    assert "Topic Alpha" in joined and "Topic Beta" in joined and "Topic Gamma" in joined


def test_sandbox_analyze_and_build_propagate_metadata_and_pit_dates(tmp_path: Path) -> None:
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    doc_a = (
        "# Alpha Launch Notes\n\n"
        "Alpha model launched on 2025-06-15 with 1M context window.\n"
    ).encode("utf-8")
    doc_b = (
        "# Beta Launch Notes\n\n"
        "Beta model launched with improved tool calling and streaming.\n"
    ).encode("utf-8")

    # 1. Dry-run analyze endpoint
    an_res = client.post(
        "/api/architecture/sandbox/analyze",
        files=[
            ("files", ("alpha_launch.md", doc_a, "text/markdown")),
            ("files", ("2026-08-20_beta_launch.md", doc_b, "text/markdown")),
        ],
        data={
            "bundle_metadata": json.dumps(
                {
                    "author": "Release Team",
                    "tags": ["releases"],
                    "custom_metadata": {"channel": "ga"},
                }
            ),
            "file_metadata": json.dumps({}),
            "split_by_headings": "true",
            "use_llm_structuring": "false",
            "max_concept_tokens": "650",
        },
    )
    assert an_res.status_code == 200, an_res.text
    plan = an_res.json()
    assert plan["proposed_concept_count"] == 2
    assert plan["max_tokens_observed"] <= 650
    by_src = {c["source_files"][0]: c for c in plan["concepts"]}
    assert by_src["alpha_launch.md"]["effective_from"] == "2025-06-15T00:00:00Z"
    assert by_src["alpha_launch.md"]["date_origin"] == "content_inferred"
    assert by_src["2026-08-20_beta_launch.md"]["effective_from"] == "2026-08-20T00:00:00Z"
    assert by_src["2026-08-20_beta_launch.md"]["date_origin"] == "filename"

    # 2. Build with concept_overrides overriding alpha_launch's date and tags
    alpha_cid = by_src["alpha_launch.md"]["concept_id"]
    bld_res = client.post(
        "/api/architecture/sandbox/build",
        files=[
            ("files", ("alpha_launch.md", doc_a, "text/markdown")),
            ("files", ("2026-08-20_beta_launch.md", doc_b, "text/markdown")),
        ],
        data={
            "bundle_metadata": json.dumps(
                {
                    "author": "Release Team",
                    "tags": ["releases"],
                    "custom_metadata": {"channel": "ga"},
                }
            ),
            "concept_overrides": json.dumps(
                {
                    alpha_cid: {
                        "effective_from": "2025-07-01",
                        "tags": ["override-tag"],
                    }
                }
            ),
            "split_by_headings": "true",
            "use_llm_structuring": "false",
            "max_concept_tokens": "650",
        },
    )
    assert bld_res.status_code == 200, bld_res.text
    built = bld_res.json()
    assert built["verified"] is True, built["verification_errors"]
    assert built["size_diagnostics"]["max_tokens_observed"] <= 650

    alpha_meta = next(
        m for m in built["concept_debugger_map"].values() if m["filename"] == "alpha_launch.md"
    )
    assert alpha_meta["delta_record"]["effective_from"] == "2025-07-01T00:00:00Z"
    assert "override-tag" in alpha_meta["frontmatter"].get("tags", [])
    assert alpha_meta["frontmatter"].get("x-okfgov-channel") == "ga"


def test_cli_import_kbs_dry_run_plan_and_topic_split(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    src_dir = tmp_path / "src_docs"
    tgt_dir = tmp_path / "tgt_repo"
    src_dir.mkdir()
    (src_dir / "models_changelog.md").write_text(
        "## Model One\n\n" + ("Details about Model One architecture and deployment. " * 25) + "\n\n"
        "## Model Two\n\n" + ("Details about Model Two benchmarks and safety controls. " * 25) + "\n",
        encoding="utf-8",
    )

    rc_dry = cli_main(
        [
            "import-kbs",
            "--source", str(src_dir),
            "--target", str(tgt_dir),
            "--split-by-topics",
            "--max-concept-tokens", "600",
            "--effective-from", "2026-10-15",
            "--author", "CLI Author",
            "--tags", "cli,release",
            "--dry-run-plan",
        ]
    )
    assert rc_dry == 0
    dry_out = json.loads(capsys.readouterr().out)
    assert dry_out["proposed_concept_count"] >= 2
    assert dry_out["max_tokens_observed"] <= 600
    assert not tgt_dir.exists()

    rc_imp = cli_main(
        [
            "import-kbs",
            "--source", str(src_dir),
            "--target", str(tgt_dir),
            "--split-by-topics",
            "--max-concept-tokens", "600",
            "--effective-from", "2026-10-15",
            "--author", "CLI Author",
            "--tags", "cli,release",
            "--bootstrap-sign",
        ]
    )
    assert rc_imp == 0
    imp_out = json.loads(capsys.readouterr().out)
    assert imp_out["verified"] is True
    assert imp_out["committed_count"] >= 2
    lint_rep = lint_okf_bundle(tgt_dir, strict_v03=False)
    assert lint_rep.conformant is True, lint_rep.issues


def test_architect_model_config_and_health_endpoint(tmp_path: Path) -> None:
    from okf_gov.core.config import load_llm_config

    cfg = load_llm_config()
    assert cfg.model == "gemini-4-hydrogen"
    assert cfg.resolved_architect_model == "gemini-4-neon"
    assert "gemini-4-neon" in cfg.available_models

    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    llm_info = res.json()["llm_config"]
    assert llm_info["model"] == "gemini-4-hydrogen"
    assert llm_info["architect_model"] == "gemini-4-neon"
    assert "gemini-4-neon" in llm_info["available_models"]


def test_duplicate_heading_collapsed_emoji_stripped_and_no_boilerplate(tmp_path: Path) -> None:
    from okf_gov.api.architecture_sandbox import compute_structural_extraction_trace

    raw_md = (
        "# 🚀 Gemini Enterprise Agent Platform\n\n"
        "## 🚀 Gemini Enterprise Agent Platform\n\n"
        "### 🛠️ Core Runtime & ADK Orchestration\n\n"
        "The Agent Runtime runs multi-agent workflows with deterministic tool schemas, "
        "streaming SSE checkpoints, and strict IAM session isolation across global regions.\n"
    ).encode("utf-8")

    base_trace = compute_structural_extraction_trace(
        "novidades_google_ai_30-11-2026.md", raw_md
    )
    assert base_trace["markdown_draft"].count("Gemini Enterprise Agent Platform\n\n## 🚀 Gemini Enterprise Agent Platform") == 0
    assert "🚀" not in base_trace["title"]

    traces, report = plan_bundle_concepts(
        [base_trace],
        BundleBuildSpec(split_by_topics=True, use_llm_structuring=False, use_embeddings_clustering=True),
        is_preview=True,
    )
    assert len(traces) == 1
    c = report.concepts[0]
    assert "🚀" not in c.title
    assert "🛠️" not in c.title
    assert "🚀" not in c.description
    assert "Atomic concept extracted from" not in c.description
    assert "Agent Runtime" in c.description or "multi-agent" in c.description
    # Markdown body stays verbatim (emoji preserved inside body heading!)
    body = traces[0]["markdown_draft"].split("---", 2)[2]
    assert "🛠️" in body


def test_empty_heading_flagging_and_discard_curation(tmp_path: Path) -> None:
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    md_bytes = (
        "## Real Substantive Feature\n\n"
        "Detailed documentation explaining the new vector indexing pipeline with 384-dimensional "
        "Matryoshka embeddings, SQLite WAL caching, and hybrid reciprocal rank fusion scoring. "
        "It supports deterministic offline testing and persistent point-in-time retrieval audits.\n\n"
        "## Trailing Empty Wrapper\n"
    ).encode("utf-8")

    an_res = client.post(
        "/api/architecture/sandbox/analyze",
        files=[("files", ("release_notes.md", md_bytes, "text/markdown"))],
        data={"split_by_headings": "true", "use_llm_structuring": "false"},
    )
    assert an_res.status_code == 200, an_res.text
    plan = an_res.json()
    assert plan["proposed_concept_count"] == 2
    empty_c = next(c for c in plan["concepts"] if c["quality_flag"] == "empty_or_heading_only")
    real_c = next(c for c in plan["concepts"] if c["quality_flag"] == "ok")
    assert empty_c["recommended_include"] is False
    assert real_c["recommended_include"] is True
    assert empty_c["body_preview"]

    bld_res = client.post(
        "/api/architecture/sandbox/build",
        files=[("files", ("release_notes.md", md_bytes, "text/markdown"))],
        data={
            "split_by_headings": "true",
            "use_llm_structuring": "false",
            "excluded_concept_ids": json.dumps([empty_c["concept_id"]]),
        },
    )
    assert bld_res.status_code == 200, bld_res.text
    built = bld_res.json()
    assert built["verified"] is True, built["verification_errors"]
    assert built["concept_count"] == 1
    assert built["size_diagnostics"]["discarded_count"] == 1


def test_embeddings_clustering_flags_near_duplicate_blocks() -> None:
    from okf_gov.api.architecture_sandbox import compute_structural_extraction_trace

    dup_body = (
        "Enterprise Model Armor screening inspects inbound prompts and outbound LLM responses "
        "for indirect prompt injection attacks using Unicode NFKC normalization and SHA-256 caching."
    )
    raw_md = (
        f"## Security Guardrails Alpha\n\n{dup_body}\n\n"
        f"## Security Guardrails Beta\n\n{dup_body}\n"
    ).encode("utf-8")
    bt = compute_structural_extraction_trace("security_dup.md", raw_md)
    _, report = plan_bundle_concepts(
        [bt],
        BundleBuildSpec(split_by_topics=True, use_llm_structuring=False, use_embeddings_clustering=True),
        is_preview=True,
    )
    flags = [c.quality_flag for c in report.concepts]
    assert "near_duplicate" in flags
    dup_c = next(c for c in report.concepts if c.quality_flag == "near_duplicate")
    assert dup_c.recommended_include is False
    assert "cosine=" in dup_c.quality_reason


def test_batched_llm_architect_max_tokens_and_model_fallback(monkeypatch) -> None:
    import okf_gov.agents.adk_model as adk_model_mod
    from okf_gov.api.architecture_sandbox import compute_structural_extraction_trace

    # Build 18 substantive sections so batching (<=16 blocks/batch) creates >= 2 batches
    sections = []
    for i in range(1, 19):
        sections.append(
            f"## Distinct Service Topic {i}\n\n"
            f"Service topic {i} describes dedicated runtime configuration, latency targets of {100 + i}ms, "
            f"and automated rollback policies for regional production traffic.\n"
        )
    bt = compute_structural_extraction_trace("big_catalog.md", "\n".join(sections).encode("utf-8"))

    calls: list[dict[str, Any]] = []

    def fake_generate(prompt: str, *, system_instruction=None, model_name=None, temperature=0.0, max_tokens=1024, json_mode=False):
        calls.append({"model_name": model_name, "max_tokens": max_tokens, "prompt": prompt})
        if model_name == "gemini-4-neon":
            raise RuntimeError("Simulated primary architect timeout")
        # Extract block IDs referenced in this batch's prompt JSON
        import re as _re
        bids = list(dict.fromkeys(_re.findall(r'"block_id":\s*"(B\d+)"', prompt)))
        concepts = [
            {
                "subfolder": "operations",
                "slug": f"svc_topic_{bid.lower()}",
                "title": f"Service Topic {bid}",
                "concept_type": "Service Spec",
                "description": f"Dedicated runtime specification and rollback policy for block {bid}.",
                "tags": ["operations", bid.lower()],
                "quality_verdict": "keep",
                "quality_reason": "",
                "block_ids": [bid],
            }
            for bid in bids
        ]
        return json.dumps({"rationale": "Fallback batch succeeded.", "concepts": concepts})

    monkeypatch.setattr(adk_model_mod, "generate_live_text", fake_generate)

    traces, report = plan_bundle_concepts(
        [bt],
        BundleBuildSpec(split_by_topics=True, use_llm_structuring=True, use_embeddings_clustering=True),
        is_preview=True,
    )
    assert report.mode == "llm_semantic_architect"
    assert report.architect_model_used == "gemini-4-hydrogen"
    assert report.warning is None
    assert len(traces) == 18
    # First call tried gemini-4-neon, then fell back to gemini-4-hydrogen across >= 2 batches
    assert any(c["model_name"] == "gemini-4-neon" for c in calls)
    fb_calls = [c for c in calls if c["model_name"] == "gemini-4-hydrogen"]
    assert len(fb_calls) >= 2
    assert all(c["max_tokens"] >= 16384 for c in calls)
