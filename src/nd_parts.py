"""Phase N lane D: validation part (gate rows for N3/N4) -> results/phase_n/validation_parts/n3_n4.csv.
  PYTHONPATH=src python src/nd_parts.py
"""
import glob
import json
import os

from jkl_common import wcsv

TH = {"hook_vs_unhooked_max": ("==0", lambda v: v == 0), "zero_noise_max": ("==0", lambda v: v == 0),
      "future_state_max": ("==0", lambda v: v == 0), "future_tap_max": ("==0", lambda v: v == 0),
      "future_edit_max": ("==0", lambda v: v == 0), "rerun_max": ("==0", lambda v: v == 0),
      "head_logits_max": ("<1e-5", lambda v: v < 1e-5), "final_tap_max": ("<1e-5", lambda v: v < 1e-5),
      "full_replay_js_max": ("<1e-6", lambda v: v < 1e-6), "gap_rel_err_max": ("<1e-3", lambda v: v < 1e-3),
      "decomp_sum_max": ("report", lambda v: True),
      "branch_vs_oneshot_max": ("<=0.1", lambda v: v <= .1), "branch_vs_oneshot_median": ("<=0.02", lambda v: v <= .02),
      "branch_repeat_max": ("==0", lambda v: v == 0), "chunked_vs_oneshot_lp_max": ("report", lambda v: True)}


def main():
    rows = []
    for lane, pat in (("n4", "outputs/phase_n/n4/gate_*.json"), ("n3", "outputs/phase_n/n3/gate_*.json")):
        for f in sorted(glob.glob(pat)):
            g = json.load(open(f))
            for k, (th, ok) in TH.items():
                if g.get(k) is not None:
                    rows.append(dict(model=g["model"], variant=f"{lane}_fp32_hooks" if lane == "n4" else f"{lane}_branch_cache",
                                     depth=";".join(map(str, g.get("depths") or [])) or "dense", metric=k, value=g[k],
                                     threshold=th, passes=bool(ok(g[k])), source=f))
            rows.append(dict(model=g["model"], variant=lane, depth=";".join(map(str, g.get("depths") or [])) or "dense",
                             metric="gate_pass", value=g["gate_pass"], threshold="all", passes=g["gate_pass"], source=f))
    os.makedirs("results/phase_n/validation_parts", exist_ok=True)
    wcsv("results/phase_n/validation_parts/n3_n4.csv", rows)
    print(len(rows), "rows")


if __name__ == "__main__":
    main()
