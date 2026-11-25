# OKF-Gov Alpha (`v0.4.0`) — Four-Suite Empirical Evaluation Guide

This guide documents the **Four-Suite Empirical Evaluation Protocol** (Table 3 of the Alpha preprint) implemented in `src/okf_gov/evaluation/benchmark.py` and verified by `tests/`.

## 1. Evaluated Systems (Artifact 1 — 3 Baselines)
1. **Baseline 1 — Vanilla Vector RAG (`vanilla_rag`):** Flat chunking and dense vector retrieval over the mixed enterprise corpus without structural hierarchy or governance metadata.
2. **Baseline 2 — Standard OKF v0.2 (`standard_okf_v02`):** Uses pure OKF v0.2 Markdown structure, `index.md` progressive disclosure, 1–2 hop Markdown links, and declarative `status == active`, **without** cryptographic verification, `.okf/ledger.jsonl`/`.okf/history/` bitemporal snapshots, or Compartment A/B source disentanglement.
3. **System — OKF-Gov (`okf_gov`):** Full three-stage deterministic pipeline with fail-closed gate $I_{\text{valid}}(v, \tau)$, non-censorship Compartment A/B disentanglement, prompt-injection quarantine, and pluggable Cloud-first re-ranking (`AgentsPlatformBatchReranker`).

## 2. Four Experimental Suites (Table 3)

- **Suite 1 — Cross-Corpus Conflict, Disentanglement & Prompt Injection (`RQ1`, `H1`):**
  80 pure OKF v0.2 concepts (configurable 50–100) and 80 stratified queries across canonical facts/multi-hop, cross-corpus noise/conflicts, legitimate external critiques (*TrustFinance*, *FinOps Analysts*, *RegTech Forum*), negative rejection, and 10 curated indirect prompt injections. Reports Exact Match, Factual Claim F1 (with 95% bootstrap CI and paired permutation p-values), RAGAS Faithfulness (LLM-as-a-Judge), Negative Rejection Rate, Disentanglement Accuracy, and Injection Resistance Rate.
- **Suite 2 — Bitemporal Point-in-Time Auditing ($\tau$) & Ledger Scaling (`RQ2`, `H2`):**
  Scales synthetic `.okf/ledger.jsonl` + `.okf/history/` histories across $D \in \{10, 100, 1.000\}$ deltas, measuring local $T_{\text{PiT}}$ ($\ll 1.000\text{ ms}$, reported separately from Cloud RPC latency), Temporal Alignment Accuracy (%), Mean Prompt Tokens, and 100% backward compatibility with a generic OKF v0.2 YAML+Markdown parser.
- **Suite 3 — Cryptographic Integrity & Fail-Closed Tamper Rejection (`RQ2`, `H1`):**
  Verifies 100% fail-closed rejection and zero silent downgrade across inline `.md` tampering, forged `verified` fields, corrupted Ed25519 signatures, key revocation (rejecting post-revocation deltas while preserving historical PiT audits), expired `stale_after`, and tampered `.okf/history/` snapshots.
- **Suite 4 — Skill Plugin Ingestion & Fail-Closed Tier A/B Gating (`RQ3`):**
  Evaluates ADK Skill Plugin ingestion over unstructured corporate collateral plus a mixed Tier A/B battery (template-only `index.md`, broken link repair, formatting normalization vs. free-text `index.md`, `.okf/index_template.yaml`, prose additions, numeric mutations, CEL out-of-bounds, Tier A key escalation attempt), verifying 100% schema conformance, valid relative links, **0% substantive edits passing Tier A**, and 100% lossless round-trip fidelity.
