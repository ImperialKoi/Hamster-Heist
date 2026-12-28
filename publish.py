"""Turns training runs into what ships with the game: eight rivals, ghosts with medals, a school career to race against, replays.

    python publish.py runs/NAME [runs/OTHER ...] [--threads 8] [--matches 40] [--quick]

Every saved brain plays against every other one on the desk; the scripted bots play along as a fixed yardstick (rookie 700 points).
Writes web/ai/ and web/replays/. The first run is the main one: its history is shown in the training lab.
"""
import csv, glob, json, math, os, random, shutil, struct, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
AI, REPLAYS = os.path.join(ROOT, "web", "ai"), os.path.join(ROOT, "web", "replays")
EXE = next((p for p in (os.path.join(ROOT, "build", n) for n in (("arena.exe", "hamster.exe") if os.name == "nt" else ("hamster-pi5", "hamster-x64"))) if os.path.exists(p)), None)
HEAD = struct.Struct("<8s5ifqqQ")
BOTS = {"bot:rookie": 700, "bot:forager": None, "bot:raider": None}

# weakest first; docs/STYLE.md. ids are the names of the portraits
CAST = [
    dict(id="crumb", name="Crumb", coat="cream", wear=None, line="Found a ball. Likes the ball."),
    dict(id="pip", name="Pip", coat="slate", wear=None, line="Counts to three. Then starts again."),
    dict(id="biscuit", name="Biscuit", coat="cocoa", wear=None, line="Never met a seed he did not like."),
    dict(id="button", name="Button", coat="cream", wear="patch_button", line="Lost one eye, found every shortcut."),
    dict(id="captain", name="Captain Fold", coat="slate", wear="hat_paper", line="Every desk is an ocean. Every seed is treasure."),
    dict(id="woolly", name="Woolly", coat="cocoa", wear="hat_beanie", line="Warm ears, cold nerves."),
    dict(id="duchess", name="The Duchess", coat="cream", wear="scarf_felt", line="Will take your walnut and say thank you."),
    dict(id="foil", name="The Foil King", coat="soot", wear="crown_foil", line="Has practised every night of his life."),
]
CAST[2]["line"] = "Never met a seed they did not like."
CAST[7]["line"] = "Has practised every single night."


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
    ids = {b["rules"] for b in brains}
    mine = tool("check", check=False).stdout
    rules = next((i for i in ids if i in mine), None)
    if not rules:
        sys.exit(f"these brains were trained for other rules ({', '.join(ids)}):\n{mine}")
    brains = [b for b in brains if b["rules"] == rules]
    hour = lambda b: next((h for n, h in hours[b["run"]] if n >= b["round"]), hours[b["run"]][-1][1])
    print(f"{len(brains)} brains, rules {rules}", flush=True)

    # ---- the ladder
    pool = [b for b in brains if b["stage"] >= 3 and b["round"] > 0]
    pool = thin(pool, 14 if quick else 30)
    table = os.path.join(ROOT, "build", "rate.json")
    tool("rate", "--out", table, "--matches", matches, "--threads", threads, *BOTS, *[b["path"] for b in pool])
    t = json.load(open(table))
    elo = strengths(t["score"], matches, {i: v for i, v in enumerate(BOTS.values()) if v})
    for i, n in enumerate(BOTS):
        print(f"  {n:12} {elo[i]:5.0f}")
    for b, e in zip(pool, elo[len(BOTS):]):
        b["elo"] = e
        print(f"  round {b['round']:9,}  stage {b['stage']}  {e:5.0f}   vs raider {t['score'][3 + pool.index(b)][2]:.0%}")
    best = max(pool, key=lambda b: b["elo"])
    low = max(420, min(b["elo"] for b in pool))
    ladder, left = [], sorted(pool, key=lambda b: b["elo"])
    for k in range(8):                                    # evenly spaced from the weakest to the best
        want = low + (best["elo"] - low) * (k / 7) ** 0.85
        rest = [b for b in left if not ladder or b["elo"] > ladder[-1]["elo"] + 12] or left
        b = best if k == 7 else min(rest, key=lambda b: abs(b["elo"] - want))
        ladder.append(b)
    shutil.rmtree(AI, ignore_errors=True)
    shutil.rmtree(REPLAYS, ignore_errors=True)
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

    # ---- ghosts: gold is how the best one usually does it, silver and bronze are slower
    stages = []
    for s in range(1, 7):
        solo = lambda b, seed, *more: json.loads(tool("solo", "--brain", b["path"], "--stage", s, "--seed", seed, *more, check=False).stdout or "{}")
        tries = []
        for seed in range(100, 106 if quick else 116):    # a night on which it does as well as usual
            r = solo(best, seed, "--tries", 16)
            if r.get("finished", 0) >= 0.6:
                tries.append((r["median"], seed))
        if not tries:
            print(f"  stage {s}: not learnt yet, no ghosts")
            continue
        tries.sort()
        gold, seed = tries[len(tries) // 2]
        able = [(b, solo(b, seed, "--tries", 24)) for b in thin([b for b in brains if b["stage"] >= s and b["round"]], 8 if quick else 16)]
        able = [(b, r) for b, r in able if r.get("finished", 0) >= 0.3]
        ghosts = []
        for medal, slower in ((1, 1.75), (2, 1.3), (3, 1.0)):
            want, name = gold * slower, ("bronze", "silver", "gold")[medal - 1]
            file = f"replays/stage{s}-{name}.json"
            b, r = (best, None) if medal == 3 else min(able, key=lambda x: abs(math.log(x[1]["median"] / want)), default=(best, None))
            heat = 1.0
            if medal < 3:                                 # fine-tune with a little clumsiness
                options = []
                for h in (0.7, 1.0, 1.4, 1.9, 2.5, 3.2):
                    q = solo(b, seed, "--tries", 24, "--heat", h)
                    if q.get("finished", 0) >= 0.25:
                        options.append((abs(math.log(q["median"] / want)), h))
                heat = min(options)[1] if options else 1.0
            r = solo(b, seed, "--tries", 40, "--heat", heat, "--why", name + " ghost", "--out", os.path.join(ROOT, "web", file))
            if not r.get("seconds"):
                continue
            ghosts.append(dict(medal=medal, round=b["round"], seconds=r["seconds"], file=file))
        ghosts.sort(key=lambda g: g["medal"])
        if [g["seconds"] for g in ghosts] != sorted((g["seconds"] for g in ghosts), reverse=True):
            print(f"  stage {s}: order of ghosts {ghosts}")
        stages.append(dict(stage=s, seed=seed, ghosts=ghosts))
        print(f"  stage {s} seed {seed}: " + ", ".join(f"{g['seconds']} s (round {g['round']:,})" for g in ghosts))
    write(os.path.join(AI, "medals.json"), dict(stages=stages))

    # ---- replays worth watching
    shelf = []
    def put(run, q, title):
        src = os.path.join(ROOT, run, "replays", q["file"])
        if any(x["src"] == src for x in shelf) or not os.path.exists(src):
            return
        name = f"replays/{len(shelf) + 1:02d}-{'-'.join(''.join(c if c.isalnum() else ' ' for c in title.lower()).split())}.json"
        shutil.copy(src, os.path.join(ROOT, "web", name))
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
    size = sum(os.path.getsize(p) for d in (AI, REPLAYS) for p in glob.glob(d + "/**/*", recursive=True) if os.path.isfile(p))
    print(f"web/ai and web/replays: {size / 1e6:.1f} MB, {len(shelf)} replays")


def write(path, data):
    with open(path, "w", encoding="utf8", newline="\n") as f:
        json.dump(data, f, indent=1)


if __name__ == "__main__":
    main()
