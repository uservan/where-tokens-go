# Primary-row contract (read by src/n_report.py)

One CSV per lane: `results/phase_n/primary_parts/<lane>.csv`, columns
`test, model, contrast, measure, n, estimate, lo, hi, p, status, runtime`.
The report picks a row ONLY by exact `test` and `measure` (never "the first cost row"). Exactly one row per test.

| test | contrast | measure | owner |
|---|---|---|---|
| N2-tml / N2-dory / N2-ouro | D_writer_minus_S_writer | p_correct@1024 | lane C |
| N5-tml / N5-dory / N5-ouro | rollback32_minus_random32 | fp_suffix_tokens@2048 | lane E |

- `status`: available / interim / diagnostic / unavailable (free text after the first word is kept). The report never
  upgrades a status; it downgrades to interim while lanes of the group (`n2` / `n5`) whose tag contains the model name
  are not completed, and (N5 only) to diagnostic when a validation_parts row for that model and `runtime` has
  passes=False, or for TML when outputs/phase_m/manifest/tml_backend.json has pass=false and no passing N1 TML rows
  exist. N5 rows with no validation row for their `runtime` are `pending gate` (p = 1 in Holm).
- `runtime`: a string containing the validation_parts `variant` used (e.g. `dory_fp32`), so the gate can be matched.
- Secondary rows (other caps, rollback minus native, random minus native, dose) belong in the lane's own tables, not here.
- Optional claim-matrix rows: `results/phase_n/claims_parts/<lane>.csv` with
  `claim, model, dataset, n, estimate, lo, hi, status, limitation, source`.
