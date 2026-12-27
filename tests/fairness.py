"""Is the game fair? The same bot on both sides must win equally often.   python tests/fairness.py [matches]"""
import sys
from eng import *
n = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
bad = 0
for st in (6, 7):
    for k in (2, 3):
        m = matches(st, k, k, n if st == 6 else n // 2, seed=1000)
        a, b = np.sum(m[:, 2] == 0), np.sum(m[:, 2] == 1); z = (a - b) / np.sqrt(a + b); bad |= abs(z) > 3.5
        T = m[:, 12:]; d = {t: round(float(T[:, i].mean() - T[:, len(TOT) + i].mean()), 2) for i, t in enumerate(TOT) if abs(T[:, i].mean() - T[:, len(TOT) + i].mean()) > .08}
        print(f"{STAGES[st]:6} {BOTS[k]:8} left {a} right {b} draws {np.sum(m[:, 2] < 0)}  z = {z:+.1f}  left minus right: {d}")
print("UNFAIR" if bad else "fair")
