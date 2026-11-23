"""Algorithm 1: Two-Level Governed Hierarchical Routing, Fan-Out-Bounded Subgraph Pruning, Convex MMR, and Pluggable Re-Ranking."""

from __future__ import annotations

import hashlib
import math
import os
import re
import sqlite3
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

import google.auth
import httpx
import numpy as np
from google import genai
from google.auth.exceptions import DefaultCredentialsError
from google.genai import types

from okf_gov.agents.adk_model import generate_live_text
from okf_gov.core.config import LiveLlmProvider, LlmExecutionMode, load_llm_config
from okf_gov.core.crypto import verify_delta_with_manifest
from okf_gov.core.ledger import (
    compute_node_digest,
    domain_for_concept_path,
    extract_triplets_from_node,
    parse_iso8601,
    serialize_concept_markdown,
)
from okf_gov.core.models import ConceptNode, DeltaType, EpistemicStatus, Triplet
from okf_gov.core.security import detect_prompt_injection, strip_zero_width

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")

STOPWORDS = {
    "the", "and", "for", "with", "what", "when", "was", "were", "are", "how",
    "does", "that", "this", "from", "into", "about", "which", "their", "still",
    "since", "qualify", "terms", "policy", "rules", "rule", "corporate", "my",
    "compare", "required", "require", "minimum", "maximum", "current", "active",
    "account", "can", "between", "all", "under", "please", "tell",
    "review", "reviews", "feedback", "independent", "public", "critique", "opinion",
}


def count_tokens(text: str) -> int:
    """Estimate LLM prompt token count (~1.15 tokens per word / symbol piece)."""
    if not text.strip():
        return 0
    pieces = re.findall(r"\w+|[^\w\s]", text)
    return max(1, int(math.ceil(len(pieces) * 1.15)))


def _stem(tok: str) -> str:
    return tok[:-1] if len(tok) > 4 and tok.endswith("s") else tok


def induce_bundle_cooccurrence_groups(nodes: dict[str, ConceptNode]) -> list[set[str]]:
    """Dynamically induce domain-agnostic semantic bridge clusters from bundle frontmatter & titles."""
    clusters: list[set[str]] = []
    for path, node in sorted(nodes.items()):
        cluster: set[str] = set()
        for tag in node.frontmatter.tags:
            for tok in TOKEN_RE.findall(tag.lower()):
                if len(tok) > 2 and tok not in STOPWORDS:
                    cluster.add(_stem(tok))
        if node.frontmatter.title:
            for tok in TOKEN_RE.findall(node.frontmatter.title.lower()):
                if len(tok) > 2 and tok not in STOPWORDS:
                    cluster.add(_stem(tok))
        for t in node.triplets:
            for tok in TOKEN_RE.findall(t.predicate.lower()):
                if len(tok) > 2 and tok not in STOPWORDS:
                    cluster.add(_stem(tok))
        for part in Path(path).with_suffix("").parts:
            for tok in TOKEN_RE.findall(part.lower()):
                if len(tok) > 2 and tok not in STOPWORDS:
                    cluster.add(_stem(tok))
        if len(cluster) >= 2:
            clusters.append(cluster)
    return clusters


def _expand_semantic_tokens(
    text: str, ontology_groups: list[set[str]] | None = None
) -> list[str]:
    base = [tok.lower() for tok in TOKEN_RE.findall(strip_zero_width(text))]
    expanded = list(base)
    stemmed_base = {_stem(tok) for tok in base}
    if ontology_groups:
        for group in ontology_groups:
            if len(stemmed_base & group) >= 1:
                for term in sorted(group):
                    if term not in stemmed_base:
                        expanded.append(f"ont_{term}")
    return expanded


def compute_domain_generic_terms(nodes: dict[str, ConceptNode]) -> set[str]:
    """Compute domain-agnostic high-DF generic terms via intra-bundle document frequency (IDF)."""
    n_docs = len(nodes)
    if n_docs < 3:
        return set()
    df_counts: dict[str, int] = {}
    for node in nodes.values():
        doc_terms: set[str] = set()
        if node.frontmatter.title:
            for tok in TOKEN_RE.findall(node.frontmatter.title.lower()):
                if len(tok) > 2 and tok not in STOPWORDS:
                    doc_terms.add(_stem(tok))
        for tag in node.frontmatter.tags:
            for tok in TOKEN_RE.findall(tag.lower()):
                if len(tok) > 2 and tok not in STOPWORDS:
                    doc_terms.add(_stem(tok))
        for term in doc_terms:
            df_counts[term] = df_counts.get(term, 0) + 1
    threshold = max(3, math.ceil(n_docs * 0.65))
    return {term for term, count in df_counts.items() if count >= threshold}


class _DiskEmbeddingCache:
    """Thread-safe persistent SQLite + in-memory LRU cache for live neural embeddings."""

    MAX_MEMORY_ENTRIES = 20_000

    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = db_path
        self._lock = threading.RLock()
        self._mem: OrderedDict[tuple[str, str, int, str], np.ndarray] = OrderedDict()
        self._conn: sqlite3.Connection | None = None

    def _ensure_conn(self) -> sqlite3.Connection | None:
        if self._db_path is None:
            return None
        if self._conn is None:
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS embeddings (
                    model TEXT NOT NULL,
                    task_type TEXT NOT NULL,
                    dim INTEGER NOT NULL,
                    text_sha256 TEXT NOT NULL,
                    vec BLOB NOT NULL,
                    PRIMARY KEY (model, task_type, dim, text_sha256)
                )
                """
            )
            self._conn = conn
        return self._conn

    @staticmethod
    def _hash_text(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def get(self, model: str, task_type: str, dim: int, text: str) -> np.ndarray | None:
        h = self._hash_text(text)
        key = (model, task_type, dim, h)
        with self._lock:
            vec = self._mem.get(key)
            if vec is not None:
                self._mem.move_to_end(key)
                return vec
            conn = self._ensure_conn()
            if conn is not None:
                row = conn.execute(
                    "SELECT vec FROM embeddings WHERE model=? AND task_type=? AND dim=? AND text_sha256=?",
                    (model, task_type, dim, h),
                ).fetchone()
                if row is not None:
                    arr = np.frombuffer(row[0], dtype=np.float32).astype(np.float64)
                    if arr.size == dim:
                        self._mem[key] = arr
                        self._mem.move_to_end(key)
                        while len(self._mem) > self.MAX_MEMORY_ENTRIES:
                            self._mem.popitem(last=False)
                        return arr
        return None

    def put_many(
        self, model: str, task_type: str, dim: int, items: list[tuple[str, np.ndarray]]
    ) -> None:
        if not items:
            return
        with self._lock:
            rows: list[tuple[str, str, int, str, bytes]] = []
            for text, vec in items:
                h = self._hash_text(text)
                key = (model, task_type, dim, h)
                self._mem[key] = vec
                self._mem.move_to_end(key)
                rows.append((model, task_type, dim, h, vec.astype(np.float32).tobytes()))
            while len(self._mem) > self.MAX_MEMORY_ENTRIES:
                self._mem.popitem(last=False)
            conn = self._ensure_conn()
            if conn is not None:
                with conn:
                    conn.executemany(
                        "INSERT OR REPLACE INTO embeddings(model, task_type, dim, text_sha256, vec) "
                        "VALUES (?, ?, ?, ?, ?)",
                        rows,
                    )


_SHARED_DISK_CACHE_LOCK = threading.RLock()
_SHARED_DISK_CACHES: dict[str, _DiskEmbeddingCache] = {}


def _get_shared_embedding_cache(db_path: Path | None) -> _DiskEmbeddingCache:
    key = str(db_path.resolve()) if db_path is not None else ":memory:"
    with _SHARED_DISK_CACHE_LOCK:
        cache = _SHARED_DISK_CACHES.get(key)
        if cache is None:
            cache = _DiskEmbeddingCache(db_path)
            _SHARED_DISK_CACHES[key] = cache
        return cache


class SemanticEmbedder:
    """Model-agnostic asymmetric dense embedder (live Agents Platform / Local / offline unit-test fallback).

    - **Live Vertex AI / Agents Platform (Default):** Supports both ``gemini-embedding-2`` and
      ``text-embedding-005`` with asymmetric ``task_type`` conditioning (``RETRIEVAL_QUERY`` for u_t,
      ``QUESTION_ANSWERING`` for q_t, ``RETRIEVAL_DOCUMENT`` for summaries & triplets) backed by
      persistent disk SQLite caching and batched/concurrent RPCs.
    - **Local Endpoint:** Supports OpenAI-compatible ``/v1/embeddings`` servers (Ollama / vLLM / TEI).
    - **Deterministic Fallback (``prefer_live=False``):** Used strictly for offline non-network unit tests.
    """

    DIM = 384
    VERTEX_BATCH_SIZE = 32

    def __init__(
        self,
        seed: int = 2026,
        *,
        prefer_live: bool | None = None,
        embedding_model: str | None = None,
    ) -> None:
        cfg = load_llm_config()
        self.DIM = cfg.embedding_dimensions if cfg.embedding_dimensions >= 64 else 384
        self._cache = _get_shared_embedding_cache(cfg.resolved_embedding_cache_path)

        use_live = (
            prefer_live
            if prefer_live is not None
            else (cfg.default_mode == LlmExecutionMode.LIVE)
        )
        self._target_model = (embedding_model or cfg.embedding_model).strip()
        self.is_live_neural = False
        self.is_local_endpoint = False
        self.embedding_model = "okf-unit-test-embed-384"
        self.backend_description = "deterministic (okf-unit-test-embed-384)"
        self._genai_client: genai.Client | None = None
        self._local_base_url: str | None = None
        self._local_api_key: str | None = None

        if use_live:
            self._init_live_client(cfg)

    def _init_live_client(self, cfg: Any) -> None:
        if cfg.live_provider == LiveLlmProvider.LOCAL_ENDPOINT:
            local_model = (
                self._target_model
                if self._target_model != cfg.embedding_model
                else (cfg.local_endpoint.embedding_model or self._target_model)
            )
            self._local_base_url = cfg.local_endpoint.base_url.rstrip("/")
            self._local_api_key = os.environ.get(cfg.local_endpoint.api_key_env)
            self.is_live_neural = True
            self.is_local_endpoint = True
            self.embedding_model = local_model
            self.backend_description = (
                f"local_endpoint ({self.embedding_model} [{self.DIM}d] @ {self._local_base_url})"
            )
            return

        ap = cfg.agents_platform
        if cfg.live_provider == LiveLlmProvider.GEMINI_API:
            api_key = os.environ.get(cfg.gemini_api.api_key_env)
            if api_key:
                self._genai_client = genai.Client(api_key=api_key)
                self.is_live_neural = True
                self.embedding_model = self._target_model
                self.backend_description = (
                    f"gemini_api ({self.embedding_model} [{self.DIM}d])"
                )
                return

        if ap.enabled:
            try:
                creds, _ = google.auth.default(
                    quota_project_id=ap.quota_project_id or ap.project_id
                )
                self._genai_client = genai.Client(
                    enterprise=ap.enterprise,
                    project=ap.project_id,
                    location=ap.normalized_location,
                    credentials=creds,
                )
                self.is_live_neural = True
                self.embedding_model = self._target_model
                self.backend_description = (
                    f"agents_platform ({self.embedding_model} [{self.DIM}d] @ "
                    f"{ap.project_id}/{ap.normalized_location})"
                )
            except DefaultCredentialsError:
                self.is_live_neural = False

    def _embed_deterministic(
        self, text: str, ontology_groups: list[set[str]] | None = None
    ) -> np.ndarray:
        vec = np.zeros(self.DIM, dtype=np.float64)
        lower = strip_zero_width(text).lower()
        tokens = _expand_semantic_tokens(lower, ontology_groups=ontology_groups)

        for tok in tokens:
            weight = 0.85 if tok.startswith("ont_") else 2.5
            digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest()
            idx = int.from_bytes(digest, "big") % self.DIM
            sign = 1.0 if (idx % 2 == 0) else -1.0
            vec[idx] += weight * sign
            clean_tok = tok.removeprefix("ont_")
            if len(clean_tok) >= 3:
                for i in range(len(clean_tok) - 2):
                    gram = clean_tok[i : i + 3]
                    g_digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=4).digest()
                    g_idx = int.from_bytes(g_digest, "big") % self.DIM
                    vec[g_idx] += 0.55

        norm = np.linalg.norm(vec)
        if norm > 0.0:
            vec /= norm
        return vec

    def _embed_missing_local_endpoint(
        self, missing: list[str], task_type: str
    ) -> list[tuple[str, np.ndarray]]:
        assert self._local_base_url is not None
        headers = {"Content-Type": "application/json"}
        if self._local_api_key:
            headers["Authorization"] = f"Bearer {self._local_api_key}"
        resp = httpx.post(
            f"{self._local_base_url}/embeddings",
            json={"model": self.embedding_model, "input": missing},
            headers=headers,
            timeout=120.0,
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        results: list[tuple[str, np.ndarray]] = []
        for idx, txt in enumerate(missing):
            arr = np.array(data[idx]["embedding"], dtype=np.float64)
            if arr.size > self.DIM:
                arr = arr[: self.DIM]
            elif arr.size < self.DIM:
                arr = np.pad(arr, (0, self.DIM - arr.size))
            norm = np.linalg.norm(arr)
            if norm > 0.0:
                arr /= norm
            results.append((txt, arr))
        return results

    def _embed_missing_vertex(
        self, missing: list[str], task_type: str
    ) -> list[tuple[str, np.ndarray]]:
        assert self._genai_client is not None
        client = self._genai_client
        cfg_obj = types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=self.DIM,
        )

        def _embed_chunk(chunk: list[str]) -> list[tuple[str, np.ndarray]]:
            try:
                resp = client.models.embed_content(
                    model=self.embedding_model,
                    contents=chunk if len(chunk) > 1 else chunk[0],
                    config=cfg_obj,
                )
                out: list[tuple[str, np.ndarray]] = []
                for idx, txt in enumerate(chunk):
                    arr = np.array(resp.embeddings[idx].values, dtype=np.float64)
                    norm = np.linalg.norm(arr)
                    if norm > 0.0:
                        arr /= norm
                    out.append((txt, arr))
                return out
            except Exception:
                # Fallback to single-item calls if batch payload rejected by endpoint
                out_single: list[tuple[str, np.ndarray]] = []
                for txt in chunk:
                    resp = client.models.embed_content(
                        model=self.embedding_model,
                        contents=txt,
                        config=cfg_obj,
                    )
                    arr = np.array(resp.embeddings[0].values, dtype=np.float64)
                    norm = np.linalg.norm(arr)
                    if norm > 0.0:
                        arr /= norm
                    out_single.append((txt, arr))
                return out_single

        chunks = [
            missing[i : i + self.VERTEX_BATCH_SIZE]
            for i in range(0, len(missing), self.VERTEX_BATCH_SIZE)
        ]
        if len(chunks) == 1:
            return _embed_chunk(chunks[0])

        results: list[tuple[str, np.ndarray]] = []
        with ThreadPoolExecutor(max_workers=min(8, len(chunks))) as pool:
            for chunk_res in pool.map(_embed_chunk, chunks):
                results.extend(chunk_res)
        return results

    def embed_batch(
        self,
        texts: list[str],
        *,
        task_type: str = "RETRIEVAL_DOCUMENT",
        ontology_groups: list[set[str]] | None = None,
    ) -> np.ndarray:
        """Batch-embed texts into L2-normalized (N, DIM) matrix via live Vertex AI / Local / fallback."""
        if not texts:
            return np.zeros((0, self.DIM), dtype=np.float64)

        if self.is_live_neural and (self._genai_client is not None or self.is_local_endpoint):
            cleaned = [strip_zero_width(t).strip() or " " for t in texts]
            missing = list(
                dict.fromkeys(
                    ct
                    for ct in cleaned
                    if self._cache.get(self.embedding_model, task_type, self.DIM, ct) is None
                )
            )
            if missing:
                computed = (
                    self._embed_missing_local_endpoint(missing, task_type)
                    if self.is_local_endpoint
                    else self._embed_missing_vertex(missing, task_type)
                )
                self._cache.put_many(self.embedding_model, task_type, self.DIM, computed)

            vectors = []
            for ct in cleaned:
                vec = self._cache.get(self.embedding_model, task_type, self.DIM, ct)
                assert vec is not None
                vectors.append(vec)
            return np.vstack(vectors)

        return np.vstack(
            [self._embed_deterministic(t, ontology_groups=ontology_groups) for t in texts]
        )

    def embed(
        self,
        text: str,
        ontology_groups: list[set[str]] | None = None,
        *,
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> np.ndarray:
        return self.embed_batch(
            [text], task_type=task_type, ontology_groups=ontology_groups
        )[0]

    def embed_route(
        self, text: str, ontology_groups: list[set[str]] | None = None
    ) -> np.ndarray:
        """Compute coarse routing representation u_t using asymmetric ``RETRIEVAL_QUERY``."""
        return self.embed(text, ontology_groups=ontology_groups, task_type="RETRIEVAL_QUERY")

    def embed_extract(
        self, text: str, ontology_groups: list[set[str]] | None = None
    ) -> np.ndarray:
        """Compute fine-grained extraction representation q_t using asymmetric ``QUESTION_ANSWERING``."""
        return self.embed(text, ontology_groups=ontology_groups, task_type="QUESTION_ANSWERING")

    def project_routing(
        self, text: str, ontology_groups: list[set[str]] | None = None
    ) -> np.ndarray:
        return self.embed_route(text, ontology_groups=ontology_groups)

    def project_query(
        self, text: str, ontology_groups: list[set[str]] | None = None
    ) -> np.ndarray:
        return self.embed_extract(text, ontology_groups=ontology_groups)

    def project_both(
        self, text: str, ontology_groups: list[set[str]] | None = None
    ) -> tuple[np.ndarray, np.ndarray]:
        """Concurrently compute decoupled asymmetric embeddings (u_t, q_t)."""
        if self.is_live_neural:
            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_u = pool.submit(self.embed_route, text, ontology_groups)
                fut_q = pool.submit(self.embed_extract, text, ontology_groups)
                return fut_u.result(), fut_q.result()
        return (
            self.embed_route(text, ontology_groups=ontology_groups),
            self.embed_extract(text, ontology_groups=ontology_groups),
        )


def cosine_sim(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity between two dense vectors."""
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def cross_encoder_score(
    query: str,
    text_assertion: str,
    subgraph_vocab: set[str] | None = None,
    ontology_groups: list[set[str]] | None = None,
    neural_sim: float | None = None,
    is_live_neural: bool = False,
    domain_generic_terms: set[str] | None = None,
) -> float:
    """Hybrid Re-Ranker score f_RR(x_t, text(r)) in [0, 1] using dynamic intra-bundle IDF + neural cosine."""
    if detect_prompt_injection(text_assertion):
        return 0.0
    q_tokens = [t for t in TOKEN_RE.findall(strip_zero_width(query).lower()) if len(t) > 2]
    body_part = text_assertion.split("] ", 1)[-1] if "] " in text_assertion else text_assertion
    a_tokens = {t for t in TOKEN_RE.findall(strip_zero_width(body_part).lower()) if len(t) > 2}
    if not q_tokens or not a_tokens:
        return 0.0

    q_content = {_stem(t) for t in q_tokens if t not in STOPWORDS}
    a_content = {_stem(t) for t in a_tokens if t not in STOPWORDS}
    if not q_content:
        q_content = {_stem(t) for t in q_tokens}

    generic_terms = domain_generic_terms or set()
    q_distinctive = q_content - generic_terms

    # Subgraph coverage check enforces Negative Rejection (S2) on unannounced entities
    if subgraph_vocab is not None and q_distinctive:
        stemmed_vocab = {_stem(v) for v in subgraph_vocab}
        subgraph_coverage = len(q_distinctive & stemmed_vocab) / len(q_distinctive)
        if subgraph_coverage < 0.45:
            return 0.05

    matched_exact = q_content & a_content
    if not matched_exact:
        if is_live_neural and neural_sim is not None and neural_sim >= 0.52:
            return round(min(1.0, 0.65 * neural_sim), 4)
        return 0.0

    q_recall = len(matched_exact) / max(1, len(q_content))
    a_precision = len(matched_exact) / max(1, len(a_content))
    distinctive_hits = len(q_distinctive & a_content)

    ont_matches = 0
    if ontology_groups:
        for group in ontology_groups:
            if (q_content & group) and (a_content & group):
                ont_matches += 1
    ont_score = min(1.0, ont_matches / max(1, min(3, len(q_content))))

    if q_distinctive and distinctive_hits == 0:
        return round(0.15 * q_recall, 4)

    score = 0.45 * q_recall + 0.35 * a_precision + 0.25 * ont_score
    if is_live_neural and neural_sim is not None:
        score = max(score, 0.55 * score + 0.45 * max(0.0, neural_sim))

    lower_body = body_part.lower()
    if any(
        p in lower_body
        for p in (
            "persisted in ",
            "joined with ",
            "governed by ",
            "subject to ",
            "applies to ",
            "supports ",
        )
    ):
        score -= 0.20
    return max(0.0, min(1.0, round(score, 4)))


class PluggableReranker(Protocol):
    """Stage 4 pluggable re-ranker interface f_RR(x_t, text(r)) -> [0, 1]."""

    name: str

    def score(
        self,
        query: str,
        text_assertion: str,
        *,
        subgraph_vocab: set[str] | None,
        ontology_groups: list[set[str]] | None,
        neural_sim: float | None,
        is_live_neural: bool,
        domain_generic_terms: set[str] | None,
    ) -> float:
        ...


class HybridLexicalNeuralReranker:
    """Default Stage 4 re-ranker blending intra-bundle IDF lexical alignment and neural cosine."""

    name = "hybrid_lexical_neural"

    def score(
        self,
        query: str,
        text_assertion: str,
        *,
        subgraph_vocab: set[str] | None,
        ontology_groups: list[set[str]] | None,
        neural_sim: float | None,
        is_live_neural: bool,
        domain_generic_terms: set[str] | None,
    ) -> float:
        return cross_encoder_score(
            query,
            text_assertion,
            subgraph_vocab=subgraph_vocab,
            ontology_groups=ontology_groups,
            neural_sim=neural_sim,
            is_live_neural=is_live_neural,
            domain_generic_terms=domain_generic_terms,
        )


class PureEmbeddingReranker:
    """Cosine-similarity-only Stage 4 re-ranker for S13 component ablation."""

    name = "pure_embedding"

    def score(
        self,
        query: str,
        text_assertion: str,
        *,
        subgraph_vocab: set[str] | None,
        ontology_groups: list[set[str]] | None,
        neural_sim: float | None,
        is_live_neural: bool,
        domain_generic_terms: set[str] | None,
    ) -> float:
        if detect_prompt_injection(text_assertion):
            return 0.0
        return round(max(0.0, min(1.0, float(neural_sim or 0.0))), 4)


class LiveLlmReranker:
    """Optional live LLM pointwise re-ranker f_RR for S13 re-ranker comparisons."""

    name = "live_llm_reranker"

    def __init__(self, *, model_name: str | None = None) -> None:
        self.model_name = model_name

    def score(
        self,
        query: str,
        text_assertion: str,
        *,
        subgraph_vocab: set[str] | None,
        ontology_groups: list[set[str]] | None,
        neural_sim: float | None,
        is_live_neural: bool,
        domain_generic_terms: set[str] | None,
    ) -> float:
        if detect_prompt_injection(text_assertion):
            return 0.0
        prompt = (
            "Rate relevance of the FACT to the QUERY on a 0.0 to 1.0 scale. "
            "Output ONLY a single float number.\n"
            f"QUERY: {query}\nFACT: {text_assertion}"
        )
        try:
            raw = generate_live_text(prompt, model_name=self.model_name, temperature=0.0, max_tokens=16)
            m = re.search(r"0?\.\d+|1(?:\.0+)?|0", raw)
            if m:
                return max(0.0, min(1.0, round(float(m.group(0)), 4)))
        except Exception:
            pass
        return cross_encoder_score(
            query,
            text_assertion,
            subgraph_vocab=subgraph_vocab,
            ontology_groups=ontology_groups,
            neural_sim=neural_sim,
            is_live_neural=is_live_neural,
            domain_generic_terms=domain_generic_terms,
        )


@dataclass
class GroundedAssertion:
    """Final provenance-annotated assertion emitted by Algorithm 1."""

    triplet: Triplet
    provenance_text: str
    grm_weight: float
    mmr_score: float
    cross_encoder_score: float


@dataclass
class SegmentDiagnostic:
    """Per-segment governance gate & routing weight diagnostic trace."""

    concept_path: str
    i_valid: int
    reason: str
    ssc_score: float
    grm_weight: float


@dataclass
class RoutingResult:
    """Full output of Algorithm 1 including complexity, scaling, and latency diagnostics."""

    query: str
    tau: str
    abstained: bool
    abstention_reason: str | None
    selected_segments: list[str]
    segment_diagnostics: list[SegmentDiagnostic]
    assertions: list[GroundedAssertion]
    grounded_context: str
    full_repo_tokens: int
    routed_tokens: int
    token_reduction_pct: float
    point_in_time_latency_ms: float
    rejected_segments: list[dict[str, str]] = field(default_factory=list)
    embedding_backend: str = "agents_platform (gemini-embedding-2 [384d])"
    embedding_rpc_latency_ms: float = 0.0
    candidate_domains: list[str] = field(default_factory=list)
    candidate_nodes_checked: int = 0
    neighbors_verified: int = 0
    reranker_name: str = "hybrid_lexical_neural"


@dataclass
class _CachedBundleIndex:
    """Incremental per-node & two-level hierarchical domain centroid routing cache."""

    head_hash: str
    node_count: int
    ordered_paths: list[str]
    mu_routing_matrix: np.ndarray  # shape (N_nodes, DIM)
    ontology_groups: list[set[str]]
    domain_generic_terms: set[str]
    base_repo_tokens: int
    node_entry_cache: dict[str, tuple[str, np.ndarray, int]]
    dir_names: list[str]
    dir_routing_matrix: np.ndarray  # shape (S_domains, DIM)
    dir_to_indices: dict[str, list[int]]


class SelectiveMemoryRouter:
    """Implements Algorithm 1: Two-Level Governed Hierarchical Routing, Fan-Out-B Subgraph Pruning, and Convex MMR."""

    def __init__(
        self,
        embedder: SemanticEmbedder | None = None,
        *,
        prefer_live: bool | None = None,
        embedding_model: str | None = None,
    ) -> None:
        self._custom_embedder = embedder is not None
        self.embedder = embedder or SemanticEmbedder(
            prefer_live=prefer_live, embedding_model=embedding_model
        )
        self._embedders: dict[tuple[bool, str], SemanticEmbedder] = {}
        self._bundle_cache_lock = threading.RLock()
        self._bundle_cache: dict[tuple[str, str], _CachedBundleIndex] = {}

    def get_embedder(
        self,
        prefer_live: bool | None = None,
        embedding_model: str | None = None,
    ) -> SemanticEmbedder:
        """Resolve active ``SemanticEmbedder`` (supports ``gemini-embedding-2``, ``text-embedding-005``, or local)."""
        if prefer_live is None and embedding_model is None and self._custom_embedder:
            return self.embedder

        cfg = load_llm_config()
        use_live = (
            prefer_live
            if prefer_live is not None
            else (cfg.default_mode == LlmExecutionMode.LIVE)
        )
        target_model = (embedding_model or cfg.embedding_model).strip()
        key = (use_live, target_model if use_live else "deterministic")
        with self._bundle_cache_lock:
            existing = self._embedders.get(key)
            if existing is None:
                existing = SemanticEmbedder(
                    prefer_live=use_live,
                    embedding_model=target_model if use_live else None,
                )
                self._embedders[key] = existing
            return existing

    def _get_or_build_bundle_cache(
        self, bundle: Any, active_embedder: SemanticEmbedder
    ) -> _CachedBundleIndex:
        domain = bundle.manifest.canonical_domain
        cache_key = (f"{domain}:{bundle.bundle_dir}", active_embedder.embedding_model)
        head_hash = bundle.ledger.head_hash
        node_count = len(bundle.nodes)

        with self._bundle_cache_lock:
            cached = self._bundle_cache.get(cache_key)
            if (
                cached is not None
                and cached.head_hash == head_hash
                and cached.node_count == node_count
            ):
                return cached
            prev_node_cache = dict(cached.node_entry_cache) if cached is not None else {}

        ordered_paths = sorted(bundle.nodes.keys())
        ontology_groups = induce_bundle_cooccurrence_groups(bundle.nodes)
        domain_generic_terms = compute_domain_generic_terms(bundle.nodes)
        ont_sig = (
            ""
            if active_embedder.is_live_neural
            else hashlib.blake2b(
                repr(sorted(sorted(g) for g in ontology_groups)).encode("utf-8"),
                digest_size=8,
            ).hexdigest()
        )

        new_node_cache: dict[str, tuple[str, np.ndarray, int]] = {}
        dirty_paths: list[str] = []
        dirty_summaries: list[str] = []
        dirty_fps: list[str] = []

        for path in ordered_paths:
            node = bundle.nodes[path]
            summary_text = bundle.index_summaries.get(
                path,
                f"{node.frontmatter.title or path} ({node.frontmatter.type}) — tags: [{', '.join(node.frontmatter.tags)}]",
            )
            content_fp = node.frontmatter.content_sha256 or compute_node_digest(node)
            summary_fp = hashlib.blake2b(summary_text.encode("utf-8"), digest_size=8).hexdigest()
            full_fp = f"{content_fp}|{summary_fp}|{ont_sig}"

            prev_entry = prev_node_cache.get(path)
            if prev_entry is not None and prev_entry[0] == full_fp:
                new_node_cache[path] = prev_entry
            else:
                dirty_paths.append(path)
                dirty_summaries.append(summary_text)
                dirty_fps.append(full_fp)

        if dirty_paths:
            dirty_mat = active_embedder.embed_batch(
                dirty_summaries,
                task_type="RETRIEVAL_DOCUMENT",
                ontology_groups=ontology_groups,
            )
            for idx_d, path in enumerate(dirty_paths):
                tok_count = count_tokens(serialize_concept_markdown(bundle.nodes[path]))
                new_node_cache[path] = (dirty_fps[idx_d], dirty_mat[idx_d], tok_count)

        if ordered_paths:
            mu_matrix = np.vstack([new_node_cache[p][1] for p in ordered_paths])
            base_repo_tokens = sum(new_node_cache[p][2] for p in ordered_paths)
        else:
            mu_matrix = np.zeros((0, active_embedder.DIM), dtype=np.float64)
            base_repo_tokens = 0

        # Build Level-1 domain centroids {mu^(1), ..., mu^(S)}
        dir_to_indices: dict[str, list[int]] = {}
        for idx_p, path in enumerate(ordered_paths):
            dir_key = domain_for_concept_path(path)
            dir_to_indices.setdefault(dir_key, []).append(idx_p)
        dir_names = sorted(dir_to_indices.keys())
        if dir_names:
            dir_vecs = []
            for d_name in dir_names:
                centroid = np.mean(mu_matrix[dir_to_indices[d_name]], axis=0)
                c_norm = float(np.linalg.norm(centroid))
                if c_norm > 0.0:
                    centroid = centroid / c_norm
                dir_vecs.append(centroid)
            dir_routing_matrix = np.vstack(dir_vecs)
        else:
            dir_routing_matrix = np.zeros((0, active_embedder.DIM), dtype=np.float64)

        built = _CachedBundleIndex(
            head_hash=head_hash,
            node_count=node_count,
            ordered_paths=ordered_paths,
            mu_routing_matrix=mu_matrix,
            ontology_groups=ontology_groups,
            domain_generic_terms=domain_generic_terms,
            base_repo_tokens=base_repo_tokens,
            node_entry_cache=new_node_cache,
            dir_names=dir_names,
            dir_routing_matrix=dir_routing_matrix,
            dir_to_indices=dir_to_indices,
        )
        with self._bundle_cache_lock:
            self._bundle_cache[cache_key] = built
        return built

    def _evaluate_segment_governance(
        self,
        bundle: Any,
        concept_path: str,
        node_on_disk: ConceptNode,
        target_dt: datetime,
        *,
        enable_temporal_gate: bool = True,
    ) -> tuple[int, str, ConceptNode | None]:
        """Compute I_valid(v_i, tau) in {0, 1} via O(log D) shard index, TTL key cache & snapshot hash check."""
        if not enable_temporal_gate:
            # S13 ablation mode: bypasses temporal PitR and stale_after gating while keeping crypto check
            latest = bundle.ledger.latest_asserted_record(concept_path)
            if latest is None or latest.delta_type == DeltaType.REVOKE:
                return 0, "no_valid_signed_delta", None
            disk_digest = compute_node_digest(node_on_disk)
            if node_on_disk.frontmatter.content_sha256 != disk_digest or latest.concept_content_sha256 != disk_digest:
                return 0, "inline_tamper_detected_sha256_mismatch", None
            res = verify_delta_with_manifest(
                bundle.manifest, bundle.dns_txt_record, latest, node_on_disk.frontmatter.canonical_domain
            )
            if not res.valid:
                return 0, f"crypto_verification_failed:{res.reason}", None
            return 1, "valid_temporal_gate_ablated", node_on_disk

        reconstructed, matched_delta = bundle.ledger.reconstruct_at(
            concept_path,
            target_dt,
            manifest=bundle.manifest,
            dns_txt_record=bundle.dns_txt_record,
        )
        if matched_delta is not None and matched_delta.delta_type == DeltaType.REVOKE:
            return 0, f"concept_revoked_at:{matched_delta.effective_from}", None
        if reconstructed is None or matched_delta is None:
            return 0, "no_valid_signed_delta_at_timestamp", None

        latest_asserted = bundle.ledger.latest_asserted_record(concept_path)
        if latest_asserted and matched_delta.delta_id == latest_asserted.delta_id:
            disk_digest = compute_node_digest(node_on_disk)
            if (
                node_on_disk.frontmatter.content_sha256 != disk_digest
                or latest_asserted.concept_content_sha256 != disk_digest
            ):
                return 0, "inline_tamper_detected_sha256_mismatch", None

            res = verify_delta_with_manifest(
                bundle.manifest,
                bundle.dns_txt_record,
                matched_delta,
                node_on_disk.frontmatter.canonical_domain,
            )
            if not res.valid:
                return 0, f"crypto_verification_failed:{res.reason}", None

        if reconstructed.frontmatter.epistemic_status != EpistemicStatus.ASSERTED:
            return (
                0,
                f"epistemic_status_not_asserted:{reconstructed.frontmatter.epistemic_status.value}",
                None,
            )
        if reconstructed.frontmatter.status != "active":
            return 0, f"inactive_status:{reconstructed.frontmatter.status}", None

        if reconstructed.frontmatter.stale_after:
            stale_dt = parse_iso8601(reconstructed.frontmatter.stale_after)
            if target_dt >= stale_dt:
                return 0, f"stale_after_expired:{reconstructed.frontmatter.stale_after}", None

        return 1, "valid_verified_asserted", reconstructed

    def route(
        self,
        bundle: Any,
        query: str,
        *,
        tau: str = "2026-11-16T12:00:00Z",
        m_1: int = 3,
        m_2: int = 12,
        top_k: int = 3,
        fan_out_cap: int = 5,
        temp_tau: float = 0.07,
        hop_decay: float = 0.7,
        lambda_base: float = 0.25,
        delta_penalty: float = 0.02,
        lambda_max: float = 0.60,
        v_max: int = 16,
        top_p: int = 5,
        rejection_threshold: float = 0.25,
        enable_mmr: bool = True,
        enable_temporal_gate: bool = True,
        enable_neighbor_crypto_gate: bool = True,
        enable_index_verification: bool = True,
        reranker: PluggableReranker | None = None,
        auxiliary_noise_tokens: int = 0,
        prefer_live: bool | None = None,
        embedding_model: str | None = None,
    ) -> RoutingResult:
        """Execute Algorithm 1 in O(S + m_1*N_max + (m_2 + B^2*k) log D + B^2*k*C + |T_cand|*V_max)."""
        t0 = time.perf_counter()
        remote_rpc_s = 0.0
        target_dt = parse_iso8601(tau)
        active_embedder = self.get_embedder(
            prefer_live=prefer_live, embedding_model=embedding_model
        )
        active_reranker: PluggableReranker = reranker or HybridLexicalNeuralReranker()

        t_rpc = time.perf_counter()
        cache = self._get_or_build_bundle_cache(bundle, active_embedder)
        if active_embedder.is_live_neural:
            remote_rpc_s += time.perf_counter() - t_rpc
        ontology_groups = cache.ontology_groups

        # Step 1: Asymmetric query representations u_t (RETRIEVAL_QUERY) and q_t (QUESTION_ANSWERING)
        t_rpc = time.perf_counter()
        u_t, q_t = active_embedder.project_both(query, ontology_groups=ontology_groups)
        if active_embedder.is_live_neural:
            remote_rpc_s += time.perf_counter() - t_rpc

        diagnostics: list[SegmentDiagnostic] = []
        rejected_segments: list[dict[str, str]] = []

        # Step 2 (Stage 1 Level 1): Verify domain index.md against shard_merkle_root & route Top-m_1 domains
        verified_dir_indices: list[int] = []
        for d_idx, d_name in enumerate(cache.dir_names):
            if enable_index_verification and hasattr(bundle.ledger, "verify_domain_index"):
                idx_text = bundle.index_summaries.get(f"{d_name}/index.md")
                if idx_text is not None:
                    ok_idx, idx_reason = bundle.ledger.verify_domain_index(
                        d_name, bundle.nodes, idx_text
                    )
                    if not ok_idx:
                        rejected_segments.append(
                            {"concept_path": f"{d_name}/index.md", "reason": idx_reason}
                        )
                        diagnostics.append(
                            SegmentDiagnostic(
                                concept_path=f"{d_name}/index.md",
                                i_valid=0,
                                reason=idx_reason,
                                ssc_score=-999.0,
                                grm_weight=0.0,
                            )
                        )
                        continue
            verified_dir_indices.append(d_idx)

        candidate_domains: list[str] = []
        candidate_seg_indices: list[int] = []
        if verified_dir_indices:
            v_dir_mat = cache.dir_routing_matrix[verified_dir_indices]
            dir_scores = v_dir_mat @ u_t
            eff_m1 = min(len(verified_dir_indices), max(1, m_1))
            # On small curated bundles (<= 6 domains), inspect all verified domains to maximize recall
            if len(verified_dir_indices) <= 6:
                top_local = np.argsort(-dir_scores)
            else:
                top_local = np.argsort(-dir_scores)[:eff_m1]
            for loc_i in top_local:
                d_name = cache.dir_names[verified_dir_indices[int(loc_i)]]
                candidate_domains.append(d_name)
                candidate_seg_indices.extend(cache.dir_to_indices[d_name])

        # Stage 1 Level 2: Score cached YAML node summaries across D_cand (m_1 * N_max) -> Top-m_2
        ranked_pairs: list[tuple[int, float]] = []
        if candidate_seg_indices:
            sub_mat = cache.mu_routing_matrix[candidate_seg_indices]
            sub_scores = sub_mat @ u_t
            local_order = np.argsort(-sub_scores)
            eff_m2 = min(len(local_order), max(m_2, top_k * 2))
            for loc_i in local_order[:eff_m2]:
                ranked_pairs.append(
                    (candidate_seg_indices[int(loc_i)], float(sub_scores[int(loc_i)]))
                )

        # Stage 1 Lazy Governance Check on C_cand
        valid_nodes: dict[str, ConceptNode] = {}
        segment_scores: dict[str, float] = {}
        candidate_nodes_checked = 0

        for idx_seg, coarse_val in ranked_pairs:
            path = cache.ordered_paths[idx_seg]
            candidate_nodes_checked += 1
            node_on_disk = bundle.nodes[path]
            i_valid, reason, recon_node = self._evaluate_segment_governance(
                bundle,
                path,
                node_on_disk,
                target_dt,
                enable_temporal_gate=enable_temporal_gate,
            )
            if i_valid == 0 or recon_node is None:
                segment_scores[path] = float("-inf")
                diagnostics.append(
                    SegmentDiagnostic(
                        concept_path=path,
                        i_valid=0,
                        reason=reason,
                        ssc_score=-999.0,
                        grm_weight=0.0,
                    )
                )
                rejected_segments.append({"concept_path": path, "reason": reason})
                continue

            valid_nodes[path] = recon_node
            segment_scores[path] = coarse_val

        valid_ranked = sorted(
            [(p, s) for p, s in segment_scores.items() if math.isfinite(s)],
            key=lambda item: item[1],
            reverse=True,
        )
        selected_paths = [p for p, _ in valid_ranked[:top_k]]

        # Eq. (3c): Temperature-scaled softmax (tau_temp = 0.07) + Max-scaled gamma_hat in (0, 1]
        grm_weights: dict[str, float] = {}
        gamma_hat: dict[str, float] = {}
        if selected_paths:
            eff_temp = max(1e-4, temp_tau)
            max_s = max(segment_scores[p] for p in selected_paths)
            exps = {
                p: math.exp((segment_scores[p] - max_s) / eff_temp)
                for p in selected_paths
            }
            total_exp = sum(exps.values()) or 1.0
            for p in selected_paths:
                grm_weights[p] = exps[p] / total_exp
            max_gamma = max(grm_weights.values()) or 1.0
            for p in selected_paths:
                gamma_hat[p] = grm_weights[p] / max_gamma

        for path, score in valid_ranked:
            diagnostics.append(
                SegmentDiagnostic(
                    concept_path=path,
                    i_valid=1,
                    reason="valid_verified_asserted",
                    ssc_score=round(score, 4),
                    grm_weight=round(gamma_hat.get(path, 0.0), 4),
                )
            )

        # Step 3 (Stage 2): Fan-Out-Bounded (B) 1-hop & 2-hop Traversal + Mandatory Neighbor Crypto Gate
        neighbors_verified = 0

        def _ensure_valid_neighbor(lnk_path: str) -> ConceptNode | None:
            nonlocal neighbors_verified
            if lnk_path in valid_nodes:
                return valid_nodes[lnk_path]
            if lnk_path in segment_scores:
                return None
            if lnk_path not in bundle.nodes:
                return None
            if not enable_neighbor_crypto_gate:
                # S13 ablation: bypass cryptographic verification on traversed neighbors
                valid_nodes[lnk_path] = bundle.nodes[lnk_path]
                return bundle.nodes[lnk_path]
            neighbors_verified += 1
            iv, n_reason, rnode = self._evaluate_segment_governance(
                bundle,
                lnk_path,
                bundle.nodes[lnk_path],
                target_dt,
                enable_temporal_gate=enable_temporal_gate,
            )
            if iv == 1 and rnode is not None:
                valid_nodes[lnk_path] = rnode
                return rnode
            segment_scores[lnk_path] = float("-inf")
            rejected_segments.append({"concept_path": lnk_path, "reason": f"neighbor:{n_reason}"})
            return None

        traversed_paths: list[str] = list(selected_paths)
        hop1_entries: list[tuple[str, float]] = []
        for seed in selected_paths:
            seed_node = valid_nodes.get(seed)
            if not seed_node:
                continue
            seed_w = gamma_hat.get(seed, 1.0)
            for lnk in seed_node.links[: max(1, fan_out_cap)]:
                if _ensure_valid_neighbor(lnk) is not None:
                    decayed_w = (hop_decay ** 1) * seed_w
                    if lnk not in gamma_hat:
                        gamma_hat[lnk] = decayed_w
                    else:
                        gamma_hat[lnk] = max(gamma_hat[lnk], decayed_w)
                    if lnk not in traversed_paths:
                        traversed_paths.append(lnk)
                        hop1_entries.append((lnk, seed_w))

        for h1, origin_seed_w in hop1_entries:
            h1_node = valid_nodes[h1]
            for h2 in h1_node.links[: max(1, fan_out_cap)]:
                if _ensure_valid_neighbor(h2) is not None:
                    decayed_w2 = (hop_decay ** 2) * origin_seed_w
                    if h2 not in gamma_hat:
                        gamma_hat[h2] = decayed_w2
                    else:
                        gamma_hat[h2] = max(gamma_hat[h2], decayed_w2)
                    if h2 not in traversed_paths:
                        traversed_paths.append(h2)

        candidate_triplets: list[Triplet] = []
        for path in traversed_paths:
            node = valid_nodes[path]
            if not node.triplets:
                node.triplets = extract_triplets_from_node(path, node.frontmatter, node.body)
            candidate_triplets.extend(node.triplets)

        # Step 4 (Stage 3): Scale-Invariant Convex MMR Triplet Ranking (Eq. 4)
        selected_indices: list[int] = []
        selected_mmr_scores: dict[int, float] = {}
        neural_q_sims: np.ndarray = np.zeros(0, dtype=np.float64)

        if candidate_triplets:
            triplet_texts = [
                f"{t.subject} {t.predicate} {t.obj}" for t in candidate_triplets
            ]
            t_rpc = time.perf_counter()
            triplet_mat = active_embedder.embed_batch(
                triplet_texts,
                task_type="RETRIEVAL_DOCUMENT",
                ontology_groups=ontology_groups,
            )
            if active_embedder.is_live_neural:
                remote_rpc_s += time.perf_counter() - t_rpc
            seg_w_vec = np.array(
                [gamma_hat.get(t.concept_path, hop_decay ** 2) for t in candidate_triplets],
                dtype=np.float64,
            )
            neural_q_sims = triplet_mat @ q_t
            sim_plus = np.maximum(0.0, neural_q_sims)
            rel_scores = seg_w_vec * sim_plus

            num_cand = len(candidate_triplets)
            target_count = min(v_max, num_cand)

            if not enable_mmr:
                # S13 ablation: select Top-V_max purely by relevance without MMR redundancy penalty
                order = np.argsort(-rel_scores)[:target_count]
                for idx_r in order:
                    i_int = int(idx_r)
                    selected_indices.append(i_int)
                    selected_mmr_scores[i_int] = float(rel_scores[i_int])
            else:
                pair_sim_mat = triplet_mat @ triplet_mat.T
                available_mask = np.ones(num_cand, dtype=bool)
                running_sim_sum = np.zeros(num_cand, dtype=np.float64)

                for n in range(target_count):
                    lam = min(lambda_max, lambda_base + delta_penalty * n)
                    if n == 0:
                        mmr_vec = rel_scores.copy()
                    else:
                        mmr_vec = (1.0 - lam) * rel_scores - lam * (running_sim_sum / n)
                    mmr_vec[~available_mask] = float("-inf")
                    best_idx = int(np.argmax(mmr_vec))
                    selected_indices.append(best_idx)
                    selected_mmr_scores[best_idx] = float(mmr_vec[best_idx])
                    available_mask[best_idx] = False
                    running_sim_sum += pair_sim_mat[:, best_idx]

        # Step 5 (Stage 4): Pluggable Re-Ranker f_RR, Provenance Serialization & Negative Rejection
        subgraph_vocab = {
            tok
            for t in candidate_triplets
            for tok in TOKEN_RE.findall(f"{t.subject} {t.predicate} {t.obj}".lower())
            if len(tok) > 2
        }
        scored_assertions: list[GroundedAssertion] = []
        for idx in selected_indices:
            t = candidate_triplets[idx]
            prov_text = (
                f"[domain={t.canonical_domain} | status={t.epistemic_status.value} "
                f"| delta={t.delta_id} | valid_from={t.effective_from}] "
                f"{t.subject} {t.predicate.lower()} {t.obj}"
            )
            rr_score = active_reranker.score(
                query,
                prov_text,
                subgraph_vocab=subgraph_vocab,
                ontology_groups=ontology_groups,
                neural_sim=float(neural_q_sims[idx]) if neural_q_sims.size > idx else None,
                is_live_neural=active_embedder.is_live_neural,
                domain_generic_terms=cache.domain_generic_terms,
            )
            seg_w = gamma_hat.get(t.concept_path, hop_decay ** 2)
            scored_assertions.append(
                GroundedAssertion(
                    triplet=t,
                    provenance_text=prov_text,
                    grm_weight=round(seg_w, 4),
                    mmr_score=round(selected_mmr_scores[idx], 4),
                    cross_encoder_score=round(rr_score, 4),
                )
            )

        scored_assertions.sort(
            key=lambda a: (a.cross_encoder_score, a.grm_weight, a.mmr_score),
            reverse=True,
        )

        max_rr = scored_assertions[0].cross_encoder_score if scored_assertions else 0.0
        if not selected_paths:
            abstained = True
            abstention_reason = "No cryptographically verified active concept segments at target timestamp"
            final_assertions: list[GroundedAssertion] = []
        elif not scored_assertions or max_rr < rejection_threshold:
            abstained = True
            abstention_reason = (
                f"Insufficient verified enterprise evidence (max_f_RR={max_rr:.3f} < {rejection_threshold})"
            )
            final_assertions = []
        else:
            abstained = False
            abstention_reason = None
            qualified = [
                a for a in scored_assertions if a.cross_encoder_score >= rejection_threshold
            ] or scored_assertions
            final_assertions = []
            seen_ids: set[int] = set()
            seen_paths: set[str] = set()
            for idx_a, assertion in enumerate(qualified):
                if assertion.triplet.concept_path not in seen_paths:
                    final_assertions.append(assertion)
                    seen_ids.add(idx_a)
                    seen_paths.add(assertion.triplet.concept_path)
                    if len(final_assertions) >= top_p:
                        break
            if len(final_assertions) < top_p:
                for idx_a, assertion in enumerate(qualified):
                    if idx_a not in seen_ids:
                        final_assertions.append(assertion)
                        if len(final_assertions) >= top_p:
                            break

        grounded_context = "\n".join(a.provenance_text for a in final_assertions)
        latency_ms = max(0.05, (time.perf_counter() - t0 - remote_rpc_s) * 1000.0)

        full_repo_tokens = cache.base_repo_tokens + auxiliary_noise_tokens
        routed_tokens = count_tokens(grounded_context)
        reduction_pct = (
            ((full_repo_tokens - routed_tokens) / full_repo_tokens) * 100.0
            if full_repo_tokens > 0
            else 0.0
        )

        return RoutingResult(
            query=query,
            tau=tau,
            abstained=abstained,
            abstention_reason=abstention_reason,
            selected_segments=selected_paths,
            segment_diagnostics=diagnostics,
            assertions=final_assertions,
            grounded_context=grounded_context,
            full_repo_tokens=full_repo_tokens,
            routed_tokens=routed_tokens,
            token_reduction_pct=round(reduction_pct, 2),
            point_in_time_latency_ms=round(latency_ms, 3),
            rejected_segments=rejected_segments,
            embedding_backend=active_embedder.backend_description,
            embedding_rpc_latency_ms=round(remote_rpc_s * 1000.0, 3),
            candidate_domains=candidate_domains,
            candidate_nodes_checked=candidate_nodes_checked,
            neighbors_verified=neighbors_verified,
            reranker_name=active_reranker.name,
        )
