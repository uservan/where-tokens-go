"""Phase M run status -> results/phase_m/{STATUS.md, coverage.csv, costs.csv} (CPU; safe while lanes run).

Lanes: every script/lanes_m*.json file (lane owners: lanes_m.json = M1-M6 hooks, lanes_m7.json = M7, lanes_m_tml.json =
TML validation diagnosis; any other lanes_m*.json is included as well). They run under the shared dispatcher
(script/dispatch_i.py, Slurm job wtgi_disp) and its single GPU cap. completed = '[i] TAG all done' logged (every task
exited 0); incomplete = a run ended with failed tasks (relaunched; runners resume by key); quarantined = launched
max_launch times; running = live step; queued = waiting for dependencies or a GPU. Queued work is never complete.
Allocated GPU-hours: sacct over every wtg_i_* holder since the Phase M start (idle included, shared with I/J-L lanes);
active GPU-hours: the runners' own gpu_hours= sums. CPU jobs (wtgm_*) are listed separately.
Coverage: unique keys per index / jsonl under outputs/phase_m/ (no ids or text are written to results/).
"""
import collections
import glob
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jkl_common import wcsv  # noqa: E402

LOG = "outputs/phase_i/logs"
RESM = "results/phase_m"
OUTM = "outputs/phase_m"
START = "2026-12-29T12:00:00"


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


def lane_files():
    return sorted(glob.glob("script/lanes_m*.json"))


def load_lanes():
    lanes = []
    for f in lane_files():
        try:
            c = json.load(open(f))
        except (json.JSONDecodeError, OSError):
            continue
        for L in c.get("lanes", []):
            lanes.append((L, os.path.basename(f)))
    return lanes


def nkeys(path):
    n, seen = 0, set()
    if os.path.exists(path):
        for l in open(path):
            try:
                k = json.loads(l).get("key")
            except (json.JSONDecodeError, AttributeError):
                continue
            if k and k not in seen:
                seen.add(k)
                n += 1
    return n


def allocated():
    out = sh(f"sacct -u $USER -S {START} -X -n -P -o JobID,JobName,State,ElapsedRaw,AllocTRES,NodeList")
    rows = []
    for l in out.splitlines():
        p = l.split("|")
        if len(p) < 6 or not (p[1].startswith("wtg_i_") or p[1].startswith("wtgm_")):
            continue
        g = re.search(r"gres/gpu=(\d+)", p[4])
        c = re.search(r"cpu=(\d+)", p[4])
        ng = int(g.group(1)) if g else 0
        el = int(p[3] or 0)
        rows.append(dict(job=p[0], name=p[1], state=p[2], node=p[5], gpus=ng, gpu_hours=round(ng * el / 3600, 3),
                         cpu_hours=round((int(c.group(1)) if c else 0) * el / 3600, 2)))
    return rows


def lane_rows():
    st = json.load(open(f"{LOG}/dispatch_i.json")) if os.path.exists(f"{LOG}/dispatch_i.json") else {}
    main_log = open(f"{LOG}/i.log").read() if os.path.exists(f"{LOG}/i.log") else ""
    steps = set(sh("squeue -s -u $USER -h -o '%j'").split())
    rows, cost = [], []
    for L, src in load_lanes():
        t = L["tag"]
        s = st.get(t, {})
        done = f"[i] {t} all done" in main_log
        inc = len(re.findall(rf"\[i\] {re.escape(t)} incomplete", main_log))
        exits = re.findall(rf"\[i\] {re.escape(t)} task '([^']*)' attempt (\d) exit=(\d+)", main_log)
        failed = collections.Counter(f"{x[0].split()[0]}:{x[2]}" for x in exits if x[2] != "0")
        if L.get("hold"):
            state = f"held ({L['hold']})"
        elif done:
            state = "completed"
        elif t in steps:
            state = "running"
        elif s.get("n_launch", 0) >= 6:
            state = "quarantined"
        elif inc:
            state = "incomplete (relaunch pending)"
        elif s:
            state = "queued (allocation ended, will relaunch)"
        else:
            state = "queued"
        rl = f"{LOG}/run_{t}.log"
        last, gh = "", 0.0
        if os.path.exists(rl):
            txt = open(rl, errors="replace").read()
            ls = [x for x in txt.splitlines() if x.startswith("[")]
            last = ls[-1][:110].replace("|", "/") if ls else ""
            gh = sum(float(x) for x in re.findall(r"gpu_hours=([\d.]+)", txt))
        rows.append(dict(lane=t, file=src, group=L.get("group", ""), status=state, job=s.get("job", ""),
                         host=s.get("host_type", ""), launches=s.get("n_launch", ""), started=s.get("t", ""),
                         after=",".join(L.get("after", [])), failed=";".join(f"{k}x{v}" for k, v in failed.items()),
                         last=last, cmd=L.get("cmd", "")))
        cost.append(dict(lane=t, file=src, job=s.get("job", ""), ngpu=L.get("ngpu", 0),
                         active_gpu_hours=round(gh * L.get("ngpu", 1), 3)))
    return rows, cost


def coverage():
    cov = []
    for f in sorted(glob.glob(f"{OUTM}/**/*.jsonl", recursive=True)):
        if "/logs/" in f:
            continue
        cov.append(dict(file=os.path.relpath(f, OUTM), unique_keys=nkeys(f)))
    tgt = f"{OUTM}/manifest/targets.json"  # optional {relative file: target} written by lane owners
    if os.path.exists(tgt):
        t = json.load(open(tgt))
        for c in cov:
            c["target"] = t.get(c["file"])
    return cov


def main():
    os.makedirs(RESM, exist_ok=True)
    rows, cost = lane_rows()
    alloc = allocated()
    cov = coverage()
    wcsv(f"{RESM}/coverage.csv", cov)
    wcsv(f"{RESM}/costs.csv", [{k: v for k, v in c.items()} for c in cost] +
         [dict(lane="ALLOCATION " + a["name"], job=a["job"], ngpu=a["gpus"], allocated_gpu_hours=a["gpu_hours"],
               cpu_hours=a["cpu_hours"], state=a["state"], node=a["node"]) for a in alloc])
    n = collections.Counter(r["status"].split(" ")[0] for r in rows)
    tot_act = sum(c["active_gpu_hours"] for c in cost)
    tot_alloc = sum(a["gpu_hours"] for a in alloc)
    q = sh("squeue -u $USER -h -o '%A %j %T %M %L %b %N'")
    with open(f"{RESM}/STATUS.md.tmp", "w") as fh:
        fh.write(f"# Phase M status — {time.strftime('%Y-%m-%d %H:%M %Z')}\n\n")
        fh.write(f"Lane files: {', '.join(lane_files()) or 'none yet'}. Lanes ({len(rows)}): "
                 + (", ".join(f"{v} {k}" for k, v in sorted(n.items())) or "none") + ".\n\n")
        fh.write(f"Allocated GPU-hours since {START[:16]} (sacct, every wtg_i_* holder incl. idle; shared with I/J-L "
                 f"lanes): **{tot_alloc:.1f}**; active Phase M runner GPU-hours: {tot_act:.1f}.\n\n")
        fh.write("Status meanings: completed = every task exited 0; incomplete = failed tasks, relaunched and resumed by "
                 "key; quarantined = launched 6 times, needs inspection; queued = waiting for dependencies or a GPU. "
                 "Queued work is never reported as complete.\n\n")
        fh.write("| lane | file | group | status | job | launches | started | after | failed task exits | last progress |\n"
                 "|---|---|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            fh.write(f"| {r['lane']} | {r['file']} | {r['group']} | {r['status']} | {r['job']} | {r['launches']} | "
                     f"{r['started']} | {r['after']} | {r['failed']} | {r['last']} |\n")
        fh.write("\n## Outputs (unique keys under outputs/phase_m)\n\n| file | keys | target |\n|---|---|---|\n")
        for c in cov:
            fh.write(f"| {c['file']} | {c['unique_keys']} | {c.get('target') or ''} |\n")
        fh.write("\n## Allocations since Phase M start\n\n| job | name | state | node | GPUs | GPU-h | CPU-h |\n"
                 "|---|---|---|---|---|---|---|\n")
        for a in alloc:
            fh.write(f"| {a['job']} | {a['name']} | {a['state']} | {a['node']} | {a['gpus']} | {a['gpu_hours']} | {a['cpu_hours']} |\n")
        out = [r for r in rows if r["status"] != "completed"]
        fh.write("\n## Outstanding lanes and exact resume commands\n\n")
        if out:
            fh.write("Every runner skips keys already written. `bash script/phase_m.sh resume` re-submits the shared "
                     "dispatcher if it is not queued, which relaunches the lanes below (holders stay queued):\n\n")
            for r in out:
                fh.write(f"- `{r['lane']}` ({r['status']}): `{r['cmd']}`\n")
        else:
            fh.write("None.\n")
        fh.write("\n## Live queue\n\n```\n" + q + "```\n")
    os.replace(f"{RESM}/STATUS.md.tmp", f"{RESM}/STATUS.md")
    print(f"[m status] {dict(n)} allocated {tot_alloc:.1f} GPU-h, active {tot_act:.1f}")


if __name__ == "__main__":
    main()
