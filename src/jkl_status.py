"""Phases J-L run status -> results/phase_jkl/STATUS.md, coverage.csv, costs.csv (CPU; safe while lanes run).

Covers every lane of the shared dispatcher (Phase I repair lanes in script/lanes_i.json + J-L lanes in
script/lanes_jkl.json). completed = '[i] TAG all done' logged (written only when every task exited 0);
incomplete = a run ended with failed tasks (relaunched, resume by key); quarantined = launched max_launch times;
running = live Slurm allocation; queued = waiting for dependencies or a GPU. Never reports queued work as complete.
Allocated GPU-hours come from sacct (every wtg_i_* holder since the J-L start, idle time included); active GPU-hours
are the runners' own wall-clock sums.
"""
import collections
import glob
import json
import os
import re
import subprocess
import time

from jkl_common import GEN, MAN, OUT, RES, load_jsonl, wcsv

LOG = "outputs/phase_i/logs"
START = "2026-12-28T00:00:00"


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


def nkeys(path):
    n = 0
    if os.path.exists(path):
        for l in open(path):
            if '"key"' in l[:40]:
                n += 1
    return n


def allocated_hours():
    out = sh(f"sacct -u $USER -S {START} -X -n -P -o JobID,JobName,State,ElapsedRaw,AllocTRES,NodeList")
    rows = []
    for l in out.splitlines():
        p = l.split("|")
        if len(p) < 6 or not p[1].startswith("wtg_i_"):
            continue
        g = re.search(r"gres/gpu=(\d+)", p[4])
        ng = int(g.group(1)) if g else 0
        rows.append(dict(job=p[0], name=p[1], state=p[2], node=p[5], gpus=ng, gpu_hours=round(ng * int(p[3] or 0) / 3600, 3)))
    return rows


def main():
    os.makedirs(RES, exist_ok=True)
    cfg_i = json.load(open("script/lanes_i.json"))
    cfg_j = json.load(open("script/lanes_jkl.json"))
    lanes = [(L, "phase_i") for L in cfg_i["lanes"]] + [(L, "jkl") for L in cfg_j["lanes"]]
    st = json.load(open(f"{LOG}/dispatch_i.json")) if os.path.exists(f"{LOG}/dispatch_i.json") else {}
    main_log = open(f"{LOG}/i.log").read() if os.path.exists(f"{LOG}/i.log") else ""
    q = sh("squeue -u $USER -h -o '%A %j %T %M %L %b %N'")
    live = {l.split()[0]: l for l in q.splitlines()}
    rows, cost = [], []
    for L, src in lanes:
        t = L["tag"]
        s = st.get(t, {})
        done = f"[i] {t} all done" in main_log
        inc = len(re.findall(rf"\[i\] {re.escape(t)} incomplete", main_log))
        exits = re.findall(rf"\[i\] {re.escape(t)} task '([^']*)' attempt (\d) exit=(\d+)", main_log)
        failed = collections.Counter(f"{x[0].split()[0]}:{x[2]}" for x in exits if x[2] != "0")
        if done:
            state = "completed"
        elif s.get("job") in live:
            state = "running"
        elif s.get("n_launch", 0) >= cfg_j.get("max_launch", 6):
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
            txt = open(rl).read()
            ls = [x for x in txt.splitlines() if x.startswith("[")]
            last = ls[-1][:110] if ls else ""
            gh = sum(float(x) for x in re.findall(r"gpu_hours=([\d.]+)", txt))
        rows.append(dict(lane=t, src=src, group=L.get("group", ""), status=state, job=s.get("job", ""),
                         host=s.get("host_type", ""), launches=s.get("n_launch", ""), started=s.get("t", ""),
                         failed=";".join(f"{k}x{v}" for k, v in failed.items()), last=last))
        cost.append(dict(lane=t, src=src, job=s.get("job", ""), ngpu=L["ngpu"], active_gpu_hours=round(gh * L["ngpu"], 3)))
    alloc = allocated_hours()
    # coverage of J-L outputs
    cov = []
    targets = {"l1w": 919, "l2w": 1600, "l1c": None}
    for f in sorted(glob.glob(f"{GEN}/*.jsonl")):
        name = os.path.basename(f)[:-6]
        cov.append(dict(file=name, unique_keys=nkeys(f), target=targets.get(name.split("_")[0])))
    for f in sorted(glob.glob(f"{OUT}/j1s/*/index.jsonl")):
        m_r = f.split("/")[-2]
        m = m_r.split("_")[0]
        tgt = sum(1 for _ in open(f"{MAN}/discovery_traces_{m}.jsonl")) if os.path.exists(f"{MAN}/discovery_traces_{m}.jsonl") else None
        cov.append(dict(file=f"j1s_{m_r}", unique_keys=nkeys(f), target=tgt))
    wcsv(f"{RES}/coverage.csv", cov)
    wcsv(f"{RES}/costs.csv", cost + [dict(lane="ALLOCATION " + a["name"], job=a["job"], ngpu=a["gpus"],
                                          allocated_gpu_hours=a["gpu_hours"], state=a["state"], node=a["node"]) for a in alloc])
    tot_act = sum(c["active_gpu_hours"] for c in cost if c["src"] == "jkl")
    tot_alloc = sum(a["gpu_hours"] for a in alloc)
    n = collections.Counter(r["status"].split(" ")[0] for r in rows)
    with open(f"{RES}/STATUS.md", "w") as fh:
        fh.write(f"# Phases J-L status — {time.strftime('%Y-%m-%d %H:%M %Z')}\n\n")
        fh.write(f"Lanes ({len(rows)}: Phase I repair + J-L): " + ", ".join(f"{v} {k}" for k, v in sorted(n.items())) + ".\n\n")
        fh.write(f"GPU cap {cfg_j.get('cap')} (soft group caps {cfg_j.get('group_caps')}). Allocated GPU-hours since "
                 f"{START[:10]}: **{tot_alloc:.1f}** (sacct, idle included); active J-L runner GPU-hours: {tot_act:.1f}.\n\n")
        fh.write("Status meanings: completed = every task of the lane exited 0; incomplete = a run ended with failed tasks "
                 "(relaunched, resume by key); quarantined = relaunched too often, needs inspection; queued = waiting "
                 "for dependencies or a GPU. Queued work is never reported as complete.\n\n")
        fh.write("| lane | src | group | status | job | host | launches | started | failed task exits | last progress |\n"
                 "|---|---|---|---|---|---|---|---|---|---|\n")
        for r in rows:
            fh.write(f"| {r['lane']} | {r['src']} | {r['group']} | {r['status']} | {r['job']} | {r['host']} | {r['launches']} | "
                     f"{r['started']} | {r['failed']} | {r['last']} |\n")
        fh.write("\n## J-L outputs (unique keys)\n\n| file | keys | target |\n|---|---|---|\n")
        for c in cov:
            fh.write(f"| {c['file']} | {c['unique_keys']} | {c['target'] or ''} |\n")
        fh.write("\n## Allocations (sacct, since J-L start)\n\n| job | name | state | node | GPUs | GPU-h |\n|---|---|---|---|---|---|\n")
        for a in alloc:
            fh.write(f"| {a['job']} | {a['name']} | {a['state']} | {a['node']} | {a['gpus']} | {a['gpu_hours']} |\n")
        fh.write("\n## Live queue\n\n```\n" + q + "```\n\n## Resume\n\nAll runners skip existing keys. "
                 "`bash script/phase_jkl.sh resume` re-submits the shared dispatcher job if it is not queued; it relaunches "
                 "unfinished lanes of script/lanes_i.json and script/lanes_jkl.json and keeps holders queued.\n")
    print(f"status: {dict(n)}  allocated {tot_alloc:.1f} GPU-h, active J-L {tot_act:.1f}")


if __name__ == "__main__":
    main()
