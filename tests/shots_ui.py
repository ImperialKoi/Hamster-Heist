"""Pictures of all menus and scoreboards with made-up data -> tmp/ui/.   python tests/shots_ui.py [names ...] [--size 1600x900]"""
import os, sys, threading, time
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve
a = sys.argv[1:]
w, h = map(int, (a[a.index("--size") + 1] if "--size" in a else "1600x900").split("x"))
only = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--size")]
out = os.path.join(ROOT, "tmp", "ui")
os.makedirs(out, exist_ok=True)
s = serve.server(0)
threading.Thread(target=s.serve_forever, daemon=True).start()
with Browser(w, h) as b:
    b.goto(f"http://127.0.0.1:{s.server_port}/dev/screens.html")
    b.wait("window.ready", 30)
    for n in b.eval("Object.keys(D)"):
        if only and n not in only:
            continue
        b.eval(f"open_('{n}')")
        time.sleep(1.1)
        b.shot(os.path.join(out, f"m-{n}.png"))
        wide = b.eval("[...document.querySelectorAll('.screen:not(.off) *')].filter(e => e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflowX !== 'visible' && !e.matches('.photo')).map(e => e.className + ': ' + e.textContent.slice(0, 40))")
        print(n, "cut off: " + str(wide) if wide else "ok")
    print("\n".join(l for l in b.log if "favicon" not in l and "404" not in l))
