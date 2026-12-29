"""Phase M0 | fix measurement before interpreting (CPU, stored J1 arrays only; see docs/phase-m-representation-dynamics.md).

Inputs: outputs/phase_jkl/j1/{tml,dory,ouro}/*.npz (per emitted position j of each discovery trace: full-vocabulary JS
between the S and D readers' fp32 next-token distributions, reader entropies, the cosine distance of the S and D final
normalized states, and D-run loop-end summaries: RMS per pass, adjacent-pass cosine distance / relative L2, path, net),
outputs/phase_jkl/manifest/discovery_traces_{m}.jsonl (emitted ids, for token classes only).
Index convention: row i of a trace is the state at prefix position j = n_prompt + i - 1, which predicts y_(j+1) =
ids[i]; the "current" token is y_j = ids[i - 1] (the last prompt token for i = 0).

Per trace (role main):
- legacy J3 Spearman(JS, last-pass cosine distance) exactly as reported (argsort ranks);
- tie-aware Spearman (average ranks; n < 20 or constant = missing) of JS(S,D) against every stored motion measure:
  final_cosdist_SD (matched: the two states that produce the two distributions), loop-end S->D cosine distance
  (pass 1 -> pass D; recovered exactly from RMS norms and net displacement, valid because S = 1 equals pass 1 of the D
  run), net, path, last-pass cosine distance (the legacy cross-interval pairing) and each adjacent pass (cross-interval
  matrix: JS spans 1 -> D, the motion spans k -> k+1 only);
- the same with low-entropy positions (both readers < 0.01 nats) removed, and with numerically-zero JS (< 1e-7) removed;
- within-stratum Spearman: shallow-reader entropy tertile (dev-frozen cutpoints per model), relative position third,
  next-token class, current-token class, step boundary (next token starts a line);
- top 1/5/10 % overlap with fractional tie weights, chance q, and a within-stratum (entropy tertile x position third)
  permutation control (20 draws, seeded by trace key);
- ties: exact-zero JS rate, JS < 1e-7 rate, largest tie block of JS and of each motion measure, low-entropy share.
Aggregation: per question, writers S and D separately and their equal-weight mean; datasets equal weight; passage
clusters; 10,000-draw bootstrap seed 417 (i_boot.Joint), BH per output file.
Not available from stored arrays (recorded for M1 in outputs/phase_m/manifest/m0_needs_m1.json): JS between adjacent
native depths (only the S and D readers were scored), full logits for FP64 recomputation (only fp32 scalar summaries
were saved), endpoint cosine of states other than loop ends / final normalized state.
  python src/m0_stats.py [--models dory,ouro,tml] [--limit N] [--workers 4]
-> results/phase_m/m0/{legacy_repro,spearman,cross_interval,strata,overlap,ties,recovery}.csv, m0_spearman.png
"""
import argparse
import collections
import json
import os
import sys
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_boot import Joint, add_bh, row  # noqa: E402
from jkl_common import J0_RUNTIME, MAN, OUT, REV, SD, h256, key, load_jsonl, wcsv  # noqa: E402
from m0_lib import (KINDS, cos_from_norms, frac_top, rankdata_avg, spearman_legacy, spearman_tie, token_kind,  # noqa: E402
                    top_overlap)

RESM = "results/phase_m/m0"
OUTM = "outputs/phase_m/m0"
HIDDEN = {"tml": 2304, "dory": 2560, "ouro": 2048}
LOW_ENT = 0.01
QS = (0.01, 0.05, 0.10)
NPERM = 20
OVERLAP_MEASURES = ("final_cosdist_SD", "loopend_cosdist_1D", "lastpass_cosdist")
STRATA = ("ent_tertile", "pos_third", "next_kind", "cur_kind", "step_boundary")


def motion_measures(z, m):
    """dict name -> per-position array (float64), plus recovery diagnostics."""
    S, D = SD[m]
    f = z.files
    mm = {"final_cosdist_SD": z["final_cosdist_SD"].astype(np.float64)}
    if f"rms_p{D}" in f and "net" in f:
        r1, rD = z["rms_p1"].astype(np.float64), z[f"rms_p{D}"].astype(np.float64)
        sq = np.sqrt(HIDDEN[m])
        mm["loopend_cosdist_1D"] = cos_from_norms(r1 * sq, rD * sq, z["net"].astype(np.float64))
        mm["net_rel"] = z["net"].astype(np.float64) / np.maximum(r1 * sq, 1e-30)
        mm["path_rel"] = z["path"].astype(np.float64) / np.maximum(r1 * sq, 1e-30)
    for k in range(1, D):
        c = f"cosdist_p{k}{k + 1}"
        if c in f:
            mm[f"adj_cosdist_p{k}{k + 1}"] = z[c].astype(np.float64)
    if f"cosdist_p{D - 1}{D}" in f:
        mm["lastpass_cosdist"] = z[f"cosdist_p{D - 1}{D}"].astype(np.float64)
    return mm


def recovery(z, m):
    """validate the law-of-cosines recovery on adjacent pairs (cosine stored) and the hidden size via path."""
    S, D = SD[m]
    errs, sqd = [], []
    for k in range(1, D):
        if f"cosdist_p{k}{k + 1}" not in z.files:
            continue
        ra, rb = z[f"rms_p{k}"].astype(np.float64), z[f"rms_p{k + 1}"].astype(np.float64)
        rec = cos_from_norms(ra, rb, z[f"rell2_p{k}{k + 1}"].astype(np.float64) * ra)
        errs.append(np.abs(rec - z[f"cosdist_p{k}{k + 1}"].astype(np.float64)))
    if "path" in z.files:
        s = sum(z[f"rell2_p{k}{k + 1}"].astype(np.float64) * z[f"rms_p{k}"].astype(np.float64) for k in range(1, D))
        ok = s > 0
        sqd = (z["path"].astype(np.float64)[ok] / s[ok])
    e = np.concatenate(errs) if errs else np.array([np.nan])
    return dict(adj_recovery_abs_err_max=float(np.nanmax(e)), adj_recovery_abs_err_median=float(np.nanmedian(e)),
                sqrt_d_from_path_median=float(np.median(sqd)) if len(sqd) else None)


def max_tie(x):
    _, c = np.unique(x, return_counts=True)
    return int(c.max()) if len(c) else 0


def perm_within(y_w, strata, rng):
    out = y_w.copy()
    for s in np.unique(strata):
        ix = np.flatnonzero(strata == s)
        out[ix] = y_w[rng.permutation(ix)]
    return out


def per_trace(args):
    m, r, ids, n0, cut = args
    z = np.load(f"{OUT}/j1/{m}/{r['key']}.npz")
    js = z["js"].astype(np.float64)
    n = len(js)
    entS, entD = z["entS"].astype(np.float64), z["entD"].astype(np.float64)
    mm = motion_measures(z, m)
    rec = dict(key=r["key"], qid=r["qid"], dataset=r["dataset"], writer=r["writer"], n=n)
    rec.update(recovery(z, m))
    low = (entS < LOW_ENT) & (entD < LOW_ENT)
    rec.update(js_zero_rate=float((js == 0).mean()) if n else None, js_tiny_rate=float((js < 1e-7).mean()) if n else None,
               js_max_tie=max_tie(js), low_entropy_rate=float(low.mean()) if n else None,
               n_unique_js=int(len(np.unique(js))))
    for k, v in mm.items():
        rec[f"maxtie_{k}"] = max_tie(v)
    if n >= 20 and "lastpass_cosdist" in mm:
        rec["legacy_spearman_lastpass"] = spearman_legacy(js, mm["lastpass_cosdist"])
    for k, v in mm.items():
        rec[f"sp_{k}"] = spearman_tie(js, v)
        rec[f"spnolow_{k}"] = spearman_tie(js[~low], v[~low])
        rec[f"spnz_{k}"] = spearman_tie(js[js >= 1e-7], v[js >= 1e-7])
    # strata
    if ids is not None and len(ids) >= n:
        nxt = ids[:n]
        cur = [None] + ids[:n - 1]
        nk = np.array([token_kind(nxt[i], nxt[i - 1] if i > 0 else None) for i in range(n)])
        ck = np.array(["prompt_end" if i == 0 else token_kind(cur[i], cur[i - 1] if i > 1 else None) for i in range(n)])
    else:
        nk = ck = None
    et = np.digitize(entS, cut) if cut is not None else np.zeros(n, int)
    pt = np.minimum((np.arange(n) * 3) // max(1, n), 2)
    strata = {"ent_tertile": et, "pos_third": pt}
    if nk is not None:
        strata.update(next_kind=nk, cur_kind=ck, step_boundary=(nk == "step_onset").astype(int))
    for sname, lab in strata.items():
        for lv in np.unique(lab):
            sel = lab == lv
            for k in ("final_cosdist_SD", "loopend_cosdist_1D", "lastpass_cosdist"):
                if k in mm:
                    rec[f"st|{sname}|{lv}|{k}"] = spearman_tie(js[sel], mm[k][sel])
        # stratified (within-stratum, n-weighted) estimate
        for k in ("final_cosdist_SD", "loopend_cosdist_1D", "lastpass_cosdist"):
            if k not in mm:
                continue
            num = den = 0.0
            for lv in np.unique(lab):
                sel = lab == lv
                s = spearman_tie(js[sel], mm[k][sel])
                if s is not None:
                    num += s * sel.sum()
                    den += sel.sum()
            rec[f"stw|{sname}|{k}"] = num / den if den else None
    # overlap with permutation control (entropy tertile x position third)
    if n >= 20:
        rng = np.random.default_rng(int(h256("m0_perm", r["key"])[:8], 16))
        cell = et * 3 + pt
        for q in QS:
            wj = frac_top(js, q)
            for k in OVERLAP_MEASURES:
                if k not in mm:
                    continue
                wm = frac_top(mm[k], q)
                obs = float((wj * wm).sum() / (q * n))
                ctl = np.mean([float((wj * perm_within(wm, cell, rng)).sum() / (q * n)) for _ in range(NPERM)])
                rec[f"ov|{q}|{k}"] = obs
                rec[f"ovctl|{q}|{k}"] = float(ctl)
    return rec


def decode_ids(m, traces):
    from transformers import AutoTokenizer
    rev = REV[m].split("@")
    tok = AutoTokenizer.from_pretrained(rev[0], revision=rev[1] if len(rev) > 1 else None, trust_remote_code=True)
    memo = {}
    out = {}
    for k, ids in traces.items():
        pcs = []
        for t in ids:
            if t not in memo:
                memo[t] = tok.decode([t], skip_special_tokens=False)
            pcs.append(memo[t])
        out[k] = pcs
    return out


def collect(m, limit, workers):
    idx = [r for r in load_jsonl(f"{OUT}/j1/{m}/index.jsonl") if r["role"] == "main"]
    if limit:
        idx = idx[:limit]
    items = {r["qid"]: r for r in load_jsonl(f"{MAN}/discovery_{m}.jsonl")}
    want = {r["key"] for r in idx}
    traces, n0s = {}, {}
    for t in load_jsonl(f"{MAN}/discovery_traces_{m}.jsonl"):
        k = key(lane="j1", model=m, dataset=t["dataset"], qid=t["qid"], writer=t["writer"], seed=t["seed"], arm=t["role"])
        if k in want:
            traces[k] = t["ids"]
            n0s[k] = len(t["prompt_ids"])
    pieces = decode_ids(m, traces)
    # dev-frozen entropy tertile cutpoints (shallow reader), from dev-split traces only
    dev_ent = []
    for r in idx:
        if items.get(r["qid"], {}).get("split") == "dev" and len(dev_ent) < 400:
            dev_ent.append(np.load(f"{OUT}/j1/{m}/{r['key']}.npz")["entS"].astype(np.float64))
    cut = np.percentile(np.concatenate(dev_ent), [100 / 3, 200 / 3]) if dev_ent else None
    jobs = [(m, r, pieces.get(r["key"]), n0s.get(r["key"]), cut) for r in idx]
    with Pool(workers) as p:
        recs = p.map(per_trace, jobs, chunksize=8)
    os.makedirs(OUTM, exist_ok=True)
    with open(f"{OUTM}/per_trace_{m}.jsonl.tmp", "w") as fh:
        for x in recs:
            fh.write(json.dumps(x) + "\n")
    os.replace(f"{OUTM}/per_trace_{m}.jsonl.tmp", f"{OUTM}/per_trace_{m}.jsonl")
    return recs, items, cut


def aggregate(m, recs, items, cut, out):
    S, D = SD[m]
    gate = "pass" if m != "tml" else "fail (diagnostic: TML HF runtime failed J0)"
    scope = "exploratory (Ouro)" if m == "ouro" else "main"
    per = collections.defaultdict(dict)
    for x in recs:
        per[x["qid"]][x["writer"]] = x
    J = Joint(sorted(per), lambda u: items[u]["dataset"], lambda u: (items[u]["dataset"], items[u].get("group", u)))
    fields = sorted({k for x in recs for k in x if isinstance(x.get(k), (int, float)) and not isinstance(x.get(k), bool)} - {"writer"})

    def stat(fld, wsel):
        vals = {}
        for q, v in per.items():
            if wsel == "equal_writer":
                xs = [v[w].get(fld) for w in (S, D) if w in v]
                vals[q] = float(np.mean(xs)) if len(xs) == 2 and None not in xs else None
            else:
                vals[q] = v.get(S if wsel == "S" else D, {}).get(fld)
        return J.stat(vals)

    base = dict(model=m, j0_gate=gate, scope=scope)
    for fld in fields:
        if fld.startswith("legacy_"):
            dest = "legacy_repro"
        elif fld.startswith(("sp_", "spnolow_", "spnz_")):
            dest = "cross_interval" if fld.split("_", 1)[1].startswith("adj_") else "spearman"
        elif fld.startswith(("st|", "stw|")):
            dest = "strata"
        elif fld.startswith(("ov|", "ovctl|")):
            continue
        elif fld.startswith(("adj_recovery", "sqrt_d")):
            dest = "recovery"
        elif fld.startswith(("js_", "low_entropy", "maxtie_", "n_unique", "n")):
            dest = "ties"
        else:
            continue
        for wsel in ("S", "D", "equal_writer"):
            pt, bs, n, nds = stat(fld, wsel)
            if pt is None or n == 0:
                continue
            lab = dict(base, writer=wsel)
            if dest in ("spearman", "cross_interval"):
                meth, mea = fld.split("_", 1)
                lab.update(method={"sp": "tie_aware", "spnolow": "tie_aware_no_low_entropy", "spnz": "tie_aware_js_ge_1e-7"}[meth], motion=mea,
                           interval="matched (JS and motion both span S -> D)" if mea in ("final_cosdist_SD", "loopend_cosdist_1D", "net_rel", "path_rel")
                           else "cross-interval (JS spans S -> D, motion one adjacent pass)")
            elif dest == "strata":
                parts = fld.split("|")
                if parts[0] == "st":
                    lab.update(stratum=parts[1], level=parts[2], motion=parts[3], estimate_type="within_level")
                else:
                    lab.update(stratum=parts[1], level="_pooled_within", motion=parts[2], estimate_type="stratified_n_weighted")
            else:
                lab.update(measure=fld)
            r = row(lab, pt, bs, n, None)
            out[dest].append(r)
    # overlap: observed, permutation control and difference (joint bootstrap on per-question differences)
    for fld in fields:
        if not fld.startswith("ov|"):
            continue
        _, q, mea = fld.split("|")
        ctl = f"ovctl|{q}|{mea}"
        for wsel in ("S", "D", "equal_writer"):
            po, bo, n, _ = stat(fld, wsel)
            pc, bc, _, _ = stat(ctl, wsel)
            if po is None:
                continue
            out["overlap"].append(dict(model=m, j0_gate=gate, scope=scope, writer=wsel, q=q, motion=mea, n=n,
                                       chance=float(q), observed=round(po, 5), perm_control=round(pc, 5),
                                       **{k: v for k, v in row({}, po - pc, bo - bc, n, None).items() if k in ("estimate", "lo", "hi", "p")}))


def legacy_compare(out):
    """attach the originally reported J3 values (results/phase_jkl/j1/hf.csv) to the reproduction rows."""
    import csv
    p = "results/phase_jkl/j1/hf.csv"
    rep = {}
    if os.path.exists(p):
        for r in csv.DictReader(open(p)):
            if r["measure"] == "spearman_js_motion":
                rep[(r["model"], r["writer"])] = r["estimate"]
    for r in out["legacy_repro"]:
        r["reported_j3"] = rep.get((r["model"], r["writer"]))
        try:
            r["abs_diff_vs_reported"] = round(abs(float(r["estimate"]) - float(r["reported_j3"])), 6)
        except (TypeError, ValueError):
            r["abs_diff_vs_reported"] = None


def figure(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [r for r in out["spearman"] if r["writer"] == "equal_writer" and r["method"] == "tie_aware"]
    leg = {r["model"]: r for r in out["legacy_repro"] if r["writer"] == "equal_writer"}
    models = [m for m in ("tml", "dory", "ouro") if any(r["model"] == m for r in rows)]
    if not models:
        return
    order = ["lastpass_cosdist", "final_cosdist_SD", "loopend_cosdist_1D", "net_rel", "path_rel"]
    fig, axes = plt.subplots(1, len(models), figsize=(4.2 * len(models), 3.6), sharey=True, squeeze=False)
    for ax, m in zip(axes[0], models):
        lab, est, lo, hi = ["legacy\n(last pass)"], [leg[m]["estimate"]] if m in leg else [np.nan], [], []
        lo.append(leg[m]["lo"] if m in leg else np.nan)
        hi.append(leg[m]["hi"] if m in leg else np.nan)
        for k in order:
            r = next((x for x in rows if x["model"] == m and x["motion"] == k), None)
            if r:
                lab.append(k.replace("_cosdist", "\ncos").replace("_rel", "\nrel"))
                est.append(r["estimate"])
                lo.append(r["lo"])
                hi.append(r["hi"])
        est, lo, hi = (np.array(v, float) for v in (est, lo, hi))
        x = np.arange(len(est))
        ax.bar(x, est, color=["#999999"] + ["#3b6ea8"] * (len(est) - 1))
        ax.errorbar(x, est, yerr=[est - lo, hi - est], fmt="none", ecolor="k", lw=1)
        ax.axhline(0, color="k", lw=.6)
        ax.set_xticks(x)
        ax.set_xticklabels(lab, fontsize=7)
        ax.set_title(f"{m}{' (diagnostic)' if m == 'tml' else ' (exploratory)' if m == 'ouro' else ''}", fontsize=9)
    axes[0][0].set_ylabel("within-trace Spearman with JS(S,D)\n(question mean, equal writer, 95% CI)", fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{RESM}/m0_spearman.png", dpi=130)
    plt.close(fig)


def needs_m1():
    os.makedirs("outputs/phase_m/manifest", exist_ok=True)
    need = dict(
        written_by="lane A (M0)",
        missing_from_stored_arrays=[
            "JS between adjacent native depths (a, b): J1 scored only the S and D readers; M1 must run native readouts at "
            "every validated depth (TML 1-5, Dory 1/2/4, Ouro 1-4) on identical prefix ids at the selected sites",
            "full-vocabulary logits (or log-probs) for a frozen 1% sample of positions, to recompute JS in FP64",
            "endpoint (pass 1 -> pass D) cosine at every physical core layer, not only loop ends / final normalized state",
            "per-pass final normalized states (pre-head) at every pass, so JS(a, b) can be paired with distance(a, b) "
            "in the same coordinate system",
            "S-written sites: J2/J4 sites used D-written texts only; M1 must sample both writers",
            "Ouro sites (J2/J4/J5 never ran for Ouro)",
        ],
        recovered_without_m1=["loop-end S->D endpoint cosine via law of cosines from RMS norms and net displacement "
                              "(validated on adjacent pairs, see results/phase_m/m0/recovery.csv)"])
    tmp = "outputs/phase_m/manifest/m0_needs_m1.json.tmp"
    json.dump(need, open(tmp, "w"), indent=1)
    os.replace(tmp, "outputs/phase_m/manifest/m0_needs_m1.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="dory,ouro,tml")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    os.makedirs(RESM, exist_ok=True)
    out = collections.defaultdict(list)
    for m in a.models.split(","):
        if not os.path.exists(f"{OUT}/j1/{m}/index.jsonl"):
            continue
        recs, items, cut = collect(m, a.limit, a.workers)
        print(f"[m0] {m} traces={len(recs)} ent_cut={None if cut is None else np.round(cut, 4).tolist()}", flush=True)
        aggregate(m, recs, items, cut, out)
    legacy_compare(out)
    for k, v in out.items():
        wcsv(f"{RESM}/{k}.csv", add_bh(v) if v and "p" in v[0] else v)
    figure(out)
    needs_m1()
    print({k: len(v) for k, v in out.items()})


if __name__ == "__main__":
    main()
