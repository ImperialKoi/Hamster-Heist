"""Materials of "Handmade Midnight" (docs/STYLE.md), built from shader nodes. make_props.py bakes them into textures.

Every material works in object space, so nothing needs UVs and grain keeps its size on every prop (1 unit = one ball).
All of them share two hand-painted touches: edges catch light (or show wear) and cracks are darker.

    m = painted("#7E9F5B")                    # returns a bpy material
    m = cloth("#4b5d86", decal=Decal("moon.png", center=(0, 0), size=(3, 3), axis="z"))
"""
import bpy, os
from blib import srgb, ROOT

DECALS = os.path.join(ROOT, "art", "build", "decals")


class Decal:
    """A picture (art/decals.py draws them) projected straight along an axis onto faces that look that way."""
    def __init__(self, image, center=(0, 0), size=(1, 1), axis="z", side=1, rot=0, rough=None):
        self.image, self.center, self.size, self.axis, self.side, self.rot, self.rough = image, center, size, axis, side, rot, rough


class Graph:
    """Small helper around a node tree: every method adds a node and returns its output socket."""
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.bsdf = next(n for n in self.nt.nodes if n.type == "BSDF_PRINCIPLED")
        self.pos = self.node("ShaderNodeTexCoord").outputs["Object"]

    def node(self, kind, _set=None, **inputs):
        n = self.nt.nodes.new(kind)
        for k, v in (_set or {}).items():
            setattr(n, k, v)
        for k, v in inputs.items():
            self.put(n.inputs[k.replace("_", " ")], v)
        return n

    def put(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, socket)
        elif isinstance(v, str):
            socket.default_value = srgb(v)
        elif isinstance(v, (tuple, list)) and len(v) == 3 and socket.type == "RGBA":
            socket.default_value = (*v, 1)
        else:
            socket.default_value = v

    def set(self, **inputs):
        for k, v in inputs.items():
            self.put(self.bsdf.inputs[k.replace("_", " ")], v)
        return self.m

    # ---- coordinates
    def scaled(self, s, offset=(0, 0, 0), rot=(0, 0, 0), vec=None):
        n = self.node("ShaderNodeMapping", Vector=vec or self.pos, Scale=s if isinstance(s, tuple) else (s, s, s), Location=offset, Rotation=rot)
        return n.outputs[0]

    def axes(self, vec=None):
        return self.node("ShaderNodeSeparateXYZ", Vector=vec or self.pos).outputs

    def vec(self, x, y, z=0.0):
        n = self.node("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    # ---- patterns, all 0..1
    def noise(self, scale=1.0, detail=3.0, rough=0.5, distort=0.0, vec=None):
        return self.node("ShaderNodeTexNoise", Vector=vec or self.pos, Scale=scale, Detail=detail, Roughness=rough, Distortion=distort).outputs[0]

    def cells(self, scale=1.0, vec=None, feature="F1", randomness=1.0):
        return self.node("ShaderNodeTexVoronoi", {"feature": feature}, Vector=vec or self.pos, Scale=scale, Randomness=randomness).outputs[0]

    def cell_color(self, scale=1.0, vec=None):
        n = self.node("ShaderNodeTexVoronoi", Vector=vec or self.pos, Scale=scale)
        return self.axes(n.outputs["Color"])[0]

    # ---- maths
    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node("ShaderNodeMath", {"operation": op, "use_clamp": clamp})
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(n.inputs[i], v)
        return n.outputs[0]

    def mul(self, a, b): return self.math("MULTIPLY", a, b)
    def add(self, a, b): return self.math("ADD", a, b)
    def sub(self, a, b): return self.math("SUBTRACT", a, b)
    def max(self, a, b): return self.math("MAXIMUM", a, b)
    def min(self, a, b): return self.math("MINIMUM", a, b)

    def step(self, x, a, b, lo=0.0, hi=1.0):
        """Smooth step: lo below a, hi above b (a > b flips it)."""
        n = self.node("ShaderNodeMapRange", {"interpolation_type": "SMOOTHSTEP"})
        for i, v in enumerate((x, a, b, lo, hi)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    def linear(self, x, a, b, lo=0.0, hi=1.0):
        n = self.node("ShaderNodeMapRange", {"clamp": True})
        for i, v in enumerate((x, a, b, lo, hi)):
            self.put(n.inputs[i], v)
        return n.outputs[0]

    # ---- colours
    def mix(self, a, b, fac, blend="MIX"):
        n = self.nt.nodes.new("ShaderNodeMix")
        n.data_type, n.blend_type, n.clamp_result = "RGBA", blend, True
        self.put(n.inputs[0], fac), self.put(n.inputs[6], a), self.put(n.inputs[7], b)
        return n.outputs[2]

    def ramp(self, fac, stops):
        """stops: [(position, colour), ...]"""
        n = self.node("ShaderNodeValToRGB", Fac=fac)
        e = n.color_ramp.elements
        while len(e) < len(stops):
            e.new(0.5)
        for el, (p, c) in zip(e, stops):
            el.position = p
            el.color = srgb(c) if isinstance(c, str) else (*c[:3], 1)
        return n.outputs[0]

    def tone(self, color, value):
        """Colour times a grey value around 1."""
        n = self.node("ShaderNodeVectorMath", {"operation": "SCALE"})
        self.put(n.inputs[0], color if isinstance(color, bpy.types.NodeSocket) else srgb(color)[:3])
        self.put(n.inputs["Scale"], value)
        return n.outputs[0]

    # ---- shape-aware masks
    def edges(self, width=0.10, sharp=1.0):
        """1 on convex edges and corners, 0 on flat faces."""
        ao = self.node("ShaderNodeAmbientOcclusion", {"samples": 4, "inside": True, "only_local": True}, Distance=width).outputs["AO"]
        return self.step(ao, 0.86, 0.86 - 0.42 / sharp)

    def cracks(self, width=0.18):
        """1 in corners and crevices, 0 in the open."""
        ao = self.node("ShaderNodeAmbientOcclusion", {"samples": 4, "only_local": False}, Distance=width).outputs["AO"]
        return self.step(ao, 0.92, 0.35)

    def bump(self, height, depth=0.02, normal=None):
        """depth in units: how far the pattern's black is below its white."""
        n = self.node("ShaderNodeBump", Strength=1.0, Distance=depth, Height=height)
        if normal:
            self.put(n.inputs["Normal"], normal)
        return n.outputs[0]

    def decal(self, d):
        """-> (colour, mask)"""
        x, y, z = self.axes()
        u, v, w = {"z": (x, y, "Z"), "y": (x, z, "Y"), "x": (y, z, "X")}[d.axis]
        if d.axis == "y" and d.side > 0 or d.axis == "x" and d.side < 0 or d.axis == "z" and d.side < 0:
            u = self.mul(u, -1.0)
        p = self.vec(self.sub(u, d.center[0]), self.sub(v, d.center[1]))
        p = self.node("ShaderNodeMapping", {"vector_type": "TEXTURE"}, Vector=p, Rotation=(0, 0, d.rot), Scale=(d.size[0], d.size[1], 1)).outputs[0]
        shift = self.node("ShaderNodeVectorMath", {"operation": "ADD"})
        self.put(shift.inputs[0], p)
        shift.inputs[1].default_value = (0.5, 0.5, 0)
        im = self.node("ShaderNodeTexImage", {"extension": "CLIP", "interpolation": "Cubic"}, Vector=shift.outputs[0])
        path = d.image if os.path.isabs(d.image) else os.path.join(DECALS, d.image)
        im.image = bpy.data.images.load(path, check_existing=True)
        n = self.axes(self.node("ShaderNodeNewGeometry").outputs["Normal"])[w]
        facing = self.step(self.mul(n, float(d.side)), 0.55, 0.75)
        return im.outputs["Color"], self.mul(im.outputs["Alpha"], facing)

    # ---- the shared finish
    def finish(self, color, rough, height=None, depth=0.02, edge=None, edge_width=0.10, edge_amount=0.55, dirt=0.35, dirt_width=0.18, decal=None, **more):
        """edge: colour that shows on worn or light-catching edges (default: a lighter version of the colour)."""
        for d in decal if isinstance(decal, (list, tuple)) else [decal] if decal else []:
            c, a = self.decal(d)
            color = self.mix(color, c, a)
            if d.rough is not None:
                rough = self.linear(a, 0, 1, rough, d.rough) if not isinstance(rough, bpy.types.NodeSocket) else rough
        wobble = self.noise(5.0, 2.0)
        if edge_amount:
            e = self.mul(self.edges(edge_width), self.linear(wobble, 0.25, 0.6, 0.35, 1.0))
            color = self.mix(color, edge or self.mix(self.tone(color, 1.7), "#f6ebd3", 0.12), self.mul(e, edge_amount))
        if dirt:
            color = self.mix(color, "#2a2438", self.mul(self.cracks(dirt_width), dirt))
        more.setdefault("Specular_IOR_Level", 0.35)
        self.set(Base_Color=color, Roughness=rough, **more)
        if height is not None:
            self.set(Normal=self.bump(height, depth))
        return self.m


# ------------------------------------------------------------------------------------------------------------- materials
def _hex(c, k):
    """Hex colour lighter (k > 1) or darker."""
    v = [min(255, max(0, round(int(c[i:i + 2], 16) * k))) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(v)


def wood(color="#8a5a3b", dark=None, light=None, along="x", scale=1.0, rough=0.55, rings=1.0, name="wood", **finish):
    """Oiled wood with broad, cartoonish grain running along an axis."""
    g = Graph(name)
    dark, light = dark or _hex(color, 0.62), light or _hex(color, 1.22)
    k = {"x": (0.10, 1, 1), "y": (1, 0.10, 1), "z": (1, 1, 0.10)}[along]
    p = g.scaled(tuple(scale * a for a in k))
    warp = g.noise(0.55, 2, 0.5, vec=p)
    x, y, z = g.axes(p)
    across = {"x": g.add(y, g.mul(z, 0.7)), "y": g.add(x, g.mul(z, 0.7)), "z": g.add(x, g.mul(y, 0.7))}[along]
    band = g.math("SINE", g.add(g.mul(across, 5.2 * rings), g.mul(warp, 21.0)))
    band = g.linear(band, -1, 1)
    fibre = g.noise(9.0, 4, 0.6, vec=p)
    streak = g.noise(2.2, 3, 0.55, vec=p)
    f = g.add(g.mul(band, 0.34), g.add(g.mul(fibre, 0.34), g.mul(streak, 0.44)))
    c = g.ramp(f, [(0.28, dark), (0.52, color), (0.80, light)])
    h = g.add(g.mul(fibre, 0.5), g.mul(band, 0.5))
    return g.finish(c, g.linear(fibre, 0.2, 0.8, rough + 0.10, rough - 0.08), h, 0.012, **{"edge": light, "edge_amount": 0.5, **finish})


def painted(color, under="#c9a77c", rough=0.5, wear=0.5, strokes=1.0, along="x", name="painted", **finish):
    """Brushed paint on wood; the wood shows where edges have been rubbed bare."""
    g = Graph(name)
    k = {"x": (0.35, 4, 4), "y": (4, 0.35, 4), "z": (4, 4, 0.35)}[along]
    brush = g.noise(2.6 * strokes, 4, 0.6, vec=g.scaled(k))
    blot = g.noise(0.7, 2, 0.5)
    c = g.ramp(g.add(g.mul(brush, 0.6), g.mul(blot, 0.4)), [(0.30, _hex(color, 0.80)), (0.52, color), (0.78, _hex(color, 1.16))])
    if wear:
        chip = g.mul(g.edges(0.10), g.step(g.noise(3.2, 4, 0.65), 0.60 - 0.18 * wear, 0.66 - 0.12 * wear))
        c = g.mix(c, under, chip)
        rough = g.linear(chip, 0, 1, rough, 0.8)
    return g.finish(c, rough, brush, 0.010, **{"edge_amount": 0.28, **finish})


def cloth(color, thread=34.0, rough=0.88, name="cloth", **finish):
    """Woven book cloth or canvas."""
    g = Graph(name)
    x, y, z = g.axes()
    wave = lambda a: g.linear(g.math("SINE", g.mul(a, thread * 6.2832 * 0.5)), -1, 1)
    a = g.max(g.mul(wave(g.add(x, g.mul(z, 0.31))), 1.0), g.mul(wave(g.add(y, g.mul(z, 0.53))), 1.0))
    slub = g.noise(9.0, 3, 0.6, vec=g.scaled((1, 0.25, 1)))
    blot = g.noise(0.9, 3, 0.55)
    f = g.add(g.mul(blot, 0.50), g.add(g.mul(slub, 0.36), g.mul(a, 0.14)))
    c = g.ramp(f, [(0.28, _hex(color, 0.76)), (0.50, color), (0.76, _hex(color, 1.20))])
    return g.finish(c, rough, a, 0.012, **{"edge_amount": 0.5, "edge_width": 0.12, **finish})


def felt(color, rough=0.95, name="felt", **finish):
    """Thick wool felt: soft blotches and fibres."""
    g = Graph(name)
    fuzz = g.noise(26.0, 5, 0.7, 0.6)
    blot = g.noise(1.4, 4, 0.6)
    c = g.ramp(g.add(g.mul(fuzz, 0.5), g.mul(blot, 0.5)), [(0.30, _hex(color, 0.80)), (0.50, color), (0.72, _hex(color, 1.16))])
    return g.finish(c, rough, fuzz, 0.03, **{"edge_amount": 0.25, "Sheen_Weight": 0.25, **finish})


def paper(color="#f1e4c8", rough=0.9, name="paper", **finish):
    g = Graph(name)
    tooth = g.noise(30.0, 4, 0.6)
    blot = g.noise(1.1, 4, 0.6)
    c = g.ramp(g.add(g.mul(tooth, 0.3), g.mul(blot, 0.7)), [(0.30, _hex(color, 0.88)), (0.50, color), (0.75, _hex(color, 1.04))])
    return g.finish(c, rough, tooth, 0.006, **{"edge_amount": 0.3, "dirt": 0.45, **finish})


def pages(color="#f1e4c8", sheets=22.0, name="pages", **finish):
    """The cut edge of a stack of paper: thin wavy lines, stacked along z."""
    g = Graph(name)
    x, y, z = g.axes()
    zz = g.add(z, g.mul(g.sub(g.noise(0.9, 2, 0.5), 0.5), 0.05))
    line = g.noise(1.0, 2, 0.8, vec=g.vec(g.mul(x, 0.25), g.mul(y, 0.25), g.mul(zz, sheets)))
    c = g.ramp(line, [(0.30, _hex(color, 0.66)), (0.46, _hex(color, 0.93)), (0.62, color)])
    return g.finish(c, 0.92, line, 0.03, **{"edge_amount": 0.0, "dirt": 0.5, "dirt_width": 0.22, **finish})


def card(color="#c9a77c", rough=0.85, name="card", **finish):
    """Cardboard: speckled, fibres, a few lighter scuffs."""
    g = Graph(name)
    speck = g.noise(34.0, 3, 0.7)
    blot = g.noise(1.6, 4, 0.6)
    c = g.ramp(g.add(g.mul(speck, 0.45), g.mul(blot, 0.55)), [(0.30, _hex(color, 0.80)), (0.50, color), (0.72, _hex(color, 1.12))])
    return g.finish(c, rough, speck, 0.006, **{"edge": _hex(color, 1.35), "edge_amount": 0.6, **finish})


def cork(color="#c08c55", name="cork", **finish):
    g = Graph(name)
    big, small = g.cell_color(4.2), g.cell_color(11.0)
    pit = g.step(g.cells(6.5), 0.10, 0.22)
    c = g.ramp(g.add(g.mul(big, 0.6), g.mul(small, 0.4)), [(0.10, _hex(color, 0.66)), (0.45, color), (0.90, _hex(color, 1.22))])
    c = g.mix(_hex(color, 0.42), c, pit)
    return g.finish(c, 0.92, g.add(g.mul(pit, 0.7), g.mul(small, 0.3)), 0.03, **finish)


def terracotta(color="#c4694a", name="terracotta", **finish):
    """Unglazed clay with turning marks and a chalky bloom."""
    g = Graph(name)
    x, y, z = g.axes()
    turn = g.noise(1.0, 3, 0.6, vec=g.vec(0.0, 0.0, g.mul(z, 9.0)))
    bloom = g.step(g.noise(1.5, 5, 0.65, 0.4), 0.50, 0.72)
    grit = g.noise(24.0, 3, 0.6)
    c = g.ramp(g.add(g.mul(turn, 0.5), g.mul(grit, 0.5)), [(0.30, _hex(color, 0.80)), (0.50, color), (0.72, _hex(color, 1.14))])
    c = g.mix(c, "#e6c9b4", g.mul(bloom, 0.40))
    return g.finish(c, 0.86, g.add(g.mul(turn, 0.6), g.mul(grit, 0.4)), 0.022, **{"edge": "#e3a183", "edge_amount": 0.6, **finish})


def enamel(color, rough=0.24, chips=0.5, name="enamel", **finish):
    """Glossy enamel on tin, with a few chips down to dark metal on the edges."""
    g = Graph(name)
    blot = g.noise(1.2, 3, 0.5)
    c = g.ramp(blot, [(0.30, _hex(color, 0.88)), (0.55, color), (0.80, _hex(color, 1.08))])
    if chips:
        chip = g.mul(g.edges(0.09), g.step(g.noise(3.0, 5, 0.7), 0.66 - 0.10 * chips, 0.69 - 0.10 * chips))
        c = g.mix(c, "#3a3340", chip)
        rough = g.linear(chip, 0, 1, rough, 0.7)
    return g.finish(c, rough, g.noise(2.0, 2, 0.4), 0.010, **{"edge_amount": 0.25, "Specular_IOR_Level": 0.5, **finish})


def glaze(color, second=None, rough=0.22, name="glaze", **finish):
    """Hand-thrown pottery: uneven, slightly speckled glaze."""
    g = Graph(name)
    x, y, z = g.axes()
    turn = g.noise(1.0, 2, 0.5, vec=g.vec(0.0, 0.0, g.mul(z, 5.0)))
    speck = g.step(g.cells(7.0), 0.10, 0.05)
    c = g.ramp(g.add(g.mul(turn, 0.6), g.mul(g.noise(1.6, 3, 0.5), 0.4)), [(0.30, _hex(color, 0.82)), (0.52, color), (0.78, _hex(color, 1.12))])
    c = g.mix(c, second or _hex(color, 0.45), g.mul(speck, 0.6))
    return g.finish(c, rough, turn, 0.02, **{"edge_amount": 0.4, "Specular_IOR_Level": 0.5, **finish})


def wax(color, rough=0.42, name="wax", **finish):
    g = Graph(name)
    c = g.ramp(g.noise(1.3, 3, 0.5), [(0.30, _hex(color, 0.84)), (0.52, color), (0.78, _hex(color, 1.12))])
    return g.finish(c, rough, g.noise(2.6, 3, 0.5), 0.025, **{"edge_amount": 0.45, "edge_width": 0.16, "Subsurface_Weight": 0.0, **finish})


def metal(color="#c99a4b", rough=0.38, brushed=True, name="metal", **finish):
    """Old brass or tin: warm, soft, never chrome."""
    g = Graph(name)
    b = g.noise(3.0, 4, 0.6, vec=g.scaled((1, 1, 12) if brushed else (3, 3, 3)))
    age = g.step(g.noise(1.8, 4, 0.6), 0.45, 0.75)
    c = g.mix(g.ramp(b, [(0.30, _hex(color, 0.82)), (0.60, color)]), _hex(color, 0.55), g.mul(age, 0.35))
    return g.finish(c, g.linear(b, 0.2, 0.8, rough + 0.14, rough - 0.06), b, 0.006, **{"Metallic": 0.85, "edge_amount": 0.5, **finish})


def sugar(color, name="sugar", **finish):
    """Gumdrop: deep, clear colour under a crust of fine sugar grains."""
    g = Graph(name)
    fine, coarse = g.cell_color(34.0), g.cell_color(21.0)
    crust = g.linear(g.noise(1.8, 3, 0.55), 0.30, 0.70, 0.35, 1.0)
    c = g.ramp(g.noise(1.2, 2, 0.5), [(0.30, _hex(color, 0.72)), (0.62, color)])
    c = g.mix(c, _hex(color, 1.5), g.mul(g.step(fine, 0.35, 0.85), 0.45))
    c = g.mix(c, "#fffaf0", g.mul(g.step(coarse, 0.74, 0.86), g.mul(crust, 0.85)))
    h = g.add(g.mul(g.sub(1.0, g.cells(34.0)), 0.5), g.mul(g.sub(1.0, g.cells(21.0)), 0.5))
    return g.finish(c, g.linear(fine, 0, 1, 0.50, 0.22), h, 0.022, **{"edge_amount": 0.0, "dirt": 0.25, **finish})


def yarn(color, strand=5.0, name="yarn", **finish):
    """Wool threads lying side by side along z-rotated lines; model the ball or skein itself with geometry."""
    g = Graph(name)
    x, y, z = g.axes()
    tw = g.linear(g.math("SINE", g.mul(g.add(g.add(x, y), g.mul(z, 1.6)), strand * 6.2832)), -1, 1)
    fuzz = g.noise(24.0, 4, 0.7)
    c = g.ramp(g.add(g.mul(tw, 0.45), g.mul(fuzz, 0.55)), [(0.25, _hex(color, 0.70)), (0.50, color), (0.78, _hex(color, 1.20))])
    return g.finish(c, 0.95, g.add(g.mul(tw, 0.7), g.mul(fuzz, 0.3)), 0.03, **{"edge_amount": 0.2, "Sheen_Weight": 0.3, **finish})


def flat(color, rough=0.7, name="flat", **more):
    """One plain colour, for tiny parts."""
    g = Graph(name)
    more.setdefault("Specular_IOR_Level", 0.35)
    return g.set(Base_Color=color, Roughness=rough, **more)
