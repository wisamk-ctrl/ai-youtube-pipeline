"""hospital-records-shelves, Blender Cycles: end-tab patient folders packed on a motor-driven shelving bay that rolls sideways on
floor rails in front of a fixed row of the same files; a bed-width hospital door with a wired-glass window behind.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything is a pure function of the frame number:
  the front bay rolls to the left on its two rails, rests, rolls back and rests, eased at both ends; its wheels
  turn with it; its folders lag and settle (damped swings driven by the bay's acceleration, solved over whole loops); its shadow
  leaves the fixed row behind, so the light opens over those files; the camera follows a fifth of the way on a small closed ellipse.
Gold once: the cast brass label holder on the shelf's lip. No letter, digit or logo: labels carry colour blocks and upright strokes.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.

Metres, real size. x to the right along the rails, y away from the lens, z up; the front bay's face is y = 0, its right end x = 0.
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
def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = [c * MM for c in loc]; o.parent = parent; return o
def grid(m, n, close=True):
    """Quads of an m x n vertex grid; the second index runs round and closes."""
    i = np.arange(m * n).reshape(m, n); j = np.roll(i, -1, 1) if close else i[:, 1:]; i = i if close else i[:, :-1]
    return np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)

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
MANILA = card("manila", ("#86765a", "#9a8968"), "#685940", "#b5a27c")
BUFF = card("oldbuff", ("#786c56", "#857860"), "#574a37", "#ab9c80")
GREY = card("greycard", ("#5d6462", "#6c7370"), "#444a48", "#989d98")
KRAFT = card("kraft", ("#6b5236", "#785d3f"), "#4a3824", "#a08760")            # the big film envelopes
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
def plate_uv(name, x0, x1, z0, z1, y, mat, parent):
    o = mesh(name, [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 1, 2, 3)], mat, parent, smooth=False); uv = o.data.uv_layers.new(name="UVMap")
    for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = q
    return o

def tubepath(name, pts, ra, rb, mat, parent, up=(0, 0, 1)):
    """An oval bar swept along a smoothed path; ra along 'up', rb across."""
    p = np.array(pts, float)
    for _ in range(4): a, b = p[:-1], p[1:]; q = np.stack([.75 * a + .25 * b, .25 * a + .75 * b], 1).reshape(-1, 3); p = np.concatenate([p[:1], q, p[-1:]])
    T = np.gradient(p, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; U = np.tile(np.array(up, float), (len(p), 1)); U -= T * (U * T).sum(1)[:, None]; U /= np.linalg.norm(U, axis=1)[:, None]; B = np.cross(T, U); k = 28; an = np.linspace(0, 2 * np.pi, k, endpoint=False)
    V = p[:, None] + ra * np.cos(an)[None, :, None] * U[:, None] + rb * np.sin(an)[None, :, None] * B[:, None]; return mesh(name, V.reshape(-1, 3), grid(len(p), k), mat, parent)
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
# colour blocks: faded printing inks. No violet, nothing near the brass.
INKS = {"red": "#663831", "rust": "#694836", "green": "#48574a", "teal": "#3a5a5c", "blue": "#43505b", "sand": "#7d7359", "grey": "#5f6362", "brown": "#4a372c", "white": "#756f60"}
def stickers():
    """Printed paper stickers, their colour in 'col': faded, rubbed pale where they turn round the tab's edge, handled dirty."""
    g = G("sticker"); a = g.N.new("ShaderNodeAttribute"); a.attribute_name = "col"; e = g.attr("edge"); n = g.noise(160, 5, rough=.75); big = g.noise(22, 3)
    c = g.mix(g.ramp(big, .35, .7, .0, .28), a.outputs["Color"], lin("#6d6656")); c = g.mix(g.ramp(g.math('ADD', g.math('MULTIPLY', e, .5), n), .84, 1.02, 0, .75), c, lin("#a39a84")); c = g.mix(g.ramp(n, .30, .44, .30, 0), c, lin("#2c2620"))
    g.set(Base_Color=c, Roughness=g.ramp(big, .35, .7, .42, .58), Specular_IOR_Level=.35, Normal=g.bump(n, .15, .0001)); return g.m
STICKER = stickers()
class Stick:
    def __init__(s): s.V, s.F, s.C, s.E = [], [], [], []
    def wrap(s, xe, w, z0, z1, ty, th, col, off=.00016):
        """A sticker folded round the tab's front edge: down one side, over the edge, back along the other."""
        xs = np.array([xe - w, xe - .0012, xe - .0002, xe + off, xe + off, xe - .0002, xe - .0012, xe - w]); os_ = np.array([-1, -1, -1, -.6, .6, 1, 1, 1]) * (th / 2 + off); ed = np.array([0, .3, .9, 1, 1, .9, .3, 0]); zs = np.linspace(z0, z1, 4); n = sum(map(len, s.V))
        X, Z = np.meshgrid(xs, zs); Y = ty(np.minimum(X, xe), Z) + os_[None, :]; s.V.append(np.stack([X, Y, Z], -1).reshape(-1, 3)); s.F.append(grid(4, 8, False) + n); s.C.append(np.tile(np.array(col), (32, 1))); s.E.append(np.tile(ed, 4))
    def mark(s, x0, x1, z0, z1, ty, th, col, side=-1):
        n = sum(map(len, s.V)); X = np.array([x0, x1, x1, x0]); Z = np.array([z0, z0, z1, z1]); Y = ty(X, Z) + side * (th / 2 + .00026); s.V.append(np.stack([X, Y, Z], -1)); s.F.append(np.array([[0, 1, 2, 3]]) + n); s.C.append(np.tile(np.array(col), (4, 1))); s.E.append(np.zeros(4))
    def done(s, name, parent):
        o = mesh(name, np.concatenate(s.V), np.concatenate(s.F), STICKER, parent, smooth=False, attrs={"edge": np.concatenate(s.E)}); a = o.data.attributes.new("col", 'FLOAT_COLOR', 'POINT'); a.data.foreach_set("color", np.concatenate(s.C).astype(np.float32).ravel()); return o
TAB = .0165
def endtab(name, parent, seed, thick, mat, cols, coarse=False, out=0.0, over=0.0):
    """An end-tab folder: local x runs toward the aisle, y is its thickness. The back cover reaches TAB further out than the papers and
    carries the stickers. Pivot at the foot of its front cover. Returns (empty, thickness at the foot, thickness at the top)."""
    r = random.Random(seed); o = empty(name, parent); cb, pb, st = Bag(), Bag(), Stick(); fan = r.uniform(.04, .16); th = .00085
    b1, b2, p1, p2 = r.gauss(0, .0011), r.gauss(0, .0011), r.uniform(0, 6), r.uniform(0, 6)
    def surf(off, own=0.0, op=0.0):
        return lambda X, Z: off * (1 + fan * np.clip(Z / FH, 0, 1.1) ** 1.4) + b1 * np.sin(math.pi * Z / FH) * 1.3 + b2 * np.sin(X * 11 + p1) * (Z / FH) ** 2 + own * np.sin(Z * 19 + op) * (Z / FH)
    X1 = FW / 2 + out; X0 = X1 - .17; nx, nz = (4, 6) if coarse else (12, 20); tone = r.random(); dh = r.gauss(0, .0016)
    bent = (r.uniform(.012, .020), math.radians(-r.uniform(20, 48))) if r.random() < .16 and not coarse else None
    cb.sheet(X0, X1 - r.uniform(.001, .004), 0, FH + dh - r.uniform(.001, .006), surf(0), th, nx, nz, .007, tone, bent); y = th * .5
    while y < thick - .0012:
        t = min(.0014 if over else .0020, max(.0005, r.lognormvariate(math.log(.0009), .5))); y += r.choice((.0001, .00015, .0003, .0006)) + t / 2
        x1 = X1 - .009 + r.gauss(0, .0012) + (r.uniform(.002, .008) * (1 + over) if r.random() < .13 + .2 * over else 0) - (r.uniform(.004, .012) if r.random() < .12 else 0); zt = FH + dh - .011 + r.gauss(0, .002) - (r.uniform(.006, .05) if r.random() < .16 else 0) + (r.uniform(.002, .008) * over)
        pb.sheet(x1 - .14, x1, .001, zt, surf(y, r.uniform(0, .0002), r.uniform(0, 6)), t, 3, 7 if not coarse else 4, .0012, r.random()); y += t / 2
    y += .0004 + th / 2; ty = surf(y); cb.sheet(X0, X1, 0, FH + dh, ty, th, nx, nz, .006, tone)
    xe = X1 + TAB; cb.sheet(X1 - .010, xe, .008, FH - .008 + dh, ty, th * .98, 5, nz, .006, tone, hot=.8)
    if cols:
        ink = lin("#1d1a17"); z = FH + dh - .0155; w = TAB - .0008
        for k, c in enumerate(cols[:3]):
            j = r.gauss(0, .0005); a, b = z - .0265 + j, z - .0010 + j; z -= .0268
            if r.random() < .03: continue                                    # one has come off
            v = r.uniform(.86, 1.10); st.wrap(xe, w - r.uniform(0, .0008), a, b, ty, th, [min(1, q * v) for q in lin(INKS[c])[:3]] + [1])
            m = (sum(map(ord, c)) + k) % 3 + 1                                # one to three strokes, the same on every block of one colour
            for q in range(m): zz = (a + b) / 2 + (q - (m - 1) / 2) * .0046; st.mark(xe - .0115, xe - .0045, zz - .0008, zz + .0008, ty, th, ink)
        z -= .006; b = z + r.gauss(0, .0012); a = b - r.uniform(.050, .058); tn = r.uniform(.55, .92); st.wrap(xe, w, a, b, ty, th, [q * tn for q in lin(INKS["white"])[:3]] + [1])
        for row in (0, 1):                                                   # the name label, read sideways: strokes on two straight lines at one pitch
            zz = b - .004; end = a + r.uniform(.006, .022); xb = xe - .0040 - row * .0058
            while zz > end:
                for _ in range(r.randrange(2, 5)): st.mark(xb - .0034, xb, zz - .00055, zz + .00055, ty, th, ink); zz -= .0024
                zz -= .0030
        if r.random() < .8: b = .050 + r.gauss(0, .001); st.wrap(xe, w, b - .017, b, ty, th, lin(INKS[cols[3]]))
        st.done(name + "_s", o)
    cb.done(name + "_c", mat, o); pb.done(name + "_p", PAPER, o); return o, y + th, y * (1 + fan) + th
def envelope(name, parent, seed, thick):
    """A film envelope: kraft paper, taller and deeper than the folders, its open side out, the grey films just showing."""
    r = random.Random(seed); o = empty(name, parent); cb, pb = Bag(), Bag(); h = r.uniform(.252, .262); X1 = FW / 2 + .020 + r.uniform(0, .008); b = r.gauss(0, .0016); p = r.uniform(0, 6)
    sf = lambda off: (lambda X, Z: off * (1 + .1 * Z / h) + b * np.sin(math.pi * Z / h) + .0009 * np.sin(Z * 26 + X * 9 + p))
    cb.sheet(X1 - .2, X1 - .004, 0, h - .002, sf(0), .0006, 10, 18, .002, r.random()); y = .0008
    while y < thick: pb.sheet(X1 - .16, X1 - .007 - r.uniform(0, .006), .001, h - r.uniform(.006, .014), sf(y), .0005, 3, 7, .003, .88); y += r.uniform(.0008, .0014)
    cb.sheet(X1 - .2, X1, 0, h, sf(y + .0006), .0006, 10, 18, .002, r.random()); cb.done(name + "_c", KRAFT, o); pb.done(name + "_p", FILM, o); return o, y + .0014, y * 1.1 + .0014
g = G("film"); g.set(Base_Color=lin("#1b2226"), Roughness=.28); FILM = g.m

pn = PAPER.node_tree; pl = pn.nodes["Principled BSDF"].inputs["Base Color"].links[0].from_socket; dk = pn.nodes.new("ShaderNodeMix"); dk.data_type = "RGBA"; dk.blend_type = "MULTIPLY"; dk.inputs[0].default_value = 1; pn.links.new(pl, dk.inputs[6]); dk.inputs[7].default_value = (.60, .575, .53, 1); pn.links.new(dk.outputs[2], pn.nodes["Principled BSDF"].inputs["Base Color"])      # older, darker sheets than in the drawer clip

# ── shelving ─────────────────────────────────────────────────────────────────
ENAMEL = enamel("enamel", "#4b4a45", "#58564f", 1.5, .38); ENBG = enamel("enamel_bg", "#454541", "#504f49", .8, .45); DARKST = enamel("undercarriage", "#25292a", "#2e3333", .5, .42)
STEEL = steel("steel", "#85868a", .32, grain=(18, 900, 1800), amt=.10, bump=.10); RAILM = steel("railtop", "#8b8c8e", .30, grain=(1.5, 1400, 900), amt=.10, bump=.05)
def brass():
    """Old cast brass: one even tone, polished on its raised edges by hands, dull in its corners."""
    g = G("brass"); hand = g.ramp(g.noise(60, 2), .35, .68); g.set(Metallic=1.0, Base_Color=g.mix(g.math('MULTIPLY', g.attr("grime"), .75), lin("#b08c40"), lin("#2a1a08")), Roughness=g.math('ADD', .27, g.math('MULTIPLY', hand, .09)), Normal=g.bump(g.noise(900, 2), .06, .00004)); return g.m
BRASS = brass()
BAYW, DEPTH, Z0, PITCH = .92, .330, .118, .292                               # one bay; the first shelf's top and the shelves' pitch
LIP = .030
def shelving(name, parent, x1, bays, levels, mat, coarse=False, seed=1, post=.028):
    """Steel uprights, folded shelves with a lip, sheet dividers. Its face is the parent's y = 0, its right end x1."""
    p = empty(name, parent)
    for b in range(bays + 1):
        x = x1 - b * BAYW; a = (x - post, x) if b == 0 else (x - post / 2, x + post / 2)
        ebox("post", a[0], a[1], -.004, .034, Z0 - .035, Z0 + levels * PITCH + .1, mat, p, .0022, 3); ebox("post_b", a[0], a[1], DEPTH - .034, DEPTH, Z0 - .035, Z0 + levels * PITCH + .1, mat, p, .0022, 2)
        ebox("side", (a[0] + a[1]) / 2 - .0008, (a[0] + a[1]) / 2 + .0008, .03, DEPTH - .03, Z0 - .02, Z0 + levels * PITCH + .1, mat, p, .0005, 1)
        if not coarse: boxes("slots", [((a[0] + a[1]) / 2 - .0022, (a[0] + a[1]) / 2 + .0022, -.0043, -.0030, z, z + .013) for z in np.arange(Z0 + .015, Z0 + levels * PITCH, .0292)], BLACK, p, .0008, 2)
    for b in range(bays):
        xr = x1 - b * BAYW - (post if b == 0 else post / 2); xl = x1 - (b + 1) * BAYW + post / 2
        for l in range(levels + 1):
            z = Z0 + l * PITCH; ebox("shelf", xl + .0006, xr - .0006, .004, DEPTH - .004, z - .0016, z, mat, p, .0005, 1); ebox("lip", xl + .0006, xr - .0006, 0, .0032, z - LIP, z + .0006, mat, p, .0014, 3); ebox("lip_u", xl + .0006, xr - .0006, .003, .016, z - LIP, z - LIP + .0014, mat, p, .0005, 1)
    return p
def divider(parent, x, z, mat): ebox("divider", x - .0008, x + .0008, .022, DEPTH - .02, z, z + .205, mat, parent, .0007, 2); ebox("div_edge", x - .0022, x + .0022, .019, .024, z + .0, z + .206, mat, parent, .0020, 3)
FOL = []                                                                    # (object, foot, thickness foot, top, resting lean, run id, moving)
HUES = ["red", "green", "blue", "sand", "teal", "rust", "grey", "brown"]
def fill(parent, xl, xr, z, seed, lead, coarse=False, moving=True, slack=.030, lean=5.0, env=(), full=1.0):
    """One compartment between two dividers, filled from the left; folders are filed by colour, so the bands run on from one to the next."""
    row = empty("row", parent); row.location = (xl, .012 + FW / 2 + TAB, z); row.rotation_euler = (0, 0, -math.pi / 2); r = random.Random(seed); y = .003 + (.0 if lean < 4 else .002); i = 0; W_ = (xr - xl) * full - slack; b = r.randrange(8); c = r.randrange(8); run = r.randrange(3, 8)
    while True:
        t = r.choice((.005, .006, .008, .009, .011, .013, .016)) * r.uniform(.85, 1.15); over = 0.0
        if r.random() < .11: t, over = r.uniform(.021, .030), 1.0
        if y + t > W_: break
        if i in env: o, tf, tt = envelope("env%d_%d" % (seed, i), row, seed * 100 + i, r.uniform(.004, .009))
        else:
            mt = r.choice((MANILA, MANILA, MANILA, BUFF, BUFF, GREY)); d = r.choice(("sand", "teal", "red", "grey"))
            o, tf, tt = endtab("f%d_%d" % (seed, i), row, seed * 100 + i, t, mt, (lead, HUES[b], HUES[c], d), coarse, r.gauss(0, .0016) - (r.uniform(.004, .012) if r.random() < .06 else 0) + (r.uniform(.004, .009) if r.random() < .08 else 0), over)
        FOL.append((o, y, tf, tt, math.radians(max(.4, r.gauss(lean, .9))), seed, moving)); y += tf + r.choice((.0006, .001, .0018, .003)); i += 1; run -= 1
        if r.random() < .55: c = (c + 1) % 8
        if run <= 0: b = (b + r.choice((1, 3))) % 8; run = r.randrange(5, 11)
bay = empty("bay"); shelving("m", bay, 0, 2, 3, ENAMEL)
PW = .028; X = [-BAYW + PW / 2, -.618, -.318, -PW]
for l in range(2):
    for x in X[1:3]: divider(bay, x, Z0 + l * PITCH, ENAMEL)
fill(bay, X[0], X[1], Z0, 11, "teal", lean=3.0, slack=.032); fill(bay, X[1], X[2], Z0, 12, "red", lean=5.5, slack=.040, env=(6, 7, 15)); fill(bay, X[2], X[3], Z0, 23, "blue", lean=2.6, slack=.026)
fill(bay, X[0], X[1], Z0 + PITCH, 14, "green", lean=5.5, slack=.040); fill(bay, X[1], X[2], Z0 + PITCH, 15, "sand", lean=2.6, slack=.026); fill(bay, X[2], X[3], Z0 + PITCH, 16, "rust", lean=8.5, slack=.050, full=.86, env=(3,))
# the carriage: two long beams on flanged wheels, a geared motor and its drive shaft
ebox("beam", -1.84, 0, .000, .034, .050, .0845, DARKST, bay, .004, 4); ebox("beam_b", -1.84, 0, DEPTH - .034, DEPTH, .050, .0845, DARKST, bay, .004, 3); ebox("buffer", 0, .016, -.002, DEPTH, .058, .080, enamel("rubber", "#1a1b1b", "#222322", .0, .6), bay, .005, 4)
def lathe(name, prof, mat, parent, n=64):
    """prof = [(radius, height toward the lens)] in mm, turned about y."""
    an = np.linspace(0, 2 * np.pi, n, endpoint=False); p = np.array(prof) * MM; V = np.stack([p[:, 0:1] * np.cos(an), np.broadcast_to(-p[:, 1:2], (len(p), n)), p[:, 0:1] * np.sin(an)], -1); m = len(p); return mesh(name, V.reshape(-1, 3), grid(m, n)[:, ::-1], mat, parent)
HUBM = steel("hub", "#5a5b5c", .40, grain=(300, 300, 300), amt=.08, bump=.05)
WR = .034; WHEELS = []; RTOP = .010
for x in (-.13, -.80, -1.6):
    for y in (.017, DEPTH - .017):
        w = empty("wheel", bay, (x * 1000, y * 1000, (RTOP + WR) * 1000)); WHEELS.append(w); lathe("tyre", [(8, 15), (20, 15), (22, 13), (30, 13), (32, 15.5), (38, 15.5), (39, 14.5), (39, 11), (34, 10), (34, -10), (39, -11), (39, -15), (8, -15)], STEEL, w); lathe("hub", [(8.5, 0), (8.5, 19), (7, 20.5), (.01, 21)], HUBM, w, 6)
        for k in range(5): a = 2 * math.pi * k / 5; q = lathe("bolt", [(2.6, 0), (2.6, 15.6), (2.0, 16.4), (.01, 16.6)], HUBM, w, 6); q.location = (.0145 * math.cos(a), 0, .0145 * math.sin(a))
    for y0 in (-.006, .036): ebox("fork", x - .020, x + .020, y0, y0 + .004, RTOP + WR - .012, .062, DARKST, bay, .0015, 2) if y0 > 0 else None
ROOM = empty("room")
for y in (.017, DEPTH - .017): ebox("rail", -3, 1.95, y - .0085, y + .0085, -.004, RTOP, RAILM, ROOM, .0016, 3); ebox("rail_bed", -3, 1.95, y - .030, y + .030, -.006, .0022, DARKST, ROOM, .001, 2)
# the geared motor sits inside the front beam, behind a louvred cover with four screws
MX = -.375; ebox("motor_cover", MX - .085, MX + .085, -.0035, .002, .0530, .0815, DARKST, bay, .0016, 3); boxes("louvres", [(MX - .055 + k * .0125, MX - .055 + k * .0125 + .0045, -.0040, -.0030, .0585, .0760) for k in range(9)], BLACK, bay, .0010, 2)
for sx in (-1, 1): q = lathe("cover_screw", [(4.2, 0), (4.0, 1.6), (2.8, 2.5), (.01, 2.8)], HUBM, bay, 20); q.location = (MX + sx * .074, -.0035, .0672)
# the brass label holder: a thick cast frame, two round-headed screws, an old card in it
HX = E("HX", -.235); HZ = Z0 + PITCH - LIP / 2 + .0; hold = empty("holder", bay, (HX * 1000, 0, HZ * 1000)); hw, hh, bw, bt = .044, .0165, .0052, .0058
u = np.arange(-60, 60.01, .25); v = np.arange(-20, 20.01, .25); U, V_ = np.meshgrid(u, v)
def rrect(u, v, cu, cv, hu, hv, r): x, y = np.abs(u - cu) - hu + r, np.abs(v - cv) - hv + r; return -(np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r)
out_ = np.maximum(rrect(U, V_, 0, 0, 42, 15.5, 2.5), np.maximum(7.2 - np.hypot(U - 45, V_), 7.2 - np.hypot(U + 45, V_))); inn = rrect(U, V_, 0, 0, 36.5, 10.2, 1.2)
d = np.minimum(out_, -inn); q = np.clip(d / 2.2, 0, 1); h = np.where(d > 0, 4.6 * np.sqrt(np.maximum(1 - (1 - q) ** 2, 0)) + .6, 0)
for s_ in (-1, 1): R_ = np.hypot(U - s_ * 46.5, V_); h = np.where(R_ < 3.6, 4.6 + 1.7 * np.sqrt(np.clip(1 - (R_ / 3.7) ** 2, 0, 1)) - 1.0 * (np.abs((U - s_ * 46.5) * .5 + V_ * .87) < .45), h)
gr = np.zeros_like(h)
for s_ in (-1, 1): gr = np.maximum(gr, np.exp(-((np.hypot(U - s_ * 46.5, V_) - 3.8) / .6) ** 2))
gr = np.maximum(gr, np.exp(-(np.clip(d, 0, 9) / .45) ** 2) * .8); idx = np.arange(U.size).reshape(U.shape); qd = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1); kp = d > 0; k_ = kp[:-1, :-1] & kp[1:, 1:] & kp[:-1, 1:] & kp[1:, :-1]
mesh("brass_holder", np.stack([U, -h, V_], -1).reshape(-1, 3) * MM, qd[k_], BRASS, hold, attrs={"grime": gr})
plate_uv("holder_card", -.0372, .0372, -.0108, .0108, -.0011, printed("holdercard", 74, 21, 8, "#575143", rows=2), hold)

# ── the fixed row behind, and the room ───────────────────────────────────────
RY, RX = .47, E("RX", .42); back = empty("back"); back.location = (0, RY, 0); shelving("r", back, RX, 2, 3, ENBG, True); ebox("plinth", RX - 1.84, RX, .01, DEPTH, 0, Z0 - .03, DARKST, back, .003, 2)
XR = [RX - BAYW + PW / 2, RX - .618, RX - .318, RX - PW]; k = 0
for l in range(3):
    for x in XR[1:3]: divider(back, x, Z0 + l * PITCH, ENBG)
    for a, b in zip(XR[:-1], XR[1:]): fill(back, a, b, Z0 + l * PITCH, 40 + k, HUES[(k * 3 + 1) % 8], True, False, .03, (3.0, 5.5, 2.0, 7.5)[k % 4]); k += 1
def soft(name, col, rough, metallic=0.0, col2=None, sc_=2.0):
    g = G(name); g.set(Base_Color=g.mix(g.ramp(g.noise(sc_, 4, rough=.6), .35, .68), lin(col), lin(col2 or col)), Roughness=rough, Metallic=metallic, Specular_IOR_Level=.3); return g.m
def lino():
    """Sheet linoleum: a marbled fleck, waxed and scuffed, dull where people walk."""
    g = G("lino"); fl = g.noise(60, 5, (1, 2.2, 1), rough=.7); big = g.noise(2.6, 4, rough=.6); c = g.mix(g.ramp(fl, .38, .64), lin("#41473f"), lin("#4e534a")); c = g.mix(g.ramp(big, .4, .7, 0, .5), c, lin("#2c302d"))
    g.set(Base_Color=c, Roughness=g.ramp(big, .35, .68, .24, .36), Specular_IOR_Level=.45, Normal=g.bump(g.noise(9, 2), .05, .001)); return g.m
WX = E("WX", 3.0); boxes("floor", [(-4, WX, -4, 6, -.03, 0)], lino(), ROOM)
WALLU = soft("wall_up", "#5e645e", .8, 0, "#6a6f66"); WALLD = soft("wall_low", "#39514f", .5, 0, "#425b58"); DOORM = soft("door", "#4b5a5e", .42, 0, "#55656a", 5); FRM = soft("dframe", "#3a4042", .4); SST = soft("stainless", "#7d8486", .42, .55, "#8b9193", 9); RAILW = soft("crash", "#5d5b50", .42, 0, "#6d6a5d", 14); ALU = soft("alu", "#8a8f90", .35, .9)
DY0 = E("DY0", 2.46); DW = 1.36; DY1 = DY0 + DW                              # the opening of a bed-width door, one and a half leaves
boxes("wall_u", [(WX, WX + .12, -4, DY0, 1.10, 3), (WX, WX + .12, DY1, 6, 1.10, 3), (WX, WX + .12, DY0, DY1, 2.14, 3)], WALLU, ROOM); boxes("wall_d", [(WX - .004, WX + .12, -4, DY0 - .05, 0, 1.10), (WX - .004, WX + .12, DY1 + .05, 6, 0, 1.10)], WALLD, ROOM, .002, 2)
boxes("wall_back", [(-4, WX, 5.4, 5.5, 0, 3)], WALLU, ROOM); boxes("ceil", [(-4, WX, -4, 6, 2.7, 2.72)], WALLU, ROOM); boxes("skirt", [(WX - .014, WX, -4, DY0 - .05, 0, .10), (WX - .014, WX, DY1 + .05, 6, 0, .10)], FRM, ROOM, .004, 2)
ebox("jamb", WX - .022, WX + .13, DY0 - .055, DY0, 0, 2.19, FRM, ROOM, .004, 3); ebox("jamb", WX - .022, WX + .13, DY1, DY1 + .055, 0, 2.19, FRM, ROOM, .004, 3); ebox("head", WX - .022, WX + .13, DY0, DY1, 2.14, 2.19, FRM, ROOM, .004, 3)
def leaf(y0, y1, wy0, wy1, wz0=.62, wz1=1.78):
    xs = (WX + .012, WX + .058)
    boxes("leaf", [(*xs, y0, wy0, .008, 2.135), (*xs, wy1, y1, .008, 2.135), (*xs, wy0, wy1, .008, wz0), (*xs, wy0, wy1, wz1, 2.135)], DOORM, ROOM)
    b = .022; boxes("wframe", [(xs[0] - .008, xs[1], wy0 - b, wy0, wz0 - b, wz1 + b), (xs[0] - .008, xs[1], wy1, wy1 + b, wz0 - b, wz1 + b), (xs[0] - .008, xs[1], wy0, wy1, wz0 - b, wz0), (xs[0] - .008, xs[1], wy0, wy1, wz1, wz1 + b)], ALU, ROOM, .003, 2)
    boxes("wires", [(xs[0] + .02, xs[0] + .0212, y - .0012, y + .0012, wz0, wz1) for y in np.arange(wy0 + .02, wy1, .038)] + [(xs[0] + .02, xs[0] + .0212, wy0, wy1, z - .0012, z + .0012) for z in np.arange(wz0 + .02, wz1, .038)], FRM, ROOM)
    ebox("kick", xs[0] - .002, xs[0], y0 + .03, y1 - .03, .03, .34, SST, ROOM, .0008, 1); ebox("bump", xs[0] - .020, xs[0], y0 + .02, y1 - .02, .47, .55, RAILW, ROOM, .009, 5)
MS = DY0 + .94; leaf(DY0 + .003, MS - .002, DY0 + .34, DY0 + .64); leaf(MS + .002, DY1 - .003, MS + .13, MS + .29)
for y0, y1 in ((-4, DY0 - .10), (DY1 + .10, 6)):                             # crash rails: a rubbed upper handrail on brackets, a bumper lower down
    ebox("handrail", WX - .075, WX - .040, y0, y1, .80, .93, RAILW, ROOM, .014, 5); ebox("bumper", WX - .034, WX - .004, y0, y1, .24, .36, RAILW, ROOM, .012, 5); boxes("brackets", [(WX - .045, WX, y - .02, y + .02, .84, .89) for y in np.arange(y0 + .12, y1, .6)], ALU, ROOM, .004, 2)
def emit(name, s):
    """The corridor outside: pale wall, brighter toward the ceiling, two lamps."""
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; L = m.node_tree.links; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission"); e.inputs[1].default_value = s; c = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(c.outputs["Object"], sp.inputs[0]); r = N.new("ShaderNodeMapRange"); r.interpolation_type = 'SMOOTHSTEP'; r.inputs[1].default_value = .35; r.inputs[2].default_value = 1.7; L.new(sp.outputs[2], r.inputs[0])
    x = N.new("ShaderNodeMix"); x.data_type = 'RGBA'; L.new(r.outputs[0], x.inputs[0]); x.inputs[6].default_value = (.20, .28, .30, 1); x.inputs[7].default_value = (.62, .80, .84, 1); L.new(x.outputs[2], e.inputs[0]); L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
boxes("corridor", [(WX + 2.6, WX + 2.62, -1, 9, 0, 2.6)], emit("corridor", E("CO", .75)), ROOM); CDK = soft("corr_dark", "#2c383b", .6); boxes("corr_door", [(WX + 2.5, WX + 2.58, y, y + .9, 0, 2.05) for y in (3.4, 5.6)], CDK, ROOM, .01, 2); boxes("corr_rail", [(WX + 2.5, WX + 2.58, -1, 9, .82, .92)], soft("corr_rail", "#66787b", .6), ROOM, .01, 3)
def trolley(x, y, rot):
    """A two-tray clinic trolley: bent tube frame, trays with a raised rim, castors, a few files put down on it."""
    t = empty("trolley", ROOM); t.location = (x, y, 0); t.rotation_euler = (0, 0, rot); L_, W_ = .36, .22
    for sy in (-1, 1): tubepath("frame", [(-L_, sy * W_, .10), (-L_, sy * W_, .68), (-L_, sy * W_, .78), (-L_ - .05, sy * W_, .82)], .0125, .0125, SST, t, up=(0, 1, 0)); tubepath("frame", [(L_, sy * W_, .10), (L_, sy * W_, .4), (L_, sy * W_, .70)], .0125, .0125, SST, t, up=(0, 1, 0))
    tubepath("push", [(-L_ - .05, -W_, .82), (-L_ - .05, 0, .82), (-L_ - .05, W_, .82)], .0125, .0125, SST, t)
    for z in (.24, .655): boxes("tray", [(-L_, L_, -W_, W_, z, z + .003), (-L_, L_, -W_, -W_ + .004, z, z + .013), (-L_, L_, W_ - .004, W_, z, z + .013), (-L_, -L_ + .004, -W_, W_, z, z + .013), (L_ - .004, L_, -W_, W_, z, z + .013)], SST, t, .0015, 2)
    for sx in (-1, 1):
        for sy in (-1, 1): q = lathe("castor", [(12, 11), (46, 11), (50, 8), (50, -8), (46, -11), (12, -11)], BLACK, t, 32); q.location = (sx * L_ + .012, sy * W_, .05); boxes("cfork", [(sx * L_ - .016, sx * L_ + .026, sy * W_ + k * .016 - .0015, sy * W_ + k * .016 + .0015, .04, .112) for k in (-1, 1)], SST, t, .001, 1)
    f = empty("tface", t, (0, -W_ * 1000 + 8, 0)); divider(f, .30, .243, SST); fill(f, -.33, .29, .243, 77, "green", True, False, .05, 5.0)     # files waiting to go back on the shelf
trolley(E("TX", 2.31), E("TY", 1.41), math.radians(E("TR", -24)))

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, spec=1.0, spread=180):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy; l.specular_factor = spec; l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
WARM = (1.0, .84, .66); COOL = (.68, .87, 1.0)
area("key", WARM, E("KE", 7.6), .22, .22, (E("KLX", -1.12), E("KLY", -1.05), E("KLZ", 1.75)), (-.24, 0, .36), spread=E("KSP", 40))   # a lamp over the walkway: rakes along the tabs, throws the bay's shadow on the row behind
area("fill", COOL, E("FE", 5), 1.6, .8, (.9, -2.2, 1.7), (-.3, 0, .35)).visible_glossy = False
area("door", COOL, E("DE", 40), .24, 1.1, (WX - .05, DY0 + .49, 1.2), (-.2, .1, .25)).visible_glossy = False       # what falls in through the glass
area("rim", COOL, E("RE", 11), .4, .4, (1.25, -.35, 1.55), (.12, .47, .35))      # the next ceiling lamp along: reaches the row behind past the bay's end
area("doorwash", (.86, .95, 1.0), E("DW", 40), .5, .5, (WX - 1.5, 1.2, 2.4), (WX - .3, 2.0, .6)).visible_glossy = False
kc = area("brasscard", (1.0, .90, .72), E("KC", 1.7), .5, .5, (HX + .55, -.75, .62), (HX, 0, HZ)); kc.parent = bay     # a warm card for the brass to mirror; it lights nothing else and rides along
br = bpy.data.collections.new("brass_on"); br.objects.link(bpy.data.objects["brass_holder"]); kc.light_linking.receiver_collection = br
area("trolley", (1.0, .93, .82), E("TE", 9), .3, .3, (1.45, .20, 1.75), (2.2, 1.35, .42), spread=60).visible_glossy = False
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.012, .015, .017, 1)

# ── motion ───────────────────────────────────────────────────────────────────
TRAVEL = E("TRAVEL", .24); SUB = 8; TT = np.arange(NF * SUB) / SUB            # frame - 1, in eighths
def roll():
    """0..1: how far to the left the bay has rolled. The speed is an eased trapezoid, so nothing starts or stops with a jerk."""
    v = np.zeros_like(TT); S5 = lambda x: (lambda q: q * q * q * (q * (6 * q - 15) + 10))(np.clip(x, 0, 1))
    for a, b, s in ((6, 132, 1), (156, 282, -1)): v += s * S5((TT - a) / 34) * S5((b - TT) / 38)
    p = np.cumsum(v); return p / p.max()
DR = -TRAVEL * roll(); ACC = (np.roll(DR, -SUB) - 2 * DR + np.roll(DR, SUB)) * FPS ** 2
def swing(force, hz, zeta):
    """A damped pendulum under a periodic force, solved loop after loop until it repeats itself."""
    w = 2 * math.pi * hz; dt = 1 / FPS / SUB; x = v = 0.0; n = len(force); out = np.zeros(n)
    for _ in range(8):
        for i in range(n): v += dt * (w * w * (force[i] - x) - 2 * zeta * w * v); x += dt * v; out[i] = x
    return out
at = lambda arr, f: float(np.interp(((f - 1) % NF) * SUB, np.arange(len(arr) + 1), np.append(arr, arr[0])))
af = -ACC / np.abs(ACC).max(); MOV = [q for q in FOL if q[6]]; FLEAN = []; rl = random.Random(6)
bank = [swing(af, .8 + .05 * k, .34 + .02 * k) for k in range(5)]
for i, q in enumerate(MOV): FLEAN.append(q[4] + math.radians(min(rl.uniform(2.0, 3.2), math.degrees(q[4]) * .75) * (.7 if q[2] > .02 else 1)) * np.roll(bank[rl.randrange(5)], int((2 + (i % 23) * .5) * SUB)))
def pack(rows, angles):
    """Folders cannot pass through each other: each one's top stays behind the one it leans away from."""
    out, prev, run = [], None, None
    for q, a in zip(rows, angles):
        y, tt = q[1], q[3]
        if q[5] != run: prev, run = None, q[5]
        if prev is not None: a = max(a, math.asin(min(.6, (prev - y) / FH)))
        prev = y + FH * math.sin(a) + tt + .0004; out.append(a)
    return out
leans = lambda f: pack(MOV, [at(a, f) for a in FLEAN])
FIX = [q for q in FOL if not q[6]]
for q, a in zip(FIX, pack(FIX, [q[4] for q in FIX])): q[0].location = (0, q[1], .001); q[0].rotation_euler = (-a, 0, 0)
cam = bpy.data.cameras.new("cam"); cam.lens = E("LENS", 60); cam.sensor_width = 36; cam.clip_start = .05; cam.dof.use_dof = True; cam.dof.aperture_fstop = E('FSTOP', 8); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.shift_y = E("SHY", -.05)
AZ, FOLLOW = math.radians(E("AZ", 37)), E("FOLLOW", .2)
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; loc = Vector((E("CX", -1.10) + FOLLOW * at(DR, f) + .010 * math.sin(p), -E("CD", 1.20), E("CZ", .30) + .006 * math.cos(p))); a = AZ + math.radians(.35) * math.sin(p)
    ax = Vector((math.sin(a), math.cos(a), math.tan(math.radians(E("EL", 0))))).normalized(); foc = Vector((at(DR, f) + E("FX", -.36), .0, .34)); return loc, ax.to_track_quat('-Z', 'Y').to_euler(), (foc - loc).dot(ax)
def state(f): return [at(DR, f)] + leans(f) + list(cam_at(f)[0]) + [cam_at(f)[2]]
print("LOOP frame 1 vs 301: largest difference %.2e | 1 vs 2: %.2e" % (max(abs(a - b) for a, b in zip(state(1), state(301))), max(abs(a - b) for a, b in zip(state(1), state(2)))))
L_ = np.degrees(np.array([leans(f) for f in range(1, 301)])); sp_ = np.abs(np.diff(DR[::SUB])).max() * 1000; pt = np.mean([q[2] + .0016 for q in MOV]) * 1000
print("FOLDERS %d moving + %d, lean %.1f..%.1f deg, swing of each %.1f..%.1f, fastest %.2f deg/frame" % (len(MOV), len(FIX), L_.min(), L_.max(), np.ptp(L_, axis=0).min(), np.ptp(L_, axis=0).max(), np.abs(np.diff(L_, axis=0)).max()))
print("SPEED %.2f mm/frame at most, %.2f against the camera; folders every %.1f mm: %.2f of their spacing" % (sp_, sp_ * (1 - FOLLOW), pt, sp_ * (1 - FOLLOW) / pt))
for s_ in sorted({q[5] for q in MOV}):                                       # does the last folder of each run stay clear of its divider?
    ii = [i for i, q in enumerate(MOV) if q[5] == s_]; q = MOV[ii[-1]]; print("  run %d: %d folders, top of the last reaches %.0f mm" % (s_, len(ii), 1000 * (q[1] + FH * math.sin(math.radians(L_[:, ii[-1]].max())) + q[3])))
import sys; sys.stdout.flush()
if A.loop_only: raise SystemExit
prev = None
for f in range(-4, NF + 8):                                                 # the whole loop in every run, so a frame never depends on where its batch starts
    d = at(DR, f); bay.location = (d, 0, 0); bay.keyframe_insert("location", frame=f)
    for w in WHEELS: w.rotation_euler = (0, d / WR, 0); w.keyframe_insert("rotation_euler", frame=f)
    for q, a in zip(MOV, leans(f)): q[0].location = (0, q[1], .001); q[0].rotation_euler = (-a, 0, 0); q[0].keyframe_insert("rotation_euler", frame=f)
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.065; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 0; cy.transparent_max_bounces = 2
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
