"""Builds and renders the title sign with the materials of the 3D models: wooden letters on a plank, the second word cut out of paper.

    python web/assets/paper/sign.py                   makes the fat cut of the headline font that Blender needs (tmp/ui/)
    sh art/bl.sh web/assets/paper/sign.py -- [--fast]  renders web/assets/paper/sign.png, then run the first line again: it packs the .webp
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TMP = os.path.join(ROOT, "tmp", "ui")
FONT, PNG = os.path.join(TMP, "Baloo2-800.ttf"), os.path.join(TMP, "sign.png")

try:
    import bpy
except ImportError:
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    from PIL import Image
    os.makedirs(TMP, exist_ok=True)
    if not os.path.exists(FONT):
        instancer.instantiateVariableFont(TTFont(os.path.join(ROOT, "web", "fonts", "Baloo2.ttf")), {"wght": 800}).save(FONT)
    if os.path.exists(PNG):
        im = Image.open(PNG)
        im.crop((0, 0, im.width, im.getbbox()[3])).save(os.path.join(HERE, "sign.webp"), quality=86, alpha_quality=90, method=6)
        print("sign.webp", im.size, os.path.getsize(os.path.join(HERE, "sign.webp")) // 1024, "KB")
    sys.exit()

sys.path.insert(0, os.path.join(ROOT, "art"))
from blib import *
from mats import *
from shapes import *

FAST = "--fast" in args()
sc = clear()
font = bpy.data.fonts.load(FONT)


def letter(c, size, thick, round, mat, at, turn, y):
    """One character standing upright, facing the viewer (-y). at: its centre."""
    cu = bpy.data.curves.new(c, "FONT")
    cu.body, cu.font, cu.size, cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = c, font, size, thick / 2, round, 3, 8
    o = link(bpy.data.objects.new(c, cu))
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    o = link(bpy.data.objects.new(c, me))
    xs, ys = [v.co.x for v in me.vertices], [v.co.y for v in me.vertices]
    move(o, (-(min(xs) + max(xs)) / 2, 0, thick / 2))
    move(o, (0, 0, 0), (90, 0, 0))
    move(o, (0, 0, 0), (0, turn, 0))
    move(o, (at[0], y, at[1]))
    o.data.materials.clear()
    o.data.materials.append(mat)
    return o, max(xs) - min(xs)


def width(c, size):
    cu = bpy.data.curves.new(c, "FONT")
    cu.body, cu.font, cu.size = c, font, size
    o = link(bpy.data.objects.new(c, cu))
    bpy.context.view_layer.update()
    w = o.dimensions.x
    bpy.data.objects.remove(o)
    return w


# the plank: two boards held by battens behind, a little uneven
W, H = 11.4, 6.0
box((W, 0.46, H * 0.5), (0.05, 0, H * 0.25 + 0.02), wood("#6b4632", along="x", rings=0.8, rough=0.65), 0.10, (0, 0.5, 0), cuts=10, wobble=0.035, seed=4)
box((W - 0.25, 0.46, H * 0.5), (-0.05, 0.03, -H * 0.25 - 0.03), wood("#643f2c", along="x", rings=0.9, rough=0.65), 0.10, (0, -0.7, 0), cuts=10, wobble=0.035, seed=9)
for x in (-4.2, 4.2):
    box((0.8, 0.3, H - 0.5), (x, 0.36, 0), wood("#5f3a24", along="z"), 0.08)

# "Hamster": fat painted wooden letters
cream, size = painted("#eed29a", under="#a8713c", wear=0.55, rough=0.55, edge="#fff0cc"), 4.25
word, gap = "Hamster", 0.14
widths = [width(c, size) for c in word]
x = -(sum(widths) + gap * (len(word) - 1)) / 2
for i, (c, w) in enumerate(zip(word, widths)):
    letter(c, size, 0.42, 0.07, cream, (x + w / 2, 0.60 + (0.06, -0.05, 0.05, -0.03, 0.06, -0.04, 0.05)[i]), (-3, 2.5, -1.5, 3, -2.5, 2, 3)[i], -0.23)
    x += w + gap

# "Heist": letters cut out of all sorts of paper, like a ransom note, each held by a pin
SCRAPS = [("H", "#f2c250", "#2b2a3a", -4), ("e", "#f6ebd3", "#b8406a", 3), ("i", "#5b7fc7", "#fff4dc", -3), ("s", "#c9a77c", "#2b2a3a", 5), ("t", "#b8406a", "#fff4dc", -4)]
sizes = [2.15, 1.95, 1.4, 1.85, 1.75]
x = -(sum(sizes) + 0.16 * 4) / 2
for i, ((c, sheet, ink, turn), w) in enumerate(zip(SCRAPS, sizes)):
    cx, cz = x + w / 2, -1.52 + (0.05, -0.06, 0.07, -0.02, 0.06)[i]
    r = np.random.default_rng(40 + i)
    j = lambda: r.uniform(-0.10, 0.10)
    h = 2.12
    quad = [(-w / 2 + j(), -h / 2 + j()), (w / 2 + j(), -h / 2 + j()), (w / 2 + j(), h / 2 + j()), (-w / 2 + j(), h / 2 + j())]
    lean = (3.0, -2.2, 2.6, -3.0, 2.4)[i]
    s = prism(quad, 0.05, mat=paper(sheet, name="scrap%d" % i) if i != 3 else card(sheet), round=0.012)
    move(s, (0, 0, 0), (90, 0, 0)), move(s, (0, 0, 0), (0, turn, 0)), move(s, (0, 0, 0), (0, 0, lean)), move(s, (cx, -0.29 - abs(math.sin(math.radians(lean))) * w / 2, cz))
    o, _ = letter(c, 3.45, 0.012, 0.0, flat(ink, 0.8), (0, 0), 0, 0)
    zs = [v.co.z for v in o.data.vertices]
    move(o, (0, -0.056, -(min(zs) + max(zs)) / 2 - 0.16)), move(o, (0, 0, 0), (0, turn, 0)), move(o, (0, 0, 0), (0, 0, lean)), move(o, (cx, -0.29 - abs(math.sin(math.radians(lean))) * w / 2, cz))
    a = math.radians(-turn)
    px, pz = cx - math.sin(a) * h * 0.40 + 0.02, cz + math.cos(a) * h * 0.40
    lathe([(0, 0.34), (0.13, 0.31), (0.17, 0.20), (0.13, 0.09), (0.05, 0.05), (0.03, 0.0), (0, 0)], (px, -0.36, pz), enamel(("#b8406a", "#5b7fc7", "#f2c250", "#7e9f5b", "#e08a3c")[i], chips=0), 32, 0.03, (90, 0, 0))
    x += w + 0.16

# twine through two holes, up and out of the picture
twine = yarn("#c8a877", strand=9.0)
for x, lean in ((-4.7, 0.5), (4.7, -0.5)):
    lathe([(0.0, 0.06), (0.24, 0.06), (0.27, 0.0)], (x, -0.235, 2.55), metal("#b98a45"), 32, 0.02, (90, 0, 0))
    tube([(x + 0.05, 0.1, 2.35), (x, -0.36, 2.52), (x + lean * 0.1, -0.30, 3.0), (x + lean * 0.5, 0.0, 6.0), (x + lean * 0.9, 0.2, 10.0)], 0.085, mat=twine, sides=12)
    tube([(x - 0.10, -0.30, 2.75), (x + 0.16, -0.46, 2.85), (x + 0.12, -0.20, 3.02), (x - 0.12, -0.42, 2.98), (x + 0.13, -0.44, 2.78)], 0.075, mat=twine, sides=12)

# the lamp at the top left, moonlight from the right
world("#6a6fa8", 0.55)
area_light((-9, -11, 11), (0, 0, 0), 3.0, 3400, "#ffd2a0")
area_light((13, -8, 2), (0, 0, 0), 7.0, 420, "#a9bcff")
top, wide = 5.2, 12.4                                              # the picture: z from top down, wide units across
RES = 900 if FAST else 1560
cam = camera((0, -40, 0), (0, 0, 0))
cam.data.type, cam.data.ortho_scale = "ORTHO", wide
tall = 9.0
cam.location.z = top - tall / 2
sc.render.film_transparent = True
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 0.35
render(PNG, RES, round(RES * tall / wide), 24 if FAST else 36)
