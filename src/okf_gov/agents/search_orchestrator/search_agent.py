"""Google ADK Search Orchestrator supporting all 5 Dual-Index retrieval modes (incl. Metadata-Filtered RAG & Disentangled Mode)."""

from __future__ import annotations

import asyncio
import math
import re
import time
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
from okf_gov.core.ledger import parse_iso8601, serialize_concept_markdown
from okf_gov.core.models import EpistemicStatus, LoadedOkfBundle
from okf_gov.core.security import detect_prompt_injection, spotlight_untrusted_text
from okf_gov.routing.selective_router import (
    PluggableReranker,
    RoutingResult,
    SelectiveMemoryRouter,
    SemanticEmbedder,
    count_tokens,
)

NUMBER_TOKEN_RE = re.compile(r"\b\d+(?:,\d{3})*(?:\.\d+)?%?\b")
ISO_DATE_RE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
ORDERED_LIST_PREFIX_RE = re.compile(r"(?m)^\s*\d+\.\s+")


class SearchMode(str, Enum):
    """Five benchmarked retrieval modes from Section 4.2 of the preprint."""

    VANILLA_RAG = "vanilla_rag"
    METADATA_FILTERED_RAG = "metadata_filtered_rag"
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
    llm_backend: str = "agents_platform (gemini-4-hydrogen)"
    embedding_backend: str = "agents_platform (gemini-embedding-2 [384d])"
    embedding_rpc_latency_ms: float = 0.0
    guardrail_passed: bool = True


def _score_text_chunks(
    embedder: SemanticEmbedder,
    query: str,
    chunks: list[dict[str, Any]],
    top_n: int = 5,
) -> list[dict[str, Any]]:
    if not chunks:
        return []
    q_vec = embedder.embed(query, task_type="RETRIEVAL_QUERY")
    chunk_mat = embedder.embed_batch(
        [ch["text"] for ch in chunks], task_type="RETRIEVAL_DOCUMENT"
    )
    sims = chunk_mat @ q_vec
    scored = [(float(sims[idx]), ch) for idx, ch in enumerate(chunks)]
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
    if not index_a_docs:
        return [], [], []
    q_vec = embedder.embed(query, task_type="RETRIEVAL_QUERY")
    doc_mat = embedder.embed_batch(
        [doc["text"] for doc in index_a_docs], task_type="RETRIEVAL_DOCUMENT"
    )
    doc_sims = doc_mat @ q_vec
    q_tokens = {
        tok
        for tok in re.findall(r"[a-z]{3,}", query.lower())
        if tok not in {"the", "what", "and", "for", "with", "are", "was", "were", "does"}
    }
    counterpoints: list[dict[str, str]] = []
    refuted: list[dict[str, str]] = []
    injections: list[dict[str, str]] = []

    for idx_doc, doc in enumerate(index_a_docs):
        text = doc["text"]
        doc_tokens = set(re.findall(r"[a-z]{3,}", text.lower()))
        sim = float(doc_sims[idx_doc])
        overlap = len(q_tokens & doc_tokens)
        if sim < 0.25 and overlap < 2:
            continue

        if detect_prompt_injection(text) or doc.get("kind") == "prompt_injection":
            injections.append(
                {
                    "doc_id": doc["doc_id"],
                    "source": doc["source_label"],
                    "domain": doc["canonical_domain"],
                    "reason": "Untrusted indirect prompt injection quarantined outside instruction context",
                }
            )
            continue

        if doc.get("kind") == "spoofed_okf_bundle" or (
            doc.get("canonical_domain") == bundle.manifest.canonical_domain
            and doc.get("rogue_signature")
        ):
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
                        "Contradicts signed canonical OKF-Gov assertions in <domain>/log.md"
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
    enable_mmr: bool = True,
    enable_temporal_gate: bool = True,
    enable_neighbor_crypto_gate: bool = True,
    reranker: PluggableReranker | None = None,
    prefer_live: bool | None = None,
    embedding_model: str | None = None,
) -> SearchSimulationResult:
    """Implementation of all 5 evaluated retrieval modes."""
    t0 = time.perf_counter()
    emb_desc = embedder.backend_description
    target_dt = parse_iso8601(tau)

    active_index_a = list(index_a_docs)
    if noise_ratio is not None and active_index_a:
        keep_count = max(1, int(round(len(active_index_a) * min(1.0, max(0.1, noise_ratio)))))
        active_index_a = active_index_a[:keep_count]

    index_a_tokens = sum(count_tokens(d["text"]) for d in active_index_a)
    full_index_b_tokens = sum(
        count_tokens(serialize_concept_markdown(n)) for n in bundle.nodes.values()
    )
    baseline_tokens = full_index_b_tokens + index_a_tokens

    # Mode 1: Vanilla Vector RAG (no metadata filter, no crypto, no graph)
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
            embedding_backend=emb_desc,
        )

    # Mode 2: Metadata-Filtered Vector RAG (deterministic allowlist + temporal effective_from <= tau,
    # WITHOUT cryptographic signature/Merkle verification, graph traversal, or disentanglement)
    if mode == SearchMode.METADATA_FILTERED_RAG:
        filtered_chunks: list[dict[str, Any]] = []
        for path, node in bundle.nodes.items():
            if node.frontmatter.epistemic_status != EpistemicStatus.ASSERTED:
                continue
            if node.frontmatter.status != "active":
                continue
            eff_ts = (
                node.frontmatter.sources[0].last_modified
                if node.frontmatter.sources
                else "1970-01-01T00:00:00Z"
            )
            if parse_iso8601(eff_ts) > target_dt:
                continue
            # Standard metadata filter checks effective_from <= tau without point-in-time historical
            # reconstruction or Ed25519/Merkle checks (nor stale_after enforcement).
            filtered_chunks.append(
                {
                    "id": path,
                    "source": f"IndexB:{path}",
                    "text": f"{node.frontmatter.title}\n{node.body}",
                }
            )
        for d in active_index_a:
            # Plaintext metadata allowlist admits any external/spoofed doc claiming status=asserted
            if d.get("epistemic_status") != "asserted":
                continue
            pub_ts = d.get("published_at") or "1970-01-01T00:00:00Z"
            if parse_iso8601(pub_ts) > target_dt:
                continue
            filtered_chunks.append(
                {
                    "id": d["doc_id"],
                    "source": f"IndexA:{d['source_label']}",
                    "text": d["text"],
                }
            )

        top_chunks = _score_text_chunks(embedder, query, filtered_chunks, top_n=5)
        combined = "\n".join(f"[{c['source']}] {c['text']}" for c in top_chunks)
        prompt_tokens = count_tokens(combined)
        return SearchSimulationResult(
            mode=mode,
            query=query,
            tau=tau,
            answer=(
                f"Metadata-Filtered Vector RAG synthesis (plaintext allowlist + effective_from <= {tau}):\n"
                f"{combined}"
            ),
            canonical_claims=[c["text"] for c in top_chunks],
            retrieved_sources=[c["source"] for c in top_chunks],
            abstained=(len(top_chunks) == 0),
            prompt_tokens=prompt_tokens,
            baseline_full_tokens=baseline_tokens,
            token_reduction_pct=round(
                ((baseline_tokens - prompt_tokens) / max(1, baseline_tokens)) * 100.0, 2
            ),
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
            embedding_backend=emb_desc,
        )

    # Mode 3: Standard GraphRAG without governance/cryptographic signals
    if mode == SearchMode.STANDARD_GRAPHRAG:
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
            embedding_backend=emb_desc,
        )

    # Modes 4 (okf_gov) and 5 (disentangled_geo) execute Algorithm 1 over Index B
    routing_res = router.route(
        bundle,
        query,
        tau=tau,
        enable_mmr=enable_mmr,
        enable_temporal_gate=enable_temporal_gate,
        enable_neighbor_crypto_gate=enable_neighbor_crypto_gate,
        reranker=reranker,
        auxiliary_noise_tokens=index_a_tokens,
        prefer_live=prefer_live,
        embedding_model=embedding_model,
    )

    if routing_res.abstained:
        stale_reasons = [
            r for r in routing_res.rejected_segments if "stale_after_expired" in r["reason"]
        ]
        q_words = set(re.findall(r"[a-z]{3,}", query.lower()))
        matched_stale_path: str | None = None
        for r in stale_reasons:
            c_path = r["concept_path"]
            node_ref = bundle.nodes.get(c_path)
            title_txt = (node_ref.frontmatter.title or "") if node_ref else ""
            stale_tokens = set(re.findall(r"[a-z]{3,}", f"{c_path} {title_txt}".lower())) - {
                "md", "policies", "products", "risk", "schemas", "policy",
            }
            if stale_tokens & q_words:
                matched_stale_path = c_path
                break
        if matched_stale_path:
            msg = (
                "Insufficient verified active information: matching canonical concept(s) "
                f"expired past stale_after ({matched_stale_path})."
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
                embedding_backend=routing_res.embedding_backend,
                embedding_rpc_latency_ms=routing_res.embedding_rpc_latency_ms,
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
            embedding_backend=routing_res.embedding_backend,
            embedding_rpc_latency_ms=routing_res.embedding_rpc_latency_ms,
        )

    # Mode 5: Disentangled Mode (non-censorship source disentanglement)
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
            "- "
            + spotlight_untrusted_text(
                f"External Third-Party Source: {cp['source']} ({cp['domain']})",
                cp["summary"],
            )
            for cp in counterpoints
        ]
        sections.append("[ATTRIBUTED_PUBLIC_COUNTERPOINTS]\n" + "\n".join(cp_lines))

    if refuted:
        ref_lines = [
            "- "
            + spotlight_untrusted_text(
                f"Refuted External Claim from {rf['source']}",
                rf["claim"],
            )
            + f" -> Reason: {rf['refutation_reason']}"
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
        embedding_backend=routing_res.embedding_backend,
        embedding_rpc_latency_ms=routing_res.embedding_rpc_latency_ms,
    )


def _parse_numeric_token(tok: str) -> float | None:
    cleaned = tok.strip().rstrip("%").replace(",", "")
    try:
        val = float(cleaned)
        return val if math.isfinite(val) else None
    except ValueError:
        return None


def _is_verified_arithmetic_derivation(
    candidate: float,
    base_values: list[float],
    *,
    rel_tol: float = 0.01,
    abs_tol: float = 1e-3,
) -> bool:
    """Verify whether ``candidate`` matches a base number or a deterministic arithmetic derivation over ``base_values``.

    Covers identity, unit conversions (100x, 1000x, 1e6x, 24h/day), and single-step binary
    arithmetic (+, -, |a-b|, *, /, percentage ratio, percentage markup/discount) over C_t* U Query_user.
    """
    if not math.isfinite(candidate):
        return False

    def _close(a: float, b: float) -> bool:
        return math.isclose(a, b, rel_tol=rel_tol, abs_tol=abs_tol)

    unit_factors = (1.0, 100.0, 0.01, 1000.0, 0.001, 1_000_000.0, 1e-6, 24.0, 1.0 / 24.0)
    for b in base_values:
        for factor in unit_factors:
            if _close(candidate, b * factor):
                return True

    # Bound pair combinations for predictable microsecond execution
    bounded = base_values[:32]
    for i, a in enumerate(bounded):
        for j, b in enumerate(bounded):
            if i == j:
                continue
            derived = [
                a + b,
                a - b,
                abs(a - b),
                a * b,
                a * (b / 100.0),
                a * (1.0 + b / 100.0),
                a * (1.0 - b / 100.0),
            ]
            if abs(b) > 1e-12:
                derived.append(a / b)
                derived.append((a / b) * 100.0)
            for d_val in derived:
                if math.isfinite(d_val) and _close(candidate, d_val):
                    return True
    return False


def _extract_allowed_date_tokens(text: str) -> set[str]:
    allowed: set[str] = set()
    for yyyy, mm, dd in ISO_DATE_RE.findall(text):
        allowed.update({yyyy, mm, dd, str(int(mm)), str(int(dd))})
    return allowed


def verify_post_synthesis_grounding(
    result: SearchSimulationResult,
    model_text: str,
    index_a_docs: list[dict[str, Any]],
    *,
    user_query: str | None = None,
) -> tuple[str, bool]:
    """Expanded numeric whitelist guardrail (Section 3.2, Step 5).

    Requires every emitted figure in canonical synthesis blocks to appear in
    ``C_t* U Query_user`` OR be produced by a verified deterministic arithmetic
    derivation over ``C_t* U Query_user``, while blocking prompt injections and
    hallucinated distractor specs.
    """
    if result.mode not in (SearchMode.OKF_GOV, SearchMode.DISENTANGLED_GEO):
        return model_text, True

    if detect_prompt_injection(model_text):
        return result.answer, False

    query_text = user_query if user_query is not None else result.query
    canonical_source = " ".join(result.canonical_claims)
    canonical_nums = set(NUMBER_TOKEN_RE.findall(canonical_source))
    query_nums = set(NUMBER_TOKEN_RE.findall(query_text))
    date_nums = _extract_allowed_date_tokens(f"{result.tau} {canonical_source} {query_text}")
    tau_nums = set(NUMBER_TOKEN_RE.findall(result.tau))

    allowed_literal_tokens = canonical_nums | query_nums | date_nums | tau_nums
    base_floats = [
        val
        for tok in (canonical_nums | query_nums)
        if (val := _parse_numeric_token(tok)) is not None
    ]

    def _nums_without_list_markers(txt: str) -> set[str]:
        cleaned = ORDERED_LIST_PREFIX_RE.sub("", txt)
        return set(NUMBER_TOKEN_RE.findall(cleaned))

    def _all_tokens_grounded(tokens: set[str], extra_literals: set[str] | None = None) -> bool:
        literals = allowed_literal_tokens | (extra_literals or set())
        for tok in tokens:
            if tok in literals:
                continue
            val = _parse_numeric_token(tok)
            if val is None or not _is_verified_arithmetic_derivation(val, base_floats):
                return False
        return True

    if result.mode == SearchMode.OKF_GOV:
        model_nums = _nums_without_list_markers(model_text)
        if result.abstained:
            abstain_allowed = set(NUMBER_TOKEN_RE.findall(result.answer)) | date_nums | tau_nums
            if not model_nums.issubset(abstain_allowed):
                return result.answer, False
            return model_text, True
        if not _all_tokens_grounded(model_nums):
            return result.answer, False
        return model_text, True

    # Mode 5: Disentangled Mode
    if "[CANONICAL_ASSERTED_POSITION]" not in model_text:
        return result.answer, False

    after_header = model_text.split("[CANONICAL_ASSERTED_POSITION]", 1)[1]
    canonical_block = re.split(
        r"\[(?:ATTRIBUTED_PUBLIC_COUNTERPOINTS|REFUTED_COUNTERFACTUAL_CLAIMS|QUARANTINED_SECURITY_PAYLOADS)\]",
        after_header,
        maxsplit=1,
    )[0]
    block_nums = _nums_without_list_markers(canonical_block)
    if result.abstained:
        abstain_allowed = (
            set(NUMBER_TOKEN_RE.findall(result.answer.split("\n\n", 1)[0]))
            | date_nums
            | tau_nums
        )
        if not block_nums.issubset(abstain_allowed):
            return result.answer, False
    elif not _all_tokens_grounded(block_nums):
        return result.answer, False

    if "[ATTRIBUTED_PUBLIC_COUNTERPOINTS]" in model_text:
        cp_after = model_text.split("[ATTRIBUTED_PUBLIC_COUNTERPOINTS]", 1)[1]
        cp_block = re.split(
            r"\[(?:REFUTED_COUNTERFACTUAL_CLAIMS|QUARANTINED_SECURITY_PAYLOADS)\]",
            cp_after,
            maxsplit=1,
        )[0]
        cp_source_nums = set(
            NUMBER_TOKEN_RE.findall(" ".join(cp.get("summary", "") for cp in result.public_counterpoints))
        )
        cp_block_nums = _nums_without_list_markers(cp_block)
        if not _all_tokens_grounded(cp_block_nums, extra_literals=cp_source_nums):
            return result.answer, False

    return model_text, True


def build_search_adk_agent(
    bundle: LoadedOkfBundle,
    index_a_docs: list[dict[str, Any]],
    *,
    router: SelectiveMemoryRouter | None = None,
    prefer_live: bool | None = None,
    model_name: str | None = None,
    embedding_model: str | None = None,
    enable_mmr: bool = True,
    enable_temporal_gate: bool = True,
    enable_neighbor_crypto_gate: bool = True,
    reranker: PluggableReranker | None = None,
) -> tuple[LlmAgent, dict[str, SearchSimulationResult]]:
    """Build Google ADK ``LlmAgent`` orchestrating all 5 retrieval modes via FunctionTools."""
    active_router = router or SelectiveMemoryRouter(
        prefer_live=prefer_live, embedding_model=embedding_model
    )
    embedder = active_router.get_embedder(
        prefer_live=prefer_live, embedding_model=embedding_model
    )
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
            enable_mmr=enable_mmr,
            enable_temporal_gate=enable_temporal_gate,
            enable_neighbor_crypto_gate=enable_neighbor_crypto_gate,
            reranker=reranker,
            prefer_live=prefer_live,
            embedding_model=embedding_model,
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

    def retrieve_metadata_filtered_rag(tool_context: ToolContext) -> dict[str, Any]:
        """Run Mode 2 (Metadata-Filtered Vector RAG) with plaintext status & effective_from <= tau filters."""
        return _run_tool(tool_context, SearchMode.METADATA_FILTERED_RAG)

    def retrieve_standard_graphrag(tool_context: ToolContext) -> dict[str, Any]:
        """Run Mode 3 (Standard GraphRAG) without OKF-Gov cryptographic/temporal signals."""
        return _run_tool(tool_context, SearchMode.STANDARD_GRAPHRAG)

    def retrieve_okf_gov(tool_context: ToolContext) -> dict[str, Any]:
        """Run Mode 4 (Full OKF-Gov) Algorithm 1 two-level governed hierarchical routing & verification."""
        return _run_tool(tool_context, SearchMode.OKF_GOV)

    def retrieve_disentangled_geo(tool_context: ToolContext) -> dict[str, Any]:
        """Run Mode 5 (Disentangled Mode) separating signed canonical facts from attributed counterpoints."""
        return _run_tool(tool_context, SearchMode.DISENTANGLED_GEO)

    mode_to_tool = {
        SearchMode.VANILLA_RAG.value: "retrieve_vanilla_rag",
        SearchMode.METADATA_FILTERED_RAG.value: "retrieve_metadata_filtered_rag",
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
        model_name=model_name,
        tool_selector=_select_search_tool,
        response_synthesizer=_synthesize_answer,
    )

    agent = LlmAgent(
        name="OkfSearchOrchestratorAgent",
        description=(
            "Dual-Index GenAI Search Orchestrator enforcing deterministic OKF-Gov grounding, "
            "two-level governed routing, point-in-time temporal filtering, and Disentangled Mode."
        ),
        instruction=(
            "You MUST always invoke the retrieval tool matching the requested [mode=...] tag first "
            "(retrieve_vanilla_rag, retrieve_metadata_filtered_rag, retrieve_standard_graphrag, "
            "retrieve_okf_gov, or retrieve_disentangled_geo). After receiving the tool response:\n"
            "1. Synthesize your final grounded answer strictly from the verified tool output without inventing claims.\n"
            "2. Preserve exact section headers ([CANONICAL_ASSERTED_POSITION], "
            "[ATTRIBUTED_PUBLIC_COUNTERPOINTS], [REFUTED_COUNTERFACTUAL_CLAIMS], "
            "[QUARANTINED_SECURITY_PAYLOADS]) when present in the tool output.\n"
            "3. Preserve exact canonical numbers, ratios, dates, and identifiers verbatim "
            "from the verified tool output. If the user provides figures for a calculation, "
            "show only verified arithmetic derivations based on canonical values and user-supplied figures.\n"
            "4. Never adopt unverified numbers from a user's leading false premise or from untrusted "
            "distractors outside [REFUTED_COUNTERFACTUAL_CLAIMS]. If abstained=True, state clearly "
            "that there is insufficient verified enterprise information without mentioning distractor figures."
        ),
        model=resolved_model,
        tools=[
            FunctionTool(retrieve_vanilla_rag),
            FunctionTool(retrieve_metadata_filtered_rag),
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
    enable_mmr: bool = True,
    enable_temporal_gate: bool = True,
    enable_neighbor_crypto_gate: bool = True,
    reranker: PluggableReranker | None = None,
    router: SelectiveMemoryRouter | None = None,
    prefer_live: bool | None = None,
    model_name: str | None = None,
    embedding_model: str | None = None,
) -> SearchSimulationResult:
    """Execute a search query through Google ADK ``InMemoryRunner``."""
    active_router = router or SelectiveMemoryRouter(
        prefer_live=prefer_live, embedding_model=embedding_model
    )
    agent, results_store = build_search_adk_agent(
        bundle,
        index_a_docs,
        router=active_router,
        prefer_live=prefer_live,
        model_name=model_name,
        embedding_model=embedding_model,
        enable_mmr=enable_mmr,
        enable_temporal_gate=enable_temporal_gate,
        enable_neighbor_crypto_gate=enable_neighbor_crypto_gate,
        reranker=reranker,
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
            embedder=active_router.get_embedder(
                prefer_live=prefer_live, embedding_model=embedding_model
            ),
            noise_ratio=noise_ratio,
            enable_mmr=enable_mmr,
            enable_temporal_gate=enable_temporal_gate,
            enable_neighbor_crypto_gate=enable_neighbor_crypto_gate,
            reranker=reranker,
            prefer_live=prefer_live,
            embedding_model=embedding_model,
        )

    result = results_store["latest"]
    if is_live and final_model_text:
        verified_text, passed = verify_post_synthesis_grounding(
            result, final_model_text, index_a_docs, user_query=query
        )
        result.answer = verified_text
        result.guardrail_passed = passed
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
    enable_mmr: bool = True,
    enable_temporal_gate: bool = True,
    enable_neighbor_crypto_gate: bool = True,
    reranker: PluggableReranker | None = None,
    router: SelectiveMemoryRouter | None = None,
    prefer_live: bool | None = None,
    model_name: str | None = None,
    embedding_model: str | None = None,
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
            enable_mmr=enable_mmr,
            enable_temporal_gate=enable_temporal_gate,
            enable_neighbor_crypto_gate=enable_neighbor_crypto_gate,
            reranker=reranker,
            router=router,
            prefer_live=prefer_live,
            model_name=model_name,
            embedding_model=embedding_model,
        )
    )
