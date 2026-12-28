"""What does a brain actually do? Plays matches in the browser engine and prints averages per match.
    python tests/habits.py runs/t1 [stage 1-8] [opponent: self or a bot] [matches]"""
import base64, glob, json, os, sys, threading, functools, http.server
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve
run, stage, foe, n = sys.argv[1], int((sys.argv + [8] * 9)[2]), (sys.argv + ["self"] * 9)[3], int((sys.argv + [24] * 9)[4]) if len(sys.argv) > 4 else 24
path = run if run.endswith(".brain") else sorted(glob.glob(os.path.join(ROOT, run, "brains", "*.brain")))[-1]
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(serve.Handler, directory=os.path.join(ROOT, "web")))
threading.Thread(target=srv.serve_forever, daemon=True).start()
with Browser(400, 300) as b:
    b.goto(f"http://127.0.0.1:{srv.server_port}/dev/engine.html"); b.wait("window.ready")
    d = base64.b64encode(open(path, "rb").read()).decode()
    r = b.eval("""(async()=>{ const br = await E.loadBrain(Uint8Array.from(atob("%s"), c=>c.charCodeAt(0)).buffer), S = %d, n = %d, sum = [{},{}]; let secs = 0, wins = [0,0], swings = 0;
      const two = E.STAGES[S].players > 1;
      for (let k = 0; k < n; k++) { const ps = two ? [new E.BrainPlayer(br), %s] : [new E.BrainPlayer(br)]; const m = new E.Match(S, ps, 5000 + k); let lead = 0;
        while (!m.game.done) { m.tick(); if (two) { const l = Math.sign(m.game.points(0) - m.game.points(1)); if (l && l !== lead) { if (lead) swings++; lead = l; } } }
        secs += m.game.tick / 60; if (m.game.winner >= 0) wins[m.game.winner]++;
        for (let i = 0; i < m.game.stage.players; i++) { const t = m.game.totals(i); for (const q in t) sum[i][q] = (sum[i][q] || 0) + t[q] / n; } m.free(); }
      return {round: br.round, seconds: secs / n, wins, swings: swings / n, sum}; })()""" % (d, stage - 1, n, "new E.BrainPlayer(br)" if foe == "self" else f"new E.BotPlayer('{foe}')"), timeout=170)
print(f"{os.path.basename(path)} on stage {stage}, {n} matches against {foe}: {r['seconds']:.0f} s, wins {r['wins']}, lead changes {r['swings']:.1f}")
for k in r["sum"][0]:
    print(f"  {k:14}" + "".join(f"{s.get(k, 0):9.1f}" for s in r["sum"] if s))
