"""Rules, physics, fairness and robustness of the engine.   python tests/test_engine.py [part ...]
Every part runs in its own process, so they all run at once."""
import subprocess, sys, time
from eng import *

RIVAL, DESK = 6, 7
rnd = np.random.default_rng(1)


def check(ok, what):
    print(("  ok    " if ok else "  FAIL  ") + what, flush=True)
    if not ok: check.failed += 1
check.failed = 0


def physics():
    g = Game(0); g.clear(); g.place(0, -7, 0); g.tick(n=20)
    g.tick(1, n=100); v = g.s.b[0].v.x; check(8.2 < v < 9.05, f"top speed {v:.2f}")
    g.place(0, 0, 0); g.tick(n=20); z0 = g.s.b[0].p.z; top = 0
    for _ in range(60): g.tick(JUMP if _ == 0 else 0); top = max(top, g.s.b[0].p.z - z0)
    check(1.2 < top < 1.45, f"jump height {top:.2f}")
    g.place(0, -7, 0); g.tick(n=20); g.tick(1 | DASH); x0 = g.s.b[0].p.x; g.tick(1, n=30)
    check(4 < g.s.b[0].p.x - x0 < 9, f"dash covers {g.s.b[0].p.x - x0:.2f} in half a second")
    g.place(0, 0, 0); g.tick(n=120); a = g.s.b[0].p.z; g.tick(n=60); check(abs(g.s.b[0].p.z - a) < 1e-5 and abs(g.s.b[0].v.x) < 1e-4, "a resting ball rests")
    # Gumdrops must carry a ball onto the pots next to them.
    g = Game(DESK); g.clear(); g.s.nut.live = 0; g.s.nut.back = 30000; g.place(0, 7.3, 4.6); top = 0; on = False
    for t in range(200):
        g.tick(5 if t < 75 else 1); top = max(top, g.s.b[0].p.z); on |= g.s.b[0].p.z > 2.8 and g.s.b[0].on_ground == COYOTE
    check(top > 3.2, f"gumdrop throws a ball to {top - .5:.2f}")


def symmetry():
    """Mirrored positions and mirrored buttons must give mirrored matches: no side of the desk may have an edge."""
    def m(a): d = a & 31; return (a & ~31) | (((8 - (d - 1)) % 16) + 1 if d else 0)
    for st in (RIVAL, DESK):
        worst, bad, n = 0.0, 0, 150
        for k in range(n):
            g = Game(st, k); g.clear(); s = g.s; s.cat_t = 30000
            if st == DESK: s.nut.p.x = 0; s.nut.p.y = rnd.uniform(-7, 2)
            x, y = rnd.uniform(-9, -1.2), rnd.uniform(-7, 3.5) if st == DESK else rnd.uniform(-6, 6); w = int(rnd.integers(0, 9))
            z = float(max(grid(MAPS.index("tin" if st == RIVAL else "desk"), 0)[0][0, 0], 0)) + 0.6
            g.place(0, x, y, z, seeds=0); g.place(1, -x, y, z, seeds=0); d = 0.0
            for t in range(48):
                a = int(rnd.integers(0, 17)) | (JUMP if rnd.random() < .1 else 0) | (DASH if rnd.random() < .15 else 0)
                if rnd.random() < .5: a = 1 | (a & ~31)  # towards each other
                g.tick(a, m(a), 5); p, q = s.b[0], s.b[1]
                if p.respawn or q.respawn: d = max(d, float(abs(p.respawn - q.respawn))); continue
                d = max(d, abs(p.p.x + q.p.x), abs(p.p.y - q.p.y), abs(p.p.z - q.p.z), abs(s.nut.p.x) if st == DESK and s.nut.live else 0)
            worst = max(worst, d); bad += d > 0.02
        check(bad == 0, f"{STAGES[st]}: {n} mirrored duels, {bad} drifted apart (worst {worst:.4f})")


def determinism():
    for st in range(8):
        acts = rnd.integers(0, 128, (400, 2)); a, b, other = Game(st, 7), Game(st, 7), Game(st, 8)
        for x, y in acts.tolist(): a.tick(x, y, 5); other.tick(y, x, 5)
        for x, y in acts.tolist(): b.tick(x, y, 5)
        check(a.hash == b.hash and a.hash != other.hash, f"{STAGES[st]}: same seed and buttons, same match")


def rules():
    g = Game(DESK); s = g.s; g.clear(); s.cat_t = 30000; me, him = s.b
    nx, ny = -14, -2.5
    g.place(0, 0, -6); g.place(1, 8, -6)
    for k in range(10): g.put(k, SEED, 0, -6)
    g.tick(n=3); check(g.weight() == 8, "cheeks hold eight seeds")
    g.clear(); g.place(0, 0, -6, seeds=7); g.put(0, BERRY, 0, -6); g.tick(n=3); check(me.cheeks[1] == 0, "a berry needs room for two")
    g.clear(); me.stored[SEED] = 10; g.place(0, 0, -6)
    for k in range(6): g.put(k, SEED, 0, -6)
    g.tick(n=3); check(me.cheeks[0] == 2, "you only pick up what your list still needs"); me.stored[SEED] = 0
    g.clear(); g.place(0, nx, ny, seeds=5, berries=1); ev = g.tick(n=60)
    check(me.stored[SEED] == 5 and me.stored[BERRY] == 1 and g.weight() == 0, "the nest stores everything within a second")
    check([e[2] for e in ev if e[0] == "STORE"][0] == BERRY, "berries first")
    # Raids
    him.stored[SEED], him.stored[BERRY] = 9, 2; g.place(0, 14, ny); g.place(1, 0, -8); ev = g.tick(n=200)
    check(g.weight() == 4 and me.cheeks[1] == 2 and him.shut > 0, "a raid takes four by weight, berries first, then the nest shuts")
    g.tick(n=200); check(g.weight() == 4, "and stays shut")
    him.shut = 0; me.cheeks[0] = me.cheeks[1] = 0; me.stored[BERRY] = 3; g.place(0, 14, ny); g.place(1, 14, -1.2); ev = g.tick(n=100)
    check(not [e for e in ev if e[0] == "RAID"], "no raid while the owner is home")
    # Walnut
    g = Game(DESK); s = g.s; g.clear(); s.cat_t = 30000; me, him = s.b
    g.place(0, 0, -8); g.place(1, 5, -8); s.nut.p = V3(nx + .4, ny, .72); s.nut.v = V3(0, 0, 0); g.tick(n=3)
    check(me.stored[NUT] == 1 and not s.nut.live, "a walnut in the nest is stored")
    g.tick(n=250); check(s.nut.live == 1 and abs(s.nut.p.x) < .1, "another one appears for the rival")
    s.nut.p = V3(nx + .4, ny, .72); g.tick(n=3); check(me.stored[NUT] == 1 and not s.nut.live, "a full pantry takes no second walnut")
    s.nut.live = 1; s.nut.p = V3(0, -20, 0); g.tick(n=200); check(s.nut.live == 1 and abs(s.nut.p.y - ny) < .2, "a walnut that falls off comes back to the middle")
    # Rams
    def ram(dash, seeds=8):
        g = Game(RIVAL); g.clear(); g.place(0, -4, -5); g.place(1, 0, -5, seeds=seeds); g.tick(n=10); ev = []
        for t in range(60): ev += g.tick(1 | (DASH if dash and t == 0 else 0))
        return g.weight(1), ev
    left, ev = ram(True); check(left < 8 and any(e[0] == "RAM" for e in ev), f"a dash knocks {8 - left} of 8 seeds out")
    left2, _ = ram(False); check(8 - left2 < 8 - left, f"rolling into someone at speed only {8 - left2}")
    # Cat
    g = Game(DESK); s = g.s; g.clear(); g.place(0, 0, -7, seeds=8); g.place(1, 8, -7); s.cat_t = 1; ev = g.tick(n=200)
    check(("CAT_HIT", 0, 8) in ev and ("SPILL", 0, 8) in ev, "the cat gets whoever carries most, and everything falls out")
    # Winning
    g = Game(DESK); s = g.s; g.clear(); s.b[1].stored[SEED], s.b[1].stored[BERRY], s.b[1].stored[NUT] = 12, 2, 1; g.place(1, 14, -2.5, berries=1); g.tick(n=30)
    check(s.phase == 2 and s.winner == 1, "a finished list wins at once")
    g = Game(DESK); s = g.s; s.b[0].stored[SEED] = 1; s.tick = s.end_tick - 1; g.tick(); check(s.phase == 2 and s.winner == 0, "at sunrise the fuller pantry wins")
    g = Game(DESK); s = g.s; g.clear(); s.tick = s.end_tick - 1; g.tick(); over = s.phase == 1; g.place(0, nx, ny, seeds=1); g.tick(n=10); check(over and s.phase == 2 and s.winner == 0, "a tie goes to overtime, next one stored wins")
    g = Game(DESK); s = g.s; g.clear(); s.nut.live = 0; s.nut.back = 30000; s.cat_t = 30000; s.tick = s.end_tick - 1; g.tick(n=30 * 60 + 2); check(s.phase == 2 and s.winner == -1, "and is a draw after 30 s")
    # Falling
    g = Game(DESK); s = g.s; g.clear(); g.place(0, 0, -12, -1, seeds=5); g.tick(n=80); check(s.b[0].respawn > 0 and sum(i.kind == 1 for i in s.item) == 5, "fall off and your seeds land back on the desk")
    g.tick(n=100); check(s.b[0].respawn == 0 and abs(s.b[0].p.x - nx) < .1, "you wake up at home")


def maps():
    for m, name in enumerate(MAPS):
        t, gx, gy = grid(m, 0); start = {0: (0, 0), 1: (0, 0), 2: (-8.2, 0), 3: (-9.2, -1.5), 4: (-4, 0), 5: (-13, 0), 6: (-7.5, 0), 7: (-14, -2.5)}[m]
        i, j = round((start[0] - gx) / .5), round((start[1] - gy) / .5); d = [float(grid(m, 4 + k)[0][j, i]) for k in range(len(perches(m)))]
        can, home = grid(m, 1)[0] > 0, grid(m, 2)[0]
        check(all(x > 0 for x in d) and (home[can] >= 0).all() and (L.e_spots(m) > 20 or name == 'nutball'), f"{name:9} {L.e_spots(m):4} seed spots, all can reach home; perches at distance {[round(x) for x in d]}")
        if m >= 6: check(np.array_equal(t[:, ::-1], t), f"{name:9} left and right halves are equal")


def fuzz():
    for st in range(8):
        when, ticks = C.c_int(), C.c_longlong(); r = L.e_fuzz(st, 60 if st == 7 else 120, 1234, C.byref(when), C.byref(ticks))
        check(r == 0, f"{STAGES[st]:8} {ticks.value / 1e3:.0f}k ticks of button mashing" + (f": rule {r} broken at tick {when.value}" if r else ""))
    t = time.time(); n = L.e_speed(7, 40); print(f"  engine speed on the desk: {n / (time.time() - t) / 1e6:.2f}M ticks/s on one core")


PARTS = dict(physics=physics, symmetry=symmetry, determinism=determinism, rules=rules, maps=maps, fuzz=fuzz)
if __name__ == "__main__":
    if len(sys.argv) == 2:
        PARTS[sys.argv[1]](); sys.exit(check.failed > 0)
    names = sys.argv[1:] or list(PARTS); t = time.time()
    runs = [(n, subprocess.Popen([sys.executable, __file__, n], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)) for n in names]
    bad = 0
    for n, p in runs: out = p.communicate()[0]; bad += p.returncode != 0; print(n + "\n" + out, end="")
    print(f"{'FAILED' if bad else 'all passed'} in {time.time() - t:.1f} s"); sys.exit(bad > 0)
