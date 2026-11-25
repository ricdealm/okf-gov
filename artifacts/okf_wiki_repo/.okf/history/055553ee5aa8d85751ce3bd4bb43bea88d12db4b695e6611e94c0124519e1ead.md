---
type: Regulatory Compliance Standard
title: Institutional Compliance Control COM-022
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Compliance Governance Board
  last_modified: '2026-04-06T20:00:00Z'
attester:
  runtime: cel
  expression: policy.filing_window_days >= 1 && policy.filing_window_days <= 365
  parameters:
    filing_window_days: 66
  attester: k2026-risk-board
tags:
- compliance
- audit
- kyc
- regulatory
- institutional
- com-022
---

## Institutional Compliance Control COM-022

Official governance specification for control `COM-022` in the `compliance` domain.

### Canonical Parameters

* **Control Code:** `COM-022`
* **Regulatory Filing Window:** 66 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Enterprise Compliance Control COM-014](./enterprise_compliance_control_014.md)
