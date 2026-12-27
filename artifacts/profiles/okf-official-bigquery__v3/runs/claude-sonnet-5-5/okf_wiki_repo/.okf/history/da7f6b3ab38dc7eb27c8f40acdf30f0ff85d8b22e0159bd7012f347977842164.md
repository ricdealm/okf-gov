---
type: Reference
title: Acquired Users Metric
description: Builds an audience of users acquired via a specific Source, Medium, and
  Campaign name.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-06-01T11:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-06-01T11:05:00Z'
sources:
- id: sample_queries
  resource: https://support.google.com/analytics/answer/9037342
  title: Sample queries for audiences based on BigQuery data - Analytics Help
  last_modified: '2026-06-01T11:00:00Z'
tags:
- acquired-users
- audience
- ga4
- metric
resource: https://support.google.com/analytics/answer/9037342
x-okf-upstream-bundle: ga4
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/metrics/acquired_users.md
---

Builds an audience of Acquired Users, defined as users who were acquired via a specific marketing campaign source, medium, and name.

# Schema
This reference describes a query pattern and does not map to a single database schema.

# Common query patterns

```sql
/**
 * Builds an audience of Acquired Users.
 *
 * Acquired Users = users who were acquired via some Source/Medium/Campaign.
 */
 
SELECT
  COUNT(DISTINCT user_id) AS acquired_users_count
FROM
  `YOUR_TABLE.events_*`
WHERE
  traffic_source.source = 'google'
  AND traffic_source.medium = 'cpc'
  AND traffic_source.name = 'VTA-Test-Android'
  AND _TABLE_SUFFIX BETWEEN '20180521' AND '20240131';
```
[^sample_queries]

[^sample_queries]: [Google Analytics Help: Sample queries for audiences based on BigQuery data](https://support.google.com/analytics/answer/9037342)
