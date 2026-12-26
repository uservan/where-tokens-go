"""Phase F §1: E2 expansion statistics (conditional on the original shallow failure).

Per continuation: correct, answered (natural end with an answer), capped, natural, restricted tokens to answer
(budget when none), rep8 (E2 word 8-gram rule; outcome, not baseline). Seeds averaged within item and depth.
Primary statistic per model: mean over intact matched pairs of
    [(deep - shallow) correct | case] - [(deep - shallow) correct | control]
5000 pair bootstrap draws, 95% percentile CI, two-sided bootstrap p (centered), Holm over the two model contrasts.
Strata: new primary (Phase F, disjoint qids), legacy (40 original pairs), cumulative (legacy + new primary),
secondary cohort (case = shallow cap regardless of deep outcome), sensitivity control (control matched on prefix
length and remaining budget). Breakdown: baseline (pre-intervention) repetition rep8_pre of the case, dataset mix;
balance table of case vs control covariates.
  python src/f_e2_stats.py -> results/phase_f/e2_expand/{contrasts,summary,balance,by_baseline,by_dataset}.csv
"""
import argparse
import collections
import csv
import json
import os
import random

from transformers import AutoTokenizer

from c_run import sha
from d2_reanalysis import outcome
from e2_stats import END, rep8
from force_answer import DEEP
from loops import MODELS

B = 5000
M = ("correct", "answered", "capped", "natural", "t_answer", "rep8")


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    return adj


def boot(vals, seed):
    rng = random.Random(seed)
    n = len(vals)
    mu = sum(vals) / n
    bs = sorted(sum(rng.choice(vals) for _ in vals) / n for _ in range(B))
    # centered bootstrap p-value for H0: mean = 0
    p = (sum(abs(b - mu) >= abs(mu) for b in bs) + 1) / (B + 1)
    return mu, bs[int(.025 * B)], bs[int(.975 * B) - 1], p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--legacy", default="outputs/phase_d_v2/e2")
    ap.add_argument("--new", default="outputs/phase_f/e2_expand")
    ap.add_argument("--out", default="results/phase_f/e2_expand")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    toks = {}
    sel = {}  # (model, cohort, pair, role) -> selection row
    for m in ("tml", "dory"):
        t = toks.setdefault(m, AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True))
        for d, coh in ((a.legacy, "legacy"), (a.new, None)):
            for l in open(f"{d}/selection_{m}.jsonl"):
                s = json.loads(l)
                s["cohort"] = coh or s["cohort"]
                if "rep8_pre" not in s:
                    ids = t(s["orig_out"], add_special_tokens=False)["input_ids"]
                    c = len(ids) // 2
                    s.update(cut=c, n_prefix_reason=s["k"] + c, remaining=32768 - s["k"] - c,
                             rep8_pre=round(rep8("", t.decode(ids[:c])), 4))
                sel[(m, s["cohort"], s["pair"], s["role"])] = s
    R = collections.defaultdict(lambda: collections.defaultdict(list))
    for d, legacy in ((a.legacy, True), (a.new, False)):
        for m in ("tml", "dory"):
            for P in (1, DEEP[m]):
                f = f"{d}/{m}_e2_cont{P}.jsonl"
                if not os.path.exists(f):
                    continue
                t = toks[m]
                cnt = lambda s: len(t(s, add_special_tokens=False)["input_ids"])
                for l in open(f):
                    r = json.loads(l)
                    coh = "legacy" if legacy else r["cohort"]
                    o = outcome(m, r["dataset"], r["gold"], r["out"], r["n_cont"], r["finish"], cnt)
                    i = r["out"].find("\\boxed")
                    R[(m, coh, r["pair"], r["role"])][P].append(dict(
                        correct=float(o["correct"]), answered=float(o["natural"] and o["cat"] != "no_answer"),
                        capped=float(o["capped"]), natural=float(o["natural"]),
                        t_answer=cnt(r["out"][:i]) if (o["ended"] and i >= 0) else r["budget"],
                        rep8=rep8(r["tail_text"], r["out"].split(END[m], 1)[0])))
    item = {}
    for k, v in R.items():
        m = k[0]
        if 1 in v and DEEP[m] in v:
            item[k] = {P: {x: sum(z[x] for z in v[P]) / len(v[P]) for x in M} for P in (1, DEEP[m])}
    diff = lambda k, x: item[k][DEEP[k[0]]][x] - item[k][1][x]
    rows, summ, prim_p = [], [], []
    strata = [("new_primary", ["primary"], "control"), ("legacy", ["legacy"], "control"),
              ("cumulative", ["legacy", "primary"], "control"), ("secondary", ["secondary"], "control"),
              ("new_primary_sens", ["primary"], "control_sens")]
    for m in ("tml", "dory"):
        for name, cohs, crole in strata:
            pairs = sorted({(c, p) for (mm, c, p, r) in item if mm == m and c in cohs and r == "trunc"
                            and (m, c, p, crole) in item})
            if not pairs:
                continue
            for x in M:
                for role, f in (("case", lambda c, p: diff((m, c, p, "trunc"), x)),
                                ("control", lambda c, p: diff((m, c, p, crole), x)),
                                ("case_minus_control", lambda c, p: diff((m, c, p, "trunc"), x) - diff((m, c, p, crole), x))):
                    mu, lo, hi, p = boot([f(c, pp) for c, pp in pairs], seed=int(sha([m, name, x, role])[:6], 16))
                    rows.append(dict(model=m, stratum=name, metric=x, contrast=f"deep-shallow|{role}", n_pairs=len(pairs),
                                     n_case_qids=len({sel[(m, c, pp, 'trunc')]['qid'] for c, pp in pairs}),
                                     diff=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4), p=round(p, 4), p_holm=""))
                    if name == "new_primary" and x == "correct" and role == "case_minus_control":
                        prim_p.append(len(rows) - 1)
            for role in ("trunc", crole):
                for P in (1, DEEP[m]):
                    v = [item[(m, c, pp, role)][P] for c, pp in pairs]
                    summ.append(dict(model=m, stratum=name, role=role, depth=P, n=len(v),
                                     **{x: round(sum(z[x] for z in v) / len(v), 4) for x in M}))
    for i, adj in zip(prim_p, holm([rows[i]["p"] for i in prim_p])):
        rows[i]["p_holm"] = round(adj, 4)
    bal, byb, byd = [], [], []
    for m in ("tml", "dory"):
        for coh in ("legacy", "primary", "secondary"):
            for role in ("trunc", "control", "control_sens"):
                v = [s for (mm, c, p, r), s in sel.items() if mm == m and c == coh and r == role]
                if v:
                    q = sorted(s["rep8_pre"] for s in v)
                    bal.append(dict(model=m, cohort=coh, role=role, n=len(v),
                                    k_plus_c=round(sum(s["n_prefix_reason"] for s in v) / len(v)),
                                    remaining=round(sum(s["remaining"] for s in v) / len(v)),
                                    rep8_pre_mean=round(sum(q) / len(q), 4), rep8_pre_p25=q[len(q) // 4],
                                    rep8_pre_p50=q[len(q) // 2], rep8_pre_p75=q[3 * len(q) // 4],
                                    datasets=json.dumps(collections.Counter(s["dataset"] for s in v))))
        pairs = sorted({(c, p) for (mm, c, p, r) in item if mm == m and c in ("legacy", "primary") and r == "trunc"
                        and (m, c, p, "control") in item})
        for lo_, hi_, lab in ((0, .1, "<0.10"), (.1, .25, "0.10-0.25"), (.25, .5, "0.25-0.50"), (.5, 1.01, ">=0.50")):
            sub = [(c, p) for c, p in pairs if lo_ <= sel[(m, c, p, "trunc")]["rep8_pre"] < hi_]
            if len(sub) >= 3:
                mu, lo, hi, _ = boot([diff((m, c, p, "trunc"), "correct") - diff((m, c, p, "control"), "correct")
                                      for c, p in sub], seed=7)
                mc, _, _, _ = boot([diff((m, c, p, "trunc"), "correct") for c, p in sub], seed=8)
                byb.append(dict(model=m, case_rep8_pre=lab, n_pairs=len(sub), case_deep_minus_shallow=round(mc, 4),
                                case_minus_control=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4)))
        for ds in sorted({sel[(m, c, p, "trunc")]["dataset"] for c, p in pairs}):
            sub = [(c, p) for c, p in pairs if sel[(m, c, p, "trunc")]["dataset"] == ds]
            v = [diff((m, c, p, "trunc"), "correct") - diff((m, c, p, "control"), "correct") for c, p in sub]
            byd.append(dict(model=m, dataset=ds, n_pairs=len(sub), case_minus_control=round(sum(v) / len(v), 4),
                            case_deep_minus_shallow=round(sum(diff((m, c, p, "trunc"), "correct") for c, p in sub) / len(sub), 4)))
    for name, data in (("contrasts", rows), ("summary", summ), ("balance", bal), ("by_baseline", byb), ("by_dataset", byd)):
        if data:
            with open(f"{a.out}/{name}.csv", "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)
    print(f"[f_e2_stats] items={len(item)} -> {a.out}")


if __name__ == "__main__":
    main()
