"""Generate script/lanes_oc.json (Phase O lane C: groups o2, o3). Re-run to regenerate; holds are set per stage via
--release STAGE[,STAGE] (stages: v = validation + pilot; b1..b4 = O3 natural blind blocks; o2 = O2 dev + blind;
dev = O3 dev; syn = O3 synthetic blind; mid = mid-depth readers (correct/neutral); ext = sub10 4096 extension).
  python3 script/lanes_oc_gen.py --release v
"""
import argparse
import json

DEPTHS = {"tml": (1, 3, 5), "dory": (1, 2, 4), "ouro": (1, 2, 3, 4)}
SD = {m: (d[0], d[-1]) for m, d in DEPTHS.items()}
TYPES = {"tml": ["h200"], "dory": ["h200", "h100"], "ouro": ["h200", "h100"]}
SHARDS = {("ouro", 4): 3, ("ouro", 3): 2, ("ouro", 2): 2}    # Ouro HF sampler is the throughput bottleneck


def wrap(m, P, tag, tasks):
    if m == "ouro":
        t = " ".join(f"'{x} --model ouro --depth {P}'" for x in tasks)
        return f"bash script/run_hf_ouro.sh {{gpu}} {tag} {t}"
    return f"bash script/run_i.sh {{gpu}} {{port}} {m} {P} {tag} " + " ".join(f"'{x}'" for x in tasks)


def fix(m, t):
    """Ouro: O2 scoring on the fp32 uncached official forward, O3 generation on the bf16 static-cache sampler."""
    return t + (" --dtype fp32" if "o2_run" in t else " --dtype bf16") if m == "ouro" else t


def lane(tag, m, P, group, prio, after, scope, tasks, stage, rel):
    L = dict(tag=tag, ngpu=1, group=group, types=TYPES[m], prio=prio, after=after, scope=scope,
             cmd=wrap(m, P, tag, [fix(m, t) for t in tasks]),
             stage=stage)
    if m == "ouro":
        L["mem"] = "64G"
    if stage not in rel:
        L["hold"] = f"lane C stage {stage}: " + ("waiting for the frozen O1 ledger" if stage == "v" else
                                                "waiting for lane C validation + pilot review (no budget hold)")
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", default="")
    a = ap.parse_args()
    rel = set(filter(None, a.release.split(",")))
    out = []
    for m, ds in DEPTHS.items():
        S, D = SD[m]
        for P in ds:
            v = f"oc_v_{m}{P}"
            tasks = ["o2_run.py --task val", "o2_run.py --task score --set pilot"]
            if P in (S, D):
                o3 = ["o3_run.py --task val", "o3_run.py --task gen --set pilot", "o3_run.py --task gen --set pilot --kind synthetic --per 2"]
                tasks += o3
            if True:   # re-validation with the fixed val task (v1 prompt check read BatchEncoding keys), every model x depth
                out.append(lane(f"oc_v2_{m}{P}", m, P, "o2", 1, [], f"O2 {m} d{P}: validation v2", ["o2_run.py --task val"], "v", rel))
            out.append(lane(v, m, P, "o2", 1, [], f"O2/O3 {m} d{P}: 100-site validation, O2 pilot" +
                            (", O3 pilot (natural + synthetic, 8 per stratum)" if P in (S, D) else ""), tasks, "v", rel))
            # O2 dev + blind (natural + synthetic, worlds A/B): cheap, all depths
            vv = [v, f"oc_v2_{m}{P}"]
            out.append(lane(f"oc_o2_{m}{P}", m, P, "o2", 2, vv, f"O2 {m} d{P}: dev then blind readout",
                            ["o2_run.py --task score --set dev", "o2_run.py --task score --set blind"], "o2", rel))
            if P in (S, D):
                n = SHARDS.get((m, P), 1)
                prev = [v, f"oc_v2_{m}{P}"]
                for b in (1, 2, 3, 4):
                    tags = []
                    for i in range(n):
                        sh = f" --shard {i}/{n}" if n > 1 else ""
                        t = f"oc_o3_{m}{P}_b{b}" + (f"_s{i}" if n > 1 else "")
                        tags.append(t)
                        out.append(lane(t, m, P, "o3", 2 if b <= 2 else 3, prev, f"O3 {m} reader d{P}: natural blind blocks <= {b}"
                                        + (f" shard {i}/{n}" if n > 1 else ""), [f"o3_run.py --task gen --set blind --block {b}{sh}"],
                                        f"b{b}", rel))
                    prev = tags
                last = prev
                out.append(lane(f"oc_o3dev_{m}{P}", m, P, "o3", 3, [f"oc_o3_{m}{P}_b1" + ("_s0" if n > 1 else "")],
                                f"O3 {m} d{P}: dev natural (difficulty strata, precision forecast)",
                                ["o3_run.py --task gen --set dev"], "dev", rel))
                out.append(lane(f"oc_o3x_{m}{P}", m, P, "o3", 4, last, f"O3 {m} d{P}: frozen sub10 continued to 4096",
                                ["o3_run.py --task ext --set blind --block 4"], "ext", rel))
                syn = []
                for i in range(n):
                    sh = f" --shard {i}/{n}" if n > 1 else ""
                    t = f"oc_o3syn_{m}{P}" + (f"_s{i}" if n > 1 else "")
                    syn.append(t)
                    out.append(lane(t, m, P, "o3", 4, last, f"O3 {m} d{P}: synthetic world A blind" + (f" shard {i}/{n}" if n > 1 else ""),
                                    [f"o3_run.py --task gen --set blind --kind synthetic --block 4{sh}"], "syn", rel))
            else:   # mid reader: correct / neutral only, natural blind (mid -> D report)
                n = SHARDS.get((m, P), 1)
                for i in range(n):
                    sh = f" --shard {i}/{n}" if n > 1 else ""
                    out.append(lane(f"oc_o3mid_{m}{P}" + (f"_s{i}" if n > 1 else ""), m, P, "o3", 4, [v, f"oc_v2_{m}{P}"],
                                    f"O3 {m} mid reader d{P}: correct / neutral, natural blind" + (f" shard {i}/{n}" if n > 1 else ""),
                                    [f"o3_run.py --task gen --set blind --block 4 --arms correct,neutral{sh}"], "mid", rel))
    json.dump(dict(lanes=out), open("script/lanes_oc.json", "w"), indent=1)
    print(f"{len(out)} lanes; released stages: {sorted(rel)}; held: {sum('hold' in L for L in out)}")


if __name__ == "__main__":
    main()
