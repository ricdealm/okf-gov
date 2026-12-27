---
type: Reference
title: Bad Question Flag Ratio
description: Calculates the ratio of spam and offensive flags (VoteTypeId 4 and 12)
  to overall votes/flags.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-01T17:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-01T17:05:00Z'
sources:
- id: meta_schema_doc
  resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
  title: Database schema documentation for the public data dump and SEDE
  last_modified: '2026-07-01T17:00:00Z'
tags:
- metric
- moderation
- votes
resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/metrics/bad_question_flag_ratio.md
---

# bad_question_flag_ratio

The bad question flag ratio measures the proportion of total flags cast on questions that are categorized as spam or offensive flags. This metric is a useful signal for tracking spam attack waves or highly inappropriate content trends.

## Formula

```sql
SAFE_DIVIDE(
  COUNTIF(VoteTypeId IN (4, 12)),
  COUNT(Id)
)
```

[^meta_schema_doc]: Formulas sourced and derived from the `VoteTypeId` categories (4 = Offensive, 12 = Spam) documented in [Database Schema Documentation](https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede).
