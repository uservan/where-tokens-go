"""Phase P lane PB GPU runner for P2 (key / value / query crossing). Same units, prefixes, IDs and scoring as P1
(p1_run.run_units); arms p1_common.p2_arms:
  global   every core layer, passes 2..D, history slots: K only / V only / both <- pass 1 (neither = native);
           adjacent donor (pass p <- p-1); matched alternate world (same pass, the other world's native history; only
           when both worlds' histories have identical token length and prompt length, else the row records alt_ok=False)
  local    one call (layer first / mid / last core, pass D): K / V / KV <- pass 1, KV identity, KV adjacent (D-1),
           Q <- pass-1 query of the same position (post positional encoding; equality of the two calls' position
           embeddings recorded as pe_ok), Q identity, Q adjacent, Q+K <- pass 1
Per arm: full-string margin, first-diverging-token margin, next-token JS at the query row and at the probe end, and at
every (core layer, pass) the attention mass of the query row / probe-end row on the verified dependencies (question
rule of this update + the written previous state), on the question / reasoning / whole history, and the attention
output norm (per-pass means over core layers plus the three frozen site layers).
N3: the counterfactual mid-step cut of both worlds; O1: the anchor cut. Gate: p1_run.py --task gate (covers P2 arms).
  bash script/run_hf.sh GPU phasep_p2_n3_dory 'p2_run.py --model dory --set n3'
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from p1_run import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main("p2"))
