"""approval-stamp-press, Blender Cycles: an old cast-iron lever seal press embosses a plain round seal into a certificate.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame:
  frame 1 rests on the pressed seal; the feed wheels then carry that sheet out to the left while the next, plain sheet comes in;
  the lever swings down, the ram presses once and rises; the sheet moves on by 58 mm and the new seal stands where the old one stood.
  Two sheets one pitch apart do the whole loop, so nothing ever has to pop back to plain. The camera drifts on a closed ellipse.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale; every length below is in millimetres. Press frame: x = the way the paper runs, y = away into the throat, z = off the bed;
the bed leans 15 degrees toward the clerk. The seal is real relief in the sheet (0.13 mm grid): a star, rays, beads, two rings. The brass die ring is the only gold thing.
No letter, digit, arms or logo anywhere: the certificate's rows are plain upright strokes.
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
TILT = math.radians(15); COUNTER = -62.0
XD = 36.0                                                                    # the dies
SW, SY0, SY1, SEAL = 250.0, -118.0, 45.0, 62.0                               # the sheet: width along the feed, front and back edge, the seal's distance from its leading edge
PITCH, ADV = 310.0, 58.0                                                     # one sheet and its gap; from under the die to where the seal is shown
STROKE = 12.5; UP = 1.1 + STROKE                                             # the die's face above the bed: 1.1 pressed, UP at rest
PY, PZ = 35.0, 94.0                                                         # the lever's pivot
press = empty("press"); press.rotation_euler = (TILT, 0, 0)

# ── the certificate (written again on every run) ─────────────────────────────
from PIL import Image, ImageDraw, ImageFilter
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex"); os.makedirs(TEX, exist_ok=True)
def certificate(ppm=14):
    """Cream rag paper; a border of fine even waves between two rules; rows of plain upright strokes at one pitch."""
    w, h = int(SW * ppm), int((SY1 - SY0) * ppm); rng = np.random.RandomState(7)
    def cl(c):
        a = rng.rand(int(h / c) + 4, int(w / c) + 4); return np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255 - .5
    lum = 1 + .05 * cl(38 * ppm) + .035 * cl(3 * ppm) + .02 * cl(.5 * ppm) + rng.normal(0, .008, (h, w))
    ink = Image.new("L", (w, h), 0); d = ImageDraw.Draw(ink); green = Image.new("L", (w, h), 0); dg = ImageDraw.Draw(green)
    P = lambda x, y: (x * ppm, y * ppm)                                        # mm from the leading edge, mm from the back edge
    Hm = SY1 - SY0; m0, m1 = 6.0, 14.0; t = lambda q: max(1, int(round(q * ppm)))
    for m, q in ((m0, .45), (m1, .28), (m1 + 1.3, .28)): dg.rectangle([*P(m, m), *P(SW - m, Hm - m)], outline=230, width=t(q))
    mid, amp = (m0 + m1) / 2, 2.9; per = 9.0
    for k in range(6):                                                       # six strands, evenly spaced in phase
        ph = 2 * math.pi * k / 6
        for a0, a1, horiz, c in ((m1, SW - m1, True, mid), (m1, SW - m1, True, Hm - mid), (m1, Hm - m1, False, mid), (m1, Hm - m1, False, SW - mid)):
            n = max(2, round((a1 - a0) / per)); s = np.linspace(a0, a1, 1500); y = c + amp * np.sin(2 * math.pi * n * (s - a0) / (a1 - a0) + ph)
            dg.line([P(*(q if horiz else q[::-1])) for q in zip(s, y)], fill=190, width=t(.2), joint="curve")
    for cx in (mid, SW - mid):                                               # corners: a plain square of rules
        for cy in (mid, Hm - mid):
            for r in (3.4, 2.2, 1.0): dg.rectangle([*P(cx - r, cy - r), *P(cx + r, cy + r)], outline=200, width=t(.25))
    def row(x0, x1, y, hh, pitch, wd, val=225):
        x = x0
        while x < x1:
            n = rng.randint(3, 10)
            for _ in range(n):
                if x > x1: break
                d.rectangle([*P(x, y - hh), *P(x + wd, y)], fill=val); x += pitch
            x += pitch * 1.3
    row(104, 206, 30, 4.6, 1.9, .75)                                          # a heading and its rows, right of the seal
    for i, y in enumerate((42, 49, 56, 63)): row(104, (226, 220, 226, 188)[i], y, 2.5, 1.15, .45)
    for i, y in enumerate(range(84, 142, 8)): row(26, (224, 218, 226, 210, 224, 220, 170, 224)[i], y, 2.7, 1.2, .48)
    a = np.asarray(ink.filter(ImageFilter.GaussianBlur(.5)), np.float32)[..., None] / 255; b = np.asarray(green.filter(ImageFilter.GaussianBlur(.5)), np.float32)[..., None] / 255
    base = np.array([0.72, 0.665, 0.560]) * lum[..., None]; base = base * (1 - .82 * b) + np.array([.20, .27, .25]) * .82 * b; base = base * (1 - .86 * a) + np.array([.13, .11, .10]) * .86 * a
    p = os.path.join(TEX, "certificate.png"); Image.fromarray(np.clip(base * 255, 0, 255).astype(np.uint8)).save(p); return p

# ── materials ────────────────────────────────────────────────────────────────
def enamel(name, col, rough=.19, under="#9a9c9d", gain=1.0, chips=1.0):
    """Old stove enamel on cast iron: a soft shallow orange peel, rubbed through to the metal on the rounded edges, a few knocks."""
    g = G(name); n = g.noise(210, 3); w = g.math('ADD', g.math('MULTIPLY', g.attr("edge"), .46 * gain), g.math('MULTIPLY', g.noise(75, 5, rough=.62), .80)); k = g.ramp(w, .74, .78); halo = g.ramp(w, .69, .76)
    chip = g.ramp(g.math('ADD', g.noise(120, 3, rough=.6), g.math('MULTIPLY', g.noise(16, 2), .3)), .895, .91); k = g.math('MAXIMUM', k, g.math('MULTIPLY', g.math('MULTIPLY', chip, chips), g.ramp(g.attr("edge"), .3, .0))); hand = g.ramp(g.noise(34, 4), .35, .7)
    c = g.mix(g.math('MULTIPLY', halo, .6), lin(col), lin("#2a211b")); c = g.mix(up_dust(g, .16), c, lin("#6a675f")); metal = g.mix(g.ramp(g.noise(300, 4), .4, .7), lin(under), lin("#4c443c"))
    g.set(Base_Color=g.mix(k, c, metal), Metallic=k, Roughness=g.math('ADD', g.math('ADD', rough, g.math('MULTIPLY', hand, .13)), g.math('MULTIPLY', k, .20)), Normal=g.bump(k, .5, -.00012, g.bump(n, .22, .00014))); return g.m
def brass_mat():
    """One even tone, slightly tarnished; darker only where it meets the steel."""
    g = G("brass"); ln = g.noise(1.0, 2, (60, 60, 4200)); hand = g.ramp(g.noise(60, 3), .38, .68)
    g.set(Metallic=1.0, Base_Color=g.mix(g.math('MULTIPLY', g.math('SUBTRACT', 1.0, g.attr("edge")), .22), lin("#b89a64"), lin("#6b4f26")), Roughness=g.math('ADD', .25, g.math('ADD', g.math('MULTIPLY', hand, .05), g.math('MULTIPLY', g.math('SUBTRACT', ln, .5), .10))), Normal=g.bump(ln, .12, .00002)); return g.m
def paper_mat():
    g = G("paper"); uv = g.N.new("ShaderNodeTexCoord").outputs["UV"]; t = g.N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(certificate()); t.extension = 'EXTEND'; g.L.new(uv, t.inputs[0])
    g.set(Base_Color=t.outputs[0], Roughness=.72, Specular_IOR_Level=.16, Normal=g.bump(g.noise(1300, 3), .16, .00004)); return g.m
def wood(name, a, b, rough=.42, scale=(3, 60, 60), bmp=.00006):
    """Old varnished timber: long grain, darker pores, dull where it was leaned on."""
    g = G(name); w = g.noise(2.2, 2, (2, 9, 9)); s = g.noise(1.0, 5, scale, rough=.62); p = g.ramp(g.noise(1.0, 3, (scale[0] * 5, scale[1] * 14, scale[2] * 14)), .58, .72); q = g.math('ADD', g.math('MULTIPLY', w, .4), g.math('MULTIPLY', s, .6))
    c = g.mix(g.ramp(q, .34, .66), lin(a), lin(b)); c = g.mix(g.math('MULTIPLY', p, .55), c, [x * .35 for x in lin(a)[:3]] + [1]); c = g.mix(up_dust(g, .10, 30), c, lin("#5d5a54"))
    g.set(Base_Color=c, Roughness=g.ramp(g.noise(11, 5), .3, .7, rough - .08, rough + .14), Specular_IOR_Level=.35, Normal=g.bump(p, .4, -bmp)); return g.m
def soft(name, col, rough=.6, var=.4, met=0.0):
    g = G(name); g.set(Base_Color=g.mix(g.ramp(g.noise(14, 4), .35, .7), lin(col), [c * (1 - var) for c in lin(col)[:3]] + [1]), Roughness=rough, Metallic=met); return g.m
BLACKE = enamel("enamel", "#0a0b0c"); EARM = enamel("enamel_ear", "#0a0b0c", chips=0.0); BRASS = brass_mat(); PAPER = paper_mat()
PLANED = steel("planed", "#82878b", .36, (.02, 1, 1), stain=.35); BEDM = steel("bedsteel", "#54585b", .47, (.02, 1, 1), stain=.12); TURNED = steel("turned", "#a4a9ae", .25, (.03, .03, 1), stain=.15); DARKST = steel("darksteel", "#4b4e52", .36, (1, 1, 1), stain=.3); SPRING = steel("spring", "#7c8085", .3, stain=.2)
EBON = plain("ebony", "#0d0b0a", .3, var=.05)

# ── the press ────────────────────────────────────────────────────────────────
def side(name, loops, x, half, bev, mat, parent=press, loc=(0, 0, 0)):
    """Drawn in (y, z), thick along x."""
    o = ext(name, loops, half, bev, mat, parent); o.rotation_euler = (0, 0, math.pi / 2); o.location = Vector((x + loc[0], loc[1], loc[2])) * MM; return o
boxes("bed", [(-230, 144, -112, 124, -10.3, -.3)], BEDM, press, bevel=1.2)
boxes("bed_body", [(-222, 137, -104, 117, -30, -10.3)], BLACKE, press, bevel=3)
ct, st = math.cos(TILT), math.sin(TILT); inv = lambda y, z: (y * ct + z * st, -y * st + z * ct)      # world (y, z) -> press (y, z)
side("wedge", [[(*inv(-96, COUNTER), 3), (*inv(112, COUNTER), 3), (112, -26, 3), (-96, -26, 3)]], -42, 175, 2.5, BLACKE)
FR = [(106, 0, 5), (106, 54, 42), (62, 79, 22), (18, 66, 12), (-16, 58, 5), (-16, 32, 5), (30, 31, 10), (55, 25, 10), (55, 0, 5)]
FI = [(94, 14, 7), (94, 49, 30), (60, 67, 14), (36, 58, 6), (36, 44, 6), (68, 37, 13), (68, 14, 7)]
side("frame_web", [FR], XD, 9.5, 2.0, BLACKE); side("frame_rim", [FR, FI], XD, 16.5, 3.2, BLACKE)
boxes("foot", [(XD - 36, XD + 36, 50, 124, -.2, 9)], BLACKE, press, bevel=3.2)
hexa = [(9 * math.cos(math.pi / 3 * k + .3), 9 * math.sin(math.pi / 3 * k + .3), .5) for k in range(6)]
for x in (-26, 26):
    for y in (66, 110):
        lathe("washer", fil([(9, 0), (9, 11), (10.6, 11), (10.6, 0)], .5), DARKST, press, seg=48, loc=(XD + x, y, 0)); ext("bolt", [hexa], 3.4, 1.0, DARKST, press, plane='xy', loc=(XD + x, y, 14.0))
lathe("boss", fil([(28, 14.8), (28, 25), (32, 25), (32, 23), (55, 23), (55, 26), (60, 26), (60, 14.8)], 2.2, 7), BLACKE, press, seg=128, loc=(XD, 0, 0))
for s in (-1, 1): side("ear", [[(18, 60, 4), (62, 66, 4), (48, 105, 11), (22, 105, 11)]], XD + s * 14.6, 3.9, 1.6, EARM)
lathe("pivot", fil([(-22.4, 0), (-22.4, 7.5), (-18.6, 7.5), (-18.6, 5), (18.6, 5), (18.6, 7.5), (22.4, 7.5), (22.4, 0)], .9), TURNED, press, axis='x', seg=64, loc=(XD, PY, PZ))
lathe("lower_die", fil([(-6, 0), (-6, 27), (-.05, 27), (-.05, 25), (-.6, 24.6), (-.6, 23), (-.1, 22.6), (-.1, 17), (-.6, 16.5), (-.6, 11), (-.1, 10.5), (-.1, 0)], .3), DARKST, press, seg=128, loc=(XD, 0, 0))
# the ram: moves along z. z = 0 is the die's face
ram = empty("ram", parent=press)
lathe("die", fil([(0, 0), (0, 23.2), (1.6, 24.0), (7, 24.0), (7, 0)], .5), TURNED, ram, seg=160)
lathe("die_ring", fil([(1.6, 23.9), (1.6, 26.4), (2.6, 27.6), (9.4, 27.6), (10.4, 26.6), (10.4, 22), (13.0, 20.5), (13.0, 14)], 1.1, 7), BRASS, ram, seg=160)      # thick, with rounded edges
lathe("ram_bar", fil([(12, 0), (12, 14.2), (70, 14.2), (71.2, 13.2), (71.2, 0)], .8), TURNED, ram, seg=128)
RT = 74.0                                                                     # the ram's top, above its die face
lathe("collar", fil([(RT - 6, 14), (RT - 6, 19), (RT, 19), (RT, 0)], 1.0), DARKST, ram, seg=96)
PIN = PZ - 1.1 - STROKE / 2                                                   # the link pin above the die's face: level with the pivot at half stroke
for s in (-1, 1): side("lug", [[(-8.5, RT - 3, 1), (8.5, RT - 3, 1), (8.5, PIN + 8.5, 8), (-8.5, PIN + 8.5, 8)]], XD * 0 + s * 11.6, 2.6, .9, DARKST, ram)
lathe("link_pin", fil([(-17, 0), (-17, 5.6), (-14.6, 5.6), (-14.6, 3.6), (14.6, 3.6), (14.6, 5.6), (17, 5.6), (17, 0)], .7), TURNED, ram, axis='x', seg=48, loc=(0, 0, PIN))
ram.location.x = XD * MM
# the return spring between the boss and the collar, 4.5 turns
SL = 1.1 + STROKE + RT - 6 - 60.0; nt = 4.25; ang = np.linspace(0, 2 * math.pi * nt, 150)
sp = tube("spring", [(17.6 * math.cos(a), 17.6 * math.sin(a), 1.1 + (SL - 2.2) * a / ang[-1]) for a in ang], .95, SPRING, press, n=10, sub=2); sp.location = Vector((XD, 0, 60.0)) * MM
# the lever: hangs on the pivot, forked over nothing, its slot takes the link pin
lever = empty("lever", (XD, PY, PZ), parent=press)
side("arm", [[(17, -10, 7), (20, 10, 9), (-6, 14.5, 12), (-46, 13, 40), (-84, 25, 3), (-88, 15, 3), (-48, -8, 40), (-20, -11.5, 20)], [(-41, -4, 3.9), (-29, -4, 3.9), (-29, 4, 3.9), (-41, 4, 3.9)]], 0, 8.4, 2.4, BLACKE, lever)
hd = empty("handle", (0, -80, 17.5), parent=lever); hd.rotation_euler = (math.radians(-17), 0, 0)
lathe("rod", fil([(-62, 0), (-62, 6.6), (-6, 7.2), (-6, 9.2), (2, 9.2), (2, 0)], .8), TURNED, hd, axis='y', seg=64)
lathe("grip", fil([(-122, 0), (-122, 9), (-112, 14.5), (-88, 13.5), (-68, 9.5), (-62, 10.5), (-56, 9.5), (-56, 0)], 5, 9), EBON, hd, axis='y', seg=64)
# the feed: a fence, and a knurled wheel on a sprung arm at either end; a wheel under the bed meets each one through a slot
boxes("fence", [(-225, XD - 38, 46.5, 51, -.3, 3.2), (XD + 38, 140, 46.5, 51, -.3, 3.2)], PLANED, press, bevel=.6)
WR = PITCH / (2 * math.pi * 4); WHEELS = []
for x in (-134.0, 104.0):
    w = lathe("wheel", dens(fil([(-5, 0), (-5, WR - .5), (-4.4, WR), (4.4, WR), (5, WR - .5), (5, 0)], .3), .3), DARKST, press, axis='y', seg=360, loc=(x, 33, WR + .35), mod=lambda U, T, R: np.where(R > WR - .3, R - .35 * np.abs(((T * 60 / (2 * math.pi)) % 1) * 2 - 1), R)); WHEELS.append(w)
    lathe("axle", fil([(-7, 0), (-7, 4.6), (-5.2, 4.6), (-5.2, 3), (11, 3), (11, 0)], .5), TURNED, press, axis='y', seg=48, loc=(x, 33, WR + .35))
    side("arm_w", [[(41, WR - 7, 5), (41, WR + 7.5, 6), (60, WR + 7.5, 6), (72, 8, 3), (72, -.2, 2), (54, -.2, 2)]], x, 5, 1.4, BLACKE); boxes("arm_f", [(x - 15, x + 15, 58, 84, -.3, 5)], BLACKE, press, bevel=1.6); ext("arm_b", [[(a * .7, b * .7, .4) for a, b, _ in hexa]], 2.4, .7, DARKST, press, plane='xy', loc=(x, 77, 7.2))

# ── the sheets: real relief in a 0.13 mm grid round the seal, everything else 2.5 mm ─────────────────────────
def relief(x, y):
    """The seal, mm high: an eight-point star in facets, fine rays, a border of beads, plain rings."""
    r, a = np.hypot(x, y), np.arctan2(y, x); ring = lambda c, w, h: h * np.clip(1 - ((r - c) / w) ** 2, 0, 1) ** .7; h = np.zeros_like(r)
    s = np.abs(((a / (math.pi / 4)) + .5) % 1 - .5) * (math.pi / 4)           # angle from the nearest point of the star
    A, B = 9.6, 4.9; be = math.pi / 8; edge = A * B * math.sin(be) / (B * np.sin(be - s) + A * np.sin(s)); q = np.clip(1 - r / edge, 0, 1)
    h = np.where(r < edge, .20 + .70 * q ** .8, 0) + .10 * np.clip(1 - s / .06, 0, 1) * (r < edge) * np.clip(r / 3, 0, 1)
    k = np.clip(np.minimum(r - 11.9, 16.0 - r) / .5, 0, 1); h = np.maximum(h, .50 * k * np.clip(.5 + .95 * np.cos(a * 60), 0, 1))
    n = 48; d = np.hypot(r - 18.7, 18.7 * (((a * n / (2 * math.pi)) + .5) % 1 - .5) * 2 * math.pi / n); h = np.maximum(h, .62 * np.sqrt(np.clip(1 - (d / .92) ** 2, 0, 1)))
    for c, w, t in ((10.7, .42, .40), (17.0, .42, .40), (21.3, .85, .60)): h = np.maximum(h, ring(c, w, t))
    return blur(h, 1.0) - .16 * np.exp(-np.clip((r - 22.2) / 1.6, 0, None) ** 2) * (r > 22.2)
def blur(a, s):
    r = int(3 * s) + 1; k = np.exp(-(np.arange(-r, r + 1) / s) ** 2 / 2); k /= k.sum()
    for ax in (0, 1): a = np.apply_along_axis(lambda v: np.convolve(np.pad(v, r, mode="edge"), k, "valid"), ax, a)
    return a
def axis(lo, hi, c): f = np.arange(c - 25, c + 25.01, .13); return np.concatenate([np.linspace(lo, f[0], int((f[0] - lo) / 2.5) + 2)[:-1], f, np.linspace(f[-1], hi, int((hi - f[-1]) / 2.5) + 2)[1:]])
SX, SYY = axis(0, SW, SEAL), axis(SY0, SY1, 0); GX, GY = np.meshgrid(SX, SYY); REL = relief(GX - SEAL, GY)
wv = .30 * (1 + np.sin(GX / 31 + .4) * np.sin(GY / 37 + 1.1)) * np.clip(np.hypot(GX - SEAL, GY) / 40, 0, 1) + .25
ARCH = 1.5 * np.exp(-((GX - SEAL) / 34) ** 2 - ((GY + 4) / 30) ** 2)           # how the sheet stands off the bed round the seal
ii = np.arange(GX.size).reshape(GX.shape); SF = np.stack([ii[:-1, :-1], ii[:-1, 1:], ii[1:, 1:], ii[1:, :-1]], -1).reshape(-1, 4)
def sheet(name):
    base = np.stack([GX, GY, wv], -1).reshape(-1, 3)
    o = mesh(name, base, SF, PAPER, press, uv=np.stack([GX / SW, (GY - SY0) / (SY1 - SY0)], -1)); o.shape_key_add(name="Basis")
    for k, d in (("relief", REL), ("arch", ARCH)): q = base.copy(); q[:, 2] += d.ravel(); s = o.shape_key_add(name=k); s.data.foreach_set("co", (q * MM).astype(np.float32).ravel())
    return o
S1, S2 = sheet("sheet_1"), sheet("sheet_2")
S0, S3 = (link(bpy.data.objects.new(n, sheet_.data), press) for n, sheet_ in (("sheet_0", S1), ("sheet_3", sheet("plain"))))      # one more either side, never in the picture: the steel mirrors them, so frame 301 needs them
bpy.data.objects.remove(bpy.data.objects["plain"]); S3.data.shape_keys.key_blocks["arch"].value = 1.0
for y in (-70, 26): lathe("rail", fil([(130, 0), (130, 2.6), (640, 2.6), (640, 0)], .5), DARKST, press, axis='x', seg=24, loc=(0, y, -3.2))      # the next sheets wait on two rails

# ── the counter and what stands on it ────────────────────────────────────────
SHELFW = wood("blockw", "#22140d", "#44291a", .5); YAW = math.radians(-34); ctr = empty("ctr", (0, 0, COUNTER))
boxes("counter", [(-1500, 1500, -700 + k * 172, -700 + k * 172 + 171.2, -34, 0) for k in range(int(E_("NPL", 7)))], wood("counterwood", "#1a100b", "#3a2418", .40), ctr, bevel=1.4)
def at(d, s): a = math.radians(E_("AZI", -36)); return (d * -math.sin(a) + s * math.cos(a), d * math.cos(a) + s * math.sin(a), 0)      # d beyond the press along the view, s to the right in the picture
hs = empty("handstamp", at(E_("HD", 175), E_("HS", 136)), math.radians(-20), ctr); hs.location.z = 34 * MM; boxes("block", [(-34, 60, -30, 30, -34, 0)], SHELFW, hs, bevel=2.5)
lathe("hs_rubber", fil([(0, 0), (0, 19), (4, 19), (4, 0)], .5), plain("rubber", "#15100f", .6), hs, seg=64); lathe("hs_foot", fil([(4, 0), (4, 21), (13, 21), (17, 14), (19, 8), (19, 0)], 2), DARKST, hs, seg=64)
lathe("hs_handle", fil([(18, 0), (18, 9), (26, 10), (40, 8), (58, 13), (76, 17.5), (90, 14), (96, 6), (97, 0)], 7, 9), wood("handle", "#2a160d", "#4e2d1b", .36, (60, 60, 4)), hs, seg=64)
ip = empty("inkpad", at(E_("ID", 390), E_("IS", 112)) , math.radians(-50), ctr); ip.location.z = 28 * MM; ip.scale = (.78,) * 3; LED_ = soft("ledger", "#43261a", .5, .3)
boxes("ledger", [(-105, 105, -75, 75, -36, -31), (-105, 105, -75, 75, -5, 0), (-108, -101, -75, 75, -36, 0)], LED_, ip, bevel=2); boxes("leaves", [(-101, 101, -71, 71, -31, -5)], soft("leaves", "#7d725c", .8), ip); TIN = enamel("tin", "#1d3b35", .32, gain=.8)
RR = lambda a, b, r: [(-a, -b, r), (a, -b, r), (a, b, r), (-a, b, r)]
ext("tin_b", [RR(62, 40, 7), RR(59, 37, 5)], 6, .8, TIN, ip, plane='xy', loc=(0, 0, 6.2)); boxes("tin_f", [(-60, 60, -38, 38, .2, 2)], TIN, ip); ext("pad", [RR(58.6, 36.6, 5)], 4.4, 1.8, plain("felt", "#0b0d12", .85, grain=.0001), ip, plane='xy', loc=(0, 0, 6.8))
li = empty("lid", (0, 41, 12), parent=ip); li.rotation_euler = (math.radians(74), 0, 0); ext("tin_l", [RR(62.6, 40.6, 7)], 3.4, 1.6, TIN, li, plane='xy', loc=(0, 41, 0)); ext("tin_lip", [RR(62.6, 40.6, 7), RR(60.6, 38.6, 5.4)], 5, .8, TIN, li, plane='xy', loc=(0, 41, 5)); ext("tin_in", [RR(60, 38, 5)], .6, .3, soft("tinplate", "#4c4d45", .5, .45, .4), li, plane='xy', loc=(0, 41, 3.6)); ext("tin_panel", [RR(48, 27, 5)], .8, .7, soft("tinplate2", "#4c4d45", .5, .45, .4), li, plane='xy', loc=(0, 41, 4.2))

# ── the room: shelves of ledgers, a tall window with the last of the evening ────────────────────────────────
room = empty("room", (0, 0, COUNTER), YAW); WY = E_("WALL", 1200); XS = E_("XS", 0)
boxes("wall", [(-2600, XS - 760, WY + 60, WY + 160, -950, 1900), (XS - 60, 2600, WY + 330, WY + 400, -950, 1900), (XS - 760, XS - 60, WY + 60, WY + 160, -950, -420)], soft("wall", "#2b3331", .8, .2), room)
boxes("floor", [(-3000, 3000, 300, WY + 400, -960, -950)], wood("floorw", "#140d09", "#2c1d14", .4), room)
FRAME = soft("winframe", "#3a3f3e", .45, .2); x0, x1 = XS - 740, XS - 90; z0, z1 = -400, 1300; nb = 4; cw = (x1 - x0) / nb
boxes("window", [(x0 - 26, x0, WY + 20, WY + 110, z0, z1), (x1, x1 + 40, WY + 20, WY + 110, z0, z1), (x0 - 40, x1 + 40, WY - 30, WY + 110, z0 - 30, z0)] + [(x0 + k * cw - 11, x0 + k * cw + 11, WY + 40, WY + 80, z0, z1) for k in range(1, nb)] + [(x0, x1, WY + 42, WY + 78, z - 11, z + 11) for z in (-330, -150, 30, 210, 390)], FRAME, room, bevel=4)
def dusk():
    """What the window shows: a blue evening, paler low down, with the dark shapes of roofs and a tree line."""
    m = bpy.data.materials.new("dusk"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission"); tc = N.new("ShaderNodeTexCoord"); s = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], s.inputs[0])
    r = N.new("ShaderNodeValToRGB"); mr = N.new("ShaderNodeMapRange"); mr.inputs[1].default_value = -.45; mr.inputs[2].default_value = .7; L.new(s.outputs[2], mr.inputs[0]); L.new(mr.outputs[0], r.inputs[0]); r.color_ramp.elements[0].color = (.30, .42, .50, 1); r.color_ramp.elements[1].color = (.07, .14, .24, 1)
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 3; L.new(tc.outputs["Object"], n.inputs["Vector"]); mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = .5; L.new(r.outputs[0], mx.inputs[6]); L.new(n.outputs["Fac"], mx.inputs[7])
    L.new(mx.outputs[2], e.inputs[0]); e.inputs[1].default_value = E_("DUSK", .6); L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
boxes("dusk", [(x0 - 500, x1 + 500, WY + 420, WY + 422, -1000, 1800)], dusk(), room); hr = random.Random(4)
boxes("roofs", [(x0 - 400 + k * 170, x0 - 400 + k * 170 + hr.uniform(120, 175), WY + 380, WY + 410, -1000, -150 + hr.uniform(-110, 130)) for k in range(9)], soft("roofs", "#0d1418", .9), room)
SHELF = wood("shelfw", "#22140d", "#44291a", .5); BX0, BX1 = XS + 10, XS + 1500
levels = [-900, -520, -140, 240, 620]
boxes("shelves", [(BX0, BX1, WY - 20, WY + 320, z - 24, z) for z in levels] + [(x, x + 26, WY - 24, WY + 320, -950, 900) for x in (BX0 - 26, BX0 + 730, BX1)], SHELF, room, bevel=2)
COLS = ["#4a2a1c", "#1f3631", "#5c4630", "#23303a", "#3a1f19", "#6a5a42"]; BK = {k: [] for k in range(6)}; BAND = []
for z in levels[:-1]:
    x = BX0 + 6
    while x < BX1 - 60:
        if BX0 + 690 < x < BX0 + 760: x = BX0 + 764
        w = hr.choice((34, 42, 48, 56, 64)); hh = hr.uniform(265, 330); dy = hr.uniform(0, 26); k = hr.choice((0, 0, 1, 1, 2, 3, 4, 5))
        if hr.random() < .06: x += hr.uniform(40, 110); continue
        BK[k].append((x, x + w - 2, WY + 6 + dy, WY + 240, z, z + hh))
        for q in (.16, .30, .74, .88): BAND.append((x - .5, x + w - 1.5, WY + 3 + dy, WY + 30, z + hh * q, z + hh * q + 6))
        x += w
for k, it in BK.items(): boxes("books%d" % k, it, soft("book%d" % k, COLS[k], .5, .35), room, bevel=7)
boxes("bands", BAND, soft("band", "#a08250", .45, .3), room)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, parent=None, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx * MM; l.size_y = sy * MM; l.specular_factor = spec
    o = bpy.data.objects.new(name, l); link(o, parent); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
area("key", (1.0, .79, .56), E_("KEY", 7.6), 70, 70, (E_("KX", -400), E_("KY", 190), E_("KZ", 128)), (0, 0, 20), press)      # the lamp, low on the left: it rakes across the sheet
area("fill", (.70, .85, 1.0), E_("FILL", 2.4), 420, 420, (-250, -620, 420), (20, 0, 40), spec=.35)
area("rim", (.74, .88, 1.0), E_("RIM", 5.0), 160, 380, (470, 330, 330), (30, 20, 60), spec=.12)
area("shelf_w", (1.0, .74, .48), E_("SHW", 11), 160, 160, (900, WY - 700, 520), (650, WY, -100), room, spec=.3)
area("shelf_c", (.62, .82, 1.0), E_("SHC", 8), 900, 700, (-300, WY - 300, 800), (300, WY, -200), room, spec=.15)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.012, .015, .018, 1.0)

# ── motion ───────────────────────────────────────────────────────────────────
def glide(x, r=.24):
    """0..1 with a soft start and stop and an even run between them."""
    x = min(1.0, max(0.0, x)); v = 1 / (1 - r); s = lambda q: r * (q ** 3 - q ** 4 / 2)                     # integral of a smoothstep ramp
    if x < r: return v * s(x / r)
    if x > 1 - r: return 1 - v * s((1 - x) / r)
    return v * (r / 2 + x - r)
T_OUT, T_IN, T_DN, T_HIT, T_UP, T_TOP, T_AD, T_SH = 34, 156, 165, 188, 200, 230, 238, 274
def feed(f): return (PITCH - ADV) * glide((f - T_OUT) / (T_IN - T_OUT)) + ADV * glide((f - T_AD) / (T_SH - T_AD), .4)
def wob(t, per, dec): return 0.0 if t <= 0 else math.sin(2 * math.pi * t / per) * math.exp(-t / dec) * min(1.0, t / 5) * max(0.0, 1 - t / 48) ** .5
def ram_u(f):
    """0 = up, 1 = pressed: it gathers speed and stops dead on the sheet; it comes back up more slowly."""
    if f <= T_DN: return 0.0
    if f < T_HIT: return ((f - T_DN) / (T_HIT - T_DN)) ** 2.3
    return 1.0 - glide((f - T_UP) / (T_TOP - T_UP), .42)
def lever_x(f): return math.radians(.75 * wob(f - T_HIT, 14, 7) - .9 * wob(f - T_TOP + 3, 18, 10))         # the long arm gives a little after each stop
def emboss(f): return min(1.0, max(0.0, (f - T_HIT + 3) / 3))                  # only while the die covers the sheet
def arch(f):
    """The sheet round the seal: 1 at rest; flat under the die; it springs up after it and settles."""
    if f < T_HIT - 4: return 1.0
    if f < T_UP: return max(0.0, 1 - (f - T_HIT + 4) / 4)
    t = f - T_UP; return 1 - math.exp(-t / 6) * math.cos(2 * math.pi * t / 20) * max(0.0, 1 - t / 60)
cam = bpy.data.cameras.new("cam"); cam.lens = E_("LENS", 85); cam.sensor_width = 36; cam.clip_start = .02
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = E_("FSTOP", 9); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = link(bpy.data.objects.new("cam", cam)); sc.camera = co; PM = Matrix.Rotation(TILT, 4, 'X')
AIM = PM @ Vector((E_("AX", 9), E_("AY", 0), E_("AZ", 43))); FOC = PM @ Vector((XD - ADV + 8, -4, 2)); AZ0, EL0, DIST = math.radians(E_("AZI", -36)), math.radians(E_("ELE", 12)), E_("DIST", 528)
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; a = AZ0 + math.radians(1.7) * math.sin(p); e = EL0 + math.radians(.5) * math.cos(p); d = DIST - 10 * math.cos(p)
    loc = AIM + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d; ax = (AIM - loc).normalized()
    return loc * MM, ax.to_track_quat('-Z', 'Y').to_euler(), (FOC - loc).dot(ax) * MM
prev = None; K1, K2 = (o.data.shape_keys.key_blocks for o in (S1, S2)); K1["relief"].value = K1["arch"].value = 1.0; K2["arch"].slider_max = 2.0
for f in range(-4, NF + 7):                                                 # past both ends; after 300 nothing jumps back: sheet 2 stands where sheet 1 stood
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; F_, u = feed(f), ram_u(f)
    S1.location.x = (XD - ADV - SEAL - F_) * MM; S2.location.x = S1.location.x + PITCH * MM; S0.location.x = S1.location.x - PITCH * MM; S3.location.x = S2.location.x + PITCH * MM; K2["relief"].value = emboss(f); K2["arch"].value = arch(f)
    dz = STROKE * (1 - u); ram.location.z = (1.1 + dz) * MM; sp.scale.z = (dz + 1.1 + RT - 6 - 60.0) / SL
    lever.rotation_euler = (-math.atan2(dz - STROKE / 2, PY) + lever_x(f), 0, 0)
    for w in WHEELS: w.rotation_euler = (0, -F_ / WR, 0)
    for o, p in [(co, "location"), (co, "rotation_euler"), (cam.dof, "focus_distance"), (S1, "location"), (S2, "location"), (S0, "location"), (S3, "location"), (K2["relief"], "value"), (K2["arch"], "value"), (ram, "location"), (sp, "scale"), (lever, "rotation_euler")] + [(w, "rotation_euler") for w in WHEELS]: o.keyframe_insert(p, frame=f)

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
