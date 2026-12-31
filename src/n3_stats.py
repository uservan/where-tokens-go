"""Phase N lane D, N3 statistics (CPU): canonical-prefix intermediate-state readout on the synthetic pairs.

Per (model, depth, base, world, update i, cut in pre / mention / post):
  correct      lp(next) > lp of every non-tied foil (preceding value, other world's value), full-sequence log-lik
  margin       lp(next) - max foil lp; also the per-token-normalized margin (length sensitivity)
  false_conf   a foil is preferred with candidate-softmax share >= .9
  visible      next value already written in the reasoning prefix (excluded at pre cuts; counted)
  len_matched  next and other-world value have equal token counts (length-matched foil subset)
Counterfactual tracking (mid-step update, every cut): track = (d_A - d_B) / 2 with d_W = lp_W(s^A) - lp_W(s^B) in world
W's text; tracks_both = each world prefers its own value. Answer probes at boundaries b = 0..L: four options' answer
strings; correct = own world's answer preferred; first stable correct boundary (fraction of L); false confidence.
Units: base problem (worlds averaged within base); estimate = equal weight over family x length cells; cluster
bootstrap over bases within cell (i_boot.Joint, 10,000 draws, seed 417); D - S contrasts within model on the same
bases; BH within lane. Raw lens not run. Readability is not evidence of latent calculation.
  PYTHONPATH=src python src/n3_stats.py
"""
import collections
import json
import os

import numpy as np

OUT, RES = "outputs/phase_n/n3", "results/phase_n/n3"


def first_stable(seq):
    """index of the first element from which every element is truthy; None if the last is falsy / empty."""
    for i in range(len(seq)):
        if all(seq[i:]):
            return i
    return None


def softmax_pref(lps):
    x = np.asarray(lps, float)
    x = np.exp(x - x.max())
    return x / x.sum()


def track(dA, dB):
    return (dA - dB) / 2.0


def state_metrics(rec):
    c = dict(zip(rec["cands"], rec["lp"]))
    n = dict(zip(rec["cands"], rec["ntok"]))
    foils = [k for k in ("prev", "wrong") if not rec["tie"][k]]
    if not foils:
        return None
    mx = max(c[k] for k in foils)
    names = ["next"] + foils
    sm = softmax_pref([c[k] for k in names])
    best = names[int(np.argmax(sm))]
    pt = {k: c[k] / max(1, n[k]) for k in names}
    return dict(correct=float(c["next"] > mx), margin=c["next"] - mx,
                margin_pertok=pt["next"] - max(pt[k] for k in foils),
                false_conf=float(best != "next" and sm.max() >= .9),
                prefers_prev=float(best == "prev"), prefers_wrong=float(best == "wrong"),
                visible=bool(rec["visible"][0]), len_matched=bool(n["next"] == n["wrong"]),
                d_next_wrong=c["next"] - c["wrong"])


def load(model, depth):
    """model 'x_serve' = native serving-runtime readout of model x (n3_serve.py)."""
    from n4_common import load_jsonl
    if model.endswith("_serve"):
        return load_jsonl(f"{OUT}/canon/{model[:-6]}_d{depth}_serve.jsonl")
    return load_jsonl(f"{OUT}/canon/{model}_d{depth}.jsonl")


def per_base(rows):
    """-> base -> dict of base-level values (worlds averaged), plus cell map."""
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    cell = {}
    dmid = collections.defaultdict(dict)  # (base, cut) -> world -> d_next_wrong at mid step
    for r in rows:
        b = r["base"]
        cell[b] = f"{r['family']}_{r['length']}"
        L, mid = r["length"], r["mid_step"]
        ans_seq, ans_fc = [], []
        for rec in r["recs"]:
            if rec["cut"] == "answer":
                sm = softmax_pref(rec["lp"])
                ok = int(np.argmax(sm)) == rec["gold"]
                ans_seq.append(ok)
                if rec["i"] < L:
                    ans_fc.append(float(not ok and sm.max() >= .9))
                if rec["i"] == 0:
                    acc[b]["answer_correct_b0"].append(float(ok))
                continue
            m = state_metrics(rec)
            if m is None:
                continue
            cut = rec["cut"]
            if cut == "pre" and m["visible"]:
                acc[b]["pre_visible_excluded"].append(1.0)
                continue
            if cut == "pre":
                acc[b]["pre_visible_excluded"].append(0.0)
            for k in ("correct", "margin", "margin_pertok", "false_conf", "prefers_prev", "prefers_wrong"):
                acc[b][f"{cut}_{k}"].append(m[k])
                if m["len_matched"]:
                    acc[b][f"{cut}_{k}_lenmatched"].append(m[k])
            if rec["i"] == mid:
                for k in ("correct", "margin"):
                    acc[b][f"{cut}_mid_{k}"].append(m[k])
                dmid[(b, cut)][r["world"]] = m["d_next_wrong"]
        fs = first_stable(ans_seq)
        acc[b]["answer_stable_correct"].append(float(fs is not None))
        if fs is not None:
            acc[b]["answer_first_stable_frac"].append(fs / L)
        acc[b]["answer_false_conf"].append(float(np.mean(ans_fc)) if ans_fc else np.nan)
        acc[b]["answer_correct_final"].append(float(ans_seq[-1]))
    for (b, cut), d in dmid.items():
        if "A" in d and "B" in d:
            # in B's text 'next' is s^B, so lp_B(s^A) - lp_B(s^B) = -d['B']
            acc[b][f"{cut}_mid_track"].append(track(d["A"], -d["B"]))
            acc[b][f"{cut}_mid_tracks_both"].append(float(d["A"] > 0 and d["B"] > 0))
    out = {b: {k: float(np.nanmean(v)) for k, v in d.items() if len(v)} for b, d in acc.items()}
    return out, cell


WRITER_SD = {"dory": (1, 4), "tml": (1, 5), "ouro": (1, 4)}
AUDIT_OK = ("modaff", "bool")  # H2 audit: swap recall .895 (exploratory), pointer recall unverified


def writer_rows():
    """N2 synthetic writer accounting (n3_writer.py) -> H2-style D - S contrasts per model on the same bases.
    Samples: all pairs and paired correct uncapped; families: all four (as in H2) and audit-passing (modaff, bool).
    Coverage equivalence (H2 rule): the 98.75 % interval of D - S coverage lies inside +-3 pp."""
    from i_boot import Joint, row
    from n4_common import load_jsonl
    A = [r for r in load_jsonl(f"{OUT}/writer_acct.jsonl") if "error" not in r and r.get("seed", 14101) == 14101]
    out = []
    for m, (S, D) in WRITER_SD.items():
        by = {}
        for r in A:
            if r["model"] == m and r["P"] in (S, D):
                by.setdefault(r["base"], {})[r["P"]] = r
        pairs = {b: d for b, d in by.items() if S in d and D in d}
        if len(pairs) < 10:
            continue
        cell = {b: f"{d[S]['family']}_{d[S]['length']}" for b, d in pairs.items()}
        for sample in ("all_pairs", "paired_correct_uncapped"):
            for fams in ("all_families", "audit_passing"):
                bs = [b for b, d in pairs.items()
                      if (sample == "all_pairs" or all(d[P]["correct"] and not d[P]["cap"] for P in (S, D)))
                      and (fams == "all_families" or d[S]["family"] in AUDIT_OK)]
                if len(bs) < 10:
                    continue
                J = Joint(bs, lambda b: cell[b], lambda b: b)

                def fu_aligned(d):
                    a, b2 = d[S]["fu_tok"], d[D]["fu_tok"]
                    k = [j for j in a if j in b2]
                    return float(np.mean([a[j] - b2[j] for j in k])) if k else None
                meas = {
                    "coverage_D_minus_S": {b: pairs[b][D]["cov_lo"] - pairs[b][S]["cov_lo"] for b in bs},
                    "coverage_upper_D_minus_S": {b: pairs[b][D]["cov_hi"] - pairs[b][S]["cov_hi"] for b in bs},
                    "first_update_tok_per_aligned_update_S_minus_D": {b: fu_aligned(pairs[b]) for b in bs},
                    "repeats_per_problem_D_minus_S": {b: pairs[b][D]["n_repeats"] - pairs[b][S]["n_repeats"] for b in bs},
                    "wrong_steps_per_problem_D_minus_S": {b: pairs[b][D]["n_wrong"] - pairs[b][S]["n_wrong"] for b in bs},
                    "corrected_steps_D_minus_S": {b: pairs[b][D]["n_corrected"] - pairs[b][S]["n_corrected"] for b in bs},
                    "reasoning_tokens_S_minus_D": {b: pairs[b][S]["n_reason_tok"] - pairs[b][D]["n_reason_tok"] for b in bs},
                    "accuracy_D_minus_S": {b: float(pairs[b][D]["correct"]) - float(pairs[b][S]["correct"]) for b in bs},
                }
                for P in (S, D):
                    meas[f"coverage_d{P}"] = {b: pairs[b][P]["cov_lo"] for b in bs}
                    meas[f"repeats_per_problem_d{P}"] = {b: pairs[b][P]["n_repeats"] for b in bs}
                    meas[f"wrong_steps_per_problem_d{P}"] = {b: pairs[b][P]["n_wrong"] for b in bs}
                    meas[f"first_update_tokens_total_d{P}"] = {b: pairs[b][P]["buckets"]["first_update"] for b in bs}
                    meas[f"accuracy_d{P}"] = {b: float(pairs[b][P]["correct"]) for b in bs}
                for k, v in meas.items():
                    pt, bsr, n, nds = J.stat(v)
                    r = row(dict(model=m, sample=sample, families=fams, measure=k), pt, bsr, n)
                    if k == "coverage_D_minus_S" and pt is not None:
                        lo, hi = np.nanpercentile(bsr, [0.625, 99.375])
                        r.update(lo_9875=round(float(lo), 5), hi_9875=round(float(hi), 5),
                                 equivalent_pm3pp=bool(lo > -.03 and hi < .03))
                    out.append(r)
    return out


def main():
    from i_boot import Joint, add_bh, row
    from jkl_common import wcsv
    os.makedirs(RES, exist_ok=True)
    wr = writer_rows()
    if wr:
        add_bh(wr)
        wcsv(f"{RES}/writer_accounting.csv", wr)
    rows_out = []
    cfg = {"dory": (1, 4), "ouro": (1, 4), "tml_serve": (1, 5), "dory_serve": (1, 4)}
    for m, (S, D) in cfg.items():
        per, cells = {}, {}
        for P in (S, D):
            R = load(m, P)
            if R:
                per[P], c = per_base(R)
                cells.update(c)
        if not per:
            continue
        bases = sorted(cells)
        J = Joint(bases, lambda b: cells[b], lambda b: b)
        measures = sorted({k for P in per for b in per[P] for k in per[P][b]})
        for P in per:
            for k in measures:
                pt, bs, n, nds = J.stat({b: per[P][b].get(k) for b in per[P]})
                rows_out.append(row(dict(model=m, depth=P, contrast="level", measure=k), pt, bs, n))
        if S in per and D in per:
            for k in measures:
                v = {b: per[D][b][k] - per[S][b][k] for b in per[D] if b in per[S] and k in per[D][b] and k in per[S][b]}
                pt, bs, n, nds = J.stat(v)
                rows_out.append(row(dict(model=m, depth=f"{D}-{S}", contrast="D_minus_S", measure=k), pt, bs, n))
    add_bh([r for r in rows_out if r["contrast"] == "D_minus_S"])
    wcsv(f"{RES}/canon_readout.csv", rows_out)
    try:
        figures(rows_out)
    except Exception as e:  # a figure failure never blocks the tables
        print("[n3 fig]", e)
    print(f"[n3 stats] {len(rows_out)} rows")



def figures(rows):
    """paper figures: state readout accuracy by cut and depth; mid-step counterfactual tracking; answer readout."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    L = [r for r in rows if r["contrast"] == "level" and r["estimate"] is not None]
    ms = sorted({r["model"] for r in L})
    if not ms:
        return
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.4))
    cuts = ("pre", "mention", "post")
    for mi, m in enumerate(ms):
        ds = sorted({r["depth"] for r in L if r["model"] == m})
        for di, P in enumerate(ds):
            q = {r["measure"]: r for r in L if r["model"] == m and r["depth"] == P}
            for ax, meas in zip(axes[:2], ("{c}_correct", "{c}_mid_tracks_both")):
                ys = [q.get(meas.format(c=c), {}).get("estimate") for c in cuts]
                lo = [q[meas.format(c=c)]["lo"] if meas.format(c=c) in q else None for c in cuts]
                hi = [q[meas.format(c=c)]["hi"] if meas.format(c=c) in q else None for c in cuts]
                x = np.arange(3) + (mi * len(ds) + di - 1.5) * .08
                ok = [y is not None for y in ys]
                ax.errorbar(x[ok], [y for y in ys if y is not None],
                            yerr=[[y - l for y, l in zip(ys, lo) if y is not None], [h - y for y, h in zip(ys, hi) if y is not None]],
                            fmt="o-" if di else "s--", ms=4, lw=1, label=f"{m} depth {P}")
            fs = q.get("answer_first_stable_frac")
            if fs:
                axes[2].bar(mi * 2.5 + di, fs["estimate"], yerr=[[fs["estimate"] - fs["lo"]], [fs["hi"] - fs["estimate"]]],
                            label=f"{m} depth {P}")
    for ax, t in zip(axes[:2], ("next-state preferred over foils", "mid-step: both worlds prefer own state")):
        ax.set_xticks(range(3))
        ax.set_xticklabels(["before update", "first mention", "after mention"], fontsize=8)
        ax.set_title(t, fontsize=9)
        ax.set_ylim(0, 1.02)
        ax.grid(axis="y", lw=.3)
    axes[0].axhline(1 / 3, color="k", lw=.5, ls=":")
    axes[2].set_title("first stable correct answer readout\n(fraction of updates written)", fontsize=9)
    axes[2].set_xticks([])
    axes[0].legend(fontsize=7, frameon=False)
    fig.suptitle("N3 canonical prefixes (synthetic counterfactual pairs), native readout with whole-prefix cache", fontsize=9)
    fig.tight_layout()
    fig.savefig(f"{RES}/fig_canon_readout.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
