"""Write script/lanes_od.json (Phase O lane D: O4 / O5). Stages:
  pd      pilot + dev writers, dev continuations (10 per stratum), dev repeat check, O5 dev     (validation, throughput)
  b<N>    blind balanced blocks, cumulative ranks < N per stratum (10, 35, 85, all): writers, O4 continuations
          (cut 128 correct/neutral for all; cuts 256/512 + sham on sub20), then O5 nat / syn / trace (sub25)
Usage: python3 script/lanes_od_gen.py [--release pd,b10,...]   (stages not listed keep "hold")
"""
import json
import sys

SD = {"tml": (1, 5), "dory": (1, 4), "ouro": (1, 4)}
BLOCKS = (10, 35, 85, 0)
release = set(sys.argv[sys.argv.index("--release") + 1].split(",")) if "--release" in sys.argv else set()


def runner(m, P, tag, tasks):
    q = " ".join(f"'{t}'" for t in tasks)
    if m == "ouro":
        return f"bash script/run_hf_ouro.sh {{gpu}} {tag} {q}"
    return f"bash script/run_i.sh {{gpu}} {{port}} {m} {P} {tag} {q}"


def o4(m, P, task, extra):
    return (f"o4_ouro.py --depth {P} --task {task} {extra}" if m == "ouro" else f"o4_gen.py --task {task} {extra}").strip()


def o5(m, P, extra):
    return (f"o5_gen.py --model ouro --depth {P} {extra}" if m == "ouro" else f"o5_gen.py {extra}").strip()


lanes = []


def add(tag, group, prio, after, m, P, tasks, stage, scope):
    t = dict(tag=tag, ngpu=1, group=group, types=["h200", "h100"], prio=prio, after=after, scope=scope,
             cmd=runner(m, P, tag, tasks))
    if m == "ouro":
        t["mem"] = "64G"
    if stage not in release:
        t["hold"] = f"lane D stage {stage}: waiting for frozen O1 ledger / dev validation"
    lanes.append(t)


for m, (S, D) in SD.items():
    wt = {P: f"od_o4w_{m}{P}_pd" for P in (S, D)}
    for P in (S, D):
        add(wt[P], "o4", 1, [], m, P, [o4(m, P, "w", "--which pilot"), o4(m, P, "w", "--which dev")], "pd",
            f"O4 {m} p{P}: pilot + dev writers (10 per stratum), seed 15100, cap 2048")
    for P in (S, D):
        add(f"od_o4c_{m}{P}_pd", "o4", 1, list(wt.values()), m, P,
            [o4(m, P, "c", "--which pilot --cuts 128"),
             o4(m, P, "c", "--which dev --cuts 128,256,512 --arms correct,neutral,sham"),
             o4(m, P, "c", "--which dev --cuts 128 --repeat 48"),
             o5(m, P, "--set nat --which dev"), o5(m, P, "--set syn --which dev"),
             o5(m, P, "--set trace --which dev")], "pd",
            f"O4/O5 {m} reader p{P}: pilot + dev continuations, repeat check, O5 dev")
    if m != "ouro":   # dev trace edits rerun after the answer-proposal fix (ouro dev trace already had eligible items)
        for P in (S, D):
            add(f"od_o5tr_{m}{P}_dev", "o5", 1, list(wt.values()), m, P, [o5(m, P, "--set trace --which dev")], "pd",
                f"O5 {m} reader p{P}: dev natural-trace edits (rerun with has_answer_proposal)")
    prev_c = []
    for N in BLOCKS:
        st = f"b{N or 'all'}"
        per = f"--per {N}" if N else ""
        wtb = {P: f"od_o4w_{m}{P}_{st}" for P in (S, D)}
        for P in (S, D):
            add(wtb[P], "o4", 2, [f"od_o4c_{m}{S}_pd", f"od_o4c_{m}{D}_pd"], m, P, [o4(m, P, "w", f"--which blind {per}")], st,
                f"O4 {m} p{P}: blind writers, ranks < {N or 'all'} per stratum")
        cts = []
        for P in (S, D):
            tag = f"od_o4c_{m}{P}_{st}"
            cts.append(tag)
            add(tag, "o4", 2, list(wtb.values()) + prev_c, m, P,
                [o4(m, P, "c", f"--which blind {per} --cuts 128"),
                 o4(m, P, "c", f"--which blind {per} --cuts 128,256,512 --arms correct,neutral,sham")], st,
                f"O4 {m} reader p{P}: blind block ranks < {N or 'all'}: cut 128 correct/neutral; sub20 cuts 256/512 + sham")
        for P in (S, D):
            add(f"od_o5_{m}{P}_{st}", "o5", 3, list(wtb.values()), m, P,
                [o5(m, P, f"--set nat --which blind {per}"), o5(m, P, f"--set syn --which blind {per}"),
                 o5(m, P, f"--set trace --which blind {per}")], st,
                f"O5 {m} reader p{P}: blind sub25 ranks < {N or 'all'}: canonical nat / syn, natural-trace edits")
        prev_c = cts

json.dump({"lanes": lanes}, open("script/lanes_od.json", "w"), indent=1)
print(len(lanes), "lanes;", sum("hold" not in t for t in lanes), "released")
