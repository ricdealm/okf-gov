---
type: Reference
title: Posts Answers ↔ Posts Questions Join
description: Join path between posts_answers and posts_questions tables.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-01T15:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-01T15:05:00Z'
sources:
- id: meta_schema_doc
  resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
  title: Database schema documentation for the public data dump and SEDE
  last_modified: '2026-07-01T15:00:00Z'
tags:
- answers
- join
- posts
- questions
resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/joins/posts_answers__posts_questions.md
---

# posts_answers ↔ posts_questions

Join relationship between Stack Overflow questions and their answers.

```sql
ON posts_answers.parent_id = posts_questions.id
```

## Usage

Use this join path to correlate answers directly back to their parent questions to aggregate answer counts, verify metrics like Accepted Answer rate, or compare question/answer scores.

[^meta_schema_doc]: Verified from [Database Schema Documentation](https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede) on Meta Stack Exchange.
