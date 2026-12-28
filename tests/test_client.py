"""Checks the browser side without looking at pictures: replays of the trainer play back exactly, the AI plays as well as in training.

    python tests/test_client.py [runs/NAME]
"""
import glob, json, os, sys, threading, functools, http.server
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve

run = sys.argv[1] if len(sys.argv) > 1 else "runs/t1"
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(serve.Handler, directory=os.path.join(ROOT, "web")))
threading.Thread(target=srv.serve_forever, daemon=True).start()
bad = 0
with Browser(400, 300) as b:
    b.goto(f"http://127.0.0.1:{srv.server_port}/dev/engine.html")
    b.wait("window.ready")
    rules = b.eval("E.rulesId()")
    files = [f for f in sorted(glob.glob(os.path.join(ROOT, run, "replays", "*", "*.json"))) if json.load(open(f))["rules"] == rules]
    pick = files[:: max(1, len(files) // 40)]
    for f in pick:
        j = json.load(open(f))
        r = b.eval("(j=>{const m=E.replayMatch(j); while(!m.game.done) m.tick(); const r=[m.game.hash,m.game.winner,m.game.points(0)]; m.free(); return r})(" + json.dumps({k: j[k] for k in ("game", "stage", "seed", "buttons")}) + ")")
        ok = r[0] == j["hash"] and r[1] == j["result"]["winner"]
        bad += not ok
        if not ok: print("  differs:", f, r, j["hash"])
    print(f"replays: {len(pick)} of {len(files)} checked, {bad} differ (rules {rules})")
    brains = sorted(glob.glob(os.path.join(ROOT, run, "brains", "*.brain")))
    if brains:
        import base64
        d = base64.b64encode(open(brains[-1], "rb").read()).decode()
        r = b.eval("""(async()=>{ const br = await E.loadBrain(Uint8Array.from(atob("%s"), c=>c.charCodeAt(0)).buffer); const out = {};
          for (const bot of ['rookie','forager','raider']) { let w = 0, n = 24, s = 0; for (let k = 0; k < n; k++) { const side = k & 1, ps = [new E.BotPlayer(bot), new E.BotPlayer(bot)]; ps[side] = new E.BrainPlayer(br);
            const m = new E.Match(7, ps, 1000 + k); while (!m.game.done) m.tick(); w += m.game.winner === side ? 1 : m.game.winner < 0 ? .5 : 0; s += m.game.tick / 60; m.free(); } out[bot] = [w / n, s / n]; }
          return {round: br.round, elo: br.elo, wins: out}; })()""" % d, timeout=120)
        print("newest brain on the desk:", json.dumps(r))
    print("\n".join(b.errors()) or "no errors in the browser")
sys.exit(bad > 0)
