---
type: Enterprise Product Policy
title: Legacy Bridge Loan Policy (2025)
resource: https://enterprise.example.com/catalog/policies/legacy_bridge_loan
canonical_domain: enterprise.example.com
tags:
- credit
- bridge-loan
- legacy
epistemic_status: asserted
status: active
generated: ingestion-skill-v1.0
verified: risk-governance-committee@enterprise.example.com
stale_after: '2026-03-01T00:00:00Z'
sources:
- author: Corporate Credit Policy Board
  last_modified: '2025-04-01T00:00:00Z'
  usage_count: 120
  license: Internal-Canonical
attester:
  runtime: python3.11
  parameters:
    max_bridge_term_days: 90
    min_liquidity_ratio: 1.1
  computation: ./attesters/verify_policy_bounds.py
  computation_sha256: 98d3ccb58e8d9b14c87e7dfc67fd66dc68740d48246a01e729d16834bfe63e8f
  executor: ci-governance-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: 9614447f58874549783b9827773f93fda165b0571a1d5056250f655ce741ac67
last_delta_id: delta-2025-04-01-0002
---

# Legacy Bridge Loan Policy (2025)

## Expired Facility Terms
- **Maximum Bridge Term:** 90 days
- **Minimum Liquidity Ratio:** 1.10
