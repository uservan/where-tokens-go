"""L1 common-reader continuation statistics (CPU; runs on whatever is complete; blind split for the primary test).

Unit = fresh natural question; S/D writer traces (seed 12101) cut at 512 reasoning tokens; readers S and D continue
with suffix seeds 12102 / 12103 (up to 4096 new tokens). Total generated budget B counts the writer header + cut
tokens + reader tokens. Outcome at B (rescored from the same continuations at 640 / 768 / 1024 / 1536 / 2560 / 4608):
  correct / wrong / invalid  the continuation finished (stop) within B with a gradable / wrong / unparseable answer
  unfinished                 not finished within B (incl. true truncation at the 4096-token cap)
A writer whose reasoning closed at or before the cut carries its natural answer at its actual total cost (full-policy
view; flagged 'closed_before_cut'); a shorter wrong response earns no success.
Primary natural endpoint (per model, two-sided): success at B = 1024, D writer minus S writer, averaged equally over
the two readers and two suffix seeds within question; equal weight per dataset; passage clusters resampled within
dataset (10,000 draws, seed 417); Holm with the L2 contrasts in jkl_primary.py.
Additional: mean total tokens to correct completion (all failures charged 4608), actual generated tokens, accuracy at
4608, paired both-correct token differences, outcome mix by arm, decomposition of the writer contrast into
both-finished / one-finished / both-live contributions (they sum to the total; negative terms reported), the both-live
no-explicit-answer subset (jkl_irepair.leak on both prefixes), reader contrast, interaction, other cuts (frozen 25%),
dev filler / shuffle arms vs clean.
  python src/jkl_stats_l1.py -> results/phase_jkl/l1/*.csv, figures
"""
import collections
import json
import os

import numpy as np

from jkl_common import GEN, L1_BUDGETS, L1_MAIN_CUT, L1_PRIMARY_BUDGET, MAN, RES, SD, SEEDS, load_jsonl, wcsv

CAPTOT = max(L1_BUDGETS)
OUTD = f"{RES}/l1"


def outcome_at_budget(r, gold, B, pred_at=None, n_options=None):
    """-> (outcome, tokens charged for the tokens-to-correct endpoint). r: continuation row (with 'pred', 'graded'
    fields added by load) or a natural-carry dict(natural=True, pred, n_total, finish)."""
    def judge(pred):
        if pred is None:
            return "invalid"
        return "correct" if pred == gold else "wrong"
    if r.get("natural"):
        n = r["n_total"]
        if n > B:
            return "unfinished", CAPTOT
        o = judge(r["pred"]) if r.get("finish", "stop") != "length" else "unfinished"
        return o, (n if o == "correct" else CAPTOT)
    n_total = r.get("n_header", 0) + r["cut"] + r["n_gen"]
    if n_total > B or r.get("finish") == "length":
        return "unfinished", CAPTOT
    pred = pred_at(r, r["n_gen"]) if pred_at else r.get("pred")
    o = judge(pred)
    return o, (n_total if o == "correct" else CAPTOT)


def load(m):
    from g_grade import extract
    S, D = SD[m]
    Q = {q["qid"]: q for q in map(json.loads, open(f"{MAN}/fresh_natural.jsonl"))}
    W = {}
    for P in (S, D):
        for r in load_jsonl(f"{GEN}/l1w_{m}_p{P}.jsonl"):
            if r["seed"] == SEEDS[0]:
                r["pred"] = extract(m, r["out"]) if r["closed"] or r["finish"] == "stop" else None
                W[(r["qid"], P)] = r
    C = {}
    for R in (S, D):
        for r in load_jsonl(f"{GEN}/l1c_{m}_r{R}.jsonl"):
            r["pred"] = extract(m, r["out"]) if r["finish"] == "stop" else None
            C[(r["qid"], r["writer"], R, r["cut"], r["arm"], r["seed"])] = r
    return Q, W, C


def cells(m, Q, W, C, cut, arm, B, hdr_len):
    """-> {qid: {(w, R, s): (outcome, tokens)}} for questions with both writers present; plus status per writer."""
    S, D = SD[m]
    out, status = {}, {}
    for qid, q in Q.items():
        if (qid, S) not in W or (qid, D) not in W:
            continue
        cell, st = {}, {}
        ok = True
        for w in (S, D):
            wr = W[(qid, w)]
            nh = hdr_len if wr["ids"][:hdr_len] == wr.get("_hdr", wr["ids"][:hdr_len]) else 0
            live = wr["n_reason"] - nh > cut
            st[w] = "live" if live else "closed_before_cut"
            for R in (S, D):
                for s in SEEDS[1:]:
                    if not live:
                        nat = dict(natural=True, pred=wr["pred"], n_total=wr["n_gen"], finish=wr["finish"])
                        cell[(w, R, s)] = outcome_at_budget(nat, q["gold"], B)
                    else:
                        r = C.get((qid, w, R, cut, arm, s))
                        if r is None:
                            ok = False
                            continue
                        cell[(w, R, s)] = outcome_at_budget(r, q["gold"], B)
        if ok and len(cell) == 8:
            out[qid] = cell
            status[qid] = st
    return out, status


def main():
    from i_boot import Joint, add_bh, row
    from jkl_irepair import leak
    from transformers import AutoTokenizer
    from loops import MODELS
    from jkl_common import HEADER
    os.makedirs(OUTD, exist_ok=True)
    res = collections.defaultdict(list)
    curves = {}
    for m in ("tml", "dory"):
        S, D = SD[m]
        Q, W, C = load(m)
        if not C:
            continue
        tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
        hdr = tok(HEADER[m], add_special_tokens=False)["input_ids"] if HEADER[m] else []
        for wr in W.values():
            wr["_hdr"] = hdr
        flag = {}
        for (qid, w), wr in W.items():
            nh = len(hdr) if hdr and wr["ids"][:len(hdr)] == hdr else 0
            flag[(qid, w)] = leak(tok.decode(wr["ids"][nh:nh + L1_MAIN_CUT], skip_special_tokens=False))
        for split in ("blind", "dev"):
            Qs = {k: v for k, v in Q.items() if v["split"] == split}
            for B in L1_BUDGETS:
                cl, st = cells(m, Qs, W, C, L1_MAIN_CUT, "clean", B, len(hdr))
                units = sorted(cl)
                if not units:
                    continue
                J = Joint(units, lambda u: Q[u]["dataset"], lambda u: (Q[u]["dataset"], Q[u]["group"]))
                lab = dict(model=m, split=split, cut=L1_MAIN_CUT, arm="clean", budget=B)
                succ = {q: {k: float(v[0] == "correct") for k, v in c.items()} for q, c in cl.items()}
                tokc = {q: {k: float(v[1]) for k, v in c.items()} for q, c in cl.items()}
                mw = lambda d, w: np.mean([d[(w, R, s)] for R in (S, D) for s in SEEDS[1:]])
                mr = lambda d, R: np.mean([d[(w, R, s)] for w in (S, D) for s in SEEDS[1:]])
                cell = lambda d, w, R: np.mean([d[(w, R, s)] for s in SEEDS[1:]])
                defs = {
                    "writer_D_minus_S_success": {q: mw(d, D) - mw(d, S) for q, d in succ.items()},
                    "reader_D_minus_S_success": {q: mr(d, D) - mr(d, S) for q, d in succ.items()},
                    "interaction_success": {q: (cell(d, D, D) - cell(d, D, S)) - (cell(d, S, D) - cell(d, S, S)) for q, d in succ.items()},
                }
                if B == CAPTOT:
                    defs["writer_D_minus_S_tokens_to_correct"] = {q: mw(d, D) - mw(d, S) for q, d in tokc.items()}
                    defs["reader_D_minus_S_tokens_to_correct"] = {q: mr(d, D) - mr(d, S) for q, d in tokc.items()}
                for w in (S, D):
                    for R in (S, D):
                        defs[f"success_w{w}_r{R}"] = {q: cell(d, w, R) for q, d in succ.items()}
                        if B == CAPTOT:
                            defs[f"tokens_to_correct_w{w}_r{R}"] = {q: cell(d, w, R) for q, d in tokc.items()}
                for name, vals in defs.items():
                    pt, bs, n, nds = J.stat(vals)
                    res["contrasts"].append(row(dict(lab, contrast=name), pt, bs, n, nds))
                if B == L1_PRIMARY_BUDGET:
                    # decomposition of the writer contrast by writer status at the cut
                    diff = defs["writer_D_minus_S_success"]
                    cat = {q: ("both_finished" if all(v == "closed_before_cut" for v in st[q].values()) else
                               "both_live" if all(v == "live" for v in st[q].values()) else "one_finished") for q in units}
                    for c in ("both_finished", "one_finished", "both_live"):
                        pt, bs, n, nds = J.stat({q: (diff[q] if cat[q] == c else 0.0) for q in units})
                        res["decomposition"].append(row(dict(lab, component=c, n_in_component=sum(v == c for v in cat.values())), pt, bs, n, nds))
                    noans = {q: diff[q] for q in units if cat[q] == "both_live" and not flag.get((q, S)) and not flag.get((q, D))}
                    pt, bs, n, nds = J.stat(noans)
                    res["contrasts"].append(row(dict(lab, contrast="writer_D_minus_S_success_both_live_noans"), pt, bs, n, nds))
                    pt, bs, n, nds = J.stat({q: diff[q] for q in units if cat[q] == "both_live"})
                    res["contrasts"].append(row(dict(lab, contrast="writer_D_minus_S_success_both_live"), pt, bs, n, nds))
                # outcome mix by arm
                mix = collections.Counter()
                for q, c in cl.items():
                    for (w, R, s), (o, _) in c.items():
                        mix[(w, R, o)] += 1
                for (w, R, o), v in sorted(mix.items()):
                    res["outcomes"].append(dict(lab, writer=w, reader=R, outcome=o, n=v))
                if split == "blind":
                    curves.setdefault(m, {})[B] = {(w, R): np.mean([cell(d, w, R) for d in succ.values()]) for w in (S, D) for R in (S, D)}
            # other cuts (frozen 25%) and dev arms
            for cut, arm in [(c, "clean") for c in (128, 2048)] + ([(L1_MAIN_CUT, a) for a in ("filler", "shuffle")] if split == "dev" else []):
                cl, st = cells(m, Qs, W, C, cut, arm, L1_PRIMARY_BUDGET + (cut - L1_MAIN_CUT if arm == "clean" else 0), len(hdr))
                if not cl:
                    continue
                units = sorted(cl)
                J = Joint(units, lambda u: Q[u]["dataset"], lambda u: (Q[u]["dataset"], Q[u]["group"]))
                succ = {q: {k: float(v[0] == "correct") for k, v in c.items()} for q, c in cl.items()}
                mw = lambda d, w: np.mean([d[(w, R, s)] for R in (S, D) for s in SEEDS[1:]])
                pt, bs, n, nds = J.stat({q: mw(d, D) - mw(d, S) for q, d in succ.items()})
                res["contrasts"].append(row(dict(model=m, split=split, cut=cut, arm=arm, budget=f"cut+512",
                                                 contrast="writer_D_minus_S_success"), pt, bs, n, nds))
    for k, v in res.items():
        wcsv(f"{OUTD}/{k}.csv", add_bh(v) if v and "p" in v[0] else v)
    if curves:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axs = plt.subplots(1, len(curves), figsize=(5.5 * len(curves), 4), squeeze=False)
        for ax, (m, cv) in zip(axs[0], curves.items()):
            Bs = sorted(cv)
            for (w, R) in cv[Bs[0]]:
                ax.plot(Bs, [cv[B][(w, R)] for B in Bs], marker="o", label=f"writer {w} / reader {R}")
            ax.set_xscale("log", base=2)
            ax.set_xlabel("total generated budget (tokens)")
            ax.set_ylabel("success (correct within budget)")
            ax.set_title(f"L1 common reader, {m}, switch at 512 (blind)")
            ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(f"{OUTD}/success_vs_budget.png", dpi=130)
    print({k: len(v) for k, v in res.items()})


if __name__ == "__main__":
    main()
