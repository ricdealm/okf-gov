---
type: Enterprise Risk Policy
title: Underwriting Risk Matrix
description: Enterprise DSCR and collateral coverage floors for revolving credit facilities.
status: stable
stale_after: '2027-01-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-01-15T09:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-01-15T09:05:00Z'
sources:
- id: risk-committee-2026
  resource: https://enterprise.example.com/risk/underwriting-standard-2026
  title: Enterprise Risk Committee Standard
  author: team:enterprise-risk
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

Official enterprise risk thresholds governing corporate revolving facilities[^risk-committee-2026].

### Corporate Risk Thresholds

* **Minimum Debt-Service Coverage Ratio (DSCR):** 1.50
* **Collateral Coverage Requirement:** 110% of drawn facility
* **Exposure Ledger Table:** Persisted in [Credit Exposure Table Schema](../schemas/credit_exposure_table.md)
* **Applicable Policy:** Governs [Platinum Corporate Credit Line Terms](../policies/credit_tier_platinum.md)
