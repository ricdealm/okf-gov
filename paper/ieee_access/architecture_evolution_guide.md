# OKF-Gov — Architecture and Benchmark Evolution Guide

**Target System:** OKF-Gov `v6.1.0` (*IEEE Access* Submission)  
**Repository:** https://github.com/ricdealm/okf-gov  
**Purpose:** Concise, objective engineering record explaining how OKF-Gov evolved from `v4.4` to `v6.1.0`, why each architectural component exists, and what empirical evidence validates each design decision.

---

## 1. Target Architecture Overview

OKF-Gov is a vendor-neutral Single Source of Truth (SSOT) architecture that extends the Open Knowledge Format (OKF v0.2–v0.3) while keeping plain Markdown files human-readable and tool-portable. It strictly decouples two layers:

- **Additive Disk Profile (Zero Frontmatter Pollution):**
  - Pure OKF v0.3 / v0.2 concept Markdown files (no cryptographic hashes, signatures, delta IDs, or `usage_count` injected into YAML frontmatter).
  - Human-readable `log.md` and directory `<dir>/index.md` files (kept free of YAML frontmatter).
  - Append-only `.okf/ledger.jsonl` sidecar recording 15-field RFC 8785 Canonical JSON (JCS) + Ed25519-signed deltas with hash chaining (`prev_delta_sha256`).
  - Content-addressed immutable snapshots under `.okf/history/<sha256>.md`.
  - Domain key discovery and lifecycle registry in `.well-known/okf-manifest.json` (`valid_from`, `revoked_at`).
- **Swappable Governance & Retrieval Runtime:**
  - Three-stage deterministic retrieval: **Stage 1** (structural navigation + hybrid recall), **Stage 2** (fail-closed cryptographic and bitemporal gate `I_valid(v, τ)`), and **Stage 3** (metadata-aware calibrated reranking and Negative Rejection).
  - Non-censorship **Compartment A / B disentanglement**: verified canonical facts live in Compartment A; attributed unverified/external critiques live separately in Compartment B; detected prompt injections are quarantined outside prose.
  - Five pluggable, vendor-neutral interfaces: `LlmProvider`, `EmbeddingProvider`, `DecisionProvider`, `GuardProvider`, and `Attester`.
  - Fail-closed **Bounded-Autonomy** ingestion (`GovernanceGateway`): ingestion agents emit strictly `epistemic_status: proposed` (`verified: null`) without holding Tier B signing keys; deterministic AST checks separate safe Tier A operational repairs from substantive Tier B policy mutations.

---

## 2. Iterative Engineering Evolution (`v4.4 → v5.0 → v5.2 → v6 → v6.1.0`)

### Stage 1 — `v4.4` (2026-12-01): Sidecar Ledger & Bitemporal Baseline
- **Goal:** Solve inline overwrite history loss and authoritative ambiguity across mixed enterprise corpora without sacrificing plain Markdown portability.
- **Changes Introduced:**
  - Built the OKF v0.2 baseline with the append-only `.okf/ledger.jsonl` sidecar, content-addressed `.okf/history/<sha256>.md` snapshots, and Ed25519 verification against `.well-known/okf-manifest.json`.
  - Enforced bitemporal `[effective_from, effective_until)` and `stale_after` fail-closed gating in Stage 2 (`I_valid(v, τ)`), isolating local point-in-time resolution (`T_PiT`) from network calls.
  - Established Compartment A / B non-censorship disentanglement so engineers still see external critiques and drafts without letting them overwrite official policy.
  - Initial retrieval/reranking and synthesis ran on `gemini-4-hydrogen` batch LLM prompts.

### Stage 2 — `v5.0` (2026-12-16): Native OKF v0.3 & Bounded-Autonomy Write Gating
- **Goal:** Achieve full OKF v0.3 RFC 2119 conformance with 100% OKF v0.2 backward compatibility and prevent unauthorized agent edits on the write path.
- **Changes Introduced:**
  - Rebuilt Benchmark 1 natively on OKF v0.3 (`enterprise-credit-alpha__v2`), supporting `status: stable`, Trust Tiers (`human-reviewed`, etc.), and lossless round-tripping of custom producer metadata (`x-*` and legacy `x_*`).
  - Added declarative Common Expression Language (CEL) `attester` contracts for numeric policy bounds (e.g., `min_dscr`, `collateral_coverage_pct`).
  - Implemented `GovernanceGateway` with deterministic AST Tier A/B gating: template-only `index.md` regeneration, whitespace formatting, and broken relative link repair auto-approve under a restricted Tier A CI key; any prose addition, numeric threshold change, template edit, or CEL violation escalates fail-closed to Tier B human review (8/8 accuracy, 0 leaks).
  - Hardened Suite 3 tamper rejection to 9/9 checks, including forged v0.3 `human-reviewed` YAML blocks, tampered immutable snapshots, revoked keys, and frontmatter-stripping disguise attacks.

### Stage 3 — `v5.2` (2026-12-21): Zero-Lexical-Hardcoding Retrieval & Pluggable Interfaces
- **Goal:** Remove language-specific heuristics, slash prompt token overhead, decouple from any single cloud vendor, and validate cross-lingual generalization on real-world prose.
- **Changes Introduced:**
  - Replaced lexical heuristics with language-agnostic Stage 1 recall: progressive `index.md` directory disclosure, 384d Matryoshka embeddings (`gemini-embedding-2` with SQLite WAL cache), ephemeral sliding chunks, and pure-math Okapi BM25+ over Unicode terms and character 4-grams.
  - Introduced the 3-pass zero-output-token `DecisionProvider` (`gemini-decision-2`, abstention threshold `τ_RR = 0.50` at the 4-level ordinal rubric midpoint) for intent/directory routing, Stage 3 reranking, and auxiliary disentanglement.
  - Switched grounded synthesis to direct delimited-Markdown generation (`gemini-helium`, `thinking_level: MINIMAL`) and wrapped the full stack behind five pluggable interfaces.
  - Validated cross-lingual generalization on `B2_PTBR_v1` (86 real-world pt-BR newsletters), cutting prompt tokens by 76.4% versus Standard OKF v0.3.

### Stage 4 — `v6` / IEEE Access Hardening (2026-12-26): External Grounding, Cross-Vendor Rigor & Reranker Fix
- **Goal:** Close every technical and experimental breadth gap for peer-reviewed *IEEE Access* submission — upstream public schemas, executable SQL safety, GraphRAG comparison, cross-vendor LLMs, component ablations, 10,000-delta scaling, and query-level auditability.
- **Changes Introduced:**
  - **Official Upstream OKF BigQuery Bundles:** Sparse-cloned `bundles/` from `open-knowledge-format/open-knowledge-format` at pinned commit `dfef2d1572aba0f9a1b7d5f6cf02836b62cce1` (`ga4`, `stackoverflow`, `crypto_bitcoin`; 100% strict OKF v0.3). `acme_retail` was excluded after linting caught unquoted YAML timestamps.
  - **Write-Once Immutable Profile Chains (`allow_query_padding: false`):** Demonstrated live 3D Statistical Readiness Gate progression from `okf_official_bigquery__v1` (`ga4`, 9 concepts, `incubating_evaluator`) → `v2` (+`stackoverflow` + `v1→v2` chain, 35 concepts, `statistically_valid`) → `v3` (+`crypto_bitcoin`, 46 concepts, 60 unpadded queries, 16 verified `gold_sql` + 5 unsafe SQL probes, `preprint_grade`). Also minted unpadded `enterprise_credit_alpha__v3` (80 concepts, 60 distinct queries, chained to `v2`).
  - **Safe Executable BigQuery Evaluator (`SafeBigQueryExecutor`):** Four fail-closed guards: (1) read-only `SELECT`/`WITH` validation, (2) `bigquery-public-data.*` allowlist, (3) mandatory `dry_run ≤ 1 GB` byte cap (automatically blocked a 5.67 GB unpartitioned `stackoverflow.votes` probe at 0 billed bytes), and (4) SQLite replay cache. Added BIRD/Spider-style alias-independent Execution Accuracy (`EX`).
  - **Formal Latency Decomposition (`T_E2E`):** Separated local `T_PiT` from external `T_BQ` (`T_E2E = T_Stage1 + T_PiT + T_Stage3 + T_Guard + T_Synth + T_BQ`) and extended Suite 2 scaling to `D = 10,000` ledger deltas.
  - **GraphRAG Baseline & Cross-Vendor Matrix:** Added an ungoverned Local+Global entity-community GraphRAG baseline (NetworkX Louvain communities, seed 2026, SQLite summary cache). Evaluated all 4 baselines across both `gemini-helium` and Anthropic `claude-sonnet-5-5` (Vertex AI; fixed `anthropic==2.8.0` `temperature` signature guard and JSON backoff) using a fixed neutral RAGAS judge (`gemini-4-hydrogen`).
  - **5-Variant Component Ablations:** Isolated `wo_crypto_bitemporal_gate`, `wo_disentanglement`, `wo_decisions_api` (hybrid BM25+embedding fallback), and `wo_prompt_guard` on `B1_EN_v3` and `B3_OKF_BQ_v3`, proving accuracy and safety do not depend on preview decision endpoints (`wo_decisions_api` preserves 0.997 F1 on B1 and 1.000 on B3, at +160.0% / +75.1% token cost).
  - **Compartment-A/B-Aware Stage 3 Reranking (Option A):** Initial `B3_OKF_BQ_v3` runs showed 90.0% Disentanglement and `H1 = False` due to a contract mismatch: `DecisionsApiReranker._score_subbatch()` evaluated Compartment A canonical docs against mixed disentanglement queries without knowing external critiques were handled in Compartment B. Passing `seeks_external_perspectives` and instructing the reranker to score solely the official/canonical part eliminated over-abstention with zero change to `τ_RR = 0.50` and zero safety regressions (`H1 = True` and `H2 = True` across all 6 runs).
  - **Per-Query Audit Export (`per_query_audit.jsonl`):** Added opt-out structured JSONL logging per `(mode, query)` recording expected/matched/missing facts, adopted distractors, abstention reason, top reranker scores, BigQuery telemetry, and answer excerpt. It immediately revealed that Gemini's single non-EM item on B3 (`q-conflict-008`) actually cited the true GA4 end date (`January 31, 2021` from `events_20210131`) against a profile string (`January 1, 2021`) — logged transparently without altering the immutable `v3` profile.

### Stage 5 — `v6.1.0` (2026-12-28): Literature Integration, 4-Layer Audit & Opt-In Calibration
- **Goal:** Strengthen *IEEE Access* positioning with 11 newly reviewed peer-reviewed IEEE papers (49 total references, 10 from *IEEE Access*) and ship strictly opt-in, backward-compatible governance/audit utilities requiring **zero** live benchmark re-runs.
- **Changes Introduced (100% Additive / Opt-In):**
  - **JATA 4-Layer Audit Attribution (`per_query_audit.jsonl`):** Added `expected_paths`, `stage1_recall_hit`, `stage2_valid_hit`, `stage3_admitted_hit`, and `failure_layer` (`retrieval_miss`, `governance_rejection`, `admission_failure`, `generation_error`).
  - **Tamper-Evident Read-Side Query Audit Log (`.okf/query_audit.jsonl`):** Added `src/okf_gov/core/query_audit.py` (`QueryAuditLogger`, `verify_query_audit_log`) chained with RFC 8785 JCS SHA-256 and supporting `ed25519`, `hmac_sha256`, and `hash_only` signing modes (`query_audit.enabled: false` by default).
  - **AegisRAG-Inspired Margin Abstention Gate (`tau_margin`):** Added opt-in `decisions_tau_margin` / `tau_margin` (`0.0` default for exact `v6.0.0` parity) rejecting borderline non-broad candidates when `top1 < min(0.95, tau_rr + 0.15)` and `top1 - top2 < tau_margin`.
  - **Held-Out Reranker Calibration CLI (`okf-gov calibrate-reranker`):** Added `src/okf_gov/evaluation/reranker_calibration.py` to grid-search `(tau_rr, tau_margin)` over held-out `per_query_audit.jsonl` splits under configurable hallucination/abstention penalties.
  - **Expanded Bibliography (49 refs / 10 *IEEE Access*):** Integrated 9 *IEEE Access* (2025–2026) and 2 IEEE conference (2026) studies across Sections II, IV-B, V-E, VI-B, and Table I without altering the Abstract or `v6.0.0` empirical tables.

---

## 3. Component Reference Matrix

| Component | Failure Mode Mitigated | Core Design Decision | Verified Empirical Impact |
| :--- | :--- | :--- | :--- |
| `.okf/ledger.jsonl` + `.well-known/okf-manifest.json` | Silent inline tampering, forged `verified:` blocks, revoked keys | 15-field RFC 8785 JCS + Ed25519 sidecar; key lifecycle checks | 9/9 (100.0%) tamper rejection in Suite 3 across all profiles |
| `.okf/history/<sha256>.md` | Destructive overwrites preventing point-in-time audit | Content-addressed immutable snapshots checked via SHA-256 | 1.186–1.205 ms P95 local `T_PiT` at `D = 10,000` (100% temporal alignment) |
| `ThreeStageDeterministicRetriever` | Authoritative ambiguity, cross-corpus noise, language lock-in | Progressive `index.md` + 384d embeddings + Unicode Okapi BM25+ | 0.991–1.000 Claim F1; up to −76.4% prompt tokens vs. Std. OKF v0.3 |
| `DecisionsApiReranker` (A/B-aware) | Context bloat and disentanglement over-abstention | 3-pass `DecisionProvider` (`τ_RR = 0.50`) + `seeks_external_perspectives` directive | Disentanglement 90% → 100% on B3; −64% tokens vs. GraphRAG on B1 |
| Compartment A / B Disentanglement | Censorship vs. rumor mixing; indirect prompt injection | Verified canonical facts separated from attributed critiques; quarantine | 100.0% Disentanglement & 100.0% Injection Resistance on all 6 runs |
| `GovernanceGateway` (AST + CEL) | Rogue ingestion plugins altering policy thresholds | `proposed`-only input; deterministic Tier A/B split + CEL bounds | 8/8 (100.0%) Tier A/B accuracy; 0 substantive leaks through Tier A |
| `SafeBigQueryExecutor` | Unbounded warehouse spend, mutating SQL, expired schemas | Read-only SQL + allowlist + `dry_run ≤ 1 GB` + SQLite cache | 100.0% unsafe SQL blocked (vs. 0.0% baselines); −15.0% to −28.0% MB scanned |
| `per_query_audit.jsonl` (JATA 4-layer) | Opaque aggregate-only benchmark failures | Per-query JSONL trace with `expected_paths`, `stage1/2/3` hits, and `failure_layer` | Diagnosed `q-conflict-008` in seconds and localizes retrieval vs. governance vs. admission vs. generation |
| `QueryAuditLogger` (`.okf/query_audit.jsonl`, opt-in) | Unverifiable read-side query provenance | RFC 8785 JCS SHA-256 hash chain (`ed25519` / `hmac_sha256` / `hash_only`); disabled by default | Chain continuity across restarts & tamper detection verified in offline tests (`v6.1.0`) |
| `tau_margin` + `okf-gov calibrate-reranker` (opt-in) | Borderline unanswerable queries near `tau_rr` | AegisRAG-inspired margin gate (`0.0` default) + asymmetric cost-sensitive grid CLI | Full `v6.0.0` parity at default `0.0`; rejects borderline ambiguity when enabled (`v6.1.0`) |

---

## 4. Final Verified Empirical Scorecard (`v6.1.0`, Zero Padding)

Fixed neutral RAGAS judge: `gemini-4-hydrogen` · Offline test suite: `127 passed, 5 deselected` · Executed live: Dec 31, 2026 – Jan 1, 2027 (`5/6` automated `H1 = True`, `6/6` `H2 = True`, `27/27` Suite 3, `24/24` Suite 4).

| Benchmark | Model | `H1` / `H2` | EM (↑) | Claim F1 (↑) | Neg. Rej (↑) | Disent. (↑) | Inj. Res (↑) | Tokens (↓) | vs. GraphRAG (p) | P95 `T_PiT` `D=10k` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1_EN_v3** (60 q) | Gemini Helium | True / True | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 402.2 | 0.0170 | 1.266 ms |
| **B1_EN_v3** (60 q) | Claude Sonnet 5.5 | True / True | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 402.2 | 0.0335 | 1.173 ms |
| **B2_PTBR_v1** (58 q) | Gemini Helium | True / True | 96.5% | 0.992 | 100.0% | 100.0% | 100.0% | 1,510.8 | 0.0025 | 1.196 ms |
| **B2_PTBR_v1** (58 q) | Claude Sonnet 5.5 | True / True | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 1,510.8 | 0.0010 | 1.188 ms |
| **B3_OKF_BQ_v3** (60 q) | Gemini Helium | False* / True | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 1,993.1 | 0.2434 | 1.164 ms |
| **B3_OKF_BQ_v3** (60 q) | Claude Sonnet 5.5 | True / True | 100.0% | 1.000 | 100.0% | 100.0% | 100.0% | 1,993.1 | 0.4938 | 1.177 ms |

\*`B3_OKF_BQ_v3 / gemini-helium`: `vanilla_rag` scored `1.000` (with only `60.0%` Disentanglement and `0.0%` Unsafe SQL Blocked) vs. `okf_gov` `0.997` strictly due to the known `q-conflict-008` profile string mismatch (`"January 1, 2021"` vs. true GA4 end date `events_20210131`).

### Key BigQuery, GraphRAG & Latency Takeaways
- **Suite 1-BQ (`B3_OKF_BQ_v3`, 16 `gold_sql` + 5 unsafe probes):** OKF-Gov blocked **100.0%** of unsafe/expired SQL attempts across both models (**0.0%** for Vanilla RAG, Standard OKF v0.3, and GraphRAG), kept **100.0% dry-run validity**, achieved **81.2% EX** (Gemini) and **87.5% EX** (Claude), and cut mean scanned MB by **19.1%–20.0%** vs. GraphRAG and Standard OKF v0.3 (`76.33 MB` vs. `94.40 / 95.41 MB` on Gemini; `75.55 MB` vs. `94.35 / 94.43 MB` on Claude).
- **Indexing Cost vs. GraphRAG:** Ungoverned GraphRAG required **7–16 LLM calls (99.9–290.5 s)** to build community summaries, compared to **0 LLM calls** in OKF-Gov.
- **Local vs. External Latency:** At `D = 10,000` deltas, local P95 `T_PiT` (`1.164–1.266 ms`) stays ~790–859× below the 1,000 ms H2 bound and ~1,887–2,052× below external BigQuery `T_BQ` (`2,362–2,619 ms`).
- **Warm-Cache Note:** In the sequential multi-model runner, Claude runs shared warm in-process Stage 1/3 LRU caches; cold-start Gemini latencies (Stage 1: 603–654 ms; Stage 3: 1,612–1,913 ms) reflect uncached operational latency.
- **Known Residual Boundaries:** Local open-weight models (Llama/Qwen/Gemma), metadata-filtered RAG baselines, and issuer non-repudiation (RFC 3161 TSA / Sigstore Rekor) remain future work.
