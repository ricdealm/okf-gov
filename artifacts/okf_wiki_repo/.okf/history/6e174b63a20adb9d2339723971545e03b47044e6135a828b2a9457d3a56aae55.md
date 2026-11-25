---
type: Data Table Schema
title: Treasury Schemas Control SCH-037
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Schemas Governance Board
  last_modified: '2026-04-10T14:00:00Z'
attester:
  runtime: cel
  expression: policy.retention_days >= 1 && policy.retention_days <= 365
  parameters:
    retention_days: 51
  attester: k2026-risk-board
tags:
- schema
- bigquery
- dataplex
- catalog
- treasury
- sch-037
---

## Treasury Schemas Control SCH-037

Official governance specification for control `SCH-037` in the `schemas` domain.

### Canonical Parameters

* **Control Code:** `SCH-037`
* **Audit Retention Period:** 51 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [KYC Verification Standard](../compliance/kyc_verification_standard.md)
* [Commercial Schemas Control SCH-029](./commercial_schemas_control_029.md)
