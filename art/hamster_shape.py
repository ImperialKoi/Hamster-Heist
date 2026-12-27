"""The hamster's sculpt. Ball radius is 0.5, so everything must stay inside about 0.46. Faces -y, z is up."""
import sys, numpy as np
from sdf import *

GROUND = -0.40  # where the feet meet the inside of the ball


def body(P, stuffed=0.0):
    """Head and body in one piece. stuffed: 0 = empty cheeks, 1 = full."""
    Q = mirror(P)
    d = ellipsoid(P, (0, 0.085, -0.135), (0.205, 0.255, 0.205))                 # rump and belly
    d = smin(d, ellipsoid(P, (0, -0.06, -0.10), (0.175, 0.17, 0.185)), 0.10)     # chest
    d = smin(d, ellipsoid(P, (0, -0.165, 0.015), (0.178, 0.160, 0.158)), 0.075)  # head
    d = smin(d, ellipsoid(Q, (0.155, 0.17, -0.235), (0.085, 0.125, 0.115)), 0.06)  # haunches
    s = stuffed
    cheek = ellipsoid(Q, (0.088 + 0.062 * s, -0.232 + 0.012 * s, -0.045 - 0.022 * s),
                      (0.078 + 0.052 * s, 0.076 + 0.052 * s, 0.070 + 0.050 * s))
    d = smin(d, cheek, 0.055)
    d = smin(d, ellipsoid(Q, (0.026, -0.318, -0.022), (0.042, 0.034, 0.034)), 0.030)  # muzzle pads
    d = smin(d, ellipsoid(P, (0, -0.300, 0.012), (0.045, 0.045, 0.036)), 0.035)       # bridge of the nose
    d = smin(d, ellipsoid(P, (0, -0.292, -0.062), (0.030, 0.030, 0.020)), 0.018)      # chin
    d = cut(d, capsule(Q, (0.0, -0.352, -0.036), (0.034, -0.338, -0.052), 0.0035), 0.010)  # mouth line
    d = cut(d, ellipsoid(Q, (0.092, -0.300, 0.062), (0.034, 0.020, 0.036)), 0.022)    # eye sockets
    d = smin(d, ellipsoid(P, (0, 0.345, -0.215), (0.022, 0.030, 0.022)), 0.03)        # tail stub
    return d


def ear(P):
    """Right ear (+x), a shallow cup. Local frame placed by EAR_POS in the Blender script."""
    R = rot(-14, 24, 18)
    q = (P - np.array([0.118, -0.105, 0.172])) @ R
    d = ellipsoid(q, (0, 0, 0.018), (0.062, 0.020, 0.066))
    d = cut(d, ellipsoid(q, (0.004, -0.024, 0.024), (0.046, 0.022, 0.050)), 0.012)
    return d


def front_leg(P):
    d = capsule(P, (0.085, -0.115, -0.265), (0.082, -0.150, -0.360), 0.040, 0.026)
    d = smin(d, ellipsoid(P, (0.082, -0.172, -0.382), (0.030, 0.036, 0.018)), 0.02)
    for a in (-0.018, 0.0, 0.018):
        d = smin(d, capsule(P, (0.082 + a, -0.190, -0.384), (0.082 + a * 1.5, -0.214, -0.389), 0.0095, 0.0085), 0.008)
    return d


def hind_leg(P):
    d = ellipsoid(P, (0.135, 0.150, -0.330), (0.045, 0.070, 0.045))
    d = smin(d, ellipsoid(P, (0.138, 0.105, -0.383), (0.034, 0.066, 0.018)), 0.03)
    for a in (-0.022, -0.007, 0.008, 0.022):
        d = smin(d, capsule(P, (0.138 + a, 0.050, -0.386), (0.138 + a * 1.3, 0.024, -0.390), 0.0092, 0.0082), 0.007)
    return d


def main(out, step):
    parts = {}
    B = ((-0.36, -0.42, -0.42), (0.36, 0.42, 0.24))
    v, t = mesh(lambda P: body(P, 0.0), *B, step)
    full = v.copy()
    for s in np.linspace(0.1, 1.0, 10):  # small steps keep vertices from sliding
        full = project(lambda P: body(P, s), full, steps=4)
    parts["body_v"], parts["body_t"], parts["body_full"] = v, t, full
    for name, f, lo, hi in (("ear", ear, (0.02, -0.2, 0.08), (0.22, 0.0, 0.29)), ("front", front_leg, (0.02, -0.25, -0.42), (0.16, -0.05, -0.2)),
                            ("hind", hind_leg, (0.06, 0.0, -0.42), (0.22, 0.25, -0.26))):
        parts[name + "_v"], parts[name + "_t"] = mesh(f, lo, hi, step * 0.6)
    np.savez_compressed(out, **parts)
    r = np.linalg.norm(np.vstack([parts[k] for k in parts if k.endswith("_v") or k == "body_full"]), axis=1).max()
    print({k: x.shape for k, x in parts.items()}, f"max radius {r:.3f}")


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.008)
