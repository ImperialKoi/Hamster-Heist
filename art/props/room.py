"""The room around the desk: the wall with the window, and the two tall things in the back corners."""
from mats import *
from shapes import *


# ------------------------------------------------------------------------------------------------------------- helpers
def _mats(o, *ms, smooth=True):
    o.data.materials.clear()
    for m in ms:
        o.data.materials.append(m)
    if smooth:
        o.data.shade_smooth()
    return o


def lathe(profile, at=(0, 0, 0), mat=None, steps=48, round=0.06, rot=(0, 0, 0), soft=2):
    """Like shapes.lathe, with fewer rings in the rounded corners."""
    bm, rings = bmesh.new(), []
    for r, z in fillet(profile, round, soft):
        rings.append([bm.verts.new((0, 0, z))] if r < 1e-5 else [bm.verts.new((r * math.cos(6.28319 * k / steps), r * math.sin(6.28319 * k / steps), z)) for k in range(steps)])
    for a, b in zip(rings, rings[1:]):
        for k in range(steps):
            q = [a[k % len(a)], b[k % len(b)], b[(k + 1) % len(b)], a[(k + 1) % len(a)]]
            q = [v for i, v in enumerate(q) if v not in q[:i]]
            if len(q) > 2:
                bm.faces.new(q)
    return move(_mats(from_bmesh(bm, "lathe"), mat), at, rot)


def lighter(objs, ratio, least=100):
    """Fewer triangles on turned and draped parts; flat stretches go first, so nothing visible changes."""
    for o in objs:
        if o.name.split(".")[0] in ("lathe", "ring") and len(o.data.polygons) > least / 2:
            modifier(o, "DECIMATE", ratio=ratio)
            bake_modifiers(o)
    return objs


def cull(objs, hidden):
    """Drops faces nobody can see, so that the texture is spent on the others."""
    for o in objs:
        if o.name.startswith("drape"):
            continue
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if hidden(f)], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    return objs


def flowing(points, n=12):
    """Smooth curve through the points of a profile."""
    P = np.array([points[0]] + list(points) + [points[-1]], float)
    out = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for t in np.arange(0, 1, 1 / max(1, round(n / (len(points) - 1)))):
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out + [tuple(P[-1])]


def plate(outline, depth, y, mat, round=0.06, segments=2, corner=0.0):
    """Board on the wall: outline in (x, z), from y (its back) `depth` towards the player."""
    return prism(outline, depth, (0, y, 0), mat, round, corner, (90, 0, 0), segments)


def sheet(quads, mat, cuts=0):
    """Loose faces, each a list of points, seen from their front only."""
    bm = bmesh.new()
    for q in quads:
        bm.faces.new([bm.verts.new(p) for p in q])
    o = _mats(from_bmesh(bm, "sheet"), mat, smooth=False)
    return o


def grid(f, nu, nv, mat, coords=None, name="cloth"):
    """Surface f(u, v) -> (x, y, z). coords(u, v) -> position on the cloth, for patterns that must follow the folds."""
    bm = bmesh.new()
    lay = bm.verts.layers.float_vector.new("cloth")
    rows = []
    for j in range(nv + 1):
        row = []
        for i in range(nu + 1):
            u, v = i / nu, j / nv
            w = bm.verts.new(f(u, v))
            if coords:
                w[lay] = (*coords(u, v), 0)
            row.append(w)
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for i in range(nu):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    return _mats(from_bmesh(bm, name), mat)


def ring(R, r, at, mat, rot=(0, 0, 0), n=14, m=5):
    bm = bmesh.new()
    V = [[bm.verts.new(((R + r * math.cos(6.28319 * j / m)) * math.cos(6.28319 * i / n), (R + r * math.cos(6.28319 * j / m)) * math.sin(6.28319 * i / n), r * math.sin(6.28319 * j / m))) for j in range(m)] for i in range(n)]
    for i in range(n):
        for j in range(m):
            bm.faces.new((V[i][j], V[(i + 1) % n][j], V[(i + 1) % n][(j + 1) % m], V[i][(j + 1) % m]))
    return move(_mats(from_bmesh(bm, "ring"), mat), at, rot)


def tile(g, image, u, v, w, h):
    """A picture repeated every w x h units -> (colour, mask)"""
    im = g.node("ShaderNodeTexImage", {"extension": "REPEAT", "interpolation": "Cubic"}, Vector=g.vec(g.mul(u, 1 / w), g.mul(v, 1 / h)))
    im.image = bpy.data.images.load(os.path.join(DECALS, image), check_existing=True)
    return im.outputs["Color"], im.outputs["Alpha"]


def wallpaper(color="#50557f"):
    g = Graph("wallpaper")
    x, y, z = g.axes()
    tooth, blot = g.noise(14.0, 3, 0.6), g.noise(0.35, 3, 0.55)
    c = g.ramp(g.add(g.mul(tooth, 0.25), g.mul(blot, 0.75)), [(0.32, "#454a72"), (0.50, color), (0.72, "#5a5f8b")])
    stripe = g.step(g.math("SINE", g.mul(x, 6.28319 / 3.0)), -0.12, 0.12, 0.0, 1.0)
    c = g.mix(c, "#5a5e8a", g.mul(stripe, 0.32))
    p, a = tile(g, "wallpaper.png", x, z, 6, 6)
    c = g.mix(c, p, g.mul(a, 0.55))
    return g.finish(c, 0.9, tooth, 0.008, edge_amount=0.0, dirt=0.6, dirt_width=0.9)


def curtain_cloth():
    g = Graph("curtain")
    n = g.node("ShaderNodeAttribute", {"attribute_name": "cloth"}).outputs["Vector"]
    u, v, _ = g.axes(n)
    slub, blot = g.noise(7.0, 3, 0.6, vec=g.scaled((1, 0.2, 1), vec=n)), g.noise(0.6, 3, 0.5)
    c = g.ramp(g.add(g.mul(slub, 0.5), g.mul(blot, 0.5)), [(0.30, "#93627a"), (0.52, "#a87386"), (0.75, "#b98693")])
    wide = g.step(g.math("SINE", g.mul(u, 6.28319 / 2.0)), 0.30, 0.38)
    c = g.mix(c, "#80567a", g.mul(wide, 0.75))
    line = g.step(g.math("ABSOLUTE", g.sub(g.math("SINE", g.mul(u, 6.28319 / 2.0)), 0.18)), 0.11, 0.07)
    c = g.mix(c, "#d6b9a0", g.mul(line, 0.75))
    p, a = tile(g, "curtain_stars.png", u, v, 2, 3)
    c = g.mix(c, p, g.mul(a, 0.9))
    return g.finish(c, 0.92, slub, 0.02, edge_amount=0.30, edge_width=0.25, dirt=0.4, dirt_width=0.5, Sheen_Weight=0.2)


# ------------------------------------------------------------------------------------------------------------- the wall
def curtain(s, mat, tie, brass):
    """One curtain, gathered to its side by a felt band. s = 1 right, -1 left."""
    top, knot, low = 13.72, 6.5, 2.52

    def edges(z):
        if z > knot:
            t = (top - z) / (top - knot)
            return 7.5 + 3.35 * t ** 2.3, 13.25 - 0.85 * t ** 1.8, 0.46 - 0.10 * t
        t = (knot - z) / (knot - low)
        return 10.85 - 0.95 * t ** 0.55, 12.4 + 0.75 * t ** 0.6, 0.36 + 0.10 * t

    def f(u, v):
        z = top - (top - low) * v
        a, b, deep = edges(z)
        pinch = math.exp(-((z - knot) / 0.55) ** 2)
        k = u + 0.012 * math.sin(6.28 * 3 * u + 5 * v)
        fold = 0.5 - 0.5 * math.cos(6.28319 * 6 * k + 0.7 * math.sin(3.1 * v + s) * math.sin(math.pi * u))
        y = -0.10 - deep * fold - pinch * 0.12 * math.sin(math.pi * u) - 0.10 * math.sin(math.pi * u)
        x = a + (b - a) * (u + 0.0045 * math.sin(6.28319 * 12 * u))
        z += (0.05 * math.sin(6.28319 * 6 * u + 1) + 0.10 * (0.5 - u)) * v ** 6
        return (s * x, y, z)
    o = grid(f, 48, 15, mat, lambda u, v: (u * 11, (1 - v) * 11.2), name="drape")
    if s < 0:
        o.data.flip_normals()
    m = 0.5 * (edges(knot)[0] + edges(knot)[1])
    n = 28
    loop = [(s * m + 0.98 * math.cos(6.28319 * k / n), -0.34 + 0.46 * math.sin(6.28319 * k / n), knot + 0.16 * s * math.cos(6.28319 * k / n)) for k in range(n)]
    bm = bmesh.new()                                             # flat band around the bundle
    rows = [[bm.verts.new((x, y, z + h)) for x, y, z in loop] for h in (-0.24, -0.20, 0.20, 0.24)]
    for v in rows[0] + rows[3]:
        v.co.x, v.co.y = s * m + (v.co.x - s * m) * 0.94, -0.34 + (v.co.y + 0.34) * 0.86
    for a, b in zip(rows, rows[1:]):
        for i in range(n):
            if (loop[i][1] + loop[(i + 1) % n][1]) / 2 < -0.12:
                bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    band = _mats(from_bmesh(bm, "band"), tie)
    out = [o, band]
    tx = s * m - s * 0.62                                        # tassel
    out.append(lathe([(0, 0.0), (0.16, -0.03), (0.19, -0.20), (0.11, -0.32), (0.24, -0.52), (0.30, -1.15), (0, -1.15)], (tx, -0.86, knot - 0.22), tie, 14, 0.05))
    out.append(ring(0.15, 0.05, (tx, -0.86, knot - 0.54), brass, n=14))
    out.append(lathe([(0, 0.34), (0.20, 0.30), (0.24, 0.16), (0.10, 0.10), (0.10, 0), (0, 0)], (s * 13.0, 0.0, knot + 0.25), brass, 14, 0.05, (90, 0, 0)))
    for k in range(6):                                           # rings on the pole
        x = s * (7.75 + 5.25 * (k + 0.5) / 6 + 0.06 * math.sin(7 * k))
        out.append(ring(0.29, 0.055, (x, -0.52, 14.02), brass, (8 * math.sin(3 * k), 90, 5 * math.cos(5 * k)), 14))
    return out


@prop("back_wall", res=2048, views=((0, 3), (28, 14), (-16, 40), (0, 26)), zoom=1.45, underside=True)
def back_wall():
    paper_ = wallpaper()
    panel = painted("#6a6b97", under="#b59a86", along="z", wear=0.35, rough=0.62, strokes=0.8, dirt=0.6, dirt_width=0.22)
    rail = painted("#7475a0", under="#b59a86", along="x", wear=0.6, rough=0.58, strokes=0.8, dirt_width=0.25)
    cream = painted("#b7a89f", under="#8a6448", along="x", wear=0.8, rough=0.55, strokes=0.8, dirt=0.5, dirt_width=0.35, edge_width=0.16, edge_amount=0.4)
    creamz = painted("#b7a89f", under="#8a6448", along="z", wear=0.8, rough=0.55, strokes=0.8, dirt=0.5, dirt_width=0.35, edge_width=0.16, edge_amount=0.4)
    sash = painted("#a4979a", under="#8a6448", along="z", wear=0.9, rough=0.55, strokes=0.8, dirt=0.4, dirt_width=0.25, edge_width=0.14, edge_amount=0.4)
    sillm = painted("#b7a89f", under="#8a6448", along="x", wear=0.9, rough=0.5, strokes=0.8, dirt=0.4, edge_width=0.16, decal=Decal("claws.png", (4.6, 2.36), (1.5, 0.5), "y", -1))
    brass, walnut = metal("#b98d4a"), wood("#7a4f36", along="x", scale=0.8)
    out = []
    # ---- wainscot: broad boards with a groove between them, a rail along the top, a skirting board far below
    r = np.random.default_rng(5)
    n, z0, z1 = 40, -12.6, 1.36
    w = 60 / n
    bm = bmesh.new()
    for k in range(n):
        a, b, d = -30 + w * k, -30 + w * (k + 1), r.uniform(0.0, 0.035)
        cols = [(a, 0.09), (a + 0.09, d), (b - 0.09, d), (b, 0.09)]
        lo, hi = [bm.verts.new((x, y, z0)) for x, y in cols], [bm.verts.new((x, y, z1)) for x, y in cols]
        for i in range(3):
            bm.faces.new((lo[i], lo[i + 1], hi[i + 1], hi[i]))
    out.append(_mats(from_bmesh(bm, "boards"), panel, smooth=False))
    for k in range(4):
        a, b = -30 + 15 * k, -15 + 15 * k
        out.append(plate([(a + 0.012, 1.30), (b - 0.012, 1.30), (b - 0.012, 1.98), (a + 0.012, 1.98)], 0.20, 0.155, rail, 0.05))
        out.append(plate([(a + 0.012, -15), (b - 0.012, -15), (b - 0.012, -12.4), (a + 0.012, -12.4)], 0.20, 0.155, rail, 0.07))
    for s in (-1, 1):                                            # shelf moulding on top of the rail, beside the sill
        for a, b in ((10.75, 20.3), (20.32, 30)):
            q = sorted((s * a, s * b))
            out.append(box((q[1] - q[0], 0.42, 0.26), ((q[0] + q[1]) / 2, -0.10, 2.15), rail, 0.09))
    for k in range(4):                                           # picture rail right under the ceiling
        out.append(plate([(-29.99 + 15 * k, 14.76), (-15.01 + 15 * k, 14.76), (-15.01 + 15 * k, 15), (-29.99 + 15 * k, 15)], 0.22, 0.02, rail, 0.07))
    # ---- wallpaper around the opening
    arch = lambda x, z: z - 1.0 * (x / 9) ** 2                   # the opening's top is a flat arch
    xs = np.linspace(-9.45, 9.45, 25)
    quads = [[(-30, 0, 2.1), (-9.45, 0, 2.1), (-9.45, 0, 15), (-30, 0, 15)], [(9.45, 0, 2.1), (30, 0, 2.1), (30, 0, 15), (9.45, 0, 15)]]
    quads.append([(x, 0, arch(x, 13.4)) for x in xs] + [(9.45, 0, 15), (-9.45, 0, 15)])
    out.append(sheet(quads, paper_))
    # ---- the window: lining, casing, sill
    lin = [[(-9, -0.1, 2.4), (-9, 1.05, 2.4), (-9, 1.05, 12.02), (-9, -0.1, 12.02)], [(9, 1.05, 2.4), (9, -0.1, 2.4), (9, -0.1, 12.02), (9, 1.05, 12.02)]]
    out.append(sheet(lin, creamz))
    xs = np.linspace(-9, 9, 25)
    o = grid(lambda u, v: (-9 + 18 * u, -0.1 + 1.15 * v, arch(-9 + 18 * u, 13)), 24, 1, cream)
    o.data.flip_normals()
    if o.data.polygons[12].normal.z > 0:
        o.data.flip_normals()
    out.append(o)
    for s in (-1, 1):
        a, b = sorted((s * 8.97, s * 10.05))
        out.append(plate(rect(b - a, 10.1, ((a + b) / 2, 7.45)), 0.30, 0.02, creamz, 0.09, 3))
        a, b = sorted((s * 9.72, s * 10.12))
        out.append(plate(rect(b - a, 9.7, ((a + b) / 2, 7.25)), 0.42, 0.02, creamz, 0.10, 3))       # raised outer moulding
    lower = [(x, arch(x, 12.97)) for x in np.linspace(-9.0, 9.0, 17)]
    upper = [(x, 14.02 - 0.98 * (x / 10.3) ** 2) for x in np.linspace(10.3, -10.3, 17)]
    out.append(plate([(-10.3, 11.95), (-9.0, 11.95)] + lower[1:-1] + [(9.0, 11.95), (10.3, 11.95)] + upper, 0.40, 0.02, cream, 0.08, 3))
    out.append(plate([(-0.62, 12.78), (0.62, 12.78), (0.92, 14.16), (-0.92, 14.16)], 0.56, 0.02, creamz, 0.10, 3))   # keystone with a star
    out.append(plate(star(5, 0.42, 0.20, (0, 13.44)), 0.10, -0.50, brass, 0.03))
    out.append(box((21.4, 1.98, 0.50), (0, 0.10, 2.35), sillm, 0.14, segments=4, cuts=0))
    # ---- two sashes. The lower one is pushed up, a little crooked, and rests on a pencil
    z0, z1 = 7.95, 12.95
    ys = 0.86
    out.append(plate(rect(17.98, 0.62, (0, z0 + 0.31)), 0.20, ys, sash, 0.05))
    for s in (-1, 1):
        out.append(plate(rect(0.55, 4.3, (s * 8.72, z0 + 2.2)), 0.17, ys - 0.012, sash, 0.05))
    low, up = [(x, arch(x, z1 - 0.52)) for x in np.linspace(-8.98, 8.98, 15)], [(x, arch(x, z1 + 0.06)) for x in np.linspace(8.98, -8.98, 15)]
    out.append(plate(low + up, 0.185, ys - 0.005, sash, 0.05))
    out.append(plate(rect(0.44, 4.7, (0, z0 + 2.55)), 0.15, ys - 0.02, sash, 0.05))
    inner, y2 = [], 0.52
    inner.append(plate(rect(17.7, 0.80, (0, 0.40)), 0.24, y2, sash, 0.07))
    inner.append(plate(rect(17.7, 0.50, (0, 4.35)), 0.24, y2, sash, 0.06))
    for s in (-1, 1):
        inner.append(plate(rect(0.62, 4.5, (s * 8.54, 2.3)), 0.21, y2 - 0.012, sash, 0.06))
        inner.append(lathe([(0, 0.20), (0.30, 0.20), (0.34, 0.07), (0.22, 0.0), (0, 0)], (s * 4.6, y2 - 0.23, 0.40), brass, 18, 0.06, (90, 0, 0)))   # knobs to lift it
    inner.append(plate(rect(0.46, 4.2, (0, 2.4)), 0.17, y2 - 0.03, sash, 0.05))
    for o in inner:
        out.append(move(o, (0, 0, 7.12), (0, -0.7, 0)))
    px, pz = 7.35, 7.02                                          # the pencil
    hexa = [(0.21 * math.cos(math.radians(60 * k + 30)), 0.21 * math.sin(math.radians(60 * k + 30))) for k in range(6)]
    pencil = [prism(hexa, 3.55, (0, 0, 0.72), painted("#a58a52", along="z", wear=0.4), 0.03, segments=2),
              lathe([(0, 0.02), (0.05, 0.02), (0.205, 0.735), (0, 0.735)], mat=wood("#d3ab7c", along="z"), steps=18, round=0.02),
              lathe([(0, 0.0), (0.03, 0.0), (0.085, 0.20), (0, 0.20)], mat=flat("#3a3848"), steps=14, round=0.02),
              lathe([(0, 0.24), (0.225, 0.24), (0.225, 0), (0, 0)], (0, 0, 4.20), brass, 18, 0.03),
              lathe([(0, 0.24), (0.19, 0.24), (0.20, 0), (0, 0)], (0, 0, 4.42), flat("#b86f74", 0.9), 18, 0.07)]
    for o in pencil:
        out.append(move(o, (px, 0.30, 2.58), (0, 3.0, 0)))
    # ---- curtains on a walnut pole with acorns at its ends
    out.append(tube([(-13.75, -0.52, 14.30), (0, -0.52, 14.26), (13.75, -0.52, 14.30)], 0.17, mat=walnut, sides=12, steps=3))
    for s in (-1, 1):
        nut = lathe([(0, 1.02), (0.05, 1.0), (0.07, 0.90), (0.26, 0.72, 0.1), (0.33, 0.36, 0.1), (0.30, 0.30), (0, 0.30)], mat=brass, steps=20, round=0.04)
        cap = lathe([(0, 0.40), (0.38, 0.38), (0.40, 0.20, 0.08), (0.20, 0.0), (0, 0)], mat=walnut, steps=20, round=0.06)
        for o in (nut, cap):
            out.append(move(o, (s * 13.7, -0.52, 14.30), (0, 90 * s, 0)))
        out.append(box((0.30, 0.62, 0.34), (s * 13.35, -0.27, 14.30), walnut, 0.07))
    cloth_, tie = curtain_cloth(), felt("#a98a5c")
    for s in (-1, 1):
        out += curtain(s, cloth_, tie, brass)
    # ---- great-aunt Nutmeg in an oval frame
    X, Z = -21.6, 8.4
    frame = lathe([(1.78, 0.10), (1.80, 0.20), (2.02, 0.34, 0.06), (2.34, 0.30, 0.08), (2.42, 0.12), (2.40, 0.0)], mat=wood("#6f4a35", scale=0.9), steps=40, round=0.05)
    bead = lathe([(1.72, 0.08), (1.72, 0.17), (1.86, 0.17), (1.86, 0.08)], mat=brass, steps=40, round=0.03)
    pic = paper("#566a62", decal=Decal("aunt_nutmeg.png", (X, Z), (3.75, 4.6), "y", -1), dirt=0.5)
    face = lathe([(0, 0.09), (1.80, 0.09), (1.80, 0.0)], mat=pic, steps=40, round=0.0)
    for o in (frame, bead, face):
        o.data.transform(Matrix.Diagonal((1.0, 1.24, 1.0, 1.0)))
        out.append(move(o, (X, 0.0, Z), (90, 0, 0)))
    out.append(plate([(X - 0.95, Z - 3.62), (X + 0.95, Z - 3.62), (X + 0.95, Z - 3.18), (X - 0.95, Z - 3.18)], 0.09, 0.01, brass, 0.03, corner=0.1))
    # ---- a warning, taped up by a child
    X, Z = 20.9, 8.3
    draw = paper("#e2d5ba", decal=Decal("beware_cat.png", (X, Z), (4.3, 5.4), "y", -1, rot=math.radians(-3.5)))

    def leaf(u, v):
        x, z = (u - 0.5) * 4.6, (0.5 - v) * 5.8
        curl = 0.34 * max(0, u + v - 1.35) ** 1.6 * 3 + 0.16 * max(0, (1 - u) + v - 1.55) * 2
        a = math.radians(-3.5)
        return (X + x * math.cos(a) - z * math.sin(a), -0.045 - curl, Z + x * math.sin(a) + z * math.cos(a))
    o = grid(leaf, 6, 8, draw)
    modifier(o, "SOLIDIFY", thickness=0.035, offset=0)
    out.append(bake_modifiers(o))
    for s, c, t in ((-1, "#7f9a94", 38), (1, "#b98b63", -47)):
        out.append(box((1.5, 0.03, 0.52), (X + s * 2.05 + 0.15, -0.085, Z + 2.62 - 0.12 * s), paper(c), 0.012, (0, t, 0), segments=1))
    # ---- paper stars on a string, from the pole to the edge of the room
    paint = [paper(c, edge_amount=0.5) for c in ("#c9a765", "#b07f86", "#8fa0a8")]
    for s in (-1, 1):
        P = [(s * (14.1 + 15.7 * t), -0.07, 14.25 - 1.9 * math.sin(math.pi * t) ** 0.9 + 0.25 * t) for t in np.linspace(0, 1, 9)]
        out.append(tube(P, 0.035, mat=flat("#a89a8c", 0.9), sides=8, steps=2))
        for k, t in enumerate((0.13, 0.32, 0.51, 0.70, 0.88)):
            x, z = np.interp(t, np.linspace(0, 1, 9), [p[0] for p in P]), np.interp(t, np.linspace(0, 1, 9), [p[2] for p in P])
            a = 0.66 if k % 2 else 0.52
            out.append(plate(star(5, a, a * 0.5, (x, z - 0.30), 90 + 11 * math.sin(5 * k + s)), 0.10, -0.06, paint[k % 3], 0.03, 1))

    def hidden(f):                                               # backs, and whatever is buried in the wall
        if f.normal.y > 0.95:
            return True
        return all(v.co.y > 0.10 and (abs(v.co.x) > 9.03 or v.co.z < 2.0) for v in f.verts)
    return cull(lighter(out, 0.38), hidden)


# --------------------------------------------------------------------------------------------------------- the desk lamp
def shade_enamel(color, c, d, decal):
    """Enamel that is chipped only along the rim: a few small dark spots, where the shade has bumped into things."""
    g = Graph("shade")
    v = g.node("ShaderNodeVectorMath", {"operation": "DOT_PRODUCT"})
    g.put(v.inputs[0], g.pos)
    v.inputs[1].default_value = d
    low = g.sub(v.outputs["Value"], float(c.dot(d)))             # 0 in the middle of the shade, 0.78 at its rim
    near = g.step(low, 0.30, 0.78, -0.30, 0.0)
    chip = g.step(g.add(g.noise(2.6, 4, 0.6), near), 0.60, 0.615)
    tide = g.step(g.add(g.noise(2.6, 4, 0.6), near), 0.575, 0.60)
    k = g.ramp(g.noise(0.9, 3, 0.5), [(0.30, "#6f866b"), (0.55, color), (0.80, "#859b7f")])
    k = g.mix(g.mix(k, "#a7b698", g.mul(tide, 0.7)), "#4b3d40", chip)
    return g.finish(k, g.linear(chip, 0, 1, 0.24, 0.7), g.noise(2.0, 2, 0.4), 0.010, edge_amount=0.0, dirt=0.25, Specular_IOR_Level=0.5, decal=decal)


@prop("lamp_base", views=((0, 40), (-40, 8), (140, 20), (58, 2)), zoom=0.95)
def lamp_base():
    sage = enamel("#758a70", chips=0.7)
    brass = metal("#c0924a")
    out = [lathe([(0, 0.50), (1.80, 0.50, 0.14), (1.90, 0.30, 0.10), (1.92, 0.0, 0.03), (0, 0)], mat=sage, steps=64)]
    out.append(lathe([(1.86, 0.17), (1.945, 0.17), (1.945, 0.08), (1.86, 0.08)], mat=brass, steps=64, round=0.02))
    foot, joint = Vector((-0.35, 1.22, 0.46)), Vector((-0.62, 1.42, 6.70))
    out.append(lathe([(0, 0.56), (0.20, 0.56), (0.24, 0.36), (0.40, 0.24, 0.08), (0.48, 0.02), (0.48, 0), (0, 0)], foot, brass, 32, 0.04))
    out.append(tube([foot + Vector((0, 0, 0.3)), foot.lerp(joint, 0.5) + Vector((-0.03, 0.02, 0)), joint], 0.15, mat=sage, sides=16, steps=5))
    # shade: looks down towards the middle of the desk
    d = Vector((0.45, -0.35, -0.82)).normalized()
    c = Vector((1.98, -0.70, 9.0))
    turn = Matrix.Translation(c) @ Vector((0, 0, -1)).rotation_difference(d).to_matrix().to_4x4()
    curve = flowing([(0.50, 1.30), (0.92, 1.12), (1.45, 0.68), (1.92, 0.08), (2.24, -0.45), (2.49, -0.78)], 15)
    outer = [(0, 1.62), (0.42, 1.62, 0.10)] + [(a, b, 0) for a, b in curve]
    shade = lathe(outer, mat=shade_enamel("#758a70", c, d, Decal("lamp_star.png", (1.62, -2.28), (1.15, 1.0), "z", 1, rot=-0.25)), steps=60)
    inside = lathe([(a - 0.07, b - 0.04, 0) for a, b in curve[::-1]] + [(0, 1.18)], mat=enamel("#f3dfb4", chips=0.0, rough=0.4, dirt=0.0, edge_amount=0.0), steps=60)
    lip = ring(2.47, 0.065, (0, 0, -0.78), brass, n=60, m=6)
    cap = lathe([(0, 2.12), (0.13, 2.10), (0.17, 1.96), (0.12, 1.88), (0.30, 1.78, 0.08), (0.34, 1.60), (0, 1.60)], mat=brass, steps=28, round=0.05)
    socket = lathe([(0, 1.1), (0.40, 1.1), (0.38, 0.62), (0, 0.62)], mat=brass, steps=28, round=0.05)
    bulb = lathe([(0, 0.72), (0.30, 0.70), (0.36, 0.52, 0.2), (0.74, 0.18, 0.35), (0.76, -0.30, 0.4), (0.42, -0.62, 0.35), (0, -0.70)], mat=flat("#fff0c8", 0.35), steps=36, round=0.2)
    for o in (shade, inside, lip, cap, socket, bulb):
        o.data.transform(turn)
        out.append(o)
    neck = turn @ Vector((0, 0, 1.72))
    # arm and the brass joint with its wing nut
    back = joint + (joint - neck).normalized() * 0.75
    out.append(tube([back, joint, joint.lerp(neck, 0.5) + Vector((0, 0, 0.10)), neck], 0.13, mat=sage, sides=16, steps=5))
    out.append(lathe([(0, 0.30), (0.20, 0.28), (0.29, 0.12), (0.29, -0.12), (0.20, -0.28), (0, -0.30)], back, brass, 24, 0.09))
    side = (neck - joint).cross(Vector((0, 0, 1))).normalized()
    q = Matrix.Translation(joint) @ Vector((0, 0, 1)).rotation_difference(side).to_matrix().to_4x4()
    hub = [lathe([(0, 0.34), (0.32, 0.34), (0.40, 0.22), (0.40, -0.22), (0.32, -0.34), (0, -0.34)], mat=brass, steps=32, round=0.05),
           lathe([(0, 0.58), (0.13, 0.58), (0.15, 0.3), (0, 0.3)], mat=brass, steps=18, round=0.03),
           prism([(-0.10, -0.08), (0.10, -0.08), (0.44, 0.02), (0.46, 0.22), (0.30, 0.24), (0.0, 0.10), (-0.30, 0.24), (-0.46, 0.22), (-0.44, 0.02)], 0.10, (0, 0, 0.46), brass, 0.035, 0.05)]
    for o in hub:
        o.data.transform(q)
        out.append(o)
    # mended with washi tape, and a chain with a wooden acorn
    z = 0.42
    p = foot.lerp(joint, z)
    out.append(lathe([(0.10, 0.36), (0.185, 0.36), (0.185, 0), (0.10, 0)], (p.x - 0.03, p.y + 0.02, p.z), paper("#c08a7c", decal=None), 20, 0.02, (0, 2, 8)))
    out.append(prism([(0, 0), (0.62, 0.05), (0.52, 0.16), (0.62, 0.30), (0, 0.30)], 0.04, (p.x + 0.08, p.y - 0.13, p.z + 0.03), paper("#c08a7c"), 0.012, 0, (90, 0, -8), 1))
    a = Vector((1.25, -0.14, 10.2))
    for k in range(20):
        out.append(lathe([(0, 0.055), (0.055, 0.0), (0, -0.055)], (a.x, a.y, a.z - 0.135 * k - 0.6), brass, 8, 0.03))
    e = a.z - 0.135 * 20 - 0.6
    out.append(lathe([(0, 0.02), (0.20, -0.02), (0.24, -0.17), (0.0, -0.17)], (a.x, a.y, e), wood("#6b4632"), 18, 0.05))
    out.append(lathe([(0, -0.10), (0.19, -0.12), (0.19, -0.32, 0.1), (0.05, -0.50), (0, -0.55)], (a.x, a.y, e), wood("#c08c55", along="z"), 18, 0.05))
    # cloth cable
    out.append(tube([(-0.2, 1.75, 0.16), (-0.25, 2.0, 0.12), (-0.6, 1.98, 0.07), (-1.1, 1.85, 0.07), (-1.5, 1.95, 0.07)], 0.07, mat=cloth("#8d5e52"), sides=8, steps=4))
    return lighter(out, 0.55)


# --------------------------------------------------------------------------------------------------------- the music box
def band(color, image, repeats, z0, z1):
    """Painted wood with a strip of pictures running around it."""
    g = Graph("band")
    x, y, z = g.axes()
    u = g.mul(g.math("ARCTAN2", y, x), repeats / 6.28319)
    v = g.linear(z, z0, z1)
    brush = g.noise(3.0, 4, 0.6)
    c = g.ramp(brush, [(0.30, "#573a52"), (0.52, color), (0.78, "#7c5670")])
    p, a = tile(g, image, u, v, 1, 1)
    c = g.mix(c, p, a)
    return g.finish(c, 0.48, brush, 0.008, edge_amount=0.2, dirt=0.35)


def canopy(R, drop, n, mats, thick=0.035, wave=0.0, hole=0.0, per=4, rows=5, scallop=0.10):
    """Round pleated thing: paper parasol or tutu. n panels in alternating colours."""
    bm = bmesh.new()
    rings = []
    for j in range(rows + 1):
        t = hole + (1 - hole) * j / rows
        ring_ = []
        for i in range(n * per):
            a, q = 6.28319 * i / (n * per), math.sin(math.pi * ((i % per) / per))
            r = R * t * (1 - scallop * q * t)
            z = -drop * (0.35 * t + 0.65 * t * t) - 0.045 * q * t + wave * math.cos(6.28319 * i / per) * t
            ring_.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rings.append(ring_)
    m = n * per
    for a, b in zip(rings, rings[1:]):
        for i in range(m):
            f = bm.faces.new((a[i], b[i], b[(i + 1) % m], a[(i + 1) % m]))
            f.material_index = (i // per) % len(mats)
    if not hole:
        bmesh.ops.remove_doubles(bm, verts=rings[0], dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    index = np.array([f.material_index for f in bm.faces], np.int32)
    o = _mats(from_bmesh(bm, "canopy"), *mats)
    o.data.polygons.foreach_set("material_index", index)
    modifier(o, "SOLIDIFY", thickness=thick, offset=0)
    return bake_modifiers(o)


@prop("music_box", views=((0, 42), (35, 18), (150, 25), (-20, 6)), zoom=1.1)
def music_box():
    walnut, brass = wood("#684430", scale=1.4, along="x"), metal("#c0924a")
    out = [lathe([(0, 0.12), (1.86, 0.12), (1.94, 0.10), (1.94, 0.0, 0.03), (0, 0)], mat=walnut, steps=64, round=0.04),
           lathe([(1.70, 0.47), (1.87, 0.47), (1.87, 0.04), (1.70, 0.04)], mat=band("#694861", "musicbox_band.png", 4, 0.10, 0.41), steps=64, round=0.0),
           lathe([(1.52, 0.42), (1.52, 0.50), (1.93, 0.505, 0.05), (1.94, 0.405, 0.03), (1.80, 0.40)], mat=walnut, steps=64, round=0.03)]
    g = Graph("mirror")
    c, a = g.decal(Decal("musicbox_disc.png", (0, 0), (3.0, 3.0), "z"))
    blot = g.noise(1.1, 3, 0.55)
    base = g.ramp(blot, [(0.30, "#a9b6c8"), (0.55, "#bcc8d6"), (0.8, "#d3dbe3")])
    mirror = g.finish(g.mix(base, c, a), g.linear(a, 0, 1, 0.13, 0.5), None, dirt=0.35, dirt_width=0.12, edge_amount=0, Metallic=0.35, Specular_IOR_Level=0.6)
    out.append(lathe([(0, 0.475), (1.55, 0.475), (1.55, 0.40)], mat=mirror, steps=64, round=0.0))
    # winding key
    key = [lathe([(0, 0.62), (0.075, 0.62), (0.075, 0.10), (0.17, 0.08), (0.17, 0.0), (0, 0)], mat=brass, steps=18, round=0.03)]
    for s in (-1, 1):
        key.append(move(ring(0.17, 0.062, (0, 0, 0), brass, n=22, m=8), (0, s * 0.205, 0.72), (0, 90, 0)))
    for o in key:
        out.append(move(move(o, (1.86, 0, 0.27), (0, 90, 0)), rot=(0, 0, -14)))
    # the dancer: a turned wooden bird on a spring
    X, Y = 0.0, 0.92
    coil = [(0.19 * math.cos(k * 0.785), 0.19 * math.sin(k * 0.785), 0.50 + 0.46 * k / 28) for k in range(29)]
    out.append(tube(coil, 0.042, (X, Y, 0), brass, 8, steps=2))
    out.append(lathe([(0, 0.055), (0.29, 0.05), (0.31, 0.0), (0, 0)], (X, Y, 0.465), brass, 28, 0.02))
    bird = []
    coat, wing_, tummy = painted("#c98f72", wear=0.25, along="z"), painted("#a35a55", wear=0.5, along="z"), painted("#ead9bc", wear=0.0)
    bird.append(lathe([(0, 1.10), (0.20, 1.08, 0.10), (0.335, 0.86, 0.18), (0.255, 0.62, 0.10), (0.43, 0.34, 0.24), (0.30, 0.03, 0.14), (0, 0.0)], mat=coat, steps=40, round=0.1))
    b = lathe([(0, 0.05), (0.15, 0.04), (0.235, 0.0), (0, 0)], mat=tummy, steps=28, round=0.03)      # pale face
    b.data.transform(Matrix.Diagonal((1.05, 0.95, 1.2, 1)))
    bird.append(move(b, (0, -0.268, 0.84), (90, 0, 0)))
    bird.append(lathe([(0, 0.20), (0.02, 0.19), (0.085, 0.0), (0, 0)], (0, -0.30, 0.81), painted("#d6a24a", wear=0), 16, 0.02, (97, 0, 0)))
    for s in (-1, 1):
        bird.append(lathe([(0, 0.05), (0.04, 0.035), (0.05, 0.0), (0, 0)], (s * 0.115, -0.302, 0.90), flat("#2b2a3a", 0.2), 12, 0.02, (90, 0, s * 12)))
        bird.append(lathe([(0, 0.022), (0.045, 0.012), (0.055, 0), (0, 0)], (s * 0.165, -0.292, 0.80), flat("#d08078", 0.8), 12, 0.01, (90, 0, s * 25)))
    for k, a in enumerate((-22, 0, 22)):                         # three curls on the head and three tail feathers
        bird.append(tube([(0, 0.0, 1.06), (0.05 * (k - 1), 0.02, 1.17), (0.11 * (k - 1) + 0.02, 0.0, 1.22 - 0.03 * abs(k - 1))], 0.032, mat=wing_, sides=8, steps=3))
        bird.append(prism([(-0.075, 0), (0.075, 0), (0.12, 0.42), (0, 0.52), (-0.12, 0.42)], 0.07, (0, 0.32 + 0.012 * k, 0.33), wing_, 0.03, 0.0, (38 + 2 * k, 0, a * 0.9), 2))
    feather = [(0, -0.11), (0.30, -0.17), (0.58, -0.10), (0.68, 0.04), (0.50, 0.09), (0.28, 0.13), (0, 0.11)]
    left = prism(feather, 0.09, (0, 0, -0.045), wing_, 0.035, 0.0, (90, 0, 0), 2)
    bird.append(move(left, (-0.30, -0.02, 0.52), (0, 0, 180 + 12)))
    right = prism(feather, 0.09, (0, 0, -0.045), wing_, 0.035, 0.0, (90, 0, 0), 2)
    bird.append(move(right, (0.27, -0.04, 0.50), (0, -48, -10)))
    tutu = canopy(0.66, 0.16, 11, [cloth("#dcc3bb", thread=60), cloth("#c9a3a4", thread=60)], 0.035, 0.035, 0.45, 4, 3, 0.05)
    bird.append(move(tutu, (0, 0, 0.44), (4, -3, 0)))
    bird.append(ring(0.375, 0.035, (0, 0, 0.415), painted("#d6a24a", wear=0), (4, -3, 0), 28, 8))
    # the parasol, held by the raised wing
    tip = Matrix.Translation((0.60, 0.00, 0.86)) @ Matrix.Rotation(math.radians(5), 4, "Y") @ Matrix.Rotation(math.radians(-15), 4, "X")
    for o in (canopy(0.80, 0.34, 8, [paper("#8ea389", edge_amount=0.5), paper("#eadcc0", edge_amount=0.5)], 0.035, per=4, rows=4), ):
        o.data.transform(tip @ Matrix.Translation((0, 0, 0.74)))
        bird.append(o)
    pole = [lathe([(0, 0.88), (0.035, 0.86), (0.05, 0.74), (0.035, 0.70), (0.035, -0.22), (0, -0.24)], mat=wood("#8a5a3b", along="z"), steps=12, round=0.02),
            lathe([(0, 0.93), (0.055, 0.90), (0.055, 0.83), (0, 0.80)], mat=brass, steps=14, round=0.03)]
    for o in pole:
        o.data.transform(tip)
        bird.append(o)
    for o in bird:
        o.data.transform(Matrix.Translation((X - 0.05, Y, 0.93)) @ Matrix.Rotation(math.radians(-5), 4, "Y") @ Matrix.Rotation(math.radians(14), 4, "Z"))
        out.append(o)
    return lighter(out, 0.75)
