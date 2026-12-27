"""Assign queued lanes (script/lanes_v3.json) to GPUs of our running wtg_* Slurm jobs as they start.

Lane: {"tag", "cmd" (with {gpu} {gpus} {port}), "ngpu", "hopper" (bool), "after" [tags]}.
A lane is done when outputs/logs/v3.log has '[v3] TAG all done'; if its job vanishes first it is relaunched
(all runners resume). Each new allocation is checked for stray codex processes, which are killed.
Lanes listed in "busy" (tag -> [job, gpu]) are treated as already running.
  nohup python script/dispatch_v3.py > outputs/logs/dispatch_v3.out 2>&1 &
"""
import hashlib
import json
import os
import subprocess
import time

LANES, STATE, MAIN = "script/lanes_v3.json", "outputs/logs/dispatch_v3.json", "outputs/logs/v3.log"
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout
state = json.load(open(STATE)) if os.path.exists(STATE) else {}
checked = set()


def done(tag):
    return os.path.exists(MAIN) and f"[v3] {tag} all done" in open(MAIN).read()


while True:
    cfg = json.load(open(LANES))  # re-read: lanes can be appended while running
    for t, (j, g) in cfg.get("busy", {}).items():
        state.setdefault(t, {"job": j, "gpus": g if isinstance(g, list) else [g], "t": "manual"})
    jobs, names = {}, {}
    for l in sh("squeue -u $USER -h -t R -o '%A %j %b'").splitlines():
        p = l.split()
        if len(p) == 3 and p[1].startswith("wtg_") and "gpu" in p[2]:
            jobs[p[0]] = int(p[2].split(":")[-1])
            names[p[0]] = p[1]
    for jid in jobs:
        if jid not in checked:
            out = sh(f"srun --jobid={jid} --overlap --ntasks=1 bash -c 'pgrep -u $USER -af codex | grep -v pgrep; pkill -u $USER -f codex; true'")
            print(time.strftime("%m-%d %H:%M"), f"job {jid} ({names[jid]}): codex -> {out.strip() or 'none'}", flush=True)
            checked.add(jid)
    used = {(v["job"], g) for t, v in state.items() if not done(t) and v["job"] in jobs for g in v["gpus"]}
    # per-pool concurrent GPU caps, e.g. "caps": {"h": 4} limits lanes with "pool": "h" to 4 GPUs at once
    pool_of = {L["tag"]: L.get("pool") for L in cfg["lanes"]}
    pool_used = {}
    for t, v in state.items():
        if pool_of.get(t) and not done(t) and v["job"] in jobs:
            pool_used[pool_of[t]] = pool_used.get(pool_of[t], 0) + len(v["gpus"])
    for i, L in enumerate(cfg["lanes"]):
        t = L["tag"]
        if done(t) or not all(done(x) for x in L.get("after", [])):
            continue
        cur = state.get(t)
        if cur and cur["job"] in jobs:
            continue
        pool = L.get("pool")
        if pool and pool_used.get(pool, 0) + L["ngpu"] > cfg.get("caps", {}).get(pool, 99):
            continue
        pick = None
        # prefer the smallest job that fits, so 4-GPU jobs stay free for 4-GPU lanes
        for j in sorted(jobs, key=lambda j: jobs[j]):
            if L.get("hopper") and "l40s" in names[j]:
                continue
            if L.get("h200") and "h200" not in names[j]:  # lanes needing > 93 GB per GPU (fp32 HF references)
                continue
            free = [g for g in range(jobs[j]) if (j, g) not in used]
            if len(free) >= L["ngpu"]:
                pick = (j, free[:L["ngpu"]])
                break
        if not pick:
            continue
        j, gs = pick
        port = 33000 + (int(hashlib.sha1(t.encode()).hexdigest(), 16) % 1500) * 4 + gs[0]  # stable per lane tag
        cmd = L["cmd"].format(gpu=gs[0], gpus=",".join(map(str, gs)), port=port)
        subprocess.Popen(f"nohup srun --jobid={j} --overlap --ntasks=1 --cpus-per-task=8 bash -c {json.dumps(cmd)} > /dev/null 2>&1 &", shell=True)
        state[t] = {"job": j, "gpus": gs, "t": time.strftime("%m-%d %H:%M")}
        used |= {(j, g) for g in gs}
        if pool:
            pool_used[pool] = pool_used.get(pool, 0) + len(gs)
        print(time.strftime("%m-%d %H:%M"), f"launch {t} on job {j} gpus {gs} port {port}", flush=True)
        json.dump(state, open(STATE, "w"), indent=1)
    if all(done(L["tag"]) for L in cfg["lanes"]) and not os.path.exists("outputs/logs/dispatch_keepalive"):
        print("all lanes done", flush=True)
        break
    time.sleep(60)
