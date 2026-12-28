"""Makes the surfaces the interface is printed on: paper grain, cork, wood grain, stamp ink, crayon wax. All tile seamlessly.

    python web/assets/paper/make.py [name ...]     writes web/assets/paper/<name>.webp (needs numpy and PIL)

grain and wood are see-through overlays (dark and light specks), so CSS can put them on any colour. ink and crayon are masks.
"""
import os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SHEETS = {}


def sheet(f):
    SHEETS[f.__name__] = f
    return f


def noise(h, w, lo, hi, rng, stretch=(1, 1)):
    """Seamless noise with waves between lo and hi cycles per 100 pixels, mean 0, deviation 1. stretch slows it down in y, x."""
    fy, fx = np.fft.fftfreq(h)[:, None] * 100 * stretch[0], np.fft.fftfreq(w)[None] * 100 * stretch[1]
    r = np.hypot(fy, fx) + 1e-9
    band = 1 / (1 + (lo / r) ** 4) / (1 + (r / hi) ** 4) / r ** 0.6
    n = np.fft.ifft2(np.fft.fft2(rng.normal(size=(h, w))) * band).real
    return (n - n.mean()) / n.std()


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fibres(h, w, n, length, rng):
    """Short bent threads, seamless. Returns coverage 0..1."""
    out = np.zeros((h, w))
    for _ in range(n):
        x, y, a = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0, 2 * np.pi)
        bend, m = rng.normal(0, 0.035), int(rng.uniform(0.4, 1.4) * length)
        for k in range(m * 2):
            a += bend * 0.5
            x += np.cos(a) * 0.5
            y += np.sin(a) * 0.5
            i, j = int(np.floor(y)), int(np.floor(x))
            fy, fx = y - i, x - j
            v = np.sin(np.pi * k / (2 * m)) ** 0.5
            for di, dj, q in ((0, 0, (1 - fy) * (1 - fx)), (0, 1, (1 - fy) * fx), (1, 0, fy * (1 - fx)), (1, 1, fy * fx)):
                out[(i + di) % h, (j + dj) % w] = max(out[(i + di) % h, (j + dj) % w], q * v)
    return out


def overlay(v, dark, light, strength=1.0):
    """v < 0 darkens, v > 0 lightens."""
    v = np.clip(v * strength, -1, 1)
    c = np.where(v[..., None] < 0, np.array(dark), np.array(light))
    return np.dstack([c, np.abs(v) * 255])


def mask(a):
    return np.dstack([np.zeros((*a.shape, 3)), np.clip(a, 0, 1) * 255])


@sheet
def grain():
    """Paper: fine tooth, a few pressed-in fibres, faint clouds."""
    r, n = np.random.default_rng(5), 512
    v = 0.045 * noise(n, n, 12, 40, r) + 0.022 * noise(n, n, 3, 9, r) + 0.013 * noise(n, n, 0.3, 1.2, r)
    v = v - 0.20 * fibres(n, n, 80, 26, r) + 0.28 * fibres(n, n, 130, 30, r)
    return overlay(v, (92, 58, 40), (255, 255, 255)), 74


@sheet
def wood():
    """Grain and brush strokes for painted or oiled wood, running along x."""
    r, h, w = np.random.default_rng(8), 384, 768
    warp = 7 * noise(h, w, 0.2, 0.7, r)
    y = np.arange(h)[:, None] + warp
    lines = noise(h, w, 4, 14, r, (1, 26))
    rings = np.interp(y % h, np.arange(h), noise(1, h, 3, 12, r)[0], period=h)
    v = 0.045 * lines + 0.055 * rings - 0.10 * ss(1.1, 2.2, rings) + 0.022 * noise(h, w, 10, 40, r, (1, 7)) + 0.03 * noise(h, w, 0.4, 1.4, r, (1, 3))
    return overlay(v, (52, 24, 14), (255, 240, 214)), 78


@sheet
def cork():
    """Pin board: pressed crumbs in three sizes."""
    r, n = np.random.default_rng(3), 640
    from scipy.spatial import cKDTree
    yy, xx = np.mgrid[0:n, 0:n]
    q = np.column_stack([(xx + 2.2 * noise(n, n, 3, 10, r)).ravel(), (yy + 2.2 * noise(n, n, 3, 10, r)).ravel()])
    def crumbs(count):
        p = r.uniform(0, n, (count, 2))
        k = np.concatenate([p + (i * n, j * n) for i in (-1, 0, 1) for j in (-1, 0, 1)])
        d, i = cKDTree(k).query(q, k=2, workers=2)
        return (d[:, 1] - d[:, 0]).reshape(n, n), (i[:, 0] % count).reshape(n, n)
    gap, id_ = crumbs(2300)
    gap2, id2 = crumbs(9000)
    tone = r.normal(0, 1, 2300)[id_] * 0.62 + r.normal(0, 1, 9000)[id2] * 0.38 + 0.25 * noise(n, n, 14, 40, r)
    shade = 0.055 * tone - 0.10 * (1 - ss(0, 1.8, gap)) - 0.04 * (1 - ss(0, 1.2, gap2)) + 0.02 * noise(n, n, 0.3, 1, r)
    dark = (r.random(2300) < 0.060)[id_] * ss(0.4, 2.4, gap) * 0.55 + (r.random(9000) < 0.045)[id2] * ss(0.2, 1.4, gap2) * 0.5
    pale = (r.random(2300) < 0.07)[id_] * ss(0.4, 2.4, gap) * 0.35
    c = np.array((196, 152, 104.0)) * (1 + shade)[..., None]
    c = c + (np.array((112, 70, 44.0)) - c) * np.clip(dark, 0, 1)[..., None]
    c = c + (np.array((226, 192, 146.0)) - c) * np.clip(pale, 0, 1)[..., None]
    lit = noise(n, n, 5, 20, r)
    c = c * (1 + 0.03 * (lit - np.roll(lit, (1, 1), (0, 1))))[..., None]
    return np.dstack([c, np.full((n, n), 255.0)]), 82


@sheet
def ink():
    """How well a rubber stamp printed: starved patches, pinholes, a little paper tooth."""
    r, h, w = np.random.default_rng(12), 320, 640
    a = 1.02 - 0.75 * ss(0.9, 2.1, noise(h, w, 9, 30, r)) - 0.55 * ss(0.8, 2.4, noise(h, w, 1.2, 4, r)) * ss(-0.6, 1.2, noise(h, w, 14, 40, r))
    a -= 0.13 * ss(-0.5, 1.5, noise(h, w, 0.5, 1.6, r))
    return mask(a), 70


@sheet
def crayon():
    """Wax crayon on toothy paper."""
    r, n = np.random.default_rng(21), 256
    v = noise(n, n, 10, 26, r) + 0.45 * noise(n, n, 3, 8, r) + 0.5 * noise(n, n, 6, 30, r, (1, 5))
    return mask(0.30 + 0.70 * ss(-1.15, -0.1, v)), 70


if __name__ == "__main__":
    for name in sys.argv[1:] or SHEETS:
        px, q = SHEETS[name]()
        im = Image.fromarray(np.clip(px, 0, 255).astype(np.uint8), "RGBA")
        im = im.convert("RGB") if px[..., 3].min() == 255 else im
        path = os.path.join(HERE, name + ".webp")
        im.save(path, quality=q, alpha_quality=q, method=6)
        print(f"{name}: {im.size[0]}x{im.size[1]}, {os.path.getsize(path) // 1024} KB")
