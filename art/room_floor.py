"""The bedroom floor far below the desk, seen straight from above: web/assets/room_floor.webp (2048 x 2048 = 130 x 130 units,
up in the picture is +y, towards the window wall). Two steps, because Blender has no webp tools and Python no renderer:

    sh art/bl.sh art/room_floor.py                 renders art/build/room_floor_raw.png
    python art/room_floor.py finish                blurs it as if out of focus, sets the brightness, adds grain
"""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "build", "room_floor_raw.png")
SIZE = 130


def finish():
    import numpy as np
    from PIL import Image
    from scipy.ndimage import gaussian_filter
    from scipy.signal import fftconvolve
    n, u = 2048, 2048 / SIZE
    a = np.asarray(Image.open(RAW).convert("RGB").resize((n, n), Image.BICUBIC)).astype(np.float32) / 255
    lin = a ** 2.2
    r = 0.6 * u
    q = int(r + 2)
    y, x = np.mgrid[-q:q + 1, -q:q + 1]
    k = np.clip(r + 0.5 - np.hypot(x, y), 0, 1)
    k /= k.sum()
    lin = np.stack([fftconvolve(np.pad(lin[..., c], q, mode="edge"), k, mode="valid") for c in range(3)], -1)
    lin = gaussian_filter(np.clip(lin, 0, None), (2.2, 2.2, 0))
    g = 1.0
    for _ in range(30):                                          # average brightness 14 %
        s = np.clip(lin * g, 0, 1) ** (1 / 2.2)
        s = np.where(s > 0.34, 0.34 + (s - 0.34) * 0.6, s)       # the moonlight must not shout
        s = s + np.array([0.010, 0.008, 0.034]) * (1 - s)         # shadows are blue-violet, never black
        g *= (0.14 / s.mean()) ** 1.6
    rng = np.random.default_rng(1)
    s = s * (1 + rng.normal(0, 0.03, (n, n, 1))) + rng.normal(0, 0.004, (n, n, 1))
    im = Image.fromarray((np.clip(s, 0, 1) * 255 + rng.random((n, n, 1))).clip(0, 255).astype(np.uint8))
    im.save(os.path.join(HERE, "..", "web", "assets", "room_floor.webp"), quality=88, method=6)
    im.resize((1000, 1000), Image.LANCZOS).save(os.path.join(HERE, "build", "preview", "room_floor.png"))
    print("average", np.asarray(im).mean() / 255, "brightest", np.asarray(im).max() / 255)


def scene():
    sys.path.insert(0, HERE)
    global np, bpy, bmesh
    import make_props
    from blib import clear, world, link, srgb, args
    import blib
    make_props.load_all()
    room = sys.modules.get("props_room")
    import importlib.util
    spec = importlib.util.spec_from_file_location("room_parts", os.path.join(HERE, "props", "room.py"))
    room = importlib.util.module_from_spec(spec)
    room.prop = make_props.prop
    clear()
    spec.loader.exec_module(room)
    globals().update({k: v for k, v in vars(room).items() if not k.startswith("__")})
    r = np.random.default_rng(2)

    # ---- floorboards, each cut from its own piece of wood
    woods = [wood(c, along="y", scale=0.22, rough=0.6, edge_amount=0.2) for c in ("#5f4336", "#6b4b3a", "#553c33", "#64483b")]
    w = 6.5
    for i in range(int(SIZE / w) + 1):
        y = -72 - r.uniform(0, 26)
        while y < 70:
            n = r.uniform(34, 58)
            shift = r.uniform(-300, 300, 3)
            o = box((w - 0.28, n - 0.28, 1.0), (shift[0], shift[1], 0), woods[int(r.integers(4))], 0.16, segments=2)
            o.location = (-SIZE / 2 + w * (i + 0.5) - shift[0], y + n / 2 - shift[1], -0.5 + r.uniform(-0.04, 0.04))
            y += n
    box((160, 160, 0.4), (0, 0, -0.9), flat("#0f0c14"), 0)

    # ---- round braided rug
    cx, cy = 21, -30
    tones = ["#8d5f6c", "#c2a88a", "#5c617c", "#a77a63", "#7d8a78", "#c2a88a", "#74587c"]
    R = 1.0
    k = 0
    while R < 24:
        a, b = tones[(k // 2) % 7], tones[(k // 2 + 1) % 7]
        g = Graph("braid")
        x, y, z = g.axes()
        ang = g.math("ARCTAN2", y, x)
        rad = g.math("SQRT", g.add(g.mul(x, x), g.mul(y, y)))
        tw = g.math("SINE", g.add(g.mul(ang, float(max(4, round(R * 2.6)))), g.mul(g.sub(rad, R), 2.6 * (1 if k % 2 else -1))))
        c = g.mix(a, b, g.mul(g.step(tw, -0.2, 0.2), 0.45 if k % 2 else 0.15))
        m = g.finish(c, 0.95, tw, 0.18, edge_amount=0.0, dirt=0.7, dirt_width=0.9)
        o = ring(R, 0.86, (0, 0, 0.45), m, n=96, m=10)
        o.location = (cx + 0.25 * math.sin(k), cy + 0.2 * math.cos(2 * k), 0)
        R, k = R + 1.55, k + 1

    # ---- two slippers, kicked off next to the bed
    def slipper(at, turn, s, col, pom):
        up, inner, sole = felt(col), felt("#d8c4a8"), felt("#6e4c42")
        half = [(0.0, -4.2), (1.35, -3.8), (1.62, -2.4), (1.35, -0.4), (1.75, 1.8), (1.72, 3.2), (1.0, 4.2), (0.0, 4.45)]
        out = [(x + 0.18 * (y > 0) * s, y) for x, y in half] + [(-x + 0.18 * (y > 0) * s, y) for x, y in half[-2:0:-1]]
        parts = [prism(out, 0.6, mat=sole, round=0.2, corner=0.8), prism([(x * 0.84, y * 0.92) for x, y in out], 0.35, (0, 0, 0.5), inner, 0.15, 0.8)]
        cap = lathe(flowing([(0.0, 1.9), (0.75, 1.75), (1.45, 1.1), (1.78, 0.2), (1.80, 0.0)], 14), mat=up, steps=40, round=0.0)
        cap.data.transform(Matrix.Translation((0.18 * s, 1.75, 0.5)) @ Matrix.Diagonal((1.02, 1.55, 1.0, 1)))
        parts.append(cap)
        parts.append(tube([(x * 0.93, y * 0.95, 1.0) for x, y in out if y < 0.5], 0.42, mat=up, sides=12, steps=4))
        ball = lathe([(0, 1.0), (0.7, 0.7), (1.0, 0.0), (0.7, -0.7), (0, -1.0)], (0.18 * s, 2.0, 2.7), felt(pom), 20, 0.5)
        warp(ball, 0.10, 2.2, 3)
        for o in parts + [ball]:
            o.data.transform(Matrix.Scale(1.4, 4))
            move(o, at, (0, 0, turn))
    slipper((-29.0, -11.5, 0), 28, 1, "#8c5a6d", "#e0cdb0")
    slipper((-19.5, -16.0, 0), -52, -1, "#8c5a6d", "#e0cdb0")

    # ---- one sock (the other one is a mystery)
    def sock(at, turn):
        knit, dark = yarn("#8b93ab", 1.6), yarn("#a8685a", 1.6)
        L = [(-1.7, 6.0), (-1.7, -1.2), (-0.8, -3.6), (3.6, -4.3), (5.4, -3.4), (5.5, -1.6), (4.2, -0.8), (1.8, -0.4), (1.7, 6.0)]
        P = [prism(L, 0.8, mat=knit, round=0.35, corner=1.2), prism([(-1.85, 6.3), (-1.85, 4.3), (1.85, 4.3), (1.85, 6.3)], 0.95, mat=dark, round=0.35, corner=0.3),
             prism([(3.4, -4.5), (5.5, -3.7), (5.75, -1.5), (4.0, -0.6)], 0.95, mat=dark, round=0.35, corner=0.7), prism([(-1.9, -0.8), (-1.0, -3.9), (1.0, -4.0), (-0.1, -1.6)], 0.95, mat=dark, round=0.35, corner=0.6)]
        P += [prism([(-1.78, z), (-1.78, z - 0.8), (1.76, z - 0.8), (1.76, z)], 0.88, mat=yarn("#d8c9ae", 1.6), round=0.3) for z in (3.2, 1.5)]
        for o in P:
            warp(o, 0.12, 0.25, 4)
            o.data.transform(Matrix.Scale(1.25, 4))
            move(o, at, (0, 0, turn))
    sock((-37, -40, 0), 63)

    # ---- wooden train on its way around the rug
    def wagon(at, turn, kind, color):
        body, dark, w_ = painted(color, wear=0.4), painted("#4d4660", wear=0.4), wood("#b58a5c", along="y")
        P = [box((3.7, 6.2, 0.9), (0, 0, 1.3), w_, 0.25)]
        for sx in (-1, 1):
            for y in (-1.9, 1.9):
                P.append(lathe([(0, 0.35), (1.15, 0.35), (1.15, -0.35), (0, -0.35)], (sx * 2.1, y, 1.15), dark, 28, 0.12, (0, 90, 0)))
        if kind == "engine":
            P += [lathe([(0, 2.2), (1.35, 2.2), (1.35, -2.2), (0, -2.2)], (0, 1.0, 2.9), body, 36, 0.3, (90, 0, 0)), box((3.4, 2.6, 4.2), (0, -1.9, 3.6), body, 0.25), box((4.2, 3.3, 0.6), (0, -1.9, 5.9), painted("#a9574f", wear=0.4), 0.25),
                  lathe([(0.30, 1.3), (0.75, 1.5), (0.80, 1.3), (0.45, 0), (0, 0)], (0, 2.1, 4.0), dark, 28, 0.08), lathe([(0, 0.8), (0.5, 0.6), (0.55, 0), (0, 0)], (0, 0.4, 4.1), metal("#c0924a"), 24, 0.2)]
        else:
            P += [box((3.5, 0.5, 1.6), (0, s * 2.8, 2.4), body, 0.15) for s in (-1, 1)] + [box((0.5, 6.0, 1.6), (s * 1.55, 0, 2.4), body, 0.15) for s in (-1, 1)]
            if kind == "blocks":
                P += [box((1.5, 1.5, 1.5), p, painted(c, wear=0.4), 0.18, (0, 0, t)) for p, c, t in (((-0.4, 1.4, 2.6), "#b8953f", 12), ((0.4, -0.2, 2.7), "#7d9a72", -20), ((-0.2, -1.6, 2.5), "#a86a5a", 33))]
            else:
                P += [lathe([(0, 0.7), (0.5, 0.5), (0.7, 0.0), (0.5, -0.5), (0, -0.7)], (x, y, 2.6), wood("#8a5a3b"), 18, 0.3) for x, y in ((-0.6, 1.3), (0.6, 0.9), (0.0, -0.3), (-0.6, -1.5), (0.7, -1.4))]
        P.append(tube([(0, -3.0, 1.2), (0.2, -3.8, 1.1), (0, -4.6, 1.2)], 0.16, mat=metal("#c0924a"), sides=8))
        for o in P:
            o.data.transform(Matrix.Scale(1.45, 4))
            move(o, at, (0, 0, turn))
    for i, (kind, c) in enumerate((("engine", "#6b8a86"), ("blocks", "#b9905a"), ("nuts", "#7f719c"))):
        a = math.radians(50 - i * 20.5)
        wagon((cx + 31.5 * math.cos(a), cy + 31.5 * math.sin(a), 0), math.degrees(a) + 3, kind, c)

    # ---- open picture book on the rug
    def book(at, turn):
        cover, leaf = cloth("#7b4a55", thread=4), paper("#e6d9bf", decal=Decal("floor_book.png", at[:2], (15.6, 10.0), "z", rot=math.radians(turn)))
        P = [box((17.2, 11.4, 0.35), (0, 0, 0.2), cover, 0.12)]

        def page(u, v):
            x = (u - 0.5) * 16.2
            return (x, (v - 0.5) * 10.6, 0.5 + 1.15 * math.sin(math.pi * min(1, abs(x) / 8.1) ** 0.55) ** 0.8 + 0.1)
        P.append(grid(page, 48, 4, leaf))
        for o in P:
            move(o, at, (0, 0, turn))
    book((31, -40, 1.35), 24)

    # ---- the corner of the bed: a patchwork quilt hanging over its edge
    g = Graph("quilt")
    n = g.node("ShaderNodeAttribute", {"attribute_name": "cloth"}).outputs["Vector"]
    u, v, _ = g.axes(n)
    S = 7.0
    cell = g.node("ShaderNodeTexWhiteNoise", {"noise_dimensions": "2D"}, Vector=g.vec(g.math("FLOOR", g.mul(u, 1 / S)), g.math("FLOOR", g.mul(v, 1 / S)))).outputs["Value"]
    c = g.ramp(cell, [(0.0, "#747a92"), (0.2, "#94707c"), (0.4, "#a89680"), (0.6, "#77698a"), (0.8, "#828c80"), (1.0, "#666b86")])
    c.node.color_ramp.interpolation = "CONSTANT"
    fu, fv = g.math("ABSOLUTE", g.sub(g.math("FRACT", g.mul(u, 1 / S)), 0.5)), g.math("ABSOLUTE", g.sub(g.math("FRACT", g.mul(v, 1 / S)), 0.5))
    seam = g.max(fu, fv)
    c = g.mix(c, "#d9cbb2", g.step(g.add(fu, fv), 0.27, 0.25, 0.0, 0.28))
    c = g.mix(c, "#4a4060", g.mul(g.step(seam, 0.47, 0.495), 0.6))
    quilt = g.finish(c, 0.95, g.step(seam, 0.5, 0.30), 0.5, edge_amount=0.0, dirt=0.5, dirt_width=2.0)
    ex, ey = -39.0, -23.0                                        # where the mattress ends

    def drape(p, q):
        """p, q: distances on the cloth beyond the mattress edge (negative: on top of it) -> how far out, how far down"""
        if p <= 0:
            return p, 0.0
        t = min(p / 3.0, 1.57)
        return 3.0 * math.sin(t) * 0.8, 3.0 * (1 - math.cos(t)) + max(0, p - 4.7)

    def cover(i, j):
        p, q = -34 + 46 * i, 11 - 100 * j                        # cloth coordinates measured from the mattress corner
        x, dx = drape(p, q)
        y, dy = drape(q, p)
        fold = min(1, max(dx, dy) / 7)
        x += fold * 0.9 * math.sin(q * 0.62 + 0.7 * math.sin(q * 0.21))
        y += fold * 0.9 * math.sin(p * 0.66 + 1)
        z = 15 - max(dx, dy) - 0.25 * min(dx, dy) + 0.35 * math.sin(p * 0.35 + q * 0.2) * math.sin(q * 0.28)
        return (ex + x, ey - y, max(0.6, z))
    o = grid(cover, 92, 170, quilt, lambda i, j: (-34 + 46 * i, 11 - 100 * j))
    lathe([(0, 21), (1.6, 20.2), (2.2, 18.6), (1.6, 17.0), (1.3, 16.4), (1.7, 15.5), (1.7, 0), (0, 0)], (ex + 4.4, ey - 4.4, 0), wood("#8a5f45", along="z", scale=0.5), 32, 0.5)
    # ---- a few building blocks, a ball of wool with its thread
    for x, y, t, c in ((-41, -56, 20, "#a86a5a"), (-36.4, -58.5, 52, "#7d9a72"), (-39.6, -51.6, -12, "#b8953f"), (2, -6, 33, "#6c7aa4")):
        box((3.4, 3.4, 3.4), (x, y, 1.7), painted(c, wear=0.4), 0.35, (0, 0, t))
    wool = yarn("#b98a5c", 1.2)
    lathe(flowing([(0, 2.6), (1.8, 1.9), (2.6, 0), (1.8, -1.9), (0, -2.6)], 16), (55, -52, 2.6), wool, 32, 0)
    tube([(55, -54, 0.3), (49, -58, 0.3), (42, -55, 0.3), (40, -60, 0.3), (32, -61, 0.3), (26, -58, 0.3)], 0.3, mat=wool, sides=8, steps=10)

    # ---- light: a faint blue fill from a low ceiling, and the moon through a stencil of the window (above the camera)
    world("#000000", 0.0)
    fill = blib.area_light((4, -14, 62), (4, -14, 0), 110, 30000, "#9d9bdc")
    sun = bpy.data.lights.new("moon", "SUN")
    sun.energy, sun.angle, sun.color = 4.0, math.radians(0.55), srgb("#a9bcf2")[:3]
    d = Vector((-0.22, -0.62, -0.75)).normalized()
    so = link(bpy.data.objects.new("moon", sun))
    so.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    top = 80.0
    shift = -d * (top / -d.z)
    x0, y0, pw, ph, gap, skew = -25.0, -56.0, 13.0, 17.0, 1.7, 0.33     # lower left corner of the bright patch on the floor
    P = lambda a, b: (x0 + a + skew * b + shift.x, y0 + b + shift.y, top)
    W, H_ = 2 * pw + gap, 2 * ph + gap
    big = 600
    quads = [[P(-big, -big), P(big, -big), P(big, 0), P(-big, 0)], [P(-big, H_), P(big, H_), P(big, big), P(-big, big)], [P(-big, 0), P(0, 0), P(0, H_), P(-big, H_)], [P(W, 0), P(big, 0), P(big, H_), P(W, H_)],
             [P(pw, 0), P(pw + gap, 0), P(pw + gap, H_), P(pw, H_)], [P(0, ph), P(pw, ph), P(pw, ph + gap), P(0, ph + gap)], [P(pw + gap, ph), P(W, ph), P(W, ph + gap), P(pw + gap, ph + gap)]]
    # somebody with pointed ears is sitting on the sill
    q = 20.8
    cat = [(q - 3.9, 0), (q + 3.9, 0), (q + 3.7, 3.4), (q + 2.3, 6.3), (q + 2.6, 8.2), (q + 2.7, 11.6), (q + 1.0, 10.2), (q - 1.0, 10.2), (q - 2.7, 11.6), (q - 2.6, 8.2), (q - 2.3, 6.3), (q - 3.7, 3.4)]
    quads.append([(P(a, b)[0], P(a, b)[1], top - 0.5) for a, b in cat])
    sheet(quads, flat("#000000", 1.0, Specular_IOR_Level=0.0))

    sc = bpy.context.scene
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    cam = blib.camera((0, 0, 70), (0, 0, 0))
    cam.rotation_euler = (0, 0, 0)
    cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", SIZE, 200
    n = 512 if "--fast" in args() else 1280
    blib.render(RAW, n, n, 16 if "--fast" in args() else 64)


if __name__ == "__main__":
    finish() if "finish" in sys.argv else scene()
