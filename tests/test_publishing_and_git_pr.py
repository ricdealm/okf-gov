"""Tests for disk persistence, strict working-tree verify, CLI promote-proposal, and GitHub/GitLab full-ledger PRs."""

from __future__ import annotations

import base64
import io
import json
import zipfile
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from okf_gov.api.app import create_app
from okf_gov.artifacts.builder import load_okf_bundle, verify_okf_bundle_on_disk
from okf_gov.artifacts.importer import init_governed_repository
from okf_gov.artifacts.publisher import (
    build_draft_proposal_changeset,
    build_signed_full_ledger_changeset,
    open_git_pull_request_async,
    persist_approved_concept_to_disk,
    prepare_signed_changeset_against_remote_async,
    resolve_human_actor,
)
from okf_gov.cli import main as cli_main
from okf_gov.core.config import (
    GitPublishingConfig,
    OkfRepositoryConfig,
    RepositoryKeyConfig,
    utc_plus_days_iso,
)
from okf_gov.core.ledger import serialize_concept_markdown
from okf_gov.core.models import ConceptFrontmatter, ConceptNode, EpistemicStatus
from okf_gov.governance.gateway import ProposalContract


def _custom_repo_cfg(domain: str = "knowledge.acme.io") -> OkfRepositoryConfig:
    return OkfRepositoryConfig(
        canonical_domain=domain,
        steward_id=f"steward@{domain}",
        producer_id="acme-kb-studio",
        keys=[
            RepositoryKeyConfig(
                key_id="k-acme-steward",
                role_scope="Tier B Steward",
                valid_from=utc_plus_days_iso(-2),
            ),
            RepositoryKeyConfig(
                key_id="k-acme-ci",
                role_scope="Tier A Structural Maintenance Only",
                valid_from=utc_plus_days_iso(-2),
            ),
        ],
    )


def _seed_disk_repo(tmp_path: Path, cfg: OkfRepositoryConfig) -> Path:
    repo_dir = tmp_path / "acme_repo"
    init_governed_repository(repo_dir, repo_config=cfg)
    seed_node = ConceptNode(
        path="policies/travel_policy.md",
        canonical_domain=cfg.canonical_domain,
        frontmatter=ConceptFrontmatter(
            type="Enterprise Product Policy",
            title="Travel Policy",
            status="active",
            epistemic_status=EpistemicStatus.PROPOSED,
            verified=None,
        ),
        body="## Travel Policy\n\n* **Meal Cap:** USD 75/day\n",
    )
    res = persist_approved_concept_to_disk(
        repo_dir,
        concept_node=seed_node,
        rationale="Seed baseline travel policy",
        author=f"Seed Author <seed@{cfg.canonical_domain}>",
        proposed_by=cfg.producer_id,
        effective_from=utc_plus_days_iso(-1),
        steward_id=cfg.effective_steward_id,
        signing_key_id=cfg.keys[0].key_id,
        repo_config=cfg,
    )
    assert res["verified"] is True
    return repo_dir


def test_persist_approved_concept_to_disk_and_strict_working_tree_verify(tmp_path: Path) -> None:
    cfg = _custom_repo_cfg()
    repo_dir = _seed_disk_repo(tmp_path, cfg)

    new_node = ConceptNode(
        path="contracts/vendor_msa.md",
        canonical_domain=cfg.canonical_domain,
        frontmatter=ConceptFrontmatter(
            type="Enterprise Product Policy",
            title="Vendor Master Services Agreement",
            status="active",
            epistemic_status=EpistemicStatus.PROPOSED,
            verified=None,
        ),
        body="## Vendor Master Services Agreement\n\n* **Payment Terms:** Net 45\n",
    )

    res = persist_approved_concept_to_disk(
        repo_dir,
        concept_node=new_node,
        rationale="Add vendor MSA terms",
        author="Maria Silva <maria@acme.io>",
        proposed_by=cfg.producer_id,
        effective_from=utc_plus_days_iso(0),
        steward_id=cfg.effective_steward_id,
        signing_key_id="k-acme-steward",
        repo_config=cfg,
    )
    assert res["verified"] is True
    assert res["verification_errors"] == []
    assert (repo_dir / "contracts" / "vendor_msa.md").exists()
    assert (repo_dir / "contracts" / "index.md").exists()
    assert "(vendor_msa.md)" in (repo_dir / "contracts" / "index.md").read_text(encoding="utf-8")
    assert "contracts" in (repo_dir / "index.md").read_text(encoding="utf-8")

    ok_strict, errs_strict = verify_okf_bundle_on_disk(repo_dir, strict_working_tree=True)
    assert ok_strict is True and errs_strict == []

    # Injecting an unpromoted draft .md directly on disk must fail strict_working_tree=True
    (repo_dir / "contracts" / "rogue_draft.md").write_text(
        "---\ntype: Knowledge Concept\ntitle: Rogue Draft\nstatus: active\nepisemic_status: proposed\n---\n\nUnverified.\n".replace(
            "episemic_status", "epistemic_status"
        ),
        encoding="utf-8",
    )
    ok_rogue, errs_rogue = verify_okf_bundle_on_disk(repo_dir, strict_working_tree=True)
    assert ok_rogue is False
    assert any("rogue_draft.md" in e for e in errs_rogue)


def test_cli_promote_proposal_updates_full_ledger_and_indexes(tmp_path: Path) -> None:
    cfg = _custom_repo_cfg()
    repo_dir = _seed_disk_repo(tmp_path, cfg)
    cfg_path = tmp_path / "okf_gov.yaml"
    cfg_path.write_text(
        f"canonical_domain: {cfg.canonical_domain}\n"
        f"steward_id: {cfg.steward_id}\n"
        f"producer_id: {cfg.producer_id}\n"
        "keys:\n"
        "  - key_id: k-acme-steward\n"
        "    role_scope: Tier B Steward\n"
        "  - key_id: k-acme-ci\n"
        "    role_scope: Tier A Structural Maintenance Only\n",
        encoding="utf-8",
    )

    draft_node = ConceptNode(
        path="compliance/privacy_charter.md",
        canonical_domain=cfg.canonical_domain,
        frontmatter=ConceptFrontmatter(
            type="Enterprise Product Policy",
            title="Privacy Charter",
            status="active",
            epistemic_status=EpistemicStatus.PROPOSED,
            verified=None,
        ),
        body="## Privacy Charter\n\n* **Retention Window:** 24 months\n",
    )
    (repo_dir / "compliance").mkdir(parents=True, exist_ok=True)
    (repo_dir / "compliance" / "privacy_charter.md").write_text(
        serialize_concept_markdown(draft_node), encoding="utf-8"
    )
    prop_dir = repo_dir / ".okf" / "proposals"
    prop_dir.mkdir(parents=True, exist_ok=True)
    prop_file = prop_dir / "prop-privacy-1.json"
    prop_file.write_text(
        json.dumps(
            {
                "proposal_id": "prop-privacy-1",
                "concept_path": "compliance/privacy_charter.md",
                "author": "Ana Costa <ana@acme.io>",
                "proposed_by": cfg.producer_id,
                "rationale": "Business user submitted draft via PR",
                "effective_from": utc_plus_days_iso(0),
            }
        ),
        encoding="utf-8",
    )

    # Strict verify MUST fail before promotion (blocking PR merge)
    rc_before = cli_main(["verify", "--target", str(repo_dir), "--strict-working-tree"])
    assert rc_before == 1

    # Promote via CLI -> writes full ledger, history snapshot, index.md, removes proposal JSON
    rc_prom = cli_main(
        [
            "promote-proposal",
            "--target",
            str(repo_dir),
            "--proposal",
            ".okf/proposals/prop-privacy-1.json",
            "--config",
            str(cfg_path),
        ]
    )
    assert rc_prom == 0
    assert not prop_file.exists()

    rc_after = cli_main(["verify", "--target", str(repo_dir), "--strict-working-tree"])
    assert rc_after == 0
    assert "(privacy_charter.md)" in (repo_dir / "compliance" / "index.md").read_text(encoding="utf-8")
    assert "compliance" in (repo_dir / "index.md").read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_github_draft_pr_then_steward_promotion_commits_full_ledger_and_human_author(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _custom_repo_cfg()
    repo_dir = _seed_disk_repo(tmp_path, cfg)
    bundle = load_okf_bundle(repo_dir)
    monkeypatch.setenv("OKF_GOV_GIT_TOKEN", "bot-secret-token")

    git_cfg = GitPublishingConfig(
        enabled=True,
        provider="github",
        api_base_url="https://api.github.com",
        repository="acme-org/acme-kb",
        base_branch="main",
        repo_subpath="",
        branch_prefix="okf-kb/",
        pr_labels=["okf-gov"],
        pr_reviewers=["steward-user"],
    )

    # Mock stateful GitHub REST API
    refs: dict[str, str] = {"main": "commit-main-001"}
    trees: dict[str, list[dict]] = {}
    commits: dict[str, dict] = {}
    prs: list[dict] = []
    calls: list[tuple[str, str]] = []

    def _github_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        calls.append((request.method, path))
        auth = request.headers.get("authorization", "")
        assert auth in ("Bearer bot-secret-token", "Bearer personal-user-pat")

        # Contents reads for remote main sync
        if request.method == "GET" and "/contents/" in path:
            rel = path.split("/contents/", 1)[1]
            disk_f = repo_dir / rel
            if not disk_f.exists():
                return httpx.Response(404, json={"message": "Not Found"})
            b64 = base64.b64encode(disk_f.read_bytes()).decode("ascii")
            return httpx.Response(200, json={"content": b64, "encoding": "base64"})

        if request.method == "GET" and "/git/trees/main" in path:
            entries = [
                {"path": "policies/travel_policy.md", "type": "blob"},
                {"path": ".okf/ledger.jsonl", "type": "blob"},
                {"path": ".well-known/okf-manifest.json", "type": "blob"},
            ]
            return httpx.Response(200, json={"tree": entries})

        if request.method == "GET" and "/git/ref/heads/" in path:
            br = path.split("/git/ref/heads/", 1)[1]
            if br not in refs:
                return httpx.Response(404, json={"message": "Not Found"})
            return httpx.Response(200, json={"object": {"sha": refs[br]}})

        if request.method == "GET" and "/git/commits/" in path:
            return httpx.Response(200, json={"tree": {"sha": "tree-base-001"}})

        if request.method == "POST" and path.endswith("/git/blobs"):
            return httpx.Response(201, json={"sha": f"blob-{len(calls)}"})

        if request.method == "POST" and path.endswith("/git/trees"):
            body = json.loads(request.content)
            tsha = f"tree-{len(trees) + 1}"
            trees[tsha] = body["tree"]
            return httpx.Response(201, json={"sha": tsha})

        if request.method == "POST" and path.endswith("/git/commits"):
            body = json.loads(request.content)
            csha = f"commit-{len(commits) + 1}"
            commits[csha] = body
            return httpx.Response(201, json={"sha": csha})

        if request.method == "POST" and path.endswith("/git/refs"):
            body = json.loads(request.content)
            br = body["ref"].replace("refs/heads/", "")
            refs[br] = body["sha"]
            return httpx.Response(201, json={"ref": body["ref"], "object": {"sha": body["sha"]}})

        if request.method == "PATCH" and "/git/refs/heads/" in path:
            br = path.split("/git/refs/heads/", 1)[1]
            body = json.loads(request.content)
            refs[br] = body["sha"]
            return httpx.Response(200, json={"object": {"sha": body["sha"]}})

        if request.method == "GET" and path.endswith("/pulls"):
            return httpx.Response(200, json=prs)

        if request.method == "POST" and path.endswith("/pulls"):
            body = json.loads(request.content)
            pr = {
                "number": 42,
                "html_url": "https://github.com/acme-org/acme-kb/pull/42",
                **body,
            }
            prs.append(pr)
            return httpx.Response(201, json=pr)

        if request.method == "PATCH" and "/pulls/" in path:
            body = json.loads(request.content)
            prs[0].update(body)
            return httpx.Response(200, json=prs[0])

        if request.method == "POST" and ("/labels" in path or "/requested_reviewers" in path):
            return httpx.Response(200, json={})

        return httpx.Response(404, json={"path": path})

    transport = httpx.MockTransport(_github_handler)

    # 1. Business user with SSO header (zero Git permissions) opens Draft PR
    actor = resolve_human_actor(
        {"X-Goog-Authenticated-User-Email": "accounts.google.com:maria.silva@acme.io"},
        author_name="Maria Silva",
        fallback_domain=cfg.canonical_domain,
    )
    assert actor.email == "maria.silva@acme.io"

    new_node = ConceptNode(
        path="contracts/msa_template.md",
        canonical_domain=cfg.canonical_domain,
        frontmatter=ConceptFrontmatter(
            type="Enterprise Product Policy",
            title="MSA Template",
            status="active",
            epistemic_status=EpistemicStatus.PROPOSED,
            verified=None,
        ),
        body="## MSA Template\n\n* **Liability Cap:** 2x Annual Fees\n",
    )
    draft_cs = build_draft_proposal_changeset(
        ProposalContract(
            proposal_id="prop-msa-99",
            concept_node=new_node,
            proposed_by=cfg.producer_id,
            author="Maria Silva <maria.silva@acme.io>",
            rationale="Standardize enterprise MSA cap",
            effective_from=utc_plus_days_iso(0),
        ),
        ["New concept requires Tier B review"],
        canonical_domain=cfg.canonical_domain,
        actor=actor,
        git_cfg=git_cfg,
    )
    draft_pr = await open_git_pull_request_async(draft_cs, git_cfg, transport=transport)
    assert draft_pr["status"] == "pr_opened"
    assert draft_pr["auth_mode"] == "service_bot"
    assert draft_pr["pr_number"] == 42
    assert "commit-1" in commits
    assert commits["commit-1"]["author"] == {"name": "Maria Silva", "email": "maria.silva@acme.io"}
    assert commits["commit-1"]["committer"]["name"] == "OKF-Gov Governance Bot"

    # 2. Steward promotes on the SAME branch -> updates full ledger, history/, index.md, log.md & deletes .okf/proposals/
    signed_cs = await prepare_signed_changeset_against_remote_async(
        bundle,
        concept_node=new_node,
        rationale="Standardize enterprise MSA cap",
        author="Maria Silva <maria.silva@acme.io>",
        proposed_by=cfg.producer_id,
        effective_from=utc_plus_days_iso(0),
        steward_id=cfg.effective_steward_id,
        signing_key_id="k-acme-steward",
        actor=actor,
        git_cfg=git_cfg,
        repo_config=cfg,
        branch_name_override=draft_pr["branch_name"],
        cleanup_proposal_id="prop-msa-99",
        transport=transport,
    )
    signed_pr = await open_git_pull_request_async(
        signed_cs, git_cfg, user_git_token="personal-user-pat", transport=transport
    )
    assert signed_pr["status"] == "pr_updated"
    assert signed_pr["auth_mode"] == "user_token"
    assert signed_pr["branch_name"] == draft_pr["branch_name"]

    upserted = set(signed_pr["files_changed"])
    assert {"contracts/msa_template.md", "contracts/index.md", "index.md", ".okf/ledger.jsonl", "log.md"}.issubset(
        upserted
    )
    assert any(p.startswith(".okf/history/") and p.endswith(".md") for p in upserted)
    assert "travel_policy.md" in signed_cs.files_to_upsert["index.md"] or "policies" in signed_cs.files_to_upsert["index.md"]
    assert "MSA Template" in signed_cs.files_to_upsert["contracts/index.md"]

    # Verify the proposal staging file is deleted in the Git tree update
    second_tree = trees["tree-2"]
    del_entries = [e for e in second_tree if e["path"] == ".okf/proposals/prop-msa-99.json"]
    assert del_entries and del_entries[0]["sha"] is None


@pytest.mark.asyncio
async def test_gitlab_signed_full_ledger_merge_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _custom_repo_cfg("gl.acme.io")
    repo_dir = _seed_disk_repo(tmp_path, cfg)
    bundle = load_okf_bundle(repo_dir)
    monkeypatch.setenv("OKF_GOV_GIT_TOKEN", "glpat-bot-token")

    git_cfg = GitPublishingConfig(
        enabled=True,
        provider="gitlab",
        api_base_url="https://gitlab.example.com",
        repository="compliance/okf-kb",
        base_branch="main",
    )

    recorded_commits: list[dict] = []

    def _gitlab_handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        assert request.headers.get("private-token") == "glpat-bot-token"
        if request.method == "GET" and "/repository/branches/" in path:
            return httpx.Response(404, json={"message": "Branch Not Found"})
        if request.method == "GET" and "/repository/files/" in path:
            return httpx.Response(404, json={"message": "File Not Found"})
        if request.method == "POST" and path.endswith("/repository/commits"):
            body = json.loads(request.content)
            recorded_commits.append(body)
            return httpx.Response(201, json={"id": "gl-sha-123"})
        if request.method == "GET" and path.endswith("/merge_requests"):
            return httpx.Response(200, json=[])
        if request.method == "POST" and path.endswith("/merge_requests"):
            return httpx.Response(
                201, json={"iid": 7, "web_url": "https://gitlab.example.com/compliance/okf-kb/-/merge_requests/7"}
            )
        return httpx.Response(404)

    actor = resolve_human_actor(author_name="Joao Lima", author_email="joao@gl.acme.io")
    node = ConceptNode(
        path="operations/incident_sla.md",
        canonical_domain=cfg.canonical_domain,
        frontmatter=ConceptFrontmatter(
            type="Operational SLA",
            title="Incident SLA",
            status="active",
            epistemic_status=EpistemicStatus.PROPOSED,
            verified=None,
        ),
        body="## Incident SLA\n\n* **P1 Ack:** 10 minutes\n",
    )
    cs = build_signed_full_ledger_changeset(
        bundle,
        concept_node=node,
        rationale="Add P1 SLA",
        author="Joao Lima <joao@gl.acme.io>",
        proposed_by=cfg.producer_id,
        effective_from=utc_plus_days_iso(0),
        steward_id=cfg.effective_steward_id,
        signing_key_id="k-acme-steward",
        actor=actor,
        git_cfg=git_cfg,
        repo_config=cfg,
    )
    res = await open_git_pull_request_async(
        cs, git_cfg, transport=httpx.MockTransport(_gitlab_handler)
    )
    assert res["status"] == "pr_opened"
    assert res["provider"] == "gitlab"
    assert res["pr_number"] == 7
    assert "merge_requests/7" in res["pr_url"]
    assert recorded_commits and recorded_commits[0]["author_name"] == "Joao Lima"
    committed_paths = {a["file_path"] for a in recorded_commits[0]["actions"]}
    assert {"operations/incident_sla.md", "operations/index.md", "index.md", ".okf/ledger.jsonl", "log.md"}.issubset(
        committed_paths
    )


def test_fastapi_approve_save_disk_dry_run_pr_and_zip_bundle(tmp_path: Path) -> None:
    app = create_app(artifacts_dir=tmp_path / "artifacts")
    client = TestClient(app)

    h = client.get("/api/health", headers={"X-Forwarded-Email": "biz.user@enterprise.org"}).json()
    assert h["publishing"]["detected_sso_email"] == "biz.user@enterprise.org"
    assert h["publishing"]["git_token_configured"] is False

    # Create a brand-new KB via Studio endpoint
    create_resp = client.post(
        "/api/kb/validate-create",
        json={
            "concept_path": "contracts/new_cloud_msa.md",
            "title": "New Cloud MSA",
            "concept_type": "Enterprise Product Policy",
            "rationale": "Onboard Cloud MSA",
            "author": "Business User <biz.user@enterprise.org>",
            "raw_collateral": "## New Cloud MSA\n\n* **Uptime Warranty:** 99.95%\n",
            "prefer_live": False,
        },
    )
    assert create_resp.status_code == 200
    pid = create_resp.json()["proposal_id"]

    # 1. Dry-run Draft PR preview
    draft_pr = client.post(
        "/api/publish/git-pr",
        json={"proposal_id": pid, "dry_run": True, "author_name": "Business User"},
    )
    assert draft_pr.status_code == 200
    assert draft_pr.json()["status"] == "dry_run"
    assert draft_pr.json()["mode"] == "draft_proposal"
    assert any(p.endswith("contracts/new_cloud_msa.md") for p in draft_pr.json()["files_changed"])

    # 2. Approve, Sign, Persist to Disk (in isolated tmp_path/artifacts/okf_wiki_repo!), and Preview Signed PR
    appr = client.post(
        "/api/steward/approve",
        json={
            "proposal_id": pid,
            "persist_to_disk": True,
            "open_git_pr": True,
            "dry_run": True,
        },
    )
    assert appr.status_code == 200
    ap_body = appr.json()
    assert ap_body["disk_persistence"]["verified"] is True
    assert Path(ap_body["disk_persistence"]["target_repo_dir"], "contracts/new_cloud_msa.md").exists()
    assert ap_body["git_pr"]["status"] == "dry_run"
    assert ap_body["git_pr"]["mode"] == "signed_governed"
    assert any(p.endswith(".okf/ledger.jsonl") for p in ap_body["git_pr"]["files_changed"])
    assert any(p.endswith("index.md") for p in ap_body["git_pr"]["files_changed"])

    # 3. Download full-ledger ZIP bundle
    z_resp = client.post(
        "/api/publish/bundle-zip",
        json={"concept_path": "contracts/new_cloud_msa.md"},
    )
    assert z_resp.status_code == 200
    assert z_resp.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(z_resp.content)) as zf:
        names = set(zf.namelist())
        assert "PR_DESCRIPTION.md" in names
        assert "COMMIT_MESSAGE.txt" in names
        assert any(n.endswith(".okf/ledger.jsonl") for n in names)
        assert any(n.endswith("contracts/new_cloud_msa.md") for n in names)
        assert any(n.endswith("contracts/index.md") for n in names)
