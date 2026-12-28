// The paper scoreboard over the game: two shopping lists, the sunrise clock, stamps, tips and the replay strip. Contract: docs/CLIENT.md.
// update() runs every frame. It compares numbers and touches the page only where something changed.
import { pic } from '../assets/paper/drawings.js';

export const KINDS = ['seed', 'berry', 'walnut'], MEDALS = ['', 'bronze', 'silver', 'gold'];
export const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
export const make = (cls, html = '', tag = 'div') => Object.assign(document.createElement(tag), { className: cls, innerHTML: html });
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), ease = (a, b, v) => { v = clamp((v - a) / (b - a)); return v * v * (3 - 2 * v); };
// Shrinks text that is too long for its place. Reads the layout, so only call it when something new appears.
export function fit(el, smallest = 0.55) {
  el.style.fontSize = '';
  const k = el.clientWidth / el.scrollWidth;
  if (k < 1) el.style.fontSize = `${Math.max(smallest, k * 0.98)}em`;
}
// The player's wish for less motion, or the computer's: .calm on the page keeps things moving, but only a little (see ui.css).
export function motion(wish) {
  const calm = wish ? wish === 'calm' : matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.documentElement.classList.add('game');
  document.documentElement.classList.toggle('calm', calm);
}
const jolt = (el, frames, ms) => { if (!document.documentElement.classList.contains('calm')) el.animate(frames, { duration: ms, easing: 'ease-out' }); };
// A hand that wobbles the same way every time: values around 0, up to 1.
const hand = (seed) => () => (((seed = (seed * 16807) % 2147483647) / 2147483647) * 2 - 1);

// ------------------------------------------------------------------------------------------------------------ shopping list
// One line of the list. Many things are tallied in bundles of five, a few get a box each to tick.
export class Line {
  constructor(kind, need, side) {
    const r = hand(97 + kind * 131 + side * 1709 + need), f = (v) => v.toFixed(1), base = [], marks = [];
    for (let i = 0; i < need; i++) {
      if (need > 5) {
        const x = 7 + Math.floor(i / 5) * 42, k = i % 5;
        marks.push(k < 4 ? `M${f(x + k * 8 + r())} ${f(9 + r() * 2)}q${f(r() * 1.6)} 13 ${f(r() * 1.4)} ${f(26 + r() * 2)}` : `M${f(x - 6 + r())} ${f(31 + r() * 1.5)}q17-7 ${f(36 + r())} ${f(-19 + r() * 1.5)}`);
        base.push(marks[i]);
      } else {
        const x = 3 + i * 33;
        base.push(`M${f(x + r())} ${f(12 + r())}l${f(22 + r())} ${f(r())} ${f(r())} ${f(21 + r())} ${f(-22 + r())} ${f(r())}Z`);
        marks.push(`M${f(x + 4 + r())} ${f(21 + r())}q4 3 6 9 7-15 ${f(18 + r())}-22`);
      }
    }
    this.need = need;
    this.stored = this.cheeks = 0;
    this.el = make('line', `<div class="marks"><svg class="pencil" viewBox="0 0 172 44"><path class="base" d="${base.join('')}"/>${marks.map((d) => `<path d="${d}"/>`).join('')}</svg>
      <svg class="wax" viewBox="0 0 172 44">${marks.map((d) => `<path pathLength="1" d="${d}"/>`).join('')}</svg></div><b class="num"><span>0</span><small>/${need}</small></b>
      <svg class="strike" viewBox="0 0 280 44" preserveAspectRatio="none"><path pathLength="1" d="M3 ${f(25 + r() * 2)}C50 ${f(17 + r() * 3)} 90 ${f(29 + r() * 3)} 142 ${f(22 + r() * 2)}S236 ${f(16 + r() * 3)} 277 ${f(21 + r() * 3)}"/></svg>`);
    this.el.prepend(pic(KINDS[kind]));
    this.num = this.el.querySelector('span');
    this.maybe = this.el.querySelectorAll('.pencil path:not(.base)');
    this.wax = this.el.querySelectorAll('.wax path');
  }
  set(stored, cheeks) {
    if (stored === this.stored && cheeks === this.cheeks) return false;
    const more = stored > this.stored, changed = stored !== this.stored;
    this.stored = stored;
    this.cheeks = cheeks;
    this.wax.forEach((p, i) => p.classList.toggle('on', i < stored));
    this.maybe.forEach((p, i) => p.classList.toggle('on', i >= stored && i < stored + cheeks));
    if (changed) {
      this.num.textContent = stored;
      this.el.classList.toggle('done', stored >= this.need);
      jolt(this.num.parentNode, more ? [{ scale: 1 }, { scale: 1.35, rotate: '-5deg' }, { scale: 1 }] : [{ translate: 0 }, { translate: '-15%' }, { translate: '12%' }, { translate: 0 }], 260);
    }
    return changed;
  }
}

const JAR = 'M26 40C20 44 17 49 17 57V98C17 107 22 111 30 111H66C74 111 79 107 79 98V57C79 49 76 44 70 40Z', FULL = 66, BOTTOM = 112;
const jarArt = (side, notches) => `<svg viewBox="0 0 96 124"><defs>
    <clipPath id="jar${side}"><path d="${JAR}"/></clipPath>
    <pattern id="seeds${side}" width="15" height="13" patternUnits="userSpaceOnUse"><path fill="#ead5a8" d="M0 0h15v13H0z"/><path d="M2 5q3-5 6-2-2 5-6 2ZM9 11q3-5 6-2-2 5-6 2Z" fill="#fff6e0" stroke="#7a5638" stroke-width="1"/></pattern>
    <pattern id="berries${side}" width="13" height="12" patternUnits="userSpaceOnUse"><path fill="#a13560" d="M0 0h13v12H0z"/><circle cx="3.500" cy="3.500" r="3.600" fill="#c9507c"/><circle cx="10" cy="9.500" r="3.600" fill="#c9507c"/><circle cx="2.800" cy="2.600" r="1.100" fill="#f3a5bd"/><circle cx="9.200" cy="8.600" r="1.100" fill="#f3a5bd"/></pattern>
    <pattern id="walnuts${side}" width="22" height="17" patternUnits="userSpaceOnUse"><path fill="#94602f" d="M0 0h22v17H0z"/><circle cx="7" cy="8" r="7.500" fill="#bd8147"/><circle cx="18" cy="16" r="7.500" fill="#b2763d"/><path d="M7 1v14M4 4q-2 2 0 4t-1 4M10 4q2 2 0 4t1 4" stroke="#6b3d1e" stroke-width="1.200" fill="none"/></pattern>
    <pattern id="cloth${side}" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(-4)"><path fill="#fff6e2" d="M0 0h10v10H0z"/><path fill="var(--side)" opacity=".55" d="M0 0h5v10H0z"/><path fill="var(--side)" opacity=".75" d="M0 0h10v5H0z"/></pattern></defs>
  <path class="cut" d="M22 13C36 8 60 8 74 13L72 29C80 33 85 38 87 43 86 45 84 50 84 54V99C84 111 77 116 66 116H30C19 116 12 111 12 99V54C12 50 10 45 9 43 11 38 16 33 24 29Z"/>
  <path d="${JAR}" fill="#cfdcec"/><g clip-path="url(#jar${side})">${[2, 1, 0].map((k) => `<path class="heap" d="M-2 0V90H98V0Q92-5 86-1T74 0 62-1 50 0 38-1 26 0 14-1-2 0Z" fill="url(#${['seeds', 'berries', 'walnuts'][k]}${side})"/>`).join('')}
    <path d="M17 40h16v74H17z" fill="#fff" opacity=".28"/><path d="M70 40h9v74h-9z" fill="#2a2050" opacity=".14"/></g>
  <path d="${JAR}" fill="none" stroke="var(--ink)" stroke-width="2.600"/>${notches}<path d="M23 52v26" stroke="#fff" stroke-width="3.500" stroke-linecap="round" opacity=".85"/>
  <path d="M22 13C36 8 60 8 74 13L72 29C79 32 84 37 86 43 80 41 77 45 72 42 67 46 62 41 56 44 51 46 45 46 40 44 34 41 29 46 24 42 19 45 16 41 10 43 12 37 17 32 24 29Z" fill="url(#cloth${side})" stroke="var(--ink)" stroke-width="2.400" stroke-linejoin="round"/>
  <path d="M23 29.500q25 6 50 0" fill="none" stroke="#7a5638" stroke-width="3.200" stroke-linecap="round"/><path d="M48 32q-11-7-13 0t13 0q11-7 13 0t-13 0l-5 9m5-9 6 9" fill="none" stroke="#7a5638" stroke-width="2.400" stroke-linecap="round"/></svg>`;

class List {
  constructor(stage, player, side) {
    this.stage = stage;
    this.need = stage.need;
    this.parts = stage.need.filter((n) => n > 0).length;
    this.points = this.open = this.ahead = null;
    const notch = Array.from({ length: this.parts - 1 }, (_, k) => `<path d="M79 ${(BOTTOM - (FULL * (k + 1)) / this.parts).toFixed(1)}h-9" stroke="var(--ink)" stroke-width="2"/>`).join('');
    this.el = make(`list side${side}`, `<div class="sheet"><em class="open">open!</em><div class="note"><i class="tape"></i><header><h2>${stage.touch ? 'Warm-up' : 'Winter pantry'}</h2><span class="who"></span></header></div><i class="flap"></i></div>
      <div class="jar">${jarArt(side, notch)}<b class="total">0</b><i class="rosette"></i></div>`);
    this.lines = stage.need.map((n, k) => (n ? new Line(k, n, side) : null));
    this.note = this.el.querySelector('.note');
    this.note.append(...this.lines.filter(Boolean).map((l) => l.el));
    this.who = this.el.querySelector('.who');
    this.who.textContent = player.name;
    this.jar = this.el.querySelector('.jar');
    this.total = this.el.querySelector('.total');
    this.heaps = [...this.el.querySelectorAll('.heap')].reverse();
    this.el.classList.toggle('mine', !!player.you);
    this.el.classList.toggle('raids', !!stage.raid);
    this.fill(0);
  }
  set(points, stored, cheeks, open) {
    let changed = false;
    for (let k = 0; k < 3; k++) {
      const line = this.lines[k];
      // where things count at a touch, the points are the count
      if (line) changed = line.set(this.stage.touch ? Math.round((points * line.need) / 1000) : stored[k], this.stage.touch || k > 1 ? 0 : cheeks[k]) || changed;
    }
    if (points !== this.points) this.fill(points);
    if (open !== this.open) this.el.classList.toggle('raid', (this.open = open));
  }
  fill(points) {
    const more = points > this.points;
    this.total.textContent = points;
    let h = 0;
    for (let k = 0; k < 3; k++) {
      if (this.lines[k]) h += ((this.lines[k].stored / this.lines[k].need) * FULL) / this.parts;
      this.heaps[k].style.transform = `translateY(${this.lines[k]?.stored ? BOTTOM - h : BOTTOM + 8}px)`;
    }
    if (this.points !== null) jolt(this.jar, more ? [{ scale: 1 }, { scale: '1.1 .92' }, { scale: '.96 1.06' }, { scale: 1 }] : [{ rotate: '0deg' }, { rotate: '-6deg' }, { rotate: '5deg' }, { rotate: '0deg' }], 320);
    this.points = points;
  }
  lead(ahead) { if (ahead !== this.ahead) this.jar.classList.toggle('ahead', (this.ahead = ahead)); }
}

// ---------------------------------------------------------------------------------------------------------------- the clock
const star = (x, y, r) => `M${x} ${y - r}Q${x + r * 0.18} ${y - r * 0.18} ${x + r} ${y}Q${x + r * 0.18} ${y + r * 0.18} ${x} ${y + r}Q${x - r * 0.18} ${y + r * 0.18} ${x - r} ${y}Q${x - r * 0.18} ${y - r * 0.18} ${x} ${y - r}Z`;
const rays = Array.from({ length: 24 }, (_, i) => { const a = (i * Math.PI) / 12, r = i % 2 ? 18.5 : 26; return `${i ? 'L' : 'M'}${(r * Math.cos(a)).toFixed(1)} ${(r * Math.sin(a)).toFixed(1)}`; }).join('') + 'Z';
const CLOCK = `<svg viewBox="0 0 320 176"><defs><clipPath id="sky"><path d="M18 150V146C18 66 82 16 160 16S302 66 302 146V150Z"/></clipPath>
  <linearGradient id="night" x2="0" y2="1"><stop stop-color="#1c2050"/><stop offset="1" stop-color="#465a9c"/></linearGradient><linearGradient id="dusk" x2="0" y2="1"><stop stop-color="#4d4486"/><stop offset=".55" stop-color="#b06a94"/><stop offset="1" stop-color="#f0a07c"/></linearGradient>
  <linearGradient id="dawn" x2="0" y2="1"><stop stop-color="#8fb4dc"/><stop offset=".5" stop-color="#f3b9ab"/><stop offset="1" stop-color="#fbd68c"/></linearGradient></defs>
  <path class="arch" d="M8 160V146C8 58 76 6 160 6S312 58 312 146V160Z"/>
  <g clip-path="url(#sky)"><path fill="url(#night)" d="M0 0h320v170H0z"/><path class="dusk" fill="url(#dusk)" d="M0 0h320v170H0z"/><path class="dawn" fill="url(#dawn)" d="M0 0h320v170H0z"/>
    <path class="stars" d="${[[62, 84, 5], [92, 52, 4], [131, 34, 5], [206, 40, 6], [238, 74, 4], [270, 92, 5], [112, 88, 3], [184, 70, 3], [252, 118, 3], [46, 122, 3], [160, 58, 3]].map((s) => star(...s)).join('')}" fill="#fff4cf"/>
    <g class="moon"><circle r="15" fill="#fbf0cd"/><circle r="4" cx="-5" cy="-4" fill="#e6d8b0"/><circle r="2.500" cx="5" cy="5" fill="#e6d8b0"/><circle r="2" cx="6" cy="-6" fill="#e6d8b0"/></g>
    <path d="M42 146C46 86 96 48 160 48" class="path"/>
    <g class="sun"><g class="puff"><path d="${rays}" fill="#d98a2b" transform="translate(1.500 2.500)"/><path d="${rays}" fill="#f6c95a"/><circle r="15" fill="#fbdc82"/><path d="M-8.500-1q2.500 3 5 0M3.500-1q2.500 3 5 0M-3.500 5q3.500 3 7 0" fill="none" stroke="#a8571a" stroke-width="1.800" stroke-linecap="round"/><circle cx="-9" cy="4" r="2.300" fill="#f0a07c"/><circle cx="9" cy="4" r="2.300" fill="#f0a07c"/></g></g>
    <path d="M20 118c18-14 40-12 52 0s36 8 44 32H10Z" fill="#fff" class="cloud"/><path d="M300 126c-14-12-34-10-44 0s-30 4-38 24h90Z" fill="#fff" class="cloud"/>
    <path d="M40 150v-14h4v-6h34v6h3v14ZM88 150l-3-22h24l-3 22ZM216 150v-24h22v24M238 130q9 0 9 8t-9 8M258 150v-9h38v9ZM262 141v-8h28v8Z" class="things"/></g>
  <path class="edge" d="M4 143Q84 139 160 143T316 142L317 168Q240 172 160 168T3 169Z"/><path d="M4 144.500Q84 140.500 160 144.500T316 143.500" fill="none" stroke="#e8b98a" stroke-width="2" opacity=".8"/>
  <path d="M14 153q40-3 78 0M230 152q40 3 74 0M22 162q34-3 60 0M246 161q30 2 58-1" fill="none" stroke="#5a3520" stroke-width="1.600" stroke-linecap="round" opacity=".6"/></svg><div class="time"><b>0</b><i>:</i><b>0</b><b>0</b></div><div class="over">next one home wins</div>`;

export class Hud {
  constructor(root) {
    this.root = root;
    motion();
    root.classList.add('hud');
    root.innerHTML = '<div class="top"></div><div class="stamps"></div><div class="counts"></div><div class="pops"></div><div class="tips"></div>';
    [this.top, this.stamps, this.counts, this.pops, this.tips] = root.children;
    this.lanes = [0, 1, 2].map((side) => ({ side, wait: [], now: null }));
    this.notes = Array.from({ length: 12 }, () => this.pops.appendChild(make('pop')));   // used in turn
    this.turn = 0;
    this.lists = [];
  }

  begin({ stage, players }) {
    this.clear();
    this.stage = stage;
    this.lists = players.slice(0, stage.players).map((p, i) => new List(stage, p, i));
    this.dial = make('dial', CLOCK);
    this.top.replaceChildren(...this.lists.map((l) => l.el), this.dial);
    const q = (s) => this.dial.querySelector(s);
    this.sky = { sun: q('.sun'), moon: q('.moon'), dusk: q('.dusk'), dawn: q('.dawn'), stars: q('.stars') };
    this.digits = [...this.dial.querySelectorAll('.time b')];
    this.seconds = this.night = this.late = this.over = null;
    for (const { el, who } of this.lists) { el.classList.toggle('long', who.scrollWidth > who.clientWidth); fit(who); }
    this.root.offsetWidth;                                         // start the slide from outside
    this.root.classList.add('on');
  }

  // Solo stages: the medal to beat, { medal: 1-3, seconds }, or several of them. The next one still in reach stands out.
  goal(medals) {
    this.rack?.remove();
    this.race = [medals].flat().filter(Boolean).sort((a, b) => a.seconds - b.seconds);
    this.next = null;
    if (!this.race.length) return void (this.race = this.rack = null);
    this.tags = this.race.map((m) => { const t = make('goal', `<b>${m.seconds.toFixed(1)}</b><small>sec</small>`); t.prepend(pic('medal_' + MEDALS[m.medal])); return t; });
    this.rack = make('rack', `<i class="tape"></i><h2>${this.race.length > 1 ? 'Beat these' : 'Beat this'}</h2>`);
    this.rack.append(...this.tags);
    this.top.append(this.rack);
    this.rack.offsetWidth;
  }

  update(s) {
    const { lists } = this;
    for (let i = 0; i < lists.length; i++) lists[i].set(s.points[i], s.stored[i], s.cheeks[i], !!s.open?.[i]);
    if (lists.length > 1) { lists[0].lead(s.points[0] > s.points[1]); lists[1].lead(s.points[1] > s.points[0]); }
    if (!this.dial) return;
    const left = Math.ceil(s.seconds - 0.001);
    if (left !== this.seconds) this.tell(left, s);
    const night = Math.round(s.night * 600);                       // the sky moves in steps too small to see
    if (night !== this.night) this.shine((this.night = night) / 600);
    if (s.overtime !== this.over) this.dial.classList.toggle('extra', (this.over = s.overtime));
    if (this.race) {
      const t = this.stage.seconds - s.seconds;
      let n = 0;
      while (n < this.race.length && this.race[n].seconds <= t) n++;
      if (n !== this.next) { this.next = n; this.tags.forEach((el, i) => { el.classList.toggle('missed', i < n); el.classList.toggle('now', i === n); }); }
    }
  }
  tell(left) {
    this.seconds = left;
    const s = Math.max(0, left), d = [Math.floor(s / 60), Math.floor((s % 60) / 10), s % 10];
    this.digits.forEach((b, i) => { if (b.textContent !== String(d[i])) b.textContent = d[i]; });
    const late = left <= 10;
    if (late !== this.late) this.dial.classList.toggle('late', (this.late = late));
    if (late && left > 0) jolt(this.digits[0].parentNode, [{ rotate: '0deg', scale: 1 }, { rotate: '-7deg', scale: 1.22 }, { rotate: '6deg', scale: 1.12 }, { rotate: '-3deg', scale: 1.05 }, { rotate: '0deg', scale: 1 }], 480);
  }
  shine(n) {
    const a = Math.PI * (1.03 - 0.53 * n), b = Math.PI * (0.42 - 0.5 * n), at = (q, rx, ry) => `translate(${(160 + rx * Math.cos(q)).toFixed(1)} ${(146 - ry * Math.sin(q)).toFixed(1)})`, { sun, moon, dusk, dawn, stars } = this.sky;
    sun.setAttribute('transform', at(a, 118, 98));
    moon.setAttribute('transform', at(b, 112, 104));
    dusk.style.opacity = ease(0.3, 0.72, n).toFixed(2);
    dawn.style.opacity = ease(0.68, 1, n).toFixed(2);
    stars.style.opacity = (1 - ease(0.35, 0.8, n)).toFixed(2);
  }

  // -------------------------------------------------------------------------------------------------------------- call-outs
  count(n) {
    const el = make(`count n${n}`, `<b>${n || 'Go!'}</b>`);
    this.counts.replaceChildren(el);
    setTimeout(() => el.remove(), n ? 1000 : 800);
  }
  stamp(text, { tone = 'info', side } = {}) {
    const lane = this.lanes[side ?? 2];
    if (lane.wait.some((w) => w.text === text) || (lane.now?.text === text && performance.now() - lane.now.at < 700)) return;
    lane.wait.push({ text, tone });
    if (lane.wait.length > 3) lane.wait.shift();                   // old news
    if (!lane.now) this.slam(lane);
    else if (lane.wait.length === 1) this.lift(lane, Math.max(0, 520 - (performance.now() - lane.now.at)));
  }
  slam(lane) {
    const w = (lane.now = lane.wait.shift() ?? null);
    if (!w) return;
    w.at = performance.now();
    w.el = make(`stamp lane${lane.side} ${w.tone}`, '<span></span>');
    w.el.firstChild.textContent = w.text;
    w.el.style.setProperty('--turn', `${((w.text.length * 7) % 3) - 4}deg`);
    this.stamps.append(w.el);
    this.lift(lane, lane.wait.length ? 520 : 1100);
  }
  lift(lane, ms) {
    clearTimeout(lane.timer);
    lane.timer = setTimeout(() => { const { el } = lane.now; el.classList.add('off'); setTimeout(() => el.remove(), 200); this.slam(lane); }, ms);
  }
  pop(x, y, text, tone = 'info') {
    const el = this.notes[(this.turn = (this.turn + 1) % this.notes.length)], tilt = (this.turn % 5) * 3 - 6;
    el.className = `pop ${tone}`;
    el.textContent = text;
    const at = (dy, s) => `translate(${x}px, ${y}px) translate(-50%, ${dy}rem) rotate(${tilt}deg) scale(${s})`;
    el.animate([{ transform: at(0, 0.3), opacity: 1 }, { transform: at(-1.6, 1.15), opacity: 1, offset: 0.16 }, { transform: at(-1.9, 1), opacity: 1, offset: 0.3 }, { transform: at(-3.1, 1), opacity: 1, offset: 0.8 }, { transform: at(-3.5, 0.6), opacity: 0 }], { duration: 950, easing: 'ease-out' });
  }
  hint(text, keys) {
    if (text === this.tip) return;
    this.tip = text;
    for (const el of this.tips.children) { el.classList.add('off'); setTimeout(() => el.remove(), 260); }
    if (!text) return;
    const el = make('sticky', '<span class="keys"></span><p class="hand"></p>');
    el.firstChild.append(...(keys || []).map((k) => { const b = make('', '', 'kbd'); b.textContent = k; return b; }));
    if (!keys?.length) el.firstChild.remove();
    el.lastChild.textContent = text;
    this.tips.append(el);
  }

  // ----------------------------------------------------------------------------------------------------------- replay strip
  replay(bar) {
    this.reel?.el.remove();
    this.reel = bar ? new Reel(bar) : null;
    if (bar) this.root.append(this.reel.el);
  }
  replayAt(s) { this.reel?.at(s); }

  end() {
    this.root.classList.remove('on');
    this.hint(null);
    for (const lane of this.lanes) lane.wait.length = 0;
  }
  clear() {
    this.root.classList.remove('on');
    for (const lane of this.lanes) { clearTimeout(lane.timer); lane.wait.length = 0; lane.now = null; }
    this.stamps.replaceChildren();
    this.counts.replaceChildren();
    this.hint(null);
    this.top.replaceChildren();
    this.lists = [];
    this.dial = this.race = this.rack = null;
  }
}

// The strip under a replay: both pantries drawn over time on squared paper. Drag on it to go anywhere.
const SPEEDS = [0.5, 1, 2, 4], MARK = { RAM: 'ram', RAID: 'raid', OPEN: 'raid', FALL: 'fall', CAT_HIT: 'paw', NUT_HOME: 'walnut', PART_DONE: 'tick', FULL: 'tick', OVERTIME: 'sun' };
const GLYPH = {
  ram: '<path d="M12 2l2.500 6 6.500-1.500-4 5.500 4 5.500-6.500-1.500L12 22l-2.500-6L3 17.500 7 12 3 6.500 9.500 8Z" fill="#b8406a"/>', raid: '<path d="M4 9l8-6 8 6v11H4Z" fill="#c4694a"/><path d="M9 20v-6h6v6Z" fill="#fff4dc"/>',
  fall: '<path d="M12 3v14M6 12l6 7 6-7" fill="none" stroke="#6b6478" stroke-width="3.500" stroke-linecap="round" stroke-linejoin="round"/>', tick: '<path d="M4 13l5 6L20 5" fill="none" stroke="#55733a" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>',
  sun: '<circle cx="12" cy="12" r="6" fill="#f2c250"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2" stroke="#d98a2b" stroke-width="2.200" stroke-linecap="round"/>', dot: '<circle cx="12" cy="12" r="5" fill="#2b2a3a"/>',
};
class Reel {
  constructor({ ticks, log, marks = [], players, on }) {
    Object.assign(this, { ticks, on, x: -1, sec: -1 });
    const W = 1000, H = 100, top = Math.max(1000, ...log.map((p) => Math.max(p[0], p[1] ?? 0))) * 1.06, n = Math.max(1, ticks / 60), duel = players.length > 1;
    const curve = (i) => log.map((p, t) => `${t ? 'L' : 'M'}${((Math.min(t, n) / n) * W).toFixed(1)} ${(H - (p[i] / top) * H).toFixed(1)}`).join('');
    this.el = make('reel paper', `<i class="tape"></i><i class="tape"></i><button class="btn play" aria-label="Play or pause"><svg viewBox="0 0 24 24"><path class="go" d="M7 4.500v15L20 12Z"/><path class="hold" d="M6 4h4.500v16H6ZM13.500 4H18v16h-4.500Z"/></svg></button>
      <div class="graph"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${duel ? `<path class="line1" d="${curve(1)}"/>` : ''}<path class="line0" d="${curve(0)}"/></svg><div class="pins"></div><i class="head"></i></div>
      <div class="when"><b></b><small>of ${clock(ticks / 60)}</small></div><div class="speeds">${SPEEDS.map((x) => `<button data-x="${x}">${x === 0.5 ? '&frac12;' : x}&times;</button>`).join('')}</div>
      ${on.save ? '<button class="btn quiet keep" title="Save this match as a file">Save</button>' : ''}<button class="btn quiet cam" title="Camera"><kbd>C</kbd>Camera</button><button class="btn quiet out" title="Leave"><kbd>Esc</kbd>Close</button><div class="names"></div>`);
    const q = (s) => this.el.querySelector(s), graph = q('.graph');
    this.head = q('.head');
    this.time = q('.when b');
    this.speeds = [...this.el.querySelectorAll('.speeds button')];
    q('.names').append(...players.map((p, i) => { const s = make(`name${i}`, '', 'span'); s.textContent = p.name ?? p; return s; }));
    q('.pins').append(...marks.map((m) => { const s = make('', `<svg viewBox="0 0 24 24">${GLYPH[MARK[m.kind]] ?? GLYPH.dot}</svg>`, 'i'); if (MARK[m.kind] === 'paw' || MARK[m.kind] === 'walnut') s.replaceChildren(pic(MARK[m.kind])); s.style.left = `${(m.tick / ticks) * 100}%`; return s; }));
    q('.play').onclick = () => on.pause();
    q('.cam').onclick = () => on.camera();
    q('.out').onclick = () => on.exit();
    if (on.save) q('.keep').onclick = () => on.save();
    this.speeds.forEach((b) => { b.onclick = () => on.speed(+b.dataset.x); });
    const seek = (e) => { const r = graph.getBoundingClientRect(); on.seek(Math.round(clamp((e.clientX - r.left) / r.width) * ticks)); };
    graph.onpointerdown = (e) => { graph.setPointerCapture(e.pointerId); seek(e); };
    graph.onpointermove = (e) => { if (e.buttons & 1) seek(e); };
  }
  at({ tick, speed, paused }) {
    const x = Math.round((tick / this.ticks) * 4000) / 40, sec = Math.floor(tick / 60);
    if (x !== this.x) this.head.style.left = `${(this.x = x)}%`;
    if (sec !== this.sec) this.time.textContent = clock((this.sec = sec));
    if (paused !== this.paused) this.el.classList.toggle('paused', (this.paused = paused));
    if (speed !== this.speed) { this.speed = speed; this.speeds.forEach((b) => b.classList.toggle('on', +b.dataset.x === speed)); }
  }
}
