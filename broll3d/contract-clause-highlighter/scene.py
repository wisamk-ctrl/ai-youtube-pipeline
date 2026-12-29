"""contract-clause-highlighter, Blender Cycles: one clause of a clipped, printed contract under an amber highlighter stroke, the uncapped marker beside it.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame:
  a draught from the window swings a vertical blind (never in view), so soft bars of low sun travel over the page; the same draught gets under
  the free top right corner of the clipped sheets, which bend up, ripple and settle; a second, weaker one follows. The camera runs one small ellipse.
  The marker lies still and nothing draws by itself.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale; every length below is in millimetres. x = across the page, y = up the page (away from the reader), z = up; z = 0 is the desk.
The highlighter ink is the only gold. No letter, digit or logo: all print is plain upright strokes and dots.
"""
import argparse, math, os, random, time
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
A = ap.parse_args()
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
def link(o, parent=None):
    sc.collection.objects.link(o)
    if parent: o.parent = parent
    return o
def empty(name, loc=(0, 0, 0), yaw=0.0, parent=None):
    o = bpy.data.objects.new(name, None); o.location = Vector(loc) * MM; o.rotation_euler = (0, 0, yaw); return link(o, parent)
def mesh(name, P, F, mats, parent=None, smooth=True, uv=None, attrs=None):
    """P: (n, 3) millimetres."""
    me = bpy.data.meshes.new(name); me.from_pydata((np.asarray(P, float).reshape(-1, 3) * MM).tolist(), [], F.tolist() if isinstance(F, np.ndarray) else F); me.update()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(m)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if uv is not None:
        li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32).reshape(-1, 2)[li].ravel())
    for k, a in (attrs or {}).items(): me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set("value", np.asarray(a, np.float32).ravel())
    return link(bpy.data.objects.new(name, me), parent)
BF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def boxes(name, items, mat, parent=None, bevel=0.0, seg=3, loc=None, rot=None):
    v, f = [], []
    for x0, x1, y0, y1, z0, z1 in items:
        n = len(v); v += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f += [tuple(n + i for i in q) for q in BF]
    o = mesh(name, v, f, mat, parent, smooth=bool(bevel))
    if bevel: b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel * MM; b.segments = seg; b.harden_normals = True
    if loc is not None: o.location = Vector(loc) * MM
    if rot is not None: o.rotation_euler = rot
    return o
def grid(name, fn, nu, nv, mat, parent=None, thick=0.0, wrap=False, attrs=None):
    """A surface: fn(U, V) -> (X, Y, Z, uvx, uvy), arrays, U and V in 0..1."""
    U, V = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1)); X, Y, Z, a, b = fn(U, V)
    i = np.arange((nu + 1) * (nv + 1)).reshape(nv + 1, nu + 1); F = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    o = mesh(name, np.stack(np.broadcast_arrays(X, Y, Z), -1), F, mat, parent, uv=np.stack(np.broadcast_arrays(a, b), -1), attrs=attrs)
    if thick: s = o.modifiers.new("t", 'SOLIDIFY'); s.thickness = thick * MM; s.offset = 0
    return o
AX = {'x': lambda u, c, s: (u, c, s), 'y': lambda u, c, s: (c, u, s), 'z': lambda u, c, s: (c, s, u)}
def lathe(name, prof, mat, parent=None, axis='z', seg=96, loc=(0, 0, 0), mod=None):
    """prof = [(along, radius)]; mod(along, angle, radius) -> radius lets a knurl or a thread be cut into it."""
    p = np.array(prof, float); a = np.linspace(0, 2 * math.pi, seg, endpoint=False); U, T = np.meshgrid(p[:, 0], a, indexing='ij'); R = np.repeat(p[:, 1:2], seg, 1)
    if mod: R = mod(U, T, R)
    P = np.stack(AX[axis](U, R * np.cos(T), R * np.sin(T)), -1); i = np.arange(len(p) * seg).reshape(len(p), seg); j = np.roll(i, -1, 1)
    F = np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)
    if axis == 'y': F = F[:, ::-1]
    d = np.diff(p, axis=0); an = np.unwrap(np.arctan2(d[:, 1], d[:, 0])); tn = np.zeros(len(p)); tn[1:-1] = np.clip(-(an[1:] - an[:-1]), 0, .5) / .5      # how sharply the profile turns outward
    o = mesh(name, P, F, mat, parent, attrs={"edge": np.repeat(tn[:, None], seg, 1)}); o.location = Vector(loc) * MM; return o
def fil(prof, r, n=5):
    """Round every inner corner of a lathe profile with radius r (mm)."""
    out = [prof[0]]
    for a, b, c in zip(prof[:-2], prof[1:-1], prof[2:]):
        a, b, c = (np.array(q, float) for q in (a, b, c)); la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b); k = min(r, la * .45, lc * .45)
        p0, p1 = b + (a - b) / la * k, b + (c - b) / lc * k
        out += [tuple((1 - t) ** 2 * p0 + 2 * t * (1 - t) * b + t * t * p1) for t in np.linspace(0, 1, n)]
    return out + [prof[-1]]
def tube(name, pts, r, mat, parent=None, n=14, sub=10):
    """A round cable through the points (Catmull-Rom)."""
    p = [Vector(q) for q in pts]; p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; c = []
    for i in range(1, len(p) - 2):
        for k in range(sub):
            t = k / sub; a, b, d, e = p[i - 1:i + 3]; c.append(0.5 * ((2 * b) + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t ** 3))
    c.append(p[-2]); V = []; up = Vector((0.13, 0.2, 1)).normalized()
    for i, q in enumerate(c):
        d = (c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]).normalized(); s = d.cross(up).normalized(); w = s.cross(d)
        V += [q + (s * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * r for k in range(n)]
    i = np.arange(len(c) * n).reshape(len(c), n); j = np.roll(i, -1, 1)
    return mesh(name, [tuple(v) for v in V], np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4), mat, parent)
def up_dust(g, amt, scale=60):
    s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.N.new("ShaderNodeNewGeometry").outputs["Normal"], s.inputs[0])
    return g.math('MULTIPLY', g.math('MULTIPLY', g.ramp(s.outputs[2], 0.6, 0.98), g.ramp(g.noise(scale, 5), 0.35, 0.75)), amt)
def steel(name, col, rough, grain=(1, 1, 1), scale=2600.0, amt=0.10, bmp=0.10, stain=0.35):
    """Bare machined steel: a fine grain, oil and handling, a few dark stains, dust on what faces up."""
    g = G(name); gr = g.noise(scale, 2, grain); oil = g.ramp(g.noise(46, 4), 0.36, 0.68); st = g.math('MULTIPLY', g.ramp(g.noise(95, 5, rough=.65), 0.56, 0.72), stain)
    sc_ = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (1700, 60, 1700)), 0.70, 0.74), g.ramp(g.noise(40, 2), 0.45, 0.62))
    r = g.math('ADD', g.math('ADD', rough - 0.05, g.math('MULTIPLY', oil, 0.14)), g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', gr, 0.5), amt * 2), g.math('MULTIPLY', st, 0.25)))
    g.set(Metallic=1.0, Base_Color=g.mix(up_dust(g, 0.10), g.mix(st, g.mix(g.math('MULTIPLY', oil, 0.25), lin(col), lin("#6f6a62")), lin("#3a332c")), lin("#77736b")), Roughness=r,
          Normal=g.bump(sc_, 0.25, -0.00004, g.bump(gr, bmp, 0.00002))); return g.m
def plain(name, col, rough, met=0.0, var=0.08, grain=0.0):
    g = G(name); g.set(Base_Color=lin(col), Metallic=met, Roughness=g.ramp(g.noise(70, 4), .35, .7, rough - var, rough + var))
    if grain: g.set(Normal=g.bump(g.noise(1500, 2), 0.4, grain))
    return g.m
def emit(name, col, s):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission")
    e.inputs[0].default_value = col; e.inputs[1].default_value = s; m.node_tree.links.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m

E_ = lambda n, d: float(os.environ.get(n, d))                                 # look development overrides

# ── materials ────────────────────────────────────────────────────────────────
def soft(name, col, rough=.6, var=.4, met=0.0, scale=14):
    g = G(name); g.set(Base_Color=g.mix(g.ramp(g.noise(scale, 4), .35, .7), lin(col), [c * (1 - var) for c in lin(col)[:3]] + [1]), Roughness=rough, Metallic=met); return g.m
def edge_paper():
    """The cut edges of office paper: every leaf has its own tone; handling darkens some areas a little."""
    g = G("edges"); t = g.attr("tone"); c = g.mix(g.ramp(t, 0, .55), lin("#8c8474"), lin("#b3ad9d")); c = g.mix(g.ramp(t, .55, 1.0), c, lin("#c3c0b6"))
    f = g.noise(1.0, 2, (9, 9, 2600), rough=.6); c = g.mix(g.math('MULTIPLY', g.ramp(f, .40, .64), .20), c, lin("#5d5646"))
    c = g.mix(g.math('MULTIPLY', g.ramp(g.noise(19, 4), .50, .76), .22), c, lin("#6d6350"))
    g.set(Base_Color=c, Roughness=.82, Specular_IOR_Level=.12); return g.m
def paper_mat(name, img, shade=1.0):
    """Office stock: matt, a little light comes through it."""
    g = G(name); t = g.N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(img); t.extension = 'EXTEND'; g.L.new(g.N.new("ShaderNodeTexCoord").outputs["UV"], t.inputs[0])
    c = g.mix(1 - shade, t.outputs[0], [0, 0, 0, 1]); g.set(Base_Color=c, Roughness=.74, Specular_IOR_Level=.14, Normal=g.bump(g.noise(26, 2), .22, .0006))
    tr = g.N.new("ShaderNodeBsdfTranslucent"); g.L.new(c, tr.inputs[0]); ms = g.N.new("ShaderNodeMixShader"); ms.inputs[0].default_value = .20
    g.L.new(g.b.outputs[0], ms.inputs[1]); g.L.new(tr.outputs[0], ms.inputs[2]); g.L.new(ms.outputs[0], g.N["Material Output"].inputs[0]); return g.m
def oak():
    """A dark-stained oak desk: long pores, soft figure, lacquer worn thin."""
    g = G("oak"); wv = g.noise(1.0, 3, (2.2, 22, 22)); fig = g.noise(1.0, 5, (5, 95, 95), rough=.62); por = g.noise(1.0, 3, (16, 900, 900), rough=.6); wear = g.ramp(g.noise(7, 4), .38, .68)
    c = g.mix(g.ramp(fig, .34, .68), lin("#2a1c12"), lin("#4b3422")); c = g.mix(g.math('MULTIPLY', g.ramp(wv, .4, .65), .4), c, lin("#1f150e")); c = g.mix(g.math('MULTIPLY', g.ramp(por, .56, .70), .55), c, lin("#120c08")); c = g.mix(up_dust(g, .10, 30), c, lin("#6d665a"))
    g.set(Base_Color=c, Roughness=g.math('ADD', .40, g.math('MULTIPLY', wear, .10)), Specular_IOR_Level=.38, Normal=g.bump(por, .14, .00008)); return g.m
def glaze():
    """Stoneware: dark blue-grey glaze that breaks brown on the rim."""
    g = G("glaze"); sp = g.ramp(g.noise(520, 2), .66, .72); c = g.mix(g.ramp(g.noise(38, 4), .35, .7), lin("#26343a"), lin("#35474c")); c = g.mix(g.math('MULTIPLY', sp, .5), c, lin("#14100c")); c = g.mix(g.math('MULTIPLY', g.attr("rim"), .8), c, lin("#6b4c33"))
    g.set(Base_Color=c, Roughness=.27, Normal=g.bump(g.noise(34, 3), .2, .0005)); return g.m
PAPER = edge_paper(); BLACKC = plain("clip_black", "#121314", .36, var=.05); WIRE = steel("wire", "#8b9095", .28, stain=.12)

def board_mat():
    """The mottled paper on a lever arch file: dark green-black marbling, rubbed at the edges."""
    g = G("board"); n = g.ramp(g.noise(210, 5, rough=.7), .44, .60); e = g.ramp(g.noise(60, 4), .4, .7)
    g.set(Base_Color=g.mix(up_dust(g, .10), g.mix(n, lin("#131a19"), lin("#2b3532")), lin("#77756f")), Roughness=g.math('ADD', .52, g.math('MULTIPLY', e, .1)), Specular_IOR_Level=.3, Normal=g.bump(g.noise(900, 2), .12, .00004)); return g.m
def body_mat():
    """The marker's moulded body: satin polypropylene, a little scuffed where it is held and dropped."""
    g = G("body"); sc_ = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (90, 1500, 1500)), .67, .72), g.ramp(g.noise(60, 3), .46, .62)); hand = g.ramp(g.noise(34, 4), .36, .68)
    g.set(Base_Color=g.mix(g.math('MULTIPLY', sc_, .35), g.mix(up_dust(g, .10), lin("#1c3134"), lin("#77756f")), lin("#5d6f70")), Roughness=g.math('ADD', .34, g.math('ADD', g.math('MULTIPLY', hand, .12), g.math('MULTIPLY', sc_, .15))), Specular_IOR_Level=.4,
          Normal=g.bump(g.noise(1300, 2), .10, .00002)); return g.m
def stained(name, col, rough):
    """The nib holder: black plastic with dried ink where the felt comes out (attribute 'ink')."""
    g = G(name); k = g.math('MULTIPLY', g.attr("ink"), g.ramp(g.noise(170, 3, rough=.55), .30, .70)); g.set(Base_Color=g.mix(k, lin(col), lin("#6e4410")), Roughness=g.math('ADD', rough, g.math('MULTIPLY', k, .18)), Specular_IOR_Level=.4, Normal=g.bump(g.noise(1500, 2), .1, .00002)); return g.m
def felt_mat():
    """Pressed fibre soaked with ink: darkest at the worn writing edge ('ink' runs 1 there to 0 at the holder)."""
    g = G("felt"); fb = g.noise(1.0, 3, (420, 2600, 2600), rough=.65); bl = g.noise(330, 4, rough=.6); a = g.attr("ink")
    c = g.mix(g.ramp(bl, .35, .68), lin("#d9a22a"), lin("#b87d1a")); c = g.mix(g.math('MULTIPLY', a, .72), c, lin("#7a4d10")); c = g.mix(g.math('MULTIPLY', g.ramp(fb, .50, .72), .50), c, lin("#d6a548"))
    g.set(Base_Color=c, Roughness=.86, Specular_IOR_Level=.2, Normal=g.bump(bl, .5, .00025, g.bump(fb, .9, .00012))); g.b.inputs["Subsurface Weight"].default_value = 0.0; return g.m

# ── the printed pages (written again on every run) ───────────────────────────
from PIL import Image, ImageDraw, ImageFilter
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex"); os.makedirs(TEX, exist_ok=True)
PW, PH = 210.0, 297.0
L0, LP = 131.0, 6.5                                                            # the marked clause: first baseline and line pitch, mm from the top of the page
C0, C1, CE = 48.0, 158.0, 109.0                                                # its left edge, its right edge and where its last line ends
INK = np.array([.05, .42, 1.95])                                               # what one pass of the ink takes from red, green and blue (natural log)
smst = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
def page(name, seed, hero=False, ppm=12):
    """A contract page: numbered clauses, a heading; plain upright strokes and dots, one weight, one pitch, straight lines."""
    w, h = int(PW * ppm), int(PH * ppm); r = np.random.RandomState(seed); pr = Image.new("L", (w, h), 0); d = ImageDraw.Draw(pr)
    def words(x0, x1, y, hh=2.35, pitch=1.12, wd=.44, val=235):
        x = x0
        while True:
            n = r.randint(2, 9)
            if x + n * pitch > x1 + pitch: break
            for _ in range(n): d.rectangle([x * ppm, (y - hh) * ppm, (x + wd) * ppm, y * ppm], fill=val); x += pitch
            if r.rand() < .12: d.rectangle([x * ppm, (y - wd) * ppm, (x + wd) * ppm, y * ppm], fill=val); x += pitch
            x += pitch * 1.25
        return x - pitch * 2.05
    def clause(y, n, x0=48, x1=170, num=True, head=False):
        if num: words(34, 34 + (5 if head else 8), y)
        for i in range(n): words(x0, x1 - r.uniform(0, 7) if i < n - 1 else x0 + (x1 - x0) * r.uniform(.3, .8), y + LP * i)
        return y + LP * n
    y = L0 - 2 * LP - 5.0
    if hero:                                                                   # laid out up and down from the marked clause
        clause(L0 - 14 - 4 * LP, 4); clause(L0 - 28 - 9 * LP, 4); words(34, 39, L0 - 28 - 10.9 * LP, 3.3, 1.7, .7); words(48, 104, L0 - 28 - 10.9 * LP, 3.3, 1.7, .7); clause(L0 - 40 - 14 * LP, 3)
        words(34, 42, L0); [words(C0, C1 - (0, 3, 1)[i], L0 + LP * i) for i in range(3)]; words(C0, CE - 1.5, L0 + LP * 3)
        q = clause(L0 + 4 * LP + 6, 3); q = clause(q + 6, 5); q = clause(q + 6, 4)
    else:
        q = 24.0; k = 0
        while q < 255: q = clause(q, r.randint(3, 6)) + 6; k += 1
    words(34, 70, 284, 2.0); words(170, 180, 284, 2.0)
    def cl(cx, cy=None, s=0):
        a = np.random.RandomState(seed * 100 + s).rand(int(h / (cy or cx)) + 4, int(w / cx) + 4); return np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255 - .5
    fib = .5 * cl(.35 * ppm, .35 * ppm, 1) + .5 * cl(.9 * ppm, .5 * ppm, 2)
    lum = 1 + .05 * cl(45 * ppm, None, 3) + .03 * cl(6 * ppm, None, 4) + .085 * fib; base = np.array([.565, .550, .505], np.float32) * lum[..., None]
    if hero:
        X, Y = np.meshgrid((np.arange(w) + .5) / ppm, (np.arange(h) + .5) / ppm); X, Y = X.astype(np.float32), Y.astype(np.float32); D_ = np.zeros((h, w), np.float32)
        fine, mid = cl(.16 * ppm, .16 * ppm, 5), cl(.7 * ppm, .45 * ppm, 6); rs = np.random.RandomState(31)
        def stroke(x0, x1, yb, half=2.95, amt=1.0, slope=0.0, slant=.42, s=0):
            """One pass of the chisel tip: slanted ends, a wandering edge, wet rims, streaks from the worn felt, ink drawn out along the fibres."""
            p = rs.uniform(0, 6.28, 4); yc = yb - 1.15 + slope * (X - x0) + .22 * np.sin(X / 17 + p[0]) + .10 * np.sin(X / 5.3 + p[1]); hw = half + .12 * np.sin(X / 11 + p[2]) + .07 * np.sin(X / 3.1 + p[3])
            v = Y - yc; e0, e1 = X - x0 + slant * v, x1 - X - slant * v; ed = np.minimum(hw - np.abs(v), np.minimum(e0, e1)); j = ed + .13 * mid + .24 * fine
            cov = smst(j, -.17, .20); halo = np.exp(-np.clip(-j, 0, None) / .28) * (j < 0) * .30 * (fine + .5)
            st = cl(26 * ppm, .42 * ppm, 10 + s); body_ = .80 + .34 * st + .16 * mid + .30 * np.exp(-(np.clip(j, 0, None) / .32) ** 2) + .34 * np.exp(-np.clip(e0, 0, None) / 1.3) + .26 * np.exp(-np.clip(e1, 0, None) / 1.0)
            return amt * np.maximum(cov * body_, halo)
        D_ += stroke(C0 - 1.6, C1 + 1.6, L0, slope=.004, s=1); D_ += stroke(C0 - 1.0, C1 - .4, L0 + LP, slope=-.005, s=2); D_ += stroke(C0 - 2.0, C1 + .9, L0 + 2 * LP, slope=.003, s=3); D_ += stroke(C0 - 1.3, CE + 1.2, L0 + 3 * LP, slope=-.006, s=4)
        D_ += stroke(C0 + 33, C0 + 79, L0 + LP + .35, half=2.75, amt=.85, slope=.003, s=5)          # the key words, gone over twice
        base = base * np.exp(-D_[..., None] * INK.astype(np.float32))
        rd = np.zeros((h, w), np.float32)                                      # a red pen: two short lines under a few words of the clause above
        for (xa, ya, xb, yb, a, b) in ((86, L0 - 14 - 2 * LP + 1.55, 122, L0 - 14 - 2 * LP + 1.05, .16, 13.0), (91, L0 - 14 - 2 * LP + 2.75, 114, L0 - 14 - 2 * LP + 2.35, .14, 9.0)):
            t = np.clip(((X - xa) * (xb - xa) + (Y - ya) * (yb - ya)) / ((xb - xa) ** 2 + (yb - ya) ** 2), 0, 1); q_ = a * np.sin(t * b); vert = abs(yb - ya) > abs(xb - xa)
            dd = np.hypot(X - xa - t * (xb - xa) - (q_ if vert else 0), Y - ya - t * (yb - ya) - (0 if vert else q_)); rd = np.maximum(rd, smst(.33 - dd + .10 * mid + .06 * fine, -.03, .10) * (.86 + .2 * mid) * smst(t, -.001, .02))
        base = base * np.exp(-rd[..., None] * np.array([.42, 2.6, 2.3], np.float32))
    a = np.clip(np.asarray(pr.filter(ImageFilter.GaussianBlur(.05 * ppm)), np.float32)[..., None] / 230, 0, 1) * (1 + .10 * fib[..., None]).clip(0, 1)
    base = base * (1 - .95 * a) + np.array([.042, .042, .048], np.float32) * .95 * a; p = os.path.join(TEX, name + ".png")
    out = np.where(base <= .0031308, base * 12.92, 1.055 * np.clip(base, 1e-6, 1) ** (1 / 2.4) - .055)      # base is linear light
    Image.fromarray(np.clip(out * 255, 0, 255).astype(np.uint8)).save(p, compress_level=1); return p

# ── the file the contract lies on: a lever arch file, 80 mm at its back and 38 at its front, so the page tilts to the reader ─────
D = math.radians; TILT = D(10); PZ = 62.0
P_ = empty("tilt", (0, 0, PZ)); P_.rotation_euler = (TILT, 0, 0); BOARD = board_mat(); FX, FY0, FY1 = 160.0, -137.0, 148.0
boxes("board_top", [(-FX, FX, FY0, FY1, -2.6, 0)], BOARD, P_, bevel=.9); boxes("board_low", [(-FX, FX, FY0 * math.cos(TILT), FY1 * math.cos(TILT), 0.2, 2.8)], BOARD, bevel=.9)
zs = PZ + FY1 * math.sin(TILT); boxes("spine", [(-FX, FX, FY1 * math.cos(TILT) - 1, FY1 * math.cos(TILT) + 2.2, .2, zs)], BOARD, bevel=1.0)
fr = random.Random(5); V, F, T = [], [], []                                     # the papers inside, fanned
for k in range(62):
    u = (k + .5) / 62; dx, dy = fr.gauss(0, .7), fr.gauss(0, .7); zf = lambda y: 4 + u * (PZ - 6 + y * math.tan(TILT) - 3); n = len(V); t = .30
    c = [(-FX + 14 + dx, FY0 + 12 + dy), (FX - 9 + dx, FY0 + 12 + dy), (FX - 9 + dx, FY1 - 12 + dy), (-FX + 14 + dx, FY1 - 12 + dy)]
    V += [(x, y, zf(y) - t) for x, y in c] + [(x, y, zf(y) + t) for x, y in c]; F += [tuple(n + i for i in q) for q in BF]; T += [fr.random()] * 8
mesh("file_leaves", V, F, PAPER, smooth=False, attrs={"tone": T})

# ── the contract: clipped sheets; the top ones move ──────────────────────────
smooth = lambda u: (lambda u: u ** 3 * (6 * u * u - 15 * u + 10))(min(1, max(0, u))); bell = lambda f, a_, b_, c_, d_: smooth((f - a_) / (b_ - a_)) * (1 - smooth((f - c_) / (d_ - c_)))
def gust(f): f = (f - 1) % NF + 1; return bell(f, 22, 76, 100, 160) + .60 * bell(f, 168, 208, 222, 280)
PG = empty("contract", (0, 6, 0), parent=P_); NS, SP = 9, .38; CLX = E_("CLX", -24); CLW = 32.0
NX, NY = 120, 150; GX, GY = np.meshgrid(np.linspace(-PW / 2, PW / 2, NX + 1), np.linspace(-PH / 2, PH / 2, NY + 1)); UV = np.stack([GX / PW + .5, GY / PH + .5], -1)
ii = np.arange(GX.size).reshape(GX.shape); SF = np.stack([ii[:-1, :-1], ii[:-1, 1:], ii[1:, 1:], ii[1:, :-1]], -1).reshape(-1, 4)
LIFT = .35 + 1.3 * np.exp(-(((GX - CLX) / 60) ** 2 + ((GY - PH / 2) / 45) ** 2)) + .30 * np.sin(GX / 31 + .6) * np.sin(GY / 43 + 1.1) + .30      # the clip's lower jaw holds the bundle off the file; damp air has left the paper a little wavy
BE = D(E_("BEND", 30)); NV = np.array([math.cos(BE), math.sin(BE)]); DB = E_("DB", 88.0); SS = GX * NV[0] + GY * NV[1] - NV @ (PW / 2, PH / 2) + DB
def bend(A0, fl, ph):
    n = 500; s = np.linspace(0, DB, n); q = s / DB; th = A0 * (1 - (1 - q) ** 2.0) * np.clip(q / .2, 0, 1) ** 1.2 + fl * q ** 1.2 * np.sin(3.6 * q - ph); ds = s[1]
    X = np.r_[0, np.cumsum((np.cos(th[1:]) + np.cos(th[:-1])) / 2)] * ds; Z = np.r_[0, np.cumsum((np.sin(th[1:]) + np.sin(th[:-1])) / 2)] * ds
    k = np.clip(SS, 0, None); dx = np.interp(k, s, X) - k; return GX + dx * NV[0], GY + dx * NV[1], np.interp(k, s, Z)
KF = list(range(-5, NF + 10, 2)); MOVE = []
def sheet(k):
    """Sheet k from the top: held by the clip, free at the right-hand corner."""
    jr = random.Random(40 + k); ox, oy = (0, 0) if k == 0 else ((3.2, .8, 5.0, 1.6, 3.6, -.5, 4.4, 1.2)[k - 1], jr.uniform(-.8, .8)); zz = SP * (NS - 1 - k); m = (1.0, .70, .42, .20)[k] if k < 4 else 0
    def fn(f):
        g_ = gust(f - 2.5 * k); X, Y, Z = bend((.11 + E_("LIFTA", .39) * g_) * m, .12 * g_ * m, 2 * math.pi * (f - 1) * 13 / NF - .4 * k); t = D((0, 1.5, .4, 2.3, .9, 1.7, .2, 2.0, .6)[k]); u, v = X - CLX, Y - PH / 2 + 8; return np.stack([CLX + u * math.cos(t) - v * math.sin(t) + ox, PH / 2 - 8 + u * math.sin(t) + v * math.cos(t) + oy, zz + Z + LIFT], -1)
    return fn
MATS = [paper_mat("p0", page("page_top", 7, True, 20))] + [paper_mat("p%d" % k, page("page_%d" % k, 7 + k), .95) for k in (1, 2)]
for k in range(NS):
    fn = sheet(k); o = mesh("sheet%d" % k, fn(1), SF, MATS[min(k, 2)], PG, uv=UV)
    if k > 3: continue
    o.shape_key_add(name="Basis")
    for f in KF: kb = o.shape_key_add(name="f%d" % f); kb.interpolation = 'KEY_LINEAR'; kb.data.foreach_set("co", (fn(f).reshape(-1, 3) * MM).astype(np.float32).ravel())
    o.data.shape_keys.use_relative = False; MOVE.append(o)
def top_z(x, y): return float(LIFT[int(round((y + PH / 2) / PH * NY)), int(round((x + PW / 2) / PW * NX))]) + SP * (NS - 1)
def binder_clip(cx, w):
    """A black spring-steel clip over the top edge, its two wire handles turned out."""
    h = SP * NS; e = empty("clip", (cx, PH / 2, top_z(cx, PH / 2 - 6) - h / 2), math.pi, PG); H_ = h / 2 + .45; B = w * .25
    pr = [(17.6, H_ + 1.8), (18.8, H_ + 1.3), (18.6, H_ + .4), (17.0, H_), (14, H_ + .15), (-9, B - .8), (-10.6, B - 1.6), (-11.2, B - 3.4)]; pr = pr + [(u, -v) for u, v in pr[::-1]]
    P = np.array([(x, u, v) for x in np.linspace(-w / 2, w / 2, 3) for u, v in pr]); n = len(pr); i = np.arange(3 * n).reshape(3, n); F = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    o = mesh("clip_b", P, F, BLACKC, e); m = o.modifiers.new("t", 'SOLIDIFY'); m.thickness = .7 * MM; m.offset = 0; b = o.modifiers.new("b", 'BEVEL'); b.width = .25 * MM; b.segments = 2; b.limit_method = 'ANGLE'; b.angle_limit = D(40)
    for s in (1, -1):                                                          # the upper handle is folded down on the page, the lower one stands out behind
        a, c = w * .36, w * .17; q = 1 if s < 0 else -1
        if s < 0: pts = [(a + 4, 17.6, -H_ - 1.4), (a, 17.4, -H_ - 1.4), (a - 1, 8, -B * .7), (c + 2.4, -20, -B - 2), (c + 2, -28, -B - 2), (c - 1, -33, -B - 2), (0, -34, -B - 2), (-c + 1, -33, -B - 2), (-c - 2, -28, -B - 2), (-c - 2.4, -20, -B - 2), (-a + 1, 8, -B * .7), (-a, 17.4, -H_ - 1.4), (-a - 4, 17.6, -H_ - 1.4)]
        else: v = H_ + 1.5; pts = [(a + 4, 18.0, v), (a, 18.2, v), (a - 1, 24, v + .2), (c + 2.4, 46, v - .2), (c + 2, 54, v - .4), (c - 1, 59, v - .5), (0, 60, v - .5), (-c + 1, 59, v - .5), (-c - 2, 54, v - .4), (-c - 2.4, 46, v - .2), (-a + 1, 24, v + .2), (-a, 18.2, v), (-a - 4, 18.0, v)]
        tube("clip_w%d" % s, pts, .85, WIRE, e, n=12, sub=6)
binder_clip(CLX, CLW)

# ── the marker: lies on the page, uncapped, its felt beside the end of the last stroke ─────────────
def loft(name, secs, mat, parent, nseg=64, attrs=None, shear=None, sub=1, rag=0.0):
    """Sections (u, half width, half height, exponent) along x: rounded-oblong rings, closed at both ends."""
    s = np.array(secs, float); q = np.linspace(0, len(s) - 1, (len(s) - 1) * sub + 1); s = np.stack([np.interp(q, range(len(s)), s[:, k]) for k in range(4)], -1); a = np.linspace(0, 2 * math.pi, nseg, endpoint=False); V = []
    for u, hw, hh, n in s:
        c, d = np.cos(a), np.sin(a); y = hw * np.sign(c) * np.abs(c) ** (2 / n); z_ = hh * np.sign(d) * np.abs(d) ** (2 / n); x = np.full(nseg, u)
        if shear: x = x + shear(u, y, z_)
        V.append(np.stack([x, y, z_], -1))
    V = np.stack(V)
    if rag: V += np.random.RandomState(3).normal(0, rag, V.shape)
    i = np.arange(len(s) * nseg).reshape(len(s), nseg); j = np.roll(i, -1, 1); F = np.stack([i[:-1], i[1:], j[1:], j[:-1]], -1).reshape(-1, 4).tolist(); F += [i[0].tolist(), i[-1][::-1].tolist()]
    return mesh(name, V.reshape(-1, 3), F, mat, parent, attrs={k: np.repeat(np.interp(s[:, 0], *v)[:, None], nseg, 1) for k, v in (attrs or {}).items()})
MX, MY, MA = E_("MX", 16), E_("MY", -12), D(E_("MA", -36)); BH = 6.6
mk = empty("marker", (MX, MY, top_z(MX + 40, MY - 30) + BH + .05), MA, PG)
sh = lambda u, y, z_: (.85 * y + .05 * z_) * (1 - smst(np.array(u), 0, 6.5))                   # the chisel cut
loft("nib", [(0, 1.5, .35, 2.4), (.10, 1.95, .75, 2.6), (.35, 2.3, 1.1, 2.8), (.9, 2.6, 1.4, 3.2), (2.2, 2.75, 1.62, 3.8), (4, 2.75, 1.75, 5), (7.5, 2.75, 1.8, 5)], felt_mat(), mk, 96, {"ink": ([0, .8, 3, 7], [1, .75, .22, .10])}, sh, 6, .03)
loft("holder", [(5.6, 2.6, 1.9, 3.6), (5.6, 3.2, 2.5, 3), (5.9, 3.55, 2.85, 2.8), (6.6, 3.75, 3.05, 2.7), (13.5, 5.0, 4.3, 2.4), (14.2, 5.15, 4.45, 2.4), (14.3, 5.6, 4.9, 2.4), (14.7, 5.85, 5.1, 2.4), (18.5, 5.95, 5.2, 2.4), (18.8, 6.15, 5.4, 2.4), (19.6, 6.15, 5.4, 2.4), (19.9, 5.95, 5.2, 2.4), (25.0, 6.05, 5.3, 2.4)], stained("holder", "#141617", .33), mk, 96, {"ink": ([5.6, 7, 11, 16], [1, .8, .25, 0])}, None, 3)
gr = [(24.6, 6.0, 5.2, 2.5), (24.6, 7.1, 5.5, 2.6), (24.9, 7.7, 5.95, 2.7), (25.6, 8.2, 6.35, 2.8), (27, 8.5, 6.55, 2.9)]
for k in range(5): u = 31 + 2.6 * k; gr += [(u, 8.6, BH, 3), (u + .35, 8.3, BH - .28, 3), (u + 1.0, 8.3, BH - .28, 3), (u + 1.35, 8.6, BH, 3)]
loft("body", gr + [(46, 8.6, BH, 3), (112, 8.6, BH, 3), (116, 8.4, 6.4, 2.9), (118, 7.6, 5.7, 2.7), (118.7, 6.2, 4.5, 2.6), (118.8, .1, .1, 2)], body_mat(), mk, 96, None, None, 3)

# ── the desk and what stands on it ───────────────────────────────────────────
AZ = D(E_("AZI", 20)); right = np.array([math.cos(AZ), -math.sin(AZ)]); deep = np.array([math.sin(AZ), math.cos(AZ)]); at = lambda r, d_: tuple(right * r + deep * d_)      # places given as seen from the lens
dk = empty("desk", (0, 0, 0), D(-6)); boxes("desk", [(-1300, 1300, -620, 760, -32, 0)], oak(), dk, bevel=2.5)
CO = {k: soft("co_" + k, c, .5, .25) for k, c in dict(navy="#1f2e3a", rust="#4f2f24", green="#273a30").items()}
def report(x, y, z0, h, yaw, col, w=214.0, d=302.0):
    e = empty("report", (x, y, z0), yaw); boxes("rb", [(-w / 2, w / 2, -d / 2, d / 2, 0, 2.4), (-w / 2, w / 2, -d / 2, d / 2, h - 2.4, h), (-w / 2 - .5, -w / 2 + 2, -d / 2, d / 2, .4, h - .4)], CO[col], e, bevel=.9)
    r = random.Random(int(h)); its = []; z_ = 2.6
    while z_ < h - 3: t = r.uniform(.5, 1.3); j = r.uniform(-.6, .6); its.append((-w / 2 + 3, w / 2 - 4 + j, -d / 2 + 4 + j, d / 2 - 4, z_, z_ + t * .85)); z_ += t
    boxes("rl", its, PAPER, e)
q = at(E_("RR", 165), E_("RD", 560)); report(*q, .2, 34, D(-31), "rust"); report(q[0] + 6, q[1] - 5, 34.4, 26, D(-24), "navy")
def mug(x, y, yaw):
    e = empty("mug", (x, y, 0), yaw); g = glaze(); pr = fil([(4, 0), (4, 30), (0, 31), (0, 35), (5, 38), (20, 41), (86, 41.5), (90, 40.4), (90, 38.4), (84, 37.4), (12, 36.5), (8, 30), (8, 0)], 2.4, 7)
    o = lathe("mug", pr, g, e, seg=128); o.data.attributes.new("rim", 'FLOAT', 'POINT').data.foreach_set("value", np.repeat([smooth((q[0] - 83) / 6) for q in pr], 128).astype(np.float32))
    tube("handle", [(39, 0, 72), (52, 0, 75), (66, 0, 66), (69, 0, 48), (61, 0, 31), (48, 0, 23), (39, 0, 22)], 5.6, g, e, n=20, sub=10); lathe("coffee", [(74, 0), (74, 37.2), (74.2, 37.4)], plain("coffee", "#160c06", .12, var=.02), e, seg=64)
mug(*at(E_("MGR", -150), E_("MGD", 470)), D(-150))

# ── the office behind ────────────────────────────────────────────────────────
room = empty("room", (0, 0, 0), -AZ + D(E_("RYAW", 5))); WY = 2700.0; SB = -150.0; hr = random.Random(9)
boxes("floor", [(-4000, 4000, -2000, WY + 200, -750, -735)], soft("floor", "#1d2123", .9, .3), room); boxes("wall", [(-270, 4000, WY, WY + 60, -740, 2200), (-4000, -270, WY, WY + 60, -740, -330)], soft("wall", "#4a4d4a", .85, .15), room)
SIDE = plain("side", "#23201c", .5); boxes("side", [(-700, 2600, WY - 470, WY - 20, SB - 28, SB)] + [(-600 + 640 * k + 3, -600 + 640 * (k + 1) - 3, WY - 462, WY - 440, -720, SB - 34) for k in range(5)] + [(-598, 2590, WY - 440, WY - 22, -720, SB - 29)], SIDE, room, bevel=3)
BCOL = ["#24343c", "#3b2a22", "#30403a", "#17191b", "#4a4b46", "#542f24"]; BK = {k: [] for k in range(6)}; LB, HL = [], []; q = -130.0
while q < 1700:
    w = hr.choice((76, 76, 76, 52)); k = hr.choice((0, 0, 0, 2, 2, 3, 3, 1, 4, 5)); dy = hr.uniform(0, 16)
    if hr.random() < .10: q += hr.uniform(40, 110); continue
    BK[k].append((q, q + w - 2.5, WY - 400 + dy, WY - 110 + dy, SB, SB + 318)); LB.append((q + 10, q + w - 13, WY - 401.2 + dy, WY - 399 + dy, SB + 120, SB + 262)); HL.append((q + w / 2 - 1, WY - 401 + dy, SB + 46)); q += w
for k, it in BK.items(): boxes("binders%d" % k, it, soft("binders%d" % k, BCOL[k], .5, .25), room, bevel=3)
boxes("labels", LB, soft("labels", "#7c776a", .8, .15), room); RG, HO = steel("ring", "#7c8186", .35), soft("hole", "#060707", .9)
for x, y_, z_ in HL: o = lathe("ring", fil([(-1.5, 10), (-1.5, 14), (1.2, 14), (1.2, 10), (-1.5, 10)], .5), RG, room, axis='y', seg=32, loc=(x, y_, z_)); lathe("hole", [(-.6, 0.01), (-.6, 10.5)], HO, room, axis='y', seg=24, loc=(x, y_, z_))
# the window: evening sky and roofs, a frame, a vertical blind drawn half open
def sky():
    m = bpy.data.materials.new("sky"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission"); t = N.new("ShaderNodeTexImage"); w, h = 900, 500; r = np.random.RandomState(2)
    im = np.zeros((h, w, 3), np.float32); v = np.linspace(0, 1, h)[::-1, None]; im[:] = (np.array([.115, .165, .22]) * (1 - v) + np.array([.055, .095, .145]) * v)[:, None]; x = 0
    while x < w:                                                               # facades: a wall grid, some rooms lit
        b = r.randint(60, 150); top = r.randint(150, 330); c = np.array([.028, .036, .045]) * r.uniform(.7, 1.4); im[top:, x:x + b] = c; im[top:, x:x + b // 3] *= .7
        for yy in range(top + 14, h - 16, 22):
            for xx in range(x + 8, x + b - 14, 17): im[yy:yy + 12, xx:xx + 9] = np.array([.34, .22, .11]) * r.uniform(.5, 1) if r.rand() < .16 else c * .55 + .008
        x += b
    i = bpy.data.images.new("sky", w, h, float_buffer=True); i.colorspace_settings.name = 'Non-Color'; i.pixels.foreach_set(np.concatenate([im[::-1], np.ones((h, w, 1), np.float32)], -1).ravel()); t.image = i
    L.new(N.new("ShaderNodeTexCoord").outputs["UV"], t.inputs[0]); L.new(t.outputs[0], e.inputs[0]); e.inputs[1].default_value = E_("SKY", 1.0); L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
grid("sky", lambda U, V: (-2900 + U * 2900, np.full(U.shape, WY + 420.0), -400 + V * 1500, U, V), 1, 1, sky(), room)
FR = plain("frame", "#2a2e30", .5); boxes("frame", [(-4000, -270, WY - 10, WY + 60, -330, -268), (-330, -266, WY - 10, WY + 60, -330, 2200), (-1120, -1070, WY, WY + 60, -330, 2200), (-4000, -270, WY - 130, WY, -345, -322)], FR, room, bevel=3)
LVM = soft("louvre", "#8a8779", .8, .12); FARL = []
for k in range(14):
    x = -300 - 112 * k; o = grid("far_louvre", lambda U, V: ((U - .5) * 89, 5 * np.cos((U - .5) * 3), -255 + V * 2000 - 1700, U, V), 6, 1, LVM, room, thick=.6); o.location = Vector((x, WY - 70, 1700)) * MM; o.rotation_euler = (0, 0, D(58)); o.rotation_mode = 'ZYX'; FARL.append(o)
# the far lamp: enamelled dome, a brass-free stem, a real bulb in its socket
lp = empty("lamp", (E_("LPX", -400), WY - 270, SB), D(20), room); EN = plain("enamel", "#2c4640", .33); INN = plain("inner", "#b9b09a", .6)
lathe("lp_base", fil([(0, 0), (0, 78), (8, 78), (16, 66), (20, 12), (20, 0)], 3, 7), EN, lp, seg=72); tube("lp_stem", [(0, 0, 14), (0, 0, 150), (0, 4, 262), (0, 30, 318), (0, 62, 322), (0, 84, 300)], 5, DK := plain("lp_dark", "#141617", .4), lp, n=14)
hd = empty("lp_head", (0, 84, 292), 0, lp); hd.rotation_euler = (D(-14), 0, 0)
pr = [(12, 14), (4, 26), (-14, 52), (-38, 78), (-66, 92), (-72, 94)]; lathe("lp_shade", fil(pr, 6, 7), EN, hd, seg=96); lathe("lp_in", fil([(z_ - .5, r_ - 2.2) for z_, r_ in pr], 6, 7), INN, hd, seg=96); lathe("lp_cap", fil([(6, 0), (6, 17), (26, 15), (30, 8), (30, 0)], 2), DK, hd, seg=48); lathe("lp_sock", fil([(-22, 0), (-22, 13), (8, 13), (8, 0)], 1.5), DK, hd, seg=40)
lathe("lp_bulb", fil([(-84, 0), (-83, 12), (-72, 25), (-56, 28), (-40, 22), (-28, 13), (-20, 12)], 6, 7), emit("bulb", (1.0, .62, .30, 1), E_("BULB", 3.0)), hd, seg=48)
bl = bpy.data.lights.new("lp_l", 'POINT'); bl.color = (1.0, .66, .36); bl.energy = E_("LPE", 1.6); bl.shadow_soft_size = .03; o = link(bpy.data.objects.new("lp_l", bl), hd); o.location = (0, 0, -.100)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, parent=None, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx * MM; l.size_y = sy * MM; l.specular_factor = spec
    o = bpy.data.objects.new(name, l); link(o, parent); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
SA, SE = D(E_("SAZ", 128)), D(E_("SEL", 24)); SV = Vector((-math.sin(SA) * math.cos(SE), -math.cos(SA) * math.cos(SE), math.sin(SE))); SC = Vector((0, 15, 66))      # towards the low sun, left of the lens
l = bpy.data.lights.new("sun", 'SPOT'); l.color = (1.0, .74, .47); l.energy = E_("SUN", 4100); l.spot_size = D(9.5); l.spot_blend = .5; l.shadow_soft_size = E_("SRAD", 25) * MM; o = link(bpy.data.objects.new("sun", l)); o.location = (SC + SV * 6500) * MM; o.rotation_euler = SV.to_track_quat('Z', 'Y').to_euler()
area("lamp_soft", (1.0, .80, .58), E_("KEY", 2.4), 260, 260, (*at(120, 420), 760), (0, 0, 190), spec=.6)      # the desk lamp above the far side, out of frame
area("fill", (.62, .82, 1.0), E_("FILL", 1.2), 900, 700, (*at(620, -900), 620), (0, 0, 110), spec=.5)
area("front", (.80, .90, 1.0), E_("FRONT", .9), 700, 500, (*at(-500, -1300), 420), (0, 0, 110), spec=.3)
area("shelf", (1.0, .78, .55), E_("SHELF", 9), 300, 300, (300, WY - 1500, 1500), (500, WY, 0), room, spec=.3); area("shelf_c", (.62, .80, 1.0), E_("SHELFC", 14), 900, 600, (-1100, WY - 900, 900), (300, WY, -50), room, spec=.3)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.012, .015, .018, 1.0)
# the blind that cuts the sun: louvres 89 mm wide hang from a rail, 1.5 m from the stack towards the sun, never in view
NL, PITCH, HANG = 13, E_("PITCH", 104), 1250.0; bb = empty("blind"); bb.location = (SC + SV * 1500 + Vector((0, 0, HANG))) * MM; bb.rotation_euler = (0, 0, math.atan2(SV.x, -SV.y)); LOUV = []; LVN = soft("louvre_near", "#6b685c", .85, .1)
for k in range(NL):
    o = grid("louvre", lambda U, V: ((U - .5) * 89, 5 * np.cos((U - .5) * 3), -1750 + V * 1750, U, V), 6, 1, LVN, bb); o.location = Vector(((k - (NL - 1) / 2) * PITCH + E_("LSH", -40), 0, 0)) * MM; o.rotation_mode = 'ZYX'; o.visible_camera = o.visible_glossy = o.visible_diffuse = False; LOUV.append(o)      # ZYX: the turn first, then the swing along the row
def sway(f, k):
    """(swing, turn) of louvre k: a pendulum of 2.5 s, which is its natural time at this length; a wave runs along the row; the draught also leans the whole row."""
    g_ = gust(f + 14); p = 2 * math.pi * (f - 1) / NF; return D(1.05) * (.55 + .60 * g_) * math.sin(4 * p - .42 * k) + D(1.5) * math.sin(p - .5), D(E_("TURN", 57)) + D(5) * (.4 + .6 * g_) * math.sin(4 * p - .42 * k - 1.1)
# ── motion: every value keyed on every frame, past both ends of the loop ─────
cam = bpy.data.cameras.new("cam"); cam.lens = E_("LENS", 62); cam.sensor_width = 36; cam.clip_start = .02
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = E_("FSTOP", 14); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = link(bpy.data.objects.new("cam", cam)); sc.camera = co; bpy.context.view_layer.update(); PM = np.array(PG.matrix_world)
def on_page(x, y, z_=3.7): v = PM @ np.array([x * MM, y * MM, z_ * MM, 1]); return Vector(v[:3] / MM)
HERO = on_page(E_("HX", 0), E_("HY", 7)); FOC = on_page(E_("FX", -4), E_("FY", 3)); EL0, DIST, UPV = D(E_("ELE", 14)), E_("DIST", 250), D(E_("UPV", 3.3))
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; a = AZ + D(1.5) * math.sin(p); e = EL0 + D(.5) * math.cos(p); d = DIST - 5 * math.cos(p)
    loc = HERO + Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d; q = e - UPV; ax = Vector((math.sin(a) * math.cos(q), math.cos(a) * math.cos(q), -math.sin(q)))      # the lens looks a little above the clause, so the room comes in
    return loc * MM, ax.to_track_quat('-Z', 'Y').to_euler(), (FOC - loc).dot(ax) * MM
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    for p_, q_ in ((co, "location"), (co, "rotation_euler"), (cam.dof, "focus_distance")): p_.keyframe_insert(q_, frame=f)
    for o in MOVE:
        kb = o.data.shape_keys.key_blocks; i, r = divmod(f - KF[0], 2); o.data.shape_keys.eval_time = kb[1 + i].frame + (kb[2 + i].frame - kb[1 + i].frame) * r / 2; o.data.shape_keys.keyframe_insert("eval_time", frame=f)
    for k, o in enumerate(LOUV): s, t = sway(f, k); o.rotation_euler = (0, s, t); o.keyframe_insert("rotation_euler", frame=f)
    for k, o in enumerate(FARL): s, t = sway(f - 20, k); o.rotation_euler = (0, s * .35, D(58) + (t - D(52)) * .5); o.keyframe_insert("rotation_euler", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False         # must stay off: kept data lit the moving gauge wrongly in every frame but the first of a run
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02; cy.adaptive_min_samples = min(A.samples, 24)
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.transparent_max_bounces = 4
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
