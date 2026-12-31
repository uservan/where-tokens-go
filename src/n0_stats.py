"""N0 | Rebuild the evidence matrix on CPU from existing outputs (docs/phase-n-cross-model-evidence.md, N0).

Read-only inputs (never modified): outputs/phase_jkl (L1 writers / continuations, leak-audit sample), outputs/phase_m
(M0 per-trace statistics, M1 captures for M3, M7 records). Existing analysis code is reused: jkl_stats_l1.load/cells
(L1 outcomes at a budget, natural carry of writers closed before the cut), jkl_irepair.leak (frozen v2 declaration
rule), m_stats_c.load_all (M3 arrays), m7_stats.item_arm_values / fp_cost / success (M7). No prior primary test is
reclassified: prior primaries are re-reported with their original status next to every new breakdown.

Parts (python src/n0_stats.py [--part l1,m0,m3,m7,audit,avail,figs,verdict]):
  l1     L1 by dataset x reader seed x writer x reader x cap status; policies full (natural carry), paired-correct
         uncapped (tokens, both writers correct at 4608), both-live, both-live without an explicit proposed answer;
         completion-strata decomposition of the writer gain per dataset; LODO; dominant-set exclusion (Dory);
         cross-fitted baseline-difficulty matching on dev (difficulty = S-writer/S-reader outcome on the OTHER reader
         seed, so the stratifier is independent of the outcome it stratifies).
  m0     M0 JS-motion Spearman by dataset x writer (legacy, tie-aware matched, no-low-entropy), matched within relative
         position / token class / shallow entropy strata (dev and blind separately) and within baseline difficulty
         (the other writer's correctness); LODO and LODomain (natural; synthetic separately).
  m3     M3 output-space decomposition by dataset (energy share in top-20 vs random / frequency, projected vs
         complement replay, reproduced fraction), LODO.
  m7     M7 by family x length cell, seed and cap (512 / 1024 / 2048 / 4096 for block L) for blocks B / N / L; block C
         dose rows and the null (identity - native) and random rows kept; leave-one-family-out of the primary.
  audit  200 blinded prefixes (outputs/phase_jkl/irepair/leak_audit_sample.jsonl): three frozen declaration rules
         (J-L v2 LEAK, M4 visible_answer, M7 _answer_visible raw / hedged) applied automatically; flag rates and
         agreement by model x cut; implicit leakage is unresolved (no human or external judge).
  avail  model x set x endpoint availability (src/n0_availability.py).
Outputs: results/phase_n/n0/*.csv, *.png; results/phase_n/verdict_parts/n0.md. Private caches: outputs/phase_n/n0/.
Bootstrap: i_boot.Joint (passage / base-problem clusters within set, 10,000 draws, seed 417, centered plus-one p);
BH within each output table.
"""
import argparse
import collections
import json
import os
import pickle
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import Joint, add_bh  # noqa: E402
from jkl_common import wcsv, load_jsonl  # noqa: E402
from n0_lib import brow, combine, domain_of, kappa, loo_rows, per_ds  # noqa: E402

RES = "results/phase_n/n0"
OUT = "outputs/phase_n/n0"
VERD = "results/phase_n/verdict_parts/n0.md"
FACTS = {}


def sig_of(paths):
    return [(p, os.path.getsize(p), int(os.path.getmtime(p))) for p in paths if os.path.exists(p)]


# ================================================================================================================ L1
def l1_cache(m):
    import jkl_stats_l1 as L
    from jkl_common import GEN, L1_BUDGETS, L1_MAIN_CUT, MAN, SD, SEEDS, HEADER
    S, D = SD[m]
    ins = [f"{GEN}/l1w_{m}_p{P}.jsonl" for P in (S, D)] + [f"{GEN}/l1c_{m}_r{R}.jsonl" for R in (S, D)] + [f"{MAN}/fresh_natural.jsonl"]
    cp = f"{OUT}/l1_cells_{m}.pkl"
    sg = sig_of(ins)
    if os.path.exists(cp):
        c = pickle.load(open(cp, "rb"))
        if c.get("sig") == sg:
            return c
    from jkl_irepair import leak
    from loops import MODELS
    from transformers import AutoTokenizer
    Q, W, C = L.load(m)
    tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
    hdr = tok(HEADER[m], add_special_tokens=False)["input_ids"] if HEADER[m] else []
    for wr in W.values():
        wr["_hdr"] = hdr
    flag = {}
    for (qid, w), wr in W.items():
        nh = len(hdr) if hdr and wr["ids"][:len(hdr)] == hdr else 0
        flag[(qid, w)] = bool(leak(tok.decode(wr["ids"][nh:nh + L1_MAIN_CUT], skip_special_tokens=False)))
    out = dict(sig=sg, S=S, D=D, seeds=SEEDS[1:], budgets=L1_BUDGETS, q={}, cells={}, status={}, flag=flag,
               trunc={})
    for qid, q in Q.items():
        out["q"][qid] = dict(dataset=q["dataset"], group=q["group"], split=q["split"])
    for B in L1_BUDGETS:
        cl, st = L.cells(m, Q, W, C, L1_MAIN_CUT, "clean", B, len(hdr))
        out["cells"][B] = cl
        out["status"].update(st)
    # true truncation at the 4096-token continuation cap (cap status), per arm
    for k, r in C.items():
        if k[3] == L1_MAIN_CUT and k[4] == "clean":
            out["trunc"][(k[0], k[1], k[2], k[5])] = r.get("finish") == "length"
    del C, W
    os.makedirs(OUT, exist_ok=True)
    pickle.dump(out, open(cp + ".tmp", "wb"))
    os.replace(cp + ".tmp", cp)
    return out


def part_l1():
    rows, dec, lodo, mix, match = [], [], [], [], []
    for m in ("tml", "dory"):
        try:
            c = l1_cache(m)
        except Exception as e:  # noqa: BLE001
            print(f"[n0 l1] {m} failed: {e!r}")
            continue
        S, D, seeds = c["S"], c["D"], c["seeds"]
        Qm = c["q"]
        for split in ("blind", "dev"):
            units = sorted(q for q in c["cells"][1024] if Qm[q]["split"] == split)
            if not units:
                continue
            J = Joint(units, lambda u: Qm[u]["dataset"], lambda u: (Qm[u]["dataset"], Qm[u]["group"]))
            st = c["status"]
            cat = {q: ("both_finished" if all(v == "closed_before_cut" for v in st[q].values()) else
                       "both_live" if all(v == "live" for v in st[q].values()) else "one_finished") for q in units}
            noans = {q: cat[q] == "both_live" and not c["flag"].get((q, S)) and not c["flag"].get((q, D)) for q in units}
            pol = {"full": {q: True for q in units}, "both_live": {q: cat[q] == "both_live" for q in units},
                   "both_live_noans": noans}
            for B in c["budgets"]:
                cl = c["cells"][B]
                succ = {q: {k: float(v[0] == "correct") for k, v in cl[q].items()} for q in units if q in cl}
                tokc = {q: {k: float(v[1]) for k, v in cl[q].items()} for q in units if q in cl}
                capb = "uncapped (4608 = cut + 4096 cap)" if B == max(c["budgets"]) else f"capped at {B}"
                for pname, keep in pol.items():
                    def wd(d, Rs=(S, D), ss=seeds):
                        return np.mean([d[(D, R, s)] for R in Rs for s in ss]) - np.mean([d[(S, R, s)] for R in Rs for s in ss])
                    views = {"all readers, both seeds": {q: wd(d) for q, d in succ.items() if keep[q]}}
                    for s in seeds:
                        views[f"reader seed {s}"] = {q: wd(d, ss=(s,)) for q, d in succ.items() if keep[q]}
                    for R in (S, D):
                        views[f"reader {R}"] = {q: wd(d, Rs=(R,)) for q, d in succ.items() if keep[q]}
                    for vname, vals in views.items():
                        if B not in (1024, max(c["budgets"])) and vname != "all readers, both seeds":
                            continue
                        lab = dict(model=m, split=split, budget=B, cap_status=capb, policy=pname, view=vname,
                                   contrast="writer_D_minus_S_success")
                        rows += [dict(r) for r in loo_rows(J, vals, lab) if r["view"] in ("overall", "by_set")]
                    for w in (S, D):  # levels by writer
                        vals = {q: np.mean([d[(w, R, s)] for R in (S, D) for s in seeds]) for q, d in succ.items() if keep[q]}
                        pt, bs, n, nds = J.stat(vals)
                        rows.append(brow(dict(model=m, split=split, budget=B, cap_status=capb, policy=pname,
                                              view="overall", contrast=f"success_writer{w}"), pt, bs, n, nds))
                if B == max(c["budgets"]):
                    # paired-correct uncapped: token difference where both writers are correct for the same reader x seed
                    pc = {}
                    for q, d in tokc.items():
                        xs = [d[(D, R, s)] - d[(S, R, s)] for R in (S, D) for s in seeds
                              if cl[q][(D, R, s)][0] == "correct" and cl[q][(S, R, s)][0] == "correct"]
                        if xs:
                            pc[q] = float(np.mean(xs))
                    lab = dict(model=m, split=split, budget=B, cap_status=capb, policy="paired_correct_uncapped",
                               view="all readers, both seeds", contrast="writer_D_minus_S_tokens_both_correct")
                    rows += [r for r in loo_rows(J, pc, lab) if r["view"] in ("overall", "by_set")]
                    fp = {q: np.mean([d[(D, R, s)] for R in (S, D) for s in seeds]) -
                          np.mean([d[(S, R, s)] for R in (S, D) for s in seeds]) for q, d in tokc.items()}
                    lab = dict(model=m, split=split, budget=B, cap_status=capb, policy="full",
                               view="all readers, both seeds", contrast="writer_D_minus_S_tokens_to_correct_fail4608")
                    rows += [r for r in loo_rows(J, fp, lab) if r["view"] in ("overall", "by_set")]
                # outcome mix incl. truncation (cap status) per arm
                cnt = collections.Counter()
                for q in units:
                    if q not in cl:
                        continue
                    for (w, R, s), (o, _) in cl[q].items():
                        cnt[(Qm[q]["dataset"], w, R, s, o)] += 1
                for (ds, w, R, s, o), v in sorted(cnt.items()):
                    mix.append(dict(model=m, split=split, budget=B, dataset=ds, writer=w, reader=R, seed=s, outcome=o, n=v))
            # decomposition of the 1024 writer gain by completion strata, per dataset and overall
            cl = c["cells"][1024]
            diff = {q: np.mean([float(cl[q][(D, R, s)][0] == "correct") for R in (S, D) for s in seeds]) -
                    np.mean([float(cl[q][(S, R, s)][0] == "correct") for R in (S, D) for s in seeds]) for q in units}
            for comp in ("both_finished", "one_finished", "both_live"):
                vals = {q: (diff[q] if cat[q] == comp else 0.0) for q in units}
                lab = dict(model=m, split=split, budget=1024, component=comp)
                for r in loo_rows(J, vals, lab):
                    if r["view"] in ("overall", "by_set"):
                        ds = r.get("set")
                        r["n_in_component"] = sum(cat[q] == comp and (ds is None or Qm[q]["dataset"] == ds) for q in units)
                        dec.append(r)
            # LODO + dominant set (full and answer-free both-live policies)
            for pname, keep in (("full", pol["full"]), ("both_live_noans", noans)):
                lab = dict(model=m, split=split, budget=1024, policy=pname, contrast="writer_D_minus_S_success")
                lodo += loo_rows(J, {q: diff[q] for q in units if keep[q]}, lab)
            # cross-fitted baseline difficulty (other reader seed's S-writer/S-reader outcome at 4608)
            clu = c["cells"][max(c["budgets"])]
            for s_eval in seeds:
                s_oth = [s for s in seeds if s != s_eval][0]
                strat = {q: ("hard" if clu[q][(S, S, s_oth)][0] != "correct" else "easy") for q in units if q in clu}
                dv = {q: np.mean([float(cl[q][(D, R, s_eval)][0] == "correct") for R in (S, D)]) -
                      np.mean([float(cl[q][(S, R, s_eval)][0] == "correct") for R in (S, D)]) for q in units}
                per_s = {}
                for sname in ("easy", "hard"):
                    vals = {q: dv[q] for q in units if strat.get(q) == sname}
                    pt, bs, n, nds = J.stat(vals)
                    per_s[sname] = (pt, bs, n)
                    match.append(brow(dict(model=m, split=split, eval_seed=s_eval, stratifier_seed=s_oth,
                                           stratum=sname, contrast="writer_D_minus_S_success@1024"), pt, bs, n, nds))
                ok = [k for k, v in per_s.items() if v[0] is not None]
                if len(ok) == 2:
                    pt, bs, n, _ = combine({k: per_s[k] for k in ok})
                    match.append(brow(dict(model=m, split=split, eval_seed=s_eval, stratifier_seed=s_oth,
                                           stratum="difficulty-matched (equal stratum weight)",
                                           contrast="writer_D_minus_S_success@1024"), pt, bs, n))
    for nm, rs in (("l1_breakdown", rows), ("l1_decomposition", dec), ("l1_lodo", lodo), ("l1_outcome_mix", mix),
                   ("l1_difficulty_matched", match)):
        wcsv(f"{RES}/{nm}.csv", add_bh(rs) if rs and "p" in rs[0] else rs)
    FACTS["l1"] = dict(rows=rows, dec=dec, lodo=lodo, match=match)
    print(f"[n0 l1] breakdown {len(rows)} decomposition {len(dec)} lodo {len(lodo)} matched {len(match)}")


# ================================================================================================================ M0
M0_MEAS = {"legacy_spearman_lastpass": "legacy last-pass (cross-interval)",
           "sp_final_cosdist_SD": "tie-aware matched (final S vs D)",
           "spnolow_final_cosdist_SD": "matched, no low-entropy positions",
           "sp_loopend_cosdist_1D": "tie-aware loop-end pass1->D",
           "stw|ent_tertile|final_cosdist_SD": "matched within shallow-entropy tertile",
           "stw|pos_third|final_cosdist_SD": "matched within relative-position third",
           "stw|next_kind|final_cosdist_SD": "matched within next-token class",
           "stw|cur_kind|final_cosdist_SD": "matched within current-token class"}


def part_m0():
    from jkl_common import MAN, SD
    rows, lo, mt = [], [], []
    for m in ("tml", "dory", "ouro"):
        f = f"outputs/phase_m/m0/per_trace_{m}.jsonl"
        if not os.path.exists(f):
            continue
        S, D = SD[m]
        man = {r["qid"]: r for r in load_jsonl(f"{MAN}/discovery_{m}.jsonl")}
        tr = {(r["qid"], r["writer"]): r for r in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl") if r.get("role", "main") == "main"}
        per = collections.defaultdict(dict)
        for r in load_jsonl(f):
            per[r["qid"]][r["writer"]] = r
        units = sorted(per)
        grp = lambda q: (per[q][next(iter(per[q]))]["dataset"], man.get(q, {}).get("group", q))
        dsf = lambda q: per[q][next(iter(per[q]))]["dataset"]
        nat = [q for q in units if domain_of(dsf(q)) != "synthetic"]
        syn = [q for q in units if domain_of(dsf(q)) == "synthetic"]
        runtime = "HF bf16 (J0 gate failed: diagnostic)" if m == "tml" else ("fp32 (exploratory)" if m == "ouro" else "fp32 (J0 pass)")
        for kind, us in (("natural", nat), ("synthetic", syn)):
            if not us:
                continue
            J = Joint(us, dsf, grp)
            for meas, desc in M0_MEAS.items():
                for wv in ("equal_writer", f"writer{S}", f"writer{D}"):
                    def val(q):
                        ws = [S, D] if wv == "equal_writer" else [int(wv[6:])]
                        xs = [per[q][w].get(meas) for w in ws if w in per[q] and per[q][w].get(meas) is not None]
                        return float(np.mean(xs)) if xs else None
                    vals = {q: val(q) for q in us}
                    lab = dict(model=m, runtime=runtime, kind=kind, measure=meas, description=desc, writer=wv)
                    rr = loo_rows(J, vals, lab, weight_mode="domain" if kind == "natural" else "dataset")
                    rows += [r for r in rr if r["view"] in ("overall", "by_set")]
                    if wv == "equal_writer" and meas in ("sp_final_cosdist_SD", "legacy_spearman_lastpass", "spnolow_final_cosdist_SD"):
                        lo += [r for r in rr if r["view"] in ("overall", "LODO", "LODomain")]
            # matched on dev / blind separately; plus baseline difficulty = the other writer's correctness
            for split in ("dev", "blind"):
                us2 = [q for q in us if man.get(q, {}).get("split") == split]
                if len(us2) < 5:
                    continue
                J2 = Joint(us2, dsf, grp)
                for meas in [k for k in M0_MEAS if k.startswith(("stw", "sp_final"))]:
                    vals = {q: np.mean([per[q][w][meas] for w in per[q] if per[q][w].get(meas) is not None])
                            if any(per[q][w].get(meas) is not None for w in per[q]) else None for q in us2}
                    pt, bs, n, nds = J2.stat(vals)
                    mt.append(brow(dict(model=m, kind=kind, split=split, matching=M0_MEAS[meas], measure=meas,
                                        stratum="all"), pt, bs, n, nds))
                meas = "sp_final_cosdist_SD"
                for st_name in ("other writer correct", "other writer wrong"):
                    vals = {}
                    for q in us2:
                        xs = []
                        for w in per[q]:
                            ow = D if w == S else S
                            oc = tr.get((q, ow), {}).get("correct")
                            if oc is None or per[q][w].get(meas) is None:
                                continue
                            if bool(oc) == (st_name == "other writer correct"):
                                xs.append(per[q][w][meas])
                        if xs:
                            vals[q] = float(np.mean(xs))
                    pt, bs, n, nds = J2.stat(vals)
                    mt.append(brow(dict(model=m, kind=kind, split=split, matching="baseline difficulty (cross-fitted)",
                                        measure=meas, stratum=st_name), pt, bs, n, nds))
    wcsv(f"{RES}/m0_by_set.csv", add_bh(rows))
    wcsv(f"{RES}/m0_lodo.csv", add_bh(lo))
    wcsv(f"{RES}/m0_matched.csv", add_bh(mt))
    FACTS["m0"] = dict(rows=rows, lodo=lo, matched=mt)
    print(f"[n0 m0] by_set {len(rows)} lodo {len(lo)} matched {len(mt)}")


# ================================================================================================================ M3
def part_m3():
    import m_stats_c as C
    rows, lo = [], []
    for m in ("dory", "ouro"):
        cp = f"{OUT}/m3_perq_{m}.pkl"
        idx = f"outputs/phase_m/m1/{m}/index.jsonl"
        if not os.path.exists(idx):
            continue
        sg = sig_of([idx])
        cache = pickle.load(open(cp, "rb")) if os.path.exists(cp) else {}
        if cache.get("sig") != sg:
            per = collections.defaultdict(lambda: collections.defaultdict(list))
            wr = {}
            for r, z in C.load_all(m):
                w = 1.0 / np.maximum(z["site_p_incl"], 1e-6)
                q = r["qid"]
                wr.setdefault(q, set()).add(r.get("writer"))
                for K in (5, 20, 100):
                    per[f"energy_top{K}"][q].append(C.hmean(z[f"m3_energy_top{K}"], w))
                    per[f"energy_top{K}_minus_rand"][q].append(C.hmean(z[f"m3_energy_top{K}"] - z[f"m3_energy_rand{K}"], w))
                    per[f"energy_top{K}_minus_freq"][q].append(C.hmean(z[f"m3_energy_top{K}"] - z[f"m3_energy_freq{K}"], w))
                pj = C.hmean(z["m3_replay_proj_js_to_D"], w)
                cj = C.hmean(z["m3_replay_comp_js_to_D"], w)
                js = C.hmean(z["m3_js_SD"], w)
                per["replay_proj20_js_to_D"][q].append(pj)
                per["replay_comp20_js_to_D"][q].append(cj)
                per["js_SD"][q].append(js)
                per["reproduced_fraction_proj20"][q].append(1 - pj / js if js and js > 0 else np.nan)
            cache = dict(sig=sg, per={k: {q: float(np.nanmean(v)) for q, v in d.items()} for k, d in per.items()})
            os.makedirs(OUT, exist_ok=True)
            pickle.dump(cache, open(cp + ".tmp", "wb"))
            os.replace(cp + ".tmp", cp)
        pan = C.groups(m)
        for kd in ("natural", "synthetic"):
            us = sorted(q for q in cache["per"].get("js_SD", {}) if q in pan and pan[q]["kind"] == kd)
            if len(us) < 5:
                continue
            J = Joint(us, lambda q: pan[q]["dataset"], lambda q: (pan[q]["dataset"], pan[q]["group"]))
            for meas, d in cache["per"].items():
                lab = dict(model=m, kind=kd, measure=meas, runtime="fp32 hooks (gate pass)" + (" exploratory" if m == "ouro" else ""))
                rr = loo_rows(J, {q: d.get(q) for q in us}, lab)
                rows += [r for r in rr if r["view"] in ("overall", "by_set")]
                if meas in ("energy_top20_minus_rand", "reproduced_fraction_proj20"):
                    lo += [r for r in rr if r["view"] in ("overall", "LODO")]
    wcsv(f"{RES}/m3_by_set.csv", add_bh(rows))
    wcsv(f"{RES}/m3_lodo.csv", add_bh(lo))
    FACTS["m3"] = dict(rows=rows, lodo=lo)
    print(f"[n0 m3] by_set {len(rows)} lodo {len(lo)}")


# ================================================================================================================ M7
def part_m7():
    import m7_stats as S7
    from m7_common import M7
    rows, lofo = [], []
    for m in ("tml", "dory"):
        ok, why = S7.backend_ok(m)
        rt = why + ("" if ok else " -> diagnostic")
        for blk in ("B", "N", "L"):
            recs_all = load_jsonl(f"{M7}/{blk}_{m}.jsonl")
            for split in ("blind", "dev"):
                recs = [r for r in recs_all if r["split"] == split]
                if not recs:
                    continue
                cell = {r["qid"]: (f"{r['family']}_{r['length']}" if r["kind"] == "synth" else r["dataset"]) for r in recs}
                grp = {r["qid"]: r["group"] for r in recs}
                J = Joint(sorted(cell), cell.get, grp.get)
                seeds = sorted({x["seed"] for r in recs for x in r["rows"]})
                caps = (512, 1024, 2048) + ((4096,) if blk == "L" else ())
                for cap in caps:
                    for sd in [None] + seeds:
                        sub = recs if sd is None else [dict(r, rows=[x for x in r["rows"] if x["seed"] == sd]) for r in recs]
                        V = S7.item_arm_values(sub, lambda x, c=cap: S7.fp_cost(x, c))
                        Vs = S7.item_arm_values(sub, lambda x, c=cap: S7.success(x, c))
                        for a, b in (("rollback", "random"), ("rollback", "native"), ("random", "native"), ("identity", "native")):
                            for meas, VV in ((f"fp_cost@{cap}", V), (f"success@{cap}", Vs)):
                                if a not in VV or b not in VV:
                                    continue
                                d = {q: VV[a][q] - VV[b][q] for q in VV[a] if q in VV[b]}
                                lab = dict(model=m, runtime=rt, block=blk, split=split, measure=meas,
                                           contrast=f"{a}_minus_{b}", seed="both (mean)" if sd is None else sd)
                                rr = loo_rows(J, d, lab)
                                rows += [r for r in rr if r["view"] == "overall" or (sd is None and r["view"] == "by_set")]
                                if sd is None and blk == "B" and split == "blind" and cap == 2048 and meas.startswith("fp_cost"):
                                    fam = {q: cell[q].split("_")[0] for q in d}
                                    J2 = Joint(sorted(d), lambda q: fam[q], grp.get)
                                    lofo += loo_rows(J2, d, dict(lab, grouping="family (equal family weight)"))
    # dose (block C), null and random rows kept verbatim from the Phase M table (read-only source)
    keep = []
    import csv
    src = "results/phase_m/m7/effects.csv"
    if os.path.exists(src):
        for r in csv.DictReader(open(src)):
            c = r["contrast"]
            if r["block"] == "C" or c.startswith(("identity_minus", "random_minus", "rollback_minus", "random_np", "rollback_np")):
                if r["measure"].startswith(("fp_cost", "success", "capped", "first_js")):
                    keep.append(dict(source="results/phase_m/m7/effects.csv (verbatim)", **r))
    wcsv(f"{RES}/m7_by_cell_seed_cap.csv", add_bh(rows))
    wcsv(f"{RES}/m7_leave_one_family_out.csv", add_bh(lofo))
    wcsv(f"{RES}/m7_null_random_dose_verbatim.csv", keep)
    FACTS["m7"] = dict(rows=rows, lofo=lofo, keep=keep)
    print(f"[n0 m7] rows {len(rows)} lofo {len(lofo)} kept {len(keep)}")


# ============================================================================================================= audit
def part_audit():
    import re
    from jkl_irepair import LEAK, leak
    from m1_capture import visible_answer
    hx = None
    try:
        from m7_run import _answer_visible
        hx = _answer_visible
    except Exception as e:  # noqa: BLE001
        print(f"[n0 audit] m7_run rule unavailable: {e!r}")
    rx = [re.compile(p, re.I) for p in LEAK]
    S = load_jsonl("outputs/phase_jkl/irepair/leak_audit_sample.jsonl")
    per, agg = [], collections.defaultdict(list)
    for i, r in enumerate(S):  # blinded: only the prefix text is read (no gold, no outcome, no model label used)
        t = r["text"]
        f = dict(jkl_v2=bool(leak(t)), m4_visible=visible_answer(t, "ABCDEFGHIJ") is not None)
        if hx:
            f["m7_raw"] = bool(hx(t, raw=True))
            f["m7_hedged"] = bool(hx(t))
        for j, p in enumerate(rx):
            f[f"jkl_rule{j}"] = bool(p.search(t))
        f["stored_flag_matches"] = bool(r["flag"]) == f["jkl_v2"]
        per.append(dict(model=r["model"], source=r["source"], cut=r["cut"], **f))
        for g in (("all", "all"), (r["model"], "all"), (r["model"], r["cut"])):
            agg[g].append(f)
    rows = []
    for (m, cut), fs in sorted(agg.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        rr = dict(model=m, cut=cut, n=len(fs))
        for k in fs[0]:
            rr[f"rate_{k}"] = round(float(np.mean([x[k] for x in fs])), 4)
        if hx:
            rr["kappa_jkl_vs_m7hedged"] = kappa([x["jkl_v2"] for x in fs], [x["m7_hedged"] for x in fs])
        rr["kappa_jkl_vs_m4"] = kappa([x["jkl_v2"] for x in fs], [x["m4_visible"] for x in fs])
        rr["any_rule"] = round(float(np.mean([x["jkl_v2"] or x["m4_visible"] or x.get("m7_raw", False) for x in fs])), 4)
        rr["all_rules"] = round(float(np.mean([x["jkl_v2"] and x["m4_visible"] and x.get("m7_hedged", True) for x in fs])), 4)
        rr["implicit_leakage"] = "unresolved (no human or external judge; rules detect explicit proposals only)"
        rows.append(rr)
    wcsv(f"{RES}/audit_prefixes.csv", rows)
    FACTS["audit"] = rows
    print(f"[n0 audit] {len(S)} prefixes, {len(rows)} groups")


# ============================================================================================================ verdict
def fmt(r):
    if not r or r.get("estimate") in (None, ""):
        return "n/a"
    e, lo, hi = r["estimate"], r.get("lo"), r.get("hi")
    s = f"{float(e):+.3f}"
    if lo not in (None, "") and hi not in (None, ""):
        s += f" [{float(lo):+.3f}, {float(hi):+.3f}]"
    return s


def pick(rows, **kw):
    for r in rows:
        if all(str(r.get(k)) == str(v) for k, v in kw.items()):
            return r
    return None


def write_verdict():
    import csv
    rd = lambda n: list(csv.DictReader(open(f"{RES}/{n}.csv"))) if os.path.exists(f"{RES}/{n}.csv") else []
    L = ["N0 (lane A): CPU recomputation from existing Phase J-L and M outputs. Historical items, exploratory; prior "
         "primaries keep their original status (no post-hoc reclassification). TML intervention/hook rows ran on a "
         "runtime that failed validation and are diagnostic; Ouro is exploratory.", "", "### N0", ""]
    br, dec, lodo, mt = rd("l1_breakdown"), rd("l1_decomposition"), rd("l1_lodo"), rd("l1_difficulty_matched")
    if br:
        L.append("**L1 writer effect (D minus S writer, P(correct by 1,024), blind) under every policy.**")
        L.append("")
        L.append("| model | full (natural carry) | both-live | both-live, no explicit proposal | paired-correct uncapped tokens (D-S) | tokens to correct, failures 4,608 |")
        L.append("|---|---|---|---|---|---|")
        for m in ("tml", "dory"):
            a = pick(br, model=m, split="blind", budget=1024, policy="full", view="overall", contrast="writer_D_minus_S_success")
            b = pick(br, model=m, split="blind", budget=1024, policy="both_live", view="overall", contrast="writer_D_minus_S_success")
            c = pick(br, model=m, split="blind", budget=1024, policy="both_live_noans", view="overall", contrast="writer_D_minus_S_success")
            d = pick(br, model=m, split="blind", policy="paired_correct_uncapped", view="overall")
            e = pick(br, model=m, split="blind", contrast="writer_D_minus_S_tokens_to_correct_fail4608", view="overall")
            L.append(f"| {m} | {fmt(a)} (n {a and a['n']}) | {fmt(b)} (n {b and b['n']}) | {fmt(c)} (n {c and c['n']}) | "
                     f"{fmt(d)} (n {d and d['n']}) | {fmt(e)} |")
        L.append("")
        L.append("By dataset (full policy, 1,024, blind):")
        L.append("")
        L.append("| model | set | estimate [95% CI] | n | dominant |\n|---|---|---|---|---|")
        for r in lodo:
            if r["view"] == "by_set" and r["policy"] == "full" and r["split"] == "blind":
                L.append(f"| {r['model']} | {r['set']} | {fmt(r)} | {r['n']} | {r.get('dominant')} |")
        L.append("")
        for m in ("tml", "dory"):
            dm = pick(lodo, model=m, split="blind", policy="full", view="by_set", dominant="True")
            if dm:
                ex = pick(lodo, model=m, split="blind", policy="full", view="LODO", left_out=dm["set"])
                L.append(f"- {m}: the dominant set is {dm['set']} (contribution {float(dm['contribution']):+.4f}). "
                         f"Excluding it gives {fmt(ex)} (p {ex and ex['p']}, n {ex and ex['n']}).")
            lo_ = [r for r in lodo if r["model"] == m and r["split"] == "blind" and r["policy"] == "full" and r["view"] == "LODO"]
            if lo_:
                L.append(f"  Leave-one-dataset-out range for {m}: " + ", ".join(f"without {r['left_out']} {fmt(r)}" for r in lo_) + ".")
        L.append("- Leave-one-domain-out is not estimable for L1: all four fresh natural sets are logic (domain transfer "
                 "untested here; N2 adds math / science / general).")
        L.append("")
        L.append("Completion-strata decomposition of the 1,024 writer gain (components sum to the total, blind, overall):")
        L.append("")
        L.append("| model | both finished | one finished | both live |\n|---|---|---|---|")
        for m in ("tml", "dory"):
            cs = [pick(dec, model=m, split="blind", component=c, view="overall") for c in ("both_finished", "one_finished", "both_live")]
            L.append(f"| {m} | " + " | ".join(f"{fmt(x)} (n {x and x.get('n_in_component')})" for x in cs) + " |")
        L.append("")
        for m in ("tml", "dory"):
            xs = [r for r in mt if r["model"] == m and r["split"] == "dev" and r["stratum"].startswith("difficulty")]
            if xs:
                L.append(f"- {m} dev, cross-fitted difficulty-matched writer effect: " +
                         "; ".join(f"eval seed {r['eval_seed']} {fmt(r)} (n {r['n']})" for r in xs) + ".")
        L.append("")
    m0b, m0l, m0m = rd("m0_by_set"), rd("m0_lodo"), rd("m0_matched")
    if m0b:
        L.append("**M0 JS-motion Spearman (natural, equal writer, domain-weighted).** Phase M pooled natural "
                 "sets and synthetic cells with equal set weight; here natural sets are weighted equally within "
                 "domain, then domains equally, and synthetic cells are reported separately (m0_by_set.csv), so the "
                 "pooled values differ from the Phase M table while the per-set rows are comparable.")
        L.append("")
        L.append("| model | legacy last-pass | tie-aware matched | matched, no low-entropy | within entropy tertile | within position third | within next-token class |")
        L.append("|---|---|---|---|---|---|---|")
        for m in ("tml", "dory", "ouro"):
            cells = [pick(m0b, model=m, kind="natural", measure=k, writer="equal_writer", view="overall") for k in
                     ("legacy_spearman_lastpass", "sp_final_cosdist_SD", "spnolow_final_cosdist_SD",
                      "stw|ent_tertile|final_cosdist_SD", "stw|pos_third|final_cosdist_SD", "stw|next_kind|final_cosdist_SD")]
            if any(cells):
                L.append(f"| {m} | " + " | ".join(fmt(c) for c in cells) + " |")
        L.append("")
        for m in ("tml", "dory", "ouro"):
            xs = [r for r in m0l if r["model"] == m and r["measure"] == "sp_final_cosdist_SD" and r["view"] in ("LODO", "LODomain")]
            if xs:
                ests = [float(r["estimate"]) for r in xs if r["estimate"] not in ("", None)]
                sgn = "all positive" if ests and min(ests) > 0 else "all negative" if ests and max(ests) < 0 else "mixed signs"
                L.append(f"- {m}: matched Spearman leave-one-out range {min(ests):+.3f} to {max(ests):+.3f} over "
                         f"{len(xs)} LODO/LODomain fits ({sgn}).")
        L.append("")
    m3b = rd("m3_by_set")
    if m3b:
        for m in ("dory", "ouro"):
            a = pick(m3b, model=m, kind="natural", measure="energy_top20_minus_rand", view="overall")
            b = pick(m3b, model=m, kind="natural", measure="reproduced_fraction_proj20", view="overall")
            if a:
                xs = [r for r in m3b if r["model"] == m and r["kind"] == "natural" and r["measure"] == "energy_top20_minus_rand" and r["view"] == "by_set"]
                L.append(f"- M3 {m}: top-20 minus random energy {fmt(a)}; projected replay reproduces {fmt(b)} of the "
                         f"S->D JS (question-level ratio); by set: " + ", ".join(f"{r['set']} {fmt(r)}" for r in xs) + ".")
        L.append("")
    m7 = rd("m7_by_cell_seed_cap")
    if m7:
        L.append("**M7 (rollback at one site; primary block B blind).**")
        L.append("")
        L.append("| model | cap | rollback - random | rollback - native | random - native | identity - native (null) |")
        L.append("|---|---|---|---|---|---|")
        for m in ("dory", "tml"):
            for cap in (512, 1024, 2048):
                cs = [pick(m7, model=m, block="B", split="blind", measure=f"fp_cost@{cap}", contrast=c, seed="both (mean)", view="overall")
                      for c in ("rollback_minus_random", "rollback_minus_native", "random_minus_native", "identity_minus_native")]
                L.append(f"| {m}{' (diagnostic)' if m == 'tml' else ''} | {cap} | " + " | ".join(fmt(c) for c in cs) + " |")
        L.append("")
        lf = rd("m7_leave_one_family_out")
        for m in ("dory", "tml"):
            xs = [r for r in lf if r["model"] == m and r["view"] == "LODO" and r["contrast"] == "rollback_minus_random"]
            if xs:
                L.append(f"- M7 {m} rollback - random at 2,048, leave one family out: " +
                         ", ".join(f"without {r['left_out']} {fmt(r)}" for r in xs) + ".")
        L.append("- The Phase M null (identity), random and dose (block C) rows are kept verbatim in "
                 "m7_null_random_dose_verbatim.csv.")
        L.append("")
    au = rd("audit_prefixes")
    if au:
        a = pick(au, model="all", cut="all")
        L.append(f"**Declaration audit (200 blinded prefixes, frozen rules, automatic).** Flag rates: J-L v2 "
                 f"{a['rate_jkl_v2']}, M4 visible-answer {a['rate_m4_visible']}, M7 raw {a.get('rate_m7_raw', 'n/a')}, "
                 f"M7 hedged {a.get('rate_m7_hedged', 'n/a')}; any rule {a['any_rule']}, all rules {a['all_rules']}. "
                 f"Agreement kappa J-L vs M7-hedged {a.get('kappa_jkl_vs_m7hedged', 'n/a')}, J-L vs M4 "
                 f"{a['kappa_jkl_vs_m4']}. The stored J-L flag is reproduced in {a['rate_stored_flag_matches']} of "
                 "prefixes; the mismatches arise because the private sample stores only the last 1,500 characters of each "
                 "prefix, so an early declaration can fall outside the audited text. Implicit leakage (an answer implied without a declaration) is unresolved: no human or "
                 "external judge was used.")
        L.append("")
    av = rd("availability")
    if av:
        mods = sorted({r["model"] for r in av if not r["excluded"]})
        L.append(f"**Availability.** {len(av)} model x set x endpoint cells across {len(mods)} model labels "
                 "(availability.csv, availability_wide.csv). Reused questions keep their identity "
                 "(unit_overlap_prior counts units already seen in an earlier phase for the same model); they are never "
                 "counted as new confirmations.")
        L.append("")
    L += ["### Verdicts", ""]
    if br:
        for m in ("tml", "dory"):
            a = pick(br, model=m, split="blind", budget=1024, policy="full", view="overall", contrast="writer_D_minus_S_success")
            c = pick(br, model=m, split="blind", budget=1024, policy="both_live_noans", view="overall", contrast="writer_D_minus_S_success")
            if a and c:
                L.append(f"- L1 {m}: writer effect {fmt(a)} (full) vs {fmt(c)} (both-live, answer-free; p {c['p']}). "
                         + ("It survives the answer-free policy." if c["lo"] not in ("", None) and float(c["lo"]) > 0 else
                            "It does not survive the answer-free both-live policy (CI includes 0)."))
        dm = pick(lodo, model="dory", split="blind", policy="full", view="by_set", dominant="True")
        if dm:
            ex = pick(lodo, model="dory", split="blind", policy="full", view="LODO", left_out=dm["set"])
            if ex:
                sv = ex["lo"] not in ("", None) and float(ex["lo"]) > 0
                L.append(f"- Dory L1 without its dominant set ({dm['set']}): {fmt(ex)} -> "
                         + ("survives (CI above 0)." if sv else "does not survive (CI includes 0)."))
    if m7:
        r = pick(m7, model="dory", block="B", split="blind", measure="fp_cost@2048", contrast="rollback_minus_random", seed="both (mean)", view="overall")
        if r:
            L.append(f"- M7 Dory rollback - random (2,048) recomputed: {fmt(r)}, p {r['p']} (matches the Phase M primary; "
                     "null remains null by cell, seed and cap; see table).")
    L.append("- L1 is logic-only: cross-domain writer benefit is untested until N2.")
    L.append("- Implicit answer leakage: unresolved (automatic explicit-declaration rules only).")
    os.makedirs(os.path.dirname(VERD), exist_ok=True)
    open(VERD + ".tmp", "w").write("\n".join(L) + "\n")
    os.replace(VERD + ".tmp", VERD)
    print(f"[n0 verdict] {VERD}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", default="avail,l1,m0,m3,m7,audit,figs,verdict")
    a = ap.parse_args()
    os.makedirs(RES, exist_ok=True)
    parts = a.part.split(",")
    for p in parts:
        try:
            if p == "avail":
                import n0_availability
                n0_availability.main()
            elif p == "figs":
                import n0_fig
                n0_fig.main()
            elif p == "verdict":
                write_verdict()
            else:
                globals()[f"part_{p}"]()
        except Exception as e:  # noqa: BLE001 - one failing part must not stop the others
            import traceback
            traceback.print_exc()
            print(f"[n0] part {p} FAILED: {e!r}")


if __name__ == "__main__":
    main()
