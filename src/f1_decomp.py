"""Phase F §3 (F1): decomposition of D2 shallow->deep outcome changes into reasoning-degeneration categories. Descriptive.

Rows: every D2 continuation in the given raw dirs (pilot, v2 full frame, extra seeds, Phase F seeds), exact-key dedup,
paired across continuation depths by (model, dataset, source, site, qid, replicate, prefix hash) with equal seeds.
Per continuation (features cached in {cache} so reruns only score new rows):
  rem    reasoning tokens (censored at n_cont when the reasoning block never closes)
  rep8   repeated word 8-gram fraction of the continuation's reasoning, within the continuation (D2 rows do not store
         the source prefix text; for f = 0 there is no prior reasoning anyway). Same n-gram rule as e2_stats.rep8.
Category at threshold tau (0.25 primary, 0.50 descriptive, 0.10 sensitivity):
  normal_correct / normal_incorrect  natural end with a gradable answer
  malformed                           natural end, no or unparsable answer
  cap_repetitive / cap_nonrep        hit the cap, rep8 >= tau / < tau
  (+ flag rep_natural: natural end with rep8 >= tau)
Outputs (--out):
  transitions.csv    shallow category -> deep category counts per model/dataset/source/site/tau, with each cell's
                     contribution to the accuracy difference (pp) and to the reasoning-token saving, normalized by ALL
                     eligible pairs of the cell so contributions sum to the totals; signed token sums kept
  lengths.csv        per depth: mean, median, p90, p95 of rem, restricted mean min(rem, H) for H = 8192/16384, cap rate,
                     repetitive-cap rate, repetitive-natural rate; strata all / both_new_correct / neither_capped
  survival.csv       share of reasoning still open at t tokens (t on a 1024 grid), per depth
  figures            survival_{model}.png (f = 0, source 1, one panel per dataset)
  audit_sample_{m}.jsonl (outputs dir, local) blinded 20 flagged + 20 unflagged capped continuations for the LLM audit
A cap hit alone does not establish degeneration; categories are descriptive.
  python src/f1_decomp.py --raw outputs/phase_d/d2 outputs/phase_d_v2/d2 outputs/phase_d_v2/d2_seeds \
      outputs/phase_d_v2/d2_smoke outputs/phase_f/d2_3seeds --out results/phase_f/decomposition
"""
import argparse
import collections
import csv
import glob
import hashlib
import json
import os
import random

from transformers import AutoTokenizer

from d2_reanalysis import DEEP, END, outcome
from e2_stats import rep8
from loops import MODELS

TAUS = (0.25, 0.50, 0.10)
CATS = ("normal_correct", "normal_incorrect", "malformed", "cap_repetitive", "cap_nonrep")


def category(f, tau):
    if f["capped"]:
        return "cap_repetitive" if f["rep8"] >= tau else "cap_nonrep"
    if f["cat"] in ("correct", "wrong"):
        return "normal_correct" if f["cat"] == "correct" else "normal_incorrect"
    return "malformed"


def q(x, p):
    x = sorted(x)
    return x[min(len(x) - 1, int(p * len(x)))] if x else float("nan")


def features(raw_dirs, cache, shard=None, nshard=1, cache_only=False):
    """-> list of row features (one per unique continuation). Cache = {cache} plus shard files {cache}.s*; with --shard
    only rows with sha1(uid) % nshard == shard are scored (into {cache}.s{shard}) and nothing else is returned."""
    have = {}
    for cf_ in [cache] + sorted(glob.glob(cache + ".s*")):
        if os.path.exists(cf_):
            for l in open(cf_):
                r = json.loads(l)
                have[r["uid"]] = r
    if shard is not None:
        cache = f"{cache}.s{shard}"
    toks, new, rows, seen = {}, 0, [], set()
    with open(cache, "a") as fh:
        for d in raw_dirs:
            for fn in sorted(glob.glob(f"{d}/*_cont*.jsonl")):
                for l in open(fn):
                    r = json.loads(l)
                    uid = r.get("key2") or r.get("key")
                    if uid in seen:
                        continue
                    seen.add(uid)
                    if shard is not None and int(hashlib.sha1(uid.encode()).hexdigest(), 16) % nshard != shard:
                        continue
                    if uid not in have and cache_only:
                        continue
                    if uid not in have:
                        m = r["model"]
                        t = toks.setdefault(m, AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True))
                        cnt = lambda s: len(t(s, add_special_tokens=False)["input_ids"])
                        o = outcome(m, r["dataset"], r["gold"], r["out"], r["n_cont"], r["finish"], cnt)
                        have[uid] = dict(uid=uid, model=m, dataset=r["dataset"], src=r["src_passes"], site=r["site"],
                                         qid=r["qid"], rep=r["replicate"], ph=r["prefix_hash"], P=r["cont_passes"],
                                         seed=r["sampling_seed"], pilot=r.get("d2_pilot", True), budget=r["budget"],
                                         rem=o["rem"], capped=o["capped"], natural=o["natural"], cat=o["cat"],
                                         correct=o["correct"], rep8=round(rep8("", r["out"].split(END[m], 1)[0]), 4),
                                         src_file=fn)
                        fh.write(json.dumps(have[uid]) + "\n")
                        fh.flush()
                        new += 1
                    rows.append(have[uid])
    print(f"[f1] rows={len(rows)} newly scored={new}", flush=True)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", nargs="+", required=True)
    ap.add_argument("--out", default="results/phase_f/decomposition")
    ap.add_argument("--cache", default="outputs/phase_f/decomposition/features.jsonl")
    ap.add_argument("--shard", type=int, default=None)
    ap.add_argument("--nshard", type=int, default=1)
    ap.add_argument("--cache_only", action="store_true", help="aggregate cached rows only (interim)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(os.path.dirname(a.cache), exist_ok=True)
    rows = features(a.raw, a.cache, a.shard, a.nshard, a.cache_only)
    if a.shard is not None:
        return
    pairs = collections.defaultdict(dict)
    for r in rows:
        pairs[(r["model"], r["dataset"], r["src"], r["site"], r["qid"], r["rep"], r["ph"])].setdefault(r["P"], r)
    P = []
    for k, v in pairs.items():
        D = DEEP[k[0]]
        if 1 in v and D in v and v[1]["seed"] == v[D]["seed"] and k[3] in ("frac_0", "frac_25", "frac_75"):
            P.append((k, v[1], v[D]))
    cells = collections.defaultdict(list)
    for k, s, d in P:
        cells[k[:4]].append((k, s, d))
    trans, lens, surv = [], [], []
    for cell, ps in sorted(cells.items()):
        m, ds, src, site = cell
        N = len(ps)
        for tau in TAUS:
            ct = collections.defaultdict(lambda: [0, 0.0, 0.0])
            for k, s, d in ps:
                c = ct[(category(s, tau), category(d, tau))]
                c[0] += 1
                c[1] += float(d["correct"]) - float(s["correct"])
                c[2] += s["rem"] - d["rem"]
            for (cs, cd), (n, acc, tokd) in sorted(ct.items()):
                trans.append(dict(model=m, dataset=ds, src=src, site=site, tau=tau, shallow=cs, deep=cd, n=n, N=N,
                                  share=round(n / N, 4), acc_contrib_pp=round(100 * acc / N, 3),
                                  token_contrib=round(tokd / N, 1), token_sum=round(tokd)))
        for stratum, keep in (("all", lambda s, d: True),
                              ("both_new_correct", lambda s, d: s["correct"] and d["correct"]),
                              ("neither_capped", lambda s, d: not s["capped"] and not d["capped"])):
            sub = [(s, d) for _, s, d in ps if keep(s, d)]
            for depth, idx in ((1, 0), (DEEP[m], 1)):
                x = [p[idx] for p in sub]
                if not x:
                    continue
                rem = [r["rem"] for r in x]
                lens.append(dict(model=m, dataset=ds, src=src, site=site, stratum=stratum, depth=depth, n=len(x),
                                 mean=round(sum(rem) / len(x), 1), median=q(rem, .5), p90=q(rem, .9), p95=q(rem, .95),
                                 rmean_8192=round(sum(min(v, 8192) for v in rem) / len(x), 1),
                                 rmean_16384=round(sum(min(v, 16384) for v in rem) / len(x), 1),
                                 cap=round(sum(r["capped"] for r in x) / len(x), 4),
                                 cap_rep25=round(sum(r["capped"] and r["rep8"] >= .25 for r in x) / len(x), 4),
                                 natural_rep25=round(sum(r["natural"] and r["rep8"] >= .25 for r in x) / len(x), 4),
                                 acc=round(sum(r["correct"] for r in x) / len(x), 4)))
        for depth, idx in ((1, 1), (DEEP[m], 2)):
            x = [p[idx] for p in ps]
            for t in range(0, 32769, 1024):
                surv.append(dict(model=m, dataset=ds, src=src, site=site, depth=depth, t=t,
                                 open=round(sum((not r["natural"]) or r["rem"] > t for r in x) / len(x), 4)))
    for name, data in (("transitions", trans), ("lengths", lens), ("survival", surv)):
        with open(f"{a.out}/{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    # blinded audit sample (local): capped continuations, 20 flagged + 20 unflagged per model
    rng = random.Random(42)
    for m in sorted({r["model"] for r in rows}):
        capped = sorted((r for r in rows if r["model"] == m and r["capped"]), key=lambda r: r["uid"])
        fl = [r for r in capped if r["rep8"] >= .25]
        un = [r for r in capped if r["rep8"] < .25]
        pick = rng.sample(fl, min(20, len(fl))) + rng.sample(un, min(20, len(un)))
        rng.shuffle(pick)
        with open(os.path.join(os.path.dirname(a.cache), f"audit_sample_{m}.jsonl"), "w") as fh:
            for r in pick:
                fh.write(json.dumps(dict(uid=r["uid"], src_file=r["src_file"], flagged=r["rep8"] >= .25, rep8=r["rep8"])) + "\n")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        for m in sorted({r["model"] for r in surv}):
            dss = sorted({r["dataset"] for r in surv if r["model"] == m})
            fig, axs = plt.subplots(1, len(dss), figsize=(3 * len(dss), 2.8), sharey=True)
            for ax, ds in zip(axs, dss):
                for depth, col in ((1, "#c0504d"), (DEEP[m], "#2f5f98")):
                    pts = [r for r in surv if r["model"] == m and r["dataset"] == ds and r["src"] == 1
                           and r["site"] == "frac_0" and r["depth"] == depth]
                    ax.plot([p["t"] / 1000 for p in pts], [p["open"] for p in pts], color=col, lw=2, label=f"depth {depth}")
                ax.set_title(ds, fontsize=9)
                ax.set_xlabel("reasoning tokens (k)")
                ax.grid(alpha=.3)
            axs[0].set_ylabel("share still reasoning")
            axs[-1].legend(fontsize=8, frameon=False)
            fig.suptitle(f"{m}: survival of the reasoning block, f = 0", fontsize=10)
            fig.tight_layout()
            fig.savefig(f"{a.out}/survival_{m}.png", dpi=150)
    except Exception as e:  # figures are optional
        print(f"[f1] figure skipped: {e!r}")
    print(f"[f1] pairs={len(P)} cells={len(cells)} -> {a.out}")


if __name__ == "__main__":
    main()
