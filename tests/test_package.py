"""Checks the packages for the Raspberry Pi and Kaggle: complete, right line ends, runnable, and the start scripts work with a pretend trainer.

    python tests/test_package.py [--no-build]

The scripts run in Git Bash here. What only a real Pi can show (heat, systemd, the web page in the network) is not tested.
"""
import json, os, re, shutil, struct, subprocess, sys, tarfile, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
PY = sys.executable
bad = []


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what, "" if ok else more)
    if not ok: bad.append(what)


r = subprocess.run([PY, "package.py", *[a for a in sys.argv[1:] if a == "--no-build"]], cwd=ROOT, capture_output=True, text=True)
check("package.py runs", r.returncode == 0 and "WARNING" not in r.stdout, r.stdout + r.stderr)
print(r.stdout.strip())
rules = re.search(r"rules ([0-9a-f]{12})", r.stdout)[1]

with tarfile.open(os.path.join(ROOT, "dist", "hamster-heist-pi.tar.gz")) as t:
    files = {m.name.split("/", 1)[1]: m for m in t.getmembers()}
    data = lambda n: t.extractfile(files[n]).read()
    need = "train.sh stop.sh status.sh rivals.sh autostart.sh export.sh import.sh common.sh README.txt rules.txt hamster-pi5 serve.py publish.py web/index.html web/lab.html web/engine.wasm web/js/main.js web/ai/ladder.json web/replays/index.json web/assets/hamster.glb web/assets/maps/desk.json".split()
    check("the Pi package has everything", all(n in files for n in need), [n for n in need if n not in files])
    check("nothing that does not belong there", not [n for n in files if re.search(r"dev/|__pycache__|runs/|\.blend|checkpoint", n)], [n for n in files if re.search(r"dev/|__pycache__|runs/", n)][:5])
    check("scripts have Unix line ends and may run", all(b"\r" not in data(n) and files[n].mode & 0o111 for n in files if n.endswith(".sh")))
    elf = data("hamster-pi5")
    check("the trainer is a program for 64-bit ARM Linux", elf[:4] == b"\x7fELF" and elf[4] == 2 and struct.unpack_from("<H", elf, 18)[0] == 183)
    check("no libraries needed", b"ld-linux" not in elf and b"ld-musl" not in elf)
    check("rules.txt fits", data("rules.txt").decode().strip() == rules)
    ladder = json.loads(data("web/ai/ladder.json"))
    check("eight rivals, all for these rules", ladder["rules"] == rules and len(ladder["rivals"]) == 8 and all("web/" + q["brain"] in files for q in ladder["rivals"]))
    check("rivals get stronger from one to the next", all(a["elo"] < b["elo"] for a, b in zip(ladder["rivals"], ladder["rivals"][1:])), [q["elo"] for q in ladder["rivals"]])
    medals = json.loads(data("web/ai/medals.json"))["stages"]
    check("three ghosts for each of the six solo lessons", [s["stage"] for s in medals] == [1, 2, 3, 4, 5, 6] and all(len(s["ghosts"]) == 3 for s in medals), [(s["stage"], len(s["ghosts"])) for s in medals])
    check("gold is faster than silver, silver faster than bronze", all(s["ghosts"][0]["seconds"] > s["ghosts"][1]["seconds"] > s["ghosts"][2]["seconds"] for s in medals if len(s["ghosts"]) == 3), [[g["seconds"] for g in s["ghosts"]] for s in medals])
    size = sum(m.size for m in files.values())
    print(f"      {len(files)} files, {size / 1e6:.0f} MB unpacked")
with tarfile.open(os.path.join(ROOT, "dist", "hamster-heist-kaggle.tar.gz")) as t:
    files = {m.name.split("/", 1)[1]: m for m in t.getmembers()}
    elf = t.extractfile(files["hamster-x64"]).read()
    check("the Kaggle trainer is a program for 64-bit PC Linux", elf[:4] == b"\x7fELF" and struct.unpack_from("<H", elf, 18)[0] == 62)
    check("the notebook is valid", len(json.load(t.extractfile(files["hamster-heist-training.ipynb"]))["cells"]) > 3)

# The scripts, with a stand-in for the ARM trainer that this PC cannot run
BASH = next((p for p in (r"C:\Program Files\Git\bin\bash.exe", shutil.which("bash") or "") if p and os.path.exists(p)), None)
if BASH:
    d = tempfile.mkdtemp(prefix="pi-", dir=os.path.join(ROOT, "tmp"))
    for n in os.listdir(os.path.join(ROOT, "pi")):
        shutil.copy(os.path.join(ROOT, "pi", n), d)
    open(os.path.join(d, "rules.txt"), "w", newline="\n").write(rules + "\n")
    open(os.path.join(d, "hamster-pi5"), "w", newline="\n").write(f"""#!/bin/bash
# pretends to be the trainer: writes a state, counts rounds, saves when asked to stop
if [ "$1" = check ]; then echo "rules {rules}  same game as on the PC"; exit 0; fi
run=$3; mkdir -p $run/replays $run/brains; round=$(cat $run/count 2> /dev/null || echo 0)
save() {{ echo $round > $run/count; printf 'HHSAVE2 pretend %s END!' $round > $run/checkpoint.bin
  echo "{{\\"time\\":$(date +%s),\\"hours\\":1.5,\\"round\\":$round,\\"decisions\\":1000,\\"per_second\\":25000,\\"stage\\":3,\\"mastery\\":0.512,\\"alone\\":0.000,\\"needed\\":0.95,\\"elo\\":700,\\"temperature\\":55.0,\\"threads\\":4,\\"rules\\":\\"{rules}\\",\\"stages\\":[]}}" > $run/status.json; }}
trap 'save; echo "Saved after 1.50 hours of training, round $round."; exit 0' INT TERM
echo "Continuing $run"; while :; do round=$((round + 1000)); save; echo "   1.50 h  round $round  stage 3"; sleep 0.4; done
""")
    env = dict(os.environ, SYS="/nowhere", UNIT_DIR="/nowhere", MSYS_NO_PATHCONV="1")
    sh = lambda *a, t=40: subprocess.run([BASH, *a], cwd=d, env=env, capture_output=True, text=True, encoding="utf8", errors="replace", timeout=t)
    if subprocess.run([BASH, "-c", "command -v flock"], capture_output=True).returncode:  # Git Bash has none, but its Perl can do the same
        os.makedirs(os.path.join(d, "bin"))
        open(os.path.join(d, "bin", "flock"), "w", newline="\n").write("""#!/usr/bin/perl
use Fcntl ':flock';
my ($wait, $fd);
while (@ARGV) { my $a = shift; if ($a eq '-n') { $wait = 0 } elsif ($a eq '-w') { $wait = shift } else { $fd = $a } }
my $h; open($h, "+<&=", $fd) or open($h, "<&=", $fd) or exit 1;
my $end = time + ($wait // 1e9);
while (!flock($h, LOCK_EX | LOCK_NB)) { exit 1 if time >= $end; select(undef, undef, undef, .1) }
exit 0;
""")
        open(os.path.join(d, "bin", "python3"), "w", newline="\n").write(f'#!/bin/bash\nexec "{PY.replace(chr(92), "/")}" "$@"\n')   # on Windows python3 is often only an advertisement
        env["PATH"] = os.path.join(d, "bin") + os.pathsep + env["PATH"]
    has = subprocess.run([BASH, "-c", "command -v flock"], capture_output=True, env=env).returncode == 0
    for n in sorted(x for x in os.listdir(d) if x.endswith(".sh")):
        q = sh("-n", n)
        check(f"{n} is written correctly", q.returncode == 0, q.stderr)
    if has:
        p = subprocess.Popen([BASH, "train.sh"], cwd=d, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf8", errors="replace")
        time.sleep(6)
        check("a second start is refused", "already running" in sh("train.sh").stdout)
        check("status.sh tells how it goes", "Snack run" in (q := sh("status.sh").stdout), q)
        q = sh("stop.sh").stdout
        check("stop.sh saves and stops", "Saved and stopped" in q, q)
        out = p.communicate(timeout=20)[0]
        check("train.sh shows the progress", "lesson 3" in out, out)
        q = sh("export.sh").stdout if not os.makedirs(os.path.join(d, "web"), exist_ok=True) else ""
        check("export.sh packs it", os.path.exists(os.path.join(d, "web", "hamster-run.zip")), q)
        q = sh("import.sh", "web/hamster-run.zip").stdout
        check("import.sh brings it back and keeps the old one", "goes on from there" in q and any(x.startswith("main-until") for x in os.listdir(os.path.join(d, "runs"))), q)
    else:
        print("      no flock in this Git Bash: train.sh, status.sh and stop.sh can only be tried on Linux")
    shutil.rmtree(d, ignore_errors=True)
print("all good" if not bad else f"{len(bad)} problems")
sys.exit(bool(bad))
