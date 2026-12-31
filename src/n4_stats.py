"""Phase N lane D, N4 statistics (CPU): output-head concentration across recurrent and dense models.

Per text (unit = panel text = one item; identical text for every model, so model contrasts are paired on items):
  S_JS   = sum over sites of JS(X, Y);  S_JP(t, K) / S_JC(t, K) = sums of projected-only / complement-only replay JS to Y
  ratio(t, K) = 1 - mean_items S_JP / mean_items S_JS   (common weights: every site of every item weight 1 within item,
                items equal within dataset/cell, datasets equal within kind)
  energy(t, K) = mean over sites of the energy share of dz in the subspace; gap identity relative error.
Strata (sites): near-zero JS(X, Y) < 1e-4 reported separately (noisy) and excluded from the main ratio; JS bins,
shallow-entropy bins and next-word class bins with common edges for every architecture.
Contrasts (joint bootstrap on the same items): top minus each control within model and pair; recurrent native S->D
minus each dense lens pair and minus the perturbation controls; every model's lens and perturbation pairs.
Natural and synthetic never pooled. Cluster bootstrap 10,000 draws seed 417 (i_boot.Joint), BH within lane.
  PYTHONPATH=src python src/n4_stats.py --source phase_n_syn
"""
import argparse
import collections
import json
import os

import numpy as np

from n4_common import KS, OUTN, RESN, load_jsonl

OUT, RES = f"{OUTN}/n4", f"{RESN}/n4"
TYPES = ("top", "rand", "freq", "ent", "lab", "fixed", "prev", "deep")
CONTROLS = ("rand", "freq", "ent", "lab", "fixed", "prev")
NEAR0 = 1e-4
JS_BINS = (1e-4, 1e-3, 1e-2, 1e-1, 10.0)
ENT_BINS = (0.0, 0.5, 1.5, 3.0, 99.0)
MODELS_ORDER = ("dory", "ouro", "qwen3", "olmo2", "phi4m")


def load_model(source, m):
    idx = f"{OUT}/{source}/{m}/index.jsonl"
    seen = {}
    for r in load_jsonl(idx):
        if "skipped" in r:
            continue
        f = f"{OUT}/{source}/{m}/{r['pid']}.npz"
        if os.path.exists(f):
            seen[r["pid"]] = f
    return seen


def pairs_in(z):
    return sorted({k.split("|")[0] for k in z.files if "|" in k and not k.endswith("keep_ent") and not k.endswith("keep_top")})


def item_values(z, pair, cls, sel=None):
    """-> dict measure -> value for one text and pair; sel = boolean site mask applied on top of the main mask."""
    g = lambda k: z[f"{pair}|{k}"]
    js = g("js_XY")
    main = js >= NEAR0
    if sel is not None:
        main = main & sel
    out = {"n_sites": float(main.sum()), "n_near0": float((js < NEAR0).sum()), "js_mean_all": float(js.mean()),
           "S_JS": float(js[main].sum()), "S_JS_near0": float(js[js < NEAR0].sum()),
           "ent_X": float(g("ent_X")[main].mean()) if main.any() else np.nan,
           "flip": float(g("flip")[main].mean()) if main.any() else np.nan,
           "gap_rel_err": float(np.median(g("gap_err") / np.maximum(np.abs(g("gap_actual")), 1e-6)))}
    for t in TYPES:
        for K in KS:
            k = f"JP_{t}{K}"
            if f"{pair}|{k}" not in z.files:
                continue
            jp, jc, e = g(k), g(f"JC_{t}{K}"), g(f"E_{t}{K}")
            ok = main & np.isfinite(jp)
            out[f"S_JP_{t}{K}"] = float(jp[ok].sum()) if ok.any() else np.nan
            out[f"S_JC_{t}{K}"] = float(jc[ok].sum()) if ok.any() else np.nan
            out[f"S_JSok_{t}{K}"] = float(js[ok].sum()) if ok.any() else np.nan
            out[f"E_{t}{K}"] = float(np.nanmean(e[main])) if main.any() else np.nan
            out[f"R_{t}{K}"] = float(np.nanmean(g(f"R_{t}{K}")[main])) if main.any() else np.nan
            n0 = js < NEAR0
            out[f"S_JP0_{t}{K}"] = float(jp[n0 & np.isfinite(jp)].sum())
    return out


def collect(source, models):
    pan = {r["pid"]: r for r in load_jsonl(f"{OUT}/panel_{source}.jsonl")}
    data = {}  # (model, pair, stratum) -> pid -> values
    for m in models:
        for pid, f in load_model(source, m).items():
            z = np.load(f)
            cls = np.asarray(pan[pid]["site_class"])
            for pair in pairs_in(z):
                data.setdefault((m, pair, "all"), {})[pid] = item_values(z, pair, cls)
                js = z[f"{pair}|js_XY"]
                ent = z[f"{pair}|ent_X"]
                for lo, hi in zip(JS_BINS[:-1], JS_BINS[1:]):
                    data.setdefault((m, pair, f"js[{lo:g},{hi:g})"), {})[pid] = item_values(z, pair, cls, (js >= lo) & (js < hi))
                for lo, hi in zip(ENT_BINS[:-1], ENT_BINS[1:]):
                    data.setdefault((m, pair, f"entX[{lo:g},{hi:g})"), {})[pid] = item_values(z, pair, cls, (ent >= lo) & (ent < hi))
                for c in sorted(set(cls)):
                    data.setdefault((m, pair, f"class={c}"), {})[pid] = item_values(z, pair, cls, cls == c)
    return pan, data


def ratio_stat(J, d, t, K, kind_items):
    """1 - mean S_JP / mean S_JS (sites with finite control rows) -> (point, bs)."""
    num = {p: d[p].get(f"S_JP_{t}{K}") for p in kind_items if p in d}
    den = {p: d[p].get(f"S_JSok_{t}{K}") for p in kind_items if p in d}
    pn, bn, n, _ = J.stat(num)
    pd, bd, _, _ = J.stat(den)
    if pn is None or pd is None or not pd:
        return None, None, n
    return 1 - pn / pd, 1 - bn / np.where(bd > 0, bd, np.nan), n


def main():
    from i_boot import Joint, add_bh, row
    from jkl_common import wcsv
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="phase_n_syn")
    ap.add_argument("--models", default=",".join(MODELS_ORDER))
    ap.add_argument("--b", type=int, default=10000)
    a = ap.parse_args()
    models = a.models.split(",")
    pan, data = collect(a.source, models)
    os.makedirs(RES, exist_ok=True)
    rows, strata, contr = [], [], []
    for kind in ("natural", "synthetic"):
        items = sorted(p for p, r in pan.items() if r["kind"] == kind)
        if not items:
            continue
        J = Joint(items, lambda p: pan[p]["cell"], lambda p: pan[p]["group"], b=a.b)
        ratios = {}
        for (m, pair, st), d in sorted(data.items()):
            its = [p for p in items if p in d]
            if not its:
                continue
            lab = dict(source=a.source, kind=kind, model=m, pair=pair, stratum=st)
            for t in TYPES:
                for K in KS:
                    pt, bs, n = ratio_stat(J, d, t, K, its)
                    if pt is None:
                        continue
                    ratios[(m, pair, st, t, K)] = (pt, bs)
                    r = row(dict(lab, measure=f"ratio_{t}{K}"), pt, bs, n)
                    (rows if st == "all" else strata).append(r)
                    if st == "all":
                        pe, be, ne, _ = J.stat({p: d[p].get(f"E_{t}{K}") for p in its})
                        rows.append(row(dict(lab, measure=f"energy_{t}{K}"), pe, be, ne))
                        pr, br, nr, _ = J.stat({p: d[p].get(f"R_{t}{K}") for p in its})
                        rows.append(row(dict(lab, measure=f"rank_{t}{K}"), pr, br, nr))
            if st == "all":
                for k in ("js_mean_all", "ent_X", "flip", "gap_rel_err", "n_sites", "n_near0", "S_JS_near0"):
                    pt, bs, n, _ = J.stat({p: d[p].get(k) for p in its})
                    rows.append(row(dict(lab, measure=k), pt, bs, n))
                # near-zero stratum ratio (noisy, separate)
                pn, bn, n, _ = J.stat({p: d[p].get("S_JP0_top20") for p in its})
                pd, bd, _, _ = J.stat({p: d[p].get("S_JS_near0") for p in its})
                if pn is not None and pd:
                    rows.append(row(dict(lab, measure="ratio_top20_near0_stratum"), 1 - pn / pd, 1 - bn / np.where(bd > 0, bd, np.nan), n))
        # contrasts: top minus control, within model and pair
        for (m, pair, st, t, K), (pt, bs) in ratios.items():
            if st != "all" or t != "top":
                continue
            for c in CONTROLS:
                if (m, pair, st, c, K) in ratios:
                    pc, bc = ratios[(m, pair, st, c, K)]
                    contr.append(row(dict(source=a.source, kind=kind, contrast="top_minus_control", model=m, pair=pair,
                                          other=c, K=K), pt - pc, bs - bc, len(items)))
        # cross-architecture: every (model, pair) top-K ratio minus the recurrent native S->D ratio of each recurrent model
        for rm in ("dory", "ouro"):
            for K in KS:
                base = ratios.get((rm, "nat_S_D", "all", "top", K))
                if base is None:
                    continue
                for (m, pair, st, t, K2), (pt, bs) in ratios.items():
                    if st != "all" or t != "top" or K2 != K or (m, pair) == (rm, "nat_S_D"):
                        continue
                    contr.append(row(dict(source=a.source, kind=kind, contrast=f"minus_{rm}_nat_S_D", model=m, pair=pair,
                                          other=f"{rm}:nat_S_D", K=K), pt - base[0], bs - base[1], len(items)))
    add_bh(contr)
    add_bh(strata)
    wcsv(f"{RES}/concentration_{a.source}.csv", rows)
    wcsv(f"{RES}/strata_{a.source}.csv", strata)
    wcsv(f"{RES}/contrasts_{a.source}.csv", contr)
    figures(a.source, rows, strata)
    print(f"[n4 stats] {len(rows)} rows, {len(strata)} strata, {len(contr)} contrasts")


PAIR_ORDER = ("nat_S_D", "nat_1_2", "nat_2_3", "nat_2_4", "nat_3_4", "lens_L50", "lens_L75", "lens_L90", "pert05", "pert20")
COL = {"top": "#1f4e79", "rand": "#9aa5b1", "freq": "#c9a227", "ent": "#7a9e7e", "lab": "#b07aa1", "fixed": "#d4776b",
       "prev": "#4f9fbf", "deep": "#333333"}


def figures(source, rows, strata):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    for kind in ("natural", "synthetic"):
        R = [r for r in rows if r["kind"] == kind and r["stratum"] == "all" and r["estimate"] is not None]
        ms = [m for m in MODELS_ORDER if any(r["model"] == m for r in R)]
        if not ms:
            continue
        for K in KS:
            fig, axes = plt.subplots(1, len(ms), figsize=(3.2 * len(ms), 3.6), sharey=True, squeeze=False)
            for ax, m in zip(axes[0], ms):
                prs = [p for p in PAIR_ORDER if any(r["model"] == m and r["pair"] == p for r in R)]
                for ti, t in enumerate(TYPES):
                    xs, ys, lo, hi = [], [], [], []
                    for pi, p in enumerate(prs):
                        q = [r for r in R if r["model"] == m and r["pair"] == p and r["measure"] == f"ratio_{t}{K}"]
                        if q:
                            xs.append(pi + (ti - 3.5) * .09)
                            ys.append(q[0]["estimate"])
                            lo.append(q[0]["estimate"] - q[0]["lo"])
                            hi.append(q[0]["hi"] - q[0]["estimate"])
                    ax.errorbar(xs, ys, yerr=[lo, hi], fmt="o", ms=3, lw=.8, color=COL[t], label=t if m == ms[0] else None)
                ax.set_xticks(range(len(prs)))
                ax.set_xticklabels(prs, rotation=60, fontsize=7)
                ax.axhline(0, color="k", lw=.5)
                ax.set_title(m, fontsize=9)
                ax.grid(axis="y", lw=.3, alpha=.5)
            axes[0][0].set_ylabel(f"1 - ΣJS_proj / ΣJS(X,Y), K={K}")
            fig.legend(loc="upper center", ncol=8, fontsize=7, frameon=False)
            fig.suptitle(f"N4 {kind}: share of the X→Y output change reproduced by the K-row subspace ({source})", fontsize=9, y=1.04)
            fig.tight_layout()
            fig.savefig(f"{RES}/fig_ratio_K{K}_{kind}_{source}.png", dpi=150, bbox_inches="tight")
            plt.close(fig)
        # energy share top vs random
        fig, ax = plt.subplots(figsize=(7, 3.4))
        labs, e_top, e_rand = [], [], []
        for m in ms:
            for p in PAIR_ORDER:
                q = {r["measure"]: r["estimate"] for r in R if r["model"] == m and r["pair"] == p}
                if "energy_top20" in q:
                    labs.append(f"{m}:{p}")
                    e_top.append(q["energy_top20"])
                    e_rand.append(q.get("energy_rand20", np.nan))
        x = np.arange(len(labs))
        ax.bar(x - .2, e_top, .4, color=COL["top"], label="shallow top-20 rows")
        ax.bar(x + .2, e_rand, .4, color=COL["rand"], label="equal-rank random")
        ax.set_xticks(x)
        ax.set_xticklabels(labs, rotation=75, fontsize=6)
        ax.set_ylabel("energy share of dz")
        ax.set_yscale("log")
        ax.legend(fontsize=7, frameon=False)
        ax.set_title(f"N4 {kind}: projected energy, K=20 ({source})", fontsize=9)
        fig.tight_layout()
        fig.savefig(f"{RES}/fig_energy_K20_{kind}_{source}.png", dpi=150)
        plt.close(fig)
        # strata by JS bin, top-20 ratio
        S = [r for r in strata if r["kind"] == kind and r["measure"] == "ratio_top20" and r["stratum"].startswith("js[") and r["estimate"] is not None]
        if S:
            bins = sorted({r["stratum"] for r in S}, key=lambda s: float(s[3:].split(",")[0]))
            fig, ax = plt.subplots(figsize=(7, 3.4))
            keys = [(m, p) for m in ms for p in ("nat_S_D", "lens_L90", "pert05", "pert20")]
            for ki, (m, p) in enumerate(keys):
                q = {r["stratum"]: r for r in S if r["model"] == m and r["pair"] == p}
                ys = [q[b]["estimate"] if b in q else np.nan for b in bins]
                if np.all(np.isnan(ys)):
                    continue
                ax.plot(range(len(bins)), ys, marker="o", ms=3, lw=1, label=f"{m}:{p}",
                        ls="-" if p == "nat_S_D" else ("--" if p == "lens_L90" else ":"))
            ax.set_xticks(range(len(bins)))
            ax.set_xticklabels(bins, fontsize=7)
            ax.set_xlabel("JS(X, Y) stratum (nats)")
            ax.set_ylabel("ratio, top-20")
            ax.legend(fontsize=6, ncol=2, frameon=False)
            ax.set_title(f"N4 {kind}: top-20 ratio within baseline-JS strata ({source})", fontsize=9)
            fig.tight_layout()
            fig.savefig(f"{RES}/fig_strata_js_{kind}_{source}.png", dpi=150)
            plt.close(fig)


if __name__ == "__main__":
    main()
