# Preprint Revision Guide — OKF-Gov v5.0 (Vendor-Agnostic Architecture)

This document provides publication-ready, section-by-section English updates for the preprint:

> *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*

**Core framing principle:** Every architectural claim in **Section 3** is expressed purely in terms of **abstract, pluggable capability interfaces**. All named commercial models and security services (`gemini-embedding-2`, `gemini-decision-2`, `gemini-helium`, `gemini-4-neon`, `gemini-4-hydrogen`, Google Cloud Model Armor) appear **exclusively in Section 4 (Reference Instantiation & Experimental Setup)** as illustrative experimental examples, never as architectural dependencies.

---

## 1. Abstract & Section 1 (Framing Policy)

**What to update:** Replace any phrasing that implies reliance on a specific cloud provider, LLM family, or hardcoded language heuristic with clear separation between the *portable governance contract* and *swappable neural backends*.

**Suggested English insertion (Abstract / end of Section 1):**

> OKF-Gov strictly decouples its portable, file-based governance contract (pure OKF v0.3/v0.2 Markdown concepts, RFC 8785 JCS append-only Ed25519 sidecar ledgers, content-addressed snapshots, and deterministic AST/CEL write-path gating) from five swappable neural and security capability interfaces: dense embeddings (`DenseEmbedder`), typed decision/classification (`DecisionProvider`), candidate re-ranking (`CandidateReranker`), grounded synthesis/bundle structuring (`GroundedSynthesizer` / `BundleArchitect`), and bidirectional prompt guardrails (`PromptGuardProvider`). All cloud models evaluated in this study serve strictly as a reference instantiation; the architecture contains zero hardcoded language rules, stopwords, stemmers, or vendor-specific runtime dependencies.

---

## 2. Section 3.2 & Algorithm 1 (Zero-Lexical-Hardcoding Three-Stage Retrieval)

**What to update:**
1. Remove any mention of rule-based intent regexes, stopword lists, or language-specific stemming.
2. Document **ephemeral sliding chunks** for open-text/headingless documents and pure-math **BM25+ + character $n$-gram** recall.
3. Introduce the **three-pass pluggable `DecisionProvider` contract** (`noul` probability, `choice` categorical classification, and `score` ordinal rubric evaluation) operating independently of document language.
4. Document **verified `effective_from` temporal tie-breaking**, **calibrated Negative Rejection ($\tau_{\text{RR}}$)**, and **zero-synthesis abstention short-circuiting**.

**Suggested English revision (Section 3.2):**

> ### 3.2 Three-Stage Zero-Lexical-Hardcoding Retrieval (Algorithm 1)
>
> Earlier enterprise RAG pipelines frequently degrade on open-text or non-English corpora due to brittle language-specific heuristics (hardcoded stopwords, stemmers, or regex intent triggers) and structural assumptions (e.g., heading-delimited documents). OKF-Gov v5.0 eliminates all language-specific rules inside the retrieval router (enforced by static regression tests) and executes three stages over pure mathematical scoring and a pluggable `DecisionProvider` interface:
>
> 1. **Stage 1 — Structural Navigation & Format-Agnostic Recall:**
>    - *Pass 1 (`DecisionProvider`):* Classifies the query's primary intent (`factual_specific`, `temporal_latest`, `exploratory_broad`, `comparative_claim`), recency sensitivity, broad-enumeration need, and external-perspective request in any language, optionally scoring candidate directories when the repository exceeds small-bundle thresholds (`> 2` directories and `> 12` concepts).
>    - *Progressive disclosure + §6.2 links:* Traverses `index.md` summaries and 1–2 hop relative Markdown links via OKF v0.3 §6.2 path resolution (`resolve_okf_path()`), filtering non-concept `.md` files.
>    - *Ephemeral sliding chunks & BM25+ / 4-gram index:* Indexes concepts as format-agnostic overlapping chunks (up to 16 per concept) so facts buried inside long, headingless prose remain retrievable without mutating on-disk files. A pure-math multi-field BM25+ and character 4-gram index (with normalized IDF weighting and a 45% document-frequency ceiling) complements dense cosine similarity across languages and morphological variants.
>
> 2. **Stage 2 — Fail-Closed Cryptographic Gate ($I_{\text{valid}}(v, \tau)$) & Delimited Disentanglement:**
>    - Enforces all five fail-closed validity conditions (active bitemporal interval, Ed25519 signature and key lifecycle at `recorded_at`, immutable snapshot SHA-256 plus active-ledger working-tree sweep, `status`/`superseded_by` forwarding and `stale_after` freshness, and `epistemic_status == asserted`).
>    - *Pass 3 (`DecisionProvider` — Auxiliary Disentanglement):* Evaluates unverified open-text auxiliary documents (including non-numeric rumors and critiques) relative to verified Compartment A facts, classifying each as `contradicts_canonical`, `external_counterpoint`, or `irrelevant_noise`.
>    - Formats retained evidence using **delimited Markdown compartments** (`<compartment_a_verified_canonical>`, `<compartment_b_unverified_auxiliary>`, `<disentangled_conflicts>`) rather than verbose JSON envelopes, reducing structural token overhead while keeping epistemic boundaries unambiguous for the synthesizer.
>
> 3. **Stage 3 — Pluggable Decision / Re-Ranking & Calibrated Abstention:**
>    - *Pass 2 (`DecisionProvider` / `CandidateReranker`):* Evaluates verified Stage 2 candidates using a 4-level ordinal relevance rubric (`score` $\in [0, 3]$ normalized to $[0, 1]$) plus an optional update/refutation probe (`noul`) for comparative and temporal queries. A 5-tier fallback chain degrades gracefully whenever a primary provider is unavailable or disabled.
>    - *Verified Temporal Tie-Breaking:* For recency-sensitive queries (`needs_recency_ranking = true`), candidates are sorted by `(calibrated relevance tier, verified effective_from DESC, -hop_distance)`, preventing older canonical records from eclipsing newer verified releases with equivalent semantic relevance.
>    - *Calibrated Negative Rejection:* If $\max_i s_i < \tau_{\text{RR}}$, OKF-Gov abstains and short-circuits LLM synthesis completely (`0` synthesis tokens and `0 ms` synthesis latency).

---

## 3. Section 3.3 (4-Stage Semantic OKF v0.3 Bundle Architect & Human Curation)

**What to update:** Add a concise subsection describing how raw, heterogeneous enterprise documents (PDF, Markdown, plaintext) are structured into atomic, searchable OKF v0.3 concepts *before* entering the fail-closed Tier B signing gate.

**Suggested English insertion:**

> ### 3.3 Four-Stage Semantic Bundle Architect (Open-Text Onboarding)
>
> Empirical testing on uncurated prose revealed that naive deterministic splitting degrades retrieval quality via redundant headings, boilerplate descriptions, and near-duplicate fragments. OKF-Gov therefore separates *draft structuring* from *write authority* through a four-stage Bundle Architect (`src/okf_gov/artifacts/bundle_planner.py`):
>
> 1. **Deterministic Extraction & Metadata Hygiene:** Parses `.pdf`, `.md`, `.markdown`, and `.txt` sources, infers publication/effective dates, strips decorative emojis from YAML metadata while preserving document bodies verbatim, and collapses consecutive duplicate headings.
> 2. **Embedding-Clustered Deduplication:** Computes dense embeddings across candidate blocks (both title+body and body-only views) to detect near-duplicate fragments ($\cos \ge 0.96$) and batch related blocks (up to 16 per call) for semantic structuring.
> 3. **Pluggable LLM Concept Architecting:** Uses a configurable `BundleArchitect` model (`architect_model`, falling back cleanly to `model` or extractive descriptions offline) to synthesize informative YAML `description` fields and clean atomic concept boundaries, emitting strict `epistemic_status: proposed` and `verified: null` drafts.
> 4. **Quality Flags & Interactive Human Curation:** Tags low-signal artifacts (`empty_or_heading_only`, `low_information`, `near_duplicate`, `discard_recommended`) so human stewards can inspect, edit descriptions, bulk-discard noise, and review isolated readiness probes prior to Tier B Ed25519 signing.

---

## 4. Section 3.4 (Zero Vendor Lock-In — Five Pluggable Capability Interfaces)

**What to update:** Replace the earlier 2-row/prose pluggability discussion with the full 5-interface table reflecting **actual implemented code contracts** in OKF-Gov v5.0 (including `DecisionProvider` in `src/okf_gov/core/decision_provider.py`).

| Abstract Contract | Architectural Role | Codebase Interface | Reference Instantiation (Sec. 4) | Drop-In Alternatives |
| :--- | :--- | :--- | :--- | :--- |
| **`DenseEmbedder`** | Dense vectors for directories, concepts, and ephemeral chunks | `SemanticEmbedder` (`routing/selective_router.py`) | `gemini-embedding-2` (384d Matryoshka) | `text-embedding-005`, BGE-M3, E5-Multilingual, OpenAI embeddings, Ollama/vLLM `/v1/embeddings`, offline hash fallback |
| **`DecisionProvider`** | Typed `noul`/`choice`/`score` evaluation for Passes 1, 2, and 3 (zero hardcoded language rules) | `DecisionProvider(ABC)` + plugin registry (`core/decision_provider.py`) | `VertexDecisionsProvider` (`gemini-decision-2`, 0 output tokens) | `OpenAICompatibleDecisionProvider` (local JSON classifiers), `HttpWebhookDecisionProvider` (DeBERTa/BGE Cross-Encoder/NLI microservices), custom Python plugins |
| **`CandidateReranker`** | Stage 3 scoring and graceful degradation chain | `CandidateReranker(Protocol)` (`routing/selective_router.py`) | `DecisionsApiReranker` (via `DecisionProvider`) | `AgentsPlatformBatchReranker` (LLM batch), `HybridEmbeddingBm25Reranker`, `EmbeddingSimilarityReranker`, `OfflineLexicalFallbackReranker` |
| **`GroundedSynthesizer` & `BundleArchitect`** | Delimited-compartment answer synthesis and semantic OKF v0.3 concept structuring | ADK `BaseLlm` + `resolve_adk_model()` (`agents/adk_model.py`) | `gemini-helium` (`thinking_level: MINIMAL`) for synthesis; `gemini-4-neon` for architect/fallback rerank; `gemini-4-hydrogen` primary | Anthropic Claude (Vertex), GPT, Llama/Qwen/Gemma via OpenAI-compatible local endpoints (vLLM/Ollama) |
| **`PromptGuardProvider`** | Bidirectional fail-closed prompt/context/response sanitization | `PromptGuardProvider(ABC)` + plugin registry (`core/prompt_guard.py`) | `GoogleModelArmorProvider` (`block_on_sdp: false`) | `OpenAICompatibleGuardProvider` (Llama Guard, ShieldGemma), `HttpWebhookGuardProvider` (Lakera/custom), `LocalHeuristicGuardProvider`, custom Python plugins |

*Note:* All five providers are hot-swappable via `config/llm_config.yaml` with `${ENV_VAR:-default}` interpolation and zero source-code edits.

---

## 5. Section 4 (Reference Instantiation, Latency Engineering & Threats to Validity)

### 4.1 Reference Instantiation (Experimental Setup)

State explicitly that every named model below is an **illustrative reference configuration** used for reproducible empirical evaluation:

- **Primary / General LLM (`model`):** `gemini-4-hydrogen` (with `publishers/anthropic/models/claude-sonnet-5-5` verified as multi-provider alternative).
- **Bundle Architect & Fallback Reranker (`architect_model`, `reranker_model`):** `gemini-4-neon`.
- **Grounded Synthesizer (`synthesis_model`):** `gemini-helium` with `synthesis_thinking_level: MINIMAL` (`0` thinking tokens observed on reference queries).
- **Decision Provider (`decision.provider: vertex_decisions`):** `gemini-decision-2` (single-pass prefill evaluation, `0` output tokens, `decisions_tau_rr = 0.50`, corresponding to the 1.5 / 3.0 rubric midpoint).
- **Dense Embedder (`embedding_model`):** `gemini-embedding-2` (384-dimensional Matryoshka vectors).
- **Prompt & Response Guardrail (`prompt_guard.provider: google_model_armor`):** Google Cloud Model Armor (`block_on_sdp: false`).

### 4.2 Latency & Token-Efficiency Engineering Observations

Report these system-level engineering optimizations (separate from algorithmic accuracy claims):

- **Zero-Output-Token Classification:** Prefill-only decision evaluation avoids autoregressive token generation across Passes 1, 2, and 3.
- **Persistent HTTP/1.1 Keep-Alive & Parallel Pass 1:** Reusing pooled HTTP connections, caching ADC credentials, skipping `dir_*` questions on small bundles (`<= 2` dirs or `<= 12` concepts), unifying Stage 1 embedding batches into a single RPC, and running Pass 1 `DecisionProvider` classification in parallel with query embedding eliminate redundant round-trips.
- **Thinking-Level Separation:** Routing final grounded synthesis to a fast model with `MINIMAL` thinking reduces synthesis latency from ~12.9 s (default reasoning) to ~2.3 s without sacrificing factual grounding in verified Compartments A/B.
- **Delimited Markdown Compartments & Abstention Short-Circuiting:** Replacing redundant JSON context wrappers with delimited Markdown tags reduces prompt token overhead, while abstaining requests skip LLM synthesis completely (`~1.2 s` end-to-end negative rejection in live reference runs).
- **Interactive Debugger Controls:** Background embedding warm-up after bundle creation and an `OKF-Gov Only (Fast)` vs. `Compare 3 Baselines` execution scope decouple interactive debugging latency from full comparative benchmarking.

### 4.3 Threats to Validity (Additions)

Add three explicit validity disclosures:

1. **Provider-Specific Threshold Calibration ($\tau_{\text{RR}}$):** The calibrated abstention threshold $\tau_{\text{RR}} = 0.50$ reflects the 4-level ordinal rubric midpoint of the reference `vertex_decisions` instantiation. Deploying an alternative `DecisionProvider` (e.g., an open-weight JSON classifier or NLI cross-encoder) requires recalibrating $\tau_{\text{RR}}$ on a held-out validation split before enforcing negative rejection in production.
2. **Preview-API Constraints & Mitigations:** At the time of evaluation, `gemini-decision-2` on Vertex AI is a Preview endpoint (`global` default; regional data residency and CMEK constraints may apply). The pluggable `DecisionProvider` interface and 5-tier `CandidateReranker` fallback chain directly mitigate lock-in and compliance risk for regulated deployments requiring sovereign or self-hosted classifiers.
3. **Statistical Readiness Honesty (`Evaluator` vs. `Benchmark`):** Single-KB smoke tests and custom user bundles are explicitly classified as `incubating_evaluator` (`< 5` distinct curated KBs, `< 2` domains, `0` multi-version `v1 -> v2` concepts, or `< 30` stratified queries) and must never be conflated with `statistically_valid` or `preprint_grade` `H1`/`H2` benchmark claims.

---

## 6. Section 6 (Future Work Reconciliation)

**What to update:** Narrow the "neural NLI classifiers" item so the manuscript stays internally consistent with the implemented codebase:

- **Completed in v5.0 (Move out of Future Work):** Pluggable neural decision and NLI-style classification for **read-path retrieval, query routing, and auxiliary source disentanglement** is now implemented via `DecisionProvider` (`src/okf_gov/core/decision_provider.py`).
- **Retained Intentionally as Deterministic / Future Work:** **Write-path Tier A/B authority gating** intentionally remains 100% deterministic (Markdown AST diffing + declarative CEL/JSON-Schema `attester` contracts) to guarantee zero silent false negatives on privileged mutations. Extending declarative policy runtimes to OPA/Rego, W3C SHACL, or sandboxed WebAssembly (`wasm32-wasi`/`wasmtime`) remains deferred as modular Future Work.
