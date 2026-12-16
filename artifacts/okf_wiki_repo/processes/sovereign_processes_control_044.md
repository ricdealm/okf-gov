---
type: Enterprise Operational Process
title: Sovereign Processes Control PRO-044
description: Canonical governance specification for control PRO-044 in the processes
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-12T08:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-12T08:05:00Z'
sources:
- id: board-processes
  resource: urn:okf:governance:processes:pro-044
  title: Processes Governance Board
  author: Processes Governance Board
  last_modified: '2026-04-12T08:00:00Z'
attester:
  runtime: cel
  expression: policy.max_review_days >= 1 && policy.max_review_days <= 365
  parameters:
    max_review_days: 128
  attester: k2026-risk-board
tags:
- process
- underwriting
- workflow
- governance
- sovereign
- pro-044
---

## Sovereign Processes Control PRO-044

Official governance specification for control `PRO-044` in the `processes` domain.

### Canonical Parameters

* **Control Code:** `PRO-044`
* **Maximum Review Window:** 128 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Treasury Processes Control PRO-036](./treasury_processes_control_036.md)
