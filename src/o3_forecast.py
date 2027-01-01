"""Phase O lane C throughput / cost forecast from the pilot (reporting only; no budget gate by user instruction 12:10).

Per model x reader depth: pilot O3 continuations (tokens, wall hours from the runner's 'done wall_hours=' line),
tokens per GPU-hour, mean generated tokens per continuation; projected GPU-hours per paired block (items in the block
x 5 arms x 2 seeds), for natural and synthetic blind blocks, and O2 seconds per item. Pilot batches are small, so
server throughput at full concurrency is underestimated (forecast is conservative).
  .venv/bin/python src/o3_forecast.py -> results/phase_o/o3/forecast.md, forecast.csv
"""
import collections
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o3_common import ARMS, DEPTHS, GEN, RES, SD, SEEDS, all_paths, assign_blocks, load_items, load_jsonl  # noqa: E402
from jkl_common import wcsv  # noqa: E402

LOGS = "outputs/phase_i/logs"
DONE = re.compile(r"\[o3 gen pilot (natural|synthetic) (\w+) d(\d)\] done wall_hours=([\d.]+) tokens=(\d+) jobs=(\d+)")
DONE2 = re.compile(r"\[o2 score pilot (\w+) d(\d)\] done wall_hours=([\d.]+) jobs=(\d+)")


def main():
    wall = collections.defaultdict(lambda: [0.0, 0, 0])
    o2 = {}
    for f in glob.glob(f"{LOGS}/run_oc_v_*.log"):
        for l in open(f, errors="replace"):
            m = DONE.search(l)
            if m and int(m.group(6)):
                w = wall[(m.group(2), int(m.group(3)))]
                w[0] += float(m.group(4))
                w[1] += int(m.group(5))
                w[2] += int(m.group(6))
            m = DONE2.search(l)
            if m and int(m.group(4)):
                o2[(m.group(1), int(m.group(2)))] = float(m.group(3)) * 3600 / int(m.group(4))
    items = load_items()
    blind = {k: [it for it in items if it["split"] == "blind" and it["synthetic"] == (k == "synthetic")] for k in ("natural", "synthetic")}
    blk = {k: collections.Counter(b for b, _ in assign_blocks(v).values()) for k, v in blind.items()}
    rows = []
    per = len(ARMS) * len(SEEDS)
    for m, ds in DEPTHS.items():
        for P in ds:
            recs = [r for p in all_paths("o3", m, P) for r in load_jsonl(p) if r.get("set") == "pilot"]
            h, tok, jobs = wall.get((m, P), (0.0, 0, 0))
            r = dict(model=m, depth=P, reader="S" if P == SD[m][0] else "D" if P == SD[m][1] else "mid",
                     pilot_continuations=len(recs), mean_new_tokens=round(sum(x["n_gen"] for x in recs) / len(recs), 1) if recs else None,
                     capped_share=round(sum(x["finish"] != "stop" for x in recs) / len(recs), 3) if recs else None,
                     pilot_wall_hours=round(h, 3), tokens_per_gpu_hour=round(tok / h) if h else None,
                     o2_sec_per_item=round(o2[(m, P)], 2) if (m, P) in o2 else None)
            for k in ("natural", "synthetic"):
                for b in sorted(blk[k]):
                    n = blk[k][b]
                    r[f"{k}_b{b}_items"] = n
                    r[f"{k}_b{b}_gpu_h"] = round(n * per * r["mean_new_tokens"] / r["tokens_per_gpu_hour"], 2) \
                        if r["tokens_per_gpu_hour"] and r["mean_new_tokens"] else None
            rows.append(r)
    os.makedirs(f"{RES}/o3", exist_ok=True)
    wcsv(f"{RES}/o3/forecast.csv", rows)
    L = ["# O3 / O2 throughput and cost forecast (lane C, from the pilot)", "",
         "Reporting only: by user instruction (2027-01-01 12:10) blind blocks are not budget-gated. Pilot batches are small,",
         "so native-server throughput at full concurrency is underestimated (conservative). GPU-hours per block =",
         f"items x {len(ARMS)} arms x {len(SEEDS)} seeds x mean new tokens / pilot tokens per GPU-hour.", "",
         "| model | depth | reader | pilot cont. | mean new tok | capped | tok / GPU-h | O2 s / item | " +
         " | ".join(f"nat b{b} GPU-h" for b in sorted(blk["natural"])) + " |",
         "|" + "---|" * (8 + len(blk["natural"]))]
    for r in rows:
        L.append(f"| {r['model']} | {r['depth']} | {r['reader']} | {r['pilot_continuations']} | {r['mean_new_tokens']} | "
                 f"{r['capped_share']} | {r['tokens_per_gpu_hour']} | {r['o2_sec_per_item']} | " +
                 " | ".join(str(r.get(f"natural_b{b}_gpu_h")) for b in sorted(blk["natural"])) + " |")
    tot = collections.defaultdict(float)
    for r in rows:
        if r["reader"] != "mid":
            for k, v in r.items():
                if k.endswith("_gpu_h") and v:
                    tot[k] += v
    L += ["", "Block items (natural): " + ", ".join(f"b{b}={n}" for b, n in sorted(blk["natural"].items())) +
          "; synthetic: " + ", ".join(f"b{b}={n}" for b, n in sorted(blk["synthetic"].items())),
          "", "Projected S + D GPU-hours over all models: " + ", ".join(f"{k.replace('_gpu_h', '')}={v:.1f}" for k, v in sorted(tot.items()))]
    open(f"{RES}/o3/forecast.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
