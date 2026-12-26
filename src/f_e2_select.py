"""Phase F §1: E2 expansion selection (frozen before any new D2 seeds or E2 follow-ups are inspected).

Pool: the seed-0 replicate (replicate == 0) of the six-dataset D2 grid (pilot outputs/phase_d/d2 + v2 outputs/phase_d_v2/d2).
A pair = (case, control) with the same model, dataset, source depth and site, different qids.
  case (primary)   : shallow continuation hit the cap, deep continuation did not   (original E2 definition)
  case (secondary) : shallow continuation hit the cap, deep outcome ignored        (selection-sensitivity cohort)
  control          : shallow continuation ended naturally with a closed reasoning block (original definition)
Rules: legacy 40 pairs/model (outputs/phase_d_v2/e2/selection_{m}.jsonl) are kept as a separate stratum; every qid used
there (either role) is excluded from the new cohorts. New cohorts use one pair per distinct case qid, distinct control
qids, no qid in two roles or two pairs (across both new cohorts). Seed 42, sampling without replacement, stratified by
dataset in proportion to the eligible case qids. No replacement draws to meet quotas: shortages are reported.
Each primary pair also gets a sensitivity control ("control_sens"): the eligible control in the same stratum closest in
(prefix reasoning tokens, remaining budget), drawn from qids still unused.
Covariates recorded per row: k, cut c = len(shallow continuation)//2, prefix reasoning tokens k + c, remaining budget
32768 - k - c, baseline repetition rep8_pre (E2 word 8-gram definition, the replayed half vs the source tail) - all
pre-intervention.

  python src/f_e2_select.py --model tml   (CPU)   -> outputs/phase_f/e2_expand/selection_{m}.jsonl + manifest
"""
import argparse
import collections
import glob
import json
import os
import random

from transformers import AutoTokenizer

from c_run import sha
from e2_stats import rep8
from force_answer import DEEP
from loops import MODELS

CAP = 32768
END = {"tml": "<|end_message|>", "dory": "</think>"}
D2_DIRS = ["outputs/phase_d/d2", "outputs/phase_d_v2/d2"]


def pool(m):
    D = DEEP[m]
    rows = {}
    for d in D2_DIRS:
        for f in sorted(glob.glob(f"{d}/{m}_cont*.jsonl")):
            for l in open(f):
                r = json.loads(l)
                if r["replicate"] != 0:
                    continue
                pk = (r["dataset"], r["qid"], r["src_passes"], r["site"], r["prefix_hash"])
                rows.setdefault(pk, {}).setdefault(r["cont_passes"], r)
    prim, sec, ctrl = [], [], []
    for pk, v in rows.items():
        if 1 not in v or D not in v:
            continue
        s, dp = dict(v[1], deep_capped=v[D]["finish"] == "length"), v[D]
        if s["finish"] == "length":
            sec.append(s)
            if dp["finish"] != "length":
                prim.append(s)
        elif END[m] in s["out"]:
            ctrl.append(s)
    return prim, sec, ctrl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--n_primary", type=int, default=80)
    ap.add_argument("--n_secondary", type=int, default=40)
    ap.add_argument("--legacy", default="outputs/phase_d_v2/e2")
    ap.add_argument("--out", default="outputs/phase_f/e2_expand")
    a = ap.parse_args()
    m = a.model
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    enc = lambda s: tok(s, add_special_tokens=False)["input_ids"]
    legacy = [json.loads(l) for l in open(f"{a.legacy}/selection_{m}.jsonl")]
    used = {(r["dataset"], r["qid"]) for r in legacy}
    prim, sec, ctrl = pool(m)
    rng = random.Random(42)
    srt = lambda v: sorted(v, key=lambda r: (r["dataset"], r["qid"], r["src_passes"], r["site"]))
    prim, sec, ctrl = srt(prim), srt(sec), srt(ctrl)
    cov_cache = {}

    def cov(r):
        key = (r["dataset"], r["qid"], r["src_passes"], r["site"], r["prefix_hash"])
        if key not in cov_cache:
            ids = enc(r["out"])
            c = len(ids) // 2
            # baseline repetition of the replayed half; the source tail is not stored in D2 rows -> within-half measure
            cov_cache[key] = dict(cut=c, n_prefix_reason=r["k"] + c, remaining=CAP - r["k"] - c,
                                  rep8_pre=round(rep8("", tok.decode(ids[:c])), 4))
        return cov_cache[key]

    ctrl_by = collections.defaultdict(list)
    for r in ctrl:
        ctrl_by[(r["dataset"], r["src_passes"], r["site"])].append(r)
    sel, report = [], {}

    def draw(cases, n, cohort, sens):
        by = collections.defaultdict(dict)  # dataset -> qid -> candidate sites (one pair per distinct case qid)
        for r in cases:
            if (r["dataset"], r["qid"]) not in used:
                by[r["dataset"]].setdefault(r["qid"], []).append(r)
        tot = sum(len(v) for v in by.values())
        quota = {ds: max(1, round(n * len(v) / tot)) for ds, v in by.items()} if tot else {}
        while sum(quota.values()) > n:  # rounding can overshoot: trim the largest stratum
            quota[max(quota, key=quota.get)] -= 1
        got = collections.Counter()
        for ds in sorted(by):
            qids = sorted(by[ds])
            rng.shuffle(qids)
            for q in qids:
                if got[ds] >= quota[ds]:
                    break
                if (ds, q) in used:
                    continue
                cands = by[ds][q][:]
                rng.shuffle(cands)
                for r in cands:  # first site of this qid that has an unused matched control
                    st = (r["dataset"], r["src_passes"], r["site"])
                    pl = [x for x in ctrl_by[st] if (x["dataset"], x["qid"]) not in used and x["qid"] != q]
                    if not pl:
                        continue
                    c = pl[rng.randrange(len(pl))]
                    used.update({(ds, q), (ds, c["qid"])})
                    pair = sha(["f_e2", cohort, r["qid"], r["site"], r["src_passes"]])
                    roles = [("trunc", r), ("control", c)]
                    if sens:
                        cr = cov(r)
                        pl2 = [x for x in ctrl_by[st] if (x["dataset"], x["qid"]) not in used]
                        if pl2:
                            cs = min(pl2, key=lambda x: (abs(cov(x)["n_prefix_reason"] - cr["n_prefix_reason"])
                                                         + abs(cov(x)["remaining"] - cr["remaining"]), x["qid"]))
                            used.add((ds, cs["qid"]))
                            roles.append(("control_sens", cs))
                    for role, x in roles:
                        sel.append(dict(role=role, cohort=cohort, pair=pair, model=m, dataset=x["dataset"], qid=x["qid"],
                                        src_passes=x["src_passes"], site=x["site"], k=x["k"], replicate=x["replicate"],
                                        gold=x["gold"], orig_n_cont=x["n_cont"], orig_out=x["out"],
                                        orig_prefix_hash=x["prefix_hash"], orig_deep_capped=x["deep_capped"], **cov(x)))
                    got[ds] += 1
                    break
        report[cohort] = dict(eligible_case_rows=len(cases), eligible_case_qids=tot, quota=quota, selected=dict(got),
                              shortfall=n - sum(got.values()))

    draw(prim, a.n_primary, "primary", True)
    draw(sec, a.n_secondary, "secondary", False)
    os.makedirs(a.out, exist_ok=True)
    path = f"{a.out}/selection_{m}.jsonl"
    assert not os.path.exists(path), f"{path} is frozen; refusing to overwrite"
    with open(path, "w") as fh:
        for s in sel:
            fh.write(json.dumps(s, ensure_ascii=False) + "\n")
    roles = collections.Counter((s["cohort"], s["role"]) for s in sel)
    man = dict(model=m, pool_rows=dict(primary_cases=len(prim), secondary_cases=len(sec), controls=len(ctrl)),
               legacy_pairs=len({r["pair"] for r in legacy}), legacy_qids=len({(r["dataset"], r["qid"]) for r in legacy}),
               cohorts=report, roles={f"{c}/{r}": n for (c, r), n in roles.items()},
               distinct_qids=len({(s["dataset"], s["qid"]) for s in sel}), rows=len(sel), selection_sha=sha(open(path).read()))
    json.dump(man, open(f"{a.out}/selection_{m}.manifest.json", "w"), indent=1)
    print(json.dumps(man))


if __name__ == "__main__":
    main()
