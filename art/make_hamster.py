"""Builds web/assets/hamster.glb from the sculpt.

Clean quad mesh, "stuffed" morph target (full cheeks), separate legs, ears, eyes and nose so the game can animate them.
Coat colours are not baked in: the _MASK attribute stores where each colour goes (r = light belly and face, g = dark back
stripe, b = bare pink skin, a = fur length), so every rival can wear a different coat.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blib import *
import hamster_shape as H
from sdf import project, gradient

ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
sc = clear()
D = np.load(os.path.join(BUILD, "hamster_shape.npz"))


def verts(me):
    v = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", v)
    return v.reshape(-1, 3).astype(float)


def quads(o, faces, scale=100.0):
    """Even quad topology with QuadriFlow. It fails on tiny meshes (with a misleading "not manifold"), so work enlarged."""
    o.data.vertices.foreach_set("co", (verts(o.data) * scale).astype(np.float32).ravel())
    bpy.context.view_layer.objects.active = o
    for x in bpy.context.selected_objects:
        x.select_set(False)
    o.select_set(True)
    r = bpy.ops.object.quadriflow_remesh(target_faces=faces, use_mesh_symmetry=False, use_preserve_sharp=False, seed=1)
    assert "FINISHED" in r, o.name
    o.data.vertices.foreach_set("co", (verts(o.data) / scale).astype(np.float32).ravel())
    print("quads", o.name, len(o.data.polygons))


def fur_mask(v):
    x, y, z = v.T
    belly = ss(-0.13, -0.21, z + 0.07 * ss(0.0, 0.3, y))
    muzzle = ss(-0.235, -0.280, y) * ss(0.045, 0.0, z)
    blaze = ss(0.040, 0.012, np.abs(x)) * ss(-0.16, -0.24, y) * ss(0.17, 0.10, z)
    cheek = ss(-0.005, -0.055, z) * ss(-0.10, -0.20, y)
    light = np.maximum.reduce([belly, muzzle, blaze, cheek])
    stripe = ss(0.060, 0.0, np.abs(x)) * ss(-0.02, 0.10, z) * ss(-0.12, 0.05, y)
    face = np.linalg.norm(v - [0, -0.36, -0.02], axis=1)
    length = 0.35 + 0.65 * ss(0.03, 0.16, face)                       # short on the nose, long on the back
    for s in (1, -1):                                                 # none under the eyes
        length *= 0.15 + 0.85 * ss(0.030, 0.055, np.linalg.norm(v - [s * 0.094, -0.293, 0.041], axis=1))
    return np.column_stack([light, stripe, np.zeros(len(v)), length])


def add_mask(o, m):
    a = o.data.attributes.new("_MASK", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.asarray(m, np.float32).ravel())


fur, skin, eye, nose, whisk = (material(n) for n in ("fur", "skin", "eye", "nose", "whisker"))

# body: remesh one half's worth of detail, snap back to the sculpt, then find the stuffed positions
o = mesh_obj("body", D["body_v"], D["body_t"])
quads(o, 5200)
f0 = lambda P: H.body(P, 0.0)
v = project(f0, verts(o.data), steps=4)
o.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
full = v.copy()
for s in np.linspace(0.05, 1.0, 20):
    full = project(lambda P: H.body(P, s), full, steps=3)
o.shape_key_add(name="Basis")
k = o.shape_key_add(name="stuffed")
k.data.foreach_set("co", full.astype(np.float32).ravel())
k.value = 0
add_mask(o, fur_mask(v))
o.data.shade_smooth()
o.data.materials.append(fur)

SHOULDER, HIP, EAR = np.array([0.098, -0.130, -0.290]), np.array([0.150, 0.150, -0.320]), np.array([0.132, -0.088, 0.130])
for side, tag in ((1, "R"), (-1, "L")):
    m = np.array([side, 1, 1.0])
    for part, faces, f, pivot, mat in (("ear", 420, H.ear, EAR, fur), ("front", 420, H.front_leg, SHOULDER, skin), ("hind", 520, H.hind_leg, HIP, skin)):
        p = mesh_obj(f"{part}_{tag}", D[part + "_v"], D[part + "_t"])
        quads(p, faces)
        pv = project(f, verts(p.data), steps=4)
        if part == "ear":
            q = (pv - EAR) @ H.rot(-20, 34, 24)
            inner = ss(0.006, 0.002, np.abs(H.ellipsoid(q, (0.002, -0.021, 0.022), (0.041, 0.019, 0.044))))
            mask = np.column_stack([np.zeros(len(pv)), np.zeros(len(pv)), inner, 0.32 * (1 - inner)])
        else:
            mask = np.column_stack([np.zeros(len(pv)), np.zeros(len(pv)), np.ones(len(pv)), np.zeros(len(pv))])
        p.data.vertices.foreach_set("co", ((pv - pivot) * m).astype(np.float32).ravel())
        if side < 0:
            p.data.flip_normals()
        p.location = pivot * m
        add_mask(p, mask)
        p.data.shade_smooth()
        p.data.materials.append(mat)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=0.0315, location=(side * 0.094, -0.293, 0.041))
    e = bpy.context.object
    e.name, e.scale = f"eye_{tag}", (0.95, 0.75, 1.08)
    e.data.shade_smooth()
    e.data.materials.append(eye)
bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=0.0135, location=(0, -0.353, -0.011))
n = bpy.context.object
n.name, n.scale = "nose", (1.25, 0.8, 0.9)
n.data.shade_smooth()
n.data.materials.append(nose)

cu = bpy.data.curves.new("whiskers", "CURVE")
cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.0011, 0
for side in (1, -1):
    for i in range(4):
        a, L = math.radians(-14 + 13 * i), 0.17 - 0.012 * abs(i - 1.5)
        sp = cu.splines.new("POLY")
        sp.points.add(6)
        for j in range(7):
            u = j / 6
            sp.points[j].co = (side * (0.045 + L * u), -0.330 + 0.10 * u * u + 0.004 * i, -0.034 + L * u * math.sin(a) - 0.035 * u * u, 1)
            sp.points[j].radius = 1 - 0.8 * u
w = link(bpy.data.objects.new("whiskers", cu))
for x in bpy.context.selected_objects:
    x.select_set(False)
w.select_set(True)
bpy.context.view_layer.objects.active = w
bpy.ops.object.convert(target="MESH")
bpy.context.object.data.materials.append(whisk)

out = os.path.join(ROOT, "web", "assets", "hamster.glb")
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_attributes=True, export_vertex_color="NONE", export_morph=True, export_morph_normal=True, export_yup=True, export_apply=False,
                          export_texcoords=False, export_animations=False, export_materials="EXPORT")
print("TRIS", {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in sc.objects if o.type == "MESH"})
print("SAVED", out, os.path.getsize(out) // 1024, "KB")
