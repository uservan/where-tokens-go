"""J0 validation table, J1 token scoring, J2 state motion and J3 localization aggregates (CPU; whatever is complete).

J0: outputs/phase_jkl/j0/{m}.json -> results/phase_jkl/validation.csv (one row per model x depth, gate decision).
J1 (serving runtime, j1s): for every discovery trace scored by both readers, per emitted token
  dlp = log p_D(y_t) - log p_S(y_t) (same prefix ids, fresh state, position t-1). Per question and writer: mean signed
  dlp, mean |dlp|, strengthening fraction (dlp > 0), summed dlp, top-1 flip rate (server top-1), and dlp by relative
  position decile and absolute position bin; equal writer weight within question; datasets equal weight, passage
  clusters. Self-generated text alone does not imply preference: writer-S and writer-D traces are reported
  separately and averaged.
J1/J2 (HF, j1): exact full-vocabulary JS (nats), entropy and EOS/close-mass differences, loop-end motion summaries
  (adjacent-pass cosine distance and relative L2, path, net/path), S->D final-state distance. Diagnostic unless J0
  passed for that model.
J3: within-question Spearman(JS, motion), top-10% overlap of JS and motion vs the within-question shuffle expectation,
  share of total JS captured by the top 10% JS positions (Lorenz), and the four motion x JS quadrants with dev-frozen
  upper/lower quartile thresholds per model (middle mass reported), with mean |dlp| per quadrant.
  python src/jkl_stats_j1.py -> results/phase_jkl/{validation.csv, j1/*.csv, j3/*.csv}
"""
import collections
import json
import os

import numpy as np

from i_boot import Joint, add_bh, row
from jkl_common import EXPLORATORY, J0_RUNTIME, MAN, OUT, RES, SD, key, load_jsonl, wcsv

ABS_BINS = (0, 128, 512, 2048, 8192, 10 ** 9)


def validation():
    rows = []
    for m in ("tml", "tml_fq", "dory", "dory_fp32", "ouro", "ouro_fp32"):
        p = f"{OUT}/j0/{m}.json"
        if not os.path.exists(p):
            continue
        j = json.load(open(p))
        for P, v in j.items():
            if not isinstance(v, dict):
                continue
            rows.append(dict(model=m, depth=P, gpu=j.get("gpu"), reference=j.get("reference"),
                             **{k: (json.dumps(x) if isinstance(x, (list, dict)) else x) for k, x in v.items()}))
    wcsv(f"{RES}/validation.csv", rows)
    return {(r["model"], str(r["depth"])): r.get("gate_pass") for r in rows}


def spearman(a, b):
    ra = np.argsort(np.argsort(a)).astype(float)
    rb = np.argsort(np.argsort(b)).astype(float)
    if ra.std() == 0 or rb.std() == 0:
        return None
    return float(np.corrcoef(ra, rb)[0, 1])


def j1_server(m):
    S, D = SD[m]
    idx = {P: {(r["qid"], r["writer"], r["seed"], r["role"]): r for r in load_jsonl(f"{OUT}/j1s/{m}_r{P}/index.jsonl")} for P in (S, D)}
    items = {r["qid"]: r for r in load_jsonl(f"{MAN}/discovery_{m}.jsonl")}
    per = collections.defaultdict(dict)
    pos_rel = collections.defaultdict(lambda: collections.defaultdict(list))
    pos_abs = collections.defaultdict(lambda: collections.defaultdict(list))
    for k, rS in idx[S].items():
        rD = idx[D].get(k)
        if rD is None:
            continue
        zS, zD = np.load(f"{OUT}/j1s/{m}_r{S}/{rS['file']}"), np.load(f"{OUT}/j1s/{m}_r{D}/{rD['file']}")
        lS, lD = zS["lp"].astype(np.float64), zD["lp"].astype(np.float64)
        if len(lS) != len(lD) or not len(lS):
            continue
        d = lD - lS
        flip = (zS["top_ids"][:, 0] != zD["top_ids"][:, 0]).astype(float)
        qid, w, seed, role = k
        if role != "main":
            continue
        per[qid][w] = dict(mean_dlp=d.mean(), mean_abs_dlp=np.abs(d).mean(), frac_strengthen=(d > 0).mean(),
                           frac_suppress=(d < 0).mean(), sum_dlp=d.sum(), flip_rate=flip.mean(), n=len(d))
        n = len(d)
        dec = np.minimum((np.arange(n) * 10) // max(1, n), 9)
        for b in range(10):
            sel = dec == b
            if sel.any():
                pos_rel[(w,)][b].append((qid, d[sel].mean()))
        for i in range(len(ABS_BINS) - 1):
            sel = slice(ABS_BINS[i], ABS_BINS[i + 1])
            if len(d[sel]):
                pos_abs[(w,)][f"{ABS_BINS[i]}-{ABS_BINS[i + 1]}"].append((qid, d[sel].mean()))
    return per, items, pos_rel, pos_abs


def j1_hf(m):
    S, D = SD[m]
    items = {r["qid"]: r for r in load_jsonl(f"{MAN}/discovery_{m}.jsonl")}
    rows = load_jsonl(f"{OUT}/j1/{m}/index.jsonl")
    per = collections.defaultdict(dict)
    pooled = collections.defaultdict(list)
    for r in rows:
        if r["role"] != "main":
            continue
        z = np.load(f"{OUT}/j1/{m}/{r['key']}.npz")
        js = z["js"].astype(np.float64)
        dl = (z["lpD"] - z["lpS"]).astype(np.float64)
        mot_key = f"cosdist_p{D - 1}{D}"
        mot = z[mot_key].astype(np.float64) if mot_key in z.files else None
        rec = dict(mean_js=js.mean(), mean_abs_dlp_hf=np.abs(dl).mean(), mean_dent=(z["entD"] - z["entS"]).mean(),
                   mean_dstop=(z["stopD"] - z["stopS"]).mean(), flip_rate_hf=(z["top1S"] != z["top1D"]).mean(),
                   final_cosdist_SD=z["final_cosdist_SD"].mean())
        for f in z.files:
            if f.startswith(("cosdist_p", "rell2_p")) or f in ("net_over_path", "path"):
                rec[f"mean_{f}"] = z[f].astype(np.float64).mean()
        if mot is not None and len(js) >= 20:
            rec["spearman_js_motion"] = spearman(js, mot)
            k = max(1, len(js) // 10)
            tj, tm = set(np.argsort(-js)[:k]), set(np.argsort(-mot)[:k])
            rec["top10_overlap"] = len(tj & tm) / k
            rec["top10_overlap_expected"] = k / len(js)
            rec["js_share_top10"] = float(np.sort(js)[::-1][:k].sum() / max(js.sum(), 1e-30))
            pooled["js"].append(js)
            pooled["mot"].append(mot)
            pooled["absdlp"].append(np.abs(dl))
            pooled["qid"].append(np.full(len(js), r["qid"], dtype=object))
            pooled["split"].append(np.full(len(js), items[r["qid"]]["split"], dtype=object))
        per[r["qid"]][r["writer"]] = rec
    return per, items, pooled


def stat_rows(per, items, m, src, J):
    S, D = SD[m]
    out = []
    keys = sorted({k for v in per.values() for w in v.values() for k in w if k != "n"})
    for kname in keys:
        for wsel in ("S", "D", "equal_writer"):
            vals = {}
            for q, v in per.items():
                if wsel == "equal_writer":
                    xs = [v[w].get(kname) for w in (S, D) if w in v]
                    vals[q] = float(np.mean(xs)) if len(xs) == 2 and None not in xs else None
                else:
                    w = S if wsel == "S" else D
                    vals[q] = v.get(w, {}).get(kname)
            pt, bs, n, nds = J.stat(vals)
            out.append(row(dict(model=m, source=src, measure=kname, writer=wsel), pt, bs, n, nds))
    return out


def main():
    os.makedirs(f"{RES}/j1", exist_ok=True)
    os.makedirs(f"{RES}/j3", exist_ok=True)
    gates = validation()
    res = collections.defaultdict(list)
    for m in ("tml", "dory", "ouro"):
        per, items, prel, pabs = j1_server(m)
        if per:
            J = Joint(sorted(per), lambda u: items[u]["dataset"], lambda u: (items[u]["dataset"], items[u].get("group", u)))
            res["server"] += stat_rows(per, items, m, "serving", J)
            for (w,), bins in prel.items():
                for b, lst in sorted(bins.items()):
                    pt, bs, n, nds = J.stat(dict(lst))
                    res["position"].append(row(dict(model=m, writer=w, axis="relative_decile", bin=b, measure="mean_dlp"), pt, bs, n, nds))
            for (w,), bins in pabs.items():
                for b, lst in bins.items():
                    pt, bs, n, nds = J.stat(dict(lst))
                    res["position"].append(row(dict(model=m, writer=w, axis="absolute_tokens", bin=b, measure="mean_dlp"), pt, bs, n, nds))
        per, items, pooled = j1_hf(m)
        if per:
            g = all(gates.get((J0_RUNTIME[m], str(P))) for P in SD[m])
            J = Joint(sorted(per), lambda u: items[u]["dataset"], lambda u: (items[u]["dataset"], items[u].get("group", u)))
            for r in stat_rows(per, items, m, "hf_local", J):
                r["j0_runtime"] = J0_RUNTIME[m]
                r["j0_gate"] = "pass" if g else "fail_or_pending (diagnostic)"
                r["scope"] = "exploratory replication (not pooled, not in Holm)" if m in EXPLORATORY else "main"
                res["hf"].append(r)
            if pooled.get("js"):
                js, mot, ad = (np.concatenate(pooled[k]) for k in ("js", "mot", "absdlp"))
                qs, sp = np.concatenate(pooled["qid"]), np.concatenate(pooled["split"])
                dev = sp == "dev"
                thr = dict(js_lo=np.percentile(js[dev], 25), js_hi=np.percentile(js[dev], 75),
                           mot_lo=np.percentile(mot[dev], 25), mot_hi=np.percentile(mot[dev], 75)) if dev.any() else None
                if thr:
                    hiJ, loJ = js >= thr["js_hi"], js <= thr["js_lo"]
                    hiM, loM = mot >= thr["mot_hi"], mot <= thr["mot_lo"]
                    blind = ~dev
                    for name, sel in (("highMotion_highJS", hiM & hiJ), ("highMotion_lowJS", hiM & loJ), ("lowMotion_highJS", loM & hiJ),
                                      ("lowMotion_lowJS", loM & loJ), ("middle", ~((hiM | loM) & (hiJ | loJ)))):
                        s_ = sel & blind
                        res["quadrants"].append(dict(model=m, quadrant=name, n_positions=int(s_.sum()),
                                                     frac_positions=round(float(s_.sum() / max(1, blind.sum())), 4),
                                                     mean_abs_dlp=round(float(ad[s_].mean()), 4) if s_.any() else None,
                                                     n_questions=len(set(qs[s_])), **{k: round(float(v), 6) for k, v in thr.items()}))
    for k, v in res.items():
        wcsv(f"{RES}/{'j3' if k == 'quadrants' else 'j1'}/{k}.csv", add_bh(v) if v and "p" in v[0] else v)
    print({k: len(v) for k, v in res.items()})


if __name__ == "__main__":
    main()
