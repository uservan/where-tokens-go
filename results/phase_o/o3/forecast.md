# O3 / O2 throughput and cost forecast (lane C, from the pilot)

Reporting only: by user instruction (2027-01-01 12:10) blind blocks are not budget-gated. Pilot batches are small,
so native-server throughput at full concurrency is underestimated (conservative). GPU-hours per block =
items x 5 arms x 2 seeds x mean new tokens / pilot tokens per GPU-hour.

| model | depth | reader | pilot cont. | mean new tok | capped | tok / GPU-h | O2 s / item | nat b1 GPU-h | nat b2 GPU-h | nat b3 GPU-h | nat b4 GPU-h |
|---|---|---|---|---|---|---|---|---|---|---|---|
| tml | 1 | S | 440 | 529.9 | 0.023 | 19428583 | 0.07 | 0.01 | 0.01 | 0.01 | 0.02 |
| tml | 3 | mid | 0 | None | None | None | 0.12 | None | None | None | None |
| tml | 5 | D | 440 | 440.6 | 0.016 | 6058438 | 0.23 | 0.02 | 0.02 | 0.04 | 0.05 |
| dory | 1 | S | 440 | 1518.3 | 0.466 | 47717500 | 0.11 | 0.01 | 0.01 | 0.02 | 0.02 |
| dory | 2 | mid | 0 | None | None | None | 0.23 | None | None | None | None |
| dory | 4 | D | 218 | 907.6 | 0.078 | 13448875 | 0.19 | 0.02 | 0.02 | 0.03 | 0.05 |
| ouro | 1 | S | 0 | None | None | None | None | None | None | None | None |
| ouro | 2 | mid | 0 | None | None | None | None | None | None | None | None |
| ouro | 3 | mid | 0 | None | None | None | None | None | None | None | None |
| ouro | 4 | D | 0 | None | None | None | None | None | None | None | None |

Block items (natural): b1=24, b2=25, b3=50, b4=74; synthetic: b1=160, b2=400, b3=488

Projected S + D GPU-hours over all models: natural_b1=0.1, natural_b2=0.1, natural_b3=0.1, natural_b4=0.1, synthetic_b1=0.3, synthetic_b2=0.8, synthetic_b3=1.0
