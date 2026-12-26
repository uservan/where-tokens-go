"""Phase G §G1: six new natural benchmarks - frozen manifest (CPU, run once, before any generation).

Pools (public labeled releases):
  arc       allenai/ai2_arc ARC-Challenge test           400   option ID
  obqa      allenai/openbookqa main test                 400   option ID
  logiqa    lucasmccabe/logiqa test (parquet conversion)  400   option ID
  reclor    metaeval/reclor validation                   400   option ID
  svamp     ChilleD/SVAMP train+test (labeled pool)       400   numeric, exact fractions
  minerva   math-ai/minervamath test                     200   symbolic equivalence
Exclusions before sampling: exact normalized-prompt duplicates and near duplicates (word 8-gram shingle Jaccard
>= 0.5) against the original six Phase D/F sets and across the new sets; flagged items are excluded from fresh
replication (logged with their match). Sampling by stable hash (sha256 of "phase_g|dataset|native id") ascending.
Short pools take all eligible items and log the deficit. Multiple choice: options are permuted with a seeded
permutation fixed across depths so that the gold position is balanced (cycled over positions by hash order); the
label remapping is stored and checked. Replication split: 50% held out by question hash (sha256 parity of the id),
fixed before any output is inspected. Related variants (same native group id) stay together.
  python src/g_data.py  -> outputs/phase_g/manifest/g1_questions.jsonl (+ results/phase_g/manifest/g1_summary.json)
"""
import collections
import hashlib
import json
import os
import re

from datasets import load_dataset

OUT = "outputs/phase_g/manifest"
RES = "results/phase_g/manifest"
TARGET = {"arc": 400, "obqa": 400, "logiqa": 400, "reclor": 400, "svamp": 400, "minerva": 200}
INSTR = {
    "mc": "Answer the following multiple-choice question. Put the letter of your final answer in \\boxed{}.",
    "svamp": "Solve the following problem. Put your final answer as a number in \\boxed{}.",
    "minerva": "Solve the following problem. Put your final answer in \\boxed{}.",
}
LET = "ABCDEFGHIJ"


def h(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s.lower())).strip()


def shingles(s, n=8):
    w = norm(s).split()
    return {tuple(w[i:i + n]) for i in range(max(1, len(w) - n + 1))}


def raw_items():
    out = []
    ds = load_dataset("allenai/ai2_arc", "ARC-Challenge", split="test")
    for ex in ds:
        labs = ex["choices"]["label"]
        if ex["answerKey"] not in labs:
            continue
        out.append(dict(dataset="arc", native_id=ex["id"], group=ex["id"], stem=ex["question"],
                        options=ex["choices"]["text"], gold_idx=labs.index(ex["answerKey"]), rev=ds._fingerprint))
    ds = load_dataset("allenai/openbookqa", "main", split="test")
    for ex in ds:
        labs = ex["choices"]["label"]
        out.append(dict(dataset="obqa", native_id=ex["id"], group=ex["id"], stem=ex["question_stem"],
                        options=ex["choices"]["text"], gold_idx=labs.index(ex["answerKey"]), rev=ds._fingerprint))
    ds = load_dataset("lucasmccabe/logiqa", revision="refs/convert/parquet", split="test")
    for i, ex in enumerate(ds):
        ctx = ex["context"].strip()
        out.append(dict(dataset="logiqa", native_id=f"logiqa-test-{i}", group=h("logiqa", norm(ctx))[:12],
                        stem=ctx + "\n\n" + ex["query"].strip(), options=ex["options"], gold_idx=int(ex["correct_option"]),
                        rev=ds._fingerprint))
    ds = load_dataset("metaeval/reclor", split="validation")
    for ex in ds:
        ctx = ex["context"].strip()
        out.append(dict(dataset="reclor", native_id=ex["id_string"], group=h("reclor", norm(ctx))[:12],
                        stem=ctx + "\n\n" + ex["question"].strip(), options=ex["answers"], gold_idx=int(ex["label"]),
                        rev=ds._fingerprint))
    for split in ("train", "test"):
        ds = load_dataset("ChilleD/SVAMP", split=split)
        for ex in ds:
            q = ex["Body"].strip()
            q = (q + ("" if q.endswith(".") else ".") + " " + ex["Question"].strip()).strip()
            out.append(dict(dataset="svamp", native_id=ex["ID"], group=ex["ID"], stem=q, options=None,
                            gold=str(ex["Answer"]), rev=ds._fingerprint))
    ds = load_dataset("math-ai/minervamath", split="test")
    for i, ex in enumerate(ds):
        out.append(dict(dataset="minerva", native_id=f"minerva-test-{i}", group=f"minerva-test-{i}", stem=ex["question"],
                        options=None, gold=str(ex["answer"]), rev=ds._fingerprint))
    return out


def old_texts():
    from data import load_questions
    t = []
    for ds in ("gsm8k", "math500", "gpqa", "aime", "olympiad", "mmlupro"):
        n = 12100 if ds == "mmlupro" else 10 ** 6
        try:
            t += [(ds, q["qid"], q["question"]) for q in load_questions(ds, n)]
        except Exception as e:  # a pool that cannot be loaded is reported, not silently skipped
            print(f"[g_data] could not load {ds}: {e!r}")
    return t


def main():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(RES, exist_ok=True)
    path = f"{OUT}/g1_questions.jsonl"
    assert not os.path.exists(path), "manifest is frozen"
    items = raw_items()
    old = old_texts()
    old_norm = {norm(x): (d, q) for d, q, x in old}
    inv = collections.defaultdict(set)  # shingle -> old item index
    old_sh = []
    for i, (d, q, x) in enumerate(old):
        s = shingles(x)
        old_sh.append(s)
        for g in s:
            inv[g].add(i)
    seen_norm, new_sh, flags = {}, [], collections.Counter()
    for it in items:
        txt = it["stem"] + (" " + " ".join(it["options"]) if it["options"] else "")
        it["hash"] = h("phase_g", it["dataset"], it["native_id"])
        it["overlap"] = None
        n = norm(it["stem"])
        if n in old_norm:
            it["overlap"] = f"exact:{old_norm[n][0]}:{old_norm[n][1]}"
        elif n in seen_norm:
            it["overlap"] = f"exact_new:{seen_norm[n]}"
        else:
            s = shingles(it["stem"])
            cnt = collections.Counter(j for g in s for j in inv.get(g, ()))
            for j, c in cnt.most_common(3):
                jac = c / len(s | old_sh[j])
                if jac >= 0.5:
                    it["overlap"] = f"near:{old[j][0]}:{old[j][1]}:{jac:.2f}"
                    break
            if it["overlap"] is None:
                for (d2, nid2), s2 in new_sh:
                    if d2 != it["dataset"] and s and len(s & s2) / len(s | s2) >= 0.5:
                        it["overlap"] = f"near_new:{d2}:{nid2}"
                        break
            new_sh.append(((it["dataset"], it["native_id"]), s))
        seen_norm.setdefault(n, f"{it['dataset']}:{it['native_id']}")
        if it["overlap"]:
            flags[it["dataset"]] += 1
    rows, summ = [], {}
    for ds, n in TARGET.items():
        pool = sorted((it for it in items if it["dataset"] == ds and not it["overlap"]), key=lambda it: it["hash"])
        # keep related variants together: take whole groups in hash order of their first member
        groups = collections.OrderedDict()
        for it in pool:
            groups.setdefault(it["group"], []).append(it)
        pick = []
        for g, v in groups.items():
            if len(pick) + len(v) > n:
                continue
            pick += v
            if len(pick) == n:
                break
        for k, it in enumerate(pick):
            r = dict(dataset=ds, qid=f"g1-{ds}-{it['native_id']}", native_id=it["native_id"], group=it["group"],
                     revision=it["rev"], split="heldout" if int(h("split", it["group"])[:8], 16) % 2 else "dev",
                     order=k)
            if it["options"] is not None:
                K = len(it["options"])
                target_pos = k % K  # balanced gold position, cycled in hash order
                others = [j for j in range(K) if j != it["gold_idx"]]
                rot = int(it["hash"][:8], 16)
                others = others[rot % len(others):] + others[:rot % len(others)]
                perm = others[:target_pos] + [it["gold_idx"]] + others[target_pos:]
                opts = [it["options"][j].strip() for j in perm]
                assert opts[target_pos] == it["options"][it["gold_idx"]].strip()
                body = it["stem"].strip() + "\n\n" + "\n".join(f"({LET[j]}) {o}" for j, o in enumerate(opts))
                r.update(kind="mc", n_options=K, gold=LET[target_pos], perm=perm,
                         prompt_text=f"{INSTR['mc']}\n\n{body}")
            else:
                r.update(kind=ds, gold=it["gold"], prompt_text=f"{INSTR[ds]}\n\n{it['stem'].strip()}")
            r["prompt_hash"] = h(r["prompt_text"])[:16]
            rows.append(r)
        summ[ds] = dict(pool=sum(it["dataset"] == ds for it in items), overlap_excluded=flags[ds],
                        eligible=len(pool), target=n, selected=len(pick), deficit=max(0, n - len(pick)),
                        heldout=sum(r["split"] == "heldout" for r in rows if r["dataset"] == ds),
                        revision=pool[0]["rev"] if pool else None)
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(f"{OUT}/g1_overlap.jsonl", "w") as fh:
        for it in items:
            if it["overlap"]:
                fh.write(json.dumps(dict(dataset=it["dataset"], native_id=it["native_id"], overlap=it["overlap"])) + "\n")
    summ["_manifest_sha"] = h(open(path).read())[:16]
    summ["_n"] = len(rows)
    json.dump(summ, open(f"{RES}/g1_summary.json", "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
