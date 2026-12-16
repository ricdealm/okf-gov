# OKF-Gov Alpha (`v0.4.0`) — Spec-Driven Design Document

This specification documents the Alpha prototype architecture aligned directly with the simplified preprint *"An Open Knowledge Architecture for Deterministic LLM Grounding: Engineering Verifiable Enterprise Single Sources of Truth"*.

## 1. Architectural Decoupling

OKF-Gov explicitly separates:
1. **OKF-Gov Profile (Portable On-Disk Contract):** Strictly additive and 100% conformant with **OKF v0.3** (and backward-compatible with **OKF v0.2**).
   - `<dir>/<concept>.md`: Pure OKF v0.3/v0.2 YAML + Markdown (`type`, `title`, `description`, `status`, `superseded_by`, `supersedes`, `stale_after`, `generated`, `verified`, `sources`, `attester`, custom `x-*`/`x_*` keys via `extra="allow"`). Zero hashes or ledger pointers in frontmatter.
   - `index.md` and `<dir>/index.md`: Deterministic progressive-disclosure indexes rendered via repository-configurable `IndexTemplateSpec` (`.okf/index_template.yaml` optional). Root `index.md` carries minimal v0.3 metadata (`okf_version: "0.3"`, `title`, `description`, `license`), while `<dir>/index.md` and `log.md` carry zero frontmatter. Non-concept `.md` files (`README.md`, `AGENTS.md`, `SKILL.md`) coexist safely without breaking bundle conformance.
   - `log.md`: Human-readable chronological Markdown narrative (Appendix A.3).
   - `.okf/ledger.jsonl`: Strictly append-only RFC 8785 JCS sidecar ledger (15-field Eq. 1a preimage + `delta_sha256` + Ed25519 `ed25519_signature`).
   - `.okf/history/<content_sha256>.md`: Content-addressed immutable snapshots (`content_sha256 = SHA-256(canonical_bytes)`) enabling $O(1)$ bitemporal point-in-time reconstruction outside Git.
   - `.well-known/okf-manifest.json`: Lightweight domain key discovery manifest (`canonical_domain` + `keys[]` with `key_id`, `algorithm`, `role_scope`, `public_key`, `valid_from`, `revoked_at`).
2. **Reference Governance Pipeline (Swappable Tooling Layer):**
   - **Three-Stage Deterministic Retrieval (Algorithm 1):** `index.md` + 1–2 hop link traversal -> 5-condition fail-closed gate $I_{\text{valid}}(v, \tau)$ + Compartment A/B source disentanglement -> Cloud-first pluggable `CandidateReranker` + deterministic Negative Rejection.
   - **Fail-Closed Bounded-Autonomy Ingestion:** 3-stage Google ADK Workflow (`Parser -> GraphLinker -> DeltaDispatcher`) + native OKF v0.2 declarative `attester` (`cel` / `json-schema`) + pure deterministic AST Tier A/B gate (zero probabilistic NLI).

## 2. Cryptographic & Bitemporal Invariants

- **Equation (1a) — 15-field JCS Preimage:** `{approved_by, author, concept_path, content_sha256, delta_id, delta_type, effective_from, epistemic_status, governance_tier, prev_delta_sha256, proposed_by, rationale, recorded_at, signing_key_id, supersedes_delta_id}`.
- **Key Lifecycle Bound:** Key validity (`valid_from <= recorded_at` and `revoked_at is None or recorded_at < revoked_at`) is evaluated against transaction time `recorded_at`, ensuring key rotation/revocation invalidates future deltas without breaking historical PiT audits.
- **Derived Half-Open Intervals:** `[effective_from, effective_until)` is derived dynamically in $O(\log D)$ via local SQLite `EphemeralTemporalIndex` from immutable `upsert`/`revoke` records.
- **Fail-Closed 5-Condition Gate $I_{\text{valid}}(v, \tau)$:** (i) active non-revoked delta at $\tau$; (ii) valid Ed25519 signature & key lifecycle at `recorded_at`; (iii) verified SHA-256 of `.okf/history/<content_sha256>.md` (and working `.md` file when querying head); (iv) `status in {"stable", "active"}` (with cycle-safe `superseded_by` forwarding when `status == "deprecated"`) and $\tau < \text{stale\_after}$; (v) `epistemic_status == asserted`. Dynamic **Trust Tiers** (`unverified`, `machine-confirmed`, `human-reviewed`) are computed from `verified[]` vs. `generated.at`.

## 3. Modular Future Work (Intentionally Out of Alpha Scope)

Per Section 6.3 of the preprint, the following enterprise-scale extensions are deferred as modular Future Work without altering the base profile:
- External timestamping / public non-repudiation (RFC 3161 TSA, Sigstore Rekor).
- Per-domain ledger sharding, RFC 6962 Merkle trees, and DNSSEC TXT cross-anchoring.
- Advanced policy runtimes (OPA/Rego, W3C SHACL, WebAssembly `wasm32-wasi`/`wasmtime`) and calibrated neural NLI triage.
- Public Open-Internet GEO crawlers.
