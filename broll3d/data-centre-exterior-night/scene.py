"""data-centre-exterior-night, Blender Cycles: the equipment yard beside a data centre at night, after rain, near the ground.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything that moves is a pure function of the frame number:
  - the fans turn a whole number of times a loop (hero FAN_TURNS, six blades);
  - vapour rises from the coolers: flat transparent sheets, a noise wrapped round a cylinder so that a whole rise closes;
  - drops fall into the puddles and make rings; the water trembles; the camera drifts on a closed ellipse.
Gold appears once: the brass gate valve on the nearest cooler.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check the moving values at frames 1 and 301 and stop.

Units are metres, at real size. The building's long wall is the plane x = WALL, running along y; the coolers stand in a row in
front of it with their fan sides on the plane x = FRONT, facing +x. The camera stands at the origin and looks to the left of +y.
An invented building. Everything is built here from code: no texture files, logos, labels, digits or letters.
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
FAN_TURNS, BLADES = 6, 6
FRONT, WALL, HY, UL = -5.0, -8.6, 3.55, 2.40      # fan plane, building wall, the hero's near corner, a cooler's length
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
HAZE = [v * 0.5 for v in lin("#33414a")[:3]] + [1]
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
SITES = []                                        # where drops land: (x, y, first frame, period, strength, height it falls from)
def ground():
    """Worn asphalt after rain: aggregate, darker repairs, water standing in the low places, rings where drops land."""
    m, N, L, b = new_mat("asphalt"); P = geo(N).outputs["Position"]; s = sep(N, L, P)
    agg = N.new("ShaderNodeTexVoronoi"); agg.inputs["Scale"].default_value = 85.0; L.new(P, agg.inputs["Vector"]); ag = agg.outputs["Distance"]; stone = sep(N, L, agg.outputs["Color"])[0]
    big = noise(N, L, P, 0.55, 2.0, 0.52); mid = noise(N, L, P, 3.2, 2.0, 0.6)
    low = big
    for cx, cy, rx, ry, k in POOLS:
        dx = mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', s[0], cx), rx); dy = mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', s[1], cy), ry)
        g = mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', dx, dx), mth(N, L, 'MULTIPLY', dy, dy)), -1.0)); low = mth(N, L, 'ADD', low, mth(N, L, 'MULTIPLY', g, k))
    pool = rng(N, L, mth(N, L, 'ADD', low, mth(N, L, 'MULTIPLY', mid, 0.10)), 0.590, 0.635, 0.0, 1.0)
    dry = mth(N, L, 'SUBTRACT', 1.0, pool)
    c = mix(N, L, stone, lin("#141516"), lin("#2c2d2d")); c = mix(N, L, rng(N, L, big, 0.35, 0.6, 0.5, 0.0), c, lin("#0f1011")); c = mix(N, L, mth(N, L, 'MULTIPLY', pool, 0.75), c, lin("#08090a"))
    L.new(c, b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', dry, rng(N, L, mid, 0.3, 0.7, 0.34, 0.54)), 0.025), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 0.55
    h = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', dry, ag), -0.0022)
    o = N.new("ShaderNodeCombineXYZ"); L.new(val(N, "wx"), o.inputs[0]); L.new(val(N, "wy"), o.inputs[1]); va = N.new("ShaderNodeVectorMath"); va.operation = 'ADD'; L.new(P, va.inputs[0]); L.new(o.outputs[0], va.inputs[1])
    nn = N.new("ShaderNodeTexNoise"); nn.noise_dimensions = '4D'; nn.inputs["Scale"].default_value = 5.0; nn.inputs["Detail"].default_value = 1.0; L.new(va.outputs[0], nn.inputs["Vector"]); L.new(val(N, "ww"), nn.inputs["W"])
    w = mth(N, L, 'MULTIPLY', nn.outputs["Fac"], 0.0022)
    for i, (x, y, *_r) in enumerate(SITES):
        dx = mth(N, L, 'SUBTRACT', s[0], x); dy = mth(N, L, 'SUBTRACT', s[1], y); r = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', dx, dx), mth(N, L, 'MULTIPLY', dy, dy)))
        q = mth(N, L, 'SUBTRACT', r, val(N, "R%d" % i)); q2 = mth(N, L, 'DIVIDE', q, val(N, "S%d" % i)); env = mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', q2, q2), -1.0))
        w = mth(N, L, 'ADD', w, mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', mth(N, L, 'SINE', mth(N, L, 'MULTIPLY', q, 2 * math.pi / 0.085)), env), val(N, "A%d" % i)))
    h = mth(N, L, 'ADD', h, mth(N, L, 'MULTIPLY', w, pool)); bump(N, L, b, h, 1.0, 1.0); return m
VAP_P = 3.4                                       # metres the vapour climbs before its pattern repeats
def vapour(name, seed, col, dens, warm=None):
    """One sheet of vapour, x across (-1..1) and z up (0..1) in its own frame. The pattern is wrapped round a cylinder, so it closes."""
    m, N, L, b = new_mat(name); P = ocoord(N); s = sep(N, L, P); uv = N.new("ShaderNodeUVMap"); u = sep(N, L, uv.outputs[0])
    ang = mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', mth(N, L, 'POWER', mth(N, L, 'MAXIMUM', s[2], 0.0), 0.92), 2 * math.pi / VAP_P), val(N, "rise")); rad = VAP_P / 2 / math.pi
    def layer(sc_, stretch, det):
        v = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s[0], stretch), seed * 7.3), v.inputs[0]); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'COSINE', ang), rad), v.inputs[1]); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'SINE', ang), rad), v.inputs[2])
        n = N.new("ShaderNodeTexNoise"); n.noise_dimensions = '4D'; n.inputs["Scale"].default_value = sc_; n.inputs["Detail"].default_value = det; n.inputs["Roughness"].default_value = 0.52; n.inputs["Distortion"].default_value = 0.5; L.new(v.outputs[0], n.inputs["Vector"]); L.new(val(N, "curl"), n.inputs["W"]); return n.outputs["Fac"]
    n1 = layer(1.5, 1.0, 1.0); n2 = layer(3.6, 1.0, 2.6)
    # the plume leans with the light wind and widens as it climbs
    x = mth(N, L, 'SUBTRACT', mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', u[0], 2.0), 1.0), mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', u[1], u[1]), 0.42)); wd = mth(N, L, 'ADD', 0.50, mth(N, L, 'MULTIPLY', u[1], 0.34))
    x = mth(N, L, 'ADD', x, mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', n1, 0.5), 0.55)); side = rng(N, L, mth(N, L, 'DIVIDE', mth(N, L, 'ABSOLUTE', x), wd), 0.35, 1.0, 1.0, 0.0)
    d = mth(N, L, 'MULTIPLY', side, rng(N, L, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', n1, 0.55), mth(N, L, 'MULTIPLY', n2, 0.45)), 0.36, 0.66, 0.0, 1.0)); d = mth(N, L, 'MULTIPLY', d, mth(N, L, 'MULTIPLY', rng(N, L, u[1], 0.0, 0.07, 0.0, 1.0), rng(N, L, u[1], 0.12, 0.97, 1.0, 0.0)))
    edge = mth(N, L, 'MULTIPLY', rng(N, L, u[0], 0.0, 0.10, 0.0, 1.0), rng(N, L, u[0], 0.90, 1.0, 1.0, 0.0)); d = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', d, edge), dens)
    e = N.new("ShaderNodeEmission"); L.new(mix(N, L, rng(N, L, u[1], 0.0, 0.8, 0.0, 1.0), lin(warm or col), lin(col)), e.inputs[0]); L.new(rng(N, L, n2, 0.35, 0.65, 0.35, 0.75), e.inputs[1])
    t = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); L.new(d, mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m

# pools: centre, half sizes, depth;   sites: under the hero's spout, along its lip, in the open
POOLS = [(-3.9, 4.6, 0.9, 1.5, 0.22), (-2.55, 4.2, 0.6, 0.9, 0.16), (-5.0, 9.4, 1.5, 2.2, 0.15), (-3.6, 14.5, 0.9, 3.0, 0.12)]
SPOUT = (FRONT + 0.17, HY + 1.93)
SITES += [(SPOUT[0], SPOUT[1], 8, 75, 1.0, 0.36), (FRONT + 0.32, HY + 0.62, 37, 100, 0.8, 0.40), (-3.55, 5.45, 60, 100, 1.5, 4.0), (-2.95, 4.65, 21, 75, 1.4, 4.0)]
MATS = dict(GALV=galv("galvanised", "#8f9598", 0.38, 0.75, 0.30), ZINC=metal("zinc_bolts", "#9a9fa2", 0.36, scale=140.0, tk=0.8), PAINT=drips(paint_mat("cooler_paint", "#434d52", 0.40, dirt="#1f1e1a", streak=0.70, rust=0.35)), SKID=paint_mat("skid_paint", "#23282b", 0.42, streak=0.5, rust=0.5),
    ALU=metal("blade_aluminium", "#8b9194", 0.40, met=0.85, scale=60.0, tk=0.5), FIN=metal("coil_fins", "#6c7173", 0.46, met=0.8, tk=0.7), CLAD=metal("pipe_cladding", "#8d9294", 0.34, var=0.08, scale=30.0, tk=0.55, bmp=0.0006, met=0.95), WIRE=metal("guard_wire", "#83888b", 0.36, tk=0.6), CABLE=rubber("cable_jacket"),
    DARK=plain("inside", "#08090a", 0.8, spec=0.1), BLACK=plain("black_plastic", "#101213", 0.42), BRASS=brass(), STEELPIPE=paint_mat("pipe_paint", "#3a4347", 0.38, streak=0.6, rust=0.6), CONC=concrete("concrete", "#6a6b67"), WALLP=paint_mat("wall_panel", "#59646a", 0.46, dirt="#23251f", streak=0.42), TRIM=paint_mat("trim", "#2a3135", 0.42, streak=0.3),
    DOOR=paint_mat("door_paint", "#5b666a", 0.38, streak=0.35), RACK=plain("rack", "#4a5257", 0.45), RACKF=plain("rack_front", "#8a9499", 0.45, 0.3), FLOOR=plain("room_floor", "#4a5053", 0.35), ROOM=plain("room_wall", "#6d757a", 0.7), GREEN=emis("rack_led", "#59d98a", 3.2), GLASS=pane("window_glass", "#cfd8d8", 0.09), LGLASS=pane("lamp_glass", "#e8dcc8", 0.12),
    BULB=emis("bulb", "#ffd39a", 9.0), GLOW=emis("lamp_diffuser", "#ffc98c", 1.9), TUBE=emis("ceiling_light", "#dfeaf0", 1.6), DOORLIT=emis("door_light", "#ffcf98", 0.55), DROP=plain("drop", "#c8d4da", 0.05, 0.6), GROUND=ground(), GEN=paint_mat("generator", "#39434a", 0.42, streak=0.6, rust=0.3), YPOST=haze(plain("fence_post", "#7d868a", 0.45, 0.5), 300.0), TREE=haze(plain("trees", "#0a0e10", 0.95, spec=0.0), 500.0), FAR=emis("far_lamp", "#ffcf9a", 1.3))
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
UY = [HY, 13.0, 16.5, 20.0]; FANS = []
k = Kit(); cooler(k); hero = k.obj("cooler", (FRONT, HY, 0)); k = Kit(); blades(k); fan0 = k.obj("fan"); fan0.data.name = "fan"
FANS.append((fan0, FAN_TURNS, 0.35))
for i, y in enumerate(UY[1:]):
    o = bpy.data.objects.new("cooler%d" % i, hero.data); sc.collection.objects.link(o); o.location = (FRONT, y, 0)
    g = bpy.data.objects.new("fan%d" % i, fan0.data); sc.collection.objects.link(g); FANS.append((g, (7, 5, 6)[i], 0.9 * i))
for (o, _t, _p), y in zip(FANS, UY): o.location = (FRONT - 0.035, y + FY, FZ)

# ── the brass gate valve on the hero's drain riser (the gold) ────────────────
k = Kit(); VX, VY, VZ = 0.0, 0.0, 0.0
def valve(k):
    for s_ in (-1, 1):                                                                                 # hexagon ends, collars, a round belly
        k.at(0, 0, 0, rx=0 if s_ > 0 else math.pi); k.lathe([(0.050, 0.043), (0.052, 0.046), (0.086, 0.046), (0.089, 0.042)], "BRASS", 6, smooth=False); k.lathe([(0.0, 0.050), (0.015, 0.049), (0.030, 0.044), (0.042, 0.038), (0.052, 0.038)], "BRASS", 48, cap=False)
    onface(k, 0, 0); k.lathe([(0.0, 0.040), (0.050, 0.038), (0.054, 0.046), (0.066, 0.046), (0.069, 0.042)], "BRASS", 48); k.lathe([(0.069, 0.036), (0.073, 0.037), (0.090, 0.037), (0.093, 0.033)], "BRASS", 6, smooth=False)
    k.lathe([(0.093, 0.024), (0.112, 0.021), (0.116, 0.018)], "BRASS", 40); k.lathe([(0.116, 0.009), (0.150, 0.009)], "ZINC", 20)
    ring = [(0.078 * (1 + 0.035 * math.cos(6 * t)) * math.cos(t), 0.078 * (1 + 0.035 * math.cos(6 * t)) * math.sin(t), 0.147) for t in [2 * math.pi * i / 72 for i in range(73)]]; k.tube(ring, 0.0105, "BRASS", 18, cr=False)
    k.lathe([(0.134, 0.020), (0.138, 0.023), (0.152, 0.023), (0.156, 0.019)], "BRASS", 36)
    for i in range(3): a = 2 * math.pi * i / 3 + 0.5; k.tube([(0.018 * math.cos(a), 0.018 * math.sin(a), 0.145), (0.05 * math.cos(a), 0.05 * math.sin(a), 0.142), (0.077 * math.cos(a), 0.077 * math.sin(a), 0.147)], 0.0085, "BRASS", 14)
    k.lathe([(0.156, 0.011), (0.165, 0.011), (0.167, 0.009)], "ZINC", 6, smooth=False); k.at()
valve(k); vo = k.obj("valve", (SPOUT[0], SPOUT[1], 0.80)); vo.scale = (1.45,) * 3

# ── pipes on a rack behind the coolers, a cable tray on the wall ─────────────
k = Kit(); PXS = ((-7.45, 3.78, 0.17), (-7.90, 3.78, 0.17))
for px, pz, pr in PXS:
    k.at(px, -6, pz, rx=-math.pi / 2); k.lathe([(0, pr), (46, pr)], "CLAD", 48)
    for i in range(46): k.lathe([(i, pr), (i, pr + 0.006), (i + 0.03, pr + 0.006), (i + 0.03, pr)], "ZINC", 48, cap=False)
    k.at()
for y in [3.1 + 5.2 * i for i in range(8)]:
    for x in (-7.15, -8.25): k.box(x - 0.05, x + 0.05, y - 0.05, y + 0.05, 0, 4.2, "SKID", 0.004)
    k.box(-8.32, -7.08, y - 0.05, y + 0.05, 3.50, 3.60, "SKID", 0.004)
for y in UY:                                                                                           # each cooler's supply and return
    for dy, (px, pz, pr) in zip((0.7, 1.6), PXS): k.tube([(px, y + dy, pz), (px, y + dy, 2.2), (px + 0.05, y + dy, 2.05), (px + 0.2, y + dy, 1.95), (FRONT - UD + 0.05, y + dy, 1.95)], 0.11, "CLAD", 28)
k.obj("pipes"); k = Kit(); TZ = 5.0
for x in (WALL + 0.12, WALL + 0.72): k.box(x - 0.015, x + 0.015, -8, 38, TZ, TZ + 0.12, "GALV", 0.003)
for i in range(150): k.box(WALL + 0.12, WALL + 0.72, -8 + i * 0.3, -7.96 + i * 0.3, TZ, TZ + 0.025, "GALV", 0.002)
for i in range(24): y = -8 + i * 2.0; k.box(WALL, WALL + 0.80, y - 0.03, y + 0.03, TZ - 0.07, TZ - 0.005, "GALV", 0.003); k.bar((WALL, y, TZ - 0.45), (WALL + 0.62, y, TZ - 0.06), 0.045, "GALV")
for i in range(9): x = WALL + 0.17 + i * 0.062; k.tube([(x + R.uniform(-.01, .01), -8 + j * 1.5, TZ + 0.055 + R.uniform(0, 0.02)) for j in range(31)], 0.026, "CABLE", 10, cr=False)
k.obj("tray")

# ── the building: a concrete foot, ribbed panels, one window, one door ───────
k = Kit(); YB0, YB1, HB, FT = -12.0, 38.0, 7.3, 1.10; WY0, WY1, WZ0, WZ1 = 10.25, 11.80, 1.20, 2.90; DY0, DY1, DZ1 = 12.45, 13.45, 2.15
def wallpiece(y0, y1, z0, z1, pitch=0.30):
    """Ribbed steel sheet from y0 to y1: trapezoid ribs, 45 mm deep."""
    n = max(1, round((y1 - y0) / pitch)); p = (y1 - y0) / n; pr = []
    for i in range(n): b_ = y0 + i * p; pr += [(b_, 0.0), (b_ + 0.50 * p, 0.0), (b_ + 0.60 * p, 0.045), (b_ + 0.90 * p, 0.045)]
    pr.append((y1, 0.0)); m = len(pr); k.add([(WALL + x, y, z) for z in (z0, z1) for y, x in pr], [(i, i + 1, m + i + 1, m + i) for i in range(m - 1)], "WALLP")
JZ = 4.35
for a, b_ in ((YB0, WY0), (WY1, DY0), (DY1, 24.0)): wallpiece(a, b_, FT if a != WY1 else FT, JZ)
wallpiece(WY0, WY1, WZ1 + 0.0, JZ); wallpiece(DY0, DY1, DZ1, JZ); wallpiece(YB0, 24.0, JZ + 0.05, HB); wallpiece(24.0, YB1, FT, JZ, 0.6); wallpiece(24.0, YB1, JZ + 0.05, HB, 0.6)
k.box(WALL - 0.02, WALL + 0.06, YB0, YB1, JZ - 0.02, JZ + 0.07, "TRIM", 0.004); k.box(WALL - 0.4, WALL + 0.14, YB0, YB1 + 0.1, HB - 0.02, HB + 0.22, "TRIM", 0.01)
for y in (6.0, 9.9, 14.6, 18.2, 24.0, 31.0, YB1): k.box(WALL - 0.02, WALL + 0.075, y - 0.10, y + 0.10, FT, HB, "TRIM", 0.006)
for y0, y1 in ((YB0, DY0), (DY1, YB1)): k.box(WALL - 0.3, WALL + 0.10, y0, y1, 0, FT, "CONC", 0.015)
k.box(WALL - 0.12, WALL + 0.05, WY0, WY1, FT, WZ0, "TRIM", 0.004)
k.box(-40, WALL - 4.6, YB0, YB1, 0, HB, "DARK"); k.box(-40, WALL - 0.3, YB1 - 0.3, YB1, 0, HB, "WALLP"); k.box(-40, WALL, YB0, YB1, HB - 0.1, HB, "TRIM")
for y0, y1 in ((WY0 - 0.06, WY0 + 0.03), (WY1 - 0.03, WY1 + 0.06), ((WY0 + WY1) / 2 - 0.025, (WY0 + WY1) / 2 + 0.025)): k.box(WALL - 0.12, WALL + 0.09, y0, y1, WZ0, WZ1, "TRIM", 0.004)
for z0, z1 in ((WZ0 - 0.06, WZ0 + 0.03), (WZ1 - 0.03, WZ1 + 0.06)): k.box(WALL - 0.12, WALL + (0.13 if z0 < 2 else 0.09), WY0 - 0.06, WY1 + 0.06, z0, z1, "TRIM", 0.004)
k.box(WALL - 0.045, WALL - 0.035, WY0, WY1, WZ0, WZ1, "GLASS", 0.0)
# behind the window: a row of racks with a few small green lights
k.box(WALL - 4.6, WALL - 4.5, YB0, YB1, 0, 4, "ROOM"); k.box(WALL - 4.6, WALL - 0.3, 6, 22, -0.05, 0.3, "FLOOR"); k.box(WALL - 4.6, WALL - 0.1, 6, 22, 3.3, 3.4, "ROOM")
for i in range(9):
    y = 10.3 + i * 0.66; x = WALL - 1.75; k.box(x - 1.0, x, y, y + 0.62, 0.3, 2.45, "RACK", 0.008); k.box(x, x + 0.012, y + 0.03, y + 0.59, 0.38, 2.40, "RACKF", 0.004)
    for j in range(15): z = 0.46 + j * 0.126; k.box(x + 0.012, x + 0.024, y + 0.06, y + 0.56, z, z + 0.095, "RACK" if (i * 7 + j * 3) % 5 else "RACKF", 0.004)
    for q, j in enumerate((3 + i % 3, 7 + (i * 2) % 3, 9 + i % 4, 13 - i % 2)): z = 0.505 + j * 0.126; yy = y + (0.10, 0.10, 0.34, 0.22)[(q + i) % 4]; k.box(x + 0.024, x + 0.030, yy, yy + 0.045, z, z + 0.024, "GREEN", 0.0)
for y in (11.0, 13.2, 15.4): k.box(WALL - 1.25, WALL - 1.05, y, y + 1.3, 3.22, 3.27, "TUBE", 0.0)
# the door, its frame, step, canopy and lamp
k.box(WALL - 0.10, WALL - 0.05, DY0, DY1, 0.10, DZ1, "DOOR", 0.004); k.box(WALL - 0.3, WALL + 0.55, DY0 - 0.15, DY1 + 0.15, 0, 0.10, "CONC", 0.01)
for y0, y1 in ((DY0 - 0.02, DY0 + 0.07), (DY1 - 0.07, DY1 + 0.02)): k.box(WALL - 0.12, WALL + 0.11, y0, y1, 0.10, DZ1 + 0.02, "TRIM", 0.004)
k.box(WALL - 0.12, WALL + 0.11, DY0 - 0.02, DY1 + 0.02, DZ1 - 0.06, DZ1 + 0.05, "TRIM", 0.004); k.box(WALL - 0.05, WALL - 0.040, DY0 + 0.66, DY0 + 0.86, 1.25, 1.85, "DOORLIT", 0.0); k.box(WALL - 0.05, WALL - 0.032, DY0 + 0.16, DY1 - 0.16, 0.16, 0.40, "ZINC", 0.003)
for z0, z1, y0, y1 in ((1.22, 1.25, .63, .89), (1.85, 1.88, .63, .89), (1.22, 1.88, .63, .66), (1.22, 1.88, .86, .89)): k.box(WALL - 0.05, WALL - 0.03, DY0 + y0, DY0 + y1, z0, z1, "TRIM", 0.002)
k.tube([(WALL - 0.05, DY0 + 0.2, 1.02), (WALL + 0.02, DY0 + 0.2, 1.02), (WALL + 0.02, DY0 + 0.2, 1.02 + 0.3), (WALL - 0.05, DY0 + 0.2, 1.32)], 0.014, "ZINC", 12, cr=False)
k.box(WALL, WALL + 0.95, DY0 - 0.30, DY1 + 0.30, 2.60, 2.66, "TRIM", 0.006); k.box(WALL + 0.90, WALL + 0.96, DY0 - 0.30, DY1 + 0.30, 2.54, 2.68, "TRIM", 0.006)
for y in (DY0 - 0.24, DY1 + 0.24): k.bar((WALL, y, 3.15), (WALL + 0.85, y, 2.66), 0.03, "TRIM")
k.box(WALL + 0.30, WALL + 0.48, DY0 + 0.28, DY1 - 0.28, 2.555, 2.60, "TRIM", 0.006); k.box(WALL + 0.32, WALL + 0.46, DY0 + 0.31, DY1 - 0.31, 2.545, 2.556, "GLOW", 0.002)
k.box(WALL + 0.10, WALL + 0.14, DY1 + 0.22, DY1 + 0.32, 1.10, 1.26, "BLACK", 0.006)
# wall lamps: a cast bracket, an enamelled shade, a glass jar with its bulb, a wire cage
LAMPS = [(y, 3.0 if y == 12.10 else (6.5 if y < 12 else 5.85)) for y in (12.10, 11.4, 17.4, 22.6, 28.0, 34.0)]
for y, z in LAMPS:
    k.at(); k.box(WALL + 0.04, WALL + 0.085, y - 0.07, y + 0.07, z - 0.02, z + 0.20, "TRIM", 0.008); k.tube([(WALL + 0.08, y, z + 0.10), (WALL + 0.20, y, z + 0.17), (WALL + 0.33, y, z + 0.15), (WALL + 0.36, y, z + 0.06)], 0.018, "TRIM", 14)
    k.at(WALL + 0.36, y, z); k.lathe([(0.07, 0.03), (0.06, 0.06), (0.02, 0.09), (-0.05, 0.19), (-0.055, 0.195), (-0.052, 0.185), (0.01, 0.085)], "TRIM", 40, cap=False)
    k.lathe([(0.02, 0.055), (-0.10, 0.060), (-0.15, 0.050), (-0.175, 0.025)], "LGLASS", 28); k.lathe([(0.0, 0.018), (-0.03, 0.022), (-0.065, 0.036), (-0.095, 0.036), (-0.12, 0.018)], "BULB", 20)
    for i in range(5): a = 2 * math.pi * i / 5; k.tube([(0.072 * math.cos(a), 0.072 * math.sin(a), 0.0), (0.075 * math.cos(a), 0.075 * math.sin(a), -0.12), (0.045 * math.cos(a), 0.045 * math.sin(a), -0.19), (0, 0, -0.20)], 0.0035, "WIRE", 6)
    k.at(); k.tube([(WALL + 0.06, y, z + 0.2), (WALL + 0.06, y, TZ - 0.02)], 0.012, "CABLE", 8, cr=False)
# on the roof: extract housings behind the parapet, a rail
for i in range(7): y = 9.0 + i * 4.3; k.box(WALL - 3.4, WALL - 1.2, y, y + 2.6, HB, HB + 1.25, "GEN", 0.02); k.at(WALL - 2.3, y + 1.3, HB + 1.25); k.lathe([(0, 0.7), (0.22, 0.7), (0.26, 0.6)], "GEN", 32); k.at()
k.obj("building")

# ── standby generators in steel housings, each with a silencer and a tall exhaust ──
k = Kit()
for gy in (24.6, 31.4):
    x0, x1 = -6.6, -4.3; k.box(x0 - 0.2, x1 + 0.2, gy - 0.2, gy + 5.6, 0, 0.25, "CONC", 0.02); k.box(x0, x1, gy, gy + 5.4, 0.25, 2.85, "GEN", 0.02)
    for i in range(22): k.box(x1, x1 + 0.03, gy + 0.3, gy + 1.7, 0.7 + i * 0.085, 0.75 + i * 0.085, "TRIM", 0.004)
    for y in (2.1, 3.1, 4.1): k.box(x1, x1 + 0.03, gy + y, gy + y + 0.9, 0.45, 2.65, "GEN", 0.008)
    for i in range(18): k.box(x0 + 0.25, x1 - 0.25, gy - 0.03, gy, 0.7 + i * 0.1, 0.76 + i * 0.1, "TRIM", 0.004)
    k.at(-5.45, gy + 0.9, 3.15, rx=-math.pi / 2); k.lathe([(0, 0.12), (0.05, 0.27), (2.3, 0.27), (2.35, 0.12)], "GALV", 32); k.at()
    for y in (1.3, 2.8): k.box(-5.75, -5.15, gy + y, gy + y + 0.08, 2.85, 3.0, "SKID")
    k.tube([(-5.45, gy + 0.95, 3.15), (-5.45, gy + 0.62, 3.2), (-5.45, gy + 0.5, 3.5), (-5.45, gy + 0.5, 5.6)], 0.115, "GALV", 24); k.at(-5.45, gy + 0.5, 5.6, rx=-0.5); k.lathe([(0, 0.12), (0.03, 0.15), (0.05, 0.15)], "GALV", 24); k.at()
k.obj("generators", (-1.4, 0, 0))

# ── the edge of the site: a tall welded fence, trees, two far lamps ──────────
k = Kit(); FNC = 23.5
for i in range(34):
    x = WALL + 0.8 + i * 2.5; k.bar((x, FNC, 0), (x, FNC, 2.7), 0.07, "YPOST"); k.bar((x, FNC, 2.7), (x, FNC - 0.35, 3.1), 0.05, "YPOST")
for i in range(300): x = WALL + 0.8 + i * 0.15; k.bar((x, FNC, 0.05), (x, FNC, 2.65), 0.020, "YPOST")
for z in (0.1, 0.9, 1.7, 2.6): k.box(WALL + 0.8, 58, FNC - 0.02, FNC + 0.02, z, z + 0.05, "YPOST", 0.002)
for j in range(3): k.box(WALL + 0.8, 58, FNC - 0.1 - j * 0.12, FNC - 0.085 - j * 0.12, 2.8 + j * 0.13, 2.812 + j * 0.13, "YPOST", 0.0)
for i in range(120): x = -60 + i * 1.6 + R.uniform(-.6, .6); d = R.uniform(75, 120); r = R.uniform(2.5, 5); k.at(x, d, 0); k.lathe([(0, r * .8), (r * 0.5, r), (r * 1.1, r * 0.8), (r * 1.5, r * 0.3)], "TREE", 9, smooth=True)
k.at(); k.box(-300, 300, -40, 600, -0.3, -0.02, "TREE", 0.0)
for x, y, z in ((-12.9, 66, 5.2), (-15.6, 84, 7.4)): k.bar((x, y, 0), (x, y, z), 0.16, "YPOST"); k.box(x - 0.35, x + 0.35, y - 0.1, y + 0.1, z, z + 0.16, "FAR", 0.02)
k.obj("edge")
for (y, x) in ((HY + UL + 1.75, FRONT + 0.75),):                                                                     # posts that keep lorries off the coolers
    k = Kit(); k.lathe([(0, 0.085), (0.002, 0.085), (0.02, 0.0575), (0.93, 0.0575), (0.965, 0.050), (0.985, 0.030), (0.99, 0.01)], "SKID", 40); k.box(-0.11, 0.11, -0.11, 0.11, 0, 0.014, "GALV", 0.003); [k.hexa(sx * 0.085, sy * 0.085, 0.014, "ZINC", 0.010, 0.010) for sx in (-1, 1) for sy in (-1, 1)]; k.obj("post", (x, y, 0))
me = bpy.data.meshes.new("ground"); me.from_pydata([(-60, -10, 0), (60, -10, 0), (60, 60, 0), (-60, 60, 0)], [], [(0, 1, 2, 3)]); me.materials.append(MATS["GROUND"]); go = bpy.data.objects.new("ground", me); sc.collection.objects.link(go)

# ── vapour sheets above the coolers, turned to the lens ──────────────────────
CAM0 = Vector((0, 0, 0.82))
def sheet(name, at, w, h, mat):
    me = bpy.data.meshes.new(name); me.from_pydata([(-w / 2, 0, 0), (w / 2, 0, 0), (w / 2, 0, h), (-w / 2, 0, h)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(name="UVMap")
    for l, q in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))): l.uv = q
    me.materials.append(mat); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = at; d = Vector(at) - CAM0; o.rotation_euler = (0, 0, math.atan2(-d.x, d.y))
    o.visible_shadow = o.visible_diffuse = False; return o
for i, y in enumerate(UY):
    for j, (dx, w, h, dn) in enumerate(((-0.45, 2.7, 2.6, 0.62), (-1.05, 3.2, 3.0, 0.62), (-1.65, 3.4, 3.2, 0.45)) if i == 0 else ((-0.6, 3.0, 3.0, 0.62), (-1.4, 3.4, 3.4, 0.6))):
        sheet("vap%d%d" % (i, j), (FRONT + dx, y + UL / 2 + 0.1 * j, Z3 - 0.10), w, h, vapour("vapour%d%d" % (i, j), i * 3.1 + j * 1.7, "#8b9aa4", dn, "#b9ae9d"))

# ── falling drops ────────────────────────────────────────────────────────────
DROPS = []
for i, s_ in enumerate(SITES): k = Kit(); k.lathe([(-0.009, 0.002), (-0.006, 0.006), (0.0, 0.0075), (0.007, 0.005), (0.016, 0.001)], "DROP", 14); DROPS.append(k.obj("drop%d" % i, (s_[0], s_[1], -1)))

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
WARM = (1.0, 0.74, 0.44)
area("yard_lamp", (1.0, 0.80, 0.56), 230, 0.30, (-0.9, 9.8, 4.6), (FRONT, HY + 1.2, 1.2), spread=75)                 # a pole lamp out of frame on the right, raking across the fan side
area("fan_fill", (0.80, 0.90, 1.0), 10, 0.5, (-2.6, 1.6, 2.0), (FRONT, HY + FY, FZ), spread=24)
area("glint", (1.0, 0.84, 0.62), 5, 0.35, (-2.4, 3.6, 2.3), (SPOUT[0], SPOUT[1], 0.80), spread=16)
area("sky_fill", (0.55, 0.76, 1.0), 150, 5.0, (2.0, -5.0, 6.0), (FRONT, HY, 1.0))
area("row_lamp", (1.0, 0.80, 0.56), 430, 0.35, (-0.2, 9.0, 5.6), (FRONT - 0.5, 16.5, 1.0), spread=48)                 # the next pole lamp down the row
for i, (y, z) in enumerate(LAMPS): area("wall_lamp%d" % i, WARM, 170 if z < 4 else 62, 0.16, (WALL + 0.36, y, z - 0.21), (WALL + 0.20, y, 0), spread=150)
area("canopy", WARM, 60, 0.12, (WALL + 0.39, (DY0 + DY1) / 2, 2.53), (WALL + 0.30, (DY0 + DY1) / 2, 0), sy=0.5)
area("room", (0.80, 0.92, 1.0), 190, 5.5, (WALL - 0.50, 13.6, 3.15), (WALL - 1.8, 13.6, 1.2), sy=0.15)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; s = sep(N, L, D)
rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, s[2], -0.05, 1.0, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#2a3034"), (0.06, "#3a4348"), (0.14, "#303c45"), (0.32, "#22303a"), (1.0, "#18232b")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
cl = noise(N, L, scaled(N, L, D, (1.0, 1.0, 3.2)), 4.2, 5.0, 0.55); L.new(mix(N, L, rng(N, L, cl, 0.38, 0.64, 0.0, 0.8), rp.outputs[0], lin("#151d23")), N["Background"].inputs[0]); N["Background"].inputs[1].default_value = 1.25

area("yard_far", (1.0, 0.80, 0.56), 700, 0.4, (-2.5, 25.0, 6.5), (-6.0, 32.0, 1.5), spread=100)

# ── everything that moves, as functions of the frame ─────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.1; cam.clip_end = 2000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 40; cam.dof.aperture_fstop = 2.8
YAW, PITCH = math.radians(33.6), math.radians(4.4); FOCUS = Vector((FRONT + 0.12, HY + 1.2, 1.0))
DIRC = Vector((-math.sin(YAW) * math.cos(PITCH), math.cos(YAW) * math.cos(PITCH), math.sin(PITCH))); AIM = CAM0 + DIRC * 8.0; SIDE = Vector((math.cos(YAW), math.sin(YAW), 0))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    loc = CAM0 + Vector((0.42, -0.6, 0)) + DIRC * (0.20 * push) + SIDE * (0.13 * math.sin(ph)) + Vector((0, 0, 0.03 * push)); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1)))
def fan_at(i, f): return FANS[i][2] - 2 * math.pi * FANS[i][1] * (f - 1) / NF
def values(f):
    """Every shader number that changes. All have the period NF."""
    p = 2 * math.pi * (f - 1) / NF; v = dict(rise=2 * math.pi * (((f - 1) / NF * 2) % 1.0), curl=0.55 * math.sin(p), wx=0.10 * math.sin(3 * p) + 0.04 * math.sin(7 * p + 1), wy=0.10 * math.cos(3 * p) + 0.04 * math.cos(8 * p), ww=0.45 * math.sin(4 * p))
    for i, (x, y, f0, per, st, h) in enumerate(SITES):
        a = ((f - f0) % per) / FPS; T = per / FPS; fade = min(1.0, (T - a) / 0.5); v["R%d" % i] = 0.02 + 0.30 * a; v["S%d" % i] = 0.045 + 0.055 * a; v["A%d" % i] = 0.0030 * st * math.exp(-a / 0.75) * min(1.0, a * 15) * fade
    return v
def drop_at(i, f):
    x, y, f0, per, st, h = SITES[i]; b = (f0 - f) % per / FPS; z = h - 0.0 - 0.5 * 9.81 * max(0.0, math.sqrt(2 * h / 9.81) - b) ** 2; fall = math.sqrt(2 * h / 9.81)
    if b > fall: return (x, y, h - 0.0 if h < 1 and b < fall + 0.8 else -1.0)      # hangs on the lip first; the ones from above fall in from out of frame
    return (x, y, max(z, 0.0))
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); va, vb = values(1), values(NF + 1)
    print("camera |301-1| %.2e m; values %.2e; drops %.2e; fans %s turns, hero %.2f deg a frame, blade pitch %.1f deg" % ((a[0] - b[0]).length, max(abs(va[q] - vb[q]) for q in va), max((Vector(drop_at(i, 1)) - Vector(drop_at(i, NF + 1))).length for i in range(len(SITES))), [round((fan_at(i, NF + 1) - fan_at(i, 1)) / 2 / math.pi, 6) for i in range(len(FANS))], 360 * FAN_TURNS / NF, 360 / BLADES)); raise SystemExit(0)
BASE = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0))); prev = None; pq = [None] * len(FANS)
for o, _t, _p in FANS: o.rotation_mode = 'QUATERNION'
for f in range(-2, NF + 5):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for i, (o, _t, _p) in enumerate(FANS):
        q = (BASE @ Matrix.Rotation(fan_at(i, f), 3, 'Z')).to_quaternion()
        if pq[i]: q.make_compatible(pq[i])
        pq[i] = q.copy(); o.rotation_quaternion = q; o.keyframe_insert("rotation_quaternion", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
def place(f):
    for key, x in values(f).items():
        for n in VAL.get(key, ()): n.outputs[0].default_value = x
    for i, o in enumerate(DROPS): o.location = drop_at(i, f)
    bpy.context.view_layer.update()
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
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
    sc.frame_set(f); place(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
