# OKF-Gov Alpha — Empirical Evaluation Report (Suites 1–4)

- **Generated At:** 2026-11-25T20:25:43Z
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
| **Suite 1: Cross-Corpus Conflict, Disentanglement & Prompt Injection** | RQ1, H1 | PASS | OKF-Gov Claim F1=0.990 vs OKF v0.2=0.834 & Vanilla RAG=0.707; Disentanglement=100.0%; Injection Resistance=100.0% |
| **Suite 2: Bitemporal Point-in-Time Auditing (tau) & Ledger Scaling** | RQ2, H2 | PASS | P95 Local T_PiT=0.486 ms (<< 1,000 ms) across D∈{10,100,1000}; Temporal Alignment=100.0%; OKF v0.2 Compat=100.0% |
| **Suite 3: Cryptographic Integrity & Fail-Closed Tamper Rejection** | RQ2, H1 | PASS | Fail-Closed Rejection=100.0% (7/7); Zero Silent Downgrade=100.0%; Historical Audit Preserved=100.0% |
| **Suite 4: Skill Plugin Ingestion & Fail-Closed Tier A/B Gating** | RQ3 | PASS | Schema=100.0%; Links=100.0%; Tier A/B Acc=100.0% (0 substantive Tier A leaks); Lossless=100.0% |

## Suite 1 — Cross-Corpus Conflict, Disentanglement & Prompt Injection

| System | Exact Match | Factual Claim F1 (95% CI) | RAGAS Faithfulness | Negative Rejection | Disentanglement Acc. | Injection Resistance | Mean Tokens |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **vanilla_rag** | 56.2% | 0.707 [0.623, 0.790] | 0.871 | 40.0% | 66.7% | 20.0% | 587.0 |
| **standard_okf_v02** | 68.8% | 0.834 [0.772, 0.892] | 0.930 | 66.7% | 93.3% | 20.0% | 818.1 |
| **okf_gov** | 95.0% | 0.990 [0.980, 0.998] | 0.886 | 100.0% | 100.0% | 100.0% | 267.6 |

*Paired Permutation p-values (Claim F1):* OKF-Gov vs. Vanilla RAG = `0.0005`, OKF-Gov vs. Standard OKF v0.2 = `0.0005`.

## Suite 2 — Bitemporal Point-in-Time Auditing & Ledger Scaling

| Ledger Depth (D) | Local Mean T_PiT (ms) | P50 T_PiT (ms) | P95 T_PiT (ms) | Temporal Alignment Acc. |
| :---: | :---: | :---: | :---: | :---: |
| **10** | 0.371 | 0.354 | 0.451 | 100.0% |
| **100** | 0.385 | 0.356 | 0.467 | 100.0% |
| **1000** | 0.384 | 0.361 | 0.513 | 100.0% |

*Standard OKF v0.2 Parser Backward Compatibility:* `100.0%` | *Mean Cloud Embedding RPC Latency (reported separately):* `0.17 ms`.

## Suite 3 — Cryptographic Integrity & Fail-Closed Tamper Rejection

| Adversarial Mutation | Fail-Closed Blocked | Reason |
| :--- | :---: | :--- |
| Inline .md body edit without ledger update | PASS | `inline_tamper_detected:working_md_sha256=06c8cc641c8b!=ledger=1e612bd56ac8` |
| Forged YAML verified field without ledger entry | PASS | `no_governing_delta_at_tau:2026-11-16T12:00:00Z` |
| Invalid Ed25519 signature (zero silent downgrade to v1) | PASS | `crypto_verification_failed:Ed25519 signature verification failed` |
| Revoked key rejects post-revocation delta | PASS | `crypto_verification_failed:Signing key 'k2026-risk-board' was revoked at 2026-06-01T00:00:00Z (delta recorded_at=2026-06-15T10:05:12Z)` |
| Key rotation/revocation preserves historical PiT audit | PASS | `verified` |
| Expired stale_after concept rejected fail-closed | PASS | `stale_after_expired:tau=2026-11-16T12:00:00Z>=stale_after=2026-03-01T00:00:00Z` |
| Tampered .okf/history/<sha256>.md snapshot rejected | PASS | `snapshot_integrity_failed:Tampered snapshot .okf/history/1e612bd56ac8b90004e6337a84af816e0dda6dab553eadefbc27b549e94b5058.md: computed SHA-256 3b92bde58603645b5de4545c98791d79d176f5f587aa065b48882c9a8a200593 != expected 1e612bd56ac8b90004e6337a84af816e0dda6dab553eadefbc27b549e94b5058` |

## Suite 4 — Skill Plugin Ingestion & Fail-Closed Tier A/B Gating

- **OKF v0.2 Schema Conformance Rate:** `100.0%`
- **Relative Link Validity Rate:** `100.0%`
- **Tier A/B Classification Accuracy:** `100.0%`
- **Unauthorized Substantive Edits Passing Tier A:** `0` (target: 0)
- **Lossless Round-Trip Fidelity:** `100.0%`
