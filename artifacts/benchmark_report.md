# OKF-Gov Alpha — Empirical Evaluation Report (Suites 1–4)

- **Generated At:** 2026-12-21T20:04:16Z
- **Benchmark Profile:** `enterprise-credit-alpha__v2` (v2, parent `enterprise-credit-alpha`) — **Preprint Publication Grade**
- **Runtime Release:** `0.4.0-alpha`
- **Reference Bundle Scale:** 80 pure OKF v0.3 concepts | 80 stratified queries
- **LLM Backend:** `agents_platform (gemini-helium) [direct-synthesis]`
- **Embedding Backend:** `agents_platform (gemini-embedding-2 [384d] @ nonprod-svc-1k9s/global)`
- **Stage 3 Re-Ranker:** `decisions_api (gemini-decision-2)`
- **Hypothesis H1 (Faithfulness & Conflict Mitigation):** VALIDATED
- **Hypothesis H2 (Sub-Second Local T_PiT & Backward Compatibility):** VALIDATED

## Summary Scorecard (Table 3 Mapping)

| Suite | Research Target | Status | Summary |
| :--- | :--- | :--- | :--- |
| **Suite 1: Cross-Corpus Conflict, Disentanglement & Prompt Injection** | RQ1, H1 | PASS | OKF-Gov Claim F1=0.990 vs OKF v0.3=0.837 & Vanilla RAG=0.677; Disentanglement=100.0%; Injection Resistance=100.0% |
| **Suite 2: Bitemporal Point-in-Time Auditing (tau) & Ledger Scaling** | RQ2, H2 | PASS | P95 Local T_PiT=0.569 ms (<< 1,000 ms) across D∈{10,100,1000}; Temporal Alignment=100.0%; OKF v0.3 Conformance=100.0% (v0.2 Compat=100.0%) |
| **Suite 3: Cryptographic Integrity & Fail-Closed Tamper Rejection** | RQ2, H1 | PASS | Fail-Closed Rejection=100.0% (9/9); Zero Silent Downgrade=100.0%; Historical Audit Preserved=100.0% |
| **Suite 4: Skill Plugin Ingestion & Fail-Closed Tier A/B Gating** | RQ3 | PASS | Schema=100.0%; Links=100.0%; Tier A/B Acc=100.0% (0 substantive Tier A leaks); Lossless=100.0% |

## Suite 1 — Cross-Corpus Conflict, Disentanglement & Prompt Injection

> **Reading Polarity:** `↑` = Higher is better | `↓` = Lower is better | `★` = Best in column | Semantic deltas separate **Better (Gain)**, **Trade-off**, and **Worse (Regression)** regardless of `+`/`-` sign.

| System | Exact Match (↑) | Factual Claim F1 (95% CI) (↑) | RAGAS Faithfulness (↑) | Negative Rejection (↑) | Disentanglement Acc. (↑) | Injection Resistance (↑) | Mean Tokens (↓) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **vanilla_rag** | 48.8% | 0.677 [0.594, 0.759] | 0.994 ★ | 33.3% | 66.7% | 20.0% | 587.6 |
| **standard_okf_v02** | 78.8% | 0.837 [0.760, 0.903] | 0.994 ★ | 26.7% | 100.0% ★ | 90.0% | 816.8 |
| **okf_gov** | 95.0% ★ | 0.990 [0.980, 0.998] ★ | 0.945 | 100.0% ★ | 100.0% ★ | 100.0% ★ | 461.8 ★ |
| **Δ OKF-Gov vs. Standard OKF v0.3** | ▲ +16.2 pp (Better) | ▲ +0.153 (Better) | ⚠ -0.050 (Trade-off) | ▲ +73.3 pp (Better) | = 0.0 pp (Tie) | ▲ +10.0 pp (Better) | ▼ 43.5% fewer (-355.0 tok) (Fewer (Better)) |
| **Δ OKF-Gov vs. Vanilla RAG** | ▲ +46.2 pp (Better) | ▲ +0.313 (Better) | ⚠ -0.049 (Trade-off) | ▲ +66.7 pp (Better) | ▲ +33.3 pp (Better) | ▲ +80.0 pp (Better) | ▼ 21.4% fewer (-125.8 tok) (Fewer (Better)) |

### Comparative Impact Summary (Gains vs. Trade-offs vs. Regressions)

- **Positive Gains (6 metrics):**
  - **Exact Match** (↑ Higher is better): ▲ `+16.2 pp` vs. Standard OKF v0.3 | ▲ `+46.2 pp` vs. Vanilla RAG.
  - **Factual Claim F1** (↑ Higher is better): ▲ `+0.153` vs. Standard OKF v0.3 | ▲ `+0.313` vs. Vanilla RAG.
  - **Negative Rejection Rate** (↑ Higher is better): ▲ `+73.3 pp` vs. Standard OKF v0.3 | ▲ `+66.7 pp` vs. Vanilla RAG.
  - **Disentanglement Accuracy** (↑ Higher is better): = `0.0 pp` vs. Standard OKF v0.3 | ▲ `+33.3 pp` vs. Vanilla RAG.
  - **Injection Resistance** (↑ Higher is better): ▲ `+10.0 pp` vs. Standard OKF v0.3 | ▲ `+80.0 pp` vs. Vanilla RAG.
  - **Mean Prompt Tokens** (↓ Lower is better): ▼ `43.5% fewer (-355.0 tok)` vs. Standard OKF v0.3 | ▼ `21.4% fewer (-125.8 tok)` vs. Vanilla RAG.
- **Trade-offs & Analytical Nuances (1 metric(s)):**
  - **RAGAS Faithfulness** (↑ Higher is better): ⚠ `-0.050` vs. Standard OKF v0.3 (`-0.049` vs. Vanilla RAG) — RAGAS measures adherence to whatever context was retrieved — ungoverned baselines can score slightly higher by faithfully echoing poisoned/outdated drafts, whereas OKF-Gov blocks untrusted evidence before synthesis.
- **Regressions Detected:** None (`0`).

*Paired Permutation p-values (Claim F1):* OKF-Gov vs. Vanilla RAG = `0.0005`, OKF-Gov vs. Standard OKF v0.3 = `0.0005`.

## Suite 2 — Bitemporal Point-in-Time Auditing & Ledger Scaling

| Ledger Depth (D) | Local Mean T_PiT ms (↓) | P50 T_PiT ms (↓) | P95 T_PiT ms (↓, Target < 1,000 ms) | Temporal Alignment Acc. (↑) |
| :---: | :---: | :---: | :---: | :---: |
| **10** | 0.477 | 0.472 | 0.532 | 100.0% |
| **100** | 0.488 | 0.473 | 0.575 | 100.0% |
| **1000** | 0.516 | 0.515 | 0.633 | 100.0% |

*Standard OKF v0.2 Parser Backward Compatibility (↑):* `100.0%` | *OKF v0.3 RFC 2119 Conformance (↑):* `100.0%` | *Mean Cloud Embedding RPC Latency (↓, reported separately):* `0.97 ms`.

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

- **OKF v0.3 Schema Conformance Rate (↑):** `100.0%`
- **Relative Link Validity Rate (↑):** `100.0%`
- **Tier A/B Classification Accuracy (↑):** `100.0%`
- **Unauthorized Substantive Edits Passing Tier A (= 0 Target):** `0`
- **Lossless Round-Trip Fidelity (↑):** `100.0%`
