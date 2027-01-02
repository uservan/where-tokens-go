"""Phase I dispatcher: assign queued lanes (script/lanes_i.json) to free GPUs of our running wtg_* Slurm allocations.

Lane: {"tag", "cmd" (with {gpu} {port}), "ngpu", "after" [tags], "h200" (bool)}. A lane is done when
outputs/phase_i/logs/i.log has '[i] TAG all done'; if its allocation vanishes first (walltime) it is relaunched (all
runners resume by key). At most cfg["cap"] GPUs are used by Phase I lanes at once (other jobs are never touched).
Standing queue: while any lane is unfinished, cfg["standing"] (default cap) 1-GPU allocations (script/h200_1gpu_i.sh)
are kept PENDING at all times, even while we hold GPUs, so queue age keeps accruing. A running wtg_i_h200x1 allocation
that would push us over cap and has had no lane for 10 min is released (scancel of our own job only). Never cancels or kills anything it did not start.
  nohup .venv/bin/python script/dispatch_i.py >> outputs/phase_i/logs/dispatch_i.out 2>&1 &
"""
import glob
import hashlib
import json
import os
import subprocess
import sys
import time

LANE_FILES = ["script/lanes_i.json", "script/lanes_jkl.json"]  # lanes from all files share one GPU cap
LANES, STATE, MAIN = "script/lanes_i.json", "outputs/phase_i/logs/dispatch_i.json", "outputs/phase_i/logs/i.log"
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout
state = json.load(open(STATE)) if os.path.exists(STATE) else {}
last_submit = 0
idle_since = {}
surplus_logged = set()
SELF_MTIME = os.path.getmtime(__file__)


def done(tag):
    return os.path.exists(MAIN) and f"[i] {tag} all done" in open(MAIN).read()


def log(*a):
    print(time.strftime("%m-%d %H:%M"), *a, flush=True)


while True:
    if os.path.getmtime(__file__) != SELF_MTIME:  # code updated: re-exec in place (keeps the Slurm job and its steps)
        log("dispatcher code changed, re-exec")
        json.dump(state, open(STATE, "w"), indent=1)
        os.execv(sys.executable, [sys.executable] + sys.argv)
    cfg = json.load(open(LANES))  # re-read: lanes can be appended while running
    for extra in LANE_FILES[1:] + sorted(glob.glob("script/lanes_m*.json")) + sorted(glob.glob("script/lanes_n*.json")) + sorted(glob.glob("script/lanes_o*.json")):
        if os.path.exists(extra):  # Phase M and N lane files join the same cap
            try:
                x = json.load(open(extra))
            except ValueError:  # a lane file being rewritten: skip it this round rather than crash
                log("unreadable lane file", extra)
                continue
            cfg["lanes"] = cfg["lanes"] + x.get("lanes", [])
            for k in ("cap", "holders", "max_launch"):
                if k in x:
                    cfg[k] = x[k]
            if "group_caps" in x:  # merged, so a phase file adds its groups without dropping others
                cfg["group_caps"] = {**cfg.get("group_caps", {}), **x["group_caps"]}
    cap = cfg.get("cap", 4)
    holders = cfg.get("holders") or [{"script": "script/h200_1gpu_i.sh", "name": "wtg_i_h200x1", "type": "h200",
                                       "standing": cfg.get("standing", cap)}]
    HOLDER_NAMES = {h["name"] for h in holders}
    jobs, names, pending_by = {}, {}, {}
    for l in sh("squeue -u $USER -h -o '%A %j %b %T'").splitlines():
        p = l.split()
        if len(p) == 4 and p[1].startswith("wtg_") and "gpu" in p[2]:
            if p[3] == "RUNNING":
                jobs[p[0]] = int(p[2].split(":")[-1])
                names[p[0]] = p[1]
            elif p[3] == "PENDING" and p[1] in HOLDER_NAMES:
                pending_by[p[1]] = pending_by.get(p[1], 0) + 1
    allowed = cfg.get("jobs")  # optional whitelist of allocation ids
    if allowed:
        jobs = {j: n for j, n in jobs.items() if j in allowed or names[j] in HOLDER_NAMES}
    # a lane is live only while its own job step (srun --job-name=TAG) exists; an allocation alone is not enough
    steps = set()
    for l in sh("squeue -s -u $USER -h -o '%i %j'").splitlines():
        p_ = l.split()
        if len(p_) == 2:
            steps.add((p_[0].split(".")[0], p_[1]))
    live = {t: v for t, v in state.items() if not done(t) and v["job"] in jobs
            and ((v["job"], t) in steps or time.time() - v.get("ts", 0) < 120)}
    used = {(v["job"], g) for v in live.values() for g in v["gpus"]}
    n_used = len(used)
    waiting = False
    gcap = cfg.get("group_caps", {})  # soft per-group GPU caps: strict pass first, then idle slots are reassigned
    gused = {}
    for v in live.values():
        gused[v.get("group")] = gused.get(v.get("group"), 0) + len(v["gpus"])
    lanes_sorted = sorted(cfg["lanes"], key=lambda L: L.get("prio", 5))  # stable: file order within a priority
    for strict in (True, False):
        for L in lanes_sorted:
            t = L["tag"]
            if L.get("hold") or done(t) or t in live or not all(done(x) for x in L.get("after", [])):
                continue
            if state.get(t, {}).get("n_launch", 0) >= L.get("max_launch", cfg.get("max_launch", 6)):  # per-lane override
                continue  # quarantined: relaunched too often (no hot resubmission loop); see STATUS
            g = L.get("group")
            if strict and g in gcap and gused.get(g, 0) + L["ngpu"] > gcap[g]:
                continue
            if n_used + L["ngpu"] > cap:
                waiting = True
                if L.get("block"):  # drain: launch nothing after a blocking lane until it fits
                    break
                continue
            pick = None
            for j in sorted(jobs, key=lambda j: (jobs[j], j)):  # smallest allocation that fits
                if not any(ty in names[j] for ty in L.get("types", ["h200"])):
                    continue
                free = [x for x in range(jobs[j]) if (j, x) not in used]
                if len(free) >= L["ngpu"]:
                    pick = (j, free[:L["ngpu"]])
                    break
            if not pick:
                waiting = True
                continue
            j, gs = pick
            port = 41000 + (int(hashlib.sha1(t.encode()).hexdigest(), 16) % 1500) * 4 + gs[0]
            cmd = L["cmd"].format(gpu=gs[0], gpus=",".join(map(str, gs)), port=port)
            # steps otherwise get the default ~2G/CPU (16G): multi-GPU servers (GLM TP=4) were OOM-killed in Slurm
            mem = f" --mem={L['mem']}" if "mem" in L else (" --mem=0" if L["ngpu"] >= 4 else "")
            subprocess.Popen(f"nohup srun --jobid={j} --overlap --job-name={t} --ntasks=1 --cpus-per-task={8 * max(1, min(L['ngpu'], 4))}{mem} bash -c {json.dumps(cmd)} > /dev/null 2>&1 &", shell=True)
            state[t] = {"job": j, "gpus": gs, "group": g, "t": time.strftime("%m-%d %H:%M"),
                        "n_launch": state.get(t, {}).get("n_launch", 0) + 1, "host_type": names[j], "ts": time.time()}
            live[t] = state[t]
            used |= {(j, x) for x in gs}
            n_used += len(gs)
            gused[g] = gused.get(g, 0) + len(gs)
            log(f"launch {t} on job {j} gpus {gs} port {port} (launch #{state[t]['n_launch']}, {'strict' if strict else 'reassigned'})")
            json.dump(state, open(STATE, "w"), indent=1)
    unfinished = not all(done(L["tag"]) for L in cfg["lanes"])
    if unfinished and cfg.get("autosubmit", True) and time.time() - last_submit > 60:
        for h in holders:  # standing queue per holder type: always keep these PENDING so queue age accrues
            if pending_by.get(h["name"], 0) < h.get("standing", cap):
                out = sh(f"sbatch {h['script']}")
                log(f"standing queue {h['name']} {pending_by.get(h['name'], 0)}->{pending_by.get(h['name'], 0) + 1}:", out.strip())
                last_submit = time.time()
                break
    held = sum(n for j, n in jobs.items() if names[j] in HOLDER_NAMES)
    busy_jobs = {v["job"] for v in live.values()}
    for j in sorted(jobs, key=lambda j: j, reverse=True):  # release surplus idle holders, newest first
        if names[j] not in HOLDER_NAMES or j in busy_jobs:
            idle_since.pop(j, None)
            continue
        idle_since.setdefault(j, time.time())
        # User rule (2027-01-01): never cancel holders. Surplus idle holders are only logged unless
        # outputs/phase_i/logs/allow_release exists.
        if (held > cap or not unfinished) and time.time() - idle_since[j] > 600 and not os.path.exists("outputs/phase_i/logs/allow_release"):
            if j not in surplus_logged:
                log(f"surplus idle allocation {j} kept (held {held} > cap {cap}); not cancelled by user rule")
                surplus_logged.add(j)
            continue
        if (held > cap or not unfinished) and time.time() - idle_since[j] > 600:
            sh(f"scancel {j}")
            log(f"released idle surplus allocation {j} (held {held} > cap {cap} or all done)")
            held -= jobs[j]
            idle_since.pop(j, None)
    if all(done(L["tag"]) for L in cfg["lanes"]) and not os.path.exists("outputs/phase_i/logs/dispatch_keepalive"):
        log("all lanes done")
        break
    time.sleep(60)
