"""Phase D expansion §1: reanalysis of D2 continuations (separate from src/d2_stats.py outputs, which are preserved).

Pairing: within model / dataset / source depth, the two continuation depths are paired by exact prefix
(prefix_hash), question, site and replicate (same sampling seed). Seeds are averaged within question; the unit is the
question; 2000 question bootstrap draws (ratios recomputed inside each draw). Source depths are reported separately,
never pooled as independent observations.

Outputs (--out):
  ratio.csv        R(f) = 1 - mean(deep rem) / mean(shallow rem) at f=.25/.75 on the common question set, R(.25)-R(.75),
                   absolute savings, median per-question saving, accuracy difference (pp); populations
                   all / src_complete / src_incomplete / both_new_natural / both_new_correct (last two descriptive)
  offsets.csv      the same at fixed offsets 128/512/1024 on common support, with the source-length selection flag
  horizon.csv      f=.25 vs .75 with an identical additional-token horizon per question (the smaller of the two budgets):
                   restricted reasoning length min(rem, H), natural end within H, answer-within-H accuracy (no answer is
                   invented at the cutoff)
  truncation.csv   neither / shallow-only / deep-only / both truncated: share and contribution to the overall
                   length and accuracy differences
  outcomes.csv     correct / wrong / no_answer / parse_error / cap counts per depth
  pairing.csv      matched counts and exclusions
  python src/d2_reanalysis.py --raw outputs/phase_d/d2 --out results/phase_d_v2/reanalysis
"""
import argparse
import collections
import csv
import glob
import json
import math
import os
import random

from analyze import gpqa_letter, grade, last_boxed, mc_letter

END = {"tml": "<|end_message|>", "dory": "</think>"}
DEEP = {"tml": 5, "dory": 4}
B = 2000


def outcome(m, ds, gold, out, n_cont, finish, count):
    """count(text) -> tokens. Reasoning length = tokens before the end marker; censored at n_cont if never closed."""
    end = END[m]
    ended = end in out
    reasoning, final = out.split(end, 1) if ended else (out, "")
    rem = count(reasoning) if ended else n_cont
    if m == "tml":
        final = final.split("<|content_text|>", 1)[-1].split("<|end_message|>")[0]
    pred = last_boxed(final) if ended else None
    capped = finish == "length"
    if pred is None:
        cat = "cap" if capped else "no_answer"
    elif ds == "gpqa" and gpqa_letter(pred) is None or ds == "mmlupro" and mc_letter(pred, "ABCDEFGHIJ") is None:
        cat = "parse_error"
    else:
        cat = "correct" if grade(ds, pred, gold) else "wrong"
    natural = ended and not capped
    return dict(rem=rem, n_cont=n_cont, ended=ended, natural=natural, capped=capped, correct=cat == "correct",
                cat=cat)


SUBSETS = {"all": lambda r: True,
           "w1": lambda r: r.get("d2_w1", True),                        # pilot + wave-1 (cumulative)
           "w1_new": lambda r: r.get("d2_w1", False) and not r.get("d2_pilot", True),  # wave-1 new questions only
           "full_new": lambda r: not r.get("d2_pilot", True)}           # every non-pilot question


def load(raw_dirs, count_for, subset="all", models=None):
    """-> dict pair_key -> {cont_passes: row+outcome}; dedups identical rows (same key2/key)."""
    keep = SUBSETS[subset]
    seen, pairs, excl = set(), collections.defaultdict(dict), collections.Counter()
    for d in raw_dirs:
        for f in sorted(glob.glob(f"{d}/*_cont*.jsonl")):
            for l in open(f):
                r = json.loads(l)
                uid = r.get("key2") or r.get("key")
                if uid in seen:
                    excl["duplicate_row"] += 1
                    continue
                seen.add(uid)
                m = r["model"]
                if not keep(r) or (models and m not in models):
                    continue
                o = outcome(m, r["dataset"], r["gold"], r["out"], r["n_cont"], r["finish"], count_for(m))
                pk = (m, r["dataset"], r["src_passes"], r["site"], r["qid"], r["replicate"], r["prefix_hash"])
                if r["cont_passes"] in pairs[pk]:
                    excl["duplicate_attempt"] += 1
                    continue
                pairs[pk][r["cont_passes"]] = dict(o, k=r["k"], budget=r["budget"], src_trunc=r["src_trunc"],
                                                   seed=r["sampling_seed"], n_src=r["n_src_reason"])
    return pairs, excl


def paired(pairs, excl):
    """-> rows with shallow/deep outcomes for complete pairs only."""
    out = []
    for pk, v in pairs.items():
        m = pk[0]
        if 1 not in v or DEEP[m] not in v:
            excl["unmatched_depth"] += 1
            continue
        s, d = v[1], v[DEEP[m]]
        if s["seed"] != d["seed"]:
            excl["unmatched_seed"] += 1
            continue
        out.append(dict(model=m, dataset=pk[1], src=pk[2], site=pk[3], qid=pk[4], rep=pk[5], s=s, d=d,
                        src_trunc=s["src_trunc"], both_natural=s["natural"] and d["natural"],
                        both_correct=s["correct"] and d["correct"] and s["natural"] and d["natural"]))
    return out


def qmeans(rows, f):
    """question -> mean of f(row) over replicates"""
    acc = collections.defaultdict(list)
    for r in rows:
        acc[r["qid"]].append(f(r))
    return {q: sum(v) / len(v) for q, v in acc.items()}


def ratio(sh, dp):
    s = sum(sh) / len(sh) if sh else float("nan")
    return float("nan") if not sh or s == 0 else 1 - (sum(dp) / len(dp)) / s


def median(x):
    x = sorted(x)
    n = len(x)
    return float("nan") if not n else (x[n // 2] if n % 2 else (x[n // 2 - 1] + x[n // 2]) / 2)


def boot(qs, fn, seed=0):
    rng = random.Random(seed)
    vals = []
    for _ in range(B):
        v = fn([rng.choice(qs) for _ in qs])
        if not math.isnan(v):
            vals.append(v)
    vals.sort()
    if len(vals) < 20:
        return float("nan"), float("nan")
    return vals[int(.025 * len(vals))], vals[int(.975 * len(vals)) - 1]


def site_table(P, sites, metric_rem=lambda o, r: o["rem"]):
    """P: paired rows of one cell. Returns per-site {q: (shallow, deep, acc_s, acc_d)} on the common question set."""
    per = {}
    for st in sites:
        rows = [r for r in P if r["site"] == st]
        sh = qmeans(rows, lambda r: metric_rem(r["s"], r))
        dp = qmeans(rows, lambda r: metric_rem(r["d"], r))
        a_s = qmeans(rows, lambda r: float(r["s"]["correct"]))
        a_d = qmeans(rows, lambda r: float(r["d"]["correct"]))
        per[st] = {q: (sh[q], dp[q], a_s[q], a_d[q]) for q in sh}
    common = set.intersection(*[set(v) for v in per.values()]) if per else set()
    return {st: {q: v[q] for q in common} for st, v in per.items()}, sorted(common)


def summarize(tab, qs, sites, contrast=True):
    res = []

    def R(st, qq):
        return ratio([tab[st][q][0] for q in qq], [tab[st][q][1] for q in qq])

    for st in sites:
        sav = [tab[st][q][0] - tab[st][q][1] for q in qs]
        acc = [tab[st][q][3] - tab[st][q][2] for q in qs]
        lo, hi = boot(qs, lambda qq: R(st, qq))
        alo, ahi = boot(qs, lambda qq: sum(tab[st][q][0] - tab[st][q][1] for q in qq) / len(qq))
        plo, phi = boot(qs, lambda qq: 100 * sum(tab[st][q][3] - tab[st][q][2] for q in qq) / len(qq))
        res.append(dict(site=st, n_q=len(qs), R=R(st, qs), R_lo=lo, R_hi=hi,
                        mean_shallow=sum(tab[st][q][0] for q in qs) / max(1, len(qs)),
                        mean_deep=sum(tab[st][q][1] for q in qs) / max(1, len(qs)),
                        abs_saving=sum(sav) / max(1, len(sav)), abs_lo=alo, abs_hi=ahi, median_saving=median(sav),
                        acc_diff_pp=100 * sum(acc) / max(1, len(acc)), acc_lo=plo, acc_hi=phi))
    if contrast and len(sites) == 2 and qs:
        a, b = sites
        lo, hi = boot(qs, lambda qq: R(a, qq) - R(b, qq))
        res.append(dict(site=f"{a}_minus_{b}", n_q=len(qs), R=R(a, qs) - R(b, qs), R_lo=lo, R_hi=hi))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", nargs="+", default=["outputs/phase_d/d2"])
    ap.add_argument("--out", default="results/phase_d_v2/reanalysis")
    ap.add_argument("--subset", default="all", choices=sorted(SUBSETS))
    ap.add_argument("--models", default="")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    from transformers import AutoTokenizer
    from loops import MODELS
    toks = {}

    def count_for(m):
        if m not in toks:
            toks[m] = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
        t = toks[m]
        return lambda s: len(t(s, add_special_tokens=False)["input_ids"])

    pairs, excl = load(a.raw, count_for, a.subset, set(a.models.split(",")) if a.models else None)
    P = paired(pairs, excl)
    cells = sorted({(r["model"], r["dataset"], r["src"]) for r in P})
    pops = {"all": lambda r: True, "src_complete": lambda r: not r["src_trunc"], "src_incomplete": lambda r: r["src_trunc"],
            "both_new_natural": lambda r: r["both_natural"], "both_new_correct": lambda r: r["both_correct"]}
    W = collections.defaultdict(list)
    pairing = []
    for m, ds, src in cells:
        C = [r for r in P if (r["model"], r["dataset"], r["src"]) == (m, ds, src)]
        for pop, f in pops.items():
            Cp = [r for r in C if f(r)]
            tab, qs = site_table(Cp, ["frac_25", "frac_75"])
            nq25 = len({r["qid"] for r in Cp if r["site"] == "frac_25"})
            nq75 = len({r["qid"] for r in Cp if r["site"] == "frac_75"})
            pairing.append(dict(model=m, dataset=ds, src=src, population=pop, pairs=len(Cp), q_f25=nq25, q_f75=nq75,
                                q_common=len(qs), excluded_not_common=len(set([r["qid"] for r in Cp])) - len(qs)))
            if len(qs) >= 5:
                for row in summarize(tab, qs, ["frac_25", "frac_75"]):
                    W["ratio"].append(dict(model=m, dataset=ds, src=src, population=pop, **row))
        # f=0 (shared prefix; reported once, under source 1)
        if src == 1:
            tab, qs = site_table(C, ["frac_0"])
            if qs:
                for row in summarize(tab, qs, ["frac_0"], contrast=False):
                    W["ratio"].append(dict(model=m, dataset=ds, src="shared", population="all", **row))
        # fixed offsets on common support
        offs = ["off_128", "off_512", "off_1024"]
        tab, qs = site_table(C, offs)
        if len(qs) >= 5:
            allq = {r["qid"] for r in C}
            srclen = qmeans([r for r in C if r["site"] == "frac_25"], lambda r: r["s"]["n_src"])
            sel_in = [srclen[q] for q in qs if q in srclen]
            sel_all = [srclen[q] for q in allq if q in srclen]
            for row in summarize(tab, qs, offs, contrast=False):
                W["offsets"].append(dict(model=m, dataset=ds, src=src, **row, q_all=len(allq),
                                         mean_src_len_included=sum(sel_in) / max(1, len(sel_in)),
                                         mean_src_len_all=sum(sel_all) / max(1, len(sel_all))))
        # identical additional-token horizon for .25 vs .75 (smaller of the two budgets per question)
        H = {}
        for r in C:
            if r["site"] in ("frac_25", "frac_75"):
                H[r["qid"]] = min(H.get(r["qid"], 10 ** 9), r["s"]["budget"])
        rest = lambda o, r: min(o["rem"], H[r["qid"]])
        tab, qs = site_table(C, ["frac_25", "frac_75"], rest)
        if len(qs) >= 5:
            for row in summarize(tab, qs, ["frac_25", "frac_75"]):
                W["horizon"].append(dict(model=m, dataset=ds, src=src, metric="restricted_reasoning", **row))
            for st in ("frac_25", "frac_75"):
                rows = [r for r in C if r["site"] == st and r["qid"] in qs]
                for depth, key in (("shallow", "s"), ("deep", "d")):
                    endH = qmeans(rows, lambda r: float(r[key]["natural"] and r[key]["n_cont"] <= H[r["qid"]]))
                    accH = qmeans(rows, lambda r: float(r[key]["correct"] and r[key]["n_cont"] <= H[r["qid"]]))
                    W["horizon"].append(dict(model=m, dataset=ds, src=src, metric=f"within_H_{depth}", site=st, n_q=len(qs),
                                             natural_end_within_H=sum(endH.values()) / len(endH),
                                             answer_correct_within_H=sum(accH.values()) / len(accH)))
        # truncation decomposition per site and pooled over sites
        for st in sorted({r["site"] for r in C}) + ["pooled"]:
            rows = [r for r in C if st == "pooled" or r["site"] == st]
            N = len(rows)
            if not N:
                continue
            tot_len = sum(r["s"]["rem"] - r["d"]["rem"] for r in rows) / N
            tot_acc = 100 * sum(r["d"]["correct"] - r["s"]["correct"] for r in rows) / N
            for g, f in (("neither", lambda r: not r["s"]["capped"] and not r["d"]["capped"]),
                         ("shallow_only", lambda r: r["s"]["capped"] and not r["d"]["capped"]),
                         ("deep_only", lambda r: not r["s"]["capped"] and r["d"]["capped"]),
                         ("both", lambda r: r["s"]["capped"] and r["d"]["capped"])):
                G = [r for r in rows if f(r)]
                W["truncation"].append(dict(
                    model=m, dataset=ds, src=src, site=st, group=g, n_pairs=len(G), share=len(G) / N,
                    saving_contrib=sum(r["s"]["rem"] - r["d"]["rem"] for r in G) / N, saving_total=tot_len,
                    acc_contrib_pp=100 * sum(r["d"]["correct"] - r["s"]["correct"] for r in G) / N, acc_total_pp=tot_acc))
        for depth, key in (("shallow", "s"), ("deep", "d")):
            c = collections.Counter(r[key]["cat"] for r in C)
            W["outcomes"].append(dict(model=m, dataset=ds, src=src, depth=depth, n=len(C),
                                      **{k: c.get(k, 0) for k in ("correct", "wrong", "no_answer", "parse_error", "cap")}))
    W["pairing"] = pairing + [dict(model="_all", dataset="_exclusions", **excl)]
    for name, rows in W.items():
        keys = []
        for r in rows:
            keys += [k for k in r if k not in keys]
        with open(f"{a.out}/{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            for r in rows:
                w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    print(f"[d2_reanalysis] pairs={len(P)} exclusions={dict(excl)} -> {a.out}")


if __name__ == "__main__":
    main()
