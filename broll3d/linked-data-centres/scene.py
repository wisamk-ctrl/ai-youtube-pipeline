"""linked-data-centres, Blender Cycles: three data centres joined by glazed cable bridges, after dusk, from gantry height.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything that moves is a pure function of the frame number:
  - the work lights in the bridges come up section by section, from beside the lens to the second building and on over the
    second bridge to the third, stay on, and go down again in the same order (never below BASE of their power);
  - the rooftop fans turn a whole number of times a loop; vapour rises from the coolers (a noise wrapped round a cylinder);
  - the camera glides on a closed ellipse.
Gold appears once: the brass cable gland on the near bridge.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check the moving values at frames 1 and 301 and stop.

Units are metres, at real size. The camera looks along +y. Building A is beside the lens on the right, B ahead, C on the left.
An invented site. Everything is built here from code: no texture files, logos, labels, digits or letters.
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
BLADES = 6
FRONT, HY, UL = 0.0, 0.0, 2.40                     # a cooler's own frame: fan plane, near corner, length
SPOUT = (0.17, 1.93)
Z0 = 6.0                                           # floor of both bridges
CAM0 = Vector((0.0, 0.0, 7.40))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
HAZE = [v * 0.5 for v in lin("#3d4c56")[:3]] + [1]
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
def paint_mat(name, col, rough=0.42, dirt="#3b3630", streak=0.55, rust=0.0, own=False, peel=0.0002, chip=0.635):
    """Weathered enamel on steel: a slight orange peel, rain streaks down upright faces, dust above, rust at chips."""
    m, N, L, b = new_mat(name); G = geo(N); P = ocoord(N) if own else G.outputs["Position"]; up = sep(N, L, G.outputs["Normal"])[2]
    s = noise(N, L, scaled(N, L, P, (1, 1, 0.03)), 42.0, 2.0, 0.62); big = noise(N, L, P, 2.6, 2.0, 0.6); fine = noise(N, L, P, 70.0, 1.5, 0.65)
    side = rng(N, L, mth(N, L, 'ABSOLUTE', up), 0.25, 0.7, 1.0, 0.0)
    f = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, s, 0.44, 0.62, 0.0, streak), side), rng(N, L, big, 0.35, 0.6, 0.35, 1.0))
    c = mix(N, L, rng(N, L, big, 0.3, 0.7, 0.0, 0.45), lin(col), [v * 0.70 for v in lin(col)[:3]] + [1]); c = mix(N, L, f, c, lin(dirt))
    c = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, up, 0.4, 0.9, 0.0, 0.6), rng(N, L, fine, 0.35, 0.65, 0.4, 1.0)), c, lin("#6d675c"))
    if rust:
        ch = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 24.0, 3.0, 0.72), chip, chip + 0.02, 0.0, 1.0), rust); c = mix(N, L, ch, c, lin("#38281f")); L.new(mth(N, L, 'ADD', rng(N, L, big, 0.3, 0.7, rough - 0.08, rough + 0.12), mth(N, L, 'MULTIPLY', ch, 0.4)), b.inputs["Roughness"])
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
def drips(m):
    """Years of water: dark runs below the coil section and under the fan, lime where drops dry, splashed grit at the foot."""
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]; P = ocoord(N); s = sep(N, L, P); old = b.inputs["Base Color"].links[0].from_socket; ro = b.inputs["Roughness"].links[0].from_socket
    st = noise(N, L, scaled(N, L, P, (1, 1, 0.05)), 13.0, 4.0, 0.68); ln = noise(N, L, P, 4.0, 3.0, 0.6); z = mth(N, L, 'ADD', s[2], mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', ln, 0.5), 0.5))
    a = mth(N, L, 'MAXIMUM', rng(N, L, z, 1.15, 1.72, 0.0, 0.9), rng(N, L, z, 0.42, 0.72, 0.9, 0.0)); d = mth(N, L, 'MULTIPLY', rng(N, L, st, 0.42, 0.66, 0.0, 0.8), a); c = mix(N, L, d, old, lin("#1b1a16"))
    lime = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, scaled(N, L, P, (1, 1, 0.04)), 31.0, 2.0, 0.6), 0.60, 0.72, 0.0, 0.30), rng(N, L, ln, 0.4, 0.6, 0.0, 1.0)); L.new(mix(N, L, lime, c, lin("#8b8c84")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', ro, mth(N, L, 'MULTIPLY', d, 0.2)), b.inputs["Roughness"]); return m
def concrete(name, col):
    m, N, L, b = new_mat(name); G = geo(N); P = G.outputs["Position"]; z = sep(N, L, P)[2]
    big = noise(N, L, P, 0.9, 5.0, 0.62); fine = noise(N, L, P, 34.0, 4.0, 0.65); st = noise(N, L, scaled(N, L, P, (1, 1, 0.04)), 7.0, 4.0, 0.62)
    c = mix(N, L, rng(N, L, big, 0.3, 0.7, 0.0, 0.7), lin(col), [v * 0.6 for v in lin(col)[:3]] + [1]); c = mix(N, L, rng(N, L, st, 0.46, 0.70, 0.0, 0.28), c, lin("#24241f"))
    damp = rng(N, L, mth(N, L, 'ADD', z, mth(N, L, 'MULTIPLY', big, 0.7)), 0.45, 0.80, 0.55, 0.0); c = mix(N, L, damp, c, lin("#191a18"))      # splashed and still wet at the foot
    L.new(c, b.inputs["Base Color"]); L.new(rng(N, L, damp, 0.0, 0.55, 0.85, 0.40), b.inputs["Roughness"]); bump(N, L, b, fine, 0.002, 0.5); return m
VAL = {}                                          # value nodes that change with the frame
def val(N, key): v = N.new("ShaderNodeValue"); VAL.setdefault(key, []).append(v); return v.outputs[0]
VAP_P = 3.4                                       # metres the vapour climbs before its pattern repeats
def vapour(name, seed, col, dens, warm=None):
    """One sheet of vapour, x across (-1..1) and z up (0..1) in its own frame. The pattern is wrapped round a cylinder, so it closes."""
    m, N, L, b = new_mat(name); P = ocoord(N); s = sep(N, L, P); uv = N.new("ShaderNodeUVMap"); u = sep(N, L, uv.outputs[0])
    ang = mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', mth(N, L, 'POWER', mth(N, L, 'MAXIMUM', s[2], 0.0), 0.92), 2 * math.pi / VAP_P), val(N, "rise")); rad = VAP_P / 2 / math.pi
    def layer(sc_, stretch, det):
        v = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s[0], stretch), seed * 7.3), v.inputs[0]); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'COSINE', ang), rad), v.inputs[1]); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'SINE', ang), rad), v.inputs[2])
        n = N.new("ShaderNodeTexNoise"); n.noise_dimensions = '4D'; n.inputs["Scale"].default_value = sc_; n.inputs["Detail"].default_value = det; n.inputs["Roughness"].default_value = 0.52; n.inputs["Distortion"].default_value = 0.15; L.new(v.outputs[0], n.inputs["Vector"]); L.new(val(N, "curl"), n.inputs["W"]); return n.outputs["Fac"]
    n1 = layer(1.5, 1.0, 1.0); n2 = layer(2.6, 1.0, 1.4)
    # the plume leans with the light wind and widens as it climbs
    x = mth(N, L, 'SUBTRACT', mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', u[0], 2.0), 1.0), mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', u[1], u[1]), 0.42)); wd = mth(N, L, 'ADD', 0.50, mth(N, L, 'MULTIPLY', u[1], 0.34))
    x = mth(N, L, 'ADD', x, mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', n1, 0.5), 0.55)); side = rng(N, L, mth(N, L, 'DIVIDE', mth(N, L, 'ABSOLUTE', x), wd), 0.35, 1.0, 1.0, 0.0)
    d = mth(N, L, 'MULTIPLY', side, rng(N, L, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', n1, 0.55), mth(N, L, 'MULTIPLY', n2, 0.45)), 0.36, 0.66, 0.0, 1.0)); d = mth(N, L, 'MULTIPLY', d, mth(N, L, 'MULTIPLY', rng(N, L, u[1], 0.0, 0.07, 0.0, 1.0), rng(N, L, u[1], 0.12, 0.97, 1.0, 0.0)))
    edge = mth(N, L, 'MULTIPLY', rng(N, L, u[0], 0.0, 0.10, 0.0, 1.0), rng(N, L, u[0], 0.90, 1.0, 1.0, 0.0)); d = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', d, edge), dens)
    e = N.new("ShaderNodeEmission"); L.new(mix(N, L, rng(N, L, u[1], 0.0, 0.8, 0.0, 1.0), lin(warm or col), lin(col)), e.inputs[0]); L.new(rng(N, L, n2, 0.35, 0.65, 0.35, 0.75), e.inputs[1])
    t = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); L.new(d, mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m

# ── materials that belong to this place ──────────────────────────────────────
def wired(name, half, y0, z0, z1, zt):
    """Old wired glass in panes `half` wide: the wire mesh (only close by, farther off it would shimmer), dust in the corners,
    dried runs of rain. Light from inside catches in the dirt."""
    m, N, L, b = new_mat(name); P = ocoord(N); s = sep(N, L, P); lp = N.new("ShaderNodeLightPath")
    fr = mth(N, L, 'FRACT', mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', s[1], y0), half)); ex = mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', 0.5, mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', fr, 0.5))), half)
    hi = mth(N, L, 'GREATER_THAN', s[2], zt); ez = mth(N, L, 'SUBTRACT', s[2], mth(N, L, 'ADD', z0, mth(N, L, 'MULTIPLY', hi, zt - z0)))
    n1 = noise(N, L, P, 7.0, 2.0, 0.65); n2 = noise(N, L, P, 1.3, 2.0, 0.6); st = noise(N, L, scaled(N, L, P, (1, 1, 0.05)), 26.0, 2.0, 0.66); st2 = noise(N, L, scaled(N, L, P, (1, 1, 0.03)), 60.0, 1.0, 0.6)
    jit = mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', n1, 0.5), 0.16)
    low = rng(N, L, mth(N, L, 'ADD', ez, jit), 0.0, 0.20, 0.62, 0.0); sidew = rng(N, L, mth(N, L, 'ADD', ex, mth(N, L, 'MULTIPLY', jit, 0.6)), 0.02, 0.10, 0.45, 0.0)
    run = mth(N, L, 'MULTIPLY', rng(N, L, st, 0.50, 0.70, 0.0, 0.34), rng(N, L, n2, 0.35, 0.62, 0.25, 1.0)); run2 = rng(N, L, st2, 0.62, 0.70, 0.0, 0.22)
    d = mth(N, L, 'MAXIMUM', mth(N, L, 'MAXIMUM', low, sidew), mth(N, L, 'MAXIMUM', run, run2)); d = mth(N, L, 'ADD', d, rng(N, L, n2, 0.3, 0.7, 0.01, 0.07)); d = mth(N, L, 'MINIMUM', d, 0.75)
    tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = lin("#d3dcd6")
    df = N.new("ShaderNodeBsdfDiffuse"); df.inputs[0].default_value = lin("#77705f"); tl = N.new("ShaderNodeBsdfTranslucent"); tl.inputs[0].default_value = lin("#8a7f68")
    dm = N.new("ShaderNodeMixShader"); dm.inputs[0].default_value = 0.55; L.new(df.outputs[0], dm.inputs[1]); L.new(tl.outputs[0], dm.inputs[2])
    wm = mth(N, L, 'MINIMUM', *[mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', mth(N, L, 'FRACT', mth(N, L, 'DIVIDE', q, 0.040)), 0.5)) for q in (s[1], s[2])])
    wire = mth(N, L, 'MULTIPLY', rng(N, L, wm, 0.012, 0.022, 0.75, 0.0), rng(N, L, lp.outputs["Ray Length"], 7.0, 11.0, 1.0, 0.0)); wire = mth(N, L, 'MULTIPLY', wire, lp.outputs["Is Camera Ray"])
    wb = N.new("ShaderNodeBsdfDiffuse"); wb.inputs[0].default_value = lin("#4a4b48")
    a = N.new("ShaderNodeMixShader"); L.new(d, a.inputs[0]); L.new(tr.outputs[0], a.inputs[1]); L.new(dm.outputs[0], a.inputs[2])
    w = N.new("ShaderNodeMixShader"); L.new(wire, w.inputs[0]); L.new(a.outputs[0], w.inputs[1]); L.new(wb.outputs[0], w.inputs[2])
    g = N.new("ShaderNodeBsdfGlossy"); L.new(rng(N, L, d, 0.0, 0.6, 0.05, 0.35), g.inputs["Roughness"]); g.inputs[0].default_value = lin("#dfe6e6"); bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.35; bp.inputs["Distance"].default_value = 0.004; L.new(n2, bp.inputs["Height"]); L.new(bp.outputs[0], g.inputs["Normal"])
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.5; gf = mth(N, L, 'MULTIPLY', rng(N, L, lw.outputs["Facing"], 0.3, 0.95, 0.05, 0.26), mth(N, L, 'SUBTRACT', 1.0, d)); gf = mth(N, L, 'MULTIPLY', gf, lp.outputs["Is Camera Ray"])
    x = N.new("ShaderNodeMixShader"); L.new(gf, x.inputs[0]); L.new(w.outputs[0], x.inputs[1]); L.new(g.outputs[0], x.inputs[2]); L.new(x.outputs[0], N["Material Output"].inputs[0]); return m
def weather(m, rust=0.8, grime=1.3, dent=0.0):
    """Years outdoors on a wall or a door: rust runs below joints, soot in patches, splashed dirt at the foot, shallow dents."""
    N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]; P = geo(N).outputs["Position"]; z = sep(N, L, P)[2]; c = b.inputs["Base Color"].links[0].from_socket; ro = b.inputs["Roughness"].links[0].from_socket
    big = noise(N, L, P, 0.55, 2.0, 0.6); st = noise(N, L, scaled(N, L, P, (1, 1, 0.07)), 5.5, 2.0, 0.68); mid = noise(N, L, P, 2.1, 2.0, 0.65)
    c = mix(N, L, rng(N, L, big, 0.36, 0.64, 0.0, 0.72), c, lin("#1d2120"))
    rs = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, st, 0.53, 0.66, 0.0, 1.0), rng(N, L, mid, 0.42, 0.60, 0.0, 1.0)), rust); c = mix(N, L, rs, c, lin("#3c281c"))
    foot = rng(N, L, mth(N, L, 'ADD', z, mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', st, 0.5), 2.2)), 0.1, grime, 0.88, 0.0); c = mix(N, L, foot, c, lin("#15140f"))
    L.new(c, b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', ro, mth(N, L, 'MULTIPLY', mth(N, L, 'MAXIMUM', rs, foot), 0.25)), b.inputs["Roughness"])
    if dent: bump(N, L, b, mid, dent, 0.8)
    return m
def bulb(name, key):
    """The lit element inside a lamp's glass; its brightness follows its section of the bridge."""
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin("#2a2420"); b.inputs["Emission Color"].default_value = lin("#ffc27e"); L.new(mth(N, L, 'MULTIPLY', val(N, key), 7.5), b.inputs["Emission Strength"]); m.cycles.emission_sampling = 'NONE'; return m
def ground():
    """Worn asphalt, still damp: patches, dark repairs, a few shallow puddles lying quite still."""
    m, N, L, b = new_mat("asphalt"); P = geo(N).outputs["Position"]; big = noise(N, L, P, 0.16, 3.0, 0.55); mid = noise(N, L, P, 1.3, 3.0, 0.6); fine = noise(N, L, P, 9.0, 3.0, 0.6)
    pool = rng(N, L, mth(N, L, 'ADD', big, mth(N, L, 'MULTIPLY', mid, 0.14)), 0.535, 0.575, 0.0, 1.0); c = mix(N, L, mid, lin("#0c0f11"), lin("#171b1d")); c = mix(N, L, rng(N, L, fine, 0.35, 0.65, 0.0, 0.5), c, lin("#1b1c1c")); c = mix(N, L, mth(N, L, 'MULTIPLY', pool, 0.8), c, lin("#08090a"))
    L.new(c, b.inputs["Base Color"]); L.new(mix(N, L, pool, [0.30] * 3 + [1], [0.10] * 3 + [1]), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 1.0; return m
SECS = 11                                          # lit sections: 0..6 the near bridge, 7..10 the second one
BAY1, BAY2, N1, N2 = 2.0, 2.0, 14, 4
GZ0, GZT, GZ1, HT = 0.66, 1.80, 2.70, 2.75
AIR = 260.0
MATS = dict(GALV=galv("galvanised", "#868c8f", 0.44, 0.75, 0.30), ZINC=metal("zinc_bolts", "#8a8f92", 0.46, scale=140.0, tk=0.8), PAINT=drips(paint_mat("cooler_paint", "#56626a", 0.44, dirt="#1f1e1a", streak=0.70, rust=0.35)), SKID=paint_mat("skid_paint", "#2a3033", 0.46, streak=0.5, rust=0.5),
    ALU=metal("blade_aluminium", "#8b9194", 0.46, met=0.85, tk=0.5), FIN=metal("coil_fins", "#6c7173", 0.50, met=0.8, tk=0.7), WIRE=metal("guard_wire", "#83888b", 0.46, tk=0.6), CABLE=rubber("cable_jacket", "#1c1f20", 0.48), CABLE2=rubber("cable_grey", "#5a6265", 0.48), CABLE3=rubber("cable_teal", "#2a5a60", 0.46), CABLE4=rubber("cable_red", "#5a2a1f", 0.48),
    DARK=plain("inside", "#08090a", 0.8, spec=0.1), BLACK=plain("black_plastic", "#101213", 0.48), BRASS=brass(), STEELPIPE=paint_mat("pipe_paint", "#3a4347", 0.44, streak=0.6, rust=0.6), CONC=concrete("concrete", "#6a6b67"), TRIM=paint_mat("trim", "#2c3438", 0.46, streak=0.4),
    STEEL=paint_mat("bridge_steel", "#3b474b", 0.47, dirt="#15140f", streak=0.60, rust=0.9, peel=0.0006, chip=0.615), BOX=paint_mat("box_paint", "#4a555a", 0.46, dirt="#1a1813", streak=0.5, rust=0.8, chip=0.62), BRACE=paint_mat("brace_steel", "#2a3336", 0.5, dirt="#15140f", streak=0.0, rust=0.8, chip=0.60), SILL=paint_mat("bridge_sheet", "#46545a", 0.46, dirt="#1a1813", streak=0.60, rust=0.8, peel=0.0005, chip=0.625), FLOORP=paint_mat("floor_plate", "#4b4c48", 0.5, streak=0.2, rust=0.4), INW=paint_mat("inner_wall", "#8f9287", 0.55, dirt="#4a4334", streak=0.65, rust=0.10), RUBB=rubber("bellows", "#1a1c1d", 0.6),
    WALLA=paint_mat("panel_a", "#65737a", 0.48, dirt="#23251f", streak=0.65, rust=0.15), WALLB=weather(paint_mat("panel_b", "#5c6464", 0.52, dirt="#22241f", streak=0.34), 0.6, 2.6), WALLC=weather(paint_mat("panel_c", "#525b5c", 0.52, dirt="#1e201c", streak=0.34), 0.6, 2.6), LOUV=paint_mat("louvre", "#48555b", 0.46, dirt="#1b1c18", streak=0.5), DOOR=weather(paint_mat("door_paint", "#4b5350", 0.5, streak=0.5), 1.0, 1.9, 0.05),
    GLASS1=wired("wired_glass_1", BAY1 / 2, 0.0, GZ0, GZ1, GZT), GLASS2=wired("wired_glass_2", BAY2 / 2, 0.0, GZ0, GZ1, GZT), LGLASS=pane("lamp_glass", "#f0e2c8", 0.12), WINB=emis("dim_room", "#9fb3bd", 0.10), WINW=plain("dark_glass", "#0b0f12", 0.15), COOL=emis("cool_lamp", "#cfe0ea", 1.5),
    GROUND=ground(), GEN=weather(paint_mat("generator", "#3b4344", 0.5, streak=0.6, rust=0.3), 0.9, 1.2, 0.03), YPOST=haze(plain("fence_post", "#5d676c", 0.5, 0.3), AIR), TREE=haze(plain("trees", "#0a0e10", 0.95, spec=0.0), AIR * 1.4))
for i in range(SECS): MATS["BULB%d" % i] = bulb("bulb%d" % i, "sec%d" % i)
for q in MATS.values():                            # evening air: about 4% at the near bridge, 17% at the far walls
    ln = q.node_tree.nodes["Material Output"].inputs[0].links
    if ln and ln[0].from_node.type == 'BSDF_PRINCIPLED' and not q.name.startswith(("bulb", "brass")): haze(q, 170.0)
R = random.Random(5)
# ── a cooler: a forced-draught evaporative unit, fan low in its side, coil above, open top. Local: x = 0 fan plane, y along, z up ──
FY, FZ, FR = 0.78, 1.06, 0.55
UD, Z1, Z2, Z3 = 2.0, 0.42, 1.72, 2.42           # depth; top of basin, of fan section, of coil section
def onface(k, y, z, x=0.0): k.T = Matrix.Translation((x, y, z)) @ Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))).to_4x4(); return k      # local x = along, y = up, z = out of the fan side
def holed(k, y0, y1, z0, z1, r, x, mat, n=96):
    ang = sorted([2 * math.pi * i / n for i in range(n)] + [math.atan2(z - FZ, y - FY) % (2 * math.pi) for y in (y0, y1) for z in (z0, z1)]); vs = []
    for a in ang:
        c, s = math.cos(a), math.sin(a); t = min([(((y1 if c > 0 else y0) - FY) / c) if abs(c) > 1e-6 else 1e9, (((z1 if s > 0 else z0) - FZ) / s) if abs(s) > 1e-6 else 1e9]); vs += [(x, FY + r * c, FZ + r * s), (x, FY + t * c, FZ + t * s)]
    m = len(ang); k.add(vs, [(2 * i, 2 * i + 1, 2 * ((i + 1) % m) + 1, 2 * ((i + 1) % m)) for i in range(m)], mat)
def cooler(k):
    k.at(); k.box(-UD - 0.18, 0.20, -0.16, UL + 0.16, 0.0, 0.11, "CONC", 0.012)
    for y0, y1 in ((-0.02, 0.08), (UL - 0.08, UL + 0.02)): k.box(-UD, 0.02, y0, y1, 0.13, 0.235, "SKID")
    for x0 in (-0.055, -UD): k.box(x0, x0 + 0.055, 0.0, UL, 0.13, 0.235, "SKID"); k.box(x0 - 0.01, x0 + 0.075, -0.01, UL + 0.01, 0.13, 0.142, "SKID", 0.002); k.box(x0 - 0.01, x0 + 0.075, -0.01, UL + 0.01, 0.223, 0.235, "SKID", 0.002)
    for y in (0.12, 0.9, 1.6, UL - 0.12): k.box(-0.06, 0.06, y - 0.05, y + 0.05, 0.11, 0.13, "BLACK"); k.at(); k.hexa(0.045, y + 0.03, 0.142, "ZINC", 0.010, 0.010)
    # basin with a rolled lip, then the fan section
    k.box(-UD, 0.0, 0.0, UL, 0.235, Z1 - 0.02, "GALV", 0.006); k.box(-UD - 0.02, 0.045, -0.03, UL + 0.03, Z1 - 0.02, Z1, "GALV", 0.004); k.box(0.034, 0.045, -0.03, UL + 0.03, Z1 - 0.045, Z1 - 0.02, "GALV", 0.002)
    y1 = 1.52; holed(k, 0.0, y1, Z1, Z2, FR + 0.012, 0.0, "PAINT")
    k.box(-0.7, -0.68, 0.02, y1, Z1, Z2, "DARK"); k.box(-0.7, -0.002, y1 - 0.02, y1, Z1, Z2, "DARK"); k.box(-UD, -0.70, 0.004, UL - 0.004, Z1, Z2, "PAINT")
    k.box(-0.7, 0.0, 0.0, 0.004, Z1, Z2, "PAINT", 0.001); k.box(-0.7, 0.0, 0.0, y1, Z1, Z1 + 0.004, "DARK", 0.001); k.box(-0.7, 0.0, 0.0, y1, Z2 - 0.004, Z2, "DARK", 0.001)
    for y in (0.0, y1, UL):                                                                            # corner posts and the seam cover
        a, b_ = (y - 0.004, y + 0.062) if y == 0 else ((y - 0.03, y + 0.03) if y == y1 else (y - 0.062, y + 0.004)); k.box(-0.004, 0.007, a, b_, Z1, Z2, "GALV", 0.002)
        for i in range(9): onface(k, (a + b_) / 2, Z1 + 0.07 + i * (Z2 - Z1 - 0.14) / 8, 0.007).hexa(0, 0, 0, "ZINC", 0.0095, 0.008, 0.3 * i, stud=0.004); k.at()
    k.box(-0.066, 0.0, -0.007, 0.004, Z1, Z2, "GALV", 0.002)
    for i in range(1, 4):                                                                              # the end wall: pressed ribs
        z = Z1 + i * (Z2 - Z1) / 4; k.box(-UD + 0.05, -0.09, -0.018, 0.002, z - 0.03, z + 0.03, "PAINT", 0.012)
    onface(k, FY, FZ); k.lathe([(-0.32, FR + 0.03), (-0.16, FR + 0.012), (-0.02, FR + 0.002), (0.085, FR + 0.002), (0.100, FR + 0.012), (0.106, FR + 0.030), (0.102, FR + 0.046), (0.090, FR + 0.050), (0.084, FR + 0.044), (0.082, FR + 0.020), (0.012, FR + 0.016), (0.010, FR + 0.055), (0.002, FR + 0.058)], "GALV", 120, cap=False)      # bell mouth
    for i in range(12): a = 2 * math.pi * (i + 0.5) / 12; k.hexa((FR + 0.037) * math.cos(a), (FR + 0.037) * math.sin(a), 0.010, "ZINC", 0.0085, 0.008, a, stud=0.004)
    for i in range(12): r = 0.075 + i * 0.0425; n = 64 if r > 0.25 else 40; k.tube([(r * math.cos(2 * math.pi * j / n), r * math.sin(2 * math.pi * j / n), 0.118 + 0.028 * (1 - (r / FR) ** 2)) for j in range(n + 1)], 0.0027, "WIRE", 7, cr=False)      # the wire guard, slightly domed
    for i in range(8):
        a = 2 * math.pi * i / 8 + 0.2; c, s = math.cos(a), math.sin(a); k.tube([(r * c, r * s, 0.113 + 0.028 * (1 - (r / FR) ** 2)) for r in (0.03, 0.15, 0.3, 0.45, FR + 0.002)] + [((FR + 0.024) * c, (FR + 0.024) * s, 0.107)], 0.0042, "WIRE", 8, cr=False)
        T = k.T; k.T = T @ Matrix.Rotation(a, 4, 'Z'); k.box(FR - 0.012, FR + 0.040, -0.017, 0.017, 0.104, 0.114, "ZINC", 0.002); k.hexa(FR + 0.026, 0, 0.114, "ZINC", 0.0075, 0.006, a, stud=0.004); k.T = T
    k.lathe([(0.128, 0.050), (0.144, 0.050), (0.148, 0.044)], "ZINC", 32, smooth=False); k.at()
    for sg in (-1, 1): k.bar((-0.36, FY - 0.6, FZ + sg * 0.10), (-0.36, FY + 0.6, FZ + sg * 0.10), 0.05, "SKID")
    onface(k, FY, FZ); k.lathe([(-0.56, 0.10), (-0.55, 0.125), (-0.30, 0.125), (-0.28, 0.11), (-0.20, 0.03)], "SKID", 32); k.at()
    # the right bay: a service panel with two pressed fields, hinges and a lever
    k.box(-0.70, 0.0, y1, UL, Z1, Z2, "PAINT", 0.004); a, b_ = y1 + 0.05, UL - 0.08; k.box(-0.002, 0.016, a, b_, Z1 + 0.05, Z2 - 0.05, "PAINT", 0.006)
    for z0, z1 in ((Z1 + 0.11, 0.98), (1.06, Z2 - 0.11)): k.box(0.010, 0.027, a + 0.06, b_ - 0.06, z0, z1, "PAINT", 0.012)
    for z in (Z1 + 0.20, Z2 - 0.20): k.box(0.016, 0.028, b_ - 0.035, b_ + 0.03, z - 0.04, z + 0.04, "ZINC", 0.003); k.at(0.026, b_ - 0.002, z); k.lathe([(-0.045, 0.009), (0.045, 0.009)], "ZINC", 14); k.at()
    # coil section: a frame, upright fins between hairpin bends
    k.box(-UD - 0.02, 0.040, -0.028, UL + 0.028, Z2, Z2 + 0.030, "GALV", 0.004); k.box(-UD, -0.12, 0.0, UL, Z2 + 0.03, Z3 - 0.06, "DARK", 0.004)
    for i in range(16): k.at(0.014, 0.05 + i * (UL - 0.10) / 15, Z2 + 0.030); k.hexa(0, 0, 0, "ZINC", 0.009, 0.008, i * 0.5, stud=0.005); k.at()
    for y0, y1_ in ((0.0, 0.10), (UL / 2 - 0.05, UL / 2 + 0.05), (UL - 0.10, UL)): k.box(-0.12, 0.006, y0, y1_, Z2 + 0.03, Z3 - 0.06, "PAINT", 0.004)
    for z0, z1 in ((Z2 + 0.03, Z2 + 0.085), (Z3 - 0.13, Z3 - 0.06)): k.box(-0.12, 0.006, 0.0, UL, z0, z1, "PAINT", 0.004)
    n = 40
    for h in (0.10, UL / 2 + 0.05):
        for i in range(n): y = h + (UL / 2 - 0.15) * (i + 0.5) / n; k.box(-0.11, -0.022, y - 0.0035, y + 0.0035, Z2 + 0.085, Z3 - 0.13, "FIN", 0.001)
        for i in range(5): z = Z2 + 0.13 + i * 0.09; k.tube([(-0.055, h, z), (-0.055, h + UL / 2 - 0.15, z)], 0.0085, "ZINC", 10, cr=False)
    for i in range(4): z = Z2 + 0.10 + i * 0.14; k.box(-UD + 0.05, -0.05, -0.020, 0.002, z, z + 0.07, "PAINT", 0.012)      # end wall, upper part
    k.box(-UD, 0.0, 0.0, 0.004, Z2 + 0.03, Z3 - 0.06, "PAINT", 0.001)
    # open top: a deep rim and drift eliminator blades
    for a_ in ((-0.05, 0.030, -0.03, UL + 0.03), (-UD - 0.03, -UD + 0.05, -0.03, UL + 0.03), (-UD, 0.0, -0.03, 0.05), (-UD, 0.0, UL - 0.05, UL + 0.03)): k.box(*a_, Z3 - 0.06, Z3, "GALV", 0.005)
    for i in range(12): onface(k, 0.10 + i * (UL - 0.2) / 11, Z3 - 0.03, 0.030).hexa(0, 0, 0, "ZINC", 0.008, 0.007, i, stud=0.003); k.at()
    for x in (-0.3, -1.6):                                                                             # lifting eyes
        k.at(x, 0.0, Z3); k.box(-0.05, 0.05, -0.006, 0.006, 0, 0.09, "ZINC", 0.004); k.at()
    # motor isolator and conduit
    k.box(0.016, 0.115, y1 + 0.30, y1 + 0.50, 1.20, 1.50, "TRIM", 0.012); onface(k, y1 + 0.40, 1.37, 0.115); k.lathe([(0, 0.036), (0.012, 0.036), (0.016, 0.030)], "BLACK", 32); k.box(-0.010, 0.010, -0.034, 0.034, 0.014, 0.034, "BLACK", 0.004); k.at()
    k.tube([(0.066, y1 + 0.40, 1.50), (0.066, y1 + 0.40, 1.58), (0.060, y1 + 0.40, Z2 + 0.0), (0.056, y1 + 0.40, Z2 + 0.045), (0.02, y1 + 0.40, Z2 + 0.060)], 0.0135, "CABLE", 14)
    # a drain riser with its spout; the valve sits in the gap at z = 0.80
    y = SPOUT[1] - HY; x = SPOUT[0] - FRONT
    k.tube([(0.02, y, 1.10), (x - 0.06, y, 1.10), (x - 0.012, y, 1.085), (x, y, 1.03), (x, y, 0.80)], 0.030, "STEELPIPE", 28, step=0.012); k.tube([(x, y, 0.80), (x, y, 0.50), (x, y, 0.40)], 0.030, "STEELPIPE", 28)
    onface(k, y, 1.10, 0.027); k.disc(0.062, 0, 0.012, "STEELPIPE"); [k.hexa(0.046 * math.cos(q), 0.046 * math.sin(q), 0.012, "ZINC", 0.007, 0.006, q) for q in (0.8, 2.37, 3.94, 5.5)]; k.at()
    k.at(x, y, 0.40); k.lathe([(-0.02, 0.026), (-0.02, 0.036), (0.012, 0.038), (0.022, 0.033)], "STEELPIPE", 32, cap=False); k.at(); k.box(0.02, x, y - 0.02, y + 0.02, 0.535, 0.55, "ZINC", 0.002)
    k.at(x, y, 0.542); k.lathe([(-0.02, 0.037), (0.02, 0.037)], "ZINC", 32, smooth=False); k.at()
def blades(k, cp=False):
    k.at(); k.lathe([(-0.09, 0.10), (0.035, 0.10), (0.055, 0.085), (0.062, 0.03)], "SKID", 40)
    for i in range(6): a = 2 * math.pi * i / 6; k.hexa(0.068 * math.cos(a), 0.068 * math.sin(a), 0.052, "ZINC", 0.008, 0.007, a)
    for b_ in range(BLADES):
        vs = []; n, m = 10, 9
        for sd in (0, 1):
            for i in range(n):
                u = i / (n - 1); r = 0.09 + (FR - 0.016 - 0.09) * u; tip = 1 - 0.10 * max(0, u - 0.8) / 0.2
                for j in range(m): w = (j / (m - 1) - 0.5) * tip; a = 2 * math.pi * b_ / BLADES + 0.20 * u * u + (0.60 + 0.06 * u) * w; vs.append((r * math.cos(a), r * math.sin(a), (0.13 - 0.05 * u) * w + 0.016 * (1 - 4 * w * w) + sd * 0.004))
        fs = [(sd * n * m + i * m + j, sd * n * m + i * m + j + 1, sd * n * m + (i + 1) * m + j + 1, sd * n * m + (i + 1) * m + j) for sd in (0, 1) for i in range(n - 1) for j in range(m - 1)]; k.add(vs, fs, "ALU", smooth=True)
# ── a bridge. Local: y along it from 0, x from the glass face (0, outward is -x) into the corridor, z up from the floor ──
BW = 2.15
def outf(k, y, z, x=0.0): k.T = Matrix.Translation((x, y, z)) @ Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0))).to_4x4(); return k       # local z points out of the glass face
def rivet(k, x, y, z=0.0, r=0.0125): T = k.T; k.T = T @ Matrix.Translation((x, y, z)); k.lathe([(0, r), (r * 0.45, r * 0.9), (r * 0.75, r * 0.55), (r * 0.85, r * 0.15)], "STEEL", 10); k.T = T
def quad(k, p, mat): k.add(p, [(0, 1, 2, 3)], mat)
def bulkhead(k, sec):
    """A cast bulkhead lamp hanging under a beam: local z points the way it shines. Body, glass with its element, wire guard."""
    k.lathe([(-0.05, 0.070), (-0.045, 0.100), (0.0, 0.112), (0.018, 0.112), (0.024, 0.104), (0.024, 0.088)], "TRIM", 32)
    k.lathe([(0.020, 0.086), (0.060, 0.083), (0.100, 0.066), (0.122, 0.036), (0.128, 0.004)], "LGLASS", 28); k.lathe([(0.024, 0.030), (0.040, 0.046), (0.072, 0.048), (0.092, 0.030), (0.098, 0.005)], "BULB%d" % sec, 20)
    for i in range(4):
        a = math.pi * i / 4; k.tube([(0.100 * math.cos(a), 0.100 * math.sin(a), 0.015), (0.098 * math.cos(a), 0.098 * math.sin(a), 0.070), (0.066 * math.cos(a), 0.066 * math.sin(a), 0.124), (0, 0, 0.143), (-0.066 * math.cos(a), -0.066 * math.sin(a), 0.124), (-0.098 * math.cos(a), -0.098 * math.sin(a), 0.070), (-0.100 * math.cos(a), -0.100 * math.sin(a), 0.015)], 0.0045, "WIRE", 6)
    k.tube([(0.098 * math.cos(q), 0.098 * math.sin(q), 0.068) for q in [2 * math.pi * j / 32 for j in range(33)]], 0.0045, "WIRE", 6, cr=False)
def lamp_pos(y): return (0.62, y, HT - 0.13)
def bridge(name, n, bay, sec0, glass, M):
    k = Kit(); L = n * bay; rr = random.Random(sec0 + 3)
    for x0, sg in ((0.0, 1), (BW, -1)):                                                                # chords: riveted plate girders, near side and far side
        for z0, z1 in ((-0.42, 0.06), (HT, HT + 0.30)):
            a, b_ = sorted((x0 + sg * 0.02, x0 + sg * 0.035)); k.box(a, b_, 0, L, z0, z1, "STEEL", 0.002)
            for z in (z0, z1 - 0.016): a, b_ = sorted((x0 - sg * 0.055, x0 + sg * 0.10)); k.box(a, b_, 0, L, z, z + 0.016, "STEEL", 0.003)
            if sg > 0:
                for z in (z0 + 0.016, z1 - 0.016 - 0.075): k.box(0.008, 0.020, 0, L, z, z + 0.075, "STEEL", 0.002)      # the angles that hold web and flange together
                for i in range(int(L / 0.16)):
                    for z in (z0 + 0.056, z1 - 0.056): outf(k, 0.08 + i * 0.16, z, 0.008); rivet(k, 0, 0)
                k.at()
    k.box(0.04, BW - 0.03, 0, L, 0.0, 0.045, "FLOORP"); k.box(-0.16, BW + 0.16, -0.1, L, HT + 0.33, HT + 0.37, "SILL", 0.004); k.box(-0.20, -0.16, -0.1, L, HT + 0.27, HT + 0.38, "TRIM", 0.006); k.box(-0.24, -0.20, -0.1, L, HT + 0.27, HT + 0.33, "TRIM", 0.004)   # floor, roof sheet, gutter
    k.box(0.05, BW - 0.03, 0, L, HT + 0.02, HT + 0.05, "SILL"); k.box(BW - 0.045, BW - 0.03, 0, L, 0.045, HT, "INW")
    for i in range(n + 1):
        y = i * bay; yc = min(max(y, 0.07), L - 0.07)
        for z in (-0.34, HT + 0.05): k.box(0.03, BW - 0.03, yc - 0.05, yc + 0.05, z, z + (0.30 if z < 0 else 0.20), "STEEL", 0.003)
        for a in ((-0.052, -0.040, 0.075), (-0.040, 0.050, 0.008), (0.045, 0.057, 0.075)): k.box(a[0], a[1], yc - a[2], yc + a[2], 0.05, HT, "STEEL", 0.002)                 # posts, H section
        k.box(BW - 0.11, BW - 0.045, yc - 0.06, yc + 0.06, 0.05, HT, "STEEL", 0.003)
        for z, up in ((0.06, 1), (HT, -1)):                                                            # gusset plates
            outf(k, yc, z, -0.053); pr = [(-0.24, -0.17 * up), (0.24, -0.17 * up), (0.24, 0.10 * up), (0.10, 0.30 * up), (-0.10, 0.30 * up), (-0.24, 0.10 * up)]
            k.add([(u, v, q) for q in (0, 0.011) for u, v in pr], [(0, 1, 2, 3, 4, 5), (6, 7, 8, 9, 10, 11)] + [(j, (j + 1) % 6, 6 + (j + 1) % 6, 6 + j) for j in range(6)], "STEEL")
            for u, v in ((-0.19, -0.11), (-0.065, -0.11), (0.065, -0.11), (0.19, -0.11), (-0.19, 0.045), (0.19, 0.045), (-0.045, 0.10), (0.045, 0.10), (-0.045, 0.22), (0.045, 0.22)): rivet(k, u, v * up, 0.011, 0.0145)
        k.at()
        if i == n: break
        a, b_ = y + 0.075, y + bay - 0.075; ym = y + bay / 2
        p, q = (a + 0.10, b_ - 0.10) if i % 2 else (b_ - 0.10, a + 0.10); d = Vector((0, q - p, HT - 0.36 - 0.36)).normalized(); t = Vector((0, -d.z, d.y))         # one raking brace a bay, riveted to the gussets
        k.angle((-0.066, p, 0.24), (-0.066, q, HT - 0.20), t, (-1, 0, 0), 0.070, 0.008, "BRACE")
        # the lower sheet, pressed in two fields, with its screws
        k.box(0.0, 0.022, a, b_, 0.06, GZ0 - 0.03, "SILL", 0.003)
        for c, e in ((a + 0.05, ym - 0.05), (ym + 0.05, b_ - 0.05)): k.box(-0.016, 0.004, c, e, 0.14, GZ0 - 0.11, "SILL", 0.014)
        # glazing bars, putty beads and panes
        for c, e, w in ((a, a + 0.03, 0), (ym - 0.022, ym + 0.022, 1), (b_ - 0.03, b_, 0)): k.box(-0.020, 0.030, c, e, GZ0 - 0.03, GZ1 + 0.05, "STEEL", 0.003)
        for c, e in ((GZ0 - 0.04, GZ0), (GZT - 0.022, GZT + 0.022), (GZ1, GZ1 + 0.05)): k.box(-0.024, 0.030, a, b_, c, e, "STEEL", 0.003)
        k.box(-0.052, 0.0, a, b_, GZ0 - 0.045, GZ0 - 0.033, "STEEL", 0.002)
        for c, e in ((y, ym), (ym, y + bay)):
            for z0, z1 in ((GZ0, GZT), (GZT, GZ1)): quad(k, [(0.006, c, z0), (0.006, e, z0), (0.006, e, z1), (0.006, c, z1)], glass)
        # inner wall: panel joints, ribs
        k.box(BW - 0.055, BW - 0.045, ym - 0.03, ym + 0.03, 0.045, HT, "INW", 0.002)
    # cable ladders on edge along the inner wall, cables clamped to them
    XL = BW - 0.17; runs = []
    for z0, hs in ((0.56, (0.060, 0.155, 0.235, 0.320, 0.405, 0.490)), (1.27, (0.060, 0.150, 0.245, 0.330, 0.420, 0.500))):
        for z in (z0, z0 + 0.56): k.box(XL - 0.02, XL + 0.055, 0, L, z - 0.012, z + 0.012, "GALV", 0.003); k.box(XL - 0.02, XL - 0.012, 0, L, z - 0.030, z + 0.030, "GALV", 0.002)
        for i in range(int(L / 0.33)): y = 0.1 + i * 0.33; k.box(XL + 0.005, XL + 0.035, y - 0.014, y + 0.014, z0, z0 + 0.56, "GALV", 0.002)
        for i in range(2 * n): k.box(XL + 0.05, BW - 0.04, i * bay / 2 + 0.3, i * bay / 2 + 0.36, z0 + 0.02, z0 + 0.54, "GALV", 0.003)
        for h in hs: runs.append((z0 + h, rr.choice((0.030, 0.034, 0.038, 0.026)), rr.choice(("CABLE", "CABLE", "CABLE2", "CABLE3", "CABLE", "CABLE4"))))
    st = bay / 2; ny = int(L / (st / 2))
    for z, r, c in runs:
        x = XL + 0.002 - r; k.tube([(x - (0.014 * rr.random() if j % 2 else 0), -0.1 + j * (L + 0.2) / ny, z - (0.004 + 0.012 * rr.random() if j % 2 else 0)) for j in range(ny + 1)], r, c, 12, step=0.2)
        for j in range(0, ny + 1, 2): y = -0.1 + j * (L + 0.2) / ny; k.box(x - r - 0.008, XL + 0.01, y - 0.018, y + 0.018, z - r - 0.008, z + r + 0.008, "BLACK" if c != "CABLE" else "ZINC", 0.006)
    # the overhead ladder, hung from rods, heaped with fibre ducts and power cable; drops from it to the wall
    OX0, OX1, OZ = 1.42, 1.90, 2.30
    for x in (OX0, OX1): k.box(x - 0.012, x + 0.012, 0, L, OZ - 0.055, OZ + 0.055, "GALV", 0.003); k.box(x - 0.022, x + 0.022, 0, L, OZ - 0.058, OZ - 0.050, "GALV", 0.002)
    for i in range(int(L / 0.33)): y = 0.2 + i * 0.33; k.box(OX0, OX1, y - 0.016, y + 0.016, OZ - 0.045, OZ - 0.018, "GALV", 0.002)
    for i in range(n):
        y = i * bay + 0.55; k.box(OX0 - 0.06, OX1 + 0.06, y - 0.02, y + 0.02, OZ - 0.105, OZ - 0.062, "ZINC", 0.003)
        for x in (OX0 - 0.045, OX1 + 0.045): k.tube([(x, y, OZ - 0.13), (x, y, HT + 0.03)], 0.006, "ZINC", 8, cr=False); k.at(x, y, OZ - 0.135); k.hexa(0, 0, 0, "ZINC", 0.012, 0.010, 0.2, stud=0); k.at()
    for layer, m_ in ((0, 8), (1, 6), (2, 4)):
        for i in range(m_):
            r = rr.uniform(0.024, 0.033); x0 = OX0 + 0.055 + (i + 0.5 * (layer % 2)) * 0.058 + layer * 0.01; z0 = OZ + 0.012 + layer * 0.052; c = rr.choice(("CABLE", "CABLE2", "CABLE", "CABLE3", "CABLE", "CABLE4"))
            k.tube([(x0 + rr.uniform(-.014, .014), -0.1 + j * (L + 0.2) / (2 * n), z0 + rr.uniform(-.004, .018)) for j in range(2 * n + 1)], r, c, 10, step=0.25)
    for i in range(0, n, 2):
        y = i * bay + 1.25
        for j, c in enumerate(("CABLE", "CABLE2", "CABLE", "CABLE3")[:3 + (i // 2) % 2]):
            yy = y + j * 0.072; k.tube([(OX0 + 0.12, yy - 0.42, OZ + 0.15), (OX0 + 0.01, yy - 0.20, OZ + 0.16), (OX0 - 0.065, yy - 0.05, OZ + 0.05), (OX0 - 0.04, yy, OZ - 0.16), (XL - 0.16, yy + 0.07, OZ - 0.42), (XL - 0.10, yy + 0.14, 1.70), (XL - 0.090, yy + 0.30, 1.51), (XL - 0.080, yy + 0.62, 1.36 + 0.045 * j), (XL - 0.070, yy + 1.0, 1.345 + 0.045 * j)], 0.022, c, 12, step=0.06)
    # lamps with their conduit, on sensors: one to a section of two bays; junction boxes; a hand rail inside
    for s_ in range(n // 2 if n > 4 else n):
        y = (2 * s_ + 1) * bay + 0.0 if n > 4 else (s_ + 0.5) * bay; x, _y, z = lamp_pos(y); k.box(x - 0.05, x + 0.05, y - 0.3, y + 0.3, HT - 0.06, HT + 0.02, "STEEL", 0.003); k.at(x, y, HT - 0.085 - 0.02, rx=math.pi); bulkhead(k, sec0 + s_)
        k.at(); k.box(x - 0.05, x + 0.05, y + 0.20, y + 0.32, HT - 0.12, HT - 0.05, "GALV", 0.006)
    k.tube([(0.62, 0, HT - 0.015), (0.62, L, HT - 0.015)], 0.013, "GALV", 10, cr=False)
    for i in range(n): k.box(0.060, 0.10, i * bay + 0.45, i * bay + 0.49, 0.9, 0.98, "ZINC", 0.003)
    k.tube([(0.10, 0.1, 0.95), (0.10, L - 0.1, 0.95)], 0.019, "GALV", 12, cr=False)
    # pipes and a tray slung under the floor
    for x, r, m_ in ((0.45, 0.085, "STEELPIPE"), (0.75, 0.11, "GALV"), (1.05, 0.06, "STEELPIPE")): k.at(x, 0, -0.60, rx=-math.pi / 2); k.lathe([(0, r), (L, r)], m_, 24); [k.lathe([(q, r), (q, r + 0.018), (q + 0.035, r + 0.018), (q + 0.035, r)], m_, 24, cap=False) for q in [1.0 + 3.0 * j for j in range(int(L / 3))]]; k.at()
    for i in range(n): y = i * bay + bay / 2; k.box(0.25, 1.3, y - 0.025, y + 0.025, -0.76, -0.72, "STEEL", 0.003); [k.tube([(x, y, -0.74), (x, y, -0.35)], 0.008, "ZINC", 6, cr=False) for x in (0.28, 1.27)]
    extra(k, name, L); o = k.obj(name); o.matrix_world = M; return o
def extra(k, name, L):
    if name == "bridge2":                                                                              # collars where it meets the walls
        for y in (-0.05, L - 0.15): k.box(-0.16, BW + 0.16, y, y + 0.20, -0.55, HT + 0.50, "TRIM", 0.01)
        return
    # the movement joint at the wall of building A: a steel collar and rubber bellows
    k.box(-0.13, BW + 0.2, -0.30, -0.02, -0.55, HT + 0.46, "RUBB", 0.02)
    for i in range(3): k.box(-0.16, BW + 0.2, -0.28 + i * 0.09, -0.235 + i * 0.09, -0.58, HT + 0.49, "RUBB", 0.018)
    k.box(-0.22, BW + 0.3, -0.44, -0.30, -0.66, HT + 0.58, "STEEL", 0.006)
    for i in range(19): outf(k, -0.37, -0.58 + i * 0.205, -0.22); k.hexa(0, 0, 0, "ZINC", 0.016, 0.012, 0.3 * i, stud=0.010)
    k.at()
    # the junction box on the lower sheet, an armoured cable coming up into it through the brass gland
    y, z = 0.98, 0.10; k.box(-0.20, -0.02, y - 0.20, y + 0.20, z, z + 0.46, "BOX", 0.012); k.box(-0.222, -0.20, y - 0.185, y + 0.185, z + 0.015, z + 0.445, "BOX", 0.008)
    for a in (-0.155, 0.155):
        for c in (0.05, 0.41): outf(k, y + a, z + c, -0.222); k.lathe([(0, 0.014), (0.006, 0.014), (0.009, 0.010)], "ZINC", 16)
    k.at(-0.11, y + 0.06, z, rx=math.pi); k.lathe([(0.0, 0.052), (0.010, 0.056), (0.014, 0.056)], "BRASS", 40); k.lathe([(0.014, 0.066), (0.016, 0.069), (0.058, 0.069), (0.062, 0.065)], "BRASS", 6, smooth=False); k.lathe([(0.062, 0.050), (0.074, 0.050)], "BRASS", 40); k.lathe([(0.074, 0.060), (0.076, 0.063), (0.120, 0.063), (0.124, 0.058)], "BRASS", 6, smooth=False); k.lathe([(0.124, 0.050), (0.150, 0.046), (0.156, 0.040)], "BRASS", 40); k.at()
    k.tube([(-0.11, y + 0.06, z - 0.12), (-0.11, y + 0.06, z - 0.40), (-0.10, y + 0.05, z - 0.62), (0.05, y - 0.05, z - 0.78), (0.3, y - 0.5, z - 0.86)], 0.036, "CABLE", 20, step=0.03)
    k.at(-0.11, y - 0.09, z, rx=math.pi); k.lathe([(0, 0.040), (0.03, 0.040), (0.032, 0.030), (0.07, 0.030)], "BLACK", 20); k.at(); k.tube([(-0.11, y - 0.09, z - 0.05), (-0.11, y - 0.09, z - 0.45), (-0.02, y - 0.12, z - 0.70), (0.2, y - 0.5, z - 0.80)], 0.022, "CABLE2", 14, step=0.03)
    k.box(-0.075, -0.055, y - 0.14, y + 0.11, -0.22, -0.18, "GALV", 0.003)
    # a trestle that carries the bridge halfway
    for y in (12.0,):
        for x in (0.15, BW - 0.15): k.box(x - 0.15, x + 0.15, y - 0.012, y + 0.012, -Z0, -0.42, "STEEL"); [k.box(x - 0.15, x + 0.15, y + q - 0.01, y + q + 0.01, -Z0, -0.42, "STEEL") for q in (-0.15, 0.15)]
        for z in (-0.9, -3.2, -5.6): k.box(0, BW, y - 0.08, y + 0.08, z, z + 0.16, "STEEL")
        for a, b_ in ((-3.2, -0.9), (-5.6, -3.2)): k.bar((0.15, y, a), (BW - 0.15, y, b_), 0.09, "STEEL"); k.bar((BW - 0.15, y, a), (0.15, y, b_), 0.09, "STEEL")
    # building A: its long wall beside the lens, in the bridge's own frame
    X = -0.10; ya, yb = -9.0, -0.44; k.box(X, 14, ya, yb, -Z0, 6.2, "DARK"); k.box(X + 0.1, 14, ya, yb + 0.02, -Z0, 6.2, "WALLA")
    k.T = Matrix(((-1, 0, 0, X), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))); ribs(k, ya, yb - 0.10, -1.0, 6.2, "WALLA", 0.24, 0.032); k.box(-0.1, 0.07, yb - 0.13, yb + 0.03, -Z0, 6.25, "TRIM", 0.006); k.box(-0.1, 0.10, ya, yb + 0.03, -1.12, -1.0, "TRIM", 0.006)
    for i in range(36): z = -0.9 + i * 0.2; k.T = Matrix(((0, 0, -1, X - 0.07), (-1, 0, 0, yb - 0.05), (0, 1, 0, z), (0, 0, 0, 1))); k.hexa(0, 0, 0, "ZINC", 0.010, 0.006, i, stud=0)
    k.at(); k.tube([(X - 0.11, yb - 0.42, -3), (X - 0.11, yb - 0.42, 6)], 0.045, "GALV", 20, cr=False); [k.box(X - 0.17, X, yb - 0.49, yb - 0.35, z, z + 0.05, "ZINC", 0.004) for z in (-0.4, 0.9, 2.2, 3.5)]
    for d in (0.58, 0.66): k.tube([(X - 0.06, yb - d, -3), (X - 0.06, yb - d, 6)], 0.018, "CABLE", 10, cr=False)
# ── walls. Local: x outward from the wall, y along it, z up ──────────────────
def ribs(k, y0, y1, z0, z1, mat, pitch=0.6, dp=0.05):
    n = max(1, round((y1 - y0) / pitch)); p = (y1 - y0) / n; pr = []
    for i in range(n): b_ = y0 + i * p; pr += [(b_, 0.0), (b_ + 0.50 * p, 0.0), (b_ + 0.60 * p, dp), (b_ + 0.90 * p, dp)]
    pr.append((y1, 0.0)); m = len(pr); k.add([(x, y, z) for z in (z0, z1) for y, x in pr], [(i, i + 1, m + i + 1, m + i) for i in range(m - 1)], mat)
def louvre(k, y0, y1, z0, z1, pitch=0.26, parts=1):
    k.box(0.01, 0.065, y0, y1, z0, z1, "DARK", 0.0); n = int((z1 - z0) / pitch)
    for i in range(n): z = z0 + (i + 0.5) * (z1 - z0) / n; h = pitch * 0.34; k.add([(0.07, y0, z + h), (0.20, y0, z - h), (0.20, y1, z - h), (0.07, y1, z + h), (0.07, y0, z + h - 0.03), (0.20, y0, z - h - 0.03), (0.20, y1, z - h - 0.03), (0.07, y1, z + h - 0.03)], [(0, 1, 2, 3), (4, 5, 6, 7), (1, 2, 6, 5), (0, 1, 5, 4), (2, 3, 7, 6)], "LOUV")
    for a, b_ in ((y0 - 0.10, y0), (y1, y1 + 0.10)): k.box(0, 0.24, a, b_, z0 - 0.1, z1 + 0.1, "TRIM", 0.006)
    for a, b_ in ((z0 - 0.12, z0), (z1, z1 + 0.10)): k.box(0, 0.26, y0 - 0.1, y1 + 0.1, a, b_, "TRIM", 0.006)
    for i in range(1, parts): y = y0 + (y1 - y0) * i / parts; k.box(0, 0.23, y - 0.05, y + 0.05, z0, z1, "TRIM", 0.004)
def wall(k, L, H_, mat, foot=1.0, joint=3.0, mid=(5.2,)):
    """Ribbed sheet on a concrete foot, with cover strips, seams, a parapet cap, rainwater pipes."""
    k.box(-0.3, 0.10, 0, L, 0, foot, "CONC", 0.02); zs = [foot] + list(mid) + [H_]
    for a, b_ in zip(zs, zs[1:]): ribs(k, 0, L, a + 0.05, b_ - 0.03, mat)
    for z in zs[1:-1]: k.box(-0.05, 0.085, 0, L, z - 0.05, z + 0.07, "TRIM", 0.005)
    k.box(-0.4, 0.15, 0, L, H_ - 0.05, H_ + 0.28, "TRIM", 0.01); k.box(-0.45, 0.19, 0, L, H_ + 0.28, H_ + 0.33, "GALV", 0.006)
    for i in range(int(L / joint) + 1): y = min(i * joint, L - 0.08); k.box(-0.02, 0.09, y - 0.07, y + 0.07, foot, H_ - 0.05, "TRIM", 0.005)
    for y in [joint * 1.5 + 2 * joint * i for i in range(int(L / joint / 2))]:
        k.tube([(0.17, y, 0.3), (0.17, y, H_ - 0.5)], 0.06, "GALV", 14, cr=False); k.box(0.02, 0.32, y - 0.16, y + 0.16, H_ - 0.62, H_ - 0.25, "GALV", 0.02); [k.box(0, 0.24, y - 0.08, y + 0.08, z, z + 0.05, "ZINC", 0.003) for z in (1.6, 3.6, 5.6, 7.6, H_ - 1.2)]
def roll_door(k, y0, y1, z1):
    k.box(0.02, 0.125, y0, y1, 0, z1, "DOOR", 0.0); n = int(z1 / 0.2)
    for i in range(n): k.box(0.12, 0.145, y0 + 0.05, y1 - 0.05, i * 0.2 + 0.02, i * 0.2 + 0.16, "DOOR", 0.012)
    for a, b_ in ((y0 - 0.16, y0), (y1, y1 + 0.16)): k.box(0, 0.22, a, b_, 0, z1 + 0.2, "TRIM", 0.008)
    k.box(0, 0.42, y0 - 0.16, y1 + 0.16, z1, z1 + 0.42, "TRIM", 0.02)
    for y in (y0 - 0.3, y1 + 0.3): k.at2(0.5, y); k.lathe([(0, 0.09), (0.95, 0.09), (1.0, 0.06)], "SKID", 20); k.back()
def door(k, y0, z=0.0):
    k.box(0.02, 0.125, y0, y0 + 1.0, z + 0.05, z + 2.1, "DOOR", 0.006); [k.box(0, 0.18, a, b_, z, z + 2.2, "TRIM", 0.005) for a, b_ in ((y0 - 0.09, y0), (y0 + 1.0, y0 + 1.09))]; k.box(0, 0.18, y0 - 0.09, y0 + 1.09, z + 2.1, z + 2.22, "TRIM", 0.005); k.box(0.12, 0.17, y0 + 0.82, y0 + 0.90, z + 0.95, z + 1.15, "ZINC", 0.004); k.box(0, 0.75, y0 - 0.25, y0 + 1.25, z + 2.45, z + 2.50, "TRIM", 0.006); k.box(0.10, 0.26, y0 + 0.35, y0 + 0.65, z + 2.33, z + 2.44, "COOL", 0.01)
def window(k, y0, y1, z0, z1, mat="WINW"):
    k.box(0.02, 0.075, y0, y1, z0, z1, mat, 0.0)
    for a, b_, c, e in ((y0 - .07, y0, z0, z1), (y1, y1 + .07, z0, z1), (y0 - .07, y1 + .07, z0 - .07, z0), (y0 - .07, y1 + .07, z1, z1 + .07), ((y0 + y1) / 2 - .03, (y0 + y1) / 2 + .03, z0, z1)): k.box(0, 0.12, a, b_, c, e, "TRIM", 0.004)
def frame_of(org, out, along): o, a = Vector(out), Vector(along); return Matrix.Translation(org) @ Matrix((o, a, (0, 0, 1))).transposed().to_4x4()
class WKit(Kit):
    """A kit whose home frame is a wall, not the world."""
    def on(s, M): s.home = M; s.T = M; return s
    def at2(s, x, y, z=0.0): s.T = s.home @ Matrix.Translation((x, y, z))
    def back(s): s.T = s.home
# ── the site ─────────────────────────────────────────────────────────────────
HEAD = math.radians(8.0)
M1 = Matrix.Translation((2.60, 5.60, Z0)) @ Matrix.Rotation(HEAD, 4, 'Z')
BX, BY, HB = -3.6, 33.4, 11.0                      # building B: its front left corner, its height
CX, CY, HC = -11.7, 26.0, 9.8                      # building C: its front right corner
M2 = Matrix.Translation((BX - 0.02, BY + 0.9, Z0)) @ Matrix.Rotation(math.pi / 2, 4, 'Z')
bridge("bridge1", N1, BAY1, 0, "GLASS1", M1); bridge("bridge2", N2, BAY2, 7, "GLASS2", M2)
k = WKit(); k.on(Matrix.Identity(4)); k.box(BX + 0.2, 26, BY + 0.2, 60, 0, HB - 0.1, "TRIM"); k.box(-34, CX - 0.2, CY + 0.2, 52, 0, HC - 0.1, "TRIM")
k.on(frame_of((BX, BY, 0), (0, -1, 0), (1, 0, 0))); wall(k, 26, HB, "WALLB", joint=3.2); louvre(k, 0.5, 2.7, 6.1, 9.9); louvre(k, 6.9, 15.7, 6.9, 10.2, parts=4); roll_door(k, 3.6, 6.1, 3.2); door(k, 1.1); window(k, 3.9, 5.7, 9.1, 10.1, "WINB"); window(k, 17, 19, 8.6, 9.8)
k.on(frame_of((BX, 60, 0), (-1, 0, 0), (0, -1, 0))); wall(k, 60 - BY, HB, "WALLB", joint=3.2)
k.on(frame_of((-34, CY, 0), (0, -1, 0), (1, 0, 0))); wall(k, CX + 34, HC, "WALLC", joint=3.0); louvre(k, 18.4, 21.8, 5.6, 9.0, parts=2); louvre(k, 11.8, 17.5, 5.6, 9.0, parts=3); roll_door(k, 18.9, 21.4, 3.4)
k.on(frame_of((CX, CY, 0), (1, 0, 0), (0, 1, 0))); wall(k, 26, HC, "WALLC", joint=3.0); louvre(k, 0.7, 3.9, 5.7, 8.9, parts=2); louvre(k, 5.1, 7.0, 5.7, 8.9); roll_door(k, 3.2, 5.8, 3.2); door(k, 1.2); louvre(k, 12.8, 17.6, 5.7, 8.9, parts=2)
k.on(Matrix.Identity(4)); k.at2(0, 0)
# roof edges: a hand rail, ducts, a stair head, extract cowls
def rail(k, p, q, h=1.1, z=0.0):
    p, q = Vector(p), Vector(q); n = max(1, round((q - p).length / 1.5))
    for i in range(n + 1): a = p.lerp(q, i / n); k.tube([a, a + Vector((0, 0, h))], 0.024, "GALV", 8, cr=False)
    for dz in (h, h * 0.52): k.tube([p + Vector((0, 0, dz)), q + Vector((0, 0, dz))], 0.022, "GALV", 8, cr=False)
rail(k, (BX + 0.2, BY + 0.15, HB + 0.33), (22, BY + 0.15, HB + 0.33)); rail(k, (BX + 0.2, BY + 0.15, HB + 0.33), (BX + 0.2, 58, HB + 0.33)); rail(k, (-33, CY + 0.15, HC + 0.33), (CX - 0.2, CY + 0.15, HC + 0.33)); rail(k, (CX - 0.2, CY + 0.15, HC + 0.33), (CX - 0.2, 50, HC + 0.33))
for x, y, z in ((11.5, 40, HB), (-20.5, 36, HC)):
    k.box(x, x + 3.4, y, y + 4, z, z + 3.0, "GEN", 0.02); k.box(x - 0.1, x + 3.5, y - 0.1, y + 4.1, z + 3.0, z + 3.15, "TRIM", 0.01)
    for i in range(5): k.box(x + 0.3 + i * 0.62, x + 0.36 + i * 0.62, y - 0.04, y, z + 0.1, z + 2.9, "TRIM", 0.004)
for x, y, z in ((BX + 1.6, 42, HB), (BX + 4.4, 42.5, HB), (-13.6, 41.5, HC), (-13.4, 44.4, HC)):
    k.at2(x, y, z); k.lathe([(0, 0.55), (1.5, 0.55), (1.52, 0.72), (1.60, 0.74), (1.9, 0.74), (2.1, 0.55), (2.15, 0.1)], "GALV", 32, smooth=False); k.back()
for z_, r in ((0.55, 0.20), (1.05, 0.16)): k.tube([(BX + 0.9, BY + 1.6, HB + z_), (20, BY + 1.6, HB + z_)], r, "GALV", 18, cr=False)
k.obj("buildings")
CS = 1.28; cooler_k = Kit(); cooler(cooler_k); hero = cooler_k.obj("cooler"); k = Kit(); blades(k); fan0 = k.obj("fan"); FANS = []; VAPS = []
COOL_AT = [(BX + 1.0, BY + 1.0, HB + 0.35, 'F', 6), (BX + 4.5, BY + 1.0, HB + 0.35, 'F', 5), (BX + 8.0, BY + 1.0, HB + 0.35, 'F', 7), (BX + 11.5, BY + 1.0, HB + 0.35, 'F', 6), (BX + 15.0, BY + 1.0, HB + 0.35, 'F', 5), (-15.6, CY + 1.2, HC + 0.35, 'F', 6), (-19.2, CY + 1.2, HC + 0.35, 'F', 5), (CX - 0.9, CY + 5.0, HC + 0.35, 'S', 7), (CX - 0.9, CY + 9.2, HC + 0.35, 'S', 6)]
for i, (x, y, z, way, turns) in enumerate(COOL_AT):
    o = hero if i == 0 else bpy.data.objects.new("cooler%d" % i, hero.data); g = fan0 if i == 0 else bpy.data.objects.new("fan%d" % i, fan0.data)
    if i: sc.collection.objects.link(o); sc.collection.objects.link(g)
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(-math.pi / 2 if way == 'F' else 0.0, 4, 'Z') @ Matrix.Scale(CS, 4); o.matrix_world = M; FANS.append((g, M, turns, 0.7 * i))
# standby generators in steel housings, each with a silencer and a tall exhaust stack
k = Kit()
def genset(k, gx, gy, top=7.4):
    x0, x1 = gx, gx + 2.4; k.box(x0 - 0.2, x1 + 0.2, gy - 0.2, gy + 6.0, 0, 0.25, "CONC", 0.02); k.box(x0, x1, gy, gy + 5.8, 0.25, 2.95, "GEN", 0.02); k.box(x0 - 0.05, x1 + 0.05, gy - 0.05, gy + 5.85, 2.95, 3.03, "TRIM", 0.01)
    for i in range(10): k.box(x0 + 0.25, x1 - 0.25, gy - 0.10, gy, 0.65 + i * 0.21, 0.74 + i * 0.21, "TRIM", 0.004)
    for a in (x0 + 0.15, x1 - 0.25): k.box(a, a + 0.10, gy - 0.12, gy, 0.5, 2.85, "TRIM", 0.006)
    for sx in (x0 - 0.04, x1):
        for y in (0.3, 1.5, 2.7, 3.9): k.box(sx, sx + 0.04, gy + y, gy + y + 1.05, 0.45, 2.75, "GEN", 0.012); k.box(sx - 0.02, sx + 0.06, gy + y + 0.9, gy + y + 0.96, 1.4, 1.7, "ZINC", 0.004)
    k.at(gx + 1.2, gy + 1.0, 3.55, rx=-math.pi / 2); k.lathe([(0, 0.14), (0.05, 0.33), (2.9, 0.33), (2.95, 0.14)], "STEELPIPE", 32); [k.lathe([(q, 0.33), (q, 0.35), (q + 0.06, 0.35), (q + 0.06, 0.33)], "ZINC", 32, cap=False) for q in (0.7, 1.45, 2.2)]; k.at()
    for y in (1.5, 3.2): k.box(gx + 0.85, gx + 1.55, gy + y, gy + y + 0.1, 3.03, 3.3, "SKID")
    k.tube([(gx + 1.2, gy + 1.05, 3.55), (gx + 1.2, gy + 0.7, 3.6), (gx + 1.2, gy + 0.55, 3.95), (gx + 1.2, gy + 0.55, top)], 0.15, "STEELPIPE", 24); k.at(gx + 1.2, gy + 0.55, top, rx=-0.5); k.lathe([(0, 0.15), (0.03, 0.19), (0.07, 0.19)], "STEELPIPE", 24); k.at()
    for z in [q for q in (4.6, 5.8, 6.8) if q < top - 0.3]: k.at(gx + 1.2, gy + 0.55, z); k.lathe([(0, 0.152), (0, 0.172), (0.05, 0.172), (0.05, 0.152)], "ZINC", 24, cap=False); k.at()
genset(k, -8.6, 41.0, 8.6); genset(k, -11.4, 41.0, 8.6); genset(k, -6.0, 43.5, 9.4); k.obj("generators")
# the yard: kerbs, bollards, a pipe run on sleepers, a far fence with trees, low ridge
k = Kit()
for i in range(7): k.box(-11.6, 6.0, 15.0 + i * 3.0, 15.05 + i * 3.0, 0, 0.004, "DARK", 0.0)          # slab joints, a drain with its grating
for x in (-8.6, -5.4, -2.2, 1.0): k.box(x, x + 0.05, 14, 33.4, 0, 0.004, "DARK", 0.0)
k.box(-7.35, -6.75, 24.9, 25.5, 0, 0.012, "GALV", 0.004); [k.box(-7.28 + i * 0.1, -7.22 + i * 0.1, 24.97, 25.43, 0.012, 0.016, "DARK", 0.0) for i in range(5)]
k.at(); k.box(-11.5, -4.0, 32.2, 32.5, 0, 0.14, "CONC", 0.02)
for x in (-9.2, -7.9, -5.2): k.at(x, 24.6, 0); k.lathe([(0, 0.085), (0.95, 0.085), (1.0, 0.05)], "SKID", 20); k.at()
for x, r in ((-10.6, 0.14), (-10.15, 0.14), (-9.75, 0.09)): k.tube([(x, 20, 0.55), (x, 60, 0.55)], r, "STEELPIPE", 16, cr=False)
for i in range(16): k.box(-10.9, -9.5, 20 + 2.5 * i, 20.2 + 2.5 * i, 0, 0.42, "CONC", 0.02)
FNC = 72.0
for i in range(30): x = -46 + i * 2.5; k.bar((x, FNC, 0), (x, FNC, 3.1), 0.08, "YPOST")
for z in (0.1, 1.1, 2.1, 3.0): k.box(-46, 30, FNC - 0.02, FNC + 0.02, z, z + 0.06, "YPOST", 0.002)
for i in range(170): x = -70 + i * 0.75 + R.uniform(-.6, .6); d = R.uniform(95, 150); r = R.uniform(2.5, 5); k.at(x, d, 0); k.lathe([(0, r * .8), (r * 0.5, r), (r * 1.1, r * 0.8), (r * 1.5, r * 0.3)], "TREE", 9, smooth=True)
k.at(); k.box(-400, 400, 160, 900, -0.3, 6.5, "TREE", 0.0); k.obj("edge")
me = bpy.data.meshes.new("ground"); me.from_pydata([(-80, -20, 0), (80, -20, 0), (80, 160, 0), (-80, 160, 0)], [], [(0, 1, 2, 3)]); me.materials.append(MATS["GROUND"]); go = bpy.data.objects.new("ground", me); sc.collection.objects.link(go)
# ── vapour sheets above the coolers, turned to the lens ──────────────────────
def sheet(name, at, w, h, mat):
    me = bpy.data.meshes.new(name); me.from_pydata([(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(name="UVMap")
    for l, q in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))): l.uv = q
    me.materials.append(mat); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = at; d = Vector(at) - CAM0; o.rotation_euler = (0, 0, math.atan2(-d.x, d.y))
    o.visible_shadow = o.visible_diffuse = o.visible_glossy = False; return o
for i, (x, y, z, way, _t) in enumerate(COOL_AT):
    if i in (2, 4, 6): continue
    c = Vector((x + UL * CS / 2, y + 1.3, z)) if way == 'F' else Vector((x - 1.3, y + UL * CS / 2, z))
    for j, (w, h, dn) in enumerate(((3.6, 3.6, 0.50), (4.4, 4.4, 0.46))): sheet("vap%d%d" % (i, j), c + Vector((0, 0.5 * j, Z3 * CS - 0.15)), w, h, vapour("vapour%d%d" % (i, j), i * 3.1 + j * 1.7, "#7d8e99", dn))

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
WARM = (1.0, 0.70, 0.38); LPOW = 215.0; SPILL = []; SECL = []
NOSPILL = bpy.data.collections.new("not_by_spill")
for q in ("bridge1", "bridge2"): NOSPILL.objects.link(bpy.data.objects[q])
ONLYGROUND = bpy.data.collections.new("only_ground"); ONLYGROUND.objects.link(go)
for q in NOSPILL.collection_objects: q.light_linking.link_state = 'EXCLUDE'      # the bridges are lit by their own lamps only: no reflections of the spill in the panes
for s_ in range(SECS):
    M, y = (M1, (2 * s_ + 1) * BAY1) if s_ < 7 else (M2, (s_ - 7 + 0.5) * BAY2); x, y, z = lamp_pos(y); l = bpy.data.lights.new("work_lamp%d" % s_, 'POINT'); l.color = WARM; l.shadow_soft_size = 0.05; o = bpy.data.objects.new(l.name, l); sc.collection.objects.link(o); o.location = M @ Vector((x, y, z - 0.20)); SECL.append(l)
COLD = (0.66, 0.81, 1.0); DULL = (0.80, 0.90, 1.0)
area("dusk_left", DULL, 4800, 14.0, (-26, -14, 24), (-3, 33, 6))
area("dusk_near", COLD, 520, 3.0, (-1.8, 1.0, 12.5), (2.2, 9, 6.6))
for nm, M, L_, pw, ids in (("spill1", M1, N1 * BAY1, 520.0, range(7)), ("spill2", M2, N2 * BAY2, 480.0, range(7, SECS)), ("spill2_ground", M2, N2 * BAY2, 1500.0, range(7, SECS))):      # what the dirty panes scatter outward; it follows the lamps
    o = area(nm, WARM, pw, L_ * 0.92, M @ Vector((-0.30, L_ / 2, 1.7)), M @ Vector((-6.0, L_ / 2, -5.0)), sy=1.9); SPILL.append((o.data, pw, ids)); o.visible_camera = False; o.light_linking.receiver_collection = NOSPILL if nm != "spill2_ground" else ONLYGROUND
    zx = -(M.to_3x3() @ Vector((-5.7, 0, -6.7))).normalized(); xx = (M.to_3x3() @ Vector((0, 1, 0))).normalized(); o.rotation_euler = Matrix((xx, zx.cross(xx), zx)).transposed().to_euler()      # long side along the bridge
area("gland_glint", (0.95, 0.92, 0.85), 5, 0.5, (0.6, 4.6, 6.0), M1 @ Vector((-0.11, 1.04, 0.0)), spread=40)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; s = sep(N, L, D)
rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, s[2], -0.05, 1.0, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#3a4044"), (0.055, "#857c6c"), (0.11, "#687375"), (0.20, "#425662"), (0.36, "#2c414e"), (1.0, "#1d2d38")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
cl = noise(N, L, scaled(N, L, D, (1.0, 1.0, 3.4)), 3.0, 3.0, 0.52); L.new(mix(N, L, rng(N, L, cl, 0.40, 0.70, 0.0, 0.75), rp.outputs[0], lin("#26343d")), N["Background"].inputs[0]); N["Background"].inputs[1].default_value = 1.55

# ── everything that moves, as functions of the frame ─────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.1; cam.clip_end = 2000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 30; cam.dof.aperture_fstop = 1.3
YAW, PITCH = math.radians(0.0), math.radians(1.2); FOCUS = M1 @ Vector((0, 2.6, 1.2))
DIRC = Vector((-math.sin(YAW) * math.cos(PITCH), math.cos(YAW) * math.cos(PITCH), math.sin(PITCH))); AIM = CAM0 + DIRC * 24.0; SIDE = Vector((math.cos(YAW), math.sin(YAW), 0))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    loc = CAM0 + DIRC * (0.35 * push) + SIDE * (0.22 * math.sin(ph)) + Vector((0, 0, 0.05 * push)); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1)))
def fan_rot(i, f): return FANS[i][3] - 2 * math.pi * FANS[i][2] * (f - 1) / NF
BASE, UP, DOWN, T0, STEP, HOLD = 0.42, 18, 34, -70, 11, 130
def level(s_, f):
    """A lamp's brightness: a sensor brings its section up over UP frames and lets it down again over DOWN frames."""
    a = (f - 1 - (T0 + STEP * s_ + (6 if s_ > 6 else 0))) % NF; ease = lambda t: t * t * (3 - 2 * t)
    u = ease(min(a / UP, 1.0)) if a < HOLD else ease(max(0.0, 1 - (a - HOLD) / DOWN)); return BASE + (1 - BASE) * u
def values(f):
    """Every shader number that changes. All have the period NF."""
    p = 2 * math.pi * (f - 1) / NF; v = dict(rise=2 * math.pi * (((f - 1) / NF * 1) % 1.0), curl=0.45 * math.sin(p))
    for i in range(SECS): v["sec%d" % i] = level(i, f)
    return v
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); va, vb = values(1), values(NF + 1)
    print("camera |301-1| %.2e m; values %.2e; fans %s turns, %.1f deg a frame at most, blade pitch %.0f" % ((a[0] - b[0]).length, max(abs(va[q] - vb[q]) for q in va), [round((fan_rot(i, NF + 1) - fan_rot(i, 1)) / 2 / math.pi, 6) for i in range(len(FANS))], 360 * max(q[2] for q in FANS) / NF, 360 / BLADES))
    print("lamp steps: largest change a frame %.3f, lowest %.2f" % (max(abs(level(i, f + 1) - level(i, f)) for i in range(SECS) for f in range(1, NF + 1)), min(level(i, f) for i in range(SECS) for f in range(1, NF + 1)))); raise SystemExit(0)
TOF = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))); prev = None; pq = [None] * len(FANS)
for o, M, _t, _p in FANS: o.rotation_mode = 'QUATERNION'; o.location = M @ Vector((-0.035, FY, FZ)); o.scale = (CS,) * 3
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for i, (o, M, _t, _p) in enumerate(FANS):
        q = (M.to_3x3().normalized() @ TOF @ Matrix.Rotation(fan_rot(i, f), 3, 'Z')).to_quaternion()
        if pq[i]: q.make_compatible(pq[i])
        pq[i] = q.copy(); o.rotation_quaternion = q; o.keyframe_insert("rotation_quaternion", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
def place(f):
    for key, x in values(f).items():
        for n in VAL.get(key, ()): n.outputs[0].default_value = x
    for i, l in enumerate(SECL): l.energy = LPOW * level(i, f)
    for l, pw, ids in SPILL: l.energy = pw * sum(level(i, f) for i in ids) / len(ids)
    bpy.context.view_layer.update()
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'; cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.10
sc.render.use_persistent_data = False
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'FAST'
cy.max_bounces = 3; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 1; cy.transparent_max_bounces = 16
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed; cy.sample_clamp_indirect = 4.0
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
    sc.frame_set(f); place(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
