// Everything that moves, for one running game: hamsters in their balls, food, the walnut, the pantries, the cat.
// Show.tick() is called after every engine tick, Show.draw() every frame; positions in between are interpolated.
import * as THREE from 'three';
import { BALL_R, BERRY, CAT, CHEEKS, DASH, NUT, NUT_R, SEED, heightAt } from './engine.js';
import { COATS, Hamster, loadHamster } from './hamster.js';
import { ease, loadProp, movingMaterial, put, release } from './stage3d.js';

export const TEAM = ['#e08a3c', '#5b7fc7'];
const UP = new THREE.Vector3(0, 1, 0), X = new THREE.Vector3(1, 0, 0);
const { clamp, lerp, smoothstep } = THREE.MathUtils;
const srgb = (c) => new THREE.Color(c).convertLinearToSRGB();     // shaders here write screen colours directly
const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), Q2 = new THREE.Quaternion(), V = new THREE.Vector3(), W = new THREE.Vector3(), S = new THREE.Vector3();

export async function loadActors() {
  await Promise.all([loadHamster(), ...['seed', 'berry', 'walnut', 'ball_trim', 'cat_paw', 'cat_head', 'hat_beanie', 'hat_paper', 'patch_button', 'scarf_felt', 'crown_foil'].map(loadProp)]);
}

// A position that jumps from tick to tick, made smooth.
class Track {
  constructor() { this.a = [0, 0, 0]; this.b = [0, 0, 0]; this.x = this.y = this.z = 0; }
  push(o) {
    [this.a, this.b] = [this.b, this.a];
    this.b[0] = o.x; this.b[1] = o.y; this.b[2] = o.z;
    if (Math.abs(this.b[0] - this.a[0]) + Math.abs(this.b[1] - this.a[1]) + Math.abs(this.b[2] - this.a[2]) > 3) this.a = [...this.b];   // it was put somewhere else
  }
  at(k) {
    this.x = lerp(this.a[0], this.b[0], k);
    this.y = lerp(this.a[1], this.b[1], k);
    this.z = lerp(this.a[2], this.b[2], k);
    return this;
  }
}

// ----------------------------------------------------------------------------------------------------------- glass ball
const GLASS_VERT = `varying vec3 vN, vV, vO;
void main() { vO = position * 2.0; vec4 w = modelMatrix * vec4( position, 1.0 ); vN = normalize( mat3( modelMatrix ) * normal ); vV = cameraPosition - w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
const GLASS_FRAG = `uniform vec3 uTint, uSun; uniform float uLamp, uFlash, uFade; varying vec3 vN, vV, vO;
float star( vec2 p, float r ) {                                   // five points, distance to the edge
  const vec2 k1 = vec2( 0.809017, -0.587785 ), k2 = vec2( -0.809017, -0.587785 );
  p.x = abs( p.x ); p -= 2.0 * max( dot( k1, p ), 0.0 ) * k1; p -= 2.0 * max( dot( k2, p ), 0.0 ) * k2; p.x = abs( p.x ); p.y -= r;
  vec2 ba = 0.45 * vec2( -k1.y, k1.x ) - vec2( 0.0, 1.0 ); float h = clamp( dot( p, ba ) / dot( ba, ba ), 0.0, r );
  return length( p - ba * h ) * sign( p.y * ba.x - p.x * ba.y ); }
void main() {
  vec3 n = normalize( vN ) * ( 1.0 - 2.0 * BACK ), v = normalize( vV );
  float nv = clamp( dot( n, v ), 0.0, 1.0 ), rim = pow( 1.0 - nv, 2.4 );
  float a = mix( 0.045 + rim * 0.85, 0.03 + rim * 0.35, BACK );
  float turn = atan( vO.z, vO.y ) / 6.283185, px = fwidth( vO.x ) + 0.004;   // painted on the glass, rolls along with it
  #if MARK == 0
    float d = max( abs( abs( vO.x ) - 0.05 ) - 0.022, abs( fract( turn * 8.0 ) - 0.5 ) * 0.785 - 0.27 );
  #else
    float d = star( vec2( ( fract( turn * 8.0 ) - 0.5 ) * 0.785, vO.x ), 0.17 );
  #endif
  float mark = ( 1.0 - smoothstep( -px, px, d ) ) * mix( 0.80, 0.34, BACK );
  vec3 r = reflect( -v, n );
  float glint = smoothstep( 0.982, 0.994, dot( r, uSun ) ) * mix( 1.0, 0.3, BACK ) * ( 0.25 + 0.75 * uLamp );
  float pane = 0.0;                                                // the window mirrored in the glass
  if ( r.z < -0.05 ) { vec2 q = r.xy / -r.z; pane = step( abs( q.x ), 0.95 ) * step( 0.25, q.y ) * step( q.y, 1.5 ) * step( 0.06, abs( q.x ) ) * step( 0.05, abs( q.y - 0.85 ) ); }
  vec3 c = mix( uTint * a, mix( uTint, vec3( 1.0, 0.95, 0.85 ), 0.25 ) * max( mark, a ), mark ) + vec3( 0.55, 0.68, 1.0 ) * pane * 0.20 * ( 1.0 - BACK );
  a = max( a, mark );
  c += vec3( 1.0, 0.94, 0.82 ) * glint + vec3( 1.0 ) * uFlash * ( 0.25 + rim );
  gl_FragColor = vec4( c, clamp( a + glint + uFlash * 0.4 + pane * 0.08, 0.0, 1.0 ) ) * uFade; }`;
const sphere = new THREE.SphereGeometry(BALL_R, 48, 32), flat = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), upright = new THREE.PlaneGeometry(1, 1);
const shade = new THREE.SphereGeometry(0.47, 24, 16);
for (const g of [sphere, flat, upright, shade]) g.userData = { shared: true };
const overlay = { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor };   // premultiplied

// The disc under a ball: a soft shadow straight below (where will I land?) and the dash ring that fills up again.
const DISC_FRAG = `uniform vec3 uTint; uniform float uDark, uFill, uReady, uRing; varying vec2 vUv;
void main() { vec2 p = vUv * 2.0 - 1.0; float r = length( p ), w = fwidth( r );
  float dark = uDark * ( 1.0 - smoothstep( 0.12, 0.62, r ) );
  float ring = ( 1.0 - smoothstep( 0.045 - w, 0.045 + w, abs( r - 0.80 ) ) ) * uRing, t = fract( atan( p.x, p.y ) / 6.283185 );
  float on = uFill >= 1.0 ? 1.0 : 1.0 - smoothstep( uFill - 0.008, uFill + 0.008, t );
  float a = ring * mix( 0.20, 0.62 + 0.3 * uReady, on );
  vec3 c = mix( vec3( 0.05, 0.04, 0.09 ), mix( uTint, vec3( 1.0, 0.95, 0.8 ), uReady * 0.6 ), on );
  gl_FragColor = vec4( c * a + vec3( 0.02, 0.015, 0.05 ) * dark * ( 1.0 - a ), a + dark * ( 1.0 - a ) ); }`;
// Eight little places over the ball: what is in the cheeks.
const PIPS_FRAG = `uniform vec2 uLoad; uniform float uShow, uPulse; varying vec2 vUv;
void main() { vec2 p = ( vUv - 0.5 ) * vec2( 8.6, 2.0 ); float k = clamp( floor( p.x + 4.0 ), 0.0, 7.0 ), x = k - 3.5;
  vec2 q = p - vec2( x, 0.32 - x * x * 0.05 ); float d = length( q ), w = fwidth( d );
  bool berry = k >= 8.0 - uLoad.y * 2.0, seed = k < uLoad.x;
  vec3 c = seed ? vec3( 0.98, 0.93, 0.80 ) : berry ? vec3( 0.86, 0.28, 0.46 ) : vec3( 0.0 );
  float full = seed || berry ? 1.0 : 0.0, r = mix( 0.20, 0.40 + 0.05 * uPulse, full );
  c = mix( c, vec3( 1.0, 0.80, 0.33 ), uPulse * full * ( berry ? 0.0 : 0.8 ) );
  float body = 1.0 - smoothstep( r - w, r + w, d ), edge = 1.0 - smoothstep( r + 0.09 - w, r + 0.09 + w, d );
  float a = max( body * mix( 0.45, 1.0, full ), edge * 0.62 ) * uShow;
  gl_FragColor = vec4( mix( vec3( 0.13, 0.11, 0.18 ), c, body * full ) * a, a ); }`;
const UV_VERT = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }';

export class HamsterActor {
  // look: { color, coat (name in COATS), wear, mark: 0 stripes | 1 stars }, ghost: see-through, no fur
  constructor(stage, look, { ghost = false, side = 0 } = {}) {
    this.stage = stage;
    this.ghost = ghost;
    this.group = new THREE.Group();                                // sits at the centre of the ball
    this.under = new THREE.Group();                                // lies on the ground below
    const tint = new THREE.Color(look.color), screen = srgb(look.color), fade = { value: ghost ? 0.55 : 1 };
    this.lamp = { value: 1 };
    this.u = { uTint: { value: screen }, uSun: { value: new THREE.Vector3(0, 1, 0) }, uLamp: this.lamp, uFlash: { value: 0 }, uFade: fade };
    this.glass = new THREE.Group();
    for (const back of [1, 0]) {
      const m = new THREE.Mesh(sphere, new THREE.ShaderMaterial({ ...overlay, side: back ? THREE.BackSide : THREE.FrontSide, defines: { BACK: back + '.0', MARK: look.mark ?? side }, uniforms: this.u, vertexShader: GLASS_VERT, fragmentShader: GLASS_FRAG }));
      m.renderOrder = back ? 4 : 6;
      this.glass.add(m);
    }
    this.group.add(this.glass);
    this.body = new THREE.Group();                                 // the hamster itself: turns, leans, squashes
    this.group.add(this.body);
    this.trimReady = loadProp('ball_trim').then((p) => this.addTrim(p, tint, ghost));

    if (ghost) {
      const h = new Hamster(COATS[look.coat] || COATS.cream, 1), m = new THREE.MeshBasicMaterial({ color: tint, transparent: true, opacity: 0.34, depthWrite: false });
      h.group.traverse((o) => { if (o.isMesh) { o.material = m; o.castShadow = false; } });
      this.hamster = h;
      this.body.add(h.group);
    } else {
      const h = (this.hamster = new Hamster(COATS[look.coat] || COATS.ginger, stage.settings.quality === 'low' ? 10 : 18)), seen = new Set();
      h.group.traverse((o) => {
        if (!o.isMesh) return;
        o.castShadow = false;                                      // the ball below does it: 18 layers of fur would be a waste
        o.receiveShadow = true;
        if (o.material.isMeshStandardMaterial && !seen.has(o.material)) seen.add(movingMaterial(o.material, this.lamp));
      });
      this.body.add(h.group);
      if (look.wear) loadProp(look.wear).then((p) => {
        if (!p) return;
        const hat = new THREE.Mesh(p.geometry, movingMaterial(p.material.clone(), this.lamp));
        hat.receiveShadow = true;
        h.group.add(hat);
      });
      const dark = new THREE.Mesh(shade, new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }));
      dark.castShadow = true;
      this.group.add(dark);
      // seen through whatever stands in front
      const xray = new THREE.Mesh(sphere, new THREE.MeshBasicMaterial({ color: tint, transparent: true, opacity: 0.42, depthWrite: false, depthFunc: THREE.GreaterDepth, toneMapped: false }));
      xray.renderOrder = 3;
      this.group.add(xray);
      this.pips = new THREE.Mesh(upright, new THREE.ShaderMaterial({ ...overlay, depthTest: false, uniforms: { uLoad: { value: new THREE.Vector2() }, uShow: { value: 0 }, uPulse: { value: 0 } }, vertexShader: UV_VERT, fragmentShader: PIPS_FRAG }));
      this.pips.scale.set(1.5, 0.35, 1);
      this.pips.renderOrder = 20;
      this.group.add(this.pips);
    }
    this.disc = new THREE.Mesh(flat, new THREE.ShaderMaterial({ ...overlay, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, uniforms: { uTint: { value: screen }, uDark: { value: 0 }, uFill: { value: 1 }, uReady: { value: 0 }, uRing: { value: ghost ? 0 : 1 } }, vertexShader: UV_VERT, fragmentShader: DISC_FRAG }));
    this.disc.scale.setScalar(1.7);
    this.disc.renderOrder = 1;
    this.under.add(this.disc);
    stage.actors.add(this.group, this.under);
    this.track = new Track();
    this.spin = new THREE.Quaternion();
    this.roll = this.yaw = this.lean = this.tilt = this.squash = this.squashV = this.flash = this.dizzy = 0;
    this.speed = 0;
    this.vx = this.vy = 0;
    this.first = true;
  }

  addTrim(prop, tint, ghost) {
    const mat = prop ? prop.material.clone() : new THREE.MeshStandardMaterial({ roughness: 0.4 });
    mat.color.copy(tint);
    if (ghost) Object.assign(mat, { transparent: true, opacity: 0.45, depthWrite: false });
    movingMaterial(mat, this.lamp);
    if (prop) this.glass.add(new THREE.Mesh(prop.geometry, mat));
    else for (const s of [-1, 1]) {
      const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.17, 0.03, 32).rotateZ(Math.PI / 2), mat), ring = new THREE.Mesh(new THREE.TorusGeometry(0.343, 0.018, 8, 56).rotateY(Math.PI / 2), mat);
      hub.position.x = s * 0.482;
      ring.position.x = s * 0.36;
      this.glass.add(hub, ring);
    }
  }

  tick(ball) { this.track.push(ball); }

  bump(amount) { this.squashV -= amount; }                         // landing, hits

  draw(dt, k, ball, map) {
    const t = this.track.at(k), gone = ball.respawn > 0;
    this.group.visible = this.under.visible = !gone;
    if (gone) return;
    put(this.group.position, t.x, t.y, t.z);
    const cam = this.stage.camera.position, at = this.group.position;
    // pose: looks at the camera (before and after a match); happy: hops with joy
    const sp = ball.speed, face = this.pose || this.happy ? Math.atan2(cam.x - at.x, cam.z - at.z) + Math.sin(performance.now() * 0.0016) * 0.35 : ball.face + Math.PI / 2, dizzy = ball.stun > 0;
    const turn = Math.atan2(Math.sin(face - this.yaw), Math.cos(face - this.yaw)), step = this.first ? 1 : ease(ball.dashing ? 40 : this.pose || this.happy ? 6 : 16, dt);
    this.yaw += turn * step;

    // The shell rolls like a wheel with the hamster facing forward; after a hit it tumbles freely.
    const fx = Math.sin(this.yaw), fz = Math.cos(this.yaw), forward = ball.vx * fx - ball.vy * fz;
    let rate = forward / BALL_R;
    if (ball.revving) rate = 8 + 46 * (1 - (ball.dash - DASH.GO - DASH.SKID) / DASH.REV);   // spinning on the spot before the dash
    this.roll = (this.roll + rate * dt) % (Math.PI * 2);
    if (dizzy) {
      W.set(-ball.vy, 0, -ball.vx);
      const w = W.length();
      if (w > 0.01) this.spin.premultiply(Q.setFromAxisAngle(W.divideScalar(w), (w / BALL_R) * dt));
      this.dizzy = 1;
    } else {
      this.dizzy = Math.max(0, this.dizzy - dt * 3);
      Q.setFromAxisAngle(UP, this.yaw).multiply(Q2.setFromAxisAngle(X, this.roll));
      this.spin.slerp(Q, this.first || !this.dizzy ? 1 : ease(10, dt));
    }
    this.glass.quaternion.copy(this.spin);

    // The hamster runs inside: leans into speeding up and curves, squashes when it lands.
    const ax = (ball.vx - this.vx) / Math.max(dt, 1e-3), ay = (ball.vy - this.vy) / Math.max(dt, 1e-3);
    this.vx = ball.vx;
    this.vy = ball.vy;
    const e = ease(8, dt), push = clamp((ax * fx - ay * fz) * 0.018, -0.4, 0.4) + (ball.revving ? 0.35 : ball.dashing ? 0.3 : 0);
    this.lean += ((ball.grounded ? push : clamp(-ball.vz * 0.05, -0.45, 0.45)) - this.lean) * e;
    this.tilt += (clamp(turn * 1.3, -0.45, 0.45) - this.tilt) * e;
    this.squashV += (-this.squash * 420 - this.squashV * 17) * Math.min(dt, 0.03);
    this.squash = clamp(this.squash + this.squashV * Math.min(dt, 0.03), -0.35, 0.3);
    const wob = dizzy ? Math.sin(performance.now() * 0.03) * 0.3 : 0, shiver = ball.revving ? Math.sin(performance.now() * 0.09) * 0.03 : 0;
    this.body.rotation.set(this.lean, this.yaw + wob, this.tilt + wob * 0.5, 'YXZ');
    this.body.scale.set(1 - this.squash * 0.5, 1 + this.squash, 1 - this.squash * 0.5);
    const hop = this.happy ? Math.abs(Math.sin(performance.now() * 0.0075)) : 0;
    this.body.position.set(shiver, this.squash * 0.2 + hop * 0.13 - (this.happy ? 0.03 : 0), 0);
    if (this.happy) this.body.scale.y *= 0.94 + hop * 0.1;
    this.group.scale.setScalar(ball.dashing ? 1.04 : 1);
    this.speed += (Math.max(sp, ball.revving ? 9 : 0) - this.speed) * ease(12, dt);
    const load = ball.load;
    if (!this.ghost) this.hamster.detail(this.stage.renderer.domElement.height / (2 * Math.tan((this.stage.camera.fov * Math.PI) / 360) * cam.distanceTo(at)));
    this.hamster.update(dt, ball.grounded || ball.revving ? this.speed : this.speed * 0.5 + 2, load / CHEEKS);

    // Light, shadow below, dash ring
    const see = this.stage.lampAt(map, t.x, t.y, t.z);
    this.lamp.value += (see - this.lamp.value) * (this.first ? 1 : ease(14, dt));
    V.copy(this.stage.lamp.position).sub(this.group.position).normalize();
    this.u.uSun.value.copy(V);
    this.flash = Math.max(0, this.flash - dt * 5);
    this.u.uFlash.value = this.flash;
    const h = heightAt(map, t.x, t.y), up = t.z - BALL_R - h, d = this.disc.material.uniforms;
    this.under.visible = h > -100 && up > -0.6;
    if (this.under.visible) {
      const s = 0.4, gx = clamp((heightAt(map, t.x + s, t.y) - heightAt(map, t.x - s, t.y)) / (2 * s), -2, 2), gy = clamp((heightAt(map, t.x, t.y + s) - heightAt(map, t.x, t.y - s)) / (2 * s), -2, 2);
      put(this.under.position, t.x, t.y, h + 0.025);
      const steep = Math.abs(gx) + Math.abs(gy) > 0.75;            // an edge, not a ramp
      this.under.quaternion.setFromUnitVectors(UP, steep ? UP : V.set(-gx, 1, gy).normalize());
      d.uDark.value = (this.ghost ? 0.25 : 0.7) * clamp(1.15 - up * 0.28, 0.25, 1);
      const cd = ball.cooldown;
      d.uFill.value = cd > 0 ? 1 - cd / DASH.COOLDOWN : 1;
      if (cd > 0) this.wasCooling = true;
      else if (this.wasCooling) { this.wasCooling = false; d.uReady.value = 1; }
      d.uReady.value = Math.max(0, d.uReady.value - dt * 2);
    }
    if (this.pips) {
      const p = this.pips.material.uniforms, full = load >= CHEEKS;
      p.uLoad.value.set(ball.cheeks(SEED), ball.cheeks(BERRY));
      p.uShow.value += ((load > 0 ? 1 : 0) - p.uShow.value) * ease(10, dt);
      p.uPulse.value = full ? 0.5 + 0.5 * Math.sin(performance.now() * 0.012) : 0;
      this.pips.visible = p.uShow.value > 0.02;
      this.pips.quaternion.copy(this.stage.camera.quaternion);
      this.pips.position.set(0, 0.62, 0).add(V.set(0, 0.28, 0).applyQuaternion(this.stage.camera.quaternion));
    }
    this.first = false;
  }

  dispose() {
    release(this.stage.actors, this.group, this.under);
  }
}

// ----------------------------------------------------------------------------------------------------------------- food
// Many copies of one model, each lit by the lamp or not, with a cream paper-cut outline so that they stand out anywhere.
class Swarm {
  constructor(stage, model, count, outline) {
    this.stage = stage;
    const g = model.geometry.clone(), m = model.material.clone();
    g.userData = {};
    this.lamps = new THREE.InstancedBufferAttribute(new Float32Array(count).fill(1), 1);
    g.setAttribute('aLamp', this.lamps);
    m.onBeforeCompile = (s) => {
      s.vertexShader = s.vertexShader.replace('#include <common>', 'attribute float aLamp; varying float vLamp;\n#include <common>').replace('#include <uv_vertex>', '#include <uv_vertex>\n vLamp = aLamp;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', 'varying float vLamp;\n#include <common>').replace('#include <lights_fragment_begin>', '#include <lights_fragment_begin>\n reflectedLight.directDiffuse *= vLamp; reflectedLight.directSpecular *= vLamp;');
    };
    m.customProgramCacheKey = () => 'swarm';
    this.mesh = new THREE.InstancedMesh(g, m, count);
    this.mesh.castShadow = this.mesh.receiveShadow = true;
    this.mesh.frustumCulled = false;
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    stage.actors.add(this.mesh);
    if (outline) {
      const o = new THREE.MeshBasicMaterial({ color: outline, side: THREE.BackSide, toneMapped: false });
      o.onBeforeCompile = (s) => (s.vertexShader = s.vertexShader.replace('#include <project_vertex>', `
        vec4 mvPosition = viewMatrix * modelMatrix * instanceMatrix * vec4( transformed, 1.0 );
        vec3 on = normalize( mat3( viewMatrix ) * mat3( modelMatrix ) * mat3( instanceMatrix ) * normal );
        mvPosition.xyz += on * -mvPosition.z * 0.0017 * step( 0.001, length( instanceMatrix[ 0 ] ) );
        gl_Position = projectionMatrix * mvPosition;`));             // the same width on the screen at any distance
      o.customProgramCacheKey = () => 'outline';
      this.edge = new THREE.InstancedMesh(model.geometry, o, count);
      this.edge.instanceMatrix = this.mesh.instanceMatrix;
      this.edge.frustumCulled = false;
      stage.actors.add(this.edge);
    }
  }
  set(i, x, y, z, turn, tilt, size, lamp) {
    M.compose(put(V, x, y, z), Q.setFromAxisAngle(UP, turn).multiply(Q2.setFromAxisAngle(X, tilt)), S.setScalar(size));
    this.mesh.setMatrixAt(i, M);
    this.lamps.array[i] = lamp;
  }
  done(n) {
    this.mesh.count = n;
    if (this.edge) this.edge.count = n;
    this.mesh.instanceMatrix.needsUpdate = this.lamps.needsUpdate = true;
  }
  dispose() {
    release(this.stage.actors, this.mesh, this.edge);
  }
}

const noise = (k) => { const s = Math.sin(k * 127.1 + 11.7) * 43758.5453; return s - Math.floor(s); };
const back = (t) => 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2;   // eases out with a little overshoot

export class Food {
  constructor(stage, models, game) {
    this.stage = stage;
    this.map = game.stage.mapIndex;
    this.swarm = [new Swarm(stage, models.seed, 48 + 48, '#f6ebd3'), new Swarm(stage, models.berry, 48 + 16, '#f6ebd3')];
    this.marks = new THREE.InstancedMesh(flat, new THREE.ShaderMaterial({ ...overlay, vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4( position, 1.0 ); }',
      fragmentShader: 'varying vec2 vUv; void main() { float r = length( vUv * 2.0 - 1.0 ), w = fwidth( r ), a = 0.55 * ( 1.0 - smoothstep( 0.35, 0.95, r ) ) + 0.5 * ( 1.0 - smoothstep( 0.03, 0.03 + w, abs( r - 0.9 ) ) ); gl_FragColor = vec4( vec3( 0.96, 0.9, 0.78 ) * 0.5 * smoothstep( 0.8, 0.86, r ) * a, a ); }' }), 48);
    this.marks.frustumCulled = false;
    this.marks.renderOrder = 1;
    stage.actors.add(this.marks);
    this.slot = Array.from({ length: 48 }, () => ({ kind: -1, total: 1, lamp: 1, born: 0, turn: 0 }));
    this.flying = [];                                              // eaten just now, on their way into the ball
    this.time = 0;
    this.pantry = [];                                              // [{ kind, x, y, z, born }] stored things, shown in the nests
  }

  tick(game) {
    game.items.forEach((it, i) => {
      const s = this.slot[i], k = it.kind;
      if (k !== s.kind || (k >= 0 && (Math.abs(it.x - s.x) > 0.01 || Math.abs(it.y - s.y) > 0.01))) {
        Object.assign(s, { kind: k, total: Math.max(1, it.wake), x: it.x, y: it.y, z: it.z, turn: noise(i + it.x * 3.1) * 6.28, born: this.time, fall: Math.abs(it.fromX - it.x) + Math.abs(it.fromY - it.y) < 0.01 });
        s.lamp = k >= 0 ? this.stage.lampAt(this.map, it.x, it.y, it.z + 0.15) : 0;
      }
      s.wake = it.wake;
    });
  }

  // Something was picked up: it hops into the cheeks.
  grab(kind, x, y, z, actor) { this.flying.push({ kind, x, y, z, actor, t: 0 }); }

  store(kind, x, y, z) { this.pantry.push({ kind, x, y, z, born: this.time }); }

  draw(dt, alpha, game) {
    this.time += dt;
    const n = [0, 0];
    let marks = 0;
    game.items.forEach((it, i) => {
      const s = this.slot[i];
      if (s.kind < 0 || s.kind > 1) return;
      let x = it.x, y = it.y, z = it.z, size = 1, tilt = 0, turn = s.turn;
      const w = Math.max(0, it.wake - alpha);
      if (w > 0) {
        const p = 1 - w / s.total;
        if (it.perch) size = back(clamp(p, 0, 1));                 // berries grow
        else if (s.fall) {                                         // new seeds rain down after their shadow
          const t = Math.max(0, 51 - w) / 60, h = 9 - 12.5 * t * t;
          if (w > 51) size = 0;
          z += h;
          tilt = h * 1.7;
          turn += h;
          M.compose(put(V, it.x, it.y, it.z + 0.03), Q.identity(), S.setScalar(0.5 + 0.55 * p));
          this.marks.setMatrixAt(marks++, M);
        } else {                                                   // spilled ones fly in an arc
          x = lerp(it.fromX, it.x, p);
          y = lerp(it.fromY, it.y, p);
          z = lerp(it.fromZ, it.z, p) + 6 * p * (1 - p);
          tilt = p * 9;
        }
      } else if (s.fall || !it.perch) {
        const t = s.landed === undefined || s.wakeWas > 0 ? ((s.landed = this.time), 0) : this.time - s.landed;
        z += Math.max(0, Math.sin(Math.min(t * 11, Math.PI))) * 0.16 * (t < 0.3 ? 1 : 0);
      }
      s.wakeWas = w;
      if (it.perch) turn += this.time * 0.5;
      this.swarm[s.kind].set(n[s.kind]++, x, y, z, turn, tilt, size * (s.kind === SEED ? 1.12 : 1), s.lamp);
    });
    this.flying = this.flying.filter((f) => {
      f.t += dt * 7;
      if (f.t >= 1) return false;
      const a = f.actor.track, t = f.t;
      this.swarm[f.kind].set(n[f.kind]++, lerp(f.x, a.x, t), lerp(f.y, a.y, t), lerp(f.z, a.z, t) + Math.sin(t * Math.PI) * 0.35, t * 5, t * 7, 1.1 - t * 0.6, 1);
      return true;
    });
    this.pantry.forEach((p, i) => {
      if (p.kind > 1 || n[p.kind] >= 90) return;
      const t = Math.min(1, (this.time - p.born) * 3.2);
      this.swarm[p.kind].set(n[p.kind]++, p.x, p.y, p.z + (1 - t) * (1 - t) * 1.2, noise(i) * 6.28, noise(i + 9) * 0.7 - 0.2, back(Math.max(0.05, t)) * 0.95, 0.85);
    });
    this.swarm.forEach((w, k) => w.done(n[k]));
    this.marks.count = marks;
    this.marks.instanceMatrix.needsUpdate = true;
  }

  dispose() {
    this.swarm.forEach((s) => s.dispose());
    release(this.stage.actors, this.marks);
  }
}

// --------------------------------------------------------------------------------------------------------------- walnut
export class Walnut {
  constructor(stage, model) {
    this.stage = stage;
    this.lamp = { value: 1 };
    this.group = new THREE.Group();
    this.mesh = new THREE.Mesh(model.geometry, movingMaterial(model.material.clone(), this.lamp));
    this.mesh.castShadow = this.mesh.receiveShadow = true;
    const edge = new THREE.Mesh(model.geometry, new THREE.MeshBasicMaterial({ color: '#f6ebd3', side: THREE.BackSide, toneMapped: false }));
    edge.scale.setScalar(1.045);
    const xray = new THREE.Mesh(new THREE.SphereGeometry(NUT_R * 0.98, 32, 20), new THREE.MeshBasicMaterial({ color: '#f2c250', transparent: true, opacity: 0.35, depthWrite: false, depthFunc: THREE.GreaterDepth, toneMapped: false }));
    xray.renderOrder = 3;
    this.mesh.add(edge);
    this.disc = new THREE.Mesh(flat, new THREE.ShaderMaterial({ ...overlay, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, uniforms: { uTint: { value: srgb('#f2c250') }, uDark: { value: 0.6 }, uFill: { value: 1 }, uReady: { value: 0 }, uRing: { value: 0 } }, vertexShader: UV_VERT, fragmentShader: DISC_FRAG }));
    this.disc.scale.setScalar(2.4);
    this.disc.renderOrder = 1;
    this.group.add(this.mesh, xray);
    stage.actors.add(this.group, this.disc);
    this.track = new Track();
    this.size = 0;
  }
  tick(nut) { this.track.push(nut); }
  draw(dt, alpha, nut, map) {
    const t = this.track.at(alpha);
    this.size += ((nut.live ? 1 : 0) - this.size) * (nut.live ? ease(9, dt) : 1);
    this.group.visible = this.disc.visible = this.size > 0.01;
    if (!this.group.visible) return;
    put(this.group.position, t.x, t.y, t.z);
    this.group.scale.setScalar(this.size);
    W.set(-nut.vy, 0, -nut.vx);
    const w = W.length();
    if (w > 0.01) this.mesh.quaternion.premultiply(Q.setFromAxisAngle(W.divideScalar(w), (w / NUT_R) * dt)).normalize();
    this.lamp.value += (this.stage.lampAt(map, t.x, t.y, t.z + 0.2) - this.lamp.value) * ease(14, dt);
    const h = heightAt(map, t.x, t.y);
    this.disc.visible = h > -100;
    put(this.disc.position, t.x, t.y, h + 0.02);
  }
  dispose() { release(this.stage.actors, this.group, this.disc); }
}

// The walnut of a ghost: every hamster in a race pushes its own.
class GhostNut {
  constructor(stage, model, color) {
    this.stage = stage;
    this.mesh = new THREE.Mesh(model.geometry, new THREE.MeshBasicMaterial({ color: new THREE.Color(color).lerp(new THREE.Color(0xffffff), 0.45), map: model.material.map, transparent: true, opacity: 0.42, depthWrite: false }));
    stage.actors.add(this.mesh);
    this.track = new Track();
  }
  tick(nut) { this.track.push(nut); }
  draw(dt, alpha, nut) {
    this.mesh.visible = !!nut.live;
    const t = this.track.at(alpha);
    put(this.mesh.position, t.x, t.y, t.z);
    W.set(-nut.vy, 0, -nut.vx);
    const w = W.length();
    if (w > 0.01) this.mesh.quaternion.premultiply(Q.setFromAxisAngle(W.divideScalar(w), (w / NUT_R) * dt)).normalize();
  }
  dispose() { release(this.stage.actors, this.mesh); }
}

// -------------------------------------------------------------------------------------------------------------- pantries
// What has been stored piles up along the walls of the matchbox. When the nest is open for raids, a paper flag pops up.
export class Pantry {
  constructor(stage, info, side, models, color) {
    this.stage = stage;
    this.at = info.nests[side];
    this.dir = side ? -1 : 1;                                       // which way the box opens
    this.models = models;
    this.count = [0, 0, 0];
    this.items = [];                                                // for Food.pantry
    this.nuts = [];
    this.open = 0;
    this.flag = this.makeFlag(color);
    stage.actors.add(this.flag);
  }
  place(kind, k) {
    const [x, y, z] = this.at, d = this.dir;
    if (kind === SEED) return [x + d * (-1.93 + 0.27 * (k % 2) + 0.05 * noise(k)), y + (((k >> 1) % 5) - 2) * 0.36 + 0.09 * (noise(k + 5) - 0.5), z + 0.05 + 0.13 * Math.floor(k / 10)];
    if (kind === BERRY) return [x + d * (-0.85 + 0.52 * k), y + 1.72, z];
    return [x + d * -1.5, y + (k ? -1.5 : 1.5) * d, z + 0.52];
  }
  makeFlag(color) {
    const c = document.createElement('canvas'), g = c.getContext('2d'), o = new THREE.Group();
    c.width = 256; c.height = 128;
    g.fillStyle = '#f6ebd3'; g.fillRect(0, 0, 256, 128);
    g.strokeStyle = color; g.lineWidth = 12; g.strokeRect(10, 10, 236, 108);
    g.fillStyle = '#b8406a'; g.font = "800 74px Baloo, sans-serif"; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText('OPEN', 128, 70);
    const t = new THREE.CanvasTexture(c);
    t.userData = { mine: true };                                   // goes with the match, see release()
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 4;
    this.paper = new THREE.Mesh(new THREE.PlaneGeometry(1.7, 0.85, 10, 1), new THREE.MeshBasicMaterial({ map: t, side: THREE.DoubleSide, toneMapped: false }));
    this.paper.position.set(0.85, 1.9, 0);
    const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 2.4, 8), movingMaterial(new THREE.MeshStandardMaterial({ color: '#d8b27a', roughness: 0.8 })));
    pole.position.y = 1.15;
    pole.castShadow = this.paper.castShadow = true;
    o.add(this.paper, pole);
    put(o.position, this.at[0] + this.dir * -2.2, this.at[1] + 2.2, this.at[2]);
    return o;
  }
  set(ball, food, raider) {
    for (let k = 0; k < 3; k++) {
      const n = ball.stored(k);
      while (this.count[k] < n) {
        const p = this.place(k, this.count[k]++);
        if (k === NUT) {
          const m = new THREE.Mesh(this.models.walnut.geometry, movingMaterial(this.models.walnut.material.clone()));
          put(m.position, ...p);
          m.scale.setScalar(0.76);
          m.rotation.set(noise(n) * 6, noise(n + 3) * 6, 0);
          m.castShadow = true;
          this.stage.actors.add(m);
          this.nuts.push(m);
        } else {
          food.store(k, ...p);
          this.items.push(food.pantry.at(-1));
        }
      }
      while (this.count[k] > n) {                                   // raided
        this.count[k]--;
        if (k === NUT) release(this.stage.actors, this.nuts.pop());
        else {
          const i = this.items.findLastIndex((q) => q.kind === k);
          const [it] = this.items.splice(i, 1);
          food.pantry.splice(food.pantry.indexOf(it), 1);
          if (raider) food.grab(k, it.x, it.y, it.z, raider);         // into somebody else's cheeks
        }
      }
    }
  }
  draw(dt, open) {
    this.open += ((open ? 1 : 0) - this.open) * ease(open ? 9 : 14, dt);
    this.flag.visible = this.open > 0.02;
    if (!this.flag.visible) return;
    const t = performance.now() * 0.004, p = this.paper.geometry.attributes.position;
    this.flag.scale.setScalar(Math.max(0.01, back(clamp(this.open, 0.05, 1))));
    for (let i = 0; i < p.count; i++) p.setZ(i, Math.sin(t * 1.7 - (p.getX(i) + 0.85) * 3) * 0.09 * (p.getX(i) + 0.85));
    p.needsUpdate = true;
  }
  dispose() { release(this.stage.actors, this.flag, ...this.nuts); }
}

// ----------------------------------------------------------------------------------------------------------------- cat
// The head watches from behind the window sill; the paw hovers, freezes, slams.
const EYE_FRAG = `uniform vec3 uLook; uniform float uOpen, uWide, uGlow; varying vec3 vP;
void main() { vec3 p = normalize( vP ), f = normalize( uLook ), r = normalize( cross( vec3( 0.0, 1.0, 0.0 ), f ) ), u = cross( f, r );
  vec2 q = vec2( dot( p, r ), dot( p, u ) ); float d = length( q );
  float iris = 1.0 - smoothstep( 0.80, 0.86, d ), slit = 1.0 - smoothstep( 0.0, 0.035, length( vec2( q.x / uWide, q.y ) ) - 0.60 );
  vec3 c = mix( vec3( 0.98, 0.80, 0.28 ), vec3( 0.93, 0.55, 0.12 ), smoothstep( 0.25, 0.85, d ) );
  c = mix( vec3( 0.10, 0.08, 0.10 ), c, iris ) * uGlow; c = mix( c, vec3( 0.03, 0.02, 0.05 ), slit );
  c += ( 1.0 - smoothstep( 0.09, 0.12, length( q - vec2( -0.28, 0.34 ) ) ) ) * 0.9;
  float lid = abs( vP.y / length( vP ) ) - uOpen; c = mix( c, vec3( 0.11, 0.10, 0.13 ), smoothstep( -0.02, 0.02, lid ) );
  gl_FragColor = vec4( c, 1.0 ); }`;
export class Cat {
  constructor(stage, models, eyes) {
    this.stage = stage;
    const wall = stage.map.wall ?? 11;
    this.lamp = { value: 0.9 };
    this.paw = new THREE.Mesh(models.paw.geometry, movingMaterial(models.paw.material.clone(), this.lamp));
    this.paw.castShadow = true;
    this.paw.receiveShadow = false;
    this.paw.visible = false;
    this.head = new THREE.Group();
    const face = new THREE.Mesh(models.head.geometry, movingMaterial(models.head.material.clone(), { value: 1 }));
    this.head.add(face);
    this.eyes = eyes.eyes.map(([x, y, z]) => {
      const u = { uLook: { value: new THREE.Vector3(0, 0, 1) }, uOpen: { value: 1 }, uWide: { value: 0.3 }, uGlow: { value: 1 } };
      const m = new THREE.Mesh(new THREE.SphereGeometry(eyes.radius * 0.97, 32, 24), new THREE.ShaderMaterial({ uniforms: u, vertexShader: 'varying vec3 vP; void main() { vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }', fragmentShader: EYE_FRAG }));
      m.position.set(x, z, -y);
      this.head.add(m);
      return u;
    });
    this.home = new THREE.Vector3(0, -7, -(wall + 3.7));              // out of sight below the sill
    this.head.position.copy(this.home);
    this.marker = new THREE.Mesh(flat, new THREE.ShaderMaterial({ ...overlay, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, uniforms: { uK: { value: 0 }, uLock: { value: 0 }, uA: { value: 0 } }, vertexShader: UV_VERT, fragmentShader: `uniform float uK, uLock, uA; varying vec2 vUv;
      void main() { vec2 p = vUv * 2.0 - 1.0; float r = length( p ) * 1.12, w = fwidth( r ), t = atan( p.y, p.x );
        float edge = 1.0 - smoothstep( 0.035 - w, 0.035 + w, abs( r - 0.965 ) ), dashes = mix( step( 0.35, fract( t * 2.5465 + uK * 2.0 ) ), 1.0, uLock );
        float fill = ( 1.0 - smoothstep( 0.9, 1.0, r ) ) * mix( 0.22, 0.50, uLock ), closing = ( 1.0 - smoothstep( 0.02 - w, 0.02 + w, abs( r - ( 1.0 - uK ) * 0.95 ) ) ) * uLock;
        vec3 red = mix( vec3( 0.80, 0.30, 0.48 ), vec3( 1.0, 0.30, 0.38 ), uLock ); float line = max( edge * dashes, closing * 0.8 );
        gl_FragColor = vec4( red * line + vec3( 0.06, 0.01, 0.08 ) * fill * ( 1.0 - line ), max( line, fill ) ) * uA; }` }));
    this.marker.scale.setScalar(CAT.R * 2 * 1.12);
    this.marker.renderOrder = 2;
    stage.actors.add(this.paw, this.head, this.marker);
    this.pos = new THREE.Vector3();
    this.height = 14;
    this.mood = 0;                                                  // 0 away, 1 watching
    this.rest = 0;
    this.blink = 3;
    this.time = 0;
  }

  slam(hit) { this.down = 0.45; this.height = 0; this.pleased = hit ? 2.5 : 0; }

  // look: where the eyes go (three.js coordinates)
  draw(dt, alpha, cat, look) {
    this.time += dt;
    const active = cat.phase !== CAT.REST, lock = cat.phase === CAT.LOCKED, m = this.marker.material.uniforms;
    let height = 14, k = 0;
    if (active) {
      k = lock ? 1 - (cat.t - alpha) / CAT.LOCK : 1 - (cat.t - alpha) / CAT.AIM;
      put(V, cat.x, cat.y, cat.z);
      if (this.pawAway) this.pos.copy(V);
      this.pawAway = false;
      this.pos.lerp(V, lock ? 1 : ease(20, dt));
      height = lock ? lerp(5.2, 6.4, smoothstep(k, 0, 0.8)) * (1 - smoothstep(k, 0.86, 1) ** 2) : lerp(11, 5.2, smoothstep(k, 0, 0.7));
      this.rest = 0.6;
    }
    if (this.down > 0) { this.down -= dt; height = 0; }
    else if (!active) { this.rest -= dt; if (this.height > 13) this.pawAway = true; }
    this.height += (height - this.height) * ease(lock || this.down > 0 ? 60 : 6, dt);
    this.paw.visible = active || this.height < 13;
    const sway = active && !lock ? Math.sin(this.time * 5) * 0.25 : lock ? Math.sin(this.time * 40) * 0.04 * k : 0;
    this.paw.position.set(this.pos.x + sway, this.pos.y + Math.max(0, this.height), this.pos.z - this.height * 0.25);
    this.paw.rotation.x = -clamp(this.height * 0.07, 0, 0.42);
    const squash = this.down > 0 ? 1 - 0.12 * smoothstep(this.down, 0.2, 0.45) : 1;
    this.paw.scale.set(2 - squash, squash, 2 - squash);
    this.marker.position.copy(this.pos).y += 0.04;
    m.uK.value = clamp(k, 0, 1);
    m.uLock.value += ((lock ? 1 : 0) - m.uLock.value) * ease(20, dt);
    m.uA.value += ((active ? 1 : 0) - m.uA.value) * ease(active ? 10 : 16, dt);
    this.marker.visible = m.uA.value > 0.02;

    // The head rises when it gets interested, and gives itself time to sink again.
    const want = active || this.down > 0 || this.pleased > 0 ? 1 : 0;
    this.pleased = Math.max(0, (this.pleased || 0) - dt);
    this.mood += (want - this.mood) * ease(want ? 2.6 : 1.1, dt);
    const s = this.mood * this.mood * (3 - 2 * this.mood);
    this.head.visible = s > 0.01;
    this.head.position.set(this.home.x + (clamp(this.pos.x, -6, 6) - this.home.x) * 0.5, lerp(this.home.y, 2.3, s) + Math.sin(this.time * 1.4) * 0.08, this.home.z);
    this.head.rotation.set(0.12 + (lock ? 0.06 : 0), clamp((look.x - this.head.position.x) * 0.03, -0.4, 0.4), Math.sin(this.time * 0.8) * 0.03);
    this.blink -= dt;
    if (this.blink < -0.16) this.blink = 1.5 + Math.random() * 4;
    const lid = this.blink < 0 ? Math.abs(this.blink + 0.08) / 0.08 : 1;
    this.head.updateMatrixWorld();
    for (const [i, u] of this.eyes.entries()) {
      W.copy(look);
      this.head.children[i + 1].worldToLocal(W);
      u.uLook.value.copy(W.normalize());
      u.uOpen.value = (this.pleased > 0 ? 0.28 : lock ? 0.62 : 0.86) * lid;
      u.uWide.value += ((lock ? 0.62 : 0.26) - u.uWide.value) * ease(8, dt);   // the pupils widen just before it strikes
    }
  }
  dispose() { release(this.stage.actors, this.paw, this.head, this.marker); }
}

// ----------------------------------------------------------------------------------------------------------------- show
// One match on the stage. looks: one per side; ghosts: [{ match, look, player: index in that match }] see-through extra hamsters of other games.
let catEyes;
export class Show {
  static async create(stage, match, looks, ghosts = [], fx = null) {
    const need = ['seed', 'berry', 'walnut', 'cat_paw', 'cat_head'];
    const [seed, berry, walnut, paw, head] = await Promise.all(need.map(loadProp));
    const eyes = match.game.stage.cat ? await (catEyes ??= fetch('assets/props/cat_head.json').then((r) => r.json())) : null;
    return new Show(stage, match, looks, ghosts, fx, { seed, berry, walnut, paw, head }, eyes);
  }
  constructor(stage, match, looks, ghosts, fx, models, eyes) {
    this.stage = stage;
    this.match = match;
    this.fx = fx;
    const g = match.game, st = g.stage;
    this.map = st.mapIndex;
    this.hamsters = g.balls.map((b, i) => new HamsterActor(stage, looks[i], { side: i }));
    this.ghosts = ghosts.map((q) => ({ ...q, player: q.player ?? 0, actor: new HamsterActor(stage, q.look, { ghost: true }), nut: st.lying[NUT] ? new GhostNut(stage, models.walnut, q.look.color) : null }));
    this.food = new Food(stage, models, g);
    this.walnut = st.lying[NUT] ? new Walnut(stage, models.walnut) : null;
    this.pantries = st.touch ? [] : g.balls.map((b, i) => new Pantry(stage, stage.map, i, models, looks[i].color));
    this.cat = eyes ? new Cat(stage, models, eyes) : null;
    this.look = new THREE.Vector3(0, 1, 4);
    this.tick([]);
  }

  // After every engine tick
  tick(events) {
    const g = this.match.game;
    g.balls.forEach((b, i) => this.hamsters[i].tick(b));
    for (const q of this.ghosts) { q.actor.tick(q.match.game.balls[q.player]); q.nut?.tick(q.match.game.nut); }
    this.food.tick(g);
    this.walnut?.tick(g.nut);
    this.pantries.forEach((p, i) => p.set(g.balls[i], this.food, this.hamsters[1 - i]));
    for (const e of events) this.react(e);
  }

  react(e) {
    const h = this.hamsters[e.who], fx = this.fx;
    if (e.type === 'GRAB') this.food.grab(e.n, e.x, e.y, e.z, h);
    else if (e.type === 'LAND') h.bump(clamp(e.n * 0.045, 0.6, 4));
    else if (e.type === 'JUMP') h.bump(-2.2);
    else if (e.type === 'BOING') { h.bump(-5); this.stage.wobble(e.x, e.y); }
    else if (e.type === 'RAM' || e.type === 'NUT_HIT' || e.type === 'CAT_HIT') { const v = this.hamsters[e.type === 'RAM' ? 1 - e.who : e.who]; if (v && e.type !== 'NUT_HIT') v.flash = 1; }
    else if (e.type === 'CLASH') this.hamsters.forEach((q) => (q.flash = 0.8));
    else if (e.type === 'CAT_SLAM') this.cat?.slam(events_hit(this.match.game));
    fx?.event(e, this);
  }

  draw(dt, alpha) {
    const g = this.match.game;
    g.balls.forEach((b, i) => this.hamsters[i].draw(dt, alpha, b, this.map));
    for (const q of this.ghosts) {
      const a = q.match.game.done ? 1 : alpha;
      q.actor.draw(dt, a, q.match.game.balls[q.player], this.map);
      q.nut?.draw(dt, a, q.match.game.nut);
    }
    this.food.draw(dt, alpha, g);
    this.walnut?.draw(dt, alpha, g.nut, this.map);
    this.pantries.forEach((p, i) => p.draw(dt, g.balls[i].open));
    if (this.cat) {
      const c = g.cat, who = c.phase !== CAT.REST && c.target >= 0 ? c.target : 0;
      this.look.lerp(this.hamsters[who].group.position, ease(6, dt));
      this.cat.draw(dt, alpha, c, this.look);
      this.stage.rig.cat = this.cat.mood;
    }
    this.fx?.draw(dt, this);
  }

  // For the camera: smoothed positions, the one to follow first
  people(first = 0) {
    const g = this.match.game, one = (i) => { const t = this.hamsters[i].track, b = g.balls[i]; return { x: t.x, y: t.y, z: Math.max(t.z, 0.4), vx: b.vx, vy: b.vy, face: b.face }; };
    return g.balls.length > 1 ? [one(first), one(1 - first)] : [one(0)];
  }

  dispose() {
    for (const a of [...this.hamsters, ...this.ghosts.flatMap((q) => [q.actor, q.nut]), this.food, this.walnut, ...this.pantries, this.cat]) a?.dispose();
    this.fx?.clear();
    this.stage.rig.cat = 0;
  }
}
const events_hit = (game) => game.events().some((e) => e.type === 'CAT_HIT');
