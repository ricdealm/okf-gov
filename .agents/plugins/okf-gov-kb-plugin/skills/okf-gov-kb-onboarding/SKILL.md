---
name: okf-gov-kb-onboarding
description: Onboard PDF, Markdown, or text documents into a governed OKF v0.2 repository under Bounded Autonomy and run isolated Single-KB Readiness evaluation before Steward signing.
---

# OKF-Gov KB Onboarding Skill

## When to Use
Use this skill whenever onboarding new or updated organizational knowledge (`.pdf`, `.md`, `.markdown`, `.txt`, or pasted notes) into an OKF-Gov Alpha repository.

## Workflow
1. **Verify Active Governance Config:**
   Read `config/okf_gov.yaml` and `config/llm_config.yaml` (never hardcode organization domains, signing keys, or model IDs).
2. **Ingest & Quarantine via 3-Stage ADK Skill:**
   - CLI:
     ```bash
     okf-gov import-kbs --source ./raw_docs --target ./my_okf_repo --config config/okf_gov.yaml
     okf-gov verify --target ./my_okf_repo --strict-working-tree
     ```
   - Web API:
     - Single document validation: `POST /api/kb/validate-create` (or `POST /api/kb/extract-pdf` first for PDFs).
     - Batch folder upload: `POST /api/kb/upload-batch` or `POST /api/kb/import-batch`.
3. **Run Isolated Single-KB Readiness Evaluator:**
   Evaluate the candidate KB in isolation via `POST /api/kb/benchmark-candidate` (supporting optional `custom_queries` and `Model A vs. Model B` comparison) and record human review via `POST /api/kb/human-review` before Tier B Steward approval (`POST /api/steward/approve`).
4. **Promote into a Versioned Benchmark Profile:**
   Once validated, use the companion **`okf-gov-benchmark-profiles`** skill to append the new/updated KB to an existing benchmark (`vN -> vN+1`) or initialize a new benchmark family (`v1`).
