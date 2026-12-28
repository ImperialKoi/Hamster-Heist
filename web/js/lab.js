// The training lab: watch the AI learn. Reads what the trainer writes (report() and save_replay() in trainer/train.c) through serve.py, or the
// copy of the shipped AI's training in ai/history/. Looks for news every few seconds and changes only what is new on the page.
import { STAGES, loadEngine } from './engine.js';

const EVERY = 5, STALE = 180;                                   // seconds between looks; without news for this long a run has stopped
const DUELS = 6, LAST = 7;                                      // lessons count from 0 in here: from DUELS on there is a rival and strength is measured
const NEEDED = [0.97, 0.85, 0.95, 0.85, 0.9, 0.85, 0.8, 2];     // MASTERED in trainer/train.c; status.json only has it for the current lesson
const BOTS = [['rookie', 700], ['forager', 1000], ['bully', 1190], ['raider', 1240]];   // BOT_ELO in trainer/train.c
const HOT = 80;                                                 // degrees: the Pi slows itself down from here on
// Written next to the point where half of its tries worked for the first time.
const TRICKS = ['learned to\nsteer here', 'learned to\njump here', 'learned to stuff\nits cheeks here', 'learned to\nclimb here', 'learned to\npush here', 'learned to\ndodge the cat', 'learned to\nwin here', 'wins every\nother match'];

const $ = (s, el = document) => el.querySelector(s);
const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => `&#${c.charCodeAt()};`);
const mean = (xs, a, b) => { let s = 0; for (let i = a; i < b; i++) s += xs[i]; return s / (b - a); };
const seen = new WeakMap();
function put(el, html) {                                        // sets the content, but only if it changed: nothing flickers, nothing loses its focus
  if (seen.get(el) === html) return;
  seen.set(el, html);
  el.innerHTML = html;
}

// ----------------------------------------------------------------------------------------------------------------- words
const num = (x, d = 0) => x.toLocaleString('en', { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (x) => `${Math.floor(x * 100 + 1e-6)} %`;           // rounded down, so that 95 % means 95 % was really reached
const short = (n) => n < 1e5 ? num(n) : n < 999500 ? `${num(n / 1e3)}k` : `${num(n / 1e6, 1)}M`;
const some = (n, word) => `${num(n)} ${word}${n === 1 ? '' : 's'}`;
const clock = (s) => s < 59.95 ? `${num(s, 1)} s` : `${Math.floor(Math.round(s) / 60)}:${String(Math.round(s) % 60).padStart(2, '0')}`;
function span(h) {                                              // a length of time in words
  const m = h * 60;
  if (m < 1.5) return `${Math.round(m * 60)} s`;
  if (m < 90) return `${Math.round(m)} min`;
  if (h < 10) return `${Math.floor(Math.round(m) / 60)} h${Math.round(m) % 60 ? ` ${Math.round(m) % 60} min` : ''}`;
  if (h < 36) return `${Math.round(h)} h`;
  const hours = Math.round(h), d = Math.floor(hours / 24);
  return d > 700 ? `${num(h / 8766, 1)} years` : `${some(d, 'day')}${hours % 24 && d < 30 ? ` ${hours % 24} h` : ''}`;
}
function when(t) {                                              // a moment, as people say it
  const d = new Date(t * 1000), days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(d).setHours(0, 0, 0, 0)) / 864e5);
  return `${days === 0 ? 'today' : days === 1 ? 'yesterday' : d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })}, ${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
}

// ----------------------------------------------------------------------------------------------------------------- files
const ask = async (url) => { const r = await fetch(url); return r.ok ? r.json() : null; };
const text = new TextDecoder();

// A text file that only ever grows. more() fetches what was added and returns the finished lines; a half-written last one waits for the next time.
class Tail {
  constructor(url, live) { this.url = url; this.live = live; this.at = 0; }
  async more() {
    if (this.at && !this.live) return [];
    const r = await fetch(this.live ? `${this.url}?from=${this.at}` : this.url);
    if (!r.ok) return [];
    const bytes = new Uint8Array(await r.arrayBuffer()), end = bytes.lastIndexOf(10) + 1;
    this.at += end;
    return end ? text.decode(bytes.subarray(0, end - 1)).split('\n') : [];
  }
}

// log.csv as columns of numbers.
class Log {
  constructor() { this.n = 0; this.names = []; }
  add(lines) {
    for (const line of lines) {
      const v = line.trim().split(',');
      if (v[0] === 'hours') this.head(v);
      if (v.length !== this.names.length) continue;             // a power cut in the middle of a line
      const row = v.map(Number);
      if (row.some(Number.isNaN)) continue;
      while (this.n && this.hours[this.n - 1] >= row[0]) this.n--;   // after a power cut the training goes back to its last checkpoint; what came after never happened
      if (this.n === this.hours.length) for (const c of this.names) this[c] = grown(this[c], this.n * 2);
      this.names.forEach((c, i) => { this[c][this.n] = row[i]; });
      this.n++;
    }
  }
  head(names) {
    this.names = names;
    for (const c of names) this[c] = grown(this[c] ?? [], Math.max(1024, this.n * 2));
  }
  find(column, x) {                                             // the first row where a column that only grows has reached x
    let a = 0, b = this.n;
    while (a < b) { const m = (a + b) >> 1; if (this[column][m] < x) a = m + 1; else b = m; }
    return a;
  }
  hoursAt(round) {
    const i = this.find('round', round), r0 = i ? this.round[i - 1] : 0, h0 = i ? this.hours[i - 1] : 0;
    return i === this.n ? h0 : h0 + (this.hours[i] - h0) * (round - r0) / (this.round[i] - r0 || 1);
  }
}
const grown = (a, n) => { const b = new Float64Array(n); b.set(a); return b; };

const kindOf = (why) => /fastest/.test(why) ? 'fastest' : /comeback/.test(why) ? 'comeback' : /lead changes/.test(why) ? 'thriller' : 'round';

// Everything the page knows about one training run.
class Run {
  constructor(name, live) { this.name = name; this.live = live; this.begin(); }
  begin() {
    const base = this.live ? `/runs/${this.name}/` : 'ai/history/';
    Object.assign(this, { base, log: new Log(), replays: [], brains: [], looks: 0, csv: new Tail(`${base}log.csv`, this.live), index: new Tail(`${base}replays/index.jsonl`, this.live) });
  }
  async read(status) {
    if (this.log.n && status.hours < this.log.hours[this.log.n - 1] - 0.02) this.begin();       // started over, or back to a checkpoint: read it all again
    const snap = this.live && (this.looks++ % 12 === 0 || status.stage !== this.status?.stage);  // snapshots are rare, no need to look every time
    const [rows, more, brains] = await Promise.all([this.csv.more(), this.live ? this.index.more() : this.looks++ ? [] : ask('replays/index.json').then((q) => q ?? []), snap && ask(`${this.base}brains/`)]);
    this.status = status;
    this.log.add(rows);
    for (const q of more) {
      try {
        const r = typeof q === 'string' ? JSON.parse(q) : q;
        this.replays.push({ ...r, kind: kindOf(r.why), url: `index.html?replay=${this.live ? `${this.base}replays/` : ''}${r.file}` });
      } catch { /* cut off by a power cut */ }
    }
    if (brains) this.brains = brains.sort((a, b) => a.round - b.round);
  }
  needed(k) { return this.status.stages[k]?.needed ?? (k === this.status.stage - 1 ? this.status.needed : NEEDED[k]); }
  // Where lesson k is in the log (rows a to b), and when it began and ended. Quick lessons can be over before the first note.
  lesson(k) {
    const { log, brains, status } = this, a = log.find('stage', k + 1), b = log.find('stage', k + 2), done = k < status.stage - 1;
    const end = (i, row) => brains.findLast((q) => q.stage === i + 1)?.round ?? (row ? log.round[row - 1] : 0);   // a snapshot is saved whenever a lesson is mastered
    const from = k ? end(k - 1, a) : 0, to = done ? end(k, b) : status.round;
    return { a, b, done, from, to, begin: log.hoursAt(from), hours: Math.max(0, (done ? log.hoursAt(to) : status.hours) - log.hoursAt(from)) };
  }
}

// ----------------------------------------------------------------------------------------------------------------- graphs
const nice = (x) => { const p = 10 ** Math.floor(Math.log10(x)), m = x / p; return (m < 1.001 ? 1 : m < 2.001 ? 2 : m < 5.001 ? 5 : 10) * p; };
const CLOCK = { minutes: [1, 2, 5, 10, 15, 30], hours: [1, 2, 3, 6, 12, 24], days: [1, 2, 5, 10] };
const between = (a, b, step) => { const out = []; for (let i = Math.ceil(a / step - 1e-6) || 0; i * step <= b + step * 1e-6; i++) out.push(i * step); return out; };
const places = (step) => Math.max(0, -Math.floor(Math.log10(step) + 1e-6));

// The axis along the bottom, in units that keep the numbers short.
const along = (axis, a, b) => (n) => {
  const [div, unit, name] = axis === 'round' ? (b < 1e6 ? [1, '', 'rounds played'] : [1e6, '', 'million rounds played']) : b - a < 1.5 ? [1 / 60, 'minutes', 'minutes of training'] : b - a < 60 ? [1, 'hours', 'hours of training'] : [24, 'days', 'days of training'];
  const raw = Math.max((b - a) / div / n, 1e-6), step = CLOCK[unit]?.find((s) => s >= raw && raw > 0.5) ?? nice(raw);
  return { range: [a, b], step: step * div, at: between(a / div, b / div, step).map((v) => [v * div, num(v, places(step))]), name };
};
// The axis up the side for values from lo to hi, ending on round numbers.
function upright(name, lo, hi, n) {
  const step = nice(Math.max(hi - lo, 1e-9) / n), a = Math.floor(lo / step * 2 + 1e-6) * step / 2, b = Math.ceil(hi / step * 2 - 1e-6) * step / 2;
  return { range: [a, b], step, at: between(a, b, step).map((v) => [v, num(v, places(step))]), name };
}
const SHARE = { range: [0, 1], step: 0.5, at: [[0, '0'], [0.5, '50'], [1, '100 %']] };

// Rows a to b of a log for drawing. If there are many, each stretch of the given width becomes one point that keeps its average, lowest and highest
// value, so that no spike gets lost. The stretches stay put when new rows arrive.
function thin(log, column, axis, a, b, width, f = (v) => v) {
  const xs = log[axis], ys = log[column], out = [];
  let cell = null, p;
  for (let i = a; i < b; i++) {
    const c = width ? Math.floor(xs[i] / width) : i, y = f(ys[i]);
    if (c !== cell) { cell = c; p = { x: 0, y: 0, lo: y, hi: y, n: 0, row: i }; out.push(p); }
    p.x += xs[i]; p.y += y; p.n++; p.row = i;
    if (y < p.lo) p.lo = y;
    if (y > p.hi) p.hi = y;
  }
  for (const q of out) { q.x /= q.n; q.y /= q.n; }
  return out;
}
const widthFor = (log, axis, a, b, points) => b - a <= points ? 0 : nice((log[axis][b - 1] - log[axis][a]) / points);

let rem = 16;
const pen = document.createElement('canvas').getContext('2d');
const wide = (s, size, font) => { pen.font = `${size}px ${font}`; return pen.measureText(s).width; };
// Where a hand-written note may stand, seen from its point, best places first (0 = level with it).
const SPOTS = [[1.2, -1.7], [-1.2, -1.7], [1.2, 1.7], [-1.2, 1.7], [-1.4, 0], [1.4, 0], [-2.4, 0], [2.4, 0], [0.8, 0.8], [-0.8, -0.8], [2.6, -3], [-2.6, -3], [2.6, 3], [-2.6, 3], [4.5, -1], [-4.5, -1], [4.5, 1], [-4.5, 1], [5, -5], [-5, -5], [5, 5], [-5, 5], [8, -2.5], [-8, -2.5], [8, 2.5], [-8, 2.5]];

const tip = $('#tip');
const sizes = new ResizeObserver((list) => {
  rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
  for (const e of list) { const g = e.target.graph; g.w = Math.round(e.contentRect.width); g.h = Math.round(e.contentRect.height); g.paint(); }
});

// One graph on squared paper. draw(spec) with
//   x, y     along(..) without its last argument, upright()       lines  [{ ink, pts, band }] points from thin()
//   refs     [[text, y], ...] dashed lines to compare with       walls  [[x, text], ...] upright lines, e.g. the start of a lesson
//   dots     [{ x, y }] marks on the line                        notes  [{ x, y, text }] written by hand next to a point
//   tip      (point) => html, what the paper slip says           blank  a sentence instead of a graph
class Graph {
  constructor(el, { zoom, label }) {
    Object.assign(this, { el, zoom, marks: [], w: 0 });
    el.graph = this;
    el.className = `graph ${zoom ? 'zooms' : ''}`;
    el.tabIndex = 0;
    el.setAttribute('role', 'img');
    el.setAttribute('aria-label', label);
    el.innerHTML = '<svg><g></g><g class="hover"></g></svg><p class="hand blank"></p>';
    [this.ink, this.hover] = el.querySelectorAll('g');
    this.blank = $('.blank', el);
    el.addEventListener('pointerdown', (e) => this.down(e));
    el.addEventListener('pointermove', (e) => this.move(e));
    el.addEventListener('pointerup', (e) => this.up(e));
    el.addEventListener('pointerleave', (e) => { if (e.pointerType !== 'touch') this.leave(); });
    el.addEventListener('dblclick', () => zoom?.(null));
    el.addEventListener('keydown', (e) => this.key(e));
    el.addEventListener('blur', () => this.leave());
    sizes.observe(el);
  }
  draw(spec) { this.spec = spec; this.paint(); }

  paint() {
    const { w, h, spec: s } = this;
    if (!w || !s) return;
    put(this.blank, s.blank ?? '');
    if (s.blank) this.leave();
    const small = 0.8 * rem, hand = 1.15 * rem;
    const l = Math.max(...s.y.at.map((q) => wide(q[1], small, 'Baloo'))) + 0.75 * rem, r = w - 0.7 * rem, t = (s.y.name || s.walls?.some((q) => q[1]) ? 1.9 : 0.8) * rem, b = h - 2.7 * rem;
    let across;                                                 // as many numbers along the bottom as fit
    for (let n = 11; n > 1; n--) { across = s.x(n); if (across.at.reduce((sum, q) => sum + wide(q[1], small, 'Baloo') + 1.1 * rem, 0) < r - l) break; }
    const [x0, x1] = this.range = across.range, [y0, y1] = s.y.range, X = (v) => l + (v - x0) / (x1 - x0 || 1) * (r - l), Y = (v) => b - (v - y0) / (y1 - y0 || 1) * (b - t);
    Object.assign(this, { X, Y, l, r, t, b });
    const f = (v) => v.toFixed(1);

    // The paper: the bold lines carry the numbers, the fine squares divide them evenly.
    const fine = (axis, px) => axis.step / ([10, 5, 2].find((k) => px / k >= 0.5 * rem) ?? 1);
    const bars = (at, sideways) => at.map((v) => sideways ? `M${f(l)} ${f(Y(v))}H${f(r)}` : `M${f(X(v))} ${f(t)}V${f(b)}`).join('');
    let out = `<path class="fine" d="${bars(between(x0, x1, fine(across, X(x0 + across.step) - l)))}${bars(between(y0, y1, fine(s.y, b - Y(y0 + s.y.step))), 1)}"/><path class="bold" d="${bars(across.at.map((q) => q[0]))}${bars(s.y.at.map((q) => q[0]), 1)}"/>`;
    out += `<path class="axis" d="M${f(l)} ${f(t - 3)}V${f(b)}H${f(r + 3)}"/>`;
    for (const [v, name] of s.y.at) out += `<text class="num" text-anchor="end" x="${f(l - 0.4 * rem)}" y="${f(Y(v) + small * 0.33)}">${name}</text>`;
    let end = -99;
    for (const [v, name] of across.at) {
      const half = wide(name, small, 'Baloo') / 2, x = clamp(X(v), half, w - half);
      if (x - half < end) continue;                             // no room for this one
      end = x + half + 0.5 * rem;
      out += `<text class="num" text-anchor="middle" x="${f(x)}" y="${f(b + 1.15 * rem)}">${name}</text>`;
    }
    out += `<text text-anchor="middle" x="${f((l + r) / 2)}" y="${f(h - 0.35 * rem)}">${across.name}</text>`;

    if (s.y.name) out += `<text x="1" y="${f(t - 0.55 * rem)}">${s.y.name}</text>`;

    const taken = [];                                           // rectangles that already have writing in them
    const names = (s.walls ?? []).map(([x, name]) => { const long = wide(name ?? '', small, 'Baloo'); return [Math.min(Math.max(X(x) + 0.3 * rem, wide(s.y.name ?? '', small, 'Baloo') + 1.2 * rem), r - long), long]; });
    for (const [i, [x, name]] of (s.walls ?? []).entries()) {
      out += `<path class="wall" d="M${f(X(x))} ${f(t - (name ? 0.4 * rem : 0))}V${f(b)}"/>`;
      const [at, long] = names[i];
      if (!name || at + long + 0.6 * rem > (names[i + 1]?.[0] ?? w * 2)) continue;                                   // no room before the next one
      out += `<text class="num" x="${f(at)}" y="${f(t - 0.55 * rem)}">${name}</text>`;
    }
    const high = new Float32Array(w + 2).fill(1e9), low = new Float32Array(w + 2).fill(-1e9);   // what the lines cover in every column of pixels
    for (const { pts } of s.lines) {
      for (let i = 0; i + 1 < pts.length; i++) {
        const p = pts[i], q = pts[i + 1], a = X(p.x), d = X(q.x) - a || 1;
        for (let x = Math.max(0, Math.floor(a)); x <= Math.min(w, X(q.x) + 1); x++) {
          const k = clamp((x - a) / d, 0, 1);
          high[x] = Math.min(high[x], Y(p.hi + (q.hi - p.hi) * k));
          low[x] = Math.max(low[x], Y(p.lo + (q.lo - p.lo) * k));
        }
      }
    }
    const free = (x, y, tw, th, roof = t) => {
      if (x < l + 2 || x + tw > r || y < roof || y + th > b - 2 || taken.some((q) => x < q[2] && x + tw > q[0] && y < q[3] && y + th > q[1])) return false;
      for (let i = Math.floor(x); i <= x + tw; i++) if (high[i] < y + th + 3 && low[i] > y - 3) return false;
      return true;
    };
    const refs = (s.refs ?? []).filter((q) => q[1] >= y0 && q[1] <= y1);
    for (const [label, v] of refs) {
      const tw = wide(label, small, 'Baloo'), th = small * 1.15, y = Y(v), near = (way) => refs.some((q) => (q[1] - v) * way > 0 && Math.abs(Y(q[1]) - y) < 2.6 * th);
      out += `<path class="ref" d="M${f(l)} ${f(y)}H${f(r)}"/>`;
      // Where the line leaves room, above or below its own dashes
      let at = null;
      for (let x = l + 0.4 * rem; x + tw < r && !at; x += rem) for (const top of near(1) ? [y + 2] : near(-1) ? [y - th - 1] : [y - th - 1, y + 2]) if (!at && free(x - 5, top, tw + 10, th, t - th)) at = [x, top];
      if (!at) at = [l + 0.4 * rem, near(1) ? y + 2 : y - th - 1];
      taken.push([at[0], at[1], at[0] + tw, at[1] + th]);
      out += `<text class="num halo" x="${f(at[0])}" y="${f(at[1] + th * 0.8)}">${label}</text>`;
    }
    for (const q of s.lines) {
      const p = q.pts;
      if (q.band) out += `<path class="band ${q.ink}" d="M${p.map((v) => `${f(X(v.x))} ${f(Y(v.hi))}`).join('L')}L${p.map((v) => `${f(X(v.x))} ${f(Y(v.lo))}`).reverse().join('L')}Z"/>`;
      out += `<path class="line ${q.ink}" d="M${p.map((v) => `${f(X(v.x))} ${f(Y(v.y))}`).join('L')}${p.length === 1 ? 'h.1' : ''}"/>`;
      if (p.length < 12) out += p.map((v) => `<circle class="spot ${q.ink}" cx="${f(X(v.x))}" cy="${f(Y(v.y))}" r="${f(0.17 * rem)}"/>`).join('');
    }
    for (const q of s.dots ?? []) out += `<circle class="dot" cx="${f(X(q.x))}" cy="${f(Y(q.y))}" r="${f(0.27 * rem)}"/>`;

    // Notes look for a free spot near their point, where they cover neither a line nor other writing. No room, no note.
    for (const n of s.notes ?? []) {
      const px = X(n.x), py = Y(n.y), rows = n.text.split('\n'), size = hand * (n.big ? 1.2 : 1), tw = Math.max(...rows.map((q) => wide(q, size, 'Hand'))), th = rows.length * size;
      for (const [dx, dy] of SPOTS) {
        const x = px + dx * rem - (dx < 0 ? tw : 0), y = py + dy * rem - (dy < 0 ? th : dy ? 0 : th / 2);
        if (!free(x - 3, y, tw + 6, th)) continue;
        taken.push([x - 6, y - 3, x + tw + 6, y + th + 3]);
        const sx = dy ? clamp(px, x + 5, x + tw - 5) : dx < 0 ? x + tw + 3 : x - 3, sy = dy < 0 ? y + th + 1 : dy ? y - 1 : py + 0.25 * rem, d = Math.hypot(px - sx, py - sy), ex = px + (sx - px) * 7 / d, ey = py + (sy - py) * 7 / d;
        const cx = (sx + ex) / 2 + (ey - sy) * 0.22, cy = (sy + ey) / 2 - (ex - sx) * 0.22, turn = Math.atan2(ey - cy, ex - cx), head = (a) => `${f(ex - 6.5 * Math.cos(turn + a))} ${f(ey - 6.5 * Math.sin(turn + a))}`;
        if (d > 13) out += `<path class="arrow" d="M${f(sx)} ${f(sy)}Q${f(cx)} ${f(cy)} ${f(ex)} ${f(ey)}M${head(0.5)}L${f(ex)} ${f(ey)}L${head(-0.5)}"/>`;
        out += rows.map((q, i) => `<text class="note${n.big ? ' big' : ''}" x="${f(x)}" y="${f(y + (i + 0.8) * size)}">${q}</text>`).join('');
        break;
      }
    }
    put(this.ink, s.blank ? '' : out);
    this.marks = s.blank ? [] : s.lines.flatMap((q) => q.pts).map((p) => p.x).sort((a, b) => a - b).filter((x, i, xs) => x !== xs[i - 1]);
    if (this.at !== undefined) this.show(this.at);
  }

  // Shows the values at the point nearest to x: a thin line across the paper, and a slip with the numbers.
  show(x, cx, cy) {
    if (!this.marks.length) return;
    let best = this.marks[0];
    for (const m of this.marks) if (Math.abs(m - x) < Math.abs(best - x)) best = m;
    this.at = best;
    const pts = this.spec.lines.map((q) => q.pts.find((p) => p.x === best)), box = this.el.getBoundingClientRect(), px = this.X(best);
    put(this.hover, `<path d="M${px} ${this.t}V${this.b}"/>${pts.map((p, i) => p ? `<circle class="${this.spec.lines[i].ink}" cx="${px}" cy="${this.Y(p.y)}" r="${0.32 * rem}"/>` : '').join('')}`);
    put(tip, this.spec.tip(pts));
    tip.hidden = false;
    const y = cy ?? box.top + this.t + 8, left = box.left + px;
    tip.style.left = `${clamp(left + (left > innerWidth * 0.6 ? -tip.offsetWidth - 16 : 16), 6, innerWidth - tip.offsetWidth - 6)}px`;
    tip.style.top = `${clamp(y - tip.offsetHeight - 14, 6, innerHeight - tip.offsetHeight - 6)}px`;
  }
  leave() {
    if (this.at === undefined) return;
    this.at = this.from = undefined;
    put(this.hover, '');
    tip.hidden = true;
  }
  value(e) { const [a, b] = this.range; return clamp(a + (e.clientX - this.el.getBoundingClientRect().left - this.l) / (this.r - this.l) * (b - a), a, b); }
  down(e) {
    if (!this.marks.length) return;
    this.show(this.value(e), e.clientX, e.clientY);
    if (this.zoom && e.pointerType === 'mouse' && e.button === 0) { this.from = this.value(e); this.el.setPointerCapture(e.pointerId); }
  }
  move(e) {
    if (!this.marks.length) return;
    const x = this.value(e);
    this.show(x, e.clientX, e.clientY);
    if (this.from === undefined) return;
    const a = this.X(Math.min(x, this.from)), b = this.X(Math.max(x, this.from));
    put(this.hover, `<rect x="${a}" y="${this.t}" width="${b - a}" height="${this.b - this.t}"/>`);
  }
  up(e) {
    const a = this.from, b = a === undefined ? 0 : this.value(e);
    this.from = undefined;
    if (a !== undefined && Math.abs(this.X(a) - this.X(b)) > 8) { this.leave(); this.zoom(Math.min(a, b), Math.max(a, b)); }
  }
  key(e) {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key], m = this.marks;
    if (e.key === 'Escape') { this.leave(); this.zoom?.(null); }
    if (!step || !m.length) return;
    e.preventDefault();
    this.show(this.at === undefined ? m[m.length - 1] : m[clamp(m.indexOf(this.at) + step * (e.shiftKey ? 10 : 1), 0, m.length - 1)]);
  }
}
document.addEventListener('pointerdown', (e) => { if (!e.target.closest('.graph')) for (const g of document.querySelectorAll('.graph')) g.graph.leave(); });

const slip = (title, rows) => `<b>${title}</b>${rows.map(([value, name, ink]) => `<span>${ink ? `<i class="${ink === 'dot' ? '' : 'line '}${ink}"></i>` : ''}<strong>${value}</strong> ${name}</span>`).join('')}`;
const table = (head, rows) => `<table><tr>${head.map((q) => `<th>${q}</th>`).join('')}</tr>${rows.map((r) => `<tr>${r.map((q) => `<td>${q}</td>`).join('')}</tr>`).join('')}</table>`;
// The same numbers as a table, only worked out while it is open.
function numbers(section, make) {
  const box = $(':scope > .numbers', section);
  box.ontoggle = () => { if (box.open) put($('.scroll', box), make()); };
  if (box.open) box.ontoggle();
}

// ----------------------------------------------------------------------------------------------------------------- the page
// What the user has chosen. Survives refreshes, and coming back from watching a replay.
const view = { run: null, lesson: null, axis: 'round', last: 0, zoom: null, kind: 'records', of: null, skip: 0, inside: false, scroll: 0 };
try { Object.assign(view, JSON.parse(sessionStorage.getItem('lab'))); } catch { /* nothing stored */ }
view.run = new URLSearchParams(location.search).get('run') ?? view.run;
const remember = () => { try { sessionStorage.setItem('lab', JSON.stringify({ ...view, scroll: scrollY })); } catch { /* private window */ } };
const choose = (change) => { Object.assign(view, change); draw(); };

const known = new Map();                                        // the runs, by name
let list = [], run = null, lost = 0, now = 0, skew = 0, timer;  // now: seconds on the clock of the computer that trains; skew: how far ours is ahead of it

// A row of paper tags to choose from: [value, text, pressed, note]
const tags = (el, name, items) => put(el, items.map(([value, label, on, note]) => `<button data-${name}="${value}" aria-pressed="${!!on}"${note ? ` title="${note}"` : ''}>${label}</button>`).join(''));
const block = (k) => `<svg class="block"><use href="#lesson-${k + 1}"/></svg>`;
const duel = (k) => k >= DUELS;
const full = (k) => 1000 * (STAGES[k].parts ?? [1, 1, 1, 1, 1, 2, 1, 3][k]);       // the points of a finished list
const meter = (v, need, state) => `<span class="meter ${state}" style="--v:${(clamp(v, 0, 1) * 100).toFixed(1)}%${need <= 1 ? `;--n:${need * 100}%` : ''}"><i></i>${need <= 1 ? '<b></b>' : ''}</span>`;

function drawRuns() {
  const few = list.length > 5 ? list.slice(0, 4) : list, rest = list.slice(few.length), on = (q) => now - q.status.time < STALE;
  put($('#runs'), few.map((q) => `<button class="tab" data-run="${esc(q.name)}" aria-pressed="${q.name === run.name}"><b>${esc(q.name)}</b> <span class="hand">${on(q) ? 'running' : span(q.status.hours)}</span></button>`).join('')
    + (rest.length ? `<select aria-label="Older runs"><option value="">older runs</option>${rest.map((q) => `<option value="${esc(q.name)}"${q.name === run.name ? ' selected' : ''}>${esc(q.name)}, ${span(q.status.hours)}</option>`).join('')}</select>` : ''));
}

function drawNow() {
  const s = run.status, log = run.log, age = now - s.time, on = run.live && !lost && age < STALE, state = lost ? 'lost' : on ? 'on' : 'off';
  document.body.dataset.state = state;
  const at = when(s.time + (Math.abs(skew) > 90 ? skew : 0));   // a Pi without internet can have the wrong time
  $('#stamp').textContent = { on: 'Running', off: run.live ? 'Stopped' : 'Finished', lost: 'No answer' }[state];
  put($('#since'), lost ? `The computer that trains has not answered since ${when(lost)}. Trying again.` : on ? `last note ${age < 60 ? `${Math.max(0, Math.round(age))} s` : span(age / 3600)} ago`
    : run.live ? `The last note is from ${at}. Start it again with the same command and it goes on where it stopped.` : `This is how the hamster in the game was trained. The last note is from ${at}.`);
  const played = s.decisions / 12 / 3600, each = s.per_second / 12 / 3600;                      // a decision is a twelfth of a second of one hamster's life
  const facts = [['Practised for', span(s.hours), `${span(played)} of play`], ['Rounds played', num(s.round), 'one round is one match'], ['Decisions a second', num(s.per_second), `that is ${span(each)} of play`]];
  if (s.temperature > 0) facts.push(['Temperature', `${num(s.temperature)} °C`, `too hot from ${HOT} °C`]);
  put($('#facts'), facts.map(([name, value, note]) => `<div><dt>${name}</dt><dd>${value}</dd><dd class="hand">${note}</dd></div>`).join(''));

  const checks = [];
  if (on) {
    checks.push(['good', 'it is practising']);
    if (s.temperature > 0) checks.push(s.temperature >= HOT ? ['bad', `too hot: ${num(s.temperature)} °C. Give it some air`] : s.temperature >= HOT - 5 ? ['warn', `rather warm: ${num(s.temperature)} °C`] : ['good', 'cool enough']);
    if (log.n > 20) {
      const usual = [...log.per_second.subarray(Math.max(0, log.n - 240), log.n)].sort((a, b) => a - b), mid = usual[usual.length >> 1], speed = mean(log.per_second, log.n - 3, log.n) / mid;
      checks.push(speed < 0.7 ? ['warn', `slower than usual: ${Math.round(speed * 100)} % of its normal speed`] : ['good', 'as fast as usual']);
    }
    const w = s.stages[s.stage - 1].rounds;
    if (log.n && !w) checks.push(['good', 'has just started a new lesson']);
  }
  put($('#health'), checks.map(([kind, what]) => `<li class="${kind}"><svg viewBox="0 0 24 24"><use href="#${kind}"/></svg>${what}</li>`).join(''));
  document.title = `${on ? `${s.needed <= 1 ? `${pct(s.mastery)} ${STAGES[s.stage - 1].title}` : `Strength ${num(s.elo)}`}` : $('#stamp').textContent} · Training lab`;
}

// How a lesson has gone lately, in words.
function trend(k) {
  const { log } = run, { a, b } = run.lesson(k), n = b - a, w = Math.max(2, Math.floor(n / 20)), back = Math.max(4, Math.floor(n / 4));
  if (n < 8) return '';
  const last = mean(log.mastery, b - w, b), then = mean(log.mastery, b - back - w, b - back), time = span(log.hours[b - 1] - log.hours[b - 1 - back]);
  return last - then > 0.03 ? `Up from ${pct(then)} in the last ${time}.` : last - then < -0.03 ? `Down from ${pct(then)} in the last ${time}, that happens.` : `About the same for ${time}.`;
}

const path = $('#path');
path.innerHTML = STAGES.map((s, k) => `<li><button class="toy" data-lesson="${k}">${block(k)}<i></i></button><div></div></li>`).join('');
function drawSchool() {
  const s = run.status, cur = s.stage - 1, open = view.lesson ?? cur;
  const said = duel(cur) ? `it wins <mark>${pct(s.mastery)}</mark> of its matches against the scripted bots` : `<mark>${pct(s.mastery)}</mark> of its tries work`;
  put($('#school-answer'), cur === LAST ? `${STAGES[cur].title}, the whole game: ${said}.` : `Lesson ${cur + 1}, ${STAGES[cur].title}: ${said}. It moves on at ${pct(s.needed)}.`);
  STAGES.forEach((st, k) => {
    const li = path.children[k], q = s.stages[k] ?? {}, need = run.needed(k), state = k === cur ? 'now' : k > cur ? 'todo' : !q.rounds ? 'skipped' : q.mastery < need - 0.15 ? 'rusty' : 'done';
    const word = { now: 'now', todo: 'to come', skipped: 'skipped', rusty: 'practising it again', done: 'done' }[state];
    li.className = `${state}${k === open ? ' open paper' : ''}`;
    const toy = li.firstElementChild;
    toy.setAttribute('aria-pressed', k === open);
    toy.setAttribute('aria-label', `Lesson ${k + 1}, ${st.title}: ${word}`);
    if (k !== open) {
      put(li.lastElementChild, `<h3>${st.title}</h3>${state === 'todo' || state === 'skipped' ? `<p>${word}</p>` : `${meter(q.mastery, need, state)}<p>${pct(q.mastery)} now</p><p>${short(q.rounds)} rounds</p>${q.fastest ? `<p>best ${clock(q.fastest)}</p>` : ''}`}`);
      return;
    }
    const best = run.replays.filter((r) => r.stage === k + 1 && r.kind === 'fastest'), t = run.lesson(k);
    const facts = state === 'todo' || state === 'skipped' ? [] : [[num(q.rounds), 'rounds so far'], [clock(q.seconds), 'for one match'], ...(q.fastest ? [[clock(q.fastest), 'is its fastest']] : [])];
    const story = { now: trend(k), todo: `Starts when it is good enough at ${STAGES[Math.max(0, k - 1)].title}.`, skipped: 'This run started further on.', rusty: 'It has forgotten some of this one, so it gets extra practice.', done: `Learned in ${span(t.hours)} and ${some(t.to - t.from, 'round')}.` }[state];
    put(li.lastElementChild, `<div class="head"><p>Lesson ${k + 1} of 8, ${k === LAST && state === 'now' ? 'the last one' : word}</p><h3>${st.title}</h3><p class="hand">${st.idea}</p></div>
      ${facts.length ? `<p class="big"><strong>${pct(q.mastery)}</strong><span>${duel(k) ? 'of its matches won<br>against scripted bots' : 'of its tries<br>work'}</span></p>${meter(q.mastery, need, state)}` : ''}
      <p class="hand story">${story}${state === 'now' && k === LAST && s.alone > 0 ? ` Left alone, it finishes the whole list ${pct(s.alone)} of the time.` : ''}</p>
      ${facts.length ? `<p class="facts">${facts.map(([a, b]) => `<span><b>${a}</b>${b}</span>`).join('')}</p>` : ''}
      ${best.length ? `<p class="watch"><a href="${best[0].url}">Watch its first success</a>${best.length > 1 ? `<a href="${best[best.length - 1].url}">Watch its fastest</a>` : ''}</p>` : ''}`);
  });
}

// The rows of the log that the strength graph and the gauges show, starting no earlier than row `first`.
function stretch(first) {
  const { log } = run, end = log.hours[log.n - 1] ?? 0;
  if (view.zoom) return [clamp(log.find('hours', view.zoom[0]), first, Math.max(first, log.n - 2)), Math.max(first + 2, log.find('hours', view.zoom[1] + 1e-9))].map((i) => Math.min(i, log.n));
  return [Math.max(first, view.last ? log.find('hours', end - view.last) : 0), log.n];
}
const zoomTo = (a, b) => choose({ last: 0, zoom: a === null ? null : view.axis === 'hours' ? [a, b] : [run.log.hoursAt(a), run.log.hoursAt(b)] });
const strength = new Graph($('#strength-graph'), { zoom: zoomTo, label: 'Strength of the AI over the training. Arrow keys read out single points, the table below has all the numbers.' });

function drawStrength() {
  const { log, status: s } = run, axis = view.axis, first = log.find('stage', DUELS + 1), hours = s.hours;
  const spans = [[24, 'Last day'], [6, 'Last 6 hours'], [1, 'Last hour'], [1 / 6, 'Last 10 minutes']].filter((q) => q[0] * 1.3 < hours).slice(0, 3);
  if (view.last && !spans.some((q) => q[0] === view.last)) view.last = 0;
  tags($('#stretch'), 'last', [[0, 'Everything', !view.last && !view.zoom], ...spans.map(([h, name]) => [h, name, view.last === h]), ...(view.zoom ? [['zoom', 'My stretch &times;', true]] : [])]);
  tags($('#axis'), 'axis', [['round', 'by rounds', axis === 'round'], ['hours', 'by time', axis === 'hours']]);
  $('#strength .controls').hidden = $('#strength .key').hidden = first >= log.n;
  if (first >= log.n) {
    put($('#strength-answer'), 'Too early to say.');
    strength.draw({ x: along('round', 0, 1000), y: upright('strength', 600, 1300, 6), lines: [], blank: `It has not met a rival yet. Strength is measured from lesson ${DUELS + 1} on, when the duels start.` });
    numbers($('#strength'), () => '');
    return;
  }

  const [a, b] = stretch(first), width = widthFor(log, axis, a, b, 260), lines = [], walls = [];
  for (let k = DUELS; k <= LAST; k++) {                         // two arenas, two games: points from one do not count in the other, so the line breaks
    const i = Math.max(a, log.find('stage', k + 1)), j = Math.min(b, log.find('stage', k + 2));
    if (i >= j) continue;
    lines.push({ ink: 'blue', band: width > 0, pts: thin(log, 'elo', axis, i, j, width) });
    walls.push([log[axis][i], `lesson ${k + 1}: ${STAGES[k].title}`]);
  }
  const pts = lines.flatMap((q) => q.pts), low = Math.min(...pts.map((p) => p.lo)), high = Math.max(...pts.map((p) => p.hi)), room = Math.max(60, (high - low) * 0.55);
  const refs = BOTS.filter(([, v]) => v > low - room && v < high + room), y = upright('strength', Math.min(low, ...refs.map((q) => q[1])) - 15, Math.max(high, ...refs.map((q) => q[1])) + 15, 6);
  const dots = run.brains.filter((q) => q.stage > DUELS && q.round >= log.round[a] && q.round <= log.round[b - 1]).map((q) => ({ x: axis === 'round' ? q.round : log.hoursAt(q.round), y: q.elo, round: q.round }));
  const last = lines[lines.length - 1].pts, end = last[last.length - 1], top = last.reduce((m, p) => p.y > m.y ? p : m), notes = [{ x: end.x, y: end.y, text: `now ${num(end.y)}`, big: true }];
  const beat = [...refs].reverse().find(([, v]) => last[0].y < v && end.y > v), over = beat && last.find((p, i) => p.y >= beat[1] && last.slice(i, i + 4).every((q) => q.y > beat[1] - 12));
  if (over) notes.push({ x: over.x, y: over.y, text: `gets past the ${beat[0]}` });
  if (lines.length > 1) { const dip = last.slice(0, Math.ceil(last.length / 4)).reduce((m, p) => p.y < m.y ? p : m); notes.push({ x: dip.x, y: dip.y, text: 'a new game,\nso it starts lower' }); }
  if (top.y > end.y + 25) notes.push({ x: top.x, y: top.y, text: `its best so far: ${num(top.y)}` });
  const odds = (v, foe) => Math.round(100 / (1 + 10 ** ((foe - v) / 400)));
  strength.draw({ x: along(axis, log[axis][a], log[axis][b - 1]), y, lines, refs: refs.map(([name, v]) => [`${name} ${num(v)}`, v]), walls, dots, notes, tip: (found) => {
    const p = found.find(Boolean), near = dots.find((d) => Math.abs(strength.X(d.x) - strength.X(p.x)) < 0.6 * rem);
    return slip(`Round ${num(log.round[p.row])}, after ${span(log.hours[p.row])}`, [[num(p.y), 'strength', 'blue'], ...(p.n > 1 ? [[`${num(p.lo)} to ${num(p.hi)}`, 'in this stretch']] : []), [`${odds(p.y, 1240)} in 100`, 'wins against the raider'], ...(near ? [[num(near.y), `snapshot of round ${num(near.round)}`, 'dot']] : [])]);
  } });

  // The answer: how the last tenth of this arena compares with what came before it.
  const from = log.find('stage', log.stage[log.n - 1]), n = log.n - from, w = Math.max(5, Math.floor(n / 12)), e = log.elo;
  if (n < 24) put($('#strength-answer'), `It has only just started to play against rivals ${duel(LAST) && s.stage > LAST ? 'on the desk' : ''}. Give it a while.`);
  else {
    const late = mean(e, log.n - w, log.n), early = mean(e, log.n - 4 * w, log.n - 3 * w), time = span(log.hours[log.n - 1] - log.hours[log.n - 1 - 3 * w]);
    const versus = `It would win <mark>${odds(late, 1240)} of 100</mark> matches against the raider, the best scripted bot.`;
    put($('#strength-answer'), `${late - early > 12 ? `Yes: up from ${num(early)} to <mark>${num(late)}</mark> in the last ${time}.` : late - early < -12 ? `Not right now: down from ${num(early)} to <mark>${num(late)}</mark> in the last ${time}. Dips are normal.` : `Not much lately: about <mark>${num(late)}</mark> for ${time}. Flat stretches are normal.`} ${versus}`);
  }
  numbers($('#strength'), () => table(['round', 'time', 'lesson', 'strength', 'lowest', 'highest'], few(pts, 24).map((p) => [num(log.round[p.row]), span(log.hours[p.row]), STAGES[log.stage[p.row] - 1].title, num(p.y), num(p.lo), num(p.hi)])));
}
const few = (xs, n) => xs.length <= n ? xs : Array.from({ length: n }, (_, i) => xs[Math.round(i * (xs.length - 1) / (n - 1))]);

const curves = $('#curves');
curves.innerHTML = STAGES.map((s, k) => `<li class="sheet"><h3>${block(k)}${s.title}<span></span></h3><div></div></li>`).join('');
const curve = STAGES.map((s, k) => new Graph(curves.children[k].lastElementChild, { label: `How well lesson ${k + 1}, ${s.title}, went over time` }));
function drawSkills() {
  const { log, status: s } = run, rows = [];
  let longest = null, total = 0;
  STAGES.forEach((st, k) => {
    const t = run.lesson(k), need = run.needed(k), li = curves.children[k], cur = k === s.stage - 1, name = $('h3 span', li);
    li.className = `sheet ${k > s.stage - 1 ? 'todo' : ''}`;
    name.textContent = t.done && t.to > t.from ? `took ${span(t.hours)}` : cur ? 'now' : '';
    if (t.done) { total += t.hours; if (!longest || t.hours > longest.hours) longest = { hours: t.hours, title: st.title }; }
    if (k < s.stage) rows.push([`${k + 1} ${st.title}`, num(t.from), num(t.to - t.from), span(t.hours), pct(s.stages[k].mastery), need <= 1 ? pct(need) : 'no end']);
    const quiet = (blank) => curve[k].draw({ x: along('hours', 0, 1), y: SHARE, lines: [], blank });
    if (k > s.stage - 1) return quiet('to come');
    if (t.done && t.to <= t.from) return quiet(s.stages[k].rounds ? 'too quick to write down' : 'skipped');
    if (t.b - t.a < 2) return quiet(cur ? 'just started' : `too quick to write down:\n${some(t.to - t.from, 'round')}`);
    const pts = thin(log, 'mastery', 'hours', t.a, t.b, widthFor(log, 'hours', t.a, t.b, 70), undefined).map((p) => ({ ...p, x: p.x - t.begin }));
    const got = pts.find((p, i) => p.y >= 0.5 && i > 0), until = t.done ? Math.max(t.hours, pts[pts.length - 1].x) : pts[pts.length - 1].x;
    curve[k].draw({ x: along('hours', 0, until), y: SHARE, lines: [{ ink: 'blue', band: pts[0].n > 1, pts }], refs: need <= 1 ? [[`moves on at ${pct(need)}`, need]] : [], notes: got ? [{ x: got.x, y: got.y, text: TRICKS[k] }] : [], tip: ([p]) => slip(`${span(p.x)} into the lesson`, [[pct(p.y), duel(k) ? 'of matches won' : 'of its tries work', 'blue'], ...(p.n > 1 ? [[`${pct(p.lo)} to ${pct(p.hi)}`, 'in this stretch']] : []), [num(log.round[p.row]), 'rounds played']]) });
  });
  put($('#skills-answer'), longest ? `${some(s.stage - 1, 'lesson')} done in ${span(total)}. The hardest nut was ${longest.title}: <mark>${span(longest.hours)}</mark>.` : 'It is still busy with the first one.');
  numbers($('#skills'), () => table(['lesson', 'started at round', 'rounds needed', 'time needed', 'mastery now', 'moves on at'], rows));
}

// ----------------------------------------------------------------------------------------------------------------- best moments
const KINDS = { fastest: 'Fastest finish', comeback: 'Comeback', thriller: 'Thriller', round: 'Every 1,000th round' };
const PAGE = 10;
const against = (r) => r.foe === 'none' || !duel(r.stage - 1) ? 'alone' : r.foe === undefined ? 'a rival' : { itself: 'against itself', bot: 'against a scripted bot', 'older version': 'against an older version' }[r.foe] ?? `against ${esc(r.foe)}`;
function result(r) {
  const [a, b] = r.points, score = `${num(Math.max(a, b))} : ${num(Math.min(a, b))}`;
  if (!duel(r.stage - 1)) return r.winner === 0 ? 'List finished' : `Time was up at ${pct(a / full(r.stage - 1))} of the list`;
  if (r.winner < 0) return `A draw, ${score}`;
  return r.foe === 'itself' || r.side === undefined ? `${['Ginger', 'Bluebell'][r.winner]} won ${score}` : `${r.winner === r.side ? 'Won' : 'Lost'} ${score}`;
}
const special = (r) => ({ fastest: `in ${clock(r.seconds)}`, comeback: `from ${num(r.comeback)} points behind`, thriller: some(r.lead_changes, 'lead change'), round: '' })[r.kind];

function drawMoments() {
  const all = run.replays, best = new Map();
  for (const r of all) if (r.kind !== 'round') best.set(`${8 - r.stage}${Object.keys(KINDS).indexOf(r.kind)}`, r);       // later records beat earlier ones
  const records = [...best.keys()].sort().map((key) => best.get(key)).filter((r) => view.of === null || r.stage - 1 === view.of).slice(0, 3);
  const top = records[0];
  put($('#moments-answer'), !all.length ? 'Nothing recorded yet. Every 1,000th round is kept, and every record.' : `${top?.kind === 'fastest' ? `It once finished the whole list of ${STAGES[top.stage - 1].title} in <mark>${clock(top.seconds)}</mark>. ` : ''}${num(all.length)} matches are kept, and all of them can be watched in the game.`);
  put($('#records'), records.map((r, i) => `<li class="paper ${r.kind}" style="--turn:${[-0.8, 0.6, -0.4][i]}deg"><svg viewBox="0 0 24 24"><use href="#${r.kind}"/></svg><div><p>${KINDS[r.kind]}, ${STAGES[r.stage - 1].title}</p>
    <strong>${{ fastest: clock(r.seconds), comeback: num(r.comeback), thriller: num(r.lead_changes) }[r.kind]}</strong> <span>${{ fastest: 'for the whole list', comeback: 'points behind, and still won', thriller: 'lead changes in one match' }[r.kind]}</span>
    <p class="hand">round ${num(r.round)}, ${against(r)}</p></div><a class="btn" href="${r.url}" aria-label="Watch: ${KINDS[r.kind]}, ${STAGES[r.stage - 1].title}, round ${num(r.round)}">Watch</a></li>`).join(''));

  const counts = STAGES.map((_, k) => all.filter((r) => r.stage === k + 1).length);
  tags($('#kinds'), 'kind', [['records', 'Records', view.kind === 'records'], ...Object.entries(KINDS).map(([k, name]) => [k, name, view.kind === k]), ['all', 'All', view.kind === 'all']]);
  put($('#lessons'), `<button data-of="" aria-pressed="${view.of === null}">All lessons</button>${STAGES.map((s, k) => `<button class="mini" data-of="${k}" aria-pressed="${view.of === k}" title="${s.title}" aria-label="${s.title}"${counts[k] ? '' : ' disabled'}>${block(k)}</button>`).join('')}`);
  const hits = all.filter((r) => (view.of === null || r.stage - 1 === view.of) && (view.kind === 'all' || view.kind === r.kind || (view.kind === 'records' && r.kind !== 'round'))).reverse();
  if (view.skip && drawMoments.last?.key === `${run.name}${view.kind}${view.of}`) view.skip += hits.length - drawMoments.last.n;                    // new ones on top must not move the page someone is reading
  drawMoments.last = { key: `${run.name}${view.kind}${view.of}`, n: hits.length };
  view.skip = clamp(view.skip, 0, Math.max(0, hits.length - 1));
  put($('#list'), hits.slice(view.skip, view.skip + PAGE).map((r) => `<li><svg viewBox="0 0 24 24"><use href="#${r.kind}"/></svg><a href="${r.url}">${KINDS[r.kind]}<span> ${special(r)}</span></a><span class="where">${block(r.stage - 1)}${STAGES[r.stage - 1].title}</span>
    <span class="what">${result(r)}, ${against(r)}</span><span class="time">${clock(r.seconds)}</span><span class="when">round ${num(r.round)}${r.time ? `<br><i>, </i>${when(r.time)}` : ''}</span></li>`).join('') || `<li class="none hand">${all.length ? 'None of these yet.' : 'The first match is kept at round 1,000.'}</li>`);
  put($('#pages'), hits.length > PAGE ? `<button data-skip="${view.skip - PAGE}"${view.skip ? '' : ' disabled'}>Newer</button><span>${num(view.skip + 1)} to ${num(Math.min(hits.length, view.skip + PAGE))} of ${num(hits.length)}</span><button data-skip="${view.skip + PAGE}"${view.skip + PAGE < hits.length ? '' : ' disabled'}>Older</button>` : '');
}

// ----------------------------------------------------------------------------------------------------------------- the trainer's gauges
const whole = (v) => num(v);
const GAUGES = [
  { title: 'Learning speed', how: 'Decisions a second. Should run level; a dip means the computer was busy or too hot.', lines: [['per_second', 'decisions a second', 'blue']], from: 0 },
  { title: 'How much it still tries things', how: '100 % is pure guessing. Falls as it makes up its mind; at 0 % a button would be forgotten.', max: 1,
    lines: [['entropy_dir', 'steering', 'blue', (v) => v / Math.log(17)], ['entropy_jump', 'jumping', 'ginger', (v) => v / Math.log(2)], ['entropy_dash', 'dashing', 'berry', (v) => v / Math.log(2)]] },
  { title: 'How wrong its forecasts are', how: 'It guesses how each match will end. Jumps up with every new lesson, then should fall.', lines: [['value_loss', 'error', 'blue']], from: 0 },
  { title: 'How much it changes its mind', how: 'The jolt that each round of practice gives its habits. Small and steady is good, spikes are not.', lines: [['kl', 'change, as KL divergence', 'blue']], from: 0 },
  { title: 'Size of its learning steps', how: 'The trainer sets this by itself: smaller steps whenever it changes its mind too fast.', lines: [['lr', 'step size', 'blue']], from: 0 },
  { title: 'Temperature of the computer', how: `Above ${HOT} °C it slows itself down. A fan or a little more air helps.`, lines: [['temperature', 'degrees Celsius', 'blue']], refs: [[`too hot from ${HOT} °C`, HOT]], needs: 'temperature' },
  { title: 'Length of a match', how: 'Seconds until the list is done or time is up. Shorter means faster.', lines: [['match_seconds', 'seconds', 'blue']], from: 0, instead: 'temperature' },
];
const inside = $('#inside'), gauges = $('#gauges');
gauges.innerHTML = GAUGES.map((g) => `<div class="sheet"><h3>${g.title}</h3><p class="how">${g.how}</p>${g.lines.length > 1 ? `<p class="key">${g.lines.map((q) => `<span><i class="line ${q[2]}"></i>${q[1]}</span>`).join('')}</p>` : ''}<div></div></div>`).join('');
const gauge = GAUGES.map((g, i) => new Graph($(':scope > div', gauges.children[i]), { zoom: zoomTo, label: g.title }));
function drawInside() {
  inside.open = view.inside;
  if (!view.inside) return;
  const { log } = run, axis = view.axis;
  if (log.n < 2) return gauge.forEach((g) => g.draw({ x: along('hours', 0, 1), y: SHARE, lines: [], blank: 'nothing yet' }));
  const [a, b] = stretch(0), width = widthFor(log, axis, a, b, 110), hot = log.temperature?.subarray(a, b).some((t) => t > 0);
  const walls = STAGES.map((_, k) => log.find('stage', k + 1)).filter((i, k) => i > a && i < b && log.stage[i] === k + 1).map((i) => [log[axis][i]]);
  const lines = GAUGES.map((g) => g.lines.filter((q) => log[q[0]]).map(([column, name, ink, f]) => ({ name, ink, band: width > 0 && g.lines.length === 1, pts: thin(log, column, axis, a, b, width, f) })));
  GAUGES.forEach((g, i) => {
    const off = g.needs ? !hot : g.instead ? hot : false;
    gauges.children[i].hidden = off;
    if (off) return;
    const pts = lines[i].flatMap((q) => q.pts), lo = g.from ?? Math.min(...pts.map((p) => p.lo)), hi = Math.max(...pts.map((p) => p.hi), ...(g.refs ?? []).map((q) => q[1])), y = g.max ? SHARE : upright(g.lines[0][1], lo, hi || 1, 4);
    const write = (v) => g.max ? pct(v) : num(v, places(y.step) + (hi < 1 ? 1 : 0));
    gauge[i].draw({ x: along(axis, log[axis][a], log[axis][b - 1]), y, lines: lines[i], refs: g.refs, walls, tip: (found) => slip(`Round ${num(log.round[found[0].row])}, after ${span(log.hours[found[0].row])}`, found.map((p, j) => [write(p.y), lines[i][j].name, lines[i][j].ink])) });
  });
  numbers(inside, () => { const rows = few([...Array(b - a).keys()], 24).map((i) => i + a); return table(['round', 'time', 'decisions a second', 'steering', 'jumping', 'dashing', 'forecast error', 'change (KL)', 'step size', ...(hot ? ['°C'] : [])], rows.map((i) => [num(log.round[i]), span(log.hours[i]), num(log.per_second[i]), pct(log.entropy_dir[i] / Math.log(17)), pct(log.entropy_jump[i] / Math.log(2)), pct(log.entropy_dash[i] / Math.log(2)), num(log.value_loss[i], 4), num(log.kl[i], 4), num(log.lr[i], 6), ...(hot ? [num(log.temperature[i])] : [])])); });
}

// ----------------------------------------------------------------------------------------------------------------- looking for news
function draw() {
  $('#empty').hidden = !!run;
  $('#notes').hidden = !run;
  if (!run) return;
  drawRuns(); drawNow(); drawSchool(); drawStrength(); drawSkills(); drawMoments(); drawInside();
  put($('#foot'), run.live ? `Straight from runs/${esc(run.name)}, looked up every ${EVERY} seconds. ${some(run.status.threads, 'processor core')} at work, game rules ${esc(run.status.rules)}.` : `The training of the hamster in the game. Game rules ${esc(run.status.rules)}.`);
}

async function look() {
  clearTimeout(timer);
  try {
    const r = await fetch('/runs/'), date = Date.parse(r.headers.get('Date'));
    const found = r.ok ? await r.json() : [];
    skew = date ? (Date.now() - date) / 1000 : 0;
    if (!found.length && !known.has('')) {                      // no trainer here: the training behind the game's own AI, if it came along
      const status = await ask('ai/history/status.json');
      if (status) known.set('', new Run('', false)), known.get('').news = status;
    }
    if (found.length) list = found;
    else if (known.has('')) list = [{ name: '', status: known.get('').news }];
    const pick = list.find((q) => q.name === view.run) ?? list[0];
    if (pick) {
      if (!known.has(pick.name)) known.set(pick.name, new Run(pick.name, true));
      const next = known.get(pick.name);
      await next.read(pick.status);
      run = next;
    }
    lost = 0;
  } catch (e) {
    console.warn('no news:', e.message);
    lost ||= Date.now() / 1000;
  }
  now = Date.now() / 1000 - skew;
  draw();
  timer = setTimeout(look, EVERY * 1000);
}

document.addEventListener('click', (e) => {
  const q = e.target.closest('button');
  if (!q) return;
  const d = q.dataset;
  if ('run' in d) { Object.assign(view, { run: d.run, lesson: null, zoom: null, of: null, skip: 0 }); look(); }
  if ('lesson' in d) choose({ lesson: run.status.stage - 1 === +d.lesson ? null : +d.lesson });
  if ('last' in d) choose({ zoom: null, last: d.last === 'zoom' ? 0 : +d.last });
  if ('axis' in d) choose({ axis: d.axis });
  if ('kind' in d) choose({ kind: d.kind, skip: 0 });
  if ('of' in d) choose({ of: d.of === '' ? null : +d.of, skip: 0 });
  if ('skip' in d) choose({ skip: Math.max(0, +d.skip) });
});
$('#runs').addEventListener('change', (e) => { if (e.target.value) { Object.assign(view, { run: e.target.value, lesson: null, zoom: null, of: null, skip: 0 }); look(); } });
inside.addEventListener('toggle', (e) => { if (e.target === inside && view.inside !== inside.open) choose({ inside: inside.open }); });
addEventListener('pagehide', remember);
document.addEventListener('visibilitychange', () => { if (document.hidden) { clearTimeout(timer); remember(); } else look(); });

await Promise.all([document.fonts.load('16px Hand'), document.fonts.load('16px Baloo'), loadEngine().catch(() => {})]);       // the engine knows how long the lists are
await look();
if (view.scroll) scrollTo(0, view.scroll);
window.lab = { view, look, draw, get run() { return run; } };   // for tests/test_lab.py and the curious
