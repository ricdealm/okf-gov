---
type: BigQuery Table
title: Stack Overflow Privilege Wiki Posts
description: Contains information about Stack Overflow's privilege wiki posts, detailing
  user capabilities and their requirements.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-02T03:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-02T03:05:00Z'
sources:
- id: posts-privilege-wiki-resource
  resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/posts_privilege_wiki
  title: Stack Overflow posts_privilege_wiki Table
  last_modified: '2026-07-02T03:00:00Z'
tags:
- posts
- privilege
- stackoverflow
- wiki
resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/posts_privilege_wiki
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: tables/posts_privilege_wiki.md
---

This table, part of the [Stack Overflow dataset](../datasets/stackoverflow.md), contains specific posts from the Stack Overflow platform that describe various user privileges. These "privilege wiki" posts detail the capabilities users gain at different reputation levels, such as the ability to edit questions and answers or retag questions without peer review. Each entry in this table represents a single privilege explanation, providing a comprehensive description of the privilege and its implications.

The `posts_privilege_wiki` table is characterized by `post_type_id` equal to `8`, indicating its nature as a wiki post specifically for privileges. It allows users to understand the mechanics of reputation and privileges on the platform.

# Schema

- id: INTEGER
- title: STRING
- body: STRING
    The full HTML content of the privilege wiki post, describing the privilege in detail.
- accepted_answer_id: STRING
- answer_count: STRING
- comment_count: INTEGER
- community_owned_date: STRING
- creation_date: TIMESTAMP
    The date and time when the privilege wiki post was originally created.
- favorite_count: STRING
- last_activity_date: TIMESTAMP
- last_edit_date: TIMESTAMP
    The date and time when the privilege wiki post was last edited.
- last_editor_display_name: STRING
- last_editor_user_id: INTEGER
- owner_display_name: STRING
- owner_user_id: INTEGER
    The ID of the user who owns or created the privilege wiki post.
- parent_id: STRING
- post_type_id: INTEGER
    Always `8` for privilege wiki posts.
- score: INTEGER
- tags: STRING
- view_count: STRING

# Common query patterns

```sql
-- Retrieve all privilege wiki posts
SELECT
    id,
    title,
    body,
    creation_date
  FROM
    `bigquery-public-data.stackoverflow.posts_privilege_wiki`
  WHERE
    post_type_id = 8
  LIMIT 100;
```

```sql
-- Find privilege wiki posts mentioning "edit" in their body
SELECT
    id,
    title,
    creation_date
  FROM
    `bigquery-public-data.stackoverflow.posts_privilege_wiki`
  WHERE
    post_type_id = 8 AND CONTAINS_SUBSTR(body, 'edit');
```

```sql
-- Count the number of privilege wiki posts
SELECT
    COUNT(id) AS privilege_wiki_post_count
  FROM
    `bigquery-public-data.stackoverflow.posts_privilege_wiki`
  WHERE
    post_type_id = 8;
```
