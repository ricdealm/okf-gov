---
type: Regulatory Compliance Standard
title: Sovereign Compliance Control COM-046
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Compliance Governance Board
  last_modified: '2026-04-12T20:00:00Z'
attester:
  runtime: cel
  expression: policy.filing_window_days >= 1 && policy.filing_window_days <= 365
  parameters:
    filing_window_days: 150
  attester: k2026-risk-board
tags:
- compliance
- audit
- kyc
- regulatory
- sovereign
- com-046
---

## Sovereign Compliance Control COM-046

Official governance specification for control `COM-046` in the `compliance` domain.

### Canonical Parameters

* **Control Code:** `COM-046`
* **Regulatory Filing Window:** 150 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Treasury Compliance Control COM-038](./treasury_compliance_control_038.md)
