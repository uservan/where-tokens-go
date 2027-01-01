"""Post-hoc N2 sensitivity (added 2027-01-01 by the report lane; never replaces the frozen primary).

Ouro N2 ran in two round-robin blocks (10 then 25 IDs per natural set). In block 2 the depth-1 reader lane (n2w2_ouro1)
ran its continuations at 00:03 before the depth-4 writers of the same block finished (00:19), so the S-reader x D-writer
rows are missing for every block-2 ID whose D writer was still live at the 512 cut. Those IDs drop out of the primary
(which needs the full crossing), while block-2 IDs whose D writer closed before the cut (closure cases, no continuation
needed) stay in. Inclusion in block 2 therefore depends on D-writer behavior. Block 1 is complete and selection-free.
This script re-estimates the primary contrast on block 1 only and on the included block-2 IDs, with the same estimator
(n2_stats.cells / DomJoint, 10,000 draws, seed 417).
  PYTHONPATH=src .venv/bin/python src/n2_sens_ouro_blocks.py -> results/phase_n/n2/ouro_block_sensitivity.csv
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n2_stats as S2  # noqa: E402
from i_boot import row  # noqa: E402
from jkl_common import wcsv  # noqa: E402
from n2_common import MAIN_CUT, PRIMARY_BUDGET, READER_SEEDS, RES, SD, items, round_robin  # noqa: E402


def main():
    m = "ouro"
    S, D = SD[m]
    Q, W, C = S2.load(m)
    b1 = {q["qid"] for q in round_robin(items("nat"), 10)}
    Qs = {k: v for k, v in Q.items() if v["split"] == "blind"}
    wr = {q for (q, p) in W if p == D and q in Qs} & {q for (q, p) in W if p == S and q in Qs}
    cl, _ = S2.cells(m, Qs, W, C, MAIN_CUT, "clean")
    mw = lambda d, w: np.mean([d[(w, R, s)] for R in (S, D) for s in READER_SEEDS])
    out = []
    for name, units in (("primary_all_included", sorted(cl)), ("block1_only_selection_free", sorted(u for u in cl if u in b1)),
                        ("block2_included_only", sorted(u for u in cl if u not in b1))):
        J = S2.DomJoint(units, Q)
        succ = {q: {k: float(S2.outcome(r, PRIMARY_BUDGET)[0] == "correct") for k, r in cl[q].items()} for q in units}
        pt, bs, n, nds = J.stat({q: mw(d, D) - mw(d, S) for q, d in succ.items()})
        out.append(row(dict(model=m, split="blind", subset=name, contrast="D_writer_minus_S_writer",
                            measure=f"p_correct@{PRIMARY_BUDGET}", blind_ids_with_both_writers=len(wr),
                            block1_blind_ids=len(wr & b1), excluded_incomplete_crossing=len(wr - set(cl))), pt, bs, n, nds))
    wcsv(f"{RES}/ouro_block_sensitivity.csv", out)
    for r in out:
        print(r)


if __name__ == "__main__":
    main()
