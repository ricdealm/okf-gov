# OKF-Gov

**OKF-Gov (`v0.2.0`)** is an open-knowledge architecture for deterministic LLM grounding, two-tier cryptographic ownership verification, RFC 6962 append-only temporal governance, subquadratic $O(S + k \log D + k \cdot C) = O(NL)$ selective memory routing, and fail-closed Bounded Autonomy implemented in **Python**, **JavaScript**, and **Google ADK (`google-adk`)**.

It operationalizes the **Spec Driven Design** ([docs/spec_driven_design.md](docs/spec_driven_design.md)) derived from the paper *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*, focusing Phase 1 on enterprise-controlled internal AI agent ecosystems (Premise P1) and establishing the empirical foundation for future public GEO and democratization for SMEs, NGOs, and governments.

---

## Architecture Overview

OKF-Gov spans three interconnected artifacts and a hardened cryptographic, security, and routing kernel:

1. **Core Cryptographic, Security & Temporal Ledger Layer (`src/okf_gov/core/`, `src/okf_gov/governance/`)**
   - **Two-Tier Ownership Verification:**
     - **Tier 1:** `.well-known/okf-manifest.json` (`did:web` + Ed25519 JWKS) anchored by `_okf.dns_txt.json` (`DNSSEC TXT`), separating `#k2026-auto-attester` (Tier A) and `#k2026-risk-board` (Tier B).
     - **Tier 2a (Clean Markdown Principle):** Atomic `<concept>.md` files hold lightweight integrity pointers (`content_sha256`, `last_delta_id`), `epistemic_status`, `stale_after`, hash-pinned `attester` contracts (`computation_sha256`), and lossless custom producer keys (`extra="allow"`).
     - **Tier 2b (`log.md` RFC 6962 Merkle Ledger + $O(\log D)$ Ephemeral Index):** Strictly append-only hash-chained temporal delta ledger implementing domain-separated RFC 6962 Merkle roots (`0x00` leaf / `0x01` internal node), direct snapshot hash binding $H(x_v^{(k)})$ inside Equation (1a), incremental $O(1)$ disk appends, and a zero-authority ephemeral SQLite B-tree index (`EphemeralTemporalIndex`) delivering $O(\log D)$ sub-millisecond **Point-in-Time reconstruction** ($t_{\text{start}} \le \tau < t_{\text{end}}$).
   - **Fail-Closed Differential Semantic-Impact Gate (`DifferentialGovernanceGateway`):**
     - Enforces the 5-state Bounded-Autonomy workflow (`PROPOSED` $\rightarrow$ `VALIDATED` $\rightarrow$ `AUTHORISED` $\rightarrow$ `EXECUTED` $\rightarrow$ `OBSERVED`), Negative Allocation of Authority, canonical path confinement (`validate_safe_concept_path`), and optimistic Compare-And-Swap (`CAS`) concurrency control on `prev_delta_sha256`.
     - **Tier A (`TIER_A_AUTO`):** Strict **Bi-Entailment** ($x_v^{\text{old}} \models x_v^{\text{new}} \land x_v^{\text{new}} \models x_v^{\text{old}}$) or non-deontic clarification metadata with zero numerical, negation, modal/deontic, or waiver/exception shifts; auto-signs via `#k2026-auto-attester`.
     - **Tier B (`TIER_B_STEWARD`):** All numerical, normative, waiver/exception, lifecycle, unlabelled prose, or cross-document (`1–2` hop) changes fail closed to `proposed` until authorized by a domain steward (`#k2026-risk-board`, including zero-trust out-of-band Ed25519 signing via `/api/steward/challenge/{proposal_id}`) and verified by the `computation_sha256`-pinned Attested Computation script (`./attesters/verify_policy_bounds.py`) inside an isolated `-I` environment.

2. **Subquadratic $O(S + k \log D + k \cdot C) = O(NL)$ Selective Memory Router (`src/okf_gov/routing/selective_router.py`)**
   - Implements **Algorithm 1**:
     1. **Dense Embeddings & Orthogonal Subspace Heads ($W_u^\top W_q = 0$):** Supports live **`gemini-embedding-2`** (`384d` Matryoshka on Google Cloud Agents Platform / Vertex AI with asymmetric `RETRIEVAL_QUERY`, `QUESTION_ANSWERING`, and `RETRIEVAL_DOCUMENT` conditioning) and fast offline deterministic `384d` embeddings with dynamic domain-agnostic co-occurrence ontology induction. Projects governed routing $u_t = x_t W_u \in \mathcal{S}_u$ and semantic extraction $q_t = x_t W_q \in \mathcal{S}_q$ onto genuinely orthogonal rank-192 subspaces.
     2. **Stage 1 — Sparse Selective Caching (SSC) & Lazy Top-$k$ Cryptographic Gate:** Scores $M_{\text{root}}$-cached `index.md` segment vectors in $O(S)$, lazily evaluates $I_{\text{valid}}(S^{(i)}, \tau) \in \{0, 1\}$, and computes **Gated Residual Memory (GRM)** softmax weights $\gamma_t^{(i)}$.
     3. **Stage 2 — KG-RAG Markdown AST Subgraph Traversal:** Traverses 1-hop and 2-hop relative Markdown links and extracts triplets from bullets, GFM pipe tables, and section prose.
     4. **Stage 3 — Vectorized BLAS KG-Rank MMR:** Precomputes $T T^\top$ similarity matrices for anti-redundancy filtering ($w_{\text{base}} = 0.1, \delta = 0.01$).
     5. **Stage 4 — Hybrid Cross-Encoder, Spotlighting & Post-Synthesis Guardrail:** Enforces Negative Rejection abstention, `<untrusted_external_data>` spotlighting, zero-width/multilingual prompt-injection quarantine, and `verify_post_synthesis_grounding()` on live LLM outputs.

3. **Three Implemented Artifacts**
   - **Artifact 1 — Dual-Index GenAI Search Simulation Engine (`src/okf_gov/agents/search_orchestrator/`):** Built on **Google ADK (`LlmAgent` + `FunctionTool` + `InMemoryRunner`)** supporting four benchmarked modes: `vanilla_rag`, `standard_graphrag`, `okf_gov`, and `disentangled_geo`.
   - **Artifact 2 — OKF Wiki Prototype Instance & Noisy Corpus (`artifacts/okf_wiki_repo/`, `artifacts/noisy_web_corpus/`):** Canonical enterprise bundle (`enterprise.example.com`) matching the exact cryptographic vectors in Appendix A, paired with Index A corporate/auxiliary noise across Scenarios S1–S9.
   - **Artifact 3 — Autonomous Schema Ingestion Skill Plugin (`src/okf_gov/agents/ingestion_skill/`, `skills/okf-gov-ingestion/SKILL.md`):** Built as a **Google ADK `SequentialAgent`** (`ParserAgent` $\rightarrow$ `GraphLinkerAgent` $\rightarrow$ `DeltaDispatcherAgent`) enforcing immutable `attester` protection, path confinement, prompt-injection quarantine, and strictly unsigned `proposed` deltas.

4. **Evaluation Suite & Interactive Console (`src/okf_gov/evaluation/`, `src/okf_gov/api/`, `ui/`)**
   - Automated **S1–S10 Adversarial Testbed** & quantitative metrics evaluator (`artifacts/benchmark_report.md`, [docs/test_evaluation_guide.md](docs/test_evaluation_guide.md)).
   - **FastAPI** backend (protected by `asyncio.Lock`, CAS 409 handling, evaluation rate lock, and loopback diagnostic confinement) + **Vanilla JavaScript** interactive dashboard (`ui/index.html`, `ui/app.js`, `ui/styles.css`).

---

## Repository Structure

```text
okf-gov/
├── config/
│   └── llm_config.yaml                # Gemini 4 Hydrogen + Gemini Embedding 2 (Agents Platform) config
├── docs/
│   ├── spec_driven_design.md          # Reconciled Spec Driven Design (aligned 100% with paper)
│   └── test_evaluation_guide.md       # English technical guide for S1–S10 & T1–T27 tests
├── src/okf_gov/
│   ├── core/                          # Schemas, RFC 6962 Merkle/Ed25519 crypto, SQLite PitR ledger, security
│   │   ├── config.py                  # YAML & environment loader for LLM and embedding backends
│   │   ├── crypto.py                  # Tier 1/2 Ed25519, RFC 6962 Merkle tree, Eq. (1a) delta hashing
│   │   ├── index_builder.py           # Progressive disclosure index.md generator
│   │   ├── ledger.py                  # Append-only log.md, AST/GFM table parser, O(log D) SQLite index
│   │   ├── models.py                  # Pydantic v2 OKF v0.2 schemas with computation_sha256 pinning
│   │   └── security.py                # Path confinement, spotlighting & obfuscated injection detection
│   ├── governance/                    # Fail-closed Bi-Entailment Tier A/B gate & Zero-Trust gateway
│   ├── routing/                       # Algorithm 1 O(NL) SelectiveMemoryRouter + Gemini Embedding 2
│   ├── agents/
│   │   ├── adk_model.py               # Offline deterministic BaseLlm + Gemini 4 Hydrogen ADK resolver
│   │   ├── ingestion_skill/           # Artifact 3: Google ADK SequentialAgent ingestion pipeline
│   │   └── search_orchestrator/       # Artifact 1: Google ADK LlmAgent dual-index search + guardrail
│   ├── artifacts/                     # Artifact 2 deterministic builder/loader (exact Appendix A vectors)
│   ├── evaluation/                    # Quantitative Table 2 & Adversarial S1–S10 benchmark suite
│   └── api/                           # FastAPI REST endpoints, zero-trust steward challenge & UI server
├── artifacts/
│   ├── okf_wiki_repo/                 # Canonical signed OKF-Gov reference repository (Index B)
│   ├── noisy_web_corpus/              # Adversarial corporate/auxiliary noise corpus (Index A)
│   ├── benchmark_report.md            # Generated S1–S10 empirical scorecard & technical methodology
│   └── benchmark_report.json
├── skills/okf-gov-ingestion/SKILL.md  # Portable Agent Skill definition
├── ui/                                # JavaScript interactive simulation, auditor & test guide console
├── tests/                             # 39 automated pytest verification tests across 7 modules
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
```
This runs all 10 scenarios (`S1–S10`), evaluates **H1** and **H2**, and writes `artifacts/benchmark_report.md` and `artifacts/benchmark_report.json`.

### 3. Run the FastAPI Server & JavaScript Console
```bash
.venv/bin/uvicorn okf_gov.api.app:app --reload --port 8000
```
Then open `http://127.0.0.1:8000` in your browser to inspect:
- Dual-Index 4-Mode Search Simulator (with selectable live `gemini-4-hydrogen` + `gemini-embedding-2`)
- RFC 6962 Merkle `log.md` Chain & $O(\log D)$ Point-in-Time Reconstruction ($\tau$)
- Google ADK Ingestion Skill, Fail-Closed Tier A/B Escalation & Steward Signing
- S1–S10 Adversarial Scorecard & Interactive English Test Methodology Guide (`T1–T27`)

---

## How to Test

Run the full 39-test automated verification suite with `pytest`:

```bash
.venv/bin/pytest -vv
```

Test modules included:
- `tests/test_crypto_and_ledger.py` — Tier 1/2 cryptography, exact Appendix A RFC 6962 & `computation_sha256` vector verification, Merkle immutability, inline tamper detection, Point-in-Time latency, lossless YAML round-trip.
- `tests/test_governance_gate.py` — Negative Allocation of Authority, Differential Tier A/B classification, `#k2026-auto-attester` vs `#k2026-risk-board` enforcement, isolated Attested Computation checks.
- `tests/test_selective_routing.py` — Algorithm 1 ($O(NL)$) token savings ($\ge 50\%$), `stale_after` GRM suppression, genuine orthogonal $W_u^\top W_q = 0$ ablation collapse, Negative Rejection, lowercase multi-hop traversal.
- `tests/test_adk_agents.py` — Google ADK `SequentialAgent` (Artifact 3), Google ADK `LlmAgent` 4-mode search (Artifact 1), and FastAPI backend endpoint tests (`TestClient`).
- `tests/test_adversarial_s1_s10.py` — Master conformance gate across all 10 adversarial scenarios (`S1–S10`) and Hypotheses H1 & H2.
- `tests/test_llm_config.py` — YAML/env configuration loading and end-to-end **live Vertex AI / Agents Platform** integration testing both **`gemini-4-hydrogen`** and **`gemini-embedding-2`**.
- `tests/test_hardening_and_scale.py` — RFC 6962 second-preimage/odd-leaf invariance, historical snapshot tamper rejection, path traversal confinement (`10` vectors), untrusted YAML `attester` neutralization & SHA-256 pin mismatch, fail-closed waiver/modal escalation (`4` vectors), zero-trust out-of-band Steward Ed25519 signing, CAS conflict detection, Unicode/multilingual injection & post-synthesis guardrails, GFM table AST extraction, and **1,006-delta $O(\log D)$ SQLite Point-in-Time scale benchmark**.
