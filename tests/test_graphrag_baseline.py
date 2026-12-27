"""Offline unit tests for the Ungoverned Local+Global GraphRAG baseline."""

from __future__ import annotations

from pathlib import Path

from okf_gov.agents.search_orchestrator import SearchMode, run_search
from okf_gov.artifacts.builder import build_all_artifacts
from okf_gov.core.config import PROJECT_ROOT
from okf_gov.routing.graphrag_baseline import (
    build_or_get_graphrag_index,
    retrieve_graphrag_context,
)
from okf_gov.routing.selective_router import SemanticEmbedder


def test_graphrag_index_communities_and_mixed_corpus_search(tmp_path: Path) -> None:
    profile = PROJECT_ROOT / "config" / "profiles" / "enterprise_credit_alpha__v3.yaml"
    bundle, aux_docs = build_all_artifacts(tmp_path / "artifacts", num_concepts=24, profile_path=profile)
    emb = SemanticEmbedder(prefer_live=False)

    idx = build_or_get_graphrag_index(bundle, aux_docs, emb, prefer_live=False)
    assert len(idx.entities) > 10
    assert len(idx.relations) > 5
    assert len(idx.communities) >= 1

    # Verify mixed corpus: both canonical OKF and Aux nodes enter ungoverned graph
    assert any(k.startswith("OKF:") for k in idx.text_units)
    assert any(k.startswith("Aux:") for k in idx.text_units)

    ret = retrieve_graphrag_context(
        bundle,
        aux_docs,
        "What is the Platinum Corporate Credit Line Minimum Liquidity Ratio?",
        emb,
        prefer_live=False,
    )
    assert ret.prompt_tokens > 0
    assert "[GLOBAL COMMUNITY SUMMARIES]" in ret.context or "[LOCAL ENTITY-RELATION SUBGRAPH]" in ret.context

    sim = run_search(
        bundle,
        aux_docs,
        query="What is the Platinum Corporate Credit Line Minimum Liquidity Ratio?",
        mode=SearchMode.GRAPHRAG,
        prefer_live=False,
    )
    assert sim.mode == SearchMode.GRAPHRAG
    assert sim.abstained is False
    assert sim.prompt_tokens > 0
    assert "GraphRAG" in sim.reranker_name
