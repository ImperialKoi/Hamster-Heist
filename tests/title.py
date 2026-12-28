"""Takes the picture for the README (docs/title.jpg): the title screen on top, a moment from a match below.   python tests/title.py"""
import os, sys, threading, time
from PIL import Image
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve
s = serve.server(0)
threading.Thread(target=s.serve_forever, daemon=True).start()
tmp = os.path.join(ROOT, "tmp", "look")
os.makedirs(tmp, exist_ok=True)
with Browser(1600, 900) as b:
    b.goto(f"http://127.0.0.1:{s.server_port}/")
    b.wait("window.ready", 60)
    time.sleep(2.5)
    b.shot(os.path.join(tmp, "title_a.png"))
    b.eval("(async () => { const E = game.E, best = await E.loadBrain(game.data.rivals.at(-1).brain); await game.act('duel', { rung: 8 }); const p = new E.BrainPlayer(best); p.reset(); game.run.match.players[0] = p; game.act('ready'); })()")
    b.wait("game.run.state === 'play'", 20)
    b.eval("game.run.speed = 10, 1")
    b.wait("game.run.game.tick > 3600 && game.run.game.cat.phase === 2", 60)
    b.eval("game.run.speed = 1, game.hud.hint(null), 1")
    time.sleep(.35)
    b.shot(os.path.join(tmp, "title_b.png"))
a, c = (Image.open(os.path.join(tmp, f"title_{x}.png")).convert("RGB") for x in "ab")
W = Image.new("RGB", (1600, 1812), "#14162b")
W.paste(a, (0, 0)), W.paste(c, (0, 912))
W.resize((1200, 1359), Image.LANCZOS).save(os.path.join(ROOT, "docs", "title.jpg"), quality=88)
print("docs/title.jpg", os.path.getsize(os.path.join(ROOT, "docs", "title.jpg")) // 1024, "KB")
