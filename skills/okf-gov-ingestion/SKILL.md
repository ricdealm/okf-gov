---
name: okf-gov-ingestion
description: Autonomous OKF-Gov schema extraction, relative Markdown graph linking, and Bounded-Autonomy delta proposal ingestion skill powered by Google ADK.
---

# OKF-Gov Autonomous Ingestion Skill (`okf-gov-ingestion`)

Transforms unstructured corporate collateral (policy drafts, release notes, DDLs, product docs) into Open Knowledge Format (OKF v0.2 + OKF-Gov) concepts without violating Negative Allocation of Authority.

## Google ADK Multi-Agent Architecture

Built as a `google.adk.workflow.Workflow` (`OkfIngestionSkillPipeline`, edges `START -> ParserAgent -> GraphLinkerAgent -> DeltaDispatcherAgent`) comprising three `LlmAgent` stages:

1. **ParserAgent**: Extracts typed OKF YAML frontmatter (via alias-bomb-safe `safe_load_yaml_no_aliases`) + Markdown prose + semantic triplets while quarantining single-line, split multi-line, Unicode NFKC/homoglyph, and frontmatter/rationale prompt injection payloads.
2. **GraphLinkerAgent**: Discovers relative Markdown links across existing bundle concepts (`../risk/underwriting_matrix.md`) and prepares hierarchical `index.md` progressive disclosure summaries.
3. **DeltaDispatcherAgent**: Emits a typed `ProposalContract` strictly initialized to `epistemic_status: proposed` and `verified: null`, submitting it to the independent `DifferentialGovernanceGateway`.

## Bounded Autonomy & Differential Gate

- **Negative Allocation of Authority**: This skill NEVER holds Ed25519 signing keys and CANNOT promote updates directly to `epistemic_status: asserted`, mutate signed `attester` contracts, or edit `log.md` inline.
- **Tier A (Auto-Approved)**: Orthographic, formatting, or non-deontic additive enrichments on **existing** concepts (`Bi-Entailment` / `Neutral-Additive`) are verified in the hermetic `wasmtime` (`wasm32-wasi`) sandbox and signed automatically by `#k2026-auto-attester`.
- **Tier B (Human Steward Escalation)**: All brand-new concepts ($x_v^{\text{old}} = \varnothing$), numerical/threshold mutations, normative/waiver/modal shifts, validity changes, or cross-document topological mutations remain `proposed` until signed by `#k2026-risk-board`.

## Usage

```bash
.venv/bin/python -c "
from pathlib import Path
from okf_gov.artifacts.builder import load_okf_bundle
from okf_gov.governance.gateway import DifferentialGovernanceGateway
from okf_gov.agents.ingestion_skill import run_ingestion_pipeline

bundle = load_okf_bundle(Path('artifacts/okf_wiki_repo'))
gateway = DifferentialGovernanceGateway(
    bundle_dir=bundle.bundle_dir,
    manifest=bundle.manifest,
    ledger=bundle.ledger,
    nodes_by_path=bundle.nodes,
)
result = run_ingestion_pipeline(
    gateway,
    concept_path='policies/credit_tier_platinum.md',
    raw_collateral=bundle.nodes['policies/credit_tier_platinum.md'].body + '\n- **Clarification Note:** Audited quarterly statements accepted.',
    rationale='Add additive documentation clarification',
)
print(result.governance_outcome)
"
```
