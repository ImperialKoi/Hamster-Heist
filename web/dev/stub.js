// Stand-ins for hud.js, screens.js and sound.js that only write down what they are told.
const log = (window.calls = []);
const spy = (kind, quiet) => class {
  constructor(root, o) { this.o = o; this.open = null; const me = this;
    return new Proxy(this, { get(t, k) { if (k in t) return t[k]; if (k === 'open') return t.open;
      return (...a) => { if (k === 'show') t.open = a[0]; if (k === 'hide') t.open = null; if (!quiet.includes(k)) { log.push([kind, k, JSON.stringify(a, (q, v) => typeof v === 'function' ? 'fn' : v)?.slice(0, 160)]); const d = document.getElementById('log'); if (d) d.textContent = log.slice(-14).map((l) => l.join(' ')).join('\n'); } }; }, set(t, k, v) { t[k] = v; return true; } }); }
};
export const Hud = spy('hud', ['update', 'replayAt', 'goal']), Screens = spy('screens', []), Sound = spy('sound', ['rolling', 'winding', 'cat', 'music', 'event', 'unlock']);
