"""Phase G §G0 / §G1 baseline: paired S/D accuracy, completion, lengths and an exact length-gap decomposition (CPU).

Unit = question; seeds are averaged within a question (equal weight per question, then per set for macro means).
Pairs = same model/question/seed at S and D. Strata = outcome {both: both correct and naturally finished, S_only, D_only,
neither} x cap status {none, S_cap, D_cap, both_cap}. For each stratum: prevalence, mean S-D tokens within the stratum
and contribution = E_q[ mean over the question's pairs of 1[stratum] x (S-D) ]; contributions sum exactly to the
unconditional gap (negative terms kept). Token measures: generated (total), reasoning (censored at the cap when never
closed) and final (after the delimiter). Successful pairs (both): median S-D, ratio of means D/S with question-cluster
95% intervals (10,000 draws, seed 417); all-seed-success sensitivity keeps questions whose every seed is "both".
Unclosed reasoning is recounted from raw ids where stored (Phase F/G rows), else from the delimiter in the text.
The successful subset describes successful behavior only.
  python src/g_baseline.py g0  -> results/phase_g/g0/*.csv
  python src/g_baseline.py g1  -> results/phase_g/g1/*.csv
"""
import collections
import csv
import glob
import json
import os
import sys

import numpy as np

DEEP = {"tml": 5, "dory": 4}
DEPTHS = {"tml": (1, 3, 5), "dory": (1, 2, 4)}
OUTC = ("both", "S_only", "D_only", "neither")
CAPS = ("none", "S_cap", "D_cap", "both_cap")
B, SEED = 10000, 417


def wcsv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def cluster_boot(qvals, stat, b=B, seed=SEED):
    """qvals: list of per-question arrays/tuples; stat(list_subset) -> float. Percentile 95% CI."""
    rng = np.random.default_rng(seed)
    n = len(qvals)
    if n < 2:
        return float("nan"), float("nan")
    out = []
    for _ in range(b):
        idx = rng.integers(0, n, n)
        out.append(stat([qvals[i] for i in idx]))
    out = np.array(out, float)
    out = out[~np.isnan(out)]
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def boot_mean(x, b=B, seed=SEED):
    x = np.asarray(x, float)
    if len(x) < 2:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    m = x[rng.integers(0, len(x), (b, len(x)))].mean(1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def pair_rows(rows, S, D):
    """rows: dicts with model, dataset, qid, seed, P, correct, natural, capped, n_gen, n_reason, n_final.
    -> list of (s, d) pairs keyed by (model, dataset, qid, seed)."""
    by = collections.defaultdict(dict)
    for r in rows:
        if r["P"] in (S, D):
            by[(r["model"], r["dataset"], r["qid"], r["seed"])][r["P"]] = r
    return [(k, v[S], v[D]) for k, v in by.items() if S in v and D in v]


def decompose(pairs, label):
    """pairs for one model/dataset. -> (summary rows, stratum rows)."""
    byq = collections.defaultdict(list)
    for k, s, d in pairs:
        byq[k[2]].append((s, d))
    qs = sorted(byq)
    nq = len(qs)
    summ, strat = [], []
    if not nq:
        return summ, strat
    for depth_role, idx in (("S", 0), ("D", 1)):
        vals = {m: [np.mean([float(p[idx][m]) for p in byq[q]]) for q in qs]
                for m in ("correct", "natural", "capped", "n_gen", "n_reason", "n_final")}
        row = dict(label, role=depth_role, n_q=nq, n_pairs=len(pairs))
        for m, v in vals.items():
            row[m] = round(float(np.mean(v)), 4 if m in ("correct", "natural", "capped") else 1)
        summ.append(row)
    acc_d = [np.mean([float(d["correct"]) - float(s["correct"]) for s, d in byq[q]]) for q in qs]
    lo, hi = boot_mean(acc_d)
    summ.append(dict(label, role="D-S", n_q=nq, n_pairs=len(pairs), correct=round(float(np.mean(acc_d)), 4),
                     correct_lo=round(lo, 4), correct_hi=round(hi, 4)))

    def cls(s, d):
        sc, dc = s["correct"] and s["natural"], d["correct"] and d["natural"]
        o = "both" if sc and dc else "S_only" if sc else "D_only" if dc else "neither"
        c = "both_cap" if s["capped"] and d["capped"] else "S_cap" if s["capped"] else "D_cap" if d["capped"] else "none"
        return o, c

    for meas in ("n_gen", "n_reason", "n_final"):
        gap = float(np.mean([np.mean([s[meas] - d[meas] for s, d in byq[q]]) for q in qs]))
        tot = 0.0
        for o in OUTC:
            for c in CAPS:
                prev = np.mean([np.mean([cls(s, d) == (o, c) for s, d in byq[q]]) for q in qs])
                contrib = np.mean([np.mean([(cls(s, d) == (o, c)) * (s[meas] - d[meas]) for s, d in byq[q]]) for q in qs])
                if prev == 0:
                    continue
                tot += contrib
                strat.append(dict(label, measure=meas, outcome=o, cap=c, prevalence=round(float(prev), 4),
                                  mean_S_minus_D=round(float(contrib / prev), 1), contribution=round(float(contrib), 1),
                                  gap=round(gap, 1)))
        assert abs(tot - gap) < 1e-6 * max(1, abs(gap)), (tot, gap)
    # successful pairs: median, ratio of means, cluster CI; all-seed-success sensitivity
    for sub, keepq in (("both_pairs", None), ("all_seed_success", "all")):
        qv = []
        for q in qs:
            ps = byq[q]
            ok = [(s, d) for s, d in ps if cls(s, d)[0] == "both"]
            if keepq == "all" and len(ok) < len(ps):
                continue
            if ok:
                qv.append(np.array([[s["n_reason"], d["n_reason"], s["n_gen"], d["n_gen"]] for s, d in ok], float).mean(0))
        if not qv:
            continue
        A = np.array(qv)
        rat = lambda L: float(np.mean([x[1] for x in L]) / np.mean([x[0] for x in L]))
        rlo, rhi = cluster_boot(qv, rat)
        dlo, dhi = boot_mean(A[:, 0] - A[:, 1])
        summ.append(dict(label, role=f"success:{sub}", n_q=len(qv), reason_S=round(float(A[:, 0].mean()), 1),
                         reason_D=round(float(A[:, 1].mean()), 1), median_S_minus_D=round(float(np.median(A[:, 0] - A[:, 1])), 1),
                         mean_S_minus_D=round(float((A[:, 0] - A[:, 1]).mean()), 1), diff_lo=round(dlo, 1), diff_hi=round(dhi, 1),
                         ratio_D_over_S=round(rat(qv), 4), ratio_lo=round(rlo, 4), ratio_hi=round(rhi, 4)))
    return summ, strat


# ---------------- loaders ----------------
def load_g0():
    """D2 f = 0 rows from the Phase F feature cache (graded with the corrected cap handling) + raw n_cont / ids."""
    cache = "outputs/phase_f/decomposition/features.jsonl"
    feats = {}
    for f in [cache] + sorted(glob.glob(cache + ".s*")):
        for l in open(f):
            r = json.loads(l)
            if r["site"] == "frac_0":
                feats[r["uid"]] = r
    raw = {}
    dirs = ["outputs/phase_d/d2", "outputs/phase_d_v2/d2", "outputs/phase_d_v2/d2_seeds", "outputs/phase_d_v2/d2_smoke",
            "outputs/phase_f/d2_3seeds"]
    end_id = {}
    for d in dirs:
        for fn in sorted(glob.glob(f"{d}/*_cont*.jsonl")):
            for l in open(fn):
                if '"frac_0"' not in l:
                    continue
                r = json.loads(l)
                uid = r.get("key2") or r.get("key")
                if uid in feats and uid not in raw:
                    m = r["model"]
                    if "out_ids" in r:
                        if m not in end_id:
                            from transformers import AutoTokenizer
                            from loops import MODELS
                            t = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
                            end_id[m] = t({"tml": "<|end_message|>", "dory": "</think>"}[m], add_special_tokens=False)["input_ids"][0]
                        closed = end_id[m] in r["out_ids"]
                    else:
                        closed = {"tml": "<|end_message|>", "dory": "</think>"}[m] in r["out"]
                    raw[uid] = (r["n_cont"], closed, "out_ids" in r)
    rows, dup = [], collections.Counter()
    seen = {}
    for uid, f in feats.items():
        if uid not in raw:
            dup["missing_raw"] += 1
            continue
        n_cont, closed, from_ids = raw[uid]
        rows.append(dict(model=f["model"], dataset=f["dataset"], qid=f["qid"], seed=f["rep"], src=f["src"], P=f["P"],
                         sampling_seed=f["seed"], correct=bool(f["correct"]), natural=bool(f["natural"]), capped=bool(f["capped"]),
                         closed=closed, from_ids=from_ids, n_gen=n_cont, n_reason=f["rem"],
                         n_final=max(0, n_cont - f["rem"] - 1) if closed else 0))
    # at f = 0 the source depth is irrelevant (empty prefix): keep one pair per (model, dataset, qid, rep), source 1 first
    pairs_by = collections.defaultdict(dict)
    for r in rows:
        pairs_by[(r["model"], r["dataset"], r["qid"], r["seed"], r["src"])][r["P"]] = r
    keep = {}
    for (m, ds, q, rep, src), v in sorted(pairs_by.items(), key=lambda kv: (kv[0][:4], kv[0][4] != 1)):
        if 1 in v and DEEP[m] in v and v[1]["sampling_seed"] == v[DEEP[m]]["sampling_seed"]:
            if (m, ds, q, rep) in keep:
                dup["collapsed_source_duplicate"] += 1
                continue
            keep[(m, ds, q, rep)] = v
    out = [r for v in keep.values() for r in v.values()]
    return out, dict(dup, feature_rows=len(feats), pairs=len(keep))


def load_g1():
    from g_grade import extract, grade
    rows, seen = [], set()
    for fn in sorted(glob.glob("outputs/phase_g/g1/*_p*.s*of*.jsonl")):
        if os.path.basename(fn).startswith("pilot_"):
            continue
        for l in open(fn):
            r = json.loads(l)
            if r["key"] in seen:
                continue
            seen.add(r["key"])
            m = r["model"]
            pred = extract(m, r["out"])
            pred_s = extract(m, r["out"], sensitivity=True)
            nopt = 10
            capped = r["finish"] == "length"
            rows.append(dict(model=m, dataset=r["dataset"], qid=r["qid"], seed=r["seed"], P=r["depth"], split=r["split"],
                             correct=grade(r["kind"], pred, r["gold"], nopt), correct_sens=grade(r["kind"], pred_s, r["gold"], nopt),
                             parse_fail=r["closed"] and pred is None, natural=r["closed"] and not capped, capped=capped,
                             closed=r["closed"], n_gen=r["n_gen"], n_reason=r["n_reason"],
                             n_final=max(0, r["n_gen"] - r["n_reason"] - 1) if r["closed"] else 0,
                             n_prompt=r["n_prompt"], wall=r["wall_sec"]))
    return rows


def run(rows, out, depth_pairs):
    summ, strat, per_set = [], [], collections.defaultdict(dict)
    for m in sorted({r["model"] for r in rows}):
        for ds in sorted({r["dataset"] for r in rows if r["model"] == m}) + ["_macro"]:
            for S, D in depth_pairs[m]:
                if ds == "_macro":
                    continue
                pr = pair_rows([r for r in rows if r["model"] == m and r["dataset"] == ds], S, D)
                s1, s2 = decompose(pr, dict(model=m, dataset=ds, S=S, D=D))
                summ += s1
                strat += s2
    # equal-set macro means of the per-set summaries
    for m in sorted({r["model"] for r in summ}):
        for S, D in depth_pairs[m]:
            for role in ("S", "D", "D-S"):
                sub = [r for r in summ if r["model"] == m and r["S"] == S and r["D"] == D and r["role"] == role]
                if sub:
                    mac = dict(model=m, dataset="_macro", S=S, D=D, role=role, n_q=sum(r["n_q"] for r in sub))
                    for k in ("correct", "natural", "capped", "n_gen", "n_reason", "n_final"):
                        if all(k in r for r in sub):
                            mac[k] = round(float(np.mean([r[k] for r in sub])), 4)
                    summ.append(mac)
    wcsv(f"{out}/summary.csv", summ)
    wcsv(f"{out}/strata.csv", strat)
    return summ, strat


def main():
    which = sys.argv[1]
    if which == "g0":
        rows, meta = load_g0()
        out = "results/phase_g/g0"
        run(rows, out, {m: [(1, DEEP[m])] for m in DEEP})
        unclosed = collections.Counter((r["model"], r["P"], r["closed"], r["capped"], r["from_ids"]) for r in rows)
        wcsv(f"{out}/unclosed.csv", [dict(model=k[0], P=k[1], closed=k[2], capped=k[3], counted_from_ids=k[4], n=v)
                                     for k, v in sorted(unclosed.items())])
        json.dump(meta, open(f"{out}/meta.json", "w"), indent=1)
        print(meta)
    else:
        rows = load_g1()
        out = "results/phase_g/g1"
        pairs = {"tml": [(1, 5), (1, 3), (3, 5)], "dory": [(1, 4), (1, 2), (2, 4)]}
        for split in ("all", "heldout", "dev"):
            sub = rows if split == "all" else [r for r in rows if r["split"] == split]
            run(sub, f"{out}/{split}", pairs)
        # parse failures, sensitivity and realized cost per model/depth/set
        cost = []
        for (m, P, ds), g in sorted(_group(rows, ("model", "P", "dataset")).items()):
            n = len(g)
            cost.append(dict(model=m, P=P, dataset=ds, n=n, acc=round(np.mean([r["correct"] for r in g]), 4),
                             acc_sens=round(np.mean([r["correct_sens"] for r in g]), 4),
                             parse_fail=round(np.mean([r["parse_fail"] for r in g]), 4),
                             cap=round(np.mean([r["capped"] for r in g]), 4),
                             gen_tokens=round(np.mean([r["n_gen"] for r in g]), 1),
                             prefill_tokens=round(np.mean([r["n_prompt"] for r in g]), 1),
                             core_passes_per_q=round(P * np.mean([r["n_prompt"] + r["n_gen"] for r in g]), 1),
                             wall_sec_per_q=round(np.mean([r["wall"] for r in g]), 2)))
        wcsv(f"{out}/cost_parse.csv", cost)


def _group(rows, keys):
    g = collections.defaultdict(list)
    for r in rows:
        g[tuple(r[k] for k in keys)].append(r)
    return g


if __name__ == "__main__":
    main()
