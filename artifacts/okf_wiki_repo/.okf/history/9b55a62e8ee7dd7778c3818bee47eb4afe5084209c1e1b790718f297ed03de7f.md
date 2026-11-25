---
type: Enterprise Operational Process
title: Platinum Processes Control PRO-004
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Processes Governance Board
  last_modified: '2026-04-02T08:00:00Z'
attester:
  runtime: cel
  expression: policy.max_review_days >= 1 && policy.max_review_days <= 365
  parameters:
    max_review_days: 48
  attester: k2026-risk-board
tags:
- process
- underwriting
- workflow
- governance
- platinum
- pro-004
---

## Platinum Processes Control PRO-004

Official governance specification for control `PRO-004` in the `processes` domain.

### Canonical Parameters

* **Control Code:** `PRO-004`
* **Maximum Review Window:** 48 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
* [Credit Evaluation Process](./credit_evaluation.md)
