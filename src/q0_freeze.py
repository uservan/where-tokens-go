"""Phase Q0 (lane QA): freeze the shared units before any Q outcome is seen.

  verify  O1 ledger hash f9093b4250e423cf (sha256 prefix of outputs/phase_o/manifest/o1_ledger.jsonl), the committed
          manifest at commit a0cc498, and the plan's counts (1,200 synthetic / 214 natural excluding pilot; ASDiv 200,
          SVAMP 5, MAWPS 6, BBH logical deduction 3).
  freeze  units = every eligible (item, world) of the ledger through o3_common.load_items(worlds=True) (identical to O2):
          synthetic worlds A and B, natural anchors; pilot rows kept as a separate excluded set. Heavy subset (hooks,
          continuations) = the ledger's frozen outcome-free `sub25` hash subset (stratified ~25% per stratum, per base,
          the subset shared with O5; P5 alignment is checked by q0_join when P5 publishes its subset).
          -> outputs/phase_q/manifest/q0_units.jsonl (private), results/phase_q/manifest/q0_manifest.json (committed),
             results/phase_q/q0/{counts,exclusions}.csv. Refuses to overwrite an existing frozen manifest.
  .venv/bin/python src/q0_freeze.py verify|freeze
"""
import collections
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from q_common import MAN, O1_COMMIT, O1_LEDGER, O1_SHA, RES, file_sha, load_jsonl, sha, unit_id  # noqa: E402
from jkl_common import wcsv  # noqa: E402

EXPECT = dict(synthetic=1200, natural=214, asdiv=200, svamp=5, mawps=6, bbh_ld=3)


def verify():
    out = {}
    fs = file_sha(O1_LEDGER)
    out["ledger_sha256"] = fs
    out["ledger_sha_ok"] = fs[:16] == O1_SHA
    try:
        man = json.loads(subprocess.run(["git", "show", f"{O1_COMMIT}:results/phase_o/manifest/o1_manifest.json"],
                                        capture_output=True, text=True, check=True).stdout)
        out["manifest_at_commit_sha"] = man.get("ledger_sha")
        out["manifest_at_commit_ok"] = man.get("ledger_sha") == O1_SHA
        out["manifest_n"] = man.get("n")
    except Exception as e:  # noqa: BLE001
        out["manifest_at_commit_ok"] = False
        out["manifest_error"] = repr(e)
    cur = json.load(open("results/phase_o/manifest/o1_manifest.json"))
    out["manifest_current_ok"] = cur.get("ledger_sha") == O1_SHA
    R = load_jsonl(O1_LEDGER)
    np_ = [r for r in R if r["split"] != "pilot"]
    c = collections.Counter(r["kind"] for r in np_)
    d = collections.Counter(r["dataset"] for r in np_ if r["kind"] == "natural")
    got = dict(synthetic=c["synthetic"], natural=c["natural"], **{k: d.get(k, 0) for k in ("asdiv", "svamp", "mawps", "bbh_ld")})
    out["counts"] = got
    out["counts_ok"] = got == EXPECT
    out["n_rows"] = len(R)
    out["n_pilot"] = sum(r["split"] == "pilot" for r in R)
    out["all_ok"] = bool(out["ledger_sha_ok"] and out["manifest_at_commit_ok"] and out["manifest_current_ok"] and out["counts_ok"])
    return out, R


def blind_outcomes_present():
    """-> list of files with blind O2-type outcomes on O1 IDs that existed at freeze time (existence only; QA never
    reads their values before the freeze)."""
    import glob
    hits = []
    for p in sorted(glob.glob("outputs/phase_o/c/o2_*.jsonl")) + sorted(glob.glob("outputs/phase_p/**/*.jsonl", recursive=True)):
        with open(p) as fh:
            for line in fh:
                if '"split": "blind"' in line or '"set": "blind"' in line:
                    hits.append(p)
                    break
    return hits


def freeze():
    v, R = verify()
    if not v["all_ok"]:
        print("[q0] REFUSED: ledger verification failed", json.dumps(v, indent=1))
        raise SystemExit(4)
    mp = f"{RES}/manifest/q0_manifest.json"
    if os.path.exists(mp):
        print(f"[q0] frozen manifest exists ({mp}); not overwriting")
        return
    from o3_common import load_items
    items = load_items(O1_LEDGER, worlds=True)
    byid = {r["id"]: r for r in R}
    units, excl = [], []
    for it in items:
        r = byid[it["qid"]]
        u = dict(uid=unit_id(it["qid"], it["world"]), qid=it["qid"], world=it["world"], base=it["base"],
                 dataset=it["dataset"], domain=it["domain"], stratum=it["stratum"], split=it["split"],
                 synthetic=it["synthetic"], family=it.get("family"), length=it.get("length"), rank=it.get("rank"),
                 hash=it.get("hash"), heavy=bool(r.get("sub25")), sub20=bool(r.get("sub20")),
                 has_next=bool(it.get("next_cue") and it.get("next_foil")), has_down=bool(it.get("down")),
                 audit=(r.get("audit") or {}).get("label"))
        if not (it.get("foil") and it.get("cue") and it.get("value")):
            excl.append(dict(u, reason="no foil/cue/value"))
            continue
        if it["value"] == it["foil"]:
            excl.append(dict(u, reason="foil equals value"))
            continue
        units.append(u)
    units.sort(key=lambda u: (u["synthetic"], u["stratum"], u["split"], u["hash"] or "", u["world"] or ""))
    os.makedirs(MAN, exist_ok=True)
    with open(f"{MAN}/q0_units.jsonl", "w") as fh:
        for u in units:
            fh.write(json.dumps(u) + "\n")
    with open(f"{MAN}/q0_exclusions.jsonl", "w") as fh:
        for u in excl:
            fh.write(json.dumps(u) + "\n")
    # heavy subset must be whole bases (all worlds of a base share sub25)
    hb = collections.defaultdict(set)
    for u in units:
        hb[u["base"]].add(u["heavy"])
    split_bases = [b for b, s in hb.items() if len(s) > 1]
    cnt = collections.Counter((u["synthetic"], u["stratum"], u["split"], u["heavy"]) for u in units)
    rows = [dict(kind="synthetic" if k[0] else "natural", stratum=k[1], split=k[2], heavy=k[3], units=n) for k, n in sorted(cnt.items())]
    os.makedirs(f"{RES}/q0", exist_ok=True)
    wcsv(f"{RES}/q0/counts.csv", rows)
    wcsv(f"{RES}/q0/exclusions.csv", [dict(uid=u["uid"], stratum=u["stratum"], split=u["split"], reason=u["reason"]) for u in excl]
         or [dict(uid="", stratum="", split="", reason="none")])
    blind_files = blind_outcomes_present()
    code = {f"src/{x}": file_sha(f"src/{x}")[:16] for x in sorted(os.listdir("src"))
            if x.startswith(("q0_", "q1_", "q2_", "q_common")) and x.endswith(".py")}
    nonpilot = [u for u in units if u["split"] != "pilot"]
    man = dict(schema=1, cfg="phase-q-v1", frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), o1_ledger_sha=O1_SHA,
               o1_commit=O1_COMMIT, verify=v, n_units=len(units), n_units_nonpilot=len(nonpilot),
               n_units_synthetic=sum(u["synthetic"] for u in nonpilot), n_units_natural=sum(not u["synthetic"] for u in nonpilot),
               n_bases_synthetic=len({u["base"] for u in nonpilot if u["synthetic"]}),
               n_bases_natural=len({u["base"] for u in nonpilot if not u["synthetic"]}),
               n_heavy_units=sum(u["heavy"] for u in nonpilot), n_heavy_bases=len({u["base"] for u in nonpilot if u["heavy"]}),
               heavy_rule="ledger sub25 (O1 frozen outcome-free 25% hash subset per stratum, whole bases; shared with O5)",
               heavy_split_bases=len(split_bases), n_excluded=len(excl),
               units_sha=sha(sorted(u["uid"] for u in units)), heavy_sha=sha(sorted(u["uid"] for u in nonpilot if u["heavy"])),
               heavy_uids=sorted(u["uid"] for u in nonpilot if u["heavy"]),
               blind_outcome_files_at_freeze=blind_files,
               analysis_label="confirmatory" if not blind_files else "confirmatory for Q (blind O2/P outcome files existed "
               "but were never read by lane QA before this freeze); see deviations_parts/qa.md",
               natural_scope="arithmetic-heavy exploratory transfer only (ASDiv 200, SVAMP 5, MAWPS 6, BBH LD 3)",
               code_sha=code)
    os.makedirs(f"{RES}/manifest", exist_ok=True)
    json.dump(man, open(mp, "w"), indent=1)
    print(f"[q0] frozen {len(units)} units ({man['n_units_nonpilot']} non-pilot; heavy {man['n_heavy_units']}), "
          f"excluded {len(excl)}, blind files at freeze {len(blind_files)}")


if __name__ == "__main__":
    task = sys.argv[1] if len(sys.argv) > 1 else "verify"
    if task == "verify":
        v, _ = verify()
        print(json.dumps(v, indent=1))
        raise SystemExit(0 if v["all_ok"] else 4)
    freeze()
