# Spec Driven Design (SDD): OKF-Gov — Deterministic Grounding & Temporal Governance in LLMs

## 1. Overview, Scope (Premise P1), and Core Architectural Principles

This Spec Driven Design (SDD) defines the formal engineering architecture, cryptographic verification contracts, retrieval algorithms, security boundaries, and experimental testbeds for **OKF-Gov**, aligned with the paper *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*.

### 1.1 Empirical Scope (Premise P1)
* **Phase 1 — Enterprise-Controlled Internal Agent Ecosystems:** This specification targets enterprise AI agent ecosystems and internal conversational search engines under full organizational control, eliminating reliance on external third-party public search engines (e.g., Gemini or ChatGPT). Within corporate boundaries, canonical product specifications, financial terms, and operational policies are safeguarded against legacy intranet pages, conflicting departmental wikis, unverified support tickets, chat logs, outdated PDFs, and auxiliary external feeds.
* **Future Expansion — Public GEO and Democratization:** Because OKF-Gov relies strictly on open standards (plain Markdown/YAML files, Git version control, W3C `did:web`, DNSSEC, RFC 6962 Merkle trees, RFC 8785 canonicalization, and Ed25519), the empirical calibrations and protocol refinements acquired in Phase 1 establish the foundation for public Generative Engine Optimization (GEO) and turnkey democratization for small and medium-sized enterprises (SMEs), NGOs, and municipal governments.

### 1.2 Core Architectural Principles
1. **Bounded Autonomy, Zero-Trust Key Custody & Negative Allocation of Authority:** Agents built on **Google ADK (`google-adk`)** execute adaptive reasoning, parsing, and retrieval *only* within an externally defined task envelope with structural data-instruction isolation (*spotlighting*) and canonical path confinement. Ingestion agents are structurally prohibited from promoting proposals to `asserted`, mutating `attester` contracts, overwriting `log.md`, or holding signing keys. Application servers never derive or hold Tier B human steward private keys; Tier B signatures are produced out-of-band via hardware tokens or KMS.
2. **Fail-Closed Differential Semantic-Impact Governance (Tier A vs. Tier B):** Grammatical/orthographic normalizations satisfying strict **bidirectional semantic entailment (`Bi-Entailment`)** and non-deontic descriptive metadata enrichments (`Tier A`) are auto-approved via compare-and-swap (CAS) and signed by an isolated policy attester (`#k2026-auto-attester`). Any numerical, normative, deontic, conditional/exception, or cross-document (`1–2` hop) change—or any classifier uncertainty—**fails closed to `Tier B`**, requiring out-of-band human steward approval (`#k2026-risk-board`).
3. **Two-Tier Hybrid Ownership Verification (Clean Markdown Principle):** Concept files (`<concept>.md`) remain clean and human-readable by holding lightweight integrity pointers (`content_sha256`, `last_delta_id`), while domain keys are discovered via `.well-known/okf-manifest.json` (`did:web` + DNSSEC TXT) and all RFC 6962 Merkle roots and Ed25519 signatures are concentrated inside `log.md`.
4. **Canonical Append-Only Merkle Ledger (`log.md`) + Zero-Authority Ephemeral Read Index:** Destructive inline overwrites are prohibited. Every modification appends a hash-chained Temporal Delta Record binding $H(x_v^{(k)})$ directly into the signed preimage with RFC 3339 validity intervals $[t_{\text{start}}, t_{\text{end}})$. Point-in-time reconstruction uses a disposable local B-tree/SQLite read index ($O(\log D)$) invalidated by $M_{\text{root}}^{(k)}$ and verifies $H(\hat{x}_v(\tau)) = H(x_v^{(k)})$ before releasing state.
5. **Subquadratic $O(S + k \log D + k \cdot C) = O(NL)$ Selective Memory Routing:** Two-level directory `index.md` Sparse Selective Caching ($S \ll N$) paired with lazy Top-$k$ cryptographic verification, contrastively trained projection heads ($W_u \neq W_q$), Gated Residual Memory (GRM), AST-based KG-RAG subgraph pruning, and vectorized KG-Rank MMR reduces prompt tokens by $\ge 50\%$.
6. **Authoritative Disentanglement (Data Sovereignty vs. Censorship):** In Disentangled GEO Mode, canonical assertions from signed OKF bundles are rendered alongside explicitly attributed external counterpoints, preventing merging hallucinations without censoring third-party commentary.

---

## 2. System Architecture & Control Plane

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                 AGENT RUNTIME CONTROL PLANE (Google ADK)                     │
│  (Spotlighting Isolation, Path Confinement, Bounded Envelope, Zero-Trust KMS)│
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │
      ┌────────────────────────────────┴────────────────────────────────┐
      ▼                                                                 ▼
┌───────────────────────────────────────┐    ┌─────────────────────────────────┐
│ TIER 1 & TIER 2 VERIFICATION + INDEX  │    │ BOUNDED ADK AGENTS              │
│ • .well-known/okf-manifest.json       │    │ • Artifact 1: SearchOrchestrator│
│ • DNSSEC TXT (_okf.<domain>)          │    │ • Artifact 3: Ingestion Skill   │
│ • RFC 6962 Merkle + H(x_v^(k)) Binding│    │   (Parser, Linker, Dispatcher)  │
│ • O(log D) Ephemeral SQLite Index     │    └────────────────┬────────────────┘
└──────────────────┬────────────────────┘                     │
                   │                                    (Proposal Contract:
                   ▼                             epistemic_status: proposed,
┌───────────────────────────────────────┐            verified: null, safe path)
│ O(S + k log D) SELECTIVE ROUTER       │                     │
│ 1. Contrastive Heads (W_u != W_q)     │                     ▼
│ 2. O(S) Directory SSC via index.md    │    ┌─────────────────────────────────┐
│ 3. Lazy Top-k Crypto Gate & GRM       │    │ FAIL-CLOSED DIFFERENTIAL GATE   │
│ 4. AST KG-RAG 1–2 Hop Subgraph        │    │ • Bi-Entailment + Deontic Guard │
│ 5. Vectorized MMR + Cross-Encoder     │    │ • Pinned computation_sha256     │
│ 6. Post-Synthesis Grounding Guardrail │    │ • Tier A -> CAS + KMS Attester  │
└──────────────────┬────────────────────┘    │ • Tier B -> Out-of-Band Steward │
                   │                         └────────────────┬────────────────┘
                   ▼                                          │
┌───────────────────────────────────────┐                     ▼
│ DUAL-INDEX SEARCH & DISENTANGLEMENT   │    ┌─────────────────────────────────┐
│ • Index B: Canonical OKF-Gov Bundle   │◄───│ APPEND-ONLY MERKLE LEDGER       │
│ • Index A: Spotlit Noise/Web Corpus   │    │ • log.md (Eq. 1a w/ H(x_v^(k))) │
│ • Modes 1–4 (incl. Disentangled GEO)  │    │ • Verified Snapshot Time-Travel │
└───────────────────────────────────────┘    └─────────────────────────────────┘
```

---

## 3. Artifact Specifications

### Artifact 1: Dual-Index GenAI Search Simulation Engine
* **Purpose:** Simulates and benchmarks how enterprise AI agents and generative search pipelines retrieve, verify, prune, and synthesize canonical OKF-Gov bundles relative to noisy internal and external corpora without external search provider dependencies.
* **Algorithm 1 — Subquadratic Selective Routing, Lazy Cryptographic Gating, and Re-Ranking ($O(S + k \log D + k \cdot C) = O(NL)$):**
  1. **Step 1 — Contrastive Decoupled Projections ($u_t \neq q_t$):** Compute governed routing projection $u_t = x_t W_u$ and semantic extraction projection $q_t = x_t W_q$ over dense 384-d embeddings (`gemini-embedding-2` on Google Cloud Agents Platform / Vertex AI with asymmetric `RETRIEVAL_QUERY`, `QUESTION_ANSWERING`, and `RETRIEVAL_DOCUMENT` task conditioning when live, or deterministic 384-d embeddings offline) using rank-192 orthogonal subspace heads ($W_u^\top W_q = 0$, eliminating recall collapse when $u_t$ and $q_t$ are conflated).
  2. **Step 2 — Stage 1: Two-Level Sparse Selective Caching (SSC) & Lazy Two-Tier Governance Gate:**
     * Score $S$ directory/segment `index.md` pooling vectors $\mu^{(i)}$ cached against $M_{\text{root}}^{(k)}$: $\tilde{r}_t^{(i)} = \langle u_t, \mu^{(i)} \rangle$, selecting candidate pool $C_{\text{cand}} = \arg\text{Top-}m(\{\tilde{r}_t^{(i)}\}_{i=1}^S)$ ($m \ge k, S \ll N$).
     * Lazily for $i \in C_{\text{cand}}$: resolve `canonical_domain` public key $pk$ via `.well-known/okf-manifest.json` + DNSSEC TXT, query the $O(\log D)$ ephemeral temporal index for $t_{\text{start}} \le \tau < t_{\text{end}}$, verify Ed25519 $\sigma_k$, verify $H(\hat{x}_v(\tau)) = H(x_v^{(k)})$, `epistemic_status == asserted`, and $\tau < \text{stale\_after}$ to yield $I_{\text{valid}}(S^{(i)}, \tau) \in \{0, 1\}$.
     * Select Top-$k$ verified segments $R_t$ and compute Gated Residual Memory (GRM) softmax weights $\gamma_t^{(i)}$.
  3. **Step 3 — Stage 2: Latent Entity Anchoring & Markdown AST Subgraph Pruning (KG-RAG):** Anchor query entities $E_Q$ via case-insensitive dense embeddings and traverse 1-hop and 2-hop Markdown hyperlinks, extracting triplets from Markdown AST blocks (headings, bullet lists, tables, and attested parameters).
  4. **Step 4 — Stage 3: Vectorized Iterative MMR Anti-Redundancy Ranking (KG-Rank):** Select up to $V_{\max}$ triplets via precomputed BLAS similarity matrices with $w = w_{\text{base}} + \delta \cdot n$ ($w_{\text{base}} = 0.1, \delta = 0.01$).
  5. **Step 5 — Stage 4: Cross-Encoder Re-Ranking, Provenance Serialization & Post-Synthesis Guardrail:** Format provenance headers, enforce abstention threshold $\tau_{\text{CE}}$ for Negative Rejection (S2), spotlight/quarantine untrusted instructions (S9), and verify post-synthesis numerical/entity fidelity against $C_t^*$.

---

### Artifact 2: OKF Wiki Prototype Instance (Reference Repository)
* **Tier 1 — Domain Key Discovery Manifest (`.well-known/okf-manifest.json` & `_okf.<domain>`):**
  * Each `DidWebKeyEntry` specifies temporal PKI validity windows (`valid_from`, `valid_until`, optional `revoked_at`) so key rotation/revocation invalidates future deltas while preserving historical Point-in-Time auditability for deltas signed prior to revocation.
  * `#k2026-risk-board`: Tier B material semantic change authority (server-enforced out-of-band steward custody in production profile).
  * `#k2026-auto-attester`: Tier A fail-closed bi-entailed syntactic & non-deontic metadata authority (isolated KMS custody).
* **Tier 2a — Lightweight Canonical Concept Nodes (`<concept>.md`):**
  * Clean YAML frontmatter (`extra="allow"` for lossless producer metadata, parsed via alias-free `safe_load_yaml_no_aliases`) with pure WebAssembly Attested Computation (`runtime: wasm32-wasi`, `computation: ./attesters/verify_policy_bounds.wasm`, mandatory `computation_sha256`, `executor: wasmtime-hermetic-runner`, `attester`) executed inside a fuel-metered (`100_000` fuel), memory-capped (`1 MiB`), zero-import `wasmtime` sandbox, plus lightweight integrity pointers (`content_sha256`, `last_delta_id`).
* **Tier 2b — Strictly Append-Only RFC 6962 + RFC 8785 (JCS) Merkle Temporal Delta Ledger (`log.md`) + Thread-Safe Ephemeral Index:**
  * **RFC 6962 Merkle Root ($M_{\text{root}}^{(k)}$):** Leaf hashes prefixed with `0x00`, internal nodes prefixed with `0x01`, odd nodes promoted without duplication (preventing second-preimage attacks).
  * **Cryptographic Proof (Equations 1a & 1b — Full RFC 8785 JCS Governance Envelope):**
    $$H(\Delta_k) = \text{SHA-256}\Big(\text{JCS}\big(\{\text{approved\_by}, M_{\text{root}}^{(k)}, H(x_v^{(k)}), \text{concept\_path}, \text{delta\_id}, \text{diff}, t_{\text{start}}, t_{\text{end}}, \text{epistemic\_status}, \text{governance\_tier}, H(\Delta_{k-1}), \text{signing\_key\_id}\}\big)\Big) \quad (1\text{a})$$
    $$\sigma_k = \text{Sign}_{sk}(H(\Delta_k)) \quad (1\text{b})$$
  * **Durability & Fail-Closed PitR:** `log.md` appends via `fcntl.flock` + `os.fsync()` in $O(1)$ paired with Content-Addressable `.okf/objects/<sha256>.md` snapshots. `EphemeralTemporalIndex` is synchronized incrementally under `threading.RLock()` and `reconstruct_at()` fails closed (never silently downgrading to an older version when the governing delta at $\tau$ fails cryptographic verification).

---

### Artifact 3: Autonomous Schema Ingestion Skill Plugin Ecosystem (Google ADK)
* **ADK Multi-Agent `Workflow` (`START` $\rightarrow$ `ParserAgent` $\rightarrow$ `GraphLinkerAgent` $\rightarrow$ `DeltaDispatcherAgent`):**
  * Enforces structural spotlighting on untrusted collateral and user `rationale`, Unicode NFKC + homoglyph + split multi-line/frontmatter injection quarantine, canonical path confinement (`validate_safe_concept_path`), immutable preservation of signed `attester` contracts, and strictly unsigned `PROPOSED` output (`verified: null`).
* **Fail-Closed Differential Semantic-Impact Gate:**
  * **Tier A (`TIER_A_AUTO`):** Strict bidirectional semantic entailment ($x_v^{\text{old}} \models x_v^{\text{new}} \land x_v^{\text{new}} \models x_v^{\text{old}}$) or non-deontic metadata/clarification annotations on **existing** concepts ($x_v^{\text{old}} \neq \varnothing$) with zero numbers, negations, multilingual modal/deontic operators, or conditional/exception clauses. Verified against `computation_sha256` inside the hermetic `wasmtime` sandbox and committed atomically via CAS on $H(\Delta_{k-1})$.
  * **Tier B (`TIER_B_STEWARD`):** Any **new concept creation** ($x_v^{\text{old}} = \varnothing$), normative, numerical, deontic, conditional, lifecycle, or 1–2 hop topological mutation—or any NLI uncertainty—remains `proposed` until an authorized steward provides a valid Ed25519 signature under `#k2026-risk-board`.
