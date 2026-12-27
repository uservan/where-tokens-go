"""Phase I §I8 data: fresh logic replication manifest (CPU, frozen once, before any I8 generation).

Sources (public labeled splits, verified locally; licenses recorded in results/phase_i/manifest/i8_summary.json):
  logiqa2   LogiQA 2.0 English MRC (github csitfun/LogiQA2.0 logiqa/DATA/LOGIQA test.txt, then dev.txt)  4 options
  arlsat    AR-LSAT (hf olegbask/AR-LSAT test + validation)                                            5 options
  bbh_ld    BIG-Bench Hard logical_deduction_{three,five,seven}_objects (hf lukaemon/bbh), 100 each      3/5/7
Exclusions (logged): exact normalized stems and near duplicates (word 8-gram Jaccard >= .5) against every earlier
LogiQA (all splits) / ReClor (train + validation) item, every Phase D/F/G/H manifest item, and across / within the
new sets (first in hash order kept). A whole passage group is excluded if any member is flagged.
Selection: hash order (sha256 "phase_i8|dataset|native id" of the group's first member), whole passage groups.
Split: 20% dev / 80% eval by passage hash. Canonical order = original dataset order (primary runs); a balanced
permutation is stored for the I3 10% repeat, unless an option refers to other option labels (then original kept).
  python src/i8_data.py  -> outputs/phase_i/manifest/i8_questions.jsonl, results/phase_i/manifest/i8_summary.json
"""
import collections
import glob
import json
import os
import re

from i_common import INSTR_MC, LET, MAN, RES, h256, mc_body

PATH = f"{MAN}/i8_questions.jsonl"
HF = "/scratch/pioneer/jobs/wxy320/huggingface/hub"
LQ2 = "/scratch/pioneer/jobs/wxy320/i8_raw/logiqa2"
TARGET = {"logiqa2": 300, "arlsat": 300, "bbh_ld": 300}
LICENSE = {"logiqa2": "CC BY-NC-SA 4.0 (dataset card; repo LICENSE file absent)", "arlsat": "MIT (repo LICENSE)",
           "bbh_ld": "MIT (BIG-Bench Hard, suzgunmirac/BIG-Bench-Hard)"}


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s.lower())).strip()


def shingles(s, n=8):
    w = norm(s).split()
    return {tuple(w[i:i + n]) for i in range(max(1, len(w) - n + 1))}


def new_items():
    out = []
    for split in ("test", "dev"):
        f = f"{LQ2}/{split}.txt"
        for l in open(f):
            ex = json.loads(l)
            ctx = ex["text"].strip()
            out.append(dict(dataset="logiqa2", native_id=f"logiqa2-{split}-{ex['id']}", group="lq2-" + h256(norm(ctx))[:12],
                            stem=ctx + "\n\n" + ex["question"].strip(), options=[o.strip() for o in ex["options"]],
                            gold_idx=int(ex["answer"]), source_split=split, rev=h256(open(f).read())[:16], task=None))
    snap = glob.glob(f"{HF}/datasets--olegbask--AR-LSAT/snapshots/*")[0]
    for split in ("test", "validation"):
        f = f"{snap}/{split}.jsonl"
        for i, l in enumerate(open(f)):
            ex = json.loads(l)
            ctx = ex["context"].strip()
            out.append(dict(dataset="arlsat", native_id=f"arlsat-{split}-{i}", group="ar-" + h256(norm(ctx))[:12],
                            stem=ctx + "\n\n" + ex["question"].strip(), options=[o.strip() for o in ex["answers"]],
                            gold_idx=int(ex["label"]), source_split=split, rev=os.path.basename(snap)[:16], task=None))
    import pandas as pd
    snap = glob.glob(f"{HF}/datasets--lukaemon--bbh/snapshots/*")[0]
    for n in ("three", "five", "seven"):
        d = pd.read_parquet(f"{snap}/logical_deduction_{n}_objects/test-00000-of-00001.parquet")
        for i, ex in d.iterrows():
            stem, opt = ex["input"].split("\nOptions:\n")
            opts = [re.sub(r"^\([A-Z]\)\s*", "", o).strip() for o in opt.strip().split("\n")]
            gold = LET.index(ex["target"].strip("()"))
            out.append(dict(dataset="bbh_ld", native_id=f"bbh-ld-{n}-{i}", group=f"bbh-ld-{n}-{i}", stem=stem.strip(),
                            options=opts, gold_idx=gold, source_split="test", rev=os.path.basename(snap)[:16], task=n))
    return out


def old_texts():
    """Every earlier LogiQA / ReClor item (all available splits) and every earlier manifest item."""
    from datasets import load_dataset
    t = []
    for split in ("train", "validation", "test"):
        ds = load_dataset("lucasmccabe/logiqa", revision="refs/convert/parquet", split=split)
        t += [("logiqa1", f"{split}-{i}", ex["context"].strip() + "\n\n" + ex["query"].strip()) for i, ex in enumerate(ds)]
    snap = glob.glob(f"{HF}/datasets--metaeval--reclor/snapshots/*")[0]
    for f in ("train.json", "val.json"):
        for ex in json.load(open(f"{snap}/{f}")):
            t.append(("reclor", ex["id_string"], ex["context"].strip() + "\n\n" + ex["question"].strip()))
    for f in ("outputs/phase_g/manifest/g1_questions.jsonl", "outputs/phase_h/manifest/h6_questions.jsonl"):
        for l in open(f):
            r = json.loads(l)
            t.append((r["dataset"], r["qid"], r["prompt_text"].split("\n\n", 1)[1].rsplit("\n\n(A)", 1)[0]))
    from data import load_questions
    for ds in ("gpqa", "mmlupro"):
        try:
            t += [(ds, q["qid"], q["question"].rsplit("\n\n(A)", 1)[0]) for q in load_questions(ds, 12100 if ds == "mmlupro" else 10 ** 6)]
        except Exception as e:
            print(f"[i8_data] could not load {ds}: {e!r}")
    return t


def balanced_perm(it, k):
    K = len(it["options"])
    if any(re.search(r"\b(option|choice|answer)s? \(?[A-E]\)?\b|\([A-E]\)", o) for o in it["options"]):
        return None  # labels referenced inside options: permutation would break them
    others = [j for j in range(K) if j != it["gold_idx"]]
    hh = h256("phase_i8_perm", it["native_id"])
    rot = int(hh[:8], 16) % len(others)
    others = others[rot:] + others[:rot]
    tp = k % K
    return others[:tp] + [it["gold_idx"]] + others[tp:]


def main():
    assert not os.path.exists(PATH), "frozen"
    os.makedirs(MAN, exist_ok=True)
    os.makedirs(f"{RES}/manifest", exist_ok=True)
    items = new_items()
    old = old_texts()
    old_norm = {norm(x): (d, q) for d, q, x in old}
    inv = collections.defaultdict(set)
    old_sh = []
    for i, (d, q, x) in enumerate(old):
        s = shingles(x)
        old_sh.append(s)
        for g in s:
            inv[g].add(i)
    for it in items:
        it["hash"] = h256("phase_i8", it["dataset"], it["native_id"])
    items.sort(key=lambda it: (it["dataset"], it["hash"]))
    seen_norm, new_inv, new_sh = {}, collections.defaultdict(set), []
    for it in items:
        it["overlap"] = None
        n = norm(it["stem"])
        s = shingles(it["stem"])
        if n in old_norm:
            it["overlap"] = f"exact:{old_norm[n][0]}:{old_norm[n][1]}"
        elif n in seen_norm and it["dataset"] != "bbh_ld":
            it["overlap"] = f"exact_new:{seen_norm[n]}"
        else:
            cnt = collections.Counter(j for g in s for j in inv.get(g, ()))
            for j, c in cnt.most_common(3):
                jac = c / len(s | old_sh[j])
                if jac >= .5:
                    it["overlap"] = f"near:{old[j][0]}:{old[j][1]}:{jac:.2f}"
                    break
            if it["overlap"] is None and it["dataset"] != "bbh_ld":
                # BBH logical_deduction items share templated sentences by construction: within-set near-duplicate
                # matching would flag the whole set, so BBH uses exact matching only within itself
                cnt = collections.Counter(j for g in s for j in new_inv.get(g, ()))
                for j, c in cnt.most_common(3):
                    o = new_sh[j]
                    if o[0]["group"] != it["group"] and c / len(s | o[1]) >= .5:
                        it["overlap"] = f"near_new:{o[0]['dataset']}:{o[0]['native_id']}:{c / len(s | o[1]):.2f}"
                        break
        seen_norm.setdefault(n, f"{it['dataset']}:{it['native_id']}")
        new_sh.append((it, s))
        for g in s:
            new_inv[g].add(len(new_sh) - 1)
    bad_groups = {it["group"] for it in items if it["overlap"]}
    rows, summ = [], {}
    for ds, n in TARGET.items():
        pool = [it for it in items if it["dataset"] == ds]
        elig = [it for it in pool if it["group"] not in bad_groups]
        groups = collections.OrderedDict()
        for it in sorted(elig, key=lambda it: it["hash"]):
            groups.setdefault(it["group"], []).append(it)
        pick = []
        if ds == "bbh_ld":
            per = collections.Counter()
            for g, v in groups.items():
                t = v[0]["task"]
                if per[t] < n // 3:
                    pick += v
                    per[t] += len(v)
        else:
            # LogiQA 2.0: test first, dev only to fill the deficit
            for pref in ("test", "dev", "validation"):
                for g, v in groups.items():
                    if v[0]["source_split"] != pref or v[0] in pick:
                        continue
                    if len(pick) + len(v) > n:
                        continue
                    pick += v
                    if len(pick) == n:
                        break
                if len(pick) == n:
                    break
        for k, it in enumerate(pick):
            K = len(it["options"])
            split = "dev" if int(h256("phase_i8_split", it["group"])[:8], 16) % 5 == 0 else "eval"
            perm = balanced_perm(it, k)
            for order, pm in (("canonical", list(range(K))), ("balanced", perm)):
                if pm is None:
                    continue
                opts = [it["options"][j] for j in pm]
                gold = LET[pm.index(it["gold_idx"])]
                assert opts[LET.index(gold)] == it["options"][it["gold_idx"]]
                rows.append(dict(dataset=ds, qid=f"i8-{it['native_id']}", native_id=it["native_id"], group=it["group"],
                                 task=it["task"] or ds, split=split, order=order, perm=pm, n_options=K, gold=gold, kind="mc",
                                 source_split=it["source_split"], revision=it["rev"],
                                 prompt_text=f"{INSTR_MC}\n\n{mc_body(it['stem'], opts)}"))
        ov = collections.Counter(it["overlap"].split(":")[0] + ":" + it["overlap"].split(":")[1] for it in pool if it["overlap"])
        summ[ds] = dict(pool=len(pool), flagged=sum(bool(it["overlap"]) for it in pool), flagged_by=dict(ov),
                        excluded_groups=len({it["group"] for it in pool if it["group"] in bad_groups}),
                        eligible=len(elig), target=n, selected=len(pick), deficit=max(0, n - len(pick)),
                        eval=sum(1 for r in rows if r["dataset"] == ds and r["order"] == "canonical" and r["split"] == "eval"),
                        dev=sum(1 for r in rows if r["dataset"] == ds and r["order"] == "canonical" and r["split"] == "dev"),
                        by_task=dict(collections.Counter(r["task"] for r in rows if r["dataset"] == ds and r["order"] == "canonical")),
                        by_source_split=dict(collections.Counter(r["source_split"] for r in rows if r["dataset"] == ds and r["order"] == "canonical")),
                        gold_canonical=dict(sorted(collections.Counter(r["gold"] for r in rows if r["dataset"] == ds and r["order"] == "canonical").items())),
                        no_balanced_perm=sum(1 for it in pick if balanced_perm(it, 0) is None),
                        license=LICENSE[ds], revision=pick[0]["rev"] if pick else None)
    with open(PATH, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(f"{MAN}/i8_overlap.jsonl", "w") as fh:
        for it in items:
            if it["overlap"] or it["group"] in bad_groups:
                fh.write(json.dumps(dict(dataset=it["dataset"], native_id=it["native_id"], overlap=it["overlap"],
                                         group_excluded=it["group"] in bad_groups)) + "\n")
    summ["_manifest_sha"] = h256(open(PATH).read())[:16]
    summ["_n_questions"] = sum(r["order"] == "canonical" for r in rows)
    summ["_eligible_sets"] = sum(v["selected"] > 0 for k, v in summ.items() if not k.startswith("_"))
    json.dump(summ, open(f"{RES}/manifest/i8_summary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
