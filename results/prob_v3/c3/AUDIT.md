# C3 second-judge audit (GLM-5.3-Flash vs primary Qwen3.6-35B-A3B), 10% subset

576 labelled sites (prob_v2 + prob_v2c samples, 288 TML / 288 Dory). Tables: `audit_agreement.csv`,
`audit_confusion.csv`, `audit_disputes.csv`.

| group | n | exact-label agreement | Cohen κ | Explore vs not agreement | unresolved (Qwen) | unresolved (GLM) |
|---|---|---|---|---|---|---|
| all | 576 | 0.505 | 0.436 | 0.861 | 0.125 | 0.003 |
| TML | 288 | 0.576 | 0.502 | 0.879 | 0.035 | 0.007 |
| Dory | 288 | 0.434 | 0.363 | 0.844 | 0.215 | 0.000 |

- Fine-grained episode labels are only moderately reliable (κ ≈ 0.44); the binary Explore decision used by the
  C3 contrast agrees 86%. C3 conclusions should be stated on the binary label only.
- The primary annotator leaves 21.5% of Dory sites unresolved; C3 results for Dory must report the unresolved
  fraction and a sensitivity analysis that treats unresolved as non-Explore / drops them.
