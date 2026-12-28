// The game engine (web/engine.wasm, built from engine/*.c) and the AI's brains. Everything here works in the engine's own
// coordinates: x to the right, y away from the viewer, z up. 1 unit = one ball.

export const TICK = 1 / 60, STEP = 5;                    // the AI decides every 5 ticks
export const SEED = 0, BERRY = 1, NUT = 2;
export const IN = { MOVE: 256, JUMP: 512, DASH: 1024 };
export const EV = ['NONE', 'JUMP', 'LAND', 'BOING', 'REV', 'DASH', 'GRAB', 'STORE', 'PART_DONE', 'FULL', 'BUMP', 'RAM', 'CLASH', 'SPILL', 'OPEN', 'RAID', 'FALL',
  'RESPAWN', 'WALL', 'NUT_HIT', 'NUT_HOME', 'NUT_FALL', 'NUT_NEW', 'CAT_AIM', 'CAT_LOCK', 'CAT_SLAM', 'CAT_HIT', 'OVERTIME', 'END'];
export const CAT = { REST: 0, AIMING: 1, LOCKED: 2, AIM: 72, LOCK: 66, R: 1.8 };
export const DASH = { REV: 15, GO: 15, SKID: 8, COOLDOWN: 180 };
export const PHASE = { PLAY: 0, OVERTIME: 1, DONE: 2 };
export const CHEEKS = 8, NUT_R = 0.7, BALL_R = 0.5;
export const BOTS = ['idle', 'rookie', 'forager', 'bully', 'raider'];

// Names and one-line descriptions of the stages, in order. The numbers come from the engine itself.
export const STAGES = [
  { key: 'roll', map: 'board', title: 'First steps', idea: 'Roll. Touch eight seeds.' },
  { key: 'edges', map: 'coasters', title: 'Coaster hop', idea: 'Jump, dash, and mind the gaps.' },
  { key: 'stash', map: 'tray', title: 'Snack run', idea: 'Stuff your cheeks, then roll home.' },
  { key: 'climb', map: 'shelf', title: 'Berry climb', idea: 'Berries grow in high places.' },
  { key: 'nutball', map: 'nutball', title: 'Nutball', idea: 'Too big to carry. Push it home.' },
  { key: 'cat', map: 'sill', title: 'Cat nap', idea: 'It strikes where you are heading.' },
  { key: 'rival', map: 'tin', title: 'Cookie tin', idea: 'A rival. Ram, raid, run.' },
  { key: 'desk', map: 'desk', title: 'The desk', idea: 'Twenty seeds, five berries, two walnuts.' },
];
const TOTALS = ['seeds', 'berries', 'storedSeeds', 'storedBerries', 'storedNuts', 'spilled', 'stolen', 'raided', 'falls', 'knockoffs', 'rams', 'rammed', 'catHits', 'nutHits', 'jumps', 'dashes', 'bestHaul'];

let e, u8, i16, i32, f32, L;

export async function loadEngine(url = 'engine.wasm') {
  const bytes = await (await fetch(url)).arrayBuffer();
  e = (await WebAssembly.instantiate(bytes, {})).instance.exports;
  e.init();
  e.seed_dice((Math.random() * 2 ** 32) >>> 0);
  u8 = new Uint8Array(e.memory.buffer);
  i16 = new Int16Array(e.memory.buffer);
  i32 = new Int32Array(e.memory.buffer);
  f32 = new Float32Array(e.memory.buffer);
  const q = i32.subarray(e.layout() >> 2, (e.layout() >> 2) + 25);
  L = { tick: q[0], end: q[1], phase: q[2], winner: q[3], ball: q[4], ballSize: q[5], item: q[6], itemSize: q[7], items: q[8], nut: q[9], catPhase: q[10], catT: q[11], catTarget: q[12], cat: q[13],
    totals: q[14], totalsSize: q[15], ev: q[16], evSize: q[17], evN: q[18], players: q[19], onGround: q[20], faceX: q[21], jumpLock: q[22], nutLive: q[23], itemKind: q[24] };
  STAGES.forEach((s, i) => {
    const f = (k) => e.stage_info(i, k);
    Object.assign(s, { index: i, mapIndex: f(0), players: f(1), touch: !!(f(2) & 1), cat: !!(f(2) & 4), raid: !!(f(2) & 8), seconds: f(3), need: [f(4), f(5), f(6)], lying: [f(7), f(8), f(9)] });
    s.parts = s.need.filter((n) => n > 0).length;
  });
  return e;
}
export const rulesId = () => BigInt(e.rules()).toString(16).padStart(12, '0');

// Height of the scenery at a point, -1000 over the void.
export const heightAt = (mapIndex, x, y) => e.height(mapIndex, x, y);

const LETTERS = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz+-*/=_';
export function buttons(letter) {
  const k = Math.max(0, LETTERS.indexOf(letter)), d = k % 17;
  return (d ? IN.MOVE | ((d - 1) * 16) : 0) | (Math.floor(k / 17) & 1 ? IN.JUMP : 0) | (k >= 34 ? IN.DASH : 0);
}
export function letter(input) {
  return LETTERS[(input & IN.MOVE ? Math.round((input & 255) / 16) % 16 + 1 : 0) + (input & IN.JUMP ? 17 : 0) + (input & IN.DASH ? 34 : 0)];
}
// Steering angle (radians, counter-clockwise from +x) to buttons.
export const steer = (angle) => IN.MOVE | (Math.round((angle / (2 * Math.PI)) * 256) & 255);

const free = [0, 1, 2, 3, 4, 5, 6, 7];

// One running game. State is read straight from the engine's memory.
export class Game {
  constructor(stage, seed) {
    this.k = free.shift();
    if (this.k === undefined) throw new Error('too many games at once');
    this.restart(stage, seed);
  }
  restart(stage, seed = Math.floor(Math.random() * 2 ** 47)) {
    this.stage = STAGES[stage];
    this.seed = seed;
    e.begin(this.k, stage, seed);
    this.at = e.game(this.k);
    this.balls = Array.from({ length: this.stage.players }, (_, i) => new Ball(this.at + L.ball + i * L.ballSize));
    this.nut = new Nut(this.at + L.nut);
    this.items = Array.from({ length: L.items }, (_, i) => new Item(this.at + L.item + i * L.itemSize));
  }
  free() {
    if (this.k !== undefined) free.push(this.k);
    this.k = undefined;
  }
  step(in0, in1 = 0) { e.tick(this.k, in0, in1); }
  get tick() { return i32[(this.at + L.tick) >> 2]; }
  get endTick() { return i32[(this.at + L.end) >> 2]; }
  get phase() { return i16[(this.at + L.phase) >> 1]; }
  get winner() { return i16[(this.at + L.winner) >> 1]; }
  get done() { return this.phase === PHASE.DONE; }
  get secondsLeft() { return Math.max(0, (this.endTick - this.tick) / 60); }
  get night() { return Math.min(1, this.tick / (this.stage.seconds * 60)); }  // 0 at first, 1 at sunrise
  points(i) { return e.points(this.k, i); }
  needs(i, kind) { return !!e.needs_more(this.k, i, kind); }
  get hash() { return ((BigInt(e.hash_hi(this.k) >>> 0) << 32n) | BigInt(e.hash_lo(this.k) >>> 0)).toString(16).padStart(16, '0'); }
  get cat() {
    const a = this.at, p = (a + L.cat) >> 2;
    return { phase: i16[(a + L.catPhase) >> 1], t: i16[(a + L.catT) >> 1], target: i16[(a + L.catTarget) >> 1], x: f32[p], y: f32[p + 1], z: f32[p + 2] };
  }
  events() {
    const out = [], n = i32[(this.at + L.evN) >> 2];
    for (let k = 0; k < n; k++) {
      const a = this.at + L.ev + k * L.evSize, p = (a + 8) >> 2;
      out.push({ type: EV[i16[a >> 1]], who: i16[(a >> 1) + 1], n: i16[(a >> 1) + 2], x: f32[p], y: f32[p + 1], z: f32[p + 2] });
    }
    return out;
  }
  totals(i) {
    const a = (this.at + L.totals + i * L.totalsSize) >> 2;
    return Object.fromEntries(TOTALS.map((n, k) => [n, i32[a + k]]));
  }
}

class Ball {
  constructor(a) { this.a = a; this.f = a >> 2; this.s = a >> 1; this.g = (a + L.onGround) >> 1; this.j = (a + L.jumpLock) >> 1; }
  get x() { return f32[this.f]; } get y() { return f32[this.f + 1]; } get z() { return f32[this.f + 2]; }
  get vx() { return f32[this.f + 3]; } get vy() { return f32[this.f + 4]; } get vz() { return f32[this.f + 5]; }
  get speed() { return Math.hypot(this.vx, this.vy); }
  get grounded() { return i16[this.g] > 0; }
  get face() { return Math.atan2(f32[((this.a + L.faceX) >> 2) + 1], f32[(this.a + L.faceX) >> 2]); }
  get stun() { return i16[this.j + 1]; }
  get respawn() { return i16[this.j + 2]; }
  get dash() { return i16[this.j + 3]; }
  get cooldown() { return i16[this.j + 4]; }
  cheeks(kind) { return i16[this.j + 5 + kind]; }
  get load() { return i16[this.j + 5] + 2 * i16[this.j + 6]; }
  stored(kind) { return i16[this.j + 7 + kind]; }
  get inNest() { return i16[this.j + 10]; }                    // 1 own, 2 the rival's
  get open() { return i16[this.j + 13] > 0; }
  get revving() { return this.dash > DASH.GO + DASH.SKID; }
  get dashing() { return this.dash > DASH.SKID && this.dash <= DASH.GO + DASH.SKID; }
}
class Nut {
  constructor(a) { this.f = a >> 2; this.s = (a + L.nutLive) >> 1; }
  get x() { return f32[this.f]; } get y() { return f32[this.f + 1]; } get z() { return f32[this.f + 2]; }
  get vx() { return f32[this.f + 3]; } get vy() { return f32[this.f + 4]; } get vz() { return f32[this.f + 5]; }
  get live() { return i16[this.s] > 0; } get back() { return i16[this.s + 1]; } get grounded() { return i16[this.s + 3] > 0; }
}
class Item {
  constructor(a) { this.f = a >> 2; this.s = (a + L.itemKind) >> 1; }
  get x() { return f32[this.f]; } get y() { return f32[this.f + 1]; } get z() { return f32[this.f + 2]; }
  get fromX() { return f32[this.f + 3]; } get fromY() { return f32[this.f + 4]; } get fromZ() { return f32[this.f + 5]; }
  get kind() { return i16[this.s] - 1; }                       // -1 = nothing here
  get wake() { return i16[this.s + 1]; }
  get perch() { return i16[this.s + 2]; }
}

// ---------------------------------------------------------------------------------------------------------------- brains
const cache = new Map();
export async function loadBrain(url) {
  if (cache.has(url)) return cache.get(url);
  const buf = url instanceof ArrayBuffer ? url : await (await fetch(url)).arrayBuffer();
  const d = new DataView(buf), magic = String.fromCharCode(...new Uint8Array(buf, 0, 8));
  if (magic !== 'HHBRAIN1') throw new Error('not a brain file');
  // magic 8, obs, hidden1, hidden2, logits, stage (int32), elo (float), round, decisions, rules (int64)
  const b = { hidden: [d.getInt32(12, true), d.getInt32(16, true)], obs: d.getInt32(8, true), stage: d.getInt32(24, true) + 1, elo: d.getFloat32(28, true), round: Number(d.getBigInt64(32, true)),
    decisions: Number(d.getBigInt64(40, true)), rules: d.getBigUint64(48, true).toString(16).padStart(12, '0'), params: new Float32Array(buf, 56) };
  if (b.obs !== e.obs_size()) throw new Error('this brain was trained for another version of the game');
  if (typeof url === 'string') cache.set(url, b);
  return b;
}

const seats = [null, null, null, null];                        // brains living in the engine
function seat(brain) {
  let k = seats.indexOf(brain);
  if (k >= 0) return k;
  k = seats.indexOf(null);
  if (k < 0) k = (seat.next = ((seat.next ?? -1) + 1) % 4);     // more than four at once: take turns
  const at = e.brain_params(k, ...brain.hidden) >> 2;
  if (!at) throw new Error('brain too big');
  f32.set(brain.params.subarray(0, e.brain_size(k)), at);
  seats[k] = brain;
  return k;
}

// Players. next(game, i, step) is asked at the start of every step (5 ticks) and returns the buttons to hold during it.
// Like in training, what the AI decides now takes effect one step later.
export class BrainPlayer {
  constructor(brain, { heat = 1, slow = 0 } = {}) { this.brain = brain; this.heat = heat; this.slow = slow; this.queue = []; }
  reset() { this.queue = Array(this.slow).fill(0); this.pending = 0; }
  next(game, i) {
    const now = this.pending;
    this.queue.push(e.think(game.k, i, seat(this.brain), this.heat) >>> 0);
    this.pending = this.queue.shift();
    return now;
  }
}
export class BotPlayer {
  constructor(kind) { this.kind = typeof kind === 'string' ? BOTS.indexOf(kind) : kind; }
  reset(game, i) { e.bot_begin(game.k, i, this.kind, (game.seed % 2 ** 31) + i); this.pending = 0; }
  next(game, i) {
    const now = this.pending;
    this.pending = e.bot_think(game.k, i) >>> 0;
    return now;
  }
}
export class TapePlayer {                                       // plays back recorded buttons
  constructor(tape) { this.tape = tape; }
  reset() {}
  next(game, i, step) { return buttons(this.tape[step] ?? '0'); }
}
export const lookAround = (game) => e.look(game.k);             // once after every step, before the players choose

// ---------------------------------------------------------------------------------------------------------------- matches
// A game with its players. A player is one of the classes above, or a function called every tick (people).
export class Match {
  constructor(stage, players, seed) {
    this.game = new Game(stage, seed);
    this.players = players;
    this.begin();
  }
  begin() {
    this.held = [0, 0];
    this.raw = this.players.map(() => new Uint16Array(60 * 300));  // the buttons of every tick, exactly (people do not think in steps)
    this.log = [];                                              // [points0, points1] once per second, for graphs
    this.players.forEach((p, i) => p.reset?.(this.game, i));
  }
  restart(seed) {
    this.game.restart(this.game.stage.index, seed);
    this.begin();
  }
  tick() {
    const g = this.game, t = g.tick;
    if (g.done) return [];
    if (t % STEP === 0) {
      if (t > 0) lookAround(g);
      const step = t / STEP;
      this.players.forEach((p, i) => { if (typeof p !== 'function') this.held[i] = p.next(g, i, step); });
    }
    this.players.forEach((p, i) => { if (typeof p === 'function') this.held[i] = p(g, i); });
    this.raw.forEach((r, i) => (r[t] = this.held[i]));
    g.step(this.held[0], this.held[1]);
    if (t % 60 === 0) this.log.push([g.points(0), g.stage.players > 1 ? g.points(1) : 0]);
    return g.events();
  }
  // The match so far as a replay. Like the trainer's files, but with the exact buttons of every tick ("exact") instead of one letter per step.
  record(players) {
    const g = this.game, two = g.stage.players > 1, n = g.tick, pack = (r) => btoa(String.fromCharCode(...new Uint8Array(r.buffer, 0, n * 2)));
    return { game: 'Hamster Heist', format: 1, rules: rulesId(), stage: g.stage.index + 1, name: g.stage.key, seed: g.seed, players, hash: g.hash,
      result: { winner: g.winner, seconds: n / 60, points: two ? [g.points(0), g.points(1)] : [g.points(0)] }, exact: this.raw.map(pack) };
  }
  free() { this.game.free(); }
}

// Replay files of the trainer (docs/REPLAYS.md), or matches recorded here
export function replayMatch(json) {
  if (json.game !== 'Hamster Heist') throw new Error('not a Hamster Heist replay');
  const unpack = (s) => { const a = Uint8Array.from(atob(s), (c) => c.charCodeAt(0)), t = new Uint16Array(a.buffer); return (g) => t[g.tick] || 0; };
  return new Match(json.stage - 1, json.exact ? json.exact.map(unpack) : json.buttons.map((b) => new TapePlayer(b)), json.seed);
}
