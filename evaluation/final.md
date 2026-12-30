# Final evaluation

916 distinct test reviews including 196 negative reviews. Nova Lite v2, LR threshold 0.85. Invalid replies use LR.

| Policy | Macro F1 | Negative recall | Calls | Invalid | USD/1K |
|---|---:|---:|---:|---:|---:|
| LR | 80.00% | 75.51% | 0 | 0 | 0.00000 |
| Lite on all | 87.79% | 90.31% | 916 | 15 | 0.00883 |
| Hybrid | 87.67% | 88.78% | 506 | 14 | 0.00457 |

Offline simulation using recorded Bedrock replies. Prices cover reported tokens only. See [method and limitations](README.md#final-evaluation).
