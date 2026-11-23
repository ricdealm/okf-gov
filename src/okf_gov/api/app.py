"""FastAPI application for the OKF-Gov v0.3 Dual-Index Simulator, Domain-Sharded Merkle Auditor, and Ingestion Console."""

from __future__ import annotations

import asyncio
import copy
import hmac
import json
import os
import subprocess
import sys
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
from okf_gov.artifacts.builder import load_noisy_corpus, load_okf_bundle
from okf_gov.core.config import load_llm_config
from okf_gov.core.ledger import ConceptIntegrityError, ConcurrencyConflictError
from okf_gov.core.security import is_production_security_profile
from okf_gov.evaluation.benchmark import run_full_benchmark
from okf_gov.governance.gateway import (
    DifferentialGovernanceGateway,
    NegativeAuthorityViolation,
)
from okf_gov.routing.selective_router import SelectiveMemoryRouter

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"
DEFAULT_UI_DIR = PROJECT_ROOT / "ui"


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=4_000)
    mode: SearchMode = SearchMode.DISENTANGLED_GEO
    tau: str = Field(default="2026-11-16T12:00:00Z", max_length=64)
    noise_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    enable_mmr: bool = True
    enable_temporal_gate: bool = True
    enable_neighbor_crypto_gate: bool = True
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
    """Out-of-band Steward signature submission (Zero-Trust policy is strictly server-controlled)."""

    proposal_id: str = Field(..., min_length=1, max_length=128)
    steward_id: str = Field(
        default="risk-governance-committee@enterprise.example.com",
        min_length=1,
        max_length=256,
    )
    attempted_key_id: str | None = Field(default=None, max_length=256)
    ed25519_signature: str | None = Field(default=None, max_length=256)
    expected_prev_hash: str | None = Field(default=None, max_length=128)


class BenchmarkRunRequest(BaseModel):
    prefer_live: bool = True
    model_name: str | None = Field(default=None, max_length=160)
    embedding_model: str | None = Field(default=None, max_length=160)
    include_scale_s11_s13: bool = True
    scale_concepts: int = Field(default=1200, ge=100, le=2500)
    scale_domains: int = Field(default=12, ge=4, le=15)
    scale_queries: int = Field(default=300, ge=20, le=500)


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
    """Create and configure the OKF-Gov v0.3 FastAPI application."""
    application = FastAPI(
        title="OKF-Gov v0.3 Simulation & Governance Console",
        version="0.3.0",
        description="Dual-Index GenAI Search (5 Modes), Two-Level Governed Routing, Domain-Sharded Merkle Ledgers, CEL/Wasmtime Attesters, and Multi-Model ADK.",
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
        base_bundle = load_okf_bundle(artifacts_dir / "okf_wiki_repo")
        index_a = load_noisy_corpus(artifacts_dir / "noisy_web_corpus")
        working_bundle = copy.deepcopy(base_bundle)
        gateway = DifferentialGovernanceGateway(
            bundle_dir=None,
            manifest=working_bundle.manifest,
            ledger=working_bundle.ledger,
            nodes_by_path=working_bundle.nodes,
            index_summaries=working_bundle.index_summaries,
            strict_zero_trust_steward=effective_strict_zt,
        )
        state["bundle"] = working_bundle
        state["index_a"] = index_a
        state["gateway"] = gateway
        state["router"] = SelectiveMemoryRouter()
        state["verify_cache"] = None

    def _verify_bundle_cached() -> tuple[bool, list[str]]:
        bundle = state["bundle"]
        cache_key = (bundle.ledger.head_hash, len(bundle.nodes))
        cached = state.get("verify_cache")
        if cached is not None and cached[0] == cache_key:
            return cached[1], cached[2]
        ok, errs = bundle.ledger.verify_bundle(
            bundle.manifest,
            bundle.dns_txt_record,
            bundle.nodes,
            index_summaries=bundle.index_summaries,
            root_manifest=bundle.root_manifest,
        )
        state["verify_cache"] = (cache_key, ok, errs)
        return ok, errs

    _reset_state()

    @application.get("/api/health")
    def health() -> dict[str, Any]:
        bundle = state["bundle"]
        gateway: DifferentialGovernanceGateway = state["gateway"]
        ok, errs = _verify_bundle_cached()
        llm_cfg = load_llm_config()
        return {
            "status": "ok",
            "version": "0.3.0",
            "framework": "google-adk",
            "security_profile": "production" if is_production_security_profile() else "sandbox",
            "strict_zero_trust_steward": gateway.strict_zero_trust_steward,
            "attester_runtime": "cel (cel-python default) + wasm32-wasi (wasmtime optional)",
            "concepts_count": len(bundle.nodes),
            "shards_count": len(bundle.ledger.shards),
            "deltas_count": len(bundle.ledger.records),
            "index_a_count": len(state["index_a"]),
            "cryptographically_verified": ok,
            "root_manifest_id": bundle.root_manifest.manifest_id if bundle.root_manifest else None,
            "key_cache": bundle.ledger.key_cache.stats(),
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
                    "project_number": llm_cfg.agents_platform.project_number,
                    "region": llm_cfg.agents_platform.region,
                    "location": llm_cfg.agents_platform.normalized_location,
                },
                "local_endpoint": {
                    "enabled": llm_cfg.local_endpoint.enabled,
                    "base_url": llm_cfg.local_endpoint.base_url,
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
            noise_ratio=req.noise_ratio,
            enable_mmr=req.enable_mmr,
            enable_temporal_gate=req.enable_temporal_gate,
            enable_neighbor_crypto_gate=req.enable_neighbor_crypto_gate,
            router=state["router"],
            prefer_live=req.prefer_live,
            model_name=req.model_name,
            embedding_model=req.embedding_model,
        )
        routing_diag = None
        if res.routing_result is not None:
            routing_diag = {
                "selected_segments": res.routing_result.selected_segments,
                "candidate_domains": res.routing_result.candidate_domains,
                "candidate_nodes_checked": res.routing_result.candidate_nodes_checked,
                "neighbors_verified": res.routing_result.neighbors_verified,
                "reranker_name": res.routing_result.reranker_name,
                "rejected_segments": res.routing_result.rejected_segments,
                "point_in_time_latency_ms": res.routing_result.point_in_time_latency_ms,
                "embedding_rpc_latency_ms": res.routing_result.embedding_rpc_latency_ms,
                "segment_diagnostics": [
                    asdict(d) for d in res.routing_result.segment_diagnostics
                ],
                "assertions": [
                    {
                        "provenance_text": a.provenance_text,
                        "grm_weight": a.grm_weight,
                        "mmr_score": a.mmr_score,
                        "cross_encoder_score": a.cross_encoder_score,
                        "concept_path": a.triplet.concept_path,
                        "delta_id": a.triplet.delta_id,
                    }
                    for a in res.routing_result.assertions
                ],
            }
        return {
            "mode": res.mode.value,
            "query": res.query,
            "tau": res.tau,
            "answer": res.answer,
            "canonical_claims": res.canonical_claims,
            "public_counterpoints": res.public_counterpoints,
            "refuted_counterfactuals": res.refuted_counterfactuals,
            "quarantined_injections": res.quarantined_injections,
            "retrieved_sources": res.retrieved_sources,
            "abstained": res.abstained,
            "guardrail_passed": res.guardrail_passed,
            "prompt_tokens": res.prompt_tokens,
            "baseline_full_tokens": res.baseline_full_tokens,
            "token_reduction_pct": res.token_reduction_pct,
            "latency_ms": res.latency_ms,
            "embedding_rpc_latency_ms": res.embedding_rpc_latency_ms,
            "adk_events_count": res.adk_events_count,
            "llm_backend": res.llm_backend,
            "embedding_backend": res.embedding_backend,
            "routing": routing_diag,
        }

    @application.get("/api/ledger")
    def get_ledger() -> dict[str, Any]:
        bundle = state["bundle"]
        gateway: DifferentialGovernanceGateway = state["gateway"]
        ok, errs = _verify_bundle_cached()
        shards_payload = {
            dom: {
                "domain": dom,
                "head_hash": shard.head_hash,
                "deltas_count": len(shard.records),
                "deltas": [
                    r.model_dump(mode="json", exclude={"concept_snapshot"})
                    for r in shard.records
                ],
            }
            for dom, shard in sorted(bundle.ledger.shards.items())
        }
        return {
            "manifest": bundle.manifest.model_dump(mode="json"),
            "root_manifest": (
                bundle.root_manifest.model_dump(mode="json")
                if bundle.root_manifest is not None
                else None
            ),
            "dns_txt_record": bundle.dns_txt_record,
            "verified": ok,
            "verification_errors": errs,
            "concepts": sorted(bundle.nodes.keys()),
            "shards": shards_payload,
            "deltas": [
                r.model_dump(mode="json", exclude={"concept_snapshot"})
                for r in bundle.ledger.records
            ],
            "pending_proposals": [
                {
                    "proposal_id": pid,
                    "concept_path": prop.concept_node.path,
                    "rationale": prop.rationale,
                    "effective_from": prop.effective_from,
                    "nli_relation": assess.nli_relation,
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
        try:
            node, delta = bundle.ledger.reconstruct_at(
                concept_path,
                tau,
                manifest=bundle.manifest,
                dns_txt_record=bundle.dns_txt_record,
                raise_on_tamper=True,
            )
        except ConceptIntegrityError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        if node is None or delta is None:
            return {
                "found": False,
                "concept_path": concept_path,
                "tau": tau,
                "latency_ms": elapsed_ms,
                "node": None,
                "delta": (
                    delta.model_dump(mode="json", exclude={"concept_snapshot"})
                    if delta is not None
                    else None
                ),
            }
        return {
            "found": True,
            "concept_path": concept_path,
            "tau": tau,
            "latency_ms": elapsed_ms,
            "node": {
                "frontmatter": node.frontmatter.model_dump(mode="json", exclude_none=True),
                "body": node.body,
                "links": node.links,
            },
            "delta": delta.model_dump(mode="json", exclude={"concept_snapshot"}),
        }

    @application.post("/api/ingest")
    async def ingest(req: IngestRequest, request: Request) -> dict[str, Any]:
        _require_api_token(request)
        async with mutation_lock:
            gateway: DifferentialGovernanceGateway = state["gateway"]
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
                "nli_relation": out.nli_relation,
                "auto_approved": out.auto_approved,
                "reasons": out.reasons,
                "quarantined_injections": res.quarantined_injections,
                "discovered_links": res.discovered_links,
                "adk_events_count": res.adk_events_count,
                "llm_backend": res.llm_backend,
                "delta_id": out.delta_record.delta_id if out.delta_record else None,
            }

    @application.get("/api/steward/challenge/{proposal_id}")
    async def steward_signing_challenge(
        proposal_id: str,
        steward_id: str = "risk-governance-committee@enterprise.example.com",
        signing_key_id: str | None = None,
    ) -> dict[str, Any]:
        async with mutation_lock:
            gateway: DifferentialGovernanceGateway = state["gateway"]
            try:
                return gateway.prepare_tier_b_signing_challenge(
                    proposal_id,
                    steward_id=steward_id,
                    signing_key_id=signing_key_id,
                )
            except NegativeAuthorityViolation as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc

    @application.post("/api/steward/approve")
    async def approve_steward(req: StewardApprovalRequest, request: Request) -> dict[str, Any]:
        _require_api_token(request)
        async with mutation_lock:
            gateway: DifferentialGovernanceGateway = state["gateway"]
            bundle = state["bundle"]
            try:
                out = gateway.approve_tier_b_proposal(
                    req.proposal_id,
                    steward_id=req.steward_id,
                    attempted_key_id=req.attempted_key_id,
                    ed25519_signature=req.ed25519_signature,
                    expected_prev_hash=req.expected_prev_hash,
                )
            except NegativeAuthorityViolation as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except ConcurrencyConflictError as exc:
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
        rep = run_full_benchmark(artifacts_dir, write_reports=False, include_scale_s11_s13=False)
        return asdict(rep)

    @application.post("/api/benchmarks/run")
    def run_benchmarks_endpoint(req: BenchmarkRunRequest, request: Request) -> dict[str, Any]:
        _require_api_token(request)
        if not eval_lock.acquire(blocking=False):
            raise HTTPException(
                status_code=429,
                detail="Another evaluation run is currently in progress.",
            )
        try:
            rep = run_full_benchmark(
                artifacts_dir,
                write_reports=False,
                prefer_live=req.prefer_live,
                model_name=req.model_name,
                embedding_model=req.embedding_model,
                scale_concepts=req.scale_concepts,
                scale_domains=req.scale_domains,
                scale_queries=req.scale_queries,
                include_scale_s11_s13=req.include_scale_s11_s13,
            )
            return asdict(rep)
        finally:
            eval_lock.release()

    @application.post("/api/pytest/run")
    def run_pytest_endpoint(req: BenchmarkRunRequest, request: Request) -> dict[str, Any]:
        _require_api_token(request)
        client_host = request.client.host if request.client else "127.0.0.1"
        has_proxy_hdr = bool(
            request.headers.get("X-Forwarded-For") or request.headers.get("Forwarded")
        )
        if (
            os.getenv("OKF_GOV_ENABLE_DEV_ENDPOINTS", "0") != "1"
            or has_proxy_hdr
            or client_host not in ("127.0.0.1", "::1", "localhost", "testclient")
        ):
            raise HTTPException(
                status_code=403,
                detail=(
                    "Diagnostic pytest endpoint is disabled by default; set "
                    "OKF_GOV_ENABLE_DEV_ENDPOINTS=1 on direct local loopback only."
                ),
            )
        if not eval_lock.acquire(blocking=False):
            raise HTTPException(
                status_code=429,
                detail="Another evaluation run is currently in progress.",
            )
        try:
            cmd = [sys.executable, "-m", "pytest", "-vv", "--durations=0"]
            if not req.prefer_live:
                cmd.extend(["-k", "not live"])
            t0 = time.perf_counter()
            proc = subprocess.run(
                cmd,
                cwd=str(PROJECT_ROOT),
                capture_output=True,
                text=True,
                timeout=240,
                check=False,
                env={
                    "PATH": os.environ.get("PATH", ""),
                    "HOME": os.environ.get("HOME", ""),
                    "GOOGLE_CLOUD_PROJECT": os.environ.get("GOOGLE_CLOUD_PROJECT", ""),
                    "PYTHONIOENCODING": "utf-8",
                },
            )
            elapsed_s = round(time.perf_counter() - t0, 2)
            passed_lines = [
                line.strip()
                for line in proc.stdout.splitlines()
                if "::test_" in line and (" PASSED" in line or " FAILED" in line)
            ]
            return {
                "passed": proc.returncode == 0,
                "returncode": proc.returncode,
                "elapsed_seconds": elapsed_s,
                "include_live_gemini": req.prefer_live,
                "test_lines": passed_lines,
                "raw_output": proc.stdout[-6000:],
            }
        finally:
            eval_lock.release()

    if ui_dir.exists():
        application.mount("/ui", StaticFiles(directory=str(ui_dir)), name="ui")

        @application.get("/")
        def index() -> FileResponse:
            return FileResponse(ui_dir / "index.html")

    return application


app = create_app()
