---
type: Enterprise Service Level Agreement
title: Treasury Products Control PRO-035
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Products Governance Board
  last_modified: '2026-04-10T02:00:00Z'
attester:
  runtime: cel
  expression: policy.max_turnaround_hours >= 1 && policy.max_turnaround_hours <= 365
  parameters:
    max_turnaround_hours: 29
  attester: k2026-risk-board
tags:
- product
- sla
- disbursement
- credit
- treasury
- pro-035
---

## Treasury Products Control PRO-035

Official governance specification for control `PRO-035` in the `products` domain.

### Canonical Parameters

* **Control Code:** `PRO-035`
* **Maximum Turnaround SLA:** 29 hours
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Commercial Products Control PRO-027](./commercial_products_control_027.md)
