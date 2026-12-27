---
type: Reference
title: Posts ↔ Votes Join
description: Join path between the votes and posts tables.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-01T14:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-01T14:05:00Z'
sources:
- id: meta_schema_doc
  resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
  title: Database schema documentation for the public data dump and SEDE
  last_modified: '2026-07-01T14:00:00Z'
tags:
- join
- posts
- votes
resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/joins/posts__votes.md
---

# posts ↔ votes

Join relationship between the votes table and the posts tables.

```sql
ON votes.post_id = posts.id
```

## Usage

Use this join path to associate individual votes, flags, and favorites with their target posts (questions, answers, or moderator nominations).

[^meta_schema_doc]: Verified from [Database Schema Documentation](https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede) on Meta Stack Exchange.
