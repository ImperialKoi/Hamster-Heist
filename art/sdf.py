"""Sculpting with signed distance functions: smooth blends of simple shapes, turned into a mesh.

Runs in the system Python (needs numpy + scikit-image). Blender scripts load the resulting .npz files.
All functions take points P of shape (n, 3) and return distances of shape (n,). Negative is inside.
"""
import numpy as np


def rot(rx=0, ry=0, rz=0):
    """Rotation matrix from degrees, applied x, then y, then z."""
    a, b, c = np.radians([rx, ry, rz])
    X = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    Y = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    Z = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return Z @ Y @ X


def ellipsoid(P, c, r, R=None):
    q = P - np.asarray(c, float)
    if R is not None:
        q = q @ R  # world -> local
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=1)
    k1 = np.linalg.norm(q / (r * r), axis=1)
    return np.where(k1 > 1e-9, k0 * (k0 - 1) / np.maximum(k1, 1e-9), -r.min())


def sphere(P, c, r):
    return np.linalg.norm(P - np.asarray(c, float), axis=1) - r


def capsule(P, a, b, ra, rb=None):
    """Round cone between a and b with radii ra and rb."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    rb = ra if rb is None else rb
    ab = b - a
    t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - a - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)


def rbox(P, c, h, r, R=None):
    q = P - np.asarray(c, float)
    if R is not None:
        q = q @ R
    d = np.abs(q) - (np.asarray(h, float) - r)
    return np.linalg.norm(np.maximum(d, 0), axis=1) + np.minimum(d.max(axis=1), 0) - r


def smin(a, b, k):
    """Smooth union, blend width k."""
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * h * k / 6


def smax(a, b, k):
    return -smin(-a, -b, k)


def cut(a, b, k):
    """a with b carved out."""
    return smax(a, -b, k)


def mirror(P):
    """Fold space at x = 0 so a shape built on the +x side appears on both."""
    Q = P.copy()
    Q[:, 0] = np.abs(Q[:, 0])
    return Q


def gradient(f, P, e=1e-4):
    g = np.stack([f(P + d) - f(P - d) for d in np.eye(3) * e], axis=1) / (2 * e)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def project(f, P, steps=12, relax=0.9):
    """Move points onto the surface f = 0 along the gradient. Gives matching vertices for shape keys."""
    P = P.copy()
    for _ in range(steps):
        P -= gradient(f, P) * (f(P) * relax)[:, None]
    return P


def mesh(f, lo, hi, step):
    """Marching cubes, then a few projection steps so vertices sit exactly on the surface."""
    from skimage.measure import marching_cubes
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.ceil((hi - lo) / step).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * step for i in range(3)]
    vol = np.empty(n, np.float32)
    YZ = np.stack(np.meshgrid(ax[1], ax[2], indexing="ij"), -1).reshape(-1, 2)
    for i, x in enumerate(ax[0]):
        vol[i] = f(np.column_stack([np.full(len(YZ), x), YZ])).reshape(n[1], n[2])
    v, t, _, _ = marching_cubes(vol, 0.0, spacing=(step,) * 3)
    v = project(f, v + lo, steps=3)
    # outward winding
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    vol6 = np.einsum("ij,ij->i", a, np.cross(b, c)).sum()
    return v, (t if vol6 > 0 else t[:, ::-1])
