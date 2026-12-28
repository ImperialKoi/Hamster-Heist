"""The surfaces the hamsters play on, one per map. The playing surface is z = 0; it stays calm, fairly dark and cool.

With ground=True everything that looks up gets its texture straight from above. Where two such faces lie on top of each other
the part made LATER wins, so build from the bottom up."""
from mats import *
from shapes import *
from mats import _hex

import sys
import bmesh.types
from bpy_extras.bmesh_utils import bmesh_linked_uv_islands


# --------------------------------------------------------------------------------------------------------------- unwrapping
def unwrap_board(o, share):
    """Like unwrap_ground in make_props.py, but the steep faces (lettered rims, shelf paper, cork sides) keep their
    proportions: that one squeezes them to a sixth of their height, which blurs everything drawn on a side.
    share: part of the texture that belongs to the top. Sides that face away from the player get half the detail."""
    main, me = sys.modules["__main__"], o.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")
    n = np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get("normal", n)
    steep = n.reshape(-1, 3)[:, 2] <= 0.35
    main.only(o)
    me.polygons.foreach_set("select", steep)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    lo, hi = np.min([v.co[:] for v in bm.verts], 0), np.max([v.co[:] for v in bm.verts], 0)
    side = [f for f in bm.faces if f.normal.z <= 0.35]
    for f in bm.faces:
        if f.normal.z > 0.35:
            for l in f.loops:
                q = [(l.vert.co[k] - lo[k]) / (hi[k] - lo[k]) for k in (0, 1)]
                l[uv].uv = (0.004 + q[0] * 0.992, 0.004 + q[1] * (share - 0.008))
    parts = []                                                    # (width, height, loops, coordinates) in units
    chosen = set(side)
    for isl in bmesh_linked_uv_islands(bm, uv):
        isl = [f for f in isl if f in chosen]
        if not isl:
            continue
        loops = [l for f in isl for l in f.loops]
        P = np.array([l[uv].uv[:] for l in loops])
        flat_area = 0.0
        for f in isl:
            q = np.array([l[uv].uv[:] for l in f.loops])
            flat_area += abs(np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])) / 2
        area = sum(f.calc_area() for f in isl)
        if area < 1e-7:                                           # slivers without a surface
            for l in loops:
                l[uv].uv = (0.5, share + 0.002)
            continue
        P = P * math.sqrt(area / max(flat_area, 1e-12))
        best = None
        for a in np.radians(np.arange(0, 180, 3)):
            q = P @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
            w, h = np.ptp(q, axis=0)
            if w >= h - 1e-9 and (best is None or w * h < best[0] - 1e-9):
                best = (w * h, q)
        q = best[1] if best else P
        ny = sum(f.normal.y * f.calc_area() for f in isl) / area
        nz = sum(f.normal.z * f.calc_area() for f in isl) / area
        q = (q - q.min(0)) * (0.5 if ny > 0.6 or nz < -0.7 else 1.5 if ny < -0.8 else 1.0)
        parts.append((*np.ptp(q, axis=0), loops, q))
    parts.sort(key=lambda p: -p[1])
    room, gap = 1 - share - 0.008, 0.0025

    def shelves(s):
        """Rows of islands at s texture widths per unit -> places, or None when they do not fit."""
        x, y, row, out = 0.004, share + 0.006, 0.0, []
        for w, h, _, _ in parts:
            if x + w * s > 0.996:
                x, y, row = 0.004, y + row + gap, 0.0
            if x + w * s > 0.9965 or y + h * s > share + room:
                return None
            out.append((x, y))
            x, row = x + w * s + gap, max(row, h * s)
        return out
    a, b = 1e-5, 2.0
    for _ in range(40):
        m = (a + b) / 2
        a, b = (m, b) if shelves(m) else (a, m)
    for (x, y), (_, _, loops, q) in zip(shelves(a), parts):
        for l, c in zip(loops, q):
            l[uv].uv = (x + c[0] * a, y + c[1] * a)
    bm.to_mesh(me)
    bm.free()
    print(f"BOARD {o.name}: sides {a * 2048:.0f} pixels per unit, {len(parts)} islands", flush=True)


SHARE = dict(cutting_board=0.70, coaster=0.80, coaster_star=0.80, coaster_leaf=0.80, ruler_plank=0.66, tray=0.76, shelf_board=0.70, game_board=0.66, sill=0.62, tin_lid=0.77)


def install():
    """Only the models of this file use unwrap_board; everything else keeps the shared one."""
    main = sys.modules["__main__"]
    shared = getattr(main, "unwrap_ground", None)
    if shared and not hasattr(shared, "boards"):
        def unwrap_ground(o, *a, **k):
            return unwrap_board(o, SHARE[o.name]) if o.name in SHARE else shared(o, *a, **k)
        unwrap_ground.boards = True
        main.unwrap_ground = unwrap_ground


install()
VIEWS = ((0, 48), (30, 22), (0, 89), (8, 12))


# ------------------------------------------------------------------------------------------------------------------ shapes
def rr(w, h, r, seg=6):
    """Rounded rectangle, counter-clockwise, always 4 (seg + 1) points, so that several of them can be joined to a skin."""
    r = max(r, 0.004)
    return [(sx * (w / 2 - r) + r * math.cos(math.radians(a0 + 90 * k / seg)), sy * (h / 2 - r) + r * math.sin(math.radians(a0 + 90 * k / seg)))
            for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for k in range(seg + 1)]


def loft(rings, mat, cap=True, at=(0, 0, 0), sharpness=50):
    """Skin over [(outline, z), ...] from the top (or inside) to the outside and down. cap closes the first ring."""
    bm = bmesh.new()
    R = [[bm.verts.new((x, y, z)) for x, y in o] for o, z in rings]
    n = len(R[0])
    if cap:
        bm.faces.new(R[0])
    for a, b in zip(R, R[1:]):
        for k in range(n):
            bm.faces.new((a[k], b[k], b[(k + 1) % n], a[(k + 1) % n]))
    o = from_bmesh(bm, "loft")
    _apply_(o, mat, at)
    modifier(o, "WEIGHTED_NORMAL", weight=100, keep_sharp=True)
    return bake_modifiers(o)


def _apply_(o, mat, at=(0, 0, 0)):
    o.data.materials.clear()
    for m in mat if isinstance(mat, (list, tuple)) else [mat]:
        o.data.materials.append(m)
    o.data.transform(Matrix.Translation(at))
    o.data.shade_smooth()
    return o


def slab(w, h, r, profile, mat, round=0.05, at=(0, 0, 0), cap=True, seg=6, steps=4):
    """Rounded plate. profile: [(inset from the outline, z), ...] from the top outwards and down."""
    return loft([(rr(w - 2 * i, h - 2 * i, r - i, seg), z) for i, z in fillet(profile, round, steps)], mat, cap, at)


def rim(w, h, r, t, z0, z1, mat_x, mat_y, round=0.17):
    """Raised frame, outer size w x h, t wide. Mitred: the grain runs along each side."""
    o = slab(w, h, r, [(t, -0.10), (t, z1), (0, z1), (0, z0, 0.06), (0.12, z0)], [mat_x, mat_y], round, cap=False, steps=5)
    for p in o.data.polygons:
        x, y = abs(p.center.x) - w / 2, abs(p.center.y) - h / 2
        p.material_index = 0 if y > x else 1
    return o


def thread(points, mat, radius=0.03, sides=5):
    """A stitch: a cheap round bar along a few points."""
    bm, P, rings = bmesh.new(), [Vector(p) for p in points], []
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        u = t.cross(Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))).normalized()
        w = u.cross(t)
        q = radius * (0.7 if i in (0, len(P) - 1) else 1)
        rings.append([bm.verts.new(p + u * q * math.cos(2 * math.pi * k / sides) + w * q * math.sin(2 * math.pi * k / sides)) for k in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _apply_(from_bmesh(bm, "thread"), mat)


def catmull(pts, n=8, closed=True):
    P, out, m = np.array(pts, float), [], len(pts)
    for i in range(m if closed else m - 1):
        a, b, c, d = (P[(i + k) % m] if closed else P[min(max(i + k, 0), m - 1)] for k in (-1, 0, 1, 2))
        for t in np.arange(n) / n:
            out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out if closed else out + [tuple(P[-1])]


def walk(path, pitch, closed=True):
    """Evenly spaced (x, y, nx, ny) along a counter-clockwise outline; n points outwards."""
    P = np.array(list(path) + ([path[0]] if closed else []), float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    n = max(3, int(round(s[-1] / pitch)))
    at = lambda d: np.array([np.interp(d % s[-1], s, P[:, 0]), np.interp(d % s[-1], s, P[:, 1])])
    out = []
    for k in range(n):
        d = s[-1] * (k + 0.5) / n
        t = at(d + 0.05) - at(d - 0.05)
        t /= np.linalg.norm(t) + 1e-9
        out.append((*at(d), t[1], -t[0]))
    return out


# --------------------------------------------------------------------------------------------------------------- materials
class G(Graph):
    def ink(self, color, name, center, size, amount=1.0, axis="z", side=1):
        """Lays a drawing over a colour at some strength -> (colour, mask)."""
        c, a = self.decal(Decal(name + ".png", center, size, axis, side))
        return self.mix(color, c, self.mul(a, amount)), a

    def hash(self, i, seed=0.0):
        """A random number 0..1 for a whole number."""
        return self.math("FRACT", self.mul(self.math("SINE", self.add(self.mul(i, 12.9898), 3.1 + seed * 7.7)), 437.585))

    def sum(self, *a):
        r = a[0]
        for b in a[1:]:
            r = self.add(r, b)
        return r

    def grain(self, vec, along="x", rings=1.0):
        """-> (0..1 for a colour ramp, fibre for the relief)"""
        k = {"x": (0.10, 1, 1), "y": (1, 0.10, 1)}[along]
        p = self.scaled(k, vec=vec)
        x, y, z = self.axes(p)
        across = self.add(y if along == "x" else x, self.mul(z, 0.7))
        band = self.linear(self.math("SINE", self.add(self.mul(across, 5.2 * rings), self.mul(self.noise(0.55, 2, 0.5, vec=p), 21.0))), -1, 1)
        fibre = self.noise(9.0, 4, 0.6, vec=p)
        return self.sum(self.mul(band, 0.30), self.mul(fibre, 0.36), self.mul(self.noise(2.2, 3, 0.55, vec=p), 0.46)), fibre

    def planks(self, width, length=None, offset=0.0):
        """Planks along x -> (random tone per plank, distance to the nearest joint, position with its own grain per plank)"""
        x, y, z = self.axes()
        v = self.math("DIVIDE", self.add(y, offset), width)
        i = self.math("FLOOR", v)
        f = self.sub(v, i)
        joint = self.mul(self.min(f, self.sub(1.0, f)), width)
        if length:
            u = self.math("DIVIDE", self.add(x, self.mul(self.hash(i, 2.0), length)), length)
            j = self.math("FLOOR", u)
            f = self.sub(u, j)
            joint = self.min(joint, self.mul(self.min(f, self.sub(1.0, f)), length))
            i = self.add(self.mul(i, 17.0), j)
        t = self.hash(i)
        return t, joint, self.vec(self.add(x, self.mul(t, 60.0)), y, self.add(z, self.mul(self.hash(i, 5.0), 40.0)))


def tinted(color, light=1.5, name="flat", rough=0.85):
    """Plain, with a little shade in the corners: for threads."""
    return flat(color, rough, name)


def enamelled(color, inside, art=None, under="#d8ccb4", rough=0.36, chips=1.0, name="enamel"):
    """Enamel on tin. inside(g) -> distance to the rim: chips sit there, with a pale halo and dark metal in the middle.
    art(g, colour) -> colour paints on it."""
    g = G(name)
    blot, brush = g.noise(0.35, 3, 0.5), g.noise(1.6, 3, 0.5)
    c = g.ramp(g.add(g.mul(blot, 0.6), g.mul(brush, 0.4)), [(0.32, _hex(color, 0.93)), (0.52, color), (0.74, _hex(color, 1.05))])
    if art:
        c = art(g, c)
    d = inside(g)
    n = g.add(g.noise(1.9, 3, 0.55), g.mul(g.noise(9.0, 2, 0.5), 0.10))
    n = g.sub(n, g.linear(d, 0.0, 0.9, 0.0, 0.30))
    t = 0.685 - 0.05 * chips
    halo, bare = g.step(n, t, t + 0.006), g.step(n, t + 0.022, t + 0.030)
    c = g.mix(g.mix(c, under, g.mul(halo, 0.42)), "#3b3038", bare)
    h = g.add(g.mul(halo, -0.02), g.mul(g.noise(1.1, 2, 0.4), 0.012))
    return g.finish(c, g.linear(halo, 0, 1, rough, 0.75), h, 1.0, edge_amount=0.30, dirt=0.4, Specular_IOR_Level=0.5)


# ---------------------------------------------------------------------------------------------------------- cutting board
def board_wood():
    g = G("board")
    t, joint, p = g.planks(1.75, 7.4, 0.875)
    f, fibre = g.grain(p)
    f = g.add(f, g.linear(t, 0, 1, -0.085, 0.085))
    c = g.ramp(f, [(0.28, "#40384a"), (0.54, "#554a5a"), (0.82, "#665a68")])
    line = g.step(joint, 0.045, 0.012)
    c = g.mix(c, "#2f2630", g.mul(line, 0.75))
    c, knife = g.ink(c, "boards_knife", (0, 0), (16.4, 10.4), 0.20)
    c, burnt = g.ink(c, "boards_acorn", (0, 0), (5.2, 5.2), 0.55)
    c = g.mix(c, "#2f2630", g.mul(g.step(g.noise(2.2, 3, 0.6), 0.62, 0.75), 0.18))
    h = g.sum(g.mul(line, -0.03), g.mul(knife, -0.012), g.mul(burnt, -0.022), g.mul(fibre, 0.008))
    return g.finish(c, g.linear(fibre, 0.2, 0.8, 0.66, 0.54), h, 1.0, edge="#75686f", edge_amount=0.4, dirt=0.45, dirt_width=0.4)


@prop("cutting_board", res=2048, ground=True, views=VIEWS)
def cutting_board():
    dark = board_wood()
    maple = dict(dark="#73523d", light="#a48060", rough=0.5, scale=0.9, edge_width=0.16, dirt=0.4, dirt_width=0.3)
    mx, my = wood("#8f6b4c", along="x", name="maple", **maple), wood("#8f6b4c", along="y", name="maple_y", **maple)
    out = [slab(17.3, 11.3, 0.4, [(0, -0.3), (0, -0.8, 0.12), (0.2, -0.8)], dark, cap=False)]
    grip = prism([(0, -1.9, 0.02), (0.5, -1.45, 0.5), (1.9, -1.25, 0.75), (1.9, 1.25, 0.75), (0.5, 1.45, 0.5), (0, 1.9, 0.02)], 0.52, (0, 0, 0), None, 0, corner=0.4)
    cut(grip, prism(circle(0.42, 28, (1.15, 0)), 2, (0, 0, -1), None, 0))
    bevel(grip, 0.10, 3, 40)
    out.append(_apply_(grip, dark, (8.55, 0, -0.70)))
    out.append(slab(16.6, 10.6, 0.05, [(0, 0), (0, -0.06)], dark, 0))
    out.append(rim(17.6, 11.6, 0.75, 0.6, -0.42, 0.9, mx, my))
    cord = felt("#8a5648", edge_amount=0.4)                       # a cord to hang it up
    ring = [(9.70, 0.02, -0.02), (9.95, 0.10, 0.05), (10.4, 0.34, 0.02), (11.0, 0.42, -0.35), (11.35, 0.05, -0.62), (11.0, -0.36, -0.42), (10.4, -0.30, -0.02), (9.95, -0.10, 0.06), (9.68, -0.04, -0.30), (9.70, 0.0, -0.45)]
    return out + [tube(ring, 0.085, mat=cord, sides=12, closed=True, steps=4)]


# ---------------------------------------------------------------------------------------------------------------- coasters
def coaster_base(ground, seam, seed):
    c = cork("#a9784c", edge_amount=0.4, dirt=0.4)
    f = felt(ground, dirt=0.35, dirt_width=0.16, edge_amount=0.18)
    out = [lathe([(2.36, -0.13), (2.50, -0.13, 0.05), (2.50, -0.40, 0.07), (2.3, -0.40)], mat=c, steps=60, wobble=0.012, seed=seed),
           lathe([(0, 0), (2.46, 0, 0.075), (2.46, -0.16, 0.05), (2.3, -0.16)], mat=f, steps=60, round=0.06)]
    y = tinted(seam)
    n = 36
    for k in range(n):                                            # blanket stitch: over the edge, and a thread along it
        a = 2 * math.pi * (k + 0.5) / n
        u, r = np.array([math.cos(a), math.sin(a)]), np.random.default_rng(seed * 100 + k).uniform(-0.03, 0.03)
        out.append(thread([(*(u * (2.06 + r)), -0.025), (*(u * (2.12 + r)), 0.020), (*(u * 2.38), 0.018), (*(u * 2.475), -0.04), (*(u * 2.485), -0.15)], y, 0.034))
    ring = [(2.475 * math.cos(2 * math.pi * k / 60), 2.475 * math.sin(2 * math.pi * k / 60), -0.055 + 0.012 * math.sin(k * math.pi)) for k in range(61)]
    return out + [thread(ring, y, 0.036)]


def applique(outline, color, seam, bump=0.045):
    f = felt(color, dirt=0.3, dirt_width=0.12, edge_amount=0.25)
    out = [prism(outline, bump + 0.03, (0, 0, -0.03), f, 0.03, segments=2)]
    y = tinted(seam)
    for x, z, nx, ny in walk(outline, 0.31):
        out.append(thread([(x - 0.15 * nx, z - 0.15 * ny, bump - 0.015), (x - 0.10 * nx, z - 0.10 * ny, bump + 0.014), (x + 0.0 * nx, z + 0.0 * ny, bump + 0.012), (x + 0.06 * nx, z + 0.06 * ny, -0.01)], y, 0.024))
    return out


def row(points, color, z, radius=0.026, length=0.13, gap=0.09):
    """Running stitch along a line on the applique."""
    P = np.array(points, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    n = max(1, round(s[-1] / (length + gap)))
    at = lambda d: (float(np.interp(d, s, P[:, 0])), float(np.interp(d, s, P[:, 1])))
    y, k, g = tinted(color), s[-1] / n, gap / (length + gap) / 2
    return [thread([(*at(k * (i + g)), z - 0.02), (*at(k * (i + 0.3)), z + 0.010), (*at(k * (i + 0.7)), z + 0.010), (*at(k * (i + 1 - g)), z - 0.02)], y, radius) for i in range(n)]


def tag(angle, color, seam, name="tag"):
    """A folded cloth loop sewn into the rim."""
    m = felt(color, edge_amount=0.4)
    o = prism([(-0.26, 0), (0.26, 0), (0.24, 0.46), (-0.27, 0.43)], 0.09, (0, 0, 0), m, 0.035, corner=0.06)
    s = [thread([(x0, 0.32, 0.080), (x0 + 0.05, 0.32, 0.105), (x0 + 0.11, 0.32, 0.080)], tinted(seam), 0.02) for x0 in (-0.18, -0.02)]
    a = math.radians(angle)
    return [move(q, (2.38 * math.cos(a), 2.38 * math.sin(a), -0.20), (-9, 0, angle - 90)) for q in [o] + s]


@prop("coaster", res=2048, ground=True)
def coaster():
    out = coaster_base("#594863", "#83728c", 1)
    a, b = np.linspace(math.radians(62), math.radians(298), 28), np.linspace(math.radians(285), math.radians(75), 24)
    moon = [(1.62 * math.cos(t), 1.62 * math.sin(t)) for t in a] + [(0.62 + 1.42 * math.cos(t), 1.40 * math.sin(t)) for t in b if math.hypot(0.62 + 1.42 * math.cos(t), 1.40 * math.sin(t)) < 1.60]
    moon = [(x + 0.32, y) for x, y in fillet(moon, 0.10, 3, closed=True)]
    out += applique(moon, "#685674", "#8a7a93")
    out += row(catmull([(-1.10, 0.36), (-0.98, 0.22), (-0.82, 0.22), (-0.70, 0.34)], 6, False), "#4a3a54", 0.045, 0.030, 0.10, 0.045)     # asleep
    out += row(catmull([(-0.92, -0.42), (-0.78, -0.54), (-0.62, -0.50)], 6, False), "#4a3a54", 0.045, 0.030, 0.10, 0.045)
    for k, (s, x, y) in enumerate(((0.24, 0.62, 0.50), (0.18, 1.12, 0.02), (0.13, 0.62, -0.28))):       # z z z
        out += row([(x - s, y + s), (x + s, y + s), (x - s, y - s), (x + s, y - s)], "#7b6a85", 0.0, 0.024, 0.14, 0.05)
    return out + tag(-68, "#8a5a6e", "#c0a9b2")


@prop("coaster_star", res=2048, ground=True)
def coaster_star():
    out = coaster_base("#3f5563", "#6c838d", 2)
    s = fillet([(x, y, 0.42 if k % 2 == 0 else 0.25) for k, (x, y) in enumerate(star(5, 1.86, 0.98, (0, -0.10), 94))], 0.3, 5, closed=True)
    out += applique(s, "#4a6371", "#748b96")
    inner = [(x * 0.70, y * 0.70 - 0.03) for x, y in s]
    out += row(inner + [inner[0]], "#70888f", 0.045)
    # a darned hole: somebody was hungry
    for k in range(4):
        d = -0.21 + 0.14 * k
        out.append(thread([(0.10 + d, -0.28, 0.03), (0.10 + d + 0.01, -0.05, 0.062), (0.10 + d, 0.20, 0.03)], tinted("#8a6b78"), 0.028))
    for k in range(3):
        d = -0.17 + 0.14 * k
        out.append(thread([(-0.17, d - 0.03, 0.045), (0.10, d - 0.03, 0.076), (0.37, d - 0.03, 0.045)], tinted("#9b7a86"), 0.028))
    return out + tag(-112, "#6d7f58", "#b5bd9c")


@prop("coaster_leaf", res=2048, ground=True)
def coaster_leaf():
    out = coaster_base("#465245", "#74816d", 3)
    leaf = catmull([(0, -1.25), (0.52, -1.12), (1.02, -0.68), (1.20, -0.08), (1.06, 0.52), (0.66, 1.10), (0.22, 1.52), (0, 1.84), (-0.22, 1.52), (-0.66, 1.10), (-1.06, 0.52), (-1.20, -0.08), (-1.02, -0.68), (-0.52, -1.12)], 8)
    bites = ((1.22, 0.36, 0.25), (1.02, 0.74, 0.23))               # nibbled
    q = []
    for x, y in leaf:
        for bx, by, br in bites:
            d = math.hypot(x - bx, y - by)
            if d < br:
                x, y = None, None
                break
        q.append((x, y))
    # replace the bitten stretch by arcs
    out_line, done = [], False
    for i, p in enumerate(q):
        if p[0] is not None:
            out_line.append(p)
        elif not done:
            done = True
            for bx, by, br in bites:
                out_line += [(bx + br * math.cos(math.radians(a)), by + br * math.sin(math.radians(a))) for a in ((265, 235, 205, 175, 150) if by < 0.5 else (235, 205, 175, 145, 115))]
    turn = math.radians(-32)
    R = lambda pts: [(x * math.cos(turn) - (y - 0.15) * math.sin(turn), x * math.sin(turn) + (y - 0.15) * math.cos(turn)) for x, y in pts]
    out += applique(R(out_line), "#54614f", "#7a8770")
    vein = "#76836a"
    out += row(R([(0.0, -1.10), (0.03, 0.2), (0, 1.45)]), vein, 0.045, 0.032)
    for y, l in ((-0.72, 0.62), (-0.18, 0.78), (0.38, 0.60), (0.86, 0.34)):
        for s in (-1, 1):
            out += row(R([(0.08 * s, y), (s * l * 0.6, y + 0.24), (s * l, y + 0.50)]), vein, 0.045, 0.024)
    out.append(thread([(*p, z) for p, z in zip(R([(0, -1.20), (0.02, -1.45), (0.12, -1.78)]), (0.03, 0.015, 0.0))], tinted("#6f7c62"), 0.055, 8))
    return out + tag(-60, "#8a6a4c", "#cbb594")


# ------------------------------------------------------------------------------------------------------------------ ruler
@prop("ruler_plank", res=2048, ground=True)
def ruler_plank():
    g = G("ruler")
    f, fibre = g.grain(g.scaled(1.0, (3, 0, 0)), rings=1.6)
    c = g.ramp(f, [(0.26, "#4b3b3b"), (0.52, "#635049"), (0.82, "#766158")])
    c, ink = g.ink(c, "boards_ruler", (0, 0), (5.2, 1.4), 0.40)
    x, y, z = g.axes()
    end = g.sub(2.6, g.math("ABSOLUTE", x))
    worn = g.step(g.add(end, g.mul(g.noise(3.0, 4, 0.6), 0.5)), 0.42, 0.16)
    c = g.mix(c, "#8b7262", g.mul(worn, 0.5))
    w = g.finish(c, g.linear(fibre, 0.2, 0.8, 0.62, 0.5), g.add(g.mul(fibre, 0.008), g.mul(ink, -0.010)), 1.0, edge="#94796a", edge_amount=0.55, dirt=0.4)
    o = prism(rect(5.2, 1.4), 0.2, (0, 0, -0.2), None, 0, corner=0.10)
    cut(o, prism(circle(0.17, 24, (2.22, 0.30)), 1, (0, 0, -0.5), None, 0))
    for bx, by, br in ((-1.42, 0.83, 0.20), (-1.12, 0.84, 0.21), (-0.83, 0.82, 0.17)):    # somebody nibbled twice
        cut(o, prism(circle(br, 20, (bx, by)), 1, (0, 0, -0.5), None, 0))
    cut(o, box((9, 0.12, 0.2), (0, -0.665, 0.057), None, 0))
    bevel(o, 0.035, 3, 40)
    out = [_apply_(o, w)]
    brass = metal("#a8834a", rough=0.42)
    out.append(box((5.14, 0.10, 0.10), (0, -0.645, -0.075), brass, 0.03))
    e = lathe([(0.17, -0.02), (0.165, 0.018, 0.012), (0.235, 0.014, 0.012), (0.245, -0.01)], (2.22, 0.30, 0), brass, 28, 0.01)
    return out + [e]


# ------------------------------------------------------------------------------------------------------------------- tray
@prop("tray", res=2048, ground=True, views=VIEWS)
def tray():
    def inside(g):
        x, y, z = g.axes()
        return g.min(g.sub(11.0, g.math("ABSOLUTE", x)), g.sub(7.0, g.math("ABSOLUTE", y)))

    def art(g, c):
        c, _ = g.ink(c, "boards_tray", (0, 0), (22, 14), 0.17)
        return g.ink(c, "boards_tray_line", (0, 0), (22, 14), 0.52)[0]
    m = enamelled("#33565c", inside, art, chips=1.0)
    handle = metal("#8f7047", rough=0.46)
    out = []
    for s in (-1, 1):
        out.append(tube([(s * 10.7, -2.1, -0.42), (s * 11.2, -2.05, -0.36), (s * 11.72, -1.55, -0.30), (s * 11.82, 0, -0.28), (s * 11.72, 1.55, -0.30), (s * 11.2, 2.05, -0.36), (s * 10.7, 2.1, -0.42)], 0.15, mat=handle, sides=12, steps=6))
        out.append(tube([(s * 11.80, -0.95, -0.283), (s * 11.82, 0, -0.28), (s * 11.80, 0.95, -0.283)], 0.215, mat=wood("#6b4a3a", along="y", scale=2), sides=16, steps=5))
    out.append(slab(22, 14, 0.55, [(0.34, 0.0), (0, 0.0, 0.13), (0, -0.27, 0.12), (0.15, -0.27, 0.05), (0.42, -0.80, 0.05), (0.6, -0.80)], m, 0.05, seg=8))
    return out


# ------------------------------------------------------------------------------------------------------------------ shelf
def shelf_paint():
    g = G("shelf")
    x, y, z = g.axes()
    t, joint, p = g.planks(2.6, None, 6.5)
    brush = g.noise(1.0, 4, 0.6, vec=g.scaled((0.16, 2.2, 2.2), vec=p))
    blot = g.noise(0.4, 2, 0.5)
    f = g.sum(g.mul(brush, 0.6), g.mul(blot, 0.4), g.linear(t, 0, 1, -0.05, 0.05))
    c = g.ramp(f, [(0.30, "#46426a"), (0.52, "#524e76"), (0.78, "#5e5a84")])
    c, _ = g.ink(c, "boards_shelf_marks", (0, 0), (24, 13), 0.14)
    grain, fibre = g.grain(p)
    bare = g.ramp(grain, [(0.28, "#64504a"), (0.54, "#7d6557"), (0.82, "#8e7666")])
    front = g.add(y, 6.5)                                         # rubbed bare along the front edge and at the joints
    n = g.add(g.noise(1.0, 4, 0.62, vec=g.scaled((0.55, 1.6, 1.6))), g.mul(fibre, 0.22))
    wear = g.sub(n, g.linear(front, 0.0, 1.3, 0.0, 0.32))
    wear = g.max(wear, g.sub(n, g.linear(joint, 0.0, 0.10, 0.10, 0.30)))
    m = g.step(wear, 0.55, 0.575)
    c = g.mix(c, bare, g.mul(m, 0.85))
    c = g.mix(c, "#2c2842", g.mul(g.step(joint, 0.06, 0.02), 0.55))
    h = g.sum(g.mul(brush, 0.012), g.mul(m, -0.014), g.mul(fibre, 0.004))
    return g.finish(c, g.linear(m, 0, 1, 0.58, 0.72), h, 1.0, edge="#8b86a8", edge_amount=0.30, dirt=0.4)


@prop("shelf_board", res=2048, ground=True, views=VIEWS)
def shelf_board():
    m = shelf_paint()
    r = np.random.default_rng(5)
    out = []
    for k in range(5):
        out.append(box((24 - r.uniform(0, 0.05), 2.6, 0.8), (r.uniform(-0.02, 0.02), -5.2 + 2.6 * k, -0.4), m, 0.055, segments=3))
    # scalloped shelf paper on the front edge, one corner curling, one scallop nibbled
    g = G("shelf_paper")
    tooth = g.noise(20.0, 3, 0.6)
    c = g.ramp(g.add(g.mul(tooth, 0.3), g.mul(g.noise(0.8, 4, 0.6), 0.7)), [(0.30, "#9c918c"), (0.52, "#b4a899"), (0.76, "#c2b6a4")])
    c, _ = g.ink(c, "boards_shelf_paper", (0, -0.65), (24, 1.3), 0.85, "y", -1)
    paper_ = g.finish(c, 0.9, tooth, 0.008, edge_amount=0.3, dirt=0.4)
    bm, cols, nx = bmesh.new(), [], 16 * 12
    for i in range(nx + 1):
        x = -12 + 24 * i / nx
        u = (x / 1.5) % 1.0
        low = -0.70 - 0.50 * math.sqrt(max(0, 1 - (2 * u - 1) ** 2)) ** 0.9
        for bx, br in ((4.62, 0.17), (4.92, 0.20), (5.26, 0.18)):    # nibbles
            if abs(x - bx) < br:
                low = max(low, -1.10 + math.sqrt(br * br - (x - bx) ** 2) * 1.1)
        col = []
        for q in (0, 0.5, 1):
            z = -0.09 + (low + 0.09) * q
            curl = 0.55 * max(0, (x - 11.0)) ** 2 * (0.4 + 0.6 * q)
            yy = -6.545 - 0.025 * (1 + math.sin(x * 1.9)) * q - 0.04 * q * q - curl
            col.append(bm.verts.new((x, yy, z)))
        cols.append(col)
    for a, b in zip(cols, cols[1:]):
        for j in range(2):
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    o = from_bmesh(bm, "paper")
    modifier(o, "SOLIDIFY", thickness=0.045, offset=0)
    bake_modifiers(o)
    out.append(_apply_(o, paper_))
    brass = metal("#a8834a", rough=0.42)
    for k in range(9):                                            # drawing pins
        x = -11.25 + 22.5 * k / 8
        out.append(lathe([(0, 0.07), (0.10, 0.045, 0.04), (0.125, 0.0, 0.01), (0.1, -0.04)], (x, -6.575, -0.24), brass, 16, 0.03, rot=(90, 0, 0)))
    return out


# ------------------------------------------------------------------------------------------------------------- game board
@prop("game_board", res=2048, ground=True, views=VIEWS)
def game_board():
    g = G("pitch")
    brush = g.noise(1.1, 4, 0.6, vec=g.scaled((1.6, 0.20, 1)))
    blot = g.noise(0.45, 3, 0.55)
    x, y, z = g.axes()
    mown = g.step(g.math("SINE", g.mul(x, math.pi / 1.9)), -0.25, 0.25)      # stripes like on a mown lawn
    c = g.ramp(g.sum(g.mul(brush, 0.5), g.mul(blot, 0.5), g.linear(mown, 0, 1, -0.085, 0.085)), [(0.30, "#33463f"), (0.52, "#3d534a"), (0.78, "#486055")])
    c, line = g.ink(c, "boards_pitch", (0, 0), (24.4, 14.4), 0.23)
    seam = g.math("ABSOLUTE", x)
    c = g.mix(c, "#8b6b52", g.mul(g.step(g.sub(g.noise(3.0, 4, 0.6), g.linear(seam, 0.03, 0.22, 0, 0.3)), 0.44, 0.48), 0.6))
    pitch = g.finish(c, 0.74, g.add(g.mul(brush, 0.010), g.mul(line, 0.010)), 1.0, edge="#6d8272", edge_amount=0.25, dirt=0.45, dirt_width=0.35)

    def walnut(along):
        g = G("walnut_" + along)
        f, fibre = g.grain(g.pos, along)
        c = g.ramp(f, [(0.26, "#4a3029"), (0.52, "#6c4836"), (0.82, "#855c43")])
        c, a = g.ink(c, "boards_rim_stripe", (0, 0), (25.6, 15.6), 0.8)
        if along == "x":
            c = g.mix(c, *(lambda q: (q[0], g.step(g.axes()[1], -7.4, -7.5)))(g.ink(c, "boards_cup", (0, 0.35), (24, 1.3), 0.85, "y", -1)))
        x, y, z = g.axes()
        ax, ay = g.math("ABSOLUTE", x), g.math("ABSOLUTE", y)
        mitre = g.step(g.math("ABSOLUTE", g.sub(g.sub(ax, 12.5), g.sub(ay, 7.5))), 0.035, 0.010)
        cutline = g.max(g.mul(mitre, g.step(ax, 12.0, 12.05)), g.step(ax, 0.05, 0.025))
        c = g.mix(c, "#241a20", g.mul(cutline, 0.85))
        return g.finish(c, g.linear(fibre, 0.2, 0.8, 0.58, 0.44), g.add(g.mul(fibre, 0.008), g.mul(cutline, -0.03)), 1.0, edge="#a87a58", edge_amount=0.45, edge_width=0.16, dirt=0.4, dirt_width=0.3)
    wx, wy = walnut("x"), walnut("y")
    out = [slab(25.2, 15.2, 0.35, [(0, -0.3), (0, -0.8, 0.10), (0.2, -0.8)], wood("#4c352e", scale=0.7), cap=False)]
    for s in (-1, 1):                                             # two halves that fold
        out.append(slab(12.245, 14.5, 0.01, [(0, 0, 0.04), (0, -0.16)], pitch, 0.04, (s * 6.13, 0, 0), seg=2))
    out.append(rim(25.6, 15.6, 0.6, 0.6, -0.42, 1.1, wx, wy))
    brass, dark = metal("#ab8549", rough=0.40), flat("#4c3a2c", 0.6)
    for s in (-1, 1):                                             # hinges on the rims
        y = s * 7.5
        for q in (-1, 1):
            out.append(box((0.80, 0.44, 0.05), (q * 0.48, y, 1.105), brass, 0.02, segments=2))
            for t in (-0.11, 0.11):
                out.append(lathe([(0, 0.022), (0.05, 0.012, 0.01), (0.055, 0)], (q * (0.56 + t), y + t, 1.13), dark, 10, 0.005))
        for k, l in ((-1, 0.135), (0, 0.15), (1, 0.135)):
            out.append(box((0.16, l, 0.15), (0, y + k * 0.15, 1.115), brass, 0.045, segments=3))
    return out


# ------------------------------------------------------------------------------------------------------------------- sill
@prop("sill", res=2048, ground=True, views=VIEWS)
def sill():
    g = G("sill")
    x, y, z = g.axes()
    t, joint, p = g.planks(4.6, None, 3.2)
    brush = g.noise(1.0, 4, 0.6, vec=g.scaled((0.14, 2.4, 2.4), vec=p))
    c = g.ramp(g.sum(g.mul(brush, 0.55), g.mul(g.noise(0.35, 3, 0.5), 0.45), g.linear(t, 0, 1, -0.03, 0.03)), [(0.30, "#43506b"), (0.52, "#4c5a76"), (0.78, "#576682")])
    c, _ = g.ink(c, "boards_sill_flowers", (0, 0), (32, 9), 0.24)
    c, _ = g.ink(c, "boards_sill_ring", (-8.2, 2.3), (2.9, 2.9), 0.42)
    f, fibre = g.grain(p, rings=0.8)
    bare = g.ramp(f, [(0.26, "#54464a"), (0.54, "#6d5b57"), (0.82, "#806d66")])
    side = g.min(g.sub(16.0, g.math("ABSOLUTE", x)), 5.0)
    d = g.min(g.add(y, 4.5), g.mul(side, 1.6))                   # flakes: many at the front edge, few further in
    n = g.add(g.noise(0.9, 5, 0.62, 0.3, vec=g.scaled((0.6, 1.25, 1.25))), g.mul(fibre, 0.12))
    n = g.max(g.sub(n, g.linear(d, 0.0, 1.5, 0.015, 0.30)), g.sub(n, g.linear(joint, 0.0, 0.16, 0.05, 0.26)))
    old, m = g.step(n, 0.500, 0.508), g.step(n, 0.528, 0.538)      # an older coat shows around the bare wood
    c = g.mix(g.mix(c, "#7e8593", g.mul(old, 0.55)), bare, m)
    c, claw = g.ink(c, "boards_claws", (10.4, -3.35), (2.9, 1.75), 0.8)
    line = g.step(joint, 0.05, 0.015)
    c = g.mix(c, "#2b2a3e", g.mul(line, 0.7))
    h = g.sum(g.mul(brush, 0.010), g.mul(old, -0.012), g.mul(m, -0.018), g.mul(line, -0.03), g.mul(claw, -0.03), g.mul(fibre, 0.006))
    paint = g.finish(c, g.linear(m, 0, 1, 0.55, 0.78), h, 1.0, edge="#94a0b4", edge_amount=0.22, dirt=0.4)
    out = [slab(32, 9, 0.22, [(0.6, 0), (0, 0, 0.24), (0, -1.0, 0.24), (0.4, -1.0)], paint, 0.2, steps=6)]
    iron = flat("#3a3541", 0.55)
    for x in (-15.3, -7.6, 0.2, 7.9, 15.3):
        for y in (-0.6, 3.95) if abs(x) < 15 else (-1.9, 0.9):
            out.append(lathe([(0, 0.022), (0.10, 0.016, 0.03), (0.135, -0.01)], (x, y, 0), iron, 16, 0.02))
    return out


# --------------------------------------------------------------------------------------------------------------- tin lid
@prop("tin_lid", res=2048, ground=True, views=VIEWS)
def tin_lid():
    def inside(g):
        x, y, z = g.axes()
        return g.sub(10.6, g.math("SQRT", g.add(g.mul(x, x), g.mul(y, y))))

    def art(g, c):
        c, _ = g.ink(c, "boards_tin", (0, 0), (21.2, 21.2), 0.15)
        c, _ = g.ink(c, "boards_tin_gold", (0, 0), (21.2, 21.2), 0.42)
        x, y, z = g.axes()
        band = g.step(g.math("ABSOLUTE", g.add(z, 0.36)), 0.055, 0.035)
        return g.mix(c, "#a8854e", g.mul(band, 0.8))
    m = enamelled("#40395f", inside, art, chips=1.0)
    return [lathe([(0, 0), (9.72, 0, 0.1), (9.86, 0.035, 0.08), (10.18, 0.035, 0.08), (10.32, 0, 0.06), (10.50, 0, 0.13), (10.50, -0.58, 0.06), (10.60, -0.60, 0.06), (10.60, -0.80, 0.07), (10.3, -0.80)], mat=m, steps=112, round=0.06)]
