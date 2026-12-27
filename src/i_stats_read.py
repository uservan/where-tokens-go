"""Phase I statistics for the crossed writer x reader readouts (I3 label scoring, I5 forced answers) and the frozen
primary tests on fresh I8 evaluation questions. CPU; runs on whatever is complete.

Views (kept separate):
  full   A(w, r, t): reader r's readout at cut t if writer w's reasoning is still live at t, otherwise w's natural final
         answer carried forward (including errors). Cut 0 is writer-independent (prompt + native header only).
  live   matched live prefixes only (both readers scored the same prefix), with survivor counts; plus the sensitivity
         restricted to questions whose both writers survive at 512 (common 512-survivor cohort).
  end    the frozen final reasoning prefix of naturally closed trajectories, read once without the final text.
Primary (I8 evaluation split, I5 full-policy correctness, two tests per model, Holm over four):
  reader effect  mean_w A(w,D,512) - A(w,S,512);  writer effect  mean_r A(D,r,512) - A(S,r,512).
Secondary: cut-0 reader gap, baseline-adjusted reader effect (512 gap - cut-0 gap), interaction, writer effect under
each reader, grids over cuts / measures / datasets (BH within lane). Unit = base question (one seed-1 trajectory per
writer); equal-weight datasets; passage clusters resampled within dataset jointly over every condition (10,000 draws,
seed 417); centered two-sided plus-one p. Missing cells are reported, never imputed.
  python src/i_stats_read.py -> results/phase_i/{i3,i5,primary}/*.csv, figures
"""
import collections
import json
import os

import numpy as np

from i_boot import Joint, add_bh, holm, row, summarize
from i_common import GEN, LET, MAN, RES, SD, load_jsonl, wcsv

CUTS3 = (0, 32, 64, 128, 256, 512, 1024, 2048, 4096)
CUTS5 = (0, 128, 512, 1024, 2048)


def questions(source):
    if source == "hist":
        Q = {q["qid"]: q for q in map(json.loads, open(f"{MAN}/panel.jsonl"))}
    else:
        Q = {q["qid"]: q for q in map(json.loads, open(f"{MAN}/i8_questions.jsonl")) if q["order"] == "canonical"}
    return Q


def load(task, source, m, readers):
    """-> {(qid, writer or None, cut, arm, reader): row}"""
    out = {}
    for R in readers:
        for r in load_jsonl(f"{GEN}/{task}_{source}_{m}_r{R}.jsonl"):
            w = None if r["cut"] == 0 else r.get("writer")
            out.setdefault((r["qid"], w, r["cut"], r["arm"], R), r)
    return out


def ok_i3(r):
    if r is None:
        return None
    if not r.get("survived", True):
        return float(r["natural_correct"])
    g = r.get("gold_rotated", r["gold"])
    return None if r.get("top1") is None else float(r["top1"] == g)


def ok_i5(r):
    if r is None:
        return None
    if not r.get("survived", True):
        return float(r["natural_correct"])
    return float(bool(r["correct"]))


def A(D, q, w, R, t, f, arm="cue"):
    return f(D.get((q, None if t == 0 else w, t, arm, R)))


def curves(D, Q, m, cuts, f, units):
    """per-unit full-policy correctness for every (writer, reader, cut)."""
    S, Dd = SD[m]
    return {(w, R, t): {q: A(D, q, w, R, t, f) for q in units} for w in (S, Dd) for R in (S, Dd) for t in cuts}


def contrasts_full(cur, m, cuts, J, label):
    S, Dd = SD[m]
    out = []
    for t in cuts:
        g = lambda w, R: cur[(w, R, t)]
        def comb(fn):
            vals = {}
            for q in J.units:
                xs = fn(q)
                vals[q] = None if xs is None or any(x is None for x in xs) else xs
            return vals
        defs = {
            "reader_effect_meanW": lambda q: [np.mean([g(w, Dd)[q] - g(w, S)[q] for w in (S, Dd)])] if all(g(w, R)[q] is not None for w in (S, Dd) for R in (S, Dd)) else None,
            "writer_effect_meanR": lambda q: [np.mean([g(Dd, R)[q] - g(S, R)[q] for R in (S, Dd)])] if all(g(w, R)[q] is not None for w in (S, Dd) for R in (S, Dd)) else None,
            "reader_effect_writerS": lambda q: [g(S, Dd)[q] - g(S, S)[q]] if g(S, Dd)[q] is not None and g(S, S)[q] is not None else None,
            "reader_effect_writerD": lambda q: [g(Dd, Dd)[q] - g(Dd, S)[q]] if g(Dd, Dd)[q] is not None and g(Dd, S)[q] is not None else None,
            "writer_effect_readerS": lambda q: [g(Dd, S)[q] - g(S, S)[q]] if g(Dd, S)[q] is not None and g(S, S)[q] is not None else None,
            "writer_effect_readerD": lambda q: [g(Dd, Dd)[q] - g(S, Dd)[q]] if g(Dd, Dd)[q] is not None and g(S, Dd)[q] is not None else None,
            "interaction": lambda q: [(g(Dd, Dd)[q] - g(Dd, S)[q]) - (g(S, Dd)[q] - g(S, S)[q])] if all(g(w, R)[q] is not None for w in (S, Dd) for R in (S, Dd)) else None,
            "reader_gap_change_from_cut0": lambda q: [np.mean([g(w, Dd)[q] - g(w, S)[q] for w in (S, Dd)]) - (cur[(S, Dd, 0)][q] - cur[(S, S, 0)][q])] if all(g(w, R)[q] is not None for w in (S, Dd) for R in (S, Dd)) and cur[(S, Dd, 0)][q] is not None and cur[(S, S, 0)][q] is not None else None,
        }
        for name, fn in defs.items():
            vals = {q: (x[0] if x else None) for q, x in comb(fn).items()}
            pt, bs, n, nds = J.stat(vals)
            out.append(row(dict(label, model=m, cut=t, contrast=name), pt, bs, n, nds))
        for w in (S, Dd):
            for R in (S, Dd):
                pt, bs, n, nds = J.stat(g(w, R))
                out.append(row(dict(label, model=m, cut=t, contrast=f"A_w{w}_r{R}"), pt, bs, n, nds))
    return out


def stability(cur, m, cuts, J, label):
    """first stable-correct cut, never-stable and wrong-stable fractions per (writer, reader); earliest budget per reader
    reaching shallow-reader 2048 accuracy - 2 pp (recomputed in every bootstrap draw; inf = never reached)."""
    S, Dd = SD[m]
    out = []
    for w in (S, Dd):
        for R in (S, Dd):
            fs, never, wrong = {}, {}, {}
            for q in J.units:
                seq = [cur[(w, R, t)][q] for t in cuts]
                if any(x is None for x in seq):
                    continue
                first = None
                for i in range(len(seq)):
                    if all(x == 1 for x in seq[i:]):
                        first = cuts[i]
                        break
                fs[q] = first if first is not None else None
                never[q] = float(first is None)
                k = next((i for i in range(len(seq)) if all(x == 0 for x in seq[i:])), None)
                wrong[q] = float(k is not None)
            for nm, v in (("never_stable", never), ("wrong_stable", wrong)):
                pt, bs, n, nds = J.stat(v)
                out.append(row(dict(label, model=m, writer=w, reader=R, measure=nm), pt, bs, n, nds))
            pt, bs, n, nds = J.stat({q: x for q, x in fs.items() if x is not None})
            out.append(row(dict(label, model=m, writer=w, reader=R, measure="first_stable_correct_cut_mean_if_stable"), pt, bs, n, nds))
    # threshold budgets
    ref_pts, ref_bs = [], []
    for w in (S, Dd):
        p, b, _, _ = J.stat(cur[(w, S, max(cuts))])
        ref_pts.append(p)
        ref_bs.append(b)
    if None in ref_pts:
        return out
    ref, refb = np.mean(ref_pts) - .02, np.mean(ref_bs, 0) - .02
    for R in (S, Dd):
        acc_p, acc_b = [], []
        for t in cuts:
            ps, bs_ = zip(*[J.stat(cur[(w, R, t)])[:2] for w in (S, Dd)])
            if None in ps:
                break
            acc_p.append(np.mean(ps))
            acc_b.append(np.mean(bs_, 0))
        if len(acc_p) < len(cuts):
            continue
        acc_b = np.vstack(acc_b)
        hit = [t for t, a in zip(cuts, acc_p) if a >= ref]
        pt = hit[0] if hit else np.inf
        draws = np.array([next((t for t, a in zip(cuts, acc_b[:, i]) if a >= refb[i]), np.inf) for i in range(acc_b.shape[1])])
        fin = draws[np.isfinite(draws)]
        out.append(dict(label, model=m, reader=R, measure="earliest_budget_reaching_shallow2048_minus2pp", estimate=pt,
                        lo=float(np.percentile(draws, 2.5)), hi=float(np.percentile(draws, 97.5)),
                        share_draws_never=round(float(np.mean(~np.isfinite(draws))), 4), median_draw=float(np.median(fin)) if len(fin) else None,
                        reference_acc=round(float(ref + .02), 4)))
    return out


def live_view(D3, Q, m, units, J, label, cuts=CUTS3):
    """matched live prefixes: reader D minus reader S on identical prefixes, by writer and cut; survivor counts;
    common 512-survivor cohort sensitivity."""
    S, Dd = SD[m]
    out, surv = [], []
    common = {q for q in units if all((D3.get((q, w, 512, "cue", S)) or {}).get("survived") for w in (S, Dd))}
    for w in (S, Dd):
        for t in cuts:
            rows = {q: (D3.get((q, None if t == 0 else w, t, "cue", S)), D3.get((q, None if t == 0 else w, t, "cue", Dd))) for q in units}
            live = {q: v for q, v in rows.items() if v[0] and v[1] and v[0].get("survived") and v[1].get("survived")
                    and v[0].get("gold_p") is not None and v[1].get("gold_p") is not None}
            surv.append(dict(label, model=m, writer=w, cut=t, questions=len(units), live=len(live),
                             missing=sum(1 for v in rows.values() if not (v[0] and v[1])),
                             ended_before=sum(1 for v in rows.values() if v[0] and not v[0].get("survived"))))
            for meas in ("gold_p", "margin", "entropy", "brier", "top1"):
                f = (lambda r: float(r["top1"] == r["gold"])) if meas == "top1" else (lambda r, meas=meas: r.get(meas))
                for coh, us in (("live", live), ("common512", {q: v for q, v in live.items() if q in common})):
                    if t > 512 and coh == "common512":
                        continue
                    vals = {q: (f(v[1]) - f(v[0])) if f(v[1]) is not None and f(v[0]) is not None else None for q, v in us.items()}
                    pt, bs, n, nds = J.stat(vals)
                    out.append(row(dict(label, model=m, writer=w, cut=t, measure=meas, cohort=coh, contrast="readerD_minus_readerS"), pt, bs, n, nds))
                    for R, ix in ((S, 0), (Dd, 1)):
                        pt, bs, n, nds = J.stat({q: f(v[ix]) for q, v in us.items()})
                        out.append(row(dict(label, model=m, writer=w, cut=t, measure=meas, cohort=coh, contrast=f"level_reader{R}"), pt, bs, n, nds))
    return out, surv


def end_view(D3, m, units, J, label):
    S, Dd = SD[m]
    out = []
    for w in (S, Dd):
        rows = {q: (D3.get((q, w, "end", "cue", S)), D3.get((q, w, "end", "cue", Dd))) for q in units}
        rows = {q: v for q, v in rows.items() if v[0] and v[1] and v[0].get("gold_p") is not None and v[1].get("gold_p") is not None}
        for meas in ("gold_p", "margin", "top1"):
            f = (lambda r: float(r["top1"] == r["gold"])) if meas == "top1" else (lambda r, meas=meas: r[meas])
            pt, bs, n, nds = J.stat({q: f(v[1]) - f(v[0]) for q, v in rows.items()})
            out.append(row(dict(label, model=m, writer=w, cut="end", measure=meas, contrast="readerD_minus_readerS"), pt, bs, n, nds))
        # natural final accuracy vs end-of-reasoning label readout (same writer, its own-depth reader)
        own = S if w == S else Dd
        nat = {q: float(v[0 if own == S else 1]["w_correct"]) for q, v in rows.items() if "w_correct" in v[0]}
        pt, bs, n, nds = J.stat(nat)
        out.append(row(dict(label, model=m, writer=w, cut="end", measure="natural_final_correct", contrast="level"), pt, bs, n, nds))
    return out


def reversals(D, m, units, cuts, f, J, label):
    """correct-to-wrong reversals and option switches between consecutive measured cuts (live, same reader/writer)."""
    S, Dd = SD[m]
    out = []
    for w in (S, Dd):
        for R in (S, Dd):
            rev, sw = {}, {}
            for q in units:
                seq = [D.get((q, None if t == 0 else w, t, "cue", R)) for t in cuts]
                live = [r for r in seq if r and r.get("survived") and (r.get("top1") or r.get("pred") is not None)]
                if len(live) < 2:
                    continue
                key_ = "top1" if "top1" in live[0] else "pred"
                lab = [r.get(key_) for r in live]
                cor = [float(x == r["gold"]) for x, r in zip(lab, live)]
                rev[q] = float(any(a == 1 and b == 0 for a, b in zip(cor, cor[1:])))
                sw[q] = sum(a != b for a, b in zip(lab, lab[1:])) / (len(lab) - 1)
            for nm, v in (("any_correct_to_wrong_reversal", rev), ("switch_rate", sw)):
                pt, bs, n, nds = J.stat(v)
                out.append(row(dict(label, model=m, writer=w, reader=R, measure=nm), pt, bs, n, nds))
    return out


def joint_for(Q, units):
    return Joint(units, lambda q: Q[q]["dataset"], lambda q: (Q[q]["dataset"], Q[q].get("group", q)))


def figure(curs, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, len(curs), figsize=(5.2 * len(curs), 3.8), squeeze=False)
    for ax, (m, (cur, J, cuts)) in zip(axes[0], curs.items()):
        S, Dd = SD[m]
        sty = {(S, S): ("#4C78A8", "-"), (S, Dd): ("#4C78A8", "--"), (Dd, S): ("#E45756", "-"), (Dd, Dd): ("#E45756", "--")}
        xs = [max(t, 8) for t in cuts]
        for (w, R), (col, ls) in sty.items():
            p, lo, hi = [], [], []
            for t in cuts:
                pt, bs, _, _ = J.stat(cur[(w, R, t)])
                l_, h_, _ = summarize(pt, bs)
                pt, l_, h_ = (np.nan if x is None else x for x in (pt, l_, h_))
                p.append(pt)
                lo.append(l_)
                hi.append(h_)
            ax.plot(xs, p, ls, color=col, marker="o", ms=3, label=f"writer {w}, reader {R}")
            ax.fill_between(xs, lo, hi, color=col, alpha=.08)
        ax.set_xscale("log", base=2)
        ax.set_xticks(xs)
        ax.set_xticklabels([str(t) for t in cuts], fontsize=7)
        ax.set_xlabel("reasoning-token budget (0 plotted at 8)")
        ax.set_ylabel("accuracy (full budget policy)")
        ax.set_title(f"{m}: {title}", fontsize=10)
        ax.grid(alpha=.3)
        ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def run_source(source, primary=False):
    Q = questions(source)
    res = collections.defaultdict(list)
    figs5, figs3 = {}, {}
    for m in ("tml", "dory"):
        S, Dd = SD[m]
        D5 = load("i5", source, m, (S, Dd))
        D3 = load("i3", source, m, (S, Dd))
        if not D5 and not D3:
            continue
        for split in (("eval", "dev", "all") if source == "i8" else ("all",)):
            units = sorted(q for q in Q if split == "all" or Q[q].get("split") == split)
            J = joint_for(Q, units)
            lab = dict(source=source, split=split)
            if D5:
                c5 = curves(D5, Q, m, CUTS5, ok_i5, units)
                res["i5_full"] += contrasts_full(c5, m, CUTS5, J, lab)
                res["i5_stability"] += stability(c5, m, CUTS5, J, lab)
                res["i5_reversals"] += reversals(D5, m, units, CUTS5, ok_i5, J, lab)
                if split in ("eval", "all") and (source == "hist" or split == "eval"):
                    figs5[m] = (c5, J, CUTS5)
            if D3:
                c3 = curves(D3, Q, m, CUTS3, ok_i3, units)
                res["i3_full"] += contrasts_full(c3, m, CUTS3, J, lab)
                lv, sv = live_view(D3, Q, m, units, J, lab)
                res["i3_live"] += lv
                res["i3_survival"] += sv
                res["i3_end"] += end_view(D3, m, units, J, lab)
                res["i3_reversals"] += reversals(D3, m, units, CUTS3, ok_i3, J, lab)
                if split in ("eval", "all") and (source == "hist" or split == "eval"):
                    figs3[m] = (c3, J, CUTS3)
                # by dataset (secondary)
                for ds in sorted({Q[q]["dataset"] for q in units}):
                    us = [q for q in units if Q[q]["dataset"] == ds]
                    Jd = joint_for(Q, us)
                    for r in contrasts_full({k: {q: v[q] for q in us} for k, v in c3.items()}, m, (0, 512, 2048), Jd, dict(lab, dataset=ds)):
                        if not r["contrast"].startswith("A_"):
                            res["i3_by_dataset"].append(r)
                    if D5:
                        for r in contrasts_full({k: {q: v[q] for q in us} for k, v in c5.items()}, m, (0, 512, 2048), Jd, dict(lab, dataset=ds)):
                            if not r["contrast"].startswith("A_"):
                                res["i5_by_dataset"].append(r)
            # repeat noise and alternate cue (10% repeats): same reader, same prefix
            if D3:
                for R in (S, Dd):
                    diffs = {}
                    for (q, w, t, arm, RR), r in D3.items():
                        if arm == "altcue" and RR == R and q in set(units):
                            b = D3.get((q, w, t, "cue", R))
                            if b and r.get("gold_p") is not None and b.get("gold_p") is not None:
                                diffs[(q, w, t)] = abs(r["gold_p"] - b["gold_p"])
                    if diffs:
                        res["i3_repeats"].append(dict(lab, model=m, reader=R, kind="alternate_cue_abs_gold_p_diff", n=len(diffs),
                                                      mean=round(float(np.mean(list(diffs.values()))), 4)))
                    rot = [(D3.get((q, None, 0, "rotated", R)), D3.get((q, None, 0, "cue", R))) for q in units]
                    rot = [(a, b) for a, b in rot if a and b and a.get("top1") and b.get("top1")]
                    if rot:
                        # invert the rotation: rotated letter L corresponds to original letter L+1
                        same = [LET[(LET.index(a["top1"]) + 1) % a["n_options"]] == b["top1"] for a, b in rot]
                        res["i3_repeats"].append(dict(lab, model=m, reader=R, kind="rotated_order_cut0_top1_consistency", n=len(rot),
                                                      mean=round(float(np.mean(same)), 4)))
    out = f"{RES}/{'i3' if source == 'hist' else 'i8_read'}"
    os.makedirs(out, exist_ok=True)
    for k, v in res.items():
        wcsv(f"{out}/{source}_{k}.csv", add_bh(v))
    if figs5:
        figure(figs5, f"{out}/{source}_i5_full_policy.png", f"I5 forced answer ({source}{', eval' if source == 'i8' else ''})")
    if figs3:
        figure(figs3, f"{out}/{source}_i3_full_policy.png", f"I3 label top-1 ({source}{', eval' if source == 'i8' else ''})")
    return res


def primary():
    """four frozen tests on fresh I8 evaluation questions (I5 full-policy correctness at 512)."""
    Q = questions("i8")
    units = sorted(q for q in Q if Q[q]["split"] == "eval")
    J = joint_for(Q, units)
    rows = []
    for m in ("tml", "dory"):
        S, Dd = SD[m]
        D5 = load("i5", "i8", m, (S, Dd))
        if not D5:
            rows += [dict(model=m, test=t, estimate=None, note="no I5 rows yet") for t in ("reader_effect", "writer_effect")]
            continue
        c5 = curves(D5, Q, m, (0, 512), ok_i5, units)
        cc = {r["contrast"]: r for r in contrasts_full(c5, m, (0, 512), J, {}) if r["cut"] == 512}
        c0 = {r["contrast"]: r for r in contrasts_full(c5, m, (0, 512), J, {}) if r["cut"] == 0}
        cells = {k: sum(v[q] is not None for q in units) for k, v in c5.items()}
        for t, name in (("reader_effect", "reader_effect_meanW"), ("writer_effect", "writer_effect_meanR")):
            r = cc[name]
            rows.append(dict(model=m, test=t, n=r["n"], estimate=r["estimate"], lo=r["lo"], hi=r["hi"], p=r["p"],
                             n_by_dataset=r.get("n_by_dataset"), cells_present=";".join(f"w{k[0]}r{k[1]}t{k[2]}:{n}" for k, n in sorted(cells.items())),
                             questions=len(units)))
        rows.append(dict(model=m, test="secondary_cut0_reader_gap", **{k: c0["reader_effect_meanW"].get(k) for k in ("n", "estimate", "lo", "hi", "p")}))
        rows.append(dict(model=m, test="secondary_baseline_adjusted_reader_effect",
                         **{k: cc["reader_gap_change_from_cut0"].get(k) for k in ("n", "estimate", "lo", "hi", "p")}))
        rows.append(dict(model=m, test="secondary_interaction_512", **{k: cc["interaction"].get(k) for k in ("n", "estimate", "lo", "hi", "p")}))
    prim = [i for i, r in enumerate(rows) if r.get("test") in ("reader_effect", "writer_effect") and r.get("p") is not None]
    for i, a in zip(prim, holm([rows[i]["p"] for i in prim])):
        rows[i]["p_holm"] = round(a, 5)
    os.makedirs(f"{RES}/primary", exist_ok=True)
    wcsv(f"{RES}/primary/primary_tests.csv", rows)
    print(json.dumps([{k: r.get(k) for k in ("model", "test", "n", "estimate", "lo", "hi", "p", "p_holm")} for r in rows], indent=0)[:2500])


def main():
    run_source("hist")
    run_source("i8")
    primary()


if __name__ == "__main__":
    main()
