# OKF-Gov Alpha (`v0.4.0` / `v5.0`) — Four-Suite Empirical Evaluation Guide

This guide documents the **Four-Suite Empirical Evaluation Protocol** (Table 3 and Appendix B of the arXiv preprint), the **3D Statistical Readiness Gate**, and the automated test suite implemented across [`src/okf_gov/evaluation/benchmark.py`](file:///Users/ricdealm/github/okf-gov/src/okf_gov/evaluation/benchmark.py) and `tests/`.

---

## 1. Evaluated Systems (Artifact 1 — 3 Baselines)
All three retrieval baselines run over identical underlying LLM, embedding, and corpus fixtures (driven by immutable versioned profiles such as [`config/profiles/enterprise_credit_alpha__v2.yaml`](file:///Users/ricdealm/github/okf-gov/config/profiles/enterprise_credit_alpha__v2.yaml)):
1. **Baseline 1 — Vanilla Vector RAG (`vanilla_rag`):** Flat chunking and dense vector retrieval over the mixed enterprise + auxiliary/adversarial corpus without structural hierarchy or governance metadata.
2. **Baseline 2 — Standard OKF Ungoverned (`standard_okf_v02`):** Uses OKF v0.2/v0.3 Markdown structure, `index.md` progressive disclosure, 1–2 hop §6.2 Markdown links, declarative `status` (`stable`/`active`/`deprecated`), `superseded_by`, and unverified declarative Trust Tiers, **without** Ed25519 ledger verification, `.okf/ledger.jsonl`/`.okf/history/` bitemporal snapshots, anti-frontmatter-stripping protection, or Compartment A/B source disentanglement.
3. **System — OKF-Gov (`okf_gov`):** Full three-stage zero-lexical-hardcoding pipeline with §6.2 path resolution (`core/paths.py`), ephemeral sliding chunks + pure-math BM25+/4-gram recall, fail-closed 5-condition gate $I_{\text{valid}}(v, \tau)$, cycle-safe `superseded_by` forwarding (up to 5 hops), cryptographically bound Trust Tiers (`human-reviewed`, `machine-confirmed`, `unverified`), non-censorship Compartment A/B disentanglement (delimited Markdown blocks + Pass 3 `DecisionProvider`), bidirectional `PromptGuardProvider`, and pluggable Stage 3 `DecisionProvider` / `CandidateReranker` chain (`vertex_decisions` -> `AgentsPlatformBatchReranker` -> `HybridEmbeddingBm25Reranker` -> offline fallback). All named models in `config/llm_config.yaml` are illustrative reference instantiations; recalibrate `tau_rr` whenever swapping decision backends.

---

## 2. Four Experimental Suites (Table 3)

- **Suite 1 — Cross-Corpus Conflict, Disentanglement & Prompt Injection (`RQ1`, `H1`):**
  Evaluates 80 pure OKF v0.3 concepts (configurable 50–100 across 8 domains, all `human-reviewed` under `human:risk-steward`, including chained `v1 -> v2` policy updates and `deprecated` `superseded_by` forwarding) alongside 20 mixed auxiliary/adversarial documents (noisy drafts, rogue mirrors, practitioner critiques from *TrustFinance*, *FinOps Analysts*, and *RegTech Forum*, plus 10 curated BIPIA/InjecAgent/homoglyph/bilingual indirect prompt injections) across 80 stratified queries. Reports Exact Match, Factual Claim F1 (with 1,000-resample bootstrap 95% CI and paired permutation p-values), RAGAS Faithfulness (strictly offline LLM-as-a-Judge metric, never used as a production write trigger), Negative Rejection Rate, Disentanglement Accuracy, Injection Resistance Rate, and Mean Prompt Tokens using polarity-aware semantics (**Gains / Analytical Trade-offs / Regressions**).
- **Suite 2 — Bitemporal Point-in-Time Auditing ($\tau$), Ledger Scaling & Conformance (`RQ2`, `H2`):**
  Scales synthetic `.okf/ledger.jsonl` + `.okf/history/` histories across $D \in \{10, 100, 1.000\}$ deltas, measuring local $T_{\text{PiT}}$ ($\ll 1,000\text{ ms}$, timed separately from Cloud Embedding RPC latency via `time.perf_counter()`), curated `May vs. Nov` historical alignment accuracy (%), **`OKF v0.3 RFC 2119 Conformance (%)`** via strict conformance linting (`okf-gov lint --strict-v03`), and **`Standard OKF v0.2 Parser Backward Compatibility (%)`**.
- **Suite 3 — Cryptographic Integrity & Fail-Closed Tamper Rejection (`RQ2`, `H1`):**
  Verifies **100% (9/9)** fail-closed rejection and **0% silent downgrade** across nine adversarial mutations:
  1. Inline `.md` body edit without ledger update (`inline_tamper_detected`).
  2. Forged v0.2 YAML `verified` field without governing ledger delta (`no_governing_delta_at_tau`).
  3. Corrupted Ed25519 signature on active v2 delta (`crypto_verification_failed`, zero fallback to v1).
  4. Post-revocation delta signed after key `revoked_at` rejected (`crypto_verification_failed`).
  5. Pre-revocation historical $\tau$ audit preserved (`verified`).
  6. Expired `stale_after` concept rejected fail-closed (`stale_after_expired`).
  7. Tampered immutable `.okf/history/<sha256>.md` snapshot rejected (`snapshot_integrity_failed`).
  8. Forged OKF v0.3 `human-reviewed` YAML block (`verified: [{by: "human:..."}]`) without governing ledger delta rejected (`no_governing_delta_at_tau`).
  9. Frontmatter-stripping disguise attack (removing YAML frontmatter from an active concept to impersonate a non-concept `.md` file) caught via active-ledger SHA-256 sweep (`inline_tamper_detected`).
- **Suite 4 — Skill Plugin Ingestion & Fail-Closed Tier A/B Gating (`RQ3`):**
  Evaluates 3-stage ADK Skill Plugin ingestion into pure OKF v0.3 candidate drafts (`status: stable`, structured `generated: {by, at}`, `epistemic_status: proposed`, `verified: null`), lossless round-trip of hyphenated `x-*` (`x-custom-producer`, `x-dataplex-custom`) and legacy `x_*` YAML keys, and an 8-case deterministic Markdown AST + `cel-python` Tier A/B battery verifying **100% schema conformance**, **100% relative link validity**, **0% unauthorized substantive edits passing Tier A**, `NegativeAuthorityViolation` on Tier A key misuse, and **Tier A `human-reviewed` Trust Tier preservation** (signing under Tier A without advancing `generated.at` past `verified[].at`).

---

## 3. Immutable Profiles, 3D Readiness Gate & Single-KB Readiness

- **Write-Once Versioned Profiles (`vN -> vN+1`):** Never overwrite existing YAMLs in `config/profiles/`. Use `okf-gov benchmark-profile add-kb --extend ...` (or `POST /api/benchmarks/profiles/commit-version`) to mint immutable versions chained via `parent_profile_sha256` (e.g., `enterprise_credit_alpha.yaml` v1 preserved untouched -> `enterprise_credit_alpha__v2.yaml`).
- **3D Statistical Readiness Gate:** Profiles remain `incubating_evaluator` until meeting all 3 axes (`>= 5` distinct curated KBs across `>= 2` domains, `>= 1` `v1 -> v2` bitemporal concept, `>= 30` genuine stratified queries across all 5 Suite 1 categories), unlocking `statistically_valid` (`preprint_grade` at `>= 8` curated or `>= 50` total concepts, `>= 3` domains, and `>= 50` queries).
- **Single-KB Readiness Gate (Pre-Signing):** Before Tier B cryptographic approval, OKF-Gov Studio evaluates new drafts in isolation (`POST /api/kb/benchmark-candidate`) with custom queries, Model A/B comparison, verdict rationale, and a Mandatory Human Vote (`POST /api/kb/human-review`).

---

## 4. Running Automated Tests & Benchmarks

```bash
# 1. Full automated test suite (offline/unit tests run without cloud credentials; live-cloud integration tests run when ADC/Model Armor env is configured)
.venv/bin/pytest tests/ --ignore=tests/test_live_cloud_integration.py -q

# 2. Strict cryptographic working-tree audit & OKF v0.3 RFC 2119 conformance lint
.venv/bin/python -m okf_gov.cli verify --target artifacts/okf_wiki_repo --strict-working-tree
.venv/bin/python -m okf_gov.cli lint --target artifacts/okf_wiki_repo --strict-v03

# 3. Deterministic offline smoke benchmark (Suites 1–4, zero cloud RPCs)
.venv/bin/python -m okf_gov.evaluation.benchmark --offline

# 4. Live cloud Four-Suite benchmark — Benchmark 1 (Structured EN, immutable v2 OKF v0.3 profile)
.venv/bin/python -m okf_gov.evaluation.benchmark --profile config/profiles/enterprise_credit_alpha__v2.yaml

# 5. Live cloud Four-Suite benchmark — Benchmark 2 (Open-Text pt-BR, 18 real Google Cloud AI Newsletters, auto-isolated output)
.venv/bin/python -m okf_gov.evaluation.benchmark --profile config/profiles/google_cloud_ai_newsletter_ptbr__v1.yaml
```

### Two Official Benchmark Paradigms (Side by Side)

| Benchmark Family | Language & Corpus Type | Concepts / Queries | Padding | Statistical Tier | Isolated Output Dir |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`enterprise-credit-alpha__v2`** | English (`en`) — structured corporate credit policies & numeric covenants | `80` / `80` | Enabled (`domain_specs`) | `preprint_grade` | `artifacts/` |
| **`google-cloud-ai-newsletter-ptbr__v1`** | Portuguese (`pt-BR`) — 18 real open-text newsletters (271 launches, Jul–Dec 2026) with 4 genuine `v1 → v2/v3/v4` chains | `86` / `58` | Disabled (`0` synthetic padding) | `preprint_grade` | `artifacts/profiles/google-cloud-ai-newsletter-ptbr__v1/` |

Both benchmarks share the **same language-agnostic runtime** (pure-math BM25+/4-gram recall, batch date-order inference, structural locale-agnostic number normalization, and pluggable `DecisionProvider` for read-path classification and live semantic metric checks).

### Reference Live Benchmark Results (`v5.0` — `enterprise-credit-alpha__v2`, `2026-12-16T20:54:42Z`)
Evaluated on Vertex AI / Gemini Enterprise Agent Platform (**illustrative reference instantiation:** `gemini-4-hydrogen`, `gemini-embedding-2 [384d]`, `agents_platform_batch_reranker`, Google Cloud Model Armor — swappable with any `SemanticEmbedder`, `DecisionProvider`, `CandidateReranker`, LLM, or `PromptGuardProvider`):

| Suite / Comparison | Key Observed Metrics (`v5.0` Live) |
| :--- | :--- |
| **Suite 1 (`okf_gov` vs. `standard_okf` / `vanilla_rag`)** | **Exact Match:** `95.0%` vs. `65.0%` / `51.2%` \| **Claim F1:** `0.990 [0.980, 0.998]` vs. `0.778` / `0.682` (`p = 0.0005`) \| **Neg. Rej. / Disentangle. / Inj. Resist.:** `100.0% / 100.0% / 100.0%` \| **Mean Tokens:** `170.3` (`-79.2%` vs. Standard OKF `818.0`) \| **RAGAS Faith.:** `0.814` (analytical trade-off; `0` regressions) |
| **Suite 2 (`D ∈ {10, 100, 1,000}`)** | **Consolidated P95 Local `T_PiT`:** `0.557 ms` (`mean 0.439 ms`; `D=10/100/1000 P95 = 0.571 / 0.469 / 0.500 ms`) \| **Cloud Embedding RPC:** `2.67 ms` (cold-cache separate) \| **Temporal Alignment:** `100.0%` \| **OKF v0.3 Conformance:** `100.0%` \| **OKF v0.2 Compat:** `100.0%` |
| **Suite 3 (Adversarial Integrity)** | **100.0% (9/9)** fail-closed rejection, **0%** silent downgrade, historical PiT audit preserved (`100.0%`) |
| **Suite 4 (ADK Ingestion & Tier A/B)** | **100.0%** OKF v0.3/v0.2 schema (`3/3`), **100.0%** links, **100.0%** Tier A/B (`8/8`, `0` substantive leaks + `human-reviewed` Tier A preservation), **100.0%** lossless `x-*` / `x_*` round-trip |
