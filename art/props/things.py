"""Small and middle-sized things standing around on the desk: obstacles and stepping stones."""
import shapes
from mats import *
from shapes import *
from shapes import _apply


# ------------------------------------------------------------------------------------------------- helpers of this file
def lathe(profile, round=0.06, **k):
    """shapes.lathe with fewer steps in its rounded corners: these things are small and there are many of them."""
    return shapes.lathe(fillet(profile, round, 2), round=0, **k)


def reopen(m):
    """A Graph around a finished material, to add something to it."""
    g = Graph.__new__(Graph)
    g.m, g.nt = m, m.node_tree
    g.bsdf = next(n for n in g.nt.nodes if n.type == "BSDF_PRINCIPLED")
    g.pos = g.node("ShaderNodeTexCoord").outputs["Object"]
    return g


def recolor(m, f):
    """Runs the finished colour of a material through f(graph, colour)."""
    g = reopen(m)
    s = g.bsdf.inputs["Base Color"]
    c = s.links[0].from_socket if s.links else tuple(s.default_value)[:3]
    g.put(s, f(g, c))
    return m


def around(m, image, axis="z", at=0.0, size=1.0, repeat=2, phase=0.0, height=0.0, shade=0.45):
    """Wraps a picture round the z axis (a tin) or round a bar along x at `height` (a crayon). Along the axis it is `size` long
    and centred on `at`; the way round it is repeated; its middle sits at the front (-y), `phase` degrees further on."""
    def f(g, c):
        x, y, z = g.axes()
        turn = g.math("ARCTAN2", x, g.mul(y, -1.0)) if axis == "z" else g.math("ARCTAN2", g.sub(z, height), g.mul(y, -1.0))
        a = g.add(g.mul(g.sub(turn, math.radians(phase)), repeat / (2 * math.pi)), 0.5)
        l = g.add(g.math("DIVIDE", g.sub(z if axis == "z" else x, at), size), 0.5)
        im = g.node("ShaderNodeTexImage", {"extension": "REPEAT", "interpolation": "Cubic"}, Vector=g.vec(a, l) if axis == "z" else g.vec(l, a))
        im.image = bpy.data.images.load(os.path.join(DECALS, image), check_existing=True)
        inside = g.mul(g.step(l, 0.0, 0.004), g.step(l, 1.0, 0.996))
        p = g.mix(im.outputs["Color"], "#2a2438", g.mul(g.cracks(0.12), shade))
        p = g.tone(p, g.linear(g.noise(1.6, 4, 0.6), 0.3, 0.7, 0.90, 1.05))
        return g.mix(c, p, g.mul(im.outputs["Alpha"], inside))
    return recolor(m, f)


def finish_mesh(bm, mat, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = from_bmesh(bm)
    return _apply(o, mat, smooth=smooth)


def loft(rings, mat, caps=True):
    """Skin over closed rings of 3D points (all with the same number of points)."""
    bm = bmesh.new()
    R = [[bm.verts.new(p) for p in r] for r in rings]
    n = len(R[0])
    for a, b in zip(R, R[1:]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if caps:
        for r in (R[0], R[-1]):
            c = bm.verts.new(sum((v.co for v in r), Vector()) / n)
            for k in range(n):
                bm.faces.new((r[k], r[(k + 1) % n], c))
    return finish_mesh(bm, mat)


def around_x(profile, z, mat, steps=40, wobble=0.0, seed=0, round=0.03):
    """Lathe along x: profile [(x, radius), ...] from left to right."""
    o = lathe([(p[1], p[0], *p[2:]) for p in profile][::-1], mat=mat, steps=steps, round=round, wobble=wobble, seed=seed)
    return move(o, (0, 0, z), (0, 90, 0))


def soft_box(size, r=0.08, at=(0, 0, 0), mat=None, edge=3, mid=4, wobble=0.0, seed=0):
    """Box with rounded edges and an even skin."""
    h = np.array(size, float) / 2
    mid = mid if isinstance(mid, tuple) else (mid,) * 3
    lines = []
    for a, m in zip(h, mid):                                                    # rows closer together where it bends
        bend = r * np.tan(np.linspace(0, np.pi / 4, edge + 1))
        lines.append(np.concatenate([-(a - r) - bend[::-1], np.linspace(-a + r, a - r, m + 1)[1:-1], a - r + bend]))
    bm, seen = bmesh.new(), {}

    def vert(p):
        k = tuple(np.round(p, 5))
        if k not in seen:
            q = np.clip(p, -(h - r), h - r)
            d = p - q
            n = np.linalg.norm(d)
            p = q + d / n * r if n > 1e-9 else p
            seen[k] = bm.verts.new(p)
        return seen[k]
    for ax in range(3):
        u, v = [i for i in range(3) if i != ax]
        for s in (-1, 1):
            for i in range(len(lines[u]) - 1):
                for j in range(len(lines[v]) - 1):
                    f = []
                    for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                        p = np.zeros(3)
                        p[ax], p[u], p[v] = s * h[ax], lines[u][a], lines[v][b]
                        f.append(vert(p))
                    if len(set(f)) == 4:
                        bm.faces.new(f)
    o = finish_mesh(bm, mat)
    if wobble:
        warp(o, wobble, 0.6, seed)
    return move(o, at)


def bent_plate(r, width, z0, z1, thick, mat, turn=0.0, steps=14, round=0.012):
    """A label that follows a round tin. width along the curve; turn 0 is the front."""
    n, half = steps, width / r / 2
    ring = [(-half + 2 * half * k / n) for k in range(n + 1)]
    bm = bmesh.new()
    at = lambda a, q, z: bm.verts.new((q * math.sin(a + math.radians(turn)), -q * math.cos(a + math.radians(turn)), z))
    grid = [[[at(a, q, z) for z in (z0, z1)] for q in (r, r + thick)] for a in ring]
    for a, b in zip(grid, grid[1:]):
        for f in ((a[1][0], b[1][0], b[1][1], a[1][1]), (a[0][0], a[0][1], b[0][1], b[0][0]), (a[0][1], a[1][1], b[1][1], b[0][1]), (a[0][0], b[0][0], b[1][0], a[1][0])):
            bm.faces.new(f)
    for g in (grid[0], grid[-1]):
        bm.faces.new((g[0][0], g[0][1], g[1][1], g[1][0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _apply(bevel(from_bmesh(bm), round, 2, 40), mat, smooth=False)


def dent(o, at, radius, depth, direction):
    """Pushes the surface in around a point."""
    at, d = Vector(at), Vector(direction).normalized()
    for v in o.data.vertices:
        q = (v.co - at).length / radius
        if q < 1:
            v.co += d * depth * (1 - q * q) ** 2
    o.data.update()
    return o


def prune(o, hidden):
    """Drops faces nobody can see, so that they do not eat texture. hidden(centre, normal, corners) -> bool"""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if hidden(f.calc_center_median(), f.normal, [v.co for v in f.verts])], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    return o


def melt(objs, mat, voxel=0.032, smooth=6, faces=3600):
    """Fuses parts into one soft skin."""
    bpy.context.view_layer.update()
    bm = bmesh.new()
    for o in objs:
        bm.from_mesh(o.data)
        bpy.data.objects.remove(o)
    o = from_bmesh(bm, "melted")
    modifier(o, "REMESH", mode="VOXEL", voxel_size=voxel)
    modifier(o, "SMOOTH", factor=0.5, iterations=smooth)
    bake_modifiers(o)
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    if n > faces:
        modifier(o, "DECIMATE", ratio=faces / n)
        bake_modifiers(o)
    return _apply(o, mat)


def upright(outline, depth, at, mat, turn=0, round=0.03, corner=0.0):
    """prism() standing up: the outline is (x, z), the front looks to -y and lies at `at`; turn rotates it round z first."""
    o = prism(outline, depth, (0, depth, 0), mat, round, corner, (90, 0, 0))
    return move(move(o, rot=(0, 0, turn)), at)


# --------------------------------------------------------------------------------------------------------------- candle
@prop("candle")
def candle():
    # A squat night-light in a pressed tin cup.
    w = wax("#cf9f94", rough=0.45, edge="#ecd0c0", edge_amount=0.22)
    tin = metal("#a99f94", 0.42)
    body = lathe([(0, 0.80), (0.10, 0.805), (0.32, 0.845, 0.1), (1.14, 0.85, 0.05), (1.235, 0.80, 0.09), (1.235, 0.30, 0.02), (0, 0.30)], mat=w, steps=72, round=0.05, wobble=0.010, seed=5)
    cup = lathe([(1.20, 0.34), (1.21, 0.52, 0.03), (1.31, 0.535, 0.03), (1.315, 0.455, 0.03), (1.265, 0.44, 0.02), (1.255, 0.13, 0.03), (1.285, 0.10, 0.03), (1.285, 0.0, 0.03), (0, 0)], mat=tin, steps=64, round=0.03, wobble=0.006, seed=2)
    wax_, out = [body], [cup]
    n = 34
    for k in range(n):                                             # embossed dots
        a = 360 * k / n
        big = k % 2 == 0
        r = 0.074 if big else 0.044
        o = lathe([(0, 0.036), (r * 0.62, 0.028, 0.02), (r, -0.004), (r * 0.9, -0.02)], mat=tin, steps=10, round=0.02)
        t = math.radians(a)
        if abs((a - 270 + 180) % 360 - 180) > 27:
            out.append(move(o, (1.255 * math.cos(t), 1.255 * math.sin(t), 0.285), (0, 90, a)))
    # one drip: runs over the shoulder and the rim, and ends in a fat drop
    t = math.radians(322)
    path = [(1.00, 0.70), (1.10, 0.755), (1.175, 0.755), (1.215, 0.69), (1.235, 0.60), (1.275, 0.52), (1.292, 0.42), (1.285, 0.31), (1.280, 0.22), (1.275, 0.165)]
    wax_.append(tube([(r * math.cos(t + s), r * math.sin(t + s), z) for (r, z), s in zip(path, (0, 0, 0, 0, 0.005, 0.015, 0.02, 0.02, 0.02, 0.02))], 0.10, mat=w, sides=20, radii=[1.5, 1.45, 1.25, 1.0, 0.85, 0.80, 0.90, 1.20, 1.05, 0.45], steps=6))
    t = math.radians(341)                                          # and a small one that froze on the way
    wax_.append(tube([(r * math.cos(t), r * math.sin(t), z) for r, z in ((1.05, 0.72), (1.17, 0.76), (1.225, 0.68), (1.235, 0.60), (1.225, 0.55))], 0.085, mat=w, sides=16, radii=[1.3, 1.1, 0.95, 0.95, 0.5], steps=5))
    out.append(prune(melt(wax_, w), lambda c, n, v: n.z < -0.9 and c.z < 0.4 and math.hypot(c.x, c.y) < 1.2))
    soot = recolor(felt("#5b4a48", edge_amount=0.2), lambda g, c: g.mix(c, "#231f28", g.step(g.axes()[2], 0.86, 0.96)))
    out.append(tube([(0, 0, 0.74), (0.005, 0, 0.86), (0.035, -0.01, 0.95), (0.12, -0.03, 0.985)], 0.048, mat=soot, sides=12, radii=[1, 1, 1.02, 0.85]))
    label = around(paper("#e9dcc0"), "things_candle.png", at=0.287, size=0.30, repeat=2 * math.pi * 1.28 / 0.78)
    out.append(bent_plate(1.262, 0.76, 0.14, 0.434, 0.030, label))
    return out


# ------------------------------------------------------------------------------------------------------------- tea tin
@prop("tea_tin", res=1536)
def tea_tin():
    blue, brass = "#4e5b76", metal("#b98f4c", 0.36)
    side = enamel(blue, chips=0.6)
    out = [lathe([(1.0, 0.70), (1.235, 0.70), (1.235, 0.05, 0.03), (0, 0.03)], mat=side, steps=64, round=0.03)]
    band = around(paper("#e6d8b8", rough=0.7), "things_tea_band.png", at=0.375, size=0.50, repeat=2)
    out.append(lathe([(1.22, 0.622), (1.258, 0.622, 0.01), (1.258, 0.128, 0.01), (1.22, 0.128)], mat=band, steps=64, round=0.01))
    out.append(lathe([(1.20, 0.105), (1.29, 0.105, 0.04), (1.29, 0.0, 0.04), (1.1, 0.0)], mat=brass, steps=64, round=0.04))
    lid = lathe([(0, 0.985), (1.10, 0.985, 0.03), (1.13, 1.005, 0.03), (1.23, 1.005, 0.05), (1.285, 0.95, 0.05), (1.285, 0.735, 0.02), (1.20, 0.735)], steps=96, round=0.05,
                mat=enamel(blue, chips=0.7, decal=Decal("things_tea_lid.png", (0, 0), (2.26, 2.26))))
    bm = bmesh.new()                                               # more rings on the flat top, so that it can take a dent
    bm.from_mesh(lid.data)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.8], cuts=7)
    bm.to_mesh(lid.data)
    bm.free()
    lid.data.shade_smooth()
    dent(lid, (0.92, -0.92, 0.96), 0.52, 0.075, (-0.7, 0.7, -0.35))
    dent(lid, (-0.62, 0.55, 0.985), 0.50, 0.035, (0, 0, -1))
    out.append(lid)
    out.append(lathe([(1.20, 0.765), (1.31, 0.765, 0.04), (1.31, 0.675, 0.04), (1.20, 0.675)], mat=brass, steps=64, round=0.04))
    return out


# ---------------------------------------------------------------------------------------------------------- wooden box
@prop("wooden_box")
def wooden_box():
    W, D, H, t, n = 3.13, 2.73, 0.635, 0.27, 5
    light, dark = "#a5754c", "#7c4f37"
    f = H / n
    text = Decal("things_box_text.png", (0, 0.32), (2.40, 0.352), "y", -1)
    front, side, lid_ = wood(light, along="x", scale=0.9, decal=text), wood(dark, along="y", scale=0.9), wood("#85573a", along="x", scale=0.7, decal=Decal("things_box_star.png", (0, 0), (1.9, 1.9)))

    def comb(width, first):
        """Outline of a board whose ends have fingers; the ones with (k + first) even reach right to the corner."""
        right = []
        for k in range(n):
            out_ = (k + first) % 2 == 0
            x, g = (width / 2 if out_ else width / 2 - t), 0.007 * (1 if out_ else -1)
            right += [(x, k * f + (g if k else 0)), (x, (k + 1) * f - (g if k < n - 1 else 0))]
        return right + [(-x, z) for x, z in right[::-1]]
    out = [upright(comb(W, 0), t, (0, -D / 2, 0), front, 0, 0.022), upright(comb(W, 0), t, (0, D / 2, 0), front, 180, 0.022),
           upright(comb(D, 1), t, (W / 2 + 0.006, 0, 0), side, 90, 0.022), upright(comb(D, 1), t, (-W / 2 - 0.006, 0, 0), side, -90, 0.022)]
    for o in out:
        prune(o, lambda c, n, v: abs(c.x) < W / 2 - t + 0.01 and abs(c.y) < D / 2 - t + 0.01)
    out.append(prune(box((W - 0.16, D - 0.16, 0.16), (0, 0, 0.64), wood("#4a3029", along="x"), 0.02), lambda c, n, v: abs(n.z) > 0.9))    # what shows in the seam
    out.append(soft_box((3.22, 2.82, 0.225), 0.085, (0, 0, 0.7875), lid_, edge=5, mid=8, wobble=0.008, seed=3))
    prune(out[-1], lambda c, n, v: n.z < -0.9)
    brass = metal("#b98f4c", 0.36)
    y = -D / 2
    plate = [(-0.27, 0.86), (-0.27, 0.66, 0.08), (-0.17, 0.33, 0.12), (0, 0.27, 0.10), (0.17, 0.33, 0.12), (0.27, 0.66, 0.08), (0.27, 0.86)]
    out.append(upright(fillet(plate, 0.05, 4), 0.075, (0, y - 0.095, 0), brass, 0, 0.022))
    out.append(upright(rect(0.70, 0.24, (0, 0.18)), 0.05, (0, y - 0.035, 0), brass, 0, 0.02, 0.06))
    knob = lathe([(0, 0.10), (0.075, 0.085, 0.04), (0.085, 0.04, 0.03), (0.05, 0.0), (0, 0)], mat=brass, steps=20, round=0.03)
    out.append(move(knob, (0, y - 0.09, 0.45), (90, 0, 0)))
    for x in (-0.20, 0.20):
        out.append(move(lathe([(0, 0.03), (0.035, 0.02, 0.02), (0.045, -0.01)], mat=brass, steps=10, round=0.02), (x, y - 0.094, 0.77), (90, 0, 0)))
    for x in (-0.95, 0.95):                                        # hinges
        out.append(tube([(x - 0.24, D / 2 + 0.035, 0.655), (x + 0.24, D / 2 + 0.035, 0.655)], 0.055, mat=brass, sides=12, smooth_path=False))
        out.append(upright(rect(0.44, 0.30, (0, 0.50)), 0.035, (x, D / 2 + 0.022, 0), brass, 180, 0.015, 0.05))
    return out


# --------------------------------------------------------------------------------------------------------------- block
@prop("block", underside=True)
def block():
    s, q = 1.5, 1.14
    pics = [Decal("things_block_%s.png" % n, (0, c), (q, q), a, d, r) for n, c, a, d, r in
            (("cat", 0.75, "y", -1, 0), ("acorn", 0.75, "x", 1, 0), ("paw", 0.75, "y", 1, 0), ("h", 0.75, "x", -1, 0), ("moon", 0.0, "z", 1, 0), ("star", 0.0, "z", -1, 0))]
    m = wood("#b98c5e", along="x", scale=1.3, rough=0.62, decal=pics, edge="#dfbd8c", edge_amount=0)
    bare = wood("#b98c5e", along="x", scale=1.3, rough=0.62, edge="#dfbd8c", edge_amount=0.6, edge_width=0.14)

    def rubbed(g, c):                                              # paint rubbed through to the wood here and there
        w = g.mul(g.step(g.noise(2.4, 5, 0.7), 0.63, 0.68), g.step(g.cells(0.9), 0.50, 0.70))
        return g.mix(c, "#b98c5e", g.mul(w, 0.75))
    recolor(m, rubbed)
    body = soft_box((s - 0.05,) * 3, 0.13, (0, 0, s / 2), bare, edge=5, mid=6, wobble=0.006, seed=4)
    dent(body, (0.73, -0.73, 1.48), 0.26, 0.07, (-1, 1, -1)), dent(body, (-0.73, -0.72, 0.55), 0.20, 0.05, (1, 1, 0)), dent(body, (-0.73, 0.73, 1.2), 0.2, 0.05, (1, -1, 0))
    out = [prune(body, lambda c, n, v: all(sum(abs(q) < 0.45 for q in (p.x, p.y, p.z - s / 2)) >= 2 for p in v))]
    for rot in ((0, 0, 0), (180, 0, 0), (90, 0, 0), (-90, 0, 0), (0, 90, 0), (0, -90, 0)):       # the pictures are thin tiles
        tile = prism(rect(q, q), 0.06, (0, 0, s / 2 - 0.06), m, 0.018, 0.12)
        out.append(move(move(tile, rot=rot), (0, 0, s / 2)))
    return out


# -------------------------------------------------------------------------------------------------------------- eraser
@prop("eraser")
def eraser():
    pink, blue = "#b98483", "#6f7f95"
    m = wax(pink, rough=0.86, edge_amount=0.35)

    def two(g, c):
        x, y, z = g.axes()
        k = g.step(g.add(x, g.add(g.mul(z, 0.25), g.mul(g.sub(g.noise(3.0, 2, 0.5), 0.5), 0.05))), 0.355, 0.375)
        b = g.ramp(g.noise(1.3, 3, 0.5), [(0.30, "#5f6e84"), (0.52, blue), (0.78, "#8291a6")])
        c = g.mix(c, g.mix(b, "#aab3c0", g.mul(g.edges(0.12), 0.35)), k)
        d = g.node("ShaderNodeVectorMath", {"operation": "DISTANCE"})
        g.put(d.inputs[0], g.pos)
        d.inputs[1].default_value = (-1.0, -0.55, 0.58)
        s = g.step(g.add(d.outputs["Value"], g.mul(g.sub(g.noise(4.0, 5, 0.7), 0.5), 0.55)), 0.62, 0.22)
        return g.mix(c, "#3c3a46", g.mul(s, 0.9))
    recolor(m, two)
    out = [soft_box((2.0, 1.04, 0.555), 0.10, (0, 0, 0.2925), m, edge=3, mid=(16, 9, 4), wobble=0.012, seed=6)]
    dent(out[0], (-1.0, -0.52, 0.57), 0.66, 0.21, (0.75, 0.5, -0.5))        # the corner that does the work
    dent(out[0], (-1.0, 0.52, 0.57), 0.40, 0.05, (0.8, -0.6, -0.5)), dent(out[0], (1.0, 0.52, 0.57), 0.34, 0.04, (-0.8, -0.6, -0.5))
    prune(out[0], lambda c, n, v: all(0.02 < p.x < 0.56 for p in v))
    # the paper sleeve: a strip round the middle, its edge torn towards the used end
    ring = fillet(rect(1.105, 0.60, (0, 0.30)), 0.085, 5, closed=True)
    x0, x1, nx = -0.34, 0.62, 10
    rnd = np.random.default_rng(8).uniform(-1, 1, len(ring) * 4)
    dense = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        k = max(1, round(math.dist(a, b) / 0.07))
        dense += [(a[0] + (b[0] - a[0]) * j / k, a[1] + (b[1] - a[1]) * j / k) for j in range(k)]
    bm, rows = bmesh.new(), []
    for i, (y, z) in enumerate(dense):
        rip = 0.018 * rnd[i % len(rnd)] + 0.26 * math.exp(-((y + 0.50) ** 2 + (z - 0.56) ** 2) / 0.022)
        rows.append([bm.verts.new((x0 + rip + (x1 - x0 - rip) * j / nx, y, z)) for j in range(nx + 1)])
    for a, b in zip(rows, rows[1:] + rows[:1]):
        for j in range(nx):
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = from_bmesh(bm)
    modifier(o, "SOLIDIFY", thickness=0.03, offset=-1)
    bake_modifiers(o)
    sleeve = paper("#e8dcc0", edge_amount=0, decal=Decal("things_oops.png", ((x0 + x1) / 2, 0), (x1 - x0, 1.09)))
    blue_ = lambda g, c: g.mix(c, "#50637f", g.mul(g.sub(1.0, g.step(g.axes(g.node("ShaderNodeNewGeometry").outputs["Normal"])[2], 0.55, 0.75)), g.mul(g.step(g.axes()[2], 0.22, 0.23), g.step(g.axes()[2], 0.39, 0.38))))
    out.append(sharp(_apply(o, recolor(sleeve, blue_)), 50))
    return out


# --------------------------------------------------------------------------------------------------------------- cards
@prop("cards", views=((0, 48), (35, 28), (140, 30), (0, 86)))
def cards():
    back = Decal("things_card_back.png", (0, 0), (2.76, 1.96))
    tint = ("#e9dcc0", "#d3c19f", "#e2d2b0", "#c9b592")
    r, n, h = np.random.default_rng(21), 9, 0.35
    p, out = h / n, []
    for k in range(n):
        top = k == n - 1
        m = paper(tint[k % 4] if not top else "#e6d8b8", rough=0.7, edge_amount=0, dirt=0.75, dirt_width=0.10, decal=back if k >= n - 2 else None)
        ol = fillet(rect(2.76, 1.96), 0.20, 6, closed=True)
        if top:                                                    # somebody tasted the top card
            bite, P = [], [(0.98, -0.98), (1.08, -0.79), (1.21, -0.66), (1.38, -0.53)]
            for (ax, ay), (bx, by) in zip(P, P[1:]):               # three small teeth, each took a round piece
                nx, ny = -(by - ay), bx - ax
                bite += [(ax + (bx - ax) * q + nx * 1.5 * q * (1 - q), ay + (by - ay) * q + ny * 1.5 * q * (1 - q)) for q in np.linspace(0, 1, 7)[:-1]]
            bite.append(P[-1])
            left = lambda q: q[0] < 0 and q[1] < 0
            ol = [q for q in ol if left(q)] + bite + [q for q in ol if not left(q) and not (q[0] > 0 and q[1] < 0)]
        o = prism(ol, p - 0.006, (0, 0, 0), m, 0.010, segments=1)
        bm = bmesh.new()                                           # hollow where other cards cover it
        bm.from_mesh(o.data)
        big = [f for f in bm.faces if f.calc_area() > 2 and (f.normal.z < 0 or k < n - 1)]
        for f in big:
            bmesh.ops.inset_individual(bm, faces=[f], thickness=0.17 if k < n - 2 or f.normal.z < 0 else 0.45)
        bmesh.ops.delete(bm, geom=big, context="FACES")
        bm.to_mesh(o.data)
        bm.free()
        a = 0.0 if top else r.uniform(-1.3, 1.3)
        x, y = (0.0, 0.0) if top else (r.uniform(-0.045, 0.045), r.uniform(-0.045, 0.045))
        if k == n - 2:
            x, y, a = -0.025, 0.015, -0.5
        out.append(move(o, (x, y, k * p), (0, 0, a)))
    return out


# --------------------------------------------------------------------------------------------------------------- spool
@prop("spool")
def spool():
    w = wood("#a87850", along="z", scale=1.4, rough=0.6, edge_amount=0.6)
    body = lathe([(0, 1.05), (0.13, 1.05, 0.02), (0.15, 1.195, 0.03), (0.80, 1.195, 0.055), (0.80, 1.03, 0.055), (0.58, 0.95), (0.58, 0.25), (0.80, 0.17, 0.055), (0.80, 0.0, 0.05), (0, 0)], mat=w, steps=64, round=0.05, wobble=0.006, seed=1)
    y = yarn("#7c4350", strand=4.0)
    out = [body, lathe([(0.55, 0.98), (0.63, 0.98), (0.63, 0.22), (0.55, 0.22)], mat=y, steps=40, round=0.01)]
    r = np.random.default_rng(4)
    turns, per, z0, z1, thick = 6, 25, 0.945, 0.262, 0.078
    path = []
    bumps = r.uniform(-0.022, 0.020, turns + 2)
    for k in range(turns * per + 1):
        t = k / per
        a = math.radians(32) + 2 * math.pi * t
        rad = 0.692 + np.interp(t, range(turns + 2), bumps) + 0.006 * math.sin(3 * a + t)
        path.append((rad * math.cos(a), rad * math.sin(a), z0 + (z1 - z0) * t / turns + 0.012 * math.sin(2 * a + 1.7 * t)))
    path[0], path[1] = [(0.58 * p[0] / math.hypot(*p[:2]), 0.58 * p[1] / math.hypot(*p[:2]), p[2]) if i == 0 else (0.64 * p[0] / math.hypot(*p[:2]), 0.64 * p[1] / math.hypot(*p[:2]), p[2]) for i, p in enumerate(path[:2])]
    out.append(tube(path + [(0.93 * path[-1][0], 0.93 * path[-1][1] + 0.05, path[-1][2]), (0.78 * path[-1][0] + 0.06, 0.78 * path[-1][1] + 0.10, path[-1][2])], thick, mat=y, sides=8, smooth_path=False))
    over = []                                                      # one last turn thrown across the others
    for k in range(27):
        a = math.radians(150 + 9 * k)
        q = k / 26
        d = 0.715 + 0.035 * math.sin(math.pi * q) - 0.12 * max(0, 1 - 6 * q)
        over.append((d * math.cos(a), d * math.sin(a), 0.86 - 0.52 * q))
    a = math.radians(150 + 9 * 26)
    x, yy = over[-1][0], over[-1][1]                               # ... and its loose end, lying on the desk
    ux, uy = -math.sin(a), math.cos(a)
    cx, cy = math.cos(a), math.sin(a)
    P = lambda u, v, z: (x + ux * u + cx * v, yy + uy * u + cy * v, z)
    tail = [P(0.14, 0.06, 0.28), P(0.26, 0.16, 0.15), P(0.36, 0.20, 0.06), P(0.50, 0.12, 0.06), P(0.56, -0.05, 0.06), P(0.68, -0.13, 0.06), P(0.80, -0.04, 0.06)]
    out.append(tube(over[::2] + tail, 0.062, mat=y, sides=8, steps=3, radii=[1.0] * (len(over[::2]) + len(tail) - 1) + [0.8]))
    label = paper("#e9dcbd", edge_amount=0, decal=Decal("things_spool.png", (0, 0), (1.16, 1.16)))
    out.append(lathe([(0.165, 1.18), (0.165, 1.222, 0.01), (0.575, 1.222, 0.012), (0.575, 1.18)], mat=label, steps=48, round=0.01, flat=True))
    return out


# -------------------------------------------------------------------------------------------------------------- pencil
@prop("pencil", res=1536, zoom=1.05, views=((15, 48), (45, 28), (140, 30), (-20, 70)))
def pencil():
    zc, a, n = 0.172, 0.163, 48
    out = []
    tip0, slope = 2.60, 0.235                                      # the sharpened cone: radius = slope * (tip0 - x)

    def hexa(t):
        d = (math.degrees(t) - 30) % 60 - 30                       # flat faces at 90 (top), 30, -30 ...
        return min(a / math.cos(math.radians(d)), a * 1.10)
    ang = [2 * math.pi * k / n for k in range(n)]
    ring = lambda f: [(f(t)[0], f(t)[1] * math.cos(t), zc + f(t)[1] * math.sin(t)) for t in ang]
    shift = lambda t: 0.018 * math.sin(2 * t + 1)                  # sharpened by hand, so not quite straight
    end = lambda t: tip0 - (hexa(t) - 0.006) / slope + shift(t)
    paint = painted("#b8934a", rough=0.42, wear=0.75, along="x", decal=Decal("things_pencil.png", (-0.02, zc + a * 0.49), (2.45, 0.128), "y", -1))

    def bitten(g, c):
        x, y, z = g.axes()
        w = g.mul(g.step(g.noise(5.0, 4, 0.7), 0.58, 0.63), g.step(x, -1.05, -1.35))
        return g.mix(c, "#c9a57a", g.mul(w, 0.85))
    recolor(paint, bitten)
    X = np.concatenate([np.linspace(-1.98, -0.95, 24), np.linspace(-0.7, 1.4, 6)])
    rows = [ring(lambda t, x=x: (x, hexa(t))) for x in X] + [ring(lambda t: (end(t) - 0.012, hexa(t))), ring(lambda t: (end(t), hexa(t) - 0.010)), ring(lambda t: (end(t) + 0.002, hexa(t) - 0.035))]
    body = loft(rows, paint, caps=False)
    for x, t, d in ((-1.66, 62, 0.05), (-1.50, 84, 0.055), (-1.35, 58, 0.045), (-1.70, 118, 0.05), (-1.46, 128, 0.05), (-1.62, -20, 0.05), (-1.40, -30, 0.045), (-1.24, 100, 0.035), (-1.55, 235, 0.05)):
        q = math.radians(180 - t)
        dent(body, (x, hexa(q) * math.cos(q), zc + hexa(q) * math.sin(q)), 0.105, d, (0, -math.cos(q), -math.sin(q)))
    sharp(body, 15)
    out.append(body)
    bare = wood("#c79d6c", along="x", scale=2.0, rough=0.7, edge_amount=0.2)
    cone = lambda x0, x1, m, k=8: loft([ring(lambda t, x=x: (x, slope * (tip0 - x) + 0.0)) for x in np.linspace(x0, x1, k)], m)
    x_g = tip0 - 0.075 / slope
    rows = [ring(lambda t, q=q: ((end(t) - 0.02) * (1 - q) + x_g * q, (hexa(t) - 0.010) * (1 - q) + 0.075 * q)) for q in np.linspace(0, 1, 8)]
    out.append(loft(rows, bare))
    lead = wax("#45434f", rough=0.42, edge="#8d8b9a", edge_amount=0.5)
    out.append(around_x([(x_g - 0.05, 0), (x_g - 0.05, 0.079), (x_g + 0.01, 0.079), (2.50, 0.045), (2.555, 0.030), (2.565, 0)], zc, lead, 24, round=0.02))
    f = 0.182
    brass = metal("#b08b4e", 0.38)
    out.append(around_x([(-2.34, 0), (-2.34, f), (-2.29, f + 0.006), (-2.265, f - 0.016), (-2.225, f - 0.016), (-2.20, f + 0.006), (-2.16, f + 0.006), (-2.135, f - 0.016), (-2.095, f - 0.016), (-2.07, f + 0.006), (-1.95, f + 0.004), (-1.93, f - 0.008), (-1.93, 0)], zc, brass, 40, round=0.012))
    rub = recolor(wax("#b27d7c", rough=0.88), lambda g, c: g.mix(c, "#4a4450", g.mul(g.step(g.add(g.axes()[0], g.mul(g.noise(5.0, 4, 0.6), 0.25)), -2.40, -2.52), 0.6)))
    out.append(dent(around_x([(-2.62, 0), (-2.62, 0.10, 0.05), (-2.56, 0.162, 0.07), (-2.30, 0.166), (-2.30, 0)], zc, rub, 32, 0.004, 3, round=0.05), (-2.62, -0.05, 0.36), 0.16, 0.05, (0.8, 0.2, -1)))
    return out


# ------------------------------------------------------------------------------------------------------------- crayons
def crayon_(color, label, paper_, used, mended, seed):
    zc, n = 0.30, 44
    w = wax(color, rough=0.5, edge_amount=0.55)
    s = lambda x, r: (x, r)
    tip = [(1.52, 0.268, 0.03), (1.60, 0.262, 0.03), (1.70, 0.225, 0.04), (2.34, 0.165, 0.05), (used, 0.125, 0.05), (used + 0.02, 0)]
    o = lathe([(p[1], p[0]) + tuple(p[2:]) for p in ([(-2.54, 0), (-2.54, 0.20, 0.06), (-2.46, 0.262, 0.07)] + tip)][::-1], mat=w, steps=n, round=0.05, wobble=0.006, seed=seed)
    o = move(o, (0, 0, zc), (0, 90, 0))
    dent(o, (used + 0.03, -0.10, zc + 0.13), 0.20, 0.10, (-1, 0.2, -0.5))    # used on one side
    out = [o]
    pap = around(paper(paper_, rough=0.8), label, "x", -0.42, 3.72, 2, 47, zc)
    r = np.random.default_rng(seed)
    ph = r.uniform(0, 6.28, 5)
    x0, R = -2.28, 0.292
    rows = []
    for x in np.linspace(0, 1, 14):
        ring = []
        for k in range(n * 2):
            t = 2 * math.pi * k / (n * 2)
            x1 = 1.36 + 0.035 * math.sin(3 * t + ph[0]) + 0.025 * math.sin(7 * t + ph[1]) + 0.016 * math.sin(15 * t + ph[2]) - 0.30 * math.exp(-((t - 2.1) / 0.28) ** 2)
            rad = R + 0.004 * math.sin(2 * t + 5 * x + ph[3])
            ring.append((x0 + (x1 - x0) * x, rad * math.cos(t), zc + rad * math.sin(t)))
        rows.append(ring)
    bm = bmesh.new()
    V = [[bm.verts.new(p) for p in ring] for ring in rows]
    for a, b in zip(V, V[1:]):
        for k in range(n * 2):
            bm.faces.new((a[k], a[(k + 1) % (n * 2)], b[(k + 1) % (n * 2)], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    p = from_bmesh(bm)
    modifier(p, "SOLIDIFY", thickness=0.024, offset=1)
    bake_modifiers(p)
    out.append(sharp(_apply(p, pap), 50))
    if mended:                                                     # broken once, and mended with a strip of tape
        tape = paper("#d8c69c", rough=0.75, edge_amount=0.1)

        def stripes(g, c):
            x, y, z = g.axes()
            v = g.math("SINE", g.mul(g.add(x, g.mul(g.math("ARCTAN2", g.sub(z, zc), y), 6 / 62.832)), 62.832))
            return g.mix(c, "#7f8f74", g.step(v, 0.1, 0.4))
        recolor(tape, stripes)
        rr = 0.327
        out.append(around_x([(0.96, 0.29), (0.965, rr), (1.24, rr), (1.245, 0.29)], zc, tape, 44, 0.003, 2, round=0.008))
        flap = [(0, rr - 0.012), (0.10, rr + 0.012), (0.20, rr + 0.055)]
        rows = []
        for q, rad in flap:
            t = math.radians(118) + q / rr
            rows.append([(x, -(rad + e) * math.cos(t), zc + (rad + e) * math.sin(t)) for x, e in ((0.975, 0), (1.235, 0), (1.235, 0.022), (0.975, 0.022))])
        out.append(sharp(loft(rows, tape), 40))
    return out


CRAYON = dict(res=1536, zoom=1.05, views=((15, 48), (45, 28), (140, 30), (-20, 70)))


@prop("crayon", **CRAYON)
def crayon():
    return crayon_("#a75f4b", "things_crayon.png", "#c08a6e", 2.50, False, 3)


@prop("crayon_b", **CRAYON)
def crayon_b():
    return crayon_("#6e4a70", "things_crayon_b.png", "#92738f", 2.40, True, 9)


# ---------------------------------------------------------------------------------------------------------- ruler ramp
@prop("ruler_ramp", res=1536, ground=True, underside=True, views=((0, 48), (35, 28), (215, 24), (0, 86)))
def ruler_ramp():
    L, W, T = 4.6, 2.2, 0.25
    m = wood("#967049", along="x", scale=0.7, rough=0.58, decal=Decal("things_ruler.png", (0, 0), (L, W)), edge="#d4ae7c", edge_amount=0.7, edge_width=0.12)

    def worn(g, c):                                                # paint and varnish rolled off where the balls get on
        x, y, z = g.axes()
        k = g.step(g.add(x, g.mul(g.sub(g.noise(1.8, 5, 0.65, vec=g.scaled((0.5, 1.6, 1))), 0.5), 1.9)), 1.45, 2.15)
        bare = g.ramp(g.noise(2.2, 4, 0.6, vec=g.scaled((0.3, 4, 1))), [(0.3, "#a17c57"), (0.7, "#c09a70")])
        return g.mix(c, bare, g.mul(k, 0.85))
    recolor(m, worn)
    o = soft_box((L, W, T), 0.07, (0, 0, 0), m, edge=3, mid=(20, 12, 1), wobble=0.006, seed=2)
    for y, d in ((-0.62, 0.015), (0.42, 0.02), (1.1, 0.03), (-1.1, 0.03)):    # knocks along the lower edge
        dent(o, (2.30, y, 0.125), 0.24, d, (-1, -0.5 * np.sign(y) if abs(y) > 1 else 0, -0.5))
    out, brass, hole = [o], metal("#a8834a", 0.45), flat("#241d2a", 0.9)
    for s in (0, 180):                                             # an eyelet to hang it up, seen from both sides
        out.append(move(lathe([(0.105, 0.11), (0.112, 0.148, 0.015), (0.175, 0.148, 0.02), (0.19, 0.11)], mat=brass, steps=32, round=0.015), (-2.02, 0, 0), (s, 0, 0)))
        out.append(move(lathe([(0, 0.133), (0.12, 0.133), (0.12, 0.10)], mat=hole, steps=24, round=0), (-2.02, 0, 0), (s, 0, 0)))
    return out
