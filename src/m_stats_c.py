"""Phase M lane C statistics (CPU): M1 maps, M2 direction/trajectory, M3 output-space decomposition, M4 lens vs true
readout, M5 geometry (CKA / effective rank / dev-only PCA), M6 branch swap. Aggregates and figures only.

Weighting: within a trace, site values are Horvitz-Thompson weighted by 1/p_incl (sites were drawn half uniform, half
event-stratified); a question's value = mean over its traces (both writers) unless a writer view is requested;
estimates = equal-weight mean over datasets of within-dataset question means; cluster bootstrap over passage / base
problem groups within dataset (i_boot.Joint: 10,000 draws, seed 417, centered two-sided plus-one p), BH within table.
Natural and synthetic are always reported separately (never pooled). Historical items: exploratory.
  PYTHONPATH=src python src/m_stats_c.py [--part m1,m2,...] [--model dory]
"""
import argparse
import collections
import json
import os

import numpy as np

from i_boot import Joint, add_bh, row
from jkl_common import SD, wcsv, load_jsonl

OUTM, RESM = "outputs/phase_m", "results/phase_m"
CLASSES = ("ordinary", "step_start", "digit_op", "logical", "check_revision", "ending")
MODELS = ("dory", "ouro", "tml")


def index(m):
    rows = [r for r in load_jsonl(f"{OUTM}/m1/{m}/index.jsonl") if "omitted" not in r and "failed" not in r]
    seen, out = set(), []
    for r in rows:
        if r["key"] not in seen and os.path.exists(f"{OUTM}/m1/{m}/{r['key']}.npz"):
            seen.add(r["key"])
            out.append(r)
    return out


def groups(m):
    return {r["qid"]: r for r in load_jsonl(f"{OUTM}/manifest/m1_panel_{m}.jsonl")}


def hmean(v, w, mask=None):
    v = np.asarray(v, float)
    w = np.asarray(w, float)
    ok = np.isfinite(v) & (mask if mask is not None else True)
    return float((v[ok] * w[ok]).sum() / w[ok].sum()) if ok.any() and w[ok].sum() > 0 else np.nan


def boot_rows(per_q, pan, label, kinds=("natural", "synthetic")):
    """per_q: qid -> value. One row per kind (natural / synthetic, never pooled)."""
    out = []
    for kd in kinds:
        qs = [q for q, v in per_q.items() if pan[q]["kind"] == kd and v is not None and np.isfinite(v)]
        if len(qs) < 5:
            out.append(dict(label, kind=kd, n=len(qs), estimate=None))
            continue
        J = Joint(qs, lambda q: pan[q]["dataset"], lambda q: (pan[q]["dataset"], pan[q]["group"]))
        pt, bs, n, nds = J.stat({q: per_q[q] for q in qs})
        out.append(row(dict(label, kind=kd), pt, bs, n, nds))
    return out


def load_all(m, keys=None):
    for r in index(m):
        z = np.load(f"{OUTM}/m1/{m}/{r['key']}.npz")
        yield r, z


# ------------------------------------------------------------------------------------------------------------ M1
def m1(m):
    pan = groups(m)
    S, D = SD[m]
    acc = collections.defaultdict(lambda: collections.defaultdict(list))  # (stat, cls) -> qid -> [L, P] arrays
    rd = collections.defaultdict(lambda: collections.defaultdict(list))
    shape = None
    for r, z in load_all(m):
        w = 1.0 / np.maximum(z["site_p_incl"], 1e-6)
        nc = z["site_next_class"]
        for k in z.files:
            if k.startswith("map_"):
                A = z[k]  # [L, P, sites]
                shape = A.shape[:2]
                for ci, c in [(-1, "all")] + list(enumerate(CLASSES)):
                    msk = np.ones_like(nc, bool) if ci < 0 else nc == ci
                    if not msk.any():
                        continue
                    W = np.where(np.isfinite(A) & msk, w, 0)
                    with np.errstate(invalid="ignore"):
                        acc[(k[4:], c)][r["qid"]].append(np.nansum(np.nan_to_num(A) * W, -1) / np.where(W.sum(-1) > 0, W.sum(-1), np.nan))
            if k.startswith("rd_js") or k.startswith("rd_flip") or k.startswith("rd_dlp") or k.startswith("rd_ent") or k.startswith("rd_stop"):
                rd[k][r["qid"]].append(hmean(z[k], w))
    if shape is None:
        return []
    rows = []
    figs = {}
    for (st, c), byq in acc.items():
        for kd in ("natural", "synthetic"):
            qs = [q for q in byq if pan[q]["kind"] == kd]
            if not qs:
                continue
            M = np.nanmean(np.stack([np.nanmean(np.stack(byq[q]), 0) for q in qs]), 0)
            figs[(st, c, kd)] = M
            for li in range(M.shape[0]):
                for p in range(M.shape[1]):
                    if np.isfinite(M[li, p]):
                        rows.append(dict(model=m, stat=st, next_class=c, kind=kd, layer=li, **{"pass": p + 1}, n_questions=len(qs),
                                         mean=round(float(M[li, p]), 6)))
    os.makedirs(f"{RESM}/m1", exist_ok=True)
    wcsv(f"{RESM}/m1/layer_pass_map_{m}.csv", rows)
    rr = []
    for k, byq in rd.items():
        rr += boot_rows({q: np.nanmean(v) for q, v in byq.items()}, pan, dict(model=m, measure=k))
    add_bh(rr)
    wcsv(f"{RESM}/m1/native_readouts_{m}.csv", rr)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        for st in ("cosd_adj", "rel_layer_upd", "rel_attn_upd", "rel_mlp_upd"):
            cl = ["all"] + list(CLASSES)
            fig, ax = plt.subplots(2, len(cl), figsize=(2.2 * len(cl), 6), squeeze=False)
            for i, kd in enumerate(("natural", "synthetic")):
                for j, c in enumerate(cl):
                    M = figs.get((st, c, kd))
                    a = ax[i, j]
                    if M is None:
                        a.axis("off")
                        continue
                    im = a.imshow(M, aspect="auto", origin="lower", cmap="viridis")
                    a.set_title(f"{kd[:3]} {c}", fontsize=7)
                    a.set_xlabel("pass", fontsize=6)
                    a.set_ylabel("layer", fontsize=6)
                    a.tick_params(labelsize=5)
                    fig.colorbar(im, ax=a, fraction=.05)
            fig.suptitle(f"{m}: {st} by layer x pass (D run), by next-token class")
            fig.tight_layout()
            fig.savefig(f"{RESM}/m1/heatmap_{st}_{m}.png", dpi=110)
            plt.close(fig)
    except Exception as e:
        print("[m1 fig]", e)
    return rows


# ------------------------------------------------------------------------------------------------------------ M2
def m2(m):
    pan = groups(m)
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    cnt = collections.Counter()
    for r, z in load_all(m):
        if "m2_cos_succ" not in z.files:
            continue
        w = 1.0 / np.maximum(z["site_p_incl"], 1e-6)
        bn = z["m2_below_noise"].astype(bool)  # [L, U, s]
        cs, ci, cn = z["m2_cos_succ"], z["m2_cos_succ_indep_site"], z["m2_cos_nonadj"]
        U = cs.shape[1]
        valid = ~(bn | np.roll(bn, -1, axis=1))  # both updates above noise
        valid[:, -1] = False
        cnt["update_cells"] += int(np.isfinite(cs).sum())
        cnt["below_noise_excluded"] += int((np.isfinite(cs) & ~valid).sum())
        for nm, A in (("cos_succ", cs), ("cos_succ_indep_site", ci), ("cos_nonadjacent", cn)):
            per[nm][(r["qid"], r["writer"])].append(hmean(np.where(valid, A, np.nan).reshape(-1, A.shape[-1]).T.reshape(-1), np.repeat(w, A.shape[0] * U)))
        per["reversal_rate"][(r["qid"], r["writer"])].append(hmean(np.where(valid & np.isfinite(cs), (cs < 0).astype(float), np.nan).reshape(-1, cs.shape[-1]).T.reshape(-1), np.repeat(w, cs.shape[0] * U)))
        for nm in ("norm_ratio", "proj_on_net"):
            A = z[f"m2_{nm}"]
            per[nm][(r["qid"], r["writer"])].append(hmean(A.reshape(-1, A.shape[-1]).T.reshape(-1), np.repeat(w, A.shape[0] * A.shape[1])))
        A = z["m2_net_over_path"]
        per["net_over_path"][(r["qid"], r["writer"])].append(hmean(A.T.reshape(-1), np.repeat(w, A.shape[0])))
        # by next-token class
        nc = z["site_next_class"]
        for c_i, c in enumerate(CLASSES):
            msk = nc == c_i
            if msk.any():
                v = np.where(valid, cs, np.nan)[:, :, msk]
                per[f"cos_succ|{c}"][(r["qid"], r["writer"])].append(float(np.nanmean(v)) if np.isfinite(v).any() else np.nan)
    if not per:
        return []
    S, D = SD[m]
    rows = []
    q_of = lambda d: {q: np.nanmean([np.nanmean(v) for (qq, w_), v in d.items() if qq == q]) for q in {k[0] for k in d}}
    for nm, d in per.items():
        rows += boot_rows(q_of(d), pan, dict(model=m, measure=nm, writer="both"))
        for wr in (S, D):
            rows += boot_rows({q: np.nanmean(v) for (q, w_), v in d.items() if w_ == wr}, pan, dict(model=m, measure=nm, writer=wr))
    # controls: adjacent minus independent-site, adjacent minus nonadjacent (within question)
    a, b, c = q_of(per["cos_succ"]), q_of(per["cos_succ_indep_site"]), q_of(per["cos_nonadjacent"])
    rows += boot_rows({q: a[q] - b[q] for q in a if q in b}, pan, dict(model=m, measure="cos_succ_minus_indep_site", writer="both"))
    rows += boot_rows({q: a[q] - c[q] for q in a if q in c}, pan, dict(model=m, measure="cos_succ_minus_nonadjacent", writer="both"))
    # within-problem writer contrast (D writer - S writer), before any success grouping
    dd = per["cos_succ"]
    wd = {q: np.nanmean(dd[(q, D)]) - np.nanmean(dd[(q, S)]) for q in {k[0] for k in dd} if (q, D) in dd and (q, S) in dd}
    rows += boot_rows(wd, pan, dict(model=m, measure="cos_succ_Dwriter_minus_Swriter", writer="diff"))
    add_bh(rows)
    os.makedirs(f"{RESM}/m2", exist_ok=True)
    wcsv(f"{RESM}/m2/direction_{m}.csv", rows)
    json.dump(dict(cnt), open(f"{RESM}/m2/noise_counts_{m}.json", "w"), indent=1)
    return rows


# ------------------------------------------------------------------------------------------------------------ M3
def m3(m):
    pan = groups(m)
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    errs = []
    for r, z in load_all(m):
        w = 1.0 / np.maximum(z["site_p_incl"], 1e-6)
        errs.append(float(np.nanmax(z["m3_gap_recon_err"])))
        rel = z["m3_gap_recon_err"] / np.maximum(np.abs(z["m3_gap_actual"]), 1e-6)
        per["gap_recon_rel_err"][r["qid"]].append(float(np.nanmedian(rel)))
        for K in (5, 20, 100):
            for s in ("top", "rand", "freq"):
                per[f"energy_{s}{K}"][r["qid"]].append(hmean(z[f"m3_energy_{s}{K}"], w))
            per[f"energy_top{K}_minus_rand"][r["qid"]].append(hmean(z[f"m3_energy_top{K}"] - z[f"m3_energy_rand{K}"], w))
            per[f"energy_top{K}_minus_freq"][r["qid"]].append(hmean(z[f"m3_energy_top{K}"] - z[f"m3_energy_freq{K}"], w))
            per[f"rank{K}"][r["qid"]].append(hmean(z[f"m3_rank{K}"], w))
        per["replay_proj20_js_to_D"][r["qid"]].append(hmean(z["m3_replay_proj_js_to_D"], w))
        per["replay_comp20_js_to_D"][r["qid"]].append(hmean(z["m3_replay_comp_js_to_D"], w))
        per["replay_proj_minus_comp20"][r["qid"]].append(hmean(z["m3_replay_proj_js_to_D"] - z["m3_replay_comp_js_to_D"], w))
        per["js_SD"][r["qid"]].append(hmean(z["m3_js_SD"], w))
    if not per:
        return []
    rows = []
    for nm, d in per.items():
        rows += boot_rows({q: np.nanmean(v) for q, v in d.items()}, pan, dict(model=m, measure=nm))
    add_bh(rows)
    os.makedirs(f"{RESM}/m3", exist_ok=True)
    wcsv(f"{RESM}/m3/output_space_{m}.csv", rows)
    json.dump(dict(gap_recon_abs_err_max=max(errs), gap_recon_abs_err_median_of_trace_max=float(np.median(errs)), n_traces=len(errs)),
              open(f"{RESM}/m3/recon_{m}.json", "w"), indent=1)
    return rows


# ------------------------------------------------------------------------------------------------------------ M4
def m4(m):
    pan = groups(m)
    S, D = SD[m]
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    for r, z in load_all(m):
        w = 1.0 / np.maximum(z["site_p_incl"], 1e-6)
        for k in z.files:
            if k.startswith("lens_"):
                per[k][r["qid"]].append(hmean(z[k], w))
        for P in (S, D):
            if f"rd_lp_d{P}" in z.files:
                per[f"true_readout_lp_d{P}"][r["qid"]].append(hmean(z[f"rd_lp_d{P}"], w))
    rows = []
    for nm, d in per.items():
        rows += boot_rows({q: np.nanmean(v) for q, v in d.items()}, pan, dict(model=m, measure=nm))
    add_bh(rows)
    os.makedirs(f"{RESM}/m4", exist_ok=True)
    wcsv(f"{RESM}/m4/lens_{m}.csv", rows)
    return rows


def m4mc(m):
    """natural MC answer readout at reasoning cuts 0/128/512/1024: accuracy per cut and native depth (all / visible
    answers excluded), first stable correct cut, wrong-stable rate, reversals, censoring, remaining tokens."""
    R = load_jsonl(f"{OUTM}/m4/{m}_mc.jsonl")
    if not R:
        return []
    pan = groups(m)
    from jkl_common import DEPTHS_ALL
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in R:
        cuts = [c for c in r["cuts"] if not c["censored"]]
        per["censored_cuts"][r["qid"]].append(sum(c["censored"] for c in r["cuts"]))
        for P in DEPTHS_ALL[m]:
            seq = [c[f"pred_d{P}"] == r["gold"] for c in cuts]
            for c in cuts:
                per[f"acc_cut{c['cut']}_d{P}"][r["qid"]].append(float(c[f"pred_d{P}"] == r["gold"]))
                if c.get("visible") is None:
                    per[f"acc_cut{c['cut']}_d{P}_novisible"][r["qid"]].append(float(c[f"pred_d{P}"] == r["gold"]))
            if not seq:
                continue
            fs = next((i for i in range(len(seq)) if all(seq[i:])), None)
            per[f"stable_correct_d{P}"][r["qid"]].append(float(fs is not None))
            if fs is not None:
                per[f"first_stable_correct_cut_d{P}"][r["qid"]].append(cuts[fs]["cut"])
                per[f"remaining_at_stable_d{P}"][r["qid"]].append(cuts[fs]["remaining"])
            preds = [c[f"pred_d{P}"] for c in cuts]
            per[f"wrong_stable_d{P}"][r["qid"]].append(float(len(set(preds)) == 1 and not seq[0]))
            per[f"reversals_d{P}"][r["qid"]].append(sum(a != b for a, b in zip(preds[:-1], preds[1:])))
    rows = []
    for nm, d in per.items():
        rows += boot_rows({q: np.nanmean(v) for q, v in d.items()}, pan, dict(model=m, measure=nm), kinds=("natural",))
    add_bh(rows)
    os.makedirs(f"{RESM}/m4", exist_ok=True)
    wcsv(f"{RESM}/m4/mc_readout_{m}.csv", rows)
    return rows


# ------------------------------------------------------------------------------------------------------------ M5
def lin_cka(X, Y):
    X = X - X.mean(0)
    Y = Y - Y.mean(0)
    hs = np.linalg.norm(X.T @ Y) ** 2
    return float(hs / (np.linalg.norm(X.T @ X) * np.linalg.norm(Y.T @ Y) + 1e-30))


def eff_rank(X):
    X = X - X.mean(0)
    s = np.linalg.svd(X, compute_uv=False) ** 2
    p = s / s.sum()
    p = p[p > 0]
    return float(np.exp(-(p * np.log(p)).sum()))


def m5(m):
    pan = groups(m)
    vecs = collections.defaultdict(list)  # name -> list of [16, d] arrays (one per trace), with split
    meta = []
    for r in index(m):
        p = f"{OUTM}/m1/{m}_vec/{r['key']}.npz"
        if not os.path.exists(p):
            continue
        z = np.load(p)
        meta.append(r)
        for k in z.files:
            if k.startswith("v_out_") or k.startswith("v_final_"):
                vecs[k].append(z[k].astype(np.float32))
    if not meta:
        return []
    names = sorted(vecs, key=lambda k: (k.startswith("v_final"), int(k.split("_p")[1]) if "_p" in k else 0,
                                         int(k.split("_L")[1].split("_")[0]) if "_L" in k else 0))
    names = [k for k in names if len(vecs[k]) == len(meta)]
    split = np.concatenate([[pan[r["qid"]]["split"]] * vecs[names[0]][i].shape[0] for i, r in enumerate(meta)])
    qid = np.concatenate([[r["qid"]] * vecs[names[0]][i].shape[0] for i, r in enumerate(meta)])
    X = {k: np.concatenate(vecs[k]) for k in names}
    dev = split == "dev"
    rows = []
    # CKA matrix on dev observations; split-replicate (question halves) and shuffled-correspondence controls
    rng = np.random.default_rng(417)
    uq = np.unique(qid[dev])
    half = set(rng.permutation(uq)[:len(uq) // 2])
    h1 = dev & np.isin(qid, list(half))
    h2 = dev & ~np.isin(qid, list(half))
    C = np.full((len(names), len(names)), np.nan)
    for i, a in enumerate(names):
        for j, b in enumerate(names):
            if j < i:
                C[i, j] = C[j, i]
                continue
            C[i, j] = lin_cka(X[a][dev], X[b][dev])
    for k in names:
        perm = rng.permutation(dev.sum())
        rows.append(dict(model=m, coord=k, eff_rank_dev=round(eff_rank(X[k][dev]), 3),
                         cka_split_halves=round(lin_cka(X[k][h1][:min(h1.sum(), h2.sum())], X[k][h2][:min(h1.sum(), h2.sum())]), 4) if min(h1.sum(), h2.sum()) > 10 else None,
                         cka_shuffled_self=round(lin_cka(X[k][dev], X[k][dev][perm]), 4), n_dev_obs=int(dev.sum())))
    os.makedirs(f"{RESM}/m5", exist_ok=True)
    wcsv(f"{RESM}/m5/geometry_{m}.csv", rows)
    wcsv(f"{RESM}/m5/cka_matrix_{m}.csv", [dict(coord=a, **{b: round(float(C[i, j]), 4) for j, b in enumerate(names)}) for i, a in enumerate(names)])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 7))
        im = ax.imshow(C, vmin=0, vmax=1, cmap="magma")
        ax.set_xticks(range(len(names)))
        ax.set_xticklabels([n[2:] for n in names], rotation=90, fontsize=5)
        ax.set_yticks(range(len(names)))
        ax.set_yticklabels([n[2:] for n in names], fontsize=5)
        fig.colorbar(im)
        ax.set_title(f"{m}: linear CKA (dev observations), layer x pass coordinates")
        fig.tight_layout()
        fig.savefig(f"{RESM}/m5/cka_{m}.png", dpi=120)
        plt.close(fig)
        # one common PCA per compatible coordinate system (same physical layer, all passes), fit on dev only
        S, D = SD[m]
        lays = sorted({int(k.split("_L")[1].split("_")[0]) for k in names if "_L" in k})
        li = lays[len(lays) // 2]
        ks = [f"v_out_L{li}_p{p}" for p in range(1, D + 1) if f"v_out_L{li}_p{p}" in X]
        Z = np.concatenate([X[k][dev] for k in ks])
        mu = Z.mean(0)
        _, sv, Vt = np.linalg.svd(Z - mu, full_matrices=False)
        ev = sv ** 2 / (sv ** 2).sum()
        rep = ~dev
        P = [((X[k][rep] - mu) @ Vt[:2].T) for k in ks]
        fig, ax = plt.subplots(figsize=(6, 5))
        n_show = min(40, rep.sum())
        idx = np.linspace(0, rep.sum() - 1, n_show).astype(int)
        for i in idx:
            ax.plot([p_[i, 0] for p_ in P], [p_[i, 1] for p_ in P], "-", color="gray", alpha=.3, lw=.7)
        med = [np.median(p_, 0) for p_ in P]
        ax.plot([q[0] for q in med], [q[1] for q in med], "o-", color="C3", lw=2, label="median")
        for p, q in enumerate(med):
            ax.annotate(f"p{p + 1}", q)
        ax.set_xlabel(f"PC1 ({ev[0]:.1%})")
        ax.set_ylabel(f"PC2 ({ev[1]:.1%})")
        ax.set_title(f"{m}: layer {li} residual across passes (replication sites; PCA fit on dev)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(f"{RESM}/m5/pca_traj_{m}.png", dpi=120)
        plt.close(fig)
        json.dump(dict(layer=li, explained_variance_top10=[round(float(x), 4) for x in ev[:10]]), open(f"{RESM}/m5/pca_{m}.json", "w"), indent=1)
    except Exception as e:
        print("[m5 fig]", e)
    return rows


# ------------------------------------------------------------------------------------------------------------ M6
def m6(m):
    R = [r for r in load_jsonl(f"{OUTM}/m6/{m}.jsonl") if r.get("eligible")]
    if not R:
        return []
    pan = groups(m)
    per = collections.defaultdict(dict)
    for r in R:
        v = collections.defaultdict(dict)
        for x in r["rows"]:
            if x["applied"]:
                v[x["site"]][x["arm"]] = x
        for site, arms in v.items():
            for arm, x in arms.items():
                for ms in ("d_nll_immediate", "d_nll_next32", "js_immediate", "js_next32", "flip", "d_margin"):
                    if x.get(ms) is not None:
                        per[(site, arm, ms)][r["qid"]] = float(x[ms])
            for a, b in (("attn", "mlp"), ("both", "random"), ("attn", "random"), ("mlp", "random")):
                if a in arms and b in arms:
                    for ms in ("d_nll_immediate", "d_nll_next32", "js_next32"):
                        if arms[a].get(ms) is not None and arms[b].get(ms) is not None:
                            per[(site, f"{a}_minus_{b}", ms)][r["qid"]] = arms[a][ms] - arms[b][ms]
    rows = []
    for (site, arm, ms), d in per.items():
        rows += boot_rows(d, pan, dict(model=m, site=site, arm=arm, measure=ms))
    for arm in ("attn", "mlp", "both", "random"):
        for ms in ("d_nll_next32", "js_next32"):
            a, b = per.get(("event", arm, ms), {}), per.get(("ordinary", arm, ms), {})
            rows += boot_rows({q: a[q] - b[q] for q in a if q in b}, pan, dict(model=m, site="event_minus_ordinary", arm=arm, measure=ms))
    add_bh(rows)
    os.makedirs(f"{RESM}/m6", exist_ok=True)
    wcsv(f"{RESM}/m6/branch_swap_{m}.csv", rows)
    return rows


def gate_rows():
    out = []
    for m in MODELS:
        for tag in ("", "_pilot8"):
            p = f"{OUTM}/gate/{m}{tag}.json"
            if not os.path.exists(p):
                continue
            g = json.load(open(p))
            for P, v in g.items():
                if isinstance(v, dict):
                    out.append(dict(check="phase_m_hook_gate" + tag, model=m, depth=P, dtype=g.get("dtype"), n_traces=g.get("n_traces"),
                                    reference=g.get("reference"), **{k: v[k] for k in v}, overall_gate_pass=g.get("gate_pass")))
    os.makedirs(f"{RESM}/validation_parts", exist_ok=True)
    wcsv(f"{RESM}/validation_parts/hooks.csv", out)
    return out


def coverage():
    rows = []
    for m in MODELS:
        pan = load_jsonl(f"{OUTM}/manifest/m1_panel_{m}.jsonl")
        if not pan:
            continue
        ix = load_jsonl(f"{OUTM}/m1/{m}/index.jsonl")
        ok = {r["key"] for r in ix if "omitted" not in r and "failed" not in r}
        rows.append(dict(model=m, lane="m1", planned_traces=len(pan), captured=len(ok), omitted_long=sum("omitted" in r for r in ix),
                         failed=sum("failed" in r for r in ix), full_vector_traces=sum(bool(r.get("full_vectors")) for r in ix),
                         m6_items=len(load_jsonl(f"{OUTM}/m6/{m}.jsonl"))))
    os.makedirs(f"{RESM}/m1", exist_ok=True)
    wcsv(f"{RESM}/m1/coverage_lane_c.csv", rows)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", default="m1,m2,m3,m4,m4mc,m5,m6")
    ap.add_argument("--model", default="")
    a = ap.parse_args()
    gate_rows()
    coverage()
    fn = dict(m1=m1, m2=m2, m3=m3, m4=m4, m4mc=m4mc, m5=m5, m6=m6)
    for m in ([a.model] if a.model else MODELS):
        for p in a.part.split(","):
            try:
                n = len(fn[p](m))
                print(f"[m stats c] {p} {m}: {n} rows", flush=True)
            except Exception as e:
                import traceback
                traceback.print_exc()
                print(f"[m stats c] {p} {m} failed: {e}", flush=True)


if __name__ == "__main__":
    main()
