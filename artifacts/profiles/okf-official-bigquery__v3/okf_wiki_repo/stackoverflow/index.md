# `stackoverflow/` Directory Index

## Concepts (26)
- [Stack Overflow Public Dataset](stackoverflow.md) — BigQuery Dataset | status: stable | tags: [developer, programming, public dataset, q&a, stack overflow] — This dataset contains a public archive of Stack Overflow data, including posts, users, and tags. It was last updated on 2022-11-25 and is no longer actively upd
- [Creative Commons Content Licenses Reference](content_licenses.md) — Reference | status: stable | tags: [legal, license, meta] — Lookup table defining user-contributed content licensing rules and dates on the Stack Exchange network.
- [Comments ↔ Posts Join](comments__posts.md) — Reference | status: stable | tags: [comments, join, posts] — Join path between the comments and posts tables.
- [Post Links ↔ Posts Join](post_links__posts.md) — Reference | status: stable | tags: [join, links, posts] — Join path between the post_links and posts tables.
- [Posts ↔ Votes Join](posts__votes.md) — Reference | status: stable | tags: [join, posts, votes] — Join path between the votes and posts tables.
- [Posts Answers ↔ Posts Questions Join](posts_answers__posts_questions.md) — Reference | status: stable | tags: [answers, join, posts, questions] — Join path between posts_answers and posts_questions tables.
- [Accepted Answer Rate](accepted_answer_rate.md) — Reference | status: stable | tags: [community, metric, posts] — The proportion of questions that have an accepted answer.
- [Bad Question Flag Ratio](bad_question_flag_ratio.md) — Reference | status: stable | tags: [metric, moderation, votes] — Calculates the ratio of spam and offensive flags (VoteTypeId 4 and 12) to overall votes/flags.
- [Post Types Reference](post_types.md) — Reference | status: stable | tags: [enum, lookup, posts] — Enum lookup values for the PostTypeId column in Stack Overflow posts tables.
- [Vote Types Reference](vote_types.md) — Reference | status: stable | tags: [enum, lookup, votes] — Enum lookup values for the VoteTypeId column in the Stack Overflow votes table.
- [Badges](badges.md) — BigQuery Table | status: stable | tags: [badges, gamification, stackoverflow] — This table contains information about badges awarded to users on Stack Overflow.
- [Comments](comments.md) — BigQuery Table | status: stable | tags: [comments, stackoverflow, user activity] — Contains all comments made on posts within the Stack Overflow dataset.
- [Post History](post_history.md) — BigQuery Table | status: stable | tags: [changes, events, history, posts, stackoverflow] — Records the history of all changes and events related to posts on Stack Overflow.
- [Post Links](post_links.md) — BigQuery Table | status: stable | tags: [cross-references, links, posts, stackoverflow] — Contains information about links between posts on Stack Overflow.
- [Posts Answers](posts_answers.md) — BigQuery Table | status: stable | tags: [answers, posts, q&a, stackoverflow] — Contains Stack Overflow answers, including their content, scores, and associated metadata.
- [Posts Moderator Nomination](posts_moderator_nomination.md) — BigQuery Table | status: stable | tags: [moderator, nomination, posts, stackoverflow] — Contains posts related to moderator nominations on the Stack Overflow platform.
- [Orphaned Tag Wiki Posts](posts_orphaned_tag_wiki.md) — BigQuery Table | status: stable | tags: [orphaned, posts, stackoverflow, tags, wiki] — Posts that serve as wiki entries for tags that no longer exist or are orphaned.
- [Stack Overflow Privilege Wiki Posts](posts_privilege_wiki.md) — BigQuery Table | status: stable | tags: [posts, privilege, stackoverflow, wiki] — Contains information about Stack Overflow's privilege wiki posts, detailing user capabilities and their requirements.
- [Stack Overflow Posts Questions](posts_questions.md) — BigQuery Table | status: stable | tags: [posts, questions, stackoverflow] — Contains all question posts from Stack Overflow.
- [Posts Tag Wiki](posts_tag_wiki.md) — BigQuery Table | status: stable | tags: [posts, stackoverflow, tags, wiki] — Detailed wiki entries associated with tags used on Stack Overflow, providing comprehensive information beyond the basic tag descriptions.
- [Posts Tag Wiki Excerpt](posts_tag_wiki_excerpt.md) — BigQuery Table | status: stable | tags: [excerpt, posts, stackoverflow, tag wiki] — This table contains excerpt posts from the Stack Overflow tag wikis.
- [Stack Overflow Posts Wiki Placeholder](posts_wiki_placeholder.md) — BigQuery Table | status: stable | tags: [community, placeholder, posts, stackoverflow, wiki] — Placeholder table for various Wiki-style posts within the Stack Overflow dataset.
- [Stack Overflow Posts (Deprecated)](stackoverflow_posts.md) — BigQuery Table | status: stable | tags: [deprecated, posts, stackoverflow] — A deprecated table containing Stack Overflow posts. Use the posts_answers or posts_questions tables instead.
- [Tags](tags.md) — BigQuery Table | status: stable | tags: [metadata, stackoverflow, tags] — Contains information about tags used on Stack Overflow, including their names and usage counts.
- [Stack Overflow Users](users.md) — BigQuery Table | status: stable | tags: [community, reputation, stackoverflow, users] — Contains information about registered users on the Stack Overflow platform.
- [Stack Overflow Votes](votes.md) — BigQuery Table | status: stable | tags: [community, posts, stack overflow, votes] — Records all votes cast on Stack Overflow posts.
