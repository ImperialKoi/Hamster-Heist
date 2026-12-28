"""Checks every sound of the game by calculating it without loudspeakers: is it there, as loud as planned, free of clicks and clipping?

    python tests/test_sound.py            about 20 seconds
    python tests/test_sound.py --wav      also writes the tunes and a noisy minute of play to tmp/sound/*.wav, to listen to
"""
import base64, os, sys, threading, wave
import numpy as np
from browser import Browser, ROOT
sys.path.insert(0, ROOT)
import serve
HELP = """
window.b64 = (f32) => new Promise((r) => { const f = new FileReader(); f.onload = () => r(f.result.slice(f.result.indexOf(',') + 1)); f.readAsDataURL(new Blob([f32])); });
window.dump = async (b) => { const out = []; for (let c = 0; c < b.numberOfChannels; c++) out.push(await b64(b.getChannelData(c))); return out; };
// Runs a Sound for some seconds, faster than real time. setup(s, at): at(t, f) does f at that moment, like the game would.
window.take = async (seconds, setup) => {
  const c = new OfflineAudioContext(2, seconds * 48000, 48000), s = new M.Sound(c), plan = new Map();
  s.ahead = seconds;
  const at = (t, f) => { const k = Math.max(0, Math.round(t * 375)); plan.has(k) ? plan.get(k).push(f) : plan.set(k, [f]); };
  setup(s, at);
  for (const [k, fs] of plan) if (k) c.suspend(k / 375).then(() => { fs.forEach((f) => f()); c.resume(); }); else fs.forEach((f) => f());
  return dump(await c.startRendering());
};"""
arr = lambda chs: np.stack([np.frombuffer(base64.b64decode(c), np.float32) for c in chs])
bad = []


def check(what, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + what, "" if ok else more)
    if not ok: bad.append(what)


s = serve.server(0)
threading.Thread(target=s.serve_forever, daemon=True).start()
with Browser(500, 300, gpu=False) as b:
    b.goto(f"http://127.0.0.1:{s.server_port}/dev/engine.html")
    b.wait("window.ready")
    b.eval("import('/js/sound.js').then((m) => { window.M = m; return true; })")
    b.eval(HELP + "true")
    rows = b.eval("""Object.entries(M.CLIPS).flatMap(([n, c]) => Array.from({ length: c[0] * c[1] }, (_, i) => { const x = M.clip(n, Math.floor(i / c[1]), i % c[1]), ch = [...Array(x.numberOfChannels).keys()].map((k) => x.getChannelData(k));
      let top = 0, end = 0, nan = 0; for (const d of ch) { for (const v of d) { if (v !== v) nan++; const a = Math.abs(v); if (a > top) top = a; } end = Math.max(end, Math.abs(d[d.length - 1]), Math.abs(d[0])); }
      return [n, i, c[3], M.loudness(ch), top, end, nan, x.duration]; }))""", 60)
    check(f"{len(rows)} recordings, all as loud as planned", all(abs(r[2] - r[3]) < 1.2 for r in rows), [r[:4] for r in rows if abs(r[2] - r[3]) >= 1.2][:6])
    check("none clips, none starts or ends with a click", all(r[4] < 0.8 and r[5] < 0.02 and not r[6] for r in rows), [r for r in rows if r[4] >= 0.8 or r[5] >= 0.02 or r[6]][:4])
    events = b.eval("import('/js/engine.js').then((e) => e.EV.filter((n) => n !== 'NONE' && !M.EVENTS[n]))")
    check("every event of the engine has a sound", not events, events)
    songs = {}
    for name, tension, seconds in (("title", 0, 12), ("match", 0.2, 12), ("match", 1, 12), ("overtime", 1, 8), ("win", 1, 6), ("lose", 1, 6), ("draw", 1, 6)):
        x = songs[f"{name}-{tension}"] = arr(b.eval(f"take({seconds}, (s) => {{ s.music('{name}', {{ tension: {tension} }}); s.pump(); }})", 60))
        rms = 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-9)
        check(f"tune {name} at tension {tension}: {rms:.0f} dB on average, peak {20 * np.log10(np.abs(x).max()):.0f} dB", -52 < rms < -18 and np.abs(x).max() < 0.95 and not np.isnan(x).any())
    # everything at once: both hamsters rolling and winding up, ten events a second, the cat, music
    x = songs["busy"] = arr(b.eval("""take(10, (s, at) => { const n = Object.keys(M.EVENTS).filter((k) => k !== 'END'); s.music('match', { tension: 1 }); s.pump();
      const small = ['GRAB', 'STORE', 'PART_DONE', 'RAID', 'OPEN', 'NUT_FALL', 'SPILL'];
      for (let i = 0; i < 100; i++) at(i / 10, () => s.event({ type: n[(i * 7) % n.length], who: i % 2, n: small.includes(n[(i * 7) % n.length]) ? i % 2 : (i * 13) % 120 }, { me: i % 2 === 0, pan: Math.sin(i), near: 1 }));
      for (let i = 0; i < 600; i += 2) at(i / 60, () => { [0, 1].forEach((k) => { s.rolling(k, { speed: 9 + 5 * Math.sin(i / 40 + k), grounded: true, surface: 'felt', near: 1 }); s.winding(k, (i % 90) / 90); }); s.cat((i % 200) / 200); }); })""", 100))
    check(f"everything at once stays below the ceiling: peak {20 * np.log10(np.abs(x).max()):.1f} dB", np.abs(x).max() < 0.99 and np.abs(x).max() > 0.1 and not np.isnan(x).any())
    x = arr(b.eval("take(2, (s, at) => { s.event({ type: 'STORE', who: 0, n: 26 }); at(.3, () => s.event({ type: 'GRAB', who: 0, n: 0 })); at(1, () => s.event({ type: 'RAM', who: 0, n: undefined }, { pan: NaN })); at(1.2, () => s.event({ type: 'RAM', who: 0, n: 1 })); })", 60))
    check("nonsense numbers do not spoil the mix", not np.isnan(x).any() and np.abs(x[:, 60000:]).max() > 0.05)
    check("no script errors", not [l for l in b.log if "404" not in l], b.log[:3])
if "--wav" in sys.argv:
    os.makedirs(os.path.join(ROOT, "tmp", "sound"), exist_ok=True)
    for n, x in songs.items():
        with wave.open(os.path.join(ROOT, "tmp", "sound", n + ".wav"), "wb") as w:
            w.setnchannels(2), w.setsampwidth(2), w.setframerate(48000), w.writeframes((np.clip(x.T, -1, 1) * 32767).astype("<i2").tobytes())
sys.exit(bool(bad))
