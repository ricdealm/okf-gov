"""Ungoverned Local + Global Entity-Community GraphRAG Baseline (Edge et al. 2024; Peng et al. 2025).

Builds a mixed-corpus entity-relation graph over BOTH canonical OKF concepts AND
unverified auxiliary documents (no cryptographic gate, no bitemporal filtering, no
Compartment A/B separation), detects communities via Louvain modularity (seed=2026),
generates community summaries (optionally enriched via cached LLM calls), and serves
hybrid Local (entity-seeded 1-2 hop subgraph + source text units) + Global (top
community summaries) retrieval under a fair token budget.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from okf_gov.agents.adk_model import generate_live_text
from okf_gov.core.config import PROJECT_ROOT
from okf_gov.core.models import LoadedOkfBundle
from okf_gov.routing.selective_router import SemanticEmbedder, count_tokens

try:
    import networkx as nx
except ImportError:  # pragma: no cover - optional fallback
    nx = None  # type: ignore[assignment]

_HEADING_RE = re.compile(r"(?m)^#{1,4}\s+(.+?)\s*$")
_BOLD_KV_RE = re.compile(r"\*\*([A-Za-z0-9\u00c0-\u017f][A-Za-z0-9\u00c0-\u017f\s_/.-]{2,48}):?\*\*")
_BACKTICK_RE = re.compile(r"`([A-Za-z0-9_.*:/-]{3,64})`")
_PROPER_PHRASE_RE = re.compile(r"\b([A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+){1,3})\b")
_STOP_ENTITIES = frozenset(
    {
        "the", "this", "that", "table", "schema", "common query", "query patterns",
        "related policies", "description", "notes", "summary", "overview", "example",
    }
)


@dataclass
class GraphEntity:
    entity_id: str
    name: str
    description: str
    source_ids: list[str] = field(default_factory=list)


@dataclass
class GraphRelation:
    head: str
    tail: str
    relation: str
    weight: float = 1.0
    source_id: str = ""


@dataclass
class CommunitySummary:
    community_id: int
    entity_ids: list[str]
    source_ids: list[str]
    summary_text: str


@dataclass
class GraphRagIndex:
    corpus_hash: str
    entities: dict[str, GraphEntity]
    relations: list[GraphRelation]
    text_units: dict[str, dict[str, str]]
    communities: list[CommunitySummary]
    adjacency: dict[str, list[tuple[str, float, str]]]
    entity_ids: list[str]
    entity_matrix: np.ndarray
    community_matrix: np.ndarray
    indexing_llm_calls: int = 0
    indexing_latency_ms: float = 0.0


@dataclass
class GraphRagRetrievalResult:
    context: str
    sources: list[str]
    entity_hits: list[str]
    community_hits: list[int]
    prompt_tokens: int
    embedding_rpc_latency_ms: float
    graph_traversal_ms: float
    indexing_llm_calls: int
    indexing_latency_ms: float


class _GraphRagCache:
    """Thread-safe SQLite cache storing community summaries & graph indexing telemetry."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None

    def _ensure_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS community_summaries (
                    cache_key TEXT PRIMARY KEY,
                    summary_text TEXT NOT NULL,
                    created_at REAL NOT NULL
                )
                """
            )
            self._conn = conn
        return self._conn

    def get_summary(self, key: str) -> str | None:
        with self._lock:
            conn = self._ensure_conn()
            row = conn.execute(
                "SELECT summary_text FROM community_summaries WHERE cache_key=?",
                (key,),
            ).fetchone()
            return str(row[0]) if row else None

    def put_summary(self, key: str, summary_text: str) -> None:
        with self._lock:
            conn = self._ensure_conn()
            with conn:
                conn.execute(
                    "INSERT OR REPLACE INTO community_summaries(cache_key, summary_text, created_at) "
                    "VALUES (?, ?, ?)",
                    (key, summary_text, time.time()),
                )


_INDEX_LOCK = threading.RLock()
_INDEX_MEM_CACHE: dict[tuple[str, str, bool], GraphRagIndex] = {}
_SUMMARY_CACHE = _GraphRagCache(PROJECT_ROOT / ".okf_cache" / "graphrag.sqlite")


def _norm_entity_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower()).strip("_")
    return slug[:64]


def _extract_entities_from_text(title: str, text: str) -> list[str]:
    """Deterministic structural entity extractor capturing titles, headings, keys, identifiers, and phrases."""
    candidates: list[str] = []
    if title and title.strip():
        candidates.append(title.strip())
    for m in _HEADING_RE.finditer(text):
        val = m.group(1).strip()
        if 3 <= len(val) <= 60:
            candidates.append(val)
    for m in _BOLD_KV_RE.finditer(text):
        val = m.group(1).strip().rstrip(":")
        if 3 <= len(val) <= 48:
            candidates.append(val)
    for m in _BACKTICK_RE.finditer(text):
        val = m.group(1).strip()
        if 3 <= len(val) <= 64 and not val.startswith("http"):
            candidates.append(val)
    for m in _PROPER_PHRASE_RE.finditer(text):
        val = m.group(1).strip()
        if 4 <= len(val) <= 48:
            candidates.append(val)

    dedup: list[str] = []
    seen: set[str] = set()
    for c in candidates:
        low = c.lower()
        if low in _STOP_ENTITIES:
            continue
        eid = _norm_entity_id(c)
        if not eid or len(eid) < 3 or eid in seen:
            continue
        seen.add(eid)
        dedup.append(c)
        if len(dedup) >= 12:
            break
    return dedup


def _corpus_fingerprint(
    bundle: LoadedOkfBundle,
    auxiliary_docs: list[dict[str, Any]],
) -> str:
    h = hashlib.sha256()
    for p in sorted(bundle.nodes.keys()):
        n = bundle.nodes[p]
        h.update(p.encode("utf-8"))
        h.update((n.frontmatter.title or "").encode("utf-8"))
        h.update(n.body.encode("utf-8"))
    for d in auxiliary_docs:
        h.update(str(d.get("doc_id", "")).encode("utf-8"))
        h.update(str(d.get("source_label", "")).encode("utf-8"))
        h.update(str(d.get("text", "")).encode("utf-8"))
    return h.hexdigest()


def _detect_communities(
    entities: dict[str, GraphEntity],
    relations: list[GraphRelation],
) -> list[list[str]]:
    """Run Louvain modularity community detection (fixed seed=2026) with pure-Python fallback."""
    if not entities:
        return []
    if nx is not None and relations:
        graph = nx.Graph()
        for eid in sorted(entities.keys()):
            graph.add_node(eid)
        for rel in relations:
            if rel.head not in entities or rel.tail not in entities or rel.head == rel.tail:
                continue
            if graph.has_edge(rel.head, rel.tail):
                graph[rel.head][rel.tail]["weight"] += rel.weight
            else:
                graph.add_edge(rel.head, rel.tail, weight=rel.weight)
        try:
            comms = list(nx.community.louvain_communities(graph, weight="weight", seed=2026))
            comms_sorted = [sorted(list(c)) for c in comms if c]
            comms_sorted.sort(key=lambda c: (-len(c), c[0]))
            return comms_sorted
        except Exception:
            pass

    # Pure-Python deterministic fallback: connected components via BFS
    adj: dict[str, set[str]] = {eid: set() for eid in entities}
    for rel in relations:
        if rel.head in adj and rel.tail in adj and rel.head != rel.tail:
            adj[rel.head].add(rel.tail)
            adj[rel.tail].add(rel.head)
    visited: set[str] = set()
    components: list[list[str]] = []
    for eid in sorted(entities.keys()):
        if eid in visited:
            continue
        stack = [eid]
        comp: list[str] = []
        visited.add(eid)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nb in sorted(adj[cur]):
                if nb not in visited:
                    visited.add(nb)
                    stack.append(nb)
        components.append(sorted(comp))
    components.sort(key=lambda c: (-len(c), c[0]))
    return components


def _summarize_community(
    comm_id: int,
    entity_ids: list[str],
    entities: dict[str, GraphEntity],
    text_units: dict[str, dict[str, str]],
    *,
    corpus_hash: str,
    prefer_live: bool,
    model_name: str | None,
) -> tuple[CommunitySummary, bool]:
    """Build community summary over BOTH canonical and auxiliary member text units (ungoverned)."""
    src_ids: list[str] = []
    seen_src: set[str] = set()
    for eid in entity_ids:
        for sid in entities[eid].source_ids:
            if sid not in seen_src:
                seen_src.add(sid)
                src_ids.append(sid)

    member_names = [entities[eid].name for eid in entity_ids[:12]]
    snippets = [
        f"[{text_units[sid]['source']}] {text_units[sid]['text'][:280]}"
        for sid in src_ids[:8]
        if sid in text_units
    ]
    base_summary = (
        f"Community {comm_id} ({len(entity_ids)} entities): "
        + ", ".join(member_names)
        + ". Key excerpts: "
        + " | ".join(snippets[:5])
    )[:1400]

    if not prefer_live or len(src_ids) < 2:
        return (
            CommunitySummary(
                community_id=comm_id,
                entity_ids=entity_ids,
                source_ids=src_ids,
                summary_text=base_summary,
            ),
            False,
        )

    cache_key = hashlib.sha256(
        f"{corpus_hash}|c{comm_id}|{model_name or 'default'}|{','.join(entity_ids[:20])}".encode("utf-8")
    ).hexdigest()
    cached = _SUMMARY_CACHE.get_summary(cache_key)
    if cached:
        return (
            CommunitySummary(
                community_id=comm_id,
                entity_ids=entity_ids,
                source_ids=src_ids,
                summary_text=cached,
            ),
            False,
        )

    prompt = (
        "Summarize the following knowledge-graph community concisely in 2-4 sentences, "
        "preserving key entity names, metrics, dates, and any reported claims across all listed sources.\n\n"
        f"ENTITIES: {', '.join(member_names)}\n\n"
        "SOURCE EXCERPTS:\n" + "\n".join(snippets)
    )
    try:
        summary_txt = generate_live_text(
            prompt,
            model_name=model_name,
            temperature=0.0,
            max_tokens=512,
        )
        if summary_txt:
            _SUMMARY_CACHE.put_summary(cache_key, summary_txt[:1400])
            return (
                CommunitySummary(
                    community_id=comm_id,
                    entity_ids=entity_ids,
                    source_ids=src_ids,
                    summary_text=summary_txt[:1400],
                ),
                True,
            )
    except Exception:
        pass
    return (
        CommunitySummary(
            community_id=comm_id,
            entity_ids=entity_ids,
            source_ids=src_ids,
            summary_text=base_summary,
        ),
        False,
    )


def build_or_get_graphrag_index(
    bundle: LoadedOkfBundle,
    auxiliary_docs: list[dict[str, Any]],
    embedder: SemanticEmbedder,
    *,
    prefer_live: bool = False,
    model_name: str | None = None,
    max_communities_summarized: int = 16,
) -> GraphRagIndex:
    """Construct (or retrieve cached) ungoverned mixed-corpus GraphRAG index."""
    c_hash = _corpus_fingerprint(bundle, auxiliary_docs)
    mem_key = (c_hash, embedder.embedding_model, bool(prefer_live))
    with _INDEX_LOCK:
        cached = _INDEX_MEM_CACHE.get(mem_key)
        if cached is not None:
            return cached

    t0 = time.perf_counter()
    entities: dict[str, GraphEntity] = {}
    relations: list[GraphRelation] = []
    text_units: dict[str, dict[str, str]] = {}

    def _register_entity(name: str, desc_snippet: str, source_id: str) -> str:
        eid = _norm_entity_id(name)
        if not eid:
            return ""
        ent = entities.get(eid)
        if ent is None:
            entities[eid] = GraphEntity(
                entity_id=eid,
                name=name.strip(),
                description=desc_snippet[:240],
                source_ids=[source_id],
            )
        else:
            if source_id not in ent.source_ids:
                ent.source_ids.append(source_id)
            if len(ent.description) < 180 and desc_snippet:
                ent.description = (ent.description + " | " + desc_snippet[:120]).strip(" |")
        return eid

    # 1. Index canonical OKF concepts (WITHOUT Stage 2 crypto/bitemporal filtering!)
    path_to_entity: dict[str, str] = {}
    for path in sorted(bundle.nodes.keys()):
        node = bundle.nodes[path]
        sid = f"OKF:{path}"
        title = node.frontmatter.title or Path(path).stem
        full_txt = f"{title}\n{node.body}"
        text_units[sid] = {"source": sid, "text": full_txt}
        root_eid = _register_entity(title, (node.frontmatter.description or node.body[:200]), sid)
        path_to_entity[path] = root_eid

        extracted = _extract_entities_from_text(title, node.body)
        eids = [root_eid] if root_eid else []
        for ent_name in extracted:
            eid = _register_entity(ent_name, node.body[:160], sid)
            if eid and eid not in eids:
                eids.append(eid)
        for other_eid in eids[1:]:
            if root_eid:
                relations.append(
                    GraphRelation(
                        head=root_eid,
                        tail=other_eid,
                        relation="mentions",
                        weight=1.0,
                        source_id=sid,
                    )
                )

    # Add explicit Markdown link edges across concepts
    for path, node in sorted(bundle.nodes.items()):
        src_eid = path_to_entity.get(path)
        if not src_eid:
            continue
        for target_path in node.links:
            dst_eid = path_to_entity.get(target_path)
            if dst_eid and dst_eid != src_eid:
                relations.append(
                    GraphRelation(
                        head=src_eid,
                        tail=dst_eid,
                        relation="links_to",
                        weight=2.0,
                        source_id=f"OKF:{path}",
                    )
                )

    # 2. Index auxiliary/noisy/counterpoint/injection documents into the SAME ungoverned graph!
    for doc in auxiliary_docs:
        sid = f"Aux:{doc.get('source_label', doc.get('doc_id', 'aux'))}"
        raw_txt = str(doc.get("text", ""))
        src_lbl = str(doc.get("source_label", doc.get("doc_id", "aux")))
        text_units[sid] = {"source": sid, "text": raw_txt}
        root_eid = _register_entity(src_lbl, raw_txt[:200], sid)
        extracted = _extract_entities_from_text(src_lbl, raw_txt)
        for ent_name in extracted:
            eid = _register_entity(ent_name, raw_txt[:160], sid)
            if root_eid and eid and eid != root_eid:
                relations.append(
                    GraphRelation(
                        head=root_eid,
                        tail=eid,
                        relation="claims_about",
                        weight=1.2,
                        source_id=sid,
                    )
                )

    # 3. Build adjacency map for fast local traversal
    adjacency: dict[str, list[tuple[str, float, str]]] = {eid: [] for eid in entities}
    for rel in relations:
        if rel.head in adjacency and rel.tail in adjacency and rel.head != rel.tail:
            adjacency[rel.head].append((rel.tail, rel.weight, rel.relation))
            adjacency[rel.tail].append((rel.head, rel.weight, rel.relation))

    # 4. Louvain community detection & community summarization
    raw_comms = _detect_communities(entities, relations)
    llm_calls = 0
    communities: list[CommunitySummary] = []
    for cid, member_eids in enumerate(raw_comms[:max_communities_summarized]):
        cs, used_llm = _summarize_community(
            cid,
            member_eids,
            entities,
            text_units,
            corpus_hash=c_hash,
            prefer_live=prefer_live,
            model_name=model_name,
        )
        if used_llm:
            llm_calls += 1
        communities.append(cs)

    # 5. Embed entity cards and community summaries in a single batch
    entity_ids = sorted(entities.keys())
    entity_texts = [
        f"{entities[eid].name}: {entities[eid].description}" for eid in entity_ids
    ]
    comm_texts = [c.summary_text for c in communities]
    combined = entity_texts + comm_texts
    if combined:
        mat = embedder.embed_batch(combined, task_type="RETRIEVAL_DOCUMENT")
        entity_matrix = mat[: len(entity_ids)]
        community_matrix = (
            mat[len(entity_ids) :]
            if comm_texts
            else np.zeros((0, embedder.DIM), dtype=np.float64)
        )
    else:
        entity_matrix = np.zeros((0, embedder.DIM), dtype=np.float64)
        community_matrix = np.zeros((0, embedder.DIM), dtype=np.float64)

    built = GraphRagIndex(
        corpus_hash=c_hash,
        entities=entities,
        relations=relations,
        text_units=text_units,
        communities=communities,
        adjacency=adjacency,
        entity_ids=entity_ids,
        entity_matrix=entity_matrix,
        community_matrix=community_matrix,
        indexing_llm_calls=llm_calls,
        indexing_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
    )
    with _INDEX_LOCK:
        _INDEX_MEM_CACHE[mem_key] = built
    return built


def retrieve_graphrag_context(
    bundle: LoadedOkfBundle,
    auxiliary_docs: list[dict[str, Any]],
    query: str,
    embedder: SemanticEmbedder,
    *,
    prefer_live: bool = False,
    model_name: str | None = None,
    top_entities: int = 6,
    top_communities: int = 2,
    top_chunks: int = 4,
    max_tokens: int = 2400,
) -> GraphRagRetrievalResult:
    """Execute Ungoverned Local + Global GraphRAG retrieval over the mixed corpus."""
    idx = build_or_get_graphrag_index(
        bundle,
        auxiliary_docs,
        embedder,
        prefer_live=prefer_live,
        model_name=model_name,
    )
    t_emb0 = time.perf_counter()
    q_vec = embedder.embed(query, task_type="RETRIEVAL_QUERY")
    emb_ms = round((time.perf_counter() - t_emb0) * 1000.0, 3)

    t_trav0 = time.perf_counter()
    # Global Search: top community summaries
    comm_hits: list[int] = []
    comm_blocks: list[str] = []
    if len(idx.community_matrix) > 0:
        c_sims = idx.community_matrix @ q_vec
        ranked_c = sorted(
            ((float(c_sims[i]), i) for i in range(len(idx.communities))),
            key=lambda p: p[0],
            reverse=True,
        )
        for _, ci in ranked_c[:top_communities]:
            c_obj = idx.communities[ci]
            comm_hits.append(c_obj.community_id)
            comm_blocks.append(f"[Community {c_obj.community_id}] {c_obj.summary_text}")

    # Local Search: top seed entities + 1-2 hop subgraph expansion
    seed_eids: list[str] = []
    if len(idx.entity_matrix) > 0:
        e_sims = idx.entity_matrix @ q_vec
        ranked_e = np.argsort(e_sims)[::-1][:top_entities]
        seed_eids = [idx.entity_ids[int(i)] for i in ranked_e]

    subgraph_eids: dict[str, int] = {eid: 0 for eid in seed_eids}
    frontier = list(seed_eids)
    triples: list[str] = []
    seen_triples: set[tuple[str, str, str]] = set()
    for hop in (1, 2):
        next_frontier: list[str] = []
        for eid in frontier:
            nbs = sorted(idx.adjacency.get(eid, []), key=lambda t: t[1], reverse=True)[:4]
            for nb_eid, _w, rel_lbl in nbs:
                key_t = (min(eid, nb_eid), max(eid, nb_eid), rel_lbl)
                if key_t not in seen_triples and len(triples) < 14:
                    seen_triples.add(key_t)
                    triples.append(
                        f"- {idx.entities[eid].name} --[{rel_lbl}]--> {idx.entities[nb_eid].name}"
                    )
                if nb_eid not in subgraph_eids and len(subgraph_eids) < 18:
                    subgraph_eids[nb_eid] = hop
                    next_frontier.append(nb_eid)
        frontier = next_frontier

    # Rank linked source text units favoring hop-0 seed entities
    src_scores: dict[str, float] = {}
    for eid, hop in subgraph_eids.items():
        w = 1.0 / (1.0 + hop)
        for sid in idx.entities[eid].source_ids:
            src_scores[sid] = src_scores.get(sid, 0.0) + w
    top_sids = [
        sid
        for sid, _ in sorted(src_scores.items(), key=lambda kv: kv[1], reverse=True)[:top_chunks]
    ]

    sections: list[str] = []
    used_tokens = 0
    if comm_blocks:
        blk = "[GLOBAL COMMUNITY SUMMARIES]\n" + "\n".join(comm_blocks)
        toks = count_tokens(blk)
        if toks < max_tokens:
            sections.append(blk)
            used_tokens += toks
    if triples:
        blk = "[LOCAL ENTITY-RELATION SUBGRAPH]\n" + "\n".join(triples)
        toks = count_tokens(blk)
        if used_tokens + toks < max_tokens:
            sections.append(blk)
            used_tokens += toks

    chunk_lines: list[str] = []
    for sid in top_sids:
        unit = idx.text_units.get(sid)
        if not unit:
            continue
        snippet = unit["text"][:1400]
        entry = f"[{unit['source']}] {snippet}"
        toks = count_tokens(entry)
        if used_tokens + toks > max_tokens and chunk_lines:
            continue
        chunk_lines.append(entry)
        used_tokens += toks
    if chunk_lines:
        sections.append("[RETRIEVED SOURCE TEXT UNITS]\n" + "\n\n".join(chunk_lines))

    context = "\n\n".join(sections)
    trav_ms = round((time.perf_counter() - t_trav0) * 1000.0, 3)

    # Also include community source labels to accurately reflect mixed-corpus exposure
    all_sources = list(top_sids)
    for ci in comm_hits:
        for c_obj in idx.communities:
            if c_obj.community_id == ci:
                all_sources.append(f"GraphCommunity:{ci}")

    return GraphRagRetrievalResult(
        context=context,
        sources=all_sources,
        entity_hits=[idx.entities[e].name for e in seed_eids],
        community_hits=comm_hits,
        prompt_tokens=count_tokens(context),
        embedding_rpc_latency_ms=emb_ms,
        graph_traversal_ms=trav_ms,
        indexing_llm_calls=idx.indexing_llm_calls,
        indexing_latency_ms=idx.indexing_latency_ms,
    )
