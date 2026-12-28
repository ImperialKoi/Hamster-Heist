"""Does the AI play better when it picks its favourite move more often?  python tests/heat.py runs/t1 [matches]"""
import base64, glob, os, sys, threading, functools, http.server
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve
path = sorted(glob.glob(os.path.join(ROOT, sys.argv[1], "brains", "*.brain")))[-1]
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(serve.Handler, directory=os.path.join(ROOT, "web")))
threading.Thread(target=srv.serve_forever, daemon=True).start()
n = int(sys.argv[2]) if len(sys.argv) > 2 else 60
with Browser(400, 300) as b:
    b.goto(f"http://127.0.0.1:{srv.server_port}/dev/engine.html"); b.wait("window.ready")
    d = base64.b64encode(open(path, "rb").read()).decode()
    for h in (0.0, 0.3, 0.6, 1.5):
        print(h, b.eval("""(async()=>{ const br = await E.loadBrain(Uint8Array.from(atob("%s"), c=>c.charCodeAt(0)).buffer); let w = 0, n = %d; const nuts = [0,0];
          for (let k = 0; k < n; k++) { const s = k & 1, ps = []; ps[s] = new E.BrainPlayer(br, {heat: %f}); ps[1-s] = new E.BrainPlayer(br);
            const m = new E.Match(7, ps, 9000 + k); while (!m.game.done) m.tick(); w += m.game.winner === s ? 1 : m.game.winner < 0 ? .5 : 0; nuts[0] += m.game.totals(s).storedNuts / n; nuts[1] += m.game.totals(1-s).storedNuts / n; m.free(); }
          return `wins ${(100*w/n).toFixed(0)} %% against heat 1, walnuts ${nuts.map(x=>x.toFixed(2))}`; })()""" % (d, n, h), timeout=170), flush=True)
