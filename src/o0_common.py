"""Phase O0 shared helpers (docs/phase-o-intermediate-results.md, O0): Ouro N2 top-up keys, frozen block manifest.

N2 records (outputs/phase_n/n2/gen) are READ-ONLY. O0 writes new rows with the SAME keys, seeds, cut, caps and record
format (src/n2_ouro.py) to outputs/phase_o/o0/gen/, and never writes a key that already exists in either location, so a
valid N2 pair is never regenerated. Analysis reads the union (N2 first).

Units: the 650 N2 blind natural IDs (n2_common.items('nat'), split blind). An Ouro ID is COMPLETE when both the S (1)
and D (4) writers exist (seed 14101, cap 8192) and every live writer (reasoning longer than the 512 cut) has all four
continuations (readers 1 / 4 x seeds 14102 / 14103, arm clean, 4096 new tokens), exactly as n2_stats.cells requires.
Blocks (frozen once, stable hash order n2_common.order_key within dataset):
  b0   repair: IDs with both writers whose crossing is incomplete (the N2 block-2 reader-before-writer ordering gap)
  b1.. new IDs, cumulative per-dataset ranks 10 / 25 / 50 / all among the IDs with no Ouro writer
  s20  the frozen 20% (n_panel sub20 flag, blind): depth-3 writer read by readers 1 and 4 (Ouro 3 vs 4, identical readers)
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2_common import (MAIN_CUT, READER_SEEDS, SUFFIX, WRITER_CAP, WRITER_SEED, key, load_jsonl,  # noqa: E402
                       order_key)

M = "ouro"
S, D, MIDW = 1, 4, 3
N2GEN = "outputs/phase_n/n2/gen"
OUT0 = "outputs/phase_o/o0"
GEN0 = f"{OUT0}/gen"
MANIFEST = f"{OUT0}/manifest_topup.json"
RES0 = "results/phase_o/o0"
BLOCK_RANKS = (10, 25, 50, 10 ** 6)  # cumulative per-dataset ranks of the new-ID blocks b1..b4
O0_CAP_GPU_H = 20.0


def wpath(root, P, which="nat"):
    return f"{root}/w_{which}_{M}_p{P}.jsonl"


def cpath(root, R):
    return f"{root}/c_{M}_r{R}.jsonl"


def wkey(qid, P):
    return key("w", M, qid, writer=P, seed=WRITER_SEED, budget=WRITER_CAP)


def ckey(qid, w, R, s, cut=MAIN_CUT, arm="clean"):
    return key("c", M, qid, writer=w, reader=R, seed=s, cut=cut, arm=arm, budget=SUFFIX)


def keys_in(*paths):
    out = set()
    for p in paths:
        out |= {r["key"] for r in load_jsonl(p) if "key" in r} if os.path.exists(p) else set()
    return out


def writers_union(P, which="nat"):
    """{qid: writer record} from N2 (read-only) then O0; seed 14101 only; first occurrence of a key wins."""
    out, seen = {}, set()
    for root in (N2GEN, GEN0):
        p = wpath(root, P, which)
        if not os.path.exists(p):
            continue
        for r in load_jsonl(p):
            if r.get("seed") != WRITER_SEED or r["key"] in seen:
                continue
            seen.add(r["key"])
            out.setdefault(r["qid"], dict(r, src="n2" if root == N2GEN else "o0"))
    return out


def conts_union(R):
    out, seen = {}, set()
    for root in (N2GEN, GEN0):
        p = cpath(root, R)
        if not os.path.exists(p):
            continue
        for r in load_jsonl(p):
            if r["key"] in seen:
                continue
            seen.add(r["key"])
            out[r["key"]] = dict(r, src="n2" if root == N2GEN else "o0")
    return out


def live(w, cut=MAIN_CUT):
    return w["n_reason"] - w.get("n_header", 0) > cut


def expected_keys(qid, W, writers=(S, D), readers=(S, D)):
    """-> (present-able expected keys, unknown) for one ID. Writers missing -> their continuation keys are unknown."""
    ks, unknown = [wkey(qid, P) for P in writers], 0
    for P in writers:
        w = W[P].get(qid)
        if w is None:
            unknown += 1
            continue
        if live(w):
            ks += [ckey(qid, P, R, s) for R in readers for s in READER_SEEDS]
    return ks, unknown


def complete(qid, W, have, writers=(S, D), readers=(S, D)):
    ks, unknown = expected_keys(qid, W, writers, readers)
    return unknown == 0 and all(k in have for k in ks)


def make_blocks(blind_items, W, have):
    """Frozen block assignment. blind_items: list of item dicts (qid, dataset, sub20)."""
    inc = [q for q in blind_items if not complete(q["qid"], W, have)]
    repair = [q for q in inc if all(q["qid"] in W[P] for P in (S, D))]
    new = [q for q in inc if q not in repair]
    blocks = {"b0": sorted(q["qid"] for q in repair)}
    by = {}
    for q in sorted(new, key=order_key):
        by.setdefault(q["dataset"], []).append(q["qid"])
    lo = 0
    for i, hi in enumerate(BLOCK_RANKS, 1):
        blocks[f"b{i}"] = [qid for i_ in range(lo, min(hi, max(map(len, by.values())) if by else 0))
                           for ds in sorted(by) if i_ < len(by[ds]) for qid in [by[ds][i_]]]
        lo = hi
    blocks["s20"] = sorted(q["qid"] for q in blind_items if q["sub20"])
    return blocks


def ids_sha(ids):
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()[:16]


def load_manifest():
    return json.load(open(MANIFEST))
