"""Phase F §5 (F3) analysis: prospective policies on held-out questions (text-mediated interventions).

Reconstructs every arm per (question, seed) from the stage files of src/f3_run.py; questions without an event keep the
SS trajectory for the RANDOM / TRIGGER / SHAM / SUSTAIN policies (policy estimates include non-triggered questions).
Per arm: valid answer, correct, capped, natural wrong ending, reasoning tokens, realized compute (loop passes =
depth x (generated tokens + replayed prefix tokens) summed over segments), wall time, number of segments.
Onset / recovery (token 8-grams, 128-token windows, thresholds frozen in calibration): onset at .25 (alt .50); recovery =
two consecutive windows < .10 after onset, or a valid correct answer; insufficient follow-up when fewer than two
windows remain. Rates per eligible question and time at risk (windows observed).
Contrasts (2000 qid bootstrap, seeds averaged within question): every arm vs SS; TRIGGER vs SHAM (main
intervention-specific test), TRIGGER vs RANDOM, SUSTAIN vs TRIGGER, DD vs SS, EARLY vs SS; also on triggered questions
only (conditional, descriptive).
  python src/f3_stats.py -> results/phase_f/intervention/{arms,contrasts,onset}.csv
"""
import argparse
import collections
import csv
import json
import os
import random

from transformers import AutoTokenizer

from d2_reanalysis import outcome
from c_run import sha
from f3_run import OUT, TH_ALT, TH_ON, TH_REC, W, onset, window_fracs
from force_answer import DEEP
from loops import MODELS

B = 2000
ARMS = ("SS", "DD", "EARLY", "RANDOM", "TRIGGER", "SHAM", "SUSTAIN")


def recovery(R, t0, correct):
    f = window_fracs(R)
    i0 = t0 // W
    rest = f[i0:]
    for j in range(1, len(rest)):
        if rest[j - 1] < TH_REC and rest[j] < TH_REC:
            return "recovered"
    if correct:
        return "recovered"
    return "insufficient_followup" if len(rest) < 2 else "not_recovered"


def first_onset(R, th):
    f = window_fracs(R)
    for i in range(1, len(f)):
        if f[i - 1] >= th and f[i] >= th:
            return (i + 1) * W
    return None


def boot(byq, seed):
    qs = sorted(byq)
    mu = sum(byq[q] for q in qs) / len(qs)
    rng = random.Random(seed)
    bs = sorted(sum(byq[rng.choice(qs)] for _ in qs) / len(qs) for _ in range(B))
    return mu, bs[int(.025 * B)], bs[int(.975 * B) - 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/phase_f/intervention")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    arms_rows, con_rows, on_rows = [], [], []
    for m in ("tml", "dory"):
        D = DEEP[m]
        st = {}
        for s in ("s1", "dd", "dw", "s2"):
            f = f"{OUT}/{m}_{s}.jsonl"
            st[s] = [json.loads(l) for l in open(f)] if os.path.exists(f) else []
        if not st["s1"]:
            continue
        tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
        cal = json.load(open(f"{OUT}/calibration_{m}.json"))
        sd = lambda *x: int(sha(["f3", m, *x])[:7], 16)
        cnt = lambda s: len(tok(s, add_special_tokens=False)["input_ids"])
        seg = {(r["arm"], r["seg"], r["dataset"], r["qid"], r["rep"]): r for s in st.values() for r in s}
        res = collections.defaultdict(dict)  # (ds, q, rep) -> arm -> metrics

        def finish(parts, prefix_ids, ds, gold):
            """parts: list of segment records in order; prefix_ids: SS reasoning ids before the first segment"""
            ids = list(prefix_ids)
            text = tok.decode(prefix_ids) if prefix_ids else ""
            passes = wall = 0
            for p in parts:
                ids += p["out_ids"]
                text += p["out"]
                passes += p["depth"] * (p["n_gen"] + p["replay_tokens"])
                wall += p["wall_sec"]
            last = parts[-1]
            o = outcome(m, ds, gold, text, len(ids), last["finish"], cnt)
            return dict(o, passes=passes, wall=wall, n_seg=len(parts), ids=ids)

        for r in st["s1"]:
            k = (r["dataset"], r["qid"], r["rep"])
            ds, q, rep, gold = *k, r["gold"]
            ss = finish([r], [], ds, gold)
            res[k]["SS"] = ss
            R = r["out_ids"][:r["n_reason"]]
            g = lambda arm, sg: seg.get((arm, sg, ds, q, rep))
            if g("DD", "full"):
                res[k]["DD"] = finish([g("DD", "full")], [], ds, gold)
            t_on = onset(R)
            t_r = random.Random(sd(ds, q, rep, "RANDOM")).choice(cal["onset_times"])
            has_event = {"EARLY": True, "RANDOM": t_r < len(R), "TRIGGER": t_on is not None, "SHAM": t_on is not None,
                         "SUSTAIN": t_on is not None}
            for arm in ("EARLY", "RANDOM", "TRIGGER", "SHAM"):
                w = g(arm, "win")
                if not has_event[arm]:
                    res[k][arm] = dict(ss, event=False)
                    continue
                if w is None:
                    continue  # event but window not generated yet (incomplete)
                parts = [w] + ([g(arm, "fin")] if w["finish"] == "length" and g(arm, "fin") else [])
                if w["finish"] == "length" and len(parts) == 1:
                    continue  # finish not yet generated
                res[k][arm] = dict(finish(parts, R[:w["t"]], ds, gold), event=True, t=w["t"])
            sr = g("SUSTAIN", "rest")
            if not has_event["SUSTAIN"]:
                res[k]["SUSTAIN"] = dict(ss, event=False)
            elif sr:
                res[k]["SUSTAIN"] = dict(finish([sr], R[:sr["t"]], ds, gold), event=True, t=sr["t"])
        # arm summaries
        for arm in ARMS:
            v = [x[arm] for x in res.values() if arm in x]
            if not v:
                continue
            arms_rows.append(dict(model=m, arm=arm, n=len(v), n_q=len({k[:2] for k, x in res.items() if arm in x}),
                                  event_rate=round(sum(x.get("event", True) for x in v) / len(v), 4),
                                  correct=round(sum(x["correct"] for x in v) / len(v), 4),
                                  valid_answer=round(sum(x["cat"] in ("correct", "wrong") for x in v) / len(v), 4),
                                  capped=round(sum(x["capped"] for x in v) / len(v), 4),
                                  natural_wrong=round(sum(x["natural"] and x["cat"] == "wrong" for x in v) / len(v), 4),
                                  reasoning_tokens=round(sum(x["rem"] for x in v) / len(v)),
                                  passes=round(sum(x["passes"] for x in v) / len(v)),
                                  wall_sec=round(sum(x["wall"] for x in v) / len(v), 1)))
        # contrasts
        pairs = [("DD", "SS"), ("EARLY", "SS"), ("RANDOM", "SS"), ("TRIGGER", "SS"), ("SHAM", "SS"), ("SUSTAIN", "SS"),
                 ("TRIGGER", "SHAM"), ("TRIGGER", "RANDOM"), ("SUSTAIN", "TRIGGER")]
        for x, y in pairs:
            for pop in ("all", "triggered"):
                for met in ("correct", "capped", "rem", "passes"):
                    byq = collections.defaultdict(list)
                    for k, v in res.items():
                        if x in v and y in v and (pop == "all" or v.get("TRIGGER", {}).get("event")):
                            byq[k[:2]].append(float(v[x][met]) - float(v[y][met]))
                    if len(byq) >= 3:
                        mu, lo, hi = boot({q: sum(z) / len(z) for q, z in byq.items()}, seed=len(con_rows))
                        con_rows.append(dict(model=m, contrast=f"{x}-{y}", population=pop, metric=met, n_q=len(byq),
                                             diff=round(mu, 4), lo=round(lo, 4), hi=round(hi, 4)))
        # onset and recovery on full trajectories (SS, DD) and after the intervention point
        for arm in ARMS:
            for th, lab in ((TH_ON, "0.25"), (TH_ALT, "0.50")):
                v = []
                for k, x in res.items():
                    if arm not in x:
                        continue
                    x = x[arm]
                    ids = x["ids"]
                    endm = tok(("<|end_message|>" if m == "tml" else "</think>"), add_special_tokens=False)["input_ids"][0]
                    Rr = ids[:ids.index(endm)] if endm in ids else ids
                    t0 = x.get("t", 0) if arm not in ("SS", "DD") else 0
                    on = first_onset(Rr[t0:], th) if arm not in ("SS", "DD") else first_onset(Rr, th)
                    rec = recovery(Rr, (t0 + on) if on is not None else 0, x["correct"]) if on is not None else None
                    v.append((on, rec, len(Rr) // W))
                if v:
                    n_on = sum(o is not None for o, _, _ in v)
                    on_rows.append(dict(model=m, arm=arm, threshold=lab, n=len(v), onset_rate=round(n_on / len(v), 4),
                                        windows_at_risk=sum(w for _, _, w in v),
                                        onsets_per_1000_windows=round(1000 * n_on / max(1, sum(w for _, _, w in v)), 3),
                                        recovered=sum(r == "recovered" for _, r, _ in v),
                                        not_recovered=sum(r == "not_recovered" for _, r, _ in v),
                                        insufficient_followup=sum(r == "insufficient_followup" for _, r, _ in v),
                                        note="post-intervention segment" if arm not in ("SS", "DD") else "full trajectory"))
    for name, data in (("arms", arms_rows), ("contrasts", con_rows), ("onset", on_rows)):
        if data:
            with open(f"{a.out}/{name}.csv", "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(data[0]))
                w.writeheader()
                w.writerows(data)
    print(f"[f3_stats] -> {a.out}")


if __name__ == "__main__":
    main()
