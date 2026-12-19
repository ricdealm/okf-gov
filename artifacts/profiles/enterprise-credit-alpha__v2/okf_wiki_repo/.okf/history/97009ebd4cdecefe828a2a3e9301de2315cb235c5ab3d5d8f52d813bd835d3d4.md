---
type: Operational Runbook Standard
title: Institutional Operations Control OPE-024
description: Canonical governance specification for control OPE-024 in the operations
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-07T08:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-07T08:05:00Z'
sources:
- id: board-operations
  resource: urn:okf:governance:operations:ope-024
  title: Operations Governance Board
  author: Operations Governance Board
  last_modified: '2026-04-07T08:00:00Z'
attester:
  runtime: cel
  expression: policy.escalation_minutes >= 1 && policy.escalation_minutes <= 365
  parameters:
    escalation_minutes: 88
  attester: k2026-risk-board
tags:
- operations
- runbook
- escalation
- sla
- institutional
- ope-024
---

## Institutional Operations Control OPE-024

Official governance specification for control `OPE-024` in the `operations` domain.

### Canonical Parameters

* **Control Code:** `OPE-024`
* **Incident Escalation SLA:** 88 minutes
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Credit Evaluation Process](../processes/credit_evaluation.md)
* [Enterprise Operations Control OPE-016](./enterprise_operations_control_016.md)
