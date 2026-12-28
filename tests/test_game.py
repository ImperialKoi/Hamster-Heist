"""Plays the finished game in headless Chrome, the way a person would. Three browsers at once, about a minute.

    python tests/test_game.py [menus duel lessons replays mash soak pad]
"""
import json, os, random, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve

s = serve.server(0)
threading.Thread(target=s.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{s.server_port}/"


class Part:
    def __init__(self, name): self.name, self.lines, self.bad = name, [], 0
    def check(self, what, ok, more=""):
        self.lines.append(f"{'ok    ' if ok else 'FAIL  '}{self.name}: {what}" + ("" if ok else f"   {more}"))
        self.bad += not ok
    def run(self):
        with Browser(1280, 720) as b:
            self.b = b
            try:
                b.goto(URL)
                b.wait("window.ready", 60)
                getattr(self, self.name)(b)
            except Exception as e:
                self.check("ran to the end", False, f"{type(e).__name__}: {str(e)[:300]}")
            errors = [l for l in b.log if "404" not in l and "not a brain file" not in l and not l.startswith("[warning] [Violation")]
            self.check("no errors in the console", not errors, errors[:3])
        return self
    def press(self, *codes, hold=0.03, after=0.12):
        for c in codes:
            self.b.key(c); time.sleep(hold); self.b.key(c, False); time.sleep(after)
    def open(self): return self.b.eval("game.screens.open")
    def until(self, cond, t=30): self.b.wait(cond, t)

    def menus(self, b):
        self.until("game.screens.open === 'title'")
        for name in ("rivals", "stages", "race", "theatre", "wardrobe", "help", "settings"):
            b.eval(f"document.querySelector('[data-id={name}]').focus()")
            self.press("Enter")
            self.until(f"game.screens.open === '{name}'", 15)
            before = b.eval("document.activeElement?.textContent")
            self.press("ArrowRight", "ArrowDown", "ArrowLeft", after=0.03)
            self.check(f"{name}: opens, something has the focus", b.eval("game.screens.card.contains(document.activeElement)"), before)
            wide = b.eval("[...document.querySelectorAll('.screen:not(.off) :is(h1,h2,h3,p,b,small,span,button)')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.right > innerWidth + 1 || r.left < -1 || r.bottom > innerHeight + 1) && !e.closest('.scroll'); }).map(e => e.textContent.slice(0, 30))")
            self.check(f"{name}: everything fits on the screen", not wide, wide[:4])
            self.press("Escape")
            self.until("game.screens.open === 'title'", 15)
        b.eval("document.querySelector('[data-id=settings]').click()")
        time.sleep(.3)
        b.eval("document.querySelector('[data-id=music]').focus()")
        self.press("ArrowLeft", "ArrowLeft")
        self.check("the arrow keys move a slider", b.eval("game.store.settings.music") < 0.5, b.eval("game.store.settings.music"))
        self.check("settings are remembered", b.eval("JSON.parse(localStorage.getItem('hamster-heist')).settings.music") < 0.5)

    def duel(self, b):
        self.press("Enter")                                      # the Play button has the focus
        self.until("game.screens.open === 'versus'")
        self.press("Enter")
        self.until("game.run.state === 'count'", 5)
        self.until("game.run.state === 'play'", 6)
        x = b.eval("game.run.game.balls[0].x")
        b.key("KeyD"); time.sleep(.8); b.key("KeyD", False)
        self.check("D rolls to the right", b.eval("game.run.game.balls[0].x") > x + 1.5)
        b.eval("window.high = 0; window.ju = setInterval(() => (high = Math.max(high, game.run.game.balls[0].z)), 4)")
        self.press("Space", after=.5)
        self.check("Space jumps", b.eval("clearInterval(ju), high") > 1.0, b.eval("high"))
        self.press("KeyJ", after=.12)
        self.check("J dashes", b.eval("game.run.game.balls[0].revving || game.run.game.balls[0].dashing"))
        self.press("Escape")
        self.check("Esc pauses", self.open() == "pause" and b.eval("game.run.paused"))
        t = b.eval("game.run.game.tick"); time.sleep(.4)
        self.check("nothing moves while paused", b.eval("game.run.game.tick") == t)
        b.eval("document.querySelectorAll('.pause button')[2].click()"); self.until("game.screens.open === 'settings'", 5)
        self.press("Escape"); self.until("game.screens.open === 'pause'", 5)
        self.press("Escape"); time.sleep(.3)
        self.check("Esc goes on", self.open() is None and b.eval("game.run.game.tick") > t)
        self.press("KeyR"); self.until("game.run.state === 'count'", 8)
        self.check("R starts again", b.eval("game.run.game.tick") == 0)
        self.until("game.run.state === 'play'", 6)
        b.eval("window.dispatchEvent(new Event('blur'))"); time.sleep(.2)
        self.check("another window in front pauses", self.open() == "pause")
        self.press("Escape")
        # let the strongest brain play for the person, against the weakest rival: a win
        b.eval("(async () => { const E = game.E, L = game.data.rivals, best = new E.BrainPlayer(await E.loadBrain(L.at(-1).brain)); game.act('leave'); setTimeout(() => game.act('duel', { rung: 1 }), 1500); window.auto = best; })()")
        self.until("game.screens.open === 'versus'", 30)
        b.eval("game.run.match.players[0] = auto, auto.reset(), game.run.speed = 30, 1"); self.press("Enter")
        self.until("game.run.state === 'play'", 6)
        self.until("game.screens.open === 'result'", 40)
        r = b.eval("({ won: game.screens.data.won, points: game.screens.data.players.map((p) => p.points), store: game.store.won, look: game.store.look, beaten: game.store.ladder.beaten })")
        self.check("the strongest brain beats the weakest rival", r["won"] is True, r)
        self.check("a first win fills the wardrobe", r["store"] == [b.eval("game.data.rivals[0].id")] and r["beaten"], r)
        self.press("KeyR"); self.press("KeyR", after=0); self.until("game.run.state === 'play'", 10)
        self.check("a rematch starts clean: your camera, your tips, nobody left over", b.eval("game.run.follow === undefined && game.run.tipAt !== undefined === !!game.run.tip && game.stage.actors.children.length") == b.eval("game.run.show && game.stage.actors.children.length"), b.eval("[game.run.follow, game.run.tip, game.run.tipAt]"))
        n = b.eval("game.stage.actors.children.length")
        for _ in range(3): b.eval("game.act('restart'), game.act('restart'), game.act('restart')"); time.sleep(.5)
        self.check("hammering on R leaves nobody behind on the desk", b.eval("game.stage.actors.children.length") == n, (n, b.eval("game.stage.actors.children.length")))
        self.until("game.run.state === 'play'", 6)
        b.eval("game.run.speed = 60, 1"); self.until("game.screens.open === 'result'", 40)
        b.eval("game.act('watch')"); self.until("game.run?.mode === 'replay' && game.run.state === 'play'", 20)
        self.check("the match just played can be watched, exactly", b.eval("game.run.same"))
        name = b.eval("(() => { const c = HTMLAnchorElement.prototype.click; let got; HTMLAnchorElement.prototype.click = function () { got = this.download; }; document.querySelector('.reel .keep').click(); HTMLAnchorElement.prototype.click = c; return got; })()")
        self.check("and saved as a file", (name or "").startswith("hamster-heist-you-vs-") and name.endswith(".json"), name)
        b.eval("game.run.controls.seek(5000)"); time.sleep(.6)
        self.check("jumping in a replay", 5000 <= b.eval("game.run.game.tick") < 5200, b.eval("game.run.game.tick"))
        for _ in range(4): self.press("KeyC")
        self.press("Space"); self.check("Space pauses a replay", b.eval("game.run.paused"))
        self.press("Escape"); self.until("game.screens.open === 'theatre'", 20)
        b.eval("game.data.rivals[1] = { ...game.data.rivals[1], brain: 'ai/nobody.brain' }, void game.act('duel', { rung: 2 })"); self.until("document.getElementById('cover').innerText.includes('did not work')", 15)
        self.until("game.screens.open === 'title'", 20)
        self.check("a missing brain is reported, and the game goes on", b.eval("game.run.mode") == "title")

    def lessons(self, b):
        plan = b.eval("game.data.medals.stages.map((q) => [q.stage, q.ghosts.map((g) => [g.medal, g.seconds, g.file])])")
        for stage, ghosts in plan:
            medal, seconds, file = ghosts[-1]
            # the best ghost's buttons, played as if by a person
            b.eval(f"(async () => {{ window.tape = new game.E.TapePlayer((await (await fetch('{file}')).json()).buttons[0]); game.act('stage', {{ index: {stage - 1} }}); }})()")
            self.until(f"game.run?.stage === {stage - 1} && game.run.state === 'count' && window.tape", 30)
            b.eval("game.run.match.players[0] = tape, game.run.speed = 12, 1")
            self.until("game.screens.open === 'result'", 30)
            r = b.eval("({ won: game.screens.data.won, seconds: game.screens.data.seconds, medal: game.screens.data.medal, best: game.store.medals[game.run.stage] })")
            self.check(f"lesson {stage}: the ghost's own buttons earn its medal", r["won"] and r["medal"] == medal and abs(r["seconds"] - seconds) < 0.05, (r, medal, seconds))
        b.eval("game.act('race', { index: 0 })"); self.until("game.run?.mode === 'race' && game.run.state === 'play'", 30); time.sleep(1.5)
        self.check("race: every hamster has its name tag", b.eval("document.querySelectorAll('.tag').length") == b.eval("game.data.evolution.brains.length"))
        self.press("Enter"); self.until("game.run?.me === 0 && game.run.mode === 'race' && game.run.state !== 'ready'", 30)
        self.check("race: joining in", b.eval("game.run.ghosts.length") == b.eval("game.data.evolution.brains.length"))

    def replays(self, b):
        n = b.eval("game.data.replays.length")
        self.check("there are replays on the shelf", n >= 8, n)
        bad = b.eval("""(async () => { const out = []; for (const q of [...game.data.replays, ...game.data.medals.stages.flatMap((s) => s.ghosts)]) { const j = await (await fetch(q.file)).json(), m = game.E.replayMatch(j);
          while (!m.game.done) m.tick(); if (m.game.hash !== j.hash) out.push(q.file); m.free(); } return out; })()""", 60)
        self.check("all of them, and all ghosts, play back exactly", not bad, bad)
        b.eval("""(async () => { const t = new DataTransfer(), j = await (await fetch(game.data.replays[0].file)).text(); t.items.add(new File([j], 'x.json', { type: 'application/json' })); window.dispatchEvent(new DragEvent('drop', { dataTransfer: t, bubbles: true, cancelable: true })); })()""")
        self.until("game.run?.mode === 'replay' && game.run.state === 'play'", 20)
        self.check("a replay file dropped on the window plays", b.eval("game.run.same"))
        b.eval("(() => { const t = new DataTransfer(); t.items.add(new File(['{\"a\":1}'], 'x.json')); window.dispatchEvent(new DragEvent('drop', { dataTransfer: t, bubbles: true, cancelable: true })); })()"); time.sleep(.5)
        self.check("a wrong file is refused politely", "Not a replay" in b.eval("document.body.innerText"))
        b.goto(URL + "?replay=" + b.eval("game.data.replays[1].file")); b.wait("window.ready", 60)
        self.check("a link to a replay works", b.eval("game.run.mode") == "replay")
        b.goto(URL + "?stage=3"); b.wait("window.ready", 60)
        self.check("a link to a lesson works", b.eval("game.run.stage") == 2)

    def mash(self, b):
        rnd, keys = random.Random(4), "KeyW KeyA KeyS KeyD Space KeyJ KeyC KeyR Escape Enter ArrowUp ArrowDown ArrowLeft ArrowRight KeyP".split()
        end = time.time() + 32
        while time.time() < end:
            k = rnd.choice(keys)
            b.key(k); time.sleep(rnd.random() * .12); b.key(k, False)
            if rnd.random() < .06: b.click(rnd.randrange(1280), rnd.randrange(720))
            if rnd.random() < .03: b.size(rnd.randrange(900, 1700), rnd.randrange(600, 1000))
            if "lab.html" in b.eval("location.href"): b.goto(URL); b.wait("window.ready", 60)
        time.sleep(1)
        self.check("still alive after 30 seconds of random keys and clicks", b.eval("!!game.run && Number.isFinite(game.stage.camera.position.x) && document.getElementById('cover').classList.contains('gone')"), b.eval("document.getElementById('cover').textContent"))

    def soak(self, b):
        # 24 matches in a row on two maps; what the game holds in memory must not grow
        b.eval("(async () => { const E = game.E; window.bots = () => new E.BotPlayer('raider'); })()")
        seen = []
        for k in range(24):
            b.eval(f"game.act('duel', {{ rung: {k % 8 + 1}, stage: {7 - k % 2} }})")
            self.until("game.screens.open === 'versus' && game.run?.state === 'ready'", 30)
            b.eval("game.run.match.players[0] = bots(), game.run.match.players[0].reset(game.run.game, 0), game.act('ready'), game.run.clock = 99, game.run.speed = 200, 1")
            self.until("game.screens.open === 'result'", 40)
            if k % 8 == 7: seen.append(b.eval("[game.stage.renderer.info.memory.geometries, game.stage.renderer.info.memory.textures, game.stage.renderer.info.programs.length, document.querySelectorAll('*').length, Math.round(performance.memory.usedJSHeapSize / 1e6)]"))
        self.check("24 matches: geometries, textures, programs, page elements do not pile up", all(a <= b + (12 if i in (1, 3) else 2) for i, (a, b) in enumerate(zip(seen[2][:4], seen[1][:4]))), seen)
        self.check("24 matches: memory stays level", seen[2][4] < seen[0][4] * 1.5 + 60, seen)

    def pad(self, b):
        b.eval("window.padB = Array.from({ length: 17 }, () => ({ pressed: false, value: 0 })), window.padA = [0, 0, 0, 0], navigator.getGamepads = () => [{ connected: true, axes: padA, buttons: padB, vibrationActuator: null }], 1")
        push = lambda i, t=.12: (b.eval(f"padB[{i}] = {{ pressed: true, value: 1 }}, 1"), time.sleep(t), b.eval(f"padB[{i}] = {{ pressed: false, value: 0 }}, 1"), time.sleep(.15))
        push(13); push(0); time.sleep(.5)                         # down, A
        self.check("gamepad: opens a menu", self.open() not in ("title", None), self.open())
        push(1); self.until("game.screens.open === 'title'", 10)   # B
        b.eval("document.querySelector('.play').focus()"); push(0); self.until("game.screens.open === 'versus'", 20); push(0)
        self.until("game.run.state === 'play'", 8)
        x = b.eval("game.run.game.balls[0].x"); b.eval("padA[0] = .9, padA[1] = -.4, 1"); time.sleep(.9); b.eval("padA[0] = padA[1] = 0, 1")
        self.check("gamepad: the stick rolls, also at an angle", b.eval("game.run.game.balls[0].x") > x + 1.5 and b.eval("game.run.game.balls[0].y") > -2.2, b.eval("[game.run.game.balls[0].x, game.run.game.balls[0].y]"))
        b.eval("window.high = 0; window.ju = setInterval(() => (high = Math.max(high, game.run.game.balls[0].z)), 4)"); push(0); time.sleep(.4)
        self.check("gamepad: A jumps", b.eval("clearInterval(ju), high") > 1.0)
        push(9); self.check("gamepad: Menu pauses", self.open() == "pause")


names = [a for a in sys.argv[1:]] or ["menus", "duel", "lessons", "replays", "mash", "soak", "pad"]
with ThreadPoolExecutor(3) as pool:
    parts = list(pool.map(lambda n: Part(n).run(), names))
for p in parts: print("\n".join(p.lines))
bad = sum(p.bad for p in parts)
print("all good" if not bad else f"{bad} problems")
sys.exit(bool(bad))
