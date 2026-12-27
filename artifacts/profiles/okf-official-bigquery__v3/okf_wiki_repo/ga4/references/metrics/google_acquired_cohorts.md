---
type: Reference
title: Google Acquired Cohorts Metric
description: Builds an audience of users acquired in a specific time-window cohort
  filtered by Google campaign source.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-06-01T13:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-06-01T13:05:00Z'
sources:
- id: sample_queries
  resource: https://support.google.com/analytics/answer/9037342
  title: Sample queries for audiences based on BigQuery data - Analytics Help
  last_modified: '2026-06-01T13:00:00Z'
tags:
- audience
- cohorts
- ga4
- metric
resource: https://support.google.com/analytics/answer/9037342
x-okf-upstream-bundle: ga4
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/metrics/google_acquired_cohorts.md
---

Builds an audience composed of users acquired last week through Google campaigns (cohorts with specific campaign filters).

# Schema
This reference describes a query pattern and does not map to a single database schema.

# Common query patterns

```sql
/**
 * Builds an audience composed of users acquired last week
 * through Google campaigns, i.e., cohorts with filters.
 *
 * Cohort is defined as users acquired last week, i.e. between 7 - 14
 * days ago. The cohort filter is for users acquired through a direct
 * campaign.
 */
 
SELECT
  COUNT(DISTINCT user_id) AS users_acquired_through_google_count
FROM
  `YOUR_TABLE.events_*`
WHERE
  event_name = 'first_open'
  -- Cohort: opened app 1-2 weeks ago. One week of cohort, aka. weekly.
  AND event_timestamp >
      UNIX_MICROS(TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 14 DAY))
  AND event_timestamp <
      UNIX_MICROS(TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY))
  -- Cohort filter: users acquired through 'google' source.
  AND traffic_source.source = 'google'
  AND _TABLE_SUFFIX BETWEEN '20180501' AND '20240131';
```
[^sample_queries]

[^sample_queries]: [Google Analytics Help: Sample queries for audiences based on BigQuery data](https://support.google.com/analytics/answer/9037342)
