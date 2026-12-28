"""Puts a map together from the finished props and bakes its light.

    sh art/bl.sh art/bake_map.py -- desk [--fast] [--render] [--spp 64]

Writes web/assets/maps/<map>.json (where everything stands and which part of the light map belongs to it) and two pictures:
  <map>_a.webp   RGB  lamp light that bounced around, square root encoded
  <map>_b.webp   R    how much of the lamp each spot sees (soft shadows; the game computes the lamp itself, so bumps react)
                 G    soft light from the window and the dark room
                 B    the beam through the window: faint moonlight at night, sunrise at the end
The game tints G and B, so one bake covers the whole night. Everything that moves gets real-time shadows on top.
"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "maps"))
from blib import *
import shapes
import build_maps
from mathutils import Matrix

OUT = os.path.join(ROOT, "web", "assets", "maps")
PROPS = os.path.join(ROOT, "web", "assets", "props")
GROUND = {"desk_top", "cutting_board", "tray", "shelf_board", "game_board", "sill", "tin_lid"}
WEIGHT = {"back_wall": 0.30, "desk_top": 0.85, "stool": 0.35, "post": 0.35}       # texels per unit, relative

# The lamp stands behind the left corner of the play area, high up. Powers in watts; the game uses the same numbers.
LAMP = dict(pos=(-9.0, 10.0, 19.0), target=(1.0, -2.0, 0.0), color="#ffcf8f", power=26000.0, angle=100.0, blend=0.55, size=1.3)
WINDOW = dict(x=(-9.0, 9.0), z=(2.6, 13.0), y=11.0)
BEAM = (-0.42, -1.0, -0.56)
LAMPS = {"sill": dict(LAMP, pos=(-8.5, 2.2, 18.0), target=(0.5, -1.0, 0.0), power=25000.0)}  # this map ends at the wall, the lamp has to stay inside
# What the small boards stand on: decoration only, the game does not know about it. (0, 0) = below the middle
BELOW = {"board": [("stool", 0, 0, -0.80)], "tray": [("stool", 0, 0, -0.81)], "nutball": [("stool", 0, 0, -0.81)], "tin": [("stool", 0, 0, -0.81)],
         "coasters": [("post", x, y, -0.36) for x, y in ((0, 0), (8, 0), (-8, 0), (4.6, 5.8), (-4.6, 5.8), (4.6, -5.8), (-4.6, -5.8))]}
LIFT = {"ruler_plank": 0.07}                          # lies on top of felt and boards instead of exactly level with them


def placeholder(name, solids):
    """Stand-in for a prop that is not modelled yet: its collision shape."""
    m = material("todo_" + name, "#8d86a3", 0.8)
    out = []
    for s in solids:
        k, at, r = s["kind"], s.get("pos", [0, 0, 0]), s.get("round", 0.06)
        if k == "box":
            out.append(shapes.box(s["size"], at, m, max(0.02, min(r, 0.12))))
        elif k == "cyl":
            h = s["height"] / 2
            out.append(shapes.lathe([(0, h), (s["radius"], h), (s["radius"], -h), (0, -h)], at, m, 48, r))
        elif k == "ball":
            out.append(shapes.lathe([(s["radius"] * math.sin(a), s["radius"] * math.cos(a)) for a in np.linspace(0, math.pi, 20)], at, m, 32, 0))
        elif k == "cap":
            out.append(shapes.tube([at, s["end"]], s["radius"], mat=m, smooth_path=False))
    for o in out[1:]:
        o.select_set(True)
    out[0].select_set(True)
    bpy.context.view_layer.objects.active = out[0]
    if len(out) > 1:
        bpy.ops.object.join()
    o = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.01)
    bpy.ops.object.mode_set(mode="OBJECT")
    o.data.uv_layers[0].name = "UVMap"
    return o


def template(name, models):
    path = os.path.join(PROPS, name + ".glb")
    for x in bpy.context.selected_objects:
        x.select_set(False)
    if os.path.exists(path):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=path)
        o = next(x for x in bpy.data.objects if x not in old and x.type == "MESH")
        o.data.transform(o.matrix_world)
        o.matrix_world.identity()
        for x in set(bpy.data.objects) - old - {o}:
            bpy.data.objects.remove(x)
        found = True
    else:
        o, found = placeholder(name, models[name]["solid"]), False
    me = o.data
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3)
    uv = np.empty(len(me.loops) * 2); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    li = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("loops", li)
    vi = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("vertices", vi)
    p, q = v[vi].reshape(-1, 3, 3), uv[li].reshape(-1, 3, 2)
    area = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum() / 2
    e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
    uv_area = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() / 2
    size = v.max(0) - v.min(0)
    if name in GROUND and found:
        shape = (size[0], size[1] / 0.84)              # see unwrap_ground in make_props.py
    else:
        shape = (math.sqrt(area / uv_area),) * 2
    bpy.context.scene.collection.objects.unlink(o) if o.name in bpy.context.scene.collection.objects else None
    return dict(mesh=me, shape=shape, area=area, found=found)


def pack(sizes, R, gap=4):
    """Shelf packing. sizes in pixels -> positions, or None when it does not fit."""
    order = sorted(range(len(sizes)), key=lambda i: -sizes[i][1])
    pos, x, y, h = [None] * len(sizes), gap, gap, 0
    for i in order:
        w, q = sizes[i]
        if x + w + gap > R:
            x, y, h = gap, y + h + gap, 0
        if x + w + gap > R or y + q + gap > R:
            return None
        pos[i] = (x, y)
        x, h = x + w + gap, max(h, q)
    return pos


def denoise(*images):
    """Intel's denoiser that comes with Blender, called directly on the pictures."""
    import ctypes as C
    folder = next(p for p in (os.path.join(os.path.dirname(bpy.app.binary_path), d) for d in ("blender.shared", "")) if os.path.exists(os.path.join(p, "OpenImageDenoise.dll")))
    os.add_dll_directory(folder)
    d, P = C.CDLL(os.path.join(folder, "OpenImageDenoise.dll")), C.c_void_p
    for n, r, a in (("oidnNewDevice", P, [C.c_int]), ("oidnCommitDevice", None, [P]), ("oidnNewFilter", P, [P, C.c_char_p]), ("oidnSetFilterBool", None, [P, C.c_char_p, C.c_bool]),
                    ("oidnSetSharedFilterImage", None, [P, C.c_char_p, P, C.c_int] + [C.c_size_t] * 5), ("oidnCommitFilter", None, [P]), ("oidnExecuteFilter", None, [P])):
        f = getattr(d, n)
        f.restype, f.argtypes = r, a
    dev = d.oidnNewDevice(1)
    d.oidnCommitDevice(dev)
    out = []
    for a in images:
        a = np.ascontiguousarray(a.astype(np.float32))
        o = np.empty_like(a)
        f = d.oidnNewFilter(dev, b"RT")
        for n, x in ((b"color", a), (b"output", o)):
            d.oidnSetSharedFilterImage(f, n, x.ctypes.data_as(P), 3, a.shape[1], a.shape[0], 0, 0, 0)
        d.oidnSetFilterBool(f, b"hdr", True)
        d.oidnCommitFilter(f)
        d.oidnExecuteFilter(f)
        out.append(np.maximum(o, 0))
    return out


def grow(a, mask, steps):
    """Fills the gaps around islands with their neighbours' values."""
    a, m = a.copy(), mask.copy()
    for _ in range(steps):
        n, c = np.zeros_like(a), np.zeros(m.shape, np.float32)
        for s in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            r = np.roll(m, s, (0, 1))
            n += np.roll(a, s, (0, 1)) * r[..., None]
            c += r
        g = ~m & (c > 0)
        a[g] = n[g] / c[g][:, None]
        m |= g
    return a


def three(R):
    """Rotation matrix from our world (z up) to three.js (y up), as a column-major list."""
    C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
    return [round(float(x), 6) for x in (C @ R @ C.T).T.ravel()]


def main(name, fast, spp, render_it):
    t0 = time.time()
    models, m = build_maps.load(name)
    LAMP = LAMPS.get(name, globals()["LAMP"])
    m["props"] += [dict(model=k, at=[x, y, z]) for k, x, y, z in BELOW.get(name, [])]
    sc = clear()
    R = 1024 if fast else 4096 if name == "desk" else 2048
    spp = spp or (16 if fast else 64)
    temps = {k: template(k, models) for k in sorted({p["model"] for p in m["props"]})}
    todo = [k for k, t in temps.items() if not t["found"]]
    inst = [(p, temps[p["model"]]) for p in m["props"]]

    lo, hi, best = 2.0, 400.0, None                    # most texels per unit that still fit
    for _ in range(18):
        k = (lo + hi) / 2
        sizes = [tuple(max(8, int(k * WEIGHT.get(p["model"], 1) * s + 0.5)) for s in t["shape"]) for p, t in inst]
        pos = pack(sizes, R)
        if pos:
            lo, best = k, (sizes, pos)
        else:
            hi = k
    sizes, pos = best

    objs, table = [], []
    for (p, t), (w, h), (x, y) in zip(inst, sizes, pos):
        me = t["mesh"].copy()
        Rm, at = build_maps.prop_rot(p), p["at"] + [0] * (3 - len(p["at"]))
        at = [at[0], at[1], at[2] + LIFT.get(p["model"], 0)]
        me.transform(Matrix.Translation(at) @ Matrix(Rm.tolist()).to_4x4())
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        uv = uv.reshape(-1, 2)
        l = me.uv_layers.new(name="Light")
        l.data.foreach_set("uv", ((uv * [w, h] + [x, y]) / R).astype(np.float32).ravel())
        objs.append(link(bpy.data.objects.new(p["model"], me)))
        rect = [x / R, 1 - (y + h) / R, w / R, h / R]  # glTF's v runs downwards
        table.append(dict(model=p["model"], at=[round(a, 4) for a in at], rot=three(Rm), light=[round(q, 6) for q in rect], **({"todo": True} if p["model"] in todo else {})))
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.object
    ob.data.uv_layers.active = ob.data.uv_layers["Light"]
    print(f"{name}: {len(inst)} props, {len(ob.data.polygons)} faces, {lo:.0f} texels per unit at {R}; not modelled yet: {', '.join(todo) or 'none'}", flush=True)

    img = bpy.data.images.new("light", R, R, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    for s in ob.material_slots:
        nt = s.material.node_tree
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        nt.nodes.active = n

    # ---- lights
    w = bpy.data.worlds.new("w")
    sc.world = w
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (1, 1, 1, 1), 0.0
    # The dark room: a little light from everywhere, more from behind the player, so that fronts are not black
    nt = w.node_tree
    co, dot, rng = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeVectorMath"), nt.nodes.new("ShaderNodeMapRange")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = (0.18, -0.88, 0.44)
    for i, v in zip((1, 2, 3, 4), (-0.1, 1.0, 0.2, 1.0)):
        rng.inputs[i].default_value = v
    nt.links.new(co.outputs["Generated"], dot.inputs[0])
    nt.links.new(dot.outputs["Value"], rng.inputs[0])
    nt.links.new(rng.outputs[0], bg.inputs[0])
    d = bpy.data.lights.new("lamp", "SPOT")
    d.energy, d.color, d.spot_size, d.spot_blend, d.shadow_soft_size = LAMP["power"], srgb(LAMP["color"])[:3], math.radians(LAMP["angle"]), LAMP["blend"], LAMP["size"]
    lamp = link(bpy.data.objects.new("lamp", d))
    lamp.location = LAMP["pos"]
    lamp.rotation_euler = (Vector(LAMP["target"]) - Vector(LAMP["pos"])).to_track_quat("-Z", "Y").to_euler()
    wall = next((p["at"][1] for p in m["props"] if p["model"] == "back_wall"), None)
    wy = wall if wall is not None else max(m["bounds"][3] + 3.0, 9.0)
    (x0, x1), (z0, z1) = WINDOW["x"], WINDOW["z"]
    a = bpy.data.lights.new("sky", "AREA")
    a.shape, a.size, a.size_y, a.energy = "RECTANGLE", x1 - x0, z1 - z0, 1700.0
    sky = link(bpy.data.objects.new("sky", a))
    sky.location = ((x0 + x1) / 2, wy + 0.6, (z0 + z1) / 2)
    sky.rotation_euler = (Vector((0, -1, -0.35))).to_track_quat("-Z", "Y").to_euler()
    b = bpy.data.lights.new("beam", "SUN")
    b.energy, b.angle = 3.0, math.radians(1.6)
    beam = link(bpy.data.objects.new("beam", b))
    beam.rotation_euler = Vector(BEAM).to_track_quat("-Z", "Y").to_euler()
    frame = []
    if wall is None:                                   # no wall on this map: a window frame out of sight shapes the beam
        dark = material("frame", "#000000", 1)
        for (cx, cz, sx, sz) in ((0, 27, 90, 28), (0, -14, 90, 33.2), (-30, 7.8, 42, 10.6), (30, 7.8, 42, 10.6), (0, 7.8, 0.6, 10.6), (0, 7.8, 18, 0.5)):
            frame.append(shapes.box((sx, 0.4, sz), (cx, wy + 0.2, cz), dark, 0.0))

    c = sc.cycles
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.caustics_reflective, c.caustics_refractive = 6, 5, 0, False, False
    c.use_adaptive_sampling, c.use_denoising, c.sample_clamp_indirect = False, False, 6.0
    for x in bpy.context.selected_objects:
        x.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

    def bake(parts, samples, *on):
        for o in (lamp, sky, beam):
            o.hide_render = o not in on
        for o in frame:
            o.hide_render = lamp in on                 # it would stand between the lamp and small maps
        c.samples = samples
        t = time.time()
        bpy.ops.object.bake(type="DIFFUSE", pass_filter=parts, use_clear=True, margin=0, uv_layer="Light")
        a = np.empty(R * R * 4, np.float32)
        img.pixels.foreach_get(a)
        print(f"  {'+'.join(o.name for o in on)} {parts} {time.time() - t:.0f} s", flush=True)
        return a.reshape(R, R, 4)[..., :3].copy()

    lit = bake({"DIRECT"}, max(8, spp // 2), lamp)
    d.use_shadow = False
    full = bake({"DIRECT"}, 4, lamp)
    d.use_shadow = True
    bounce = bake({"INDIRECT"}, spp, lamp)
    bg.inputs[1].default_value = 0.65
    soft = bake({"DIRECT", "INDIRECT"}, spp, sky)
    bg.inputs[1].default_value = 0.0
    ray = bake({"DIRECT", "INDIRECT"}, max(16, spp // 2), beam)

    cover = np.zeros((R, R), bool)                     # which texels belong to a face at all
    cover |= (soft.sum(-1) > 0) | (full.sum(-1) > 0) | (bounce.sum(-1) > 0)
    bounce, soft, ray = (grow(x, cover, 6) for x in (bounce, soft, ray))
    bounce, soft, ray = denoise(bounce, soft, ray)
    seen = full.mean(-1) > full.max() * 0.002
    mask = np.where(seen, lit.mean(-1) / np.maximum(full.mean(-1), 1e-6), 0)[..., None].repeat(3, -1)
    mask = grow(mask, seen, 6)
    mask = np.clip(denoise(mask)[0], 0, 1)
    bounce, soft, ray, mask = (grow(np.where(cover[..., None], x, 0), cover, 8) for x in (bounce, soft, ray, mask))
    grey = lambda x: x @ [0.2126, 0.7152, 0.0722]
    near = cover.copy()                                # the wall right next to the window would spoil the scale for everything else
    for (p, t), (w, h), (x, y) in zip(inst, sizes, pos):
        if p["model"] == "back_wall":
            near[y:y + h, x:x + w] = False
    top = lambda x: max(1e-4, float(np.percentile(x[near], 99.7)))
    sa, sg, sb = top(bounce.max(-1)), top(grey(soft)), top(grey(ray))
    root = lambda x, s: np.sqrt(np.clip(x / s, 0, 1))

    os.makedirs(OUT, exist_ok=True)

    def save(tag, a, lossless):
        i = bpy.data.images.new(tag, R, R, alpha=False)
        i.colorspace_settings.name = "Non-Color"
        i.pixels.foreach_set(np.concatenate([a, np.ones((R, R, 1))], -1).astype(np.float32).ravel())
        sc.view_settings.view_transform = "Raw"
        path = os.path.join(BUILD, f"{name}_{tag}.png")
        i.filepath_raw, i.file_format = path, "PNG"
        i.save()
        return path
    files = [save("a", root(bounce, sa), False), save("b", np.stack([mask[..., 0], root(grey(soft), sg), root(grey(ray), sb)], -1), True)]
    info = dict(name=name, title=m["title"], bounds=m["bounds"], kill_z=m.get("kill_z", -5), start=m["start"], nests=m.get("nests", []), nest_r=m.get("nest_r", 0), perches=m.get("perches", []), nut=m.get("nut"),
                wall=wall, lamp=dict(LAMP, color=[round(q, 5) for q in srgb(LAMP["color"])[:3]]), beam=BEAM, light=dict(size=R, a=round(sa, 6), sky=round(sg, 6), beam=round(sb, 6)), props=table)
    with open(os.path.join(OUT, name + ".json"), "w", encoding="utf8", newline="\n") as f:
        json.dump(info, f)
    print("BAKED", name, *files, f"{time.time() - t0:.0f} s; brightest: bounce {sa:.3f} sky {sg:.3f} beam {sb:.3f}", flush=True)


a = args()
names = [x for x in a if not x.startswith("--") and not x.isdigit()]
spp = int(a[a.index("--spp") + 1]) if "--spp" in a else 0
for n in (build_maps.ORDER if names == ["all"] else names):
    main(n, "--fast" in a, spp, "--render" in a)
