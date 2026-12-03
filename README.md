# OKF-Gov (Alpha — `v0.4.0` / `v4.3`)

**OKF-Gov Alpha** is a lightweight, model-agnostic, 100% backward-compatible governance architecture extending the **Open Knowledge Format (OKF v0.2)** without sacrificing its *"just Markdown, just files"* philosophy.

It operationalizes *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*, running **Cloud-first** across multiple LLMs and embeddings (Vertex AI / Agents Platform including Gemini & Anthropic models, Gemini API, and local OpenAI-compatible endpoints) via **Google ADK (`google-adk`)**, with pluggable prompt/response security guardrails (**Google Cloud Model Armor** + alternatives) and end-to-end Web Console workflows.

---

## Decoupled Architecture & Core Capabilities

### 1. OKF-Gov Profile (Portable Format Extension — `src/okf_gov/core/`)
- **100% Pure OKF v0.2 Concept Files (`<domain>/<concept>.md`):** Zero cryptographic hashes or ledger clutter inside Markdown frontmatter (`type`, `title`, `status`, `stale_after`, `generated`, `verified`, `sources`, `attester`, plus lossless preservation of custom producer keys via `extra="allow"`).
- **Separation of Human Log & Cryptographic Sidecar:**
  - `log.md`: clean, human-readable chronological Markdown revision narrative.
  - `.okf/ledger.jsonl`: strictly append-only cryptographic sidecar — 1 RFC 8785 JCS line per transition $\Delta_k$ covering the **15-field Eq. (1a)** preimage (separating `recorded_at` transaction time from `effective_from` valid time), SHA-256 hash-chained (`prev_delta_sha256`), and signed with **Ed25519**.
  - `.okf/history/<content_sha256>.md`: immutable content-addressed snapshots enabling **$O(1)$ point-in-time reconstruction** outside Git, paired with an optional local SQLite read cache (`EphemeralTemporalIndex`) for $O(\log D)$ bitemporal interval resolution (`[effective_from, effective_until)`).
- **Manifest-Driven Domain Key Discovery (`.well-known/okf-manifest.json`):** Publishes Ed25519 public keys configured in `config/okf_gov.yaml` with `key_id`, `role_scope`, `public_key`, `valid_from`, and `revoked_at` (evaluated against `recorded_at` so key rotation/revocation invalidates future deltas without breaking historical audits), cached locally with TTL (`DomainKeyCache`).
- **Generalizable Deterministic `index.md` Templates (`src/okf_gov/core/index_builder.py`):** Schema-driven `IndexTemplateSpec` (configurable per repository via optional `.okf/index_template.yaml`, with a domain-agnostic neutral OKF v0.2 default) projecting exclusively verified concept metadata with zero free-text injection.

### 2. Reference Governance, Guardrail & Publishing Pipeline (`src/okf_gov/`)
- **Three-Stage Deterministic Retrieval (`src/okf_gov/routing/`, `agents/search_orchestrator/`):**
  1. **Stage 1 — Structural Navigation:** Hierarchical `index.md` progressive disclosure + 1–2 hop relative Markdown link traversal.
  2. **Stage 2 — Fail-Closed Cryptographic & Bitemporal Gate + Perspective-Aware Disentanglement:** Enforces all validity/expiration checks and partitions context into **Compartment A (Verified Canonical Truth)** and **Compartment B (Unverified / Auxiliary Context)**, admitting external critiques/reviews only when queried with explicit perspective/source relevance so unrelated forum commentary never leaks into canonical queries.
  3. **Stage 3 — Pluggable Re-Ranking & Negative Rejection:** Cloud-first `AgentsPlatformBatchReranker` and `EmbeddingSimilarityReranker`, plus deterministic `offline_lexical_fallback` for zero-network unit tests.
- **Pluggable Bidirectional Prompt & Response Guardrails (`src/okf_gov/core/prompt_guard.py`):**
  - Screens untrusted inputs/prompts (`:sanitizeUserPrompt`) and generated model responses (`:sanitizeModelResponse`) with persistent SQLite verdict caching (`PromptGuardCache`).
  - Supports **Google Cloud Model Armor** (with `block_on_sdp: false` separating informational Cloud DLP SDP tags on provenance emails/public IDs from true security filter hits like `pi_and_jailbreak`, `malicious_uris`, `rai`, `csam`), OpenAI-compatible moderation/classifiers (Llama Guard, ShieldGemma), HTTP security webhooks (e.g., Lakera Guard v2), local deterministic heuristics, and custom Python plugin registration.
- **Fail-Closed Bounded-Autonomy Ingestion + PDF Extraction (`src/okf_gov/governance/`, `artifacts/pdf_extractor.py`, `importer.py`):**
  - Extracts `.pdf`, `.md`, `.markdown`, and `.txt` source documents into pure OKF v0.2 Markdown drafts (`epistemic_status: proposed`, `verified: null`) via the 3-stage Google ADK workflow (`ParserAgent -> GraphLinkerAgent -> DeltaDispatcherAgent`).
  - Validates native OKF v0.2 `attester` predicates (`cel-python` and `json-schema`/`yaml-schema`) and routes changes through the deterministic AST **Tier A / Tier B Gate** (Tier A is strictly limited to structural/formatting/index maintenance; any new concept, prose, numeric, temporal, or link mutation escalates to Tier B human Steward signing).
- **Single-KB Readiness Benchmark & Mandatory Human Vote Gate (`src/okf_gov/evaluation/kb_readiness.py`):**
  - Evaluates any candidate KB in isolation (supporting multi-line custom evaluator questions `custom_queries` and simultaneous **Model A vs. Model B** LLM/Embedding comparisons) and records explicit human sign-off (`approved` / `needs_improvement`) before Steward ledger signing.
- **Atomic Disk Persistence & Server-Side Git PR Publishing (`src/okf_gov/artifacts/publisher.py`, `git_pr_client.py`):**
  - Supports Dry-Run previews, `.zip` governance bundle downloads, Draft Proposal PRs, and Signed Full-Ledger GitHub Pull Requests / GitLab Merge Requests committing the concept Markdown, `.okf/ledger.jsonl`, `.okf/history/`, `index.md`, and `log.md` atomically via a least-privilege service bot (`OKF_GOV_GIT_TOKEN`) or per-request token override.

---

## OKF-Gov Alpha Studio Web Console (`ui/`)

1. **Tab 1 — Search & Live Compare:** Real-time 3-baseline comparison (**Vanilla Vector RAG** vs. **Standard OKF v0.2** vs. **OKF-Gov**) with inline **LLM**, **Embedding**, and **Guardrail** selectors, optional simultaneous **Model A vs. Model B** comparison, safe DOM Markdown rendering, expandable Code/Prompt reader modal (`Wrap`, `Full Height`, `Copy`, `Expand Side-by-Side`), mandatory evaluation rationale (`What Was Measured`, `How It Was Measured`, `Verdict Reasons`), `System Instructions & Executed Prompt` inspection, and cumulative **Session Effectiveness Leaderboard**.
2. **Tab 2 — Create & Import KBs:** 5-step guided business wizard: **(1)** Upload PDF/Markdown/TXT -> **(2)** Destination folder & Ed25519 keys -> **(3)** AI extraction & 7 safety checks -> **(4)** Isolated Single-KB Readiness Benchmark (with multi-line custom questions & A/B model comparison) + Mandatory Human Vote -> **(5)** Steward Sign, Disk Save, GitHub/GitLab PR or `.zip` export & KB Explorer.
3. **Tab 3 — Audit Ledger & Time-Travel:** Append-only 15-field RFC 8785 JCS ledger table, `.well-known/okf-manifest.json` inspector, `log.md` viewer, and $O(1)$ Point-in-Time ($\tau$) snapshot reconstructor.
4. **Tab 4 — Benchmarks & Architecture:** Empirical Suites 1–4 scorecard with polarity-aware deltas, interactive 5-step Benchmark Execution Inspector (inputs, retrieved context, system prompts, Python code snippets, live execution, metric formulas), and Architecture Flow Guide.
5. **System Guide (`/guide`):** Dedicated 4-tab end-to-end engineering, methodology, and onboarding guide (*Problem & Research Motivation*, *Technical Architecture & Core Features*, *Benchmark Methodology & Execution*, and *Creating & Onboarding New KBs*) with preprint and literature links, live workspace Appendix A hydration, instant cross-tab search, copyable CLI/YAML/Python examples, and direct deep-links back into Studio tabs and wizard steps (`/?tab=...&step=...`).

---

## Configuration (`config/`)

All organization identities, keys, publishing targets, LLM/embedding catalogs, and guardrails are externalized:
- **Repository & Publishing Governance:** Copy `config/okf_gov.example.yaml` -> `config/okf_gov.yaml` to configure `canonical_domain`, `steward_id`, Tier B / Tier A Ed25519 keys, `publishing.persist_to_disk`, and `publishing.git` (GitHub / GitLab).
- **Models & Prompt Guardrails:** Copy `config/llm_config.example.yaml` -> `config/llm_config.yaml` to configure `live_provider`, `model`, `available_models`, `embedding_model`, `available_embedding_models`, `agents_platform`, and `prompt_guard` (supports `${ENV_VAR:-default}` interpolation).
- **Optional Environment Variables:**
  - `OKF_GOV_GIT_TOKEN` — Service bot PAT for opening real GitHub/GitLab Pull Requests (never stored in YAML).
  - `OKF_GOV_API_TOKEN` — Optional bearer token protecting mutation endpoints when exposing the server beyond localhost.
  - `GOOGLE_API_KEY` / `LOCAL_LLM_API_KEY` / `PROMPT_GUARD_API_KEY` / `PROMPT_GUARD_WEBHOOK_KEY` — Provider keys if using Gemini API, local Ollama/vLLM endpoints, or HTTP webhook guards instead of Vertex AI ADC.

---

## Quick Start — Running the Web Console Locally

### First-Time Environment Setup
```bash
python3 -m venv .venv
source .venv/bin/activate
.venv/bin/pip install -e ".[dev]"

# Create local config files from templates (if not already present)
cp -n config/okf_gov.example.yaml config/okf_gov.yaml
cp -n config/llm_config.example.yaml config/llm_config.yaml

# Authenticate Google Cloud ADC for live Vertex AI LLMs, Embeddings, and Model Armor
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
```

---

## Empirical Benchmark Protocol & Automated Tests

| Suite | Target | Scope |
| :--- | :---: | :--- |
| **Suite 1** | RQ1, H1 | 80 concepts (configurable 50–100), 80 stratified queries comparing **Vanilla Vector RAG**, **Standard OKF v0.2 (Ungoverned)**, and **OKF-Gov** across conflict, disentanglement, negative rejection, and 10 indirect prompt injections |
| **Suite 2** | RQ2, H2 | Bitemporal PiT auditing ($\tau$) across $D \in \{10, 100, 1.000\}$ deltas ($T_{\text{PiT}} \ll 1.000\text{ ms}$ local, reported separately from Cloud RPC latency) + 100% generic OKF v0.2 parser compatibility |
| **Suite 3** | RQ2, H1 | Systematic adversarial mutations (inline `.md` tamper, forged `verified`, invalid Ed25519 sig, key revocation preserving historical PiT, expired `stale_after`, tampered `.okf/history/` snapshot) |
| **Suite 4** | RQ3 | Autonomous ADK Skill Plugin ingestion + mixed structural vs. substantive gating battery (target: 0% substantive edits passing Tier A, 100% lossless round-trip) |

```bash
# Build & verify 80 pure OKF v0.2 benchmark concepts
.venv/bin/python -m okf_gov.artifacts.builder --concepts 80

# Run full pytest suite (offline + live integration + anti-hardcoding guardrails)
.venv/bin/pytest -vv

# Quick offline benchmark smoke check (no network calls)
.venv/bin/python -m okf_gov.evaluation.benchmark --offline

# Live Suites 1-4 evaluation (updates benchmark reports & standalone artifacts/evaluation_report.html)
.venv/bin/python -m okf_gov.evaluation.benchmark --concepts 80 --queries 80

# Live run overriding LLM & Embedding model from config/llm_config.yaml
.venv/bin/python -m okf_gov.evaluation.benchmark \
  --llm-model publishers/anthropic/models/claude-sonnet-5-5 \
  --embedding-model text-embedding-005
```
