import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blib import *

clear()
D = np.load(os.path.join(BUILD, "hamster_shape.npz"))
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
mix = lambda a, b, t: a * (1 - t[:, None]) + b * t[:, None]
C = lambda h: np.array(srgb(h)[:3])
ORANGE, CREAM, DARK, PINK = C("#d98a3d"), C("#fbf1df"), C("#a85f24"), C("#eba39a")


def fur(v):
    x, y, z = v.T
    c = np.tile(ORANGE, (len(v), 1))
    c = mix(c, DARK, ss(0.055, 0.0, np.abs(x)) * ss(-0.02, 0.10, z) * ss(-0.12, 0.05, y) * 0.65)          # stripe along the back
    belly = ss(-0.13, -0.21, z + 0.07 * ss(0.0, 0.3, y))
    muzzle = ss(-0.235, -0.280, y) * ss(0.045, 0.0, z)
    blaze = ss(0.040, 0.012, np.abs(x)) * ss(-0.16, -0.24, y) * ss(0.17, 0.10, z)
    cheek = ss(-0.005, -0.055, z) * ss(-0.10, -0.20, y)
    return mix(c, CREAM, np.maximum.reduce([belly, muzzle, blaze, cheek]))


furm = material("fur", vcol="Col", rough=0.95, Sheen_Weight=0.6, Sheen_Roughness=0.4)
skin = material("skin", "#eba39a", 0.55, Subsurface_Weight=0.2, Subsurface_Radius=(0.02, 0.008, 0.005))
eye = material("eye", "#0b0706", 0.05, Coat_Weight=1.0)
whisk = material("whisker", "#fffaf0", 0.4)
nose = material("nose", "#d9776f", 0.35)


def hamster(dx, full):
    parts = []
    v = D["body_full"] if full else D["body_v"]
    b = mesh_obj("body", v, D["body_t"]); set_colors(b, fur(v)); b.data.materials.append(furm); parts.append(b)
    for s in (1, -1):
        for k, m in (("ear", None), ("front", skin), ("hind", skin)):
            v = D[k + "_v"] * [s, 1, 1]
            t = D[k + "_t"] if s > 0 else D[k + "_t"][:, ::-1]
            o = mesh_obj(k, v, t); parts.append(o)
            if k == "ear":
                n = np.array([0.0, -1, 0]); inner = np.where(D["ear_in"], 1.0, 0.0)
                set_colors(o, mix(np.tile(ORANGE, (len(v), 1)), PINK, inner)); o.data.materials.append(furm)
            else:
                o.data.materials.append(m)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.0315, location=(s * 0.094, -0.293, 0.041))
        e = bpy.context.object; e.scale = (0.95, 0.75, 1.08); e.data.shade_smooth(); e.data.materials.append(eye); parts.append(e)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.0135, location=(0, -0.353, -0.011))
    e = bpy.context.object; e.scale = (1.25, 0.8, 0.9); e.data.shade_smooth(); e.data.materials.append(nose); parts.append(e)
    for s_ in (1, -1):  # whiskers
        for k in range(4):
            a = np.radians(-14 + 13 * k)
            cu = bpy.data.curves.new("whisker", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.0011; cu.bevel_resolution = 1
            sp = cu.splines.new("POLY"); sp.points.add(7)
            for i in range(8):
                u = i / 7; L = 0.17 - 0.012 * abs(k - 1.5)
                sp.points[i].co = (s_ * (0.045 + L * u), -0.330 + 0.10 * u * u + 0.004 * k, -0.034 + L * u * np.sin(a) - 0.035 * u * u, 1); sp.points[i].radius = 1 - 0.8 * u
            o = link(bpy.data.objects.new("whisker", cu)); cu.materials.append(whisk); parts.append(o)
    for o in parts:
        o.location.x += dx


hamster(-0.36, False)
hamster(0.36, True)
studio(0.9, floor_z=-0.402)
turnaround(os.path.join(BUILD, "preview_hamster.png"), (0, -0.03, -0.12), 3.0, fov=24, w=620, h=420, samples=24)
