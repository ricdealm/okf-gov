---
type: Enterprise Operational Process
title: Syndicated Processes Control PRO-052
description: Canonical governance specification for control PRO-052 in the processes
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-14T08:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-14T08:05:00Z'
sources:
- id: board-processes
  resource: urn:okf:governance:processes:pro-052
  title: Processes Governance Board
  author: Processes Governance Board
  last_modified: '2026-04-14T08:00:00Z'
attester:
  runtime: cel
  expression: policy.max_review_days >= 1 && policy.max_review_days <= 365
  parameters:
    max_review_days: 36
  attester: k2026-risk-board
tags:
- process
- underwriting
- workflow
- governance
- syndicated
- pro-052
---

## Syndicated Processes Control PRO-052

Official governance specification for control `PRO-052` in the `processes` domain.

### Canonical Parameters

* **Control Code:** `PRO-052`
* **Maximum Review Window:** 36 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Sovereign Processes Control PRO-044](./sovereign_processes_control_044.md)
