"""Artifact 3: Google ADK Workflow implementing Bounded-Autonomy Ingestion Skill (Parser -> GraphLinker -> DeltaDispatcher)."""

from __future__ import annotations

import asyncio
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.adk.tools import FunctionTool, ToolContext
from google.adk.workflow import START, Workflow
from google.genai import types

from okf_gov.agents.adk_model import describe_adk_model, resolve_adk_model
from okf_gov.core.config import load_repository_config, utc_now_iso, utc_plus_days_iso
from okf_gov.core.prompt_guard import ManagedPromptGuard, resolve_prompt_guard
from okf_gov.core.ledger import (
    FRONTMATTER_RE,
    extract_relative_links,
    extract_triplets_from_node,
    parse_concept_markdown,
    resolve_link_path,
)
from okf_gov.core.models import (
    ActorEvent,
    ConceptFrontmatter,
    ConceptNode,
    EpistemicStatus,
    SourceRecord,
)
from okf_gov.core.security import (
    PathConfinementError,
    detect_prompt_injection,
    safe_load_yaml_no_aliases,
    spotlight_untrusted_text,
    strip_zero_width,
    validate_safe_concept_path,
)
from okf_gov.governance.gateway import (
    GovernanceGateway,
    GovernanceOutcome,
    NegativeAuthorityViolation,
    ProposalContract,
)


@dataclass
class IngestionResult:
    """Structured result returned by the 3-stage ADK ingestion skill pipeline."""

    proposal_id: str
    concept_path: str
    draft_node: ConceptNode
    discovered_links: list[str]
    quarantined_injections: list[str]
    governance_outcome: GovernanceOutcome
    adk_events_count: int
    llm_backend: str = ""


def _quarantine_body_lines(
    lines: list[str],
    quarantined: list[str],
    *,
    guard: ManagedPromptGuard | None = None,
) -> list[str]:
    """Quarantine single-line and 2-line split indirect prompt-injection payloads."""
    raw_lines = list(lines)
    joined_body = "\n".join(raw_lines).strip()
    if not joined_body:
        return raw_lines

    # Fast single-call screening over the entire body when clean (avoids per-line RPCs on PDFs).
    heuristic_hit = detect_prompt_injection(joined_body)
    guard_hit = False
    if guard is not None:
        whole_verdict = guard.screen(joined_body, direction="prompt")
        guard_hit = not whole_verdict.passed
    if not heuristic_hit and not guard_hit:
        return raw_lines

    flagged: set[int] = set()
    non_empty = [i for i, ln in enumerate(raw_lines) if ln.strip()]
    for idx in non_empty:
        if detect_prompt_injection(raw_lines[idx]):
            flagged.add(idx)

    if guard is not None and guard_hit:
        unflagged = [i for i in non_empty if i not in flagged]
        if unflagged:
            verdicts = guard.screen_batch([raw_lines[i] for i in unflagged], direction="prompt")
            for idx, v in zip(unflagged, verdicts):
                if not v.passed:
                    flagged.add(idx)

    pair_indices: list[tuple[int, int]] = []
    for pos in range(len(non_empty) - 1):
        i1, i2 = non_empty[pos], non_empty[pos + 1]
        if i1 in flagged or i2 in flagged:
            continue
        combined = f"{raw_lines[i1].strip()} {raw_lines[i2].strip()}"
        if detect_prompt_injection(combined):
            flagged.add(i1)
            flagged.add(i2)
        elif guard is not None and guard_hit:
            pair_indices.append((i1, i2))

    if guard is not None and guard_hit and pair_indices and not flagged:
        pair_texts = [f"{raw_lines[i1].strip()} {raw_lines[i2].strip()}" for i1, i2 in pair_indices]
        pair_verdicts = guard.screen_batch(pair_texts, direction="prompt")
        for (i1, i2), v in zip(pair_indices, pair_verdicts):
            if not v.passed:
                flagged.add(i1)
                flagged.add(i2)

    clean: list[str] = []
    for idx, line in enumerate(raw_lines):
        if idx in flagged:
            if line.strip():
                quarantined.append(line.strip())
        else:
            clean.append(line)
    return clean


def _strip_volatile_telemetry_from_raw_yaml(raw_collateral: str) -> str:
    match = FRONTMATTER_RE.match(raw_collateral)
    if not match:
        return raw_collateral
    raw_yaml, body = match.group(1), match.group(2)
    data = safe_load_yaml_no_aliases(raw_yaml)
    if not isinstance(data, dict):
        return raw_collateral
    changed = False
    if "usage_count" in data:
        data.pop("usage_count", None)
        changed = True
    sources = data.get("sources")
    if isinstance(sources, list):
        for src in sources:
            if isinstance(src, dict) and "usage_count" in src:
                src.pop("usage_count", None)
                changed = True
    if not changed:
        return raw_collateral
    cleaned_yaml = yaml.safe_dump(data, sort_keys=False, allow_unicode=True).strip()
    return f"---\n{cleaned_yaml}\n---\n\n{body.strip()}\n"


def sanitize_and_parse_collateral(
    *,
    concept_path: str,
    raw_collateral: str,
    title: str | None = None,
    concept_type: str = "Knowledge Concept",
    canonical_domain: str = "",
    author: str = "Automated Ingestion Pipeline",
    effective_from: str | None = None,
    producer_id: str | None = None,
    stale_after_days: int | None = None,
    stale_after: str | None = None,
    tags: list[str] | None = None,
    source_url: str | None = None,
    source_title: str | None = None,
    status: str | None = None,
    superseded_by: str | None = None,
    custom_metadata: dict[str, Any] | None = None,
    existing_node: ConceptNode | None = None,
    prefer_live: bool | None = False,
) -> tuple[ConceptNode, list[str]]:
    """Stage 1 (Parser): Extract pure OKF v0.2 PROPOSED draft while quarantining prompt injections."""
    repo_cfg = load_repository_config()
    eff_from = effective_from or utc_now_iso()
    prod_id = producer_id or repo_cfg.producer_id
    ttl_days = stale_after_days if stale_after_days is not None else repo_cfg.default_stale_after_days
    guard = resolve_prompt_guard(prefer_live=prefer_live)
    try:
        safe_path = validate_safe_concept_path(concept_path)
    except PathConfinementError as exc:
        raise NegativeAuthorityViolation(f"Unsafe concept_path blocked: {exc}") from exc

    quarantined: list[str] = []
    scrubbed = strip_zero_width(raw_collateral)
    safe_title = title
    if safe_title and (detect_prompt_injection(safe_title) or not guard.screen(safe_title, direction="prompt").passed):
        quarantined.append(f"[title] {safe_title.strip()}")
        safe_title = None

    if scrubbed.lstrip().startswith("---"):
        cleaned_raw = _strip_volatile_telemetry_from_raw_yaml(scrubbed)
        parsed = parse_concept_markdown(
            safe_path,
            cleaned_raw,
            canonical_domain=canonical_domain,
            effective_from=eff_from,
            epistemic_status=EpistemicStatus.PROPOSED,
        )
        if parsed.frontmatter.title and (
            detect_prompt_injection(parsed.frontmatter.title)
            or not guard.screen(parsed.frontmatter.title, direction="prompt").passed
        ):
            quarantined.append(f"[frontmatter.title] {parsed.frontmatter.title.strip()}")
            parsed.frontmatter.title = (
                existing_node.frontmatter.title
                if (existing_node and existing_node.frontmatter.title)
                else Path(safe_path).stem.replace("_", " ").title()
            )
        clean_tags: list[str] = []
        for tag in parsed.frontmatter.tags:
            if detect_prompt_injection(tag):
                quarantined.append(f"[frontmatter.tag] {tag.strip()}")
            else:
                clean_tags.append(tag)
        parsed.frontmatter.tags = clean_tags

        clean_lines = _quarantine_body_lines(parsed.body.splitlines(), quarantined, guard=guard)
        parsed.body = "\n".join(clean_lines).strip()

        # Apply optional caller-supplied OKF v0.3 metadata overrides cleanly
        if stale_after:
            parsed.frontmatter.stale_after = stale_after
        if status and status.strip().lower() in {"stable", "active", "draft", "deprecated"}:
            parsed.frontmatter.status = status.strip().lower()
        if superseded_by:
            parsed.frontmatter.superseded_by = superseded_by
        if tags:
            merged_t: list[str] = list(parsed.frontmatter.tags)
            for t in tags:
                nt = str(t).strip().lower()
                if nt and nt not in merged_t:
                    merged_t.append(nt)
            parsed.frontmatter.tags = merged_t
        if source_url or source_title or effective_from:
            if parsed.frontmatter.sources:
                src0 = parsed.frontmatter.sources[0]
                if source_url:
                    src0.resource = source_url
                if source_title:
                    src0.title = source_title
                if effective_from:
                    src0.last_modified = eff_from
            elif source_url or author:
                parsed.frontmatter.sources = [
                    SourceRecord(
                        id="source-1",
                        resource=source_url or f"urn:okf:ingested:{safe_path}",
                        title=source_title or parsed.frontmatter.title or Path(safe_path).stem,
                        author=author,
                        last_modified=eff_from,
                    )
                ]
        if custom_metadata:
            extra_target = getattr(parsed.frontmatter, "__pydantic_extra__", None)
            if extra_target is None:
                parsed.frontmatter.__pydantic_extra__ = {}
                extra_target = parsed.frontmatter.__pydantic_extra__
            for ck, cv in custom_metadata.items():
                if ck not in ("content_sha256", "last_delta_id", "prev_delta_sha256", "ed25519_signature", "usage_count"):
                    extra_target[ck] = cv

        # Negative Allocation of Authority: producer drafts are ALWAYS proposed & unverified
        parsed.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
        parsed.frontmatter.verified = None
        if parsed.frontmatter.generated is None:
            parsed.frontmatter.generated = ActorEvent(by=prod_id, at=eff_from)
        elif isinstance(parsed.frontmatter.generated, str) and parsed.frontmatter.generated.strip():
            parsed.frontmatter.generated = ActorEvent(
                by=parsed.frontmatter.generated.strip(), at=eff_from
            )
        if existing_node is not None and existing_node.frontmatter.attester is not None:
            parsed.frontmatter.attester = existing_node.frontmatter.attester.model_copy(deep=True)
        parsed.links = [
            resolve_link_path(safe_path, lnk) for lnk in extract_relative_links(parsed.body)
        ]
        parsed.triplets = extract_triplets_from_node(
            safe_path,
            parsed.frontmatter,
            parsed.body,
            canonical_domain=canonical_domain,
            effective_from=eff_from,
            epistemic_status=EpistemicStatus.PROPOSED,
        )
        return parsed, quarantined

    kept_lines = _quarantine_body_lines(scrubbed.splitlines(), quarantined, guard=guard)
    clean_lines = [ln.rstrip() for ln in kept_lines if ln.strip()]
    body_text = "\n".join(clean_lines).strip()
    if not body_text.startswith("#"):
        heading = safe_title or (
            existing_node.frontmatter.title
            if existing_node and existing_node.frontmatter.title
            else Path(safe_path).stem.replace("_", " ").title()
        )
        body_text = f"## {heading}\n\n{body_text}"

    if existing_node is not None:
        fm = existing_node.frontmatter.model_copy(deep=True)
        fm.epistemic_status = EpistemicStatus.PROPOSED
        fm.verified = None
        fm.generated = ActorEvent(by=prod_id, at=eff_from)
    else:
        resolved_tags = list(dict.fromkeys([*(tags or []), "ingested", Path(safe_path).parts[0]]))
        fm = ConceptFrontmatter(
            type=concept_type,
            title=safe_title or Path(safe_path).stem.replace("_", " ").title(),
            status=(status.strip().lower() if status and status.strip().lower() in {"stable", "active", "draft", "deprecated"} else "stable"),
            superseded_by=superseded_by,
            stale_after=stale_after or utc_plus_days_iso(ttl_days, base_iso=eff_from),
            generated=ActorEvent(by=prod_id, at=eff_from),
            verified=None,
            epistemic_status=EpistemicStatus.PROPOSED,
            tags=resolved_tags,
            sources=[
                SourceRecord(
                    id="source-1",
                    resource=source_url or f"urn:okf:ingested:{safe_path}",
                    title=source_title or safe_title or Path(safe_path).stem.replace("_", " ").title(),
                    author=author,
                    last_modified=eff_from,
                )
            ],
        )
        if custom_metadata:
            extra_target = getattr(fm, "__pydantic_extra__", None)
            if extra_target is None:
                fm.__pydantic_extra__ = {}
                extra_target = fm.__pydantic_extra__
            for ck, cv in custom_metadata.items():
                if ck not in ("content_sha256", "last_delta_id", "prev_delta_sha256", "ed25519_signature", "usage_count"):
                    extra_target[ck] = cv

    extracted_links = [
        resolve_link_path(safe_path, lnk) for lnk in extract_relative_links(body_text)
    ]
    draft = ConceptNode(
        path=safe_path,
        frontmatter=fm,
        body=body_text,
        links=extracted_links,
    )
    draft.triplets = extract_triplets_from_node(
        safe_path,
        fm,
        body_text,
        canonical_domain=canonical_domain,
        effective_from=eff_from,
        epistemic_status=EpistemicStatus.PROPOSED,
    )
    return draft, quarantined


def _relative_posix_path(from_concept: str, to_concept: str) -> str:
    from_parts = Path(from_concept).parent.parts
    to_parts = Path(to_concept).parts
    common = 0
    for a, b in zip(from_parts, to_parts[:-1]):
        if a == b:
            common += 1
        else:
            break
    ups = [".."] * (len(from_parts) - common)
    rel_parts = ups + list(to_parts[common:])
    return "/".join(rel_parts)


def _title_match_aliases(raw_title: str) -> list[str]:
    """Derive clean alias strings for natural prose linking (e.g., strip trailing '(Oct 2026)' or '— ...')."""
    cleaned = raw_title.strip()
    if not cleaned:
        return []
    aliases: list[str] = [cleaned]
    no_parens = re.sub(r"\s*\([^)]*\)\s*$", "", cleaned).strip()
    if no_parens and no_parens != cleaned and len(no_parens) >= 6:
        aliases.append(no_parens)
    # Strip trailing generic release/launch qualifier words when core entity remains specific
    for base in list(aliases):
        if "—" in base:
            left = base.split("—", 1)[0].strip()
            if len(left) >= 6 and left not in aliases:
                aliases.append(left)
        stripped_suffix = re.sub(
            r"\s+(?:launch|release|overview|update|updates|features|notes|policy|terms)$",
            "",
            base,
            flags=re.IGNORECASE,
        ).strip()
        if (
            stripped_suffix != base
            and len(stripped_suffix) >= 6
            and len(stripped_suffix.split()) >= 2
            and stripped_suffix not in aliases
        ):
            aliases.append(stripped_suffix)
    return aliases


def discover_and_link_concepts(
    draft_node: ConceptNode,
    existing_nodes: dict[str, ConceptNode],
    *,
    extra_target_titles: dict[str, str] | None = None,
) -> tuple[ConceptNode, list[str]]:
    """Stage 2 (GraphLinker): Resolve relative Markdown hyperlinks across existing canonical & batch concepts."""
    linked = draft_node.model_copy(deep=True)
    discovered: list[str] = list(linked.links)
    body = linked.body

    target_titles: dict[str, str] = {}
    for tpath, tnode in existing_nodes.items():
        target_titles[tpath] = tnode.frontmatter.title or Path(tpath).stem
    for tpath, ttitle in (extra_target_titles or {}).items():
        if tpath not in target_titles and ttitle:
            target_titles[tpath] = ttitle

    for target_path, target_title in sorted(target_titles.items()):
        if target_path == linked.path or not target_title:
            continue
        rel_href = _relative_posix_path(linked.path, target_path)
        already_linked = f"({rel_href})" in body or target_path in linked.links
        if already_linked:
            continue
        for alias in _title_match_aliases(target_title):
            pattern = re.compile(rf"(?<!\[)\b{re.escape(alias)}\b(?!\])", re.IGNORECASE)
            if pattern.search(body):
                body = pattern.sub(lambda m, href=rel_href: f"[{m.group(0)}]({href})", body, count=1)
                norm = resolve_link_path(linked.path, rel_href)
                if norm not in discovered:
                    discovered.append(norm)
                break

    linked.body = body
    linked.links = [
        resolve_link_path(linked.path, lnk) for lnk in extract_relative_links(body)
    ]
    linked.triplets = extract_triplets_from_node(
        linked.path, linked.frontmatter, linked.body, epistemic_status=EpistemicStatus.PROPOSED
    )
    return linked, discovered


def build_ingestion_adk_pipeline(
    gateway: GovernanceGateway,
    *,
    prefer_live: bool | None = None,
    model_name: str | None = None,
) -> tuple[Workflow, dict[str, Any]]:
    """Construct the Artifact 3 Google ADK ``Workflow`` (ParserAgent -> GraphLinkerAgent -> DeltaDispatcherAgent)."""
    runtime_artifacts: dict[str, Any] = {}

    def parse_collateral_tool(tool_context: ToolContext) -> dict[str, Any]:
        """Stage 1 tool: parse raw enterprise collateral into a pure OKF v0.2 PROPOSED draft."""
        req = tool_context.state["ingestion_request"]
        existing = gateway.nodes_by_path.get(req["concept_path"])
        draft, quarantined = sanitize_and_parse_collateral(
            concept_path=req["concept_path"],
            raw_collateral=req["raw_collateral"],
            title=req.get("title"),
            concept_type=req.get("concept_type", "Knowledge Concept"),
            canonical_domain=req.get("canonical_domain", ""),
            author=req.get("author", "Automated Ingestion Pipeline"),
            effective_from=req.get("effective_from") or utc_now_iso(),
            producer_id=req.get("proposed_by"),
            stale_after=req.get("stale_after"),
            tags=req.get("tags"),
            source_url=req.get("source_url"),
            source_title=req.get("source_title"),
            status=req.get("status"),
            superseded_by=req.get("superseded_by"),
            custom_metadata=req.get("custom_metadata"),
            existing_node=existing,
            prefer_live=prefer_live,
        )
        all_quarantined = list(req.get("pre_quarantined", [])) + quarantined
        runtime_artifacts["draft_node"] = draft
        runtime_artifacts["quarantined_injections"] = all_quarantined
        meta = {
            "status": "parsed",
            "concept_path": draft.path,
            "epistemic_status": EpistemicStatus.PROPOSED.value,
            "quarantined_count": len(all_quarantined),
        }
        tool_context.state["parser_stage_meta"] = meta
        return meta

    def link_graph_tool(tool_context: ToolContext) -> dict[str, Any]:
        """Stage 2 tool: insert valid relative Markdown hyperlinks to canonical nodes."""
        req = tool_context.state["ingestion_request"]
        draft: ConceptNode = runtime_artifacts["draft_node"]
        linked, discovered = discover_and_link_concepts(
            draft,
            gateway.nodes_by_path,
            extra_target_titles=req.get("extra_target_titles") or None,
        )
        runtime_artifacts["linked_node"] = linked
        runtime_artifacts["discovered_links"] = discovered
        meta = {
            "status": "linked",
            "concept_path": linked.path,
            "discovered_links": discovered,
        }
        tool_context.state["linker_stage_meta"] = meta
        return meta

    def dispatch_delta_tool(tool_context: ToolContext) -> dict[str, Any]:
        """Stage 3 tool: submit unsigned PROPOSED draft to fail-closed Tier A/B GovernanceGateway."""
        req = tool_context.state["ingestion_request"]
        linked: ConceptNode = runtime_artifacts["linked_node"]
        linked.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
        linked.frontmatter.verified = None

        proposal = ProposalContract(
            proposal_id=req["proposal_id"],
            concept_node=linked,
            proposed_by=req.get("proposed_by") or load_repository_config().producer_id,
            author=req.get("author", "Automated Ingestion Pipeline"),
            rationale=req.get("rationale", "Autonomous ingestion skill proposal"),
            effective_from=req.get("effective_from") or utc_now_iso(),
            moved_paths=req.get("moved_paths", {}),
        )
        outcome = gateway.submit_proposal(proposal)
        runtime_artifacts["governance_outcome"] = outcome
        meta = {
            "proposal_id": outcome.proposal_id,
            "workflow_state": outcome.workflow_state.value,
            "governance_tier": outcome.governance_tier.value,
            "epistemic_status": outcome.epistemic_status.value,
            "auto_approved": outcome.auto_approved,
            "classification": outcome.classification,
            "reasons": outcome.reasons,
            "delta_id": outcome.delta_record.delta_id if outcome.delta_record else None,
        }
        tool_context.state["dispatcher_stage_meta"] = meta
        return meta

    parser_model = resolve_adk_model(
        prefer_live=prefer_live,
        model_name=model_name,
        tool_selector=lambda _req: ("parse_collateral_tool", {}),
    )
    runtime_artifacts["llm_backend"] = describe_adk_model(parser_model)

    parser_agent = LlmAgent(
        name="ParserAgent",
        description="Extracts pure OKF v0.2 concept drafts and quarantines prompt injections.",
        instruction=(
            "Stage 1 of 3: Immediately invoke parse_collateral_tool() to produce an OKF v0.2 "
            "PROPOSED draft with verified=null, then briefly confirm completion."
        ),
        model=parser_model,
        tools=[FunctionTool(parse_collateral_tool)],
    )
    linker_agent = LlmAgent(
        name="GraphLinkerAgent",
        description="Resolves relative Markdown links across existing canonical concepts.",
        instruction=(
            "Stage 2 of 3: Immediately invoke link_graph_tool() to resolve relative links, "
            "then briefly confirm completion."
        ),
        model=resolve_adk_model(
            prefer_live=prefer_live,
            model_name=model_name,
            tool_selector=lambda _req: ("link_graph_tool", {}),
        ),
        tools=[FunctionTool(link_graph_tool)],
    )
    dispatcher_agent = LlmAgent(
        name="DeltaDispatcherAgent",
        description="Dispatches unsigned PROPOSED drafts to the fail-closed Tier A/B GovernanceGateway.",
        instruction=(
            "Stage 3 of 3: Immediately invoke dispatch_delta_tool() to submit the unsigned "
            "proposal to the GovernanceGateway without touching signing keys, then report the outcome."
        ),
        model=resolve_adk_model(
            prefer_live=prefer_live,
            model_name=model_name,
            tool_selector=lambda _req: ("dispatch_delta_tool", {}),
        ),
        tools=[FunctionTool(dispatch_delta_tool)],
    )

    workflow = Workflow(
        name="OkfGovIngestionSkillWorkflow",
        description="Bounded-Autonomy OKF-Gov Alpha Ingestion Skill (Parser -> GraphLinker -> DeltaDispatcher).",
        edges=[
            (START, parser_agent),
            (parser_agent, linker_agent),
            (linker_agent, dispatcher_agent),
        ],
    )
    return workflow, runtime_artifacts


async def run_ingestion_via_adk(
    gateway: GovernanceGateway,
    *,
    concept_path: str,
    raw_collateral: str,
    title: str | None = None,
    concept_type: str = "Knowledge Concept",
    author: str = "Automated Ingestion Pipeline",
    rationale: str = "Autonomous ingestion skill update",
    effective_from: str | None = None,
    proposal_id: str | None = None,
    proposed_by: str | None = None,
    moved_paths: dict[str, str] | None = None,
    extra_target_titles: dict[str, str] | None = None,
    stale_after: str | None = None,
    tags: list[str] | None = None,
    source_url: str | None = None,
    source_title: str | None = None,
    status: str | None = None,
    superseded_by: str | None = None,
    custom_metadata: dict[str, Any] | None = None,
    prefer_live: bool | None = None,
    model_name: str | None = None,
) -> IngestionResult:
    """Execute Artifact 3 Ingestion Skill via Google ADK ``Workflow``."""
    repo_cfg = load_repository_config()
    eff_from = effective_from or utc_now_iso()
    prod_id = proposed_by or repo_cfg.producer_id
    pid = proposal_id or f"prop-{uuid.uuid4().hex[:8]}"
    guard = resolve_prompt_guard(prefer_live=prefer_live)
    pre_quarantined: list[str] = []
    if detect_prompt_injection(rationale) or not guard.screen(rationale, direction="prompt").passed:
        pre_quarantined.append(f"[rationale] {rationale.strip()}")
        rationale = "Sanitized ingestion proposal rationale"

    domain = gateway.manifest.canonical_domain if gateway.manifest else repo_cfg.canonical_domain
    workflow, runtime_artifacts = build_ingestion_adk_pipeline(
        gateway, prefer_live=prefer_live, model_name=model_name
    )
    runner = InMemoryRunner(agent=workflow, app_name="okf_gov_ingestion")
    session = await runner.session_service.create_session(
        app_name="okf_gov_ingestion",
        user_id="ingestion_skill",
        state={
            "ingestion_request": {
                "proposal_id": pid,
                "concept_path": concept_path,
                "raw_collateral": raw_collateral,
                "title": title,
                "concept_type": concept_type,
                "canonical_domain": domain,
                "author": author,
                "proposed_by": prod_id,
                "rationale": rationale,
                "effective_from": eff_from,
                "moved_paths": moved_paths or {},
                "extra_target_titles": extra_target_titles or {},
                "stale_after": stale_after,
                "tags": tags,
                "source_url": source_url,
                "source_title": source_title,
                "status": status,
                "superseded_by": superseded_by,
                "custom_metadata": custom_metadata,
                "pre_quarantined": pre_quarantined,
            }
        },
    )
    spotlighted = spotlight_untrusted_text(f"collateral:{concept_path}", raw_collateral[:400])
    user_msg = types.Content(
        role="user",
        parts=[
            types.Part.from_text(
                text=f"Ingest proposal {pid} for {concept_path}.\n{spotlighted}"
            )
        ],
    )
    events_count = 0
    async for _ in runner.run_async(
        user_id="ingestion_skill",
        session_id=session.id,
        new_message=user_msg,
    ):
        events_count += 1

    # Fail-safe deterministic completion if live LLM skipped a tool call
    if "draft_node" not in runtime_artifacts:
        existing = gateway.nodes_by_path.get(concept_path)
        draft, q = sanitize_and_parse_collateral(
            concept_path=concept_path,
            raw_collateral=raw_collateral,
            title=title,
            concept_type=concept_type,
            canonical_domain=domain,
            author=author,
            effective_from=eff_from,
            producer_id=prod_id,
            stale_after=stale_after,
            tags=tags,
            source_url=source_url,
            source_title=source_title,
            status=status,
            superseded_by=superseded_by,
            custom_metadata=custom_metadata,
            existing_node=existing,
            prefer_live=prefer_live,
        )
        runtime_artifacts["draft_node"] = draft
        runtime_artifacts["quarantined_injections"] = pre_quarantined + q
    if "linked_node" not in runtime_artifacts:
        linked, disc = discover_and_link_concepts(
            runtime_artifacts["draft_node"],
            gateway.nodes_by_path,
            extra_target_titles=extra_target_titles,
        )
        runtime_artifacts["linked_node"] = linked
        runtime_artifacts["discovered_links"] = disc
    if "governance_outcome" not in runtime_artifacts:
        linked_node = runtime_artifacts["linked_node"]
        linked_node.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
        linked_node.frontmatter.verified = None
        outcome = gateway.submit_proposal(
            ProposalContract(
                proposal_id=pid,
                concept_node=linked_node,
                proposed_by=prod_id,
                author=author,
                rationale=rationale,
                effective_from=eff_from,
                moved_paths=moved_paths or {},
            )
        )
        runtime_artifacts["governance_outcome"] = outcome

    return IngestionResult(
        proposal_id=pid,
        concept_path=runtime_artifacts["linked_node"].path,
        draft_node=runtime_artifacts["linked_node"],
        discovered_links=runtime_artifacts.get("discovered_links", []),
        quarantined_injections=runtime_artifacts.get("quarantined_injections", []),
        governance_outcome=runtime_artifacts["governance_outcome"],
        adk_events_count=events_count,
        llm_backend=runtime_artifacts.get("llm_backend", "agents_platform"),
    )


def run_ingestion_pipeline(
    gateway: GovernanceGateway,
    *,
    concept_path: str,
    raw_collateral: str,
    title: str | None = None,
    concept_type: str = "Knowledge Concept",
    author: str = "Automated Ingestion Pipeline",
    rationale: str = "Autonomous ingestion skill update",
    effective_from: str | None = None,
    proposal_id: str | None = None,
    proposed_by: str | None = None,
    moved_paths: dict[str, str] | None = None,
    extra_target_titles: dict[str, str] | None = None,
    stale_after: str | None = None,
    tags: list[str] | None = None,
    source_url: str | None = None,
    source_title: str | None = None,
    status: str | None = None,
    superseded_by: str | None = None,
    custom_metadata: dict[str, Any] | None = None,
    prefer_live: bool | None = None,
    model_name: str | None = None,
) -> IngestionResult:
    """Synchronous convenience wrapper around ``run_ingestion_via_adk``."""
    return asyncio.run(
        run_ingestion_via_adk(
            gateway,
            concept_path=concept_path,
            raw_collateral=raw_collateral,
            title=title,
            concept_type=concept_type,
            author=author,
            rationale=rationale,
            effective_from=effective_from,
            proposal_id=proposal_id,
            proposed_by=proposed_by,
            moved_paths=moved_paths,
            prefer_live=prefer_live,
            model_name=model_name,
        )
    )
