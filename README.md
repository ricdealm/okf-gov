# OKF-Gov

**OKF-Gov (`v0.2.0`)** is an open-knowledge architecture for deterministic LLM grounding, two-tier cryptographic ownership verification, RFC 6962 append-only temporal governance, subquadratic $O(S + k \log D + k \cdot C) = O(NL)$ selective memory routing, and fail-closed Bounded Autonomy implemented in **Python**, **JavaScript**, and **Google ADK (`google-adk`)**.

It operationalizes the **Spec Driven Design** ([docs/spec_driven_design.md](docs/spec_driven_design.md)) derived from the paper *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*, focusing Phase 1 on enterprise-controlled internal AI agent ecosystems (Premise P1) and establishing the empirical foundation for future public GEO and democratization for SMEs, NGOs, and governments.

---

## Architecture Overview

OKF-Gov spans three interconnected artifacts and a hardened cryptographic, security, and routing kernel:

1. **Core Cryptographic, Security & Temporal Ledger Layer (`src/okf_gov/core/`, `src/okf_gov/governance/`)**
   - **Two-Tier Ownership Verification & Temporal PKI Lifecycle:**
     - **Tier 1:** `.well-known/okf-manifest.json` (`did:web` + Ed25519 JWKS with per-key `valid_from`, `valid_until`, and `revoked_at` lifecycle windows) anchored by `_okf.dns_txt.json` (`DNSSEC TXT`), separating `#k2026-auto-attester` (Tier A) and `#k2026-risk-board` (Tier B). Revoking a key blocks all future deltas while preserving historical Point-in-Time auditability for prior deltas.
     - **Tier 2a (Clean Markdown Principle):** Atomic `<concept>.md` files hold lightweight integrity pointers (`content_sha256`, `last_delta_id`), `epistemic_status`, `stale_after`, pure WebAssembly `attester` contracts (`runtime: wasm32-wasi`, mandatory `computation_sha256`, `executor: wasmtime-hermetic-runner`), and lossless custom producer keys (`extra="allow"`).
     - **Tier 2b (`log.md` RFC 6962 + RFC 8785 Merkle Ledger + Thread-Safe $O(\log D)$ Ephemeral Index):** Strictly append-only hash-chained temporal delta ledger implementing domain-separated RFC 6962 Merkle roots (`0x00` leaf / `0x01` internal node), full **RFC 8785 (JCS)** Equation (1a) governance envelope hashing (`approved_by`, `bundle_merkle_root`, `concept_content_sha256`, `concept_path`, `delta_id`, `diff`, `effective_from`, `effective_until`, `epistemic_status`, `governance_tier`, `prev_delta_sha256`, `signing_key_id`), `fcntl.flock` + `os.fsync()` $O(1)$ incremental disk appends, Content-Addressable `.okf/objects/<sha256>.md` snapshots, YAML alias/billion-laughs bomb protection (`safe_load_yaml_no_aliases`), and a thread-safe incremental SQLite B-tree index (`EphemeralTemporalIndex`) delivering fail-closed $O(\log D)$ **Point-in-Time reconstruction** ($t_{\text{start}} \le \tau < t_{\text{end}}$) with zero silent downgrade on tamper.
   - **Fail-Closed Differential Semantic-Impact Gate (`DifferentialGovernanceGateway`) & Pure `wasmtime` Attested Computation (`core/wasm_attester.py`):**
     - Enforces the 5-state Bounded-Autonomy workflow (`PROPOSED` $\rightarrow$ `VALIDATED` $\rightarrow$ `AUTHORISED` $\rightarrow$ `EXECUTED` $\rightarrow$ `OBSERVED`), Negative Allocation of Authority, canonical path confinement (`validate_safe_concept_path`), optimistic Compare-And-Swap (`CAS`) on `prev_delta_sha256`, and server-enforced Zero-Trust Steward custody (`OKF_GOV_SECURITY_PROFILE=production`).
     - **Tier A (`TIER_A_AUTO`):** Strict **Bi-Entailment** ($x_v^{\text{old}} \models x_v^{\text{new}} \land x_v^{\text{new}} \models x_v^{\text{old}}$) or non-deontic clarification metadata on **existing** concepts with zero numerical, negation, multilingual modal/deontic, or waiver/exception shifts; auto-signs via `#k2026-auto-attester`.
     - **Tier B (`TIER_B_STEWARD`):** All **brand-new concepts** ($x_v^{\text{old}} = \varnothing$), numerical, normative, waiver/exception, lifecycle, unlabelled prose, or cross-document (`1–2` hop) changes fail closed to `proposed` until authorized by a domain steward (`#k2026-risk-board`, including zero-trust out-of-band Ed25519 signing via `/api/steward/challenge/{proposal_id}`) and verified inside a **hermetic `wasmtime` WebAssembly (`wasm32-wasi`) sandbox** (`./attesters/verify_policy_bounds.wasm`, single-read zero-TOCTOU mandatory `computation_sha256`, `100_000` fuel cap, `1 MiB` linear memory cap, zero host imports, NaN-safe finite bounds checks).

2. **Subquadratic $O(S + k \log D + k \cdot C) = O(NL)$ Selective Memory Router (`src/okf_gov/routing/selective_router.py`)**
   - Implements **Algorithm 1**:
     1. **Dense Embeddings & Orthogonal Subspace Heads ($W_u^\top W_q = 0$):** Supports live **`gemini-embedding-2`** (`384d` Matryoshka on Google Cloud Agents Platform / Vertex AI with asymmetric `RETRIEVAL_QUERY`, `QUESTION_ANSWERING`, and `RETRIEVAL_DOCUMENT` conditioning, parallel `project_both()`, and thread-safe LRU cache) and fast offline deterministic `384d` embeddings with dynamic domain-agnostic co-occurrence ontology induction and intra-bundle IDF (`compute_domain_generic_terms()`). Projects governed routing $u_t = x_t W_u \in \mathcal{S}_u$ and semantic extraction $q_t = x_t W_q \in \mathcal{S}_q$ onto genuinely orthogonal rank-192 subspaces.
     2. **Stage 1 — Two-Level Hierarchical Directory SSC, Incremental Cache & Lazy Top-$k$ Cryptographic Gate:** Maintains a per-node `content_sha256` incremental cache ($O(\Delta N)$ updates) and two-level directory centroid routing ($S_{\text{dir}} \ll N$ on repositories $> 64$ nodes), lazily evaluates $I_{\text{valid}}(S^{(i)}, \tau) \in \{0, 1\}$ in $O(\log D)$ via `latest_asserted_record()`, and computes **Gated Residual Memory (GRM)** softmax weights $\gamma_t^{(i)}$, transparently separating local Point-in-Time latency ($T_{\text{PiT}}$) from cloud embedding RPC latency ($T_{\text{embed}}$).
     3. **Stage 2 — KG-RAG Markdown AST Subgraph Traversal:** Traverses 1-hop and 2-hop relative Markdown links and extracts triplets from bullets, GFM pipe tables, and section prose.
     4. **Stage 3 — Vectorized BLAS KG-Rank MMR:** Precomputes $T T^\top$ similarity matrices for anti-redundancy filtering ($w_{\text{base}} = 0.1, \delta = 0.01$).
     5. **Stage 4 — Hybrid Cross-Encoder, Spotlighting & Strict Whitelist Post-Synthesis Guardrail:** Enforces Negative Rejection abstention via dynamic intra-bundle IDF, `<untrusted_external_data>` spotlighting, Unicode NFKC + homoglyph + split multi-line prompt-injection quarantine, and strict whitelist numeric grounding (`verify_post_synthesis_grounding()`) on live LLM outputs.

3. **Three Implemented Artifacts**
   - **Artifact 1 — Dual-Index GenAI Search Simulation Engine (`src/okf_gov/agents/search_orchestrator/`):** Built on **Google ADK (`LlmAgent` + `FunctionTool` + `InMemoryRunner`)** supporting four benchmarked modes: `vanilla_rag`, `standard_graphrag`, `okf_gov`, and `disentangled_geo`.
   - **Artifact 2 — OKF Wiki Prototype Instance & Noisy Corpus (`artifacts/okf_wiki_repo/`, `artifacts/noisy_web_corpus/`):** Canonical enterprise bundle (`enterprise.example.com`) matching the exact RFC 8785 + RFC 6962 + `wasm32-wasi` cryptographic vectors in Appendix A (including human-auditable `attesters/verify_policy_bounds.wat` + deterministic `.wasm` and `.okf/objects/`), paired with Index A corporate/auxiliary noise across Scenarios S1–S9.
   - **Artifact 3 — Autonomous Schema Ingestion Skill Plugin (`src/okf_gov/agents/ingestion_skill/`, `skills/okf-gov-ingestion/SKILL.md`):** Built as a **Google ADK `Workflow`** (`START` $\rightarrow$ `ParserAgent` $\rightarrow$ `GraphLinkerAgent` $\rightarrow$ `DeltaDispatcherAgent`, zero deprecation warnings) enforcing immutable `attester` protection, path confinement, full-surface prompt-injection quarantine (`title`, `tags`, `rationale`, single- & multi-line body), and strictly unsigned `proposed` deltas.

4. **Evaluation Suite & Interactive Console (`src/okf_gov/evaluation/`, `src/okf_gov/api/`, `ui/`)**
   - Automated **S1–S10 Adversarial Testbed** & quantitative metrics evaluator (`artifacts/benchmark_report.md`, [docs/test_evaluation_guide.md](docs/test_evaluation_guide.md)).
   - **FastAPI** backend (protected by `asyncio.Lock`, CAS 409 handling, Pydantic `max_length` payload bounds, optional constant-time `OKF_GOV_API_TOKEN` bearer auth, cached Merkle verification, opt-in loopback-only `/api/pytest/run` rejecting proxy headers, and server-controlled Zero-Trust Steward mode) + **Vanilla JavaScript** interactive dashboard (`ui/index.html`, `ui/app.js`, `ui/styles.css`).

---

## Repository Structure

```text
okf-gov/
├── config/
│   └── llm_config.yaml                # Gemini 4 Hydrogen + Gemini Embedding 2 (Agents Platform) config
├── docs/
│   ├── spec_driven_design.md          # Reconciled Spec Driven Design (aligned 100% with paper)
│   └── test_evaluation_guide.md       # English technical guide for S1–S10 & T1–T33 tests
├── src/okf_gov/
│   ├── core/                          # Schemas, RFC 6962/8785 crypto, Wasmtime sandbox, SQLite PitR ledger
│   │   ├── config.py                  # YAML & environment loader for LLM and embedding backends
│   │   ├── crypto.py                  # Tier 1/2 Ed25519, PKI validity/revocation, RFC 6962 & RFC 8785 JCS
│   │   ├── index_builder.py           # Progressive disclosure index.md generator
│   │   ├── ledger.py                  # Append-only log.md, flock/fsync O(1) append, thread-safe O(log D) SQLite
│   │   ├── models.py                  # Pydantic v2 OKF v0.2 schemas (LoadedOkfBundle, wasm32-wasi attester)
│   │   ├── security.py                # Path confinement, YAML alias guard, NFKC/homoglyph injection defense
│   │   └── wasm_attester.py           # Pure hermetic wasmtime (wasm32-wasi) fuel/memory-capped attester runner
│   ├── governance/                    # Fail-closed Bi-Entailment Tier A/B gate & Zero-Trust gateway
│   ├── routing/                       # Algorithm 1 2-level O(NL) SelectiveMemoryRouter + Gemini Embedding 2
│   ├── agents/
│   │   ├── adk_model.py               # Offline deterministic BaseLlm + Gemini 4 Hydrogen ADK resolver
│   │   ├── ingestion_skill/           # Artifact 3: Google ADK Workflow ingestion pipeline
│   │   └── search_orchestrator/       # Artifact 1: Google ADK LlmAgent dual-index search + whitelist guardrail
│   ├── artifacts/                     # Artifact 2 deterministic builder/loader (exact Appendix A vectors)
│   ├── evaluation/                    # Quantitative Table 2 & Adversarial S1–S10 benchmark suite
│   └── api/                           # FastAPI REST endpoints, bearer auth, zero-trust steward challenge & UI
├── artifacts/
│   ├── okf_wiki_repo/                 # Canonical signed OKF-Gov repo (Index B + attesters/*.wasm/.wat + .okf/objects)
│   ├── noisy_web_corpus/              # Adversarial corporate/auxiliary noise corpus (Index A)
│   ├── benchmark_report.md            # Generated S1–S10 empirical scorecard & technical methodology
│   └── benchmark_report.json
├── skills/okf-gov-ingestion/SKILL.md  # Portable Agent Skill definition
├── ui/                                # JavaScript interactive simulation, auditor & test guide console
├── tests/                             # 45 automated pytest verification tests across 7 modules
├── pyproject.toml
└── README.md
```

---

## Setup & Installation

Requires **Python >= 3.11** (tested with Python 3.12–3.14).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install setuptools wheel
pip install -e ".[dev]"
```

Live Google Cloud AI configuration is managed via `config/llm_config.yaml`. By default (`default_mode: deterministic`), offline CI runs use `OkfDeterministicLlm` + deterministic `384d` embeddings. Whenever live model execution is selected (`prefer_live=True`, UI checkbox, or `OKF_GOV_LLM_MODE="live"`), the system uses **both**:
- **`gemini-4-hydrogen`** for Google ADK orchestration and grounded synthesis, and
- **`gemini-embedding-2`** (`384d` Matryoshka) for asymmetric dense neural routing and extraction

on **Google Cloud Agents Platform / Vertex AI** (`nonprod-svc-1k9s` / `Global`) via `gcloud` Application Default Credentials:

```bash
gcloud auth application-default login
# Optional: enable live gemini-4-hydrogen + gemini-embedding-2 globally
export OKF_GOV_LLM_MODE="live"
```

---

## How to Run

### 1. Rebuild & Verify Reference Artifacts (Artifact 2 & Index A)
```bash
.venv/bin/python -m okf_gov.artifacts.builder
```

### 2. Run the S1–S10 Adversarial Benchmark Suite
```bash
# Fast deterministic CI evaluation:
.venv/bin/python -m okf_gov.evaluation.benchmark

# Live cloud evaluation on gemini-4-hydrogen + gemini-embedding-2:
.venv/bin/python -m okf_gov.evaluation.benchmark --live

# Combined Online (Live Cloud) + Offline (Deterministic) comparison report:
.venv/bin/python -m okf_gov.evaluation.benchmark --both
```
This runs all 10 scenarios (`S1–S10`), evaluates **H1** and **H2**, and writes `artifacts/benchmark_report.md` and `artifacts/benchmark_report.json`.

### 3. Run the FastAPI Server & JavaScript Console
```bash
.venv/bin/uvicorn okf_gov.api.app:app --reload --port 8000
```
Then open `http://127.0.0.1:8000` in your browser to inspect:
- Dual-Index 4-Mode Search Simulator (with selectable live `gemini-4-hydrogen` + `gemini-embedding-2`)
- RFC 6962 Merkle `log.md` Chain & $O(\log D)$ Point-in-Time Reconstruction ($\tau$)
- Google ADK Workflow Ingestion Skill, Fail-Closed Tier A/B Escalation & Steward Signing
- S1–S10 Adversarial Scorecard & Interactive English Test Methodology Guide (`T1–T33`)

---

## How to Test

Run the full 45-test automated verification suite with `pytest`:

```bash
.venv/bin/pytest -vv
```

Test modules included:
- `tests/test_crypto_and_ledger.py` — Tier 1/2 cryptography, exact Appendix A RFC 6962 + RFC 8785 (JCS) + `wasm32-wasi` `computation_sha256` vector verification, Merkle immutability, inline tamper detection, Point-in-Time latency, lossless YAML round-trip.
- `tests/test_governance_gate.py` — Negative Allocation of Authority, Differential Tier A/B classification, `#k2026-auto-attester` vs `#k2026-risk-board` enforcement, hermetic `wasmtime` Attested Computation checks.
- `tests/test_selective_routing.py` — Algorithm 1 ($O(NL)$) token savings ($\ge 50\%$), `stale_after` GRM suppression, genuine orthogonal $W_u^\top W_q = 0$ ablation collapse, Negative Rejection, lowercase multi-hop traversal.
- `tests/test_adk_agents.py` — Google ADK `Workflow` (Artifact 3), Google ADK `LlmAgent` 4-mode search (Artifact 1), and FastAPI backend endpoint tests (`TestClient`).
- `tests/test_adversarial_s1_s10.py` — Master conformance gate across all 10 adversarial scenarios (`S1–S10`) and Hypotheses H1 & H2.
- `tests/test_llm_config.py` — YAML/env configuration loading and end-to-end **live Vertex AI / Agents Platform** integration testing both **`gemini-4-hydrogen`** and **`gemini-embedding-2`**.
- `tests/test_hardening_and_scale.py` — RFC 6962 second-preimage/odd-leaf invariance, historical snapshot tamper rejection, path traversal confinement (`10` vectors), untrusted YAML `attester` neutralization & `.wasm` SHA-256 pin mismatch, pure `wasmtime` fail-closed invariants (rejecting `python3.11`, missing hash pin, `NaN`), full RFC 8785 (JCS) envelope tamper & fail-closed PitR, temporal PKI key revocation (`revoked_at`), YAML billion-laughs alias bomb guard, fail-closed new-concept + waiver/modal escalation, server-controlled zero-trust out-of-band Steward Ed25519 signing + CAS, strict whitelist post-synthesis guardrail + Cyrillic homoglyph & split multi-line injection quarantine, API bearer auth & opt-in `/api/pytest/run`, GFM table AST extraction, **1,006-delta $O(\log D)$ SQLite scale**, multithreaded SQLite concurrency, and **100-node 2-level hierarchical routing**.
