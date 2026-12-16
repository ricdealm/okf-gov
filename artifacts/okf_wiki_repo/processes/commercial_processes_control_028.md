---
type: Enterprise Operational Process
title: Commercial Processes Control PRO-028
description: Canonical governance specification for control PRO-028 in the processes
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-08T08:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-08T08:05:00Z'
sources:
- id: board-processes
  resource: urn:okf:governance:processes:pro-028
  title: Processes Governance Board
  author: Processes Governance Board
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
