---
type: Operational Runbook Standard
title: Regional Operations Control OPE-064
description: Canonical governance specification for control OPE-064 in the operations
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-17T08:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-17T08:05:00Z'
sources:
- id: board-operations
  resource: urn:okf:governance:operations:ope-064
  title: Operations Governance Board
  author: Operations Governance Board
  last_modified: '2026-04-17T08:00:00Z'
attester:
  runtime: cel
  expression: policy.escalation_minutes >= 1 && policy.escalation_minutes <= 365
  parameters:
    escalation_minutes: 168
  attester: k2026-risk-board
tags:
- operations
- runbook
- escalation
- sla
- regional
- ope-064
---

## Regional Operations Control OPE-064

Official governance specification for control `OPE-064` in the `operations` domain.

### Canonical Parameters

* **Control Code:** `OPE-064`
* **Incident Escalation SLA:** 168 minutes
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Credit Evaluation Process](../processes/credit_evaluation.md)
* [Syndicated Operations Control OPE-056](./syndicated_operations_control_056.md)
