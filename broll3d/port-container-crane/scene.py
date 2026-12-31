"""port-container-crane, Blender Cycles: a 12 m cargo container hangs from a ship-to-shore spreader and comes down on a deck stack
of a container ship at first light; across the water a second ship lies under its cranes.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything that moves is a pure function of the frame number. The crane is
worked from a cab out of sight: the box lowers, slows to a creep, its far end touches first, then the near end; the ropes ease;
then the operator picks it up again. The sway has the natural period of the rope (ROPE metres = 10 s) and is steadied before it lands.
Gold appears once: the worn yellow paint of the spreader.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check the moving values at frames 1 and 301 and stop.

Units are metres, at real size. World z = 0 is the top of the first tier of the stack; the ship's long axis is y. The hero box's
near left corner is (0, 0). An invented port: no texture files, logos, labels, digits or letters.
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
L_, W_, H_ = 12.192, 2.438, 2.591                    # ISO 40 ft box
YAW, DIST, CZ = math.radians(22.0), 31.5, 1.02        # the lens looks 22 degrees off the ship's axis, from 31 m, a metre above the first tier
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
HAZE = [v * 0.60 for v in lin("#a39480")[:3]] + [1]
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
    def obj(s, name, loc=(0, 0, 0), sharp=0):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); used = sorted(set(s.m))
        for u in used: me.materials.append(MATS[u])
        me.polygons.foreach_set("material_index", [used.index(q) for q in s.m]); me.polygons.foreach_set("use_smooth", s.sm)
        me.update(); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        if sharp: me.set_sharp_from_angle(angle=math.radians(sharp))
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
# ── weathered paint on a box or a machine, in the object's own coordinates ───
def box_paint(name, col, seed, rust=1.0, wear=1.0, hazed=0):
    """Container enamel after some years at sea: faded in broad patches, runs under the rails and castings, dirt in the folds of the
    sheet, rust along the lower rail, at the castings and where a scrape went through, a few repainted repairs, wet roof."""
    m, N, L, b = new_mat(name); P0 = ocoord(N); of = N.new("ShaderNodeMapping"); of.inputs["Location"].default_value = (seed * 3.1, seed * 7.7, 0); L.new(P0, of.inputs[0]); P = of.outputs[0]
    s = sep(N, L, P0); x, y, z = s[0], s[1], s[2]; up = sep(N, L, geo(N).outputs["Normal"])[2]; base = lin(col)
    big = noise(N, L, P, 0.55, 2.0, 0.6); mid = noise(N, L, P, 3.2, 4.0, 0.66); fine = noise(N, L, P, 26.0, 2.0, 0.65)
    st = noise(N, L, scaled(N, L, P, (1, 1, 0.035)), 9.0, 3.0, 0.62); st2 = noise(N, L, scaled(N, L, P, (1, 1, 0.05)), 26.0, 2.0, 0.6)
    c = mix(N, L, rng(N, L, big, 0.36, 0.64, 0.0, 1.0), [v * 0.74 for v in base[:3]] + [1], [min(1, v * 1.10 + 0.012) for v in base[:3]] + [1])
    c = mix(N, L, rng(N, L, mid, 0.45, 0.68, 0.0, 0.30), c, [v * 0.6 + 0.045 for v in base[:3]] + [1])                                   # chalking
    for y0, y1, z0, z1, f_ in ((2.42, 3.51, 0.30, 1.32, 0.22), (7.12, 8.38, 0.9, 2.2, 0.18), (9.6, 10.5, 0.25, 0.95, 0.22)):                # repairs: a new piece let in, its paint a shade off
        q = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', mth(N, L, 'GREATER_THAN', y, y0), mth(N, L, 'LESS_THAN', y, y1)), mth(N, L, 'MULTIPLY', mth(N, L, 'GREATER_THAN', z, z0), mth(N, L, 'LESS_THAN', z, z1)))
        c = mix(N, L, mth(N, L, 'MULTIPLY', q, f_ * 2), c, [v * 0.62 for v in base[:3]] + [1])
    fold = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, x, 0.022, 0.050, 0.0, 0.5), mth(N, L, 'LESS_THAN', x, 0.052)), mth(N, L, 'MULTIPLY', mth(N, L, 'GREATER_THAN', y, 0.12), rng(N, L, mid, 0.3, 0.6, 0.5, 1.0)))
    c = mix(N, L, fold, c, lin("#1d1a17"))
    run = mth(N, L, 'MULTIPLY', rng(N, L, st, 0.47, 0.66, 0.0, 0.75 * wear), rng(N, L, z, 0.2, 2.5, 0.35, 1.0)); c = mix(N, L, run, c, lin("#26211d"))
    pale = mth(N, L, 'MULTIPLY', rng(N, L, st2, 0.60, 0.72, 0.0, 0.26 * wear), rng(N, L, big, 0.62, 0.42, 0.0, 1.0)); c = mix(N, L, pale, c, lin("#8d857a"))
    splash = mth(N, L, 'MULTIPLY', rng(N, L, z, 0.0, 0.62, 0.62, 0.0), rng(N, L, mid, 0.35, 0.62, 0.4, 1.0)); c = mix(N, L, splash, c, lin("#2c2722"))
    sc_ = noise(N, L, scaled(N, L, P, (0.10, 0.10, 1.9)), 11.0, 3.0, 0.62); band = noise(N, L, P, 0.9, 1.0, 0.5)                             # long level scrapes from other boxes
    scr = mth(N, L, 'MULTIPLY', rng(N, L, sc_, 0.625, 0.650, 0.0, 0.62), rng(N, L, band, 0.48, 0.56, 0.0, 1.0)); scr = mth(N, L, 'MULTIPLY', scr, mth(N, L, 'MAXIMUM', mth(N, L, 'LESS_THAN', x, 0.032), mth(N, L, 'LESS_THAN', y, 0.075))); c = mix(N, L, scr, c, lin("#77706a"))
    low = mth(N, L, 'MULTIPLY', rng(N, L, z, 0.02, 0.34, 0.22, 0.0), 1.0); high = rng(N, L, z, 2.40, 2.56, 0.0, 0.10)
    rm = mth(N, L, 'ADD', mid, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', fine, 0.16), mth(N, L, 'ADD', low, high)))
    ru = mth(N, L, 'MULTIPLY', rng(N, L, rm, 0.745, 0.80, 0.0, 0.92), rust); c = mix(N, L, ru, c, mix(N, L, rng(N, L, fine, 0.35, 0.65, 0.0, 1.0), lin("#3a2116"), lin("#6a3d22")))
    n2 = noise(N, L, P, 13.0, 4.0, 0.74); zone = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', big, 0.20), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', low, 0.45), mth(N, L, 'MULTIPLY', high, 0.5)))                 # chips: a pale ring of primer, brown steel inside
    ck = mth(N, L, 'ADD', n2, zone); c = mix(N, L, rng(N, L, ck, 0.700, 0.713, 0.0, 0.50), c, [v * 0.5 + 0.10 for v in base[:3]] + [1]); c = mix(N, L, rng(N, L, ck, 0.718, 0.732, 0.0, 0.95), c, lin("#38221a"))
    drip = noise(N, L, scaled(N, L, P, (1, 1, 0.09)), 13.0, 3.0, 0.70); c = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, drip, 0.54, 0.68, 0.0, 0.70 * rust), rng(N, L, mid, 0.42, 0.60, 0.0, 1.0)), c, lin("#47291b"))
    rrun = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, st2, 0.55, 0.66, 0.0, 0.7), rng(N, L, st, 0.50, 0.60, 0.0, 1.0)), rng(N, L, z, 1.2, 2.5, 0.0, 0.8 * rust)); c = mix(N, L, rrun, c, lin("#4d2c1a"))
    roof = rng(N, L, up, 0.6, 0.95, 0.0, 1.0); c = mix(N, L, mth(N, L, 'MULTIPLY', roof, 0.55), c, lin("#24211e"))
    L.new(c, b.inputs["Base Color"]); r = rng(N, L, big, 0.3, 0.7, 0.54, 0.70); r = mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', mth(N, L, 'MAXIMUM', ru, scr), 0.22)); r = mth(N, L, 'SUBTRACT', r, mth(N, L, 'MULTIPLY', roof, rng(N, L, mid, 0.40, 0.58, 0.40, 0.12))); L.new(mth(N, L, 'ADD', 0.03, mth(N, L, 'MULTIPLY', roof, 0.4)), b.inputs["Specular IOR Level"]); L.new(r, b.inputs["Roughness"])
    bump(N, L, b, mth(N, L, 'ADD', mid, mth(N, L, 'MULTIPLY', fine, 0.25)), 0.004, 0.5)
    return haze(m, hazed) if hazed else m
def machine_paint(name, col, wear="#3b322a", rough=0.5, chipk=1.0, sheen=0.0):
    """One even coat on a lifting machine, worn to dark primer and steel where it rubs, oil runs below the joints."""
    m, N, L, b = new_mat(name); b.inputs["Specular IOR Level"].default_value = 0.012; P = ocoord(N); base = lin(col)
    big = noise(N, L, P, 1.3, 3.0, 0.55); mid = noise(N, L, P, 9.0, 5.0, 0.70); fine = noise(N, L, P, 60.0, 3.0, 0.6); st = noise(N, L, scaled(N, L, P, (1, 1, 0.06)), 20.0, 4.0, 0.62)
    c = mix(N, L, rng(N, L, big, 0.35, 0.65, 0.0, 0.5), base, [v * 0.80 for v in base[:3]] + [1]); c = mix(N, L, rng(N, L, st, 0.53, 0.72, 0.0, 0.42), c, lin("#2e251b"))
    w = mth(N, L, 'ADD', mid, mth(N, L, 'MULTIPLY', fine, 0.14)); chip = rng(N, L, w, 0.725, 0.745, 0.0, 0.9 * chipk); c = mix(N, L, chip, c, lin(wear))
    L.new(c, b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', rng(N, L, big, 0.3, 0.7, rough - 0.06, rough + 0.08), mth(N, L, 'MULTIPLY', chip, 0.15)), b.inputs["Roughness"]); bump(N, L, b, mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', fine, 0.3), chip), 0.0012, 0.6); return m
def galv(name, col="#8f9698", rough=0.46, rust=0.5):
    m, N, L, b = new_mat(name); P = ocoord(N); b.inputs["Metallic"].default_value = 0.7; mid = noise(N, L, P, 14.0, 4.0, 0.65); st = noise(N, L, scaled(N, L, P, (1, 1, 0.05)), 24.0, 4.0, 0.62)
    c = mix(N, L, rng(N, L, mid, 0.35, 0.65, 0.0, 0.6), lin(col), [v * 0.55 for v in lin(col)[:3]] + [1]); c = mix(N, L, rng(N, L, st, 0.48, 0.70, 0.0, 0.5), c, lin("#26221e")); c = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, mid, 0.60, 0.70, 0.0, 1.0), rust), c, lin("#5a3420"))
    L.new(c, b.inputs["Base Color"]); L.new(rng(N, L, mid, 0.3, 0.7, rough - 0.05, rough + 0.16), b.inputs["Roughness"]); return m
def casting_mat():
    m, N, L, b = new_mat("casting"); P = geo(N).outputs["Position"]; P = ocoord(N); mid = noise(N, L, P, 11.0, 5.0, 0.68); fine = noise(N, L, P, 70.0, 3.0, 0.6)
    c = mix(N, L, rng(N, L, mid, 0.40, 0.60, 0.0, 1.0), lin("#4a2c22"), lin("#2f2a27")); c = mix(N, L, rng(N, L, mid, 0.58, 0.66, 0.0, 0.8), c, lin("#6e5a4c"))
    b.inputs["Metallic"].default_value = 0.35; L.new(c, b.inputs["Base Color"]); L.new(rng(N, L, mid, 0.3, 0.7, 0.42, 0.62), b.inputs["Roughness"]); bump(N, L, b, mth(N, L, 'ADD', mid, mth(N, L, 'MULTIPLY', fine, 0.3)), 0.004, 0.5); return m
def far_paint(name, col, reach=2600.0, rough=0.7, grid=None):
    """Large far surfaces: broad stains and runs only, then distance haze."""
    m, N, L, b = new_mat(name); P = ocoord(N); big = noise(N, L, P, 0.05, 4.0, 0.6); st = noise(N, L, scaled(N, L, P, (1, 1, 0.08)), 0.5, 3.0, 0.6)
    c = mix(N, L, rng(N, L, big, 0.35, 0.65, 0.0, 0.8), lin(col), [v * 0.55 for v in lin(col)[:3]] + [1]); c = mix(N, L, rng(N, L, st, 0.48, 0.66, 0.0, 0.5), c, [v * 0.4 for v in lin(col)[:3]] + [1])
    L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; return haze(m, reach)
def emis(name, col, s):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin("#0a0a0a"); b.inputs["Emission Color"].default_value = lin(col); b.inputs["Emission Strength"].default_value = s; m.cycles.emission_sampling = 'NONE'; return m
def water_mat():
    """Harbour water under a light wind: two crossing swells and small chop, all moving on closed circles in noise space."""
    m, N, L, b = new_mat("water"); P = geo(N).outputs["Position"]; b.inputs["Base Color"].default_value = lin("#0d1719"); b.inputs["IOR"].default_value = 1.33; b.inputs["Roughness"].default_value = 0.16
    hs = []
    for i, (sx, sy, w) in enumerate(((0.05, 0.14, 1.0), (0.16, 0.42, 0.35))):
        n = N.new("ShaderNodeTexNoise"); n.noise_dimensions = '4D'; n.inputs["Scale"].default_value = 1.0; n.inputs["Detail"].default_value = 3.0; ad = N.new("ShaderNodeVectorMath"); ad.operation = 'ADD'; L.new(scaled(N, L, P, (sx, sy, 0)), ad.inputs[0]); cz = N.new("ShaderNodeCombineXYZ"); L.new(cz.outputs[0], ad.inputs[1]); L.new(ad.outputs[0], n.inputs["Vector"])
        WAVE.append((m.node_tree, cz.inputs[2], n.inputs["W"], 0.5 + 0.35 * i)); hs.append(mth(N, L, 'MULTIPLY', n.outputs["Fac"], w))
    nb = N.new("ShaderNodeBump"); nb.inputs["Strength"].default_value = 0.5; nb.inputs["Distance"].default_value = 0.9; L.new(mth(N, L, 'ADD', *hs), nb.inputs["Height"])
    gl = N.new("ShaderNodeBsdfGlossy"); gl.inputs["Color"].default_value = (.62, .66, .66, 1); gl.inputs["Roughness"].default_value = 0.14; L.new(nb.outputs[0], gl.inputs["Normal"])      # seen this flat, water is nearly all mirror
    haze(m, 5000); mx = [n for n in N if n.type == 'MIX_SHADER'][0]; L.new(gl.outputs[0], mx.inputs[1]); return m
WAVE = []
MATS = dict(RED=box_paint("box_oxide_red", "#6f3427", 1.0), BLUE=box_paint("box_slate_blue", "#435868", 2.0), GREEN=box_paint("box_grey_green", "#5b6d5f", 3.0), GREY=box_paint("box_warm_grey", "#77736a", 4.0),
    GOLD=machine_paint("spreader_yellow", "#b98a2e"), GOLDB=machine_paint("spreader_yellow_beams", "#a87a24"), HEAD=machine_paint("headblock_grey", "#3c4447", "#1b1917"), GALV=galv("galvanised"), BAR=galv("lock_bars", "#7d8283", 0.5, 0.8), STEEL=galv("worn_steel", "#55534f", 0.60, 0.6), CAST=casting_mat(),
    RUB=plain("rubber", "#0e0f0f", 0.85, 0.0, 0.05), UNDER=machine_paint("underside", "#2a2622", "#4a2d1d", 0.7), PLY=plain("plywood", "#3a2f24", 0.85), DARK=plain("dark", "#0c0c0c", 0.8), MARK=plain("mark", "#8f8b82", 0.7), PLATE=plain("plate", "#77756f", 0.5, 0.6),
    ROPE=metal("rope", "#55534f", 0.52, tarnish="#1d1b19", tk=0.8, scale=30.0), DECK=machine_paint("deck_paint", "#40332d", "#241a15", 0.45), WATER=water_mat(), HULL=far_paint("far_hull", "#8aa3b0"), HULL2=far_paint("far_hull_red", "#6b3a2e"), HOUSE=far_paint("far_house", "#cfcdc4"), QUAY=far_paint("far_quay", "#4b4a45"),
    FCR=far_paint("far_crane", "#5d717b"), FCR2=far_paint("far_crane2", "#7d8683"), F1=far_paint("far_red", "#98503c"), F2=far_paint("far_blue", "#54758c"), F3=far_paint("far_green", "#748b7c"), F4=far_paint("far_grey", "#a9a69a"), FDARK=far_paint("far_dark", "#1f2426"), HILL=far_paint("hills", "#2c3436", 2600),
    WIN=emis("far_windows", "#ffc98a", 0.75), FL=emis("far_lamps", "#ffdcae", 9.0), FLW=emis("far_lamps_white", "#eaf0ea", 6.0), REDL=emis("far_red_lamp", "#ff3b1c", 14.0))

# ── the container ────────────────────────────────────────────────────────────
def holed(k, o, u, v, hw, hh, dep, mat):
    """A plate o + s u + t v with a round-ended hole in its middle, the hole's lip going dep inward."""
    o, u, v = Vector(o), Vector(u), Vector(v); a, b = u.length, v.length; ue, ve = u / a, v / b; n = ue.cross(ve); c = o + (u + v) / 2; r = min(hw, hh) / 2; th = sorted([2 * math.pi * i / 28 for i in range(28)] + [math.atan2(sy * b, sx * a) % (2 * math.pi) for sx in (-1, 1) for sy in (-1, 1)])
    out, inn, lip = [], [], []
    for t in th:
        dx, dy = math.cos(t), math.sin(t); q = min(a / 2 / max(1e-9, abs(dx)), b / 2 / max(1e-9, abs(dy))); out.append(c + ue * dx * q + ve * dy * q)
        ex, ey = (hw / 2 - r) * (1 if dx >= 0 else -1), (hh / 2 - r) * (1 if dy >= 0 else -1); p = c + ue * (ex + dx * r) + ve * (ey + dy * r); inn.append(p); lip.append(p - n * dep)
    m = len(th); k.add(out + inn + lip, [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)] + [(m + i, m + (i + 1) % m, 2 * m + (i + 1) % m, 2 * m + i) for i in range(m)], mat)
def casting(k, x, y, z):
    a, b, c = .162, .178, .118
    holed(k, (x, y, z), (a, 0, 0), (0, 0, c), .066, .080, .028, "CAST"); holed(k, (x + a, y + b, z), (-a, 0, 0), (0, 0, c), .066, .080, .028, "CAST")
    holed(k, (x, y + b, z), (0, -b, 0), (0, 0, c), .100, .066, .028, "CAST"); holed(k, (x + a, y, z), (0, b, 0), (0, 0, c), .100, .066, .028, "CAST")
    holed(k, (x, y, z + c), (a, 0, 0), (0, b, 0), .064, .124, .028, "CAST"); holed(k, (x, y + b, z), (a, 0, 0), (0, -b, 0), .064, .124, .028, "CAST")
def dent(dents, y, z): return sum(d * math.exp(-((y - a) / ry) ** 2 - ((z - b) / rz) ** 2) for a, b, ry, rz, d in dents)
def side(k, x0, sgn, mat, dents, rows, seed):
    ys, xs = [], []; y = .10
    while y < L_ - .11:
        for dy, d in ((0, 0), (.036, 0), (.072, 0), (.140, .036), (.175, .036), (.210, .036)):
            if y + dy < L_ - .10: ys.append(y + dy); xs.append(d)
        y += .278
    zs = [.165 + (2.535 - .165) * i / rows for i in range(rows + 1)]; n = len(ys); vs = []
    for z in zs:
        w = math.sin(math.pi * (z - .165) / 2.37)
        for y, d in zip(ys, xs): vs.append((x0 + sgn * (d + dent(dents, y, z) * w + .0035 * w * math.sin(1.7 * y + seed) * math.sin(2.3 * z + 1.3 * seed + .6 * y)), y, z))
    k.add(vs, [(i * n + j, i * n + j + 1, (i + 1) * n + j + 1, (i + 1) * n + j) for i in range(rows) for j in range(n - 1)], mat, True)
def strokes(k, x, y, z, rows, hgt, pitch, seed, mat="MARK", w=.17):
    """Marks nobody can read: upright strokes of one weight, one pitch, one base line, in broken groups; stencilled flat on the paint."""
    rr = random.Random(seed)
    for r, n in enumerate(rows):
        for i in range(n):
            if rr.random() < .22: continue
            h = hgt * rr.choice((1, 1, 1, .62)); xx = x + i * pitch; zz = z - r * hgt * 1.75; k.add([(xx, y, zz), (xx + pitch * w * 2, y, zz), (xx + pitch * w * 2, y, zz + h), (xx, y, zz + h)], [(0, 1, 2, 3)], mat)
def container(name, mat, seed, dents=(), marks=True, rows=16, loc=(0, 0, 0)):
    k = Kit(); X, Y, Z = W_, L_, H_
    for x in (0, X - .162):
        for y in (0, Y - .178):
            for z in (0, Z - .118): casting(k, x, y, z)
        a, b = (x + .004, x + .150) if x == 0 else (x + .012, x + .158)
        k.box(a, b, .006, .066, .118, Z - .118, mat, .006); k.box(a if x == 0 else b - .05, a + .05 if x == 0 else b, .066, .150, .118, Z - .118, mat, .006)       # door-end post, an open section
        k.box(a, b, Y - .12, Y - .006, .118, Z - .118, mat, .01)
    k.box(.162, X - .162, .006, .100, Z - .112, Z - .010, mat, .008); k.box(.162, X - .162, .006, .110, .018, .128, mat, .008)                                        # header and sill
    k.box(.162, X - .162, Y - .1, Y - .008, .02, .15, mat); k.box(.162, X - .162, Y - .1, Y - .008, Z - .1, Z - .01, mat); k.box(.15, X - .15, Y - .06, Y - .03, .15, Z - .1, mat)
    for s_, x in ((1, .006), (-1, X - .006)):
        q = lambda a, b: (x + min(s_ * a, s_ * b), x + max(s_ * a, s_ * b))
        k.box(*q(0, .06), .178, Y - .178, Z - .068, Z - .008, mat, .006); k.box(*q(.0, .045), .178, Y - .178, .018, .176, mat, .006)                                    # top and bottom side rails
        side(k, x, s_, mat, dents if s_ == 1 else (), rows if s_ == 1 else 2, seed)
        for yv in (1.02, Y - 1.3):
            if s_ == 1: k.box(x - .004, x + .02, yv, yv + .30, Z - .30, Z - .20, mat, .004); [k.box(x - .006, x, yv + .03 + .036 * i, yv + .044 + .036 * i, Z - .285, Z - .215, "DARK", .001) for i in range(7)]      # vent
    ys = [.18]; zr = [Z - .012]                                                                                                                                     # roof, pressed across
    while ys[-1] < Y - .4: b = ys[-1]; ys += [b + .09, b + .105, b + .195, b + .21]; zr += [Z - .012, Z - .030, Z - .030, Z - .012]
    k.add([(x, y, z) for x in (.05, X - .05) for y, z in zip(ys, zr)], [(i, i + 1, len(ys) + i + 1, len(ys) + i) for i in range(len(ys) - 1)], mat)
    k.box(.05, X - .05, .1, Y - .1, .145, .165, "PLY"); y = .30
    while y < Y - .2: k.box(.05, X - .05, y, y + .045, .022, .145, "UNDER", .004); y += .305
    k.box(.70, .82, .1, 3.4, .022, .14, "UNDER"); k.box(X - .82, X - .70, .1, 3.4, .022, .14, "UNDER")
    # doors, set back 7 cm between the posts; everything that locks them stays inside the box's outline
    for q, x0, x1 in ((0, .158, 1.213), (1, 1.225, 2.280)):
        z0, z1 = .132, Z - .116; y = .068; k.box(x0, x1, y + .029, y + .040, z0, z1, "RUB", .003); a0, a1, b0, b1 = x0 + .022, x1 - .022, z0 + .022, z1 - .022
        for g in ((a0, a0 + .06, b0, b1), (a1 - .06, a1, b0, b1), (a0, a1, b0, b0 + .07), (a0, a1, b1 - .07, b1)): k.box(g[0], g[1], y - .018, y + .03, g[2], g[3], mat, .005)
        z = b0 + .07; prof = [(z, 0)]; n = 5; st = (b1 - b0 - .14) / n
        for i in range(n): prof += [(z + st * (i + .22), 0), (z + st * (i + .30), .030), (z + st * (i + .72), .030), (z + st * (i + .80), 0)]
        prof.append((b1 - .07, 0)); m_ = len(prof); nx = 7; vs = [(a0 + .055 + (a1 - a0 - .11) * j / (nx - 1), y + .022 - d + .004 * math.sin(3 * j + 5 * zz + seed) * math.sin(math.pi * j / (nx - 1)), zz) for zz, d in prof for j in range(nx)]
        k.add(vs, [(i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j) for i in range(m_ - 1) for j in range(nx - 1)], mat, True)
        hx = x0 - .012 if q == 0 else x1 + .012
        for zz in (.36, .98, 1.62, 2.26):                                                                                                                             # hinges: a blade on the leaf, a lug on the post, the pin between
            s_ = 1 if q == 0 else -1; k.box(min(hx, hx + s_ * .15), max(hx, hx + s_ * .15), y - .030, y - .016, zz - .045, zz + .045, mat, .003); k.box(hx - .022, hx + .022, .010, y - .012, zz - .085, zz - .048, mat, .003); k.box(hx - .022, hx + .022, .010, y - .012, zz + .048, zz + .085, mat, .003)
            k.at(hx, .036, zz - .10); k.lathe([(0, .013), (.20, .013)], "BAR", 12); k.at()
        for bi, bx in enumerate((x0 + .235, x0 + .80) if q == 0 else (x1 - .80, x1 - .235)):
            k.at(bx, .030, .062); k.lathe([(0, .017), (Z - .124, .017)], "BAR", 16); k.at()
            for zz, sg in ((.085, 1), (Z - .085, -1)):                                                                                                                # cam and keeper at the sill and the header
                k.box(bx - .055, bx + .030, .008, .050, zz - .018, zz + .018, "BAR", .006); k.box(bx - .085, bx - .062, .000, .02, zz - .042, zz + .042, "BAR", .004); k.box(bx + .036, bx + .058, .000, .02, zz - .042, zz + .042, "BAR", .004); k.box(bx - .085, bx + .058, -.002, .008, zz - sg * .042 - .008, zz - sg * .042 + .008, "BAR", .003)
            for zz in (.42, 1.02, 1.80, 2.22): k.box(bx - .050, bx + .050, .044, .056, zz - .030, zz + .030, "BAR", .003); k.box(bx - .024, bx + .024, .006, .050, zz - .020, zz + .020, "BAR", .006); [k.at(bx + e, .044, zz, rx=math.pi / 2) and k.hexa(0, 0, 0, "BAR", .009, .008, stud=0) for e in (-.038, .038)]; k.at()
            hz = 1.22 if bi == (0 if q else 1) else 1.34; d = 1 if (q == 0) == (bi == 0) else 1; d = 1 if bi == 0 else -1; k.box(min(bx, bx + d * .43), max(bx, bx + d * .43), .004, .014, hz - .020, hz + .020, "BAR", .004)                       # the handle, folded flat
            k.box(bx - .03, bx + .03, .002, .048, hz - .032, hz + .032, "BAR", .005); e = bx + d * .34; k.box(e - .035, e + .035, .000, .046, hz - .060, hz - .022, "BAR", .004); k.box(e - .030, e + .030, -.004, .004, hz - .03, hz + .038, "BAR", .003)
    if marks:
        strokes(k, 1.33, .0455, 2.115, (11,), .105, .062, seed * 7 + 1); strokes(k, 1.74, .0455, 1.62, (7, 7, 6), .052, .044, seed * 7 + 2)
        k.box(.62, .84, .040, .046, .62, .80, "PLATE", .002); strokes(k, .645, .0395, .755, (9, 9, 6), .024, .020, seed * 7 + 3, "DARK")
    return k.obj(name, loc, sharp=14)
DENTS = [(2.0, 1.35, .42, .5, .030), (4.9, .62, .55, .32, .038), (6.6, 1.7, .30, .55, .022), (8.6, .9, .7, .5, .034), (10.6, 1.8, .4, .4, .028), (3.4, 2.1, .5, .22, .020)]
hero = container("hero_box", "RED", 1, DENTS, rows=26)
# ── the ship's deck: first tier, twist locks, lashing rods, the lashing bridge ─
GAP_, PITCH = .028, 2.50                                                                                                                                              # the lock's flange between castings; the row pitch on deck
for i, m_ in enumerate(("BLUE", "GREEN", "GREY", "BLUE", "RED")): container("tier1_%d" % i, m_, 11 + i, [(1.8 + i, 1.7, .5, .4, .03)] if i == 0 else (), rows=10 if i == 0 else 3, loc=(PITCH * i, 0, -H_))
for i, m_ in enumerate(("GREY", "BLUE", "GREEN")): container("aft_%d" % i, m_, 21 + i, (), rows=2, loc=(PITCH * (i - 2), 14.3, -H_))
def lock(k, x, y):
    """A deck twist lock: flange between the boxes, the cone that goes up into the casting, the lever with its knob at the side."""
    k.at(x, y, 0); k.box(-.078, .078, -.086, .086, 0, GAP_, "STEEL", .006); k.loft([(-.028, -.048), (.028, -.048), (.028, .048), (-.028, .048)], -.05, GAP_ + .03, "STEEL", .004)
    k.add([(-.029, -.050, GAP_ + .03), (.029, -.050, GAP_ + .03), (.029, .050, GAP_ + .03), (-.029, .050, GAP_ + .03), (-.012, -.022, GAP_ + .088), (.012, -.022, GAP_ + .088), (.012, .022, GAP_ + .088), (-.012, .022, GAP_ + .088)], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], "STEEL")
    k.at()
k = Kit()
for i in range(5):
    for x in (.081, W_ - .081):
        for y in (.089, L_ - .089): lock(k, PITCH * i + x, y)
        k.tube([(PITCH * i + x, .01, .014), (PITCH * i + x + .01, -.075, .012), (PITCH * i + x + .012, -.14, -.004)], .007, "STEEL", 8); k.at(PITCH * i + x + .012, -.15, -.006); k.lathe([(-.016, .006), (-.008, .016), (.008, .016), (.016, .006)], "STEEL", 12); k.at()
def rod(k, x, z, dx, y=-.045):
    """A lashing rod: hooked into the casting's end hole, going down across the box end to its turnbuckle at the deck."""
    a, b = Vector((x, y, z)), Vector((x + dx, y - .30, -2.45)); d = (b - a).normalized(); k.tube([(x, .03, z), (x, y * .4, z + .004), a, a + d * .10], .015, "STEEL", 10); k.tube([a + d * .06, b], .0125, "STEEL", 10, cr=False)
    for q in (.13, .30): k.along(a + d * q, d); k.lathe([(-.012, .013), (-.008, .021), (.008, .021), (.012, .013)], "STEEL", 14); k.at()
for i in range(5):
    rod(k, PITCH * i + .081, -.062, 1.95); rod(k, PITCH * i + W_ - .081, -.062, -1.95, -.085)
k.obj("lashing")
k = Kit(); y0, y1 = 12.62, 13.85
for i in range(-3, 8):
    x = PITCH * i - .03
    for y in (y0, y1): k.box(x - .07, x + .07, y - .09, y + .09, -5, -.12, "DECK", .01)
    k.tube([(x, y0, .0), (x, y0, 1.12)], .024, "GALV", 10, cr=False); k.tube([(x, y1, .0), (x, y1, 1.12)], .024, "GALV", 10, cr=False); k.box(x - .05, x + .05, y0 - .05, y0 + .05, -.02, .01, "GALV")
    if i < 7: k.tube([(x + .1, y0, -2.6), (x + PITCH - .1, y0, -.35)], .045, "DECK", 8, cr=False)
k.box(-8, 18, y0 - .12, y0 - .02, -.24, -.02, "DECK", .01); k.box(-8, 18, y1 + .02, y1 + .12, -.24, -.02, "DECK", .01); k.box(-8, 18, y0, y1, -.10, -.06, "DECK")
for y in (y0, y1):
    for z in (.56, 1.12): k.tube([(-8, y, z), (18, y, z)], .021, "GALV", 10, cr=False)
k.obj("lashing_bridge")
k = Kit(); k.box(-9, 14.6, -26, 60, -3.2, -2.75, "DECK"); k.box(14.6, 15.0, -40, 60, -8, -1.7, "DECK"); k.box(-14, 15.2, -80, 60, -9, -3.2, "DECK"); k.obj("ship_deck")
# ── spreader and headblock ───────────────────────────────────────────────────
def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = loc; o.parent = parent; return o
sway = empty("sway", None, (W_ / 2, L_ / 2, ROPE + 5)); hb = empty("headblock_move", sway); load = empty("load", sway)
OFF = Vector((-W_ / 2, -L_ / 2, -(ROPE + 5)))
k = Kit(); T0 = H_                                                                                                                                                      # spreader, z from the top of the box
def Zb(*a): x0, x1, y0, y1, z0, z1, m_ = a[:7]; k.box(x0, x1, y0, y1, T0 + z0, T0 + z1, m_, a[7] if len(a) > 7 else .01)
for e in (0, 1):
    Y = (lambda y: y) if e == 0 else (lambda y: L_ - y)
    def B(x0, x1, y0_, y1_, *r): p, q = sorted((Y(y0_), Y(y1_))); Zb(x0, x1, p, q, *r)
    B(.16, W_ - .16, .02, .27, .13, .47, "GOLD", .02); B(.10, W_ - .10, .00, .29, .455, .480, "GOLD", .006); B(.10, W_ - .10, .00, .29, .115, .140, "GOLD", .006)              # end beam with its flanges
    for i in range(6): B(.36 + .34 * i, .375 + .34 * i, -.0, .02, .14, .455, "GOLD", .002)                                                                          # stiffeners
    for x in (0, W_ - .19):
        B(x, x + .19, -.012, .20, .028, .40, "GOLD", .016); B(x + .03, x + .16, .02, .15, .40, .56, "STEEL", .012); B(x + .055, x + .135, .035, .135, -.05, .03, "STEEL", .006); B(x + .02, x + .17, .0, .18, .004, .030, "STEEL", .004)              # twist-lock housing, its drive, the lock's neck and landing pad
        k.at(x + .095, Y(-.014 if e == 0 else -.014), T0 + .21, rx=math.pi / 2 if e == 0 else -math.pi / 2)
        for a, b in ((-.06, -.11), (.06, -.11), (-.06, .11), (.06, .11)): k.hexa(a, b, 0, "STEEL", .015, .012)
        k.at()
    # corner guides, folded up: thick bent plates on a hinge, their tips worn to steel
    for x, sg in ((.0, -1), (W_, 1)):
        k.at(x + sg * .035, Y(.42), T0 + .30, ry=0); k.disc(.075, -.0, .0 + .01, "STEEL") if False else None; k.at()
        yy = Y(.34); d = 1 if e == 0 else -1
        k.tube([(x - sg * .02, yy, T0 + .30), (x + sg * .10, yy, T0 + .30)], .055, "STEEL", 18, cr=False)
        pl = [(.18, -.03), (.52, -.025), (.70, .02), (.80, .075), (.785, .105), (.68, .05), (.51, .008), (.18, .005)]
        for (o0, o1, m_) in ((0, .20, "GOLD"),):
            w0, w1 = sorted((yy - d * .10, yy + d * .12)); vs = [(x + sg * (.085 + b), y, T0 + a) for y in (w0, w1) for a, b in pl]; n = len(pl); k.add(vs, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n)), tuple(range(n, 2 * n))], "HEAD")
    for x in (.62, W_ - .62): B(x - .13, x + .13, .20, 3.4, .16, .44, "GOLDB", .014)                                                                               # telescopic beams
    for x in (.62, W_ - .62): B(x - .17, x + .17, .27, .42, .13, .47, "GOLD", .008)
for x in (.62, W_ - .62):
    Zb(x - .20, x + .20, 3.0, L_ - 3.0, .08, .52, "GOLDB", .016)
    for y in (3.0, 3.12, 4.4, 5.6, L_ - 5.6, L_ - 4.4, L_ - 3.12, L_ - 3.0): Zb(x - .235, x + .235, y - .02, y + .02, .05, .55, "GOLDB", .006)
for y in (3.06, 4.4, 6.1, L_ - 4.4, L_ - 3.06): Zb(.62, W_ - .62, y - .14, y + .14, .12, .48, "GOLDB", .014)
Zb(.92, 1.52, 3.45, 4.15, .30, .98, "HEAD", .02); Zb(.90, 1.54, 7.95, 8.75, .30, .92, "HEAD", .02); Zb(.30, .52, 4.75, 5.5, .52, .80, "HEAD", .012)                              # hydraulic set, tank, junction box
for i in range(4): Zb(.905, .92, 3.52 + .16 * i, 3.62 + .16 * i, .42, .86, "DARK", .003)
for j, (x, sg) in enumerate(((.40, .16), (.445, .22), (.49, .30))): k.tube([(x, .36, T0 + .47), (x, .9, T0 + .52), (x - .02, 1.7, T0 + .52 - sg * .25), (x, 2.5, T0 + .55), (x, 3.0, T0 + .60), (x + .05, 4.0, T0 + .58)], .014, "RUB", 10, step=.08)      # hoses, hanging in shallow loops
spreader = k.obj("spreader", OFF); spreader.parent = load; hero.parent = load; hero.location = OFF
k = Kit(); HB0 = T0 + .56; RS = .36; CX, CY = W_ / 2, L_ / 2; SX, SY = .70, 1.75; SZ = HB0 + .84
for x in (CX - .58, CX + .58): k.box(x - .15, x + .15, CY - 2.3, CY + 2.3, HB0 + .10, HB0 + .46, "HEAD", .014); k.box(x - .20, x + .20, CY - 2.35, CY + 2.35, HB0 + .44, HB0 + .47, "HEAD", .006); k.box(x - .20, x + .20, CY - 2.35, CY + 2.35, HB0 + .08, HB0 + .11, "HEAD", .006)
for y in (-2.2, -.9, .9, 2.2): k.box(CX - .6, CX + .6, CY + y - .12, CY + y + .12, HB0 + .12, HB0 + .44, "HEAD", .012)
for x in (CX - .58, CX + .58):
    for y in (-2.0, 2.0): k.box(x - .09, x + .09, CY + y - .09, CY + y + .09, HB0 - .10, HB0 + .12, "STEEL", .012)
SHEAVES = []
for x in (CX - SX, CX + SX):
    for y in (CY - SY, CY + SY):
        for d in (-.085, .085):                                                                                                                                       # cheek plates with a rounded head
            pr = [(-.24, HB0 + .44), (.24, HB0 + .44), (.17, SZ + .02)] + [(.17 * math.cos(math.pi * i / 10), SZ + .02 + .17 * math.sin(math.pi * i / 10)) for i in range(1, 10)] + [(-.17, SZ + .02)]; n = len(pr)
            vs = [(x + a, y + d + t, z) for t in (-.011, .011) for a, z in pr]; k.add(vs, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n)), tuple(range(n, 2 * n))], "HEAD")
        k.at(x, y - .13, SZ + .02, rx=-math.pi / 2); k.lathe([(0, .05), (.01, .062), (.25, .062), (.26, .05)], "STEEL", 24, smooth=False); k.at()
        SHEAVES.append((x, y, SZ + .02))
        for s_ in (-1, 1): k.tube([(x + s_ * (RS - .012), y, SZ + .02), (x + s_ * (RS - .012), y, ROPE + 9)], .0145, "ROPE", 12, cr=False)
        k.tube([(x + (RS - .012) * math.cos(math.pi * i / 16), y, SZ + .02 - (RS - .012) * math.sin(math.pi * i / 16)) for i in range(17)], .0145, "ROPE", 10, cr=False)
rb = .46; bz = HB0 + .47                                                                                                                                              # the cable basket with the power cable coiled in it
for z in (0, .28, .56, .84): k.tube([(CX + rb * math.cos(2 * math.pi * i / 28), CY + rb * math.sin(2 * math.pi * i / 28), bz + .03 + z) for i in range(29)], .014, "STEEL", 8, cr=False)
for i in range(14): a = 2 * math.pi * i / 14; k.tube([(CX + rb * math.cos(a), CY + rb * math.sin(a), bz), (CX + (rb + .0) * math.cos(a), CY + rb * math.sin(a), bz + .87)], .009, "STEEL", 6, cr=False)
k.tube([(CX + (.36 - .02 * (i % 3)) * math.cos(i * .5), CY + (.36 - .02 * (i % 3)) * math.sin(i * .5), bz + .05 + .0065 * i) for i in range(75)], .026, "RUB", 8, cr=False)
k.tube([(CX + .30, CY, bz + .5), (CX + .18, CY - .1, bz + 1.0), (CX + .05, CY, bz + 1.8), (CX + .02, CY + .05, bz + 4), (CX - .05, CY, bz + 8), (CX, CY, bz + 22)], .024, "RUB", 10, step=.15)
o = k.obj("headblock", OFF); o.parent = hb
SH = []
for i, (x, y, z) in enumerate(SHEAVES):
    k = Kit(); k.lathe([(-.040, RS + .035), (-.036, RS + .045), (-.028, RS + .045), (-.010, RS - .02), (.010, RS - .02), (.028, RS + .045), (.036, RS + .045), (.040, RS + .035), (.040, RS - .06), (.012, RS - .07), (.012, .12), (.05, .11), (.05, .062), (-.05, .062), (-.05, .11), (-.012, .12), (-.012, RS - .07), (-.040, RS - .06), (-.040, RS + .035)], "STEEL", 72, cap=False)
    for j in range(6): a = math.pi / 3 * j; k.at((RS * .60) * math.cos(a), (RS * .60) * math.sin(a), -.0135); k.lathe([(0, .055), (.027, .055)], "DARK", 20, smooth=False)
    o = k.obj("sheave_%d" % i, (0, 0, 0), sharp=30); o.parent = hb; o.rotation_mode = 'XYZ'; o.location = Vector((x, y, z)) + OFF; o.rotation_euler = (math.pi / 2, 0, 0); SH.append(o)

# ── across the water, in the lens's own axes: u to the right, v away ─────────
VD = Vector((math.sin(YAW), math.cos(YAW), 0)); VR = Vector((math.cos(YAW), -math.sin(YAW), 0)); AIM0 = VR * 1.30 + Vector((0, 0, 1.66)); CAM0 = AIM0 - VD * DIST; CAM0.z = CZ
WZ = -9.5; Q = (-7.0, 700.0); QA = math.radians(-33)                                                                                                                      # water level; the far quay passes through Q, turned by QA
VIEW = Matrix.Translation((CAM0.x, CAM0.y, 0)) @ Matrix.Rotation(-YAW, 4, 'Z'); QM = VIEW @ Matrix.Translation((Q[0], Q[1], WZ)) @ Matrix.Rotation(QA, 4, 'Z')
k = Kit(); k.T = VIEW; k.add([(-4000, 30, WZ), (4000, 30, WZ), (4000, 9000, WZ), (-4000, 9000, WZ)], [(0, 1, 2, 3)], "WATER"); k.obj("water")
k = Kit()
for D_, h, sd in ((2900, 26, 1), (5200, 88, 2)):
    rr = random.Random(sd); w = [(rr.uniform(.002, .02), rr.random() * 6.3, rr.uniform(.2, 1)) for _ in range(12)]; k.T = VIEW; xs = [-900 + 15 * i for i in range(121)]
    k.add([(x, D_, WZ) for x in xs] + [(x, D_, WZ + h * (.6 + .10 * sum(a * math.sin(f_ * x + p_) for f_, p_, a in w))) for x in xs], [(i, i + 1, 121 + i + 1, 121 + i) for i in range(120)], "HILL")
k.obj("hills")
def truss(k, p, q, a, b, n, r, rd, mat):
    """Four chords and zigzag lacing between p and q; a and b are the half widths of the section."""
    p, q, a, b = (Vector(v) for v in (p, q, a, b)); cs = [a + b, a - b, -a - b, -a + b]
    for c in cs: k.tube([p + c, q + c], r, mat, 6, cr=False)
    for i in range(n):
        for f_ in range(4): c, d = cs[f_], cs[(f_ + 1) % 4]; c, d = (d, c) if i % 2 else (c, d); k.tube([p.lerp(q, i / n) + c, p.lerp(q, (i + 1) / n) + d], rd, mat, 5, cr=False)
def sts(name, s, mat, up=0.0):
    """A ship-to-shore crane at its real build: portal on two rails, sill and portal beams, braces, apex frame, twin box girder and boom
    with forestays, machinery house, trolley with the driver's cab. Local -y is toward the water and the ship."""
    k = Kit(); k.T = B_ = QM @ Matrix.Translation((s, 0, 0)); hw = 9.0; yw, yl = 6.0, 34.0; zq = 3.5; zg = 44.0
    P = lambda *a: k.box(*a, mat, .15)
    for x in (-hw, hw):
        for y in (yw, yl): P(x - .75, x + .75, y - .9, y + .9, zq + 3, zg if y == yw else zg - 1); P(x - 4.2, x + 4.2, y - .7, y + .7, zq + .2, zq + 1.4); [k.box(x + q - .5, x + q + .5, y - .35, y + .35, zq, zq + 1.0, "FDARK", .1) for q in (-3.4, -1.7, 1.7, 3.4)]
        P(x - .6, x + .6, yw, yl, zq + 13.5, zq + 15.3); k.tube([(x, yw, zq + 15), (x, yl, zg - 6)], .55, mat, 8, cr=False); P(x - .5, x + .5, yw, yl, zg - 7.2, zg - 5.8)
        P(x * .55 - .5, x * .55 + .5, yw - .6, yw + .6, zg, zg + 24) if False else k.tube([(x, yw, zg - 1), (x * .30, yw + 1, zg + 25)], .62, mat, 8, cr=False); k.tube([(x * .30, yw + 1, zg + 25), (x, yl, zg - 1)], .42, mat, 8, cr=False)
    for y in (yw, yl): P(-hw, hw, y - .7, y + .7, zq + 3, zq + 4.8); P(-hw, hw, y - .6, y + .6, zg - 7, zg - 5.2)
    P(-3.6, 3.6, yw + .3, yw + 1.7, zg + 24.2, zg + 26)
    for x in (-2.6, 2.6): P(x - .55, x + .55, yw - 2, yl + 17, zg - 1.2, zg + 1.0)
    for y in range(int(yw) + 4, int(yl) + 16, 8): P(-2.6, 2.6, y - .3, y + .3, zg + .1, zg + .9)
    P(-4.2, 4.2, yl + 2, yl + 13, zg + 1.4, zg + 7.0); P(-4.5, 4.5, yl + 1.7, yl + 13.3, zg + 7.0, zg + 7.4); [k.box(-4.26, -4.2, yl + 3 + 2.4 * i, yl + 4.4 + 2.4 * i, zg + 3.4, zg + 5.0, "FDARK", .02) for i in range(4)]
    for i in range(9): z0 = zq + 5 + 4 * i; k.tube([(hw + 1.2, yl - 1.5 + (i % 2) * 4, z0), (hw + 1.2, yl + 2.5 - (i % 2) * 4, z0 + 4)], .22, mat, 5, cr=False)                                             # stair flights on the land leg
    k.T = B_ @ Matrix.Translation((0, yw - 2, zg)) @ Matrix.Rotation(-up, 4, 'X')
    for x in (-2.6, 2.6): P(x - .5, x + .5, -58, 0, -1.1, .9)
    for y in range(-56, 0, 8): P(-2.6, 2.6, y - .3, y + .3, 0, .8)
    for x in (-2.6, 2.6): k.tube([(x, -58, 2.0), (x, 0, 2.0)], .10, mat, 5, cr=False); [k.tube([(x, -57 + 4 * i, .9), (x, -57 + 4 * i, 2.0)], .09, mat, 4, cr=False) for i in range(15)]
    top = k.T.inverted() @ (B_ @ Vector((0, yw + 1, zg + 25)))
    for x in (-2.6, 2.6): [k.tube([(x, y, .9), (x * .9, top.y, top.z)], .26, mat, 6, cr=False) for y in (-26, -52)]
    for y in (-57, -38, -19): k.T = k.T; k.add(*sph((2.9, y, -1.6), .55), "FLW")
    k.T = B_
    for x in (-hw, hw): k.add(*sph((x, yw - 1.4, zq + 17), .7), "FL")
    k.obj(name)
    if up < .1:                                                                                                                                                      # trolley, cab, falls and a box on its way; this group travels along the boom
        k = Kit(); k.box(-3.0, 3.0, -3, 3, -2.4, -1.2, mat, .1); k.box(-1.3, 1.3, 3.4, 6.0, -5.2, -2.4, mat, .1); k.box(-1.15, 1.15, 3.3, 3.42, -4.8, -2.8, "WIN", .02)
        for x in (-2.2, 2.2): [k.tube([(x, y, -2.4), (x * .5, y * .4, -17)], .10, "FDARK", 4, cr=False) for y in (-1.6, 1.6)]
        k.box(-6.1, 6.1, -1.1, 1.1, -18, -17.2, "FDARK", .1); k.box(-6.1, 6.1, -1.22, 1.22, -20.8, -18.2, "F1", .05); o = k.obj(name + "_trolley"); g = B_ @ Matrix.Translation((0, 0, zg)); o.matrix_world = g; return o, g
def sph(c, r, n=8):
    vs = [(c[0] + r * math.sin(math.pi * i / n) * math.cos(2 * math.pi * j / (2 * n)), c[1] + r * math.sin(math.pi * i / n) * math.sin(2 * math.pi * j / (2 * n)), c[2] + r * math.cos(math.pi * i / n)) for i in range(n + 1) for j in range(2 * n)]
    return vs, [(i * 2 * n + j, i * 2 * n + (j + 1) % (2 * n), (i + 1) * 2 * n + (j + 1) % (2 * n), (i + 1) * 2 * n + j) for i in range(n) for j in range(2 * n)]
TR = [sts("sts_a", 44.0, "FCR"), sts("sts_b", -30.0, "FCR2"), sts("sts_d", -118.0, "FCR")]; sts("sts_c", -82.0, "FCR2", math.radians(78))
k = Kit(); k.T = QM; k.box(-420, 66, 0, 58, -3, 3.5, "QUAY", .2); k.box(-420, 14, 58, 260, -3, 3.5, "QUAY", .2); [k.box(x, x + 1.2, -.9, 0, -1, 2.6, "FDARK", .1) for x in range(-300, 64, 9)]
rr = random.Random(5); FC = ("F1", "F2", "F3", "F4", "F2", "F4")
for b in range(12):
    for x in range(-24, 0):
        h = rr.choice((1, 2, 3, 3, 4)); [k.box(x * 12.6 + (b % 3) * 4, x * 12.6 + 12.1 + (b % 3) * 4, 62 + b * 8, 64.4 + b * 8, 3.5 + 2.6 * z, 6.05 + 2.6 * z, rr.choice(FC), .06) for z in range(h)]
for x in (-190, -95, -8, 60): k.box(x - .4, x + .4, 57.6, 58.4, 3.5, 36, "FDARK", .1); k.box(x - 3, x + 3, 57.4, 58.6, 36, 37, "FDARK", .1); [k.add(*sph((x + q, 57.2, 36), .75), "FL") for q in (-2.0, 2.0)]
k.obj("terminal")
k = Kit(); k.T = QM @ Matrix.Translation((-13, -20, 0)) @ Matrix.Rotation(math.pi, 4, 'Z'); hl = 118.0                                                                                                       # the ship across the water, port side to its quay
sec = lambda x: (16.0 if -hl < x < 70 else 16.0 * max(.02, 1 - ((x - 70) / 48) ** 2))
xs = [-hl, -hl + 6] + list(range(-100, 71, 10)) + [78, 86, 94, 102, 108, 113, 117]; vs = []
for x in xs: b = sec(x); fl = 3.5 * max(0, (x - 70) / 48); vs += [(x, -b * .86, -1), (x + fl * .3, -b * .96, 2.2), (x + fl, -b, 12 + fl * .8), (x + fl, b, 12 + fl * .8)]
n = len(xs); k.add(vs, [(i * 4 + j, (i + 1) * 4 + j, (i + 1) * 4 + j + 1, i * 4 + j + 1) for i in range(n - 1) for j in range(3)], ["HULL2" if j == 0 else "HULL" for i in range(n - 1) for j in range(3)]); k.add(vs[:4], [(0, 1, 2, 3)], "HULL")
for b in range(14):
    x = -96 + b * 13.2
    if b < 2: continue
    for row in range(3, -1, -1):
        h = rr.choice((3, 4, 5, 5, 6)) - row * 0; [k.box(x, x + 12.2, 13.2 - 2.5 * row, 15.6 - 2.5 * row, 13 + 2.6 * z, 15.55 + 2.6 * z, rr.choice(FC), .06) for z in range(h)]
    k.box(x + 12.35, x + 12.95, -16, 16, 12, 21, "FDARK", .1)
for i in range(5): k.box(-hl + 3 + 5.2 * i, -hl + 6.4 + 5.2 * i, 15.5, 16.06, 7.6, 10.2, "FDARK", .3)                                                                          # the mooring deck's openings near the stern
k.box(-hl + 9.0, -hl + 10.6, 16.0, 16.1, 8.6, 9.4, "WIN", .05)
for i in range(9): k.box(-hl + 1 + 12 * i, -hl + 1.35 + 12 * i, 15.6, 16.12, 1.0, 12, "HULL2", .02)
for a, b in ((4, -26), (12, -40)): k.tube([(-hl + a, 15.8, 8.6), (-hl + (a + b) / 2, 10, 5.2), (-hl + b, 2, 3.8)], .09, "FDARK", 5, step=4)
def house(x):
    """Accommodation block: eight decks with their overhangs and window rows, bridge wings, mast, funnel."""
    for d in range(7):
        z = 12 + 2.9 * d; w = 14.5 - .75 * max(0, d - 2); x0, x1 = x + .7 * max(0, d - 2), x + 11.5; k.box(x0, x1, -w + 1.6, w - 1.6, z, z + 2.65, "HOUSE", .1); k.box(x0 - 1.3, x1 + .3, -w, w, z + 2.65, z + 2.9, "HOUSE", .05)
        for y in (-w + .1, w - .1): k.tube([(x0 - 1.2, y, z + 3.9), (x1, y, z + 3.9)], .07, "HOUSE", 4, cr=False)
        k.tube([(x0 - 1.2, -w, z + 3.9), (x0 - 1.2, w, z + 3.9)], .07, "HOUSE", 4, cr=False)
        for i in range(8): y = -w + 3 + (2 * w - 6) * i / 7; k.box(x0 - .06, x0 + .1, y - .35, y + .35, z + 1.1, z + 1.8, "WIN" if rr.random() < .16 else "FDARK", .02)
        for i in range(4): k.box(x0 + 1.4 + 2.3 * i, x0 + 2.1 + 2.3 * i, w - 1.62, w - 1.52, z + 1.1, z + 1.8, "WIN" if rr.random() < .16 else "FDARK", .02)
    z = 12 + 2.9 * 7; k.box(x + 5, x + 10.5, -20, 20, z, z + .5, "HOUSE", .05); k.box(x + 5, x + 10.5, -20, -19.8, z, z + 1.6, "HOUSE", .05); k.box(x + 5, x + 10.5, 19.8, 20, z, z + 1.6, "HOUSE", .05)      # the bridge, its wings reaching past the ship's side
    k.box(x + 4, x + 11, -9.5, 9.5, z + .5, z + 3.6, "HOUSE", .1); k.box(x + 3.9, x + 11.1, -9.6, 9.6, z + 1.7, z + 2.8, "FDARK", .05); k.box(x + 3.4, x + 11.6, -10.2, 10.2, z + 3.6, z + 4.0, "HOUSE", .05)
    for y in (-15, 15): k.tube([(x + 7.5, y, z), (x + 7.5, y * .82, z - 5)], .3, "HOUSE", 5, cr=False)
    for a in (-1.4, 1.4): k.tube([(x + 7.5, a, z + 4), (x + 7.5, a * .3, z + 15)], .28, "HOUSE", 6, cr=False)
    for q, w in ((7.5, 3.4), (10.5, 2.4)): k.box(x + 7.2, x + 7.8, -w, w, z + q, z + q + .4, "HOUSE", .05)
    k.box(x + 7.3, x + 7.7, -2.2, 2.2, z + 12.8, z + 13.3, "HOUSE", .05); k.add(*sph((x + 7.5, 0, z + 15.4), .5), "FLW")
    for y in (-14.6, 14.6): k.tube([(x + 1.5, y, 19.2), (x + 2.4, y, 18.7), (x + 8.2, y, 18.7), (x + 9.4, y, 19.3)], 1.25, "F1", 10)                                                   # lifeboats under their davits
house(-96 + 13.2 + .6)
x = -97; k.box(x, x + 9, -9, 9, 12, 17, "HOUSE", .2); k.loft([(x + 1, -3.4), (x + 7.5, -3.8), (x + 8.5, -2), (x + 8.5, 2), (x + 7.5, 3.8), (x + 1, 3.4)], 17, 34, "HULL", .3); k.loft([(x + .9, -3.5), (x + 7.6, -3.9), (x + 8.6, -2), (x + 8.6, 2), (x + 7.6, 3.9), (x + .9, 3.5)], 27, 30, "F1", .1); [k.tube([(x + q, 0, 34), (x + q, 0, 36.5)], .55, "FDARK", 8, cr=False) for q in (3, 5, 7)]
for i in range(60): k.tube([(-hl + 3 + 3.2 * i, 15.9, 12), (-hl + 3 + 3.2 * i, 15.9, 13.2)], .06, "HOUSE", 4, cr=False)
k.obj("far_ship")

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
SUN = Vector((-.36, .90, .16)).normalized()                                                                                                                              # low, ahead and to the left: it rakes along the folded side
l = bpy.data.lights.new("low_sun", 'SUN'); l.color = (1.0, .60, .32); l.energy = 2.6; l.angle = math.radians(2.2); o = bpy.data.objects.new("low_sun", l); sc.collection.objects.link(o); o.rotation_euler = SUN.to_track_quat('Z', 'Y').to_euler()
area("quay_flood", (1.0, .80, .58), 420, 2.2, (-9, -17, 11), (1.2, 0, 1.6), spread=50)                                                                                      # the crane's own floods, high on the portal behind the lens
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; s = sep(N, L, D); el = s[2]
rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, el, -0.05, 0.95, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#5d5344"), (0.050, "#b98a5c"), (0.075, "#a8957a"), (0.110, "#7f8d88"), (0.165, "#58727a"), (0.40, "#33505c"), (1.0, "#263e4c")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
az = N.new("ShaderNodeVectorMath"); az.operation = 'DOT_PRODUCT'; L.new(D, az.inputs[0]); az.inputs[1].default_value = (SUN.x, SUN.y, 0); glow = rng(N, L, az.outputs["Value"], -.8, 1.0, 0.80, 1.30)
cl = noise(N, L, scaled(N, L, D, (1.6, 1.6, 9.0)), 3.2, 5.0, 0.50); cf = mth(N, L, 'MULTIPLY', rng(N, L, cl, 0.46, 0.72, 0.0, 0.75), rng(N, L, el, 0.015, 0.07, 0.15, 1.0))
base = mix(N, L, cf, rp.outputs[0], mix(N, L, rng(N, L, el, 0.03, 0.16, 0.0, 1.0), lin("#96704e"), lin("#3a4d54")))
sv = N.new("ShaderNodeVectorMath"); sv.operation = 'SCALE'; L.new(base, sv.inputs[0]); L.new(glow, sv.inputs["Scale"]); L.new(sv.outputs[0], N["Background"].inputs[0]); N["Background"].inputs[1].default_value = 0.95

# ── everything that moves, as functions of the frame ─────────────────────────
LIFT, F_TOUCH, F_PICK = .86, 158, 206                                                                                                                                   # how high the box hangs at frame 1; when the last corner lands; when the ropes take it again
def smooth(t): t = min(1, max(0, t)); return t * t * t * (t * (6 * t - 15) + 10)
def path(vk, n):
    """Distance covered at every frame for a speed curve given by knots (frame, relative speed), scaled to end at 1."""
    out = [0.0]; sub = 20
    for i in range(1, n + 1):
        s_ = 0
        for j in range(sub):
            f = i - 1 + (j + .5) / sub
            for (a, va), (b, vb) in zip(vk, vk[1:]):
                if a <= f <= b: s_ += va + (vb - va) * smooth((f - a) / (b - a)); break
        out.append(out[-1] + s_ / sub)
    return [v / out[-1] for v in out]
DOWN = path([(0, 0), (34, 1), (78, 1), (112, .17), (146, .14), (F_TOUCH - 1, 0)], F_TOUCH - 1); UP = path([(0, 0), (22, .16), (36, .16), (66, 1), (76, 1), (NF - F_PICK + 1, 0)], NF - F_PICK + 1)
def moves(f):
    g = (f - 1) % NF + 1; p = 2 * math.pi * (g - 1) / NF
    z = LIFT * (1 - DOWN[g - 1]) if g <= F_TOUCH else 0.0 if g <= F_PICK else LIFT * UP[g - F_PICK]
    e = 1 - smooth((g - 20) / 105) if g < 150 else smooth((g - F_PICK - 4) / 80)                                                                                         # sway: steadied on the way down, back when it hangs free
    tip = .0040 * (1 if g < 100 else 1 - smooth((g - 128) / 30) if g <= F_TOUCH else 0 if g <= F_PICK - 12 else smooth((g - F_PICK + 12) / 34))                                 # it hangs a quarter of a degree out of level: the far end lands first
    slack = .022 * (smooth((g - F_TOUCH + 2) / 20) - smooth((g - F_PICK + 34) / 26))
    return dict(z=z + GAP_, tip=tip, slack=slack, sx=.055 * e * math.cos(p + .5), sy=.040 * e * math.sin(p + .2), skew=math.radians(.35) * e * math.cos(p - .4), t0=30 + 3.0 * math.sin(p), t1=26 + 4.0 * math.sin(p + 2.0), t2=20 + 3 * math.sin(p + 4), c=math.cos(p), s=math.sin(p))
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.5; cam.clip_end = 20000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens, cam.dof.aperture_fstop = 135, 2.0
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; loc = CAM0 + VR * (.30 * math.sin(p)) + VD * (.35 * (.5 - .5 * math.cos(p))) + Vector((0, 0, .05 * math.sin(p + 1))); rot = (AIM0 + VR * .06 * math.sin(p) - loc).to_track_quat('-Z', 'Y')
    return loc, rot.to_euler(), (Vector((.4, .3, 1.5)) - loc).dot(rot @ Vector((0, 0, -1)))
if A.loop_only:
    a, b, u, v = cam_at(1), cam_at(NF + 1), moves(1), moves(NF + 1); print("camera |301-1| %.2e m; moves %.2e; sway period %.3f s" % ((a[0] - b[0]).length, max(abs(u[q] - v[q]) for q in u), 2 * math.pi * math.sqrt(ROPE / 9.81)))
    zz = [moves(f)["z"] for f in range(1, 302)]; print("fastest down %.3f m/s, up %.3f m/s" % (max(a - b for a, b in zip(zz, zz[1:])) * FPS, max(b - a for a, b in zip(zz, zz[1:])) * FPS)); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f); m_ = moves(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    sway.rotation_euler = (m_["sy"] / ROPE, -m_["sx"] / ROPE, m_["skew"]); sway.keyframe_insert("rotation_euler", frame=f)
    R = Matrix.Rotation(-m_["tip"], 4, 'X'); piv = Vector((0, L_ / 2, OFF.z)); load.location = piv - R @ piv + Vector((0, 0, m_["z"])); load.rotation_euler = (-m_["tip"], 0, 0); load.keyframe_insert("location", frame=f); load.keyframe_insert("rotation_euler", frame=f)
    hb.location = (0, 0, m_["z"] + m_["tip"] * L_ / 2 - m_["slack"]); hb.keyframe_insert("location", frame=f)
    for o, sg in zip(SH, (1, 1, -1, -1)): o.rotation_euler = (math.pi / 2, sg * m_["z"] / RS, 0); o.keyframe_insert("rotation_euler", frame=f)
    for (o, g), q in zip(TR, ("t0", "t1", "t2")): o.location = (g @ Matrix.Translation((0, 4 - m_[q], 0))).translation; o.keyframe_insert("location", frame=f)
    for nt, a, b, r in WAVE: a.default_value = r * m_["c"]; b.default_value = r * m_["s"]; a.keyframe_insert("default_value", frame=f); b.keyframe_insert("default_value", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.10; cy.adaptive_min_samples = 12
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 2; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 0; cy.transparent_max_bounces = 14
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
