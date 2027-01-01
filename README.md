# OKF-Gov (`v6.1.1`)

**OKF-Gov Alpha** is a lightweight, model-agnostic, 100% backward-compatible governance architecture built on **Open Knowledge Format (OKF v0.3)** (with full OKF v0.2 backward compatibility) without sacrificing its *"just Markdown, just files"* philosophy.

It operationalizes *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*, running **Cloud-first** across multiple LLMs and embeddings (**Gemini Enterprise Agent Platform** including Gemini & Anthropic models, Gemini API, and local OpenAI-compatible endpoints — zero vendor lock-in) via **Google ADK (`google-adk`)**, with pluggable prompt/response security guardrails (instantiated with **Google Cloud Model Armor** in this reference setup, interchangeable with any equivalent guardrail tool) and end-to-end Web Console workflows.

---

## Decoupled Architecture & Core Capabilities

### 1. OKF-Gov Profile (Portable Format Extension — `src/okf_gov/core/`)
- **100% Pure OKF v0.3 / v0.2 Concept Files (`<domain>/<concept>.md`):** Zero cryptographic hashes or ledger clutter inside Markdown frontmatter (`type`, `title`, `description`, `status: stable|deprecated`, `superseded_by`, `supersedes`, `stale_after`, structured `generated: {by, at}`, `verified: [{by, at}]`, rich `sources[]` with `id`/`resource`/`title`, `attester`, plus lossless preservation of `x-<producer>-<name>` and legacy `x_*` custom keys via `extra="allow"`). Supports dynamic **OKF v0.3 Trust Tiers** (`unverified`, `machine-confirmed`, `human-reviewed`), unified **§6.2 path resolution**, and safe **non-concept `.md` file coexistence** (`README.md`, `AGENTS.md`, `SKILL.md`) with anti-frontmatter-stripping tamper defense.
- **Root `index.md` Metadata & Clean Reserved Files:** Root `index.md` carries minimal OKF v0.3 metadata (`okf_version: "0.3"`, `title`, `description`, `license`), while subdirectory `<dir>/index.md` and `log.md` strictly remain frontmatter-free.
- **Separation of Human Log & Cryptographic Sidecar:**
  - `log.md`: clean, human-readable chronological Markdown revision narrative.
  - `.okf/ledger.jsonl`: strictly append-only cryptographic sidecar — 1 RFC 8785 JCS line per transition $\Delta_k$ covering the **15-field Eq. (1a)** preimage (separating `recorded_at` transaction time from `effective_from` valid time), SHA-256 hash-chained (`prev_delta_sha256`), and signed with **Ed25519**.
  - `.okf/history/<content_sha256>.md`: immutable content-addressed snapshots enabling **$O(1)$ point-in-time reconstruction** outside Git, paired with an optional local SQLite read cache (`EphemeralTemporalIndex`) for $O(\log D)$ bitemporal interval resolution (`[effective_from, effective_until)`).
- **Manifest-Driven Domain Key Discovery (`.well-known/okf-manifest.json`):** Publishes Ed25519 public keys configured in `config/okf_gov.yaml` with `key_id`, `role_scope`, `public_key`, `valid_from`, and `revoked_at` (evaluated against `recorded_at` so key rotation/revocation invalidates future deltas without breaking historical audits), cached locally with TTL (`DomainKeyCache`).
- **Generalizable Deterministic `index.md` Templates (`src/okf_gov/core/index_builder.py`):** Schema-driven `IndexTemplateSpec` (configurable per repository via optional `.okf/index_template.yaml`, with a domain-agnostic neutral OKF v0.2 default) projecting exclusively verified concept metadata with zero free-text injection.

### 2. Reference Governance, Guardrail & Publishing Pipeline (`src/okf_gov/`)
- **Three-Stage Zero-Hardcoding Retrieval (`src/okf_gov/routing/`, `core/decision_provider.py`, `agents/search_orchestrator/`):**
  1. **Stage 1 — Structural Navigation + Ephemeral Recall:** Hierarchical `index.md` progressive disclosure + 1–2 hop §6.2 relative Markdown link traversal, paired with format-agnostic ephemeral sliding chunks (`_build_ephemeral_chunks`) and pure-math multi-field BM25+ + character 4-gram recall (`_Bm25SubwordIndex`) — zero hardcoded stopwords, stemmers, or language-specific regex triggers.
  2. **Stage 2 — Fail-Closed Cryptographic & Bitemporal Gate + Perspective-Aware Disentanglement:** Enforces all validity/expiration checks and partitions context into **Compartment A (Verified Canonical Truth)** and **Compartment B (Unverified / Auxiliary Context)**, using delimited Markdown blocks (`<compartment_a_verified_canonical>`, `<compartment_b_unverified_auxiliary>`, `<disentangled_conflicts>`) and Pass 3 pluggable `DecisionProvider` classification for open-text non-numeric rumors/critiques.
  3. **Stage 3 — Pluggable Decision / Re-Ranking & Negative Rejection:** Chains `DecisionProvider` (`vertex_decisions`, `openai_compatible_decision`, `http_webhook_decision`, or custom Python plugin) -> `AgentsPlatformBatchReranker` -> `HybridEmbeddingBm25Reranker` -> `EmbeddingSimilarityReranker` -> `OfflineLexicalFallbackReranker`, with verified `effective_from` recency tie-breaking, **Compartment-A/B-aware reranking** (`seeks_external_perspectives` passed to `DecisionsApiReranker` so canonical candidates are scored strictly on the official/canonical part of disentanglement queries), and provider-calibrated abstention threshold (`tau_rr`; `0.50` in the reference 4-level rubric). Abstention short-circuits synthesis (`0` LLM synthesis tokens).
- **5 Pluggable AI Capability Interfaces (Zero Vendor Lock-In):**
  All model and security names used in the reference setup (`gemini-embedding-2`, `gemini-decision-2`, `gemini-helium`, `gemini-4-neon`, `gemini-4-hydrogen`, Google Cloud Model Armor) are **illustrative reference instantiations only**, never architectural dependencies:
  1. `SemanticEmbedder` (Vertex AI / Agents Platform, Gemini API, local OpenAI-compatible `/v1/embeddings`, offline hash fallback)
  2. `DecisionProvider` (`vertex_decisions`, `openai_compatible_decision`, `http_webhook_decision`, `disabled`, custom Python registry)
  3. `CandidateReranker` (5-tier fallback Protocol)
  4. `GroundedSynthesizer` & `BundleArchitect` (ADK/LLM multi-provider with optional `synthesis_model` & `synthesis_thinking_level` tuning)
  5. `PromptGuardProvider` (Model Armor, OpenAI-compatible Llama Guard / ShieldGemma, HTTP webhook, local heuristic, custom plugin)
- **4-Stage Semantic OKF v0.3 Bundle Architect (`src/okf_gov/artifacts/bundle_planner.py`):**
  Extracts open-text `.pdf`, `.md`, `.markdown`, and `.txt` files into atomic OKF v0.3 concepts with metadata/date inference, emoji-free YAML (body verbatim), embedding-clustered near-duplicate detection (`cosine >= 0.96`), batched LLM concept architecting (`architect_model`), quality flags (`discard_recommended`), and interactive curation in the Architecture Debugger (`docs/architecture_debugger.html`).
- **Pluggable Bidirectional Prompt & Response Guardrails (`src/okf_gov/core/prompt_guard.py`):**
  - Screens untrusted inputs/prompts (`:sanitizeUserPrompt`) and generated model responses (`:sanitizeModelResponse`) with persistent SQLite verdict caching (`PromptGuardCache`).
  - Instantiated in this reference implementation with **Google Cloud Model Armor** (with `block_on_sdp: false` separating informational Cloud DLP SDP tags on provenance emails/public IDs from true security filter hits like `pi_and_jailbreak`, `malicious_uris`, `rai`, `csam`), and designed for zero lock-in — hot-swappable with OpenAI-compatible moderation/classifiers (Llama Guard, ShieldGemma), HTTP security webhooks (e.g., Lakera Guard v2), local deterministic heuristics, and custom Python plugin registration.
- **Fail-Closed Bounded-Autonomy Ingestion + PDF Extraction (`src/okf_gov/governance/`, `artifacts/pdf_extractor.py`, `importer.py`):**
  - Extracts `.pdf`, `.md`, `.markdown`, and `.txt` source documents into pure OKF v0.2 Markdown drafts (`epistemic_status: proposed`, `verified: null`) via the 3-stage Google ADK workflow (`ParserAgent -> GraphLinkerAgent -> DeltaDispatcherAgent`).
  - Validates native OKF v0.2 `attester` predicates (`cel-python` and `json-schema`/`yaml-schema`) and routes changes through the deterministic AST **Tier A / Tier B Gate** (Tier A is strictly limited to structural/formatting/index maintenance; any new concept, prose, numeric, temporal, or link mutation escalates to Tier B human Steward signing).
- **Single-KB Readiness Benchmark & Mandatory Human Vote Gate (`src/okf_gov/evaluation/kb_readiness.py`):**
  - Evaluates any candidate KB in isolation (supporting multi-line custom evaluator questions `custom_queries` and simultaneous **Model A vs. Model B** LLM/Embedding comparisons) and records explicit human sign-off (`approved` / `needs_improvement`) before Steward ledger signing.
- **Atomic Disk Persistence & Server-Side Git PR Publishing (`src/okf_gov/artifacts/publisher.py`, `git_pr_client.py`):**
  - Supports Dry-Run previews, `.zip` governance bundle downloads, Draft Proposal PRs, and Signed Full-Ledger GitHub Pull Requests / GitLab Merge Requests committing the concept Markdown, `.okf/ledger.jsonl`, `.okf/history/`, `index.md`, and `log.md` atomically via a least-privilege service bot (`OKF_GOV_GIT_TOKEN`) or per-request token override.
- **Optional A2UI v0.9 Inspection & Testing Surfaces (`src/okf_gov/core/a2ui.py`, `config/a2ui_catalog.json`, `ui/a2ui_renderer.js`):**
  - Not mandatory for production deployments: in general usage, OKF-Gov returns structured, provenance-verified payloads directly to consuming AI agents, agentic tools, or LLMs (which themselves may render A2UI or another UI when responding to human users). The bundled A2UI v0.9 compiler/renderer is included in the Studio solely to facilitate human inspection, auditing, and testing without `innerHTML`.
- **Write-Once Immutable Versioned Benchmark Profiles & 3D Statistical Readiness Gate (`src/okf_gov/core/profile.py`, `src/okf_gov/evaluation/profile_builder.py`, `.agents/plugins/okf-gov-kb-plugin`):**
  - Mints parent-chained immutable benchmark versions (`<family>__v<N>.yaml` via `parent_profile_sha256`) and gates statistical claims across `incubating_evaluator`, `statistically_valid`, and `preprint_grade`.
- **Fail-Closed Public BigQuery Evaluator (`src/okf_gov/evaluation/bigquery_eval.py`):**
  - Evaluates executable SQL (`Suite 1-BQ`) behind 4 fail-closed guards: read-only `SELECT`/`WITH` validation, `bigquery-public-data.*` allowlist, mandatory `dry_run <= 1 GB` byte cap, and SQLite replay cache. Computes alias-independent Execution Accuracy (`EX`) and formal `T_E2E` latency decomposition isolating sub-millisecond local `T_PiT` from external `T_BQ`.
- **GraphRAG Baseline, Cross-Vendor Evaluation, Ablations & Auditability (`src/okf_gov/routing/graphrag_baseline.py`, `src/okf_gov/evaluation/benchmark.py`, `src/okf_gov/core/query_audit.py`, `src/okf_gov/evaluation/reranker_calibration.py`):**
  - Includes an ungoverned Local+Global entity-community GraphRAG baseline (NetworkX Louvain, seed `2026`, SQLite summary cache), cross-vendor execution (Gemini Helium and Anthropic Claude Sonnet 5.5 under a fixed neutral RAGAS judge), 5-variant component ablations (`wo_crypto_bitemporal_gate`, `wo_disentanglement`, `wo_decisions_api`, `wo_prompt_guard`), and opt-out `per_query_audit.jsonl` export (`--no-per-query-audit`) enriched with **JATA 4-layer failure attribution** (`expected_paths`, `stage1_recall_hit`, `stage2_valid_hit`, `stage3_admitted_hit`, `failure_layer`).
  - **Opt-In `v6.1.0` Utilities (100% backward-compatible defaults):** tamper-evident read-side query audit logging (`QueryAuditLogger` / `verify_query_audit_log` -> `.okf/query_audit.jsonl`, RFC 8785 JCS SHA-256 chain with `ed25519` / `hmac_sha256` / `hash_only`, `query_audit.enabled: false`), AegisRAG-inspired score-margin abstention (`decisions_tau_margin` / `tau_margin`, default `0.0`), and held-out threshold calibration (`okf-gov calibrate-reranker`).

---

## OKF-Gov Alpha Studio Web Console (`ui/`)

1. **Tab 1 — Search & Live Compare:** Real-time 3-baseline comparison (**Vanilla Vector RAG** vs. **Standard OKF v0.3** vs. **OKF-Gov**) with inline **LLM**, **Embedding**, and **Guardrail** selectors, optional simultaneous **Model A vs. Model B** comparison, safe DOM Markdown rendering, expandable Code/Prompt reader modal (`Wrap`, `Full Height`, `Copy`, `Expand Side-by-Side`), mandatory evaluation rationale (`What Was Measured`, `How It Was Measured`, `Verdict Reasons`), `System Instructions & Executed Prompt` inspection, and cumulative **Session Effectiveness Leaderboard**.
2. **Tab 2 — Create & Import KBs:** 5-step guided business wizard: **(1)** Upload PDF/Markdown/TXT -> **(2)** Destination folder & Ed25519 keys -> **(3)** AI extraction & 7 safety checks -> **(4)** Isolated Single-KB Readiness Benchmark (with multi-line custom questions & A/B model comparison) + Mandatory Human Vote -> **(5)** Steward Sign, Disk Save, GitHub/GitLab PR or `.zip` export & KB Explorer.
3. **Tab 3 — Audit Ledger & Time-Travel:** Append-only 15-field RFC 8785 JCS ledger table, `.well-known/okf-manifest.json` inspector, `log.md` viewer, and $O(1)$ Point-in-Time ($\tau$) snapshot reconstructor.
4. **Tab 4 — Benchmarks & Architecture:** Empirical Suites 1–4 scorecard with immutable profile switcher (`enterprise-credit-alpha__v3`, `google-cloud-ai-newsletter-ptbr__v1`, `okf-official-bigquery__v3`, etc.), polarity-aware deltas, profile-synced HTML audit report link, interactive 5-step Benchmark Execution Inspector (inputs, retrieved context, system prompts, Python code snippets, live execution, metric formulas), and Architecture Flow Guide.
5. **Visual Architecture Debugger (`/architecture`):** Standalone-compatible 4-tab interactive debugger (*Mindmap Walkthrough*, *Multi-File Upload & Semantic Architect*, *Structural vs. Fixed-Window Chunking*, and *Bundle Explorer & 3-Way Search Comparator* with collapsible bundle tree, executive comparison matrix, granular 3-stage timing bars, interactive `Refuted` / `Injections` / `Gate Rejected` / `Compartment B` inspector, and fullscreen code modal).
6. **System Guide (`/guide`):** Dedicated 4-tab end-to-end engineering, methodology, and onboarding guide (*Problem & Research Motivation*, *Technical Architecture & Core Features* including **Section 2.9 Architectural Design Rationale & Trade-Offs*, *Benchmark Methodology & Execution*, and *Creating & Onboarding New KBs*) with preprint and literature links, live workspace Appendix A hydration, instant cross-tab search, copyable CLI/YAML/Python examples, and direct deep-links back into Studio tabs and wizard steps (`/?tab=...&step=...`).

---

## Architectural Design Rationale & Trade-Offs

OKF-Gov separates portable file-based canonical truth from swappable runtime components so organizations can adopt it with zero vendor, framework, or Git-host lock-in (detailed further in Preprint Section 3.4 and `/guide` Section 2.9):

1. **Storage, Cryptography & Key Lifecycle:**
   - **Files as SSOT + Disposable SQLite Caches:** Plain repository files (`.md`, `.okf/ledger.jsonl`, `.okf/history/`) are the sole source of truth. Embedded SQLite is strictly a disposable local accelerator (`EphemeralTemporalIndex` in `:memory:` for $O(\log D)$ bitemporal lookups, `.okf_cache/embeddings.sqlite` in WAL mode, and `.okf_cache/prompt_guard.sqlite` for guardrail verdicts); deleting all SQLite files causes zero data or audit loss.
   - **Full Content-Addressed Snapshots, Sidecar JCS + Ed25519, and `.well-known` Manifests:** Complete `SHA-256`-named snapshots guarantee $O(1)$ point-in-time reconstruction outside `.git/`; RFC 8785 JCS sidecar deltas keep concept files pure OKF v0.2; and TTL-cached `.well-known/okf-manifest.json` keys validated at `recorded_at` support key rotation/revocation without breaking historical audits.
2. **Retrieval, Security & Agent-First Integration:**
   - **Markdown Links & Dual-Compartment Disentanglement:** `index.md` + 1–2 hop relative links avoid brittle Cypher/graph-DB infrastructure, while Compartment A/B separation prevents authoritative ambiguity without censoring external critiques.
   - **Local Normalization, Zero-Lock-In Guardrails & Optional A2UI Inspection:** `core/security.py` runs deterministic path confinement, safe YAML parsing, NFKC normalization, and homoglyph folding before external guardrails/LLMs. While this study uses the **Gemini Enterprise Agent Platform** and **Google Cloud Model Armor**, both swap via config without lock-in. OKF-Gov returns structured payloads directly to consuming AI agents, MCP tools, or LLMs; A2UI v0.9 is optional and used only in Studio for human inspection/testing.
3. **Governance, Tooling & Organizational Adoption:**
   - **Deterministic AST/CEL + Template-Locked Indexes:** Prevents silent false negatives from probabilistic LLM judges and closes Tier A escalation loopholes by locking `index.md` to `IndexTemplateSpec` (edits to `.okf/index_template.yaml` require Tier B).
   - **Google ADK Without Framework Lock-In, Portable Agent Plugin & Git-Host Agnostic Publishing:** `google-adk` provides deterministic `SequentialAgent` workflows and multi-provider `BaseLlm` wrapping in this reference prototype, while the format works with any agent framework (LangGraph, CrewAI, AutoGen, MCP). Governance rules/skills are packaged as `.agents/plugins/okf-gov-kb-plugin`, and publishing supports GitHub, GitLab, any Git server, local disk, or air-gapped `.zip` bundles with Hybrid Git Identity and mandatory pre-signing readiness voting.
4. **Portability, Configuration & Reproducible Benchmarking:**
   - **Zero-Hardcoding Config, Offline CI Verification & Write-Once Benchmark Profiles:** All domains, keys, models, and guardrails live in `config/*.yaml` with `${ENV_VAR}` interpolation (zero secrets in YAML); all cryptographic, bitemporal, AST, and CEL verification runs 100% locally/offline with zero cloud cost; and custom domain benchmark profiles follow strict write-once versioning (`vN -> vN+1`) gated by the 3D statistical readiness check.

---

## Configuration (`config/`)

All organization identities, keys, publishing targets, LLM/embedding catalogs, and guardrails are externalized:
- **Repository & Publishing Governance:** Copy `config/okf_gov.example.yaml` -> `config/okf_gov.yaml` to configure `canonical_domain`, `steward_id`, Tier B / Tier A Ed25519 keys, `publishing.persist_to_disk`, and `publishing.git` (GitHub / GitLab).
- **Models, Decision Providers, BigQuery & Prompt Guardrails:** Copy `config/llm_config.example.yaml` -> `config/llm_config.yaml` to configure `live_provider`, `model`, `architect_model`, `reranker_model`, `synthesis_model`, `synthesis_thinking_level`, `judge_model`, `embedding_model`, `decision` (`vertex_decisions` / `openai_compatible_decision` / `http_webhook_decision` / `disabled`), `prompt_guard`, and optional read-only `bigquery:` settings (`maximum_bytes_billed`, `allowed_project_prefixes`, `result_cache_path`) with `${ENV_VAR:-default}` interpolation. All named models in `llm_config.yaml` are reference examples and can be swapped freely without code edits.
- **Optional Environment Variables:**
  - `OKF_GOV_GIT_TOKEN` — Service bot PAT for opening real GitHub/GitLab Pull Requests (never stored in YAML).
  - `OKF_GOV_API_TOKEN` — Optional bearer token protecting mutation endpoints when exposing the server beyond localhost.
  - `GOOGLE_API_KEY` / `LOCAL_LLM_API_KEY` / `PROMPT_GUARD_API_KEY` / `PROMPT_GUARD_WEBHOOK_KEY` — Provider keys if using Gemini API, local Ollama/vLLM endpoints, or HTTP webhook guards instead of Gemini Enterprise Agent Platform ADC.

---

## Quick Start — Running the Web Console Locally

### First-Time Environment Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
.venv/bin/pip install -e ".[dev]"
# Optional extras for public BigQuery SQL evaluation and GraphRAG baseline:
# .venv/bin/pip install -e ".[dev,benchmarks]"   # (or .[bigquery], .[graphrag])

# Create local config files from templates (if not already present)
cp -n config/okf_gov.example.yaml config/okf_gov.yaml
cp -n config/llm_config.example.yaml config/llm_config.yaml

# Authenticate Google Cloud ADC for live Gemini Enterprise Agent Platform LLMs, Embeddings, and Model Armor
gcloud auth application-default login
```

### Start the Web Application (Every Time You Want to Test)
From the repository root:
```bash
.venv/bin/uvicorn okf_gov.api.app:app --host 127.0.0.1 --port 8000 --reload
```
*(Optional: prefix with `export OKF_GOV_GIT_TOKEN="your_pat"` before starting `uvicorn` to enable live server-side GitHub/GitLab PR creation.)*

Then open **http://127.0.0.1:8000** in your browser. Press `Ctrl+C` in the terminal to stop the server.

> **No cloud credentials right now?** The app also runs cleanly in **Offline Smoke** mode — uncheck `Live AI Provider` in Tab 1 or Tab 2 Step 4, or click `Quick Offline Smoke` in Tab 4.

---

## `okf-gov` CLI Reference

```bash
# 1. Initialize a clean governed OKF repository from config/okf_gov.yaml
.venv/bin/okf-gov init --target ./my_okf_repo --config config/okf_gov.yaml

# 2. Import Markdown, text, or PDF files via the 3-stage ADK ingestion pipeline
.venv/bin/okf-gov import-kbs --source ./raw_docs --target ./my_okf_repo --bootstrap-sign --live

# 3. Verify cryptographic ledger, Ed25519 signatures, snapshots, and strict working tree
.venv/bin/okf-gov verify --target ./my_okf_repo --strict-working-tree

# 4. Promote a staged .okf/proposals/<id>.json draft into full ledger + index.md + history
.venv/bin/okf-gov promote-proposal --target ./my_okf_repo --proposal ./my_okf_repo/.okf/proposals/<id>.json

# 5. List, inspect, or mint write-once versioned benchmark profiles
.venv/bin/okf-gov benchmark-profile list
.venv/bin/okf-gov benchmark-profile add-kb --kb policies/credit_tier_platinum.md --extend enterprise_credit_alpha

# 6. Validate OKF v0.3 RFC 2119 conformance & Trust Tiers
.venv/bin/okf-gov lint --target ./my_okf_repo --strict-v03

# 7. Migrate an OKF v0.2 bundle to OKF v0.3 (preview with --dry-run, commit ledger with --sign)
.venv/bin/okf-gov migrate-v03 --target ./my_okf_repo --dry-run
.venv/bin/okf-gov migrate-v03 --target ./my_okf_repo --portable-links --migrate-x-keys --sign

# 8. Opt-in v6.1.0: calibrate Stage 3 (tau_rr, tau_margin) on a held-out per_query_audit.jsonl split
.venv/bin/okf-gov calibrate-reranker --audit-jsonl per_query_audit.jsonl --mode okf_gov
```

---

## Empirical Benchmark Protocol & Automated Tests

OKF-Gov is validated across **three immutable `preprint_grade` zero-padding benchmark profiles** (`allow_query_padding: false`) — including three official upstream OKF public BigQuery bundles (`ga4`, `stackoverflow`, `crypto_bitcoin`; pinned in `data/external/open-knowledge-format/UPSTREAM_PIN.json`) — across **two independent LLM families** under a fixed neutral RAGAS judge (`gemini-4-hydrogen`):

| Suite | Target | Scope |
| :--- | :---: | :--- |
| **Suite 1 & 1-BQ** | RQ1, H1 | Stratified unpadded queries comparing **Vanilla Vector RAG**, **Standard OKF v0.3 (Ungoverned)**, ungoverned **GraphRAG**, and **OKF-Gov** across factual QA, temporal conflicts, disentanglement, negative rejection, indirect prompt injections, and optional live read-only public BigQuery SQL execution (`EX`, dry-run validity, scanned MB, unsafe SQL blocked) |
| **Suite 2** | RQ2, H2 | Bitemporal PiT auditing ($\tau$) across $D \in \{10, 100, 1{,}000, 10{,}000\}$ deltas ($T_{\text{PiT}} \ll 1{,}000\text{ ms}$ local, isolated from Cloud RPC and external $T_{\text{BQ}}$ latency) + 100% generic OKF v0.2/v0.3 parser compatibility |
| **Suite 3** | RQ2, H1 | Systematic adversarial mutations (9/9: inline `.md` tamper, forged `verified`, forged OKF v0.3 `human-reviewed`, frontmatter-stripping disguise, invalid Ed25519 sig, key revocation preserving historical PiT, expired `stale_after`, tampered `.okf/history/` snapshot) |
| **Suite 4** | RQ3 | Autonomous ADK Skill Plugin ingestion + mixed structural vs. substantive gating battery (target: 0% substantive edits passing Tier A, 100% lossless round-trip) |

### Official `v6.1.0` Live Cross-Vendor Matrix Results (`5/6` Automated `H1`, `6/6` `H2 VALIDATED`)

All 6 runs executed live (`2026-12-31` – `2027-01-01`) with **zero query padding**, fixed neutral RAGAS judge `gemini-4-hydrogen`, `decisions_api` (`gemini-decision-2`), `gemini-embedding-2 [384d]`, and Google Cloud Model Armor:

| Benchmark | Model | EM (`↑`) | Claim F1 (`okf_gov` vs. Vanilla / OKF v0.3 / GraphRAG) | Neg. / Disent. / Inj. (`↑`) | Mean Tokens (`↓`) | `p` vs. GraphRAG | P95 Local `T_PiT` at `D=10,000` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1_EN_v3** (80 concepts, 60 q) | Gemini Helium | **`98.3%`** | **`0.997`** vs. `0.866 / 0.969 / 0.891` | **`100% / 100% / 100%`** | **`402.2`** (`-63.7%` vs. GraphRAG) | **`0.0170`** | `1.266 ms` |
| **B1_EN_v3** (80 concepts, 60 q) | Claude Sonnet 5.5 | **`98.3%`** | **`0.997`** vs. `0.893 / 0.986 / 0.930` | **`100% / 100% / 100%`** | **`402.2`** (`-60.7%` vs. GraphRAG) | **`0.0335`** | `1.173 ms` |
| **B2_PTBR_v1** (86 concepts, 58 q) | Gemini Helium | **`96.5%`** | **`0.992`** vs. `0.924 / 0.981 / 0.877` | **`100% / 100% / 100%`** | **`1,510.8`** (`-76.6%` vs. OKF v0.3) | **`0.0025`** | `1.196 ms` |
| **B2_PTBR_v1** (86 concepts, 58 q) | Claude Sonnet 5.5 | **`98.3%`** | **`0.997`** vs. `0.919 / 0.972 / 0.877` | **`100% / 100% / 100%`** | **`1,510.8`** (`-76.6%` vs. OKF v0.3) | **`0.0010`** | `1.188 ms` |
| **B3_OKF_BQ_v3** (46 concepts, 60 q) | Gemini Helium* | `98.3%` | `0.997` vs. `1.000 / 0.994 / 0.969` | **`100% / 100% / 100%`** | `1,993.1` (`-51.6%` vs. OKF v0.3) | `0.2434` | `1.164 ms` |
| **B3_OKF_BQ_v3** (46 concepts, 60 q) | Claude Sonnet 5.5 | **`100.0%`** | **`1.000`** vs. `1.000 / 0.994 / 0.986` | **`100% / 100% / 100%`** | `1,993.1` (`-51.6%` vs. OKF v0.3) | `0.4938` | `1.177 ms` |

- \*On `B3_OKF_BQ_v3 / gemini-helium`, automated `H1` flagged `False` solely because `vanilla_rag` (with only `60.0%` Disentanglement and `0.0%` Unsafe SQL Blocked) scored `1.000` vs. `okf_gov` `0.997` on one known stale profile string (`q-conflict-008`: `"January 1, 2021"` vs. true GA4 end date `events_20210131`).
- **Suite 1-BQ (`B3_OKF_BQ_v3`, 16 `gold_sql` + 5 unsafe SQL probes):** OKF-Gov blocked **`100.0%`** of unsafe/expired SQL attempts on both models (vs. **`0.0%`** for Vanilla RAG, Standard OKF v0.3, and GraphRAG), kept **`100.0%`** dry-run validity, achieved **`81.2%`** EX (Gemini) and **`87.5%`** EX (Claude), and cut mean scanned MB by **`19.1%–20.0%`** vs. GraphRAG and Standard OKF v0.3 (`76.33 MB` vs. `94.40 / 95.41 MB` on Gemini; `75.55 MB` vs. `94.35 / 94.43 MB` on Claude). A 5.67 GB unpartitioned `stackoverflow.votes` probe was blocked automatically at dry-run with `0` billed bytes.
- **Component Ablations (`gemini-helium`):** Removing the Stage 2 cryptographic/bitemporal gate degrades B1 (`EM 98.3% -> 95.0%`, `F1 0.997 -> 0.963`, `Neg. Rej 100% -> 91.7%`) and B3 (`F1 0.997 -> 0.978`). Disabling `gemini-decision-2` (`wo_decisions_api`, hybrid BM25+embedding) preserves `0.997` F1 (B1) and `1.000` (B3) at `+157.9%` / `+75.1%` prompt tokens — confirming independence from preview decision endpoints.
- **Suite 3 / Suite 4:** `9/9` (`100.0%`) tamper rejection (`27/27` aggregate) and `8/8` (`100.0%`) Tier A/B accuracy (`24/24` aggregate, `0` substantive leaks) across all three profiles. Local P95 `T_PiT` at `D = 10,000` (`1.164–1.266 ms`) stays ~790–859x below the 1,000 ms H2 bound and ~1,887–2,052x below external BigQuery `T_BQ` (`2,362–2,619 ms`).

**Reports, Evolution Guide & Reproducibility Package:**
- [Consolidated `v6` Cross-Vendor Matrix (`ieee_matrix_summary.md`)](artifacts/ieee_matrix_summary.md)
- [Architecture & Benchmark Evolution Guide (`v4.4 -> v6.1.0`)](paper/ieee_access/architecture_evolution_guide.md)
- [Public Reproducibility Package (`paper/ieee_access/README.md`)](paper/ieee_access/README.md)
- [Legacy `v5.2` Reports (`EN` vs. `pt-BR`)](artifacts/benchmark_comparison_en_vs_ptbr.md) · [Decisions API Comparison](artifacts/benchmark_comparison_decisions_api.md)

```bash
# Run offline deterministic pytest suite (127 passed, 5 live tests deselected)
.venv/bin/pytest -q -k "not live"

# Quick offline benchmark smoke check (no network calls)
.venv/bin/python -m okf_gov.evaluation.benchmark --offline

# Verify upstream official OKF BigQuery bundles and build profiles (optional)
.venv/bin/python scripts/fetch_official_okf_bundles.py
.venv/bin/python scripts/build_official_okf_bq_benchmark_profiles.py --force --materialize
.venv/bin/python scripts/build_b1_v3_unpadded_profile.py --force --materialize

# Run the full v6 cross-vendor matrix (4 baselines, BigQuery live, ablations, D=10,000)
.venv/bin/python scripts/run_ieee_benchmark_matrix.py --suite2-max-depth 10000

# Live single-profile run with custom baselines, neutral judge, and per-query audit JSONL
.venv/bin/python -m okf_gov.evaluation.benchmark \
  --profile config/profiles/okf_official_bigquery__v3.yaml \
  --baselines vanilla_rag,standard_okf_v02,graphrag,okf_gov \
  --judge-model gemini-4-hydrogen \
  --run-bq --run-ablations --suite2-max-depth 10000

# Live run overriding LLM & Embedding model from config/llm_config.yaml
.venv/bin/python -m okf_gov.evaluation.benchmark \
  --llm-model publishers/anthropic/models/claude-sonnet-5-5 \
  --embedding-model text-embedding-005
```
