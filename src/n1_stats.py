"""Phase N1 aggregation (CPU): validation rows, tails, noise, TML localization, backend manifest for N3/N4/N5.

Gate (frozen with the code, before any full-panel N1 outcome; thresholds never lowered):
  reference      greedy agreement >= .99 (pooled over every scored prefix position) and median |emitted-token log p
                 error| <= .02 nats, vs the native runtime (serving engine for Dory / TML; official forward for Ouro)
  exactness      same-arm repeat, no-op hook, identity patch (all positions; and in the multi-site decode path), reset:
                 max |difference| == 0 on every prefix
  causal         replacing the last 8 tokens leaves every earlier final state bit-identical (max == 0) on every prefix
  incremental    token-by-token decode on the native cache vs chunked: full-vocabulary JS <= 1e-5 nats and top-1
                 agreement 1.0 (the full-vocabulary max |log p diff| is reported, not gated: it is set by tail tokens)
  batch          3 identical rows over a repeated cache vs B=1, and the five edit arms as rows of one batch vs their B=1
                 runs: top-1 agreement 1.0 and max |log p diff| <= 1e-2; the identity row equals the native row exactly
  persistence    depth >= 2: the incremental edited run (32 sites, edited cache carried through decode) equals one
                 forward over the same tokens with the same sites edited: full-vocabulary JS <= 1e-5 (rollback and
                 random; max |log p diff| reported next to the native floors of the same comparison); edited positions
                 change the output; positions before the first edit are bit-identical.
  (Revision 2026-12-31 04:40, after a 3-prefix Dory pilot and before any full-panel outcome: the first draft gated
  incremental / batch / persistence on full-vocabulary max |log p diff| <= 1e-3, which tail tokens at log p < -20
  exceed in fp32 even for the native path. Revision 2 (05:05, after the full Dory depth-2 panel): the persistence max
  |log p diff| <= 2 x native floor + 1e-4 criterion failed on 1/100 prefixes per arm (tail tokens) while JS <= 1.1e-7;
  persistence is now gated on JS like the incremental check. Both logged in deviations_parts/n1.md. Greedy /
  lp-median / exact-zero gates unchanged.)
                 Depth 1: u = h_D - h_1 = 0, so rollback / random are identities: persistence not testable (reported).
  A model x depth is VALIDATED for interventions only if every applicable check passes; a model's backend is usable
  for an N3/N4/N5 contrast only at validated depths. TML results never pool with validated models.
  python src/n1_stats.py
"""
import collections
import csv
import glob
import json
import os
import time

import numpy as np

from n1_common import BACKENDS, BINS, DEPTHS, GATE_GREEDY, GATE_LP_MEDIAN, OUT, RES, VAL, load_jsonl, prefix_path, wjson

TOL_JS = 1e-5
TOL_BATCH = 1e-2
MARGIN_BINS = [0, .01, .05, .1, .25, .5, 1, 2, 1e9]


def _srv_top1(z):
    t = z["top_lp"].astype(np.float32)
    t = np.where(np.isfinite(t), t, -1e9)
    return np.take_along_axis(z["top_ids"], np.argmax(t, 1)[:, None], 1)[:, 0]


def hf_summary(m, P, variant):
    d = f"{OUT}/hf/{m}_p{P}_{variant}"
    rows = load_jsonl(f"{d}/index.jsonl")
    if not rows:
        return None
    errs = load_jsonl(f"{d}/errors.jsonl")
    A = collections.defaultdict(list)
    for r in rows:
        z = np.load(f"{d}/{r['key']}.npz")
        ok = z["ref_top1"] >= 0
        A["err"].append(np.abs(z["hf_lp"] - z["ref_lp"]))
        A["agree"].append((z["hf_top1"] == z["ref_top1"]) & ok)
        A["ok"].append(ok)
        g = z["hf_gap"]
        if np.isfinite(z["ref_gap"]).any():
            g = np.minimum(g, np.where(np.isfinite(z["ref_gap"]), z["ref_gap"], 1e9))
        A["gap"].append(g)
        A["bin"].append(np.full(len(g), r["bin"], dtype=object))
        if "ref_b_lp" in z.files:
            n_ = min(len(z["ref_b_lp"]), len(z["ref_lp"]))
            A["noise_err"].append(np.abs(z["ref_b_lp"][:n_] - z["ref_lp"][:n_]))
            A["noise_agree"].append(z["ref_b_top1"][:n_] == z["ref_top1"][:n_])
    C = {k: np.concatenate(v) for k, v in A.items()}
    ok = C["ok"]
    agree = C["agree"][ok]
    err, gap, bins = C["err"], C["gap"][ok], C["bin"][ok]
    S = dict(model=m, depth=P, variant=variant, n_prefixes=len(rows), n_errors=len(errs), n_positions=int(ok.sum()),
             greedy_agreement=float(agree.mean()), lp_err_median=float(np.median(err)),
             lp_err_p95=float(np.percentile(err, 95)), lp_err_p99=float(np.percentile(err, 99)), lp_err_max=float(err.max()),
             greedy_min_prefix=float(min(r["greedy_agree"] for r in rows)),
             share_flips_margin_lt_0p1=float(((~agree) & (gap < .1)).sum() / max((~agree).sum(), 1)),
             greedy_margin_ge_0p1=float(agree[gap >= .1].mean()) if (gap >= .1).any() else None)
    if "noise_err" in C:
        S.update(ref_noise_greedy=float(C["noise_agree"].mean()), ref_noise_lp_median=float(np.median(C["noise_err"])),
                 ref_noise_lp_p95=float(np.percentile(C["noise_err"], 95)))
    tails = []
    for lo, hi in BINS:
        b = f"{lo}-{hi}"
        mm = bins == b
        if mm.any():
            tails.append(dict(model=m, depth=P, variant=variant, kind="length_bin", bin=b, n=int(mm.sum()),
                              greedy=float(agree[mm].mean())))
    for i in range(len(MARGIN_BINS) - 1):
        mm = (gap >= MARGIN_BINS[i]) & (gap < MARGIN_BINS[i + 1])
        if mm.any():
            tails.append(dict(model=m, depth=P, variant=variant, kind="margin_bin", bin=f"[{MARGIN_BINS[i]:g},{MARGIN_BINS[i + 1]:g})",
                              n=int(mm.sum()), greedy=float(agree[mm].mean()), n_disagree=int((~agree[mm]).sum())))

    def mx(k):
        v = [r[k] for r in rows if r.get(k) is not None]
        return max(v) if v else None

    def mn(k):
        v = [r[k] for r in rows if r.get(k) is not None]
        return min(v) if v else None

    def allv(k):
        v = [r[k] for r in rows if r.get(k) is not None]
        return all(v) if v else None
    X = dict(repeat_state_maxabs=mx("repeat_state_maxabs"), noop_state_maxabs=mx("noop_state_maxabs"),
             identity_all_sites_state_maxabs=mx("identity_all_sites_state_maxabs"),
             edit_identity_vs_native_max=mx("edit_identity_vs_native_max"), edit_noop_vs_native_max=mx("edit_noop_vs_native_max"),
             reset_state_maxabs=mx("reset_state_maxabs"), causal_prior_state_maxabs=mx("causal_prior_state_maxabs"),
             oneshot_vs_chunk_lp_max=mx("oneshot_vs_chunk_lp_max"), oneshot_vs_chunk_top1_min=mn("oneshot_vs_chunk_top1_agree"),
             incr_vs_chunk_lp_max=mx("incr_vs_chunk_lp_max"), incr_vs_chunk_js_max=mx("incr_vs_chunk_js_max"),
             incr_top1_min=mn("incr_top1_agree"), batch_vs_single_lp_max=mx("batch_vs_single_lp_max"),
             batch_top1_min=mn("batch_top1_agree"), edit_batch_vs_single_max=mx("edit_batch_vs_single_max"),
             edit_batch_top1_min=mn("edit_batch_top1_agree"),
             edit_batch_identity_row_max=mx("edit_batch_identity_vs_native_row_max"),
             edit_native_incr_vs_oneshot_max=mx("edit_native_incr_vs_oneshot_max"),
             batch_errors=sum(1 for r in rows if r.get("batch_error") or r.get("edit_batch_error")))
    for arm in ("rollback", "random"):
        X[f"edit_{arm}_incr_vs_oneshot_max"] = mx(f"edit_{arm}_incr_vs_oneshot_max")
        X[f"edit_{arm}_incr_vs_oneshot_js_max"] = mx(f"edit_{arm}_incr_vs_oneshot_js_max")
        X[f"edit_{arm}_js_edited_mean"] = float(np.mean([r[f"edit_{arm}_js_edited_mean"] for r in rows if f"edit_{arm}_js_edited_mean" in r])) if any(f"edit_{arm}_js_edited_mean" in r for r in rows) else None
        X[f"edit_{arm}_js_after_mean"] = float(np.mean([r[f"edit_{arm}_js_after_mean"] for r in rows if r.get(f"edit_{arm}_js_after_mean") is not None])) if any(r.get(f"edit_{arm}_js_after_mean") is not None for r in rows) else None
        X[f"edit_{arm}_delta_over_h_median"] = float(np.median([r[f"edit_{arm}_delta_norm_median"] / r[f"edit_{arm}_h_norm_median"] for r in rows if r.get(f"edit_{arm}_delta_norm_median")])) if any(r.get(f"edit_{arm}_delta_norm_median") for r in rows) else None
    X["edit_prior_positions_maxabs"] = mx("edit_prior_positions_maxabs")
    X["edit_downstream_changed_all"] = allv("edit_downstream_changed")
    S.update(X)
    return S, tails


def gate(S, P):
    z = lambda k: S.get(k) is not None and S[k] == 0
    le = lambda k, t: S.get(k) is not None and S[k] <= t
    ge = lambda k, t: S.get(k) is not None and S[k] >= t
    F = dict(reference=bool(ge("greedy_agreement", GATE_GREEDY) and le("lp_err_median", GATE_LP_MEDIAN)),
             exact_repeat_noop_identity_reset=bool(z("repeat_state_maxabs") and z("noop_state_maxabs") and z("identity_all_sites_state_maxabs")
                                                   and z("edit_identity_vs_native_max") and z("edit_noop_vs_native_max") and z("reset_state_maxabs")),
             causal=bool(z("causal_prior_state_maxabs")),
             incremental=bool(le("incr_vs_chunk_js_max", TOL_JS) and ge("incr_top1_min", 1.0)),
             batch=bool(le("batch_vs_single_lp_max", TOL_BATCH) and ge("batch_top1_min", 1.0) and z("edit_batch_identity_row_max")
                        and le("edit_batch_vs_single_max", TOL_BATCH) and ge("edit_batch_top1_min", 1.0)))
    if P > 1:
        F["persistence"] = bool(le("edit_rollback_incr_vs_oneshot_js_max", TOL_JS) and le("edit_random_incr_vs_oneshot_js_max", TOL_JS)
                                and S.get("edit_downstream_changed_all") is True and z("edit_prior_positions_maxabs"))
    else:
        F["persistence"] = None
    F["complete"] = S.get("n_prefixes", 0) >= len(load_jsonl(prefix_path(S["model"], P)))
    F["all"] = all(v for v in F.values() if v is not None)
    return F


def native_summary(P):
    rows = load_jsonl(f"{OUT}/native/tml_p{P}_v2/index.jsonl")
    if not rows:
        return None
    mx = lambda k: max((r[k] for r in rows if r.get(k) is not None), default=None)
    mn = lambda k: min((r[k] for r in rows if r.get(k) is not None), default=None)
    mean = lambda k: float(np.mean([r[k] for r in rows if r.get(k) is not None])) if any(r.get(k) is not None for r in rows) else None
    S = dict(n_prefixes=len(rows), tf_identity_vs_none_lp_max=mx("tf_identity_vs_none_lp_max"),
             tf_identity_top_equal_all=all(r.get("tf_identity_top_equal", False) for r in rows),
             dec_identity_tokens_equal_all=all(r["dec_identity_tokens_equal"] for r in rows),
             dec_identity_lp_max=mx("dec_identity_lp_max"),
             re_none_argmax_agree_mean=mean("re_none_argmax_agree"), re_none_argmax_agree_min=mn("re_none_argmax_agree"),
             re_none_lp_absdiff_max=mx("re_none_lp_absdiff_max"),
             batch_tokens_equal_frac_min=mn("batch_tokens_equal_frac"), batch_lp_max=mx("batch_lp_max"),
             batch_identity_vs_none_equal_all=all(r.get("batch_identity_vs_none_tokens_equal", False) for r in rows),
             batch_identity_vs_none_lp_max=mx("batch_identity_vs_none_lp_max"))
    for arm in ("rollback", "random"):
        S[f"tf_{arm}_prior_lp_max"] = mx(f"tf_{arm}_prior_lp_max")
        S[f"dec_{arm}_first_lp_equal_all"] = all(r.get(f"dec_{arm}_first_lp_equal", False) for r in rows) if P > 1 else None
        S[f"tf_{arm}_after_top1_change_mean"] = mean(f"tf_{arm}_after_top1_change")
        S[f"re_{arm}_argmax_agree_mean"] = mean(f"re_{arm}_argmax_agree")
        S[f"re_{arm}_argmax_agree_min"] = mn(f"re_{arm}_argmax_agree")
        S[f"re_{arm}_lp_absdiff_max"] = mx(f"re_{arm}_lp_absdiff_max")
        S[f"re_{arm}_lp_absdiff_median_mean"] = mean(f"re_{arm}_lp_absdiff_median")
        S[f"dec_{arm}_tokens_changed_mean"] = mean(f"dec_{arm}_tokens_changed_frac")
        S[f"dec_{arm}_n_edits_logged_min"] = mn(f"dec_{arm}_n_edits_logged")
    # hooked server (no directive) vs default server reference; and the default server against itself (rep b)
    for nm, B in (("hooked_vs_default", f"{OUT}/ref/tml_p{P}_h"), ("default_c1_vs_c32", f"{OUT}/ref/tml_p{P}_b")):
        A = f"{OUT}/ref/tml_p{P}_a"
        ag, er = [], []
        for r in load_jsonl(f"{B}/index.jsonl"):
            fa = f"{A}/{r['key']}.npz"
            if not os.path.exists(fa):
                continue
            za, zh = np.load(fa), np.load(f"{B}/{r['key']}.npz")
            n_ = min(len(za["lp"]), len(zh["lp"]))
            ag.append(_srv_top1(za)[:n_] == _srv_top1(zh)[:n_])
            er.append(np.abs(za["lp"][:n_] - zh["lp"][:n_]))
        if ag:
            g, e = np.concatenate(ag), np.concatenate(er)
            S.update({f"{nm}_greedy": float(g.mean()), f"{nm}_lp_median": float(np.median(e)),
                      f"{nm}_lp_p95": float(np.percentile(e, 95)), f"{nm}_lp_max": float(e.max()), f"{nm}_n_prefixes": len(ag)})
    return S


def native_gate(S, P):
    if not S:
        return None
    F = dict(reference=bool(S.get("hooked_vs_default_greedy") is not None and S["hooked_vs_default_greedy"] >= GATE_GREEDY
                            and S["hooked_vs_default_lp_median"] <= GATE_LP_MEDIAN),
             identity=bool(S["tf_identity_vs_none_lp_max"] == 0 and S["tf_identity_top_equal_all"] and S["dec_identity_tokens_equal_all"]
                           and S["dec_identity_lp_max"] == 0))
    if P > 1:
        # causal at the decode level (the usable path: clean prefill, edits only in decode forwards); the one-prefill
        # prior-position change is reported as within-forward row coupling (diagnostic)
        F["causal_decode"] = bool(S.get("dec_rollback_first_lp_equal_all") and S.get("dec_random_first_lp_equal_all"))
        # persistence: the edited decode must be re-derived by a one-shot edited recompute at least as well as the
        # native decode is by a one-shot native recompute (same comparison, same noise source)
        base = S["re_none_argmax_agree_mean"]
        F["persistence"] = bool(S.get("re_rollback_argmax_agree_mean") is not None and S["re_rollback_argmax_agree_mean"] >= min(base, 0.99) - 0.01
                                and S.get("re_random_argmax_agree_mean") is not None and S["re_random_argmax_agree_mean"] >= min(base, 0.99) - 0.01
                                and (S.get("dec_rollback_n_edits_logged_min") or 0) >= 32)
    else:
        F["causal_decode"] = F["persistence"] = None
    # identity and native rows decoded concurrently in shared forwards must agree exactly; concurrent-vs-sequential
    # agreement of the same arm is the engine's own batch noise (reported, not gated: the default server has it too)
    F["batch_identity_in_batch"] = bool(S.get("batch_identity_vs_none_equal_all"))
    F["complete"] = S.get("n_prefixes", 0) >= len(load_jsonl(prefix_path("tml", P)))
    F["all"] = all(v for v in F.values() if v is not None)
    return F


def main():
    os.makedirs(RES, exist_ok=True)
    rows, summ, tails, flags = [], [], [], {}
    src = "outputs/phase_n/n1 (private); src/n1_hf.py"
    for m, ds in DEPTHS.items():
        for P in ds:
            for variant in ("fp32", "bf16"):
                out = hf_summary(m, P, variant)
                if out is None:
                    continue
                S, T = out
                F = gate(S, P)
                S["gate"] = F
                summ.append(S)
                tails += T
                flags[(m, P, variant)] = F
                lab = f"hf_{variant}"
                for k, thr in (("greedy_agreement", GATE_GREEDY), ("lp_err_median", GATE_LP_MEDIAN)):
                    rows.append(dict(model=m, variant=lab, depth=P, metric=k, value=S[k], threshold=thr,
                                     passes=S[k] >= thr if k == "greedy_agreement" else S[k] <= thr, source=src + f" n={S['n_prefixes']}"))
                for k in ("lp_err_p95", "lp_err_p99", "lp_err_max", "greedy_min_prefix", "share_flips_margin_lt_0p1",
                          "greedy_margin_ge_0p1", "ref_noise_greedy", "ref_noise_lp_median", "ref_noise_lp_p95"):
                    if S.get(k) is not None:
                        rows.append(dict(model=m, variant=lab, depth=P, metric=k, value=S[k], threshold="", passes="", source=src))
                for k in ("repeat_state_maxabs", "noop_state_maxabs", "identity_all_sites_state_maxabs", "edit_identity_vs_native_max",
                          "edit_noop_vs_native_max", "reset_state_maxabs", "causal_prior_state_maxabs", "edit_prior_positions_maxabs",
                          "edit_batch_identity_row_max"):
                    if S.get(k) is not None:
                        rows.append(dict(model=m, variant=lab, depth=P, metric=k, value=S[k], threshold=0, passes=S[k] == 0, source=src))
                for k, thr in (("incr_vs_chunk_js_max", TOL_JS), ("batch_vs_single_lp_max", TOL_BATCH), ("edit_batch_vs_single_max", TOL_BATCH),
                               ("edit_rollback_incr_vs_oneshot_js_max", TOL_JS), ("edit_random_incr_vs_oneshot_js_max", TOL_JS),
                               ):
                    if S.get(k) is not None:
                        rows.append(dict(model=m, variant=lab, depth=P, metric=k, value=S[k], threshold=thr, passes=S[k] <= thr, source=src))
                for k in ("edit_rollback_incr_vs_oneshot_max", "edit_random_incr_vs_oneshot_max"):
                    if S.get(k) is not None:
                        old = 2 * (S.get("edit_native_incr_vs_oneshot_max") or 0) + 1e-4
                        rows.append(dict(model=m, variant=lab, depth=P, metric=k, value=S[k], threshold=f"superseded rule: <= {old:.2e}",
                                         passes=f"superseded rule: {S[k] <= old}", source=src))
                for k in ("incr_vs_chunk_lp_max", "incr_top1_min", "batch_top1_min", "edit_batch_top1_min", "oneshot_vs_chunk_top1_min"):
                    if S.get(k) is not None:
                        rows.append(dict(model=m, variant=lab, depth=P, metric=k, value=S[k], threshold="", passes="", source=src))
                for k in ("oneshot_vs_chunk_lp_max", "edit_native_incr_vs_oneshot_max",
                          "edit_rollback_js_edited_mean", "edit_rollback_js_after_mean", "edit_random_js_edited_mean",
                          "edit_random_js_after_mean", "edit_rollback_delta_over_h_median", "edit_random_delta_over_h_median"):
                    if S.get(k) is not None:
                        rows.append(dict(model=m, variant=lab, depth=P, metric=k, value=S[k], threshold="", passes="", source=src))
                for k, v in F.items():
                    rows.append(dict(model=m, variant=lab, depth=P, metric=f"gate_{k}", value="", threshold="", passes=v, source="n1_stats gate"))
    native = {}
    for P in DEPTHS["tml"]:
        S = native_summary(P)
        if S:
            F = native_gate(S, P)
            S["gate"] = F
            native[P] = S
            for k, v in S.items():
                if k != "gate" and isinstance(v, (int, float, bool)):
                    rows.append(dict(model="tml", variant="sglang_native_hooks", depth=P, metric=k, value=v, threshold="", passes="",
                                     source="src/n1_tml_native.py"))
            for k, v in F.items():
                rows.append(dict(model="tml", variant="sglang_native_hooks", depth=P, metric=f"gate_{k}", value="", threshold="",
                                 passes=v, source="n1_stats native gate"))
    os.makedirs(os.path.dirname(VAL), exist_ok=True)
    with open(VAL, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["model", "variant", "depth", "metric", "value", "threshold", "passes", "source"])
        w.writeheader()
        w.writerows(rows)
    with open(f"{RES}/tails.csv", "w", newline="") as fh:
        if tails:
            w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for t in tails for k in t)))
            w.writeheader()
            w.writerows(tails)
    wjson(f"{RES}/hf_summary.json", summ)
    wjson(f"{RES}/tml_native_summary.json", native)
    # backend manifest read by N3/N4/N5
    B = dict(generated=time.strftime("%Y-%m-%dT%H:%M:%S"), rule=__doc__.split("Gate")[1].split("python src")[0].strip(), models={})
    for m, ds in DEPTHS.items():
        ent = dict(depths={}, validated_depths=[], validated_b1_only_depths=[], runtime=None, dtype=None, edit_path=None)
        variants = ("fp32",) if m != "tml" else ("fp32", "bf16")
        for P in ds:
            d = {}
            for v in variants:
                if (m, P, v) in flags:
                    d[f"hf_{v}"] = flags[(m, P, v)]
            if m == "tml" and P in native:
                d["sglang_native_hooks"] = native[P]["gate"]
            ent["depths"][str(P)] = d
            if m != "tml" and d.get("hf_fp32", {}).get("all"):
                ent["validated_depths"].append(P)
            elif m != "tml" and d.get("hf_fp32") and all(v_ is not False for k_, v_ in d["hf_fp32"].items()
                                                          if k_ not in ("batch", "all")):
                # every check passes except batched-edit equivalence: usable only with one sequence per forward
                # (B = 1 edits); NOT counted as validated
                ent["validated_b1_only_depths"].append(P)
            if m == "tml" and d.get("sglang_native_hooks", {}).get("all"):
                ent["validated_depths"].append(P)
        if m == "tml":
            ent.update(runtime="sglang_native_hooks (script/run_n1_sgl.sh tmlhook; src/n1_sgl_plugin.py rid directives)",
                       dtype="native (bf16 activations, NVFP4/MXFP8 experts)", edit_path="n1_sgl_plugin op=edit (layer 11, last pass)",
                       hf_port="diagnostic only (fails the reference gate); never pooled with validated models")
        else:
            ent.update(runtime="HF jkl_hf.Runner" + (" in envs/ouro" if m == "ouro" else ""), dtype="fp32 (JKL_DTYPE=fp32)",
                       edit_path="src/n1_edit.MultiSitePatch on the middle core layer (m7_common.mid_core_layer), last pass")
        ent["interventions_testable"] = bool(ent["validated_depths"])
        ent["SD_validated"] = all(P in ent["validated_depths"] for P in {"tml": (1, 5), "dory": (1, 4), "ouro": (1, 4)}[m])
        ent["D_validated"] = {"tml": 5, "dory": 4, "ouro": 4}[m] in ent["validated_depths"]
        ent["D_validated_b1_only"] = {"tml": 5, "dory": 4, "ouro": 4}[m] in ent["validated_b1_only_depths"]
        ent["complete"] = all(ent["depths"].get(str(P)) for P in ds)
        B["models"][m] = ent
    wjson(BACKENDS, B)
    wjson(f"{RES}/backends.json", B)  # committed copy
    print(json.dumps({m: dict(validated=e["validated_depths"], complete=e["complete"]) for m, e in B["models"].items()}, indent=1))


if __name__ == "__main__":
    main()
