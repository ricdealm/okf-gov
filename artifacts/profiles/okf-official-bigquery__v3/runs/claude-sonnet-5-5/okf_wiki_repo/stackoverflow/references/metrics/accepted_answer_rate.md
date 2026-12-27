---
type: Reference
title: Accepted Answer Rate
description: The proportion of questions that have an accepted answer.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-01T16:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-01T16:05:00Z'
sources:
- id: meta_schema_doc
  resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
  title: Database schema documentation for the public data dump and SEDE
  last_modified: '2026-07-01T16:00:00Z'
tags:
- community
- metric
- posts
resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/metrics/accepted_answer_rate.md
---

# accepted_answer_rate

The accepted answer rate measures the proportion of questions that have a resolved and accepted answer. It is a core community-health KPI indicating question resolution efficiency.

## Formula

```sql
SAFE_DIVIDE(
  COUNT(AcceptedAnswerId),
  COUNT(Id)
)
```

[^meta_schema_doc]: Formulas sourced and derived from the `posts_questions` and `stackoverflow_posts` schema documented in [Database Schema Documentation](https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede).
