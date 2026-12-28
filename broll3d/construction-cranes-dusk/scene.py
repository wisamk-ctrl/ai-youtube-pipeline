"""construction-cranes-dusk, Blender Cycles: a crane's hook block with a bundle of reinforcement bars, low over the deck of a wide
concrete building under construction, two tower cranes behind it, early dusk.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything that moves is a pure function of the frame number:
  - hook block, ropes and load swing as a pendulum of ROPE metres, whose natural period is exactly one loop (10 s);
  - the hook with its load turns slowly to one side and back; the far cranes slew a few degrees and come back;
  - a dust sheet on the building stirs (two shape-key pairs, whole cycles); the camera drifts on a closed ellipse.
Gold appears once: the six-sided brass grease cap on the sheave axle.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check the moving values at frames 1 and 301 and stop.

Units are metres, at real size. The camera stands near the origin, CZ above the deck (z = 0), and looks along +y; the hook hangs at
y = HY. The building's grid is turned by GA. An invented site: no texture files, logos, labels, digits or letters.
"""
import argparse, math, os, random, time
import bpy, bmesh
from mathutils import Vector, Matrix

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
ROPE = 9.81 * (10.0 / (2 * math.pi)) ** 2           # 24.85 m: a pendulum this long swings once in 10 s
CZ, HX, HY, AXZ = 1.20, -0.46, 6.1, 2.04            # camera height; the hook block's place; height of its sheave axle
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
HAZE = [v * 0.62 for v in lin("#a08a70")[:3]] + [1]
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
def haze(m, reach):
    """Evening air: seen from the lens, a surface fades toward the horizon's colour with distance. Cheap, and free of noise."""
    N, L = m.node_tree.nodes, m.node_tree.links; out = N["Material Output"]; b = N["Principled BSDF"]
    lp = N.new("ShaderNodeLightPath"); f = mth(N, L, 'SUBTRACT', 1.0, mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', lp.outputs["Ray Length"], -1.0 / reach)))
    f = mth(N, L, 'MULTIPLY', f, lp.outputs["Is Camera Ray"]); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = HAZE; e.inputs[1].default_value = 1.0
    mx = N.new("ShaderNodeMixShader"); L.new(f, mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0]); return m
def paint_mat(name, col, rough=0.42, dirt="#3b3630", streak=0.55, rust=0.0, own=False, peel=0.0002):
    """Weathered enamel on steel: a slight orange peel, rain streaks down upright faces, dust above, rust at chips."""
    m, N, L, b = new_mat(name); G = geo(N); P = ocoord(N) if own else G.outputs["Position"]; up = sep(N, L, G.outputs["Normal"])[2]
    s = noise(N, L, scaled(N, L, P, (1, 1, 0.03)), 42.0, 4.0, 0.62); big = noise(N, L, P, 2.6, 4.0, 0.6); fine = noise(N, L, P, 70.0, 3.0, 0.65)
    side = rng(N, L, mth(N, L, 'ABSOLUTE', up), 0.25, 0.7, 1.0, 0.0)
    f = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, s, 0.44, 0.62, 0.0, streak), side), rng(N, L, big, 0.35, 0.6, 0.35, 1.0))
    c = mix(N, L, rng(N, L, big, 0.3, 0.7, 0.0, 0.45), lin(col), [v * 0.70 for v in lin(col)[:3]] + [1]); c = mix(N, L, f, c, lin(dirt))
    c = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, up, 0.4, 0.9, 0.0, 0.6), rng(N, L, fine, 0.35, 0.65, 0.4, 1.0)), c, lin("#6d675c"))
    if rust:
        ch = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 24.0, 5.0, 0.72), 0.635, 0.655, 0.0, 1.0), rust); c = mix(N, L, ch, c, lin("#4a2a18")); L.new(mth(N, L, 'ADD', rng(N, L, big, 0.3, 0.7, rough - 0.08, rough + 0.12), mth(N, L, 'MULTIPLY', ch, 0.4)), b.inputs["Roughness"])
    else: L.new(rng(N, L, big, 0.3, 0.7, rough - 0.08, rough + 0.12), b.inputs["Roughness"])
    L.new(c, b.inputs["Base Color"]); bump(N, L, b, fine, peel, 0.5); return m
def metal(name, col, rough, var=0.10, scale=60.0, tarnish="#4c4a46", tk=0.5, stretch=(1, 1, 1), bmp=0.00015, met=1.0):
    m, N, L, b = new_mat(name); P = ocoord(N); b.inputs["Metallic"].default_value = met
    g = noise(N, L, scaled(N, L, P, stretch), scale, 4.0, 0.62); big = noise(N, L, P, 17.0, 4.0, 0.62)
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - var, rough + var), rng(N, L, big, 0.45, 0.72, 0.0, 0.16)), b.inputs["Roughness"])
    L.new(mix(N, L, rng(N, L, big, 0.42, 0.70, 0.0, tk), lin(col), lin(tarnish)), b.inputs["Base Color"]); bump(N, L, b, g, bmp, 0.6); return m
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

def galv(name, col="#a3a9ac", rough=0.36, dirt=0.62, rust=0.45):
    """Hot-dip galvanised steel after some years: spangle, dull white bloom, dark rain streaks, a little rust where it chipped."""
    m, N, L, b = new_mat(name); G = geo(N); P = ocoord(N); b.inputs["Metallic"].default_value = 0.82
    v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 105.0; L.new(P, v.inputs["Vector"]); cell = sep(N, L, v.outputs["Color"])[0]
    big = noise(N, L, P, 5.5, 4.0, 0.62); mid = noise(N, L, P, 26.0, 4.0, 0.65); fine = noise(N, L, P, 160.0, 3.0, 0.6); st = noise(N, L, scaled(N, L, P, (1, 1, 0.045)), 60.0, 4.0, 0.65)
    c = mix(N, L, cell, [x * 0.88 for x in lin(col)[:3]] + [1], [x * 1.06 for x in lin(col)[:3]] + [1])
    bloom = mth(N, L, 'MULTIPLY', rng(N, L, big, 0.40, 0.68, 0.0, 0.6), rng(N, L, mid, 0.30, 0.70, 0.35, 1.0)); c = mix(N, L, bloom, c, lin("#8b8f8f"))
    ds = mth(N, L, 'MULTIPLY', rng(N, L, st, 0.44, 0.74, 0.0, dirt), rng(N, L, big, 0.66, 0.34, 0.3, 1.0)); c = mix(N, L, ds, c, lin("#25231f"))
    rs = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, mid, 0.60, 0.76, 0.0, 1.0), rng(N, L, st, 0.42, 0.55, 0.2, 1.0)), rust); c = mix(N, L, rs, c, lin("#4b2d1b"))
    L.new(c, b.inputs["Base Color"]); r = mth(N, L, 'ADD', rng(N, L, cell, 0, 1, rough - 0.09, rough + 0.09), mth(N, L, 'MULTIPLY', mth(N, L, 'ADD', bloom, mth(N, L, 'ADD', ds, rs)), 0.28)); L.new(r, b.inputs["Roughness"])
    bump(N, L, b, mth(N, L, 'ADD', fine, mth(N, L, 'MULTIPLY', mid, 1.6)), 0.0006, 0.45); return m
def rubber(name, col="#111314", rough=0.42):
    """Black cable jacket: dust on top, a slight waviness, chalky from the sun."""
    m, N, L, b = new_mat(name); G = geo(N); P = ocoord(N); n = noise(N, L, P, 30.0, 4.0, 0.65); up = sep(N, L, G.outputs["Normal"])[2]
    d = mth(N, L, 'MULTIPLY', rng(N, L, up, 0.0, 0.9, 0.10, 0.65), rng(N, L, n, 0.35, 0.65, 0.2, 1.0)); L.new(mix(N, L, d, lin(col), lin("#5a564c")), b.inputs["Base Color"]); L.new(rng(N, L, n, 0.3, 0.7, rough - 0.08, rough + 0.18), b.inputs["Roughness"]); bump(N, L, b, n, 0.0008, 0.4); return m
RED = []
def emis(name, col, s, camera_only=False):
    """A lit part. It is never sampled as a light: the lamps beside it do the lighting."""
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin("#0a0a0a"); b.inputs["Emission Color"].default_value = lin(col); b.inputs["Emission Strength"].default_value = s
    m.cycles.emission_sampling = 'NONE'; return m
def pane(name, tint, gloss=0.10):
    """Flat glass without refraction: a tinted see-through part and a mirror part."""
    m, N, L, b = new_mat(name); t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = lin(tint); g = N.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = 0.04
    x = N.new("ShaderNodeMixShader"); x.inputs[0].default_value = gloss; L.new(t.outputs[0], x.inputs[1]); L.new(g.outputs[0], x.inputs[2]); L.new(x.outputs[0], N["Material Output"].inputs[0]); return m
def brass():
    """Cast brass, one even tone, turned duller in the corners of the casting only."""
    m, N, L, b = new_mat("brass"); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0; g = noise(N, L, P, 220.0, 3.0, 0.6)
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.03; ao.samples = 4
    L.new(mix(N, L, rng(N, L, ao.outputs["AO"], 0.35, 0.95, 0.75, 0.0), lin("#cfa75a"), lin("#54421f")), b.inputs["Base Color"]); L.new(rng(N, L, g, 0.3, 0.7, 0.27, 0.37), b.inputs["Roughness"]); bump(N, L, b, g, 0.0003, 0.5); return m
def concrete(name, col):
    m, N, L, b = new_mat(name); G = geo(N); P = G.outputs["Position"]; z = sep(N, L, P)[2]
    big = noise(N, L, P, 0.9, 5.0, 0.62); fine = noise(N, L, P, 34.0, 4.0, 0.65); st = noise(N, L, scaled(N, L, P, (1, 1, 0.04)), 7.0, 4.0, 0.62)
    c = mix(N, L, rng(N, L, big, 0.3, 0.7, 0.0, 0.7), lin(col), [v * 0.6 for v in lin(col)[:3]] + [1]); c = mix(N, L, rng(N, L, st, 0.46, 0.70, 0.0, 0.28), c, lin("#24241f"))
    damp = rng(N, L, mth(N, L, 'ADD', z, mth(N, L, 'MULTIPLY', big, 0.7)), 0.45, 0.80, 0.55, 0.0); c = mix(N, L, damp, c, lin("#191a18"))      # splashed and still wet at the foot
    L.new(c, b.inputs["Base Color"]); L.new(rng(N, L, damp, 0.0, 0.55, 0.85, 0.40), b.inputs["Roughness"]); bump(N, L, b, fine, 0.002, 0.5); return m
def crane_paint(name, col):
    """Thick enamel on a hook block that has worked for years: worn to steel along the edges, chipped, dark grease round the axle and below it."""
    m, N, L, b = new_mat(name); P = ocoord(N); s = sep(N, L, P)
    ny = mth(N, L, 'ABSOLUTE', sep(N, L, N.new("ShaderNodeTexCoord").outputs["Normal"])[1]); edge = mth(N, L, 'MULTIPLY', mth(N, L, 'GREATER_THAN', ny, 0.25), mth(N, L, 'LESS_THAN', ny, 0.95))      # the chamfers: where paint goes first
    big = noise(N, L, P, 7.0, 4.0, 0.62); mid = noise(N, L, P, 38.0, 5.0, 0.70); fine = noise(N, L, P, 120.0, 3.0, 0.6)
    st = noise(N, L, scaled(N, L, P, (1, 1, 0.06)), 34.0, 4.0, 0.65)
    w = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', edge, 0.17), mth(N, L, 'ADD', mid, mth(N, L, 'MULTIPLY', big, 0.22)))
    chip = rng(N, L, w, 0.765, 0.785, 0.0, 1.0); prim = rng(N, L, w, 0.735, 0.75, 0.0, 1.0)
    c = mix(N, L, rng(N, L, big, 0.3, 0.7, 0.0, 0.6), lin(col), [v * 0.78 for v in lin(col)[:3]] + [1]); c = mix(N, L, rng(N, L, st, 0.54, 0.74, 0.0, 0.22), c, lin("#33261d"))
    r2 = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s[0], s[0]), mth(N, L, 'MULTIPLY', s[2], s[2])))
    gr = mth(N, L, 'MULTIPLY', rng(N, L, mth(N, L, 'ADD', r2, mth(N, L, 'MULTIPLY', big, 0.10)), 0.125, 0.20, 0.85, 0.0), 1.0)
    run = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, mth(N, L, 'ABSOLUTE', s[0]), 0.03, 0.10, 0.75, 0.0), rng(N, L, s[2], -0.02, -0.08, 0.0, 1.0)), rng(N, L, st, 0.38, 0.60, 0.0, 1.0)); gr = mth(N, L, 'MAXIMUM', gr, run)
    c = mix(N, L, prim, c, lin("#4a3a30")); c = mix(N, L, chip, c, lin("#4f4a45")); c = mix(N, L, gr, c, lin("#0f0c0a")); L.new(c, b.inputs["Base Color"]); L.new(mth(N, L, 'MULTIPLY', chip, 0.7), b.inputs["Metallic"])
    r = mth(N, L, 'ADD', rng(N, L, big, 0.3, 0.7, 0.44, 0.58), mth(N, L, 'MULTIPLY', gr, -0.10)); L.new(r, b.inputs["Roughness"])
    bump(N, L, b, mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', fine, 0.35), chip), 0.0005, 0.7); return m
def rebar_mat():
    m, N, L, b = new_mat("rebar"); P = ocoord(N); big = noise(N, L, P, 5.0, 4.0, 0.65); mid = noise(N, L, P, 45.0, 4.0, 0.65); b.inputs["Metallic"].default_value = 0.55
    c = mix(N, L, rng(N, L, mid, 0.35, 0.65, 0.0, 1.0), lin("#4b4e50"), lin("#6e6a66")); c = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, big, 0.42, 0.66, 0.0, 0.8), rng(N, L, mid, 0.35, 0.6, 0.4, 1.0)), c, lin("#6b4028"))
    L.new(c, b.inputs["Base Color"]); L.new(rng(N, L, mid, 0.3, 0.7, 0.42, 0.62), b.inputs["Roughness"]); return m
def wood(name, a, c_, sc_=(0.05, 1, 1), rough=0.75):
    m, N, L, b = new_mat(name); P = ocoord(N); g = noise(N, L, scaled(N, L, P, sc_), 60.0, 4.0, 0.65); big = noise(N, L, P, 1.7, 4.0, 0.62)
    c = mix(N, L, rng(N, L, g, 0.35, 0.65, 0.0, 1.0), lin(a), lin(c_)); c = mix(N, L, rng(N, L, big, 0.42, 0.68, 0.0, 0.65), c, lin("#2c2823")); L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; bump(N, L, b, g, 0.0010, 0.4); return m
def deck_mat():
    """Power-floated slab some weeks old: pale curing clouds, cement dust, pour joints, a few places still damp."""
    m, N, L, b = new_mat("deck"); P = geo(N).outputs["Position"]; q = N.new("ShaderNodeMapping"); q.inputs["Rotation"].default_value = (0, 0, -GA); L.new(P, q.inputs[0]); s = sep(N, L, q.outputs[0])
    big = noise(N, L, P, 0.45, 5.0, 0.60); mid = noise(N, L, P, 2.8, 5.0, 0.66); fine = noise(N, L, P, 24.0, 4.0, 0.6); sw = noise(N, L, scaled(N, L, q.outputs[0], (1, 0.12, 1)), 3.5, 4.0, 0.6)
    c = mix(N, L, rng(N, L, mid, 0.3, 0.7, 0.0, 1.0), lin("#5f5c55"), lin("#87827a")); c = mix(N, L, rng(N, L, sw, 0.45, 0.70, 0.0, 0.5), c, lin("#a39d92"))
    damp = rng(N, L, mth(N, L, 'ADD', big, mth(N, L, 'MULTIPLY', mid, 0.16)), 0.60, 0.70, 0.0, 0.85); c = mix(N, L, damp, c, lin("#26241f"))
    jn = mth(N, L, 'MINIMUM', mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', mth(N, L, 'FRACT', mth(N, L, 'DIVIDE', s[0], 4.5)), 0.5)), mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', mth(N, L, 'FRACT', mth(N, L, 'DIVIDE', s[1], 6.0)), 0.5)))
    c = mix(N, L, rng(N, L, jn, 0.0016, 0.004, 0.85, 0.0), c, lin("#1a1816")); L.new(c, b.inputs["Base Color"]); L.new(rng(N, L, damp, 0.0, 0.85, 0.74, 0.36), b.inputs["Roughness"]); bump(N, L, b, fine, 0.0015, 0.4); return m
def cloth():
    """Woven dust sheet: lets part of the lamp light behind it through."""
    m, N, L, b = new_mat("sheet"); P = ocoord(N); n = noise(N, L, P, 1.6, 4.0, 0.6); c = mix(N, L, rng(N, L, n, 0.35, 0.65, 0.0, 1.0), lin("#b9c0bd"), lin("#94a09c")); L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.8
    t = N.new("ShaderNodeBsdfTranslucent"); L.new(c, t.inputs[0]); x = N.new("ShaderNodeMixShader"); x.inputs[0].default_value = 0.5; L.new(b.outputs[0], x.inputs[1]); L.new(t.outputs[0], x.inputs[2]); L.new(x.outputs[0], N["Material Output"].inputs[0]); return m

GA = math.radians(16.0); AIR = 750.0; R = random.Random(5)
MATS = dict(PAINT=crane_paint("block_paint", "#b8481d"), WEIGHT=crane_paint("block_weight", "#3a3c3b"), STEEL=metal("worn_steel", "#8d8a86", 0.34, tarnish="#35302b", tk=0.75), FORGED=metal("forged_hook", "#5d5a57", 0.42, scale=45.0, tarnish="#241f1b", tk=0.8, bmp=0.0004),
    ROPE=metal("wire_rope", "#77746e", 0.42, scale=90.0, tarnish="#1c1916", tk=0.8), CHAIN=metal("chain", "#66645f", 0.38, scale=70.0, tarnish="#2a231d", tk=0.7), ZINC=metal("zinc_bolts", "#9a9fa2", 0.36, scale=140.0, tk=0.8), BRASS=brass(), REBAR=rebar_mat(), GREASE=plain("grease", "#0d0a08", 0.30),
    DECK=deck_mat(), CONC=haze(concrete("concrete", "#8f8a80"), AIR), CONC2=haze(concrete("soffit", "#7d776c"), AIR), PLY=wood("form_ply", "#5a3d26", "#6d4c30", (0.05, 1, 1), 0.5), TIMBER=wood("timber", "#75664f", "#9a8a6f", (0.05, 1, 1)), BEARER=wood("bearer", "#6f604a", "#94836a", (0.03, 1, 1)), PLANK=wood("drum_wood", "#75634b", "#94805f", (1, 1, 0.05)),
    PROP=haze(paint_mat("props", "#6a6f70", 0.5, rust=0.6), AIR), CABLE=rubber("cable"), GALV=galv("duct", "#7f8587", 0.46), LAMPBODY=plain("lamp_body", "#23262a", 0.45), LAMPGLASS=pane("lamp_glass", "#f3e6d2", 0.12), ELEMENT=emis("lamp_element", "#ffb668", 16.0), REFL=emis("reflector", "#ffb070", 1.3),
    CRANE=haze(paint_mat("crane_paint_far", "#a07a3c", 0.55, streak=0.4), AIR), CRANE2=haze(paint_mat("crane_paint_far2", "#7a7d7a", 0.55, streak=0.4), AIR), CWT=haze(plain("counterweight", "#8a867b", 0.9), AIR), CABIN=haze(plain("cabin", "#c4bfb0", 0.6), AIR), CABPOST=haze(plain("cab_posts", "#2b2e2f", 0.6), AIR), CABGLOW=emis("cab_lining", "#ffc794", 0.26), CWT2=haze(plain("counterweight2", "#66625a", 0.9), AIR), LAND=haze(plain("land", "#1b1f1a", 1.0, spec=0.1), AIR), SHEET=cloth())

# ── small shapes used by the hook ────────────────────────────────────────────
def rounded(pts, r, n=5):
    """A polygon with its corners rounded by about r."""
    out = []; m = len(pts)
    for i in range(m):
        a, b, c = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % m]); u, v = a - b, c - b; q = min(r, u.length * 0.45, v.length * 0.45); p0, p1 = b + u.normalized() * q, b + v.normalized() * q
        for k_ in range(n + 1): t = k_ / n; w = p0 * (1 - t) ** 2 + b * 2 * t * (1 - t) + p1 * t * t; out.append((w.x, w.y))
    return out
def smooth_path(P, step):
    P = [Vector(p) for p in P]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for k_ in range(step): t = k_ / step; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
    return C + [P[-2]]
def planar_sweep(k, pts, mat, seg=20, flat=1.0, closed=False):
    """pts = [(x, z, r)] in the local xz plane; the section is r in the plane and r * flat across it."""
    n = len(pts); vs = []
    for i, (x, z, r) in enumerate(pts):
        a, b = (pts[i - 1], pts[(i + 1) % n]) if closed else (pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]); t = Vector((b[0] - a[0], b[1] - a[1])).normalized(); nx, nz = -t.y, t.x
        for j in range(seg): q = 2 * math.pi * j / seg; vs.append((x + nx * r * math.cos(q), r * flat * math.sin(q), z + nz * r * math.cos(q)))
    fs = [(i * seg + j, i * seg + (j + 1) % seg, ((i + 1) % n) * seg + (j + 1) % seg, ((i + 1) % n) * seg + j) for i in range(n if closed else n - 1) for j in range(seg)]; k.add(vs, fs, mat, True)
    if not closed: k.add(vs[:seg], [tuple(range(seg))], mat); k.add(vs[-seg:], [tuple(range(seg))], mat)
def link(k, M, ln, wd_, d, mat, seg=10):
    """One chain link: a round-ended loop, outer length ln along local z, outer width wd_ along local x."""
    T = k.T; k.T = M; r = wd_ / 2 - d / 2; h = ln / 2 - wd_ / 2; pts = [(r * math.cos(math.pi * i / 9), h + r * math.sin(math.pi * i / 9), d / 2) for i in range(10)] + [(-r * math.cos(math.pi * i / 9), -h - r * math.sin(math.pi * i / 9), d / 2) for i in range(10)]; planar_sweep(k, pts, mat, seg, 1.0, True); k.T = T
def frame_to(p, d, roll): return Matrix.Translation(p) @ Vector(d).to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, 'Z')
def chain(k, p, q, pitch=0.046, d=0.012):
    p, q = Vector(p), Vector(q); n = max(1, round((q - p).length / pitch)); u = (q - p) / n
    for i in range(n): link(k, frame_to(p + u * (i + 0.5), u, math.pi / 2 * (i % 2) + 0.35), u.length + 2 * d * 0.92, 0.042, d, "CHAIN")
def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = loc; o.parent = parent; return o

# ── the hook block. Local: origin on the sheave axle, x across, y along the axle, z up ──
BYAW = math.radians(-30)
piv = empty("pivot", None, (HX, HY, AXZ + ROPE - 1.2)); blk = empty("block", piv, (0, 0, -(ROPE - 1.2))); blk.rotation_euler[2] = BYAW
k = Kit(); UP = lambda y, s=-1: k.face((0, y, 0), (1, 0, 0) if s < 0 else (-1, 0, 0), (0, s, 0))      # local x across, y up, z out of the cheek
arc = [(0.165 * math.cos(a), 0.165 * math.sin(a)) for a in [math.radians(8 + 164 * i / 16) for i in range(17)]]
cheek = arc + rounded([(-0.165, 0.02), (-0.235, -0.09), (-0.235, -0.22), (-0.13, -0.475), (0.13, -0.475), (0.235, -0.22), (0.235, -0.09), (0.165, 0.02)], 0.035)
wt = rounded([(0.085, -0.130), (0.150, -0.085), (0.222, -0.105), (0.222, -0.215), (0.135, -0.430), (0.085, -0.430)], 0.022)      # ballast slabs, one each side of the strap
strap = rounded([(-0.060, 0.0), (0.060, 0.0), (0.052, -0.455), (-0.052, -0.455)], 0.020)
for sg in (-1, 1):
    UP(sg * 0.098, sg); k.loft(cheek, 0.0, 0.024, "PAINT", 0.006); k.loft(strap, 0.0242, 0.040, "PAINT", 0.003)
    for m_ in (-1, 1):
        k.loft([(m_ * x, z) for x, z in wt], 0.0245, 0.072, "PAINT", 0.008)
        for x, z in ((0.192, -0.135), (0.112, -0.375)): k.hexa(m_ * x, z, 0.072, "ZINC", 0.013, 0.012, R.random(), stud=0.006)
    T = k.T; k.lathe([(0.024, 0.104), (0.046, 0.104), (0.050, 0.100)], "STEEL", 64, smooth=False)
    for i in range(6): a = math.pi / 3 * i + 0.3; k.hexa(0.082 * math.cos(a), 0.080 * math.sin(a), 0.050, "ZINC", 0.0085, 0.008, a, washer=False, stud=0.003)
    k.T = T @ Matrix.Translation((0, -0.405, 0)); k.lathe([(0.024, 0.044), (0.056, 0.044), (0.060, 0.040)], "STEEL", 48, smooth=False); k.box(-0.085, 0.085, 0.030, 0.052, 0.040, 0.050, "STEEL", 0.003)
    for x in (-0.068, 0.068): k.hexa(x, 0.041, 0.050, "ZINC", 0.0095, 0.008, R.random(), washer=False)
    k.T = T
    if sg < 0:                                                                                        # the brass grease cap: a thick turned cap with a rolled edge, a step and its nipple
        k.lathe([(0.048, 0.064), (0.056, 0.064), (0.060, 0.060)], "BRASS", 72); hx = rounded([(0.060 * math.cos(math.pi / 3 * q + .2), 0.060 * math.sin(math.pi / 3 * q + .2)) for q in range(6)], 0.010); k.loft(hx, 0.058, 0.100, "BRASS", 0.006)
for x, z in ((-0.195, -0.115), (0.195, -0.115), (-0.12, -0.445), (0.12, -0.445)): k.along((x, -0.10, z), (0, 1, 0)); k.lathe([(0, 0.014), (0.20, 0.014)], "STEEL", 24)      # spacers between the cheeks
for y in (-0.047, 0.047):                                                                             # two grooved sheaves
    k.along((0, y, 0), (0, 1, 0)); k.lathe([(-0.036, 0.05), (-0.036, 0.075), (-0.013, 0.080), (-0.012, 0.195), (-0.030, 0.212), (-0.034, 0.250), (-0.031, 0.254), (-0.026, 0.252), (-0.012, 0.226), (0.0, 0.2205), (0.012, 0.226), (0.026, 0.252), (0.031, 0.254), (0.034, 0.250), (0.030, 0.212), (0.012, 0.195), (0.013, 0.080), (0.036, 0.075), (0.036, 0.05)], "STEEL", 120)
k.at(); k.box(-0.075, 0.075, -0.095, 0.095, -0.455, -0.355, "FORGED", 0.012); k.obj("hook_block").parent = blk
k = Kit()
for y in (-0.047, 0.047): k.at(0, y, 0); k.tube([(-0.2325, 0, 9.0), (-0.2325, 0, 1.0)] + [(-0.2325, 0, 1.0 - 0.02 * i) for i in range(1, 50)] + [(-0.2325 * math.cos(math.pi * i / 40), 0, -0.2325 * math.sin(math.pi * i / 40)) for i in range(41)] + [(0.2325, 0, 0.02 * i) for i in range(1, 51)] + [(0.2325, 0, 9.0)], 0.0115, "ROPE", 36, cr=False, strands=6, lay=0.13)
k.obj("ropes").parent = blk

# ── hook, latch, master link, chains and the bundle of bars: they turn together under the block ──
hk = empty("swivel", blk, (0, 0, 0)); k = Kit()
k.lathe([(-0.510, 0.040), (-0.505, 0.058), (-0.482, 0.060), (-0.478, 0.052), (-0.470, 0.052)], "STEEL", 48)
H0 = -0.500; HP = [(0, 0, .031), (0, -.05, .033), (.016, -.092, .037), (.064, -.145, .042), (.098, -.205, .048), (.094, -.275, .053), (.050, -.330, .056), (-.010, -.345, .055), (-.068, -.318, .050), (-.106, -.262, .041), (-.120, -.205, .030), (-.130, -.165, .020), (-.140, -.142, .009)]
planar_sweep(k, [(p.x, H0 + p.y, p.z) for p in smooth_path(HP, 7)], "FORGED", 28, 0.78)
la, lb = Vector((-0.010, 0, H0 - 0.078)), Vector((-0.104, 0, H0 - 0.188)); u = (lb - la); ln = u.length; k.along(la, u); k.T = k.T                 # spring latch: a pressed strip closing the hook's mouth
k.T = Matrix.Translation(la) @ Matrix((Vector((0, 1, 0)), u.normalized().cross(Vector((0, 1, 0))), u.normalized())).transposed().to_4x4()
k.box(-0.018, 0.018, -0.0035, 0.0035, -0.012, ln + 0.004, "STEEL", 0.0015)
for x in (-0.0195, 0.0165): k.box(x, x + 0.003, -0.012, 0.014, -0.014, ln * 0.55, "STEEL", 0.001)
k.along((la.x, -0.046, la.z), (0, 1, 0)); k.lathe([(0, 0.0085), (0.092, 0.0085)], "ZINC", 6, smooth=False); k.along((la.x, -0.017, la.z), (0, 1, 0))
k.tube([(0.0135 * math.cos(a), 0.0135 * math.sin(a), 0.034 * a / (2 * math.pi * 5)) for a in [2 * math.pi * i / 16 for i in range(81)]], 0.0026, "ZINC", 8, cr=False); k.at()
MLZ = H0 - 0.345 + 0.055 + 0.010; ML = 0.235; link(k, Matrix.Translation((-0.008, 0, MLZ + 0.010 - ML / 2)) @ Matrix.Rotation(math.pi / 2, 4, 'Z'), ML, 0.135, 0.021, "CHAIN", 16)
BZ, BR_, BL = -1.600, 0.085, 1.36; mb = Vector((-0.008, 0, MLZ - ML + 0.020))
for sg in (-1, 1):
    y = sg * 0.43; top = Vector((0, y, BZ + BR_ + 0.030)); chain(k, mb + Vector((0, sg * 0.030, 0.004)), top)
    nl = 14; rr = BR_ + 0.014                                                                         # the leg wraps the bundle and closes on itself
    for i in range(nl): a = 2 * math.pi * i / nl; link(k, frame_to((rr * math.cos(a), y + 0.004 * math.sin(3 * a), BZ + rr * math.sin(a)), (-math.sin(a), 0, math.cos(a)), math.pi / 2 * (i % 2) + 0.5), 2 * math.pi * rr / nl + 0.022, 0.040, 0.012, "CHAIN")
k.obj("hook_and_chains").parent = hk
k = Kit(); pit = 0.0262
for i in range(-5, 6):
    for j in range(-5, 6):
        x, z = (i + 0.5 * (j % 2)) * pit, j * pit * 0.866
        if math.hypot(x, z) > BR_ - 0.013: continue
        o_ = R.uniform(-0.055, 0.055); n = 880; seg = 12; vs = []; ph0 = R.random() * 6; bw = R.uniform(-0.004, 0.004)
        for a in range(n + 1):
            t = -1 + 2 * a / n; y = BL * t + o_; sag = -0.030 * max(0.0, abs(t) - 0.28) ** 2 / 0.52; run = y / 0.0185
            for q in range(seg): an = 2 * math.pi * q / seg; rib = max(0.0, math.sin(2 * math.pi * run + 1.3 * math.cos(an) + ph0)) ** 2 * abs(math.cos(an)) ** 0.5; r = 0.0112 + 0.0016 * rib; vs.append((x + bw * t * t * 2 + r * math.sin(an), y, BZ + z + sag + r * math.cos(an)))
        k.add(vs, [(a * seg + q, a * seg + (q + 1) % seg, (a + 1) * seg + (q + 1) % seg, (a + 1) * seg + q) for a in range(n) for q in range(seg)], "REBAR", True); k.add(vs[:seg], [tuple(range(seg))], "STEEL"); k.add(vs[-seg:], [tuple(range(seg))], "STEEL")
for y in (-1.12, -1.10, 0.0, 0.018, 1.10, 1.125):                                                      # wire ties
    pts = [((BR_ + 0.002) * math.cos(2 * math.pi * i / 40), y + 0.008 * math.sin(2 * math.pi * i / 40), BZ - (0.030 * max(0, abs(y) / BL - 0.28) ** 2 / 0.52) + (BR_ + 0.002) * math.sin(2 * math.pi * i / 40)) for i in range(41)]; k.tube(pts, 0.0028, "REBAR", 8, cr=False)
k.obj("bars").parent = hk

# ── the deck, the formwork edge with its starter bars, timbers to land the load on ──
k = Kit(); k.box(-60, 60, -8, 130, -0.35, 0.0, "DECK", 0.01); k.obj("deck")
GM = Matrix.Rotation(GA, 4, 'Z'); GO = Matrix.Translation((8.6, 25.0, 0)) @ GM                         # the building's own axes: x to the right, y away from the lens
k = Kit(); FM = Matrix.Translation((2.95, 6.6, 0)) @ GM
def fbox(*a, **q): k.T = FM; k.box(*a, **q)
fbox(-0.021, 0.0, 0, 12, 0.0, 0.30, "PLY", 0.002); fbox(-0.071, -0.0215, 0, 12, 0.215, 0.285, "TIMBER", 0.003); fbox(-0.071, -0.0215, 0, 12, 0.0, 0.05, "TIMBER", 0.003)
for i in range(19): y = 0.3 + 0.62 * i; fbox(-0.118, -0.0715, y, y + 0.07, 0.0, 0.30 + R.uniform(-.01, .02), "TIMBER", 0.003); k.T = FM @ Matrix.Translation((-0.115, y + 0.035, 0.25)) @ Matrix.Rotation(math.radians(-140), 4, 'Y'); k.box(-0.022, 0.022, -0.025, 0.025, 0.0, 0.37, "TIMBER", 0.003)
k.obj("formwork")
k = Kit()
def ribbed(p, q, r, seg=8):
    p, q = Vector(p), Vector(q); n = int((q - p).length / 0.0075); k.T = FM; vs = []; u = (q - p).normalized(); a_ = u.orthogonal().normalized(); b_ = u.cross(a_)
    for i in range(n + 1):
        for j in range(seg): an = 2 * math.pi * j / seg; rr = r * (1 + 0.13 * max(0, math.sin(2 * math.pi * i / 3 + math.cos(an)))); vs.append(p.lerp(q, i / n) + (a_ * math.cos(an) + b_ * math.sin(an)) * rr)
    k.add(vs, [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(n) for j in range(seg)], "REBAR", True); k.add(vs[-seg:], [tuple(range(seg))], "STEEL")
for x in (0.09, 0.36):
    for i in range(46): y = 0.2 + 0.24 * i + R.uniform(-.012, .012); ribbed((x, y, -0.02), (x + R.uniform(-.015, .015), y + R.uniform(-.02, .02), 1.06 + R.uniform(-.03, .03)), 0.0105)
    for z in (0.42, 0.78): ribbed((x - 0.022, 0, z), (x - 0.022, 11.6, z + 0.01), 0.008)
k.obj("starter_bars")
k = Kit()
for i in range(9): k.at(R.uniform(-4, 1.8), R.uniform(8.5, 13), 0, R.random() * 3); k.box(-R.uniform(.1, .35), R.uniform(.1, .35), -0.03, 0.03, 0.0, 0.035, "TIMBER", 0.002)
k.obj("timbers")
for x, y, a in ((-0.95, 6.75, 0.75), (0.02, 7.40, 0.70)):                                              # two squared timbers to land the load on
    k = Kit(); k.box(-0.65, 0.65, -0.05, 0.05, 0.0, 0.10, "BEARER", 0.006); k.obj("bearer", (x, y, 0)).rotation_euler[2] = a + math.pi / 2
# a column cage waiting for its forms
k = Kit(); k.T = CM = Matrix.Translation((4.05, 13.2, 0)) @ GM
for a, b_ in ((-.24, -.24), (0, -.24), (.24, -.24), (.24, 0), (.24, .24), (0, .24), (-.24, .24), (-.24, 0)): k.tube([(a, b_, 0), (a + 0.01, b_, 3.35 + R.uniform(-.05, .05))], 0.016, "REBAR", 10, cr=False)
for i in range(15): z = 0.15 + 0.2 * i; k.tube([(-.26, -.26, z), (.26, -.26, z + .01), (.26, .26, z), (-.26, .26, z + .01), (-.26, -.26, z)], 0.008, "REBAR", 8, cr=False)
k.obj("column_cage")

# ── what waits on the deck: cable drums, ventilation ducts, a work lamp ──────
def drum(x, y, rz, r=0.95, w=0.95):
    k = Kit(); B = Matrix.Translation((x, y, r)) @ Matrix.Rotation(rz, 4, 'Z')
    for sg in (-1, 1):
        n = 13; pw = 2 * r / n
        for i in range(n):
            a = -r + pw * i; xs = [a + 0.003 + (pw - 0.006) * q / 8 for q in range(9)]; hs = [math.sqrt(max(0.0, r * r - q * q)) for q in xs]; y0 = sg * w / 2
            k.T = B @ Matrix(((1, 0, 0, 0), (0, 0, -1, y0 + (0.03 if sg > 0 else 0)), (0, 1, 0, 0), (0, 0, 0, 1))); k.loft([(x_, -h_) for x_, h_ in zip(xs, hs)] + [(x_, h_ + 1e-4) for x_, h_ in reversed(list(zip(xs, hs)))], 0.0, 0.03, "PLANK", 0.002)
        k.T = B @ Matrix.Rotation(-sg * math.pi / 2, 4, 'X').inverted(); T = k.T
        k.T = T @ Matrix.Translation((0, 0, -(w / 2 + 0.03) if False else (w / 2 + 0.03))); k.lathe([(0, 0.13), (0.008, 0.13), (0.010, 0.125)], "GALV", 40, smooth=False); k.lathe([(0.0101, 0.045), (0.0105, 0.045)], "GREASE", 30)
        for i in range(6): a = math.pi / 3 * i; k.hexa(r * 0.42 * math.cos(a), r * 0.42 * math.sin(a), 0, "ZINC", 0.02, 0.018, a)
    k.T = B @ Matrix.Rotation(math.pi / 2, 4, 'X'); n = 17; pr = []
    for i in range(n): c = -w / 2 + w * (i + 0.5) / n; pr += [(c + w / n / 2 * math.sin(t) , 0.72 * r + w / n / 2 * math.cos(t)) for t in (-1.4, -0.8, 0, 0.8, 1.4)]
    k.lathe(pr, "CABLE", 72, cap=False); k.obj("cable_drum")
drum(-4.55, 15.2, math.radians(-38)); drum(-3.15, 18.4, math.radians(-30)); drum(-6.9, 19.5, math.radians(-46))
def duct(k, M, r=0.40, l=2.6):
    """A length of spiral-seam ventilation duct lying along local y: thin wall, a rolled seam, a collar at each end."""
    T = k.T; k.T = M @ Matrix.Rotation(-math.pi / 2, 4, 'X'); seg = 72; n = int(l / 0.02); vs = []
    for i in range(n + 1):
        for j in range(seg): a = 2 * math.pi * j / seg; q = (i * 0.02 / 0.16 - j / seg) % 1.0; rr = r + 0.007 * math.exp(-((q - .5) / .09) ** 2); vs.append((rr * math.cos(a), rr * math.sin(a), i * 0.02))
    k.add(vs, [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(n) for j in range(seg)], "GALV", True); k.lathe([(0, r - .006), (l, r - .006)], "GALV", seg, cap=False)
    for z in (0.0, l - .05): k.lathe([(z, r - .006), (z, r + .030), (z + .006, r + .032), (z + .010, r + .012), (z + .05, r + .010), (z + .05, r)], "GALV", seg, cap=False)
    k.T = T
k = Kit(); DM = Matrix.Translation((1.05, 13.9, 0.10)) @ Matrix.Rotation(math.radians(-24), 4, 'Z')
for x, z in ((0, .43), (.88, .43), (.44, 1.19)): duct(k, DM @ Matrix.Translation((x, R.uniform(-.12, .12), z)))
k.T = DM
for y in (0.4, 2.1): k.box(-0.55, 1.45, y, y + 0.1, -0.10, 0.0, "TIMBER", 0.004); k.box(-0.52, -0.40, y, y + .1, 0.0, .12, "TIMBER", .004); k.box(1.28, 1.40, y, y + .1, 0.0, .12, "TIMBER", .004)
k.obj("ducts")
def worklamp(k, x, y, z, yaw, tilt=0.15, stand=True):
    """A halogen flood: ribbed housing, glass front, reflector and the element across it, on a yoke."""
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(tilt, 4, 'X'); k.T = M                                         # faces local -y
    for b_ in ((-.19, .19, 0.0, .11, .125, .14), (-.19, .19, 0, .11, -.14, -.125), (-.20, -.185, 0, .11, -.14, .14), (.185, .20, 0, .11, -.14, .14), (-.19, .19, .10, .125, -.14, .14)): k.box(*b_, "LAMPBODY", 0.003)
    k.box(-.185, .185, .092, .098, -.125, .125, "REFL", 0.001); k.box(-.185, .185, .008, .012, -.125, .125, "LAMPGLASS", 0.0005); k.along(M @ Vector((-.12, .05, 0)), M.to_3x3() @ Vector((1, 0, 0))); k.lathe([(0, .012), (.24, .012)], "ELEMENT", 16); k.T = M
    for i in range(7): k.box(-.17 + .055 * i, -.162 + .055 * i, .125, .16, -.12, .12, "LAMPBODY", 0.001)
    for i in range(4): k.box(-.19, .19, -.012, -.006, -.105 + .07 * i, -.099 + .07 * i, "LAMPBODY", 0.001)
    k.tube([(-.215, .05, 0), (-.215, .05, -.20), (.215, .05, -.20), (.215, .05, 0)], .010, "LAMPBODY", 10, cr=False)
    if stand:
        k.at(x, y, 0); k.tube([(0, 0, .55), (0, 0, z - .20)], .018, "GALV", 14, cr=False)
        for i in range(3): a = 2.1 * i + .4; k.tube([(0, 0, .95), (.62 * math.cos(a), .62 * math.sin(a), 0.01)], .014, "GALV", 12, cr=False)
k = Kit(); worklamp(k, -2.25, 13.2, 1.95, math.radians(62)); k.obj("work_lamp")

# ── the building: columns, slabs, props under the slab still in its forms ────
ST, SL = 4.6, 0.42
k = Kit(); k.T = GO
def col(x, y, z0, z1, w=0.32, bars=True):
    k.T = GO; k.box(x - w, x + w, y - w, y + w, z0, z1, "CONC", 0.02)
    if bars:
        for a, b_ in ((-.22, -.22), (0, -.22), (.22, -.22), (.22, 0), (.22, .22), (0, .22), (-.22, .22), (-.22, 0)): k.tube([(x + a, y + b_, z1), (x + a + R.uniform(-.03, .03), y + b_, z1 + 1.1 + R.uniform(-.1, .1))], .028, "REBAR", 6, cr=False)
for j in range(11):
    for i in range(4): col(0.4 + 9 * i, 8 * j, 0, ST, bars=False)
for j in range(1, 10): col(-8.6, 8 * j, 0, 4.0 if j < 6 else ST)
for j in range(3, 10): col(-17.6, 8 * j, 0, 4.0)
k.T = GO; k.box(-0.9, 29, -1.0, 81.5, ST, ST + SL, "CONC", 0.03); k.box(28.6, 29, -1, 81, 0, ST, "CONC2", 0.02)
for j in range(11): k.box(-0.6, 28.6, 8 * j - .3, 8 * j + .3, ST - .55, ST + .01, "CONC2", 0.02)
k.box(0.1, 0.7, -0.9, 81, ST - .55, ST + .01, "CONC2", 0.02)
Z2 = ST + SL
for j in range(5, 11):
    for i in range(4): col(0.4 + 9 * i, 8 * j, Z2, Z2 + ST - 0.2, bars=j < 7)
k.T = GO; k.box(-0.9, 29, 55, 81.5, Z2 + ST - .2, Z2 + ST + SL - .2, "CONC", 0.03); k.box(28.6, 29, 40, 81, Z2, Z2 + ST - .2, "CONC2", 0.02)
for j in range(7, 11): k.box(-0.6, 28.6, 8 * j - .3, 8 * j + .3, Z2 + ST - .75, Z2 + ST - .19, "CONC2", 0.02)
k.obj("frame")
k = Kit(); k.T = GO                                                                                   # guard rails along the open edges
def rail(p, q, z):
    p, q = Vector(p), Vector(q); n = max(1, round((q - p).length / 2.4))
    for i in range(n + 1): c = p.lerp(q, i / n); k.tube([(c.x, c.y, z), (c.x, c.y, z + 1.15)], .035, "PROP", 6, cr=False)
    for h in (.55, 1.1): k.tube([(p.x, p.y, z + h), (q.x, q.y, z + h)], .032, "PROP", 6, cr=False)
rail((-.75, -.85), (-.75, 81), Z2); rail((-.75, -.85), (28, -.85), Z2); rail((-.75, 55.2), (-.75, 81), Z2 + ST + SL - .2); rail((-.75, 55.2), (28, 55.2), Z2 + ST + SL - .2)
for j in range(15):                                                                                   # props with their heads, and the timbers they carry
    y = -.5 + 1.75 * j
    if y > 23.5: break
    if min(abs(y - 8 * m_) for m_ in range(4)) < .45: continue
    k.box(-.9, 13, y - .06, y + .06, ST - .17, ST - .005, "TIMBER", 0.004)
    for i in range(7):
        x = -.45 + 1.9 * i; h = 2.55; k.tube([(x, y, 0), (x, y, h)], .042, "PROP", 10, cr=False); k.tube([(x, y, h), (x, y, ST - .18)], .032, "PROP", 10, cr=False); k.tube([(x, y, h - .10), (x, y, h + .10)], .055, "PROP", 10, cr=False); k.box(x - .09, x + .09, y - .09, y + .09, 0, .012, "PROP", .002); k.box(x - .1, x + .1, y - .09, y + .09, ST - .20, ST - .17, "PROP", .002)
k.obj("props_and_rails")
LAMPS = [(3.4, 3.6), (3.4, 12.4), (3.4, 20.4), (4.6, 28.4), (4.6, 44.4), (4.6, 60.4)]; k = Kit()
for x, y in LAMPS:                                                                                    # bulkhead lamps on the soffit: iron body, glass bowl, bulb, guard
    k.T = GO @ Matrix.Translation((x, y, ST - .22)) @ Matrix.Rotation(math.pi, 4, 'X'); k.lathe([(-.05, .11), (.07, .14), (.09, .15), (.10, .14)], "LAMPBODY", 28); k.lathe([(.10, .125), (.17, .12), (.23, .085), (.26, .02)], "LAMPGLASS", 28); k.lathe([(.10, .03), (.14, .055), (.18, .05), (.205, .015)], "ELEMENT", 18)
    for a in range(4): q = math.pi / 4 * a; k.tube([(.14 * math.cos(q) * c, .14 * math.sin(q) * c, z) for c, z in ((1, .10), (.98, .18), (.70, .25), (0, .28), (-.70, .25), (-.98, .18), (-1, .10))], .006, "LAMPBODY", 6, cr=False)
k.obj("bulkhead_lamps")
# the dust sheet on the building's side, hung from the slab edge between two columns
SY0, SY1, SZ0, SZ1, NU, NV = 9.0, 15.0, 1.75, ST - .05, 80, 40; SOFF = -1.0
def sheet(c, s, c2, s2):
    vs = []
    for j in range(NV + 1):
        v = j / NV
        for i in range(NU + 1):
            u_ = i / NU; free = v ** 1.5; w1, w2 = 2 * math.pi * (1.4 * u_ + 0.5 * v), 2 * math.pi * (2.6 * u_ - 0.7 * v) + 1
            d_ = free * (0.34 * (c * math.cos(w1) + s * math.sin(w1)) + 0.10 * (c2 * math.cos(w2) + s2 * math.sin(w2))) + 0.20 * math.sin(2 * math.pi * 6.3 * u_ + 1.5 * v) * (0.7 + v); lift = free * 0.16 * (c * math.cos(w1 * 0.5) + s * math.sin(w1 * .5))
            vs.append((SOFF + d_ - 0.10 * free, SY0 + (SY1 - SY0) * u_, SZ1 + (SZ0 - SZ1) * v + lift - .12 * math.sin(math.pi * 3 * u_) ** 2 * (1 - v) * .5))
    return vs
me = bpy.data.meshes.new("dust_sheet"); me.from_pydata(sheet(0, 0, 0, 0), [], [(j * (NU + 1) + i, j * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i + 1, (j + 1) * (NU + 1) + i) for j in range(NV) for i in range(NU)]); me.materials.append(MATS["SHEET"]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update()
ds = bpy.data.objects.new("dust_sheet", me); sc.collection.objects.link(ds); ds.matrix_world = GO; ds.shape_key_add(name="Basis"); KEYS = {}
for name, a in (("c", (1, 0, 0, 0)), ("s", (0, 1, 0, 0)), ("c2", (0, 0, 1, 0)), ("s2", (0, 0, 0, 1))):
    q = ds.shape_key_add(name=name, from_mix=False); q.slider_min, q.slider_max = -1.5, 1.5; KEYS[name] = q
    for i, v in enumerate(sheet(*a)): q.data[i].co = v

# ── two tower cranes ─────────────────────────────────────────────────────────
def truss(k, p, q, a, b, n, r, rd, mat, tri=False, end=1.0):
    """A lattice between p and q: chords at the corners of the section a x b (or a triangle), zigzag webs. Kept a little thick for the distance."""
    p, q, a, b = (Vector(v) for v in (p, q, a, b)); cs = [(-1, -1), (1, -1), (1, 1), (-1, 1)] if not tri else [(-1, 0), (1, 0), (0, 1)]
    at_ = lambda c, t: p.lerp(q, t) + (a * c[0] * .5 + b * c[1] * (.5 if not tri else 1.0)) * (1 + (end - 1) * t)
    for c in cs: k.tube([at_(c, 0), at_(c, 1)], r, mat, 6, cr=False)
    m_ = len(cs)
    for i in range(n):
        for f_ in range(m_):
            c, d_ = cs[f_], cs[(f_ + 1) % m_]
            if i % 2: c, d_ = d_, c
            k.tube([at_(c, i / n), at_(d_, (i + 1) / n)], rd, mat, 5, cr=False); k.tube([at_(cs[f_], i / n), at_(cs[(f_ + 1) % m_], i / n)], rd, mat, 5, cr=False)
def cab(k):
    """The driver's cab beside the jib's foot: posts and rails with glass between, a front that slopes in toward the feet, a roof with an
    overhang, a warm dim lining inside with the seat dark against it. Local x is forward, the open side is -y."""
    x0, x1, xf, y0, y1, z0, z1, zs = .75, 2.95, 2.45, -2.75, -1.05, -2.15, .15, -1.55; p = .075
    k.box(x0, xf, y0, y1, z0 - .12, z0, "CABIN", .03); k.box(x0 - .12, x1 + .28, y0 - .14, y1 + .10, z1, z1 + .16, "CABIN", .05)      # floor, roof
    k.box(x0, xf + .02, y0, y0 + .08, z0, zs, "CABIN", .02); k.box(x0, x0 + .08, y0, y1, z0, zs + .1, "CABIN", .02); k.box(x0, x1 - .1, y1 - .06, y1, z0, z1, "CABIN", .02)      # low side, low back, the wall toward the mast
    k.box(x0 + .10, x1 - .35, y1 - .10, y1 - .07, zs, z1 - .08, "CABGLOW", .01); k.box(x0 + .10, x1 - .3, y0 + .15, y1 - .1, z1 - .05, z1 - .02, "CABGLOW", .01)      # lit lining
    k.box(x0 + .45, x0 + .62, -2.15, -1.60, z0 + .1, -.62, "LAMPBODY", .05); k.box(x0 + .45, x0 + 1.05, -2.15, -1.60, z0 + .5, z0 + .68, "LAMPBODY", .05)      # seat
    F = lambda z: xf + (x1 - xf) * (z - z0) / (z1 - z0)
    for y in (y0 + p, y1 - p): k.tube([(F(z0), y, z0), (F(z1), y, z1)], p, "CABPOST", 8, cr=False); k.tube([(x0 + p, y, z0), (x0 + p, y, z1)], p, "CABPOST", 8, cr=False)
    k.tube([(1.72, y0 + p, zs), (1.72, y0 + p, z1)], p * .85, "CABPOST", 8, cr=False)
    for z in (z0 + p, zs + .02): k.tube([(F(z), y0 + p, z), (F(z), y1 - p, z)], p * .85, "CABPOST", 8, cr=False)
    k.add([(x0 + .1, y0 + .05, zs), (F(zs), y0 + .05, zs), (F(z1), y0 + .05, z1), (x0 + .1, y0 + .05, z1)], [(0, 1, 2, 3)], "LAMPGLASS"); k.add([(F(z0), y0 + .1, z0), (F(z0), y1 - .1, z0), (F(z1), y1 - .1, z1), (F(z1), y0 + .1, z1)], [(0, 1, 2, 3)], "LAMPGLASS"); k.add([(x0 + .05, y0 + .1, zs), (x0 + .05, y1 - .1, zs), (x0 + .05, y1 - .1, z1), (x0 + .05, y0 + .1, z1)], [(0, 1, 2, 3)], "LAMPGLASS")
def crane(name, x, y, zj, jib, mat, hook_at, drop):
    k = Kit(); truss(k, (0, 0, -10), (0, 0, zj - 1.6), (1.9, 0, 0), (0, 1.9, 0), int((zj + 8.4) / 2.1), .13, .075, mat); k.lathe([(zj - 1.6, 1.25), (zj - 1.1, 1.25), (zj - 1.1, 1.0), (zj - .6, 1.0)], mat, 28, smooth=False); k.obj(name + "_mast", (x, y, 0))
    k = Kit(); J = 0.0; truss(k, (0, 0, -.6), (0, 0, 4.6), (1.5, 0, 0), (0, 1.5, 0), 4, .12, .07, mat, end=.30)
    truss(k, (.6, 0, .1), (jib, 0, .1), (0, 1.5, 0), (0, 0, 1.45), int(jib / 1.7), .10, .06, mat, tri=True, end=.72)
    truss(k, (-.6, 0, .0), (-12.5, 0, .0), (0, 1.5, 0), (0, 0, .8), 7, .11, .06, mat)
    k.at()
    for i, (w_, lo, hi, m_) in enumerate(((.70, -2.50, .32, "CWT"), (.66, -2.15, .50, "CWT2"), (.72, -2.72, .36, "CWT"), (.66, -2.05, .28, "CWT2"))):      # ballast: upright concrete slabs, each hung by two lugs from a bar across the counter-jib
        x0 = -12.75 + 1.16 * i; k.box(x0, x0 + w_, -.98, .98, lo, hi, m_, .06)
        for q in (-.55, .55): k.box(x0 + .16, x0 + w_ - .16, q - .11, q + .11, hi - .02, .98, "LAMPBODY", .02)
        if i < 3: k.box(x0 + w_ - .02, x0 + 1.18, -.86, .86, -1.75, .1, "LAMPBODY", .02)      # the dark steel spacer in the gap
        k.tube([(x0 + w_ / 2, -.95, .95), (x0 + w_ / 2, .95, .95)], .08, mat, 8, cr=False)
    k.box(-7.7, -5.7, -.8, .8, .45, 1.7, "LAMPBODY", .05); k.tube([(-12, 0, .6), (0, 0, 4.7)], .065, mat, 6, cr=False)
    for xq in (jib * .42, jib * .80): k.tube([(0, 0, 4.7), (xq, 0, 1.3)], .065, mat, 6, cr=False)
    cab(k)
    k.box(hook_at - .9, hook_at + .9, -.8, .8, -.35, .0, "LAMPBODY", .05)
    for d_ in (-.35, .35): k.tube([(hook_at + d_, 0, -.3), (hook_at + d_ * .8, 0, -drop)], .045, "LAMPBODY", 5, cr=False)
    k.box(hook_at - .45, hook_at + .45, -.2, .2, -drop - 1.0, -drop, mat, .08); k.tube([(hook_at, 0, -drop - 1), (hook_at, 0, -drop - 1.5), (hook_at + .3, 0, -drop - 1.8), (hook_at, 0, -drop - 2.1), (hook_at - .28, 0, -drop - 1.85)], .09, "LAMPBODY", 8)
    return k.obj(name + "_top", (x, y, zj))
c1 = crane("crane_near", 10.0, 120.0, 21.8, 38.0, "CRANE", 21.0, 6.5); c2 = crane("crane_far", -55.0, 185.0, 24.0, 40.0, "CRANE2", 25.0, 8.0)
k = Kit(); k.box(-6000, 6000, 130, 9000, -11, -10, "LAND", .01)                                      # low wooded country on the horizon
for D_, h, sd in ((700, 15, 1), (1150, 34, 2)):
    rr = random.Random(sd); w = [(rr.uniform(.004, .05), rr.random() * 6.3, rr.uniform(.2, 1)) for _ in range(14)]; xs = [-700 + 6 * i for i in range(240)]; xs = [x * D_ / 900 for x in xs]
    k.add([(x, D_, -10) for x in xs] + [(x, D_, -10 + h * (.62 + .09 * sum(a * math.sin(f_ * x + p_) / (1 + 25 * f_) for f_, p_, a in w))) for x in xs], [(i, i + 1, 240 + i + 1, 240 + i) for i in range(239)], "LAND")
k.obj("country")

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
WARM = (1.0, .76, .50)
area("key", WARM, 230, .55, (-4.6, 2.9, 3.3), (HX, HY, 1.3))                                          # a second work lamp, out of frame to the left
area("rim", (.70, .86, 1.0), 260, 1.8, (3.6, 10.5, 4.6), (HX, HY, 1.3), sy=1.8)
area("fill", (.66, .84, 1.0), 80, 3.0, (2.8, .5, 3.4), (HX, HY, 1.2), sy=2.2)
area("lamp_beam", WARM, 300, .3, (-2.14, 13.16, 1.95), (3.2, 14.3, .5), spread=120)
for i, (x, y) in enumerate(LAMPS):
    l = bpy.data.lights.new("bulkhead", 'POINT'); l.color = (1.0, .66, .36); l.energy = 1300 if i < 3 else 1800; l.shadow_soft_size = .14; o = bpy.data.objects.new("bulkhead", l); sc.collection.objects.link(o); o.location = GO @ Vector((x, y, ST - .62))
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; s = sep(N, L, D); el = s[2]
rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, el, -0.05, 0.95, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#6b5a45"), (0.052, "#c58a58"), (0.095, "#bf9f78"), (0.150, "#8a9790"), (0.225, "#54727c"), (0.45, "#2d4854"), (1.0, "#22394a")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
glow = rng(N, L, mth(N, L, 'ABSOLUTE', mth(N, L, 'ADD', s[0], 0.10)), 0.0, 0.9, 1.12, 0.62)
cl = noise(N, L, scaled(N, L, D, (0.85, 0.85, 4.8)), 5.5, 6.0, 0.50); cf = mth(N, L, 'MULTIPLY', rng(N, L, cl, 0.495, 0.68, 0.0, 0.80), rng(N, L, el, 0.02, 0.09, 0.25, 1.0))
under = rng(N, L, el, 0.04, 0.24, 0.0, 1.0); base = mix(N, L, cf, rp.outputs[0], mix(N, L, under, lin("#a8713f"), lin("#3d5058")))
hi = mth(N, L, 'MULTIPLY', rng(N, L, cl, 0.43, 0.51, 0.0, 0.85), rng(N, L, cl, 0.50, 0.62, 1.0, 0.0)); base = mix(N, L, mth(N, L, 'MULTIPLY', hi, rng(N, L, el, 0.05, 0.30, 0.58, 0.26)), base, lin("#d9a067"))
sv = N.new("ShaderNodeVectorMath"); sv.operation = 'SCALE'; L.new(base, sv.inputs[0]); L.new(glow, sv.inputs["Scale"]); L.new(sv.outputs[0], N["Background"].inputs[0]); N["Background"].inputs[1].default_value = 0.95

# ── everything that moves, as functions of the frame ─────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.1; cam.clip_end = 20000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens, cam.dof.aperture_fstop = 50, 2.2
AIM = Vector((0, 40.0, CZ + 40 * 0.011))
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; push = .5 - .5 * math.cos(p); loc = Vector((.16 * math.sin(p), .24 * push, CZ + .04 * push)); aim = AIM + Vector((-.10 * math.sin(p), 0, 0)); rot = (aim - loc).to_track_quat('-Z', 'Y')
    return loc, rot.to_euler(), (Vector((HX, HY - .12, 1.6)) - loc).dot(rot @ Vector((0, 0, -1)))
def moves(f):
    p = 2 * math.pi * (f - 1) / NF
    return dict(sx=.17 * math.sin(p + .9), sy=.07 * math.cos(p + .9), turn=math.radians(-12 + 15 * math.sin(p - .5)), c1=math.radians(48 + 7 * math.sin(p + .3)), c2=math.radians(-24 + 5 * math.sin(p + 2.2)), c=math.cos(3 * p), s=math.sin(3 * p), c2_=math.cos(5 * p), s2_=math.sin(5 * p))
if A.loop_only:
    a, b, u, v = cam_at(1), cam_at(NF + 1), moves(1), moves(NF + 1); print("camera |301-1| %.2e m; moves %.2e; pendulum period %.3f s" % ((a[0] - b[0]).length, max(abs(u[q] - v[q]) for q in u), 2 * math.pi * math.sqrt(ROPE / 9.81))); raise SystemExit(0)
prev = None
for f in range(-3, NF + 6):
    loc, rot, fd = cam_at(f); m_ = moves(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    piv.rotation_euler = (m_["sy"] / ROPE, -m_["sx"] / ROPE, 0); piv.keyframe_insert("rotation_euler", frame=f); hk.rotation_euler[2] = m_["turn"]; hk.keyframe_insert("rotation_euler", frame=f)
    c1.rotation_euler[2] = m_["c1"]; c1.keyframe_insert("rotation_euler", frame=f); c2.rotation_euler[2] = m_["c2"]; c2.keyframe_insert("rotation_euler", frame=f)
    for n_, v_ in (("c", "c"), ("s", "s"), ("c2", "c2_"), ("s2", "s2_")): KEYS[n_].value = m_[v_]; KEYS[n_].keyframe_insert("value", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.07; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 3; cy.transmission_bounces = 0; cy.transparent_max_bounces = 14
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
