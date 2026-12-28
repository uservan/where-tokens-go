"""Phases J-K discovery panel (CPU, frozen once): existing S/D writer traces, no new generation.

Per main model (TML S/D = 1/5, Dory 1/4): up to 100 unique questions from each of the 15 existing natural sets
  G1 (seed 1701):            arc, logiqa, obqa, reclor (MC), svamp (number), minerva (math)
  Phase F d2_3seeds (frac 0, replicate 1, the run whose writer = cont depth): aime, gpqa, gsm8k, math500, mmlupro, olympiad
  Phase I I8 (seed 9101):   logiqa2, arlsat, bbh_ld (dev + eval)
plus H2 synthetic 4 families x 4 lengths x 25 (Phase H natural arm, seed 8101). Restricted to items with an exact-id
trace for BOTH S and D of that model; one frozen trace pair per item, no outcome filtering (failed / capped traces
kept). Selection in sha256 hash order of whole passage groups. Second seed (G1 1702 if present, F replicate 2, I8 9102,
H2 8102) on a fixed 20% hash subset; native middle writers (TML 3, Dory 2) where they exist, on a frozen 25% subset.
Ouro: first 300 logic + 400 synthetic items of the Phase I Ouro pilot where both depths exist (added later by
--ouro). Split: 20% dev / 80% blind by group hash (thresholds for J3 are frozen on dev).
  python src/jkl_panel.py -> outputs/phase_jkl/manifest/discovery_{m}.jsonl (items) + discovery_traces_{m}.jsonl
"""
import collections
import glob
import json
import os

from jkl_common import MAN, RES, SD, h256, wjsonl

NPER, NSYN = 100, 25
MID = {"tml": 3, "dory": 2}
G1_SETS = ("arc", "logiqa", "obqa", "reclor", "svamp", "minerva")
F_SETS = ("aime", "gpqa", "gsm8k", "math500", "mmlupro", "olympiad")
I8_SETS = ("logiqa2", "arlsat", "bbh_ld")


def g1_traces():
    man = {r["qid"]: r for r in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl"))}
    tr = collections.defaultdict(dict)
    for fn in sorted(glob.glob("outputs/phase_g/g1/[td]*_p*.s*of*.jsonl")):
        for l in open(fn):
            r = json.loads(l)
            tr[(r["model"], r["qid"])].setdefault((r["depth"], r["seed"]), r)
    items = {q: dict(dataset=r["dataset"], qid=q, group=r["group"], prompt_text=r["prompt_text"], gold=r["gold"],
                     n_options=r.get("n_options"), kind=r["kind"], src="g1") for q, r in man.items() if r["dataset"] in G1_SETS}
    return items, tr


def f_traces():
    from data import load_questions
    items = {}
    for ds in F_SETS:
        n = {"gpqa": 198, "mmlupro": 12100, "aime": 60, "math500": 500}.get(ds, 10 ** 6)
        for q in load_questions(ds, n):
            kind = "mc" if ds in ("gpqa", "mmlupro") else ("svamp" if ds == "gsm8k" else "minerva")
            nopt = (4 if ds == "gpqa" else q["meta"]["n_options"]) if kind == "mc" else None
            items[q["qid"]] = dict(dataset=ds, qid=q["qid"], group=q["qid"], prompt_text=q["prompt_text"], gold=q["answer"],
                                   n_options=nopt, kind=kind, src="phase_f")
    tr = collections.defaultdict(dict)
    for fn in sorted(glob.glob("outputs/phase_f/d2_3seeds/*_cont*.jsonl")):
        for l in open(fn):
            if '"frac_0"' not in l or '"out_ids"' not in l:
                continue
            r = json.loads(l)
            if r["site"] != "frac_0" or r["dataset"] not in F_SETS:
                continue
            k = (r["cont_passes"], r["replicate"])
            old = tr[(r["model"], r["qid"])].get(k)
            if old is None or (r["src_passes"] == r["cont_passes"] and old["src_passes"] != old["cont_passes"]):
                tr[(r["model"], r["qid"])][k] = r
    return items, tr


def i8_traces():
    items = {}
    for r in map(json.loads, open("outputs/phase_i/manifest/i8_questions.jsonl")):
        if r["order"] == "canonical":
            items[r["qid"]] = dict(dataset=r["dataset"], qid=r["qid"], group=r["group"], prompt_text=r["prompt_text"],
                                   gold=r["gold"], n_options=r["n_options"], kind="mc", src="i8")
    tr = collections.defaultdict(dict)
    for fn in glob.glob("outputs/phase_i/gen/i8_*_p*.jsonl"):
        for l in open(fn):
            try:
                r = json.loads(l)
            except json.JSONDecodeError:
                continue
            tr[(r["model"], r["qid"])].setdefault((r["P"], r["seed"]), r)
    return items, tr


def h2_traces():
    items = {}
    for r in map(json.loads, open("outputs/phase_h/manifest/h2_instances.jsonl")):
        if r["pilot"]:
            continue
        A = r["worlds"]["A"]
        items[r["base"]] = dict(dataset=f"h2_{r['family']}_{r['length']}", qid=r["base"], group=r["base"], family=r["family"],
                                length=r["length"], prompt_text=A["prompt_text"], gold=A["gold"], n_options=4, kind="mc",
                                src="h2", h_split=r["split"])
    tr = collections.defaultdict(dict)
    for fn in glob.glob("outputs/phase_h/gen/h2_*_p*.jsonl"):
        for l in open(fn):
            try:
                r = json.loads(l)
            except json.JSONDecodeError:
                continue
            if r.get("arm") == "natural":
                tr[(r["model"], r["base"])].setdefault((r["P"], r["seed"]), r)
    return items, tr


SEED1 = {"g1": 1701, "phase_f": 1, "i8": 9101, "h2": 8101}
SEED2 = {"g1": 1702, "phase_f": 2, "i8": 9102, "h2": 8102}


def main():
    from transformers import AutoTokenizer
    from g_grade import extract, grade
    from jkl_common import END, HEADER
    from loops import MODELS
    os.makedirs(MAN, exist_ok=True)
    os.makedirs(f"{RES}/manifest", exist_ok=True)
    srcs = dict(g1=g1_traces(), phase_f=f_traces(), i8=i8_traces(), h2=h2_traces())
    summ = {}
    for m in ("tml", "dory"):
        pi, pt = f"{MAN}/discovery_{m}.jsonl", f"{MAN}/discovery_traces_{m}.jsonl"
        if os.path.exists(pi):
            print(f"{m}: frozen")
            continue
        tok = AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True)
        end_id = tok(END[m], add_special_tokens=False)["input_ids"][0]
        hdr = tok(HEADER[m], add_special_tokens=False)["input_ids"] if HEADER[m] else []
        pid = lambda text: tok(tok.apply_chat_template([{"role": "user", "content": text}], tokenize=False,
                                                       add_generation_prompt=True), add_special_tokens=False)["input_ids"]
        S, D = SD[m]
        items, traces, notes, per = [], [], collections.Counter(), {}

        def trace_row(it, P, seed, role, r):
            p_ids = r.get("prompt_ids") or pid(it["prompt_text"])
            ids = r.get("out_ids") or r.get("ids")
            if it["src"] == "phase_f":
                if r["n_prefix"] not in (len(p_ids), len(p_ids) + len(hdr)):
                    notes[f"{it['dataset']}:prompt_len_mismatch"] += 1
                    return None
                if r["n_prefix"] == len(p_ids) + len(hdr):
                    ids = hdr + ids
            elif "n_prompt" in r and r["n_prompt"] != len(p_ids):
                notes[f"{it['dataset']}:prompt_len_mismatch"] += 1
                return None
            nh = len(hdr) if hdr and ids[:len(hdr)] == hdr else 0
            closed = end_id in ids
            n_reason = (ids.index(end_id) if closed else len(ids)) - nh
            text = tok.decode(ids, skip_special_tokens=False)
            pred = extract(m, text)
            ok = bool(grade(it["kind"], pred, it["gold"], it["n_options"])) if pred is not None else False
            return dict(qid=it["qid"], dataset=it["dataset"], writer=P, seed=seed, role=role, src=it["src"],
                        src_key=r.get("key") or r.get("key2"), prompt_ids=p_ids, ids=ids, n_header=nh, n_reason=n_reason,
                        closed=closed, finish=r["finish"], capped=r["finish"] == "length", correct=ok, pred=pred)

        sets = [(ds, "g1") for ds in G1_SETS] + [(ds, "phase_f") for ds in F_SETS] + [(ds, "i8") for ds in I8_SETS]
        sets += [(f"h2_{f}_{L}", "h2") for f in ("modaff", "swap", "pointer", "bool") for L in (4, 8, 12, 16)]
        for ds, src in sets:
            I, T = srcs[src]
            cap = NSYN if src == "h2" else NPER
            pool = [it for it in I.values() if it["dataset"] == ds]
            k1 = lambda P: (P, SEED1[src])
            ok = [it for it in pool if k1(S) in T.get((m, it["qid"]), {}) and k1(D) in T.get((m, it["qid"]), {})]
            groups = collections.OrderedDict()
            for it in sorted(ok, key=lambda it: h256("jkl_panel", ds, it["group"], it["qid"])):
                groups.setdefault(it["group"], []).append(it)
            pick = []
            for g, v in groups.items():
                if len(pick) + len(v) > cap:
                    continue
                pick += v
                if len(pick) == cap:
                    break
            nsel = 0
            for it in pick:
                tv = T[(m, it["qid"])]
                rows = [trace_row(it, P, SEED1[src], "main", tv[k1(P)]) for P in (S, D)]
                if any(r is None for r in rows):
                    continue
                nsel += 1
                hq = int(h256("jkl_sub", it["qid"])[:8], 16)
                row = {k: v for k, v in it.items()}
                row.update(split="dev" if int(h256("jkl_split", ds, it["group"])[:8], 16) % 5 == 0 else "blind",
                           second_seed=hq % 5 == 0, middle=hq % 4 == 1, model=m)
                for P in (S, D):
                    if row["second_seed"] and (P, SEED2[src]) in tv:
                        r2 = trace_row(it, P, SEED2[src], "seed2", tv[(P, SEED2[src])])
                        if r2:
                            rows.append(r2)
                if row["middle"] and (MID[m], SEED1[src]) in tv:
                    r3 = trace_row(it, MID[m], SEED1[src], "middle", tv[(MID[m], SEED1[src])])
                    if r3:
                        rows.append(r3)
                items.append(row)
                traces += rows
            per[ds] = dict(pool=len(pool), with_SD=len(ok), selected=nsel, deficit=max(0, cap - nsel))
        wjsonl(pi, items)
        wjsonl(pt, traces)
        c = collections.Counter((t["role"], t["writer"]) for t in traces)
        summ[m] = dict(n_items=len(items), n_traces=len(traces), by_role={f"{a}_p{b}": v for (a, b), v in sorted(c.items())},
                       per_set=per, notes=dict(notes), dev=sum(r["split"] == "dev" for r in items),
                       sha=h256(open(pi).read())[:16])
        print(m, json.dumps({k: v for k, v in summ[m].items() if k != "per_set"}))
    p = f"{RES}/manifest/discovery_summary.json"
    old = json.load(open(p)) if os.path.exists(p) else {}
    old.update(summ)
    json.dump(old, open(p, "w"), indent=1)


if __name__ == "__main__":
    main()
