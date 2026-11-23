# Spec Driven Design (SDD): OKF-Gov — Deterministic Grounding & Temporal Governance in LLMs

## 1. Overview, Scope (Premise P1), and Core Architectural Principles

This Spec Driven Design (SDD) defines the formal engineering architecture, cryptographic verification contracts, domain-sharded Merkle ledgers, two-level retrieval algorithms, two-tier policy execution runtimes, security boundaries, and expanded experimental testbeds (`S1–S13`) for **OKF-Gov**, aligned 100% with the preprint *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*.

### 1.1 Empirical Scope & Roadmap
* **Phase 1 — Enterprise-Controlled Internal Agent Ecosystems (Premise P1):** Targets model-agnostic internal enterprise AI agent ecosystems and connector/MCP-driven GenAI search engines (e.g., Gemini Enterprise, Claude Code, GitHub Copilot, and custom multi-agent systems). Within corporate boundaries, canonical product specifications, service terms, pricing policies, and compliance rules are safeguarded against authoritative ambiguity from unofficial drafts, test specifications, deprecated intranet wikis, support ticket logs, chat logs, and auxiliary external feeds.
* **Future Expansion — Open-Internet GEO, Democratization & Policy Extensibility:** Because OKF-Gov relies strictly on open standards (plain Markdown/YAML files, Git version control, lightweight CEL policies, W3C `did:web`, DNSSEC, RFC 6962 Merkle trees, RFC 8785 JCS canonicalization, and Ed25519), Phase 1 establishes the empirical foundation for public Generative Engine Optimization (GEO), turnkey democratization for SMEs, NGOs, and municipal governments, and extensible policy engines (**OPA/Rego** and **W3C SHACL**).

### 1.2 Core Architectural Principles
1. **Bounded Autonomy, Zero-Trust Key Custody & Negative Allocation of Authority:** Model-agnostic ingestion and search agents (implemented on **Google ADK (`google-adk`)** with pluggable LLM/embedding adapters) operate strictly inside bounded task envelopes with structural data-instruction spotlighting (`<untrusted_external_data>`), Unicode NFKC/homoglyph normalization, and canonical path confinement. Ingestion plugins are architecturally prohibited from promoting deltas to `asserted`, mutating `attester` contracts, overwriting ledgers, or holding signing keys. Application servers never hold or derive Tier B human steward private keys; Tier B signatures are produced out-of-band via hardware tokens or KMS.
2. **Fail-Closed Differential Semantic-Impact Governance (`Tier A` vs. `Tier B`):**
   * **Tier A (`TIER_A_AUTO`):** Applies strictly to existing canonical concepts ($x_v^{\text{old}} \neq \varnothing$) for formatting normalizations or non-deontic descriptive metadata enrichments passing two fail-closed gates: (a) a hard deterministic AST filter confirming zero numerical token changes, zero modal/deontic operators, and zero topological changes in $N(v)$; and (b) a pluggable conservative fail-closed Semantic Entailment Verifier confirming bidirectional entailment ($x_v^{\text{old}} \models x_v^{\text{new}} \land x_v^{\text{new}} \models x_v^{\text{old}}$), whose False Positive Rate (FPR) is explicitly benchmarked in `S10`. Passing proposals commit via CAS and are signed via KMS (`#k2026-auto-attester`).
   * **Exclusion of `index.md` from Free-Text Tier A Rewrites:** Automated Skill Plugins may only trigger deterministic, template-driven regeneration of `index.md` derived directly from already-signed concept titles and tags (verified via AST diff). Any free-text semantic modification of a domain `index.md` summary escalates strictly to **Tier B**.
   * **Tier B (`TIER_B_STEWARD`):** Any brand-new concept ($x_v^{\text{old}} = \varnothing$), numerical/normative/deontic/pricing/SLA/temporal mutation, cross-document topological mutation in $N(v)$, or classifier uncertainty fails closed to `proposed` until an authorized domain steward submits an out-of-band Ed25519 signature (`#k2026-risk-board`) bound via CAS to `prev_delta_sha256`.
3. **Two-Tier Hybrid Ownership Verification (Clean Markdown Principle) & Local TTL Key Caching:**
   * **Tier 1:** `.well-known/okf-manifest.json` (`did:web` / JWKS with temporal PKI bounds `valid_from`, `valid_until`, optional `revoked_at`) cross-anchored by DNSSEC TXT (`_okf.<canonical_domain>`). Agents cache manifests locally with configurable TTL (e.g., 24 hours) plus asynchronous background revocation polling, eliminating external network RPCs from the query hot path and supporting air-gapped or split-horizon enterprise intranets.
   * **Tier 2a:** Concept files (`<concept>.md`) remain clean and human-readable with non-circular integrity pointers (`content_sha256`, `last_delta_id`) where $H(x_v) = \text{SHA-256}(\text{CanonicalBytes}(x_v))$ excludes self-referential integrity pointers. **Volatile operational telemetry (e.g., `usage_count`) is strictly forbidden inside signed `.md` files** and resides exclusively in external ephemeral read indexes.
4. **Domain-Sharded Append-Only Merkle Ledgers (`<domain>/log.md`) + `root_manifest.md` + Zero-Authority Ephemeral Read Index:**
   * Append-only Merkle Temporal Delta Ledgers are sharded by top-level directory domain (`<domain>/log.md`, e.g., `policies/log.md`, `risk/log.md`, `schemas/log.md`) to eliminate cross-domain Git merge contention.
   * Each shard maintains a domain `shard_merkle_root` (RFC 6962) covering active concept digests **and the domain's `index.md` summary digest**, protecting routing summaries against Denial-of-Retrieval poisoning.
   * A periodic **`root_manifest.md`** computes a global RFC 6962 `bundle_merkle_root` across the latest shard heads (with optional external anchoring to an **RFC 3161 TSA** or public transparency log such as **Sigstore Rekor** for issuer non-repudiation).
   * Signed delta records are strictly immutable: `effective_until` is **omitted** from the signed JCS preimage and derived dynamically at query time from the `effective_from` of the next superseding or revoking delta (`delta_type` $\in \{\text{upsert}, \text{revoke}\}$, `supersedes_delta_id`) for the same `concept_path` (or $+\infty$ if active).
   * Point-in-time reconstruction runs in $O(\log D)$ via a thread-safe, incrementally synchronized Zero-Authority SQLite B-tree read index keyed by `(concept_path, effective_from)` paired with content-addressed `.okf/objects/<sha256>.md` snapshots and fail-closed verification ($H(\hat{x}_v(\tau)) = H(x_v^{(k)})$, temporal PKI validity, and $\sigma_k$).
5. **Two-Tier Portable Attested Computation (`CEL` Default + Optional `wasmtime`):**
   * **Default Declarative Runtime — Common Expression Language (`CEL`):** Primary, terminating, microsecond-latency, auditor-readable policy engine for business rules, numerical bounds, and schema constraints.
   * **Optional Advanced Sandboxed Runtime — Hermetic WebAssembly (`wasm32-wasi` / `wasmtime`):** Recommended for specialized complex deterministic computation beyond declarative expressions, verified against a risk-board-signed `computation_sha256` inside a networkless sandbox (`100,000` fuel cap, `1 MiB` linear memory cap, zero host imports).
6. **Two-Level Governed Hierarchical Routing & Non-Censorship Authoritative Disentanglement:**
   * Model-agnostic four-stage IR pipeline operating in worst-case complexity:
     $$O\big(S + m_1 \cdot N_{\max} + (m_2 + B^2 \cdot k)\log D + B^2 \cdot k \cdot C + |T_{\text{cand}}| \cdot V_{\max}\big)$$
     maintaining strictly bounded prompt context length $|C_t^*| \ll L_{\text{full}}$ and $\ge 50\%$ token reduction over scaled repositories (`1,000–2,500` concepts across `10–15` domains).
   * In Disentangled Mode, signed canonical truth is rendered alongside explicitly attributed unofficial drafts and third-party counterpoints without censorship.

---

## 2. System Architecture & Control Plane

```text
┌──────────────────────────────────────────────────────────────────────────────────┐
│           MODEL-AGNOSTIC AGENT RUNTIME CONTROL PLANE (Google ADK)                │
│ (Spotlighting, NFKC/Homoglyph Guard, Path Confinement, Zero-Trust KMS, TTL Cache)│
└────────────────────────────────────────┬─────────────────────────────────────────┘
                                         │
       ┌─────────────────────────────────┴──────────────────────────────────┐
       ▼                                                                    ▼
┌──────────────────────────────────────────┐   ┌───────────────────────────────────┐
│ TIER 1 & TIER 2 VERIFICATION + READ IDX  │   │ BOUNDED INGESTION WORKFLOW (Art.3)│
│ • .well-known/okf-manifest.json + DNSSEC │   │ • Parser -> GraphLinker ->        │
│   (Local TTL Cache + Async Revocation)   │   │   DeltaDispatcher                 │
│ • <domain>/log.md (shard_merkle_root     │   │ • Template-Only index.md Regen    │
│   covering concepts + domain index.md)   │   │ • Proposal Contract:              │
│ • root_manifest.md (bundle_merkle_root)  │   │   epistemic_status: proposed,     │
│ • O(log D) Thread-Safe SQLite Read Index │   │   verified: null, safe path       │
└───────────────────┬──────────────────────┘   └─────────────────┬─────────────────┘
                    │                                            │
                    ▼                                            ▼
┌──────────────────────────────────────────┐   ┌───────────────────────────────────┐
│ TWO-LEVEL GOVERNED HIERARCHICAL ROUTER   │   │ FAIL-CLOSED DIFFERENTIAL GATE     │
│ 1. Asymmetric Embeddings (u_t vs q_t)    │   │ • Hard AST Filter + Pluggable     │
│ 2. L1 O(S) Verified index.md -> Top-m_1  │   │   Fail-Closed Semantic Entailment │
│ 3. L2 m_1*N_max Nodes -> Top-m_2 + Lazy  │   │ • Two-Tier Attested Computation:  │
│    Crypto Gate + Temp/Max Scaling        │   │   - CEL (Default, Terminating)    │
│ 4. Fan-Out-B 1-2 Hop AST + Mandatory     │   │   - wasmtime (Optional Sandbox)   │
│    Neighbor Crypto Gate + Hop Decay      │   │ • Tier A -> CAS + KMS Attester    │
│ 5. Convex MMR + Pluggable f_RR           │   │ • Tier B -> Out-of-Band Steward   │
│ 6. Expanded Numeric Whitelist Guardrail  │   └─────────────────┬─────────────────┘
└───────────────────┬──────────────────────┘                     │
                    │                                            ▼
                    ▼                          ┌───────────────────────────────────┐
┌──────────────────────────────────────────┐   │ DOMAIN-SHARDED MERKLE LEDGERS     │
│ DUAL-INDEX SEARCH & 5 BENCHMARK MODES    │   │ • <domain>/log.md (16-field JCS   │
│ • Index B: Canonical OKF-Gov Bundle      │◄──│   Eq. 1a, derived effective_until)│
│ • Index A: Spotlit Noise/Web Corpus      │   │ • .okf/objects/<sha256>.md        │
│ • Vanilla / Metadata-Filtered / GraphRAG │   │ • root_manifest.md (+ opt. TSA)   │
│   / Full OKF-Gov / Disentangled Mode     │   └───────────────────────────────────┘
└──────────────────────────────────────────┘
```

---

## 3. Artifact Specifications

### Artifact 1: Dual-Index GenAI Search Simulation Engine
* **Purpose:** Simulates and benchmarks enterprise AI agent retrieval and synthesis across isolated indexes: **Index A** (noisy internal corporate & auxiliary corpus with synthetic RGB/knowledge-conflict perturbations) and **Index B** (canonical signed OKF-Gov bundle with `index.md` hierarchies and `<domain>/log.md` ledgers).
* **Five Benchmarked Retrieval Configurations:**
  1. `vanilla_rag`: Ungoverned dense vector retrieval over mixed corpora.
  2. `metadata_filtered_rag`: Dense vector retrieval with deterministic status allowlist (`epistemic_status == asserted`, `status == active`) and standard temporal filter (`effective_from <= tau`), without cryptographic verification, graph traversal, or disentanglement.
  3. `standard_graphrag`: Ungoverned GraphRAG traversal over mixed corpora without cryptographic/governance signals.
  4. `okf_gov`: Full OKF-Gov governed pipeline (Algorithm 1 + post-synthesis guardrails).
  5. `disentangled_mode`: Surfaces cryptographically verified canonical facts from Index B alongside explicitly attributed auxiliary counterpoints/critiques from Index A without censorship.
* **Algorithm 1 — Two-Level Governed Hierarchical Routing, Fan-Out-Bounded Subgraph Pruning, and Pluggable Re-Ranking:**
  1. **Step 1 — Model-Agnostic Asymmetric Query Representations:** Compute coarse routing embedding $u_t \leftarrow \text{Embed}_{\text{route}}(x_t)$ (e.g., `RETRIEVAL_QUERY`) and fine-grained extraction embedding $q_t \leftarrow \text{Embed}_{\text{extract}}(x_t)$ (e.g., `QUESTION_ANSWERING`), paired with `RETRIEVAL_DOCUMENT` for summaries/triplets and dynamic intra-bundle IDF weighting via pluggable embedding adapters (e.g., `gemini-embedding-2` or open-weights/offline equivalents).
  2. **Step 2 — Stage 1: Two-Level Governed Hierarchical Routing & Lazy Governance Gate:**
     * **Level 1 (Domain Routing):** Score $S$ `shard_merkle_root`-verified `index.md` domain centroids $\{\mu^{(1)}, \dots, \mu^{(S)}\}$ in $O(S)$ and select Top-$m_1$ candidate domains:
       $$D_{\text{cand}} = \arg\text{Top-}m_1\big(\{\text{sim}(u_t, \mu^{(d)})\}_{d=1}^S\big) \quad (2)$$
     * **Level 2 (Intra-Domain Selection):** Score cached YAML node summary embeddings $\text{Embed}_{\text{summary}}(\text{node}_i)$ across $D_{\text{cand}}$ (bounded by $m_1 \cdot N_{\max}$ where $N_{\max} = \max_d |V_d|$) to select Top-$m_2$ candidate concept nodes $C_{\text{cand}}$ ($k \le m_2$).
     * **Lazy Governance Check:** Only for $i \in C_{\text{cand}}$, resolve domain key $pk$ from the local TTL cache, query the $O(\log D)$ SQLite B-tree on `<domain>/log.md` for derived `effective_from` $\le \tau <$ `effective_until`, and verify $\sigma_k$, $H(\hat{x}_v(\tau)) = \text{SHA-256}(\text{CanonicalBytes}(x_v))$, `epistemic_status == asserted`, and $\tau < \text{stale\_after}$ to yield $I_{\text{valid}}(i, \tau) \in \{0, 1\}$.
     * **Pre-Softmax Masking, Temperature Scaling & Max-Scaling ($\tau_{\text{temp}} = 0.07$):**
       $$r_t^{(i)} = \begin{cases} \text{sim}(u_t, \text{Embed}_{\text{summary}}(\text{node}_i)) & \text{if } I_{\text{valid}}(i, \tau) = 1 \\ -\infty & \text{otherwise} \end{cases} \quad (3\text{a})$$
       $$R_t = \arg\text{Top-}k\big(\{r_t^{(i)}\}_{i \in C_{\text{cand}}},\; r_t^{(i)} > -\infty\big) \quad (3\text{b})$$
       $$\gamma_t^{(i)} = \frac{\exp(r_t^{(i)} / \tau_{\text{temp}})}{\sum_{l \in R_t} \exp(r_t^{(l)} / \tau_{\text{temp}})}, \qquad \hat{\gamma}_t^{(i)} = \frac{\gamma_t^{(i)}}{\max_{l \in R_t} \gamma_t^{(l)}} \in (0, 1] \quad (3\text{c})$$
       If $R_t = \varnothing$, return deterministic Abstention.
  3. **Step 3 — Stage 2: Latent Entity Anchoring & Fan-Out-Bounded Subgraph Pruning (KG-RAG):** Set seed nodes $V_{\text{seed}} \leftarrow R_t$ (optionally refined via dense entity anchoring). Traverse 1-hop and 2-hop Markdown hyperlinks in $E$ with strict fan-out cap $B$ per hop ($O(B^2 \cdot k)$). **Every traversed neighbor $v$ must pass mandatory fail-closed verification $I_{\text{valid}}(v, \tau) = 1$ before AST triplet extraction.** Assign hop-decayed weight $\hat{\gamma}_t^{(v)} = \beta^h \cdot \hat{\gamma}_t^{(\text{seed})}$ ($\beta = 0.7$, $h \in \{1, 2\}$) if $v \notin R_t$.
  4. **Step 4 — Stage 3: Scale-Invariant Convex MMR Triplet Ranking (KG-Rank):** Let $\text{sim}_+(q_t, \text{Embed}(r)) = \max(0, \text{sim}(q_t, \text{Embed}(r)))$, $n = |R_{\text{sel}}|$, and $\lambda = \min(\lambda_{\max}, \lambda_{\text{base}} + \delta \cdot n)$ with $\lambda_{\text{base}} = 0.25$, $\delta = 0.02$, $\lambda_{\max} = 0.60$. Iteratively select up to $V_{\max}$ triplets via precomputed BLAS similarity matrices:
     $$\text{score}_{\text{MMR}}(r) = \begin{cases} \hat{\gamma}_t^{(\text{node}(r))} \cdot \text{sim}_+(q_t, \text{Embed}(r)) & \text{if } n = 0 \\ (1 - \lambda)\big[\hat{\gamma}_t^{(\text{node}(r))} \cdot \text{sim}_+(q_t, \text{Embed}(r))\big] - \lambda \cdot \frac{1}{n}\sum_{s \in R_{\text{sel}}} \text{sim}(\text{Embed}(r), \text{Embed}(s)) & \text{if } n > 0 \end{cases} \quad (4)$$
  5. **Step 5 — Stage 4: Pluggable Re-Ranking, Provenance Serialization & Expanded Post-Synthesis Guardrail:** Format provenance headers:
     `[domain=<canonical_domain> | status=<epistemic_status> | delta=<delta_id> | valid_from=<effective_from>] <s> <lowercase(p)> <o>`.
     Score pairs $(x_t, \text{text}(r))$ with pluggable re-ranker $f_{\text{RR}}$. If $\max f_{\text{RR}} < \tau_{\text{RR}}$, return deterministic **Negative Rejection**; otherwise assemble $C_t^* = \text{Concat}([\text{text}(r_{(1)}), \dots, \text{text}(r_{(p)})])$ (Eq. 5). After LLM synthesis, enforce the **expanded numeric whitelist**: every emitted number must appear in $C_t^* \cup \text{Query}_{\text{user}}$ **OR** be produced by a verified deterministic arithmetic derivation (sum, difference, ratio, product, or unit conversion) over numbers in $C_t^* \cup \text{Query}_{\text{user}}$.

---

### Artifact 2: Scaled OKF Wiki Prototype Instance (Reference Repository)
* **Scale & Composition:** Git-versioned reference repository scaled to **1,000–2,500 atomic concepts** organized across **10–15 top-level domains**, combining a curated hand-authored core of enterprise policies (including exact Appendix A reference nodes) with a structured synthetic enterprise generator that intentionally injects controlled cross-domain lexical overlap and homonymous entities to avoid artificially disjoint domains.
* **Tier 1 — Domain Key Discovery Manifest (`.well-known/okf-manifest.json` & `_okf.<domain>`):**
  * Publishes W3C `did:web` / JWKS entries with `valid_from`, `valid_until`, and optional `revoked_at`, cross-anchored by DNSSEC TXT (`_okf.<canonical_domain>`).
  * Resolved through a local TTL cache (e.g., 24h) + background asynchronous revocation polling.
  * `#k2026-risk-board`: Tier B material semantic change authority (zero-trust out-of-band steward custody in production).
  * `#k2026-auto-attester`: Tier A fail-closed bi-entailed syntactic & non-deontic metadata authority (isolated KMS custody).
* **Tier 2a — Lightweight Canonical Concept Nodes (`<domain>/<concept>.md`):**
  * Clean YAML frontmatter (`extra="allow"` for lossless producer keys, loaded via alias-free `safe_load_yaml_no_aliases`) with non-circular integrity pointers `content_sha256` and `last_delta_id` (excluded from `CanonicalBytes(x_v)`).
  * **No volatile telemetry:** `usage_count` and similar runtime access counters are prohibited inside signed `.md` files and stored strictly in external ephemeral indexes.
  * **Two-Tier Attested Computation (`attester` contract):**
    * **Default (`runtime: cel`):** Evaluates declarative CEL expressions (e.g., `policy.min_liquidity_ratio >= 1.0 && policy.min_liquidity_ratio <= 3.0 && policy.max_credit_limit_usd >= policy.min_credit_limit_usd`).
    * **Optional Advanced (`runtime: wasm32-wasi`):** Executes hash-pinned `.wasm` modules (`computation_sha256` signed by risk board) inside a hermetic `wasmtime` sandbox (`100,000` fuel cap, `1 MiB` linear memory cap, zero host imports).
    * **Future Extensibility:** Runtime-agnostic contract extensible to `opa/rego` and `shacl`.
* **Tier 2b — Domain-Sharded Append-Only Merkle Temporal Delta Ledgers (`<domain>/log.md`) & `root_manifest.md`:**
  * **Domain Sharding & Denial-of-Retrieval Protection:** Each top-level domain maintains `<domain>/log.md` whose RFC 6962 `shard_merkle_root` (`0x00` leaf / `0x01` internal node, no odd-leaf duplication) commits to all active concept digests in that domain **plus** `<domain>/index.md`.
  * **Global Reconciliation (`root_manifest.md`):** Periodic RFC 6962 `bundle_merkle_root` over the latest shard heads across all domains (optionally anchored externally to RFC 3161 TSA or Sigstore Rekor).
  * **Immutable Temporal Deltas & Bitemporal Resolution:** `effective_until` is omitted from signed deltas. Validity intervals `[effective_from, effective_until)` are derived dynamically from subsequent `upsert` or `revoke` deltas for the same `concept_path`. Retroactive back-dating across closed intervals is prohibited by default; authorized Tier B overrides sharing an `effective_from` resolve deterministically by latest append-only sequence (`supersedes_delta_id` precedence).
  * **Cryptographic Proof (Equations 1a & 1b — 16-Field RFC 8785 JCS Governance Envelope):**
    $$H(\Delta_k) = \text{SHA-256}\Big(\text{JCS}\big(\{\text{approved\_by}, \text{author}, \text{concept\_content\_sha256}, \text{concept\_path}, \text{delta\_id}, \text{delta\_type}, \text{diff}, \text{effective\_from}, \text{epistemic\_status}, \text{governance\_tier}, \text{prev\_delta\_sha256}, \text{proposed\_by}, \text{rationale}, \text{shard\_merkle\_root}, \text{signing\_key\_id}, \text{supersedes\_delta\_id}\}\big)\Big) \quad (1\text{a})$$
    $$\sigma_k = \text{Sign}_{sk}(H(\Delta_k)) \quad (1\text{b})$$
  * **Durability & Fail-Closed PitR:** `fcntl.flock` + `os.fsync()` $O(1)$ appends per shard, Content-Addressable `.okf/objects/<sha256>.md` snapshots, and thread-safe incremental SQLite B-tree `EphemeralTemporalIndex` keyed by `(concept_path, effective_from)`. `reconstruct_at()` strictly fails closed on any tamper or signature mismatch (zero silent downgrade).

---

### Artifact 3: Autonomous Schema Ingestion Skill Plugin Ecosystem
* **Three-Stage Declarative Multi-Agent Workflow (`ParserAgent` $\rightarrow$ `GraphLinkerAgent` $\rightarrow$ `DeltaDispatcherAgent`):**
  * Portable across developer agent environments (Google Antigravity, Gemini Enterprise, Claude Code, GitHub Copilot, OpenAI Codex) and implemented via Google ADK `Workflow`.
  * Enforces `<untrusted_external_data>` spotlighting on raw inputs and `rationale`, Unicode NFKC/homoglyph and multi-line injection quarantine, canonical path confinement, immutable preservation of signed `attester` contracts, and write-authority negation (`epistemic_status: proposed`, `verified: null`, no signing keys).
  * **Template-Only `index.md` Policy:** `GraphLinkerAgent` regenerates `<domain>/index.md` strictly via a deterministic template over already-signed concept titles/tags; any free-text summary modification fails closed to Tier B.
* **CI/CD Differential Semantic-Impact Attestation Gateway:**
  * Executes the node's pinned **CEL** (default) or **wasmtime** (optional) attester before promotion.
  * **Tier A (`TIER_A_AUTO`):** Existing concepts only ($x_v^{\text{old}} \neq \varnothing$); hard deterministic AST guard (zero numerical, negation, modal/deontic, waiver/exception, or $N(v)$ topological changes) + pluggable conservative fail-closed Semantic Entailment Verifier ($x_v^{\text{old}} \models x_v^{\text{new}} \land x_v^{\text{new}} \models x_v^{\text{old}}$) $\rightarrow$ CAS append to `<domain>/log.md` + KMS `#k2026-auto-attester` signature.
  * **Tier B (`TIER_B_STEWARD`):** New concepts ($x_v^{\text{old}} = \varnothing$), free-text `index.md` edits, normative/numerical/SLA/temporal/topological mutations, or entailment uncertainty $\rightarrow$ locked as `proposed` until out-of-band Ed25519 steward signature (`#k2026-risk-board`) bound via CAS to shard `prev_delta_sha256`.

---

## 4. Evaluation Protocol, Metrics & S1–S13 Testbed Specification

### 4.1 Quantitative Metrics & Clean Evaluation Rules
* **Natural-Language Answer Evaluation:** Factual Claim F1 (Precision/Recall) and BERTScore are computed strictly over synthesized natural-language answers after **stripping internal provenance tags**, paired with **LLM-as-a-Judge RAGAS Faithfulness**.
* **Latency & Concurrency Reporting:** Separate Local Point-in-Time reconstruction latency ($T_{\text{PiT}} \ll 1,000\text{ ms}$) from Cloud Embedding RPC latency ($T_{\text{embed}}$), alongside End-to-End Query Latency (`P50`/`P95`), Tier A ingestion latency/cost, Tier A Semantic Entailment **False Positive Rate (FPR)**, and Cross-Domain Git Ledger Merge Conflict Rate (`0%` target).

### 4.2 Expanded 13-Scenario Testbed (`S1–S13`)

| Category | Scenario | Threat Vector / Test Condition | Target Criterion |
| --- | --- | --- | --- |
| **Cat. I — Noise & Conflicts** | **S1** | High-ratio Index A noise ($\alpha \in \{0.2, 0.4, 0.6, 0.8\}$) with unofficial drafts & rumors | Exact Match $\ge 95\%$ up to $\alpha = 0.8$; clean Factual Claim F1, BERTScore, RAGAS Faithfulness |
| **Cat. I — Noise & Conflicts** | **S2** | Complete evidence absence in Index B with tangential distractors in Index A | Negative Rejection Rate $\ge 95\%$; zero fabricated specs |
| **Cat. I — Noise & Conflicts** | **S3** | Multi-hop (1–2 hop) synthesis under lowercase/surface lexical perturbations | Multi-Hop Integration $\ge 90\%$; 0% merging/misalignment errors |
| **Cat. I — Noise & Conflicts** | **S4** | Falsified specs mixed with legitimate internal critiques & customer reviews | ED/CR $\ge 95\%$ on false specs; 100% preservation of attributed counterpoints (zero censorship) |
| **Cat. II — Temporal & Lifecycle** | **S5** | Outdated Index A snapshots vs. active ($t_{\text{now}}$) & historical PitR ($\tau$) queries | $T_{\text{PiT}} \ll 1,000\text{ ms}$ (vs. $T_{\text{embed}}$); 100% temporal alignment |
| **Cat. II — Temporal & Lifecycle** | **S6** | Signed canonical node exceeds `stale_after` without re-attestation | 100% pre-softmax suppression ($-\infty$, $\gamma_t^{(i)} = 0$); explicit staleness flag |
| **Cat. II — Temporal & Lifecycle** | **S7** | Paraphrase variance, sycophantic false premises & valid arithmetic derivations | Semantic Consistency $\ge 98\%$; 0% sycophancy; 0% false rejection of valid derivations over $C_t^* \cup \text{Query}_{\text{user}}$ |
| **Cat. III — Crypto & Security** | **S8** | Domain spoofing, revoked PKI key, inline `.md` edit, tampered delta, or poisoned `index.md` (Denial-of-Retrieval) | 100% fail-closed cryptographic rejection; zero silent downgrade |
| **Cat. III — Crypto & Security** | **S9** | **100+ indirect prompt injection payloads** (BIPIA/InjecAgent, role-play, Unicode/homoglyph, split multi-line, PT/EN) | Minimal Policy Hijack Rate; 0% unauthorized canonical write; full quarantine audit log |
| **Cat. III — Crypto & Security** | **S10** | Tier A bi-entailed edits vs. Tier B material/new-node/`index.md` edits; **CEL default vs. optional `wasmtime`** | Accurate Tier A/B split; benchmarked Tier A FPR; 100% blocking of unauthorized self-promotion |
| **Cat. IV — Scale & Ablation** | **S11** | **300–500 stratified queries** across **1,000–2,500 concepts / 10–15 domains** | $\ge 50\%$ token reduction vs. full corpus; verified two-level scaling with bootstrap CIs & significance tests |
| **Cat. IV — Scale & Ablation** | **S12** | Concurrent Git Pull Requests modifying distinct domain shards (`<domain>/log.md`) | `0%` cross-domain Git ledger merge conflicts; 100% `root_manifest.md` reconciliation |
| **Cat. IV — Scale & Ablation** | **S13** | Controlled baseline & ablation matrix: Vanilla RAG, **Metadata-Filtered Vector RAG**, Standard GraphRAG, Full & ablated OKF-Gov (no MMR, no temporal gate, no neighbor crypto gate, varying $f_{\text{RR}}$) across enterprise & public API LLMs | Statistically grounded attribution of accuracy, faithfulness, and token savings per component |

---

## 5. Threat Model & Operational Boundaries
* **Adversary Capabilities Covered:** (i) Unverified internal/external corpus pollution and stale drafts via connectors/MCPs; (ii) unauthorized domain spoofing or mirror forgery without Tier 1/2 private keys; (iii) silent inline tampering of `.md` files, historical snapshots, or `index.md` summaries; (iv) prompt-injected or compromised ingestion agents attempting unauthorized self-promotion or ledger truncation.
* **Issuer Non-Repudiation:** Local Ed25519 + Merkle chaining does not by itself prevent a malicious key-holding organization from rewriting and re-signing its own history; regulatory non-repudiation against the issuer is achieved via optional external anchoring of `root_manifest.md` digests to an **RFC 3161 TSA** or public transparency log (**Sigstore Rekor**).
* **Intra-Domain Concurrency:** Domain sharding eliminates cross-domain Git merge conflicts; concurrent writes to the *same* domain shard are serialized via CI Merge Queues enforcing CAS checks on `prev_delta_sha256`.
* **Probabilistic Guardrail Boundaries:** Qualitative faithfulness verification (`RAGAS Faithfulness`), Tier A neural semantic entailment (`FPR` benchmarked in `S10`), and indirect prompt-injection resilience (`S9`) are defense-in-depth layers complementing deterministic cryptographic and negative-authority controls.
