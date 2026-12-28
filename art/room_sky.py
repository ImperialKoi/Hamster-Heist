"""Paints the two skies seen through the bedroom window: web/assets/sky_night.webp and sky_dawn.webp (2048 x 1024).

    python art/room_sky.py [--preview]

Both pictures are painted with the very same brush strokes, only the paint in the pots differs, so the game can fade from one
to the other. x runs from 0 to 2 and y from 0 (top) to 1, both in picture heights.
"""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
H, W = 1024, 2048
Y, X = np.mgrid[0:H, 0:W].astype(np.float32)
X, Y = (X + 0.5) / H, (Y + 0.5) / H
R = np.random.default_rng(11)
MOON, MOON_R = (1.27, 0.385), 0.118
SUN = (0.60, 0.80)


def col(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], np.float32) / 255


def ramp(t, stops):
    """Colour along t; stops: [(position, hex), ...]"""
    c = np.array([col(h) for _, h in stops])
    p = [s[0] for s in stops]
    return np.stack([np.interp(t, p, c[:, k]) for k in range(3)], -1).astype(np.float32)


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, m):
    m = np.asarray(m, np.float32)
    return a + (b - a) * (m[..., None] if m.ndim == 2 else m)


def noise(cx, cy, seed):
    """Smooth noise 0..1 with cells of cx by cy (picture heights)."""
    g = np.random.default_rng(seed).random((int(1 / cy) + 3, int(2 / cx) + 3)).astype(np.float32)
    return np.asarray(Image.fromarray(g).resize((W, H), Image.BICUBIC))


# ---- the brush
BRISTLES = [np.clip(gaussian_filter(R.random(64), 1.1) * 2.6 - 0.55, 0.12, 1).astype(np.float32) for _ in range(40)]


def stroke(canvas, colors, x, y, length, width, angle, alpha, clip=None):
    """One dab of a flat bristle brush on every canvas. Sizes in pixels."""
    r = int(math.hypot(length, width) / 2 + 2)
    x0, x1, y0, y1 = max(0, int(x) - r), min(W, int(x) + r), max(0, int(y) - r), min(H, int(y) + r)
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.ogrid[y0:y1, x0:x1]
    c, s = math.cos(angle), math.sin(angle)
    u = ((xx - x) * c + (yy - y) * s) / (length / 2)
    v = (-(xx - x) * s + (yy - y) * c) / (width / 2) + 0.16 * u * u          # strokes bend a little
    b = BRISTLES[int(R.integers(len(BRISTLES)))]
    h = b[np.clip((v * 0.5 + 0.5) * 63, 0, 63).astype(np.int32)]
    a = np.clip((1 - np.abs(v)) * 3.2, 0, 1) * np.clip((0.72 + 0.34 * h - np.abs(u)) * 5, 0, 1) * (0.45 + 0.55 * h) * alpha
    if clip is not None:
        a = a * clip[y0:y1, x0:x1]
    a = a[..., None].astype(np.float32)
    for k, q in zip(canvas, colors):
        k[y0:y1, x0:x1] += (q - k[y0:y1, x0:x1]) * a


def paint(canvas, targets, mask, n, length, width, angle=lambda x, y: 0.0, alpha=0.8, clip=None, jitter=0.03, spread=0.12):
    """n strokes at random places where mask is painted, in the colours the targets have there."""
    p = np.clip(mask, 0, 1)[::4, ::4].ravel().astype(np.float64)
    if p.sum() <= 0:
        return
    at = R.choice(p.size, n, p=p / p.sum())
    for i in at:
        y, x = (i // (W // 4)) * 4 + R.uniform(0, 4), (i % (W // 4)) * 4 + R.uniform(0, 4)
        yi, xi = min(H - 1, int(y)), min(W - 1, int(x))
        d = R.normal(0, jitter) + R.normal(0, jitter * 0.35, 3)
        k = R.uniform(0.65, 1.3)
        stroke(canvas, [t[yi, xi] * (1 + d) + d * 0.12 for t in targets], x, y, length * k, width * R.uniform(0.7, 1.25), angle(x / H, y / H) + R.normal(0, spread), alpha * R.uniform(0.6, 1), clip)


# ---- sky
def sky():
    wave = (noise(0.5, 0.25, 1) - 0.5) * 0.10
    night = ramp(Y + wave, [(0, "#161a44"), (0.25, "#202c66"), (0.5, "#31468a"), (0.72, "#5670ae"), (0.9, "#8093c4")])
    dawn = ramp(Y + wave, [(0, "#5f62a6"), (0.2, "#8a7fb8"), (0.38, "#c796b9"), (0.52, "#eba9a6"), (0.66, "#f8c394"), (0.82, "#fbdc93")])
    m = np.hypot(X - MOON[0], Y - MOON[1])
    night = mix(night, col("#9db4e6"), 0.55 * np.exp(-(m / 0.24) ** 2) + 0.22 * np.exp(-(m / 0.55) ** 2))
    s = np.hypot((X - SUN[0]) * 0.75, Y - SUN[1])
    dawn = mix(dawn, col("#ffe9a6"), 0.95 * np.exp(-(s / 0.22) ** 2))
    dawn = mix(dawn, col("#ffb98c"), 0.35 * np.exp(-((s - 0.34) / 0.14) ** 2))
    return [night, dawn]


def cloud_bank(base, height, seed, drift=0.0, xs=(-0.1, 2.1), puff=0.10):
    """Heaped cloud: many overlapping round heads along a line. Returns (mask, light 0..1 towards the top of each head)."""
    r = np.random.default_rng(seed)
    mask, lit = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    x = xs[0]
    heads = []
    while x < xs[1]:
        t = (x - xs[0]) / (xs[1] - xs[0])
        env = 0.35 + 0.65 * abs(math.sin(math.pi * (t * drift + r.uniform(-0.03, 0.03)))) if drift else math.sin(math.pi * min(1, max(0, t))) ** 0.6
        rad = puff * r.uniform(0.55, 1.15) * (0.45 + 0.55 * env)
        heads.append((x, base - height * env * r.uniform(0.55, 1.0), rad))
        heads.append((x + r.uniform(-0.4, 0.4) * puff, base - height * env * r.uniform(0.0, 0.5), rad * 1.15))
        x += rad * r.uniform(0.55, 0.95)
    heads.sort(key=lambda h: h[1])                             # back heads first, lower ones overlap them
    for hx, hy, rad in heads:
        d = np.hypot((X - hx) * 0.86, Y - hy) / rad
        a = smooth(d, 1.0, 0.86)
        l = np.clip(0.62 - 0.55 * (Y - hy) / rad, 0, 1)
        lit = lit + (l - lit) * a
        mask = np.maximum(mask, a)
    return mask, lit


def clouds(canvas):
    """From far to near. Each bank is nearer, bigger and a little darker at its foot."""
    m = np.hypot(X - MOON[0], Y - MOON[1])
    s = np.hypot((X - SUN[0]) * 0.8, Y - SUN[1])
    moonlit, sunlit = np.exp(-(m / 0.42) ** 2), np.exp(-(s / 0.45) ** 2)
    banks = [
        # base, height, seed, drift, xs, puff, opacity, night (shade, light), dawn (shade, light)
        (0.215, 0.045, 5, 0, (0.10, 0.78), 0.050, 0.62, ("#27346f", "#5068a8"), ("#8d80b8", "#d9a9c0")),
        (0.150, 0.030, 8, 0, (1.48, 1.95), 0.040, 0.55, ("#232f68", "#4a61a2"), ("#7f79b4", "#c6a0c4")),
        (0.400, 0.055, 6, 0, (-0.25, 0.42), 0.062, 0.75, ("#2c3b7a", "#6078b6"), ("#b58bb2", "#f3b7ae")),
        (0.520, 0.060, 9, 0, (1.02, 1.80), 0.060, 0.85, ("#3a4c8c", "#a3b6e0"), ("#c792ae", "#f8c5ae")),
        (0.660, 0.110, 12, 2.4, (-0.1, 2.1), 0.085, 0.92, ("#3f5394", "#8ea4d6"), ("#d998a6", "#fdd3a6")),
        (0.790, 0.120, 21, 1.7, (-0.1, 2.1), 0.100, 0.95, ("#34477f", "#7088c0"), ("#c98a9f", "#fbc09a")),
    ]
    for base, height, seed, drift, xs, puff, op, nc, dc in banks:
        mask, lit = cloud_bank(base, height, seed, drift, xs, puff)
        foot = smooth(Y, base + puff * 1.0, base - puff * 0.25)
        if not drift:
            mask = mask * smooth(Y, base + puff * 0.75, base + puff * 0.1)
        lit = np.clip(lit * 0.95 + (noise(0.06, 0.03, seed + 90) - 0.5) * 0.35, 0, 1)
        n = mix(np.broadcast_to(col(nc[0]), (H, W, 3)), col(nc[1]), lit * (0.45 + 0.55 * moonlit))
        n = mix(n, col("#e3e6f2"), lit ** 2 * moonlit * 0.55)
        d = mix(np.broadcast_to(col(dc[0]), (H, W, 3)), col(dc[1]), lit * (0.55 + 0.45 * sunlit))
        d = mix(d, col("#fff0bd"), lit ** 2 * sunlit * 0.6)
        n, d = mix(n, col("#5d74b0"), (1 - foot) * 0.6), mix(d, col("#f3b59a"), (1 - foot) * 0.6)
        area = (mask > 0.3).mean()
        soft = gaussian_filter(mask, 5)
        bend = lambda x, y: 0.25 * math.sin(x * 21 + seed) + 0.1
        for c, t in zip(canvas, (n, d)):
            c += (t - c) * (soft * op * 0.75)[..., None]
        paint(canvas, [n, d], mask, int(9000 * area), 74, 26, bend, 0.75 * op, soft)
        paint(canvas, [n, d], mask * lit, int(11000 * area), 40, 13, bend, 0.85 * op, gaussian_filter(mask, 2), 0.035, 0.35)


def dawnlight(canvas):
    """Where the sun is about to rise: the clouds low over the roofs melt into butter yellow light, with a few broad rays."""
    x, y = X - SUN[0], Y - (SUN[1] + 0.02)
    s = np.hypot(x * 0.8, y)
    a = np.arctan2(-y, x)
    rays = 0.5 + 0.5 * np.sin(a * 13 + 0.8 * np.sin(a * 5))
    g = np.clip(1.0 * np.exp(-(s / 0.155) ** 2) + 0.36 * np.exp(-(s / 0.34) ** 2) * (0.35 + 0.65 * rays), 0, 1) * (0.80 + 0.4 * noise(0.05, 0.03, 77))
    warm = mix(np.broadcast_to(col("#ffc877"), (H, W, 3)), col("#fff6cf"), np.exp(-(s / 0.12) ** 2))
    canvas[1] += (warm - canvas[1]) * np.clip(g, 0, 0.96)[..., None]
    t = [c.copy() for c in canvas]
    paint(canvas, t, np.exp(-(s / 0.25) ** 2), 900, 60, 17, lambda px, py: 0.1, 0.6, None, 0.022, 0.25)


def disc(canvas):
    """The moon: a warm cream disc with soft grey seas. At dawn only a pale ghost of it is left."""
    d = np.hypot(X - MOON[0], Y - MOON[1]) / MOON_R
    wob = (noise(0.04, 0.04, 40) - 0.5) * 0.014
    mask = smooth(d + wob, 1.012, 0.985)
    seas = np.zeros((H, W), np.float32)
    for x, y, r in ((-0.36, -0.30, 0.34), (0.06, -0.42, 0.25), (-0.44, 0.18, 0.27), (0.36, -0.06, 0.21), (0.18, 0.46, 0.25), (-0.10, 0.60, 0.13), (0.60, 0.28, 0.12)):
        q = np.hypot((X - MOON[0]) / MOON_R - x, (Y - MOON[1]) / MOON_R - y) + (noise(0.03, 0.03, 41) - 0.5) * 0.22
        seas = np.maximum(seas, smooth(q, r * 1.12, r * 0.7))
    limb = smooth(d, 0.45, 1.0)
    face = mix(mix(np.broadcast_to(col("#fdf4d8"), (H, W, 3)), col("#e6dcc8"), limb * 0.6), col("#c9c6cf"), seas * 0.72)
    ghost = [face, mix(canvas[1], col("#fff1e2"), 0.27 - 0.15 * seas)]
    for c, t in zip(canvas, ghost):
        c += (t - c) * mask[..., None]
    paint(canvas, [t.copy() for t in ghost], mask, 520, 34, 12, lambda x, y: math.atan2(y - MOON[1], x - MOON[0]) + 1.57, 0.5, mask, 0.018, 0.3)


def stars(canvas):
    r = np.random.default_rng(23)
    im = Image.new("L", (W * 2, H * 2), 0)
    d = ImageDraw.Draw(im)
    n, spots = 0, []
    while n < 170:
        x, y = r.uniform(0, 2), r.uniform(0, 0.62) ** 1.15
        if math.hypot(x - MOON[0], y - MOON[1]) < MOON_R * 1.55 or any(math.hypot(x - a, y - b) < 0.034 for a, b in spots):
            continue
        spots.append((x, y))
        n += 1
        px, py, k = x * H * 2, y * H * 2, r.random()
        if k > 0.90:                                           # a few big painted ones with four points
            q = r.uniform(17, 27)
            t = r.normal(0, 0.12)
            p = [(px + (q if j % 2 == 0 else q * 0.24) * math.sin(j * math.pi / 4 + t) * (0.72 if j % 4 == 2 else 1), py - (q if j % 2 == 0 else q * 0.24) * math.cos(j * math.pi / 4 + t)) for j in range(8)]
            d.polygon(p, fill=255)
        else:
            q = 2.6 + 4.2 * k ** 3
            d.ellipse([px - q, py - q * r.uniform(0.8, 1.1), px + q, py + q], fill=int(150 + 105 * k))
    m = np.asarray(im.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
    glow = gaussian_filter(m, 6) * 1.4
    canvas[0] += (col("#fff3cf") - canvas[0]) * np.clip(m + glow * 0.35, 0, 1)[..., None]
    canvas[1] += (col("#fff3e0") - canvas[1]) * (m * 0.35 * smooth(Y, 0.30, 0.0))[..., None]


# ---- the town
class Town:
    def __init__(self):
        self.im = {k: Image.new("L", (W * 2, H * 2), 0) for k in ("wall", "roof", "trim", "lit", "tree")}
        self.d = {k: ImageDraw.Draw(v) for k, v in self.im.items()}

    def poly(self, kind, pts, v=255):
        for k in self.im:                                      # whatever is painted later covers what is there
            self.d[k].polygon([(x * H * 2, y * H * 2) for x, y in pts], fill=v if k == kind else 0)

    def blob(self, kind, x, y, r, v=255):
        for k in self.im:
            self.d[k].ellipse([(x - r) * H * 2, (y - r) * H * 2, (x + r) * H * 2, (y + r) * H * 2], fill=v if k == kind else 0)

    def house(self, x, w, top, pitch, chimney=None, lit=(), dark=(), hip=0.0, dormer=None):
        """Gable house: middle x, width, ridge height (y), roof height. lit, dark: windows as (dx, dy) from the ridge."""
        e, h = 0.012, w / 2
        eave = top + pitch
        if chimney:
            cx, ch, cw = chimney
            cy = top + pitch * abs(cx) / h
            self.poly("wall", [(x + cx - cw, cy - ch), (x + cx + cw, cy - ch), (x + cx + cw, cy + 0.05), (x + cx - cw, cy + 0.05)], 215)
            self.poly("trim", [(x + cx - cw - 0.005, cy - ch - 0.011), (x + cx + cw + 0.005, cy - ch - 0.011), (x + cx + cw + 0.005, cy - ch + 0.004), (x + cx - cw - 0.005, cy - ch + 0.004)])
            for s in (-0.45, 0.45):
                q = x + cx + s * cw
                self.poly("trim", [(q - 0.005, cy - ch - 0.030), (q + 0.005, cy - ch - 0.030), (q + 0.006, cy - ch - 0.009), (q - 0.006, cy - ch - 0.009)], 200)
        self.poly("wall", [(x - h, eave - 0.004), (x + h, eave - 0.004), (x + h, 1.02), (x - h, 1.02)])
        sag = 0.006
        self.poly("roof", [(x - h * hip, top), (x, top + sag), (x + h * hip, top), (x + h * 0.55, top + pitch * 0.55 + 0.004), (x + h + e, eave + 0.006), (x - h - e, eave + 0.006), (x - h * 0.55, top + pitch * 0.55 + 0.004)] if hip else
                  [(x, top), (x + h * 0.5, top + pitch * 0.5 + sag), (x + h + e, eave + 0.008), (x - h - e, eave + 0.008), (x - h * 0.5, top + pitch * 0.5 + sag)])
        for kind, L in (("lit", lit), ("trim", dark)):
            for dx, dy, *s in L:
                s = s[0] if s else 0.017
                a, b = x + dx, top + dy
                self.poly("trim", [(a - s - 0.005, b - s * 1.3 - 0.005), (a + s + 0.005, b - s * 1.3 - 0.005), (a + s + 0.005, b + s * 1.3 + 0.005), (a - s - 0.005, b + s * 1.3 + 0.005)], 235)
                for i in (-1, 1):
                    for j in (-1, 1):
                        u, v, q, z = a + i * s * 0.53, b + j * s * 0.70, s * 0.42, s * 0.56
                        self.poly(kind if kind == "lit" else "trim", [(u - q, v - z), (u + q, v - z), (u + q, v + z), (u - q, v + z)], 255 if kind == "lit" else 120)

    def tree(self, x, y, r, seed, tall=1.0):
        q = np.random.default_rng(seed)
        self.poly("tree", [(x - r * 0.11, 1.02), (x - r * 0.06, y), (x + r * 0.06, y), (x + r * 0.11, 1.02)], 200)
        for k in range(34):
            a, d = q.uniform(0, 6.28), r * q.uniform(0, 0.8) ** 0.7
            self.blob("tree", x + d * math.cos(a) * 0.8, y + d * math.sin(a) * tall, r * q.uniform(0.20, 0.36), int(q.uniform(170, 255)))

    def poplar(self, x, top, w, seed):
        q = np.random.default_rng(seed)
        for k in range(46):
            t = k / 45
            self.blob("tree", x + q.normal(0, 0.16) * w * math.sin(math.pi * min(1, t * 0.8 + 0.08)), top + t * (1.02 - top), w * (0.12 + 0.38 * math.sin(math.pi * min(1, t * 0.7 + 0.10))) * q.uniform(0.8, 1.1), int(q.uniform(170, 255)))

    def paint(self, canvas, night, dawn, seed, haze=0.0):
        """night, dawn: colours for wall, roof, trim, lit, tree"""
        L = {k: np.asarray(v.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255 for k, v in self.im.items()}
        total = np.clip(sum(np.clip(v * 1.6, 0, 1) if k != "lit" else v for k, v in L.items()), 0, 1)
        cover = np.zeros((H, W), np.float32)
        T = [c.copy() for c in canvas]
        light = [smooth(np.abs(X - MOON[0]), 0.9, 0.0), smooth(np.abs(X - SUN[0]), 0.9, 0.0)]
        shade = noise(0.10, 0.06, seed) - 0.5
        for k in ("wall", "tree", "roof", "trim", "lit"):
            m = np.clip(L[k] * 1.7, 0, 1)
            for i, pal in enumerate((night, dawn)):
                c = np.broadcast_to(col(pal[k]), (H, W, 3)) * (1 + (0.24 * light[i] - 0.08 + 0.28 * shade + 0.5 * (L[k] - 0.92) * (k != "lit"))[..., None])
                c = mix(c, col(("#5d74b0", "#f0ae98")[i]), haze + (1 - haze) * smooth(Y, 0.84, 1.04) * 0.34 * (k != "lit"))
                T[i] = mix(T[i], c, m)
            cover = np.maximum(cover, m)
        for c, t in zip(canvas, T):
            c += (t - c) * cover[..., None]
        body = np.clip(L["wall"] + L["roof"] * 1.0, 0, 1) * (1 - np.clip(L["trim"] + L["lit"], 0, 1))
        slope = lambda x, y: 0.0
        paint(canvas, T, np.clip(L["roof"], 0, 1), 2600, 30, 9, lambda x, y: 0.05, 0.6, np.clip(L["roof"] * 1.2, 0, 1), 0.055, 0.12)
        paint(canvas, T, np.clip(L["wall"], 0, 1), 1500, 34, 13, lambda x, y: 1.45, 0.5, np.clip(L["wall"] * 1.2, 0, 1), 0.04, 0.2)
        paint(canvas, T, np.clip(L["tree"], 0, 1), 2600, 17, 9, lambda x, y: 0.8, 0.8, np.clip(L["tree"] * 1.3, 0, 1), 0.07, 1.2)
        rim = np.clip(total - np.roll(total, 3, 0), 0, 1)      # upper edges catch the light
        for i, q in enumerate(("#a9bbea", "#ffd9a0")):
            canvas[i] += (col(q) - canvas[i]) * (rim * (0.16 + 0.50 * light[i]) * (1 - haze))[..., None]
        lit = L["lit"]
        glow = gaussian_filter(lit, 16) * 1.6 + gaussian_filter(lit, 45) * 2.0
        for i, k in enumerate((1.0, 0.35)):
            canvas[i] += (col("#ffc56e") - canvas[i]) * np.clip(glow * k * 0.75 * (1 - lit), 0, 0.6)[..., None]


def smoke(canvas, x, y, seed):
    """A thin curl of chimney smoke."""
    r = np.random.default_rng(seed)
    for k in range(60):
        t = k / 59
        px = x + 0.030 * math.sin(t * 6.5) * t + 0.075 * t * t
        w = 8 + 34 * t
        stroke(canvas, [col("#8fa2d2"), col("#fbe0cd")], px * H + r.normal(0, 3), (y - 0.17 * t) * H, w * 1.7, w * 0.8, -1.1 + 0.9 * math.cos(t * 6.5), 0.30 * (1 - t) ** 0.8)


def main():
    target = sky()
    canvas = [t.copy() for t in target]
    m = lambda x, y: 0.10 * math.sin(3.1 * x + 1) + (0.0 if math.hypot(x - MOON[0], y - MOON[1]) > 0.34 else (math.atan2(y - MOON[1], x - MOON[0]) + 1.57) * 0.0)
    paint(canvas, target, np.ones((H, W), np.float32), 5200, 210, 54, m, 0.75, None, 0.040, 0.08)
    paint(canvas, target, np.ones((H, W), np.float32), 6500, 120, 26, m, 0.55, None, 0.035, 0.12)
    ring = np.exp(-((np.hypot(X - MOON[0], Y - MOON[1]) - 0.21) / 0.07) ** 2)      # strokes run around the moon
    paint(canvas, target, ring, 700, 90, 17, lambda x, y: math.atan2(y - MOON[1], x - MOON[0]) + 1.57, 0.32, None, 0.035, 0.06)
    stars(canvas)
    disc(canvas)
    clouds(canvas)
    dawnlight(canvas)

    far = Town()
    for a in ((0.10, 0.15, 0.800, 0.055, (0.03, 0.03, 0.010)), (0.27, 0.20, 0.785, 0.070, (-0.05, 0.03, 0.011)), (0.50, 0.17, 0.805, 0.055, None), (0.70, 0.22, 0.790, 0.065, (0.06, 0.035, 0.011)),
              (0.93, 0.16, 0.800, 0.060, (-0.03, 0.03, 0.010)), (1.12, 0.22, 0.782, 0.075, (0.05, 0.03, 0.011)), (1.36, 0.18, 0.800, 0.055, None), (1.55, 0.20, 0.785, 0.070, (-0.06, 0.03, 0.011)), (1.80, 0.24, 0.795, 0.065, (0.04, 0.03, 0.011))):
        far.house(a[0], a[1], a[2], a[3], a[4])
    far.poly("wall", [(0.822, 0.735), (0.858, 0.735), (0.858, 1.0), (0.822, 1.0)])   # a small church tower
    far.poly("roof", [(0.840, 0.640), (0.866, 0.742), (0.814, 0.742)])
    far.blob("trim", 0.840, 0.768, 0.011, 160)
    far.tree(1.245, 0.815, 0.050, 3), far.tree(0.40, 0.825, 0.045, 4), far.poplar(1.68, 0.745, 0.05, 5), far.poplar(1.715, 0.775, 0.045, 6)
    far.paint(canvas, dict(wall="#36477f", roof="#2f3e76", trim="#54689f", lit="#ffd98c", tree="#30447a"), dict(wall="#b98098", roof="#a96f8c", trim="#d9a0a2", lit="#ffe3a0", tree="#a4738c"), 60, 0.18)

    near = Town()
    near.poly("wall", [(-0.1, 0.945), (2.1, 0.945), (2.1, 1.05), (-0.1, 1.05)], 190)          # garden walls
    near.tree(0.565, 0.865, 0.085, 7), near.poplar(1.055, 0.765, 0.075, 9), near.tree(1.70, 0.855, 0.090, 10)
    near.house(0.13, 0.34, 0.742, 0.135, (0.085, 0.050, 0.019), lit=[(0.00, 0.098, 0.020)], dark=[(-0.09, 0.205), (0.09, 0.205)])
    near.house(0.395, 0.24, 0.832, 0.090, (-0.055, 0.045, 0.016), dark=[(-0.05, 0.135), (0.05, 0.135)])
    near.house(0.80, 0.36, 0.800, 0.115, (-0.095, 0.055, 0.020), dark=[(0.0, 0.082, 0.016)], lit=[(0.085, 0.165)], hip=0.42)
    near.house(1.27, 0.30, 0.775, 0.125, (0.070, 0.050, 0.018), dark=[(0.0, 0.092, 0.018), (0.075, 0.185)], lit=[(-0.075, 0.185)])
    near.house(1.515, 0.22, 0.850, 0.085, None, dark=[(0.0, 0.115)])
    near.house(1.90, 0.36, 0.755, 0.140, (-0.080, 0.055, 0.020), lit=[], dark=[(0.0, 0.105, 0.020), (-0.09, 0.205)])
    smoke(canvas, 0.215, 0.755, 4), smoke(canvas, 1.34, 0.775, 5)
    near.paint(canvas, dict(wall="#232c58", roof="#1b2149", trim="#3c4a80", lit="#ffcf74", tree="#1e2a50"), dict(wall="#7b5580", roof="#684772", trim="#a0718e", lit="#ffdf98", tree="#6b4e74"), 61)

    # a cat's silhouette on the ridge of the middle house, looking at the moon
    cat = Image.new("L", (W * 2, H * 2), 0)
    d = ImageDraw.Draw(cat)
    cx, cy, s = 0.852 * H * 2, 0.8015 * H * 2, 1.0
    d.ellipse([cx - 17 * s, cy - 44 * s, cx + 17 * s, cy + 4 * s], fill=255)
    d.ellipse([cx - 9 * s, cy - 66 * s, cx + 19 * s, cy - 40 * s], fill=255)
    d.polygon([(cx - 8 * s, cy - 56 * s), (cx - 7 * s, cy - 76 * s), (cx + 4 * s, cy - 64 * s)], fill=255)
    d.polygon([(cx + 7 * s, cy - 64 * s), (cx + 17 * s, cy - 76 * s), (cx + 18 * s, cy - 56 * s)], fill=255)
    d.line([(cx - 12 * s, cy - 4 * s), (cx - 32 * s, cy + 4 * s), (cx - 38 * s, cy + 22 * s), (cx - 30 * s, cy + 34 * s)], fill=255, width=int(8 * s), joint="curve")
    m = np.asarray(cat.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
    for c, q in zip(canvas, ("#191e44", "#5d406b")):
        c += (col(q) - c) * m[..., None]

    g = np.random.default_rng(3)
    tooth = gaussian_filter(g.normal(0, 1, (H, W)), 1.3) * 2.2
    grain = (g.normal(0, 1, (H, W)) * 0.009 + tooth * 0.010).astype(np.float32)[..., None]
    for name, c in zip(("sky_night", "sky_dawn"), canvas):
        im = Image.fromarray((np.clip(c * (1 + grain) + grain * 0.35, 0, 1) * 255 + g.random((H, W, 1))).clip(0, 255).astype(np.uint8))
        im.save(os.path.join(ROOT, "web", "assets", name + ".webp"), quality=90, method=6)
        im.resize((1024, 512), Image.LANCZOS).save(os.path.join(ROOT, "art", "build", "preview", name + ".png"))


if __name__ == "__main__":
    main()
