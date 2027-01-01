"""Phase O run status -> results/phase_o/{STATUS.md, costs.csv, coverage.csv} (CPU; safe while lanes run).

Lanes: every script/lanes_o*.json (lanes_o.json = shared group caps; lanes_o<lane>.json = one lane agent each), run by
the ONE shared dispatcher (script/dispatch_i.py, Slurm job wtgi_disp, global cap 8 shared with Phases I-N).
Lane states: completed ('[i] TAG all done' in outputs/phase_i/logs/i.log), running (live Slurm step named TAG),
incomplete (failed tasks; relaunched, runners resume by key), quarantined (6 launches), held, queued.

Costs (costs.csv; first wave from outputs/phase_o/manifest/phase_o_start.txt):
  allocation  every wtg_i_* holder: allocated GPUs x elapsed wall time inside [start, now] (sacct), INCLUDING idle time.
              Holders are kept and replenished on purpose (user decision 2027-01-01 ~12:00), so idle holder time is
              charged to the 96 GPU-h ceiling honestly.
  active      runner GPU-hours per lane: nvidia-smi samples (one line per GPU-minute) in outputs/phase_i/logs/gpu_TAG.csv
              after the start, for EVERY lane on the shared holders (Phase O lanes by group; other phases as 'non-O').
  idle        allocated minus all active lane hours (holder time with no lane on the GPU).
  reservation worst case still to be allocated: running holders' remaining walltime x GPUs, pending holders' full time
              limit x GPUs (if they start), and, on the active basis, Phase O running/held lanes' worst-case remaining
              (O0: results/phase_o/o0/forecast.csv x 1.5; other lanes: optional "est_gpu_h" in their lane entry).
  python src/o_status.py [--release]    (--release: O0 block gate, see release_o0; inert since the user removed every
                                        hold on 2027-01-01 12:10 - ceilings are reported, not enforced)
"""
import argparse
import collections
import csv
import datetime as dt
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
RESO = "results/phase_o"
OUTO = "outputs/phase_o"
START_FILE = f"{OUTO}/manifest/phase_o_start.txt"
BUDGET = 96.0
O234_RESERVE = 0.5
O0_CAP = 20.0
ALL_LANE_FILES = ["script/lanes_i.json", "script/lanes_jkl.json"]
O0_STAGES = [["b1"], ["b2", "s20"], ["b3"], ["b4"]]


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


def start_time():
    try:
        return dt.datetime.fromisoformat(open(START_FILE).read().strip()).replace(tzinfo=None)
    except (OSError, ValueError):
        return dt.datetime(2027, 1, 1, 11, 49, 59)


def lane_files(pat="script/lanes_o*.json"):
    # Phase O files only: lanes_op*/lanes_oq*/lanes_or* belong to Phases P/Q/R (same glob for the dispatcher)
    return sorted(f for f in glob.glob(pat) if not re.match(r"script/lanes_o[pqr]", f))


def load_lanes(files):
    out = []
    for f in files:
        try:
            c = json.load(open(f))
        except (OSError, ValueError):
            continue
        out += [(L, os.path.basename(f)) for L in c.get("lanes", [])]
    return out


def main_log():
    return open(f"{LOG}/i.log", errors="replace").read() if os.path.exists(f"{LOG}/i.log") else ""


def tdur(s):
    """Slurm time limit 'D-HH:MM:SS' / 'HH:MM:SS' / 'MM:SS' -> hours."""
    d = 0
    if "-" in s:
        d, s = s.split("-")
    p = [int(x) for x in s.split(":")]
    while len(p) < 3:
        p.insert(0, 0)
    return int(d) * 24 + p[0] + p[1] / 60 + p[2] / 3600


def allocations(t0, now=None):
    now = now or dt.datetime.now()
    out = sh(f"sacct -u $USER -S {t0.strftime('%Y-%m-%dT%H:%M:%S')} -X -n -P "
             f"-o JobID,JobName,State,Start,End,AllocTRES,NodeList,Timelimit")
    res = []
    for l in out.splitlines():
        p = l.split("|")
        if len(p) < 8 or not p[1].startswith("wtg_i_"):
            continue
        jid, name, state, st, en, tres, node, tl = p[:8]
        g = re.search(r"gres/gpu=(\d+)", tres)
        ng = int(g.group(1)) if g else int(re.search(r"x(\d+)$", name).group(1)) if re.search(r"x(\d+)$", name) else 1
        lim = tdur(tl) if tl and tl[0].isdigit() else 24.0
        try:
            s = dt.datetime.fromisoformat(st)
        except ValueError:
            res.append(dict(job=jid, name=name, state="PENDING", node="", gpus=ng, window_hours=0.0, gpu_hours=0.0,
                            reserve_gpu_hours=round(ng * lim, 2), start="", end="", limit_h=lim))
            continue
        try:
            e = dt.datetime.fromisoformat(en)
        except ValueError:
            e = None
        a, b = max(s, t0), min(e or now, now)
        h = max(0.0, (b - a).total_seconds() / 3600)
        rem = max(0.0, lim - (now - s).total_seconds() / 3600) if e is None else 0.0
        res.append(dict(job=jid, name=name, state=state.split(" ")[0], node=node, gpus=ng, window_hours=round(h, 3),
                        gpu_hours=round(ng * h, 3), reserve_gpu_hours=round(ng * rem, 2), start=st, end=en, limit_h=lim))
    return res


def active_hours(tag, t0):
    f = f"{LOG}/gpu_{tag}.csv"
    if not os.path.exists(f):
        return 0.0
    n = 0
    for l in open(f, errors="replace"):
        try:
            ts = dt.datetime.strptime(l.split(",")[0].strip()[:19], "%Y/%m/%d %H:%M:%S")
        except ValueError:
            continue
        n += ts >= t0
    return round(n / 60, 3)


def o0_forecast():
    f = f"{RESO}/o0/forecast.csv"
    if not os.path.exists(f):
        return {}
    return {r["block"]: r for r in csv.DictReader(open(f))}


def lane_state(L, st, log, steps):
    t = L["tag"]
    s = st.get(t, {})
    if L.get("hold"):
        return f"held ({L['hold']})"
    if f"[i] {t} all done" in log:
        return "completed"
    if t in steps:
        return "running"
    if s.get("n_launch", 0) >= L.get("max_launch", 6):
        return "quarantined"
    if re.search(rf"\[i\] {re.escape(t)} incomplete", log):
        return "incomplete (relaunch pending)"
    return "queued (allocation ended, will relaunch)" if s else "queued"


def o0_block_of(tag):
    m = re.match(r"o0[wc]_(b\d|s20)_o\d$", tag)
    return m.group(1) if m else ("pilot_ouro3" if tag == "o0_pilot_ouro3" else "b0" if tag == "o0c_b0_o1" else None)


def lane_reserve(L, state, act):
    """worst-case remaining active GPU-h for a not-completed Phase O lane."""
    if state == "completed":
        return 0.0
    if "est_gpu_h" in L:
        return max(0.0, float(L["est_gpu_h"]) * 1.5 - act)
    b = o0_block_of(L["tag"])
    fc = o0_forecast().get(b)
    if fc:
        n = sum(1 for x, _ in load_lanes(lane_files("script/lanes_oa.json")) if o0_block_of(x["tag"]) == b)
        return max(0.0, float(fc["worst_case_gpu_h"]) / max(1, n) - act)
    return 0.0


def release_o0(rows, costs):
    """Release O0 stages in frozen order (b1 -> b2+s20 -> b3 -> b4) while O0 active GPU-h + worst-case remaining of
    released O0 lanes + the stage's worst-case forecast (1.5 x) <= 20 GPU-h. Stops at the first stage that does not
    fit (order preserved). Never looks at outcomes."""
    f = "script/lanes_oa.json"
    c = json.load(open(f))
    state = {r["lane"]: r["status"] for r in rows}
    o0_act = sum(x["active_gpu_hours"] for x in costs if x.get("kind") == "active" and x.get("group") == "o0")
    o0_res = sum(x.get("reserve_gpu_hours", 0) for x in costs if x.get("kind") == "active" and x.get("group") == "o0"
                 and not str(x.get("status", "")).startswith("held"))
    fc = o0_forecast()
    msgs = []
    for i in range(1, len(O0_STAGES)):  # worst-case basis: a stage is released when everything already released plus
        cur = [L for L in c["lanes"] if o0_block_of(L["tag"]) in O0_STAGES[i] and L.get("hold")]  # its worst case fits
        if not cur:
            continue
        need = sum(float(fc[b]["worst_case_gpu_h"]) for b in O0_STAGES[i] if b in fc)
        if o0_act + o0_res + need > O0_CAP:
            msgs.append(f"O0 stage {O0_STAGES[i]} NOT released: active {o0_act:.2f} + reserved {o0_res:.2f} + worst "
                        f"{need:.2f} > {O0_CAP} GPU-h cap")
            break
        for L in cur:
            L.pop("hold")
        json.dump(c, open(f + ".tmp", "w"), indent=1)
        os.replace(f + ".tmp", f)
        msg = (f"{time.strftime('%Y-%m-%d %H:%M %Z')}: released O0 stage {'+'.join(O0_STAGES[i])} "
               f"({len(cur)} lanes): active {o0_act:.2f} + reserved {o0_res:.2f} + worst-case {need:.2f} <= {O0_CAP}")
        os.makedirs(f"{RESO}/o0", exist_ok=True)
        open(f"{RESO}/o0/releases.md", "a").write(f"- {msg}\n")
        msgs.append(msg)
        o0_res += need
    return msgs


def coverage():
    tgt = {}
    for f in sorted(glob.glob(f"{OUTO}/manifest/targets*.json")):
        try:
            tgt.update(json.load(open(f)))
        except (OSError, ValueError):
            pass
    cov = []
    for f in sorted(glob.glob(f"{OUTO}/**/*.jsonl", recursive=True)):
        if "/logs/" in f or "/manifest/" in f:
            continue
        rel = os.path.relpath(f, OUTO)
        ks = set()
        for l in open(f, errors="replace"):
            m = re.search(r'"key": "([^"]+)"', l[:400])
            if m:
                ks.add(m.group(1))
        t = tgt.get(rel)
        cov.append(dict(kind="keys", item=rel, realized=len(ks), target="" if t is None else t,
                        pending="" if t is None else max(0, int(t) - len(ks))))
    tk = f"{RESO}/o0/topup_keys.csv"
    if os.path.exists(tk):
        for r in csv.DictReader(open(tk)):
            cov.append(dict(kind="o0_block_ids", item=r["block"], realized=r["ids_complete"], target=r["n_ids"],
                            pending=r["ids_pending"], note=f"known pending keys {r['pending_known']}; writers missing "
                                                          f"{r['writers_missing']}"))
    return cov


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", action="store_true")
    a = ap.parse_args()
    os.makedirs(RESO, exist_ok=True)
    t0, now = start_time(), dt.datetime.now()
    log = main_log()
    st = json.load(open(f"{LOG}/dispatch_i.json")) if os.path.exists(f"{LOG}/dispatch_i.json") else {}
    steps = set(sh("squeue -s -u $USER -h -o '%j'").split())
    if os.path.exists("src/o0_n2.py") and os.path.exists("outputs/phase_o/o0/manifest_topup.json"):
        sh(".venv/bin/python src/o0_n2.py --task keys > /dev/null 2>&1")
    rows, costs = [], []
    for L, src in load_lanes(lane_files()):
        s = lane_state(L, st, log, steps)
        act = active_hours(L["tag"], t0)
        rv = lane_reserve(L, s, act)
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
                          status=s, active_gpu_hours=act, reserve_gpu_hours=round(rv, 3), source="gpu_samples"))
    o_tags = {r["lane"] for r in rows}
    non_o = 0.0
    for L, _ in load_lanes(ALL_LANE_FILES + lane_files("script/lanes_m*.json") + lane_files("script/lanes_n*.json")):
        if L["tag"] not in o_tags:
            non_o += active_hours(L["tag"], t0)
    alloc = allocations(t0, now)
    tot_alloc = sum(x["gpu_hours"] for x in alloc)
    o_act = sum(c["active_gpu_hours"] for c in costs)
    idle = max(0.0, tot_alloc - o_act - non_o)
    res_run = sum(x["reserve_gpu_hours"] for x in alloc if x["state"] == "RUNNING")
    res_pend = sum(x["reserve_gpu_hours"] for x in alloc if x["state"] == "PENDING")
    res_lanes = sum(c["reserve_gpu_hours"] for c in costs)
    ngpu_now = sum(x["gpus"] for x in alloc if x["state"] == "RUNNING")
    head_alloc = BUDGET - tot_alloc
    head_after_running = head_alloc - res_run
    hrs_left = head_alloc / ngpu_now if ngpu_now else float("inf")
    exhaust = (now + dt.timedelta(hours=hrs_left)).strftime("%Y-%m-%d %H:%M") if ngpu_now and head_alloc > 0 else (
        "already exhausted" if head_alloc <= 0 else "n/a")
    groups = collections.defaultdict(float)
    for c in costs:
        groups[c["group"]] += c["active_gpu_hours"]
    summ = [dict(kind="summary", lane="ALLOCATED wtg_i_* holders since phase_o_start (GPUs x wall time, incl. idle)",
                 allocated_gpu_hours=round(tot_alloc, 3)),
            dict(kind="summary", lane="ACTIVE Phase O runner GPU-hours (all lanes_o*)", active_gpu_hours=round(o_act, 3)),
            dict(kind="summary", lane="ACTIVE non-Phase-O lanes on the same holders", active_gpu_hours=round(non_o, 3)),
            dict(kind="summary", lane="IDLE holder GPU-hours (allocated - all active)", allocated_gpu_hours=round(idle, 3))]
    summ += [dict(kind="group", lane=f"ACTIVE group {g}", group=g, active_gpu_hours=round(v, 3)) for g, v in sorted(groups.items())]
    summ += [dict(kind="reservation", lane="running holders: remaining walltime x GPUs (worst case)",
                  reserve_gpu_hours=round(res_run, 2)),
             dict(kind="reservation", lane="pending holders: full time limit x GPUs if they start", reserve_gpu_hours=round(res_pend, 2)),
             dict(kind="reservation", lane="Phase O lanes not completed: worst-case remaining (active basis)",
                  reserve_gpu_hours=round(res_lanes, 2)),
             dict(kind="budget", lane="first-wave ceiling (allocated basis)", allocated_gpu_hours=BUDGET,
                  remaining=round(head_alloc, 2)),
             dict(kind="budget", lane="headroom after running holders' worst-case remaining", remaining=round(head_after_running, 2)),
             dict(kind="budget", lane="O2-O4 reserve (>= 50% of ceiling)", allocated_gpu_hours=BUDGET * O234_RESERVE,
                  active_gpu_hours=round(sum(v for g, v in groups.items() if g in ("o2", "o3", "o4")), 3)),
             dict(kind="budget", lane="O0 cap (active basis)", allocated_gpu_hours=O0_CAP, active_gpu_hours=round(groups.get("o0", 0), 3),
                  remaining=round(O0_CAP - groups.get("o0", 0), 3))]
    rel = release_o0(rows, costs) if a.release else []
    if rel:  # re-read states after a release
        for r in rows:
            for L, _ in load_lanes(["script/lanes_oa.json"]):
                if L["tag"] == r["lane"] and not L.get("hold") and r["status"].startswith("held"):
                    r["status"] = "queued (released)"
    wcsv(f"{RESO}/costs.csv", summ + costs + [
        dict(kind="allocation", lane=x["name"], job=x["job"], ngpu=x["gpus"], status=x["state"], allocated_gpu_hours=x["gpu_hours"],
             reserve_gpu_hours=x["reserve_gpu_hours"], source=f"sacct {x['start']}..{x['end']} limit {x['limit_h']:.2f} h")
        for x in alloc])
    cov = coverage()
    wcsv(f"{RESO}/coverage.csv", cov)
    n = collections.Counter(r["status"].split(" ")[0] for r in rows)
    with open(f"{RESO}/STATUS.md.tmp", "w") as fh:
        w = lambda s="": fh.write(s + "\n")
        w(f"# Phase O status — {time.strftime('%Y-%m-%d %H:%M %Z')}")
        w()
        w(f"Plan: docs/phase-o-intermediate-results.md. Lane files: {', '.join(lane_files()) or 'none'}. Lanes "
          f"({len(rows)}): " + (", ".join(f"{v} {k}" for k, v in sorted(n.items())) or "none") + ".")
        w()
        w("## Budget (first wave, from " + t0.isoformat() + ")")
        w()
        w("| quantity | GPU-h |\n|---|---|")
        w(f"| **allocated** to every wtg_i_* holder (GPUs x wall time, idle included) | **{tot_alloc:.1f} / {BUDGET:.0f}** |")
        w(f"| active Phase O runners | {o_act:.1f} |")
        w(f"| active non-Phase-O lanes (I-N) on the same holders | {non_o:.1f} |")
        w(f"| idle holder time (allocated - all active) | {idle:.1f} |")
        w(f"| remaining headroom, allocated basis | {head_alloc:.1f} |")
        w(f"| worst-case remaining of RUNNING holders (walltime x GPUs) | {res_run:.1f} |")
        w(f"| headroom after that reservation | {head_after_running:.1f} |")
        w(f"| pending holders' full limits (reservation if they all start) | {res_pend:.1f} |")
        w(f"| Phase O lanes' worst-case remaining (active basis) | {res_lanes:.1f} |")
        w(f"| O0 active / cap (active basis) | {groups.get('o0', 0):.1f} / {O0_CAP:.0f} |")
        w(f"| O2-O4 active / reserve | {sum(v for g, v in groups.items() if g in ('o2', 'o3', 'o4')):.1f} / {BUDGET * O234_RESERVE:.0f} |")
        w()
        w(f"GPUs allocated right now: {ngpu_now}. At this allocation the 96 GPU-h ceiling (allocated basis) is "
          f"{'exhausted' if head_alloc <= 0 else f'exhausted after {hrs_left:.1f} more wall hours (about {exhaust})'}; "
          f"it allows {max(0.0, head_alloc):.1f} more GPU-hours in total, whether used or idle. Holders are kept and "
          f"replenished continuously by user decision (2027-01-01 ~12:00; deviations_parts/a.md), so idle holder time "
          f"counts against the ceiling. By user instruction (2027-01-01 12:10) the 96 GPU-h ceiling and the 20 GPU-h O0 cap are "
          f"REPORTED ONLY, not gates: every runnable lane runs whenever GPUs are free. Over-ceiling use is shown here, never "
          f"hidden. Details: [costs.csv](costs.csv).")
        w()
        if rel:
            w("Releases this run: " + "; ".join(rel))
            w()
        w("| lane | file | group | status | job | launches | started | after | last progress |")
        w("|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            w(f"| {r['lane']} | {r['file']} | {r['group']} | {r['status']} | {r['job']} | {r['launches']} | {r['started']} | "
              f"{r['after']} | {r['last']} |")
        w()
        w("## Coverage (unique keys; ids and text stay private under outputs/phase_o)")
        w()
        w("| kind | item | realized | target | pending |\n|---|---|---|---|---|")
        for c in cov:
            w(f"| {c['kind']} | {c['item']} | {c['realized']} | {c['target']} | {c['pending']} |")
        w()
        w("## Allocations since the Phase O start (sacct)")
        w()
        w("| job | name | state | GPUs | hours in window | GPU-h | worst-case reserve GPU-h |\n|---|---|---|---|---|---|---|")
        for x in alloc:
            w(f"| {x['job']} | {x['name']} | {x['state']} | {x['gpus']} | {x['window_hours']} | {x['gpu_hours']} | "
              f"{x['reserve_gpu_hours']} |")
        w()
        w("## Outstanding lanes and exact resume commands")
        w()
        out = [r for r in rows if r["status"] != "completed"]
        if out:
            w("Runners skip keys already written. `bash script/phase_o.sh resume` checks the dispatcher and reporter; held "
              "lanes are released with `bash script/phase_o.sh submit --lanes TAG[,TAG]` (O0 blocks: automatically by the "
              "budget gate in `python src/o_status.py --release`).")
            w()
            for r in out:
                w(f"- `{r['lane']}` ({r['status']}): `{r['cmd']}`")
        else:
            w("None.")
        w()
        w("## Live queue\n\n```\n" + sh("squeue -u $USER -h -o '%A %j %T %M %L %b %N'") + "```")
    os.replace(f"{RESO}/STATUS.md.tmp", f"{RESO}/STATUS.md")
    print(f"[o status] {dict(n)} allocated {tot_alloc:.1f} active O {o_act:.1f} non-O {non_o:.1f} idle {idle:.1f} "
          f"headroom {head_alloc:.1f} (after running reserve {head_after_running:.1f})", *rel)


if __name__ == "__main__":
    main()
