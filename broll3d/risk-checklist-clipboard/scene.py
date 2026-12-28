"""risk-checklist-clipboard, Blender Cycles: a worn hardboard clipboard leans on a stack of bound reports; a draught lifts the corner of its checklist.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame:
  frame 1 is at rest; one long draught lifts the lower right corner of the top sheets, holds it with a slow flutter and lets it down on its own
  cushion of air; a weaker one follows. Then all is still again. The camera drifts on a closed ellipse.
  The paper bends round one straight line only, as real paper must: lengths in the sheet never change.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale; every length below is in millimetres. Board frame: x = across the page, y = up the page, z = off the board.
The brass roller of the clip is the only gold thing. No letter, digit or logo: the form's rows are plain upright strokes and dots.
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
def dens(prof, step):
    out = []
    for a, b in zip(prof[:-1], prof[1:]):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step)); out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return out + [prof[-1]]
def knurl(n, u0, u1, depth, pitch):
    def f(U, T, R):
        q = np.clip(np.minimum(U - u0, u1 - U) / 0.6, 0, 1); a, b = T * n / (2 * math.pi), U / pitch
        tri = lambda x: np.abs((x % 1.0) * 2 - 1)
        return R - depth * q * np.maximum(1 - 2.2 * tri(a + b), 1 - 2.2 * tri(a - b)).clip(0, 1)
    return f
def thread(pitch, depth, u0, u1): return lambda U, T, R: R - depth * np.where((U > u0) & (U < u1), np.abs(((U / pitch - T / (2 * math.pi)) % 1.0) * 2 - 1), 0)
def rpoly(pts, n=9, grow=0.0):
    """[(x, y, r)] -> a closed outline with its corners rounded by true arcs."""
    out = []; m = len(pts); sg = 1.0 if sum(pts[i][0] * pts[(i + 1) % m][1] - pts[(i + 1) % m][0] * pts[i][1] for i in range(m)) > 0 else -1.0
    if grow:                                    # move every side outward by grow (inward if negative); convex corners gain radius, hollow ones lose it
        q = []
        for i in range(m):
            a, b, c = (np.array(pts[(i + k) % m][:2], float) for k in (-1, 0, 1)); d0, d1 = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b)
            n0, n1 = sg * np.array((d0[1], -d0[0])), sg * np.array((d1[1], -d1[0])); cr = sg * (d0[0] * d1[1] - d0[1] * d1[0])
            q.append((*(b + (n0 + n1) / (1 + n0 @ n1) * grow), max(0.25, pts[i][2] + (grow if cr > 0 else -grow))))
        pts = q
    for i in range(len(pts)):
        a, b, c = (np.array(pts[(i + k) % len(pts)][:2], float) for k in (-1, 0, 1)); r = pts[i][2]
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b); h = math.acos(float(np.clip(u @ v, -1, 1))) / 2
        t = r / math.tan(h); ct = b + (u + v) / np.linalg.norm(u + v) * r / math.sin(h); p, q = b + u * t - ct, b + v * t - ct
        a0 = math.atan2(p[1], p[0]); d = (math.atan2(q[1], q[0]) - a0 + math.pi) % (2 * math.pi) - math.pi
        out += [tuple(ct + r * np.array((math.cos(a0 + d * k / n), math.sin(a0 + d * k / n)))) for k in range(n + 1)]
    return out
def ext(name, loops, half, bev, mat, parent=None, plane='xz', loc=(0, 0, 0), res=6):
    """Corner lists [(x, y, r)], the first the outline, the rest holes, in the xz (or xy) plane, extruded half each way with a true round of bev."""
    from mathutils.geometry import delaunay_2d_cdt
    V, F, W = [], [], []; put = (lambda x, y, w: (x, -w, y)) if plane == 'xz' else (lambda x, y, w: (x, y, w)); caps = []
    for i, q in enumerate(loops):
        sg = -1 if i == 0 else 1; an = np.linspace(0, math.pi / 2, res + 1); rings = [(bev * (1 - math.sin(a)), half - bev + bev * math.cos(a)) for a in an]
        rings = rings + [(d, -w) for d, w in rings[::-1]]; base = len(V); n = 0
        for d, w in rings: o = rpoly(q, 10, sg * d if d > 1e-9 else 0.0); n = len(o); V += [put(x, y, w) for x, y in o]; W += [max(0.0, 1 - abs(d / bev - .3) / .32)] * n
        idx = base + np.arange(len(rings) * n).reshape(len(rings), n); nx = np.roll(idx, -1, 1)
        F += np.stack([idx[:-1], idx[1:], nx[1:], nx[:-1]], -1).reshape(-1, 4).tolist(); caps.append((rpoly(q, 10, sg * bev), idx[0], idx[-1]))
    P = [p for c in caps for p in c[0]]; top = np.concatenate([c[1] for c in caps]); bot = np.concatenate([c[2] for c in caps]); E, k = [], 0
    for c in caps: m = len(c[0]); E += [(k + t, k + (t + 1) % m) for t in range(m)]; k += m
    ov, _, tf, oi, _, _ = delaunay_2d_cdt([Vector(p) for p in P], E, [], 0, 1e-7)
    def inside(x, y): return sum(((P[a][1] > y) != (P[b][1] > y)) and x < (P[b][0] - P[a][0]) * (y - P[a][1]) / (P[b][1] - P[a][1]) + P[a][0] for a, b in E) % 2 == 1
    for t in tf:
        c = sum((ov[v] for v in t), Vector((0, 0))) / len(t)
        if inside(c.x, c.y): h = [oi[v][0] for v in t]; F += [[int(top[v]) for v in h], [int(bot[v]) for v in h[::-1]]]
    o = mesh(name, V, F, mat, parent, attrs={"edge": W}); o.location = Vector(loc) * MM
    import bmesh
    b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data); b.free()
    w = o.modifiers.new("wn", 'WEIGHTED_NORMAL'); w.mode = 'FACE_AREA'; w.weight = 100; return o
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
def nrm_axis(g, k):
    """|normal . axis| in the object's own frame: it finds the rounded edges."""
    s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.N.new("ShaderNodeTexCoord").outputs["Normal"], s.inputs[0]); return g.math('ABSOLUTE', s.outputs[k])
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
def cast(name, col, rough=0.42):
    """Painted casting: a fine shallow texture under the paint, rubbed at the edges, small knocks."""
    g = G(name); n = g.noise(240, 4, rough=.6); k = g.ramp(g.math('ADD', g.noise(130, 4, rough=.65), g.math('MULTIPLY', g.noise(18, 2), 0.3)), 0.86, 0.885)
    g.set(Base_Color=g.mix(k, g.mix(up_dust(g, 0.35), g.mix(g.math('MULTIPLY', g.ramp(g.noise(30, 4), .4, .7), .4), lin(col), [c * .6 for c in lin(col)[:3]] + [1]), lin("#77756f")), lin("#7c7f82")), Metallic=k,
          Roughness=g.math('ADD', rough - .06, g.math('MULTIPLY', g.ramp(g.noise(50, 4), .35, .7), 0.16)), Normal=g.bump(n, 0.35, 0.00012)); return g.m
def plain(name, col, rough, met=0.0, var=0.08, grain=0.0):
    g = G(name); g.set(Base_Color=lin(col), Metallic=met, Roughness=g.ramp(g.noise(70, 4), .35, .7, rough - var, rough + var))
    if grain: g.set(Normal=g.bump(g.noise(1500, 2), 0.4, grain))
    return g.m
def emit(name, col, s):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission")
    e.inputs[0].default_value = col; e.inputs[1].default_value = s; m.node_tree.links.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
def glass_mat():
    m = bpy.data.materials.new("glass"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"])
    t, gl, f, x = (N.new("ShaderNode" + n) for n in ("BsdfTransparent", "BsdfGlossy", "Fresnel", "MixShader")); gl.inputs["Roughness"].default_value = 0.06; f.inputs[0].default_value = 1.45
    for a, b in ((f.outputs[0], x.inputs[0]), (t.outputs[0], x.inputs[1]), (gl.outputs[0], x.inputs[2]), (x.outputs[0], N["Material Output"].inputs[0])): L.new(a, b)
    return m

E_ = lambda n, d: float(os.environ.get(n, d))                                 # look development overrides

# ── where things are ─────────────────────────────────────────────────────────
TILT = math.radians(E_("TILT", 24)); BW, BH, BT = 229.0, 318.0, 3.4             # the board leans on the stack; its foot stands on the desk
PW, PH, PTOP = 212.0, 279.0, 124.0                                             # the sheet, and where its top edge lies on the board
YR = 40.0; STACK = (YR + BH / 2) * math.tan(TILT)                              # front edge and height of the stack that carries the board
board = empty("board"); board.rotation_euler = (TILT, 0, 0)
board.location = Vector((0, -BH / 2 + BH / 2 * math.cos(TILT) - BT * math.sin(TILT), BH / 2 * math.sin(TILT) + BT * math.cos(TILT))) * MM

# ── the printed form (written again on every run) ────────────────────────────
from PIL import Image, ImageDraw, ImageFilter
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex"); os.makedirs(TEX, exist_ok=True)
ROWS = [58.0 + 15.6 * k for k in range(13)]                                     # the upper rule of every item, mm from the top edge
BOX, BX = 6.2, 15.0; TICKED = 8
def form(name, ticks, seed, ppm=14):
    """Copier print on office stock: hairline table, small square boxes, rows of upright strokes and dots at one pitch and weight; the ticks are pen strokes."""
    w, h = int(PW * ppm), int(PH * ppm); rng = np.random.RandomState(seed)
    def cl(c):
        a = rng.rand(int(h / c) + 4, int(w / c) + 4); return np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255 - .5
    lum = 1 + .05 * cl(45 * ppm) + .03 * cl(6 * ppm) + .02 * cl(.6 * ppm) + rng.normal(0, .006, (h, w))
    pr = Image.new("L", (w, h), 0); d = ImageDraw.Draw(pr); P = lambda x, y: (x * ppm, y * ppm); q = lambda v: max(1, int(round(v * ppm)))
    tint = Image.new("L", (w, h), 0); dt = ImageDraw.Draw(tint)
    def words(x0, x1, y, hh=2.0, pitch=1.12, wd=.36, val=205):
        x = x0
        while x < x1:
            for _ in range(rng.randint(2, 9)):
                if x > x1: break
                d.rectangle([*P(x, y - hh), *P(x + wd, y)], fill=val)
                x += pitch
            if rng.rand() < .14: d.rectangle([*P(x, y - wd), *P(x + wd, y)], fill=val); x += pitch      # a dot on the line
            x += pitch * 1.25
    L_, R_ = 10.0, PW - 10.0; C1, C2 = 26.0, 158.0
    words(L_, 104, 17, 3.6, 1.9, .72, 225); words(L_, 84, 25, 2.0)
    for x0, x1 in ((118, 158), (158, R_)):
        d.rectangle([*P(x0, 10), *P(x1, 26)], outline=150, width=q(.22)); words(x0 + 2.5, x1 - 14, 14.2, 1.4, .95, .3)
    for k, y in enumerate((34, 41)): words(L_, 40, y, 1.8); d.line([P(46, y + .6), P((R_, 132)[k], y + .6)], fill=140, width=q(.2))
    top, bot = ROWS[0] - 8, ROWS[-1]; dt.rectangle([*P(L_, top), *P(R_, ROWS[0])], fill=255); words(C1 + 3, 78, ROWS[0] - 2.7, 2.0); words(C2 + 3, 176, ROWS[0] - 2.7, 2.0); words(182, 197, ROWS[0] - 2.7, 2.0)
    for y in [top] + ROWS: d.line([P(L_, y), P(R_, y)], fill=150, width=q(.2))
    for x in (L_, C1, C2, 180.0, R_): d.line([P(x, top), P(x, bot)], fill=150, width=q(.2))
    for k, y in enumerate(ROWS[:-1]):
        a = y + (15.6 - BOX) / 2; d.rectangle([*P(BX, a), *P(BX + BOX, a + BOX)], outline=235, width=q(.42))
        words(C1 + 3, C1 + 3 + rng.uniform(88, 122), y + 6.4); words(C1 + 3, C1 + 3 + rng.uniform(34, 104), y + 11.6)
    words(L_, 92, bot + 9, 1.8); d.line([P(118, bot + 14), P(R_, bot + 14)], fill=150, width=q(.22)); words(118, 146, bot + 18, 1.5, .95, .3)
    pen = Image.new("L", (w, h), 0); dp = ImageDraw.Draw(pen)
    def stroke(pts, w0, w1, dry=0.0):
        """One pull of a ballpoint: a smooth curve, pressed at the turn, lighter as it leaves the paper."""
        p = np.array(pts, float); t = np.linspace(0, 1, 420); n = len(p) - 1
        c = sum(math.comb(n, i) * ((1 - t) ** (n - i) * t ** i)[:, None] * p[i] for i in range(n + 1)); wd = w0 + (w1 - w0) * t ** 1.6; wd = wd * (1 + .10 * np.sin(t * 9 + pts[0][0]))
        for (x, y), r, tt in zip(c, wd / 2, t): dp.ellipse([*P(x - r, y - r), *P(x + r, y + r)], fill=int(238 - 70 * tt ** 3))
    if ticks:
        tr = np.random.RandomState(11)
        for k in range(TICKED):
            j = lambda a: tr.uniform(-a, a) * 1.5; cx, cy = BX + BOX / 2 + j(.5), ROWS[k] + 7.8 + j(.5); g = 1 + j(.14); lean = j(.7)
            knee = (cx - .5 * g + j(.3), cy + 2.6 * g + j(.3))
            stroke([(cx - 2.7 * g + j(.4), cy - .1 + j(.6)), (cx - 1.7 * g, cy + .8 + j(.4)), knee], .5, .78)
            stroke([knee, (cx + .7 * g + j(.3), cy - 1.2 * g), (cx + 3.4 * g + lean, cy - 4.9 * g + j(.5)), (cx + 5.0 * g + lean, cy - 6.4 * g + j(.9))], .76, .34)
    f = lambda im, r: np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32)[..., None] / 255
    a, b, t = f(pr, .55), f(pen, .7), f(tint, .5); base = np.array([.655, .645, .59]) * lum[..., None]; base = base * (1 - .16 * t)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) / ppm; e = np.minimum(np.minimum(xx, PW - xx), PH - yy); grub = np.clip(1 - e / 9, 0, 1) ** 2 * np.clip(.5 + 2.2 * cl(14 * ppm), 0, 1); base = base * (1 - .05 * grub[..., None] * np.array([.9, 1.0, 1.1]))      # handled edges
    if ticks: fold = np.exp(-((yy - 139.5 - .4 * np.sin(xx / 30)) / .22) ** 2) * np.clip(.55 + 1.5 * cl(5 * ppm), 0, 1); base = base * (1 - .14 * fold[..., None])      # it was once folded in half
    base = base * (1 - .93 * a) + np.array([.07, .07, .08]) * .93 * a; base = base * (1 - .92 * b) + np.array([.05, .085, .20]) * .92 * b
    p = os.path.join(TEX, name + ".png"); Image.fromarray(np.clip(base * 255, 0, 255).astype(np.uint8)).save(p); return p

# ── materials ────────────────────────────────────────────────────────────────
def hardboard():
    """Oil-tempered hardboard: pressed fibre, polished by hands, its edges rubbed pale and a little furry."""
    g = G("hardboard"); f1 = g.noise(900, 3, (1, .35, 1), rough=.7); f2 = g.noise(260, 4, rough=.65); cloud = g.ramp(g.noise(16, 4), .3, .72); hand = g.ramp(g.noise(24, 4), .36, .68)
    w = g.ramp(g.math('ADD', g.math('MULTIPLY', g.attr("edge"), .5), g.math('MULTIPLY', g.noise(90, 5, rough=.65), .8)), .62, .82)
    c = g.mix(cloud, lin("#2e1f16"), lin("#3d2a1d")); c = g.mix(g.math('MULTIPLY', g.ramp(f1, .5, .72), .45), c, lin("#5f452f")); c = g.mix(g.math('MULTIPLY', g.ramp(f2, .58, .72), .45), c, lin("#170f0a"))
    c = g.mix(w, c, lin("#86694b")); c = g.mix(up_dust(g, .10), c, lin("#77736b"))
    g.set(Base_Color=c, Roughness=g.math('ADD', g.math('ADD', .33, g.math('MULTIPLY', hand, .14)), g.math('MULTIPLY', w, .35)), Specular_IOR_Level=.28, Normal=g.bump(f1, .25, .00005)); return g.m
def brass_mat():
    g = G("brass"); ln = g.noise(1.0, 2, (4200, 60, 60)); hand = g.ramp(g.noise(60, 3), .38, .68)
    g.set(Metallic=1.0, Base_Color=g.mix(g.math('MULTIPLY', g.ramp(g.attr("tarn"), 0, 1), .6), lin("#c39c5c"), lin("#5e4521")), Roughness=g.math('ADD', .25, g.math('ADD', g.math('MULTIPLY', hand, .05), g.math('MULTIPLY', g.math('SUBTRACT', ln, .5), .08))), Normal=g.bump(ln, .10, .00002)); return g.m
def paper_mat(name, img, shade=1.0):
    """Office stock: matt, a little light comes through it."""
    g = G(name); t = g.N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(img); t.extension = 'EXTEND'; g.L.new(g.N.new("ShaderNodeTexCoord").outputs["UV"], t.inputs[0])
    c = g.mix(1 - shade, t.outputs[0], [0, 0, 0, 1]); nb = g.bump(g.noise(1300, 3), .16, .00004, g.bump(g.noise(26, 2), .22, .0006)); g.set(Base_Color=c, Roughness=.74, Specular_IOR_Level=.16, Normal=nb)
    tr = g.N.new("ShaderNodeBsdfTranslucent"); g.L.new(c, tr.inputs[0]); ms = g.N.new("ShaderNodeMixShader"); ms.inputs[0].default_value = .16
    g.L.new(g.b.outputs[0], ms.inputs[1]); g.L.new(tr.outputs[0], ms.inputs[2]); g.L.new(ms.outputs[0], g.N["Material Output"].inputs[0]); return g.m
def soft(name, col, rough=.6, var=.4, met=0.0, scale=14):
    g = G(name); g.set(Base_Color=g.mix(g.ramp(g.noise(scale, 4), .35, .7), lin(col), [c * (1 - var) for c in lin(col)[:3]] + [1]), Roughness=rough, Metallic=met); return g.m
def lino():
    """Desk linoleum: dull green-black, faint marbling, wiped but not new."""
    g = G("lino"); m_ = g.ramp(g.noise(1.0, 5, (16, 60, 16), rough=.6), .36, .68); wipe = g.ramp(g.noise(1.0, 4, (5, 14, 5)), .34, .68)
    c = g.mix(m_, lin("#1b2523"), lin("#26322e")); c = g.mix(g.math('MULTIPLY', g.ramp(g.noise(420, 3), .62, .74), .25), c, lin("#4b524c")); c = g.mix(up_dust(g, .12, 24), c, lin("#5d5f58"))
    g.set(Base_Color=c, Roughness=g.math('ADD', .40, g.math("MULTIPLY", wipe, .09)), Specular_IOR_Level=.4, Normal=g.bump(g.noise(300, 3), .15, .00005)); return g.m
def cloth(name, col):
    """Book cloth and card covers: a fine weave, rubbed at the corners."""
    g = G(name); n = g.noise(1100, 2); g.set(Base_Color=g.mix(g.ramp(g.noise(22, 4), .35, .7), lin(col), [c * .68 for c in lin(col)[:3]] + [1]), Roughness=.62, Specular_IOR_Level=.3, Normal=g.bump(n, .3, .00006)); return g.m
def leaves_mat():
    g = G("leaves"); n = g.noise(1.0, 3, (6, 6, 1500), rough=.7); g.set(Base_Color=g.mix(g.ramp(n, .3, .7), lin("#8b8371"), lin("#5f5848")), Roughness=.85, Specular_IOR_Level=.1, Normal=g.bump(n, .35, .00015)); return g.m
HARD = hardboard(); BRASS = brass_mat()
PRESSED = steel("pressed", "#8d9297", .31, (.03, 1, 1), stain=.14, amt=.07); DARKST = steel("darksteel", "#54585c", .36, (1, 1, 1), stain=.3); TURNED = steel("turned", "#a2a7ac", .24, (1, .03, .03), stain=.15); SPRING = steel("spring", "#767b80", .28, stain=.2)

# ── the clipboard ────────────────────────────────────────────────────────────
a, b = BW / 2, BH / 2
o = ext("hardboard", [[(-a, -b, 11), (a, -b, 11), (a, b, 11), (-a, b, 11)]], BT / 2, .9, HARD, board, plane='xy', loc=(0, 0, -BT / 2))
def side(name, loops, x, half, bev, mat, parent=board):
    """Drawn in (y, z), thick along x."""
    o = ext(name, loops, half, bev, mat, parent); o.rotation_euler = (0, 0, math.pi / 2); o.location = Vector((x, 0, 0)) * MM; return o
RY, RZ, RR_ = 114.0, 6.1, 5.2                                                  # the brass roller that bears on the paper
HY, HZ = 134.0, 11.0                                                           # the hinge rod
LW = 51.0                                                                      # half width of the lever
ext("base", [[(-74, 125.5, 5), (74, 125.5, 5), (74, 153, 7), (-74, 153, 7)]], .75, .5, PRESSED, board, plane='xy', loc=(0, 0, .75))
for s in (-1, 1):
    side("base_ear", [[(126, .4, .5), (143, .4, .5), (139.5, 15.5, 4.4), (128.5, 15.5, 4.4)]], s * 46.5, .75, .45, PRESSED)
    side("jaw_ear", [[(107.6, 5.5, 4.5), (112, .9, 3), (120, 1.6, 3), (128, 5.2, 4), (141, 7.0, 3.5), (141, 17.3, 3), (128, 18.4, 3), (112, 14.6, 4)]], s * (LW - .8), .8, .5, PRESSED)
    lathe("rivet", fil([(1.4, 0), (1.4, 5.6), (2.0, 5.6), (3.4, 4.4), (4.3, 2.4), (4.5, 0)], .9, 6), DARKST, board, seg=48, loc=(s * 63, 139, 0)); lathe("washer", fil([(1.4, 0), (1.4, 7.4), (2.2, 7.4), (2.2, 0)], .3), PRESSED, board, seg=48, loc=(s * 63, 139, 0))
    lathe("rod_head", fil([(-1.6, 0), (-1.6, 3.8), (1.0, 3.8), (1.8, 2.2), (1.8, 0)], .7), DARKST, board, axis='x', seg=40, loc=(s * (LW + 1.5), HY, HZ)); lathe("pin_head", fil([(-1.2, 0), (-1.2, 2.9), (.8, 2.9), (1.3, 1.6), (1.3, 0)], .5), DARKST, board, axis='x', seg=40, loc=(s * (LW + 1.2), RY, RZ))
lathe("rod", [(-LW, 0), (-LW, 2.4), (LW, 2.4), (LW, 0)], TURNED, board, axis='x', seg=32, loc=(0, HY, HZ))
pr_ = fil([(-48.6, 0), (-48.6, 2.6), (-47.4, 2.6), (-47.4, RR_), (-41.5, RR_), (-41.5, RR_ - .8), (-39.8, RR_ - .8), (-39.8, RR_), (39.8, RR_), (39.8, RR_ - .8), (41.5, RR_ - .8), (41.5, RR_), (47.4, RR_), (47.4, 2.6), (48.6, 2.6), (48.6, 0)], .7, 6)
ro = lathe("roller", pr_, BRASS, board, axis='x', seg=96, loc=(0, RY, RZ)); ro.data.attributes.new("tarn", 'FLOAT', 'POINT').data.foreach_set("value", np.repeat([min(1.0, max(0.0, (abs(q[0]) - 38) / 8)) for q in pr_], 96).astype(np.float32))
def plate():
    """The lever: one pressed plate, bent over the rod, a slot for the spring, its thumb end rolled."""
    c = [(110.8, 14.3), (116, 16.3), (124, 18.3), (132, 19.2), (139, 19.6), (145, 21.6), (150.5, 26), (155, 32.5), (158.2, 38)]; p = [Vector((0, *q)) for q in c]; p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; line = []
    for i in range(1, len(p) - 2):
        for k in range(12): t = k / 12; a_, b_, d_, e_ = p[i - 1:i + 3]; line.append(.5 * ((2 * b_) + (d_ - a_) * t + (2 * a_ - 5 * b_ + 4 * d_ - e_) * t * t + (3 * b_ - a_ - 3 * d_ + e_) * t ** 3))
    e = p[-2]; ang = math.atan2(38 - 32.5, 158.2 - 155); r = 2.3; cx, cz = e.y + r * math.sin(ang), e.z - r * math.cos(ang)      # the roll turns back and down
    line += [Vector((0, cx + r * math.sin(-ang + t) * 1, cz + r * math.cos(-ang + t))) for t in np.linspace(0, math.pi * 1.35, 22)]
    Y, Z = np.array([q.y for q in line]), np.array([q.z for q in line]); sl = np.r_[0, np.cumsum(np.hypot(np.diff(Y), np.diff(Z)))]; n = 150; u = np.linspace(0, sl[-1], n); Y, Z = np.interp(u, sl, Y), np.interp(u, sl, Z); tot = sl[-1]
    hw = LW - 15 * np.clip((u - 27) / 22, 0, 1) ** 2 * (3 - 2 * np.clip((u - 27) / 22, 0, 1)); X = np.linspace(-1, 1, 141); GX_ = X[None] * hw[:, None]; V = np.stack([GX_, np.repeat(Y[:, None], 141, 1), np.repeat(Z[:, None], 141, 1)], -1)
    i = np.arange(n * 141).reshape(n, 141); F = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1); cy_ = (Y[:-1] + Y[1:]) / 2; cx_ = (GX_[:-1, :-1] + GX_[1:, 1:]) / 2
    q = np.hypot(np.clip(np.abs(cx_) - 15, 0, None), np.clip(np.abs(cy_[:, None] - 131.5) - 5.5, 0, None)); F = F[q > 3.5]
    o = mesh("lever", V.reshape(-1, 3), F.reshape(-1, 4), PRESSED, board); m = o.modifiers.new("t", 'SOLIDIFY'); m.thickness = 1.5 * MM; m.offset = 0; m.use_even_offset = True
    bv = o.modifiers.new("b", 'BEVEL'); bv.width = .45 * MM; bv.segments = 3; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(50); return o
plate()
nt = 7; an = np.linspace(0, 2 * math.pi * nt, nt * 14); coil = [(-15.5 + 31 * k / (len(an) - 1), HY + 5.4 * math.cos(t), HZ + .6 + 5.4 * math.sin(t)) for k, t in enumerate(an)]
tube("spring", [(-15.5, HY + 13, 2.4), (-15.5, HY + 8, 4.0)] + coil + [(15.5, HY + 8, 13.5), (15.5, HY + 13, 19.2)], 1.5, SPRING, board, n=10, sub=2)

# ── the sheets: the draught bends them round one straight line, lengths in the paper do not change ──────────
NX, NY = 90, 118; GX, GY = np.meshgrid(np.linspace(-PW / 2, PW / 2, NX + 1), np.linspace(-PH, 0, NY + 1)); SU = np.stack([GX / PW + .5, 1 + GY / PH], -1)
BETA, DB = math.radians(40), 126.0; NV = np.array([math.sin(BETA), -math.cos(BETA)]); SS = (GX - PW / 2) * NV[0] + (GY + PH) * NV[1] + DB      # how far beyond the bending line
ii = np.arange(GX.size).reshape(GX.shape); SF = np.stack([ii[:-1, :-1], ii[:-1, 1:], ii[1:, 1:], ii[1:, :-1]], -1).reshape(-1, 4)
WAVE = .35 * (1 + np.sin(GX / 37 + .6) * np.sin(GY / 52 + .8)) * np.clip(-GY / 60, 0, 1) + 1.4 * np.clip((-GY - 200) / 79, 0, 1) ** 2 * np.clip(.4 - GX / PW, 0, 1)
def bend(A0, fl, ph):
    """A0: how far the tip turns up (radians); fl, ph: a slow flutter that runs out to the edge."""
    s = np.linspace(0, DB, 400); q = s / DB; th = A0 * (1 - (1 - q) ** 2.3) * np.clip(q / .16, 0, 1) ** 1.2 + fl * q ** 1.3 * np.sin(3.3 * q - ph); ds = s[1]
    X = np.r_[0, np.cumsum((np.cos(th[1:]) + np.cos(th[:-1])) / 2)] * ds; Z = np.r_[0, np.cumsum((np.sin(th[1:]) + np.sin(th[:-1])) / 2)] * ds
    k = np.clip(SS, 0, None); dx = np.interp(k, s, X) - k; return np.stack([GX + dx * NV[0], GY + dx * NV[1], np.interp(k, s, Z)], -1)
bell = lambda f, a_, b_, c_, d_: (lambda u, v: (u ** 3 * (6 * u * u - 15 * u + 10)) * (1 - v ** 3 * (6 * v * v - 15 * v + 10)))(min(1, max(0, (f - a_) / (b_ - a_))), min(1, max(0, (f - c_) / (d_ - c_))))
REST = .085
def gust(f):
    """(lift, flutter) of the draught; both are exactly at rest at the two ends of the loop."""
    f = (f - 1) % NF + 1; g1, g2 = bell(f, 24, 66, 104, 156), bell(f, 176, 208, 222, 268); return REST + .62 * g1 + .34 * g2, .10 * g1 + .07 * g2
def state(f, k):
    """k = 0 the top sheet; the ones below follow later and lift less, so none ever passes through another."""
    A_, fl = gust(f - 2.0 * k); m = (1.0, .46, .16)[k]; ph = 2 * math.pi * ((f - 1) * 15 / NF); return A_ * m, fl * m * .8, ph - .5 * k
PF, PB = paper_mat("paper", form("form", True, 7)), paper_mat("paper_b", form("form_b", False, 8), .96)
sheets = []
for k in range(6):
    e = empty("sh%d" % k, ((0, .5, -.8, .9, -.4, .3)[k], PTOP + (0, -.7, .3, -1.1, .2, -.6)[k], .16 * (6 - k)), math.radians((0, .10, -.16, .22, -.12, .1)[k]), board)
    base = bend(*(state(1, k) if k < 3 else (0, 0, 0))); base[..., 2] += WAVE
    o = mesh("sheet%d" % k, base, SF, PF if k == 0 else PB, e, uv=SU)
    if k < 3:                                                                  # one key every second frame, run through in order
        o.shape_key_add(name="Basis")
        for f in range(-3, NF + 6, 2):
            v = bend(*state(f, k)); v[..., 2] += WAVE; kb = o.shape_key_add(name="f%d" % f); kb.interpolation = 'KEY_LINEAR'; kb.data.foreach_set("co", (v.reshape(-1, 3) * MM).astype(np.float32).ravel())
        sheets.append(o)

# ── the reports it leans on ──────────────────────────────────────────────────
LEAF = leaves_mat(); TABC = [soft("tab%d" % k, c, .6, .2) for k, c in enumerate(("#3f6a66", "#8a4a34", "#75736a", "#2f4a5a"))]
def report(name, x, y, z, w, d_, h, yaw, col, tabs=(), parent=None):
    """A bound report: card covers, a cloth spine on the right, a trimmed block of leaves, index tabs that stand out on the left. x, y: middle of the front edge."""
    e = empty(name, (x, y, z), yaw, parent); C = cloth(name + "_c", col); r = random.Random(name)
    ext("cov_b", [[(-w / 2, 0, 3), (w / 2, 0, 3), (w / 2, d_, 3), (-w / 2, d_, 3)]], .8, .4, C, e, plane='xy', loc=(0, 0, .8)); ext("cov_t", [[(-w / 2, 0, 3), (w / 2, 0, 3), (w / 2, d_, 3), (-w / 2, d_, 3)]], .8, .4, C, e, plane='xy', loc=(0, 0, h - .8))
    n = 9; boxes("leaves", [(-w / 2 + 3 + r.uniform(0, 1.4), w / 2 - 3, 3 + r.uniform(0, 1.4), d_ - 3, 1.6 + (h - 3.2) * k / n, 1.6 + (h - 3.2) * (k + 1) / n) for k in range(n)], LEAF, e)
    boxes("spine", [(w / 2 - 3, w / 2 + .6, -.3, d_ + .3, 0, h)], C, e, bevel=.6)
    for k, (yy, c) in enumerate(tabs): ext("tab", [[(-w / 2 - 8, yy, 3), (-w / 2 + 6, yy - 2, 1), (-w / 2 + 6, yy + 30, 1), (-w / 2 - 8, yy + 28, 3)]], .22, .1, TABC[c], e, plane='xy', loc=(0, 0, 3 + (h - 6) * (k + .5) / len(tabs)))
    return e
report("far", 330, 190, 0, 306, 214, 27, math.radians(21), "#37352a", ((30, 0), (74, 2), (118, 3))); report("far2", 322, 196, 27, 300, 210, 19, math.radians(29), "#26383a", ((26, 1), (80, 2)))
fr = bpy.data.objects["far2"]; STR = soft("strap", "#141617", .6, .2); boxes("strap", [(96, 107, -1.2, 211.2, 18.9, 20.2), (96, 107, -1.4, -.2, -.2, 20.2)], STR, fr, bevel=.4)
boxes("plate_l", [(-70, 40, 52, 112, 18.95, 19.25)], soft("plate_l", "#77705f", .7, .15), fr); boxes("plate_m", [(-60 + 3.1 * k, -58.9 + 3.1 * k, y_, y_ + h_, 19.25, 19.3) for y_, h_, n_ in ((94, 7, 26), (80, 5, 30), (68, 5, 19)) for k in range(n_) if k % 7 != 5], soft("plate_m", "#1c1b19", .8, .1), fr)
hs = [.30, .19, .28, .23]; z = 0.0; REP = [(-6, .0, "#23343a", ((14, 0), (52, 1), (90, 2), (128, 0))), (5, .05, "#54382a", ((30, 3), (74, 2))), (-3, -.035, "#3b3d3c", ((22, 1), (60, 0), (98, 2))), (0, 0, "#2b3f38", ((18, 2), (56, 1), (94, 3)))]
for k, (x, yaw, col, tabs) in enumerate(REP): h = STACK * hs[k]; report("rep%d" % k, x, YR + (0 if k == 3 else (6, 3, 5)[k]), z, 306, 214, h, yaw, col, tabs); z += h

# ── the desk ─────────────────────────────────────────────────────────────────
boxes("desk", [(-1500, 1500, -900, E_("DESKY", 640), -34, 0)], lino(), bevel=3); boxes("desk_edge", [(-1500, 1500, E_("DESKY", 640), E_("DESKY", 640) + 14, -36, 1.5)], soft("edge", "#3a2416", .4, .3), bevel=2)
def pencil(x, y, yaw, z=0):
    """A steel clutch pencil: knurled grip, clip, push cap."""
    e = empty("pencil", (x, y, z + 4.6), yaw); g_ = plain("pencil_b", "#14181b", .34)
    lathe("pc_b", fil([(-30, 0), (-30, 4.3), (62, 4.3), (62, 0)], .4), g_, e, axis='x', seg=48); lathe("pc_g", dens(fil([(-58, 0), (-58, 3.2), (-54, 4.5), (-30, 4.5), (-30, 0)], .4), .25), TURNED, e, axis='x', seg=180, mod=knurl(36, -53, -31, .22, 1.1))
    lathe("pc_t", fil([(-76, 0), (-76, .55), (-70, .9), (-70, 1.3), (-58, 3.4), (-58, 0)], .2), TURNED, e, axis='x', seg=48); lathe("pc_c", fil([(62, 0), (62, 3.4), (72, 3.4), (73, 2.6), (73, 0)], .5), TURNED, e, axis='x', seg=48); boxes("pc_k", [(26, 60, -1.6, 1.6, 4.6, 5.5), (57, 60, -1.6, 1.6, 3.5, 5.4)], TURNED, e, bevel=.35); return e
pencil(E_("PX", -136), E_("PY", 122), math.radians(E_("PYAW", 96)), STACK)
lp = empty("lamp", (E_("LX", -210), E_("LY", 420), 0)); IRON = plain("iron", "#1b2422", .34); lathe("l_base", fil([(0, 0), (0, 88), (9, 88), (17, 78), (24, 26), (30, 13), (44, 11), (44, 0)], 4, 8), IRON, lp, seg=96); lathe("l_stem", [(40, 0), (40, 7), (560, 7), (560, 0)], TURNED, lp, seg=40); lathe("l_nut", fil([(44, 0), (44, 13), (62, 13), (62, 0)], 1.2), DARKST, lp, seg=6)

# ── the archive behind ───────────────────────────────────────────────────────
room = empty("room", (0, 0, -740), math.radians(E_("RYAW", -30))); WY = E_("WALL", 1750); hr = random.Random(5)
boxes("floor", [(-4000, 4000, -400, 4200, -20, 0)], soft("floor", "#1c1e1d", .45, .3), room); boxes("wall", [(-4000, 4000, WY + 520, WY + 560, 0, 2600)], soft("wall", "#2a3230", .8, .2), room)
UP = plain("upright", "#39423f", .42); BAYS = [(-2350 + 1010 * k) for k in range(5)]; LV = [90, 430, 770, 1110]
boxes("racks", [(x, x + 42, WY + dy, WY + dy + 42, 0, 2100) for x in BAYS for dy in (0, 420)] + [(x + 42, x + 1010, WY + 4, WY + 456, z_ - 34, z_) for x in BAYS[:-1] for z_ in LV], UP, room, bevel=3)
COLS = ["#6c5a44", "#4d5a55", "#5b4a38", "#39484c", "#73695a"]; BK = {k: [] for k in range(5)}; LB, HOLE = [], []
for x in BAYS[:-1]:
    for z_ in LV:
        q = x + 56
        while q < x + 1010 - 110:
            w = hr.choice((104, 104, 132, 84)); hh = hr.uniform(248, 266); dy = hr.uniform(0, 34); k = hr.choice((0, 0, 1, 1, 2, 3, 4))
            if hr.random() < .09: q += w; continue
            BK[k].append((q, q + w - 5, WY + 12 + dy, WY + 380, z_, z_ + hh)); LB.append((q + w * .2, q + w * .75, WY + 10.5 + dy, WY + 14 + dy, z_ + hh * .52, z_ + hh * .78)); HOLE.append((q + w * .36, q + w * .6, WY + 11 + dy, WY + 14 + dy, z_ + hh * .16, z_ + hh * .16 + 24)); q += w
for k, it in BK.items(): boxes("arch%d" % k, it, soft("arch%d" % k, COLS[k], .7, .3), room, bevel=3)
boxes("labels", LB, soft("labels", "#8f8a7c", .7, .2), room); boxes("holes", HOLE, soft("holes", "#0d0f0f", .8, .2), room)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, parent=None, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx * MM; l.size_y = sy * MM; l.specular_factor = spec
    o = bpy.data.objects.new(name, l); link(o, parent); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
def spot(name, col, energy, size, blend, rad, loc, target):
    l = bpy.data.lights.new(name, 'SPOT'); l.color = col; l.energy = energy; l.spot_size = math.radians(size); l.spot_blend = blend; l.shadow_soft_size = rad * MM; o = link(bpy.data.objects.new(name, l)); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
spot("key", (1.0, .80, .575), E_("KEY", 19.0), E_("KSIZE", 56), 1.0, 24, (E_("KX", -270), E_("KY", 190), E_("KZ", 360)), (-60, -30, 50))      # the desk lamp: from behind on the left
area("fill", (.66, .84, 1.0), E_("FILL", 1.3), 520, 420, (E_("FX", 520), -420, 520), (0, 0, 60), spec=.5)
area("rim", (.64, .87, 1.0), E_("RIM", 1.25), 300, 500, (E_("RX", 560), 520, 420), (20, 60, 80), spec=.18)
area("low", (.72, .86, 1.0), E_("LOW", 1.2), 420, 260, (-620, -330, 260), (-120, 60, 40), spec=.6)
area("arch_w", (1.0, .76, .50), E_("AW", 30), 240, 240, (E_("AWX", -700), WY - 700, 1300), (E_("AWX", -700) + 100, WY, 500), room, spec=.3)
area("arch_c", (.60, .80, 1.0), E_("AC", 22), 900, 700, (900, WY - 900, 1700), (500, WY, 500), room, spec=.2)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.012, .015, .018, 1.0)

# ── motion ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.lens = E_("LENS", 85); cam.sensor_width = 36; cam.clip_start = .02
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = E_("FSTOP", 9); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = link(bpy.data.objects.new("cam", cam)); sc.camera = co; bpy.context.view_layer.update(); BM = board.matrix_world.copy()
on = lambda x, y, z=0: (BM @ (Vector((x, y, z)) * MM)) / MM
AIM = on(E_("AX", 14), E_("AY", 16)); FOC = on(-PW / 2 + BX + BOX, PTOP - ROWS[TICKED] - 4 + E_("FO", 14)); AZ0, EL0, DIST = math.radians(E_("AZI", 34)), math.radians(E_("ELE", 10.5)), E_("DIST", 985)
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; a = AZ0 + math.radians(1.6) * math.sin(p); e = EL0 + math.radians(.5) * math.cos(p); d = DIST - 14 * math.cos(p)
    loc = AIM + Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d; ax = (AIM - loc).normalized()
    return loc * MM, ax.to_track_quat('-Z', 'Y').to_euler(), (FOC - loc).dot(ax) * MM
prev = None
for o in sheets: o.data.shape_keys.use_relative = False
KB = [o.data.shape_keys.key_blocks for o in sheets]
for f in range(-3, NF + 5):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    for p_, q_ in ((co, "location"), (co, "rotation_euler"), (cam.dof, "focus_distance")): p_.keyframe_insert(q_, frame=f)
    for o, kb in zip(sheets, KB):
        i, r = divmod(f + 3, 2); t = kb[1 + i].frame + (kb[2 + i].frame - kb[1 + i].frame) * r / 2; o.data.shape_keys.eval_time = t; o.data.shape_keys.keyframe_insert("eval_time", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False         # must stay off: kept data lit the moving gauge wrongly in every frame but the first of a run
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.015; cy.adaptive_min_samples = min(A.samples, 24)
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
