"""Phase I §I6: randomized candidate information (CPU; exploratory, BH within lane).

Arms: none (natural prompt), neutral placeholder, correct candidate, seeded wrong candidate, explicitly random candidate
(independent of truth; accidental matches with the gold label logged). Per generation: correctness, adoption (final
answer equals the candidate), log generated length, truncation, option revisits (H1 argument metric; A-D anchors).
Initial probability shift: cut-0 label probabilities under each arm's prompt (reader = writer depth): gold
probability and candidate probability. Contrasts per question (seeds averaged): arm - neutral, correct - wrong, and
the paired depth interaction (arm - neutral at D) - (arm - neutral at S). Confident mistakes: under the wrong arm,
adoption among short (below the question's neutral-arm median length) vs long traces. Candidate content changes
information as well as confidence: no claim of pure confidence mediation.
  python src/i6_stats.py -> results/phase_i/i6/*.csv
"""
import collections
import json
import math
import os

import numpy as np

from i_boot import Joint, add_bh, row
from i_common import GEN, LET, MAN, RES, SD, load_jsonl, wcsv

ARMS = ("none", "neutral", "correct", "wrong", "random")


def main():
    os.makedirs(f"{RES}/i6", exist_ok=True)
    from g_grade import extract, mc_pick
    import h1_parse as H
    from transformers import AutoTokenizer
    from loops import MODELS
    Q = {q["qid"]: q for q in map(json.loads, open(f"{MAN}/panel.jsonl")) if q["i6"]}
    units = sorted(Q)
    J = Joint(units, lambda q: Q[q]["dataset"], lambda q: (Q[q]["dataset"], Q[q]["group"]))
    desc, con, acc = [], [], collections.Counter()
    for m in ("tml", "dory"):
        S, D = SD[m]
        tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
        per = collections.defaultdict(lambda: collections.defaultdict(list))  # (q) -> (P, arm) -> [gen rows]
        for P in (S, D):
            for r in load_jsonl(f"{GEN}/mc8192_{m}_p{P}.jsonl"):
                if r["qid"] not in Q:
                    continue
                q = Q[r["qid"]]
                pred = extract(m, r["out"])
                pick = mc_pick(pred, q["n_options"]) if pred is not None else None
                cand = r.get("cand")
                rev = H.argument_metrics(m, tok, r["out"])["returns_to_rejected"] if q["n_options"] <= 4 else None
                x = dict(correct=float(pick == q["gold"]), adopt=None if cand in (None, "?") else float(pick == cand),
                         log_len=math.log(max(1, r["n_gen"])), n_gen=r["n_gen"], trunc=float(r["finish"] == "length"), revisits=rev,
                         seed=r["seed"])
                per[r["qid"]][(P, r["arm"])].append(x)
                if r["arm"] == "random":
                    acc[(m, "random_equals_gold")] += int(cand == q["gold"])
                    acc[(m, "random_total")] += 1
        prob = collections.defaultdict(dict)
        for P in (S, D):
            for r in load_jsonl(f"{GEN}/i6p_hist_{m}_r{P}.jsonl"):
                if r.get("label_lp") and r["qid"] in Q:
                    lps = [x if x is not None else -1e9 for x in r["label_lp"]]
                    z = max(lps) + math.log(sum(math.exp(x - max(lps)) for x in lps))
                    p = [math.exp(x - z) for x in lps]
                    prob[r["qid"]][(P, r["arm"])] = p
        for P in (S, D):
            for arm in ARMS:
                xs = [x for q in per for x in per[q].get((P, arm), [])]
                if xs:
                    desc.append(dict(model=m, depth=P, arm=arm, n=len(xs), **{k: round(float(np.mean([x[k] for x in xs if x[k] is not None])), 4)
                                                                              for k in ("correct", "log_len", "trunc") if xs},
                                     n_gen=round(float(np.mean([x["n_gen"] for x in xs])), 1),
                                     adopt=round(float(np.mean([x["adopt"] for x in xs if x["adopt"] is not None])), 4) if arm in ("correct", "wrong", "random") else None,
                                     revisits=round(float(np.mean([x["revisits"] for x in xs if x["revisits"] is not None])), 3)))

        def mean(q, P, arm, k):
            v = [x[k] for x in per[q].get((P, arm), []) if x[k] is not None]
            return float(np.mean(v)) if v else None

        def pr(q, P, arm, which):
            p = prob[q].get((P, arm))
            if p is None:
                return None
            if which == "gold":
                return p[LET.index(Q[q]["gold"])]
            from i_gen import i6_candidate
            c = i6_candidate(Q[q], arm)
            return p[LET.index(c)] if c and c != "?" else None
        for k in ("correct", "log_len", "trunc", "revisits", "adopt", "p_gold_cut0", "p_cand_cut0"):
            get = (lambda q, P, arm, k=k: pr(q, P, arm, "gold")) if k == "p_gold_cut0" else \
                  (lambda q, P, arm, k=k: pr(q, P, arm, "cand")) if k == "p_cand_cut0" else (lambda q, P, arm, k=k: mean(q, P, arm, k))
            pairs = [(a, "neutral") for a in ("none", "correct", "wrong", "random")] + [("correct", "wrong")]
            if k in ("adopt", "p_cand_cut0"):
                pairs = [("correct", "wrong"), ("random", "wrong")]
            for a, b in pairs:
                for P in (S, D):
                    vals = {q: (get(q, P, a) - get(q, P, b)) if get(q, P, a) is not None and get(q, P, b) is not None else None for q in units}
                    pt, bs, n, nds = J.stat(vals)
                    con.append(row(dict(model=m, measure=k, contrast=f"{a}_minus_{b}", depth=P), pt, bs, n, nds))
                vals = {}
                for q in units:
                    xs = [get(q, P, a) for P in (S, D)] + [get(q, P, b) for P in (S, D)]
                    vals[q] = None if None in xs else (xs[1] - xs[3]) - (xs[0] - xs[2])
                pt, bs, n, nds = J.stat(vals)
                con.append(row(dict(model=m, measure=k, contrast=f"{a}_minus_{b}", depth="interaction_D_minus_S"), pt, bs, n, nds))
        # confident mistakes: wrong-arm adoption in short vs long traces (relative to the question's neutral median)
        for P in (S, D):
            vals = {}
            for q in units:
                neu = [x["n_gen"] for x in per[q].get((P, "neutral"), [])]
                wr = per[q].get((P, "wrong"), [])
                if not neu or not wr:
                    continue
                med = np.median(neu)
                sh = [x["adopt"] for x in wr if x["n_gen"] < med and x["adopt"] is not None]
                lo = [x["adopt"] for x in wr if x["n_gen"] >= med and x["adopt"] is not None]
                vals[q] = (np.mean(sh) - np.mean(lo)) if sh and lo else None
            pt, bs, n, nds = J.stat(vals)
            con.append(row(dict(model=m, measure="wrong_adoption_short_minus_long", contrast="wrong_arm", depth=P), pt, bs, n, nds))
    wcsv(f"{RES}/i6/descriptive.csv", desc)
    wcsv(f"{RES}/i6/contrasts.csv", add_bh(con))
    json.dump({f"{a}|{b}": v for (a, b), v in acc.items()}, open(f"{RES}/i6/accidental_matches.json", "w"), indent=1)


if __name__ == "__main__":
    main()
