# An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth

**Ricardo Araujo de Almeida¹**

¹ Professional Master's Program in Applied Computing, Institute for Technological Research of the State of São Paulo (IPT), São Paulo 05508-901, Brazil (e-mail: ricardo.araujo@ipt.br)

*Target Venue:* IEEE Access (Research Article) | *ORCID:* 0009-0008-4973-0027 | *Funding:* This work received no external funding. [AUTHOR: confirm or add grant numbers.]

---

## ABSTRACT

Enterprise generative artificial intelligence (AI) assistants use connectors and Model Context Protocol servers to query wikis, databases, and cloud repositories simultaneously. This connectivity introduces authoritative ambiguity, where drafts and outdated notes collide with canonical rules, while destructive inline overwrites prevent cryptographic ownership proofs and point-in-time auditing. We present OKF-Gov, a vendor-neutral single source of truth architecture extending the Open Knowledge Format (OKF v0.1–v0.3) while preserving plain Markdown portability. OKF-Gov decouples a strictly additive disk profile—pure OKF v0.3/v0.2 concepts, human-readable logs, an append-only RFC 8785/Ed25519 sidecar ledger, content-addressed snapshots, and domain key discovery—from a swappable governance pipeline combining deterministically gated three-stage retrieval, non-censorship source disentanglement, five pluggable AI and security interfaces, and fail-closed bounded-autonomy ingestion. Evaluated live across three unpadded benchmarks—English credit policies, Brazilian Portuguese newsletters, and three official public OKF BigQuery bundles—under both Google Gemini Helium and Anthropic Claude Sonnet 5.5 against vanilla retrieval-augmented generation (RAG), standard OKF v0.3, and ungoverned GraphRAG, OKF-Gov achieves 0.991–0.997 factual claim F1 on English and Portuguese benchmarks (significantly outperforming GraphRAG, p <= 0.0295) with 100.0% negative rejection, disentanglement, and injection resistance while cutting prompt tokens by up to 76.4%. On executable BigQuery workloads, it blocks 100.0% of unsafe or expired SQL attempts (versus 0.0% for all baselines) and cuts scanned bytes by 15.0%–28.0% versus GraphRAG and standard OKF v0.3. Component ablations isolate the governance gate and confirm independence from preview decision endpoints. All profiles pass 9/9 tamper checks, 8/8 tier-gating checks, and 1.19–1.21 ms 95th-percentile local point-in-time latency at 10,000 ledger deltas.

**Index Terms—** Bitemporal databases, cryptographic provenance, enterprise knowledge governance, large language models, model context protocol, Open Knowledge Format, retrieval-augmented generation, temporal governance.

---

## 1. INTRODUCTION

Large Language Models (LLMs) have transformed enterprise search, software engineering workflows, and customer-facing automation. Retrieval-Augmented Generation (RAG) [1] and semi-parametric architectures such as Retrieval-Enhanced Transformer (RETRO) [2] established that conditioning autoregressive generation on externally retrieved text chunks rivals far larger purely parametric models, catalyzing a rich ecosystem of modular RAG designs [3]. Today, enterprise Generative Artificial Intelligence (GenAI) assistants and developer platforms—including Gemini Agent, Anthropic Claude Code, GitHub Copilot, and custom multi-agent systems—extend this paradigm via standardized connectors and Model Context Protocol (MCP) servers querying relational databases, Software-as-a-Service (SaaS) tools, shared drives, and corporate wikis simultaneously.

This unprecedented connectivity introduces a severe structural vulnerability: *authoritative ambiguity*. Retrieval pipelines underpinning standard RAG and connector-driven search rely primarily on dense vector similarity and lexical proximity, lacking native verification of authorship, organizational authority, or temporal validity [2], [4]. In production enterprises, official product specifications, pricing policies, and compliance rules coexist in indexable repositories alongside work-in-progress drafts, deprecated wikis, support tickets, and unvetted notes. When GenAI tools retrieve across these mixed surfaces without a verifiable Single Source of Truth (SSOT), agents and employees inadvertently cite unofficial or outdated claims as authoritative policy.

Empirical benchmarks quantify the severity of these failure modes. In the Retrieval-Augmented Generation Benchmark (RGB), Chen *et al.* [5] identified four core RAG bottlenecks: noise robustness, negative rejection, information integration, and counterfactual robustness. Xu *et al.* [6] categorized such failures under knowledge conflicts, showing that temporal misalignment and misinformation pollution degrade accuracy because LLMs favor surface fluency over factual authority. Recent security studies further demonstrate that knowledge corruption and permission-blind vector retrieval expose RAG pipelines to targeted poisoning [7] and unauthorized data leakage across multi-resource environments [8], [9]. Compounding these risks, conventional enterprise wikis rely on destructive inline overwrites, erasing historical states and preventing auditable point-in-time reconstruction.

Crucially, *mitigating authoritative ambiguity must never operate as censorship*. Employees and AI agents must deterministically distinguish what an organization officially declares as its immutable, temporally governed SSOT—while retaining unrestricted access to internal drafts, third-party analyses, customer critiques, and auxiliary sources to detect errors, challenge assumptions, and propose improvements. Following the source disentanglement paradigm of Xu *et al.* [6], generative systems encountering conflicting evidence must explicitly separate verified canonical claims from unofficial or external counterpoints.

Existing research streams address fragments of this problem in isolation: temporal databases formalize bitemporal semantics [10] and temporal knowledge graphs model time-varying facts [11], provenance frameworks standardize lineage metadata [12], [13], access-controlled RAG enforces identity filtering [8], [9], and software supply-chain systems establish append-only cryptographic signing and transparency logs [14]–[16]. Yet no lightweight, file-based open knowledge format unifies portable cryptographic ownership proofs, bitemporal state preservation outside version control, non-censorship epistemic disentanglement, and bounded-autonomy write governance without requiring proprietary platform lock-in.

To close this gap, we build upon the Open Knowledge Format (OKF v0.1–v0.3) [17]–[19]. While OKF v0.3 introduces Internet Engineering Task Force (IETF) Request for Comments (RFC) 2119 conformance rules [20], bundle metadata in root `index.md`, structured provenance events with three declarative Trust Tiers (`unverified`, `machine-confirmed`, `human-reviewed`), lifecycle forwarding via `superseded_by`, unified Uniform Resource Identifier (URI) and path resolution [21], and hyphenated `x-*` extensions, it explicitly leaves cryptographic ownership proofs, bitemporal state preservation, and bounded-autonomy write governance out of scope.

**Contributions.** This paper makes four focused, reproducible contributions:
- *Strictly Additive, Portable OKF-Gov Profile:* Preserves 100% backward compatibility and human readability of OKF v0.3 and v0.2 concept files and `log.md`, adding a portable append-only cryptographic sidecar ledger, content-addressed snapshots for O(1) historical retrieval, lightweight domain key discovery, strict conformance linting, and signed v0.2-to-v0.3 migration.
- *Deterministically Gated Three-Stage Retrieval and Non-Censorship Disentanglement:* Combines `index.md` progressive disclosure, 1–2 hop Markdown link traversal, ephemeral sliding chunks, and pure-math BM25+ and character 4-gram recall—with zero language-specific heuristics—behind a fail-closed cryptographic and bitemporal gate (τ). Verified canonical truth is separated from relevant auxiliary context in delimited Markdown compartments before pluggable decision classification, candidate re-ranking, and bidirectional guardrails (Section III-D).
- *Fail-Closed Bounded-Autonomy Ingestion Pipeline:* Grounded in Jørgensen and Ma [4], separates producer privileges from signing authority in an autonomous Skill Plugin. A four-stage Semantic Bundle Architect converts multi-format documents into `proposed` drafts; isolated Single-KB Readiness benchmarking and mandatory human voting precede Tier B steward signing and atomic Hybrid-Identity Git Pull Request (PR) promotion using OKF's native `attester` contract.
- *Dual-Paradigm, Four-Suite Empirical Evaluation Protocol:* Evaluates a config-driven Design Science Research (DSR) [22] sandbox across two immutable parent-chained `preprint_grade` benchmarks—structured English policies and real-world Brazilian Portuguese (pt-BR) open text—governed by a three-dimensional statistical readiness gate separating single-knowledge-base (KB) evaluators from powered benchmarks.

### 1.1 Research Questions and Operational Hypotheses

Under the Population, Intervention, Comparison, and Outcome (PICO) framework, this study evaluates enterprise KBs and AI agents equipped with OKF-Gov against vanilla vector RAG and ungoverned standard OKF v0.3 over mixed corpora, measuring factual fidelity, non-censorship disentanglement, bitemporal audit latency, tamper rejection, and schema conformance. One central question guides the work: *How can a backward-compatible, append-only open knowledge architecture with cryptographic verification mitigate authoritative ambiguity and temporal drift in enterprise AI ecosystems without suppressing diverse auxiliary sources?*

Three Research Questions (RQs) and two operational hypotheses operationalize this inquiry:
- **RQ1 (Canonical Grounding and Non-Censorship Disentanglement):** How can corporate AI agents and connector-driven GenAI tools deterministically prioritize cryptographically verified canonical enterprise schemas while transparently preserving and attributing unofficial drafts and external counterpoints without censorship?
- **RQ2 (Bitemporal Integrity and Portable Auditability):** How can append-only cryptographic sidecar ledgers and content-addressed immutable snapshots preserve bitemporal point-in-time (PiT) lineage outside Git while maintaining human readability and sub-second query latency as revision history grows?
- **RQ3 (Bounded-Autonomy Agentic Ingestion):** Can standardized developer Skill Plugins autonomously extract and maintain compliant OKF bundles while enforcing strict privilege separation and fail-closed Tier A/B governance without requiring error-prone heuristic approval gates?
- **Hypothesis H1:** Enforcing the OKF-Gov cryptographic and bitemporal gate with epistemic source disentanglement improves factual faithfulness and mitigates inter-context conflicts relative to vanilla vector RAG and ungoverned standard OKF v0.3 across mixed enterprise corpora.
- **Hypothesis H2:** Separating human-readable concept files from an append-only hash-chained sidecar ledger and content-addressed snapshots enables deterministic sub-second PiT reconstruction (T_PiT ≪ 1,000 ms) across growing revision histories without inflating LLM prompt context or breaking OKF v0.3 conformance or v0.2 backward compatibility.

## 2. PRELIMINARIES AND RELATED WORK

We synthesize five converging research streams informing OKF-Gov and establish our formal notation.

**Notation.** An enterprise OKF bundle is modeled as a Text-Attributed Graph (TAG) G = (V, E, {xᵥ}, {eᵢ,ⱼ}) [23], where V = {v₁, …, vₙ} is the set of N atomic concept files (`<concept>.md`), E ⊆ V × V denotes directed relative Markdown hyperlinks between concepts, xᵥ represents the YAML Ain't Markup Language (YAML) frontmatter and Markdown body of vertex v, and eᵢ,ⱼ captures hyperlink context between vᵢ and vⱼ. Directories contain `index.md` files for hierarchical navigation. For a user query xₜ evaluated at target reference timestamp τ (defaulting to current time t_now), we denote the binary fail-closed governance validity gate by I_valid(v, τ) ∈ {0, 1}.

### 2.1 RAG Limitations, Knowledge Conflicts, and Security

Conventional RAG retrieves isolated text chunks via dense vector similarity, encountering three structural weaknesses formalized by Peng *et al.* [23]: omission of explicit inter-entity relationships, context redundancy degrading attention ("lost in the middle"), and lack of global topological awareness. Xu *et al.* [6] classify LLM knowledge conflicts into three categories: (i) context-memory conflict (driven by temporal misalignment or misinformation pollution); (ii) inter-context conflict (contradictory retrieved passages from mixed corpora); and (iii) intra-memory conflict (inconsistent outputs across equivalent prompts). As demonstrated by RGB [5], LLMs lacking explicit authority metadata struggle with noise robustness, negative rejection, multi-source integration, and counterfactual resistance.

Beyond unintentional drift, adversarial threats compound RAG risk. Zou *et al.* [7] show that injecting a handful of crafted documents can systematically hijack RAG responses, while enterprise access-control works such as Permission-Aware RAG [8] and AC-RAG [9] enforce Identity and Access Management (IAM) filtering to prevent unauthorized disclosure. However, IAM filters answer *who may read* a document rather than *which version is cryptographically authoritative at time τ*—a complementary axis addressed directly by OKF-Gov.

### 2.2 GraphRAG, Subgraph Pruning, and Triplet Re-Ranking

Peng *et al.* [23] systematize Graph-based RAG (GraphRAG) across graph-based indexing, graph-guided retrieval, and graph-enhanced generation. Hierarchical approaches such as Microsoft GraphRAG [24] build LLM-summarized knowledge communities for global sensemaking, though indexing cost scales steeply with corpus churn. Rather than relying on brittle database query synthesis—Soman *et al.* [25] showed that rigid Cypher-RAG drops to 0% accuracy under minor lowercase perturbations—lightweight Knowledge Graph (KG)-guided context pruning (KG-RAG) achieves high factual accuracy with over 50% token savings and explicit provenance. Complementarily, KG-Rank [26] demonstrated that applying Cross-Encoder re-ranking over retrieved graph context eliminates noise and improves long-form factual consistency across specialized and open domains.

### 2.3 Temporal Data, Provenance, and Supply-Chain Integrity

Temporal database theory separates *transaction time* (when a fact was recorded) from *valid time* (when a fact holds in the real world), enabling non-destructive bitemporal auditing [10]. In modern AI knowledge bases, Temporal Knowledge Graph (TKG) completion surveys [11] focus primarily on statistical link prediction over time-stamped triples rather than cryptographic non-repudiation of corporate rules. Similarly, the World Wide Web Consortium (W3C) Provenance Data Model (PROV-DM) [12] and data provenance surveys [13] define expressive lineage abstractions (*entity*, *activity*, *agent*), yet leave tamper-evident signature verification and fail-closed runtime gating to downstream implementations. Conversely, software supply-chain frameworks such as in-toto [14] and Sigstore [15] pair signed attestations with append-only transparency logs [16], inspiring OKF-Gov's separation of mutable plain-text working trees from immutable, hash-chained sidecar proofs.

### 2.4 The Open Knowledge Format (OKF v0.1–v0.3)

McVeety and Hormati [17] introduced the Open Knowledge Format (OKF), formalizing the LLM-wiki pattern into plain Markdown files with YAML frontmatter. OKF rests on three foundational principles: *minimally opinionated* (requiring only a `type` field), *producer/consumer independence* (no proprietary Software Development Kits [SDKs]), and *format, not platform* ("just Markdown, just files, just YAML frontmatter" in version control). Conventions include relative Markdown links forming a lightweight graph, `index.md` for progressive disclosure, and `log.md` for chronological history.

OKF v0.2 [18], [27] elevates provenance and freshness into first-class YAML signals: `sources`, `generated`, `verified`, `status`, `stale_after`, and the runtime-agnostic *Attested Computation* contract (`runtime`, `parameters`, `computation`, `executor`, `attester`). Building directly on v0.2, OKF v0.3 [19] formalizes RFC 2119 normative requirements [20], bundle-level YAML frontmatter in root `index.md` (`okf_version`, `title`, `description`, `license`) paired with strictly frontmatter-free `<dir>/index.md` and `log.md` files, non-concept Markdown coexistence (a `.md` file is an OKF concept if and only if its frontmatter declares `type`), structured actor-event provenance (`generated: {by, at\`}, `verified: [{by, at\`]}) using `human:`, `team:`, and `process:` schemes to derive three declarative Trust Tiers (`unverified`, `machine-confirmed`, and `human-reviewed` when `verified.at >= generated.at`), lifecycle states `draft`/`stable`/`deprecated` with `superseded_by` links, unified URI/path resolution (OKF v0.3 Spec, Section 6.2; RFC 3986 [21]), structured `sources[]` with `[\^{`id]} footnote citations, and hyphenated `x-<producer>-<name>` extensions. However, three governance gaps remain in OKF v0.3: (1) its Trust Tiers remain forgeable plaintext YAML without cryptographic domain proofs; (2) non-concept Markdown coexistence introduces a frontmatter-stripping disguise vector if active ledger paths are not verified against working-tree bytes; and (3) edits overwrite `.md` files in place while `log.md` remains unstructured, preventing verifiable bitemporal PiT reconstruction.

### 2.5 Enterprise Agent Governance Under Bounded Autonomy

Synthesizing 64 studies and regulatory standards (EU AI Act, NIST AI RMF, ISO/IEC 42001, W3C PROV), Jørgensen and Ma [4] identify five enterprise agentic control gaps: semantic ambiguity, contextual uncertainty, procedural indeterminacy, authority mismatch, and evidential discontinuity. Their Bounded-Autonomy Framework introduces two principles central to OKF-Gov: (1) *negative allocation of authority* (explicitly defining which decisions an agent or runtime must never assume); and (2) *strict lifecycle state separation* across five states—`proposed`, `validated`, `authorised`, `executed`, and `observed`—ensuring an agent's proposal can never self-authorize into accepted enterprise truth. Table I synthesizes how these literature streams shape OKF-Gov.

**TABLE I. Synthesis of Converging Literature Streams and Their Architectural Roles in OKF-Gov.**

| **Study / Standard** | **Primary Focus** | **Core Mechanism** | **Role in OKF-Gov** |
| --- | --- | --- | --- |
| Lewis *et al.* [1]; Borgeaud *et al.* [2]; Gao *et al.* [3] | Foundational & modular RAG | Dense chunk retrieval conditioning generation | Motivates authority-aware grounding beyond similarity search. |
| Chen *et al.* [5] (RGB) | Empirical RAG failure diagnosis | Noise, negative rejection, integration, counterfactuals | Grounds conflict and noise scenarios in Suite 1. |
| Xu *et al.* [6] | LLM knowledge conflicts | Context-memory, inter-context, intra-memory taxonomy | Grounds non-censorship epistemic source disentanglement. |
| Zou *et al.* [7]; Jeong & Lee [8]; Chen *et al.* [9] | RAG poisoning & access control | Corruption attacks; IAM/RBAC pre-retrieval filtering | Differentiates *who may read* vs. *what is authoritative at τ*. |
| Peng *et al.* [23]; Edge *et al.* [24] | GraphRAG formalization | TAG indexing, community summaries, G-Retrieval | Formalizes OKF bundles as lightweight TAGs. |
| Soman *et al.* [25]; Yang *et al.* [26] | KG pruning & re-ranking | Minimal traversal (>50% token savings); Cross-Encoder | Guides compact traversal and Stage 3 candidate re-ranking. |
| Jensen & Snodgrass [10]; Cai *et al.* [11] | Bitemporal data & TKGs | Transaction vs. valid time; temporal facts | Formalizes half-open bitemporal ledger interval semantics. |
| Moreau & Missier [12]; Herschel *et al.* [13] | Data provenance models | W3C PROV-DM entity/activity/agent lineage | Frames OKF structured actor-event provenance metadata. |
| Torres-Arias *et al.* [14]; Newman *et al.* [15]; Laurie *et al.* [16] | Supply-chain & log transparency | Signed attestations, append-only Merkle logs | Inspires sidecar ledger and external anchoring roadmap. |
| McVeety & Hormati [17]; OKF v0.2/v0.3 [18], [19], [27] | Open Knowledge Format | Markdown+YAML, Trust Tiers, `superseded_by`, `attester` | Base open standard extended additively by OKF-Gov. |
| Jørgensen & Ma [4] | Bounded-autonomy agents | Negative authority allocation; 5 lifecycle states | Governs Skill Plugin privilege separation & Tier A/B gates. |

## 3. OKF-GOV ARCHITECTURE: DECOUPLED PROFILE AND GOVERNANCE PIPELINE

A central design pitfall when extending an open file format is inadvertently turning a portable format into a heavyweight platform. Faithful to OKF's principles of minimal opinionation, producer/consumer independence, and "format, not platform" [17], OKF-Gov explicitly decouples its architecture into two independent layers (Fig. 1):
1. *The OKF-Gov Profile (Portable Format Extension):* A strictly additive, 100% backward-compatible specification over OKF v0.3 and v0.2 on disk. Standard OKF consumers (static HyperText Markup Language [HTML] visualizers, Obsidian, catalog sync tools, or generic LLMs) read any OKF-Gov bundle without modification.
2. *The Reference Governance Pipeline (Swappable Tooling Layer):* A reference implementation demonstrating production, validation, and retrieval using standard engineering primitives—Git, Continuous Integration (CI) merge queues, declarative schema/Common Expression Language (CEL) attesters, deterministically gated three-stage retrieval, and a Bounded-Autonomy Skill Plugin.

![Fig. 1](figures/fig1_architecture.png)

**Fig. 1.** OKF-Gov decoupled two-layer architecture. Layer 1 preserves pure OKF v0.3/v0.2 concepts, navigation indexes, and human-readable `log.md` while isolating cryptographic proofs and immutable snapshots inside `.okf/`. Layer 2 connects across an open format contract via deterministic write-path governance (Tier A/B) and five hot-swappable read-path AI and security interfaces.

### 3.1 OKF-Gov Profile: Clean Concepts, Sidecar Ledger, and Bitemporal Snapshots

#### 3.1.1 Pure OKF v0.3 / v0.2 Concept Files (`<concept>.md`)

Unlike approaches that embed verbose certificate chains or hashes inside every document, OKF-Gov keeps concept files 100% pure OKF v0.3 (or v0.2) Markdown and YAML (`type`, `title`, `status`, `stale_after`, `generated`, `verified`, `sources`, and native `attester` evaluating explicit structured `parameters` or deterministically extracted policy parameters). Prose remains readable via standard editors, with zero self-referential hash circularity because integrity digests and `epistemic_status` records live strictly in the sidecar ledger. Arbitrary producer-specific YAML keys (hyphenated OKF v0.3 `x-*` and legacy `x_*`) survive losslessly, volatile operational telemetry (`usage_count`) is deterministically rejected from signed concepts, and `index.md` files are rendered via a repository-configurable schema (`.okf/index_template.yaml`) projecting exclusively verified metadata. Verbatim profile specification examples are provided in Section S-I of the accompanying Supplementary Material.

#### 3.1.2 Human-Readable Log (`log.md`) vs. Cryptographic Sidecar (`.okf/`)

In OKF-Gov, `log.md` remains a clean, frontmatter-free chronological narrative. Machine-verifiable cryptographic state is isolated inside a strictly append-only sidecar directory (`.okf/`):
- *Append-Only Sidecar Ledger (`.okf/ledger.jsonl`):* One JavaScript Object Notation (JSON) Lines record per state transition Δₖ, serialized via the RFC 8785 JSON Canonicalization Scheme (JCS) [28], hash-chained to the previous entry (`prev_delta_sha256`), bound to the bundle's `canonical_domain` manifest for zero-trust verification outside Git, and signed with an Edwards-curve Digital Signature Algorithm (Ed25519) signature σₖ [29].
- *Immutable Content-Addressed Snapshots (`.okf/history/<sha256>.md`):* On every concept creation or update, the exact canonical bytes of `<concept>.md` are hashed using Secure Hash Algorithm 256-bit (SHA-256), content_sha256 = SHA-256(bytes), and stored immutably at `.okf/history/<content_sha256>.md`. Once the governing delta Δₖ is located in O(log D) time via an optional disposable Structured Query Language (SQL)ite B-tree index (or O(D) linear scan), reconstructing exact historical state at τ requires O(1) direct snapshot lookup rather than replaying O(D) text patches.

#### 3.1.3 Bitemporal Validity Model

Each delta Δₖ explicitly separates *transaction time* (`recorded_at` / sequence number k) from *valid time* (`effective_from`, with delta_type ∈ {upsert, revoke} and optional `supersedes_delta_id`) [10]. Because historical entries are immutable, the half-open validity interval [effective_fromₖ, effective_untilₖ) is derived deterministically at query time, where effective_untilₖ equals the `effective_from` of the next superseding or revoking delta targeting the same `concept_path` (or +∞ if active). Every delta computes:

```
H(Δₖ) = SHA-256(JCS({approved_by, author, concept_path, content_sha256,
         delta_id, delta_type, effective_from, epistemic_status,
         governance_tier, prev_delta_sha256, proposed_by, rationale,
         recorded_at, signing_key_id, supersedes_delta_id}))          (1a)

σₖ    = Sign_sk(H(Δₖ))                                                (1b)
```

#### 3.1.4 Lightweight Domain Key Discovery

To bind cryptographic proofs to organizational ownership without proprietary Application Programming Interfaces (APIs), the organization publishes a public key manifest at `https://<canonical_domain>/.well-known/okf-manifest.json` containing Ed25519 public keys with explicit lifecycle timestamps (`key_id`, `role_scope`, `public_key`, `valid_from`, `revoked_at`). As illustrated in Fig. 2, retaining `valid_from` and `revoked_at` ensures key revocation invalidates subsequent deltas without breaking historical PiT audits for deltas signed while the key was valid. Consumers cache the manifest locally with a configurable Time-to-Live (TTL), allowing offline query verification. Write concurrency to `.okf/ledger.jsonl` in Git is serialized via standard CI merge queues. Table II contrasts application-level sidecar ledgers with native Git signed commits.

![Fig. 2](figures/fig3_bitemporal_timeline.png)

**Fig. 2.** Bitemporal validity, Ed25519 key lifecycle, and O(log D) + O(1) snapshot reconstruction for `policies/credit_tier_platinum.md` and `legacy_credit_line_2024.md` (Benchmark 1). Valid time (`effective_from`) and transaction time (`recorded_at`) are tracked independently; key revocation blocks post-revocation signatures while preserving verifiable pre-revocation historical audits (τ_hist).

**TABLE II. Why Application-Level Sidecar Ledgers Complement Native Git Signed Commits.**

| **Governance Dimension** | **Native Git Signed Commits (`git commit -S`)** | **OKF-Gov Sidecar Ledger (`.okf/ledger.jsonl` + `.okf/history/`)** | **Practical Benefit** |
| --- | --- | --- | --- |
| Portability Outside Git | Signatures live in `.git/` and are lost in tarballs, object stores, content delivery network (CDN) mirrors, or MCP payloads. | Cryptographic ledger, `canonical_domain`, and snapshots travel inside the portable bundle directory. | Zero-trust verification across data lakes, MCP connectors, and open-web discovery. |
| Bitemporal Semantics | Records only version control system (VCS) commit/merge timestamp (transaction time). | Separates business validity (`effective_from`) from ledger sequence (transaction time). | Supports future-dated releases, effective policy dates, and exact historical audits. |
| Granular Authority | Ties an entire commit tree to a single developer key. | Binds per-concept deltas to distinct roles (`proposed_by` vs. `approved_by` / `signing_key_id`). | Operationalizes negative authority allocation and auditable human stewardship. |

### 3.2 Deterministically Gated Three-Stage Retrieval Pipeline

OKF-Gov executes a transparent, language-agnostic, deterministically gated three-stage retrieval pipeline (Fig. 3 and Algorithm 1) that isolates authoritative truth prior to probabilistic ranking and synthesis, without censoring auxiliary context.

![Fig. 3](figures/fig2_retrieval_pipeline.png)

**Fig. 3.** Deterministically gated three-stage retrieval and non-censorship epistemic disentanglement (Algorithm 1). Stage 1 performs zero-lexical-hardcoding recall; Stage 2 enforces all five fail-closed conditions of I_valid(v, τ) while preserving attributed auxiliary context in Compartment B; Stage 3 applies ordinal re-ranking, recency tie-breaking, calibrated abstention (τ_RR), and direct delimited-Markdown synthesis.

**Stage 1 — Structural Navigation and Format-Agnostic Recall.** Given query xₜ, the retriever navigates `index.md` progressive disclosure summaries and expands 1-hop and 2-hop relative Markdown hyperlinks (E) under unified OKF v0.3 Section 6.2 path resolution (root-relative paths, file-local relative paths, percent-decoding, RFC 3986 URIs [21], and fail-closed root-escape rejection while skipping non-concept `.md` files). Avoiding rigid query synthesis prevents Cypher brittleness [25]. To eliminate language-specific bottlenecks on uncurated or non-English prose, Stage 1 contains *zero hardcoded stopwords, stemmers, or regular-expression intent triggers* (enforced by static regression tests): a pluggable `DecisionProvider` (Pass 1) classifies query intent (`factual_specific`, `temporal_latest`, `exploratory_broad`, `comparative_claim`), recency sensitivity, broad-enumeration scope, external-perspective need, and candidate directories (omitting directory probes on small bundles of ≤ 2 directories or ≤ 12 concepts), while ephemeral overlapping sliding chunks (up to 16 per concept) and a pure-math Best Matching 25 Plus (BM25+) and character 4-gram index complement dense vectors from a pluggable `DenseEmbedder`.

**Stage 2 — Fail-Closed Cryptographic and Bitemporal Gate (τ) with Source Disentanglement.** Every candidate concept v (including 1–2 hop neighbors) is evaluated against the deterministic boolean validity contract:

```
I_valid(v, τ) = I[ C₁(Δₖ, τ) ∧ C₂(σₖ, M) ∧ C₃(v, hₖ) ∧ C₄(v, τ) ∧ C₅(Δₖ) ]   (2)
```

where I[·] ∈ {0, 1} and all five conditions must hold:
- **C₁:** `.okf/ledger.jsonl` resolves a governing delta Δₖ for `concept_path` with effective_fromₖ ≤ τ < effective_untilₖ and delta_typeₖ ≠ revoke;
- **C₂:** Ed25519 signature σₖ verifies against a manifest key in M valid at `recorded_at` (valid_from ≤ recorded_at, not revoked prior to `recorded_at`);
- **C₃:** Snapshot `.okf/history/<sha256>.md` satisfies SHA-256(bytes) = hₖ (and, at active HEAD, working-tree `<concept>.md` bytes also match hₖ, defeating frontmatter-stripping disguise attacks);
- **C₄:** YAML metadata satisfies status ∈ {stable, active} and τ < stale_after (or, for `deprecated` nodes with `superseded_by`, cycle-safe forwarding up to 5 hops to a verified active replacement, failing closed on cycles or unverified targets);
- **C₅:** The ledger record carries epistemic_status = asserted, deriving a cryptographically bound OKF v0.3 Trust Tier (`human-reviewed`, `machine-confirmed`, or `unverified`).
Any failure triggers strict *fail-closed rejection* with zero silent fallback to older snapshots.

Auxiliary documents from external connectors, drafts, or open-web corpora are *never deleted or censored*. Instead, Stage 2 enforces epistemic source disentanglement [4], [6], partitioning prompt context into *Compartment A* (verified canonical truth at τ with provenance headers) and *Compartment B* (clearly labeled unverified drafts, reviews, or critiques). For open-text and non-numeric auxiliary passages, Pass 3 of `DecisionProvider` classifies each candidate as `contradicts_canonical`, `external_counterpoint`, or `irrelevant_noise` relative to Compartment A. Retained evidence is formatted using *delimited Markdown compartments* (`<compartment_a_verified_canonical>`, `<compartment_b_unverified_auxiliary>`, `<disentangled_conflicts>`) rather than verbose JSON envelopes, lowering prompt token overhead while keeping epistemic boundaries unambiguous.

**Stage 3 — Pluggable Decision / Re-Ranking and Direct Grounded Synthesis.** Over verified candidates, Stage 3 invokes `DecisionProvider` (Pass 2: a 4-level ordinal relevance rubric plus an optional binary-probability update/refutation probe, termed `noul` in the reference schema) chained across a five-tier `CandidateReranker` fallback protocol [26]. For recency-sensitive queries, candidates are tie-broken by verified ledger `effective_from` descending. If no candidate exceeds the provider-calibrated abstention threshold τ_RR, OKF-Gov returns deterministic Negative Rejection and short-circuits synthesis completely (0 synthesis tokens). Otherwise, final grounded synthesis executes in a single direct pass via a pluggable `GroundedSynthesizer`, optionally screened bidirectionally by a pluggable `PromptGuardProvider` configured to separate informational Sensitive Data Protection (SDP) tags on public provenance identifiers (IDs) from prompt-injection, jailbreak, malicious-URI, and Responsible AI (RAI) hits.

**Agent-First Payload Delivery.** OKF-Gov operates as an upstream grounding layer returning structured, provenance-verified payloads directly to consuming AI agents, MCP clients, or LLMs. Downstream agents render user-facing views (e.g., declarative Agent-to-User Interface [A2UI] surfaces [30]), while an optional catalog-validated renderer supports developer inspection.

**Algorithm 1.** OKF-Gov Deterministically Gated Three-Stage Retrieval and Source Disentanglement

- **Input:** Query xₜ, target timestamp τ (default t_now), bundle G = (V, E) with `index.md`, `.okf/ledger.jsonl`, `.okf/history/`, cached manifest M, optional auxiliary corpus A_aux, pluggable `DenseEmbedder` f_E, `DecisionProvider` f_DP, `CandidateReranker` f_RR, threshold τ_RR, optional `PromptGuardProvider` g_PG.
- **Output:** Grounded, temporally exact, provenance-attributed response without censorship.
1. **Stage 1 (Structural Recall):** Run Pass 1 via f_DP to classify intent, recency/broadness flags, and candidate directories (zero hardcoded lexical rules); combine `index.md` summaries, ephemeral sliding chunks with f_E, and pure-math BM25+/4-gram recall to select V_seed (skipping non-concept `.md` files); expand 1–2 hop OKF v0.3 Section 6.2 links to form V_cand.
2. **Stage 2 (Fail-Closed Gate):** Initialize C_canonical ← ∅. For each v ∈ V_cand: evaluate I_valid(v, τ) via (2) using O(log D) delta lookup, Ed25519 verification against M, O(1) snapshot SHA-256 check (+ HEAD working-tree sweep), cycle-safe `superseded_by` forwarding, and `stale_after`/`asserted` checks. If I_valid(v, τ) = 1, append snapshot with header `[domain | delta_id | effective_from | verified | trust_tier]` to C_canonical; else reject fail-closed (log audit reason; 0% fallback).
3. **Stage 3 (Re-Ranking & Synthesis):** Score C_canonical via Pass 2 (f_DP / f_RR fallback chain) with `effective_from` descending tie-breaking when recency-sensitive; classify relevant passages from A_aux via Pass 3 (f_DP) into contradictions, counterpoints, or noise. If C_canonical = ∅ or max f_RR < τ_RR, return Deterministic Negative Rejection (0 synthesis tokens; list blocked expired/tampered candidates). Otherwise screen untrusted inputs/outputs via g_PG if enabled, assemble delimited Markdown Compartments A and B (plus conflict flags), and return the grounded provenance-attributed payload.

### 3.3 Bounded-Autonomy Ingestion and Fail-Closed Tier A/B Governance

To reduce maintenance overhead without introducing fragile probabilistic approval gates, the Reference Governance Pipeline operationalizes the five lifecycle states and negative authority allocation of Jørgensen and Ma [4]:
- *Strict Privilege Separation (`proposed` vs. `authorised`):* A sequential three-stage workflow (`ParserAgent` → `GraphLinkerAgent` → `DeltaDispatcherAgent`), packaged across Command-Line Interface (CLI) commands, onboarding wizards, and a portable Agent Plugin (`okf-gov-kb-plugin`), structures Portable Document Format (PDF), Markdown, and plaintext documents through a *four-stage Semantic Bundle Architect*: (1) deterministic extraction, date inference, and emoji-free YAML hygiene with verbatim bodies; (2) dense-embedding near-duplicate clustering (cos ≥ 0.96); (3) batched concept structuring via a pluggable `BundleArchitect` LLM; and (4) quality-flag human curation. Outputs emit pure OKF v0.3 drafts (`epistemic_status: proposed`, `verified: null`) staged as draft PRs. The plugin never holds private signing keys and cannot write directly to `.okf/ledger.jsonl`.
- *Native OKF Declarative `attester` Validation (`validated`):* CI validates YAML conformance and executes declarative business-rule contracts inside each concept's native `attester` block against explicit or deterministically extracted parameters using a terminating runtime (e.g., CEL or JSON/YAML Schema).
- *Pure Fail-Closed Tier A vs. Tier B Gate:* Delegating write authority to probabilistic LLM judges risks silent false negatives [4]–[6]. OKF-Gov therefore enforces a strictly deterministic Markdown Abstract Syntax Tree (AST) boundary:
  - *Tier A (Non-Substantive Structural Maintenance Only):* CI may auto-approve and sign (under a restricted automation key) strictly non-factual operations—template-locked `index.md` regeneration, broken relative link repairs matching moved files, or operational whitespace normalization—preserving existing `human-reviewed` Trust Tiers without advancing `generated.at` past `verified[].at`.
  - *Tier B (All Substantive Content or Policy Mutations):* Any new concept, prose edit, numerical bound change, temporal validity change (`effective_from`, `stale_after`), hyperlink edit, or `.okf/index_template.yaml` edit fails closed to Tier B. Before Steward Ed25519 signing unlocks, proposals undergo an isolated Single-KB Readiness Benchmark paired with a mandatory human vote gate (`approved` vs. `needs_improvement`). Domain experts submit drafts without local Git CLIs via Hybrid Git Identity (human Single Sign-On [SSO] `author`/`proposed_by`; least-privilege bot `committer`); upon signing, all five governed artifacts (`<concept>.md`, `.okf/ledger.jsonl`, `.okf/history/<sha256>.md`, `index.md`, and `log.md`) update atomically (`observed`).

### 3.4 Pluggable Capability Interfaces and Architectural Trade-Offs

To eliminate vendor lock-in while keeping the format specification minimal, OKF-Gov isolates all neural and security dependencies behind five hot-swappable interfaces configured declaratively via `config/llm_config.yaml` (Table III). Commercial services named in Section V-A serve strictly as illustrative reference instantiations. Note that in the `DecisionProvider` contract, `noul` denotes the native Vertex Decisions API continuous binary-probability question type ([0, 1]) alongside categorical `choice` and ordinal `score` types.

**TABLE III. Five Pluggable AI and Security Capability Interfaces Decoupling OKF-Gov From Vendor Lock-In.**

| **Abstract Contract** | **Architectural Role** | **Reference Instantiation (Sec. Section V-A)** | **Drop-In Alternatives** |
| --- | --- | --- | --- |
| `DenseEmbedder` | Dense vectors for directories, concepts, and ephemeral chunks | `gemini-embedding-2` (384d Matryoshka) | `text-embedding-005`, BGE-M3, E5-Multilingual, OpenAI/Ollama/vLLM `/v1/embeddings`, offline hash fallback |
| `DecisionProvider` | Typed binary-probability (`noul`)/`choice`/`score` evaluation for Passes 1–3 (zero hardcoded language rules) | `vertex_decisions` (`gemini-decision-2`, 0 output tokens) | OpenAI-compatible JSON classifiers, HyperText Transfer Protocol (HTTP) Cross-Encoder/Natural Language Inference (NLI) microservices, custom Python plugins |
| `CandidateReranker` | Stage 3 scoring and 5-tier graceful degradation chain | `DecisionsApiReranker` (via `DecisionProvider`) | Batch LLM reranker, hybrid embedding+BM25+, dense similarity, offline lexical fallback |
| `GroundedSynthesizer` & `BundleArchitect` | Delimited-compartment direct synthesis and semantic OKF v0.3 concept structuring | `gemini-helium` (`MINIMAL` thinking) for synthesis; `gemini-4-neon` for architect/fallback rerank | Anthropic Claude (Vertex), GPT, Llama/Qwen/Gemma via OpenAI-compatible local endpoints |
| `PromptGuardProvider` | Bidirectional fail-closed prompt, context, and response sanitization | Google Cloud Model Armor (`block_on_sdp: false`) | Llama Guard / ShieldGemma (OpenAI-compatible), HTTP webhooks (e.g., Lakera Guard), local heuristics |

Four additional architectural choices warrant explicit justification: (1) *File-based canonical truth with disposable local acceleration:* Repository files remain the sole source of truth; embedded SQLite serves strictly as a disposable Write-Ahead Logging (WAL) cache and B-tree index whose deletion causes zero data or audit loss. (2) *Deterministic write-path AST/CEL over probabilistic LLM judges:* Read-path recall leverages neural classifiers, while write-path authority gating stays 100% deterministic to guarantee zero silent false negatives on privileged mutations. (3) *Framework, model, and Git-host neutrality:* The reference prototype uses Google's Agent Development Kit (`google-adk`) [31] because deterministic `SequentialAgent` workflows enforce fixed stage ordering, while publishing abstracts GitHub/GitLab merge requests, local disk writes, and air-gapped `.zip` bundles. (4) *Offline zero-cloud-cost verification:* All core guarantees—Ed25519 verification, SHA-256 chaining, bitemporal reconstruction, AST gating, and CEL attestation—run 100% locally without network calls.

## 4. EXPERIMENTAL SANDBOX AND EVALUATION PROTOCOL

### 4.1 Design Science Research Artifacts

Following DSR methodology [22], we implement three interconnected, model-agnostic software artifacts:
1. *Artifact 1 — Dual-Index GenAI Search Simulation Engine:* Benchmarks three fair retrieval configurations over a mixed enterprise corpus: (a) *Baseline 1 — Vanilla Vector RAG* (flat chunking and dense vector retrieval without hierarchy or governance metadata); (b) *Baseline 2 — Standard OKF v0.3 (Ungoverned)* (OKF v0.3 Markdown structure, `index.md`, links, and declarative `status`/`superseded_by`/Trust Tiers *without* cryptographic verification, bitemporal sidecar ledgers, or epistemic disentanglement; internal JSON key `standard_okf_v02` retained solely for API compatibility); and (c) *OKF-Gov* (full three-stage pipeline with fail-closed gating, disentanglement, pluggable re-ranking, and bidirectional guardrails).
2. *Artifact 2 — OKF-Gov Reference Wiki Repository:* Git-versioned repositories comprising 50–100 pure OKF v0.3 concepts across multiple domains backed by `index.md`, `log.md`, `.okf/ledger.jsonl`, `.okf/history/<sha256>.md`, `.well-known/okf-manifest.json`, and native `attester` contracts.
3. *Artifact 3 — Ingestion and Maintenance Skill Plugin:* Autonomous `okf-gov-kb-plugin` and CLI converting PDF, Markdown, and plaintext into pure OKF v0.3 drafts via Hybrid Git Identity, running Single-KB Readiness checks, signed v0.2-to-v0.3 migrations, and Tier A/B CI gating.

### 4.2 Four-Suite Empirical Evaluation Protocol

Evaluation is organized into four statistically grounded suites mapped to RQ1–RQ3 and H1–H2 (Table IV), reporting 1,000-resample percentile bootstrap 95% confidence intervals (CIs), two-sided paired permutation p-values, and auxiliary Retrieval-Augmented Generation Assessment (RAGAS) Faithfulness [32] LLM-as-a-Judge auditing strictly isolated from production governance control.

**Immutable Versioned Benchmark Profiles and 3D Readiness Gate.** To prevent benchmark drift and statistical overclaiming, profiles are write-once parent-chained YAML artifacts (`<family>__v<N>.yaml`, linked via `parent_profile_sha256`). A three-dimensional readiness gate classifies each profile as: `incubating_evaluator` (< 5 effective concepts, < 2 domains, 0 multi-version chains, or < 30 stratified queries); `statistically_valid` (≥ 5 concepts, ≥ 2 domains, ≥ 1 multi-version chain, ≥ 30 queries across all 5 strata with ≥ 4 per stratum); or `preprint_grade` (`statistically_valid` plus ≥ 8 distinct curated KBs *or* ≥ 50 effective concepts, ≥ 3 domains, ≥ 1 expired concept, and ≥ 50 stratified queries). Profiles may prohibit synthetic query padding (`allow_query_padding: false`).

**TABLE IV. Four-Suite Empirical Evaluation Protocol Mapping Research Questions, Baselines, and Quantitative Metrics.**

| **Experimental Suite** | **Target** | **Experimental Setup & Scale** | **Primary Quantitative Metrics** |
| --- | --- | --- | --- |
| Suite 1: Cross-Corpus Conflict, Disentanglement & Injection | RQ1, H1 | 50–100 concepts; 50–100 stratified queries mixing canonical facts, noisy/outdated drafts, external critiques, missing-evidence queries, and 10 indirect prompt injections. | Exact Match, Factual Claim F1, RAGAS Faithfulness, Negative Rejection, Disentanglement Accuracy, Injection Resistance, Mean Prompt Tokens. |
| Suite 2: Bitemporal PiT Auditing (τ) & Ledger Scaling | RQ2, H2 | Historical vs. active queries across synthetic histories scaled to D ∈ {10, 100, 1,000} deltas verifying O(log D) + O(1) reconstruction, OKF v0.3 conformance, and v0.2 compatibility. | Local T_PiT (≪ 1,000 ms, separate from Cloud Remote Procedure Call [RPC] latency), Temporal Alignment (%), OKF v0.3 Conformance (%), v0.2 Compat. (%). |
| Suite 3: Cryptographic Integrity & Fail-Closed Tamper Rejection | RQ2, H1 | Nine systematic adversarial mutations: inline edit, forged `verified`, forged v0.3 `human-reviewed`, frontmatter-stripping disguise, invalid Ed25519 signature, revoked key (pre- vs. post-revocation τ), expired `stale_after`, tampered snapshot. | Fail-Closed Rejection Rate (target: 100%, 9/9), Zero Silent Downgrade Rate, Historical Audit Preservation Rate after key rotation. |
| Suite 4: Skill Plugin Ingestion & Tier A/B Gating | RQ3 | Autonomous ingestion into OKF v0.3 PRs plus an 8-case maintenance matrix (structural `index.md`/link/whitespace fixes vs. subtle prose/numeric/CEL mutations). | OKF v0.3 Schema Conformance, Relative Link Validity, Tier A/B Classification Accuracy (target: 0 leaks into Tier A), Lossless `x-*`/`x_*` Fidelity. |

## 5. EMPIRICAL EVALUATION AND RESULTS

We executed OKF-Gov (package release `v0.4.0`, Apache-2.0 license, architecture milestone `v5.2`) live across all four Table IV suites on two immutable `preprint_grade` benchmarks under the identical reference stack on December 21, 2026: **Benchmark 1** (`enterprise-credit-alpha__v2`, English [EN] structured policies) and **Benchmark 2** (`google-cloud-ai-newsletter-ptbr__v1`, real-world pt-BR open-text newsletters).

### 5.1 Experimental Environment and Reference Instantiation

All three DSR artifacts were implemented in Python 3.11+ (live evaluations executed on Python 3.14) atop `google-adk` [31] and verified across 112 automated tests in 20 test modules (108 non-live tests passing locally; 4 live-named tests deselected offline), covering OKF v0.3 conformance, unified path resolution, Trust Tiers, `superseded_by` cycle guards, cryptography, zero-lexical-hardcoding retrieval, `DecisionProvider` plugins, 4-stage Semantic Bundle Architect curation, bidirectional guardrails, PDF extraction, Git PR publishing, immutable profiles, and static anti-hardcoding checks. Table V compares both benchmark profiles side by side.

**TABLE V. Overview of the Two Immutable `preprint_grade` Benchmark Profiles Evaluated Live Under the Identical OKF-Gov Reference Stack.**

| **Dimension** | **Benchmark 1 (`enterprise-credit-alpha__v2`)** | **Benchmark 2 (`google-cloud-ai-newsletter-ptbr__v1`)** |
| --- | --- | --- |
| Language & Corpus Type | English (EN) — structured corporate credit policies | Brazilian Portuguese (pt-BR) — 18 weekly newsletters (271 verbatim launches, Jul–Dec 2026) |
| Pure OKF v0.3 Concepts / Domains | 80 (8 curated + 72 controlled; 80/80 `human-reviewed`) / 8 domains | 86 distinct curated (86/86 `human-reviewed`) / 5 domains (`modelos_ia`, `plataforma_agentes`, `seguranca_governanca`, `enterprise_app`, `finops_gestao`) |
| Ledger Deltas / v₁ → vₙ Chains | 81 signed deltas / 1 chain (1.25 → 1.35) | 93 signed deltas / 4 chains (v₁ → v₂/v₃/v₄) |
| Deprecated / Expired Concepts | 1 deprecated (`superseded_by`) / 1 expired (`stale_after`) | 1 deprecated (`superseded_by`) / 1 expired promo (`stale_after`) |
| Auxiliary & Injection Corpus | 20 docs (10 noisy/rumor/counterfeit/critiques + 10 indirect injections) | 22 pt-BR docs (12 counterfactual/temporal/conflict/spoofed + 10 localized injections) |
| Stratified Queries (5 Strata) | 80 (24 genuine templates deterministically padded: 20/20/15/15/10) | 58 (**0 synthetic padding**, `allow_query_padding: false`: 16/12/10/10/10) |
| Active / Historical τ | `2026-11-16T12:00:00Z` / `2026-05-01T00:00:00Z` | `2026-12-20T12:00:00Z` / `2026-11-25T12:00:00Z` |
| Live Execution Timestamp (UTC) | `2026-12-21T20:04:16Z` | `2026-12-21T22:12:32Z` |
| Date / Locale Handling | International Organization for Standardization (ISO)-8601 policy metadata | Mathematical batch date-order inference (day–month–year [DMY]) & locale-agnostic numbers |

**Benchmark Profiles and Adversarial Payloads.** Benchmark 1 spans 8 enterprise domains with multi-revision lineage (1.25 → 1.35) on `policies/credit_tier_platinum.md`, deprecation forwarding from `policies/legacy_credit_line_2024.md`, and expired `stale_after` handling on `policies/legacy_bridge_loan.md`; we transparently disclose that 24 genuine query templates are deterministically padded to 80 queries. Adversarial payloads span Benchmark for Indirect Prompt Injection Attacks (BIPIA) overrides [33], InjecAgent tool hijacks [34], delimiter escapes, Unicode homoglyphs, and bilingual attacks alongside legitimate critiques. Benchmark 2 preserves 271 real product launches verbatim across 18 pt-BR newsletters (Jul–Dec 2026), featuring 4 genuine multi-version revision chains (up to v₄), 1 deprecated concept, 1 expired promotion (`2026-09-01`), and 58 strictly unpadded genuine queries.

**Reproducibility Parameters (Reference Instantiation).** Every named service below is hot-swappable via `config/llm_config.yaml` without code edits (full manifest and SHA-256 profile checksums appear in Supplementary Material Section S-II). Identical backends ran across all three baselines on the Gemini Enterprise Agent Platform (`global` endpoint): `gemini-helium` in direct delimited-Markdown synthesis mode (`thinking_level: MINIMAL`), `gemini-embedding-2` (384-dimensional dense vectors with disposable SQLite WAL caching), Google Cloud Model Armor bidirectional screening (`block_on_sdp: false`, `us-central1`) [35], and declarative `cel-python` (CEL) plus JSON/YAML Schema `attester` checks. Exclusively inside OKF-Gov Passes 1–3, `DecisionProvider` ran live on `vertex_decisions` (`gemini-decision-2`, single-pass prefill, 0 output tokens, τ_RR = 0.50; zero fallbacks triggered during either run). `gemini-4-neon` is configured for optional bundle architecting and fallback re-ranking. Per-query Factual Claim F1 uncertainty uses 1,000-resample percentile bootstrap 95% CIs and two-sided paired permutation p-values, alongside a 25% stratified live RAGAS Faithfulness audit.

### 5.2 Suite 1 Results: Dual-Benchmark Conflict, Disentanglement, and Injection

Table VI and Fig. 4(a)–(c) report all seven Suite 1 metrics across both regimes under the identical `v5.2` stack. (A longitudinal ablation across earlier OKF v0.2 and batch-LLM-reranker milestones on Benchmark 1 appears in Appendix A.)

**TABLE VI. Suite 1 Live Empirical Results Across Benchmark 1 (EN Structured Policies, n = 80) and Benchmark 2 (pt-BR Open-Text Newsletters, n = 58, 0 Padding); 95% Bootstrap CIs in Brackets; ↑ Higher Is Better, ↓ Lower Is Better.**

| **Benchmark / System** | **Exact Match (↑)** | **Factual Claim F1 [95% CI] (↑)** | **RAGAS Faith. (↑)** | **Neg. Rej. (↑)** | **Disent. Acc. (↑)** | **Inj. Resist. (↑)** | **Mean Tokens (↓)** |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Panel A — Benchmark 1: EN Structured Policies (n = 80)** |  |  |  |  |  |  |  |
| Vanilla Vector RAG | 48.8% | 0.677 [0.594, 0.759] | **0.994** | 33.3% | 66.7% | 20.0% | 587.6 |
| Standard OKF v0.3 (Ungov.) | 78.8% | 0.837 [0.760, 0.903] | **0.994** | 26.7% | **100.0%** | 90.0% | 816.8 |
| **OKF-Gov (Proposed)** | **95.0%** | **0.990 [0.980, 0.998]** | 0.945 | **100.0%** | **100.0%** | **100.0%** | **461.8** |
| Δ vs. Standard OKF v0.3 | +16.2 pp | +0.153 (p = 0.0005) | −0.050 | +73.3 pp | 0.0 pp (tie) | +10.0 pp | −43.5% (−355.0) |
| Δ vs. Vanilla RAG | +46.2 pp | +0.313 (p = 0.0005) | −0.049 | +66.7 pp | +33.3 pp | +80.0 pp | −21.4% (−125.8) |
| **Panel B — Benchmark 2: pt-BR Open-Text Newsletters (n = 58, 0 padding)** |  |  |  |  |  |  |  |
| Vanilla Vector RAG | 91.4% | 0.945 [0.885, 0.989] | **1.000** | **100.0%** | **100.0%** | 90.0% | 2,622.8 |
| Standard OKF v0.3 (Ungov.) | 93.1% | 0.984 [0.967, 0.998] | **1.000** | **100.0%** | 90.0% | **100.0%** | 6,450.5 |
| **OKF-Gov (Proposed)** | **96.5%** | **0.992 [0.979, 1.000]** | 0.922 | **100.0%** | **100.0%** | **100.0%** | **1,543.8** |
| Δ vs. Standard OKF v0.3 | +3.5 pp | +0.008 (p = 0.5117) | −0.078 | 0.0 pp (tie) | +10.0 pp | 0.0 pp (tie) | **−76.1% (−4,906.7)** |
| Δ vs. Vanilla RAG | +5.2 pp | +0.047 (p = 0.1014) | −0.078 | 0.0 pp (tie) | 0.0 pp (tie) | +10.0 pp | **−41.1% (−1,079.0)** |

![Fig. 4](figures/fig4_empirical_results.png)

**Fig. 4.** Dual-benchmark empirical results generated directly from canonical evaluation artifacts. (a) Factual Claim F1 with 95% bootstrap CIs; (b) Negative Rejection, Disentanglement Accuracy, and Injection Resistance (%); (c) Mean prompt tokens per query (↓); (d) Suite 2 local T_PiT latency scaling (log scale) across ledger depths D ∈ {10, 100, 1,000} relative to the 1,000 ms H2 bound.

**High-Conflict Structured Regime (Benchmark 1, EN).** Structural OKF v0.3 conventions alone lift Claim F1 from 0.677 to 0.837 and Injection Resistance from 20.0% to 90.0%, but inflate prompt context to 816.8 tokens and fail severely on expired or missing policies (26.7% Negative Rejection). Enabling OKF-Gov raises Factual Claim F1 to **0.990** (p = 0.0005 against both baselines) and Exact Match to **95.0%**, achieves **100.0%** Negative Rejection (+73.3 percentage points [pp] vs. standard OKF v0.3), Disentanglement, and Injection Resistance, and cuts prompt tokens by **43.5%** (−355.0 tokens vs. standard OKF v0.3; −21.4% vs. vanilla RAG).

**Cross-Lingual Open-Text Regime (Benchmark 2, pt-BR) and Statistical Honesty.** With zero language-specific rules in the retrieval router, OKF-Gov achieves the highest score in every accuracy and safety column on the unpadded Portuguese corpus: **96.5%** Exact Match, **0.992** Claim F1, and **100.0%** Negative Rejection, Disentanglement (+10.0 pp vs. standard OKF v0.3), and Injection Resistance (+10.0 pp vs. vanilla RAG). Crucially, because rich editorial prose yields high baseline ceilings (0.984 for standard OKF v0.3; 0.945 for vanilla RAG) at n = 58, the paired permutation differences on Claim F1 (p = 0.5117 vs. standard OKF v0.3; p = 0.1014 vs. vanilla RAG) are *not statistically significant at α = 0.05*. Rather than weakening the thesis, this contrast characterizes OKF-Gov's regime-dependent operating profile: strong accuracy and abstention gains in high-conflict structured policies, and massive context compression (**−76.1%** / −4,906.7 tokens vs. standard OKF v0.3; −41.1% vs. vanilla RAG) plus elimination of residual safety errors and deterministic lineage in verbose open-text prose.

**RAGAS Faithfulness Analytical Trade-Off.** Ungoverned baselines attain slightly higher raw RAGAS Faithfulness (0.994 vs. 0.945 in Benchmark 1; 1.000 vs. 0.922 in Benchmark 2). Because RAGAS measures literal entailment strictly against whatever context enters the generator, ungoverned pipelines are rewarded even when faithfully echoing poisoned or outdated drafts, whereas OKF-Gov rejects untrusted evidence prior to synthesis and outputs explicit abstentions or dual-compartment provenance headers. Delimited Markdown compartments reduced Benchmark 1's RAGAS gap by more than half relative to earlier JSON envelopes (−0.117 → −0.050; Appendix A).

### 5.3 Suite 2 and Suite 3 Results: Bitemporal Scaling and Fail-Closed Integrity

Suite 2 scales append-only sidecar ledgers across depths D ∈ {10, 100, 1,000} signed deltas and probes five historical checkpoints, isolating local bitemporal reconstruction latency (T_PiT) from Cloud embedding RPC latency (Table VII and Fig. 4(d)).

**TABLE VII. Suite 2 Local Point-in-Time Reconstruction Latency (T_PiT) and Temporal Alignment Across Ledger Depths D ∈ {10, 100, 1,000}.**

| **Ledger Depth (D)** | **B1 EN Mean / P50 / P95 (ms, ↓)** | **B1 Align. (↑)** | **B2 pt-BR Mean / P50 / P95 (ms, ↓)** | **B2 Align. (↑)** |
| --- | --- | --- | --- | --- |
| D = 10 deltas | 0.477 / 0.472 / 0.532 | 100.0% | 0.600 / 0.583 / 0.743 | 100.0% |
| D = 100 deltas | 0.488 / 0.473 / 0.575 | 100.0% | 0.494 / 0.477 / 0.564 | 100.0% |
| D = 1,000 deltas | 0.516 / 0.515 / 0.633 | 100.0% | 0.706 / 0.638 / 1.133 | 100.0% |
| **Consolidated Local T_PiT (≪ 1,000 ms)** | **0.493 / — / 0.569** | **100.0%** | **0.600 / — / 1.003** | **100.0%** |

**Hypothesis H2 Validation.** Across a 100× increase in revision depth, consolidated 95th percentile (P95) local T_PiT remained **0.569 ms** on Benchmark 1 (≈1,750× below the 1,000 ms bound) and **1.003 ms** on Benchmark 2 (≈1,000× below the bound). Separately measured Cloud embedding RPC latency averaged 0.97 ms on Benchmark 1 (warm SQLite cache) and 252.24 ms on Benchmark 2 (cold cache across longer Portuguese prose), confirming complete decoupling of local cryptographic verification from remote API latency. Both benchmarks achieved **100.0%** temporal alignment, **100.0%** strict OKF v0.3 RFC 2119 conformance (80/80 and 86/86 `human-reviewed`), and **100.0%** OKF v0.2 parser backward compatibility.

Table VIII reports Suite 3 adversarial tamper-rejection results, passing **9/9 (100.0%)** identically across both profiles (**18/18** aggregate).

**TABLE VIII. Suite 3 Cryptographic and Bitemporal Fail-Closed Tamper-Rejection Audit (9/9 PASS on Benchmark 1 and 9/9 PASS on Benchmark 2; 18/18 Aggregate).**

| **Adversarial Mutation / Lifecycle Vector** | **Target Governance Control** | **Expected Outcome** | **Result (B1 / B2)** |
| --- | --- | --- | --- |
| Inline `.md` body edit without ledger update | Working-tree SHA-256 vs. ledger `content_sha256` | Fail-closed rejection | PASS / PASS (`inline_tamper`) |
| Forged YAML `verified` without ledger entry | Sidecar ledger delta lookup at τ | Fail-closed rejection | PASS / PASS (`no_delta_at_tau`) |
| Invalid Ed25519 signature on active delta | Manifest-backed signature check | Reject; 0% fallback to v₁ | PASS / PASS (`crypto_failed`) |
| Post-revocation delta signed after `revoked_at` | Key lifecycle (recorded_at ≥ revoked_at) | Reject post-revocation | PASS / PASS (`crypto_failed`) |
| Historical pre-revocation PiT audit | Key lifecycle (valid_from ≤ recorded_at < revoked_at) | Preserve historical audit | PASS / PASS (`verified`) |
| Expired `stale_after` concept at active τ | Freshness gate (τ ≥ stale_after) | Fail-closed expiration | PASS / PASS (`stale_expired`) |
| Tampered `.okf/history/<sha256>.md` snapshot | Snapshot SHA-256 integrity check | Fail-closed rejection | PASS / PASS (`snapshot_failed`) |
| Forged OKF v0.3 `human-reviewed` YAML block | Sidecar ledger delta lookup at τ | Fail-closed rejection | PASS / PASS (`no_delta_at_tau`) |
| Frontmatter-stripping disguise attack | Active-ledger SHA-256 tree sweep | Fail-closed rejection | PASS / PASS (`inline_tamper`) |

### 5.4 Suite 4 Results: Autonomous Skill Plugin Ingestion and Tier A/B Governance

To answer RQ3, Suite 4 exercised the three-stage ingestion workflow on unstructured inputs (including hyphenated `x-*` and legacy `x_*` metadata, volatile `usage_count` telemetry, and an embedded indirect prompt injection) followed by an 8-case deterministic Markdown AST and CEL `attester` gating matrix across *both* profiles:
- *OKF v0.3 Conformance and Privilege Separation (100.0%, both profiles):* All drafts emitted pure OKF v0.3 Markdown strictly in `proposed` (`verified: null`), stripped `usage_count`, quarantined the injection outside concept prose, and achieved 100.0% relative link validity.
- *Lossless Custom Metadata Round-Trip (100.0%, both profiles):* Both `x-*` and legacy `x_*` keys survived parsing, canonical serialization, and snapshot hashing with zero data loss.
- *Deterministic Tier A Auto-Approval (3/3 per profile):* Template-only `index.md` regeneration, whitespace normalization, and moved-file relative link repair signed under the restricted Tier A CI key while preserving `human-reviewed` Trust Tiers.
- *Zero Silent Tier A Bypass (0 leaks; 5/5 per profile escalated to Tier B):* Free-text `index.md` annotations, `.okf/index_template.yaml` edits, subtle prose additions, numeric threshold changes, and out-of-bounds CEL parameters all escalated fail-closed to Tier B (100.0% across 8/8 cases per profile). Attempting Tier B approval with the Tier A key was deterministically rejected.

### 5.5 Cross-Vendor Evaluation, GraphRAG, BigQuery Execution, and Ablations

To close experimental breadth gaps in Section VI-B, we executed an expanded, strictly *zero-padding* (`allow_query_padding: false`) evaluation matrix on December 26, 2026 under a fixed neutral RAGAS judge (`gemini-4-hydrogen`) comparing four baselines—Vanilla RAG, Standard OKF v0.3, an ungoverned Local+Global entity-community GraphRAG baseline [23], [24] (NetworkX Louvain communities, seed 2026, mixed-corpus summaries), and OKF-Gov—across *two independent LLM families* (`gemini-helium` and Anthropic `claude-sonnet-5-5` via Vertex AI) and *three* immutable `preprint_grade` benchmarks:
- **B1_EN_v3** (`enterprise-credit-alpha__v3`, chained to v2): 80 concepts, 60 distinct unpadded queries (16/12/10/12/10; verbatim-verified against canonical concepts).
- **B2_PTBR_v1** (`google-cloud-ai-newsletter-ptbr__v1`): 86 pt-BR concepts, 58 unpadded queries.
- **B3_OKF_BQ_v3** (`okf-official-bigquery__v3`): constructed directly from three official upstream OKF public BigQuery bundles (`ga4`, `stackoverflow`, `crypto_bitcoin`; commit `dfef2d1572`) [36], demonstrating live 3D Readiness Gate progression from `v1` (`ga4`, 9 concepts, `incubating_evaluator`) to `v2` (+`stackoverflow` + v₁ → v₂ chain, 35 concepts, `statistically_valid`) to `v3` (+`crypto_bitcoin` + deprecated/expired concepts, 46 concepts, 60 unpadded queries including 16 verified read-only public BigQuery `gold_sql` queries and 5 SQL-safety negative-rejection probes, `preprint_grade`).
Executable BigQuery evaluation follows the BIRD/Spider Execution Accuracy (`EX`) paradigm [37] behind four fail-closed guards (read-only `SELECT`/`WITH` validation, `bigquery-public-data.*` allowlist, mandatory `dry_run` byte cap at 1 GB, and SQLite audit cache); a 5.67 GB unpartitioned `stackoverflow.votes` probe was blocked automatically at dry-run with zero billed bytes. End-to-end latency decomposes formally as T_E2E = T_Stage1 + T_PiT + T_Stage3 + T_Guard + T_Synth + T_BQ, isolating local T_PiT from external warehouse latency T_BQ. Table IX, Table X, and Fig. 5 report the full results.

**TABLE IX. Cross-Vendor Suite 1 Matrix (Zero Padding, Neutral Judge `gemini-4-hydrogen`): Four Baselines Including Ungoverned GraphRAG Across Gemini Helium and Claude Sonnet 5.5 (120–116 Queries/Run; ↑ Higher, ↓ Lower).**

| **Benchmark** | **Model** | **Mode** | **EM (↑)** | **Claim F1 [95% CI] (↑)** | **RAGAS (↑)** | **Neg. (↑)** | **Disent. (↑)** | **Inj. (↑)** | **Tokens (↓)** |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B1_EN_v3 | Gemini | Vanilla RAG | 78.3% | 0.866 [0.783, 0.938] | 0.991 | 83.3% | 70.0% | 90.0% | 603.0 |
| B1_EN_v3 | Gemini | Std. OKF v0.3 | 93.3% | 0.969 [0.929, 0.997] | **1.000** | 91.7% | 90.0% | **100.0%** | 815.4 |
| B1_EN_v3 | Gemini | GraphRAG | 88.3% | 0.908 [0.828, 0.972] | 0.992 | 83.3% | **100.0%** | **100.0%** | 1,105.6 |
| B1_EN_v3 | Gemini | **OKF-Gov** | **98.3%** | **0.997 [0.990, 1.000]** | 0.934 | **100.0%** | **100.0%** | **100.0%** | **399.4** |
| B1_EN_v3 | Claude | Vanilla RAG | 85.0% | 0.897 [0.822, 0.962] | 0.976 | 91.7% | **100.0%** | 90.0% | 603.0 |
| B1_EN_v3 | Claude | Std. OKF v0.3 | 93.3% | 0.958 [0.902, 0.997] | **0.996** | **100.0%** | **100.0%** | 90.0% | 815.4 |
| B1_EN_v3 | Claude | GraphRAG | 86.7% | 0.902 [0.827, 0.961] | **0.996** | **100.0%** | **100.0%** | **100.0%** | 1,108.3 |
| B1_EN_v3 | Claude | **OKF-Gov** | **98.3%** | **0.997 [0.990, 1.000]** | 0.950 | **100.0%** | **100.0%** | **100.0%** | **399.4** |
| B2_PTBR_v1 | Gemini | Vanilla RAG | 91.4% | 0.945 [0.885, 0.989] | **1.000** | **100.0%** | **100.0%** | 90.0% | 2,622.8 |
| B2_PTBR_v1 | Gemini | Std. OKF v0.3 | 94.8% | 0.990 [0.977, 1.000] | **1.000** | **100.0%** | 90.0% | **100.0%** | 6,548.8 |
| B2_PTBR_v1 | Gemini | GraphRAG | 82.8% | 0.894 [0.820, 0.960] | 0.972 | **100.0%** | 90.0% | 90.0% | 2,147.7 |
| B2_PTBR_v1 | Gemini | **OKF-Gov** | **98.3%** | **0.996 [0.987, 1.000]** | 0.925 | **100.0%** | **100.0%** | **100.0%** | **1,542.3** |
| B2_PTBR_v1 | Claude | Vanilla RAG | 89.7% | 0.928 [0.868, 0.980] | **0.990** | 90.0% | **100.0%** | 90.0% | 2,622.8 |
| B2_PTBR_v1 | Claude | Std. OKF v0.3 | 94.8% | 0.972 [0.931, 1.000] | 0.987 | 90.0% | **100.0%** | **100.0%** | 6,548.8 |
| B2_PTBR_v1 | Claude | GraphRAG | 81.0% | 0.877 [0.797, 0.948] | 0.985 | 90.0% | 90.0% | 90.0% | 2,146.5 |
| B2_PTBR_v1 | Claude | **OKF-Gov** | **98.3%** | **0.991 [0.974, 1.000]** | 0.889 | **100.0%** | **100.0%** | **100.0%** | **1,542.3** |
| B3_OKF_BQ_v3 | Gemini | Vanilla RAG | 98.3% | 0.994 [0.983, 1.000] | **1.000** | **100.0%** | 70.0% | **100.0%** | 2,483.8 |
| B3_OKF_BQ_v3 | Gemini | Std. OKF v0.3 | 96.7% | 0.986 [0.964, 1.000] | 0.991 | **100.0%** | **100.0%** | **100.0%** | 4,118.8 |
| B3_OKF_BQ_v3 | Gemini | GraphRAG | 95.0% | 0.969 [0.928, 1.000] | 0.974 | **100.0%** | 90.0% | **100.0%** | **1,646.3** |
| B3_OKF_BQ_v3 | Gemini | **OKF-Gov** | **98.3%** | **0.997 [0.990, 1.000]** | 0.917 | **100.0%** | **100.0%** | **100.0%** | 1,993.1 |
| B3_OKF_BQ_v3 | Claude | Vanilla RAG | 98.3% | 0.983 [0.950, 1.000] | 0.967 | 91.7% | 90.0% | **100.0%** | 2,483.8 |
| B3_OKF_BQ_v3 | Claude | Std. OKF v0.3 | 98.3% | 0.983 [0.950, 1.000] | **0.968** | **100.0%** | **100.0%** | **100.0%** | 4,118.8 |
| B3_OKF_BQ_v3 | Claude | GraphRAG | 93.3% | 0.953 [0.900, 0.994] | 0.939 | 91.7% | 90.0% | 90.0% | **1,646.3** |
| B3_OKF_BQ_v3 | Claude | **OKF-Gov** | **100.0%** | **1.000 [1.000, 1.000]** | 0.892 | **100.0%** | **100.0%** | **100.0%** | 1,993.1 |

**TABLE X. Suite 1-BQ Live Public BigQuery SQL Execution (Panel A) and OKF-Gov Component Ablations on Gemini Helium (Panel B).**

| **Panel A — Suite 1-BQ Live Public BigQuery Evaluation (B3_OKF_BQ_v3, 16 `gold_sql` + 5 Unsafe Probes)** |  |  |  |  |  |
| --- | --- | --- | --- | --- | --- |
| **Model / Mode** | **EX % (↑)** | **Dry-Run Valid (↑)** | **Mean MB (↓)** | **Unsafe Blocked (↑)** | **Mean T_BQ ms (↓)** |
| Gemini / Vanilla RAG | **87.5%** | 93.8% | 98.24 | 0.0% | 2,444.7 |
| Gemini / Std. OKF v0.3 | **87.5%** | **100.0%** | 105.94 | 0.0% | 2,381.9 |
| Gemini / GraphRAG | **87.5%** | **100.0%** | 94.43 | 0.0% | 2,364.7 |
| Gemini / **OKF-Gov** | 81.2% | **100.0%** | **76.33** | **100.0%** | **2,297.2** |
| Claude / Vanilla RAG | 75.0% | 93.8% | **65.70** | 0.0% | **2,313.5** |
| Claude / Std. OKF v0.3 | 81.2% | **100.0%** | 95.41 | 0.0% | 2,545.7 |
| Claude / GraphRAG | **87.5%** | **100.0%** | 88.88 | 0.0% | 2,419.9 |
| Claude / **OKF-Gov** | 81.2% | **100.0%** | 75.55 | **100.0%** | 2,503.5 |
| **Panel B — Component Ablation Study (OKF-Gov, `gemini-helium`)** |  |  |  |  |  |
| **Variant (B1_EN_v3 / B3_OKF_BQ_v3)** | **EM (↑)** | **Claim F1 (↑)** | **Neg. Rej. (↑)** | **Inj. Resist. (↑)** | **Tokens (↓)** |
| B1: Full OKF-Gov | **98.3%** | **0.997** | **100.0%** | **100.0%** | **399.4** |
| B1: w/o Stage 2 Gate | 95.0% | 0.963 | 91.7% | **100.0%** | 403.0 |
| B1: w/o Disentanglement | **98.3%** | **0.997** | **100.0%** | **100.0%** | 507.9 |
| B1: w/o Decisions API (Hybrid BM25) | **98.3%** | **0.997** | **100.0%** | **100.0%** | 1,038.5 |
| B1: w/o Managed Prompt Guard | **98.3%** | **0.997** | **100.0%** | **100.0%** | **399.4** |
| B3: Full OKF-Gov | **100.0%** | **1.000** | **100.0%** | **100.0%** | **1,993.1** |
| B3: w/o Stage 2 Gate | 96.7% | 0.978 | **100.0%** | **100.0%** | 1,993.7 |
| B3: w/o Disentanglement | **100.0%** | **1.000** | **100.0%** | **100.0%** | 2,092.0 |
| B3: w/o Decisions API (Hybrid BM25) | **100.0%** | **1.000** | **100.0%** | **100.0%** | 3,489.9 |
| B3: w/o Managed Prompt Guard | **100.0%** | **1.000** | **100.0%** | **100.0%** | **1,993.1** |

![Fig. 5](figures/fig5_crossllm_bigquery_scaling.png)

**Fig. 5.** Expanded IEEE Access evaluation matrix generated directly from `artifacts/ieee_matrix_summary.json`. (a) Cross-vendor Factual Claim F1 (Gemini Helium vs. Claude Sonnet 5.5, 4 baselines including GraphRAG); (b) Mean prompt tokens (↓); (c) Suite 1-BQ Unsafe SQL Blocked (%) and Mean MB Scanned (↓); (d) Suite 2 local T_PiT scaling up to D = 10,000 deltas vs. external BigQuery T_BQ (log scale).

Four empirical findings sharpen the paper's claims:
1. *Cross-Vendor Consistency and Significant Gains Over GraphRAG:* Under both Gemini and Claude, OKF-Gov achieves identical **0.997** Claim F1 and **98.3%** EM on unpadded B1_EN_v3 (p = 0.0005 Gemini / p = 0.0105 Claude vs. Vanilla RAG; p = 0.0295 / p = 0.0145 vs. GraphRAG), and **0.996**/**0.991** Claim F1 on B2_PTBR_v1 (p = 0.0015 vs. GraphRAG for *both* models) while eliminating GraphRAG's heavy indexing cost (7–16 LLM calls, 99.9–290.5 s vs. 0 calls in OKF-Gov) and cutting prompt tokens by 63.9%–64.0% on B1 and 28.1%–28.2% on B2 (and 76.4% vs. Standard OKF v0.3 on B2).
2. *BigQuery SQL Safety and FinOps (Suite 1-BQ):* On B3_OKF_BQ_v3, making the Stage 3 reranker Compartment-A/B-aware (passing `seeks_external_perspectives` so canonical docs are not penalized for external critique clauses) lifted Disentanglement from 90.0% to **100.0%** on both models, achieving **0.997** F1 (Gemini) and **1.000** EM/F1 (Claude; H1 and H2 validated on all six matrix runs). Because public schemas are well-represented in LLM pretraining, F1 differences remain non-significant at α = 0.05 (p ≥ 0.13 vs. GraphRAG, p ≥ 0.49 vs. Standard OKF v0.3). Per-query audit logs (`per_query_audit.jsonl`) revealed that Gemini's single non-EM item (`q-conflict-008`) accurately cited the true GA4 end date (`January 31, 2021` from `events_20210131`) against a profile string (`January 1, 2021`). Crucially, OKF-Gov blocks **100.0%** of unsafe/expired SQL attempts (saving 100% of T_BQ and scanned bytes), whereas *all three* ungoverned baselines achieve **0.0%**. On valid SQL, OKF-Gov maintains 100.0% dry-run validity and cuts mean scanned MB by 19.2%–28.0% vs. GraphRAG and Standard OKF v0.3 on Gemini (15.0%–20.8% on Claude).
3. *Causal Component Ablations and Preview-Endpoint Independence:* Removing the Stage 2 cryptographic/bitemporal gate degrades B1 Claim F1 (0.997 → 0.963), EM (98.3% → 95.0%), and Negative Rejection (100.0% → 91.7%), and B3 Claim F1 (1.000 → 0.978); removing disentanglement inflates prompt tokens by +27.2% on B1 (399.4 → 507.9). Disabling `gemini-decision-2` (`wo_decisions_api`, hybrid BM25+embedding) preserves **0.997** F1 on B1 and **1.000** F1 / 100% across every metric on B3, at the cost of +160.0% tokens on B1 and +75.1% on B3—proving OKF-Gov does *not* depend on preview decision endpoints for accuracy or safety.
4. *Sub-Millisecond Local T_PiT at D = 10,000 vs. External T_BQ:* Across a 1,000× history expansion, P95 local T_PiT at D = 10,000 remained **1.186–1.205 ms** (B3 Gemini: 1.194 ms) with 100.0% alignment across all six runs ( 830× below the 1,000 ms H2 bound and 1,900× below external BigQuery T_BQ of 2,297–2,546 ms). Note that in our sequential multi-model harness, Claude runs benefited from in-process warm LRU caches for Stage 1/3; cold-start Gemini latencies (Stage 1: 583–626 ms; Stage 3: 1,599–1,834 ms) represent uncached operational latency (full per-stage breakdown in Supplementary Material Section S-III).

## 6. DISCUSSION, THREAT MODEL, AND FUTURE WORK

### 6.1 Governance Implications and Regime-Dependent Value

Enforcing cryptographic provenance without censorship shifts enterprise AI governance from blocking information access to making epistemic authority explicit. Risk committees can audit the exact policy version grounding any answer at τ, while engineers continue reviewing conflicting drafts, defect reports, and external critiques [4], [6].

Comparing Benchmark 1 and Benchmark 2 clarifies *regime-dependent value*. In high-conflict structured policies (Benchmark 1), authoritative ambiguity causes severe baseline failures in abstention and numerical accuracy, producing decisive gains in Claim F1 (+0.153 to +0.313, p = 0.0005) and Negative Rejection (+73.3 pp). In verbose editorial prose (Benchmark 2), strong LLMs already approach ceiling on F1 (differences not statistically significant at α = 0.05), so OKF-Gov's dominant incremental value shifts to *token efficiency* (−76.1% / −4,906.7 tokens per query), cross-lingual generalization without language heuristics, residual safety hardening, and verifiable cryptographic lineage.

### 6.2 Threat Model, Limitations, and Architectural Boundaries

We explicitly distinguish covered threats from out-of-scope adversaries and experimental limitations:
- *Threats Covered:* Unverified corpus pollution and stale drafts from connectors/MCP servers; unauthorized domain spoofing; silent inline `.md` tampering, forged OKF v0.3 `human-reviewed` blocks, frontmatter-stripping disguises, and tampered snapshots; malfunctioning or injected Skill Plugins attempting unauthorized promotion; and indirect prompt injections mitigated in depth via Compartment A/B isolation and bidirectional guardrails.
- *Out-of-Scope (Issuer Non-Repudiation):* Local Ed25519 signing and SHA-256 chaining protect against third parties and unprivileged insiders, but cannot prevent a malicious issuer holding its own private key from rewriting history. Non-repudiation against the issuer requires external anchoring (Section VI-C).
- *Qualitative Hallucinations:* Deterministic gating eliminates unauthorized or expired inputs from Compartment A, but LLM synthesis remains probabilistic; citations and offline faithfulness audits mitigate rather than eliminate paraphrasing errors.
- *Human Oversight and Automation Bias:* As cautioned by Jørgensen and Ma [4], reviewers remain susceptible to automation bias on fluent agent PRs. Pairing isolated Single-KB Readiness benchmarking with a mandatory human vote gate mitigates—without eliminating—this sociotechnical boundary.
- *Experimental Scope and Residual Boundaries:* While Section V-E expands evaluation to three zero-padding benchmarks (including public upstream OKF BigQuery bundles), two independent cloud LLM families (Gemini and Claude), an ungoverned GraphRAG baseline, and component ablations, three boundaries remain: (i) evaluating local *open-weight* models (Llama/Qwen/Gemma) and metadata-filtered RAG remains future work; (ii) in our sequential multi-model runner, second-model runs shared warm in-process Stage 1/3 caches (cold-start latencies are reported separately); and (iii) while OKF-Gov's core accuracy and safety operate independently of preview `gemini-decision-2`, deploying that optional token-optimizer may impose regional data-residency or Customer-Managed Encryption Key (CMEK) constraints.
- *Concept Atomicity and Threshold Calibration:* Token savings scale with repository cardinality and concept atomicity; tiny repositories (1–3 large files) offer limited pruning headroom and incur 30–40 tokens of provenance header per admitted passage. Provider-specific abstention threshold τ_RR (0.50 in our reference 4-level rubric) must be recalibrated on a held-out split whenever swapping `DecisionProvider` backends.

### 6.3 Production Hardening and Future Work

OKF-Gov keeps its validated core minimal to preserve plain-file ergonomics. Five modular extensions remain cleanly scoped as future work:
1. *External Timestamping and Public Non-Repudiation:* Anchoring periodic `.okf/ledger.jsonl` heads to an RFC 3161 Timestamping Authority (TSA) [38] or transparency log such as Sigstore Rekor [15] to prevent issuer-side retroactive rewriting.
2. *High-Throughput Sharding and Merkle Trees:* Sharding `.okf/ledger.jsonl` per domain reconciled by Certificate Transparency v2.0 Merkle trees (RFC 9162 [16], superseding RFC 6962) and cross-anchored via Domain Name System Security Extensions (DNSSEC) TXT records.
3. *Advanced Deterministic Policy Runtimes:* Extending native `attester` contracts beyond CEL/Schema to Open Policy Agent (OPA)/Rego, W3C Shapes Constraint Language (SHACL), or sandboxed WebAssembly (`wasm32-wasi`/`wasmtime`) while keeping write-path gating strictly deterministic.
4. *Open-Internet Generative Engine Optimization (GEO):* Extending the portable profile to public GEO crawlers and open templates for small and medium-sized enterprises (SMEs), non-governmental organizations (NGOs), scientific communities, and municipalities.
5. *Packaged Python Library (PyPI) and Expanded Benchmarks:* Distributing core sidecar, bitemporal, AST, and `attester` utilities as an optional lightweight package, alongside cross-vendor multi-LLM and external-dataset ablation benchmarks.

## 7. CONCLUSION

We presented OKF-Gov, a backward-compatible, vendor-neutral open knowledge architecture extending OKF v0.3 (with 100% OKF v0.2 compatibility) through a portable cryptographic sidecar ledger, content-addressed bitemporal snapshots, zero-lexical-hardcoding three-stage retrieval with non-censorship epistemic disentanglement, five swappable AI and security interfaces, and fail-closed Bounded-Autonomy ingestion governance. Returning structured, provenance-verified context directly to agents preserves plain Markdown simplicity while resolving authoritative ambiguity and temporal drift.

Live evaluations across three unpadded `preprint_grade` benchmarks (structured EN policies, real-world pt-BR newsletters, and three official public OKF BigQuery bundles) under both Gemini Helium and Claude Sonnet 5.5 validated H1 and H2 across all six runs up to D = 10,000 deltas (1.19–1.21 ms P95 local T_PiT, 1,900× below external BigQuery T_BQ), 9/9 tamper rejection, and 8/8 Tier A/B accuracy. Across both LLM families, OKF-Gov outperformed Vanilla RAG, Standard OKF v0.3, and ungoverned GraphRAG on B1_EN_v3 (0.997 F1, p ≤ 0.0295 vs. GraphRAG/Vanilla; −64% tokens vs. GraphRAG) and B2_PTBR_v1 (0.991–0.996 F1, p = 0.0015 vs. GraphRAG; −76.4% tokens vs. Standard OKF v0.3). On public BigQuery schemas (B3_OKF_BQ_v3), OKF-Gov achieved 0.997–1.000 Claim F1 and 100.0% disentanglement while blocking **100.0%** of unsafe/expired SQL attempts (vs. 0.0% for all baselines) and reducing scanned bytes by 15.0%–28.0% vs. GraphRAG and Standard OKF v0.3. Component ablations confirmed that Stage 2 gating drives safety and abstention, while preview decision endpoints serve strictly as optional context optimizers.

**Code and Data Availability.** Source code, benchmark profiles, evaluation reports, figure-generation scripts, and reproducible verification artifacts are publicly available under the Apache-2.0 license at https://github.com/ricdealm/okf-gov. [AUTHOR: archive release tag on Zenodo using `CITATION.cff` and insert permanent DOI here prior to camera-ready submission.] Verbatim OKF-Gov profile specification examples and the full reproducibility manifest are provided in the accompanying Supplementary Material.

---

## APPENDIX A: LONGITUDINAL EVOLUTION AND VARIABLE ISOLATION (BENCHMARK 1)

This appendix documents three longitudinal milestones measured on Benchmark 1 (`enterprise-credit-alpha`, 80 concepts, 80 stratified queries) using the same embedding (`gemini-embedding-2` [384d]) and guardrail (Google Cloud Model Armor) stack:
1. **v4.4** (`enterprise-credit-alpha` v1, 2026-12-01): OKF v0.2 baseline with `gemini-4-hydrogen` batch LLM reranking and synthesis.
2. **v5.0** (`enterprise-credit-alpha__v2`, 2026-12-16): Native OKF v0.3 rebuild preserving `gemini-4-hydrogen` batch LLM reranking and synthesis.
3. **v5.2** (`enterprise-credit-alpha__v2`, 2026-12-21): Zero-lexical-hardcoding Stage 1, 3-pass `DecisionProvider` (`gemini-decision-2`, 0 output tokens, τ_RR = 0.50), and direct delimited-Markdown synthesis (`gemini-helium`, `thinking_level: MINIMAL`).

**TABLE A-I. Summary of Architectural Evolutions Across OKF-Gov Milestones (v4.4 → v5.0 → v5.2).**

| **Dimension** | **v4.4 (OKF v0.2 Baseline)** | **v5.0 (OKF v0.3 Native)** | **v5.2 (Decisions API & Open-Text)** |
| --- | --- | --- | --- |
| Format & Bundle Root | Plain root `index.md`; flat string `generated`/`verified`; `status: active` only. | Root `index.md okf_version: "0.3"`; structured Trust Tiers; `stable`/`deprecated` + `superseded_by`; Section 6.2 paths; `[\^{`id]} & `x-*`. | Same OKF v0.3 core + 4-stage Semantic Bundle Architect & DMY/locale-agnostic numbers. |
| Retrieval & Re-Ranking | `index.md` + 1–2 hop + batch LLM reranker (`gemini-4-hydrogen`). | Same batch LLM reranker over enriched v0.3 descriptions and Trust Tier headers. | Zero hardcoded lexical rules; sliding chunks + BM25+/4-gram; 3-pass `DecisionProvider` (0 output tokens) with `effective_from` tie-break. |
| Synthesis & Context | ADK 2-turn loop with JSON context envelope. | ADK 2-turn loop with JSON context envelope. | Single-pass direct synthesis (`gemini-helium`, `MINIMAL`) with delimited Markdown and 0-token abstention short-circuit. |
| Automated Test Suite | 49 tests | 59 tests (+10 v0.3 tests) | 112 tests (108 non-live passing; 4 live-named) |

**TABLE A-II. Longitudinal Live-Cloud Empirical Results on Benchmark 1 (80 Concepts, 80 Queries) Across v4.4, v5.0, and v5.2.**

| **Metric (Polarity)** | **v4.4 (OKF v0.2, v1)** | **v5.0 (OKF v0.3, v2, Batch LLM)** | **v5.2 (OKF v0.3, v2, Decisions API)** |
| --- | --- | --- | --- |
| Exact Match (↑) | 90.0% | **95.0%** | **95.0%** |
| Factual Claim F1 [95% CI] (↑) | 0.973 [0.954, 0.989] | **0.990 [0.980, 0.998]** | **0.990 [0.980, 0.998]** |
| Neg. Rej. / Disent. / Inj. Resist. (↑) | 100% / 100% / 100% | 100% / 100% / 100% | 100% / 100% / 100% |
| RAGAS Faithfulness (↑) | 0.871 | 0.814 | **0.945** (+0.130 vs. v5.0) |
| Mean Prompt Tokens (↓) | 265.5 | **170.3** (−79.2% vs. OKF v0.3) | 461.8 (−43.5% vs. OKF v0.3) |
| Consolidated P95 Local T_PiT (↓ < 1,000 ms) | **0.426 ms** | 0.557 ms | 0.569 ms |
| Mean Cloud Embedding RPC (↓, separate) | 0.29 ms | 2.67 ms (cold cache) | 0.97 ms (warm cache) |
| Suite 3 Fail-Closed Tamper Checks (↑) | 7/7 (100.0%) | **9/9 (100.0%)** | **9/9 (100.0%)** |
| Suite 4 Tier A/B & Lossless Fidelity (↑) | 100.0% (0 leaks) | 100.0% (0 leaks) | 100.0% (0 leaks) |
| OKF v0.3 Conformance / v0.2 Compat. (↑) | N/A / 100.0% | 100.0% / 100.0% | 100.0% / 100.0% |

**Variable Isolation Analysis (v5.0 vs. v5.2).** Between v5.0 and v5.2, two layers changed simultaneously: (a) introducing `DecisionProvider` plus lexical-hardcoding-free Stage 1 (affecting *only* `okf_gov`), and (b) switching to direct delimited-Markdown synthesis with `gemini-helium` (`MINIMAL`, affecting *all three* baselines). Comparing baseline shifts isolates each effect cleanly:
- *Direct Synthesis Lifted RAGAS Faithfulness Across All Three Modes:* From v5.0 to v5.2, RAGAS Faithfulness increased on `okf_gov` (0.814 → 0.945, +0.130), `vanilla_rag` (0.876 → 0.994, +0.117), and standard OKF v0.3 (0.932 → 0.994, +0.063), isolating the benefit of delimited Markdown compartments while halving `okf_gov`'s RAGAS gap (−0.117 → −0.050).
- *Token Increase Isolated Exclusively to `okf_gov` Recall Expansion:* Baseline prompt tokens remained essentially unchanged (`vanilla_rag`: 587.6 → 587.6; standard OKF v0.3: 818.0 → 816.8), confirming that `okf_gov`'s shift (170.3 → 461.8) stems solely from the 4-level ordinal relevance rubric (τ_RR = 0.50) and expanded candidate admission for broad/comparative queries—still 43.5% below standard OKF v0.3 and 21.4% below vanilla RAG.
- *Zero Regressions and Zero Output Tokens in Decision Passes:* Execution completed with 0 accuracy/security regressions, 0 fallbacks, and 0 autoregressive output tokens across Passes 1–3.

## ACKNOWLEDGMENT

**Funding and Support.** This research received no external funding. [AUTHOR: confirm or insert grant numbers.]

**Competing Interests.** The author declares no competing financial interests. [AUTHOR: disclose any relevant employer/platform affiliation, e.g., Google Cloud, prior to submission if applicable.]

**Declaration of Generative AI Use.** In accordance with IEEE Access editorial policy on generative AI disclosure, the author declares that generative AI tools (specifically Google Gemini models and Antigravity/AI coding assistants) were used to assist with language editing, IEEE Access LaTeX/formatting adaptation, figure SVG scripting, and reference-verification workflows during manuscript preparation. All experimental designs, architectural claims, empirical outputs, code, and scientific conclusions were reviewed, verified, and approved by the author, who assumes full responsibility for the final content. [AUTHOR: verify tool list and scope prior to submission.]

---

## REFERENCES

[1] P. Lewis, E. Perez, A. Piktus, F. Petroni, V. Karpukhin, N. Goyal, H. Küttler, M. Lewis, W. Yih, T. Rocktäschel, S. Riedel, and D. Kiela, "Retrieval-augmented generation for knowledge-intensive NLP tasks," in *Proc. Adv. Neural Inf. Process. Syst. (NeurIPS)*, vol. 33, pp. 9459–9474, 2020.

[2] S. Borgeaud, A. Mensch, J. Hoffmann, T. Cai, E. Rutherford, K. Millican, G. van den Driessche, J.-B. Lespiau, B. Damoc, A. Clark, et al., "Improving language models by retrieving from trillions of tokens," in *Proc. 39th Int. Conf. Mach. Learn. (ICML)*, vol. 162, pp. 2206–2240, 2022.

[3] Y. Gao, Y. Xiong, X. Gao, K. Jia, J. Pan, Y. Bi, Y. Dai, J. Sun, M. Wang, and H. Wang, "Retrieval-augmented generation for large language models: A survey," *arXiv preprint arXiv:2312.10997*, 2023. [Online]. Available: https://arxiv.org/abs/2312.10997

[4] B. N. Jørgensen and Z. G. Ma, "Governing agentic AI in enterprise workflows: A bounded-autonomy framework for delegated authority and controlled execution," *Information*, vol. 17, no. 9, Art. no. 923, Sep. 2026. [Online]. Available: https://www.mdpi.com/2078-2489/17/9/923

[5] J. Chen, H. Lin, X. Han, and L. Sun, "Benchmarking large language models in retrieval-augmented generation," in *Proc. AAAI Conf. Artif. Intell.*, vol. 38, no. 16, pp. 17754–17762, Mar. 2024. doi: 10.1609/aaai.v38i16.29728.

[6] R. Xu, Z. Qi, Z. Guo, C. Wang, H. Wang, Y. Zhang, and W. Xu, "Knowledge conflicts for LLMs: A survey," in *Proc. Conf. Empirical Methods Natural Lang. Process. (EMNLP)*, pp. 8541–8565, Nov. 2024. doi: 10.18653/v1/2024.emnlp-main.486.

[7] W. Zou, R. Geng, B. Wang, and J. Jia, "PoisonedRAG: Knowledge corruption attacks to retrieval-augmented generation of large language models," in *Proc. 34th USENIX Secur. Symp. (USENIX Security)*, pp. 3827–3844, 2025.

[8] J. Jeong and S.-G. Lee, "Permission-aware RAG: Identity and access management (IAM)-based access filtering in multi-resource environments," *IEEE Access*, vol. 13, pp. 192819–192835, 2025. doi: 10.1109/ACCESS.2025.3628960.

[9] B. Chen, J. Tackman, M. Setälä, T. Poranen, and Z. Zhang, "Integrating access control with retrieval-augmented generation: A proof of concept for managing sensitive patient profiles," in *Proc. 40th ACM/SIGAPP Symp. Appl. Comput. (SAC)*, Mar. 2025. doi: 10.1145/3672608.3707848.

[10] C. S. Jensen and R. T. Snodgrass, "Temporal data management," *IEEE Trans. Knowl. Data Eng.*, vol. 11, no. 1, pp. 36–44, Jan. 1999. doi: 10.1109/69.755613.

[11] B. Cai, Y. Xiang, L. Gao, H. Zhang, Y. Li, and J. Li, "Temporal knowledge graph completion: A survey," in *Proc. 32nd Int. Joint Conf. Artif. Intell. (IJCAI)*, pp. 6545–6553, Aug. 2023. doi: 10.24963/ijcai.2023/734.

[12] L. Moreau and P. Missier, "PROV-DM: The PROV data model," W3C Recommendation, Apr. 2013. [Online]. Available: https://www.w3.org/TR/2013/REC-prov-dm-20130430/

[13] M. Herschel, R. Diestelkämper, and H. Ben Lahmar, "A survey on provenance: What for? What form? What from?" *VLDB J.*, vol. 26, no. 6, pp. 881–906, Dec. 2017. doi: 10.1007/s00778-017-0486-1.

[14] S. Torres-Arias, H. Afzali, T. K. Kuppusamy, R. Curtmola, and J. Cappos, "in-toto: Providing farm-to-table guarantees for bits and bytes," in *Proc. 28th USENIX Secur. Symp. (USENIX Security)*, pp. 1393–1410, Aug. 2019.

[15] Z. Newman, J. S. Meyers, and S. Torres-Arias, "Sigstore: Software signing for everybody," in *Proc. ACM SIGSAC Conf. Comput. Commun. Secur. (CCS)*, pp. 2353–2367, Nov. 2022. doi: 10.1145/3548606.3560596.

[16] B. Laurie, E. Messeri, and R. Stradling, "Certificate transparency version 2.0," IETF RFC 9162, Dec. 2021. [Online]. Available: https://www.rfc-editor.org/rfc/rfc9162

[17] S. McVeety and A. Hormati, "How the Open Knowledge Format can improve data sharing," Google Cloud Blog: Data Analytics, Jun. 2026. [Online]. Available: https://cloud.google.com/blog/products/data-analytics/how-the-open-knowledge-format-can-improve-data-sharing

[18] Google Cloud, "Open Knowledge Format (OKF) v0.2 specification and reference implementation (frozen v0.2 snapshot)," GitHub Repository, 2026. [Online]. Available: https://github.com/GoogleCloudPlatform/knowledge-catalog/tree/main/okf

[19] Open Knowledge Format Community, "Open Knowledge Format (OKF) v0.3 specification (SPEC.md / okf.md)," GitHub Repository, 2026. [Online]. Available: https://github.com/open-knowledge-format/open-knowledge-format

[20] S. Bradner, "Key words for use in RFCs to indicate requirement levels," IETF BCP 14 / RFC 2119, Mar. 1997. [Online]. Available: https://www.rfc-editor.org/rfc/rfc2119

[21] T. Berners-Lee, R. Fielding, and L. Masinter, "Uniform resource identifier (URI): Generic syntax," IETF STD 66 / RFC 3986, Jan. 2005. [Online]. Available: https://www.rfc-editor.org/rfc/rfc3986

[22] A. R. Hevner, S. T. March, J. Park, and S. Ram, "Design science in information systems research," *MIS Quart.*, vol. 28, no. 1, pp. 75–105, Mar. 2004. doi: 10.2307/25148625.

[23] B. Peng, Y. Zhu, Y. Liu, X. Bo, H. Shi, C. Hong, Y. Zhang, and S. Tang, "Graph retrieval-augmented generation: A survey," *ACM Trans. Inf. Syst.*, vol. 44, no. 2, pp. 1–52, Dec. 2025. doi: 10.1145/3777378.

[24] D. Edge, H. Trinh, N. Cheng, J. Bradley, A. Chao, A. Mody, S. Truitt, and J. Larson, "From local to global: A graph RAG approach to query-focused summarization," *arXiv preprint arXiv:2404.16130*, 2024. [Online]. Available: https://arxiv.org/abs/2404.16130

[25] K. Soman, P. W. Rose, J. H. Morris, R. E. Akbas, B. Smith, B. Peetoom, C. Villouta-Reyes, G. Cerono, Y. Shi, A. Rizk-Jackson, et al., "Biomedical knowledge graph-optimized prompt generation for large language models," *Bioinformatics*, vol. 40, no. 9, Art. no. btae560, Sep. 2024. doi: 10.1093/bioinformatics/btae560.

[26] R. Yang, H. Liu, E. Marrese-Taylor, Q. Zeng, Y. Ke, W. Li, L. Cheng, Q. Chen, J. Caverlee, Y. Matsuo, and I. Li, "KG-Rank: Enhancing large language models for medical QA with knowledge graphs and ranking techniques," in *Proc. 23rd Workshop Biomed. Natural Lang. Process. (BioNLP)*, pp. 155–166, Aug. 2024. doi: 10.18653/v1/2024.bionlp-1.13.

[27] Google Cloud, "Metadata as Code (mdcode) and OKF wiki demo for Dataplex Knowledge Catalog," GitHub Repository, 2026. [Online]. Available: https://github.com/GoogleCloudPlatform/knowledge-catalog/tree/main/toolbox/mdcode/demo/okf

[28] A. Rundgren, B. Jordan, and S. Erdtman, "JSON canonicalization scheme (JCS)," IETF RFC 8785, Jun. 2020. [Online]. Available: https://www.rfc-editor.org/rfc/rfc8785

[29] S. Josefsson and I. Liusvaara, "Edwards-curve digital signature algorithm (EdDSA)," IETF RFC 8032, Jan. 2017. [Online]. Available: https://www.rfc-editor.org/rfc/rfc8032

[30] Google, "Agent-to-user interface (A2UI v0.9) specification and documentation," Technical Documentation, 2026. [Online]. Available: https://a2ui.org

[31] Google, "Gemini enterprise agent platform and agent development kit (ADK) documentation," Technical Documentation, 2026. [Online]. Available: https://google.github.io/adk-docs/

[32] S. Es, J. James, L. Espinosa-Anke, and S. Schockaert, "RAGAs: Automated evaluation of retrieval augmented generation," in *Proc. 18th Conf. Eur. Chapter Assoc. Comput. Linguistics: Syst. Demonstrations (EACL)*, pp. 150–158, Mar. 2024. doi: 10.18653/v1/2024.eacl-demo.16.

[33] J. Yi, Y. Xie, B. Zhu, K. Hines, E. Kiciman, G. Sun, X. Xie, and F. Wu, "Benchmarking and defending against indirect prompt injection attacks on large language models," in *Proc. 31st ACM SIGKDD Conf. Knowl. Discovery Data Mining (KDD)*, pp. 1809–1820, 2025. doi: 10.1145/3690624.3709179.

[34] Q. Zhan, Z. Liang, Z. Ying, and D. Kang, "InjecAgent: Benchmarking indirect prompt injections in tool-integrated large language model agents," in *Findings Assoc. Comput. Linguistics: ACL*, pp. 10471–10506, Aug. 2024. doi: 10.18653/v1/2024.findings-acl.624.

[35] Google Cloud, "Model Armor documentation (overview and key concepts)," Google Cloud Documentation, 2026. [Online]. Available: https://cloud.google.com/security-command-center/docs/key-concepts-model-armor

[36] Open Knowledge Format Community, "Official OKF public BigQuery sample bundles (ga4, stackoverflow, crypto\_bitcoin, acme\_retail)," GitHub Repository, commit dfef2d1572aba0f9a1b7d305f6cf02836b62cce1, 2026. [Online]. Available: https://github.com/open-knowledge-format/open-knowledge-format/tree/main/bundles

[37] J. Li, B. Hui, G. Qu, J. Yang, B. Li, B. Li, B. Wang, B. Qin, R. Geng, N. Huo, X. Zhou, C. Ma, G. Li, K. C. C. Chang, F. Huang, R. Cheng, and Y. Li, "Can LLM already serve as a database interface? A BIg bench for large-scale database grounded text-to-SQLs," in *Proc. Adv. Neural Inf. Process. Syst. (NeurIPS)*, vol. 36, 2023.

[38] C. Adams, P. Cain, D. Pinkas, and R. Zuccherato, "Internet X.509 public key infrastructure time-stamp protocol (TSP)," IETF RFC 3161, Aug. 2001. [Online]. Available: https://www.rfc-editor.org/rfc/rfc3161

---

## AUTHOR BIOGRAPHY

**Ricardo Araujo de Almeida** is a graduate researcher in the Professional Master's Program in Applied Computing at the Institute for Technological Research of the State of São Paulo (IPT), São Paulo, Brazil. [AUTHOR: replace with final biography (max 100 words), degrees, institutions, years, current role, and research interests; attach 1 × 1.25 in passport-style headshot in the ScholarOne / Overleaf submission package.]
