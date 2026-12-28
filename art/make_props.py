"""Builds props: runs their modelling function, bakes the materials into textures, exports web/assets/props/<name>.glb
and renders the finished file from four sides to art/build/preview/<name>.png.

    tools/blender/blender.exe -b --factory-startup -t 6 --python art/make_props.py -- mug flowerpot [--fast] [--no-preview]
    ... -- all            everything, ... -- list   the names

Props are functions in art/props/*.py marked with @prop("name"). They get nothing and return a list of objects.
"""
import sys, os, time, json, glob, importlib.util
import bmesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blib import *
import shapes

PROPS = {}
OUT = os.path.join(ROOT, "web", "assets", "props")
PREVIEW = os.path.join(BUILD, "preview")
MODELS = json.load(open(os.path.join(ROOT, "maps", "models.json"), encoding="utf8"))


def prop(name, res=1024, samples=16, views=None, zoom=1.0, ground=False, check=True, underside=False):
    """res: texture size. ground: a big flat thing to play on, whose top gets most of the texture. check: compare with the
    collision shape in maps/models.json. underside: keep faces that lie on the ground (nobody can see them)."""
    def deco(f):
        PROPS[name] = dict(f=f, res=res, samples=samples, views=views, zoom=zoom, ground=ground, check=check, underside=underside)
        return f
    return deco


def only(o):
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def merged(objs, name):
    """One mesh in prop space: material grain, collision and light map all rely on that."""
    for o in objs:
        shapes.bake_modifiers(o)
        o.data.transform(o.matrix_world)
        o.matrix_world.identity()
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    for x in list(bpy.context.selected_objects):
        if x not in objs:
            x.select_set(False)
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.object
    o.name = o.data.name = name
    return o


def unwrap(o, res):
    me = o.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")
    only(o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, area_weight=0.2, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=max(6.0 / res, 0.006), shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")


def unwrap_ground(o, share=0.84):
    """The top, seen from above, fills the lower part of the texture. Everything steep goes into the strip above it."""
    me = o.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    me.uv_layers.new(name="UVMap")
    n = np.empty(len(me.polygons) * 3, np.float32)
    me.polygons.foreach_get("normal", n)
    n = n.reshape(-1, 3)
    top = n[:, 2] > 0.35
    only(o)
    me.polygons.foreach_set("select", ~top)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    of = np.empty(len(me.loops), np.int32)
    for p in me.polygons:
        of[p.loop_start:p.loop_start + p.loop_total] = p.index
    lo, hi, m = co.min(0), co.max(0), 0.004
    flat = top[of]
    uv[~flat] = np.column_stack([uv[~flat, 0], share + 0.008 + uv[~flat, 1] * (1 - share - 0.012)])
    q = (co[vi][:, :2] - lo[:2]) / (hi - lo)[:2]
    uv[flat] = (m + q * [1 - 2 * m, share - 2 * m])[flat]
    me.uv_layers[0].data.foreach_set("uv", uv.astype(np.float32).ravel())


def bake_image(o, kind, res, samples, socket=None):
    """Bakes normals, or one input of the Principled shaders (as light, so it arrives untouched)."""
    sc = bpy.context.scene
    img = bpy.data.images.new("bake", res, res, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "sRGB" if socket == "Base Color" else "Non-Color"
    undo = []
    for m in {s.material for s in o.material_slots}:
        nt = m.node_tree
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        nt.nodes.active = t
        extra = [t]
        if socket:
            b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            e = nt.nodes.new("ShaderNodeEmission")
            src = b.inputs[socket]
            if src.links:
                nt.links.new(src.links[0].from_socket, e.inputs[0])
            else:
                v = src.default_value
                e.inputs[0].default_value = tuple(v) if socket == "Base Color" else (v, v, v, 1)
            nt.links.new(e.outputs[0], out.inputs["Surface"])
            extra.append(e)
            undo.append((nt, b, out, extra))
        else:
            undo.append((nt, None, None, extra))
    only(o)
    sc.cycles.samples = samples
    sc.cycles.use_denoising = False
    sc.render.bake.margin = max(4, res // 128)
    sc.render.bake.margin_type = "EXTEND"
    bpy.ops.object.bake(type=kind)
    for nt, b, out, extra in undo:
        for n in extra:
            nt.nodes.remove(n)
        if b:
            nt.links.new(b.outputs[0], out.inputs["Surface"])
    a = np.empty(res * res * 4, np.float32)
    img.pixels.foreach_get(a)
    bpy.data.images.remove(img)
    return a.reshape(res, res, 4)


def new_image(name, a, color):
    img = bpy.data.images.new(name, a.shape[1], a.shape[0], alpha=False)
    img.colorspace_settings.name = "sRGB" if color else "Non-Color"
    a = a.copy()
    a[..., 3] = 1
    img.pixels.foreach_set(a.astype(np.float32).ravel())
    img.pack()
    return img


def baked_material(name, color, orm, normal):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def tex(img):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        return t
    nt.links.new(tex(color).outputs[0], b.inputs["Base Color"])
    s = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex(orm).outputs[0], s.inputs[0])
    nt.links.new(s.outputs[1], b.inputs["Roughness"])
    nt.links.new(s.outputs[2], b.inputs["Metallic"])
    n = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex(normal).outputs[0], n.inputs["Color"])
    nt.links.new(n.outputs[0], b.inputs["Normal"])
    return m


# ---- does the model fit its collision shape?
def rot3(deg):
    x, y, z = (math.radians(a) for a in deg)
    X = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    Y = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    Z = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return Z @ Y @ X


def solid_distance(P, solids):
    """Signed distance of points to the collision shape, negative inside."""
    best = np.full(len(P), 1e9)
    for s in solids:
        q, r, k = P - np.array(s.get("pos", [0, 0, 0]), float), s.get("round", 0.06), s["kind"]
        if k == "box":
            h = np.array(s["size"], float) / 2
            r = min(r, h.min() * 0.95)
            d = np.abs(q @ rot3(s.get("rot", [0, 0, 0]))) - (h - r)
        elif k == "cyl":
            r = min(r, s["height"] / 2 * 0.95, s["radius"] * 0.95)
            d = np.column_stack([np.hypot(q[:, 0], q[:, 1]) - (s["radius"] - r), np.full(len(q), -9.0), np.abs(q[:, 2]) - (s["height"] / 2 - r)])
        elif k == "ball":
            best = np.minimum(best, np.linalg.norm(q, axis=1) - s["radius"])
            continue
        elif k == "cap":
            ab = np.array(s["end"], float) - np.array(s["pos"], float)
            t = np.clip(q @ ab / (ab @ ab), 0, 1)
            best = np.minimum(best, np.linalg.norm(q - t[:, None] * ab, axis=1) - s["radius"])
            continue
        else:
            raise ValueError(k)
        best = np.minimum(best, np.linalg.norm(np.maximum(d, 0), axis=1) + np.minimum(d.max(1), 0) - r)
    return best


def fit_report(o, name):
    """Points spread over the model compared with the collision shape: how far it sticks out, and where it falls short."""
    solids = MODELS.get(name, {}).get("solid")
    if not solids:
        return "no collision shape"
    me = o.data
    me.calc_loop_triangles()
    v = np.array([x.co[:] for x in me.vertices])
    t = np.array([x.vertices[:] for x in me.loop_triangles])
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    r = np.random.default_rng(0)
    k = r.choice(len(t), 30000, p=area / area.sum())
    u, w = r.random(30000), r.random(30000)
    u, w = np.where(u + w > 1, 1 - u, u), np.where(u + w > 1, 1 - w, w)
    P = a[k] + (b - a)[k] * u[:, None] + (c - a)[k] * w[:, None]
    d = solid_distance(P, solids)
    lo, hi = v.min(0), v.max(0)
    # And the other way round: points on the collision surface that have no model surface near them
    Q = lo - 0.3 + r.random((60000, 3)) * (hi - lo + 0.6)
    dq = solid_distance(Q, solids)
    Q = Q[np.abs(dq) < 0.04]
    Q = Q[Q[:, 2] > lo[2] + 0.1][:3000]
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons([tuple(p) for p in v], [tuple(int(i) for i in q) for q in t])
    gap = np.array([tree.find_nearest(q)[3] for q in Q]) if len(Q) else np.zeros(1)
    worst = P[d.argmax()]
    return f"sticks out {max(0, d.max()):.2f} at ({worst[0]:.1f}, {worst[1]:.1f}, {worst[2]:.1f}), {100 * (d > 0.06).mean():.0f}% of the surface by more than 0.06; {100 * (gap > 0.15).mean():.0f}% of the collision surface has no model near it"


def preview(name, conf):
    """Renders the exported file, not the source: what you see is what the game gets."""
    clear()
    bpy.ops.import_scene.gltf(filepath=os.path.join(OUT, name + ".glb"))
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    P = np.array([o.matrix_world @ v.co for o in objs for v in o.data.vertices])
    lo, hi = P.min(0), P.max(0)
    size, mid = np.linalg.norm(hi - lo), (lo + hi) / 2
    s = size * 0.6
    world("#5a6fae", 0.35)
    area_light(mid + np.array([-1.6, 1.0, 2.0]) * s * 1.6, mid, 0.9 * s, 420 * s * s, "#ffcf8f")
    area_light(mid + np.array([1.4, 1.8, 1.3]) * s * 1.6, mid, 1.6 * s, 90 * s * s, "#8fa8e8")
    area_light(mid + np.array([0.3, -2.4, 1.4]) * s * 1.6, mid, 2.4 * s, 120 * s * s, "#ffe9d0")
    bpy.ops.mesh.primitive_plane_add(size=60 * s, location=(mid[0], mid[1], lo[2] - 0.005))
    bpy.context.object.data.materials.append(material("floor", "#55506a", 0.9))
    views = conf["views"] or ((0, 48), (35, 28), (140, 30), (0, 86))
    turnaround(os.path.join(PREVIEW, name + ".png"), mid, size * 2.05 / conf["zoom"], views, fov=28, w=520, h=440, samples=24)


def build(name, fast=False, show=True):
    conf, t0 = PROPS[name], time.time()
    clear()
    o = merged(conf["f"](), name)
    if not conf["underside"]:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        z = min(v.co.z for v in bm.verts)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < -0.95 and f.calc_center_median().z < z + 0.04], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
    res = conf["res"] // 2 if fast else conf["res"]
    unwrap_ground(o) if conf["ground"] else unwrap(o, res)
    n = 8 if fast else conf["samples"]
    color = bake_image(o, "EMIT", res, n, "Base Color")
    rough = bake_image(o, "EMIT", res, n, "Roughness")
    metal = bake_image(o, "EMIT", res, 4, "Metallic")
    normal = bake_image(o, "NORMAL", res, n)
    orm = np.stack([np.ones_like(rough[..., 0]), rough[..., 0], metal[..., 0], np.ones_like(rough[..., 0])], -1)
    m = baked_material(name, new_image(name + "_color", color, True), new_image(name + "_orm", orm, False), new_image(name + "_normal", normal, False))
    o.data.materials.clear()
    o.data.materials.append(m)
    o.data.polygons.foreach_set("material_index", np.zeros(len(o.data.polygons), np.int32))
    for l in list(o.data.color_attributes):
        o.data.color_attributes.remove(l)
    fit = fit_report(o, name) if conf["check"] else "not checked"
    tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
    only(o)
    os.makedirs(OUT, exist_ok=True), os.makedirs(PREVIEW, exist_ok=True)
    path = os.path.join(OUT, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False, export_texcoords=True, export_normals=True, export_tangents=False,
                              export_animations=False, export_materials="EXPORT", export_image_format="WEBP", export_image_quality=88, export_vertex_color="NONE")
    kb = os.path.getsize(path) // 1024
    if show:
        preview(name, conf)
    print(f"PROP {name}: {tris} triangles, {kb} KB, {time.time() - t0:.0f} s; {fit}", flush=True)


def load_all():
    for f in sorted(glob.glob(os.path.join(ART, "props", "*.py"))):
        spec = importlib.util.spec_from_file_location("props_" + os.path.basename(f)[:-3], f)
        mod = importlib.util.module_from_spec(spec)
        mod.prop = prop
        spec.loader.exec_module(mod)


if __name__ == "__main__":
    a = args()
    names = [x for x in a if not x.startswith("--")]
    load_all()
    if names == ["list"]:
        print("PROPS", *sorted(PROPS))
    else:
        if names == ["all"]:
            names = sorted(PROPS)
        for n in names:
            build(n, "--fast" in a, "--no-preview" not in a)
