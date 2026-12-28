"""Artwork for art/props/cast.py."""
from decals import *


@decal("cast_notes", 1000, 640, worn=0.15, wobble=1.5)
def _(p):  # the page the paper hat is folded from
    p.rect(0, 0, 1000, 640, 0, fill="#f1e6cd")
    for k in range(9):
        p.line([(0, 40 + 74 * k), (1000, 40 + 74 * k)], "#8fa6cf", 6)
    def pen(x, y, t, size, w, c="#33334f"):                      # written twice: a thick, soft pencil
        for d in (-3, 0, 3):
            p.text(x + d, y + d * 0.5, t, size, c, "PatrickHand", max_w=w)
    pen(500, 104, "1. nap  2. seeds  3. nap", 124, 880)
    pen(500, 320, "find walnut!", 150, 560)
    p.line([(270, 250), (520, 262), (740, 254)], "#b8406a", 14)
    p.star(500, 480, 58, "#b8406a", 5, 0.45)
