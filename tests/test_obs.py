"""Checks what the AI sees: ranges, dead inputs, the mirror for hamster 1, and the reaction delay.   python tests/test_obs.py"""
import time
from eng import *
L.o_name.restype = C.c_char_p
for f, a in (("o_reset", [C.c_void_p, C.c_void_p, C.c_int]), ("o_look", [C.c_void_p, C.c_void_p, C.c_int]), ("o_observe", [C.c_void_p, C.c_int, C.c_void_p, C.c_void_p]),
             ("o_mask", [C.c_void_p, C.c_int]), ("o_sample", [C.c_int, C.c_int, C.c_int, C.c_ulonglong, C.c_int, C.c_void_p])): getattr(L, f).argtypes = a
N = L.o_n(); NAMES = [L.o_name(i).decode() for i in range(N)]
bad = 0


def check(ok, what):
    global bad
    print(("  ok    " if ok else "  FAIL  ") + what); bad += not ok


print(f"{N} inputs")
rows = []
for st in range(8):
    x = np.zeros((20000, N), np.float32); t = time.time(); L.o_sample(st, 3 if st > 5 else 2, 4, 1, len(x), x.ctypes.data); rows.append(x)
    check(np.isfinite(x).all() and np.abs(x).max() <= 2, f"{STAGES[st]:8} {(np.abs(x).max(0) > 0).sum():3} inputs in use, {np.mean(np.abs(x) >= 1.99) * 100:.2f} % at the limit, {len(x) / (time.time() - t) / 1e3:.0f}k observations/s with bots and physics")
x = np.concatenate(rows); sd = x.std(0); dead = [f"{i} {NAMES[i]}" for i in range(N) if sd[i] < 1e-4 and not NAMES[i].startswith('next act') and NAMES[i] != 'overtime']  # bots don't use those
check(not dead, f"no dead inputs {dead}")
big = [f"{NAMES[i]} {sd[i]:.2f}" for i in range(N) if sd[i] > 1.2]; small = [f"{NAMES[i]} {sd[i]:.3f}" for i in range(N) if 0 < sd[i] < .03]
print("  spread: median %.2f, largest %s, smallest %s" % (np.median(sd), big or round(float(sd.max()), 2), small or round(float(sd.min()), 3)))

# Mirror: hamster 1 in the mirrored position must see exactly what hamster 0 sees.
rnd = np.random.default_rng(3); worst = 0.0; who = ""
size = L.o_eyes()
for st in (6, 7):
    for k in range(60):
        a, b = Game(st, k), Game(st, k); ea, eb = C.create_string_buffer(size), C.create_string_buffer(size)
        for g, f in ((a, 0), (b, 1)):
            for it in g.s.item: it.kind = it.perch = 0
        for j in range(12):
            X, Y, z, kind, wake = rnd.uniform(-9, 9), rnd.uniform(-9, 9), 0.0, int(rnd.integers(1, 3 if st == 7 else 2)), int(rnd.integers(0, 40)); a.put(j, kind - 1, X, Y); b.put(j, kind - 1, -X, Y); a.s.item[j].wake = b.s.item[j].wake = wake
        for i in range(2):
            X, Y, z = rnd.uniform(-9, 9), rnd.uniform(-9, 9), rnd.uniform(.5, 2); v = rnd.normal(0, 5, 3); sd_ = int(rnd.integers(0, 9))
            a.place(i, X, Y, z, *v, seeds=sd_); b.place(1 - i, -X, Y, z, -v[0], v[1], v[2], seeds=sd_)
            fx, fy = rnd.normal(0, 1, 2); a.s.b[i].face_x, a.s.b[i].face_y, b.s.b[1 - i].face_x, b.s.b[1 - i].face_y = fx, fy, -fx, fy
            for q in range(3): n = int(rnd.integers(0, 3)); a.s.b[i].stored[q] = b.s.b[1 - i].stored[q] = min(n, 2) if st == 7 or q == 0 else 0
            o = int(rnd.integers(0, 2)); a.s.b[i].open = b.s.b[1 - i].open = o
        X, Y = rnd.uniform(-9, 9), rnd.uniform(-9, 9); v = rnd.normal(0, 4, 3)
        a.s.nut.p, b.s.nut.p, a.s.nut.v, b.s.nut.v = V3(X, Y, .7), V3(-X, Y, .7), V3(*v), V3(-v[0], v[1], v[2]); a.s.nut.last, b.s.nut.last = 0, 1
        a.s.cat_phase = b.s.cat_phase = int(rnd.integers(0, 3)); a.s.cat_target, b.s.cat_target = 0, 1; a.s.cat_p, b.s.cat_p = V3(Y, X, 0), V3(-Y, X, 0); a.s.cat_t = b.s.cat_t = 30
        oa, ob = np.zeros(N, np.float32), np.zeros(N, np.float32)
        L.o_reset(ea, a.ptr, 0); L.o_reset(eb, b.ptr, 1); L.o_observe(a.ptr, 0, ea, oa.ctypes.data); L.o_observe(b.ptr, 1, eb, ob.ctypes.data)
        d = np.abs(oa - ob); i = int(d.argmax())
        if d[i] > worst and NAMES[i] != "respawn": worst, who = float(d[i]), f"{STAGES[st]}: {NAMES[i]} {oa[i]:.3f} / {ob[i]:.3f}"
check(worst < 1e-3, f"hamster 1 sees the mirror image of what hamster 0 sees (largest difference {worst:.5f} {who})")

# Delay: the rival's position reaches the network two decisions later.
g = Game(6, 1); e = C.create_string_buffer(size); o = np.zeros(N, np.float32); g.place(0, 0, -5); g.place(1, 3, -5); L.o_reset(e, g.ptr, 0)
at = NAMES.index("rival"); seen = []
for t in range(5):
    if t == 1: g.place(1, -3, -5)
    L.o_look(e, g.ptr, 0); L.o_observe(g.ptr, 0, e, o.ctypes.data); seen.append(o[at] > 0)
check(seen == [True, True, True, False, False], "the rival is seen two decisions late")
print("all passed" if not bad else "FAILED"); raise SystemExit(bad > 0)
