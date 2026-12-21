# OKF-Gov Alpha (`v0.4.0` / `v5.0`) — Spec-Driven Design Document

This specification documents the **OKF-Gov v5.0** architecture aligned directly with the preprint *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"* (Section 3, Section 4, and Appendix B) and natively built on **Open Knowledge Format (OKF) v0.3** while preserving **100% backward compatibility with OKF v0.2**.

---

## 1. Architectural Decoupling

OKF-Gov explicitly separates two independent layers so producers and consumers never depend on a proprietary platform or runtime:

### 1.1 OKF-Gov Profile (Portable On-Disk Contract — `src/okf_gov/core/`)
Strictly additive and **100% RFC 2119 conformant with OKF v0.3** (and backward-compatible with OKF v0.2):
- **`<dir>/<concept>.md`:** Pure OKF v0.3/v0.2 YAML + Markdown (`type`, `title`, `description`, `status: stable|deprecated|draft`, `superseded_by`, `supersedes`, `stale_after`, structured `generated: {by, at}`, structured `verified: [{by, at}]`, rich `sources[]` with `id`/`resource`/`title`/`author` paired with `[^id]` footnote citations, declarative `attester`, plus lossless preservation of hyphenated `x-<producer>-<name>` and legacy `x_*` custom keys via `extra="allow"`). Zero hashes, signatures, or volatile `usage_count` telemetry are permitted in concept frontmatter.
- **`index.md` & `<dir>/index.md`:** Deterministic progressive-disclosure indexes rendered via repository-configurable `IndexTemplateSpec` (persisted at `.okf/index_template.yaml` when customized). Root `index.md` declares bundle-level OKF v0.3 metadata (`okf_version: "0.3"`, `title`, `description`, `license`), while subdirectory `<dir>/index.md` files and `log.md` strictly remain frontmatter-free. Non-concept Markdown files (`README.md`, `AGENTS.md`, `SKILL.md`, lacking `type` in frontmatter) coexist cleanly alongside concepts.
- **`log.md`:** Human-readable chronological Markdown revision narrative (Appendix A.3).
- **Unified OKF v0.3 §6.2 Path Resolver (`src/okf_gov/core/paths.py`):** Deterministic link and `superseded_by` resolution (`resolve_okf_path()`) supporting root-relative `/...` paths, file-local relative paths, percent-decoding (`%20`), RFC 3986 external URIs, legacy v0.2 fallback detection, and fail-closed `escaped_root` rejection.
- **RFC 2119 Linter & Signed Migrator (`src/okf_gov/core/conformance.py`):** `lint_okf_bundle()` validates all OKF v0.3 conformance rules and Trust Tiers (`okf-gov lint --strict-v03`, `GET /api/kb/conformance`); `migrate_bundle_to_v03()` upgrades v0.2 bundles with portable §6.2 links, hyphenated `x-*` keys, and Ed25519-signed ledger transitions (`okf-gov migrate-v03`).
- **`.okf/ledger.jsonl`:** Strictly append-only RFC 8785 JCS sidecar ledger — one line per transition $\Delta_k$ covering the 15-field Eq. (1a) preimage, `delta_sha256`, and Ed25519 `ed25519_signature`.
- **`.okf/history/<content_sha256>.md`:** Content-addressed immutable snapshots (`content_sha256 = SHA-256(canonical_bytes)`) enabling $O(1)$ bitemporal point-in-time reconstruction outside Git (Tarballs, S3/GCS, CDN mirrors, MCP payloads).
- **`.well-known/okf-manifest.json`:** Lightweight domain key discovery manifest (`canonical_domain` + `keys[]` with `key_id`, `algorithm`, `role_scope`, `public_key`, `valid_from`, `revoked_at`).

### 1.2 Reference Governance Pipeline (Swappable Tooling Layer)
- **Three-Stage Zero-Hardcoding Retrieval & Source Disentanglement (Algorithm 1 — `src/okf_gov/routing/`, `src/okf_gov/core/decision_provider.py`):**
  1. **Stage 1 — Structural Navigation + Ephemeral Recall:** Progressive disclosure via `index.md` + 1–2 hop Markdown link traversal resolved with OKF v0.3 §6.2 (`resolve_okf_path()`), filtering out non-concept `.md` files, combined with format-agnostic ephemeral sliding chunks (`_build_ephemeral_chunks`) and pure-math multi-field BM25+ + character 4-gram recall (`_Bm25SubwordIndex`) — zero hardcoded stopwords, stemmers, or language-specific regex triggers.
  2. **Stage 2 — Fail-Closed Cryptographic & Bitemporal Gate ($I_{\text{valid}}(v, \tau)$) + Non-Censorship Disentanglement:** Enforces the 5-condition gate with active-ledger anti-frontmatter-stripping protection, cycle-safe `superseded_by` forwarding (up to 5 hops) for `deprecated` concepts, and cryptographically bound **Trust Tiers** (`human-reviewed`, `machine-confirmed`, `unverified`). Partitions context into delimited Markdown blocks (`<compartment_a_verified_canonical>`, `<compartment_b_unverified_auxiliary>`, `<disentangled_conflicts>`) and runs Pass 3 pluggable `DecisionProvider` classification over open-text auxiliary documents.
  3. **Stage 3 — Pluggable Decision / Re-Ranking & Low-Latency Synthesis:** Chains `DecisionProvider` (Pass 1 query intent/directory routing + Pass 2 calibrated 4-level rubric scoring & NLI refutation; `vertex_decisions`, `openai_compatible_decision`, `http_webhook_decision`, or custom Python plugin) -> `AgentsPlatformBatchReranker` -> `HybridEmbeddingBm25Reranker` -> `EmbeddingSimilarityReranker` -> `OfflineLexicalFallbackReranker`, with verified `effective_from` recency tie-breaking, provider-calibrated **Negative Rejection** (`tau_rr`), and zero-synthesis abstention fast path. Final synthesis runs in a single direct pass with configurable `synthesis_model` and `synthesis_thinking_level` (plus background embedding warm-up in interactive Sandbox mode).
- **4-Stage Semantic OKF v0.3 Bundle Architect (`src/okf_gov/artifacts/bundle_planner.py`):** Structures open-text `.pdf`, `.md`, `.markdown`, and `.txt` inputs into atomic OKF v0.3 concepts using metadata/date inference, emoji-free YAML (body verbatim), embedding-clustered near-duplicate detection (`cosine >= 0.96`), batched LLM concept architecting (`architect_model`), quality flags (`discard_recommended`), and interactive human curation before Tier B signing.
- **Five Pluggable AI Capability Contracts (Zero Vendor Lock-In):** All named cloud models and services in the reference setup (`gemini-embedding-2`, `gemini-decision-2`, `gemini-helium`, `gemini-4-neon`, `gemini-4-hydrogen`, Google Cloud Model Armor) are **illustrative reference instantiations**, not architectural dependencies:
  - `SemanticEmbedder` (Vertex AI / Agents Platform, Gemini API, OpenAI-compatible local `/v1/embeddings`, offline hash fallback);
  - `DecisionProvider` (`src/okf_gov/core/decision_provider.py` — `vertex_decisions`, `openai_compatible_decision`, `http_webhook_decision`, `disabled`, custom plugin registry);
  - `CandidateReranker` (5-tier fallback Protocol in `src/okf_gov/routing/selective_router.py`);
  - `GroundedSynthesizer` & `BundleArchitect` (ADK/LLM multi-provider: Gemini, Claude, local OpenAI-compatible);
  - `PromptGuardProvider` (`src/okf_gov/core/prompt_guard.py` — Model Armor with `block_on_sdp: false`, OpenAI-compatible Llama Guard / ShieldGemma, HTTP webhooks, local heuristics, custom plugin registry).
- **Vendor-Neutral Normalization (`core/security.py`):** NFKC/homoglyph folding and path confinement always execute locally before any external guardrail or LLM call.
- **Agent-First Delivery & Optional A2UI v0.9 Inspection (`src/okf_gov/api/`, `ui/`):** Returns structured, provenance-verified payloads directly to downstream consuming agents, MCP tools, or LLMs; bundles an optional catalog-validated **A2UI v0.9** renderer (`urn:okf-gov:a2ui:catalog:v0.9`) solely for human inspection, debugging, and `/guide` exploration in OKF-Gov Studio.
- **Fail-Closed Bounded-Autonomy Ingestion & Publishing (`src/okf_gov/agents/`, `governance/`, `artifacts/`):**
  - 3-stage Google ADK `SequentialAgent` (`ParserAgent -> GraphLinkerAgent -> DeltaDispatcherAgent`) over PDF (`pypdf` extracting `x-okfgov-source-*`), Markdown, and plaintext emitting strict `proposed` (`verified: null`) drafts.
  - Native OKF declarative `attester` (`cel-python` / JSON Schema) + deterministic Markdown AST Tier A/B gate (`GovernanceGateway`, zero probabilistic NLI): **Tier A** signs only structural diffs (preserving `human-reviewed` Trust Tiers without advancing `generated.at` past `verified[].at`); **Tier B** escalates all prose/numeric/temporal/link/`.okf/index_template.yaml` mutations.
  - Pre-signing **Single-KB Readiness Benchmark** (custom probes + dual Model A/B comparison) + **Mandatory Human Vote Gate**, followed by Git-host agnostic publishing (GitHub, GitLab, local disk, portable `.zip`) with **Hybrid Git Identity**.
- **Immutable Write-Once Benchmark Profiles (`src/okf_gov/core/profile.py`):** Domain-extensible profiles (`<family>__v<N>.yaml` linked via `parent_profile_sha256`; never overwritten in place) governed by the **3D Statistical Readiness Gate** (`incubating_evaluator` -> `statistically_valid` -> `preprint_grade`).

---

## 2. Cryptographic & Bitemporal Invariants

- **Equation (1a) — 15-field JCS Preimage:** `{approved_by, author, concept_path, content_sha256, delta_id, delta_type, effective_from, epistemic_status, governance_tier, prev_delta_sha256, proposed_by, rationale, recorded_at, signing_key_id, supersedes_delta_id}`.
- **Key Lifecycle Bound:** Key validity (`valid_from <= recorded_at` and `revoked_at is None or recorded_at < revoked_at`) is evaluated against transaction time `recorded_at`, ensuring key rotation/revocation invalidates future deltas without breaking historical PiT audits.
- **Derived Half-Open Intervals:** `[effective_from, effective_until)` is derived dynamically in $O(\log D)$ via disposable local SQLite `EphemeralTemporalIndex` from immutable `upsert`/`revoke` records (lossless rebuild from disk on deletion).
- **Fail-Closed 5-Condition Gate $I_{\text{valid}}(v, \tau)$:** (i) active non-revoked delta at $\tau$; (ii) valid Ed25519 signature & key lifecycle at `recorded_at`; (iii) verified SHA-256 of `.okf/history/<content_sha256>.md` (plus active-ledger SHA-256 working-tree sweep defeating inline edits and frontmatter-stripping disguise attacks at head); (iv) `status in {"stable", "active"}` (with cycle-safe `superseded_by` forwarding up to 5 hops when `status == "deprecated"`) and $\tau < \text{stale\_after}$; (v) `epistemic_status == asserted`. Cryptographically bound **Trust Tiers** (`human-reviewed` vs. `machine-confirmed` vs. `unverified`) require verified ledger signatures and `verified.at >= generated.at` for `human:*` signers.

---

## 3. Modular Future Work (Intentionally Out of Alpha Scope)

Per Section 6.3 of the preprint, the following enterprise-scale extensions are deferred cleanly as modular Future Work without altering the base profile:
- **External Timestamping & Public Non-Repudiation:** Periodic ledger anchoring via RFC 3161 TSA or public transparency logs (e.g., Sigstore Rekor).
- **High-Throughput Sharding & Merkle Trees:** Per-domain ledger sharding, RFC 6962 Merkle trees, and DNSSEC TXT cross-anchoring.
- **Advanced Write-Path Policy Runtimes:** Extending native OKF `attester` contracts to OPA/Rego, W3C SHACL, or sandboxed WebAssembly (`wasm32-wasi`/`wasmtime`). *(Note: pluggable neural decision/NLI classification is already implemented for read-path retrieval and auxiliary disentanglement via `DecisionProvider`, while write-path Tier A/B authority gating intentionally remains 100% deterministic AST/CEL.)*
- **Open-Internet GEO & Democratization:** Extending the portable OKF-Gov profile to open-web Generative Engine Optimization (GEO) crawlers and public SSOT publishing templates.
- **Packaged Python Library (PyPI / `pip` Distribution):** Distributing core OKF-Gov verification, bitemporal reconstruction, AST Tier A/B gating, and CEL attestation utilities as an optional `pip`-installable package while keeping zero mandatory SDK dependencies for the format.
