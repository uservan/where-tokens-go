"""Phase O lane C runtimes (validated Phase N paths only).

  tml / dory  native server started by script/run_i.sh (SGLang / vLLM, bf16): raw-id generation (g_gen_util.Client.gen)
              and teacher-forced T = 1 log-probs (Client.seq_lp). No hooks, no HF path for TML.
  ouro        official checkpoint + remote code (envs/ouro). Scoring: one uncached official forward per sequence
              (B = 1, fp32 by default: the N1-validated HF fp32 path at every depth). Long generation: the Phase I/N2
              bf16 static-cache continuous-batching sampler ouro_hf.decode_pool. Short free answers (O2): an uncached
              B = 1 loop on the scoring model.
Every request starts from a fresh prefill of its own ids (no state carried between variants).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from o3_common import END, HEADER, TEMP, TOP_P  # noqa: E402


class ServerEngine:
    def __init__(self, model, backend, port):
        from g_gen_util import Client
        self.m, self.backend = model, backend
        self.c = Client(model, backend, port)
        self.tok = self.c.tok
        self.end_id = self.c.end_id
        self.hdr = self.c.enc(HEADER[model]) if HEADER[model] else []
        self.runtime = f"{model}_{backend}_bf16_native"

    def enc(self, t):
        return self.c.enc(t)

    def dec(self, ids):
        return self.tok.decode(ids, skip_special_tokens=False)

    def prompt_ids(self, text):
        return self.c.prompt_ids(text)

    def seq_lp(self, ids, start):
        return self.c.seq_lp(ids, start)

    def seq_lp_top(self, ids, start, k=1):
        return self.c.seq_lp_top(ids, start, k)

    def gen(self, ids, seed, cap, temperature=TEMP, top_p=TOP_P):
        return self.c.gen(ids, seed, cap, temperature=temperature, top_p=top_p)

    def gen_many(self, jobs, conc, tag, log=print):
        """jobs: list of dict(ids, seed, cap). Yields (index, finish, out_ids, sec) in completion order."""
        import concurrent.futures as cf
        with cf.ThreadPoolExecutor(conc) as ex:
            futs = {}
            for i, j in enumerate(jobs):
                futs[ex.submit(self._one, j)] = i
            for f in cf.as_completed(futs):
                i = futs[f]
                try:
                    fr, _, oids, sec = f.result()
                except Exception as e:  # noqa: BLE001
                    log(f"[{tag}] FAILED {e!r}")
                    continue
                yield i, fr, oids, sec

    def _one(self, j):
        t0 = time.time()
        fr, out, oids = self.gen(j["ids"], j["seed"], j["cap"])
        return fr, out, oids, round(time.time() - t0, 2)


class OuroEngine:
    def __init__(self, depth, dtype="fp32"):
        import torch
        import ouro_hf as O
        self.O, self.torch, self.P, self.m = O, torch, depth, "ouro"
        self.dtype = dtype
        self.model, self.tok = O.load(depth, dtype=torch.float32 if dtype == "fp32" else torch.bfloat16)
        self.end_id = self.tok.convert_tokens_to_ids(END["ouro"])
        self.eos = {self.tok.convert_tokens_to_ids("<|im_end|>")}
        self.think = self.tok("<think>\n", add_special_tokens=False)["input_ids"]
        self.hdr = []
        self.runtime = f"ouro_hf_{dtype}_official" + ("_uncached" if dtype == "fp32" else "_static_cache")

    def enc(self, t):
        return self.tok(t, add_special_tokens=False)["input_ids"]

    def dec(self, ids):
        return self.tok.decode(ids, skip_special_tokens=False)

    def prompt_ids(self, text):
        return self.O.prompt_ids(self.tok, text) + self.think

    def _logits(self, ids):
        x = self.torch.tensor([ids], device=self.O.DEV)
        with self.torch.no_grad():
            return self.model(input_ids=x, use_cache=False).logits[0].float()

    def seq_lp(self, ids, start):
        lg = self.torch.log_softmax(self._logits(ids)[start - 1:-1], -1)
        t = self.torch.tensor(ids[start:], device=lg.device)
        return lg.gather(1, t[:, None])[:, 0].tolist()

    def seq_lp_top(self, ids, start, k=1):
        lg = self.torch.log_softmax(self._logits(ids)[start - 1:-1], -1)
        t = self.torch.tensor(ids[start:], device=lg.device)
        lp = lg.gather(1, t[:, None])[:, 0].tolist()
        v, i = lg.topk(k, -1)
        return lp, [[(int(a), float(b)) for a, b in zip(ii, vv)] for ii, vv in zip(i.tolist(), v.tolist())]

    def cached_lp(self, ids, start):
        """static-cache incremental scoring (ouro_hf.option_lps cached=True) for the cache-vs-uncached check."""
        return self.O.option_lps(self.model, ids[:start], [], [ids[start:]], True, self.P)[0]

    def gen(self, ids, seed, cap, temperature=TEMP, top_p=TOP_P):
        """short uncached B = 1 generation (O2 free answers). temperature 0 = greedy."""
        torch = self.torch
        g = torch.Generator(device=self.O.DEV).manual_seed(int(seed))
        out = []
        for _ in range(cap):
            lg = self._logits(ids + out)[-1]
            if temperature == 0:
                x = int(lg.argmax())
            else:
                pr = torch.softmax(lg / temperature, -1)
                sp, si = torch.sort(pr, descending=True)
                sp = sp * ((sp.cumsum(-1) - sp) < top_p)
                x = int(si[torch.multinomial(sp / sp.sum(), 1, generator=g)[0]])
            out.append(x)
            if x in self.eos:
                return "stop", self.dec(out), out
        return "length", self.dec(out), out

    def gen_many(self, jobs, conc, tag, log=print, blk=512, bmax=96, kv_gb=0):
        """long generation through ouro_hf.decode_pool in blocks (all jobs of a block share the cap)."""
        torch = self.torch
        for b0 in range(0, len(jobs), blk):
            part = jobs[b0:b0 + blk]
            t0 = time.time()
            kv = (kv_gb or max(8.0, torch.cuda.mem_get_info()[0] / 1e9 - 14)) * 1e9
            for i, o, f in self.O.decode_pool(self.model, self.P, [j["ids"] for j in part], [j["seed"] for j in part],
                                              part[0]["cap"], self.eos, kv, bmax, log=lambda s: log(f"[{tag}] {s}")):
                yield b0 + i, f, o, round(time.time() - t0, 2)
            log(f"[{tag}] block {b0 // blk + 1}: {len(part)} jobs {time.time() - t0:.0f}s left={len(jobs) - b0 - len(part)}")


def engine(a):
    if a.model == "ouro":
        return OuroEngine(a.depth, getattr(a, "dtype", "fp32"))
    return ServerEngine(a.model, a.backend, a.port)
