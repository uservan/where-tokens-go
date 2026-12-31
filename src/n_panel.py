"""Phase N frozen panels and common ID ledger (CPU, frozen once, before any Phase N prediction exists).

  .venv/bin/python src/n_panel.py synth     -> outputs/phase_n/manifest/n_synth.jsonl
  .venv/bin/python src/n_panel.py natural   -> outputs/phase_n/manifest/n_natural.jsonl (+ n_natural_stress.jsonl, overlap log)
  .venv/bin/python src/n_panel.py ledger    -> outputs/phase_n/manifest/ledger.jsonl, results/phase_n/manifest/*.json
A file that exists is frozen and never rewritten (the command refuses).

Synthetic (docs/phase-n-cross-model-evidence.md, "Common sample"): 4 H2 families x lengths 4/8/12/16 x 60 new base
instances from the unchanged Phase H generator (h_tasks.make: G2 renderer, options, independent answer solver), seed
range 900001.. (H 1.., JKL 500001.., M7 800001..). Each base keeps world A (the evaluated question) and world B (minimal
upstream change: different midpoint state after L/2 updates AND different answer; the N3 counterfactual). Rejected if
the normalized problem or either world's state trajectory occurs in G2, Phase H, JKL fresh, M7 or an earlier N
instance. Every intermediate state of both worlds is re-derived by an independent text-parsing simulator
(n_panel_verify.states_from_text) and must equal the generator's states; answer = last state; midpoint differs.
Gold position balanced per cell (A world). Split 20% dev / 80% blind by base hash; sub20 = separate frozen 20% hash flag.

Natural: target 100 unique IDs per set. Domains and pools (labeled, non-training splits in preference order):
  logic       logiqa2 (test, dev), reclor (validation)          fallbacks logiqa1 (test, validation), arlsat (test, validation)
  science     arc (ARC-Challenge test, validation), obqa (test, validation), gpqa (diamond)
                                                                fallbacks sciq (test, validation), arc_easy (test, validation)
  arithmetic  gsm8k (test), svamp (ChilleD test)                fallbacks asdiv (validation = full ASDiv), mawps (Calc-mawps test, validation)
  general     mmlupro (test)                                    fallbacks csqa (validation), piqa (validation)
Fallback rule (availability only, frozen before outcomes): within a domain, fallbacks are added in order, each as its
own dataset with target 100, while the domain has fewer full (>= 100 eligible) sets than primary sets. A short set is
kept with its deficit and never filled from another set. Training splits form separately labeled stress sets
(n_natural_stress.jsonl; reclor_train, gsm8k_train, svamp_train) and never enter primaries.
Exclusions: exact normalized stem, shared passage (normalized first paragraph) and word 8-gram Jaccard >= .5 against
every prior-phase item (all outputs/*/manifest natural manifests incl. G1/H6/I8/I panel/Ouro/JKL/M7, plus every
gsm8k/mmlupro/gpqa qid found in any outputs/**/*.json[l]), and against items already selected earlier in the N panel
(fixed set order) or earlier in the same set (hash order). A whole passage group is excluded if any member is flagged.
Selection: sha256 hash order of whole groups. Split 20% dev / 80% blind by group hash.
"""
import collections
import glob
import json
import os
import random
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i_common import INSTR_MC, LET, mc_body  # noqa: E402
from jkl_common import h256, load_jsonl  # noqa: E402

OUT = "outputs/phase_n"
MAN = f"{OUT}/manifest"
RESMAN = "results/phase_n/manifest"
HF = "/scratch/pioneer/jobs/wxy320/huggingface/hub"
LQ2 = "/scratch/pioneer/jobs/wxy320/i8_raw/logiqa2"
SYN_PER_CELL = 60
SYN_SEED0 = 900000
NAT_TARGET = 100
INSTR_NUM = "Solve the following problem. Put your final answer as a number in \\boxed{}."
DOMAINS = collections.OrderedDict([
    ("logic", (("logiqa2", "reclor"), ("logiqa1", "arlsat"))),
    ("science", (("arc", "obqa", "gpqa"), ("sciq", "arc_easy"))),
    ("arithmetic", (("gsm8k", "svamp"), ("asdiv", "mawps"))),
    ("general", (("mmlupro",), ("csqa", "piqa"))),
])
STRESS = ("reclor_train", "gsm8k_train", "svamp_train")
P_SYN, P_NAT, P_STRESS, P_LEDGER = (f"{MAN}/n_synth.jsonl", f"{MAN}/n_natural.jsonl", f"{MAN}/n_natural_stress.jsonl",
                                    f"{MAN}/ledger.jsonl")


# ---------------------------------------------------------------- consumers
def panel_synth():
    return load_jsonl(P_SYN)


def panel_natural(stress=False):
    return load_jsonl(P_STRESS if stress else P_NAT)


def sub20(qid):
    """frozen 20% hash subset (independent of the dev/blind split and of every outcome)."""
    return int(h256("n_sub20", qid)[:8], 16) % 5 == 0


def domain_of(ds):
    for d, (prim, fb) in DOMAINS.items():
        if ds in prim or ds in fb or ds.replace("_train", "") in prim:
            return d
    if ds.startswith("h2_"):
        return "synthetic"
    raise KeyError(ds)


# ---------------------------------------------------------------- helpers
def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(s).lower())).strip()


def shingles(s, n=8):
    w = norm(s).split()
    return {tuple(w[i:i + n]) for i in range(max(1, len(w) - n + 1))}


def snap(repo):
    s = sorted(glob.glob(f"{HF}/datasets--{repo.replace('/', '--')}/snapshots/*"))
    return s[0] if s else None


def pq(repo, pattern):
    import pandas as pd
    for s in sorted(glob.glob(f"{HF}/datasets--{repo.replace('/', '--')}/snapshots/*")):
        f = sorted(glob.glob(f"{s}/{pattern}"))
        if f:
            return pd.read_parquet(f[0]), os.path.basename(s)[:16]
    return None


# ---------------------------------------------------------------- synthetic
def _synth_exclusions():
    import g2_tasks as G
    import h_tasks as H
    probs, _ = H.g2_index()
    trajs = set(H.g2_trajs())
    for f in ("outputs/phase_h/manifest/h2_instances.jsonl", "outputs/phase_jkl/manifest/fresh_synth.jsonl",
              "outputs/phase_m/manifest/m7_synth.jsonl"):
        for r in load_jsonl(f):
            for w in ("A", "B"):
                probs.add(H.norm_problem(r["worlds"][w]["prompt_text"]))
            g = H.GEN[r["family"]](random.Random(r["gen_seed"]), r["length"])
            if g:
                inst, W = g
                if r["family"] == "swap":
                    inst["objs"] = W["A"]["start"]
                trajs.add(H.traj(r["family"], W["A"], inst))
                trajs.add(H.traj(r["family"], W["B"], inst))
    del G
    return probs, trajs


def synthetic():
    import g2_tasks as G
    import h_tasks as H
    from n_panel_verify import verify_instance
    probs, trajs = _synth_exclusions()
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
                if npA in probs or npB in probs or r["_traj"] in trajs or r["_trajB"] in trajs:
                    rej["overlaps_prior"] += 1
                    continue
                if npA in seen_p or npB in seen_p or r["_traj"] in seen_t or r["_trajB"] in seen_t:
                    rej["duplicate"] += 1
                    continue
                bad = verify_instance(r)
                if bad:
                    rej["verify:" + bad] += 1
                    continue
                seen_p.update((npA, npB))
                seen_t.update((r["_traj"], r["_trajB"]))
                del r["_traj"], r["_trajB"]
                r["base"] = h256("nsyn", fam, L, seed)[:12]
                r["qid"] = f"ns-{fam}-{L}-{r['base']}"
                r["dataset"] = f"h2_{fam}_{L}"
                r["group"] = r["base"]
                r["split"] = "dev" if int(h256("nsyn_split", r["base"])[:8], 16) % 5 == 0 else "blind"
                r["sub20"] = sub20(r["qid"])
                r["gen_index"] = seed
                r["counterfactual"] = dict(world="B", mid_changed=r["worlds"]["A"]["mid"] != r["worlds"]["B"]["mid"],
                                           answer_changed=r["worlds"]["A"]["answer"] != r["worlds"]["B"]["answer"],
                                           mid_step=L // 2)
                r["verified_states"] = True
                rows.append(r)
                made += 1
    summ = dict(n=len(rows), target=SYN_PER_CELL * 16, rejected=dict(rej), seed_range=[SYN_SEED0 + 1, max(r["gen_index"] for r in rows)],
                by_cell={f"{f}_{L}": sum(r["family"] == f and r["length"] == L for r in rows) for f in G.FAMILIES for L in H.LENGTHS},
                blind=sum(r["split"] == "blind" for r in rows), dev=sum(r["split"] == "dev" for r in rows),
                sub20=sum(r["sub20"] for r in rows),
                gold_pos=dict(collections.Counter(r["worlds"]["A"]["gold"] for r in rows)),
                all_states_verified=all(r["verified_states"] for r in rows))
    return rows, summ


# ---------------------------------------------------------------- natural pools
def _mc(ds, nid, group, stem, options, gold_idx, split, rev, kind="mc", perm_seed=None, k=None):
    return dict(dataset=ds, native_id=nid, group=group, stem=str(stem).strip(), options=[str(o).strip() for o in options],
                gold_idx=int(gold_idx), source_split=split, rev=rev, kind=kind, gold_text=str(options[int(gold_idx)]).strip())


def _num(ds, nid, stem, gold, split, rev):
    return dict(dataset=ds, native_id=nid, group=nid, stem=str(stem).strip(), options=None, gold=str(gold).strip(),
                source_split=split, rev=rev, kind="svamp")


def pool(ds):
    """-> (items, access note) or (None, reason). Items: candidate dicts in no particular order."""
    out = []
    if ds in ("logiqa2", "logiqa2_train"):
        for split in (("train",) if ds.endswith("_train") else ("test", "dev")):
            f = f"{LQ2}/{split}.txt"
            if not os.path.exists(f):
                return None, f"missing {f}"
            rev = h256(open(f).read())[:16]
            for l in open(f):
                ex = json.loads(l)
                ctx = ex["text"].strip()
                out.append(_mc(ds, f"logiqa2-{split}-{ex['id']}", "lq2-" + h256(norm(ctx))[:12],
                               ctx + "\n\n" + ex["question"].strip(), ex["options"], ex["answer"], split, rev) | dict(passage=ctx))
        return out, "local csitfun/LogiQA2.0 (CC BY-NC-SA 4.0)"
    if ds in ("reclor", "reclor_train"):
        s = snap("metaeval/reclor")
        f = "train.json" if ds.endswith("_train") else "val.json"
        for ex in json.load(open(f"{s}/{f}")):
            ctx = ex["context"].strip()
            out.append(_mc(ds, f"reclor-{ex['id_string']}", "rc-" + h256(norm(ctx))[:12], ctx + "\n\n" + ex["question"].strip(),
                           ex["answers"], ex["label"], f.split(".")[0], os.path.basename(s)[:16]) | dict(passage=ctx))
        return out, "local metaeval/reclor (research use, non-commercial); test split unlabeled -> not used"
    if ds == "logiqa1":
        for split in ("test", "validation"):
            r = pq("lucasmccabe/logiqa", f"default/{split}/*.parquet")
            if r is None:
                return None, "lucasmccabe/logiqa parquet not local"
            d, rev = r
            for i, ex in d.iterrows():
                ctx = ex["context"].strip()
                out.append(_mc(ds, f"logiqa-{split}-{i}", "lq1-" + h256(norm(ctx))[:12], ctx + "\n\n" + ex["query"].strip(),
                               list(ex["options"]), ex["correct_option"], split, rev) | dict(passage=ctx))
        return out, "local lucasmccabe/logiqa (LogiQA English)"
    if ds == "arlsat":
        s = snap("olegbask/AR-LSAT")
        for split in ("test", "validation"):
            for i, l in enumerate(open(f"{s}/{split}.jsonl")):
                ex = json.loads(l)
                ctx = ex["context"].strip()
                out.append(_mc(ds, f"arlsat-{split}-{i}", "ar-" + h256(norm(ctx))[:12], ctx + "\n\n" + ex["question"].strip(),
                               ex["answers"], ex["label"], split, os.path.basename(s)[:16]) | dict(passage=ctx))
        return out, "local olegbask/AR-LSAT (MIT)"
    if ds in ("arc", "arc_easy"):
        cfg = "ARC-Challenge" if ds == "arc" else "ARC-Easy"
        for split in ("test", "validation"):
            r = pq("allenai/ai2_arc", f"{cfg}/{split}-*.parquet")
            if r is None:
                return None, f"allenai/ai2_arc {cfg} not local"
            d, rev = r
            for _, ex in d.iterrows():
                labs = list(ex["choices"]["label"])
                if ex["answerKey"] not in labs:
                    continue
                out.append(_mc(ds, ex["id"], ex["id"], ex["question"], list(ex["choices"]["text"]), labs.index(ex["answerKey"]),
                               split, rev))
        return out, f"local allenai/ai2_arc {cfg} (CC BY-SA 4.0)"
    if ds == "obqa":
        for split in ("test", "validation"):
            d, rev = pq("allenai/openbookqa", f"main/{split}-*.parquet")
            for _, ex in d.iterrows():
                labs = list(ex["choices"]["label"])
                out.append(_mc(ds, ex["id"], ex["id"], ex["question_stem"], list(ex["choices"]["text"]), labs.index(ex["answerKey"]),
                               split, rev))
        return out, "local allenai/openbookqa main (Apache-2.0)"
    if ds == "gpqa":
        import pandas as pd
        s = snap("Idavidrein/gpqa")
        f = f"{s}/gpqa_diamond.csv"
        d = pd.read_csv(f)
        for _, ex in d.iterrows():
            opts = [ex["Correct Answer"]] + [ex[f"Incorrect Answer {k}"] for k in (1, 2, 3)]
            out.append(_mc(ds, f"gpqa-{ex['Record ID']}", f"gpqa-{ex['Record ID']}", ex["Question"], opts, 0, "diamond",
                           os.path.basename(s)[:16]) | dict(needs_perm=True))
        return out, "local Idavidrein/gpqa diamond only (gated; main/extended not local, no new access requests)"
    if ds == "sciq":
        for split in ("test", "validation"):
            r = pq("allenai/sciq", f"data/{split}-*.parquet")
            if r is None:
                return None, "allenai/sciq not local"
            d, rev = r
            for i, ex in d.iterrows():
                opts = [ex["correct_answer"], ex["distractor1"], ex["distractor2"], ex["distractor3"]]
                nid = f"sciq-{split}-{i}"
                out.append(_mc(ds, nid, nid, ex["question"], opts, 0, split, rev) | dict(needs_perm=True))
        return out, "downloaded allenai/sciq (public, ungated, CC BY-NC 3.0); support passage not shown"
    if ds in ("gsm8k", "gsm8k_train"):
        split = "train" if ds.endswith("_train") else "test"
        d, rev = pq("openai/gsm8k", f"main/{split}-*.parquet")
        for i, ex in d.iterrows():
            out.append(_num(ds, f"gsm8k-{split}-{i}", ex["question"], ex["answer"].split("####")[-1].strip().replace(",", ""),
                            split, rev))
        return out, "local openai/gsm8k main (MIT)"
    if ds in ("svamp", "svamp_train"):
        split = "train" if ds.endswith("_train") else "test"
        d, rev = pq("ChilleD/SVAMP", f"data/{split}-*.parquet")
        for _, ex in d.iterrows():
            q = ex["Body"].strip()
            q = (q + ("" if q.endswith(".") else ".") + " " + ex["Question"].strip()).strip()
            g = float(ex["Answer"])
            out.append(_num(ds, ex["ID"], q, str(int(g)) if g == int(g) else str(g), split, rev))
        return out, "local ChilleD/SVAMP (MIT); its train split = training split -> stress only"
    if ds == "asdiv":
        r = pq("EleutherAI/asdiv", "asdiv/validation-*.parquet")
        if r is None:
            return None, "EleutherAI/asdiv not local"
        d, rev = r
        for i, ex in d.iterrows():
            a = re.sub(r"\s*\(.*\)\s*$", "", str(ex["answer"]).strip())
            if not re.fullmatch(r"-?\d+(\.\d+)?(/\d+)?", a.replace(",", "")):
                continue  # non-numeric / multi-part answers: the numeric grader cannot score them (counted in pool_raw)
            body = str(ex["body"]).strip()
            q = (body + ("" if body.endswith(".") else ".") + " " + str(ex["question"]).strip()).strip()
            out.append(_num(ds, f"asdiv-{i}", q, a.replace(",", ""), "validation", rev))
        return out, "downloaded EleutherAI/asdiv (public, ungated, CC BY-NC 4.0); numeric answers only"
    if ds == "mawps":
        for split in ("test", "validation"):
            r = pq("MU-NLPC/Calc-mawps", f"data/{split}-*.parquet")
            if r is None:
                return None, "MU-NLPC/Calc-mawps not local"
            d, rev = r
            for _, ex in d.iterrows():
                out.append(_num(ds, ex["id"], ex["question"], str(ex["result"]).strip(), split, rev))
        return out, "downloaded MU-NLPC/Calc-mawps (public, ungated, MIT)"
    if ds == "mmlupro":
        d, rev = pq("TIGER-Lab/MMLU-Pro", "data/test-*.parquet")
        for _, ex in d.iterrows():
            opts = list(ex["options"])
            out.append(_mc(ds, f"mmlupro-{ex['question_id']}", f"mmlupro-{ex['question_id']}", ex["question"], opts,
                           int(ex["answer_index"]), "test", rev) | dict(category=ex["category"]))
            assert LET[int(ex["answer_index"])] == ex["answer"]
        return out, "local TIGER-Lab/MMLU-Pro test (MIT)"
    if ds in ("csqa", "piqa"):
        return None, f"{ds}: not local (only needed if a general-MC set is short)"
    raise KeyError(ds)


def prior_qids():
    """Every gsm8k / mmlupro / gpqa qid that appears anywhere in earlier outputs (cached privately)."""
    p = f"{MAN}/prior_qids.txt"
    if not os.path.exists(p):
        cmd = ("grep -rhoE --include=*.jsonl --include=*.json '\"qid\": \"(gsm8k-test|mmlupro|gpqa)[^\"]*\"' outputs "
               "--exclude-dir=phase_n | sort -u")
        txt = subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout
        os.makedirs(MAN, exist_ok=True)
        open(p, "w").write(txt)
    return {l.strip().split('"qid": "')[1].rstrip('"') for l in open(p) if '"qid": "' in l}


def prior_texts():
    """(source, id, body) for every earlier-phase natural item."""
    old = []
    for f in sorted(glob.glob("outputs/*/manifest/*.jsonl")):
        if "/phase_n/" in f or "traces" in f or "sites" in f or "overlap" in f:
            continue
        with open(f) as fh:
            first = fh.readline()
        if '"prompt_text"' not in first or '"worlds"' in first:
            continue
        for r in load_jsonl(f):
            if "prompt_text" in r:
                body = r["prompt_text"].split("\n\n", 1)[-1].rsplit("\n\n(A)", 1)[0]
                old.append((f.split("/")[1] + ":" + str(r.get("dataset")), r["qid"], body))
    used = prior_qids()
    from data import load_questions
    for ds in ("gsm8k", "mmlupro", "gpqa"):
        for q in load_questions(ds, 12100 if ds == "mmlupro" else 10 ** 6):
            if q["qid"] in used:
                old.append(("prior_qid:" + ds, q["qid"], q["question"].rsplit("\n\n(A)", 1)[0]))
    return old, len(used)


class Dedup:
    def __init__(self, old):
        self.norm, self.sh, self.inv, self.src, self.pas = {}, [], collections.defaultdict(set), [], set()
        for d, q, x in old:
            self.add(x, f"{d}:{q}")

    def add(self, text, label, passage=None):
        n = norm(text)
        self.norm.setdefault(n, label)
        s = shingles(text)
        self.sh.append(s)
        self.src.append(label)
        for g in s:
            self.inv[g].add(len(self.sh) - 1)
        p = norm(passage if passage is not None else str(text).split("\n\n")[0])
        if len(p) >= 100:
            self.pas.add(p)

    def flag(self, text, passage=None):
        n = norm(text)
        if n in self.norm:
            return f"exact:{self.norm[n]}"
        if passage is not None and norm(passage) in self.pas:
            return "shared_passage"
        s = shingles(text)
        cnt = collections.Counter(j for g in s for j in self.inv.get(g, ()))
        for j, c in cnt.most_common(3):
            jac = c / len(s | self.sh[j])
            if jac >= .5:
                return f"near:{self.src[j]}:{jac:.2f}"
        return None


def _render(it, k):
    """-> prompt row. MC: canonical order unless the source has no order (needs_perm: gold cycled over positions in
    hash order with a seeded permutation of the distractors)."""
    if it["kind"] == "svamp":
        return dict(prompt_text=f"{INSTR_NUM}\n\n{it['stem']}", gold=it["gold"], n_options=None, perm=None)
    opts, gi = it["options"], it["gold_idx"]
    perm = None
    if it.get("needs_perm"):
        K = len(opts)
        others = [j for j in range(K) if j != gi]
        random.Random(int(h256("n_perm", it["native_id"])[:8], 16)).shuffle(others)
        tp = k % K
        perm = others[:tp] + [gi] + others[tp:]
        opts = [opts[j] for j in perm]
        gi = tp
    assert opts[gi].strip() == it["gold_text"], "option mapping"
    return dict(prompt_text=f"{INSTR_MC}\n\n{mc_body(it['stem'], opts)}", gold=LET[gi], n_options=len(opts), perm=perm)


def select(ds, dd, target, log):
    items, access = pool(ds)
    if items is None:
        return [], dict(available=False, access=access, pool=0, eligible=0, selected=0, target=target, deficit=target)
    prefs = list(dict.fromkeys(it["source_split"] for it in items))
    for it in items:
        it["hash"] = h256("phase_n", ds, it["native_id"])
    groups = collections.OrderedDict()
    for it in sorted(items, key=lambda it: (prefs.index(it["source_split"]), it["hash"])):
        groups.setdefault(it["group"], []).append(it)
    pick, flagged, by = [], 0, collections.Counter()
    eligible = 0
    for g, v in groups.items():
        why = None
        for it in v:
            why = dd.flag(it["stem"], it.get("passage")) or why
        if why:
            flagged += len(v)
            by[why.split(":")[0] + (":" + why.split(":")[1] if why.startswith(("exact", "near")) else "")] += len(v)
            log.append(dict(dataset=ds, native_ids=[it["native_id"] for it in v], overlap=why))
            continue
        eligible += len(v)
        for it in v:  # register (within-set and later-set dedup) whether or not picked: eligible items stay comparable
            dd.add(it["stem"], f"phase_n:{ds}:{it['native_id']}", it.get("passage"))
        if len(pick) + len(v) <= target:
            pick += v
    rows = []
    for k, it in enumerate(pick):
        r = _render(it, k)
        rows.append(dict(dataset=ds, qid=f"n-{ds}-{it['native_id']}", native_id=it["native_id"], group=it["group"],
                         kind=it["kind"], split="dev" if int(h256("n_nat_split", ds, it["group"])[:8], 16) % 5 == 0 else "blind",
                         order="canonical" if r["perm"] is None else "balanced_perm", source_split=it["source_split"],
                         revision=it["rev"], category=it.get("category"), **r))
        rows[-1]["sub20"] = sub20(rows[-1]["qid"])
    summ = dict(available=True, access=access, pool=len(items), flagged=flagged, flagged_by=dict(by), eligible=eligible,
                target=target, selected=len(rows), deficit=max(0, target - len(rows)),
                by_source_split=dict(collections.Counter(r["source_split"] for r in rows)),
                blind=sum(r["split"] == "blind" for r in rows), dev=sum(r["split"] == "dev" for r in rows),
                sub20=sum(r["sub20"] for r in rows),
                gold=dict(sorted(collections.Counter(r["gold"] for r in rows if r["kind"] == "mc").items())))
    return rows, summ


def natural():
    old, n_used = prior_texts()
    dd = Dedup(old)
    rows, summ, log, decisions = [], {}, [], []
    for dom, (prim, fb) in DOMAINS.items():
        full = 0
        for ds in prim:
            r, s = select(ds, dd, NAT_TARGET, log)
            s.update(domain=dom, role="primary")
            rows += r
            summ[ds] = s
            full += s["selected"] >= NAT_TARGET
        for ds in fb:
            if full >= len(prim):
                decisions.append(dict(domain=dom, fallback=ds, used=False, reason=f"{full}/{len(prim)} full sets"))
                continue
            r, s = select(ds, dd, NAT_TARGET, log)
            s.update(domain=dom, role="fallback")
            decisions.append(dict(domain=dom, fallback=ds, used=bool(r), reason=f"{full}/{len(prim)} full sets before; "
                                  + ("selected %d" % len(r) if s["available"] else s["access"])))
            rows += r
            summ[ds] = s
            full += s["selected"] >= NAT_TARGET
    stress, ssum = [], {}
    for ds in STRESS:
        r, s = select(ds, dd, NAT_TARGET, log)
        for x in r:
            x["stress"] = "training_split"
        s.update(domain=domain_of(ds), role="stress (training split, never pooled with primaries)")
        stress += r
        ssum[ds] = s
    doms = {d for d in DOMAINS if any(summ.get(ds, {}).get("selected", 0) > 0 for ds in sum(DOMAINS[d], ()))}
    nsets = sum(s["selected"] > 0 for s in summ.values())
    meta = dict(n=len(rows), sets_with_items=nsets, domains_with_items=sorted(doms), prior_items=len(old),
                prior_qids_found=n_used, fallback_decisions=decisions,
                transfer_limited=len(doms) < 3 or nsets < 4,
                full_sets=sum(s["selected"] >= NAT_TARGET for s in summ.values()))
    return rows, summ, stress, ssum, log, meta


# ---------------------------------------------------------------- ledger
def ledger():
    rows = []
    for r in panel_synth():
        rows.append(dict(id=r["qid"], kind="synthetic", dataset=r["dataset"], domain="synthetic", family=r["family"],
                         length=r["length"], group=r["group"], split=r["split"], sub20=r["sub20"], stress=False,
                         source="h_tasks.make seed %d" % r["gen_index"], prompt_sha=h256(r["worlds"]["A"]["prompt_text"])[:16],
                         cf_prompt_sha=h256(r["worlds"]["B"]["prompt_text"])[:16]))
    for stress in (False, True):
        for r in panel_natural(stress):
            rows.append(dict(id=r["qid"], kind="natural", dataset=r["dataset"], domain=domain_of(r["dataset"]),
                             group=r["group"], split=r["split"], sub20=r["sub20"], stress=stress,
                             source=f"{r['dataset']}:{r['source_split']}:{r['native_id']}",
                             prompt_sha=h256(r["prompt_text"])[:16]))
    assert len({r["id"] for r in rows}) == len(rows), "duplicate canonical ids"
    return rows


def _write(path, rows):
    if os.path.exists(path):
        raise SystemExit(f"{path} is frozen")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(path + ".tmp", path)
    return h256(open(path).read())[:16]


def _summary(update):
    os.makedirs(RESMAN, exist_ok=True)
    p = f"{RESMAN}/n_panel_summary.json"
    old = json.load(open(p)) if os.path.exists(p) else {}
    old.update(update)
    json.dump(old, open(p, "w"), indent=1)


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    import time
    now = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    if what == "synth":
        rows, s = synthetic()
        s["sha"] = _write(P_SYN, rows)
        s["frozen_at"] = now
        _summary(dict(synthetic=s))
        print(json.dumps({k: v for k, v in s.items() if k != "gold_pos"}, indent=1))
    elif what == "natural":
        rows, s, stress, ss, log, meta = natural()
        meta["sha"] = _write(P_NAT, rows)
        meta["stress_sha"] = _write(P_STRESS, stress)
        _write(f"{MAN}/n_natural_overlap.jsonl", log)
        meta["frozen_at"] = now
        _summary(dict(natural=dict(sets=s, stress=ss, **meta)))
        print(json.dumps(dict(meta=meta, sets={k: {x: v[x] for x in ("available", "pool", "eligible", "selected", "deficit")}
                                               for k, v in s.items()}, stress={k: v["selected"] for k, v in ss.items()}), indent=1))
    elif what == "ledger":
        rows = ledger()
        sha = _write(P_LEDGER, rows)
        c = collections.Counter((r["kind"], r["dataset"], r["split"], r["stress"]) for r in rows)
        _summary(dict(ledger=dict(n=len(rows), sha=sha, frozen_at=now,
                                  files={os.path.basename(p): h256(open(p).read())[:16] for p in (P_SYN, P_NAT, P_STRESS, P_LEDGER)},
                                  counts={f"{k}|{d}|{s}|{'stress' if st else 'main'}": v for (k, d, s, st), v in sorted(c.items())})))
        print(len(rows), sha)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
