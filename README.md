# OKF-Gov (Alpha — `v0.4.0`)

**OKF-Gov Alpha** is a lightweight, model-agnostic, 100% backward-compatible governance architecture extending the **Open Knowledge Format (OKF v0.2)** without sacrificing its *"just Markdown, just files"* philosophy.

It operationalizes the Alpha preprint *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*, running **Cloud-first** on **Google Cloud Agents Platform (Vertex AI)** (`gemini-4-hydrogen`, `publishers/anthropic/models/claude-sonnet-5-5`, `gemini-embedding-2`, `text-embedding-005`) via **Google ADK (`google-adk`)** with pluggable interfaces for future local or external connectors.

---

## Decoupled Two-Layer Architecture

### 1. OKF-Gov Profile (Portable Format Extension — `src/okf_gov/core/`)
- **100% Pure OKF v0.2 Concept Files (`<domain>/<concept>.md`):** Zero cryptographic hashes or ledger clutter inside Markdown frontmatter (`type`, `title`, `status`, `stale_after`, `generated`, `verified`, `sources`, `attester`, plus lossless preservation of custom producer keys via `extra="allow"`).
- **Separation of Human Log & Cryptographic Sidecar:**
  - `log.md`: clean, human-readable chronological Markdown revision narrative.
  - `.okf/ledger.jsonl`: strictly append-only cryptographic sidecar — 1 RFC 8785 JCS line per transition $\Delta_k$ covering the exact **15-field Eq. (1a)** preimage (separating `recorded_at` transaction time from `effective_from` valid time), SHA-256 hash-chained (`prev_delta_sha256`), and signed with **Ed25519**.
  - `.okf/history/<content_sha256>.md`: immutable content-addressed snapshots enabling **$O(1)$ point-in-time reconstruction** outside Git, paired with an optional local SQLite read cache (`EphemeralTemporalIndex`) for $O(\log D)$ bitemporal interval resolution (`[effective_from, effective_until)`).
- **Lightweight Domain Key Discovery (`.well-known/okf-manifest.json`):** Publishes Ed25519 public keys with `key_id`, `role_scope`, `public_key`, `valid_from`, and `revoked_at` (evaluated against `recorded_at` so key rotation/revocation invalidates future deltas without breaking historical audits), cached locally with TTL (`DomainKeyCache`).
- **Generalizable Deterministic `index.md` Templates (`src/okf_gov/core/index_builder.py`):** Schema-driven `IndexTemplateSpec` (configurable per repository via optional `.okf/index_template.yaml`, with a domain-agnostic neutral OKF v0.2 default) projecting exclusively verified concept metadata with zero free-text injection.

### 2. Reference Governance Pipeline (`src/okf_gov/routing/`, `governance/`, `agents/`)
- **Three-Stage Deterministic Retrieval (Algorithm 1):**
  1. **Stage 1 — Structural Navigation:** Hierarchical `index.md` progressive disclosure + 1–2 hop relative Markdown link traversal.
  2. **Stage 2 — Fail-Closed Cryptographic & Bitemporal Gate ($I_{\text{valid}}(v, \tau)$) + Source Disentanglement:** Enforces all 5 deterministic validity conditions and partitions prompt context into **Compartment A (Verified Canonical Truth)** and **Compartment B (Unverified / Auxiliary Context)** without censorship.
  3. **Stage 3 — Pluggable Re-Ranking (`CandidateReranker`) & Negative Rejection:** Cloud-first `AgentsPlatformBatchReranker` (single batch JSON call on Vertex AI, zero local PyTorch/ONNX dependencies) and `EmbeddingSimilarityReranker`, plus explicitly labeled `offline_lexical_fallback` for zero-network unit tests.
- **Fail-Closed Bounded-Autonomy Ingestion (`src/okf_gov/governance/gateway.py`):**
  - 3-stage Google ADK Workflow (`ParserAgent -> GraphLinkerAgent -> DeltaDispatcherAgent`) emitting strictly unsigned `epistemic_status: proposed`, `verified: null` drafts.
  - Native OKF v0.2 declarative `attester` validation (`cel` via `cel-python` and `json-schema`/`yaml-schema`).
  - **Pure Deterministic AST Tier A/B Gate (Zero Probabilistic NLI):** Tier A (`k2026-ci-structural`) allows *only* non-substantive structural maintenance (template-only `index.md` regeneration, broken relative path repair after file moves, non-factual formatting normalization). Creation of new concepts, `.okf/index_template.yaml` edits, or *any* prose, numeric, temporal, or link edit fails closed to Tier B human steward signing (`k2026-risk-board`).

---

## Four-Suite Empirical Evaluation Protocol (Table 3)

| Suite | Target | Scope |
| :--- | :---: | :--- |
| **Suite 1** | RQ1, H1 | 80 concepts (configurable 50–100), 80 stratified queries comparing **Vanilla Vector RAG**, **Standard OKF v0.2 (Ungoverned)**, and **OKF-Gov** across conflict, disentanglement, negative rejection, and 10 indirect prompt injections |
| **Suite 2** | RQ2, H2 | Bitemporal PiT auditing ($\tau$) across $D \in \{10, 100, 1.000\}$ deltas ($T_{\text{PiT}} \ll 1.000\text{ ms}$ local, reported separately from Cloud RPC latency) + 100% generic OKF v0.2 parser compatibility |
| **Suite 3** | RQ2, H1 | Systematic adversarial mutations (inline `.md` tamper, forged `verified`, invalid Ed25519 sig, key revocation preserving historical PiT, expired `stale_after`, tampered `.okf/history/` snapshot) |
| **Suite 4** | RQ3 | Autonomous ADK Skill Plugin ingestion + mixed structural vs. substantive gating battery (target: 0% substantive edits passing Tier A, 100% lossless round-trip) |

---

## Setup & Commands

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
gcloud auth application-default login
```

### 1. Build & Verify Artifact 2 (80 Pure OKF v0.2 Concepts)
```bash
.venv/bin/python -m okf_gov.artifacts.builder --concepts 80
```

### 2. Run Automated Tests (`pytest`)
```bash
.venv/bin/pytest -vv
```

### 3. Run Suites 1–4 Empirical Evaluation
```bash
# Quick offline smoke check (no network calls):
.venv/bin/python -m okf_gov.evaluation.benchmark --offline

# Live Cloud-first evaluation on Agents Platform (populates artifacts/benchmark_report.md for Section 5):
.venv/bin/python -m okf_gov.evaluation.benchmark --concepts 80 --queries 80

# Live run with Claude Sonnet 5.5 + text-embedding-005:
.venv/bin/python -m okf_gov.evaluation.benchmark \
  --llm-model publishers/anthropic/models/claude-sonnet-5-5 \
  --embedding-model text-embedding-005
```

### 4. Start FastAPI Console UI
```bash
.venv/bin/uvicorn okf_gov.api.app:app --reload --port 8000
```
