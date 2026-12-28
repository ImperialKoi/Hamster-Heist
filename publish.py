"""Turns training runs into what ships with the game: eight rivals, ghosts with medals, a school career to race against, replays.

    python publish.py runs/NAME [runs/OTHER ...] [--threads 8] [--matches 40] [--quick] [--force]

About 30 saved brains play against each other on the desk; the scripted bots play along as a fixed yardstick, and so does the
champion that is in the game now. Only if the new one is stronger (or with --force) are web/ai/ and web/replays/ replaced.
The first run is the main one: its history is shown in the training lab. The Raspberry Pi does this once a day (pi/rivals.sh).
"""
import csv, glob, json, math, os, random, shutil, struct, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
WEB, NEW = os.path.join(ROOT, "web"), os.path.join(ROOT, "web", ".new")   # everything is written to NEW first
AI, REPLAYS = os.path.join(NEW, "ai"), os.path.join(NEW, "replays")
EXE = next((p for n in (("arena.exe", "hamster.exe") if os.name == "nt" else ("hamster-pi5", "hamster-x64")) for p in (os.path.join(ROOT, "build", n), os.path.join(ROOT, n)) if os.path.exists(p)), None)
HEAD = struct.Struct("<8s5ifqqQ")
BOTS = {"bot:rookie": 700, "bot:forager": 1000, "bot:raider": 1240}   # the same yardstick as in trainer/train.c

# weakest first; docs/STYLE.md. ids are the names of the portraits
CAST = [
    dict(id="crumb", name="Crumb", coat="cream", wear=None, line="Found a ball. Likes the ball."),
    dict(id="pip", name="Pip", coat="slate", wear=None, line="Counts to three. Then starts again."),
    dict(id="biscuit", name="Biscuit", coat="cocoa", wear=None, line="Never met a seed they did not like."),
    dict(id="button", name="Button", coat="cream", wear="patch_button", line="Lost one eye, found every shortcut."),
    dict(id="captain", name="Captain Fold", coat="slate", wear="hat_paper", line="Every desk is an ocean."),
    dict(id="woolly", name="Woolly", coat="cocoa", wear="hat_beanie", line="Warm ears, cold nerves."),
    dict(id="duchess", name="The Duchess", coat="cream", wear="scarf_felt", line="Takes your walnut, says thank you."),
    dict(id="foil", name="The Foil King", coat="soot", wear="crown_foil", line="Has practised every single night."),
]


def tool(*a, check=True):
    r = subprocess.run([EXE, *map(str, a)], capture_output=True, text=True, cwd=ROOT)
    if check and r.returncode:
        sys.exit(f"{os.path.basename(EXE)} {' '.join(map(str, a))}\n{r.stdout}{r.stderr}")
    return r


def head(path):
    with open(path, "rb") as f:
        m, obs, h1, h2, lo, stage, elo, rnd, dec, rules = HEAD.unpack(f.read(HEAD.size))
    return dict(path=path, stage=stage + 1, elo=elo, round=rnd, decisions=dec, rules=f"{rules:012x}")


def thin(a, n):
    """n of them, evenly spread, always with the first and the last"""
    return a if len(a) <= n else [a[round(i * (len(a) - 1) / (n - 1))] for i in range(n)]


def candidates(brains, n):
    """Some beginners, all strengths of the whole game evenly, and the newest ones"""
    done = [b for b in brains if b["stage"] == 8]
    pick = thin([b for b in brains if 3 <= b["stage"] < 8 and b["round"]], max(3, n // 6)) + done[-max(4, n // 5):]
    left = [b for b in done if b not in pick]
    if left:
        low, high = min(b["elo"] for b in left), max(b["elo"] for b in left)
        for i in range(n - len(pick)):
            if left:
                b = min(left, key=lambda b: abs(b["elo"] - (low + (high - low) * i / max(1, n - len(pick) - 1))))
                pick.append(b), left.remove(b)
    return sorted(pick, key=lambda b: (b["run"], b["round"]))


def strengths(score, matches, anchor):
    """Elo points from a table of results (Bradley-Terry). anchor: {index: points}"""
    n, k = len(score), math.log(10) / 400
    r = [0.0] * n
    for _ in range(4000):
        worst = 0
        for i in range(n):
            g = h = 0.0
            for j in range(n):
                if i != j:
                    p = 1 / (1 + math.exp(-k * (r[i] - r[j])))
                    s = (score[i][j] * matches + 0.5) / (matches + 1)  # half a match drawn against everybody: nobody is infinitely good
                    g += (s - p) * k
                    h += p * (1 - p) * k * k
            d = max(-60, min(60, g / (h + 1e-9)))
            r[i] += d * 0.7
            worst = max(worst, abs(d))
        if worst < 0.05:
            break
    shift = sum(v - r[i] for i, v in anchor.items()) / len(anchor)
    return [x + shift for x in r]


def main():
    a = sys.argv[1:]
    opt = lambda k, d: int(a[a.index(k) + 1]) if k in a else d
    threads, quick = opt("--threads", 8), "--quick" in a
    matches = opt("--matches", 16 if quick else 40)
    runs = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] not in ("--threads", "--matches"))]
    if not runs or not EXE:
        sys.exit(__doc__ if EXE else "build the trainer first: python build.py")
    hours, brains = {}, []
    for r in runs:
        for row in csv.DictReader(open(os.path.join(ROOT, r, "log.csv"), encoding="utf8")):
            hours.setdefault(r, []).append((int(row["round"]), float(row["hours"])))
        for p in sorted(glob.glob(os.path.join(ROOT, r, "brains", "*.brain"))):
            brains.append(dict(head(p), run=r))
    brains.sort(key=lambda b: (runs.index(b["run"]), b["round"]))
    brains = [b for i, b in enumerate(brains) if not i or (b["run"], b["round"]) != (brains[i - 1]["run"], brains[i - 1]["round"])]   # latest.brain may be a copy
    ids = {b["rules"] for b in brains}
    mine = tool("check", check=False).stdout
    rules = next((i for i in ids if i in mine), None)
    if not rules:
        sys.exit(f"these brains were trained for other rules ({', '.join(ids)}):\n{mine}")
    brains = [b for b in brains if b["rules"] == rules]
    hour = lambda b: next((h for n, h in hours[b["run"]] if n >= b["round"]), hours[b["run"]][-1][1])
    print(f"{len(brains)} brains, rules {rules}", flush=True)

    # ---- the ladder
    if not any(b["stage"] == 8 for b in brains):
        sys.exit("This training has not reached the last lesson yet, so there is nobody to play the whole game against. Try again later.")
    pool = candidates(brains, 14 if quick else 30)
    king = next((os.path.join(WEB, r["brain"]) for r in (read(os.path.join(WEB, "ai", "ladder.json")) or {"rivals": []})["rivals"][-1:]), None)
    if king and os.path.exists(king) and head(king)["rules"] == rules and not any(open(b["path"], "rb").read() == open(king, "rb").read() for b in pool):
        pool.append(dict(head(king), run="in the game now", king=True))
    shutil.rmtree(NEW, ignore_errors=True)
    os.makedirs(NEW)
    table = os.path.join(NEW, "rate.json")
    tool("rate", "--out", table, "--matches", matches, "--threads", threads, *BOTS, *[b["path"] for b in pool])
    t = json.load(open(table))
    elo = strengths(t["score"], matches, {i: v for i, v in enumerate(BOTS.values()) if v})
    for i, n in enumerate(BOTS):
        print(f"  {n:12} {elo[i]:5.0f}")
    for b, e in zip(pool, elo[len(BOTS):]):
        b["elo"] = e
        print(f"  round {b['round']:9,}  stage {b['stage']}  {e:5.0f}   vs raider {t['score'][3 + pool.index(b)][2]:.0%}{'   (in the game now)' if b.get('king') else ''}")
    king = next((b for b in pool if b.get("king")), None)
    pool = [b for b in pool if b is not king]
    best = max(pool, key=lambda b: b["elo"])
    if king and best["elo"] < king["elo"] + 10 and "--force" not in a:
        shutil.rmtree(NEW, ignore_errors=True)
        sys.exit(f"The rivals in the game stay: the best new one has {best['elo']:.0f} points, their champion {king['elo']:.0f}.")
    low = max(420, min(b["elo"] for b in pool))
    ladder, left = [], sorted(pool, key=lambda b: b["elo"])
    for k in range(8):                                    # evenly spaced from the weakest to the best
        want = low + (best["elo"] - low) * k / 7
        rest = [b for b in left if not ladder or b["elo"] > ladder[-1]["elo"] + 12] or left
        older = [b for b in rest if b["round"] < best["round"] and (not ladder or b["round"] > ladder[-1]["round"])]   # stronger should also mean older
        b = min(older or rest, key=lambda b: abs(b["elo"] - want))
        if k == 7:
            b = best
        elif older and abs(b["elo"] - want) > 90:
            b = min(rest, key=lambda b: abs(b["elo"] - want))
        ladder.append(b)
    os.makedirs(os.path.join(AI, "history"))
    os.makedirs(REPLAYS)
    rivals = []
    for k, (c, b) in enumerate(zip(CAST, ladder)):
        shutil.copy(b["path"], os.path.join(AI, c["id"] + ".brain"))
        rivals.append(dict(rung=k + 1, **c, brain=f"ai/{c['id']}.brain", elo=round(b["elo"]), round=b["round"], hours=round(hour(b), 2), heat=1.0))
        print(f"  {k + 1} {c['name']:14} round {b['round']:9,}  {b['elo']:5.0f}")
    write(os.path.join(AI, "ladder.json"), dict(rules=rules, rivals=rivals))

    # ---- a school career: untrained, a little practice, more and more
    main_run = [b for b in brains if b["run"] == runs[0]]
    career = [main_run[0]]
    for n in (1000, 5000, 20000, 60000):
        b = min(main_run, key=lambda b: abs(b["round"] - n))
        if b["round"] > career[-1]["round"]:
            career.append(b)
    if best["run"] == runs[0] and best["round"] > career[-1]["round"] * 1.3:
        career.append(best)
    out = []
    for i, b in enumerate(career):
        shutil.copy(b["path"], os.path.join(AI, f"evo-{i + 1}.brain"))
        out.append(dict(round=max(1, b["round"]), hours=round(hour(b), 2), brain=f"ai/evo-{i + 1}.brain"))
    write(os.path.join(AI, "evolution.json"), dict(brains=out))

    # ---- ghosts: gold is how the age that masters a lesson best usually does it, silver and bronze are slower
    stages = []
    for s in range(1, 7):
        solo = lambda b, seed, *more: json.loads(tool("solo", "--brain", b["path"], "--stage", s, "--seed", seed, *more, check=False).stdout or "{}")
        def grade(b, seeds, tries):                       # (share of finished tries, usual time)
            r = [solo(b, seed, "--tries", tries) for seed in seeds]
            ok = [q for q in r if q.get("finished")]
            return sum(q.get("finished", 0) for q in r) / len(r), sum(q["median"] for q in ok) / len(ok) if ok else 999
        crowd = thin([b for b in brains if b["stage"] >= s and b["round"]], 6 if quick else 12)
        crowd += [best] * (best not in crowd)
        marks = {id(b): grade(b, (100, 107), 8 if quick else 16) for b in crowd}
        sure = [b for b in crowd if marks[id(b)][0] >= 0.75]
        master = min(sure, key=lambda b: marks[id(b)][1]) if sure else max(crowd, key=lambda b: marks[id(b)][0])
        if marks[id(master)][0] < 0.3:
            print(f"  stage {s}: not learnt yet, no ghosts")
            continue
        nights = [(r["median"], seed) for seed in range(100, 106 if quick else 114) for r in [solo(master, seed, "--tries", 16)] if r.get("finished", 0) >= 0.5]
        nights.sort()
        gold, seed = nights[len(nights) // 2] if nights else (marks[id(master)][1], 100)   # neither an easy night nor a hard one
        able = [(b, r) for b in crowd for r in [solo(b, seed, "--tries", 24)] if r.get("finished", 0) >= 0.3]
        ghosts, before = [], 0
        for medal, slower in ((3, 1.0), (2, 1.3), (1, 1.75)):
            want, name = gold * slower, ("bronze", "silver", "gold")[medal - 1]
            file = f"replays/stage{s}-{name}.json"
            b, options = master, [(0, 1.0)]
            if medal < 3 and able:
                b = min(able, key=lambda x: abs(math.log(x[1]["median"] / want)))[0]
                options = []
                for h in (0.7, 1.0, 1.5, 2.2, 3.2, 4.5):  # fine-tune with a little clumsiness
                    q = solo(b, seed, "--tries", 24, "--heat", h)
                    if q.get("finished", 0) >= 0.2:
                        options.append((abs(math.log(q["median"] / want)), h))
            heat, best_try = min(options, default=(0, 1.0))[1], None
            for pick in (0.5, 0.7, 0.85, 1.0):            # slower tries of the same brain, until it is clearly behind the next better ghost
                r = solo(b, seed, "--tries", 40, "--heat", heat, "--pick", pick, "--why", name + " ghost", "--out", os.path.join(NEW, file))
                if r.get("seconds"):
                    best_try = dict(medal=medal, round=b["round"], seconds=r["seconds"], file=file)
                    if r["seconds"] > before * 1.12:
                        break
            if best_try:
                ghosts.append(best_try)
                before = best_try["seconds"]
        ghosts.sort(key=lambda g: g["medal"])
        stages.append(dict(stage=s, seed=seed, ghosts=ghosts))
        print(f"  stage {s} seed {seed}: " + ", ".join(f"{g['seconds']} s (round {g['round']:,})" for g in ghosts), flush=True)
    write(os.path.join(AI, "medals.json"), dict(stages=stages))

    # ---- replays worth watching
    shelf = []
    def put(run, q, title):
        src = os.path.join(ROOT, run, "replays", q["file"])
        if any(x["src"] == src for x in shelf) or not os.path.exists(src):
            return
        name = f"replays/{len(shelf) + 1:02d}-{'-'.join(''.join(c if c.isalnum() else ' ' for c in title.lower()).split())}.json"
        shutil.copy(src, os.path.join(NEW, name))
        shelf.append(dict(src=src, file=name, title=title, **{k: q[k] for k in ("stage", "round", "why", "seconds", "points", "winner", "lead_changes", "comeback")}))
    for run in runs:
        lines = [json.loads(l) for l in open(os.path.join(ROOT, run, "replays", "index.jsonl"), encoding="utf8") if l.strip()]
        full = [q for q in lines if q["stage"] == 8]
        if run == runs[0]:
            duels = [q for q in full if q["foe"] in ("itself", "older version")]
            for key, title in ((lambda q: q["comeback"], "Biggest comeback"), (lambda q: q["lead_changes"], "Most changes of the lead"), (lambda q: max(q["points"]) - q["seconds"], "The fullest pantry"), (lambda q: q["round"], "The latest night")):
                if duels:
                    put(run, max((q for q in duels if q["winner"] >= 0), key=key, default=duels[-1]), title)
            if lines:
                put(run, lines[0], "The very first night")
            for s, name in enumerate(("Roll", "Edges", "Stash", "Climb", "Nutball", "The cat", "Cookie tin"), 1):
                quick_ones = [q for q in lines if q["stage"] == s and q["winner"] >= 0 and q["why"].startswith("fast")]
                if quick_ones:
                    put(run, min(quick_ones, key=lambda q: q["seconds"]), f"Record: {name}")
    for q in shelf:
        q.pop("src")
    write(os.path.join(REPLAYS, "index.json"), shelf)
    for f in ("status.json", "log.csv"):
        shutil.copy(os.path.join(ROOT, runs[0], f), os.path.join(AI, "history", f))
    for d in ("ai", "replays"):                           # now swap: whoever plays at this moment notices nothing
        old = os.path.join(WEB, d)
        if os.path.exists(old):
            os.replace(old, os.path.join(NEW, d + "-old"))
        os.replace(os.path.join(NEW, d), old)
    shutil.rmtree(NEW, ignore_errors=True)
    size = sum(os.path.getsize(p) for d in (os.path.join(WEB, "ai"), os.path.join(WEB, "replays")) for p in glob.glob(d + "/**/*", recursive=True) if os.path.isfile(p))
    print(f"web/ai and web/replays: {size / 1e6:.1f} MB, {len(shelf)} replays")
    print(f"New rivals in the game. The champion is from round {best['round']:,} and has {best['elo']:.0f} points" + (f", {abs(best['elo'] - king['elo']):.0f} {'more' if best['elo'] >= king['elo'] else 'fewer'} than the one before." if king else "."))


def read(path):
    try:
        with open(path, encoding="utf8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write(path, data):
    with open(path, "w", encoding="utf8", newline="\n") as f:
        json.dump(data, f, indent=1)


if __name__ == "__main__":
    main()
