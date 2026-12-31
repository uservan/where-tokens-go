"""N0 availability matrix: model x set x endpoint from every existing raw output (Phases I, J-L, M, N).

Counts only (no ids or text leave outputs/). For each jsonl under outputs/phase_{i,jkl,m,n} (logs, ledgers, audit
labels and overlap manifests skipped) every row is attributed to
  model    row['model'] or the file name (tml / dory / ouro / others)
  set      row['dataset'], else 'syn:<family>' for synthetic rows, else the qid's dataset in a known manifest
  endpoint the file path with the model and depth stripped (e.g. phase_jkl/gen/l1c_{m}_r{d}) plus a readable label
and the number of rows, unique units (qid / base) and seeds is reported. A per-file cache (size + mtime) under
outputs/phase_n/n0/ keeps reruns cheap. Reused questions are the same unit in every endpoint: the matrix never counts a
reused question as a new confirmation (column 'unit_overlap_prior' marks units of an endpoint that also appear in an
earlier phase's endpoint for the same model).
  python src/n0_availability.py [--print]  -> results/phase_n/n0/availability.csv, availability_wide.csv
"""
import collections
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from jkl_common import wcsv  # noqa: E402

RES = "results/phase_n/n0"
CACHE = "outputs/phase_n/n0/availability_cache.json"
SKIP = ("/logs/", "ledger", "overlap", "audit_labels", "/i1/acct", "bench_", "/tml_diag/")
MODEL_RE = re.compile(r"(tml_fq|tml|dory|ouro|sensenova|qwen[\w.-]*|llama[\w.-]*|olmo[\w.-]*|phi[\w.-]*)", re.I)
LABEL = [  # (regex on endpoint, readable label)
    (r"phase_i/gen/i8_", "I8 natural writer traces"), (r"phase_i/gen/mc8192", "Phase I MC traces (8192 cap)"),
    (r"phase_i/gen/direct_", "direct answer (no reasoning)"), (r"phase_i/gen/i3_", "I3 label readout"),
    (r"phase_i/gen/i5_", "I5 forced answer"), (r"phase_i/gen/i4mc", "I4 MC uncertainty"), (r"phase_i/gen/i6p", "I6 probes"),
    (r"phase_i/gen/h2mid", "H2 synthetic mid-depth traces"), (r"phase_i/gen/ouro_nat", "Ouro natural traces"),
    (r"phase_i/gen/ouro_syn", "Ouro synthetic traces"), (r"phase_i/gen/ouro_logic", "Ouro logic traces"),
    (r"phase_i/gen/ouro_read", "Ouro readers"), (r"phase_i/i2/spans", "I2 synthetic spans"),
    (r"phase_i/manifest/writers_hist", "historical writer prefixes"),
    (r"phase_jkl/gen/l1w", "L1 writers (fresh natural)"), (r"phase_jkl/gen/l1c", "L1 common-reader continuations"),
    (r"phase_jkl/gen/l2w", "L2 writers (fresh synthetic)"), (r"phase_jkl/l2/", "L2 historical-state intervention"),
    (r"phase_jkl/gen/ir3", "I-repair 3 readouts"), (r"phase_jkl/k1", "K1"), (r"phase_jkl/k2", "K2"), (r"phase_jkl/k3", "K3"),
    (r"phase_jkl/j1s", "J1 synthetic hidden traces"), (r"phase_jkl/j1/", "J1 hidden traces (JS / motion)"),
    (r"phase_jkl/sites", "K sites"), (r"phase_jkl/invalid_runtime", "INVALID runtime v1 (excluded)"),
    (r"phase_jkl/manifest/discovery_traces", "discovery traces"), (r"phase_jkl/manifest/j0_traces", "J0 validation traces"),
    (r"phase_m/m0/", "M0 per-trace JS-motion"), (r"phase_m/m1/", "M1 hook captures (also M2/M3/M5 inputs)"),
    (r"phase_m/m4/", "M4 MC readout"), (r"phase_m/m6/", "M6 branch swap"), (r"phase_m/gen/m7w", "M7 writers"),
    (r"phase_m/m7/B_", "M7 block B rollback (primary)"), (r"phase_m/m7/C_", "M7 block C dose"),
    (r"phase_m/m7/N_", "M7 block N natural transfer"), (r"phase_m/m7/L_", "M7 block L long cap"),
    (r"phase_n/", "Phase N"),
]
PHASE_ORDER = {"phase_i": 0, "phase_jkl": 1, "phase_m": 2, "phase_n": 3}


def manifests():
    q2d = {}
    for f in (glob.glob("outputs/phase_i/manifest/*.jsonl") + glob.glob("outputs/phase_jkl/manifest/fresh_*.jsonl")
              + glob.glob("outputs/phase_m/manifest/m7_*.jsonl") + glob.glob("outputs/phase_n/manifest/*.jsonl")):
        if "overlap" in f or "writers_hist" in f:
            continue
        for l in open(f, errors="replace"):
            try:
                r = json.loads(l)
            except json.JSONDecodeError:
                continue
            q = r.get("qid") or r.get("base")
            d = r.get("dataset") or (f"syn:{r['family']}" if r.get("family") else None)
            if q and d:
                q2d.setdefault(str(q), d)
    return q2d


def endpoint_of(path):
    rel = os.path.relpath(path, "outputs")
    ep = MODEL_RE.sub("{m}", rel, count=1)
    ep = re.sub(r"_(?:p|r)\d+(?=\.jsonl|/)", "_{d}", ep)
    lab = next((l for r, l in LABEL if re.search(r, rel)), "other")
    return ep, lab


def scan_file(path, q2d):
    m0 = MODEL_RE.search(os.path.relpath(path, "outputs"))
    cnt = collections.defaultdict(lambda: [0, set(), set()])
    for l in open(path, errors="replace"):
        try:
            r = json.loads(l)
        except json.JSONDecodeError:
            continue
        if not isinstance(r, dict):
            continue
        m = str(r.get("model") or (m0.group(1) if m0 else "?")).lower()
        u = r.get("qid") or r.get("base") or r.get("uid")
        if u is None:
            continue
        u = str(u)
        d = r.get("dataset") or (f"syn:{r['family']}" if r.get("family") else None) or q2d.get(u) or "?"
        c = cnt[(m, d)]
        c[0] += 1
        c[1].add(u)
        if r.get("seed") is not None:
            c[2].add(str(r["seed"]))
    return {f"{m}|{d}": [v[0], sorted(v[1]), sorted(v[2])] for (m, d), v in cnt.items()}


def main(pr=False):
    os.makedirs(RES, exist_ok=True)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    cache = {}
    if os.path.exists(CACHE):
        try:
            cache = json.load(open(CACHE))
        except (OSError, json.JSONDecodeError):
            cache = {}
    q2d = None
    files = []
    for ph in ("phase_i", "phase_jkl", "phase_m", "phase_n"):
        files += sorted(glob.glob(f"outputs/{ph}/**/*.jsonl", recursive=True))
    agg = collections.defaultdict(lambda: dict(rows=0, units=set(), seeds=set(), files=0))
    for f in files:
        if any(s in f for s in SKIP) or f.endswith(".tmp"):
            continue
        st = os.stat(f)
        sig = f"{st.st_size}:{int(st.st_mtime)}"
        if cache.get(f, {}).get("sig") != sig:
            if q2d is None:
                q2d = manifests()
            cache[f] = dict(sig=sig, cells=scan_file(f, q2d))
        ep, lab = endpoint_of(f)
        for k, (n, us, ss) in cache[f]["cells"].items():
            m, d = k.split("|", 1)
            m = "shared (model-agnostic manifest)" if m == "?" else m
            a = agg[(f.split("/")[1], ep, lab, m, d)]
            a["rows"] += n
            a["units"].update(us)
            a["seeds"].update(ss)
            a["files"] += 1
    tmp = CACHE + ".tmp"
    json.dump(cache, open(tmp, "w"))
    os.replace(tmp, CACHE)
    # units seen in an earlier phase for the same model (reused questions are not new confirmations)
    prior = collections.defaultdict(set)
    rows = []
    for key in sorted(agg, key=lambda k: (PHASE_ORDER.get(k[0], 9), k[1], k[3], k[4])):
        ph, ep, lab, m, d = key
        a = agg[key]
        ov = len(a["units"] & set().union(*[prior[(p, m)] for p in PHASE_ORDER if PHASE_ORDER[p] < PHASE_ORDER.get(ph, 9)]))
        rows.append(dict(phase=ph, endpoint=lab, path=ep, model=m, set=d, rows=a["rows"], unique_units=len(a["units"]),
                         seeds=len(a["seeds"]), files=a["files"], unit_overlap_prior=ov,
                         excluded="yes (invalid runtime)" if "invalid_runtime" in ep else ""))
    for key, a in agg.items():
        prior[(key[0], key[3])].update(a["units"])
    wcsv(f"{RES}/availability.csv", rows)
    wide = collections.defaultdict(dict)
    for r in rows:
        if r["excluded"]:
            continue
        wide[(r["model"], r["set"])][r["endpoint"]] = max(wide[(r["model"], r["set"])].get(r["endpoint"], 0),
                                                           r["unique_units"])
    eps = sorted({e for v in wide.values() for e in v})
    wcsv(f"{RES}/availability_wide.csv", [dict(model=m, set=d, **{e: v.get(e, 0) for e in eps})
                                          for (m, d), v in sorted(wide.items())])
    if pr:
        for r in rows:
            print(f"{r['phase']:9s} {r['model']:6s} {r['set']:22s} {r['unique_units']:6d} units {r['rows']:7d} rows  {r['endpoint']}")
    print(f"[n0 availability] {len(rows)} model x set x endpoint cells -> {RES}/availability.csv")
    return rows


if __name__ == "__main__":
    main("--print" in sys.argv)
