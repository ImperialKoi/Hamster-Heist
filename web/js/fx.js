// Dust, stars, paper scraps, shells: little hand-made things that fly about when something happens.
import * as THREE from 'three';
import { EV, heightAt } from './engine.js';
import { put } from './stage3d.js';

const MAX = 700, DUST = 0, STAR = 1, SCRAP = 2, SHELL = 3, RING = 4, SPARK = 5;
const rnd = (a = 1, b) => (b === undefined ? Math.random() * a : a + Math.random() * (b - a));
const PAPER = ['#f6ebd3', '#e08a3c', '#5b7fc7', '#b8406a', '#f2c250', '#7e9f5b'].map((c) => new THREE.Color(c).convertLinearToSRGB());
const rgb = (c) => new THREE.Color(c).convertLinearToSRGB();
const CREAM = rgb('#f6ebd3'), BUTTER = rgb('#f2c250'), DUSTY = rgb('#b9a9b8'), INK = rgb('#3a3346'), SUGAR = rgb('#a9d86a'), WOOD = rgb('#c99655'), RED = rgb('#e2587f');

const VERT = `attribute vec4 aPos, aCol; attribute vec3 aMore; varying vec2 vUv; varying vec4 vCol; varying float vKind;
void main() { vUv = uv; vCol = aCol; vKind = aMore.y; float c = cos( aMore.x ), s = sin( aMore.x ); vec2 p = position.xy * aPos.w;
  if ( vKind > 3.5 && vKind < 4.5 ) { gl_Position = projectionMatrix * viewMatrix * vec4( aPos.xyz + vec3( p.x, 0.0, -p.y ), 1.0 ); return; }   // flat on the ground
  p.y *= aMore.z; p = vec2( p.x * c - p.y * s, p.x * s + p.y * c );
  vec4 m = viewMatrix * vec4( aPos.xyz, 1.0 ); m.xy += p; gl_Position = projectionMatrix * m; }`;
const FRAG = `varying vec2 vUv; varying vec4 vCol; varying float vKind;
float star( vec2 p, float r ) { const vec2 k1 = vec2( 0.809017, -0.587785 ), k2 = vec2( -0.809017, -0.587785 );
  p.x = abs( p.x ); p -= 2.0 * max( dot( k1, p ), 0.0 ) * k1; p -= 2.0 * max( dot( k2, p ), 0.0 ) * k2; p.x = abs( p.x ); p.y -= r;
  vec2 ba = 0.5 * vec2( -k1.y, k1.x ) - vec2( 0.0, 1.0 ); float h = clamp( dot( p, ba ) / dot( ba, ba ), 0.0, r ); return length( p - ba * h ) * sign( p.y * ba.x - p.x * ba.y ); }
void main() { vec2 p = vUv * 2.0 - 1.0; float r = length( p ), a; vec3 c = vCol.rgb;
  if ( vKind < 0.5 ) a = ( 1.0 - smoothstep( 0.0, 1.0, r ) ) * 0.75;
  else if ( vKind < 1.5 ) { float d = star( p, 0.86 ), w = fwidth( d ); a = 1.0 - smoothstep( -w, w, d ); c = mix( c, c * 0.62, smoothstep( -0.20, -0.12, d ) ); }
  else if ( vKind < 2.5 ) a = 1.0;
  else if ( vKind < 3.5 ) { float w = fwidth( r ); a = 1.0 - smoothstep( 1.0 - w * 2.0, 1.0, length( p * vec2( 1.0 + p.y * 0.25, 1.0 ) ) ); c = mix( c, vec3( 0.16, 0.13, 0.13 ), step( 0.35, fract( p.x * 2.2 ) ) ); }
  else if ( vKind < 4.5 ) { float w = fwidth( r ); a = smoothstep( 0.70, 0.95, r ) * ( 1.0 - smoothstep( 0.98 - w, 1.0, r ) ); }
  else a = ( 1.0 - smoothstep( 0.2, 1.0, abs( p.y ) ) ) * ( 1.0 - smoothstep( 0.6, 1.0, abs( p.x ) ) );
  a *= vCol.a; if ( a < 0.004 ) discard; gl_FragColor = vec4( c * a, a ); }`;

export class Fx {
  constructor(stage) {
    this.stage = stage;
    this.list = [];
    const g = new THREE.InstancedBufferGeometry(), q = new THREE.PlaneGeometry(2, 2);
    g.index = q.index;
    g.setAttribute('position', q.attributes.position);
    g.setAttribute('uv', q.attributes.uv);
    this.attr = ['aPos', 'aCol', 'aMore'].map((n, i) => {
      const a = new THREE.InstancedBufferAttribute(new Float32Array(MAX * (i < 2 ? 4 : 3)), i < 2 ? 4 : 3);
      a.setUsage(THREE.DynamicDrawUsage);
      g.setAttribute(n, a);
      return a;
    });
    this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 10;
    stage.scene.add(this.mesh);
    this.hit = 0;                                                  // hit pause: main.js slows time down while this is above 0
  }

  // Engine coordinates. o: speed (vx, vy, vz), size, grow, life, kind, color, spin, fall (gravity), drag
  add(x, y, z, o) {
    if (this.list.length >= MAX) this.list.shift();
    this.list.push({ x, y, z, vx: 0, vy: 0, vz: 0, size: 0.2, grow: 0, life: 0.5, age: 0, kind: DUST, color: DUSTY, alpha: 1, turn: rnd(6.28), spin: 0, fall: 0, drag: 2, flat: 1, floor: -99, ...o });
  }
  burst(n, x, y, z, speed, up, make) {
    for (let i = 0; i < n; i++) {
      const a = rnd(6.283), s = speed * rnd(0.35, 1);
      this.add(x, y, z, { vx: Math.cos(a) * s, vy: Math.sin(a) * s, vz: up * rnd(0.4, 1), ...make(i) });
    }
  }
  dust(n, x, y, z, speed, size = 0.35) { this.burst(n, x, y, z, speed, 0.9, () => ({ size: size * rnd(0.6, 1.1), grow: 0.9, life: rnd(0.35, 0.65), alpha: 0.42, drag: 4 })); }
  stars(n, x, y, z, speed, color = BUTTER) { this.burst(n, x, y, z, speed, speed * 0.8, () => ({ kind: STAR, color, size: rnd(0.10, 0.22), life: rnd(0.4, 0.75), spin: rnd(-9, 9), fall: 9, drag: 1.5 })); }
  scraps(n, x, y, z, up = 9) {
    this.burst(n, x, y, z, 5, up, () => ({ kind: SCRAP, color: PAPER[Math.floor(rnd(6))], size: rnd(0.07, 0.13), flat: rnd(0.4, 0.9), life: rnd(1.4, 2.6), spin: rnd(-10, 10), fall: 9, drag: 1.9, flutter: rnd(6, 14) }));
  }
  ring(x, y, z, size, life, color = CREAM, alpha = 0.8) { this.add(x, y, z, { kind: RING, size: size * 0.25, grow: size * 0.75 / life, life, color, alpha, drag: 0 }); }

  event(e, show) {
    const { x, y, z } = e, foot = z - 0.42, rig = this.stage.rig, near = this.nearness(show, x, y);
    switch (e.type) {
      case 'JUMP': this.dust(5, x, y, foot, 1.6, 0.26); break;
      case 'LAND': if (e.n > 45) { this.dust(Math.min(14, e.n / 7), x, y, foot, 2.4 + e.n * 0.012, 0.3); if (e.n > 110) rig.shake(0.14 * near); } break;
      case 'BOING': this.stars(8, x, y, foot, 3, SUGAR); this.dust(5, x, y, foot, 2); break;
      case 'DASH': this.dust(9, x, y, foot, 2.6, 0.36); break;
      case 'GRAB': this.burst(4, x, y, z + 0.1, 1.4, 2, () => ({ kind: STAR, color: e.n ? RED : CREAM, size: rnd(0.05, 0.10), life: 0.35, spin: 6 })); break;
      case 'STORE': this.burst(3, x, y, z + 0.4, 0.9, 3.4, () => ({ kind: STAR, color: BUTTER, size: rnd(0.06, 0.12), life: rnd(0.4, 0.6), spin: 7 })); break;
      case 'PART_DONE': this.scraps(26, x, y, z + 0.6, 8); break;
      case 'RAM': this.stars(14, x, y, z, 6.5); this.ring(x, y, foot + 0.05, 2.4, 0.28); this.dust(8, x, y, foot, 3.5); rig.shake(0.55 * near); rig.punch = 0.05 * near; this.hit = Math.max(this.hit, 0.07 * near); break;
      case 'CLASH': this.stars(18, x, y, z, 7, CREAM); this.ring(x, y, foot + 0.05, 3, 0.3); rig.shake(0.6 * near); this.hit = Math.max(this.hit, 0.08 * near); break;
      case 'SPILL': this.burst(Math.min(12, 4 + e.n * 2), x, y, z, 4.5, 5, () => ({ kind: SHELL, color: CREAM, size: rnd(0.05, 0.08), flat: 0.55, life: rnd(0.5, 0.9), spin: rnd(-14, 14), fall: 16, drag: 1 })); break;
      case 'RAID': this.stars(4, x, y, z + 0.4, 2.5, RED); break;
      case 'RESPAWN': this.dust(14, x, y, foot + 0.2, 2.2, 0.5); break;
      case 'WALL': if (e.n > 60) this.dust(5, x, y, z, 1.6, 0.25); break;
      case 'NUT_HIT': if (e.n > 60) { this.burst(Math.min(9, e.n / 14), x, y, z, 4, 3.5, () => ({ kind: SPARK, color: WOOD, size: rnd(0.06, 0.13), flat: 0.3, life: 0.4, spin: rnd(-12, 12), fall: 14 })); rig.shake(Math.min(0.35, e.n * 0.0016) * near); this.hit = Math.max(this.hit, e.n > 130 ? 0.045 * near : 0); } break;
      case 'NUT_HOME': this.scraps(40, x, y, z + 0.5, 10); this.stars(12, x, y, z, 5); this.ring(x, y, foot + 0.05, 4, 0.5, BUTTER); rig.shake(0.35 * near); break;
      case 'CAT_SLAM': this.ring(x, y, z + 0.08, 4.4, 0.42, CREAM, 0.7); this.ring(x, y, z + 0.09, 3.0, 0.3, DUSTY, 0.6);
        for (let i = 0; i < 26; i++) { const a = (i / 26) * 6.283; this.add(x + Math.cos(a) * 1.5, y + Math.sin(a) * 1.5, z + 0.2, { vx: Math.cos(a) * rnd(5, 8), vy: Math.sin(a) * rnd(5, 8), vz: rnd(0.4, 1.6), size: rnd(0.35, 0.6), grow: 1.2, life: rnd(0.4, 0.75), alpha: 0.5, drag: 4.5 }); }
        rig.shake(0.5 + 0.35 * near); this.hit = Math.max(this.hit, 0.05); break;
      case 'FULL': { const p = show.hamsters[e.who]?.track; if (p) { this.scraps(140, p.x, p.y, p.z + 0.7, 13); this.stars(20, p.x, p.y, p.z, 7); } break; }
    }
  }
  // 1 when it happens to the hamster the camera follows, less far away
  nearness(show, x, y) {
    const t = show.hamsters[show.me ?? 0]?.track;
    return t ? Math.max(0.15, 1 - Math.hypot(t.x - x, t.y - y) / 14) : 1;
  }

  draw(dt, show) {
    show?.hamsters.forEach((h, i) => {                             // a trail while dashing, fluff while winding up
      const b = show.match.game.balls[i], t = h.track;
      if (b.dashing) for (let k = 0; k < 2; k++) this.add(t.x + rnd(-0.2, 0.2), t.y + rnd(-0.2, 0.2), t.z - rnd(0, 0.35), { size: rnd(0.16, 0.34), grow: 0.5, life: rnd(0.25, 0.45), alpha: 0.4, color: k ? CREAM : DUSTY });
      if (b.revving && Math.random() < 0.7) this.add(t.x - Math.cos(b.face) * 0.4, t.y - Math.sin(b.face) * 0.4, t.z - 0.4, { vx: -Math.cos(b.face) * rnd(2, 5), vy: -Math.sin(b.face) * rnd(2, 5), vz: rnd(1, 2.5), size: rnd(0.12, 0.26), grow: 0.8, life: 0.35, alpha: 0.45 });
      if (b.stun > 0 && Math.random() < 0.25) this.add(t.x + rnd(-0.4, 0.4), t.y + rnd(-0.4, 0.4), t.z + 0.75, { kind: STAR, color: BUTTER, size: 0.12, life: 0.4, spin: 8, vz: 0.6 });
    });
    const [P, C, O] = this.attr.map((a) => a.array), v = new THREE.Vector3();
    let n = 0;
    this.list = this.list.filter((p) => {
      p.age += dt;
      if (p.age >= p.life) return false;
      const d = Math.exp(-p.drag * dt), k = p.age / p.life;
      p.vx *= d; p.vy *= d; p.vz = p.vz * d - p.fall * dt;
      p.x += p.vx * dt; p.y += p.vy * dt; p.z += p.vz * dt;
      p.turn += p.spin * dt;
      p.size += p.grow * dt;
      put(v, p.x, p.y, p.z);
      const shrink = p.kind === DUST || p.kind === RING ? 1 : Math.min(1, (1 - k) * 4);
      P.set([v.x, v.y, v.z, p.size * shrink], n * 4);
      C.set([p.color.r, p.color.g, p.color.b, p.alpha * (p.kind === DUST || p.kind === RING ? (1 - k) * (1 - k) : 1)], n * 4);
      O.set([p.turn, p.kind, p.flutter ? p.flat * Math.max(0.12, Math.abs(Math.cos(p.age * p.flutter))) : p.flat], n * 3);
      n++;
      return true;
    });
    this.mesh.geometry.instanceCount = n;
    this.mesh.visible = n > 0;
    for (const a of this.attr) a.needsUpdate = true;
  }
  clear() { this.list = []; this.mesh.visible = false; }
}
