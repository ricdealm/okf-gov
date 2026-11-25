---
type: Enterprise Operational Process
title: Strategic Processes Control PRO-068
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Processes Governance Board
  last_modified: '2026-04-18T08:00:00Z'
attester:
  runtime: cel
  expression: policy.max_review_days >= 1 && policy.max_review_days <= 365
  parameters:
    max_review_days: 32
  attester: k2026-risk-board
tags:
- process
- underwriting
- workflow
- governance
- strategic
- pro-068
---

## Strategic Processes Control PRO-068

Official governance specification for control `PRO-068` in the `processes` domain.

### Canonical Parameters

* **Control Code:** `PRO-068`
* **Maximum Review Window:** 32 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Regional Processes Control PRO-060](./regional_processes_control_060.md)
