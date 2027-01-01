# Earlier-phase inventory (Phase P lane PA, 2027-01-01 13:10 EST)

This inventory follows the plan's instruction to continue all unfinished authorized earlier work. It covers Phases
I, J–L, M and N. The sources are:

- the dispatcher done-log (`outputs/phase_i/logs/i.log` `[i] TAG all done`);
- the lane files (`script/lanes_{i,jkl,m*,n*}.json`);
- each phase's REPORT, STATUS, deviations and RESUME files;
- key counts of the private indexes. Counts only were read; no text.

Lane tally:

| lane files | done / total |
|---|---|
| lanes_i | 34 / 34 |
| lanes_jkl | 36 / 37 |
| lanes_m + m7 + m_tml | 35 / 36 |
| lanes_n1..n5 | 74 / 75 |

lanes_n.json has no lanes.

**No hold was released.** Each held lane fails its own release condition:

- jkl2_j0_tml_fq failed a validity gate.
- m_tml_dump_fp32 belongs to a backend that already failed its gate, and it stopped on memory, not hours.
- n5_bench_ouro is superseded.

The plan's removal of hour limits matters only for items that stopped *because of* an hour budget. Those are marked
runnable-authorized below.

## Classification

| # | phase | item | missing | evidence | class |
|---|---|---|---|---|---|
| 1 | I | `i2aud_glm` (GLM audit annotator) | nothing: 595/595 labels | i.log: launch #7 11:34, `all done` 11:42. Launches #1-6 failed at server start | completed |
| 1b | I | I2 audit statistics with both judges (CPU) | GLM / consensus / agreement never computed. `results/phase_i/i2/audit*.csv` hold qwen only (Dec 29) | phase_i REPORT: "Until both annotators finish, every I2 label stays exploratory" | runnable-authorized (CPU). Writes results/phase_i, so it is left to the Phase I owner / coordinator: `bash script/phase_i.sh analyze` |
| 2 | I | Ouro full-scale I panel (original 60k target) | pilots only (1 seed) | docs/phase-jkl-experiments.md: "Defer original 60k Ouro target unless measured budget allows" | needs decision (scale: hundreds of GPU-h; no lane exists) |
| 3 | I | `bench_*` 0-key rows | none (unkeyed timing rows) | coverage.csv | completed |
| 4 | J-L | `jkl2_j0_tml_fq` (held) | full J0 with NVFP4 fake-quant | JKL deviations #19: fq pilot greedy .980/.985 ≈ bf16 .979/.984, no gain. TML fails M0 in every HF variant | failed validity gate: stays held |
| 5 | J-L | Ouro L1/L2, K2/K3, J2 sites, J4, J5 | not run | JKL deviations #4 "(not scheduled within the budget)" | K2/K3: superseded by Phase P (P1/P2/P3 on Ouro 1/4). L1: taken over by N2-Ouro / O0. J2 sites, J4, J5: needs decision (exploratory) |
| 6 | J-L | L3 adaptive transfer (optional) | never implemented | docs/phase-jkl-experiments.md "If budget remains" | needs decision |
| 7 | J-L | l1c key counts differ by model | none | jkl_gen.py skips closed writers by design | completed |
| 8 | M | `m_tml_dump_fp32` (held) | 4/40 longest traces (OOM at 8k fp32 one-shot) | phase_m deviations_parts/tml.md | failed validity gate (TML HF diagnostic only): stays held |
| 9 | M | M7 multi-site rollback, Ouro M7 | not in M | M REPORT "Untested" | superseded by N5 (32/128 sites, Ouro core) |
| 10 | M | M4 readability, M6 cost link, TML M1-M6 | not run | M REPORT | M4: taken over by O2. M6: needs decision (CPU). TML: failed validity gate |
| 11 | N | `n5_bench_ouro` (held) | bench OOM at B=32 | lanes_n5 hold; results/phase_o/verdict_parts/o0.md ("N5-ouro available, null") | superseded by n5_det_ouro; reconciliation taken over by O0: stays held |
| 12 | N | N2 Ouro: 518 missing blind IDs + 30 block-2 cells | 548 | phase_n REPORT; lanes_oa o0w_b*/o0c_b* | taken over by Phase O (O0; running) |
| 13 | N | N2 Ouro mid-depth writers 2/3 | not run | phase_n deviations_parts/n2.md | depth 3: taken over by O0 s20 (Ouro 3 vs 4). Depth 2: needs decision |
| 14 | N | N2 Ouro 128/2048 cuts, mask/shuffle/replay, synthetic S/D writers | 0 for Ouro | n2.md: "budget plan (first wave, <= ~35 GPU-h) ... pending, not negative" | runnable-authorized (hour-deferred). No lane or task exists in src/n2_ouro.py yet; sequence after O0 (same Ouro sampler) |
| 15 | N | N2 mid-depth reader crossing (Dory 2 / TML 3); training-split stress sets | not run / not analysed | n2.md; N REPORT | needs decision |
| 16 | N | N5 Ouro core beyond the first 400 | 373 of 773 eligible blind | lanes_n5 `--limit 400`; N REPORT "first 25 per cell" | runnable-authorized |
| 17 | N | N5 Dory dose beyond 96 | 94 of 190 | lanes_n5 `--limit 96` | runnable-authorized |
| 18 | N | N5 Ouro natural replication | 0 of <= 320 | results/phase_n/n5/RESUME.md "Not in the first wave" | runnable-authorized |
| 19 | N | N5 Ouro dose | 0 of 192 | same | runnable-authorized |
| 20 | N | N5 cap-4096 long block (frozen 10%) | Dory 0/79, Ouro 0/81 | same | runnable-authorized |
| 21 | N | N5 512-site stress | 0 | docs/phase-n: "only after core and budget check" (core done; budget check now void) | runnable-authorized |
| 22 | N | N5 JS-matched random on blind; gradient subspace | 0 | docs/phase-n "optional ... dev only" | needs decision |
| 23 | N | N3 on natural traces, adjacent depths; raw-lens diagnostic | not run | N REPORT | taken over by O2 (all validated depths on O1). Raw lens: needs decision |
| 24 | N | N4 matched estimator, LODO / held-out domain (CPU) | not run | N REPORT; docs/phase-n | runnable-authorized (CPU) |
| 25 | N | all TML interventions in N3/N4/N5 | none | N1 verdict | failed validity gate |

## Runnable-authorized items: gate status and exact commands

- **N5 extensions (items 16-21).**
  - All gates are met: N5 core is complete for both models, the Ouro packed-batch gate passed, the blind manifest
    is committed (required by src/n5_run.py), and the hour limit is void.
  - One precondition is still open. `results/phase_n/n5/RESUME.md` requires "its plan added in a new dated manifest
    note before it runs", and the existing tags are `all done`, so each item needs a NEW tag.
  - These would append keys to Phase N outputs (`outputs/phase_n/n5`). The Phase P brief makes Phase N files
    read-only, so lane PA did **not** enqueue them. The coordinator or the Phase N owner must approve the note and
    the tags.
  - Ready commands (keys resume, so finished keys are skipped):
    - Ouro core: `bash script/run_hf_ouro.sh {gpu} TAG 'n5_run.py --model ouro --task run --block core --split blind --shard k/2'`
    - Dory dose: `bash script/run_hf.sh {gpu} TAG 'n5_run.py --model dory --task run --block dose --split blind'`
    - Ouro natural / dose: `bash script/run_hf_ouro.sh {gpu} TAG 'n5_run.py --model ouro --task run --block nat|dose --split blind'`
    - Long: `... --block long --split blind` for both models.
    - Stress: `... --block stress --split blind`. The code applies no subset for stress, so fix a limit in the
      manifest note first.
- **N2 Ouro extensions (item 14).** The gate is met (the deferral was hour-based only), but there is no runner task
  yet. It needs new code in src/n2_ouro.py. Sequence it after O0.
- **CPU items (1b, 24).** They are cheap, but they write into results/phase_i and results/phase_n. Left to their
  owners / coordinator.

## Stale displays (no work implied)

- Phase I and J-L STATUS still show i2aud_glm as running.
- J-L STATUS shows jkl2_j0_tml_fq as "queued", although it carries a hold.
- The Phase O STATUS header still shows a 96 GPU-h ceiling.
