---
type: Data Table Schema
title: Credit Exposure Table Schema
description: Canonical BigQuery analytical schema for corporate credit facility exposure
  tracking.
status: stable
stale_after: '2027-06-01T00:00:00Z'
generated:
  by: okf-gov-ingestion-skill/0.5
  at: '2026-03-10T12:00:00Z'
verified:
- by: human:risk-steward
  at: '2026-03-10T12:05:00Z'
sources:
- id: dataplex-catalog
  resource: https://enterprise.example.com/catalog/credit_exposure_v2
  title: Dataplex Credit Exposure Schema Registry
  author: team:data-governance
  last_modified: '2026-03-10T12:00:00Z'
attester:
  runtime: cel
  expression: policy.primary_key == 'facility_id' && policy.partition_field == 'as_of_date'
  parameters:
    primary_key: facility_id
    partition_field: as_of_date
  attester: k2026-risk-board
tags:
- schema
- bigquery
- dataplex
- credit-exposure
x-dataplex-custom:
  catalog_project: okf-prod-catalog
  retention_days: 2555
---

## Credit Exposure Table Schema

Canonical analytical schema for corporate credit facility exposure tracking[^dataplex-catalog].

### Table Columns & Join Keys

* **Table FQN:** `enterprise_dw.risk.credit_exposure_v2`
* **Primary Key:** `facility_id` (STRING)
* **Liquidity Metric Column:** `reported_liquidity_ratio` (NUMERIC)
* **Risk Linkage:** Joined with [Underwriting Risk Matrix](../risk/underwriting_matrix.md)
