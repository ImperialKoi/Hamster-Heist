"""Building blocks for props. Units: 1 = one ball. z is up, a prop's origin is the centre of its base (see maps/models.json).

Everything returns a Blender object with its material set. Bevels are part of the look: never leave a sharp edge.
"""
import bpy, bmesh, math
import numpy as np
from mathutils import Matrix, Vector
from blib import link


def _apply(o, mat, at=(0, 0, 0), rot=(0, 0, 0), smooth=True):
    """rot in degrees, applied x, then y, then z."""
    o.data.materials.clear()
    if mat:
        o.data.materials.append(mat)
    m = Matrix.Translation(at)
    for axis, a in zip("ZYX", (rot[2], rot[1], rot[0])):
        m = m @ Matrix.Rotation(math.radians(a), 4, axis)
    o.data.transform(m)
    if smooth:
        o.data.shade_smooth()
    return o


def from_bmesh(bm, name="part"):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me))


def modifier(o, kind, **k):
    m = o.modifiers.new(kind.lower(), kind)
    for a, v in k.items():
        setattr(m, a, v)
    return o


def bake_modifiers(o):
    """Applies all modifiers."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o.modifiers.clear()
    o.data = me
    return o


def bevel(o, width=0.06, segments=3, angle=35, flat=True):
    """Rounds every edge sharper than `angle`. Flat faces keep looking flat (hardened normals)."""
    o.data.shade_smooth()
    modifier(o, "BEVEL", width=width, segments=segments, limit_method="ANGLE", angle_limit=math.radians(angle), harden_normals=flat, use_clamp_overlap=True)
    return bake_modifiers(o)


def box(size, at=(0, 0, 0), mat=None, round=0.06, rot=(0, 0, 0), segments=3, cuts=0, wobble=0.0, seed=0):
    """Box centred on `at` with rounded edges. cuts + wobble: subdivided and slightly uneven, like something handmade."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    if cuts:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    o = from_bmesh(bm, "box")
    if wobble:
        warp(o, wobble, 0.6, seed)
    if round:
        bevel(o, round, segments)
    return _apply(o, mat, at, rot, smooth=False)


def warp(o, amount=0.02, scale=0.6, seed=0):
    """Pushes the vertices around by smooth noise: handmade things are never perfect."""
    v = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    r = np.random.default_rng(seed)
    d = np.zeros_like(v)
    for _ in range(5):
        k, ph = r.normal(size=(3, 3)) * scale * 2.2, r.uniform(0, 6.28, 3)
        d += np.sin(v @ k + ph) / 5 ** 0.5
    v += d * amount
    o.data.vertices.foreach_set("co", v.ravel())
    o.data.update()
    return o


def fillet(points, radius=0.06, steps=4, closed=False):
    """Rounds the corners of a 2D line. Points are (a, b) or (a, b, own radius)."""
    P, out, n = [tuple(p) for p in points], [], len(points)
    for i, p in enumerate(P):
        r = p[2] if len(p) > 2 else radius
        if (not closed and i in (0, n - 1)) or r <= 0:
            out.append((p[0], p[1]))
            continue
        a, b, c = np.array(P[i - 1][:2], float), np.array(p[:2], float), np.array(P[(i + 1) % n][:2], float)
        u, w = a - b, c - b
        lu, lw = np.linalg.norm(u), np.linalg.norm(w)
        u, w = u / lu, w / lw
        ang = math.acos(np.clip(u @ w, -1, 1))
        if ang > math.pi - 0.02:
            out.append((p[0], p[1]))
            continue
        t = min(r / math.tan(ang / 2), lu * 0.48, lw * 0.48)
        s, e = b + u * t, b + w * t
        for k in range(steps + 1):
            q = k / steps
            out.append(tuple((1 - q) ** 2 * s + 2 * q * (1 - q) * b + q * q * e))
    return out


def lathe(profile, at=(0, 0, 0), mat=None, steps=64, round=0.06, rot=(0, 0, 0), wobble=0.0, seed=0, arc=360, flat=False):
    """Turns a profile [(radius, z), ...] around z. List it so that the outside is on the left of the direction you go:
    for a solid that is from the top centre outwards and down to the bottom centre."""
    pts = fillet(profile, round, 4)
    bm = bmesh.new()
    rings = []
    full = arc >= 360
    m = steps if full else steps + 1
    for r, z in pts:
        if r < 1e-5:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(math.radians(arc) * k / steps), r * math.sin(math.radians(arc) * k / steps), z)) for k in range(m)])
    for a, b in zip(rings, rings[1:]):
        for k in range(steps):
            q = [a[k % len(a)], b[k % len(b)], b[(k + 1) % len(b)], a[(k + 1) % len(a)]]
            q = [v for i, v in enumerate(q) if v not in q[:i]]
            if len(q) > 2:
                bm.faces.new(q)
    o = from_bmesh(bm, "lathe")
    if wobble:
        warp(o, wobble, 0.6, seed)
    if flat:
        sharp(o, 35)
    return _apply(o, mat, at, rot)


def sharp(o, angle=35):
    """Smooth shading, but creases stay creases."""
    o.data.shade_smooth()
    bpy.context.view_layer.objects.active = o
    o.data.set_sharp_from_angle(angle=math.radians(angle))
    return o


def tube(points, radius=0.1, at=(0, 0, 0), mat=None, sides=12, rot=(0, 0, 0), smooth_path=True, closed=False, radii=None, steps=6):
    """Round bar along 3D points. radii: one radius factor per point."""
    cu = bpy.data.curves.new("tube", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps, cu.resolution_u = "3D", radius, max(1, sides // 4 - 1), True, steps
    if smooth_path:
        s = cu.splines.new("BEZIER")
        s.bezier_points.add(len(points) - 1)
        for i, (b, p) in enumerate(zip(s.bezier_points, points)):
            b.co, b.handle_left_type, b.handle_right_type = p, "AUTO", "AUTO"
            if radii:
                b.radius = radii[i]
    else:
        s = cu.splines.new("POLY")
        s.points.add(len(points) - 1)
        for i, (b, p) in enumerate(zip(s.points, points)):
            b.co = (*p, 1)
            if radii:
                b.radius = radii[i]
    s.use_cyclic_u = closed
    o = link(bpy.data.objects.new("tube", cu))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
    bpy.data.objects.remove(o)
    return _apply(link(bpy.data.objects.new("tube", me)), mat, at, rot)


def prism(outline, height, at=(0, 0, 0), mat=None, round=0.05, corner=0.0, rot=(0, 0, 0), segments=3):
    """Flat shape with a thickness: outline [(x, y), ...] counter-clockwise, from z = 0 to height, rounded edges."""
    pts = fillet(outline, corner, 6, closed=True) if corner else outline
    bm = bmesh.new()
    f = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in [p[:2] for p in pts]])
    f.normal_update()
    if f.normal.z > 0:
        f.normal_flip()
    top = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0, 0, height), verts=[v for v in top["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = from_bmesh(bm, "prism")
    if round:
        bevel(o, round, segments, 40)
    return _apply(o, mat, at, rot, smooth=False)


def circle(r, n=48, at=(0, 0)):
    return [(at[0] + r * math.cos(2 * math.pi * k / n), at[1] + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def rect(w, h, at=(0, 0)):
    return [(at[0] - w / 2, at[1] - h / 2), (at[0] + w / 2, at[1] - h / 2), (at[0] + w / 2, at[1] + h / 2), (at[0] - w / 2, at[1] + h / 2)]


def star(points, r1, r2, at=(0, 0), turn=90):
    return [(at[0] + (r1 if k % 2 == 0 else r2) * math.cos(math.radians(turn + 180 * k / points)), at[1] + (r1 if k % 2 == 0 else r2) * math.sin(math.radians(turn + 180 * k / points))) for k in range(points * 2)]


def cut(o, tool):
    """o with tool carved out. Bevel afterwards if the new edges show."""
    modifier(o, "BOOLEAN", operation="DIFFERENCE", object=tool, solver="EXACT")
    bake_modifiers(o)
    bpy.data.objects.remove(tool)
    return o


def move(o, at=(0, 0, 0), rot=(0, 0, 0)):
    m = Matrix.Translation(at)
    for axis, a in zip("ZYX", (rot[2], rot[1], rot[0])):
        m = m @ Matrix.Rotation(math.radians(a), 4, axis)
    o.data.transform(m)
    return o


def copy(o, at=(0, 0, 0), rot=(0, 0, 0), mat=None):
    c = link(bpy.data.objects.new(o.name, o.data.copy()))
    if mat:
        c.data.materials.clear()
        c.data.materials.append(mat)
    return move(c, at, rot)


def stitches(path, mat, length=0.16, gap=0.12, radius=0.022, z=0.012):
    """A row of thread stitches along a 2D path (list of points), lying on height z."""
    P = np.array(path, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s, total, out, t = np.concatenate([[0], np.cumsum(seg)]), seg.sum(), [], 0.0
    n = max(1, round(total / (length + gap)))
    pitch = total / n
    at = lambda d: np.array([np.interp(d, s, P[:, 0]), np.interp(d, s, P[:, 1])])
    for k in range(n):
        a, b = at(pitch * k + gap / 2), at(pitch * (k + 1) - gap / 2)
        m = (a + b) / 2
        out.append(tube([(*a, z - radius), (*m, z), (*b, z - radius)], radius, mat=mat, sides=8, steps=2))
    return out
