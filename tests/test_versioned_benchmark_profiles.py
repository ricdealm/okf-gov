"""Tests for Immutable Versioned Benchmark Profiles, 3D Statistical Readiness Gating, CLI/API, and Agent Plugin."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from okf_gov.api.app import create_app
from okf_gov.artifacts.importer import import_kb_directory, init_governed_repository
from okf_gov.cli import main as cli_main
from okf_gov.core.config import OkfRepositoryConfig, RepositoryKeyConfig, utc_plus_days_iso
from okf_gov.core.ledger import parse_concept_markdown
from okf_gov.core.models import ConceptNode
from okf_gov.core.profile import (
    DEFAULT_PROFILE_PATH,
    ProfileImmutabilityError,
    compute_profile_file_sha256,
    load_benchmark_profile,
)
from okf_gov.evaluation.benchmark import run_alpha_evaluation
from okf_gov.evaluation.profile_builder import (
    commit_profile_version_to_disk,
    compose_next_profile_version,
    evaluate_profile_statistical_readiness,
    list_benchmark_profiles_detailed,
    preview_kb_benchmark_contribution,
    synthesize_kb_benchmark_contribution,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_sample_node(path: str, title: str, ctype: str, key: str, val: str, extra: str = "") -> ConceptNode:
    body = f"## {title}\n\n* **{key}:** {val}\n{extra}".strip()
    raw = (
        f"---\ntype: {ctype}\ntitle: {title}\nstatus: active\n"
        f"stale_after: '2029-01-01T00:00:00Z'\n---\n\n{body}\n"
    )
    return parse_concept_markdown(path, raw, canonical_domain="finance.custom.org")


def test_extend_existing_profile_creates_immutable_v2_and_blocks_overwrite(tmp_path: Path) -> None:
    """Extending an existing benchmark MUST create vN+1 with parent SHA-256 and never overwrite v1."""
    prof_dir = tmp_path / "profiles"
    prof_dir.mkdir(parents=True)
    base_copy = prof_dir / "enterprise_credit_alpha.yaml"
    shutil.copy2(DEFAULT_PROFILE_PATH, base_copy)
    orig_bytes = base_copy.read_bytes()
    orig_sha = compute_profile_file_sha256(base_copy)

    new_node = _make_sample_node(
        "treasury/fx_hedging_limit.md",
        "FX Hedging Exposure Limit",
        "Treasury Policy",
        "Maximum Unhedged Exposure",
        "12.5%",
    )
    draft = synthesize_kb_benchmark_contribution(
        [new_node],
        base_profile=load_benchmark_profile(base_copy),
        author="Treasury Governance",
        rationale="Add FX Hedging Exposure Limit to benchmark suite",
        effective_from="2026-11-10T10:00:00Z",
        prefer_live=False,
    )
    v2_prof, v2_name, parent_path, parent_sha = compose_next_profile_version(
        draft,
        mode="extend_existing",
        base_profile_id="enterprise-credit-alpha",
        profiles_dir=prof_dir,
        changelog_summary="Added FX Hedging Exposure Limit KB",
        author_name="Treasury Governance",
    )
    assert v2_prof.version == 2
    assert v2_prof.parent_profile_id == "enterprise-credit-alpha"
    assert parent_sha == orig_sha
    assert parent_path == base_copy.resolve()

    saved = commit_profile_version_to_disk(v2_prof, v2_name, profiles_dir=prof_dir)
    v2_file = Path(saved["file_path"])
    assert v2_file.exists()
    assert v2_file.name == "enterprise_credit_alpha__v2.yaml"
    assert saved["parent_profile_sha256"] == orig_sha

    # Parent file must remain byte-for-byte untouched
    assert base_copy.read_bytes() == orig_bytes

    # Attempting to write the same filename again must fail closed with ProfileImmutabilityError
    with pytest.raises(ProfileImmutabilityError):
        commit_profile_version_to_disk(v2_prof, v2_name, profiles_dir=prof_dir)

    catalog = list_benchmark_profiles_detailed(prof_dir, active_profile_id=v2_prof.profile_id)
    v2_meta = next(p for p in catalog["profiles"] if p["profile_id"] == v2_prof.profile_id)
    assert v2_meta["lineage_verified"] is True
    assert v2_meta["statistical_readiness"]["tier"] == "preprint_grade"


def test_statistical_readiness_separates_evaluator_from_valid_benchmark_and_graduates(tmp_path: Path) -> None:
    """Verify neither 1 KB alone, 1 KB with v1->v2, nor 5 single-version KBs pass as Statistically Valid until ALL 3 axes meet minimums."""
    prof_dir = tmp_path / "profiles"
    prof_dir.mkdir(parents=True)
    repo_cfg = OkfRepositoryConfig(
        canonical_domain="custody.example.net",
        steward_id="custody-board@custody.example.net",
        producer_id="kb-plugin-v1",
        keys=[
            RepositoryKeyConfig(
                key_id="k-custody-steward",
                role_scope="Tier B Steward",
                valid_from="2025-01-01T00:00:00Z",
            ),
            RepositoryKeyConfig(
                key_id="k-custody-ci",
                role_scope="Tier A Structural Maintenance Only",
                valid_from="2025-01-01T00:00:00Z",
            ),
        ],
    )

    kb1_v1 = _make_sample_node(
        "policies/reserve_floor.md",
        "Custody Reserve Floor Policy",
        "Custody Policy",
        "Minimum Cash Reserve",
        "105%",
    )

    # (A) 1 KB -> v1 (Incubating / Evaluator Mode)
    d1 = synthesize_kb_benchmark_contribution(
        [kb1_v1],
        repo_config=repo_cfg,
        effective_from="2026-01-10T09:00:00Z",
        prefer_live=False,
    )
    p1, f1_name, _, _ = compose_next_profile_version(
        d1,
        mode="create_new",
        new_family_id="custody-bench",
        profiles_dir=prof_dir,
        repo_config=repo_cfg,
    )
    s1 = commit_profile_version_to_disk(p1, f1_name, profiles_dir=prof_dir)
    assert s1["statistical_readiness"]["tier"] == "incubating_evaluator"
    assert s1["statistical_readiness"]["statistically_powered"] is False
    assert s1["statistical_readiness"]["evaluator_submode"] == "single_or_small_kb_evaluator"

    # Creating the same new_family again must fail with ProfileImmutabilityError
    with pytest.raises(ProfileImmutabilityError):
        compose_next_profile_version(
            d1,
            mode="create_new",
            new_family_id="custody-bench",
            profiles_dir=prof_dir,
            repo_config=repo_cfg,
        )

    # Running full benchmark on v1 (1 KB) locks H1/H2 to False ("UNDERPOWERED")
    rep_v1 = run_alpha_evaluation(
        tmp_path / "art_v1",
        prefer_live=False,
        profile_path=Path(s1["file_path"]),
        save_report=True,
    )
    assert rep_v1.h1_validated is False
    assert rep_v1.h2_validated is False
    assert "UNDERPOWERED (EVALUATOR MODE" in rep_v1.to_markdown()

    # (B) Same 1 KB updated v1 -> v2 (Longitudinal Single-KB Evaluator — still underpowered!)
    kb1_v2 = _make_sample_node(
        "policies/reserve_floor.md",
        "Custody Reserve Floor Policy",
        "Custody Policy",
        "Minimum Cash Reserve",
        "118%",
    )
    d2 = synthesize_kb_benchmark_contribution(
        [kb1_v2],
        base_profile=load_benchmark_profile(Path(s1["file_path"])),
        repo_config=repo_cfg,
        effective_from="2026-06-10T09:00:00Z",
        prefer_live=False,
    )
    assert len(d2.bitemporal_pairs) == 1
    p2, f2_name, _, _ = compose_next_profile_version(
        d2,
        mode="extend_existing",
        base_profile_id=p1.profile_id,
        profiles_dir=prof_dir,
        repo_config=repo_cfg,
    )
    s2 = commit_profile_version_to_disk(p2, f2_name, profiles_dir=prof_dir)
    r2 = s2["statistical_readiness"]
    assert r2["multiversion_concepts"] == 1
    assert r2["distinct_curated_concepts"] == 1
    assert r2["tier"] == "incubating_evaluator"
    assert r2["evaluator_submode"] == "longitudinal_single_kb_evaluator"
    assert r2["statistically_powered"] is False

    # (C) Counter-check: 5 distinct KBs across 2 domains ALL at v1 (no v1->v2) MUST ALSO stay incubating_evaluator!
    static_kbs = [
        _make_sample_node("policies/k1.md", "Limit Rule One", "Policy", "Cap One", "10%"),
        _make_sample_node("policies/k2.md", "Limit Rule Two", "Policy", "Cap Two", "20%"),
        _make_sample_node("policies/k3.md", "Limit Rule Three", "Policy", "Cap Three", "30%"),
        _make_sample_node("risk/r1.md", "Risk Matrix Alpha", "Risk", "DSCR Floor", "1.45"),
        _make_sample_node("risk/r2.md", "Risk Matrix Beta", "Risk", "LTV Ceiling", "65%"),
    ]
    d_static = synthesize_kb_benchmark_contribution(
        static_kbs,
        repo_config=repo_cfg,
        effective_from="2026-03-01T10:00:00Z",
        prefer_live=False,
    )
    p_static, f_static, _, _ = compose_next_profile_version(
        d_static,
        mode="create_new",
        new_family_id="static-five-kbs",
        profiles_dir=prof_dir,
        repo_config=repo_cfg,
    )
    r_static = evaluate_profile_statistical_readiness(p_static)
    assert r_static["distinct_curated_concepts"] == 5
    assert r_static["distinct_domains"] == 2
    assert r_static["multiversion_concepts"] == 0
    assert r_static["tier"] == "incubating_evaluator"
    assert r_static["evaluator_submode"] == "cross_kb_static_evaluator"
    assert r_static["statistically_powered"] is False

    # (D) Graduate custody-bench from v2 (1 KB, v1->v2) -> v3 by adding 4 more distinct KBs across risk & compliance!
    more_kbs = [
        _make_sample_node("risk/counterparty_cap.md", "Counterparty Risk Cap", "Risk Standard", "Max Exposure", "15%"),
        _make_sample_node("risk/collateral_haircut.md", "Collateral Haircut Standard", "Risk Standard", "Min Haircut", "12%"),
        _make_sample_node("compliance/audit_window.md", "Regulatory Audit Window", "Compliance Standard", "Filing Window", "14 days"),
        _make_sample_node("operations/settlement_sla.md", "Custody Settlement SLA", "Operational SLA", "Settlement SLA", "2 hours"),
    ]
    d3 = synthesize_kb_benchmark_contribution(
        more_kbs,
        base_profile=load_benchmark_profile(Path(s2["file_path"])),
        repo_config=repo_cfg,
        effective_from="2026-07-01T10:00:00Z",
        prefer_live=False,
    )
    p3, f3_name, _, _ = compose_next_profile_version(
        d3,
        mode="extend_existing",
        base_profile_id=p2.profile_id,
        profiles_dir=prof_dir,
        repo_config=repo_cfg,
    )
    s3 = commit_profile_version_to_disk(p3, f3_name, profiles_dir=prof_dir)
    r3 = s3["statistical_readiness"]
    assert r3["distinct_curated_concepts"] == 5
    assert r3["distinct_domains"] == 4
    assert r3["multiversion_concepts"] == 1
    assert r3["raw_genuine_queries"] >= 30
    assert r3["tier"] == "statistically_valid"
    assert r3["statistically_powered"] is True

    # Run full Suites 1-4 on graduated v3 -> all 4 suites pass and H1 & H2 become VALIDATED!
    rep_v3 = run_alpha_evaluation(
        tmp_path / "art_v3",
        prefer_live=False,
        profile_path=Path(s3["file_path"]),
        save_report=True,
    )
    by_suite = {s.suite_id: s for s in rep_v3.suites}
    assert by_suite["Suite 1"].passed is True
    assert by_suite["Suite 2"].passed is True
    assert by_suite["Suite 3"].passed is True
    assert by_suite["Suite 4"].passed is True
    assert rep_v3.h1_validated is True
    assert rep_v3.h2_validated is True
    assert rep_v3.queries_count == r3["raw_genuine_queries"]


def test_fastapi_benchmark_profile_endpoints_cli_and_plugin_manifest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify REST API profile lifecycle, isolated benchmark execution, okf-gov CLI, and Antigravity plugin manifest."""
    prof_dir = tmp_path / "profiles"
    prof_dir.mkdir(parents=True)
    shutil.copy2(DEFAULT_PROFILE_PATH, prof_dir / "enterprise_credit_alpha.yaml")

    app = create_app(artifacts_dir=tmp_path / "artifacts", profiles_dir=prof_dir)
    client = TestClient(app)

    cat0 = client.get("/api/benchmarks/profiles").json()
    assert cat0["profiles_count"] == 1
    assert cat0["active_profile_id"] == "enterprise-credit-alpha"

    # Validate a new KB in Tab 2 -> Preview -> Commit immutable new family v1
    val = client.post(
        "/api/kb/validate-create",
        json={
            "concept_path": "treasury/settlement_buffer.md",
            "title": "Treasury Settlement Buffer Standard",
            "concept_type": "Treasury Standard",
            "raw_collateral": "## Treasury Settlement Buffer\n\n* **Minimum Buffer Ratio:** 1.45\n* **Escalation SLA:** 4 hours\n",
            "prefer_live": False,
        },
    )
    assert val.status_code == 200
    prop_id = val.json()["proposal_id"]

    prev = client.post(
        "/api/benchmarks/profiles/preview-contribution",
        json={
            "proposal_id": prop_id,
            "mode": "create_new",
            "new_family_id": "treasury-bench",
            "prefer_live": False,
        },
    )
    assert prev.status_code == 200
    prev_json = prev.json()
    assert prev_json["target_profile_id"] == "treasury-bench-v1"
    assert prev_json["readiness_after"]["tier"] == "incubating_evaluator"
    assert prev_json["a2ui"]["version"] == "v0.9"

    commit1 = client.post(
        "/api/benchmarks/profiles/commit-version",
        json={
            "mode": "create_new",
            "new_family_id": "treasury-bench",
            "changelog_summary": "Initial treasury benchmark v1",
            "activate_after_save": True,
            "draft": prev_json["draft"],
        },
    )
    assert commit1.status_code == 200
    c1 = commit1.json()
    assert c1["profile_id"] == "treasury-bench-v1"
    assert c1["version"] == 1
    assert (prof_dir / "treasury_bench__v1.yaml").exists()

    # Run offline benchmark on the active incubating profile (isolated under artifacts/profiles/)
    run_res = client.post(
        "/api/benchmarks/run",
        json={"prefer_live": False, "profile_id": "treasury-bench-v1", "concepts": 1, "queries": 10},
    )
    assert run_res.status_code == 200
    run_json = run_res.json()
    assert run_json["profile_id"] == "treasury-bench-v1"
    assert run_json["h1_validated"] is False
    assert (tmp_path / "artifacts" / "profiles" / "treasury-bench-v1" / "benchmark_report.json").exists()

    # Reactivate enterprise-credit-alpha cleanly
    act = client.post(
        "/api/benchmarks/profiles/activate",
        json={"profile_id": "enterprise-credit-alpha"},
    )
    assert act.status_code == 200
    assert act.json()["activated_profile_id"] == "enterprise-credit-alpha"

    # Verify CLI benchmark-profile commands end-to-end
    raw_dir = tmp_path / "raw_cli"
    (raw_dir / "ops").mkdir(parents=True)
    (raw_dir / "ops" / "incident_sla.md").write_text(
        "## Incident Response SLA\n\n* **Initial Triage SLA:** 15 minutes\n", encoding="utf-8"
    )
    cli_repo = tmp_path / "cli_repo"
    cli_cfg = OkfRepositoryConfig(
        canonical_domain="ops.cli.local",
        steward_id="ops-board@ops.cli.local",
        keys=[RepositoryKeyConfig(key_id="k-cli-b", role_scope="Tier B Steward", valid_from=utc_plus_days_iso(-1))],
    )
    init_governed_repository(cli_repo, repo_config=cli_cfg)
    import_kb_directory(raw_dir, cli_repo, repo_config=cli_cfg, bootstrap_sign=True, prefer_live=False)

    rc_add = cli_main(
        [
            "benchmark-profile",
            "add-kb",
            "--target",
            str(cli_repo),
            "--concept",
            "ops/incident_sla.md",
            "--extend",
            "enterprise-credit-alpha",
            "--profiles-dir",
            str(prof_dir),
        ]
    )
    assert rc_add == 0
    out_add = json.loads(capsys.readouterr().out)
    assert out_add["version"] == 2
    assert (prof_dir / "enterprise_credit_alpha__v2.yaml").exists()

    rc_list = cli_main(["benchmark-profile", "list", "--profiles-dir", str(prof_dir)])
    assert rc_list == 0
    out_list = json.loads(capsys.readouterr().out)
    assert out_list["profiles_count"] == 3

    rc_insp = cli_main(
        ["benchmark-profile", "inspect", "--profile", "treasury-bench-v1", "--profiles-dir", str(prof_dir)]
    )
    assert rc_insp == 0
    out_insp = json.loads(capsys.readouterr().out)
    assert out_insp["statistical_readiness"]["tier"] == "incubating_evaluator"

    # Verify Antigravity Agent Plugin manifest & DOM ID parity
    plugin_dir = REPO_ROOT / ".agents" / "plugins" / "okf-gov-kb-plugin"
    plugin_json_path = plugin_dir / "plugin.json"
    assert plugin_json_path.is_file()
    pjson = json.loads(plugin_json_path.read_text(encoding="utf-8"))
    allowed_keys = {
        "name",
        "description",
        "logo",
        "suggestedPrompts",
        "displayName",
        "version",
        "author",
        "homepage",
        "repository",
        "disabled",
    }
    assert set(pjson.keys()) <= allowed_keys
    assert pjson["name"] == "okf-gov-kb-plugin"
    assert (plugin_dir / pjson["logo"]).is_file()
    assert (plugin_dir / "rules" / "AGENTS.md").is_file()
    assert (plugin_dir / "skills" / "okf-gov-kb-onboarding" / "SKILL.md").is_file()
    assert (plugin_dir / "skills" / "okf-gov-benchmark-profiles" / "SKILL.md").is_file()

    # Confirm all new DOM IDs exist in index.html cleanly
    home_html = client.get("/").text
    for new_id in (
        'id="kb-bench-profile-card"',
        'id="kb-prof-mode"',
        'id="kb-prof-base-select"',
        'id="kb-prof-new-family"',
        'id="kb-prof-preview-btn"',
        'id="kb-prof-commit-btn"',
        'id="bench-profile-bar"',
        'id="bench-profile-select"',
        'id="bench-profile-activate-btn"',
    ):
        assert home_html.count(new_id) == 1
