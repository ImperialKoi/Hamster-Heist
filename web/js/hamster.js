// The hamster: fur shells, coat colours, run cycle, stuffed cheeks.
// Model space (after glTF export): faces +z, y is up, the ball it lives in has radius 0.5 around the origin.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

export const COATS = {
  ginger: { fur: '#d98a3d', dark: '#9c5520', light: '#fdf3e2', skin: '#eba39a' },
  slate: { fur: '#7f8796', dark: '#3f4552', light: '#f1f3f7', skin: '#e2a3a3' },
  cocoa: { fur: '#6f4a35', dark: '#38231a', light: '#e6cdb0', skin: '#d6958c' },
  cream: { fur: '#efd6a6', dark: '#d3ae74', light: '#fffaf0', skin: '#f0b1a6' },
  soot: { fur: '#38343a', dark: '#17151a', light: '#d9d3cf', skin: '#b98a88' },
};

const STRAND_TEX = 256;
let strandTexture;

// Tileable map of hair strands: r = strand length at this point (0 between hairs), g = random shade per hair.
function strands() {
  if (strandTexture) return strandTexture;
  const n = STRAND_TEX, cells = 44, d = new Uint8Array(n * n * 4), s = n / cells;
  let seed = 7;
  const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);
  const px = [];
  for (let i = 0; i < cells * cells; i++) px.push([rnd() * 0.8 + 0.1, rnd() * 0.8 + 0.1, 0.55 + 0.45 * rnd(), rnd()]);
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      const cx = x / s, cy = y / s;
      let best = 0, tone = 0;
      for (let j = -1; j <= 1; j++)
        for (let i = -1; i <= 1; i++) {
          const gx = Math.floor(cx) + i, gy = Math.floor(cy) + j;
          const p = px[((gy + cells) % cells) * cells + ((gx + cells) % cells)];
          const r = Math.hypot(gx + p[0] - cx, gy + p[1] - cy) / 0.62;
          const h = p[2] * Math.max(0, 1 - r * r);
          if (h > best) (best = h), (tone = p[3]);
        }
      const k = (y * n + x) * 4;
      d[k] = best * 255;
      d[k + 1] = tone * 255;
      d[k + 3] = 255;
    }
  const t = new THREE.DataTexture(d, n, n);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return (strandTexture = t);
}

function furMaterial(coat, shells) {
  const m = new THREE.MeshStandardMaterial({ roughness: 0.92, metalness: 0 });
  const u = {
    uShells: { value: shells }, uLen: { value: 0.030 }, uStrands: { value: strands() }, uSway: { value: new THREE.Vector3() },
    uFur: { value: new THREE.Color(coat.fur) }, uDark: { value: new THREE.Color(coat.dark) },
    uLight: { value: new THREE.Color(coat.light) }, uSkin: { value: new THREE.Color(coat.skin) },
  };
  m.userData.u = u;
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, u);
    s.vertexShader = s.vertexShader
      .replace('#include <common>', `#include <common>
        attribute vec4 _mask;
        uniform float uShells, uLen; uniform vec3 uSway;
        varying float vH; varying vec3 vP, vN; varying vec4 vM;`)
      .replace('#include <morphtarget_vertex>', `#include <morphtarget_vertex>
        vH = uShells > 1.0 ? float(gl_InstanceID) / (uShells - 1.0) : 0.0;
        vP = position; vN = normal; vM = _mask;
        vec3 fn = normalize(objectNormal);
        vec3 comb = vec3(0.0, -0.45, -1.0) + uSway;
        comb -= fn * dot(comb, fn);
        transformed += (fn * vH + comb * 0.75 * vH * vH) * uLen * _mask.a;`);
    s.fragmentShader = s.fragmentShader
      .replace('#include <common>', `#include <common>
        uniform sampler2D uStrands; uniform vec3 uFur, uDark, uLight, uSkin;
        varying float vH; varying vec3 vP, vN; varying vec4 vM;`)
      .replace('#include <color_fragment>', `
        vec3 an = abs(vN);
        vec2 suv = an.x > an.y && an.x > an.z ? vP.zy : an.y > an.z ? vP.xz : vP.xy;
        vec4 st = texture2D(uStrands, suv * 3.6);
        if (vH > 0.0 && (st.r < vH * 0.92 + 0.04 || vM.a < 0.02)) discard;
        vec3 coat = mix(uFur, uDark, vM.g * 0.75);
        coat = mix(coat, uLight, vM.r);
        coat *= 0.86 + 0.28 * st.g;
        coat = mix(coat, uSkin, vM.b);
        float depth = mix(1.0, mix(0.42, 1.08, vH), smoothstep(0.0, 0.3, vM.a));
        diffuseColor.rgb = coat * depth;`)
      .replace('#include <opaque_fragment>', `
        float rim = pow(1.0 - saturate(dot(normalize(vViewPosition), normal)), 3.0);
        outgoingLight += diffuseColor.rgb * rim * 0.55 * vH * (reflectedLight.directDiffuse + reflectedLight.indirectDiffuse);
        #include <opaque_fragment>`);
  };
  m.customProgramCacheKey = () => 'fur';
  return m;
}

let template;
export async function loadHamster(url = 'assets/hamster.glb') {
  template = (await new GLTFLoader().loadAsync(url)).scene;
  template.traverse((o) => { if (o.isMesh) o.geometry.userData = { shared: true }; });
  return template;
}

export class Hamster {
  constructor(coat = COATS.ginger, shells = 18) {
    this.group = new THREE.Group();
    this.fur = furMaterial(coat, shells);
    const skin = new THREE.MeshPhysicalMaterial({ color: coat.skin, roughness: 0.55, sheen: 0.4, sheenColor: new THREE.Color('#ffd9d0') });
    const eye = new THREE.MeshPhysicalMaterial({ color: '#0a0605', roughness: 0.08, clearcoat: 1, clearcoatRoughness: 0.03 });
    const nose = new THREE.MeshPhysicalMaterial({ color: new THREE.Color(coat.skin).multiplyScalar(0.85), roughness: 0.35, clearcoat: 0.5 });
    const whisk = new THREE.MeshBasicMaterial({ color: '#fff7ea', transparent: true, opacity: 0.55 });
    this.parts = {};
    for (const src of template.children) {
      const o = src.clone();
      this.parts[o.name] = o;
      if (o.name === 'body' || o.name.startsWith('ear')) {
        const g = new THREE.InstancedBufferGeometry();
        g.index = src.geometry.index;
        for (const k in src.geometry.attributes) g.setAttribute(k, src.geometry.attributes[k]);
        g.morphAttributes = src.geometry.morphAttributes;
        g.morphTargetsRelative = src.geometry.morphTargetsRelative;
        g.instanceCount = shells;
        g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 0.6);
        o.geometry = g;
        o.material = this.fur;
      } else o.material = o.name.startsWith('eye') ? eye : o.name === 'nose' ? nose : o.name === 'whiskers' ? whisk : skin;
      o.castShadow = o.name !== 'whiskers';
      this.group.add(o);
    }
    this.phase = 0;
    this.stuffed = 0;
    this.most = this.layers = shells;
  }

  // Far away a few layers of fur look the same as many. pixels: size on the screen
  detail(pixels) {
    const n = Math.max(5, Math.min(this.most, Math.round(pixels / 8)));
    if (Math.abs(n - this.layers) < 2 && n !== this.most) return;
    this.layers = n;
    this.fur.userData.u.uShells.value = n;
    for (const k in this.parts) if (this.parts[k].material === this.fur) this.parts[k].geometry.instanceCount = n;
  }

  // speed in units/s, stuffed 0..1
  update(dt, speed = 0, stuffed = 0) {
    this.phase += dt * Math.min(28, 6 + speed * 3.2) * Math.min(1, speed * 2);
    this.stuffed += (stuffed - this.stuffed) * Math.min(1, dt * 12);
    const { body, front_L, front_R, hind_L, hind_R } = this.parts;
    if (body.morphTargetInfluences) body.morphTargetInfluences[0] = this.stuffed;
    const a = Math.min(1, speed * 0.4) * 0.75, p = this.phase;
    front_L.rotation.x = Math.sin(p) * a;
    front_R.rotation.x = Math.sin(p + Math.PI) * a;
    hind_L.rotation.x = Math.sin(p + Math.PI * 0.9) * a;
    hind_R.rotation.x = Math.sin(p - Math.PI * 0.1) * a;
    this.group.position.y = Math.abs(Math.sin(p)) * 0.012 * Math.min(1, speed);
  }
}
