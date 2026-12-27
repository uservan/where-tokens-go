"""Phase G tracking: planned / eligible / attempted / valid / failed / pending by lane, model and set, with GPU-hours
parsed from lane logs ("gpu_hours=" lines; local HF lanes included). -> results/phase_g/tracking.csv, gpu_hours.csv"""
import collections
import csv
import glob
import json
import os
import re

OUT = "results/phase_g"


def count(fn, key=None):
    if not os.path.exists(fn):
        return 0
    return sum(1 for _ in open(fn))


def main():
    rows = []
    man = [json.loads(l) for l in open("outputs/phase_g/manifest/g1_questions.jsonl")]
    sets = collections.Counter(r["dataset"] for r in man)
    for m, Ps in (("tml", (1, 3, 5)), ("dory", (1, 2, 4))):
        got = collections.Counter()
        for fn in glob.glob(f"outputs/phase_g/g1/{m}_p*.s*of*.jsonl"):
            for r in map(json.loads, open(fn)):
                got[(r["dataset"], r["depth"], r["finish"] is not None)] += 1
        for ds, n in sets.items():
            for P in Ps:
                rows.append(dict(lane="G1", model=m, set=ds, arm=f"depth{P}", planned=n * 3, eligible=n * 3,
                                 attempted=got[(ds, P, True)] + got[(ds, P, False)], valid=got[(ds, P, True)],
                                 failed=got[(ds, P, False)], pending=n * 3 - got[(ds, P, True)] - got[(ds, P, False)]))
    for m, Ps in (("tml", (1, 2, 3, 4, 5)), ("dory", (1, 2, 4))):
        for P in Ps:
            n = count(f"outputs/phase_g/g2/scores_{m}_p{P}.jsonl")
            rows.append(dict(lane="G2_scores", model=m, set="synthetic", arm=f"depth{P}", planned=32000, eligible=32000, attempted=n,
                             valid=n, failed=32000 - n if n else 0, pending=0 if n else 32000))
        for P in (Ps[0], Ps[-1]):
            n = count(f"outputs/phase_g/g2/cot_{m}_p{P}.jsonl")
            rows.append(dict(lane="G2_cot", model=m, set="synthetic", arm=f"depth{P}", planned=1600, eligible=1600, attempted=n, valid=n,
                             failed=1600 - n if n else 0, pending=0 if n else 1600))
    for m, D in (("tml", 5), ("dory", 4)):
        pairs = [json.loads(l) for w in ("g0", "g1") for l in (open(f"outputs/phase_g/g3/pairs_{w}.jsonl") if os.path.exists(f"outputs/phase_g/g3/pairs_{w}.jsonl") else [])]
        pm = [r for r in pairs if r["model"] == m and r["kind"] == "main"]
        rows.append(dict(lane="G3_pairs", model=m, set="12 sets", arm="main", planned=1200, eligible=len(pm), attempted=len(pm), valid=len(pm)))
        sc = {}
        for fn in glob.glob(f"outputs/phase_g/g3/sites_{m}.s*.jsonl"):
            for r in map(json.loads, open(fn)):
                sc[r["qid"]] = r
        ok = sum(1 for r in sc.values() if r["status"] == "ok" and isinstance(r.get("sources", {}).get("S"), dict))
        rows.append(dict(lane="G3_sites", model=m, set="12 sets", arm="omitted+retained", planned=len(pm), eligible=sum(1 for r in sc.values() if r["status"] == "ok"),
                         attempted=len(sc), valid=ok, failed=sum(1 for r in sc.values() if r["status"] == "ok" and not isinstance(r.get("sources", {}).get("S"), dict))))
        cand = [r for r in pm if r["g4"]]
        for P in (1, D):
            for long in ("", "_long"):
                n = count(f"outputs/phase_g/g4/cont_{m}_r{P}{long}.jsonl")
                rows.append(dict(lane="G4" + long, model=m, set="12 sets", arm=f"reader{P}", planned=360 * 7 * 3 if not long else None,
                                 eligible=len(cand), attempted=n, valid=n))
        for st in ("s1", "dd", "s2"):
            n = count(f"outputs/phase_g/g5/{st}_{m}.jsonl")
            rows.append(dict(lane=f"G5_{st}", model=m, set="12 sets", arm=st, attempted=n, valid=n))
        n = sum(count(f) for f in glob.glob(f"outputs/phase_g/g6/patch_{m}*.jsonl"))  # unsharded + shard files are disjoint
        rows.append(dict(lane="G6", model=m, set="synthetic", arm="recipients", planned=1600, eligible=1600, attempted=n, valid=n, pending=1600 - n))
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(f"{OUT}/tracking.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    gh = collections.defaultdict(float)
    for fn in glob.glob("outputs/logs/v3_g*.log"):
        tag = os.path.basename(fn)[3:-4]
        for l in open(fn, errors="ignore"):
            mm = re.search(r"gpu_hours=([\d.]+)", l)
            if mm:
                gh[tag] += float(mm.group(1))
    with open(f"{OUT}/gpu_hours.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["lane", "gpu_hours"])
        for k, v in sorted(gh.items()):
            w.writerow([k, round(v, 3)])
        w.writerow(["TOTAL", round(sum(gh.values()), 2)])


if __name__ == "__main__":
    main()
