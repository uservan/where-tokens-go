"""J4 native logit lens + exact gap decomposition, J5 shared PCA (CPU; on outputs/phase_jkl/sites/{m}/*.npz).

J4: per depth, top-1 agreement of the native readout with the emitted next token and log2 rank of that token; earliest
  stable top-1 depth (first depth from which the top-1 equals the deepest readout's top-1 at every later depth); by
  site kind. Gap decomposition S -> D for (a = emitted token, b = shallow top-1 competitor): reconstruction error of
  (W_a - W_b) . (h_D - h_S) against the actual pre-softcap (TML) / scaled (Dory) logit-gap change, and the share of
  the state change along that direction vs orthogonal movement. A readout only, no learned probe.
J5: one PCA per model on development sites (loop-end residuals of all passes pooled), the same transform applied to
  blind sites; explained variance; pass trajectories of deterministic medoid sites in PC1-PC2 (illustration only -
  no distance / clustering / convergence claims from 2D). Sites are random or structural positions of discovery
  traces (synthetic or public benchmark text; no raw text is written).
  python src/jkl_stats_j45.py -> results/phase_jkl/{j4,j5}/*
"""
import collections
import os

import numpy as np

from i_boot import Joint, add_bh, row
from jkl_common import OUT, RES, SD, load_jsonl, wcsv


def main():
    for d in ("j4", "j5"):
        os.makedirs(f"{RES}/{d}", exist_ok=True)
    lens, gap, pca_rows = [], [], []
    figs = {}
    for m in ("tml", "dory"):
        idx = load_jsonl(f"{OUT}/sites/{m}/index.jsonl")
        if not idx:
            continue
        S, D = SD[m]
        per = collections.defaultdict(dict)
        dev_X, blind = [], []
        for r in idx:
            z = np.load(f"{OUT}/sites/{m}/{r['key']}.npz")
            depths = list(z["lens_depths"])
            top, rk, nt = z["lens_top1"], z["lens_rank_next"], z["next_tok"]
            kinds = r["kinds"]
            for i, d in enumerate(depths):
                per[r["qid"]][f"top1_is_next_d{d}"] = float(np.mean(top[i] == nt))
                per[r["qid"]][f"log2_rank_next_d{d}"] = float(np.mean(np.log2(rk[i] + 1)))
            fin = top[-1]
            stable = []
            for s_ in range(top.shape[1]):
                e = next((depths[i] for i in range(len(depths)) if all(top[k, s_] == fin[s_] for k in range(i, len(depths)))), depths[-1])
                stable.append(e)
            per[r["qid"]]["earliest_stable_top1_depth"] = float(np.mean(stable))
            for kd in set(kinds):
                sel = np.asarray([k == kd for k in kinds])
                per[r["qid"]][f"top1_is_next_dS_{kd}"] = float(np.mean(top[0][sel] == nt[sel]))
                per[r["qid"]][f"top1_is_next_dD_{kd}"] = float(np.mean(top[-1][sel] == nt[sel]))
            if "gap_recon_abs_err" in z.files:
                per[r["qid"]]["gap_recon_abs_err_max"] = float(np.max(z["gap_recon_abs_err"]))
                per[r["qid"]]["gap_change_actual"] = float(np.mean(z["gap_change_actual"]))
                per[r["qid"]]["share_along_gap_dir"] = float(np.mean(np.abs(z["dh_along_dir"]) / np.maximum(z["dh_norm"], 1e-12)))
            X = np.stack([z[f"loop_p{p}"].astype(np.float32) for p in range(1, D + 1)], 1)  # sites x passes x d
            (dev_X if r["split"] == "dev" else blind).append((r["qid"], X))
        items = {r["qid"]: r for r in idx}
        J = Joint(sorted(per), lambda u: items[u]["dataset"], lambda u: (items[u]["dataset"], u))
        for k in sorted({k for v in per.values() for k in v}):
            pt, bs, n, nds = J.stat({q: v.get(k) for q, v in per.items()})
            (gap if k.startswith(("gap_", "share_")) else lens).append(row(dict(model=m, measure=k), pt, bs, n, nds))
        # J5 PCA on dev, projected blind
        if dev_X and blind:
            Xd = np.concatenate([x.reshape(-1, x.shape[-1]) for _, x in dev_X])
            mu = Xd.mean(0)
            U, Sv, Vt = np.linalg.svd(Xd - mu, full_matrices=False)
            ev = (Sv ** 2) / (Sv ** 2).sum()
            Xb = np.concatenate([x.reshape(-1, x.shape[-1]) for _, x in blind])
            pb = (Xb - mu) @ Vt[:10].T
            evb = pb.var(0) / ((Xb - mu) ** 2).sum(1).mean()
            for i in range(10):
                pca_rows.append(dict(model=m, pc=i + 1, explained_var_dev=round(float(ev[i]), 5), explained_var_blind=round(float(evb[i]), 5),
                                     n_dev_vectors=len(Xd), n_blind_vectors=len(Xb)))
            traj = [(q, ((x - mu) @ Vt[:2].T)) for q, x in blind[:12]]
            figs[m] = traj
    wcsv(f"{RES}/j4/lens.csv", add_bh(lens))
    wcsv(f"{RES}/j4/gap_decomposition.csv", add_bh(gap))
    wcsv(f"{RES}/j5/pca.csv", pca_rows)
    if figs:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axs = plt.subplots(1, len(figs), figsize=(5.5 * len(figs), 4.5), squeeze=False)
        for ax, (m, traj) in zip(axs[0], figs.items()):
            for q, t in traj:
                for s_ in range(min(4, t.shape[0])):
                    ax.plot(t[s_, :, 0], t[s_, :, 1], marker="o", ms=3, lw=0.8, alpha=0.7)
            ax.set_title(f"{m}: loop-end states by pass (shared dev PCA, blind sites)")
            ax.set_xlabel("PC1")
            ax.set_ylabel("PC2")
        fig.tight_layout()
        fig.savefig(f"{RES}/j5/pass_trajectories.png", dpi=130)
    print(len(lens), len(gap), len(pca_rows))


if __name__ == "__main__":
    main()
