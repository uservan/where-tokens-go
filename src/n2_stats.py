"""Phase N2 statistics (CPU; runs on whatever is complete; frozen before blind outcomes are inspected).

Unit = natural panel ID (common ledger id). Writers S/D (seed 14101) cut at 512 reasoning tokens; readers S and D
continue with seeds 14102/14103 (4096 new tokens). Total generated tokens = writer header + cut (arm body length for
control arms) + reader tokens. Outcome at budget B: correct (finished within B with the gold answer, original graders),
wrong, invalid (finished, unparseable), unfinished. A writer that closed reasoning at or before the cut carries its own
answer at its own total cost (closure case). Failure cost for tokens-to-correct: 4608.
PRIMARY per model (blind split): p_correct@1024, D writer minus S writer, readers and seeds averaged within ID (equal
reader weight), equal dataset weight within domain, then equal domain weight; passage clusters resampled within
dataset (10,000 draws, seed 417, centered plus-one two-sided p). Secondary: budgets 640..4608, tokens to correct,
uncapped length, wrong early stops, revisits, realized compute (tokens x depth), reader effect, interaction, both-live,
both-live without explicit proposals, closure decomposition, other cuts (sub20), control arms (sub20), dev, BH by lane.
  .venv/bin/python src/n2_stats.py -> results/phase_n/n2/*.csv, primary_parts/n2.csv, validation_parts/n2.csv,
                                     verdict_parts/n2.md, outputs/phase_n/n2/per_id.jsonl (ledger-keyed, for N6)
"""
import collections
import json
import os
import re
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2_common import (BUDGETS, DEPTHS, FAIL_COST, MAIN_CUT, OUT, PRIMARY_BUDGET, READER_SEEDS, RES, SD, WRITER_SEED,  # noqa: E402
                       has_proposal, items, lane_done, load_jsonl)
from n2_gen import cont_path, writer_path  # noqa: E402
from jkl_common import wcsv  # noqa: E402

REVISIT = re.compile(r"\b(wait|hmm+|let me (?:re-?check|double-?check|verify|reconsider|re-?examine)|actually,|on second thought)\b", re.I)
RUNTIME = {"dory": "dory_vllm_bf16_native", "tml": "tml_sglang_bf16_native", "ouro": "ouro_hf_bf16_static_cache"}


def grade_text(m, kind, out, gold, n_options):
    from g_grade import extract, grade
    pred = extract(m, out)
    if pred is None:
        return None, "invalid"
    return pred, ("correct" if grade(kind, pred, gold, n_options or 10) else "wrong")


def outcome(rec, B):
    """rec: dict(n_total, finished, verdict). -> (outcome at B, cost to correct)"""
    if not rec["finished"] or rec["n_total"] > B:
        return "unfinished", FAIL_COST
    o = rec["verdict"]
    return o, (rec["n_total"] if o == "correct" else FAIL_COST)


def load(m):
    Q = {q["qid"]: q for q in items("nat")}
    W, C = {}, {}
    for P in DEPTHS[m]:
        for r in load_jsonl(writer_path(m, P, "nat")):
            if r["seed"] != WRITER_SEED:
                continue
            _, v = grade_text(m, r["kind"], r["out"], r["gold"], r["n_options"])
            r["verdict"] = v if r["finish"] == "stop" else "unfinished"
            r["body_text"] = None
            W[(r["qid"], P)] = r
    S, D = SD[m]
    for R in (S, D):
        for r in load_jsonl(cont_path(m, R)):
            _, v = grade_text(m, r["kind"], r["out"], r["gold"], r["n_options"])
            r["verdict"] = v if r["finish"] == "stop" else "unfinished"
            C[(r["qid"], r["writer"], R, r["cut"], r["arm"], r["seed"])] = r
    return Q, W, C


def cells(m, Q, W, C, cut, arm, units=None):
    """-> {qid: {(w, R, s): rec}}, {qid: {w: status}} for items with both writers and all 8 cells."""
    S, D = SD[m]
    out, st = {}, {}
    for qid in (units or Q):
        if (qid, S) not in W or (qid, D) not in W:
            continue
        cell, s0, ok = {}, {}, True
        for w in (S, D):
            wr = W[(qid, w)]
            live = wr["n_reason"] - wr["n_header"] > cut
            s0[w] = "live" if live else "closed_before_cut"
            for R in (S, D):
                for s in READER_SEEDS:
                    if not live:
                        cell[(w, R, s)] = dict(n_total=wr["n_gen"], finished=wr["finish"] == "stop", verdict=wr["verdict"],
                                               natural=True, n_gen=0, depth_tokens=wr["n_gen"] * w, revisits=0)
                        continue
                    r = C.get((qid, w, R, cut, arm, s))
                    if r is None:
                        ok = False
                        continue
                    body = r.get("n_body", cut)
                    cell[(w, R, s)] = dict(n_total=r["n_header"] + body + r["n_gen"], finished=r["finish"] == "stop",
                                           verdict=r["verdict"], natural=False, n_gen=r["n_gen"],
                                           depth_tokens=(r["n_header"] + body) * w + r["n_gen"] * R,
                                           revisits=len(REVISIT.findall(r["out"] or "")), t_sec=r.get("t_sec", 0))
        if ok:
            out[qid], st[qid] = cell, s0
    return out, st


class DomJoint:
    """Cluster bootstrap (i_boot draws) with equal dataset weight within domain, then equal domain weight."""

    def __init__(self, units, Q):
        from i_boot import Joint
        self.J = Joint(units, lambda u: Q[u]["dataset"], lambda u: (Q[u]["dataset"], Q[u]["group"]))
        self.dom = {Q[u]["dataset"]: Q[u]["domain"] for u in units}

    def stat(self, vals):
        J = self.J
        v = np.full(len(J.units), np.nan)
        for u, x in vals.items():
            if u in J.ix and x is not None:
                v[J.ix[u]] = float(x)
        ok = np.isfinite(v)
        per = collections.defaultdict(list)
        nds = {}
        for d in J.dsets:
            msk = J.dsmask[d] & ok
            if not msk.sum():
                continue
            nds[d] = int(msk.sum())
            w = J.W[:, msk]
            s = w.sum(1)
            per[self.dom[d]].append((v[msk].mean(), np.where(s > 0, (w * v[msk]).sum(1) / np.maximum(s, 1e-9), np.nan)))
        if not per:
            return None, None, 0, {}
        pts = [np.mean([p for p, _ in x]) for x in per.values()]
        bss = [np.nanmean(np.vstack([b for _, b in x]), 0) for x in per.values()]
        return float(np.mean(pts)), np.nanmean(np.vstack(bss), 0), int(sum(nds.values())), nds


def main():
    from i_boot import add_bh, row
    os.makedirs(RES, exist_ok=True)
    t_run = time.strftime("%Y-%m-%dT%H:%M")
    res = collections.defaultdict(list)
    primary, valid, per_id, verdict = [], [], [], []
    curves = {}
    for m in ("tml", "dory", "ouro"):
        S, D = SD[m]
        Q, W, C = load(m)
        lanes = [t for t in json.load(open("script/lanes_n2.json"))["lanes"] if m in t["tag"]]
        running = not all(lane_done(t["tag"]) for t in lanes if "hold" not in t)
        nW = {P: sum(1 for (q, p) in W if p == P) for P in DEPTHS[m]}
        res["coverage"].append(dict(model=m, **{f"writers_p{P}": n for P, n in nW.items()}, continuations=len(C)))
        if not C:
            primary.append(dict(test=f"N2-{m}", model=m, contrast="D_writer_minus_S_writer", measure="p_correct@1024", n=0,
                                estimate=None, lo=None, hi=None, p=None, status="unavailable (no continuations yet)",
                                runtime=RUNTIME[m]))
            continue
        for split in ("blind", "dev"):
            Qs = {k: v for k, v in Q.items() if v["split"] == split}
            cl, st = cells(m, Qs, W, C, MAIN_CUT, "clean")
            units = sorted(cl)
            if not units:
                continue
            J = DomJoint(units, Q)
            mw = lambda d, w: np.mean([d[(w, R, s)] for R in (S, D) for s in READER_SEEDS])
            mr = lambda d, R: np.mean([d[(w, R, s)] for w in (S, D) for s in READER_SEEDS])
            ce = lambda d, w, R: np.mean([d[(w, R, s)] for s in READER_SEEDS])
            for B in BUDGETS:
                lab = dict(model=m, split=split, cut=MAIN_CUT, arm="clean", budget=B)
                succ = {q: {k: float(outcome(r, B)[0] == "correct") for k, r in c.items()} for q, c in cl.items()}
                wrong = {q: {k: float(outcome(r, B)[0] == "wrong") for k, r in c.items()} for q, c in cl.items()}
                defs = {"writer_D_minus_S_p_correct": {q: mw(d, D) - mw(d, S) for q, d in succ.items()},
                        "reader_D_minus_S_p_correct": {q: mr(d, D) - mr(d, S) for q, d in succ.items()},
                        "interaction_p_correct": {q: (ce(d, D, D) - ce(d, D, S)) - (ce(d, S, D) - ce(d, S, S)) for q, d in succ.items()},
                        "writer_D_minus_S_wrong_early_stop": {q: mw(d, D) - mw(d, S) for q, d in wrong.items()}}
                for w in (S, D):
                    for R in (S, D):
                        defs[f"p_correct_w{w}_r{R}"] = {q: ce(d, w, R) for q, d in succ.items()}
                if B == BUDGETS[-1]:
                    cost = {q: {k: float(outcome(r, B)[1]) for k, r in c.items()} for q, c in cl.items()}
                    unc = {q: {k: float(r["n_total"]) for k, r in c.items()} for q, c in cl.items()}
                    comp = {q: {k: float(r["depth_tokens"]) for k, r in c.items()} for q, c in cl.items()}
                    rev = {q: {k: float(r["revisits"]) for k, r in c.items()} for q, c in cl.items()}
                    for nm, dd in (("tokens_to_correct", cost), ("total_tokens_uncapped", unc), ("depth_x_tokens", comp),
                                   ("revisit_markers", rev)):
                        defs[f"writer_D_minus_S_{nm}"] = {q: mw(d, D) - mw(d, S) for q, d in dd.items()}
                        defs[f"reader_D_minus_S_{nm}"] = {q: mr(d, D) - mr(d, S) for q, d in dd.items()}
                        for w in (S, D):
                            for R in (S, D):
                                defs[f"{nm}_w{w}_r{R}"] = {q: ce(d, w, R) for q, d in dd.items()}
                for name, vals in defs.items():
                    pt, bs, n, nds = J.stat(vals)
                    res["contrasts"].append(row(dict(lab, contrast=name), pt, bs, n, nds))
                    if split == "blind" and B == PRIMARY_BUDGET and name == "writer_D_minus_S_p_correct":
                        lo_hi = row({}, pt, bs, n, nds)
                        status = "interim (N2 lanes running)" if running else "available"
                        primary.append(dict(test=f"N2-{m}", model=m, contrast="D_writer_minus_S_writer", measure="p_correct@1024",
                                            n=n, estimate=lo_hi["estimate"], lo=lo_hi["lo"], hi=lo_hi["hi"], p=lo_hi["p"],
                                            status=status, runtime=RUNTIME[m]))
                        verdict.append(f"- {m}: D-S writer p_correct@1024 = {lo_hi['estimate']} [{lo_hi['lo']}, {lo_hi['hi']}], "
                                       f"p={lo_hi['p']}, n={n} blind IDs ({status}); by dataset {lo_hi.get('n_by_dataset')}")
                        # leave-one-domain-out
                        for dom in sorted(set(Q[u]["domain"] for u in units)):
                            J2 = DomJoint([u for u in units if Q[u]["domain"] != dom], Q)
                            pt2, bs2, n2, nds2 = J2.stat(vals)
                            res["lodo"].append(row(dict(lab, contrast=name, left_out=dom), pt2, bs2, n2, nds2))
                        for u in units:
                            per_id.append(dict(id=u, model=m, dataset=Q[u]["dataset"], domain=Q[u]["domain"], split=split,
                                               writer_effect_p1024=vals[u], status_S=st[u][S], status_D=st[u][D]))
                if B == PRIMARY_BUDGET:
                    diff = defs["writer_D_minus_S_p_correct"]
                    cat = {q: ("both_finished" if all(v == "closed_before_cut" for v in st[q].values()) else
                               "both_live" if all(v == "live" for v in st[q].values()) else "one_finished") for q in units}
                    for c in ("both_finished", "one_finished", "both_live"):
                        pt, bs, n, nds = J.stat({q: (diff[q] if cat[q] == c else 0.0) for q in units})
                        res["decomposition"].append(row(dict(lab, component=c, n_in_component=sum(v == c for v in cat.values())), pt, bs, n, nds))
                    pt, bs, n, nds = J.stat({q: diff[q] for q in units if cat[q] == "both_live"})
                    res["contrasts"].append(row(dict(lab, contrast="writer_D_minus_S_p_correct_both_live"), pt, bs, n, nds))
                    noans = {}
                    for q in units:
                        if cat[q] != "both_live":
                            continue
                        flags = []
                        for w in (S, D):
                            wr = W[(q, w)]
                            flags.append(has_proposal(_prefix_text(m, wr, MAIN_CUT)))
                        if not any(flags):
                            noans[q] = diff[q]
                    pt, bs, n, nds = J.stat(noans)
                    res["contrasts"].append(row(dict(lab, contrast="writer_D_minus_S_p_correct_both_live_answer_free"), pt, bs, n, nds))
                mix = collections.Counter()
                for q, c in cl.items():
                    for (w, R, s), r in c.items():
                        mix[(w, R, outcome(r, B)[0])] += 1
                for (w, R, o), v in sorted(mix.items()):
                    res["outcomes"].append(dict(lab, writer=w, reader=R, outcome=o, n=v))
                if split == "blind":
                    curves.setdefault(m, {})[B] = {(w, R): float(np.mean([ce(d, w, R) for d in succ.values()])) for w in (S, D) for R in (S, D)}
            # native writer curves at every depth (own completion, incl. mid-depth writers on sub20)
            for P in DEPTHS[m]:
                ws = [W[(q, P)] for q in Qs if (q, P) in W]
                for B in BUDGETS:
                    ok = [float(w["finish"] == "stop" and w["n_gen"] <= B and w["verdict"] == "correct") for w in ws]
                    res["native_writer"].append(dict(model=m, split=split, writer=P, budget=B, n=len(ws),
                                                     p_correct=round(float(np.mean(ok)), 4) if ok else None,
                                                     sub20_only=P in DEPTHS[m][1:-1]))
            # other cuts and control arms (sub20)
            for cut, arm in [(c, "clean") for c in (128, 2048)] + [(MAIN_CUT, a) for a in ("mask", "shuffle", "replay")] + [(MAIN_CUT, "clean_sub20")]:
                arm_ = "clean" if arm == "clean_sub20" else arm
                sub = [q for q in Qs if Q[q]["sub20"]]
                cl2, st2 = cells(m, Qs, W, C, cut, arm_, sub)
                if not cl2:
                    continue
                J2 = DomJoint(sorted(cl2), Q)
                B = PRIMARY_BUDGET + (cut - MAIN_CUT)
                succ = {q: {k: float(outcome(r, B)[0] == "correct") for k, r in c.items()} for q, c in cl2.items()}
                pt, bs, n, nds = J2.stat({q: mw(d, D) - mw(d, S) for q, d in succ.items()})
                res["arms"].append(row(dict(model=m, split=split, cut=cut, arm=arm, budget=f"cut+512",
                                            contrast="writer_D_minus_S_p_correct"), pt, bs, n, nds))
                lm = [C[k]["len_mismatch"] for k in C if k[3] == cut and k[4] == arm_ and "len_mismatch" in C[k] and k[0] in cl2]
                if lm:
                    res["arm_length"].append(dict(model=m, split=split, arm=arm, n=len(lm), mean_len_mismatch=round(float(np.mean(lm)), 2),
                                                  median=float(np.median(lm)), frac_nonzero=round(float(np.mean(np.array(lm) != 0)), 3)))
    for k, v in res.items():
        wcsv(f"{RES}/{k}.csv", add_bh(v) if v and "p" in v[0] else v)
    wcsv("results/phase_n/primary_parts/n2.csv", primary)
    for m in ("tml", "dory", "ouro"):
        valid.append(dict(model=m, variant=RUNTIME[m], depth="S/D", metric="native_serving_behavior_runtime",
                          value="validated in earlier phases" if m != "ouro" else "Phase I gate_pass all depths",
                          threshold="behavior only (no hooks)", passes=True,
                          source={"tml": "native SGLang serving = N1 reference runtime (n1/tml_native_summary.json gate_reference "
                                          "pass at 1/3/5; engine c1-vs-c32 greedy .996-.997); JKL L1 serving runtime",
                                  "dory": "native vLLM serving = N1 reference runtime (n1/backends.json); JKL L1 serving runtime",
                                  "ouro": "official forward, Phase I gate_pass all depths (results/phase_i/i1/validation.json)"}[m]))
    wcsv("results/phase_n/validation_parts/n2.csv", valid)
    os.makedirs(os.path.dirname(f"{OUT}/per_id.jsonl"), exist_ok=True)
    with open(f"{OUT}/per_id.jsonl", "w") as fh:
        for r in per_id:
            fh.write(json.dumps(r) + "\n")
    vpath = "results/phase_n/verdict_parts/n2.md"
    try:  # a hand-written final verdict (marker line) is never overwritten; the auto summary goes next to the tables
        if "<!-- n2-final-verdict -->" in open(vpath).read():
            vpath = f"{RES}/verdict_auto.md"
    except OSError:
        pass
    with open(vpath, "w") as fh:
        fh.write(f"### N2\n\nRun {t_run}. Primary (blind natural IDs, cut 512, readers S/D x 2 seeds):\n\n" + "\n".join(verdict) +
                 "\n\nSecondary tables: results/phase_n/n2/{contrasts,decomposition,lodo,arms,arm_length,native_writer,outcomes,coverage}.csv\n\n"
                 "### Verdicts\n\nInterim until every N2 lane completes; see primary_parts/n2.csv status. Holm over the six primaries is applied by the report.\n")
    if curves:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axs = plt.subplots(1, len(curves), figsize=(5 * len(curves), 4), squeeze=False)
        for ax, (m, cv) in zip(axs[0], curves.items()):
            Bs = sorted(cv)
            for wr in cv[Bs[0]]:
                ax.plot(Bs, [cv[B][wr] for B in Bs], marker="o", label=f"writer {wr[0]} / reader {wr[1]}")
            ax.set_xscale("log", base=2)
            ax.set_xlabel("total generated tokens")
            ax.set_ylabel("P(correct within budget)")
            ax.set_title(f"N2 {m}: switch at 512 (blind)")
            ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(f"{RES}/success_vs_budget.png", dpi=130)
    print({k: len(v) for k, v in res.items()}, primary)


_TOK = {}


def _prefix_text(m, wr, cut):
    from transformers import AutoTokenizer
    if m not in _TOK:
        if m == "ouro":
            from ouro_hf import REPO, REVISION
            _TOK[m] = AutoTokenizer.from_pretrained(REPO, revision=REVISION)
        else:
            from loops import MODELS
            _TOK[m] = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    nh = wr["n_header"]
    return _TOK[m].decode(wr["ids"][nh:nh + cut], skip_special_tokens=False)


if __name__ == "__main__":
    main()
