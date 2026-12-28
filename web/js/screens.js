// The menus: a wooden sign, index cards, tape. Contract: docs/CLIENT.md. main.js decides what happens, this only shows and asks.
// Everything works with the mouse, with the arrow keys + Enter + Escape, and with a gamepad (which arrives as those keys).
import { pic, portrait, scene } from '../assets/paper/drawings.js';
import { KINDS, MEDALS, clock, fit, motion } from './hud.js';
import { PRIZES, forget } from './store.js';

// h('div.a.b', { attributes }, children ...). Texts are never read as HTML.
const h = (sel, ...rest) => {
  const [tag, ...cls] = sel.split('.'), e = document.createElement(tag || 'div');
  if (cls.length) e.className = cls.join(' ');
  for (const k of rest.flat(3)) {
    if (k === null || k === undefined || k === false) continue;
    if (k instanceof Node || typeof k !== 'object') e.append(k);
    else for (const [n, v] of Object.entries(k)) n.startsWith('on') ? (e[n] = v) : n.startsWith('--') ? e.style.setProperty(n, v) : e.setAttribute(n, v);
  }
  return e;
};
const num = (n) => Math.round(n).toLocaleString('en'), secs = (s) => s.toFixed(1), many = (n, one, more = one + 's') => `${num(n)} ${n === 1 ? one : more}`;
const tape = (c, more = {}) => h('i.tape', c ? { '--tape': `var(--${c})`, ...more } : more);
const btn = (text, go, { cls = '', key, small, ...more } = {}) => h(`button.btn${cls && '.' + cls.split(' ').join('.')}`, { type: 'button', onclick: go, ...more }, key && h('kbd', key), h('span', text, small && h('small', small)));
const turn = (i) => `${[-0.9, 0.6, -0.4, 0.9, 0.5, -0.8, 0.8, -0.5][i % 8]}deg`;
const practice = (r) => (r.round < 2 ? 'never practised' : `${num(r.round)} nights of practice`);
const list = (need) => h('.needs', need.map((n, k) => n > 0 && h('span', pic(KINDS[k]), h('b', `${n}`))));

const WHY = [['every', 'paw', (q) => `Round ${num(q.round)}`], ['fast', 'medal_gold', () => 'Record'], ['comeback', 'berry', () => 'Comeback'], ['lead', 'walnut', () => 'Thriller']];
const why = (q) => WHY.find(([k]) => q.why?.includes(k)) || WHY[0];

export class Screens {
  constructor(root, { store, save, sound, act }) {
    Object.assign(this, { root, store, save, sound, act, open: null, card: null, arena: 7 });
    root.classList.add('screens');
    // whatever the mouse touches gets the focus, so that mouse, keys and gamepad always agree
    root.addEventListener('pointermove', (e) => { const b = e.target.closest?.('button, a'); if (b && b !== document.activeElement) b.focus({ preventScroll: true }); });
    root.addEventListener('focusin', () => this.ready && this.sound?.ui('hover'));
    root.addEventListener('click', (e) => { if (e.target.closest('button, a')) this.sound?.ui('press'); }, true);
    motion(store.settings.calm === null ? '' : store.settings.calm ? 'calm' : 'lively');
  }

  show(name, data = {}) {
    if (!this[name]) return;
    const same = this.open === name;
    this.close(same);
    this.open = name;
    this.data = data;
    this.ready = false;
    this.card = h(`section.screen.${name}`, { 'aria-label': name }, this[name](data));
    this.root.append(this.card);
    for (const e of this.card.querySelectorAll('.fit')) fit(e);
    (this.card.querySelector('.first') || this.card.querySelector('button'))?.focus({ preventScroll: true });
    if (!same && name !== 'title' && name !== 'versus') this.sound?.ui('open');
    this.ready = true;
  }
  hide() { this.close(); this.open = null; }
  close(at_once) {
    clearTimeout(this.timer);
    const old = this.card;
    this.card = null;
    if (!old) return;
    if (at_once) return old.remove();
    old.classList.add('off');
    old.inert = true;
    setTimeout(() => old.remove(), 240);
  }
  again(more = {}) { const f = document.activeElement?.dataset?.id; this.show(this.open, { ...this.data, ...more }); this.card.querySelector(`[data-id="${f}"]`)?.focus({ preventScroll: true }); }

  key(code) {
    if (!this.card) return false;
    const now = document.activeElement;
    if (code === 'Escape') {
      if (this.open === 'title') return false;
      this.sound?.ui('back');
      const leave = { versus: 'leave', result: 'leave', pause: 'resume' }[this.open];
      this.act(leave || 'back');
      return true;
    }
    if (code === 'Enter' || code === 'Space' || code === 'NumpadEnter') {
      if (this.open === 'versus') return this.start(), true;
      if (this.card.contains(now) && now.matches('button, a')) now.click();
      else this.card.querySelector('.first, button')?.focus();
      return true;
    }
    const d = { ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0], KeyW: [0, -1], KeyS: [0, 1], KeyA: [-1, 0], KeyD: [1, 0] }[code];
    if (!d) return false;
    if (d[0] && now?.type === 'range') {
      now.value = +now.value + d[0] * now.step * 2;
      now.dispatchEvent(new Event('input', { bubbles: true }));
      return true;
    }
    this.move(now, d);
    return true;
  }
  move(now, [dx, dy]) {                                            // the nearest thing in that direction
    const all = [...this.card.querySelectorAll('button:not([disabled]), input, a')];
    if (!all.includes(now)) return void all[0]?.focus();
    const r = now.getBoundingClientRect();
    let best = null, least = Infinity;
    for (const e of all) {
      const q = e.getBoundingClientRect(), x = (q.left + q.right - r.left - r.right) / 2, y = (q.top + q.bottom - r.top - r.bottom) / 2, along = x * dx + y * dy;
      const gap = dx ? Math.max(0, Math.max(q.top, r.top) - Math.min(q.bottom, r.bottom)) : Math.max(0, Math.max(q.left, r.left) - Math.min(q.right, r.right));   // 0 = in line
      if (e === now || along < 6) continue;
      const cost = along + gap * 4 + Math.abs(x * dy + y * dx) * 0.4;
      if (cost < least) (least = cost), (best = e);
    }
    best?.focus({ preventScroll: true });
    best?.scrollIntoView({ block: 'nearest' });
  }
  head(title, text, ...more) { return h('header', h('.board', h('h1', title)), text && h('p.hand.sub', text), ...more, btn('Back', () => this.act('back'), { cls: 'quiet back', key: 'Esc' })); }

  // ------------------------------------------------------------------------------------------------------------- screens
  title({ rival, wins }) {
    const go = (name) => () => this.act('screen', { name }), item = (text, name, icon) => btn(text, go(name), { cls: 'quiet', 'data-id': name });
    const sign = h('img.sign', { src: 'assets/paper/sign.webp', alt: 'Hamster Heist', draggable: 'false' });
    return [h('.shade'), sign,
      h('button.play.btn.first', { type: 'button', 'data-id': 'play', onclick: () => this.act('duel', { rung: rival.rung }) }, portrait(rival), h('span', h('b', 'Play'), h('small', `against ${rival.name}`))),
      h('nav', item('Rivals', 'rivals'), item('Lessons', 'stages'), item('Watch it learn', 'race'), item('Replays', 'theatre'), item('Wardrobe', 'wardrobe'), item('Training lab', 'lab'), item('How to play', 'help'), item('Settings', 'settings')),
      h('.paper.tonight', { '--turn': '1.6deg' }, tape('berry'), h('h2', 'Tonight'), h('p.hand', 'Fill your pantry before sunrise, and before the other hamster does.'), list([20, 5, 2]),
        h('p.hand.score', wins ? `${many(wins, 'win')} so far` : 'Eight rivals. All of them learnt this by themselves.'))];
  }

  rivals({ rivals, rung }) {
    const beaten = this.store.ladder.beaten;
    const arena = (i, name, time) => h(`button.btn.${this.arena === i ? 'on' : 'quiet'}`, { type: 'button', 'data-id': 'arena' + i, 'aria-pressed': this.arena === i, onclick: () => { this.arena = i; this.again(); } }, h('span', name, h('small', time)));
    return [h('.shade.full'), this.head('Who is it tonight?', 'The same AI at eight ages. The older it is, the more nights it has practised.'),
      h('.cards.four', rivals.map((r, i) => h(`button.paper.card.rival${r.rung === rung ? '.first' : ''}`, { type: 'button', '--turn': turn(i), 'data-id': r.id, onclick: () => this.act('duel', { rung: r.rung, stage: this.arena }) },
        r.rung === rung && tape('butter'), h('.photo', portrait(r)), h('.text', h('h3.fit', `${r.rung}. ${r.name}`), h('p.hand', r.line), h('p.fine', practice(r))),
        beaten[r.id] > 0 && h('b.won', beaten[r.id] > 1 ? `beaten ×${beaten[r.id]}` : 'beaten')))),
      h('footer', h('span', 'Where?'), arena(7, 'The desk', '3 minutes, the whole list'), arena(6, 'Cookie tin', '90 seconds, seeds only'))];
  }

  stages({ stages, medals, ghosts }) {
    const total = Object.values(medals).reduce((a, m) => a + m.medal, 0);
    return [h('.shade.full'), this.head('Lessons', 'The AI went to this school, too. Beat its old records.', h('.total', pic('medal_gold'), h('b', `${total}`), h('small', '/ 24'))),
      h('.cards.four', stages.map((s, i) => {
        const have = medals[i] || { medal: 0, best: 0 }, plan = ghosts?.stages.find((g) => g.stage === i + 1), duel = s.players > 1;
        return h('button.paper.card.lesson', { type: 'button', '--turn': turn(i + 3), 'data-id': s.key, onclick: () => this.act('stage', { index: i }) },
          scene(s.key), h('h3.fit', `${i + 1}. ${s.title}`), h('p.hand', s.idea),
          h('.medals', [1, 2, 3].map((k) => { const g = plan?.ghosts.find((x) => x.medal === k); return h(`span${have.medal >= k ? '.got' : ''}`, pic('medal_' + MEDALS[k]), h('small', duel ? `rung ${[3, 5, 8][k - 1]}` : g ? `${secs(g.seconds)} s` : '–')); })),
          have.best > 0 && h('b.won', `${secs(have.best)} s`));
      }))];
  }

  race({ stages, brains }) {
    const crew = brains.map((b) => (b.round < 2 ? 'untrained' : many(b.round, 'round')));
    return [h('.shade.full'), this.head('Watch it learn', brains.length ? `One hamster, ${brains.length} ages, all at once: ${crew.join(', ')}.` : 'There are no brains to watch yet.'),
      h('.cards.three', brains.length ? stages.map((s, i) => h('button.paper.card.lesson', { type: 'button', '--turn': turn(i), 'data-id': s.key, onclick: () => this.act('race', { index: i }) }, scene(s.key), h('h3', `${i + 1}. ${s.title}`), h('p.hand', s.idea))) : [])];
  }

  theatre({ shipped = [], runs = [], tab = 0, kind = 'all' }) {
    const shelves = [...(shipped.length ? [{ name: 'Highlights', replays: shipped }] : []), ...runs], now = shelves[Math.min(tab, shelves.length - 1)], some = kind === 'all' ? now?.replays : now?.replays.filter((q) => why(q)[0] === kind);
    const row = (q, i) => {
      const [, icon, name] = why(q), duel = q.stage > 6, s = STAGE[q.stage - 1];
      return h('button.row', { type: 'button', 'data-id': 'r' + i, onclick: () => this.act('replay', { url: q.file }) }, pic(icon), h('h3', q.title || name(q)), h('span.hand', `${q.stage}. ${s}`),
        h('span.big', duel ? `${num(q.points[0])} : ${num(q.points[1])}` : q.winner >= 0 ? `${secs(q.seconds)} s` : 'not finished'), h('span.fine', q.round < 2 ? 'first try' : `round ${num(q.round)}`), h('i.go', '▶'));
    };
    return [h('.shade.full'), this.head('Replays', 'Every 1000th night of practice is on file, and all the records. Drop a replay file anywhere on this window to watch it.'),
      h('.shelf', h('.tabs', shelves.map((s, i) => h(`button.tab${s === now ? '.on' : ''}`, { type: 'button', 'data-id': 'tab' + i, onclick: () => this.again({ tab: i, kind: 'all' }) }, s.name))),
        h('.paper.lined.rows', now && now.replays.length > 12 && h('.chips', [['all', 'All'], ['every', 'Every 1000th'], ['fast', 'Records'], ['comeback', 'Comebacks'], ['lead', 'Thrillers']].map(([k, t]) => h(`button.chip${k === kind ? '.on' : ''}`, { type: 'button', 'data-id': 'k' + k, onclick: () => this.again({ kind: k }) }, t))),
          h('.scroll', some?.length ? some.slice(0, 300).map(row) : h('p.hand.none', 'Nothing here yet. Train an AI, and its replays appear on this shelf.'))))];
  }

  settings() {
    const s = this.store.settings, set = (k, v) => { s[k] = v; this.save(); if (k === 'calm') motion(v ? 'calm' : 'lively'); this.act('settings'); };
    const now = (k) => s[k] ?? matchMedia('(prefers-reduced-motion: reduce)').matches;
    const slider = (k, name) => h('label', h('span', name), h('input', { type: 'range', min: 0, max: 1, step: 0.05, value: s[k], 'data-id': k, '--v': s[k], oninput: (e) => { e.target.style.setProperty('--v', e.target.value); set(k, +e.target.value); if (k === 'effects') this.sound?.ui('hover'); } }));
    const pick = (k, name, options) => h('label', h('span', name), h('.pick', options.map(([v, t]) => h(`button.btn.${now(k) === v ? 'on' : 'quiet'}`, { type: 'button', 'data-id': k + v, 'aria-pressed': now(k) === v, onclick: () => { set(k, v); this.again(); } }, t))));
    return [h('.shade.full'), h('.paper.sheet', tape('leaf'), h('h1', 'Settings'), slider('effects', 'Sounds'), slider('music', 'Music'),
      pick('camera', 'Camera', [['desk', 'Whole desk'], ['chase', 'Behind you']]), pick('quality', 'Picture', [['auto', 'Automatic'], ['high', 'Fine'], ['low', 'Fast']]),
      pick('shake', 'Camera shake', [[true, 'On'], [false, 'Off']]), pick('calm', 'Motion', [[false, 'Lively'], [true, 'Calm']]),
      h('label', h('span', 'Full screen'), h('.pick', btn('On or off', () => this.act('fullscreen'), { cls: 'quiet', key: 'F', 'data-id': 'full' }))),
      h('footer', btn(this.sure ? 'Really forget everything?' : 'Start over', () => { if (this.sure) { forget(); this.sure = false; this.act('settings'); this.act('back'); } else { this.sure = true; this.again(); } }, { cls: 'quiet', 'data-id': 'forget' }), btn('Done', () => this.act('back'), { cls: 'first', key: 'Esc' })))];
  }

  wardrobe({ rivals }) {
    const { look, won } = this.store, wearing = (o) => ('coat' in o ? look.coat === o.coat : look.wear === o.wear), put = (o) => { Object.assign(look, o); this.save(); this.act('dress'); this.again(); };
    const thing = (o, text, from) => {
      const r = from && rivals.find((q) => q.id === from), mine = !from || won.includes(from);
      return h(`button.paper.card.thing${wearing(o) ? '.on' : ''}${mine ? '' : '.locked'}`, { type: 'button', '--turn': turn(text.length), 'data-id': JSON.stringify(o), 'aria-pressed': wearing(o), onclick: () => (mine ? put(o) : this.act('duel', { rung: r?.rung ?? 1 })) },
        portrait(YOU({ ...look, ...o })), h('b', text), !mine && h('p.hand', `beat ${r?.name ?? 'them'} to win it`));
    };
    return [h('.shade.full'), this.head('Wardrobe', 'Beat a rival, and something of theirs is yours.'), h('.paper.mirror', { '--turn': '-1.4deg' }, tape('ginger'), h('.photo', portrait(YOU(look))), h('h2', 'You')),
      h('.things', h('h2', 'Fur'), h('.row5', thing({ coat: 'ginger' }, 'Ginger'), thing({ coat: 'cream' }, 'Cream', 'crumb'), thing({ coat: 'slate' }, 'Slate', 'pip'), thing({ coat: 'cocoa' }, 'Cocoa', 'biscuit'), thing({ coat: 'soot' }, 'Midnight', 'foil')),
        h('h2', 'Things to wear'), h('.row5', thing({ wear: null }, 'Nothing'), thing({ wear: 'patch_button' }, 'Eyepatch', 'button'), thing({ wear: 'hat_paper' }, 'Paper hat', 'captain'), thing({ wear: 'hat_beanie' }, 'Woolly hat', 'woolly'), thing({ wear: 'scarf_felt' }, 'Scarf', 'duchess'), thing({ wear: 'crown_foil' }, 'Crown', 'foil')))];
  }

  help() {
    const how = [['list', 'Fill your list: seeds, berries and walnuts. The fuller pantry at sunrise wins, a full one wins at once.'], ['cheeks', 'Cheeks hold eight seeds. Full cheeks make you slow, so roll home in time.'], ['nutball', 'A walnut is too big to carry. Push it into your nest.'],
      ['dash', 'Dash into the other hamster and its cheeks pop open.'], ['raid', 'Whoever leads by a lot has an open nest. Go and help yourself.'], ['cat', 'The paw lands where you are heading. Brake, or turn away.']];
    const keys = [[['W', 'A', 'S', 'D'], 'or arrows: roll', 'left stick'], [['Space'], 'jump', 'A'], [['J'], 'or Shift, or click: dash', 'X'], [['C'], 'camera', 'Y'], [['R'], 'start again', 'View'], [['Esc'], 'or P: pause', 'Menu'], [['F'], 'full screen', null]];
    return [h('.shade.full'), this.head('How to play'), h('.cards.three', how.map(([k, t], i) => h('.paper.card.how', { '--turn': turn(i) }, scene(k), h('p.hand', t)))),
      h('.paper.keys', { '--turn': '-.3deg' }, keys.map(([k, t, pad]) => h('.k', h('span', k.map((x) => h('kbd', x))), h('b', t), pad && h('small', pad))))];
  }

  pause({ mode }) {
    const go = (name) => () => this.act(name);
    return [h('.shade.full'), h('.paper.sheet.small', tape('bluebell'), h('h1', 'Paused'), h('p.hand', 'The cat waits politely.'), btn('Go on', go('resume'), { cls: 'first wide', key: 'Esc' }), btn('Start again', go('restart'), { cls: 'quiet wide', key: 'R' }),
      btn('Settings', () => this.act('screen', { name: 'settings' }), { cls: 'quiet wide' }), btn('How to play', () => this.act('screen', { name: 'help' }), { cls: 'quiet wide' }), btn(mode === 'stage' ? 'Back to the lessons' : 'Leave', go('leave'), { cls: 'quiet wide' }))];
  }

  versus({ rival, stage }) {
    const side = (who, name, line, k) => h(`.paper.card.side${k}`, { '--turn': k ? '2deg' : '-2deg' }, tape(k ? 'bluebell' : 'ginger'), h('.photo', portrait(who)), h('h2.fit', name), h('p.hand', line));
    this.timer = setTimeout(() => this.start(), 3400);
    return [h('.shade'), h('.pair', side(YOU(this.store.look), 'You', this.store.matches ? 'Small paws, big plans.' : 'First night out.', 0), h('b.vs', 'vs'), side(rival, rival.name, rival.line, 1)),
      h('.paper.goal2', { '--turn': '-.6deg' }, h('h3', stage.title), list(stage.need), h('p.hand', `${clock(stage.seconds)} until sunrise`)), btn('Ready', () => this.start(), { cls: 'first', key: 'Enter' })];
  }
  start() { if (this.open !== 'versus') return; clearTimeout(this.timer); this.act('ready'); }

  result(d) {
    const { mode, won, players, stage, rival, next, line, seconds, best, medal, newMedal, ghosts } = d, duel = players.length > 1, go = (name) => () => this.act(name);
    const title = mode === 'race' ? 'School report' : duel ? (won ? 'Pantry secured!' : won === null ? 'A sunrise draw' : 'Out-nibbled!') : won ? 'Pantry full!' : 'Sunrise!';
    const facts = duel ? [['Biggest haul', 'bestHaul'], ['Raided', 'raided'], ['Rams', 'rams'], ['Falls', 'falls'], ['Cat', 'catHits']].map(([t, k]) => [t, players[0].totals[k], players[1].totals[k]]).filter((f) => f[1] || f[2]) : [];
    const middle = duel
      ? h('.table', h('span'), h('b.who0', players[0].name), h('b.who1.fit', players[1].name), h('span.what', 'Pantry'), h('b.sum', num(players[0].points)), h('b.sum', num(players[1].points)),
        stage.need.map((n, k) => n > 0 && [h('span.what', pic(KINDS[k])), h('span', `${players[0].stored[k]} / ${n}`), h('span', `${players[1].stored[k]} / ${n}`)]), facts.map((f) => [h('span.what.fine', f[0]), h('span.fine', num(f[1])), h('span.fine', num(f[2]))]))
      : h('.times', h('b.time2', won ? secs(seconds) : '–', h('small', won ? 'seconds' : 'not finished')), best > 0 && h('p.fine', won && seconds < best ? `new personal best (was ${secs(best)})` : `your best: ${secs(best)}`),
        ghosts && h('.medals', ghosts.map((g) => h(`span${won && seconds <= g.seconds + 0.02 ? '.got' : ''}`, pic('medal_' + MEDALS[g.medal]), h('small', `${secs(g.seconds)} s`)))));
    return [h('.shade.full.soft'), h(`.paper.sheet.report.${won ? 'good' : won === null ? 'even' : 'bad'}`, tape(won ? 'butter' : 'berry'), medal > 0 && (newMedal || mode === 'duel') && h('.prize', pic('medal_' + MEDALS[medal])), h('h1', title), line && h('p.hand.line2', line), middle,
      d.prize && h('p.up', portrait(YOU(this.store.look)), h('span', `New in your wardrobe: ${d.prize.name}!`)),
      !d.prize && d.up && next?.name && h('p.up', `One rung up! Next on the ladder: ${next.name}.`),
      h('footer', btn(mode === 'duel' ? 'Rematch' : 'Again', go('again'), { cls: `first${won && next ? ' quiet' : ''}`, key: 'R' }), next && btn(next.name ? `Next: ${next.name}` : 'Next lesson', go('next'), { cls: won ? 'first' : 'quiet' }), mode !== 'race' && btn('Watch it', go('watch'), { cls: 'quiet' }), btn('Leave', go('leave'), { cls: 'quiet', key: 'Esc' })))];
  }
}
const YOU = (look) => ({ id: `you-${look.coat}-${look.wear || 'none'}`, coat: look.coat, wear: look.wear });
const STAGE = ['First steps', 'Coaster hop', 'Snack run', 'Berry climb', 'Nutball', 'Cat nap', 'Cookie tin', 'The desk'];
