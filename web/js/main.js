// Hamster Heist in the browser: starts everything, runs the game modes, connects engine, picture, sound and paper.
import * as E from './engine.js';
import { loadActors, Show, TEAM } from './actors.js';
import { Fx } from './fx.js';
import { Hud } from './hud.js';
import { Input } from './input.js';
import { Screens } from './screens.js';
import { Sound } from './sound.js';
import { Stage3D } from './stage3d.js';
import { PRIZES, save, store } from './store.js';
import { pic } from '../assets/paper/drawings.js';

const $ = (id) => document.getElementById(id), pick = (a) => a[Math.floor(Math.random() * a.length)];
const getJson = async (url) => { try { const r = await fetch(url); return r.ok ? await r.json() : null; } catch { return null; } };
const YOU = { color: TEAM[0], coat: 'ginger', mark: 0 }, you = () => ({ ...YOU, ...store.look }), DESK = 7, TIN = 6, MEDAL_RUNGS = [3, 5, 8];
const NAMES = ['seeds', 'berries', 'walnuts'];

let stage, sound, hud, screens, input, fx, run = null, data = {};

// Until an AI has been trained, the scripted bots stand in.
const STAND_INS = [['crumb', 'Crumb', 'cream', null, 'idle'], ['pip', 'Pip', 'cocoa', null, 'rookie'], ['biscuit', 'Biscuit', 'slate', 'scarf_felt', 'forager'], ['foil', 'The Foil King', 'soot', 'crown_foil', 'raider']]
  .map(([id, name, coat, wear, bot], i) => ({ rung: i + 1, id, name, coat, wear, bot, line: 'Has not been to hamster school yet.', elo: [200, 700, 1000, 1240][i], round: 0 }));

async function rivalPlayer(r) { return r.bot ? new E.BotPlayer(r.bot) : new E.BrainPlayer(await E.loadBrain(r.brain), { heat: r.heat ?? 1, slow: r.slow ?? 0 }); }
const lookOf = (r) => ({ color: TEAM[1], coat: r?.coat || 'slate', wear: r?.wear, mark: 1 });

// ----------------------------------------------------------------------------------------------------------------- a run
// One game on the stage: who plays, what the camera does, what is counted.
class Run {
  // o: { mode, stage (from 0), players, looks, names, seed, ghosts: [{ match, look, player }], me: 0 or -1 (nobody), rival, medal, tape }
  constructor(o) { Object.assign(this, { me: 0, ghosts: [], speed: 1, paused: false, acc: 0, state: 'ready', clock: 0, sum: [0, 0], quietFor: {}, said: {} }, o); }

  async open() {
    const st = E.STAGES[this.stage];
    this.match = this.match || new E.Match(this.stage, this.players, this.seed);
    this.seed = this.match.game.seed;
    if (stage.map?.name !== st.map) await stage.load(st.map);
    this.show = await Show.create(stage, this.match, this.looks, this.ghosts, fx);
    this.show.me = Math.max(0, this.me);
    this.label();
    this.show.hamsters.forEach((h) => (h.pose = true));
    stage.night(0);
    stage.rig.snap = true;
    stage.warmUp();
    return this;
  }
  get game() { return this.match.game; }

  // Paper tags that follow the hamsters of a race: how old is this brain, how much has it got?
  label() {
    this.tags?.forEach((t) => t.el.remove());
    this.tags = [];
    if (this.mode !== 'race') return;
    const add = (actor, match, look) => { const el = document.createElement('div'), n = document.createElement('b'); el.className = 'tag'; el.style.setProperty('--side', look.color); el.append(look.label || 'you', n); $('ui').firstChild.append(el); this.tags.push({ el, n, actor, match, has: -1 }); };
    add(this.show.hamsters[0], this.match, this.looks[0]);
    this.ghosts.forEach((g, i) => add(this.show.ghosts[i].actor, g.match, g.look));
  }
  // Behind the hamster you do not see everything: paper arrows at the edge point to your nest, the rival and the walnut.
  point() {
    const on = stage.rig.mode === 'chase' && this.me >= 0 && this.state !== 'over', g = this.game, home = stage.map.nests[0], foe = this.show.hamsters[1]?.track;
    if (on && !this.arrows) {
      this.arrows = ['ball_ginger', 'ball_bluebell', 'walnut'].map((n, i) => { const el = document.createElement('div'); el.className = 'arrow'; el.append(pic(n)); if (!i) { el.replaceChildren('home'); el.classList.add('home'); } $('ui').firstChild.append(el); return el; });
    }
    if (!this.arrows) return;
    const at = [home && [home[0], home[1], 0.5], foe && !g.balls[1].respawn && [foe.x, foe.y, foe.z], g.nut && [g.nut.x, g.nut.y, g.nut.z]], w = innerWidth, h = innerHeight;
    this.arrows.forEach((el, i) => {
      const s = on && at[i] && stage.toScreen(...at[i], (this.aim ??= {}));
      if (!s || (s.seen && s.y > h * 0.24)) return void (el.style.opacity = 0);
      // where it is as seen from you: right of the view or left, ahead or behind
      const me = this.show.hamsters[0].track, dx = at[i][0] - me.x, dy = at[i][1] - me.y, yaw = stage.rig.yaw, a = Math.atan2(dx * Math.cos(yaw) - dy * Math.sin(yaw), dx * Math.sin(yaw) + dy * Math.cos(yaw));
      const x = Math.sin(a), y = -Math.cos(a), k = Math.min((w * 0.45) / Math.max(1e-3, Math.abs(x)), (h * (y < 0 ? 0.2 : 0.4)) / Math.max(1e-3, Math.abs(y)));
      el.style.opacity = 1;
      el.style.transform = `translate(${w / 2 + x * k}px, ${h * 0.5 + y * k}px) translate(-50%, -50%)`;
      el.style.setProperty('--to', `${a}rad`);
    });
  }
  tagAlong() {
    for (const t of this.tags || []) {
      const p = t.actor.track, s = stage.toScreen(p.x, p.y, p.z + 0.9), g = t.match.game, has = g.stage.need.reduce((a, n, k) => a + (n ? (g.stage.touch ? Math.round((g.points(0) * n) / 1000) : g.balls[0].stored(k)) : 0), 0);
      t.el.style.transform = `translate(${s.x.toFixed(1)}px, ${s.y.toFixed(1)}px) translate(-50%, -100%)`;
      t.el.style.opacity = s.seen && !g.balls[0].respawn ? 1 : 0;
      if (has !== t.has) { t.has = has; t.n.textContent = g.points(0) >= g.stage.parts * 1000 ? `${(g.tick / 60).toFixed(1)} s` : has; }
    }
  }

  begin(count = true) {
    if (this.mode !== 'title') hud.begin({ stage: this.game.stage, players: this.names.map((name, i) => ({ name, you: i === this.me })) });
    if (this.plan) hud.goal(this.plan.ghosts);
    this.show.hamsters.forEach((h) => (h.pose = false));
    this.state = count ? 'count' : 'play';
    this.clock = count ? 0 : 99;
    stage.rig.mode = this.camera();
    this.update(0);
    if (this.mode !== 'title') sound.music('match', { tension: 0 });
  }
  camera() { return this.view || (this.me < 0 ? 'desk' : store.settings.camera); }

  // Same players, fresh night
  async again(seed) {
    if (this.busy) return false;                                   // somebody hammers on the R key
    this.busy = true;
    this.show.dispose();
    this.match.restart(seed ?? (this.keepSeed ? this.seed : undefined));
    this.seed = this.match.game.seed;
    for (const g of this.ghosts) g.match.restart(g.match.game.seed);
    Object.assign(this, { acc: 0, state: 'ready', clock: 0, sum: [0, 0], sumAt: [], quietFor: {}, said: {}, speed: 1, paused: false, follow: undefined, shot: undefined, tip: null, tipAt: undefined, beep: null, wasAimed: false, told: false });
    const show = await Show.create(stage, this.match, this.looks, this.ghosts, fx);
    this.busy = false;
    if (this.closed) return show.dispose(), false;
    this.show = show;
    show.me = Math.max(0, this.me);
    this.label();
    input.wait.jump = input.wait.dash = 0;
    return true;
  }

  close() {
    this.closed = true;
    this.tags?.forEach((t) => t.el.remove());
    this.arrows?.forEach((el) => el.remove());
    this.show?.dispose();
    this.match.free();
    for (const g of this.ghosts) g.match.free();
    hud.end();
    sound.quiet(true);
  }

  frame(dt) {
    const c = this.clock;
    if (!this.paused) this.clock += dt;
    if (this.state === 'count') {
      for (const [n, at] of [[3, 0.5], [2, 1.15], [1, 1.8], [0, 2.45]]) if (c < at && this.clock >= at) { hud.count(n); sound.ui(n ? 'count' : 'go'); }
      if (this.clock >= 2.45) { this.state = 'play'; this.clock = 0; }
    }
    let slow = 1;
    if (fx.hit > 0) { fx.hit -= dt; slow = 0.06; }                // a tiny freeze gives hits their weight
    if (this.state === 'play' && !this.paused) {
      this.acc += Math.min(dt, 0.1) * this.speed * slow;
      let left = 600;
      while (this.acc >= E.TICK && this.state === 'play' && left--) {
        this.acc -= E.TICK;
        this.tick();
      }
      if (left <= 0) this.acc = 0;
    }
    const alpha = this.state === 'play' ? this.acc / E.TICK : 1, d = this.paused ? 0 : dt * slow * (this.state === 'over' ? 0.45 : Math.min(this.speed, 2));
    this.show.draw(d, alpha);
    stage.night(this.game.night);
    this.update(dt);
    if (this.state === 'over' && this.clock > (this.short ? 1.2 : 2.6) && !this.told) { this.told = true; this.finished?.(this); }
  }

  tick() {
    const events = this.match.tick();
    for (const g of this.ghosts) if (!g.match.game.done) g.match.tick();
    this.show.tick(events);
    for (const e of events) this.hear(e);
    const g = this.game, left = g.secondsLeft;
    if (this.me >= 0 && !g.done) {
      for (const s of [30, 10]) if (left <= s && !this.said[s] && g.stage.seconds > s * 1.5) { this.said[s] = true; hud.stamp(s === 30 ? '30 seconds!' : 'Hurry!', { tone: 'info' }); }
      if (left <= 10 && Math.ceil(left) !== this.beep) { this.beep = Math.ceil(left); sound.ui('tick'); }
      this.teach();
    }
    if (g.done) {
      this.state = 'over';
      this.clock = 0;
      this.told = false;
      const w = g.winner;
      this.over(w);
    }
  }

  over(w) {
    const g = this.game, full = w >= 0 && g.points(w) >= g.stage.parts * 1000 && g.tick < g.endTick;
    if (this.mode === 'title') return;
    if (this.me >= 0 || this.mode === 'replay') {
      if (full) hud.stamp('Pantry full!', { tone: 'gold' });
      else hud.stamp('Sunrise!', { tone: 'info' });
    }
    if (w >= 0) this.follow = w;
    stage.rig.mode = 'close';
    const won = g.stage.players > 1 ? w === Math.max(0, this.me) : full;
    sound.music(g.stage.players > 1 && w < 0 ? 'draw' : won ? 'win' : 'lose');
    if (w >= 0) this.show.hamsters[w].happy = true;
  }

  // Sounds, stamps and little notes for what just happened
  hear(e) {
    if (this.mode === 'title') return;
    const me = this.me, mine = e.who === me, duel = this.game.stage.players > 1, h = this.show.hamsters[Math.max(0, me)].track;
    const dx = e.x - h.x, far = Math.hypot(dx, e.y - h.y);
    if (this.speed <= 2) sound.event(e, { me: mine || e.who < 0, pan: Math.max(-1, Math.min(1, dx / 14)), near: mine || e.type === 'END' || e.type === 'OVERTIME' ? 1 : Math.max(0.25, 1 - far / 26) });
    const say = (text, tone, side, every = 0) => {                 // not the same thing again and again
      const now = this.game.tick / 60;
      if (this.quietFor[text] > now) return;
      this.quietFor[text] = now + every;
      hud.stamp(text, { tone, side });
    };
    if (e.type === 'STORE' || e.type === 'RAID') this.sum[e.who] = (this.sum[e.who] || 0) + 1, (this.sumAt ??= [])[e.who] = this.game.tick;
    if (me < 0) return;
    const you = (a, b, tone, tone2 = tone === 'good' ? 'bad' : 'good', every = 0) => { if (mine) say(a, tone, duel ? 0 : undefined, every); else if (b) say(b, tone2, 1, every); };
    switch (e.type) {
      case 'RAM': you('Bonk!', 'Ouch!', 'good'); input.rumble(mine ? 0.4 : 0.9, 160); break;
      case 'CLASH': say('Clonk!', 'info'); input.rumble(0.6, 120); break;
      case 'PART_DONE': you(`All ${NAMES[e.n]}!`, `${this.names[1]} has all ${NAMES[e.n]}`, 'gold', 'info'); break;
      case 'OPEN': if (e.n) you('Your nest is open!', 'Raid time!', 'bad', 'good', 12); break;
      case 'RAID': you('Mine now!', 'Raided!', 'good', 'bad', 8); break;
      case 'FALL': you('Butterpaws!', 'Down it goes!', 'bad'); if (mine) input.rumble(0.5, 200); break;
      case 'CAT_AIM': if (mine) say('The cat sees you!', 'bad'); break;
      case 'CAT_HIT': you('Squished!', 'Squished!', 'bad', 'good'); if (mine) input.rumble(1, 260); break;
      case 'CAT_SLAM': if (!this.game.events().some((q) => q.type === 'CAT_HIT') && this.wasAimed) say('Missed you!', 'good'); break;
      case 'NUT_HIT': if (e.who >= 0) { const n = this.game.nut; this.shot = { who: e.who, far: Math.hypot(n.x - (e.who ? 1 : -1) * Math.abs(stage.map.nests[0]?.[0] ?? 0), n.y - (stage.map.nests[0]?.[1] ?? 0)) }; } break;
      case 'NUT_HOME': you(this.shot?.who === e.who && this.shot.far > 6.5 ? 'What a shot!' : 'Walnut!', `${this.names[1]} got a walnut`, 'gold', 'info'); break;
      case 'OVERTIME': say('Next one wins!', 'gold'); sound.music('overtime', { tension: 1 }); break;
    }
    if (e.type === 'CAT_AIM') this.wasAimed = mine;
  }

  // First steps: one tip at a time, each shown until it has been understood once.
  teach() {
    if (this.game.tick % 3) return;
    const g = this.game, b = g.balls[0], t = g.tick / 60, st = g.stage, did = store.helped, pad = input.used === 'pad';
    const tips = [
      ['roll', t > 0.2, () => b.speed > 5, pad ? 'Roll with the left stick' : 'Roll', pad ? null : ['W', 'A', 'S', 'D']],
      ['jump', st.index >= 1 && t > 5 && st.index !== 2, () => b.vz > 5, 'Hop onto things', pad ? ['A'] : ['Space']],
      ['home', !st.touch && b.load >= (st.need[0] ? 5 : 2) && !b.inNest, () => b.stored(0) + b.stored(1) > 0, 'Cheeks full? Roll home to your nest!', null],
      ['dash', st.index >= 1 && t > 12, () => b.revving, 'Dash: a ram, a leap, a kick', pad ? ['X'] : ['J']],
      ['nut', st.need[2] > 0 && t > (st.index === 4 ? 0.5 : 40), () => b.stored(2) > 0, 'Too big to carry. Push it home, or dash into it!', null],
      ['cat', st.cat && g.cat.phase > 0 && g.cat.target === 0, () => g.cat.phase === 0 && did.catSeen, 'The paw lands where you are heading. Brake or turn!', null],
      ['raid', st.raid && g.balls[1]?.open, () => b.inNest === 2, 'Their nest is open. Help yourself!', null],
    ];
    if (st.cat && g.cat.phase === E.CAT.LOCKED) did.catSeen = true;
    if (this.tip) {
      const q = tips.find((x) => x[0] === this.tip);
      if (q[2]() || t - this.tipAt > 14) { if (q[2]()) { did[this.tip] = true; save(); } this.tip = null; hud.hint(null); this.tipAt = t; }
    } else if (t - (this.tipAt ?? -9) > 1.2) {
      const q = tips.find((x) => !did[x[0]] && x[1]);
      if (q) { this.tip = q[0]; this.tipAt = t; hud.hint(q[3], q[4]); sound.ui('open'); }
    }
  }

  update(dt) {
    const g = this.game, two = g.stage.players > 1, people = this.show.people(this.follow ?? Math.max(0, this.me));
    stage.rig.update(this.paused ? 0 : dt, stage.rig.mode === 'close' ? people.slice(0, 1) : this.solo ? people.slice(0, 1) : people);
    if (this.mode === 'title') return;
    this.tagAlong();
    this.point();
    hud.update({ points: g.balls.map((b, i) => g.points(i)), stored: g.balls.map((b) => [b.stored(0), b.stored(1), b.stored(2)]), cheeks: g.balls.map((b) => [b.cheeks(0), b.cheeks(1)]),
      seconds: g.secondsLeft, night: g.night, overtime: g.phase === E.PHASE.OVERTIME, open: g.balls.map((b) => b.open) }, dt);
    if (this.tape) hud.replayAt({ tick: g.tick, speed: this.speed, paused: this.paused });
    // "+6" over the nest once the unloading is finished
    for (let i = 0; i < g.balls.length; i++)
      if (this.sum[i] && g.tick - this.sumAt[i] > 20) {
        const p = this.show.hamsters[i].track, s = stage.toScreen(p.x, p.y, p.z + 1.4);
        if (s.seen) hud.pop(s.x, s.y, '+' + this.sum[i], i === this.me ? 'good' : 'info');
        if (this.sum[i] >= 7 && i === this.me) hud.stamp('Big haul!', { tone: 'gold', side: two ? 0 : undefined });
        this.sum[i] = 0;
      }
    // Sound that never stops: rolling, winding up, the cat, the music's tension
    if (this.speed <= 2) {
      const live = this.state === 'play' && !this.paused, h = this.show.hamsters[Math.max(0, this.me)].track, on = live ? 1 : 0;
      g.balls.forEach((b, i) => {
        const p = this.show.hamsters[i].track, far = Math.hypot(p.x - h.x, p.y - h.y), near = (i === this.me ? 1 : 0.55 * Math.max(0, 1 - far / 18)) * on;
        sound.rolling(i, { speed: b.respawn ? 0 : b.speed, grounded: b.grounded && !b.respawn, surface: SURFACE[g.stage.map] || 'wood', near, pan: Math.max(-1, Math.min(1, (p.x - h.x) / 14)) });
        sound.winding(i, live && b.revving ? 1 - (b.dash - E.DASH.GO - E.DASH.SKID) / E.DASH.REV : 0);
      });
      const c = g.cat;
      sound.cat(live && c.phase ? (c.phase === E.CAT.AIMING ? 0.55 * (1 - c.t / E.CAT.AIM) : 0.55 + 0.45 * (1 - c.t / E.CAT.LOCK)) : 0);
      if (this.state === 'play' && this.game.phase === E.PHASE.PLAY) sound.music('match', { tension: Math.min(1, g.night * 0.55 + (two ? 0.3 * Math.max(0, 1 - Math.abs(g.points(0) - g.points(1)) / 700) * g.night + 0.15 * (Math.max(g.points(0), g.points(1)) / (g.stage.parts * 1000)) : 0.25 * g.night) + (g.secondsLeft < 30 ? 0.25 : 0)) });
    }
  }
}
const SURFACE = { board: 'wood', coasters: 'cork', tray: 'tray', shelf: 'wood', nutball: 'wood', sill: 'wood', tin: 'tin', desk: 'felt' };

// --------------------------------------------------------------------------------------------------------------- the modes
let turnToken = 0;
async function change(make) {                                      // leaves the current game, starts another; the last wish wins
  const token = ++turnToken;
  $('cover').classList.remove('gone');
  await new Promise((r) => setTimeout(r, 180));
  run?.close();
  run = null;
  let next;
  try { next = await make(); } catch (e) {                         // a file is missing or broken: say so and go back to the start
    console.error(e);
    const p = $('cover').querySelector('p'), before = p.textContent;
    p.textContent = `That did not work: ${e.message}`;
    await new Promise((r) => setTimeout(r, 2500));
    p.textContent = before;
    if (token !== turnToken) return null;
    if (!change.failed) { change.failed = true; await showTitle(); } else $('cover').classList.add('gone');   // not even the title's match: then without a picture behind the menu
    return null;
  }
  change.failed = false;
  await calm(120);
  if (token !== turnToken) { next?.close(); return null; }
  run = next;
  $('cover').classList.add('gone');
  return next;
}

async function showTitle() {
  const r = data.rivals;
  await change(async () => {
    const a = r[Math.min(r.length - 1, 5)], b = r[r.length - 1], q = new Run({ mode: 'title', me: -1, stage: DESK, players: [await rivalPlayer(a), await rivalPlayer(b)], looks: [YOU, lookOf(b)], names: ['', ''], short: true });
    q.finished = () => q.again().then((ok) => ok && q.begin(false));
    await q.open();
    q.begin(false);
    stage.rig.mode = 'drift';
    q.camera = () => 'drift';
    return q;
  });
  sound.quiet(false);
  sound.music('title');
  screens.show('title', { rival: suggested(), wins: Object.values(store.ladder.beaten).reduce((a, b) => a + b, 0) });
}
const suggested = () => data.rivals[Math.min(Math.max(store.ladder.rung, 1), data.rivals.length) - 1];

async function duel({ rung, stage: s = DESK, fromStages = false }) {
  const rival = data.rivals[Math.min(Math.max(rung, 1), data.rivals.length) - 1];
  screens.hide();
  const q = await change(async () => new Run({ mode: 'duel', stage: s, rival, fromStages, players: [(g) => human(g), await rivalPlayer(rival)], looks: [you(), lookOf(rival)], names: ['You', rival.name] }).open());
  if (!q) return;
  q.finished = duelOver;
  stage.rig.mode = 'close';
  sound.quiet(false);
  sound.music(null);
  screens.show('versus', { rival, stage: E.STAGES[s] });
}
const human = (game) => input.read(game.balls[0], stage.rig.mode === 'chase' ? stage.rig.yaw : 0);

function duelOver(q) {
  const g = q.game, won = g.winner === 0 ? true : g.winner === 1 ? false : null, L = store.ladder, id = q.rival.id, before = L.rung;
  store.matches++;
  if (won) { L.beaten[id] = (L.beaten[id] || 0) + 1; L.rung = Math.min(data.rivals.length, Math.max(L.rung, q.rival.rung) + (q.rival.rung >= L.rung ? 1 : 0)); L.losses = 0; }
  else if (won === false && q.rival.rung <= L.rung) { L.losses++; L.rung = Math.max(1, L.rung - (L.losses >= 2 ? 2 : 1)); }
  let medal = 0, prize = null;
  if (won && PRIZES[id] && !store.won.includes(id)) { prize = PRIZES[id]; store.won.push(id); if (prize.wear) store.look.wear = prize.wear; }
  if (won) { medal = MEDAL_RUNGS.filter((r) => q.rival.rung >= Math.min(r, data.rivals.length)).length; award(q.stage, medal); }
  save();
  screens.show('result', { mode: 'duel', won, players: summary(q), seconds: g.tick / 60, best: null, medal: q.fromStages ? medal : 0, stage: g.stage, rival: q.rival, next: won && q.rival.rung === data.rivals.length ? null : suggested(), up: L.rung > before, prize, line: remark(q, won) });
}

async function solo({ index }) {
  if (index >= TIN) return duel({ rung: MEDAL_RUNGS[Math.min(store.medals[index]?.medal || 0, 2)], stage: index, fromStages: true });
  screens.hide();
  const plan = data.medals?.stages.find((s) => s.stage === index + 1), have = store.medals[index]?.medal || 0;
  const goal = plan?.ghosts.find((g) => g.medal === Math.min(3, have + 1)) || plan?.ghosts.at(-1), tape = goal && (await getJson(goal.file));
  const q = await change(async () => new Run({ mode: 'stage', stage: index, seed: plan?.seed, keepSeed: true, players: [(g) => human(g)], looks: [you()], names: ['You'], goal, plan,
    ghosts: tape && tape.rules === E.rulesId() ? [{ match: E.replayMatch(tape), look: { color: ['#c08a5a', '#b9bccb', '#f2c250'][goal.medal - 1], coat: 'cream' } }] : [] }).open());
  if (!q) return;
  q.finished = soloOver;
  sound.quiet(false);
  q.begin();
}
function award(index, medal, seconds) {
  const m = (store.medals[index] ??= { medal: 0, best: 0 });
  m.medal = Math.max(m.medal, medal);
  if (seconds && (!m.best || seconds < m.best)) m.best = seconds;
}
function soloOver(q) {
  const g = q.game, done = g.points(0) >= g.stage.parts * 1000, t = g.tick / 60, had = store.medals[q.stage]?.medal || 0, best = store.medals[q.stage]?.best || 0;
  const medal = done ? (q.plan?.ghosts.filter((x) => t <= x.seconds + 0.02).reduce((a, x) => Math.max(a, x.medal), 0) ?? 0) : 0;
  if (done) award(q.stage, medal, t);
  save();
  if (medal > had) sound.ui('medal');
  screens.show('result', { mode: 'stage', won: done, players: summary(q), seconds: t, best, medal, newMedal: medal > had, stage: g.stage, ghosts: q.plan?.ghosts, next: E.STAGES[q.stage + 1] || null, line: remark(q, done) });
}

async function race({ index, join = false }) {
  const brains = data.evolution?.brains || [], colors = ['#8b8796', '#7e9f5b', '#5b7fc7', '#b8406a', '#f2c250', '#c4694a'];
  screens.hide();
  const q = await change(async () => {
    const plan = data.medals?.stages.find((s) => s.stage === index + 1), seed = plan?.seed ?? 12345, all = await Promise.all(brains.slice(-6).map((b) => E.loadBrain(b.brain)));
    const lead = join ? null : all.at(-1), others = join ? all : all.slice(0, -1), name = (b) => (b.round < 2 ? 'untrained' : `round ${b.round.toLocaleString('en')}`);
    return new Run({ mode: 'race', me: join ? 0 : -1, solo: true, stage: index, seed, keepSeed: true, players: [join ? (g) => human(g) : new E.BrainPlayer(lead)], looks: [join ? you() : { ...YOU, label: name(lead) }], names: [join ? 'You' : 'The AI today'],
      ghosts: others.map((b, i) => ({ match: new E.Match(index, [new E.BrainPlayer(b)], seed), look: { color: colors[i], coat: 'cream', label: name(b) } })) }).open();
  });
  if (!q) return;
  q.finished = () => screens.show('result', { mode: 'race', won: q.game.points(0) >= q.game.stage.parts * 1000, players: summary(q), seconds: q.game.tick / 60, stage: q.game.stage, next: null, line: join ? 'You raced a whole school career.' : 'Same desk, same seeds, only more practice.' });
  q.joinable = !join;
  sound.quiet(false);
  q.begin();
  if (!join) hud.hint('Any seed you want, too? Press Enter to join the race', ['Enter']);
}

async function replay({ url, json, own = false }) {
  json = json || (await getJson(url));
  if (!(json?.buttons || json?.exact) || json.game !== 'Hamster Heist') return hud.stamp('Not a replay', { tone: 'bad' });
  screens.hide();
  const old = json.rules !== E.rulesId(), who = (p) => (p.kind === 'name' ? p.name : p.kind === 'bot' ? `Bot: ${p.name}` : p.round < 2 ? 'Untrained AI' : `AI, round ${p.round.toLocaleString('en')}`);
  const q = await change(async () => {
    const m = E.replayMatch(json);
    while (!m.game.done) m.tick();                                 // once quickly, for the graph
    const log = m.log, ticks = m.game.tick, same = m.game.hash === json.hash;
    m.restart(json.seed);
    const r = await new Run({ mode: 'replay', me: -1, stage: json.stage - 1, match: m, looks: [YOU, lookOf({ coat: 'slate' })].slice(0, json.players.length), names: json.players.map(who), tape: json }).open();
    return Object.assign(r, { log, ticks, same, marks: marksOf(json) });
  });
  if (!q) return;
  const seek = async (tick) => {
    q.show.dispose();
    q.match.restart(json.seed);
    while (q.game.tick < Math.min(tick, q.ticks - 1) && !q.game.done) q.match.tick();
    q.show = await Show.create(stage, q.match, q.looks, [], fx);
    Object.assign(q, { state: 'play', acc: 0, told: true, follow: undefined, sum: [0, 0] });
    stage.rig.mode = q.camera();
  };
  const views = ['desk', 'chase', 'chase2', 'orbit'];
  let view = 0;
  const camera = () => { view = (view + 1) % (q.game.stage.players > 1 ? 4 : 2); q.view = views[view] === 'chase2' ? 'chase' : views[view]; q.follow = views[view] === 'chase2' ? 1 : undefined; q.solo = views[view].startsWith('chase'); stage.rig.mode = q.view; };
  q.controls = { seek, speed: (x) => (q.speed = x), pause: () => (q.paused = !q.paused), camera, exit: () => showTheatre(), save: own && (() => download(json)) };
  sound.quiet(false);
  q.begin(false);
  q.told = true;                                                   // stays on the last picture
  hud.replay({ ticks: q.ticks, log: q.log, marks: q.marks, players: q.names, on: q.controls });
  if (old || !q.same) hud.hint('This one was recorded with other rules, so it may take a wrong turn.');
}
function download(json) {
  const a = document.createElement('a'), when = new Date().toISOString().slice(0, 16).replace(/[T:]/g, '-');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(json)], { type: 'application/json' }));
  a.download = `hamster-heist-${json.players.map((p) => p.name).join('-vs-').toLowerCase().replace(/[^a-z0-9-]+/g, '-')}-${when}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
// Moments worth jumping to, found by playing the replay once
function marksOf(json) {
  const m = E.replayMatch(json), out = [];
  while (!m.game.done) for (const e of m.tick()) if (['RAM', 'CAT_HIT', 'NUT_HOME', 'PART_DONE', 'RAID', 'FALL'].includes(e.type) && !(out.at(-1)?.kind === e.type && m.game.tick - out.at(-1).tick < 90)) out.push({ tick: m.game.tick, kind: e.type, who: e.who });
  m.free();
  return out;
}

async function showTheatre() {
  if (run?.mode !== 'title') await showTitle();
  const runs = (await getJson('/runs/')) || [], lists = [];
  for (const r of runs.slice(0, 6)) {
    const replays = ((await getJson(`/runs/${r.name}/replays/`)) || []).map((q) => ({ ...q, file: `/runs/${r.name}/replays/${q.file}` }));
    if (replays.length) lists.push({ name: r.name, replays });
  }
  screens.show('theatre', { shipped: data.replays || [], runs: lists });
}

const summary = (q) => q.game.balls.map((b, i) => ({ name: q.names[i], points: q.game.points(i), stored: [0, 1, 2].map((k) => b.stored(k)), totals: q.game.totals(i) }));

// One sentence about how it went
function remark(q, won) {
  const g = q.game, me = g.totals(0), two = g.stage.players > 1, foe = two ? g.totals(1) : null, gap = two ? g.points(0) - g.points(1) : 0;
  if (!two) {
    if (won) return pick(['Not a crumb left behind.', 'The pantry is happy. So are your cheeks.', 'Neat paws!']);
    return me.falls > 2 ? 'The floor is lovely, but there are no seeds down there.' : pick(['The sun was quicker this time.', 'So close. The seeds are still warm.', 'Night is short when you are small.']);
  }
  if (won === null) return 'Nobody blinked. Not even the cat.';
  if (won) {
    if (q.rival?.rung === data.rivals.length) return 'The last one. The desk is yours now.';
    if (me.raided > 8) return 'What is theirs was never really theirs.';
    if (gap < 150) return 'By a whisker!';
    if (foe.catHits > 1) return 'The cat would like a share of the credit.';
    return pick([`${q.names[1]} is asking for a rematch.`, 'A pantry to be proud of.', 'Sleep well. You earned it.']);
  }
  if (gap > -150 && g.points(0) > 300) return 'By a whisker. One more seed next time!';
  if (me.catHits > 1) return 'The cat sends its regards.';
  if (foe.raided > 8) return 'Leading is lovely, but an open nest is an invitation.';
  if (me.falls > 2) return 'Edges: beautiful, but slippery.';
  if (g.balls[0].stored(2) === 0 && g.stage.need[2]) return 'The walnuts count as much as all the seeds together.';
  return pick(['It practised a hundred thousand nights. You did fine.', 'Watch its paws, then beat them.', 'Every hamster drops a seed sometimes.']);
}

// ----------------------------------------------------------------------------------------------------------------- wiring
const acts = {
  duel, stage: solo, race, replay,
  screen: ({ name }) => openScreen(name),
  back: () => showMenu(),
  ready: () => { screens.hide(); run?.begin(); },
  settings: () => { sound.volume(store.settings); stage.resize(); if (run && run.mode !== 'title') stage.rig.mode = run.camera(); },
  fullscreen,
  resume: () => { screens.hide(); run.paused = false; sound.quiet(false); },
  restart: async () => { const q = run; screens.hide(); if (await q.again()) { sound.quiet(false); q.begin(); } },
  again: async () => { const q = run; if (q.mode === 'replay') return q.controls.seek(0); screens.hide(); if (await q.again()) q.begin(); },
  next: () => { if (run.mode === 'duel' && !run.fromStages) duel({ rung: suggested().rung, stage: run.stage }); else if (run.stage < DESK) solo({ index: run.stage + 1 }); else showTitle(); },
  leave: () => (run?.fromStages || run?.mode === 'stage' ? showTitle().then(() => openScreen('stages')) : showTitle()),
  watch: () => {                                                   // the match just played, as a replay
    replay({ own: true, json: run.match.record(run.names.map((name) => ({ kind: 'name', name }))) });
  },
};
const NEEDS_RUN = new Set(['resume', 'restart', 'again', 'next', 'watch']);
const act = (name, d = {}) => { if (run || !NEEDS_RUN.has(name)) return acts[name]?.(d); };   // between two games there is none for a moment

function openScreen(name) {
  if (name === 'theatre') return showTheatre();
  if (name === 'lab') return void (location.href = 'lab.html');
  const d = { wardrobe: { rivals: data.rivals }, rivals: { rivals: data.rivals, rung: suggested().rung }, stages: { stages: E.STAGES, medals: store.medals, ghosts: data.medals }, race: { stages: E.STAGES.slice(0, 6), brains: data.evolution?.brains || [] }, pause: { mode: run?.mode } }[name] || {};
  screens.show(name, d);
}
function showMenu() {
  if (run?.paused) return openScreen('pause');
  if (run?.mode === 'title') return screens.show('title', { rival: suggested(), wins: Object.values(store.ladder.beaten).reduce((a, b) => a + b, 0) });
  showTitle();
}
function pause() {
  if (!run || run.paused || run.mode === 'title' || run.state === 'over' || screens.open) return;
  if (run.mode === 'replay') { run.paused = true; return; }
  run.paused = true;
  sound.quiet(true);
  openScreen('pause');
}

// Full screen. Esc normally leaves it; where the browser lets us, Esc keeps pausing the game and has to be held down to leave.
async function fullscreen() {
  try {
    if (document.fullscreenElement) return void (await document.exitFullscreen());
    await document.documentElement.requestFullscreen();
    await navigator.keyboard?.lock?.(['Escape']);
  } catch { /* not allowed here */ }
}

function key(code) {
  sound.unlock();
  if (code === 'KeyF') return fullscreen(), true;
  if (screens.open) {
    if (code === 'KeyR' && screens.open === 'result') return act('again'), true;
    if (code === 'Escape' && screens.open === 'pause') return act('resume'), true;
    return screens.key(code);
  }
  if (!run) return false;
  if (run.mode === 'replay') {
    const c = run.controls, t = run.game.tick;
    if (code === 'Escape') return c.exit(), true;
    if (code === 'Space') return c.pause(), true;
    if (code === 'KeyC') return c.camera(), true;
    if (code === 'ArrowLeft') return c.seek(Math.max(0, t - 300)), true;
    if (code === 'ArrowRight') return c.seek(t + 300), true;
    return false;
  }
  if (code === 'Escape' || code === 'KeyP') return pause(), true;
  if (code === 'KeyC') { store.settings.camera = store.settings.camera === 'desk' ? 'chase' : 'desk'; save(); if (run.state !== 'over') stage.rig.mode = run.camera(); return true; }
  if (code === 'KeyR' && run.mode !== 'title') return act('restart'), true;
  if (code === 'Enter' && run.joinable) return race({ index: run.stage, join: true }), true;
  return false;
}

let last = 0;
function frame(now) {
  requestAnimationFrame(frame);
  const ms = now - last, dt = Math.min(0.1, ms / 1000);
  last = now;
  input.poll();
  if (!run) return;
  run.frame(dt);
  stage.render(run.paused ? 0 : dt);
  if (ms < 200) stage.watchSpeed(ms);
}

// The browser prepares each kind of paper, stamp and shadow when it first draws it, and that takes a moment. A dress rehearsal behind
// the cover (which is why the cover lets a trace of light through) spares the match these little stops.
async function rehearse() {
  const race = [1, 2, 3].map((medal) => ({ medal, seconds: 40 - medal * 10 })), s = { points: [1000, 700], stored: [[20, 2, 1], [5, 5, 0]], cheeks: [[3, 1], [2, 0]], seconds: 9, night: 0.8, overtime: true, open: [true, true] };
  hud.begin({ stage: E.STAGES[DESK], players: [{ name: 'You', you: true }, { name: 'Captain Fold' }] });
  hud.update(s, 0);
  hud.goal(race);
  await calm(500);
  hud.update({ ...s, points: [900, 800], stored: [[18, 2, 2], [6, 5, 1]] }, 0);
  ['good', 'bad', 'gold'].forEach((tone, side) => hud.stamp('Rehearsal', { tone, side }));
  ['good', 'info', 'bad'].forEach((tone, i) => hud.pop(300 + i * 200, 300, '+6', tone));
  hud.hint('Rehearsal', ['Space']);
  hud.count(3);
  await calm(400);
  hud.stamp('Rehearsal', { tone: 'info' });
  hud.count(0);
  hud.hint(null);
  await calm(950);                                                // until "Go!" has flown past
  hud.clear();
}
// Waits until the pictures come smoothly again, at least `ms`, at most four seconds.
const calm = (ms) => new Promise((done) => {
  let good = 0, last = performance.now();
  const t0 = last, look = (now) => { good = now - last < 45 ? good + 1 : 0; last = now; (good > 5 && now - t0 > ms) || now - t0 > 4000 ? done() : requestAnimationFrame(look); };
  requestAnimationFrame(look);
});

async function start() {
  if (!document.createElement('canvas').getContext('webgl2')) throw new Error('This browser has no WebGL 2, which the game needs. A current Chrome, Edge, Firefox or Safari will do.');
  await Promise.all([E.loadEngine(), document.fonts.load("800 20px Baloo"), document.fonts.load("20px Hand")]);
  stage = new Stage3D($('view'), store.settings);
  sound = new Sound();
  sound.volume(store.settings);
  hud = new Hud($('ui').appendChild(document.createElement('div')));
  screens = new Screens($('ui').appendChild(document.createElement('div')), { store, save, sound, act });
  input = new Input($('view'));
  input.on = { key, menu: () => !!screens.open || run?.mode === 'title' || run?.mode === 'replay', blur: pause };
  fx = new Fx(stage);
  addEventListener('pointerdown', () => sound.unlock());
  addEventListener('dragover', (e) => e.preventDefault());
  addEventListener('drop', async (e) => { e.preventDefault(); const f = e.dataTransfer.files[0]; if (f) try { replay({ json: JSON.parse(await f.text()) }); } catch { hud.stamp('Not a replay', { tone: 'bad' }); } });
  let drag = null;
  $('view').addEventListener('pointerdown', (e) => (drag = [e.clientX, e.clientY]));
  addEventListener('pointerup', () => (drag = null));
  addEventListener('pointermove', (e) => { if (!drag || stage.rig.mode !== 'orbit') return; const r = stage.rig; r.turn += (e.clientX - drag[0]) * 0.005; r.tilt = Math.min(1.4, Math.max(0.15, (r.tilt ?? 0.75) + (e.clientY - drag[1]) * 0.004)); drag = [e.clientX, e.clientY]; });
  addEventListener('wheel', (e) => { if (stage.rig.mode === 'orbit') stage.rig.zoom = Math.min(40, Math.max(5, (stage.rig.zoom ?? 26) * Math.exp(e.deltaY * 0.001))); }, { passive: true });

  const [ladder, medals, evolution, replays] = await Promise.all([getJson('ai/ladder.json'), getJson('ai/medals.json'), getJson('ai/evolution.json'), getJson('replays/index.json'), loadActors()]);
  const good = ladder?.rivals?.length && ladder.rules === E.rulesId();
  data = { rivals: good ? ladder.rivals : STAND_INS, medals, evolution: good ? evolution : null, replays };
  const q = new URLSearchParams(location.search);
  await rehearse();
  requestAnimationFrame(frame);
  if (q.get('replay')) await replay({ url: q.get('replay') });
  else if (q.get('duel')) await duel({ rung: +q.get('duel'), stage: +(q.get('stage') || DESK + 1) - 1 });
  else if (q.get('race')) await race({ index: +q.get('race') - 1 });
  else if (q.get('stage')) await solo({ index: +q.get('stage') - 1 });
  else await showTitle();
  setTimeout(() => run?.mode === 'title' && stage.prepare('tin'), 1500);   // the other arena, while nobody plays
  window.game = { E, stage, get run() { return run; }, screens, hud, sound, store, data, act, input };   // for tests and the curious
  window.ready = true;
}
start().catch((e) => {
  console.error(e);
  $('cover').innerHTML = '';
  $('cover').append(Object.assign(document.createElement('p'), { textContent: e.message || String(e) }));
  $('cover').classList.remove('gone');
});
