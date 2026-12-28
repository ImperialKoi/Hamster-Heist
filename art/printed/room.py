"""Artwork for art/props/room.py and art/room_floor.py."""
from decals import *

FAINT, FAINT2 = "#8287b4", "#6d72a3"


@decal("wallpaper", 1200, 1200, worn=0.15, wobble=1.0)
def _(p):
    """One repeat of the bedroom wallpaper, 6 x 6 units. Nothing touches the edge, so it can be tiled."""
    for x, y, t in ((300, 300, 0), (900, 900, 1)):
        if t:
            p.moon(x, y, 105, FAINT, turn=35)
            p.star(x + 62, y + 62, 34, FAINT, 5, 0.45, 100)
        else:
            p.star(x, y, 100, FAINT, 5, 0.46, 84)
            p.star(x, y, 50, FAINT2, 5, 0.46, 84)
    for x, y, a in ((300, 860, 90), (900, 260, 90)):
        p.sprig(x, y - 130, 260, a, FAINT2, 4, 34, 9)
        p.circle(x + 18, y + 140, 17, fill=FAINT)
    for x, y in ((600, 600), (120, 600), (600, 120), (600, 1080), (1080, 600), (90, 90), (1110, 1110)):
        p.circle(x, y, 13, fill=FAINT)


@decal("curtain_stars", 600, 900, worn=0.2, wobble=1.0)
def _(p):
    """One repeat of the curtain cloth, 2 x 3 units."""
    c = "#dcc3a6"
    p.star(150, 670, 72, c, 5, 0.46, 80)
    p.star(450, 225, 72, c, 5, 0.46, 100)
    for x, y in ((450, 670), (150, 225)):
        p.circle(x, y, 17, fill=c)


@decal("aunt_nutmeg", 880, 1080, worn=0.2, wobble=1.5)
def _(p):
    """The portrait: a hamster in profile, cut from cream paper, as serious as a hamster can be."""
    p.rect(0, 0, 880, 1080, 0, fill="#566a62")
    c = "#eadcc0"
    ell = lambda x, y, a, b, t=0: [(x + a * math.cos(k / 30 * math.pi) * math.cos(t) - b * math.sin(k / 30 * math.pi) * math.sin(t), y + a * math.cos(k / 30 * math.pi) * math.sin(t) + b * math.sin(k / 30 * math.pi) * math.cos(t)) for k in range(60)]
    p.poly(ell(455, 270, 250, 235), c)                          # chest
    p.poly(ell(430, 590, 215, 205), c)                          # head
    p.poly(ell(285, 525, 150, 115, 0.25), c)                    # stuffed cheek
    p.poly(ell(245, 600, 95, 62, 0.35), c)                      # snout
    p.poly(ell(560, 775, 82, 98, -0.4), c)                      # ear
    p.poly(ell(556, 772, 46, 60, -0.4), "#c79a86")
    p.circle(160, 618, 20, fill="#c07a70")
    p.circle(330, 655, 27, fill=INK), p.circle(322, 664, 8, fill=PAPER)
    p.circle(330, 655, 62, line="#c99a4b", width=11)            # monocle on a chain
    p.line([(385, 625), (450, 520), (470, 430), (455, 330)], "#c99a4b", 7)
    for a in (-0.25, 0.0, 0.25):
        p.line([(255, 560), (255 - 170 * math.cos(a), 545 + 170 * math.sin(a))], "#8d7a66", 5)
    for k in range(9):                                          # lace collar
        a = math.pi * (0.10 + 0.80 * k / 8)
        p.circle(440 - 205 * math.cos(a), 400 - 45 * math.sin(a), 38, fill="#b8808a")
        p.circle(440 - 205 * math.cos(a), 400 - 45 * math.sin(a), 15, fill=c)
    p.star(450, 300, 46, "#c99a4b", 5)


@decal("beware_cat", 800, 1000, worn=0.25, wobble=5)
def _(p):
    """A child's crayon drawing, taped to the wall."""
    ink, y = "#3b3549", "#e3b34c"
    for k in range(46):                                         # scribbled fur, one crayon stroke after the other
        t = k / 45
        x = 190 + 420 * t
        h = 175 * math.sqrt(max(0, 1 - (2 * t - 1) ** 2))
        p.line([(x - 12, 330 - h), (x + 16, 330 + h * 1.05)], ink, 13)
    for k in range(40):
        t = k / 39
        x = 235 + 330 * t
        h = 145 * math.sqrt(max(0, 1 - (2 * t - 1) ** 2))
        p.line([(x - 9, 590 - h), (x + 12, 590 + h)], ink, 13)
    for s in (-1, 1):
        p.poly([(400 + s * 150, 650), (400 + s * 138, 800), (400 + s * 40, 722)], ink)
        p.circle(400 + s * 66, 610, 45, fill=y)
        p.line([(400 + s * 66, 580), (400 + s * 66, 640)], ink, 13)
        for d in (-26, 0, 26):
            p.line([(400 + s * 96, 545 + d * 0.4), (400 + s * 260, 545 + d * 1.6)], "#8b8296", 7)
        p.line([(400 + s * 100, 170), (400 + s * 108, 130)], ink, 34)
    p.poly([(382, 562), (418, 562), (400, 540)], "#c4607e")
    p.line([(340, 520), (370, 502), (400, 522), (430, 502), (460, 520)], PAPER, 9)
    p.line([(600, 260), (690, 300), (700, 420), (650, 500), (690, 560)], ink, 30)
    p.text(400, 905, "BEWARE!", 150, "#b2496a", "PatrickHand", max_w=640, rot=3)
    p.text(400, 60, "he eats seeds (I think)", 66, "#54639a", "PatrickHand", max_w=660, rot=-1.5)


@decal("claws", 600, 200, worn=0.3, wobble=2)
def _(p):
    for k in range(4):
        x = 110 + 105 * k
        p.poly([(x, 185), (x + 16, 180), (x + 62 + 6 * k, 22), (x + 30, 90)], "#d9c0a0")


@decal("lamp_star", 400, 400, worn=0.35, wobble=2)
def _(p):
    p.star(200, 200, 188, "#e9dcc0", 5, 0.56, 98)
    p.star(200, 200, 150, "#d3a44c", 5, 0.56, 98)
    p.circle(165, 215, 13, fill=INK), p.circle(228, 224, 13, fill=INK)
    p.line([(172, 178), (190, 164), (212, 166), (224, 184)], INK, 9)


@decal("musicbox_band", 1200, 144, worn=0.2, wobble=1.5)
def _(p):
    """A quarter of the way round: 2.98 x 0.36 units. Tiles sideways."""
    c, leaf = "#ecdcc0", "#93a578"
    p.line([(0, 9), (1200, 9)], "#c99a4b", 9), p.line([(0, 135), (1200, 135)], "#c99a4b", 9)
    for i, x in enumerate((150, 450, 750, 1050)):
        if i % 2 == 0:
            for a in (0, 180):
                p.sprig(x + (30 if a == 0 else -30), 70, 82, a, leaf, 2, 19, 7)
            for k in range(6):
                a = k * math.pi / 3 + 0.3
                p.circle(x + 27 * math.cos(a), 72 + 27 * math.sin(a), 18, fill=c if i else "#d79a93")
            p.circle(x, 72, 15, fill="#d9a94e")
        else:
            p.star(x, 70, 43, "#d9b365", 5, 0.46)
            for s in (-1, 1):
                p.circle(x + s * 62, 72, 8, fill=c)


@decal("musicbox_disc", 1000, 1000, worn=0.3, wobble=1.5)
def _(p):
    """Engraving on the mirror disc: a big star with rays, like frost."""
    c, d = "#8794ad", "#9fabc0"
    p.circle(500, 500, 470, line=c, width=9), p.circle(500, 500, 440, line=d, width=5)
    for k in range(24):
        a = k * math.pi / 12
        p.line([(500 + 385 * math.cos(a), 500 + 385 * math.sin(a)), (500 + 425 * math.cos(a), 500 + 425 * math.sin(a))], d, 7)
    p.star(500, 500, 360, d, 8, 0.42, 90 + 22.5)
    p.star(500, 500, 318, "#b3bfd0", 8, 0.42, 90 + 22.5)


@decal("floor_book", 1400, 900, worn=0.15, wobble=2)
def _(p):
    """An open picture book, seen from far above: a boat under the moon, and the story next to it."""
    p.rect(40, 40, 680, 860, 20, fill="#6f86b0")
    p.poly([(40, 40), (680, 40), (680, 300), (520, 350), (360, 290), (200, 340), (40, 300)], "#48608f")
    p.moon(500, 660, 110, "#f0dca0", turn=35)
    for x, y in ((150, 720), (260, 790), (330, 640), (120, 560)):
        p.star(x, y, 28, "#f0dca0", 4, 0.4)
    p.poly([(190, 330), (530, 330), (460, 220), (260, 220)], "#a4604f")
    p.poly([(350, 350), (350, 600), (500, 370)], PAPER), p.poly([(335, 350), (335, 560), (225, 370)], "#d9a08a")
    p.text(1040, 760, "Goodnight, boat", 92, "#6b5a78", max_w=560)
    for k in range(8):
        p.line([(780, 650 - 58 * k), (1300 - (240 if k == 7 else 40 * (k % 3)), 650 - 58 * k)], "#8d8496", 15)
    p.star(1040, 120, 44, "#c98f72", 5)
