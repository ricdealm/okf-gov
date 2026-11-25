---
type: Regulatory Compliance Standard
title: Syndicated Compliance Control COM-054
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Compliance Governance Board
  last_modified: '2026-04-14T20:00:00Z'
attester:
  runtime: cel
  expression: policy.filing_window_days >= 1 && policy.filing_window_days <= 365
  parameters:
    filing_window_days: 58
  attester: k2026-risk-board
tags:
- compliance
- audit
- kyc
- regulatory
- syndicated
- com-054
---

## Syndicated Compliance Control COM-054

Official governance specification for control `COM-054` in the `compliance` domain.

### Canonical Parameters

* **Control Code:** `COM-054`
* **Regulatory Filing Window:** 58 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
* [Sovereign Compliance Control COM-046](./sovereign_compliance_control_046.md)
