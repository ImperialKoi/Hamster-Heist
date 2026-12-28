"""Books. They lie on the desk with their spine to the front (-y) and the front cover up."""
from mats import *
from shapes import *


def book(size, color, cover, spine, seed, paper_color="#f1e4c8", ribbon=None, corners=None):
    """Two boards, a rounded spine and a block of pages that sits a little inside them."""
    w, d, h = size
    t = 0.13                                                       # thickness of the boards: chunky
    skin = cloth(color, decal=[Decal(cover, (0, 0.10), (d * 0.90, w * 0.94), "z", 1, 1.5708), Decal(spine, (0, h / 2), (w * 0.96, h * 0.60), "y", -1)], name="cover")
    out = []
    for z in (t / 2, h - t / 2):                                   # boards, slightly bowed
        o = box((w, d - 0.10, t), (0, 0.05, z), skin, 0.055, cuts=6, wobble=0.010, seed=seed + int(z * 10))
        out.append(o)
    out.append(box((w - 0.02, 0.34, h - 0.02), (0, -d / 2 + 0.17, h / 2), skin, 0.13, segments=5))     # spine
    for x in (-0.36, -0.18, 0.18, 0.36):                                                               # raised bands across the spine
        out.append(box((0.10, 0.10, h * 0.86), (x * w, -d / 2 + 0.035, h / 2), skin, 0.045))
    for s in (1, -1):                                              # groove where the boards hinge
        pass
    block = box((w - 0.34, d - 0.46, h - 2 * t + 0.02), (0, 0.04, h / 2), pages(paper_color, 24 / h * 0.8), 0.05, cuts=5, wobble=0.012, seed=seed + 3)
    out.append(block)
    if corners:                                                    # metal corner caps
        m = metal(corners)
        for x in (-1, 1):
            for z in (0.075, h - 0.075):
                c = prism([(0, 0), (-0.62, 0), (0, -0.62)], 0.17, (0, 0, -0.085), m, 0.04)
                if x < 0:
                    c = move(c, rot=(0, 0, 90))
                out.append(move(c, (x * (w / 2 + 0.005), d / 2 + 0.005, z)))
    if ribbon:
        m = felt(ribbon)
        out.append(tube([(w * 0.18, d / 2 - 0.30, h / 2), (w * 0.18, d / 2 + 0.02, h / 2 - 0.02), (w * 0.185, d / 2 + 0.10, h / 2 - 0.2), (w * 0.19, d / 2 + 0.05, 0.04)], 0.05, mat=m, sides=8))
    return out


@prop("book_novel")
def novel():
    return book((6.4, 4.2, 0.8), "#4a5784", "novel_cover.png", "novel_spine.png", 1, ribbon="#a8455f")


@prop("book_atlas", res=1536)
def atlas():
    return book((10, 6, 0.9), "#3d6152", "atlas_cover.png", "atlas_spine.png", 2, corners="#b98d4a")
