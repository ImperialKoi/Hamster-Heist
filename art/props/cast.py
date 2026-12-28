"""The food, the cat and the hamsters' things. They matter in play: full colour and clear silhouettes.

The cat and the walnut are sculpted in art/cast_sculpt.py (run that first). Accessories sit in ball space, exactly where the
hamster wears them.
"""
import sys, json, contextlib
import __main__ as maker
import mats
import cast_sculpt as S
import hamster_shape as H
import sdf
from mats import *
from shapes import *
from blib import BUILD, mesh_obj
ss = S.ss


# ------------------------------------------------------------------------------------------------------------------ helpers
def verts(me):
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    return v.reshape(-1, 3).astype(float)


def set_verts(me, v):
    me.vertices.foreach_set("co", np.asarray(v, np.float32).ravel())
    me.update()


def attr(o, name, v):
    """Per-vertex values for a material to read with G.read()."""
    v = np.asarray(v, np.float32)
    v = v if v.ndim == 2 else np.column_stack([v, v * 0, v * 0])
    a = o.data.attributes.new(name, "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", v.ravel())
    return o


def normals(o, n):
    """Exact shading normals: few triangles, but the light of the full sculpt."""
    o.data.shade_smooth()
    o.data.normals_split_custom_set_from_vertices([tuple(x) for x in np.asarray(n, float)])
    return o


def paint(o, m):
    o.data.materials.clear()
    o.data.materials.append(m)
    return o


def grid(P, mat, wrap=False, caps=(False, False), smooth=True):
    """Skin over rows of points, shape (rows, columns, 3). wrap: columns run around. caps: fill the first and last row.
    Rows go up while columns run counter-clockwise: then the outside is outside."""
    P = np.asarray(P, float)
    m, n = P.shape[:2]
    f = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n if wrap else n - 1)]
    if caps[0]:
        f.append(tuple(range(n))[::-1])
    if caps[1]:
        f.append(tuple((m - 1) * n + j for j in range(n)))
    me = bpy.data.meshes.new("grid")
    me.from_pydata([tuple(p) for p in P.reshape(-1, 3)], [], f)
    if smooth:
        me.shade_smooth()
    return paint(link(bpy.data.objects.new("grid", me)), mat)


def outward(o):
    """Turns all faces of a closed shell to the outside."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data)
    bm.free()
    return o


def reduce(o, triangles):
    n = sum(len(p.vertices) - 2 for p in o.data.polygons)
    modifier(o, "DECIMATE", ratio=triangles / n, use_collapse_triangulate=True)
    return bake_modifiers(o)


def sculpt(name, f, triangles, mat):
    D = np.load(os.path.join(BUILD, f"cast_{name}.npz"))
    o = reduce(mesh_obj(name, D["v"], D["t"]), triangles)
    normals(o, sdf.gradient(f, verts(o.data), 1e-3))
    return paint(o, mat)


def frame(normal, up=(0, 0, 1)):
    n = np.asarray(normal, float) / np.linalg.norm(normal)
    x = np.cross(up, n)
    x /= np.linalg.norm(x)
    return x, np.cross(n, x), n


def applique(f, at, normal, outline, thick, mat, up=(0, 0, 1), rings=(1.0, 0.99, 0.93, 0.62, 0.3), puff=0.25, sink=0.02, reach=None):
    """A piece of felt sewn onto the surface f = 0. outline: 2D points around (0, 0), counter-clockwise, seen from outside."""
    x, y, n = frame(normal, up)
    L = np.asarray(outline, float)
    reach = np.abs(L).max() * 1.2 if reach is None else reach
    rows = []
    for k, r in enumerate([*rings, 0.0]):
        p = np.asarray(at, float) + (L[:, :1] * x + L[:, 1:2] * y) * r
        q = p + n * reach                                           # fall onto the surface from outside
        for _ in range(60):
            q = q - n * (f(q) * 0.7)[:, None]
        p = q
        h = -sink if k == 0 else thick * (0.72 if k == 1 else 1.0 + puff * (1 - r * r))
        rows.append(p + sdf.gradient(f, p, 1e-3) * h)
    c = rows.pop()[0]
    m = len(L)
    V, F = np.vstack([*rows, [c]]), [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(len(rows) - 1) for j in range(m)]
    k = (len(rows) - 1) * m
    return paint(mesh_obj("applique", V, F + [(k + j, k + (j + 1) % m, len(V) - 1) for j in range(m)]), mat)


def on_surface(f, P, off=0.0):
    p = sdf.project(f, np.asarray(P, float), 14, 0.8)
    n = sdf.gradient(f, p, 1e-3)
    return p + n * off, n


def thread(a, b, n, r, mat):
    """One stitch from a to b, lying on a surface with normal n. Few triangles."""
    a, b, n = (np.asarray(q, float) for q in (a, b, n))
    t = (b - a) / np.linalg.norm(b - a)
    s = np.cross(n, t)
    rows = []
    for u, h, w in ((0, -0.7, 0.55), (0.25, 0.35, 1), (0.75, 0.35, 1), (1, -0.7, 0.55)):
        c = a + (b - a) * u + n * r * h
        rows.append([c + (s * math.cos(q) + n * math.sin(q)) * r * w for q in np.arange(6) * math.pi / 3])
    return grid(rows, mat, wrap=True, caps=(True, True))


def sew(f, at, normal, outline, inset, mat, up=(0, 0, 1), length=0.16, gap=0.12, r=0.03, height=0.0, across=0.0):
    """Stitches along an applique outline. across > 0: they reach over the edge instead of running along it."""
    x, y, n = frame(normal, up)
    L = np.asarray(outline, float) * inset
    L = np.vstack([L, L[:1]])
    P, N = on_surface(f, np.asarray(at, float) + L[:, :1] * x + L[:, 1:2] * y, height)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    k = max(3, round(d[-1] / (length + gap)))
    at_ = lambda q: np.array([np.interp(q % d[-1], d, P[:, i]) for i in range(3)])
    nn = lambda q: np.array([np.interp(q % d[-1], d, N[:, i]) for i in range(3)])
    out = []
    for i in range(k):
        c = d[-1] * (i + 0.5) / k
        w = d[-1] / k * length / (length + gap) / 2
        a, b = at_(c - w), at_(c + w)
        if across:
            t = (b - a) / np.linalg.norm(b - a)
            o = np.cross(t, nn(c))
            a, b = at_(c) - o * across / 2, at_(c) + o * across / 2
        out.append(thread(a, b, nn(c), r, mat))
    return out


def soft_poly(points, corner, steps=5, sub=3):
    """Rounded polygon with extra points along its sides."""
    p = np.array(fillet(points, corner, steps, closed=True))
    q = np.roll(p, -1, 0)
    out = []
    for a, b in zip(p, q):
        m = max(1, min(sub, int(np.linalg.norm(b - a) / (corner * 0.6))))
        out += [a + (b - a) * i / m for i in range(m)]
    return np.array(out)


class G(Graph):
    def read(self, name):
        return self.node("ShaderNodeAttribute", {"attribute_name": name}).outputs["Vector"]

    def vm(self, op, a, b=None):
        n = self.node("ShaderNodeVectorMath", {"operation": op})
        for i, v in enumerate((a, b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.nt.links.new(v, n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n.outputs["Value" if op in ("DOT_PRODUCT", "LENGTH") else "Vector"]

    def local(self, at, rot=(0, 0, 0)):
        """Position in the space of a part that was put there with move(o, at, rot)."""
        return self.node("ShaderNodeMapping", {"vector_type": "TEXTURE"}, Vector=self.pos, Location=at, Rotation=tuple(math.radians(a) for a in rot)).outputs[0]

    def picture(self, path, u, v, extension="CLIP", srgb_=True):
        t = self.node("ShaderNodeTexImage", {"extension": extension, "interpolation": "Cubic"}, Vector=self.vec(u, v))
        t.image = bpy.data.images.load(path, check_existing=True)
        t.image.colorspace_settings.name = "sRGB" if srgb_ else "Non-Color"
        return t.outputs["Color"], t.outputs["Alpha"]


def scaled(k, make, *a, **kw):
    """A material from art/mats.py with its whole pattern k times finer: for things much smaller (k > 1) or bigger than a prop."""
    class Fine(Graph):
        def __init__(self, name):
            super().__init__(name)
            self.pos = self.scaled(k)

        def bump(self, height, depth=0.02, normal=None):
            return super().bump(height, depth / k, normal)

        def edges(self, width=0.10, sharp=1.0):
            return super().edges(width / k, sharp)

        def cracks(self, width=0.18):
            return super().cracks(width / k)
    old, mats.Graph = mats.Graph, Fine
    try:
        return make(*a, **kw)
    finally:
        mats.Graph = old


def share_texture(far, k):
    """The next unwrap gives faces for which far(centre) holds only k times the usual texture resolution."""
    plain = maker.unwrap

    def unwrap(o, res):
        maker.unwrap = plain
        me = o.data
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name="UVMap")
        maker.only(o)
        c = np.array([p.center[:] for p in me.polygons])
        F = far(c)
        bpy.context.tool_settings.mesh_select_mode = (False, False, True)
        for part in (F, ~F):
            for e in me.edges: e.select = False
            for w in me.vertices: w.select = False
            me.polygons.foreach_set("select", part)
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, area_weight=0.2, correct_aspect=True, scale_to_bounds=False)
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        of = np.empty(len(me.loops), np.int32)
        for p in me.polygons:
            of[p.loop_start:p.loop_start + p.loop_total] = p.index
        uv = uv.reshape(-1, 2)
        uv[F[of]] *= k
        me.uv_layers[0].data.foreach_set("uv", uv.ravel())
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=max(6.0 / res, 0.006), shape_method="CONCAVE")
        bpy.ops.object.mode_set(mode="OBJECT")
    maker.unwrap = unwrap


def set_uv(o, uv):
    """uv: one pair per vertex, or one per face corner."""
    me = o.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    l = me.uv_layers.new(name="UVMap")
    uv = np.asarray(uv, np.float32)
    if len(uv) != len(me.loops):
        vi = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", vi)
        uv = uv[vi]
    l.data.foreach_set("uv", uv.ravel())
    return o


def keep_uv():
    """The next unwrap respects what set_uv() made and only unfolds the rest: no seams across round things."""
    plain = maker.unwrap

    def unwrap(o, res):
        maker.unwrap = plain
        me = o.data
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers["UVMap"].data.foreach_get("uv", uv)
        me.uv_layers.active = me.uv_layers["UVMap"]
        uv = np.abs(uv.reshape(-1, 2)).sum(1)
        todo = np.array([uv[p.loop_start:p.loop_start + p.loop_total].sum() == 0 for p in me.polygons])
        maker.only(o)
        bpy.context.tool_settings.mesh_select_mode = (False, False, True)
        for e in me.edges: e.select = False
        for v in me.vertices: v.select = False
        me.polygons.foreach_set("select", todo)
        bpy.ops.object.mode_set(mode="EDIT")
        if todo.any():
            bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, area_weight=0.2, correct_aspect=True, scale_to_bounds=False)
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=max(5.0 / res, 0.005), shape_method="CONCAVE")
        bpy.ops.object.mode_set(mode="OBJECT")
    maker.unwrap = unwrap


# --------------------------------------------------------------------------------------------------------------------- food
@prop("seed", res=256, underside=True, views=((0, 48), (35, 28), (90, 12), (0, 89)))
def seed():
    # Plump, pointed at +x. Three broad stripes on either side: they have to read from across the desk.
    T = np.array([0, 0.008, 0.035, 0.085, 0.16, 0.26, 0.37, 0.49, 0.61, 0.73, 0.84, 0.925, 0.978, 1.0])
    w = T ** 0.52 * (1 - T) ** 0.86
    w = w / w.max()
    n = 18                                                          # around
    a = 2 * np.pi * np.arange(n) / n
    y, z = np.cos(a), np.sin(a) * np.abs(np.sin(a)) ** 0.12
    rows = [np.column_stack([np.full(n, -0.23 + 0.46 * t), 0.140 * k * y, 0.085 + 0.085 * k ** 0.85 * z]) for t, k in zip(T, w)]
    g = G("seed")
    c = g.axes(g.read("Shell"))
    x = g.axes()[0]
    wave = g.mul(g.sub(g.noise(9.0, 2), 0.5), 0.16)
    across = g.add(c[0], wave)
    ends = g.min(g.step(c[1], 0.02, 0.26, 0.25, 1), g.step(c[1], 0.99, 0.70, 0.15, 1))
    mask = 0.0
    for at, half in ((0.0, 0.19), (0.58, 0.155), (-0.58, 0.155)):
        d = g.math("ABSOLUTE", g.sub(across, at))
        mask = g.max(mask, g.step(g.sub(d, g.mul(ends, half)), 0.035, -0.035))
    fibre = g.noise(1.0, 3, 0.6, vec=g.scaled((6, 60, 60)))
    cream = g.ramp(fibre, [(0.3, "#e2cfa2"), (0.55, "#f3e6c6"), (0.8, "#fbf2dc")])
    dark = g.ramp(fibre, [(0.3, "#241613"), (0.7, "#40281f")])
    col = g.mix(cream, dark, mask)
    m = g.finish(col, 0.55, g.add(g.mul(fibre, 0.5), g.mul(mask, -0.5)), 0.004, edge_amount=0, dirt=0)
    o = grid(rows, m, wrap=True)
    uv = []
    for i in range(len(T) - 1):
        for j in range(n):
            side = j // (n // 2)
            for a_, b_ in ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)):
                uv.append((0.46 * T[a_] + 0.01, (b_ / n * 2 - side - 0.5) * 0.36 * w[a_] + 0.5 * side + 1))
    set_uv(o, uv)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.dissolve_degenerate(bm, dist=1e-6, edges=bm.edges[:])
    bm.to_mesh(o.data)
    bm.free()
    keep_uv()
    return [attr(o, "Shell", np.column_stack([verts(o.data)[:, 1] / np.maximum(0.140 * np.interp((verts(o.data)[:, 0] + 0.23) / 0.46, T, w), 0.004), (verts(o.data)[:, 0] + 0.23) / 0.46, np.zeros(len(o.data.vertices))]))]


@prop("berry", res=512, underside=True, views=((0, 48), (35, 20), (0, 5), (0, 89)))
def berry():
    # Raspberry: plump drupelets in staggered rows, a felt star of sepals and a crooked stem.
    g = G("berry")
    p, ax, rnd = g.vm("SUBTRACT", g.pos, g.read("Centre")), g.read("Out"), g.axes(g.read("Rnd"))[0]
    p = g.vm("NORMALIZE", p)
    tip = g.vm("DOT_PRODUCT", p, ax)
    col = g.mix("#ab2f5b", "#d44f7b", rnd)
    col = g.mix("#64133a", col, g.step(tip, -0.05, 0.62))
    col = g.mix(col, "#e8789a", g.mul(g.step(tip, 0.70, 1.0), 0.30))
    lamp = g.vm("DOT_PRODUCT", p, (-0.50, -0.12, 0.857))
    col = g.mix(col, "#ffe9e6", g.mul(g.step(lamp, 0.955, 0.975), 0.85))
    juice = g.finish(col, 0.28, None, edge_amount=0, dirt=0.35, dirt_width=0.05, Specular_IOR_Level=0.5)
    r = np.random.default_rng(5)
    out, polar = [], np.radians([0, 40, 74, 104])
    for row, (z, rad, n) in enumerate(((0.462, 0.125, 6), (0.380, 0.204, 8), (0.272, 0.226, 9), (0.170, 0.170, 7), (0.105, 0.072, 3))):
        for k in range(n):
            a = 2 * math.pi * (k + 0.5 * (row % 2)) / n + r.uniform(-0.05, 0.05)
            c = np.array([rad * math.cos(a), rad * math.sin(a), z + r.uniform(-0.007, 0.007)])
            d = np.array([rad * math.cos(a), rad * math.sin(a), (z - 0.29) * 0.95])
            d /= np.linalg.norm(d)
            s = 0.091 * r.uniform(0.96, 1.06)
            x, y, _ = frame(d, (0.01, 0.02, 1.0) if abs(d[2]) < 0.99 else (0, 1, 0))
            q = 2 * np.pi * np.arange(11) / 11
            rows = [c + s * (math.sin(t) * (np.cos(q)[:, None] * x + np.sin(q)[:, None] * y) + math.cos(t) * 1.08 * d) for t in polar[1:]][::-1]
            V = np.vstack([*rows, [c + s * 1.08 * d]])
            f = [(i * 11 + j, i * 11 + (j + 1) % 11, i * 11 + 11 + (j + 1) % 11, i * 11 + 11 + j) for i in range(2) for j in range(11)] + [(22 + j, 22 + (j + 1) % 11, 33) for j in range(11)]
            o = paint(mesh_obj("drupelet", V, f), juice)
            attr(o, "Centre", np.tile(c, (len(V), 1))), attr(o, "Out", np.tile(d, (len(V), 1))), attr(o, "Rnd", np.full(len(V), r.random()))
            set_uv(o, [(5 + 0.1 * t * math.cos(u), 5 + 0.1 * t * math.sin(u)) for t in polar[:0:-1] for u in q] + [(5, 5)])
            normals(o, (V - c) / np.linalg.norm(V - c, axis=1, keepdims=True))
            out.append(o)
    leaf = scaled(4, felt, "#7fa64f", edge_amount=0.5, dirt=0.25)
    for k in range(6):
        a, L = 2 * math.pi * k / 6 + 0.3, r.uniform(0.215, 0.25)
        U = np.linspace(0, 1, 6)
        w = 0.074 * np.sin(np.pi * np.clip(0.20 + 0.80 * U, 0, 1)) ** 0.8 + 0.003
        h = 0.580 - 0.045 * U ** 2 + 0.075 * U ** 5
        up, lo = [], []
        for sgn, t in ((1, 0.013), (-1, -0.013)):
            rows = [[(0.02 + L * u, s * ww, hh + t * (1 - 0.6 * u) - 0.010 * (s == 0) * sgn) for s in (-1, 0, 1)] for u, ww, hh in zip(U, w, h)]
            (up if sgn > 0 else lo).extend(rows)
        ring = [np.array([*u, *l[::-1]]) for u, l in zip(up, lo)]
        o = grid(ring, leaf, wrap=True, caps=(True, True))
        out.append(move(o, rot=(0, 0, math.degrees(a))))
    keep_uv()
    out.append(tube([(0, 0, 0.55), (0.005, 0, 0.635), (0.035, 0.015, 0.70), (0.085, 0.03, 0.73)], 0.027, mat=scaled(4, felt, "#6f8f45", dirt=0.2), sides=8, radii=[1.35, 0.95, 0.9, 1.25], steps=2))
    return out


@prop("walnut", res=1024, underside=True, views=((0, 48), (60, 20), (90, 5), (0, 89)))
def walnut():
    # Even cube-sphere, pushed out by the same height map that colours and dents it.
    n = 22
    t = np.tan(np.linspace(-1, 1, n + 1) * np.pi / 4)
    V, F = [], []
    for ax in range(3):
        for s in (-1, 1):
            a, b = np.meshgrid(t, t, indexing="ij")
            p = np.empty((n + 1, n + 1, 3))
            p[..., ax], p[..., (ax + 1) % 3], p[..., (ax + 2) % 3] = s, a, b
            k = len(V) * (n + 1) ** 2
            V.append(p.reshape(-1, 3))
            for i in range(n):
                for j in range(n):
                    q = [k + i * (n + 1) + j, k + (i + 1) * (n + 1) + j, k + (i + 1) * (n + 1) + j + 1, k + i * (n + 1) + j + 1]
                    F.append(q if s > 0 else q[::-1])
    V = np.vstack(V)
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    r = np.random.default_rng(0)                                    # the mesh carries a softened version, the normal map the rest
    h = np.mean([S.walnut((lambda q: q / np.linalg.norm(q, axis=1, keepdims=True))(V + r.normal(size=(len(V), 3)) * 0.022)) for _ in range(24)], 0)
    o = mesh_obj("walnut", V * (0.660 + 0.060 * h)[:, None], F)
    g_ = np.linspace(0, 1, n + 1)
    set_uv(o, np.vstack([np.stack(np.meshgrid(g_, g_, indexing="ij"), -1).reshape(-1, 2) + [2 * k + 1, 1] for k in range(6)]))
    keep_uv()
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
    bm.to_mesh(o.data)
    bm.free()
    o.data.shade_smooth()
    g = G("walnut")
    d = g.axes(g.vm("NORMALIZE", g.pos))
    u = g.add(g.mul(g.math("ARCTAN2", d[1], d[0]), 0.5 / math.pi), 0.5)
    v = g.add(g.mul(g.math("ARCSINE", d[2]), 1 / math.pi), 0.5)
    h = g.axes(g.picture(os.path.join(BUILD, "cast_walnut.png"), u, v, "REPEAT", False)[0])[0]
    grain, blot = g.noise(1.0, 4, 0.6, vec=g.scaled((9, 9, 2.2))), g.noise(2.2, 3, 0.5)
    f = g.add(g.mul(h, 0.80), g.add(g.mul(g.sub(grain, 0.5), 0.35), g.mul(g.sub(blot, 0.5), 0.30)))
    col = g.ramp(f, [(0.08, "#4a2817"), (0.30, "#8a5629"), (0.54, "#bf8345"), (0.97, "#daa662")])
    return [paint(o, g.finish(col, g.linear(h, 0, 1, 0.75, 0.48), g.add(h, g.mul(grain, 0.10)), 0.075, edge_amount=0.2, edge_width=0.05, dirt=0.35, dirt_width=0.10))]


# ------------------------------------------------------------------------------------------------------------------ the cat
def cat_fur(freq, dark="#1a1723", base="#2b2833", light="#48425a", rim="#676081", depth=0.05, radial=False):
    """Painted locks along the attribute Flow (across, up, along; or growing outwards from its origin): dark at the root, lighter
    at the tip. The attribute Rim makes them lighter (x) or darker (y)."""
    g = G("cat")
    f, rim_ = g.node("ShaderNodeMapping", Vector=g.read("Flow"), Scale=freq).outputs[0], g.axes(g.read("Rim"))
    wob = g.node("ShaderNodeTexNoise", Vector=f, Scale=0.8, Detail=2.0).outputs["Color"]
    p = g.vm("ADD", f, g.vm("MULTIPLY", g.vm("SUBTRACT", wob, (0.5, 0.5, 0.5)), (1.3, 1.3, 1.3)))
    along = g.vm("NORMALIZE", f) if radial else (0.0, 0.0, 1.0)

    def locks(k, shift):
        v = g.node("ShaderNodeTexVoronoi", {"feature": "SMOOTH_F1"}, Vector=g.vm("ADD", p, shift), Scale=k, Smoothness=0.12)
        t = g.vm("DOT_PRODUCT", g.vm("SUBTRACT", g.vm("ADD", p, shift), v.outputs["Position"] if k == 1 else g.vm("MULTIPLY", v.outputs["Position"], (1.0, 1.0, 1.0))), along)
        return g.linear(t, -0.55 / k, 0.55 / k), g.axes(v.outputs["Color"])[0]
    (t1, c1), (t2, c2) = locks(0.8, (0.0, 0.0, 0.0)), locks(1.7, (3.3, 1.7, 5.1))
    hair = g.node("ShaderNodeTexNoise", Vector=p, Scale=3.0, Detail=3.0, Roughness=0.65).outputs[0]
    k = g.add(g.add(g.mul(t1, 0.26), g.mul(c1, 0.14)), g.add(g.mul(t2, 0.22), g.mul(hair, 0.42)))
    c = g.ramp(k, [(0.28, dark), (0.52, base), (0.78, light)])
    c = g.mix(c, g.ramp(k, [(0.28, base), (0.78, rim)]), rim_[0])
    c = g.mix(c, "#121019", rim_[1])
    return g.finish(c, 0.92, k, depth, edge_amount=0, dirt=0.35, dirt_width=0.35, Sheen_Weight=0.3)


VIEW = np.array([0, -math.cos(math.radians(38)), math.sin(math.radians(38))])       # the players see the cat from the front


@prop("cat_paw", res=1024, underside=True, zoom=1.1, views=((0, 30), (40, 15), (90, 5), (180, 20)))
def cat_paw():
    fur = cat_fur((4.2, 4.2, 1.15), depth=0.09)
    o = sculpt("paw", S.paw, 6300, fur)
    v = verts(o.data)
    n = sdf.gradient(S.paw, v, 1e-3)
    attr(o, "Flow", S.paw_flow(v))
    light = ss(0.62, 0.12, np.abs(n @ VIEW)) * ss(-0.75, -0.2, n[:, 2]) * 0.45 + 0.18 * ss(0.3, 0.9, n[:, 2]) * ss(1.7, 1.1, v[:, 2])
    attr(o, "Rim", np.column_stack([np.clip(light, 0, 1) * ss(9, 5, v[:, 2]), 0.45 * ss(5, 14, v[:, 2]), v[:, 2] * 0]))
    out = [o]
    pink, line = scaled(0.8, felt, "#cc5480", edge_amount=0.35, dirt=0.3), flat("#ffd3d6", 0.85)
    for k, tris in ((0, 620), (1, 190), (2, 190)):
        b = sculpt(f"bean{k}", lambda P: S.bean(P, k), tris, pink)
        out.append(b)
        if k:
            c = copy(b)
            w = verts(c.data) * [-1, 1, 1]
            set_verts(c.data, w)
            c.data.flip_normals()
            normals(c, sdf.gradient(lambda P: S.bean(P * [-1, 1, 1], k), w, 1e-3))
            out.append(c)
    # claws: bits of cream felt that peep out between the toe and the desk
    claw = scaled(1.5, felt, "#f0e2c4", dirt=0.3)
    for i, (x, y) in enumerate(S.CLAWS):
        s = 1 if x > 0 else -1
        t = np.array([s * (0.03 if i < 2 else 0.42), -1.0, 0])
        c = np.array([x, y, 0.42])
        out.append(tube([tuple(c - t * 0.12), tuple(c + t * 0.14 + [0, 0, -0.03]), tuple(c + t * 0.29 + [0, 0, -0.17])], 0.092, mat=claw, sides=8, radii=[1.0, 0.92, 0.22], steps=2))
    # a darned spot on the leg
    c = S.leg_axis(3.9)
    q = soft_poly([(-0.44, -0.40), (0.40, -0.46), (0.46, 0.38), (-0.38, 0.45)], 0.10)
    at, nn = on_surface(S.paw, [c + [0.42, -1.1, 0.5]])
    at, nn = at[0], np.array([0.30, -0.85, 0.35])
    out.append(applique(S.paw, at, nn, q, 0.05, scaled(0.8, felt, "#5d4b80", edge_amount=0.4)))
    out += sew(S.paw, at, nn, q, 1.0, flat("#e8d3a4", 0.85), length=0.10, gap=0.24, r=0.034, height=0.045, across=0.26)
    share_texture(lambda c: c[:, 2] > 6.0, 0.30)
    return out


@prop("cat_head", res=1024, underside=True, zoom=1.25, views=((0, 8), (35, 15), (90, 10), (0, 50)))
def cat_head():
    fur = cat_fur((17, 17, 17), depth=0.09, radial=True)
    o = sculpt("head", S.head, 6000, fur)
    v = verts(o.data)
    n = sdf.gradient(S.head, v, 1e-3)
    attr(o, "Flow", S.head_flow(v))
    q = S.to_head(v)
    rim = ss(0.60, 0.10, np.abs(n @ np.array([0, -1, 0.1]))) * 0.45 * ss(1.0, 2.5, v[:, 2])
    dark = np.maximum(ss(1.2, -1.9, v[:, 2]) * ss(-0.6, 0.6, v[:, 1]), 0.75 * ss(1.02, 0.96, np.linalg.norm(sdf.mirror(q) - S.EYE, axis=1)))
    attr(o, "Rim", np.column_stack([rim, dark, v[:, 0] * 0]))
    # the tip of the muzzle fades to cream
    m = sdf.mirror(q)
    tip = ss(0.92, 0.45, np.linalg.norm((m - [0.50, -3.02, 1.48]) * [0.85, 0.5, 1.15], axis=1)) * ss(-2.2, -2.7, q[:, 1])
    attr(o, "Tip", tip)
    nt = fur.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    src = b.inputs["Base Color"].links[0].from_socket
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "Tip"
    no = nt.nodes.new("ShaderNodeTexNoise")
    no.inputs["Scale"].default_value = 3.0
    ad = nt.nodes.new("ShaderNodeMath")
    ad.operation, ad.use_clamp = "MULTIPLY_ADD", False
    nt.links.new(no.outputs[0], ad.inputs[0])
    ad.inputs[1].default_value = 0.30
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(a.outputs["Vector"], sep.inputs[0])
    nt.links.new(sep.outputs[0], ad.inputs[2])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs[1].default_value, mr.inputs[2].default_value = 0.30, 0.95
    nt.links.new(ad.outputs[0], mr.inputs[0])
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    nt.links.new(mr.outputs[0], mx.inputs[0]), nt.links.new(src, mx.inputs[6])
    mx.inputs[7].default_value = mats.srgb("#e9d9bb")
    nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    out = [o]

    down = lambda p: S.from_head(np.asarray(p, float))
    turn = lambda d: np.asarray(d, float) @ S.NOD.T
    pink = scaled(0.8, felt, "#cf5a84", edge_amount=0.35, dirt=0.3)
    # nose: a puffy triangle of felt
    nose = soft_poly([(0, -0.30), (0.46, 0.20), (0, 0.27), (-0.46, 0.20)], 0.14)
    at, _ = on_surface(S.head, [down((0, -3.1, 2.12))])
    out.append(applique(S.head, at[0], turn((0, -1, 0.25)), nose, 0.13, pink, puff=0.7))
    # mouth: dark wool, a small content w
    wool = scaled(1.2, yarn, "#3a2f3f")
    line = [(-0.92, -3, 1.42), (-0.72, -3, 1.17), (-0.40, -3, 1.12), (-0.12, -3, 1.27), (0, -3, 1.50)]
    P, _ = on_surface(S.head, [down(p) for p in line + [(-x, y, z) for x, y, z in line[-2::-1]]], 0.015)
    out.append(tube([tuple(p) for p in P], 0.052, mat=wool, sides=8, steps=3))
    P, _ = on_surface(S.head, [down((0, -3, 1.50)), down((0, -3, 1.68)), down((0, -3, 1.90))], 0.015)
    out.append(tube([tuple(p) for p in P], 0.052, mat=wool, sides=8, steps=2))
    # ears: pink felt inside
    for s in (1, -1):
        ear = soft_poly([(-0.60, -0.42), (0.60, -0.42), (0.10, 1.32), (-0.10, 1.32)], 0.16)
        c = S.from_ear((0, -0.05, 0.62)) * [s, 1, 1]
        nn = (np.array([0, -1.0, 0.05]) @ S.EAR.T) * [s, 1, 1]
        up = (np.array([0, 0, 1.0]) @ S.EAR.T) * [s, 1, 1]
        out.append(applique(S.head, down(c), turn(nn), ear, 0.05, pink, up=turn(up)))
    # whiskers
    hair = flat("#cdbb95", 0.6)
    for s in (1, -1):
        for k, (z, lift) in enumerate(((1.86, 0.55), (1.62, 0.02), (1.38, -0.50))):
            a, _ = on_surface(S.head, [down((s * 1.18, -2.9, z))], -0.05)
            a = a[0]
            out.append(tube([tuple(a), tuple(a + [s * 1.1, -0.35, lift * 0.55 + 0.10]), tuple(a + [s * 2.25, -0.30, lift * 1.1 + 0.02]), tuple(a + [s * 3.25, 0.05, lift * 1.5 - 0.28])], 0.055, mat=hair, sides=8, radii=[1.0, 1.0, 0.9, 0.6], steps=3))
    eyes = [down(S.EYE * [s, 1, 1]) for s in (-1, 1)]
    with open(os.path.join(maker.OUT, "cat_head.json"), "w") as f:
        json.dump({"eyes": [[round(float(x), 4) for x in e] for e in eyes], "radius": S.EYE_R}, f)
    share_texture(lambda c: (c[:, 1] > 1.6) | (c[:, 2] < -0.6), 0.45)
    return out


# ------------------------------------------------------------------------------------------------------- hamsters' things
FUR = 0.012                                                         # how deep into the fur things sink
body = lambda P: H.body(np.asarray(P, float), 0.0)


def rotated(p, deg):
    m = Matrix.Identity(4)
    for axis, a in zip("ZYX", (deg[2], deg[1], deg[0])):
        m = m @ Matrix.Rotation(math.radians(a), 4, axis)
    return np.asarray(p, float) @ np.array(m.to_3x3()).T


def ring_on(at, tilt, off, n, reach=0.3):
    """Where a tilted plane through `at` meets the fur: n points around."""
    at, out = np.asarray(at, float), []
    q = np.linspace(0, reach, 400)
    for k in range(n):
        d = rotated((math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n), 0), tilt)
        o = body(at + q[:, None] * d) > off
        out.append(at + d * (q[np.argmax(o)] if o.any() else reach))
    return np.array(out)


def smooth_ring(P, times=6):
    for _ in range(times):
        P = (np.roll(P, 1, 0) + 2 * P + np.roll(P, -1, 0)) / 4
    return P


def hoop(P, radius, mat, sides=8, up=(0, 0, 1), flat_=1.0):
    """Closed roll along the points P."""
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    O = np.cross(T, up)
    O /= np.linalg.norm(O, axis=1, keepdims=True)
    U = np.cross(O, T)
    q = 2 * np.pi * np.arange(sides) / sides
    rows = [P + O * math.cos(a) * radius * flat_ + U * math.sin(a) * radius for a in q]
    return grid(np.array(rows + rows[:1]), mat, wrap=True)


def knit(at, tilt, color, second, columns, stripes, name="knit"):
    """Big V-shaped stitches around a tilted axis. The attribute Row counts the rows."""
    g = G(name)
    x, y, z = g.axes(g.local(at, tilt))
    u = g.mul(g.math("ARCTAN2", y, x), columns / (2 * math.pi))
    u = g.mul(g.math("ABSOLUTE", g.sub(g.math("FRACT", u), 0.5)), 2.0)
    row = g.axes(g.read("Row"))[0]
    r = g.sub(row, g.mul(u, 0.75))
    leg = g.sub(1.0, g.math("POWER", g.math("ABSOLUTE", g.sub(g.mul(u, 2.0), 1.0)), 2.2))
    loop = g.math("POWER", g.math("ABSOLUTE", g.math("SINE", g.mul(r, math.pi))), 0.55)
    h = g.mul(leg, loop)
    fuzz = g.noise(140.0, 3, 0.6)
    tone = g.add(g.mul(h, 0.75), g.mul(fuzz, 0.3))
    two = lambda c: g.ramp(tone, [(0.10, mats._hex(c, 0.50)), (0.45, c), (0.95, mats._hex(c, 1.18))])
    k = g.math("FLOOR", r)
    s = 0.0
    for a in stripes:
        s = g.max(s, g.math("COMPARE", k, float(a), 0.1))
    c = g.mix(two(color), two(second), s) if stripes else two(color)
    return g.finish(c, 0.95, g.add(g.mul(h, 0.85), g.mul(fuzz, 0.15)), 0.010, edge_amount=0, dirt=0.35, dirt_width=0.03, Sheen_Weight=0.3)


@prop("hat_beanie", res=512, underside=True)
def hat_beanie():
    at, tilt = np.array([0, -0.148, 0.124]), (-8, 3, 0)
    wool = knit(at, tilt, "#6f9a55", "#f0e2c0", 17, (3,))
    n = 34
    R = smooth_ring(ring_on(at, tilt, 0.020, n, 0.142))
    brim = hoop(R, 0.029, knit(at, tilt, "#f0e2c0", "#f0e2c0", 17, ()), 8, rotated((0, 0, 1), tilt), 0.85)
    q = 2 * np.pi * np.arange(9) / 8
    attr(brim, "Row", np.repeat(q / (2 * np.pi) * 5, n))
    up = rotated((0, 0, 1), tilt)
    rows, count = [], []
    for k, a in enumerate(np.radians([-6, 8, 22, 36, 50, 63, 75, 84, 90])):
        w, h = math.cos(a) ** 0.72 * 1.03 if a < 1.57 else 0.0, 0.148 * math.sin(a)
        slouch = rotated((-0.035, 0.030, 0), tilt) * max(0, math.sin(a)) ** 3
        rows.append(at + (R - at) * w + up * h + slouch)
        count.append(np.full(n, 0.4 + 7.2 * a / 1.57))
    crown = attr(grid(rows, wool, wrap=True), "Row", np.concatenate(count))
    top = at + up * 0.148 + rotated((-0.035, 0.030, 0), tilt)
    # bobble: many short ends of wool
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1)
    b = bpy.context.object
    v = verts(b.data)
    r = np.random.default_rng(3)
    tips = r.normal(size=(60, 3))
    tips /= np.linalg.norm(tips, axis=1, keepdims=True)
    near = np.sort(np.arccos(np.clip(v @ tips.T, -1, 1)), 1)
    lump = np.clip(1 - near[:, 0] / 0.34, 0, 1) ** 0.8
    set_verts(b.data, v * (0.047 * (0.84 + 0.24 * lump))[:, None] + top + up * 0.040)
    g = G("bobble")
    f = g.add(g.mul(g.axes(g.read("Lump"))[0], 0.75), g.mul(g.noise(120.0, 3, 0.6), 0.35))
    m = g.finish(g.ramp(f, [(0.12, "#b99f72"), (0.45, "#f0e2c0"), (0.9, "#fff8e6")]), 0.95, f, 0.006, edge_amount=0, dirt=0.15, dirt_width=0.02, Sheen_Weight=0.3)
    attr(paint(b, m), "Lump", lump)
    b.data.shade_smooth()
    return [crown, brim, b]


@prop("hat_paper", res=512, underside=True)
def hat_paper():
    # The boat every child can fold, worn like a captain. y runs along the boat.
    at, tilt = (0.004, -0.150, 0.128), (-5, 7, 14)
    L, W, B, T = 0.202, 0.093, 0.074, 0.212
    s = np.linspace(-1, 1, 23)
    w = W * (1 - np.abs(s) ** 1.9)
    lo = 0.040 * np.abs(s) ** 2.2
    ridge = T + (B * 1.12 + 0.040 - T) * np.abs(s) ** 0.95
    side = []
    for z_, out_, top in ((1.0, 0.026, True), (0.5, 0.019, True), (0.0, 0.010, True), (0.03, 0.0, False), (0.35, 0, False), (0.70, 0, False), (1.0, 0, False)):
        if top:                                                     # the turned-up brim
            x, z = w + out_ * (1 - 0.86 * np.abs(s) ** 4), lo + B * z_ * (1 + 0.12 * np.abs(s) ** 3)
        else:                                                       # the crown, up to the ridge
            x, z = w * (1 - z_) ** 0.9, lo + (ridge - lo) * z_
        side.append(np.column_stack([x, L * s * (1.05 if top else 1.0), z]))
    rows = side + [p * [-1, 1, 1] for p in side[-2::-1]]
    g = G("notes")
    x, y, z = g.axes(g.local(at, tilt))
    face = g.axes(g.node("ShaderNodeNewGeometry").outputs["Normal"])[0]
    u = g.mul(y, g.mul(g.math("SIGN", face), 1 / 0.45))             # readable from either side
    ink = g.picture(os.path.join(mats.DECALS, "cast_notes.png"), g.add(u, 0.5), g.math("DIVIDE", g.add(z, 0.012), 0.275), "EXTEND")[0]
    fold = g.step(g.math("ABSOLUTE", y), 0.0045, 0.001)
    c = g.mix(ink, g.tone("#f1e6cd", 1.06), g.mul(fold, 0.6))
    blot = g.noise(16.0, 4, 0.6)
    c = g.tone(c, g.linear(blot, 0.3, 0.7, 0.88, 1.03))
    m = g.finish(c, 0.88, g.add(g.mul(blot, 0.7), g.mul(fold, -0.5)), 0.004, edge="#fffaf0", edge_width=0.012, edge_amount=0.6, dirt=0.45, dirt_width=0.045)
    o = grid(np.array(rows), m)
    warp(o, 0.0035, 9.0, 4)
    modifier(o, "SOLIDIFY", thickness=0.0085, offset=0, use_even_offset=True)
    outward(bake_modifiers(o))
    sharp(o, 32)
    return [move(o, at, tilt)]


def cord(P, radius, mat, sides=6):
    return tube([tuple(p) for p in P], radius, mat=mat, sides=sides, closed=True, steps=2)


EYE_SIDE = -1                                                       # the eye called eye_L in hamster.glb, left when you face it


@prop("patch_button", res=512, underside=True, views=((-20, 15), (0, 5), (-60, 25), (150, 40)))
def patch_button():
    s = EYE_SIDE
    eye = np.array([s * 0.094, -0.293, 0.041])
    n = np.array([s * 0.46, -0.88, 0.10])
    n /= np.linalg.norm(n)
    x, y, _ = frame(n)
    # a string all the way round, past the ear on the other side... of this one
    loop = [(s * 0.055, -0.300, 0.090), (s * 0.010, -0.262, 0.130), (-s * 0.030, -0.200, 0.162), (-s * 0.046, -0.130, 0.160), (-s * 0.040, -0.060, 0.130), (-s * 0.005, 0.000, 0.090),
            (s * 0.070, 0.022, 0.060), (s * 0.140, 0.005, 0.030), (s * 0.182, -0.050, 0.004), (s * 0.192, -0.120, -0.006), (s * 0.184, -0.195, 0.000), (s * 0.150, -0.262, 0.018)]
    P, _ = on_surface(body, loop, FUR + 0.004)
    out = [cord(P, 0.0085, scaled(6, yarn, "#4a3b5c", strand=9.0, dirt=0.3))]
    at = eye + n * 0.037
    horn = scaled(5, wood, "#7a4a30", along="x", rough=0.36, edge="#d79a63", edge_amount=0.6, dirt=0.4)
    R = 0.060
    b = lathe([(0.0, 0.004), (R * 0.62, 0.004, 0.01), (R * 0.74, 0.013, 0.006), (R * 0.94, 0.012, 0.008), (R, 0.002, 0.006), (R * 0.9, -0.010, 0.006), (0, -0.010)], mat=horn, steps=32, round=0.004)
    holes = [(q * 0.0165 * a, q * 0.0165 * b_) for q in (1,) for a in (1, -1) for b_ in (1, -1)]
    for h in holes:
        b = cut(b, lathe([(0, 0.03), (0.0072, 0.03), (0.0072, -0.03), (0, -0.03)], (*h, 0), horn, 10, 0))
    b = sharp(paint(b, horn), 40)
    M = Matrix((x, y, n)).transposed().to_4x4()
    b.data.transform(Matrix.Translation(at) @ M)
    out.append(b)
    rot_ = lambda p: at + p[0] * x + p[1] * y + p[2] * n
    red = scaled(6, yarn, "#c9466f", strand=8.0)
    for a, c in ((0, 3), (1, 2)):                                   # crossed thread
        p, q = holes[a], holes[c]
        out.append(tube([tuple(rot_((*p, -0.004))), tuple(rot_((p[0] * 0.75, p[1] * 0.75, 0.0095 + 0.002 * a))), tuple(rot_((q[0] * 0.75, q[1] * 0.75, 0.0095 + 0.002 * a))), tuple(rot_((*q, -0.004)))], 0.0052, mat=red, sides=6, steps=3))
    # a round of felt behind it covers the eye
    f = lambda P: np.minimum(body(P) - 0.006, sdf.sphere(P, eye, 0.034))
    f2 = lambda P: sdf.smin(body(P) - 0.004, sdf.sphere(P, eye + n * 0.004, 0.030), 0.04)
    out.append(applique(f2, eye + n * 0.028, n, circle(0.062, 24), 0.007, scaled(5, felt, "#3c3550", edge_amount=0.4), rings=(1.0, 0.985, 0.90, 0.5), sink=0.006))
    return out


def band(P, N, width, thick, mat, closed=True, taper=None):
    """Strip of felt along P, flat side facing N."""
    P, N = np.asarray(P, float), np.asarray(N, float)
    T = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    B = np.cross(N, T)
    B /= np.linalg.norm(B, axis=1, keepdims=True)
    N = np.cross(T, B)
    w, t = width / 2, thick / 2
    sec = [(-0.97, 1.0), (-0.45, 1.25), (0.45, 1.25), (0.97, 1.0), (1.08, 0.0), (0.97, -1.0), (-0.97, -1.0), (-1.08, 0.0)]
    k = np.ones(len(P)) if taper is None else np.asarray(taper)
    rows = np.array([P + B * (a * w * k)[:, None] + N * b * t for a, b in sec])
    o = grid(np.concatenate([rows, rows[:1]]) if closed else np.concatenate([rows, rows[:1]]).transpose(1, 0, 2)[:, :-1], mat, wrap=True, caps=(False, False) if closed else (True, True))
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(o.data)
    bm.free()
    return sharp(o, 60)


def spline(P, n, closed=False):
    """n even points along a smooth line through P (Catmull-Rom)."""
    P = np.asarray(P, float)
    Q = np.vstack([P[-1:], P, P[:2]]) if closed else np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:]):
        t = np.linspace(0, 1, 40, endpoint=False)[:, None]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.vstack(out + [P[:1] if closed else P[-1:]])
    k = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    s = np.linspace(0, k[-1], n, endpoint=not closed)
    return np.stack([np.interp(s, k, out[:, i]) for i in range(3)], 1)


@prop("scarf_felt", res=512, underside=True, views=((-25, 15), (0, 5), (-100, 25), (180, 50)))
def scarf_felt():
    red = scaled(5, felt, "#b23a55", edge_amount=0.45, dirt=0.45, dirt_width=0.12)
    s = -1
    half = [(0, 0.008, 0.10), (0.075, 0.000, 0.085), (0.140, -0.030, 0.045), (0.178, -0.065, -0.02), (0.182, -0.095, -0.09), (0.150, -0.150, -0.155), (0.080, -0.200, -0.190)]
    ring = half + [(0, -0.215, -0.198)] + [(-x, y, z) for x, y, z in half[:0:-1]]
    P, N = on_surface(body, spline(ring, 44, True), 0.022)
    P, N = smooth_ring(P, 3), smooth_ring(N, 6)
    out = [band(P, N, 0.088, 0.030, red)]
    # knot on the shoulder, one end down the front, one blown over the back
    k, kn = on_surface(body, [(s * 0.178, -0.060, -0.015)], 0.045)
    k, kn = k[0], kn[0]
    tail = lambda pts, off: on_surface(body, spline(pts, 9), off)
    ends = []
    for pts in ([(s * 0.180, -0.060, -0.02), (s * 0.182, 0.010, -0.015), (s * 0.176, 0.085, -0.045), (s * 0.186, 0.150, -0.085)],
                [(s * 0.180, -0.060, -0.02), (s * 0.196, -0.050, -0.085), (s * 0.200, -0.030, -0.150), (s * 0.205, -0.010, -0.200)]):
        p, n = tail(pts, 0.030)
        n = smooth_ring(n, 0)
        out.append(band(p, n, 0.074, 0.024, red, closed=False, taper=np.linspace(0.75, 1.12, 9)))
        t = p[-1] - p[-2]
        t /= np.linalg.norm(t)
        b = np.cross(n[-1], t)
        for q in np.linspace(-0.82, 0.82, 5):                       # fringe
            a = p[-1] + b * q * 0.040 - t * 0.004
            c = a + t * 0.040 + b * q * 0.008 + n[-1] * 0.002
            m = (a + c) / 2 + n[-1] * 0.003
            out.append(tube([tuple(a), tuple(m), tuple(c)], 0.0082, mat=red, sides=6, radii=[1, 1, 0.8], steps=1))
        # two cream stripes near the end
        for w in (0.72, 0.86):
            i = w * 8
            j = int(i)
            a = p[j] + (p[j + 1] - p[j]) * (i - j)
            e = 0.0365 * np.interp(i, range(9), np.linspace(0.75, 1.12, 9))
            out.append(thread(a - b * e + n[j] * 0.0145, a + b * e + n[j] * 0.0145, n[j], 0.0065, flat("#f0dcb4", 0.9)))
    x, y, _ = frame(kn)
    rows = []
    for u in np.linspace(-1, 1, 7):
        h = math.sqrt(max(0.0, 1 - (abs(u) ** 2.6))) * 0.9 + 0.1
        a = 2 * np.pi * np.arange(14) / 14
        rows.append([k + y * u * 0.052 + (x * math.cos(q) * 0.043 * h + kn * math.sin(q) * 0.030 * h) for q in a])
    kn_ = grid(rows, red, wrap=True, caps=(True, True))
    kn_.data.flip_normals()
    out.append(kn_)
    return out


@prop("crown_foil", res=512, underside=True)
def crown_foil():
    at, tilt = np.array([0.006, -0.150, 0.143]), (-9, 6, 0)
    g = G("foil")
    v1, v2 = (g.node("ShaderNodeTexVoronoi", Vector=g.pos, Scale=k) for k in (34.0, 75.0))
    a, b = (g.axes(v.outputs["Color"]) for v in (v1, v2))
    e = g.node("ShaderNodeTexVoronoi", {"feature": "DISTANCE_TO_EDGE"}, Vector=g.pos, Scale=34.0).outputs[0]
    crease = g.step(e, 0.10, 0.01)
    p = g.vm("SUBTRACT", g.pos, v1.outputs["Position"])
    tiltd = g.vm("DOT_PRODUCT", g.vm("SUBTRACT", v1.outputs["Color"], (0.5, 0.5, 0.5)), g.scaled(34.0))      # every facet leans its own way
    fine = g.vm("DOT_PRODUCT", g.vm("SUBTRACT", v2.outputs["Color"], (0.5, 0.5, 0.5)), g.scaled(75.0))
    tone = g.add(g.mul(a[0], 0.55), g.mul(b[1], 0.45))
    c = g.ramp(tone, [(0.15, "#98949f"), (0.50, "#cac5c3"), (0.85, "#f4efe4")])
    c = g.mix(c, "#fffaf0", g.mul(crease, 0.14))
    foil = g.finish(c, g.linear(b[2], 0, 1, 0.26, 0.42), g.add(g.mul(tiltd, 0.5), g.add(g.mul(fine, 0.16), g.mul(crease, 0.10))), 0.014, edge_amount=0, dirt=0.4, dirt_width=0.03, Metallic=0.8, Specular_IOR_Level=0.5)
    n, points = 60, 6
    R = smooth_ring(ring_on(at, tilt, 0.004, n), 10)
    up = rotated((0, 0, 1), tilt)
    ph = (np.arange(n) * points / n + 0.25) % 1                     # +0.25: a point in the middle of the front
    zig = 1 - np.abs(ph * 2 - 1)
    k_ = np.floor(np.arange(n) * points / n + 0.25).astype(int) % points
    r = np.random.default_rng(8)
    tall = (0.058 + 0.066 * zig * r.uniform(0.88, 1.10, points)[k_])
    rows = []
    for t in (0.0, 0.3, 0.6, 0.85, 1.0):
        q = R + up * (tall * t)[:, None] + (R - at) * (0.03 + 0.20 * t ** 1.5)
        q = q + r.normal(size=q.shape) * 0.0022 * (t > 0)
        rows.append(q)
    c_ = grid(rows, foil, wrap=True)
    modifier(c_, "SOLIDIFY", thickness=0.0085, offset=0)
    out = [sharp(outward(bake_modifiers(c_)), 50)]
    P = R + up * 0.006 + (R - at) * 0.03
    out.append(warp(hoop(P, 0.0145, foil, 7, up), 0.002, 20, 2))
    for j in range(points):                                         # rolled foil balls on the tips
        i = np.where(k_ == j)[0]
        i = i[np.argmax(tall[i])]
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.0135)
        o = bpy.context.object
        o.data.transform(Matrix.Translation(rows[-1][i] + up * 0.006))
        out.append(paint(warp(o, 0.0018, 40, j), foil))
        o.data.shade_smooth()
    # the jewel: a felt lozenge, sewn on with two stitches
    i = int(np.argmin(R[:, 1]))
    c0 = (rows[1][i] + rows[2][i]) / 2
    n_ = c0 - at - up * np.dot(c0 - at, up)
    n_ = n_ / np.linalg.norm(n_) * 0.98 + up * -0.12
    gem = soft_poly([(0, -0.036), (0.029, 0), (0, 0.036), (-0.029, 0)], 0.008, 4, 3)
    x, y, m = frame(n_)
    plane = lambda P: (np.asarray(P, float) - c0) @ m - 0.004
    out.append(applique(plane, c0, m, gem, 0.011, scaled(5, felt, "#c8447a", edge_amount=0.5, dirt=0.2), puff=0.6, sink=0.004))
    for d in (1, -1):
        out.append(thread(c0 + x * d * 0.010 + m * 0.019, c0 + x * d * 0.034 + m * 0.008, m, 0.0038, flat("#ffd9a0", 0.85)))
    return out


# --------------------------------------------------------------------------------------------------------------- the ball
@prop("ball_trim", res=512, underside=True, views=((0, 48), (35, 20), (90, 5), (0, 89)))
def ball_trim():
    # Whitish grey, because the game tints it in the player's colour.
    wood_ = scaled(6, painted, "#dedbd4", under="#b5afa6", wear=0.25, strokes=1.0, edge_amount=0.4, dirt=0.4)
    out = []
    for s in (1, -1):
        a = 2 * np.pi * np.arange(44) / 44
        rad = math.sqrt(0.516 ** 2 - 0.36 ** 2)
        P = np.column_stack([np.full(44, s * 0.36), rad * np.cos(a), rad * np.sin(a)])
        o = hoop(P, 0.018, wood_, 8, (1, 0, 0))
        uv = [(u * 0.055 + 3 * (j // 11) + 1 + 20 * (s > 0), v * 0.0142 + 1) for i in range(8) for j in range(44) for u, v in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))]
        out.append(outward(set_uv(o, uv)))
        b = lathe([(0, 0.022), (0.064, 0.022), (0.072, 0.026), (0.080, 0.034), (0.090, 0.037), (0.101, 0.034), (0.110, 0.025), (0.114, 0.012), (0.108, -0.022), (0, -0.022)], mat=wood_, steps=26, round=0)
        holes = [(0.030 * i, 0.030 * j) for i in (1, -1) for j in (1, -1)]
        for h in holes:
            b = cut(b, lathe([(0, 0.05), (0.0135, 0.05), (0.0135, 0.004), (0, 0.004)], (*h, 0), wood_, 8, 0))
        sharp(paint(b, wood_), 40)
        out.append(move(b, (s * 0.49, 0, 0), (0, 90 * s, 0)))
        for i, j in ((0, 3), (1, 2)):
            p, q = holes[i], holes[j]
            z = 0.026 + 0.006 * i
            o = tube([(*p, 0.004), (p[0] * 0.75, p[1] * 0.75, z), (q[0] * 0.75, q[1] * 0.75, z), (*q, 0.004)], 0.0085, mat=scaled(5, yarn, "#c9c4ba", strand=8.0), sides=6, steps=2)
            out.append(move(o, (s * 0.49, 0, 0), (0, 90 * s, 0)))
    keep_uv()
    return out
