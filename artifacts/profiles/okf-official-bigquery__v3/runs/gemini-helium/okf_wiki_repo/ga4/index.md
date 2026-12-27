# `ga4/` Directory Index

## Concepts (10)
- [GA4 Obfuscated Sample Ecommerce Dataset](ga4_obfuscated_sample_ecommerce.md) — BigQuery Dataset | status: stable | tags: [analytics, ecommerce, ga4, obfuscated, sample-data] — Obfuscated Google Analytics 4 dataset emulating a web ecommerce implementation of the Google Merchandise Store.
- [Acquired Users Metric](acquired_users.md) — Reference | status: stable | tags: [acquired-users, audience, ga4, metric] — Builds an audience of users acquired via a specific Source, Medium, and Campaign name.
- [Frequently Active Users Metric](frequently_active_users.md) — Reference | status: stable | tags: [audience, frequent-actives, ga4, metric] — Builds an audience of users active on at least N of the last M days.
- [Google Acquired Cohorts Metric](google_acquired_cohorts.md) — Reference | status: stable | tags: [audience, cohorts, ga4, metric] — Builds an audience of users acquired in a specific time-window cohort filtered by Google campaign source.
- [Highly Active Users Metric](highly_active_users.md) — Reference | status: stable | tags: [audience, ga4, high-actives, metric] — Builds an audience of users active for more than N minutes in the last M days.
- [Legacy Purchasers Metric (Deprecated)](legacy_purchasers_v1.md) — Reference | status: deprecated | tags: [deprecated, ga4, legacy] — Deprecated GA4 purchaser definition replaced by the governed purchasers metric.
- [N-Day Active Users Metric](n_day_active_users.md) — Reference | status: stable | tags: [active-users, audience, ga4, metric] — Builds an audience of users active in the last N days based on engagement_time_msec.
- [N-Day Inactive Users Metric](n_day_inactive_users.md) — Reference | status: stable | tags: [audience, ga4, inactive-users, metric] — Builds an audience of users active in the last M days who have not been active in the last N days.
- [Purchasers Audience Metric](purchasers.md) — Reference | status: stable | tags: [audience, ga4, metric, purchasers] — Updated GA4 purchasers metric using user_pseudo_id (anonymous + signed-in) and mandatory _TABLE_SUFFIX partition bounds on bigquery-public-data.ga4_obfuscated_s
- [GA4 Events Export](events_.md) — BigQuery Table | status: stable | tags: [analytics, e-commerce, ga4, sharded-tables] — Google Analytics 4 event-level daily sharded export tables containing user interaction logs.
