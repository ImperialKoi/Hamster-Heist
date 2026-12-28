"""What the small boards stand on. Nobody plays on these: they hang below the edge and fade into the dark (web/js/stage3d.js)."""
import math

from mathutils import Matrix, Vector

from mats import *
from shapes import *


def leg(length, mat, seed=0):
    """A turned leg, hanging down from z = 0."""
    L = length
    p = [(0, 0), (0.44, 0, 0.04), (0.44, -0.5, 0.06), (0.34, -0.62, 0.05), (0.52, -0.80, 0.08), (0.52, -0.98, 0.08), (0.33, -1.16, 0.06), (0.40, -1.7), (0.60, -2.5), (0.58, -3.2), (0.40, -4.3),
         (0.33, -4.62, 0.06), (0.50, -4.80, 0.07), (0.50, -4.98, 0.07), (0.35, -5.18, 0.06), (0.42, -6.4), (0.47, -7.6), (0.36, -L * 0.8), (0.27, -L, 0.05), (0, -L)]
    return lathe(p, mat=mat, steps=28, round=0.05, wobble=0.008, seed=seed)


@prop("stool", res=1024, zoom=0.95, views=((20, 28), (60, 20), (-35, 38), (0, 60)))
def stool():
    green, bare = painted("#5f7f5a", under="#b98a5c", rough=0.6, wear=0.75, along="z"), wood("#a5713f", scale=0.7, rough=0.6)
    out = [lathe([(0, 0), (4.75, 0, 0.14), (4.75, -0.62, 0.2), (0, -0.62)], mat=bare, steps=72, round=0.14, wobble=0.01, seed=2)]
    out.append(lathe([(0, -0.55), (3.9, -0.55, 0.1), (3.9, -1.25, 0.12), (0, -1.25)], mat=green, steps=56, round=0.1, seed=3))
    feet = []
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        top, foot = Vector((sx * 2.75, sy * 2.35, -0.9)), Vector((sx * 5.0, sy * 4.1, -16.0))
        d = foot - top
        o = leg(d.length, green, i)
        o.data.transform(Matrix.Translation(top) @ d.to_track_quat("-Z", "Y").to_matrix().to_4x4())
        out.append(o)
        feet.append((top, d))
    at = lambda i, k: feet[i][0] + feet[i][1] * k
    for a, b, k, r in ((0, 1, 0.40, 0.21), (2, 3, 0.40, 0.21), (1, 2, 0.52, 0.19), (3, 0, 0.52, 0.19)):   # rungs, a little thicker in the middle
        p, q = at(a, k), at(b, k)
        out.append(tube([p, p.lerp(q, 0.25), p.lerp(q, 0.5), p.lerp(q, 0.75), q], r, mat=bare, sides=14, smooth_path=False, radii=[0.8, 1.05, 1.25, 1.05, 0.8]))
    # the cat has sharpened its claws on the leg that is nearest
    pale = flat("#d8b080", 0.8)
    c, d = at(1, 0.235), feet[1][1].normalized()
    for k in range(4):
        x = -0.27 + 0.17 * k
        ring = lambda z, lift: c + d * z + Vector((x + 0.05 * z, -math.sqrt(max(0.02, 0.60 ** 2 - x * x)) - lift, 0))
        out.append(tube([ring(-0.55 - 0.08 * (k % 2), -0.03), ring(-0.2, 0.0), ring(0.3, 0.0), ring(0.75 + 0.12 * (k % 3), -0.03)], 0.034, mat=pale, sides=6, radii=[0.4, 1, 1, 0.4]))
    # and somebody has tied a bow around the other one
    red = cloth("#b8406a", rough=0.9)
    c = at(0, 0.315)
    out.append(lathe([(0.36, 0.14), (0.47, 0.13), (0.47, -0.13), (0.36, -0.14)], at=c, mat=red, steps=28, round=0.03))
    f = c + Vector((0.05, -0.47, 0))
    for s in (-1, 1):
        out.append(tube([f, f + Vector((s * 0.35, -0.10, 0.22)), f + Vector((s * 0.62, -0.06, 0.05)), f + Vector((s * 0.36, -0.08, -0.12)), f], 0.075, mat=red, sides=8))
        out.append(tube([f, f + Vector((s * 0.14, -0.08, -0.35)), f + Vector((s * 0.30, -0.03, -0.85))], 0.07, mat=red, sides=8, radii=[0.8, 1, 0.7]))
    return out


@prop("post", res=512, zoom=0.95, views=((20, 28), (60, 20), (-35, 38), (0, 60)))
def post():
    w, ring = wood("#8a5a3b", along="z", scale=0.8, rough=0.55), painted("#5b6a95", under="#c9a77c", rough=0.6, wear=0.7)
    a = lathe([(0, 0), (1.55, 0, 0.08), (1.55, -0.22, 0.09), (1.15, -0.42), (0.48, -0.72, 0.1), (0.40, -1.05, 0.05), (0.78, -1.35, 0.14), (0.78, -1.72, 0.14), (0.40, -2.02, 0.05), (0.46, -2.8), (0.80, -4.1), (0.86, -4.9), (0.66, -6.2),
               (0.42, -7.2, 0.06), (0.62, -7.45, 0.08), (0.62, -7.7, 0.08), (0.42, -7.95, 0.06), (0.52, -10.0), (0.60, -13.0), (0.62, -16.0, 0.05), (0, -16.0)], mat=w, steps=36, round=0.06, wobble=0.01, seed=5)
    return [a, lathe([(0.70, -1.42), (0.83, -1.43), (0.83, -1.64), (0.70, -1.65)], mat=ring, steps=36, round=0.03)]
