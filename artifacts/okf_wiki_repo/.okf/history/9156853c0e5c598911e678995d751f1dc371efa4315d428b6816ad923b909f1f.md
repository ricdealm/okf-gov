---
type: Enterprise Operational Process
title: Commercial Processes Control PRO-028
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Processes Governance Board
  last_modified: '2026-04-08T08:00:00Z'
attester:
  runtime: cel
  expression: policy.max_review_days >= 1 && policy.max_review_days <= 365
  parameters:
    max_review_days: 132
  attester: k2026-risk-board
tags:
- process
- underwriting
- workflow
- governance
- commercial
- pro-028
---

## Commercial Processes Control PRO-028

Official governance specification for control `PRO-028` in the `processes` domain.

### Canonical Parameters

* **Control Code:** `PRO-028`
* **Maximum Review Window:** 132 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Institutional Processes Control PRO-020](./institutional_processes_control_020.md)
