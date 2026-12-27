---
type: BigQuery Table
title: Stack Overflow Posts (Deprecated)
description: A deprecated table containing Stack Overflow posts. Use the posts_answers
  or posts_questions tables instead.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-02T08:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-02T08:05:00Z'
sources:
- id: stackoverflow-posts-table
  resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/stackoverflow_posts
  title: Deprecated Stack Overflow Posts Table
  last_modified: '2026-07-02T08:00:00Z'
tags:
- deprecated
- posts
- stackoverflow
resource: https://bigquery.googleapis.com/v2/projects/bigquery-public-data/datasets/stackoverflow/tables/stackoverflow_posts
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: tables/stackoverflow_posts.md
---

This table, `stackoverflow_posts`, contains a comprehensive collection of posts from Stack Overflow. Each row represents a single post, which can be a question, an answer, or another type of post. Key information includes the post's title, body, creation date, score, and associated tags.

**WARNING:** This table is **deprecated** and should not be used for new development or analysis. For up-to-date and more specialized data, please use the individual post type tables, specifically [posts_questions](posts_questions.md) for questions and [posts_answers](posts_answers.md) for answers.

# Schema
The `stackoverflow_posts` table contains the following fields:

*   `id`: `INTEGER` (REQUIRED) - Unique identifier for the post.
*   `title`: `STRING` - The title of the post (e.g., for questions).
*   `body`: `STRING` - The main content of the post.
*   `accepted_answer_id`: `INTEGER` - The ID of the accepted answer, if applicable.
*   `answer_count`: `INTEGER` - Number of answers to a question.
*   `comment_count`: `INTEGER` - Number of comments on the post.
*   `community_owned_date`: `TIMESTAMP` - Date when the post became community owned.
*   `creation_date`: `TIMESTAMP` - Date and time the post was created.
*   `favorite_count`: `INTEGER` - Number of times the post has been favorited.
*   `last_activity_date`: `TIMESTAMP` - Last date of activity on the post.
*   `last_edit_date`: `TIMESTAMP` - Last date the post was edited.
*   `last_editor_display_name`: `STRING` - Display name of the last editor.
*   `last_editor_user_id`: `INTEGER` - User ID of the last editor.
*   `owner_display_name`: `STRING` - Display name of the post owner.
*   `owner_user_id`: `INTEGER` - User ID of the post owner.
*   `parent_id`: `INTEGER` - For answers, the ID of the question it answers.
*   `post_type_id`: `INTEGER` - Type of the post (e.g., 1 for Question, 2 for Answer).
*   `score`: `INTEGER` - The current score of the post.
*   `tags`: `STRING` - Tags associated with the post, typically for questions (e.g., `<python><django>`).
*   `view_count`: `INTEGER` - Number of times the post has been viewed.

# Common query patterns

```sql
-- DANGER: This table is deprecated. Do not use for new queries.
-- Example of selecting basic post information (for historical context only).
SELECT
    id,
    title,
    creation_date,
    score,
    tags
FROM
    `bigquery-public-data.stackoverflow.stackoverflow_posts`
WHERE
    creation_date BETWEEN '2016-01-01' AND '2016-01-31'
LIMIT 100;
```
