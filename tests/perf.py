"""How smooth is the game? Measures a real duel at several sizes.   python tests/perf.py [2560x1600 1920x1080 ...]"""
import sys, threading, time
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve
s = serve.server(0)
threading.Thread(target=s.serve_forever, daemon=True).start()
for size in sys.argv[1:] or ["2560x1600", "1920x1080"]:
    w, h = map(int, size.split("x"))
    with Browser(w, h) as b:
        t0 = time.time()
        b.goto(f"http://127.0.0.1:{s.server_port}/?duel=4")
        b.wait("window.ready", 60)
        load = time.time() - t0
        b.eval("game.act('ready')")
        b.wait("game.run.state === 'play'", 10)
        b.eval("(async () => { const E = game.E, p = new E.BrainPlayer(await E.loadBrain(game.data.rivals.at(-1).brain)); p.reset(); game.run.match.players[0] = p; game.stage.settings.quality = 'high'; game.stage.ratio = 1; game.stage.resize(); })()")
        time.sleep(1)
        b.eval("window.long = []; new PerformanceObserver((l) => l.getEntries().forEach((e) => long.push([Math.round(e.startTime), Math.round(e.duration)]))).observe({ entryTypes: ['longtask'] }), 1")
        r = b.eval("""new Promise((done) => { const gaps = [], work = [], f0 = game.run.frame.bind(game.run), r0 = game.stage.render.bind(game.stage); let t, last = performance.now(), n = 0;
          game.run.frame = (dt) => { t = performance.now(); f0(dt); }; game.stage.render = (dt) => { r0(dt); work.push(performance.now() - t); };
          const f = (now) => { gaps.push(now - last); last = now; if (++n < 700) requestAnimationFrame(f); else { gaps.sort((a, b) => a - b); work.sort((a, b) => a - b); const q = (a, k) => +a[Math.floor(a.length * k)].toFixed(1);
            done({ fps: +(1000 / (gaps.reduce((a, b) => a + b) / gaps.length)).toFixed(0), 'typical frame ms': q(gaps, .5), 'slowest 1 % ms': q(gaps, .99), 'worst ms': q(gaps, .999), 'our work ms': q(work, .5), 'work, slowest 1 %': q(work, .99), pixels: game.stage.renderer.domElement.width + 'x' + game.stage.renderer.domElement.height }); } }; requestAnimationFrame(f); })""", 60)
        # the picture alone, as fast as the graphics chip can
        g = b.eval("""(async () => { const gl = game.stage.renderer.getContext(), px = new Uint8Array(4); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); const t = performance.now(); for (let i = 0; i < 40; i++) { game.stage.render(0); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); } return (performance.now() - t) / 40; })()""")
        print(f"{size}: loaded in {load:.1f} s; {r}; one picture takes the graphics chip {g:.1f} ms; long tasks {b.eval('long')}")
