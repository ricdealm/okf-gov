---
type: Enterprise Service Level Agreement
title: Sovereign Products Control PRO-043
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Products Governance Board
  last_modified: '2026-04-12T02:00:00Z'
attester:
  runtime: cel
  expression: policy.max_turnaround_hours >= 1 && policy.max_turnaround_hours <= 365
  parameters:
    max_turnaround_hours: 117
  attester: k2026-risk-board
tags:
- product
- sla
- disbursement
- credit
- sovereign
- pro-043
---

## Sovereign Products Control PRO-043

Official governance specification for control `PRO-043` in the `products` domain.

### Canonical Parameters

* **Control Code:** `PRO-043`
* **Maximum Turnaround SLA:** 117 hours
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Treasury Products Control PRO-035](./treasury_products_control_035.md)
