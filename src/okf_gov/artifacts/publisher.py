"""Persistent Disk & Server-Side Git Pull Request Publishing Engine for OKF-Gov Alpha.

Designed for business-user accessibility + full cryptographic integrity:
- Business users never need Git accounts, local Git CLIs, or repository write permissions.
- The backend uses a least-privilege Service Bot credential (env var) with **hybrid Git identity**:
  human SSO/author name & email on the Git commit ``author``, Service Bot on ``committer``,
  plus explicit ``Proposed-By`` / ``Approved-By`` trailers and ``.okf/ledger.jsonl`` attribution.
- Technical users/Stewards may optionally supply a per-request personal Git token override.
- Guarantees that every ready-to-merge PR updates the **complete** ``.okf/ledger.jsonl``
  (chained onto the latest base-branch ``head_hash``), ``.okf/history/<sha256>.md``,
  ``<domain>/index.md``, root ``index.md``, and ``log.md`` atomically.
"""

from __future__ import annotations

import base64
import copy
import io
import json
import re
import tempfile
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal, Mapping
from urllib.parse import quote

import httpx

from okf_gov.artifacts.builder import load_okf_bundle, verify_okf_bundle_on_disk
from okf_gov.artifacts.importer import init_governed_repository
from okf_gov.core.conformance import is_concept_markdown
from okf_gov.core.config import (
    GitPublishingConfig,
    OkfRepositoryConfig,
    load_repository_config,
    utc_now_iso,
)
from okf_gov.core.crypto import (
    build_domain_manifest,
    compute_markdown_bytes_sha256,
)
from okf_gov.core.index_builder import load_index_template_spec, write_progressive_indexes
from okf_gov.core.ledger import (
    SidecarLedger,
    normalize_markdown_bytes,
    parse_concept_markdown,
    parse_iso8601,
    serialize_concept_markdown,
)
from okf_gov.core.models import (
    ConceptNode,
    DeltaType,
    EpistemicStatus,
    GovernanceTier,
    LoadedOkfBundle,
    OkfDomainManifest,
)
from okf_gov.governance.gateway import GovernanceGateway, ProposalContract

_SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")


@dataclass
class HumanActor:
    """Human business or technical identity attributed on commits and ledger deltas."""

    name: str
    email: str
    source: str = "form"


def _slugify(text: str) -> str:
    return _SLUG_CLEAN_RE.sub("-", (text or "").strip().lower()).strip("-") or "concept"


def _prefix_subpath(repo_subpath: str, rel_path: str) -> str:
    clean_rel = rel_path.replace("\\", "/").lstrip("/")
    sub = (repo_subpath or "").replace("\\", "/").strip("/")
    return f"{sub}/{clean_rel}" if sub else clean_rel


def resolve_human_actor(
    headers: Mapping[str, str] | None = None,
    *,
    author_name: str | None = None,
    author_email: str | None = None,
    fallback_domain: str = "local.okf",
) -> HumanActor:
    """Resolve human author identity from SSO headers or form input without needing a Git account."""
    lower_headers = {k.lower(): v for k, v in (headers or {}).items() if v}

    sso_email = (
        lower_headers.get("x-goog-authenticated-user-email")
        or lower_headers.get("x-forwarded-email")
        or lower_headers.get("x-auth-request-email")
        or lower_headers.get("x-forwarded-user")
        or ""
    ).strip()
    if sso_email.startswith("accounts.google.com:"):
        sso_email = sso_email.split(":", 1)[1].strip()

    raw_name = (author_name or "").strip()
    # Accept "Name <email>" shorthand transparently
    email_in_name = re.search(r"<([^>\s]+@[^>\s]+)>", raw_name)
    if email_in_name:
        if not (author_email or "").strip():
            author_email = email_in_name.group(1).strip()
        raw_name = raw_name[: email_in_name.start()].strip()

    chosen_email = (author_email or "").strip() or sso_email
    source = "sso_header" if (sso_email and not (author_email or "").strip()) else "form"

    if not chosen_email:
        domain = (fallback_domain or "local.okf").strip() or "local.okf"
        user_slug = _slugify(raw_name) if raw_name else "kb-author"
        chosen_email = f"{user_slug}@{domain}"
        if not raw_name:
            source = "default"

    if not raw_name:
        local_part = chosen_email.split("@", 1)[0]
        raw_name = " ".join(p.capitalize() for p in re.split(r"[._-]+", local_part) if p) or "KB Author"

    return HumanActor(name=raw_name, email=chosen_email, source=source)


@dataclass
class PreparedChangeSet:
    """Complete file changeset + Git/PR metadata for Draft or Signed Full-Ledger publishing."""

    mode: Literal["draft_proposal", "signed_governed"]
    concept_path: str
    proposal_id: str | None
    delta_id: str | None
    branch_name: str
    commit_message: str
    pr_title: str
    pr_body: str
    actor: HumanActor
    steward_id: str | None = None
    files_to_upsert: dict[str, str] = field(default_factory=dict)
    files_to_delete: list[str] = field(default_factory=list)

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "concept_path": self.concept_path,
            "proposal_id": self.proposal_id,
            "delta_id": self.delta_id,
            "branch_name": self.branch_name,
            "commit_message": self.commit_message,
            "pr_title": self.pr_title,
            "pr_body": self.pr_body,
            "actor": asdict(self.actor),
            "steward_id": self.steward_id,
            "files_changed": sorted(self.files_to_upsert.keys()),
            "files_deleted": list(self.files_to_delete),
        }


def _ensure_forward_effective_from(ledger: SidecarLedger, concept_path: str, candidate: str) -> str:
    """Ensure ``effective_from`` strictly exceeds the latest governing record to satisfy ledger immutability."""
    latest = ledger.latest_governing_record(concept_path)
    if latest is None:
        return candidate
    cand_dt = parse_iso8601(candidate)
    prev_dt = parse_iso8601(latest.effective_from)
    if cand_dt > prev_dt:
        return candidate
    now_dt = datetime.now(timezone.utc)
    if now_dt > prev_dt:
        return now_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return (prev_dt + timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


def persist_approved_concept_to_disk(
    target_repo_dir: Path,
    *,
    concept_node: ConceptNode,
    rationale: str,
    author: str,
    proposed_by: str,
    effective_from: str,
    steward_id: str,
    signing_key_id: str | None = None,
    repo_config: OkfRepositoryConfig | None = None,
    proposal_id: str | None = None,
) -> dict[str, Any]:
    """Commit and sign an approved KB into a disk repository, updating .md, index.md, ledger, history & log."""
    cfg = repo_config or load_repository_config()
    target_repo_dir = Path(target_repo_dir)
    if not (target_repo_dir / ".well-known" / "okf-manifest.json").exists():
        init_governed_repository(target_repo_dir, repo_config=cfg)

    disk_bundle = load_okf_bundle(target_repo_dir)
    gateway = GovernanceGateway(
        bundle_dir=target_repo_dir,
        manifest=disk_bundle.manifest,
        ledger=disk_bundle.ledger,
        nodes_by_path=disk_bundle.nodes,
        index_summaries=disk_bundle.index_summaries,
        template_spec=disk_bundle.template_spec,
    )

    draft_node = concept_node.model_copy(deep=True)
    draft_node.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
    draft_node.frontmatter.verified = None

    safe_eff = _ensure_forward_effective_from(disk_bundle.ledger, draft_node.path, effective_from)
    resolved_pid = proposal_id or f"pub-{draft_node.path.replace('/', '-').replace('.md', '')}-{len(disk_bundle.ledger.records) + 1:04d}"

    # Guarantee Tier B governance if this was a brand-new or substantive concept; if Tier A passes directly, commit handles it
    out = gateway.submit_proposal(
        ProposalContract(
            proposal_id=resolved_pid,
            concept_node=draft_node,
            proposed_by=proposed_by,
            author=author,
            rationale=rationale,
            effective_from=safe_eff,
        )
    )
    if out.governance_tier == GovernanceTier.TIER_B and out.attester_passed is not False:
        resolved_key = signing_key_id or disk_bundle.manifest.resolve_active_key_id(GovernanceTier.TIER_B)
        out = gateway.approve_tier_b_proposal(
            resolved_pid,
            steward_id=steward_id,
            signing_key_id=resolved_key,
        )
    elif out.attester_passed is False:
        raise ValueError(f"Attester validation failed while persisting {draft_node.path}: {out.reasons}")

    # Refresh indexes atomically for clean consistency across root & all directories
    write_progressive_indexes(
        target_repo_dir,
        gateway.nodes_by_path,
        canonical_domain=disk_bundle.manifest.canonical_domain,
        template_spec=disk_bundle.template_spec,
    )

    # Remove any staged proposal file for this proposal_id / concept_path
    proposals_dir = target_repo_dir / ".okf" / "proposals"
    if proposals_dir.exists():
        for pf in list(proposals_dir.glob("*.json")):
            try:
                pdata = json.loads(pf.read_text(encoding="utf-8"))
                if pf.stem == resolved_pid or pdata.get("concept_path") == draft_node.path:
                    pf.unlink(missing_ok=True)
            except Exception:
                continue

    ok, errs = verify_okf_bundle_on_disk(target_repo_dir, strict_working_tree=True)
    delta_rec = out.delta_record
    domain_dir = draft_node.path.split("/", 1)[0] if "/" in draft_node.path else "root"
    persisted_files = [
        draft_node.path,
        f"{domain_dir}/index.md",
        "index.md",
        ".okf/ledger.jsonl",
        "log.md",
    ]
    if delta_rec is not None:
        persisted_files.append(f".okf/history/{delta_rec.content_sha256}.md")

    return {
        "target_repo_dir": str(target_repo_dir),
        "concept_path": draft_node.path,
        "proposal_id": resolved_pid,
        "delta_id": delta_rec.delta_id if delta_rec else None,
        "content_sha256": delta_rec.content_sha256 if delta_rec else None,
        "signing_key_id": delta_rec.signing_key_id if delta_rec else None,
        "verified": ok,
        "verification_errors": errs,
        "persisted_files": sorted(persisted_files),
    }


def promote_proposal_file_on_disk(
    target_repo_dir: Path,
    proposal_json_path: Path,
    *,
    repo_config: OkfRepositoryConfig | None = None,
    steward_id: str | None = None,
    signing_key_id: str | None = None,
) -> dict[str, Any]:
    """Promote a staged Draft PR (``.okf/proposals/<id>.json`` + working ``.md``) into full ledger + indexes."""
    cfg = repo_config or load_repository_config()
    target_repo_dir = Path(target_repo_dir)
    prop_file = Path(proposal_json_path)
    if not prop_file.is_absolute():
        prop_file = target_repo_dir / prop_file
    if not prop_file.exists():
        raise FileNotFoundError(f"Proposal staging file not found: {prop_file}")

    meta = json.loads(prop_file.read_text(encoding="utf-8"))
    concept_path = str(meta["concept_path"])
    md_file = target_repo_dir / concept_path
    if not md_file.exists():
        raise FileNotFoundError(f"Proposed concept markdown not found on disk: {md_file}")

    manifest_path = target_repo_dir / ".well-known" / "okf-manifest.json"
    if manifest_path.exists():
        manifest = OkfDomainManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
        canonical_domain = manifest.canonical_domain
    else:
        canonical_domain = cfg.canonical_domain

    node = parse_concept_markdown(
        concept_path,
        md_file.read_text(encoding="utf-8"),
        canonical_domain=canonical_domain,
    )
    resolved_steward = steward_id or cfg.effective_steward_id

    res = persist_approved_concept_to_disk(
        target_repo_dir,
        concept_node=node,
        rationale=str(meta.get("rationale") or f"Promoted proposal {meta.get('proposal_id', prop_file.stem)}"),
        author=str(meta.get("author") or "KB Author"),
        proposed_by=str(meta.get("proposed_by") or cfg.producer_id),
        effective_from=str(meta.get("effective_from") or utc_now_iso()),
        steward_id=resolved_steward,
        signing_key_id=signing_key_id,
        repo_config=cfg,
        proposal_id=str(meta.get("proposal_id") or prop_file.stem),
    )
    prop_file.unlink(missing_ok=True)
    ok, errs = verify_okf_bundle_on_disk(target_repo_dir, strict_working_tree=True)
    res["verified"] = ok
    res["verification_errors"] = errs
    res["promoted_from_proposal"] = str(meta.get("proposal_id") or prop_file.stem)
    return res


def _materialize_bundle_to_temp_dir(bundle: LoadedOkfBundle, tmp_dir: Path) -> None:
    """Write an existing LoadedOkfBundle (in-memory or disk) onto ``tmp_dir`` preserving exact snapshots."""
    wk = tmp_dir / ".well-known"
    wk.mkdir(parents=True, exist_ok=True)
    (wk / "okf-manifest.json").write_text(
        bundle.manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    if bundle.template_spec is not None:
        tpl_dst = tmp_dir / ".okf" / "index_template.yaml"
        tpl_src = (
            bundle.bundle_dir / ".okf" / "index_template.yaml"
            if bundle.bundle_dir is not None
            else None
        )
        if tpl_src is not None and tpl_src.exists():
            tpl_dst.parent.mkdir(parents=True, exist_ok=True)
            tpl_dst.write_bytes(tpl_src.read_bytes())
        else:
            from okf_gov.core.index_builder import IndexTemplateSpec
            import yaml as _yaml

            if bundle.template_spec != IndexTemplateSpec():
                tpl_dst.parent.mkdir(parents=True, exist_ok=True)
                tpl_dst.write_text(
                    _yaml.safe_dump(
                        bundle.template_spec.model_dump(mode="json"),
                        sort_keys=False,
                        allow_unicode=True,
                    ),
                    encoding="utf-8",
                )

    # Copy existing immutable history snapshots
    hist_dst = tmp_dir / ".okf" / "history"
    hist_dst.mkdir(parents=True, exist_ok=True)
    if bundle.bundle_dir is not None:
        hist_src = bundle.bundle_dir / ".okf" / "history"
        if hist_src.exists():
            for snap in hist_src.glob("*.md"):
                (hist_dst / snap.name).write_bytes(snap.read_bytes())
    for digest, raw_md in bundle.ledger._memory_snapshots.items():
        snap_file = hist_dst / f"{digest}.md"
        if not snap_file.exists():
            snap_file.write_bytes(normalize_markdown_bytes(raw_md))

    # Write working .md files using exact historical snapshot bytes when governed, else serialize
    for cpath, node in bundle.nodes.items():
        out_md = tmp_dir / cpath
        out_md.parent.mkdir(parents=True, exist_ok=True)
        latest = bundle.ledger.latest_governing_record(cpath)
        if latest is not None:
            snap_candidate = hist_dst / f"{latest.content_sha256}.md"
            if snap_candidate.exists():
                out_md.write_bytes(snap_candidate.read_bytes())
                continue
        out_md.write_bytes(normalize_markdown_bytes(serialize_concept_markdown(node)))

    bundle.ledger.save(tmp_dir)
    write_progressive_indexes(
        tmp_dir,
        bundle.nodes,
        canonical_domain=bundle.manifest.canonical_domain,
        template_spec=bundle.template_spec,
    )


def build_draft_proposal_changeset(
    proposal: ProposalContract,
    assessment_reasons: list[str],
    *,
    canonical_domain: str,
    actor: HumanActor,
    git_cfg: GitPublishingConfig,
    branch_name_override: str | None = None,
) -> PreparedChangeSet:
    """Build a Draft PR changeset for business review (staged `.md` + `.okf/proposals/<id>.json`)."""
    node = proposal.concept_node.model_copy(deep=True)
    node.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
    node.frontmatter.verified = None
    draft_md = serialize_concept_markdown(node)

    slug = _slugify(node.path.replace(".md", ""))[:44]
    prop_suffix = _slugify(proposal.proposal_id)[-8:]
    prefix = (git_cfg.branch_prefix or "okf-kb/").rstrip("/") + "/"
    branch_name = branch_name_override or f"{prefix}{slug}-{prop_suffix}"

    proposal_meta = {
        "proposal_id": proposal.proposal_id,
        "concept_path": node.path,
        "title": node.frontmatter.title or node.path,
        "concept_type": node.frontmatter.type,
        "author": f"{actor.name} <{actor.email}>",
        "proposed_by": proposal.proposed_by,
        "rationale": proposal.rationale,
        "effective_from": proposal.effective_from,
        "canonical_domain": canonical_domain,
        "reasons": list(assessment_reasons),
    }

    md_rel = _prefix_subpath(git_cfg.repo_subpath, node.path)
    prop_rel = _prefix_subpath(git_cfg.repo_subpath, f".okf/proposals/{proposal.proposal_id}.json")
    subpath_arg = git_cfg.repo_subpath or "."

    pr_title = f"[OKF-Gov Draft] Propose {node.frontmatter.title or node.path} ({node.path})"
    pr_body = (
        f"## OKF-Gov Draft KB Proposal (Awaiting Steward Promotion)\n\n"
        f"- **Canonical Domain:** `{canonical_domain}`\n"
        f"- **Target Concept:** `{node.path}` (`{node.frontmatter.type}`)\n"
        f"- **Submitted By:** {actor.name} (`{actor.email}`)\n"
        f"- **Proposal ID:** `{proposal.proposal_id}`\n"
        f"- **Effective From:** `{proposal.effective_from}`\n"
        f"- **Business Rationale:** {proposal.rationale}\n\n"
        f"### Governance Hold Notice\n"
        f"This draft was validated by the 3-Stage ADK Ingestion Skill (`epistemic_status: proposed`, `verified: null`) "
        f"and staged at `.okf/proposals/{proposal.proposal_id}.json`. CI check `okf-gov verify --strict-working-tree` "
        f"**holds merge** until a Tier B Steward promotes it into `.okf/ledger.jsonl`, `.okf/history/`, and `index.md`:\n\n"
        f"1. **Via Web Console:** Open Step 4 -> click **Approve, Sign & Open Git PR** (updates this exact branch automatically), OR\n"
        f"2. **Via GitHub Actions / CLI:**\n"
        f"```bash\n"
        f"okf-gov promote-proposal --target {subpath_arg} --proposal .okf/proposals/{proposal.proposal_id}.json\n"
        f"```\n"
    )
    commit_message = (
        f"okf(draft): propose {node.path}\n\n"
        f"Rationale: {proposal.rationale}\n"
        f"Proposed-By: {actor.name} <{actor.email}>\n"
        f"OKF-Proposal-ID: {proposal.proposal_id}\n"
    )

    return PreparedChangeSet(
        mode="draft_proposal",
        concept_path=node.path,
        proposal_id=proposal.proposal_id,
        delta_id=None,
        branch_name=branch_name,
        commit_message=commit_message,
        pr_title=pr_title,
        pr_body=pr_body,
        actor=actor,
        steward_id=None,
        files_to_upsert={
            md_rel: draft_md,
            prop_rel: json.dumps(proposal_meta, indent=2, ensure_ascii=False) + "\n",
        },
        files_to_delete=[],
    )


def build_signed_full_ledger_changeset(
    base_bundle: LoadedOkfBundle,
    *,
    concept_node: ConceptNode,
    rationale: str,
    author: str,
    proposed_by: str,
    effective_from: str,
    steward_id: str,
    signing_key_id: str | None,
    actor: HumanActor,
    git_cfg: GitPublishingConfig,
    repo_config: OkfRepositoryConfig | None = None,
    branch_name_override: str | None = None,
    cleanup_proposal_id: str | None = None,
) -> PreparedChangeSet:
    """Build an atomic Signed Full-Ledger PR changeset chained onto ``base_bundle``'s exact ledger head."""
    with tempfile.TemporaryDirectory(prefix="okf_pr_stage_") as tmp:
        tmp_dir = Path(tmp) / "repo"
        _materialize_bundle_to_temp_dir(base_bundle, tmp_dir)

        existing_latest = base_bundle.ledger.latest_governing_record(concept_node.path)
        target_bytes_sha = compute_markdown_bytes_sha256(
            normalize_markdown_bytes(serialize_concept_markdown(concept_node))
        )

        # If base_bundle already governs this exact approved concept content (e.g. Dry-Run / ZIP right after
        # in-memory Tier B approval), emit its verified state directly without appending a duplicate delta.
        if (
            existing_latest is not None
            and existing_latest.epistemic_status == EpistemicStatus.ASSERTED
            and (tmp_dir / concept_node.path).exists()
            and compute_markdown_bytes_sha256((tmp_dir / concept_node.path).read_bytes())
            in {existing_latest.content_sha256, target_bytes_sha}
        ):
            ok_existing, errs_existing = verify_okf_bundle_on_disk(tmp_dir, strict_working_tree=True)
            if ok_existing:
                delta_id = existing_latest.delta_id
                content_sha = existing_latest.content_sha256
                key_id = existing_latest.signing_key_id
            else:
                raise RuntimeError(
                    f"Existing governed bundle failed strict verification: {errs_existing}"
                )
        else:
            persist_res = persist_approved_concept_to_disk(
                tmp_dir,
                concept_node=concept_node,
                rationale=rationale,
                author=author or f"{actor.name} <{actor.email}>",
                proposed_by=proposed_by,
                effective_from=effective_from,
                steward_id=steward_id,
                signing_key_id=signing_key_id,
                repo_config=repo_config,
                proposal_id=cleanup_proposal_id,
            )
            if not persist_res.get("verified"):
                raise RuntimeError(
                    f"Staged repository failed strict integrity verification: {persist_res.get('verification_errors')}"
                )

            delta_id = str(persist_res["delta_id"] or "")
            content_sha = str(persist_res["content_sha256"] or "")
            key_id = str(persist_res.get("signing_key_id") or signing_key_id or "")

        domain_dir = concept_node.path.split("/", 1)[0] if "/" in concept_node.path else "root"

        rel_paths = [
            concept_node.path,
            f"{domain_dir}/index.md",
            "index.md",
            ".okf/ledger.jsonl",
            "log.md",
            ".well-known/okf-manifest.json",
        ]
        if content_sha:
            rel_paths.append(f".okf/history/{content_sha}.md")

        files_to_upsert: dict[str, str] = {}
        for rel in rel_paths:
            src_file = tmp_dir / rel
            if src_file.exists():
                files_to_upsert[_prefix_subpath(git_cfg.repo_subpath, rel)] = src_file.read_text(
                    encoding="utf-8"
                )

    slug = _slugify(concept_node.path.replace(".md", ""))[:44]
    delta_suffix = _slugify(delta_id or utc_now_iso())[-8:]
    prefix = (git_cfg.branch_prefix or "okf-kb/").rstrip("/") + "/"
    branch_name = branch_name_override or f"{prefix}{slug}-{delta_suffix}"

    files_to_delete: list[str] = []
    if cleanup_proposal_id:
        files_to_delete.append(
            _prefix_subpath(git_cfg.repo_subpath, f".okf/proposals/{cleanup_proposal_id}.json")
        )

    title = concept_node.frontmatter.title or concept_node.path
    pr_title = f"[OKF-Gov Signed] Publish {title} ({concept_node.path})"
    files_bullets = "\n".join(f"- `{p}`" for p in sorted(files_to_upsert.keys()))
    del_section = (
        "\n### Cleaned-Up Draft Staging Files\n"
        + "\n".join(f"- Deleted `{d}`" for d in files_to_delete)
        + "\n"
        if files_to_delete
        else ""
    )

    pr_body = (
        f"## OKF-Gov Cryptographically Governed KB Publication\n\n"
        f"- **Canonical Domain:** `{base_bundle.manifest.canonical_domain}`\n"
        f"- **Concept Path:** `{concept_node.path}` (`{concept_node.frontmatter.type}`)\n"
        f"- **Business Author:** {actor.name} (`{actor.email}`)\n"
        f"- **Approved By (Tier B Steward):** `{steward_id}` (Key `{key_id}`)\n"
        f"- **Signed Delta ID:** `{delta_id}`\n"
        f"- **Content SHA-256:** `{content_sha}`\n"
        f"- **Rationale:** {rationale}\n"
        f"- **Strict Working-Tree Verification:** PASSED (`okf-gov verify --strict-working-tree`)\n\n"
        f"### Atomic Full-Ledger & Progressive Index Files Included\n"
        f"{files_bullets}\n"
        f"{del_section}"
    )
    commit_message = (
        f"okf(kb): publish {concept_node.path} ({delta_id})\n\n"
        f"Rationale: {rationale}\n"
        f"Proposed-By: {actor.name} <{actor.email}>\n"
        f"Approved-By: {steward_id}\n"
        f"OKF-Delta-ID: {delta_id}\n"
        f"Signing-Key-ID: {key_id}\n"
    )

    return PreparedChangeSet(
        mode="signed_governed",
        concept_path=concept_node.path,
        proposal_id=cleanup_proposal_id,
        delta_id=delta_id,
        branch_name=branch_name,
        commit_message=commit_message,
        pr_title=pr_title,
        pr_body=pr_body,
        actor=actor,
        steward_id=steward_id,
        files_to_upsert=files_to_upsert,
        files_to_delete=files_to_delete,
    )


def export_changeset_zip_bytes(changeset: PreparedChangeSet) -> bytes:
    """Package all governed files, PR description, and commit message into a downloadable ZIP bundle."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for rel_path, content in sorted(changeset.files_to_upsert.items()):
            zf.writestr(rel_path, content.encode("utf-8"))
        zf.writestr("PR_DESCRIPTION.md", changeset.pr_body.encode("utf-8"))
        zf.writestr("COMMIT_MESSAGE.txt", changeset.commit_message.encode("utf-8"))
    return buf.getvalue()


def _github_headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _gitlab_headers(token: str) -> dict[str, str]:
    return {
        "PRIVATE-TOKEN": token,
        "Accept": "application/json",
    }


async def _fetch_remote_base_bundle_async(
    client: httpx.AsyncClient,
    git_cfg: GitPublishingConfig,
    token: str,
    fallback_bundle: LoadedOkfBundle,
) -> LoadedOkfBundle:
    """Load the latest manifest, full ledger, and concept metadata from remote ``base_branch``.

    Ensures the new PR chains cleanly onto remote ``main``'s exact ``head_hash`` and includes all
    concepts currently published on ``main`` when regenerating ``index.md`` files.
    """
    sub = (git_cfg.repo_subpath or "").replace("\\", "/").strip("/")
    prefix = f"{sub}/" if sub else ""
    api_base = git_cfg.api_base_url.rstrip("/")

    manifest_rel = _prefix_subpath(sub, ".well-known/okf-manifest.json")
    ledger_rel = _prefix_subpath(sub, ".okf/ledger.jsonl")

    async def _get_file_text(path: str) -> str | None:
        if git_cfg.provider == "github":
            resp = await client.get(
                f"{api_base}/repos/{git_cfg.repository}/contents/{quote(path, safe='/')}",
                params={"ref": git_cfg.base_branch},
                headers=_github_headers(token),
            )
            if resp.status_code == 404:
                return None
            resp.raise_for_status()
            payload = resp.json()
            if isinstance(payload, dict) and payload.get("content"):
                return base64.b64decode(payload["content"]).decode("utf-8")
            return None
        enc_proj = quote(git_cfg.repository, safe="")
        resp = await client.get(
            f"{api_base}/api/v4/projects/{enc_proj}/repository/files/{quote(path, safe='')}/raw",
            params={"ref": git_cfg.base_branch},
            headers=_gitlab_headers(token),
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.text

    manifest_raw = await _get_file_text(manifest_rel)
    ledger_raw = await _get_file_text(ledger_rel)

    if manifest_raw is None or ledger_raw is None:
        return copy.deepcopy(fallback_bundle)

    manifest = OkfDomainManifest.model_validate_json(manifest_raw)

    # List all working .md paths on base_branch under repo_subpath
    md_paths: list[str] = []
    if git_cfg.provider == "github":
        tree_resp = await client.get(
            f"{api_base}/repos/{git_cfg.repository}/git/trees/{quote(git_cfg.base_branch, safe='')}",
            params={"recursive": "1"},
            headers=_github_headers(token),
        )
        if tree_resp.status_code == 200:
            for item in tree_resp.json().get("tree", []):
                p = str(item.get("path", ""))
                if item.get("type") == "blob" and p.startswith(prefix) and p.endswith(".md"):
                    rel = p[len(prefix) :]
                    if not rel.startswith(".") and not rel.endswith("index.md") and rel != "log.md":
                        md_paths.append(rel)
    else:
        enc_proj = quote(git_cfg.repository, safe="")
        tree_resp = await client.get(
            f"{api_base}/api/v4/projects/{enc_proj}/repository/tree",
            params={"ref": git_cfg.base_branch, "path": sub, "recursive": "true", "per_page": "100"},
            headers=_gitlab_headers(token),
        )
        if tree_resp.status_code == 200:
            for item in tree_resp.json():
                p = str(item.get("path", ""))
                if item.get("type") == "blob" and p.startswith(prefix) and p.endswith(".md"):
                    rel = p[len(prefix) :]
                    if not rel.startswith(".") and not rel.endswith("index.md") and rel != "log.md":
                        md_paths.append(rel)

    with tempfile.TemporaryDirectory(prefix="okf_remote_base_") as tmp:
        tmp_dir = Path(tmp) / "repo"
        (tmp_dir / ".well-known").mkdir(parents=True, exist_ok=True)
        (tmp_dir / ".okf" / "history").mkdir(parents=True, exist_ok=True)
        (tmp_dir / ".well-known" / "okf-manifest.json").write_text(manifest_raw, encoding="utf-8")
        (tmp_dir / ".okf" / "ledger.jsonl").write_text(ledger_raw, encoding="utf-8")
        ledger = SidecarLedger.load(tmp_dir)

        nodes: dict[str, ConceptNode] = {}
        for rel in md_paths:
            raw_md = await _get_file_text(_prefix_subpath(sub, rel))
            if raw_md is None or not is_concept_markdown(raw_md):
                continue
            latest = ledger.latest_governing_record(rel)
            node = parse_concept_markdown(
                rel,
                raw_md,
                canonical_domain=manifest.canonical_domain,
                delta_id=latest.delta_id if latest else "uncommitted",
                effective_from=latest.effective_from if latest else None,
                epistemic_status=latest.epistemic_status if latest else EpistemicStatus.ASSERTED,
            )
            nodes[rel] = node
            # Seed snapshot cache so remote base verification & strict indexing stay seamless
            if latest is not None:
                ledger._memory_snapshots[latest.content_sha256] = raw_md

        return LoadedOkfBundle(
            bundle_dir=None,
            manifest=manifest,
            nodes=nodes,
            index_summaries={},
            ledger=ledger,
            template_spec=load_index_template_spec(None),
        )


async def prepare_signed_changeset_against_remote_async(
    fallback_bundle: LoadedOkfBundle,
    *,
    concept_node: ConceptNode,
    rationale: str,
    author: str,
    proposed_by: str,
    effective_from: str,
    steward_id: str,
    signing_key_id: str | None,
    actor: HumanActor,
    git_cfg: GitPublishingConfig,
    repo_config: OkfRepositoryConfig | None = None,
    user_git_token: str | None = None,
    dry_run: bool = False,
    branch_name_override: str | None = None,
    cleanup_proposal_id: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> PreparedChangeSet:
    """Sync against remote ``base_branch`` when live Git token is active, else use ``fallback_bundle``."""
    token, _ = git_cfg.resolve_token(user_git_token if git_cfg.allow_user_token_override else None)
    base_bundle = fallback_bundle
    if not dry_run and git_cfg.enabled and git_cfg.repository.strip() and token:
        client_kwargs: dict[str, Any] = {"timeout": 30.0}
        if transport is not None:
            client_kwargs["transport"] = transport
        async with httpx.AsyncClient(**client_kwargs) as client:
            base_bundle = await _fetch_remote_base_bundle_async(
                client, git_cfg, token, fallback_bundle
            )

    return build_signed_full_ledger_changeset(
        base_bundle,
        concept_node=concept_node,
        rationale=rationale,
        author=author,
        proposed_by=proposed_by,
        effective_from=effective_from,
        steward_id=steward_id,
        signing_key_id=signing_key_id,
        actor=actor,
        git_cfg=git_cfg,
        repo_config=repo_config,
        branch_name_override=branch_name_override,
        cleanup_proposal_id=cleanup_proposal_id,
    )


async def _publish_github_pr_async(
    client: httpx.AsyncClient,
    changeset: PreparedChangeSet,
    git_cfg: GitPublishingConfig,
    token: str,
    auth_mode: str,
) -> dict[str, Any]:
    api_base = git_cfg.api_base_url.rstrip("/")
    repo = git_cfg.repository.strip()
    headers = _github_headers(token)
    owner = repo.split("/", 1)[0]

    # 1. Resolve base branch ref OR existing feature branch ref (supporting Draft -> Signed updates!)
    existing_ref = await client.get(
        f"{api_base}/repos/{repo}/git/ref/heads/{quote(changeset.branch_name, safe='')}",
        headers=headers,
    )
    branch_exists = existing_ref.status_code == 200
    if branch_exists:
        parent_sha = existing_ref.json()["object"]["sha"]
    else:
        base_ref = await client.get(
            f"{api_base}/repos/{repo}/git/ref/heads/{quote(git_cfg.base_branch, safe='')}",
            headers=headers,
        )
        base_ref.raise_for_status()
        parent_sha = base_ref.json()["object"]["sha"]

    commit_resp = await client.get(
        f"{api_base}/repos/{repo}/git/commits/{parent_sha}",
        headers=headers,
    )
    commit_resp.raise_for_status()
    base_tree_sha = commit_resp.json()["tree"]["sha"]

    # 2. Upload blobs + build atomic tree
    tree_entries: list[dict[str, Any]] = []
    for path, content in sorted(changeset.files_to_upsert.items()):
        blob_resp = await client.post(
            f"{api_base}/repos/{repo}/git/blobs",
            headers=headers,
            json={"content": content, "encoding": "utf-8"},
        )
        blob_resp.raise_for_status()
        tree_entries.append(
            {
                "path": path,
                "mode": "100644",
                "type": "blob",
                "sha": blob_resp.json()["sha"],
            }
        )

    if branch_exists:
        for del_path in changeset.files_to_delete:
            tree_entries.append(
                {
                    "path": del_path,
                    "mode": "100644",
                    "type": "blob",
                    "sha": None,
                }
            )

    tree_resp = await client.post(
        f"{api_base}/repos/{repo}/git/trees",
        headers=headers,
        json={"base_tree": base_tree_sha, "tree": tree_entries},
    )
    tree_resp.raise_for_status()
    new_tree_sha = tree_resp.json()["sha"]

    # 3. Create commit with human business author + bot committer (hybrid identity)
    commit_payload: dict[str, Any] = {
        "message": changeset.commit_message,
        "tree": new_tree_sha,
        "parents": [parent_sha],
        "author": {"name": changeset.actor.name, "email": changeset.actor.email},
    }
    if auth_mode == "service_bot":
        commit_payload["committer"] = {
            "name": git_cfg.bot_committer_name,
            "email": git_cfg.bot_committer_email,
        }

    new_commit_resp = await client.post(
        f"{api_base}/repos/{repo}/git/commits",
        headers=headers,
        json=commit_payload,
    )
    new_commit_resp.raise_for_status()
    new_commit_sha = new_commit_resp.json()["sha"]

    # 4. Create or fast-forward branch ref
    if branch_exists:
        ref_upd = await client.patch(
            f"{api_base}/repos/{repo}/git/refs/heads/{quote(changeset.branch_name, safe='')}",
            headers=headers,
            json={"sha": new_commit_sha},
        )
        ref_upd.raise_for_status()
    else:
        ref_cr = await client.post(
            f"{api_base}/repos/{repo}/git/refs",
            headers=headers,
            json={"ref": f"refs/heads/{changeset.branch_name}", "sha": new_commit_sha},
        )
        ref_cr.raise_for_status()

    # 5. Open new Pull Request or update existing open Pull Request on that branch
    existing_prs_resp = await client.get(
        f"{api_base}/repos/{repo}/pulls",
        headers=headers,
        params={"head": f"{owner}:{changeset.branch_name}", "state": "open"},
    )
    existing_prs = existing_prs_resp.json() if existing_prs_resp.status_code == 200 else []

    if existing_prs:
        pr_num = existing_prs[0]["number"]
        pr_upd = await client.patch(
            f"{api_base}/repos/{repo}/pulls/{pr_num}",
            headers=headers,
            json={
                "title": changeset.pr_title,
                "body": changeset.pr_body,
            },
        )
        pr_upd.raise_for_status()
        pr_data = pr_upd.json()
        status = "pr_updated"
    else:
        pr_cr = await client.post(
            f"{api_base}/repos/{repo}/pulls",
            headers=headers,
            json={
                "title": changeset.pr_title,
                "head": changeset.branch_name,
                "base": git_cfg.base_branch,
                "body": changeset.pr_body,
                "draft": changeset.mode == "draft_proposal",
            },
        )
        pr_cr.raise_for_status()
        pr_data = pr_cr.json()
        status = "pr_opened"

        if git_cfg.pr_labels:
            await client.post(
                f"{api_base}/repos/{repo}/issues/{pr_data['number']}/labels",
                headers=headers,
                json={"labels": git_cfg.pr_labels},
            )
        if git_cfg.pr_reviewers:
            await client.post(
                f"{api_base}/repos/{repo}/pulls/{pr_data['number']}/requested_reviewers",
                headers=headers,
                json={"reviewers": git_cfg.pr_reviewers},
            )

    return {
        "status": status,
        "auth_mode": auth_mode,
        "provider": "github",
        "repository": repo,
        "base_branch": git_cfg.base_branch,
        "branch_name": changeset.branch_name,
        "commit_sha": new_commit_sha,
        "pr_number": pr_data.get("number"),
        "pr_url": pr_data.get("html_url"),
        **changeset.to_summary_dict(),
    }


async def _publish_gitlab_mr_async(
    client: httpx.AsyncClient,
    changeset: PreparedChangeSet,
    git_cfg: GitPublishingConfig,
    token: str,
    auth_mode: str,
) -> dict[str, Any]:
    api_base = git_cfg.api_base_url.rstrip("/")
    repo = git_cfg.repository.strip()
    enc_repo = quote(repo, safe="")
    headers = _gitlab_headers(token)

    branch_check = await client.get(
        f"{api_base}/api/v4/projects/{enc_repo}/repository/branches/{quote(changeset.branch_name, safe='')}",
        headers=headers,
    )
    branch_exists = branch_check.status_code == 200
    target_ref = changeset.branch_name if branch_exists else git_cfg.base_branch

    actions: list[dict[str, Any]] = []
    for path, content in sorted(changeset.files_to_upsert.items()):
        probe = await client.get(
            f"{api_base}/api/v4/projects/{enc_repo}/repository/files/{quote(path, safe='')}",
            params={"ref": target_ref},
            headers=headers,
        )
        actions.append(
            {
                "action": "update" if probe.status_code == 200 else "create",
                "file_path": path,
                "content": content,
            }
        )
    if branch_exists:
        for del_path in changeset.files_to_delete:
            actions.append({"action": "delete", "file_path": del_path})

    commit_body: dict[str, Any] = {
        "branch": changeset.branch_name,
        "commit_message": changeset.commit_message,
        "author_name": changeset.actor.name,
        "author_email": changeset.actor.email,
        "actions": actions,
    }
    if not branch_exists:
        commit_body["start_branch"] = git_cfg.base_branch

    c_resp = await client.post(
        f"{api_base}/api/v4/projects/{enc_repo}/repository/commits",
        headers=headers,
        json=commit_body,
    )
    c_resp.raise_for_status()
    commit_sha = c_resp.json().get("id")

    mrs_resp = await client.get(
        f"{api_base}/api/v4/projects/{enc_repo}/merge_requests",
        headers=headers,
        params={"source_branch": changeset.branch_name, "state": "opened"},
    )
    existing_mrs = mrs_resp.json() if mrs_resp.status_code == 200 else []
    mr_title = f"Draft: {changeset.pr_title}" if changeset.mode == "draft_proposal" else changeset.pr_title

    if existing_mrs:
        mr_iid = existing_mrs[0]["iid"]
        upd = await client.put(
            f"{api_base}/api/v4/projects/{enc_repo}/merge_requests/{mr_iid}",
            headers=headers,
            json={"title": mr_title, "description": changeset.pr_body},
        )
        upd.raise_for_status()
        mr_data = upd.json()
        status = "pr_updated"
    else:
        cr = await client.post(
            f"{api_base}/api/v4/projects/{enc_repo}/merge_requests",
            headers=headers,
            json={
                "source_branch": changeset.branch_name,
                "target_branch": git_cfg.base_branch,
                "title": mr_title,
                "description": changeset.pr_body,
                "labels": ",".join(git_cfg.pr_labels) if git_cfg.pr_labels else None,
                "remove_source_branch": True,
            },
        )
        cr.raise_for_status()
        mr_data = cr.json()
        status = "pr_opened"

    return {
        "status": status,
        "auth_mode": auth_mode,
        "provider": "gitlab",
        "repository": repo,
        "base_branch": git_cfg.base_branch,
        "branch_name": changeset.branch_name,
        "commit_sha": commit_sha,
        "pr_number": mr_data.get("iid"),
        "pr_url": mr_data.get("web_url"),
        **changeset.to_summary_dict(),
    }


async def open_git_pull_request_async(
    changeset: PreparedChangeSet,
    git_cfg: GitPublishingConfig,
    *,
    user_git_token: str | None = None,
    dry_run: bool = False,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Open or update a GitHub PR / GitLab MR atomically, or return a safe Dry-Run PR Preview."""
    token, auth_mode = git_cfg.resolve_token(
        user_git_token if git_cfg.allow_user_token_override else None
    )

    if dry_run or not git_cfg.enabled or not git_cfg.repository.strip() or not token:
        reasons: list[str] = []
        if dry_run:
            reasons.append("Dry-run preview requested.")
        else:
            if not git_cfg.enabled:
                reasons.append("publishing.git.enabled is false in config/okf_gov.yaml.")
            if not git_cfg.repository.strip():
                reasons.append("publishing.git.repository is blank.")
            if not token:
                reasons.append(f"Env var {git_cfg.token_env_var} is not set.")
        return {
            "status": "dry_run",
            "auth_mode": auth_mode,
            "provider": git_cfg.provider,
            "repository": git_cfg.repository or "(not configured)",
            "base_branch": git_cfg.base_branch,
            "pr_number": None,
            "pr_url": None,
            "commit_sha": None,
            "dry_run_reasons": reasons,
            **changeset.to_summary_dict(),
        }

    client_kwargs: dict[str, Any] = {"timeout": 30.0}
    if transport is not None:
        client_kwargs["transport"] = transport

    async with httpx.AsyncClient(**client_kwargs) as client:
        if git_cfg.provider == "gitlab":
            return await _publish_gitlab_mr_async(client, changeset, git_cfg, token, auth_mode)
        return await _publish_github_pr_async(client, changeset, git_cfg, token, auth_mode)
