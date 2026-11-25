---
type: Enterprise Operational Process
title: Institutional Processes Control PRO-020
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Processes Governance Board
  last_modified: '2026-04-06T08:00:00Z'
attester:
  runtime: cel
  expression: policy.max_review_days >= 1 && policy.max_review_days <= 365
  parameters:
    max_review_days: 44
  attester: k2026-risk-board
tags:
- process
- underwriting
- workflow
- governance
- institutional
- pro-020
---

## Institutional Processes Control PRO-020

Official governance specification for control `PRO-020` in the `processes` domain.

### Canonical Parameters

* **Control Code:** `PRO-020`
* **Maximum Review Window:** 44 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Enterprise Processes Control PRO-012](./enterprise_processes_control_012.md)
