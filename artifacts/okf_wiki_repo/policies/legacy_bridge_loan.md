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
  license: Internal-Canonical
attester:
  runtime: cel
  expression: policy.max_bridge_term_days > 0 && policy.max_bridge_term_days <= 120
    && policy.min_liquidity_ratio >= 1.0
  parameters:
    max_bridge_term_days: 90
    min_liquidity_ratio: 1.1
  executor: cel-python-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: caf964e414e8c2a5f719df61834f0c8164ab2ab1abcf974099980490781ecd17
last_delta_id: delta-2025-04-01-0002
---

# Legacy Bridge Loan Policy (2025)

## Expired Facility Terms
- **Maximum Bridge Term:** 90 days
- **Minimum Liquidity Ratio:** 1.10
