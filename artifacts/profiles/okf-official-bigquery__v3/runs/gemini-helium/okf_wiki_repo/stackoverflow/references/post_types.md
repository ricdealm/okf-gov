---
type: Reference
title: Post Types Reference
description: Enum lookup values for the PostTypeId column in Stack Overflow posts
  tables.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-07-01T18:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-07-01T18:05:00Z'
sources:
- id: meta_schema_doc
  resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
  title: Database schema documentation for the public data dump and SEDE
  last_modified: '2026-07-01T18:00:00Z'
- id: meta_post_types
  resource: https://meta.stackexchange.com/questions/99265/meaning-of-values-for-posttypeid-in-data-explorer-or-in-data-dump
  title: Meaning of Values for PostTypeId in data explorer or in data-dump
  last_modified: '2026-07-01T18:00:00Z'
tags:
- enum
- lookup
- posts
resource: https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede
x-okf-upstream-bundle: stackoverflow
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/post_types.md
---

# Post Types Reference

A lookup catalog defining the meaning of the `PostTypeId` attribute used in the primary `posts_answers`, `posts_questions`, `posts_moderator_nomination`, `posts_orphaned_tag_wiki`, `posts_privilege_wiki`, `posts_tag_wiki`, `posts_tag_wiki_excerpt`, `posts_wiki_placeholder`, and `stackoverflow_posts` tables.

## Lookup Catalog

| PostTypeId | Name | Description |
|---|---|---|
| 1 | Question | A user-submitted question. |
| 2 | Answer | A user-submitted answer to a question. |
| 3 | Orphaned tag wiki | Tag wikis for tags that have since been deleted. |
| 4 | Tag wiki excerpt | Short intro/excerpt text for a tag. |
| 5 | Tag wiki | Full body text detailing a tag's usage guidelines. |
| 6 | Moderator nomination | Moderator candidate nomination posts. |
| 7 | Wiki placeholder | Auxiliary site content (e.g. Help Center intro, election description, tour intro). |
| 8 | Privilege wiki | Privilege description pages. |
| 9 | Article | Article post type. |
| 10 | HelpArticle | Help Center articles. |
| 12 | Collection | Content collections. |
| 13 | ModeratorQuestionnaireResponse | Candidate answers to moderator questionnaires. |
| 14 | Announcement | Site announcements. |
| 15 | CollectiveDiscussion | Stack Overflow Collectives discussion threads. |
| 17 | CollectiveCollection | Stack Overflow Collectives collections. |

[^meta_schema_doc]: Verified from [Database Schema Documentation](https://meta.stackexchange.com/questions/2677/database-schema-documentation-for-the-public-data-dump-and-sede) and [PostTypeId Meanings](https://meta.stackexchange.com/questions/99265/meaning-of-values-for-posttypeid-in-data-explorer-or-in-data-dump) on Meta Stack Exchange.
