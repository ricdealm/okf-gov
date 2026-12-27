---
type: Reference
title: Frequently Active Users Metric
description: Builds an audience of users active on at least N of the last M days.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-06-01T12:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-06-01T12:05:00Z'
sources:
- id: sample_queries
  resource: https://support.google.com/analytics/answer/9037342
  title: Sample queries for audiences based on BigQuery data - Analytics Help
  last_modified: '2026-06-01T12:00:00Z'
tags:
- audience
- frequent-actives
- ga4
- metric
resource: https://support.google.com/analytics/answer/9037342
x-okf-upstream-bundle: ga4
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/metrics/frequently_active_users.md
---

Builds an audience of Frequently Active Users, defined as users who have logged at least one event with the event parameter `engagement_time_msec > 0` on N of the last M days, where M > N (for example, on at least 4 of the last 10 days).

# Schema
This reference describes a query pattern and does not map to a single database schema.

# Common query patterns

```sql
/**
 * Builds an audience of Frequently Active Users.
 *
 * Frequently Active Users = users who have logged at least one
 * event with event param engagement_time_msec > 0 on N of 
 * the last M days where M > N.
 */
 
SELECT
  COUNT(DISTINCT user_id) AS frequent_active_users_count
FROM
  (
    SELECT
      user_id,
      COUNT(DISTINCT event_date)
    FROM
      `YOUR_TABLE.events_*` AS T
    CROSS JOIN
      T.event_params
    WHERE
      event_params.key = 'engagement_time_msec' AND event_params.value.int_value > 0
      -- User engagement in the last M = 10 days.
      AND event_timestamp >
          UNIX_MICROS(TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 10 DAY))
      AND _TABLE_SUFFIX BETWEEN '20180521' AND '20240131'
    GROUP BY 1
    -- Having engaged in at least N = 4 days.
    HAVING COUNT(event_date) >= 4
  );
```
[^sample_queries]

[^sample_queries]: [Google Analytics Help: Sample queries for audiences based on BigQuery data](https://support.google.com/analytics/answer/9037342)
