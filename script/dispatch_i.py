"""Phase I dispatcher: assign queued lanes (script/lanes_i.json) to free GPUs of our running wtg_* Slurm allocations.

Lane: {"tag", "cmd" (with {gpu} {port}), "ngpu", "after" [tags], "h200" (bool)}. A lane is done when
outputs/phase_i/logs/i.log has '[i] TAG all done'; if its allocation vanishes first (walltime) it is relaunched (all
runners resume by key). At most cfg["cap"] GPUs are used by Phase I lanes at once (other jobs are never touched).
Standing queue: while any lane is unfinished, cfg["standing"] (default cap) 1-GPU allocations (script/h200_1gpu_i.sh)
are kept PENDING at all times, even while we hold GPUs, so queue age keeps accruing. A running wtg_i_h200x1 allocation
that would push us over cap and has had no lane for 10 min is released (scancel of our own job only). Never cancels or kills anything it did not start.
  nohup .venv/bin/python script/dispatch_i.py >> outputs/phase_i/logs/dispatch_i.out 2>&1 &
"""
import hashlib
import json
import os
import subprocess
import time

LANES, STATE, MAIN = "script/lanes_i.json", "outputs/phase_i/logs/dispatch_i.json", "outputs/phase_i/logs/i.log"
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout
state = json.load(open(STATE)) if os.path.exists(STATE) else {}
last_submit = 0
idle_since = {}


def done(tag):
    return os.path.exists(MAIN) and f"[i] {tag} all done" in open(MAIN).read()


def log(*a):
    print(time.strftime("%m-%d %H:%M"), *a, flush=True)


while True:
    cfg = json.load(open(LANES))  # re-read: lanes can be appended while running
    cap = cfg.get("cap", 4)
    jobs, names, pending = {}, {}, 0
    for l in sh("squeue -u $USER -h -o '%A %j %b %T'").splitlines():
        p = l.split()
        if len(p) == 4 and p[1].startswith("wtg_") and "gpu" in p[2]:
            if p[3] == "RUNNING":
                jobs[p[0]] = int(p[2].split(":")[-1])
                names[p[0]] = p[1]
            elif p[3] == "PENDING" and p[1] == "wtg_i_h200x1":
                pending += 1
    allowed = cfg.get("jobs")  # optional whitelist of allocation ids
    if allowed:
        jobs = {j: n for j, n in jobs.items() if j in allowed or names[j] == "wtg_i_h200x1"}
    live = {t: v for t, v in state.items() if not done(t) and v["job"] in jobs}
    used = {(v["job"], g) for v in live.values() for g in v["gpus"]}
    n_used = len(used)
    waiting = False
    for L in cfg["lanes"]:
        t = L["tag"]
        if done(t) or t in live or not all(done(x) for x in L.get("after", [])):
            continue
        if n_used + L["ngpu"] > cap:
            waiting = True
            if L.get("block"):  # drain: launch nothing after a blocking lane until it fits
                break
            continue
        pick = None
        for j in sorted(jobs, key=lambda j: (jobs[j], j)):  # smallest allocation that fits
            if "h200" not in names[j]:
                continue
            free = [g for g in range(jobs[j]) if (j, g) not in used]
            if len(free) >= L["ngpu"]:
                pick = (j, free[:L["ngpu"]])
                break
        if not pick:
            waiting = True
            continue
        j, gs = pick
        port = 41000 + (int(hashlib.sha1(t.encode()).hexdigest(), 16) % 1500) * 4 + gs[0]
        cmd = L["cmd"].format(gpu=gs[0], gpus=",".join(map(str, gs)), port=port)
        subprocess.Popen(f"nohup srun --jobid={j} --overlap --ntasks=1 --cpus-per-task=8 bash -c {json.dumps(cmd)} > /dev/null 2>&1 &", shell=True)
        state[t] = {"job": j, "gpus": gs, "t": time.strftime("%m-%d %H:%M"), "n_launch": state.get(t, {}).get("n_launch", 0) + 1}
        live[t] = state[t]
        used |= {(j, g) for g in gs}
        n_used += len(gs)
        log(f"launch {t} on job {j} gpus {gs} port {port} (launch #{state[t]['n_launch']})")
        json.dump(state, open(STATE, "w"), indent=1)
    unfinished = not all(done(L["tag"]) for L in cfg["lanes"])
    if unfinished and pending < cfg.get("standing", cap) and time.time() - last_submit > 60 and cfg.get("autosubmit", True):
        out = sh("sbatch script/h200_1gpu_i.sh")
        log(f"standing queue {pending}->{pending + 1}:", out.strip())
        last_submit = time.time()
    held = sum(n for j, n in jobs.items() if "h200" in names[j])
    busy_jobs = {v["job"] for v in live.values()}
    for j in sorted(jobs, key=lambda j: j, reverse=True):  # release surplus idle holders, newest first
        if names[j] != "wtg_i_h200x1" or j in busy_jobs:
            idle_since.pop(j, None)
            continue
        idle_since.setdefault(j, time.time())
        if (held > cap or not unfinished) and time.time() - idle_since[j] > 600:
            sh(f"scancel {j}")
            log(f"released idle surplus allocation {j} (held {held} > cap {cap} or all done)")
            held -= jobs[j]
            idle_since.pop(j, None)
    if all(done(L["tag"]) for L in cfg["lanes"]) and not os.path.exists("outputs/phase_i/logs/dispatch_keepalive"):
        log("all lanes done")
        break
    time.sleep(60)
