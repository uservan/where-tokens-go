"""Phase H statistics (CPU): H2 primary + exploratory, H3, H4, H5, H6. Runs on whatever is complete (partial allowed).

Common rules: unit = base instance (or question); seeds averaged within instance first; equal weight per stratum cell
(H2-H4: family x length; H5/H6: dataset); cluster bootstrap by instance with resampling within cells (10,000 draws,
seed 417); centered two-sided p with plus-one. Primary H2: Holm over four tests (2 outcomes x 2 models), 95% CIs and
simultaneous 98.75% intervals. Exploratory contrasts: BH within lane (q_bh).
  python src/h_stats.py [h2 h3 h4 h5 h6]  -> results/phase_h/{h2,h3,h4,h5,h6}/*.csv, figures
"""
import collections
import glob
import json
import os
import sys

import numpy as np

from g_baseline import wcsv
from h_gen import load_jsonl

RES = "results/phase_h"
B, SEED = 10000, 417
SD = {"tml": (1, 5), "dory": (1, 4)}
MID = {"tml": 3, "dory": 2}


def boot(values, cells, b=B, seed=SEED):
    """-> point, bootstrap array (equal weight per cell, resampling instances within cells)."""
    v = np.asarray(values, float)
    groups = collections.defaultdict(list)
    for i, c in enumerate(cells):
        groups[c].append(i)
    keys = sorted(groups)
    point = float(np.mean([v[groups[k]].mean() for k in keys]))
    rng = np.random.default_rng(seed)
    bs = np.zeros(b)
    for k in keys:
        x = v[groups[k]]
        idx = rng.integers(0, len(x), size=(b, len(x)))
        bs += x[idx].mean(1)
    bs /= len(keys)
    return point, bs


def summarize(point, bs, level=.95):
    a = (1 - level) / 2
    lo, hi = np.percentile(bs, [100 * a, 100 * (1 - a)])
    p = (1 + np.sum(np.abs(bs - point) >= abs(point))) / (len(bs) + 1)
    return float(lo), float(hi), float(p)


def holm(ps):
    m, order = len(ps), sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * m, 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (m - k) * ps[i]))
        adj[i] = run
    return adj


def bh(ps):
    ps = np.asarray(ps, float)
    n = len(ps)
    if n == 0:
        return []
    o = np.argsort(ps)
    q = np.empty(n)
    prev = 1.0
    for i in range(n - 1, -1, -1):
        prev = min(prev, ps[o[i]] * n / (i + 1))
        q[o[i]] = prev
    return list(q)


def contrast(rows, val, cell=lambda r: (r["family"], r["length"]), label=None, min_n=5):
    """rows: list of instance-level dicts; val(r) -> float or None."""
    v, c = [], []
    for r in rows:
        x = val(r)
        if x is not None and np.isfinite(x):
            v.append(x)
            c.append(cell(r))
    if len(v) < min_n:
        return dict(label or {}, n=len(v), estimate=None, lo=None, hi=None, p=None)
    pt, bs = boot(v, c)
    lo, hi, p = summarize(pt, bs)
    return dict(label or {}, n=len(v), estimate=round(pt, 5), lo=round(lo, 5), hi=round(hi, 5), p=round(p, 5), _bs=bs)


def strip(rows):
    return [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]


def add_bh(rows):
    idx = [i for i, r in enumerate(rows) if r.get("p") is not None]
    q = bh([rows[i]["p"] for i in idx])
    for i, qq in zip(idx, q):
        rows[i]["q_bh"] = round(float(qq), 5)
    return rows


def acct():
    return load_jsonl("outputs/phase_h/h1/acct.jsonl")


# ---------------------------------------------------------------- H2
def h2():
    out = f"{RES}/h2"
    os.makedirs(out, exist_ok=True)
    A = [r for r in acct() if r["task"] == "h2"]
    # descriptive: accuracy / cap / tokens vs required updates, all runs (errors and censored runs included)
    desc = []
    g = collections.defaultdict(list)
    for r in A:
        g[(r["model"], r["P"], r["seed"], r["family"], r["length"])].append(r)
    for k, v in sorted(g.items()):
        desc.append(dict(model=k[0], P=k[1], seed=k[2], family=k[3], length=k[4], n=len(v),
                         correct=round(np.mean([r["correct"] for r in v]), 4), cap=round(np.mean([r["cap"] for r in v]), 4),
                         gen_tokens=round(np.mean([r["n_gen"] for r in v]), 1), reason_tokens=round(np.mean([r["n_reason_tok"] for r in v]), 1),
                         cov_lo=round(np.mean([r["cov_lo"] for r in v]), 4), cov_hi=round(np.mean([r["cov_hi"] for r in v]), 4),
                         wrong_updates=round(np.mean([r["n_wrong"] for r in v]), 3), repeats=round(np.mean([r["n_repeats"] for r in v]), 3),
                         tokens_per_required_update=round(np.mean([r["n_reason_tok"] / r["length"] for r in v]), 1)))
    wcsv(f"{out}/by_cell.csv", desc)
    # pairs
    idx = collections.defaultdict(dict)
    for r in A:
        idx[(r["model"], r["base"], r["seed"])][r["P"]] = r
    prim, expl = [], []
    pair_rows = {}
    for m, (S, D) in SD.items():
        pairs = [(v[S], v[D]) for (mm, b, s), v in idx.items() if mm == m and s == 8101 and S in v and D in v]
        pair_rows[m] = pairs
        sets = {
            "primary": [p for p in pairs if p[0]["split"] == "blind" and p[0]["h2_idx"] >= 50],
            "blind_all": [p for p in pairs if p[0]["split"] == "blind"],
            "dev": [p for p in pairs if p[0]["split"] == "dev"],
            # audit-passing families only (swap recall .895 < .90 on the fresh v2 sample)
            "primary_excl_swap": [p for p in pairs if p[0]["split"] == "blind" and p[0]["h2_idx"] >= 50 and p[0]["family"] != "swap"],
        }
        for sname, ps in sets.items():
            ok = [(s, d) for s, d in ps if s["correct"] and d["correct"] and not s["cap"] and not d["cap"]]
            base = dict(model=m, S=S, D=D, sample=sname, n_pairs_all=len(ps), n_pairs_correct_uncapped=len(ok))
            cell = lambda p: (p[0]["family"], p[0]["length"])
            c1 = contrast(ok, lambda p: p[1]["cov_lo"] - p[0]["cov_lo"], cell, dict(base, outcome="coverage_D_minus_S"))

            def fu(p):
                s, d = p
                al = [j for j in s["fu_tok"] if j in d["fu_tok"]]
                return float(np.mean([s["fu_tok"][j] - d["fu_tok"][j] for j in al])) if al else None
            c2 = contrast(ok, fu, cell, dict(base, outcome="first_update_tokens_S_minus_D"))
            c2["n_with_aligned_update"] = c2["n"]
            if sname == "primary":
                prim += [c1, c2]
            else:
                expl += [c1, c2]
            # selection sensitivity: all pairs
            expl.append(contrast(ps, lambda p: p[1]["cov_lo"] - p[0]["cov_lo"], cell, dict(base, outcome="coverage_D_minus_S_allpairs")))
            expl.append(contrast(ok, lambda p: p[1]["cov_hi"] - p[0]["cov_hi"], cell, dict(base, outcome="coverage_upper_D_minus_S")))
            expl.append(contrast(ps, fu, cell, dict(base, outcome="first_update_tokens_S_minus_D_allpairs")))
            expl.append(contrast(ps, lambda p: float(p[1]["correct"]) - float(p[0]["correct"]), cell, dict(base, outcome="accuracy_D_minus_S")))
            expl.append(contrast(ps, lambda p: p[0]["n_gen"] - p[1]["n_gen"], cell, dict(base, outcome="gen_tokens_S_minus_D_allpairs")))
            for bk in ("first_update", "restatement", "wrong", "connective", "unknown", "final"):
                expl.append(contrast(ok, lambda p, bk=bk: p[0]["buckets"][bk] - p[1]["buckets"][bk], cell,
                                     dict(base, outcome=f"bucket_tokens_S_minus_D:{bk}")))
            # first-update cost split: shared steps, S-only and D-only spans (signed, S - D)
            expl.append(contrast(ok, lambda p: sum(p[0]["fu_tok"][j] - p[1]["fu_tok"][j] for j in p[0]["fu_tok"] if j in p[1]["fu_tok"]), cell,
                                 dict(base, outcome="first_update_tokens_shared_S_minus_D_total")))
            expl.append(contrast(ok, lambda p: sum(p[0]["fu_tok"][j] for j in p[0]["fu_tok"] if j not in p[1]["fu_tok"]), cell,
                                 dict(base, outcome="first_update_tokens_S_only")))
            expl.append(contrast(ok, lambda p: -sum(p[1]["fu_tok"][j] for j in p[1]["fu_tok"] if j not in p[0]["fu_tok"]), cell,
                                 dict(base, outcome="first_update_tokens_minus_D_only")))
            expl.append(contrast(ok, lambda p: p[0]["n_wrong"] - p[1]["n_wrong"], cell, dict(base, outcome="wrong_updates_S_minus_D")))
            expl.append(contrast(ok, lambda p: p[0]["n_repeats"] - p[1]["n_repeats"], cell, dict(base, outcome="repeated_updates_S_minus_D")))
            expl.append(contrast(ok, lambda p: (p[1]["ambiguous"] - p[0]["ambiguous"]) / p[0]["eligible"], cell,
                                 dict(base, outcome="ambiguous_share_D_minus_S")))
    # middle depths (adjacent, seed 8101 + 8102 pooled per instance when present)
    for m, (S, D) in SD.items():
        M = MID[m]
        for a, b in ((S, M), (M, D)):
            ps = []
            for (mm, base_, s), v in idx.items():
                if mm == m and a in v and b in v and v[a]["split"] == "blind":
                    ps.append((v[a], v[b]))
            ok = [(s, d) for s, d in ps if s["correct"] and d["correct"] and not s["cap"] and not d["cap"]]
            base = dict(model=m, S=a, D=b, sample="blind_adjacent_both_seeds", n_pairs_all=len(ps), n_pairs_correct_uncapped=len(ok))
            cell = lambda p: (p[0]["family"], p[0]["length"])
            expl.append(contrast(ok, lambda p: p[1]["cov_lo"] - p[0]["cov_lo"], cell, dict(base, outcome="coverage_D_minus_S")))
            expl.append(contrast(ps, lambda p: p[0]["n_gen"] - p[1]["n_gen"], cell, dict(base, outcome="gen_tokens_S_minus_D_allpairs")))
    # Holm + simultaneous intervals for the primary family
    ps_ = [r["p"] if r["p"] is not None else 1.0 for r in prim]
    for r, a in zip(prim, holm(ps_)):
        r["p_holm"] = round(a, 5)
        if r.get("_bs") is not None:
            lo, hi, _ = summarize(r["estimate"], r["_bs"], level=1 - .05 / 4)
            r["lo_98.75"], r["hi_98.75"] = round(lo, 5), round(hi, 5)
            if r["outcome"] == "coverage_D_minus_S":
                r["within_pm3pp_simultaneous"] = bool(lo > -.03 and hi < .03)
    wcsv(f"{out}/primary.csv", strip(prim))
    wcsv(f"{out}/exploratory.csv", strip(add_bh(expl)))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(2, 4, figsize=(15, 6.5), sharex=True)
        for j, fam in enumerate(("modaff", "swap", "pointer", "bool")):
            for m, ls in (("tml", "-"), ("dory", "--")):
                for P in sorted({d["P"] for d in desc if d["model"] == m}):
                    sub = sorted([d for d in desc if d["model"] == m and d["P"] == P and d["family"] == fam and d["seed"] == 8101], key=lambda d: d["length"])
                    if not sub:
                        continue
                    ax[0, j].plot([d["length"] for d in sub], [d["correct"] for d in sub], ls, marker="o", label=f"{m} P{P}")
                    ax[1, j].plot([d["length"] for d in sub], [d["reason_tokens"] for d in sub], ls, marker="o", label=f"{m} P{P}")
            ax[0, j].set_title(fam)
            ax[1, j].set_xlabel("required updates (chain length)")
        ax[0, 0].set_ylabel("accuracy")
        ax[1, 0].set_ylabel("reasoning tokens")
        ax[0, 0].legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(f"{out}/accuracy_tokens_vs_length.png", dpi=130)
    except Exception as e:
        print("plot failed", e)
    print("h2", [(r["model"], r["outcome"], r["n"], r["estimate"], r["p"], r.get("p_holm")) for r in prim])


# ---------------------------------------------------------------- H3
def h3():
    out = f"{RES}/h3"
    os.makedirs(out, exist_ok=True)
    A = acct()
    man = {r["base"]: r for r in map(json.loads, open("outputs/phase_h/manifest/h2_instances.jsonl"))}
    ids = {b for b, r in man.items() if not r["pilot"] and r["h3_idx"] < 75}
    R = [r for r in A if r["base"] in ids and r["seed"] == 8101 and ((r["task"] == "h2") or r["task"] == "h3")]
    by = collections.defaultdict(dict)
    for r in R:
        by[(r["model"], r["base"])][(r["arm"], r["P"])] = r
    desc = []
    g = collections.defaultdict(list)
    for r in R:
        g[(r["model"], r["P"], r["arm"])].append(r)
    for (m, P, arm), v in sorted(g.items()):
        pres = [r for r in v if r["present"] > 0]
        desc.append(dict(model=m, P=P, arm=arm, n=len(v), correct=round(np.mean([r["correct"] for r in v]), 4),
                         cap=round(np.mean([r["cap"] for r in v]), 4), gen_tokens=round(np.mean([r["n_gen"] for r in v]), 1),
                         reason_tokens=round(np.mean([r["n_reason_tok"] for r in v]), 1), coverage=round(np.mean([r["cov_lo"] for r in v]), 4),
                         first_update_tok_per_step=round(np.mean([np.mean(list(r["fu_tok"].values())) for r in pres]), 2) if pres else None,
                         fmt_complete=round(np.mean([r.get("fmt_complete", False) for r in v]), 4) if arm == "compact" else None,
                         fmt_exact=round(np.mean([r.get("fmt_exact", False) for r in v]), 4) if arm == "compact" else None,
                         fmt_in_reasoning=round(np.mean([bool(r.get("fmt_in_reasoning")) for r in v]), 4) if arm == "compact" else None,
                         fmt_only_in_final=round(np.mean([bool(r.get("fmt_only_in_final")) for r in v]), 4) if arm == "compact" else None,
                         free_tokens_before_format=round(np.mean([r["free_tokens_before_format"] for r in v if r.get("free_tokens_before_format") is not None]), 1)
                         if arm == "compact" and any(r.get("free_tokens_before_format") is not None for r in v) else None))
    wcsv(f"{out}/arms.csv", desc)
    con = []
    for m, (S, D) in SD.items():
        rows = [dict(v, _base=b) for (mm, b), v in by.items() if mm == m]
        cell = lambda r: (man[r["_base"]]["family"], man[r["_base"]]["length"])
        sav = lambda r, arm, k="n_gen": (r[(arm, S)][k] - r[(arm, D)][k]) if (arm, S) in r and (arm, D) in r else None
        for arm in ("natural", "compact", "prose"):
            con.append(contrast(rows, lambda r, arm=arm: sav(r, arm), cell, dict(model=m, contrast=f"depth_saving_tokens_{arm}")))
            con.append(contrast(rows, lambda r, arm=arm: (float(r[(arm, D)]["correct"]) - float(r[(arm, S)]["correct"])) if (arm, S) in r and (arm, D) in r else None,
                                cell, dict(model=m, contrast=f"accuracy_D_minus_S_{arm}")))
        for arm in ("compact", "prose"):
            con.append(contrast(rows, lambda r, arm=arm: (sav(r, "natural") - sav(r, arm)) if sav(r, "natural") is not None and sav(r, arm) is not None else None,
                                cell, dict(model=m, contrast=f"saving_natural_minus_{arm}")))
            con.append(contrast(rows, lambda r, arm=arm: ((sav(r, "natural", "n_reason_tok") - sav(r, arm, "n_reason_tok"))
                                                          if sav(r, "natural", "n_reason_tok") is not None and sav(r, arm, "n_reason_tok") is not None else None),
                                cell, dict(model=m, contrast=f"reason_saving_natural_minus_{arm}")))
    wcsv(f"{out}/contrasts.csv", strip(add_bh(con)))
    print("h3", [(r["model"], r["contrast"], r["n"], r["estimate"]) for r in con if "saving_natural" in r["contrast"]])


# ---------------------------------------------------------------- H4
def h4():
    out = f"{RES}/h4"
    os.makedirs(out, exist_ok=True)
    R = [r for r in acct() if r["task"] == "h4"]
    desc = []
    g = collections.defaultdict(list)
    for r in R:
        g[(r["model"], r["P"], r["budget"], r["arm"])].append(r)
    for (m, P, bud, arm), v in sorted(g.items()):
        desc.append(dict(model=m, P=P, budget=bud, arm=arm, n=len(v), correct=round(np.mean([r["correct"] for r in v]), 4),
                         cap=round(np.mean([r["cap"] for r in v]), 4),
                         mid_regenerated=round(np.mean([bool(r.get("mid_regenerated")) for r in v]), 4),
                         wrong_answer=round(np.mean([bool(r.get("wrong_answer")) for r in v]), 4),
                         cont_tokens=round(np.mean([r["n_gen"] for r in v]), 1),
                         net_tokens_incl_insertion=round(np.mean([r["n_gen"] + r["n_prefix_tok"] for r in v]), 1),
                         leak=round(np.mean([bool(r.get("leak")) for r in v]), 4)))
    wcsv(f"{out}/arms.csv", desc)
    con = []
    for bud in (4096, 8192):
        for m, (S, D) in SD.items():
            inst = collections.defaultdict(lambda: collections.defaultdict(list))
            meta = {}
            for r in R:
                if r["model"] == m and r["budget"] == bud:
                    for meas in ("correct", "cap", "wrong_answer", "mid_regenerated"):
                        inst[(r["base"], meas)][(r["arm"], r["P"])].append(float(bool(r.get(meas))))
                    inst[(r["base"], "net")][(r["arm"], r["P"])].append(r["n_gen"] + r["n_prefix_tok"])
                    meta[r["base"]] = (r["family"], r["length"])
            bases = sorted(meta)
            mean = lambda b, meas, arm, P: np.mean(inst[(b, meas)][(arm, P)]) if inst[(b, meas)].get((arm, P)) else None
            rows = [dict(base=b, family=meta[b][0], length=meta[b][1]) for b in bases]

            def did(r, arm, ref, meas="correct"):
                v = [mean(r["base"], meas, x, P) for x in (arm, ref) for P in (S, D)]
                if any(x is None for x in v):
                    return None
                aS, rS, aD, rD = v[0], v[2], v[1], v[3]
                return (aS - rS) - (aD - rD)
            for arm, ref, nm in (("intact", "neutral", "PRIMARY_EXPLORATORY_intact_minus_neutral"), ("intact", "deleted", "intact_minus_deleted"),
                                 ("incorrect", "intact", "incorrect_minus_intact"), ("superseded", "intact", "superseded_minus_intact"),
                                 ("neutral", "deleted", "neutral_minus_deleted")):
                con.append(contrast(rows, lambda r, arm=arm, ref=ref: did(r, arm, ref), label=dict(model=m, budget=bud, contrast=f"{nm}_S_minus_D", measure="correct")))
                for P in (S, D):
                    con.append(contrast(rows, lambda r, arm=arm, ref=ref, P=P: (mean(r["base"], "correct", arm, P) - mean(r["base"], "correct", ref, P))
                                        if mean(r["base"], "correct", arm, P) is not None and mean(r["base"], "correct", ref, P) is not None else None,
                                        label=dict(model=m, budget=bud, contrast=f"{nm}_at_P{P}", measure="correct")))
            for P in (S, D):
                con.append(contrast(rows, lambda r, P=P: mean(r["base"], "wrong_answer", "incorrect", P), label=dict(model=m, budget=bud, contrast=f"wrong_state_propagation_P{P}", measure="wrong_answer")))
                con.append(contrast(rows, lambda r, P=P: mean(r["base"], "mid_regenerated", "deleted", P), label=dict(model=m, budget=bud, contrast=f"midpoint_regenerated_deleted_P{P}", measure="mid_regenerated")))
            con.append(contrast(rows, lambda r: (mean(r["base"], "wrong_answer", "incorrect", S) - mean(r["base"], "wrong_answer", "incorrect", D))
                                if mean(r["base"], "wrong_answer", "incorrect", S) is not None and mean(r["base"], "wrong_answer", "incorrect", D) is not None else None,
                                label=dict(model=m, budget=bud, contrast="wrong_state_propagation_S_minus_D", measure="wrong_answer")))
    wcsv(f"{out}/contrasts.csv", strip(add_bh(con)))
    print("h4", [(r["model"], r["budget"], r["contrast"], r["n"], r["estimate"], r["p"]) for r in con if "PRIMARY" in r["contrast"]])


# ---------------------------------------------------------------- H5
def h5():
    out = f"{RES}/h5"
    os.makedirs(out, exist_ok=True)
    from g5_run import items
    from g5_stats import grade
    from h5_run import paths, DEEP, ARMS
    its = {it["qid"]: it for it in items()}
    CUTS = (2048, 4096, 8192, 16384)
    rows = []
    for m in DEEP:
        ext = {}
        for f in glob.glob(f"outputs/phase_h/gen/h5_{m}_p*.jsonl"):
            for r in load_jsonl(f):
                ext[(r["qid"], r["seed"], r["arm"])] = r
        tokd = None
        for x in paths(m):
            e = ext.get((x["qid"], x["seed"], x["arm"]))
            if not x["finished"] and e is None:
                continue  # extension pending
            from transformers import AutoTokenizer
            if tokd is None:
                from loops import MODELS
                tokd = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
            g5text = tokd.decode(x["gen_ids"], skip_special_tokens=False)
            text = g5text + (e["ext_text"] if e and e.get("ext_text") else "")
            n_total = x["n_cont"] + (len(e["ext_ids"]) if e and e.get("ext_ids") else 0)
            finished = x["finished"] or (e is not None and e.get("ext_finish") not in (None, "length"))
            corr = bool(grade(its[x["qid"]], m, text)) if finished else False
            # cost: core passes over generated tokens (window arms: deep inside the window); prefill ignored here
            D = DEEP[m]
            if x["arm"] == "all_D":
                passes = D * n_total
            elif x["arm"].startswith("deep"):
                W = int(x["arm"][4:])
                passes = 256 + D * min(W, max(0, n_total - 256)) + max(0, n_total - 256 - W)
            else:
                passes = n_total
            for c in CUTS:
                done_c = finished and n_total <= c
                rows.append(dict(model=m, qid=x["qid"], dataset=its[x["qid"]]["dataset"], seed=x["seed"], arm=x["arm"], cut=c,
                                 status="completed_correct" if done_c and corr else ("completed_wrong" if done_c else "unfinished"),
                                 correct=float(done_c and corr), unfinished=float(not done_c),
                                 passes=min(passes, passes * c / max(1, n_total)) if n_total > c else passes,
                                 status_g5=("completed_correct" if x["finished"] and corr else ("completed_wrong" if x["finished"] else "unfinished"))))
    desc, con, trans = [], [], []
    g = collections.defaultdict(list)
    for r in rows:
        g[(r["model"], r["arm"], r["cut"])].append(r)
    for (m, arm, c), v in sorted(g.items()):
        desc.append(dict(model=m, arm=arm, cut=c, n_paths=len(v), correct=round(np.mean([r["correct"] for r in v]), 4),
                         unfinished=round(np.mean([r["unfinished"] for r in v]), 4), core_passes=round(np.mean([r["passes"] for r in v]), 1)))
    wcsv(f"{out}/budget_curves.csv", desc)
    for m in DEEP:
        q = collections.defaultdict(lambda: collections.defaultdict(list))
        for r in rows:
            if r["model"] == m:
                q[(r["qid"], r["cut"])][r["arm"]].append(r["correct"])
        qids = sorted({k[0] for k in q})
        ds = {r["qid"]: r["dataset"] for r in rows}
        for a, b in (("all_D", "all_S"), ("deep512", "sham512"), ("deep2048", "sham2048")):
            for c in CUTS:
                rr = [dict(qid=x) for x in qids if a in q[(x, c)] and b in q[(x, c)] and len(q[(x, c)][a]) == len(q[(x, c)][b])]
                con.append(contrast(rr, lambda r: np.mean(q[(r["qid"], c)][a]) - np.mean(q[(r["qid"], c)][b]), lambda r: (ds[r["qid"]],),
                                    dict(model=m, contrast=f"{a}-{b}", cut=c)))
            rr = [dict(qid=x) for x in qids if all(k in q[(x, c)] for c in (4096, 16384) for k in (a, b))]
            con.append(contrast(rr, lambda r: (np.mean(q[(r["qid"], 16384)][a]) - np.mean(q[(r["qid"], 16384)][b]))
                                - (np.mean(q[(r["qid"], 4096)][a]) - np.mean(q[(r["qid"], 4096)][b])), lambda r: (ds[r["qid"]],),
                                dict(model=m, contrast=f"{a}-{b}", cut="change_4096_to_16384")))
        for arm in ARMS:
            t = collections.Counter()
            byp = {}
            for r in rows:
                if r["model"] == m and r["arm"] == arm and r["cut"] in (4096, 16384):
                    byp.setdefault((r["qid"], r["seed"]), {})[r["cut"]] = r["status"]
            for v in byp.values():
                if 4096 in v and 16384 in v:
                    t[(v[4096], v[16384])] += 1
            for (a_, b_), n in sorted(t.items()):
                trans.append(dict(model=m, arm=arm, at_4096=a_, at_16384=b_, n=n))
    wcsv(f"{out}/contrasts.csv", strip(add_bh(con)))
    wcsv(f"{out}/transitions.csv", trans)
    rep = []
    for f in glob.glob("outputs/phase_h/gen/h5repro_*.jsonl"):
        R = load_jsonl(f)
        if R:
            rep.append(dict(file=os.path.basename(f), n=len(R), exact=round(np.mean([r["exact"] for r in R]), 4),
                            mean_first_divergence=round(np.mean([r["first_divergence"] for r in R]), 1),
                            mean_len=round(np.mean([r["n"] for r in R]), 1)))
    wcsv(f"{out}/repro_4096.csv", rep)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        for i, m in enumerate(DEEP):
            for arm in ARMS:
                sub = sorted([d for d in desc if d["model"] == m and d["arm"] == arm], key=lambda d: d["cut"])
                ax[i].plot([d["cut"] for d in sub], [d["correct"] for d in sub], marker="o", label=arm)
            ax[i].set_xscale("log", base=2)
            ax[i].set_title(m)
            ax[i].set_xlabel("continuation deadline (tokens)")
            ax[i].set_ylabel("correct and complete at deadline")
        ax[0].legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(f"{out}/budget_curves.png", dpi=130)
    except Exception as e:
        print("plot failed", e)
    print("h5", [(r["model"], r["contrast"], r["cut"], r["n"], r["estimate"], r["p"]) for r in con])


# ---------------------------------------------------------------- H6
def h6():
    out = f"{RES}/h6"
    os.makedirs(out, exist_ok=True)
    args = [r for r in load_jsonl("outputs/phase_h/h1/args.jsonl")]
    H6 = [r for r in args if r["src"] == "h6"]
    desc = []
    g = collections.defaultdict(list)
    for r in args:
        g[(r["src"], r["model"], r["P"], r["dataset"], r.get("order"))].append(r)
    for k, v in sorted(g.items(), key=str):
        desc.append(dict(src=k[0], model=k[1], P=k[2], dataset=k[3], order=k[4], n=len(v), correct=round(np.mean([r["correct"] for r in v]), 4),
                         cap=round(np.mean([r["cap"] for r in v]), 4), gen_tokens=round(np.mean([r["n_gen"] for r in v]), 1),
                         options_considered=round(np.mean([r["options_considered"] for r in v]), 3),
                         returns_to_rejected=round(np.mean([r["returns_to_rejected"] for r in v]), 3),
                         answer_revisions=round(np.mean([r["answer_revisions"] for r in v]), 3),
                         tok_per_option=round(np.mean([np.mean(list(r["tok_per_option"].values())) for r in v if r["tok_per_option"]]), 1)))
    wcsv(f"{out}/generation.csv", desc)
    con = []
    for m, (S, D) in SD.items():
        by = collections.defaultdict(dict)
        for r in H6:
            if r["model"] == m:
                by[(r["qid"], r["order"])].setdefault(r["P"], []).append(r)
        rows = [dict(k=k, ds=k[0].split("-")[1], v=v) for k, v in by.items() if S in v and D in v]
        mean = lambda r, P, f: np.mean([float(x[f]) for x in r["v"][P]])
        for f, sign in (("correct", "D_minus_S"), ("n_gen", "S_minus_D"), ("options_considered", "S_minus_D"), ("returns_to_rejected", "S_minus_D"),
                        ("answer_revisions", "S_minus_D")):
            fn = (lambda r, f=f: mean(r, D, f) - mean(r, S, f)) if sign == "D_minus_S" else (lambda r, f=f: mean(r, S, f) - mean(r, D, f))
            for order in ("original", "balanced", "both"):
                rr = [r for r in rows if order == "both" or r["k"][1] == order]
                con.append(contrast(rr, fn, lambda r: (r["ds"],), dict(model=m, contrast=f"{f}_{sign}", order=order)))
    # probabilities at cuts
    prob = []
    pc = []
    for m, (S, D) in SD.items():
        P = []
        for f in glob.glob(f"outputs/phase_h/gen/h6prob_{m}_r*.jsonl"):
            P += load_jsonl(f)
        if not P:
            continue
        idx = collections.defaultdict(dict)
        for r in P:
            idx[(r["src_key"], r["cut"], r["rep"])][r["reader"]] = r
        surv = collections.Counter()
        for r in P:
            if r["rep"] == 0 and r["reader"] == S:
                surv[(r["src_P"], r["cut"], r.get("survived", False))] += 1
        for (sp, c, sv), n in sorted(surv.items()):
            prob.append(dict(model=m, src_P=sp, cut=c, survived=sv, n=n))
        for sp in (S, D):
            for c in (0, 256, 512, 1024, 2048):
                rr = [dict(v, ds=v[S]["dataset"], qid=v[S]["qid"]) for (k, cc, rep), v in idx.items()
                      if cc == c and rep == 0 and S in v and D in v and v[S].get("survived") and v[S]["src_P"] == sp
                      and v[S].get("margin") is not None and v[D].get("margin") is not None]
                for meas in ("margin", "gold_p", "entropy"):
                    pc.append(contrast(rr, lambda r, meas=meas: r[D][meas] - r[S][meas], lambda r: (r["ds"],),
                                       dict(model=m, src_P=sp, cut=c, contrast=f"{meas}_readerD_minus_readerS")))
                pc.append(contrast(rr, lambda r: float(r[D]["argmax"] != r[S]["argmax"]), lambda r: (r["ds"],),
                                   dict(model=m, src_P=sp, cut=c, contrast="reader_disagreement")))
                # same-depth repeat noise (prefixes scored twice by the same reader)
                for rd in (S, D):
                    rn = [(v[rd], idx.get((k, cc, 1), {}).get(rd)) for (k, cc, rep), v in idx.items() if cc == c and rep == 0 and rd in v]
                    rn = [(a, b) for a, b in rn if b is not None and a.get("margin") is not None and b.get("margin") is not None and a["src_P"] == sp]
                    if rn:
                        pc.append(dict(model=m, src_P=sp, cut=c, contrast=f"repeat_noise_abs_margin_reader{rd}", n=len(rn),
                                       estimate=round(float(np.mean([abs(a["margin"] - b["margin"]) for a, b in rn])), 5)))
        # option switches along cuts (same reader, same source)
        for rd in (S, D):
            seqs = collections.defaultdict(dict)
            for r in P:
                if r["reader"] == rd and r["rep"] == 0 and r.get("survived") and r.get("argmax"):
                    seqs[r["src_key"]][r["cut"]] = (r["argmax"], r["dataset"], r["src_P"])
            vals = []
            for k, v in seqs.items():
                cs = sorted(v)
                if len(cs) >= 2:
                    vals.append(dict(ds=v[cs[0]][1], sw=sum(v[a][0] != v[b][0] for a, b in zip(cs, cs[1:])) / (len(cs) - 1)))
            pc.append(contrast(vals, lambda r: r["sw"], lambda r: (r["ds"],), dict(model=m, contrast=f"option_switch_rate_reader{rd}")))
    wcsv(f"{out}/contrasts.csv", strip(add_bh(con)))
    wcsv(f"{out}/prob_survival.csv", prob)
    wcsv(f"{out}/prob_contrasts.csv", strip(add_bh(pc)))
    print("h6", [(r["model"], r["contrast"], r["order"], r["n"], r["estimate"]) for r in con if r["order"] == "both"])


def nat():
    """Natural-data proxies (exploratory): verified equations in G1 SVAMP / Minerva traces; logic argument metrics in G1
    LogiQA / ReClor traces. S vs D on the same question (seeds averaged)."""
    out = f"{RES}/h1_natural"
    os.makedirs(out, exist_ok=True)
    E = load_jsonl("outputs/phase_h/h1/eqs.jsonl")
    G = [r for r in load_jsonl("outputs/phase_h/h1/args.jsonl") if r["src"] == "g1"]
    desc, con = [], []
    for name, R, fields in (("math_equations", E, ("eq_unique_verified", "eq_wrong", "n_reason_tok")),
                            ("logic_arguments", G, ("options_considered", "returns_to_rejected", "answer_revisions", "n_gen"))):
        g = collections.defaultdict(list)
        for r in R:
            g[(r["model"], r["P"], r["dataset"])].append(r)
        for k, v in sorted(g.items()):
            d = dict(proxy=name, model=k[0], P=k[1], dataset=k[2], n=len(v))
            for f in fields:
                d[f] = round(float(np.mean([r[f] for r in v])), 3)
            if name == "math_equations":
                t = [r["tok_per_unique_verified"] for r in v if r["tok_per_unique_verified"]]
                d["tok_per_unique_verified_eq"] = round(float(np.mean(t)), 1) if t else None
            desc.append(d)
        for m, (S, D) in SD.items():
            by = collections.defaultdict(lambda: collections.defaultdict(list))
            for r in R:
                if r["model"] == m:
                    by[r["qid"]][r["P"]].append(r)
            rows = [dict(q=q, ds=v[S][0]["dataset"], v=v) for q, v in by.items() if S in v and D in v]
            for f in fields:
                con.append(contrast(rows, lambda r, f=f: np.mean([x[f] for x in r["v"][S]]) - np.mean([x[f] for x in r["v"][D]]),
                                    lambda r: (r["ds"],), dict(proxy=name, model=m, contrast=f"{f}_S_minus_D")))
    wcsv(f"{out}/by_depth.csv", desc)
    wcsv(f"{out}/contrasts.csv", strip(add_bh(con)))


def main():
    todo = sys.argv[1:] or ["h2", "h3", "h4", "h5", "h6", "nat"]
    for t in todo:
        try:
            globals()[t]()
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"[h_stats] {t} failed: {e!r}")


if __name__ == "__main__":
    main()
