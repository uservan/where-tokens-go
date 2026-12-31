"""Phase N2 progress, throughput and projected GPU-hours (CPU; safe while lanes run).
Per output file: keys written vs target, generated tokens, lane GPU-hours (i.log 'server up' -> last task line, per
launch), tokens per GPU-second; projection = remaining jobs x observed mean job cost. Pending keys are recomputed by the
runners themselves (resume by key); the costed resume commands are the lane commands in script/lanes_n2.json.
  .venv/bin/python src/n2_status.py -> results/phase_n/n2/progress.csv (+ outputs/phase_n/manifest/targets.json entries)
"""
import collections
import datetime as dt
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n2_common import GEN, LOG, MAIN_CUT, RES, SD, items, load_jsonl, round_robin  # noqa: E402
from jkl_common import locked, wcsv  # noqa: E402


def lane_hours():
    span, up = collections.defaultdict(float), {}
    if not os.path.exists(LOG):
        return span
    for l in open(LOG):
        m = re.match(r"\[i\] (n2\w+) (server up|task|all done|incomplete).* (\w{3} \w{3} +\d+ [\d:]+ (?:[AP]M )?\w+ \d{4})$", l.strip())
        if not m:
            continue
        tag, ev, ts = m.groups()
        try:
            t = dt.datetime.strptime(re.sub(r" [A-Z]{3,4} (\d{4})$", r" \1", ts), "%a %b %d %I:%M:%S %p %Y") if re.search(r" [AP]M ", ts) \
                else dt.datetime.strptime(re.sub(r" [A-Z]{3,4} (\d{4})$", r" \1", ts), "%a %b %d %H:%M:%S %Y")
        except ValueError:
            continue
        if ev == "server up":
            up[tag] = t
        elif tag in up:
            span[tag] += (t - up[tag]).total_seconds() / 3600
            up[tag] = t
    now = dt.datetime.now()
    for tag, t in up.items():   # still running
        if (now - t).total_seconds() < 86400:
            span[tag + " (running)"] += (now - t).total_seconds() / 3600
    return span


def targets():
    nat = items("nat")
    T = {}
    for m, (S, D) in SD.items():
        per = 10 if m == "ouro" else 0
        n = len(round_robin(nat, per))
        for P in (S, D):
            T[f"w_nat_{m}_p{P}.jsonl"] = n
            if m != "ouro":
                T[f"w_syn_{m}_p{P}.jsonl"] = 960
        if m != "ouro":
            for P in {"dory": (2,), "tml": (3,)}[m]:
                T[f"w_nat_{m}_p{P}.jsonl"] = sum(q["sub20"] for q in nat)
        # continuation target: 2 seeds x live writers at the cut (known once writers exist)
        W = {P: {r["qid"]: r for r in load_jsonl(f"{GEN}/w_nat_{m}_p{P}.jsonl")} for P in (S, D)}
        live = sum(1 for P in (S, D) for r in W[P].values() if r["n_reason"] - r["n_header"] > MAIN_CUT)
        sub = {q["qid"] for q in nat if q["sub20"]}
        extra = sum(1 for P in (S, D) for q, r in W[P].items() if q in sub for c in (128, 2048) if r["n_reason"] - r["n_header"] > c)
        arms = 3 * sum(1 for P in (S, D) for q, r in W[P].items() if q in sub and r["n_reason"] - r["n_header"] > MAIN_CUT)
        for R in (S, D):
            T[f"c_{m}_r{R}.jsonl"] = 2 * (live + (0 if m == "ouro" else extra + arms))
    return T


def main():
    T = targets()
    hours = lane_hours()
    rows = []
    for f in sorted(set(T) | {os.path.basename(p) for p in glob.glob(f"{GEN}/*.jsonl")}):
        R = load_jsonl(f"{GEN}/{f}")
        keys = {r["key"] for r in R}
        tok = sum(r.get("n_gen", 0) for r in R)
        tsec = [r.get("t_sec", 0) for r in R]
        rows.append(dict(file=f, written=len(keys), target=T.get(f), remaining=max(0, (T.get(f) or 0) - len(keys)),
                         tokens=tok, mean_tokens=round(tok / max(1, len(R)), 1),
                         capped=sum(r.get("finish") == "length" for r in R)))
    for tag, h in sorted(hours.items()):
        rows.append(dict(file=f"lane:{tag}", gpu_hours=round(h, 3)))
    wcsv(f"{RES}/progress.csv", rows)
    p = "outputs/phase_n/manifest/targets.json"
    with locked(p):
        old = json.load(open(p)) if os.path.exists(p) else {}
        old.update({f"n2/gen/{k}": v for k, v in T.items()})
        json.dump(old, open(p, "w"), indent=1)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
