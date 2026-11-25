---
type: Data Table Schema
title: Enterprise Schemas Control SCH-013
status: active
stale_after: '2027-06-01T00:00:00Z'
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
sources:
- author: Schemas Governance Board
  last_modified: '2026-04-04T14:00:00Z'
attester:
  runtime: cel
  expression: policy.retention_days >= 1 && policy.retention_days <= 365
  parameters:
    retention_days: 147
  attester: k2026-risk-board
tags:
- schema
- bigquery
- dataplex
- catalog
- enterprise
- sch-013
---

## Enterprise Schemas Control SCH-013

Official governance specification for control `SCH-013` in the `schemas` domain.

### Canonical Parameters

* **Control Code:** `SCH-013`
* **Audit Retention Period:** 147 days
* **Review Cadence:** Quarterly steward attestation

### Related References

* [KYC Verification Standard](../compliance/kyc_verification_standard.md)
* [Platinum Schemas Control SCH-005](./platinum_schemas_control_005.md)
