"""Speed + equivalence of compiling SenseNova's sinkhorn (greedy, batch 8, 128 new tokens)."""
import sys, time, torch
from data import load_questions
from loops import load, load_tokenizer
torch.cuda.set_per_process_memory_fraction(float(sys.argv[1]) if len(sys.argv) > 1 else 0.2)
tok = load_tokenizer("sensenova")
qs = load_questions("math500", 8)
prompts = [tok.apply_chat_template([{"role": "user", "content": q["prompt_text"]}], tokenize=False, add_generation_prompt=True) for q in qs]
model = load("sensenova", 2)
enc = tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
def run(tag):
    torch.cuda.synchronize(); t0 = time.time()
    with torch.no_grad():
        out = model.generate(**enc, max_new_tokens=128, min_new_tokens=128, do_sample=False, pad_token_id=tok.pad_token_id)
    torch.cuda.synchronize(); dt = time.time() - t0
    g = out[:, enc.input_ids.shape[1]:].cpu()
    print(f"{tag:10s} {g.numel()/dt:7.1f} tok/s {dt:6.1f}s", flush=True)
    return g
ref = run("eager")
mod = sys.modules[type(model).__module__]
be = sys.argv[2] if len(sys.argv) > 2 else "inductor"
mod.sinkhorn = torch.compile(mod.sinkhorn, backend=be, dynamic=False)
if len(sys.argv) > 3 and sys.argv[3] == "router":
    mod.MHCRouter.forward = torch.compile(mod.MHCRouter.forward, backend=be, dynamic=False)
    mod.MHCRouter.merge = staticmethod(torch.compile(mod.MHCRouter.merge, backend=be, dynamic=False))
run("warmup")
new = run("compiled")
print("token agreement", (new == ref).float().mean().item(), "rows identical", (new == ref).all(1).tolist())
