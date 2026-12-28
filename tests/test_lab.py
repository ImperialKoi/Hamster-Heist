"""Checks the training lab (web/lab.html) in headless Chrome with made-up and real training runs.

    python tests/test_lab.py            all checks, screenshots go to tmp/lab/
    python tests/test_lab.py make       only writes the made-up runs to tmp/lab/runs/ (then: python tests/test_lab.py serve)
    python tests/test_lab.py serve      shows them at http://localhost:8011/lab.html
"""
import json, math, os, random, re, shutil, struct, sys, threading, time
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve

OUT = os.path.join(ROOT, "tmp", "lab")
RUNS = os.path.join(OUT, "runs")
NAMES = "roll edges stash climb nutball cat rival desk".split()
NEEDED = [float(x) for x in re.search(r"MASTERED\[STAGE_COUNT\] = \{([^}]*)\}", open(os.path.join(ROOT, "trainer", "train.c")).read())[1].replace("f", "").split(",")]
HEAD = "hours,round,stage,decisions,per_second,score,mastery,match_seconds,policy_loss,value_loss,kl,clipped,entropy_dir,entropy_jump,entropy_dash,lr,elo,temperature"


# ------------------------------------------------------------------------------------------------------- made-up training runs
def make_run(name, hours, plan, speed=4960, rounds=3_000_000, replays=600, ago=5, hot=0.0, seed=1):
    """Writes a run as trainer/train.c would have. plan: how many hours each lesson takes; the last one lasts until the end."""
    rnd, folder = random.Random(seed), os.path.join(RUNS, name)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(os.path.join(folder, "replays")), os.makedirs(os.path.join(folder, "brains"))
    now, rows, t, decisions = int(time.time()) - ago, [], 0.0, 0
    begin = [sum(plan[:k]) for k in range(len(plan))] + [hours]
    length = [18, 30, 40, 45, 40, 60, 60, 175]
    weight = lambda k: 1 / length[k] / (1 if k < 6 else 1.6)
    total = sum((min(begin[k + 1], hours) - begin[k]) * weight(k) for k in range(len(plan)))
    elo, played, done, noise = 700.0, 0.0, [0.0] * 8, 0.0
    while t < hours - 1e-6:
        dt = min(hours - t, (15 if t < 1 else 60) / 3600)
        t += dt
        k = max(i for i in range(len(plan)) if begin[i] < t)
        x, last = (t - begin[k]) / (begin[k + 1] - begin[k]), k == 7
        fast = speed * (1 + .03 * math.sin(t * .26) + rnd.gauss(0, .015)) * (.62 if 61 < t < 63.5 else 1)
        decisions += int(fast * dt * 3600)
        played += rounds / total * weight(k) * dt
        noise = noise * .9 + rnd.gauss(0, .012)
        m = .93 / (1 + math.exp(-7 * (x - .12) - 1)) * .9 if last else NEEDED[k] / (1 + math.exp(-13 * (x - .55))) + .02 * x
        m = min(1, max(0, m + noise * (m > .03)))
        if k == 6: aim = 760 + 620 * (1 - math.exp(-4 * x))
        else: aim = 1010 + 640 * (1 - math.exp(-3.2 * x))
        if k >= 6: elo += (aim - elo) * (.25 if last and x < .02 else .1) + rnd.gauss(0, 7)
        done[k] = m
        tries = 1.7 * math.exp(-2.4 * x) + .95
        rows.append([t, int(played), k + 1, decisions, fast, rnd.gauss(1 + 2 * x, .2), m, length[k] * (1.25 - .4 * x), -.003, .006 + .02 * math.exp(-6 * x) + abs(rnd.gauss(0, .001)),
                     .0055 + rnd.gauss(0, .0007), .06, tries, .11 + .2 * math.exp(-5 * x), .05 + .05 * math.exp(-5 * x), 10 ** rnd.uniform(-3.15, -3), elo, max(41, 66 + 7 * math.sin(t * .26 - 2) + rnd.gauss(0, .8)) + hot * (t > hours - 2)])
    with open(os.path.join(folder, "log.csv"), "w", newline="\n") as f:
        f.write(HEAD + "\n")
        for r in rows: f.write("%.4f,%d,%d,%d,%.0f,%.3f,%.3f,%.2f,%.5f,%.5f,%.5f,%.4f,%.4f,%.4f,%.4f,%.2e,%.0f,%.1f\n" % tuple(r))
    at = lambda n: next((r for r in rows if r[1] >= n), rows[-1])
    r = rows[-1]
    stages = [{"name": NAMES[k], "rounds": int(r[1] * weight(k) * (begin[k + 1] - begin[k]) / total) if k < len(plan) else 0, "mastery": round(done[k] - (.4 if k == 1 and len(plan) > 6 else 0), 3), "seconds": length[k] * .8 if k < len(plan) else 0.0,
               "fastest": round(length[k] * .38, 2) if k < len(plan) else 0.0} for k in range(8)]
    status = {"time": now, "hours": round(r[0], 4), "round": r[1], "decisions": r[3], "per_second": round(r[4]), "stage": r[2], "mastery": round(r[6], 3), "alone": .84 if r[2] == 8 else 0.0, "needed": NEEDED[r[2] - 1],
              "elo": round(r[16]), "temperature": round(r[17], 1), "threads": 4, "rules": "e9f70802c26d", "stages": stages}
    write_status(folder, status)
    # Snapshots: every 1000 rounds at first, then ever further apart, and one at the end of every lesson
    marks = {0} | {next((q[1] for q in rows if q[0] >= begin[k]), 0) for k in range(1, len(plan))}
    n = 1000
    while n < r[1]: marks.add(n); n += 1000 + n // 8
    for n in marks:
        q = at(n)
        with open(os.path.join(folder, "brains", "round-%09d.brain" % n), "wb") as f:
            f.write(struct.pack("<8s5ifqqQ", b"HHBRAIN1", 195, 256, 128, 21, q[2] - 1, q[16], n, q[3], 0xe9f70802c26d))
    with open(os.path.join(folder, "replays", "index.jsonl"), "w", newline="\n") as f:
        best = [[length[k] * 1.0, 100, 1] for k in range(8)]
        for i in range(replays):
            q = at((i + 1) * r[1] // replays)
            k, duel = q[2] - 1, q[2] > 6
            kind = "round" if i % 3 else rnd.choice(["fastest"] + (["comeback", "thriller"] if duel else []))
            foe = rnd.choice(["itself", "older version"] + ["bot"] * (kind in ("round", "fastest"))) if duel else "none"
            won = kind != "round" or rnd.random() < .5 + .5 * q[6]
            points = [1000 if won else rnd.randrange(0, 1000, 125), 0]
            if duel:
                full = 1000 if k == 6 else 3000
                points = [full, rnd.randrange(full // 5, full - 50, 50)] if kind == "fastest" else [rnd.randrange(full // 2, full, 50), rnd.randrange(full // 5, full // 2, 50)]
                if rnd.random() < .5: points.reverse()
            if kind == "fastest": best[k][0] *= .985
            if kind == "comeback": best[k][1] += 25
            if kind == "thriller": best[k][2] += 1
            why = {"round": "every so many rounds", "fastest": "fastest finish so far", "comeback": "biggest comeback so far", "thriller": "most lead changes so far"}[kind]
            winner = (0 if points[0] > points[1] else 1) if duel else 0 if won else -1
            f.write(json.dumps({"file": f"{k + 1}-{NAMES[k]}/{kind}-{q[1]:09d}.json", "round": q[1], "stage": k + 1, "why": why, "winner": winner, "seconds": round(best[k][0], 2), "points": points, "foe": foe, "side": rnd.randrange(2) if duel and foe != "itself" else 0,
                                "lead_changes": best[k][2] if duel else 0, "comeback": best[k][1] if duel else 0, "time": int(now - (r[0] - q[0]) * 3600)}, separators=(",", ":")) + "\n")
    return status


def write_status(folder, status):
    with open(os.path.join(folder, "status.tmp"), "w", newline="\n") as f: f.write(json.dumps(status, separators=(",", ":")) + "\n")
    os.replace(os.path.join(folder, "status.tmp"), os.path.join(folder, "status.json"))


def make_all():
    shutil.rmtree(RUNS, ignore_errors=True)
    os.makedirs(RUNS)
    make_run("week", 168, [.4, 2.5, 3, 9, 5, 7, 14, 200])
    make_run("lesson-4", 1.35, [.05, .12, .3, 1.6], speed=61000, rounds=41000, replays=60, ago=4000, seed=2)
    fresh = make_run("fresh", .0001, [1], rounds=0, replays=0, seed=3)
    os.remove(os.path.join(RUNS, "fresh", "log.csv")), os.remove(os.path.join(RUNS, "fresh", "replays", "index.jsonl"))
    write_status(os.path.join(RUNS, "fresh"), {**fresh, "hours": 0, "round": 0, "decisions": 0, "per_second": 0, "mastery": 0.0, "temperature": 0.0, "stages": [{"name": n, "rounds": 0, "mastery": 0.0, "seconds": 0.0, "fastest": 0.0} for n in NAMES]})


if __name__ == "__main__" and sys.argv[1:] == ["make"]:
    make_all(); sys.exit()
if __name__ == "__main__" and sys.argv[1:] == ["serve"]:
    serve.Handler.runs = RUNS
    print("http://localhost:8011/lab.html"); serve.server(8011).serve_forever()


# ------------------------------------------------------------------------------------------------------------------ the checks
def main():
    make_all()
    real = os.path.join(ROOT, "runs", "pc-test")
    if os.path.isdir(real): shutil.copytree(real, os.path.join(RUNS, "pc-test"), ignore=shutil.ignore_patterns("*.brain", "checkpoint*", "round-*.json"))
    serve.Handler.runs = RUNS
    s = serve.server(0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    bad = []

    def check(what, ok, more=""):
        print(("ok    " if ok else "FAIL  ") + what, "" if ok else more)
        if not ok: bad.append(what)
    with Browser(1600, 1000) as b:
        url = f"http://127.0.0.1:{s.server_port}/lab.html"
        for run, width in (("week", 1600), ("lesson-4", 1600), ("fresh", 1600), ("pc-test", 1600), ("week", 820), ("week", 400)):
            if not os.path.isdir(os.path.join(RUNS, run)): continue
            b.size(width, 1000)
            b.goto(f"{url}?run={run}")
            b.wait("document.fonts.status === 'loaded' && document.querySelectorAll('h1, h2').length > 2", 20)
            time.sleep(.7)
            tall = b.eval("document.documentElement.scrollHeight")
            b.size(width, min(tall, 6000))
            time.sleep(.4)
            b.shot(os.path.join(OUT, f"lab-{run}-{width}.png"))
            text = b.eval("document.body.innerText")
            check(f"{run} at {width}: nothing sticks out sideways", b.eval("scrollTo(80, 0), scrollX === 0"), b.eval("[...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth + 2).slice(0, 6).map(e => e.tagName + '.' + (e.className.baseVal ?? e.className))"))
            check(f"{run} at {width}: no broken numbers", not re.search(r"NaN|undefined|Infinity|\[object", text), re.findall(r".{0,30}(?:NaN|undefined|Infinity|\[object).{0,30}", text)[:3])
            if run == "week": check("week: names its lesson and its strength", "The desk" in text and re.search(r"1,[4-7]\d\d", text), text[:300])
        # a training that is going on: the page follows by itself
        b.size(1600, 1000)
        b.goto(f"{url}?run=week")
        b.wait("document.querySelectorAll('h2').length > 2", 20)
        time.sleep(1)
        status = json.load(open(os.path.join(RUNS, "week", "status.json")))
        write_status(os.path.join(RUNS, "week"), {**status, "round": 3_123_456, "time": int(time.time())})
        time.sleep(6.5)
        check("the page follows a running training", "3,123,456" in b.eval("document.body.innerText"))
        log = [l for l in b.log if "favicon" not in l]
        check("no script errors", not [l for l in log if "404" not in l], log[:4])
    print("pictures in tmp/lab/")
    sys.exit(1 if bad else 0)


if __name__ == "__main__" and len(sys.argv) == 1:
    main()
