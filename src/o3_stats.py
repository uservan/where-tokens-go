"""Phase O3 statistics (CPU; frozen before blind outcomes are inspected).

Unit = natural ledger item (qid). Outcome per continuation at budget B (256/512/1024/2048): correct = stopped within
B new tokens with the gold answer (original graders, g_grade); note-inclusive variants charge the note tokens to the
same budget. Per item and (reader, arm): mean over suffix seeds 15101/15102. Complete case for a contrast = every
seed of every cell it uses is present (missing cells are counted and reported).
PRIMARY per model (blind natural items): I = [P(c@1024|correct) - P(c@1024|neutral)] at S - the same at D.
Cluster bootstrap (src/i_boot draws; 10,000, seed 417; base problems resampled within dataset, jointly across seeds,
readers and arms because the unit carries all of them), equal dataset weight within domain, equal domain weight;
centered plus-one two-sided p. Secondary rows get BH within this file (q_bh).
  .venv/bin/python src/o3_stats.py [--split blind|dev|pilot] -> results/phase_o/o3/*.csv, figures,
        primary_parts/c.csv, verdict_parts/o3.md (numbers only; interpretation is written by hand)
"""
import argparse
import collections
import json
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o3_common import (all_paths, ARMS, BUDGETS, CAP, DEPTHS, EXT_CAP, GEN, PRIMARY_BUDGET, RES, RUNTIME, SD, SEEDS,  # noqa: E402
                       assign_blocks, cost, grade, interaction, load_items, load_jsonl, outcome)
from jkl_common import wcsv  # noqa: E402

OUT = f"{RES}/o3"
EVID, BUDG = [], []


# ------------------------------------------------------------------ loading
def num_re(v):
    v = re.escape(str(v).strip())
    return re.compile(r"(?<![\d.])" + v + r"(?![\d])") if re.fullmatch(r"-?[\d.,/]+", str(v).strip()) else re.compile(r"\b" + v + r"\b", re.I)


def load_recs(m, depths=None, gen=None):
    """-> {(qid, world, depth, arm, seed): rec} with verdict, text-use flags and, on sub10, the 4096 extension."""
    R = {}
    gen = gen or GEN
    for P in depths or DEPTHS[m]:
        ext = {r["parent"]: r for p in all_paths("o3x", m, P, gen) for r in load_jsonl(p)}
        for r in (x for p in all_paths("o3", m, P, gen) for x in load_jsonl(p)):
            pred, v = grade(m, r["kind"], r["out"], r["gold"], r["n_options"])
            r["pred"], r["verdict"] = pred, v
            body = r["out"]
            r["uses_value"] = bool(r.get("value") and num_re(r["value"]).search(body))
            r["uses_wrong"] = bool(r.get("wrong_value") and num_re(r["wrong_value"]).search(body))
            x = ext.get(r["key"])
            if x is not None:
                full = r["out"] + x["out"]
                _, v4 = grade(m, r["kind"], full, r["gold"], r["n_options"])
                r["x4096"] = dict(finish=x["finish"], n_gen=r["n_gen"] + x["n_gen"], verdict=v4)
            elif r.get("sub10") and r["finish"] == "stop":
                r["x4096"] = dict(finish="stop", n_gen=r["n_gen"], verdict=v)
            R[(r["qid"], r.get("world"), P, r["arm"], r["seed"])] = r
    return R


def per_item(R, m, qids, fn, readers=None, arms=ARMS, seeds=SEEDS):
    """fn(rec) -> float. -> {qid: {(role, arm): mean over seeds}} (cells with any missing seed are omitted)."""
    S, D = SD[m]
    readers = readers or {"S": S, "D": D}
    out = {}
    for q in qids:
        cell = {}
        for role, P in readers.items():
            for arm in arms:
                v = [R.get((q, None, P, arm, s)) for s in seeds]
                if all(x is not None for x in v):
                    vals = [fn(x) for x in v]
                    if all(y is not None for y in vals):
                        cell[(role, arm)] = float(np.mean(vals))
        out[q] = cell
    return out


def need(cells, keys):
    return all(k in cells for k in keys)


PRIM_KEYS = [(r, a) for r in ("S", "D") for a in ("correct", "neutral")]


# ------------------------------------------------------------------ bootstrap
class DJ:
    """n2_stats.DomJoint over ledger items (group = base)."""

    def __init__(self, qids, Q):
        from n2_stats import DomJoint
        self.J = DomJoint(qids, {q: dict(dataset=Q[q]["dataset"], domain=Q[q]["domain"], group=Q[q]["base"]) for q in qids})

    def row(self, label, vals):
        from i_boot import summarize
        pt, bs, n, nds = self.J.stat(vals)
        lo, hi, p = summarize(pt, bs) if pt is not None else (None, None, None)
        r = dict(label, n=n, estimate=None if pt is None else round(pt, 5), lo=None if lo is None else round(lo, 5),
                 hi=None if hi is None else round(hi, 5), p=None if p is None else round(p, 5))
        r["n_by_dataset"] = ";".join(f"{k}:{v}" for k, v in sorted(nds.items()))
        return r


def primary_values(cells):
    return {q: interaction(c) for q, c in cells.items() if need(c, PRIM_KEYS)}


def expected(m, Q, released_block, split):
    blk = assign_blocks([Q[q] for q in Q if Q[q]["split"] == "blind"]) if split == "blind" else {}
    return [q for q in Q if Q[q]["split"] == split and (split != "blind" or blk[q][0] <= released_block)]


# ------------------------------------------------------------------ main
def analyse(m, Q, R, split, rows, prim, cov, released_block, target=4):
    S, D = SD[m]
    qids = [q for q in Q if Q[q]["split"] == split and not Q[q]["synthetic"]]
    exp = expected(m, Q, released_block, split)
    B = PRIMARY_BUDGET
    corr = lambda b, ni=False: (lambda r: float(outcome(r, b, ni) == "correct"))  # noqa: E731
    cells = per_item(R, m, qids, corr(B))
    have = [q for q in qids if need(cells[q], PRIM_KEYS)]
    full = [q for q in qids if need(cells[q], [(r, a) for r in ("S", "D") for a in ARMS])]
    cov.append(dict(model=m, split=split, expected_items=len(exp), items_any=sum(bool(c) for c in cells.values()),
                    items_primary_complete=len(have), items_all_arms=len(full),
                    continuations=sum(1 for k in R if k[0] in set(qids) and k[2] in (S, D)),
                    continuations_mid=sum(1 for k in R if k[0] in set(qids) and k[2] not in (S, D)),
                    continuations_expected=len(exp) * 2 * len(ARMS) * len(SEEDS)))
    if not have:
        prim.append(dict(test=f"O3-{m}", model=m, contrast="S_gain_minus_D_gain(correct-neutral)", measure=f"p_correct@{B}",
                         n=0, estimate=None, lo=None, hi=None, p=None, status="unavailable", runtime=RUNTIME[m]))
        return
    J = DJ(have, Q)
    lab = dict(model=m, split=split)
    pv = primary_values({q: cells[q] for q in have})
    pr = J.row(dict(lab, contrast="interaction", measure=f"p_correct@{B}"), pv)
    rows.append(pr)
    status = "available" if split == "blind" and set(exp) <= set(have) and released_block >= target else "interim"
    prim.append(dict(test=f"O3-{m}", model=m, contrast="S_gain_minus_D_gain(correct-neutral)", measure=f"p_correct@{B}",
                     n=pr["n"], estimate=pr["estimate"], lo=pr["lo"], hi=pr["hi"], p=pr["p"],
                     status=status if split == "blind" else "diagnostic", runtime=RUNTIME[m]))
    # raw probabilities per reader x arm, depth gaps, gains vs neutral / clean / irrelevant, wrong effects, at every budget
    for b in BUDGETS:
        for ni in (False, True):
            c = per_item(R, m, have, corr(b, ni))
            tag = dict(lab, budget=b, note_inclusive=ni)
            for role in ("S", "D"):
                for arm in ARMS:
                    rows.append(J.row(dict(tag, contrast=f"P({role},{arm})", measure="p_correct"),
                                      {q: c[q].get((role, arm)) for q in have}))
            for arm in ARMS:
                rows.append(J.row(dict(tag, contrast=f"gap_D-S({arm})", measure="p_correct"),
                                  {q: c[q][("D", arm)] - c[q][("S", arm)] for q in have if need(c[q], [("D", arm), ("S", arm)])}))
            for ref in ("neutral", "clean", "irrelevant"):
                for arm in ("correct", "wrong") if ref != "clean" else ("correct", "wrong", "neutral", "irrelevant"):
                    ks = [(r, a) for r in ("S", "D") for a in (arm, ref)]
                    for role in ("S", "D"):
                        rows.append(J.row(dict(tag, contrast=f"{arm}-{ref}@{role}", measure="p_correct"),
                                          {q: c[q][(role, arm)] - c[q][(role, ref)] for q in have if need(c[q], ks)}))
                    rows.append(J.row(dict(tag, contrast=f"interaction({arm}-{ref})", measure="p_correct"),
                                      {q: (c[q][("S", arm)] - c[q][("S", ref)]) - (c[q][("D", arm)] - c[q][("D", ref)])
                                       for q in have if need(c[q], ks)}))
    # behaviour of continuations (all arms, both readers)
    beh = {
        "wrong_answer_early@512": lambda r: float(r["finish"] == "stop" and r["n_gen"] <= 512 and r["verdict"] == "wrong"),
        "capped@2048": lambda r: float(r["finish"] != "stop"),
        "invalid": lambda r: float(r["finish"] == "stop" and r["verdict"] == "invalid"),
        "mentions_note_value": lambda r: float(r["uses_value"]),
        "mentions_wrong_value": lambda r: float(r["uses_wrong"]),
        "tokens_to_correct(fail=2048)": lambda r: cost(r),
        "tokens_to_correct_note_incl(fail=2048)": lambda r: cost(r, True),
        "n_gen": lambda r: float(r["n_gen"]),
    }
    for name, fn in beh.items():
        c = per_item(R, m, have, fn)
        for role in ("S", "D"):
            for arm in ARMS:
                rows.append(J.row(dict(lab, budget=CAP, contrast=f"{name}({role},{arm})", measure=name),
                                  {q: c[q].get((role, arm)) for q in have}))
        for role in ("S", "D"):   # wrong adoption / renewed derivation relative to the neutral baseline
            if name in ("mentions_wrong_value", "mentions_note_value", "wrong_answer_early@512"):
                rows.append(J.row(dict(lab, budget=CAP, contrast=f"{name}(wrong-neutral@{role})", measure=name),
                                  {q: c[q][(role, "wrong")] - c[q][(role, "neutral")] for q in have
                                   if need(c[q], [(role, "wrong"), (role, "neutral")])}))
    # 4096 on the frozen sub10
    c4 = per_item(R, m, have, lambda r: (float(r["x4096"]["finish"] == "stop" and r["x4096"]["verdict"] == "correct")
                                         if "x4096" in r else None))
    sub = [q for q in have if need(c4[q], PRIM_KEYS)]
    if sub:
        J4 = DJ(sub, Q)
        rows.append(J4.row(dict(lab, budget=EXT_CAP, contrast="interaction", measure="p_correct@4096(sub10)"), primary_values(c4)))
        for role in ("S", "D"):
            for arm in ("correct", "neutral", "clean"):
                rows.append(J4.row(dict(lab, budget=EXT_CAP, contrast=f"P({role},{arm})", measure="p_correct@4096(sub10)"),
                                   {q: c4[q].get((role, arm)) for q in sub}))
    # LODO (dataset and domain) for the primary
    for ds in sorted({Q[q]["dataset"] for q in have}):
        keep = [q for q in have if Q[q]["dataset"] != ds]
        if keep:
            rows.append(DJ(keep, Q).row(dict(lab, contrast="interaction", measure=f"p_correct@{B}", lodo=f"-{ds}"),
                                        {q: pv[q] for q in keep}))
    for dom in sorted({Q[q]["domain"] for q in have}):
        keep = [q for q in have if Q[q]["domain"] != dom]
        only = [q for q in have if Q[q]["domain"] == dom]
        if keep:
            rows.append(DJ(keep, Q).row(dict(lab, contrast="interaction", measure=f"p_correct@{B}", lodo=f"-{dom}"),
                                        {q: pv[q] for q in keep}))
        rows.append(DJ(only, Q).row(dict(lab, contrast="interaction", measure=f"p_correct@{B}", domain_only=dom),
                                    {q: pv[q] for q in only}))
    # difficulty strata fixed by lane B from independent dev questions (ceiling check)
    for dif in sorted({str(Q[q].get("difficulty")) for q in have if Q[q].get("difficulty") is not None}):
        only = [q for q in have if str(Q[q].get("difficulty")) == dif]
        rows.append(DJ(only, Q).row(dict(lab, contrast="interaction", measure=f"p_correct@{B}", difficulty=dif),
                                    {q: pv[q] for q in only}))
    # note token-length sensitivity (lane B matched notes in characters): items whose neutral and correct notes differ by
    # at most 25% in this model's tokens (from the S-reader records' n_note)
    nl = {}
    for q in have:
        a_ = R.get((q, None, S, "correct", SEEDS[0]))
        b_ = R.get((q, None, S, "neutral", SEEDS[0]))
        if a_ and b_:
            nl[q] = abs(a_["n_note"] - b_["n_note"]) <= .25 * max(1, a_["n_note"])
    keep = [q for q in have if nl.get(q)]
    rows.append(dict(lab, contrast="note_len_matched_share", measure="items", n=len(nl),
                     estimate=round(len(keep) / max(1, len(nl)), 5)))
    if keep:
        rows.append(DJ(keep, Q).row(dict(lab, contrast="interaction(note_len_matched<=25%)", measure=f"p_correct@{B}"),
                                    {q: pv[q] for q in keep}))
    # ceiling: dataset difficulty tertiles fixed from the INDEPENDENT dev items (clean arm, S and D averaged)
    dev = [q for q in Q if Q[q]["split"] == "dev" and not Q[q]["synthetic"]]
    dc = per_item(R, m, dev, corr(B), arms=("clean",))
    acc = collections.defaultdict(list)
    for q, c in dc.items():
        if need(c, [("S", "clean"), ("D", "clean")]):
            acc[Q[q]["dataset"]].append((c[("S", "clean")] + c[("D", "clean")]) / 2)
    dacc = {d: float(np.mean(v)) for d, v in acc.items() if len(v) >= 5}
    if len(dacc) >= 3:
        order = sorted(dacc, key=dacc.get)
        k = len(order)
        grp = {d: ("hard" if i < k / 3 else "medium" if i < 2 * k / 3 else "easy") for i, d in enumerate(order)}
        for g in ("hard", "medium", "easy"):
            only = [q for q in have if grp.get(Q[q]["dataset"]) == g]
            if only:
                rows.append(DJ(only, Q).row(dict(lab, contrast="interaction", measure=f"p_correct@{B}", dev_difficulty=g,
                                                 datasets=";".join(d for d in order if grp[d] == g)), {q: pv[q] for q in only}))
    # evidence matrix (model x dataset) and budget curves for the lane A report
    for ds in sorted({Q[q]["dataset"] for q in have}):
        only = [q for q in have if Q[q]["dataset"] == ds]
        r = DJ(only, Q).row(dict(test=f"O3-{m}", model=m, dataset=ds), {q: pv[q] for q in only})
        EVID.append(dict(test=r["test"], model=m, dataset=ds, n=r["n"], estimate=r["estimate"], lo=r["lo"], hi=r["hi"],
                         p=r["p"], status="secondary"))
    for b in BUDGETS:
        c = per_item(R, m, have, corr(b))
        for role in ("S", "D"):
            for arm in ARMS:
                r = J.row(dict(lab), {q: c[q].get((role, arm)) for q in have})
                BUDG.append(dict(test=f"O3-{m}", model=m, condition=f"{role}:{arm}", budget=b, estimate=r["estimate"],
                                 lo=r["lo"], hi=r["hi"]))
    # mid -> D (e.g. Ouro 3 -> 4): the same interaction with the mid depth in place of S
    for Pm in DEPTHS[m][1:-1]:
        cm = per_item(R, m, have, corr(B), readers={"S": Pm, "D": D}, arms=("correct", "neutral"))
        vm = primary_values(cm)
        if vm:
            rows.append(DJ(list(vm), Q).row(dict(lab, contrast=f"interaction(mid{Pm}->D{D})", measure=f"p_correct@{B}"), vm))
    return pv


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="blind")
    ap.add_argument("--released", type=int, default=int(os.environ.get("O3_RELEASED", "1")),
                    help="highest released blind block (status is interim until every frozen block is complete)")
    ap.add_argument("--target", type=int, default=int(os.environ.get("O3_TARGET", "4")),
                    help="frozen target block: primary is 'available' only when blocks <= target are complete")
    ap.add_argument("--ledger", default=None)
    a = ap.parse_args(argv)
    global GEN, RES
    GEN, RES = os.environ.get("O_GEN", GEN), os.environ.get("O_RES", RES)
    items = [it for it in load_items(a.ledger) if not it["synthetic"]]
    Q = {it["qid"]: it for it in items}
    rows, prim, cov, pvs = [], [], [], {}
    for m in ("tml", "dory", "ouro"):
        R = load_recs(m)
        pv = analyse(m, Q, R, a.split, rows, prim, cov, a.released, a.target)
        if pv:
            pvs[m] = pv
    # direct model differences on shared IDs
    ms = sorted(pvs)
    for i, m1 in enumerate(ms):
        for m2 in ms[i + 1:]:
            sh = sorted(set(pvs[m1]) & set(pvs[m2]))
            if sh:
                rows.append(DJ(sh, Q).row(dict(model=f"{m1}-{m2}", split=a.split, contrast="interaction_difference",
                                               measure=f"p_correct@{PRIMARY_BUDGET}"), {q: pvs[m1][q] - pvs[m2][q] for q in sh}))
    from i_boot import add_bh
    add_bh(rows)
    OUT = f"{RES}/o3"
    os.makedirs(OUT, exist_ok=True)
    sfx = "" if a.split == "blind" else f"_{a.split}"
    wcsv(f"{OUT}/o3_rows{sfx}.csv", rows)
    wcsv(f"{OUT}/coverage{sfx}.csv", cov)
    if a.split == "blind":
        os.makedirs(f"{RES}/primary_parts", exist_ok=True)
        wcsv(f"{RES}/primary_parts/c.csv", prim)
        for d, rows_ in (("evidence_parts", EVID), ("budget_parts", BUDG)):
            os.makedirs(f"{RES}/{d}", exist_ok=True)
            wcsv(f"{RES}/{d}/c.csv", rows_)
    else:
        wcsv(f"{OUT}/primary{sfx}.csv", prim)
    forest(rows, f"{OUT}/o3_forest{sfx}.pdf", a.split)
    print(json.dumps(prim, indent=1))
    print(json.dumps(cov, indent=1))


def forest(rows, path, split):
    """intervention forest: per model, the arm effects vs neutral at S and D and the interactions (p_correct@1024)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sel = [r for r in rows if r.get("budget") == PRIMARY_BUDGET and not r.get("note_inclusive") and r["estimate"] is not None
           and re.fullmatch(r"(correct|wrong)-(neutral|clean|irrelevant)@[SD]|interaction\((correct|wrong)-neutral\)", r["contrast"])]
    sel += [r for r in rows if r["contrast"] == "interaction" and r.get("measure") == f"p_correct@{PRIMARY_BUDGET}"
            and "lodo" not in r and "domain_only" not in r and "difficulty" not in r and "budget" not in r]
    if not sel:
        return
    models = [m for m in ("tml", "dory", "ouro") if any(r["model"] == m for r in sel)]
    fig, axes = plt.subplots(1, len(models), figsize=(4.2 * len(models), 0.32 * max(8, len(sel) / len(models)) + 1.2),
                             sharex=True, squeeze=False)
    for ax, m in zip(axes[0], models):
        rs = [r for r in sel if r["model"] == m]
        rs.sort(key=lambda r: (r["contrast"].startswith("interaction"), r["contrast"]))
        y = np.arange(len(rs))[::-1]
        for yi, r in zip(y, rs):
            prim = r["contrast"] == "interaction"
            col = "#1f4e79" if prim else "#4d4d4d"
            ax.errorbar(100 * r["estimate"], yi, xerr=[[100 * (r["estimate"] - r["lo"])], [100 * (r["hi"] - r["estimate"])]],
                        fmt="o", color=col, ms=6 if prim else 4, capsize=2, lw=1.2)
        ax.axvline(0, color="#999999", lw=0.8)
        ax.set_yticks(y)
        ax.set_yticklabels(["PRIMARY S gain - D gain" if r["contrast"] == "interaction" else r["contrast"] for r in rs], fontsize=7)
        ax.set_title(f"{m} (n={rs[0]['n']})", fontsize=9)
        ax.set_xlabel("pp, P(correct by 1024)", fontsize=8)
        ax.tick_params(axis="x", labelsize=7)
    fig.suptitle(f"O3 note intervention ({split}); 95% cluster-bootstrap CIs", fontsize=9)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    main()
