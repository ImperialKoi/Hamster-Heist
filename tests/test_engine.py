"""Rules, physics, fairness and robustness of the engine.   python tests/test_engine.py [part ...]
Every part runs in its own process, so they all run at once."""
import subprocess, sys, time
from eng import *

RIVAL, DESK = 6, 7
NEED = 20, 5, 2  # the list on the desk
rnd = np.random.default_rng(1)


def check(ok, what):
    print(("  ok    " if ok else "  FAIL  ") + what, flush=True)
    if not ok: check.failed += 1
check.failed = 0


E, N = DIR(1), DIR(5)  # east, north


def physics():
    g = Game(0); g.clear(); g.place(0, -7, 0); g.tick(n=20)
    g.tick(E, n=100); v = g.s.b[0].v.x; check(8.2 < v < 9.05, f"top speed {v:.2f}")
    g.place(0, 0, 0); g.tick(n=20); z0 = g.s.b[0].p.z; top = 0
    for t in range(60): g.tick(JUMP if t == 0 else 0); top = max(top, g.s.b[0].p.z - z0)
    check(1.2 < top < 1.45, f"jump height {top:.2f}")
    g.place(0, 0, 0); g.tick(n=120); a = g.s.b[0].p.z; g.tick(n=60); check(abs(g.s.b[0].p.z - a) < 1e-5 and abs(g.s.b[0].v.x) < 1e-4, "a resting ball rests")
    # A dash: nothing for 0.25 s, then 4 units in 0.25 s, then back to a normal speed.
    g.place(0, -7, 0); g.tick(n=20); x0 = g.s.b[0].p.x; g.tick(E | DASH); g.tick(E, n=14); x1 = g.s.b[0].p.x; g.tick(E, n=16); x2 = g.s.b[0].p.x; g.tick(E, n=8); v = g.s.b[0].v.x
    check(x1 - x0 < .1 and 3.7 < x2 - x1 < 4.4 and v < 7.5, f"dash: rev-up moves {x1 - x0:.2f}, dash {x2 - x1:.2f}, speed afterwards {v:.1f}")
    # No trick may make you much faster than rolling, whatever you carry.
    def travel(load, dist, trick):
        g = Game(DESK); g.clear(); g.s.cat_t = 30000; g.s.nut.live = 0; g.s.nut.back = 30000; g.s.b[1].respawn = 30000; g.place(0, -14.5, -10.3, seeds=load); g.tick(n=10); b = g.s.b[0]; t = 0
        while b.p.x < -14.5 + dist and t < 900: g.tick(E | trick(b, t)); t += 1
        return t / 60
    tricks = {"hopping": lambda b, t: JUMP, "dashing": lambda b, t: DASH, "dashing and hopping": lambda b, t: DASH | JUMP, "dashing in the air": lambda b, t: JUMP | (DASH if not b.on_ground else 0),
              "hopping mid-dash": lambda b, t: DASH | (JUMP if 8 < b.dash_t < 22 else 0), "hopping into the skid": lambda b, t: DASH | (JUMP if 8 < b.dash_t < 12 else 0)}
    for load in (0, 4, 8):
        roll = [travel(load, d, lambda b, t: 0) for d in (15, 29)]
        gain = {k: max(r / travel(load, d, f) - 1 for r, d in zip(roll, (15, 29))) for k, f in tricks.items()}; k = max(gain, key=gain.get)
        check(gain[k] < .25, f"load {load}: 29 units take {roll[1]:.1f} s; best trick is {k}, {gain[k] * 100:+.0f} %")
    # Gumdrops must carry a ball onto the pots next to them, whether you creep or race into them.
    for v in (3, 5, 9):
        best = 0
        for x in np.arange(5.6, 7.6, .1):
            g = Game(DESK); g.clear(); g.s.nut.live = 0; g.s.nut.back = 30000; g.s.cat_t = 30000; d = np.array([10 - x, 8.4 - 6.2]); d = d / np.hypot(*d); g.place(0, x, 6.2, vx=v * d[0], vy=v * d[1]); a = int(round(np.arctan2(d[1], d[0]) / 2 / np.pi * 256)) % 256
            for t in range(110):
                g.tick(MOVE | a)
                if g.s.b[0].p.z > 2.8 and g.s.b[0].on_ground == COYOTE: best += 1; break
        check(best > 3, f"a gumdrop gets you onto the pot at speed {v} from {best} of 20 lines")


def symmetry():
    """Mirrored positions and mirrored buttons must give mirrored matches: no side of the desk may have an edge."""
    def m(a): return (a & ~255) | (128 - (a & 255)) % 256
    for st in (RIVAL, DESK):
        worst, bad, n = 0.0, 0, 150
        for k in range(n):
            g = Game(st, k); g.clear(); s = g.s; s.cat_t = 30000
            if st == DESK: s.nut.p.x = 0; s.nut.p.y = rnd.uniform(-7, 2)
            x, y = rnd.uniform(-9, -1.2), rnd.uniform(-7, 3.5) if st == DESK else rnd.uniform(-6, 6)
            g.place(0, x, y, 0.6); g.place(1, -x, y, 0.6); d = 0.0
            for t in range(48):
                a = int(rnd.integers(0, 256)) | (MOVE if rnd.random() < .9 else 0) | (JUMP if rnd.random() < .1 else 0) | (DASH if rnd.random() < .15 else 0)
                if rnd.random() < .5: a = (a & ~255) | MOVE  # towards each other
                g.tick(a, m(a), 5); p, q = s.b[0], s.b[1]
                if p.respawn or q.respawn: d = max(d, float(abs(p.respawn - q.respawn))); continue
                d = max(d, abs(p.p.x + q.p.x), abs(p.p.y - q.p.y), abs(p.p.z - q.p.z), abs(s.nut.p.x) if st == DESK and s.nut.live else 0)
            worst = max(worst, d); bad += d > 0.02
        check(bad == 0, f"{STAGES[st]}: {n} mirrored duels, {bad} drifted apart (worst {worst:.4f})")


def determinism():
    for st in range(8):
        acts = rnd.integers(0, 2048, (400, 2)); a, b, other = Game(st, 7), Game(st, 7), Game(st, 8)
        for x, y in acts.tolist(): a.tick(x, y, 5); other.tick(y, x, 5)
        for x, y in acts.tolist(): b.tick(x, y, 5)
        check(a.hash == b.hash and a.hash != other.hash, f"{STAGES[st]}: same seed and buttons, same match")
    # Everyone gets the same drops, so a ghost and a player race for the same seeds. In a duel each heap comes twice, mirrored.
    def drops(st, acts, n=12):
        g = Game(st, 5); out = [tuple(round(g.s.heap[0].x, 3) for _ in range(1))]; last = g.s.n_drops; out = []
        for a in acts:
            g.tick(int(a), 0)
            for i, it in enumerate(g.s.item):
                if it.kind == 1 and it.wake <= 1: it.kind = 0  # eaten at once
            if g.s.n_drops != last: last = g.s.n_drops; out.append((round(g.s.heap[0].x, 3), round(g.s.heap[0].y, 3)))
        return out[:n]
    a, b = drops(2, rnd.integers(0, 2048, 1500)), drops(2, np.zeros(1500)); check(len(a) > 6 and a == b, f"stash: the same {len(a)} drops whatever you do")
    d = drops(DESK, np.zeros(1500)); d = d[0::2], d[1::2]; check(len(d[1]) > 3 and all(abs(x[0] + y[0]) < 1e-3 and x[1] == y[1] for x, y in zip(*d)), "desk: heaps come in mirrored pairs")


def rules():
    g = Game(DESK); s = g.s; g.clear(); s.cat_t = 30000; me, him = s.b
    nx, ny = -14, -2.5
    g.place(0, 0, -6); g.place(1, 8, -6)
    for k in range(10): g.put(k, SEED, 0, -6)
    g.tick(n=3); check(g.weight() == 8, "cheeks hold eight seeds")
    g.clear(); g.place(0, 0, -6, seeds=7); g.put(0, BERRY, 0, -6); g.tick(n=3); check(me.cheeks[1] == 0, "a berry needs room for two")
    g.clear(); me.stored[SEED] = NEED[SEED] - 2; g.place(0, 0, -6)
    for k in range(6): g.put(k, SEED, 0, -6)
    g.tick(n=3); check(me.cheeks[0] == 2, "you only pick up what your list still needs"); me.stored[SEED] = 0
    g.clear(); g.place(0, nx, ny, seeds=5, berries=1); ev = g.tick(n=60)
    check(me.stored[SEED] == 5 and me.stored[BERRY] == 1 and g.weight() == 0, "the nest stores everything within a second")
    check([e[2] for e in ev if e[0] == "STORE"][0] == BERRY, "berries first")
    # Raids
    me.stored[SEED] = me.stored[BERRY] = me.stored[NUT] = 0; him.stored[SEED], him.stored[BERRY] = 4, 0; g.place(0, 14, ny); g.place(1, 0, -8); g.tick(n=100)
    check(not him.open and g.weight() == 0, "four seeds ahead: the nest stays shut")
    him.stored[SEED], him.stored[BERRY] = 9, 1; ev = g.tick(n=400)
    check(("OPEN", 1, 1) in ev and me.cheeks[1] == 1 and me.cheeks[0] == 6 and g.fullness(1) == 150, "650 points ahead: it opens, and a thief can fill its cheeks, berries first")
    g.place(0, 14, ny); ev = g.tick(n=200); check(("OPEN", 1, 0) in ev and g.weight() == 3 and g.fullness(1) == 0, "once the pantries are level it shuts again")
    g.place(0, 0, -6); g.place(1, 6, -6); me.stored[SEED] = him.stored[SEED] = 5
    # Walnut
    g = Game(DESK); s = g.s; g.clear(); s.cat_t = 30000; me, him = s.b
    g.place(0, 0, -8); g.place(1, 5, -8); s.nut.p = V3(nx + .4, ny, .72); s.nut.v = V3(0, 0, 0); g.tick(n=3)
    check(me.stored[NUT] == 1 and not s.nut.live, "a walnut in the nest is stored")
    g.tick(n=250); check(s.nut.live == 1 and abs(s.nut.p.x) < .1, "another one appears for the rival")
    s.nut.p = V3(nx + .4, ny, .72); me.stored[NUT] = NEED[NUT]; g.tick(n=3); check(me.stored[NUT] == NEED[NUT] and not s.nut.live, "a full pantry takes no second walnut")
    s.nut.live = 1; s.nut.p = V3(0, -20, 0); g.tick(n=200); check(s.nut.live == 1 and abs(s.nut.p.y - ny) < .2, "a walnut that falls off comes back to the middle")
    # Dashes
    def ram(dash, seeds=7, back=False):
        g = Game(RIVAL); g.clear(); g.place(0, -5, -5); g.place(1, -1, -5, seeds=seeds); g.tick(n=10); ev = []
        for t in range(70): ev += g.tick(E | (DASH if dash else 0), (DIR(9) | DASH) if back else 0)
        return seeds - g.weight(1), ev, g
    lost, ev, g = ram(True); check(lost == 4 and ("RAM", 0, 7) in ev and g.s.b[1].p.x > 1.5, f"a dash knocks {lost} of 7 seeds out and the victim away")
    lost, ev, _ = ram(False); check(lost == 0 and any(e[0] == "BUMP" for e in ev), "just rolling into someone costs nothing")
    lost, ev, _ = ram(True, back=True); check(lost == 0 and any(e[0] == "CLASH" for e in ev), "two dashes cancel out")
    # Cat: rolling on gets you hit; braking, turning or starting to run 0.35 s after the shadow stops saves you.
    def cat(load, before, after):
        g = Game(DESK); s = g.s; g.clear(); s.nut.live = 0; s.nut.back = 30000; s.b[1].respawn = 30000; g.place(0, -11 if before else 0, -4, seeds=load); g.tick(n=5); s.cat_t = 1; ev = []; locked = -1
        for t in range(150):
            e = g.tick(after if locked >= 0 and t - locked > 21 else before); ev += e
            if any(x[0] == "CAT_LOCK" for x in e): locked = t
        return any(x[0] == "CAT_HIT" for x in ev), ev
    for load in (0, 4, 8):
        hit = cat(load, E, E)[0], cat(load, E, DIR(9))[0], cat(load, E, DIR(13))[0], cat(load, 0, 0)[0], cat(load, 0, N)[0]
        check(hit == (True, False, False, True, False), f"cat, load {load}, hit when rolling on {hit[0]}, turning back {hit[1]}, swerving {hit[2]}, sitting still {hit[3]}, running off {hit[4]}")
    check(("SPILL", 0, 8) in cat(8, 0, 0)[1], "and everything in your cheeks falls out")
    # Winning
    g = Game(DESK); s = g.s; g.clear(); s.b[1].stored[SEED], s.b[1].stored[BERRY], s.b[1].stored[NUT] = NEED[SEED], NEED[BERRY] - 1, NEED[NUT]; g.place(1, 14, -2.5, berries=1); g.tick(n=30)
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
