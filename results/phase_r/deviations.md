# Phase R deviations (all lanes)

## ra

# Phase R lane RA deviations (timestamped)

- 2027-01-01 14:10 EST. Primary O1 endpoint source: Phase Q1 raw keyed rows (`outputs/phase_q/q1/q1_*`) do not exist yet (Q1 lanes queued, 0 rows). R2 on the pre-mention endpoint is therefore computed on Phase O lane C O2 rows (identical prefixes/candidates, `recs[cut=pre, probe=direct]`), labelled `interim` (dev/blind, TML only so far) or `diagnostic` (pilot). O2 carries no query distribution, so entropy / JS / top-1 change are unavailable for O2-based rows; they populate automatically from Q1 rows on re-analysis. No Phase R GPU work duplicates Q1.
- 2027-01-01 14:10 EST. Free-generation cohorts reuse Phase H/I traces: Phase H synthetic natural arm (4800 bases x 2 seeds; TML 1/3/5, Dory 1/2/4; gen_h2, main cohort, blind split), I7 synthetic subset (TML 1-5), I7 natural MC (TML 1-5, Dory 1/2/4), Ouro I7 natural/synthetic (depths 1-4, ONE seed only). Consequently the Ouro same-depth independent-seed sampling baseline is unavailable (no second Ouro seed exists); reported as unavailable, not as zero.
- 2027-01-01 14:10 EST. gen_h2 TML depths 1/3/5 are irregular two-pass intervals (1->3, 3->5): decomposed on raw g only; per-added-pass slopes labelled separately. TML 2/4 free generation exists only for the 300-base I7 subset (gen_i7syn) and I7 MC.
- 2027-01-01 14:10 EST. 'Q1 convention' sensitivity = Q1's m > 0 without a tie band (primary uses |m| <= 1e-8 as tie). 'half' = O2's ties-half win rate. 'exclude' drops tied unit-world pairs per interval (so the two intervals of a decomposition may use slightly different pair sets under 'exclude'; strict/q1/half use identical common IDs).
- 2027-01-01 14:10 EST. R7 independent development difficulty: gen_i7mc uses depth-1 seed-9103 correctness (a seed never used in transitions); gen_h2 uses dev-split depth-1 accuracy per family x length cell (frozen tertiles, results/phase_r/manifest/r8_bins.json). Other cohorts: unavailable. Historical I7/Ouro cohorts have no native dev split; a frozen 1-in-5 hash split (r_common.dev_split) is used only to freeze R8 bin cutpoints (gold-free), estimates use all units.
- 2027-01-01 14:10 EST. Existing I7 adjacent-depth accuracy gains were re-derived (exploratory reuse, not new confirmatory evidence): TML MC 1->2 +0.083, Dory MC 1->2 +0.035 match results/phase_i/i7/adjacent.csv exactly (validation.csv).
- 2027-01-01 14:50 EST. Only GPU work of lane RA: a second Ouro sampling seed (9102) on the 400-item I7 Ouro synthetic cohort (anti-join: 4 x 400 missing, results/phase_r/anti_join.csv), reusing src/ouro_hf.gen unchanged with output redirected to outputs/phase_r/gen (src/r_ouro_seed.py). Ouro natural second seed NOT enqueued (Phase I took ~36 GPU-h for one seed at depths 2-4; the synthetic cohort suffices for the sampling baseline); the natural Ouro sampling baseline stays unavailable. Depth 4 uses the same batched decode_pool path as the Phase I seed-9101 traces (N1 validated Ouro depth 4 for B=1 edits only); the 8-item excluded pilot compares bmax 8 vs bmax 1 at depth 4 before the four generation lanes are released (src/ra_release.py, frozen go rule). Seed-9102 rows will form a separate cohort (gen_ouro_syn2) so the frozen single-seed cohort is unchanged.
- 2027-01-01 14:50 EST. After the freeze, r12_stats.py only changed where it writes its primary rows (r2/primary_r2.csv; merged with R8 rows and BH-adjusted by r_report into primary_parts/ra.csv). No definition changed.
- 2027-01-01 14:50 EST. The periodic reporter script (script/r_reporter_job.sh, job name wtgr_report) is written but NOT submitted by lane RA (the common brief forbids lane agents submitting Slurm jobs); the coordinator can `sbatch script/r_reporter_job.sh`. It runs RB analyze + release before r_report on every cycle.
- 2027-01-01 14:50 EST. gen_h2 TML R8 correction standardization has low overlap (pooled 0.32; early excluded support 0.69): most depth-1 errors sit in starting cells that have no errors left at depth 3. The standardized estimate describes the overlapping cells only.
- 2027-01-01 15:05 EST. R8 bins for a cohort x model freeze the first time >= 30 dev values exist, even if that cohort's dev rows are still accumulating (pre_o2 Dory froze from partial dev rows at 13:48). Cutpoints are gold-free and never recomputed; n_dev is recorded.
- 2027-01-01 15:20 EST. SUPERSEDES the 14:50 note on Ouro natural: no GPU-hour cap applies, so Ouro natural seed-9102 lanes were added (script/lanes_ora.json `phaser_a_ouro_nat_p{1..4}_s{0,1}`, prio 5, group r). There are 2 frozen hash shards per depth, each writing its own directory outputs/phase_r/gen/s{i}of2 (no concurrent appends). They resume by key and use the Phase I cap of 16384. Anti-join: 4 x 300 missing. They wait behind the same 8-item pilot gate and are released by src/ra_release.py. New cohort gen_ouro_nat2 requires both seeds at every depth. The pilot runs on syn items at depth 4 and gates both sets, because the runtime path is identical. The reporter wtgr_report (job 4510684) was submitted by the coordinator.

## rb

# Lane RB deviations (R3-R6)

- 2027-01-01 14:00 No inputs when the lane started. Q1 had 0 scored rows (all Q1 lanes queued or waiting). Q2 was held
  on the P0 readout verdict. The Q3 grid and spans had 0 rows. P3 and P4 had 0 run rows (held on the P0 intervention
  gate). Every R3-R6 endpoint is therefore `unavailable`, and no analysis is marked complete. The code binds
  automatically when the outputs land (`bash script/phase_r_rb.sh analyze`).
- 2027-01-01 14:00 The R5 "attention JS" is not recorded by P4, which stores the attention mass from the query onto the
  unit slots, not the attention distribution. RB reports the attention mass plus the query next-token JS of P4's causal
  swaps. No new attention-distribution run was added, because it would need a new hook path that has not been validated.
- 2027-01-01 14:00 The R5 extension to earlier intervals can only reach reader depths with a P0 intervention verdict.
  P0's grid is Dory 1/4 and Ouro 1/3/4, so the only reachable new reader depth is Ouro 3, with caps (3,2) and (3,1).
  Dory 2 and Ouro 2 are blocked because they have no P0 verdict; no depth is ever invented, and Dory 3 is never used.
  TML has no validated intervention path. For the same reason, R6 early-vs-late on validated cells is reachable only
  for Ouro (early 2->3 vs late 3->4). Dory's early interval 1->2 needs M(2,1) at unvalidated depth 2, so Dory R6 is
  unavailable except as a diagnostic.
- 2027-01-01 14:00 The R5 pilot uses 8 dev units in Q3 hash order, not 8 excluded pilot-split items. The pilot split has
  no P3 spans, because P3 builds spans on dev and blind only. The pilot checks only identity, repeat, donor
  immutability and reproduction of Q3's final-interval cap. Dev is diagnostic and never blind.
- 2027-01-01 14:00 R4's noise floor comes from Q1 native-runtime dev repeats at the first diverging token (doubled for
  the interval ends). Q2 states are deterministic HF fp32, so their own repeat noise is about 0. The native floor is
  the conservative choice. If no dev repeats exist, the floor falls back to 0.02 nats and is labelled as such.
