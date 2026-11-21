"""Algorithm 1: O(S + k log D + k*C) = O(NL) Selective Router, Contrastive Heads, and Vectorized MMR."""

from __future__ import annotations

import hashlib
import math
import os
import re
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import google.auth
import numpy as np
from google import genai
from google.auth.exceptions import DefaultCredentialsError
from google.genai import types

from okf_gov.core.config import LiveLlmProvider, LlmExecutionMode, load_llm_config
from okf_gov.core.crypto import verify_delta_with_manifest
from okf_gov.core.ledger import (
    compute_node_digest,
    extract_triplets_from_node,
    parse_iso8601,
    serialize_concept_markdown,
)
from okf_gov.core.models import ConceptNode, EpistemicStatus, Triplet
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
    """Dynamically induce domain-agnostic semantic bridge clusters from bundle frontmatter & titles.

    Eliminates hardcoded domain synonym lists so healthcare, legal, engineering, or financial
    OKF bundles automatically derive co-occurrence bridges from their own taxonomy.
    """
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
    """Compute domain-agnostic high-DF generic terms via intra-bundle document frequency (IDF).

    Any stemmed token appearing in >= 65% of canonical nodes' titles or tags is treated as
    domain-generic background vocabulary (e.g., 'credit' in a lending repo, 'patient' in a
    clinical repo) with zero hardcoded industry wordlists, while preserving specific metric
    attributes (e.g., 'liquidity', 'lactate', 'dscr') as distinctive.
    """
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


_EMBED_CACHE_LOCK = threading.RLock()
_SHARED_NEURAL_EMBED_CACHE: OrderedDict[tuple[str, str, int, str], np.ndarray] = OrderedDict()
MAX_EMBED_CACHE_ENTRIES = 10_000


def _cache_get_embed(key: tuple[str, str, int, str]) -> np.ndarray | None:
    with _EMBED_CACHE_LOCK:
        val = _SHARED_NEURAL_EMBED_CACHE.get(key)
        if val is not None:
            _SHARED_NEURAL_EMBED_CACHE.move_to_end(key)
        return val


def _cache_put_embed(key: tuple[str, str, int, str], vec: np.ndarray) -> None:
    with _EMBED_CACHE_LOCK:
        _SHARED_NEURAL_EMBED_CACHE[key] = vec
        _SHARED_NEURAL_EMBED_CACHE.move_to_end(key)
        while len(_SHARED_NEURAL_EMBED_CACHE) > MAX_EMBED_CACHE_ENTRIES:
            _SHARED_NEURAL_EMBED_CACHE.popitem(last=False)


class SemanticEmbedder:
    """384-d dense embedder supporting live ``gemini-embedding-2`` (Vertex AI) & offline fallback.

    - **Live mode (``prefer_live=True`` or ``OKF_GOV_LLM_MODE=live``):** Invokes Google Cloud
      Agents Platform / Vertex AI ``gemini-embedding-2`` with Matryoshka ``output_dimensionality=384``
      and asymmetric ``task_type`` conditioning (``RETRIEVAL_QUERY`` for coarse routing,
      ``QUESTION_ANSWERING`` for fine-grained extraction, ``RETRIEVAL_DOCUMENT`` for canonical
      summaries & triplets), cached and batched in single RPCs.
    - **Deterministic mode (``prefer_live=False``):** Fast offline 384-d feature-hashing + ontology
      bridge backbone for sandboxed CI reproducibility.
    - In both modes, constructs rank-192 orthogonal subspace projection heads ``W_u`` and ``W_q``
      such that ``W_u.T @ W_q == 0``, so conflating routing and extraction projections
      (``u_t == q_t``) causes genuine mathematical orthogonality collapse.
    """

    DIM = 384
    HALF_DIM = 192

    def __init__(
        self,
        seed: int = 2026,
        *,
        prefer_live: bool | None = None,
    ) -> None:
        cfg = load_llm_config()
        self.DIM = cfg.embedding_dimensions if cfg.embedding_dimensions >= 64 else 384
        self.HALF_DIM = self.DIM // 2

        rng = np.random.default_rng(seed)
        basis, _ = np.linalg.qr(rng.standard_normal((self.DIM, self.DIM)))
        q_u = basis[:, : self.HALF_DIM]
        q_q = basis[:, self.HALF_DIM :]
        scales_u = np.linspace(1.25, 0.85, self.HALF_DIM)
        scales_q = np.linspace(0.85, 1.25, self.HALF_DIM)
        self.W_u = ((q_u * scales_u) @ q_u.T).astype(np.float64)
        self.W_q = ((q_q * scales_q) @ q_q.T).astype(np.float64)

        use_live = (
            prefer_live
            if prefer_live is not None
            else (cfg.default_mode == LlmExecutionMode.LIVE)
        )
        self.is_live_neural = False
        self.embedding_model = "okf-deterministic-embed-384"
        self.backend_description = "deterministic (okf-deterministic-embed-384)"
        self._genai_client: genai.Client | None = None

        if use_live:
            self._init_live_client(cfg)

    def _init_live_client(self, cfg: Any) -> None:
        ap = cfg.agents_platform
        if cfg.live_provider == LiveLlmProvider.GEMINI_API:
            api_key = os.environ.get(cfg.gemini_api.api_key_env)
            if api_key:
                self._genai_client = genai.Client(api_key=api_key)
                self.is_live_neural = True
                self.embedding_model = cfg.embedding_model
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
                self.embedding_model = cfg.embedding_model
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

    def embed_batch(
        self,
        texts: list[str],
        *,
        task_type: str = "RETRIEVAL_DOCUMENT",
        ontology_groups: list[set[str]] | None = None,
    ) -> np.ndarray:
        """Batch-embed texts into L2-normalized (N, DIM) matrix via gemini-embedding-2 or deterministic."""
        if not texts:
            return np.zeros((0, self.DIM), dtype=np.float64)

        if self.is_live_neural and self._genai_client is not None:
            client = self._genai_client
            cleaned = [strip_zero_width(t).strip() or " " for t in texts]
            missing = list(
                dict.fromkeys(
                    ct
                    for ct in cleaned
                    if _cache_get_embed((self.embedding_model, task_type, self.DIM, ct)) is None
                )
            )
            if missing:
                cfg_obj = types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=self.DIM,
                )

                def _embed_single(raw_txt: str) -> tuple[str, np.ndarray]:
                    resp = client.models.embed_content(
                        model=self.embedding_model,
                        contents=raw_txt,
                        config=cfg_obj,
                    )
                    arr = np.array(resp.embeddings[0].values, dtype=np.float64)
                    norm = np.linalg.norm(arr)
                    if norm > 0.0:
                        arr /= norm
                    return raw_txt, arr

                if len(missing) == 1:
                    k_txt, vec = _embed_single(missing[0])
                    _cache_put_embed((self.embedding_model, task_type, self.DIM, k_txt), vec)
                else:
                    with ThreadPoolExecutor(max_workers=min(16, len(missing))) as pool:
                        for k_txt, vec in pool.map(_embed_single, missing):
                            _cache_put_embed(
                                (self.embedding_model, task_type, self.DIM, k_txt), vec
                            )

            return np.vstack(
                [
                    _cache_get_embed((self.embedding_model, task_type, self.DIM, ct))
                    for ct in cleaned
                ]
            )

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
        """Compute L2-normalized dense vector via gemini-embedding-2 (live) or deterministic backbone."""
        return self.embed_batch(
            [text], task_type=task_type, ontology_groups=ontology_groups
        )[0]

    def project_routing(
        self, text: str, ontology_groups: list[set[str]] | None = None
    ) -> np.ndarray:
        """Compute governed routing vector u_t = normalize(x_t W_u) in subspace S_u."""
        raw = self.embed(
            text, ontology_groups=ontology_groups, task_type="RETRIEVAL_QUERY"
        )
        v = raw @ self.W_u
        n = np.linalg.norm(v)
        return v / n if n > 0.0 else v

    def project_query(
        self, text: str, ontology_groups: list[set[str]] | None = None
    ) -> np.ndarray:
        """Compute semantic extraction vector q_t = normalize(x_t W_q) in subspace S_q (S_q perp S_u)."""
        raw = self.embed(
            text, ontology_groups=ontology_groups, task_type="QUESTION_ANSWERING"
        )
        v = raw @ self.W_q
        n = np.linalg.norm(v)
        return v / n if n > 0.0 else v

    def project_both(
        self, text: str, ontology_groups: list[set[str]] | None = None
    ) -> tuple[np.ndarray, np.ndarray]:
        """Concurrently compute decoupled projections (u_t in S_u, q_t in S_q) in a single RPC wave."""
        if self.is_live_neural and self._genai_client is not None:
            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_u = pool.submit(self.project_routing, text, ontology_groups)
                fut_q = pool.submit(self.project_query, text, ontology_groups)
                return fut_u.result(), fut_q.result()
        return (
            self.project_routing(text, ontology_groups=ontology_groups),
            self.project_query(text, ontology_groups=ontology_groups),
        )

    def transform_for_routing_space(self, vec: np.ndarray) -> np.ndarray:
        """Project an index summary embedding into routing subspace S_u."""
        v = vec @ self.W_u
        n = np.linalg.norm(v)
        return v / n if n > 0.0 else v

    def transform_for_query_space(self, vec: np.ndarray) -> np.ndarray:
        """Project an atomic triplet embedding into extraction subspace S_q."""
        v = vec @ self.W_q
        n = np.linalg.norm(v)
        return v / n if n > 0.0 else v

    def transform_matrix_for_routing_space(self, mat: np.ndarray) -> np.ndarray:
        """Project an (N, DIM) matrix of summary embeddings into S_u with row L2 normalization."""
        if mat.size == 0:
            return mat
        proj = mat @ self.W_u
        norms = np.linalg.norm(proj, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        return proj / norms

    def transform_matrix_for_query_space(self, mat: np.ndarray) -> np.ndarray:
        """Project an (N, DIM) matrix of triplet embeddings into S_q with row L2 normalization."""
        if mat.size == 0:
            return mat
        proj = mat @ self.W_q
        norms = np.linalg.norm(proj, axis=1, keepdims=True)
        norms[norms == 0.0] = 1.0
        return proj / norms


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
    """Hybrid Cross-Encoder scorer f_CE(x_t, text(r)) in [0, 1] using dynamic intra-bundle IDF."""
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

    # Subgraph coverage check enforces Negative Rejection (S2) on unannounced products/entities
    if subgraph_vocab is not None and q_distinctive:
        stemmed_vocab = {_stem(v) for v in subgraph_vocab}
        subgraph_coverage = len(q_distinctive & stemmed_vocab) / len(q_distinctive)
        if subgraph_coverage < 0.45:
            return 0.05

    matched_exact = q_content & a_content
    if not matched_exact:
        if is_live_neural and neural_sim is not None and neural_sim >= 0.48:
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
    """Per-segment governance gate & GRM diagnostic trace."""

    concept_path: str
    i_valid: int
    reason: str
    ssc_score: float
    grm_weight: float


@dataclass
class RoutingResult:
    """Full output of Algorithm 1 including metrics verifying O(NL) and H2 token savings."""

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
    embedding_backend: str = "deterministic (okf-deterministic-embed-384)"
    embedding_rpc_latency_ms: float = 0.0


@dataclass
class _CachedBundleIndex:
    """Incremental per-node & 2-level hierarchical directory routing cache for O(S) Stage 1."""

    head_hash: str
    node_count: int
    ordered_paths: list[str]
    mu_routing_matrix: np.ndarray  # shape (N_seg, DIM) in S_u
    ontology_groups: list[set[str]]
    domain_generic_terms: set[str]
    base_repo_tokens: int
    node_entry_cache: dict[str, tuple[str, np.ndarray, int]]
    dir_names: list[str]
    dir_routing_matrix: np.ndarray  # shape (S_dir, DIM) in S_u
    dir_to_indices: dict[str, list[int]]


class SelectiveMemoryRouter:
    """Implements Algorithm 1: O(S + k log D + k*C) = O(NL) SSC + Lazy Gate + GRM + Vectorized MMR."""

    LAZY_DIAGNOSTIC_EAGER_CAP = 64

    def __init__(
        self,
        embedder: SemanticEmbedder | None = None,
        *,
        prefer_live: bool | None = None,
    ) -> None:
        self._custom_embedder = embedder is not None
        self.embedder = embedder or SemanticEmbedder(prefer_live=prefer_live)
        self._det_embedder: SemanticEmbedder | None = (
            self.embedder if not self.embedder.is_live_neural else None
        )
        self._live_embedder: SemanticEmbedder | None = (
            self.embedder if self.embedder.is_live_neural else None
        )
        self._bundle_cache_lock = threading.RLock()
        self._bundle_cache: dict[tuple[str, str], _CachedBundleIndex] = {}

    def get_embedder(self, prefer_live: bool | None = None) -> SemanticEmbedder:
        """Resolve active SemanticEmbedder (gemini-embedding-2 when prefer_live=True, deterministic otherwise)."""
        if prefer_live is None and self._custom_embedder:
            return self.embedder

        cfg = load_llm_config()
        use_live = (
            prefer_live
            if prefer_live is not None
            else (cfg.default_mode == LlmExecutionMode.LIVE)
        )
        if use_live:
            if self._live_embedder is None:
                self._live_embedder = SemanticEmbedder(prefer_live=True)
            return self._live_embedder

        if self._det_embedder is None:
            self._det_embedder = SemanticEmbedder(prefer_live=False)
        return self._det_embedder

    def _get_or_build_bundle_cache(
        self, bundle: Any, active_embedder: SemanticEmbedder
    ) -> _CachedBundleIndex:
        domain = bundle.manifest.canonical_domain
        cache_key = (domain, active_embedder.embedding_model)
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

        # Incremental per-node update by content_sha256 + summary fingerprint (O(Delta N))
        new_node_cache: dict[str, tuple[str, np.ndarray, int]] = {}
        dirty_paths: list[str] = []
        dirty_summaries: list[str] = []
        dirty_fps: list[str] = []

        for path in ordered_paths:
            node = bundle.nodes[path]
            summary_text = bundle.index_summaries.get(
                path,
                f"{node.frontmatter.title or path} {' '.join(node.frontmatter.tags)}",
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
            raw_dirty_mat = active_embedder.embed_batch(
                dirty_summaries,
                task_type="RETRIEVAL_DOCUMENT",
                ontology_groups=ontology_groups,
            )
            proj_dirty_mat = active_embedder.transform_matrix_for_routing_space(raw_dirty_mat)
            for idx_d, path in enumerate(dirty_paths):
                tok_count = count_tokens(serialize_concept_markdown(bundle.nodes[path]))
                new_node_cache[path] = (dirty_fps[idx_d], proj_dirty_mat[idx_d], tok_count)

        if ordered_paths:
            mu_matrix = np.vstack([new_node_cache[p][1] for p in ordered_paths])
            base_repo_tokens = sum(new_node_cache[p][2] for p in ordered_paths)
        else:
            mu_matrix = np.zeros((0, active_embedder.DIM), dtype=np.float64)
            base_repo_tokens = 0

        # Build Level-1 directory routing centroids strictly inside subspace S_u
        dir_to_indices: dict[str, list[int]] = {}
        for idx_p, path in enumerate(ordered_paths):
            parts = Path(path).parts
            dir_key = parts[0] if len(parts) > 1 else ""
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
    ) -> tuple[int, str, ConceptNode | None]:
        """Compute I_valid(v_i, tau) in {0, 1} via O(log D) index & snapshot hash check."""
        reconstructed, matched_delta = bundle.ledger.reconstruct_at(
            concept_path,
            target_dt,
            manifest=bundle.manifest,
            dns_txt_record=bundle.dns_txt_record,
        )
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
        top_k: int = 2,
        v_max: int = 16,
        top_p: int = 5,
        w_base: float = 0.1,
        delta_penalty: float = 0.01,
        rejection_threshold: float = 0.25,
        share_projections: bool = False,
        auxiliary_noise_tokens: int = 0,
        prefer_live: bool | None = None,
    ) -> RoutingResult:
        """Execute Algorithm 1 in O(S + k log D + k*C) = O(NL) complexity."""
        t0 = time.perf_counter()
        remote_rpc_s = 0.0
        target_dt = parse_iso8601(tau)
        active_embedder = self.get_embedder(prefer_live)
        t_rpc = time.perf_counter()
        cache = self._get_or_build_bundle_cache(bundle, active_embedder)
        if active_embedder.is_live_neural:
            remote_rpc_s += time.perf_counter() - t_rpc
        ontology_groups = cache.ontology_groups

        # Step 1: Contrastively decoupled projections u_t (S_u) and q_t (S_q).
        # When share_projections=True, conflating u_t := q_t places u_t in S_q (orthogonal to S_u),
        # causing coarse SSC inner products <u_t, mu_i> to collapse naturally to ~0.0.
        t_rpc = time.perf_counter()
        if share_projections:
            q_t = active_embedder.project_query(query, ontology_groups=ontology_groups)
            u_t = q_t
        else:
            u_t, q_t = active_embedder.project_both(query, ontology_groups=ontology_groups)
        if active_embedder.is_live_neural:
            remote_rpc_s += time.perf_counter() - t_rpc

        # Step 2: Stage 1 — True 2-Level Hierarchical Directory Routing + Lazy Top-k Gate
        if (
            len(cache.ordered_paths) > self.LAZY_DIAGNOSTIC_EAGER_CAP
            and len(cache.dir_names) > 2
        ):
            dir_scores = cache.dir_routing_matrix @ u_t
            k_dirs = max(3, min(len(cache.dir_names), max(top_k * 2, 4)))
            top_dir_indices = np.argsort(-dir_scores)[:k_dirs]
            candidate_seg_indices: list[int] = []
            for d_idx in top_dir_indices:
                candidate_seg_indices.extend(cache.dir_to_indices[cache.dir_names[int(d_idx)]])
            sub_mat = cache.mu_routing_matrix[candidate_seg_indices]
            sub_scores = sub_mat @ u_t
            max_coarse_ssc = float(np.max(sub_scores)) if sub_scores.size > 0 else 0.0
            local_order = np.argsort(-sub_scores)
            ranked_pairs = [
                (candidate_seg_indices[int(loc_i)], float(sub_scores[int(loc_i)]))
                for loc_i in local_order
            ]
        else:
            coarse_scores = (
                cache.mu_routing_matrix @ u_t
                if len(cache.ordered_paths) > 0
                else np.zeros(0, dtype=np.float64)
            )
            max_coarse_ssc = float(np.max(coarse_scores)) if coarse_scores.size > 0 else 0.0
            ranked_order = np.argsort(-coarse_scores)
            ranked_pairs = [
                (int(idx_seg), float(coarse_scores[int(idx_seg)]))
                for idx_seg in ranked_order
            ]

        candidate_budget = (
            len(ranked_pairs)
            if len(cache.ordered_paths) <= self.LAZY_DIAGNOSTIC_EAGER_CAP
            else max(top_k * 4, 12)
        )

        valid_nodes: dict[str, ConceptNode] = {}
        segment_scores: dict[str, float] = {}
        diagnostics: list[SegmentDiagnostic] = []
        rejected_segments: list[dict[str, str]] = []
        valid_collected = 0

        for rank_pos, (idx_seg, coarse_val) in enumerate(ranked_pairs):
            path = cache.ordered_paths[idx_seg]

            # On large repositories (> 64 nodes), stop cryptographic checks once Top-k + margin satisfied
            if (
                len(cache.ordered_paths) > self.LAZY_DIAGNOSTIC_EAGER_CAP
                and rank_pos >= candidate_budget
                and valid_collected >= top_k
            ):
                break

            node_on_disk = bundle.nodes[path]
            i_valid, reason, recon_node = self._evaluate_segment_governance(
                bundle, path, node_on_disk, target_dt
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
            valid_collected += 1

        # Detect genuine geometric projection collapse when max coarse SSC score ~ 0.0
        projection_collapsed = len(valid_nodes) > 0 and abs(max_coarse_ssc) < 1e-4

        valid_ranked = sorted(
            [(p, s) for p, s in segment_scores.items() if math.isfinite(s)],
            key=lambda item: item[1],
            reverse=True,
        )
        selected_paths = [] if projection_collapsed else [p for p, _ in valid_ranked[:top_k]]

        # Compute Gated Residual Memory (GRM) softmax weights (Eq. 4) over Top-k segments
        grm_weights: dict[str, float] = {}
        if selected_paths:
            temp = 0.15
            max_s = max(segment_scores[p] for p in selected_paths)
            exps = {
                p: math.exp((segment_scores[p] - max_s) / temp)
                for p in selected_paths
            }
            total_exp = sum(exps.values()) or 1.0
            for p in selected_paths:
                grm_weights[p] = exps[p] / total_exp

        for path, score in valid_ranked:
            diagnostics.append(
                SegmentDiagnostic(
                    concept_path=path,
                    i_valid=1,
                    reason="valid_verified_asserted",
                    ssc_score=round(score, 4),
                    grm_weight=round(grm_weights.get(path, 0.0), 4),
                )
            )

        # Step 3: Stage 2 — Latent Entity Anchoring & Lazy 1-hop/2-hop Subgraph Traversal (KG-RAG)
        def _ensure_valid_neighbor(lnk_path: str) -> ConceptNode | None:
            if lnk_path in valid_nodes:
                return valid_nodes[lnk_path]
            if lnk_path in segment_scores:
                return None
            if lnk_path not in bundle.nodes:
                return None
            iv, _, rnode = self._evaluate_segment_governance(
                bundle, lnk_path, bundle.nodes[lnk_path], target_dt
            )
            if iv == 1 and rnode is not None:
                valid_nodes[lnk_path] = rnode
                return rnode
            segment_scores[lnk_path] = float("-inf")
            return None

        traversed_paths: list[str] = list(selected_paths)
        hop1_candidates: list[str] = []
        for seed in selected_paths:
            seed_node = valid_nodes.get(seed)
            if not seed_node:
                continue
            for lnk in seed_node.links:
                if _ensure_valid_neighbor(lnk) is not None and lnk not in traversed_paths and lnk not in hop1_candidates:
                    hop1_candidates.append(lnk)

        for h1 in hop1_candidates:
            traversed_paths.append(h1)
            h1_node = valid_nodes[h1]
            for h2 in h1_node.links:
                if _ensure_valid_neighbor(h2) is not None and h2 not in traversed_paths:
                    traversed_paths.append(h2)

        candidate_triplets: list[Triplet] = []
        for path in traversed_paths:
            node = valid_nodes[path]
            if not node.triplets:
                node.triplets = extract_triplets_from_node(path, node.frontmatter, node.body)
            candidate_triplets.extend(node.triplets)

        # Step 4: Stage 3 — Vectorized BLAS Iterative MMR Anti-Redundancy Ranking (KG-Rank, Eq. 3)
        selected_indices: list[int] = []
        selected_mmr_scores: dict[int, float] = {}
        neural_q_sims: np.ndarray = np.zeros(0, dtype=np.float64)

        if candidate_triplets:
            triplet_texts = [
                f"{t.subject} {t.predicate} {t.obj}" for t in candidate_triplets
            ]
            t_rpc = time.perf_counter()
            raw_triplet_mat = active_embedder.embed_batch(
                triplet_texts,
                task_type="RETRIEVAL_DOCUMENT",
                ontology_groups=ontology_groups,
            )
            if active_embedder.is_live_neural:
                remote_rpc_s += time.perf_counter() - t_rpc
            triplet_mat = active_embedder.transform_matrix_for_query_space(raw_triplet_mat)
            seg_w_vec = np.array(
                [grm_weights.get(t.concept_path, 0.25) for t in candidate_triplets],
                dtype=np.float64,
            )
            neural_q_sims = triplet_mat @ q_t
            rel_scores = seg_w_vec * neural_q_sims
            pair_sim_mat = triplet_mat @ triplet_mat.T

            num_cand = len(candidate_triplets)
            available_mask = np.ones(num_cand, dtype=bool)
            running_sim_sum = np.zeros(num_cand, dtype=np.float64)

            target_count = min(v_max, num_cand)
            for n in range(target_count):
                w = w_base + delta_penalty * n
                if n == 0:
                    mmr_vec = rel_scores.copy()
                else:
                    mmr_vec = rel_scores - w * (running_sim_sum / n)
                mmr_vec[~available_mask] = float("-inf")
                best_idx = int(np.argmax(mmr_vec))
                selected_indices.append(best_idx)
                selected_mmr_scores[best_idx] = float(mmr_vec[best_idx])
                available_mask[best_idx] = False
                running_sim_sum += pair_sim_mat[:, best_idx]

        # Step 5: Stage 4 — Cross-Encoder Re-Ranking & Provenance Serialization (Eq. 5)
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
            ce = cross_encoder_score(
                query,
                prov_text,
                subgraph_vocab=subgraph_vocab,
                ontology_groups=ontology_groups,
                neural_sim=float(neural_q_sims[idx]) if neural_q_sims.size > idx else None,
                is_live_neural=active_embedder.is_live_neural,
                domain_generic_terms=cache.domain_generic_terms,
            )
            seg_w = grm_weights.get(t.concept_path, 0.25)
            scored_assertions.append(
                GroundedAssertion(
                    triplet=t,
                    provenance_text=prov_text,
                    grm_weight=round(seg_w, 4),
                    mmr_score=round(selected_mmr_scores[idx], 4),
                    cross_encoder_score=round(ce, 4),
                )
            )

        scored_assertions.sort(
            key=lambda a: (a.cross_encoder_score, a.grm_weight, a.mmr_score),
            reverse=True,
        )

        max_ce = scored_assertions[0].cross_encoder_score if scored_assertions else 0.0
        if projection_collapsed:
            abstained = True
            abstention_reason = (
                f"Routing-query projection collapse (max_ssc_score={max_coarse_ssc:.4f})"
            )
            final_assertions: list[GroundedAssertion] = []
        elif not scored_assertions or max_ce < rejection_threshold:
            abstained = True
            abstention_reason = (
                f"Insufficient verified enterprise evidence (max_ce={max_ce:.3f} < {rejection_threshold})"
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
        )
