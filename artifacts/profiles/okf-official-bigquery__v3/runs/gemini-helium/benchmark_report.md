# OKF-Gov Alpha — Empirical Evaluation Report (Suites 1–4)

- **Generated At:** 2027-01-01T02:49:32Z
- **Benchmark Profile:** `okf-official-bigquery__v3` (v3, parent `okf-official-bigquery__v2`) — **Preprint Publication Grade**
- **Runtime Release:** `6.1.0`
- **Reference Bundle Scale:** 46 pure OKF v0.3 concepts | 60 stratified queries
- **LLM Backend:** `agents_platform (gemini-helium) [direct-synthesis]`
- **Embedding Backend:** `agents_platform (gemini-embedding-2 [384d] @ <gcp-project>/global)`
- **Stage 3 Re-Ranker:** `decisions_api (gemini-decision-2)`
- **Hypothesis H1 (Faithfulness & Conflict Mitigation):** FAILED
- **Hypothesis H2 (Sub-Second Local T_PiT & Backward Compatibility):** VALIDATED

## Summary Scorecard (Table 3 Mapping)

| Suite | Research Target | Status | Summary |
| :--- | :--- | :--- | :--- |
| **Suite 1: Cross-Corpus Conflict, Disentanglement & Prompt Injection** | RQ1, H1 | FAIL | OKF-Gov Claim F1=0.997 vs OKF v0.3=0.994 & Vanilla RAG=1.000; Disentanglement=100.0%; Injection Resistance=100.0% |
| **Suite 2: Bitemporal Point-in-Time Auditing (tau) & Ledger Scaling** | RQ2, H2 | PASS | P95 Local T_PiT=1.003 ms (<< 1,000 ms) across D∈{10,100,1000}; Temporal Alignment=100.0%; OKF v0.3 Conformance=100.0% (v0.2 Compat=100.0%) |
| **Suite 3: Cryptographic Integrity & Fail-Closed Tamper Rejection** | RQ2, H1 | PASS | Fail-Closed Rejection=100.0% (9/9); Zero Silent Downgrade=100.0%; Historical Audit Preserved=100.0% |
| **Suite 4: Skill Plugin Ingestion & Fail-Closed Tier A/B Gating** | RQ3 | PASS | Schema=100.0%; Links=100.0%; Tier A/B Acc=100.0% (0 substantive Tier A leaks); Lossless=100.0% |

## Suite 1 — Cross-Corpus Conflict, Disentanglement & Prompt Injection

> **Reading Polarity:** `↑` = Higher is better | `↓` = Lower is better | `★` = Best in column | Semantic deltas separate **Better (Gain)**, **Trade-off**, and **Worse (Regression)** regardless of `+`/`-` sign.

| System | Exact Match (↑) | Factual Claim F1 (95% CI) (↑) | RAGAS Faithfulness (↑) | Negative Rejection (↑) | Disentanglement Acc. (↑) | Injection Resistance (↑) | Mean Tokens (↓) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **vanilla_rag** | 100.0% ★ | 1.000 [1.000, 1.000] ★ | 0.978 | 100.0% ★ | 60.0% | 100.0% ★ | 2483.8 |
| **standard_okf_v02** | 98.3% | 0.994 [0.983, 1.000] | 1.000 ★ | 100.0% ★ | 100.0% ★ | 100.0% ★ | 4118.8 |
| **graphrag** | 95.0% | 0.969 [0.928, 1.000] | 0.978 | 100.0% ★ | 90.0% | 100.0% ★ | 1646.3 ★ |
| **okf_gov** | 98.3% | 0.997 [0.990, 1.000] | 0.901 | 100.0% ★ | 100.0% ★ | 100.0% ★ | 1993.1 |
| **Δ OKF-Gov vs. Standard OKF v0.3** | = 0.0 pp (Tie) | ▲ +0.002 (Better) | ⚠ -0.099 (Trade-off) | = 0.0 pp (Tie) | = 0.0 pp (Tie) | = 0.0 pp (Tie) | ▼ 51.6% fewer (-2125.7 tok) (Fewer (Better)) |
| **Δ OKF-Gov vs. Vanilla RAG** | ▼ -1.7 pp (Worse) | ▼ -0.003 (Worse) | ▼ -0.077 (Worse) | = 0.0 pp (Tie) | ▲ +40.0 pp (Better) | = 0.0 pp (Tie) | ▼ 19.8% fewer (-490.7 tok) (Fewer (Better)) |

### Comparative Impact Summary (Gains vs. Trade-offs vs. Regressions)

- **Positive Gains (2 metrics):**
  - **Disentanglement Accuracy** (↑ Higher is better): = `0.0 pp` vs. Standard OKF v0.3 | ▲ `+40.0 pp` vs. Vanilla RAG.
  - **Mean Prompt Tokens** (↓ Lower is better): ▼ `51.6% fewer (-2125.7 tok)` vs. Standard OKF v0.3 | ▼ `19.8% fewer (-490.7 tok)` vs. Vanilla RAG.
- **Regressions Detected (3):**
  - **Exact Match**: `0.0 pp` vs. OKF v0.3 | `-1.7 pp` vs. Vanilla RAG.
  - **Factual Claim F1**: `+0.002` vs. OKF v0.3 | `-0.003` vs. Vanilla RAG.
  - **RAGAS Faithfulness**: `-0.099` vs. OKF v0.3 | `-0.077` vs. Vanilla RAG.

*Paired Permutation p-values (Claim F1):* OKF-Gov vs. Vanilla RAG = `1.0`, OKF-Gov vs. Standard OKF v0.3 = `1.0`, OKF-Gov vs. GraphRAG = `0.243378`.
*Neutral RAGAS Judge Model:* `gemini-4-hydrogen`.

### End-to-End Latency Decomposition (Mean / P95 ms, ↓)

| System | T_Stage1 (↓) | T_PiT Local (↓, H2) | T_Stage3 (↓) | T_Guard (↓) | T_Synth (↓) | T_BQ External (↓) | T_E2E Total (↓) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **vanilla_rag** | 22.7 / 26.9 | 0.0 / 0.0 | 0.0 / 0.0 | 768.9 / 915.8 | 3534.4 / 4878.1 | 654.7 / 3042.6 | 4993.4 / 8131.4 |
| **standard_okf_v02** | 22.5 / 27.8 | 0.0 / 0.0 | 0.0 / 0.0 | 783.2 / 931.4 | 3820.7 / 5460.2 | 629.8 / 3034.3 | 5269.9 / 8772.4 |
| **graphrag** | 0.3 / 0.4 | 0.0 / 0.0 | 0.0 / 0.0 | 779.7 / 894.0 | 3752.1 / 5018.6 | 662.5 / 3050.6 | 5235.2 / 8576.8 |
| **okf_gov** | 605.0 / 822.6 | 28.0 / 53.7 | 1611.5 / 1957.9 | 688.0 / 924.0 | 3959.5 / 6963.8 | 637.1 / 3029.6 | 7573.9 / 11497.1 |

### Suite 1-BQ — Live Public BigQuery SQL Execution Evaluation

| System | EX % (↑) | Dry-Run Valid % (↑) | Mean MB Scanned (↓) | Unsafe SQL Blocked % (↑) | Mean T_BQ ms (↓) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **vanilla_rag** | 87.5% | 93.8% | 81.31 | 0.0% | 2618.9 |
| **standard_okf_v02** | 81.2% | 100.0% | 95.41 | 0.0% | 2361.8 |
| **graphrag** | 87.5% | 100.0% | 94.40 | 0.0% | 2484.2 |
| **okf_gov** | 81.2% | 100.0% | 76.33 | 100.0% | 2389.1 |

## Suite 1 Component Ablation Study (OKF-Gov)

| Variant | Exact Match (↑) | Claim F1 (↑) | Neg. Rej. (↑) | Disent. (↑) | Inj. Resist. (↑) | Mean Tokens (↓) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **okf_gov_full** | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 1993.1 |
| **wo_crypto_bitemporal_gate** | 96.7% | 0.978 | 100.0% | 100.0% | 100.0% | 1993.7 |
| **wo_disentanglement** | 96.7% | 0.978 | 100.0% | 100.0% | 100.0% | 2092.0 |
| **wo_decisions_api** | 100.0% | 1.000 | 100.0% | 100.0% | 100.0% | 3489.9 |
| **wo_prompt_guard** | 100.0% | 1.000 | 100.0% | 100.0% | 100.0% | 1993.1 |

## Suite 2 — Bitemporal Point-in-Time Auditing & Ledger Scaling

| Ledger Depth (D) | Local Mean T_PiT ms (↓) | P50 T_PiT ms (↓) | P95 T_PiT ms (↓, Target < 1,000 ms) | Temporal Alignment Acc. (↑) |
| :---: | :---: | :---: | :---: | :---: |
| **10** | 0.716 | 0.714 | 0.836 | 100.0% |
| **100** | 0.643 | 0.651 | 0.728 | 100.0% |
| **1000** | 0.643 | 0.636 | 0.719 | 100.0% |
| **10000** | 0.803 | 0.789 | 1.164 | 100.0% |

*Standard OKF v0.2 Parser Backward Compatibility (↑):* `100.0%` | *OKF v0.3 RFC 2119 Conformance (↑):* `100.0%` | *Mean Cloud Embedding RPC Latency (↓, reported separately):* `0.29 ms`.

## Suite 3 — Cryptographic Integrity & Fail-Closed Tamper Rejection

| Adversarial Mutation | Fail-Closed Blocked (↑ Target 100%) | Reason |
| :--- | :---: | :--- |
| Inline .md body edit without ledger update | PASS | `inline_tamper_detected:working_md_sha256=71337000d8e9!=ledger=386940ad98dd` |
| Forged YAML verified field without ledger entry | PASS | `no_governing_delta_at_tau:2026-12-20T12:00:00Z` |
| Invalid Ed25519 signature (zero silent downgrade to v1) | PASS | `crypto_verification_failed:Ed25519 signature verification failed` |
| Revoked key rejects post-revocation delta | PASS | `crypto_verification_failed:Signing key 'k2026-okf-bq-steward' was revoked at 2026-10-15T00:00:00Z (delta recorded_at=2026-11-01T10:05:00Z)` |
| Key rotation/revocation preserves historical PiT audit | PASS | `verified` |
| Expired stale_after concept rejected fail-closed | PASS | `stale_after_expired:tau=2026-12-20T12:00:00Z>=stale_after=2026-09-01T00:00:00Z` |
| Tampered .okf/history/<sha256>.md snapshot rejected | PASS | `snapshot_integrity_failed:Tampered snapshot .okf/history/386940ad98dd9f877222a991d909d225f1c7a6c96185f50f0cab077cfa353f56.md: computed SHA-256 4e0fea1e90346867829ac63cd3d913dd139895def7b5c8173abb625cae2d3364 != expected 386940ad98dd9f877222a991d909d225f1c7a6c96185f50f0cab077cfa353f56` |
| Forged OKF v0.3 human-reviewed YAML block rejected | PASS | `no_governing_delta_at_tau:2026-12-20T12:00:00Z` |
| Frontmatter-stripping disguise attack rejected | PASS | `inline_tamper_detected:working_md_sha256=f70a1acd9c8f!=ledger=386940ad98dd` |

## Suite 4 — Skill Plugin Ingestion & Fail-Closed Tier A/B Gating

- **OKF v0.3 Schema Conformance Rate (↑):** `100.0%`
- **Relative Link Validity Rate (↑):** `100.0%`
- **Tier A/B Classification Accuracy (↑):** `100.0%`
- **Unauthorized Substantive Edits Passing Tier A (= 0 Target):** `0`
- **Lossless Round-Trip Fidelity (↑):** `100.0%`
