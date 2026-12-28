"""Artwork for art/props/books.py."""
from decals import *


# ------------------------------------------------------------------------------------------------------------------ books
@decal("novel_cover", 840, 1280, worn=0.5)
def _(p):  # "The Cat Who Knew"
    c = "#ecc873"
    p.rect(50, 50, 790, 1230, 46, line=c, width=9)
    p.rect(76, 76, 764, 1204, 30, line=c, width=4)
    p.moon(420, 800, 190, c, turn=35)
    for x, y, r in ((560, 930, 34), (650, 770, 20), (500, 740, 16), (250, 1010, 22), (610, 1040, 15), (215, 640, 18)):
        p.star(x, y, r, c, 4, 0.36)
    p.text(420, 420, "The Cat", 128, c, max_w=600)
    p.text(420, 290, "Who Knew", 128, c, max_w=600)
    p.text(420, 180, "a bedtime mystery", 52, c, "PatrickHand")
    for s in (0, 1):  # corner flourishes
        for t in (0, 1):
            p.sprig(110 + 620 * s, 112 + 1056 * t, 120, (45 if not s else 135) * (1 if not t else -1), c, 3, 15, 4)


@decal("novel_spine", 1280, 150, worn=0.45)
def _(p):
    c = "#ecc873"
    for x in (60, 92, 1188, 1220):
        p.line([(x, 8), (x, 142)], c, 7)
    p.text(590, 74, "The Cat Who Knew", 96, c, max_w=820)
    p.moon(1110, 75, 40, c, turn=35)


@decal("atlas_cover", 1200, 2000, worn=0.45)
def _(p):  # "Atlas of Good Hiding Places"
    c, d = PAPER, "#dfae62"
    p.rect(60, 60, 1140, 1940, 60, line=c, width=10)
    p.rect(92, 92, 1108, 1908, 40, line=d, width=5)
    x, y = 600, 1230
    p.circle(x, y, 370, line=c, width=9)
    p.circle(x, y, 345, line=d, width=4)
    for k in range(32):
        a = math.radians(k * 11.25)
        r = 318 if k % 4 else 300
        p.line([(x + r * math.cos(a), y + r * math.sin(a)), (x + 340 * math.cos(a), y + 340 * math.sin(a))], c, 5)
    p.star(x, y, 290, d, 4, 0.26, 45)
    p.star(x, y, 330, c, 4, 0.20, 90)
    p.circle(x, y, 44, fill="#33506b", line=c, width=8)
    p.star(x, y, 26, c, 5)
    p.text(600, 620, "Atlas", 250, c, max_w=900)
    p.text(600, 440, "of good hiding places", 96, c, "PatrickHand", max_w=880)
    p.sprig(600, 300, 260, 0, d, 6, 20, 5), p.sprig(600, 300, 260, 180, d, 6, 20, 5)


@decal("atlas_spine", 2000, 170, worn=0.4)
def _(p):
    c, d = PAPER, "#dfae62"
    for x in (70, 110, 1890, 1930):
        p.line([(x, 8), (x, 162)], d, 8)
    p.text(900, 84, "Atlas of good hiding places", 112, c, max_w=1300)
    p.star(1740, 85, 56, d, 4, 0.3)
