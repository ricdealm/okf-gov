---
type: BigQuery Table
title: Posts Moderator Nomination
description: Contains posts related to moderator nominations on the Stack Overflow
  platform.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-02T01:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-02T01:05:00Z'
sources:
- id: posts-moderator-nomination-table
  resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/posts_moderator_nomination
  title: 'BigQuery Table: posts_moderator_nomination'
  last_modified: '2026-07-02T01:00:00Z'
tags:
- moderator
- nomination
- posts
- stackoverflow
resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/posts_moderator_nomination
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: tables/posts_moderator_nomination.md
---

This table stores posts that represent moderator nominations within the Stack Overflow community. Each row corresponds to a single nomination post, typically detailing why an individual should be considered for a moderator role. These posts are characterized by `post_type_id = 6`. The table includes information such as the post's content (`body`), creation date, and the user who owns the post.

# Schema

- `id` (INTEGER): Unique identifier for the post.
- `title` (STRING): The title of the post.
- `body` (STRING): The main content of the moderator nomination post.
- `accepted_answer_id` (STRING)
- `answer_count` (STRING)
- `comment_count` (INTEGER): The number of comments on the post.
- `community_owned_date` (TIMESTAMP)
- `creation_date` (TIMESTAMP): The date and time the post was created.
- `favorite_count` (STRING)
- `last_activity_date` (TIMESTAMP)
- `last_edit_date` (TIMESTAMP)
- `last_editor_display_name` (STRING)
- `last_editor_user_id` (INTEGER)
- `owner_display_name` (STRING)
- `owner_user_id` (INTEGER): The ID of the user who owns the post.
- `parent_id` (STRING)
- `post_type_id` (INTEGER): Indicates the type of post; `6` for moderator nominations.
- `score` (INTEGER): The score of the post.
- `tags` (STRING): Tags associated with the post.
- `view_count` (STRING)

# Common query patterns

```sql
SELECT
  id,
  creation_date,
  owner_user_id,
  body
FROM
  `bigquery-public-data.stackoverflow.posts_moderator_nomination`
WHERE
  creation_date >= '2020-01-01'
LIMIT 100;
```
