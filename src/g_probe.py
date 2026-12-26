"""Probe HF model structure for Phase G local scoring (module tree, runtime loop switching, logits_to_keep)."""
import sys
import time

import torch

from loops import MODELS, get_loops, load, load_tokenizer, set_loops

for key in sys.argv[1:]:
    t0 = time.time()
    m = load(key, 1)
    tok = load_tokenizer(key)
    print(key, type(m).__name__, f"load {time.time() - t0:.0f}s", flush=True)
    for n, ch in m.named_children():
        print(" ", n, type(ch).__name__)
        for n2, ch2 in ch.named_children():
            print("   ", n2, type(ch2).__name__, (len(ch2) if hasattr(ch2, "__len__") else ""))
    import inspect
    print("forward sig:", list(inspect.signature(m.forward).parameters)[:25])
    ids = tok("The quick brown fox jumps over the lazy dog. " * 20, return_tensors="pt").input_ids.cuda()
    outs = {}
    with torch.no_grad():
        for P in MODELS[key]["passes"]:
            set_loops(m.config, key, P)
            outs[P] = m(ids).logits[0, -5:].float()
            print("P", P, "loops", get_loops(m, key), "lastlogit", outs[P][-1, :3].tolist(), flush=True)
    for L in (2048, 8192):
        x = torch.randint(1000, 20000, (1, L), device="cuda")
        for P in (1, MODELS[key]["passes"][-1]):
            set_loops(m.config, key, P)
            torch.cuda.synchronize(); t1 = time.time()
            with torch.no_grad():
                h = m(x, logits_to_keep=4).logits
            torch.cuda.synchronize()
            print(f"time L={L} P={P}: {time.time() - t1:.2f}s logits {tuple(h.shape)} mem {torch.cuda.max_memory_allocated() / 1e9:.1f}GB", flush=True)
    print("runtime switching changes logits:", {P: float((outs[P] - outs[1]).abs().max()) for P in outs})
    del m
    torch.cuda.empty_cache()
