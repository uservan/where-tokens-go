"""Phase H run status: results/phase_h/STATUS.md, coverage.csv, costs.csv (CPU; safe to run any time).

Coverage counts unique keys in outputs/phase_h/gen against frozen targets; a lane is 'completed' only when
outputs/logs/v3.log has its 'all done' line, 'running' when the dispatcher state shows a live allocation, else 'queued'.
  python src/h_status.py
"""
import csv
import glob
import json
import os
import re
import subprocess
import time

from h_gen import load_jsonl

GEN = "outputs/phase_h/gen"
RES = "results/phase_h"
SD = {"tml": (1, 5), "dory": (1, 4)}
MID = {"tml": 3, "dory": 2}


def targets():
    t = []
    for m, (S, D) in SD.items():
        for P in (S, D):
            t += [("h2", m, P, "natural", 8101, 4800), ("h2", m, P, "natural", 8102, 4800),
                  ("h3", m, P, "compact", 8101, 1200), ("h3", m, P, "prose", 8101, 1200)]
            for arm in ("intact", "deleted", "neutral", "incorrect", "superseded"):
                t += [("h4", m, P, arm, 8101, 800), ("h4", m, P, arm, 8102, 800)]
            t += [("h6", m, P, "both_orders", s, 600) for s in (8101, 8102, 8103)]
        t += [("h2", m, MID[m], "natural", s, 4800) for s in (8101, 8102)]
        t += [("h5", m, S, "S_reader_paths", None, 4800), ("h5", m, D, "all_D_paths", None, 960)]
    return t


def counts():
    c = {}
    for f in glob.glob(f"{GEN}/*.jsonl"):
        name = os.path.basename(f)[:-6]
        if name.startswith("h5repro"):
            continue
        rows = {r["key"]: r for r in load_jsonl(f)}.values()
        task = name.split("_")[0]
        for r in rows:
            if task in ("h2", "h3", "h4"):
                k = (task, r["model"], r["P"], r["arm"], r["seed"], r.get("budget"))
            elif task == "h5":
                k = ("h5", r["model"], r["P"], "all_D_paths" if r["arm"] == "all_D" else "S_reader_paths", None, None)
            elif task == "h6":
                k = ("h6", r["model"], r["P"], "both_orders", r["seed"], None)
            elif task == "h6prob":
                k = ("h6prob", r["model"], r["reader"], f"cut{r['cut']}", None, None)
            else:
                k = (task, r.get("model"), r.get("P"), r.get("arm"), r.get("seed"), None)
            c[k] = c.get(k, 0) + 1
    return c


def lanes():
    cfg = json.load(open("script/lanes_v3.json"))
    st = json.load(open("outputs/logs/dispatch_v3.json")) if os.path.exists("outputs/logs/dispatch_v3.json") else {}
    main = open("outputs/logs/v3.log").read() if os.path.exists("outputs/logs/v3.log") else ""
    live = set(subprocess.run("squeue -u $USER -h -t R -o %A", shell=True, capture_output=True, text=True).stdout.split())
    out = []
    for L in cfg["lanes"]:
        if L.get("pool") != "h":
            continue
        t = L["tag"]
        s = st.get(t, {})
        if f"[v3] {t} all done" in main:
            status = "completed"
        elif s and s.get("job") in live:
            status = "running"
        else:
            status = "queued"
        log = f"outputs/logs/v3_{t}.log"
        last = ""
        if os.path.exists(log):
            ls = [l.strip() for l in open(log) if l.startswith("[h")]
            last = ls[-1] if ls else ""
        fails = len(re.findall(rf"\[v3\] {t} task .* exit=[1-9]", main))
        out.append(dict(lane=t, status=status, job=s.get("job", ""), gpus=s.get("gpus", ""), started=s.get("t", ""),
                        last_progress=last[:110], task_failures=fails, after=" ".join(L.get("after", [])),
                        resume=L["cmd"].replace("{gpu}", "<gpu>").replace("{port}", "<port>")))
    return out


def costs(lanes_):
    rows = []
    for L in lanes_:
        log = f"outputs/logs/v3_{L['lane']}.log"
        gh = sum(float(x) for x in re.findall(r"gpu_hours=([\d.]+)", open(log).read())) if os.path.exists(log) else 0.0
        rows.append(dict(lane=L["lane"], status=L["status"], gpu_hours_logged=round(gh, 3)))
    tok = {}
    for f in glob.glob(f"{GEN}/*.jsonl"):
        name = os.path.basename(f)[:-6]
        if name.startswith("h5repro"):
            continue
        R = list({r["key"]: r for r in load_jsonl(f)}.values())
        n = sum(r.get("n_gen", r.get("n_ext", 0)) or 0 for r in R)
        tsec = sum(r.get("t_sec", 0) for r in R)
        tok[name] = dict(file=name, rows=len(R), gen_tokens=n, mean_gen=round(n / max(1, len(R)), 1),
                         per_request_tok_s=round(n / tsec, 1) if tsec else "")
    return rows, list(tok.values())


def wcsv(path, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)


def main():
    os.makedirs(RES, exist_ok=True)
    c = counts()
    cov = []
    for task, m, P, arm, seed, tgt in targets():
        got = sum(v for k, v in c.items() if k[0] == task and k[1] == m and k[2] == P and k[3] == arm and (seed is None or k[4] == seed)
                  and (task != "h4" or k[5] == 4096))
        cov.append(dict(task=task, model=m, depth=P, arm=arm, seed=seed or "", target=tgt, done=got, pct=round(100 * got / tgt, 1)))
    for k, v in sorted(c.items(), key=str):
        if k[0] in ("h6prob", "pilot") or (k[0] == "h4" and k[5] == 8192):
            cov.append(dict(task=k[0] + ("_long" if k[0] == "h4" else ""), model=k[1], depth=k[2], arm=k[3], seed=k[4] or "",
                            target="", done=v, pct=""))
    wcsv(f"{RES}/coverage.csv", cov)
    L = lanes()
    cr, tk = costs(L)
    wcsv(f"{RES}/costs.csv", cr + [dict(lane="", status="", gpu_hours_logged="")] + tk)
    tot = sum(x["target"] for x in cov if x["target"] != "")
    done = sum(min(x["done"], x["target"]) for x in cov if x["target"] != "")
    gh = sum(x["gpu_hours_logged"] for x in cr)
    with open(f"{RES}/STATUS.md", "w") as fh:
        fh.write(f"# Phase H status — {time.strftime('%Y-%m-%d %H:%M %Z')}\n\n")
        fh.write(f"Planned generations completed: **{done:,} / {tot:,}** ({100 * done / max(1, tot):.1f}%). "
                 f"GPU-hours logged by finished tasks: {gh:.1f}. Concurrent Phase H GPU cap: "
                 f"{json.load(open('script/lanes_v3.json')).get('caps', {}).get('h')}.\n\n")
        fh.write("Lane states: completed = 'all done' logged; running = live Slurm allocation; queued = waiting for its "
                 "dependencies or a free GPU (never reported as completed).\n\n")
        fh.write("| lane | status | job | gpu | started | failures | last progress |\n|---|---|---|---|---|---|---|\n")
        for x in L:
            fh.write(f"| {x['lane']} | {x['status']} | {x['job']} | {x['gpus']} | {x['started']} | {x['task_failures']} | {x['last_progress']} |\n")
        fh.write("\n## Coverage (target vs done)\n\n| task | model | depth | arm | seed | done / target |\n|---|---|---|---|---|---|\n")
        for x in cov:
            if x["target"] != "":
                fh.write(f"| {x['task']} | {x['model']} | {x['depth']} | {x['arm']} | {x['seed']} | {x['done']} / {x['target']} |\n")
        fh.write("\n## Resume\n\nAll runners skip existing keys. To resume everything: `bash script/phase_h.sh resume` "
                 "(restarts the dispatcher, which relaunches unfinished lanes). Per-lane commands are in coverage/costs and "
                 "`script/lanes_v3.json`.\n")
    print(f"status: {done}/{tot} gpu_h={gh:.1f}")


if __name__ == "__main__":
    main()
