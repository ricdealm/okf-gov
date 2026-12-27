# `crypto_bitcoin/` Directory Index

## Concepts (10)
- [Bitcoin Blockchain Dataset](crypto_bitcoin.md) — BigQuery Dataset | status: stable | tags: [bitcoin, blockchain, crypto, public-data] — A public Google BigQuery dataset containing the complete transaction ledger and block history of the Bitcoin blockchain.
- [Blocks to Transactions Join Path](blocks___transactions.md) — Reference | status: stable | tags: [bitcoin, join] — Join relationship linking blocks to their corresponding transactions by block height / block number.
- [Transactions to Inputs Join Path](inputs___transactions.md) — Reference | status: stable | tags: [bitcoin, join] — Join path between transactions and inputs to trace fund consumption details.
- [Transactions to Outputs Join Path](outputs___transactions.md) — Reference | status: stable | tags: [bitcoin, join] — Join path between transactions and outputs to audit target recipient distribution.
- [Duplicate Transactions Metric](duplicate_transactions.md) — Reference | status: stable | tags: [anomaly-detection, bitcoin, metric] — An anomaly detection metric to find historical duplicate transactions across different blocks.
- [Temporary Bitcoin Fee SLA Cap (Expired 2026-09-01)](temporary_fee_cap_2026.md) — Reference | status: stable | tags: [bitcoin, crypto_bitcoin, expired, sla] — Expired fee monitoring threshold retained strictly for historical audits.
- [Bitcoin Blocks Table](blocks.md) — BigQuery Table | status: stable | tags: [bitcoin, blockchain, crypto] — All blocks from the Bitcoin blockchain, including block headers, transaction counts, sizes, and timestamps.
- [Bitcoin Transaction Inputs](inputs.md) — BigQuery Table | status: stable | tags: [bitcoin, blockchain, crypto, inputs, utxo] — Bitcoin transaction inputs detailing UTXOs spent.
- [Bitcoin Outputs Table](outputs.md) — BigQuery Table | status: stable | tags: [bitcoin, blockchain, crypto, utxo] — Outputs from all Bitcoin transactions, including script details and values in Satoshis.
- [Bitcoin Transactions Table](transactions.md) — BigQuery Table | status: stable | tags: [bitcoin, blockchain, crypto, transactions] — All Bitcoin transactions containing inputs, outputs, block metadata, and fee structures.
