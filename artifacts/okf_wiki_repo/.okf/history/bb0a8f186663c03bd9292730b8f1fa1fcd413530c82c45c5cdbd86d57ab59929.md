---
type: Enterprise Risk Policy
title: Underwriting Risk Matrix
status: active
stale_after: '2027-01-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Enterprise Risk Committee
  last_modified: '2026-01-15T09:00:00Z'
attester:
  runtime: cel
  expression: policy.min_dscr >= 1.2 && policy.collateral_coverage_pct >= 100
  parameters:
    min_dscr: 1.5
    collateral_coverage_pct: 110
  attester: k2026-risk-board
tags:
- risk
- underwriting
- dscr
- collateral
---

## Underwriting Risk Matrix

Official enterprise risk thresholds governing corporate revolving facilities.

### Corporate Risk Thresholds

* **Minimum Debt-Service Coverage Ratio (DSCR):** 1.50
* **Collateral Coverage Requirement:** 110% of drawn facility
* **Exposure Ledger Table:** Persisted in [Credit Exposure Table Schema](../schemas/credit_exposure_table.md)
* **Applicable Policy:** Governs [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
