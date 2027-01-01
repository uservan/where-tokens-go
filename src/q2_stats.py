"""Phase Q2 statistics (lane QA): direction versus size of the depth update over the SAME interval as the gain.

Native part (every model, every unit; from Q1 records): per adjacent native interval a->b at the pre-mention query
  JS_ab   next-token Jensen-Shannon between depths (top-256 + tail bucket; a lower bound when tails are non-negligible,
          tail mass reported), entropies H_a / H_b, signed margin increment g_ab and its token split (first diverging
          token vs the rest; sequence gains are never attributed to one vector).
State part (Dory / Ouro heavy units with gated HF readout; from q2_run): final normalized state at the query and at
  the first diverging position: cosine distance, relative L2 ||z_b - z_a|| / ||z_a||, update angle, alignment
  cos(dvec, z_b - z_a) with the correct-minus-foil head direction, and the algebraic check
  g_token = dvec . (z_b - z_a) vs the change of the readout logit gap (max error reported; not causal evidence).
Dev-frozen thresholds: motion (relative L2 at the query) and JS quartiles per model x interval are computed on dev
  only and frozen to results/phase_q/q2/quartiles_dev.json the first time dev is complete; blind units are then
  classed low (<= q25) / middle / high (>= q75). Gain categories: gain / loss / within repeat noise, where the noise
  band is the dev within-repeat |d margin| 95th percentile at a plus at b. Quadrants = motion class x JS class (middle
  sites kept as 'middle'), crossed with gain categories. Continuous tie-aware Spearman (JS and motion vs g and |g|),
  raw and within matched cells (prefix-length tercile x candidate type x shallow-entropy tercile x initial-margin
  tercile, cells >= 8 units, n-weighted mean), per-base bootstrap CI. Tiny updates: share of g > 0 and mean g among
  low-JS (and low-motion) blind units.
Outputs: results/phase_q/q2/{native.csv, quadrants.csv, spearman.csv, state.csv, head_check.csv, tiny.csv,
         quartiles_dev.json}
  .venv/bin/python src/q2_stats.py
"""
import collections
import json
import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q_common import DEPTHS, MAN, OUT, RES, key, load_jsonl, load_rows, unit_id  # noqa: E402
from q_stats import Boot, base_mean, js_bucketed, spearman  # noqa: E402
from q1_stats import usable_depths  # noqa: E402
from jkl_common import wcsv  # noqa: E402

QFILE = f"{RES}/q2/quartiles_dev.json"
B_SP = 10000


def ctype(v):
    v = str(v).strip().lower()
    if v in ("true", "false"):
        return "bool"
    if re.fullmatch(r"-?[\d.,/]+", v):
        return "number"
    return "state" if len(v) > 12 else "word"


def native_sites(m, split):
    """-> {(uid, a, b): dict} from Q1 rows."""
    D, meta = {}, {}
    for P in usable_depths(m):
        for r in load_rows("q1", "q1", m, P):
            if r["split"] != split:
                continue
            u = unit_id(r["qid"], r["world"])
            D.setdefault(P, {})[u] = r
            meta[u] = r
    ds = sorted(D)
    out = {}
    for a, b in zip(ds, ds[1:]):
        for u in D[a]:
            if u not in D[b]:
                continue
            ra, rb = D[a][u]["pre"], D[b][u]["pre"]
            ma = sum(ra["value"]["lp"]) - sum(ra["foil"]["lp"])
            mb = sum(rb["value"]["lp"]) - sum(rb["foil"]["lp"])
            js, oa, ob = js_bucketed(ra["query"]["top"], rb["query"]["top"])
            Ha = ra["query"].get("H_exact") or ra["query"]["H_topk"]
            Hb = rb["query"].get("H_exact") or rb["query"]["H_topk"]
            gd = None
            if ra.get("div") and rb.get("div"):
                gd = (rb["div"]["v_lp"] - rb["div"]["f_lp"]) - (ra["div"]["v_lp"] - ra["div"]["f_lp"])
            rep = [x.get("repeat") for x in (ra, rb)]
            out[(u, a, b)] = dict(uid=u, a=a, b=b, g=mb - ma, m_a=ma, js=js, tail=max(oa, ob), H_a=Ha, H_b=Hb, dH=Hb - Ha,
                                  g_div=gd, g_rest=None if gd is None else (mb - ma) - gd, n_prefix=ra["n_prefix"],
                                  ctype=ctype(meta[u]["value"]), base=meta[u]["base"], stratum=meta[u]["stratum"],
                                  synthetic=meta[u]["synthetic"],
                                  rep_a=None if not rep[0] else abs((sum(rep[0]["value"]) - sum(rep[0]["foil"])) - ma),
                                  rep_b=None if not rep[1] else abs((sum(rep[1]["value"]) - sum(rep[1]["foil"])) - mb))
    return out


def state_sites(m):
    """-> {(uid, a, b): dict} from q2_run state rows + vectors (heavy units only)."""
    import glob
    rows = []
    for p in sorted(glob.glob(f"{OUT}/q2/state_{m}*.jsonl")):
        rows += load_jsonl(p)
    out = {}
    for r in rows:
        ds = r["depths"]
        f = f"{OUT}/q2/vec/{m}/{r['key']}.npz"
        if not os.path.exists(f):
            continue
        V = np.load(f)
        u = unit_id(r["qid"], r["world"])
        for a, b in zip(ds, ds[1:]):
            za, zb = V[f"zq_{a}"].astype(np.float64), V[f"zq_{b}"].astype(np.float64)
            dz = zb - za
            cos = float(za @ zb / (np.linalg.norm(za) * np.linalg.norm(zb) + 1e-30))
            s = dict(uid=u, a=a, b=b, split=r["split"], cosdist=1 - cos, angle=math.degrees(math.acos(max(-1, min(1, cos)))),
                     rel_l2=float(np.linalg.norm(dz) / (np.linalg.norm(za) + 1e-30)))
            pa, pb = r["per_depth"][str(a)], r["per_depth"][str(b)]
            if "dvec" in V.files and f"zd_{a}" in V.files:
                dv = V["dvec"].astype(np.float64)
                dd = V[f"zd_{b}"].astype(np.float64) - V[f"zd_{a}"].astype(np.float64)
                proj = float(dv @ dd)
                s.update(g_token_proj=proj, g_token_gap=pb["logit_gap"] - pa["logit_gap"], g_token_lp=pb["lp_gap"] - pa["lp_gap"],
                         head_err=abs(proj - (pb["logit_gap"] - pa["logit_gap"])),
                         align=float(dv @ dd / (np.linalg.norm(dv) * np.linalg.norm(dd) + 1e-30)),
                         rel_l2_div=float(np.linalg.norm(dd) / (np.linalg.norm(V[f"zd_{a}"]) + 1e-30)))
            out[(u, a, b)] = s
    return out


def quartiles(vals):
    v = np.asarray([x for x in vals if x is not None and np.isfinite(x)], float)
    if len(v) < 8:
        return None
    return dict(q25=float(np.percentile(v, 25)), q75=float(np.percentile(v, 75)), n=int(len(v)))


def cls(x, q):
    if x is None or q is None:
        return "unclassified"
    return "low" if x <= q["q25"] else "high" if x >= q["q75"] else "middle"


def tercile_edges(v):
    v = np.asarray([x for x in v if x is not None], float)
    return np.percentile(v, [100 / 3, 200 / 3]) if len(v) >= 3 else None


def matched_spearman(S, xk, yk):
    """n-weighted mean Spearman within matched cells (prefix length x type x shallow entropy x initial margin)."""
    e = {k: tercile_edges([s[k] for s in S]) for k in ("n_prefix", "H_a", "m_a")}
    cells = collections.defaultdict(list)
    for s in S:
        c = (s["ctype"],) + tuple(int(np.searchsorted(e[k], s[k])) if e[k] is not None else 0 for k in ("n_prefix", "H_a", "m_a"))
        cells[c].append(s)
    rs, ws = [], []
    for c, L in cells.items():
        if len(L) >= 8:
            r = spearman([s[xk] for s in L], [s[yk] for s in L])
            if r is not None:
                rs.append(r)
                ws.append(len(L))
    return (float(np.average(rs, weights=ws)), int(sum(ws)), len(rs)) if rs else (None, 0, 0)


def boot_spearman(S, xk, yk, b=B_SP, seed=417):
    """per-base cluster bootstrap of the raw Spearman (bases resampled within stratum; one draw per base)."""
    rng = np.random.default_rng(seed)
    x = np.asarray([s[xk] for s in S], float)
    y = np.asarray([s[yk] for s in S], float)
    pt = spearman(x, y)
    if pt is None:
        return None, None, None, None
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for i, s in enumerate(S):
        by[s["stratum"]][s["base"]].append(i)
    strata = [[np.asarray(v) for v in d.values()] for d in by.values()]
    bs = []
    for _ in range(b):
        idx = np.concatenate([groups[i] for groups in strata for i in rng.integers(0, len(groups), len(groups))])
        r = spearman(x[idx], y[idx])
        if r is not None:
            bs.append(r)
    bs = np.asarray(bs)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p = (1 + np.sum(np.abs(bs - pt) >= abs(pt))) / (len(bs) + 1)
    return pt, float(lo), float(hi), float(p)


def main():
    frozen = json.load(open(QFILE)) if os.path.exists(QFILE) else {}
    n_dev_expect = collections.Counter(u["synthetic"] for u in load_jsonl(f"{MAN}/q0_units.jsonl") if u["split"] == "dev")
    nat_rows, quad_rows, sp_rows, st_rows, hc_rows, tiny_rows = [], [], [], [], [], []
    newq = dict(frozen)
    for m in DEPTHS:
        dev = native_sites(m, "dev")
        blind = native_sites(m, "blind")
        sdev = state_sites(m) if m != "tml" else {}
        # ---- freeze dev quartiles / noise once dev is complete for every interval of this model
        ivs = sorted({(a, b) for (_, a, b) in list(dev) + list(blind)})
        for a, b in ivs:
            kq = f"{m}:{a}->{b}"
            S = [s for (u, x, y), s in dev.items() if (x, y) == (a, b)]
            complete = len(S) >= sum(n_dev_expect.values())
            if kq in frozen or not complete:
                continue
            St = [s for (u, x, y), s in sdev.items() if (x, y) == (a, b) and s["split"] == "dev"]
            noise_a = [s["rep_a"] for s in S if s["rep_a"] is not None]
            noise_b = [s["rep_b"] for s in S if s["rep_b"] is not None]
            newq[kq] = dict(js=quartiles([s["js"] for s in S]), motion=quartiles([s["rel_l2"] for s in St]) if St else None,
                            noise=(float(np.percentile(noise_a, 95)) + float(np.percentile(noise_b, 95))) if noise_a and noise_b else None,
                            n_dev=len(S), n_dev_state=len(St))
        for split, SS in (("dev", dev), ("blind", blind)):
            st = {k: v for k, v in sdev.items() if v["split"] == split}
            for kind in ("synthetic", "natural"):
                S_all = [s for s in SS.values() if s["synthetic"] == (kind == "synthetic")]
                if not S_all:
                    continue
                bases = {s["base"] for s in S_all}
                Bt = Boot(bases, {s["base"]: s["stratum"] for s in S_all})
                for a, b in sorted({(s["a"], s["b"]) for s in S_all}):
                    S = [s for s in S_all if (s["a"], s["b"]) == (a, b)]
                    lab = dict(model=m, kind=kind, set=split, interval=f"{a}->{b}")
                    bo = {s["uid"]: s["base"] for s in S}
                    for c in ("js", "tail", "H_a", "H_b", "dH", "g", "g_div", "g_rest"):
                        nat_rows.append(Bt.row(dict(lab, measure=c), base_mean({s["uid"]: s[c] for s in S}, bo)))
                    q = newq.get(f"{m}:{a}->{b}") or {}
                    for s in S:
                        k = (s["uid"], a, b)
                        s["rel_l2"] = st.get(k, {}).get("rel_l2")
                        s["js_cls"] = cls(s["js"], q.get("js"))
                        s["mot_cls"] = cls(s["rel_l2"], q.get("motion"))
                        nz = q.get("noise")
                        s["gcat"] = "unclassified" if nz is None else ("gain" if s["g"] > nz else "loss" if s["g"] < -nz else "within_noise")
                        s["abs_g"] = abs(s["g"])
                    cnt = collections.Counter((s["mot_cls"], s["js_cls"], s["gcat"]) for s in S)
                    for (mc, jc, gc), n in sorted(cnt.items()):
                        quad_rows.append(dict(lab, motion=mc, js=jc, gain=gc, units=n, share=round(n / len(S), 5),
                                              thresholds="dev-frozen" if f"{m}:{a}->{b}" in frozen else "dev (not yet frozen)"))
                    for xk in ("js", "rel_l2"):
                        for yk in ("g", "abs_g"):
                            SX = [s for s in S if s.get(xk) is not None]
                            if len(SX) < 8:
                                continue
                            pt, lo, hi, p = boot_spearman(SX, xk, yk, b=B_SP if split == "blind" else 1000)
                            mr, mn, mc = matched_spearman(SX, xk, yk)
                            sp_rows.append(dict(lab, x=xk, y=yk, n=len(SX), rho=pt, lo=lo, hi=hi, p=p, matched_rho=mr,
                                                matched_n=mn, matched_cells=mc))
                    for xk, c in (("js_cls", "low_js"), ("mot_cls", "low_motion")):
                        L = [s for s in S if s[xk] == "low"]
                        if L:
                            bo2 = {s["uid"]: s["base"] for s in L}
                            tiny_rows.append(Bt.row(dict(lab, subset=c, measure="share_g_pos"), base_mean({s["uid"]: float(s["g"] > 0) for s in L}, bo2)))
                            tiny_rows.append(Bt.row(dict(lab, subset=c, measure="mean_g"), base_mean({s["uid"]: s["g"] for s in L}, bo2)))
                    Sx = [(s, st[(s["uid"], a, b)]) for s in S if (s["uid"], a, b) in st]
                    if Sx:
                        bo3 = {s["uid"]: s["base"] for s, _ in Sx}
                        for c in ("cosdist", "rel_l2", "angle", "align", "g_token_proj", "g_token_gap", "rel_l2_div"):
                            st_rows.append(Bt.row(dict(lab, measure=c), base_mean({s["uid"]: t.get(c) for s, t in Sx}, bo3)))
                        he = [t["head_err"] for _, t in Sx if t.get("head_err") is not None]
                        rel = [abs(t["g_token_gap"] - t["g_token_lp"]) for _, t in Sx if t.get("g_token_gap") is not None]
                        cross = [abs(t["g_token_lp"] - s["g_div"]) for s, t in Sx if t.get("g_token_lp") is not None and s.get("g_div") is not None]
                        hc_rows.append(dict(lab, units=len(Sx), head_err_max=max(he) if he else None,
                                            head_err_median=float(np.median(he)) if he else None,
                                            logitgap_vs_lpgap_max=max(rel) if rel else None,
                                            hf_vs_native_gdiv_median=float(np.median(cross)) if cross else None,
                                            hf_vs_native_gdiv_p95=float(np.percentile(cross, 95)) if cross else None,
                                            passes=bool(he and max(he) < 1e-2)))
    os.makedirs(f"{RES}/q2", exist_ok=True)
    if newq != frozen:
        json.dump(newq, open(QFILE, "w"), indent=1)
    from i_boot import add_bh
    add_bh(sp_rows)
    wcsv(f"{RES}/q2/native.csv", nat_rows or [dict(note="no Q1 intervals yet")])
    wcsv(f"{RES}/q2/quadrants.csv", quad_rows or [dict(note="none")])
    wcsv(f"{RES}/q2/spearman.csv", sp_rows or [dict(note="none")])
    wcsv(f"{RES}/q2/state.csv", st_rows or [dict(note="no gated state captures yet")])
    wcsv(f"{RES}/q2/head_check.csv", hc_rows or [dict(note="no gated state captures yet")])
    wcsv(f"{RES}/q2/tiny.csv", tiny_rows or [dict(note="none")])
    print(f"[q2_stats] native={len(nat_rows)} quadrants={len(quad_rows)} spearman={len(sp_rows)} state={len(st_rows)}")


if __name__ == "__main__":
    main()
