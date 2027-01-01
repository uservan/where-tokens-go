"""Phase P0 ID sets (CPU): discovery (N3's 400 bases x worlds A/B) and replication (frozen O1 ledger), one private row per
(set, item, world) -> outputs/phase_p/manifest/p_ids.jsonl; committed counts + hashes only ->
results/phase_p/manifest/p_ids_manifest.json. Refuses to overwrite a frozen file with different content.

Row: pid (sha of set/id/world), set (discovery | replication), kind (synthetic | natural), split (blind | dev;
discovery: N3's own split), id (O1 id or N3 qid), base / group (bootstrap cluster), stratum, family, length, dataset,
domain, world (A | B | nat), hash + rank (O1 stable order within stratum x split), block (b10 | b25 | b50 | b50_k),
sub25 (P5), p4 (first 25 per stratum x split in hash order), o1_ledger_sha.
Prefix text, candidate strings and values are NOT copied: consumers read them from the ledger / N3 manifest by id, so
O2 and P share the exact strings (o1_common.load_ledger; n3_run.items / pieces / state_cands).
  PYTHONPATH=src python src/p0_ids.py
"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

LEDGER = "outputs/phase_o/manifest/o1_ledger.jsonl"
LEDGER_SHA = "f9093b4250e423cf"
OUTF = "outputs/phase_p/manifest/p_ids.jsonl"
MANF = "results/phase_p/manifest/p_ids_manifest.json"


def sha(*x):
    return hashlib.sha256("|".join(map(str, x)).encode()).hexdigest()[:16]


def block_of(rank):
    if rank < 10:
        return "b10"
    if rank < 35:
        return "b25"
    if rank < 85:
        return "b50"
    return f"b50_{(rank - 85) // 50 + 2}"


def build():
    h = hashlib.sha256(open(LEDGER, "rb").read()).hexdigest()[:16]
    if h != LEDGER_SHA:
        raise SystemExit(f"O1 ledger hash {h} != frozen {LEDGER_SHA}")
    rows = []
    led = [json.loads(l) for l in open(LEDGER)]
    p4n = {}
    for r in sorted(led, key=lambda r: (r["stratum"], r["split"], r["rank"])):
        if r["split"] == "pilot":
            continue
        k = (r["stratum"], r["split"])
        p4n[k] = p4n.get(k, 0) + 1
        worlds = ("A", "B") if r["kind"] == "synthetic" else ("nat",)
        for w in worlds:
            rows.append(dict(pid=sha("rep", r["id"], w), set="replication", kind=r["kind"], split=r["split"], id=r["id"],
                             base=r["group"], group=r["group"], stratum=r["stratum"], family=r.get("family"),
                             length=r.get("length"), dataset=r["dataset"], domain=r["domain"], world=w, hash=r["hash"],
                             rank=r["rank"], block=block_of(r["rank"]), sub25=bool(r["sub25"]), p4=p4n[k] <= 25,
                             o1_ledger_sha=LEDGER_SHA))
    from n3_run import items
    n3 = items()
    rk = {}
    for r in n3:
        k = (f"{r['family']}_{r['length']}", r["split"])
        rk[k] = rk.get(k, 0) + 1
        for w in ("A", "B"):
            rows.append(dict(pid=sha("disc", r["qid"], w), set="discovery", kind="synthetic", split=r["split"], id=r["qid"],
                             base=r["base"], group=r["base"], stratum=f"{r['family']}_{r['length']}", family=r["family"],
                             length=r["length"], dataset=f"h2_{r['family']}_{r['length']}", domain="synthetic", world=w,
                             hash=sha("n3order", r["base"]), rank=rk[k] - 1, block=block_of(rk[k] - 1), sub25=None,
                             p4=rk[k] <= 25, o1_ledger_sha=None))
    o1_bases = {r["group"] for r in led}
    overlap = sorted({r["base"] for r in n3} & {g.split("-", 1)[-1] for g in o1_bases})
    return rows, overlap


def main():
    rows, overlap = build()
    body = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    os.makedirs(os.path.dirname(OUTF), exist_ok=True)
    if os.path.exists(OUTF) and open(OUTF).read() != body:
        raise SystemExit(f"{OUTF} is frozen and differs; refusing to overwrite")
    if not os.path.exists(OUTF):
        open(OUTF + ".tmp", "w").write(body)
        os.replace(OUTF + ".tmp", OUTF)
    import collections
    cnt = collections.Counter((r["set"], r["kind"], r["split"]) for r in rows)
    bases = collections.Counter((r["set"], r["kind"], r["split"]) for r in rows if r["world"] in ("A", "nat"))
    man = dict(frozen_at="2027-01-01", file_sha=hashlib.sha256(body.encode()).hexdigest()[:16], o1_ledger_sha=LEDGER_SHA,
               n_rows=len(rows), rows={"/".join(k): v for k, v in sorted(cnt.items())},
               items={"/".join(k): v for k, v in sorted(bases.items())},
               n3_o1_base_overlap=len(overlap),
               strata={s: sum(1 for r in rows if r["stratum"] == s and r["set"] == "replication" and r["split"] == "blind"
                              and r["world"] in ("A", "nat")) for s in sorted({r["stratum"] for r in rows})},
               sub25_blind_items=sum(1 for r in rows if r["set"] == "replication" and r["split"] == "blind" and r["sub25"]
                                     and r["world"] in ("A", "nat")),
               pid_hashes=sha(*sorted(r["pid"] for r in rows)))
    os.makedirs(os.path.dirname(MANF), exist_ok=True)
    json.dump(man, open(MANF, "w"), indent=1)
    print(json.dumps({k: v for k, v in man.items() if k != "strata"}, indent=1))


if __name__ == "__main__":
    main()
