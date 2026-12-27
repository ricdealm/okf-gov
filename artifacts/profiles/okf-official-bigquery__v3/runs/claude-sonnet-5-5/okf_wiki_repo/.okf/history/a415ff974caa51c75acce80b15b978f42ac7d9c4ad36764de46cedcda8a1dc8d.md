---
type: Reference
title: Blocks to Transactions Join Path
description: Join relationship linking blocks to their corresponding transactions
  by block height / block number.
status: stable
stale_after: '2027-12-31T00:00:00Z'
generated:
  by: okf-gov-upstream-importer/0.5
  at: '2026-08-01T11:00:00Z'
verified:
- by: human:okf-bq-steward
  at: '2026-08-01T11:05:00Z'
sources:
- id: bitcoin-etl
  resource: https://github.com/blockchain-etl/bitcoin-etl
  title: Bitcoin ETL Parser
  last_modified: '2026-08-01T11:00:00Z'
tags:
- bitcoin
- join
resource: https://github.com/blockchain-etl/bitcoin-etl
x-okf-upstream-bundle: crypto_bitcoin
x-okf-upstream-commit: dfef2d1572aba0f9a1b7d305f6cf02836b62cce1
x-okf-upstream-path: references/joins/blocks___transactions.md
---

This join path represents the link between a block and all the transactions included in that block. This is useful for analyzing block density, mining fee shares, and validating transaction confirmation times relative to block production.

```sql
SELECT
  b.number AS block_height,
  b.hash AS block_hash,
  b.timestamp AS block_timestamp,
  t.hash AS transaction_hash,
  t.fee AS transaction_fee
FROM
  `bigquery-public-data.crypto_bitcoin.blocks` AS b
JOIN
  `bigquery-public-data.crypto_bitcoin.transactions` AS t
ON
  b.number = t.block_number;
```
