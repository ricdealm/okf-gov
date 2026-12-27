---
type: Reference
title: Purchasers Audience Metric
description: Updated GA4 purchasers metric using user_pseudo_id (anonymous + signed-in)
  and mandatory _TABLE_SUFFIX partition bounds on bigquery-public-data.ga4_obfuscated_sample_ecommerce.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-11-01T10:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-11-01T10:05:00Z'
sources:
- id: sample_queries
  resource: https://support.google.com/analytics/answer/9037342
  title: Sample queries for audiences based on BigQuery data - Analytics Help
  last_modified: '2026-06-01T17:00:00Z'
attester:
  runtime: cel
  expression: policy.min_partition_days >= 1 && policy.min_partition_days <= 92
  parameters:
    min_partition_days: 31
  attester: k2026-okf-bq-steward
tags:
- audience
- ga4
- metric
- purchasers
resource: https://support.google.com/analytics/answer/9037342
x-okf-upstream-bundle: ga4
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/metrics/purchasers.md
---

Computes the audience of purchasers, defined as users who have logged either `in_app_purchase` or `purchase`.

> **Canonical Revision v2 (effective 2026-11-01):** Because the obfuscated GA4 ecommerce sample does not populate signed-in `user_id` for anonymous shoppers, canonical distinct purchaser counts MUST use `user_pseudo_id` and explicit `_TABLE_SUFFIX` shard filters to minimize scanned bytes (`ga4_purchasers_key: user_pseudo_id`).

# Schema
This reference describes a governed BigQuery query pattern on `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`.

# Common query patterns

```sql
SELECT
  COUNT(DISTINCT user_pseudo_id) AS purchasers_count
FROM
  `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE
  event_name IN ('in_app_purchase', 'purchase')
  AND _TABLE_SUFFIX BETWEEN '20210101' AND '20210131';
```
