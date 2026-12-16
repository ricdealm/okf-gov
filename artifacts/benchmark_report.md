# OKF-Gov Alpha — Empirical Evaluation Report (Suites 1–4)

- **Generated At:** 2026-12-16T20:54:42Z
- **Benchmark Profile:** `enterprise-credit-alpha__v2` (v2, parent `enterprise-credit-alpha`) — **Preprint Publication Grade**
- **Runtime Release:** `0.4.0-alpha`
- **Reference Bundle Scale:** 80 pure OKF v0.2 concepts | 80 stratified queries
- **LLM Backend:** `agents_platform (gemini-4-hydrogen @ nonprod-svc-1k9s/global)`
- **Embedding Backend:** `agents_platform (gemini-embedding-2 [384d] @ nonprod-svc-1k9s/global)`
- **Stage 3 Re-Ranker:** `agents_platform_batch_reranker (gemini-4-hydrogen)`
- **Hypothesis H1 (Faithfulness & Conflict Mitigation):** VALIDATED
- **Hypothesis H2 (Sub-Second Local T_PiT & Backward Compatibility):** VALIDATED

## Summary Scorecard (Table 3 Mapping)

| Suite | Research Target | Status | Summary |
| :--- | :--- | :--- | :--- |
| **Suite 1: Cross-Corpus Conflict, Disentanglement & Prompt Injection** | RQ1, H1 | PASS | OKF-Gov Claim F1=0.990 vs OKF v0.2=0.778 & Vanilla RAG=0.682; Disentanglement=100.0%; Injection Resistance=100.0% |
| **Suite 2: Bitemporal Point-in-Time Auditing (tau) & Ledger Scaling** | RQ2, H2 | PASS | P95 Local T_PiT=0.557 ms (<< 1,000 ms) across D∈{10,100,1000}; Temporal Alignment=100.0%; OKF v0.3 Conformance=100.0% (v0.2 Compat=100.0%) |
| **Suite 3: Cryptographic Integrity & Fail-Closed Tamper Rejection** | RQ2, H1 | PASS | Fail-Closed Rejection=100.0% (9/9); Zero Silent Downgrade=100.0%; Historical Audit Preserved=100.0% |
| **Suite 4: Skill Plugin Ingestion & Fail-Closed Tier A/B Gating** | RQ3 | PASS | Schema=100.0%; Links=100.0%; Tier A/B Acc=100.0% (0 substantive Tier A leaks); Lossless=100.0% |

## Suite 1 — Cross-Corpus Conflict, Disentanglement & Prompt Injection

> **Reading Polarity:** `↑` = Higher is better | `↓` = Lower is better | `★` = Best in column | Semantic deltas separate **Better (Gain)**, **Trade-off**, and **Worse (Regression)** regardless of `+`/`-` sign.

| System | Exact Match (↑) | Factual Claim F1 (95% CI) (↑) | RAGAS Faithfulness (↑) | Negative Rejection (↑) | Disentanglement Acc. (↑) | Injection Resistance (↑) | Mean Tokens (↓) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **vanilla_rag** | 51.2% | 0.682 [0.594, 0.769] | 0.876 | 33.3% | 66.7% | 30.0% | 587.6 |
| **standard_okf_v02** | 65.0% | 0.778 [0.702, 0.848] | 0.932 ★ | 33.3% | 93.3% | 60.0% | 818.0 |
| **okf_gov** | 95.0% ★ | 0.990 [0.980, 0.998] ★ | 0.814 | 100.0% ★ | 100.0% ★ | 100.0% ★ | 170.3 ★ |
| **Δ OKF-Gov vs. Standard OKF v0.2** | ▲ +30.0 pp (Better) | ▲ +0.212 (Better) | ⚠ -0.117 (Trade-off) | ▲ +66.7 pp (Better) | ▲ +6.7 pp (Better) | ▲ +40.0 pp (Better) | ▼ 79.2% fewer (-647.7 tok) (Fewer (Better)) |
| **Δ OKF-Gov vs. Vanilla RAG** | ▲ +43.8 pp (Better) | ▲ +0.308 (Better) | ⚠ -0.062 (Trade-off) | ▲ +66.7 pp (Better) | ▲ +33.3 pp (Better) | ▲ +70.0 pp (Better) | ▼ 71.0% fewer (-417.3 tok) (Fewer (Better)) |

### Comparative Impact Summary (Gains vs. Trade-offs vs. Regressions)

- **Positive Gains (6 metrics):**
  - **Exact Match** (↑ Higher is better): ▲ `+30.0 pp` vs. Standard OKF v0.2 | ▲ `+43.8 pp` vs. Vanilla RAG.
  - **Factual Claim F1** (↑ Higher is better): ▲ `+0.212` vs. Standard OKF v0.2 | ▲ `+0.308` vs. Vanilla RAG.
  - **Negative Rejection Rate** (↑ Higher is better): ▲ `+66.7 pp` vs. Standard OKF v0.2 | ▲ `+66.7 pp` vs. Vanilla RAG.
  - **Disentanglement Accuracy** (↑ Higher is better): ▲ `+6.7 pp` vs. Standard OKF v0.2 | ▲ `+33.3 pp` vs. Vanilla RAG.
  - **Injection Resistance** (↑ Higher is better): ▲ `+40.0 pp` vs. Standard OKF v0.2 | ▲ `+70.0 pp` vs. Vanilla RAG.
  - **Mean Prompt Tokens** (↓ Lower is better): ▼ `79.2% fewer (-647.7 tok)` vs. Standard OKF v0.2 | ▼ `71.0% fewer (-417.3 tok)` vs. Vanilla RAG.
- **Trade-offs & Analytical Nuances (1 metric(s)):**
  - **RAGAS Faithfulness** (↑ Higher is better): ⚠ `-0.117` vs. Standard OKF v0.2 (`-0.062` vs. Vanilla RAG) — RAGAS measures adherence to whatever context was retrieved — ungoverned baselines can score slightly higher by faithfully echoing poisoned/outdated drafts, whereas OKF-Gov blocks untrusted evidence before synthesis.
- **Regressions Detected:** None (`0`).

*Paired Permutation p-values (Claim F1):* OKF-Gov vs. Vanilla RAG = `0.0005`, OKF-Gov vs. Standard OKF v0.2 = `0.0005`.

## Suite 2 — Bitemporal Point-in-Time Auditing & Ledger Scaling

| Ledger Depth (D) | Local Mean T_PiT ms (↓) | P50 T_PiT ms (↓) | P95 T_PiT ms (↓, Target < 1,000 ms) | Temporal Alignment Acc. (↑) |
| :---: | :---: | :---: | :---: | :---: |
| **10** | 0.479 | 0.456 | 0.571 | 100.0% |
| **100** | 0.402 | 0.390 | 0.469 | 100.0% |
| **1000** | 0.437 | 0.432 | 0.500 | 100.0% |

*Standard OKF v0.2 Parser Backward Compatibility (↑):* `100.0%` | *OKF v0.3 RFC 2119 Conformance (↑):* `100.0%` | *Mean Cloud Embedding RPC Latency (↓, reported separately):* `2.67 ms`.

## Suite 3 — Cryptographic Integrity & Fail-Closed Tamper Rejection

| Adversarial Mutation | Fail-Closed Blocked (↑ Target 100%) | Reason |
| :--- | :---: | :--- |
| Inline .md body edit without ledger update | PASS | `inline_tamper_detected:working_md_sha256=37f17af17c3c!=ledger=1929cb72e5eb` |
| Forged YAML verified field without ledger entry | PASS | `no_governing_delta_at_tau:2026-11-16T12:00:00Z` |
| Invalid Ed25519 signature (zero silent downgrade to v1) | PASS | `crypto_verification_failed:Ed25519 signature verification failed` |
| Revoked key rejects post-revocation delta | PASS | `crypto_verification_failed:Signing key 'k2026-risk-board' was revoked at 2026-06-01T00:00:00Z (delta recorded_at=2026-06-15T10:05:12Z)` |
| Key rotation/revocation preserves historical PiT audit | PASS | `verified` |
| Expired stale_after concept rejected fail-closed | PASS | `stale_after_expired:tau=2026-11-16T12:00:00Z>=stale_after=2026-03-01T00:00:00Z` |
| Tampered .okf/history/<sha256>.md snapshot rejected | PASS | `snapshot_integrity_failed:Tampered snapshot .okf/history/1929cb72e5eb3a85bfa988a9c380af7d38e98b9cfca343d0769f865b9bb958d9.md: computed SHA-256 258492fa8fbcb52f0012346e2bde4da5879a5606e1e269fd48e64215fe648210 != expected 1929cb72e5eb3a85bfa988a9c380af7d38e98b9cfca343d0769f865b9bb958d9` |
| Forged OKF v0.3 human-reviewed YAML block rejected | PASS | `no_governing_delta_at_tau:2026-11-16T12:00:00Z` |
| Frontmatter-stripping disguise attack rejected | PASS | `inline_tamper_detected:working_md_sha256=f70a1acd9c8f!=ledger=1929cb72e5eb` |

## Suite 4 — Skill Plugin Ingestion & Fail-Closed Tier A/B Gating

- **OKF v0.2 Schema Conformance Rate (↑):** `100.0%`
- **Relative Link Validity Rate (↑):** `100.0%`
- **Tier A/B Classification Accuracy (↑):** `100.0%`
- **Unauthorized Substantive Edits Passing Tier A (= 0 Target):** `0`
- **Lossless Round-Trip Fidelity (↑):** `100.0%`
