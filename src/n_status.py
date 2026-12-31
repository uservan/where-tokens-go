"""Phase N run status -> results/phase_n/{STATUS.md, costs.csv} (CPU; safe while lanes run).

Lanes: every script/lanes_n*.json file (lanes_n.json = shared group caps; lanes_n<lane>.json = one lane agent each).
They run under the ONE shared dispatcher (script/dispatch_i.py, Slurm job wtgi_disp) and its single GPU cap.
State per lane (queued work is never shown as complete):
  completed   '[i] TAG all done' is in outputs/phase_i/logs/i.log (every task exited 0)
  running     a live Slurm step named TAG
  incomplete  a run ended with failed tasks (relaunched; runners resume by key)
  quarantined launched max_launch (6) times
  held        the lane has a "hold" reason (never launched)
  queued      waiting for dependencies or a GPU
costs.csv separates
  allocated   GPU-hours of every wtg_i_* holder overlapping [phase_n_start, now] (sacct; clipped to the window).
              Holders are deliberately kept queued/running even when idle (user instruction), so allocated hours
              INCLUDE idle holders and the Phase I / J-L / M lanes sharing them;
  active      Phase N runner GPU-hours: per-GPU nvidia-smi samples in outputs/phase_i/logs/gpu_TAG.csv (one line per
              GPU-minute) falling after phase_n_start; fallback i.log 'server up' -> 'all done'/'incomplete' spans x ngpu;
  budget      the 96 GPU-hour first-wave ceiling (allocated basis) and the 40% N5 reserve (38.4 h).
Output key counts: unique "key" per jsonl under outputs/phase_n/ (no ids or text are written to results/).
Pending keys: outputs/phase_n/manifest/targets.json ({relative jsonl: target count}) if lane owners write it.
  python src/n_status.py
"""
import collections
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
RESN = "results/phase_n"
OUTN = "outputs/phase_n"
START_FILE = f"{OUTN}/manifest/phase_n_start.txt"
BUDGET = 96.0
N5_RESERVE = 0.40
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


def start_time():
    try:
        s = open(START_FILE).read().strip()
        return dt.datetime.fromisoformat(s).replace(tzinfo=None)
    except (OSError, ValueError):
        return dt.datetime(2026, 12, 31, 3, 53, 45)


def lane_files():
    return sorted(glob.glob("script/lanes_n*.json"))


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
    seen = set()
    if os.path.exists(path):
        for l in open(path, errors="replace"):
            try:
                k = json.loads(l).get("key")
            except (json.JSONDecodeError, AttributeError):
                continue
            if k:
                seen.add(k)
    return len(seen)


def parse_date(s):
    """'Thu Dec 31 03:22:01 AM EST 2026' / 'Wed Dec 30 22:09:16 EST 2026' -> naive local datetime (or None)."""
    m = re.search(r"([A-Z][a-z]{2})\s+(\d{1,2})\s+(\d{1,2}):(\d{2}):(\d{2})\s*(AM|PM)?\s+[A-Z]{2,5}\s+(\d{4})", s)
    if not m:
        return None
    mo, d, H, M, S, ap, Y = m.groups()
    H = int(H)
    if ap == "PM" and H < 12:
        H += 12
    if ap == "AM" and H == 12:
        H = 0
    return dt.datetime(int(Y), MON[mo], int(d), H, int(M), int(S))


def sacct_rows(t0):
    out = sh(f"sacct -u $USER -S {t0.strftime('%Y-%m-%dT%H:%M:%S')} -X -n -P "
             f"-o JobID,JobName,State,Start,End,AllocTRES,NodeList")
    now = dt.datetime.now()
    rows = []
    for l in out.splitlines():
        p = l.split("|")
        if len(p) < 7:
            continue
        rows.append(p)
    res = []
    for jid, name, state, st, en, tres, node in rows:
        if not name.startswith(("wtg_i_", "wtgn_")):
            continue
        g = re.search(r"gres/gpu=(\d+)", tres)
        c = re.search(r"cpu=(\d+)", tres)
        try:
            s = dt.datetime.fromisoformat(st)
        except ValueError:
            continue  # pending: never allocated
        try:
            e = dt.datetime.fromisoformat(en)
        except ValueError:
            e = now
        a, b = max(s, t0), min(e, now)
        h = max(0.0, (b - a).total_seconds() / 3600)
        res.append(dict(job=jid, name=name, state=state.split(" ")[0], node=node, start=st, end=en,
                        gpus=int(g.group(1)) if g else 0, window_hours=round(h, 3),
                        gpu_hours=round((int(g.group(1)) if g else 0) * h, 3),
                        cpu_hours=round((int(c.group(1)) if c else 0) * h, 3)))
    return res


def active_hours(tag, ngpu, t0, main_log):
    """-> (gpu-hours, source). nvidia-smi samples (one line per GPU per minute) after t0, else i.log spans."""
    f = f"{LOG}/gpu_{tag}.csv"
    if os.path.exists(f):
        n = 0
        for l in open(f, errors="replace"):
            try:
                ts = dt.datetime.strptime(l.split(",")[0].strip()[:19], "%Y/%m/%d %H:%M:%S")
            except ValueError:
                continue
            if ts >= t0:
                n += 1
        return round(n / 60, 3), "gpu_samples"
    spans, cur = 0.0, None
    for l in main_log.splitlines():
        if not l.startswith(f"[i] {tag} "):
            continue
        t = parse_date(l)
        if t is None:
            continue
        if " server up " in l:
            cur = t
        elif (" all done" in l or " incomplete" in l or " server failed" in l) and cur:
            spans += max(0.0, (t - max(cur, t0)).total_seconds() / 3600)
            cur = None
    if cur:
        spans += max(0.0, (dt.datetime.now() - max(cur, t0)).total_seconds() / 3600)
    return round(spans * ngpu, 3), "i.log spans" if spans else "none"


def lane_rows():
    t0 = start_time()
    st = json.load(open(f"{LOG}/dispatch_i.json")) if os.path.exists(f"{LOG}/dispatch_i.json") else {}
    main_log = open(f"{LOG}/i.log", errors="replace").read() if os.path.exists(f"{LOG}/i.log") else ""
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
        last = ""
        if os.path.exists(rl):
            ls = [x for x in open(rl, errors="replace").read().splitlines() if x.startswith("[")]
            last = ls[-1][:110].replace("|", "/") if ls else ""
        rows.append(dict(lane=t, file=src, group=L.get("group", ""), status=state, job=s.get("job", ""),
                         host=s.get("host_type", ""), launches=s.get("n_launch", ""), started=s.get("t", ""),
                         after=",".join(L.get("after", [])), failed=";".join(f"{k}x{v}" for k, v in failed.items()),
                         last=last, cmd=L.get("cmd", "")))
        gh, src_h = active_hours(t, L.get("ngpu", 1), t0, main_log)
        cost.append(dict(kind="active", lane=t, group=L.get("group", ""), file=src, job=s.get("job", ""),
                         ngpu=L.get("ngpu", 0), active_gpu_hours=gh, source=src_h))
    return rows, cost


def coverage():
    cov = []
    tgt = {}
    if os.path.exists(f"{OUTN}/manifest/targets.json"):
        try:
            tgt = json.load(open(f"{OUTN}/manifest/targets.json"))
        except (OSError, json.JSONDecodeError):
            tgt = {}
    for f in sorted(glob.glob(f"{OUTN}/**/*.jsonl", recursive=True)):
        if "/logs/" in f or "/manifest/" in f:
            continue
        rel = os.path.relpath(f, OUTN)
        n = nkeys(f)
        t = tgt.get(rel)
        cov.append(dict(file=rel, unique_keys=n, target=t if t is not None else "",
                        pending=(max(0, int(t) - n) if t not in (None, "") else "")))
    return cov


def main():
    os.makedirs(RESN, exist_ok=True)
    t0 = start_time()
    rows, cost = lane_rows()
    alloc = sacct_rows(t0)
    cov = coverage()
    tot_act = sum(c["active_gpu_hours"] for c in cost)
    n5_act = sum(c["active_gpu_hours"] for c in cost if c["group"] == "n5")
    tot_alloc = sum(a["gpu_hours"] for a in alloc if a["name"].startswith("wtg_i_"))
    summary = [
        dict(kind="summary", lane="ALLOCATED wtg_i_* holders since phase_n_start (incl. idle holders and non-N lanes)",
             allocated_gpu_hours=round(tot_alloc, 3)),
        dict(kind="summary", lane="ACTIVE Phase N runner GPU-hours (all n* lanes)", active_gpu_hours=round(tot_act, 3)),
        dict(kind="summary", lane="ACTIVE N5 runner GPU-hours", active_gpu_hours=round(n5_act, 3)),
        dict(kind="budget", lane="first-wave ceiling (allocated basis)", allocated_gpu_hours=BUDGET,
             remaining=round(BUDGET - tot_alloc, 3)),
        dict(kind="budget", lane="N5 reserve (40% of ceiling)", allocated_gpu_hours=round(BUDGET * N5_RESERVE, 2)),
        dict(kind="budget", lane="non-N5 share (60% of ceiling) vs active non-N5",
             allocated_gpu_hours=round(BUDGET * (1 - N5_RESERVE), 2), active_gpu_hours=round(tot_act - n5_act, 3)),
    ]
    wcsv(f"{RESN}/costs.csv", summary + cost +
         [dict(kind="allocation", lane=a["name"], job=a["job"], ngpu=a["gpus"], allocated_gpu_hours=a["gpu_hours"],
               cpu_hours=a["cpu_hours"], state=a["state"], node=a["node"], source=f"sacct {a['start']}..{a['end']}")
          for a in alloc])
    wcsv(f"{RESN}/coverage_keys.csv", cov)
    n = collections.Counter(r["status"].split(" ")[0] for r in rows)
    q = sh("squeue -u $USER -h -o '%A %j %T %M %L %b %N'")
    with open(f"{RESN}/STATUS.md.tmp", "w") as fh:
        w = lambda s="": fh.write(s + "\n")
        w(f"# Phase N status — {time.strftime('%Y-%m-%d %H:%M %Z')}")
        w()
        w(f"Plan: docs/phase-n-cross-model-evidence.md. Lane files: {', '.join(lane_files()) or 'none yet'}. "
          f"Lanes ({len(rows)}): " + (", ".join(f"{v} {k}" for k, v in sorted(n.items())) or "none") + ".")
        w()
        w(f"**Budget (first wave from {t0.isoformat()}).** Allocated GPU-hours of every wtg_i_* holder since then "
          f"(sacct, clipped to the window): **{tot_alloc:.1f} / {BUDGET:.0f}**. These hours include idle holders, "
          f"which are kept queued and running on purpose (user instruction), and the Phase I / J-L / M lanes that "
          f"share them. Active Phase N runner GPU-hours: {tot_act:.1f} (N5 {n5_act:.1f}; reserve "
          f"{BUDGET * N5_RESERVE:.1f}). Details: [costs.csv](costs.csv).")
        w()
        w("Status meanings: completed = every task exited 0 ('[i] TAG all done'); running = live Slurm step; "
          "incomplete = failed tasks, relaunched and resumed by key; quarantined = launched 6 times; held = not "
          "released; queued = waiting for dependencies or a GPU. Queued work is never reported as complete.")
        w()
        w("| lane | file | group | status | Slurm job | launches | started | after | failed task exits | last progress |")
        w("|---|---|---|---|---|---|---|---|---|---|")
        for r in rows:
            w(f"| {r['lane']} | {r['file']} | {r['group']} | {r['status']} | {r['job']} | {r['launches']} | "
              f"{r['started']} | {r['after']} | {r['failed']} | {r['last']} |")
        if not rows:
            w("| (no Phase N GPU lanes yet) | | | | | | | | | |")
        w()
        w("## Outputs (unique keys under outputs/phase_n; ids and text stay private)")
        w()
        w("| file | keys | target | pending keys |\n|---|---|---|---|")
        for c in cov:
            w(f"| {c['file']} | {c['unique_keys']} | {c['target']} | {c['pending']} |")
        if not cov:
            w("| (none yet) | | | |")
        w()
        w("## Allocations since the Phase N start (sacct, real job IDs)")
        w()
        w("| job | name | state | node | GPUs | hours in window | GPU-h | CPU-h |\n|---|---|---|---|---|---|---|---|")
        for a in alloc:
            w(f"| {a['job']} | {a['name']} | {a['state']} | {a['node']} | {a['gpus']} | {a['window_hours']} | "
              f"{a['gpu_hours']} | {a['cpu_hours']} |")
        w()
        out = [r for r in rows if r["status"] != "completed"]
        w("## Outstanding lanes and exact resume commands")
        w()
        if out:
            w("Every runner skips keys already written. `bash script/phase_n.sh resume` checks that the shared "
              "dispatcher and the reporter are queued; the dispatcher relaunches the lanes below (holders stay queued):")
            w()
            for r in out:
                w(f"- `{r['lane']}` ({r['status']}): `{r['cmd']}`")
        else:
            w("None." if rows else "No Phase N GPU lanes submitted yet.")
        w()
        w("## Live queue\n\n```\n" + q + "```")
    os.replace(f"{RESN}/STATUS.md.tmp", f"{RESN}/STATUS.md")
    print(f"[n status] {dict(n)} allocated {tot_alloc:.1f} GPU-h, active {tot_act:.1f}")


if __name__ == "__main__":
    main()
