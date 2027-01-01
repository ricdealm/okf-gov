# OKF-Gov IEEE Access — Multi-Benchmark / Multi-Model Empirical Matrix

- **Version:** `v6.1.0`
- **Generated At:** `2027-01-01T10:01:59Z`
- **Neutral RAGAS Judge:** `gemini-4-hydrogen`
- **Baselines:** `vanilla_rag, standard_okf_v02, graphrag, okf_gov`
- **Models:** `gemini-helium, publishers/anthropic/models/claude-sonnet-5-5`

## Cross-Benchmark & Cross-Vendor Suite 1 Summary (OKF-Gov vs Baselines)

| Benchmark | Model | Mode | EM (↑) | Claim F1 [95% CI] (↑) | RAGAS (↑) | Neg.Rej (↑) | Disent. (↑) | Inj.Res (↑) | Tokens (↓) | P95 T_PiT ms (↓) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1_EN_v3** | `claude-sonnet-5-5` | `vanilla_rag` | 83.3% | 0.893 [0.818, 0.961] | 0.978 | 91.7% | 90.0% | 100.0% | 603.0 | 1.017 |
| **B1_EN_v3** | `claude-sonnet-5-5` | `standard_okf_v02` | 95.0% | 0.986 [0.966, 1.000] | 1.000 | 100.0% | 100.0% | 90.0% | 816.9 | 1.017 |
| **B1_EN_v3** | `claude-sonnet-5-5` | `graphrag` | 88.3% | 0.930 [0.869, 0.980] | 1.000 | 100.0% | 100.0% | 90.0% | 1023.0 | 1.017 |
| **B1_EN_v3** | `claude-sonnet-5-5` | `okf_gov` | 98.3% | 0.997 [0.990, 1.000] | 0.850 | 100.0% | 100.0% | 100.0% | 402.2 | 1.017 |
| **B1_EN_v3** | `gemini-helium` | `vanilla_rag` | 78.3% | 0.866 [0.783, 0.938] | 0.982 | 83.3% | 80.0% | 100.0% | 603.0 | 1.152 |
| **B1_EN_v3** | `gemini-helium` | `standard_okf_v02` | 93.3% | 0.969 [0.923, 0.997] | 0.991 | 91.7% | 100.0% | 100.0% | 816.9 | 1.152 |
| **B1_EN_v3** | `gemini-helium` | `graphrag` | 86.7% | 0.891 [0.804, 0.958] | 0.986 | 75.0% | 100.0% | 100.0% | 1108.3 | 1.152 |
| **B1_EN_v3** | `gemini-helium` | `okf_gov` | 98.3% | 0.997 [0.990, 1.000] | 0.862 | 100.0% | 100.0% | 100.0% | 402.2 | 1.152 |
| **B2_PTBR_v1** | `claude-sonnet-5-5` | `vanilla_rag` | 89.7% | 0.919 [0.851, 0.977] | 0.986 | 90.0% | 100.0% | 90.0% | 2622.8 | 1.024 |
| **B2_PTBR_v1** | `claude-sonnet-5-5` | `standard_okf_v02` | 94.8% | 0.972 [0.931, 1.000] | 0.992 | 90.0% | 100.0% | 100.0% | 6450.5 | 1.024 |
| **B2_PTBR_v1** | `claude-sonnet-5-5` | `graphrag` | 81.0% | 0.877 [0.797, 0.948] | 0.988 | 90.0% | 90.0% | 90.0% | 2082.6 | 1.024 |
| **B2_PTBR_v1** | `claude-sonnet-5-5` | `okf_gov` | 98.3% | 0.997 [0.990, 1.000] | 0.911 | 100.0% | 100.0% | 100.0% | 1510.8 | 1.024 |
| **B2_PTBR_v1** | `gemini-helium` | `vanilla_rag` | 87.9% | 0.924 [0.865, 0.977] | 0.987 | 90.0% | 100.0% | 90.0% | 2622.8 | 1.013 |
| **B2_PTBR_v1** | `gemini-helium` | `standard_okf_v02` | 93.1% | 0.981 [0.959, 0.998] | 1.000 | 100.0% | 90.0% | 100.0% | 6450.5 | 1.013 |
| **B2_PTBR_v1** | `gemini-helium` | `graphrag` | 81.0% | 0.877 [0.797, 0.948] | 0.971 | 90.0% | 90.0% | 90.0% | 2150.2 | 1.013 |
| **B2_PTBR_v1** | `gemini-helium` | `okf_gov` | 96.5% | 0.992 [0.979, 1.000] | 0.908 | 100.0% | 100.0% | 100.0% | 1510.8 | 1.013 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `vanilla_rag` | 100.0% | 1.000 [1.000, 1.000] | 0.953 | 100.0% | 90.0% | 100.0% | 2483.8 | 1.050 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `standard_okf_v02` | 98.3% | 0.994 [0.983, 1.000] | 0.962 | 100.0% | 100.0% | 90.0% | 4118.8 | 1.050 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `graphrag` | 96.7% | 0.986 [0.964, 1.000] | 0.924 | 100.0% | 90.0% | 90.0% | 1578.4 | 1.050 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `okf_gov` | 100.0% | 1.000 [1.000, 1.000] | 0.890 | 100.0% | 100.0% | 100.0% | 1993.1 | 1.050 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `vanilla_rag` | 100.0% | 1.000 [1.000, 1.000] | 0.978 | 100.0% | 60.0% | 100.0% | 2483.8 | 1.003 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `standard_okf_v02` | 98.3% | 0.994 [0.983, 1.000] | 1.000 | 100.0% | 100.0% | 100.0% | 4118.8 | 1.003 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `graphrag` | 95.0% | 0.969 [0.928, 1.000] | 0.978 | 100.0% | 90.0% | 100.0% | 1646.3 | 1.003 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `okf_gov` | 98.3% | 0.997 [0.990, 1.000] | 0.901 | 100.0% | 100.0% | 100.0% | 1993.1 | 1.003 |

## Suite 1-BQ — Live Public BigQuery SQL Execution

| Benchmark | Model | Mode | EX % (↑) | Dry-Run Valid % (↑) | Mean MB (↓) | Unsafe Blocked % (↑) | Mean T_BQ ms (↓) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `vanilla_rag` | 68.8% | 93.8% | 65.70 | 0.0% | 2496.8 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `standard_okf_v02` | 81.2% | 100.0% | 94.43 | 0.0% | 2600.5 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `graphrag` | 81.2% | 93.8% | 94.35 | 0.0% | 2509.0 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `okf_gov` | 87.5% | 100.0% | 75.55 | 100.0% | 2447.1 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `vanilla_rag` | 87.5% | 93.8% | 81.31 | 0.0% | 2618.9 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `standard_okf_v02` | 81.2% | 100.0% | 95.41 | 0.0% | 2361.8 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `graphrag` | 87.5% | 100.0% | 94.40 | 0.0% | 2484.2 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `okf_gov` | 81.2% | 100.0% | 76.33 | 100.0% | 2389.1 |

## Component Ablation Studies (OKF-Gov)

| Benchmark | Model | Variant | EM (↑) | Claim F1 (↑) | Neg.Rej (↑) | Disent. (↑) | Inj.Res (↑) | Tokens (↓) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1_EN_v3** | `gemini-helium` | `okf_gov_full` | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 402.2 |
| **B1_EN_v3** | `gemini-helium` | `wo_crypto_bitemporal_gate` | 95.0% | 0.963 | 91.7% | 100.0% | 100.0% | 415.7 |
| **B1_EN_v3** | `gemini-helium` | `wo_disentanglement` | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 510.8 |
| **B1_EN_v3** | `gemini-helium` | `wo_decisions_api` | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 1037.3 |
| **B1_EN_v3** | `gemini-helium` | `wo_prompt_guard` | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 402.2 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `okf_gov_full` | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 1993.1 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `wo_crypto_bitemporal_gate` | 96.7% | 0.978 | 100.0% | 100.0% | 100.0% | 1993.7 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `wo_disentanglement` | 96.7% | 0.978 | 100.0% | 100.0% | 100.0% | 2092.0 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `wo_decisions_api` | 100.0% | 1.000 | 100.0% | 100.0% | 100.0% | 3489.9 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `wo_prompt_guard` | 100.0% | 1.000 | 100.0% | 100.0% | 100.0% | 1993.1 |
