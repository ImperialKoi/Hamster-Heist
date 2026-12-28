"""Checks the hand-written C network and PPO gradients against PyTorch, then measures speed.   python tests/test_learn.py"""
import ctypes as C, math, sys, time, os
import numpy as np, torch
torch.set_num_threads(1)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build
DLL = os.path.join(build.ROOT, "build", "learn_test.dll")
build.run([build.ZIG, "cc", "-target", "x86_64-windows-gnu", "-mcpu=x86_64_v3", "-std=gnu11", *build.LEARN, "-shared", "tests/learn_shim.c", "-o", DLL])
dll = C.CDLL(DLL)
F, I = C.c_float, C.c_int
fp = lambda a: a.ctypes.data_as(C.c_void_p)
for n, r in (("t_nparams", C.c_longlong), ("t_windex", C.c_longlong), ("t_bindex", C.c_longlong), ("t_pad", I)):
    getattr(dll, n).restype = r
rng = np.random.default_rng(1)
OBS, H1, H2, HEADS = 121, 128, 96, [17, 2, 2]
ps, vs, hs = (np.array(a, np.int32) for a in ([OBS, H1, H2, sum(HEADS)], [OBS, 128, 64, 1], HEADS))
dll.t_setup(fp(ps), 3, fp(vs), 3, fp(hs), 3)

def index_maps(w, sizes):
    """Position of every weight of a plain [in, out] matrix inside the C parameter vector."""
    out = []
    for k in range(len(sizes) - 1):
        i, o = sizes[k], sizes[k + 1]
        out.append((np.array([[dll.t_windex(w, k, a, b) for b in range(o)] for a in range(i)]), np.array([dll.t_bindex(w, k, b) for b in range(o)])))
    return out
nets = []
for w, sizes, gain in ((0, ps, 0.01), (1, vs, 1.0)):
    p = np.zeros(dll.t_nparams(w), np.float32)
    dll.t_init(w, fp(p), F(gain), C.c_ulonglong(5 + w))
    maps = index_maps(w, sizes)
    # orthogonality of the initialisation
    for k, (wi, _) in enumerate(maps):
        W = p[wi].astype(np.float64); g = math.sqrt(2) if k < len(maps) - 1 else gain
        G = W @ W.T if W.shape[0] <= W.shape[1] else W.T @ W
        assert np.abs(G / g**2 - np.eye(len(G))).max() < 1e-5, "init not orthogonal"
    if w == 0:  # make the policy less uniform so the test is not trivial
        p[maps[-1][0]] = rng.normal(0, 0.15, maps[-1][0].shape)
    nets.append((p, maps, sizes))

N = 500
obs = rng.normal(0, 1, (N, OBS)).astype(np.float32)
mask = np.full(N, (1 << sum(HEADS)) - 1, np.uint32)
mask[rng.random(N) < 0.3] &= ~np.uint32(1 << 18); mask[rng.random(N) < 0.3] &= ~np.uint32(1 << 20)
bits = ((mask[:, None] >> np.arange(sum(HEADS), dtype=np.uint32)) & 1).astype(bool)

def tnet(p, maps):
    return [(torch.tensor(p[wi], dtype=torch.float64, requires_grad=True), torch.tensor(p[bi], dtype=torch.float64, requires_grad=True)) for wi, bi in maps]
def tforward(ws, x):
    for k, (W, b) in enumerate(ws):
        x = x @ W + b
        if k < len(ws) - 1: x = torch.nn.functional.leaky_relu(x, 0.05)
    return x
tpi, tvf = tnet(*nets[0][:2]), tnet(*nets[1][:2])
X = torch.tensor(obs, dtype=torch.float64)
logits = tforward(tpi, X); value = tforward(tvf, X)[:, 0]
out = np.zeros((N, dll.t_pad(0, 2)), np.float32); dll.t_forward(0, fp(nets[0][0]), fp(obs), N, fp(out))
err = np.abs(out[:, :sum(HEADS)] - logits.detach().numpy()).max(); print(f"forward: max error {err:.2e}"); assert err < 2e-5

lm = logits.masked_fill(~torch.tensor(bits), -1e30)
dists = [torch.distributions.Categorical(logits=l) for l in torch.split(lm, HEADS, 1)]
torch.manual_seed(0)
act = torch.stack([d.sample() for d in dists], 1)
logp = sum(d.log_prob(act[:, i]) for i, d in enumerate(dists))
old = (logp.detach() + torch.randn(N, dtype=torch.float64) * 0.25)
adv, ret = torch.randn(N, dtype=torch.float64), torch.randn(N, dtype=torch.float64)
clip, vfc, ent = 0.2, 0.5, [0.01, 0.003, 0.02]
ratio = (logp - old).exp()
pg = -torch.min(ratio * adv, ratio.clamp(1 - clip, 1 + clip) * adv).mean()
vl = 0.5 * ((value - ret) ** 2).mean()
H = []
for l in torch.split(lm, HEADS, 1):
    lp = torch.log_softmax(l, 1); q = lp.exp(); H.append(-(q * torch.where(q > 0, lp, torch.zeros_like(lp))).sum(1).mean())
(pg + vfc * vl - sum(c * h for c, h in zip(ent, H))).backward()

a8 = act.numpy().astype(np.uint8); a32 = lambda t: t.numpy().astype(np.float32)
o32, ad32, r32, e32 = a32(old), a32(adv), a32(ret), np.array(ent, np.float32)
idx = rng.permutation(N).astype(np.uint32); st = np.zeros(8)
gp, gv = (np.zeros_like(n[0]) for n in nets)
dll.t_grad(fp(nets[0][0]), fp(nets[1][0]), F(clip), F(vfc), fp(e32), fp(obs), fp(a8), fp(mask), fp(o32), fp(ad32), fp(r32), fp(idx), N, fp(gp), fp(gv), fp(st))
for name, g, (p, maps, _), tw in (("policy", gp, nets[0], tpi), ("value", gv, nets[1], tvf)):
    used = np.zeros(len(g), bool)
    for k, ((wi, bi), (W, b)) in enumerate(zip(maps, tw)):
        for part, ii, t in (("W", wi, W), ("b", bi, b)):
            tg = t.grad.numpy(); d = np.abs(g[ii] - tg).max(); rel = d / np.abs(tg).max(); used[ii] = True
            print(f"grad {name:6} layer {k} {part}: max |grad| {np.abs(tg).max():.3e}  relative error {rel:.1e}"); assert rel < 2e-5
    assert (g[~used] == 0).all(), "padding received a gradient"
kl = ((ratio - 1) - (logp - old)).mean().item(); cf = ((ratio < 1 - clip) | (ratio > 1 + clip)).double().mean().item()
want = [pg.item(), vl.item(), kl, cf] + [h.item() for h in H]
print("stats C    :", np.round(st[:7], 5)); print("stats torch:", np.round(want, 5)); assert np.allclose(st[:7], want, atol=2e-5)

n = 4000; p1 = rng.normal(0, 1, n).astype(np.float32); m, v = np.zeros(n, np.float32), np.zeros(n, np.float32)
tp = torch.tensor(p1.copy(), requires_grad=True); opt = torch.optim.Adam([tp], lr=3e-3, eps=1e-5)
for t in range(1, 21):
    g = rng.normal(0, 0.1, n).astype(np.float32); dll.t_adam(fp(p1), fp(g), fp(m), fp(v), n, F(3e-3), C.c_longlong(t)); tp.grad = torch.tensor(g); opt.step()
err = np.abs(p1 - tp.detach().numpy()).max(); print(f"adam after 20 steps: max error {err:.1e}"); assert err < 1e-5
print("ALL GRADIENT CHECKS PASSED")

# speed, one thread
macs = sum(int(a) * int(b) for s in (ps, vs) for a, b in zip(s[:-1], s[1:]))
reps = 0; t0 = time.perf_counter()
while time.perf_counter() - t0 < 1.0: dll.t_forward(0, fp(nets[0][0]), fp(obs), N, fp(out)); reps += 1
print(f"policy forward: {reps*N/(time.perf_counter()-t0)/1e3:.0f}k samples/s per thread")
reps = 0; t0 = time.perf_counter()
while time.perf_counter() - t0 < 1.0: dll.t_grad(fp(nets[0][0]), fp(nets[1][0]), F(clip), F(vfc), fp(e32), fp(obs), fp(a8), fp(mask), fp(o32), fp(ad32), fp(r32), fp(idx), N, fp(gp), fp(gv), fp(st)); reps += 1
s = reps * N / (time.perf_counter() - t0); print(f"PPO gradient (both nets): {s/1e3:.0f}k samples/s per thread, ~{s*macs*3*2/1e9:.0f} GFlop/s")
