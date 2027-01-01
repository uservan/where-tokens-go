"""Phase R cohorts (lane RA): read-only loaders over reusable keyed outputs. Nothing here runs a model.

A cohort = (name, model, kind) with
  units  {unit: meta}    unit = problem (bootstrap unit; cluster = passage / base group; stratum = family x length for
                         synthetic, dataset for natural), meta carries split / family / length / dataset / domain / steps
  data   {depth: {unit: {rep: rec}}}  replicates = worlds (pre-mention scoring, averaged within problem) or seeds
                         (free generation; same-seed pairing primary, all cross-seed pairings as sensitivity)

Pre-mention cohorts (deterministic teacher-forced scoring on the identical O1 pre-mention prefix):
  pre_q1   Phase Q1 rows (outputs/phase_q/q1/q1_{m}_d{P}*.jsonl): m, lc, lf, query entropy, top-256 list, prefix hash,
           mention recall / next margins. Only gated native depths (q1_stats.usable_depths).
  pre_o2   Phase O lane C O2 rows (outputs/phase_o/c/o2_{m}_d{P}.jsonl): recs[cut=pre, probe=direct] lp[0]-lp[1].
Free-generation cohorts (sampled, T>0: a flip between depths is never a deterministic correction):
  gen_h2     Phase H synthetic natural arm, all 4800 bases x seeds 8101/8102 (TML 1/3/5, Dory 1/2/4)
  gen_i7syn  Phase I I7 synthetic 300 bases x seeds 8101/8102 (TML 1-5 incl. h2mid, Dory 1/2/4)
  gen_i7mc   Phase I I7 natural MC 300 qids x seeds 9101/9102, arm none (TML 1-5, Dory 1/2/4)
  gen_ouro_nat / gen_ouro_syn  Phase I Ouro 300 natural / 400 synthetic, seed 9101 only (depths 1-4)
Graded outcomes are cached privately under outputs/phase_r/cache (keyed by source key; rebuilt when a source grows).
"""
import collections
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r_common import CACHE, DEPTHS, dedup, dev_split, load_jsonl  # noqa: E402

PI_GEN = "outputs/phase_i/gen"
PH_GEN = "outputs/phase_h/gen"
O1_LEDGER = "outputs/phase_o/manifest/o1_ledger.jsonl"
O1_SHA = "f9093b4250e423cf"

GEN_COHORTS = {
    "gen_h2": dict(kind="synthetic", models={"tml": (1, 3, 5), "dory": (1, 2, 4)}, seeds=(8101, 8102)),
    "gen_i7syn": dict(kind="synthetic", models={"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4)}, seeds=(8101, 8102)),
    "gen_i7mc": dict(kind="natural", models={"tml": (1, 2, 3, 4, 5), "dory": (1, 2, 4)}, seeds=(9101, 9102)),
    "gen_ouro_nat": dict(kind="natural", models={"ouro": (1, 2, 3, 4)}, seeds=(9101,)),
    "gen_ouro_syn": dict(kind="synthetic", models={"ouro": (1, 2, 3, 4)}, seeds=(9101,)),
    # added after the freeze (deviation): the same 400 items with lane RA's seed-9102 rows (outputs/phase_r/gen), used for
    # the Ouro same-depth cross-seed sampling baseline; empty until those lanes run
    "gen_ouro_syn2": dict(kind="synthetic", models={"ouro": (1, 2, 3, 4)}, seeds=(9101, 9102)),
    "gen_ouro_nat2": dict(kind="natural", models={"ouro": (1, 2, 3, 4)}, seeds=(9101, 9102)),
}
PRE_COHORTS = ("pre_q1", "pre_o2")


class Cohort:
    def __init__(self, name, model, kind, depths, rep_kind, units, data, info=None):
        self.name, self.model, self.kind, self.depths, self.rep_kind = name, model, kind, tuple(depths), rep_kind
        self.units, self.data, self.info = units, data, dict(info or {})

    def common(self, depths=None, split=None):
        """units observed at every depth in `depths` (common IDs over depths) with identical replicate sets."""
        ds = depths or self.depths
        out = []
        for u, meta in self.units.items():
            if split and meta.get("split") != split:
                continue
            reps = [set(self.data.get(P, {}).get(u, {})) for P in ds]
            need = set(self.info.get("seeds", ())) if self.rep_kind == "seed" else set()
            if all(reps) and all(r == reps[0] for r in reps) and need <= reps[0]:
                out.append(u)
        return sorted(out)

    def label(self):
        return dict(cohort=self.name, model=self.model, kind=self.kind)


# ------------------------------------------------------------------ free generation
def gen_category(model, row, kind, gold, n_options):
    """-> (category, correct, pred) with category in correct / wrong / parse_fail / capped."""
    from g_grade import extract, grade, mc_pick
    out = row.get("out") or ""
    pred = extract(model, out)
    if kind == "mc":
        pick = mc_pick(pred, n_options or 10) if pred is not None else None
        ok = pick is not None and pick == gold
        norm = pick
    else:
        ok = bool(grade(kind, pred, gold, n_options or 10)) if pred is not None else False
        norm = None if pred is None else pred.strip()[:64]
    if ok:
        return "correct", 1, norm
    if row.get("finish") == "length":
        return "capped", 0, norm
    if norm is None:
        return "parse_fail", 0, None
    return "wrong", 0, norm


def _cached(src_paths, tag, build):
    """private cache of graded rows; rebuilt when any source file changed size."""
    os.makedirs(CACHE, exist_ok=True)
    sig = {p: os.path.getsize(p) for p in src_paths if os.path.exists(p)}
    cp, sp = f"{CACHE}/{tag}.jsonl", f"{CACHE}/{tag}.sig.json"
    if os.path.exists(cp) and os.path.exists(sp) and json.load(open(sp)) == sig:
        return load_jsonl(cp)
    rows = build()
    with open(cp + ".tmp", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    os.replace(cp + ".tmp", cp)
    json.dump(sig, open(sp, "w"))
    return rows


def _h2_rows(m, P, bases, seeds):
    paths = [f"{PH_GEN}/h2_{m}_p{P}.jsonl", f"{PI_GEN}/h2mid/h2_{m}_p{P}.jsonl"]

    def build():
        out = []
        raw = []
        for p in paths:
            raw += load_jsonl(p)
        raw, dup = dedup(raw)
        for r in raw:
            if r.get("arm", "natural") != "natural" or r["seed"] not in seeds:
                continue
            cat, y, pred = gen_category(m, r, "mc", r["gold"], 4)
            out.append(dict(key=r["key"], unit=r["base"], seed=r["seed"], cat=cat, y=y, pred=pred, n_gen=r["n_gen"],
                            t_sec=r.get("t_sec"), family=r.get("family"), length=r.get("length"), split=r.get("split")))
        return out
    rows = _cached(paths, f"gen_h2_{m}_p{P}", build)
    return [r for r in rows if bases is None or r["unit"] in bases]


def _i7mc_rows(m, P, Q, seeds):
    path = f"{PI_GEN}/mc8192_{m}_p{P}.jsonl"

    def build():
        out = []
        raw, dup = dedup(load_jsonl(path))
        for r in raw:
            if r.get("arm") != "none":
                continue
            cat, y, pred = gen_category(m, r, "mc", r["gold"], r.get("n_options") or 4)
            out.append(dict(key=r["key"], unit=r["qid"], seed=r["seed"], cat=cat, y=y, pred=pred, n_gen=r["n_gen"],
                            t_sec=r.get("t_sec"), dataset=r["dataset"], group=r.get("group")))
        return out
    rows = _cached([path], f"gen_i7mc_{m}_p{P}", build)
    return [r for r in rows if r["unit"] in Q and r["seed"] in seeds]


def _ouro_rows(which, P, extra=False):
    path = f"{PI_GEN}/ouro_{which}_p{P}.jsonl"
    import glob
    paths = [path] + ([f"outputs/phase_r/gen/ouro_{which}_p{P}.jsonl"] + sorted(glob.glob(f"outputs/phase_r/gen/s*/ouro_{which}_p{P}.jsonl"))
                      if extra else [])

    def build():
        out = []
        raw, dup = dedup([r for p in paths for r in load_jsonl(p)])
        for r in raw:
            cat, y, pred = gen_category("ouro", r, r.get("kind") or "mc", r["gold"], r.get("n_options"))
            out.append(dict(key=r["key"], unit=r["qid"], seed=r["seed"], cat=cat, y=y, pred=pred, n_gen=r["n_gen"],
                            t_sec=r.get("t_sec"), dataset=r["dataset"], family=r.get("family"), length=r.get("length"),
                            split=r.get("split")))
        return out
    return _cached(paths, f"gen_ouro_{which}_p{P}" + ("_r" if extra else ""), build)


def _h2_meta():
    return {r["base"]: r for r in load_jsonl("outputs/phase_h/manifest/h2_instances.jsonl")}


def load_gen(name, model):
    spec = GEN_COHORTS[name]
    depths, seeds = spec["models"][model], spec["seeds"]
    units, data = {}, {}
    if name in ("gen_h2", "gen_i7syn"):
        man = _h2_meta()
        bases = None
        if name == "gen_i7syn":
            bases = set(json.load(open("outputs/phase_i/manifest/subsets.json"))["i7_syn"])
        for P in depths:
            for r in _h2_rows(model, P, bases, seeds):
                b = r["unit"]
                mm = man.get(b, {})
                units[b] = dict(stratum=f"{mm.get('family', r['family'])}_{mm.get('length', r['length'])}", cluster=b,
                                split=mm.get("split", r.get("split")), family=mm.get("family", r["family"]),
                                length=mm.get("length", r["length"]), dataset="h2", domain="synthetic", synthetic=True)
                data.setdefault(P, {}).setdefault(b, {})[r["seed"]] = r
    elif name == "gen_i7mc":
        sub = set(json.load(open("outputs/phase_i/manifest/subsets.json"))["i7_mc"])
        Q = {q["qid"]: q for q in load_jsonl("outputs/phase_i/manifest/panel.jsonl") if q["qid"] in sub}
        for P in depths:
            for r in _i7mc_rows(model, P, Q, seeds):
                q = Q[r["unit"]]
                units[r["unit"]] = dict(stratum=q["dataset"], cluster=f"{q['dataset']}|{q['group']}",
                                        split=dev_split("i7mc", q["dataset"], q["group"]), family=q["dataset"], length=None,
                                        dataset=q["dataset"], domain="natural_mc", synthetic=False)
                data.setdefault(P, {}).setdefault(r["unit"], {})[r["seed"]] = r
        # independent development difficulty: depth-1 seed-9103 correctness (a seed never used in the transitions)
        for r in _i7mc_rows(model, 1, Q, (9103,)):
            if r["unit"] in units:
                units[r["unit"]]["dev_difficulty"] = "solved_dev" if r["y"] else "unsolved_dev"
    else:
        which = "nat" if name.startswith("gen_ouro_nat") else "syn"
        man = _h2_meta() if which == "syn" else {}
        for P in depths:
            for r in _ouro_rows(which, P, extra=name in ("gen_ouro_syn2", "gen_ouro_nat2")):
                if r["seed"] not in seeds:
                    continue
                u = r["unit"]
                if which == "syn":
                    mm = man.get(u, {})
                    units[u] = dict(stratum=f"{mm.get('family', r['family'])}_{mm.get('length', r['length'])}", cluster=u,
                                    split=mm.get("split", r.get("split")), family=mm.get("family", r["family"]),
                                    length=mm.get("length", r["length"]), dataset="h2", domain="synthetic", synthetic=True)
                else:
                    units[u] = dict(stratum=r["dataset"], cluster=u, split=dev_split("ouro_nat", r["dataset"], u),
                                    family=r["dataset"], length=None, dataset=r["dataset"], domain="natural_mixed",
                                    synthetic=False)
                data.setdefault(P, {}).setdefault(u, {})[r["seed"]] = r
    return Cohort(name, model, spec["kind"], depths, "seed", units, data, info=dict(seeds=seeds))


# ------------------------------------------------------------------ pre-mention scoring (O1 ledger)
_LEDGER = None


def ledger():
    global _LEDGER
    if _LEDGER is None:
        _LEDGER = {r["id"]: r for r in load_jsonl(O1_LEDGER)}
    return _LEDGER


def _pre_meta(qid, fallback):
    L = ledger().get(qid, {})
    a = L.get("anchor") or {}
    syn = L.get("kind") == "synthetic" if L else bool(fallback.get("synthetic"))
    return dict(stratum=L.get("stratum", fallback.get("stratum")), cluster=L.get("group", fallback.get("base")),
                split=L.get("split", fallback.get("split")), family=L.get("family", fallback.get("family")),
                length=L.get("length", fallback.get("length")), dataset=L.get("dataset", fallback.get("dataset")),
                domain=L.get("domain", fallback.get("domain")), synthetic=syn, step_index=a.get("step_index"),
                n_steps=a.get("n_steps"))


def _o2_margin(r, cut, probe):
    for x in r.get("recs", []):
        if x.get("cut") == cut and x.get("probe") == probe and x.get("lp") and len(x["lp"]) >= 2:
            return float(x["lp"][0] - x["lp"][1]), x
    return None, None


def load_pre(name, model, kind):
    """-> Cohort over problems (unit = O1 qid, cluster = O1 group); replicates = worlds."""
    units, data, info = {}, {}, collections.Counter()
    if name == "pre_q1":
        import q1_stats as QS
        from q_common import load_rows
        depths = QS.usable_depths(model)
        for P in depths:
            for r in load_rows("q1", "q1", model, P):
                if r.get("split") not in ("dev", "blind"):
                    continue
                meta = _pre_meta(r["qid"], r)
                if (kind == "synthetic") != bool(meta["synthetic"]):
                    continue
                x = QS.unit_metrics(r)
                top = (r["pre"].get("query") or {}).get("top") or []
                rec = dict(m=x["m"], lc=x["lc"], lf=x["lf"], H=x["H"], tail=x["tail"], top=top,
                           top1=int(top[0][0]) if top else None, prefix_hash=x["prefix_hash"], n_prefix=x["n_prefix"],
                           mention_recall=x["mention_recall"], mention_next=x["mention_next"], g_div=x["g_div"],
                           runtime=r.get("runtime"), key=r.get("key"))
                u = r["qid"]  # problem; worlds are replicates averaged within it; cluster = O1 group
                units[u] = meta
                data.setdefault(P, {}).setdefault(u, {})[r.get("world") or "-"] = rec
                info["rows"] += 1
    else:
        depths = DEPTHS[model]
        for P in depths:
            raw, dup = dedup(load_jsonl(f"outputs/phase_o/c/o2_{model}_d{P}.jsonl"))
            info["dup"] += dup
            for r in raw:
                if r.get("ledger_sha") not in (None, O1_SHA):
                    info["wrong_ledger"] += 1
                    continue
                meta = _pre_meta(r["qid"], r)
                meta["split"] = r.get("set", meta["split"])  # O2 pilot items are their own excluded set
                if (kind == "synthetic") != bool(meta["synthetic"]):
                    continue
                m, rec0 = _o2_margin(r, "pre", "direct")
                if m is None:
                    continue
                mr, _ = _o2_margin(r, "mention", "recall")
                rec = dict(m=m, lc=float(rec0["lp"][0]), lf=float(rec0["lp"][1]), H=None, tail=None, top=None, top1=None,
                           prefix_hash=f"o2:{r['qid']}:{r.get('world')}:{r.get('n_prompt')}", n_prefix=r.get("n_prompt"),
                           mention_recall=mr, mention_next=None, g_div=None, runtime=r.get("runtime"), key=r.get("key"))
                u = r["qid"]  # problem; worlds are replicates averaged within it; cluster = O1 group
                units[u] = meta
                data.setdefault(P, {}).setdefault(u, {})[r.get("world") or "-"] = rec
                info["rows"] += 1
        depths = [P for P in depths if P in data]
    return Cohort(name, model, kind, depths, "world", units, data, info=dict(info))


def all_cohorts(which=None):
    """yield every (name, model, kind) cohort spec without loading."""
    for name, spec in GEN_COHORTS.items():
        for m in spec["models"]:
            if which is None or name in which:
                yield name, m, spec["kind"]
    for name in PRE_COHORTS:
        for m in DEPTHS:
            for kind in ("synthetic", "natural"):
                if which is None or name in which:
                    yield name, m, kind


def load(name, model, kind):
    return load_pre(name, model, kind) if name.startswith("pre_") else load_gen(name, model)


if __name__ == "__main__":
    for spec in all_cohorts(sys.argv[1:] or None):
        C = load(*spec)
        print(spec, len(C.units), {P: len(v) for P, v in C.data.items()}, len(C.common()), C.info)
        sys.stdout.flush()
    _ = math
