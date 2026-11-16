"""FastAPI backend exposing OKF-Gov dual-index search, Merkle ledger, ADK ingestion, and benchmarks."""

from okf_gov.api.app import app, create_app

__all__ = ["app", "create_app"]
