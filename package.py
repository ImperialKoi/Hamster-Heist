"""Builds the two packages that leave this computer.

    python package.py               builds the trainers and the browser engine, then collects everything
    python package.py --no-build    only collects

dist/hamster-heist-pi/       for the Raspberry Pi 5: trainer, start scripts (pi/), the game with its little web server
dist/hamster-heist-kaggle/   for Kaggle: trainer and notebook (kaggle/)
and both again as .tar.gz. Those keep the permission to run, which copying a folder from Windows would lose.
The same files always give the same archives, byte for byte.
"""
import glob, gzip, json, os, re, shutil, subprocess, sys, tarfile

import build

ROOT = build.ROOT
DIST = os.path.join(ROOT, "dist")
TEXT = (".sh", ".txt", ".py", ".ipynb")                         # always with Unix line ends
NOT_SHIPPED = re.compile(r"(^|/)(dev/|__pycache__/|\.)|\.(tmp|log)$|^hamster-run\.zip$")   # inside web/


def rules_id():
    """How this version of the game identifies itself. The other machines compare themselves with it before they train."""
    exe = os.path.join(ROOT, "build", "hamster.exe")
    engine = max(glob.glob(os.path.join(ROOT, "engine", "*.[ch]")), key=os.path.getmtime)
    if os.path.getmtime(exe) < os.path.getmtime(engine):
        raise SystemExit(f"build/hamster.exe is older than {os.path.relpath(engine, ROOT)}, so it cannot tell which rules the new trainers follow.\n"
                         "Rebuild it first: python build.py win (not while a training on this PC is using it)")
    return re.search(r"rules ([0-9a-f]{12})", subprocess.run([exe, "check"], capture_output=True, text=True, check=True).stdout)[1]


def notebook():
    """kaggle/training.py, cut into cells at its "# %%" lines, becomes kaggle/hamster-heist-training.ipynb."""
    with open(os.path.join(ROOT, "kaggle", "training.py"), encoding="utf8") as f:
        blocks = re.split(r"^# %%", f.read(), flags=re.M)[1:]
    cells = []
    for block in blocks:
        kind, _, body = block.partition("\n")
        words = "markdown" in kind
        lines = [re.sub(r"^# ?", "", line) if words else line for line in body.strip("\n").splitlines(keepends=True)]
        cells.append({"cell_type": "markdown", "metadata": {}, "source": lines} if words else
                     {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": lines})
    book = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"},
                                         "kaggle": {"accelerator": "none", "isGpuEnabled": False, "isInternetEnabled": False, "language": "python", "sourceType": "notebook"}},
            "nbformat": 4, "nbformat_minor": 4}
    path = os.path.join(ROOT, "kaggle", "hamster-heist-training.ipynb")
    with open(path, "w", encoding="utf8", newline="\n") as f:
        json.dump(book, f, indent=1, ensure_ascii=False)
        f.write("\n")
    return path


def collect(name, files):
    """Copies {path in the package: source file, or the text itself} to dist/NAME and packs that folder."""
    os.makedirs(DIST, exist_ok=True)
    folder = os.path.join(DIST, name)
    shutil.rmtree(folder, ignore_errors=True)
    # Built files get the time of the newest source file: the browser and the archive should only see a change where there is one.
    sources = [p for d in ("engine", "trainer") for p in glob.glob(os.path.join(ROOT, d, "*.[ch]"))] + [os.path.join(ROOT, "build.py")]
    built = max(map(os.path.getmtime, sources))
    packed = os.path.join(DIST, name + ".tar.gz")
    with open(packed, "wb") as raw, gzip.GzipFile("", "wb", 9, raw, mtime=0) as z, tarfile.open(fileobj=z, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for path in sorted(files):
            source = files[path]
            made = not os.path.isabs(source) or "engine.wasm" in path or path.startswith("hamster-") and "." not in path
            data = source.encode() if not os.path.isabs(source) else open(source, "rb").read()
            if path.endswith(TEXT):
                data = data.replace(b"\r\n", b"\n")
            time = int(built if made else os.path.getmtime(source))
            to = os.path.join(folder, path)
            os.makedirs(os.path.dirname(to), exist_ok=True)
            with open(to, "wb") as f:
                f.write(data)
            os.utime(to, (time, time))
            info = tarfile.TarInfo(f"{name}/{path}")
            info.size, info.mtime = len(data), time
            info.mode = 0o755 if path.endswith(".sh") or data[:4] == b"\x7fELF" else 0o644
            with open(to, "rb") as f:
                tar.addfile(info, f)
    print(f"dist/{name}: {len(files)} files, dist/{name}.tar.gz {os.path.getsize(packed) / 1e6:.1f} MB")


def main():
    if "--no-build" not in sys.argv:
        build.main(["pi5", "kaggle", "web"])
    here = lambda *p: os.path.join(ROOT, *p)
    rules = rules_id() + "\n"
    web = {}
    for folder, _, names in os.walk(here("web")):
        for n in names:
            path = os.path.relpath(os.path.join(folder, n), here("web")).replace(os.sep, "/")
            if not NOT_SHIPPED.search(path):
                web["web/" + path] = os.path.join(folder, n)
    for page in ("index.html", "lab.html"):
        if "web/" + page not in web:
            print(f"WARNING: web/{page} is missing, the package goes out without it")
    scripts = {os.path.basename(p): p for p in glob.glob(here("pi", "*"))}
    collect("hamster-heist-pi", {**web, **scripts, "serve.py": here("serve.py"), "publish.py": here("publish.py"), "hamster-pi5": here("build", "hamster-pi5"), "rules.txt": rules})
    collect("hamster-heist-kaggle", {"hamster-heist-training.ipynb": notebook(), "README.txt": here("kaggle", "README.txt"), "hamster-x64": here("build", "hamster-x64"), "rules.txt": rules})
    print("rules", rules.strip())


if __name__ == "__main__":
    main()
