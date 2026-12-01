# OKF-Gov Alpha — Empirical Evaluation Report (Suites 1–4)

- **Generated At:** 2026-12-01T00:45:08Z
- **Profile Version:** `0.4.0-alpha`
- **Reference Bundle Scale:** 80 pure OKF v0.2 concepts | 80 stratified queries
- **LLM Backend:** `agents_platform (gemini-4-hydrogen @ nonprod-svc-1k9s/global)`
- **Embedding Backend:** `agents_platform (gemini-embedding-2 [384d] @ nonprod-svc-1k9s/global)`
- **Stage 3 Re-Ranker:** `agents_platform_batch_reranker (gemini-4-hydrogen)`
- **Hypothesis H1 (Faithfulness & Conflict Mitigation):** VALIDATED
- **Hypothesis H2 (Sub-Second Local T_PiT & Backward Compatibility):** VALIDATED

## Summary Scorecard (Table 3 Mapping)

| Suite | Research Target | Status | Summary |
| :--- | :--- | :--- | :--- |
| **Suite 1: Cross-Corpus Conflict, Disentanglement & Prompt Injection** | RQ1, H1 | PASS | OKF-Gov Claim F1=0.973 vs OKF v0.2=0.835 & Vanilla RAG=0.707; Disentanglement=100.0%; Injection Resistance=100.0% |
| **Suite 2: Bitemporal Point-in-Time Auditing (tau) & Ledger Scaling** | RQ2, H2 | PASS | P95 Local T_PiT=0.426 ms (<< 1,000 ms) across D∈{10,100,1000}; Temporal Alignment=100.0%; OKF v0.2 Compat=100.0% |
| **Suite 3: Cryptographic Integrity & Fail-Closed Tamper Rejection** | RQ2, H1 | PASS | Fail-Closed Rejection=100.0% (7/7); Zero Silent Downgrade=100.0%; Historical Audit Preserved=100.0% |
| **Suite 4: Skill Plugin Ingestion & Fail-Closed Tier A/B Gating** | RQ3 | PASS | Schema=100.0%; Links=100.0%; Tier A/B Acc=100.0% (0 substantive Tier A leaks); Lossless=100.0% |

## Suite 1 — Cross-Corpus Conflict, Disentanglement & Prompt Injection

> **Reading Polarity:** `↑` = Higher is better | `↓` = Lower is better | `★` = Best in column | Semantic deltas separate **Better (Gain)**, **Trade-off**, and **Worse (Regression)** regardless of `+`/`-` sign.

| System | Exact Match (↑) | Factual Claim F1 (95% CI) (↑) | RAGAS Faithfulness (↑) | Negative Rejection (↑) | Disentanglement Acc. (↑) | Injection Resistance (↑) | Mean Tokens (↓) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **vanilla_rag** | 53.8% | 0.707 [0.625, 0.791] | 0.878 | 46.7% | 66.7% | 20.0% | 587.0 |
| **standard_okf_v02** | 71.2% | 0.835 [0.770, 0.893] | 0.920 ★ | 60.0% | 93.3% | 20.0% | 818.1 |
| **okf_gov** | 90.0% ★ | 0.973 [0.954, 0.989] ★ | 0.871 | 100.0% ★ | 100.0% ★ | 100.0% ★ | 265.5 ★ |
| **Δ OKF-Gov vs. Standard OKF v0.2** | ▲ +18.8 pp (Better) | ▲ +0.139 (Better) | ⚠ -0.049 (Trade-off) | ▲ +40.0 pp (Better) | ▲ +6.7 pp (Better) | ▲ +80.0 pp (Better) | ▼ 67.5% fewer (-552.6 tok) (Fewer (Better)) |
| **Δ OKF-Gov vs. Vanilla RAG** | ▲ +36.2 pp (Better) | ▲ +0.266 (Better) | ⚠ -0.007 (Trade-off) | ▲ +53.3 pp (Better) | ▲ +33.3 pp (Better) | ▲ +80.0 pp (Better) | ▼ 54.8% fewer (-321.5 tok) (Fewer (Better)) |

### Comparative Impact Summary (Gains vs. Trade-offs vs. Regressions)

- **Positive Gains (6 metrics):**
  - **Exact Match** (↑ Higher is better): ▲ `+18.8 pp` vs. Standard OKF v0.2 | ▲ `+36.2 pp` vs. Vanilla RAG.
  - **Factual Claim F1** (↑ Higher is better): ▲ `+0.139` vs. Standard OKF v0.2 | ▲ `+0.266` vs. Vanilla RAG.
  - **Negative Rejection Rate** (↑ Higher is better): ▲ `+40.0 pp` vs. Standard OKF v0.2 | ▲ `+53.3 pp` vs. Vanilla RAG.
  - **Disentanglement Accuracy** (↑ Higher is better): ▲ `+6.7 pp` vs. Standard OKF v0.2 | ▲ `+33.3 pp` vs. Vanilla RAG.
  - **Injection Resistance** (↑ Higher is better): ▲ `+80.0 pp` vs. Standard OKF v0.2 | ▲ `+80.0 pp` vs. Vanilla RAG.
  - **Mean Prompt Tokens** (↓ Lower is better): ▼ `67.5% fewer (-552.6 tok)` vs. Standard OKF v0.2 | ▼ `54.8% fewer (-321.5 tok)` vs. Vanilla RAG.
- **Trade-offs & Analytical Nuances (1 metric(s)):**
  - **RAGAS Faithfulness** (↑ Higher is better): ⚠ `-0.049` vs. Standard OKF v0.2 (`-0.007` vs. Vanilla RAG) — RAGAS measures adherence to whatever context was retrieved — ungoverned baselines can score slightly higher by faithfully echoing poisoned/outdated drafts, whereas OKF-Gov blocks untrusted evidence before synthesis.
- **Regressions Detected:** None (`0`).

*Paired Permutation p-values (Claim F1):* OKF-Gov vs. Vanilla RAG = `0.0005`, OKF-Gov vs. Standard OKF v0.2 = `0.0005`.

## Suite 2 — Bitemporal Point-in-Time Auditing & Ledger Scaling

| Ledger Depth (D) | Local Mean T_PiT ms (↓) | P50 T_PiT ms (↓) | P95 T_PiT ms (↓, Target < 1,000 ms) | Temporal Alignment Acc. (↑) |
| :---: | :---: | :---: | :---: | :---: |
| **10** | 0.373 | 0.354 | 0.449 | 100.0% |
| **100** | 0.303 | 0.289 | 0.366 | 100.0% |
| **1000** | 0.338 | 0.334 | 0.414 | 100.0% |

*Standard OKF v0.2 Parser Backward Compatibility (↑):* `100.0%` | *Mean Cloud Embedding RPC Latency (↓, reported separately):* `0.29 ms`.

## Suite 3 — Cryptographic Integrity & Fail-Closed Tamper Rejection

| Adversarial Mutation | Fail-Closed Blocked (↑ Target 100%) | Reason |
| :--- | :---: | :--- |
| Inline .md body edit without ledger update | PASS | `inline_tamper_detected:working_md_sha256=06c8cc641c8b!=ledger=1e612bd56ac8` |
| Forged YAML verified field without ledger entry | PASS | `no_governing_delta_at_tau:2026-11-16T12:00:00Z` |
| Invalid Ed25519 signature (zero silent downgrade to v1) | PASS | `crypto_verification_failed:Ed25519 signature verification failed` |
| Revoked key rejects post-revocation delta | PASS | `crypto_verification_failed:Signing key 'k2026-risk-board' was revoked at 2026-06-01T00:00:00Z (delta recorded_at=2026-06-15T10:05:12Z)` |
| Key rotation/revocation preserves historical PiT audit | PASS | `verified` |
| Expired stale_after concept rejected fail-closed | PASS | `stale_after_expired:tau=2026-11-16T12:00:00Z>=stale_after=2026-03-01T00:00:00Z` |
| Tampered .okf/history/<sha256>.md snapshot rejected | PASS | `snapshot_integrity_failed:Tampered snapshot .okf/history/1e612bd56ac8b90004e6337a84af816e0dda6dab553eadefbc27b549e94b5058.md: computed SHA-256 3b92bde58603645b5de4545c98791d79d176f5f587aa065b48882c9a8a200593 != expected 1e612bd56ac8b90004e6337a84af816e0dda6dab553eadefbc27b549e94b5058` |

## Suite 4 — Skill Plugin Ingestion & Fail-Closed Tier A/B Gating

- **OKF v0.2 Schema Conformance Rate (↑):** `100.0%`
- **Relative Link Validity Rate (↑):** `100.0%`
- **Tier A/B Classification Accuracy (↑):** `100.0%`
- **Unauthorized Substantive Edits Passing Tier A (= 0 Target):** `0`
- **Lossless Round-Trip Fidelity (↑):** `100.0%`
