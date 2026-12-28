// Keyboard, mouse and gamepad -> buttons of the engine. A press waits a moment (6 ticks) until the hamster can do it, so that
// a jump pressed just before landing still counts. Holding a button does not repeat it.
import { IN, steer } from './engine.js';

const MOVE = { KeyW: [0, 1], ArrowUp: [0, 1], KeyS: [0, -1], ArrowDown: [0, -1], KeyA: [-1, 0], ArrowLeft: [-1, 0], KeyD: [1, 0], ArrowRight: [1, 0] };
const JUMP = ['Space', 'KeyK'], DASH = ['KeyJ', 'ShiftLeft', 'ShiftRight', 'KeyX'], WAIT = 7;

export class Input {
  constructor(area) {
    this.held = new Set();
    this.wait = { jump: 0, dash: 0 };
    this.on = {};                                                  // on.key(code): everything that is not steering; return true if it was used
    this.pads = {};
    this.used = 'keys';
    addEventListener('keydown', (e) => {
      if (e.repeat && !this.on.menu?.()) { if (MOVE[e.code] || e.code === 'Space') e.preventDefault(); return; }
      if (e.ctrlKey || e.altKey || e.metaKey) return;
      this.used = 'keys';
      if (this.on.key?.(e.code)) return void e.preventDefault();
      if (MOVE[e.code] || JUMP.includes(e.code)) e.preventDefault();
      this.held.add(e.code);
      if (JUMP.includes(e.code)) this.wait.jump = WAIT;
      if (DASH.includes(e.code)) this.wait.dash = WAIT;
    });
    addEventListener('keyup', (e) => this.held.delete(e.code));
    addEventListener('blur', () => { this.held.clear(); this.on.blur?.(); });
    area.addEventListener('pointerdown', (e) => { if (e.button === 0 && !this.on.menu?.()) this.wait.dash = WAIT; });
    area.addEventListener('contextmenu', (e) => e.preventDefault());
  }

  // Buttons for one engine tick. yaw: direction of view, 0 = away from the player's chair. ball: to see whether a press has worked
  read(ball, yaw = 0) {
    let x = 0, y = 0;
    for (const k of this.held) if (MOVE[k]) { x += MOVE[k][0]; y += MOVE[k][1]; }
    const pad = this.pad;
    if (pad) {
      const [px, py] = pad.axes, r = Math.hypot(px, py);
      if (r > 0.3) { x = px; y = -py; this.used = 'pad'; }
    }
    let b = 0;
    if (Math.hypot(x, y) > 0.2) b |= steer(Math.atan2(y, x) - yaw);
    if (this.wait.jump > 0) { this.wait.jump--; b |= IN.JUMP; if (ball.vz > 5) this.wait.jump = 0; }
    if (this.wait.dash > 0) { this.wait.dash--; b |= IN.DASH; if (ball.revving) this.wait.dash = 0; }
    return b;
  }

  // Once per frame: gamepad buttons, also as keys for the menus
  poll() {
    try { this.pad = [...(navigator.getGamepads?.() ?? [])].find((p) => p?.connected && p.axes.length >= 2) || null; } catch { this.pad = null; }   // some browsers refuse without https
    if (!this.pad) return;
    const b = this.pad.buttons, now = { jump: b[0]?.pressed, dash: b[2]?.pressed || b[1]?.pressed || b[7]?.value > 0.4 || b[5]?.pressed, Escape: b[9]?.pressed, KeyC: b[3]?.pressed, KeyR: b[8]?.pressed, Enter: b[0]?.pressed, Back: b[1]?.pressed,
      ArrowUp: b[12]?.pressed || this.pad.axes[1] < -0.6, ArrowDown: b[13]?.pressed || this.pad.axes[1] > 0.6, ArrowLeft: b[14]?.pressed || this.pad.axes[0] < -0.6, ArrowRight: b[15]?.pressed || this.pad.axes[0] > 0.6 };
    const menu = this.on.menu?.();
    for (const k in now) {
      if (now[k] && !this.pads[k]) {
        this.used = 'pad';
        if (k === 'jump' || k === 'dash') { if (!menu) this.wait[k] = WAIT; }
        else if (menu || k === 'Escape' || k === 'KeyC' || k === 'KeyR') this.on.key?.(k === 'Back' ? 'Escape' : k);
      }
      this.pads[k] = now[k];
    }
  }
  rumble(strong, ms) { this.used === 'pad' && this.pad?.vibrationActuator?.playEffect?.('dual-rumble', { duration: ms, strongMagnitude: strong, weakMagnitude: strong * 0.6 }).catch(() => {}); }
}
