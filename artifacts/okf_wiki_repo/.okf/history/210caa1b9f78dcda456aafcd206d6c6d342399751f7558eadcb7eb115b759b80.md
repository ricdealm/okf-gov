---
type: Regulatory Compliance Standard
title: Treasury Compliance Control COM-038
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Compliance Governance Board
  last_modified: '2026-04-10T20:00:00Z'
attester:
  runtime: cel
  expression: policy.filing_window_days >= 1 && policy.filing_window_days <= 365
  parameters:
    filing_window_days: 62
  attester: k2026-risk-board
tags:
- compliance
- audit
- kyc
- regulatory
- treasury
- com-038
---

## Treasury Compliance Control COM-038

Official governance specification for control `COM-038` in the `compliance` domain.

### Canonical Parameters

* **Control Code:** `COM-038`
* **Regulatory Filing Window:** 62 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Commercial Compliance Control COM-030](./commercial_compliance_control_030.md)
