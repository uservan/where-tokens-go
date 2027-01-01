"""Phase P lane PB statistics for P2 (CPU). Frozen before any P2 intervention outcome (results/phase_p/p1/FROZEN.md).

Input outputs/phase_p/pb/p2/{m}_d{D}_{set}*.jsonl (p2_run). Units, worlds, cells and bootstrap exactly as p1_stats
(base; both worlds required for synthetic; family x length equal weight; i_boot.Joint 10,000 draws seed 417, one draw
matrix per (model, set, population) shared across every arm and measure). BH within lane (all P2 rows).

Measures per arm (cut level, then base means): margin, win (ties 1/2), js_q; attention at the query row, mean over
core layers: mass on the verified dependencies (dep; question rule + written previous state), on question / reasoning,
and attention output norm (onorm), at the late pass D and averaged over passes 2..D; at each frozen site layer the
same at pass D.
Contrasts:
  effect(arm) = native - arm (margin, win) ; arm - native (dep mass, onorm, js)
  global 2x2  K = g_K1, V = g_V1, KV = g_KV1, neither = native:
              interaction = (KV - K - V + native) for margin, win, dep mass at pass D, onorm at pass D
  adjacent    native - g_{K,V,KV}adj ; alt world (positive content control) native - g_{K,V,KV}alt
  local       per site (first / mid / last core layer, pass D): native - l{site}_{K1,V1,KV1,Q1,QK1,KVadj,Qadj};
              identity arms l{site}_{KVid,Qid} (must be exactly 0); local 2x2 interaction KV1 - K1 - V1 + native
Descriptive: native dep-mass by pass (pass 1 vs D difference).
  PYTHONPATH=src python src/p2_stats.py
"""
import collections
import csv
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import Joint, add_bh, row as brow  # noqa: E402
from p1_common import OUT, RES, SD, load_jsonl  # noqa: E402
from p1_stats import win  # noqa: E402

RESP = f"{RES}/p2"
SITES = ("first", "mid", "last")


def att_val(x, p, key, site=None):
    a = (x.get("att") or {}).get(str(p)) or {}
    r = a.get("q" if site is None else f"q_{site}") or {}
    return r.get(key)


def cut_values(r, D):
    out = {}
    for a, x in r["arms"].items():
        d = dict(margin=x.get("margin"), win=win(x.get("margin")), js_q=x.get("js_q"))
        for key in ("dep", "question", "reasoning", "onorm"):
            d[f"{key}_pD"] = att_val(x, D, key)
            vals = [att_val(x, p, key) for p in range(2, D + 1)]
            d[f"{key}_plate"] = float(np.mean(vals)) if vals and all(v is not None for v in vals) else None
            d[f"{key}_p1"] = att_val(x, 1, key)
            for s in SITES:
                d[f"{key}_pD_{s}"] = att_val(x, D, key, s)
        out[a] = d
    return out


def base_values(rows, D, need_both):
    acc = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list))))
    cell, excl = {}, collections.Counter()
    for r in rows:
        b = r["base"]
        cell[b] = r["cell"] if r["kind"] == "synthetic" else r["dataset"]
        for a, mv in cut_values(r, D).items():
            for k, v in mv.items():
                if v is not None:
                    acc[b][r["world"]][a][k].append(v)
    out = {}
    for b, W in acc.items():
        if need_both and set(W) != {"A", "B"}:
            excl["missing_world"] += 1
            continue
        d = collections.defaultdict(dict)
        for a in set().union(*[set(W[w]) for w in W]):
            for k in set().union(*[set(W[w][a]) for w in W if a in W[w]]):
                pw = [np.mean(W[w][a][k]) for w in W if a in W[w] and W[w][a].get(k)]
                if len(pw) == len(W):
                    d[a][k] = float(np.mean(pw))
        out[b] = d
    return out, cell, excl


def g(V, b, a, k):
    return V[b].get(a, {}).get(k)


def lin(V, b, terms, k):
    """sum of coef * value over (coef, arm); None if any missing."""
    s = 0.0
    for c, a in terms:
        v = g(V, b, a, k)
        if v is None:
            return None
        s += c * v
    return s


def analyze(m, D, st, pop, rows, need_both):
    V, cell, excl = base_values(rows, D, need_both)
    if not V:
        return []
    J = Joint(sorted(V), lambda b: cell[b], lambda b: b)
    lab = dict(model=m, depth=D, set=st, population=pop)
    out = []

    def add(kind, name, terms, k):
        pt, bs, n, _ = J.stat({b: lin(V, b, terms, k) for b in V})
        if pt is not None:
            out.append(brow(dict(lab, kind=kind, contrast=name, measure=k), pt, bs, n))

    arms = sorted({a for b in V for a in V[b]})
    att_keys = [f"{k}_{p}" for k in ("dep", "question", "reasoning", "onorm") for p in ("pD", "plate", "p1")]
    for a in arms:  # levels
        for k in ["margin", "win", "js_q"] + att_keys:
            add("level", a, [(1, a)], k)
    for a in arms:
        if a == "native":
            continue
        for k in ("margin", "win"):
            add("effect", f"native_minus_{a}", [(1, "native"), (-1, a)], k)
        for k in ["js_q"] + att_keys + [f"{x}_pD_{s}" for x in ("dep", "onorm") for s in SITES]:
            if k == "js_q":
                add("effect", f"{a}_js", [(1, a)], k)
            else:
                add("effect", f"{a}_minus_native", [(1, a), (-1, "native")], k)
    inter = lambda K, Vv, KV: [(1, KV), (-1, K), (-1, Vv), (1, "native")]  # noqa: E731
    for k in ("margin", "win", "dep_pD", "dep_plate", "onorm_pD", "onorm_plate"):
        add("interaction", "global_KV_minus_K_minus_V_plus_native", inter("g_K1", "g_V1", "g_KV1"), k)
        add("interaction", "adjacent_KV_minus_K_minus_V_plus_native", inter("g_Kadj", "g_Vadj", "g_KVadj"), k)
    for s_ in SITES:
        for k in ("margin", "win", f"dep_pD_{s_}", f"onorm_pD_{s_}"):
            add("interaction", f"local_{s_}_KV_minus_K_minus_V_plus_native", inter(f"l{s_}_K1", f"l{s_}_V1", f"l{s_}_KV1"), k)
    pt, bs, n, _ = J.stat({b: (lin(V, b, [(1, "native")], "dep_pD") - lin(V, b, [(1, "native")], "dep_p1"))
                           if lin(V, b, [(1, "native")], "dep_pD") is not None and lin(V, b, [(1, "native")], "dep_p1") is not None
                           else None for b in V})
    if pt is not None:
        out.append(brow(dict(lab, kind="descriptive", contrast="native_dep_mass_pD_minus_p1", measure="dep"), pt, bs, n))
    for r in out:
        r["excluded"] = ";".join(f"{k}:{v}" for k, v in sorted(excl.items()))
    return out


def verdict(rows):
    f = lambda r: f"{r['estimate']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] q={r.get('q_bh', float('nan')):.3f}"  # noqa: E731
    L = ["### P2", "", "K vs V vs Q crossing (lane PB; secondary, BH within lane). effect = native - arm on margin;",
         "interaction = KV - K - V + native. Attention mass = query-row mass on verified dependencies (mean over core layers).", ""]
    want = [("effect", "native_minus_g_K1", "margin"), ("effect", "native_minus_g_V1", "margin"),
            ("effect", "native_minus_g_KV1", "margin"), ("interaction", "global_KV_minus_K_minus_V_plus_native", "margin"),
            ("effect", "native_minus_g_KValt", "margin"), ("effect", "g_K1_minus_native", "dep_pD"),
            ("effect", "g_V1_minus_native", "dep_pD")] + [
        ("effect", f"native_minus_l{s}_{a}", "margin") for s in SITES for a in ("K1", "V1", "KV1", "Q1", "Qid", "KVid")]
    for pop in sorted({(r["model"], r["population"]) for r in rows}):
        L += [f"**{pop[0]} {pop[1]}**", "", "| contrast | measure | estimate [95% CI] |", "|---|---|---|"]
        for k, c, ms in want:
            x = [r for r in rows if (r["model"], r["population"]) == pop and r["kind"] == k and r["contrast"] == c
                 and r["measure"] == ms]
            if x:
                L.append(f"| {c} | {ms} | {f(x[0])} |")
        L.append("")
    L += ["### Verdicts", "", "- P2 is secondary; see the table (interim until every lane finishes). TML untested."]
    os.makedirs(f"{RES}/verdict_parts", exist_ok=True)
    open(f"{RES}/verdict_parts/p2.md", "w").write("\n".join(L) + "\n")


def main():
    os.makedirs(RESP, exist_ok=True)
    allrows = []
    for m in ("dory", "ouro"):
        S, D = SD[m]
        for st in ("n3", "o1"):
            rows = []
            for p in sorted(glob.glob(f"{OUT}/p2/{m}_d{D}_{st}*.jsonl")):
                rows += load_jsonl(p)
            seen, rr = set(), []
            for r in rows:
                if r["key"] not in seen:
                    seen.add(r["key"])
                    rr.append(r)
            if not rr:
                continue
            pops = {"n3_discovery": rr} if st == "n3" else {
                "o1_blind_synthetic": [r for r in rr if r["split"] == "blind" and r["kind"] == "synthetic"],
                "o1_dev_synthetic": [r for r in rr if r["split"] == "dev" and r["kind"] == "synthetic"],
                "o1_natural": [r for r in rr if r["split"] in ("blind", "dev") and r["kind"] == "natural"]}
            for pop, x in pops.items():
                if x:
                    allrows += analyze(m, D, st, pop, x, need_both=(pop != "o1_natural"))
    add_bh(allrows)
    cols = ["model", "depth", "set", "population", "kind", "contrast", "measure", "n", "estimate", "lo", "hi", "p",
            "q_bh", "excluded"]
    with open(f"{RESP}/p2_stats.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(allrows)
    verdict(allrows)
    print(f"[p2_stats] {len(allrows)} rows -> {RESP}/p2_stats.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
