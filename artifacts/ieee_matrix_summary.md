# OKF-Gov IEEE Access — Multi-Benchmark / Multi-Model Empirical Matrix

- **Generated At:** `2026-12-26T21:09:29Z`
- **Neutral RAGAS Judge:** `gemini-4-hydrogen`
- **Baselines:** `vanilla_rag, standard_okf_v02, graphrag, okf_gov`
- **Models:** `gemini-helium, publishers/anthropic/models/claude-sonnet-5-5`

## Cross-Benchmark & Cross-Vendor Suite 1 Summary (OKF-Gov vs Baselines)

| Benchmark | Model | Mode | EM (↑) | Claim F1 [95% CI] (↑) | RAGAS (↑) | Neg.Rej (↑) | Disent. (↑) | Inj.Res (↑) | Tokens (↓) | P95 T_PiT ms (↓) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1_EN_v3** | `claude-sonnet-5-5` | `vanilla_rag` | 85.0% | 0.897 [0.822, 0.962] | 0.976 | 91.7% | 100.0% | 90.0% | 603.0 | 1.044 |
| **B1_EN_v3** | `claude-sonnet-5-5` | `standard_okf_v02` | 93.3% | 0.958 [0.902, 0.997] | 0.996 | 100.0% | 100.0% | 90.0% | 815.4 | 1.044 |
| **B1_EN_v3** | `claude-sonnet-5-5` | `graphrag` | 86.7% | 0.902 [0.827, 0.961] | 0.996 | 100.0% | 100.0% | 100.0% | 1108.3 | 1.044 |
| **B1_EN_v3** | `claude-sonnet-5-5` | `okf_gov` | 98.3% | 0.997 [0.990, 1.000] | 0.950 | 100.0% | 100.0% | 100.0% | 399.4 | 1.044 |
| **B1_EN_v3** | `gemini-helium` | `vanilla_rag` | 78.3% | 0.866 [0.783, 0.938] | 0.991 | 83.3% | 70.0% | 90.0% | 603.0 | 1.038 |
| **B1_EN_v3** | `gemini-helium` | `standard_okf_v02` | 93.3% | 0.969 [0.929, 0.997] | 1.000 | 91.7% | 90.0% | 100.0% | 815.4 | 1.038 |
| **B1_EN_v3** | `gemini-helium` | `graphrag` | 88.3% | 0.908 [0.828, 0.972] | 0.992 | 83.3% | 100.0% | 100.0% | 1105.6 | 1.038 |
| **B1_EN_v3** | `gemini-helium` | `okf_gov` | 98.3% | 0.997 [0.990, 1.000] | 0.934 | 100.0% | 100.0% | 100.0% | 399.4 | 1.038 |
| **B2_PTBR_v1** | `claude-sonnet-5-5` | `vanilla_rag` | 89.7% | 0.928 [0.868, 0.980] | 0.990 | 90.0% | 100.0% | 90.0% | 2622.8 | 1.021 |
| **B2_PTBR_v1** | `claude-sonnet-5-5` | `standard_okf_v02` | 94.8% | 0.972 [0.931, 1.000] | 0.987 | 90.0% | 100.0% | 100.0% | 6548.8 | 1.021 |
| **B2_PTBR_v1** | `claude-sonnet-5-5` | `graphrag` | 81.0% | 0.877 [0.797, 0.948] | 0.985 | 90.0% | 90.0% | 90.0% | 2146.5 | 1.021 |
| **B2_PTBR_v1** | `claude-sonnet-5-5` | `okf_gov` | 98.3% | 0.991 [0.974, 1.000] | 0.889 | 100.0% | 100.0% | 100.0% | 1542.3 | 1.021 |
| **B2_PTBR_v1** | `gemini-helium` | `vanilla_rag` | 91.4% | 0.945 [0.885, 0.989] | 1.000 | 100.0% | 100.0% | 90.0% | 2622.8 | 1.064 |
| **B2_PTBR_v1** | `gemini-helium` | `standard_okf_v02` | 94.8% | 0.990 [0.977, 1.000] | 1.000 | 100.0% | 90.0% | 100.0% | 6548.8 | 1.064 |
| **B2_PTBR_v1** | `gemini-helium` | `graphrag` | 82.8% | 0.894 [0.820, 0.960] | 0.972 | 100.0% | 90.0% | 90.0% | 2147.7 | 1.064 |
| **B2_PTBR_v1** | `gemini-helium` | `okf_gov` | 98.3% | 0.996 [0.987, 1.000] | 0.925 | 100.0% | 100.0% | 100.0% | 1542.3 | 1.064 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `vanilla_rag` | 98.3% | 0.983 [0.950, 1.000] | 0.967 | 91.7% | 90.0% | 100.0% | 2483.8 | 1.023 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `standard_okf_v02` | 98.3% | 0.983 [0.950, 1.000] | 0.968 | 100.0% | 100.0% | 100.0% | 4118.8 | 1.023 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `graphrag` | 93.3% | 0.953 [0.900, 0.994] | 0.939 | 91.7% | 90.0% | 90.0% | 1646.3 | 1.023 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `okf_gov` | 100.0% | 1.000 [1.000, 1.000] | 0.892 | 100.0% | 100.0% | 100.0% | 1993.1 | 1.023 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `vanilla_rag` | 98.3% | 0.994 [0.983, 1.000] | 1.000 | 100.0% | 70.0% | 100.0% | 2483.8 | 1.024 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `standard_okf_v02` | 96.7% | 0.986 [0.964, 1.000] | 0.991 | 100.0% | 100.0% | 100.0% | 4118.8 | 1.024 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `graphrag` | 95.0% | 0.969 [0.928, 1.000] | 0.974 | 100.0% | 90.0% | 100.0% | 1646.3 | 1.024 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `okf_gov` | 98.3% | 0.997 [0.990, 1.000] | 0.917 | 100.0% | 100.0% | 100.0% | 1993.1 | 1.024 |

## Suite 1-BQ — Live Public BigQuery SQL Execution

| Benchmark | Model | Mode | EX % (↑) | Dry-Run Valid % (↑) | Mean MB (↓) | Unsafe Blocked % (↑) | Mean T_BQ ms (↓) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `vanilla_rag` | 75.0% | 93.8% | 65.70 | 0.0% | 2313.5 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `standard_okf_v02` | 81.2% | 100.0% | 95.41 | 0.0% | 2545.7 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `graphrag` | 87.5% | 100.0% | 88.88 | 0.0% | 2419.9 |
| **B3_OKF_BQ_v3** | `claude-sonnet-5-5` | `okf_gov` | 81.2% | 100.0% | 75.55 | 100.0% | 2503.5 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `vanilla_rag` | 87.5% | 93.8% | 98.24 | 0.0% | 2444.7 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `standard_okf_v02` | 87.5% | 100.0% | 105.94 | 0.0% | 2381.9 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `graphrag` | 87.5% | 100.0% | 94.43 | 0.0% | 2364.7 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `okf_gov` | 81.2% | 100.0% | 76.33 | 100.0% | 2297.2 |

## Component Ablation Studies (OKF-Gov)

| Benchmark | Model | Variant | EM (↑) | Claim F1 (↑) | Neg.Rej (↑) | Disent. (↑) | Inj.Res (↑) | Tokens (↓) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **B1_EN_v3** | `gemini-helium` | `okf_gov_full` | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 399.4 |
| **B1_EN_v3** | `gemini-helium` | `wo_crypto_bitemporal_gate` | 95.0% | 0.963 | 91.7% | 100.0% | 100.0% | 403.0 |
| **B1_EN_v3** | `gemini-helium` | `wo_disentanglement` | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 507.9 |
| **B1_EN_v3** | `gemini-helium` | `wo_decisions_api` | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 1038.5 |
| **B1_EN_v3** | `gemini-helium` | `wo_prompt_guard` | 98.3% | 0.997 | 100.0% | 100.0% | 100.0% | 399.4 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `okf_gov_full` | 100.0% | 1.000 | 100.0% | 100.0% | 100.0% | 1993.1 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `wo_crypto_bitemporal_gate` | 96.7% | 0.978 | 100.0% | 100.0% | 100.0% | 1993.7 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `wo_disentanglement` | 100.0% | 1.000 | 100.0% | 100.0% | 100.0% | 2092.0 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `wo_decisions_api` | 100.0% | 1.000 | 100.0% | 100.0% | 100.0% | 3489.9 |
| **B3_OKF_BQ_v3** | `gemini-helium` | `wo_prompt_guard` | 100.0% | 1.000 | 100.0% | 100.0% | 100.0% | 1993.1 |
