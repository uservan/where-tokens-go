"""Paired episode statistics: where do the saved reasoning tokens go?

For each model (1 pass vs deepest depth, same questions) and each annotator (and the majority vote,
ties broken by the annotator with the best gold-set kappa), per ThinkARM episode category:
  - mean reasoning tokens at shallow and deep depth, saving = shallow - deep (paired bootstrap 95% CI)
  - share of reasoning tokens, episode counts (maximal runs of one label) and tokens per episode
Category savings sum to the total saving by construction (each sentence/token counted once).
Only the reasoning part (sentence type 'think') is analysed; the final answer is reported separately.

  python src/episode_stats.py --docs outputs/episodes/pairs_docs.jsonl \
      --labels outputs/episodes/pairs/labels_{deepseek,glm,qwen}.jsonl --tiebreak deepseek
"""
import argparse
import collections
import json
import os
import random
import statistics as st

from episodes import LABELS, load_labels


def boot(diffs, iters=2000, seed=0):
    rng = random.Random(seed)
    ms = sorted(st.mean(rng.choices(diffs, k=len(diffs))) for _ in range(iters))
    return ms[int(0.025 * iters)], ms[int(0.975 * iters)]


def trace_stats(doc, lab):
    """tokens and episode counts per label over 'think' sentences; None if any sentence unlabeled."""
    tok, eps = collections.Counter(), collections.Counter()
    prev = None
    for i, s in enumerate(doc["sentences"]):
        if s["type"] != "think":
            continue
        l = lab.get((doc["doc_id"], i))
        if l is None:
            return None
        tok[l] += s["n_tok"]
        if l != prev:
            eps[l] += 1
        prev = l
    return tok, eps


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", required=True)
    ap.add_argument("--labels", nargs="+", required=True)
    ap.add_argument("--tiebreak", default="deepseek")
    ap.add_argument("--out", default="outputs/episodes/stats")
    a = ap.parse_args()
    docs = {d["doc_id"]: d for d in map(json.loads, open(a.docs))}
    pairs = [json.loads(l) for l in open(a.docs.replace(".jsonl", "_pairs.jsonl"))]
    anns = {os.path.basename(p).replace("labels_", "").replace(".jsonl", ""): load_labels(p) for p in a.labels}
    if len(anns) >= 3:
        keys = set.intersection(*(set(v) for v in anns.values()))
        maj = {}
        for k in keys:
            c = collections.Counter(anns[n][k] for n in anns).most_common()
            maj[k] = c[0][0] if (len(c) == 1 or c[0][1] > c[1][1]) else anns[a.tiebreak][k]
        anns["majority"] = maj
    os.makedirs(a.out, exist_ok=True)
    rows = []
    for name, lab in anns.items():
        for ds, m in sorted({(p.get("dataset", "all"), p["model"]) for p in pairs}):
            P = [p for p in pairs if p["model"] == m and p.get("dataset", "all") == ds]
            S, D = [], []
            for p in P:
                s = trace_stats(docs[f"{m}|p{p['shallow']}|{p['qid']}"], lab)
                d = trace_stats(docs[f"{m}|p{p['deep']}|{p['qid']}"], lab)
                if s and d:
                    S.append(s), D.append(d)
            if not S:
                continue
            deep = P[0]["deep"]
            tot_s = [sum(x[0].values()) for x in S]
            tot_d = [sum(x[0].values()) for x in D]
            diff = [x - y for x, y in zip(tot_s, tot_d)]
            lo, hi = boot(diff)
            print(f"\n== {name} | {ds} | {m} 1 vs {deep} passes | n={len(S)} pairs | reasoning tokens "
                  f"{st.mean(tot_s):.0f} -> {st.mean(tot_d):.0f}, saving {st.mean(diff):.0f} [{lo:.0f},{hi:.0f}]")
            print(f"  {'episode':10s} {'tok@1':>7s} {'tok@D':>7s} {'saving':>7s} {'95% CI':>15s} {'share@1':>8s} {'share@D':>8s}"
                  f" {'#ep@1':>6s} {'#ep@D':>6s} {'tok/ep@1':>8s} {'tok/ep@D':>8s}")
            check = 0
            for l in LABELS:
                ts, td = [x[0][l] for x in S], [x[0][l] for x in D]
                es, ed = [x[1][l] for x in S], [x[1][l] for x in D]
                dl = [x - y for x, y in zip(ts, td)]
                clo, chi = boot(dl)
                check += st.mean(dl)
                r = {"annotator": name, "dataset": ds, "model": m, "deep": deep, "n": len(S), "episode": l,
                     "tok_shallow": st.mean(ts), "tok_deep": st.mean(td), "saving": st.mean(dl), "ci_lo": clo, "ci_hi": chi,
                     "share_shallow": sum(ts) / sum(tot_s), "share_deep": sum(td) / sum(tot_d),
                     "ep_shallow": st.mean(es), "ep_deep": st.mean(ed),
                     "tok_per_ep_shallow": sum(ts) / max(1, sum(es)), "tok_per_ep_deep": sum(td) / max(1, sum(ed))}
                rows.append(r)
                print(f"  {l:10s} {r['tok_shallow']:7.0f} {r['tok_deep']:7.0f} {r['saving']:7.0f} [{clo:6.0f},{chi:6.0f}]"
                      f" {r['share_shallow']:8.3f} {r['share_deep']:8.3f} {r['ep_shallow']:6.1f} {r['ep_deep']:6.1f}"
                      f" {r['tok_per_ep_shallow']:8.1f} {r['tok_per_ep_deep']:8.1f}")
            assert abs(check - st.mean(diff)) < 1e-6, "category savings must sum to the total"
    with open(f"{a.out}/episode_savings.jsonl", "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"\nwrote {a.out}/episode_savings.jsonl")


if __name__ == "__main__":
    main()
