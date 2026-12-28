"""Takes pictures of a page.  python tests/look.py OUT.png "dev/stage.html?map=desk" [--js "code to run first"] [--size 1600x900] [--wait 0.3]"""
import argparse, os, sys, threading, time
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve
ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("page"); ap.add_argument("--js", action="append", default=[]); ap.add_argument("--size", default="1600x900"); ap.add_argument("--wait", type=float, default=0.3); ap.add_argument("--scale", type=float, default=1)
a = ap.parse_args()
s = serve.server(0)
threading.Thread(target=s.serve_forever, daemon=True).start()
w, h = map(int, a.size.split("x"))
with Browser(w, h, scale=a.scale) as b:
    b.goto(f"http://127.0.0.1:{s.server_port}/{a.page}")
    b.wait("window.ready", 60)
    if not a.js:
        time.sleep(a.wait); b.shot(a.out)
    for i, js in enumerate(a.js):
        r = b.eval(js, 120)
        if r is not None: print(r)
        time.sleep(a.wait)
        b.shot(a.out if len(a.js) == 1 else a.out.replace(".png", f"_{i}.png"))
    print("\n".join(l for l in b.log if "favicon" not in l))
