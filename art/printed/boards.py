"""Artwork for art/props/boards.py: the surfaces the hamsters play on. All of it is meant to be mixed in at low strength."""
from decals import *

CLEAR = (0, 0, 0, 0)          # drawing with this scratches ink away again


# ---------------------------------------------------------------------------------------------------------------- helpers
def curve(pts, n=10, closed=True):
    """Smooth line through points (Catmull-Rom)."""
    P, out, m = np.array(pts, float), [], len(pts)
    for i in range(m if closed else m - 1):
        a, b, c, d = (P[(i + k) % m] if closed else P[min(max(i + k, 0), m - 1)] for k in (-1, 0, 1, 2))
        for t in np.arange(n) / n:
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out if closed else out + [tuple(P[-1])]


def place(pts, x, y, s=1.0, turn=0.0):
    c, n = math.cos(math.radians(turn)) * s, math.sin(math.radians(turn)) * s
    return [(x + a * c - b * n, y + a * n + b * c) for a, b in pts]


def arc_text(p, cx, cy, r, s, size, color, mid=-90, spacing=0.0, font="Baloo2", weight=700):
    """Text along a circle. mid: angle of its middle; below the centre it reads left to right with its feet outwards."""
    f = ImageFont.truetype(os.path.join(FONTS, font + ".ttf"), int(size * S))
    if font == "Baloo2":
        f.set_variation_by_axes([weight])
    low = math.sin(math.radians(mid)) < 0
    ws = [f.getlength(c) / S + spacing for c in s]
    q, up = -sum(ws) / 2, f.getmetrics()[0]
    for c, w in zip(s, ws):
        a = math.radians(mid) + (q + w / 2) / r * (1 if low else -1)
        q += w
        k = int(size * S * 2)
        t = Image.new("RGBA", (2 * k, 2 * k), CLEAR)
        ImageDraw.Draw(t).text((k - (w - spacing) * S / 2, k - up + size * S * 0.30), c, font=f, fill=color)
        t = t.rotate(math.degrees(a) + (90 if low else -90), resample=Image.BICUBIC)
        X, Y = p.P([(cx + r * math.cos(a), cy + r * math.sin(a))])[0]
        p.im.alpha_composite(t, (int(X - k), int(Y - k)))
    p.d = ImageDraw.Draw(p.im)


def oak_leaf(length=1.0, width=0.5, lobes=3.5, n=60):
    """Outline from the stalk (0, 0) to the tip (length, 0)."""
    side = []
    for k in range(n + 1):
        t = k / n
        w = math.sin(math.pi * min(1, t ** 0.85)) ** 0.7 * (0.72 + 0.28 * math.cos(2 * math.pi * (lobes * t - 0.5)))
        side.append((t * length, width / 2 * w))
    return side + [(x, -y) for x, y in side[-2:0:-1]]


def leaf(p, x, y, length, turn, color, width=0.5, vein=5, oak=True):
    shape = oak_leaf(length, length * width) if oak else curve([(0, 0), (length * 0.4, length * width / 2), (length, 0), (length * 0.4, -length * width / 2)])
    p.poly(place(shape, x, y, 1, turn), color)
    p.line(place([(0, 0), (length * 0.82, 0)], x, y, 1, turn), CLEAR, vein)
    p.line(place([(-length * 0.16, 0), (0, 0)], x, y, 1, turn), color, vein * 1.6)


def acorn(p, x, y, s, color, turn=0, gap=6):
    """About 2.2 s wide and 3 s tall."""
    put = lambda pts: place(pts, x, y, s, turn)
    p.line(put(curve([(0, 1.0), (0.05, 1.35), (0.26, 1.62)], closed=False)), color, 0.24 * s)
    p.poly(put(curve([(-0.92, 0.30), (-0.88, -0.35), (-0.50, -0.95), (-0.10, -1.22), (0, -1.45), (0.10, -1.22), (0.50, -0.95), (0.88, -0.35), (0.92, 0.30)])), color)
    p.line(put(curve([(-0.58, -0.05), (-0.50, -0.45), (-0.28, -0.80)], closed=False)), CLEAR, 0.10 * s)
    cap = put(curve([(-1.18, 0.22), (-1.10, 0.62), (-0.62, 1.02), (0, 1.14), (0.62, 1.02), (1.10, 0.62), (1.18, 0.22), (0.6, 0.12), (0, 0.08), (-0.6, 0.12)]))
    p.line(cap, CLEAR, gap * 2.4, closed=True)
    p.poly(cap, color)
    for k in range(-3, 4):                                        # scales of the cap
        p.line(put(curve([(k * 0.33 - 0.38, 0.16), (k * 0.29, 0.58), (k * 0.22 + 0.24, 1.02)], closed=False)), CLEAR, gap * 0.62)
        p.line(put(curve([(k * 0.33 + 0.38, 0.16), (k * 0.29, 0.58), (k * 0.22 - 0.24, 1.02)], closed=False)), CLEAR, gap * 0.62)


def flower(p, x, y, r, petal, heart, n=5, turn=0):
    for k in range(n):
        a = turn + 360 * k / n
        p.poly(place(curve([(0.12, 0), (0.55, 0.36), (0.98, 0.20), (0.98, -0.20), (0.55, -0.36)]), x, y, r, a), petal)
    p.circle(x, y, r * 0.24, fill=heart)


# ---------------------------------------------------------------------------------------------------------- cutting board
@decal("boards_acorn", 1000, 1000, worn=0.35)
def _(p):
    c = "#2a1d22"
    p.circle(500, 500, 478, line=c, width=16)
    p.circle(500, 500, 446, line=c, width=6)
    for turn in (208, 158):
        leaf(p, 385, 560, 250, turn, c, 0.56, 7)
    for turn in (-28, 22):
        leaf(p, 615, 560, 250, turn, c, 0.56, 7)
    acorn(p, 500, 560, 132, c, 0, 9)
    arc_text(p, 500, 500, 366, "Crumbs welcome", 92, c, -90, 3)
    for a in (35, 60, 120, 145):
        p.star(500 + 372 * math.cos(math.radians(a)), 500 + 372 * math.sin(math.radians(a)), 22, c, 4, 0.34)
    p.star(500, 872, 34, c, 4, 0.34)


@decal("boards_knife", 1800, 1140, worn=0.5, wobble=0.6)
def _(p):
    r = np.random.default_rng(11)
    for cx, cy, n, a0 in ((420, 800, 15, 62), (1330, 330, 17, 118), (1240, 850, 8, 80), (500, 280, 7, 100)):
        for k in range(n):
            x, y, a, l = cx + r.normal(0, 130), cy + r.normal(0, 95), math.radians(a0 + r.normal(0, 9)), r.uniform(60, 240)
            p.line([(x - l * math.cos(a) / 2, y - l * math.sin(a) / 2), (x + 3, y), (x + l * math.cos(a) / 2, y + l * math.sin(a) / 2)], "#b3a0a0", r.uniform(1.6, 3.4))


# ------------------------------------------------------------------------------------------------------------------ ruler
@decal("boards_ruler", 1560, 420, worn=0.35, wobble=1.5)
def _(p):
    c, U = "#e6d6b8", 300
    x0 = 90                                                       # the ruler starts counting here
    for k in range(0, 46):
        x = x0 + k * 30
        l = 118 if k % 10 == 0 else 84 if k % 5 == 0 else 54
        p.line([(x, 34), (x, 34 + l)], c, 8 if k % 5 == 0 else 5)
    for k in range(1, 5):
        p.text(x0 + k * 300, 200, str(k), 104, c)
    p.text(700, 330, "measure twice, nibble once", 82, c, "PatrickHand")


# ------------------------------------------------------------------------------------------------------------------- tray
def frame_line(p, inset, r, color, width):
    p.rect(inset, inset, p.w - inset, p.h - inset, r, line=color, width=width)


@decal("boards_tray_line", 2200, 1400, worn=0.25, wobble=1.5)
def _(p):
    frame_line(p, 42, 44, "#e8dcc0", 13)
    frame_line(p, 72, 30, "#e8dcc0", 4)


@decal("boards_tray", 2200, 1400, worn=0.2)
def _(p):
    c = "#a9c4b4"
    m, w, h = 152, p.w, p.h
    def vine(a, b, n):                                            # a waving stem with leaves and buds from a to b
        a, b = np.array(a, float), np.array(b, float)
        L = np.linalg.norm(b - a)
        u = (b - a) / L
        v = np.array([-u[1], u[0]])
        at = lambda t: a + u * L * t + v * 22 * math.sin(2 * math.pi * n / 2 * t)
        p.line([tuple(at(k / 160)) for k in range(161)], c, 6)
        turn = math.degrees(math.atan2(u[1], u[0]))
        for k in range(n):
            t, s = (k + 0.5) / n, 1 if k % 2 == 0 else -1
            x, y = at(t)
            leaf(p, x, y, 84, turn + 48 * s, c, 0.46, 4, oak=False)
            leaf(p, x - u[0] * 14, y - u[1] * 14, 66, turn + 128 * s, c, 0.46, 4, oak=False)
            x, y = at(t + 0.22 / n) - v * s * 34
            p.line([tuple(at(t + 0.1 / n)), (x, y)], c, 4)
            p.star(x, y, 17, c, 5, 0.6)
    vine((m + 120, m), (w - m - 120, m), 14), vine((w - m - 120, h - m), (m + 120, h - m), 14)
    vine((m, h - m - 120), (m, m + 120), 8), vine((w - m, m + 120), (w - m, h - m - 120), 8)
    for x in (m, w - m):
        for y in (m, h - m):
            flower(p, x, y, 74, c, "#d9cfa6", 6, 15)
            p.circle(x, y, 26, line="#3a6266", width=5)
    # in the middle a teapot, hardly visible
    x, y, c = w / 2, h / 2 - 10, "#6f948f"
    p.poly(curve([(x - 150, y + 40), (x - 120, y - 90), (x, y - 125), (x + 120, y - 90), (x + 150, y + 40), (x + 90, y + 112), (x, y + 128), (x - 90, y + 112)]), c)
    p.line(curve([(x + 130, y - 40), (x + 205, y + 0), (x + 222, y + 70), (x + 262, y + 98)], closed=False), c, 34)
    p.line(curve([(x - 125, y + 85), (x - 225, y + 88), (x - 232, y - 5), (x - 135, y - 52)], closed=False), c, 20)
    p.line(curve([(x - 112, y + 96), (x, y + 116), (x + 112, y + 96)], closed=False), CLEAR, 7)
    p.circle(x, y + 146, 21, fill=c)
    leaf(p, x - 66, y - 8, 134, 14, CLEAR, 0.5, 1, oak=False)
    p.line([(x - 60, y - 6), (x + 44, y + 20)], c, 5)


# ------------------------------------------------------------------------------------------------------------------ shelf
@decal("boards_shelf_paper", 2880, 156, worn=0.2, wobble=1.0)
def _(p):
    """Shelf paper, 24 x 1.3 units at 120 pixels; scallops are 1.5 units wide, their valleys at multiples of 1.5."""
    red, dot = "#a4596a", "#4a4560"
    p.rect(-20, 118, 2900, 126, fill=red), p.rect(-20, 132, 2900, 136, fill=red)
    for k in range(16):
        x = 90 + 180 * k
        if k % 2:
            acorn(p, x, 74, 19, red, 0, 2.5)
        else:
            flower(p, x, 76, 31, red, "#d9b25c", 5, 90)
        for a in range(-72, 73, 24):                              # punched holes along the scallop
            p.circle(x + 72 * math.sin(math.radians(a)), 84 - 64 * math.cos(math.radians(a)), 5.5, fill=dot)
        p.circle(x + 90, 98, 5.5, fill=dot)


@decal("boards_shelf_marks", 2400, 1300, worn=0.5, wobble=2.0)
def _(p):
    """Things that stood here for a long time: a jam jar, a square tin."""
    c = "#a9a3c4"
    p.circle(700, 330, 118, line=c, width=9), p.circle(712, 336, 108, line=c, width=4)
    p.circle(1530, 520, 96, line=c, width=8)
    p.rect(1700, 180, 1960, 400, 26, line=c, width=7)
    for k, (x, y) in enumerate(((330, 1120), (360, 1096), (2110, 1010), (2132, 1048))):
        p.line([(x - 40, y - 18), (x + 45, y + 14)], c, 3)


# ------------------------------------------------------------------------------------------------------------- game board
@decal("boards_pitch", 2440, 1440, worn=0.5, wobble=3.0)
def _(p):
    c, U = "#e8dcbc", 100
    X, Y = lambda x: (x + 12.2) * U, lambda y: (y + 7.2) * U
    w = 12
    p.rect(X(-11.75), Y(-6.75), X(11.75), Y(6.75), 20, line=c, width=w)
    p.circle(X(0), Y(0), 260, line=c, width=w)
    for s in (-1, 1):
        a, b = sorted((X(s * 11.75), X(s * 6.7)))
        p.rect(a, Y(-3.6), b, Y(3.6), 14, line=c, width=w)
        q = [(X(s * 6.7) - s * 130 * math.cos(math.radians(t)), Y(0) + 150 * math.sin(math.radians(t))) for t in range(-90, 91, 6)]
        p.line(q, c, w)
        for t in (-1, 1):                                         # corners
            q = [(X(s * 11.75) - s * 90 * math.cos(math.radians(k)), Y(t * 6.75) - t * 90 * math.sin(math.radians(k))) for k in range(0, 91, 6)]
            p.line(q, c, w)
            leaf(p, X(s * 9.3), Y(t * 5.45), 170, math.degrees(math.atan2(-t * 0.35, -s)), c, 0.52, 6)
    # a walnut on the centre spot, split by the fold
    x, y = X(0), Y(0)
    shell = curve([(0, 1.12), (0.62, 0.92), (0.98, 0.30), (0.92, -0.42), (0.46, -0.96), (0, -1.12), (-0.46, -0.96), (-0.92, -0.42), (-0.98, 0.30), (-0.62, 0.92)])
    p.line(place(shell, x, y, 150), c, 11, closed=True)
    for s in (-1, 1):
        p.line(place(curve([(s * 0.16, 0.95), (s * 0.12, 0.4), (s * 0.18, -0.2), (s * 0.12, -0.95)], closed=False), x, y, 150), c, 7)
        for q in ([(0.40, 0.72), (0.52, 0.45), (0.36, 0.22), (0.50, 0.0)], [(0.74, 0.38), (0.66, 0.10), (0.78, -0.16)], [(0.36, -0.22), (0.54, -0.42), (0.38, -0.70)]):
            p.line(place(curve([(s * a, b) for a, b in q], closed=False), x, y, 150), c, 7)


@decal("boards_rim_stripe", 2560, 1560, worn=0.45, wobble=1.5)
def _(p):
    """Painted trim on the rims: long dashes and diamonds, 25.6 x 15.6 units."""
    a, b = "#8f5a55", "#4f6f70"
    m = 31
    def row(x0, y0, x1, y1, n):
        for k in range(n):
            t0, t1, tm = (k + 0.17) / n, (k + 0.83) / n, (k + 1) / n
            q = lambda t: (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
            p.line([q(t0), q(t1)], a, 13)
            if k < n - 1:
                p.star(*q(tm), 17, b, 4, 0.72)
    row(m + 40, m, 1230, m, 8), row(1330, m, 2520 - m, m, 8), row(m + 40, 1560 - m, 1230, 1560 - m, 8), row(1330, 1560 - m, 2520 - m, 1560 - m, 8)
    row(m, m + 40, m, 1520 - m, 10), row(2560 - m, m + 40, 2560 - m, 1520 - m, 10)


@decal("boards_cup", 2400, 130, worn=0.4, wobble=1.5)
def _(p):
    """Lettering on the front rim, 24 x 1.3 units."""
    c = "#d9c7a0"
    p.text(620, 66, "The Walnut Cup", 100, c)
    acorn(p, 200, 62, 26, c, 0, 3), acorn(p, 1040, 62, 26, c, 0, 3)
    p.text(1810, 66, "no gnawing the goalposts", 78, c, "PatrickHand")


# ------------------------------------------------------------------------------------------------------------------- sill
@decal("boards_sill_flowers", 2560, 720, worn=0.4, wobble=2.0)
def _(p):
    """32 x 9 units at 80 pixels: folk-art flowers near the ends."""
    X, Y = lambda x: (x + 16) * 80, lambda y: (y + 4.5) * 80
    for x, y, s in ((-14.4, 3.0, 1), (14.5, -2.7, -1), (-14.6, -3.0, 1)):
        x, y = X(x), Y(y)
        for turn, l in ((-12, 92), (32, 76), (150, 80), (205, 88)):
            leaf(p, x, y, l * 1.25, turn if s > 0 else 180 - turn, "#8fa58c", 0.42, 4, oak=False)
        flower(p, x, y, 58, "#a792ab", "#bda177", 6, 10)
        p.circle(x, y, 24, line="#59657f", width=4)


@decal("boards_sill_ring", 300, 300, worn=0.65, wobble=2.5)
def _(p):
    p.circle(150, 150, 134, line="#3b3444", width=15)
    p.circle(153, 147, 118, line="#3b3444", width=4)


@decal("boards_claws", 400, 240, worn=0.15, wobble=1.0)
def _(p):
    """The cat was here."""
    for k in range(4):
        x = 90 + 62 * k
        l = (150, 190, 180, 130)[k]
        pts = curve([(x + 34, 215 - 8 * k), (x + 12, 215 - 8 * k - l * 0.5), (x - 16, 215 - 8 * k - l)], 8, closed=False)
        n = len(pts)
        w = [10 * math.sin(math.pi * min(1, 0.12 + 0.88 * i / n)) ** 0.8 for i in range(n)]
        p.poly([(a - q / 2, b) for (a, b), q in zip(pts, w)] + [(a + q / 2, b) for (a, b), q in list(zip(pts, w))[::-1]], "#96786a")


# --------------------------------------------------------------------------------------------------------------- tin lid
def snowflake(p, x, y, r, color, turn=0, width=7):
    for k in range(6):
        a = turn + 60 * k
        p.line(place([(0, 0), (1, 0)], x, y, r, a), color, width)
        for t, l in ((0.45, 0.30), (0.72, 0.22)):
            for s in (-1, 1):
                p.line(place([(t, 0), (t + l * 0.6, s * l)], x, y, r, a), color, width * 0.8)
    p.circle(x, y, min(r * 0.16, width * 2.2), fill=color)


def biscuit(p, x, y, r, kind, color, turn=0):
    put = lambda pts: place(pts, x, y, r, turn)
    if kind == 0:                                                 # scalloped, with holes
        p.poly(put([((0.94 + 0.07 * math.cos(12 * a)) * math.cos(a), (0.94 + 0.07 * math.cos(12 * a)) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 120)]), color)
        for a, b in ((0, 0), (0.42, 0.42), (-0.42, 0.42), (0.42, -0.42), (-0.42, -0.42)):
            p.circle(*put([(a, b)])[0], r * 0.09, fill=CLEAR)
    elif kind == 1:                                               # heart
        p.poly(put(curve([(0, -0.95), (0.62, -0.38), (0.96, 0.22), (0.72, 0.72), (0.28, 0.72), (0, 0.42), (-0.28, 0.72), (-0.72, 0.72), (-0.96, 0.22), (-0.62, -0.38)])), color)
        p.line(put(curve([(0, -0.62), (0.40, -0.22), (0.66, 0.20), (0.50, 0.46), (0.26, 0.44), (0, 0.16), (-0.26, 0.44), (-0.50, 0.46), (-0.66, 0.20), (-0.40, -0.22)])), CLEAR, 5, closed=True)
    elif kind == 2:                                               # star
        p.poly(put(curve([((1.0 if k % 2 == 0 else 0.60) * math.cos(math.radians(90 + 36 * k)), (1.0 if k % 2 == 0 else 0.60) * math.sin(math.radians(90 + 36 * k))) for k in range(10)], 6)), color)
        p.circle(x, y, r * 0.26, line=CLEAR, width=5)
    else:                                                         # a gingerbread hamster
        for s in (-1, 1):
            p.circle(*put([(s * 0.62, 0.62)])[0], r * 0.34, fill=color)
            p.circle(*put([(s * 0.62, 0.62)])[0], r * 0.15, fill=CLEAR)
        p.poly(put(curve([(0, 0.82), (0.62, 0.62), (0.98, -0.12), (0.62, -0.72), (0, -0.84), (-0.62, -0.72), (-0.98, -0.12), (-0.62, 0.62)])), color)
        for s in (-1, 1):
            p.circle(*put([(s * 0.36, 0.14)])[0], r * 0.10, fill=CLEAR)
            p.line(put(curve([(0, -0.22), (s * 0.12, -0.36), (s * 0.28, -0.28)], closed=False)), CLEAR, 4)


@decal("boards_tin", 2120, 2120, worn=0.25)
def _(p):
    """Lid of the biscuit tin, radius 10.6 units at 100 pixels."""
    c, C = "#b9b4cf", 1060
    n = 22                                                        # the lettering takes the place of the front ones
    for k in range(n):
        a = -90 + 360 * (k + 0.5) / n
        if abs(a + 90) < 48 or abs(a - 270) < 48:
            continue
        x, y = C + 862 * math.cos(math.radians(a)), C + 862 * math.sin(math.radians(a))
        if k % 2:
            snowflake(p, x, y, 86, c, a, 9)
        else:
            biscuit(p, x, y, 70, (k // 2) % 4, c, a - 90)
    for k in range(48):                                           # inner ring of tiny ticks
        a = math.radians(7.5 * k)
        r0, r1 = 716, 716 + (26 if k % 2 else 44)
        p.line([(C + r0 * math.cos(a), C + r0 * math.sin(a)), (C + r1 * math.cos(a), C + r1 * math.sin(a))], c, 6)
    snowflake(p, C, C, 470, c, 30, 18)


@decal("boards_tin_gold", 2120, 2120, worn=0.45)
def _(p):
    g, C = "#c9a05a", 1060
    p.circle(C, C, 1006, line=g, width=10)
    p.circle(C, C, 700, line=g, width=6)
    arc_text(p, C, C, 850, "Winter biscuits", 200, g, -90, 6)
    for s in (-1, 1):
        a = math.radians(-90 + 44.5 * s)
        p.star(C + 850 * math.cos(a), C + 850 * math.sin(a), 34, g, 4, 0.36)
