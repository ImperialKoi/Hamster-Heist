"""Shared Blender helpers: clean scene, materials, studio lighting, preview renders. Import from scripts run with
   blender.exe -b --factory-startup --python art/<script>.py -- <args>
"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector

ART = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(ART)
BUILD = os.path.join(ART, "build")


def args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def srgb(h):
    """'#rrggbb' -> linear RGBA"""
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    try:
        bpy.ops.preferences.addon_enable(module="cycles")
    except Exception:
        pass
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    return sc


def link(o):
    bpy.context.scene.collection.objects.link(o)
    return o


def mesh_obj(name, v, t, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in np.asarray(v, float)], [], [tuple(int(i) for i in f) for f in t])
    me.validate()
    if smooth:
        me.shade_smooth()
    return link(bpy.data.objects.new(name, me))


def set_colors(o, rgba, name="Col"):
    """Per-vertex linear colours, shape (n, 3 or 4)."""
    rgba = np.asarray(rgba, np.float32)
    if rgba.shape[1] == 3:
        rgba = np.column_stack([rgba, np.ones(len(rgba), np.float32)])
    a = o.data.color_attributes.new(name, "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", rgba.ravel())


def material(name, color="#cccccc", rough=0.5, metal=0.0, vcol=None, **inputs):
    """Principled material. Extra inputs by socket name with _ for spaces, e.g. Coat_Weight=0.5."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = srgb(color) if isinstance(color, str) else color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    for k, v in inputs.items():
        b.inputs[k.replace("_", " ")].default_value = v
    if vcol:
        a = nt.nodes.new("ShaderNodeVertexColor")
        a.layer_name = vcol
        nt.links.new(a.outputs["Color"], b.inputs["Base Color"])
    return m


def area_light(loc, target, size, power, color="#ffffff"):
    l = bpy.data.lights.new("area", "AREA")
    l.size, l.energy, l.color = size, power, srgb(color)[:3]
    o = link(bpy.data.objects.new("area", l))
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def world(color="#8090a8", strength=0.4):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = srgb(color)
    bg.inputs[1].default_value = strength


def studio(scale=1.0, floor_z=0.0, floor="#b9b4aa"):
    """Neutral three-light setup on a floor, sized to an object about `scale` across."""
    s = scale
    world()
    area_light((-2.2 * s, -2.6 * s, 3.0 * s), (0, 0, 0), 1.6 * s, 160 * s * s, "#ffe2bd")
    area_light((2.8 * s, -1.2 * s, 1.4 * s), (0, 0, 0), 2.0 * s, 45 * s * s, "#bcd2ff")
    area_light((0.6 * s, 3.0 * s, 2.4 * s), (0, 0, 0), 1.2 * s, 110 * s * s, "#ffffff")
    if floor:
        bpy.ops.mesh.primitive_plane_add(size=40 * s, location=(0, 0, floor_z))
        bpy.context.object.data.materials.append(material("floor", floor, 0.8))


def camera(loc, target, fov=30):
    c = bpy.data.cameras.new("cam")
    c.angle = math.radians(fov)
    o = link(bpy.data.objects.new("cam", c))
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o
    return o


def render(path, w=560, h=480, samples=40):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.resolution_percentage = 100
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)


def turnaround(path, target, dist, views=((35, 18), (90, 10), (0, 12), (200, 25)), fov=28, w=440, h=420, samples=32):
    """Render several views (azimuth from the front, elevation, in degrees) into one contact sheet."""
    tiles = []
    for i, (az, el) in enumerate(views):
        a, e = math.radians(az), math.radians(el)
        loc = (target[0] + dist * math.sin(a) * math.cos(e), target[1] - dist * math.cos(a) * math.cos(e), target[2] + dist * math.sin(e))
        cam = camera(loc, target, fov)
        p = f"{path}.{i}.png"
        render(p, w, h, samples)
        bpy.data.objects.remove(cam)
        im = bpy.data.images.load(p)
        px = np.empty(len(im.pixels), np.float32)
        im.pixels.foreach_get(px)
        tiles.append(px.reshape(h, w, 4))
        bpy.data.images.remove(im)
        os.remove(p)
    cols = 2 if len(tiles) == 4 else len(tiles)
    rows = [np.concatenate(tiles[r:r + cols], 1) for r in range(0, len(tiles), cols)]
    sheet = np.concatenate(rows[::-1], 0)
    out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0])
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw = os.path.abspath(path)
    out.file_format = "PNG"
    out.save()
    print("PREVIEW", path)
