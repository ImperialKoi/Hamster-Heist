"""The hamster's sculpt. Ball radius is 0.5, so everything must stay inside about 0.46. Faces -y, z is up."""
import sys, numpy as np
from sdf import *

GROUND = -0.40  # where the feet meet the inside of the ball


def body(P, stuffed=0.0):
    """Head and body in one piece. stuffed: 0 = empty cheeks, 1 = full."""
    Q = mirror(P)
    d = ellipsoid(P, (0, 0.095, -0.150), (0.222, 0.235, 0.212))                  # rump and belly
    d = smin(d, ellipsoid(P, (0, -0.045, -0.125), (0.190, 0.165, 0.190)), 0.10)  # chest
    d = smin(d, ellipsoid(P, (0, -0.160, 0.000), (0.192, 0.168, 0.165)), 0.080)  # head
    d = smin(d, ellipsoid(Q, (0.158, 0.150, -0.262), (0.085, 0.120, 0.100)), 0.06)  # haunches
    d = smin(d, capsule(Q, (0.100, -0.110, -0.240), (0.098, -0.150, -0.318), 0.052, 0.034), 0.05)  # upper arms, furry
    s = stuffed
    cheek = ellipsoid(Q, (0.096 + 0.060 * s, -0.232 + 0.010 * s, -0.058 - 0.022 * s),
                      (0.080 + 0.052 * s, 0.078 + 0.052 * s, 0.070 + 0.050 * s))
    d = smin(d, cheek, 0.055)
    d = smin(d, ellipsoid(Q, (0.025, -0.322, -0.036), (0.040, 0.032, 0.031)), 0.028)  # muzzle pads
    d = smin(d, ellipsoid(P, (0, -0.304, -0.004), (0.044, 0.044, 0.034)), 0.035)      # bridge of the nose
    d = smin(d, ellipsoid(P, (0, -0.298, -0.074), (0.028, 0.028, 0.018)), 0.016)      # chin
    d = cut(d, capsule(Q, (0.0, -0.354, -0.050), (0.030, -0.342, -0.065), 0.0035), 0.009)  # mouth line
    d = cut(d, ellipsoid(Q, (0.098, -0.302, 0.042), (0.036, 0.020, 0.038)), 0.022)    # eye sockets
    d = smin(d, ellipsoid(P, (0, 0.332, -0.215), (0.020, 0.026, 0.020)), 0.03)        # tail stub
    return d


def ear(P):
    """Right ear (+x): a small thin cup set low on the side of the head."""
    R = rot(-20, 34, 24)
    q = (P - np.array([0.132, -0.088, 0.130])) @ R
    d = ellipsoid(q, (0, 0, 0.018), (0.054, 0.017, 0.058))
    d = cut(d, ellipsoid(q, (0.002, -0.021, 0.022), (0.041, 0.019, 0.044)), 0.010)
    return d


def front_leg(P):
    """Forearm and paw; the pivot in the game is the shoulder."""
    d = capsule(P, (0.098, -0.146, -0.315), (0.096, -0.160, -0.365), 0.027, 0.021)
    d = smin(d, ellipsoid(P, (0.096, -0.178, -0.384), (0.028, 0.034, 0.017)), 0.02)
    for a in (-0.017, 0.0, 0.017):
        d = smin(d, capsule(P, (0.096 + a, -0.195, -0.386), (0.096 + a * 1.5, -0.218, -0.390), 0.0095, 0.0082), 0.008)
    return d


def hind_leg(P):
    d = ellipsoid(P, (0.150, 0.150, -0.345), (0.040, 0.060, 0.036))
    d = smin(d, ellipsoid(P, (0.150, 0.092, -0.384), (0.034, 0.068, 0.017)), 0.03)
    for a in (-0.021, -0.007, 0.007, 0.021):
        d = smin(d, capsule(P, (0.150 + a, 0.036, -0.387), (0.150 + a * 1.3, 0.008, -0.391), 0.0092, 0.0080), 0.007)
    return d


def main(out, step):
    parts = {}
    B = ((-0.36, -0.42, -0.42), (0.36, 0.42, 0.24))
    v, t = mesh(lambda P: body(P, 0.0), *B, step)
    full = v.copy()
    for s in np.linspace(0.1, 1.0, 10):  # small steps keep vertices from sliding
        full = project(lambda P: body(P, s), full, steps=4)
    parts["body_v"], parts["body_t"], parts["body_full"] = v, t, full
    for name, f, lo, hi in (("ear", ear, (0.03, -0.19, 0.04), (0.26, 0.02, 0.24)), ("front", front_leg, (0.04, -0.25, -0.42), (0.16, -0.10, -0.27)),
                            ("hind", hind_leg, (0.08, -0.03, -0.42), (0.23, 0.24, -0.29))):
        parts[name + "_v"], parts[name + "_t"] = mesh(f, lo, hi, step * 0.6)
    # which ear vertices are on the inside of the cup (pink): closer to the carved shape than to the outer one
    q = (parts["ear_v"] - np.array([0.132, -0.088, 0.130])) @ rot(-20, 34, 24)
    parts["ear_in"] = np.abs(ellipsoid(q, (0.002, -0.021, 0.022), (0.041, 0.019, 0.044))) < 0.004
    np.savez_compressed(out, **parts)
    r = np.linalg.norm(np.vstack([parts[k] for k in parts if k.endswith("_v") or k == "body_full"]), axis=1).max()
    print({k: x.shape for k, x in parts.items()}, f"max radius {r:.3f}")


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.008)
