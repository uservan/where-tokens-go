"""O0 cost forecast per block (CPU) from measured Ouro throughput on the same runtime and task mix.

Rates (GPU-hours per job) come from the N2 Ouro lanes' own 'done wall_hours=... jobs=...' lines (outputs/phase_i/logs/
run_n2*_ouro*.log, the pilot of record: same code path, same items distribution) and, once O0 lanes have run, from the O0
lanes' lines (preferred, pooled). Jobs per block: writers = IDs x 1 per depth; continuations = live writers x 2 seeds per
reader, with the live fraction measured on N2 Ouro writers. Lane overhead: model load + startup per task (measured as
the gap between 'server up' and the first task end minus wall_hours; default 0.08 h). Worst case = 1.5 x forecast.
  python src/o0_forecast.py -> results/phase_o/o0/forecast.csv
"""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import o0_common as C0  # noqa: E402
from jkl_common import wcsv  # noqa: E402

LOG = "outputs/phase_i/logs"
OVERHEAD_H = 0.08
WORST = 1.5


def rates():
    """-> {(task, depth): (gpu_h_per_job, n_jobs, source)}"""
    acc = {}
    for f in sorted(glob.glob(f"{LOG}/run_n2*_ouro*.log")) + sorted(glob.glob(f"{LOG}/run_o0*.log")):
        src = "o0" if "/run_o0" in f else "n2"
        for l in open(f, errors="replace"):
            m = re.search(r"\[(?:n2|o0) (w|c) (\S+) ouro p(\d)\] done wall_hours=([\d.]+) tokens=\d+ jobs=(\d+)", l)
            if not m or m.group(2) == "pilot" and src == "n2" or int(m.group(5)) == 0:
                continue
            k = (m.group(1), int(m.group(3)))
            a = acc.setdefault(k, {"n2": [0.0, 0], "o0": [0.0, 0]})[src]
            a[0] += float(m.group(4))
            a[1] += int(m.group(5))
    out = {}
    for k, d in acc.items():
        src = "o0" if d["o0"][1] >= 40 else "n2"
        h, n = d[src]
        out[k] = (h / n, n, src)
    return out


def live_frac(P):
    W = C0.writers_union(P)
    return sum(C0.live(w) for w in W.values()) / max(1, len(W))


def main():
    R = rates()
    man = C0.load_manifest()
    rw = lambda P: R.get(("w", P), R.get(("w", 4)))[0] if ("w", P) in R or ("w", 4) in R else 0.005
    rc = lambda P: R[("c", P)][0] if ("c", P) in R else 0.013
    lf = {P: live_frac(P) for P in (1, 4)}
    lf[3] = lf.get(3) or live_frac(3) or lf[4]
    rows = []
    for b, ids in man["blocks"].items():
        n = len(ids)
        if b == "b0":
            jobs = {("c", 1): 60}
        elif b == "s20":
            jobs = {("w", 3): n, ("c", 1): round(n * lf[3] * 2), ("c", 4): round(n * lf[3] * 2)}
        else:
            jobs = {("w", 1): n, ("w", 4): n, ("c", 1): round(n * (lf[1] + lf[4]) * 2),
                    ("c", 4): round(n * (lf[1] + lf[4]) * 2)}
        h = sum(v * (rw(P) if t == "w" else rc(P)) for (t, P), v in jobs.items()) + OVERHEAD_H * len(jobs)
        rows.append(dict(block=b, n_ids=n, jobs=";".join(f"{t}{P}:{v}" for (t, P), v in jobs.items()),
                         forecast_gpu_h=round(h, 2), worst_case_gpu_h=round(h * WORST, 2)))
    rows.append(dict(block="pilot_ouro3", n_ids=64, jobs="w3:64",
                     forecast_gpu_h=round(64 * rw(3) + OVERHEAD_H, 2), worst_case_gpu_h=round((64 * rw(3) + OVERHEAD_H) * WORST, 2)))
    tot = sum(r["forecast_gpu_h"] for r in rows)
    rows.append(dict(block="TOTAL", n_ids="", jobs="", forecast_gpu_h=round(tot, 2), worst_case_gpu_h=round(tot * WORST, 2),
                     cap_gpu_h=C0.O0_CAP_GPU_H))
    for (t, P), (h, n, s) in sorted(R.items()):
        rows.append(dict(block=f"rate_{t}{P}", n_ids="", jobs=n, forecast_gpu_h=round(h, 5), worst_case_gpu_h="",
                         source=f"{s} lanes (GPU-h per job)"))
    rows.append(dict(block="live_fraction", jobs=";".join(f"p{k}:{v:.3f}" for k, v in sorted(lf.items()))))
    os.makedirs(C0.RES0, exist_ok=True)
    wcsv(f"{C0.RES0}/forecast.csv", rows)
    for r in rows:
        print(r)
    return rows


if __name__ == "__main__":
    main()
