---
type: Enterprise Product Policy
title: Legacy Bridge Loan Policy (2025)
status: active
stale_after: '2026-03-01T00:00:00Z'
generated: ingestion-skill-v1.0
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Corporate Credit Policy Board
  last_modified: '2025-04-01T00:00:00Z'
attester:
  runtime: cel
  expression: policy.max_bridge_term_days > 0 && policy.max_bridge_term_days <= 120
  attester: k2026-risk-board
tags:
- credit
- bridge-loan
- legacy
---

## Legacy Bridge Loan Policy (2025)

Expired interim credit facility terms retained strictly for historical point-in-time audits.

### Expired Facility Terms

* **Maximum Bridge Term Days:** 90
* **Minimum Liquidity Ratio:** 1.10
