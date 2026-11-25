---
type: Data Table Schema
title: Commercial Schemas Control SCH-029
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Schemas Governance Board
  last_modified: '2026-04-08T14:00:00Z'
attester:
  runtime: cel
  expression: policy.retention_days >= 1 && policy.retention_days <= 365
  parameters:
    retention_days: 143
  attester: k2026-risk-board
tags:
- schema
- bigquery
- dataplex
- catalog
- commercial
- sch-029
---

## Commercial Schemas Control SCH-029

Official governance specification for control `SCH-029` in the `schemas` domain.

### Canonical Parameters

* **Control Code:** `SCH-029`
* **Audit Retention Period:** 143 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [KYC Verification Standard](../compliance/kyc_verification_standard.md)
* [Institutional Schemas Control SCH-021](./institutional_schemas_control_021.md)
