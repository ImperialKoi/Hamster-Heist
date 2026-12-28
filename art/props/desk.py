"""The desk and what belongs to the nests: the reference pieces for all other props."""
from mats import *
from shapes import *


@prop("desk_top", res=2048, ground=True, views=((0, 48), (30, 20), (0, 89), (8, 12)))
def desk_top():
    # A walnut desk with a thick felt mat. The mat's surface is z = 0; the wood around it lies a hair lower.
    wood_ = wood("#6b4632", along="x", scale=0.5, rough=0.46, edge_width=0.2, edge_amount=0.35)
    out = [box((34, 22, 0.98), (0, 0, -0.51), wood_, 0.14, segments=4, cuts=3)]
    f = felt("#5a5473", decal=Decal("desk_mat.png", (0, -0.5), (32, 20)), dirt=0)
    out.append(box((32.0, 20.0, 0.12), (0, -0.5, -0.06), f, 0.05, segments=2))
    return out


@prop("flowerpot")
def flowerpot():
    # Upside down: the wide rim stands on the desk, berries grow on the flat bottom.
    clay = terracotta("#c4694a")
    pot = lathe([(0.0, 2.28), (0.16, 2.28, 0.02), (0.18, 2.40, 0.03), (1.13, 2.40, 0.12), (1.19, 0.78, 0.05), (1.25, 0.74, 0.06), (1.25, 0.0, 0.06), (0, 0)], mat=clay, steps=72, wobble=0.012, seed=4)
    moss = felt("#6f8a58", edge_amount=0.5)
    out = [pot]
    r = np.random.default_rng(3)
    for a0, z, n in ((215, 0.76, 5), (262, 0.02, 4), (318, 0.76, 4), (20, 0.02, 3)):   # a few cushions of moss
        for k in range(n):
            s = 0.24 * (1 - 0.13 * k) * r.uniform(0.8, 1.1)
            a = math.radians(a0 + 9.5 * (k // 2 + 1) * (1 if k % 2 else -1) * (k > 0))
            b = lathe([(0, s * 0.62), (s * 0.9, s * 0.30, s * 0.5), (s, 0, 0.02), (0, 0)], mat=moss, steps=16, round=s * 0.3, wobble=0.012, seed=k)
            out.append(move(b, (1.17 * math.cos(a), 1.17 * math.sin(a), z - 0.03)))
    return out


@prop("gumdrop", res=512)
def gumdrop():
    # Springy: it launches whoever touches it, so it is the brightest thing on the desk.
    s = sugar("#58b04c")
    return [lathe([(0, 0.62), (0.50, 0.61, 0.5), (0.80, 0.34, 0.3), (0.86, 0.06, 0.08), (0.82, 0.0, 0.03), (0, 0)], mat=s, steps=64, round=0.3, wobble=0.012, seed=2)]


def nest(label, lining, trim, thread):
    """Drawer of a matchbox, open towards +x, lined with a felt cushion and wood shavings."""
    kraft = card("#c39a6b")
    x0, x1, y1, t = -2.42, 1.40, 2.40, 0.32
    wall = [(x0, -y1), (x1, -y1, 0.1), (x1, -y1 + t, 0.1), (x0 + t, -y1 + t), (x0 + t, y1 - t), (x1, y1 - t, 0.1), (x1, y1, 0.1), (x0, y1)]
    out = [prism(wall, 0.70, mat=kraft, round=0.07, corner=0.09)]
    side = card(trim, decal=None)
    out += [box((3.45, 0.05, 0.54), (-0.5, -2.40, 0.35), card(trim, decal=Decal(label, (-0.5, 0.35), (3.35, 0.47), "y", -1)), 0.02),
            box((3.45, 0.05, 0.54), (-0.5, 2.40, 0.35), card(trim, decal=Decal(label, (0.5, 0.35), (3.35, 0.47), "y", 1)), 0.02),
            box((0.05, 4.45, 0.54), (-2.42, 0, 0.35), side, 0.02)]
    out.append(box((3.5, 4.2, 0.05), (-0.4, 0, 0.0), kraft, 0.02))
    cushion = felt(lining, dirt=0.5, dirt_width=0.35)
    out.append(prism(rect(3.35, 4.0), 0.09, (-0.42, 0, 0.0), cushion, 0.05, corner=0.35))
    hem = [(-0.42 + 1.5 * a, 1.82 * b) for a, b in ((-1, -0.86), (-0.9, -1), (0.9, -1), (1, -0.86), (1, 0.86), (0.9, 1), (-0.9, 1), (-1, 0.86), (-1, -0.86))]
    out += stitches(hem, flat(thread, 0.85), 0.15, 0.11, 0.024, 0.108)
    curl = wood("#dcb984", along="x", rough=0.7, scale=2)
    r = np.random.default_rng(7)
    for k in range(16):                                             # shavings along the walls
        a = r.uniform(0, 6.28)
        rad, w = r.uniform(0.09, 0.16), r.uniform(0.05, 0.09)
        side_ = k % 3
        x, y = (-1.98 + r.uniform(0, 0.12), r.uniform(-1.8, 1.8)) if side_ == 0 else (r.uniform(-1.8, 1.0), 1.92 * (1 if side_ == 1 else -1))
        n = 16
        pts = [(rad * (1 - 0.035 * j) * math.cos(0.55 * j), rad * (1 - 0.035 * j) * math.sin(0.55 * j)) for j in range(n)]
        bm = bmesh.new()
        rows = [[bm.verts.new((p[0], z, p[1])) for p in pts] for z in (-w, w)]
        for j in range(n - 1):
            bm.faces.new((rows[0][j], rows[0][j + 1], rows[1][j + 1], rows[1][j]))
        o = from_bmesh(bm, "curl")
        modifier(o, "SOLIDIFY", thickness=0.018, offset=0)
        out.append(move(_mat(bake_modifiers(o), curl), (x, y, 0.09 + rad * 0.9), (r.uniform(-25, 25), r.uniform(-20, 20), math.degrees(a))))
    return out


def _mat(o, m):
    o.data.materials.clear()
    o.data.materials.append(m)
    o.data.shade_smooth()
    return o


@prop("matchbox")
def matchbox():
    return nest("matchbox_ginger.png", "#a8602c", "#c96f28", "#ffd9a0")


@prop("matchbox_blue")
def matchbox_blue():
    return nest("matchbox_blue.png", "#41597f", "#46699f", "#d5e2ff")
