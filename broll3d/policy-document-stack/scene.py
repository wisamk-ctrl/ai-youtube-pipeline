"""policy-document-stack, Blender Cycles: a tall, uneven stack of printed policies and reports on an office desk; light through a swaying vertical blind slides over its paper edges.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame:
  a draught swings the louvres of a vertical blind (never in view) and their bars of low sun travel across the stack; a little later the same
  draught gets under the right-hand edge of the loose sheets on top, which bend up, ripple slowly and settle, held by a brass weight.
  A second, weaker one follows. The camera drifts on a closed ellipse.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale; every length below is in millimetres. x = across the page, y = up the page (away from the reader), z = up; z = 0 is the desk.
The brass weight is the only gold thing. No letter, digit or logo: all print is plain upright strokes and dots.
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

# ── materials ────────────────────────────────────────────────────────────────
def soft(name, col, rough=.6, var=.4, met=0.0, scale=14):
    g = G(name); g.set(Base_Color=g.mix(g.ramp(g.noise(scale, 4), .35, .7), lin(col), [c * (1 - var) for c in lin(col)[:3]] + [1]), Roughness=rough, Metallic=met); return g.m
def card(name, col, rough=.55):
    """Cover card: a faint fibre, rubbed pale where the attribute says it is an edge."""
    g = G(name); n = g.noise(700, 3); w = g.math('MULTIPLY', g.attr("edge"), g.ramp(g.noise(110, 4, rough=.65), .38, .66)); c = g.mix(g.ramp(g.noise(20, 4), .35, .7), lin(col), [c * .72 for c in lin(col)[:3]] + [1])
    g.set(Base_Color=g.mix(g.math('MULTIPLY', w, .28), c, lin("#857e70")), Roughness=rough, Specular_IOR_Level=.3, Normal=g.bump(n, .18, .00005)); return g.m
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
def brass_mat():
    """One even, slightly aged tone; faint rings from the lathe, no cloudiness."""
    g = G("brass"); p = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, p.inputs[0]); r = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', p.outputs[0], p.outputs[0]), g.math('MULTIPLY', p.outputs[1], p.outputs[1])))
    c = g.N.new("ShaderNodeCombineXYZ"); g.L.new(r, c.inputs[0]); g.L.new(p.outputs[2], c.inputs[1]); ln = g.noise(1500, 2, vec=c.outputs[0])
    g.set(Metallic=1.0, Base_Color=g.mix(g.math('MULTIPLY', g.attr("tarn"), .5), lin("#b08c4e"), lin("#5e4521")), Roughness=g.math('ADD', .31, g.math('MULTIPLY', g.math('SUBTRACT', ln, .5), .08)), Normal=g.bump(ln, .10, .00003)); return g.m
def oak():
    """A dark-stained oak desk: long pores, soft figure, lacquer worn thin."""
    g = G("oak"); wv = g.noise(1.0, 3, (2.2, 22, 22)); fig = g.noise(1.0, 5, (5, 95, 95), rough=.62); por = g.noise(1.0, 3, (16, 900, 900), rough=.6); wear = g.ramp(g.noise(7, 4), .38, .68)
    c = g.mix(g.ramp(fig, .34, .68), lin("#2a1c12"), lin("#4b3422")); c = g.mix(g.math('MULTIPLY', g.ramp(wv, .4, .65), .4), c, lin("#1f150e")); c = g.mix(g.math('MULTIPLY', g.ramp(por, .56, .70), .55), c, lin("#120c08")); c = g.mix(up_dust(g, .10, 30), c, lin("#6d665a"))
    g.set(Base_Color=c, Roughness=g.math('ADD', .40, g.math('MULTIPLY', wear, .10)), Specular_IOR_Level=.38, Normal=g.bump(por, .14, .00008)); return g.m
def glaze():
    """Stoneware: dark blue-grey glaze that breaks brown on the rim."""
    g = G("glaze"); sp = g.ramp(g.noise(520, 2), .66, .72); c = g.mix(g.ramp(g.noise(38, 4), .35, .7), lin("#26343a"), lin("#35474c")); c = g.mix(g.math('MULTIPLY', sp, .5), c, lin("#14100c")); c = g.mix(g.math('MULTIPLY', g.attr("rim"), .8), c, lin("#6b4c33"))
    g.set(Base_Color=c, Roughness=.27, Normal=g.bump(g.noise(34, 3), .2, .0005)); return g.m
PAPER = edge_paper(); BRASS = brass_mat(); BLACKC = plain("clip_black", "#121314", .36, var=.05); WIRE = steel("wire", "#8b9095", .28, stain=.12); COMB = [plain("comb%d" % k, c, .38, var=.05) for k, c in enumerate(("#101213", "#1b2a38"))]
CARD = {k: card("card_" + k, c) for k, c in dict(navy="#22323f", green="#2f4438", rust="#5b3427", grey="#53544f", manila="#93795a", slate="#3c4c57").items()}
TABC = [soft("tab%d" % k, c, .6, .2) for k, c in enumerate(("#3f6260", "#7d4333", "#6a6c5e", "#3a4f60"))]

# ── the top page (written again on every run) ────────────────────────────────
from PIL import Image, ImageDraw, ImageFilter
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex"); os.makedirs(TEX, exist_ok=True)
PW, PH = 210.0, 297.0
def page(name, seed, title=True, ppm=12):
    """A printed policy page: a heading, numbered clauses, a ruled table; plain upright strokes and dots, one weight, one pitch, straight lines."""
    w, h = int(PW * ppm), int(PH * ppm); r = np.random.RandomState(seed); pr = Image.new("L", (w, h), 0); d = ImageDraw.Draw(pr)
    def words(x0, x1, y, hh=2.3, pitch=1.3, wd=.56, val=235):
        x = x0
        while x < x1:
            for _ in range(r.randint(2, 9)):
                if x > x1: break
                d.rectangle([x * ppm, (y - hh) * ppm, (x + wd) * ppm, y * ppm], fill=val); x += pitch
            if r.rand() < .12: d.rectangle([x * ppm, (y - wd) * ppm, (x + wd) * ppm, y * ppm], fill=val); x += pitch
            x += pitch * 1.3
    rule = lambda x0, x1, y, t=.25, v=170: d.rectangle([x0 * ppm, y * ppm, x1 * ppm, (y + t) * ppm], fill=v)
    y = 24.0
    if title: words(22, 132, y, 5.0, 2.5, .95, 235); words(22, 96, y + 10, 3.0, 1.6, .55); rule(22, 188, y + 15, .5, 200); y += 27
    k = 0
    while y < 270:
        if title and k == 2:
            top = y - 4
            for i in range(5): rule(22, 188, top + 9 * i); words(25, 25 + r.uniform(28, 44), top + 9 * i + 6.2, 2.0) if i < 4 else None; words(82, 82 + r.uniform(40, 92), top + 9 * i + 6.2, 2.0) if i < 4 else None
            for x in (22, 78, 187.75): d.rectangle([x * ppm, top * ppm, (x + .25) * ppm, (top + 36) * ppm], fill=170)
            y += 46; k += 1; continue
        words(22, 27, y, 2.6, 1.5, .55, 235); words(34, 34 + r.uniform(45, 80), y, 2.6, 1.5, .55, 235); y += 7.4
        for i in range(r.randint(3, 6)): words(34, 187 if i < 2 else r.uniform(120, 187), y); y += 6.2
        y += 5.4; k += 1
    words(22, 60, 283, 1.8); words(176, 188, 283, 1.8)
    def cl(c): a = r.rand(int(h / c) + 4, int(w / c) + 4); return np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255 - .5
    lum = 1 + .05 * cl(45 * ppm) + .03 * cl(6 * ppm); base = np.array([.60, .59, .545]) * lum[..., None]; a = np.clip(np.asarray(pr.filter(ImageFilter.GaussianBlur(.6)), np.float32)[..., None] / 230, 0, 1)
    base = base * (1 - .97 * a) + np.array([.05, .05, .058]) * .97 * a; p = os.path.join(TEX, name + ".png"); Image.fromarray(np.clip(base * 255, 0, 255).astype(np.uint8)).save(p); return p

# ── how the pile sags: one height field for every leaf, so that none passes through another ─────────────
WR = np.random.RandomState(4); KN = 26; ZK = np.linspace(-10, 300, KN); MODES = [(1 / 61, 1 / 90, .3), (1 / 38, -1 / 70, 1.9), (-1 / 95, 1 / 44, 4.0), (1 / 150, 1 / 130, 2.2)]; AMP = WR.uniform(-.75, .75, (4, KN)); AMP[3] *= 1.7
CLIPS = []                                                                     # (x, y, z of the middle, height of the bundle): a clip pinches its bundle and bows the ones above
def sag(x, y, z):
    x, y, z = (np.asarray(v, float) for v in (x, y, z)); w = 0
    for (a, b, c), m in zip(MODES, AMP): w = w + np.interp(z, ZK, m) * np.sin(x * a * 2.2 + y * b * 2.2 + c)
    w = w * np.clip(z / 40, 0, 1)
    for cx, cy, cz, ch in CLIPS:
        g = np.exp(-(((x - cx) / 46) ** 2 + ((y - cy) / 46) ** 2)); u = (z - cz) / (ch / 2)
        w = w + g * np.where(np.abs(u) <= 1, -1.3 * u, np.where(u > 1, -1.3 + 5.0 * np.clip((z - cz - ch / 2) / 1.2, 0, 1) * np.exp(-(z - cz - ch / 2) / 45), 1.3 - 3.2 * np.clip((cz - ch / 2 - z) / 1.2, 0, 1) * np.exp(-(cz - ch / 2 - z) / 14)))
    return w
def outline(w, d, step=6.0, r=.8):
    """A sheet's outline, counter-clockwise from the front left corner, centred."""
    p = []; c = [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    for i in range(4):
        a, b = np.array(c[i]), np.array(c[(i + 1) % 4]); L = np.linalg.norm(b - a); u = (b - a) / L; n = int(L / step); p += [a + u * (r + (L - 2 * r) * t) for t in np.linspace(0, 1, n + 1)]
    return np.array(p)
class Pile:
    """Collects the leaves of one bundle into one mesh."""
    def __init__(s): s.V, s.F, s.T, s.n = [], [], [], 0
    def leaf(s, z, t, dx, dy, yaw, tone, w=PW, d=PH, cap=False, push=None):
        o = outline(w, d); k = np.clip(1 - 26 / np.maximum(1, np.abs(o)), .3, 1); i = o * k; R = np.array([[math.cos(yaw), -math.sin(yaw)], [math.sin(yaw), math.cos(yaw)]]); n = len(o)
        P = lambda q, zz: (lambda e: np.c_[e, zz + sag(e[:, 0], e[:, 1], np.full(n, zz)) + (push(q, zz) if push else 0)])(q @ R.T + (dx, dy))
        s.V += [P(i, z), P(o, z), P(o, z + t), P(i, z + t)]; b = s.n + np.arange(4 * n).reshape(4, n); j = np.roll(b, -1, 1); s.F += np.stack([b[:-1], j[:-1], j[1:], b[1:]], -1).reshape(-1, 4).tolist()
        if cap: s.F += [b[3].tolist(), b[0][::-1].tolist()]
        s.T.append(np.full(4 * n, tone)); s.n += 4 * n
    def done(s, name, mat, edge=False): return mesh(name, np.concatenate(s.V), s.F, mat, smooth=False, attrs={"edge" if edge else "tone": np.concatenate(s.T)})
LR = np.random.RandomState(12)
def leaves(name, z, h, dx, dy, yaw, pitch=.55, loose=.5, slide=(0, 0), w=PW, d=PH, warm=.5, spread=.35, turn=.004):
    """A bundle of real leaves: each a little out of line, some a little thicker (two or three that stuck together)."""
    p = Pile(); zz = z; lim = z + h; tb = warm
    while zz < lim - .25:
        t = min(lim - zz, pitch * LR.uniform(.7, 1.6)); u = (zz - z) / h - .5
        if LR.rand() < .10: tb = np.clip(warm + LR.uniform(-spread, spread), 0, 1)                             # the next few come from another ream
        jx, jy = LR.normal(0, loose, 2) + (LR.uniform(-3, 3, 2) * loose if LR.rand() < .07 else 0)
        p.leaf(zz, t * LR.uniform(.80, .94), dx + jx + slide[0] * u, dy + jy + slide[1] * u, yaw + LR.normal(0, turn * loose), np.clip(tb + LR.uniform(-.10, .10), 0, 1), w, d, cap=zz == z or zz + t >= lim - .25); zz += t
    return p.done(name, PAPER)
def cover(name, z, t, dx, dy, yaw, col, w=PW + 4, d=PH + 5):
    p = Pile(); p.leaf(z, t, dx, dy, yaw, 1.0, w, d, cap=True); return p.done(name, CARD[col], edge=True)
def place(x, y, dx, dy, yaw): c, s = math.cos(yaw), math.sin(yaw); return dx + x * c - y * s, dy + x * s + y * c
def comb(name, z, h, dx, dy, yaw, mat):
    """Plastic comb binding down the left edge: a closed back, 21 fingers that curl over and into their slots."""
    R = h / 2 + 2.2; x0 = -PW / 2 - R * .62; zc = z + h / 2; na, ny = 40, 21 * 10; PIT = 14.1
    an = np.linspace(math.radians(-150), math.radians(150), na + 1) + math.pi                                   # open towards the paper
    ys = np.linspace(-PIT * 10.5, PIT * 10.5, ny + 1); A_, Y = np.meshgrid(an, ys); X = x0 + R * np.cos(A_); Z = R * np.sin(A_); wx, wy = place(X, Y, dx, dy, yaw)
    V = np.stack([wx, wy, zc + Z + sag(wx, wy, np.full(wx.shape, zc))], -1); i = np.arange(V.shape[0] * V.shape[1]).reshape(V.shape[:2]); F = []
    for r in range(ny):
        for c in range(na):
            back = abs((an[c] + an[c + 1]) / 2 - math.pi) < math.radians(30); fin = 2 <= r % 10 < 8
            if back or fin: F.append((i[r, c], i[r, c + 1], i[r + 1, c + 1], i[r + 1, c]))
    o = mesh(name, V, F, mat); m = o.modifiers.new("t", 'SOLIDIFY'); m.thickness = .9 * MM; m.offset = 0; b = o.modifiers.new("b", 'BEVEL'); b.width = .28 * MM; b.segments = 2; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(50)
def binder_clip(name, face, along, z, h, dx, dy, yaw, w=50.0, mats=None):
    """A black spring-steel clip with its two wire handles turned out. face: 'front' or 'left'; along: where on that side."""
    px, py = (along, -PH / 2) if face == 'front' else (-PW / 2, along); wx, wy = place(px, py, dx, dy, yaw); zc = z + h / 2
    e = empty(name, (wx, wy, zc + float(sag(wx, wy, zc))), yaw + (0 if face == 'front' else -math.pi / 2)); H = h / 2 - 1.3 + .5; B = max(H + 1.0, w * .25)      # local: x along the edge, -y outwards
    pr = [(17.6, H + 2.6), (18.8, H + 1.9), (18.6, H + .6), (17.0, H), (14, H + .2), (-9, B - .8), (-10.6, B - 1.6), (-11.2, B - 3.4)]; pr = pr + [(u, -v) for u, v in pr[::-1]]
    P = np.array([(x, u, v) for x in np.linspace(-w / 2, w / 2, 3) for u, v in pr]); n = len(pr); i = np.arange(3 * n).reshape(3, n); F = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    o = mesh(name + "_b", P, F, BLACKC, e); m = o.modifiers.new("t", 'SOLIDIFY'); m.thickness = .8 * MM; m.offset = 0; b = o.modifiers.new("b", 'BEVEL'); b.width = .3 * MM; b.segments = 2; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(40)
    for s in (1, -1):
        v0, v1 = s * (H + 1.9), s * (B + 3.0 if s > 0 else B - 1.0); a, c = w * .36, w * .15
        tube(name + "_w%d" % s, [(a + 5, 17.6, v0), (a, 17.4, v0), (a - 1.5, 8, v0 + (v1 - v0) * .35), (c + 3, -24, v1), (c + 2.4, -33, v1 + s * .6), (c - 2, -39.5, v1 + s), (0, -41, v1 + s), (-c + 2, -39.5, v1 + s), (-c - 2.4, -33, v1 + s * .6), (-c - 3, -24, v1), (-a + 1.5, 8, v0 + (v1 - v0) * .35), (-a, 17.4, v0), (-a - 5, 17.6, v0)], 1.05, WIRE, e, n=12, sub=6)
def tab(z, side, along, col, dx, dy, yaw, out=9.0, w=17.0):
    """An index flag between two leaves, a little bent by use."""
    def fn(U, V):
        a = (V - .5) * w; q = -out + U * 26; x, y = (-PW / 2 + q, along + a) if side == 'left' else (along + a, -PH / 2 + q); X, Y = place(x, y, dx, dy, yaw); o = np.clip(-q, 0, None); return X, Y, z + sag(X, Y, np.full(X.shape, z)) - .012 * o ** 2 + .02 * o * np.sin(V * 3 + along), U, V
    grid("tab", fn, 14, 6, TABC[col], thick=.22)
def folder(z, h, dx, dy, yaw, col, w=232.0, d=308.0):
    """A manila folder with papers in it: one card folded round its left side."""
    r = h / 2; L = w - 6; tot = 2 * L + math.pi * r; x0 = -w / 2 + r
    def fn(U, V):
        s = U * tot; a = np.clip((s - L) / r, 0, math.pi); x = np.where(s < L, x0 + L - s, np.where(s > L + math.pi * r, x0 + s - L - math.pi * r, x0 - r * np.sin(a))); zz = np.where(s < L, 0, np.where(s > L + math.pi * r, h, r - r * np.cos(a)))
        X, Y = place(x, (V - .5) * d, dx, dy, yaw); return X, Y, z + zz + sag(X, Y, z + zz), U, V
    o = grid("folder", fn, 150, 50, CARD[col], thick=.55); o.data.attributes.new("edge", 'FLOAT', 'POINT').data.foreach_set("value", np.tile(np.exp(-((np.linspace(0, 1, 151) - .5) * tot / (r * 2.4)) ** 2), 51).astype(np.float32))

# ── the pile, from the desk up ───────────────────────────────────────────────
z = .3; D = math.radians; STK = []
def up(h): 
    global z; a = z; z += h; return a
T_ = 1.7                                                                       # cover card
a = up(T_); cover("c0", a, T_ - .1, 2, 2, D(-1.5), "navy"); a = up(23); leaves("b0", a, 23, 2, 2, D(-1.5), .5, .16); comb("comb0", a - 1.5, 26, 2, 2, D(-1.5), COMB[0]); a = up(T_); cover("c0t", a, T_ - .1, 2, 2, D(-1.5), "navy")
CL1 = (up(23), 23, 3, -3, D(3.2)); q = place(38, -PH / 2 + 12, *CL1[2:]); CLIPS.append((*q, CL1[0] + 11.5, 23))
Z2 = z + 5.5 + 22 + 34 + 2 * T_ + 17 + 12; CL2 = (Z2, 20, 4, 2, D(-2.6)); q = place(-PW / 2 + 12, 6, *CL2[2:]); CLIPS.append((*q, Z2 + 10, 20))
leaves("b1", *CL1, .55, .45, (1, -1), warm=.75); binder_clip("clipA", 'front', 38, *CL1)
a = up(5.5); leaves("b2", a, 5.5, -2, -7, D(-5.0), .5, .2, warm=.35)
def bound(z, h, dx, dy, yaw, col):
    """A report in stiff covers: boards and a cloth spine down the left side, the block of leaves set back inside them."""
    e = empty("bound", (dx, dy, z + float(sag(dx, dy, z))), yaw); C = CARD[col]; w, d = PW + 5, PH + 6
    for zz in (1.3, h - 1.3): ext("board", [[(-w / 2, -d / 2, 1.5), (w / 2, -d / 2, 1.5), (w / 2, d / 2, 1.5), (-w / 2, d / 2, 1.5)]], 1.2, .5, C, e, plane='xy', loc=(0, 0, zz))
    boxes("spine", [(-w / 2 - 1.2, -w / 2 + 2, -d / 2, d / 2, .1, h - .1)], C, e, bevel=1.0); leaves("bl", z + 2.6, h - 5.2, dx + 1, dy, yaw, .5, .10, w=PW - 1, d=PH, warm=.3)
a = up(22.6); bound(a, 21.6, 6, 1, D(1.0), "rust")
for zz, al, c in ((7, 40, 0), (12, 62, 2), (15, 84, 3)): tab(a + zz, 'front', al, c, 6, 1, D(1.0))
z = Z2 - 34 - 2 * T_ - 17 - 12
a = up(34); leaves("b4", a, 34, 5, -1, D(2.0), .62, 1.15, (5, -6), warm=.6, spread=.5, turn=.010); LOOSE = (a + 24.3, 5, -1, D(2.0))
for zz, al, c in ((9, 92, 0), (17, 40, 1), (22, 66, 2)): tab(a + zz, 'left', al, c, 4, -1, D(2.0))
a = up(T_); cover("c5", a, T_ - .1, 8, 4, D(.6), "green"); a = up(17); leaves("b5", a, 17, 8, 4, D(.6), .5, .16, warm=.8); comb("comb5", a - 1.5, 20, 8, 4, D(.6), COMB[1]); a = up(T_); cover("c5t", a, T_ - .1, 8, 4, D(.6), "green")
a = up(12); folder(a + .4, 11.2, 0, 5, D(3.4), "manila"); leaves("b7", a + 1.0, 10.0, 5, 0, D(3.0), .5, .9, warm=.7)
assert abs(z - Z2) < 1e-6
up(20); leaves("b6", *CL2, .55, .5, (-2, 1), warm=.55); binder_clip("clipB", 'left', 6, *CL2, w=41.0)
a = up(T_); cover("c7", a, T_ - .1, 3, -1, D(1.6), "slate"); a = up(26); leaves("b8", a, 26, 0, -2, D(-1.0), .6, .8, (2, 3), warm=.65, spread=.45); tab(a + 9, 'front', 52, 1, 0, -2, D(-1.0))
TOP = z
print("stack %.0f mm" % TOP)

# ── loose sheets that move: shape keys, one every second frame, run through in order ──────────
smooth = lambda u: (lambda u: u ** 3 * (6 * u * u - 15 * u + 10))(min(1, max(0, u))); bell = lambda f, a_, b_, c_, d_: smooth((f - a_) / (b_ - a_)) * (1 - smooth((f - c_) / (d_ - c_)))
def gust(f): f = (f - 1) % NF + 1; return bell(f, 26, 78, 104, 164) + .55 * bell(f, 176, 214, 226, 276)
NX, NY = 100, 90; GX, GY = np.meshgrid(np.linspace(-PW / 2, PW / 2, NX + 1), np.linspace(-PH / 2, PH / 2, NY + 1)); UV = np.stack([GX / PW + .5, GY / PH + .5], -1)
ii = np.arange(GX.size).reshape(GX.shape); SF = np.stack([ii[:-1, :-1], ii[:-1, 1:], ii[1:, 1:], ii[1:, :-1]], -1).reshape(-1, 4)
BE = D(-13); NV = np.array([math.cos(BE), math.sin(BE)]); DB = 112.0; CR = NV @ (PW / 2, -PH / 2); SS = GX * NV[0] + GY * NV[1] - CR + DB      # the bending line runs up the page, a little turned: the near right corner lifts most
def bend(A0, fl, ph):
    n = 500; s = np.linspace(0, DB, n); q = s / DB; th = A0 * (1 - (1 - q) ** 2.0) * np.clip(q / .2, 0, 1) ** 1.2 + fl * q ** 1.2 * np.sin(3.6 * q - ph); ds = s[1]
    X = np.r_[0, np.cumsum((np.cos(th[1:]) + np.cos(th[:-1])) / 2)] * ds; Z = np.r_[0, np.cumsum((np.sin(th[1:]) + np.sin(th[:-1])) / 2)] * ds
    k = np.clip(SS, 0, None); dx = np.interp(k, s, X) - k; return GX + dx * NV[0], GY + dx * NV[1], np.interp(k, s, Z)
KF = list(range(-5, NF + 10, 2)); MOVE = []
def moving(name, mat, fn):
    o = mesh(name, fn(1), SF, mat, uv=UV); o.shape_key_add(name="Basis")
    for f in KF: kb = o.shape_key_add(name="f%d" % f); kb.interpolation = 'KEY_LINEAR'; kb.data.foreach_set("co", (fn(f).reshape(-1, 3) * MM).astype(np.float32).ravel())
    o.data.shape_keys.use_relative = False; MOVE.append(o); return o
PA, PB_ = paper_mat("page", page("page", 7)), paper_mat("page_b", page("page_b", 8, False), .96)
POSE = [(-1.0, -3.0, D(-1.2)), (1.4, -1.0, D(.5)), (-.6, 1.5, D(-2.0)), (.8, -2.0, D(1.1))]
def top_sheet(k):
    dx, dy, yaw = POSE[k]; zz = TOP + .4 * (len(POSE) - k)
    def fn(f):
        m = (1.0, .68, .36, .14)[k]; g_ = gust(f - 2.5 * k); X, Y, Z = bend((.10 + .66 * g_) * m, .13 * g_ * m, 2 * math.pi * (f - 1) * 13 / NF - .4 * k); wx, wy = place(X, Y, dx, dy, yaw)
        return np.stack([wx, wy, zz + Z + sag(GX, GY, np.full(GX.shape, TOP))], -1)
    return fn
for k in range(4): moving("top%d" % k, PA if k == 0 else PB_, top_sheet(k))
def stray(f):
    """One sheet pulled 34 mm out of the pile: its free end hangs, and stirs in the draught."""
    z_, dx, dy, yaw = LOOSE; g_ = gust(f - 6); X, Y = place(GX, GY, dx - 6, dy - 34, yaw - D(4.0)); o = np.clip(-(GY + PH / 2 - 36), 0, None); a = 2 * math.pi * (f - 1) * 12 / NF
    return np.stack([X, Y, z_ + sag(X, Y, np.full(X.shape, z_)) - (.0062 - .0050 * g_) * o ** 2 + .0016 * g_ * o ** 2 * np.sin(a - GX / 45)], -1)
moving("stray", PB_, stray)

# ── the brass weight ─────────────────────────────────────────────────────────
WPX, WPY = E_("WPX", -44), E_("WPY", -84); WZ = TOP + 1.8 + float(sag(WPX, WPY, TOP))      # a low turned disc with a stepped edge and a small knob, on dark felt
pr_ = fil([(1.1, 0), (1.1, 31), (6.8, 31), (7.6, 28.2), (11.2, 27.6), (13.2, 22), (14.4, 11), (15.2, 5.6), (18.6, 4.9), (20.4, 7.6), (24.4, 9.0), (28.2, 6.6), (29.4, 0)], 1.9, 9)
wt = lathe("weight", pr_, BRASS, seg=192, loc=(WPX, WPY, WZ)); wt.data.attributes.new("tarn", 'FLOAT', 'POINT').data.foreach_set("value", np.repeat([max(0.0, 1 - abs(q[0] - 17) / 2.5, .7 * (1 - abs(q[0] - 7.4) / 1.0)) for q in pr_], 192).astype(np.float32))
lathe("felt", fil([(0, 0), (0, 30.2), (1.3, 30.2), (1.3, 0)], .3), plain("felt", "#10130f", .95), seg=96, loc=(WPX, WPY, WZ))

# ── the desk and what stands on it ───────────────────────────────────────────
AZ = D(E_("AZI", 35)); right = np.array([math.cos(AZ), -math.sin(AZ)]); deep = np.array([math.sin(AZ), math.cos(AZ)]); at = lambda r, d_: tuple(right * r + deep * d_)      # places given as seen from the lens
dk = empty("desk", (0, 0, 0), D(-6)); boxes("desk", [(-1300, 1300, -620, 520, -32, 0)], oak(), dk, bevel=2.5)
def low_stack(x, y, yaw):
    """The second pile: thin sets and a report, waiting in a steel letter tray."""
    zz = 9.0; r = random.Random(3)
    for k, (h, kind) in enumerate(((16, "leaves"), (1, "slate"), (12, "leaves"), (1, "slate"), (5, "leaves"), (15, "leaves"))):
        dx, dy, yw = x + r.uniform(-9, 9), y + r.uniform(-9, 9), yaw + D(r.uniform(-6, 6))
        if kind == "leaves": leaves("low%d" % k, zz, h, dx, dy, yw, .7, .7, warm=r.uniform(.2, .6))
        else: cover("low%d" % k, zz, .9, dx, dy, yw, kind)
        zz += h
    e = empty("tray", (x, y, 0), yaw); T = plain("tray", "#2b3133", .42, grain=.00003)
    boxes("tray_b", [(-126, 126, -166, 166, 5, 6.4)], T, e, bevel=.5); boxes("tray_s", [(-127.4, -126, -166, 166, 5, 19), (126, 127.4, -166, 166, 5, 19), (-126, 126, 164.6, 166, 5, 19)], T, e, bevel=.5)
    for s in (-1, 1):
        for t in (-1, 1): lathe("foot", fil([(0, 0), (0, 7), (5, 7), (5, 0)], .8), BLACKC, e, seg=32, loc=(s * 112, t * 150, 0))
low_stack(*at(E_("LSR", -262), E_("LSD", 300)), D(24))
def mug(x, y, yaw):
    e = empty("mug", (x, y, 0), yaw); g = glaze(); pr = fil([(4, 0), (4, 30), (0, 31), (0, 35), (5, 38), (20, 41), (86, 41.5), (90, 40.4), (90, 38.4), (84, 37.4), (12, 36.5), (8, 30), (8, 0)], 2.4, 7)
    o = lathe("mug", pr, g, e, seg=128); o.data.attributes.new("rim", 'FLOAT', 'POINT').data.foreach_set("value", np.repeat([smooth((q[0] - 83) / 6) for q in pr], 128).astype(np.float32))
    tube("handle", [(39, 0, 72), (52, 0, 75), (66, 0, 66), (69, 0, 48), (61, 0, 31), (48, 0, 23), (39, 0, 22)], 5.6, g, e, n=20, sub=10); lathe("coffee", [(74, 0), (74, 37.2), (74.2, 37.4)], plain("coffee", "#160c06", .12, var=.02), e, seg=64)
# far enough back to stand wholly in the pile's shadow: its uneven edge would draw a jagged line on the cup
mug(*at(E_("MGR", 240), E_("MGD", 320)), D(-62))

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
SA, SE = D(E_("SAZ", 58)), D(E_("SEL", 15)); SV = Vector((-math.sin(SA) * math.cos(SE), -math.cos(SA) * math.cos(SE), math.sin(SE))); SC = Vector((0, -20, 120))      # towards the low sun, left of the lens
l = bpy.data.lights.new("sun", 'SPOT'); l.color = (1.0, .74, .47); l.energy = E_("SUN", 3100); l.spot_size = D(9.5); l.spot_blend = .5; l.shadow_soft_size = E_("SRAD", 34) * MM; o = link(bpy.data.objects.new("sun", l)); o.location = (SC + SV * 6500) * MM; o.rotation_euler = SV.to_track_quat('Z', 'Y').to_euler()
area("lamp_soft", (1.0, .80, .58), E_("KEY", 9.0), 260, 260, (*at(120, 420), 760), (0, 0, 190), spec=.6)      # the desk lamp above the far side, out of frame
area("fill", (.62, .82, 1.0), E_("FILL", 7.0), 900, 700, (*at(620, -900), 620), (0, 0, 110), spec=.5)
area("front", (.80, .90, 1.0), E_("FRONT", 3.0), 700, 500, (*at(-500, -1300), 420), (0, 0, 110), spec=.3)
area("shelf", (1.0, .78, .55), E_("SHELF", 9), 300, 300, (300, WY - 1500, 1500), (500, WY, 0), room, spec=.3); area("shelf_c", (.62, .80, 1.0), E_("SHELFC", 14), 900, 600, (-1100, WY - 900, 900), (300, WY, -50), room, spec=.3)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.012, .015, .018, 1.0)
# the blind that cuts the sun: louvres 89 mm wide hang from a rail, 1.5 m from the stack towards the sun, never in view
NL, PITCH, HANG = 13, E_("PITCH", 104), 1250.0; bb = empty("blind"); bb.location = (SC + SV * 1500 + Vector((0, 0, HANG))) * MM; bb.rotation_euler = (0, 0, math.atan2(SV.x, -SV.y)); LOUV = []; LVN = soft("louvre_near", "#6b685c", .85, .1)
for k in range(NL):
    o = grid("louvre", lambda U, V: ((U - .5) * 89, 5 * np.cos((U - .5) * 3), -1750 + V * 1750, U, V), 6, 1, LVN, bb); o.location = Vector(((k - (NL - 1) / 2) * PITCH + E_("LSH", 0), 0, 0)) * MM; o.rotation_mode = 'ZYX'; o.visible_camera = o.visible_glossy = o.visible_diffuse = False; LOUV.append(o)      # ZYX: the turn first, then the swing along the row
def sway(f, k):
    """(swing, turn) of louvre k: a pendulum of 2.5 s, which is its natural time at this length; a wave runs along the row; the draught also leans the whole row."""
    g_ = gust(f + 14); p = 2 * math.pi * (f - 1) / NF; return D(1.05) * (.55 + .60 * g_) * math.sin(4 * p - .42 * k) + D(3.0) * math.sin(p - .5), D(52) + D(5) * (.4 + .6 * g_) * math.sin(4 * p - .42 * k - 1.1)

# ── motion: every value keyed on every frame, past both ends of the loop ─────
cam = bpy.data.cameras.new("cam"); cam.lens = E_("LENS", 85); cam.sensor_width = 36; cam.clip_start = .02
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = E_("FSTOP", 7.1); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = link(bpy.data.objects.new("cam", cam)); sc.camera = co
AIM = Vector((*at(E_("AR", 8), 0), E_("AZZ", 130))); FOC = Vector((-88, -128, 170)); EL0, DIST = D(E_("ELE", 9.5)), E_("DIST", 1540)
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; a = AZ + D(1.3) * math.sin(p); e = EL0 + D(.4) * math.cos(p); d = DIST - 16 * math.cos(p)
    loc = AIM + Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d; ax = (AIM - loc).normalized()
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

from bpy_extras.object_utils import world_to_camera_view as w2c
if os.environ.get("CHECK"):
    for f in range(1, 301, 50): sc.frame_set(f); print("rror corner", f, [round(1080 * (1 - w2c(sc, co, Vector((x, -152, 0)) * MM).y)) for x in (-118, -104)])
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
