"""Phase P run status -> results/phase_p/{STATUS.md, costs.csv, coverage.csv} (CPU; safe while lanes run).

Lanes: every script/lanes_op*.json (lanes_op.json = Phase P group caps p0..p5; lanes_op<lane>.json = one lane agent
each; tags phasep_*), run by the ONE shared dispatcher (script/dispatch_i.py, wtgi_disp; global cap 8 shared with
Phases I-O and Q). Lane states as in Phase O (completed / running / incomplete / quarantined / held / queued).

Costs are TELEMETRY ONLY (plan: no cumulative GPU-hour limits): allocated = every wtg_i_* holder's GPUs x wall time
since outputs/phase_p/manifest/phase_p_start.txt (sacct, idle included); active = per-lane nvidia-smi samples
(outputs/phase_i/logs/gpu_TAG.csv, one line per GPU-minute) for Phase P lanes, Phase O lanes (lanes_o[a-d]), Phase Q
lanes (lanes_oq*) and earlier phases; idle = allocated - all active. Nothing here gates or stops a lane.
  python src/p_status.py
"""
import collections
import datetime as dt
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jkl_common import wcsv  # noqa: E402
from o_status import active_hours, allocations, lane_state, load_lanes, main_log, sh  # noqa: E402  (read-only reuse)

LOG = "outputs/phase_i/logs"
RES = "results/phase_p"
OUTP = "outputs/phase_p"
START = f"{OUTP}/manifest/phase_p_start.txt"


def start_time():
    try:
        return dt.datetime.fromisoformat(open(START).read().strip())
    except (OSError, ValueError):
        return dt.datetime(2027, 1, 1, 12, 35)


def p_files():
    return sorted(glob.glob("script/lanes_op*.json"))


def other_files():
    o = [f for f in sorted(glob.glob("script/lanes_o*.json")) if not os.path.basename(f).startswith(("lanes_op", "lanes_oq"))]
    q = sorted(glob.glob("script/lanes_oq*.json"))
    prior = ["script/lanes_i.json", "script/lanes_jkl.json"] + sorted(glob.glob("script/lanes_m*.json")) + \
        sorted(glob.glob("script/lanes_n*.json"))
    return dict(O=o, Q=q, prior=prior)


def coverage():
    cov = []
    for f in sorted(glob.glob(f"{OUTP}/**/*.jsonl", recursive=True)):
        if "/logs/" in f or "/manifest/" in f:
            continue
        ks = set()
        for l in open(f, errors="replace"):
            m = re.search(r'"key": "([^"]+)"', l[:400])
            if m:
                ks.add(m.group(1))
        cov.append(dict(kind="keys", item=os.path.relpath(f, OUTP), realized=len(ks), target="", pending=""))
    for f in sorted(glob.glob(f"{OUTP}/manifest/targets*.json")):
        try:
            for k, v in json.load(open(f)).items():
                hit = [c for c in cov if c["item"] == k]
                if hit:
                    hit[0].update(target=v, pending=max(0, int(v) - int(hit[0]["realized"])))
                else:
                    cov.append(dict(kind="keys", item=k, realized=0, target=v, pending=v))
        except (OSError, ValueError):
            pass
    return cov


def main():
    os.makedirs(RES, exist_ok=True)
    t0 = start_time()
    log = main_log()
    st = json.load(open(f"{LOG}/dispatch_i.json")) if os.path.exists(f"{LOG}/dispatch_i.json") else {}
    steps = set(sh("squeue -s -u $USER -h -o '%j'").split())
    caps = {}
    for f in p_files():
        try:
            caps.update(json.load(open(f)).get("group_caps", {}))
        except ValueError:
            pass
    rows, costs = [], []
    for L, src in load_lanes(p_files()):
        s = lane_state(L, st, log, steps)
        act = active_hours(L["tag"], t0)
        rl = f"{LOG}/run_{L['tag']}.log"
        last = ""
        if os.path.exists(rl):
            ls = [x for x in open(rl, errors="replace").read().splitlines() if x.startswith("[")]
            last = ls[-1][:110].replace("|", "/") if ls else ""
        ss = st.get(L["tag"], {})
        rows.append(dict(lane=L["tag"], file=src, group=L.get("group", ""), status=s, job=ss.get("job", ""),
                         launches=ss.get("n_launch", ""), started=ss.get("t", ""), after=",".join(L.get("after", [])),
                         last=last, cmd=L["cmd"]))
        costs.append(dict(kind="active", lane=L["tag"], group=L.get("group", ""), file=src, ngpu=L.get("ngpu", 1),
                          status=s, active_gpu_hours=act, source="gpu_samples"))
    ptags = {r["lane"] for r in rows}
    other = {}
    for k, fs in other_files().items():
        other[k] = sum(active_hours(L["tag"], t0) for L, _ in load_lanes(fs) if L["tag"] not in ptags)
    alloc = allocations(t0)
    tot = sum(x["gpu_hours"] for x in alloc)
    p_act = sum(c["active_gpu_hours"] for c in costs)
    idle = max(0.0, tot - p_act - sum(other.values()))
    groups = collections.defaultdict(float)
    for c in costs:
        groups[c["group"]] += c["active_gpu_hours"]
    summ = [dict(kind="summary", lane="ALLOCATED wtg_i_* holders since phase_p_start (GPUs x wall, idle incl.)",
                 allocated_gpu_hours=round(tot, 3)),
            dict(kind="summary", lane="ACTIVE Phase P lanes (lanes_op*)", active_gpu_hours=round(p_act, 3))]
    summ += [dict(kind="summary", lane=f"ACTIVE {k} lanes on the same holders", active_gpu_hours=round(v, 3)) for k, v in other.items()]
    summ += [dict(kind="summary", lane="IDLE holder GPU-hours (allocated - all active)", allocated_gpu_hours=round(idle, 3))]
    summ += [dict(kind="group", lane=f"ACTIVE group {g}", group=g, active_gpu_hours=round(v, 3)) for g, v in sorted(groups.items())]
    wcsv(f"{RES}/costs.csv", summ + costs + [
        dict(kind="allocation", lane=x["name"], job=x["job"], ngpu=x["gpus"], status=x["state"], allocated_gpu_hours=x["gpu_hours"],
             source=f"sacct {x['start']}..{x['end']} limit {x['limit_h']:.2f} h") for x in alloc])
    cov = coverage()
    wcsv(f"{RES}/coverage.csv", cov)
    n = collections.Counter(r["status"].split(" ")[0] for r in rows)
    ngpu_now = sum(x["gpus"] for x in alloc if x["state"] == "RUNNING")
    with open(f"{RES}/STATUS.md.tmp", "w") as fh:
        w = lambda s="": fh.write(s + "\n")
        w(f"# Phase P status — {time.strftime('%Y-%m-%d %H:%M %Z')}")
        w()
        w(f"Plan: docs/phase-p-kv-information-flow.md. Lane files: {', '.join(p_files()) or 'none'}. Group caps: {caps}. "
          f"Lanes ({len(rows)}): " + (", ".join(f"{v} {k}" for k, v in sorted(n.items())) or "none") + ".")
        w()
        w("## GPU-hours (telemetry only; no Phase P limits)")
        w()
        w("| quantity | GPU-h |\n|---|---|")
        w(f"| allocated to every wtg_i_* holder since {t0.isoformat()} (idle included) | {tot:.1f} |")
        w(f"| active Phase P lanes | {p_act:.1f} |")
        for k, v in other.items():
            w(f"| active {k} lanes | {v:.1f} |")
        w(f"| idle holder time | {idle:.1f} |")
        w()
        w(f"GPUs allocated right now: {ngpu_now}. Shared global cap 8. Details: [costs.csv](costs.csv).")
        w()
        w("| lane | file | group | status | job | launches | started | after | last progress |")
        w("|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            w(f"| {r['lane']} | {r['file']} | {r['group']} | {r['status']} | {r['job']} | {r['launches']} | {r['started']} | "
              f"{r['after']} | {r['last']} |")
        w()
        w("## Coverage (unique keys; private rows under outputs/phase_p)")
        w()
        w("| kind | item | realized | target | pending |\n|---|---|---|---|---|")
        for c in cov:
            w(f"| {c['kind']} | {c['item']} | {c['realized']} | {c['target']} | {c['pending']} |")
        w()
        w("## Outstanding lanes and exact resume commands")
        w()
        out = [r for r in rows if r["status"] != "completed"]
        if out:
            w("Runners skip keys already written; the dispatcher relaunches incomplete lanes (max 6 launches). "
              "`bash script/phase_p.sh resume` checks the dispatcher and reporter; held lanes are released with "
              "`bash script/phase_p.sh submit --lanes TAG[,TAG]` only after their validity gate passes.")
            w()
            for r in out:
                w(f"- `{r['lane']}` ({r['status']}): `{r['cmd']}`")
        else:
            w("None.")
        w()
        w("## Live queue\n\n```\n" + sh("squeue -u $USER -h -o '%A %j %T %M %L %b %N'") + "```")
    os.replace(f"{RES}/STATUS.md.tmp", f"{RES}/STATUS.md")
    print(f"[p status] {dict(n)} allocated {tot:.1f} active P {p_act:.1f} " +
          " ".join(f"{k} {v:.1f}" for k, v in other.items()) + f" idle {idle:.1f}")


if __name__ == "__main__":
    main()
