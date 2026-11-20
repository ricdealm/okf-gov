"""FastAPI application for the OKF-Gov Dual-Index Simulator, Merkle Auditor, and Ingestion Console."""

from __future__ import annotations

import asyncio
import copy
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
from pydantic import BaseModel

from okf_gov.agents.ingestion_skill import run_ingestion_via_adk
from okf_gov.agents.search_orchestrator import SearchMode, run_search_via_adk
from okf_gov.artifacts.builder import load_noisy_corpus, load_okf_bundle
from okf_gov.core.config import load_llm_config
from okf_gov.core.ledger import ConcurrencyConflictError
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
    query: str
    mode: SearchMode = SearchMode.DISENTANGLED_GEO
    tau: str = "2026-11-16T12:00:00Z"
    noise_ratio: float | None = None
    share_projections: bool = False
    prefer_live: bool | None = None


class IngestRequest(BaseModel):
    concept_path: str = "policies/credit_tier_platinum.md"
    raw_collateral: str
    rationale: str = "Automated skill ingestion proposal"
    effective_from: str = "2026-11-16T14:00:00Z"
    author: str = "Automated Ingestion Pipeline"
    prefer_live: bool | None = None


class StewardApprovalRequest(BaseModel):
    proposal_id: str
    steward_id: str = "risk-governance-committee@enterprise.example.com"
    attempted_key_id: str | None = None
    ed25519_signature: str | None = None
    strict_zero_trust_steward: bool = False


class BenchmarkRunRequest(BaseModel):
    prefer_live: bool = False


def create_app(
    artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR,
    ui_dir: Path = DEFAULT_UI_DIR,
) -> FastAPI:
    """Create and configure the OKF-Gov FastAPI application."""
    application = FastAPI(
        title="OKF-Gov Simulation & Governance Console",
        version="0.2.0",
        description="Dual-Index GenAI Search, O(NL) Selective Routing, Merkle Ledger, and Google ADK Ingestion.",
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

    def _reset_state() -> None:
        base_bundle = load_okf_bundle(artifacts_dir / "okf_wiki_repo")
        index_a = load_noisy_corpus(artifacts_dir / "noisy_web_corpus")
        working_bundle = copy.deepcopy(base_bundle)
        gateway = DifferentialGovernanceGateway(
            bundle_dir=None,
            manifest=working_bundle.manifest,
            ledger=working_bundle.ledger,
            nodes_by_path=working_bundle.nodes,
        )
        state["bundle"] = working_bundle
        state["index_a"] = index_a
        state["gateway"] = gateway
        state["router"] = SelectiveMemoryRouter()

    _reset_state()

    @application.get("/api/health")
    def health() -> dict[str, Any]:
        bundle = state["bundle"]
        ok, errs = bundle.ledger.verify_bundle(
            bundle.manifest, bundle.dns_txt_record, bundle.nodes
        )
        llm_cfg = load_llm_config()
        return {
            "status": "ok",
            "framework": "google-adk",
            "concepts_count": len(bundle.nodes),
            "deltas_count": len(bundle.ledger.records),
            "index_a_count": len(state["index_a"]),
            "cryptographically_verified": ok,
            "verification_errors": errs,
            "llm_config": {
                "default_mode": llm_cfg.default_mode.value,
                "live_provider": llm_cfg.live_provider.value,
                "model": llm_cfg.model,
                "embedding_model": llm_cfg.embedding_model,
                "embedding_dimensions": llm_cfg.embedding_dimensions,
                "agents_platform": {
                    "enabled": llm_cfg.agents_platform.enabled,
                    "project_id": llm_cfg.agents_platform.project_id,
                    "project_number": llm_cfg.agents_platform.project_number,
                    "region": llm_cfg.agents_platform.region,
                    "location": llm_cfg.agents_platform.normalized_location,
                },
            },
        }

    @application.post("/api/reset")
    async def reset_sandbox() -> dict[str, str]:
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
            share_projections=req.share_projections,
            router=state["router"],
            prefer_live=req.prefer_live,
        )
        routing_diag = None
        if res.routing_result is not None:
            routing_diag = {
                "selected_segments": res.routing_result.selected_segments,
                "rejected_segments": res.routing_result.rejected_segments,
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
            "prompt_tokens": res.prompt_tokens,
            "baseline_full_tokens": res.baseline_full_tokens,
            "token_reduction_pct": res.token_reduction_pct,
            "latency_ms": res.latency_ms,
            "adk_events_count": res.adk_events_count,
            "llm_backend": res.llm_backend,
            "embedding_backend": res.embedding_backend,
            "routing": routing_diag,
        }

    @application.get("/api/ledger")
    def get_ledger() -> dict[str, Any]:
        bundle = state["bundle"]
        gateway: DifferentialGovernanceGateway = state["gateway"]
        ok, errs = bundle.ledger.verify_bundle(
            bundle.manifest, bundle.dns_txt_record, bundle.nodes
        )
        return {
            "manifest": bundle.manifest.model_dump(mode="json"),
            "dns_txt_record": bundle.dns_txt_record,
            "verified": ok,
            "verification_errors": errs,
            "concepts": sorted(bundle.nodes.keys()),
            "deltas": [r.model_dump(mode="json", exclude={"concept_snapshot"}) for r in bundle.ledger.records],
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
        node, delta = bundle.ledger.reconstruct_at(
            concept_path,
            tau,
            manifest=bundle.manifest,
            dns_txt_record=bundle.dns_txt_record,
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        if node is None or delta is None:
            return {
                "found": False,
                "concept_path": concept_path,
                "tau": tau,
                "latency_ms": elapsed_ms,
                "node": None,
                "delta": None,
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
    async def ingest(req: IngestRequest) -> dict[str, Any]:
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
                )
            except NegativeAuthorityViolation as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except ConcurrencyConflictError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc

            # Keep in-memory bundle synchronized with approved gateway node updates
            bundle.nodes = gateway.nodes_by_path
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
    async def approve_steward(req: StewardApprovalRequest) -> dict[str, Any]:
        async with mutation_lock:
            gateway: DifferentialGovernanceGateway = state["gateway"]
            bundle = state["bundle"]
            prev_strict = gateway.strict_zero_trust_steward
            gateway.strict_zero_trust_steward = prev_strict or req.strict_zero_trust_steward
            try:
                out = gateway.approve_tier_b_proposal(
                    req.proposal_id,
                    steward_id=req.steward_id,
                    attempted_key_id=req.attempted_key_id,
                    ed25519_signature=req.ed25519_signature,
                )
            except NegativeAuthorityViolation as exc:
                raise HTTPException(status_code=403, detail=str(exc)) from exc
            except ConcurrencyConflictError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            finally:
                gateway.strict_zero_trust_steward = prev_strict

            bundle.nodes = gateway.nodes_by_path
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
        rep = run_full_benchmark(artifacts_dir, write_reports=False)
        return asdict(rep)

    @application.post("/api/benchmarks/run")
    def run_benchmarks_endpoint(req: BenchmarkRunRequest) -> dict[str, Any]:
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
            )
            return asdict(rep)
        finally:
            eval_lock.release()

    @application.post("/api/pytest/run")
    def run_pytest_endpoint(req: BenchmarkRunRequest, request: Request) -> dict[str, Any]:
        client_host = request.client.host if request.client else "127.0.0.1"
        if (
            os.getenv("OKF_GOV_ENABLE_DEV_ENDPOINTS", "1") == "0"
            or client_host not in ("127.0.0.1", "::1", "localhost", "testclient")
        ):
            raise HTTPException(
                status_code=403,
                detail="Diagnostic pytest endpoint is restricted to local loopback interfaces.",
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
                timeout=180,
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
