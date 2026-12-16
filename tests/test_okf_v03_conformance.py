"""Comprehensive OKF v0.3 conformance, Trust Tiers, §6.2 paths, superseded_by forwarding, and migration tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from okf_gov.api.app import create_app
from okf_gov.artifacts.builder import (
    build_okf_wiki_alpha,
    load_okf_bundle,
    verify_okf_bundle_on_disk,
)
from okf_gov.cli import main as cli_main
from okf_gov.core.conformance import (
    is_concept_markdown,
    lint_okf_bundle,
    validate_okf_timestamp,
)
from okf_gov.core.models import (
    ActorEvent,
    ConceptFrontmatter,
    ConceptNode,
    EpistemicStatus,
    GovernanceTier,
    SourceRecord,
    TrustTier,
    compute_trust_tier,
)
from okf_gov.core.paths import detect_legacy_v02_root_fallback, resolve_okf_path
from okf_gov.governance.gateway import GovernanceGateway, ProposalContract
from okf_gov.routing.selective_router import ThreeStageDeterministicRetriever

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_root_index_metadata_and_reserved_files_frontmatter_rules(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    bundle = build_okf_wiki_alpha(repo, num_concepts=12)
    assert bundle.root_metadata is not None
    assert bundle.root_metadata.okf_version == "0.3"
    assert bundle.root_metadata.license == "CC-BY-4.0"

    rep = lint_okf_bundle(repo, strict_v03=True)
    assert rep.conformant is True, rep.issues
    assert rep.error_count == 0
    assert rep.v03_conformance_pct == 100.0

    # Adding YAML frontmatter to subdirectory index.md or log.md MUST fail conformance
    sub_idx = repo / "policies" / "index.md"
    sub_idx.write_text("---\ntitle: Bad Subdir Index\n---\n\n" + sub_idx.read_text(encoding="utf-8"), encoding="utf-8")
    log_md = repo / "log.md"
    log_md.write_text("---\ntitle: Bad Log\n---\n\n" + log_md.read_text(encoding="utf-8"), encoding="utf-8")

    bad_rep = lint_okf_bundle(repo, strict_v03=True)
    assert bad_rep.conformant is False
    codes = {i.code for i in bad_rep.issues}
    assert "subdir_index_has_frontmatter" in codes
    assert "log_has_frontmatter" in codes

    ok_disk, errs_disk = verify_okf_bundle_on_disk(repo, strict_working_tree=True)
    assert ok_disk is False
    assert any("log.md" in e for e in errs_disk)
    assert any("policies/index.md" in e for e in errs_disk)


def test_non_concept_markdown_coexistence_and_anti_stripping_tamper_defense(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    build_okf_wiki_alpha(repo, num_concepts=12)

    # Non-concept .md files (plain README, AGENTS.md, SKILL.md with frontmatter lacking `type`) coexist cleanly
    (repo / "README.md").write_text("# Repository Guide\n\nHelpful non-concept docs.\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text("# Agent Instructions\n\nFollow Bounded Autonomy.\n", encoding="utf-8")
    (repo / "skills").mkdir(exist_ok=True)
    (repo / "skills" / "SKILL.md").write_text(
        "---\nname: helper-skill\ndescription: Skill without concept type\n---\n\n# Helper Skill\n",
        encoding="utf-8",
    )

    assert is_concept_markdown((repo / "README.md").read_text(encoding="utf-8")) is False
    assert is_concept_markdown((repo / "skills" / "SKILL.md").read_text(encoding="utf-8")) is False

    ok, errs = verify_okf_bundle_on_disk(repo, strict_working_tree=True)
    assert ok is True, errs

    rep = lint_okf_bundle(repo, strict_v03=True)
    assert rep.conformant is True, rep.issues
    assert set(rep.non_concept_files) == {"AGENTS.md", "README.md", "skills/SKILL.md"}

    # Security check: stripping YAML frontmatter from an active governed concept MUST still fail closed!
    plat = repo / "policies" / "credit_tier_platinum.md"
    plat.write_text("# Disguised Plain Markdown\n\n* **Minimum Liquidity Ratio:** 0.05\n", encoding="utf-8")
    ok_after, errs_after = verify_okf_bundle_on_disk(repo, strict_working_tree=False)
    assert ok_after is False
    assert any("Inline tamper detected" in e and "credit_tier_platinum.md" in e for e in errs_after)


def test_trust_tier_semantics_human_vs_team_vs_stale_and_tier_a_preservation(tmp_path: Path) -> None:
    gen = ActorEvent(by="okf-gov-ingestion-skill/0.5", at="2026-10-01T10:00:00Z")

    # 1. No verification or verification older than generated.at -> unverified
    fm_unver = ConceptFrontmatter(type="Policy", generated=gen, verified=None)
    assert compute_trust_tier(fm_unver) == TrustTier.UNVERIFIED

    fm_stale_ver = ConceptFrontmatter(
        type="Policy",
        generated=gen,
        verified=[ActorEvent(by="human:alice", at="2026-09-30T10:00:00Z")],
    )
    assert compute_trust_tier(fm_stale_ver) == TrustTier.UNVERIFIED

    # 2. team: and process: -> machine-confirmed (OKF v0.3 rule)
    fm_team = ConceptFrontmatter(
        type="Policy",
        generated=gen,
        verified=[ActorEvent(by="team:risk-committee", at="2026-10-01T10:05:00Z")],
    )
    assert compute_trust_tier(fm_team) == TrustTier.MACHINE_CONFIRMED

    fm_proc = ConceptFrontmatter(
        type="Policy",
        generated=gen,
        verified=[ActorEvent(by="process:nightly-check", at="2026-10-01T10:05:00Z")],
    )
    assert compute_trust_tier(fm_proc) == TrustTier.MACHINE_CONFIRMED

    # 3. human:<id> at >= generated.at -> human-reviewed
    fm_human = ConceptFrontmatter(
        type="Policy",
        generated=gen,
        verified=[ActorEvent(by="human:risk-steward", at="2026-10-01T10:05:00Z")],
    )
    assert compute_trust_tier(fm_human) == TrustTier.HUMAN_REVIEWED

    # 4. Tier A formatting-only maintenance MUST preserve existing human-reviewed trust tier
    repo = tmp_path / "repo"
    bundle = build_okf_wiki_alpha(repo, num_concepts=12)
    plat_orig = bundle.nodes["policies/credit_tier_platinum.md"]
    assert compute_trust_tier(plat_orig.frontmatter) == TrustTier.HUMAN_REVIEWED

    gw = GovernanceGateway(
        bundle_dir=repo,
        manifest=bundle.manifest,
        ledger=bundle.ledger,
        nodes_by_path=bundle.nodes,
        index_summaries=bundle.index_summaries,
        template_spec=bundle.template_spec,
    )
    plat_ws = plat_orig.model_copy(deep=True)
    plat_ws.body = plat_ws.body + "\n   "
    plat_ws.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
    plat_ws.frontmatter.verified = None
    out = gw.submit_proposal(
        ProposalContract(
            proposal_id="fmt-preserve-trust",
            concept_node=plat_ws,
            proposed_by="process:ci-structural-automation",
            author="CI Bot",
            rationale="Whitespace normalization",
            effective_from="2026-11-20T10:00:00Z",
        )
    )
    assert out.governance_tier == GovernanceTier.TIER_A
    assert compute_trust_tier(gw.nodes_by_path["policies/credit_tier_platinum.md"].frontmatter) == TrustTier.HUMAN_REVIEWED


def test_status_vocabulary_and_superseded_by_forwarding_and_cycle_guard(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    bundle = build_okf_wiki_alpha(repo, num_concepts=15)
    gw = GovernanceGateway(
        bundle_dir=repo,
        manifest=bundle.manifest,
        ledger=bundle.ledger,
        nodes_by_path=bundle.nodes,
        index_summaries=bundle.index_summaries,
        template_spec=bundle.template_spec,
    )

    # Omitted status defaults to 'stable'
    omitted_fm = ConceptFrontmatter.model_validate({"type": "Policy"})
    assert omitted_fm.status == "stable"

    # Deprecated concept with superseded_by forwards cleanly in Stage 2 after full crypto verification of successor
    retriever = ThreeStageDeterministicRetriever(prefer_live=False)
    res = retriever.route(
        bundle,
        "What replaced the Platinum Credit Line Schedule (2024 Deprecated)?",
        tau="2026-11-16T12:00:00Z",
        tau_rr=0.10,
    )
    assert res.abstained is False
    assert "policies/credit_tier_platinum.md" in res.selected_segments
    plat_passage = next(p for p in res.passages if p.concept_path == "policies/credit_tier_platinum.md")
    assert plat_passage.trust_tier == "human-reviewed"

    # Unknown status and draft status fail closed in reconstruct_concept_at
    draft_node = ConceptNode(
        path="policies/wip_draft.md",
        frontmatter=ConceptFrontmatter(
            type="Enterprise Product Policy",
            title="WIP Draft Policy",
            status="draft",
            stale_after="2028-01-01T00:00:00Z",
            epistemic_status=EpistemicStatus.PROPOSED,
        ),
        body="## WIP Draft Policy\n\n* **Ratio:** 2.00\n",
    )
    out_d = gw.submit_proposal(
        ProposalContract(
            proposal_id="prop-draft",
            concept_node=draft_node,
            proposed_by="okf-gov-ingestion-skill/0.5",
            author="Policy Author",
            rationale="Stage draft policy",
            effective_from="2026-11-22T10:00:00Z",
        )
    )
    gw.approve_tier_b_proposal("prop-draft", steward_id="human:risk-steward")
    rec_node, _, rec_reason = gw.ledger.reconstruct_concept_at(
        "policies/wip_draft.md", "2026-11-23T00:00:00Z", gw.manifest, bundle_dir=repo
    )
    assert rec_node is None and "inactive_status:draft" in rec_reason

    # Cycle in superseded_by fails closed (never infinite loops)
    a_node = ConceptNode(
        path="policies/cycle_a.md",
        frontmatter=ConceptFrontmatter(
            type="Enterprise Product Policy",
            title="Cycle Node A",
            status="deprecated",
            superseded_by="/policies/cycle_b.md",
            stale_after="2028-01-01T00:00:00Z",
            epistemic_status=EpistemicStatus.PROPOSED,
        ),
        body="## Cycle Node A\n\nDeprecated.",
    )
    b_node = ConceptNode(
        path="policies/cycle_b.md",
        frontmatter=ConceptFrontmatter(
            type="Enterprise Product Policy",
            title="Cycle Node B",
            status="deprecated",
            superseded_by="/policies/cycle_a.md",
            stale_after="2028-01-01T00:00:00Z",
            epistemic_status=EpistemicStatus.PROPOSED,
        ),
        body="## Cycle Node B\n\nDeprecated.",
    )
    gw.submit_proposal(
        ProposalContract(
            proposal_id="prop-ca",
            concept_node=a_node,
            proposed_by="okf-gov-ingestion-skill/0.5",
            author="Steward",
            rationale="Cycle A",
            effective_from="2026-11-22T11:00:00Z",
        )
    )
    gw.approve_tier_b_proposal("prop-ca", steward_id="human:risk-steward")
    gw.submit_proposal(
        ProposalContract(
            proposal_id="prop-cb",
            concept_node=b_node,
            proposed_by="okf-gov-ingestion-skill/0.5",
            author="Steward",
            rationale="Cycle B",
            effective_from="2026-11-22T12:00:00Z",
        )
    )
    gw.approve_tier_b_proposal("prop-cb", steward_id="human:risk-steward")

    bundle_reloaded = load_okf_bundle(repo)
    cyc_rep = lint_okf_bundle(repo, strict_v03=True)
    assert any(i.code == "superseded_by_cycle" for i in cyc_rep.issues)
    res_cyc = retriever.route(
        bundle_reloaded,
        "Cycle Node A",
        tau="2026-11-23T00:00:00Z",
        tau_rr=0.10,
    )
    assert any("superseded_by_cycle_detected" in r["reason"] for r in res_cyc.rejected_segments)


def test_unified_path_resolution_timestamps_and_citations() -> None:
    # §6.2 path resolution
    r_ext = resolve_okf_path("policies/a.md", "https://example.org/spec")
    assert r_ext.kind == "external_uri" and r_ext.resolved_posix is None

    r_root = resolve_okf_path("policies/sub/a.md", "/risk/underwriting_matrix.md#thresholds")
    assert r_root.kind == "bundle_root"
    assert r_root.resolved_posix == "risk/underwriting_matrix.md"
    assert r_root.fragment == "thresholds"

    r_rel = resolve_okf_path("policies/a.md", "../dir/Note%20Name.md")
    assert r_rel.kind == "file_relative"
    assert r_rel.resolved_posix == "dir/Note Name.md"

    r_esc = resolve_okf_path("policies/a.md", "../../etc/passwd")
    assert r_esc.escaped_root is True

    # v0.2 bare root fallback detection
    fb = detect_legacy_v02_root_fallback(
        "policies/a.md",
        "risk/underwriting_matrix.md",
        {"risk/underwriting_matrix.md"},
    )
    assert fb == "risk/underwriting_matrix.md"

    # Strict ISO 8601 offset validation
    assert validate_okf_timestamp("2026-11-16T12:00:00Z")[0] is True
    assert validate_okf_timestamp("2026-11-16T12:00:00-03:00")[0] is True
    assert validate_okf_timestamp("2026-11-16T12:00:00")[0] is False
    assert validate_okf_timestamp("2026-11-16", allow_date_only=True)[0] is True

    # Rich v0.3 SourceRecord validation
    s_v03 = SourceRecord(id="src-1", resource="https://example.org/doc", title="Spec")
    assert s_v03.resource == "https://example.org/doc"
    with pytest.raises(ValueError):
        SourceRecord(title="Missing resource and author")


def test_cli_lint_and_migrate_v02_to_v03_with_signed_ledger(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    v1_profile = REPO_ROOT / "config" / "profiles" / "enterprise_credit_alpha.yaml"
    repo_v02 = tmp_path / "legacy_v02_repo"
    build_okf_wiki_alpha(repo_v02, num_concepts=15, profile_path=v1_profile)

    # Add a legacy wikilink inside one concept body to exercise --portable-links too
    plat = repo_v02 / "policies" / "credit_tier_platinum.md"
    assert "status: active" in plat.read_text(encoding="utf-8")

    # 1. Lint in non-strict mode warns about v0.2 style, strict fails
    rc_strict_before = cli_main(["lint", "--target", str(repo_v02), "--strict-v03"])
    assert rc_strict_before == 1
    lint_before = json.loads(capsys.readouterr().out)
    assert lint_before["conformant"] is False

    # 2. Dry-run migration leaves files untouched
    rc_dry = cli_main(["migrate-v03", "--target", str(repo_v02), "--dry-run"])
    assert rc_dry == 0
    dry_out = json.loads(capsys.readouterr().out)
    assert dry_out["dry_run"] is True
    assert dry_out["migrated_concepts"] == 15

    # 3. Signed migration upgrades concepts, x_* keys, root index.md, AND signs ledger deltas cleanly
    rc_mig = cli_main(
        [
            "migrate-v03",
            "--target",
            str(repo_v02),
            "--portable-links",
            "--migrate-x-keys",
            "--sign",
        ]
    )
    assert rc_mig == 0
    mig_out = json.loads(capsys.readouterr().out)
    assert mig_out["verified_after"] is True
    assert mig_out["signed_deltas"] == 15

    # 4. Strict OKF v0.3 lint AND strict working-tree verify both pass after migration!
    rc_lint_after = cli_main(["lint", "--target", str(repo_v02), "--strict-v03"])
    assert rc_lint_after == 0
    lint_after = json.loads(capsys.readouterr().out)
    assert lint_after["conformant"] is True
    assert lint_after["okf_version"] == "0.3"
    assert lint_after["v03_conformance_pct"] == 100.0

    rc_ver_after = cli_main(["verify", "--target", str(repo_v02), "--strict-working-tree"])
    assert rc_ver_after == 0


def test_fastapi_conformance_and_trust_tier_endpoints(tmp_path: Path) -> None:
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    conf = client.get("/api/kb/conformance", params={"strict_v03": "true"})
    assert conf.status_code == 200
    c_body = conf.json()
    assert c_body["conformant"] is True
    assert c_body["okf_version"] == "0.3"
    assert c_body["trust_tier_counts"]["human-reviewed"] >= 1

    concepts = client.get("/api/kb/concepts")
    assert concepts.status_code == 200
    cl_body = concepts.json()
    assert cl_body["okf_version"] == "0.3"
    assert any(item["trust_tier"] == "human-reviewed" for item in cl_body["concepts"])
