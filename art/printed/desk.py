"""Artwork for art/props/desk.py."""
from decals import *


# --------------------------------------------------------------------------------------------------------------- matchbox
def match_label(p, back, star):
    p.rect(6, 6, 1194, 154, 26, fill=back)
    p.rect(20, 20, 1180, 140, 18, line=PAPER, width=5)
    p.text(600, 78, "Moonlight matches", 88, PAPER, max_w=700)
    for x in (120, 1080):
        p.moon(x, 80, 40, star, turn=35)
    for x in (196, 1004):
        p.star(x, 80, 18, star, 4, 0.36)


@decal("matchbox_ginger", 1200, 160, worn=0.3)
def _(p):
    match_label(p, "#c96f28", "#ffdf8a")


@decal("matchbox_blue", 1200, 160, worn=0.3)
def _(p):
    match_label(p, "#46699f", "#ffdf8a")


@decal("desk_mat", 3200, 2000, worn=0.0, wobble=1.5)
def _(p):
    """The felt mat on the desk, 100 pixels per unit, 32 x 20 units: a stitched grid, a seam in the middle, an embroidered
    moon and stars far away from where seeds land would be nicer, but it all has to stay quiet: seeds must stand out."""
    U = 100
    thread, faint = "#b3a592", "#7d7590"
    at = lambda x, y: ((x + 16) * U, (y + 10) * U)
    for x in range(-14, 15, 2):
        stitch_row(p, *at(x, -9.6), *at(x, 9.6), faint, width=5)
    for y in range(-8, 9, 2):
        stitch_row(p, *at(-15.6, y), *at(15.6, y), faint, width=5)
    stitch_circle(p, *at(0, -2), 230, thread)
    stitch_circle(p, *at(0, -2), 200, faint, width=5)
    for s in (-1, 1):
        c = GINGER if s < 0 else BLUEBELL
        stitch_circle(p, *at(14 * s, -2), 330, c, width=9)
    for x0, y0, x1, y1 in ((-15.7, -9.7, 15.7, -9.7), (15.7, -9.7, 15.7, 9.7), (15.7, 9.7, -15.7, 9.7), (-15.7, 9.7, -15.7, -9.7)):
        stitch_row(p, *at(x0, y0), *at(x1, y1), thread, 34, 22, 9)
