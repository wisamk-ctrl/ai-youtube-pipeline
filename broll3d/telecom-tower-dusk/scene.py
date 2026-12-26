"""telecom-tower-dusk, Blender Cycles: the top of a lattice mast with antennas, a city skyline behind it, dusk.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything that moves is a pure function of the frame number:
  - the camera, a closed ellipse, ph = 2*pi*(f-1)/300;
  - the cup anemometer, CUP_TURNS whole turns a loop, and the wind vane beside it (a sum of whole sine waves);
  - one loose cable, swaying (a shape key, whole sine waves);
  - the red warning lamp, RED_CYCLES slow swells a loop.
Gold appears once: the worn brass earthing bar on the near face of the mast.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check the moving parts at frames 1 and 301 and stop.

Units are metres, at real size. The mast stands at x = MX, y = 0; the lens looks along +y; z = 0 is the middle of the
picture at the mast. The street lies at z = GROUND. The city is invented. No texture files, logos, labels or letters.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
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
CUP_TURNS, RED_CYCLES, GROUND = 5, 2, -62.0
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── materials ────────────────────────────────────────────────────────────────
HAZE = [v * 0.80 for v in lin("#50605f")[:3]] + [1]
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
def brass_bar(o, bolts, hl, hh):
    """An old brass bar, brushed along its length: o its middle, bolts [(u, v)], hl and hh its half length and height. Tarnish
    sits round the bolts and along the edges, a few scratches cross it, and slight waves in the metal break up what it mirrors."""
    m, N, L, b = new_mat("brass"); b.inputs["Metallic"].default_value = 1.0; P = geo(N).outputs["Position"]
    q = N.new("ShaderNodeMapping"); q.vector_type = 'TEXTURE'; q.inputs["Location"].default_value = o; q.inputs["Rotation"].default_value = (0, 0, MROT); L.new(P, q.inputs[0]); Q = q.outputs[0]; s = sep(N, L, Q)
    brush = noise(N, L, scaled(N, L, Q, (0.008, 1, 1)), 1500.0, 2.0, 0.6); fine = noise(N, L, Q, 160.0, 4.0, 0.65); wav = noise(N, L, scaled(N, L, Q, (1, 1, 0.45)), 13.0, 1.0, 0.4)
    ab = lambda v: mth(N, L, 'ABSOLUTE', v); edge = mth(N, L, 'MINIMUM', mth(N, L, 'SUBTRACT', hl, ab(s[0])), mth(N, L, 'SUBTRACT', hh, ab(s[2]))); near = None
    for u, v in bolts:
        d = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'POWER', mth(N, L, 'SUBTRACT', s[0], u), 2.0), mth(N, L, 'POWER', mth(N, L, 'SUBTRACT', s[2], v), 2.0))); near = d if near is None else mth(N, L, 'MINIMUM', near, d)
    jit = rng(N, L, fine, 0.3, 0.7, -0.0030, 0.0030)
    t = mth(N, L, 'MAXIMUM', rng(N, L, mth(N, L, 'ADD', near, jit), 0.013, 0.0225, 0.85, 0.0), rng(N, L, mth(N, L, 'ADD', edge, jit), 0.0, 0.0085, 0.80, 0.0))
    ln = []
    for a, sc_, th in ((0.55, 34.0, 0.715), (-0.9, 27.0, 0.725)):                                      # scratches: long thin cells of noise, only the peaks
        r = N.new("ShaderNodeMapping"); r.inputs["Rotation"].default_value = (0, a, 0); L.new(Q, r.inputs[0]); ln.append(rng(N, L, noise(N, L, scaled(N, L, r.outputs[0], (0.06, 1, 14.0)), sc_, 1.0, 0.4), th, th + 0.02, 0.0, 1.0))
    scr = mth(N, L, 'MAXIMUM', *ln); c = mix(N, L, rng(N, L, brush, 0.3, 0.7, 0.0, 1.0), lin("#b78f4e"), lin("#c69d5b")); c = mix(N, L, t, c, lin("#3d3020")); L.new(mix(N, L, mth(N, L, 'MULTIPLY', scr, 0.6), c, lin("#e6d0a0")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, brush, 0.3, 0.7, 0.17, 0.25), mth(N, L, 'MULTIPLY', t, 0.22)), b.inputs["Roughness"])
    n1 = bump(N, L, b, wav, 0.0100, 1.0); n2 = bump(N, L, b, brush, 0.00006, 0.5, n1); bump(N, L, b, scr, 0.0002, 0.5, n2); return m
def specks(m, amount=1.0, scuff=None):
    """Weather on a moulded cover: grime spatter, a few small scabs of lichen, a soot bloom that gathers toward one side."""
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]; P = ocoord(N); c = b.inputs["Base Color"].links[0].from_socket
    sp = rng(N, L, noise(N, L, P, 95.0, 2.0, 0.5), 0.665, 0.70, 0.0, 0.55 * amount); big = noise(N, L, P, 6.5, 5.0, 0.68); sc_ = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 38.0, 5.0, 0.72), 0.61, 0.65, 0.0, 0.8 * amount), rng(N, L, big, 0.48, 0.60, 0.0, 1.0))
    c = mix(N, L, rng(N, L, big, 0.42, 0.68, 0.0, 0.42 * amount), c, lin("#2f302d")); c = mix(N, L, sp, c, lin("#26251f")); c = mix(N, L, sc_, c, lin("#85846f"))
    if scuff:                                                                                        # one rub mark, faint runs of dirty water, a cover that is not quite even
        r = N.new("ShaderNodeMapping"); r.inputs["Rotation"].default_value = (0, 0.7, 0); r.inputs["Location"].default_value = [-x for x in scuff]; L.new(P, r.inputs[0]); q = scaled(N, L, r.outputs[0], (1, 0, 3.2)); ln = N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; L.new(q, ln.inputs[0])
        sf = mth(N, L, 'MULTIPLY', rng(N, L, ln.outputs["Value"], 0.02, 0.085, 1.0, 0.0), rng(N, L, noise(N, L, scaled(N, L, r.outputs[0], (0.10, 1, 1.6)), 120.0, 3.0, 0.6), 0.50, 0.62, 0.0, 0.75)); c = mix(N, L, sf, c, lin("#3a3b38"))
        rn = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, scaled(N, L, P, (1, 1, 0.05)), 30.0, 3.0, 0.6), 0.52, 0.66, 0.0, 0.6), rng(N, L, big, 0.36, 0.56, 0.25, 1.0)); c = mix(N, L, rn, c, lin("#34332d"))
        bump(N, L, b, noise(N, L, P, 9.0, 2.0, 0.5), 0.007, 0.5)
    L.new(c, b.inputs["Base Color"]); return m
def level(N, gain): v = N.new("ShaderNodeValue"); RED.append((v, gain)); return v.outputs[0]
def redglass(clear=False):
    """The warning lamp's glass, as a coloured filter with a wet-looking face: light passes the middle and is swallowed at the thick
    edges. Dust lies on it. A breath of glow in the glass follows the lamp. clear=True: the small bulb inside."""
    m, N, L, b = new_mat("bulb_glass" if clear else "red_glass"); out = N["Material Output"]; lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.5; f = lw.outputs["Facing"]; P = ocoord(N)
    tr = N.new("ShaderNodeBsdfTransparent"); L.new(mix(N, L, rng(N, L, f, 0.05, 0.85, 0.0, 1.0), [0.80, 0.70, 0.62, 1] if clear else [0.50, 0.030, 0.016, 1], [0.35, 0.28, 0.25, 1] if clear else [0.045, 0.002, 0.001, 1]), tr.inputs[0])
    b.inputs["Base Color"].default_value = lin("#1a0302"); b.inputs["Roughness"].default_value = 0.10
    if clear: b.inputs["Emission Color"].default_value = (1.0, 0.25, 0.07, 1); L.new(level(N, 2.0), b.inputs["Emission Strength"])
    if not clear:
        dust = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, scaled(N, L, P, (1, 1, 0.12)), 70.0, 4.0, 0.65), 0.42, 0.70, 0.0, 1.0), 0.5); L.new(mix(N, L, dust, lin("#1c0403"), lin("#4a2c22")), b.inputs["Base Color"]); L.new(rng(N, L, dust, 0.0, 0.5, 0.10, 0.45), b.inputs["Roughness"])
        b.inputs["Emission Color"].default_value = (1.0, 0.012, 0.003, 1); L.new(mth(N, L, 'MULTIPLY', level(N, 0.10), rng(N, L, f, 0.0, 0.8, 1.0, 0.10)), b.inputs["Emission Strength"])
    mx = N.new("ShaderNodeMixShader"); fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = 1.5
    L.new(mth(N, L, 'ADD', fr.outputs[0], 0.12 if clear else mth(N, L, 'ADD', 0.30, mth(N, L, 'MULTIPLY', dust, 0.5))), mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(b.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0]); return m
def filament():
    m, N, L, b = new_mat("filament"); b.inputs["Base Color"].default_value = lin("#1a1512"); b.inputs["Emission Color"].default_value = (1.0, 0.30, 0.09, 1); L.new(level(N, 9.0), b.inputs["Emission Strength"]); m.cycles.emission_sampling = 'NONE'; return m
def facade():
    """City fronts from the building's own grid (uv in metres, one offset per building): piers, floors, glass, a few lit rooms."""
    m, N, L, b = new_mat("facade"); uv = N.new("ShaderNodeUVMap").outputs[0]; s = sep(N, L, uv); at = N.new("ShaderNodeVertexColor"); at.layer_name = "kind"; k = list(sep(N, L, at.outputs[0])) + [1.0]
    bay = rng(N, L, k[0], 0.0, 1.0, 3.2, 7.5); u = mth(N, L, 'DIVIDE', s[0], bay); v = mth(N, L, 'DIVIDE', s[1], 3.7); fu, fv = mth(N, L, 'FRACT', u), mth(N, L, 'FRACT', v)
    pier = rng(N, L, k[0], 0, 1, 0.34, 0.14); gu = mth(N, L, 'GREATER_THAN', fu, pier); gv = mth(N, L, 'GREATER_THAN', fv, rng(N, L, k[1], 0, 1, 0.42, 0.20)); g = mth(N, L, 'MULTIPLY', gu, gv)
    c = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'FLOOR', u), c.inputs[0]); L.new(mth(N, L, 'FLOOR', v), c.inputs[1]); w = N.new("ShaderNodeTexWhiteNoise"); w.noise_dimensions = '2D'; L.new(c.outputs[0], w.inputs["Vector"])
    c2 = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', u, 3.0)), c2.inputs[0]); L.new(mth(N, L, 'FLOOR', v), c2.inputs[1]); w2 = N.new("ShaderNodeTexWhiteNoise"); w2.noise_dimensions = '2D'; L.new(c2.outputs[0], w2.inputs["Vector"])
    on = mth(N, L, 'MULTIPLY', mth(N, L, 'GREATER_THAN', w2.outputs[0], mth(N, L, 'SUBTRACT', 1.0, k[2])), mth(N, L, 'GREATER_THAN', w.outputs[0], 0.35)); on = mth(N, L, 'MULTIPLY', on, g)
    wall = mix(N, L, k[1], lin("#6b706f"), lin("#353d42")); L.new(mix(N, L, g, wall, mix(N, L, w.outputs[0], lin("#0a0e11"), lin("#1c2429"))), b.inputs["Base Color"])
    L.new(rng(N, L, g, 0, 1, 0.85, 0.12), b.inputs["Roughness"]); L.new(mix(N, L, w.outputs[0], (*[1.0, 0.52, 0.20], 1), (*[1.0, 0.66, 0.36], 1)) if False else mix(N, L, w.outputs[0], [1.0, 0.50, 0.19, 1], [1.0, 0.66, 0.38, 1]), b.inputs["Emission Color"])
    es = mth(N, L, 'MULTIPLY', on, rng(N, L, w.outputs[0], 0.35, 1.0, 0.35, 1.7)); nx = sep(N, L, geo(N).outputs["Normal"])[0]
    side = rng(N, L, nx, 0.45, -0.75, 0.0, 1.0); body = mix(N, L, side, [0.018, 0.030, 0.037, 1], [0.110, 0.094, 0.070, 1])      # the last of the light from the left: each block shows a paler side and a dark one
    body = mix(N, L, g, body, mix(N, L, w.outputs[0], [0.006, 0.010, 0.013, 1], [0.030, 0.040, 0.043, 1])); body = mix(N, L, 1.0, [0, 0, 0, 1], body)
    lamp_ = N.new("ShaderNodeVectorMath"); lamp_.operation = 'SCALE'; L.new(b.inputs["Emission Color"].links[0].from_socket, lamp_.inputs[0]); L.new(es, lamp_.inputs["Scale"]); ad = N.new("ShaderNodeVectorMath"); ad.operation = 'ADD'; L.new(lamp_.outputs[0], ad.inputs[0]); L.new(body, ad.inputs[1])
    L.new(ad.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0; return m
AIR = 2700.0
MATS = dict(GALV=galv("galvanised"), ZINC=metal("zinc_bolts", "#9a9fa2", 0.36, scale=140.0, tk=0.8), RADOME=specks(paint_mat("dish_cover", "#929ca2", 0.33, dirt="#33312b", streak=0.24), 0.75, (0.31, -0.5, -0.33)), SHROUD=paint_mat("dish_shroud", "#6b7073", 0.42, dirt="#23211c", streak=0.8, rust=0.35), PANEL=specks(paint_mat("antenna_cover", "#53585a", 0.40, dirt="#24221e", streak=0.34), 0.5),
    PANEL2=specks(paint_mat("antenna_cover_near", "#1f2426", 0.50, dirt="#3b3e3e", streak=0.60), 0.7), CAP=paint_mat("end_caps", "#2c3032", 0.5, streak=0.3), CASE=paint_mat("radio_case", "#6d7272", 0.45, dirt="#24221d", streak=0.7, rust=0.2), CABLE=rubber("cable"), EARTH=rubber("earth_cable", "#1b211b"), PLASTIC=plain("black_plastic", "#0d0e0f", 0.45), FILA=filament(), HOLDER=plain("lamp_holder", "#4a4640", 0.6), BULB=redglass(True),
    TIN=metal("tinned_lugs", "#a5a8a6", 0.32, tk=0.6), INSUL=plain("insulator", "#231512", 0.35), REDL=redglass(), CUP=plain("cups", "#15181a", 0.38), FACADE=haze(facade(), AIR), ROOF=haze(plain("roofs", "#1d2225", 0.9, spec=0.2), AIR), STREET=haze(plain("streets", "#12171a", 0.95, spec=0.1), AIR))
R = random.Random(7)

# ── the mast: four angle legs, horizontals and zigzag bracing, all bolted through gusset plates ──
MX, MROT, HW, BAY, TOP = -0.58, math.radians(20), 0.29, 0.56, 0.50
MR = Matrix.Rotation(MROT, 4, 'Z')
def mw(x, y, z): return Vector((MX, 0, 0)) + MR @ Vector((x, y, z))        # mast coordinates to the world
def mdir(x, y, z=0): return MR @ Vector((x, y, z))
k = Kit(); LEG, LT, BR, BT = 0.080, 0.008, 0.050, 0.006
FACES = [((0, -1), (1, 0)), ((1, 0), (0, 1)), ((0, 1), (-1, 0)), ((-1, 0), (0, -1))]     # outward normal, direction along the face
for sx in (-1, 1):
    for sy in (-1, 1): k.angle(mw(sx * HW, sy * HW, -2.2), mw(sx * HW, sy * HW, TOP), mdir(-sx, 0), mdir(0, -sy), LEG, LT, "GALV")
levels = [TOP - 0.03 - BAY * i for i in range(5)]
for fi, (n, u) in enumerate(FACES):
    n3, u3 = mdir(*n), mdir(*u); P = lambda s, z, o=0.0: Vector((MX, 0, z)) + n3 * (HW + o) + u3 * s
    G_ = 0.008; e = HW - 0.034
    for i, z in enumerate(levels):
        k.at(); k.angle(P(-e - 0.012, z + 0.025, G_), P(e + 0.012, z + 0.025, G_), (0, 0, -1), n3, BR, BT, "GALV")          # horizontal, one flange flat on the plates
        for sd in (-1, 1):                                                                           # a gusset plate with its bolts
            k.face(P(sd * (HW - 0.066), z - 0.028, 0.0), u3, n3); k.add([(x * sd, y, zz) for zz in (0, G_) for x, y in ((0.060, 0.062), (0.060, -0.085), (0.020, -0.095), (-0.075, -0.045), (-0.075, 0.062))], [(0, 1, 2, 3, 4), (5, 6, 7, 8, 9)] + [(a, (a + 1) % 5, 5 + (a + 1) % 5, 5 + a) for a in range(5)], "GALV")
            for x, y in ((0.034, 0.030), (0.034, -0.060), (-0.030, 0.030)): k.hexa(sd * x, y, G_ + (BT if y > 0 else 0), "ZINC", 0.0125, 0.011, R.uniform(0, 1), stud=0.009)
        if i < len(levels) - 1:
            sd = 1 if (i + fi) % 2 else -1; a, b_ = P(-sd * (e - 0.045), z - 0.065, G_), P(sd * (e - 0.045), z - BAY + 0.060, G_); d = (b_ - a).normalized(); t = n3.cross(d); w = 1 if t.z > 0 else -1; k.at()
            k.angle(a - d * 0.03 + t * 0.025 * w, b_ + d * 0.03 + t * 0.025 * w, t * -w, n3, BR, BT, "GALV")
            for q in (a + d * 0.012, a + d * 0.052, b_ - d * 0.012, b_ - d * 0.052): k.face(q + n3 * BT, d, n3); k.hexa(0, 0, 0, "ZINC", 0.0115, 0.010, R.uniform(0, 1), stud=0.008)
for i in range(8):                                                                                   # step bolts up the right-hand leg
    z = 0.30 - i * 0.28; k.along(mw(HW, -HW + 0.045, z) + mdir(0.0, 0), mdir(1, 0)); k.hexa(0, 0, 0, "ZINC", 0.013, 0.010, 0.3, stud=0); k.lathe([(0.01, 0.0085), (0.145, 0.0085), (0.146, 0.015), (0.155, 0.015), (0.157, 0.012)], "ZINC", 16)
k.at(MX, 0, TOP - 0.004, MROT); k.box(-HW - 0.01, HW + 0.01, -HW - 0.01, HW + 0.01, 0.0, 0.010, "GALV", 0.002)                    # top plate
for sx in (-1, 1):
    for sy in (-1, 1): k.hexa(sx * (HW - 0.04), sy * (HW - 0.04), 0.010, "ZINC", 0.0125, 0.011, R.uniform(0, 1), stud=0.009)
k.at(); k.obj("mast")

# ── the microwave dish: a drum with a stretched cover, on a pipe clamped to the right-hand leg ──
DR, DD = 0.30, Vector((0.44, -0.90, -0.02)).normalized(); DC = Vector((0.20, -0.46, -0.24)); k = Kit()
k.along(DC, DD); k.lathe([(-0.30, 0.10), (-0.285, 0.17), (-0.25, 0.235), (-0.20, 0.280), (-0.165, DR - 0.004), (-0.15, DR), (-0.012, DR), (-0.010, DR + 0.010), (0.010, DR + 0.010), (0.013, DR + 0.007), (0.013, DR - 0.006)], "SHROUD", 144, cap=False)
k.lathe([(0.013, DR - 0.004), (0.019, DR - 0.010), (0.023, DR - 0.018), (0.024, DR - 0.032), (0.020, DR - 0.037), (0.021, DR - 0.043), (0.034, 0.232), (0.046, 0.200), (0.056, 0.165), (0.065, 0.125), (0.072, 0.085), (0.077, 0.045), (0.0795, 0.018), (0.080, 0.0001)], "RADOME", 144)
k.lathe([(-0.095, DR), (-0.093, DR + 0.005), (-0.080, DR + 0.005), (-0.078, DR)], "SHROUD", 144, cap=False)                 # a pressed stiffening ring
for i in range(16):                                                                                  # clips that hold the cover
    a = 2 * math.pi * (i + 0.3) / 16; T = k.T; k.T = T @ Matrix.Rotation(a, 4, 'Z'); k.box(DR - 0.013, DR + 0.0135, -0.013, 0.013, -0.018, 0.0165, "ZINC", 0.002); k.hexa(DR + 0.000, 0, 0.0165, "ZINC", 0.0055, 0.005, a, washer=False, stud=0.003); k.T = T
k.lathe([(-0.36, 0.075), (-0.30, 0.075), (-0.29, 0.11)], "SHROUD", 48)
PX = DC - DD * 0.36 + Vector((-0.085, 0.045, 0)); k.at(PX.x, PX.y, 0); k.lathe([(-0.92, 0.044), (-0.918, 0.0445), (0.13, 0.0445), (0.133, 0.043), (0.135, 0.020)], "GALV", 48)      # the mounting pipe
k.along(PX + Vector((0, 0, DC.z)), DC - DD * 0.36 - PX - Vector((0, 0, DC.z))); k.box(-0.13, 0.13, -0.055, 0.055, 0.044, 0.058, "GALV", 0.002)
for dz in (-0.55, 0.02):                                                                             # two arms from the leg to the pipe
    a = mw(HW, -HW, dz); q = Vector((PX.x, PX.y, dz)); d = (q - a); d.z = 0; k.angle(a - d.normalized() * 0.05, q + d.normalized() * 0.09, (0, 0, -1), d.cross(Vector((0, 0, 1))), 0.065, 0.007, "GALV")
    k.face(q + d.cross(Vector((0, 0, 1))).normalized() * -0.0445 + Vector((0, 0, -0.03)), d, d.cross(Vector((0, 0, -1)))); k.box(-0.085, 0.085, -0.040, 0.040, 0.0, 0.008, "GALV", 0.002); T = k.T
    for y in (-0.024, 0.024): k.T = T @ Matrix.Translation((0, y, 0.008)); k.ubolt(0.0465, 0, "ZINC")
k.at(); k.obj("dish")

# ── two sector antennas on pipes, their connectors and cables; a radio unit with cooling fins ──
def panel(k, x, y, z0, z1, rz, w=0.30, dp=0.115, pipe=True, conn=4, skin="PANEL", seam=None):
    k.at(x, y, 0, rz); pr = []                                                                       # a flat-backed cover with a gently curved front (local -y)
    for i in range(13): t = -1 + 2 * i / 12; pr.append((t * (w / 2 - 0.018), -dp + 0.012 * t * t))
    pr = pr[:3] + [(pr[3][0] - 0.006, pr[3][1]), (pr[3][0], pr[3][1] + 0.006), (pr[4][0], pr[4][1] + 0.006), (pr[4][0] + 0.006, pr[4][1])] + pr[5:8] + [(pr[8][0] - 0.006, pr[8][1]), (pr[8][0], pr[8][1] + 0.006), (pr[9][0], pr[9][1] + 0.006), (pr[9][0] + 0.006, pr[9][1])] + pr[10:]      # two moulded grooves
    for a in (0.3, 0.7, 1.0): pr.append((w / 2 - 0.018 + 0.018 * math.sin(a * math.pi / 2), -dp + 0.012 + 0.022 * (1 - math.cos(a * math.pi / 2))))
    pr += [(w / 2, -0.012), (w / 2 - 0.012, 0.0), (-w / 2 + 0.012, 0.0), (-w / 2, -0.012)]
    for a in (1.0, 0.7, 0.3): pr.append((-(w / 2 - 0.018 + 0.018 * math.sin(a * math.pi / 2)), -dp + 0.012 + 0.022 * (1 - math.cos(a * math.pi / 2))))
    
    for a, b_ in ([(z0 + 0.03, z1 - 0.03)] if seam is None else [(z0 + 0.03, seam - 0.0025), (seam + 0.0025, z1 - 0.03)]): k.loft(pr, a, b_, skin, 0.0015)
    if seam is not None:                                                                             # a joint in the cover, its screws, and rivets down the edge
        k.loft([(p[0] * 0.98, (p[1] + dp / 2) * 0.95 - dp / 2) for p in pr], seam - 0.01, seam + 0.01, "PLASTIC", 0.001); front = lambda x: -dp + 0.012 * (x / (w / 2 - 0.018)) ** 2
        for x, z in [(x, seam + dz) for x in (-0.105, 0.0, 0.105) for dz in (-0.022, 0.022)] + [(0.122, z0 + 0.10 + 0.13 * i) for i in range(9) if abs(z0 + 0.10 + 0.13 * i - seam) > 0.05]:
            T = k.T; k.T = T @ Matrix.Translation((x, front(x) + 0.0004, z)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.lathe([(-0.002, 0.0062), (0.0012, 0.0062), (0.0026, 0.0045), (0.0030, 0.002)], "ZINC", 18); k.T = T
    big = [(p[0] * 1.022, (p[1] + dp / 2) * 1.05 - dp / 2) for p in pr]; k.loft(big, z0, z0 + 0.034, "CAP", 0.006); k.loft(big, z1 - 0.034, z1, "CAP", 0.006)
    for i in (-1, 0, 1): T = k.T; k.T = T @ Matrix.Translation((i * 0.095, -dp - 0.0035 + 0.0125 * (i * 0.095 / (w / 2)) ** 2, z0 + 0.017)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.hexa(0, 0, 0, "ZINC", 0.0062, 0.005, 0.3 * i, stud=0); k.T = T
    ends = []
    for i in range(conn):
        cx = (i - (conn - 1) / 2) * 0.062; cy = -0.058 + (0.014 if i % 2 else -0.012); T = k.T; k.T = T @ Matrix.Translation((cx, cy, z0)) @ Matrix.Rotation(math.pi, 4, 'X')
        k.lathe([(-0.002, 0.021), (0.006, 0.021), (0.008, 0.015), (0.012, 0.015)], "ZINC", 32); k.lathe([(0.012, 0.0185), (0.036, 0.0185)], "ZINC", 6, smooth=False); k.lathe([(0.036, 0.0165), (0.070, 0.0165), (0.074, 0.013)], "PLASTIC", 28); ends.append(k.T @ Vector((0, 0, 0.07))); k.T = T
    if pipe:
        k.lathe([(0, 0), (0, 0)], "GALV", 3, cap=False); T = k.T; k.T = T @ Matrix.Translation((0, 0.115, 0)); k.lathe([(z0 - 0.16, 0.036), (z0 - 0.158, 0.038), (z1 + 0.12, 0.038), (z1 + 0.122, 0.02)], "GALV", 40); k.T = T
        for z in (z0 + 0.16, z1 - 0.22):
            k.box(-0.06, 0.06, -0.002, 0.012, z - 0.045, z + 0.045, "GALV", 0.002); k.box(-0.055, -0.045, 0.0, 0.10, z - 0.04, z + 0.04, "GALV", 0.002); k.box(0.045, 0.055, 0.0, 0.10, z - 0.04, z + 0.04, "GALV", 0.002)
            k.box(-0.085, 0.085, 0.068, 0.077, z - 0.04, z + 0.04, "GALV", 0.002); k.box(-0.085, 0.085, 0.154, 0.163, z - 0.04, z + 0.04, "GALV", 0.002)
            for sx in (-0.066, 0.066):
                T = k.T; k.T = T @ Matrix.Translation((sx, 0.0685, z)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.hexa(0, 0, 0, "ZINC", 0.0105, 0.010, 0.2, stud=0.02); k.T = T @ Matrix.Translation((sx, 0.060, z)) @ Matrix.Rotation(-math.pi / 2, 4, 'X'); k.lathe([(0, 0.006), (0.14, 0.006)], "ZINC", 12); k.T = T
    k.at(); return ends
def mount(k, x, y, z, corner):
    """A square tube from a mast leg out to an antenna pipe."""
    a = mw(*corner, z); q = Vector((x, y, z)); d = (q - a).normalized(); k.T = Matrix.Translation(a) @ Matrix((d, Vector((0, 0, 1)).cross(d), Vector((0, 0, 1)))).transposed().to_4x4(); L_ = (q - a).length; k.box(-0.09, L_ + 0.05, -0.025, 0.025, -0.025, 0.025, "GALV", 0.004); k.box(L_ - 0.045, L_ + 0.045, -0.05, 0.05, -0.05, 0.05, "GALV", 0.003); k.at()
k = Kit(); A1 = dict(x=-1.20, y=-0.22, z0=-0.20, z1=1.30, rz=math.radians(-24), skin="PANEL2", seam=0.235); E1 = panel(k, **A1)
A2 = dict(x=-0.05, y=0.50, z0=0.205, z1=1.60, rz=math.radians(38)); E2 = panel(k, **A2)
for a, c, zs in ((A1, (-HW, -HW), (-0.10, 0.36)), (A2, (HW, HW), (0.0, 0.40))):
    px, py = a["x"] - 0.115 * math.sin(a["rz"]), a["y"] + 0.115 * math.cos(a["rz"])
    for z in zs: mount(k, px, py, z, c)
k.obj("sectors"); k = Kit()
k.face(mw(-HW + 0.12, -HW, 0) + Vector((0, 0, 0)), mdir(1, 0), mdir(0, -1)); k.at()

# ── cables: a run down the near face with clamps, jumpers from the antennas, earth leads ──
k = Kit(); RUN = [mw(-0.120 + 0.034 * i, -HW + 0.075, 0) for i in range(5)]
def cable(pts, r=0.0095, mat="CABLE", seg=18): k.tube(pts, r, mat, seg, step=0.02)
for i, p in enumerate(RUN):
    r = (0.0125, 0.0125, 0.0095, 0.0125, 0.0095)[i]; tp = 0.40 - 0.03 * i
    cable([Vector((p.x + 0.0025 * math.sin(z * 5 + i * 2), p.y, z)) for z in [-2.0 + 0.2 * j for j in range(11)]] + [Vector((p.x, p.y, 0.15)), Vector((p.x, p.y, tp - 0.06)), mw(0.0, 0.0, tp + 0.03), mw(0.12, 0.15, tp)], r)
for z in (-0.62, -0.335, 0.03, 0.27):                                                                # clamps: a steel strap and moulded blocks
    q = mw(-0.052, -HW + 0.075, z); k.face(q, mdir(1, 0), mdir(0, -1)); k.box(-0.095, 0.095, -0.013, 0.013, 0.004, 0.020, "PLASTIC", 0.003); k.box(-0.100, 0.100, -0.0125, 0.0125, 0.020, 0.0235, "TIN", 0.001); k.box(-0.095, 0.095, -0.013, 0.013, -0.022, -0.004, "PLASTIC", 0.003)
    for x in (-0.085, 0.085): k.hexa(x, 0, 0.0235, "ZINC", 0.0075, 0.007, 0.4, stud=0.008)
    k.at(); k.angle(mw(-HW + 0.01, -HW + 0.100, z + 0.02), mw(HW - 0.01, -HW + 0.100, z + 0.02), (0, 0, -1), mdir(0, 1), 0.04, 0.005, "GALV")
for i, p in enumerate(E1):                                                                           # jumpers from the left antenna, hanging in drip loops
    dr = 0.16 + 0.035 * i; q = mw(-HW + 0.10 + 0.012 * i, -HW + 0.16 + 0.03 * i, 0.0); cable([p, p - Vector((0, 0, 0.06)), p + Vector((0.05, 0.01, -dr)), p + Vector((0.16, 0.03, -dr - 0.055)), Vector((q.x - 0.06, q.y - 0.02, -0.42 - 0.02 * i)), Vector((q.x + 0.02, q.y, -0.27)), Vector((q.x + 0.05, q.y + 0.03, -0.05))], 0.0085)
for i, p in enumerate(E2): cable([p, p - Vector((0, 0, 0.08)), p + Vector((-0.06, 0, -0.17 - 0.02 * i)), mw(HW - 0.08, HW - 0.1, -0.22 - 0.03 * i), mw(HW - 0.12, HW - 0.14, -0.6), mw(HW - 0.12, HW - 0.14, -1.6)], 0.0085, seg=12)
BC = mw(0.035, -HW - 0.040, -0.175); k.face(BC, mdir(1, 0), mdir(0, -1))                                # the brass earthing bar on its insulators
BL, BZH, BTH = 0.155, 0.031, 0.014; LUG = [-0.075, -0.025, 0.030, 0.080]; MATS["BRASS"] = brass_bar(BC, [(x, 0.0) for x in (-0.125, 0.125)] + [(x, 0.002) for x in LUG], BL, BZH)
T = k.T; k.T = T @ Matrix.Rotation(math.pi / 2, 4, 'Y'); rr = 0.0045                                      # a bar with softened edges, drawn along its length
k.loft([(-(BTH / 2 + sx * (BTH / 2 - rr) + rr * math.cos(a)), sy * (BZH - rr) + rr * math.sin(a)) for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in [(a0 + j / 4) * math.pi / 2 for j in range(5)]], -BL, BL, "BRASS", 0.003); k.T = T
for x in (-0.125, 0.125): T = k.T; k.T = T @ Matrix.Translation((x, 0, 0)) @ Matrix.Rotation(math.pi, 4, 'X'); k.lathe([(0, 0.016), (0.010, 0.019), (0.020, 0.015), (0.030, 0.019), (0.040, 0.016)], "INSUL", 32); k.T = T; k.hexa(x, 0, BTH, "ZINC", 0.0095, 0.008, x * 9, stud=0.008)
for i, x in enumerate(LUG):
    k.box(x - 0.014, x + 0.014, -0.052, 0.012, BTH, BTH + 0.0035, "TIN", 0.001); k.hexa(x, -0.004, BTH + 0.0035, "ZINC", 0.0105, 0.009, i * 0.4, stud=0.010); T = k.T; k.T = T @ Matrix.Translation((x, -0.048, BTH + 0.007)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.lathe([(0, 0.0085), (0.003, 0.0095), (0.034, 0.0095), (0.036, 0.0075)], "TIN", 24); k.T = T
W_ = [k.T @ Vector((x, -0.08, BTH + 0.007)) for x in LUG]; k.at()
k.angle(mw(-HW + 0.02, -HW + 0.001, -0.150), mw(HW - 0.02, -HW + 0.001, -0.150), (0, 0, -1), mdir(0, 1), 0.05, 0.005, "GALV")
for i, p in enumerate(W_):
    sd = (-1, -1, 1, 1)[i]; e_ = mw((-HW + 0.10, -HW + 0.13, HW - 0.12, HW - 0.09)[i], -HW + 0.03, -0.50 - 0.05 * (i % 2)); cable([p + Vector((0, 0, 0.012)), p + Vector((0, 0, -0.05)), p * 0.62 + e_ * 0.38 + Vector((0, -0.015, -0.02)), p * 0.2 + e_ * 0.8 + Vector((0, -0.01, 0.0)), e_ + Vector((0, 0.0, -0.09)), e_ + Vector((0, 0.01, -0.22)), e_ + Vector((0, 0.01, -0.5)), e_ + Vector((0, 0.02, -1.2))], 0.0062, "EARTH")
k.obj("cables")

def sway_at(f): p = 2 * math.pi * (f - 1) / NF; return 0.62 * math.sin(3 * p + 0.4) + 0.30 * math.sin(4 * p + 1.9) + 0.12 * math.sin(7 * p)

# ── the red warning lamp on the top plate, and the wind instruments on their boom ──
k = Kit(); LX = mw(-0.02, -0.12, 0); k.at(LX.x, LX.y, TOP + 0.006); k.lathe([(0, 0.075), (0.008, 0.075), (0.010, 0.060), (0.050, 0.060), (0.053, 0.072), (0.064, 0.072), (0.066, 0.066)], "CASE", 64)
for i in range(6): a = i * math.pi / 3; k.hexa(0.0675 * math.cos(a), 0.0675 * math.sin(a), 0.008, "ZINC", 0.005, 0.005, a, washer=False)
pr = [(0.064, 0.056)]
for i in range(9): z = 0.068 + i * 0.0115; r = 0.056 - 0.0010 * i; pr += [(z, r), (z + 0.0029, r + 0.0024), (z + 0.0057, r + 0.0032), (z + 0.0086, r + 0.0024)]
k.lathe(pr + [(0.173, 0.045), (0.180, 0.038), (0.184, 0.028)], "REDL", 96, cap=False)                      # ribbed outside, plain inside: the wall is 5 mm
k.lathe([(0.066, 0.0505), (0.165, 0.0425), (0.178, 0.030)], "REDL", 64, cap=False)
k.lathe([(0.176, 0.040), (0.180, 0.044), (0.186, 0.043), (0.193, 0.034), (0.197, 0.018), (0.198, 0.010), (0.207, 0.010), (0.209, 0.006)], "CAP", 48)      # a dusty metal cap
k.lathe([(0.060, 0.050), (0.068, 0.050), (0.069, 0.020), (0.084, 0.0175), (0.092, 0.0175), (0.094, 0.012)], "HOLDER", 40)
k.lathe([(0.092, 0.012), (0.100, 0.016), (0.112, 0.0215), (0.126, 0.0225), (0.138, 0.018), (0.145, 0.009), (0.147, 0.0001)], "BULB", 40, cap=False)
k.tube([(0.0125 * math.cos(a), 0.0125 * math.sin(a), 0.122 + 0.0022 * math.sin(5 * a)) for a in [2 * math.pi * i / 60 for i in range(61)]], 0.0017, "FILA", 8, cr=False)
for a in (0.4, 2.5, 4.6): k.tube([(0.004 * math.cos(a), 0.004 * math.sin(a), 0.092), (0.0125 * math.cos(a), 0.0125 * math.sin(a), 0.121)], 0.0007, "TIN", 6, cr=False)
for i in range(6):                                                                                   # the wire guard
    a = 2 * math.pi * i / 6 + 0.32; c_, s_ = math.cos(a), math.sin(a); k.tube([(0.068 * c_, 0.068 * s_, 0.058), (0.068 * c_, 0.068 * s_, 0.150), (0.062 * c_, 0.062 * s_, 0.176), (0.046 * c_, 0.046 * s_, 0.190), (0.030 * c_, 0.030 * s_, 0.196)], 0.0021, "CASE", 10, step=0.008)
for z, r in ((0.098, 0.0695), (0.142, 0.0695)): k.tube([(r * math.cos(2 * math.pi * i / 72), r * math.sin(2 * math.pi * i / 72), z) for i in range(73)], 0.0019, "CASE", 8, cr=False)
k.tube([(-0.06, 0.02, 0.03), (-0.10, 0.03, 0.03), (-0.13, 0.05, 0.01), (-0.16, 0.10, -0.05), (-0.17, 0.12, -0.2)], 0.006, "CABLE", 14); k.at()
BZ, AX, VX = 0.335, Vector((0.66, 0.02, 0)), Vector((0.29, 0.02, 0))
s0 = mw(HW, 0.0, BZ); d = (AX - Vector((s0.x, s0.y, 0))).normalized(); AX.z = VX.z = BZ; b0 = s0 - d * 0.10; k.tube([b0, AX + (AX - b0).normalized() * 0.03], 0.0165, "GALV", 28, cr=False)
for q in (AX, VX): k.at(q.x, q.y, BZ); k.box(-0.026, 0.026, -0.024, 0.024, -0.024, 0.022, "TIN", 0.003); k.hexa(0, 0, 0.0, "ZINC", 0.008, 0.028, 0.2, washer=False)
k.at(AX.x, AX.y, BZ); k.lathe([(0.02, 0.009), (0.085, 0.009), (0.087, 0.019), (0.092, 0.021), (0.150, 0.021), (0.156, 0.017), (0.158, 0.008), (0.176, 0.008)], "PLASTIC", 36)
k.at(VX.x, VX.y, BZ); k.lathe([(0.02, 0.009), (0.075, 0.009), (0.077, 0.019), (0.082, 0.021), (0.125, 0.021), (0.131, 0.017), (0.133, 0.008), (0.150, 0.008)], "PLASTIC", 36); k.at()
TIES = [AX + Vector((-0.045, -0.004, -0.024)), VX + Vector((-0.055, -0.004, -0.024)), s0 + Vector((0.05, -0.004, -0.024))]
for q in TIES: k.along(q + Vector((-0.004, 0.004, 0.024)), (1, 0, 0)); k.lathe([(-0.005, 0.0172), (-0.005, 0.0205), (0.005, 0.0205), (0.005, 0.0172)], "PLASTIC", 28, cap=False); k.lathe([(-0.006, 0.0001), (-0.006, 0.0001)], "PLASTIC", 3, cap=False)
k.at(); k.tube([AX + Vector((0.02, -0.012, 0.09)), AX + Vector((0.034, -0.02, 0.03)), AX + Vector((0.02, -0.022, -0.026)), TIES[0] + Vector((0.004, 0, -0.004))], 0.0058, "CABLE", 14)
k.obj("lamp_and_boom")
# ── the instrument cable: tied to the boom at three places, slack between the ties, moving in the wind ──
def loose(sway):
    pts = [TIES[0] + Vector((0.004, 0, -0.004))]
    for a, b_, sag in ((TIES[0], TIES[1], 0.105), (TIES[1], TIES[2], 0.150)):
        for i in range(1, 41): t = i / 40; h_ = 4 * t * (1 - t); pts.append(a.lerp(b_, t) + Vector((sway * h_ ** 1.4 * 0.9, -sway * h_ * 0.8, -0.004 - sag * h_ + abs(sway) * 0.35 * h_)))
    pts.append(TIES[2] + Vector((-0.09, 0.03, -0.03))); q = Kit(); q.tube(pts, 0.0058, "CABLE", 14, cr=False); return q
lo = loose(0.0).obj("loose_cable"); lo.shape_key_add(name="Basis"); sk = lo.shape_key_add(name="sway", from_mix=False); sk.slider_min, sk.slider_max = -1.5, 1.5
for i, v in enumerate(loose(0.100).v): sk.data[i].co = v
k = Kit(); k.lathe([(-0.008, 0.012), (0.012, 0.013), (0.018, 0.009), (0.021, 0.003)], "CUP", 28)
for i in range(3):                                                                                   # three conical cups
    a = 2 * math.pi * i / 3; k.T = Matrix.Rotation(a, 4, 'Z'); k.tube([(0.008, 0, 0.004), (0.082, 0, 0.004)], 0.0032, "CUP", 10, cr=False)
    k.T = Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((0.106, 0, 0.004)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.lathe([(-0.016, 0.033), (-0.016, 0.0345), (-0.008, 0.033), (0.012, 0.022), (0.026, 0.011), (0.031, 0.004), (0.032, 0.0001)], "CUP", 36, cap=False); k.lathe([(-0.0155, 0.033), (-0.008, 0.031), (0.012, 0.020), (0.028, 0.0001)], "CUP", 36, cap=False)
cups = k.obj("cups", AX + Vector((0, 0, 0.176)))
k = Kit(); k.lathe([(-0.008, 0.011), (0.012, 0.012), (0.018, 0.008)], "CUP", 28); k.tube([(-0.115, 0, 0.004), (0.13, 0, 0.004)], 0.0036, "CUP", 12, cr=False); k.T = Matrix.Translation((-0.115, 0, 0.004)) @ Matrix.Rotation(-math.pi / 2, 4, 'Y'); k.lathe([(-0.02, 0.008), (0.012, 0.0085), (0.024, 0.002)], "TIN", 20); k.at()
k.add([(x, y, z) for y in (-0.0012, 0.0012) for x, z in ((0.085, 0.004), (0.115, 0.050), (0.175, 0.056), (0.165, 0.004), (0.175, -0.048), (0.115, -0.042))], [(0, 1, 2, 3, 4, 5), (6, 7, 8, 9, 10, 11)] + [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)], "CUP"); vane = k.obj("vane", VX + Vector((0, 0, 0.150)))
def cups_at(f): return 0.5 + 2 * math.pi * CUP_TURNS * (f - 1) / NF
def vane_at(f): p = 2 * math.pi * (f - 1) / NF; return math.radians(-22 + 11 * math.sin(p + 0.6) + 6 * math.sin(3 * p + 2.0) + 2.5 * math.sin(5 * p))
def red_at(f): s = 0.5 - 0.5 * math.cos(2 * math.pi * RED_CYCLES * (f - 1) / NF); return 0.03 + 0.97 * s ** 1.5

# ── the camera's fixed numbers (the city is placed through them) ─────────────
DIST, CAMZ, AIMX, AIMZ, LENS, FSTOP = 7.6, -0.42, 0.0, 0.0, 100, 4.5

# ── the city: invented blocks and towers, laid out by where they stand in the picture ──
class City:
    def __init__(s): s.v, s.f, s.uv, s.k, s.m = [], [], [], [], []
    def prism(s, pts0, z0, pts1, z1, kind, off):
        """A storey stack: outline pts0 at z0 to pts1 at z1, uv in metres along the wall."""
        n = len(pts0); b = len(s.v); s.v += [(x, y, z0) for x, y in pts0] + [(x, y, z1) for x, y in pts1]; run = 0.0
        for i in range(n):
            j = (i + 1) % n; w = math.dist(pts0[i], pts0[j]); s.f.append((b + i, b + j, b + n + j, b + n + i)); s.uv += [(off + run, z0 - GROUND), (off + run + w, z0 - GROUND), (off + run + w, z1 - GROUND), (off + run, z1 - GROUND)]; run += w; s.k += [kind] * 4; s.m.append(0)
        s.f.append(tuple(range(b + n, b + 2 * n))); s.uv += [(0, 0)] * n; s.k += [kind] * n; s.m.append(1)
C = City(); GRID = math.radians(33)
def outline(x, y, w, d, cut=0.0, rot=GRID, sx=1.0, dx=0.0):
    w *= sx; d *= sx; c = cut * min(w, d); p = [(-w / 2 + c, -d / 2), (w / 2 - c, -d / 2), (w / 2, -d / 2 + c), (w / 2, d / 2 - c), (w / 2 - c, d / 2), (-w / 2 + c, d / 2), (-w / 2, d / 2 - c), (-w / 2, -d / 2 + c)] if cut else [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    ca, sa = math.cos(rot), math.sin(rot); return [(x + (a + dx) * ca - b * sa, y + (a + dx) * sa + b * ca) for a, b in p]
def tower(sx, top, dist, ws, style, lit=0.10, rot=GRID):
    """sx, top, ws: where it stands, how high it reaches and how wide it looks, in metres at the mast's distance."""
    q = dist / DIST; x, y = sx * q, dist - DIST; h = CAMZ + (top - CAMZ) * q; w = ws * q / (abs(math.cos(rot)) + 0.7 * abs(math.sin(rot))); d = 0.7 * w; o = R.randrange(1000) * 7.5 * 3
    kind = (R.choice((0.0, 0.0, 0.35, 0.8)), R.random(), lit, 1.0); H = h - GROUND; O = lambda *a, **k: outline(x, y, w, d, *a, rot=rot, **k); g = GROUND
    solid = (0.0, 0.0, 0.0, 1.0)
    if style == "slab": C.prism(O(), g, O(), h - 3, kind, o); C.prism(O(sx=1.015), h - 3, O(sx=1.015), h - 1.5, solid, o); C.prism(O(sx=0.45, dx=w * 0.12), h - 1.5, O(sx=0.45, dx=w * 0.12), h + 4.5, solid, o); C.prism(O(sx=0.14, dx=-w * 0.3), h - 1.5, O(sx=0.14, dx=-w * 0.3), h + 2.5, solid, o)
    if style == "step":
        for a, b, s_ in ((0, 0.62, 1.0), (0.62, 0.84, 0.80), (0.84, 0.95, 0.58), (0.95, 1.0, 0.30)): C.prism(O(0.10, sx=s_), g + H * a, O(0.10, sx=s_), g + H * b, kind, o); C.prism(O(0.10, sx=s_ * 1.03), g + H * b - 1.2, O(0.10, sx=s_ * 1.03), g + H * b, solid, o)
    if style == "wedge":
        C.prism(O(), g, O(), g + H * 0.86, kind, o); p0 = O(); p1 = O(sx=1.0); b = len(C.v); z0, z1, z2 = g + H * 0.86, h, g + H * 0.90; C.v += [(px, py, z0) for px, py in p0] + [(px, py, z) for (px, py), z in zip(p1, (z2, z1, z1, z2))]
        for i in range(4): j = (i + 1) % 4; C.f.append((b + i, b + j, b + 4 + j, b + 4 + i)); wl = math.dist(p0[i], p0[j]); C.uv += [(o, z0 - g), (o + wl, z0 - g), (o + wl, H), (o, H)]; C.k += [kind] * 4; C.m.append(0)
        C.f.append((b + 4, b + 5, b + 6, b + 7)); C.uv += [(0, 0)] * 4; C.k += [solid] * 4; C.m.append(1)
    if style == "taper": C.prism(O(0.22), g, O(0.22), g + H * 0.45, kind, o); C.prism(O(0.22), g + H * 0.45, O(0.22, sx=0.74), g + H * 0.95, kind, o); C.prism(O(0.22, sx=0.70), g + H * 0.95, O(0.22, sx=0.60), h, solid, o)
    if style == "twin": C.prism(O(sx=1.0), g, O(sx=1.0), g + H * 0.90, kind, o); C.prism(O(sx=0.46, dx=-w * 0.26), g + H * 0.90, O(sx=0.46, dx=-w * 0.26), h, kind, o); C.prism(O(sx=0.40, dx=w * 0.28), g + H * 0.90, O(sx=0.40, dx=w * 0.28), g + H * 0.955, solid, o)
    if style in ("step", "taper"): r = 0.006 * q; C.prism([(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)], h, [(x - r / 3, y - r / 3), (x + r / 3, y - r / 3), (x + r / 3, y + r / 3), (x - r / 3, y + r / 3)], h + H * 0.13, solid, o)
CITY = [(1.12, 0.30, 900, 0.21, "step", .10), (0.86, 0.05, 700, 0.27, "slab", .12), (1.36, 0.02, 640, 0.30, "twin", .10), (0.60, 0.20, 1150, 0.17, "taper", .10), (0.40, -0.02, 850, 0.22, "slab", .12), (0.99, 0.12, 1500, 0.13, "wedge", .06), (0.73, 0.16, 1700, 0.12, "slab", .05), (1.27, 0.17, 1600, 0.13, "taper", .05),
    (0.20, 0.10, 1300, 0.15, "wedge", .08), (0.02, -0.08, 900, 0.24, "twin", .1), (-0.20, 0.14, 1400, 0.14, "step", .08), (-0.42, -0.05, 1000, 0.22, "slab", .1), (-0.72, 0.06, 1250, 0.17, "taper", .08), (-0.95, -0.06, 800, 0.24, "slab", .1), (-1.25, 0.16, 1150, 0.18, "step", .09), (-1.45, -0.02, 750, 0.25, "twin", .1)]
for t in CITY: tower(*t)
for i in range(46): d_ = R.uniform(1800, 3600); tower(-1.75 + i * 0.078 + R.uniform(-.03, .03), R.uniform(-0.30, 0.02) + 0.10 * math.exp(-((i - 33) / 7) ** 2), d_, R.uniform(0.07, 0.15), R.choice(("slab", "slab", "step", "wedge", "twin")), 0.03)
for i in range(34): d_ = R.uniform(430, 800); tower(-1.75 + i * 0.105 + R.uniform(-.03, .03), R.uniform(-0.52, -0.26) - 0.06 * (700 - d_) / 300, d_, R.uniform(0.14, 0.26), R.choice(("slab", "slab", "twin", "step")), 0.09)
me = bpy.data.meshes.new("city"); me.from_pydata(C.v, [], C.f); me.materials.append(MATS["FACADE"]); me.materials.append(MATS["ROOF"]); me.polygons.foreach_set("material_index", C.m)
uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", np.array(C.uv, dtype=np.float32).ravel()); ca = me.color_attributes.new("kind", 'FLOAT_COLOR', 'CORNER'); ca.data.foreach_set("color", np.array(C.k, dtype=np.float32).ravel()); me.update()
sc.collection.objects.link(bpy.data.objects.new("city", me))
k = Kit(); k.box(-9000, 9000, 60, 16000, GROUND - 1, GROUND, "STREET", 0.01); k.obj("ground")

# ── light: a warm floodlight from a roof to the left, the evening sky for the rest ──
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("roof_flood", (1.0, 0.79, 0.57), 270, 0.5, (-3.7, -3.2, -0.8), (-0.3, -0.2, 0.0), sy=0.5)      # warm key, low and to the left
area("sky_edge", (0.55, 0.78, 1.0), 420, 2.0, (3.4, 2.6, 2.4), (-0.3, 0, 0.0), sy=2.0)      # the brighter part of the sky, behind on the right
area("sky_soft", (0.62, 0.80, 1.0), 26, 3.0, (1.5, -5.0, 4.0), (-0.2, 0, 0.0), sy=2.0)
area("brass_card", (1.0, 0.90, 0.74), 9.0, 0.30, (1.95, -3.55, -0.05), (-0.4, -0.3, -0.18), sy=1.0)      # what the brass and the dish cover mirror
rl = bpy.data.lights.new("red_glow", 'POINT'); rl.color = (1.0, 0.05, 0.015); rl.shadow_soft_size = 0.012; rlo = bpy.data.objects.new("red_glow", rl); sc.collection.objects.link(rlo); rlo.location = LX + Vector((0, 0, TOP + 0.128))
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; s = sep(N, L, D); el = s[2]
rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, el, -0.05, 0.95, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#4a4a44"), (0.052, "#a58c66"), (0.092, "#94896d"), (0.135, "#667577"), (0.20, "#3f5764"), (1.0, "#2e4654")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
cl = noise(N, L, scaled(N, L, D, (1.0, 1.0, 5.5)), 9.0, 5.0, 0.55); L.new(mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, cl, 0.42, 0.62, 0.0, 0.85), rng(N, L, el, 0.02, 0.10, 0.45, 1.0)), rp.outputs[0], lin("#2a373e")), N["Background"].inputs[0]); N["Background"].inputs[1].default_value = 0.8

# ── camera: a closed ellipse; every moving part keyed on every frame, past both ends of the loop ──
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.1; cam.clip_end = 20000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = LENS; cam.dof.aperture_fstop = FSTOP
AIM, FOCUS = Vector((AIMX, 0, AIMZ)), Vector((-0.2, -0.42, -0.1))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    loc = Vector((AIMX + 0.15 * math.sin(ph), -DIST + 0.22 * push, CAMZ + 0.05 * push)); rot = (AIM - loc).to_track_quat('-Z', 'Y'); return loc, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1)))
MOVES = dict(cups=cups_at, vane=vane_at, sway=sway_at, red=red_at)
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, %.2e rad" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(a[1], b[1])))); print({n: "%.2e" % ((g(NF + 1) - g(1)) % (2 * math.pi / 3)) if n == "cups" else "%s %.2e" % (n, g(NF + 1) - g(1)) for n, g in MOVES.items()}, "cup step %.1f deg of 120" % (360 * CUP_TURNS / NF)); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    cups.rotation_euler[2] = cups_at(f); cups.keyframe_insert("rotation_euler", frame=f); vane.rotation_euler[2] = vane_at(f); vane.keyframe_insert("rotation_euler", frame=f)
    sk.value = sway_at(f); sk.keyframe_insert("value", frame=f); r_ = red_at(f); rl.energy = 0.22 * r_; rl.keyframe_insert("energy", frame=f)
    for v_, g_ in RED: v_.outputs[0].default_value = g_ * r_; v_.outputs[0].keyframe_insert("default_value", frame=f)
# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 0; cy.transparent_max_bounces = 10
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
