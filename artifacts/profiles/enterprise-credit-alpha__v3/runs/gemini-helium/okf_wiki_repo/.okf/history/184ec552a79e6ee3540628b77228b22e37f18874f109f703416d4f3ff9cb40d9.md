---
type: Enterprise Service Level Agreement
title: Strategic Products Control PRO-067
description: Canonical governance specification for control PRO-067 in the products
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-18T02:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-18T02:05:00Z'
sources:
- id: board-products
  resource: urn:okf:governance:products:pro-067
  title: Products Governance Board
  author: Products Governance Board
  last_modified: '2026-04-18T02:00:00Z'
attester:
  runtime: cel
  expression: policy.max_turnaround_hours >= 1 && policy.max_turnaround_hours <= 365
  parameters:
    max_turnaround_hours: 21
  attester: k2026-risk-board
tags:
- product
- sla
- disbursement
- credit
- strategic
- pro-067
---

## Strategic Products Control PRO-067

Official governance specification for control `PRO-067` in the `products` domain.

### Canonical Parameters

* **Control Code:** `PRO-067`
* **Maximum Turnaround SLA:** 21 hours
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Regional Products Control PRO-059](./regional_products_control_059.md)
