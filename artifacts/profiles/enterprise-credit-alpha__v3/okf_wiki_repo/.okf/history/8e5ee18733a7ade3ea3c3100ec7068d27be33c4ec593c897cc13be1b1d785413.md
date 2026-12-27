---
type: Operational Runbook Standard
title: Strategic Operations Control OPE-072
description: Canonical governance specification for control OPE-072 in the operations
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-19T08:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-19T08:05:00Z'
sources:
- id: board-operations
  resource: urn:okf:governance:operations:ope-072
  title: Operations Governance Board
  author: Operations Governance Board
  last_modified: '2026-04-19T08:00:00Z'
attester:
  runtime: cel
  expression: policy.escalation_minutes >= 1 && policy.escalation_minutes <= 365
  parameters:
    escalation_minutes: 76
  attester: k2026-risk-board
tags:
- operations
- runbook
- escalation
- sla
- strategic
- ope-072
---

## Strategic Operations Control OPE-072

Official governance specification for control `OPE-072` in the `operations` domain.

### Canonical Parameters

* **Control Code:** `OPE-072`
* **Incident Escalation SLA:** 76 minutes
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Credit Evaluation Process](../processes/credit_evaluation.md)
* [Regional Operations Control OPE-064](./regional_operations_control_064.md)
