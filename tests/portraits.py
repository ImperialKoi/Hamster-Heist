"""Renders the portraits of all rivals (web/assets/portraits/*.webp) with the game's own hamster and hats.   python tests/portraits.py"""
import base64, io, json, os, sys, threading
from PIL import Image
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve
from publish import CAST
s = serve.server(0)
threading.Thread(target=s.serve_forever, daemon=True).start()
out = os.path.join(ROOT, "web", "assets", "portraits")
os.makedirs(out, exist_ok=True)
POSE = {"you": dict(turn=0.3), "crumb": dict(turn=0.35, cheeks=0.45), "pip": dict(turn=0.28), "biscuit": dict(turn=0.4, cheeks=0.25), "button": dict(turn=0.3), "captain": dict(turn=0.25), "woolly": dict(turn=0.3), "duchess": dict(turn=0.42), "foil": dict(turn=0.22)}
with Browser(1024, 1024) as b:
    b.goto(f"http://127.0.0.1:{s.server_port}/dev/portrait.html")
    b.wait("window.ready", 30)
    # you, in everything you can win
    you = [dict(id=f"you-{coat}-{wear or 'none'}", coat=coat, wear=wear) for coat in ("ginger", "cream", "slate", "cocoa", "soot") for wear in (None, "patch_button", "hat_paper", "hat_beanie", "scarf_felt", "crown_foil")]
    for c in [*CAST, *you]:
        url = b.eval(f"shoot({json.dumps(dict(coat=c['coat'], wear=c['wear'], **POSE.get(c['id'].split('-')[0], {})))})", 60)
        im = Image.open(io.BytesIO(base64.b64decode(url.split(",")[1]))).convert("RGBA")
        im = im.crop(im.getbbox())
        im.thumbnail((512, 512) if c in CAST else (400, 400), Image.LANCZOS)
        im.save(os.path.join(out, c["id"] + ".webp"), quality=88, method=6)
    print(len(os.listdir(out)), "portraits,", sum(os.path.getsize(os.path.join(out, n)) for n in os.listdir(out)) // 1024, "KB")
    print("\n".join(l for l in b.log if "favicon" not in l and "404" not in l))
