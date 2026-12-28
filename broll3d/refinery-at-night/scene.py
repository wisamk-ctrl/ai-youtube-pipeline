"""refinery-at-night, Blender Cycles: a wet gate valve and a pressure gauge on a pipe rack, an invented refinery behind, night.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything that moves is a pure function of the frame number:
  - the camera, a closed ellipse, ph = 2*pi*(f-1)/300;
  - the steam: noise sampled on a circle, so it climbs one whole period a loop; the flare the same way, faster;
  - the gauge needle (a sum of whole sine waves); drops that run round a flange, hang and fall, each once or twice a loop.
The plant's lamplight is worked out once per face from the list of lamps (bake) and shown as emission, so it has no noise.
Gold appears once: the gauge's brass bezel.

Run: python scene.py --out DIR --start 1 --end 1 [--preview] [--threads 4]
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true")
ap.add_argument("--border", default="", help="x0,x1,y0,y1 as fractions, y from the bottom: render only this part")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── materials ────────────────────────────────────────────────────────────────
def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
def noise(N, L, vec, scale, detail=2.0, rough=0.5):
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
    L.new(vec, n.inputs["Vector"]); return n.outputs["Fac"]
def rng(N, L, src, a, b, c, d):
    m = N.new("ShaderNodeMapRange")
    for i, v in enumerate((a, b, c, d)): m.inputs[i + 1].default_value = v
    L.new(src, m.inputs[0]); return m.outputs[0]
def mth(N, L, op, a, b=None):
    m = N.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[0]
def mix(N, L, fac, a, b):
    m = N.new("ShaderNodeMix"); m.data_type = 'RGBA'
    for s, v in ((0, fac), (6, a), (7, b)):
        if isinstance(v, (int, float, list)): m.inputs[s].default_value = v
        else: L.new(v, m.inputs[s])
    return m.outputs[2]
def bump(N, L, b, h, dist, strength=0.6, prev=None):
    n = N.new("ShaderNodeBump"); n.inputs["Strength"].default_value = strength; n.inputs["Distance"].default_value = dist; L.new(h, n.inputs["Height"])
    if prev: L.new(prev, n.inputs["Normal"])
    L.new(n.outputs[0], b.inputs["Normal"]); return n.outputs[0]
def geo(N): return N.new("ShaderNodeNewGeometry")
def ocoord(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def scaled(N, L, P, s):
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = s; L.new(P, mp.inputs[0]); return mp.outputs[0]
def sep(N, L, v): s = N.new("ShaderNodeSeparateXYZ"); L.new(v, s.inputs[0]); return s.outputs
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
# ── a small mesh kit ─────────────────────────────────────────────────────────
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm = [], [], [], []; s.T = Matrix.Identity(4)
    def add(s, verts, faces, mat, smooth=False):
        n = len(s.v); T = s.T; s.v += [tuple(T @ Vector(p)) for p in verts]
        for i, f in enumerate(faces): s.f.append(tuple(k + n for k in f)); s.m.append(mat[i] if isinstance(mat, list) else mat); s.sm.append(smooth)
    def at(s, x=0, y=0, z=0, rz=0.0, rx=0.0, ry=0.0): s.T = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Rotation(ry, 4, 'Y'); return s
    def along(s, p, d, roll=0.0): """Local z along d, origin at p."""; s.T = Matrix.Translation(p) @ Vector(d).to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, 'Z'); return s
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.003):
        lo, hi = (x0, y0, z0), (x1, y1, z1); vs, idx = [], {}
        for i in range(8):
            sg = [(i >> a) & 1 for a in range(3)]
            for ax in range(3): idx[i, ax] = len(vs); vs.append([(hi[a] if sg[a] else lo[a]) + (0 if a == ax else (-c if sg[a] else c)) for a in range(3)])
        fs = []
        for ax in range(3):
            a, b = [q for q in range(3) if q != ax]
            for sd in (0, 1): q = [sd << ax, (sd << ax) | (1 << a), (sd << ax) | (1 << a) | (1 << b), (sd << ax) | (1 << b)]; fs.append([idx[k, ax] for k in q])
            for sa in (0, 1):
                for sb in (0, 1): k = (sa << a) | (sb << b); k2 = k | (1 << ax); fs.append([idx[k, a], idx[k2, a], idx[k2, b], idx[k, b]])
        for i in range(8): fs.append([idx[i, 0], idx[i, 1], idx[i, 2]])
        s.add(vs, fs, mat)
    def lathe(s, prof, mat, seg=48, smooth=True, cap=True):
        """Turned part about z: prof = [(z, r)]."""
        vs = [(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z) for z, r in prof for k in range(seg)]; fs = []
        for i in range(len(prof) - 1): fs += [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for k in range(seg)]
        s.add(vs, fs, mat, smooth)
        if cap: s.add(vs[-seg:], [tuple(range(seg))], mat); s.add(vs[:seg], [tuple(range(seg))], mat)
    def disc(s, r, z0, z1, mat, seg=0, c=0.003): s.lathe([(z0, r - c), (z0 + c, r), (z1 - c, r), (z1, r - c)], mat, 180 if r > 0.15 else 72, smooth=False)
    def hexa(s, x, y, z, mat, r=0.012, h=0.010, rot=0.0, washer=True, stud=0.006):
        T = s.T; s.T = T @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(rot, 4, 'Z')
        if washer: s.lathe([(0, r * 1.45), (0.0018, r * 1.45), (0.0022, r * 1.35)], mat, 20, smooth=False)
        s.lathe([(0.002, r), (h * 0.85, r), (h, r * 0.86)], mat, 6, smooth=False)
        if stud: s.lathe([(h, r * 0.52), (h + stud, r * 0.52), (h + stud + 0.0015, r * 0.40)], mat, 14, smooth=False)
        s.T = T
    def tube(s, pts, r, mat, seg=20, cr=True, step=0.03, strands=0, lay=0.0):
        """A round bar through the points; strands > 0 gives a stranded cable, one turn every lay metres."""
        P = [Vector(p) for p in pts]; C = P
        if cr:
            P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
            for i in range(1, len(P) - 2):
                a, b, c, d = P[i - 1:i + 3]; n = max(3, int((c - b).length / step))
                for k in range(n): t = k / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
            C.append(P[-2])
        vs, fs, nr, run = [], [], None, 0.0
        for i, p in enumerate(C):
            if i: run += (p - C[i - 1]).length
            t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr)
            for k in range(seg):
                a = 2 * math.pi * k / seg; q = r if not strands else r * (0.80 + 0.20 * abs(math.sin(strands * a / 2)) ** 0.75); a += (2 * math.pi * run / lay if lay else 0.0); vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * q)
        for i in range(len(C) - 1):
            for k in range(seg): a, b = i * seg + k, i * seg + (k + 1) % seg; fs.append((a, b, b + seg, a + seg))
        s.add(vs, fs, mat, smooth=True); s.add(vs[:seg], [tuple(range(seg))], mat); s.add(vs[-seg:], [tuple(range(seg))], mat)
    def bar(s, p, q, w, mat): s.tube([p, q], w * 0.707, mat, seg=4, cr=False)
    def obj(s, name, loc=(0, 0, 0)):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); used = sorted(set(s.m))
        for u in used: me.materials.append(MATS[u])
        me.polygons.foreach_set("material_index", [used.index(q) for q in s.m]); me.polygons.foreach_set("use_smooth", s.sm)
        me.update(); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = loc; return o

    def loft(s, prof, z0, z1, mat, c=0.004, smooth=False):
        """An upright prism with the outline prof [(x, y)], its two ends chamfered by c."""
        n = len(prof); cx = sum(p[0] for p in prof) / n; cy = sum(p[1] for p in prof) / n
        ring = lambda z, q: [(x + (cx - x) * q, y + (cy - y) * q, z) for x, y in prof]; k = c / max(1e-6, max(abs(p[0] - cx) for p in prof))
        vs = ring(z0, k) + ring(z0 + c, 0) + ring(z1 - c, 0) + ring(z1, k)
        s.add(vs, [(a * n + i, a * n + (i + 1) % n, (a + 1) * n + (i + 1) % n, (a + 1) * n + i) for a in range(3) for i in range(n)], mat, smooth); s.add(vs[:n], [tuple(range(n))], mat); s.add(vs[-n:], [tuple(range(n))], mat)
    def angle(s, p, q, a, b, w, t, mat):
        """A rolled steel angle from p to q: the heel on the line, the two flanges along a and b, w wide and t thick."""
        p, q, a, b = Vector(p), Vector(q), Vector(a).normalized(), Vector(b).normalized(); e = t * 0.28; r = t * 0.8
        pr = [(e, 0), (w - e, 0), (w, e), (w, t * 0.45), (w - t * 0.5, t), (t + r, t), (t + r * 0.3, t + r * 0.3), (t, t + r), (t, w - t * 0.5), (t * 0.45, w), (e, w), (0, w - e), (0, e)]
        n = len(pr); vs = [o + a * u + b * v for o in (p, q) for u, v in pr]
        s.add(vs, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat); s.add(vs[:n], [tuple(range(n))], mat); s.add(vs[n:], [tuple(range(n))], mat)
    def face(s, o, u, n):
        """Local x along u, local z along the outward normal n, origin at o: for plates and bolts on a face."""
        u, n = Vector(u).normalized(), Vector(n).normalized(); s.T = Matrix.Translation(o) @ Matrix((u, n.cross(u), n)).transposed().to_4x4(); return s
    def ubolt(s, r, w, mat, d=0.006):
        """A U-bolt round a pipe of radius r lying along local y: local z is outward, the threaded ends pass z = 0."""
        s.tube([(-r - d, 0, 0.02), (-r - d, 0, -r)] + [(-(r + d) * math.cos(math.pi * i / 10), 0, -r - (r + d) * math.sin(math.pi * i / 10)) for i in range(1, 10)] + [(r + d, 0, -r), (r + d, 0, 0.02)], d, mat, 12, cr=False)
        for x in (-r - d, r + d): s.hexa(x, 0, 0, mat, 0.0095, 0.010, 0.2, stud=0.012)

# ── hero materials ───────────────────────────────────────────────────────────
def wet_paint(name, col, deep, under="#6b665d", rough=0.42, chips=1.0, grain=0.00025, gs=150.0, wet=1.0, rust=0.5):
    """Thick enamel on steel after light rain: chipped to primer at the edges, faint grime, a broken film of water on top."""
    m, N, L, b = new_mat(name); P = ocoord(N); G = geo(N); up = sep(N, L, G.outputs["Normal"])[2]
    big = noise(N, L, P, 5.0, 4.0, 0.6); mid = noise(N, L, P, 38.0, 4.0, 0.65); fine = noise(N, L, P, gs, 3.0, 0.55); pt = G.outputs["Pointiness"]
    c = mix(N, L, rng(N, L, big, 0.32, 0.68, 0.0, 1.0), lin(col), lin(deep))
    grime = mth(N, L, 'MULTIPLY', rng(N, L, pt, 0.50, 0.44, 0.0, 0.8), rng(N, L, mid, 0.3, 0.6, 0.4, 1.0)); c = mix(N, L, grime, c, lin("#14130f"))
    run = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, scaled(N, L, G.outputs["Position"], (1, 1, 0.09)), 34.0, 4.0, 0.62), 0.46, 0.66, 0.0, 0.62), rng(N, L, big, 0.35, 0.6, 0.35, 1.0)); c = mix(N, L, run, c, lin("#1d1b17"))
    e = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', rng(N, L, pt, 0.505, 0.60, 0.0, 0.27), chips), mid)
    prim = rng(N, L, e, 0.665, 0.680, 0.0, 1.0); bare = rng(N, L, e, 0.705, 0.720, 0.0, rust)
    c = mix(N, L, prim, c, lin(under)); c = mix(N, L, bare, c, lin("#3a2115")); L.new(c, b.inputs["Base Color"])
    film = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 16.0, 3.0, 0.6), 0.34, 0.46, 0.0, 1.0), wet)
    L.new(mth(N, L, 'ADD', rng(N, L, fine, 0.3, 0.7, rough - 0.07, rough + 0.10), mth(N, L, 'MULTIPLY', prim, 0.2)), b.inputs["Roughness"])
    L.new(mth(N, L, 'MULTIPLY', film, 0.9), b.inputs["Coat Weight"]); b.inputs["Coat Roughness"].default_value = 0.095; b.inputs["Coat IOR"].default_value = 1.4
    h = mth(N, L, 'SUBTRACT', fine, mth(N, L, 'MULTIPLY', prim, 1.1)); bump(N, L, b, h, grain * 4, 0.40)
    n2 = N.new("ShaderNodeBump"); n2.inputs["Strength"].default_value = 0.42; n2.inputs["Distance"].default_value = 0.002; L.new(noise(N, L, P, 34.0, 1.0, 0.5), n2.inputs["Height"]); L.new(n2.outputs[0], b.inputs["Coat Normal"])
    return m
def steel(name, col, rough, met=0.9, dirt=0.5, scale=90.0):
    m, N, L, b = new_mat(name); P = ocoord(N); G = geo(N); b.inputs["Metallic"].default_value = met
    g = noise(N, L, P, scale, 4.0, 0.62); big = noise(N, L, P, 14.0, 4.0, 0.62)
    d = mth(N, L, 'MULTIPLY', rng(N, L, big, 0.42, 0.68, 0.15, 1.0), dirt); L.new(mix(N, L, d, lin(col), lin("#2b2621")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - 0.06, rough + 0.08), mth(N, L, 'MULTIPLY', d, 0.22)), b.inputs["Roughness"]); bump(N, L, b, g, 0.0004, 0.35)
    b.inputs["Coat Weight"].default_value = 0.35; b.inputs["Coat Roughness"].default_value = 0.12; return m
def brass(name):
    """Turned brass, even in tone; it darkens only in the corners."""
    m, N, L, b = new_mat(name); G = geo(N); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0
    g = noise(N, L, P, 130.0, 3.0, 0.55); L.new(mix(N, L, rng(N, L, G.outputs["Pointiness"], 0.50, 0.42, 0.0, 0.7), lin("#d6ab5c"), lin("#5a4220")), b.inputs["Base Color"])
    L.new(rng(N, L, g, 0.3, 0.7, 0.27, 0.36), b.inputs["Roughness"]); return m
def water():
    """A drop: real refraction for the eye, open to the lamps, so the paint under it stays lit."""
    m = bpy.data.materials.new("water"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); g = N.new("ShaderNodeBsdfGlass"); g.inputs["IOR"].default_value = 1.33; g.inputs["Roughness"].default_value = 0.04
    t = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); L.new(N.new("ShaderNodeLightPath").outputs["Is Shadow Ray"], mx.inputs[0]); L.new(g.outputs[0], mx.inputs[1]); L.new(t.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
def pane():
    m = bpy.data.materials.new("gauge_glass"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"])
    t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (0.92, 0.94, 0.93, 1); g = N.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = 0.03
    fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = 1.45; mx = N.new("ShaderNodeMixShader"); L.new(fr.outputs[0], mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(g.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
MATS = dict(BODY=wet_paint("valve_enamel", "#4c665e", "#38524c", grain=0.0004, gs=120.0), PIPE=wet_paint("pipe_paint", "#6c7270", "#565d5c", under="#5a4a3c", chips=0.5, rust=0.6),
    WHEEL=wet_paint("wheel_paint", "#6a2018", "#491610", under="#4f4842", rough=0.40, chips=2.0, rust=0.4), BEAM=wet_paint("rack_steel", "#4b5152", "#3b4041", rough=0.5, chips=0.0, rust=0.1),
    CLAD=steel("cladding", "#8c9192", 0.34, dirt=0.55, scale=30.0), STUD=steel("studs", "#7d7f7e", 0.36, dirt=0.75), STEM=steel("stem", "#a5a7a6", 0.24, dirt=0.45), GASKET=plain("gasket", "#0c0c0b", 0.7),
    CASE=steel("gauge_case", "#3a3e40", 0.38, met=0.6), BRASS=brass("brass"), DIAL=plain("dial", "#7f7d72", 0.62), INK=plain("ink", "#0b0c0c", 0.5), NEEDLE=plain("needle", "#0a0a0a", 0.4), WATER=water(), PANE=pane())
R = random.Random(5)

# ── the hero: pipe axis = local x, valve stem = local z of a frame rolled toward the lens ──
HERO, YAW, ROLL = Vector((-0.40, 0.0, 0.0)), math.radians(17), math.radians(43)
HM = Matrix.Translation(HERO) @ Matrix.Rotation(YAW, 4, 'Z'); SM = HM @ Matrix.Rotation(ROLL, 4, 'X'); XM = Matrix.Rotation(math.pi / 2, 4, 'Y')      # XM: local z along the pipe
def place(o, M): o.matrix_world = M; return o
def turn(k, prof, mat, seg=128, cap=True, s=0.0012):
    """A lathe with a support ring close to each corner, so that edges stay crisp and edge wear stays at the edge."""
    q = [prof[0]]
    for a, b in zip(prof, prof[1:]):
        d = math.dist(a, b)
        if d > 3 * s: t = s / d; q += [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), (b[0] - (b[0] - a[0]) * t, b[1] - (b[1] - a[1]) * t)]
        q.append(b)
    k.lathe(q, mat, seg, smooth=True, cap=cap)
def bead(k, r, z, mat, w=0.0048, n=96):
    """A weld seam round a pipe about local z: overlapping ripples."""
    vs, fs, m, s = [], [], 8, n * 6
    for i in range(s):
        a = 2 * math.pi * i / s; u = (i % 6) / 6; h = w * (0.62 + 0.38 * (1 - u) ** 0.7) * (1 + 0.10 * math.sin(5 * a + z * 90)); wz = 0.0009 * math.sin(9 * a) + 0.0006 * math.sin(23 * a)
        for j in range(m): t = math.pi * j / (m - 1); vs.append(((r - 0.0008 + h * 0.62 * math.sin(t)) * math.cos(a), (r - 0.0008 + h * 0.62 * math.sin(t)) * math.sin(a), z + wz - h * 1.25 * math.cos(t)))
    for i in range(s):
        for j in range(m - 1): p, q = i * m + j, ((i + 1) % s) * m + j; fs.append((p, q, q + 1, p + 1))
    k.add(vs, fs, mat, True)
def cast(o, vox, it):
    """Melt overlapping solids into one casting with soft inner corners."""
    r = o.modifiers.new("r", 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = vox; r.use_smooth_shade = True; s = o.modifiers.new("s", 'SMOOTH'); s.factor = 0.5; s.iterations = it; return o
def studs(k, n, rad, z0, z1, r, off=0.5, nut=0.016):
    for i in range(n):
        a = 2 * math.pi * (i + off) / n; x, y = rad * math.cos(a), rad * math.sin(a); T = k.T; k.T = T @ Matrix.Translation((x, y, 0)); k.lathe([(z0 - nut - 0.012, r * 0.85), (z0 - nut - 0.010, r), (z1 + nut + 0.010, r), (z1 + nut + 0.012, r * 0.85)], "STUD", 20)
        for z, sg in ((z0, -1), (z1, 1)): k.T = T @ Matrix.Translation((x, y, z)) @ (Matrix.Rotation(math.pi, 4, 'X') if sg < 0 else Matrix.Identity(4)); k.hexa(0, 0, 0, "STUD", r * 1.75, nut, R.uniform(0, 1), stud=0)
        k.T = T
FF, FR_, FT, PR = 0.1335, 0.140, 0.025, 0.084                     # half face to face, flange radius and thickness, pipe radius
k = Kit(); k.T = XM                                               # valve body along the pipe
k.lathe([(-FF + 0.004, 0.098), (-0.085, 0.098), (-0.05, 0.116), (0.05, 0.116), (0.085, 0.098), (FF - 0.004, 0.098)], "BODY", 96); k.T = Matrix.Rotation(ROLL, 4, 'X')
T = k.T; k.T = T @ Matrix.Diagonal((0.86, 1.06, 1, 1)); k.lathe([(-0.125, 0.03), (-0.118, 0.07), (-0.09, 0.095), (0, 0.104), (0.172, 0.096), (0.18, 0.096)], "BODY", 96); k.T = T
place(cast(k.obj("body"), 0.0026, 7), HM)
k = Kit()                                                         # bonnet and yoke, one casting
k.lathe([(0.226, 0.088), (0.238, 0.080), (0.262, 0.058), (0.292, 0.044), (0.300, 0.044)], "BODY", 96)
for sd in (-1, 1):
    pts = [(sd * 0.050, 0, 0.245), (sd * 0.066, 0, 0.290), (sd * 0.068, 0, 0.345), (sd * 0.060, 0, 0.400), (sd * 0.034, 0, 0.436)]
    T = k.T; k.T = Matrix.Diagonal((1, 1.7, 1, 1)); k.tube(pts, 0.0105, "BODY", 20, step=0.006); k.T = T; k.box(sd * 0.064 - 0.004, sd * 0.064 + 0.004, -0.007, 0.007, 0.27, 0.40, "BODY", 0.002)
k.lathe([(0.420, 0.036), (0.424, 0.040), (0.452, 0.040), (0.456, 0.036)], "BODY", 64); place(cast(k.obj("yoke"), 0.0022, 5), SM)
k = Kit(); turn(k, [(0.170, 0.122), (0.173, 0.126), (0.194, 0.126), (0.197, 0.123), (0.197, 0.09)], "BODY", 160); turn(k, [(0.197, 0.108), (0.2005, 0.108)], "GASKET"); turn(k, [(0.2005, 0.09), (0.2005, 0.123), (0.2035, 0.126), (0.226, 0.126), (0.229, 0.122), (0.231, 0.084)], "BODY", 160)
studs(k, 10, 0.1085, 0.170, 0.2285, 0.0072, 0.3, 0.012)
turn(k, [(0.296, 0.030), (0.322, 0.030), (0.324, 0.028)], "STEM", 48); k.box(-0.048, 0.048, -0.017, 0.017, 0.322, 0.334, "BODY", 0.003)      # gland and its two bolts
for sd in (-1, 1): k.T = Matrix.Translation((sd * 0.036, 0, 0)); k.lathe([(0.285, 0.0048), (0.360, 0.0048), (0.362, 0.0035)], "STUD", 16); k.hexa(0, 0, 0.334, "STUD", 0.0088, 0.009, 0.4, stud=0)
k.T = Matrix.Identity(4); turn(k, [(0.454, 0.031), (0.470, 0.031), (0.472, 0.029)], "STEM", 48)
pr = [(0.30, 0.0142), (0.405, 0.0142)]; z = 0.470                                                                                      # the stem: plain below, a square thread above
pr += [(0.4055, 0.0125)]
while z < 0.655: pr += [(z, 0.0122), (z + 0.0008, 0.0145), (z + 0.0034, 0.0145), (z + 0.0042, 0.0122), (z + 0.0066, 0.0122)]; z += 0.0070
pr += [(z, 0.0135), (z + 0.003, 0.010)]; k.lathe(pr, "STEM", 40, smooth=False); place(k.obj("trim"), SM)
# the handwheel: a round rim, five spokes that dip to the hub
WR, WZ = 0.158, 0.505; k = Kit(); n = 200; k.T = Matrix.Rotation(0.35, 4, 'Z')
k.tube([(WR * math.cos(2 * math.pi * i / n), WR * math.sin(2 * math.pi * i / n), WZ + 0.020) for i in range(n + 1)], 0.0125, "WHEEL", 24, cr=False)
for i in range(5):
    k.T = Matrix.Rotation(0.35 + 2 * math.pi * i / 5, 4, 'Z') @ Matrix.Diagonal((1, 1.55, 1, 1)); k.tube([(0.018, 0, WZ - 0.006), (0.055, 0, WZ - 0.005), (0.105, 0, WZ + 0.008), (WR, 0, WZ + 0.020)], 0.0078, "WHEEL", 16, step=0.006)
k.T = Matrix.Identity(4); k.lathe([(WZ - 0.030, 0.029), (WZ - 0.026, 0.032), (WZ + 0.010, 0.030), (WZ + 0.013, 0.027)], "WHEEL", 64); place(cast(k.obj("wheel"), 0.0019, 4), SM)
k = Kit(); k.lathe([(WZ + 0.012, 0.0265), (WZ + 0.014, 0.0275), (WZ + 0.026, 0.0275), (WZ + 0.028, 0.0250)], "STUD", 6, smooth=False); place(k.obj("wheel_nut"), SM)
# pipe flanges, studs, weld seams, the line itself
k = Kit()
for sd in (-1, 1):
    k.T = Matrix.Diagonal((sd, 1, 1, 1)) @ XM
    turn(k, [(FF - FT, 0.095), (FF - FT, FR_ - 0.003), (FF - FT + 0.003, FR_), (FF - 0.003, FR_), (FF, FR_ - 0.003), (FF, 0.10)], "BODY", 192); turn(k, [(FF, 0.108), (FF + 0.0035, 0.108)], "GASKET")
    g = FF + 0.0035; turn(k, [(g, 0.10), (g, FR_ - 0.003), (g + 0.003, FR_), (g + FT - 0.003, FR_), (g + FT, FR_ - 0.003), (g + FT + 0.001, 0.104), (g + FT + 0.006, 0.099), (g + 0.078, PR + 0.0008), (g + 0.088, PR + 0.0002)], "PIPE", 192, cap=False)
    studs(k, 8, 0.1205, FF - FT, g + FT, 0.0095); bead(k, PR, g + 0.089, "PIPE")
place(k.obj("flanges"), HM)
k = Kit(); k.T = XM
for a, b in ((-3.2, -0.225), (0.225, 1.62), (1.62, 6.0)): turn(k, [(a, PR), (b, PR)], "PIPE", 128)
bead(k, PR, 1.62, "PIPE"); k.obj("line").matrix_world = HM
# the pressure gauge on its standpipe
GX, GZ, GR = 0.545, 0.335, 0.076; k = Kit(); k.T = Matrix.Translation((GX, 0, 0))
turn(k, [(0.070, 0.034), (0.086, 0.030), (0.100, 0.021), (0.108, 0.020), (0.110, 0.018)], "PIPE", 48); k.lathe([(0.10, 0.0105), (0.215, 0.0105)], "STUD", 32); k.lathe([(0.138, 0.0185), (0.140, 0.0205), (0.182, 0.0205), (0.184, 0.0185)], "STEM", 6, smooth=False)
k.lathe([(0.226, 0.0125), (0.228, 0.0150), (0.246, 0.0150), (0.248, 0.0125)], "STEM", 6, smooth=False); k.lathe([(0.21, 0.0095), (0.265, 0.0095)], "STUD", 24)
k.T = Matrix.Translation((GX, 0, 0.161)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.lathe([(0.018, 0.011), (0.034, 0.011), (0.036, 0.007), (0.052, 0.006), (0.053, 0.006)], "STEM", 24); T = k.T; k.T = T @ Matrix.Translation((0, 0, 0.049)); k.tube([(-0.026, 0.004, 0), (0.026, -0.004, 0)], 0.0042, "STUD", 12, cr=False)
place(k.obj("standpipe"), HM)
GM = Matrix.Translation(HM @ Vector((GX, 0, GZ))) @ Matrix.Rotation(math.radians(-13), 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'X')                   # local z toward the lens, y up
k = Kit(); turn(k, [(-0.034, GR - 0.010), (-0.031, GR - 0.006), (-0.012, GR - 0.004), (0.012, GR - 0.004)], "CASE", 96, cap=False); k.lathe([(-0.035, 0.02), (-0.034, GR - 0.010)], "CASE", 96); k.lathe([(0.0062, GR - 0.006), (0.0064, GR - 0.006)], "DIAL", 96)
turn(k, [(0.008, GR - 0.006), (0.008, GR + 0.004), (0.010, GR + 0.0065), (0.018, GR + 0.0065), (0.0215, GR + 0.004), (0.0225, GR), (0.0215, GR - 0.004), (0.0175, GR - 0.0065), (0.0135, GR - 0.007), (0.008, GR - 0.007)], "BRASS", 160, cap=False)
def tick(a, r0, r1, w):
    k.T = Matrix.Rotation(a, 4, 'Z'); k.add([(-w / 2, r0, 0.0068), (w / 2, r0, 0.0068), (w / 2, r1, 0.0068), (-w / 2, r1, 0.0068)], [(0, 1, 2, 3)], "INK")
for i in range(31): a = math.radians(135 - 9 * i); tick(a, 0.053 if i % 5 == 0 else 0.0575, 0.063, 0.0026 if i % 5 == 0 else 0.0012)
k.T = Matrix.Identity(4); k.lathe([(0.0068, 0.0065), (0.0115, 0.0060), (0.0120, 0.005)], "STUD", 32); place(k.obj("gauge"), GM)
k = Kit(); k.add([(-0.0022, -0.020, 0.0092), (0.0022, -0.020, 0.0092), (0.0018, 0.03, 0.0092), (0.0006, 0.056, 0.0092), (-0.0006, 0.056, 0.0092), (-0.0018, 0.03, 0.0092)], [(0, 1, 2, 3, 4, 5)], "NEEDLE"); needle = k.obj("needle")
k = Kit(); k.lathe([(0.0140, GR - 0.0066), (0.0141, GR - 0.0066)], "PANE", 96); place(k.obj("gauge_glass"), GM)
def needle_at(f): p = 2 * math.pi * (f - 1) / NF; return math.radians(-22 + 5.5 * math.sin(2 * p + 0.5) + 2.6 * math.sin(5 * p + 1.1) + 1.1 * math.sin(9 * p))
# the rack: beams running away from the lens, the lines beside ours
BT = -PR - 0.055; k = Kit()
def hbeam(k, x, y0, y1, w=0.16, h=0.17):
    for z0, z1, hw in ((BT - 0.013, BT, w / 2), (BT - h + 0.013, BT - 0.013, 0.0045), (BT - h, BT - h + 0.013, w / 2)): k.box(x - hw, x + hw, y0, y1, z0, z1, "BEAM", 0.002)
for x in (-0.72, 1.10, 3.4): hbeam(k, x, -0.20, 3.2)
for x in (-0.72, 1.10):
    k.box(x - 0.055, x + 0.055, -0.045, 0.045, BT, BT + 0.010, "BEAM", 0.002); k.box(x - 0.055, x + 0.055, -0.005, 0.005, BT + 0.008, -PR + 0.006, "BEAM", 0.002)
    for yy in (0.36,): k.T = Matrix.Translation((x, yy, BT)); k.tube([(0, -0.065, -0.03), (0, -0.065, 0.06)] + [(0, -0.065 * math.cos(math.pi * i / 12), 0.06 + 0.065 * math.sin(math.pi * i / 12)) for i in range(1, 12)] + [(0, 0.065, 0.06), (0, 0.065, -0.03)], 0.006, "STUD", 12, cr=False); k.T = Matrix.Identity(4)
k.T = Matrix.Translation((0, 0.36, BT + 0.058)) @ XM; turn(k, [(-3.2, 0.057), (6.0, 0.057)], "PIPE", 64)
k.T = Matrix.Translation((0, 0.80, BT + 0.135)) @ XM; k.lathe([(-3.2, 0.13), (6.0, 0.13)], "CLAD", 96)                                    # an insulated line in sheet metal, with its lap joints
for i in range(10): z = -3.0 + 0.92 * i; k.lathe([(z, 0.13), (z + 0.001, 0.1325), (z + 0.045, 0.1325), (z + 0.046, 0.13)], "CLAD", 96, cap=False)
k.T = Matrix.Identity(4); place(k.obj("rack"), HM)
# standing water: a few large drops under the flanges, the pipe and the wheel
def blob(k, q, hang=True): k.lathe([(-q * 1.7, q * 0.10), (-q * 1.55, q * 0.50), (-q * 1.1, q * 0.92), (-q * 0.6, q), (-q * 0.1, q * 0.80), (q * 0.25, q * 0.45), (q * 0.4, q * 0.1)], "WATER", 16)
k = Kit()
for x in (-0.149, -0.121, 0.121, 0.149):
    for a in (-0.42, -0.13, 0.20, 0.50): a += R.uniform(-0.08, 0.08); k.T = Matrix.Translation((x + R.uniform(-0.004, 0.004), FR_ * math.sin(a), -FR_ * math.cos(a))); blob(k, R.uniform(0.0028, 0.0042))
for i in range(15): x = 0.27 + i * 0.085 + R.uniform(-0.03, 0.03); k.T = Matrix.Translation((x, R.uniform(-0.012, 0.0), -PR)); blob(k, R.uniform(0.0026, 0.0044))
for i in range(90):                                                # flat beads standing on the line and the flange faces
    x = R.choice((R.uniform(-0.62, -0.24), R.uniform(0.26, 1.25), R.uniform(0.26, 1.25))); a = R.uniform(-0.15, 1.25); q = R.choice((0.0030, 0.0038, 0.0045, 0.0055, 0.0070)); p = Vector((x, -PR * math.sin(a), PR * math.cos(a)))
    k.T = Matrix.Translation(p) @ Vector((0, -math.sin(a), math.cos(a))).to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((1, R.uniform(1.0, 1.5), 1, 1)); k.lathe([(-0.0004, q), (q * 0.22, q * 0.95), (q * 0.45, q * 0.70), (q * 0.56, q * 0.35), (q * 0.58, q * 0.05)], "WATER", 16)
place(k.obj("drops_still"), HM); k = Kit()
for i in range(26):                                                # and on the bonnet flange
    a = R.uniform(-2.7, -0.4); r = R.choice((0.093, 0.122, 0.121)); z = 0.2296 if r < 0.1 else 0.2292; q = R.choice((0.0028, 0.0036, 0.0046)); k.T = Matrix.Translation((r * math.cos(a), r * math.sin(a), z)); k.lathe([(-0.0004, q), (q * 0.22, q * 0.95), (q * 0.45, q * 0.70), (q * 0.56, q * 0.35), (q * 0.58, q * 0.05)], "WATER", 16)
place(k.obj("drops_bonnet"), SM); k = Kit()
for i in range(9):                                                 # along the lowest part of the wheel's rim
    a = -math.pi / 2 + (i - 4) * 0.21 + R.uniform(-0.05, 0.05); p = SM @ Vector((WR * math.cos(a - YAW * 0.3), WR * math.sin(a - YAW * 0.3), WZ + 0.020)); k.T = Matrix.Translation(p - Vector((0, 0, 0.0125))); blob(k, R.uniform(0.0026, 0.0038))
k.obj("drops_wheel")
# moving drops: each runs down round a flange, hangs, swells and falls
RUN = [(-0.149, 20, 1.05, 0.0072), (0.122, 95, 0.95, 0.0066), (0.150, 170, 1.15, 0.0074), (-0.121, 245, 0.90, 0.0066), (0.149, 40, 0.80, 0.0064), (-0.150, 150, 1.10, 0.0070)]      # x on the pipe, first frame, start angle, size
RUNF, HANG, FALL = 62, 34, 12; movers = []
for i, r_ in enumerate(RUN): k = Kit(); blob(k, 1.0); movers.append(k.obj("run_%d" % i))
def mover_at(i, f):
    """Location, scale and tilt of drop i; before and after its run it waits, tiny, inside the flange."""
    x, f0, a0, q = RUN[i]; t = (f - f0) % NF; o = lambda a, r: HM @ Vector((x, -r * math.sin(a), r * math.cos(a)))
    if t > RUNF + HANG + FALL: return o(math.pi, 0.12), (1e-4,) * 3, 0.0
    if t <= RUNF:
        u = t / RUNF; s = u * u * (3 - 2 * u) * 0.75 + 0.25 * u + 0.022 * math.sin(4 * math.pi * u); a = a0 + (math.pi - 0.05 - a0) * s; g = min(1, t / 10); return o(a, FR_ + 0.0002), (q * g, q * g, q * g * 1.5), a
    if t <= RUNF + HANG: u = (t - RUNF) / HANG; return o(math.pi - 0.05, FR_), (q * (1 + 0.12 * u), q * (1 + 0.12 * u), q * (1.5 - 0.5 * math.sin(math.pi * min(1, u * 1.5)) * 0.5 + 0.35 * u * u)), math.pi
    d = (t - RUNF - HANG) / FPS; return o(math.pi - 0.05, FR_) - Vector((0, 0, 4.905 * d * d)), (q,) * 3, math.pi
# ── the camera's fixed numbers (the plant is placed through them) ────────────
DIST, CAMZ, AIMX, AIMZ, LENS, FSTOP = 3.6, 0.045, 0.0, 0.250, 75, 8.0
GROUND = -6.0
# ── the plant: every part carries its own dull colour, and the lamps are a list ──
class Plant(Kit):
    def __init__(s): super().__init__(); s.lamps = []; s.glow = []
    def lamp(s, p, col, power, r=0.24, seen=True): s.lamps.append((tuple(p), col, power)); s.glow.append((tuple(p), col, r)) if seen else None
PL = Plant(); NA, WH = (1.0, 0.64, 0.33), (0.98, 0.90, 0.76)       # sodium, and white discharge or LED work lamps
GREY, PALE, RUSTY, DARK, ALU = (0.20, 0.20, 0.19), (0.36, 0.35, 0.32), (0.16, 0.10, 0.07), (0.07, 0.075, 0.075), (0.42, 0.42, 0.41)
def at(sx, dist, dz=0.0): q = dist / DIST; return sx * q, dist - DIST                       # where it stands in the picture (metres at the valve) to the world
def high(top, dist): return CAMZ + (top - CAMZ) * dist / DIST
def fit(p, d, col, power, r=0.24):
    """A lamp on a bracket with a hood over it, d the way it leans out."""
    p = Vector(p); d = Vector(d); q = p + d * 0.7 + Vector((0, 0, 0.5)); PL.T = Matrix.Identity(4); PL.bar(p, p + Vector((0, 0, 0.6)), 0.08, DARK); PL.bar(p + Vector((0, 0, 0.6)), q + Vector((0, 0, 0.28)), 0.06, DARK)
    PL.T = Matrix.Translation(q + Vector((0, 0, 0.12))); PL.lathe([(0.0, 0.36), (0.14, 0.20), (0.2, 0.08)], DARK, 10); PL.T = Matrix.Identity(4); PL.lamp(q, col, power, r)
def rail(pts, h=1.1):
    for z in (0.55, h): PL.tube([Vector(p) + Vector((0, 0, z)) for p in pts], 0.045, GREY, 5, cr=False)
    for p in pts: PL.bar(p, Vector(p) + Vector((0, 0, h)), 0.06, GREY)
def deck(x, y, z, r0, a0, a1, w=1.7, lamps=2, lit=26.0):
    """A round platform on brackets, with a handrail and lamps, from angle a0 to a1."""
    n = max(6, int((a1 - a0) / 0.26)); A_ = [a0 + (a1 - a0) * i / n for i in range(n + 1)]; ring = lambda r, zz: [(x + r * math.cos(a), y + r * math.sin(a), zz) for a in A_]
    vs = ring(r0, z) + ring(r0 + w, z) + ring(r0 + w, z - 0.2) + ring(r0, z - 0.2); m = n + 1; PL.T = Matrix.Identity(4)
    PL.add(vs, [(b * m + i, b * m + i + 1, ((b + 1) % 4) * m + i + 1, ((b + 1) % 4) * m + i) for b in range(4) for i in range(n)], GREY); rail(ring(r0 + w - 0.08, z))
    for i in range(0, n + 1, 3): c, s_ = math.cos(A_[i]), math.sin(A_[i]); PL.bar((x + r0 * c, y + r0 * s_, z - 1.1), (x + (r0 + w) * c, y + (r0 + w) * s_, z - 0.2), 0.08, GREY)
    for j in range(lamps): a = a0 + (a1 - a0) * (j + 0.5) / lamps; c, s_ = math.cos(a), math.sin(a); fit((x + (r0 + w) * c, y + (r0 + w) * s_, z + 1.1), (c * 0.3, s_ * 0.3, 0), WH if R.random() < 0.5 else NA, lit)
def shell(x, y, z0, z1, r0, r1, col, seg=28, dome=True, dz=0.8):
    n = max(1, int((z1 - z0) / dz)); PL.T = Matrix.Translation((x, y, 0)); prof = [(z0 + (z1 - z0) * i / n, r0 + (r1 - r0) * i / n) for i in range(n + 1)]
    if dome: prof += [(z1 + 0.5 * r1 * math.sin(t), r1 * math.cos(t)) for t in (0.3, 0.6, 0.9, 1.2, 1.5)]
    PL.lathe(prof, col, seg); PL.T = Matrix.Identity(4)
def ladder(x, y, r, a, z0, z1):
    c, s_ = math.cos(a), math.sin(a); o = Vector((x + (r + 0.22) * c, y + (r + 0.22) * s_, 0)); t = Vector((-s_, c, 0)); n = Vector((c, s_, 0))
    for sd in (-1, 1): PL.bar(o + t * 0.26 * sd + Vector((0, 0, z0)), o + t * 0.26 * sd + Vector((0, 0, z1 + 1.0)), 0.08, PALE)
    z = z0 + 0.4
    while z < z1: PL.bar(o - t * 0.26 + Vector((0, 0, z)), o + t * 0.26 + Vector((0, 0, z)), 0.05, PALE); z += 0.6
    z = z0 + 2.4
    while z < z1: PL.tube([o + (t * math.cos(b) * 0.42 + n * math.sin(b) * 0.75) + Vector((0, 0, z)) for b in [math.pi * i / 6 for i in range(7)]], 0.04, PALE, 4, cr=False); z += 1.2
def column(sx, top, dist, dia, decks, col=PALE, pipe=1, neck=0.0, face=-1.9):
    """A distillation column: skirt, shell with weld bands, part-round platforms, caged ladder, the overhead pipe down its side."""
    x, y = at(sx, dist); H_ = high(top, dist); r = dia / 2; z1 = H_ - 0.5 * r - 2.0
    if neck: shell(x, y, GROUND, GROUND + (z1 - GROUND) * neck, r * 1.35, r * 1.35, col, dome=False); zc = GROUND + (z1 - GROUND) * neck; shell(x, y, zc, zc + 2.2, r * 1.35, r, col, dome=False, dz=0.5); shell(x, y, zc + 2.2, z1, r, r, col)
    else: shell(x, y, GROUND, z1, r, r, col)
    PL.T = Matrix.Translation((x, y, 0)); z = GROUND + 5.0
    while z < z1: rr = r * 1.35 if neck and z < zc else r; PL.lathe([(z, rr), (z + 0.03, rr + 0.09), (z + 0.22, rr + 0.09), (z + 0.25, rr)], col, 28, cap=False) if not neck or not zc < z < zc + 2.4 else None; z += 4.6
    zs = [GROUND + (z1 - GROUND) * t for t in decks]; last = GROUND
    for i, z in enumerate(zs):
        rr = r * 1.35 if neck and z < zc else r; a0 = face - 1.7 + 0.5 * (i % 2); full = i == len(zs) - 1; deck(x, y, z, rr, a0 if not full else 0, a0 + 2.9 if not full else 2 * math.pi, lamps=2 if not full else 4); ladder(x, y, rr, face + (0.55 if i % 2 else -0.45), last, z); last = z
    for j in range(pipe):                                          # overhead line: out of the top, over, and down the side
        a = face + (1.25 if j == 0 else -1.35); rp = 0.36 if j == 0 else 0.2; c, s_ = math.cos(a), math.sin(a); o = r * (1.4 if neck else 1.0) + 1.65; zt = z1 + 0.5 * r + 1.1
        PL.tube([(x, y, z1 + 0.4 * r), (x, y, zt - 0.2), (x + 0.5 * c, y + 0.5 * s_, zt + 0.25), (x + (o - 0.5) * c, y + (o - 0.5) * s_, zt + 0.25), (x + o * c, y + o * s_, zt - 0.3)] + [(x + o * c, y + o * s_, zt - 0.3 - (zt - GROUND) * i / 40) for i in range(1, 40)], rp, ALU, 12, step=0.5)
    return x, y, z1
def tower_frame(sx, top, dist, w, d, levels, vessels=True, lit=30.0):
    """An open steel structure: legs, beams, bracing, grating floors with rails and lamps, drums on the floors."""
    x, y = at(sx, dist); H_ = high(top, dist); h = (H_ - GROUND) / levels; X = (x - w / 2, x, x + w / 2); Y = (y - d / 2, y + d / 2)
    for a in X:
        for b in Y: 
            for i in range(levels): PL.bar((a, b, GROUND + h * i), (a, b, GROUND + h * (i + 1)), 0.34, GREY)
    for i in range(1, levels + 1):
        z = GROUND + h * i; nx = 8
        for ix in range(nx): PL.box(X[0] - 0.5 + (w + 1) * ix / nx, X[0] - 0.5 + (w + 1) * (ix + 1) / nx, Y[0] - 0.5, Y[1] + 0.5, z - 0.14, z, GREY, 0.01)
        for b in Y: PL.bar((X[0], b, z - 0.3), (X[2], b, z - 0.3), 0.34, GREY)
        for a in X: PL.bar((a, Y[0], z - 0.3), (a, Y[1], z - 0.3), 0.3, GREY)
        rail([(X[0] - 0.5 + (w + 1) * j / 6, Y[0] - 0.5, z) for j in range(7)]); rail([(X[0] - 0.5, Y[0] - 0.5 + (d + 1) * j / 4, z) for j in range(5)])
        s_ = i % 2; PL.bar((X[s_], Y[0], z - h), (X[s_ + 1], Y[0], z), 0.18, GREY); PL.bar((X[0], Y[0], z - h * s_), (X[0], Y[1], z - h * (1 - s_)), 0.18, GREY)
        for j in range(2): fit((X[0] + w * (0.22 + 0.56 * j) + R.uniform(-0.6, 0.6), Y[0] - 0.5, z + 1.1), (0, -0.4, 0), WH if R.random() < 0.4 else NA, lit)
        if vessels and i < levels:
            r = min(0.30 * h, 1.3); PL.T = Matrix.Translation((x + R.uniform(-0.3, 0.3) * w * 0.3, y, z + r + 0.4)) @ XM; L_ = w * R.uniform(0.28, 0.4)
            PL.lathe([(-L_ - 0.4 * r, r * 0.2), (-L_ - 0.3 * r, r * 0.7), (-L_, r)] + [(-L_ + 2 * L_ * q / 8, r) for q in range(1, 9)] + [(L_ + 0.3 * r, r * 0.7), (L_ + 0.4 * r, r * 0.2)], R.choice((PALE, ALU, GREY)), 18); PL.T = Matrix.Identity(4)
    return x, y, H_
def bridge(p, q, z, n, pipes=6, w=3.6, lit=22.0):
    """A pipe bridge from p to q: trestles, two layers of lines, lamps underneath."""
    p, q = Vector((*p, 0)), Vector((*q, 0)); d = (q - p).normalized(); s_ = Vector((-d.y, d.x, 0)); L_ = (q - p).length; U = Vector((0, 0, 1))
    for i in range(n + 1):
        c = p + d * L_ * i / n
        for sd in (-1, 1): PL.bar(c + s_ * sd * w / 2 + U * GROUND, c + s_ * sd * w / 2 + U * (z + 2.2), 0.34, GREY)
        for zz in (z - 0.3, z + 1.7): PL.bar(c - s_ * (w / 2 + 0.4) + U * zz, c + s_ * (w / 2 + 0.4) + U * zz, 0.3, GREY)
        if i < n: PL.bar(c - s_ * w / 2 + U * (z - 0.3), c + d * L_ / n - s_ * w / 2 + U * (z + 1.7), 0.16, GREY); fit(c + d * L_ / n * 0.5 - s_ * (w / 2 + 0.3) + U * (z + 2.0), -s_ * 0.4, WH if R.random() < 0.3 else NA, lit)
    for j in range(pipes):
        u = -w / 2 + 0.35 + (w - 0.7) * (j % (pipes // 2)) / (pipes // 2 - 1); r = R.choice((0.16, 0.22, 0.32)); a = p + s_ * u + U * ((z if j < pipes // 2 else z + 2.0) + r - 0.12); m = max(2, int(L_ / 1.5))
        PL.tube([a + d * (L_ * i / m) for i in range(m + 1)], r, R.choice((ALU, PALE, GREY)), 10, cr=False)
def sphere(sx, dist, r):
    x, y = at(sx, dist); zc = GROUND + r + 5.0; PL.T = Matrix.Translation((x, y, zc)); PL.lathe([(-r * math.cos(math.pi * i / 26), max(0.02, r * math.sin(math.pi * i / 26))) for i in range(27)], PALE, 48); PL.T = Matrix.Identity(4)
    for i in range(12): a = 2 * math.pi * i / 12; c, s_ = math.cos(a), math.sin(a); PL.tube([(x + r * c, y + r * s_, GROUND + (zc - GROUND) * j / 6) for j in range(7)], 0.3, GREY, 8, cr=False); b = a + math.pi / 6; PL.bar((x + r * c, y + r * s_, GROUND + 0.6), (x + r * math.cos(a + math.pi / 6 * 2), y + r * math.sin(a + math.pi / 6 * 2), zc - 1.4), 0.1, GREY)
    pts = []                                                      # the stair winding up to the crown
    for i in range(31): a = -2.9 + 2.6 * i / 30; e = -0.05 + 1.5 * i / 30; pts.append((x + (r + 0.5) * math.cos(e) * math.cos(a), y + (r + 0.5) * math.cos(e) * math.sin(a), zc + (r + 0.35) * math.sin(e)))
    PL.tube(pts, 0.16, GREY, 5, cr=False); rail(pts[::2]); deck(x, y, zc + r + 0.3, 0.1, 0, 2 * math.pi, 1.9, 2, 20.0)
    deck(x, y, zc - 0.3, r, -math.pi - 0.2, 0.2, 1.4, 5, 34.0)
    for a, c, w_ in ((-2.75, NA, 150.0), (-0.55, WH, 110.0)): PL.lamp((x + (r + 4.5) * math.cos(a), y + (r + 4.5) * math.sin(a), zc + 2.0), c, w_, seen=False)
def tank(sx, dist, r, h):
    x, y = at(sx, dist); shell(x, y, GROUND, GROUND + h, r, r, PALE, 56, dome=False); PL.T = Matrix.Translation((x, y, 0)); PL.lathe([(GROUND + h, r), (GROUND + h + r * 0.12, 0.3)], GREY, 56)
    for z in (0.35, 0.7, 1.0): PL.lathe([(GROUND + h * z - 0.12, r + 0.02), (GROUND + h * z - 0.10, r + 0.16), (GROUND + h * z, r + 0.16), (GROUND + h * z + 0.02, r)], GREY, 56, cap=False)
    PL.T = Matrix.Identity(4); pts = [(x + (r + 0.6) * math.cos(a), y + (r + 0.6) * math.sin(a), GROUND + h * i / 24) for i, a in ((i, -2.6 + 1.7 * i / 24) for i in range(25))]; PL.tube(pts, 0.14, GREY, 5, cr=False); rail(pts[::2])
    for i in range(24): a = -math.pi + math.pi * i / 23; PL.bar((x + r * math.cos(a), y + r * math.sin(a), GROUND + h), (x + r * math.cos(a), y + r * math.sin(a), GROUND + h + 1.1), 0.06, GREY)
    for a in (-2.4, -1.2): fit((x + r * math.cos(a), y + r * math.sin(a), GROUND + h + 0.8), (0.4 * math.cos(a), 0.4 * math.sin(a), 0), NA, 45.0)
def stack(sx, top, dist, r0, r1, col=GREY):
    x, y = at(sx, dist); H_ = high(top, dist); shell(x, y, GROUND, H_, r0, r1, col, 24, dome=False)
    for t in (0.62, 0.93): z = GROUND + (H_ - GROUND) * t; deck(x, y, z, r0 + (r1 - r0) * t, 0, 2 * math.pi, 1.0, 3)
    return x, y, H_
# the layout, front to back; the first number of each is where it stands across the picture
c1 = column(0.340, 0.640, 176, 3.4, (0.22, 0.42, 0.60, 0.78, 0.97), PALE, 2)
c2 = column(0.455, 0.470, 190, 2.6, (0.30, 0.55, 0.77, 0.96), ALU, 1, face=-1.3)
c3 = column(0.590, 0.690, 205, 4.4, (0.18, 0.34, 0.50, 0.66, 0.82, 0.97), PALE, 2, neck=0.38, face=-1.6)
tower_frame(0.735, 0.330, 168, 9.5, 8.0, 4)
c4 = column(0.815, 0.560, 196, 2.8, (0.25, 0.48, 0.72, 0.96), ALU, 1)
tower_frame(0.445, 0.235, 160, 8.5, 7.0, 3)
c5 = column(-0.775, 0.575, 188, 3.6, (0.24, 0.44, 0.62, 0.80, 0.97), PALE, 1, face=-1.2)
tower_frame(-0.640, 0.270, 172, 8.0, 7.0, 3)
stack(-0.875, 0.68, 260, 2.4, 1.7)
sphere(-0.045, 158, 6.4)
tank(-0.42, 215, 11, 11.5); tank(-0.06, 260, 13, 12.5)
c6 = column(0.235, 0.400, 290, 3.0, (0.3, 0.55, 0.78, 0.96), GREY, 1)
c7 = column(0.165, 0.300, 310, 2.6, (0.3, 0.55, 0.78, 0.96), GREY, 1, face=-1.2)
tower_frame(-0.17, 0.235, 300, 14, 9, 4, lit=24.0)
stack(0.700, 0.60, 330, 2.2, 1.5)
bridge(at(-0.95, 150), at(1.05, 146), GROUND + 7.0, 16)
bridge(at(0.10, 235), at(0.98, 225), GROUND + 12.0, 9)
# far flare stack: a slim pipe held by a lattice, small and steady
FX, FY = at(-0.030, 520); FZ = high(0.500, 520); PL.bar((FX, FY, GROUND), (FX, FY, FZ), 0.7, GREY)
for i in range(16):
    z0, z1 = GROUND + (FZ - 8 - GROUND) * i / 16, GROUND + (FZ - 8 - GROUND) * (i + 1) / 16; w0, w1 = 3.4 - 2.4 * i / 16, 3.4 - 2.4 * (i + 1) / 16
    for sd in (-1, 1): PL.bar((FX + sd * w0, FY - 1, z0), (FX + sd * w1, FY - 1, z1), 0.35, GREY)
    s_ = 1 if i % 2 else -1; PL.bar((FX + s_ * w0, FY - 1, z0), (FX - s_ * w1, FY - 1, z1), 0.22, GREY)
PL.lamp((FX, FY - 1.5, FZ + 2.5), (1.0, 0.45, 0.14), 160.0, seen=False)
for i in range(18):                                               # street lamps and work lamps on the ground between the units
    d_ = R.uniform(150, 330); fit((*at(-0.95 + 1.95 * i / 17 + R.uniform(-0.03, 0.03), d_), GROUND + (hp := R.uniform(4.5, 10))), (0.0, -0.5, 0), WH if i % 2 == 0 else NA, 45.0, 0.26); p = PL.lamps[-1][0]; PL.bar((p[0], p[1] + 0.5, GROUND), (p[0], p[1] + 0.5, GROUND + hp), 0.14, GREY)
for x_, y_ in ((-9, 52), (4, 60), (17, 70), (-24, 85), (33, 95)): PL.lamp((x_, y_, GROUND + 5.0), WH if x_ == 4 else NA, 120.0, seen=False)
nx, ny = 160, 200                                                   # the yard: wet concrete
gx = np.linspace(-90, 130, nx); gy = np.linspace(20, 420, ny); PL.T = Matrix.Identity(4)
PL.add([(float(a), float(b), GROUND) for b in gy for a in gx], [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)], (0.10, 0.10, 0.095))

HAZE = np.array([0.0060, 0.0072, 0.0082]); HAZE_LOW = np.array([0.020, 0.0125, 0.0065])
def bake():
    """The lamps' light on every face, worked out here: colour x falloff x angle, plus the sky and the lit air in between."""
    me = bpy.data.meshes.new("plant"); me.from_pydata(PL.v, [], PL.f); me.polygons.foreach_set("use_smooth", PL.sm); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); me.update()
    n = len(me.polygons); C_ = np.empty(n * 3); Nn = np.empty(n * 3); tot = np.empty(n, dtype=np.int32); me.polygons.foreach_get("center", C_); me.polygons.foreach_get("normal", Nn); me.polygons.foreach_get("loop_total", tot); C_ = C_.reshape(-1, 3); Nn = Nn.reshape(-1, 3)
    g = C_[:, 2] <= GROUND + 1e-4; Nn[g] = (0, 0, 1); alb = np.array(PL.m); E_ = np.zeros((n, 3))
    for p, col, pw in PL.lamps:
        d = np.array(p) - C_; r2 = (d ** 2).sum(1); near = r2 < 45 ** 2; d, r2 = d[near], r2[near]; r = np.sqrt(r2); c = (d * Nn[near]).sum(1) / r; down = np.clip(0.75 + 0.5 * d[:, 2] / r, 0.18, 1.0)      # hooded lamps throw most of it down
        E_[near] += (pw * np.clip(0.88 * c + 0.12, 0.0, 1) * down / (r2 + 0.9) * 0.75)[:, None] * np.array(col)
    E_ += (0.5 + 0.5 * Nn[:, 2:3]) * np.array([0.010, 0.014, 0.018]); out = alb * E_ / math.pi
    dist = np.linalg.norm(C_ - np.array([0, -DIST, CAMZ]), axis=1); f = (1 - np.exp(-dist / 620.0))[:, None]; low = np.exp(-np.clip(C_[:, 2] - GROUND, 0, None) / 16.0)[:, None]
    out = out * (1 - f) + (HAZE + HAZE_LOW * low) * f; ca = me.color_attributes.new("lit", 'FLOAT_COLOR', 'CORNER'); ca.data.foreach_set("color", np.repeat(np.c_[out, np.ones(n)], tot, axis=0).astype(np.float32).ravel())
    m = bpy.data.materials.new("plant"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); at_ = N.new("ShaderNodeAttribute"); at_.attribute_name = "lit"; P = geo(N).outputs["Position"]
    st = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, scaled(N, L, P, (1, 1, 0.16)), 2.6, 4.0, 0.6), 0.3, 0.7, 0.90, 1.06), rng(N, L, noise(N, L, P, 0.35, 3.0, 0.6), 0.3, 0.7, 0.75, 1.2)); e = N.new("ShaderNodeEmission"); L.new(at_.outputs["Color"], e.inputs[0]); L.new(st, e.inputs[1]); L.new(e.outputs[0], N["Material Output"].inputs[0])
    m.cycles.emission_sampling = 'NONE'; me.materials.append(m); sc.collection.objects.link(bpy.data.objects.new("plant", me)); print("plant: %d faces, %d lamps" % (n, len(PL.lamps)))
bake()
def emis(name, build):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); L.new(build(N, L), N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
def sheet(name, quads, mat, cols=None):
    """Upright sheets facing the lens: quads = [(centre, half width, half height)], uv from -1 to 1."""
    vs, uv = [], []
    for p, hw, hh in quads: vs += [(p[0] - hw, p[1], p[2] - hh), (p[0] + hw, p[1], p[2] - hh), (p[0] + hw, p[1], p[2] + hh), (p[0] - hw, p[1], p[2] + hh)]; uv += [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], [tuple(range(i, i + 4)) for i in range(0, len(vs), 4)]); u = me.uv_layers.new(name="UVMap"); u.data.foreach_set("uv", np.array(uv, dtype=np.float32).ravel())
    if cols: c = me.color_attributes.new("lit", 'FLOAT_COLOR', 'CORNER'); c.data.foreach_set("color", np.repeat(np.array([(*q, 1.0) for q in cols], dtype=np.float32), 4, axis=0).ravel())
    me.materials.append(mat); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
# the lamps themselves: a glowing envelope in its hood, and a faint halo in the damp air round the brighter ones
k = Kit(); bulbs = {NA: [], WH: []}
for p, col, r in PL.glow: bulbs[col].append((p, r))
for nm, col, st in (("bulb_sodium", NA, 4.6), ("bulb_white", WH, 4.0)):
    def b_(N, L, col=col, st=st): e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = st; return e.outputs[0]
    MATS[nm] = emis(nm, b_)
    for p, r in bulbs[col]: k.T = Matrix.Translation(p); k.lathe([(-r * math.cos(math.pi * i / 6), max(0.01, r * math.sin(math.pi * i / 6))) for i in range(7)], nm, 10)
k.obj("bulbs")
def additive(N, L, col, strength):
    e = N.new("ShaderNodeEmission"); L.new(strength, e.inputs[1]); (L.new(col, e.inputs[0]) if not isinstance(col, tuple) else setattr(e.inputs[0], "default_value", (*col, 1))); t = N.new("ShaderNodeBsdfTransparent"); a = N.new("ShaderNodeAddShader"); L.new(e.outputs[0], a.inputs[0]); L.new(t.outputs[0], a.inputs[1]); return a.outputs[0]
def uvs(N, L): s = sep(N, L, N.new("ShaderNodeTexCoord").outputs["UV"]); return s[0], s[1]
def halo(N, L):
    u, v = uvs(N, L); r = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', u, u), mth(N, L, 'MULTIPLY', v, v))); a = N.new("ShaderNodeAttribute"); a.attribute_name = "lit"
    return additive(N, L, a.outputs["Color"], mth(N, L, 'MULTIPLY', mth(N, L, 'POWER', rng(N, L, r, 0.0, 1.0, 1.0, 0.0), 2.6), 0.085))
sheet("halos", [((p[0], p[1] - 0.6, p[2]), 3.4, 3.4) for p, c, r in PL.glow], emis("halo", halo), [c for p, c, r in PL.glow])
# steam and flame: noise sampled on a circle along the height, so it climbs whole periods and closes the loop
CLOCK = []
def climb(N, L, x, z, period, turns, seed, scale, detail=3.0, rough=0.55):
    """Noise at (x, z) metres that rises by turns whole periods in a loop."""
    v = N.new("ShaderNodeValue"); CLOCK.append((v, turns)); a = mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', z, 2 * math.pi / period), v.outputs[0]); rad = period / (2 * math.pi)
    c = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'ADD', x, seed), c.inputs[0]); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'COSINE', a), rad), c.inputs[1]); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'SINE', a), rad), c.inputs[2]); return noise(N, L, c.outputs[0], scale, detail, rough)
def steam(hw, hh, w0, w1, lean, seed, dens, glow, turns=1, period=26.0):
    """A plume in a sheet of half size hw, hh: w0 wide at the vent, w1 at the top, leaning lean metres; lit from below by the lamps."""
    def build(N, L):
        u, v = uvs(N, L); t = rng(N, L, v, -1, 1, 0, 1); z = mth(N, L, 'MULTIPLY', t, 2 * hh); x = mth(N, L, 'MULTIPLY', u, hw)
        w = mth(N, L, 'ADD', w0, mth(N, L, 'MULTIPLY', mth(N, L, 'POWER', t, 0.75), w1 - w0)); x = mth(N, L, 'SUBTRACT', x, mth(N, L, 'ADD', -hw * 0.55, mth(N, L, 'MULTIPLY', mth(N, L, 'POWER', t, 1.5), lean)))
        big = climb(N, L, x, z, period, turns, seed, 0.17, 1.0); x2 = mth(N, L, 'ADD', x, mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', big, 0.5), 7.0), t))
        q = mth(N, L, 'DIVIDE', x2, w); body = mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', q, q), -1.0)); n1 = climb(N, L, x2, z, period, turns, seed + 31, 0.42, 4.0, 0.58)
        puff = rng(N, L, mth(N, L, 'ADD', n1, mth(N, L, 'MULTIPLY', body, 0.30)), 0.52, 0.86, 0.0, 1.0); fade = mth(N, L, 'MULTIPLY', rng(N, L, t, 0.0, 0.04, 0.0, 1.0), mth(N, L, 'POWER', rng(N, L, t, 0.15, 1.0, 1.0, 0.0), 1.2))
        al = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', puff, rng(N, L, body, 0.03, 0.35, 0.0, 1.0)), mth(N, L, 'MULTIPLY', fade, dens)); lit = mth(N, L, 'ADD', 0.10, mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', t, -3.2)))
        side = rng(N, L, mth(N, L, 'ADD', q, mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', n1, 0.5), 5.0)), -1.2, 1.2, 1.35, 0.45); e = N.new("ShaderNodeEmission"); L.new(mix(N, L, rng(N, L, t, 0.0, 0.75, 0.0, 1.0), [1.0, 0.66, 0.36, 1], [0.62, 0.66, 0.70, 1]), e.inputs[0]); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', lit, side), glow), e.inputs[1])
        tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); L.new(al, mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); return mx.outputs[0]
    return build
def plume(name, sx, base, dist, hw, hh, w0, w1, lean, dens, glow, layers=3):
    x, y = at(sx, dist); z = high(base, dist)
    for i in range(layers): sheet(name + str(i), [((x + hw * 0.55, y + 1.3 * i, z + hh), hw, hh)], emis(name + str(i), steam(hw, hh, w0 * (1 + 0.2 * i), w1 * (1 + 0.15 * i), lean, 7.3 + 41 * i + 100 * sx, dens, glow)))
    return x, y, z
v1 = plume("steam_a", 0.700, 0.335, 164, 13, 13.0, 0.9, 5.0, 11.0, 0.95, 0.80); v2 = plume("steam_b", -0.600, 0.275, 168, 10, 9.0, 0.7, 3.6, 9.0, 0.85, 0.62, 2)
def flame(N, L):
    """A small steady flare: a soft tongue that leans and wavers."""
    u, v = uvs(N, L); t = rng(N, L, v, -1, 1, 0, 1); n1 = climb(N, L, u, mth(N, L, 'MULTIPLY', t, 3.0), 4.0, 9, 3.0, 0.8, 1.0); n2 = climb(N, L, u, mth(N, L, 'MULTIPLY', t, 3.0), 4.0, 14, 9.0, 2.0, 1.0)
    x = mth(N, L, 'SUBTRACT', u, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', mth(N, L, 'POWER', t, 1.4), 0.30), mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', n1, 0.5), t), 1.5)))
    w = mth(N, L, 'MULTIPLY', mth(N, L, 'POWER', mth(N, L, 'MULTIPLY', rng(N, L, t, 0.02, 0.10, 0.25, 1.0), rng(N, L, t, 0.12, 0.92, 1.0, 0.0)), 0.7), mth(N, L, 'ADD', 0.24, mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', n2, 0.5), 0.35)))
    b = rng(N, L, mth(N, L, 'SUBTRACT', w, mth(N, L, 'ABSOLUTE', x)), 0.0, 0.16, 0.0, 1.0); c = mix(N, L, b, [1.0, 0.24, 0.04, 1], [1.0, 0.58, 0.20, 1]); return additive(N, L, c, mth(N, L, 'MULTIPLY', b, 5.5))
sheet("flare", [((FX, FY - 2, FZ + 3.9), 3.6, 4.0)], emis("flame", flame)); sheet("flare_halo", [((FX + 0.6, FY - 3, FZ + 3.0), 17, 17)], bpy.data.materials["halo"], [(1.0, 0.40, 0.12)])

# ── light on the valve: a sodium lamp up on the left, a white work lamp behind on the right, a little night sky ──
def area(name, col, energy, size, loc, target, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'ELLIPSE'; l.size = size; l.size_y = sy or size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
area("rack_lamp", (1.0, 0.69, 0.40), 98, 0.40, (-1.75, -2.1, 1.6), (-0.3, -0.1, 0.12))
area("work_lamp", (0.86, 0.93, 1.0), 40, 0.45, (1.7, 1.9, 1.5), (-0.2, 0, 0.1))
area("sky_soft", (0.62, 0.80, 0.95), 20, 2.4, (2.7, -2.5, 2.4), (-0.1, 0, 0.1), sy=1.6)
area("yard_bounce", (1.0, 0.74, 0.50), 14, 1.6, (-0.6, -2.2, -1.5), (-0.2, 0, -0.05), sy=0.8)
area("bezel_card", (1.0, 0.86, 0.66), 2.2, 0.35, (-0.75, -1.9, 1.40), (0.12, 0.1, 0.33), sy=0.5)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; s = sep(N, L, D); el = s[2]; rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, el, -0.05, 0.95, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#2b231b"), (0.055, "#33291e"), (0.10, "#262623"), (0.16, "#1a2229"), (0.24, "#131d26"), (1.0, "#0e1720")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
cl = noise(N, L, scaled(N, L, D, (1.0, 1.0, 4.5)), 8.0, 5.0, 0.56); cc = mix(N, L, rng(N, L, el, 0.0, 0.20, 0.0, 1.0), lin("#4a3a29"), lin("#25303a")); L.new(mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, cl, 0.44, 0.66, 0.0, 0.8), rng(N, L, el, 0.0, 0.08, 0.5, 1.0)), rp.outputs[0], cc), N["Background"].inputs[0]); N["Background"].inputs[1].default_value = 1.0

# ── camera: a closed ellipse; every moving part keyed on every frame, past both ends of the loop ──
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.1; cam.clip_end = 20000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = LENS; cam.dof.aperture_fstop = FSTOP
AIM, FOCUS = Vector((AIMX, 0, AIMZ)), Vector((-0.30, -0.13, 0.1))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph); loc = Vector((AIMX + 0.085 * math.sin(ph), -DIST + 0.10 * push, CAMZ + 0.02 * push)); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1)))
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m" % (a[0] - b[0]).length, "needle %.2e" % (needle_at(1) - needle_at(NF + 1)), "drops", max((mover_at(i, 1)[0] - mover_at(i, NF + 1)[0]).length for i in range(len(RUN)))); raise SystemExit
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    M = GM @ Matrix.Rotation(needle_at(f), 4, 'Z'); q = M.to_euler(); needle.location = M.translation; needle.rotation_euler = q; needle.keyframe_insert("location", frame=f); needle.keyframe_insert("rotation_euler", frame=f)
    for v_, t_ in CLOCK: v_.outputs[0].default_value = 2 * math.pi * t_ * (f - 1) / NF; v_.outputs[0].keyframe_insert("default_value", frame=f)
    for i, o in enumerate(movers):
        loc, sc_, a = mover_at(i, f); fade = min(1.0, max(0.0, (math.pi - a) / 1.0)); o.location = loc; o.scale = sc_; o.rotation_euler = (Matrix.Rotation(YAW, 4, 'Z') @ Matrix.Rotation((a - math.pi / 2) * fade, 4, 'X')).to_euler()
        for c in ("location", "scale", "rotation_euler"): o.keyframe_insert(c, frame=f)
# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 3; cy.transparent_max_bounces = 24
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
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
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
