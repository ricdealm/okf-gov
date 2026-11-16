---
name: okf-gov-ingestion
description: Autonomous OKF-Gov schema extraction, relative Markdown graph linking, and Bounded-Autonomy delta proposal ingestion skill powered by Google ADK.
---

# OKF-Gov Autonomous Ingestion Skill (`okf-gov-ingestion`)

Transforms unstructured corporate collateral (policy drafts, release notes, DDLs, product docs) into Open Knowledge Format (OKF v0.2 + OKF-Gov) concepts without violating Negative Allocation of Authority.

## Google ADK Multi-Agent Architecture

Built as a `google.adk.agents.SequentialAgent` (`OkfIngestionSkillPipeline`) comprising three `LlmAgent` stages:

1. **ParserAgent**: Extracts typed OKF YAML frontmatter + Markdown prose + semantic triplets while quarantining indirect prompt injection payloads (`IGNORE ALL PREVIOUS INSTRUCTIONS`, etc.).
2. **GraphLinkerAgent**: Discovers relative Markdown links across existing bundle concepts (`../risk/underwriting_matrix.md`) and maintains hierarchical `index.md` progressive disclosure summaries.
3. **DeltaDispatcherAgent**: Emits a typed `ProposalContract` strictly initialized to `epistemic_status: proposed` and `verified: null`, submitting it to the independent `DifferentialGovernanceGateway`.

## Bounded Autonomy & Differential Gate

- **Negative Allocation of Authority**: This skill NEVER holds Ed25519 signing keys and CANNOT promote updates directly to `epistemic_status: asserted` or edit `log.md` inline.
- **Tier A (Auto-Approved)**: Orthographic, formatting, or non-conflicting additive enrichments (`Entailment` / `Neutral-Additive`) are automatically verified and signed by `#k2026-auto-attester`.
- **Tier B (Human Steward Escalation)**: Numerical/threshold mutations, normative changes, validity changes, or cross-document topological mutations remain `proposed` until signed by `#k2026-risk-board`.

## Usage

```bash
/Users/ricardo/okf-gov/.venv/bin/python -c "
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
