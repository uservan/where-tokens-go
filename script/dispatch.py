"""Assign GPU lanes to whichever of our Slurm jobs start first (1 lane per GPU).

  python script/dispatch.py --lanes tml:1 tml:5 dory:1 dory:4 --runner script/run_c.sh --tag c
Kills stray codex processes in each new allocation before use. A lane is done when its log says
'all done'; if its job disappears before that, it is relaunched elsewhere (runs are resumable).
"""
import argparse
import json
import os
import subprocess
import time

ap = argparse.ArgumentParser()
ap.add_argument("--lanes", nargs="+", required=True)
ap.add_argument("--runner", required=True)
ap.add_argument("--tag", required=True)
ap.add_argument("--main-log", default="outputs/logs/c.log")
a = ap.parse_args()
state_path = f"outputs/logs/dispatch_{a.tag}.json"
state = json.load(open(state_path)) if os.path.exists(state_path) else {}
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout
checked = set()


def done(lane):
    m, p = lane.split(":")
    return os.path.exists(a.main_log) and f"[{a.tag}] {m} d{p} all done" in open(a.main_log).read()


while True:
    jobs, names = {}, {}
    for l in sh("squeue -u $USER -h -t R -o '%i %j %b'").splitlines():
        jid, name, tres = l.split()
        if name.startswith("wtg_") and "gpu" in tres:
            jobs[jid] = int(tres.split(":")[-1])
            names[jid] = name
    for jid in jobs:
        if jid not in checked:
            out = sh(f"srun --jobid={jid} --overlap --ntasks=1 bash -c 'pgrep -u $USER -af codex | grep -v pgrep; pkill -u $USER -f codex; true'")
            print(time.strftime("%H:%M"), f"job {jid}: codex check -> {out.strip() or 'none'}", flush=True)
            checked.add(jid)
    used = {(v["job"], v["gpu"]) for k, v in state.items() if not done(k) and v["job"] in jobs}
    for lane in a.lanes:
        if done(lane):
            continue
        cur = state.get(lane)
        if cur and cur["job"] in jobs:
            continue
        m = lane.split(":")[0]
        # TML uses nvfp4/mxfp8 kernels -> Hopper only; never put it on L40S jobs
        free = [(j, g) for j, n in jobs.items() for g in range(n)
                if (j, g) not in used and not (m == "tml" and "l40s" in names[j])]
        if not free:
            continue
        j, g = free[0]
        m, p = lane.split(":")
        port = 31500 + 10 * a.lanes.index(lane) + g
        subprocess.Popen(f"nohup srun --jobid={j} --overlap --ntasks=1 --cpus-per-task=8 bash {a.runner} {g} {port} {m} {p} > /dev/null 2>&1 &", shell=True)
        state[lane] = {"job": j, "gpu": g, "t": time.strftime("%m-%d %H:%M")}
        used.add((j, g))
        print(time.strftime("%H:%M"), f"launch {lane} on job {j} gpu {g}", flush=True)
        json.dump(state, open(state_path, "w"), indent=1)
    if all(done(l) for l in a.lanes):
        print("all lanes done", flush=True)
        break
    time.sleep(60)
