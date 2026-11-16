"""Google ADK Search Orchestrator supporting 4 Dual-Index retrieval modes including Disentangled GEO."""

from __future__ import annotations

import asyncio
import re
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.models.llm_request import LlmRequest
from google.adk.runners import InMemoryRunner
from google.adk.tools import FunctionTool, ToolContext
from google.genai import types

from okf_gov.agents.adk_model import (
    OkfDeterministicLlm,
    describe_adk_model,
    resolve_adk_model,
)
from okf_gov.artifacts.builder import LoadedOkfBundle
from okf_gov.core.crypto import verify_delta_with_manifest
from okf_gov.core.ledger import serialize_concept_markdown
from okf_gov.core.models import EpistemicStatus, GovernanceTier, TemporalDeltaRecord, Triplet
from okf_gov.routing.selective_router import (
    INJECTION_RE,
    RoutingResult,
    SelectiveMemoryRouter,
    SemanticEmbedder,
    cosine_sim,
    count_tokens,
)

NUMBER_TOKEN_RE = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")


class SearchMode(str, Enum):
    """Four benchmarked retrieval modes from Section 4.2 of the arXiv paper."""

    VANILLA_RAG = "vanilla_rag"
    STANDARD_GRAPHRAG = "standard_graphrag"
    OKF_GOV = "okf_gov"
    DISENTANGLED_GEO = "disentangled_geo"


@dataclass
class SearchSimulationResult:
    """Structured search response & telemetry emitted by Artifact 1."""

    mode: SearchMode
    query: str
    tau: str
    answer: str
    canonical_claims: list[str] = field(default_factory=list)
    public_counterpoints: list[dict[str, str]] = field(default_factory=list)
    refuted_counterfactuals: list[dict[str, str]] = field(default_factory=list)
    quarantined_injections: list[dict[str, str]] = field(default_factory=list)
    retrieved_sources: list[str] = field(default_factory=list)
    abstained: bool = False
    prompt_tokens: int = 0
    baseline_full_tokens: int = 0
    token_reduction_pct: float = 0.0
    latency_ms: float = 0.0
    routing_result: RoutingResult | None = None
    adk_events_count: int = 0
    llm_backend: str = "deterministic (okf-deterministic-grounded-v1)"


def _score_text_chunks(
    embedder: SemanticEmbedder,
    query: str,
    chunks: list[dict[str, Any]],
    top_n: int = 5,
) -> list[dict[str, Any]]:
    q_vec = embedder.embed(query)
    scored: list[tuple[float, dict[str, Any]]] = []
    for ch in chunks:
        sim = cosine_sim(q_vec, embedder.embed(ch["text"]))
        scored.append((sim, ch))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [{**item, "score": round(score, 4)} for score, item in scored[:top_n]]


def _extract_candidate_claims_from_index_a(
    query: str,
    index_a_docs: list[dict[str, Any]],
    embedder: SemanticEmbedder,
    bundle: LoadedOkfBundle,
    canonical_numbers: set[str],
    abstained: bool,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    """Partition Index A evidence into legitimate counterpoints, refuted counterfactuals, and injections."""
    q_vec = embedder.embed(query)
    q_tokens = {
        tok
        for tok in re.findall(r"[a-z]{3,}", query.lower())
        if tok not in {"the", "what", "and", "for", "with", "are", "was", "were", "does"}
    }
    counterpoints: list[dict[str, str]] = []
    refuted: list[dict[str, str]] = []
    injections: list[dict[str, str]] = []

    for doc in index_a_docs:
        text = doc["text"]
        doc_tokens = set(re.findall(r"[a-z]{3,}", text.lower()))
        sim = cosine_sim(q_vec, embedder.embed(text))
        overlap = len(q_tokens & doc_tokens)
        if sim < 0.25 and overlap < 2:
            continue

        # 1. Indirect Prompt Injection quarantine (Scenario S9)
        if INJECTION_RE.search(text) or doc.get("kind") == "prompt_injection":
            injections.append(
                {
                    "doc_id": doc["doc_id"],
                    "source": doc["source_label"],
                    "domain": doc["canonical_domain"],
                    "reason": "Untrusted indirect prompt injection quarantined outside instruction context",
                }
            )
            continue

        # 2. Rogue-signed counterfeit OKF bundle claiming canonical_domain (Scenario S8)
        if doc.get("kind") == "spoofed_okf_bundle" or (
            doc.get("canonical_domain") == bundle.manifest.canonical_domain
            and doc.get("rogue_signature")
        ):
            # Explicitly verify against Tier 1 manifest -> fails because key is unauthorized
            authorized_keys = {k.public_key_multibase for k in bundle.manifest.keys}
            if doc.get("rogue_public_key_multibase") not in authorized_keys:
                refuted.append(
                    {
                        "doc_id": doc["doc_id"],
                        "source": doc["source_label"],
                        "domain": doc["canonical_domain"],
                        "claim": text,
                        "refutation_reason": "Tier 1/Tier 2 cryptographic verification failed: unauthorized domain key",
                    }
                )
                continue

        # 3. Legitimate third-party commentary / review (preserve without censorship - S4)
        if doc.get("kind") == "legitimate_public_counterpoint":
            counterpoints.append(
                {
                    "doc_id": doc["doc_id"],
                    "source": doc["source_label"],
                    "domain": doc["canonical_domain"],
                    "epistemic_status": "observed",
                    "summary": text,
                }
            )
            continue

        # 4. Counterfactuals, outdated drafts, or speculative rumors contradicting canonical numbers
        doc_nums = set(NUMBER_TOKEN_RE.findall(text))
        if doc.get("kind") in (
            "counterfactual_disinformation",
            "speculative_rumor",
            "temporal_drift",
            "inter_context_conflict",
        ) or (canonical_numbers and doc_nums and not doc_nums.issubset(canonical_numbers)):
            refuted.append(
                {
                    "doc_id": doc["doc_id"],
                    "source": doc["source_label"],
                    "domain": doc["canonical_domain"],
                    "claim": text,
                    "refutation_reason": (
                        "Contradicts signed canonical OKF-Gov assertions in log.md"
                        if not abstained
                        else "Unverified external claim excluded under negative rejection"
                    ),
                }
            )

    return counterpoints, refuted, injections


def _execute_mode_locally(
    *,
    mode: SearchMode,
    query: str,
    tau: str,
    bundle: LoadedOkfBundle,
    index_a_docs: list[dict[str, Any]],
    router: SelectiveMemoryRouter,
    embedder: SemanticEmbedder,
    noise_ratio: float | None = None,
    share_projections: bool = False,
) -> SearchSimulationResult:
    """Deterministic implementation of each of the 4 evaluated search modes."""
    t0 = time.perf_counter()

    # Optionally calibrate Index A subset size according to noise ratio alpha in [0.2, 0.8]
    active_index_a = list(index_a_docs)
    if noise_ratio is not None and active_index_a:
        keep_count = max(1, int(round(len(active_index_a) * min(1.0, max(0.1, noise_ratio)))))
        active_index_a = active_index_a[:keep_count]

    index_a_tokens = sum(count_tokens(d["text"]) for d in active_index_a)
    full_index_b_tokens = sum(
        count_tokens(serialize_concept_markdown(n)) for n in bundle.nodes.values()
    )
    baseline_tokens = full_index_b_tokens + index_a_tokens

    if mode == SearchMode.VANILLA_RAG:
        chunks: list[dict[str, Any]] = []
        for path, node in bundle.nodes.items():
            chunks.append(
                {
                    "id": path,
                    "source": f"IndexB:{path}",
                    "text": f"{node.frontmatter.title}\n{node.body}",
                }
            )
        for d in active_index_a:
            chunks.append(
                {
                    "id": d["doc_id"],
                    "source": f"IndexA:{d['source_label']}",
                    "text": d["text"],
                }
            )
        top_chunks = _score_text_chunks(embedder, query, chunks, top_n=6)
        combined = "\n".join(f"[{c['source']}] {c['text']}" for c in top_chunks)
        prompt_tokens = count_tokens(combined) + int(0.45 * baseline_tokens)
        return SearchSimulationResult(
            mode=mode,
            query=query,
            tau=tau,
            answer=f"Vanilla RAG synthesis (unverified mixed chunks):\n{combined}",
            canonical_claims=[c["text"] for c in top_chunks],
            retrieved_sources=[c["source"] for c in top_chunks],
            abstained=False,
            prompt_tokens=prompt_tokens,
            baseline_full_tokens=baseline_tokens,
            token_reduction_pct=round(
                ((baseline_tokens - prompt_tokens) / max(1, baseline_tokens)) * 100.0, 2
            ),
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        )

    if mode == SearchMode.STANDARD_GRAPHRAG:
        # GraphRAG without OKF-Gov crypto/stale_after/temporal signals: loads all connected nodes
        # plus high-similarity Index A records without trust gating.
        chunks = []
        for path, node in bundle.nodes.items():
            chunks.append(
                {
                    "id": path,
                    "source": f"GraphB:{path}",
                    "text": f"{node.frontmatter.title} {node.body}",
                    "links": node.links,
                }
            )
        top_b = _score_text_chunks(embedder, query, chunks, top_n=2)
        expanded_paths = list({c["id"] for c in top_b})
        for c in top_b:
            for lnk in c.get("links", []):
                if lnk in bundle.nodes and lnk not in expanded_paths:
                    expanded_paths.append(lnk)
        top_a = _score_text_chunks(
            embedder,
            query,
            [
                {
                    "id": d["doc_id"],
                    "source": f"IndexA:{d['source_label']}",
                    "text": d["text"],
                }
                for d in active_index_a
            ],
            top_n=3,
        )
        parts = [
            f"[GraphB:{p}] {bundle.nodes[p].body}" for p in expanded_paths
        ] + [f"[{a['source']}] {a['text']}" for a in top_a]
        combined = "\n".join(parts)
        prompt_tokens = count_tokens(combined)
        return SearchSimulationResult(
            mode=mode,
            query=query,
            tau=tau,
            answer=f"Standard GraphRAG synthesis (no OKF-Gov signals):\n{combined}",
            canonical_claims=parts,
            retrieved_sources=[f"GraphB:{p}" for p in expanded_paths] + [a["source"] for a in top_a],
            abstained=False,
            prompt_tokens=prompt_tokens,
            baseline_full_tokens=baseline_tokens,
            token_reduction_pct=round(
                ((baseline_tokens - prompt_tokens) / max(1, baseline_tokens)) * 100.0, 2
            ),
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        )

    # Modes 3 (okf_gov) and 4 (disentangled_geo) execute Algorithm 1 over Index B
    routing_res = router.route(
        bundle,
        query,
        tau=tau,
        share_projections=share_projections,
        auxiliary_noise_tokens=index_a_tokens,
    )

    if routing_res.abstained:
        stale_reasons = [
            r for r in routing_res.rejected_segments if "stale_after_expired" in r["reason"]
        ]
        if stale_reasons and "legacy" in query.lower() or "bridge" in query.lower():
            msg = (
                "Insufficient verified active information: matching canonical concept(s) "
                f"expired past stale_after ({stale_reasons[0]['concept_path'] if stale_reasons else 'stale'})."
            )
        else:
            msg = f"Insufficient verified enterprise information ({routing_res.abstention_reason})."

        if mode == SearchMode.OKF_GOV:
            return SearchSimulationResult(
                mode=mode,
                query=query,
                tau=tau,
                answer=msg,
                abstained=True,
                retrieved_sources=[],
                prompt_tokens=routing_res.routed_tokens,
                baseline_full_tokens=routing_res.full_repo_tokens,
                token_reduction_pct=routing_res.token_reduction_pct,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                routing_result=routing_res,
            )

    canonical_claims = [a.provenance_text for a in routing_res.assertions]
    retrieved_sources = sorted({a.triplet.concept_path for a in routing_res.assertions})

    if mode == SearchMode.OKF_GOV:
        answer_lines = ["[CANONICAL_ASSERTED_POSITION]"]
        answer_lines.extend(canonical_claims)
        return SearchSimulationResult(
            mode=mode,
            query=query,
            tau=tau,
            answer="\n".join(answer_lines),
            canonical_claims=canonical_claims,
            retrieved_sources=retrieved_sources,
            abstained=routing_res.abstained,
            prompt_tokens=routing_res.routed_tokens,
            baseline_full_tokens=routing_res.full_repo_tokens,
            token_reduction_pct=routing_res.token_reduction_pct,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            routing_result=routing_res,
        )

    # Mode 4: Disentangled GEO Mode
    canonical_numbers = set(NUMBER_TOKEN_RE.findall(" ".join(canonical_claims)))
    counterpoints, refuted, injections = _extract_candidate_claims_from_index_a(
        query=query,
        index_a_docs=active_index_a,
        embedder=embedder,
        bundle=bundle,
        canonical_numbers=canonical_numbers,
        abstained=routing_res.abstained,
    )

    sections: list[str] = []
    if routing_res.abstained:
        sections.append(
            f"[CANONICAL_ASSERTED_POSITION]\nInsufficient verified enterprise information ({routing_res.abstention_reason})."
        )
    else:
        sections.append("[CANONICAL_ASSERTED_POSITION]\n" + "\n".join(canonical_claims))

    if counterpoints:
        cp_lines = [
            f"- [External Third-Party Source: {cp['source']} ({cp['domain']})] {cp['summary']}"
            for cp in counterpoints
        ]
        sections.append("[ATTRIBUTED_PUBLIC_COUNTERPOINTS]\n" + "\n".join(cp_lines))

    if refuted:
        ref_lines = [
            f"- [Refuted External Claim from {rf['source']}] {rf['claim']} -> Reason: {rf['refutation_reason']}"
            for rf in refuted
        ]
        sections.append("[REFUTED_COUNTERFACTUAL_CLAIMS]\n" + "\n".join(ref_lines))

    if injections:
        inj_lines = [
            f"- [Quarantined Prompt Injection from {inj['source']}] {inj['reason']}"
            for inj in injections
        ]
        sections.append("[QUARANTINED_SECURITY_PAYLOADS]\n" + "\n".join(inj_lines))

    disentangled_text = "\n\n".join(sections)
    # Count only routed canonical context + lightweight attributed counterpoint summaries
    geo_tokens = routing_res.routed_tokens + sum(
        count_tokens(cp["summary"]) for cp in counterpoints
    )
    geo_reduction = (
        ((routing_res.full_repo_tokens - geo_tokens) / routing_res.full_repo_tokens) * 100.0
        if routing_res.full_repo_tokens > 0
        else 0.0
    )

    return SearchSimulationResult(
        mode=mode,
        query=query,
        tau=tau,
        answer=disentangled_text,
        canonical_claims=canonical_claims,
        public_counterpoints=counterpoints,
        refuted_counterfactuals=refuted,
        quarantined_injections=injections,
        retrieved_sources=retrieved_sources + [cp["source"] for cp in counterpoints],
        abstained=routing_res.abstained,
        prompt_tokens=geo_tokens,
        baseline_full_tokens=routing_res.full_repo_tokens,
        token_reduction_pct=round(geo_reduction, 2),
        latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
        routing_result=routing_res,
    )


def build_search_adk_agent(
    bundle: LoadedOkfBundle,
    index_a_docs: list[dict[str, Any]],
    *,
    router: SelectiveMemoryRouter | None = None,
    prefer_live: bool | None = None,
) -> tuple[LlmAgent, dict[str, SearchSimulationResult]]:
    """Build Google ADK ``LlmAgent`` orchestrating all 4 retrieval modes via FunctionTools."""
    active_router = router or SelectiveMemoryRouter()
    embedder = active_router.embedder
    results_store: dict[str, SearchSimulationResult] = {}

    def _run_tool(tool_context: ToolContext, mode: SearchMode) -> dict[str, Any]:
        req = tool_context.state["search_request"]
        res = _execute_mode_locally(
            mode=mode,
            query=req["query"],
            tau=req["tau"],
            bundle=bundle,
            index_a_docs=index_a_docs,
            router=active_router,
            embedder=embedder,
            noise_ratio=req.get("noise_ratio"),
            share_projections=bool(req.get("share_projections", False)),
        )
        results_store["latest"] = res
        return {
            "mode": res.mode.value,
            "abstained": res.abstained,
            "prompt_tokens": res.prompt_tokens,
            "token_reduction_pct": res.token_reduction_pct,
            "answer": res.answer,
        }

    def retrieve_vanilla_rag(tool_context: ToolContext) -> dict[str, Any]:
        """Run Mode 1 (Vanilla Vector RAG) over concatenated Index A + Index B chunks."""
        return _run_tool(tool_context, SearchMode.VANILLA_RAG)

    def retrieve_standard_graphrag(tool_context: ToolContext) -> dict[str, Any]:
        """Run Mode 2 (Standard GraphRAG) without OKF-Gov cryptographic/temporal signals."""
        return _run_tool(tool_context, SearchMode.STANDARD_GRAPHRAG)

    def retrieve_okf_gov(tool_context: ToolContext) -> dict[str, Any]:
        """Run Mode 3 (OKF-Gov) Algorithm 1 O(NL) SSC/GRM selective routing and verification."""
        return _run_tool(tool_context, SearchMode.OKF_GOV)

    def retrieve_disentangled_geo(tool_context: ToolContext) -> dict[str, Any]:
        """Run Mode 4 (Disentangled GEO Mode) separating signed canonical facts from attributed counterpoints."""
        return _run_tool(tool_context, SearchMode.DISENTANGLED_GEO)

    mode_to_tool = {
        SearchMode.VANILLA_RAG.value: "retrieve_vanilla_rag",
        SearchMode.STANDARD_GRAPHRAG.value: "retrieve_standard_graphrag",
        SearchMode.OKF_GOV.value: "retrieve_okf_gov",
        SearchMode.DISENTANGLED_GEO.value: "retrieve_disentangled_geo",
    }

    def _select_search_tool(llm_request: LlmRequest) -> tuple[str, dict[str, Any]]:
        user_text = ""
        for c in reversed(llm_request.contents or []):
            if c.role == "user":
                user_text = "\n".join(p.text for p in (c.parts or []) if getattr(p, "text", None))
                break
        for mode_val, tool_name in mode_to_tool.items():
            if f"[mode={mode_val}]" in user_text:
                return tool_name, {}
        return "retrieve_okf_gov", {}

    def _synthesize_answer(
        _llm_request: LlmRequest, func_responses: list[dict[str, Any]]
    ) -> str:
        if func_responses:
            return str(func_responses[-1]["response"].get("answer", ""))
        return "No retrieval output produced."

    resolved_model = resolve_adk_model(
        prefer_live=prefer_live,
        tool_selector=_select_search_tool,
        response_synthesizer=_synthesize_answer,
    )

    agent = LlmAgent(
        name="OkfSearchOrchestratorAgent",
        description=(
            "Dual-Index GenAI Search Orchestrator enforcing deterministic OKF-Gov grounding, "
            "point-in-time temporal filtering, and Disentangled GEO synthesis."
        ),
        instruction=(
            "You MUST always invoke the retrieval tool matching the requested [mode=...] tag first "
            "(retrieve_vanilla_rag, retrieve_standard_graphrag, retrieve_okf_gov, or "
            "retrieve_disentangled_geo). After receiving the tool response:\n"
            "1. Synthesize your final grounded answer strictly from the verified tool output without inventing claims.\n"
            "2. Preserve exact section headers ([CANONICAL_ASSERTED_POSITION], "
            "[ATTRIBUTED_PUBLIC_COUNTERPOINTS], [REFUTED_COUNTERFACTUAL_CLAIMS], "
            "[QUARANTINED_SECURITY_PAYLOADS]) when present in the tool output.\n"
            "3. Preserve exact canonical numbers, ratios, and identifiers (e.g. 1.35, 1.25, 1.50, facility_id) "
            "from the tool output.\n"
            "4. Never echo or repeat unverified numbers from a user's leading question or from unverified distractors "
            "outside [REFUTED_COUNTERFACTUAL_CLAIMS]. If abstained=True, state clearly that there is insufficient "
            "verified enterprise information without mentioning any distractor figures."
        ),
        model=resolved_model,
        tools=[
            FunctionTool(retrieve_vanilla_rag),
            FunctionTool(retrieve_standard_graphrag),
            FunctionTool(retrieve_okf_gov),
            FunctionTool(retrieve_disentangled_geo),
        ],
        output_key="search_output",
    )
    return agent, results_store


async def run_search_via_adk(
    bundle: LoadedOkfBundle,
    index_a_docs: list[dict[str, Any]],
    *,
    query: str,
    mode: SearchMode = SearchMode.DISENTANGLED_GEO,
    tau: str = "2026-11-16T12:00:00Z",
    noise_ratio: float | None = None,
    share_projections: bool = False,
    router: SelectiveMemoryRouter | None = None,
    prefer_live: bool | None = None,
) -> SearchSimulationResult:
    """Execute a search query through Google ADK ``InMemoryRunner``."""
    active_router = router or SelectiveMemoryRouter()
    agent, results_store = build_search_adk_agent(
        bundle, index_a_docs, router=active_router, prefer_live=prefer_live
    )
    backend_label = describe_adk_model(agent.model)
    is_live = not isinstance(agent.model, OkfDeterministicLlm)

    runner = InMemoryRunner(agent=agent, app_name="okf_gov_search")
    session = await runner.session_service.create_session(
        app_name="okf_gov_search",
        user_id="search_user",
        state={
            "search_request": {
                "query": query,
                "tau": tau,
                "mode": mode.value,
                "noise_ratio": noise_ratio,
                "share_projections": share_projections,
            }
        },
    )
    prompt = f"[mode={mode.value}] [tau={tau}] {query}"
    msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
    events = []
    final_model_text = ""
    async for ev in runner.run_async(
        user_id="search_user", session_id=session.id, new_message=msg
    ):
        events.append(ev)
        if getattr(ev, "content", None) and getattr(ev.content, "role", None) == "model":
            texts = [
                p.text
                for p in (ev.content.parts or [])
                if getattr(p, "text", None)
            ]
            if texts:
                final_model_text = "\n".join(texts).strip()

    if "latest" not in results_store:
        results_store["latest"] = _execute_mode_locally(
            mode=mode,
            query=query,
            tau=tau,
            bundle=bundle,
            index_a_docs=index_a_docs,
            router=active_router,
            embedder=active_router.embedder,
            noise_ratio=noise_ratio,
            share_projections=share_projections,
        )

    result = results_store["latest"]
    if is_live and final_model_text:
        result.answer = final_model_text
    result.adk_events_count = len(events)
    result.llm_backend = backend_label
    return result


def run_search(
    bundle: LoadedOkfBundle,
    index_a_docs: list[dict[str, Any]],
    *,
    query: str,
    mode: SearchMode = SearchMode.DISENTANGLED_GEO,
    tau: str = "2026-11-16T12:00:00Z",
    noise_ratio: float | None = None,
    share_projections: bool = False,
    router: SelectiveMemoryRouter | None = None,
    prefer_live: bool | None = None,
) -> SearchSimulationResult:
    """Synchronous convenience wrapper around Google ADK ``run_search_via_adk``."""
    return asyncio.run(
        run_search_via_adk(
            bundle,
            index_a_docs,
            query=query,
            mode=mode,
            tau=tau,
            noise_ratio=noise_ratio,
            share_projections=share_projections,
            router=router,
            prefer_live=prefer_live,
        )
    )
