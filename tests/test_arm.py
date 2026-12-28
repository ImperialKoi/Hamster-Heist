"""Does the Raspberry Pi build play exactly the same game as this PC? Runs the real Pi program in an ARM emulator."""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
run = lambda *a: subprocess.run(a, cwd=ROOT, capture_output=True, text=True, timeout=300).stdout
ids = {name: re.findall(r"rules ([0-9a-f]+)", out) for name, out in {
    "PC": run(os.path.join(ROOT, "build", "hamster.exe"), "check"),
    "Pi 5": run(sys.executable, os.path.join(ROOT, "tests", "arm_emulator.py"), os.path.join(ROOT, "build", "hamster-pi5"), os.path.join(ROOT, "tmp"), "check")}.items()}
print(ids)
same = ids["PC"] and ids["PC"] == ids["Pi 5"]
print("same game on both" if same else "FAILED: the two differ (or one of them did not run)")
sys.exit(not same)
