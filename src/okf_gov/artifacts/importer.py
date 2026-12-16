"""Generalizable KB Onboarding & Repository Bootstrap Engine for OKF-Gov Alpha.

Allows any organization to:
1. Initialize a clean governed OKF repository from ``config/okf_gov.yaml`` (or an in-memory
   ``OkfRepositoryConfig``), generating ``.well-known/okf-manifest.json``, ``.okf/ledger.jsonl``,
   ``.okf/history/``, ``log.md``, and deterministic ``index.md``.
2. Batch-import existing Markdown/text KBs (from a local directory or uploaded payload list)
   through the 3-Stage Google ADK Ingestion Skill (``ParserAgent -> GraphLinkerAgent ->
   DeltaDispatcherAgent``), optionally signing an initial baseline commit with the configured
   Tier B Steward key during bootstrap, or leaving drafts in ``proposed`` awaiting Steward review.
"""

from __future__ import annotations

import asyncio
import base64
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from okf_gov.agents.ingestion_skill import run_ingestion_via_adk
from okf_gov.artifacts.pdf_extractor import extract_pdf_bytes_to_okf_collateral
from okf_gov.core.config import OkfRepositoryConfig, load_repository_config, utc_now_iso
from okf_gov.core.crypto import build_domain_manifest
from okf_gov.core.index_builder import (
    load_index_template_spec,
    parse_root_index_metadata,
    write_progressive_indexes,
)
from okf_gov.core.ledger import SidecarLedger
from okf_gov.core.models import GovernanceTier, LoadedOkfBundle
from okf_gov.core.security import validate_safe_concept_path
from okf_gov.governance.gateway import GovernanceGateway


@dataclass
class ImportedDocumentOutcome:
    """Result for a single document processed during batch KB onboarding."""

    concept_path: str
    proposal_id: str
    workflow_state: str
    governance_tier: str
    epistemic_status: str
    committed_delta_id: str | None = None
    discovered_links: list[str] = field(default_factory=list)
    quarantined_injections: list[str] = field(default_factory=list)
    source_format: str = "markdown"
    source_pages: int | None = None
    error: str | None = None


@dataclass
class ImportSummary:
    """Aggregate summary of a generalizable KB batch import operation."""

    bundle_dir: str
    canonical_domain: str
    total_files: int
    succeeded: int
    committed_count: int
    pending_tier_b_count: int
    quarantined_injections_total: int
    verified: bool
    verification_errors: list[str]
    items: list[ImportedDocumentOutcome] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def init_governed_repository(
    target_dir: Path,
    *,
    repo_config: OkfRepositoryConfig | None = None,
    overwrite_manifest: bool = False,
) -> LoadedOkfBundle:
    """Initialize a brand-new, domain-agnostic governed OKF-Gov Alpha repository on disk."""
    cfg = repo_config or load_repository_config()
    target_dir.mkdir(parents=True, exist_ok=True)
    well_known = target_dir / ".well-known"
    well_known.mkdir(parents=True, exist_ok=True)

    manifest_path = well_known / "okf-manifest.json"
    if overwrite_manifest or not manifest_path.exists():
        manifest = build_domain_manifest(
            cfg.canonical_domain,
            keys_spec=[k.model_dump() for k in cfg.keys],
        )
        manifest_path.write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    else:
        from okf_gov.core.models import OkfDomainManifest

        manifest = OkfDomainManifest.model_validate_json(
            manifest_path.read_text(encoding="utf-8")
        )

    ledger = SidecarLedger.load(target_dir) if (target_dir / ".okf" / "ledger.jsonl").exists() else SidecarLedger(bundle_dir=target_dir)
    ledger.save(target_dir)
    template_spec = load_index_template_spec(target_dir)
    template_spec.okf_version = (cfg.okf_version or "0.3").strip()
    template_spec.include_root_frontmatter = template_spec.okf_version == "0.3"
    if cfg.bundle_title:
        template_spec.bundle_title = cfg.bundle_title
    if cfg.bundle_description:
        template_spec.bundle_description = cfg.bundle_description
    if cfg.bundle_license:
        template_spec.bundle_license = cfg.bundle_license
    from okf_gov.core.index_builder import INDEX_TEMPLATE_REL_PATH, IndexTemplateSpec
    import yaml as _yaml

    if template_spec != IndexTemplateSpec():
        tpl_out = target_dir / INDEX_TEMPLATE_REL_PATH
        tpl_out.parent.mkdir(parents=True, exist_ok=True)
        tpl_out.write_text(
            _yaml.safe_dump(template_spec.model_dump(mode="json"), sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
    index_summaries = write_progressive_indexes(
        target_dir,
        {},
        canonical_domain=manifest.canonical_domain,
        template_spec=template_spec,
    )
    return LoadedOkfBundle(
        bundle_dir=target_dir,
        manifest=manifest,
        nodes={},
        index_summaries=index_summaries,
        ledger=ledger,
        template_spec=template_spec,
        root_metadata=parse_root_index_metadata(index_summaries.get("index.md", "")),
    )


async def import_kb_documents_async(
    documents: list[dict[str, Any]],
    *,
    gateway: GovernanceGateway,
    bundle: LoadedOkfBundle,
    repo_config: OkfRepositoryConfig | None = None,
    bootstrap_sign: bool = False,
    prefer_live: bool = False,
    model_name: str | None = None,
    default_domain_dir: str = "concepts",
) -> ImportSummary:
    """Import an arbitrary list of raw KB documents into a governed OKF bundle via the ADK Ingestion Skill.

    Each item in ``documents`` must provide ``raw_collateral`` (or ``content``) and optionally
    ``concept_path`` (or ``filename``), ``title``, ``concept_type``, ``author``, ``rationale``,
    and ``effective_from``.
    """
    cfg = repo_config or load_repository_config()
    tier_b_key = (
        bundle.manifest.resolve_active_key_id(GovernanceTier.TIER_B)
        if bundle.manifest
        else None
    )
    steward_id = cfg.effective_steward_actor
    outcomes: list[ImportedDocumentOutcome] = []
    committed_count = 0
    pending_count = 0
    quarantined_total = 0

    for idx, doc in enumerate(documents, start=1):
        raw_path_hint = str(
            doc.get("concept_path") or doc.get("filename") or f"{default_domain_dir}/doc_{idx:03d}.md"
        ).strip()
        raw_path_hint = raw_path_hint.replace("\\", "/").lstrip("/")

        pdf_bytes: bytes | None = doc.get("pdf_bytes")
        b64_payload = doc.get("content_base64")
        is_pdf = (
            pdf_bytes is not None
            or str(doc.get("source_format") or "").lower() == "pdf"
            or (bool(b64_payload) and raw_path_hint.lower().endswith(".pdf"))
        )

        source_format = "pdf" if is_pdf else ("text" if raw_path_hint.lower().endswith(".txt") else "markdown")
        source_pages: int | None = None
        doc_title = doc.get("title")
        doc_type = doc.get("concept_type")
        doc_rationale = doc.get("rationale")

        try:
            if is_pdf:
                if pdf_bytes is None:
                    if not b64_payload:
                        raise ValueError(f"PDF item '{raw_path_hint}' is missing pdf_bytes/content_base64.")
                    pdf_bytes = base64.b64decode(str(b64_payload), validate=False)
                extracted = extract_pdf_bytes_to_okf_collateral(
                    pdf_bytes,
                    filename=raw_path_hint,
                    default_domain_dir=default_domain_dir,
                    concept_path_override=raw_path_hint if "/" in raw_path_hint else None,
                    title_override=doc_title,
                    concept_type_override=doc_type,
                )
                raw_content = extracted.markdown_collateral
                raw_path = extracted.suggested_path
                doc_title = doc_title or extracted.title
                doc_type = doc_type or extracted.concept_type
                doc_rationale = doc_rationale or extracted.rationale
                source_pages = extracted.page_count
            else:
                raw_content = str(doc.get("raw_collateral") or doc.get("content") or "").strip()
                if not raw_content:
                    continue
                raw_path = raw_path_hint
                if "/" not in raw_path:
                    raw_path = f"{default_domain_dir}/{raw_path}"
                if raw_path.lower().endswith(".txt"):
                    raw_path = raw_path[:-4] + ".md"
                elif raw_path.lower().endswith(".markdown"):
                    raw_path = raw_path[:-9] + ".md"
                elif not raw_path.lower().endswith(".md"):
                    raw_path = raw_path + ".md"

            safe_path = validate_safe_concept_path(raw_path)
            res = await run_ingestion_via_adk(
                gateway,
                concept_path=safe_path,
                raw_collateral=raw_content,
                title=doc_title,
                concept_type=str(doc_type or "Knowledge Concept"),
                author=str(doc.get("author") or "KB Importer"),
                rationale=str(doc_rationale or f"Imported knowledge document {safe_path}"),
                effective_from=doc.get("effective_from") or utc_now_iso(),
                proposed_by=cfg.producer_id,
                prefer_live=prefer_live,
                model_name=model_name,
            )
            out = res.governance_outcome
            quarantined_total += len(res.quarantined_injections)
            committed_delta_id = out.delta_record.delta_id if out.delta_record else None

            if (
                bootstrap_sign
                and out.governance_tier == GovernanceTier.TIER_B
                and not out.auto_approved
                and tier_b_key is not None
                and out.attester_passed is not False
            ):
                appr = gateway.approve_tier_b_proposal(
                    res.proposal_id,
                    steward_id=steward_id,
                    signing_key_id=tier_b_key,
                )
                out = appr
                committed_delta_id = appr.delta_record.delta_id if appr.delta_record else None

            if committed_delta_id:
                committed_count += 1
            else:
                pending_count += 1

            outcomes.append(
                ImportedDocumentOutcome(
                    concept_path=res.concept_path,
                    proposal_id=res.proposal_id,
                    workflow_state=out.workflow_state.value,
                    governance_tier=out.governance_tier.value,
                    epistemic_status=out.epistemic_status.value,
                    committed_delta_id=committed_delta_id,
                    discovered_links=list(res.discovered_links),
                    quarantined_injections=list(res.quarantined_injections),
                    source_format=source_format,
                    source_pages=source_pages,
                )
            )
        except Exception as exc:
            outcomes.append(
                ImportedDocumentOutcome(
                    concept_path=raw_path_hint,
                    proposal_id="",
                    workflow_state="failed",
                    governance_tier="Tier B",
                    epistemic_status="proposed",
                    source_format=source_format,
                    source_pages=source_pages,
                    error=str(exc),
                )
            )

    bundle.nodes = gateway.nodes_by_path
    bundle.index_summaries = gateway.index_summaries
    ok, errs = bundle.ledger.verify_bundle(
        bundle.manifest,
        bundle_dir=bundle.bundle_dir,
        nodes_on_disk=bundle.nodes if bundle.bundle_dir is None else None,
    )
    succeeded = sum(1 for item in outcomes if item.error is None)
    return ImportSummary(
        bundle_dir=str(bundle.bundle_dir or "<in-memory>"),
        canonical_domain=bundle.manifest.canonical_domain,
        total_files=len(outcomes),
        succeeded=succeeded,
        committed_count=committed_count,
        pending_tier_b_count=pending_count,
        quarantined_injections_total=quarantined_total,
        verified=ok,
        verification_errors=errs,
        items=outcomes,
    )


def import_kb_directory(
    source_dir: Path,
    target_dir: Path,
    *,
    repo_config: OkfRepositoryConfig | None = None,
    bootstrap_sign: bool = False,
    prefer_live: bool = False,
    model_name: str | None = None,
    default_domain_dir: str = "concepts",
) -> ImportSummary:
    """Walk a local folder of ``.md`` / ``.markdown`` / ``.txt`` / ``.pdf`` KBs and onboard them into a governed OKF repository."""
    from okf_gov.artifacts.builder import load_okf_bundle

    cfg = repo_config or load_repository_config()
    if not (target_dir / ".well-known" / "okf-manifest.json").exists():
        bundle = init_governed_repository(target_dir, repo_config=cfg)
    else:
        bundle = load_okf_bundle(target_dir)

    gateway = GovernanceGateway(
        bundle_dir=target_dir,
        manifest=bundle.manifest,
        ledger=bundle.ledger,
        nodes_by_path=bundle.nodes,
        index_summaries=bundle.index_summaries,
        template_spec=bundle.template_spec,
    )

    docs: list[dict[str, Any]] = []
    for file_path in sorted(source_dir.rglob("*")):
        suffix = file_path.suffix.lower()
        if not file_path.is_file() or suffix not in (".md", ".markdown", ".txt", ".pdf"):
            continue
        rel = file_path.relative_to(source_dir)
        if any(part.startswith(".") for part in rel.parts):
            continue
        if file_path.name.lower() in ("index.md", "log.md", "readme.md"):
            continue
        rel_posix = rel.as_posix()
        if suffix == ".pdf":
            docs.append(
                {
                    "concept_path": rel_posix,
                    "pdf_bytes": file_path.read_bytes(),
                    "source_format": "pdf",
                }
            )
        else:
            docs.append(
                {
                    "concept_path": rel_posix,
                    "raw_collateral": file_path.read_text(encoding="utf-8"),
                    "rationale": f"Onboarded KB file {rel_posix} from {source_dir.name}",
                }
            )

    return asyncio.run(
        import_kb_documents_async(
            docs,
            gateway=gateway,
            bundle=bundle,
            repo_config=cfg,
            bootstrap_sign=bootstrap_sign,
            prefer_live=prefer_live,
            model_name=model_name,
            default_domain_dir=default_domain_dir,
        )
    )
