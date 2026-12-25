"""substation-insulators, Blender Cycles: the high-voltage bushings of a power transformer in an outdoor substation, blue hour.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Two things move, both pure functions of the frame number:
  - the camera, a closed ellipse keyed on every frame as a function of ph = 2*pi*(f-1)/300;
  - the cooling fan on the first radiator, FAN_TURNS whole turns a loop.
Gold appears once: the brass terminal clamp on top of the nearest bushing.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check camera and fan at frames 1 and 301 and stop.

Units are metres, at real size. z = 0 is the transformer's lid, the ground lies at z = GROUND. The transformer runs along x,
its bushings stand at x = 0, 1.6, 3.2 on y = 0; its radiators hang on the positive y side. The yard lies beyond, on the same grid.
Everything is built here from code. There are no texture files, logos, labels, digits or letters.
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
FAN_TURNS, BLADES, GROUND = 3, 5, -3.2
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── materials ────────────────────────────────────────────────────────────────
HAZE = [v * 0.55 for v in lin("#4f6268")[:3]] + [1]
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
def glaze_mat(name, col, deep):
    """Glazed porcelain after rain: a hard clear glaze, thin at the rims, road dust on the upper faces washed into radial streaks."""
    m, N, L, b = new_mat(name); P = ocoord(N); G = geo(N); s = sep(N, L, P)
    r = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s[0], s[0]), mth(N, L, 'MULTIPLY', s[1], s[1])))
    c = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'DIVIDE', s[0], r), c.inputs[0]); L.new(mth(N, L, 'DIVIDE', s[1], r), c.inputs[1]); L.new(mth(N, L, 'MULTIPLY', s[2], 5.0), c.inputs[2])
    st = noise(N, L, c.outputs[0], 3.6, 1.0, 0.5); st2 = noise(N, L, c.outputs[0], 24.0, 1.0, 0.5); up = rng(N, L, sep(N, L, G.outputs["Normal"])[2], -0.15, 0.75, 0.0, 1.0)
    inner = rng(N, L, r, 0.085, 0.135, 1.0, 0.30); blot = noise(N, L, P, 14.0, 3.0, 0.6)
    d = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, st, 0.38, 0.66, 0.0, 1.0), rng(N, L, st2, 0.34, 0.66, 0.75, 1.0)), mth(N, L, 'MULTIPLY', rng(N, L, up, 0, 1, 0.10, 1.0), inner))
    d = mth(N, L, 'MULTIPLY', d, rng(N, L, blot, 0.35, 0.60, 0.45, 1.0))
    body = mix(N, L, rng(N, L, blot, 0.35, 0.68, 0.0, 1.0), lin(col), lin(deep))
    L.new(mix(N, L, mth(N, L, 'MULTIPLY', d, 0.62), body, lin("#79705f")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, blot, 0.3, 0.7, 0.10, 0.20), mth(N, L, 'MULTIPLY', d, 0.26)), b.inputs["Roughness"]); b.inputs["Coat Weight"].default_value = 0.8; b.inputs["Coat Roughness"].default_value = 0.05
    bump(N, L, b, noise(N, L, P, 55.0, 2.0, 0.5), 0.0010, 0.35); return m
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
def lamp():
    m, N, L, b = new_mat("far_lamp"); b.inputs["Base Color"].default_value = lin("#000000"); b.inputs["Emission Color"].default_value = (0.75, 0.88, 1.0, 1); b.inputs["Emission Strength"].default_value = 0.85; return m
def water():
    m, N, L, b = new_mat("water"); b.inputs["Base Color"].default_value = lin("#20262a"); b.inputs["Roughness"].default_value = 0.03; b.inputs["Specular IOR Level"].default_value = 0.6; return m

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

MATS = dict(GLAZE=glaze_mat("porcelain", "#341c13", "#1c0f0a"), PAINT=paint_mat("tank_paint", "#475157", streak=0.8, rust=0.9), DRUM=paint_mat("drum_paint", "#566268", 0.5, dirt="#211c17", streak=1.0, rust=1.0), RAD=paint_mat("radiator_paint", "#465157", 0.40, streak=0.65, rust=0.5),
    CAST=metal("cast_aluminium", "#7f8182", 0.44, met=0.9, scale=170.0, bmp=0.0005, var=0.12), ZINC=metal("galvanised", "#8b9092", 0.44, scale=140.0, tk=0.7), BRASS=metal("brass", "#d8ab58", 0.32, var=0.10, scale=110.0, tarnish="#55452a", tk=0.75, stretch=(1, 1, 0.15)),
    CABLE=metal("aluminium_cable", "#6f7476", 0.50, tk=0.6), GASKET=plain("gasket", "#0b0b0b", 0.6), WATER=water(), CEMENT=plain("cement", "#5d5a54", 0.85), DARK=plain("dark", "#050606", 0.8, spec=0.1), GLASS=plain("gauge_glass", "#0c1012", 0.08),
    DIAL=plain("dial", "#8c9090", 0.5), YSTEEL=haze(plain("yard_steel", "#23282a", 0.6, 0.2), 260.0), YPORC=haze(plain("yard_porcelain", "#33281f", 0.3), 260.0), YWIRE=haze(plain("yard_wire", "#15191b", 0.5), 260.0),
    YGROUND=haze(plain("yard_gravel", "#2b2c2b", 0.95, spec=0.2), 450.0), YDARK=haze(plain("trees", "#0a0f10", 0.95, spec=0.0), 1500.0), LAMP=lamp(), YBOX=haze(plain("yard_box", "#4a5458", 0.5), 150.0))
R = random.Random(11)

# ── the bushing ──────────────────────────────────────────────────────────────
Z0, SHEDS, PITCH, CORE = 0.285, 9, 0.047, 0.088                 # first shed, count, spacing, body radius
def shed_profile():
    """The outline of the porcelain, bottom to top: sheds slope down and outward, wide and narrow in turn, a drip lip under each rim."""
    p = [(Z0 - 0.030, CORE + 0.004), (Z0 - 0.012, CORE + 0.002)]
    for i in range(SHEDS):
        z = Z0 + i * PITCH; r = 0.137 if i % 2 == 0 else 0.119; h = 0.0245 + (0.003 if i % 2 == 0 else 0)
        p += [(z, CORE), (z + 0.004, CORE + 0.0025), (z + 0.0065, CORE + 0.010), (z + 0.0055, r - 0.014), (z + 0.0025, r - 0.0085), (z - 0.0010, r - 0.0055), (z - 0.0018, r - 0.0030), (z + 0.0002, r - 0.0008), (z + 0.0030, r), (z + 0.0058, r - 0.0012), (z + 0.0078, r - 0.0045)]
        for t in (0.25, 0.5, 0.75): p.append((z + 0.0078 + (h - 0.0078) * t ** 1.25, r - 0.0045 + (CORE + 0.011 - r + 0.0045) * t))
        p += [(z + h, CORE + 0.0085), (z + h + 0.004, CORE + 0.003), (z + h + 0.009, CORE)]
    zt = Z0 + SHEDS * PITCH; return p + [(zt + 0.004, CORE), (zt + 0.020, CORE + 0.002)], zt + 0.020
PROF, ZT = shed_profile()
GROW = 1.22                                                       # size of the terminal fittings and the conductor
UPDIR = Vector((-0.50, 0.62, 0.60)).normalized()                  # the way the conductor leaves the terminal
def bushing(name, x, hero=False):
    gold = "BRASS" if hero else "CAST"; seg = 240 if hero else 96
    k = Kit(); k.lathe([(0.0, 0.185), (0.150, 0.185)], "PAINT", 160)                                     # turret, welded to the lid
    k.lathe([(-0.002, 0.198), (0.006, 0.194), (0.012, 0.186)], "PAINT", 160); k.disc(0.232, 0.150, 0.172, "PAINT", 64); k.disc(0.226, 0.172, 0.178, "GASKET", 64, 0.001)
    k.disc(0.232, 0.178, 0.198, "CAST", 64, 0.004); k.lathe([(0.198, 0.150), (0.205, 0.135), (0.225, 0.124), (0.250, 0.121), (0.262, 0.117), (0.266, 0.110), (0.264, 0.094)], "CAST", 64, cap=False); k.lathe([(0.262, 0.108), (0.268, 0.100), (0.270, 0.090)], "CEMENT", 48, cap=False)
    for i in range(12): a = 2 * math.pi * (i + 0.35) / 12; k.hexa(0.211 * math.cos(a), 0.211 * math.sin(a), 0.198, "ZINC", 0.0125, 0.011, R.uniform(0, 1), stud=0.010)
    for i in range(12): a = 2 * math.pi * (i + 0.35) / 12; k.at(0.211 * math.cos(a), 0.211 * math.sin(a), 0.150, rx=math.pi); k.hexa(0, 0, 0, "ZINC", 0.0125, 0.011, R.uniform(0, 1)); k.at()
    k.lathe(PROF, "GLAZE", seg, cap=False)
    z = ZT                                                                                             # cemented metal cap with its ring of bolts
    k.lathe([(z - 0.006, 0.090), (z - 0.004, 0.100)], "CEMENT", 48, cap=False)
    k.lathe([(z - 0.004, 0.098), (z - 0.004, 0.112), (z, 0.116), (z + 0.018, 0.116), (z + 0.023, 0.112), (z + 0.025, 0.088), (z + 0.031, 0.080), (z + 0.066, 0.077), (z + 0.078, 0.070), (z + 0.086, 0.055), (z + 0.089, 0.034), (z + 0.100, 0.031), (z + 0.102, 0.027)], "CAST", 72)
    for i in range(8): a = 2 * math.pi * (i + 0.2) / 8; k.hexa(0.099 * math.cos(a), 0.099 * math.sin(a), z + 0.024, "ZINC", 0.0095, 0.009, R.uniform(0, 1))
    zc = z + 0.102; n0 = len(k.v); k.lathe([(zc - 0.002, 0.018), (zc + 0.040, 0.018)], gold, 32)                       # the terminal stud
    for i in range(9): k.lathe([(zc + 0.002 + i * 0.0034, 0.0180), (zc + 0.0037 + i * 0.0034, 0.0196), (zc + 0.0054 + i * 0.0034, 0.0180)], gold, 32, cap=False)
    k.at(0, 0, zc, 0.4); k.lathe([(0.0, 0.031), (0.013, 0.031), (0.015, 0.028)], gold, 6, smooth=False); k.at()
    # the clamp: a split collar on the stud, an arm, and a bolted keeper over the conductor
    o = Vector((0, 0, zc + 0.018)); hd = Vector((UPDIR.x, UPDIR.y, 0)).normalized(); rz = math.atan2(hd.y, hd.x); k.at(o.x, o.y, o.z, rz)
    k.lathe([(0.0, 0.0310), (0.003, 0.034), (0.060, 0.034), (0.064, 0.031), (0.067, 0.022)], gold, 40)
    for sd in (-1, 1): k.box(-0.062, -0.020, sd * 0.0085 - 0.0065, sd * 0.0085 + 0.0065, 0.004, 0.060, gold, 0.003)
    for zz in (0.018, 0.046):
        T = k.T; k.T = T @ Matrix.Translation((-0.047, -0.015, zz)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.hexa(0, 0, 0, "ZINC", 0.0088, 0.008, 0.3, stud=0.007); k.T = T @ Matrix.Translation((-0.047, 0.015, zz)) @ Matrix.Rotation(-math.pi / 2, 4, 'X'); k.hexa(0, 0, 0, "ZINC", 0.0088, 0.008, 0.1, stud=0.012); k.T = T
    c0 = o + Vector((0, 0, 0.074)) + hd * 0.020; k.T = Matrix.Translation(c0) @ Matrix((( UPDIR.x, -hd.y, 0), (UPDIR.y, hd.x, 0), (UPDIR.z, 0, 0))).to_4x4()
    n = Vector((UPDIR.x, UPDIR.y, UPDIR.z)); side = Vector((-hd.y, hd.x, 0)); up = n.cross(side); M = Matrix((n, side, up)).transposed().to_4x4(); k.T = Matrix.Translation(c0) @ M
    k.box(-0.030, 0.105, -0.033, 0.033, -0.019, -0.002, gold, 0.004); k.box(-0.028, -0.002, -0.017, 0.017, -0.040, -0.015, gold, 0.004)
    for q in range(2):
        xa = -0.022 + q * 0.066; k.box(xa, xa + 0.050, -0.033, 0.033, 0.003, 0.012, gold, 0.003); T = k.T; k.T = T @ Matrix.Translation((xa, 0, 0.004)) @ Matrix.Rotation(math.pi / 2, 4, 'Y')
        k.lathe([(0, 0.0165), (0.002, 0.0195), (0.048, 0.0195), (0.050, 0.0165)], gold, 32, cap=False); k.T = T
        for sd in (-1, 1): k.hexa(xa + 0.025, sd * 0.0245, 0.012, "ZINC", 0.0085, 0.008, R.uniform(0, 1), stud=0.009)
    k.at(); far = c0 + UPDIR * 0.10
    pts = [c0 - UPDIR * 0.045 + up * 0.004, c0 + UPDIR * 0.11 + up * 0.004, c0 + UPDIR * 0.45 + Vector((0, 0, 0.03)), c0 + UPDIR * 1.0 + Vector((0, 0.05, 0.16)), c0 + UPDIR * 2.0 + Vector((0, 0.15, 0.75)), c0 + UPDIR * 3.2 + Vector((0, 0.3, 1.9))]
    k.tube(pts, 0.0145, "CABLE", 72 if hero else 24, step=0.006 if hero else 0.03, strands=12 if hero else 0, lay=0.21)
    k.v[n0:] = [(v[0] * GROW, v[1] * GROW, zc - 0.002 + (v[2] - zc + 0.002) * GROW) for v in k.v[n0:]]
    if hero:                                                                                          # rain still hanging from the rims
        for i in range(SHEDS):
            r = (0.137 if i % 2 == 0 else 0.119) - 0.0035; zz = Z0 + i * PITCH - 0.0018; a = R.uniform(0, 1)
            while a < 2 * math.pi:
                q = R.choice((0.0016, 0.002, 0.0026, 0.0032)); k.at(r * math.cos(a), r * math.sin(a), zz); k.lathe([(-q * 1.9, q * 0.12), (-q * 1.75, q * 0.55), (-q * 1.2, q * 0.95), (-q * 0.7, q), (0.0005, q * 0.75)], "WATER", 10); a += R.uniform(0.07, 0.62)
        for i in range(SHEDS):                                                                        # and beads standing on the upper faces
            r0 = 0.137 if i % 2 == 0 else 0.119; h = 0.0245 + (0.003 if i % 2 == 0 else 0)
            for _ in range(46):
                t = R.uniform(0.02, 0.75) ** 1.3; a = R.uniform(0, 2 * math.pi); q = R.choice((0.0010, 0.0013, 0.0013, 0.0018, 0.0026)); r = r0 - 0.0045 + (CORE + 0.011 - r0 + 0.0045) * t; zz = Z0 + i * PITCH + 0.0078 + (h - 0.0078) * t ** 1.25
                k.along((r * math.cos(a), r * math.sin(a), zz), (0.42 * math.cos(a), 0.42 * math.sin(a), 1)); k.lathe([(-0.0004, q), (q * 0.25, q * 0.93), (q * 0.5, q * 0.68), (q * 0.64, q * 0.25)], "WATER", 12)
        k.at()
    return k.obj(name, (x, 0, 0))
bushing("bushing_a", 0.0, hero=True); bushing("bushing_b", 1.6); bushing("bushing_c", 3.2)

# ── the tank, its lid, pipework and conservator ──────────────────────────────
X0, X1, Y0, Y1 = -0.62, 6.2, -0.48, 1.40
k = Kit(); k.box(X0, X1, Y0, Y1, GROUND + 0.35, -0.05, "PAINT", 0.02); k.box(X0 - 0.07, X1 + 0.07, Y0 - 0.07, Y1 + 0.07, -0.060, -0.034, "PAINT", 0.004); k.box(X0 - 0.066, X1 + 0.066, Y0 - 0.066, Y1 + 0.066, -0.034, -0.026, "GASKET", 0.001); k.box(X0 - 0.07, X1 + 0.07, Y0 - 0.07, Y1 + 0.07, -0.026, 0.0, "PAINT", 0.004)
def rim(px, py):
    k.at(px, py, 0); k.hexa(0, 0, 0, "ZINC", 0.0135, 0.012, R.uniform(0, 1), stud=0.014); k.at(px, py, -0.060, rx=math.pi); k.hexa(0, 0, 0, "ZINC", 0.0135, 0.012, R.uniform(0, 1)); k.at()
for i in range(60): rim(X0 + 0.02 + i * 0.112, Y0 - 0.036); rim(X0 + 0.02 + i * 0.112, Y1 + 0.036)
for i in range(1, 17): rim(X0 - 0.036, Y0 - 0.02 + i * 0.112)
for x in (0.25, 1.15, 4.6): k.box(x - 0.045, x + 0.045, Y0 - 0.075, Y0, GROUND + 0.4, -0.075, "PAINT", 0.006)     # stiffeners
for y in (0.1, 0.75, 1.4): k.box(X0 - 0.075, X0, y - 0.045, y + 0.045, GROUND + 0.4, -0.075, "PAINT", 0.006)
for x, y in ((-0.38, 1.2), (3.6, 0.1)):                                                                # lifting lugs
    k.at(x, y, 0); k.box(-0.012, 0.012, -0.06, 0.06, 0, 0.13, "PAINT", 0.004)
k.at()
for i in range(3):                                                                                     # the low-voltage bushings, short and stout, behind
    k.at(2.7 + i * 0.62, 0.86, 0); k.disc(0.13, 0, 0.03, "PAINT", 40); k.lathe([(0.03, 0.06)] + [q for j in range(5) for q in ((0.05 + j * 0.05, 0.062), (0.055 + j * 0.05, 0.105), (0.066 + j * 0.05, 0.105), (0.080 + j * 0.05, 0.064))] + [(0.31, 0.06)], "GLAZE", 40); k.lathe([(0.31, 0.055), (0.36, 0.05), (0.365, 0.02), (0.45, 0.02)], "CAST", 32)
CX, CZ, CR = 5.6, 1.42, 0.37; k.T = Matrix.Translation((CX, -1.15, CZ)) @ Matrix.Rotation(-math.pi / 2, 4, 'X')     # conservator: a drum across the far end, oil in its lower half
L_ = 1.95; k.lathe([(-0.055, 0.02), (-0.050, 0.16), (-0.036, 0.30), (-0.012, CR - 0.02), (0.012, CR), (L_, CR), (L_ + 0.05, 0.2)], "DRUM", 72)
for z in (0.10, L_ / 2, L_ - 0.1): k.lathe([(z, CR), (z + 0.004, CR + 0.022), (z + 0.026, CR + 0.022), (z + 0.03, CR)], "DRUM", 72, cap=False)
k.T = Matrix.Translation((CX, -1.206, CZ + 0.08)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.lathe([(0, 0.13), (0.045, 0.13), (0.055, 0.118), (0.055, 0.105), (0.044, 0.104)], "CAST", 48, cap=False); k.lathe([(0.0, 0.106), (0.042, 0.106)], "DIAL", 48)
for i in range(20): a = 2 * math.pi * i / 20; k.hexa(0.34 * math.cos(a), 0.34 * math.sin(a) - 0.08, -0.035, "ZINC", 0.012, 0.01)
k.box(-0.005, 0.005, -0.02, 0.085, 0.044, 0.047, "DARK", 0.0005); k.at()
for y in (-0.35, 0.55):
    for sd in (-1, 1): k.bar((CX + sd * 0.33, y, 0), (CX + sd * 0.27, y, CZ - 0.30), 0.075, "PAINT")
    k.bar((CX - 0.33, y, 0.35), (CX + 0.30, y, 0.80), 0.05, "PAINT")
k.tube([(3.15, 0.55, 0.0), (3.15, 0.55, 0.30), (3.22, 0.55, 0.42), (3.55, 0.55, 0.50), (3.95, 0.55, 0.60), (5.40, 0.55, 0.90), (5.5, 0.55, 1.10)], 0.045, "PAINT", 28)      # pipe to the conservator with its gas relay
k.along((3.42, 0.55, 0.468), (0.97, 0, 0.24)); k.disc(0.085, 0, 0.018, "CAST", 32); k.box(-0.075, 0.075, -0.075, 0.075, 0.02, 0.20, "CAST", 0.01); k.disc(0.085, 0.202, 0.22, "CAST", 32); k.at()
k.obj("tank")

# ── the radiators: banks of pressed steel panels between two header pipes ────
RX, RY0, RY1, RT, RH, RWD = [3.50, 4.15, 4.80, 5.45], 1.72, 2.38, 0.60, 2.3, 0.50; k = Kit()
def panel(k, y, x0):
    n = 5; w = RWD / n; prof = []                                                                      # a thin envelope with five pressed oil channels
    for i in range(n):
        for t, h in ((0.02, 0.0035), (0.16, 0.0105), (0.84, 0.0105), (0.98, 0.0035)): prof.append((x0 + w * (i + t), h))
    zs = [(RT, 0.004), (RT - 0.004, 0.55), (RT - 0.03, 0.75), (RT - 0.07, 1.0), (RT - RH, 1.0)]; m = len(prof); vs = []
    for z, f in zs:
        for x, h in prof: vs.append((x, y - 0.0035 - (h - 0.0035) * f, z))
        for x, h in prof[::-1]: vs.append((x, y + 0.0035 + (h - 0.0035) * f, z))
    q = 2 * m; k.add(vs, [(a * q + i, a * q + (i + 1) % q, (a + 1) * q + (i + 1) % q, (a + 1) * q + i) for a in range(len(zs) - 1) for i in range(q)] + [tuple(range(q))], "RAD")
for x in RX:
    n = 15
    for i in range(n): panel(k, RY0 + (RY1 - RY0) * i / (n - 1), x)
    k.T = Matrix.Translation((x + RWD / 2, Y1 - 0.02, RT - 0.13)) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.lathe([(-0.16, 0.05), (abs(RY1 - Y1) + 0.05, 0.05), (abs(RY1 - Y1) + 0.065, 0.035)], "RAD", 32); k.tube([(0, 0.0, -0.10), (0, 0.0, -0.16), (0, -0.03, -0.20), (0, -0.50, -0.215)], 0.05, "RAD", 24); k.disc(0.095, 0.03, 0.05, "RAD", 32); k.disc(0.095, 0.055, 0.075, "RAD", 32); k.at()
    k.box(x + 0.02, x + 0.045, RY0 - 0.02, RY1 + 0.02, RT - 0.36, RT - 0.33, "ZINC", 0.002); k.box(x + RWD - 0.045, x + RWD - 0.02, RY0 - 0.02, RY1 + 0.02, RT - 0.36, RT - 0.33, "ZINC", 0.002)
k.obj("radiators")
FC, FR = Vector((RX[0] - 0.17, (RY0 + RY1) / 2, RT - 0.34)), 0.25; k = Kit(); k.T = Matrix.Translation(FC) @ Matrix.Rotation(-math.pi / 2, 4, 'Y')          # local z points to -x, toward the lens
k.lathe([(-0.10, FR + 0.02), (-0.095, FR + 0.004), (0.05, FR + 0.004), (0.065, FR + 0.022), (0.060, FR + 0.026), (0.045, FR + 0.010), (-0.09, FR + 0.010)], "PAINT", 72, cap=False)
for r in [0.05 + 0.026 * i for i in range(9)]: k.tube([(r * math.cos(2 * math.pi * i / 48), r * math.sin(2 * math.pi * i / 48), 0.062) for i in range(49)], 0.0018, "ZINC", 6, cr=False)
for i in range(8): a = math.pi * i / 4 + 0.2; k.tube([(0.045 * math.cos(a), 0.045 * math.sin(a), 0.058), ((FR + 0.015) * math.cos(a), (FR + 0.015) * math.sin(a), 0.058)], 0.003, "ZINC", 8, cr=False)
k.lathe([(0.052, 0.05), (0.066, 0.05), (0.070, 0.04)], "PAINT", 32); k.obj("fan_guard")
k = Kit(); k.lathe([(-0.05, 0.05), (0.02, 0.05), (0.035, 0.03)], "DARK", 32)
for b_ in range(BLADES):
    vs = []; n, m = 9, 7
    for sd in (0, 1):
        for i in range(n):
            u = i / (n - 1); r = 0.045 + (FR - 0.012 - 0.045) * u
            for j in range(m): w = j / (m - 1) - 0.5; a = 2 * math.pi * b_ / BLADES + 0.25 * u + (0.62 + 0.1 * u) * w; vs.append((r * math.cos(a), r * math.sin(a), (0.075 - 0.02 * u) * w * 1.1 + 0.012 * (1 - 4 * w * w) + sd * 0.003))
    fs = [(sd * n * m + i * m + j, sd * n * m + i * m + j + 1, sd * n * m + (i + 1) * m + j + 1, sd * n * m + (i + 1) * m + j) for sd in (0, 1) for i in range(n - 1) for j in range(m - 1)]; k.add(vs, fs, "CAST", smooth=True)
fan = k.obj("fan", FC - Vector((0.022, 0, 0)))

# ── the yard beyond, on the transformer's own grid ───────────────────────────
k = Kit()
def lattice(p, q, w0, w1, bays, leg=0.09, web=0.05, mat="YSTEEL"):
    """A square lattice mast or beam from p to q, w0 wide at p and w1 at q."""
    p, q = Vector(p), Vector(q); d = (q - p).normalized(); a = (Vector((1, 0, 0)) if abs(d.x) < 0.7 else Vector((0, 1, 0))); a = (a - d * a.dot(d)).normalized(); b = d.cross(a)
    def c(i, t): w = (w0 + (w1 - w0) * t) / 2; s = ((-1, -1), (1, -1), (1, 1), (-1, 1))[i % 4]; return p + (q - p) * t + a * (s[0] * w) + b * (s[1] * w)
    for i in range(4): k.bar(c(i, 0), c(i, 1), leg, mat)
    for j in range(bays):
        for i in range(4): k.bar(c(i + j % 2, j / bays), c(i + (j + 1) % 2, (j + 1) / bays), web, mat); k.bar(c(i, (j + 1) / bays), c(i + 1, (j + 1) / bays), web * 0.8, mat)
def string(p, d, n=9, r=0.14):
    """A string of cap-and-pin discs from p along d; returns its far end."""
    d = Vector(d).normalized(); k.along(p, d); k.lathe([(0, 0.03), (0.12, 0.03)], "YSTEEL", 8)
    for i in range(n): z = 0.12 + i * 0.15; k.lathe([(z, 0.045), (z + 0.05, 0.05), (z + 0.07, r), (z + 0.09, r), (z + 0.10, 0.03), (z + 0.15, 0.03)], "YPORC", 16)
    k.at(); return Vector(p) + d * (0.12 + n * 0.15)
def post(x, y, z0, n=9, r=0.15, s=0.10):
    k.at(x, y, z0); k.lathe([(0, 0.10)] + [q for i in range(n) for q in ((0.05 + i * s, 0.08), (0.06 + i * s, r), (0.085 + i * s, r), (0.10 + i * s, 0.08))] + [(0.1 + n * s, 0.10), (0.18 + n * s, 0.10)], "YPORC", 16); k.at(); return z0 + 0.18 + n * s
def wire(a, b, sag, r=0.022): a, b = Vector(a), Vector(b); k.tube([a + (b - a) * (i / 14) - Vector((0, 0, 4 * sag * (i / 14) * (1 - i / 14))) for i in range(15)], r, "YWIRE", 6, cr=False)
GX = [32.0, 54.0, 84.0]; GZ = [3.5, 4.2, 5.0]
for g, (gx, gz) in enumerate(zip(GX, GZ)):
    for cy in range(-8 - 12 * g, 80, 14): lattice((gx, cy, GROUND), (gx, cy, gz + 0.6), 1.1, 0.75, 9); lattice((gx, cy, gz + 0.6), (gx, cy, gz + 3.0), 0.75, 0.08, 3, 0.07, 0.04)
    lattice((gx, -22, gz), (gx, 76, gz), 0.8, 0.8, 84, 0.08, 0.045)
for g in range(3):
    for cy in range(-8 - 12 * g, 66, 14):
        for j in (3.2, 7.0, 10.8):
            y = cy + j + 1.4; a = string((GX[g] + 0.4, y, GZ[g]), (1, 0, -0.13)); b_ = (string((GX[g + 1] - 0.4, y, GZ[g + 1]), (-1, 0, -0.13)) if g < 2 else Vector((160, y, 16))); wire(a, b_, 0.6 if g < 2 else 2.5)
            c = string((GX[g] - 0.55, y, GZ[g] - 0.35), (0, 0, -1), 10); wire(c, (GX[g] - 4.6, y, -0.2 if g == 0 else 0.4), 0.25)
for gx in (26.0, 47.0, 66.0):                                                                          # disconnectors: pairs of post insulators on steel stands
    for cy in range(-22, 66, 14):
        for j in (3.2, 7.0, 10.8):
            y = cy + j
            for dx in (-0.9, 0.9): lattice((gx + dx, y, GROUND), (gx + dx, y, -1.5), 0.35, 0.35, 4, 0.05, 0.03); zt = post(gx + dx, y, -1.5)
            k.bar((gx - 1.1, y, zt), (gx + 1.1, y, zt), 0.08, "YSTEEL"); k.bar((gx - 1.1, y, -1.55), (gx + 1.1, y, -1.55), 0.12, "YSTEEL")
for (x, y, h) in ((190, 82, 23), (290, 90, 26)): lattice((x, y, GROUND), (x, y, h * 0.62), 6, 1.6, 7, 0.28, 0.16); lattice((x, y, h * 0.62), (x, y, h), 1.6, 0.3, 6, 0.2, 0.12); [lattice((x, y - w, z), (x, y + w, z), 0.7, 0.7, 14, 0.14, 0.09) for w, z in ((6, h * 0.62), (4.6, h * 0.78), (3.4, h * 0.92))]
for x, y, z in ((60, 33, 1.5), (95, 36, 0.9)): k.at(x, y, z); k.lathe([(-0.16, 0.05), (-0.1, 0.13), (0, 0.17), (0.1, 0.13), (0.16, 0.05)], "LAMP", 16); k.at(); k.bar((x, y, GROUND), (x, y, z - 0.2), 0.12, "YSTEEL")
k.box(-60, 600, -300, 600, GROUND - 0.2, GROUND, "YGROUND", 0.01)
q = 0
for i in range(150):                                                                                   # a dark tree line far off
    a = math.radians(-20 + i * 0.75); d = 330 + 40 * R.random(); r = R.uniform(5, 9); k.at(d * math.cos(a), d * math.sin(a), GROUND); k.lathe([(0, r), (r * 0.5, r * 1.05), (r * 0.9, r * 0.75), (r * 1.15, r * 0.3)], "YDARK", 9)
k.at(); k.obj("yard")

# ── light: a warm work lamp raking from the left, the evening sky for the rest ─
AZ = math.radians(22); VIEW, RIGHT = Vector((math.cos(AZ), math.sin(AZ), 0)), Vector((math.sin(AZ), -math.cos(AZ), 0))
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def rel(right, back, z): return RIGHT * right - VIEW * back + Vector((0, 0, z))
area("yard_lamp", (1.0, 0.76, 0.48), 150, 0.28, rel(-1.95, 0.35, 1.25), (0, 0, 0.75), sy=0.4)
area("tank_lamp", (1.0, 0.78, 0.52), 78, 0.35, rel(-1.7, -1.3, 1.5), rel(0.35, -3.6, 0.1), sy=0.35)      # a second work light, over the lid behind
area("glint", (1.0, 0.80, 0.55), 9, 0.7, rel(-0.9, 2.6, 1.7), (0, 0, 0.9), sy=0.4)      # a soft warm card for the brass to mirror
area("fan_fill", (0.72, 0.86, 1.0), 1.2, 0.4, rel(-1.3, 0.2, 0.7), FC, spread=22)      # just enough to see the blades turn
area("sky_edge", (0.55, 0.78, 1.0), 130, 1.3, rel(2.4, -2.3, 1.9), (0, 0, 0.8), sy=1.3)      # the brighter part of the sky, behind on the right
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; s = sep(N, L, D); el = s[2]
rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, el, -0.05, 1.0, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#4a4a44"), (0.066, "#96866d"), (0.090, "#7f8984"), (0.135, "#56717d"), (0.30, "#415c6a"), (1.0, "#3a5566")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
cl = noise(N, L, scaled(N, L, D, (1.0, 1.0, 4.0)), 7.0, 5.0, 0.55); L.new(mix(N, L, rng(N, L, cl, 0.40, 0.60, 0.0, 0.9), rp.outputs[0], lin("#26333b")), N["Background"].inputs[0]); N["Background"].inputs[1].default_value = 0.85

# ── camera: a closed ellipse; fan: whole turns; both keyed on every frame ────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.1; cam.clip_end = 2000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 85; cam.dof.aperture_fstop = 2.4
DIST, CAMZ = 3.70, 0.83
AIM, FOCUS = RIGHT * 0.20 + Vector((0, 0, 0.775)), Vector((0, 0, 0.81)) - VIEW * 0.06
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    loc = AIM - VIEW * (DIST - 0.12 * push) + RIGHT * (0.13 * math.sin(ph)) + Vector((0, 0, CAMZ - AIM.z + 0.04 * push)); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1)))
def fan_at(f): return 0.4 + 2 * math.pi * FAN_TURNS * (f - 1) / NF
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, %.2e rad; fan %.6f turns; %.2f deg a frame, blade pitch %.2f deg" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(a[1], b[1])), (fan_at(NF + 1) - fan_at(1)) / 2 / math.pi, 360 * FAN_TURNS / NF, 360 / BLADES)); raise SystemExit(0)
prev = None; BASE = Matrix.Rotation(-math.pi / 2, 3, 'Y'); fan.rotation_mode = 'QUATERNION'; pq = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    fq = (BASE @ Matrix.Rotation(fan_at(f), 3, 'Z')).to_quaternion()
    if pq: fq.make_compatible(pq)
    pq = fq.copy(); fan.rotation_quaternion = fq
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f); fan.keyframe_insert("rotation_quaternion", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 0; cy.transparent_max_bounces = 2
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
