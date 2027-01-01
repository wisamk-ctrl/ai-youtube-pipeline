"""traffic-jam-gate, Blender Cycles: a ball-sorting machine; a crowd of steel bearing balls jammed in front of one round gate that lets a single ball through at a time.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame.
  The balls' paths come from balls.npz: a contact simulation (sim_dem.c, sim_loop.py) of 86 equal balls on a 3 degree slope, closed into a loop:
  after 300 frames every place is taken again, six balls have gone through and six new ones have come in behind. Rolling is worked out here from the paths.
  A steel pin in the gate lifts every 50 frames and lets one ball go. The camera drifts on one closed ellipse.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.      --check: loop and clearance figures, render nothing.

Every number below is in millimetres (MM turns it into metres). Balls 20 mm, gate ring 70 mm across, bore 29 mm.
One ball, stuck beside the gate, is brass: the only gold thing. No letter, digit or logo anywhere.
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

# ── the balls' paths ─────────────────────────────────────────────────────────────────────────────────────────────
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)
RB, BEAT, YP = 10.0, 50, -2.5                                                  # ball radius; frames a beat; where the pin stands
RC, RO, YF, RI = 14.5, 35.0, -14.0, 9.0                                        # bore (its axis is RC above the tray), ring, ring face, round of the mouth
d_ = np.load(os.path.join(HERE, "balls.npz")); POS, NEXT = d_["POS"].astype(float), d_["NEXT"]; NB = len(POS); PARK = (0.0, 400.0, -900.0)
PREV = np.full(NB, -1)
for k_, n_ in enumerate(NEXT):
    if n_ >= 0: PREV[n_] = k_
def height(x, y):
    """The middle of a ball above the tray: in the bore it rides up the round wall a little; behind the plate it drops into the chute."""
    w = min(1, max(0, (y - YF) / 6)); z = RB + w * ((RC - RB) - math.sqrt(max(0, (RC - RB) ** 2 - min(abs(x), 4) ** 2)))
    return z - (0.035 * (y - 17) ** 2 if y > 17 else 0)
def place(k, f):
    """Where ball k is at frame f (1..301, and a few frames past either end, where it goes on as the ball whose place it takes)."""
    if f > 301: k, f = NEXT[k], f - 300
    elif f < 1: k, f = PREV[k], f + 300
    if k < 0 or math.isnan(POS[k, f - 1, 0]): return None
    return POS[k, f - 1]
def quat(a, b):                                                                # rolling without slip from a to b
    d = b - a; L = math.hypot(*d); return Quaternion((-d[1], d[0], 0), L / RB) if L > 1e-7 else Quaternion()
Q0 = [None] * NB; rq = random.Random(5)
def rq_(): return Quaternion((rq.gauss(0, 1), rq.gauss(0, 1), rq.gauss(0, 1), rq.gauss(0, 1))).normalized()
def walk(k, q):
    """The turning of ball k over the loop from attitude q: a list for frames 1..301."""
    out = [q.copy()]
    for f in range(1, 301):
        a, b = POS[k, f - 1], POS[k, f]
        if not (math.isnan(a[0]) or math.isnan(b[0])): q = quat(a, b) @ q; q.normalize()
        out.append(q.copy())
    return out
ROT = [None] * NB
for k_ in [k for k in range(NB) if PREV[k] < 0]:                               # a ball that comes in: followed through every place until it is gone, so each place hands on its attitude
    q_ = rq_()
    while k_ >= 0: ROT[k_] = walk(k_, q_); q_ = ROT[k_][-1]; k_ = NEXT[k_]
for k_ in range(NB):                                                           # balls that stay: once round their ring of places, the small rest spread over the loop
    if ROT[k_] is None:
        cyc = [k_]
        while NEXT[cyc[-1]] != k_: cyc.append(int(NEXT[cyc[-1]]))
        q0 = q_ = rq_()
        for c in cyc: ROT[c] = walk(c, q_); q_ = ROT[c][-1]
        fix = q0 @ q_.inverted(); m_ = len(cyc) * 300
        for i, c in enumerate(cyc): ROT[c] = [Quaternion().slerp(fix, (i * 300 + f) / m_) @ q for f, q in enumerate(ROT[c])]
def turn(k, f):
    if f > 301: k, f = NEXT[k], f - 300
    elif f < 1: k, f = PREV[k], f + 300
    return ROT[k][f - 1] if k >= 0 else None
ss = lambda t: (lambda c: c * c * (3 - 2 * c))(min(1.0, max(0.0, t)))
def lift(f): t = (f - 1) % BEAT; return 21.0 * (ss(t / 5) - ss((t - 10) / 6))      # the pin: up in 5 frames, down again behind the ball in 6
GOLDB = int(np.argmin([np.hypot(POS[k, 0, 0] - 40.2, POS[k, 0, 1] + 20.8) if NEXT[k] == k else 1e9 for k in range(NB)]))
if A.check:
    g_ = POS[GOLDB]; print("brass ball", GOLDB, "at", g_[0], "rocks by %.2f mm" % np.hypot(*(g_ - g_[0]).T).max()); mn = 99; cl = 99
    for f in range(301):
        q = POS[~np.isnan(POS[:, f, 0]), f]; d = np.hypot(*(q[:, None] - q[None]).transpose(2, 0, 1)); np.fill_diagonal(d, 99); mn = min(mn, d.min())
    print("smallest distance between two middles %.3f (20 = touching)" % mn); print("largest step a frame, in front of the gate %.2f mm" % np.nanmax(np.where(POS[:, :-1, 1] < YF, np.hypot(*np.moveaxis(np.diff(POS, axis=1), 2, 0)), np.nan)))
    e = max(np.hypot(*(POS[k, 300] - POS[NEXT[k], 0])) for k in range(NB) if NEXT[k] >= 0); a = max((ROT[k][300].rotation_difference(ROT[NEXT[k]][0])).angle for k in range(NB) if NEXT[k] >= 0)
    print("frame 301 against 1: %.5f mm, %.5f rad" % (e, min(a, 2 * math.pi - a))); raise SystemExit(0)

# ── wear maps, drawn in numbers ──────────────────────────────────────────────────────────────────────────────────
from PIL import Image, ImageDraw, ImageFilter
def save(name, *ch): Image.merge("RGB", [Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8)) for c in ch]).save(os.path.join(TEX, name)); return os.path.join(TEX, name)
def blur(a, r): return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), float) / 255
TN, TS = 2048, 240.0                                                           # the tray: x -120..120, y -240..0
def tray_map():
    r = random.Random(11); q = TN / TS; pol = np.zeros((TN, TN)); 
    for rep in range(9):                                                       # the running lines are the real paths, a little beside one another
        im = Image.new("L", (TN, TN)); d = ImageDraw.Draw(im)
        for k in range(NB):
            p = POS[k][~np.isnan(POS[k, :, 0])]; p = p[p[:, 1] < -6]
            if len(p) < 2 or np.hypot(*(p[-1] - p[0])) < 8: continue
            ox, s = r.gauss(0, 3.2), r.choice((-1, 1)) if rep > 2 else 1; u = [((120 + s * (x + ox * min(1, -y / 60))) * q, -y * q) for x, y in p]
            d.line(u, fill=r.randint(50, 200), width=r.choice((3, 5, 8, 12)))
        pol += blur(np.asarray(im, float) / 255, 2.2) * .34
    im = Image.new("L", (TN, TN)); d = ImageDraw.Draw(im)
    for _ in range(520):
        x, y = r.uniform(0, TN), r.uniform(0, TN); a = math.atan2(-y, TN / 2 - x) + r.gauss(0, .5); L = r.expovariate(1 / 60) + 12; b = r.gauss(0, .25)
        d.line([(x + L * t * math.cos(a + b * t), y + L * t * math.sin(a + b * t)) for t in np.linspace(0, 1, 8)], fill=r.randint(60, 230), width=r.choice((1, 1, 1, 2)))
    sc_ = blur(np.asarray(im, float) / 255, .6)
    yy, xx = np.mgrid[0:TN, 0:TN] / q; X = np.abs(xx - 120)
    dirt = np.exp(-yy / 5.5) * (X > 34) + np.exp(-np.maximum(107 - X, 0) / 5.0) + .9 * np.exp(-np.abs(np.hypot(X - 0, yy - 0) - 37) / 4.0) * (yy < 40); dirt = np.maximum(dirt, .5 * np.exp(-((X - 46) ** 2 / 90 + (yy - 8) ** 2 / 60)))
    return save("tray.png", np.clip(pol, 0, 1), sc_, np.clip(dirt, 0, 1))
def marks_map():
    """A 120 mm tile: thin scratches, broad faint smears, specks of dust."""
    r = random.Random(4); n = 2048; im = [Image.new("L", (n, n)) for _ in range(3)]; d = [ImageDraw.Draw(i) for i in im]
    for _ in range(230):
        x, y, a = r.uniform(0, n), r.uniform(0, n), r.choice((r.gauss(.3, .25), r.uniform(0, 3.14))); L = r.expovariate(1 / 90) + 15; b = r.gauss(0, .3)
        d[0].line([(x + L * t * math.cos(a + b * t), y + L * t * math.sin(a + b * t)) for t in np.linspace(0, 1, 9)], fill=r.randint(40, 220), width=r.choice((1, 1, 2)))
    for _ in range(26): x, y, w, h = r.uniform(0, n), r.uniform(0, n), r.uniform(120, 420), r.uniform(60, 180); d[1].ellipse((x, y, x + w, y + h), fill=r.randint(60, 170))
    for _ in range(900): x, y, s = r.uniform(0, n), r.uniform(0, n), r.uniform(.6, 2.4); d[2].ellipse((x, y, x + s, y + s), fill=r.randint(80, 230))
    a = [np.asarray(i, float) / 255 for i in im]; return save("marks.png", blur(a[0], .7), blur(a[1], 45), blur(a[2], .8))
TRAYP, MARKP = tray_map(), marks_map()
def rgb(g, p, sx, sy, ox=0.0, oy=0.0, plane="xy"):
    """A wear map laid on by the object's own coordinates: sx, sy the size in mm."""
    s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, s.inputs[0]); c = g.N.new("ShaderNodeCombineXYZ"); ax_ = {"x": 0, "y": 1, "z": 2}
    g.L.new(g.math('ADD', g.math('MULTIPLY', s.outputs[ax_[plane[0]]], 1000 / sx), ox), c.inputs[0]); g.L.new(g.math('ADD', g.math('MULTIPLY', s.outputs[ax_[plane[1]]], 1000 / sy), oy), c.inputs[1])
    t = g.N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p, check_existing=True); t.image.colorspace_settings.name = 'Non-Color'; t.extension = 'REPEAT'; g.L.new(c.outputs[0], t.inputs[0])
    o = g.N.new("ShaderNodeSeparateColor"); g.L.new(t.outputs[0], o.inputs[0]); return o.outputs[0], o.outputs[1], o.outputs[2]

# ── materials of the machine ─────────────────────────────────────────────────────────────────────────────────────
def tray_mat():
    g = G("tray"); pol, scr, dirt = rgb(g, TRAYP, 240, -240, .5, 0.0); pol = g.ramp(pol, .05, .8); n = g.noise(70, 5, rough=.65); oil = g.ramp(g.noise(22, 4), .46, .62); dt = g.math('MULTIPLY', g.ramp(g.math('ADD', dirt, g.math('MULTIPLY', n, .35)), .30, .95), .92)
    base = g.mix(g.ramp(n, .35, .7), lin("#6c6963"), lin("#4b4843")); base = g.mix(g.math('MULTIPLY', pol, .85), base, lin("#a3a19c")); base = g.mix(g.math('MULTIPLY', oil, .45), base, lin("#3d342a")); base = g.mix(g.math('MULTIPLY', scr, .55), base, lin("#b6b2a8"))
    r = g.math('SUBTRACT', g.math('ADD', .50, g.math('MULTIPLY', g.math('SUBTRACT', n, .5), .25)), g.math('ADD', g.math('MULTIPLY', pol, .17), g.math('MULTIPLY', oil, .08)))
    g.set(Metallic=g.math('SUBTRACT', 1.0, g.math('MULTIPLY', dt, .85)), Base_Color=g.mix(dt, base, lin("#2a241d")), Roughness=g.math('ADD', r, g.math('MULTIPLY', dt, .25)), Normal=g.bump(g.math('SUBTRACT', n, g.math('MULTIPLY', scr, .8)), .25, .00005)); return g.m
def ring_mat(name, col, rough, polish=None):
    """Turned steel: fine rings left by the tool, scratches, oil in the low parts; polish = (r0, r1) where the balls have rubbed it bright."""
    g = G(name); s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, s.inputs[0]); rad = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', s.outputs[0], s.outputs[0]), g.math('MULTIPLY', s.outputs[2], s.outputs[2])))
    c = g.N.new("ShaderNodeCombineXYZ"); g.L.new(rad, c.inputs[0]); g.L.new(s.outputs[1], c.inputs[1]); gr = g.noise(2400, 3, vec=c.outputs[0]); gb = g.noise(420, 2, vec=c.outputs[0]); scr, sm, sp = rgb(g, MARKP, 120, 120, .31, .12, "xz")
    low = g.ramp(s.outputs[2], .012, -.020); st = g.math('MULTIPLY', g.ramp(g.math('ADD', g.noise(85, 5, rough=.65), g.math('MULTIPLY', low, .18)), .50, .68), .85)
    base = g.mix(gb, lin(col), [c_ * .72 for c_ in lin(col)[:3]] + [1]); base = g.mix(g.math('MULTIPLY', st, .8), base, lin("#33291f")); base = g.mix(g.math('MULTIPLY', scr, .5), base, lin("#c9c5bb")); r = g.math('ADD', g.math('ADD', rough, g.math('MULTIPLY', g.math('SUBTRACT', gr, .5), .16)), g.math('SUBTRACT', g.math('MULTIPLY', sm, .18), g.math('MULTIPLY', st, .06)))
    if polish: p = g.ramp(rad, polish[1] * MM, polish[0] * MM); base = g.mix(g.math('MULTIPLY', p, .6), base, lin("#b9b6ae")); r = g.math('SUBTRACT', r, g.math('MULTIPLY', p, .07))
    g.set(Metallic=1.0, Base_Color=base, Roughness=r, Normal=g.bump(scr, .25, -.00005, g.bump(gr, .10, .00002))); return g.m
def paint_mat():
    """Old machine enamel over cast iron: knocked through at the edges, oily below, dusty on top."""
    g = G("enamel"); scr, sm, sp = rgb(g, MARKP, 105, 105, .0, .4, "xz"); n = g.noise(210, 4, rough=.6); big = g.noise(24, 4); ed = g.N.new("ShaderNodeNewGeometry").outputs["Normal"]; q = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.N.new("ShaderNodeTexCoord").outputs["Normal"], q.inputs[0])
    fl = g.math('MAXIMUM', g.math('ABSOLUTE', q.outputs[1]), g.math('ABSOLUTE', q.outputs[2])); edge = g.ramp(fl, .97, .80); chip = g.ramp(g.math('ADD', g.math('MULTIPLY', edge, .34), g.noise(300, 5, rough=.7)), .625, .645); chip = g.math('MAXIMUM', chip, g.ramp(g.noise(95, 5, rough=.7), .645, .655))
    s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, s.inputs[0]); x2, z2 = g.math('MULTIPLY', s.outputs[0], s.outputs[0]), g.math('SUBTRACT', s.outputs[2], RC * MM); rad = g.math('SQRT', g.math('ADD', x2, g.math('MULTIPLY', z2, z2)))
    dirt = g.math('MAXIMUM', g.ramp(g.math('ADD', rad, g.math('MULTIPLY', big, .008)), .0475, .0390), g.math('MULTIPLY', g.ramp(g.math('ADD', s.outputs[2], g.math('MULTIPLY', big, .012)), .024, .006), .9))
    base = g.mix(g.ramp(big, .35, .7), lin("#25312e"), lin("#182120")); base = g.mix(g.math('MULTIPLY', dirt, .8), base, lin("#100d0a")); base = g.mix(g.math('MULTIPLY', scr, .8), base, lin("#7a837e")); base = g.mix(up_dust(g, .4), base, lin("#6d695f"))
    g.set(Base_Color=g.mix(chip, base, lin("#5e5a55")), Metallic=chip, Roughness=g.math('ADD', g.math('ADD', .36, g.math('MULTIPLY', sm, .2)), g.math('MULTIPLY', g.math('SUBTRACT', big, .5), .2)), Normal=g.bump(chip, .3, -.0001, g.bump(n, .30, .00010))); return g.m
def ball_mat(name, col, dark, rough, film):
    """Used bearing steel: satin, slightly oiled, with worn bands round it and a few dull patches, so that its rolling can be seen."""
    g = G(name); rb_ = random.Random(8); band = None; wob = g.math('MULTIPLY', g.math('SUBTRACT', g.noise(160, 1), .5), .05); fine = g.ramp(g.noise(230, 2), .30, .62, .5, 1.0)
    for i, (w, a) in enumerate(((.15, .95), (.05, 1.0), (.12, .9), (.045, 1.0), (.03, 1.0))):
        v = Vector((rb_.gauss(0, 1), rb_.gauss(0, 1), rb_.gauss(0, 1))).normalized(); off = (0.0, .42, -.50, .66, .15)[i]; dp = g.N.new("ShaderNodeVectorMath"); dp.operation = 'DOT_PRODUCT'; g.L.new(g.co, dp.inputs[0]); dp.inputs[1].default_value = v * (1 / (RB * MM))
        b = g.math('MULTIPLY', g.ramp(g.math('ABSOLUTE', g.math('ADD', g.math('SUBTRACT', dp.outputs["Value"], off), wob)), w, w * .9), a); cv = g.N.new('ShaderNodeCombineXYZ'); g.L.new(dp.outputs["Value"], cv.inputs[0]); b = g.math('MULTIPLY', b, g.ramp(g.noise(26, 1, vec=cv.outputs[0]), .42, .56, .25, 1.0)); band = g.math('MAXIMUM', band, b) if band else b
    wear = g.math('MULTIPLY', band, fine); pt = g.ramp(g.noise(210, 3, rough=.65), .565, .60); scr = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (1500, 90, 900)), .69, .73), g.ramp(g.noise(130, 1), .42, .6))
    base = g.mix(g.math('MULTIPLY', wear, .85), lin(col), lin(dark)); base = g.mix(g.math('MULTIPLY', pt, .60), base, lin(dark)); base = g.mix(g.math('MULTIPLY', scr, .40), base, lin(dark))
    mk = g.math('MAXIMUM', g.math('MAXIMUM', g.math('MULTIPLY', wear, .9), g.math('MULTIPLY', pt, .75)), g.math('MULTIPLY', scr, .6)); g.set(Metallic=g.math('SUBTRACT', 1.0, g.math('MULTIPLY', mk, film)), Base_Color=base, Roughness=g.math('ADD', rough, g.math('ADD', g.math('MULTIPLY', wear, .17), g.math('MULTIPLY', pt, .12)))); return g.m
TRAYM, RINGM, LINER, ENAMEL = tray_mat(), ring_mat("ring", "#77746f", .33), ring_mat("liner", "#8b8883", .30, (13, 21)), paint_mat()
BAR, SCREW, PINM, BLOCK = steel("bar", "#77756f", .40, (1, .06, 1), 2200), steel("screw", "#3c3b39", .38, scale=900), steel("pin", "#a09e99", .30, (1, 1, .1)), steel("block", "#5e5c58", .38, (.06, 1, 1), 2200)
STEELB, BRASSB = ball_mat("ball", "#767473", "#241f1a", .35, 1.0), ball_mat("brass_ball", "#e0aa48", "#b98634", .32, .15); DARKS = plain("chute", "#17181a", .5, .6)

# ── the machine: x across the tray, y down the slope (the gate's plate at y = 0), z up ──────────────────────────────
root = empty("root"); root.rotation_euler = (math.radians(-3), 0, 0)
ring_pts = lambda r, n=12, cx=0.0, cy=0.0: [(cx + r / math.cos(math.pi / n) * math.cos(2 * math.pi * (i + .5) / n), cy + r / math.cos(math.pi / n) * math.sin(2 * math.pi * (i + .5) / n), r * .93) for i in range(n)]
ext("tray", [[(-120, -245, 1), (120, -245, 1), (120, -.4, .6), (36.2, -.4, .6), (36.2, -14.6, 1.2), (6, -14.6, .8), (6, -8, 2), (-6, -8, 2), (-6, -14.6, .8), (-36.2, -14.6, 1.2), (-36.2, -.4, .6), (-120, -.4, .6)]], 3, .5, TRAYM, root, 'xy', (0, 0, -3))
ext("plate", [[(-150, -30, 3), (150, -30, 3), (150, 27, 4), (70, 27, 16), (47, 62, 17), (-47, 62, 17), (-70, 27, 16), (-150, 27, 4)], ring_pts(RO + .25, cy=RC)], 6, 1.4, ENAMEL, root, 'xz', (0, 6, 0))
hub = empty("hub", (0, 0, RC), parent=root)
BOLT = [math.radians(30 + 60 * i) for i in range(6)]
ext("flange", [ring_pts(RO, 16), ring_pts(23.7, 16)] + [ring_pts(3.9, 8, 29.4 * math.cos(a), 29.4 * math.sin(a)) for a in BOLT], 3.5, .5, RINGM, hub, 'xz', (0, YF + 3.5, 0))
lathe("body", fil([(YF + 6.9, 23.5), (YF + 6.9, RO - .5), (YF + 7.6, RO), (13, RO), (15, RO - 2), (15, RC + .2)], .2), RINGM, hub, 'y', 192)
lathe("liner", [(YF - .02, 23.55), (YF - .25, 23.3)] + [(YF - .3 + RI - RI * math.cos(t), RC + RI - RI * math.sin(t)) for t in np.linspace(.03, math.pi / 2, 24)] + [(4, RC), (14.4, RC), (15, RC + .5)], LINER, hub, 'y', 192)
def capscrew(name, x, z, yf, r, h, parent, hexr=None, twist=0.0):
    """A socket cap screw looking up the slope: its head stands h in front of yf."""
    o = empty(name, (x, yf, z), parent=parent); hx = hexr or r * .52; m = 48; p = [(-h * .25, hx * .2), (-h * .28, hx * 1.02), (-h * .93, hx * 1.04), (-h, hx * 1.16), (-h, r - .55), (-h + .16, r - .2), (-h + .55, r), (0, r)]
    hexm = lambda U, T, R: np.where(R < hx * 1.1, R * .90 / np.cos(((T + twist) % (math.pi / 3)) - math.pi / 6), R); lathe(name + "_h", p, SCREW, o, 'y', m, mod=hexm); return o
for i, a in enumerate(BOLT): capscrew("rs%d" % i, 29.4 * math.cos(a), 29.4 * math.sin(a), YF + 7, 3.5, 5.6, hub, twist=i * .7)
for i, (x, z) in enumerate(((-45, 51), (45, 51), (-88, 15), (88, 15), (-132, 15), (132, 15))):
    lathe("wsh%d" % i, fil([(0, 7.4), (-1.4, 7.4), (-1.4, 3)], .35), BAR, root, 'y', 48, (x, 0, z)); capscrew("ps%d" % i, x, z, -1.4, 5.2, 5.5, root, twist=i * .9)
for s in (-1, 1):
    boxes("rail%d" % s, [(-6, 6, -245, -1, 0, 15)], BAR, root, 1.0, loc=(s * 113.2, 0, 0))
    for y in (-28, -98, -168): o = capscrew("rl", s * 113.2, 15, 0, 4, 4, root); o.location = Vector((s * 113.2, y, 15)) * MM; o.rotation_euler = (math.radians(-90), 0, 0)
# the escapement: a pin that comes down through the top of the ring, in a guide block
boxes("guide", [(-12, 12, -11.5, -.2, 47.2, 57.5)], BLOCK, root, 1.1); lathe("gland", fil([(57.5, 6.2), (60, 6.2), (60, 3.8)], .6), RINGM, root, 'z', 64, (0, YP - .2 - 3.4 + 3.4, 0))
for x in (-8.3, 8.3): capscrew("gs", x, 52.6, -11.5, 2.5, 2.7, root)
pin = empty("pin", parent=root); lathe("pin_s", [(3, .01), (3.05, .6), (6.4, 3.3), (7.0, 3.5), (130, 3.5), (130, .01)], PINM, pin, 'z', 48, (0, YP, 0)); lathe("collar", fil([(61, 3.5), (61, 6.6), (66, 6.6), (66, 3.5)], .7), SCREW, pin, 'z', 64, (0, YP, 0))
g_ = lathe("chute", [(15.2, RC + .6), (150, RC + .6), (150, RC + 5), (15.2, RC + 5)], DARKS, root, 'y', 64, (0, 0, RC)); g_.rotation_euler = (math.radians(-9), 0, 0)      # the pipe the balls leave by

# ── the balls ────────────────────────────────────────────────────────────────────────────────────────────────────
t_ = np.linspace(-math.pi / 2, math.pi / 2, 49); b0 = lathe("ball", [(RB * math.sin(t), max(RB * math.cos(t), 1e-4)) for t in t_], STEELB, root, seg=96); me2 = b0.data.copy(); me2.materials.clear(); me2.materials.append(BRASSB); balls = []
for k in range(NB):
    o = b0 if k == 0 else link(bpy.data.objects.new("ball_%d" % k, b0.data), root)
    if k == GOLDB: o.data = me2
    o.rotation_mode = 'QUATERNION'; balls.append(o)

# ── the workshop, always soft: built in the lens's own frame ─────────────────────────────────────────────────────────
TH, EL, DIST = math.radians(K("TH", 40)), math.radians(K("EL", 17)), K("DIST", 420)
room = empty("room", yaw=TH)                                                    # its y runs straight away from the lens, its x to the right
def soft(name, col, rough=.55, met=0.0, var=.35):
    g = G(name); g.set(Base_Color=g.mix(g.ramp(g.noise(14, 4), .35, .7), lin(col), [c * (1 - var) for c in lin(col)[:3]] + [1]), Roughness=rough, Metallic=met); return g.m
CASTD, IRON, GREY, WOOD, WALLM = soft("castd", "#2f3a38", .45), soft("iron", "#3a3d40", .38, .9), soft("grey", "#6a6d6e", .34, 1.0), soft("wood", "#4a3524", .5), soft("wallm", "#2b3033", .85)
ZD = -75.0
boxes("bed", [(-520, 620, 70, 900, ZD - 40, ZD)], IRON, room, 5)
boxes("ways", [(-520, 620, 190, 215, ZD, ZD + 14), (-520, 620, 262, 290, ZD, ZD + 14)], GREY, room, 2)
boxes("head", [(-330, -95, 420, 640, ZD, 320)], CASTD, room, 16); boxes("headp", [(-300, -125, 412, 424, ZD + 30, 150)], CASTD, room, 6)
for x in (-290, -135):
    for z in (ZD + 42, 138): lathe("hb", fil([(404, .01), (404, 7), (413, 7)], 1), GREY, room, 'y', 24, (x, 0, z))
lathe("spindle", fil([(330, .01), (330, 18), (352, 18), (352, 40), (392, 40), (392, 56), (424, 56)], 3), GREY, room, 'y', 64, (-205, 0, 62))
hw = empty("wheel", (118, 430, 10), parent=room); lathe("rim", [(9 * math.sin(a), 62 + 9 * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 25)], GREY, hw, 'y', 96); lathe("hubw", fil([(-16, .01), (-16, 15), (14, 15), (20, 24), (60, 24)], 2), GREY, hw, 'y', 48)
for i in range(3): a = .5 + i * 2.094; tube("spoke", [(14 * math.cos(a), 0, 14 * math.sin(a)), (38 * math.cos(a), -5, 38 * math.sin(a)), (60 * math.cos(a), 0, 60 * math.sin(a))], 5.5, GREY, hw)
tube("grip", [(44, -8, 44), (44, -52, 44)], 8, IRON, hw); boxes("slide", [(40, 250, 490, 660, ZD, 60)], CASTD, room, 10)
boxes("bench", [(-1500, 1700, 1500, 1900, -260, -230)], WOOD, room, 4); boxes("wall", [(-2500, 2600, 2300, 2350, -900, 1500)], WALLM, room)
boxes("shelf", [(-1400, 1500, 2050, 2290, z, z + 24) for z in (-20, 250)], WOOD, room, 3); rs = random.Random(2); x = -1300
while x < 1400: w, h = rs.uniform(70, 190), rs.uniform(70, 190); boxes("tin", [(x, x + w, 2090, 2230, 4, 4 + h)], rs.choice((CASTD, IRON, WOOD)), room, 8); x += w + rs.uniform(15, 90)

# ── light ────────────────────────────────────────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, par=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx * MM; l.size_y = sy * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); link(o, par); o.location = Vector(loc) * MM; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
area("key", (1.0, .80, .57), K("KEY", 1.9), 190, 120, (-255, 95, 135), (8, 16, 26), room, 52)            # warm, low, from the left: it rakes over the crowd
area("fill", (.58, .78, 1.0), K("FILL", 1.0), 260, 200, (330, 190, 300), (20, -20, 10), room)          # cool, from behind at the right
area("front", (.80, .88, 1.0), K("FRONT", .14), 300, 160, (60, -420, 330), (0, 0, 20), room)
area("room_l", (.70, .85, 1.0), K("ROOM", 45), 500, 300, (-100, 260, 620), (-60, 520, 0), room); area("room_w", (1.0, .80, .58), K("ROOMW", 90), 500, 300, (500, 1500, 700), (200, 2250, 100), room)
rc_ = bpy.data.collections.new("room_rx")                                       # the room's lamps light the room only, so the crowd keeps one key and one fill
for o in list(sc.collection.objects):
    if o.type == 'MESH' and o.parent in (room, hw): rc_.objects.link(o)
for n_ in ("room_l", "room_w"): bpy.data.objects[n_].light_linking.receiver_collection = rc_
area("brass_l", (1.0, .88, .70), K("BRL", .10), 70, 45, (95, -45, 95), (40, -21, 12), root); gc_ = bpy.data.collections.new("brass_rx"); gc_.objects.link(balls[GOLDB]); bpy.data.objects["brass_l"].light_linking.receiver_collection = gc_      # the ring shades the brass ball: a small card of its own
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.010, .0125, .015, 1.0)

# ── camera and motion ────────────────────────────────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.lens = K("LENS", 85); cam.sensor_width = 36; cam.clip_start = .02; cam.dof.use_dof = True; cam.dof.aperture_fstop = K("FSTOP", 9); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = link(bpy.data.objects.new("cam", cam)); sc.camera = co
VD, VR = Vector((-math.sin(TH), math.cos(TH), 0)), Vector((math.cos(TH), math.sin(TH), 0))
AIM = VR * K("AX", -22) + VD * K("AD", -10) + Vector((0, 0, K("AZ", 21))); FOC = Vector((K("FX", 4), K("FY", -17), 16))
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; a = TH + math.radians(1.5) * math.sin(p); e = EL + math.radians(.5) * math.cos(p); d = DIST - 8 * math.sin(p + .8)
    loc = AIM + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d; ax = (AIM - loc).normalized(); return loc * MM, ax.to_track_quat('-Z', 'Y').to_euler(), (FOC - loc).dot(ax) * MM
def linear(o):
    for fcu in o.animation_data.action.layers[0].strips[0].channelbag(o.animation_data.action_slot).fcurves:
        for k_ in fcu.keyframe_points: k_.interpolation = 'LINEAR'
FR = range(-4, NF + 8); prev = None
for f in FR:                                                                    # the whole loop is keyed in every run
    loc, r_, fd = cam_at(f)
    if prev: r_.make_compatible(prev)
    prev = r_.copy(); co.location = loc; co.rotation_euler = r_; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    L_ = lift(f); pin.location = (0, 0, L_ * MM); pin.keyframe_insert("location", frame=f)
linear(pin)
for k, o in enumerate(balls):
    lq = None; was = None
    for f in FR:
        p = place(k, f); here = p is not None and p[1] < 58
        if here != was and was is not None: o.keyframe_insert("location", frame=f - .5 if here else f - 1)          # it is parked between frames, out of sight
        if here:
            o.location = Vector((p[0], p[1], height(*p))) * MM; q = turn(k, f).copy()
            if lq and q.dot(lq) < 0: q.negate()
            lq = q; o.rotation_quaternion = q
        elif was in (True, None): o.location = Vector(PARK) * MM
        if here or was in (True, None): o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f)
        was = here
    linear(o)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False         # must stay off: kept data once lit moving parts wrongly in every frame but the first of a run
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.09; cy.adaptive_min_samples = min(A.samples, 16)
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 3; cy.transmission_bounces = 4; cy.transparent_max_bounces = 6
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
