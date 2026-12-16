"""Algorithm 1: OKF-Gov Three-Stage Deterministic Retrieval (index.md + 1-2 hop -> Fail-Closed Gate -> Pluggable Reranker)."""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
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
from okf_gov.core.ledger import (
    compute_node_digest,
    domain_for_concept_path,
    serialize_concept_markdown,
)
from okf_gov.core.models import (
    ConceptNode,
    LoadedOkfBundle,
    TemporalDeltaRecord,
    compute_trust_tier,
    extract_primary_verifier,
)
from okf_gov.core.paths import resolve_okf_path
from okf_gov.core.security import detect_prompt_injection, strip_zero_width

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")

STOPWORDS = {
    "the", "and", "for", "with", "what", "when", "was", "were", "are", "how",
    "does", "that", "this", "from", "into", "about", "which", "their", "still",
    "since", "qualify", "terms", "policy", "rules", "rule", "corporate", "my",
    "compare", "required", "require", "minimum", "maximum", "current", "active",
    "account", "can", "between", "all", "under", "please", "tell", "review",
    "reviews", "feedback", "independent", "public", "critique", "opinion",
    "has", "have", "our", "your", "company", "meet", "meets", "usd",
}


def count_tokens(text: str) -> int:
    """Estimate LLM prompt token count (~1.15 tokens per word / symbol piece)."""
    if not text.strip():
        return 0
    pieces = re.findall(r"\w+|[^\w\s]", text)
    return max(1, int(math.ceil(len(pieces) * 1.15)))


def _stem(tok: str) -> str:
    return tok[:-1] if len(tok) > 4 and tok.endswith("s") else tok


def _tokenize_content(text: str) -> set[str]:
    return {
        _stem(tok.lower())
        for tok in TOKEN_RE.findall(strip_zero_width(text))
        if len(tok) > 2 and tok.lower() not in STOPWORDS
    }


class _DiskEmbeddingCache:
    """Thread-safe persistent SQLite + in-memory LRU cache for Cloud neural embeddings."""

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
    """Cloud-first model-agnostic dense embedder (Agents Platform / Gemini API / Local / offline unit-test fallback)."""

    DIM = 384
    VERTEX_BATCH_SIZE = 32

    def __init__(
        self,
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
        self.embedding_model = "okf-offline-hash-embed-384"
        self.backend_description = "offline_deterministic (okf-offline-hash-embed-384)"
        self._genai_client: genai.Client | None = None
        self._local_base_url: str | None = None
        self._local_api_key: str | None = None
        self._single_item_only: bool = "gemini-embedding-2" in self._target_model.lower()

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
                self.backend_description = f"gemini_api ({self.embedding_model} [{self.DIM}d])"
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

    def _embed_offline(self, text: str) -> np.ndarray:
        vec = np.zeros(self.DIM, dtype=np.float64)
        tokens = [tok.lower() for tok in TOKEN_RE.findall(strip_zero_width(text))]
        for tok in tokens:
            stemmed = _stem(tok)
            for item, weight in ((tok, 2.0), (stemmed, 1.5)):
                digest = hashlib.blake2b(item.encode("utf-8"), digest_size=4).digest()
                idx = int.from_bytes(digest, "big") % self.DIM
                sign = 1.0 if (idx % 2 == 0) else -1.0
                vec[idx] += weight * sign
            if len(stemmed) >= 3:
                for i in range(len(stemmed) - 2):
                    gram = stemmed[i : i + 3]
                    g_digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=4).digest()
                    g_idx = int.from_bytes(g_digest, "big") % self.DIM
                    vec[g_idx] += 0.45
        norm = np.linalg.norm(vec)
        if norm > 0.0:
            vec /= norm
        return vec

    def _embed_missing_local_endpoint(self, missing: list[str]) -> list[tuple[str, np.ndarray]]:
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

        def _normalize(values: Any) -> np.ndarray:
            arr = np.array(values, dtype=np.float64)
            norm = np.linalg.norm(arr)
            if norm > 0.0:
                arr /= norm
            return arr

        def _embed_single(txt: str) -> tuple[str, np.ndarray]:
            last_exc: Exception | None = None
            for attempt in range(5):
                try:
                    resp = client.models.embed_content(
                        model=self.embedding_model,
                        contents=txt,
                        config=cfg_obj,
                    )
                    return txt, _normalize(resp.embeddings[0].values)
                except Exception as exc:
                    last_exc = exc
                    time.sleep(min(8.0, 0.4 * (2**attempt)))
            assert last_exc is not None
            raise last_exc

        def _embed_chunk(chunk: list[str]) -> list[tuple[str, np.ndarray]]:
            if self._single_item_only or len(chunk) == 1:
                if len(chunk) == 1:
                    return [_embed_single(chunk[0])]
                with ThreadPoolExecutor(max_workers=min(12, len(chunk))) as pool:
                    return list(pool.map(_embed_single, chunk))
            for attempt in range(3):
                try:
                    resp = client.models.embed_content(
                        model=self.embedding_model,
                        contents=chunk,
                        config=cfg_obj,
                    )
                    if len(resp.embeddings) != len(chunk):
                        self._single_item_only = True
                        with ThreadPoolExecutor(max_workers=min(12, len(chunk))) as pool:
                            return list(pool.map(_embed_single, chunk))
                    return [
                        (txt, _normalize(resp.embeddings[idx].values))
                        for idx, txt in enumerate(chunk)
                    ]
                except Exception:
                    if attempt < 2:
                        time.sleep(0.5 * (2**attempt))
                        continue
                    with ThreadPoolExecutor(max_workers=min(12, len(chunk))) as pool:
                        return list(pool.map(_embed_single, chunk))
            return []

        results: list[tuple[str, np.ndarray]] = []
        step = 48 if self._single_item_only else self.VERTEX_BATCH_SIZE
        for start in range(0, len(missing), step):
            results.extend(_embed_chunk(missing[start : start + step]))
        return results

    def embed_batch(
        self, texts: list[str], *, task_type: str = "RETRIEVAL_DOCUMENT"
    ) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.DIM), dtype=np.float64)

        if not self.is_live_neural:
            return np.vstack([self._embed_offline(t) for t in texts])

        out: list[np.ndarray | None] = [None] * len(texts)
        missing_by_text: dict[str, list[int]] = {}
        for idx, txt in enumerate(texts):
            cached = self._cache.get(self.embedding_model, task_type, self.DIM, txt)
            if cached is not None:
                out[idx] = cached
            else:
                missing_by_text.setdefault(txt, []).append(idx)

        if missing_by_text:
            missing_list = list(missing_by_text.keys())
            try:
                computed = (
                    self._embed_missing_local_endpoint(missing_list)
                    if self.is_local_endpoint
                    else self._embed_missing_vertex(missing_list, task_type)
                )
                self._cache.put_many(self.embedding_model, task_type, self.DIM, computed)
                for txt, vec in computed:
                    for pos in missing_by_text[txt]:
                        out[pos] = vec
            except Exception:
                # Fail gracefully to offline vector only if cloud RPC fails unexpectedly
                for txt, positions in missing_by_text.items():
                    fallback = self._embed_offline(txt)
                    for pos in positions:
                        out[pos] = fallback

        return np.vstack([v if v is not None else np.zeros(self.DIM) for v in out])

    def embed(self, text: str, *, task_type: str = "RETRIEVAL_QUERY") -> np.ndarray:
        return self.embed_batch([text], task_type=task_type)[0]


class CandidateReranker(Protocol):
    """Pluggable model-agnostic Stage 3 re-ranker interface f_RR(query, candidates) -> list[float]."""

    name: str

    def score_batch(self, query: str, candidates: list[str]) -> list[float]:
        """Return relevance scores in [0.0, 1.0] aligned 1-to-1 with ``candidates``."""
        ...


class OfflineLexicalFallbackReranker:
    """Explicitly labeled offline lexical fallback re-ranker for zero-network unit tests (Section 3.2)."""

    name = "offline_lexical_fallback"

    def score_batch(self, query: str, candidates: list[str]) -> list[float]:
        if not candidates:
            return []
        q_tokens = _tokenize_content(query)
        if not q_tokens:
            return [0.0] * len(candidates)

        cand_token_sets = [_tokenize_content(c) for c in candidates]
        n_cands = len(candidates)
        df: dict[str, int] = {}
        for tset in cand_token_sets:
            for t in tset:
                df[t] = df.get(t, 0) + 1

        # Compute title/header token sets (first line of each candidate)
        title_token_sets = [_tokenize_content(c.splitlines()[0] if c else "") for c in candidates]

        scores: list[float] = []
        for idx, text in enumerate(candidates):
            if detect_prompt_injection(text):
                scores.append(0.0)
                continue
            c_tokens = cand_token_sets[idx]
            if not c_tokens:
                scores.append(0.0)
                continue
            overlap = q_tokens & c_tokens
            if not overlap:
                scores.append(0.0)
                continue

            # Title precision: fraction of candidate title tokens present in the query
            t_tokens = title_token_sets[idx]
            title_hits = q_tokens & t_tokens
            title_coverage = len(title_hits) / max(1, len(t_tokens)) if t_tokens else 0.0

            # Distinctive-token IDF overlap (rare terms in candidate pool carry higher weight)
            matched_idf = sum(
                math.log((n_cands + 2.0) / (df.get(t, 0) + 1.0)) + 0.4 for t in overlap
            )
            # Saturate denominator around 4-5 core query concepts so conversational conflict queries
            # mentioning rumor/critique text still score high when the target concept matches cleanly
            sorted_q_idfs = sorted(
                (math.log((n_cands + 2.0) / (df.get(t, 0) + 1.0)) + 0.4 for t in q_tokens),
                reverse=True,
            )
            core_q_idf = sum(sorted_q_idfs[: min(5, len(sorted_q_idfs))])
            idf_recall = min(1.0, matched_idf / max(1e-6, core_q_idf))

            # Penalize candidates that only match generic/high-DF words (e.g., "credit", "ratio")
            # without matching at least one distinctive title/entity term
            distinctive_overlap = [t for t in overlap if df.get(t, 0) <= max(2, (n_cands * 2) // 3)]
            if not distinctive_overlap and title_coverage < 0.45:
                score = min(0.25, 0.35 * idf_recall)
            else:
                score = 0.55 * idf_recall + 0.45 * title_coverage
            scores.append(round(max(0.0, min(1.0, score)), 4))
        return scores


class EmbeddingSimilarityReranker:
    """Cloud-first lightweight dense embedding re-ranker using cached Agents Platform embeddings."""

    def __init__(self, embedder: SemanticEmbedder) -> None:
        self._embedder = embedder
        self.name = f"cloud_embedding_reranker ({embedder.embedding_model})"

    def score_batch(self, query: str, candidates: list[str]) -> list[float]:
        if not candidates:
            return []
        q_vec = self._embedder.embed(query, task_type="RETRIEVAL_QUERY")
        c_mat = self._embedder.embed_batch(candidates, task_type="RETRIEVAL_DOCUMENT")
        sims = c_mat @ q_vec
        scores: list[float] = []
        for idx, text in enumerate(candidates):
            if detect_prompt_injection(text):
                scores.append(0.0)
            else:
                scores.append(round(max(0.0, min(1.0, float(sims[idx]))), 4))
        return scores


class AgentsPlatformBatchReranker:
    """Cloud-first single-call batch re-ranker powered by Agents Platform LLMs (zero local ML deps).

    Evaluates all Stage 2 verified candidates in one structured JSON call (`temperature=0.0`),
    producing calibrated relevance scores in [0.0, 1.0] for deterministic Negative Rejection.
    """

    def __init__(
        self,
        *,
        model_name: str | None = None,
        fallback_embedder: SemanticEmbedder | None = None,
    ) -> None:
        cfg = load_llm_config()
        self.model_name = (model_name or cfg.model).strip()
        self.name = f"agents_platform_batch_reranker ({self.model_name})"
        self._fallback = (
            EmbeddingSimilarityReranker(fallback_embedder)
            if fallback_embedder is not None
            else OfflineLexicalFallbackReranker()
        )

    def score_batch(self, query: str, candidates: list[str]) -> list[float]:
        if not candidates:
            return []
        numbered = "\n\n".join(
            f"[{i}] {cand[:1200]}" for i, cand in enumerate(candidates)
        )
        prompt = (
            "You are a strict relevance re-ranker for an enterprise Single Source of Truth.\n"
            "Score how directly each numbered CANDIDATE answers the QUERY on a 0.0 to 1.0 scale.\n"
            "- Use >= 0.60 ONLY if the candidate directly addresses the specific entity, policy, metric, "
            "or relation asked in the QUERY.\n"
            "- Use <= 0.20 if the candidate is about a DIFFERENT product, unrelated domain, or does NOT "
            "contain evidence for the asked subject (so the system can trigger Negative Rejection).\n"
            "Return ONLY valid JSON: {\"scores\": [float, ...]} with exact length "
            f"{len(candidates)}.\n\n"
            f"QUERY: {query}\n\n"
            f"CANDIDATES:\n{numbered}"
        )
        try:
            raw = generate_live_text(
                prompt,
                model_name=self.model_name,
                temperature=0.0,
                max_tokens=4096,
                json_mode=True,
            )
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
            match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if match:
                cleaned = match.group(0)
            parsed = json.loads(cleaned)
            raw_scores = parsed.get("scores", [])
            if isinstance(raw_scores, list) and len(raw_scores) == len(candidates):
                scores: list[float] = []
                for idx, val in enumerate(raw_scores):
                    if detect_prompt_injection(candidates[idx]):
                        scores.append(0.0)
                    else:
                        scores.append(round(max(0.0, min(1.0, float(val))), 4))
                return scores
        except Exception:
            pass
        return self._fallback.score_batch(query, candidates)


@dataclass
class GroundedPassage:
    """Verified canonical snapshot passing Stage 2 gate I_valid(v, tau) and Stage 3 re-ranking."""

    concept_path: str
    title: str
    canonical_domain: str
    delta_id: str
    effective_from: str
    verified_by: str
    reranker_score: float
    hop_distance: int
    provenance_header: str
    content: str
    node: ConceptNode
    trust_tier: str = "unverified"
    forwarded_from: str | None = None


@dataclass
class SegmentDiagnostic:
    """Per-candidate Stage 2 governance gate diagnostic trace."""

    concept_path: str
    i_valid: int
    reason: str
    hop_distance: int
    reranker_score: float = 0.0
    forwarded_to: str | None = None


@dataclass
class RoutingResult:
    """Full output of Algorithm 1 (Three-Stage Deterministic Retrieval)."""

    query: str
    tau: str
    abstained: bool
    abstention_reason: str | None
    selected_segments: list[str]
    candidate_domains: list[str]
    seed_concepts: list[str]
    candidate_nodes_checked: int
    neighbors_verified: int
    segment_diagnostics: list[SegmentDiagnostic]
    passages: list[GroundedPassage]
    grounded_context: str
    full_repo_tokens: int
    routed_tokens: int
    token_reduction_pct: float
    point_in_time_latency_ms: float
    embedding_rpc_latency_ms: float = 0.0
    reranker_latency_ms: float = 0.0
    rejected_segments: list[dict[str, str]] = field(default_factory=list)
    embedding_backend: str = ""
    reranker_name: str = ""


@dataclass
class _CachedNavIndex:
    """Cached Stage 1 progressive-disclosure embeddings over root & directory index.md entries."""

    head_hash: str
    node_count: int
    dir_names: list[str]
    dir_texts: list[str]
    dir_matrix: np.ndarray
    ordered_paths: list[str]
    path_to_dir: dict[str, str]
    dir_to_indices: dict[str, list[int]]
    entry_matrix: np.ndarray
    full_repo_tokens: int


class ThreeStageDeterministicRetriever:
    """Implements Algorithm 1 (Section 3.2): Structural Navigation -> Fail-Closed Gate -> Re-Ranking."""

    def __init__(
        self,
        embedder: SemanticEmbedder | None = None,
        *,
        reranker: CandidateReranker | None = None,
        prefer_live: bool | None = None,
        embedding_model: str | None = None,
    ) -> None:
        self._custom_embedder = embedder is not None
        self._custom_reranker = reranker
        self.embedder = embedder or SemanticEmbedder(
            prefer_live=prefer_live, embedding_model=embedding_model
        )
        self._embedders: dict[tuple[bool, str], SemanticEmbedder] = {}
        self._cache_lock = threading.RLock()
        self._nav_cache: dict[tuple[str, str], _CachedNavIndex] = {}

    def get_embedder(
        self,
        prefer_live: bool | None = None,
        embedding_model: str | None = None,
    ) -> SemanticEmbedder:
        if prefer_live is None and embedding_model is None and self._custom_embedder:
            return self.embedder
        cfg = load_llm_config()
        use_live = (
            prefer_live
            if prefer_live is not None
            else (cfg.default_mode == LlmExecutionMode.LIVE)
        )
        target_model = (embedding_model or cfg.embedding_model).strip()
        key = (use_live, target_model if use_live else "offline")
        with self._cache_lock:
            existing = self._embedders.get(key)
            if existing is None:
                existing = SemanticEmbedder(
                    prefer_live=use_live,
                    embedding_model=target_model if use_live else None,
                )
                self._embedders[key] = existing
            return existing

    def resolve_reranker(
        self,
        *,
        reranker: CandidateReranker | None = None,
        prefer_live: bool | None = None,
        model_name: str | None = None,
        embedder: SemanticEmbedder | None = None,
    ) -> CandidateReranker:
        if reranker is not None:
            return reranker
        if self._custom_reranker is not None:
            return self._custom_reranker
        cfg = load_llm_config()
        use_live = (
            prefer_live
            if prefer_live is not None
            else (cfg.default_mode == LlmExecutionMode.LIVE)
        )
        if use_live:
            return AgentsPlatformBatchReranker(
                model_name=model_name or cfg.model,
                fallback_embedder=embedder,
            )
        return OfflineLexicalFallbackReranker()

    def _get_or_build_nav_index(
        self, bundle: LoadedOkfBundle, active_embedder: SemanticEmbedder
    ) -> _CachedNavIndex:
        domain = bundle.manifest.canonical_domain
        cache_key = (f"{domain}:{bundle.bundle_dir}", active_embedder.embedding_model)
        head_hash = bundle.ledger.head_hash
        node_count = len(bundle.nodes)

        with self._cache_lock:
            cached = self._nav_cache.get(cache_key)
            if (
                cached is not None
                and cached.head_hash == head_hash
                and cached.node_count == node_count
            ):
                return cached

        ordered_paths = sorted(bundle.nodes.keys())
        path_to_dir: dict[str, str] = {}
        dir_to_indices: dict[str, list[int]] = {}
        entry_texts: list[str] = []
        full_repo_tokens = 0

        for idx, path in enumerate(ordered_paths):
            node = bundle.nodes[path]
            dir_name = domain_for_concept_path(path)
            path_to_dir[path] = dir_name
            dir_to_indices.setdefault(dir_name, []).append(idx)
            summary = bundle.index_summaries.get(
                path,
                f"{node.frontmatter.title or path} ({node.frontmatter.type}) "
                f"tags: {', '.join(node.frontmatter.tags)}",
            )
            entry_texts.append(summary)
            full_repo_tokens += count_tokens(serialize_concept_markdown(node))

        dir_names = sorted(dir_to_indices.keys())
        dir_texts: list[str] = []
        for d in dir_names:
            dir_idx_text = bundle.index_summaries.get(f"{d}/index.md")
            if dir_idx_text:
                dir_texts.append(dir_idx_text[:1500])
            else:
                sample_entries = [entry_texts[i] for i in dir_to_indices[d][:12]]
                dir_texts.append(f"Directory {d}: " + "; ".join(sample_entries))

        dir_matrix = active_embedder.embed_batch(dir_texts, task_type="RETRIEVAL_DOCUMENT")
        entry_matrix = active_embedder.embed_batch(entry_texts, task_type="RETRIEVAL_DOCUMENT")

        built = _CachedNavIndex(
            head_hash=head_hash,
            node_count=node_count,
            dir_names=dir_names,
            dir_texts=dir_texts,
            dir_matrix=dir_matrix,
            ordered_paths=ordered_paths,
            path_to_dir=path_to_dir,
            dir_to_indices=dir_to_indices,
            entry_matrix=entry_matrix,
            full_repo_tokens=full_repo_tokens,
        )
        with self._cache_lock:
            self._nav_cache[cache_key] = built
        return built

    def navigate_stage1(
        self,
        bundle: LoadedOkfBundle,
        query: str,
        *,
        active_embedder: SemanticEmbedder,
        top_domains: int = 3,
        top_seeds: int = 4,
        max_hops: int = 2,
        max_candidates: int = 16,
    ) -> tuple[list[str], list[str], dict[str, int], int, float]:
        """Stage 1: Hierarchical ``index.md`` progressive disclosure + 1-2 hop Markdown link expansion."""
        t_emb0 = time.perf_counter()
        nav = self._get_or_build_nav_index(bundle, active_embedder)
        if not nav.ordered_paths:
            return [], [], {}, 0, 0.0

        q_vec = active_embedder.embed(query, task_type="RETRIEVAL_QUERY")
        emb_ms = (time.perf_counter() - t_emb0) * 1000.0

        # Step 1a: Select top directories from index.md summaries (boosted slightly by lexical match)
        q_toks = _tokenize_content(query)
        dir_sims = nav.dir_matrix @ q_vec
        scored_dirs: list[tuple[float, str]] = []
        for idx, d_name in enumerate(nav.dir_names):
            lex = len(q_toks & _tokenize_content(nav.dir_texts[idx])) / max(1, len(q_toks))
            score = float(dir_sims[idx]) + 0.15 * lex
            scored_dirs.append((score, d_name))
        scored_dirs.sort(key=lambda pair: pair[0], reverse=True)
        selected_domains = [d for _, d in scored_dirs[: max(1, min(top_domains, len(scored_dirs)))]]

        # Step 1b: Select Top-k seed concepts V_seed inside selected directories (plus global top-4 safety net)
        candidate_indices: set[int] = set()
        for d_name in selected_domains:
            candidate_indices.update(nav.dir_to_indices.get(d_name, []))

        all_entry_sims = nav.entry_matrix @ q_vec
        if len(all_entry_sims) > 0:
            global_top = np.argsort(all_entry_sims)[::-1][:4]
            candidate_indices.update(int(i) for i in global_top)

        scored_entries: list[tuple[float, str]] = []
        for idx in sorted(candidate_indices):
            path = nav.ordered_paths[idx]
            summary = bundle.index_summaries.get(path, path)
            s_toks = _tokenize_content(summary)
            overlap_cnt = len(q_toks & s_toks)
            lex = overlap_cnt / max(1, min(len(q_toks), len(s_toks) or 1))
            score = float(all_entry_sims[idx]) + 0.45 * lex
            scored_entries.append((score, path))
        scored_entries.sort(key=lambda pair: pair[0], reverse=True)
        seed_paths = [p for _, p in scored_entries[: max(1, min(max(top_seeds, 6), len(scored_entries)))]]

        # Step 1c: Expand 1-hop and 2-hop relative Markdown hyperlinks E
        hop_map: dict[str, int] = {p: 0 for p in seed_paths}
        frontier = list(seed_paths)
        for hop in range(1, max_hops + 1):
            next_frontier: list[str] = []
            for src_path in frontier:
                node = bundle.nodes.get(src_path)
                if node is None:
                    continue
                for target in node.links:
                    if target in bundle.nodes and target not in hop_map:
                        if len(hop_map) >= max_candidates:
                            break
                        hop_map[target] = hop
                        next_frontier.append(target)
                if len(hop_map) >= max_candidates:
                    break
            frontier = next_frontier
            if not frontier or len(hop_map) >= max_candidates:
                break

        return selected_domains, seed_paths, hop_map, nav.full_repo_tokens, emb_ms

    def route(
        self,
        bundle: LoadedOkfBundle,
        query: str,
        *,
        tau: str | None = None,
        top_domains: int = 3,
        top_seeds: int = 4,
        max_hops: int = 2,
        top_p: int = 5,
        tau_rr: float = 0.35,
        reranker: CandidateReranker | None = None,
        prefer_live: bool | None = None,
        model_name: str | None = None,
        embedding_model: str | None = None,
    ) -> RoutingResult:
        """Execute Algorithm 1 (Stages 1, 2, and 3) over ``bundle`` at timestamp ``tau``."""
        from okf_gov.core.config import utc_now_iso

        effective_tau = tau or utc_now_iso()
        active_embedder = self.get_embedder(
            prefer_live=prefer_live, embedding_model=embedding_model
        )
        active_reranker = self.resolve_reranker(
            reranker=reranker,
            prefer_live=prefer_live,
            model_name=model_name,
            embedder=active_embedder,
        )

        # Stage 1 — Structural Navigation (index.md + 1-2 hop link traversal)
        selected_domains, seed_paths, hop_map, full_repo_tokens, emb_ms = self.navigate_stage1(
            bundle,
            query,
            active_embedder=active_embedder,
            top_domains=top_domains,
            top_seeds=top_seeds,
            max_hops=max_hops,
        )

        # Stage 2 — Fail-Closed Cryptographic & Bitemporal Governance Gate (tau) + superseded_by forwarding
        t_pit0 = time.perf_counter()
        diagnostics: list[SegmentDiagnostic] = []
        rejected: list[dict[str, str]] = []
        verified_candidates: list[tuple[str, ConceptNode, TemporalDeltaRecord, int, str | None]] = []
        admitted_paths: set[str] = set()
        neighbors_verified = 0
        max_supersede_hops = 5

        def _read_disk_bytes(cpath: str) -> bytes | str | None:
            if bundle.bundle_dir is not None and (bundle.bundle_dir / cpath).exists():
                return (bundle.bundle_dir / cpath).read_bytes()
            if cpath in bundle.nodes:
                return serialize_concept_markdown(bundle.nodes[cpath])
            return None

        for concept_path, hop_dist in hop_map.items():
            node_at_tau, delta_rec, gate_reason = bundle.ledger.reconstruct_concept_at(
                concept_path,
                effective_tau,
                bundle.manifest,
                bundle_dir=bundle.bundle_dir,
                current_disk_bytes=_read_disk_bytes(concept_path),
            )
            if node_at_tau is None or delta_rec is None:
                if gate_reason.startswith("deprecated_concept:"):
                    raw_target = gate_reason.split(":", 1)[1].strip()
                    visited = [concept_path]
                    cur_path = concept_path
                    forwarded_ok = False
                    fwd_fail_reason = "deprecated_concept_without_successor"
                    for _ in range(max_supersede_hops):
                        if not raw_target:
                            break
                        res = resolve_okf_path(cur_path, raw_target)
                        if res.kind == "external_uri" or res.escaped_root or not res.resolved_posix:
                            fwd_fail_reason = f"superseded_by_invalid_path:{raw_target}"
                            break
                        next_path = res.resolved_posix
                        if next_path in visited:
                            fwd_fail_reason = (
                                f"superseded_by_cycle_detected:{'->'.join(visited + [next_path])}"
                            )
                            break
                        visited.append(next_path)
                        succ_node, succ_delta, succ_reason = bundle.ledger.reconstruct_concept_at(
                            next_path,
                            effective_tau,
                            bundle.manifest,
                            bundle_dir=bundle.bundle_dir,
                            current_disk_bytes=_read_disk_bytes(next_path),
                        )
                        if succ_node is not None and succ_delta is not None:
                            forwarded_ok = True
                            diagnostics.append(
                                SegmentDiagnostic(
                                    concept_path=concept_path,
                                    i_valid=0,
                                    reason=f"forwarded_via_superseded_by:{next_path}",
                                    hop_distance=hop_dist,
                                    forwarded_to=next_path,
                                )
                            )
                            if next_path not in admitted_paths:
                                admitted_paths.add(next_path)
                                if hop_dist > 0:
                                    neighbors_verified += 1
                                verified_candidates.append(
                                    (next_path, succ_node, succ_delta, hop_dist, concept_path)
                                )
                                diagnostics.append(
                                    SegmentDiagnostic(
                                        concept_path=next_path,
                                        i_valid=1,
                                        reason="verified",
                                        hop_distance=hop_dist,
                                    )
                                )
                            break
                        if succ_reason.startswith("deprecated_concept:"):
                            cur_path = next_path
                            raw_target = succ_reason.split(":", 1)[1].strip()
                            fwd_fail_reason = f"superseded_by_chain_terminated:{next_path}"
                            continue
                        fwd_fail_reason = f"superseded_by_target_rejected:{next_path}:{succ_reason}"
                        break
                    if forwarded_ok:
                        continue
                    gate_reason = fwd_fail_reason

                diagnostics.append(
                    SegmentDiagnostic(
                        concept_path=concept_path,
                        i_valid=0,
                        reason=gate_reason,
                        hop_distance=hop_dist,
                    )
                )
                rejected.append({"concept_path": concept_path, "reason": gate_reason})
                continue

            if concept_path in admitted_paths:
                continue
            admitted_paths.add(concept_path)
            if hop_dist > 0:
                neighbors_verified += 1
            verified_candidates.append((concept_path, node_at_tau, delta_rec, hop_dist, None))
            diagnostics.append(
                SegmentDiagnostic(
                    concept_path=concept_path,
                    i_valid=1,
                    reason="verified",
                    hop_distance=hop_dist,
                )
            )

        pit_ms = round((time.perf_counter() - t_pit0) * 1000.0, 3)

        # If Stage 2 rejected all candidates, trigger deterministic Negative Rejection immediately
        if not verified_candidates:
            blocked_summary = "; ".join(
                f"{r['concept_path']} ({r['reason']})" for r in rejected[:5]
            )
            return RoutingResult(
                query=query,
                tau=effective_tau,
                abstained=True,
                abstention_reason=(
                    f"No cryptographically valid active concepts at tau={effective_tau}. "
                    f"Blocked candidates: {blocked_summary or 'none'}"
                ),
                selected_segments=[],
                candidate_domains=selected_domains,
                seed_concepts=seed_paths,
                candidate_nodes_checked=len(hop_map),
                neighbors_verified=neighbors_verified,
                segment_diagnostics=diagnostics,
                passages=[],
                grounded_context="",
                full_repo_tokens=full_repo_tokens,
                routed_tokens=0,
                token_reduction_pct=100.0 if full_repo_tokens > 0 else 0.0,
                point_in_time_latency_ms=pit_ms,
                embedding_rpc_latency_ms=round(emb_ms, 3),
                reranker_latency_ms=0.0,
                rejected_segments=rejected,
                embedding_backend=active_embedder.backend_description,
                reranker_name=active_reranker.name,
            )

        # Stage 3 — Re-Ranking over verified canonical snapshots (f_RR) & Negative Rejection
        domain = bundle.manifest.canonical_domain
        candidate_texts: list[str] = []
        for path, node_at_tau, _, _, _ in verified_candidates:
            title = node_at_tau.frontmatter.title or path
            candidate_texts.append(f"{title} ({path})\n{node_at_tau.body}")

        t_rr0 = time.perf_counter()
        rr_scores = active_reranker.score_batch(query, candidate_texts)
        rr_ms = round((time.perf_counter() - t_rr0) * 1000.0, 3)

        diag_by_path = {d.concept_path: d for d in diagnostics if d.i_valid == 1}
        scored_passages: list[GroundedPassage] = []
        for idx, (path, node_at_tau, delta_rec, hop_dist, fwd_from) in enumerate(verified_candidates):
            score = float(rr_scores[idx]) if idx < len(rr_scores) else 0.0
            if path in diag_by_path:
                diag_by_path[path].reranker_score = score
            t_tier = compute_trust_tier(node_at_tau.frontmatter, at_tau=effective_tau).value
            verified_by = (
                extract_primary_verifier(node_at_tau.frontmatter)
                or delta_rec.approved_by
                or delta_rec.signing_key_id
            )
            header = f"[{domain} | {delta_rec.delta_id} | {delta_rec.effective_from} | {verified_by} | {t_tier}]"
            scored_passages.append(
                GroundedPassage(
                    concept_path=path,
                    title=node_at_tau.frontmatter.title or path,
                    canonical_domain=domain,
                    delta_id=delta_rec.delta_id,
                    effective_from=delta_rec.effective_from,
                    verified_by=verified_by,
                    reranker_score=score,
                    hop_distance=hop_dist,
                    provenance_header=header,
                    content=node_at_tau.body,
                    node=node_at_tau,
                    trust_tier=t_tier,
                    forwarded_from=fwd_from,
                )
            )

        scored_passages.sort(key=lambda p: (p.reranker_score, -p.hop_distance), reverse=True)
        max_score = scored_passages[0].reranker_score if scored_passages else 0.0

        if max_score < tau_rr:
            blocked_note = ""
            if rejected:
                blocked_note = " Blocked candidates: " + "; ".join(
                    f"{r['concept_path']} ({r['reason']})" for r in rejected[:4]
                )
            return RoutingResult(
                query=query,
                tau=effective_tau,
                abstained=True,
                abstention_reason=(
                    f"Negative Rejection: max re-ranker score {max_score:.3f} < threshold {tau_rr:.2f}."
                    f"{blocked_note}"
                ),
                selected_segments=[],
                candidate_domains=selected_domains,
                seed_concepts=seed_paths,
                candidate_nodes_checked=len(hop_map),
                neighbors_verified=neighbors_verified,
                segment_diagnostics=diagnostics,
                passages=[],
                grounded_context="",
                full_repo_tokens=full_repo_tokens,
                routed_tokens=0,
                token_reduction_pct=100.0 if full_repo_tokens > 0 else 0.0,
                point_in_time_latency_ms=pit_ms,
                embedding_rpc_latency_ms=round(emb_ms, 3),
                reranker_latency_ms=rr_ms,
                rejected_segments=rejected,
                embedding_backend=active_embedder.backend_description,
                reranker_name=active_reranker.name,
            )

        admitted = [p for p in scored_passages if p.reranker_score >= tau_rr][:top_p]
        context_blocks = [
            f"{p.provenance_header} ({p.concept_path})\n{p.content}" for p in admitted
        ]
        grounded_context = "\n\n".join(context_blocks)
        routed_tokens = count_tokens(grounded_context)
        reduction_pct = round(
            ((full_repo_tokens - routed_tokens) / max(1, full_repo_tokens)) * 100.0, 2
        )

        return RoutingResult(
            query=query,
            tau=effective_tau,
            abstained=False,
            abstention_reason=None,
            selected_segments=[p.concept_path for p in admitted],
            candidate_domains=selected_domains,
            seed_concepts=seed_paths,
            candidate_nodes_checked=len(hop_map),
            neighbors_verified=neighbors_verified,
            segment_diagnostics=diagnostics,
            passages=admitted,
            grounded_context=grounded_context,
            full_repo_tokens=full_repo_tokens,
            routed_tokens=routed_tokens,
            token_reduction_pct=reduction_pct,
            point_in_time_latency_ms=pit_ms,
            embedding_rpc_latency_ms=round(emb_ms, 3),
            reranker_latency_ms=rr_ms,
            rejected_segments=rejected,
            embedding_backend=active_embedder.backend_description,
            reranker_name=active_reranker.name,
        )


# Backward-compatible alias for clean imports
SelectiveMemoryRouter = ThreeStageDeterministicRetriever
