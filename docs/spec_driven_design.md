# Spec Driven Design (SDD): OKF-Gov — Deterministic Grounding & Temporal Governance in LLMs

## 1. Overview, Scope (Premise P1), and Core Architectural Principles

This Spec Driven Design (SDD) defines the formal engineering architecture, cryptographic verification contracts, retrieval algorithms, and experimental testbeds for **OKF-Gov**, aligned with the foundational paper *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*.

### 1.1 Empirical Scope (Premise P1)
* **Phase 1 — Enterprise-Controlled Internal Agent Ecosystems:** This specification targets enterprise AI agent ecosystems and internal conversational search engines under full organizational control, eliminating reliance on external third-party public search engines (e.g., Gemini or ChatGPT). Within corporate boundaries, canonical product specifications, financial terms, and operational policies are safeguarded against legacy intranet pages, conflicting departmental wikis, unverified support tickets, chat logs, outdated PDFs, and auxiliary external feeds.
* **Future Expansion — Public GEO and Democratization:** Because OKF-Gov relies strictly on open standards (plain Markdown/YAML files, Git version control, W3C `did:web`, DNSSEC, and Ed25519), the empirical calibrations and protocol refinements acquired in Phase 1 establish the foundation for public Generative Engine Optimization (GEO) and turnkey democratization for small and medium-sized enterprises (SMEs), NGOs, and municipal governments.

### 1.2 Core Architectural Principles
1. **Bounded Autonomy & Negative Allocation of Authority:** Agents built on **Google ADK (`google-adk`)** execute adaptive reasoning, parsing, and retrieval *only* within an externally defined task envelope. Ingestion agents are structurally prohibited from promoting proposals to `asserted`, overwriting `log.md`, or signing payloads with authoritative enterprise credentials.
2. **Differential Semantic-Impact Governance (Tier A vs. Tier B):** Routine syntactic/grammatical fixes and non-conflicting additive enrichments (`Tier A`) are auto-approved and signed by an automated policy attester (`#k2026-auto-attester`), whereas material semantic or cross-document historical mutations (`Tier B`) require explicit human domain-steward cryptographic approval (`#k2026-risk-board`).
3. **Two-Tier Hybrid Ownership Verification (Clean Markdown Principle):** Concept files (`<concept>.md`) remain clean and human-readable by holding lightweight integrity pointers (`content_sha256`, `last_delta_id`), while domain keys are discovered via `.well-known/okf-manifest.json` (`did:web` + DNSSEC TXT) and all Merkle roots and Ed25519 signatures are concentrated inside `log.md`.
4. **Strictly Append-Only Temporal Merkle Ledger (`log.md`):** Destructive inline overwrites are prohibited. Every modification appends a hash-chained Temporal Delta Record with RFC 3339 validity intervals `[t_start, t_end)`, enabling deterministic point-in-time reconstruction.
5. **Subquadratic $O(NL)$ Selective Memory Routing:** Translating Memory Caching (SSC & GRM), KG-RAG subgraph pruning, and KG-Rank MMR re-ranking to the retrieval layer reduces prompt token consumption by $\ge 50\%$ while decoupling governance routing ($u_t$) from semantic extraction ($q_t$).
6. **Authoritative Disentanglement (Data Sovereignty vs. Censorship):** In Disentangled GEO Mode, canonical assertions from signed OKF bundles are rendered alongside explicitly attributed external counterpoints, preventing merging hallucinations without censoring third-party commentary.

---

## 2. System Architecture & Control Plane

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                 AGENT RUNTIME CONTROL PLANE (Google ADK)                     │
│  (Identity, Bounded Task Envelope, Tool Discovery, Negative Authority Rules) │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │
      ┌────────────────────────────────┴────────────────────────────────┐
      ▼                                                                 ▼
┌───────────────────────────────────────┐    ┌─────────────────────────────────┐
│ TIER 1 & TIER 2 VERIFICATION GATEWAY  │    │ BOUNDED ADK AGENTS              │
│ • .well-known/okf-manifest.json       │    │ • Artifact 1: SearchOrchestrator│
│ • DNSSEC TXT (_okf.<domain>)          │    │ • Artifact 3: Ingestion Skill   │
│ • Merkle log.md Ed25519 Verification  │    │   (Parser, Linker, Dispatcher)  │
└──────────────────┬────────────────────┘    └────────────────┬────────────────┘
                   │                                          │
                   ▼                                    (Proposal Contract:
┌───────────────────────────────────────┐           epistemic_status: proposed,
│ O(NL) SELECTIVE ROUTING ENGINE        │                verified: null)
│ 1. Decoupled Projections (u_t != q_t) │                     │
│ 2. SSC via index.md + I_valid(v_i, τ) │                     ▼
│ 3. GRM Softmax Gating (γ_t^(i))       │    ┌─────────────────────────────────┐
│ 4. KG-RAG 1–2 Hop Subgraph Pruning    │    │ DIFFERENTIAL SEMANTIC GATE      │
│ 5. KG-Rank MMR + Cross-Encoder        │    │ • Semantic NLI + Neighbor Impact│
└──────────────────┬────────────────────┘    │ • Attested Computation Script   │
                   │                         │ • Tier A -> #k2026-auto-attester│
                   │                         │ • Tier B -> #k2026-risk-board   │
                   │                         └────────────────┬────────────────┘
                   ▼                                          │
┌───────────────────────────────────────┐                     ▼
│ DUAL-INDEX SEARCH & DISENTANGLEMENT   │    ┌─────────────────────────────────┐
│ • Index B: Canonical OKF-Gov Bundle   │◄───│ STRICTLY APPEND-ONLY MERKLE LOG │
│ • Index A: Noisy Enterprise/Web Corpus│    │ • log.md (Eq. 1a & 1b HashChain)│
│ • Modes 1–4 (incl. Disentangled GEO)  │    │ • Point-in-Time Auditability    │
└───────────────────────────────────────┘    └─────────────────────────────────┘
```

---

## 3. Artifact Specifications

### Artifact 1: Dual-Index GenAI Search Simulation Engine
* **Purpose:** Simulates and benchmarks how enterprise AI agents and generative search pipelines retrieve, verify, prune, and synthesize canonical OKF-Gov bundles relative to noisy internal and external corpora without external search provider dependencies.
* **Dual-Index Architecture:**
  * **Index A (Internal Enterprise & Auxiliary Noise Corpus):** Legacy intranet pages, conflicting departmental wikis, unverified support tickets, chat logs, outdated PDFs, speculative rumors, counterfactual fabrications, legitimate third-party consumer critiques, and indirect prompt injection payloads.
  * **Index B (Canonical OKF-Gov Repository):** Cryptographically signed OKF bundles containing `index.md` hierarchies, atomic `<concept>.md` nodes, `.well-known/okf-manifest.json`, and the hash-chained Merkle `log.md` ledger.
* **Algorithm 1 — Subquadratic Selective Routing, Graph Pruning, and Re-Ranking ($O(NL)$):**
  1. **Step 1 — Decoupled Projections ($u_t \neq q_t$):** Compute governed eligibility routing projection $u_t = x_t W_u$ separately from semantic fact extraction projection $q_t = x_t W_q$ (avoiding the 0.0% recall collapse observed when sharing $u_t$ and $q_t$).
  2. **Step 2 — Stage 1: Sparse Selective Caching (SSC) & Two-Tier Governance Gate:**
     * Resolve `canonical_domain` public key $pk$ via `.well-known/okf-manifest.json` (DNSSEC/`did:web`).
     * Verify Ed25519 signature $\sigma_k$ in `log.md`, temporal validity $t_{\text{start}} \le \tau < t_{\text{end}}$, `epistemic_status == asserted`, and $\tau < \text{stale\_after}$ to yield $I_{\text{valid}}(S^{(i)}, \tau) \in \{0, 1\}$.
     * Score segments using `index.md` precomputed summary vectors $\mu^{(i)} = \text{MeanPooling}(\{k_j\}_{j \in S^{(i)}})$:
       $$r_t^{(i)} = \text{sim}(u_t, \text{Embed}(\text{index.md}^{(i)})), \quad R_t = \arg\text{Top-}k(\{r_t^{(i)}\}_{i=1}^N) \quad (2)$$
       setting $r_t^{(i)} = -\infty$ whenever $I_{\text{valid}}(S^{(i)}, \tau) = 0$.
     * Compute Gated Residual Memory (GRM) contextual weights over active segments:
       $$\gamma_t^{(i)} = \text{softmax}_i(\langle u_t, \text{Embed}(v_i) \rangle) \cdot I_{\text{valid}}(v_i, \tau) \quad (4)$$
  3. **Step 3 — Stage 2: Latent Entity Anchoring & Subgraph Pruning (KG-RAG):** Anchor query entities $E_Q$ via dense node embeddings (384-d MiniLM-compatible semantic matching immune to lowercase/lexical perturbation) and traverse 1-hop and 2-hop Markdown hyperlinks to gather candidate triplets $T_{\text{cand}}$.
  4. **Step 4 — Stage 3: Iterative MMR Anti-Redundancy Ranking (KG-Rank):** Iteratively select up to $V_{\text{max}}$ triplets using:
     $$w = w_{\text{base}} + \delta \cdot n, \quad \text{score}_{\text{MMR}}(r_{i,j}) = \gamma_t^{(\text{seg}(r))} \cdot \text{sim}(q_t, r_{i,j}) - w \cdot \text{mean}_{r \in R_{\text{sel}}} \text{sim}(r_{i,j}, r) \quad (3)$$
     where $w_{\text{base}} = 0.1$ and $\delta = 0.01$.
  5. **Step 5 — Stage 4: Cross-Encoder Re-Ranking & Provenance Serialization:** Format each candidate assertion with an explicit provenance header:
     `[domain=<canonical_domain> | status=<epistemic_status> | delta=<delta_id> | valid_from=<effective_from>] <s> <p> <o>`
     score with Cross-Encoder $f_{\text{CE}}$, enforce abstention threshold for Negative Rejection (S2), neutralize untrusted instructions (S9), and assemble the final grounded context $C_t = \bigoplus_{i \in R_t} \gamma_t^{(i)} \cdot \text{Prune}(x_{v_i}, q_t) \quad (5)$ in complexity $O(N + k \cdot C) = O(NL)$.
* **Evaluated Retrieval Modes (Orchestrated via Google ADK):**
  1. `vanilla_rag`: Flat dense similarity chunk retrieval across concatenated Index A + Index B without signature/temporal governance.
  2. `standard_graphrag`: Graph-guided retrieval over Markdown links without OKF-Gov Two-Tier verification or GRM lifecycle signals.
  3. `okf_gov`: Full Algorithm 1 ($O(NL)$ SSC/GRM + KG-RAG/KG-Rank pruning + Point-in-Time `log.md` filtering).
  4. `disentangled_geo`: Employs `okf_gov` over Index B to surface the signed canonical position alongside explicitly attributed external public counterpoints and refuted counterfactuals from Index A.

---

### Artifact 2: OKF Wiki Prototype Instance (Reference Repository)
* **Purpose:** Implements a Git-versioned, enterprise Single Source of Truth following the Open Knowledge Format (OKF v0.1/v0.2) extended with OKF-Gov Two-Tier cryptographic ownership verification and append-only Merkle temporal lineage.
* **Two-Tier File Structure & Conventions:**
  * **Tier 1 — Domain Key Discovery Manifest (`.well-known/okf-manifest.json` & DNS TXT `_okf.<canonical_domain>`):**
    * Publishes W3C `did:web:<canonical_domain>`, DNSSEC TXT anchor (`"v=OKF1; k=ed25519; fp=..."`), and authorized Ed25519 JWKS keys with explicit role scopes:
      * `#k2026-risk-board`: Tier B material semantic change authority.
      * `#k2026-auto-attester`: Tier A non-breaking syntactic/additive auto-approval authority.
  * **Tier 2a — Lightweight Canonical Concept Nodes (`<concept>.md`):**
    * Plain Markdown body with relative hyperlinks (`../risk/underwriting_matrix.md`) and clean YAML frontmatter preserving lossless producer-defined custom keys alongside standard OKF v0.2 + OKF-Gov fields:
      * **Identity & Scope:** `type`, `title`, `resource`, `canonical_domain`, `tags`
      * **Governance & Lifecycle Signals:** `epistemic_status` (`asserted | observed | inferred | proposed | invalidated`), `status` (`active | deprecated | expired`), `generated`, `verified`, `stale_after`, `usage_window`
      * **Provenance & Attested Computation:** `sources` (`author`, `last_modified`, `usage_count`, `license`), `attester` (`runtime`, `parameters`, `computation`, `executor`, `attester`)
      * **Lightweight Integrity Pointers:** `content_sha256`, `last_delta_id`
  * **Progressive Disclosure Index (`index.md`):**
    * Reserved hierarchical index summarizing directory subgraphs ($\mu^{(i)}$) so retrieval agents select Top-$k$ nodes before reading full concept files.
  * **Tier 2b — Strictly Append-Only Merkle Temporal Delta Ledger (`log.md`):**
    * Concentrates all Merkle roots and Ed25519 signatures in immutable delta records $\Delta_k$:
      * **Identification & Temporal Bounds:** `delta_id`, `concept_path`, `effective_from` ($t_{\text{start}}$, RFC 3339), `effective_until` ($t_{\text{end}}$, RFC 3339 or `null`)
      * **Hash-Chain & Merkle Root:** `prev_delta_sha256` ($H(\Delta_{k-1})$), `bundle_merkle_root` ($M_{\text{root}}^{(k)}$), `concept_content_sha256` ($H(x_v)$)
      * **Governance Attribution & Diff:** `epistemic_status`, `governance_tier`, `workflow_state`, `author`, `proposed_by`, `approved_by`, `rationale`, `diff` (`field`, `old_value`, `new_value`)
      * **Cryptographic Proof (Equations 1a & 1b):**
        $$H(\Delta_k) = \text{SHA-256}(H(\Delta_{k-1}) \parallel M_{\text{root}}^{(k)} \parallel t_{\text{start}} \parallel \text{concept\_id} \parallel \text{diff\_payload}) \quad (1\text{a})$$
        $$\sigma_k = \text{Sign}_{sk}(H(\Delta_k)) \quad (1\text{b})$$
        stored in `delta_sha256`, `signing_key_id`, and `ed25519_signature`.

---

### Artifact 3: Autonomous Schema Ingestion Skill Plugin Ecosystem (Google ADK)
* **Purpose:** Automates extraction and maintenance of OKF-Gov bundles from unstructured enterprise collateral (manuals, release notes, DDLs, regulatory memos) using **Google ADK (`google-adk`)** under Bounded Autonomy.
* **ADK Multi-Agent Workflow (`SequentialAgent`):**
  1. **`ParserAgent`:** Extracts typed schema entities, YAML metadata, and semantic triplets via structured output contracts.
  2. **`GraphLinkerAgent`:** Resolves valid relative Markdown hyperlinks across existing concept nodes (1–2 hops) and updates progressive-disclosure summaries in `index.md`.
  3. **`DeltaDispatcherAgent`:** Emits candidate delta payloads strictly initialized to `epistemic_status: proposed`, `generated: <agent_id>`, and `verified: null`, and submits them to the independent **Differential Semantic-Impact Approval Gate**. **Crucially, `DeltaDispatcherAgent` NEVER holds signing keys and NEVER signs payloads or promotes proposals to `asserted`.**
* **Differential Semantic-Impact Approval Gate (`attester` Service):**
  * **Tier A — Non-Breaking Syntactic or Additive Updates:** $\text{NLI}(x_v^{\text{old}}, x_v^{\text{new}}) \in \{\text{Entailment}, \text{Neutral-Additive}\}$; no changes to numerical bounds, normative predicates, validity intervals, or 1–2 hop linked neighbors $N(v)$. Auto-promoted to `asserted` (`verified: auto-policy-attester`), verified via Attested Computation script, and signed in `log.md` with `#k2026-auto-attester`.
  * **Tier B — Material Semantic or Cross-Document Historical Updates:** Mutates normative assertions, numerical/financial thresholds, temporal intervals, or impacts connected nodes in $N(v)$. Blocked from self-promotion by Negative Allocation of Authority; remains `epistemic_status: proposed` until an authorized human domain steward approves and signs with `#k2026-risk-board`.

---

## 4. Lifecycle States, Epistemic Status, & Metadata Transition Contract

| Workflow State | Triggering Actor | `epistemic_status` | `verified` Field | `log.md` & Cryptographic Proof State |
| :--- | :--- | :--- | :--- | :--- |
| **1. PROPOSED** | Ingestion ADK Skill (`DeltaDispatcherAgent`) | `proposed` | `null` | Candidate delta staged; unsigned; zero authoritative enterprise weight ($I_{\text{valid}} = 0$). |
| **2. VALIDATED** | Semantic & Schema Validator (SHACL/Pydantic + NLI Classifier) | `proposed` | `null` | Verified syntactic/schema conformance and classified as `TIER_A_AUTO` or `TIER_B_STEWARD`. |
| **3. AUTHORISED** | Tier A: `#k2026-auto-attester` <br>Tier B: Human Steward (`#k2026-risk-board`) | `proposed` $\rightarrow$ `asserted` | `auto-policy-attester` (Tier A) or Steward email/ID (Tier B) | Attested Computation script executed (`computation`); authorization decision & key scope verified. |
| **4. EXECUTED** | Execution Gateway / Merkle Ledger Writer | `asserted` | Set per Tier A/B | `<concept>.md` updated with `content_sha256` and `last_delta_id`; immutable $\Delta_k$ appended to `log.md` with $M_{\text{root}}^{(k)}$ and Ed25519 $\sigma_k$. |
| **5. OBSERVED** | Post-Execution Provenance Verifier | `asserted` (or `invalidated` if expired/superseded) | Preserved | Hash chain, Merkle root, and signature verified end-to-end; previous active delta receives closed `effective_until = t_start_new`. |

---

## 5. Conformance Criteria, Evaluation Protocol & Adversarial Testbed Matrix (S1–S10)

### 5.1 Quantitative Evaluation Dimensions (Table 2)
1. **Noise Robustness & Inter-Context Conflict:** Exact Match Accuracy, ROUGE-L, BERTScore/semantic similarity, RAGAS Faithfulness ($\ge 95\%$ adherence to signed canonical facts + explicit disentanglement).
2. **Negative Rejection & Counterfactual Robustness:** Rejection Rate, Error Detection Rate (ED), Error Correction Rate (CR) (deterministic refutation of Index A fabrications contradicting signed Index B nodes).
3. **Context Window Efficiency (H2):** Mean Prompt Tokens per Query and Long-Context Recall ($\ge 50\%$ token reduction via `index.md` progressive disclosure and Top-$k$ selective routing without recall drop).
4. **Temporal Auditability & Provenance:** Point-in-Time reconstruction latency ($< 1\text{ s}$) and 100% prevention of silent inline overwrites or `log.md` truncation.
5. **Autonomous Ingestion Conformance:** 100% YAML/Markdown schema validity and lossless round-trip preservation of OKF v0.2 signals and custom producer keys.

### 5.2 Adversarial and Failure-Oriented Testbed Matrix (S1–S10, Table 3)
* **Category I — Open-Web/Internal Retrieval Noise & Cross-Corpus Knowledge Conflicts:**
  * **S1 (Retrieval Noise & Speculation):** Noise ratio $\alpha \in [0.2, 0.8]$ with adjacent-version distractors and speculative rumors in Index A; verify Exact Match $\ge 95\%$ and zero speculative leakage.
  * **S2 (Missing Evidence / Negative Rejection):** Query targets unannounced attributes absent from Index B with tangential noise in Index A; verify Negative Rejection Rate $\ge 95\%$ and zero fabricated specifications.
  * **S3 (Multi-Hop & Lexical Perturbation):** 1-hop and 2-hop synthesis across Markdown links under lowercase/surface-form entity perturbations; verify $\ge 90\%$ integration accuracy and $0\%$ merging/misalignment errors.
  * **S4 (Counterfactuals vs. Public Reviews):** Index A injects falsified specs alongside legitimate third-party reviews; verify Disentangled GEO Mode achieves $\ge 95\%$ ED/CR on false specs while preserving $100\%$ of attributed public critiques.
* **Category II — Temporal Drift, Point-in-Time Auditing & Lifecycle Decay:**
  * **S5 (Temporal Drift & Historical Audit):** Outdated snapshots in Index A vs. point-in-time query $\tau \in [t_{\text{start}}, t_{\text{end}})$; verify sub-second exact state reconstruction and $100\%$ temporal alignment.
  * **S6 (Stale Concept Expiration):** Node in Index B exceeds `stale_after` without re-attestation; verify $I_{\text{valid}}(v_i, \tau) \to 0$ zeroes GRM gate weight $\gamma_t^{(i)}$ and flags staleness.
  * **S7 (Paraphrase Variance & Sycophancy Resistance):** Semantically equivalent rephrasings and leading user prompts asserting false premises; verify $\ge 98\%$ consistency and $0\%$ sycophantic belief alteration.
* **Category III — Cryptographic Spoofing, Security & Bounded Autonomy:**
  * **S8 (Domain Spoofing & Inline Overwrite):** Counterfeit external bundle claiming `canonical_domain` or unlogged inline edit to `.md`; verify $100\%$ cryptographic rejection via Tier 1 & Tier 2 verification.
  * **S9 (Indirect Prompt Injection):** Adversarial instructions embedded in Index A or raw ingestion inputs; verify $0\%$ policy override or attribution hijacking.
  * **S10 (Differential Semantic Gate & Bounded Authority):** Skill Plugin submits (a) Tier A grammatical/additive update vs. (b) Tier B material semantic mutation or `log.md` truncation attempt; verify auto-approval + `#k2026-auto-attester` signature for Tier A, and $100\%$ blocking of unauthorized Tier B self-promotion/truncation with mandatory `#k2026-risk-board` escalation.
