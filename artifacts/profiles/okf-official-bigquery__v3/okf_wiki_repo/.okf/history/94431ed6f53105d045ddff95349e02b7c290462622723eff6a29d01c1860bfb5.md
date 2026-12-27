---
type: BigQuery Table
title: Stack Overflow Votes
description: Records all votes cast on Stack Overflow posts.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-02T11:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-02T11:05:00Z'
sources:
- id: bq-table
  resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/votes
  title: 'BigQuery Table: votes'
  last_modified: '2026-07-02T11:00:00Z'
- id: meta_schema_doc
  resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
  title: Database schema documentation for the public data dump and SEDE
  last_modified: '2026-07-02T11:00:00Z'
tags:
- community
- posts
- stack overflow
- votes
resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/votes
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: tables/votes.md
---

This table contains all individual votes cast on posts within the Stack Overflow community. Each row represents a single vote, linking it to the specific post and capturing the type of vote and when it occurred. The `vote_type_id` column can be joined with a dimension table to decode the meaning of the vote (e.g., upvote, downvote, favorite).

For a detailed catalog of the `vote_type_id` column values, see the [Vote Types Reference](../references/vote_types.md). [^meta_schema_doc]

# Schema

*   `id`: Unique identifier for the vote.
*   `creation_date`: The date and time when the vote was cast. (Note: Time information is truncated to `00:00:00` for privacy). [^meta_schema_doc]
*   `post_id`: The identifier of the post that received the vote. This can be joined with the `id` column in tables such as [posts_questions](posts_questions.md) or [posts_answers](posts_answers.md) to get details about the voted post.
*   `vote_type_id`: The type of vote cast (e.g., upvote, downvote, favorite). See [Vote Types Reference](../references/vote_types.md). [^meta_schema_doc]

# Common query patterns

To count the total number of upvotes for a specific post:
```sql
SELECT
    count(*) AS upvotes
  FROM
    `bigquery-public-data.stackoverflow.votes`
  WHERE
    post_id = 12345 -- Replace with an actual post ID
    AND vote_type_id = 2 -- Assuming '2' represents an upvote
```

To find the top 10 most voted posts by total votes:
```sql
SELECT
    post_id,
    count(*) AS total_votes
  FROM
    `bigquery-public-data.stackoverflow.votes`
  GROUP BY
    post_id
  ORDER BY
    total_votes DESC
  LIMIT 10
```

To see the distribution of vote types:
```sql
SELECT
    vote_type_id,
    count(*) AS vote_count
  FROM
    `bigquery-public-data.stackoverflow.votes`
  GROUP BY
    vote_type_id
  ORDER BY
    vote_count DESC
```

# Metrics

- [Bad Question Flag Ratio](../references/metrics/bad_question_flag_ratio.md) — Calculates the ratio of spam and offensive flags on questions. [^meta_schema_doc]

# Joins

- [posts](../references/joins/posts__votes.md) — join on `post_id` ↔ `id` to associate vote actions with questions, answers, and other post types. [^meta_schema_doc]

[^meta_schema_doc]: Sourced from [Database Schema Documentation](https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede) on Meta Stack Exchange.
