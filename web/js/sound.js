// All sound and music, synthesised in code: no audio files. The brief is docs/STYLE.md section 7: only things that could be lying
// on the desk may make a noise. So every sound starts as a push, a rub or a pluck on a model of a real material.
//
//   Workshop   arithmetic that strikes, rubs and plucks things and records them as short clips
//   Clips      one recipe per sound, each with the loudness it is levelled to: that table is the mix
//   Music      the instruments and the score, written out note by note
//   Sound      the mixing desk: voices, loops, sequencer. The game only uses this class (docs/CLIENT.md)

const RATE = 48000, TAU = 2 * Math.PI;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
const amp = (dB) => 10 ** (dB / 20);
const hz = (note) => 440 * 2 ** ((note - 69) / 12);               // MIDI note number to frequency
const dice = (a) => () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32; };
// The shape of every struck thing: up in about `rise` seconds, 60 dB down after t60 seconds.
const fade = (s, t60, rise = .001) => (1 - Math.exp(-s / rise)) * 10 ** (-3 * s / t60);

// ------------------------------------------------------------------------------------------------------------- 1. Workshop
class Take {
  constructor(seconds, seed, stereo) {
    this.n = Math.ceil(seconds * RATE);
    this.L = new Float32Array(this.n);
    this.R = stereo ? new Float32Array(this.n) : null;
    this.force = new Float32Array(this.n);
    this.rnd = dice(seed);
    this.clear();
    this.pan(0);
  }
  clear() { this.first = this.n; this.last = 0; this.used = false; }
  any(a, b) { return a + (b - a) * this.rnd(); }
  pan(p) { const a = (p + 1) * Math.PI / 4; this.l = this.R ? Math.cos(a) * Math.SQRT2 : 1; this.r = Math.sin(a) * Math.SQRT2; return this; }

  // A push that lasts `ms`: short for hard things (glass 0.2: bright), long for soft ones (a paw 15: dull).
  push(at, strength = 1, ms = .5) {
    if (this.used) { this.force.fill(0, this.first, this.last); this.clear(); }
    const from = Math.max(0, Math.round(at * RATE)), n = Math.max(2, Math.round(ms * RATE / 1000)), end = Math.min(this.n, from + n);
    for (let i = from; i < end; i++) this.force[i] += strength * (1 - Math.cos(TAU * (i - from + .5) / n)) / n;
    this.first = Math.min(this.first, from);
    this.last = Math.max(this.last, end);
    return this;
  }
  // Many tiny pushes, `rate(s)` per second: rubbing, rattling, rolling, sticking and slipping.
  grains(at, seconds, rate, strength, ms) {
    for (let s = 0; s < seconds;) {
      const r = rate(s);
      s += -Math.log(1 - this.rnd()) / r;
      if (s < seconds) this.push(at + s, strength(s) * (.25 + 1.5 * this.rnd() ** 3) * (this.rnd() < .5 ? -1 : 1), ms * this.any(.6, 1.6));
    }
    return this;
  }
  // The pushes make a body ring. modes: [Hz, seconds until silent, level]. Several bodies can share the same pushes.
  // `loose`: nothing made of wood or shell sounds the same twice, depending on where it is hit.
  body(modes, level = 1, loose = 0) {
    const { force, L, R, l, r } = this;
    for (let [f, t60, a] of modes) {
      if (loose) { f *= 1 + loose * this.any(-1, 1); a *= this.any(.75, 1.25); }
      if (f > 19000) continue;
      const w = TAU * f / RATE, d = Math.exp(-6.908 / (t60 * RATE)), p = 2 * d * Math.cos(w), q = d * d, g = level * a * Math.sin(w), end = Math.min(this.n, Math.round(this.last + 1.6 * t60 * RATE));
      for (let i = this.first, y1 = 0, y2 = 0; i < end; i++) {
        const y = p * y1 - q * y2 + g * force[i];
        y2 = y1; y1 = y;
        L[i] += l * y;
        if (R) R[i] += r * y;
      }
    }
    this.used = true;
    return this;
  }
  // The pushes themselves, for loops that get their colour later, and a single tiny echo.
  raw() { for (let i = this.first; i < this.last; i++) this.L[i] += this.force[i]; this.used = true; return this; }
  tap(at, level) { this.L[Math.round(at * RATE)] += level; }
  // Air, paper, fur: noise through a filter (low, band, high). f may be a function of the time in seconds, level is one.
  hiss(at, seconds, kind, f, q, level) {
    const { L, R, l, r } = this, from = Math.round(at * RATE), end = Math.min(this.n, from + Math.round(seconds * RATE)), k = 1 / q, moving = typeof f === 'function';
    let a = 0, b = 0, a1, a2, a3, even;
    for (let i = from; i < end; i++) {
      const s = (i - from) / RATE;
      if ((i - from) % 32 === 0 && (moving || i === from)) {
        const hz = Math.min(moving ? f(s) : f, 18000), g = Math.tan(Math.PI * hz / RATE);
        a1 = 1 / (1 + g * (g + k)); a2 = g * a1; a3 = g * a2;
        even = 1.73 * Math.sqrt(kind === 'high' ? 1 : Math.max(1, RATE / (Math.PI * hz * (kind === 'band' ? k : 1.4))));   // as loud whatever the filter lets through
      }
      const v0 = this.rnd() * 2 - 1, v3 = v0 - b, v1 = a1 * a + a2 * v3, v2 = b + a2 * a + a3 * v3;
      a = 2 * v1 - a; b = 2 * v2 - b;
      const y = level(s) * even * (kind === 'low' ? v2 : kind === 'band' ? v1 * k : v0 - k * v1 - v2);
      L[i] += l * y;
      if (R) R[i] += r * y;
    }
    return this;
  }
  // Something whose pitch moves while it sounds: air in a bottle, rubber, a big soft thump.
  tone(at, seconds, f, level) {
    const { L, R, l, r } = this, from = Math.round(at * RATE), end = Math.min(this.n, from + Math.round(seconds * RATE));
    for (let i = from, x = 0; i < end; i++) {
      const s = (i - from) / RATE, y = level(s) * Math.sin(x);
      x += TAU * f(s) / RATE;
      L[i] += l * y;
      if (R) R[i] += r * y;
    }
    return this;
  }
  // Bends the end of a loop back over its start, so that nobody hears the seam.
  wrap(seconds) {
    const n = Math.round(seconds * RATE);
    for (const x of this.R ? [this.L, this.R] : [this.L]) for (let i = n; i < this.n; i++) x[i % n] += x[i];
    this.L = this.L.slice(0, n);
    if (this.R) this.R = this.R.slice(0, n);
    return this;
  }
  // Levels the take and turns it into a buffer. Without `loop` the silent end is cut off and the last bit faded.
  done(loud, loop) {
    let ch = this.R ? [this.L, this.R] : [this.L];
    for (const x of ch) { let u = 0, y = 0; for (let i = 0; i < x.length; i++) { y = x[i] - u + .9975 * y; u = x[i]; x[i] = y; } }   // nothing below 20 Hz
    // To the right loudness, with rounded peaks: the ear does not miss them and nothing gets near the ceiling.
    for (let k = 0; k < 2; k++) {
      const g = amp(loud - loudness(ch));
      for (const x of ch) for (let i = 0; i < x.length; i++) { const y = x[i] * g, a = Math.abs(y); x[i] = a < .4 ? y : Math.sign(y) * (.4 + .3 * Math.tanh((a - .4) / .3)); }
    }
    if (!loop) {
      let end = 0;
      for (const x of ch) for (let i = x.length - 1; i > end; i--) if (Math.abs(x[i]) > 1.5e-4) end = i;
      const n = Math.min(this.n, end + 480), out = Math.min(960, n >> 1);
      ch = ch.map((x) => { x = x.slice(0, n); for (let i = 0; i < out; i++) x[n - 1 - i] *= .5 - .5 * Math.cos(Math.PI * i / out); return x; });
    }
    const b = new AudioBuffer({ numberOfChannels: ch.length, length: ch[0].length, sampleRate: RATE });
    ch.forEach((x, c) => b.copyToChannel(x, c));
    return b;
  }
}
// How loud the loudest tenth of a second is to human ears (K-weighting of ITU-R BS.1770), in dB below full scale.
export function loudness(channels) {
  const hop = RATE / 100, sum = new Float64Array(Math.ceil(channels[0].length / hop) + 10);
  for (const x of channels) {
    for (let i = 0, a1 = 0, a2 = 0, b1 = 0, b2 = 0; i < x.length; i++) {
      const u = 1.53512486 * x[i] + a1, w = u + b1;
      a1 = -2.69169619 * x[i] + 1.69065929 * u + a2; a2 = 1.19839281 * x[i] - .73248077 * u;
      b1 = -2 * u + 1.99004745 * w + b2; b2 = u - .99007225 * w;
      sum[Math.floor(i / hop)] += w * w;
    }
  }
  let best = 1e-12, run = 0;
  sum.forEach((e, i) => { run += e - (i > 9 ? sum[i - 10] : 0); best = Math.max(best, run); });
  return -.691 + 10 * Math.log10(best / (10 * hop));
}

// ---------------------------------------------------------------------------------------------------------------- 2. Clips
// What the things on the desk are made of: [Hz, seconds until silent, level] for each way they can ring.
const DESK = [[93, .16, .4], [139, .15, .6], [196, .13, .8], [262, .11, .9], [348, .09, .85], [461, .075, .72], [602, .06, .56], [769, .046, .44], [1010, .036, .32], [1340, .027, .22], [1790, .019, .15], [2450, .013, .09]];
const CASE = [[178, .08, .5], [271, .07, .5], [408, .05, .4], [642, .035, .22]];                                   // a small wooden box
const CARD = [[236, .035, 1], [415, .03, .8], [735, .022, .5], [1310, .014, .3]];                                  // a matchbox
const GLASS = (f, t = .3) => [[f, t, 1], [f * 1.29, t * .9, .35], [f * 1.53, t * .8, .75], [f * 1.96, t * .7, .3], [f * 2.28, t * .6, .5], [f * 2.74, t * .5, .28], [f * 3.35, t * .4, .35], [f * 4.3, t * .3, .22], [f * 5.7, t * .2, .13]];   // a blown glass ball
const JAR = (f, t = .16) => [[f, t, 1], [f * 2.32, t * .6, .5], [f * 4.25, t * .3, .25]];
const BLOCK = (f, t = .07) => [[f, t, 1], [f * 2.62, t * .5, .45], [f * 4.9, t * .28, .2]];                        // pencils, tiles, rulers
const SHELL = (f) => [[f, .014, 1], [f * 1.83, .009, .7], [f * 2.9, .006, .4]];                                    // a sunflower seed
const NUT = (f) => [[f * .6, .05, .55], [f, .07, 1], [f * 1.87, .042, .6], [f * 3.1, .026, .3], [f * 4.6, .015, .15]];
const BELL = (f, t) => [[f, t, 1], [f * 1.006, t * .8, .5], [f * 2.41, t * .5, .6], [f * 3.9, t * .3, .4], [f * 5.6, t * .18, .25]];   // a little tin bell
const TINE = (f, t = 1.1 * (440 / f) ** .5) => [[f, t, 1], [f * 1.0012, t * .8, .3], [f * 2.004, t * .3, .05], [f * 5.42, t * .13, .18], [f * 13.3, .025, .06]];       // kalimba
const COMB = (f, t = 1.9 * (880 / f) ** .5) => [[f, t, 1], [f * 1.0008, t * .85, .35], [f * 2.002, t * .3, .03], [f * 6.27, t * .14, .16], [f * 17.5, .03, .05]];     // music box

const thumb = (t, at, note, level = 1, t60) => t.push(at, level, .6).body(TINE(hz(note), t60)).body(CASE, .18);
const pin = (t, at, note, level = 1, t60) => t.push(at, level, .3).body(COMB(hz(note), t60));
// A cork leaves a bottle: the air inside jumps up to its note.
function pop(t, at, f, level = 1) {
  t.tone(at, .16, (s) => f * (1 - .35 * Math.exp(-s / .007)), (s) => level * fade(s, .1, .0008));
  t.tone(at, .05, (s) => f * 2.4 * (1 - .3 * Math.exp(-s / .004)), (s) => .3 * level * fade(s, .035, .0005));
  t.hiss(at, .015, 'band', 2400, .7, (s) => .25 * level * fade(s, .01, .0003));
}
// A sunflower seed drops on something and hops a few times.
function seed(t, at, level, floor, on) {
  const f = t.any(2300, 3500);
  for (let gap = t.any(.06, .11), k = 0; k < 4 && level > .03; k++, at += gap, gap *= .55, level *= .45) t.push(at, level * t.any(.8, 1.2), .12).body(SHELL(f * t.any(.95, 1.05))).body(floor, on);
}

// Everything that goes "ping" uses these notes. They fit every chord of the music (D dorian / F major).
const SCALE = [69, 72, 74, 77, 79, 81, 84, 86, 89, 91, 93, 96, 98, 101];   // A4 C5 D5 F5 G5 A5 C6 D6 F6 G6 A6 C7 D7 F7
const HARD = [2.2, 1.1, .5];                                                // how long a soft, a middling and a hard knock last (ms)

// name: [kinds, takes of each, seconds, loudness, recipe(take, kind), stereo]
const CLIPS = {
  JUMP: [1, 4, .22, -27, (t) => {
    t.push(0, 1, 1.1).body(DESK, .35, .02).push(0, .4, .3).body(GLASS(t.any(1480, 1620), .07), .16);
    [[1, 1], [2, .3]].forEach(([k, a]) => t.tone(0, .17, (s) => k * (250 + 240 * (1 - Math.exp(-s / .04))), (s) => .13 * a * fade(s, .13, .01)));  // hup!
    t.hiss(0, .1, 'band', 950, .8, (s) => .06 * fade(s, .07, .006));
  }],
  LAND: [3, 4, .4, -22, (t, k) => {
    t.push(0, 1, HARD[k]).body(DESK, 1, .025).push(0, 1, HARD[k] * .35).body(GLASS(t.any(1340, 1480), .13), [.05, .1, .17][k], .004);
    t.push(t.any(.014, .02), .5, 5).body(DESK, .8, .02);                    // and then the hamster inside
  }],
  WALL: [3, 4, .35, -23, (t, k) => {
    t.push(0, 1, HARD[k] * .6).body([[286, .07, 1], [430, .06, .5], [612, .05, .8], [860, .04, .4], [1130, .034, .45], [1900, .02, .25], [2700, .012, .12]], 1, .05);
    t.push(0, 1, HARD[k] * .25).body(GLASS(t.any(1500, 1660), .15), [.1, .17, .25][k], .004);
  }],
  BUMP: [3, 4, .4, -23, (t, k) => {
    t.push(0, 1, HARD[k] * .22).body(GLASS(t.any(1240, 1300), .17), 1, .004).body(GLASS(t.any(1570, 1660), .13), .7, .004).push(0, .7, 2).body(DESK, .8, .02);
  }],
  RAM: [1, 4, .9, -14, (t) => {
    t.push(0, 1, .3).push(.004, .4, .2).body([[322, .17, .8], [471, .15, 1], [560, .14, .5], [708, .13, .9], [1022, .1, .7]], 1, .02).body(GLASS(t.any(1120, 1160), .36), .5, .003).body(GLASS(t.any(1390, 1440), .32), .4, .003);
    t.push(0, 1.6, 2.6).body(DESK, 1.1, .02);
    t.push(t.any(.075, .09), .12, .3).push(t.any(.13, .15), .05, .3).body(GLASS(1140, .2), .8);
    t.hiss(0, .006, 'high', 4500, .7, (s) => .15 * fade(s, .005, .0002));
  }],
  CLASH: [1, 3, 1.2, -15, (t) => {
    t.pan(-.35).push(0, 1, .16).body(GLASS(hz(91) * t.any(.998, 1.002), .6)).body(BLOCK(690, .06), .8, .02);
    t.pan(.35).push(.042, .75, .16).body(GLASS(hz(96) * t.any(.998, 1.002), .55)).body(BLOCK(830, .05), .6, .02);
    t.pan(0).push(0, 1.2, 2).body(DESK, .8, .02);
  }, true],
  SPILL: [3, 3, 1.3, -19, (t, k) => {
    t.pan(0).grains(0, .24, () => [45, 80, 120][k], (s) => .5 * (1 - s / .24), .12).body(SHELL(2700)).body(SHELL(3600), .7).body(JAR(1900, .04), .15);   // out of the cheeks
    for (let i = 0; i < [3, 6, 11][k]; i++) seed(t.pan(t.any(-.85, .85)), t.any(.36, .56), t.any(.6, 1), DESK, .22);                               // they land half a second later
  }, true],
  BOING: [1, 3, .8, -20, (t) => {
    const f = hz(62), bend = (s) => f * (1 + .5 * (1 - Math.exp(-s / .045)) + .1 * Math.exp(-s / .2) * Math.sin(TAU * 12.5 * s));
    [[1, 1, .55], [2, .4, .42], [3, .2, .32], [5.4, .12, .08]].forEach(([k, a, d]) => t.tone(0, .8, (s) => k * bend(s), (s) => a * fade(s, d, .003)));
    t.push(0, 1.4, 6).body(DESK, .8, .02);
    t.hiss(0, .08, 'low', 900, .7, (s) => .1 * fade(s, .06, .004));
  }],
  REV: [1, 4, .34, -25, (t) => {                                             // wool pulled tight: it sticks, slips, sticks, faster and higher
    for (let s = .004; s < .27; s += 1 / ((24 + 260 * s) * t.any(.93, 1.07))) {
      const up = 1 + 2.2 * s;
      t.push(s, (.35 + 2.4 * s) * t.any(.75, 1.2), .45).body([[455 * up, .02, .7], [980 * up, .016, 1], [1720 * up, .011, .7], [2900 * up, .007, .35]], 1, .03);
    }
    t.hiss(0, .3, 'band', (s) => 900 + 4200 * s, 1.1, (s) => .05 * smooth(0, .22, s) * (1 - smooth(.25, .3, s)));
  }],
  DASH: [1, 4, .6, -20, (t) => {
    t.hiss(0, .3, 'band', (s) => 420 + 520 * Math.exp(-s / .04), .9, (s) => .42 * fade(s, .19, .005));                                            // pff!
    t.hiss(0, .16, 'band', 2300, .7, (s) => .13 * fade(s, .11, .003));
    t.push(0, 1, 2.5).body(DESK, .6, .02);
    t.grains(.005, .5, (s) => 1000 - 1300 * s, (s) => .3 * fade(s, .7, .03), .2).body(DESK, .5, .02).body(GLASS(1500, .03), .5);                      // and off it rolls
  }],
  GRAB: [8, 2, .5, -20, (t, k) => {
    pop(t, 0, hz(SCALE[k]));
    thumb(t, .004, SCALE[k] + 12, .3, .4);
  }],
  BERRY: [8, 2, .55, -19.5, (t, k) => {                                      // two places in the cheeks: two pops, rounder and wetter
    pop(t, 0, hz(SCALE[k]) / 2, .8);
    pop(t, .075, hz(SCALE[k + 1]) / 2);
    t.tone(.072, .05, (s) => 700 + 14000 * s, (s) => .16 * fade(s, .05, .004));
    thumb(t, .078, SCALE[k + 1] + 12, .25, .4);
  }],
  STORE: [10, 3, .4, -21, (t, k) => {                                        // kind: how full the jar is
    const f = hz(SCALE[k + 4]);
    t.push(0, 1, .2).body(JAR(f, .24), .5).body(SHELL(t.any(2600, 3300)), .9);
    let at = t.any(.018, .03);
    for (let i = 0, a = .55; i < 4; i++, a *= .62, at += t.any(.012, .034)) t.push(at, a, .16).body(SHELL(t.any(2500, 4200)), 1).body(JAR(f * t.any(1.4, 2.1), .07), .18);
    t.hiss(0, .07, 'band', 1600 + 380 * k, 1.2, (s) => .05 * fade(s, .05, .004));
  }],
  JAM: [10, 2, .4, -21, (t, k) => {                                          // a berry plops into the same jar
    const f = hz(SCALE[k + 4]) / 2;
    t.push(0, 1, .8).body(JAR(f, .18), .9);
    t.tone(.004, .12, (s) => f * .75 * (1 + .5 * Math.exp(-s / .02)), (s) => .5 * fade(s, .09, .003));
  }],
  PART: [1, 1, 1.9, -18, (t) => {
    t.push(0, .7, .2).body(JAR(2100, .12), .5);
    [81, 84, 86, 89, 93].forEach((n, i) => pin(t, .02 + i * .078, n, i === 4 ? 1 : .7));
    thumb(t, .332, 77, .7); thumb(t, .332, 69, .5);
  }],
  FULL: [1, 1, 2.8, -15, (t) => {
    [77, 81, 84, 86, 89, 93, 96, 101].forEach((n, i) => pin(t.pan(-.4 + i * .11), i * .062, n, .55 + .05 * i));
    [65, 69, 72, 77].forEach((n, i) => thumb(t.pan(.3 - i * .2), .5 + i * .018, n, .9));
    [89, 93, 96].forEach((n, i) => pin(t.pan(i * .4 - .4), .5 + i * .02, n, .7));
    t.pan(0).push(.5, 1, 3).body(DESK, .6);
  }, true],
  OPEN: [2, 2, .6, -20, (t, k) => {                                          // a matchbox drawer: 0 slides shut, 1 slides open
    const way = (s) => (k ? 1300 + 9000 * s : 2700 - 8000 * s), force = (s) => smooth(0, .04, s) * (1 - smooth(.14, .17, s));
    t.grains(0, .17, (s) => 900 + 3000 * s, (s) => .35 * force(s), .2).body(CARD, .45, .03).body(SHELL(2300), .8);
    t.hiss(0, .17, 'band', way, .9, (s) => .14 * force(s) * (.75 + .25 * Math.sin(s * 420)));
    t.push(.18, 1.6, .7).body(CARD, 1.2, .03);
  }],
  CHANCE: [2, 1, .9, -20, (t, k) => (k ? [74, 81] : [72, 69]).forEach((n, i) => thumb(t, i * .11, n, .8 + .2 * i))],     // 0: your own nest is open, 1: theirs
  RAID: [8, 2, .6, -19, (t, k) => {
    const n = SCALE[k];
    pop(t, .11, hz(n), .8);
    [[0, 0], [.055, 2], [.11, 0]].forEach(([at, up]) => thumb(t, at, n + 12 + up, .55, .3));                                               // nya-nya
    t.grains(0, .1, () => 300, () => .2, .2).body(SHELL(2900), .7);
  }],
  FALL: [1, 2, 1.6, -18, (t) => {
    [86, 84, 81, 79, 77, 74, 72, 69, 67, 65].forEach((n, i) => t.push(i * .062 - i * i * .0014, .95 * .87 ** i, .5 + .3 * i).body(TINE(hz(n), .35)).body(CASE, .1));
    t.push(.86, 1.2, 9).body(DESK, .9).hiss(.86, .2, 'low', 420, .7, (s) => .14 * fade(s, .16, .008));                                     // onto the rug, far below
  }],
  RESPAWN: [1, 3, .6, -21, (t) => {
    t.hiss(0, .1, 'band', (s) => 500 + 5000 * s, .8, (s) => .12 * smooth(0, .05, s) * (1 - smooth(.06, .1, s)));
    pop(t, .085, hz(74)); thumb(t, .09, 81, .35, .5); thumb(t, .16, 86, .3, .5);
  }],
  NUT_HIT: [3, 4, .35, -20, (t, k) => {
    const f = t.any(840, 900);
    t.push(0, 1, HARD[k] * .7).body(NUT(f), 1, .02).body([[318, .06, .8], [402, .05, .5]], 1, .03).body(DESK, .15, .02);
    t.push(t.any(.013, .021), .22, .3).push(t.any(.034, .046), .1, .3).body(NUT(f * 1.5), 1, .03);                                         // the kernel inside
  }],
  NUT_HOME: [1, 1, 1.8, -16, (t) => {
    [[0, 1.2, .9], [.1, .6, .9], [.17, .35, 1], [.215, .2, 1]].forEach(([at, a, ms]) => t.push(at, a, ms).body(NUT(790), 1, .02).body(CARD, .9, .03));
    t.push(0, 1.5, 3).body(DESK, .9);
    [[.25, 62, .8], [.25, 69, .8], [.262, 74, .8], [.39, 77, 1], [.39, 72, .7]].forEach(([at, n, a]) => thumb(t, at, n, a));
    pin(t, .39, 89, .5); pin(t, .4, 93, .4);
  }],
  NUT_FALL: [2, 2, 1.1, -22, (t, k) => {                                     // 0: over the edge, 1: this pantry has one already
    if (k) { t.push(0, 1, 1.1).push(.15, .8, 1.3).body(NUT(640)).body(CARD, .8); return; }
    [0, .13, .235, .32].forEach((at, i) => t.push(at, .75 ** i, .7 + .8 * i).body(NUT(860 - 60 * i), 1));
    t.push(.78, .7, 9).body(DESK, .9);
  }],
  NUT_NEW: [1, 2, 1.1, -22, (t) => {                                         // it falls from three balls high: lands after 0.49 s, hops once
    t.hiss(0, .45, 'band', (s) => 1500 - 1500 * s, .9, (s) => .012 * smooth(0, .3, s) * (1 - smooth(.4, .45, s)));
    const f = t.any(820, 880);
    t.push(.49, 1, .8).push(.735, .3, 1.2).body(NUT(f)).push(.49, 1.2, 2.5).body(DESK, .6);
    t.push(.507, .25, .3).push(.75, .08, .3).body(NUT(f * 1.5));
  }],
  CAT_AIM: [1, 2, 1, -25, (t) => purr(t, 0, .8, 27, (s) => smooth(0, .35, s) * (1 - smooth(.5, .8, s)))],
  CAT_LOCK: [1, 2, .3, -33, (t) => t.hiss(0, .2, 'band', (s) => 700 + 2500 * s, .8, (s) => smooth(0, .12, s) * (1 - smooth(.13, .18, s)))],
  CAT_SLAM: [1, 3, 1.6, -13, (t) => {
    t.pan(0).tone(0, .6, (s) => 52 + 78 * Math.exp(-s / .05), (s) => .9 * fade(s, .4, .004));
    t.push(0, 3, 9).push(0, 1.6, 3).body(DESK, 1);
    t.hiss(0, .3, 'low', (s) => 380 + 900 * Math.exp(-s / .03), .7, (s) => .5 * fade(s, .17, .005));
    for (let i = 0; i < 22; i++) {                                           // the pencils in the mug
      const at = .035 + .75 * t.rnd() ** 1.7;
      t.pan(t.any(-.8, .8)).push(at, .36 * Math.exp(-at / .27) * t.any(.4, 1.2), .3).body(BLOCK(t.any(850, 2300), .055));
    }
    t.pan(.5).push(.06, .1, .2).push(.19, .06, .2).body(BELL(1870, .16), .6);
  }, true],
  CAT_HIT: [1, 3, .7, -17, (t) => {
    t.push(0, 1.6, 4).body(DESK, .9).push(.004, .8, .5).body(GLASS(t.any(1050, 1120), .3), .4);
    const f = t.any(760, 820);                                               // a squeaky toy
    [[1, 1], [2, .5], [3, .35], [4, .12]].forEach(([k, a]) => t.tone(.035, .2, (s) => k * f * (1 + .55 * Math.sin(Math.PI * clamp(s / .17)) + .02 * Math.sin(TAU * 61 * s)), (s) => .2 * a * smooth(0, .03, s) * (1 - smooth(.09, .19, s))));
  }],
  OVERTIME: [1, 1, 2, -16, (t) => {
    for (let i = 0, at = 0; i < 9; i++, at += .052 - .0025 * i) t.push(at, .5 + .06 * i, .35).body(BLOCK(1050 + 70 * i, .03)).body(CASE, .4);  // the clock is wound up once more
    [.47, .72].forEach((at) => t.push(at, 1, .25).body(BELL(hz(93), .9), .7).body(BELL(hz(98), .8), .5));
    t.push(.47, 1, 3).push(.72, 1, 3).body(DESK, .7);
  }],
  END: [1, 1, 1.7, -17, (t) => {                                             // the alarm clock: sunrise!
    for (let i = 0; i < 15; i++) t.push(i / 24 + t.any(0, .003), .75 + .25 * (i % 2), .25).body(BELL(hz(i % 2 ? 93 : 98), .5), .7).body(CASE, .25);
    t.push(.64, 1.3, 2).body(DESK, .8);
  }],

  hover: [1, 4, .08, -39, (t) => t.hiss(0, .05, 'band', t.any(2600, 3400), .8, (s) => fade(s, .035, .003))],
  press: [1, 4, .16, -26, (t) => t.push(0, 1, .7).body(BLOCK(t.any(500, 540), .055), 1, .01).push(.018, .35, .5).body(BLOCK(770, .03), 1, .02)],
  back: [1, 3, .22, -27, (t) => { paper(t, 0, .12, 2600, 1500, .3); t.push(.07, .9, 1).body(BLOCK(390, .06)); }],
  open: [1, 3, .36, -28, (t) => { paper(t, 0, .24, 1500, 3600, .5); t.push(.23, .4, 1.6).body(CARD, .6); }],
  close: [1, 3, .32, -28, (t) => { paper(t, 0, .2, 3200, 1400, .5); t.push(.17, .7, 2).body(CARD, .8); }],
  tick: [2, 3, .08, -30, (t, k) => { t.push(0, 1, .2).body(BLOCK(k ? 1480 : 1900, .028)); t.hiss(0, .03, 'band', 4200, .9, (s) => .06 * fade(s, .025, .002)); }],
  count: [1, 2, .4, -22, (t) => { t.push(0, 1, .6).body(BLOCK(hz(74), .13)).body(CASE, .5); t.push(0, 1, 3).body(DESK, .6); }],
  go: [1, 1, 1.5, -18, (t) => {
    [62, 69, 74, 77, 81].forEach((n, i) => thumb(t, i * .013, n, .8));
    t.push(0, 1, .5).body(BLOCK(hz(86), .1), .6).push(0, 1.4, 3).body(DESK, .8);
    pin(t, .07, 93, .5);
  }],
  stamp: [1, 3, .45, -20, (t) => {
    t.push(0, 2, 1.8).body(DESK, 1, .02).push(0, .8, .8).body(CARD, .7, .03);
    t.hiss(.002, .05, 'band', 1700, .8, (s) => .25 * fade(s, .035, .002));
    t.hiss(.12, .05, 'band', 2600, 1, (s) => .05 * smooth(0, .03, s) * (1 - smooth(.03, .05, s)));                                          // the rubber lets go of the paper
  }],
  medal: [1, 1, 2, -19, (t) => {
    [0, .11, .19, .25, .295, .33, .355].forEach((at, i) => t.push(at, .8 ** i, .2).body(BELL(2480, .3 - .03 * i), .35).body(BLOCK(900, .03), .3));  // a brass coin comes to rest
    [77, 81, 84, 89].forEach((n, i) => pin(t, .3 + i * .1, n, .75));
  }],
};
// A sheet of paper slides over the desk: rustling grains whose colour moves from a to b.
function paper(t, at, seconds, a, b, crackle) {
  const env = (s) => smooth(0, seconds * .3, s) * (1 - smooth(seconds * .6, seconds, s));
  t.hiss(at, seconds, 'band', (s) => a + (b - a) * s / seconds, .7, (s) => .16 * env(s) * (.7 + .3 * Math.sin(s * 190)));
  t.grains(at, seconds, () => 260, (s) => crackle * env(s), .14).body([[a, .006, 1], [b, .005, 1], [5200, .003, .5]], .8);
}
// Cat's breath: throat pulses, about 26 a second.
function purr(t, at, seconds, rate, level) {
  for (let s = 0; s < seconds; s += 1 / (rate * t.any(.97, 1.03))) if (level(s) > .01) t.push(at + s, level(s) * t.any(.8, 1.15), 3).push(at + s + .014, .5 * level(s) * t.any(.7, 1.2), 2);
  t.body([[92, .035, .5], [186, .032, .8], [331, .028, 1], [540, .02, .9], [880, .013, .7], [1420, .008, .35]]);
  t.hiss(at, seconds, 'band', 420, .8, (s) => .012 * level(s));
}

// Sounds that go on: loops without a seam, coloured and paced while they play.
const TURN = 8 * Math.PI / 9;                                               // eight turns of a ball at 9 units/s
const LOOPS = {
  // Glass on something: a stream of tiny bumps. The bands of SURFACES make it wood, paper or tin.
  grain: [3.1, -20, (t, T) => {
    const w = (k, p) => Math.sin(TAU * k * p / T);
    t.grains(0, T, () => 1300, (s) => 1 + .35 * w(7, s) + .3 * w(19, s + .1) + .25 * w(41, s + .3), .16).raw();
  }],
  // What comes round with every turn: the seam of the ball and four paws running inside.
  turn: [TURN, -20, (t, T) => {
    for (let k = 0; k < 16; k++) t.push(k * T / 16 + t.any(0, .004), (k % 2 ? .5 : .8) * t.any(.8, 1.1), .5);
    t.body([[640, .03, .6], [1150, .022, .7], [2100, .015, .4], [3400, .01, .2]]);
    for (let k = 0; k < 48; k++) t.push((k + .35 * (k % 2)) * T / 48 + t.any(.002, .012), t.any(.4, .9), 2.4);
    t.body([[520, .025, .5], [830, .02, .4], [1290, .012, .25]]);
  }],
  wool: [1.7, -20, (t, T) => {
    for (let s = 0; s < T; s += 1 / t.any(34, 40)) t.push(s, t.any(.6, 1.1), .5);
    t.body([[430, .02, .8], [905, .016, 1], [1610, .011, .7], [2700, .007, .35]]);
    t.hiss(0, T, 'band', 1500, .9, () => .02);
  }],
  purr: [2.5, -20, (t) => { purr(t, 0, 1.3, 26.5, (s) => smooth(0, .25, s) * (1 - smooth(.95, 1.3, s))); purr(t, 1.33, 1.1, 23.5, (s) => .7 * smooth(0, .25, s) * (1 - smooth(.8, 1.1, s))); }],
};
// Three resonances [Hz, Q, level] per surface, then: overall level, how much of the turning is heard, highest pitch.
const SURFACES = {
  wood: [[290, 1.1, 1], [740, 1.4, .7], [2700, 1.6, .3], 1, 1, 1],
  paper: [[430, .8, .4], [1700, .8, .6], [4800, .8, .6], .8, .5, 1.4],
  cloth: [[190, .8, 1], [520, .9, .4], [1300, .8, .06], .6, .25, .35],
  felt: [[160, .8, 1], [400, .9, .4], [900, .8, .05], .5, .2, .25],
  tin: [[640, 6, .8], [1730, 9, 1], [3900, 10, .7], 1, 1.1, 1.5],
  cork: [[330, 1, 1], [880, 1.1, .5], [2000, 1, .1], .75, .6, .5],
  tray: [[410, 4, 1], [1080, 6, .8], [2900, 7, .4], 1, 1, 1.1],             // enamelled tin, heavier than the lid
};
// A small warm room with a carpet: a few early echoes off the furniture, then a short soft tail.
function room() {
  const n = Math.round(.55 * RATE), b = new AudioBuffer({ numberOfChannels: 2, length: n, sampleRate: RATE });
  for (let c = 0; c < 2; c++) {
    const t = new Take(.55, 90 + c), x = t.L;
    t.hiss(.006, .54, 'low', (s) => 5200 * Math.exp(-s / .16) + 700, .6, (s) => .2 * fade(s, .46, .012));
    for (let i = 0; i < 9; i++) t.tap(t.any(.004, .032), t.any(.25, .8));
    let e = 0, u = 0, y = 0;
    for (let i = 0; i < n; i++) { y = x[i] - u + .985 * y; u = x[i]; x[i] = y * (1 - smooth(.8, 1, i / n)); e += x[i] * x[i]; }
    b.copyToChannel(x.map((v) => v / Math.sqrt(e)), c);
  }
  return b;
}

// ---------------------------------------------------------------------------------------------------------------- 3. Music
// Instruments: [longest note, recipe(take, Hz, firm)]. Every third semitone is recorded, soft and firm.
const STRING = (f, t, spot, n) => Array.from({ length: n }, (_, i) => [f * (i + 1) * Math.sqrt(1 + 1.2e-4 * (i + 1) ** 2), t / (1 + .2 * i), Math.sin(Math.PI * (i + 1) * spot) / (i + 1) ** 1.1]);
const INSTRUMENTS = {
  box: [2.6, (t, f, firm) => t.push(0, 1, firm ? .22 : .42).body(COMB(f)).body(CASE, .1).hiss(0, .008, 'high', 5200, .7, (s) => .02 * fade(s, .006, .0004))],
  kalimba: [1.7, (t, f, firm) => t.push(0, 1, firm ? .55 : 1.1).body(TINE(f)).body(CASE, .2).hiss(0, .03, 'low', 1800, .7, (s) => .03 * fade(s, .02, .001))],
  pluck: [1.1, (t, f, firm) => t.push(0, 1, firm ? .3 : .55).body(STRING(f, .8 * (220 / f) ** .35, .21, 14)).push(0, 1, 1.5).body([[205, .06, .35], [395, .05, .3], [610, .035, .2]]).hiss(0, .02, 'band', 1900, .8, (s) => .03 * fade(s, .014, .001))],
  bass: [1.3, (t, f, firm) => t.push(0, 1, firm ? .7 : 1.3).body(STRING(f, .95, .17, 12)).push(0, 1, 5).body([[118, .09, .5], [215, .07, .4], [340, .05, .25]]).hiss(0, .03, 'low', 900, .7, (s) => .05 * fade(s, .02, .001))],
};
// Percussion found on the desk: felt mallet, paper, matchbox, pencil (tick and tock), ruler, heartbeat on the table top.
const DRUMS = {
  k: [.35, 0, (t) => t.tone(0, .3, (s) => 64 + 70 * Math.exp(-s / .022), (s) => fade(s, .2, .002)).push(0, 1.4, 4).body(DESK, .5).hiss(0, .05, 'low', 700, .7, (s) => .1 * fade(s, .03, .001))],
  b: [.16, -5, (t) => { paper(t, 0, .1, 3200, 4600, .25); t.hiss(0, .07, 'band', 2300, .8, (s) => .1 * fade(s, .05, .004)); }],
  s: [.1, -10, (t) => t.grains(0, .045, () => 900, (s) => smooth(0, .015, s) * (1 - smooth(.02, .045, s)), .1).body(SHELL(3900)).body(CARD, .3)],
  t: [.12, -9, (t) => t.push(0, 1, .25).body(BLOCK(1660, .04)).body(CASE, .1)],
  u: [.12, -9, (t) => t.push(0, 1, .3).body(BLOCK(1240, .045)).body(CASE, .1)],
  c: [.16, -5, (t) => t.push(0, 1, .5).push(.007, .5, .4).body(BLOCK(980, .05)).body(CARD, .4)],
  h: [.4, -1, (t) => t.push(0, 1, 7).body([[82, .26, 1], [131, .2, .8], [204, .14, .5], [330, .08, .3]])],
};


// The clips are made on first use and kept. Sound.prepare() makes them all, in small portions, while the page is idle.
const bank = new Map();
export function clip(name, kind = 0, take = 0) {
  const key = `${name}/${kind}/${take}`;
  if (!bank.has(key)) {
    const [, , seconds, loud, recipe, stereo] = CLIPS[name], t = new Take(seconds, [...key].reduce((h, c) => (h * 31 + c.charCodeAt(0)) | 0, 7), stereo);
    recipe(t, kind);
    bank.set(key, t.done(loud));
  }
  return bank.get(key);
}

// How to read the score: one word per step (two steps to a beat), "|" between bars.
//   D5 a note   D5! loud   D5? soft   A4,B4 two quick ones in one step   . nothing new, the last note rings on   - a finger on the string
//   1 2 3 the notes of the chord from the bottom   x all of them   r the bass of the chord, R an octave up   other letters: DRUMS
// Lines with fewer bars than the chords start over. A layer is heard from tension from[0] on and at full level at from[1].
const CHORDS = {
  Dm: 'D3 F4 A4 D5', Dm7: 'D3 F4 A4 C5', 'DmM7/C#': 'C#3 F4 A4 C#5', 'Dm7/C': 'C3 F4 A4 C5', 'Dm6/B': 'B2 F4 A4 B4', G7: 'G2 F4 B4 D5', F: 'F3 F4 A4 C5', 'F/A': 'A2 F4 A4 C5', 'C/E': 'E3 E4 G4 C5',
  C: 'C3 E4 G4 C5', C7: 'C3 E4 G4 Bb4', Am7: 'A2 E4 G4 C5', Bb: 'Bb2 F4 Bb4 D5', Bbj: 'Bb2 D4 F4 A4', Em7: 'E3 D4 G4 B4', Em7b5: 'E3 D4 G4 Bb4', A7: 'A2 E4 G4 C#5', Gm7: 'G2 F4 Bb4 D5', Gm: 'G2 G4 Bb4 D5',
  Bbm6: 'Bb2 F4 G4 C#5', 'G/B': 'B2 D4 G4 B4', C7s: 'C3 F4 Bb4 C5', 'F/C': 'C3 F4 A4 C5', D5: 'D3 D4 A4 E5', F6: 'F3 A4 C5 D5', 'Dm/F': 'F3 F4 A4 D5',
};
const SONGS = {
  // The tune of the game as a lullaby: a waltz in F major, 48 bars.
  title: {
    bpm: 84, beats: 3, loop: true, vol: 0,
    layers: {
      bass: { by: 'bass', vol: -6, damp: .12 }, lead: { by: 'box', vol: 0, pan: .12, damp: .3 }, low: { by: 'kalimba', vol: -1, pan: -.15, damp: .25 },
      arp: { by: 'kalimba', vol: -11, pan: .35 }, high: { by: 'box', vol: -14, pan: -.4, up: 24 },
    },
    form: [
      { chords: 'F Bb F C7 F Dm Gm7 C7', bass: 'r . . . . .', arp: '. . 1 2 3 .',
        lead: 'F5 . A5 . C6 . | D6 . . . C6 . | A5 . . . F5 . | G5 . . . . . | F5 . A5 . C6 . | D6 . . . F6 . | D6 . Bb5 . G5 . | C6 . . . . .' },
      { chords: 'F Bb F/A Dm Gm7 F/A C7 F', bass: 'r . . . . .', arp: '. . 1 2 3 .',
        lead: 'F5 . A5 . C6 . | D6 . . . C6 . | A5 . . . C6 . | F5 . . . . . | G5 . A5 . Bb5 . | C6 . . . A5 . | Bb5 . G5 . E5 . | F5 . . . . .' },
      { chords: 'Bb F/A Gm7 F Bb Bbm6 F/C C7', bass: 'r . . . . .', arp: '. 1 2 3 2 1',
        lead: 'D6 . . . F6 . | C6 . . . A5 . | Bb5 . . . D6 . | A5 . . . . . | D6 . . . F6 . | C#6 . . . F6 . | C6 . . . A5 . | G5 . . . . .' },
      { chords: 'F Bb F/A Dm Gm7 F/A C7 F', bass: 'r . . . . .', arp: '. . . . . .', high: '. . 1 . 3 . | . . 1 . 3 . | . . 1 . 3 . | . . 1 2 3 .',
        low: 'F4 . A4 . C5 . | D5 . . . C5 . | A4 . . . C5 . | F4 . . . . . | G4 . A4 . Bb4 . | C5 . . . A4 . | Bb4 . G4 . E4 . | F4 . . . . .' },
      { chords: 'Dm G/B Dm G/B Bb F/A Gm7 C7s', bass: 'r . . . . . | r . . . . . | r . . . . . | r . . . . . | r . . . . . | r . . . . . | r . . . . . | C3 . . . G2 .', arp: '. . 2 . 3 .',
        low: 'D5 . F5 . A5 . | B5 . . . A5 . | F5 . . . D5 . | G5 . . . . . | D5 . F5 . Bb5 . | A5 . . . F5 . | G5 . A5 . Bb5 . | C6 . . . . .', high: '. . . . . . | . . . . . . | . . . . . . | . . 1 2 3 .' },
      { chords: 'F Bb F/A Dm Gm7 F/A C7 F', bass: 'r . . . . .', arp: '. . 1 2 3 .',
        lead: 'F5 . A5 . C6 . | D6 . . . C6 . | A5 . . . C6 . | F5 . . . . . | G5 . A5 . Bb5 . | C6 . . . A5 . | Bb5 . G5 . E5 . | F5 . . . . .',
        low: '. . . . . . | . . . . . . | . . . . . . | . . A4 . D5 . | G4 . . . D5 . | F4 . . . . . | - . . . . . | . . C5 . A4 .' },
    ],
  },
  // Tiptoe: a heist in D dorian, 64 bars. The same tune, on socks.
  match: {
    bpm: 112, beats: 4, swing: .61, push: .07, loop: true, vol: 0,
    layers: {
      bass: { by: 'bass', vol: -1, damp: .025 }, lead: { by: 'box', vol: -1, pan: .15, damp: .1 }, low: { by: 'pluck', vol: 0, pan: -.2, damp: .035 }, comp: { by: 'kalimba', vol: -8, pan: .3, damp: .08 }, ring: { by: 'kalimba', vol: -11, pan: .3, damp: .08, up: 12 },
      feet: { by: DRUMS, vol: -7, from: [-.25, .25] }, line: { by: 'pluck', vol: -7, pan: -.35, damp: .04, from: [.2, .45] }, clock: { by: DRUMS, vol: -12, pan: .25, from: [.4, .65] },
      pulse: { by: DRUMS, vol: -6, from: [.65, .95] }, spark: { by: 'box', vol: -15, pan: -.45, up: 24, from: [.7, 1] },
    },
    form: [
      { chords: 'Dm7 G7 Dm7 G7 Dm7 G7 F;Em7 A7',                                                                                // A: tiptoe
        lead: 'D5 . F5 . A5 . . . | . . B5 A5 G5 . E5 . | F5 . D5 . . . A4 C5 | D5 . . . . . . . | D5 . F5 . A5 . . . | . . B5 C6 D6 . B5 . | A5 . F5 . G5 . E5 . | C#5 . E5 . A4 . . .',
        bass: 'D3 - . . A2 - C3 . | B2 - . . G2 - B2 C#3 | D3 - . . F3 - E3 . | D3 - B2 . G2 - A2 C#3 | D3 - . . A2 - C3 . | B2 - . . G2 - B2 . | F3 - . . E3 - . . | A2 - E3 - A2 - . .',
        comp: '. . x . . . x . | . . x . . 3 x . | . . x . - . . . | . . x . . 3 . 2 | . . x . . . x . | . . x . . 3 x . | . . x . . . x . | . . x . . . . .',
        line: '. . . . . . D4 E4 | F4 - . . . . . . | . . . . A4 - . . | . . G4 - F4 - E4 - | D4 - . . . . D4 E4 | F4 - . . . . . . | . . . . . . . . | . . . . . . A3 C#4',
        feet: 'k . b . k . b . | k . b . k . b k | k . b . k . b . | k . b . k k b . | k . b . k . b . | k . b . k . b k | k . b . k . b . | k . b . k . c c',
        clock: 't s u s t s u s', pulse: 'h . . h . . h .', spark: '1 . 3 . 2 . 3 .' },
      { chords: 'Dm7 G7 Dm7 G7 Dm7 G7 Bbj A7',
        lead: 'D5 . F5 . A5 . G#5 A5 | B5 . . A5 G5 . E5 . | F5 . E5 . D5 . . . | . . A4 B4 C5 . C#5 . | D5 . F5 . A5 . G#5 A5 | D6 . . B5 . . G5 A5 | F5 . A5 . F5 . D5 . | E5 . C#5 . E5 . G5 .',
        bass: 'D3 - . . A2 - C3 . | B2 - . . G2 - B2 C#3 | D3 - . . F3 - E3 . | D3 - B2 . G2 - . . | D3 - . . A2 - C3 . | B2 - . . G2 - B2 . | Bb2 - . . D3 - . . | A2 - . . E3 - C#3 .',
        comp: '. . x . . . . x | . . x . . 3 x . | . . x . - . . . | . . x . - . . . | . . x . . . . x | . . x . . 3 x . | . . x . . . x . | . . x . . . x .',
        line: '- . . . F4 - . . | . . . . . . D4 E4 | F4 - . . A3 - . . | . . . . . . . . | . . . . F4 - . . | . . . . G4 - F4 - | D4 - . . F4 - . . | . . G4 - . . E4 -',
        feet: 'k . b . k . b . | k . b . k . b k | k . b . k . b . | k . b . k k b . | k . b . k . b . | k . b . k . b k | k . b . k . b . | k . b . k k b b',
        clock: 't s u s t s u s', pulse: 'h . . h . . h .', spark: '1 . 3 . 2 . 3 .' },
      { chords: 'F C/E Dm7 Am7 Bbj F/A G7 A7',                                                                               // B: the coast is clear
        lead: 'A5 . . G5 F5 . C5 . | E5 . . F5 G5 . . . | F5 . . E5 D5 . A4 . | C5 . . D5 E5 . . . | D5 . . F5 Bb5 . A5 . | C6 . . A5 F5 . . . | G5 . . A5 B5 . D6 . | C#6 . . A5 . . E5 .',
        bass: 'F3 - . C3 F3 - . . | E3 - . C3 E3 - . . | D3 - . A2 D3 - . . | A2 - . E3 C3 - . . | Bb2 - . F3 D3 - . . | A2 - . F3 C3 - . . | G2 - . D3 B2 - . . | A2 - . E3 C#3 - . A2',
        comp: '1 2 3 2 1 2 3 2',
        line: 'C4 . . . A3 . . . | G3 . . . C4 . . . | A3 . . . F3 . . . | G3 . . . E4 . . . | F4 . . . D4 . . . | F4 . . . C4 . . . | D4 . . . F4 . . . | E4 . . . G4 . . .',
        feet: 'k . b . . k b . | k . b . . . b .', clock: 't s u s t s u s', pulse: 'h . . h . . h .', spark: '. . 3 . . . 3 .' },
      { chords: 'Dm7 G7 Dm7 G7 Dm7 G7 F;Em7 A7',                                                                                // A, the strings lead and the music box answers
        low: 'D4 . F4 . A4 . . . | . . B4 A4 G4 . E4 . | F4 . D4 . . . A3 C4 | D4 . . . . . D4 E4 | F4 . A4 . D5 . . . | . . B4 C5 D5 . B4 . | A4 . F4 . G4 . E4 . | C#4 . E4 . A3 - . .',
        lead: '- . . . . . D6 A5 | . . . . . . . . | . . . . A5 D6 . . | . . B5 . A5 . G5 . | . . . . . . F6 D6 | . . . . . . . . | - . . . . . . . | . . . . E5 . G5 .',
        bass: 'D3 - . . A2 - C3 . | B2 - . . G2 - B2 C#3 | D3 - . . F3 - E3 . | D3 - B2 . G2 - A2 C#3 | D3 - . . A2 - C3 . | B2 - . . G2 - B2 . | F3 - . . E3 - . . | A2 - E3 - A2 - . .',
        ring: '. . x . . . x . | . . x . . 3 x . | . . x . . . . . | . . x . . 3 . 2 | . . x . . . x . | . . x . . 3 x . | . . x . . . x . | . . x . . . . .',
        feet: 'k . b . k . b . | k . b . k . b k | k . b . k . b . | k . b . k k b . | k . b . k . b . | k . b . k . b k | k . b . k . b . | k . b . k . c c',
        clock: 't s u s t s u s', pulse: 'h . . h . . h .', spark: '1 . 3 . 2 . 3 .' },
      { chords: 'Dm DmM7/C# Dm7/C Dm6/B Bbj F/A G7 A7',                                                                      // C: along the wall
        low: '. A4 D5 - . A4 D5 - | . A4 C#5 - . A4 C#5 - | . A4 C5 - . A4 C5 - | . A4 B4 - . A4 B4 D5 | F5 . D5 . A4 . D5 . | C5 . A4 . F4 . A4 C5 | B4 . D5 . F5 . D5 F5 | E5 . C#5 . A4 - . .',
        lead: '. . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . E5 G5',
        bass: 'D3 - . . D3 - . . | C#3 - . . C#3 - . . | C3 - . . C3 - . . | B2 - . . B2 - . A2 | Bb2 - . . D3 - F3 . | A2 - . . C3 - F3 . | G2 - . . B2 - D3 . | A2 - . . C#3 - E3 .',
        comp: 'x . . . . . . .', feet: 'k . . . k . . . | k . . . k . . c', clock: 't . u . t . u .', pulse: 'h . . h . . h .', spark: '. . . . . . . .' },
      { chords: 'Dm DmM7/C# Dm7/C Dm6/B Bbj F/A G7 A7',
        low: '. A4 D5 - . A4 D5 - | . A4 C#5 - . A4 C#5 - | . A4 C5 - . A4 C5 - | . A4 B4 - . A4 B4 - | . A4 D5 - . A4 D5 - | . A4 C5 - . A4 C5 - | . B4 D5 - . B4 D5 - | . A4 C#5 - . A4 C#5 -',
        lead: 'F5 . . . . . . . | E5 . . . . . F5 G5 | A5 . . . G5 . . . | F5 . . . . . A5 B5 | D6 . . C6 A5 . F5 . | C6 . . A5 F5 . . . | B5 . . . D6 . . . | C#6 . . E6 . . A5 .',
        bass: 'D3 - . . D3 - . A2 | C#3 - . . C#3 - . A2 | C3 - . . C3 - . A2 | B2 - . . B2 - . A2 | Bb2 - . . D3 - F3 . | A2 - . . C3 - F3 . | G2 - . . B2 - D3 . | A2 - . . C#3 - E3 .',
        comp: 'x . . . . . . .', feet: 'k . b . k . b .', clock: 't s u s t s u s', pulse: 'h . . h . . h .', spark: '1 . 3 . 2 . 3 .' },
      { chords: 'F C/E Dm7 Am7 Bbj F/A G7 A7',
        lead: 'A5 . . G5 F5 . C5 F5 | E5 . . F5 G5 . C6 . | A5 . . G5 F5 . D5 . | E5 . . D5 C5 . E5 . | D5 . . F5 Bb5 . D6 . | C6 . . A5 F5 . A5 . | B5 . . A5 G5 . B5 D6 | C#6 . . . A5 . . .',
        bass: 'F3 - . C3 F3 - G3 . | E3 - . C3 E3 - G3 . | D3 - . A2 D3 - E3 . | A2 - . E3 C3 - . . | Bb2 - . F3 D3 - . . | A2 - . F3 C3 - . . | G2 - . D3 B2 - . . | A2 - . E3 C#3 - . A2',
        comp: '1 2 3 2 1 2 3 2',
        line: 'C4 . . . A3 . C4 . | G3 . . . E4 . . . | A3 . . . F3 . A3 . | G3 . . . E4 . . . | F4 . . . D4 . F4 . | F4 . . . C4 . . . | D4 . . . F4 . D4 . | E4 . . . G4 . . .',
        feet: 'k . b . k . b . | k . b . . k b .', clock: 't s u s t s u s', pulse: 'h . . h . . h .', spark: '. . 3 . . . 3 .' },
      { chords: 'Gm7 C7 F Bbj Em7b5 A7 Dm7 A7',                                                                              // D: hold your breath, then on
        low: 'Bb4 . . A4 G4 . D4 . | E4 . . . G4 . Bb4 . | A4 . . G4 F4 . C4 . | D4 . . . F4 . A4 . | . - . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . .',
        lead: '- . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . D5 F5 | G5 . . F5 E5 . Bb4 . | C#5 . . . E5 . G5 . | F5 . E5 . D5 . A4 . | C#5 . E5 . G5 . A5 .',
        bass: 'G2 - . . D3 - . . | C3 - . . G2 - . . | F3 - . . C3 - . . | Bb2 - . . F3 - . . | E3 - . . Bb2 - . . | A2 - . . E3 - . . | D3 - C3 - Bb2 - A2 - | A2 - B2 - C#3 - E3 -',
        comp: '. 1 2 3 . 1 2 3', line: '. . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . G4 - E4 - | . . . . G4 - E4 - | F4 - E4 - D4 - C4 - | C#4 - D4 - E4 - G4 -',
        feet: 'k . . . . . . . | k . . . . . . . | k . . . . . . . | k . . . . . . c | k . . . k . . . | k . . . k . . . | k . k . k . k . | k . k . k k b b',
        clock: 't . . . u . . .', pulse: '. . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . . | h . . h . . h .', spark: '. . . . . . . .' },
    ],
  },
  // The same tune at double speed: 20 bars, a little longer than overtime can last.
  overtime: {
    bpm: 144, beats: 4, loop: true, vol: 1,
    layers: {
      bass: { by: 'bass', vol: 0, damp: .02 }, lead: { by: 'box', vol: -1, pan: .15, damp: .08 }, comp: { by: 'kalimba', vol: -8, pan: .3, damp: .06 }, line: { by: 'pluck', vol: -6, pan: -.3, damp: .03 },
      feet: { by: DRUMS, vol: -5 }, clock: { by: DRUMS, vol: -9, pan: .25 }, pulse: { by: DRUMS, vol: -6, from: [0, 1] },
    },
    form: [
      { chords: 'Dm Dm Bb C Dm Dm Bb A7 Gm Dm/F Em7b5 A7 Dm C Bb A7 Dm Em7b5 F A7', bass: 'r! r? r? r! r? r? R! r?', comp: '1 2 3 2 1 2 3 2', clock: 't . u . t . u .', pulse: 'h h h h h h h h',
        feet: 'k . b . k . b . | k . b . k . b . | k . b . k . b . | k . b . k b b b',
        lead: 'D5 F5 A5 . D5 F5 A5 . | B5 . A5 G5 E5 . F5 . | D5 F5 Bb5 . D5 F5 Bb5 . | C6 . G5 . E5 . G5 . | D5 F5 A5 . D5 F5 A5 . | D6 . A5 . F5 . A5 . | Bb5 . A5 . F5 . D5 . | C#5 . E5 . G5 . A5 . | Bb5 . . A5 G5 . D5 . | A5 . . G5 F5 . D5 . | G5 . . F5 E5 . Bb4 . | C#5 . E5 . A5 . . . | D6 . D6 . A5 . F5 . | C6 . C6 . G5 . E5 . | Bb5 . Bb5 . F5 . D5 . | A5 . A5 . E5 . C#5 . | D5 . F5 . A5 . D6 . | E5 . G5 . Bb5 . D6 . | F5 . A5 . C6 . F6 . | E6 . C#6 . A5 . G5 E5',
        line: '. . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . . | . . . . . . . . | D4 - D4 - F4 - F4 - | E4 - E4 - C#4 - A3 - | D4 - . . . . . . | D4 - . . . . . . | D4 - . . . . . . | E4 - E4 - G4 - . . | F4 - F4 - D4 - D4 - | E4 - E4 - C4 - C4 - | D4 - D4 - Bb3 - Bb3 - | C#4 - C#4 - A3 - A3 - | F4 - . F4 . - F4 - | G4 - . G4 . - G4 - | A4 - . A4 . - A4 - | G4 - G4 - E4 - C#4 -' },
    ],
  },
  win: {
    bpm: 118, beats: 4, vol: 2,
    layers: { bass: { by: 'bass', vol: -1, damp: .03 }, lead: { by: 'box', vol: 0, pan: .12, damp: .25 }, comp: { by: 'kalimba', vol: -5, pan: .25 }, line: { by: 'pluck', vol: -5, pan: -.3, damp: .05 }, feet: { by: DRUMS, vol: -4 } },
    form: [{ chords: 'F Bb;C7 F6', bass: 'F3 - . . C3 - . . | Bb2 - . . C3 - . . | F2 . . . C3 - F3 -', comp: 'x . . x . . x . | x . . x . . . . | x . . . . . . .', feet: 'k . b . k . b . | k . b . k k b b | k . . . c . c .',
      lead: 'C5 . F5 . A5 . C6 . | D6 . . C6 D6 . E6 . | F6 . . . . . . .', line: 'A4 - . A4 . - F4 - | F4 - . F4 . - G4 - | A4 . . . C5 - F5 -' }],
  },
  lose: {
    bpm: 92, beats: 4, vol: 2,
    layers: { bass: { by: 'bass', vol: -1, damp: .04 }, lead: { by: 'kalimba', vol: 1, pan: .1, damp: .12 }, comp: { by: 'pluck', vol: -9, pan: -.25, damp: .08 }, high: { by: 'box', vol: -8, pan: .3 } },
    form: [{ chords: 'Dm A7 Dm', bass: 'D3 . C#3 . C3 . B2 . | Bb2 . A2 - . . A2 - | D3 . . . . . D2 .', comp: '. . . . . . . . | . . . . . . . . | x . . . . . . .',
      lead: 'D5 . C#5 . C5 . B4 . | Bb4 . A4 . . . C#4 . | D4 . . . . . . .', high: '. . . . . . . . | . . . . . . . . | . . F5 . A5 . E6 .' }],
  },
  draw: {
    bpm: 104, beats: 4, vol: 2,
    layers: { bass: { by: 'bass', vol: -1, damp: .04 }, lead: { by: 'box', vol: 0, pan: .35, damp: .2 }, low: { by: 'pluck', vol: 0, pan: -.35, damp: .06 }, comp: { by: 'kalimba', vol: -8 } },
    form: [{ chords: 'Dm7 G7 D5', bass: 'D3 - . . A2 - . . | G2 - . . A2 - . . | D3 . . . . . D2 -', comp: '. . x . . . x . | . . x . . . . . | x . . . . . . .',
      lead: 'D5 . A5 . . . . . | B5 . . . A5 . . . | D5 . . . . . D6 .', low: '. . . . D4 . A4 - | . . B4 - . . A4 - | D4 . . . . . D5 .' }],
  },
};
const midi = (w) => ({ C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 })[w[0]] + (w[1] === '#' ? 1 : w[1] === 'b' ? -1 : 0) + 12 * (+w.match(/\d/)[0] + 1);

// Turns the text of a song into notes, sorted by the beat they start in: [[{ layer, t: 0..1 within the beat, note or drum, vel, len: beats or 0 }]]
export function read(name) {
  const song = SONGS[name], beats = [], step = song.beats * 2;
  if (song.score) return song.score;
  for (const [layer, how] of Object.entries(song.layers)) {
    let bar = 0, open = [], over = null;                                     // notes that still ring, and the chord they were taken from
    const end = (at) => { open.forEach((n) => { n.len = at - n.at; }); open = []; };
    for (const part of song.form) {
      const first = bar, text = part[layer]?.split('|').map((b) => b.trim().split(/\s+/));
      if (!text) end(bar * song.beats);
      for (const names of part.chords.split(' ')) {
        const chords = names.split(';').map((c) => CHORDS[c].split(' ').map(midi));                                                  // "F;Em7": half a bar each
        text?.[(bar - first) % text.length].forEach((word, s) => word.split(',').forEach((w, half) => {
          const chord = chords[Math.floor(s * chords.length / step)], at = bar * song.beats + (s % 2 ? (s - 1) / 2 + (song.swing ?? .5) : s / 2) + half * .25;
          if (over && over !== chord) { end(at); over = null; }                // a new chord silences the old one
          if (w === '.') return;
          end(at);                                                           // and so does the next note of the same line
          if (w === '-') return;
          const key = w.replace(/[!?]/, ''), vel = (s === 0 ? .85 : s % 2 ? .62 : .75) + (w.endsWith('!') ? .25 : w.endsWith('?') ? -.25 : 0);
          const notes = how.by === DRUMS ? [key] : key === 'x' ? chord.slice(1) : /r/i.test(key) ? [chord[0] + (key === 'R' ? 12 : 0)] : /^\d/.test(key) ? [chord[+key]] : [midi(key)];
          if (how.by !== DRUMS && /^[\dx]/.test(key)) over = chord;
          open = notes.map((n, i) => ({ layer, at: at + i * .018, note: how.by === DRUMS ? n : n + (how.up ?? 0), vel, len: 0 }));
          open.forEach((n) => (beats[Math.floor(n.at + 1e-6)] ??= []).push(n));
        }));
        bar++;
      }
    }
    beats.length = Math.max(beats.length, bar * song.beats);
  }
  return (song.score = Array.from(beats, (b, k) => (b ?? []).map((n) => ({ ...n, t: Math.max(0, n.at - k) })).sort((a, b) => a.t - b.t)));
}

// Notes and drums are recorded like the clips above.
function string(by, note, firm) {
  const key = `${by} ${note} ${firm}`;
  if (!bank.has(key)) {
    const t = new Take(INSTRUMENTS[by][0], note * 2 + firm);
    INSTRUMENTS[by][1](t, hz(note), firm);
    bank.set(key, t.done(-20));
  }
  return bank.get(key);
}
function drum(k, take) {
  const key = `drum ${k} ${take}`;
  if (!bank.has(key)) {
    const t = new Take(DRUMS[k][0], k.charCodeAt(0) * 5 + take);
    DRUMS[k][2](t);
    bank.set(key, t.done(-20 + DRUMS[k][1]));
  }
  return bank.get(key);
}
function loop(name) {
  const key = `loop ${name}`;
  if (!bank.has(key)) {
    const [seconds, loud, recipe] = LOOPS[name], t = new Take(seconds + .2, name.length * 77);
    recipe(t, seconds);
    bank.set(key, t.wrap(seconds).done(loud, true));
  }
  return bank.get(key);
}
const near = (note) => 3 * Math.round(note / 3);                            // the recorded note next to this one

// Everything that has to be made before it can be heard, the most urgent first.
function* recordings() {
  for (const k in LOOPS) yield () => loop(k);
  for (const k in CLIPS) for (let i = 0; i < CLIPS[k][0]; i++) for (let j = 0; j < CLIPS[k][1]; j++) yield () => clip(k, i, j);
  for (const s in SONGS) for (const beat of read(s)) for (const n of beat) {
    const by = SONGS[s].layers[n.layer].by;
    yield by === DRUMS ? () => drum(n.note, 0) && drum(n.note, 1) : () => string(by, near(n.note), +(n.vel > .7));
  }
}

// ----------------------------------------------------------------------------------------------------------------- 4. Sound
const VOICES = 32, AHEAD = .9;                                             // seconds of music that are always planned: a busy page can't make it stutter
// What the events of the game sound like. n is explained in engine/sim.h, o is { gain, pan, far, me }.
const EVENTS = {
  JUMP: (s, e, o) => s.play('JUMP', o),
  LAND: (s, e, o) => s.knock('LAND', e.n, 20, 150, o),
  WALL: (s, e, o) => s.knock('WALL', e.n, 20, 130, o),
  BUMP: (s, e, o) => s.knock('BUMP', e.n, 10, 110, o),
  BOING: (s, e, o) => s.play('BOING', { ...o, loose: .004 }),
  REV: (s, e, o) => s.play('REV', o),
  DASH: (s, e, o) => s.play('DASH', o),
  RAM: (s, e, o) => { s.play('RAM', { ...o, far: false }); s.duck(-6, .12); },
  CLASH: (s, e, o) => { s.play('CLASH', { ...o, far: false, loose: .003 }); s.duck(-5, .15); },
  SPILL: (s, e, o, h) => { h.load = Math.max(0, h.load - e.n); s.play('SPILL', { ...o, kind: e.n > 5 ? 2 : e.n > 2 ? 1 : 0 }); },
  GRAB: (s, e, o, h) => {
    s.play(e.n ? 'BERRY' : 'GRAB', { ...o, kind: Math.min(7, h.touch ? h.stored % 8 : h.load), loose: .002 });
    h.load += e.n ? 2 : 1;
    h.grab = s.ctx.currentTime;
  },
  STORE: (s, e, o, h) => {
    h.touch = h.grab === s.ctx.currentTime;                                 // stages without a nest: picked up and stored at once
    h.load = Math.max(0, h.load - [1, 2, 0][e.n]);
    h.stored++;
    if (e.n < 2) s.play(e.n ? 'JAM' : 'STORE', { ...o, kind: Math.min(9, Math.floor(7.5 * (o.full ?? h.stored / 24)) + [0, 1, 0, 2][h.stored % 4]), at: h.touch ? .06 : 0, loose: .002 });
  },
  PART_DONE: (s, e, o) => { s.play('PART', { ...o, at: .1, loose: 0 }); s.duck(-5, .5); },
  FULL: (s, e, o) => { s.drop('PART'); s.drop('NUT_HOME'); s.play('FULL', { ...o, loose: 0 }); s.duck(-8, .9); s.full = s.ctx.currentTime; },
  OPEN: (s, e, o) => {
    s.play('OPEN', { ...o, kind: e.n ? 1 : 0, gain: o.gain * (e.n ? 1 : .5) });
    if (e.n) s.play('CHANCE', { ...o, kind: o.me ? 0 : 1, at: .2, far: false, loose: 0 });
  },
  RAID: (s, e, o, h) => { s.play('RAID', { ...o, kind: Math.min(7, h.load), loose: .002 }); h.load += e.n ? 2 : 1; s.fill[1 - e.who] && s.fill[1 - e.who].stored--; },
  FALL: (s, e, o, h) => { h.load = 0; s.play('FALL', { ...o, loose: .002 }); },
  RESPAWN: (s, e, o) => s.play('RESPAWN', { ...o, loose: .002 }),
  NUT_HIT: (s, e, o) => s.knock('NUT_HIT', e.n, 15, 150, o),
  NUT_HOME: (s, e, o) => { s.play('NUT_HOME', { ...o, loose: 0 }); s.duck(-5, .5); },
  NUT_FALL: (s, e, o) => s.play('NUT_FALL', { ...o, kind: e.n }),
  NUT_NEW: (s, e, o) => s.play('NUT_NEW', o),
  CAT_AIM: (s, e, o) => { s.purring = true; s.purr(.5); s.play('CAT_AIM', { ...o, far: false }); },
  CAT_LOCK: (s, e, o) => { s.purring = false; s.purr(0, .03); s.play('CAT_LOCK', { ...o, far: false }); s.duck(-15, 1); },         // it holds its breath, and so does the music
  CAT_SLAM: (s, e, o) => { s.purring = false; s.purr(0, .03); s.play('CAT_SLAM', { ...o, far: false }); s.duck(-9, .25); },
  CAT_HIT: (s, e, o) => s.play('CAT_HIT', o),
  OVERTIME: (s, e, o) => { s.play('OVERTIME', { gain: 1, loose: 0 }); s.duck(-6, .8); },
  END: (s) => { if (s.full !== s.ctx.currentTime) s.play('END', { loose: 0 }); s.duck(-9, .6); s.fresh(); },                      // a full pantry has had its fanfare already
};
const UI = { hover: {}, press: {}, back: {}, open: {}, close: {}, tick: {}, count: { loose: 0 }, go: { loose: 0 }, stamp: {}, medal: { loose: 0 } };

export class Sound {
  // Without an argument it waits for unlock(). Tests pass an OfflineAudioContext, set `ahead` to its length or call pump() themselves.
  constructor(ctx) {
    this.volumes = { effects: .8, music: .5 };
    this.wish = null;                                                      // the song that should be playing
    this.tension = 0;
    this.ahead = AHEAD;
    this.rnd = ctx ? dice(1) : Math.random;
    this.fresh();
    if (ctx) this.build(ctx);
    else this.prepare();
  }

  // The first click or key press. Safe to call again and again.
  unlock() {
    if (!this.ctx) {
      const Context = window.AudioContext || window.webkitAudioContext;
      if (!Context) return;
      let ctx;
      try { ctx = new Context({ latencyHint: 'interactive', sampleRate: RATE }); } catch { ctx = new Context(); }
      this.build(ctx);
      this.timer = setInterval(() => this.pump(), 80);
      document.addEventListener('visibilitychange', () => this.sleep(document.hidden));
    }
    if (this.ctx.state !== 'running' && !document.hidden) this.ctx.resume().catch(() => {});
  }
  volume({ effects = this.volumes.effects, music = this.volumes.music } = {}) {
    this.volumes = { effects, music };
    if (!this.ctx) return;
    this.to(this.fx.gain, MIX.fx * (effects / .8) ** 1.5);                  // the mix is balanced for the settings in store.js: 0.8 and 0.5
    this.to(this.tunes.gain, MIX.music * (music / .5) ** 1.5);
  }
  event(e, { me = true, pan = 0, near = 1, load, full } = {}) {
    if (!this.ctx || !EVENTS[e.type]) return;
    const now = this.ctx.currentTime, key = e.type + e.who, h = this.fill[e.who === 1 ? 1 : 0];
    if (now - (this.last[key] ?? -1) < (e.type === 'STORE' || e.type === 'GRAB' ? 0 : .04)) return;                                  // a ball stuck between two things
    this.last[key] = now;
    if (load !== undefined) h.load = load;
    if (!(h.load >= 0)) h.load = 0;
    EVENTS[e.type](this, e, { me, pan, full, gain: near * (me ? 1 : amp(-5)), far: !me }, h);
  }
  ui(name) {
    if (!this.ctx || !UI[name]) return;
    if (name === 'go') this.fresh();
    this.play(name, { ...UI[name], kind: name === 'tick' ? (this.tock = !this.tock) + 0 : 0 });
  }
  fresh() { this.fill = [0, 1].map(() => ({ load: 0, stored: 0 })); this.last = {}; this.turns = {}; }     // empty cheeks, empty pantries

  // One glass ball. Call it every frame: it only nudges what is running already.
  rolling(i, { speed = 0, grounded = true, surface = 'wood', near = 1, pan = 0 } = {}) {
    if (!this.ctx) return;
    const r = this.rolls[i], v = clamp(speed / 9, 0, 2), s = SURFACES[surface] ?? SURFACES.wood;
    r.seen = this.ctx.currentTime;
    if (r.surface !== surface) {
      r.surface = surface;
      s.slice(0, 3).forEach(([f, q, level], k) => { this.to(r.bands[k].filter.frequency, f, .02); this.to(r.bands[k].filter.Q, q, .02); this.to(r.bands[k].level.gain, level, .02); });
      this.to(r.turnLevel.gain, MIX.turn * s[4], .02);
    }
    const loud = grounded && v > .03 ? MIX.roll * s[3] * near * v ** 1.2 : 0;
    this.nudge(r.was, 'loud', r.level.gain, loud, loud ? .035 : .012);
    if (!loud) return;
    this.nudge(r.was, 'grain', r.grain.playbackRate, .4 + .6 * v ** .8, .05);
    this.nudge(r.was, 'turn', r.turn.playbackRate, Math.max(.05, v), .05);
    this.nudge(r.was, 'top', r.top.frequency, (700 + 5200 * v) * s[5] * (.35 + .65 * near), .05);
    this.nudge(r.was, 'pan', r.pan.pan, .7 * clamp(pan, -1, 1), .05);
  }
  winding(i, k) {
    if (!this.ctx) return;
    const r = this.rolls[i];
    this.nudge(r.was, 'wound', r.wool.gain, k > 0 ? MIX.wool * (.35 + .65 * k) : 0, .015);
    if (k > 0) this.nudge(r.was, 'strain', r.spool.playbackRate, .75 + 1.15 * k, .02);
  }
  cat(k) { if (this.ctx) this.purr(this.purring && k > 0 ? .4 + .6 * clamp(2 * k) : 0); }
  purr(k, tc = .12) { this.nudge(this, 'breath', this.throat.gain, MIX.purr * k, tc); }

  music(name, { tension } = {}) {
    if (tension !== undefined) this.tension = clamp(tension);
    if (this.wish === (name ?? null)) return;
    this.wish = name ?? null;
    if (name === 'match') this.fresh();
    if (this.ctx && this.song) this.pump();
  }
  quiet(on) {
    this.hushed = on;
    if (!this.ctx) return;
    this.to(this.loops.gain, on ? 0 : 1, .03);
    this.to(this.blanket.frequency, on ? 700 : 18000, .08);                 // the music goes on under a pillow
    this.to(this.pillow.gain, on ? .5 : 1, .08);
  }

  // ------------------------------------------------------------------------------------------------------------ inside
  build(ctx) {
    this.ctx = ctx;
    const node = (type, set, to) => {
      const n = ctx[`create${type}`]();
      for (const k in set) if (n[k] instanceof AudioParam) n[k].value = set[k]; else n[k] = set[k];
      if (to) n.connect(to);
      return n;
    };
    const run = (name, to, at = 0) => { const s = node('BufferSource', { buffer: loop(name), loop: true }, to); s.start(0, at); return s; };
    // The mixing desk: effects and music -> gentle compressor -> soft ceiling. A little of both goes through the room.
    this.out = node('WaveShaper', { curve: Float32Array.from({ length: 2049 }, (_, i) => { const x = i / 512 - 2, a = Math.abs(x); return (Math.sign(x) * (a < .7 ? a : .7 + .27 * Math.tanh((a - .7) / .27))) || 0; }) }, ctx.destination);
    this.master = node('Gain', { gain: .5 }, this.out);                     // the curve covers -2..2
    const press = node('DynamicsCompressor', { threshold: -14, knee: 10, ratio: 3, attack: .004, release: .15 }, this.master);
    const walls = node('Convolver', {}, press);
    walls.normalize = false; walls.buffer = room();
    this.fx = node('Gain', {}, press);
    this.fx.connect(node('Gain', { gain: MIX.room }, walls));
    this.far = node('BiquadFilter', { type: 'lowpass', frequency: 1900, Q: .4 }, this.fx);                                            // the rival: duller, and more of the room
    this.far.connect(node('Gain', { gain: MIX.farRoom }, walls));
    this.tunes = node('Gain', {}, press);
    this.tunes.connect(node('Gain', { gain: MIX.tuneRoom }, walls));
    this.pillow = node('Gain', {}, this.tunes);
    this.blanket = node('BiquadFilter', { type: 'lowpass', frequency: 18000, Q: .4 }, this.pillow);
    this.ducker = node('Gain', {}, this.blanket);
    // Loops that run all the time, mostly silent.
    this.loops = node('Gain', {}, this.fx);
    this.rolls = [0, 1].map((i) => {
      const pan = node('StereoPanner', {}, this.loops), level = node('Gain', { gain: 0 }, pan), top = node('BiquadFilter', { type: 'lowpass', frequency: 4000, Q: .3 }, level);
      const bands = [0, 1, 2].map(() => { const level = node('Gain', { gain: 0 }, top); return { level, filter: node('BiquadFilter', { type: 'bandpass' }, level) }; });
      const grain = run('grain', bands[0].filter, i * 1.3), turnLevel = node('Gain', { gain: 0 }, top), wool = node('Gain', { gain: 0 }, pan);
      bands.slice(1).forEach((b) => grain.connect(b.filter));
      return { was: {}, pan, level, top, bands, grain, turnLevel, turn: run('turn', turnLevel, i), wool, spool: run('wool', wool, i * .7) };
    });
    this.throat = node('Gain', { gain: 0 }, this.loops);
    run('purr', this.throat);
    this.voices = [];
    this.node = node;
    this.volume();
    if (this.hushed) this.quiet(true);
  }
  to(param, value, tc = .02) { param.setTargetAtTime(value, this.ctx.currentTime, tc); }
  nudge(state, key, param, value, tc) {                                      // tells the audio thread only what has really changed
    const old = state[key] ?? param.value;
    if (Math.abs(value - old) <= .015 * Math.abs(old) && (value === 0) === (old === 0)) return;
    state[key] = value;
    this.to(param, value, tc);
  }
  play(name, { kind = 0, gain = 1, pan = 0, at = 0, far = false, loose = .03 } = {}) {
    const ctx = this.ctx, now = ctx.currentTime, takes = CLIPS[name][1];
    kind = clamp(kind | 0, 0, CLIPS[name][0] - 1);                          // a nonsense number would spoil the whole mix for good
    if (!(gain >= 0 && Math.abs(pan) <= 1 && at >= 0)) return;
    this.voices = this.voices.filter((v) => v.end > now);
    if (gain < .02) return;
    if (this.voices.length >= VOICES) this.stop(this.voices.reduce((a, b) => (b.weight < a.weight ? b : a)));                        // the least important one makes room
    this.turns[name] = ((this.turns[name] ?? 0) + 1 + Math.floor(this.rnd() * (takes - 1))) % takes;                                 // never the same take twice in a row
    const s = ctx.createBufferSource(), g = ctx.createGain(), p = ctx.createStereoPanner(), start = now + at + (loose > .01 ? .007 * this.rnd() : 0);
    s.buffer = clip(name, kind, this.turns[name]);
    s.playbackRate.value = 1 + loose * (2 * this.rnd() - 1);
    g.gain.value = gain * amp(2.4 * this.rnd() - 1.2);
    p.pan.value = .7 * clamp(pan, -1, 1);
    s.connect(g).connect(p).connect(far ? this.far : this.fx);
    s.start(start);
    this.voices.push({ name, s, g, start, end: start + s.buffer.duration / s.playbackRate.value, weight: CLIPS[name][3] + 20 * Math.log10(gain) });
  }
  knock(name, n, soft, hard, o) {                                            // harder knocks are louder and brighter
    const x = clamp((n - soft) / (hard - soft));
    this.play(name, { ...o, kind: x < .25 ? 0 : x < .6 ? 1 : 2, gain: o.gain * amp(12 * x - 8) });
  }
  stop(v) {
    v.g.gain.setTargetAtTime(0, this.ctx.currentTime, .006);
    v.s.stop(Math.max(this.ctx.currentTime, v.start) + .04);
    v.end = 0;
  }
  drop(name) { this.voices.forEach((v) => { if (v.name === name && v.start > this.ctx.currentTime - .02) this.stop(v); }); }
  duck(dB, seconds) {                                                        // the music makes room for something important
    const g = this.ducker.gain, now = this.ctx.currentTime;
    if (now + seconds < this.ducked) return;
    this.ducked = now + seconds;
    g.cancelScheduledValues(now);
    g.setTargetAtTime(amp(dB), now, .02);
    g.setTargetAtTime(1, now + seconds, .22);
  }
  sleep(on) {                                                                // another tab is in front
    this.to(this.master.gain, on ? 0 : .5, .015);
    if (on) setTimeout(() => { if (document.hidden) this.ctx.suspend().catch(() => {}); }, 90);
    else this.ctx.resume().catch(() => {});
  }

  // The sequencer. Runs a few times a second and always plans `ahead` seconds of music, beat by beat.
  pump() {
    if (!this.ctx) return;
    const now = this.ctx.currentTime;
    for (const r of this.rolls) if (r.was.loud && now - r.seen > .25) this.nudge(r.was, 'loud', r.level.gain, 0, .03);                       // nobody called rolling() for a while
    if ((this.song?.name ?? null) !== this.wish) this.change(now);
    const p = this.song;
    if (!p) return;
    for (const k in p.layers) this.nudge(p.now, k, p.layers[k].gain, this.layerLevel(p, k), .6);
    while (p.next < now + this.ahead && p.beat < p.score.length) {
      const len = 60 / (p.song.bpm * (1 + (p.song.push ?? 0) * this.tension));
      p.beats.push(p.next);
      for (const n of p.score[p.beat]) if (p.now[n.layer] > .003) this.sing(p, n, p.next + n.t * len, n.len * len);
      p.next += len;
      if (++p.beat === p.score.length && p.song.loop) p.beat = 0;
    }
    p.notes = p.notes.filter((n) => n.end > now);
    p.beats = p.beats.filter((t) => t > now - 1);
  }
  layerLevel(p, k) { const l = p.song.layers[k]; return amp(l.vol + p.song.vol) * (l.from ? smooth(l.from[0], l.from[1], this.tension) : 1); }
  // The old song stops on its next beat and the new one starts there.
  change(now) {
    const old = this.song, at = Math.max(now + .05, old?.beats.find((t) => t > now + .04) ?? (old && old.next > now && old.beat < old.score.length ? old.next : 0));
    if (old) {
      for (const n of old.notes) if (n.start >= at - .005) n.s.stop();
      old.bus.gain.setTargetAtTime(0, at, this.wish ? .18 : .3);
    }
    if (!this.wish || !SONGS[this.wish]) { this.song = null; this.wish = null; return; }
    const song = SONGS[this.wish], bus = this.node('Gain', {}, this.ducker), layers = {}, p = { name: this.wish, song, score: read(this.wish), bus, layers, now: {}, beat: 0, next: at, beats: [], notes: [] };
    for (const k in song.layers) {
      p.now[k] = this.layerLevel(p, k);
      layers[k] = this.node('Gain', { gain: p.now[k] }, this.node('StereoPanner', { pan: song.layers[k].pan ?? 0 }, bus));
    }
    this.song = p;
  }
  sing(p, n, at, len) {
    const { by, damp } = p.song.layers[n.layer], ctx = this.ctx, s = ctx.createBufferSource(), g = ctx.createGain(), r = this.rnd;
    if (by === DRUMS) { s.buffer = drum(n.note, +(r() < .5)); s.playbackRate.value = 1 + .04 * (r() - .5); }
    else { s.buffer = string(by, near(n.note), +(n.vel > .7)); s.playbackRate.value = 2 ** ((n.note - near(n.note)) / 12 + .003 * (r() - .5)); }
    at = Math.max(ctx.currentTime, at + .008 * (r() - .4));                  // hands are not machines
    g.gain.value = n.vel ** 1.5 * amp(1.6 * (r() - .5));
    s.connect(g).connect(p.layers[n.layer]);
    s.start(at);
    let end = at + s.buffer.duration / s.playbackRate.value;
    if (damp && len && at + len + 6 * damp < end) { g.gain.setTargetAtTime(0, at + len, damp); s.stop(end = at + len + 7 * damp); }
    p.notes.push({ s, start: at, end });
  }

  // Makes all recordings in small portions while the page has nothing better to do. Anything needed earlier is made on the spot.
  prepare() {
    const todo = recordings(), idle = window.requestIdleCallback ?? ((f) => setTimeout(f, 30));
    const work = () => { const t = performance.now(); let job; while (performance.now() - t < 6) { if ((job = todo.next()).done) { this.ready = true; return; } job.value(); } idle(work); };
    idle(work);
  }
}
// Levels of the mixing desk, set by measuring (tests/test_sound.py).
const MIX = { fx: 1, music: .25, roll: .3, turn: .35, wool: .3, purr: .4, room: .16, farRoom: .3, tuneRoom: .3 };
export { CLIPS, SONGS, SURFACES, EVENTS, UI };
