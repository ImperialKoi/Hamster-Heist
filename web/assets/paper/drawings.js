// Everything the interface draws itself: stand-ins for the rendered pictures (assets/icons, assets/portraits) until those
// exist, the lesson cards, the how-to-play page. All plain SVG strings on a grid of 128, lit by the lamp from the top left.

const INK = '#2b2a3a';
const svg = (w, h, body, defs = '') => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w * 4}" height="${h * 4}"><defs>${defs}</defs>${body}</svg>`;
const radial = (id, x, y, r, ...stops) => `<radialGradient id="${id}" cx="${x}" cy="${y}" r="${r}">${stops.map(([o, c, a = 1]) => `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join('')}</radialGradient>`;
const linear = (id, x, y, ...stops) => `<linearGradient id="${id}" x2="${x}" y2="${y}">${stops.map(([o, c, a = 1]) => `<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join('')}</linearGradient>`;

// ---------------------------------------------------------------------------------------------------------------- things
const SEED = 'M64 6C82 26 101 55 101 82c0 24-16 39-37 39S27 106 27 82C27 55 46 26 64 6Z';
const seed = () => svg(128, 128, `<g transform="rotate(32 64 66)"><path d="${SEED}" fill="url(#a)"/>
  <g fill="#4b3226" clip-path="url(#c)"><path d="M64 10c7 26 12 50 11 74-1 16-5 28-11 34-6-6-10-18-11-34-1-24 4-48 11-74Z"/><path d="M60 14C44 40 35 64 36 88c1 12 4 20 9 26-9-5-16-14-18-28-2-22 12-50 33-72Z"/><path d="M68 14c16 26 25 50 24 74-1 12-4 20-9 26 9-5 16-14 18-28 2-22-12-50-33-72Z"/></g>
  <path d="${SEED}" fill="url(#b)"/><path d="M45 47c-7 13-10 26-9 38" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" opacity=".55"/></g>`,
  linear('a', 1, 1, [0, '#fffaf0'], [1, '#e9d5ae']) + radial('b', .3, .5, .85, [0, '#fff', 0], [.55, '#5a3a4a', .05], [1, '#3a2348', .55]) + `<clipPath id="c"><path d="${SEED}"/></clipPath>`);

const berry = () => {
  const bead = (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="url(#b)"/><circle cx="${x - r * .3}" cy="${y - r * .36}" r="${r * .24}" fill="#fff" opacity=".75"/>`;
  const rows = [[64, 106, 2, 21], [64, 92, 3, 23], [64, 77, 4, 22.5], [64, 60, 5, 20.5], [64, 45, 4, 21]];
  return svg(128, 128, `<path d="M20 58C22 36 44 32 64 32s42 4 44 26c1 26-24 54-44 54S19 84 20 58Z" fill="#6d1c40"/>
    ${rows.map(([x, y, n, d]) => Array.from({ length: n }, (_, i) => bead(x + (i - (n - 1) / 2) * d, y + Math.abs(i - (n - 1) / 2) * -2.4, 13.5)).join('')).join('')}
    <path d="M64 36C56 27 40 23 27 31c8 1 11 5 14 11 6-4 13-5 23-6Zm0 0c8-9 24-13 37-5-8 1-11 5-14 11-6-4-13-5-23-6Zm0 0c-9 3-15 9-16 20 6-4 10-5 16-3 6-2 10-1 16 3-1-11-7-17-16-20Z" fill="url(#l)" stroke="#4d6a34" stroke-width="1.5" stroke-linejoin="round"/>
    <path d="M63 38c0-10 2-18 11-26" fill="none" stroke="#6f8f4c" stroke-width="7" stroke-linecap="round"/><path d="M62 35c0-8 2-15 9-21" fill="none" stroke="#b9d18a" stroke-width="2" stroke-linecap="round"/>`,
    radial('b', .36, .32, .75, [0, '#f492ad'], [.42, '#cc4f7b'], [1, '#8c2550']) + linear('l', .6, 1, [0, '#a9c777'], [1, '#6d8f4a']));
};

const walnut = () => {
  const ridge = 'M50 20c-13 8-14 18-22 24M46 34c-6 8-16 10-20 22M50 46c-10 4-8 14-26 20M44 62c-8 2-6 12-18 16M50 74c-10 2-10 12-16 16M48 90c-6 2-4 8-8 12';
  return svg(128, 128, `<circle cx="64" cy="66" r="50" fill="url(#a)"/><g fill="none" stroke="#6b3d1e" stroke-width="4.5" stroke-linecap="round" opacity=".8"><path d="${ridge}"/><path d="${ridge}" transform="matrix(-1 0 0 1 128 0)"/></g>
    <g fill="none" stroke="#f0bd80" stroke-width="2.6" stroke-linecap="round" opacity=".75" transform="translate(-2.4 -3)"><path d="${ridge}"/><path d="${ridge}" transform="matrix(-1 0 0 1 128 0)"/></g>
    <path d="M56 13c5-4 11-4 16 0 3 34 3 72 0 106-5 3-11 3-16 0-3-34-3-72 0-106Z" fill="url(#s)" stroke="#6b3d1e" stroke-width="2"/><path d="M64 13c1 34 1 72 0 106" stroke="#8a5a3b" stroke-width="3" fill="none"/>
    <circle cx="64" cy="66" r="50" fill="url(#b)"/>`,
    radial('a', .36, .3, .8, [0, '#e0a468'], [.6, '#bd7f47'], [1, '#8a5530']) + linear('s', 1, .2, [0, '#f3d3a4'], [1, '#cf9c66']) + radial('b', .34, .28, .82, [0, '#fff4d8', .35], [.35, '#fff4d8', 0], [.7, '#3a2348', .06], [1, '#3a2348', .55]));
};

const paw = () => svg(128, 128, `<path d="M64 122c-30 0-49-14-49-38 0-13 6-22 14-27-6-18 2-34 14-34 6 0 10 3 12 7 2-6 5-8 9-8s7 2 9 8c2-4 6-7 12-7 12 0 20 16 14 34 8 5 14 14 14 27 0 24-19 38-49 38Z" fill="url(#a)"/>
  <path d="M29 57c3-3 6-4 9-5M99 57c-3-3-6-4-9-5M55 30c-1 5-1 10 0 15M73 30c1 5 1 10 0 15" stroke="#16131d" stroke-width="3" fill="none" stroke-linecap="round" opacity=".7"/>
  <g fill="url(#p)"><path d="M64 63c12 0 27 14 27 28 0 10-7 14-14 13-5-1-8-2-13-2s-8 1-13 2c-7 1-14-3-14-13 0-14 15-28 27-28Z"/><ellipse cx="31" cy="69" rx="8" ry="11" transform="rotate(-24 31 69)"/><ellipse cx="49" cy="46" rx="8.500" ry="12" transform="rotate(-8 49 46)"/><ellipse cx="79" cy="46" rx="8.500" ry="12" transform="rotate(8 79 46)"/><ellipse cx="97" cy="69" rx="8" ry="11" transform="rotate(24 97 69)"/></g>
  <g fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" opacity=".45"><path d="M50 80c2-4 5-7 9-9"/><path d="M45 42c1-3 2-4 4-5"/><path d="M75 42c1-3 2-4 4-5"/></g>`,
  radial('a', .34, .26, .85, [0, '#5b5470'], [.5, '#373245'], [1, '#1c1925']) + linear('p', .5, 1, [0, '#f0a3b8'], [1, '#c4567d']));

// The glass ball of a hamster. You have stripes on the trim, the rival a star, so colour is not the only difference.
const ball = (paint, deep, star) => svg(128, 128, `<circle cx="64" cy="64" r="55" fill="url(#g)"/>
  <g clip-path="url(#c)"><path d="M4 78c30 18 90 18 120 0v-24c-30 18-90 18-120 0Z" fill="url(#t)"/>${star ? '<path d="m64 62 4.600 9.200 10.200 1.500-7.400 7.200 1.800 10.200-9.200-4.800-9.200 4.800 1.800-10.200-7.400-7.200 10.200-1.500Z" fill="#fff4dc" transform="translate(0 -5)"/>'
    : '<path d="M52 66.500l-3 24 9 .8 1.500-24.300ZM68.500 67l1.500 24.300 9-.8-3-24ZM30 62l-7 23 8 2.300 6.500-23.300ZM90.500 64l6.500 23.300 8-2.300-7-23Z" fill="#fff4dc"/>'}
  <path d="M4 78c30 18 90 18 120 0M4 54c30 18 90 18 120 0" fill="none" stroke="${deep}" stroke-width="2.500"/></g>
  <circle cx="64" cy="64" r="55" fill="url(#s)"/><circle cx="64" cy="64" r="54" fill="none" stroke="#fff" stroke-width="2.500" opacity=".5"/>
  <path d="M27 48c5-13 14-22 27-26" fill="none" stroke="#fff" stroke-width="9" stroke-linecap="round" opacity=".9"/><circle cx="24" cy="62" r="4" fill="#fff" opacity=".8"/><path d="M84 106c8-3 14-8 18-15" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" opacity=".45"/>`,
  radial('g', .4, .35, .7, [0, '#f4fbff', .5], [.7, '#bcd4ee', .5], [1, '#8fa8e8', .8]) + linear('t', 1, .3, [0, paint], [.45, paint], [1, deep]) + radial('s', .36, .3, .8, [0, '#fff', .25], [.6, '#fff', 0], [1, '#2a2050', .42]) + '<clipPath id="c"><circle cx="64" cy="64" r="55"/></clipPath>');

// A foil-wrapped coin on a ribbon.
const medal = (light, mid, deep) => {
  const rim = Array.from({ length: 28 }, (_, i) => { const a = (i / 28) * Math.PI * 2; return `<circle cx="${(64 + 36 * Math.cos(a)).toFixed(1)}" cy="${(80 + 36 * Math.sin(a)).toFixed(1)}" r="5"/>`; }).join('');
  return svg(128, 128, `<path d="M34 4h24l12 44H52Z" fill="#5b7fc7"/><path d="M94 4H70L58 48h18Z" fill="#b8406a"/><path d="M41 4h9l13 44h-8ZM87 4h-9L65 48h8Z" fill="#fff4dc" opacity=".85"/>
    <g fill="${deep}" transform="translate(1.500 2.500)">${rim}<circle cx="64" cy="80" r="37"/></g><g fill="url(#a)">${rim}<circle cx="64" cy="80" r="37"/></g><circle cx="64" cy="80" r="29" fill="none" stroke="${deep}" stroke-width="2.500" opacity=".7"/><circle cx="63.200" cy="79" r="29" fill="none" stroke="#fff" stroke-width="1.500" opacity=".7"/>
    <g transform="translate(64 80) rotate(28) scale(.36) translate(-64 -66)"><path d="${SEED}" fill="${deep}" transform="translate(4 6)" opacity=".8"/><path d="${SEED}" fill="${light}"/><path d="M64 14c6 24 10 46 9 70-1 16-4 24-9 30M57 24C44 46 38 66 39 88M71 24c13 22 19 42 18 64" fill="none" stroke="${deep}" stroke-width="7" stroke-linecap="round"/></g>
    <path d="M40 66c4-8 10-13 18-15" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".8"/>`, linear('a', .8, 1, [0, light], [.5, mid], [1, deep]));
};

// ------------------------------------------------------------------------------------------------------------- hamsters
export const COATS = {
  ginger: ['#e2984c', '#b0651f', '#fdf3e2'], slate: ['#8c95a5', '#565d6e', '#f1f3f7'], cocoa: ['#7f5740', '#4a3022', '#ecd5b9'],
  cream: ['#f0d9ac', '#d0a968', '#fffaf0'], soot: ['#4a454e', '#25222a', '#dcd6d2'],
};
const coatOf = (name) => COATS[name] || COATS[{ white: 'cream', grey: 'slate', gray: 'slate', brown: 'cocoa', black: 'soot', charcoal: 'soot', gold: 'cream', caramel: 'ginger' }[name]] || COATS.cocoa;

// Tufts of fur along a line of points: a soft zigzag that pushes outwards by d.
function tufts(cx, cy, rx, ry, from, to, n, d) {
  let s = '';
  for (let i = 0; i <= n; i++) {
    const a = from + ((to - from) * i) / n, b = from + ((to - from) * (i + 0.55)) / n, at = (q, k) => `${(cx + (rx + k) * Math.cos(q)).toFixed(1)} ${(cy + (ry + k) * Math.sin(q)).toFixed(1)}`;
    s += i ? `L${at(a, 0)}` : `M${at(a, 0)}`;
    if (i < n) s += `Q${at(a + (b - a) * 0.5, d * 0.7)} ${at(b, d)}`;
  }
  return s;
}
const WEAR = {
  beanie: `<path d="M34 50c0-26 14-40 30-40s30 14 30 40c-18-7-42-7-60 0Z" fill="#b8406a"/><path d="M42 44c1-16 5-26 11-31M57 42c0-14 1-25 4-31M71 42c0-14-1-25-4-31M86 44c-1-16-5-26-11-31" stroke="#8c2550" stroke-width="2.500" fill="none"/><path d="M36 38c17-6 39-6 56 0l1.500 8c-18-6-41-6-59 0Z" fill="#fff4dc"/>
    <path d="M30 53c-2-7 1-11 7-12 17-4 37-4 54 0 6 1 9 5 7 12-20-7-48-7-68 0Z" fill="#d2688c"/><path d="M38 42v8M46 40.500v8M55 39.500v8M64 39v8M73 39.500v8M82 40.500v8M90 42v8" stroke="#a83a62" stroke-width="2" /><circle cx="64" cy="9" r="9" fill="#fff4dc"/><path d="M57 5l4 4M64 2v6M71 5l-4 4M57 13l4-3M71 13l-4-3" stroke="#d9c3a0" stroke-width="2" stroke-linecap="round"/>`,
  paper: `<path d="M22 43 42 41 64 6l22 35 20 2c-6 13-22 17-42 17S28 56 22 43Z" fill="#f6ebd3" stroke="#cdbb97" stroke-width="1.500" stroke-linejoin="round"/><path d="M64 6 42 41c12 6 32 6 44 0Z" fill="#fffaf0"/><path d="M64 6v39" stroke="#cdbb97" stroke-width="1.500"/><path d="M22 43c13 5 71 5 84 0-6 13-22 17-42 17S28 56 22 43Z" fill="#e9d9b8"/><path d="M34 51c18 5 42 5 60 0M40 55.500c15 3 33 3 48 0" stroke="#8fa6cf" stroke-width="1.600" fill="none"/>`,
  patch: `<path d="M25 48c22-11 52-8 77 14" stroke="#5a3a2a" stroke-width="3.200" fill="none"/><circle cx="85" cy="65" r="12.500" fill="#c4694a"/><circle cx="85" cy="65" r="12.500" fill="none" stroke="#8c4128" stroke-width="2.500"/><circle cx="85" cy="65" r="8.500" fill="none" stroke="#e39a7c" stroke-width="1.600"/><g fill="#5a2a18"><circle cx="82" cy="62" r="1.900"/><circle cx="88" cy="62" r="1.900"/><circle cx="82" cy="68" r="1.900"/><circle cx="88" cy="68" r="1.900"/></g>`,
  scarf: `<path d="M27 100c20 12 54 12 74 0 5 4 6 10 3 15-22 13-58 13-80 0-3-5-2-11 3-15Z" fill="#7e9f5b"/><path d="M84 108l16 3 2 22-15 1Z" fill="#6d8f4a"/><path d="M36 104l-3 15M48 108l-2 15M62 110v15M76 109l2 15M90 105l3 15" stroke="#f2c250" stroke-width="4"/>`,
  crown: `<path d="M38 46 33 14l15 14L64 6l16 22 15-14-5 32c-16-6-36-6-52 0Z" fill="url(#foil)" stroke="#8b93a3" stroke-width="1.500" stroke-linejoin="round"/><path d="M38 46 48 28l6 14 10-36 8 35 8-13 10 18M33 14l15 14M95 14 80 28" stroke="#fff" stroke-width="1.500" fill="none" opacity=".75"/><path d="M38 46c16-6 36-6 52 0l-1 6c-16-5-34-5-50 0Z" fill="#aab2c0"/>`,
};
const wearOf = (w) => WEAR[Object.keys(WEAR).find((k) => String(w || '').toLowerCase().includes(k))] || '';

function hamster(coat, wear) {
  const [fur, dark, light] = coatOf(coat), hat = wearOf(wear), T = Math.PI;
  const ear = (s) => `<g transform="translate(64 0) scale(${s} 1) translate(-64 0)"><ellipse cx="31" cy="31" rx="15" ry="16" fill="${dark}"/><path d="${tufts(31, 31, 14, 15, T * .8, T * 2.1, 12, 3)}" fill="${fur}"/><ellipse cx="32.500" cy="33" rx="9.500" ry="11" fill="url(#ear)"/></g>`;
  const eye = (x) => `<ellipse cx="${x}" cy="65" rx="7.600" ry="8.400" fill="#0d0a10"/><circle cx="${x - 2.600}" cy="61.500" r="2.700" fill="#fff"/><circle cx="${x + 2.600}" cy="68.500" r="1.200" fill="#fff" opacity=".6"/>`;
  return svg(128, 132, `<path d="M22 140c0-26 16-40 42-40s42 14 42 40Z" fill="${fur}"/><path d="${tufts(64, 128, 27, 26, T, 2 * T, 16, 4)}L91 140H37Z" fill="${light}"/>${ear(1)}${ear(-1)}
    <path d="${tufts(64, 68, 44, 42, 0, 2 * T, 46, 3.500)}Z" fill="${fur}"/><path d="${tufts(64, 68, 44, 42, T * .02, T * .98, 24, 3.500)}Z" fill="${dark}" opacity=".35"/>
    <path d="${tufts(43, 86, 25, 21, T * .3, T * 1.62, 22, 4)}L66 70L66 104Z" fill="${light}"/><path d="${tufts(85, 86, 25, 21, T * .7, -T * .62, 22, 4)}L62 70L62 104Z" fill="${light}"/>
    <path d="${tufts(64, 92, 24, 18, T * .02, T * .98, 14, 3)}L42 78H86Z" fill="${light}"/><path d="M58 74c2-16 1-30-1-42 4-5 10-5 14 0-2 12-3 26-1 42Z" fill="${light}"/>
    <ellipse cx="64" cy="68" rx="47" ry="45" fill="url(#lit)"/><path d="${tufts(43, 88, 19, 15, T * .35, T * 1.1, 9, 1)}M85 88" fill="none" stroke="#3a2348" stroke-width="1.300" opacity=".16"/>
    ${eye(43)}${eye(85)}<path d="M58.500 78c1-3 10-3 11 0 .6 2.600-3 5.400-5.500 5.400S58 80.600 58.500 78Z" fill="#e79a94"/><path d="M61 78.200c1-.8 2.500-1 4-.8" stroke="#fff" stroke-width="1.400" stroke-linecap="round" opacity=".8"/>
    <path d="M64 83.500v4.500c0 4-6 5.500-9 2.500M64 88c0 4 6 5.500 9 2.500" fill="none" stroke="#6b4a4a" stroke-width="1.800" stroke-linecap="round"/><path d="M36 82 14 78M36 86 13 88M92 82l22-4M92 86l23 2" stroke="#fff" stroke-width="1" opacity=".7" stroke-linecap="round"/>${hat}`,
    linear('ear', .3, 1, [0, '#c98079'], [1, '#f3b6ac']) + linear('foil', 1, .6, [0, '#f4f7fb'], [.35, '#b9c2d0'], [.55, '#eef2f7'], [1, '#98a2b3']) + radial('lit', .34, .26, .85, [0, '#fff3d6', .3], [.45, '#fff3d6', 0], [.72, '#2a2050', .05], [1, '#2a2050', .4]));
}

// ------------------------------------------------------------------------------------------------------ picture elements
const DRAWN = {
  seed, berry, walnut, paw, ball_ginger: () => ball('#e08a3c', '#a8571a', false), ball_bluebell: () => ball('#5b7fc7', '#35549a', true),
  medal_bronze: () => medal('#eab88a', '#c98452', '#8a4f28'), medal_silver: () => medal('#fbfcff', '#c3cbd8', '#848ea0'), medal_gold: () => medal('#fff0b0', '#f2c250', '#b7811c'),
};
const uri = (s) => 'data:image/svg+xml,' + encodeURIComponent(s);
const here = (path) => new URL('../' + path, import.meta.url).href;
const gone = new Set();                                          // pictures that are not there (yet)

function picture(src, drawn, cls) {
  const im = new Image();
  im.className = cls;
  im.alt = '';
  im.draggable = false;
  im.decoding = 'async';
  const fallback = () => { gone.add(src); im.onerror = null; im.src = uri(drawn()); };
  im.onerror = fallback;
  if (gone.has(src)) fallback(); else im.src = here(src);
  return im;
}
// seed, berry, walnut, paw, ball_ginger, ball_bluebell, medal_bronze, medal_silver, medal_gold
export const pic = (name, cls = '') => picture(`icons/${name}.webp`, DRAWN[name], `pic ${cls}`);
export const portrait = (who, cls = '') => picture(`portraits/${who?.id ?? 'you'}.webp`, () => hamster(who?.coat ?? 'ginger', who?.wear), `pic ${cls}`);
