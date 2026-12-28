// The 3D view: renderer, light, maps, camera. The engine's x right, y away, z up become three.js x, z, -y.
//
// Light: everything that stands still has its light baked (art/bake_map.py): bounced lamp light, soft shadows, window light.
// The lamp itself is a real spot light, so bumps and gloss react to it. Things that move are lit by the same lamp, throw
// real-time shadows, and ask the engine's height map whether something stands between them and the lamp.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { heightAt } from './engine.js';

export const put = (v, x, y, z) => v.set(x, z, -y);
const clamp = THREE.MathUtils.clamp, smooth = THREE.MathUtils.smoothstep, lerp = THREE.MathUtils.lerp;
export const ease = (rate, dt) => 1 - Math.exp(-rate * dt);      // share of the way to go this frame, the same at any frame rate

const loader = new GLTFLoader(), props = new Map(), textures = new THREE.TextureLoader();
export function loadProp(name) {                                  // -> { geometry, material } or null
  if (!props.has(name))
    props.set(name, loader.loadAsync(`assets/props/${name}.glb`).then((g) => {
      let mesh;
      g.scene.updateMatrixWorld(true);
      g.scene.traverse((o) => { if (o.isMesh && !mesh) mesh = o; });
      if (!mesh.matrixWorld.equals(new THREE.Matrix4())) mesh.geometry.applyMatrix4(mesh.matrixWorld);
      mesh.geometry.userData = { shared: true };                   // see release()
      return { geometry: mesh.geometry, material: mesh.material, scene: g.scene };
    }).catch(() => (console.warn('missing model: ' + name), null)));
  return props.get(name);
}

// Takes things off the stage and frees the graphics memory that only they used. Models that others use as well stay loaded.
export function release(parent, ...things) {
  for (const t of things.flat()) {
    if (!t) continue;
    parent.remove(t);
    t.traverse((o) => {
      if (!o.isMesh) return;
      if (o.isInstancedMesh) o.dispose();
      for (const m of [o.material].flat()) { if (m.map?.userData.mine) m.map.dispose(); m.dispose(); }
      if (!o.geometry.userData.shared) o.geometry.dispose();
    });
  }
}

// Shared by all materials of the current map
const U = {
  tLightA: { value: null }, tLightB: { value: null }, uScale: { value: new THREE.Vector3() },
  uSky: { value: new THREE.Color() }, uBeam: { value: new THREE.Color() }, uDawn: { value: 0 },
};

const MAPS_CHUNK = THREE.ShaderChunk.lights_fragment_maps;
const NO_IBL_DIFFUSE = MAPS_CHUNK.replace('irradiance += getIBLIrradiance( geometryNormal );', '');
if (NO_IBL_DIFFUSE === MAPS_CHUNK) throw new Error('three.js changed: lights_fragment_maps');

const FADES = { back_wall: 'gl_FragColor.rgb = mix( gl_FragColor.rgb, uNight, max( smoothstep( 19.0, 29.0, abs( vWall.x ) ), smoothstep( -1.5, -13.0, vWall.y ) ) );',
  stool: 'gl_FragColor.a = smoothstep( -13.0, -3.0, vWall.y );', post: 'gl_FragColor.a = smoothstep( -12.0, -2.5, vWall.y );' };
const LEVEL = new Set(['tray', 'tin_lid', 'cutting_board', 'game_board', 'shelf_board', 'sill', 'desk_top']);
const NIGHT = '#0f1226';                                          // the darkness around everything

// fade: the wall and what stands below the small boards dissolve towards their ends, so that nobody sees where they stop
function bakedMaterial(src, fade, matt) {
  const m = src.clone();
  m.side = THREE.FrontSide;
  m.dithering = true;
  m.envMapIntensity = 0.5;
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, U);
    s.vertexShader = s.vertexShader.replace('#include <common>', 'attribute vec4 aLight; varying vec2 vLuv;\n#include <common>')
      .replace('#include <uv_vertex>', '#include <uv_vertex>\n vLuv = aLight.xy + uv * aLight.zw;');
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', 'uniform sampler2D tLightA, tLightB; uniform vec3 uScale, uSky, uBeam; varying vec2 vLuv;\n#include <common>')
      .replace('#include <lights_fragment_begin>', `#include <lights_fragment_begin>
        vec3 bakedA = texture2D( tLightA, vLuv ).rgb, bakedB = texture2D( tLightB, vLuv ).rgb;
        bakedA *= bakedA; bakedB.gb *= bakedB.gb;
        reflectedLight.directDiffuse *= bakedB.r;
        reflectedLight.directSpecular *= bakedB.r;
        irradiance += PI * ( bakedA * uScale.x + bakedB.g * uScale.y * uSky + bakedB.b * uScale.z * uBeam );`)
      .replace('#include <lights_fragment_maps>', NO_IBL_DIFFUSE.replace(/radiance \+= iblRadiance;/, 'radiance += iblRadiance * clamp( dot( irradiance, vec3( 0.6 ) ), 0.12, 1.0 );'));   // no gloss in dark corners
  };
  if (matt) {                                                      // big level surfaces would show the lamp's reflection as a blinding patch
    const inner = m.onBeforeCompile;
    m.onBeforeCompile = (s) => { inner(s); s.fragmentShader = s.fragmentShader.replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n roughnessFactor = max( roughnessFactor, 0.62 );'); };
  }
  if (fade) {
    m.transparent = fade.includes('.a =');
    const inner = m.onBeforeCompile;
    m.onBeforeCompile = (s) => {
      inner(s);
      s.uniforms.uNight = { value: new THREE.Color(NIGHT).convertLinearToSRGB() };
      s.vertexShader = s.vertexShader.replace('#include <common>', 'varying vec2 vWall;\n#include <common>').replace('#include <begin_vertex>', '#include <begin_vertex>\n vWall = position.xy;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', 'varying vec2 vWall; uniform vec3 uNight;\n#include <common>')
        .replace('#include <dithering_fragment>', fade + '\n#include <dithering_fragment>');
    };
  }
  m.customProgramCacheKey = () => 'baked' + (fade || '') + (matt ? '-matt' : '');
  return m;
}

// Light from the viewer's side for everything that moves: the lamp stands behind them, their faces would be dark.
export const FILL = { value: 1 };
// For everything that moves. uLamp: how much of the lamp reaches it (see Stage3D.lampAt).
export function movingMaterial(m, lamp = { value: 1 }, key = 'moving') {
  const before = m.onBeforeCompile, k = m.customProgramCacheKey;
  m.userData.lamp = lamp;
  m.onBeforeCompile = (s, r) => {
    before?.call(m, s, r);
    s.uniforms.uLamp = lamp;
    s.uniforms.uFill = FILL;
    s.fragmentShader = s.fragmentShader.replace('#include <common>', 'uniform float uLamp, uFill;\n#include <common>')
      .replace('#include <lights_fragment_begin>', '#include <lights_fragment_begin>\n reflectedLight.directDiffuse *= uLamp; reflectedLight.directSpecular *= uLamp;\n irradiance += uFill * vec3( 0.80, 0.72, 0.70 ) * ( 0.25 + 0.75 * max( 0.0, dot( normal, normalize( vViewPosition ) ) ) );');
  };
  m.customProgramCacheKey = () => key + (k ? k.call(m) : '');
  return m;
}

export class Stage3D {
  constructor(canvas, settings = {}) {
    this.settings = settings;
    const r = (this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', stencil: false }));
    r.toneMapping = THREE.NeutralToneMapping;
    r.toneMappingExposure = 1;
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(NIGHT);
    this.room = new THREE.Group();                                 // the current map
    this.actors = new THREE.Group();                               // everything that moves
    this.scene.add(this.room, this.actors);
    this.camera = new THREE.PerspectiveCamera(40, 1, 0.5, 260);
    this.rig = new CameraRig(this.camera, settings);
    this.lamp = new THREE.SpotLight(0xffffff, 1, 0, 0.8, 0.4, 2);
    this.lamp.castShadow = true;
    this.lamp.shadow.mapSize.set(2048, 2048);
    this.lamp.shadow.camera.near = 4;
    this.lamp.shadow.camera.far = 60;
    this.lamp.shadow.radius = 3.2;
    this.lamp.shadow.bias = -0.0006;
    this.lamp.shadow.normalBias = 0.02;
    this.scene.add(this.lamp, this.lamp.target);
    this.scene.environment = this.makeReflections();
    this.maps = new Map();
    this.mix = { lamp: 1.8, bounce: 2, sky: 0.45, beam: 1.1, exposure: 1 };   // artistic balance on top of the baked values
    this.slow = 0;
    this.ratio = 1;
    this.resize();
    addEventListener('resize', () => this.resize());
  }

  // What glossy things mirror: a dark room, a warm lamp, the blue window.
  makeReflections() {
    const s = new THREE.Scene(), g = new THREE.PlaneGeometry(1, 1);
    s.background = new THREE.Color(0.030, 0.036, 0.075);
    const panel = (c, w, h, x, y, z) => {
      const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: new THREE.Color(...c), side: THREE.DoubleSide }));
      m.scale.set(w, h, 1);
      m.position.set(x, y, z);
      m.lookAt(0, 0, 0);
      s.add(m);
    };
    panel([15, 9, 4], 2.6, 2.6, -3.4, 7.2, -3.8);                  // lamp
    panel([0.55, 0.75, 1.35], 7, 4.5, 0, 3.4, -8);                 // window
    panel([0.10, 0.06, 0.045], 30, 30, 0, -6, 0);                  // the desk below
    panel([0.35, 0.24, 0.16], 9, 4, 3, 4, 9);                      // the room behind us, lit by the lamp
    const p = new THREE.PMREMGenerator(this.renderer), t = p.fromScene(s, 0.02).texture;
    p.dispose();
    return t;
  }

  resize() {
    const w = innerWidth, h = innerHeight, q = this.settings.quality;
    const best = Math.min(devicePixelRatio || 1, q === 'high' ? 2 : 1.6), least = 0.6;
    this.renderer.setPixelRatio(q === 'low' ? Math.min(best, 0.8) : clamp(best * this.ratio, least, best));
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
  }

  // Keeps the picture fluid on weak machines: fewer pixels when frames take too long.
  watchSpeed(ms) {
    if (this.settings.quality !== 'auto' && this.settings.quality !== undefined) return;
    this.pace = this.pace ? this.pace + (ms - this.pace) * 0.05 : ms;
    this.slow = this.pace > 19.5 ? this.slow + 1 : 0;
    if (this.slow > 45 && this.ratio > 0.55) {
      this.ratio *= 0.85;
      this.slow = 0;
      this.pace = 0;
      this.resize();
    }
  }

  // Everything a map needs, kept in memory once loaded.
  prepare(name) {
    if (!this.maps.has(name)) {
      const p = this.build(name);
      p.then((m) => (p.ready = m));
      this.maps.set(name, p);
    }
    return this.maps.get(name);
  }

  async build(name) {
    const info = await (await fetch(`assets/maps/${name}.json`)).json();
    const light = async (tag) => {
      const t = await textures.loadAsync(`assets/maps/${name}_${tag}.webp`);
      t.flipY = false;
      t.generateMipmaps = false;
      t.minFilter = THREE.LinearFilter;
      return t;
    };
    const kinds = new Map();
    for (const p of info.props) kinds.set(p.model, [...(kinds.get(p.model) || []), p]);
    const [a, b, ...models] = await Promise.all([light('a'), light('b'), ...[...kinds.keys()].map(loadProp)]);
    const group = new THREE.Group(), M = new THREE.Matrix4(), P = new THREE.Vector3();
    [...kinds].forEach(([kind, list], n) => {
      const model = models[n];
      if (!model) return;
      const g = model.geometry.clone(), light4 = new Float32Array(list.length * 4);
      const mesh = new THREE.InstancedMesh(g, (model.baked ??= bakedMaterial(model.material, FADES[kind], LEVEL.has(kind))), list.length);
      for (const t of [mesh.material.map, mesh.material.normalMap, mesh.material.roughnessMap]) if (t) t.anisotropy = 8;
      list.forEach((p, i) => {
        const q = p.rot;                                           // column-major 3x3
        M.set(q[0], q[3], q[6], 0, q[1], q[4], q[7], 0, q[2], q[5], q[8], 0, 0, 0, 0, 1).setPosition(put(P, ...p.at));
        mesh.setMatrixAt(i, M);
        light4.set(p.light, i * 4);
      });
      g.setAttribute('aLight', new THREE.InstancedBufferAttribute(light4, 4));
      mesh.receiveShadow = true;
      mesh.computeBoundingSphere();
      mesh.name = kind;
      group.add(mesh);
    });
    group.add(await this.surroundings(info));
    return { info, a, b, group };
  }

  // What lies beyond the play area: the sky behind the window, or the dark room far below.
  async surroundings(info) {
    const g = new THREE.Group();
    if (info.wall !== null) {
      const [night, dawn] = await Promise.all(['night', 'dawn'].map((n) => textures.loadAsync(`assets/sky_${n}.webp`)));
      night.colorSpace = dawn.colorSpace = THREE.SRGBColorSpace;
      const m = new THREE.MeshBasicMaterial({ map: night, toneMapped: false, fog: false });
      m.onBeforeCompile = (s) => {
        s.uniforms.uDawn = U.uDawn;
        s.uniforms.tDawn = { value: dawn };
        s.fragmentShader = s.fragmentShader.replace('#include <common>', 'uniform float uDawn; uniform sampler2D tDawn;\n#include <common>')
          .replace('#include <map_fragment>', 'diffuseColor = vec4( mix( texture2D( map, vMapUv ).rgb, texture2D( tDawn, vMapUv ).rgb, uDawn ), 1.0 );');
      };
      const w = 52, h = (w * night.image.height) / night.image.width, sky = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
      put(sky.position, 0, info.wall + 13, h / 2 - 7);
      sky.name = 'sky';
      g.add(sky);
    }
    const t = await textures.loadAsync('assets/room_floor.webp').catch(() => null);
    if (t) {
      t.colorSpace = THREE.SRGBColorSpace;
      const m = new THREE.MeshBasicMaterial({ map: t, toneMapped: false });
      m.onBeforeCompile = (s) => {
        s.uniforms.uNight = { value: new THREE.Color(NIGHT) };
        s.uniforms.uEnd = { value: info.wall ?? 90 };              // dark before it gets to the wall
        s.vertexShader = s.vertexShader.replace('#include <common>', 'varying vec2 vFloor;\n#include <common>').replace('#include <begin_vertex>', '#include <begin_vertex>\n vFloor = ( modelMatrix * vec4( position, 1.0 ) ).xz * vec2( 1.0, -1.0 );');
        s.fragmentShader = s.fragmentShader.replace('#include <common>', 'varying vec2 vFloor; uniform vec3 uNight; uniform float uEnd;\n#include <common>')
          .replace('#include <map_fragment>', `#include <map_fragment>
            float far = max( smoothstep( 0.55, 1.0, length( vMapUv * 2.0 - 1.0 ) ), smoothstep( uEnd - 6.0, uEnd + 7.0, vFloor.y ) );
            diffuseColor.rgb = mix( diffuseColor.rgb, uNight, max( far, smoothstep( 24.0, 60.0, abs( vFloor.x ) ) ) );`);
      };
      const floor = new THREE.Mesh(new THREE.PlaneGeometry(130, 130), m);
      floor.rotation.x = -Math.PI / 2;
      put(floor.position, 5, 44, -34);                             // the patch of moonlight shows below the front edge of the desk
      floor.name = 'floor';
      g.add(floor);
    }
    return g;
  }

  // Brings a map on stage.
  async load(name) {
    const map = await this.prepare(name), { info } = map, L = info.lamp;
    this.map = info;
    this.room.clear();
    this.room.add(map.group);
    U.tLightA.value = map.a;
    U.tLightB.value = map.b;
    this.light = info.light;
    const half = THREE.MathUtils.degToRad(L.angle / 2), c = Math.cos(half);
    this.lamp.color.setRGB(...L.color);
    this.lamp.angle = half;
    this.lamp.penumbra = 1 - Math.acos(c + (1 - c) * L.blend) / half;
    this.lamp.shadow.focus = 0.72;
    put(this.lamp.position, ...L.pos);
    put(this.lamp.target.position, ...L.target);
    this.lamp.target.updateMatrixWorld();
    this.rig.setMap(info);
    this.night(0);
  }

  // 0 = the match begins, 1 = sunrise. The light stays night-blue for the first half, then the morning comes.
  night(t) {
    const d = (this.dawn = smooth(t, 0.45, 1));
    U.uDawn.value = d;
    const { light, mix } = this;
    U.uScale.value.set(light.a * mix.bounce, light.sky * mix.sky, light.beam * mix.beam);
    this.lamp.intensity = (this.map.lamp.power / (4 * Math.PI)) * mix.lamp;
    this.renderer.toneMappingExposure = mix.exposure;
    U.uSky.value.setRGB(lerp(0.50, 1.10, d), lerp(0.66, 0.82, d), lerp(1.20, 0.95, d)).multiplyScalar(lerp(0.75, 1.25, d));
    U.uBeam.value.setRGB(lerp(0.22, 3.0, d), lerp(0.34, 1.45, d), lerp(0.75, 0.85, d));
    this.scene.environmentIntensity = lerp(1, 1.45, d);
  }

  // How much of the lamp reaches a point (engine coordinates): 0 behind something, 1 in the open, soft in between.
  lampAt(mapIndex, x, y, z) {
    const [lx, ly, lz] = this.map.lamp.pos, dx = lx - x, dy = ly - y, dz = lz - z;
    let open = 1;
    for (let k = 1; k <= 26; k++) {
      const t = k * 0.022, h = heightAt(mapIndex, x + dx * t, y + dy * t), clear = z + dz * t - h;
      open = Math.min(open, 0.5 + clear / (0.25 + 2.4 * t));
      if (open <= 0) return 0;
    }
    return open;
  }

  // Engine coordinates to CSS pixels
  toScreen(x, y, z, out = {}) {
    const v = put(this.v ??= new THREE.Vector3(), x, y, z).project(this.camera);
    out.x = (v.x * 0.5 + 0.5) * innerWidth;
    out.y = (0.5 - v.y * 0.5) * innerHeight;
    out.seen = v.z < 1 && Math.abs(v.x) < 1 && Math.abs(v.y) < 1;
    return out;
  }

  // A gumdrop someone just bounced off
  wobble(x, y) {
    const mesh = this.maps.get(this.map.name)?.ready?.group.getObjectByName('gumdrop');
    if (!mesh) return;
    const m = new THREE.Matrix4(), at = put(new THREE.Vector3(), x, y, 0);
    let best = -1, near = 4;
    for (let i = 0; i < mesh.count; i++) {
      mesh.getMatrixAt(i, m);
      const d = Math.hypot(m.elements[12] - at.x, m.elements[14] - at.z);
      if (d < near) (near = d), (best = i);
    }
    if (best < 0) return;
    mesh.getMatrixAt(best, m);
    this.jelly = [...(this.jelly || []).filter((j) => j.i !== best || j.mesh !== mesh), { mesh, i: best, home: this.jelly?.find((j) => j.i === best && j.mesh === mesh)?.home ?? m, t: 0 }];
  }

  // Draws everything once, hidden things too. Otherwise the graphics driver prepares each of them when it first appears, in the middle of a match.
  warmUp() {
    const hidden = [], outside = [];
    this.scene.traverse((o) => {
      if (!o.visible) { hidden.push(o); o.visible = true; }
      if (o.frustumCulled && o.isMesh) { outside.push(o); o.frustumCulled = false; }
    });
    this.renderer.render(this.scene, this.camera);
    hidden.forEach((o) => (o.visible = false));
    outside.forEach((o) => (o.frustumCulled = true));
  }

  render(dt = 0) {
    this.jelly = (this.jelly || []).filter((j) => {
      j.t += dt;
      const over = j.t > 0.9, a = over ? 0 : Math.sin(j.t * 26) * Math.exp(-j.t * 5) * -0.42, m = new THREE.Matrix4().makeScale(1 - a * 0.5, 1 + a, 1 - a * 0.5).premultiply(j.home);
      j.mesh.setMatrixAt(j.i, m);
      j.mesh.instanceMatrix.needsUpdate = true;
      return !over;
    });
    this.renderer.render(this.scene, this.camera);
  }
}

// ---------------------------------------------------------------------------------------------------------------- camera
// desk:  fixed direction, frames you and the rival; "up" on the keyboard is always away from you.
// chase: behind your hamster; "up" is where the camera looks.
// drift: slowly around the scene (title). orbit: turned with the mouse (replays). close: near one hamster (end of the match).
export class CameraRig {
  constructor(camera, settings) {
    this.camera = camera;
    this.settings = settings;
    this.mode = 'desk';
    this.at = new THREE.Vector3();
    this.goal = new THREE.Vector3();
    this.dist = 24;
    this.yaw = 0;                                                  // direction of view: 0 = away from the player's chair
    this.pitch = 0.72;
    this.trauma = 0;
    this.time = 0;
    this.punch = 0;
    this.turn = 0;
    this.cat = 0;                                                  // 0..1: the cat is watching, show the window
  }

  setMap(info) {
    const [x0, y0, x1, y1] = info.bounds;
    this.box = { x0, x1, y0, y1 };
    this.snap = true;
  }

  shake(amount) { if (this.settings.shake !== false) this.trauma = Math.min(1, this.trauma + amount); }

  // people: [{ x, y, z, vx, vy, face }], first the one to follow
  update(dt, people = []) {
    this.time += dt;
    const c = this.camera, me = people[0], foe = people[1], g = this.goal;
    let dist = 24, pitch = 0.72, yaw = 0, fov = 40, follow = 5;
    if (this.mode === 'desk' && me) {
      const tan = Math.tan((40 * Math.PI) / 360), b = this.box;
      let x = me.x + me.vx * 0.18, y = me.y + me.vy * 0.18, z = me.z * 0.6, wide = 11, deep = 9;
      if (foe) {
        x = x * 0.6 + foe.x * 0.4;
        y = y * 0.6 + foe.y * 0.4;
        wide = Math.abs(me.x - foe.x) * 1.2 + 8;                   // 1.2: the focus is not in the middle between the two
        deep = Math.abs(me.y - foe.y) * 1.2 + 8;
      }
      dist = clamp(Math.max(wide / (2 * tan * c.aspect), (deep * Math.sin(pitch)) / (2 * tan)), lerp(16, 28, this.cat), 30);
      const w = dist * tan * c.aspect * 0.62, d = dist * tan * 0.8;
      x = clamp(x, Math.min(0, b.x0 + w), Math.max(0, b.x1 - w));
      y = clamp(y, Math.min(-1, b.y0 + d * 0.9), Math.max(-1, b.y1 - d * 1.35));
      put(g, x, y + dist * 0.075 + this.cat * 1.2, z * 0.7);
    } else if (this.mode === 'chase' && me) {
      const sp = Math.hypot(me.vx, me.vy), want = Math.PI / 2 - Math.atan2(me.vy, me.vx);
      if (sp > 1.5) this.turn += Math.atan2(Math.sin(want - this.turn), Math.cos(want - this.turn)) * ease(1.1 * Math.min(1, sp / 5), dt);
      yaw = this.turn;
      dist = 9.5;
      pitch = 0.5;
      fov = 55;
      follow = 14;
      put(g, me.x + Math.sin(yaw) * 1.8, me.y + Math.cos(yaw) * 1.8, me.z + 0.5);
    } else if (this.mode === 'close' && me) {
      yaw = Math.sin(this.time * 0.35) * 0.4 + clamp(-me.x * 0.03, -0.4, 0.4);
      dist = 6.2;
      pitch = 0.42;
      follow = 3;
      put(g, me.x, me.y, me.z + 0.15);
    } else if (this.mode === 'orbit') {
      yaw = this.turn;
      pitch = this.tilt ?? 0.75;
      dist = this.zoom ?? 26;
      if (me && this.stick) put(g, me.x, me.y, me.z);
    } else if (this.mode === 'drift') {
      yaw = Math.sin(this.time * 0.07) * 0.32;
      pitch = 0.46 + Math.sin(this.time * 0.05) * 0.05;
      dist = 27 + Math.sin(this.time * 0.043) * 2.5;
      put(g, Math.sin(this.time * 0.031) * 3, 1.5, 2.2);
    }
    FILL.value += ((this.mode === 'close' ? 1.9 : 0.9) - FILL.value) * (this.snap ? 1 : ease(3, dt));
    const k = this.snap ? 1 : ease(follow, dt), s = this.snap ? 1 : ease(this.mode === 'desk' ? 1.6 : 4, dt);
    this.snap = false;
    this.at.lerp(g, k);
    this.dist += (dist - this.dist) * s;
    this.pitch += (pitch - this.pitch) * s;
    this.yaw += Math.atan2(Math.sin(yaw - this.yaw), Math.cos(yaw - this.yaw)) * (this.mode === 'chase' ? ease(10, dt) : s);
    this.punch *= Math.exp(-7 * dt);
    this.trauma = Math.max(0, this.trauma - dt * 1.7);
    const D = this.dist * (1 - this.punch), cp = Math.cos(this.pitch), q = this.trauma ** 2, t = this.time * 31;
    c.position.set(this.at.x - Math.sin(this.yaw) * cp * D, this.at.y + Math.sin(this.pitch) * D, this.at.z + Math.cos(this.yaw) * cp * D);
    c.lookAt(this.at);
    if (q > 0) {
      c.position.x += Math.sin(t) * q * 0.35;
      c.position.y += Math.sin(t * 1.31 + 1) * q * 0.35;
      c.rotateZ(Math.sin(t * 0.77 + 2) * q * 0.02);
    }
    if (Math.abs(c.fov - fov) > 0.01) {
      c.fov += (fov - c.fov) * s;
      c.updateProjectionMatrix();
    }
  }
}
