"""cracked-encryption-key, Blender Cycles: a machined brass key with a fatigue crack across its shank, turned to and fro in a small steel fixture.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame:
  the fixture rolls the key about its own long axis, once each way per loop, resting softly at both ends;
  the camera drifts on one closed ellipse.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale: every number below is in millimetres (MM turns it into metres). The key: 121 mm long, shank 13 mm, bit 24 x 24 mm.
The crack is geometry: the shank's mesh is sheared along the crack's path, so its two edges are clean, its walls are rough and one lip stands proud.
The bit is a plain irregular grid of square cuts. No letter, digit, code or logo anywhere. The key is the only gold thing.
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
def brass_mat():
    """One even tone; tarnish only where parts meet and beside the crack; inside the crack the broken metal is dark, dull and grainy."""
    g = G("brass"); s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, s.inputs[0]); x = s.outputs[0]
    rad = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', s.outputs[1], s.outputs[1]), g.math('MULTIPLY', s.outputs[2], s.outputs[2])))
    bit = g.math('MULTIPLY', g.ramp(x, .0252, .0256), g.ramp(x, .0496, .0492)); near = g.math('MULTIPLY', bit, g.ramp(rad, .0098, .0066))      # where bit and shank were joined
    joint = g.math('MAXIMUM', near, g.math('MAXIMUM', g.attr("tarn"), g.math('MULTIPLY', g.ramp(x, -.0238, -.0262), g.ramp(x, -.0300, -.0272))))
    dk = g.math('MULTIPLY', joint, g.ramp(g.noise(420, 4), .25, .7, .35, .75)); ins = g.attr("ins")
    turned = g.math('MULTIPLY', g.ramp(x, -.0240, -.0236), g.math('SUBTRACT', 1.0, g.math('MULTIPLY', bit, g.ramp(rad, .0067, .0070))))              # lathe rings on the round parts only; the flats are lapped, with a fine even grain
    ln = g.math('ADD', .5, g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', g.noise(1.0, 2, (5200, 90, 90)), .5), turned), g.math('MULTIPLY', g.math('SUBTRACT', g.noise(2300, 2), .5), g.math('SUBTRACT', .25, g.math('MULTIPLY', turned, .25))))); hand = g.ramp(g.noise(60, 3), .38, .68)
    sc_ = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (230, 6500, 4300)), .665, .70), g.ramp(g.noise(70, 2), .42, .60)); gr = g.noise(2600, 4, rough=.7)
    col = g.mix(dk, lin("#cfa04a"), lin("#5e4218")); inner = g.mix(g.ramp(gr, .35, .7), lin("#36261a"), lin("#8a6a42")); inner = g.mix(g.ramp(g.attr("deep"), .36, .75), inner, lin("#0a0502"))
    r = g.math('ADD', g.math('ADD', .18, g.math('MULTIPLY', hand, .03)), g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', ln, .5), .10), g.math('MULTIPLY', dk, .22)))
    n = g.bump(gr, .9, .00016); f = g.bump(sc_, .26, -.00002, g.bump(ln, .16, .00002))
    mx = g.N.new("ShaderNodeMix"); mx.data_type = 'VECTOR'; g.put(mx.inputs[0], ins); g.put(mx.inputs[4], f); g.put(mx.inputs[5], n)
    g.set(Metallic=1.0, Base_Color=g.mix(ins, col, inner), Roughness=g.math('ADD', r, g.math('MULTIPLY', ins, .16)), Normal=mx.outputs[1]); return g.m
BRASS = brass_mat()
STEEL = steel("steel", "#8d9297", 0.32, (1, 0.02, 1)); TURNED = steel("turned", "#a4a9ae", 0.26, (1, 0.03, 0.03), stain=0.2)
BLUED = steel("blued", "#3b3e43", 0.36, (0.03, 1, 1), stain=0.3); GAUGE = steel("gauge", "#6d7378", 0.24, (0.02, 1, 1), stain=0.1)
CAST = cast("cast", "#23292c"); RUBBER = plain("rubber", "#121314", 0.62, grain=0.00006); BLACK = plain("black", "#08090a", 0.5); CABLE = plain("cable", "#121315", 0.45)
DIAL = plain("dial", "#0b0c0e", 0.75, var=0.03); INK = plain("ink", "#6f6d66", 0.6, var=0.02); MARK = plain("mark", "#0b0c0d", 0.6)

# ── the key: its long axis is x, z = 0 at the shank's centre; bow on the left, bit hanging on the right ────────
R0 = 6.5; XC = 9.5; key = empty("key"); rng = np.random.default_rng(int(os.environ.get("CSEED", 5)))
def jag(s, step, amp):
    """A broken line through random knots, about `step` mm apart."""
    k = np.cumsum(step * rng.uniform(.45, 1.6, int(60 / step) + 9)) - 34; return np.interp(s, k, rng.uniform(-amp, amp, len(k)))
def shank():
    """The surface follows the crack: rows of the mesh run parallel to it, so both edges stay clean at any size."""
    nt = 1100; t = np.linspace(-math.pi, math.pi, nt, endpoint=False); s = R0 * t           # t = 0 looks at the lens, positive is up
    end = np.clip((1.80 - np.abs(t + .02)) / .9, 0, 1) ** .7                                 # the crack closes about 100 degrees round, each way
    path = 5.4 * np.sin(t) + (jag(s, 2.4, 1.45) + jag(s, .8, .30) + jag(s, .28, .09)) * np.clip((2.6 - np.abs(t)) / .6, 0, 1)
    W = K("CW", 1.2); wl = end * W * np.clip(.80 + jag(s, 1.5, .30) + jag(s, .3, .16), .2, 2); wr = end * W * np.clip(.75 + jag(s, 1.2, .30) + jag(s, .25, .16), .2, 2)
    out = np.concatenate([[0, .025, .06, .11], np.arange(.17, 4.6, .065), np.linspace(4.7, 20, 60)]); q = np.linspace(-1, 1, 27)[1:-1]
    rows = [('l', o) for o in out[::-1]] + [('q', v) for v in q] + [('r', o) for o in out]; X, R, I, D, T = [], [], [], [], []
    fall = lambda u: 1 - np.clip(np.abs(u) / 13.0, 0, 1) ** 2 * (3 - 2 * np.clip(np.abs(u) / 13.0, 0, 1))
    chip = np.clip(jag(s, .9, 1.0) - .45, 0, 1) * end; chip2 = np.clip(jag(s, 1.1, 1.0) - .5, 0, 1) * end
    for k, o in rows:
        if k == 'q':
            u = np.where(o < 0, o * wl, o * wr); g_ = rng.normal(0, 1, nt); g_ = np.convolve(np.r_[g_[-4:], g_, g_[:4]], np.ones(5) / 5, 'same')[4:-4]
            a = np.where(o < -.10, .40 * np.clip((o + 1) / .90, 0, 1) ** .8, .40 + .60 * np.clip((o + .10) / .25, 0, 1)); b = np.clip((1 - o) / .25, 0, 1); dp = np.minimum(a, b)             # one broken face slopes and can be seen, the other drops steeply
            r = R0 - dp * 2.6 * end + .20 * g_ * end * dp + np.where(o > .6, .34 * end, 0) * (1 - b) ; ins = np.full(nt, 1.0) * np.clip(end * 6, 0, 1) * min(1, (o + 1) * 12); d = dp * np.clip(end * 1.5, 0, 1); tn = ins * 0
        else:
            sg = -1 if k == 'l' else 1; u = sg * (o + (wl if k == 'l' else wr)); lip = (.34 if k == 'r' else -.10) * end * math.exp(-o / 3.2)
            r = R0 + lip - (chip if k == 'l' else chip2) * .42 * math.exp(-(o / .32) ** 2); ins = np.clip((chip if k == 'l' else chip2) * 2.2, 0, .8) * math.exp(-(o / .30) ** 4) * .8; d = ins * 0; tn = end * .75 * math.exp(-o / .35)
            for t0, side, du, dt, L in ((.34, 'r', 1.0, .55, 3.1), (-.62, 'l', 1.0, -.75, 2.6), (-.12, 'r', 1.0, -.9, 1.5)):       # hairline branches
                if side == k and o < L:
                    c = R0 * t0 + dt * o + .22 * math.sin(o * 5.1 + t0 * 9) + .12 * math.sin(o * 13.0); w = .13 * (1 - o / L) ** .6; h = np.clip(1 - np.abs(s - c) / max(w, .03), 0, 1)
                    r = r - .5 * h; ins = np.maximum(ins, np.clip(h * 2.5, 0, 1)); d = np.maximum(d, h * .8)
        X.append(XC + u + path * fall(u)); R.append(r); I.append(ins); D.append(d); T.append(tn)
    X, R, I, D, T = (np.array(a) for a in (X, R, I, D, T)); X = np.clip(X, -14, 25.4)
    P = np.stack([X, -R * np.cos(t), R * np.sin(t)], -1); i = np.arange(P.shape[0] * nt).reshape(-1, nt); j = np.roll(i, -1, 1)
    return mesh("shank", P, np.stack([i[:-1], i[1:], j[1:], j[:-1]], -1).reshape(-1, 4), BRASS, key, attrs={"ins": I, "deep": D, "tarn": T})
shank()
lathe("neck", fil([(-31.5, .01), (-31.5, 5.6), (-28.4, 5.6), (-28.4, 8.6), (-25.4, 8.6), (-25.4, 7.2), (-23.6, 7.2), (-23.6, R0), (-12.5, R0)], .75), BRASS, key, 'x', 160)
lathe("collar", fil([(24.2, R0 - .4), (24.2, 8.1), (27.2, 8.1), (27.2, R0), (49.4, R0), (49.4, 7.3), (51.6, 7.3), (51.6, 5.2), (56.2, 5.2), (56.2, 2.2), (53, .01)], .7), BRASS, key, 'x', 160)
# the bow: a thick turned ring with a shallow groove in each face, rounded everywhere
BX, RO, RI, HT = -47.0, 18.6, 10.8, 3.7
half = [(HT, RI), (HT, RI + 2.0), (HT - .55, RI + 2.5), (HT - .55, RO - 2.5), (HT, RO - 2.0), (HT, RO)]; sec = half + [(-a, b) for a, b in half[::-1]]; mid = (0, RI)
o = lathe("bow", fil([mid] + sec + [mid], 1.35, 8), BRASS, key, 'y', 220); o.data.transform(Matrix.Translation((BX * MM, 0, 0)))
# the bit: squares milled into, or right through, a thick plate
CELL, NX_, NZ_ = 2.62, 9, 9; BX0, TOP = 26.3, -5.2; LAY = [-2.9, -1.0, 1.0, 2.9]
PAT = ["000000000", "020022012", "021011010", "010001022", "022202221", "010100020", "020221000", "000022012", "202012002"]     # row by row from the shank down: 0 full, 1 milled from both faces, 2 cut right through
def bit():
    """Voxels -> hull -> rounded edges. The pattern was searched so that every part hangs together and none meets another only at a corner."""
    a = np.array([[int(c) for c in q] for q in PAT]).T; V = np.zeros((NX_ + 2, 5, NZ_ + 2), bool)
    V[1:-1, 2, 1:-1] = a < 2; V[1:-1, 1, 1:-1] = V[1:-1, 3, 1:-1] = a == 0
    vi, P, F = {}, [], []
    def vt(i, l, k):
        if (i, l, k) not in vi: vi[(i, l, k)] = len(P); P.append((BX0 + i * CELL, LAY[l], TOP - k * CELL))
        return vi[(i, l, k)]
    for i in range(NX_):
        for l in range(3):
            for k in range(NZ_):
                if not V[i + 1, l + 1, k + 1]: continue
                c = lambda x, y, z: vt(i + x, l + y, k + z)
                for d, qd in (((1, 0, 0), [(1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0)]), ((-1, 0, 0), [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)]), ((0, 1, 0), [(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)]),
                              ((0, -1, 0), [(0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0)]), ((0, 0, 1), [(0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1)]), ((0, 0, -1), [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)])):
                    if not V[i + 1 + d[0], l + 1 + d[1], k + 1 + d[2]]: F.append([c(*q) for q in qd])
    o = mesh("bit", P, F, BRASS, key)
    import bmesh
    b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data); b.free()
    m = o.modifiers.new("bevel", 'BEVEL'); m.width = .30 * MM; m.segments = 4; m.limit_method = 'ANGLE'; m.angle_limit = math.radians(40); m.harden_normals = True
bit()

# ── the fixture: a rolling head round the shank, a dead centre in the tip, both on one dark base ───────────────
ZB = -56.0; ZP = -44.0                                                         # the bench top; the base's top
def capscrew(x, y, z, r=3.4, axis='z', parent=None):
    s = lathe("cap", fil([(0, r), (3.2, r), (3.2, r * .56), (1.2, r * .56), (1.2, .01)], .35), BLUED, parent, axis, 48, (x, y, z)); return s
boxes("base", [(-36, 128, -25, 27, ZB + 2, ZP)], BLUED, bevel=1.6); boxes("base_feet", [(x, x + 16, y, y + 12, ZB, ZB + 2.4) for x in (-30, 108) for y in (-22, 12)], RUBBER)
boxes("rail", [(-6, 126, -8, 8, ZP - .5, ZP + 1)], BLUED, bevel=.8)
circ = lambda r, n=28: [(r / math.cos(math.pi / n) * math.cos(2 * math.pi * k / n), r / math.cos(math.pi / n) * math.sin(2 * math.pi * k / n), r * .97) for k in range(n)]
RB = 11.6; top = [(17.4 * math.cos(a), 17.4 * math.sin(a), 8 if 0 < k < 8 else 6) for k, a in enumerate(np.linspace(math.radians(-8), math.radians(188), 9))]
hd = ext("head", [[(-23, ZP, 1), (23, ZP, 1), (23, ZP + 9, 2.5), (17.4, ZP + 14, 5)] + top + [(-17.4, ZP + 14, 5), (-23, ZP + 9, 2.5)], circ(RB)], 4.6, 1.1, BLUED, None, 'xz', (0, 0, 0)); hd.rotation_euler = (0, 0, math.radians(90)); hd.location.x = -18.2 * MM
lathe("pinch", fil([(-17.0, 4.6), (-18.6, 4.6), (-18.6, 3.5), (-22.4, 3.5), (-22.4, 1.9), (-20.2, 1.9), (-20.2, .01)], .35), BLUED, None, 'y', 48, (-18.2, 0, -22))         # the screw that pinches the head
rot = empty("rotor")
lathe("rotor", fil([(-23.2, R0 + .1), (-23.2, RB - .5), (-13.4, RB - .5), (-13.4, 13.6), (-7.4, 13.6), (-6.4, 12.6), (-6.4, 9.2), (-4.8, 8.4), (-4.8, R0 + .05)], .55), TURNED, rot, 'x', 200)
v, f = [], []
for k in range(72):                                                            # engraved ticks round the rim: plain strokes, every sixth longer
    a = 2 * math.pi * k / 72; L = 4.3 if k % 6 == 0 else 2.5; hw = .20; n = len(v); rr = 13.64
    for x, d in ((-13.0, -hw), (-13.0 + L, -hw), (-13.0 + L, hw), (-13.0, hw)): v.append((x, -rr * math.cos(a) - d * math.sin(a), rr * math.sin(a) - d * math.cos(a)))
    f.append((n, n + 1, n + 2, n + 3))
mesh("ticks", v, f, MARK, rot, smooth=False)
for k in range(3):
    a = 2 * math.pi * k / 3 + .5; lathe("grub", fil([(-6.5, 1.5), (-5.95, 1.5), (-5.95, .8), (-7, .8), (-7, .01)], .12), BLUED, rot, 'x', 32, (0, 10.9 * math.cos(a), 10.9 * math.sin(a)))
# tailstock: its hardened point sits in the hole drilled in the key's tip
lathe("centre", fil([(53.4, .05), (59.6, 3.7), (62.5, 3.7), (62.5, 5.6), (72, 5.6)], .3), GAUGE, axis='x', seg=128)
lathe("quill", fil([(66, 5.6), (66, 8.2), (96, 8.2)], .8), TURNED, axis='x', seg=128)
tl = ext("tail", [[(-16, ZP + 3.5, 1), (16, ZP + 3.5, 1), (16, ZP + 14, 3), (13, ZP + 20, 6), (13, 6, 9), (6, 13.4, 8), (-6, 13.4, 8), (-13, 6, 9), (-13, ZP + 20, 6), (-16, ZP + 14, 3)]], 10, 1.3, CAST); tl.rotation_euler = (0, 0, math.radians(90)); tl.location.x = 82 * MM
lathe("tlock", dens(fil([(13, .01), (13, 13), (16, 3.2), (16, 6.2), (26, 6.2), (26, .01)][1:], .8), .4), BLUED, None, 'z', 200, (82, 0, -.5), mod=knurl(30, 17, 25, .5, 2.2))
tube("lead", [(-18, 21, ZP + 6), (-24, 40, ZP - 2), (-52, 66, ZB + 4), (-120, 90, ZB + 3), (-220, 60, ZB + 3)], 2.6, CABLE)

# ── the bench: dark oiled wood, scratched, dull with dust ──────────────────────────────────────────────────────
g = G("bench"); wv = g.noise(1.0, 3, (3.2, 60, 60), rough=.62); du = g.ramp(g.noise(26, 3), .42, .75)          # kept simple: it is never in focus
g.set(Base_Color=g.mix(g.math('MULTIPLY', du, .22), g.mix(g.ramp(wv, .3, .7), lin("#191410"), lin("#352a22")), lin("#4a4844")), Specular_IOR_Level=.4, Roughness=g.math('ADD', .38, g.math('MULTIPLY', du, .22))); BENCH = g.m
boxes("bench", [(-900, 900, a, a + 118.6, ZB - 40, ZB) for a in (-360, -240, -120, 0, 120, 240)], BENCH, bevel=1.2)

# ── behind the key, always soft ────────────────────────────────────────────────────────────────────────────────
def soft(name, col, rough=.55, met=0.0):
    g = G(name); g.set(Base_Color=lin(col), Roughness=rough, Metallic=met); return g.m
# gauge blocks, wrung together in two stacks
def blocks(x, y, yaw, hs, w=30, d=9):
    e = empty("blocks", (x, y, 0), yaw); z = ZB
    for h in hs: boxes("gb", [(-w / 2, w / 2, -d / 2, d / 2, z, z + h - .08)], GAUGE, e, .35); z += h
blocks(14, 92, .35, (14, 7, 4), 28); blocks(40, 112, -.1, (20, 10, 5, 3), 28)
# a dial test gauge standing on its own post
DG = empty("dgauge", (K("DGX", -46), 170, K("DGZ", 20)), math.radians(14)); DR = 23.0
lathe("dcase", fil([(9, .01), (9, DR - 3), (6, DR), (-9, DR), (-9, DR + 1.6), (-13.5, DR + 1.6), (-14.6, DR - .8), (-11, DR - 2.4)], 1.4), CAST, DG, 'y'); lathe("dface", [(-10.6, .01), (-10.6, DR - 1.6)], DIAL, DG, 'y')
v, f = [], []
for k in range(40):
    a = 2 * math.pi * k / 40; r1 = DR - 3.4; r0_ = r1 - (4.6 if k % 5 == 0 else 2.6); w = .42 if k % 5 == 0 else .22; c, s = math.cos(a), math.sin(a); n = len(v)
    v += [(c * r - s * q, -10.8, s * r + c * q) for r, q in ((r0_, -w), (r1, -w), (r1, w), (r0_, w))]; f.append((n, n + 1, n + 2, n + 3))
mesh("dticks", v, f, INK, DG, smooth=False); mesh("dhand", [(-5, -11.6, 0), (0, -11.6, -.9), (13, -11.6, 9.5), (0, -11.6, .9)], [(0, 1, 2, 3)], INK, DG, smooth=False)
lathe("dstem", fil([(-DR + 1, 3.6), (-DR - 17, 3.6), (-DR - 17, 2.0), (-DR - 34, 2.0), (-DR - 37, .01)], .4), TURNED, DG)
lathe("dpost", [(ZB, 6), (120, 6)], TURNED, None, 'z', 48, (K("DGX", -46) + 6, 196, 0)); boxes("dclamp", [(-9, 9, 6, 34, -7, 7)], CAST, DG, 2); lathe("dfoot", fil([(ZB, .01), (ZB, 26), (ZB + 14, 26), (ZB + 18, 20), (ZB + 18, .01)], 2), CAST, None, 'z', 96, (K("DGX", -46) + 6, 196, 0))
# the jeweller's magnifier: a real glass lens in a steel ring on a jointed arm
MG = empty("loupe", (K("MX", 37), K("MY", 118), K("MZ", 15))); MG.scale = (.78,) * 3; MG.rotation_euler = (math.radians(8), 0, math.radians(-24)); LR = 31.0
bulge = lambda s, y0: [(s * (y0 + K("BULGE", 2.4) * (1 - (r / LR) ** 2)), max(r, .01)) for r in np.linspace(LR, 0, 22)]
gm = G("lens"); gm.set(Base_Color=(.94, .98, .97, 1), Roughness=0.0, IOR=1.5, Transmission_Weight=1.0); lathe("lens", bulge(-1, 1.6)[::-1] + bulge(1, 1.6), gm.m, MG, 'y', 128)
lathe("lring", fil([(-5, LR - .8), (-5, LR + 3.6), (5, LR + 3.6), (5, LR - .8), (-5, LR - .8)], 1.1), BLUED, MG, 'y', 160)
lathe("lneck", fil([(LR + 3, 3.2), (LR + 14, 3.2), (LR + 14, 6), (LR + 26, 6), (LR + 26, .01)], .8), TURNED, MG)
tube("larm2", [(0, 0, LR + 20), (26, 24, LR + 40), (70, 46, LR + 26), (110, 60, -60), (112, 62, -110)], 3.6, TURNED, MG)
# the bench lamp: an enamel shade, a clear bulb with its filament
LP = Vector((K("LX", -218), K("LY", 380), K("LZ", 32))); lmp = empty("lamp", LP); lmp.rotation_euler = (math.radians(-38), math.radians(24), 0)
lathe("shade", fil([(60, 12), (56, 22), (18, 36), (-26, 62), (-28, 62)], 3), soft("shadem", "#1f2c2a", .4), lmp)
g = G("enamel"); g.set(Base_Color=lin("#57564e"), Roughness=.42); lathe("shade_in", [(-28, 62), (-26, 60.6), (18, 34), (52, 21)], g.m, lmp)
lathe("socket", fil([(54, .01), (54, 15), (26, 15), (24, 11), (24, .01)], 1), soft("socketm", "#1a1b1c", .5), lmp)
bp = [(-34 + 21 * (1 - math.cos(a)), 21 * math.sin(a) + .01) for a in np.linspace(0, 2.15, 22)] + [(10, 12.5), (18, 11), (25, 10.6)]; lathe("bulb", bp, glass_mat(), lmp)
FIL = emit("filament", (1.0, .50, .18, 1), K("FIL", 5)); tube("coil", [(-3.5, 0, -8), (-2.4, 1.2, -10.5), (-1.2, -1.2, -8), (0, 1.2, -10.5), (1.2, -1.2, -8), (2.4, 1.2, -10.5), (3.5, 0, -8)], .8, FIL, lmp); tube("stemg", [(0, 0, 25), (0, 0, 8)], 2.4, soft("mount", "#5d5a55", .3), lmp)
pl = bpy.data.lights.new("bulb_l", 'POINT'); pl.color = (1.0, .62, .32); pl.energy = K("BULB", .14); pl.shadow_soft_size = .012; po_ = link(bpy.data.objects.new("bulb_l", pl), lmp); po_.location = (0, 0, -.010); po_.visible_camera = False; po_.visible_glossy = False
tube("lmp_arm", [LP + Vector((14, 18, 52)), LP + Vector((-20, 40, 100)), LP + Vector((-120, 60, 60)), LP + Vector((-170, 80, -120))], 5, soft("armm", "#4c5357", .4, .7), sub=5)
# a chest of small parts drawers against the wall
DY = 470.0; bk = empty("chest", (0, 0, 0), math.radians(12)); cm, dm, pm, tm = soft("chestm", "#1d2729", .5), soft("drawer", "#334447", .48), soft("pull", "#8c9196", .34, 1.0), soft("card", "#6d695e", .7)
boxes("chest", [(-620, 620, DY + 10, DY + 200, ZB, 420)], cm, bk, 2); boxes("wall", [(-1500, 1500, DY + 230, DY + 250, -400, 900)], soft("wallm", "#1b2326", .8), bk)
dr, pu, cd = [], [], []; rb = random.Random(4)
for i in range(-7, 8):
    for k in range(6):
        x, z = i * 82.0, ZB + 8 + k * 62.0; o_ = rb.choice((0, 0, 0, 5, 14)); dr.append((x - 38, x + 38, DY - o_, DY + 60, z, z + 56)); pu.append((x - 13, x + 13, DY - 11 - o_, DY - o_ + 1, z + 14, z + 21)); cd.append((x - 17, x + 17, DY - 1.2 - o_, DY - o_, z + 31, z + 44))
boxes("drawers", dr, dm, bk, 1.5); boxes("pulls", pu, pm, bk, 2.5); boxes("cards", cd, tm, bk)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx * MM; l.size_y = sy * MM; l.specular_factor = spec
    o = bpy.data.objects.new(name, l); link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
lk = area("key", (1.0, .84, .63), K("KEY", 3.4), 260, 55, (-90, -200, 270), (5, 0, 0))                       # a long warm lamp above: its streak runs along the shank
lf = area("flats", (1.0, .86, .66), K("FLATS", .85), 300, 230, (-70, -190, 260), (5, 0, 0))              # the flat bow and bit get a broader, much softer lamp in the same place, or they would mirror the first as a white flash
def link_only(lamp, names, state):
    c = bpy.data.collections.new(lamp.name + "_rx")
    for n in names: c.objects.link(bpy.data.objects[n])
    for q in c.collection_objects: q.light_linking.link_state = state
    lamp.light_linking.receiver_collection = c
link_only(lk, ("bow", "bit"), 'EXCLUDE'); link_only(lf, ("bow", "bit"), 'INCLUDE')
gl = area("glint", (1.0, .82, .58), K("GLINT", 7), 60, 40, (235, -215, 75), (9, -5, 0), 1.0)           # from the right, along the key: the smooth shank does not mirror it to the lens, the sloping broken face inside the crack does
link_only(gl, ("shank",), 'INCLUDE')
area("front", (1.0, .91, .78), K("FRONT", .24), 420, 200, (60, -430, 60), (0, 0, 0))                    # what the flat faces mirror half way
area("low", (1.0, .89, .74), K("LOW", .22), 300, 70, (20, -170, -30), (5, 0, -5))                      # and when they look down at the bench
area("rim", (.74, .88, 1.0), K("RIM", 2.6), 90, 260, (230, 190, 210), (10, 0, 0))
area("back_l", (.66, .84, 1.0), K("BKL", 3.0), 900, 160, (160, 250, 620), (0, 480, 60))
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.010, .013, .016, 1.0)

# ── motion and camera ────────────────────────────────────────────────────────
SWING, MID = math.radians(K("SWING", 35)), math.radians(K("MID", 9))            # MID: where the flat faces look straight at the lens' height
def roll(f):
    """Degrees of roll: over and back once a loop, easing into a short rest at both ends."""
    p = 2 * math.pi * (f - 1) / NF; return -(MID + SWING * math.sin(math.pi / 2 * math.sin(p)))
cam = bpy.data.cameras.new("cam"); cam.lens = K("LENS", 90); cam.sensor_width = 36; cam.clip_start = .02
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = K("FSTOP", 8); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = link(bpy.data.objects.new("cam", cam)); sc.camera = co
AIM = Vector((K("AX", 2), 0, K("AZ", -4))); FOC = Vector((XC, -5.5, 1)); AZ0, EL0, DIST = math.radians(K("AZI", 16)), math.radians(K("ELE", 5)), K("DIST", 335)
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; a = AZ0 + math.radians(1.3) * math.cos(p); e = EL0 + math.radians(.4) * math.sin(p); d = DIST - 5 * math.sin(p)
    loc = AIM + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d; ax = (AIM - loc).normalized()
    return loc * MM, ax.to_track_quat('-Z', 'Y').to_euler(), (FOC - loc).dot(ax) * MM
prev = None
for f in range(-4, NF + 7):                                                 # past both ends, so the curves' end handles never reach a rendered frame
    loc, r_, fd = cam_at(f)
    if prev: r_.make_compatible(prev)
    prev = r_.copy(); co.location = loc; co.rotation_euler = r_; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for o in (key, rot): o.rotation_euler = (roll(f), 0, 0); o.keyframe_insert("rotation_euler", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False         # must stay off: kept data once lit moving parts wrongly in every frame but the first of a run
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02; cy.adaptive_min_samples = min(A.samples, 24)
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 4; cy.transparent_max_bounces = 6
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
