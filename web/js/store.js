// What the browser remembers for this player.
const KEY = 'hamster-heist';
const FRESH = {
  settings: { effects: 0.8, music: 0.5, shake: true, camera: 'desk', quality: 'auto', calm: null },   // camera: desk | chase; quality: auto | high | low; calm: less motion, null = as the computer says
  ladder: { rung: 2, losses: 0, beaten: {} },                                             // beaten: rival id -> number of wins
  medals: {},                                                                             // stage index -> { medal: 0-3, best: seconds }
  matches: 0, helped: {},                                                                 // helped: tips already shown
};
let data;
try { data = JSON.parse(localStorage.getItem(KEY)) || {}; } catch { data = {}; }
const merge = (a, b) => Object.fromEntries(Object.keys({ ...a, ...b }).map((k) => [k, a[k] && typeof a[k] === 'object' && !Array.isArray(a[k]) ? merge(a[k], b?.[k] || {}) : b?.[k] ?? a[k]]));
export const store = merge(FRESH, data);
export function save() { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch { /* private window: forget it */ } }
export function forget() { Object.assign(store, structuredClone(FRESH)); save(); }
