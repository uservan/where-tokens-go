"""Phase R lane RB, R5: does history stay useful? K/V movement, attention, relevant vs matched-irrelevant dependence.

(a) Movement over passes (lane PC's P4 rows, read-only: outputs/phase_p/p4/run_{m}.jsonl). Per item, parent units
    (direct parents of the next update) vs their first matched P3 control set (frozen calipers), per pass p = 2..D:
      kdp / vdp   |K_p - K_{p-1}| / |K_{p-1}| (V likewise), mean over core layers (same physical layers / positions /
                  head groups as stored, post-RoPE K)
      kd1 / vd1   drift vs pass 1
      attn        attention mass from the query onto the unit's slots at pass p (eager, mean over heads and layers)
      swap_dm / swap_js   causal: stored pass p <- p-1 at the unit's slots -> margin change / query next-token JS
    Paired parent - control difference within item, worlds averaged within base.
    The plan's "attention JS" is not recorded by P4 (it stores attention mass, not the attention distribution); the
    query next-token JS of the causal swaps is reported instead and the gap is a recorded deviation.
(b) Dependence on relevant vs matched irrelevant history over depth: dep = mean_j margin(control set j capped) -
    margin(parents capped) (P3's primary sign), same spans / controls, at each reader depth r and cap k:
      (D, 1)        P3 arms rel_KV / ctl{j}_KV (p3_stats.world_values, read-only)
      (D, prev D)   Q3 spans rows dep_kv / ctl_kv (outputs/phase_q/q3/spans_{m}_{set}.jsonl)
      (r, prev r), (r, 1) for r < D   lane RB's extension (src/r5_run.py; validated reader depths only)
    Cells use only rows whose runtime gate passed (valid / pa_gate); others are diagnostic.
  PYTHONPATH=src .venv/bin/python src/r5_stats.py [--boot 10000]
Outputs: results/phase_r/rb/r5_{movement,dependence,coverage}.csv, r5_movement.png
"""
import argparse
import collections
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb_common as RB  # noqa: E402


def layer_mean(d, p):
    """d: {layer: [None, x_2, ...]} -> mean over layers of entry p (pass index 0-based), None if absent."""
    v = [x[p] for x in (d or {}).values() if len(x) > p and x[p] is not None]
    return float(np.mean(v)) if v else None


def p4_unit_pass(u, p):
    """measures of one P4 unit at pass index p (0-based; pass p+1)."""
    ca = (u.get("causal") or {}).get(f"swap_{p + 1}") or {}
    att = u.get("attn_mean")
    return dict(kdp=layer_mean(u.get("kdp"), p), vdp=layer_mean(u.get("vdp"), p), kd1=layer_mean(u.get("kd1"), p),
                vd1=layer_mean(u.get("vd1"), p), attn=att[p] if att and len(att) > p else None,
                disp=(u.get("disp_loop") or [None] * (p + 1))[p] if len(u.get("disp_loop") or []) > p else None,
                swap_dm=ca.get("dm"), swap_js=ca.get("js"))


def p4_item_pass(rec, p):
    """-> {measure: parent mean, measure_ctl: control mean, measure_diff: parent - control} for pass index p."""
    par = [p4_unit_pass(u, p) for u in rec.get("units", []) if u.get("kind") == "parent"]
    ctl = [p4_unit_pass(u, p) for u in rec.get("units", []) if u.get("kind") == "control"]
    out = {}
    for k in ("kdp", "vdp", "kd1", "vd1", "attn", "disp", "swap_dm", "swap_js"):
        a = [x[k] for x in par if x[k] is not None]
        b = [x[k] for x in ctl if x[k] is not None]
        if a:
            out[f"{k}_par"] = float(np.mean(a))
        if b:
            out[f"{k}_ctl"] = float(np.mean(b))
        if a and b:
            out[f"{k}_diff"] = float(np.mean(a)) - float(np.mean(b))
    return out


def load_p4(m):
    rows, seen = [], set()
    for p in sorted(glob.glob(f"outputs/phase_p/p4/run_{m}*.jsonl")):
        for r in RB.load_jsonl(p):
            if r.get("key") in seen or not r.get("eligible"):
                continue
            seen.add(r.get("key"))
            rows.append(r)
    return rows


def dep_value(native, dep, ctls):
    """control-minus-relevant (P3 sign) and the two components vs native; ctls = list of control-capped margins."""
    c = [x for x in ctls if x is not None]
    if dep is None or not c:
        return {}
    o = dict(dep=float(np.mean(c)) - dep, rel_minus_native=dep - native if native is not None else None,
             ctl_minus_native=float(np.mean(c)) - native if native is not None else None)
    return o


def dependence_rows(m, which):
    """-> list of dict(base, stratum, kind, r, k, source, valid, dep, rel_minus_native, ctl_minus_native)."""
    import q3_core as C
    out = []
    D = RB.NATIVE[m][-1]
    # P3 (D, 1)
    try:
        import p3_stats
        for r in p3_stats.load(m):
            if not r.get("eligible") or r.get("split") != which or r.get("kind") != "synthetic":
                continue
            v = p3_stats.world_values(r)
            if "control_minus_relevant_KV" in v:
                out.append(dict(base=r["base"], stratum=r["stratum"], r=D, k=1, source="P3 rel_KV / ctl_KV",
                                valid=not r.get("pa_gate_override", False), dep=v["control_minus_relevant_KV"],
                                rel_minus_native=v.get("relevant_minus_native_KV"),
                                ctl_minus_native=v.get("control_minus_native_KV")))
    except Exception as e:  # noqa: BLE001
        print(f"[r5] P3 rows {m} unavailable: {e!r}", flush=True)
    # Q3 spans (D, prev)
    for r in C.load_jsonl(f"{C.OUT}/spans_{m}_{which}.jsonl"):
        if not r.get("ok"):
            continue
        d = dep_value(r.get("native"), r.get("dep_kv"), [c.get("m") for c in r.get("ctl_kv") or []])
        if d:
            out.append(dict(base=r["base"], stratum=r["stratum"], r=r["b"], k=r["a"], source="Q3 spans",
                            valid=bool(r.get("valid")), **d))
    # RB extension (r < D)
    for r in RB.load_jsonl(f"{RB.OUT}/r5_spans_{m}_{which}.jsonl"):
        if not r.get("ok"):
            continue
        ctl = r.get("ctl_kv") or []
        d = dep_value(r.get("native"), r.get("dep_kv"), [c.get("m") for c in ctl])
        if d:
            out.append(dict(base=r["base"], stratum=r["stratum"], r=r["r"], k=r["a"], source="R5 extension",
                            valid=bool(r.get("valid")), **d))
        if r.get("a") != 1:
            d1 = dep_value(r.get("native"), r.get("dep1_kv"), [c.get("m1") for c in ctl])
            if d1:
                out.append(dict(base=r["base"], stratum=r["stratum"], r=r["r"], k=1, source="R5 extension",
                                valid=bool(r.get("valid")), **d1))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=RB.NB)
    a = ap.parse_args(argv)
    MV, DP, cov = [], [], []
    for m in ("dory", "ouro"):
        P4 = load_p4(m)
        for split in ("blind", "dev"):
            for kind in ("synthetic", "natural"):
                R = [r for r in P4 if r.get("split") == split and r.get("kind") == kind]
                cov.append(dict(analysis="R5-movement", model=m, split=split, kind=kind, p4_items=len(R)))
                if not R:
                    continue
                Dm = R[0]["D"]
                B = RB.Boot({r["base"]: r["stratum"] for r in R}, b=a.boot)
                for p in range(1, Dm):
                    X = [dict(base=r["base"], **p4_item_pass(r, p)) for r in R]
                    for k in ("kdp", "vdp", "kd1", "vd1", "attn", "disp", "swap_dm", "swap_js"):
                        for suf in ("par", "ctl", "diff"):
                            r_ = B.mean(RB.base_mean(X, f"{k}_{suf}"))
                            if r_["n"]:
                                MV.append(dict(model=m, split=split, kind=kind, D=Dm, pass_from=p, pass_to=p + 1,
                                               measure=k, unit=suf, runtime=R[0].get("runtime"), **r_))
        for split in ("blind", "dev"):
            rows = dependence_rows(m, split)
            cells = sorted({(x["r"], x["k"], x["source"]) for x in rows})
            cov.append(dict(analysis="R5-dependence", model=m, split=split, kind="synthetic", cells=len(cells),
                            rows=len(rows)))
            if not rows:
                continue
            B = RB.Boot({x["base"]: x["stratum"] for x in rows}, b=a.boot)
            for (r, k, src) in cells:
                for valid in (True, False):
                    L = [x for x in rows if (x["r"], x["k"], x["source"]) == (r, k, src) and x["valid"] == valid]
                    if not L:
                        continue
                    for mt in ("dep", "rel_minus_native", "ctl_minus_native"):
                        r_ = B.mean(RB.base_mean(L, mt))
                        if r_["n"]:
                            DP.append(dict(model=m, split=split, kind="synthetic", reader_depth=r, cap_k=k,
                                           cell=f"M({r},{k})", source=src,
                                           status="available" if valid else "diagnostic (gate not passed)",
                                           measure=mt, **r_))
    cov.append(dict(analysis="R5", model="tml", note="unavailable: no validated TML intervention / hook path"))
    RB.wcsv(f"{RB.RRB}/r5_movement.csv", MV, "unavailable: no P4 rows yet (outputs/phase_p/p4/run_*.jsonl)")
    RB.wcsv(f"{RB.RRB}/r5_dependence.csv", DP, "unavailable: no P3 / Q3-spans / R5-extension rows yet")
    RB.wcsv(f"{RB.RRB}/r5_coverage.csv", cov)
    plot(MV, f"{RB.RRB}/r5_movement.png")
    print(f"[r5] movement rows {len(MV)} dependence rows {len(DP)}", flush=True)
    return dict(MV=MV, DP=DP, cov=cov)


def plot(MV, path):
    sel = [r for r in MV if r["split"] == "blind" and r["kind"] == "synthetic" and r["unit"] in ("par", "ctl")]
    if not sel:
        return
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:  # noqa: BLE001
        return
    models = sorted({r["model"] for r in sel})
    mts = ("kdp", "vdp", "attn", "swap_dm")
    fig, ax = plt.subplots(len(models), len(mts), figsize=(4 * len(mts), 3 * len(models)), squeeze=False)
    for i, m in enumerate(models):
        for j, mt in enumerate(mts):
            for u, c in (("par", "#d62728"), ("ctl", "#7f7f7f")):
                R = sorted([r for r in sel if r["model"] == m and r["measure"] == mt and r["unit"] == u],
                           key=lambda r: r["pass_to"])
                if R:
                    ax[i][j].plot([r["pass_to"] for r in R], [r["estimate"] for r in R], marker="o", color=c,
                                  label="parents" if u == "par" else "matched control")
            ax[i][j].set_title(f"{m}: {mt}")
            ax[i][j].set_xlabel("pass")
    ax[0][0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    main()
