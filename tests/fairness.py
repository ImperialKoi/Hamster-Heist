"""Is the game fair? The same bot on both sides must win equally often.   python tests/fairness.py [matches]
Every pairing runs in its own process."""
import subprocess, sys
from eng import *


def one(st, k, n, seed):
    m = matches(st, k, k, n, seed)
    a, b = np.sum(m[:, 2] == 0), np.sum(m[:, 2] == 1); z = (a - b) / np.sqrt(a + b)
    print(a, b, z)


if __name__ == "__main__":
    if len(sys.argv) > 2: one(*map(int, sys.argv[1:])); sys.exit()
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    jobs = [(st, k, part) for st in (6, 7) for k in (2, 3) for part in range(2)]
    runs = [(j, subprocess.Popen([sys.executable, __file__, str(j[0]), str(j[1]), str(n // 2), str(1000 + 100000 * j[2])], stdout=subprocess.PIPE, text=True)) for j in jobs]
    tally = {}
    for (st, k, _), p in runs:
        a, b, _ = p.communicate()[0].split(); t = tally.setdefault((st, k), [0, 0]); t[0] += int(a); t[1] += int(b)
    bad = 0
    for (st, k), (a, b) in tally.items():
        z = (a - b) / (a + b) ** .5; bad += abs(z) > 3.5; print(f"{STAGES[st]:6} {BOTS[k]:8} left {a} right {b}  z = {z:+.1f}")
    print("UNFAIR" if bad else "fair"); sys.exit(bad > 0)
