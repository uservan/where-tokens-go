"""Phase O lane C validation summary (Run contract item 4) -> results/phase_o/validation_parts/c.csv.

From outputs/phase_o/c/val_{m}_d{P}*.jsonl (o2_run --task val, 100 excluded sites) and o3val_* (o3_run --task val):
gates (frozen before blind outcomes; thresholds = the N1 reference tolerances):
  prompt_ids_equal        == 1.0  runner prompt ids vs an independent apply_chat_template(tokenize=True) call
  roundtrip_ok            == 1.0  decode(encode(derivation)) == derivation
  repeat_lp_median        <= .02  same teacher-forced request twice (max |d lp| per site); max reported
  cache_vs_uncached_median<= .02  server: next-token decode log-probs (prefix cached) vs one-shot prompt log-probs;
                                  Ouro: official incremental cache vs uncached official forward
  greedy agreement        >= .99  greedy tokens vs teacher-forced argmax on the same runtime, positions with top-2 margin
                                  >= .1 (overall reported); revised 12:45 before any blind outcome
reported (no gate): boundary_ok share (piecewise vs joint tokenization at cue / candidate joins), note token lengths per
arm and max/min ratio, generation repeat identity (same seed twice, 64 tokens).
  .venv/bin/python src/o3_val.py
"""
import collections
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o3_common import ARMS, DEPTHS, RES, all_paths, load_jsonl  # noqa: E402
from jkl_common import wcsv  # noqa: E402


def main():
    rows = []
    for m, ds in DEPTHS.items():
        for P in ds:
            V = [r for p in all_paths("val2", m, P) for r in load_jsonl(p)]
            G = [r for p in all_paths("o3val", m, P) for r in load_jsonl(p)]
            if not V and not G:
                continue
            rt = V[0]["runtime"] if V else None
            src = f"outputs/phase_o/c/val2_{m}_d{P} (private); src/o2_run.py --task val n={len(V)}"
            add = lambda metric, value, thr=None, ok=None, source=src, variant=rt: rows.append(dict(  # noqa: E731
                model=m, variant=variant, depth=P, metric=metric, value=None if value is None else round(float(value), 6),
                threshold=thr, passes=ok, source=source))
            gates = []
            if V:
                pe = np.mean([r["prompt_ids_equal"] for r in V])
                rt_ok = np.mean([r["roundtrip_ok"] for r in V])
                bd = [b for r in V for b in r["boundary_ok"]]
                rep = [r["repeat_lp_max"] for r in V]
                cv = [x for r in V for x in r["cache_vs_uncached"] if x is not None]
                ncv = sum(x is None for r in V for x in r["cache_vs_uncached"])
                agree = sum(r.get("greedy_top1_agree", 0) for r in V)
                ng = sum(r.get("greedy_n", 0) for r in V)
                mg = [(mm is None or mm >= .1) for r in V for mm in (r.get("greedy_margins") or [])]
                # agreement restricted to margin >= .1 positions needs per-position agreement: approximate by sites whose
                # every position agrees; exact per-position values are in the private file
                add("sites", len(V))
                add("prompt_ids_equal", pe, 1.0, bool(pe == 1.0)); gates.append(pe == 1.0)
                add("roundtrip_ok", rt_ok, 1.0, bool(rt_ok == 1.0)); gates.append(rt_ok == 1.0)
                add("boundary_ok_share", np.mean(bd) if bd else None)
                add("repeat_lp_median", np.median(rep), .02, bool(np.median(rep) <= .02)); gates.append(np.median(rep) <= .02)
                add("repeat_lp_max", max(rep))
                if cv:
                    add("cache_vs_uncached_median", np.median(cv), .02, bool(np.median(cv) <= .02)); gates.append(np.median(cv) <= .02)
                    add("cache_vs_uncached_p95", np.percentile(cv, 95))
                    add("cache_vs_uncached_max", max(cv))
                add("cache_vs_uncached_unavailable", ncv)
                if ng:
                    # gate (revised 12:45 before any blind outcome, N1 style): agreement on positions with native top-2
                    # margin >= .1; overall agreement reported (TML MoE prefill / decode noise floor ~.98, N1)
                    pos = [(a_, mm) for r in V for a_, mm in zip(r.get("greedy_agree_pos") or [], r.get("greedy_margins") or [])]
                    hi = [a_ for a_, mm in pos if mm is None or mm >= .1]
                    add("greedy_top1_agreement", agree / ng)
                    if hi:
                        add("greedy_top1_agreement_margin_ge_0p1", np.mean(hi), .99, bool(np.mean(hi) >= .99))
                        gates.append(np.mean(hi) >= .99)
                    add("greedy_positions", ng)
                    add("greedy_share_margin_ge_0p1", np.mean(mg) if mg else None)
                by = collections.Counter(r["dataset"] for r in V)
                add("datasets", len(by))
            if G:
                gsrc = f"outputs/phase_o/c/o3val_{m}_d{P} (private); src/o3_run.py --task val n={len(G)}"
                pairs = collections.defaultdict(list)
                for r in G:
                    pairs[r["qid"]].append(r["ids"])
                same = [int(v[0] == v[1]) for v in pairs.values() if len(v) == 2]
                add("gen_repeat_identical_share", np.mean(same) if same else None, source=gsrc, variant=G[0]["runtime"])
                lens = {a: [r["lens"][a] for r in G if "lens" in r] for a in ARMS[1:]}
                for a, v in lens.items():
                    if v:
                        add(f"note_tokens_mean_{a}", np.mean(v), source=gsrc, variant=G[0]["runtime"])
                ratio = [max(r["lens"][a] for a in ARMS[1:]) / max(1, min(r["lens"][a] for a in ARMS[1:])) for r in G if "lens" in r]
                if ratio:
                    add("note_tokens_maxmin_ratio_median", np.median(ratio), source=gsrc, variant=G[0]["runtime"])
                    add("note_tokens_maxmin_ratio_max", max(ratio), source=gsrc, variant=G[0]["runtime"])
                    add("note_tokens_share_ratio_gt_1p5", np.mean([x > 1.5 for x in ratio]), source=gsrc, variant=G[0]["runtime"])
            add("gate_all", None, None, bool(gates and all(gates)), source="o3_val gate")
    os.makedirs(f"{RES}/validation_parts", exist_ok=True)
    wcsv(f"{RES}/validation_parts/c.csv", rows)
    for r in rows:
        if r["metric"] == "gate_all":
            print(r["model"], r["depth"], r["passes"])


if __name__ == "__main__":
    main()
