"""Sculpts for art/props/cast.py: the cat's paw and head, and the walnut's shell pattern. Runs in the system Python:

    python art/cast_sculpt.py            writes art/build/cast_*.npz and art/build/cast_walnut.png

The shape functions are plain numpy, so Blender imports this file too and snaps its meshes to them.
"""
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdf import *

BUILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build")
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))

# ----------------------------------------------------------------------------------------------------------- the cat's paw
SOLE = 0.13                                   # the fur of the sole; the felt pads fill the gap down to z = 0
LEAN = np.tan(np.radians(35))
ANKLE = np.array([0, 0.78, 1.15])
TOES = ((0.49, -1.10, 0.68), (1.20, -0.56, 0.62))
CLAWS = [(s * x, y) for x, y in ((0.51, -1.68), (1.42, -1.04)) for s in (1, -1)]


def leg_axis(z):
    return np.array([0, ANKLE[1] + (z - ANKLE[2]) * LEAN, z])


def paw(P):
    Q = mirror(P)
    d = ellipsoid(P, (0, 0.00, 0.90), (1.50, 1.55, 0.98))
    leg = capsule(P, ANKLE, leg_axis(5.5), 0.80, 1.15)
    leg = smin(leg, capsule(P, leg_axis(5.5), leg_axis(18.5), 1.15, 2.35), 0.5)
    d = smin(d, leg, 0.80)
    d = smin(d, ellipsoid(Q, (0.55, 1.05, 0.62), (0.75, 0.80, 0.62)), 0.5)               # heel
    toes = ellipsoid(Q, TOES[0], (0.58, 0.80, 0.70), rot(0, 0, 4))
    toes = np.minimum(toes, ellipsoid(Q, TOES[1], (0.56, 0.76, 0.64), rot(0, 0, 27)))
    d = smin(d, toes, 0.24)
    for a, z, r, l in ((160, 2.5, 0.42, 0.9), (215, 3.6, 0.44, 1.0), (15, 2.9, 0.42, 0.9), (95, 3.1, 0.46, 1.0), (50, 4.4, 0.46, 1.1), (130, 4.9, 0.46, 1.1)):
        c, a = leg_axis(z), np.radians(a)     # locks of longer fur down the leg, on its sides and back
        out = np.array([np.cos(a), np.sin(a) * 0.8, -np.sin(a) * 0.56])
        down = np.array([0, -LEAN, -1.0]) / np.hypot(LEAN, 1)
        R = 0.80 + 0.075 * (z - 1.15)
        d = smin(d, capsule(P, c + out * (R - 0.30), c + out * (R - 0.02) + down * l, r, 0.05), 0.26)
    return smax(d, SOLE - P[:, 2], 0.22)


def paw_flow(P):
    """Coordinates in which the fur lies straight: across, up, along."""
    c = np.array([leg_axis(z) for z in np.linspace(18.5, 2.6, 60)] + [(0, 0.98, 1.75), (0, 0.62, 1.32), (0, 0.15, 1.02), (0, -0.5, 0.8), (0, -1.2, 0.62), (0, -2.0, 0.45)])
    k = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    s = np.linspace(0, k[-1], 500)
    C = np.stack([np.interp(s, k, c[:, i]) for i in range(3)], 1)
    for _ in range(30):
        C[1:-1] = (C[:-2] + C[1:-1] * 2 + C[2:]) / 4
    T = np.gradient(C, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = np.cross([1.0, 0, 0], T)
    i = np.concatenate([((P[a:a + 4000, None, 1:] - C[None, :, 1:]) ** 2).sum(-1).argmin(1) for a in range(0, len(P), 4000)])
    q = P - C[i]
    return np.column_stack([P[:, 0], (q * N[i]).sum(1), s[i] + (q * T[i]).sum(1)])


def bean(P, k):
    """Felt pads, bottom at z = 0. k = 0 is the big one, 1 and 2 the toes on the +x side."""
    if k == 0:
        Q = mirror(P)
        d = ellipsoid(P, (0, -0.02, 0.16), (0.50, 0.46, 0.16))
        d = smin(d, ellipsoid(Q, (0.42, 0.46, 0.16), (0.42, 0.40, 0.16)), 0.20)
        return smin(d, ellipsoid(P, (0, 0.56, 0.16), (0.36, 0.34, 0.16)), 0.16)
    c, a = (((0.46, -1.17, 0.15), 4), ((1.16, -0.68, 0.15), 27))[k - 1]
    return ellipsoid(P, c, (0.27, 0.35, 0.15), rot(0, 0, a))


# ----------------------------------------------------------------------------------------------------------- the cat's head
NOD = rot(8, 0, 0)                            # it looks down a little
LIFT = np.array([0, 0, -0.28])                # puts the chin on z = 0
EYE, EYE_R = np.array([1.45, -1.62, 3.22]), 0.95
EAR = rot(4, 17, 0)
EAR_AT = np.array([1.75, 0.35, 4.85])


def to_head(P):
    return (P - LIFT) @ NOD


def from_head(P):
    return np.asarray(P, float) @ NOD.T + LIFT


def ear_shape(Q):
    q = (Q - EAR_AT) @ EAR
    w = np.array([1, 0.60, 1])
    d = capsule(q / w, (0, 0, -0.2), (0, 0, 2.60), 1.30, 0.10) * 0.55
    return cut(d, ellipsoid(q, (0, -1.00, 0.80), (0.84, 0.72, 1.60)), 0.18)


def head(P0):
    P = to_head(P0)
    Q = mirror(P)
    d = ellipsoid(P, (0, 0.30, 2.95), (3.30, 2.60, 2.42))
    d = smin(d, ellipsoid(Q, (2.20, -0.60, 1.82), (1.72, 1.55, 1.45)), 0.9)               # cheeks
    d = smin(d, ellipsoid(Q, (1.25, -1.45, 4.30), (0.95, 0.60, 0.42)), 0.7)               # brow
    d = smin(d, ellipsoid(P, (0, -2.05, 2.40), (0.75, 0.85, 0.75)), 0.6)                  # bridge of the nose
    d = smin(d, ellipsoid(P, (0, -2.05, 0.98), (0.75, 0.62, 0.50)), 0.35)                 # chin
    d = smin(d, ellipsoid(Q, (0.62, -2.42, 1.62), (0.86, 0.72, 0.64)), 0.22)              # muzzle
    for a, b, r in (((2.9, -0.35, 2.35), (4.02, -0.05, 1.72), 0.80), ((2.7, -0.45, 1.50), (3.72, -0.15, 0.62), 0.78), ((2.1, -0.55, 0.95), (2.75, -0.25, -0.10), 0.74)):
        d = smin(d, capsule(Q, a, b, r, 0.09), 0.40)                                     # tufts on the cheeks
    for a, b, r in (((0.0, -1.0, 5.15), (0.05, -1.70, 5.92), 0.42), ((0.42, -0.95, 5.10), (0.78, -1.5, 5.70), 0.36)):
        d = smin(d, capsule(P if a[0] == 0 else Q, a, b, r, 0.07), 0.30)                 # a tuft on the forehead
    d = smin(d, ear_shape(Q), 0.35)
    d = cut(d, sphere(P, from_ear((-0.98, 0, 1.25)), 0.30), 0.08)                         # a nick in one ear: she has stories to tell
    d = cut(d, sphere(Q, EYE, EYE_R + 0.03), 0.16)
    # neck and shoulders, upright whatever the head does
    n = capsule(P0, (0, 1.3, 2.2), (0, 2.3, -3.2), 2.0, 3.5)
    return smin(d, n, 0.7)


def from_ear(p):
    """A point given in ear space, on the ear at +x."""
    return np.asarray(p, float) @ EAR.T + EAR_AT


def head_flow(P):
    """Fur grows outwards from the nose. The scale of the hairs grows with the distance."""
    q = to_head(P) - np.array([0, -2.1, 2.0])
    r = np.linalg.norm(q, axis=1, keepdims=True)
    return q / np.maximum(r, 0.1) * np.maximum(r, 0.3) ** 0.16


# -------------------------------------------------------------------------------------------------------------- the walnut
def wave3(P, freq, seed, n=7):
    """Smooth noise around 0 from a few waves."""
    r = np.random.default_rng(seed)
    d = np.zeros(len(P))
    for _ in range(n):
        k = r.normal(size=3)
        d += np.sin(P @ (k / np.linalg.norm(k) * freq * r.uniform(0.7, 1.3)) + r.uniform(0, 6.28))
    return d / n ** 0.5


def walnut(D):
    """Height of the shell for directions D, 0..1, and how dark it is there. The seam lies in the plane x = 0, the tip on top."""
    x, y, z = D.T
    side = np.sign(x) + (x == 0)
    # longitude measured from the seam: 0 .. pi across each half; the ridges run from pole to pole and wander
    a = np.arctan2(np.abs(x), y)
    B = np.column_stack([D[:, 0] + side * 3.0, D[:, 1], D[:, 2]])          # a different pattern on either half
    a = a + 0.20 * wave3(B, 3.2, 1) + 0.085 * wave3(B, 7.5, 2)
    w = np.sin(a * 6.5 + 0.6)
    ridge = np.abs(w) ** 0.62                                                # round backs, narrow furrows
    row = np.floor((a * 6.5 + 0.6) / np.pi)
    u = np.sin(z * 4.6 + 0.6 * wave3(B, 4.0, 3) + 2.2 * row)
    body = ridge * (1 - 0.80 * ss(0.34, 0.0, np.abs(u)) * ss(0.30, 0.75, ridge))   # short furrows across
    pole = ss(0.985, 0.90, np.abs(z))
    body = body * pole + 0.75 * (1 - pole)
    seam = ss(0.135, 0.075, np.abs(x + 0.010 * wave3(D, 6.0, 5)))
    moat = ss(0.215, 0.14, np.abs(x)) * (1 - seam)
    slit = ss(0.030, 0.008, np.abs(x + 0.012 * wave3(D, 5.0, 6)))
    h = (0.10 + 0.62 * body) * (1 - seam) * (1 - 0.75 * moat) + seam * (1.0 - 0.55 * slit)
    return h


def equirect(w, h):
    u, v = (np.arange(w) + 0.5) / w, (np.arange(h) + 0.5) / h
    U, V = np.meshgrid(u, v)
    lon, lat = (U - 0.5) * 2 * np.pi, (V - 0.5) * np.pi
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1).reshape(-1, 3)


def save(name, f, lo, hi, step):
    v, t = mesh(f, lo, hi, step)
    np.savez_compressed(os.path.join(BUILD, f"cast_{name}.npz"), v=v, t=t)
    print(name, len(v), v.min(0).round(2), v.max(0).round(2))


if __name__ == "__main__":
    todo = sys.argv[1:] or ["walnut", "paw", "head"]
    if "walnut" in todo:
        from PIL import Image
        h = walnut(equirect(2048, 1024)).reshape(1024, 2048)
        Image.fromarray((np.clip(h, 0, 1) * 65535).astype(np.uint16)[::-1]).save(os.path.join(BUILD, "cast_walnut.png"))
        print("walnut", h.min(), h.max())
    if "paw" in todo:
        save("paw", paw, (-3.2, -2.4, 0.0), (3.2, 15.0, 16.0), 0.09)
        for k in range(3):
            save(f"bean{k}", lambda P: bean(P, k), (-1.2 if k == 0 else 0, -1.7, -0.06), (1.7, 1.1, 0.4), 0.03)
    if "head" in todo:
        save("head", head, (-4.6, -4.2, -2.0), (4.6, 6.6, 7.6), 0.09)
