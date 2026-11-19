# OKF-Gov

**OKF-Gov** is an open-knowledge architecture for deterministic LLM grounding, two-tier cryptographic ownership verification, strictly append-only temporal governance, $O(NL)$ selective memory routing, and Bounded Autonomy implemented in **Python**, **JavaScript**, and **Google ADK (`google-adk`)**.

It operationalizes the **Spec Driven Design** ([docs/spec_driven_design.md](docs/spec_driven_design.md)) derived from the paper *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*, focusing Phase 1 on enterprise-controlled internal AI agent ecosystems (Premise P1) and establishing the empirical foundation for future public GEO and democratization for SMEs, NGOs, and governments.

---

## Architecture Overview

OKF-Gov spans three interconnected artifacts and a core cryptographic/routing kernel:

1. **Core Cryptographic & Temporal Ledger Layer (`src/okf_gov/core/`, `src/okf_gov/governance/`)**
   - **Two-Tier Ownership Verification:**
     - **Tier 1:** `.well-known/okf-manifest.json` (`did:web` + Ed25519 JWKS) anchored by `_okf.dns_txt.json` (`DNSSEC TXT`), separating `#k2026-auto-attester` (Tier A) and `#k2026-risk-board` (Tier B).
     - **Tier 2a (Clean Markdown Principle):** Atomic `<concept>.md` files hold lightweight integrity pointers (`content_sha256`, `last_delta_id`), `epistemic_status`, `stale_after`, `attester` contracts, and lossless custom producer keys (`extra="allow"`).
     - **Tier 2b (`log.md` Merkle Ledger):** Strictly append-only hash-chained temporal delta ledger implementing Equations (1a) and (1b), supporting sub-second **Point-in-Time reconstruction** ($t_{\text{start}} \le \tau < t_{\text{end}}$) and rejecting truncations or inline overwrites.
   - **Differential Semantic-Impact Gate (`DifferentialGovernanceGateway`):**
     - Enforces the 5-state Bounded-Autonomy workflow (`PROPOSED` $\rightarrow$ `VALIDATED` $\rightarrow$ `AUTHORISED` $\rightarrow$ `EXECUTED` $\rightarrow$ `OBSERVED`) and Negative Allocation of Authority.
     - **Tier A (`TIER_A_AUTO`):** Non-breaking syntactic or additive edits preserving entailment auto-promote and sign via `#k2026-auto-attester`.
     - **Tier B (`TIER_B_STEWARD`):** Numerical, normative, lifecycle, or cross-document (`1–2` hop) changes remain `proposed` until approved by an authorized domain steward (`#k2026-risk-board`) and passing the OKF v0.2 Attested Computation script (`./attesters/verify_policy_bounds.py`).

2. **$O(NL)$ Selective Memory Router (`src/okf_gov/routing/selective_router.py`)**
   - Implements **Algorithm 1**:
     1. Decoupled projections $u_t = x_t W_u$ (governed routing) and $q_t = x_t W_q$ (semantic extraction).
     2. Stage 1 **Sparse Selective Caching (SSC)** via hierarchical `index.md` summaries, Two-Tier governance gating $I_{\text{valid}}(S^{(i)}, \tau) \in \{0, 1\}$, and **Gated Residual Memory (GRM)** softmax weights $\gamma_t^{(i)}$.
     3. Stage 2 **KG-RAG** latent entity anchoring and 1-hop / 2-hop Markdown subgraph traversal.
     4. Stage 3 **KG-Rank** iterative MMR anti-redundancy filtering ($w_{\text{base}} = 0.1, \delta = 0.01$).
     5. Stage 4 Cross-Encoder re-ranking, Negative Rejection abstention, and explicit provenance serialization.

3. **Three Implemented Artifacts**
   - **Artifact 1 — Dual-Index GenAI Search Simulation Engine (`src/okf_gov/agents/search_orchestrator/`):** Built on **Google ADK (`LlmAgent` + `FunctionTool` + `InMemoryRunner`)** supporting four benchmarked modes: `vanilla_rag`, `standard_graphrag`, `okf_gov`, and `disentangled_geo` (separating signed canonical assertions in Index B from attributed public counterpoints and refuted counterfactuals in Index A).
   - **Artifact 2 — OKF Wiki Prototype Instance & Noisy Corpus (`artifacts/okf_wiki_repo/`, `artifacts/noisy_web_corpus/`):** Canonical enterprise bundle (`enterprise.example.com`) paired with Index A corporate/auxiliary noise across Scenarios S1–S9.
   - **Artifact 3 — Autonomous Schema Ingestion Skill Plugin (`src/okf_gov/agents/ingestion_skill/`, `skills/okf-gov-ingestion/SKILL.md`):** Built as a **Google ADK `SequentialAgent`** (`ParserAgent` $\rightarrow$ `GraphLinkerAgent` $\rightarrow$ `DeltaDispatcherAgent`) quarantining indirect prompt injections and emitting strictly unsigned `proposed` deltas.

4. **Evaluation Suite & Interactive Console (`src/okf_gov/evaluation/`, `src/okf_gov/api/`, `ui/`)**
   - Automated **S1–S10 Adversarial Testbed** & quantitative metrics evaluator (`artifacts/benchmark_report.md`).
   - **FastAPI** backend + **Vanilla JavaScript** interactive dashboard (`ui/index.html`, `ui/app.js`, `ui/styles.css`).

---

## Repository Structure

```text
okf-gov/
├── docs/
│   └── spec_driven_design.md          # Reconciled Spec Driven Design (aligned with arXiv paper)
├── src/okf_gov/
│   ├── core/                          # Pydantic schemas, Two-Tier Ed25519/Merkle crypto, log.md ledger
│   ├── governance/                    # Differential Tier A/B semantic gate & Bounded Autonomy gateway
│   ├── routing/                       # Algorithm 1 O(NL) SelectiveMemoryRouter (SSC/GRM/KG-RAG/MMR)
│   ├── agents/
│   │   ├── adk_model.py               # Offline deterministic BaseLlm + live Gemini resolver for Google ADK
│   │   ├── ingestion_skill/           # Artifact 3: Google ADK SequentialAgent ingestion pipeline
│   │   └── search_orchestrator/       # Artifact 1: Google ADK LlmAgent dual-index search orchestrator
│   ├── artifacts/                     # Artifact 2 builder/loader for okf_wiki_repo and noisy_web_corpus
│   ├── evaluation/                    # Quantitative Table 2 & Adversarial S1–S10 benchmark suite
│   └── api/                           # FastAPI REST endpoints & static UI server
├── artifacts/
│   ├── okf_wiki_repo/                 # Canonical signed OKF-Gov reference repository (Index B)
│   ├── noisy_web_corpus/              # Adversarial corporate/auxiliary noise corpus (Index A)
│   ├── benchmark_report.md            # Generated S1–S10 empirical scorecard
│   └── benchmark_report.json
├── skills/okf-gov-ingestion/SKILL.md  # Portable Agent Skill definition
├── ui/                                # JavaScript interactive simulation & governance console
├── tests/                             # Automated pytest suite
├── pyproject.toml
└── README.md
```

---

## Setup & Installation

Requires **Python >= 3.11** (tested with Python 3.12).

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install setuptools wheel
pip install -e ".[dev]"
```

Live Gemini configuration is managed via `config/llm_config.yaml`. By default (`default_mode: deterministic`), offline runs use `OkfDeterministicLlm`; whenever live model execution is selected (`prefer_live=True`, UI checkbox, or `OKF_GOV_LLM_MODE="live"`), it always uses **`gemini-4-hydrogen`** on **Google Cloud Agents Platform / Vertex AI** (`nonprod-svc-1k9s` / `Global`) via `gcloud` Application Default Credentials:

```bash
gcloud auth application-default login
# Optional: enable live gemini-4-hydrogen globally without per-call prefer_live=True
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
.venv/bin/python -m okf_gov.evaluation.benchmark
```
This runs all 10 scenarios (`S1–S10`), evaluates **H1** and **H2**, and writes `artifacts/benchmark_report.md` and `artifacts/benchmark_report.json`.

### 3. Run the FastAPI Server & JavaScript Console
```bash
.venv/bin/uvicorn okf_gov.api.app:app --reload --port 8000
```
Then open `http://127.0.0.1:8000` in your browser to inspect:
- Dual-Index 4-Mode Search Simulator (including Disentangled GEO Mode)
- Merkle `log.md` Chain & Point-in-Time Reconstruction ($\tau$)
- Google ADK Ingestion Skill & Differential Tier A/B Steward Escalation
- S1–S10 Adversarial Scorecard

---

## How to Test

Run the full automated Python & backend API test suite with `pytest`:

```bash
.venv/bin/pytest -v
```

Test modules included:
- `tests/test_crypto_and_ledger.py` — Tier 1/2 cryptography, Appendix A exact vector verification, Merkle hash-chain immutability, inline tamper detection, Point-in-Time reconstruction, lossless YAML round-trip.
- `tests/test_governance_gate.py` — Negative Allocation of Authority, Differential Tier A/B classification, `#k2026-auto-attester` vs `#k2026-risk-board` enforcement, Attested Computation script checks.
- `tests/test_selective_routing.py` — Algorithm 1 ($O(NL)$) token savings ($\ge 50\%$), `stale_after` GRM suppression, decoupled $u_t \neq q_t$ ablation, Negative Rejection, lowercase multi-hop traversal.
- `tests/test_adk_agents.py` — Google ADK `SequentialAgent` (Artifact 3), Google ADK `LlmAgent` 4-mode search (Artifact 1), and FastAPI backend endpoint tests (`TestClient`).
- `tests/test_adversarial_s1_s10.py` — Full S1–S10 adversarial suite validating Hypotheses H1 and H2.
