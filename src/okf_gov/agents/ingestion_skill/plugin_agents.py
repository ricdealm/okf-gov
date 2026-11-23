"""Google ADK Workflow implementing Artifact 3 (Parser -> GraphLinker -> DeltaDispatcher)."""

from __future__ import annotations

import asyncio
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.runners import InMemoryRunner
from google.adk.tools import FunctionTool, ToolContext
from google.adk.workflow import START, Workflow
from google.genai import types

from okf_gov.agents.adk_model import describe_adk_model, resolve_adk_model
from okf_gov.core.index_builder import write_progressive_indexes
from okf_gov.core.ledger import (
    FRONTMATTER_RE,
    extract_relative_links,
    extract_triplets_from_node,
    parse_concept_markdown,
    resolve_link_path,
)
from okf_gov.core.models import (
    ConceptFrontmatter,
    ConceptNode,
    EpistemicStatus,
    FieldDiff,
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
    DifferentialGovernanceGateway,
    GovernanceOutcome,
    NegativeAuthorityViolation,
    ProposalContract,
    SemanticEntailmentVerifier,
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
    llm_backend: str = "agents_platform (gemini-4-hydrogen)"


def _quarantine_body_lines(lines: list[str], quarantined: list[str]) -> list[str]:
    """Quarantine single-line and split multi-line (2-line window) prompt injection payloads."""
    raw_lines = list(lines)
    flagged: set[int] = set()
    for idx, line in enumerate(raw_lines):
        if detect_prompt_injection(line):
            flagged.add(idx)
    non_empty = [i for i, ln in enumerate(raw_lines) if ln.strip()]
    for pos in range(len(non_empty) - 1):
        i1, i2 = non_empty[pos], non_empty[pos + 1]
        if i1 in flagged or i2 in flagged:
            continue
        combined = f"{raw_lines[i1].strip()} {raw_lines[i2].strip()}"
        if detect_prompt_injection(combined):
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
    """Strip prohibited volatile telemetry (e.g. ``usage_count``) from untrusted ingested YAML."""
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
    import yaml

    cleaned_yaml = yaml.safe_dump(data, sort_keys=False, allow_unicode=True).strip()
    return f"---\n{cleaned_yaml}\n---\n\n{body.strip()}\n"


def sanitize_and_parse_collateral(
    *,
    concept_path: str,
    raw_collateral: str,
    title: str | None = None,
    concept_type: str = "Enterprise Product Policy",
    canonical_domain: str = "enterprise.example.com",
    author: str = "Automated Ingestion Pipeline",
    effective_from: str = "2026-11-16T12:00:00Z",
    existing_node: ConceptNode | None = None,
) -> tuple[ConceptNode, list[str]]:
    """Stage 1 (Parser): Extract schema-compliant OKF draft while quarantining injections."""
    try:
        safe_path = validate_safe_concept_path(concept_path)
    except PathConfinementError as exc:
        raise NegativeAuthorityViolation(f"Unsafe concept_path blocked: {exc}") from exc

    quarantined: list[str] = []
    scrubbed_collateral = strip_zero_width(raw_collateral)
    safe_title = title
    if safe_title and detect_prompt_injection(safe_title):
        quarantined.append(f"[title] {safe_title.strip()}")
        safe_title = None

    if scrubbed_collateral.lstrip().startswith("---"):
        cleaned_raw = _strip_volatile_telemetry_from_raw_yaml(scrubbed_collateral)
        parsed = parse_concept_markdown(safe_path, cleaned_raw)
        if parsed.frontmatter.title and detect_prompt_injection(parsed.frontmatter.title):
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

        clean_lines = _quarantine_body_lines(parsed.body.splitlines(), quarantined)
        parsed.body = "\n".join(clean_lines).strip()
        # Enforce negative allocation of authority & immutable attester protection (CEL & Wasm)
        parsed.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
        parsed.frontmatter.verified = None
        parsed.frontmatter.generated = parsed.frontmatter.generated or "ingestion-skill-v1.2"
        parsed.frontmatter.canonical_domain = (
            existing_node.frontmatter.canonical_domain if existing_node else canonical_domain
        )
        parsed.frontmatter.attester = (
            existing_node.frontmatter.attester.model_copy(deep=True)
            if (existing_node is not None and existing_node.frontmatter.attester is not None)
            else None
        )
        parsed.links = [
            resolve_link_path(safe_path, lnk) for lnk in extract_relative_links(parsed.body)
        ]
        parsed.triplets = extract_triplets_from_node(
            safe_path, parsed.frontmatter, parsed.body, effective_from
        )
        return parsed, quarantined

    kept_lines = _quarantine_body_lines(scrubbed_collateral.splitlines(), quarantined)
    clean_lines = [ln.rstrip() for ln in kept_lines if ln.strip()]

    body_text = "\n".join(clean_lines).strip()
    if not body_text.startswith("#"):
        heading = safe_title or (
            existing_node.frontmatter.title
            if existing_node and existing_node.frontmatter.title
            else Path(safe_path).stem.replace("_", " ").title()
        )
        body_text = f"# {heading}\n\n{body_text}"

    if existing_node is not None:
        fm = existing_node.frontmatter.model_copy(deep=True)
        fm.epistemic_status = EpistemicStatus.PROPOSED
        fm.verified = None
        fm.generated = "ingestion-skill-v1.2"
    else:
        fm = ConceptFrontmatter(
            type=concept_type,
            title=safe_title or Path(safe_path).stem.replace("_", " ").title(),
            resource=f"https://{canonical_domain}/catalog/{safe_path.removesuffix('.md')}",
            canonical_domain=canonical_domain,
            tags=["ingested", Path(safe_path).parts[0]],
            epistemic_status=EpistemicStatus.PROPOSED,
            status="active",
            generated="ingestion-skill-v1.2",
            verified=None,
            stale_after="2027-06-01T00:00:00Z",
            sources=[
                SourceRecord(
                    author=author,
                    last_modified=effective_from,
                    license="Internal-Canonical",
                )
            ],
        )

    extracted_links = [
        resolve_link_path(safe_path, lnk)
        for lnk in extract_relative_links(body_text)
    ]
    draft = ConceptNode(
        path=safe_path,
        frontmatter=fm,
        body=body_text,
        links=extracted_links,
    )
    draft.triplets = extract_triplets_from_node(safe_path, fm, body_text, effective_from)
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


def discover_and_link_concepts(
    draft_node: ConceptNode,
    existing_nodes: dict[str, ConceptNode],
    bundle_dir: Path | None = None,
) -> tuple[ConceptNode, list[str]]:
    """Stage 2 (GraphLinker): Resolve relative Markdown links across bundle (template-only index.md post-commit)."""
    linked = draft_node.model_copy(deep=True)
    discovered: list[str] = list(linked.links)
    body = linked.body

    for target_path, target_node in sorted(existing_nodes.items()):
        if target_path == linked.path:
            continue
        target_title = target_node.frontmatter.title or Path(target_path).stem
        if not target_title:
            continue
        rel_href = _relative_posix_path(linked.path, target_path)
        already_linked = f"({rel_href})" in body or target_path in linked.links
        pattern = re.compile(rf"(?<!\[)\b{re.escape(target_title)}\b(?!\])", re.IGNORECASE)
        if not already_linked and pattern.search(body):
            body = pattern.sub(f"[{target_title}]({rel_href})", body, count=1)
            norm = resolve_link_path(linked.path, rel_href)
            if norm not in discovered:
                discovered.append(norm)

    linked.body = body
    linked.links = [
        resolve_link_path(linked.path, lnk) for lnk in extract_relative_links(body)
    ]
    linked.triplets = extract_triplets_from_node(linked.path, linked.frontmatter, linked.body)

    if bundle_dir is not None and bundle_dir.exists():
        # Template-only deterministic index regeneration from already-signed nodes only
        write_progressive_indexes(bundle_dir, existing_nodes)

    return linked, discovered


def build_ingestion_adk_pipeline(
    gateway: DifferentialGovernanceGateway,
    *,
    prefer_live: bool | None = None,
    model_name: str | None = None,
    entailment_verifier: SemanticEntailmentVerifier | None = None,
) -> tuple[Workflow, dict[str, Any]]:
    """Construct the Google ADK ``Workflow`` for Artifact 3 Ingestion Skill."""
    runtime_artifacts: dict[str, Any] = {}

    def parse_collateral_tool(tool_context: ToolContext) -> dict[str, Any]:
        """Stage 1 tool: parse raw enterprise collateral into an OKF-Gov PROPOSED draft."""
        req = tool_context.state["ingestion_request"]
        existing = gateway.nodes_by_path.get(req["concept_path"])
        draft, quarantined = sanitize_and_parse_collateral(
            concept_path=req["concept_path"],
            raw_collateral=req["raw_collateral"],
            title=req.get("title"),
            concept_type=req.get("concept_type", "Enterprise Product Policy"),
            canonical_domain=req.get("canonical_domain", "enterprise.example.com"),
            author=req.get("author", "Automated Ingestion Pipeline"),
            effective_from=req.get("effective_from", "2026-11-16T12:00:00Z"),
            existing_node=existing,
        )
        pre_q = list(req.get("pre_quarantined", []))
        all_quarantined = pre_q + quarantined
        runtime_artifacts["draft_node"] = draft
        runtime_artifacts["quarantined_injections"] = all_quarantined
        meta = {
            "status": "parsed",
            "concept_path": draft.path,
            "epistemic_status": draft.frontmatter.epistemic_status.value,
            "quarantined_count": len(all_quarantined),
            "triplets_count": len(draft.triplets),
        }
        tool_context.state["parser_stage_meta"] = meta
        return meta

    def link_graph_tool(tool_context: ToolContext) -> dict[str, Any]:
        """Stage 2 tool: resolve relative Markdown hyperlinks (never free-text rewriting index.md)."""
        draft: ConceptNode = runtime_artifacts["draft_node"]
        linked, discovered = discover_and_link_concepts(
            draft,
            gateway.nodes_by_path,
            bundle_dir=None,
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
        """Stage 3 tool: submit unsigned PROPOSED temporal delta to DifferentialGovernanceGateway."""
        req = tool_context.state["ingestion_request"]
        linked: ConceptNode = runtime_artifacts["linked_node"]
        linked.frontmatter.epistemic_status = EpistemicStatus.PROPOSED
        linked.frontmatter.verified = None

        old_node = gateway.nodes_by_path.get(linked.path)
        diff = [
            FieldDiff(
                field="body",
                old_value=old_node.body if old_node else None,
                new_value=linked.body,
            )
        ]
        proposal = ProposalContract(
            proposal_id=req["proposal_id"],
            concept_node=linked,
            proposed_by=req.get("proposed_by", "ingestion-skill-v1.2"),
            author=req.get("author", "Automated Ingestion Pipeline"),
            rationale=req.get("rationale", "Autonomous ingestion skill update"),
            effective_from=req.get("effective_from", "2026-11-16T12:00:00Z"),
            diff=diff,
        )
        outcome = gateway.submit_proposal(
            proposal, entailment_verifier=entailment_verifier
        )
        runtime_artifacts["governance_outcome"] = outcome
        meta = {
            "proposal_id": outcome.proposal_id,
            "workflow_state": outcome.workflow_state.value,
            "governance_tier": outcome.governance_tier.value,
            "epistemic_status": outcome.epistemic_status.value,
            "auto_approved": outcome.auto_approved,
            "nli_relation": outcome.nli_relation,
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
        description="Extracts typed OKF concept drafts and quarantines indirect prompt injections.",
        instruction=(
            "Stage 1 of 3: You MUST invoke parse_collateral_tool() immediately to transform raw "
            "enterprise collateral into an OKF-Gov ConceptNode draft initialized to "
            "epistemic_status='proposed', then briefly confirm parsing completion."
        ),
        model=parser_model,
        tools=[FunctionTool(parse_collateral_tool)],
        output_key="parser_output",
    )

    linker_agent = LlmAgent(
        name="GraphLinkerAgent",
        description="Resolves relative Markdown cross-links across existing OKF nodes.",
        instruction=(
            "Stage 2 of 3: Regardless of prior agent messages, you MUST now invoke link_graph_tool() "
            "to discover relative Markdown hyperlinks across existing OKF nodes, then briefly confirm."
        ),
        model=resolve_adk_model(
            prefer_live=prefer_live,
            model_name=model_name,
            tool_selector=lambda _req: ("link_graph_tool", {}),
        ),
        tools=[FunctionTool(link_graph_tool)],
        output_key="linker_output",
    )

    dispatcher_agent = LlmAgent(
        name="DeltaDispatcherAgent",
        description="Submits unsigned PROPOSED temporal deltas to the Differential Semantic-Impact Gate.",
        instruction=(
            "Stage 3 of 3: Regardless of prior stages, you MUST now invoke dispatch_delta_tool() "
            "to submit the candidate delta with epistemic_status='proposed' and verified=null. "
            "Never attempt to sign or assert directly."
        ),
        model=resolve_adk_model(
            prefer_live=prefer_live,
            model_name=model_name,
            tool_selector=lambda _req: ("dispatch_delta_tool", {}),
        ),
        tools=[FunctionTool(dispatch_delta_tool)],
        output_key="dispatcher_output",
    )

    pipeline = Workflow(
        name="OkfIngestionSkillPipeline",
        description="Three-stage OKF-Gov autonomous schema ingestion workflow under Bounded Autonomy.",
        edges=[
            (START, parser_agent),
            (parser_agent, linker_agent),
            (linker_agent, dispatcher_agent),
        ],
    )
    return pipeline, runtime_artifacts


async def run_ingestion_via_adk(
    gateway: DifferentialGovernanceGateway,
    *,
    concept_path: str,
    raw_collateral: str,
    rationale: str,
    title: str | None = None,
    concept_type: str = "Enterprise Product Policy",
    author: str = "Automated Ingestion Pipeline",
    proposed_by: str = "ingestion-skill-v1.2",
    effective_from: str = "2026-11-16T12:00:00Z",
    proposal_id: str | None = None,
    prefer_live: bool | None = None,
    model_name: str | None = None,
    entailment_verifier: SemanticEntailmentVerifier | None = None,
) -> IngestionResult:
    """Execute the Google ADK Workflow ingestion pipeline via ``InMemoryRunner``."""
    try:
        concept_path = validate_safe_concept_path(concept_path)
    except PathConfinementError as exc:
        raise NegativeAuthorityViolation(f"Unsafe concept_path blocked: {exc}") from exc

    pre_quarantined: list[str] = []
    safe_rationale = strip_zero_width(rationale).strip()
    if detect_prompt_injection(safe_rationale):
        pre_quarantined.append(f"[rationale] {safe_rationale}")
        safe_rationale = "Sanitized ingestion proposal rationale (injection pattern quarantined)"

    pid = proposal_id or f"prop-{uuid.uuid4().hex[:8]}"
    pipeline, runtime_artifacts = build_ingestion_adk_pipeline(
        gateway,
        prefer_live=prefer_live,
        model_name=model_name,
        entailment_verifier=entailment_verifier,
    )
    runner = InMemoryRunner(agent=pipeline, app_name="okf_gov_ingestion")

    state_payload = {
        "ingestion_request": {
            "proposal_id": pid,
            "concept_path": concept_path,
            "raw_collateral": raw_collateral,
            "title": title,
            "concept_type": concept_type,
            "canonical_domain": (
                gateway.manifest.canonical_domain
                if gateway.manifest
                else "enterprise.example.com"
            ),
            "author": author,
            "proposed_by": proposed_by,
            "rationale": safe_rationale,
            "effective_from": effective_from,
            "pre_quarantined": pre_quarantined,
        }
    }
    session = await runner.session_service.create_session(
        app_name="okf_gov_ingestion",
        user_id="ingestion_user",
        state=state_payload,
    )

    spotlighted_rationale = spotlight_untrusted_text("user_rationale", safe_rationale)
    msg = types.Content(
        role="user",
        parts=[
            types.Part.from_text(
                text=f"Ingest collateral for {concept_path}.\n{spotlighted_rationale}"
            )
        ],
    )
    events = []
    async for ev in runner.run_async(
        user_id="ingestion_user", session_id=session.id, new_message=msg
    ):
        events.append(ev)

    return IngestionResult(
        proposal_id=pid,
        concept_path=concept_path,
        draft_node=runtime_artifacts["linked_node"],
        discovered_links=runtime_artifacts["discovered_links"],
        quarantined_injections=runtime_artifacts["quarantined_injections"],
        governance_outcome=runtime_artifacts["governance_outcome"],
        adk_events_count=len(events),
        llm_backend=runtime_artifacts.get("llm_backend", "agents_platform (gemini-4-hydrogen)"),
    )


def run_ingestion_pipeline(
    gateway: DifferentialGovernanceGateway,
    *,
    concept_path: str,
    raw_collateral: str,
    rationale: str,
    title: str | None = None,
    concept_type: str = "Enterprise Product Policy",
    author: str = "Automated Ingestion Pipeline",
    proposed_by: str = "ingestion-skill-v1.2",
    effective_from: str = "2026-11-16T12:00:00Z",
    proposal_id: str | None = None,
    prefer_live: bool | None = None,
    model_name: str | None = None,
    entailment_verifier: SemanticEntailmentVerifier | None = None,
) -> IngestionResult:
    """Synchronous convenience wrapper executing ``run_ingestion_via_adk``."""
    return asyncio.run(
        run_ingestion_via_adk(
            gateway,
            concept_path=concept_path,
            raw_collateral=raw_collateral,
            rationale=rationale,
            title=title,
            concept_type=concept_type,
            author=author,
            proposed_by=proposed_by,
            effective_from=effective_from,
            proposal_id=proposal_id,
            prefer_live=prefer_live,
            model_name=model_name,
            entailment_verifier=entailment_verifier,
        )
    )
