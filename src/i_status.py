"""Phase I run status -> results/phase_i/STATUS.md, coverage.csv, costs.csv (CPU; safe while lanes run).

Lane states: completed = '[i] TAG all done' logged (task exit codes listed); running = assigned to a live allocation;
queued = waiting for dependencies or a GPU (never reported as completed). Coverage counts unique keys on disk.
"""
import collections
import glob
import json
import os
import re
import subprocess
import time

from i_common import GEN, RES, load_jsonl

LOG = "outputs/phase_i/logs"


def file_keys(path):
    ks = set()
    if os.path.exists(path):
        for l in open(path):
            m = re.search(r'"key": "([0-9a-f]+)"', l[:200])
            if m:
                ks.add(m.group(1))
    return ks


def main():
    os.makedirs(RES, exist_ok=True)
    cfg = json.load(open("script/lanes_i.json"))
    st = json.load(open(f"{LOG}/dispatch_i.json")) if os.path.exists(f"{LOG}/dispatch_i.json") else {}
    main_log = open(f"{LOG}/i.log").read() if os.path.exists(f"{LOG}/i.log") else ""
    q = subprocess.run("squeue -u $USER -h -o '%A %j %T %M %L %b'", shell=True, capture_output=True, text=True).stdout
    live = {l.split()[0]: l for l in q.splitlines()}
    rows, cost = [], []
    for L in cfg["lanes"]:
        t = L["tag"]
        s = st.get(t, {})
        done = f"[i] {t} all done" in main_log
        exits = re.findall(rf"\[i\] {re.escape(t)} task '([^']*)' attempt (\d) exit=(\d+)", main_log)
        failed = [f"{x[0].split()[0]}:{x[2]}" for x in exits if x[2] != "0"]
        state = "completed" if done else ("running" if s.get("job") in live else "queued")
        if not done and s and s.get("job") not in live:
            state = "queued (allocation ended, will relaunch)"
        last = ""
        rl = f"{LOG}/run_{t}.log"
        if os.path.exists(rl):
            ls = [x for x in open(rl).read().splitlines() if x.startswith("[")]
            last = ls[-1][:110] if ls else ""
        gh = sum(float(x) for x in re.findall(r"gpu_hours=([\d.]+)", open(rl).read())) if os.path.exists(rl) else 0
        mem = 0
        gf = f"{LOG}/gpu_{t}.csv"
        if os.path.exists(gf):
            for l in open(gf):
                p = l.split(",")
                if len(p) >= 2:
                    mem = max(mem, int(re.sub(r"\D", "", p[1]) or 0))
        up = re.search(rf"\[i\] {re.escape(t)} server up (\S+) gpu\d+ port \d+ (.+)", main_log)
        fin = re.search(rf"\[i\] {re.escape(t)} all done (.+)", main_log)
        rows.append(dict(lane=t, status=state, job=s.get("job", ""), launches=s.get("n_launch", ""), started=s.get("t", ""),
                         failed_tasks=";".join(failed), last=last))
        cost.append(dict(lane=t, job=s.get("job", ""), node=up.group(1) if up else "", server_up=up.group(2) if up else "",
                         finished=fin.group(1) if fin else "", runner_gpu_hours=round(gh, 3), peak_mem_mib=mem))
    # coverage: targets per output family
    cov = []
    T = {"i8": 900, "mc8192_i6": 500 * 5 * 3, "direct": None}
    for f in sorted(glob.glob(f"{GEN}/*.jsonl")):
        n = len(file_keys(f))
        name = os.path.basename(f)[:-6]
        cov.append(dict(file=name, unique_keys=n))
    by = collections.Counter()
    for f in sorted(glob.glob(f"{GEN}/i8_*.jsonl")):
        for r in load_jsonl(f):
            by[(r["model"], r["P"], r["seed"])] += 1
    i8cov = [dict(lane="i8", model=m, depth=P, seed=s, done=n, target=900) for (m, P, s), n in sorted(by.items())]
    from i_common import wcsv
    wcsv(f"{RES}/coverage.csv", i8cov + [dict(lane="file", file=c["file"], done=c["unique_keys"]) for c in cov])
    wcsv(f"{RES}/costs.csv", cost)
    tot_gh = sum(c["runner_gpu_hours"] for c in cost)
    with open(f"{RES}/STATUS.md", "w") as fh:
        fh.write(f"# Phase I status — {time.strftime('%Y-%m-%d %H:%M %Z')}\n\n")
        fh.write(f"Lanes: {sum(r['status'] == 'completed' for r in rows)} completed / {sum(r['status'] == 'running' for r in rows)} running / "
                 f"{sum(r['status'].startswith('queued') for r in rows)} queued of {len(rows)}. Runner GPU-hours so far: {tot_gh:.1f} "
                 f"(excludes server start-up). Concurrent Phase I GPU cap: {cfg.get('cap')}.\n\n")
        fh.write("completed = '[i] TAG all done' logged; running = live Slurm allocation; queued = waiting for dependencies or a "
                 "free GPU (never reported as completed). Failed task exits are listed; every runner resumes by key.\n\n")
        fh.write("| lane | status | job | launches | started | failed task exits | last progress |\n|---|---|---|---|---|---|---|\n")
        for r in rows:
            fh.write(f"| {r['lane']} | {r['status']} | {r['job']} | {r['launches']} | {r['started']} | {r['failed_tasks']} | {r['last']} |\n")
        fh.write("\n## I8 trajectories (target 900 per model x depth x seed)\n\n| model | depth | seed | done |\n|---|---|---|---|\n")
        for c in i8cov:
            fh.write(f"| {c['model']} | {c['depth']} | {c['seed']} | {c['done']} |\n")
        fh.write("\n## Output files (unique keys)\n\n| file | keys |\n|---|---|\n")
        for c in cov:
            fh.write(f"| {c['file']} | {c['unique_keys']} |\n")
        fh.write("\n## Allocations\n\n```\n" + q + "```\n\n## Resume\n\nAll runners skip existing keys. `bash script/phase_i.sh resume` "
                 "(re-submits the dispatcher job if it is not queued; it relaunches unfinished lanes). Lane commands: "
                 "`script/lanes_i.json`.\n")
    print(open(f"{RES}/STATUS.md").read()[:1500])


if __name__ == "__main__":
    main()
