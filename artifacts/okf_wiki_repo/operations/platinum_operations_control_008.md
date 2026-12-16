---
type: Operational Runbook Standard
title: Platinum Operations Control OPE-008
description: Canonical governance specification for control OPE-008 in the operations
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-03T08:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-03T08:05:00Z'
sources:
- id: board-operations
  resource: urn:okf:governance:operations:ope-008
  title: Operations Governance Board
  author: Operations Governance Board
  last_modified: '2026-04-03T08:00:00Z'
attester:
  runtime: cel
  expression: policy.escalation_minutes >= 1 && policy.escalation_minutes <= 365
  parameters:
    escalation_minutes: 92
  attester: k2026-risk-board
tags:
- operations
- runbook
- escalation
- sla
- platinum
- ope-008
---

## Platinum Operations Control OPE-008

Official governance specification for control `OPE-008` in the `operations` domain.

### Canonical Parameters

* **Control Code:** `OPE-008`
* **Incident Escalation SLA:** 92 minutes
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Credit Evaluation Process](../processes/credit_evaluation.md)
