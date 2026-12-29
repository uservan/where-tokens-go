"""Phase M7 fresh panel (CPU, frozen once before any M7 generation).

Synthetic: 4 H2 families x lengths 4/8/12/16 x 50 new base instances from the unchanged Phase H generator
(h_tasks.make, solver-verified worlds A/B) on a disjoint seed range (800001..). Rejected if the normalized problem or
either world's state trajectory occurs in G2, any Phase H instance or the JKL fresh synthetic cohort, or duplicates an
earlier M7 instance. Gold position balanced per cell. Split 20% dev / 80% blind by base-instance hash.
Natural: up to 100 unused licensed items each from LogiQA 2.0, ReClor (train), AR-LSAT and BBH logical deduction,
selected with the JKL exclusion rules (exact normalized stems and word-8-gram Jaccard >= .5 against every earlier item)
with the JKL fresh natural cohort added to the excluded set; whole passage groups; hash order. Split 20/80 by group.
Shortfalls are reported, never filled from other sets. Natural and synthetic are never pooled.
  python src/m7_panel.py   -> outputs/phase_m/manifest/m7_{synth,natural}.jsonl, results/phase_m/manifest/m7_panel_summary.json
"""
import collections
import json
import os
import random

from m7_common import MAN, NAT_TARGET, RESMAN, SYN_PER_CELL, SYN_SEED0, h256, load_jsonl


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
    jp, jt = set(), set()
    for r in load_jsonl("outputs/phase_jkl/manifest/fresh_synth.jsonl"):
        for w in ("A", "B"):
            jp.add(H.norm_problem(r["worlds"][w]["prompt_text"]))
        g = H.GEN[r["family"]](random.Random(r["gen_seed"]), r["length"])
        if g:
            inst, W = g
            if r["family"] == "swap":
                inst["objs"] = W["A"]["start"]
            jt.add(H.traj(r["family"], W["A"], inst))
            jt.add(H.traj(r["family"], W["B"], inst))
    rows, rej = [], collections.Counter()
    seen_p, seen_t = set(), set()
    for fam in G.FAMILIES:
        for L in H.LENGTHS:
            made, seed = 0, SYN_SEED0
            while made < SYN_PER_CELL:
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
                if npA in jp or npB in jp or r["_traj"] in jt or r["_trajB"] in jt:
                    rej["overlaps_jkl"] += 1
                    continue
                if npA in seen_p or r["_traj"] in seen_t:
                    rej["duplicate"] += 1
                    continue
                seen_p.add(npA)
                seen_t.add(r["_traj"])
                del r["_traj"], r["_trajB"]
                r["base"] = h256("m7syn", fam, L, seed)[:12]
                r["qid"] = f"m7s-{fam}-{L}-{r['base']}"
                r["group"] = r["base"]
                r["split"] = "dev" if int(h256("m7syn_split", r["base"])[:8], 16) % 5 == 0 else "blind"
                r["rank"] = h256("m7syn_rank", r["base"])[:12]
                r["gen_index"] = seed
                rows.append(r)
                made += 1
    summ = dict(n=len(rows), target=SYN_PER_CELL * 16, rejected=dict(rej),
                by_cell={f"{f}_{L}": sum(r["family"] == f and r["length"] == L for r in rows) for f in G.FAMILIES for L in H.LENGTHS},
                blind=sum(r["split"] == "blind" for r in rows), dev=sum(r["split"] == "dev" for r in rows))
    return rows, summ


def natural():
    import jkl_data as J
    old_fn = J.items_old

    def items_old():
        old = old_fn()
        for r in load_jsonl("outputs/phase_jkl/manifest/fresh_natural.jsonl"):
            body = r["prompt_text"].split("\n\n", 1)[-1].rsplit("\n\n(A)", 1)[0]
            old.append(("phase_jkl:" + r["dataset"], r["qid"], body))
        return old
    J.items_old = items_old
    J.TARGET = dict(NAT_TARGET)
    rows, summ, ovl = J.natural()
    J.items_old = old_fn
    out = []
    for r in rows:
        r = dict(r)
        r["qid"] = "m7-" + r["native_id"]
        r["split"] = "dev" if int(h256("m7nat_split", r["group"])[:8], 16) % 5 == 0 else "blind"
        out.append(r)
    for ds, s in summ.items():
        s["blind"] = sum(r["dataset"] == ds and r["split"] == "blind" for r in out)
        s["dev"] = sum(r["dataset"] == ds and r["split"] == "dev" for r in out)
    return out, summ, ovl


def main():
    os.makedirs(MAN, exist_ok=True)
    os.makedirs(RESMAN, exist_ok=True)
    ps, pn = f"{MAN}/m7_synth.jsonl", f"{MAN}/m7_natural.jsonl"
    if os.path.exists(ps) and os.path.exists(pn):
        raise SystemExit("frozen")
    summ = {}
    if not os.path.exists(ps):
        rows, s = synthetic()
        with open(ps, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        s["_sha"] = h256(open(ps).read())[:16]
        summ["synthetic"] = s
    if not os.path.exists(pn):
        rows, s, ovl = natural()
        with open(pn, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        with open(f"{MAN}/m7_natural_overlap.jsonl", "w") as fh:
            for r in ovl:
                fh.write(json.dumps(r) + "\n")
        s["_n"] = len(rows)
        s["_sha"] = h256(open(pn).read())[:16]
        s["_shortfall"] = {k: v["deficit"] for k, v in s.items() if isinstance(v, dict) and v.get("deficit")}
        summ["natural"] = s
    p = f"{RESMAN}/m7_panel_summary.json"
    old = json.load(open(p)) if os.path.exists(p) else {}
    old.update(summ)
    json.dump(old, open(p, "w"), indent=1)
    print(json.dumps(old, indent=1)[:3000])


if __name__ == "__main__":
    main()
