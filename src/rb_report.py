"""Phase R lane RB: run R3-R6 statistics and write lane RB's parts for lane RA's report.

  PYTHONPATH=src .venv/bin/python src/rb_report.py [--boot 10000]
Writes results/phase_r/{primary_parts/rb.csv, validation_parts/rb.csv, verdict_parts/rb.md, coverage_parts/rb.csv}
and the per-analysis tables under results/phase_r/rb/. deviations_parts/rb.md is maintained by hand (timestamped).
Endpoint rows (descriptive; BH across model x endpoint within lane RB; no Holm for Phase R):
  R3-trans-<m>     final interval, JS difference WC - WW (do corrections come with larger distribution change?)
  R3-motion-<m>    late - early per-added-pass query update norm, all units (do updates shrink?)
  R4-dz-<m>        late - early per-pass displacement at the first diverging token
  R4-small-<m>     final interval, small-|dz| units: mean pre-softcap gap change (do small late updates still help?)
  R5-dep-<m>-<cell> relevant vs matched-irrelevant dependence (control-capped minus parent-capped margin) per cell
  R6-H-<m>, R6-R-<m>, R6-g-<m>   late - early per-pass H, R, g (validated Q3 cells)
status: available (blind, validated), interim (dev only), diagnostic (gate not passed), unavailable (no input).
"""
import argparse
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rb_common as RB  # noqa: E402

RUNTIME = {"tml": "tml_sglang_bf16_native (scores only)", "dory": "dory Q1 vLLM native + HF fp32 P0 backend",
           "ouro": "ouro official HF fp32 (Q1 uncached / P0 backend)"}


def prow(test, m, contrast, measure, r=None, status="unavailable", runtime=None):
    r = r or {}
    return dict(test=test, model=m, contrast=contrast, measure=measure, n=r.get("n", 0), estimate=r.get("estimate"),
                lo=r.get("lo"), hi=r.get("hi"), p=r.get("p"), status=status if r.get("n") else "unavailable",
                runtime=runtime or RUNTIME[m])


def pick(rows, split="blind", kind="synthetic", **kw):
    for r in rows:
        if r.get("split") == split and r.get("kind", "synthetic") == kind and all(r.get(k) == v for k, v in kw.items()):
            return r
    return None


def endpoint(rows, test, m, contrast, measure, **kw):
    r = pick(rows, "blind", **kw)
    if r and r.get("n"):
        return prow(test, m, contrast, measure, r, "available")
    r = pick(rows, "dev", **kw)
    if r and r.get("n"):
        return prow(test, m, contrast + " [dev only]", measure, r, "interim")
    return prow(test, m, contrast, measure)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=RB.NB)
    a = ap.parse_args(argv)
    args = ["--boot", str(a.boot)]
    import r3_stats
    import r4_stats
    import r5_stats
    import r6_stats
    R3 = r3_stats.main(args)
    R4 = r4_stats.main(args)
    R5 = r5_stats.main(args)
    R6 = r6_stats.main(args)
    P, V = [], []
    import q3_core as C
    for m in RB.MODELS:
        fin = C.FINAL[m]
        C3 = [r for r in R3["C"] if r["model"] == m]
        fl = [r for r in C3 if r.get("b") == max([x.get("b") or 0 for x in C3] or [0]) and r["contrast"] == "WC-WW"
              and r["metric"] == "js"]
        P.append(endpoint(fl, f"R3-trans-{m}", m, "final interval WC - WW", "query next-token JS (nats)"))
        el = [r for r in C3 if r["contrast"] == "late-early|all" and r["metric"] == "upd_pp"]
        P.append(endpoint(el, f"R3-motion-{m}", m, "late - early, all units", "per-pass ||z_b - z_a|| at the query"))
        if m == "tml":
            for t, c, ms in (("R4-dz", "late - early", "per-pass |dz| at first diverging token"),
                             ("R4-small", "final interval, small |dz|", "mean pre-softcap gap change"),
                             ("R6-H", "late - early", "per-pass H"), ("R6-R", "late - early", "per-pass R"),
                             ("R6-g", "late - early", "per-pass g")):
                P.append(prow(f"{t}-{m}", m, c + " (no validated TML HF / hook path)", ms))
            P.append(prow(f"R5-dep-{m}", m, "all cells (no validated TML intervention path)", "control - relevant capped margin"))
            continue
        E4 = [r for r in R4["E"] if r["model"] == m and r["measure"] == "late-early dz_pp"]
        P.append(endpoint(E4, f"R4-dz-{m}", m, "late - early", "per-pass |dz| at first diverging token"))
        S4 = [r for r in R4["SM"] if r["model"] == m and r["measure"] == "mean dgap_pre"]
        P.append(endpoint(S4, f"R4-small-{m}", m, f"final interval {fin[0]}->{fin[1]}, |dz|/|z_a| <= dev q25",
                          "mean pre-softcap gap change (nats)"))
        D5 = [r for r in R5["DP"] if r["model"] == m and r["measure"] == "dep"]
        cells = sorted({(r["reader_depth"], r["cap_k"], r["source"]) for r in D5})
        if not cells:
            P.append(prow(f"R5-dep-{m}", m, "all cells", "control - relevant capped margin"))
        for (rr, k, src) in cells:
            L = [r for r in D5 if (r["reader_depth"], r["cap_k"], r["source"]) == (rr, k, src)]
            avail = [r for r in L if r["status"] == "available"]
            row = endpoint(avail or L, f"R5-dep-{m}-M({rr},{k})", m, f"{src}: cap M({rr},{k})",
                           "control-capped minus parent-capped margin (P3 sign)")
            if not avail and row["status"] == "available":
                row["status"] = "diagnostic"
            P.append(row)
        E6 = [r for r in R6["EL"] if r["model"] == m and r.get("cells") == "validated"]
        for comp in ("H", "R", "g"):
            L = [r for r in E6 if r["measure"] == f"D_{comp}_pp"]
            c = f"late {L[0]['late']} - early {L[0]['early']} (per-pass)" if L else "late - early (per-pass)"
            P.append(endpoint(L, f"R6-{comp}-{m}", m, c, f"per-pass {comp}"))
    RB.finalize_bh(P)
    RB.wcsv(f"{RB.RES}/primary_parts/rb.csv", P)
    # validation
    for r in R4["ID"]:
        V.append(dict(model=r["model"], variant=f"R4 {r['split']} {r['kind']} {r['interval']}", depth=r["interval"],
                      metric="pre-softcap gap identity max |w.dz - dgap|", value=r["id_err_max"],
                      threshold="<= 1e-3 * max(1, |dgap|) per unit", passes=r["id_within_tol"] == r["units"],
                      source="outputs/phase_q/q2 (Q2 vectors)"))
        V.append(dict(model=r["model"], variant=f"R4 {r['split']} {r['kind']} {r['interval']}", depth=r["interval"],
                      metric="post-softcap minus pre-softcap gap change max (no softcap in head)",
                      value=r["post_minus_pre_max"], threshold="<= 1e-3", passes=(r["post_minus_pre_max"] or 0) <= 1e-3,
                      source="outputs/phase_q/q2"))
    for r in R6["ID"]:
        k = "HR_identity_max_abs_resid" if "HR_identity_max_abs_resid" in r else "dg_eq_dH_plus_dR_max_abs_resid"
        V.append(dict(model=r["model"], variant=f"R6 {r['split']} {r['cells']} {r['interval']}", depth=r["interval"],
                      metric=k, value=r[k], threshold="<= 1e-9", passes=r[k] is not None and r[k] <= 1e-9,
                      source="outputs/phase_q/q3 (Q3 grid)"))
    for r in R3["T"]:
        if r.get("ra_checked"):
            V.append(dict(model=r["model"], variant=f"R3 {r['split']} {r['kind']} {r['interval']}", depth=r["interval"],
                          metric="transition labels agree with lane RA", value=r["ra_agree"] / r["ra_checked"],
                          threshold="== 1", passes=r["ra_agree"] == r["ra_checked"], source="outputs/phase_r (lane RA)"))
    import json
    for m in ("dory", "ouro"):
        g = f"{RB.OUT}/r5_gate_{m}.json"
        if os.path.exists(g):
            s = json.load(open(g))
            V.append(dict(model=m, variant="R5 extension pilot (8 dev units)", depth=",".join(map(str, s.get("depths") or [])),
                          metric="identity / repeat / donor immutable / Q3 reproduction", value=s.get("identity_err_max"),
                          threshold="identity == 0, repeat == 0, immutable, q3 repro <= 1e-4", passes=s.get("gate_pass"),
                          source=g))
    if not V:
        V.append(dict(model="all", variant="-", depth="-", metric="no validation inputs yet", value=None, threshold=None,
                      passes=None, source="Q1 / Q2 / Q3 / P4 outputs pending"))
    RB.wcsv(f"{RB.RES}/validation_parts/rb.csv", V)
    RB.wcsv(f"{RB.RES}/coverage_parts/rb.csv", R3["cov"] + R4["cov"] + R5["cov"] + R6["cov"])
    verdict(P)
    return P


def verdict(P):
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    st = {}
    for r in P:
        st.setdefault(r["test"].split("-")[0], []).append(r)

    def lines(prefix):
        out = []
        for r in [x for x in P if x["test"].startswith(prefix)]:
            if r["status"] == "unavailable":
                out.append(f"- `{r['test']}` ({r['contrast']}; {r['measure']}): unavailable (input not yet produced)")
            else:
                out.append(f"- `{r['test']}` ({r['contrast']}; {r['measure']}): {r['estimate']} "
                           f"[{r['lo']}, {r['hi']}], n = {r['n']} bases, p = {r['p']}, BH q = {r.get('q_bh')}, {r['status']}")
        return out or ["- no rows"]
    txt = [f"<!-- lane RB, generated by src/rb_report.py at {now}; tables in results/phase_r/rb/ -->", "",
           "### R3", "Motion, update-norm ratio, JS and next-state margin by CC/CW/WC/WW, trajectory and start-state class "
           "(results/phase_r/rb/r3_*.csv). Falling motion alone does not establish a fixed point.", *lines("R3"), "",
           "### R4", "First diverging token: displacement norm vs alignment with the output-row difference; pre-softcap "
           "identity and post-softcap reported separately; ratios of sums above a predeclared repeat-noise floor "
           "(results/phase_r/rb/r4_*.csv). Algebraic decomposition, not causal evidence.", *lines("R4"), "",
           "### R5", "P4 K/V movement, attention mass and causal swaps over passes for parents vs matched controls; "
           "relevant vs matched-irrelevant dependence per reader depth and cap (results/phase_r/rb/r5_*.csv).",
           *lines("R5"), "",
           "### R6", "Q3 H / R per added pass, early vs late, identity D_g = D_H + D_R verified per unit "
           "(results/phase_r/rb/r6_*.csv). R includes coda and mixed-cache effects; no pure-local attribution.",
           *lines("R6"), "",
           "### Verdicts"]
    av = [r for r in P if r["status"] == "available"]
    if not av:
        txt.append("- No R3-R6 endpoint is available on blind data yet: every row above is interim, diagnostic or "
                   "unavailable. No conclusion about smaller updates vs less useful directions is drawn.")
    else:
        for r in av:
            sig = r.get("q_bh") is not None and r["q_bh"] < .05
            txt.append(f"- `{r['test']}`: estimate {r['estimate']} ({'BH q < .05' if sig else 'not distinguishable from 0 at BH .05'}); "
                       "descriptive, a non-significant late change is not evidence of saturation.")
    os.makedirs(f"{RB.RES}/verdict_parts", exist_ok=True)
    open(f"{RB.RES}/verdict_parts/rb.md", "w").write("\n".join(txt) + "\n")


if __name__ == "__main__":
    main()
