"""O1 shared question ledger builder (lane B; CPU only; frozen once, before any Phase O outcome exists).

  .venv/bin/python src/o1_build.py build     -> outputs/phase_o/manifest/o1_ledger.jsonl (+ o1_pilot, exploratory, funnel)
                                                results/phase_o/manifest/o1_manifest.json, results/phase_o/o1/funnel.csv
  .venv/bin/python src/o1_build.py dry       -> same computation, written to the scratch dir given by $O1_DRY (no freeze)

Natural pools in frozen order (cross-pool dedup follows this order). Primary: gsm8k, asdiv, svamp, math500, logiqa,
reclor. Prespecified backups, used because the domain is short: arithmetic/math mawps (Calc-MAWPS), multiarith,
olympiadbench, minerva; logic arlsat, bbh_ld, logiqa2. Target 200 per pool (+8 pilot). Candidates are rejected when
  * historical: exact normalized text, shared passage (>= 100 chars) or word 8-gram Jaccard >= .5 against every
    earlier-phase natural manifest (outputs/*/manifest incl. Phase N) or an earlier-used qid (gsm8k, math500,
    olympiad, mmlupro, gpqa, aime found anywhere in outputs/); BBH logical_deduction: prior native IDs and exact text
    only (templated sentences, Phase I precedent);
  * duplicate within O1 (same tests against items of earlier pools / earlier in hash order);
  * training split (separate exploratory table only);
  * no eligible anchor (o1_arith / o1_logic rules; reason codes in the funnel).
Selection: ascending stable hash; a group's split is its hash (20% dev / 80% blind); the first 8 dev-hashed eligible
items of each stratum become the pilot (excluded from every analysis). A short pool keeps its deficit.
Synthetic: o1_synth (4 families x 4 lengths x 75 + 8 pilot per cell).
"""
import collections
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import o1_arith as A  # noqa: E402
import o1_logic as LG  # noqa: E402
from o1_common import (HF, INSTR_MC, INSTR_NUM, LET, MAN, NAT_TARGET, NPILOT, P_EXPL, P_FUNNEL, P_LEDGER, P_MANIFEST,  # noqa: E402
                       P_PILOT, P_REVIEW, RES1, SCHEMA_VERSION, SYN_PER_CELL, h256, item_hash, o2_block, split_of, subsets,
                       write_frozen)

PRIMARY = ("gsm8k", "asdiv", "svamp", "math500", "logiqa", "reclor")
BACKUP = {"arithmetic": ("mawps", "multiarith", "olympiadbench", "minerva"), "logic": ("arlsat", "bbh_ld", "logiqa2")}
DOMAIN = dict(gsm8k="arithmetic", asdiv="arithmetic", svamp="arithmetic", math500="arithmetic", mawps="arithmetic",
              multiarith="arithmetic", olympiadbench="arithmetic", minerva="arithmetic", logiqa="logic", reclor="logic",
              arlsat="logic", bbh_ld="logic", logiqa2="logic")
NO_FORMAL = "no_solver_formalization (natural-language argument; an anchor would require guessing missing reasoning)"
EXPL_TARGET = 200


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(s).lower())).strip()


def _snap(repo):
    s = sorted(glob.glob(f"{HF}/datasets--{repo.replace('/', '--')}/snapshots/*"))
    return s[-1] if s else None


def _pq(repo, pattern):
    import pandas as pd
    for s in sorted(glob.glob(f"{HF}/datasets--{repo.replace('/', '--')}/snapshots/*")):
        f = sorted(glob.glob(f"{s}/{pattern}"))
        if f:
            return pd.read_parquet(f[0]), os.path.basename(s)[:16]
    return None, None


def _cand(ds, nid, question, split, rev, gold, kind="num", options=None, gold_idx=None, raw=None, passage=None, group=None):
    return dict(dataset=ds, native_id=nid, question=str(question).strip(), source_split=split, revision=rev, gold=str(gold),
                kind=kind, options=options, gold_idx=gold_idx, raw=raw or {}, passage=passage,
                group=group or ("grp-" + h256(norm(passage if passage else question))[:12]),
                training=split == "train")


def join_bq(body, question):
    """body + question; a body ending in ',' continues the sentence (no '.' inserted)."""
    b, q = body.strip(), question.strip()
    if b.endswith(","):
        return f"{b} {q[0].lower() + q[1:] if q[:2] != 'I ' else q}"
    return (b + ("" if b.endswith((".", "?", "!")) else ".") + " " + q).strip()


def pool(ds):
    """-> (candidates, access note). Candidates include training splits (flagged training=True)."""
    out = []
    if ds == "gsm8k":
        for split in ("test", "train"):
            d, rev = _pq("openai/gsm8k", f"main/{split}-*.parquet")
            for i, ex in d.iterrows():
                out.append(_cand(ds, f"gsm8k-{split}-{i}", ex["question"], split, rev,
                                 ex["answer"].split("####")[-1].strip().replace(",", ""), raw=dict(solution=ex["answer"])))
        return out, "local openai/gsm8k main (MIT)"
    if ds == "asdiv":
        d, rev = _pq("EleutherAI/asdiv", "asdiv/validation-*.parquet")
        for i, ex in d.iterrows():
            a = re.sub(r"\s*\(.*\)\s*$", "", str(ex["answer"]).strip()).replace(",", "")
            q = join_bq(str(ex["body"]), str(ex["question"]))
            out.append(_cand(ds, f"asdiv-{i}", q, "validation", rev, a, raw=dict(formula=ex["formula"])))
        return out, "local EleutherAI/asdiv (full ASDiv, CC BY-NC 4.0)"
    if ds == "svamp":
        for split in ("test", "train"):
            d, rev = _pq("ChilleD/SVAMP", f"data/{split}-*.parquet")
            for _, ex in d.iterrows():
                q = join_bq(ex["Body"], ex["Question"])
                g = float(ex["Answer"])
                out.append(_cand(ds, ex["ID"], q, split, rev, str(int(g)) if g == int(g) else str(g),
                                 raw=dict(equation=ex["Equation"])))
        return out, "local ChilleD/SVAMP (MIT); its train split is treated as a training split (Phase N convention)"
    if ds == "mawps":
        for split in ("test", "validation", "train"):
            d, rev = _pq("MU-NLPC/Calc-mawps", f"data/{split}-*.parquet")
            for _, ex in d.iterrows():
                out.append(_cand(ds, ex["id"], ex["question"], split, rev, str(ex["result"]).strip(),
                                 raw=dict(expression=ex["expression"], chain=ex["chain"])))
        return out, "local MU-NLPC/Calc-mawps (MIT)"
    if ds == "math500":
        s = _snap("HuggingFaceH4/MATH-500")
        for l in open(f"{s}/test.jsonl"):
            ex = json.loads(l)
            out.append(_cand(ds, f"math500-{ex['unique_id']}", ex["problem"], "test", os.path.basename(s)[:16], ex["answer"],
                             kind="math"))
        return out, "local HuggingFaceH4/MATH-500 (MIT)"
    if ds == "olympiadbench":
        d, rev = _pq("Hothan/OlympiadBench", "OlympiadBench/OE_TO_maths_en_COMP/*.parquet")
        if d is None:
            return None, "not local"
        for _, ex in d.iterrows():
            out.append(_cand(ds, f"olympiad-{ex['id']}", ex["question"], "test", rev, ", ".join(ex["final_answer"]), kind="math"))
        return out, "local Hothan/OlympiadBench OE_TO_maths_en_COMP"
    if ds == "minerva":
        s = _snap("math-ai/minervamath")
        for i, l in enumerate(open(f"{s}/test.jsonl")):
            ex = json.loads(l)
            out.append(_cand(ds, f"minerva-test-{i}", ex["question"], "test", os.path.basename(s)[:16], ex["answer"], kind="math"))
        return out, "local math-ai/minervamath (no reference solutions in this release)"
    if ds == "multiarith":
        return None, "not local (no download: MAWPS/Calc-MAWPS already covers the family; public copies lack equations)"
    if ds == "bbh_ld":
        s = _snap("lukaemon/bbh")
        import pandas as pd
        for n in ("three", "five", "seven"):
            d = pd.read_parquet(f"{s}/logical_deduction_{n}_objects/test-00000-of-00001.parquet")
            for i, ex in d.iterrows():
                stem, opt = ex["input"].split("\nOptions:\n")
                opts = [re.sub(r"^\([A-Z]\)\s*", "", o).strip() for o in opt.strip().split("\n")]
                gl = ex["target"].strip("()")
                out.append(_cand(ds, f"bbh-ld-{n}-{i}", stem.strip(), "test", os.path.basename(s)[:16], gl, kind="mc",
                                 options=opts, gold_idx=LET.index(gl), raw=dict(input=ex["input"], task=n),
                                 group=f"bbh-ld-{n}-{i}"))
        return out, "local lukaemon/bbh logical_deduction_{three,five,seven}_objects (MIT)"
    # natural-language logic pools: loaded for the funnel only (no deterministic formalization)
    import n_panel as NP
    nmap = {"logiqa": "logiqa1", "reclor": "reclor", "arlsat": "arlsat", "logiqa2": "logiqa2"}
    items, acc = NP.pool(nmap[ds])
    if items is None:
        return None, acc
    for it in items:
        out.append(_cand(ds, it["native_id"], it["stem"], it["source_split"], it["rev"], LET[it["gold_idx"]], kind="mc",
                         options=it["options"], gold_idx=it["gold_idx"], passage=it.get("passage"),
                         group=it["group"]))
    if ds == "reclor":
        tr, _ = NP.pool("reclor_train")
        for it in tr:
            out.append(_cand(ds, it["native_id"], it["stem"], "train", it["rev"], LET[it["gold_idx"]], kind="mc",
                             options=it["options"], gold_idx=it["gold_idx"], passage=it.get("passage"), group=it["group"]))
    return out, acc


# ---------------------------------------------------------------- history
def prior_corpus():
    """(texts [(label, id, body)], prior qids, prior bbh_ld native ids)."""
    import n_panel as NP
    old, _ = NP.prior_texts()  # G-M manifests + earlier-used gsm8k/mmlupro/gpqa qids (Phase N helper, unchanged)
    for f in ("outputs/phase_n/manifest/n_natural.jsonl", "outputs/phase_n/manifest/n_natural_stress.jsonl"):
        for l in open(f):
            r = json.loads(l)
            body = r["prompt_text"].split("\n\n", 1)[-1].rsplit("\n\n(A)", 1)[0]
            old.append(("phase_n:" + r["dataset"], r["qid"], body))
    qf = f"{MAN}/o1_prior_qids.txt"
    if not os.path.exists(qf):
        import subprocess
        cmd = ("grep -rhoE --include=*.jsonl --include=*.json '\"qid\": \"(gsm8k-|mmlupro|gpqa|math500|olympiad|minerva|svamp|"
               "asdiv|mawps|aime)[^\"]*\"' outputs --exclude-dir=phase_o | sort -u")
        open(qf, "w").write(subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout)
    qids = {l.strip().split('"qid": "')[1].rstrip('"') for l in open(qf) if '"qid": "' in l}
    ld = set()
    for f in glob.glob("outputs/*/manifest/*.jsonl"):
        if "/phase_o/" in f or "overlap" in os.path.basename(f):
            continue  # *_overlap.jsonl are exclusion logs of candidates that were never used
        for l in open(f):
            if '"bbh_ld"' not in l:
                continue
            r = json.loads(l)
            if r.get("dataset") == "bbh_ld":
                ld.add(r.get("native_id"))
                ld.add(r.get("group"))
                ld.add(re.sub(r"^[a-z0-9]+-(?=bbh-ld-)", "", str(r.get("qid"))))
                ld.add(norm(r.get("prompt_text", "").split("\n\n", 1)[-1].rsplit("\n\n(A)", 1)[0]))
    return old, qids, ld


def mnorm(s):
    """normalized text with every number (digits or number words) masked: catches number-changed variants."""
    t = norm(s)
    return re.sub(r"\b(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
                  r"sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)\b", "#", t)


class Dedup:
    """exact normalized text, number-masked exact text (variant), shared passage, and word 8-gram Jaccard >= .5 on the
    number-masked text (inverted index)."""

    def __init__(self):
        self.norm, self.mn, self.sh, self.inv, self.src, self.pas = {}, {}, [], collections.defaultdict(set), [], {}

    @staticmethod
    def shingles(s, n=8):
        w = mnorm(s).split()
        return {tuple(w[i:i + n]) for i in range(max(1, len(w) - n + 1))}

    def add(self, text, label, passage=None):
        self.norm.setdefault(norm(text), label)
        self.mn.setdefault(mnorm(text), label)
        s = self.shingles(text)
        self.sh.append(s)
        self.src.append(label)
        for g in s:
            self.inv[g].add(len(self.sh) - 1)
        p = norm(passage if passage is not None else str(text).split("\n\n")[0])
        if len(p) >= 100:
            self.pas.setdefault(p, label)

    def flag(self, text, passage=None, near=True):
        n = norm(text)
        if n in self.norm:
            return f"exact|{self.norm[n]}"
        if mnorm(text) in self.mn:
            return f"variant|{self.mn[mnorm(text)]}"
        p = norm(passage) if passage else None
        if p and p in self.pas:
            return f"shared_passage|{self.pas[p]}"
        if not near:
            return None
        s = self.shingles(text)
        cnt = collections.Counter(j for g in s for j in self.inv.get(g, ()))
        for j, c in cnt.most_common(3):
            jac = c / len(s | self.sh[j])
            if jac >= .5:
                return f"near|{self.src[j]}|{jac:.2f}"
        return None


# ---------------------------------------------------------------- anchors per source
def anchor_of(c):
    """-> (anchor, notes, checks, extra, reason)."""
    ds, q = c["dataset"], c["question"]
    seed = int(h256("o1_irr", ds, c["native_id"])[:8], 16)
    try:
        gold = A.frac(c["gold"]) if c["kind"] == "num" else None
    except (ValueError, ZeroDivisionError):
        return None, None, None, None, "nonnumeric_gold"
    if ds == "gsm8k":
        a, n, ch, why = A.gsm8k_anchor(q, c["raw"]["solution"], gold, seed)
        return a, n, ch, None, why
    if ds in ("svamp", "mawps"):
        try:
            root = A.parse_expr(c["raw"]["equation" if ds == "svamp" else "expression"])
        except (ValueError, ZeroDivisionError):
            return None, None, None, None, "unparsable_equation"
        if root.leaf():
            return None, None, None, None, "trivial_equation"
        if not A._close(root.val, c["gold"]):
            return None, None, None, None, "gold_mismatch"
        a, n, ch, why = A.build_anchor(q, A.tree_steps(root, q), root.val, f"{ds} reference equation post-order", seed,
                                       "np_heuristic")
        return a, n, ch, None, why
    if ds == "asdiv":
        try:
            st = A.asdiv_steps(c["raw"]["formula"], q, c["gold"])
        except (ValueError, ZeroDivisionError) as e:
            return None, None, None, None, f"formula:{e}"
        a, n, ch, why = A.build_anchor(q, st, st[-1]["value"], "asdiv reference formula post-order", seed, "np_heuristic")
        if a and "formula" in a["unit_source"]:
            pass
        return a, n, ch, None, why
    if ds == "bbh_ld":
        return LG.ld_anchor(c["raw"]["input"], c["gold"])
    if ds in ("math500", "olympiadbench"):
        return None, None, None, None, "no_executable_derivation (LaTeX reference solution; no deterministic step parser)"
    if ds == "minerva":
        return None, None, None, None, "no_reference_solution"
    return None, None, None, None, NO_FORMAL


def _simple_reason(r):
    r = r or "ok"
    if r.startswith("no_valid_step:"):
        parts = r.split(":", 1)[1].split(",")
        return "no_valid_step:" + next((p for p in parts if p != "final_step"), "final_step")
    return r.split(" (")[0]


def render(c, a, notes, checks, split, exploratory, extra=None):
    iid = f"o1-{c['dataset']}-{c['native_id']}"
    if c["kind"] == "mc":
        opts = c["options"]
        prompt = f"{INSTR_MC}\n\n{c['question']}\n\n" + "\n".join(f"({LET[j]}) {o}" for j, o in enumerate(opts))
        grader = dict(type="mc", letter=c["gold"], n_options=len(opts), text=opts[c["gold_idx"]])
        ans_text = opts[c["gold_idx"]]
    else:
        prompt = f"{INSTR_NUM}\n\n{c['question']}"
        grader = dict(type="numeric", value=float(A.frac(c["gold"])), rel_tol=1e-4)
        ans_text = c["gold"]
    row = dict(schema_version=SCHEMA_VERSION, id=iid, hash=item_hash(iid), kind="natural", dataset=c["dataset"],
               domain=DOMAIN[c["dataset"]], stratum=c["dataset"], group=c["group"], split=split,
               source=f"{c['dataset']}:{c['source_split']}:{c['native_id']}", source_split=c["source_split"],
               revision=c["revision"], exploratory=exploratory, question=c["question"], options=c["options"],
               prompt_text=prompt, answer=c["gold"], answer_text=ans_text, grader=grader, anchor=a,
               notes=notes, note_checks=checks, o2=o2_block(a["derivation"], a["cue"], a["statement"], a["downstream"]),
               native_id=c["native_id"], **subsets(iid))
    if extra:
        row["solver"] = extra
    return row


# ---------------------------------------------------------------- build
def natural(log, audit):
    old, qids, ld_prior = prior_corpus()
    hist = Dedup()
    for d, q, x in old:
        hist.add(x, f"{d}:{q}")
    seen = Dedup()
    primary, expl, summ = [], [], collections.OrderedDict()
    order = list(PRIMARY) + [b for dom in ("arithmetic", "logic") for b in BACKUP[dom]]
    for ds in order:
        role = "primary" if ds in PRIMARY else "backup"
        cands, access = pool(ds)
        s = dict(dataset=ds, domain=DOMAIN[ds], role=role, access=access, available=cands is not None, pool=0, pool_eval=0,
                 training_split=0, historical=0, duplicate_o1=0, anchor_ineligible=0, eligible=0, pilot=0, selected=0,
                 dev=0, blind=0, target=NAT_TARGET, deficit=NAT_TARGET, reasons=collections.Counter(),
                 exploratory_historical=0, exploratory_training=0)
        summ[ds] = s
        if cands is None:
            continue
        for c in cands:
            c["hash"] = item_hash(f"o1-{ds}-{c['native_id']}")
        cands.sort(key=lambda c: c["hash"])
        s["pool"] = len(cands)
        s["pool_eval"] = sum(not c["training"] for c in cands)
        elig, ex_hist, ex_train = [], [], []
        groups_bad = set()
        status = {}
        for c in cands:
            if ds == "bbh_ld":
                fl = ("prior_id|" + c["native_id"]) if (c["native_id"] in ld_prior or norm(c["question"]) in ld_prior) else None
                fo = seen.flag(c["question"], near=False)
            else:
                fl = ("prior_qid|" + c["native_id"]) if c["native_id"] in qids else hist.flag(c["question"], c["passage"])
                fo = seen.flag(c["question"], c["passage"])
            if fo:
                status[c["native_id"]] = ("duplicate_o1", fo)
                groups_bad.add(c["group"])
            elif fl:
                status[c["native_id"]] = ("historical", fl)
                groups_bad.add(c["group"])
            elif c["training"]:
                status[c["native_id"]] = ("training_split", None)
            else:
                status[c["native_id"]] = ("fresh", None)
        for c in cands:  # register every candidate of this pool for later pools / later items (conservative)
            if status[c["native_id"]][0] != "duplicate_o1":
                seen.add(c["question"], f"o1:{ds}:{c['native_id']}", c["passage"])
        for c in cands:
            st, why = status[c["native_id"]]
            if st == "fresh" and c["group"] in groups_bad:
                st, why = "historical", "group_member_flagged"
            rec = dict(dataset=ds, native_id=c["native_id"], source_split=c["source_split"], status=st, overlap=why)
            if st == "duplicate_o1":
                s["duplicate_o1"] += 1
                log.append(rec)
                continue
            a, n, ch, extra, reason = anchor_of(c)
            rec["anchor"] = "ok" if a else _simple_reason(reason)
            if st == "training_split":
                s["training_split"] += 1
                if a:
                    ex_train.append((c, a, n, ch, extra))
            elif st == "historical":
                s["historical"] += 1
                if a:
                    ex_hist.append((c, a, n, ch, extra))
            else:
                if a:
                    elig.append((c, a, n, ch, extra))
                else:
                    s["anchor_ineligible"] += 1
                    s["reasons"][_simple_reason(reason)] += 1
            log.append(rec)
        # independent second path (o1_audit.verify): unsupported / leaking anchors are excluded before selection
        import o1_audit as AU
        kept = []
        for c, a, n, ch, extra in elig:
            row = render(c, a, n, ch, split_of(c["group"]), None, extra)
            lab, why = AU.verify(row, c["raw"])
            rec = dict(id=row["id"], dataset=ds, split=row["split"], label=lab, reason=why, row=row, in_ledger=False)
            audit.append(rec)
            c["_audit"] = dict(label=lab, reason=why, verifier2=("o1_logic.ld_verify2" if ds == "bbh_ld" else
                                                                "o1_audit.arith_verify (python ast over the raw reference)"))
            if lab in ("unsupported", "leaking"):
                s["anchor_ineligible"] += 1
                s["reasons"]["verifier2_" + lab] += 1
                continue
            kept.append((c, a, n, ch, extra, rec))
        elig = kept
        s["eligible"] = len(elig)
        # selection in hash order; pilot = first NPILOT dev-hashed
        npil = 0
        for c, a, n, ch, extra, rec in elig:
            sp = split_of(c["group"])
            if sp == "dev" and npil < NPILOT:
                sp = "pilot"
                npil += 1
            elif s["selected"] >= NAT_TARGET:
                continue
            else:
                s["selected"] += 1
                s[sp] += 1
            row = render(c, a, n, ch, sp, None, extra)
            row["audit"] = c["_audit"]
            rec["in_ledger"] = True
            rec["split"] = sp
            primary.append(row)
            log_sel = next(r for r in reversed(log) if r["native_id"] == c["native_id"] and r["dataset"] == ds)
            log_sel["selected"] = sp
        s["pilot"] = npil
        s["deficit"] = max(0, NAT_TARGET - s["selected"])
        for lst, tag in ((ex_hist, "historical"), (ex_train, "training_split")):
            for c, a, n, ch, extra in lst[:EXPL_TARGET]:
                expl.append(render(c, a, n, ch, split_of(c["group"]), tag, extra))
            s["exploratory_" + ("historical" if tag == "historical" else "training")] = min(len(lst), EXPL_TARGET)
        s["reasons"] = dict(s["reasons"].most_common())
    return primary, expl, summ, len(old), len(qids)


def synthetic():
    import n_panel as NP
    import o1_synth as S
    probs, trajs = NP._synth_exclusions()
    import h_tasks as H
    for l in open("outputs/phase_n/manifest/n_synth.jsonl"):
        r = json.loads(l)
        for w in ("A", "B"):
            probs.add(H.norm_problem(r["worlds"][w]["prompt_text"]))
        import random
        g = H.GEN[r["family"]](random.Random(r["gen_seed"]), r["length"])
        if g:
            inst, W = g
            if r["family"] == "swap":
                inst["objs"] = W["A"]["start"]
            trajs.add(H.traj(r["family"], W["A"], inst))
            trajs.add(H.traj(r["family"], W["B"], inst))
    rows, rej = S.build(probs, trajs, SYN_PER_CELL, NPILOT, split_of, subsets, item_hash)
    for r in rows:
        r["schema_version"] = SCHEMA_VERSION
    return rows, rej


def assign_ranks(rows):
    by = collections.defaultdict(list)
    for r in rows:
        by[(r["stratum"], r["split"])].append(r)
    for v in by.values():
        v.sort(key=lambda r: r["hash"])
        for i, r in enumerate(v):
            r["rank"] = i


def manifest(rows, expl, summ, syn_rej, meta):
    def ids(rs):
        return [dict(id=r["id"], hash=r["hash"], split=r["split"], stratum=r["stratum"], rank=r["rank"], group_hash=h256(r["group"])[:12],
                     sub10=r["sub10"], sub20=r["sub20"], sub25=r["sub25"], prompt_sha=h256(r["prompt_text"])[:16],
                     anchor_sha=h256(json.dumps(r["anchor"], sort_keys=True))[:16],
                     notes_sha=h256(json.dumps({k: v for k, v in r["notes"].items() if k != "len_chars"}, sort_keys=True))[:16])
                for r in sorted(rs, key=lambda r: (r["kind"], r["stratum"], r["split"], r["rank"]))]
    c = collections.Counter((r["kind"], r["domain"], r["dataset"], r["split"]) for r in rows)
    return dict(schema_version=SCHEMA_VERSION, frozen_at=meta["frozen_at"], ledger_sha=meta["ledger_sha"],
                exploratory_sha=meta["expl_sha"], pilot_sha=meta["pilot_sha"], code_sha=meta["code_sha"],
                n=len(rows), counts={"|".join(k): v for k, v in sorted(c.items())},
                natural_summary={k: {x: v[x] for x in v if x != "access"} | dict(access=v["access"]) for k, v in summ.items()},
                synthetic_rejections=syn_rej, prior_items=meta["prior_items"], prior_qids=meta["prior_qids"],
                transfer_limited=meta["transfer_limited"], transfer_datasets=meta["transfer_datasets"],
                transfer_domains=meta["transfer_domains"], items=ids(rows),
                exploratory_counts={"|".join(k): v for k, v in sorted(collections.Counter((r["dataset"], r["exploratory"], r["split"]) for r in expl).items())},
                exploratory_items=[dict(id=r["id"], hash=r["hash"], exploratory=r["exploratory"], split=r["split"]) for r in expl])


def code_sha():
    fs = ["src/o1_common.py", "src/o1_arith.py", "src/o1_logic.py", "src/o1_synth.py", "src/o1_build.py", "src/h_tasks.py",
          "src/g2_tasks.py", "src/n_panel_verify.py", "src/n_panel.py"]
    return h256(*[open(f).read() for f in fs])[:16]


def funnel_csv(summ, path):
    import csv
    cols = ["dataset", "domain", "role", "available", "pool", "pool_eval", "training_split", "historical", "duplicate_o1",
            "anchor_ineligible", "eligible", "pilot", "selected", "dev", "blind", "target", "deficit",
            "exploratory_historical", "exploratory_training", "top_ineligible_reasons", "access"]
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for s in summ.values():
            s2 = dict(s, top_ineligible_reasons="; ".join(f"{k}={v}" for k, v in list(s["reasons"].items())[:6]))
            w.writerow([s2.get(c) for c in cols])


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what not in ("build", "dry"):
        raise SystemExit(__doc__)
    t0 = time.time()
    log = []
    audit = []
    nat, expl, summ, n_old, n_q = natural(log, audit)
    print(f"natural done {time.time() - t0:.0f}s", flush=True)
    syn, syn_rej = synthetic()
    print(f"synthetic done {time.time() - t0:.0f}s", flush=True)
    rows = nat + syn
    assign_ranks(rows)
    assign_ranks(expl)
    ids = [r["id"] for r in rows + expl]
    assert len(ids) == len(set(ids)), "duplicate ids"
    gsplit = collections.defaultdict(set)
    for r in rows:
        gsplit[r["group"]].add("dev" if r["split"] == "pilot" else r["split"])
    assert all(len(v) == 1 for v in gsplit.values()), "group straddles splits"
    rows.sort(key=lambda r: (r["kind"], r["stratum"], r["hash"]))
    expl.sort(key=lambda r: (r["stratum"], r["hash"]))
    nb = collections.Counter(r["dataset"] for r in nat if r["split"] == "blind")
    dsets = {d for d, v in nb.items() if v >= 10}  # a dataset counts once it fills the smallest frozen block (10)
    doms = {DOMAIN[d] for d in dsets}
    dry = what == "dry"
    base = os.environ.get("O1_DRY", "/tmp/o1_dry") if dry else None
    P = (lambda p: f"{base}/{os.path.basename(p)}") if dry else (lambda p: p)
    if dry:
        os.makedirs(base, exist_ok=True)
    meta = dict(frozen_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"), prior_items=n_old, prior_qids=n_q, code_sha=code_sha(),
                transfer_limited=len(doms) < 2 or len(dsets) < 4, transfer_datasets=sorted(dsets), transfer_domains=sorted(doms))
    meta["ledger_sha"] = write_frozen(P(P_LEDGER), rows, force=dry)
    meta["pilot_sha"] = write_frozen(P(P_PILOT), [r for r in rows if r["split"] == "pilot"], force=dry)
    meta["expl_sha"] = write_frozen(P(P_EXPL), expl, force=dry)
    write_frozen(P(P_FUNNEL), log, force=dry)
    man = manifest(rows, expl, summ, syn_rej, meta)
    os.makedirs(os.path.dirname(P(P_MANIFEST)), exist_ok=True)
    os.makedirs(P(RES1) if dry else RES1, exist_ok=True)
    json.dump(man, open(P(P_MANIFEST), "w"), indent=1)
    funnel_csv(summ, (f"{base}/funnel.csv" if dry else f"{RES1}/funnel.csv"))
    import o1_audit as AU
    aud = AU.write_reports(audit, f"{base}/audit" if dry else RES1, P(P_REVIEW))
    print(json.dumps(aud))
    c = collections.Counter((r["kind"], r["split"]) for r in rows)
    print(json.dumps(dict(counts={"|".join(k): v for k, v in sorted(c.items())}, transfer_limited=meta["transfer_limited"],
                          natural={k: (v["selected"], v["pilot"], v["deficit"]) for k, v in summ.items()},
                          exploratory=len(expl), ledger_sha=meta["ledger_sha"]), indent=1))


if __name__ == "__main__":
    main()
