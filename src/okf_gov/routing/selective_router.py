"""Algorithm 1: OKF-Gov Three-Stage Deterministic Retrieval (index.md + 1-2 hop -> Fail-Closed Gate -> Pluggable Reranker)."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import sqlite3
import threading
import time
import unicodedata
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

from okf_gov.agents.adk_model import evaluate_decisions, generate_live_text
from okf_gov.core.config import (
    LiveLlmProvider,
    LlmExecutionMode,
    load_llm_config,
    log_cloud_runtime_warning,
)

logger = logging.getLogger("okf_gov.routing")
from okf_gov.core.ledger import (
    compute_node_digest,
    domain_for_concept_path,
    parse_iso8601,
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

TOKEN_RE = re.compile(r"\d+(?:\.\d+)+|[a-z0-9_]+")
_MD_SECTION_SPLIT_RE = re.compile(r"(?m)^(?=#{1,4}\s+)")


def _fold_ascii(text: str) -> str:
    """Strip zero-width characters, fold Unicode diacritics to ASCII, and lowercase."""
    stripped = strip_zero_width(text)
    nfkd = unicodedata.normalize("NFKD", stripped)
    return "".join(ch for ch in nfkd if unicodedata.category(ch) != "Mn").lower()


def count_tokens(text: str) -> int:
    """Estimate LLM prompt token count (~1.15 tokens per word / symbol piece)."""
    if not text.strip():
        return 0
    pieces = re.findall(r"\w+|[^\w\s]", text)
    return max(1, int(math.ceil(len(pieces) * 1.15)))


def _tokenize_terms(text: str) -> list[str]:
    """Language-agnostic Unicode alphanumeric tokenizer (zero stopword lists, zero suffix rules)."""
    return [
        tok
        for tok in TOKEN_RE.findall(_fold_ascii(text))
        if len(tok) >= 2 or (tok and tok[0].isdigit())
    ]


def _extract_subwords(terms: list[str]) -> list[str]:
    """Language-agnostic character 4-grams for terms of length >= 5 (handles inflection/compounds)."""
    grams: list[str] = []
    for tok in terms:
        if len(tok) < 5 or re.fullmatch(r"\d+(?:\.\d+)*", tok):
            continue
        padded = f"<{tok}>"
        for i in range(len(padded) - 3):
            grams.append(padded[i : i + 4])
    return grams


def _extract_bigrams(terms: list[str]) -> set[str]:
    """Exact adjacent token bigrams for entity/phrase precision across any language."""
    if len(terms) < 2:
        return set()
    return {f"{terms[i]} {terms[i + 1]}" for i in range(len(terms) - 1)}


def _build_ephemeral_chunks(
    title: str,
    body: str,
    *,
    target_chars: int = 1100,
    overlap_chars: int = 180,
    max_chunks: int = 16,
) -> list[str]:
    """Format-agnostic sliding chunker covering the entire document (never drops middle sections)."""
    clean_body = (body or "").strip()
    if not clean_body:
        return [title] if title else []

    raw_secs = [s.strip() for s in _MD_SECTION_SPLIT_RE.split(clean_body) if s.strip()]
    if not raw_secs:
        raw_secs = [clean_body]

    chunks: list[str] = []
    for sec in raw_secs:
        if len(sec) <= target_chars:
            chunks.append(f"{title}\n{sec}" if title else sec)
            continue
        # Sub-split oversized section (or headingless prose/PDF) along paragraph/line boundaries with overlap
        paras = [p.strip() for p in re.split(r"\n{2,}", sec) if p.strip()]
        if len(paras) <= 1:
            step = max(200, target_chars - overlap_chars)
            for pos in range(0, len(sec), step):
                piece = sec[pos : pos + target_chars].strip()
                if piece:
                    chunks.append(f"{title}\n{piece}" if title else piece)
                if pos + target_chars >= len(sec):
                    break
        else:
            cur: list[str] = []
            cur_len = 0
            for p in paras:
                p_len = len(p)
                if cur and cur_len + p_len + 2 > target_chars:
                    chunk_txt = "\n\n".join(cur).strip()
                    chunks.append(f"{title}\n{chunk_txt}" if title else chunk_txt)
                    # Carry tail overlap
                    tail = chunk_txt[-overlap_chars:].strip() if overlap_chars > 0 else ""
                    cur = [tail, p] if tail else [p]
                    cur_len = len(tail) + p_len + (2 if tail else 0)
                else:
                    cur.append(p)
                    cur_len += p_len + (2 if cur[:-1] else 0)
            if cur:
                chunk_txt = "\n\n".join(cur).strip()
                chunks.append(f"{title}\n{chunk_txt}" if title else chunk_txt)

    if len(chunks) <= max_chunks:
        return chunks
    # Uniform stride across the entire document so beginning, middle, and end are ALL represented
    indices = sorted(
        {int(round(i * (len(chunks) - 1) / max(1, max_chunks - 1))) for i in range(max_chunks)}
    )
    return [chunks[i] for i in indices]


def _extract_best_sections(text: str, query: str, max_chars: int = 2600) -> str:
    """Select the highest-BM25-overlap chunks within ``max_chars`` instead of head-truncating (offline fallback)."""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return cleaned

    lines = cleaned.splitlines()
    title_line = lines[0].strip() if lines else ""
    body = "\n".join(lines[1:]).strip() if len(lines) > 1 else ""
    raw_chunks = _build_ephemeral_chunks("", body, target_chars=900, overlap_chars=120, max_chunks=24)
    if len(raw_chunks) <= 1:
        head_budget = (max_chars * 3) // 5
        tail_budget = max(120, max_chars - head_budget - 16)
        return f"{cleaned[:head_budget].rstrip()}\n\n[...]\n\n{cleaned[-tail_budget:].lstrip()}"

    q_terms = set(_tokenize_terms(query))
    q_subs = set(_extract_subwords(list(q_terms)))
    # Compute local IDF across document chunks (functional words appear in every chunk -> low IDF!)
    chunk_term_sets = [set(_tokenize_terms(c)) for c in raw_chunks]
    chunk_sub_sets = [set(_extract_subwords(list(ts))) for ts in chunk_term_sets]
    n_ch = len(raw_chunks)
    df: dict[str, int] = {}
    for ts in chunk_term_sets:
        for t in ts:
            df[t] = df.get(t, 0) + 1

    scored: list[tuple[float, int, str]] = []
    for idx, ch in enumerate(raw_chunks):
        t_ov = q_terms & chunk_term_sets[idx]
        s_ov = q_subs & chunk_sub_sets[idx]
        t_score = sum(math.log((n_ch + 1.0) / (df.get(t, 0) + 0.5)) for t in t_ov)
        s_score = 0.08 * len(s_ov)
        scored.append((t_score + s_score, idx, ch))

    scored.sort(key=lambda item: (item[0], -item[1]), reverse=True)
    chosen_indices: list[int] = []
    budget = max_chars - len(title_line) - 4
    for _, sec_idx, sec_text in scored[:4]:
        cost = len(sec_text) + 4
        if cost <= budget:
            chosen_indices.append(sec_idx)
            budget -= cost
    if not chosen_indices:
        best_sec = scored[0][2]
        remaining = max(200, max_chars - len(title_line) - 4)
        return f"{title_line}\n{best_sec[:remaining]}".strip()

    chosen_indices.sort()
    parts = [title_line] if title_line else []
    parts.extend(raw_chunks[i] for i in chosen_indices)
    return "\n\n".join(parts)[:max_chars]


class _Bm25SubwordIndex:
    """Pure-math, language-agnostic multi-field Okapi BM25+ index over Unicode terms + char 4-grams.

    Zero hardcoded stopword lists and zero suffix stemmers: corpus IDF naturally suppresses
    functional words in any language, while character 4-grams match morphological variants.
    """

    def __init__(
        self,
        docs_fields: list[dict[str, str]],
        *,
        k1: float = 1.5,
        b: float = 0.75,
        delta: float = 0.5,
    ) -> None:
        self.n_docs = len(docs_fields)
        self.k1 = k1
        self.b = b
        self.delta = delta
        self.field_weights: dict[str, float] = {
            "title": 3.0,
            "tags": 2.5,
            "description": 2.0,
            "headings": 1.8,
            "body": 1.0,
        }
        self.term_freqs: list[dict[str, float]] = []
        self.sub_freqs: list[dict[str, float]] = []
        self.bigrams: list[set[str]] = []
        self.title_terms: list[set[str]] = []
        self.meta_terms: list[set[str]] = []
        self.doc_lens: list[float] = []
        self.df: dict[str, int] = {}
        self.sub_df: dict[str, int] = {}

        for fields in docs_fields:
            tf_map: dict[str, float] = {}
            sf_map: dict[str, float] = {}
            seen_terms: set[str] = set()
            seen_subs: set[str] = set()
            doc_len = 0.0
            t_set: set[str] = set()
            m_set: set[str] = set()
            bg_set: set[str] = set()

            for fname, weight in self.field_weights.items():
                raw = fields.get(fname) or ""
                if not raw:
                    continue
                terms = _tokenize_terms(raw)
                subs = _extract_subwords(terms)
                doc_len += len(terms)
                if fname == "title":
                    t_set.update(terms)
                if fname in ("title", "tags", "folder", "description", "headings"):
                    m_set.update(terms)
                if fname in ("title", "description", "body"):
                    bg_set.update(_extract_bigrams(terms))
                for t in terms:
                    tf_map[t] = tf_map.get(t, 0.0) + weight
                    seen_terms.add(t)
                for s in subs:
                    sf_map[s] = sf_map.get(s, 0.0) + (weight * 0.5)
                    seen_subs.add(s)

            # Also include folder name as a high-value metadata match signal
            folder_raw = fields.get("folder") or ""
            if folder_raw:
                f_terms = _tokenize_terms(folder_raw.replace("/", " ").replace("_", " "))
                m_set.update(f_terms)
                for t in f_terms:
                    tf_map[t] = tf_map.get(t, 0.0) + 2.2
                    seen_terms.add(t)

            self.term_freqs.append(tf_map)
            self.sub_freqs.append(sf_map)
            self.bigrams.append(bg_set)
            self.title_terms.append(t_set)
            self.meta_terms.append(m_set)
            self.doc_lens.append(max(1.0, doc_len))
            for t in seen_terms:
                self.df[t] = self.df.get(t, 0) + 1
            for s in seen_subs:
                self.sub_df[s] = self.sub_df.get(s, 0) + 1

        self.avgdl = sum(self.doc_lens) / max(1, self.n_docs)
        self.max_idf = math.log((self.n_docs + 0.5) / 0.5 + 1.0) if self.n_docs > 0 else 1.0

    def _idf(self, df_val: int) -> float:
        return math.log((self.n_docs - df_val + 0.5) / (df_val + 0.5) + 1.0)

    def score_all(self, query: str) -> list[float]:
        """Return raw BM25+ scores (non-negative) aligned 1-to-1 with indexed docs."""
        if self.n_docs == 0:
            return []
        q_terms = _tokenize_terms(query)
        if not q_terms:
            return [0.0] * self.n_docs
        q_unique = list(dict.fromkeys(q_terms))
        q_subs = list(dict.fromkeys(_extract_subwords(q_unique)))
        q_bgs = _extract_bigrams(q_terms)

        scores: list[float] = []
        for i in range(self.n_docs):
            tf_map = self.term_freqs[i]
            sf_map = self.sub_freqs[i]
            dl = self.doc_lens[i]
            denom_norm = self.k1 * (1.0 - self.b + self.b * (dl / max(1.0, self.avgdl)))

            val = 0.0
            for t in q_unique:
                tf = tf_map.get(t, 0.0)
                if tf <= 0.0:
                    continue
                idf = self._idf(self.df.get(t, 0))
                val += idf * (((tf * (self.k1 + 1.0)) / (tf + denom_norm)) + self.delta)

            sub_val = 0.0
            for s in q_subs:
                sf = sf_map.get(s, 0.0)
                if sf <= 0.0:
                    continue
                idf_s = self._idf(self.sub_df.get(s, 0))
                sub_val += idf_s * ((sf * (self.k1 + 1.0)) / (sf + denom_norm))
            val += 0.14 * sub_val

            if q_bgs:
                bg_hits = len(q_bgs & self.bigrams[i])
                if bg_hits > 0:
                    val += 1.5 * bg_hits

            scores.append(val)
        return scores

    def score_calibrated(self, query: str) -> list[float]:
        """Return calibrated [0.0, 1.0] relevance scores suitable for Stage 3 Negative Rejection."""
        if self.n_docs == 0:
            return []
        q_terms = _tokenize_terms(query)
        if not q_terms:
            return [0.0] * self.n_docs
        q_unique = list(dict.fromkeys(q_terms))
        q_subs = _extract_subwords(q_unique)
        q_subs_by_term: dict[str, set[str]] = {
            t: set(_extract_subwords([t])) for t in q_unique if len(t) >= 5
        }
        q_bgs = _extract_bigrams(q_terms)

        # Statistical query term weights: corpus IDF naturally zeroes high-DF function words.
        # Unseen (df==0) tokens keep max_idf weight so out-of-domain queries trigger Negative Rejection!
        term_idfs: dict[str, float] = {}
        for t in q_unique:
            df_val = self.df.get(t, 0)
            term_idfs[t] = self._idf(df_val) if df_val > 0 else self.max_idf

        # Saturate denominator over top-5 highest-IDF query tokens so long conversational queries
        # referencing a policy or claim still score strongly when core entities match.
        sorted_q_idfs = sorted(term_idfs.values(), reverse=True)
        core_denom = sum(sorted_q_idfs[: min(5, len(sorted_q_idfs))]) or 1.0

        # Effective distinctiveness cutoff: terms appearing in <= 65% of docs are considered distinctive;
        # subword 4-grams require a tighter <= 45% threshold so common domain roots (e.g. "policies")
        # never falsely bypass Negative Rejection when the target document is expired/absent.
        distinctive_cap = max(2, int(self.n_docs * 0.65))
        sub_distinctive_cap = max(1, int(self.n_docs * 0.45))
        raw_bm25 = self.score_all(query)

        calibrated: list[float] = []
        for i in range(self.n_docs):
            tf_map = self.term_freqs[i]
            sf_map = self.sub_freqs[i]
            t_set = self.title_terms[i]
            m_set = self.meta_terms[i]

            matched_terms = [t for t in q_unique if tf_map.get(t, 0.0) > 0.0]
            # Check morphological subword matches for OOV query terms (e.g. "modelos" <-> "models", "atualizacoes" <-> "atualizacao").
            # Require the matched 4-grams themselves to be statistically distinctive (sub_df <= sub_distinctive_cap)
            # so ultra-common corpus roots never falsely bypass Negative Rejection.
            morph_hits: list[str] = []
            for t, t_subs in q_subs_by_term.items():
                if t in matched_terms or not t_subs:
                    continue
                dist_hit_subs = [
                    s for s in t_subs
                    if sf_map.get(s, 0.0) > 0.0 and self.sub_df.get(s, 0) <= sub_distinctive_cap
                ]
                if len(dist_hit_subs) >= max(2, int(len(t_subs) * 0.45)):
                    morph_hits.append(t)

            if not matched_terms and not morph_hits:
                calibrated.append(0.0)
                continue

            matched_idf = sum(term_idfs[t] for t in matched_terms) + 0.55 * sum(
                min(self.max_idf * 0.75, term_idfs[t]) for t in morph_hits
            )
            idf_recall = min(1.0, matched_idf / core_denom)

            title_hits = [t for t in (set(matched_terms) | set(morph_hits)) if t in t_set]
            # IDF-weight title & metadata matches so high-DF words (e.g. "policy", "is", "the")
            # contribute near zero regardless of language while rare entities drive precision!
            t_idf_sum = sum(term_idfs.get(t, 0.0) for t in title_hits)
            t_all_idf = sum(
                self._idf(self.df.get(t, 0)) if self.df.get(t, 0) > 0 else self.max_idf
                for t in t_set
            )
            title_cov = (t_idf_sum / max(1e-6, t_all_idf)) if t_set else 0.0

            meta_hit_terms = [t for t in (set(matched_terms) | set(morph_hits)) if t in m_set]
            distinctive_hits = [
                t for t in matched_terms if self.df.get(t, 0) <= distinctive_cap
            ]
            # Only reward metadata hits that are statistically distinctive (rare in corpus)
            dist_meta_idf = sum(
                (term_idfs[t] / max(1e-6, self.max_idf))
                for t in meta_hit_terms
                if self.df.get(t, 0) <= distinctive_cap or t in morph_hits
            )
            meta_bonus = min(0.28, 0.14 * dist_meta_idf)
            distinctive_morph_in_meta = [
                t for t in morph_hits
                if t in m_set or any(
                    sf_map.get(s, 0.0) >= 1.0 and self.sub_df.get(s, 0) <= sub_distinctive_cap
                    for s in q_subs_by_term.get(t, ())
                )
            ]

            # Normalize BM25+ against a query-scaled ceiling (never max_raw, which artificially
            # inflates the least-bad unrelated doc to 1.0 when the real target is absent/expired!).
            bm25_ceiling = max(3.5, core_denom * 1.6)
            bm25_rel = min(1.0, raw_bm25[i] / bm25_ceiling)
            bg_bonus = 0.08 * min(2, len(q_bgs & self.bigrams[i])) if q_bgs else 0.0

            oov_count = sum(1 for t in q_unique if self.df.get(t, 0) == 0 and t not in morph_hits)
            oov_ratio = oov_count / max(1, len(q_unique))

            if not distinctive_hits and not distinctive_morph_in_meta:
                # Only ultra-common corpus terms matched -> guard Negative Rejection!
                score = min(0.24, 0.35 * idf_recall)
            else:
                eff_distinctive = len(distinctive_hits) + len(distinctive_morph_in_meta)
                score = 0.46 * idf_recall + 0.28 * title_cov + 0.20 * bm25_rel + meta_bonus + bg_bonus
                # Guard: if most query terms are unseen OOV entities (>45%) and we matched only 1 distinctive term
                # with no phrase match or high title coverage, dampen so stale/missing-entity queries abstain cleanly.
                if oov_ratio >= 0.45 and eff_distinctive < 2 and title_cov < 0.45 and not bg_bonus:
                    score *= 0.55
                # Guard: when >=3 query tokens are missing (e.g., expired target doc dropped at Stage 2),
                # require at least 2 distinctive matches or a bigram phrase match to cross tau_rr.
                if oov_count >= 3 and eff_distinctive < 2 and not bg_bonus:
                    score = min(score, 0.28)

            calibrated.append(round(max(0.0, min(1.0, score)), 4))
        return calibrated


@dataclass
class QueryPlan:
    """Language-agnostic query plan produced by Decisions API Pass 1 (zero hardcoded language rules)."""

    intent: str = "factual_specific"  # factual_specific | temporal_latest | exploratory_broad | comparative_claim
    intent_confidence: float = 0.0
    needs_recency_ranking: bool = False
    recency_prob: float = 0.0
    is_broad_enumeration: bool = False
    broad_prob: float = 0.0
    seeks_external_perspectives: bool = False
    perspective_prob: float = 0.0
    dir_probs: dict[str, float] = field(default_factory=dict)
    classifier_backend: str = "statistical_default"
    decisions_latency_ms: float = 0.0
    warning: str | None = None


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
        self.last_warning: str | None = None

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
                self._genai_client = genai.Client(
                    api_key=api_key,
                    http_options=types.HttpOptions(timeout=60_000),
                )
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
                    http_options=types.HttpOptions(timeout=60_000),
                )
                self.is_live_neural = True
                self.embedding_model = self._target_model
                self.backend_description = (
                    f"agents_platform ({self.embedding_model} [{self.DIM}d] @ "
                    f"{ap.project_id}/{ap.normalized_location})"
                )
            except DefaultCredentialsError as exc:
                self.is_live_neural = False
                self.last_warning = log_cloud_runtime_warning(
                    "Embeddings", self._target_model, exc, logger=logger
                )

    def _embed_offline(self, text: str) -> np.ndarray:
        vec = np.zeros(self.DIM, dtype=np.float64)
        tokens = _tokenize_terms(text)
        for tok in tokens:
            digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest()
            idx = int.from_bytes(digest, "big") % self.DIM
            sign = 1.0 if (idx % 2 == 0) else -1.0
            vec[idx] += 2.2 * sign
            if len(tok) >= 4:
                padded = f"<{tok}>"
                for i in range(len(padded) - 2):
                    gram = padded[i : i + 3]
                    g_digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=4).digest()
                    g_idx = int.from_bytes(g_digest, "big") % self.DIM
                    vec[g_idx] += 0.4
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
                with ThreadPoolExecutor(max_workers=min(24, len(chunk))) as pool:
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
                        with ThreadPoolExecutor(max_workers=min(24, len(chunk))) as pool:
                            return list(pool.map(_embed_single, chunk))
                    return [
                        (txt, _normalize(resp.embeddings[idx].values))
                        for idx, txt in enumerate(chunk)
                    ]
                except Exception:
                    if attempt < 2:
                        time.sleep(0.5 * (2**attempt))
                        continue
                    with ThreadPoolExecutor(max_workers=min(24, len(chunk))) as pool:
                        return list(pool.map(_embed_single, chunk))
            return []

        results: list[tuple[str, np.ndarray]] = []
        step = 72 if self._single_item_only else self.VERTEX_BATCH_SIZE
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
                self.last_warning = None
                for txt, vec in computed:
                    for pos in missing_by_text[txt]:
                        out[pos] = vec
            except Exception as exc:
                # Fail gracefully to offline vector only if cloud RPC fails unexpectedly
                self.last_warning = log_cloud_runtime_warning(
                    "Embeddings", self.embedding_model, exc, logger=logger
                )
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
    """Pure-math, language-agnostic BM25+ subword fallback re-ranker for zero-network unit tests."""

    name = "offline_lexical_fallback"

    def score_batch(self, query: str, candidates: list[str]) -> list[float]:
        if not candidates:
            return []
        docs_fields: list[dict[str, str]] = []
        for cand in candidates:
            lines = (cand or "").splitlines()
            title = ""
            folder = ""
            tags = ""
            desc = ""
            body_lines: list[str] = []
            for idx, ln in enumerate(lines):
                st = ln.strip()
                if idx == 0 and st.lower().startswith("title:"):
                    title = st.split(":", 1)[1].strip()
                elif idx <= 3 and st.lower().startswith("path:"):
                    # Parse Path / Folder / Effective / Tags metadata line emitted by Stage 2 -> Stage 3
                    for part in st.split("|"):
                        p = part.strip()
                        pl = p.lower()
                        if pl.startswith("folder:"):
                            folder = p.split(":", 1)[1].strip()
                        elif pl.startswith("tags:"):
                            tags = p.split(":", 1)[1].strip()
                        elif pl.startswith("path:"):
                            p_val = p.split(":", 1)[1].strip()
                            if not folder and "/" in p_val:
                                folder = p_val.split("/", 1)[0]
                elif idx <= 4 and st.lower().startswith("description:"):
                    desc = st.split(":", 1)[1].strip()
                elif idx == 0 and not title:
                    title = st
                else:
                    body_lines.append(ln)
            body_txt = "\n".join(body_lines)
            headings = "\n".join(
                ln.strip().lstrip("#").strip()
                for ln in body_lines
                if re.match(r"^\s*#{1,4}\s+\S", ln)
            )
            docs_fields.append(
                {
                    "title": title,
                    "folder": folder,
                    "tags": tags,
                    "description": desc,
                    "headings": headings,
                    "body": body_txt,
                }
            )
        idx_obj = _Bm25SubwordIndex(docs_fields)
        return idx_obj.score_calibrated(query)


class HybridEmbeddingBm25Reranker:
    """Fast cloud hybrid re-ranker fusing neural dense chunk MaxSim + statistical multi-field BM25+."""

    def __init__(self, embedder: SemanticEmbedder) -> None:
        self._embedder = embedder
        self._bm25 = OfflineLexicalFallbackReranker()
        self.name = f"hybrid_embedding_bm25 ({embedder.embedding_model})"

    def score_batch(self, query: str, candidates: list[str]) -> list[float]:
        if not candidates:
            return []
        q_vec = self._embedder.embed(query, task_type="RETRIEVAL_QUERY")
        c_mat = self._embedder.embed_batch(candidates, task_type="RETRIEVAL_DOCUMENT")
        sims = c_mat @ q_vec
        bm25_scores = self._bm25.score_batch(query, candidates)
        out: list[float] = []
        for idx in range(len(candidates)):
            dense_s = max(0.0, min(1.0, float(sims[idx])))
            # Calibrate dense similarity so baseline embedding noise (~0.40-0.50) doesn't bypass tau_rr
            dense_cal = max(0.0, min(1.0, (dense_s - 0.35) / 0.50))
            if self._embedder.is_live_neural:
                score = 0.65 * dense_cal + 0.35 * bm25_scores[idx]
            else:
                score = 0.30 * dense_s + 0.70 * bm25_scores[idx]
            out.append(round(max(0.0, min(1.0, score)), 4))
        return out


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
        return [round(max(0.0, min(1.0, float(sims[idx]))), 4) for idx in range(len(candidates))]


class AgentsPlatformBatchReranker:
    """Cloud batch re-ranker powered by configured `reranker_model` (<=12/batch, max_tokens=8192)."""

    BATCH_SIZE = 12

    def __init__(
        self,
        *,
        model_name: str | None = None,
        fallback_embedder: SemanticEmbedder | None = None,
        query_plan: QueryPlan | None = None,
    ) -> None:
        cfg = load_llm_config()
        self.model_name = (model_name or cfg.resolved_reranker_model).strip()
        self.name = f"agents_platform_batch_reranker ({self.model_name})"
        self._query_plan = query_plan
        self.last_warnings: list[str] = []
        self._fallback: CandidateReranker = (
            HybridEmbeddingBm25Reranker(fallback_embedder)
            if fallback_embedder is not None and fallback_embedder.is_live_neural
            else OfflineLexicalFallbackReranker()
        )

    def _score_chunk(self, query: str, chunk: str) -> list[float]:
        plan_hint = ""
        if self._query_plan is not None:
            plan_hint = (
                f"Detected intent: {self._query_plan.intent} | "
                f"needs_recency_ranking={self._query_plan.needs_recency_ranking} | "
                f"broad_enumeration={self._query_plan.is_broad_enumeration}\n"
            )
        n_items = chunk.count("\n\n[") + 1
        prompt = (
            "You are a strict multilingual relevance re-ranker for a governed Single Source of Truth.\n"
            "Score how directly each numbered CANDIDATE answers, verifies, updates, or refutes the QUERY on a 0.0 to 1.0 scale.\n"
            "Respect verified metadata lines (Title, Path, Folder, Effective date, Tags, Description).\n"
            "- Use >= 0.70 if the candidate directly answers the asked entity/policy/metric, lists a relevant recent release/update "
            "(for broad or latest-update queries, ALL matching recent items MUST score >= 0.75!), OR provides newer/refuting evidence.\n"
            "- Use 0.40 to 0.69 if the candidate provides useful supporting or comparative context.\n"
            "- Use <= 0.20 ONLY if the candidate is from an unrelated domain/subject with NO evidence for the query "
            "(so deterministic Negative Rejection triggers cleanly).\n"
            f"Return ONLY valid JSON: {{\"scores\": [float, ...]}} with exact length {n_items}.\n\n"
            f"{plan_hint}QUERY: {query}\n\nCANDIDATES:\n{chunk}"
        )
        raw = generate_live_text(
            prompt,
            model_name=self.model_name,
            temperature=0.0,
            max_tokens=8192,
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
        if not isinstance(raw_scores, list) or len(raw_scores) != n_items:
            raise ValueError(f"Expected {n_items} scores, got {len(raw_scores) if isinstance(raw_scores, list) else type(raw_scores)}")
        return [round(max(0.0, min(1.0, float(val))), 4) for val in raw_scores]

    def score_batch(self, query: str, candidates: list[str]) -> list[float]:
        if not candidates:
            return []
        batches: list[list[tuple[int, str]]] = []
        for start in range(0, len(candidates), self.BATCH_SIZE):
            batches.append([(start + j, candidates[start + j]) for j in range(min(self.BATCH_SIZE, len(candidates) - start))])

        try:
            scores = [0.0] * len(candidates)
            if len(batches) == 1:
                formatted = "\n\n".join(
                    f"[{local_i}] {_extract_best_sections(txt, query, max_chars=2400)}"
                    for local_i, (_, txt) in enumerate(batches[0])
                )
                batch_scores = self._score_chunk(query, formatted)
                for local_i, (orig_i, _) in enumerate(batches[0]):
                    scores[orig_i] = batch_scores[local_i]
            else:
                def _run_batch(batch_items: list[tuple[int, str]]) -> tuple[list[tuple[int, str]], list[float]]:
                    formatted = "\n\n".join(
                        f"[{local_i}] {_extract_best_sections(txt, query, max_chars=2400)}"
                        for local_i, (_, txt) in enumerate(batch_items)
                    )
                    return batch_items, self._score_chunk(query, formatted)

                with ThreadPoolExecutor(max_workers=min(2, len(batches))) as pool:
                    for batch_items, batch_scores in pool.map(_run_batch, batches):
                        for local_i, (orig_i, _) in enumerate(batch_items):
                            scores[orig_i] = batch_scores[local_i]
            self.last_warnings = []
            return scores
        except Exception as exc:
            self.last_warnings = [
                log_cloud_runtime_warning(
                    "Stage 3 Batch Reranker", self.model_name, exc, logger=logger
                )
            ]
            self.name = f"{self._fallback.name} [fallback from {self.model_name}]"
            return self._fallback.score_batch(query, candidates)


class DecisionsApiReranker:
    """Zero-output-token calibrated Stage 3 reranker powered by the Gemini Decisions API.

    Evaluates all verified Stage 2 candidates in a single prefill pass (<=20 candidates/pass)
    using 4-level ordinal relevance rubrics (`score`) plus optional `noul` refutation/update probes.
    Falls back transparently to `AgentsPlatformBatchReranker` -> `HybridEmbeddingBm25Reranker` -> offline.
    """

    BATCH_SIZE = 20

    def __init__(
        self,
        *,
        model_name: str | None = None,
        fallback_llm_model: str | None = None,
        fallback_embedder: SemanticEmbedder | None = None,
        query_plan: QueryPlan | None = None,
    ) -> None:
        cfg = load_llm_config()
        self.model_name = (model_name or cfg.resolved_decision_model).strip()
        prov_id = cfg.resolved_decision_provider
        if prov_id == "vertex_decisions":
            self.name = f"decisions_api ({self.model_name})"
        else:
            label_target = self.model_name or prov_id
            self.name = f"decision_provider:{prov_id} ({label_target})"
        self._query_plan = query_plan
        self._fallback_llm = AgentsPlatformBatchReranker(
            model_name=fallback_llm_model or cfg.resolved_reranker_model,
            fallback_embedder=fallback_embedder,
            query_plan=query_plan,
        )
        self.last_latency_ms: float = 0.0
        self.last_warnings: list[str] = []

    def _score_subbatch(self, query: str, items: list[tuple[int, str]]) -> dict[int, float]:
        ask_updates = bool(
            self._query_plan is not None
            and (
                self._query_plan.intent in ("comparative_claim", "temporal_latest")
                or self._query_plan.needs_recency_ranking
            )
        )
        seeks_ext = bool(
            self._query_plan is not None and self._query_plan.seeks_external_perspectives
        )
        blocks = [f"QUERY: {query}"]
        if self._query_plan is not None:
            blocks.append(
                f"QUERY_INTENT: {self._query_plan.intent} | "
                f"recency_sensitive={self._query_plan.needs_recency_ranking} | "
                f"broad_enumeration={self._query_plan.is_broad_enumeration} | "
                f"seeks_external_perspectives={seeks_ext}"
            )
        blocks.append("CANDIDATES:")
        questions: dict[str, dict[str, Any]] = {}
        for local_i, (_, cand_text) in enumerate(items):
            blocks.append(f"[C{local_i}]\n{cand_text[:1500]}")
            rel_instructions = (
                f"Rate how directly candidate [C{local_i}] answers, updates, supports, or refutes QUERY. "
                "Use verified metadata (Title, Folder, Effective date, Tags, Description) and content. "
                "For broad or latest-update queries, every matching recent release/item MUST receive level 3."
            )
            if seeks_ext:
                rel_instructions += (
                    " External critiques, community opinions, or third-party commentary requested in QUERY "
                    f"are retrieved in a separate compartment; rate candidate [C{local_i}] solely on how well "
                    "it covers the official/canonical part of QUERY."
                )
            questions[f"cand_{local_i}_rel"] = {
                "type": "score",
                "instructions": rel_instructions,
                "criteria": [
                    "Unrelated domain or topic with no evidence for the query",
                    "Tangentially mentions a broad theme without answering or updating the query",
                    "Useful supporting, comparative, or sibling context relevant to the query",
                    "Directly answers the query, matches requested recent updates/items, or provides critical newer/refuting evidence",
                ],
            }
            if ask_updates:
                questions[f"cand_{local_i}_upd"] = {
                    "type": "noul",
                    "instructions": (
                        f"Does candidate [C{local_i}] announce a newer release, recent update, "
                        "or evidence that updates or refutes a claim or premise in QUERY?"
                    ),
                }

        res = evaluate_decisions("\n\n".join(blocks), questions, model_name=self.model_name)
        answers = res.get("answers", {})
        out: dict[int, float] = {}
        for local_i, (orig_i, _) in enumerate(items):
            ans = answers.get(f"cand_{local_i}_rel") or {}
            raw_score = float(ans.get("score", 0.0))
            norm_score = max(0.0, min(1.0, raw_score / 3.0))
            if ask_updates:
                u_ans = answers.get(f"cand_{local_i}_upd") or {}
                u_prob = float(u_ans.get("noul", 0.0))
                if u_prob >= 0.65 and norm_score >= 0.25:
                    norm_score = max(norm_score, min(1.0, 0.55 + 0.35 * u_prob))
            out[orig_i] = round(norm_score, 4)
        return out

    def score_batch(self, query: str, candidates: list[str]) -> list[float]:
        if not candidates:
            return []
        t0 = time.perf_counter()
        batches = [
            [(start + j, candidates[start + j]) for j in range(min(self.BATCH_SIZE, len(candidates) - start))]
            for start in range(0, len(candidates), self.BATCH_SIZE)
        ]
        try:
            scores = [0.0] * len(candidates)
            for batch in batches:
                batch_map = self._score_subbatch(query, batch)
                for orig_i, val in batch_map.items():
                    scores[orig_i] = val
            self.last_latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            self.last_warnings = []
            return scores
        except Exception as exc:
            self.last_latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            warn_msg = log_cloud_runtime_warning(
                "Stage 3 Decisions Reranker", self.model_name, exc, logger=logger
            )
            fallback_scores = self._fallback_llm.score_batch(query, candidates)
            self.last_warnings = [warn_msg, *getattr(self._fallback_llm, "last_warnings", [])]
            self.name = f"{self._fallback_llm.name} [fallback from {self.model_name}]"
            return fallback_scores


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
    attester_status: str = "none"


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
    query_intent: str = "factual_specific"
    query_intent_confidence: float = 0.0
    needs_recency_ranking: bool = False
    seeks_external_perspectives: bool = False
    decisions_latency_ms: float = 0.0
    pass1_decisions_latency_ms: float = 0.0
    stage1_nav_latency_ms: float = 0.0
    runtime_warnings: list[str] = field(default_factory=list)


@dataclass
class _CachedNavIndex:
    """Cached Stage 1 progressive-disclosure + ephemeral sliding-chunk & BM25+ subword recall index."""

    head_hash: str
    node_count: int
    dir_names: list[str]
    dir_texts: list[str]
    dir_matrix: np.ndarray
    ordered_paths: list[str]
    path_to_index: dict[str, int]
    path_to_dir: dict[str, str]
    dir_to_indices: dict[str, list[int]]
    entry_matrix: np.ndarray
    entry_texts: list[str]
    section_texts: list[str]
    section_node_indices: list[int]
    node_to_section_indices: dict[int, list[int]]
    section_matrix: np.ndarray
    bm25_index: _Bm25SubwordIndex
    dir_bm25_index: _Bm25SubwordIndex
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
        query_plan: QueryPlan | None = None,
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
            if cfg.is_decision_provider_active:
                return DecisionsApiReranker(
                    model_name=cfg.resolved_decision_model or None,
                    fallback_llm_model=model_name or cfg.resolved_reranker_model,
                    fallback_embedder=embedder,
                    query_plan=query_plan,
                )
            return AgentsPlatformBatchReranker(
                model_name=model_name or cfg.resolved_reranker_model,
                fallback_embedder=embedder,
                query_plan=query_plan,
            )
        return OfflineLexicalFallbackReranker()

    def _classify_query_and_dirs(
        self,
        query: str,
        nav: _CachedNavIndex,
        *,
        use_live: bool,
    ) -> QueryPlan:
        """Pass 1: single-pass Decisions API intent + recency + broadness + perspective + dir routing."""
        if not use_live:
            return QueryPlan(classifier_backend="statistical_offline")
        cfg = load_llm_config()
        if not cfg.is_decision_provider_active:
            return QueryPlan(classifier_backend="decisions_disabled")

        # Small-bundle fast path: skip directory-level questions when <=2 folders or <=12 concepts
        # (Pass 2 scores all verified candidates directly; cuts Pass 1 input tokens dramatically!)
        include_dirs = len(nav.dir_names) > 2 and nav.node_count > 12
        if include_dirs:
            dir_lines = [
                f"[D{i}] {d_name}/: {nav.dir_texts[i][:240]}"
                for i, d_name in enumerate(nav.dir_names[:24])
            ]
            shared_input = f"QUERY: {query}\n\nDIRECTORIES:\n" + ("\n".join(dir_lines) if dir_lines else "(none)")
        else:
            shared_input = f"QUERY: {query}"
        questions: dict[str, dict[str, Any]] = {
            "query_intent": {
                "type": "choice",
                "instructions": "Classify the primary intent of the user search QUERY in any language.",
                "criteria": {
                    "factual_specific": "Asks for one specific fact, policy rule, contract clause, or numeric threshold",
                    "temporal_latest": "Asks about the latest, newest, most recent releases, updates, versions, or news",
                    "exploratory_broad": "Asks for a broad overview, summary, panorama, or list across multiple items/topics",
                    "comparative_claim": "Compares multiple entities/options or asks to verify or refute a claim/statement",
                },
            },
            "needs_recency_ranking": {
                "type": "noul",
                "instructions": (
                    "Does QUERY ask for the latest, newest, most recent, or updated items "
                    "where newer effective dates should be prioritized over older records?"
                ),
            },
            "is_broad_enumeration": {
                "type": "noul",
                "instructions": (
                    "Does QUERY ask for multiple items, an overview, or a broad set of updates "
                    "across several documents rather than a single specific answer?"
                ),
            },
            "seeks_external_perspectives": {
                "type": "noul",
                "instructions": (
                    "Does QUERY ask for external reviews, independent critiques, public opinions, "
                    "customer feedback, or third-party counterpoints?"
                ),
            },
        }
        if include_dirs:
            for i, d_name in enumerate(nav.dir_names[:24]):
                questions[f"dir_{i}"] = {
                    "type": "noul",
                    "instructions": (
                        f"Could directory [D{i}] ({d_name}) contain documents relevant to "
                        "answering, updating, or refuting QUERY?"
                    ),
                }

        t0 = time.perf_counter()
        try:
            res = evaluate_decisions(
                shared_input,
                questions,
                model_name=cfg.resolved_decision_model,
            )
            ms = round((time.perf_counter() - t0) * 1000.0, 3)
            answers = res.get("answers", {})
            intent_ans = answers.get("query_intent") or {}
            intent_val = str(intent_ans.get("choice") or "factual_specific")
            intent_conf = float(intent_ans.get("confidence", 0.0))
            rec_prob = float((answers.get("needs_recency_ranking") or {}).get("noul", 0.0))
            broad_prob = float((answers.get("is_broad_enumeration") or {}).get("noul", 0.0))
            persp_prob = float((answers.get("seeks_external_perspectives") or {}).get("noul", 0.0))
            dir_probs: dict[str, float] = {}
            if include_dirs:
                for i, d_name in enumerate(nav.dir_names[:24]):
                    d_ans = answers.get(f"dir_{i}") or {}
                    dir_probs[d_name] = round(float(d_ans.get("noul", 0.0)), 4)

            prov_id = cfg.resolved_decision_provider
            backend_label = (
                f"decisions_api ({cfg.resolved_decision_model})"
                if prov_id == "vertex_decisions"
                else f"decision_provider:{prov_id} ({cfg.resolved_decision_model or prov_id})"
            )
            return QueryPlan(
                intent=intent_val,
                intent_confidence=round(intent_conf, 4),
                needs_recency_ranking=(rec_prob >= 0.50 or intent_val == "temporal_latest"),
                recency_prob=round(rec_prob, 4),
                is_broad_enumeration=(broad_prob >= 0.50 or intent_val == "exploratory_broad"),
                broad_prob=round(broad_prob, 4),
                seeks_external_perspectives=(persp_prob >= 0.50),
                perspective_prob=round(persp_prob, 4),
                dir_probs=dir_probs,
                classifier_backend=backend_label,
                decisions_latency_ms=ms,
            )
        except Exception as exc:
            warn_msg = log_cloud_runtime_warning(
                "Pass 1 Decisions Classifier",
                cfg.resolved_decision_model,
                exc,
                logger=logger,
            )
            return QueryPlan(
                classifier_backend="decisions_fallback_default",
                decisions_latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                warning=warn_msg,
            )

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
        path_to_index: dict[str, int] = {}
        path_to_dir: dict[str, str] = {}
        dir_to_indices: dict[str, list[int]] = {}
        entry_texts: list[str] = []
        section_texts: list[str] = []
        section_node_indices: list[int] = []
        node_to_section_indices: dict[int, list[int]] = {}
        docs_fields: list[dict[str, str]] = []
        full_repo_tokens = 0

        for idx, path in enumerate(ordered_paths):
            node = bundle.nodes[path]
            path_to_index[path] = idx
            dir_name = domain_for_concept_path(path)
            path_to_dir[path] = dir_name
            dir_to_indices.setdefault(dir_name, []).append(idx)
            title = node.frontmatter.title or path
            desc = (node.frontmatter.description or "").strip()
            tags_str = ", ".join(node.frontmatter.tags)
            headings = [
                ln.strip().lstrip("#").strip()
                for ln in node.body.splitlines()
                if re.match(r"^\s*#{1,4}\s+\S", ln)
            ][:12]
            base_summary = bundle.index_summaries.get(
                path,
                f"{title} ({node.frontmatter.type}) tags: {tags_str}",
            )
            enriched_parts = [base_summary]
            if desc and desc not in base_summary:
                enriched_parts.append(desc)
            if headings:
                enriched_parts.append("sections: " + "; ".join(headings))
            entry_texts.append(" | ".join(enriched_parts))

            # Format-agnostic sliding chunks covering the entire document (zero middle-truncation!)
            node_chunks = _build_ephemeral_chunks(
                title,
                node.body,
                target_chars=1100,
                overlap_chars=180,
                max_chunks=16,
            )
            node_sec_ids: list[int] = []
            for ch in node_chunks:
                node_sec_ids.append(len(section_texts))
                section_texts.append(ch)
                section_node_indices.append(idx)
            node_to_section_indices[idx] = node_sec_ids

            docs_fields.append(
                {
                    "title": title,
                    "folder": dir_name,
                    "tags": tags_str,
                    "description": desc,
                    "headings": " | ".join(headings),
                    "body": node.body,
                }
            )
            full_repo_tokens += count_tokens(serialize_concept_markdown(node))

        dir_names = sorted(dir_to_indices.keys())
        dir_texts: list[str] = []
        dir_fields: list[dict[str, str]] = []
        for d in dir_names:
            indices_in_d = dir_to_indices[d]
            compact_items = []
            for i in indices_in_d:
                n_obj = bundle.nodes[ordered_paths[i]]
                t_str = n_obj.frontmatter.title or ordered_paths[i]
                d_str = re.sub(r"\s+", " ", (n_obj.frontmatter.description or "").strip())[:140]
                compact_items.append(f"{t_str}: {d_str}" if d_str else t_str)
            joined_dir = f"Directory {d}: " + "; ".join(compact_items)
            dir_texts.append(joined_dir[:4500])
            dir_fields.append(
                {
                    "title": d.replace("_", " ").replace("/", " "),
                    "folder": d,
                    "tags": ", ".join(
                        sorted({tag for i in indices_in_d for tag in bundle.nodes[ordered_paths[i]].frontmatter.tags})[:24]
                    ),
                    "description": "; ".join(compact_items)[:3000],
                    "headings": "",
                    "body": "",
                }
            )

        # Single unified embed_batch eliminates 3 sequential thread-pool barriers on cold-start!
        n_dirs = len(dir_texts)
        n_entries = len(entry_texts)
        combined_texts = dir_texts + entry_texts + section_texts
        if combined_texts:
            combined_matrix = active_embedder.embed_batch(
                combined_texts, task_type="RETRIEVAL_DOCUMENT"
            )
            dir_matrix = combined_matrix[:n_dirs]
            entry_matrix = combined_matrix[n_dirs : n_dirs + n_entries]
            section_matrix = (
                combined_matrix[n_dirs + n_entries :]
                if section_texts
                else np.zeros((0, active_embedder.DIM), dtype=np.float64)
            )
        else:
            dir_matrix = np.zeros((0, active_embedder.DIM), dtype=np.float64)
            entry_matrix = np.zeros((0, active_embedder.DIM), dtype=np.float64)
            section_matrix = np.zeros((0, active_embedder.DIM), dtype=np.float64)

        built = _CachedNavIndex(
            head_hash=head_hash,
            node_count=node_count,
            dir_names=dir_names,
            dir_texts=dir_texts,
            dir_matrix=dir_matrix,
            ordered_paths=ordered_paths,
            path_to_index=path_to_index,
            path_to_dir=path_to_dir,
            dir_to_indices=dir_to_indices,
            entry_matrix=entry_matrix,
            entry_texts=entry_texts,
            section_texts=section_texts,
            section_node_indices=section_node_indices,
            node_to_section_indices=node_to_section_indices,
            section_matrix=section_matrix,
            bm25_index=_Bm25SubwordIndex(docs_fields),
            dir_bm25_index=_Bm25SubwordIndex(dir_fields),
            full_repo_tokens=full_repo_tokens,
        )
        with self._cache_lock:
            self._nav_cache[cache_key] = built
        return built

    def _select_best_chunks_for_node(
        self,
        nav: _CachedNavIndex,
        node_idx: int | None,
        q_vec: np.ndarray,
        fallback_body: str,
        query: str,
        *,
        active_embedder: SemanticEmbedder,
        max_chars: int = 2000,
    ) -> str:
        """Select highest-relevance body chunks via neural dense MaxSim (0 extra RPCs) or BM25 fallback."""
        clean_body = (fallback_body or "").strip()
        if len(clean_body) <= max_chars:
            return clean_body
        if (
            node_idx is not None
            and active_embedder.is_live_neural
            and len(nav.section_matrix) > 0
        ):
            sec_ids = nav.node_to_section_indices.get(node_idx, [])
            if sec_ids:
                scored = [
                    (float(nav.section_matrix[sid] @ q_vec), sid)
                    for sid in sec_ids
                ]
                scored.sort(key=lambda pair: pair[0], reverse=True)
                chosen: list[int] = []
                budget = max_chars
                for _, sid in scored[:4]:
                    txt = nav.section_texts[sid]
                    # Strip repeated title header line when composing multi-chunk excerpt
                    lines = txt.splitlines()
                    chunk_body = "\n".join(lines[1:]).strip() if len(lines) > 1 else txt
                    cost = len(chunk_body) + 4
                    if cost <= budget:
                        chosen.append(sid)
                        budget -= cost
                if chosen:
                    chosen.sort()
                    parts = []
                    for sid in chosen:
                        lines = nav.section_texts[sid].splitlines()
                        parts.append("\n".join(lines[1:]).strip() if len(lines) > 1 else nav.section_texts[sid])
                    return "\n\n[...]\n\n".join(parts)[:max_chars]
        return _extract_best_sections(clean_body, query, max_chars=max_chars)

    def navigate_stage1(
        self,
        bundle: LoadedOkfBundle,
        query: str,
        *,
        active_embedder: SemanticEmbedder,
        query_plan: QueryPlan | None = None,
        q_vec: np.ndarray | None = None,
        top_domains: int = 4,
        top_seeds: int = 10,
        max_hops: int = 2,
        max_candidates: int = 24,
    ) -> tuple[list[str], list[str], dict[str, int], int, float]:
        """Stage 1: Ephemeral hybrid recall (Decisions dirs + index.md + sliding MaxSim + BM25+ subword + siblings)."""
        t_emb0 = time.perf_counter()
        nav = self._get_or_build_nav_index(bundle, active_embedder)
        if not nav.ordered_paths:
            return [], [], {}, 0, 0.0

        if q_vec is None:
            q_vec = active_embedder.embed(query, task_type="RETRIEVAL_QUERY")
        emb_ms = (time.perf_counter() - t_emb0) * 1000.0
        n_nodes = len(nav.ordered_paths)

        # Channel 1a: Directory selection (Decisions API probs + dense index.md + statistical BM25+)
        dir_sims = nav.dir_matrix @ q_vec
        dir_bm25 = nav.dir_bm25_index.score_all(query)
        max_dir_bm25 = max(dir_bm25) if dir_bm25 else 0.0
        scored_dirs: list[tuple[float, str]] = []
        for idx, d_name in enumerate(nav.dir_names):
            bm25_norm = (dir_bm25[idx] / max_dir_bm25) if max_dir_bm25 > 0.0 else 0.0
            if query_plan is not None and d_name in query_plan.dir_probs:
                score = 0.60 * query_plan.dir_probs[d_name] + 0.30 * float(dir_sims[idx]) + 0.10 * bm25_norm
            else:
                score = 0.70 * float(dir_sims[idx]) + 0.30 * bm25_norm
            scored_dirs.append((score, d_name))
        scored_dirs.sort(key=lambda pair: pair[0], reverse=True)
        selected_domains = [d for _, d in scored_dirs[: max(1, min(top_domains, len(scored_dirs)))]]

        # Channel 1b: Enriched index.md entry ranking inside selected directories (+ global top-8 safety net)
        dir_candidate_indices: set[int] = set()
        for d_name in selected_domains:
            dir_candidate_indices.update(nav.dir_to_indices.get(d_name, []))
        all_entry_sims = nav.entry_matrix @ q_vec
        if len(all_entry_sims) > 0:
            global_top = np.argsort(all_entry_sims)[::-1][:8]
            dir_candidate_indices.update(int(i) for i in global_top)

        bm25_scores = nav.bm25_index.score_all(query)
        max_bm25 = max(bm25_scores) if bm25_scores else 0.0

        ch1_scored: list[tuple[float, int]] = []
        for idx in sorted(dir_candidate_indices):
            bm25_norm = (bm25_scores[idx] / max_bm25) if max_bm25 > 0.0 else 0.0
            ch1_scored.append((0.70 * float(all_entry_sims[idx]) + 0.30 * bm25_norm, idx))
        ch1_scored.sort(key=lambda pair: pair[0], reverse=True)

        # Channel 2: Format-agnostic sliding chunk dense MaxSim across ALL nodes
        best_sec_sim: dict[int, float] = {}
        if len(nav.section_matrix) > 0:
            sec_sims = nav.section_matrix @ q_vec
            for s_idx, node_idx in enumerate(nav.section_node_indices):
                val = float(sec_sims[s_idx])
                if node_idx not in best_sec_sim or val > best_sec_sim[node_idx]:
                    best_sec_sim[node_idx] = val
        ch2_scored = sorted(
            ((best_sec_sim.get(i, float(all_entry_sims[i])), i) for i in range(n_nodes)),
            key=lambda pair: pair[0],
            reverse=True,
        )

        # Channel 3: Pure-math statistical BM25+ multi-field + character 4-grams (zero language hardcodes!)
        ch3_scored = sorted(
            ((bm25_scores[i], i) for i in range(n_nodes) if bm25_scores[i] > 0.0),
            key=lambda pair: pair[0],
            reverse=True,
        )

        # Reciprocal Rank Fusion (RRF, k=60) — boost dense sliding MaxSim when live neural embeddings are active
        rrf_scores: dict[int, float] = {}
        rrf_k = 60.0
        ch_weights = (
            (1.0, ch1_scored),
            (1.35 if active_embedder.is_live_neural else 0.90, ch2_scored),
            (0.95 if active_embedder.is_live_neural else 1.25, ch3_scored),
        )
        for weight, ranking in ch_weights:
            for rank, (_, node_idx) in enumerate(ranking, start=1):
                rrf_scores[node_idx] = rrf_scores.get(node_idx, 0.0) + (weight / (rrf_k + rank))

        fused_indices = sorted(
            rrf_scores.keys(),
            key=lambda i: (rrf_scores[i], best_sec_sim.get(i, 0.0), float(all_entry_sims[i])),
            reverse=True,
        )
        effective_seed_limit = max(top_seeds, 10)
        if n_nodes <= max_candidates:
            # Small bundle: allow Gate I_valid(v, tau) to verify all candidates without premature pruning
            seed_paths = [nav.ordered_paths[i] for i in fused_indices[:effective_seed_limit]]
            hop_map: dict[str, int] = {
                nav.ordered_paths[i]: (0 if rank < effective_seed_limit else 1)
                for rank, i in enumerate(fused_indices)
            }
            return selected_domains, seed_paths, hop_map, nav.full_repo_tokens, emb_ms

        seed_paths = [nav.ordered_paths[i] for i in fused_indices[: min(effective_seed_limit, len(fused_indices))]]

        # Expand 1-hop and 2-hop relative Markdown hyperlinks E
        hop_map = {p: 0 for p in seed_paths}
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

        # Sibling expansion for open-text bundles with sparse Markdown links
        if len(hop_map) < max_candidates:
            seed_dirs = {domain_for_concept_path(p) for p in seed_paths[:5]}
            seed_tags = {
                t for p in seed_paths[:5] if p in bundle.nodes for t in bundle.nodes[p].frontmatter.tags
            }
            needs_rec = bool(query_plan and query_plan.needs_recency_ranking)
            sibling_cands: list[tuple[tuple[int, str, float], str]] = []
            for i in fused_indices:
                p = nav.ordered_paths[i]
                if p in hop_map:
                    continue
                node = bundle.nodes[p]
                in_seed_dir = 1 if domain_for_concept_path(p) in seed_dirs else 0
                shared_tag = 1 if (seed_tags and (seed_tags & set(node.frontmatter.tags))) else 0
                if not in_seed_dir and not shared_tag:
                    continue
                eff_str = ""
                if needs_rec:
                    rec_latest = bundle.ledger.latest_governing_record(p)
                    eff_str = rec_latest.effective_from if rec_latest is not None else ""
                sibling_cands.append(((in_seed_dir + shared_tag, eff_str, rrf_scores[i]), p))
            sibling_cands.sort(key=lambda item: item[0], reverse=True)
            for _, sib_path in sibling_cands:
                if len(hop_map) >= max_candidates:
                    break
                hop_map[sib_path] = 1

        return selected_domains, seed_paths, hop_map, nav.full_repo_tokens, emb_ms

    def route(
        self,
        bundle: LoadedOkfBundle,
        query: str,
        *,
        tau: str | None = None,
        top_domains: int = 4,
        top_seeds: int = 10,
        max_hops: int = 2,
        top_p: int = 6,
        tau_rr: float = 0.35,
        tau_margin: float = 0.0,
        reranker: CandidateReranker | None = None,
        prefer_live: bool | None = None,
        model_name: str | None = None,
        embedding_model: str | None = None,
        enable_crypto_bitemporal_gate: bool = True,
        enable_decisions_api: bool = True,
    ) -> RoutingResult:
        """Execute Algorithm 1 (Pass 1 Decisions + Stages 1/2/3 + verified metadata & token-budgeted admission)."""
        from okf_gov.core.config import utc_now_iso

        effective_tau = tau or utc_now_iso()
        cfg = load_llm_config()
        use_live = (
            prefer_live
            if prefer_live is not None
            else (cfg.default_mode == LlmExecutionMode.LIVE)
        )
        active_embedder = self.get_embedder(
            prefer_live=prefer_live, embedding_model=embedding_model
        )
        nav = self._get_or_build_nav_index(bundle, active_embedder)
        # Parallelize independent Pass 1 (Decisions API) and query embedding RPC!
        t_stage1_start = time.perf_counter()
        if use_live and enable_decisions_api:
            with ThreadPoolExecutor(max_workers=2) as pool:
                fut_plan = pool.submit(self._classify_query_and_dirs, query, nav, use_live=True)
                fut_qvec = pool.submit(active_embedder.embed, query, task_type="RETRIEVAL_QUERY")
                query_plan = fut_plan.result()
                q_vec = fut_qvec.result()
        else:
            query_plan = (
                QueryPlan(classifier_backend="decisions_ablated")
                if (use_live and not enable_decisions_api)
                else self._classify_query_and_dirs(query, nav, use_live=False)
            )
            q_vec = active_embedder.embed(query, task_type="RETRIEVAL_QUERY")
        if reranker is None and self._custom_reranker is None and use_live and not enable_decisions_api:
            active_reranker: CandidateReranker = HybridEmbeddingBm25Reranker(active_embedder)
        else:
            active_reranker = self.resolve_reranker(
                reranker=reranker,
                prefer_live=prefer_live,
                model_name=model_name,
                embedder=active_embedder,
                query_plan=query_plan,
            )

        # Stage 1 — Structural Navigation (Decisions dirs + enriched index.md + sliding MaxSim + BM25+ + links/siblings)
        selected_domains, seed_paths, hop_map, full_repo_tokens, emb_ms = self.navigate_stage1(
            bundle,
            query,
            active_embedder=active_embedder,
            query_plan=query_plan,
            q_vec=q_vec,
            top_domains=top_domains,
            top_seeds=top_seeds,
            max_hops=max_hops,
        )
        stage1_nav_ms = round((time.perf_counter() - t_stage1_start) * 1000.0, 3)
        pass1_dec_ms = round(float(query_plan.decisions_latency_ms or 0.0), 3)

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
            if not enable_crypto_bitemporal_gate:
                raw_node = bundle.nodes.get(concept_path)
                if raw_node is None:
                    continue
                if concept_path in admitted_paths:
                    continue
                admitted_paths.add(concept_path)
                if hop_dist > 0:
                    neighbors_verified += 1
                stub_delta = bundle.ledger.latest_governing_record(concept_path) or TemporalDeltaRecord(
                    delta_id="gate-ablated",
                    concept_path=concept_path,
                    content_sha256="0" * 64,
                    prev_delta_sha256="0" * 64,
                    delta_sha256="0" * 64,
                    effective_from=effective_tau,
                    recorded_at=effective_tau,
                    governance_tier="Tier B",
                    author="unverified",
                    proposed_by="unverified",
                    approved_by=None,
                    rationale="ablation:gate_disabled",
                    signing_key_id="unverified",
                    ed25519_signature="0" * 128,
                    epistemic_status="proposed",
                )
                verified_candidates.append((concept_path, raw_node, stub_delta, hop_dist, None))
                diagnostics.append(
                    SegmentDiagnostic(
                        concept_path=concept_path,
                        i_valid=1,
                        reason="ablation_gate_bypassed",
                        hop_distance=hop_dist,
                    )
                )
                continue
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

        def _collect_warnings() -> list[str]:
            seen_w: set[str] = set()
            collected: list[str] = []
            for w in (
                active_embedder.last_warning,
                query_plan.warning,
                *list(getattr(active_reranker, "last_warnings", []) or []),
            ):
                if w and w not in seen_w:
                    seen_w.add(w)
                    collected.append(w)
            return collected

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
                query_intent=query_plan.intent,
                query_intent_confidence=query_plan.intent_confidence,
                needs_recency_ranking=query_plan.needs_recency_ranking,
                seeks_external_perspectives=query_plan.seeks_external_perspectives,
                decisions_latency_ms=query_plan.decisions_latency_ms,
                pass1_decisions_latency_ms=pass1_dec_ms,
                stage1_nav_latency_ms=stage1_nav_ms,
                runtime_warnings=_collect_warnings(),
            )

        # Stage 3 — Metadata-Aware Re-Ranking over verified canonical snapshots (f_RR) & Negative Rejection
        domain = bundle.manifest.canonical_domain
        candidate_texts: list[str] = []
        for path, node_at_tau, delta_rec, _, _ in verified_candidates:
            title = node_at_tau.frontmatter.title or path
            folder = domain_for_concept_path(path)
            tags_str = ", ".join(node_at_tau.frontmatter.tags) or "none"
            desc_str = (node_at_tau.frontmatter.description or "").strip()
            eff_date = (delta_rec.effective_from or "")[:10]
            best_excerpt = self._select_best_chunks_for_node(
                nav,
                nav.path_to_index.get(path),
                q_vec,
                node_at_tau.body,
                query,
                active_embedder=active_embedder,
                max_chars=1300,
            )
            meta_lines = [
                f"Title: {title}",
                f"Path: {path} | Folder: {folder} | Effective: {eff_date} | Status: {node_at_tau.frontmatter.status} | Tags: {tags_str}",
            ]
            if desc_str:
                meta_lines.append(f"Description: {desc_str}")
            meta_lines.append(best_excerpt)
            candidate_texts.append("\n".join(meta_lines))

        t_rr0 = time.perf_counter()
        rr_scores = active_reranker.score_batch(query, candidate_texts)
        rr_ms = round((time.perf_counter() - t_rr0) * 1000.0, 3)
        total_dec_ms = round(
            query_plan.decisions_latency_ms + float(getattr(active_reranker, "last_latency_ms", 0.0)),
            3,
        )

        # Compute language-agnostic recency rank from verified delta_rec.effective_from ISO-8601 timestamps
        recency_rank_by_idx: dict[int, float] = {}
        if query_plan.needs_recency_ranking and verified_candidates:
            parsed_ts: list[tuple[float, int]] = []
            for idx, (_, _, delta_rec, _, _) in enumerate(verified_candidates):
                try:
                    ts = parse_iso8601(delta_rec.effective_from).timestamp()
                except Exception:
                    ts = 0.0
                parsed_ts.append((ts, idx))
            unique_ts = sorted({ts for ts, _ in parsed_ts})
            denom_ts = max(1, len(unique_ts) - 1)
            ts_rank = {ts: r / denom_ts for r, ts in enumerate(unique_ts)}
            for ts, idx in parsed_ts:
                recency_rank_by_idx[idx] = ts_rank.get(ts, 0.0)

        diag_by_path = {d.concept_path: d for d in diagnostics if d.i_valid == 1}
        scored_passages: list[GroundedPassage] = []
        for idx, (path, node_at_tau, delta_rec, hop_dist, fwd_from) in enumerate(verified_candidates):
            score = float(rr_scores[idx]) if idx < len(rr_scores) else 0.0
            # Small bounded recency tie-break strictly for verified relevant items when query requests latest
            if query_plan.needs_recency_ranking and score >= 0.25:
                score = round(min(1.0, score + 0.08 * recency_rank_by_idx.get(idx, 0.0)), 4)
            if path in diag_by_path:
                diag_by_path[path].reranker_score = score
            t_tier = compute_trust_tier(node_at_tau.frontmatter, at_tau=effective_tau).value
            verified_by = (
                extract_primary_verifier(node_at_tau.frontmatter)
                or delta_rec.approved_by
                or delta_rec.signing_key_id
            )
            att_contract = node_at_tau.frontmatter.attester
            attester_status = (
                f"{att_contract.runtime.strip().lower()}:passed"
                if att_contract is not None
                else "none"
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
                    attester_status=attester_status,
                )
            )

        if query_plan.needs_recency_ranking:
            # Sort by calibrated relevance tier + verified effective_from descending so newest launches surface first
            scored_passages.sort(
                key=lambda p: (round(p.reranker_score, 2), p.effective_from, -p.hop_distance),
                reverse=True,
            )
        else:
            scored_passages.sort(key=lambda p: (p.reranker_score, -p.hop_distance), reverse=True)
        max_score = max((p.reranker_score for p in scored_passages), default=0.0)
        is_decisions_reranker = active_reranker.name.startswith(
            ("decisions_api", "decision_provider:")
        )
        effective_tau_rr = (
            max(tau_rr, cfg.resolved_decisions_tau_rr) if is_decisions_reranker else tau_rr
        )
        effective_tau_margin = (
            max(tau_margin, cfg.resolved_decisions_tau_margin)
            if is_decisions_reranker
            else tau_margin
        )
        is_broad = bool(
            query_plan.is_broad_enumeration
            or query_plan.needs_recency_ranking
            or query_plan.intent in ("temporal_latest", "exploratory_broad", "comparative_claim")
        )
        top1_score = scored_passages[0].reranker_score if scored_passages else 0.0
        top2_score = scored_passages[1].reranker_score if len(scored_passages) >= 2 else 0.0
        score_margin = round(top1_score - top2_score, 4)
        margin_abstain = (
            effective_tau_margin > 0.0
            and len(scored_passages) >= 2
            and (not is_broad)
            and max_score < min(0.95, effective_tau_rr + 0.15)
            and score_margin < effective_tau_margin
        )

        if max_score < effective_tau_rr or margin_abstain:
            blocked_note = ""
            if rejected:
                blocked_note = " Blocked candidates: " + "; ".join(
                    f"{r['concept_path']} ({r['reason']})" for r in rejected[:4]
                )
            reason_msg = (
                (
                    f"Negative Rejection (AegisRAG margin gate): borderline top score {max_score:.3f} "
                    f"with top1-top2 margin {score_margin:.3f} < tau_margin {effective_tau_margin:.2f}."
                )
                if (margin_abstain and max_score >= effective_tau_rr)
                else f"Negative Rejection: max re-ranker score {max_score:.3f} < threshold {effective_tau_rr:.2f}."
            )
            return RoutingResult(
                query=query,
                tau=effective_tau,
                abstained=True,
                abstention_reason=f"{reason_msg}{blocked_note}",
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
                query_intent=query_plan.intent,
                query_intent_confidence=query_plan.intent_confidence,
                needs_recency_ranking=query_plan.needs_recency_ranking,
                seeks_external_perspectives=query_plan.seeks_external_perspectives,
                decisions_latency_ms=total_dec_ms,
                pass1_decisions_latency_ms=pass1_dec_ms,
                stage1_nav_latency_ms=stage1_nav_ms,
                runtime_warnings=_collect_warnings(),
            )

        effective_top_p = max(top_p, 10) if is_broad else top_p
        max_context_tokens = 4800 if is_broad else 3600
        # Separate Negative Rejection (max_score < effective_tau_rr) from supporting-evidence admission:
        # For Decisions API, keep admit_floor >= effective_tau_rr (0.50 = 1.5/3.0 rubric midpoint) so
        # tangential level-1 documents never dilute broad answers, while retaining up to 10 strong items.
        if is_decisions_reranker:
            admit_floor = (
                max(effective_tau_rr, max_score * 0.60)
                if is_broad
                else effective_tau_rr
            )
        else:
            admit_floor = (
                max(0.24, min(effective_tau_rr, max_score * 0.58))
                if is_broad
                else effective_tau_rr
            )
        admitted: list[GroundedPassage] = []
        used_tokens = 0
        for p in scored_passages:
            if p.reranker_score < admit_floor:
                continue
            if len(admitted) >= effective_top_p:
                break
            block_txt = f"{p.provenance_header} ({p.concept_path})\n{p.content}"
            b_toks = count_tokens(block_txt)
            if admitted and used_tokens + b_toks > max_context_tokens:
                continue
            admitted.append(p)
            used_tokens += b_toks
        if not admitted and scored_passages:
            admitted = [scored_passages[0]]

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
            query_intent=query_plan.intent,
            query_intent_confidence=query_plan.intent_confidence,
            needs_recency_ranking=query_plan.needs_recency_ranking,
            seeks_external_perspectives=query_plan.seeks_external_perspectives,
            decisions_latency_ms=total_dec_ms,
            pass1_decisions_latency_ms=pass1_dec_ms,
            stage1_nav_latency_ms=stage1_nav_ms,
            runtime_warnings=_collect_warnings(),
        )


# Backward-compatible alias for clean imports
SelectiveMemoryRouter = ThreeStageDeterministicRetriever
