# Validation results

666 reviews after excluding exact training matches. All LLM policies use LR for invalid replies.
Lite v2 changes the prompt only. Invalid rates use routed calls as the denominator.
Latency covers cached Bedrock request times. Cost covers tokens per 1,000 incoming reviews.

## LR and full LLM coverage

| Policy | Threshold | Macro F1 | Negative recall | Calls | Invalid | LLM p95 (ms) | USD/1K |
|---|---:|---:|---:|---:|---:|---:|---:|
| LR | — | 82.97% | 76.9% | 0 | — | — | 0.00000 |
| Micro | 1.00 | 88.58% | 93.7% | 666 | 12 (1.8%) | 931 | 0.00389 |
| Lite v1 | 1.00 | 91.78% | 94.4% | 666 | 38 (5.7%) | 1073 | 0.00670 |
| Lite v2 | 1.00 | 90.77% | 96.5% | 666 | 22 (3.3%) | 1099 | 0.00922 |

## Highest qualifying macro F1 per policy

Targets are at least 88% macro F1, at most 6% invalid replies, 1,500 ms LLM p95 and $0.01 per 1,000 reviews.
Ties favour fewer calls. A missing policy met no qualifying threshold.

| Policy | Threshold | Macro F1 | Negative recall | Calls | Invalid | LLM p95 (ms) | USD/1K |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lite v1 | 1.00 | 91.78% | 94.4% | 666 | 38 (5.7%) | 1073 | 0.00670 |
| Lite v2 | 0.96 | 90.77% | 96.5% | 543 | 22 (4.1%) | 1100 | 0.00692 |
| Micro | 0.84 | 88.85% | 92.3% | 355 | 9 (2.5%) | 934 | 0.00176 |

## Selected thresholds

Call the LLM when LR confidence is at or below the threshold. [All scores](scores.csv)

| Policy | Threshold | Macro F1 | Negative recall | Calls | Invalid | LLM p95 (ms) | USD/1K |
|---|---:|---:|---:|---:|---:|---:|---:|
| Micro | 0.75 | 87.08% | 88.1% | 235 | 8 (3.4%) | 940 | 0.00117 |
| Micro | 0.80 | 87.55% | 89.5% | 295 | 8 (2.7%) | 919 | 0.00148 |
| Micro | 0.84 | 88.85% | 92.3% | 355 | 9 (2.5%) | 934 | 0.00176 |
| Micro | 0.85 | 88.48% | 92.3% | 367 | 9 (2.5%) | 926 | 0.00182 |
| Micro | 0.90 | 88.30% | 92.3% | 428 | 10 (2.3%) | 936 | 0.00217 |
| Micro | 0.95 | 87.94% | 92.3% | 518 | 10 (1.9%) | 965 | 0.00268 |
| Micro | 0.96 | 88.58% | 93.7% | 543 | 11 (2.0%) | 997 | 0.00282 |
| Lite v1 | 0.75 | 88.54% | 88.1% | 235 | 30 (12.8%) | 1096 | 0.00203 |
| Lite v1 | 0.80 | 89.58% | 89.5% | 295 | 34 (11.5%) | 1068 | 0.00257 |
| Lite v1 | 0.84 | 90.90% | 92.3% | 355 | 36 (10.1%) | 1083 | 0.00305 |
| Lite v1 | 0.85 | 90.71% | 92.3% | 367 | 36 (9.8%) | 1087 | 0.00315 |
| Lite v1 | 0.90 | 90.90% | 92.3% | 428 | 37 (8.6%) | 1078 | 0.00375 |
| Lite v1 | 0.95 | 90.90% | 92.3% | 518 | 38 (7.3%) | 1072 | 0.00462 |
| Lite v1 | 0.96 | 91.78% | 94.4% | 543 | 38 (7.0%) | 1074 | 0.00487 |
| Lite v2 | 0.75 | 88.15% | 90.2% | 235 | 18 (7.7%) | 1063 | 0.00292 |
| Lite v2 | 0.80 | 88.98% | 91.6% | 295 | 20 (6.8%) | 1093 | 0.00369 |
| Lite v2 | 0.84 | 90.09% | 94.4% | 355 | 22 (6.2%) | 1095 | 0.00439 |
| Lite v2 | 0.85 | 89.90% | 94.4% | 367 | 22 (6.0%) | 1099 | 0.00454 |
| Lite v2 | 0.90 | 89.90% | 94.4% | 428 | 22 (5.1%) | 1135 | 0.00536 |
| Lite v2 | 0.95 | 89.90% | 94.4% | 518 | 22 (4.2%) | 1128 | 0.00658 |
| Lite v2 | 0.96 | 90.77% | 96.5% | 543 | 22 (4.1%) | 1100 | 0.00692 |
