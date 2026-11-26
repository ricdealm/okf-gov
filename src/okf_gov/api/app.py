"""FastAPI application for the OKF-Gov Alpha Simulation & Governance Console."""

from __future__ import annotations

import asyncio
import copy
import hmac
import json
import os
import threading
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from okf_gov.agents.ingestion_skill import run_ingestion_via_adk
from okf_gov.agents.search_orchestrator import SearchMode, run_search_via_adk
from okf_gov.artifacts.builder import (
    DEFAULT_ALPHA_CONCEPTS,
    DEFAULT_ALPHA_QUERIES,
    build_all_artifacts,
    load_noisy_corpus,
    load_okf_bundle,
)
from okf_gov.core.config import load_llm_config
from okf_gov.core.ledger import ConceptIntegrityError, ConcurrencyConflictError
from okf_gov.core.security import is_production_security_profile
from okf_gov.evaluation.benchmark import run_alpha_evaluation
from okf_gov.evaluation.html_report import write_evaluation_html_report
from okf_gov.governance.gateway import (
    GovernanceGateway,
    NegativeAuthorityViolation,
)
from okf_gov.routing.selective_router import ThreeStageDeterministicRetriever

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
DEFAULT_UI_DIR = PROJECT_ROOT / "ui"


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4_000)
    mode: SearchMode = SearchMode.OKF_GOV
    tau: str = Field(default="2026-11-16T12:00:00Z", max_length=64)
    prefer_live: bool | None = None
    model_name: str | None = Field(default=None, max_length=160)
    embedding_model: str | None = Field(default=None, max_length=160)


class IngestRequest(BaseModel):
    concept_path: str = Field(
        default="policies/credit_tier_platinum.md", min_length=3, max_length=256
    )
    raw_collateral: str = Field(..., min_length=1, max_length=65_536)
    rationale: str = Field(default="Automated skill ingestion proposal", max_length=1_000)
    effective_from: str = Field(default="2026-11-16T14:00:00Z", max_length=64)
    author: str = Field(default="Automated Ingestion Pipeline", max_length=256)
    prefer_live: bool | None = None
    model_name: str | None = Field(default=None, max_length=160)


class StewardApprovalRequest(BaseModel):
    proposal_id: str = Field(..., min_length=1, max_length=128)
    steward_id: str = Field(
        default="risk-governance-committee@enterprise.example.com",
        min_length=1,
        max_length=256,
    )
    signing_key_id: str = Field(default="k2026-risk-board", min_length=1, max_length=128)
    ed25519_signature: str | None = Field(default=None, max_length=256)
    expected_prev_hash: str | None = Field(default=None, max_length=128)


class BenchmarkRunRequest(BaseModel):
    prefer_live: bool = True
    model_name: str | None = Field(default=None, max_length=160)
    embedding_model: str | None = Field(default=None, max_length=160)
    concepts: int = Field(default=DEFAULT_ALPHA_CONCEPTS, ge=50, le=100)
    queries: int = Field(default=DEFAULT_ALPHA_QUERIES, ge=50, le=100)


def _require_api_token(request: Request) -> None:
    expected = os.getenv("OKF_GOV_API_TOKEN", "").strip()
    if not expected:
        return
    auth_header = request.headers.get("Authorization", "")
    prefix = "Bearer "
    if not auth_header.startswith(prefix):
        raise HTTPException(status_code=401, detail="Missing Bearer API token.")
    supplied = auth_header[len(prefix) :].strip()
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=403, detail="Invalid API token.")


def create_app(
    artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR,
    ui_dir: Path = DEFAULT_UI_DIR,
    *,
    strict_zero_trust_steward: bool | None = None,
) -> FastAPI:
    """Create and configure the OKF-Gov Alpha FastAPI application."""
    application = FastAPI(
        title="OKF-Gov Alpha Simulation & Governance Console",
        version="0.4.0",
        description="Pure OKF v0.2 Profile + Append-Only .okf/ledger.jsonl Sidecar + Three-Stage Deterministic Retrieval (3 Baselines) + Fail-Closed Tier A/B Gate + 4-Suite Evaluation.",
    )

    @application.middleware("http")
    async def disable_ui_cache(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/ui/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response

    state: dict[str, Any] = {}
    mutation_lock = asyncio.Lock()
    eval_lock = threading.Lock()
    effective_strict_zt = (
        strict_zero_trust_steward
        if strict_zero_trust_steward is not None
        else is_production_security_profile()
    )

    def _reset_state() -> None:
        wiki_dir = artifacts_dir / "okf_wiki_repo"
        corpus_dir = artifacts_dir / "noisy_web_corpus"
        if not (wiki_dir / ".okf" / "ledger.jsonl").exists() or not (corpus_dir / "corpus.json").exists():
            base_bundle, index_a = build_all_artifacts(artifacts_dir)
        else:
            base_bundle = load_okf_bundle(wiki_dir)
            index_a = load_noisy_corpus(corpus_dir)

        working_bundle = copy.deepcopy(base_bundle)
        # Preload immutable snapshots from disk into memory so sandbox mutations remain isolated from disk
        if base_bundle.bundle_dir is not None:
            hist_dir = base_bundle.bundle_dir / ".okf" / "history"
            if hist_dir.exists():
                for snap in hist_dir.glob("*.md"):
                    working_bundle.ledger._memory_snapshots[snap.stem] = snap.read_text(encoding="utf-8")
        working_bundle.bundle_dir = None
        working_bundle.ledger.bundle_dir = None
        gateway = GovernanceGateway(
            bundle_dir=None,
            manifest=working_bundle.manifest,
            ledger=working_bundle.ledger,
            nodes_by_path=working_bundle.nodes,
            index_summaries=working_bundle.index_summaries,
            template_spec=working_bundle.template_spec,
            strict_zero_trust_steward=effective_strict_zt,
        )
        state["bundle"] = working_bundle
        state["index_a"] = index_a
        state["gateway"] = gateway
        state["retriever"] = ThreeStageDeterministicRetriever()
        state["verify_cache"] = None

    def _verify_bundle_cached() -> tuple[bool, list[str]]:
        bundle = state["bundle"]
        cache_key = (bundle.ledger.head_hash, len(bundle.nodes))
        cached = state.get("verify_cache")
        if cached is not None and cached[0] == cache_key:
            return cached[1], cached[2]
        ok, errs = bundle.ledger.verify_bundle(
            bundle.manifest,
            bundle_dir=bundle.bundle_dir,
            nodes_on_disk=bundle.nodes,
        )
        state["verify_cache"] = (cache_key, ok, errs)
        return ok, errs

    _reset_state()

    @application.get("/api/health")
    def health() -> dict[str, Any]:
        bundle = state["bundle"]
        gateway: GovernanceGateway = state["gateway"]
        ok, errs = _verify_bundle_cached()
        llm_cfg = load_llm_config()
        return {
            "status": "ok",
            "version": "0.4.0-alpha",
            "profile": "OKF v0.2 + .okf/ledger.jsonl + .okf/history/",
            "framework": "google-adk",
            "security_profile": "production" if is_production_security_profile() else "sandbox",
            "strict_zero_trust_steward": gateway.strict_zero_trust_steward,
            "attester_runtime": "declarative native OKF v0.2 (cel + json-schema/yaml-schema)",
            "concepts_count": len(bundle.nodes),
            "deltas_count": len(bundle.ledger.records),
            "auxiliary_docs_count": len(state["index_a"]),
            "cryptographically_verified": ok,
            "verification_errors": errs,
            "llm_config": {
                "default_mode": llm_cfg.default_mode.value,
                "live_provider": llm_cfg.live_provider.value,
                "model": llm_cfg.model,
                "available_models": llm_cfg.available_models,
                "embedding_model": llm_cfg.embedding_model,
                "available_embedding_models": llm_cfg.available_embedding_models,
                "embedding_dimensions": llm_cfg.embedding_dimensions,
                "agents_platform": {
                    "enabled": llm_cfg.agents_platform.enabled,
                    "project_id": llm_cfg.agents_platform.project_id,
                    "region": llm_cfg.agents_platform.region,
                },
            },
        }

    @application.post("/api/reset")
    async def reset_sandbox(request: Request) -> dict[str, str]:
        _require_api_token(request)
        async with mutation_lock:
            _reset_state()
        return {"status": "reset"}

    @application.post("/api/search")
    async def search(req: SearchRequest) -> dict[str, Any]:
        bundle = state["bundle"]
        res = await run_search_via_adk(
            bundle,
            state["index_a"],
            query=req.query,
            mode=req.mode,
            tau=req.tau,
            retriever=state["retriever"],
            prefer_live=req.prefer_live,
            model_name=req.model_name,
            embedding_model=req.embedding_model,
        )
        routing_diag = None
        if res.routing_result is not None:
            routing_diag = {
                "selected_segments": res.routing_result.selected_segments,
                "candidate_domains": res.routing_result.candidate_domains,
                "seed_concepts": res.routing_result.seed_concepts,
                "candidate_nodes_checked": res.routing_result.candidate_nodes_checked,
                "neighbors_verified": res.routing_result.neighbors_verified,
                "reranker_name": res.routing_result.reranker_name,
                "rejected_segments": res.routing_result.rejected_segments,
                "point_in_time_latency_ms": res.routing_result.point_in_time_latency_ms,
                "embedding_rpc_latency_ms": res.routing_result.embedding_rpc_latency_ms,
                "reranker_latency_ms": res.routing_result.reranker_latency_ms,
            }
        return {
            "mode": res.mode.value,
            "query": res.query,
            "tau": res.tau,
            "answer": res.answer,
            "compartment_a_canonical": res.compartment_a_canonical,
            "compartment_b_auxiliary": res.compartment_b_auxiliary,
            "refuted_conflicts": res.refuted_conflicts,
            "quarantined_injections": res.quarantined_injections,
            "retrieved_sources": res.retrieved_sources,
            "abstained": res.abstained,
            "prompt_tokens": res.prompt_tokens,
            "baseline_full_tokens": res.baseline_full_tokens,
            "token_reduction_pct": res.token_reduction_pct,
            "latency_ms": res.latency_ms,
            "point_in_time_latency_ms": res.point_in_time_latency_ms,
            "embedding_rpc_latency_ms": res.embedding_rpc_latency_ms,
            "reranker_latency_ms": res.reranker_latency_ms,
            "adk_events_count": res.adk_events_count,
            "llm_backend": res.llm_backend,
            "embedding_backend": res.embedding_backend,
            "reranker_name": res.reranker_name,
            "routing": routing_diag,
        }

    @application.get("/api/ledger")
    def get_ledger() -> dict[str, Any]:
        bundle = state["bundle"]
        gateway: GovernanceGateway = state["gateway"]
        ok, errs = _verify_bundle_cached()
        return {
            "manifest": bundle.manifest.model_dump(mode="json"),
            "verified": ok,
            "verification_errors": errs,
            "concepts": sorted(bundle.nodes.keys()),
            "human_log_md": bundle.ledger.render_human_log(),
            "deltas": [r.model_dump(mode="json") for r in bundle.ledger.records],
            "pending_proposals": [
                {
                    "proposal_id": pid,
                    "concept_path": prop.concept_node.path,
                    "rationale": prop.rationale,
                    "effective_from": prop.effective_from,
                    "classification": assess.classification,
                    "reasons": assess.reasons,
                    "impacted_neighbors": assess.impacted_neighbors,
                }
                for pid, (prop, assess) in gateway.pending_proposals.items()
            ],
        }

    @application.get("/api/point-in-time")
    def point_in_time(
        concept_path: str = "policies/credit_tier_platinum.md",
        tau: str = "2026-05-01T00:00:00Z",
    ) -> dict[str, Any]:
        bundle = state["bundle"]
        t0 = time.perf_counter()
        node, delta, reason = bundle.ledger.reconstruct_concept_at(
            concept_path,
            tau,
            bundle.manifest,
            bundle_dir=bundle.bundle_dir,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        if node is None or delta is None:
            return {
                "found": False,
                "reason": reason,
                "concept_path": concept_path,
                "tau": tau,
                "latency_ms": elapsed_ms,
                "node": None,
                "delta": delta.model_dump(mode="json") if delta is not None else None,
            }
        return {
            "found": True,
            "reason": reason,
            "concept_path": concept_path,
            "tau": tau,
            "latency_ms": elapsed_ms,
            "node": {
                "frontmatter": node.frontmatter.model_dump(mode="json", by_alias=True, exclude_none=True),
                "body": node.body,
                "links": node.links,
            },
            "delta": delta.model_dump(mode="json"),
        }

    @application.post("/api/ingest")
    async def ingest(req: IngestRequest, request: Request) -> dict[str, Any]:
        _require_api_token(request)
        async with mutation_lock:
            gateway: GovernanceGateway = state["gateway"]
            bundle = state["bundle"]
            try:
                res = await run_ingestion_via_adk(
                    gateway,
                    concept_path=req.concept_path,
                    raw_collateral=req.raw_collateral,
                    rationale=req.rationale,
                    author=req.author,
                    effective_from=req.effective_from,
                    prefer_live=req.prefer_live,
                    model_name=req.model_name,
                )
            except NegativeAuthorityViolation as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except ConcurrencyConflictError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc

            bundle.nodes = gateway.nodes_by_path
            bundle.index_summaries = gateway.index_summaries
            state["verify_cache"] = None
            out = res.governance_outcome
            return {
                "proposal_id": res.proposal_id,
                "concept_path": res.concept_path,
                "workflow_state": out.workflow_state.value,
                "governance_tier": out.governance_tier.value,
                "epistemic_status": out.epistemic_status.value,
                "classification": out.classification,
                "auto_approved": out.auto_approved,
                "attester_passed": out.attester_passed,
                "reasons": out.reasons,
                "quarantined_injections": res.quarantined_injections,
                "discovered_links": res.discovered_links,
                "adk_events_count": res.adk_events_count,
                "llm_backend": res.llm_backend,
                "delta_id": out.delta_record.delta_id if out.delta_record else None,
            }

    @application.post("/api/steward/approve")
    async def approve_steward(req: StewardApprovalRequest, request: Request) -> dict[str, Any]:
        _require_api_token(request)
        async with mutation_lock:
            gateway: GovernanceGateway = state["gateway"]
            bundle = state["bundle"]
            try:
                out = gateway.approve_tier_b_proposal(
                    req.proposal_id,
                    steward_id=req.steward_id,
                    signing_key_id=req.signing_key_id,
                    ed25519_signature=req.ed25519_signature,
                    expected_prev_hash=req.expected_prev_hash,
                )
            except NegativeAuthorityViolation as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except (ConcurrencyConflictError, ConceptIntegrityError) as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc

            bundle.nodes = gateway.nodes_by_path
            bundle.index_summaries = gateway.index_summaries
            state["verify_cache"] = None
            return {
                "proposal_id": out.proposal_id,
                "workflow_state": out.workflow_state.value,
                "governance_tier": out.governance_tier.value,
                "epistemic_status": out.epistemic_status.value,
                "attester_passed": out.attester_passed,
                "reasons": out.reasons,
                "delta_id": out.delta_record.delta_id if out.delta_record else None,
                "signing_key_id": out.delta_record.signing_key_id if out.delta_record else None,
            }

    @application.get("/api/benchmarks")
    def get_benchmarks() -> dict[str, Any]:
        report_json = artifacts_dir / "benchmark_report.json"
        if report_json.exists():
            return json.loads(report_json.read_text(encoding="utf-8"))
        rep = run_alpha_evaluation(artifacts_dir, prefer_live=False, save_report=False)
        return asdict(rep)

    @application.post("/api/benchmarks/run")
    def run_benchmarks_endpoint(req: BenchmarkRunRequest, request: Request) -> dict[str, Any]:
        _require_api_token(request)
        if not eval_lock.acquire(blocking=False):
            raise HTTPException(
                status_code=429, detail="Another evaluation run is currently in progress."
            )
        try:
            rep = run_alpha_evaluation(
                artifacts_dir,
                num_concepts=req.concepts,
                num_queries=req.queries,
                prefer_live=req.prefer_live,
                model_name=req.model_name,
                embedding_model=req.embedding_model,
                save_report=True,
            )
            return asdict(rep)
        finally:
            eval_lock.release()

    @application.get("/api/report/html")
    def get_evaluation_report_html() -> FileResponse:
        report_html = artifacts_dir / "evaluation_report.html"
        if not report_html.exists():
            write_evaluation_html_report(artifacts_dir)
        return FileResponse(report_html, media_type="text/html")

    if ui_dir.exists():
        application.mount("/ui", StaticFiles(directory=str(ui_dir)), name="ui")

        @application.get("/")
        def index() -> FileResponse:
            return FileResponse(ui_dir / "index.html")

    return application


app = create_app()
