---
type: Enterprise Product Policy
title: Legacy Bridge Loan Policy (2025)
description: Expired interim credit facility terms retained strictly for historical
  point-in-time audits.
status: stable
stale_after: '2026-03-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2025-04-01T00:00:00Z'
verified:
- by: human:risk-steward
  at: '2025-04-01T00:05:00Z'
sources:
- id: bridge-facility-2025
  resource: https://enterprise.example.com/governance/bridge-facility-2025
  title: Legacy Bridge Loan Bulletin (2025)
  author: human:credit-chair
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

Expired interim credit facility terms retained strictly for historical point-in-time audits[^bridge-facility-2025].

### Expired Facility Terms

* **Maximum Bridge Term Days:** 90
* **Minimum Liquidity Ratio:** 1.10
