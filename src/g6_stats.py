"""Phase G §G6 statistics (CPU). Per recipient (held-out G2 world, both directions): change in donor-vs-recipient
answer log-odds relative to the unpatched recipient and flips to the donor label, per donor type, position and core
pass; for same_mid / diff_mid donors (no distinct donor label) the change in recipient-gold log-prob and the total
variation over the four labels. Explicit midpoint insertion = G2 counterfactual-hint minus no-hint log-odds at maximum
depth, same recipients. Stratified (family x length) bootstrap over base instances, 10,000 draws, seed 417.
  python src/g6_stats.py -> results/phase_g/g6/*.csv
"""
import collections
import json
import os

import numpy as np

from g2_stats import strat_boot, wcsv

OUT = "results/phase_g/g6"
DEEP = {"tml": 5, "dory": 4}
LAB = "ABCD"


def main():
    os.makedirs(OUT, exist_ok=True)
    rows, comp = [], []
    for m, D in DEEP.items():
        import glob
        seen = {}
        for fn in sorted(glob.glob(f"outputs/phase_g/g6/patch_{m}*.jsonl")):
            for l in open(fn):
                x = json.loads(l)
                seen[(x["base"], x["recipient"])] = x
        recs = list(seen.values())
        if not recs:
            continue
        hint = {}
        sc = f"outputs/phase_g/g2/scores_{m}_p{D}.jsonl"
        for s in map(json.loads, open(sc)):
            if s["cond"] in ("none", "counterfactual") and None not in (s["lp"][s["cf"]], s["lp"][s["gold"]]):
                hint[(s["base"], s["world"], s["cond"])] = s["lp"][s["cf"]] - s["lp"][s["gold"]]
        avail = collections.Counter(d for r in recs for d in r["available"])
        byb = collections.defaultdict(lambda: collections.defaultdict(list))
        strata = {}
        for r in recs:
            strata[r["base"]] = (r["family"], r["length"])
            b = r["base_rec"]
            for p in r["patches"]:
                key = (p["donor"], p["pos"], p["pass_"])
                if p["lo"] is not None and b["lo"] is not None and p["donor"] in ("cf", "unrelated", "identity"):
                    if p["donor"] == "unrelated":
                        continue
                    byb[key + ("dlo",)][r["base"]].append(p["lo"] - b["lo"])
                    byb[key + ("flip",)][r["base"]].append(float(p["argmax"] == r["cf"] and b["argmax"] != r["cf"]))
                byb[key + ("dgold",)][r["base"]].append(p["gold_lp"] - b["gold_lp"])
                byb[key + ("tv",)][r["base"]].append(p["tv"])
            for w in ("A", "B"):
                if r["recipient"] == w and (r["base"], w, "none") in hint and (r["base"], w, "counterfactual") in hint:
                    byb[("explicit_cf_hint", "-", 0, "dlo")][r["base"]].append(hint[(r["base"], w, "counterfactual")] - hint[(r["base"], w, "none")])
        for key, d in sorted(byb.items(), key=lambda kv: str(kv[0])):
            bases = sorted(d)
            v = [np.mean(d[b]) for b in bases]
            if len(v) < 5:
                continue
            pt, lo, hi, p = strat_boot(v, [strata[b] for b in bases], b=2000 if key[-1] in ("tv", "dgold") else 10000)
            rows.append(dict(model=m, donor=key[0], pos=key[1], core_pass=key[2], measure=key[3], estimate=round(pt, 4),
                             lo=round(lo, 4), hi=round(hi, 4), p=round(p, 5), n_bases=len(v)))
        comp.append(dict(model=m, recipients=len(recs), **{f"available_{k}": v for k, v in avail.items()}))
    wcsv(f"{OUT}/effects.csv", rows)
    wcsv(f"{OUT}/availability.csv", comp)


if __name__ == "__main__":
    main()
