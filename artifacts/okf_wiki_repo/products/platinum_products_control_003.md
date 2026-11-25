---
type: Enterprise Service Level Agreement
title: Platinum Products Control PRO-003
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Products Governance Board
  last_modified: '2026-04-02T02:00:00Z'
attester:
  runtime: cel
  expression: policy.max_turnaround_hours >= 1 && policy.max_turnaround_hours <= 365
  parameters:
    max_turnaround_hours: 37
  attester: k2026-risk-board
tags:
- product
- sla
- disbursement
- credit
- platinum
- pro-003
---

## Platinum Products Control PRO-003

Official governance specification for control `PRO-003` in the `products` domain.

### Canonical Parameters

* **Control Code:** `PRO-003`
* **Maximum Turnaround SLA:** 37 hours
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Revolving Credit SLA](./revolving_credit_sla.md)
