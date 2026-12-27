---
type: Reference
title: Duplicate Transactions Metric
description: An anomaly detection metric to find historical duplicate transactions
  across different blocks.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-08-01T14:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-08-01T14:05:00Z'
sources:
- id: gcp-blog
  resource: https://cloud.google.com/blog/topics/public-datasets/bitcoin-in-bigquery-blockchain-analytics-on-public-data
  title: 'Bitcoin in BigQuery: blockchain analytics on public data'
  last_modified: '2026-08-01T14:00:00Z'
tags:
- anomaly-detection
- bitcoin
- metric
resource: https://cloud.google.com/blog/topics/public-datasets/bitcoin-in-bigquery-blockchain-analytics-on-public-data
x-okf-upstream-bundle: crypto_bitcoin
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/metrics/duplicate_transactions.md
---

The anomaly query pattern identifies transactions that appear in multiple blocks. Historically, in the Bitcoin blockchain, transactions could be duplicated due to a behavior in the original BerkeleyDB database engine that allowed non-unique keys. This was later addressed by implementing Bitcoin Improvement Proposal [BIP-0030](https://github.com/bitcoin/bips/blob/master/bip-0030.mediawiki) and transitioning to LevelDB.

### standardSQL
```sql
SELECT
  transaction_id,
  COUNT(transaction_id) AS dup_transaction_count
FROM (
  SELECT
    hash AS transaction_id
  FROM
    `bigquery-public-data.crypto_bitcoin.transactions`
)
GROUP BY
  transaction_id
HAVING
  dup_transaction_count > 1;
```
