"""Phase Q run status -> results/phase_q/{STATUS.md, coverage.csv, costs.csv} (CPU; safe while lanes run).

Lanes: every script/lanes_oq*.json (tags phaseq_*), run by the ONE shared dispatcher (script/dispatch_i.py, Slurm job
wtgi_disp, global cap 8 shared with Phases I-P). Lane states: completed ('[i] TAG all done'), running (live Slurm step
named TAG), validation-blocked (runner logged VALIDATION-BLOCKED: nothing scored on an ungated runtime), incomplete
(failed tasks; relaunched, runners resume by key), quarantined (max launches), held (validity hold), waiting (after).
Costs are TELEMETRY ONLY (no Phase Q GPU-hour limits): per lane GPU-hours occupied (nvidia-smi samples, one line per
GPU-minute in outputs/phase_i/logs/gpu_TAG.csv), active (utilization > 0) and idle (occupied, utilization 0).
  .venv/bin/python src/q_status.py [--release]   (--release: drop validity holds whose gate has passed, see release())
"""
import argparse
import collections
import glob
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q_common import DEPTHS, MAN, N_VALIDATED, OUT, RES, gate_ok, load_jsonl, load_rows  # noqa: E402
from jkl_common import wcsv  # noqa: E402

LOG = "outputs/phase_i/logs"


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


def lanes():
    out = []
    for f in sorted(glob.glob("script/lanes_oq*.json")):
        try:
            for L in json.load(open(f)).get("lanes", []):
                out.append(dict(L, _file=f))
        except ValueError:
            pass
    return out


def lane_state(L, main, st, steps):
    t = L["tag"]
    if f"[i] {t} all done" in main:
        rl = f"{LOG}/run_{t}.log"
        if os.path.exists(rl) and "VALIDATION-BLOCKED" in open(rl, errors="ignore").read()[-20000:]:
            return "validation-blocked"
        return "completed"
    s = st.get(t)
    if s and (s["job"], t) in steps:
        return "running"
    if L.get("hold"):
        return "held"
    if s and s.get("n_launch", 0) >= L.get("max_launch", 6):
        return "quarantined"
    if not all(f"[i] {a} all done" in main for a in L.get("after", [])):
        return "waiting"
    if s:
        return "incomplete (relaunch pending)"
    return "queued"


def gpu_hours(tag):
    p = f"{LOG}/gpu_{tag}.csv"
    if not os.path.exists(p):
        return 0.0, 0.0
    n = act = 0
    for line in open(p, errors="ignore"):
        parts = [x.strip() for x in line.split(",")]
        if len(parts) >= 3:
            n += 1
            try:
                act += float(parts[2].split()[0]) > 0
            except ValueError:
                pass
    return n / 60, act / 60


def coverage():
    rows = []
    U = load_jsonl(f"{MAN}/q0_units.jsonl") if os.path.exists(f"{MAN}/q0_units.jsonl") else []
    exp = collections.Counter(u["split"] for u in U)
    heavy = collections.Counter(u["split"] for u in U if u["heavy"])
    for m, ds in DEPTHS.items():
        for P in ds:
            got = collections.Counter(r["split"] for r in load_rows("q1", "q1", m, P))
            g = gate_ok(m, P)
            for s in ("pilot", "dev", "blind"):
                rows.append(dict(part="q1", model=m, depth=P, set=s, expected=exp[s], done=got[s],
                                 share=round(got[s] / exp[s], 4) if exp[s] else None,
                                 gate="n1-validated" if P in N_VALIDATED[m] and g is None else
                                 ("pass" if g else "fail" if g is False else "pending")))
        if m != "tml":
            st = []
            for p in sorted(glob.glob(f"{OUT}/q2/state_{m}*.jsonl")):
                st += load_jsonl(p)
            got = collections.Counter(r["split"] for r in st)
            gp = f"{OUT}/q2/gate_{m}.json"
            gate = json.load(open(gp)) if os.path.exists(gp) else None
            for s in ("dev", "blind"):
                rows.append(dict(part="q2_state", model=m, depth="all gated", set=s, expected=heavy[s], done=got[s],
                                 share=round(got[s] / heavy[s], 4) if heavy[s] else None,
                                 gate=";".join(f"{k}:{'ok' if v['ok'] else v['source']}" for k, v in gate.items()) if gate else "pending"))
        else:
            rows.append(dict(part="q2_state", model=m, depth="-", set="-", expected=0, done=0, share=None,
                             gate="unavailable (no validated TML HF path)"))
    return rows


def release(Ls):
    """drop validity holds whose gate now passes (never budget holds; Phase Q has none):
    phaseq_q2_{m}: >= 2 native depths pass q2_run.q2_gate."""
    from q2_run import q2_gate
    changed = []
    for f in sorted({L["_file"] for L in Ls if L["_file"].endswith("lanes_oqa.json")}):
        c = json.load(open(f))
        ch = False
        for L in c["lanes"]:
            if not L.get("hold") or not L["tag"].startswith("phaseq_q2_"):
                continue
            m = L["tag"].split("_")[2]
            ok = [P for P in DEPTHS[m] if q2_gate(m, P)[0]]
            if len(ok) >= 2:
                changed.append((L["tag"], L.pop("hold"), ok))
                ch = True
        if ch:
            json.dump(c, open(f + ".tmp", "w"), indent=1)
            os.replace(f + ".tmp", f)
    for t, h, ok in changed:
        print(f"[q_status] released {t} (gate passed at depths {ok}; was held: {h})")
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", action="store_true")
    a = ap.parse_args()
    Ls = lanes()
    if a.release:
        release(Ls)
        Ls = lanes()
    main_log = open(f"{LOG}/i.log", errors="ignore").read() if os.path.exists(f"{LOG}/i.log") else ""
    st = json.load(open(f"{LOG}/dispatch_i.json")) if os.path.exists(f"{LOG}/dispatch_i.json") else {}
    steps = set()
    for line in sh("squeue -s -u $USER -h -o '%i %j'").splitlines():
        p = line.split()
        if len(p) == 2:
            steps.add((p[0].split(".")[0], p[1]))
    rows, cost = [], []
    for L in Ls:
        s = lane_state(L, main_log, st, steps)
        occ, act = gpu_hours(L["tag"])
        d = st.get(L["tag"], {})
        rows.append(dict(tag=L["tag"], file=os.path.basename(L["_file"]), group=L.get("group"), prio=L.get("prio", 5),
                         state=s, job=d.get("job"), launches=d.get("n_launch", 0), last_launch=d.get("t"),
                         hold=L.get("hold") or ""))
        cost.append(dict(tag=L["tag"], group=L.get("group"), gpu_hours_occupied=round(occ, 3), gpu_hours_active=round(act, 3),
                         gpu_hours_idle=round(occ - act, 3), launches=d.get("n_launch", 0)))
    cov = coverage()
    os.makedirs(RES, exist_ok=True)
    wcsv(f"{RES}/coverage.csv", cov)
    tot = dict(tag="TOTAL", group="", gpu_hours_occupied=round(sum(c["gpu_hours_occupied"] for c in cost), 3),
               gpu_hours_active=round(sum(c["gpu_hours_active"] for c in cost), 3),
               gpu_hours_idle=round(sum(c["gpu_hours_idle"] for c in cost), 3), launches=sum(c["launches"] for c in cost))
    wcsv(f"{RES}/costs.csv", cost + [tot])
    by = collections.Counter(r["state"] for r in rows)
    holders = sh("squeue -u $USER -h -o '%i %j %T %b' | grep wtg_i_").splitlines()
    L_ = [f"# Phase Q status ({time.strftime('%Y-%m-%d %H:%M %Z')})", "",
          "Generated by `src/q_status.py` (lane QA). Plan: docs/phase-q-loop-accumulation.md. One shared dispatcher "
          "(wtgi_disp, global cap 8 GPUs with Phases I-P); Phase Q lanes live in `script/lanes_oq*.json`. "
          "GPU-hours are telemetry only (no Phase Q hour limits).", "",
          "Lane states: " + ", ".join(f"{k} {v}" for k, v in sorted(by.items())), "",
          f"Holders (wtg_i_*): {len(holders)} jobs: " + "; ".join(h.split()[0] + " " + h.split()[2] for h in holders[:20]), "",
          "| tag | group | prio | state | Slurm job | launches | last launch | hold |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L_.append(f"| {r['tag']} | {r['group']} | {r['prio']} | {r['state']} | {r['job'] or ''} | {r['launches']} | "
                  f"{r['last_launch'] or ''} | {r['hold'][:90]} |")
    L_ += ["", "## Coverage (results/phase_q/coverage.csv)", "", "| part | model | depth | set | done / expected | gate |",
           "|---|---|---|---|---|---|"]
    for c in cov:
        if c["set"] != "pilot":
            L_.append(f"| {c['part']} | {c['model']} | {c['depth']} | {c['set']} | {c['done']} / {c['expected']} | {c['gate']} |")
    L_ += ["", f"GPU telemetry: occupied {tot['gpu_hours_occupied']} h, active {tot['gpu_hours_active']} h, idle "
           f"{tot['gpu_hours_idle']} h over {tot['launches']} launches (results/phase_q/costs.csv).", "",
           "## Resume", "", "```", "bash script/phase_q.sh status     # this file", "bash script/phase_q.sh resume     # validate lane files, "
           "release validity holds whose gate passed, ensure the reporter", "bash script/phase_q.sh report     # statistics + REPORT.md",
           "```", "Runners resume by key; the dispatcher relaunches incomplete lanes (up to 6 launches)."]
    open(f"{RES}/STATUS.md", "w").write("\n".join(L_) + "\n")
    print(f"[q_status] {len(rows)} lanes: {dict(by)}")


if __name__ == "__main__":
    main()
