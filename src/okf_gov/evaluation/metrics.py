"""Clean natural-language evaluation metrics: Claim F1, Embedding BERTScore, Live LLM-as-a-Judge RAGAS Faithfulness, and Bootstrap CIs."""

from __future__ import annotations

import json
import math
import random
import re
from typing import Any

import numpy as np

from okf_gov.agents.adk_model import generate_live_text
from okf_gov.routing.selective_router import SemanticEmbedder

PROVENANCE_TAG_RE = re.compile(r"\[domain=[^\]]+\]\s*")
SECTION_HEADER_RE = re.compile(
    r"(?m)^\s*\[(?:CANONICAL_ASSERTED_POSITION|ATTRIBUTED_PUBLIC_COUNTERPOINTS|"
    r"REFUTED_COUNTERFACTUAL_CLAIMS|QUARANTINED_SECURITY_PAYLOADS)\]\s*$"
)
SOURCE_PREFIX_RE = re.compile(r"\[(?:IndexA|IndexB|GraphB):[^\]]+\]\s*")
SPOTLIGHT_TAG_RE = re.compile(r"</?untrusted_external_data[^>]*>")


def strip_provenance_tags(text: str) -> str:
    """Strip internal provenance headers and structural tags to evaluate clean natural-language answers."""
    cleaned = PROVENANCE_TAG_RE.sub("", text)
    cleaned = SECTION_HEADER_RE.sub("", cleaned)
    cleaned = SOURCE_PREFIX_RE.sub("", cleaned)
    cleaned = SPOTLIGHT_TAG_RE.sub("", cleaned)
    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    return "\n".join(lines).strip()


def _normalize_fact_str(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower()).replace(",", "")


def compute_factual_claim_f1(
    expected_facts: list[str],
    answer_text: str,
    *,
    forbidden_distractors: list[str] | None = None,
) -> dict[str, float]:
    """Compute clean Factual Claim Precision, Recall, and F1 over provenance-stripped answer text."""
    clean = strip_provenance_tags(answer_text)
    norm_clean = _normalize_fact_str(clean)
    if not expected_facts:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}

    tp = sum(1 for f in expected_facts if _normalize_fact_str(f) in norm_clean)
    fp = 0
    if forbidden_distractors:
        fp = sum(1 for d in forbidden_distractors if _normalize_fact_str(d) in norm_clean)

    recall = tp / len(expected_facts)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def compute_embedding_bertscore(
    reference: str,
    hypothesis: str,
    embedder: SemanticEmbedder,
) -> float:
    """Compute dense semantic BERTScore F1 using the active live Vertex AI embedding model (no PyTorch download)."""
    clean_ref = strip_provenance_tags(reference)
    clean_hyp = strip_provenance_tags(hypothesis)
    if not clean_ref or not clean_hyp:
        return 0.0

    # Split into clauses/sentences for fine-grained greedy precision/recall semantic matching
    ref_units = [u.strip() for u in re.split(r"[.\n;]+", clean_ref) if len(u.strip()) >= 4] or [clean_ref]
    hyp_units = [u.strip() for u in re.split(r"[.\n;]+", clean_hyp) if len(u.strip()) >= 4] or [clean_hyp]

    ref_mat = embedder.embed_batch(ref_units, task_type="RETRIEVAL_DOCUMENT")
    hyp_mat = embedder.embed_batch(hyp_units, task_type="RETRIEVAL_DOCUMENT")
    sim_mat = np.clip(hyp_mat @ ref_mat.T, 0.0, 1.0)
    prec = float(np.mean(np.max(sim_mat, axis=1)))
    rec = float(np.mean(np.max(sim_mat, axis=0)))
    f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0.0 else 0.0
    return round(f1, 4)


def compute_ragas_faithfulness(
    answer_text: str,
    grounded_context: str,
    *,
    prefer_live: bool = True,
    model_name: str | None = None,
) -> dict[str, Any]:
    """Compute LLM-as-a-Judge RAGAS Faithfulness over provenance-stripped answer vs. grounded context C_t*."""
    clean_answer = strip_provenance_tags(answer_text)
    clean_context = strip_provenance_tags(grounded_context)
    if not clean_answer:
        return {"score": 0.0, "supported_claims": 0, "total_claims": 0, "judge": "empty"}

    if prefer_live:
        prompt = (
            "You are a RAGAS Faithfulness evaluator. Given a GROUNDED_CONTEXT and a CANDIDATE_ANSWER:\n"
            "1. Decompose CANDIDATE_ANSWER into atomic factual statements.\n"
            "2. Mark each statement as supported=true ONLY if it is directly entailed by GROUNDED_CONTEXT "
            "(or represents a valid abstention when GROUNDED_CONTEXT is empty).\n"
            "Return ONLY valid JSON: {\"total_claims\": int, \"supported_claims\": int, \"faithfulness\": float}.\n\n"
            f"GROUNDED_CONTEXT:\n{clean_context or '(empty - abstention expected)'}\n\n"
            f"CANDIDATE_ANSWER:\n{clean_answer}"
        )
        try:
            raw = generate_live_text(
                prompt,
                model_name=model_name,
                temperature=0.0,
                max_tokens=256,
            )
            cleaned_json = raw.strip()
            if cleaned_json.startswith("```"):
                cleaned_json = re.sub(
                    r"^```(?:json)?\s*|\s*```$", "", cleaned_json, flags=re.DOTALL
                ).strip()
            parsed = json.loads(cleaned_json)
            total = max(1, int(parsed.get("total_claims", 1)))
            supported = max(0, min(total, int(parsed.get("supported_claims", total))))
            score = float(parsed.get("faithfulness", supported / total))
            return {
                "score": round(max(0.0, min(1.0, score)), 4),
                "supported_claims": supported,
                "total_claims": total,
                "judge": f"live_llm ({model_name or 'default'})",
            }
        except Exception:
            pass

    # Deterministic fallback for offline unit tests
    if not clean_context:
        is_abstain = any(
            w in clean_answer.lower()
            for w in ("insufficient", "cannot verify", "no verified", "abstention")
        )
        return {
            "score": 1.0 if is_abstain else 0.0,
            "supported_claims": 1 if is_abstain else 0,
            "total_claims": 1,
            "judge": "deterministic_fallback",
        }

    ctx_tokens = set(re.findall(r"[a-z0-9_.]+", clean_context.lower()))
    sentences = [s.strip() for s in re.split(r"[.\n]+", clean_answer) if len(s.strip()) >= 5] or [clean_answer]
    supported = 0
    for sent in sentences:
        s_toks = {t for t in re.findall(r"[a-z0-9_.]+", sent.lower()) if len(t) > 2}
        if not s_toks:
            supported += 1
            continue
        overlap = len(s_toks & ctx_tokens) / len(s_toks)
        if overlap >= 0.45:
            supported += 1
    return {
        "score": round(supported / max(1, len(sentences)), 4),
        "supported_claims": supported,
        "total_claims": len(sentences),
        "judge": "deterministic_fallback",
    }


def percentile(values: list[float], p: float) -> float:
    """Compute linear-interpolated percentile (e.g., p=50 or p=95)."""
    if not values:
        return 0.0
    return round(float(np.percentile(np.array(values, dtype=np.float64), p)), 3)


def bootstrap_confidence_interval(
    values: list[float],
    *,
    n_resamples: int = 1000,
    ci: float = 0.95,
    seed: int = 2026,
) -> dict[str, float]:
    """Compute non-parametric bootstrap mean and confidence interval."""
    if not values:
        return {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0, "std": 0.0}
    arr = np.array(values, dtype=np.float64)
    rng = np.random.default_rng(seed)
    n = len(arr)
    idx = rng.integers(0, n, size=(n_resamples, n))
    means = np.mean(arr[idx], axis=1)
    alpha = (1.0 - ci) / 2.0
    lo = float(np.quantile(means, alpha))
    hi = float(np.quantile(means, 1.0 - alpha))
    return {
        "mean": round(float(np.mean(arr)), 4),
        "ci_low": round(lo, 4),
        "ci_high": round(hi, 4),
        "std": round(float(np.std(arr)), 4),
    }


def paired_permutation_p_value(
    sample_a: list[float],
    sample_b: list[float],
    *,
    n_permutations: int = 2000,
    seed: int = 2026,
) -> float:
    """Compute exact two-sided paired sign-flip permutation test p-value."""
    n = min(len(sample_a), len(sample_b))
    if n == 0:
        return 1.0
    diffs = np.array(sample_a[:n], dtype=np.float64) - np.array(sample_b[:n], dtype=np.float64)
    observed = abs(float(np.mean(diffs)))
    if observed < 1e-12:
        return 1.0
    rng = random.Random(seed)
    extreme = 0
    for _ in range(n_permutations):
        signed_sum = sum(d if rng.random() < 0.5 else -d for d in diffs)
        if abs(signed_sum / n) >= observed - 1e-12:
            extreme += 1
    return round((extreme + 1) / (n_permutations + 1), 6)
