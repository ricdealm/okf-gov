---
type: Data Table Schema
title: Credit Exposure Table Schema
resource: https://enterprise.example.com/catalog/schemas/credit_exposure_table
canonical_domain: enterprise.example.com
tags:
- schema
- bigquery
- dataplex
- credit-exposure
epistemic_status: asserted
status: active
generated: ingestion-skill-v1.2
verified: risk-governance-committee@enterprise.example.com
stale_after: '2027-06-01T00:00:00Z'
sources:
- author: Data Governance Team
  last_modified: '2026-03-10T12:00:00Z'
  license: Internal-Canonical
attester:
  runtime: cel
  expression: policy.primary_key == 'facility_id' && policy.partition_field == 'as_of_date'
  parameters:
    primary_key: facility_id
    partition_field: as_of_date
  executor: cel-python-runner
  attester: did:web:enterprise.example.com#k2026-risk-board
content_sha256: 8f95d2e9145ff29102627c3474371755064a8baea83a893819377640d9a0113e
last_delta_id: delta-2026-03-10-0041
x_dataplex_custom:
  catalog_project: okf-prod-catalog
  retention_days: 2555
---

# Credit Exposure Table Schema

## Table Columns & Join Keys
- **Table FQN:** `enterprise_dw.risk.credit_exposure_v2`
- **Primary Key:** `facility_id` (STRING)
- **Liquidity Metric Column:** `reported_liquidity_ratio` (NUMERIC)
- **Risk Linkage:** Joined with [Underwriting Risk Matrix](../risk/underwriting_matrix.md).
