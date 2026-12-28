"""Phases J-L fresh test cohorts (CPU, frozen once, before any J-L generation).

Natural (L1): target 250 unused labeled items each from LogiQA 2.0 (test, then dev), AR-LSAT (test + validation, then
train), BBH logical_deduction (3/5/7 objects, equal thirds) and ReClor (train; the validation split was used in Phase G).
Exclusions (logged, outputs/phase_jkl/manifest/fresh_overlap.jsonl): exact normalized stems and word-8-gram Jaccard >= .5
against every earlier item: LogiQA 1 (all splits), ReClor validation, every Phase G/H manifest, Phase I panel / I8 /
Ouro natural manifests, GPQA, MMLU-Pro pool; and across the new sets (a LogiQA 2.0 / ReClor-train duplicate pair drops
BOTH groups). BBH matches only exactly within itself (templated sentences). A whole passage group is excluded if any
member is flagged. Selection: sha256 hash order of whole groups. Split: 20% dev / 80% blind by passage-group hash.
Canonical (original) option order only.

Synthetic (L2, K): 4 families x lengths 4/8/12/16 x 100 new H2-style instances from the unchanged Phase H generator
(h_tasks.make) on a disjoint seed range, rejected if the normalized problem or either world's state trajectory occurs
in G2 or any Phase H instance; each keeps world B (minimal upstream change, changed answer) and is solver-verified.
Plus per instance a `same_result` rewording (other template, same answer) when the family has two templates.
Split 20% dev / 80% blind by base hash. Gold position balanced per cell.
  python src/jkl_data.py -> outputs/phase_jkl/manifest/{fresh_natural,fresh_synth}.jsonl, results/phase_jkl/manifest/fresh_summary.json
"""
import collections
import glob
import json
import os
import random

import i8_data as I8
from i_common import INSTR_MC, LET, mc_body
from jkl_common import MAN, RES, h256

TARGET = {"logiqa2": 250, "arlsat": 250, "bbh_ld": 250, "reclor": 250}
SYN_N = 100
SYN_SEED0 = 500000  # Phase H used seeds 1..~400 per cell
LICENSE = dict(I8.LICENSE, reclor="ReClor: research use (non-commercial), metaeval/reclor mirror of the official release")


def items_new():
    out = [it for it in I8.new_items()]
    snap = glob.glob(f"{I8.HF}/datasets--olegbask--AR-LSAT/snapshots/*")[0]
    for i, l in enumerate(open(f"{snap}/train.jsonl")):
        ex = json.loads(l)
        ctx = ex["context"].strip()
        out.append(dict(dataset="arlsat", native_id=f"arlsat-train-{i}", group="ar-" + h256(I8.norm(ctx))[:12],
                        stem=ctx + "\n\n" + ex["question"].strip(), options=[o.strip() for o in ex["answers"]],
                        gold_idx=int(ex["label"]), source_split="train", rev=os.path.basename(snap)[:16], task=None))
    snap = glob.glob(f"{I8.HF}/datasets--metaeval--reclor/snapshots/*")[0]
    for ex in json.load(open(f"{snap}/train.json")):
        ctx = ex["context"].strip()
        out.append(dict(dataset="reclor", native_id=f"reclor-{ex['id_string']}", group="rc-" + h256(I8.norm(ctx))[:12],
                        stem=ctx + "\n\n" + ex["question"].strip(), options=[o.strip() for o in ex["answers"]],
                        gold_idx=int(ex["label"]), source_split="train", rev=os.path.basename(snap)[:16], task=None))
    return out


def items_old():
    old = [t for t in I8.old_texts() if not (t[0] == "reclor" and str(t[1]).startswith("train"))]
    for f in ("outputs/phase_i/manifest/i8_questions.jsonl", "outputs/phase_i/manifest/panel.jsonl",
              "outputs/phase_i/manifest/ouro_natural.jsonl"):
        for l in open(f):
            r = json.loads(l)
            body = r["prompt_text"].split("\n\n", 1)[-1].rsplit("\n\n(A)", 1)[0]
            old.append(("phase_i:" + r["dataset"], r["qid"], body))
    return old


def natural():
    items = items_new()
    old = items_old()
    old_norm = {I8.norm(x): (d, q) for d, q, x in old}
    inv, old_sh = collections.defaultdict(set), []
    for i, (d, q, x) in enumerate(old):
        s = I8.shingles(x)
        old_sh.append(s)
        for g in s:
            inv[g].add(i)
    for it in items:
        it["hash"] = h256("phase_jkl", it["dataset"], it["native_id"])
    items.sort(key=lambda it: (it["dataset"], it["hash"]))
    seen, new_inv, new_sh, pair_bad = {}, collections.defaultdict(set), [], set()
    for it in items:
        it["overlap"] = None
        n, s = I8.norm(it["stem"]), I8.shingles(it["stem"])
        if n in old_norm:
            it["overlap"] = f"exact:{old_norm[n][0]}:{old_norm[n][1]}"
        elif n in seen and it["dataset"] != "bbh_ld":
            it["overlap"] = f"exact_new:{seen[n][0]}"
            pair_bad.add(seen[n][1])  # cross-set duplicate (e.g. LogiQA 2.0 vs ReClor train): drop both groups
        else:
            cnt = collections.Counter(j for g in s for j in inv.get(g, ()))
            for j, c in cnt.most_common(3):
                jac = c / len(s | old_sh[j])
                if jac >= .5:
                    it["overlap"] = f"near:{old[j][0]}:{old[j][1]}:{jac:.2f}"
                    break
            if it["overlap"] is None and it["dataset"] != "bbh_ld":
                cnt = collections.Counter(j for g in s for j in new_inv.get(g, ()))
                for j, c in cnt.most_common(3):
                    o = new_sh[j]
                    if o[0]["group"] != it["group"] and c / len(s | o[1]) >= .5:
                        it["overlap"] = f"near_new:{o[0]['dataset']}:{o[0]['native_id']}:{c / len(s | o[1]):.2f}"
                        pair_bad.add(o[0]["group"])
                        break
        seen.setdefault(n, (f"{it['dataset']}:{it['native_id']}", it["group"]))
        if it["dataset"] != "bbh_ld":
            new_sh.append((it, s))
            for g in s:
                new_inv[g].add(len(new_sh) - 1)
    bad = {it["group"] for it in items if it["overlap"]} | pair_bad
    rows, summ = [], {}
    for ds, n in TARGET.items():
        pool = [it for it in items if it["dataset"] == ds]
        elig = [it for it in pool if it["group"] not in bad]
        groups = collections.OrderedDict()
        for it in sorted(elig, key=lambda it: it["hash"]):
            groups.setdefault(it["group"], []).append(it)
        pick = []
        if ds == "bbh_ld":
            per = collections.Counter()
            for g, v in groups.items():
                t = v[0]["task"]
                if per[t] + len(v) <= -(-n // 3) and len(pick) + len(v) <= n:
                    pick += v
                    per[t] += len(v)
        else:
            prefs = {"logiqa2": ("test", "dev"), "arlsat": ("test", "validation", "train"), "reclor": ("train",)}[ds]
            for pref in prefs:
                for g, v in groups.items():
                    if v[0]["source_split"] != pref or len(pick) + len(v) > n or v[0] in pick:
                        continue
                    pick += v
                    if len(pick) == n:
                        break
                if len(pick) == n:
                    break
        for it in pick:
            K = len(it["options"])
            split = "dev" if int(h256("phase_jkl_split", it["group"])[:8], 16) % 5 == 0 else "blind"
            rows.append(dict(dataset=ds, qid=f"jkl-{it['native_id']}", native_id=it["native_id"], group=it["group"],
                             task=it["task"] or ds, split=split, order="canonical", n_options=K, gold=LET[it["gold_idx"]],
                             kind="mc", source_split=it["source_split"], revision=it["rev"],
                             prompt_text=f"{INSTR_MC}\n\n{mc_body(it['stem'], it['options'])}"))
        ov = collections.Counter(":".join(it["overlap"].split(":")[:2]) for it in pool if it["overlap"])
        summ[ds] = dict(pool=len(pool), flagged=sum(bool(it["overlap"]) for it in pool), flagged_by=dict(ov),
                        excluded_groups=len({it["group"] for it in pool if it["group"] in bad}), eligible=len(elig),
                        target=n, selected=len(pick), deficit=max(0, n - len(pick)),
                        blind=sum(r["dataset"] == ds and r["split"] == "blind" for r in rows),
                        dev=sum(r["dataset"] == ds and r["split"] == "dev" for r in rows),
                        by_source_split=dict(collections.Counter(it["source_split"] for it in pick)),
                        by_task=dict(collections.Counter(it["task"] or ds for it in pick)),
                        gold=dict(sorted(collections.Counter(r["gold"] for r in rows if r["dataset"] == ds).items())),
                        license=LICENSE[ds])
    ovl = [dict(dataset=it["dataset"], native_id=it["native_id"], overlap=it["overlap"], group_excluded=it["group"] in bad)
           for it in items if it["overlap"] or it["group"] in bad]
    return rows, summ, ovl


def synthetic():
    import g2_tasks as G
    import h_tasks as H
    g2p, _ = H.g2_index()
    g2t = H.g2_trajs()
    hp, ht = set(), set()
    for r in map(json.loads, open("outputs/phase_h/manifest/h2_instances.jsonl")):
        for w in ("A", "B"):
            hp.add(H.norm_problem(r["worlds"][w]["prompt_text"]))
        g = H.GEN[r["family"]](random.Random(r["gen_seed"]), r["length"])
        if g:
            ht.add(H.traj(r["family"], g[1]["A"], g[0]))
            ht.add(H.traj(r["family"], g[1]["B"], g[0]))
    rows, rej = [], collections.Counter()
    seen_p, seen_t = set(), set()
    for fam in G.FAMILIES:
        for L in H.LENGTHS:
            made, seed = 0, SYN_SEED0
            while made < SYN_N:
                seed += 1
                r, why = H.make(fam, L, seed, made % 4)
                if r is None:
                    rej[why] += 1
                    continue
                npA = H.norm_problem(r["worlds"]["A"]["prompt_text"])
                npB = H.norm_problem(r["worlds"]["B"]["prompt_text"])
                if npA in g2p or npB in g2p or r["_traj"] in g2t or r["_trajB"] in g2t:
                    rej["overlaps_g2"] += 1
                    continue
                if npA in hp or npB in hp or r["_traj"] in ht or r["_trajB"] in ht:
                    rej["overlaps_phase_h"] += 1
                    continue
                if npA in seen_p or r["_traj"] in seen_t:
                    rej["duplicate"] += 1
                    continue
                seen_p.add(npA)
                seen_t.add(r["_traj"])
                del r["_traj"], r["_trajB"]
                # alternate wording preserving the result: same instance, other template (solver re-verified)
                alt_tpl = 1 - r["template"]
                gs = random.Random(r["gen_seed"])
                g = H.GEN[fam](gs, L)
                inst, W = g
                if fam == "swap":
                    inst["objs"] = W["A"]["start"]
                txt = G.render(fam, alt_tpl, inst, W["A"], L, r["options"])
                ok = G.solve(fam, txt) == r["worlds"]["A"]["answer"] and txt != r["worlds"]["A"]["prompt_text"]
                r["alt_wording"] = dict(prompt_text=txt, template=alt_tpl) if ok else None
                if not ok:
                    rej["alt_wording_unavailable"] += 1
                r["base"] = h256("jklsyn", fam, L, seed)[:12]
                r["qid"] = f"jkls-{fam}-{L}-{r['base']}"
                r["split"] = "dev" if int(h256("jklsyn_split", r["base"])[:8], 16) % 5 == 0 else "blind"
                r["rank"] = h256("jklsyn_rank", r["base"])[:12]
                r["gen_index"] = seed
                rows.append(r)
                made += 1
    summ = dict(n=len(rows), rejected=dict(rej),
                by_cell={f"{f}_{L}": sum(r["family"] == f and r["length"] == L for r in rows) for f in G.FAMILIES for L in H.LENGTHS},
                blind=sum(r["split"] == "blind" for r in rows), dev=sum(r["split"] == "dev" for r in rows),
                alt_wording=sum(r["alt_wording"] is not None for r in rows))
    return rows, summ


def main():
    os.makedirs(MAN, exist_ok=True)
    os.makedirs(f"{RES}/manifest", exist_ok=True)
    pn, ps = f"{MAN}/fresh_natural.jsonl", f"{MAN}/fresh_synth.jsonl"
    summ = {}
    if os.path.exists(pn) and os.path.exists(ps):
        raise SystemExit("frozen")
    if not os.path.exists(pn):
        rows, s, ovl = natural()
        with open(pn, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        with open(f"{MAN}/fresh_overlap.jsonl", "w") as fh:
            for r in ovl:
                fh.write(json.dumps(r) + "\n")
        s["_sha"] = h256(open(pn).read())[:16]
        s["_n"] = len(rows)
        s["_blind_natural"] = sum(r["split"] == "blind" for r in rows)
        s["_sets_with_items"] = sum(v["selected"] > 0 for k, v in s.items() if not k.startswith("_"))
        s["_replication_limited"] = s["_sets_with_items"] < 2 or s["_blind_natural"] < 300
        summ["natural"] = s
    if not os.path.exists(ps):
        rows, s = synthetic()
        with open(ps, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        s["_sha"] = h256(open(ps).read())[:16]
        summ["synthetic"] = s
    p = f"{RES}/manifest/fresh_summary.json"
    old = json.load(open(p)) if os.path.exists(p) else {}
    old.update(summ)
    json.dump(old, open(p, "w"), indent=1)
    print(json.dumps(old, indent=1)[:3000])


if __name__ == "__main__":
    main()
