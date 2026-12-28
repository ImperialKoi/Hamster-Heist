"""Looks at the room models closely, with the sky behind the window.  sh art/bl.sh art/room_look.py -- count | wall | corner"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_props as M
from blib import *


def count():
    M.load_all()
    for n in ("back_wall", "lamp_base", "music_box"):
        clear()
        L = [(sum(len(p.vertices) - 2 for p in o.data.polygons), i, o.name, o.data.materials[0].name) for i, o in enumerate(M.PROPS[n]["f"]())]
        print("COUNT", n, sum(l[0] for l in L), sorted(L, reverse=True)[:26])


def load(n, at=(0, 0, 0)):
    bpy.ops.import_scene.gltf(filepath=os.path.join(M.OUT, n + ".glb"))
    for o in bpy.context.selected_objects:
        o.location = at


def scene(sky="sky_night"):
    clear()
    load("back_wall", (0, 11, 0)), load("lamp_base", (-14.6, 8.7, 0)), load("music_box", (14.6, 8.7, 0)), load("desk_top")
    m = bpy.data.materials.new("sky")
    m.use_nodes = True
    nt = m.node_tree
    t, e = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeEmission")
    t.image = bpy.data.images.load(os.path.join(ROOT, "web", "assets", sky + ".webp"))
    nt.links.new(t.outputs[0], e.inputs[0]), nt.links.new(e.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
    me = bpy.data.meshes.new("sky")
    me.from_pydata([(-20, 25, -1), (20, 25, -1), (20, 25, 19), (-20, 25, 19)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = q
    me.materials.append(m)
    link(bpy.data.objects.new("sky", me))
    world("#5a6fae", 0.45)
    area_light((-12, 2, 14), (0, 0, 0), 5, 5200, "#ffcf8f")
    area_light((10, -26, 22), (0, 8, 4), 12, 7000, "#c9cdf5")
    area_light((8, 24, 16), (-2, -4, 0), 6, 6000, "#8fa8e8")


def shot(name, loc, to, fov, w=1000, h=600):
    c = camera(loc, to, fov)
    render(os.path.join(M.PREVIEW, "room_" + name + ".png"), w, h, 32)


if __name__ == "__main__":
    a = args()
    if "count" in a:
        count()
    if "wall" in a:
        scene()
        shot("title", (0, -24, 7), (0, 11, 6), 52)
        shot("play", (0, -22, 20), (0, 0, 0), 50)
    if "corner" in a:
        scene("sky_dawn")
        shot("lamp", (2, -7, 5), (-13, 9, 6), 48)
        shot("music", (9, 0, 5), (14.6, 9.2, 1.2), 34)
