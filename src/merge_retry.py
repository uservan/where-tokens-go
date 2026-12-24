"""Build the 32k-cap result set: 16k records that finished + 32k reruns of the 16k-truncated ones
(same sampling_seed; generate_sglang.py --retry-from). Files given in --full are copied as-is
(e.g. TML GPQA, which has a complete 32k run). Output keeps one record per qid.

  python src/merge_retry.py --base EXP/pilot_vllm EXP/pilot_sglang --retry EXP/retry32k \
      --full EXP/pilot_sglang_32k --out EXP/merged_32k
"""
import argparse
import glob
import json
import os


def read(path):
    recs = {}
    for line in open(path):
        r = json.loads(line)
        recs.setdefault(r["qid"], r)
    return recs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", nargs="+", required=True)
    ap.add_argument("--retry", required=True)
    ap.add_argument("--full", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    full = {os.path.basename(f): f for d in a.full for f in glob.glob(os.path.join(d, "*.jsonl"))}
    for d in a.base:
        for f in sorted(glob.glob(os.path.join(d, "*.jsonl"))):
            name = os.path.basename(f)
            if name in full:
                recs, how = read(full[name]), "full-32k"
            else:
                recs = read(f)
                rf = os.path.join(a.retry, name)
                retry = read(rf) if os.path.exists(rf) else {}
                trunc = [q for q, r in recs.items() if r["stop_reason"] == "length"]
                missing = [q for q in trunc if q not in retry]
                assert not missing, f"{name}: {len(missing)} truncated items have no 32k rerun"
                for q in trunc:
                    assert retry[q]["sampling_seed"] == recs[q]["sampling_seed"]
                    recs[q] = retry[q]
                how = f"replaced {len(trunc)}"
            with open(os.path.join(a.out, name), "w") as g:
                for r in recs.values():
                    g.write(json.dumps(r, ensure_ascii=False) + "\n")
            left = sum(r["stop_reason"] == "length" for r in recs.values())
            print(f"{name:28s} n={len(recs):5d} {how:14s} still truncated at cap: {left}")


if __name__ == "__main__":
    main()
