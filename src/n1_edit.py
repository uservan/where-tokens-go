"""Phase N1: multi-site residual edit on the HF engines (jkl_hf.Runner), the path N1 validates for N5.

MultiSitePatch is a forward hook on ONE physical core layer (the middle core block, m7_common.mid_core_layer). Within
one armed model forward the k-th call of that layer is pass k (all three ports call each core layer once per pass;
checked by `calls == P` after every armed forward). For every row b and every absolute position q in `sites` that lies in
the current call [offset, offset + T), it captures the pre-edit layer output at every pass and, at the LAST pass D,
replaces it by  h_D - alpha * dir, where u = h_D - h_1 is measured in the same forward at that position:
  identity  alpha = 0 through the patch path (must reproduce the unpatched forward bit for bit)
  rollback  dir = u                     (alpha 1 = full rollback to the pass-1 output)
  random    dir = ||u|| * r, r an isotropic unit vector fixed per (seed, item, site) - never outcome dependent
Everything downstream (later core layers of pass D, coda, head, and every cache / conv entry they write for that
position) is recomputed from the edited state inside the same forward, so the edit persists into decoding through the
cache. Earlier layers / passes and positions outside `sites` are never touched. Disarmed, the hook returns None.
"""
import torch

from n1_common import h256


def unit_random(d, seed, item, site, dtype=torch.float64):
    g = torch.Generator().manual_seed(int(h256("n1_rand", seed, item, site)[:12], 16))
    v = torch.randn(d, generator=g, dtype=dtype)
    return v / v.norm()


class MultiSitePatch:
    def __init__(self, module):
        self.active = False
        self.calls = 0
        self.handle = module.register_forward_hook(self._h)
        self.reset_log()

    def reset_log(self):
        self.log = []  # (abs pos, row, ||u||, ||h_D||, ||delta||, ||h_new||)

    def arm(self, sites, offset, P, rows):
        """sites: set of absolute positions; offset: absolute position of the first token of the next call;
        rows: per batch row dict(kind=native|identity|rollback|random, alpha=float[, seed, item for random])."""
        self.active, self.calls, self.sites, self.offset, self.P, self.rows = True, 0, set(sites), offset, P, rows
        self.cap1 = None

    def disarm(self):
        self.active = False

    def _h(self, mod, inp, out):
        if not self.active:
            return None
        self.calls += 1
        t = out[0] if isinstance(out, tuple) else out
        T = t.shape[1]
        loc = [q - self.offset for q in sorted(self.sites) if self.offset <= q < self.offset + T]
        if not loc:
            return None
        li = torch.as_tensor(loc, device=t.device)
        if self.calls == 1:
            self.cap1 = t[:, li].detach().clone()
        if self.calls != self.P:
            return None
        hD = t[:, li].double()
        u = hD - self.cap1.double()
        new = hD.clone()
        for b, r in enumerate(self.rows):
            k = r["kind"]
            if k == "native":
                continue
            if k in ("identity", "rollback"):
                dv = u[b]
            elif k == "random":
                R = torch.stack([unit_random(t.shape[-1], r["seed"], r["item"], j + self.offset) for j in loc]).to(t.device)
                dv = R * u[b].norm(dim=-1, keepdim=True)
            else:
                raise ValueError(k)
            new[b] = hD[b] - r["alpha"] * dv
            st = torch.stack([u[b].norm(dim=-1), hD[b].norm(dim=-1), (new[b] - hD[b]).norm(dim=-1), new[b].norm(dim=-1)], 1).cpu().tolist()
            self.log += [(j + self.offset, b, *x) for j, x in zip(loc, st)]
        t2 = t.clone()
        t2[:, li] = new.to(t.dtype)
        return (t2,) + tuple(out[1:]) if isinstance(out, tuple) else t2
