"""I-repair 2 and 4 (CPU, on all existing Phase I I3 / I5 readouts; exploratory for every new hypothesis).

I-repair 2: recompute the crossed writer x reader readouts on all existing cuts in three views, per model, source
(hist panel / I8) and task (I3 label top-1, I5 forced answer):
  full            full-budget policy: a writer that closed before the cut carries its natural answer (Phase I).
  both_live       only questions where BOTH writers are still reasoning at the cut (survivor cohort; selection can
                  bias survivor-only contrasts - counts reported).
  both_live_noans both_live and neither writer prefix contains an explicit proposed final answer for ANY option
                  (frozen structural rule below, independent of gold).
  Rows: the four cells A(w, r), reader effect (mean over writers), writer effect (mean over readers), interaction,
  baseline-adjusted reader gap (minus the cut-0 gap), and counts. The full-policy writer effect is never called pure
  text quality (it includes early completion).
  Leakage rule (frozen before outcome inspection; flag rates on dev reported in leak_rates.csv): any of
    \\boxed{X} with an option label X (v2: v1 matched the empty \\boxed{} that Dory restates from the instruction in
    ~90% of dev prefixes; revised on dev prefix text before any J-L outcome) ; "(final) answer is/: X" ; "option/choice X is (the) correct/right/answer/best" ; "X is (the) correct
    answer/option" ; "I('ll) choose/pick/go with/select X" ; "so the answer/option/choice" ; "Answer: X".
  200 prefixes (stratified by model, flag, cut) are written to outputs/phase_jkl/irepair/leak_audit_sample.jsonl
  (private) for a blinded audit; implicit leakage cannot be excluded by a rule and is flagged as a limitation.
I-repair 4: reader-gap decay and writer-gap growth over cuts (curves + slope over log2 cut), wrong->correct and
  correct->wrong transitions between consecutive cuts (live prefixes, same writer and reader), first stable correct cut,
  confident-wrong persistence (top-1 wrong with margin above the dev upper quartile, still wrong at the next cut),
  and an exact check that the writer gap is zero at cut 0.
Bootstrap: Phase I joint cluster bootstrap (passage within dataset, 10,000 draws, seed 417); BH within each table.
  python src/jkl_irepair.py -> results/phase_jkl/irepair/*.csv
"""
import collections
import json
import os
import re

import numpy as np

import i_stats_read as IS
from i_boot import add_bh, row
from i_common import GEN as IGEN, MAN as IMAN, SD, load_jsonl
from jkl_common import OUT, RES, h256, wcsv, wjsonl

LEAK = [r"\\boxed\{\s*\(?[A-J]\)?\s*\}", r"\b(?:final\s+)?answer\s*(?:is|:|=|would be|should be|must be)\s*(?:option\s*|choice\s*)?\(?\s*[A-J]\b",
        r"\b(?:option|choice)\s*\(?[A-J]\)?\s*(?:is|seems|appears|must be)\s*(?:the\s*)?(?:correct|right|answer|best)",
        r"\b\(?[A-J]\)?\s*is\s*(?:the\s*)?(?:correct|right)\s*(?:answer|option|choice)",
        r"\bI(?:'ll| will)?\s*(?:choose|pick|go with|select)\s*(?:option\s*)?\(?[A-J]\b",
        r"\bso\s+(?:the\s+)?(?:answer|option|choice)\b"]
LEAK_RE = [re.compile(p, re.I) for p in LEAK]
OUTD = f"{RES}/irepair"


def leak(text):
    return any(r.search(text) for r in LEAK_RE)


def writer_ids(m, source):
    """(qid, writer) -> (gen ids, n_header) for the frozen seed-1 writer prefixes."""
    out = {}
    if source == "hist":
        for r in load_jsonl(f"{IMAN}/writers_hist_{m}.jsonl"):
            out[(r["qid"], r["writer"])] = (r["ids"], r["n_header"])
    else:
        from i_common import HEADER
        from transformers import AutoTokenizer
        from loops import MODELS
        tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
        hdr = tok(HEADER[m], add_special_tokens=False)["input_ids"] if HEADER[m] else []
        for P in SD[m]:
            for r in load_jsonl(f"{IGEN}/i8_{m}_p{P}.jsonl"):
                if r["seed"] == 9101:
                    nh = len(hdr) if hdr and r["ids"][:len(hdr)] == hdr else 0
                    out[(r["qid"], P)] = (r["ids"], nh)
    return out


def leak_flags(m, source, cuts):
    from transformers import AutoTokenizer
    from loops import MODELS
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    W = writer_ids(m, source)
    fl, sample = {}, []
    for (q, w), (ids, nh) in W.items():
        for t in cuts:
            if t == 0:
                continue
            txt = tok.decode(ids[nh:nh + t], skip_special_tokens=False)
            f = leak(txt)
            fl[(q, w, t)] = f
            sample.append(dict(model=m, source=source, qid=q, writer=w, cut=t, flag=f, text=txt[-1500:]))
    return fl, sample


def views(D, Q, m, cuts, f, units, J, lab, flags):
    S, Dd = SD[m]
    out, counts = [], []
    c0 = {q: [f(D.get((q, None, 0, "cue", R))) for R in (S, Dd)] for q in units}
    for t in cuts:
        if t == 0:
            continue
        live = {q: all((D.get((q, w, t, "cue", S)) or {}).get("survived") for w in (S, Dd)) for q in units}
        noans = {q: live[q] and not any(flags.get((q, w, t), True) for w in (S, Dd)) for q in units}
        for vname, keep in (("full", {q: True for q in units}), ("both_live", live), ("both_live_noans", noans)):
            cell = {(w, R): {q: (f(D.get((q, w, t, "cue", R))) if keep[q] else None) for q in units} for w in (S, Dd) for R in (S, Dd)}
            full4 = lambda q: all(cell[(w, R)][q] is not None for w in (S, Dd) for R in (S, Dd))
            g = lambda w, R, q: cell[(w, R)][q]
            defs = {
                "reader_effect": lambda q: np.mean([g(w, Dd, q) - g(w, S, q) for w in (S, Dd)]) if full4(q) else None,
                "writer_effect": lambda q: np.mean([g(Dd, R, q) - g(S, R, q) for R in (S, Dd)]) if full4(q) else None,
                "interaction": lambda q: (g(Dd, Dd, q) - g(Dd, S, q)) - (g(S, Dd, q) - g(S, S, q)) if full4(q) else None,
                "reader_effect_minus_cut0_gap": lambda q: (np.mean([g(w, Dd, q) - g(w, S, q) for w in (S, Dd)]) - (c0[q][1] - c0[q][0]))
                if full4(q) and None not in c0[q] else None,
            }
            for name, fn in defs.items():
                pt, bs, n, nds = J.stat({q: fn(q) for q in units})
                out.append(row(dict(lab, model=m, view=vname, cut=t, contrast=name), pt, bs, n, nds))
            for (w, R), v in cell.items():
                pt, bs, n, nds = J.stat(v)
                out.append(row(dict(lab, model=m, view=vname, cut=t, contrast=f"A_w{w}_r{R}"), pt, bs, n, nds))
            counts.append(dict(lab, model=m, view=vname, cut=t, questions=len(units), kept=sum(keep.values()),
                               four_cells=sum(full4(q) for q in units),
                               flagged_any_writer=sum(any(flags.get((q, w, t), False) for w in (S, Dd)) for q in units)))
    return out, counts


def transitions(D, Q, m, cuts, f, units, J, lab, mthr=None):
    S, Dd = SD[m]
    out = []
    for w in (S, Dd):
        for R in (S, Dd):
            w2c, c2w, first, conf = {}, {}, {}, {}
            for q in units:
                seq = [(t, D.get((q, None if t == 0 else w, t, "cue", R))) for t in cuts]
                vals = [(t, f(r), r) for t, r in seq if r is not None and f(r) is not None]
                livev = [(t, v, r) for t, v, r in vals if r.get("survived", True)]
                pairs = list(zip(livev, livev[1:]))
                if pairs:
                    a = [p for p in pairs if p[0][1] == 0]
                    b = [p for p in pairs if p[0][1] == 1]
                    w2c[q] = np.mean([p[1][1] == 1 for p in a]) if a else None
                    c2w[q] = np.mean([p[1][1] == 0 for p in b]) if b else None
                full = [v for _, v, _ in vals]
                if len(full) == len(cuts):
                    fs = next((cuts[i] for i in range(len(full)) if all(x == 1 for x in full[i:])), None)
                    first[q] = np.log2(fs + 1) if fs is not None else None
                if mthr is not None:
                    cw = [p for p in pairs if p[0][1] == 0 and (p[0][2].get("margin") or 0) >= mthr]
                    conf[q] = np.mean([p[1][1] == 0 for p in cw]) if cw else None
            for nm, v in (("p_wrong_to_correct_next_cut", w2c), ("p_correct_to_wrong_next_cut", c2w),
                          ("log2_first_stable_correct_cut_plus1", first), ("confident_wrong_persists", conf)):
                if not v:
                    continue
                pt, bs, n, nds = J.stat(v)
                out.append(row(dict(lab, model=m, writer=w, reader=R, measure=nm), pt, bs, n, nds))
            out.append(dict(lab, model=m, writer=w, reader=R, measure="never_stable_correct_fraction",
                            n=len(first), estimate=round(float(np.mean([x is None for x in first.values()])), 4) if first else None))
    return out


def gap_curves(D, m, cuts, f, units, J, lab):
    """reader-gap decay / writer-gap growth: slope of the full-policy gap over log2(cut+1), per bootstrap draw."""
    S, Dd = SD[m]
    out = []
    xs = np.log2(np.asarray(cuts) + 1.0)
    for name, gfun in (("reader_gap", lambda q, t: np.mean([f(D.get((q, None if t == 0 else w, t, "cue", Dd))) - f(D.get((q, None if t == 0 else w, t, "cue", S))) for w in (S, Dd)])),
                       ("writer_gap", lambda q, t: np.mean([f(D.get((q, None if t == 0 else Dd, t, "cue", R))) - f(D.get((q, None if t == 0 else S, t, "cue", R))) for R in (S, Dd)]))):
        per = {}
        for q in units:
            try:
                v = [gfun(q, t) for t in cuts]
            except TypeError:
                continue
            if all(x is not None and np.isfinite(x) for x in v):
                per[q] = np.polyfit(xs, v, 1)[0]
        pt, bs, n, nds = J.stat(per)
        out.append(row(dict(lab, model=m, measure=f"{name}_slope_per_log2cut"), pt, bs, n, nds))
        if name == "writer_gap":
            z = [gfun(q, 0) for q in units if all(D.get((q, None, 0, "cue", R)) for R in (S, Dd))]
            out.append(dict(lab, model=m, measure="writer_gap_at_cut0_max_abs", n=len(z),
                            estimate=float(np.max(np.abs(z))) if z else None))
    return out


def main():
    os.makedirs(OUTD, exist_ok=True)
    os.makedirs(f"{OUT}/irepair", exist_ok=True)
    res = collections.defaultdict(list)
    audit = []
    for source in ("hist", "i8"):
        Q = IS.questions(source)
        for m in ("tml", "dory"):
            S, Dd = SD[m]
            D3 = IS.load("i3", source, m, (S, Dd))
            D5 = IS.load("i5", source, m, (S, Dd))
            if not D3 and not D5:
                continue
            flags, sample = leak_flags(m, source, sorted(set(IS.CUTS3) | set(IS.CUTS5)))
            audit += sample
            units_all = sorted(Q)
            for split in (("all",) if source == "hist" else ("eval", "dev")):
                units = [q for q in units_all if split == "all" or Q[q].get("split") == split]
                J = IS.joint_for(Q, units)
                lab = dict(source=source, split=split)
                dev_units = [q for q in units_all if Q[q].get("split") == "dev"]
                rate = [flags[k] for k in flags if k[0] in set(dev_units)]
                res["leak_rates"].append(dict(lab, model=m, dev_prefixes=len(rate), flag_rate_dev=round(float(np.mean(rate)), 4) if rate else None,
                                              flag_rate_all=round(float(np.mean(list(flags.values()))), 4)))
                for task, D, cuts, f in (("i3", D3, IS.CUTS3, IS.ok_i3), ("i5", D5, IS.CUTS5, IS.ok_i5)):
                    if not D:
                        continue
                    lt = dict(lab, task=task)
                    v, c = views(D, Q, m, cuts, f, units, J, lt, flags)
                    res["views"] += v
                    res["view_counts"] += c
                    mthr = None
                    if task == "i3":
                        dm = [r["margin"] for (q, w, t, arm, R), r in D.items() if arm == "cue" and r.get("margin") is not None
                              and q in set(dev_units) and r.get("survived", True)]
                        mthr = float(np.percentile(dm, 75)) if dm else None
                    res["transitions"] += transitions(D, Q, m, list(cuts), f, units, J, dict(lt, margin_thr=mthr), mthr)
                    res["gap_curves"] += gap_curves(D, m, list(cuts), f, units, J, lt)
    for k, v in res.items():
        wcsv(f"{OUTD}/{k}.csv", add_bh(v) if v and "p" in v[0] else v)
    # stratified audit sample: model x flag x cut band, 200 total, frozen hash order
    strata = collections.defaultdict(list)
    for r in sorted(audit, key=lambda r: h256("jkl_leak_audit", r["model"], r["source"], r["qid"], r["writer"], r["cut"])):
        strata[(r["model"], r["flag"], r["cut"] <= 256)].append(r)
    pick, k = [], 0
    while len(pick) < 200 and any(strata.values()):
        for s in sorted(strata):
            if k < len(strata[s]) and len(pick) < 200:
                pick.append(strata[s][k])
        k += 1
    wjsonl(f"{OUT}/irepair/leak_audit_sample.jsonl", pick)
    print({k: len(v) for k, v in res.items()})


if __name__ == "__main__":
    main()
