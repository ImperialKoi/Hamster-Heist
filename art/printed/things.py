"""Artwork for art/props/things.py."""
from decals import *


def oval(p, x, y, a, b, color, turn=0):
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    p.poly([(x + a * math.cos(t) * c - b * math.sin(t) * s, y + a * math.cos(t) * s + b * math.sin(t) * c) for t in (k * math.pi / 24 for k in range(48))], color)


def arc(p, x, y, r, a0, a1, color, width, squash=1.0):
    p.line([(x + r * math.cos(math.radians(a0 + (a1 - a0) * k / 20)), y + squash * r * math.sin(math.radians(a0 + (a1 - a0) * k / 20))) for k in range(21)], color, width)


def curve(pts, closed=True, steps=8):
    """Smooth line through the points."""
    n, out = len(pts), []
    P = lambda i: np.array(pts[i % n] if closed else pts[min(max(i, 0), n - 1)], float)
    for i in range(n if closed else n - 1):
        a, b, c, d = P(i - 1), P(i), P(i + 1), P(i + 2)
        for k in range(steps):
            t = k / steps
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out if closed else out + [tuple(P(n - 1))]


def daisy(p, x, y, r, petal="#f3ead2", heart="#d9a441", n=9, turn=0):
    for k in range(n):
        a = turn + 360 * k / n
        oval(p, x + r * 0.62 * math.cos(math.radians(a)), y + r * 0.62 * math.sin(math.radians(a)), r * 0.42, r * 0.19, petal, a)
    p.circle(x, y, r * 0.30, fill=heart)


# ---------------------------------------------------------------------------------------------------------------- candle
@decal("things_candle", 640, 260, worn=0.05, wobble=1)
def _(p):
    p.rect(0, 0, 640, 260, 0, fill="#e9dcc0")
    p.rect(10, 10, 630, 250, 24, line="#96525c", width=7)
    p.text(320, 130, "Do not lick", 165, "#6b2f3c", weight=800, max_w=575)


# --------------------------------------------------------------------------------------------------------------- tea tin
@decal("things_tea_band", 2000, 250, worn=0.18, wobble=1.5)
def _(p):  # goes round the tin twice, so the ends must meet
    ink, leaf = "#4d4a63", "#75875a"
    p.rect(-20, -5, 2020, 255, 0, fill="#e6d8b8")
    for y in (15, 235):
        p.line([(-10, y), (2010, y)], "#b9785a", 10)
    p.text(1000, 128, "Chamomile dreams", 158, ink, max_w=1060)
    for s in (-1, 1):
        x = 1000 + s * 720
        p.sprig(x, 118, 160, 0, leaf, 4, 21, 7), p.sprig(x, 118, 160, 180, leaf, 4, 21, 7)
        daisy(p, x, 126, 84, "#fbf5e4", turn=10)
        for q, r in ((-150, 44), (150, 44)):
            daisy(p, x + q, 126 + 30 * s, r, "#fbf5e4", turn=30)
    p.moon(0, 125, 62, "#c79a4a", turn=35), p.moon(2000, 125, 62, "#c79a4a", turn=35)


@decal("things_tea_lid", 1200, 1200, worn=0.22)
def _(p):
    gold, moon, shade, ink = "#cda65c", "#e2cb94", "#c9ab72", "#4a4560"
    p.circle(600, 600, 560, line=gold, width=10)
    p.circle(600, 600, 530, line=gold, width=4)
    for k in range(12):
        a = math.radians(15 + 30 * k)
        x, y = 600 + 462 * math.cos(a), 600 + 462 * math.sin(a)
        if k % 2:
            daisy(p, x, y, 48, "#e8dfc8", gold, turn=k * 17)
        else:
            p.star(x, y, 32, gold, 4, 0.34)
    X, Y, R = 590, 555, 270
    p.circle(X, Y, R, fill=moon)
    oval(p, X - 120, Y - 175, 46, 30, shade, 20), oval(p, X + 170, Y - 130, 34, 24, shade, -30), oval(p, X + 40, Y - 215, 24, 16, shade)
    for s in (-1, 1):                                              # closed eyes, cheeks
        arc(p, X + s * 105, Y + 28, 58, 200, 340, ink, 15)
        for a in (215, 270, 325):
            c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
            p.line([(X + s * 105 + 58 * c, Y + 28 + 58 * d), (X + s * 105 + 82 * c, Y + 28 + 82 * d)], ink, 10)
        oval(p, X + s * 170, Y - 60, 44, 30, "#d08d74")
    arc(p, X, Y - 55, 46, 205, 335, ink, 14)
    cap = "#6f8460"                                                # nightcap
    p.poly(curve([(X - 262, Y + 105), (X - 215, Y + 225), (X - 100, Y + 335), (X + 60, Y + 380), (X + 230, Y + 345), (X + 335, Y + 240), (X + 372, Y + 110), (X + 330, Y + 100), (X + 290, Y + 180), (X + 250, Y + 160), (X + 100, Y + 130), (X - 100, Y + 120)]), cap)
    for q in ((-150, 150, -75, 340), (-20, 160, 65, 372), (110, 150, 205, 348)):
        p.line([(X + q[0], Y + q[1]), (X + (q[0] + q[2]) / 2 - 12, Y + (q[1] + q[3]) / 2), (X + q[2], Y + q[3])], "#a9b283", 24)
    p.line(curve([(X - 262, Y + 108), (X - 130, Y + 150), (X, Y + 165), (X + 130, Y + 158), (X + 250, Y + 122)], False), "#efe5cd", 58)
    p.circle(X + 350, Y + 88, 46, fill="#efe5cd")


# ------------------------------------------------------------------------------------------------------------ wooden box
@decal("things_box_star", 1000, 1000, worn=0.05, wobble=1.0)
def _(p):  # inlay: every point has a light and a dark half; a bit see-through so that the grain shows
    light, dark, line = (222, 184, 128, 205), (62, 36, 32, 225), (70, 42, 34, 215)
    p.circle(500, 500, 470, line=light, width=13)
    for n, r, q, turn in ((4, 330, 105, 45), (4, 430, 110, 90)):
        for k in range(n):
            a, h = math.radians(turn + 90 * k), math.radians(45)
            tip = (500 + r * math.cos(a), 500 + r * math.sin(a))
            for s, c in ((-1, light), (1, dark)):
                p.poly([(500, 500), (500 + q * math.cos(a + s * h), 500 + q * math.sin(a + s * h)), tip], c)
    p.circle(500, 500, 34, fill=light, line=line, width=8)


@decal("things_box_text", 1500, 220, worn=0.12, wobble=1.5)
def _(p):  # burnt in with a hot pin
    c = (44, 24, 26, 245)
    p.text(275, 112, "definitely", 170, c, "PatrickHand", max_w=560)
    p.text(1230, 112, "no nuts", 170, c, "PatrickHand")


# ---------------------------------------------------------------------------------------------------------------- block
def panel(p, back, line):
    p.rect(0, 0, 600, 600, 30, fill=back)
    p.rect(34, 34, 566, 566, 44, line=line, width=11)


@decal("things_block_acorn", 600, 600, worn=0.12, wobble=3)
def _(p):
    panel(p, "#6d8161", "#d9cda4")
    p.poly([(178, 330), (190, 230), (245, 150), (300, 105), (355, 150), (410, 230), (422, 330)], "#c08a52")
    oval(p, 245, 262, 20, 66, "#d9ad77", -12)
    oval(p, 300, 352, 160, 78, "#71503c")
    for y, n in ((330, 5), (365, 5), (398, 3)):
        for k in range(n):
            arc(p, 300 + (k - (n - 1) / 2) * 56, y, 24, 200, 340, "#a57d5a", 8)
    p.line([(300, 425), (308, 470), (335, 500)], "#71503c", 26)
    oval(p, 400, 478, 66, 28, "#b9c08a", 12)


@decal("things_block_moon", 600, 600, worn=0.12, wobble=3)
def _(p):
    panel(p, "#4e5d82", "#cfc8b4")
    p.moon(290, 295, 190, "#e0c582", turn=30)
    for x, y, r in ((420, 420, 40), (445, 250, 24), (340, 320, 26), (140, 465, 24)):
        p.star(x, y, r, "#ece2c8", 4, 0.36)


@decal("things_block_star", 600, 600, worn=0.12, wobble=3)
def _(p):
    panel(p, "#a5605a", "#ecd9b4")
    p.star(300, 288, 215, "#e3c078", 5, 0.52)
    p.star(300, 288, 140, "#efd9a4", 5, 0.52)


@decal("things_block_paw", 600, 600, worn=0.12, wobble=3)
def _(p):
    panel(p, "#c6a565", "#6d5140")
    c = "#5b4a52"
    oval(p, 300, 225, 118, 92, c)
    oval(p, 235, 195, 55, 50, c), oval(p, 365, 195, 55, 50, c)
    for x, y, t in ((155, 330, 25), (247, 420, 8), (353, 420, -8), (445, 330, -25)):
        oval(p, x, y, 43, 58, c, t)


@decal("things_block_h", 600, 600, worn=0.12, wobble=3)
def _(p):
    panel(p, "#5d7f80", "#e2d3ac")
    p.text(306, 300, "H", 470, "#3b5054", weight=800)
    p.text(294, 312, "H", 470, "#eee2c6", weight=800)


@decal("things_block_cat", 600, 600, worn=0.10, wobble=3)
def _(p):
    panel(p, "#8d6f88", "#e6d5c0")
    c, pink = "#37323f", "#c98b93"
    for s in (-1, 1):
        p.poly([(300 + s * 40, 370), (300 + s * 172, 270), (300 + s * 170, 480)], c)
        p.poly([(300 + s * 90, 385), (300 + s * 150, 340), (300 + s * 148, 435)], pink)
    oval(p, 300, 270, 185, 150, c)
    for s in (-1, 1):
        oval(p, 300 + s * 82, 295, 47, 43, "#e3c36a"), oval(p, 300 + s * 78, 293, 14, 36, "#241f2b")
        arc(p, 300 + s * 24, 214, 24, 180, 360, "#e6d5c0", 8)
        for k in (-1, 0, 1):
            p.line([(300 + s * 110, 222 + 14 * k), (300 + s * 228, 218 + 34 * k)], "#e6d5c0", 7)
    p.poly([(276, 246), (324, 246), (300, 216)], pink)


# --------------------------------------------------------------------------------------------------------------- eraser
@decal("things_oops", 1000, 1150, worn=0.10)
def _(p):
    blue = "#50637f"
    p.rect(0, 0, 1000, 1150, 0, fill="#e8dcc0")
    p.rect(0, 990, 1000, 1070, 0, fill=blue), p.rect(0, 80, 1000, 160, 0, fill=blue)
    p.text(500, 610, "Oops", 440, blue, weight=800, max_w=880)
    p.text(500, 315, "try again", 170, "#a45c5c", "PatrickHand")


# ---------------------------------------------------------------------------------------------------------------- cards
def hammy(p, x, y, s, body, back, flip=1, turn=0):
    """A sitting hamster with a seed, s = half its height."""
    c, d = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    at = lambda u, v: (x + s * (flip * u * c - v * d), y + s * (flip * u * d + v * c))
    o = lambda u, v, a, b, col, t=0: oval(p, *at(u, v), a * s, b * s, col, turn + flip * t)
    o(-0.52, 0.72, 0.22, 0.22, body), o(0.20, 0.86, 0.22, 0.22, body)
    o(-0.12, -0.38, 0.78, 0.66, body), o(0.02, 0.34, 0.66, 0.54, body)
    o(-0.86, -0.72, 0.13, 0.13, body), o(0.34, -0.98, 0.30, 0.12, body)
    o(0.30, 0.44, 0.10, 0.12, back), o(-0.18, 0.44, 0.10, 0.12, back), o(0.08, 0.22, 0.08, 0.06, back)
    o(0.34, -0.26, 0.19, 0.24, back, 20), o(0.34, -0.10, 0.23, 0.10, back, 20)


@decal("things_card_back", 1400, 1000, worn=0.04, wobble=2)
def _(p):
    back, vine, pale = "#5b4c66", "#a797a0", "#cbb9ab"
    p.rect(0, 0, 1400, 1000, 80, fill="#d9caac")
    p.rect(52, 52, 1348, 948, 56, fill=back)
    p.rect(82, 82, 1318, 918, 40, line=pale, width=8)
    for q in (0, 1):                                               # the same upside down, like on real cards
        T = (lambda x, y: (x, y)) if not q else (lambda x, y: (1400 - x, 1000 - y))
        A = lambda a: a + 180 * q
        wave = [T(170 + k * 10.6, 330 + 70 * math.sin(k * 0.0628 * 2)) for k in range(101)]
        p.line(wave, vine, 10)
        for k in range(5, 100, 9):
            x, y = wave[k]
            up = 1 if (k // 9) % 2 else -1
            for t in (-1, 1):
                a = math.radians(A(up * 90 + t * 38))
                oval(p, x + 38 * math.cos(a), y + 38 * math.sin(a), 31, 14, vine, math.degrees(a))
        for x, y, f in ((275, 228, 1), (710, 208, 1), (1130, 225, -1)):
            hammy(p, *T(x, y), 78, pale, back, f, 180 * q)
        for x, y in ((490, 170), (930, 175)):
            p.star(*T(x, y), 26, pale, 4, 0.36)
    p.circle(700, 500, 118, fill=back, line=pale, width=8)
    p.moon(700, 500, 78, pale, turn=35)
    for s in (-1, 1):
        p.star(700 + s * 210, 500, 34, pale, 4, 0.36)
        p.sprig(700 + s * 280, 500, 230, 90 - 90 * s, vine, 4, 22, 8)


# ---------------------------------------------------------------------------------------------------------------- spool
@decal("things_spool", 600, 600, worn=0.05)
def _(p):
    c = "#7a3f4c"
    p.circle(300, 300, 298, fill="#e9dcbd")
    p.circle(300, 300, 270, line=c, width=11)
    p.text(300, 445, "Whisker", 118, c, max_w=360)
    p.text(300, 165, "& Thread", 100, c, max_w=340)
    p.star(120, 300, 38, c, 5), p.star(480, 300, 38, c, 5)


# --------------------------------------------------------------------------------------------------------------- pencil
@decal("things_pencil", 2400, 130, worn=0.15, wobble=1.0)
def _(p):
    c = "#4a3436"
    p.text(1130, 66, "Hamster Business HB", 128, c, weight=800, max_w=1900, spacing=5)
    p.star(110, 66, 46, c, 5), p.star(2290, 66, 46, c, 5)


# -------------------------------------------------------------------------------------------------------------- crayons
def crayon_label(p, name, paper, ink, dark):
    """x runs along the crayon, y round it (0..1000 = half of the way round, so the name shows twice)."""
    p.rect(-10, -10, 2610, 1010, 0, fill=paper)
    for x0 in (300, 2300):
        wave = lambda off: [(x0 + off + 36 * math.sin(2 * math.pi * k / 25), k * 10 - 0) for k in range(101)]
        p.poly(wave(-90) + wave(90)[::-1], dark)
        p.line(wave(-135), dark, 20), p.line(wave(135), dark, 20)
    p.text(1300, 520, name, 420, ink, weight=800, max_w=1500)
    p.star(1300, 60, 60, dark, 5), p.star(1080, 60, 38, dark, 4, 0.36), p.star(1520, 60, 38, dark, 4, 0.36)


@decal("things_crayon", 2600, 1000, worn=0.18)
def _(p):
    crayon_label(p, "Sleepy brick", "#c08a6e", "#4a2521", "#854234")


@decal("things_crayon_b", 2600, 1000, worn=0.18)
def _(p):
    crayon_label(p, "Midnight jam", "#92738f", "#2d1e35", "#54365a")


# ---------------------------------------------------------------------------------------------------------------- ruler
@decal("things_ruler", 1840, 880, worn=0.18, wobble=2)
def _(p):  # 400 pixels per unit; quiet, because balls roll and seeds lie on it
    c, soft = (74, 48, 46, 225), (92, 60, 50, 105)
    for y, s in ((880, -1), (0, 1)):
        for k in range(0, 45):
            x = 50 + k * 1740 / 44
            n = 78 if k % 8 == 0 else 58 if k % 4 == 0 else 36
            p.line([(x, y + s * 20), (x, y + s * (20 + n))], c, 9 if k % 4 == 0 else 6)
    for y in (128, 752):                                           # the painted border: a band with a wavy line on it
        p.rect(40, y - 17, 1800, y + 17, 12, fill=(66, 84, 112, 235))
        p.line([(52 + k * 8.72, y + 9 * math.sin(k * 0.52)) for k in range(200)], (214, 190, 150, 200), 6)
    p.text(330, 440, "this way up", 84, (74, 48, 46, 190), "PatrickHand", rot=90)
    for x in (640, 980, 1320):
        p.poly([(x - 130, 440), (x + 50, 640), (x + 140, 640), (x - 40, 440), (x + 140, 240), (x + 50, 240)], soft)
