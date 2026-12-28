# The source of hamster-heist-training.ipynb. "python package.py" turns every "# %%" block below into one cell of the notebook.

# %% [markdown]
# # Hamster Heist: training on Kaggle
#
# Here the AI of Hamster Heist practises on Kaggle's computers. At the end there is one file for you, **`hamster-run.zip`**.
# With it the training goes on: on your Raspberry Pi, or here again next week.
#
# **Before you start**, in the panel on the right:
#
# 1. **Input**: add your dataset with the files `hamster-x64` and `rules.txt`.
# 2. **Accelerator: None.** The trainer only uses the processor. A graphics card would sit there idle and use up your weekly GPU hours.
#    A session without one leaves them alone.
# 3. **To go on with an earlier training**, add its `hamster-run.zip` as a second input. Nothing attached means: start from zero.
#
# **Then** choose *Save Version*, *Save & Run All (Commit)*. This runs on its own, you can close the browser. When it is finished, open that
# version of the notebook and download `hamster-run.zip` from its *Output*.
#
# You can also run the cells one by one and watch, but then the page has to stay open. The stop button of step 4 saves first.

# %% [markdown]
# ## 1. Settings
#
# Kaggle ends every session after a fixed time, and what is not finished by then may be lost. As far as we know that is 12 hours for a session
# without a graphics card. Stay about an hour below it.

# %%
HOURS = 11.0         # how long to train, counted from the start of step 4
THREADS = 0          # processor cores to use, 0 = all there are
START_OVER = False   # True: begin from zero even if an earlier training is attached

# %% [markdown]
# ## 2. Get the trainer ready

# %%
import csv, json, os, shutil, subprocess, time, zipfile
from pathlib import Path

INPUT, WORK, SCRATCH = Path("/kaggle/input"), Path("/kaggle/working"), Path("/kaggle/temp/hamster-heist")
RUN, RESULT = SCRATCH / "run", WORK / "hamster-run.zip"
SCRATCH.mkdir(parents=True, exist_ok=True)

# Whatever is attached as an archive gets unpacked, so it does not matter how it was uploaded.
places = [INPUT]
for p in sorted(INPUT.rglob("*")):
    if p.is_file() and p.name.endswith((".zip", ".tar.gz", ".tgz", ".tar")):
        places.append(SCRATCH / "unpacked" / p.relative_to(INPUT))
        shutil.unpack_archive(p, places[-1])

def attached(name):
    return [f for place in places for f in place.rglob(name)]

packages = [f for f in attached("hamster-x64") if f.with_name("rules.txt").exists()]
if not packages:
    raise RuntimeError("Nothing to train with: please add the dataset with the files hamster-x64 and rules.txt (panel on the right, Add Input).")
package = max(packages, key=lambda f: f.stat().st_mtime)
TRAINER = WORK / "hamster-x64"
shutil.copyfile(package, TRAINER)
TRAINER.chmod(0o755)                     # datasets lose the permission to run
rules = package.with_name("rules.txt").read_text().strip()
check = subprocess.run([TRAINER, "check"], capture_output=True, text=True)   # plays test matches and prints an id for the way they went
if check.returncode < 0:
    raise RuntimeError("The trainer cannot run on this processor (it needs AVX2). Stop the session and start it again, you will probably get another machine.")
if rules not in check.stdout:
    raise RuntimeError(f"This computer does not play the same game as the PC the package was made on ({rules}): {check.stdout}{check.stderr}")
print(f"{package} works: it plays exactly the same game as the PC ({rules}).")

# %% [markdown]
# ## 3. Is there an earlier training to go on with?

# %%
def rounds(run):
    try:
        return json.loads((run / "status.json").read_text())["round"]
    except (OSError, ValueError, KeyError):
        return 0

earlier = sorted({f.parent for f in attached("checkpoint.bin")}, key=rounds)
if RUN.exists():
    print(f"Going on with what this session has already trained (round {rounds(RUN):,}).")
elif earlier and not START_OVER:
    for f in earlier[-1].rglob("*"):
        if f.is_file():
            to = RUN / f.relative_to(earlier[-1])
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, to)
    print(f"Going on with {earlier[-1]} (round {rounds(RUN):,}).")
else:
    print("Starting from zero.")

# %% [markdown]
# ## 4. Train
#
# The AI goes to school: eight lessons, each a little harder, the whole game last. *How well* is the share of tries in which it fills its list,
# in the last two lessons the share of matches it wins against scripted hamsters. *Strength* is its Elo number, which starts to move in lesson 7.
# Every hour a copy goes into `hamster-run.zip`.

# %%
from IPython.display import clear_output

LESSONS = ["First steps", "Coaster hop", "Snack run", "Berry climb", "Nutball", "Cat nap", "Cookie tin", "The desk"]

def history():
    try:
        with open(RUN / "log.csv", newline="") as f:
            return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]
    except (OSError, ValueError, TypeError):
        return []                        # nothing there yet, or a line is being written right now

def show(since):
    rows = [r for r in history() if r["hours"] > since]
    if not rows:
        return
    clear_output(wait=True)
    print(f"{'hours':>7}{'round':>13}   {'lesson':<16}{'how well':>9}{'strength':>10}{'decisions a second':>21}")
    for k in sorted({round(i * (len(rows) - 1) / 11) for i in range(12)}):
        r = rows[k]
        print(f"{r['hours']:7.2f}{r['round']:13,.0f}   {r['stage']:.0f} {LESSONS[int(r['stage']) - 1]:<14}{r['mastery']:8.0%}{r['elo']:10,.0f}{r['per_second']:21,.0f}")

def pack():
    part = SCRATCH / "part.zip"
    with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
        for f in sorted(RUN.rglob("*")):
            if f.is_file() and f.suffix != ".tmp":
                z.write(f, f.relative_to(RUN))
    shutil.move(part, RESULT)

cores = THREADS or os.cpu_count()
since = max([r["hours"] for r in history()], default=0)
end, packed, crashes = time.time() + HOURS * 3600, time.time(), 0
words = SCRATCH / "trainer.txt"
print(f"Training on {cores} cores for {HOURS} hours. The first numbers appear in a minute.")
while end - time.time() > 20:
    began = time.time()
    with open(words, "w") as out:
        trainer = subprocess.Popen([TRAINER, "train", "--run", RUN, "--threads", str(cores), "--hours", f"{(end - began) / 3600:.4f}"], stdout=out, stderr=subprocess.STDOUT)
        try:
            while trainer.poll() is None:
                time.sleep(10)
                show(since)
                if time.time() - packed > 3600 and (RUN / "checkpoint.bin").exists():
                    pack()
                    packed = time.time()
        except KeyboardInterrupt:        # the stop button
            trainer.terminate()          # it saves before it ends
            trainer.wait()
            break
    if trainer.returncode == 0:
        break
    print(f"The trainer stopped with code {trainer.returncode}. Its last words:\n{words.read_text()[-1500:]}")
    crashes = crashes + 1 if time.time() - began < 600 else 1
    if trainer.returncode in (1, 2) or crashes > 3:
        raise RuntimeError("The trainer cannot go on, see its last words above.")
    time.sleep(10)                       # and once more, from the last saved state
print(words.read_text().splitlines()[-1])

# %% [markdown]
# ## 5. How did it go?

# %%
import matplotlib.pyplot as plt

PAPER, INK, SOFT, LINE, GINGER, BLUEBELL = "#f6ebd3", "#2b2a3a", "#6b6478", "#dccfae", "#a8571a", "#35549a"
rows = history()
hours = [r["hours"] for r in rows]
fig, (a, b) = plt.subplots(2, 1, figsize=(10, 6.4), sharex=True, facecolor=PAPER, layout="constrained")
starts = [k for k in range(len(rows)) if k == 0 or rows[k]["stage"] != rows[k - 1]["stage"]]
for k, next_k in zip(starts, starts[1:] + [len(rows)]):
    a.plot(hours[k:next_k], [100 * r["mastery"] for r in rows[k:next_k]], color=GINGER, lw=2, solid_capstyle="round")
    if k:
        a.axvline(hours[k], color=LINE, lw=1)
last = 0
for k in starts:                         # name the lessons above the plot, where there is room
    x = (hours[k] - hours[0]) / max(hours[-1] - hours[0], 1e-9)
    if k == 0 or x - last > 0.02:
        a.annotate(f"{rows[k]['stage']:.0f}", (hours[k], 1.02), xycoords=("data", "axes fraction"), color=SOFT, fontsize=10)
        last = x
a.set(ylim=(0, 100), ylabel="how well, %")
a.set_title("How well it does its lesson (numbers on top: the lesson, 8 is the whole game)", loc="left", color=INK, pad=18)
b.plot(hours, [r["elo"] for r in rows], color=BLUEBELL, lw=2, solid_capstyle="round")
b.annotate(f"{rows[-1]['elo']:,.0f}", (hours[-1], rows[-1]["elo"]), xytext=(6, 0), textcoords="offset points", va="center", color=INK)
b.set(xlabel="hours of training", ylabel="Elo")
b.set_title("Strength against scripted hamsters and its own older versions", loc="left", color=INK)
for ax in (a, b):
    ax.set_facecolor(PAPER)
    ax.grid(axis="y", color=LINE, lw=1)
    ax.set_axisbelow(True)
    ax.tick_params(colors=SOFT, length=0)
    ax.yaxis.label.set_color(SOFT), ax.xaxis.label.set_color(SOFT)
    for side in ax.spines.values():
        side.set_visible(False)
plt.show()

# %% [markdown]
# ## 6. Take it home

# %%
pack()
TRAINER.unlink()                         # only the result is worth keeping
print(f"{RESULT}: {RESULT.stat().st_size / 1e6:.1f} MB, round {rounds(RUN):,}")
print("On the Raspberry Pi:  ./import.sh hamster-run.zip   and then   ./train.sh")
print("Here again:           add it as an input to this notebook and run everything once more")
