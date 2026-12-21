---
name: okf-gov-kb-onboarding
description: Onboard PDF, Markdown, or text documents into a governed OKF v0.3 repository (100% backward-compatible with OKF v0.2) under Bounded Autonomy and run isolated Single-KB Readiness evaluation before Steward signing.
---

# OKF-Gov KB Onboarding Skill

## When to Use
Use this skill whenever onboarding new or updated organizational knowledge (`.pdf`, `.md`, `.markdown`, `.txt`, or pasted notes) into an OKF-Gov Alpha repository.

## Workflow
1. **Verify Active Governance Config:**
   Read `config/okf_gov.yaml` (`okf_version: "0.3"`, `steward_actor: "human:<id>"`) and `config/llm_config.yaml` (never hardcode organization domains, signing keys, or model IDs).
2. **Ingest, Quarantine & Conform via 3-Stage ADK Skill:**
   - Emits pure OKF v0.3 candidate drafts (`status: stable`, structured `generated: {by, at}`, `verified: null`, `epistemic_status: proposed`, rich `sources[]` with `[^id]` citations, and hyphenated `x-okfgov-source-*` metadata on PDF extraction).
   - CLI (supports declarative metadata cascade, size-bounded topic splitting, embeddings clustering/dedup, and dry-run plan inspection):
     ```bash
     # Dry-run plan preview (inspect quality_flag, recommended_include, date_origin, token budgets, architect_model_used)
     okf-gov import-kbs --source ./raw_docs --target ./my_okf_repo --config config/okf_gov.yaml \
       --split-by-topics --max-concept-tokens 900 --dry-run-plan

     # Build with declarative okf_bundle_spec.yaml (or inline --effective-from / --stale-after-days / --author / --tags)
     okf-gov import-kbs --source ./raw_docs --target ./my_okf_repo --config config/okf_gov.yaml \
       --metadata-file okf_bundle_spec.yaml --split-by-topics --max-concept-tokens 900 \
       --effective-from 2026-11-30 --stale-after-days 180 --author "Team Name" --tags release,policy

     # Optional live LLM Semantic Architect override (defaults to config/llm_config.yaml `architect_model`)
     # and opt-in retention of heading-only sections (--keep-empty)
     okf-gov import-kbs --source ./raw_docs --target ./my_okf_repo --config config/okf_gov.yaml \
       --live --architect-model <model-id-from-config> --split-by-topics --max-concept-tokens 900

     okf-gov verify --target ./my_okf_repo --strict-working-tree
     okf-gov lint --target ./my_okf_repo --strict-v03
     # Optional: upgrade legacy v0.2 bundles with portable §6.2 links and hyphenated x-* keys
     okf-gov migrate-v03 --target ./my_okf_repo --portable-links --migrate-x-keys --sign
     ```
   - **Bundle Plan Review & Curation (before signing):**
     - Review every proposed concept's `quality_flag` (`ok`, `empty_or_heading_only`, `low_information`, `near_duplicate`, `discard_recommended`) and `recommended_include` emitted by `--dry-run-plan` (or `POST /api/architecture/sandbox/analyze`).
     - Pure heading-only wrappers are folded into their next sibling block as parent context; orphan empty/near-duplicate/low-value KBs are auto-flagged (`recommended_include: false`) and can be discarded via `excluded_concept_ids` (or auto-dropped unless `--keep-empty` is passed).
     - Verify YAML `title` and `description` are **emoji-free** (body prose stays 100% verbatim), descriptions are fact-dense (no boilerplate like `"Atomic concept extracted from..."`), and confirm each concept's `effective_from` / `date_origin` before Steward signing.
   - Web API:
     - Single document validation: `POST /api/kb/validate-create` (or `POST /api/kb/extract-pdf` first for PDFs).
     - Batch folder upload: `POST /api/kb/upload-batch` or `POST /api/kb/import-batch`.
     - Architecture sandbox dry-run & curated build: `POST /api/architecture/sandbox/analyze` and `POST /api/architecture/sandbox/build` (accepting `excluded_concept_ids`, `architect_model`, `use_embeddings_clustering`, `auto_drop_empty`).
     - Conformance & Trust Tiers audit: `GET /api/kb/conformance`.
3. **Run Isolated Single-KB Readiness Evaluator:**
   Evaluate the candidate KB in isolation via `POST /api/kb/benchmark-candidate` (supporting optional `custom_queries` and `Model A vs. Model B` comparison) and record human review via `POST /api/kb/human-review` before Tier B Steward approval (`POST /api/steward/approve` using `human:<id>` so verified concepts earn the cryptographically bound `human-reviewed` Trust Tier; routine Tier A structural commits preserve `human-reviewed` without advancing `generated.at`).
4. **Promote into a Versioned Benchmark Profile:**
   Once validated, use the companion **`okf-gov-benchmark-profiles`** skill to append the new/updated KB to an existing benchmark (`vN -> vN+1`) or initialize a new benchmark family (`v1`).
