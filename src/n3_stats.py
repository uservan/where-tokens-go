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
    from n4_common import load_jsonl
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


def main():
    from i_boot import Joint, add_bh, row
    from jkl_common import wcsv
    os.makedirs(RES, exist_ok=True)
    rows_out = []
    cfg = {"dory": (1, 4), "ouro": (1, 4)}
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
    print(f"[n3 stats] {len(rows_out)} rows")


if __name__ == "__main__":
    main()
