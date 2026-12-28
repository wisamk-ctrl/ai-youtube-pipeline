"""confidential-file-drawer, Blender Cycles: the open top drawer of an old enamelled steel filing cabinet, packed with worn card folders.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything is a pure function of the frame number:
  the drawer rolls 20 cm further out, rests, rolls back and rests, eased at both ends; the folders lag behind it and settle one
  after another (damped swings driven by the drawer's acceleration, solved over whole loops until they repeat); the second key on
  the ring swings at its own 2.4 swings a second after the slide's stop is met; dust drifts on closed paths; the camera follows
  the drawer half way and makes one small closed ellipse.
Gold once: the brass cylinder lock and its two small keys. No letter, digit or logo: labels carry upright strokes only.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.

Metres, real size. x to the right, y into the cabinet, z up; the cabinet's face is y = 0, its top 1.32 m. Drawer front 395 x 290 mm.
"""
import argparse, math, os, random, time
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=0)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--border", default=""); ap.add_argument("--loop-only", action="store_true")   # border: x0,x1,y0,y1 as fractions, look development only
A = ap.parse_args()
A.end = A.end or A.start
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300

import bpy
from mathutils import Vector, Matrix, Quaternion
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
MM = 0.001

# ── helpers ──────────────────────────────────────────────────────────────────
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
class G:
    """A small node-graph writer."""
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.N = s.m.node_tree.nodes; s.L = s.m.node_tree.links
        s.b = s.N["Principled BSDF"]; s.co = s.N.new("ShaderNodeTexCoord").outputs["Object"]
    def put(s, sock, v):
        if hasattr(v, "is_output"): s.L.new(v, sock)
        else: sock.default_value = v
    def set(s, **k):
        for n, v in k.items(): s.put(s.b.inputs[n.replace("_", " ")], v)
    def attr(s, n):
        a = s.N.new("ShaderNodeAttribute"); a.attribute_name = n; return a.outputs["Fac"]
    def noise(s, scale, detail=2.0, stretch=None, vec=None, rough=0.5):
        n = s.N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
        v = vec or s.co
        if stretch:
            mp = s.N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; s.L.new(v, mp.inputs[0]); v = mp.outputs[0]
        s.L.new(v, n.inputs["Vector"]); return n.outputs["Fac"]
    def ramp(s, x, a, b, c=0.0, d=1.0):
        r = s.N.new("ShaderNodeMapRange"); r.interpolation_type = 'SMOOTHSTEP'
        for i, v in enumerate((a, b, c, d)): r.inputs[i + 1].default_value = v
        s.put(r.inputs[0], x); return r.outputs[0]
    def math(s, op, a, b=0.0):
        n = s.N.new("ShaderNodeMath"); n.operation = op; s.put(n.inputs[0], a); s.put(n.inputs[1], b); return n.outputs[0]
    def mix(s, f, a, b):
        n = s.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def bump(s, h, strength, dist, prev=None):
        b = s.N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = dist
        s.L.new(h, b.inputs["Height"])
        if prev: s.L.new(prev, b.inputs["Normal"])
        return b.outputs[0]
def mesh(name, v, f, mats, parent=None, smooth=True, attrs=None, midx=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in v] if not isinstance(v, np.ndarray) else v.tolist(), [], f.tolist() if isinstance(f, np.ndarray) else f); me.update()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(m)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if midx is not None: me.polygons.foreach_set("material_index", midx)
    for k, a in (attrs or {}).items():
        at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set("value", np.asarray(a, np.float32).ravel())
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if parent: o.parent = parent
    return o
BF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def boxes(name, items, mat, parent=None, bevel=0.0, seg=3):
    """items = [(x0, x1, y0, y1, z0, z1)] in metres."""
    v, f = [], []
    for x0, x1, y0, y1, z0, z1 in items:
        n = len(v); v += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f += [tuple(n + i for i in q) for q in BF]
    o = mesh(name, v, f, mat, parent, smooth=bool(bevel))
    if bevel:
        b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = seg; b.harden_normals = True
    return o
def blur(a, s):
    r = int(3 * s) + 1; k = np.exp(-(np.arange(-r, r + 1) / s) ** 2 / 2); k /= k.sum()
    a = np.pad(a, r, mode="edge")
    a = np.apply_along_axis(lambda x: np.convolve(x, k, "valid"), 0, a)
    return np.apply_along_axis(lambda x: np.convolve(x, k, "valid"), 1, a)
def rrect(u, v, cu, cv, hu, hv, r):
    """Distance inside a rounded rectangle (positive inside), mm."""
    x, y = np.abs(u - cu) - hu + r, np.abs(v - cv) - hv + r
    return -(np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r)
def dome(d, h, R, wall=0.35):
    """The height of a body h high with a fillet R along its edge, d mm in from the edge. Its wall has a little draft."""
    q = np.clip(d - wall, 0, R); t = h - R + np.sqrt(np.maximum(R * R - (R - q) ** 2, 0))
    return np.where(d < wall, np.clip(d / wall, 0, 1) * (h - R), t)
def field(name, u, v, h, keep, mats, parent, y0=0.0, attrs=None, midx=None):
    """A height field on the door: u to the right, v up, h toward the lens (mm)."""
    nu, nv = len(u), len(v); U, V = np.meshgrid(u, v)
    P = np.stack([U, -(h + y0), V], -1).reshape(-1, 3) * MM
    i = np.arange(nu * nv).reshape(nv, nu); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1)
    k = keep[:-1, :-1] | keep[1:, 1:] | keep[:-1, 1:] | keep[1:, :-1]
    mi = None if midx is None else midx[:-1, :-1][k].ravel()
    return mesh(name, P, q[k], mats, parent, attrs=attrs, midx=mi)
def convex(h, s, gain):
    b = blur(h, s); l = np.zeros_like(b)
    l[1:-1, 1:-1] = 4 * b[1:-1, 1:-1] - b[:-2, 1:-1] - b[2:, 1:-1] - b[1:-1, :-2] - b[1:-1, 2:]
    return np.clip(l * gain, 0, 1)

def steel(name, col, rough, grain=(2600, 1, 26), scale=1.0, amt=0.10, bump=0.10, polar=None):
    """Bare satin metal: a fine grain in one direction, oil from hands, scratches in 'scr'."""
    g = G(name)
    if polar:                                   # turned on a lathe: the grain runs round the centre
        sub = g.N.new("ShaderNodeVectorMath"); sub.operation = 'SUBTRACT'; g.L.new(g.co, sub.inputs[0]); sub.inputs[1].default_value = polar
        ln = g.N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; g.L.new(sub.outputs[0], ln.inputs[0])
        cb = g.N.new("ShaderNodeCombineXYZ"); g.L.new(ln.outputs["Value"], cb.inputs[0]); gr = g.noise(5200, 2, vec=cb.outputs[0])
    else: gr = g.noise(scale, 2, grain)
    oil = g.ramp(g.noise(46, 4), 0.36, 0.68); scr = g.attr("scr")
    r = g.math('ADD', g.math('ADD', rough - 0.05, g.math('MULTIPLY', oil, 0.14)), g.math('MULTIPLY', g.math('SUBTRACT', gr, 0.5), amt * 2))
    r = g.math('ADD', r, g.math('MULTIPLY', scr, 0.18))
    grime = g.math('MULTIPLY', g.attr("grime"), 0.85)
    g.set(Metallic=1.0, Base_Color=g.mix(grime, g.mix(g.math('MULTIPLY', oil, 0.25), lin(col), lin("#6f6a62")), lin("#0d0c0b")), Roughness=r,
          Normal=g.bump(scr, 0.35, -0.00006, g.bump(gr, bump, 0.00002)))
    return g.m
def scratches(shape, u, v, lines):
    from PIL import Image, ImageDraw
    k = 3; im = Image.new("L", (shape[1] * k, shape[0] * k), 0); dr = ImageDraw.Draw(im)
    for (a, b), (c, e), op, w in lines:
        X = lambda q: (q - u[0]) / (u[1] - u[0]) * k; Y = lambda q: (q - v[0]) / (v[1] - v[0]) * k
        dr.line([X(a), Y(b), X(c), Y(e)], fill=int(255 * op), width=w)
    return np.asarray(im.resize((shape[1], shape[0]), Image.BOX), np.float32) / 255
def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = [c * MM for c in loc]; o.parent = parent; return o
def grid(m, n, close=True):
    """Quads of an m x n vertex grid; the second index runs round and closes."""
    i = np.arange(m * n).reshape(m, n); j = np.roll(i, -1, 1) if close else i[:, 1:]; i = i if close else i[:, :-1]
    return np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)

RINGM = steel("ring", "#8f9193", 0.24, grain=(900, 900, 900), amt=0.05, bump=0.05)
def brass():
    """Worn brass: one even tone, only its polish changes."""
    g = G("brass"); scr = g.attr("scr"); gr = g.noise(1.0, 2, (160, 900, 2600)); hand = g.ramp(g.noise(120, 3), 0.35, 0.68)
    r = g.math('ADD', g.math('ADD', 0.27, g.math('MULTIPLY', hand, 0.10)), g.math('MULTIPLY', g.math('SUBTRACT', gr, 0.5), 0.12))
    g.set(Metallic=1.0, Base_Color=g.mix(g.math('MULTIPLY', g.attr("grime"), 0.80), lin("#ac8a42"), lin("#2a1a08")), Roughness=g.math('ADD', r, g.math('MULTIPLY', scr, 0.15)),
          Normal=g.bump(scr, 0.40, -0.00006, g.bump(gr, 0.10, 0.00002))); return g.m
BRASS = brass()
def smin(a, b, k): h_ = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h_) + a * h_ - k * h_ * (1 - h_)
def key(name, mat, parent, bow, thick, seed, cuts, blade, hole, loc, flip=1):
    """A coined key: v = 0 at the shoulder, the bow on one side and the cut blade on the other. Two mirrored height fields."""
    s = .11; hw, r0 = bow["w"], bow["len"]; u = np.arange(-hw - 1, hw + 1.01, s); v = np.arange(-r0 - 1, blade + 1.01, s); U, V = np.meshgrid(u, v)
    b_ = bow["sdf"](U, V); neck = rrect(U, V, 0, -2.2, 5.6, 2.9, 1.2)
    edge = np.interp(v, np.arange(len(cuts)) * 2.6 + 3.2, cuts, left=0, right=cuts[-1])[:, None]                # the bitting: how deep each cut goes
    bl = np.minimum(np.minimum(4.2 - np.abs(U), U + 4.2 - edge), np.minimum(blade - .3 - V - .55 * np.abs(U + .5), V + 3)); body = -smin(-b_, -neck, 2.2); d = np.maximum(body, bl)
    ro = np.hypot(U, V - hole[0]); d = np.minimum(d, ro - hole[1]); t = thick / 2; h = dome(d, t, .42, .06) + bow["crown"] * np.clip(1 - (np.hypot(U, V + r0 * .55) / (hw * 1.15)) ** 2, 0, 1)
    inner = np.minimum(b_ - 2.0, ro - hole[1] - 1.5); q = np.clip(inner / 1.0, 0, 1); h = h - bow["coin"] * q * q * (3 - 2 * q)                     # the coined hollow of the bow
    gv = (V > -1) & (np.abs(U - 1.0) < .85) & (d > .2); h = h - .5 * np.clip((.85 - np.abs(U - 1.0)) / .3, 0, 1) * np.clip((V + .5) / 1.5, 0, 1) * (V > -.5)          # the milled groove
    gm = np.clip(np.exp(-((inner - .75) / .35) ** 2) * .9 * bow["coin"] + .6 * gv * (np.abs(np.abs(U - 1.0) - .7) < .22), 0, 1)
    for m, y in ((1, 0), (-1, 1)):
        rr = random.Random(seed + y); L_ = [((a := rr.uniform(-hw, hw), b := rr.uniform(-r0, blade)), (a + rr.gauss(0, 2.4), b + rr.gauss(0, 3.4)), rr.uniform(.2, 1), rr.choice((1, 1, 2))) for _ in range(150)]
        o = field(name, u, v, h, d > 0, mat, parent, attrs={"scr": scratches(h.shape, u, v, L_), "grime": gm}); o.location = [c * MM for c in loc]
        o.scale = (1, m, flip)
g = G("black"); g.set(Base_Color=(0.004, 0.004, 0.004, 1), Roughness=0.6); BLACK = g.m
E = lambda k, d: float(os.environ.get(k, d))                                 # look development only
def card(name, cols, dark, rub, tape=None):
    """Folder card, used for years: fibres, broad faint smears, handling dirt toward the edges, the skin worn pale at the very edge."""
    g = G(name); P = g.co; e = g.attr("edge"); tn = g.attr("tone"); fib = g.noise(850, 3, (1, 1, 2.6), rough=.65); big = g.noise(15, 4, rough=.62); mid = g.noise(120, 3)
    c = g.mix(tn, lin(cols[0]), lin(cols[1])); c = g.mix(g.ramp(big, .34, .70, 0, .55), c, lin(dark)); c = g.mix(g.ramp(fib, .36, .68, .34, 0), c, lin(dark))
    dirt = g.math('MULTIPLY', g.ramp(e, .10, .75), g.ramp(g.noise(34, 4, rough=.65), .38, .66, .10, .70)); c = g.mix(dirt, c, lin("#4c3a26"))
    j = g.math('ADD', e, g.math('MULTIPLY', g.math('SUBTRACT', g.noise(130, 6, rough=.8), .5), 1.7)); c = g.mix(g.ramp(j, .84, 1.25, 0, .55), c, lin(rub))
    cr = g.math('MULTIPLY', g.attr("crease"), g.ramp(mid, .35, .6, .35, 1)); c = g.mix(g.math('MULTIPLY', cr, .6), c, lin(rub)); ro = g.ramp(big, .35, .68, .62, .76)
    tp = g.attr("tape"); wv = g.math('MULTIPLY', g.noise(1.0, 1, (2600, 2600, 300)), g.noise(1.0, 1, (300, 300, 2600)))                 # cloth tape: a dull woven strip, frayed pale at its edge
    c = g.mix(g.ramp(tp, .4, .6), c, g.mix(g.ramp(g.noise(60, 4, rough=.7), .5, .75, 0, .5), g.mix(g.ramp(e, .7, 1.0, 0, .5), lin("#3a2a22"), lin("#7a6a58")), lin("#241b17")))
    n = g.bump(g.math('ADD', g.math('MULTIPLY', big, 2.0), mid), .40, .0003); n = g.bump(fib, .40, .00006, n); n = g.bump(g.math('MULTIPLY', wv, tp), .5, .00015, n); n = g.bump(tp, .5, .0004, n)
    g.set(Base_Color=c, Roughness=ro, Specular_IOR_Level=.28, Normal=n); return g.m
MANILA = card("manila", ("#8d7a58", "#a28e6a"), "#6b5a40", "#c0aa80")
GREEN = card("greycard", ("#4c5a50", "#62706a"), "#37433c", "#9aa394")
BUFF = card("oldbuff", ("#7c6a4e", "#8b7a60"), "#594a34", "#b7a585")
def paper():
    """Sheets, each its own tone: some white, some yellowed, a few grey-blue or pink copies. Fibres along the cut edge."""
    g = G("paper"); tn = g.attr("tone"); c = g.mix(g.ramp(tn, 0, .75), lin("#a89c80"), lin("#b4b0a4")); c = g.mix(g.ramp(tn, .86, .90), c, lin("#8d9a9c")); c = g.mix(g.ramp(tn, .955, .965), c, lin("#a8897c"))
    big = g.noise(24, 4, rough=.65); fib = g.noise(900, 3, rough=.7); c = g.mix(g.ramp(big, .42, .72, 0, .45), c, lin("#76684c")); c = g.mix(g.math('MULTIPLY', g.attr("edge"), g.ramp(fib, .40, .66, .0, .42)), c, lin("#5d5038"))
    g.set(Base_Color=c, Roughness=.82, Specular_IOR_Level=.2, Normal=g.bump(fib, .35, .00005, g.bump(big, .3, .0006))); return g.m
PAPER = paper()
def enamel(name, col, col2, chip=1.0, rough=.36):
    """Thick stove enamel on a box: orange peel, broad hand smears; rubbed to primer, then to old steel, along edges and in a few chips.
    The box's half sizes ride on the object ('hs'); the middle one of the three distances to its faces is the distance to an edge."""
    g = G(name); at = g.N.new("ShaderNodeAttribute"); at.attribute_type = 'OBJECT'; at.attribute_name = "hs"
    ab = g.N.new("ShaderNodeVectorMath"); ab.operation = 'ABSOLUTE'; g.L.new(g.co, ab.inputs[0]); sb = g.N.new("ShaderNodeVectorMath"); sb.operation = 'SUBTRACT'; g.L.new(at.outputs["Vector"], sb.inputs[0]); g.L.new(ab.outputs[0], sb.inputs[1])
    sp = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(sb.outputs[0], sp.inputs[0]); a, b, c = sp.outputs
    e = g.math('MAXIMUM', g.math('MINIMUM', a, b), g.math('MINIMUM', g.math('MAXIMUM', a, b), c)); e = g.math('DIVIDE', e, .001)
    n = g.noise(190, 5, rough=.68); n2 = g.noise(26, 2); w = g.math('ADD', g.ramp(e, 0, 4.0, .46, 0), g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', n, .5), 1.25), g.math('MULTIPLY', g.math('SUBTRACT', n2, .5), 1.1)))
    w = g.math('ADD', w, .07 * chip - .03); pr = g.ramp(w, .44, .47); st = g.ramp(w, .53, .58)
    big = g.ramp(g.noise(9, 4, rough=.6), .36, .68); smear = g.ramp(g.noise(13, 4, (1.4, 1, .6)), .38, .68)
    co_ = g.mix(big, lin(col), lin(col2)); dust = g.ramp(g.noise(1500, 1), .73, .77, 0, .22); co_ = g.mix(dust, co_, lin("#8b8778"))
    co_ = g.mix(pr, co_, lin("#5a4636")); co_ = g.mix(st, co_, g.mix(g.ramp(n, .55, .72), lin("#86807a"), lin("#4a3a30")))
    r = g.math('ADD', g.math('ADD', rough, g.math('MULTIPLY', smear, .13)), g.math('MULTIPLY', pr, .16))
    nr = g.bump(g.noise(520, 1.5), .16, .00012); nr = g.bump(pr, .7, -.00022, nr); g.set(Base_Color=co_, Roughness=r, Metallic=g.math('MULTIPLY', st, .85), Normal=nr); return g.m
ENAMEL = enamel("enamel", "#2c3733", "#37433d"); ENBG = enamel("enamel_bg", "#2b3532", "#38433e", .4)
RAIL = steel("rail", "#77787a", .32, grain=(18, 900, 1800), amt=.10, bump=.12); FRAME = steel("frame", "#86837d", .30, grain=(60, 900, 1600), amt=.10, bump=.12); TAGST = steel("tagst", "#6d6a64", .36, grain=(200, 900, 1600), amt=.10, bump=.12)
def ebox(name, x0, x1, y0, y1, z0, z1, mat, parent=None, bevel=.0025, seg=4):
    hs = ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2); o = boxes(name, [(-hs[0], hs[0], -hs[1], hs[1], -hs[2], hs[2])], mat, parent, bevel, seg)
    o.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); o["hs"] = [float(h) for h in hs]; return o
def printed(name, w, h, seed, paper_="#6f6a59", ink="#25231f", rows=1):
    """A label with plain upright strokes and dots on straight lines at one pitch."""
    from PIL import Image, ImageDraw, ImageFilter
    k = 14; W_, H_ = int(w * k), int(h * k); r = random.Random(seed); im = Image.new("RGB", (W_, H_), tuple(int(paper_[i:i + 2], 16) for i in (1, 3, 5))); d = ImageDraw.Draw(im); I = tuple(int(ink[i:i + 2], 16) for i in (1, 3, 5))
    ph = H_ / rows; p = max(12, int(ph * .16)); lw = max(4, int(p * .36))
    for j in range(rows):
        x = k * 4; y = int((j + .74) * ph); end = W_ * r.uniform(.62, .90)
        while x < end:
            for _ in range(r.randrange(2, 7)): d.line([(x, y), (x, y - ph * .46 * r.choice((.55, .55, .55, 1)))], fill=I, width=lw); x += p
            x += p * 1.5
    a = np.ones((H_, W_, 4), np.float32); a[..., :3] = np.asarray(im.filter(ImageFilter.GaussianBlur(1)), np.float32) / 255
    b = bpy.data.images.new(name, W_, H_); b.pixels.foreach_set(a[::-1].ravel()); b.update(); b.pack()
    g = G(name); t = g.N.new("ShaderNodeTexImage"); t.image = b; t.extension = 'EXTEND'; g.L.new(g.N.new("ShaderNodeUVMap").outputs[0], t.inputs[0])
    g.set(Base_Color=g.mix(g.ramp(g.noise(90, 4, rough=.7), .45, .75, 0, .5), t.outputs[0], lin("#4a4130")), Roughness=.7, Specular_IOR_Level=.25); return g.m
LABELS = [printed("lab%d" % i, 46, 9, 40 + i, p) for i, p in enumerate(("#6f6a59", "#66685f", "#756a50", "#5f665f"))]
def plate_uv(name, x0, x1, z0, z1, y, mat, parent):
    o = mesh(name, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 1, 2, 3)], mat, parent, smooth=False); uv = o.data.uv_layers.new(name="UVMap")
    for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = q
    return o

# ── folders ──────────────────────────────────────────────────────────────────
FW, FH = .300, .234                                                          # width and height of a folder's cover
class Bag:
    """One mesh per material and folder: thin curved sheets with real thickness."""
    def __init__(s): s.V, s.F, s.A, s.n = [], [], {k: [] for k in ("edge", "tone", "crease", "tape")}, 0
    def sheet(s, x0, x1, z0, z1, yf, th, nx, nz, rad=.004, tone=.5, bent=None, tape=None, hot=1.0):
        q = np.array([0, .0008, .0028, .0060]); xs = np.concatenate([x0 + q, np.linspace(x0 + .012, x1 - .012, nx), x1 - q[::-1]]); zs = np.concatenate([[z0], np.linspace(z0 + .012, z1 - .012, nz), z1 - q[::-1]])
        X, Z = np.meshgrid(xs, zs); e = np.minimum(np.minimum(X - x0, x1 - X), z1 - Z); edge = np.clip(1 - e / .0075, 0, 1) * hot
        for sx, cx in ((-1, x0 + rad), (1, x1 - rad)):                       # round the two upper corners
            dx, dz = (X - cx) * sx, Z - (z1 - rad); k = (dx > 0) & (dz > 0); m = np.maximum(dx, dz); h = np.hypot(dx, dz) + 1e-9; X = np.where(k, cx + sx * dx * m / h, X); Z = np.where(k, z1 - rad + dz * m / h, Z)
        Y = yf(X, Z); cr = np.zeros_like(X)
        if bent:                                                             # a dog-eared corner: folded over a soft crease
            c, ang = bent; d = ((X - x1 + c) + (Z - z1 + c)) / math.sqrt(2); a = np.clip(d / .012, 0, 1) * ang; dd = np.maximum(d, 0); back = dd * (1 - np.cos(a)); X = X - back / math.sqrt(2); Z = Z - back / math.sqrt(2); Y = Y - dd * np.sin(a); cr = np.exp(-((d - .002) / .0022) ** 2)
        tp = np.zeros_like(X) if tape is None else (X > x1 - tape).astype(float)
        m, n = X.shape; P = np.stack([X, Y - th / 2, Z], -1).reshape(-1, 3); Q = P + (0, th, 0); i = np.arange(m * n).reshape(m, n); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        loop = np.concatenate([i[0, :], i[1:, -1], i[-1, -2::-1], i[-2:0:-1, 0]]); L = len(loop); N = m * n
        rim = np.concatenate([P[loop], Q[loop]]); r0 = 2 * N; j = np.arange(L); k = np.roll(j, -1); fr = np.stack([r0 + j, r0 + L + j, r0 + L + k, r0 + k], -1)
        s.V += [P, Q, rim]; s.F += [f + s.n, f[:, ::-1] + N + s.n, fr[:, ::-1] + s.n]; s.n += 2 * N + 2 * L
        for kk, a in (("edge", edge), ("crease", cr), ("tape", tp)): a = a.ravel(); s.A[kk] += [a, a, a[loop], a[loop]]
        s.A["tone"].append(np.full(2 * N + 2 * L, tone))
    def done(s, name, mat, parent):
        if s.n: return mesh(name, np.concatenate(s.V), np.concatenate(s.F), mat, parent, attrs={k: np.concatenate(a) for k, a in s.A.items()})
def rope(name, pts, r, mat, parent, turns=170.0, close=False):
    """Twisted cotton string: two strands laid round each other along a smoothed path."""
    p = np.array(pts, float)
    for _ in range(3):                                                       # corner cutting
        a, b = (p, np.roll(p, -1, 0)) if close else (p[:-1], p[1:]); q = np.stack([.75 * a + .25 * b, .25 * a + .75 * b], 1).reshape(-1, 3); p = q if close else np.concatenate([p[:1], q, p[-1:]])
    if close: p = np.concatenate([p, p[:1]])
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; n = int(d[-1] / .0009); t = np.linspace(0, d[-1], n); p = np.stack([np.interp(t, d, p[:, i]) for i in range(3)], 1)
    T = np.gradient(p, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-12; u = np.array([.31, .52, .79]); U = np.zeros_like(p)
    for i in range(n): u = u - T[i] * u.dot(T[i]); u = u / np.linalg.norm(u); U[i] = u
    B = np.cross(T, U); k = 8; an = np.linspace(0, 2 * np.pi, k, endpoint=False); V, F = [], []
    for s in (0, math.pi):
        ph = t * turns * 2 * math.pi / 1.0 + s; C = p + .52 * r * (np.cos(ph)[:, None] * U + np.sin(ph)[:, None] * B); V.append((C[:, None] + .62 * r * (np.cos(an)[None, :, None] * U[:, None] + np.sin(an)[None, :, None] * B[:, None])).reshape(-1, 3)); F.append(grid(n, k) + (n * k if s else 0))
    return mesh(name, np.concatenate(V), np.concatenate(F), mat, parent)
g = G("string"); g.set(Base_Color=g.mix(g.ramp(g.noise(160, 4, rough=.7), .4, .7), lin("#8d8370"), lin("#5b5040")), Roughness=.85, Specular_IOR_Level=.2, Normal=g.bump(g.noise(3500, 2), .5, .0001)); STRING = g.m
def folder(name, parent, seed, thick, mat, tab=None, dh=0.0, bent=None, tape=None, tie=False, lab=0, coarse=False):
    """A card folder, pivot at the foot of its front cover. Returns (empty, thickness at the foot, thickness at the top)."""
    r = random.Random(seed); o = empty(name, parent); cb, pb = Bag(), Bag(); fan = r.uniform(.10, .34) if not tie else .03; th = .0010
    b1, b2, b3, p1, p2 = r.gauss(0, .0016), r.gauss(0, .0018), r.gauss(0, .0010), r.uniform(0, 6), r.uniform(0, 6); k = .35 if tie else 1.0
    def surf(off, own=0.0, op=0.0):
        return lambda X, Z: off * (1 + fan * np.clip(Z / FH, 0, 1.1) ** 1.4) + k * (b1 * np.sin(math.pi * Z / FH) * 1.4 + b2 * np.sin(X * 9 + p1) * (Z / FH) ** 2 + b3 * np.sin(X * 23 + Z * 9 + p2) * (Z / FH) ** 2) + own * np.sin(X * 14 + op) * (Z / FH) ** 3
    X0, X1 = -FW / 2 + r.gauss(0, .0016), FW / 2 + r.gauss(0, .0016); nx, nz = (8, 6) if coarse else (24, 18); tone = r.random()
    cb.sheet(X0 + r.uniform(0, .002), X1 - r.uniform(0, .003), 0, FH + dh - r.uniform(.004, .013), surf(0), th, nx, nz, .006, tone, bent, tape); y = th * .5
    while y < thick - .0012:
        t = min(.0022, max(.00042, r.lognormvariate(math.log(.00075), .55))); gap = r.choice((.00008, .00012, .0002, .0005)) if not tie else .00008; y += gap + t / 2; w = r.gauss(0, .0011); big_ = r.random() < .10
        x1 = X1 - .0060 + w + (r.uniform(.001, .0065) if big_ else 0) - (r.uniform(.004, .012) if r.random() < .10 else 0); zt = FH + dh - .0135 + r.gauss(0, .0014) + (r.uniform(.002, .007) if r.random() < .12 else 0) - (r.uniform(.003, .012) if r.random() < .12 else 0)
        pb.sheet(x1 - FW + .012, x1, .001, zt, surf(y, r.uniform(0, .00016), r.uniform(0, 6)), t, 8 if not coarse else 5, 7 if not coarse else 4, .0012, r.random()); y += t / 2
    y += .0004 + th / 2; cb.sheet(X0, X1, 0, FH + dh, surf(y), th, nx, nz, .006, tone, None, tape)
    if tab is not None:
        ty = surf(y); x0, x1 = tab - .031, tab + .031; z1 = FH + dh; cb.sheet(x0, x1, z1 - .008, z1 + .0125, ty, th * .98, 6, 2, .004, tone, hot=.6)
        c = empty(name + "_h", o); yy = float(ty(np.array(tab), np.array(z1 + .005))); c.location = (tab, yy, z1 + .0035); hw, hh = .0265, .0068           # a pressed steel holder, clipped over the tab
        slope = (float(ty(np.array(tab + .02), np.array(z1 + .005))) - float(ty(np.array(tab - .02), np.array(z1 + .005)))) / .04; c.rotation_euler = (0, 0, math.atan(slope))
        boxes("holder", [(-hw, hw, -.0021, .0014, hh - .0014, hh + .0008), (-hw, hw, -.0021, .0012, -hh - .0008, -hh + .0014), (-hw - .0010, -hw + .0018, -.0021, .0012, -hh - .0008, hh + .0008), (hw - .0018, hw + .0010, -.0021, .0012, -hh - .0008, hh + .0008), (-hw, hw, .0008, .0014, -hh, hh)], TAGST, c, .0005, 2)
        plate_uv("tab_label", -hw + .001, hw - .001, -hh + .0008, hh - .0008, -.0011, LABELS[lab % 4], c)
    cb.done(name + "_c", mat, o); pb.done(name + "_p", PAPER, o)
    if tie:                                                                  # string once round each way, a bow on the top edge
        s0 = surf(-.0022); s1 = surf(y + .0022); zt = FH + dh; f0 = lambda x, z: float(s0(np.array(x), np.array(z))); f1 = lambda x, z: float(s1(np.array(x), np.array(z))); xa, za = .052, zt - .062; Xr, Xl = X1 + .0022, X0 - .0022
        rope("tie_v", [(xa, f0(xa, .02), .0), (xa, f0(xa, .1), .1), (xa, f0(xa, zt - .02), zt - .02), (xa, f0(xa, zt), zt + .0012), (xa, (f0(xa, zt) + f1(xa, zt)) / 2, zt + .0012), (xa, f1(xa, zt), zt + .0018), (xa, f1(xa, zt - .02), zt - .02), (xa, f1(xa, .1), .1), (xa, f1(xa, .02), 0)], .0013, STRING, o)
        rope("tie_h", [(Xl, f0(Xl, za), za), (0, f0(0, za), za - .002), (xa, f0(xa, za) - .001, za), (.11, f0(.11, za), za + .001), (Xr, f0(Xr, za), za), (Xr + .0004, (f0(Xr, za) + f1(Xr, za)) / 2, za - .001), (Xr, f1(Xr, za), za), (0, f1(0, za), za), (Xl, f1(Xl, za), za)], .0013, STRING, o)
        ym = (f0(Xr, za) + f1(Xr, za)) / 2; K = lambda *q: [(Xr + .0016 - b * .001, ym + a * .001, za + c_ * .001) for a, b, c_ in q]      # the bow hangs at the open side, over the cut edges
        rope("knot", K((-3, .2, -1), (-1.6, -2, 2), (1.6, -2.4, 1.6), (3, .2, -1.2), (1, -1.6, -2.6), (-2.4, -1.4, -1.6)), .0014, STRING, o, close=True)
        rope("bow1", K((0, 0, 0), (6, -2.2, 3), (13, -2.4, -2), (15, -1.4, -12), (11, -1, -19), (6, -1.8, -10), (0, -1, 0)), .0012, STRING, o); rope("bow2", K((0, 0, 0), (-5, -2.2, 3), (-11, -2.4, -1), (-14, -1.6, -9), (-11, -1, -16), (-5, -1.8, -9), (0, -1, 0)), .0012, STRING, o)
        rope("end1", K((0, -1, 0), (2.5, -2.6, -10), (4, -1.4, -24), (3, -.8, -37)), .0012, STRING, o); rope("end2", K((0, -1, 0), (-2, -2.6, -12), (-4, -1.4, -21), (-7, -.8, -30)), .0012, STRING, o)
    return o, y + th, y * (1 + fan) + th

# ── the drawer ───────────────────────────────────────────────────────────────
TOPZ, ZD = 1.320, 1.020; drawer = empty("drawer"); drawer.location = (0, 0, ZD)   # local origin: middle of the front's face, at the drawer's floor
ebox("front", -.1975, .1975, 0, .024, -.015, .275, ENAMEL, drawer, .0042, 5)
ebox("front_panel", -.176, .176, -.0024, .004, .006, .254, ENAMEL, drawer, .0022, 4)
DL = .60; SW, SH = .1735, .108
for sx in (-1, 1):
    ebox("side", sx * SW - .0011, sx * SW + .0011, .020, DL, .0, SH, ENAMEL, drawer, .0009, 2); ebox("lip", sx * SW - .0046, sx * SW + .0046, .020, DL, SH - .004, SH + .0044, ENAMEL, drawer, .0040, 5)
    boxes("runner", [(sx * .1785 - .0035, sx * .1785 + .0035, .03, DL, .026, .030), (sx * .1785 - .0035, sx * .1785 + .0035, .03, DL, .052, .056), (sx * .1758 - .0008, sx * .1758 + .0008, .03, DL, .026, .056)], RAIL, drawer, .0008, 2)
    o = boxes("rivets", [(sx * .1758 - .004, sx * .1758 + .004, y - .004, y + .004, .037, .045) for y in np.arange(.07, DL, .12)], RAIL, drawer, .0038, 4)
ebox("floor", -SW, SW, .02, DL, -.002, .001, ENAMEL, drawer, .0006, 1); ebox("back", -SW, SW, DL - .002, DL, 0, SH, ENAMEL, drawer, .0006, 1)
mid = empty("slide"); mid.location = (0, 0, ZD)                               # the slide's middle member runs at half the drawer's speed
for sx in (-1, 1): boxes("slide", [(sx * .1845 - .0022, sx * .1845 + .0022, .25, .82, .031, .051)], RAIL, mid, .0010, 2)
# label frame, handle
LZ = .206; LX = -.012
boxes("lframe", [(LX - .047, LX + .047, -.0052, -.0018, LZ + .0225, LZ + .0275), (LX - .047, LX + .047, -.0052, -.0018, LZ - .0275, LZ - .0225), (LX - .052, LX - .044, -.0052, -.0018, LZ - .0275, LZ + .0275), (LX + .044, LX + .052, -.0052, -.0018, LZ - .0275, LZ + .0275)], FRAME, drawer, .0012, 3)
plate_uv("front_label", LX - .046, LX + .046, LZ - .0245, LZ + .0245, -.0034, printed("frontlab", 92, 49, 5, "#6d6757", rows=3), drawer)
def tubepath(name, pts, ra, rb, mat, parent, up=(0, 0, 1)):
    """An oval bar swept along a smoothed path; ra along 'up', rb across."""
    p = np.array(pts, float)
    for _ in range(4): a, b = p[:-1], p[1:]; q = np.stack([.75 * a + .25 * b, .25 * a + .75 * b], 1).reshape(-1, 3); p = np.concatenate([p[:1], q, p[-1:]])
    T = np.gradient(p, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; U = np.tile(np.array(up, float), (len(p), 1)); U -= T * (U * T).sum(1)[:, None]; U /= np.linalg.norm(U, axis=1)[:, None]; B = np.cross(T, U); k = 28; an = np.linspace(0, 2 * np.pi, k, endpoint=False)
    V = p[:, None] + ra * np.cos(an)[None, :, None] * U[:, None] + rb * np.sin(an)[None, :, None] * B[:, None]; return mesh(name, V.reshape(-1, 3), grid(len(p), k), mat, parent)
HZ = .128; tubepath("pull", [(LX - .060, -.001, HZ), (LX - .060, -.022, HZ), (LX - .054, -.031, HZ), (LX, -.033, HZ), (LX + .054, -.031, HZ), (LX + .060, -.022, HZ), (LX + .060, -.001, HZ)], .0072, .0042, FRAME, drawer)
for sx in (-1, 1): boxes("pull_foot", [(LX + sx * .060 - .009, LX + sx * .060 + .009, -.0056, -.0016, HZ - .0135, HZ + .0135)], FRAME, drawer, .0018, 4)

# the lock: a brass cylinder with a turned rim, its key in it, a second key on the ring
KX, KZ = .146, .213; lock = empty("lock", drawer); lock.location = (KX, -.0022, KZ)
def lathe(name, prof, mat, parent, n=96):
    """prof = [(radius, height toward the lens)] in mm."""
    an = np.linspace(0, 2 * np.pi, n, endpoint=False); p = np.array(prof) * MM; V = np.stack([p[:, 0:1] * np.cos(an), np.broadcast_to(-p[:, 1:2], (len(p), n)), p[:, 0:1] * np.sin(an)], -1); m = len(p)
    return mesh(name, V.reshape(-1, 3), grid(m, n)[:, ::-1], mat, parent, attrs={"scr": np.zeros(m * n), "grime": np.repeat([.0 if len(q) < 3 else q[2] for q in [tuple(x) for x in np.c_[np.array(prof), np.zeros(m)]]], n)})
arc = lambda cr, ch, R, a0, a1, k=8: [(cr + R * math.cos(math.radians(a)), ch + R * math.sin(math.radians(a))) for a in np.linspace(a0, a1, k)]
lathe("cyl", [(12.4, 0)] + arc(11.0, 4.2, 1.4, 0, 90) + arc(9.6, 5.0, .6, 90, 180, 5) + [(8.9, 3.9), (8.5, 3.7)], BRASS, lock)
lathe("cyl_plug", [(8.45, 3.0)] + arc(7.9, 4.2, .5, 0, 90, 5) + [(4.6, 4.75), (.01, 4.8)], BRASS, lock)
o = boxes("keyway", [(-.0012, .0012, -.0049, -.0030, -.0046, .0046)], BLACK, lock)
def bow_c(U, V): R = np.hypot(U, V + 10.2); return np.minimum(9.6 - R, 8.9 - np.abs(U))
turn = empty("turn", lock, (0, -7.6, 0)); turn.rotation_euler = Matrix(((0, 1, 0), (0, 0, 1), (1, 0, 0))).to_euler()   # the key's own axes: blade into the lock, bow upright
KEYB = {"w": 10, "len": 20.4, "sdf": bow_c, "crown": .45, "coin": .22}; HOLE = (-14.6, 2.6)
turn.rotation_mode = 'QUATERNION'
key("key_in", BRASS, turn, KEYB, 2.3, 21, [0, 1.2, .5, 1.6, .9], 12, HOLE, (0, 0, 0))
WR, RR = .62, 7.2; hang = empty("hang", lock, (0, -7.6 - 14.6, -2.6 + WR)); rc = -RR           # pivot: the lower edge of the hole
def coil():
    m, n = 200, 12; t = np.linspace(0, 4 * np.pi, m); an = np.linspace(0, 2 * np.pi, n, endpoint=False); P = np.zeros((m, n, 3)); off = np.interp(t, [0, 2 * np.pi - .5, 2 * np.pi + .5, 4 * np.pi], [-WR, -WR, WR, WR]) * 1.02; rad = RR + WR * np.cos(an)[None, :]; tt = t[:, None] + .8
    P[..., 0] = rad * np.cos(tt); P[..., 2] = rad * np.sin(tt) + rc; P[..., 1] = off[:, None] + WR * np.sin(an)[None, :]; mesh("coil", P.reshape(-1, 3) * MM, grid(m, n), RINGM, hang, attrs={"scr": np.zeros(m * n), "grime": np.zeros(m * n)})
coil(); spare = empty("spare", hang, (0, 0, rc - RR + WR)); sk = empty("spare_k", spare); sk.rotation_mode = 'QUATERNION'
key("key_two", BRASS, sk, KEYB, 2.3, 31, [0, .8, 1.7, .5, 1.3, .9], 17, HOLE, (0, 0, 0))
def basis(o, ax, loc=(0, 0, 0)):
    """ax: where the key's own x, y, z axes point."""
    o.rotation_quaternion = Matrix(ax).transposed().to_quaternion(); o.location = [c * MM for c in loc]
basis(turn, ((0, 0, 1), (1, 0, 0), (0, 1, 0)), (0, -7.6, 0))                    # blade (+z) into the lock (+y), width upright
basis(sk, ((0, 1, 0), (1, 0, 0), (0, 0, -1)), (0, 0, -(14.6 + 2.6 - .1)))       # blade down; the ring passes through its hole

# ── what is filed ────────────────────────────────────────────────────────────
FOL = []                                                                    # (object, foot y, thickness foot, thickness top, height, resting lean)
def fill():
    r = random.Random(17); y = .040; i = 0; tabs = [-.095, -.030, .035, .098]; last = 0
    while y < DL - .055 and i < 60:
        sp = {4: "tie", 2: "tape", 9: "tape", 16: "tape", 6: "bent", 13: "bent"}.get(i, ""); t = r.choice((.0045, .006, .008, .010, .013, .017)) * r.uniform(.85, 1.15); 
        if sp == "tie": t = .030
        if i in (1, 11): t = .021
        if i in (0, 3, 7): t = .006
        mt = GREEN if i in (1, 5, 8, 12, 13, 18, 22, 23) else BUFF if i in (4, 10, 17, 25) else MANILA; tb = None
        if sp != "tie" and r.random() < .86: last = (last + r.choice((1, 1, 2, 3))) % 4; tb = tabs[last] + r.uniform(-.004, .004)
        dh = {"tie": .017}.get(sp, r.gauss(0, .0022)); o, tf, tt = folder("f%02d" % i, drawer, 100 + i, t, mt, tb, dh, (r.uniform(.018, .024), math.radians(r.uniform(48, 72))) if sp == "bent" else None, r.uniform(.020, .028) if sp == "tape" else None, sp == "tie", i, coarse=i > 22)
        FOL.append((o, y, tf, tt, FH + dh, math.radians(r.gauss(6.2, 1.2)))); y += tf + r.choice((.0012, .002, .003, .0045)) + (.011 if i in (3, 7, 12, 17) else 0); i += 1
fill()

# ── the cabinets ─────────────────────────────────────────────────────────────
CW, CD, DH = .460, .680, .310                                               # a cabinet's width and depth, a drawer's pitch
def soft(name, col, rough, metallic=0.0):
    g = G(name); g.set(Base_Color=lin(col), Roughness=rough, Metallic=metallic); return g.m
BGLAB = soft("bglab", "#6a6656", .7); BGST = soft("bgst", "#7c7a75", .38, .9)
def cabinet(x, y, open_top=False, near=True, parent=None, levels=4):
    """x: its middle. A steel carcass with four drawer fronts, each with a label frame, a pull and a lock."""
    p = empty("cab", parent); p.location = (x, y, 0); h = CW / 2; m = ENAMEL if open_top else ENBG
    ebox("c_top", -h, h, -.004, CD, TOPZ - .020, TOPZ, m, p, .0035, 4)
    for s in (-1, 1): ebox("c_side", *sorted((s * h, s * (h - .022))), .0, CD, .03, TOPZ - .020, m, p, .0015, 2)
    ebox("c_back", -h, h, CD - .004, CD, .03, TOPZ - .02, m, p, .001, 1); ebox("c_kick", -h, h, .03, CD, 0, .03, m, p, .001, 1)
    for k in range(4):
        z1 = TOPZ - .025 - k * DH
        ebox("c_rail", -h + .02, h - .02, .002, .03, z1 - DH + .001, z1 - DH + .013, m, p, .001, 2)
        if (open_top and k == 0) or k >= levels: continue
        ebox("c_front", -.1975, .1975, -.024, 0, z1 - .290, z1, m, p, .0042, 4); ebox("c_panel", -.176, .176, -.0264, -.02, z1 - .269, z1 - .021, m, p, .0022, 3); zz = z1 - .275
        fr, lb = (FRAME, LABELS[k % 4]) if near else (BGST, BGLAB)
        boxes("c_lframe", [(LX - .047, LX + .047, -.0292, -.0258, zz + LZ + .0225, zz + LZ + .0275), (LX - .047, LX + .047, -.0292, -.0258, zz + LZ - .0275, zz + LZ - .0225), (LX - .052, LX - .044, -.0292, -.0258, zz + LZ - .0275, zz + LZ + .0275), (LX + .044, LX + .052, -.0292, -.0258, zz + LZ - .0275, zz + LZ + .0275)], fr, p, .0012, 2)
        plate_uv("c_label", LX - .046, LX + .046, zz + LZ - .0245, zz + LZ + .0245, -.0274, lb, p)
        o = tubepath("c_pull", [(LX - .060, -.025, zz + HZ), (LX - .060, -.046, zz + HZ), (LX - .054, -.055, zz + HZ), (LX, -.057, zz + HZ), (LX + .054, -.055, zz + HZ), (LX + .060, -.046, zz + HZ), (LX + .060, -.025, zz + HZ)], .0072, .0042, fr, p)
        q = lathe("c_lock", [(11, 0), (10.4, 4.6), (.01, 4.8)], fr, p, 40); q.location = (KX, -.0262, zz + KZ)
    return p
cabinet(0, 0, True)
for i in range(1, 7): cabinet(-i * (CW + .004), 0, near=i < 3)
ROOM = empty("room"); BY = E("BY", 2.35)
for i in range(-1, 9): cabinet(.25 - i * (CW + .004), BY, near=False, parent=ROOM, levels=3)

# tied folders lying on the next cabinet; boxes and bundles further off
def stack(x, y, z, items, seed, rot=0.0):
    r = random.Random(seed); s = empty("stack"); s.location = (x, y, z); s.rotation_euler = (0, 0, rot); h = 0.0
    for i, (t, m, tie) in enumerate(items):
        o, a, b = folder("st%d_%d" % (seed, i), s, seed * 10 + i, t, m, None, 0, None, None, tie, 0, True)
        o.rotation_mode = 'XYZ'; o.rotation_euler = (math.pi / 2, 0, r.gauss(0, .05)); o.location = (r.gauss(0, .006), .117 + r.gauss(0, .006), h + .0025 * tie); h += max(a, b) + .0022 * (2 if tie else .3)
stack(E("SX", -0.4), E("SY", .20), TOPZ + .001, [(.026, BUFF, True), (.018, GREEN, False), (.030, MANILA, True), (.014, BUFF, False)], 5, math.radians(12))
rb = random.Random(4); bx = {k: [] for k in range(3)}
for i in range(-1, 9):
    x = .25 - i * (CW + .004) - .19; 
    if rb.random() < .72:
        for q in range(rb.choice((1, 1, 2))):
            w = rb.uniform(.12, .19); hh = rb.uniform(.09, .26); bx[rb.randrange(3)].append((x, x + w, BY + .05, BY + .40, TOPZ, TOPZ + hh)); x += w + .012
for k, c in enumerate(("#5f5138", "#48504a", "#6b5e48")): boxes("bg_box%d" % k, bx[k], soft("bgb%d" % k, c, .8), ROOM, .003, 2)

# the room: plaster, floor, a tall steel window with old glass, one lamp with an enamel shade on a reading table
def wallmat(name, c0, c1):
    g = G(name); g.set(Base_Color=g.mix(g.ramp(g.noise(1.6, 4, rough=.6), .35, .68), lin(c0), lin(c1)), Roughness=.85, Specular_IOR_Level=.2); return g.m
WX = E("WX", -6.2); WALL = wallmat("wall", "#4c4d47", "#5b5b52"); boxes("walls", [(WX - .1, WX, -4, 6, 0, 3.4), (WX, 3, 4.4, 4.5, 0, 3.4)], WALL, ROOM); boxes("floor_r", [(WX, 3, -4, 4.5, -.02, 0)], wallmat("floorm", "#2b2925", "#36332d"), ROOM); boxes("ceil", [(WX, 3, -4, 4.5, 3.4, 3.42)], WALL, ROOM)
def emit(name, col, s, col2=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = col; e.inputs[1].default_value = s
    if col2:
        c = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.7; L.new(c.outputs["Object"], n.inputs["Vector"]); r = N.new("ShaderNodeMapRange"); r.inputs[1].default_value = .35; r.inputs[2].default_value = .65; L.new(n.outputs[0], r.inputs[0])
        x = N.new("ShaderNodeMix"); x.data_type = 'RGBA'; L.new(r.outputs[0], x.inputs[0]); x.inputs[6].default_value = col; x.inputs[7].default_value = col2; L.new(x.outputs[2], e.inputs[0])
    L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
WY0, WY1, WZ0, WZ1 = E("WY0", 2.55), E("WY1", 3.75), E("WZ0", 1.42), 2.9; GLASS = emit("glass", (.36, .50, .62, 1), E("WE", .55), (.22, .33, .43, 1)); boxes("glass", [(WX + .005, WX + .01, WY0, WY1, WZ0, WZ1)], GLASS, ROOM)
BAR = soft("bar", "#1d201f", .5); boxes("bars", [(WX, WX + .05, y - .016, y + .016, WZ0, WZ1) for y in np.linspace(WY0, WY1, 5)] + [(WX, WX + .05, WY0, WY1, z - .014, z + .014) for z in np.arange(WZ0, WZ1, .30)] + [(WX, WX + .16, WY0 - .06, WY1 + .06, WZ0 - .05, WZ0)], BAR, ROOM)
LMX, LMY, LMZ = E("LMX", -3.25), E("LMY", 1.47), E("LMZ", 1.10)
boxes("table", [(LMX - .7, LMX + .5, LMY - .35, LMY + .35, LMZ - .04, LMZ)], soft("table", "#3a2a1c", .5), ROOM, .004, 2)
def ball(r, n=24):
    a = np.linspace(.02, math.pi - .02, n); b = np.linspace(0, 2 * np.pi, n, endpoint=False); return np.stack([np.outer(np.sin(a), np.cos(b)), np.outer(np.sin(a), np.sin(b)), np.repeat(np.cos(a)[:, None], n, 1)], -1).reshape(-1, 3) * r, grid(n, n)
def shade():
    an = np.linspace(0, 2 * np.pi, 64, endpoint=False); pr = [(.150, 0), (.146, .012), (.118, .060), (.070, .095), (.034, .108), (.026, .130), (.0, .131)]; V = np.array([[(a * math.cos(q), a * math.sin(q), z) for q in an] for a, z in pr]); o = mesh("shade", V.reshape(-1, 3), grid(len(pr), 64), soft("shade", "#25352e", .28), ROOM); o.location = (LMX, LMY, LMZ + .30)
    i = mesh("shade_in", V[:4].reshape(-1, 3) * (.975, .975, 1), grid(4, 64), emit("shade_in", (1.0, .64, .36, 1), .60), ROOM); i.location = (LMX, LMY, LMZ + .30); o.rotation_mode = i.rotation_mode = "QUATERNION"; o.rotation_quaternion = i.rotation_quaternion = Quaternion((-.5, -.866, 0), math.radians(E("LT", 13)))   # its head is turned toward us: the lit inside shows
    u = mesh("bulb", *ball(.034), emit("bulb", (1.0, .70, .40, 1), 1.0), ROOM); u.location = (LMX + .012, LMY - .008, LMZ + .318)
    b = tubepath("lampstem", [(LMX + .02, LMY + .02, LMZ), (LMX + .02, LMY + .02, LMZ + .2), (LMX - .05, LMY + .03, LMZ + .37)], .009, .009, soft("stem", "#15181a", .4), ROOM, up=(1, 0, 0)); f = lathe("lampfoot", [(75, 0), (72, 14), (20, 20), (.01, 22)], soft("lampfoot", "#25352e", .3), ROOM, 48); f.rotation_euler = (math.radians(-90), 0, 0); f.location = (LMX + .02, LMY + .02, LMZ)
shade(); boxes("lamp_papers", [(LMX - .42, LMX - .16, LMY - .22, LMY - .02, LMZ, LMZ + .05), (LMX - .45, LMX - .17, LMY - .20, LMY + .02, LMZ + .05, LMZ + .085), (LMX + .16, LMX + .40, LMY - .2, LMY + .02, LMZ, LMZ + .03)], BUFF, ROOM, .002, 2)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, spec=1.0, spread=180):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy; l.specular_factor = spec; l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
WARM = (1.0, .84, .66); COOL = (.66, .83, 1.0); T0 = (0, -.30, 1.20)
area("key", WARM, E("KE", 34), .16, .22, (E("KLX", 0.8), E("KLY", -1.2), E("KLZ", 2.05)), T0)       # the warm lamp over the reader's shoulder: rakes along the paper edges
area("fill", COOL, E("FE", 9), 1.4, .8, (-1.3, -1.5, 1.75), T0)              # the window side, cool and broad
area("rim", COOL, E("RE", 15), .5, .5, (-.9, .55, 2.25), T0)                  # skims the tabs and the drawer's top edge from behind
area("card", WARM, E("CE", 1.5), .30, .20, (.62, -1.05, .98), (KX, -.45, 1.22))     # a card low down: lifts the lock, the keys and the steel
kc = area("keycard", (1.0, .90, .72), E("KC", 4.5), .55, .60, (1.02, .22, 1.10), (KX, -.45, 1.21))    # a warm card for the faces of the brass to mirror; it lights nothing else
br = bpy.data.collections.new("brass_on"); [br.objects.link(o) for o in lock.children_recursive if o.type == "MESH"]; kc.light_linking.receiver_collection = br
area("win", COOL, E("WL", 150), 1.2, 1.4, (WX + .3, 3.1, 2.1), (-1.5, 1.2, .8)).visible_glossy = False
area("lamp", (1.0, .70, .40), E("LE", 9), .16, .16, (LMX + .06, LMY - .04, LMZ + .24), (LMX + .25, LMY - .15, LMZ)).visible_glossy = False
area("lamp_up", (1.0, .72, .44), E("LU", 9), .5, .5, (LMX - .5, LMY + .35, 1.75), (LMX + .3, BY, 1.25)).visible_glossy = False
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.012, .014, .017, 1)

# ── motion ───────────────────────────────────────────────────────────────────
OUT0, TRAVEL = E("OUT0", .335), .200; SUB = 8; TT = np.arange(NF * SUB) / SUB   # frame - 1, in eighths
def roll():
    """0..1: how far out the drawer has rolled. The speed is an eased trapezoid, so nothing starts or stops with a jerk."""
    v = np.zeros_like(TT); S5 = lambda x: (lambda q: q * q * q * (q * (6 * q - 15) + 10))(np.clip(x, 0, 1))
    for a, b, s in ((8, 128, 1), (158, 278, -1)): v += s * S5((TT - a) / 40) * S5((b - TT) / 44)
    p = np.cumsum(v); return p / p.max()
S_ = roll(); DR = OUT0 + TRAVEL * S_; ACC = (np.roll(DR, -SUB) - 2 * DR + np.roll(DR, SUB)) * FPS ** 2         # m/s2, + is outward
def swing(force, hz, zeta):
    """A damped pendulum under a periodic force, solved loop after loop until it repeats itself."""
    w = 2 * math.pi * hz; dt = 1 / FPS / SUB; x = v = 0.0; n = len(force); out = np.zeros(n)
    for _ in range(8):
        for i in range(n): v += dt * (w * w * (force[i] - x) - 2 * zeta * w * v); x += dt * v; out[i] = x
    return out
at = lambda arr, f: float(np.interp(((f - 1) % NF) * SUB, np.arange(len(arr) + 1), np.append(arr, arr[0])))
af = ACC / np.abs(ACC).max(); FLEAN = []; rl = random.Random(6)
for i, (o, y, tf, tt, h, th0) in enumerate(FOL):                            # each folder feels the pull a little later than the one in front
    d = int(round((3 + 1.55 * i) * SUB)); FLEAN.append(th0 + math.radians(rl.uniform(3.4, 5.2) * (.75 if tf > .02 else 1)) * swing(np.roll(af, d), rl.uniform(.75, .98), rl.uniform(.30, .42)))
def leans(f):
    """Folders cannot pass through each other: each one's top stays behind the one in front."""
    out, prev = [], None
    for (o, y, tf, tt, h, th0), arr in zip(FOL, FLEAN):
        a = at(arr, f)
        if prev is not None: a = max(a, math.asin(min(.6, (prev - y) / FH)))
        a = max(a, math.radians(-3)); prev = y + FH * math.sin(a) + tt + .0006; out.append(a)
    return out
kick = sum(s * np.exp(-((TT - c) / 2.6) ** 2) for c, s in ((11, .7), (124, -1.0), (161, .7), (274, -1.0)))       # the slide's stops: a small knock through the steel
KSW = math.radians(1.0) * swing(kick * E("KG", 6) + af * 1.2, 2.4, .028); KS2 = math.radians(1.0) * swing(np.roll(kick, 10) * 9, 3.6, .035)
r = random.Random(12); DUST = []; g = G("dust"); g.set(Base_Color=lin("#b9ae98"), Roughness=.9); DM = g.m
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0); mo = bpy.context.object; me_ = mo.data; me_.materials.append(DM); bpy.data.objects.remove(mo)
for i in range(int(E("ND", 46))):
    o = bpy.data.objects.new("mote", me_); sc.collection.objects.link(o); s = r.uniform(.00016, .00034); o.scale = (s, s * r.uniform(.5, 1), s); DUST.append((o, (r.uniform(-.35, .45), r.uniform(-.75, .15), r.uniform(1.20, 1.46)), [(r.uniform(.015, .05), r.uniform(0, 6.28), r.choice((1, 1, 2))) for _ in range(3)]))
cam = bpy.data.cameras.new("cam"); cam.lens = E("LENS", 80); cam.sensor_width = 36; cam.clip_start = .05
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = E('FSTOP', 7.1); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.shift_y = E("SHY", .104)
AZ, EL, DIST, FOLLOW = math.radians(E("AZ", 56)), math.radians(E("EL", 8)), E("DIST", 1.3), E("FOLLOW", .6)
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; dr = at(DR, f); yc = -(OUT0 + TRAVEL * FOLLOW * (dr - OUT0) / TRAVEL)
    aim = Vector((E("AX", .06), yc + E("AY", .10), E("AZZ", 1.19))); a = AZ + math.radians(1.5) * math.sin(p); e = EL + math.radians(.6) * math.cos(p); d = DIST - .012 * math.cos(p)
    loc = aim + d * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); ax = (aim - loc).normalized()
    foc = Vector((E("FX", .15), -dr + E("FY", .045), 1.23)); return loc, ax.to_track_quat('-Z', 'Y').to_euler(), (foc - loc).dot(ax)
def state(f):
    d = at(DR, f); return [d] + leans(f) + [at(KSW, f), at(KS2, f)] + list(cam_at(f)[0]) + [cam_at(f)[2]]
def mote(b, w, f): p = 2 * math.pi * (f - 1) / NF; return [c + a * math.sin(n * p + q) for c, (a, q, n) in zip(b, w)]
print("LOOP frame 1 vs 301: largest difference %.2e | 1 vs 2: %.2e" % (max(abs(a - b) for a, b in zip(state(1), state(301))), max(abs(a - b) for a, b in zip(state(1), state(2)))))
L_ = np.degrees(np.array([leans(f) for f in range(1, 301)])); print("FOLDERS %d, lean %.1f..%.1f deg, swing of each %.1f..%.1f, fastest %.2f deg/frame; key %.1f deg" % (len(FOL), L_.min(), L_.max(), np.ptp(L_, axis=0).min(), np.ptp(L_, axis=0).max(), np.abs(np.diff(L_, axis=0)).max(), np.degrees(np.abs(KSW).max())), flush=True)
if A.loop_only: raise SystemExit
prev = None
for f in range(-4, NF + 8):                                                 # the whole loop in every run, so a frame never depends on where its batch starts
    d = at(DR, f); drawer.location = (0, -d, ZD); drawer.keyframe_insert("location", frame=f); mid.location = (0, -d * .5, ZD); mid.keyframe_insert("location", frame=f)
    for (o, y, *_), a in zip(FOL, leans(f)): o.location = (0, y, .002); o.rotation_euler = (-a, 0, 0); o.keyframe_insert("rotation_euler", frame=f)
    hang.rotation_euler = (at(KSW, f), 0, 0); hang.keyframe_insert("rotation_euler", frame=f); spare.rotation_euler = (at(KS2, f), 0, 0); spare.keyframe_insert("rotation_euler", frame=f)
    for o, b, w in DUST: o.location = mote(b, w, f); o.keyframe_insert("location", frame=f)
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.045; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 2; cy.transparent_max_bounces = 4
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.seed = A.seed; cy.use_light_tree = False
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
if A.border:
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = [float(v) for v in A.border.split(",")]
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    t0 = time.time(); sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
