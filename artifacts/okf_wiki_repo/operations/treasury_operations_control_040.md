---
type: Operational Runbook Standard
title: Treasury Operations Control OPE-040
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Operations Governance Board
  last_modified: '2026-04-11T08:00:00Z'
attester:
  runtime: cel
  expression: policy.escalation_minutes >= 1 && policy.escalation_minutes <= 365
  parameters:
    escalation_minutes: 84
  attester: k2026-risk-board
tags:
- operations
- runbook
- escalation
- sla
- treasury
- ope-040
---

## Treasury Operations Control OPE-040

Official governance specification for control `OPE-040` in the `operations` domain.

### Canonical Parameters

* **Control Code:** `OPE-040`
* **Incident Escalation SLA:** 84 minutes
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Credit Evaluation Process](../processes/credit_evaluation.md)
* [Commercial Operations Control OPE-032](./commercial_operations_control_032.md)
