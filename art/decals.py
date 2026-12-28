"""Draws the printed and painted artwork that goes onto props: book covers, labels, patterns. Runs in the system Python.

    python art/decals.py [name ...]     writes art/build/decals/<name>.png (transparent background)

The drawings themselves are functions in art/printed/*.py marked with @decal(name, width, height).

Everything looks printed by hand: lines waver a little and the ink is slightly worn.
"""
import glob, importlib.util, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "build", "decals")
FONTS = os.path.join(HERE, "..", "web", "fonts")
S = 3  # supersampling
PAPER, INK, WALNUT, GINGER, BLUEBELL, BERRY, LEAF, BUTTER, TERRA, CLAY = "#F6EBD3 #2B2A3A #8A5A3B #E08A3C #5B7FC7 #B8406A #7E9F5B #F2C250 #C4694A #D9C3A0".split()
DECALS = {}


def decal(name, w, h, worn=0.25, wobble=2.0):
    """w, h in pixels. The function gets a Pen that works in those pixels, y up like in the 3D world."""
    def deco(f):
        DECALS[name] = (f, w, h, worn, wobble)
        return f
    return deco


class Pen:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def P(self, pts):
        return [(x * S, (self.h - y) * S) for x, y in pts]

    def poly(self, pts, fill):
        self.d.polygon(self.P(pts), fill=fill)

    def line(self, pts, color, width=4, closed=False):
        p = self.P(list(pts) + ([pts[0], pts[1]] if closed else []))
        self.d.line(p, fill=color, width=int(width * S), joint="curve")
        r = width * S / 2
        for x, y in p:
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=color)

    def circle(self, x, y, r, fill=None, line=None, width=4):
        X, Y = self.P([(x, y)])[0]
        self.d.ellipse([X - r * S, Y - r * S, X + r * S, Y + r * S], fill=fill, outline=line, width=int(width * S))

    def rect(self, x0, y0, x1, y1, r=0, fill=None, line=None, width=4):
        (a, b), (c, d) = self.P([(x0, y1), (x1, y0)])
        self.d.rounded_rectangle([a, b, c, d], r * S, fill=fill, outline=line, width=int(width * S))

    def star(self, x, y, r, color, n=5, inner=0.45, turn=90):
        self.poly([(x + (r if k % 2 == 0 else r * inner) * math.cos(math.radians(turn + 180 * k / n)), y + (r if k % 2 == 0 else r * inner) * math.sin(math.radians(turn + 180 * k / n))) for k in range(2 * n)], color)

    def moon(self, x, y, r, color, bite=0.42, turn=30):
        """Crescent: a disc with a smaller disc taken out."""
        m = Image.new("L", self.im.size, 0)
        d = ImageDraw.Draw(m)
        X, Y = self.P([(x, y)])[0]
        d.ellipse([X - r * S, Y - r * S, X + r * S, Y + r * S], fill=255)
        a = math.radians(turn)
        X2, Y2, q = X + r * S * bite * 1.15 * math.cos(a), Y - r * S * bite * 1.15 * math.sin(a), r * S * 0.86
        d.ellipse([X2 - q, Y2 - q, X2 + q, Y2 + q], fill=0)
        self.im.paste(Image.new("RGBA", self.im.size, color), (0, 0), m)
        self.d = ImageDraw.Draw(self.im)

    def text(self, x, y, s, size, color, font="Baloo2", weight=700, rot=0, spacing=0, max_w=None):
        """Centred on (x, y)."""
        while True:
            f = ImageFont.truetype(os.path.join(FONTS, font + ".ttf"), int(size * S))
            if font == "Baloo2":
                f.set_variation_by_axes([weight])
            ws = [f.getlength(c) + spacing * S for c in s] if spacing else [f.getlength(s)]
            total = sum(ws) - (spacing * S if spacing else 0)
            if not max_w or total <= max_w * S:
                break
            size *= 0.96
        up, down = f.getmetrics()
        t = Image.new("RGBA", (int(total) + 40 * S, up + down + 20 * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(t)
        if spacing:
            q = 20 * S
            for c, w in zip(s, ws):
                d.text((q, 10 * S), c, font=f, fill=color)
                q += w
        else:
            d.text((20 * S, 10 * S), s, font=f, fill=color)
        box = t.getbbox()
        t = t.crop((box[0], box[1], box[2], box[3])).rotate(rot, expand=True, resample=Image.BICUBIC)
        X, Y = self.P([(x, y)])[0]
        self.im.alpha_composite(t, (int(X - t.width / 2), int(Y - t.height / 2)))
        self.d = ImageDraw.Draw(self.im)

    def sprig(self, x, y, length, angle, color, leaves=5, size=16, width=4):
        """A little branch with leaves."""
        a = math.radians(angle)
        at = lambda t: (x + length * t * math.cos(a) - 0.12 * length * math.sin(3 * t) * math.sin(a), y + length * t * math.sin(a) + 0.12 * length * math.sin(3 * t) * math.cos(a))
        self.line([at(k / 12) for k in range(13)], color, width)
        for k in range(leaves):
            t = (k + 1) / (leaves + 0.4)
            px, py = at(t)
            for side in (-1, 1):
                b = a + side * 0.85
                tip = (px + size * 1.9 * math.cos(b), py + size * 1.9 * math.sin(b))
                n = (-math.sin(b), math.cos(b))
                mid = ((px + tip[0]) / 2, (py + tip[1]) / 2)
                pts = [(px, py)] + [(mid[0] + n[0] * size * 0.5 * q, mid[1] + n[1] * size * 0.5 * q) for q in (1,)] + [tip] + [(mid[0] - n[0] * size * 0.5, mid[1] - n[1] * size * 0.5)]
                self.poly(pts, color)


def smooth_noise(h, w, cell, rng):
    g = rng.random((max(2, h // cell + 2), max(2, w // cell + 2))).astype(np.float32)
    return np.asarray(Image.fromarray(g).resize((w, h), Image.BICUBIC))


def finish(im, w, h, worn, wobble, seed):
    rng = np.random.default_rng(seed)
    a = np.asarray(im.resize((w, h), Image.LANCZOS)).astype(np.float32)
    if wobble:
        from scipy.ndimage import map_coordinates
        dx, dy = [(smooth_noise(h, w, 22, rng) - 0.5) * 2 * wobble for _ in range(2)]
        Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
        a = np.stack([map_coordinates(a[..., k], [Y + dy, X + dx], order=1, mode="nearest") for k in range(4)], -1)
    if worn:
        n = smooth_noise(h, w, 5, rng) * 0.6 + smooth_noise(h, w, 60, rng) * 0.4
        a[..., 3] *= 1 - np.clip((n - (0.78 - 0.35 * worn)) * 5, 0, 1) * min(1, worn * 2.2)
    from scipy.ndimage import gaussian_filter
    # colour bleeds into transparent pixels so that filtering does not darken the outlines
    solid = a[..., 3:] > 8
    rgb, m = a[..., :3] * solid, solid.astype(np.float32)
    for r in (2, 6, 20):
        blur = lambda q: gaussian_filter(q, (r, r, 0))
        b, bm = blur(rgb), blur(m)
        rgb = np.where(m > 0, rgb, np.where(bm > 1e-3, b / np.maximum(bm, 1e-3), 0))
        m = np.maximum(m, (bm > 1e-3).astype(np.float32))
    a[..., :3] = rgb
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def stitch_row(p, x0, y0, x1, y1, color, length=26, gap=20, width=7, shadow="#2f2b40"):
    n = max(1, round(math.hypot(x1 - x0, y1 - y0) / (length + gap)))
    ux, uy = (x1 - x0) / n, (y1 - y0) / n
    g = gap / (length + gap) / 2
    for k in range(n):
        a, b = (x0 + ux * (k + g), y0 + uy * (k + g)), (x0 + ux * (k + 1 - g), y0 + uy * (k + 1 - g))
        p.line([(a[0] + 2, a[1] - 3), (b[0] + 2, b[1] - 3)], shadow, width + 3)
    for k in range(n):
        a, b = (x0 + ux * (k + g), y0 + uy * (k + g)), (x0 + ux * (k + 1 - g), y0 + uy * (k + 1 - g))
        p.line([a, b], color, width)


def stitch_circle(p, x, y, r, color, **k):
    n = 72
    pts = [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n + 1)]
    m = max(8, round(2 * math.pi * r / 46))
    for i in range(m):
        a, b = 2 * math.pi * (i + 0.2) / m, 2 * math.pi * (i + 0.8) / m
        q = [(x + r * math.cos(a + (b - a) * j / 4), y + r * math.sin(a + (b - a) * j / 4)) for j in range(5)]
        p.line([(u + 2, v - 3) for u, v in q], "#2f2b40", k.get("width", 7) + 3)
        p.line(q, color, k.get("width", 7))


def load_all():
    for f in sorted(glob.glob(os.path.join(HERE, "printed", "*.py"))):
        spec = importlib.util.spec_from_file_location("printed_" + os.path.basename(f)[:-3], f)
        spec.loader.exec_module(importlib.util.module_from_spec(spec))


if __name__ == "__main__":
    sys.modules["decals"] = sys.modules["__main__"]  # art/printed/*.py import this very module
    os.makedirs(OUT, exist_ok=True)
    load_all()
    names = sys.argv[1:] or list(DECALS)
    for i, n in enumerate(names):
        f, w, h, worn, wobble = DECALS[n]
        p = Pen(w, h)
        f(p)
        finish(p.im, w, h, worn, wobble, sum(map(ord, n))).save(os.path.join(OUT, n + ".png"))
    print("decals:", *names)
