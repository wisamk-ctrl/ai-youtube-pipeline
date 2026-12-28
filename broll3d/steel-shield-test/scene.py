"""steel-shield-test, Blender Cycles: a small round forged steel shield clamped at a slant in an iron stand; steel balls fall on it and bounce away.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame, nothing is simulated into a cache:
  eight steel balls, one after another, each a chain of exact parabolas with a closed-form bounce (restitution, rolling contact);
  the shield gives a damped shiver after every hit; the camera drifts on one closed ellipse.
  Time runs SLOW times slower than life, as in a high-speed recording.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.      --check: print the balls' paths and clearances, render nothing.

Real-world scale: every number below is in millimetres (MM turns it into metres). The shield: 303 mm across. The balls: 22 mm.
The ring round the boss is the only gold thing. No letter, digit, crest or logo anywhere.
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
ap.add_argument("--check", action="store_true")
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
K = lambda n, d: float(os.environ.get(n, d))                                 # look development only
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
K = lambda n, d: float(os.environ.get(n, d))                                 # look development only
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
    o = mesh(name, P, F, mat, parent); o.location = Vector(loc) * MM; return o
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
    V, F = [], []; put = (lambda x, y, w: (x, -w, y)) if plane == 'xz' else (lambda x, y, w: (x, y, w)); caps = []
    for i, q in enumerate(loops):
        sg = -1 if i == 0 else 1; an = np.linspace(0, math.pi / 2, res + 1); rings = [(bev * (1 - math.sin(a)), half - bev + bev * math.cos(a)) for a in an]
        rings = rings + [(d, -w) for d, w in rings[::-1]]; base = len(V); n = 0
        for d, w in rings: o = rpoly(q, 10, sg * d if d > 1e-9 else 0.0); n = len(o); V += [put(x, y, w) for x, y in o]
        idx = base + np.arange(len(rings) * n).reshape(len(rings), n); nx = np.roll(idx, -1, 1)
        F += np.stack([idx[:-1], idx[1:], nx[1:], nx[:-1]], -1).reshape(-1, 4).tolist(); caps.append((rpoly(q, 10, sg * bev), idx[0], idx[-1]))
    P = [p for c in caps for p in c[0]]; top = np.concatenate([c[1] for c in caps]); bot = np.concatenate([c[2] for c in caps]); E, k = [], 0
    for c in caps: m = len(c[0]); E += [(k + t, k + (t + 1) % m) for t in range(m)]; k += m
    ov, _, tf, oi, _, _ = delaunay_2d_cdt([Vector(p) for p in P], E, [], 0, 1e-7)
    def inside(x, y): return sum(((P[a][1] > y) != (P[b][1] > y)) and x < (P[b][0] - P[a][0]) * (y - P[a][1]) / (P[b][1] - P[a][1]) + P[a][0] for a, b in E) % 2 == 1
    for t in tf:
        c = sum((ov[v] for v in t), Vector((0, 0))) / len(t)
        if inside(c.x, c.y): h = [oi[v][0] for v in t]; F += [[int(top[v]) for v in h], [int(bot[v]) for v in h[::-1]]]
    o = mesh(name, V, F, mat, parent); o.location = Vector(loc) * MM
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

# ── materials ────────────────────────────────────────────────────────────────
def img(g, p, data=False):
    t = g.N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p); t.extension = 'REPEAT'
    if data: t.image.colorspace_settings.name = 'Non-Color'
    return t.outputs[0]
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

# ── the shield's frame: x along the pivots, y up the slope, z out of the face ──────────────────────────────────
TILT, AZ = math.radians(K("TILT", 45)), math.radians(K("AZ", 38))
XA = np.array((math.cos(AZ), math.sin(AZ), 0)); ZA = np.array((math.sin(TILT) * math.sin(AZ), -math.sin(TILT) * math.cos(AZ), math.cos(TILT))); YA = np.cross(ZA, XA)
RM = np.stack([XA, YA, ZA], 1)                                                 # local -> world
RS = 146.0; SAG = 36.0
zd = lambda r: SAG * (1 - (np.asarray(r, float) / RS) ** 2)                    # the domed plate
RIVB, RIVR = [], []                                                            # rivets: round the boss, round the rim
for k in range(8): a = 2 * math.pi * (k + .5) / 8; RIVB.append((55.5 * math.cos(a), 55.5 * math.sin(a), float(zd(55.5)) + 2.0, 3.9))
for k in range(20): a = 2 * math.pi * (k + .5) / 20; RIVR.append((132.5 * math.cos(a), 132.5 * math.sin(a), float(zd(132.5)) + 1.9, 4.1))
RING = [(43.5 + 6.4 * math.cos(a), float(zd(43.5)) + 2.2 + 5.6 * math.sin(a)) for a in np.linspace(math.pi, 0, 25)]          # (r, z): a thick half-round
BOSS = [(37.5, float(zd(37.5)) - 1), (37.0, 41), (34.8, 47.5), (30.0, 54), (23.5, 59.4), (16, 63.8), (9, 67.2), (4, 69.2), (1.6, 69.8), (.01, 69.9)]
band = lambda r0, r1, t: [(r0, float(zd(r0)) - .5), (r0 + .25, float(zd(r0)) + t * .6), (r0 + 1.1, float(zd(r0 + 1.1)) + t)] + [(r, float(zd(r)) + t) for r in np.linspace(r0 + 2.5, r1 - 2.5, 9)] + [(r1 - 1.1, float(zd(r1 - 1.1)) + t), (r1 - .25, float(zd(r1)) + t * .6), (r1, float(zd(r1)) - .5)]
FLANGE, RIMB = band(36, 62, 2.2), band(123.5, 142.5, 2.0)
BEAD = (147.0, -2.0, 5.2)
def outline():
    """What a ball can touch: the upper outline (r, z) of the whole shield."""
    r = np.linspace(0, 152.2, 3400); z = np.where(r < 146, zd(r), -99.0)
    for p in (BOSS[::-1], RING, FLANGE, RIMB): p = np.array(sorted(p)); z = np.maximum(z, np.interp(r, p[:, 0], p[:, 1], left=-99, right=-99))
    b = BEAD[2] ** 2 - (r - BEAD[0]) ** 2; z = np.maximum(z, np.where(b > 0, BEAD[1] + np.sqrt(np.maximum(b, 0)), -99.0)); return np.stack([r, z], 1)
OUT = outline(); RV = np.array(RIVB + RIVR)
def clear(P):
    """Distance from local points (n, 3) to the shield's surface, and the outward normal there."""
    P = np.atleast_2d(P); q = np.stack([np.hypot(P[:, 0], P[:, 1]), P[:, 2]], 1); d = ((q[:, None] - OUT[None]) ** 2).sum(-1); i = d.argmin(1); m = np.sqrt(d[np.arange(len(q)), i])
    n = (q - OUT[i]) / np.maximum(m, 1e-9)[:, None]; u = P[:, :2] / np.maximum(q[:, :1], 1e-9); return m, np.stack([u[:, 0] * n[:, 0], u[:, 1] * n[:, 0], n[:, 1]], 1)

# ── the balls ──────────────────────────────────────────────────────────────────────────────────────────────────
SLOW = K("SLOW", 5.5); RB = 11.0; GF = 9810.0 / (FPS * SLOW) ** 2; EB = .66      # mm per frame^2; bounce kept by hard steel on a clamped steel plate
V0 = math.sqrt(2 * 9810 * 330) / (FPS * SLOW)                                 # speed after a 330 mm drop, mm per frame
HITS = [(14, 84, 42), (48, -72, 58), (88, 30, 80), (130, 7, 15), (158, -26, 92), (196, 66, -52), (232, -46, -70), (268, 96, 2)]    # frame, and where on the face (local x, y)
WRAP = 60.5                                                                    # a ball's own loop begins this long before it lands, while it is still above the picture, so a fall may cross the loop point
GV = np.array((0, 0, -GF))
def hit_point(x, y):
    lo, hi = float(zd(0)) - 40, 140.0
    for _ in range(60):
        m = (lo + hi) / 2; r = math.hypot(x, y); top = np.interp(r, OUT[:, 0], OUT[:, 1])
        if m > top and clear((x, y, m))[0][0] > RB: hi = m
        else: lo = m
    return np.array((x, y, hi))
def land(x, y):
    """The ball's centre when it touches the face at (x, y)."""
    a, b = x, y
    for _ in range(12): p = hit_point(a, b); n = clear(p)[1][0]; c = p - RB * n; a += (x - c[0]) * .7; b += (y - c[1]) * .7
    return hit_point(a, b)
def bounce(v, n):
    """A solid ball without spin that grips as it lands: the normal speed is cut to EB, the sliding speed to 5/7, and it leaves rolling."""
    vn = (v @ n) * n; vt = v - vn; vt2 = vt * 5 / 7; return vt2 - EB * vn, np.cross(n, vt2) / RB
def chain(f0, x, y):
    seg = []; p = RM @ land(x, y); v = np.array((0, 0, -V0)); t = float(f0); seg.append((-1e9, t, p, v, np.zeros(3)))             # the fall: run backwards from the hit
    hits = [(t, p, V0)]
    while len(seg) < 12:
        n = RM @ clear(RM.T @ p)[1][0]; v, w = bounce(v, n); s = np.arange(.02, 60, .02); P = p + v * s[:, None] + .5 * GV * s[:, None] ** 2; L = P @ RM
        ok = (np.hypot(L[:, 0], L[:, 1]) < 162) & (L[:, 2] > -20); d = np.full(len(s), 99.0); d[ok] = np.concatenate([clear(L[ok][i:i + 400])[0] for i in range(0, ok.sum(), 400)]) if ok.any() else 99
        dn = np.nonzero((d < RB) & (s > .5))[0]
        if not len(dn): seg.append((t, 1e9, p, v, w)); break
        k = s[dn[0]]; seg.append((t, t + k, p, v, w)); p = p + v * k + .5 * GV * k * k; v = v + GV * k; t += k; n = RM @ clear(RM.T @ p)[1][0]
        if v @ n > -.35: v = v - (v @ n) * n + n * .55                          # a last skip, not a rolling contact
        hits.append((t, p, abs(v @ n)))
    return seg, hits
CH = [chain(*h) for h in HITS]
FAR = 1500.0
def ball_at(i, f):
    """Place of ball i at frame f (any real number). A plain polished sphere shows no spin, so none is keyed."""
    seg, _ = CH[i]; f0 = HITS[i][0]; f = (f - f0 + WRAP) % NF + f0 - WRAP
    if f <= f0:
        t = f - f0; p = seg[0][2] + seg[0][3] * t + .5 * GV * t * t; tr = -V0 / GF
        if t < tr: p = seg[0][2] + np.array((0, 0, V0 * V0 / 2 / GF + (tr - t) * 45))                                                   # before it was let go it is far above the picture
        p[2] = min(p[2], FAR); return p
    for a, b, p0, v, w in seg[1:]:
        t = min(f, b) - a
        if f <= b:
            p = p0 + v * t + .5 * GV * t * t
            if p[2] < -FAR: p[2] = -FAR
            return p
def shiver(f):
    """The shield's own shake: a tilt about its pivots (radians) and a push into the stand (mm). Summed over three loops, so it closes exactly."""
    a = z = 0.0; per, tau = 30 * SLOW / K("HZ", 12), .075 * 30 * SLOW
    for lap in (-1, 0, 1):
        for i, (_, hs) in enumerate(CH):
            for t, p, sp in hs:
                u = f - t - lap * NF
                if u > 0: L = RM.T @ p; s = math.exp(-u / tau) * (1 - math.exp(-u / 1.2)) * sp / V0; a -= s * L[1] / 90 * math.radians(K("SHK", 1.2)) * math.sin(2 * math.pi * u / per); z -= s * .8 * math.sin(2 * math.pi * u / per * 1.37)
    return a, z
if A.check:
    for i, (seg, hs) in enumerate(CH):
        s = np.arange(HITS[i][0] - 20, HITS[i][0] + 60, .1); P = np.array([ball_at(i, f) for f in s]); L = P @ RM; m = clear(L)[0]; sv = [shiver((f - 1) % NF + 1) for f in s]; mv = clear(np.array([(l[0], l[1] * math.cos(a) + (l[2] - z) * math.sin(a), -l[1] * math.sin(a) + (l[2] - z) * math.cos(a)) for l, (a, z) in zip(L, sv)]))[0]; rv = np.array([np.linalg.norm(L - r[:3], axis=1).min() - r[3] - RB for r in RV])
        in_ = np.hypot(L[:, 0], L[:, 1]) < 200; jaw = [min((np.linalg.norm(np.maximum(np.abs(l - np.array((sx * 152, 0, -3))) - np.array((27, 17, 22)), 0)) for l in L)) - RB for sx in (-1, 1)]
        print(HITS[i], "contacts", [round(h[0], 1) for h in hs], "min gap %.2f" % (m[in_].min() - RB), "with shiver %.2f" % (mv[in_].min() - RB), "rivet %.1f" % rv.min(), "jaws %.0f %.0f" % tuple(jaw), "speed out %.1f mm/f, up %.1f" % (np.linalg.norm(seg[1][3]), seg[1][3][2]))
    def seen(f):                                                               # how many balls are wholly in the picture (85 mm lens, 1140 mm away, 4 degrees up; the camera's small drift left out)
        e = math.radians(4); n = 0
        for i in range(len(HITS)):
            p = ball_at(i, f) - np.array((6, 0, 6)); d = 1140 - (-p[1] * math.cos(e) + p[2] * math.sin(e)); u = p[2] * math.cos(e) + p[1] * math.sin(e); k = 85 / 36 / d
            n += d > 50 and abs(p[0]) * k < .5 - RB * k and abs(u) * k < 9 / 32 - RB * k
        return n
    c = [seen(f) for f in range(1, NF + 1)]; run = mx_ = 0
    for v in c + c: run = 0 if v else run + 1; mx_ = max(mx_, run)
    print("balls in the picture per frame:", "".join(map(str, c)), "\nlongest stretch without one: %d frames" % mx_)
    print("fall %.1f mm/frame, gravity %.2f mm/frame2" % (V0, GF)); raise SystemExit

# ── forged steel: one map for the whole face, drawn in numbers ─────────────────────────────────────────────────
PX = 3000; HALF = 155.0; rng = np.random.default_rng(11); mmpx = 2 * HALF / PX
def stamp(arr, x, y, rad, fn, mode="add"):
    i0, i1, j0, j1 = [int(np.clip(v, 0, PX)) for v in ((y - rad + HALF) / mmpx, (y + rad + HALF) / mmpx + 1, (x - rad + HALF) / mmpx, (x + rad + HALF) / mmpx + 1)]
    yy, xx = np.mgrid[i0:i1, j0:j1]; d = np.hypot((xx + .5) * mmpx - HALF - x, (yy + .5) * mmpx - HALF - y)
    if mode == "add": arr[i0:i1, j0:j1] += fn(d)
    else: arr[i0:i1, j0:j1] = np.maximum(arr[i0:i1, j0:j1], fn(d))
hgt, bright, tarn = (np.zeros((PX, PX), np.float32) for _ in range(3))
dents = [(x, y, 2.5, .16) for _, x, y in HITS[:7] if math.hypot(x, y) > 40]
while len(dents) < 58:
    r, a = 122 * math.sqrt(rng.uniform(.16, 1)), rng.uniform(0, 2 * math.pi); q = rng.uniform(.9, 2.3); dents.append((r * math.cos(a), r * math.sin(a), q, q * .055))
for x, y, q, dp in dents:
    stamp(hgt, x, y, q * 2.2, lambda d: np.where(d < q, -dp * (1 - (d / q) ** 2), 0) + dp * .30 * np.exp(-((d - q * 1.12) / (q * .22)) ** 2)); stamp(bright, x, y, q * 1.6, lambda d: np.clip((q * 1.05 - d) / .35, 0, 1) * .8, "max")
def scratch(x, y, a, L, w, dp, bend):
    n = int(L / .12)
    for k in range(n):
        s = k / n; a += bend / n; x += math.cos(a) * .12; y += math.sin(a) * .12; t = math.sin(math.pi * s) ** .5; i, j = int((y + HALF) / mmpx), int((x + HALF) / mmpx)
        if 1 < i < PX - 2 and 1 < j < PX - 2: hgt[i:i + w, j:j + w] = np.minimum(hgt[i:i + w, j:j + w], -dp * t); bright[i:i + w, j:j + w] = np.maximum(bright[i:i + w, j:j + w], .5 * t)
for k in range(230):
    r, a = 140 * math.sqrt(rng.uniform(0, 1)), rng.uniform(0, 6.28); scratch(r * math.cos(a), r * math.sin(a), rng.normal(.9, .55), rng.lognormal(2.6, .6), 1 if k % 7 else 2, rng.uniform(.010, .035), rng.normal(0, .15))
for x, y, _, q in RIVB + RIVR: stamp(tarn, x, y, q * 2.6, lambda d: np.clip(1 - (d - q) / (q * 1.5), 0, 1) ** 1.6 * .9, "max")
yy, xx = np.mgrid[0:PX, 0:PX]; rr = np.hypot((xx + .5) * mmpx - HALF, (yy + .5) * mmpx - HALF).astype(np.float32); del yy, xx
for r0, w in ((62.0, 3.2), (123.5, 3.2), (142.0, 2.4), (50.2, 2.2), (36.8, 2.0)): tarn = np.maximum(tarn, np.exp(-((rr - r0) / w) ** 2).astype(np.float32) * .85)
MAP = np.ones((PX, PX, 4), np.float32); MAP[..., 0] = np.clip(.5 + hgt * 2.0, 0, 1); MAP[..., 1] = bright; MAP[..., 2] = tarn; del hgt, bright, tarn, rr
MAPI = bpy.data.images.new("shield_map", PX, PX, float_buffer=True); MAPI.colorspace_settings.name = 'Non-Color'; MAPI.pixels.foreach_set(MAP.ravel()); MAPI.update(); MAPI.pack(); del MAP
def forged(name, col, rough, boss=False):
    g = G(name); mp = g.N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / (2 * HALF * MM),) * 3; mp.inputs["Location"].default_value = (.5, .5, 0); g.L.new(g.co, mp.inputs[0])
    t = g.N.new("ShaderNodeTexImage"); t.image = MAPI; t.extension = 'EXTEND'; t.interpolation = 'Cubic'; g.L.new(mp.outputs[0], t.inputs[0]); s = g.N.new("ShaderNodeSeparateColor"); g.L.new(t.outputs[0], s.inputs[0]); h, br, tr = s.outputs
    big, mid, fine = g.noise(17, 4, rough=.6), g.noise(75, 5, rough=.62), g.noise(1500, 3, rough=.65)
    tk = g.math('MULTIPLY', tr, g.ramp(mid, .30, .62, .35, 1.0)); blot = g.math('MULTIPLY', g.ramp(g.math('ADD', g.math('MULTIPLY', big, .55), g.math('MULTIPLY', mid, .45)), .50, .66), .55)     # old forge scale left in patches
    dark = g.math('MAXIMUM', tk, blot); oil = g.ramp(g.noise(28, 3), .38, .66)
    c = g.mix(dark, g.mix(g.math('MULTIPLY', oil, .35), lin(col), lin("#77736c")), g.mix(g.ramp(g.noise(140, 4), .35, .65), lin("#38332e"), lin("#4b3d30"))); c = g.mix(g.math('MULTIPLY', br, .8), c, lin("#c3c6c9"))
    r = g.math('ADD', g.math('ADD', rough, g.math('MULTIPLY', g.math('SUBTRACT', .5, oil), .07)), g.math('ADD', g.math('MULTIPLY', dark, .15), g.math('MULTIPLY', g.math('SUBTRACT', fine, .5), .14)))
    n = g.bump(h, 1.0, .0005, g.bump(g.noise(330, 4, rough=.6), .25, .00009, g.bump(fine, .2, .00002)))
    if boss:                                                                    # the boss was raised with a smaller hammer: overlapping little flats
        vo = g.N.new("ShaderNodeTexVoronoi"); vo.feature = 'SMOOTH_F1'; vo.inputs["Scale"].default_value = 125; vo.inputs["Smoothness"].default_value = .25; g.L.new(g.co, vo.inputs["Vector"]); d_ = vo.outputs["Distance"]; n = g.bump(g.math('MULTIPLY', d_, d_), K("BF", .4) if boss is True else .10, .0014, n)
    g.set(Metallic=1.0, Base_Color=c, Roughness=g.math('SUBTRACT', r, g.math('MULTIPLY', br, .08)), Normal=n); return g.m
FACE = forged("forged", K_col := "#8f9498", K("ROUGH", .30)); BOSSM = forged("forged_boss", "#94999d", K("ROUGH", .30) - .03, True); EDGE = forged("forged_rim", "#85898d", .32, "rim")
def brass_mat():
    g = G("brass"); s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, s.inputs[0]); foot = g.ramp(s.outputs[2], .0372, .0350); hand = g.ramp(g.noise(55, 3), .38, .68); ln = g.noise(900, 3)
    dk = g.math('MULTIPLY', foot, .65); g.set(Metallic=1.0, Base_Color=g.mix(dk, lin("#cfa04a"), lin("#5e4218")), Roughness=g.math('ADD', g.math('ADD', .22, g.math('MULTIPLY', hand, .04)), g.math('ADD', g.math('MULTIPLY', dk, .2), g.math('MULTIPLY', g.math('SUBTRACT', ln, .5), .06))), Normal=g.bump(g.noise(160, 2), .3, .00012, g.bump(ln, .15, .00002))); return g.m
BRASS = brass_mat()
def iron(name, col, rough):
    """Black forge iron: thick, uneven, worn to bare metal on its corners."""
    g = G(name); n1, n2 = g.noise(110, 5, rough=.62), g.noise(520, 4, rough=.6); wear = g.ramp(g.math('ADD', g.math('MULTIPLY', g.N.new("ShaderNodeNewGeometry").outputs["Pointiness"], 1.0), g.math('MULTIPLY', n1, .12)), .585, .63); rs = g.math('MULTIPLY', g.ramp(g.noise(34, 5, rough=.65), .56, .74), .35)
    c = g.mix(wear, g.mix(rs, g.mix(g.math('MULTIPLY', n1, .6), lin(col), lin("#3b3d3f")), lin("#4a3426")), lin("#8a8d8f"))
    g.set(Metallic=g.math('SUBTRACT', .92, g.math('MULTIPLY', rs, .6)), Base_Color=c, Roughness=g.math('ADD', g.math('SUBTRACT', rough, g.math('MULTIPLY', wear, .12)), g.math('MULTIPLY', g.math('SUBTRACT', n2, .5), .22)), Normal=g.bump(n1, .45, .0006, g.bump(n2, .3, .00012))); return g.m
IRON = iron("iron", "#26282a", .46); IRON2 = iron("iron_nut", "#303336", .38)
def leather_mat():
    g = G("leather"); a, b = g.noise(900, 4, rough=.6), g.noise(60, 4); g.set(Base_Color=g.mix(g.ramp(b, .35, .7), lin("#40281a"), lin("#6b4a30")), Roughness=g.math('ADD', .44, g.math('MULTIPLY', a, .2)), Normal=g.bump(a, .35, .00012), Specular_IOR_Level=.35); return g.m
LEATHER = leather_mat()

# ── the shield ─────────────────────────────────────────────────────────────────────────────────────────────────
root = empty("shield_root"); root.rotation_euler = Matrix(RM.tolist()).to_euler(); shield = empty("shield", parent=root)
fc = []
while len(fc) < 330:                                                          # hammer blows: an even scatter, each leaves a small flat
    p = rng.uniform(-150, 150, 2)
    if np.hypot(*p) < 150 and all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > 11.5 ** 2 for q in fc): fc.append(p)
    elif rng.random() < .0004: break
fc = np.array(fc); fo = rng.uniform(0, 14, len(fc))
def flats(x, y):
    P = np.stack([x.ravel(), y.ravel()], 1); o = np.empty(len(P))
    for i in range(0, len(P), 20000): d = ((P[i:i + 20000, None] - fc[None]) ** 2).sum(-1) + fo; o[i:i + 20000] = -9 * np.log(np.exp(-d / 9 + d.min(1, keepdims=True) / 9).sum(1)) + d.min(1)
    return (o / (2 * K("FLAT", 230))).reshape(x.shape)
def disc(name, prof, mat, seg=900, flat=0.0, wob=0.0):
    p = np.array(prof, float); a = np.linspace(0, 2 * math.pi, seg, endpoint=False); R, T = np.meshgrid(p[:, 0], a, indexing='ij'); Z = np.repeat(p[:, 1:2], seg, 1); R = R + wob * (np.sin(5 * T + 1) * .4 + np.sin(13 * T) * .25 + np.sin(31 * T + 2) * .2)
    X, Y = R * np.cos(T), R * np.sin(T)
    if flat: Z = Z + flat * (flats(X, Y) - .12)
    i = np.arange(R.size).reshape(R.shape); j = np.roll(i, -1, 1); return mesh(name, np.stack([X, Y, Z], -1), np.stack([i[:-1], i[1:], j[1:], j[:-1]], -1).reshape(-1, 4)[:, ::-1], mat, shield)
disc("plate", [(r, float(zd(r))) for r in np.linspace(34, 146, 150)], FACE, 1000, K("FLATK", .8))
disc("rim_band", band(123.5, 142.5, 2.0), FACE, 900, .5, .5); disc("flange", FLANGE, FACE, 480, .5, .35)
an = np.linspace(0, 2 * math.pi, 25); disc("rim_roll", [(BEAD[0] + BEAD[2] * math.cos(a), BEAD[1] + BEAD[2] * math.sin(a)) for a in an], EDGE, 720, .35, .35)
def round_prof(p, n=6):
    p = [Vector(q) for q in p]; p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; o = []
    for i in range(1, len(p) - 2):
        for k in range(n): t = k / n; a, b, d, e = p[i - 1:i + 3]; o.append(tuple(.5 * ((2 * b) + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t ** 3)))
    return [(max(x, .01), z) for x, z in o + [tuple(p[-2])]]
disc("boss", round_prof(BOSS), BOSSM, 240); disc("ring", RING, BRASS, 360)
def rivets(name, lst, mat):
    V, F = [], []
    for q, (x, y, z, r) in enumerate(lst):
        nr = Vector((x * 2 * SAG / RS ** 2, y * 2 * SAG / RS ** 2, 1)).normalized(); u = nr.cross(Vector((0, 1, .1))).normalized(); w = nr.cross(u); base = len(V); sq = 1 + .05 * math.sin(q * 7.1)
        for i, a in enumerate(np.linspace(0, math.pi / 2, 10)):
            for k in range(26): b = 2 * math.pi * k / 26; rad = r * math.cos(a) * (1 + .035 * math.sin(3 * b + q)); V.append(Vector((x, y, z - .5)) + (u * math.cos(b) * sq + w * math.sin(b)) * rad + nr * (r * .66 * math.sin(a) ** .9))
        i = base + np.arange(260).reshape(10, 26); j = np.roll(i, -1, 1); F += np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4).tolist()
    return mesh(name, [tuple(v) for v in V], F, mat, shield)
rivets("rivets_boss", RIVB, EDGE); rivets("rivets_rim", RIVR, EDGE)

# ── the stand: a forged fork, two pivoting jaws, a post on a heavy foot ────────────────────────────────────────
ZB = -235.0; fork = empty("fork", yaw=AZ)
def side(name, loops, x0, x1, bev, mat, parent):                               # drawn in (y, z), thick along x
    o = ext(name, loops, abs(x1 - x0) / 2, bev, mat, parent); o.rotation_euler = (0, 0, math.radians(90)); o.location.x = (x0 + x1) / 2 * MM; return o
for s in (-1, 1):
    jp = [(127, 12.6, 1.2), (153, 4.6, 2.5), (156.5, -3, 2.5), (153, -10.5, 2.5), (128, -10.5, 1.5), (128, -21, 3), (177, -21, 4), (177, 18, 6), (160, 22, 5), (127, 22, 3)]
    ext("jaw", [[(s * x, z, r) for x, z, r in jp]], 14.5, 1.6, IRON, shield)
    b = lathe("jbolt", fil([(21, .01), (21, 6.2), (24.5, 6.2), (24.5, 4.2), (27, 4.2)], .4), IRON2, shield, 'z', 40, (s * 143, 0, 0)); boxes("jhead", [(-6.2, 6.2, -6.2, 6.2, 26.5, 36)], IRON2, shield, 1.4, loc=(s * 143, 0, 0), rot=(0, 0, .5 if s < 0 else -.2))
    lathe("pin", fil([(170, 9), (188, 9)], .3), IRON2, fork, 'x', 48).scale.x = s
    arm = [(-15, -168, 3), (15, -168, 3), (13, -60, 40), (17, -12, 14), (17, 12, 9), (9, 20, 9), (-9, 20, 9), (-17, 12, 9), (-17, -12, 14), (-13, -60, 40)]; side("arm", [arm], s * 180, s * 196, 2.2, IRON, fork)
    side("nut", [[(15 * math.cos(math.pi / 3 * k + .3), 15 * math.sin(math.pi / 3 * k + .3), 1) for k in range(6)]], s * 197.5, s * 210, 1.6, IRON2, fork); lathe("washer", fil([(195.5, 17.5), (198, 17.5), (198, 9)], .5), IRON2, fork, 'x', 64).scale.x = s; lathe("stud", fil([(205, 7.6), (217, 7.6), (218.5, 6), (218.5, .01)], .6), IRON2, fork, 'x', 64).scale.x = s
cu = [(-188 * math.cos(a), 0, -158 - 34 * math.sin(a)) for a in np.linspace(0, math.pi, 15)]; tube("bow", cu, 11, IRON, fork, 20, 6)
lathe("post", fil([(ZB, 15), (-196, 15), (-190, 22), (-172, 22)], 3), IRON, fork, 'z', 64); lathe("foot", fil([(ZB, 95), (ZB + 14, 95), (ZB + 22, 80), (ZB + 27, 24), (ZB + 44, 20)], 6), IRON, fork, 'z', 96)

# the arm strap: leather, riveted behind the plate, its loose end hanging below the rim
strap = empty("strap", (K("SX", -84), K("SY", -74), -52)); strap.rotation_euler = (0, 0, math.radians(22))
def ribbon(name, pts, w, th, mat, parent, tip=False):
    p = [Vector((0, y, z)) for y, z in pts]; c = []
    q = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]
    for i in range(1, len(q) - 2):
        for k in range(10): t = k / 10; a, b, d, e = q[i - 1:i + 3]; c.append(.5 * ((2 * b) + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t ** 3))
    c.append(p[-1]); V = []; n = len(c)
    for i, o in enumerate(c):
        d = (c[min(i + 1, n - 1)] - c[max(i - 1, 0)]).normalized(); nn = Vector((0, -d.z, d.y)); e = (n - 1 - i) * (c[-1] - c[-2]).length; hw = w / 2 * (math.sqrt(max(0, 1 - (1 - min(1, e / (w * .6))) ** 2)) * .96 + .04 if tip else 1)
        for x, y in ((-1, .3), (-.94, .5), (.94, .5), (1, .3), (1, -.3), (.94, -.5), (-.94, -.5), (-1, -.3)): V.append(o + Vector((x * hw, 0, 0)) + nn * y * th)
    i = np.arange(n * 8).reshape(n, 8); j = np.roll(i, -1, 1); o = mesh(name, [tuple(v) for v in V], np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4).tolist() + [list(range(n * 8 - 8, n * 8))], mat, parent)
    s = o.modifiers.new("s", 'SUBSURF'); s.levels = s.render_levels = 1; return o
ribbon("strap_l", [(34, 26), (16, 8), (3, -18), (-1, -50), (1, -96)], 24, 3.6, LEATHER, strap, True)
bk = [(-16, -9, 3), (16, -9, 3), (16, 9, 3), (-16, 9, 3)]; bi = [(-12.6, -5.8, 1.5), (12.6, -5.8, 1.5), (12.6, 5.8, 1.5), (-12.6, 5.8, 1.5)]
b_ = ext("buckle", [bk, bi], 1.5, .8, IRON2, strap, 'xz', (0, -3.2, -30)); b_.rotation_euler = (math.radians(-3), 0, 0)
tube("prong", [(0, -5.2, -37), (0, -6.2, -30), (0, -5.0, -21)], 1.3, IRON2, strap)

# ── the balls themselves: plain polished bearing steel, a smooth dark sphere ───────────────────────────────────
def ball_mat():
    """The ball mirrors the real shield and stand, plus one smooth soft sky of its own (a gradient by mirror direction): grey above, dark at the edge."""
    g = G("ball"); sp = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.N.new("ShaderNodeTexCoord").outputs["Reflection"], sp.inputs[0]); lw = g.N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .5
    up = g.ramp(sp.outputs[2], -.10, .98, .03, 1.0); side_ = g.ramp(sp.outputs[0], .9, -.7, .22, 1.0); core = g.ramp(lw.outputs["Facing"], .88, .45)
    g.set(Metallic=1.0, Base_Color=lin("#8b9096"), Roughness=.12, Emission_Color=lin("#a9b2ba"), Emission_Strength=g.math('MULTIPLY', g.math('MULTIPLY', up, side_), g.math('MULTIPLY', core, K("BSKY", 1.25)))); g.m.cycles.emission_sampling = 'NONE'; return g.m
BALL = ball_mat(); balls = []
for i in range(len(HITS)):
    a = np.linspace(-math.pi / 2, math.pi / 2, 97); o = lathe("ball_%d" % i, [(RB * math.sin(t), max(RB * math.cos(t), 1e-4)) for t in a], BALL, seg=192); balls.append(o)

# ── the workshop, always soft ──────────────────────────────────────────────────────────────────────────────────
def soft(name, col, rough=.55, met=0.0, var=.35):
    g = G(name); n = g.noise(14, 4); g.set(Base_Color=g.mix(g.ramp(n, .35, .7), lin(col), [c * (1 - var) for c in lin(col)[:3]] + [1]), Roughness=rough, Metallic=met); return g.m
WOOD, WOODL, DKI, GREY, WALLM = soft("wood", "#33261c", .5), soft("ash", "#6b5237", .5), soft("dkiron", "#3a3d40", .38, .9), soft("tools", "#4b4f52", .36, 1.0), soft("wallm", "#2b3033", .85)
g = G("table"); wv = g.noise(1.0, 3, (60, 3.2, 60), rough=.62); du = g.ramp(g.noise(26, 3), .42, .75)
g.set(Base_Color=g.mix(g.math('MULTIPLY', du, .25), g.mix(g.ramp(wv, .3, .7), lin("#17120e"), lin("#34281e")), lin("#4a4844")), Roughness=g.math('ADD', .40, g.math('MULTIPLY', du, .2)), Specular_IOR_Level=.4)
boxes("table", [(a, a + 138, -520, 430, ZB - 50, ZB) for a in range(-840, 840, 140)], g.m, bevel=2)
YW = 2500.0                                                                    # the back wall: rough whitewashed stone, dark with smoke
rb = random.Random(3); st = []
for r_ in range(-6, 14):
    x = -2200 + rb.uniform(0, 200); z = ZB + r_ * 118
    while x < 2200: w = rb.uniform(190, 380); st.append((x, x + w - 14, YW - rb.uniform(0, 26), YW + 60, z, z + 106)); x += w
WX, WZ, WW, WH = K("WX", -455), K("WZ", 150), K("WW", 330), K("WH", 400)       # the small window
st = [s for s in st if not (s[1] > WX - WW / 2 - 10 and s[0] < WX + WW / 2 + 10 and s[5] > WZ - WH / 2 - 10 and s[4] < WZ + WH / 2 + 10)]
boxes("stones", st, WALLM, bevel=14, seg=2); g = G("mortar"); g.set(Base_Color=lin("#1e2224"), Roughness=.9)
boxes("wall", [(-2600, WX - WW / 2, YW + 20, YW + 80, -900, 2200), (WX + WW / 2, 2600, YW + 20, YW + 80, -900, 2200), (WX - WW / 2, WX + WW / 2, YW + 20, YW + 80, -900, WZ - WH / 2), (WX - WW / 2, WX + WW / 2, YW + 20, YW + 80, WZ + WH / 2, 2200)], g.m)
sk = bpy.data.materials.new("sky"); sk.use_nodes = True; N = sk.node_tree.nodes; L_ = sk.node_tree.links; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission"); tc = N.new("ShaderNodeTexCoord"); no = N.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 5; no.inputs["Detail"].default_value = 3
mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.inputs[6].default_value = (.20, .30, .36, 1); mx.inputs[7].default_value = (.55, .74, .84, 1); L_.new(tc.outputs["Object"], no.inputs[0]); L_.new(no.outputs[0], mx.inputs[0]); L_.new(mx.outputs[2], e.inputs[0]); e.inputs[1].default_value = K("SKY", .75); L_.new(e.outputs[0], N["Material Output"].inputs[0]); sk.cycles.emission_sampling = 'NONE'
boxes("sky", [(WX - WW, WX + WW, YW + 70, YW + 72, WZ - WH, WZ + WH)], sk); FR = soft("frame", "#23282a", .5)
boxes("window", [(WX - WW / 2 - 12, WX - WW / 2 + 22, YW + 4, YW + 50, WZ - WH / 2, WZ + WH / 2), (WX + WW / 2 - 22, WX + WW / 2 + 12, YW + 4, YW + 50, WZ - WH / 2, WZ + WH / 2), (WX - 11, WX + 11, YW + 10, YW + 40, WZ - WH / 2, WZ + WH / 2)] + [(WX - WW / 2, WX + WW / 2, YW + 10, YW + 40, WZ + k * WH / 3 - 10, WZ + k * WH / 3 + 10) for k in (-1.5, -.5, .5, 1.5)], FR, bevel=3)
# a bench along the wall, an anvil on its block, a leg vice
YB = 1750.0; boxes("rbench", [(-1500, 1500, YB, YW - 40, -160, -105)], WOOD, bevel=5); boxes("rfront", [(x + rb_, x + 176, YB + 60, YB + 80, -900, -165) for x in range(-1440, 1440, 180) for rb_ in (3,)], soft("plank", "#3b4a4a", .5), bevel=4)
boxes("rdraw", [(x, x + 330, YB + 40, YB + 90, -330, -185) for x in range(-1420, 1300, 360)], soft("drawer", "#43342a", .45), bevel=5); boxes("rpull", [(x + 125, x + 205, YB + 24, YB + 42, -268, -250) for x in range(-1420, 1300, 360)], GREY, bevel=4)
boxes("rlegs", [(x, x + 110, YB + 40, YB + 150, -900, -160) for x in ()] or [(-1500, -1450, YB, YB + 50, -900, -160)], WOOD, bevel=5); boxes("floor", [(-3000, 3000, 430, YW, -960, -940)], soft("floorm", "#201d1a", .8))
AN = empty("anvil", (K("ANX", -345), K("ANY", 1500), -105), K("ANA", .25))
ext("an_body", [[(-70, 0, 8), (70, 0, 8), (66, 22, 10), (30, 46, 22), (34, 78, 14), (92, 92, 6), (92, 124, 3), (-78, 124, 3), (-80, 104, 8), (-34, 78, 16), (-30, 46, 22), (-66, 22, 10)]], 34, 3, DKI, AN)
lathe("horn", [(-76, 24), (-110, 22), (-150, 14), (-178, 5), (-182, .01)], DKI, AN, 'x', 48, (0, 0, 98)); boxes("an_block", [(-120, 120, -110, 110, -900, 0)], WOOD, AN, 10)
# hand tools hanging from a rail on the wall: hammers, tongs, files
RZ = K("RZ", 225); boxes("rail", [(-250, 1500, YW - 60, YW - 34, RZ, RZ + 34)], WOODL, bevel=3)
def hammer(x, L, hw, hh, tilt=0.0, ball=True):
    e = empty("ham", (x, YW - 86, RZ + 40)); e.rotation_euler = (0, tilt, 0); tube("hh", [(0, 0, hh * .4), (0, 0, -L * .3), (0, 0, -L * .7), (0, 0, -L)], 11, WOODL, e, 12, 4)
    lathe("hd", fil([(-hw * .55, .01), (-hw * .55, hh * .5), (-hw * .2, hh * .42), (hw * .1, hh * .36), (hw * .25, hh * .46), (hw * .6, hh * .3 if ball else hh * .5), (hw * .62, .01)], 4), GREY, e, 'x', 40)
def tongs(x, L):
    e = empty("tong", (x, YW - 80, RZ + 20))
    for s in (-1, 1): tube("tg", [(s * 6, 0, 30), (s * 16, 0, 0), (s * 10, 0, -L * .15), (-s * 4, 0, -L * .24), (-s * 22, 0, -L * .5), (-s * 26, 0, -L)], 7.5, DKI, e, 12, 6)
    lathe("tp", [(-14, .01), (-14, 13), (14, 13), (14, .01)], DKI, e, 'y', 24, (0, 0, -L * .2))
hammer(-150, 330, 120, 52); hammer(20, 300, 100, 42, 0, False); tongs(170, 440); tongs(290, 400); hammer(430, 350, 130, 60); hammer(580, 300, 96, 40, 0, False); tongs(720, 430)
for k, x in enumerate((830, 890, 950)): boxes("file", [(x - 12, x + 12, YW - 80, YW - 72, RZ - 270 + 20 * k, RZ - 20)], GREY, bevel=2); lathe("fh", fil([(RZ - 30, 6), (RZ - 20, 14), (RZ + 40, 17), (RZ + 62, 11), (RZ + 62, .01)], 5), WOODL, None, 'z', 24, (x, YW - 76, 0))
# plates waiting on the bench, a pot of quenching oil, a tin
lathe("pot", fil([(-105, 70), (20, 82), (24, 88), (30, 86), (30, 76)], 5), DKI, None, 'z', 64, (330, 1900, 0)); lathe("tin", fil([(-105, .01), (-105, 44), (0, 44), (0, 40), (18, 26), (34, 26), (34, .01)], 3), soft("tinm", "#4b5a52", .4, .3), None, 'z', 48, (560, 1960, 0))
# the lamp: an enamel shade on a cord, a clear glass bulb with its filament
LP = Vector((K("LX", 385), K("LY", 1350), K("LZ", 120))); lmp = empty("lamp", LP); lmp.rotation_euler = (math.radians(12), math.radians(8), 0); lmp.scale = (K("LS", 1.35),) * 3
lathe("shade", fil([(66, 12), (60, 20), (34, 30), (4, 66), (1, 68)], 3), soft("shadem", "#22332f", .35), lmp); g = G("enamel"); g.set(Base_Color=lin("#6a675c"), Roughness=.40); lathe("shade_in", [(1.5, 67), (5, 64), (33, 28.6), (56, 19)], g.m, lmp)
lathe("socket", fil([(60, .01), (60, 14), (28, 14), (25, 11), (24, .01)], 1), soft("socketm", "#17181a", .5), lmp)
lathe("bulb", [(-34 + 21 * (1 - math.cos(a)), 21 * math.sin(a) + .01) for a in np.linspace(0, 2.15, 22)] + [(10, 12.5), (18, 11), (25, 10.6)], glass_mat(), lmp)
tube("coil", [(-10, 0, 4), (-8, 0, -14), (-5, 1.5, 2), (-2.5, -1.5, -15), (0, 1.5, 2), (2.5, -1.5, -15), (5, 1.5, 2), (8, 0, -14), (10, 0, 4)], 1.0, emit("filament", (1.0, .50, .18, 1), K("FIL", 14)), lmp); tube("stemg", [(0, 0, 25), (0, 0, 6)], 2.4, soft("mount", "#5d5a55", .3), lmp)
tube("cord", [LP + Vector((-10, 12, 100)), LP + Vector((-14, 16, 400)), LP + Vector((-16, 20, 1500))], 4, plain("cordm", "#0e0f10", .5), sub=4)
pl = bpy.data.lights.new("bulb_l", 'POINT'); pl.color = (1.0, .62, .32); pl.energy = K("BULB", 3.0); pl.shadow_soft_size = .03; po_ = link(bpy.data.objects.new("bulb_l", pl)); po_.location = (LP + Vector((0, 0, -20))) * MM; po_.visible_camera = False; po_.visible_glossy = False

# ── light ──────────────────────────────────────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx * MM; l.size_y = sy * MM; l.specular_factor = spec
    o = bpy.data.objects.new(name, l); link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
area("key", (1.0, .86, .68), K("KEY", 16), 520, 170, (780, 260, 720), (0, 0, 10))
area("win", (.66, .84, 1.0), K("WIN", 20), 300, 520, (-760, 760, 640), (0, 0, 10))
area("front", (1.0, .90, .76), K("FRONT", 3), 500, 300, (500, -900, 420), (0, 0, 0))
area("low", (.78, .89, 1.0), K("LOWL", 6), 200, 420, (-560, -560, 40), (-60, 0, -30))
bl = area("balls", (.96, .98, 1.0), K("BALLS", 14), K("BSZ", 420), K("BSZ", 420), (-430, -640, 760), (0, 0, 20))      # one lamp for the balls only: one clean highlight on each
cb = bpy.data.collections.new("balls_rx"); bl.light_linking.receiver_collection = cb
for o in balls: cb.objects.link(o)
area("room", (.72, .86, 1.0), K("ROOM", 60), 1500, 500, (-300, 1300, 1300), (100, 2300, 0))
nb = bpy.data.collections.new("not_balls")                                     # the room's lamps do not mirror in the balls: seven bright patches on one small sphere, smeared by its flight, looked like crumpled foil
for o in balls: nb.objects.link(o)
for q in nb.collection_objects: q.light_linking.link_state = 'EXCLUDE'
for n_ in ("key", "win", "front", "low", "room", "bulb_l"): bpy.data.objects[n_].light_linking.receiver_collection = nb
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.010, .013, .016, 1.0)

# ── motion and camera ──────────────────────────────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.lens = K("LENS", 85); cam.sensor_width = 36; cam.clip_start = .02
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = K("FSTOP", 5.6); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = link(bpy.data.objects.new("cam", cam)); sc.camera = co
AIM = Vector((K("AX", 6), 0, K("AZZ", 6))); FOC = Vector(RM @ np.array((K("FX", -20), K("FY", -30), 34))); EL0, DIST = math.radians(K("ELE", 4)), K("DIST", 1140)
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; a = math.radians(1.5) * math.cos(p); e = EL0 + math.radians(.5) * math.sin(p); d = DIST - 14 * math.sin(p)
    loc = AIM + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d; ax = (AIM - loc).normalized()
    return loc * MM, ax.to_track_quat('-Z', 'Y').to_euler(), (FOC - loc).dot(ax) * MM
prev = None
for f in range(-4, NF + 7):                                                 # past both ends, so the curves' end handles never reach a rendered frame
    loc, r_, fd = cam_at(f)
    if prev: r_.make_compatible(prev)
    prev = r_.copy(); co.location = loc; co.rotation_euler = r_; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
def linear(o):
    act = o.animation_data.action
    for fcu in act.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves:
        for k_ in fcu.keyframe_points: k_.interpolation = 'LINEAR'
for i, o in enumerate(balls):                                                  # a key on every half frame and one at every contact, so the blur bends at the bounce and never cuts the corner
    w0 = (HITS[i][0] - WRAP - .5 - 1) % NF + 1                                     # its jump back to the top: between frames, far outside the picture, while no shutter is open
    ks = sorted(set([f for f in np.arange(0, NF + 2.01, .5).tolist() if abs((f - w0 + NF / 2) % NF - NF / 2 - .5) > .01] + [w0 + .3 + k * NF for k in (-1, 0, 1)] + [w0 + .7 + k * NF for k in (-1, 0, 1)] + [h[0] for h in CH[i][1] if h[0] < NF]))
    for f in ks:
        if 0 <= f <= NF + 2: o.location = Vector(ball_at(i, f)) * MM; o.keyframe_insert("location", frame=f)
    linear(o)
for f in np.arange(0, NF + 2.01, .5):
    a, z = shiver((f - 1) % NF + 1); shield.rotation_euler = (a, 0, 0); shield.location = (0, 0, z * MM); shield.keyframe_insert("rotation_euler", frame=f); shield.keyframe_insert("location", frame=f)
    strap.rotation_euler = (shiver((f - 7) % NF + 1)[0] * 2.2, 0, math.radians(22)); strap.keyframe_insert("rotation_euler", frame=f)
linear(shield); linear(strap)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False         # must stay off: kept data once lit moving parts wrongly in every frame but the first of a run
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02; cy.adaptive_min_samples = min(A.samples, 24)
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 4; cy.transparent_max_bounces = 6
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.seed = A.seed; cy.use_light_tree = False
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.4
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
