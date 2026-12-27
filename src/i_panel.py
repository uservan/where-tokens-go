"""Phase I historical MC panel and frozen writer prefixes (CPU, frozen once).

Panel (I3/I5/I6/I7): up to 250 questions each from LogiQA, ReClor, ARC, OBQA (G1 manifest, sha256 hash order, whole
passage groups) and GPQA / MMLU-Pro (Phase D/F question pools), restricted to questions that have an exact-token-id
f = 0 trajectory for BOTH S and D writers of BOTH models (first frozen seed: G1 seed 1701; Phase F replicate 1, the
first replicate stored with ids; older text-only rows are never retokenized). Shortfalls logged.
Split: 20% dev / 80% eval by passage-group hash (all historical results remain exploratory).
I6 subset: 500 IDs balanced across sets (hash order, eval+dev). I7 subset: 300 MC IDs (50 per set) + 300 H2 synthetic
IDs balanced across the 16 family x length cells (frozen h2 order, non-pilot, first IDs not in H3/H4 subsets first).
Writers: outputs/phase_i/manifest/writers_hist_{m}.jsonl  rows (qid, writer P, prompt ids, gen ids incl. header,
  n_header, n_reason, closed, finish, natural answer correctness) - the frozen prefixes every reader sees.
  python src/i_panel.py
"""
import collections
import glob
import json
import os

from i_common import MAN, RES, SD, h256, load_jsonl, wjsonl

SETS = ("logiqa", "reclor", "arc", "obqa", "gpqa", "mmlupro")
NPER = 250


def g1_rows():
    man = {r["qid"]: r for r in map(json.loads, open("outputs/phase_g/manifest/g1_questions.jsonl"))}
    traj = collections.defaultdict(dict)
    for fn in sorted(glob.glob("outputs/phase_g/g1/[td]*_p*.s*of*.jsonl")):
        for l in open(fn):
            r = json.loads(l)
            if r["seed"] != 1701 or r["kind"] != "mc":
                continue
            traj[(r["model"], r["qid"])].setdefault(r["depth"], r)
    return man, traj


def f_rows():
    from data import load_questions
    qs = {}
    for ds in ("gpqa", "mmlupro"):
        for q in load_questions(ds, 198 if ds == "gpqa" else 12100):  # the Phase D/F MMLU-Pro pool is drawn from 12,100
            qs[q["qid"]] = q
    traj = collections.defaultdict(dict)
    for fn in sorted(glob.glob("outputs/phase_f/d2_3seeds/*_cont*.jsonl")):
        for l in open(fn):
            if '"frac_0"' not in l or '"out_ids"' not in l:
                continue
            r = json.loads(l)
            if r["dataset"] not in ("gpqa", "mmlupro") or r["replicate"] != 1 or r["site"] != "frac_0":
                continue
            traj[(r["model"], r["qid"])].setdefault(r["cont_passes"], r)
    used = {q for (_, q) in traj}
    return {k: v for k, v in qs.items() if k in used}, traj


def main():
    path = f"{MAN}/panel.jsonl"
    assert not os.path.exists(path), "frozen"
    from g_gen_util import END
    from g_grade import extract, grade
    from transformers import AutoTokenizer
    from loops import MODELS
    from i_common import HEADER
    tok = {m: AutoTokenizer.from_pretrained(MODELS[m]["repo"], trust_remote_code=True) for m in ("tml", "dory")}
    end_id = {m: tok[m](END[m], add_special_tokens=False)["input_ids"][0] for m in tok}
    hdr = {m: tok[m](HEADER[m], add_special_tokens=False)["input_ids"] if HEADER[m] else [] for m in tok}
    pid = lambda m, text: tok[m](tok[m].apply_chat_template([{"role": "user", "content": text}], tokenize=False,
                                                         add_generation_prompt=True), add_special_tokens=False)["input_ids"]
    man, g1t = g1_rows()
    fq, ft = f_rows()
    cand = []
    for qid, r in man.items():
        if r["dataset"] in SETS and r["kind"] == "mc":
            cand.append(dict(dataset=r["dataset"], qid=qid, group=r["group"], prompt_text=r["prompt_text"], gold=r["gold"],
                             n_options=r["n_options"], src="g1"))
    for qid, q in fq.items():
        cand.append(dict(dataset=q["dataset"], qid=qid, group=qid, prompt_text=q["prompt_text"], gold=q["answer"],
                         n_options=4 if q["dataset"] == "gpqa" else q["meta"]["n_options"], src="phase_f"))
    writers = {m: [] for m in tok}
    rows, summ, notes = [], {}, collections.Counter()
    for ds in SETS:
        pool = [c for c in cand if c["dataset"] == ds]
        ok = []
        for c in pool:
            good = True
            recs = {}
            for m in tok:
                T = g1t if c["src"] == "g1" else ft
                v = T.get((m, c["qid"]), {})
                for P in SD[m]:
                    if P not in v:
                        good = False
                        notes[f"{ds}:missing_ids_{m}_p{P}"] += 1
                        continue
                    recs[(m, P)] = v[P]
            if good:
                c["_recs"] = recs
                ok.append(c)
        groups = collections.OrderedDict()
        for c in sorted(ok, key=lambda c: h256("phase_i_panel", ds, c["group"], c["qid"])):
            groups.setdefault(c["group"], []).append(c)
        pick = []
        for g, v in groups.items():
            if len(pick) + len(v) > NPER:
                continue
            pick += v
            if len(pick) == NPER:
                break
        for c in pick:
            split = "dev" if int(h256("phase_i_split", ds, c["group"])[:8], 16) % 5 == 0 else "eval"
            row = {k: v for k, v in c.items() if not k.startswith("_")}
            row["split"] = split
            rows.append(row)
            for (m, P), r in c["_recs"].items():
                p_ids = pid(m, c["prompt_text"])
                ids = r["out_ids"]
                if c["src"] == "phase_f":
                    assert r["n_prefix"] in (len(p_ids), len(p_ids) + len(hdr[m])), (m, c["qid"], r["n_prefix"], len(p_ids))
                    if r["n_prefix"] == len(p_ids) + len(hdr[m]):
                        ids = hdr[m] + ids
                nh = len(hdr[m]) if hdr[m] and ids[:len(hdr[m])] == hdr[m] else 0
                if hdr[m] and not nh:
                    notes[f"{m}:no_header"] += 1
                closed = end_id[m] in ids
                n_reason = ids.index(end_id[m]) if closed else len(ids)
                text = r["out"] if c["src"] == "g1" else tok[m].decode(ids, skip_special_tokens=False)
                pred = extract(m, text)
                writers[m].append(dict(qid=c["qid"], dataset=ds, writer=P, src=c["src"], src_key=r.get("key") or r.get("key2"),
                                       prompt_ids=p_ids, ids=ids, n_header=nh, n_reason=n_reason - nh, closed=closed,
                                       finish=r["finish"], capped=r["finish"] == "length",
                                       correct=bool(grade("mc", pred, c["gold"], c["n_options"])), pred=pred))
        summ[ds] = dict(pool=len(pool), with_ids_all_writers=len(ok), selected=len(pick), deficit=max(0, NPER - len(pick)),
                        eval=sum(r["split"] == "eval" for r in rows if r["dataset"] == ds))
    # I6 / I7 subsets (frozen hash order)
    byds = collections.defaultdict(list)
    for r in sorted(rows, key=lambda r: h256("phase_i_sub", r["qid"])):
        byds[r["dataset"]].append(r["qid"])
    i6, i7 = [], []
    k = 0
    while len(i6) < 500 and any(byds.values()):
        for ds in SETS:
            if k < len(byds[ds]) and len(i6) < 500:
                i6.append(byds[ds][k])
        k += 1
    for ds in SETS:
        i7 += byds[ds][:50]
    for r in rows:
        r["i6"] = r["qid"] in set(i6)
        r["i7"] = r["qid"] in set(i7)
    wjsonl(path, rows)
    for m in writers:
        wjsonl(f"{MAN}/writers_hist_{m}.jsonl", writers[m])
    # H2 synthetic I7 subset
    h2 = [json.loads(l) for l in open("outputs/phase_h/manifest/h2_instances.jsonl")]
    cells = collections.defaultdict(list)
    for r in sorted((r for r in h2 if not r["pilot"]), key=lambda r: r["h2_idx"]):
        cells[(r["family"], r["length"])].append(r["base"])
    syn, k = [], 0
    while len(syn) < 300:
        for c in sorted(cells):
            if len(syn) < 300:
                syn.append(cells[c][k])
        k += 1
    json.dump(dict(i7_mc=i7, i7_syn=syn, i6=i6), open(f"{MAN}/subsets.json", "w"), indent=1)
    summ["_notes"] = dict(notes)
    summ["_n"] = len(rows)
    summ["_i6"] = dict(collections.Counter(r["dataset"] for r in rows if r["i6"]))
    summ["_i7_mc"] = dict(collections.Counter(r["dataset"] for r in rows if r["i7"]))
    summ["_i7_syn_cells"] = len(set((r["family"], r["length"]) for r in h2 if r["base"] in set(syn)))
    summ["_sha"] = h256(open(path).read())[:16]
    os.makedirs(f"{RES}/manifest", exist_ok=True)
    json.dump(summ, open(f"{RES}/manifest/panel_summary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
