"""Bakes the light of one or all maps and packs the pictures for the web.   python art/bake_maps.py [map ...] [--fast]"""
import os, subprocess, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "web", "assets", "maps")
BLENDER = os.path.join(HERE, "..", "tools", "blender", "blender-5.2.6-windows-x64", "blender.exe")
flags = [a for a in sys.argv[1:] if a.startswith("--")]
names = [a for a in sys.argv[1:] if not a.startswith("--")] or ["board", "coasters", "tray", "shelf", "nutball", "sill", "tin", "desk"]
for n in names:
    r = subprocess.run([BLENDER, "-b", "--factory-startup", "-t", os.environ.get("BL_THREADS", "8"), "--python", os.path.join(HERE, "bake_map.py"), "--", n, *flags], capture_output=True, text=True, encoding="utf8", errors="replace")
    lines = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith((n + ":", "BAKED", "  lamp", "  sky", "  beam", "Traceback", "Error", "  File", "KeyError", "TypeError", "AttributeError", "ValueError", "RuntimeError", "NameError"))]
    print("\n".join(lines), flush=True)
    if not any(l.startswith("BAKED") for l in lines):
        print((r.stdout + r.stderr)[-1500:])
        sys.exit(1)
    for tag, opt in (("a", dict(quality=90, method=5)), ("b", dict(lossless=True, quality=70, method=4))):
        im = Image.open(os.path.join(HERE, "build", f"{n}_{tag}.png")).convert("RGB")
        if tag == "a":
            im = im.resize((im.width // 2, im.height // 2), Image.BOX)  # bounced light is smooth
        p = os.path.join(OUT, f"{n}_{tag}.webp")
        im.save(p, **opt)
        print(f"  {os.path.basename(p)} {im.width} px, {os.path.getsize(p) // 1024} KB", flush=True)
