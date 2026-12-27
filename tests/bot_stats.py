"""How matches play out between scripted bots, stage by stage: a quick feel for pace and balance.   python tests/bot_stats.py [matches]"""
import sys, time
from eng import *
SECONDS = [30, 45, 60, 60, 60, 75, 90, 180]
KEYS = "spilled stolen raided falls knockoffs rams cat_hits nut_hits best_haul store_seed store_berry store_nut".split()


def show(st, a, b=0, n=60):
    t = time.time(); m = matches(st, a, b, n); dt = time.time() - t
    s, tot, two = m[:, 5] / 60, m[:, 12:12 + len(TOT)], st >= 6
    parts = 3 if st == 7 else 2 if st == 5 else 1
    out = f"{STAGES[st]:8}{BOTS[a]:>8}{' v ' + BOTS[b] if two else '':11} pantry {m[:, 0].mean() / 10 / parts:4.0f}%{f' v {m[:, 1].mean() / 10 / parts:3.0f}%' if two else ''}  finished {np.mean(m[:, 5] < SECONDS[st] * 60) * 100:3.0f}%  {s.mean():5.1f} s | "
    out += " ".join(f"{k} {tot[:, TOT.index(k)].mean():.1f}" for k in KEYS if tot[:, TOT.index(k)].mean() > .04)
    if two: out += f" | wins {np.mean(m[:, 2] == 0) * 100:.0f}/{np.mean(m[:, 2] == 1) * 100:.0f}% draws {np.mean(m[:, 2] < 0) * 100:.0f}% lead changes {m[:, 3].mean():.1f} meetings {m[:, 4].mean():.1f}"
    print(out + f"  [{m[:, 5].sum() / dt / 1e6:.2f}M ticks/s]", flush=True)


if __name__ == "__main__":
    import subprocess
    if len(sys.argv) > 2: show(*map(int, sys.argv[1:5])); sys.exit()
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    jobs = [(st, 2, 0) for st in range(6)] + [(6, a, b) for a, b in ((2, 2), (3, 2), (4, 2))] + [(7, a, b) for a, b in ((2, 2), (3, 2), (4, 2), (3, 4), (1, 2))]
    for p in [subprocess.Popen([sys.executable, __file__, *map(str, j), str(n)], stdout=subprocess.PIPE, text=True) for j in jobs]: print(p.communicate()[0], end="")
