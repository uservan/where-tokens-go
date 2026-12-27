"""Phase I §I4: does initial uncertainty predict longer reasoning? (CPU; associations only, never causal)

Initial uncertainty is scored on the no-reasoning prefix (prompt + native header + closed-empty reasoning + cue)
before trajectory length is examined:
  MC    label entropy and top-two probability gap (full label-sequence likelihood normalized over valid choices), per
        reader depth (S and D), from the I3 / I4 cut-0 rows (all Phase F/G MC questions with trajectories + I8).
  free  disagreement among 8 direct short answers (greedy + 7 seeded, 128-token cap) normalized by the existing
        grader's equivalence (exact rationals for numeric sets, math_verify for symbolic); unparseable answers are a
        separate class and also reported as a rate. 200 hash-selected questions per free-answer set.
Trajectory outcomes (same model and depth, averaged over seeds): log generated length, cap, accuracy, and option
revisits for the logic sets (H1 argument metrics: returns to rejected options). Gold margin at cut 0 is retrospective
only. Reports: within-dataset Spearman correlations, dev-defined uncertainty quintiles (cutpoints from the dev split,
or a 20% hash split for sets without one), within-question depth changes (D - S) against S-depth uncertainty,
prompt-length tercile and task strata sensitivities.
  python src/i4_uncertainty.py -> results/phase_i/i4/*.csv
"""
import collections
import json
import math
import os

import numpy as np

from i_common import GEN, MAN, RES, SD, h256, load_jsonl, wcsv


def _rank(v):
    v = np.asarray(v, float)
    o = np.argsort(v, kind="mergesort")
    r = np.empty(len(v))
    r[o] = np.arange(len(v))
    for u in np.unique(v):  # average ranks for ties
        m = v == u
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(x, y):
    """Spearman rho (average ranks) with a two-sided normal-approximation p (z = rho * sqrt(n - 1)); n >= 8."""
    if len(x) < 8:
        return None, None
    rx, ry = _rank(x), _rank(y)
    if rx.std() == 0 or ry.std() == 0:
        return None, None
    r = float(np.corrcoef(rx, ry)[0, 1])
    p = math.erfc(abs(r) * math.sqrt(len(x) - 1) / math.sqrt(2))
    return r, p


def mc_uncertainty(m):
    """-> {(qid, reader): dict(entropy, gap, gold_margin)}"""
    out = {}
    import glob
    for f in glob.glob(f"{GEN}/i3_*_{m}_r*.jsonl") + glob.glob(f"{GEN}/i4mc_*_{m}_r*.jsonl"):
        for r in load_jsonl(f):
            if r["cut"] == 0 and r["arm"] == "cue" and r.get("entropy") is not None:
                out.setdefault((r["qid"], r["reader"]), dict(entropy=r["entropy"], gap=r["top2_gap"], gold_margin=r.get("margin"),
                                                             dataset=r["dataset"], top1_correct=float(r["top1"] == r["gold"])))
    return out


_EQ = {}


_PARSED = {}


def _parse(x):
    if x not in _PARSED:
        from math_verify import parse
        try:
            _PARSED[x] = parse(f"\\boxed{{{x}}}", parsing_timeout=2)
        except Exception:
            _PARSED[x] = None
    return _PARSED[x]


def eqv(a, b):
    """grader equivalence (math_verify, as in the minerva grader); exact rationals first; each answer parsed once and
    comparisons capped at 2 s (a timed-out comparison counts as not equivalent and is logged)."""
    from g_grade import to_frac
    fa, fb = to_frac(a), to_frac(b)
    if fa is not None and fb is not None:
        return fa == fb
    k = (a, b) if a <= b else (b, a)
    if k not in _EQ:
        from math_verify import verify
        pa, pb = _parse(a), _parse(b)
        try:
            _EQ[k] = bool(pa and pb and verify(pa, pb, timeout_seconds=2))
        except Exception:
            _EQ[k] = False
    return _EQ[k]


def free_uncertainty(m):
    from g_grade import grade, to_frac
    from analyze import last_boxed
    out = {}
    for P in SD[m]:
        by = collections.defaultdict(list)
        for r in load_jsonl(f"{GEN}/direct_{m}_p{P}.jsonl"):
            by[r["qid"]].append(r)
        for q, rs in by.items():
            rs = sorted(rs, key=lambda r: r["sample"])[:8]
            ans = []
            for r in rs:
                a = last_boxed("\\boxed{" + r["out"])
                ans.append(None if a is None or not a.strip() else a.strip())
            classes = []  # equivalence classes by the grader used for the set (symbolic check only for short answers)
            norm = lambda x: x.replace(" ", "").rstrip(".")
            for a in ans:
                if a is None:
                    continue
                for c in classes:
                    if norm(a) == norm(c[0]) or (rs[0]["kind"] == "svamp" and to_frac(a) is not None and to_frac(a) == to_frac(c[0])) or \
                       (rs[0]["kind"] != "svamp" and len(a) <= 60 and len(c[0]) <= 60 and eqv(a, c[0])):
                        c.append(a)
                        break
                else:
                    classes.append([a])
            n = len(ans)
            counts = [len(c) for c in classes] + ([ans.count(None)] if None in ans else [])
            ent = -sum(c / n * math.log(c / n) for c in counts if c)
            out[(q, P)] = dict(dataset=rs[0]["dataset"], disagreement=1 - max(counts) / n, entropy=ent,
                               unparseable=ans.count(None) / n, greedy_correct=float(grade(rs[0]["kind"], ans[0], rs[0]["gold"]))
                               if ans[0] is not None and len(ans[0]) <= 200 else 0.0, n_samples=n)
    return out


def trajectories(m):
    """-> {(qid, P): dict(log_len, cap, correct, revisits, dataset, n_prompt)} averaged over seeds."""
    import g_baseline as GB
    rows = [r for r in GB.load_g0()[0] if r["model"] == m] + [r for r in GB.load_g1() if r["model"] == m]
    for P in SD[m]:
        for r in load_jsonl(f"{GEN}/i8_{m}_p{P}.jsonl"):
            from g_grade import extract, grade
            rows.append(dict(model=m, dataset=r["dataset"], qid=r["qid"], P=P, seed=r["seed"], n_gen=r["n_gen"],
                             capped=r["finish"] == "length", correct=grade("mc", extract(m, r["out"]), r["gold"], r["n_options"]),
                             n_prompt=r["n_prompt"]))
    rev = collections.defaultdict(list)
    for r in load_jsonl("outputs/phase_h/h1/args.jsonl"):
        if r["src"] == "g1" and r["model"] == m:
            rev[(r["qid"], r["P"])].append(r["returns_to_rejected"])
    g = collections.defaultdict(list)
    for r in rows:
        g[(r["qid"], r["P"])].append(r)
    out = {}
    for k, v in g.items():
        out[k] = dict(dataset=v[0]["dataset"], log_len=float(np.mean([math.log(max(1, r["n_gen"])) for r in v])),
                      cap=float(np.mean([r["capped"] for r in v])), correct=float(np.mean([r["correct"] for r in v])),
                      n_prompt=v[0].get("n_prompt"), revisits=float(np.mean(rev[k])) if rev.get(k) else None, n_seeds=len(v))
    return out


def dev_of(qid):
    return int(h256("i4dev", qid)[:8], 16) % 5 == 0


def main():
    os.makedirs(f"{RES}/i4", exist_ok=True)
    corr, quint, dchg, strata = [], [], [], []
    for m in ("tml", "dory"):
        S, D = SD[m]
        T = trajectories(m)
        U = {("mc", k): v for k, v in mc_uncertainty(m).items()}
        U.update({("free", k): v for k, v in free_uncertainty(m).items()})
        for kind, meas in (("mc", "entropy"), ("mc", "gap"), ("free", "disagreement"), ("free", "entropy"), ("free", "unparseable")):
            for P in (S, D):
                items = [(k[1][0], v) for k, v in U.items() if k[0] == kind and k[1][1] == P and (k[1][0], P) in T]
                for ds in sorted({v["dataset"] for _, v in items}):
                    sub = [(q, v) for q, v in items if v["dataset"] == ds]
                    x = [v[meas] for q, v in sub]
                    for outc in ("log_len", "cap", "correct", "revisits"):
                        pairs = [(xx, T[(q, P)][outc]) for xx, (q, v) in zip(x, sub) if T[(q, P)][outc] is not None]
                        if not pairs:
                            continue
                        r, p = spearman(*zip(*pairs))
                        corr.append(dict(model=m, depth=P, kind=kind, uncertainty=meas, dataset=ds, outcome=outc, n=len(pairs),
                                         spearman=None if r is None else round(r, 4), p=None if p is None else round(p, 5)))
                    if kind == "mc" and meas == "entropy":
                        gm = [(v["gold_margin"], T[(q, P)]["log_len"]) for q, v in sub if v["gold_margin"] is not None]
                        r, p = spearman(*zip(*gm)) if gm else (None, None)
                        corr.append(dict(model=m, depth=P, kind=kind, uncertainty="gold_margin_RETROSPECTIVE", dataset=ds, outcome="log_len",
                                         n=len(gm), spearman=None if r is None else round(r, 4), p=None if p is None else round(p, 5)))
                    # dev-defined quintiles
                    dev = [v[meas] for q, v in sub if dev_of(q)]
                    if len(dev) >= 10:
                        cuts = np.quantile(dev, [.2, .4, .6, .8])
                        for qn in range(5):
                            sel = [(q, v) for q, v in sub if not dev_of(q) and np.searchsorted(cuts, v[meas], side="right") == qn]
                            if sel:
                                quint.append(dict(model=m, depth=P, kind=kind, uncertainty=meas, dataset=ds, quintile=qn + 1, n=len(sel),
                                                  mean_uncertainty=round(float(np.mean([v[meas] for q, v in sel])), 4),
                                                  log_len=round(float(np.mean([T[(q, P)]["log_len"] for q, v in sel])), 4),
                                                  cap=round(float(np.mean([T[(q, P)]["cap"] for q, v in sel])), 4),
                                                  correct=round(float(np.mean([T[(q, P)]["correct"] for q, v in sel])), 4)))
                    # prompt-length tercile sensitivity
                    pl = [T[(q, P)]["n_prompt"] for q, v in sub if T[(q, P)]["n_prompt"]]
                    if len(pl) >= 30:
                        t3 = np.quantile(pl, [1 / 3, 2 / 3])
                        for t in range(3):
                            ss = [(v[meas], T[(q, P)]["log_len"]) for q, v in sub if T[(q, P)]["n_prompt"] and np.searchsorted(t3, T[(q, P)]["n_prompt"], side="right") == t]
                            r, p = spearman(*zip(*ss)) if ss else (None, None)
                            strata.append(dict(model=m, depth=P, kind=kind, uncertainty=meas, dataset=ds, prompt_tercile=t + 1, n=len(ss),
                                               spearman_log_len=None if r is None else round(r, 4)))
            # within-question depth change vs S-depth uncertainty
            qs = [k[1][0] for k in U if k[0] == kind and k[1][1] == S]
            for ds in sorted({U[(kind, (q, S))]["dataset"] for q in qs}):
                sel = [q for q in qs if U[(kind, (q, S))]["dataset"] == ds and (q, S) in T and (q, D) in T]
                if len(sel) < 8:
                    continue
                x = [U[(kind, (q, S))][meas] for q in sel]
                for outc in ("log_len", "cap", "correct"):
                    y = [T[(q, D)][outc] - T[(q, S)][outc] for q in sel]
                    r, p = spearman(x, y)
                    dchg.append(dict(model=m, kind=kind, uncertainty=f"{meas}_at_S", dataset=ds, outcome=f"{outc}_D_minus_S", n=len(sel),
                                     mean_change=round(float(np.mean(y)), 4), spearman=None if r is None else round(r, 4),
                                     p=None if p is None else round(p, 5)))
                if (kind, (sel[0], D)) in U:
                    du = [U[(kind, (q, D))][meas] - U[(kind, (q, S))][meas] for q in sel if (kind, (q, D)) in U]
                    dl = [T[(q, D)]["log_len"] - T[(q, S)]["log_len"] for q in sel if (kind, (q, D)) in U]
                    r, p = spearman(du, dl)
                    dchg.append(dict(model=m, kind=kind, uncertainty=f"{meas}_D_minus_S", dataset=ds, outcome="log_len_D_minus_S", n=len(du),
                                     mean_change=round(float(np.mean(du)), 4), spearman=None if r is None else round(r, 4),
                                     p=None if p is None else round(p, 5)))
    from i_boot import add_bh
    wcsv(f"{RES}/i4/correlations.csv", add_bh(corr))
    wcsv(f"{RES}/i4/quintiles.csv", quint)
    wcsv(f"{RES}/i4/depth_change.csv", add_bh(dchg))
    wcsv(f"{RES}/i4/prompt_length_strata.csv", strata)
    print(len(corr), len(quint), len(dchg))


if __name__ == "__main__":
    main()
