---
type: Enterprise Service Level Agreement
title: Institutional Products Control PRO-019
description: Canonical governance specification for control PRO-019 in the products
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-06T02:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-06T02:05:00Z'
sources:
- id: board-products
  resource: urn:okf:governance:products:pro-019
  title: Products Governance Board
  author: Products Governance Board
  last_modified: '2026-04-06T02:00:00Z'
attester:
  runtime: cel
  expression: policy.max_turnaround_hours >= 1 && policy.max_turnaround_hours <= 365
  parameters:
    max_turnaround_hours: 33
  attester: k2026-risk-board
tags:
- product
- sla
- disbursement
- credit
- institutional
- pro-019
---

## Institutional Products Control PRO-019

Official governance specification for control `PRO-019` in the `products` domain.

### Canonical Parameters

* **Control Code:** `PRO-019`
* **Maximum Turnaround SLA:** 33 hours
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Enterprise Products Control PRO-011](./enterprise_products_control_011.md)
