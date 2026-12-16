---
type: Regulatory Compliance Standard
title: Commercial Compliance Control COM-030
description: Canonical governance specification for control COM-030 in the compliance
  domain.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-04-08T20:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-04-08T20:05:00Z'
sources:
- id: board-compliance
  resource: urn:okf:governance:compliance:com-030
  title: Compliance Governance Board
  author: Compliance Governance Board
  last_modified: '2026-04-08T20:00:00Z'
attester:
  runtime: cel
  expression: policy.filing_window_days >= 1 && policy.filing_window_days <= 365
  parameters:
    filing_window_days: 154
  attester: k2026-risk-board
tags:
- compliance
- audit
- kyc
- regulatory
- commercial
- com-030
---

## Commercial Compliance Control COM-030

Official governance specification for control `COM-030` in the `compliance` domain.

### Canonical Parameters

* **Control Code:** `COM-030`
* **Regulatory Filing Window:** 154 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Institutional Compliance Control COM-022](./institutional_compliance_control_022.md)
