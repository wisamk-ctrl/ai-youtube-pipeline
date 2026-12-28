"""data-centre-cooling-fans, Blender Cycles: the fans on top of a data centre's air-cooled chillers, blue hour, one service lamp.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything that moves is a pure function of the frame number:
  - every fan makes a whole number of turns a loop. The hero: TURNS[0] turns, five blades, so 12 degrees a frame against a blade
    spacing of 72 (a sixth): it cannot appear to stand still or run backwards. Real motion blur, shutter SHUT of a frame;
  - the camera drifts on a closed ellipse. No light changes.
Gold appears once: the brass ball valve in the water line along the deck.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check the moving values at frames 1 and 301 and stop.

Units are metres, at real size. z = 0 is the top deck of the chillers, 2.45 m above the roof; the hero fan's axis is x = y = 0;
the rows of fans run along +y. Invented equipment. All built here from code: no texture files, logos, labels, digits or letters.
"""
import argparse, math, os, random, time
import bpy, bmesh
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true"); ap.add_argument("--no-blur", action="store_true")
ap.add_argument("--border", default="", help="x0,x1,y0,y1 as fractions, y from the bottom: render only this part")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
BLADES, SHUT = 5, 0.5
TURNS = [10, 9, 8, 11, 9, 7, 10, 8, 11, 9, 7, 10, 8, 9]          # whole turns a loop, handed out to the fans in order
R0, RIM, PY, PX = 0.45, 0.225, 1.16, 1.16                        # fan radius, height of the cowl's rim, spacing along and across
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
def deckpaint(name, col, rough=0.44):
    """Pale enamel on the deck and cowls after some summers: dust, tide lines where rain dried, grey runs down upright faces."""
    m, N, L, b = new_mat(name); G = geo(N); P = G.outputs["Position"]; up = sep(N, L, G.outputs["Normal"])[2]
    big = noise(N, L, P, 3.1, 3.0, 0.58); mid = noise(N, L, P, 9.0, 4.0, 0.6); fine = noise(N, L, P, 60.0, 3.0, 0.6); st = noise(N, L, scaled(N, L, P, (1, 1, 0.05)), 30.0, 3.0, 0.62)
    flat = rng(N, L, up, 0.75, 0.95, 0.0, 1.0); side = rng(N, L, mth(N, L, 'ABSOLUTE', up), 0.2, 0.6, 1.0, 0.0)
    c = mix(N, L, rng(N, L, mid, 0.35, 0.65, 0.0, 0.35), lin(col), [v * 0.72 for v in lin(col)[:3]] + [1])
    pud = rng(N, L, big, 0.50, 0.535, 0.0, 1.0); tide = mth(N, L, 'MULTIPLY', rng(N, L, big, 0.492, 0.507, 0.0, 1.0), rng(N, L, big, 0.507, 0.545, 1.0, 0.0))
    c = mix(N, L, mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', pud, flat), 0.42), c, lin("#4d4a42")); c = mix(N, L, mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', tide, flat), 0.42), c, lin("#a5a399"))
    dust = mth(N, L, 'MULTIPLY', flat, rng(N, L, fine, 0.35, 0.68, 0.08, 0.42)); c = mix(N, L, dust, c, lin("#6b655a"))
    run = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, st, 0.46, 0.68, 0.0, 0.62), side), rng(N, L, mid, 0.38, 0.6, 0.35, 1.0)); c = mix(N, L, run, c, lin("#34322c"))
    ch = rng(N, L, noise(N, L, P, 27.0, 4.0, 0.72), 0.672, 0.690, 0.0, 0.7); c = mix(N, L, ch, c, lin("#4a3a2e"))
    L.new(c, b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', rng(N, L, mid, 0.3, 0.7, rough - 0.07, rough + 0.08), mth(N, L, 'MULTIPLY', mth(N, L, 'ADD', dust, run), 0.35)), b.inputs["Roughness"])
    bump(N, L, b, fine, 0.0002, 0.4); return m
def bladealu(name, col="#7e868a"):
    """Cast aluminium blade, painted grey: dust baked on toward the leading edge and the root, wiped by the air further out."""
    m, N, L, b = new_mat(name); P = ocoord(N); b.inputs["Metallic"].default_value = 0.55; g = noise(N, L, P, 38.0, 4.0, 0.62); big = noise(N, L, P, 7.0, 3.0, 0.6)
    uv = N.new("ShaderNodeUVMap"); u = sep(N, L, uv.outputs[0])
    led = mth(N, L, 'MULTIPLY', rng(N, L, u[1], 0.80, 1.0, 0.0, 0.85), rng(N, L, g, 0.35, 0.62, 0.45, 1.0)); root = mth(N, L, 'MULTIPLY', rng(N, L, u[0], 0.0, 0.45, 0.7, 0.0), rng(N, L, big, 0.35, 0.6, 0.4, 1.0))
    c = mix(N, L, rng(N, L, big, 0.35, 0.65, 0.0, 0.3), lin(col), [v * 0.7 for v in lin(col)[:3]] + [1]); d = mth(N, L, 'MAXIMUM', led, root); c = mix(N, L, d, c, lin("#4a453c"))
    L.new(c, b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, 0.40, 0.50), mth(N, L, 'MULTIPLY', d, 0.25)), b.inputs["Roughness"]); bump(N, L, b, g, 0.0003, 0.4); return m
def cloth(name, col):
    m, N, L, b = new_mat(name); P = ocoord(N); uv = N.new("ShaderNodeUVMap"); u = sep(N, L, uv.outputs[0]); n = noise(N, L, P, 40.0, 3.0, 0.6)
    c = mix(N, L, rng(N, L, n, 0.3, 0.7, 0.0, 0.5), lin(col), [v * 0.6 for v in lin(col)[:3]] + [1]); c = mix(N, L, rng(N, L, u[1], 0.4, 1.0, 0.0, 0.45), c, lin("#7d776b"))
    L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.85; b.inputs["Specular IOR Level"].default_value = 0.2
    t = N.new("ShaderNodeBsdfTranslucent"); L.new(c, t.inputs[0]); mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.35; L.new(b.outputs[0], mx.inputs[1]); L.new(t.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
MATS = dict(GALV=galv("galvanised", "#8f9598", 0.40, 0.70, 0.22), ZINC=metal("zinc_bolts", "#9a9fa2", 0.36, scale=140.0, tk=0.8), DECK=deckpaint("deck_paint", "#868d8f"), COWL=deckpaint("cowl_paint", "#7d8587", 0.40), SKID=paint_mat("skid_paint", "#262b2e", 0.42, streak=0.5, rust=0.4),
    BLADE=bladealu("blade"), MOTOR=paint_mat("motor_paint", "#2b3134", 0.40, streak=0.3), WIRE=metal("guard_wire", "#a2a7a9", 0.34, tk=0.55), FIN=metal("coil_fins", "#7b8183", 0.48, met=0.8, tk=0.6), CLAD=metal("pipe_cladding", "#9a9fa1", 0.36, var=0.07, scale=30.0, tk=0.5, bmp=0.0005, met=0.95),
    CABLE=rubber("cable_jacket"), DARK=plain("inside", "#101214", 0.8, spec=0.1), BLACK=plain("black_plastic", "#101213", 0.42), BRASS=brass(), STAIN=metal("stainless", "#a6abac", 0.27, var=0.06, scale=90.0, tk=0.3), VPAINT=paint_mat("valve_paint", "#2f4650", 0.38, streak=0.4, rust=0.4), CONC=concrete("concrete", "#6a6b67"),
    WALLP=paint_mat("wall_panel", "#66727a", 0.46, dirt="#2b2d29", streak=0.42), TRIM=paint_mat("trim", "#2d3438", 0.42, streak=0.3), LOUV=paint_mat("louvre", "#535e65", 0.44, streak=0.4), RAIL=metal("rail", "#8a9093", 0.42, tk=0.5), ROOF=plain("roof_membrane", "#3a3e40", 0.75, spec=0.3), PAVE=plain("pavers", "#5d5e5b", 0.8, spec=0.3),
    BULB=emis("bulb", "#ffd39a", 10.0), LGLASS=pane("lamp_glass", "#f0dcbc", 0.10), HILL=haze(plain("hills", "#10161a", 0.95, spec=0.0), 420.0), BLOCK=haze(paint_mat("far_block", "#4b565d", 0.6, streak=0.3), 170.0), FARWIN=emis("far_window", "#ffc98c", 0.9))
R = random.Random(11); TAU = 2 * math.pi
def link(name, data, loc=(0, 0, 0)): o = bpy.data.objects.new(name, data); sc.collection.objects.link(o); o.location = loc; return o
def onx(k, x, y, z, s=1): k.T = Matrix.Translation((x, y, z)) @ Matrix(((0, 0, s), (s, 0, 0), (0, 1, 0))).to_4x4(); return k   # local z = out along s * x, local x along y, local y up

# ── one fan position: a square of deck with a hole, the cowl, the wire guard, the motor hung from it ──
GR = 0.474
def dome(r): return RIM + 0.014 + 0.036 * (1 - (r / GR) ** 2)
def fanbay(k, dents=(), cable_a=2.55):
    hx, hy, r = PX / 2, PY / 2, R0 + 0.055; n = 96
    ang = sorted([TAU * i / n for i in range(n)] + [math.atan2(sy * hy, sx * hx) % TAU for sx in (-1, 1) for sy in (-1, 1)]); vs = []
    for a in ang: c, s = math.cos(a), math.sin(a); t = min(hx / abs(c) if abs(c) > 1e-6 else 9, hy / abs(s) if abs(s) > 1e-6 else 9); vs += [(r * c, r * s, 0), (t * c, t * s, 0)]
    m = len(ang); k.at(); k.add(vs, [(2 * i, 2 * i + 1, 2 * ((i + 1) % m) + 1, 2 * ((i + 1) % m)) for i in range(m)], "DECK")
    k.box(-hx, hx, -hy - 0.024, -hy + 0.024, -0.004, 0.012, "DECK", 0.004)                                  # seam cover with its screws
    for i in range(7): k.at(-hx + 0.10 + i * (PX - 0.2) / 6, -hy, 0.012); k.hexa(0, 0, 0, "ZINC", 0.0075, 0.006, i * 0.7, stud=0)
    k.at(); k.lathe([(-0.16, R0 + 0.045), (-0.09, R0 + 0.016), (-0.03, R0 + 0.001), (0.0, R0), (RIM - 0.03, R0), (RIM - 0.012, R0 + 0.006), (RIM - 0.002, R0 + 0.018), (RIM, R0 + 0.030), (RIM - 0.004, R0 + 0.041), (RIM - 0.013, R0 + 0.044), (RIM - 0.018, R0 + 0.036), (RIM - 0.026, R0 + 0.020),
        (RIM - 0.040, R0 + 0.013), (0.10, R0 + 0.013), (0.098, R0 + 0.019), (0.086, R0 + 0.019), (0.084, R0 + 0.013), (0.034, R0 + 0.013), (0.018, R0 + 0.020), (0.009, R0 + 0.036), (0.006, R0 + 0.075), (0.0, R0 + 0.078)], "COWL", 144, cap=False)
    for i in range(16): a = TAU * (i + 0.5) / 16; k.at((R0 + 0.058) * math.cos(a), (R0 + 0.058) * math.sin(a), 0.006); k.hexa(0, 0, 0, "ZINC", 0.0085, 0.008, a, stud=0.004)
    k.at(0, 0, 0, rz=0.6); k.box(R0 + 0.010, R0 + 0.017, -0.055, 0.055, 0.012, RIM - 0.028, "COWL", 0.002)   # the cowl's lap joint
    for z in (0.045, 0.125, 0.165):
        for y in (-0.035, 0.035): k.T = Matrix.Rotation(0.6, 4, 'Z') @ Matrix.Translation((R0 + 0.017, y, z)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'); k.hexa(0, 0, 0, "ZINC", 0.006, 0.004, 0.3, stud=0)
    k.at()
    def gp(r, a, dz=0.0):
        z = dome(r) + dz; x, y = r * math.cos(a), r * math.sin(a); q = r
        for da, dr, dep, w in dents: g = math.exp(-((x - dr * math.cos(da)) ** 2 + (y - dr * math.sin(da)) ** 2) / w ** 2); z -= dep * g; q += dep * 0.5 * g
        return (q * math.cos(a), q * math.sin(a), z)
    for i in range(10): r = 0.128 + i * 0.0345; nn = 60 if r < 0.25 else 88; ph = R.uniform(0, 6); k.tube([gp(r + 0.0010 * math.sin(3 * TAU * j / nn + ph), TAU * j / nn, 0.0008 * math.sin(2 * TAU * j / nn + ph)) for j in range(nn + 1)], 0.0023, "WIRE", 8, cr=False)
    k.tube([(GR * math.cos(TAU * j / 120), GR * math.sin(TAU * j / 120), RIM + 0.007) for j in range(121)], 0.0042, "WIRE", 10, cr=False)
    for i in range(10):
        a = TAU * i / 10 + 0.17; k.tube([gp(0.095, a, -0.006)] + [gp(0.128 + 0.0345 * j, a, -0.0052) for j in range(10)] + [gp(GR, a, -0.006)], 0.0032, "WIRE", 8, cr=False)
        if i % 2 == 0:
            k.at(0, 0, 0, rz=a); k.box(GR - 0.012, GR + 0.020, -0.015, 0.015, RIM + 0.0095, RIM + 0.0135, "ZINC", 0.001); k.box(GR + 0.004, GR + 0.020, -0.015, 0.015, RIM - 0.002, RIM + 0.012, "ZINC", 0.001); k.at((GR + 0.008) * math.cos(a), (GR + 0.008) * math.sin(a), RIM + 0.0135); k.hexa(0, 0, 0, "ZINC", 0.0078, 0.006, a, stud=0.005); k.at()
    # the motor's fixed end: a cast flange under the wires, a domed cap, cooling ribs, four screws, a gland
    zt = dome(0.09)
    k.lathe([(zt - 0.045, 0.092), (zt - 0.030, 0.096), (zt - 0.026, 0.106), (zt - 0.012, 0.106), (zt - 0.008, 0.102), (zt - 0.006, 0.074), (zt + 0.008, 0.070), (zt + 0.013, 0.062), (zt + 0.016, 0.040)], "MOTOR", 56)
    for i in range(20): k.at(0, 0, 0, rz=TAU * i / 20); k.box(0.066, 0.100, -0.0022, 0.0022, zt - 0.008, zt + 0.004, "MOTOR", 0.001)
    for i in range(5): a = TAU * i / 5 + 0.17; k.at(0.089 * math.cos(a), 0.089 * math.sin(a), zt - 0.001); k.box(-0.012, 0.012, -0.010, 0.010, -0.008, 0.002, "ZINC", 0.001); k.hexa(0, 0, 0.002, "ZINC", 0.0065, 0.005, a, stud=0.003)
    for i in range(4): a = TAU * i / 4 + 0.6; k.at(0.050 * math.cos(a), 0.050 * math.sin(a), zt + 0.0125); k.lathe([(0, 0.0055), (0.003, 0.0055), (0.0045, 0.0035)], "ZINC", 14)
    a = TAU * 4 / 10 + 0.17 if cable_a is None else cable_a; c, s = math.cos(a), math.sin(a); k.at()
    k.T = Matrix.Translation((0.070 * c, 0.070 * s, zt + 0.006)) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'Y'); k.lathe([(-0.01, 0.0125), (0.014, 0.0125), (0.016, 0.010), (0.028, 0.010), (0.031, 0.007)], "BLACK", 16); k.at()
    k.tube([(0.095 * c, 0.095 * s, zt + 0.006)] + [gp(r, a + 0.02, 0.0095) for r in (0.15, 0.22, 0.29, 0.36, 0.43)] + [((GR + 0.012) * c, (GR + 0.012) * s, RIM + 0.012), ((GR + 0.030) * c, (GR + 0.030) * s, RIM - 0.02), ((GR + 0.022) * c, (GR + 0.022) * s, 0.10), ((GR + 0.04) * c, (GR + 0.04) * s, 0.02), ((GR + 0.09) * c, (GR + 0.09) * s, 0.009), ((GR + 0.20) * c, (GR + 0.20) * s, 0.008)], 0.0058, "CABLE", 12, step=0.02)
    for r in (0.19, 0.32, 0.43): q = gp(r, a + 0.01, 0.003); k.at(q[0], q[1], q[2], rz=a); k.lathe([(0, 0)], "BLACK", 3, cap=False) if False else k.box(-0.0022, 0.0022, -0.008, 0.010, -0.010, 0.014, "BLACK", 0.0015)
    k.at()
def rotor(k):
    """Five forward-swept blades on the outer shell of the motor. Turning is counter-clockwise from above: the leading edge (+angle) is low, so air goes up."""
    k.at(); k.lathe([(-0.12, 0.05), (-0.115, 0.084), (-0.105, 0.094), (0.030, 0.096), (0.036, 0.090), (0.038, 0.05)], "MOTOR", 48)
    uvs = []
    for b_ in range(BLADES):
        n, m = 16, 13; vs = []; a0 = TAU * b_ / BLADES
        for sd in (0, 1):
            for i in range(n):
                u = i / (n - 1); r = 0.092 + (R0 - 0.010 - 0.092) * u; cw = 0.86 - 0.10 * u + 0.06 * math.sin(math.pi * u); be = math.radians(39 - 23 * u ** 0.7); sw = -0.16 * math.sin(math.pi * min(1, u * 0.9)) + 0.36 * u * u; tip = 0.014 * max(0.0, (u - 0.92) / 0.08) ** 2
                rd = 1.0 - 0.10 * max(0.0, (u - 0.9) / 0.1) ** 2
                for j in range(m):
                    w = j / (m - 1) - 0.5; ww = w * rd; th = 0.0065 * (1 - (2 * w) ** 4) * (1.25 - 0.5 * u) + 0.0012
                    a = a0 + sw + cw * ww; vs.append((r * math.cos(a), r * math.sin(a), -ww * cw * r * math.tan(be) + 0.022 * (1 - 4 * w * w) * (0.5 + 0.5 * u) + tip + (sd - 0.5) * th))
        idx = lambda sd, i, j: sd * n * m + i * m + j; fs = [(idx(sd, i, j), idx(sd, i, j + 1), idx(sd, i + 1, j + 1), idx(sd, i + 1, j)) for sd in (0, 1) for i in range(n - 1) for j in range(m - 1)]
        for i in range(n - 1): fs += [(idx(0, i, j), idx(0, i + 1, j), idx(1, i + 1, j), idx(1, i, j)) for j in (0, m - 1)]
        fs += [(idx(0, n - 1, j), idx(0, n - 1, j + 1), idx(1, n - 1, j + 1), idx(1, n - 1, j)) for j in range(m - 1)]
        k.uvb = getattr(k, "uvb", {}); base = len(k.v); k.uvb.update({base + sd * n * m + i * m + j: (i / (n - 1), j / (m - 1)) for sd in (0, 1) for i in range(n) for j in range(m)}); k.add(vs, fs, "BLADE", smooth=True)
        k.at(0, 0, 0, rz=a0 + 0.05)
        for y, z in ((-0.030, 0.030), (0.022, -0.012)): k.box(0.094, 0.128, y - 0.010, y + 0.010, z - 0.002, z + 0.010, "BLADE", 0.003)
        k.at()
    # a balance weight clipped to one blade
    k.at(0, 0, 0, rz=TAU / BLADES + 0.10); k.box(0.33, 0.355, 0.02, 0.05, 0.010, 0.026, "ZINC", 0.003); k.at()
def uvset(o, d):
    l = o.data.uv_layers.new(name="UVMap")
    for lp, q in zip(o.data.loops, l.data): q.uv = d.get(lp.vertex_index, (0.5, 0.5))
def cutobj(name): o = bpy.data.objects[name]; return o
# ── a chiller: a deck with two rows of fans, leaning coils down both long sides, end panels, a skid ──
NROW = 7; X0, X1 = -PX * 1.5 - 0.03, PX * 0.5 + 0.13; YA, YB = -PY / 2 - PY, PY * (NROW - 1.5)                # the first row lies behind the camera
ZB = -2.45
def body(k):
    k.at()
    for xa, xb in ((X0 + 0.02, -PX * 1.5), (PX * 0.5, X1 - 0.02)): k.box(xa, xb, YA + 0.03, YB - 0.03, -0.045, 0.0, "DECK", 0.004)
    for x, s in ((X0, -1), (X1, 1)):
        k.box(min(x, x - s * 0.05), max(x, x - s * 0.05), YA, YB, -0.15, 0.004, "DECK", 0.006); k.box(min(x, x + s * 0.012), max(x, x + s * 0.012), YA, YB, -0.150, -0.135, "GALV", 0.003)
        for i in range(NROW * 3): onx(k, x, YA + 0.15 + i * (YB - YA - 0.3) / (NROW * 3 - 1), -0.06, s).hexa(0, 0, 0, "ZINC", 0.009, 0.008, i * 0.4, stud=0.004)
        k.at(); zt, zb = -0.16, -1.62; lean = 0.24; sx = lambda z: x - s * (0.02 + lean * (z - zt) / (zb - zt))
        def slab(y0, y1, z0, z1, d0, d1, mat):
            vs = [(sx(z) - s * d, y, z) for z in (z0, z1) for d in (d0, d1) for y in (y0, y1)]; k.add(vs, [(0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5)], mat)
        for r in range(NROW):
            y0, y1 = YA + r * PY + 0.035, YA + (r + 1) * PY - 0.035; slab(y0, y1, zt, zb, 0.075, 0.080, "DARK")
            nf = 74
            for i in range(nf): y = y0 + 0.05 + (y1 - y0 - 0.10) * (i + 0.5) / nf; slab(y - 0.0028, y + 0.0028, zt - 0.05, zb + 0.05, 0.022, 0.075, "FIN")
            for za, zc in ((zt, zt - 0.055), (zb + 0.055, zb)): slab(y0, y1, za, zc, 0.0, 0.08, "GALV")
            for ya, yb in ((y0, y0 + 0.05), (y1 - 0.05, y1)): slab(ya, yb, zt, zb, 0.0, 0.08, "GALV")
            for q in (0.33, 0.66): z = zt + (zb - zt) * q; slab(y0, y1, z + 0.012, z - 0.012, 0.006, 0.02, "GALV")
            slab(y1, y1 + 0.07, 0.0 + zt, zb, -0.012, 0.09, "DECK")
        k.box(min(x - s * 0.30, x - s * 0.24), max(x - s * 0.30, x - s * 0.24), YA, YB, ZB + 0.25, -1.60, "DECK", 0.004)
        for r in range(NROW):
            y0 = YA + r * PY + 0.05; k.box(*sorted((x - s * 0.24, x - s * 0.215)), y0, y0 + PY - 0.10, ZB + 0.30, -1.68, "DECK", 0.006); onx(k, x - s * 0.215, y0 + 0.10, -2.0, s).box(-0.02, 0.02, -0.05, 0.05, 0, 0.012, "BLACK", 0.003); k.at()
        k.box(*sorted((x - s * 0.34, x - s * 0.18)), YA, YB, ZB + 0.08, ZB + 0.26, "SKID", 0.006)
    # inside: sheets between the fan bays and down the middle, a floor
    for r in range(NROW + 1): y = YA + r * PY; k.box(X0 + 0.12, X1 - 0.12, y - 0.003, y + 0.003, -1.55, -0.03, "GALV", 0.001)
    k.box(-PX / 2 - 0.003, -PX / 2 + 0.003, YA, YB, -1.55, -0.03, "GALV", 0.001); k.box(X0 + 0.3, X1 - 0.3, YA, YB, -1.60, -1.55, "DARK")
    for y in (YA, YB): k.box(X0 + 0.02, X1 - 0.02, y - 0.02, y + 0.02, -1.62, -0.0, "DECK", 0.005); k.box(X0 + 0.28, X1 - 0.28, y - 0.02, y + 0.02, ZB + 0.2, -1.62, "DECK", 0.005)
    # an empty conduit rail between the two rows of fans, where the motor cables end
    k.box(-PX / 2 - 0.045, -PX / 2 + 0.045, YA, YB, 0.012, 0.055, "GALV", 0.004)
    for i in range(NROW * 2): k.at(-PX / 2, YA + 0.3 + i * PY / 2, 0.055); k.hexa(0, 0, 0, "ZINC", 0.007, 0.005, i, stud=0)
    k.at()
CHX = (0.0, 3.92, -3.92, 7.84); k = Kit(); body(k); ch = k.obj("chiller0"); [link("chiller%d" % i, ch.data, (x, 0.0 if i < 2 else 1.2, 0)) for i, x in enumerate(CHX) if i]
FANS = []; k = Kit(); fanbay(k, dents=((0.95, 0.40, 0.020, 0.075), (-2.2, 0.36, 0.010, 0.06)), cable_a=2.62); hero = k.obj("bay_hero"); k = Kit(); fanbay(k, dents=((2.4, 0.38, 0.012, 0.07),), cable_a=2.75); bay = k.obj("bay", (0, -50, 0)); bay.hide_render = True
k = Kit(); rotor(k); ro = k.obj("rotor", (0, 0, RIM - 0.050)); uvset(ro, k.uvb); FANS.append((ro, TURNS[0], 0.42)); nn = 0
for ci, cx in enumerate(CHX):
    for r in range(NROW):
        for q in (0, 1):
            y = -PY + r * PY + (0 if ci < 2 else 1.2); x = cx - q * PX
            if (ci, r, q) == (0, 1, 0): continue
            if (ci, r, q) == (0, 0, 0): k = Kit(); k.box(x - PX / 2, x + PX / 2, y - PY / 2, y + PY / 2 + 0.02, -0.02, 0.0, 'DECK', 0.001); k.obj('blank'); continue      # just under the lens: a plain plate, so no rim cuts into the lower edge
            nn += 1; b_ = link("bay%d" % nn, bay.data, (x, y, 0)); b_.rotation_euler = (0, 0, 0 if q == 0 else 0); FANS.append((link("rotor%d" % nn, ro.data, (x, y, RIM - 0.050)), TURNS[(nn * 5) % len(TURNS)], R.uniform(0, TAU)))

# ── the water line along the deck's edge for the spray cooling, with its brass ball valve (the gold) ──
k = Kit(); WX, WZ, VY = PX * 0.5 + 0.075, 0.150, 0.05; S_ = 1.55
k.at(WX, 0, WZ, rx=-math.pi / 2); k.lathe([(YA, 0.0175), (VY - 0.060 * S_, 0.0175)], "STAIN", 28); k.lathe([(VY + 0.060 * S_, 0.0175), (YB, 0.0175)], "STAIN", 28)
for y in (-0.42, 0.52, 1.7, 2.9, 4.1, 5.3):                                                                   # pipe clips on short posts, press fittings
    k.at(WX, y, 0); k.box(-0.022, 0.022, -0.018, 0.018, 0, 0.005, "ZINC", 0.001); k.lathe([(0.004, 0.006), (WZ - 0.02, 0.006)], "ZINC", 14); k.at(WX, y - 0.012, WZ, rx=-math.pi / 2); k.lathe([(0, 0.0225), (0.024, 0.0225)], "ZINC", 28, smooth=False); k.at(WX + 0.026, y, WZ); k.box(-0.006, 0.010, -0.012, 0.012, -0.005, 0.005, "ZINC", 0.001)
for y in (-0.22, 0.33, 2.2, 3.4): k.at(WX, y, WZ, rx=-math.pi / 2); k.lathe([(-0.03, 0.0195), (-0.028, 0.0215), (-0.020, 0.0225), (-0.012, 0.0195), (0.012, 0.0195), (0.020, 0.0225), (0.028, 0.0215), (0.03, 0.0195)], "STAIN", 28)
for y in (1.16, 2.32, 3.48): k.at(); k.tube([(WX, y, WZ), (WX + 0.05, y, WZ), (WX + 0.075, y, WZ - 0.03), (WX + 0.08, y, -0.10)], 0.007, "STAIN", 12)
k.at(); k.obj("waterline")
k = Kit()                                                                                                    # local z along the pipe
for s_ in (-1, 1):
    k.at(0, 0, 0, rx=0 if s_ > 0 else math.pi); k.lathe([(0.0, 0.0275), (0.010, 0.0270), (0.020, 0.0245), (0.028, 0.0215), (0.034, 0.0205)], "BRASS", 56, cap=False)
    k.lathe([(0.034, 0.0205), (0.0355, 0.0232), (0.037, 0.0242), (0.056, 0.0242), (0.0585, 0.0230), (0.060, 0.0205)], "BRASS", 6, smooth=False); k.lathe([(0.060, 0.0195), (0.0635, 0.0195), (0.0645, 0.018)], "BRASS", 40)
k.T = Matrix.Rotation(math.pi / 2, 4, 'X'); k.lathe([(0.018, 0.0150), (0.031, 0.0140), (0.033, 0.0125)], "BRASS", 40); k.lathe([(0.033, 0.0098), (0.036, 0.0104), (0.0405, 0.0104), (0.042, 0.0094)], "BRASS", 6, smooth=False); k.lathe([(0.042, 0.0052), (0.051, 0.0052)], "ZINC", 20)
vo = k.obj("valve", (WX, VY, WZ)); vo.scale = (S_,) * 3; vo.rotation_euler = (-math.pi / 2, 0, 0)
k = Kit(); k.at(0, 0, 0); k.box(-0.0095, 0.0095, -0.014, 0.030, 0.0430, 0.0460, "ZINC", 0.001); k.hexa(0, 0, 0.046, "ZINC", 0.0070, 0.0055, 0.2, stud=0.002)      # the lever, along the pipe: open
k.box(-0.0085, 0.0085, 0.028, 0.040, 0.0430, 0.0530, "ZINC", 0.0015); k.box(-0.0085, 0.0085, 0.038, 0.060, 0.0500, 0.0530, "ZINC", 0.001); k.at(0, 0.052, 0.0515, rx=-math.pi / 2); k.lathe([(0, 0.0085), (0.003, 0.0105), (0.060, 0.0105), (0.066, 0.0085), (0.068, 0.004)], "BLACK", 24); k.at(); lv = k.obj("lever", (WX, VY, WZ)); lv.scale = (S_,) * 3

# ── roof, pipe bridge, plant room, parapet, what lies beyond ─────────────────
k = Kit(); k.box(-60, 60, -8, 24.6, ZB - 0.3, ZB, "ROOF")
for i in range(30): k.box(2.05 - 0.62, 2.05 - 0.02, -1 + i * 0.62, -0.42 + i * 0.62, ZB, ZB + 0.05, "PAVE", 0.008)
for i in range(26): k.box(-60 + i * 4.7, -55.36 + i * 4.7, 24.3, 24.6, ZB, -0.55, "WALLP", 0.01); k.box(-60 + i * 4.7, -55.36 + i * 4.7, 24.2, 24.7, -0.55, -0.45, "GALV", 0.01)
for i in range(70):
    x = -60 + i * 1.6; k.bar((x, 24.0, ZB), (x, 24.0, 0.05), 0.045, "RAIL")
for z in (-0.45, 0.05): k.tube([(-60, 24.0, z), (60, 24.0, z)], 0.024, "RAIL", 10, cr=False)
k.obj("roof")
def flange(k, r, mat="VPAINT", bolts=8):
    for z in (-0.028, 0.004): k.lathe([(z, r + 0.075), (z + 0.002, r + 0.078), (z + 0.022, r + 0.078), (z + 0.024, r + 0.075)], mat, 40, smooth=False)
    T = k.T
    for i in range(bolts): k.T = T; a = TAU * i / bolts; k.hexa((r + 0.052) * math.cos(a), (r + 0.052) * math.sin(a), 0.028, "ZINC", 0.013, 0.012, a, stud=0.012)
    k.T = T
def lag(k, L_, r, seg=0.92):
    """Insulated pipe in rolled aluminium sheet: lap joints, bands."""
    k.lathe([(0, r), (L_, r)], "CLAD", 56); n = max(1, round(L_ / seg))
    for i in range(1, n): z = L_ * i / n; k.lathe([(z - 0.02, r), (z - 0.02, r + 0.005), (z + 0.02, r + 0.004), (z + 0.03, r)], "CLAD", 56, cap=False); k.lathe([(z - 0.16, r), (z - 0.16, r + 0.0035), (z - 0.145, r + 0.0035), (z - 0.145, r)], "ZINC", 56, cap=False)
k = Kit(); BY = 9.4                                                                                          # the bridge crosses behind the machines
for y, z, r in ((BY, 0.32, 0.19), (BY + 0.62, 0.32, 0.19), (BY + 0.30, 0.84, 0.12)): k.at(-16, y, z, ry=math.pi / 2); lag(k, 34, r)
for x in (-9.6, -5.88, -1.96, 1.98, 5.9, 9.8):
    k.at()
    for y in (BY - 0.32, BY + 0.94): k.box(x - 0.06, x + 0.06, y - 0.06, y + 0.06, ZB, 1.16, "SKID", 0.005); k.box(x - 0.11, x + 0.11, y - 0.11, y + 0.11, ZB, ZB + 0.02, "SKID", 0.003)
    for z in (0.02, 0.65): k.box(x - 0.05, x + 0.05, BY - 0.45, BY + 1.07, z, z + 0.10, "SKID", 0.005)
    k.bar((x, BY - 0.32, -0.7), (x, BY + 0.30, 0.02), 0.05, "SKID")
# two risers from the aisle beside the hero up to the bridge, each with a flanged butterfly valve and its handwheel gearbox
for x, y, r, ty in ((1.55, 5.1, 0.125, BY), (2.02, 5.9, 0.125, BY + 0.62), (-2.42, 6.3, 0.125, BY), (5.55, 5.4, 0.125, BY)):
    k.at(x, y, ZB); lag(k, 2.02, r); k.at(x, y, ZB + 2.02); k.lathe([(0, 0.085), (0.34, 0.085)], "VPAINT", 40); k.at(x, y, ZB + 2.10); flange(k, 0.085); k.at(x, y, ZB + 2.28); flange(k, 0.085)
    k.at(x, y, ZB + 2.19); k.lathe([(-0.045, 0.135), (0.045, 0.135)], "VPAINT", 40, smooth=False); k.T = Matrix.Translation((x, y, ZB + 2.19)) @ Matrix.Rotation(-math.pi / 2 - 0.35, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'Y'); k.lathe([(0.12, 0.022), (0.27, 0.022)], "VPAINT", 20); k.box(-0.055, 0.055, -0.07, 0.07, 0.26, 0.35, "VPAINT", 0.014)
    k.lathe([(0.35, 0.011), (0.43, 0.011)], "ZINC", 14); k.tube([(0.115 * math.cos(TAU * i / 40), 0.115 * math.sin(TAU * i / 40), 0.42) for i in range(41)], 0.011, "SKID", 12, cr=False)
    for i in range(4): a = TAU * i / 4 + 0.4; k.bar((0.012 * math.cos(a), 0.012 * math.sin(a), 0.42), (0.112 * math.cos(a), 0.112 * math.sin(a), 0.42), 0.012, "SKID")
    k.at(x, y, ZB + 2.36); k.lathe([(0, r), (0.14, r)], "CLAD", 40); pts = [(x, y, ZB + 2.50), (x, y, 0.13), (x, y + 0.04, 0.26), (x, y + 0.16, 0.32), (x, y + 0.35, 0.32), (x, ty - 0.1, 0.32)]; k.at(); k.tube(pts, r, "CLAD", 40)
# gate valves in the front pipe of the bridge: flanges, a bellied body, a yoke and a handwheel on a rising stem
for x in (-0.95, 3.35, 7.9):
    for d in (-0.27, 0.27): k.at(x + d, BY, 0.32, ry=math.pi / 2); flange(k, 0.15, bolts=10)
    k.at(x, BY, 0.32, ry=math.pi / 2); k.lathe([(-0.26, 0.13), (-0.14, 0.14), (-0.08, 0.20), (0.08, 0.20), (0.14, 0.14), (0.26, 0.13)], "VPAINT", 40); k.at(x, BY, 0.32)
    k.lathe([(0.10, 0.125), (0.27, 0.115), (0.275, 0.165), (0.30, 0.165), (0.302, 0.165), (0.33, 0.165), (0.335, 0.10), (0.40, 0.06), (0.44, 0.055)], "VPAINT", 40)
    for i in range(8): a = TAU * i / 8; k.at(x + 0.142 * math.cos(a), BY + 0.142 * math.sin(a), 0.65); k.hexa(0, 0, 0, "ZINC", 0.013, 0.012, a, stud=0.012)
    k.at(x, BY, 0.32)
    for sx in (-1, 1): k.tube([(sx * 0.085, 0, 0.34), (sx * 0.085, 0, 0.50), (sx * 0.06, 0, 0.60), (sx * 0.02, 0, 0.63)], 0.017, "VPAINT", 12)
    k.lathe([(0.60, 0.042), (0.66, 0.042), (0.665, 0.03)], "VPAINT", 24); k.lathe([(0.42, 0.016), (0.86, 0.016), (0.864, 0.010)], "ZINC", 16); k.tube([(0.19 * math.cos(TAU * i / 48), 0.19 * math.sin(TAU * i / 48), 0.655) for i in range(49)], 0.016, "SKID", 14, cr=False)
    for i in range(5): a = TAU * i / 5; k.tube([(0.03 * math.cos(a), 0.03 * math.sin(a), 0.645), (0.10 * math.cos(a), 0.10 * math.sin(a), 0.632), (0.185 * math.cos(a), 0.185 * math.sin(a), 0.655)], 0.011, "SKID", 10)
k.at(); k.obj("pipes")
# the plant room: ribbed steel on a concrete foot, louvres, a door, one bulkhead lamp
k = Kit(); PW, PX0, PX1, PH = 13.6, 3.3, 24.0, 2.05; pr = []; n = 74; p = (PX1 - PX0) / n
for i in range(n): b_ = PX0 + i * p; pr += [(b_, 0.0), (b_ + 0.5 * p, 0.0), (b_ + 0.6 * p, 0.04), (b_ + 0.9 * p, 0.04)]
m = len(pr); k.add([(x, PW - y, z) for z in (ZB + 0.5, PH) for x, y in pr], [(i, i + 1, m + i + 1, m + i) for i in range(m - 1)], "WALLP"); k.box(PX0 - 0.0, PX1, PW + 0.01, PW + 6, ZB, PH - 0.02, "WALLP")
k.box(PX0 - 0.08, PX1, PW - 0.10, PW + 6.1, PH, PH + 0.16, "TRIM", 0.01); k.box(PX0 - 0.03, PX0 + 0.12, PW - 0.07, PW + 0.1, ZB, PH, "TRIM", 0.006); k.box(PX0, PX1, PW - 0.08, PW + 0.1, ZB, ZB + 0.5, "CONC", 0.01)
for x0 in (4.0, 8.9, 10.9):
    x1 = x0 + 1.7; k.box(x0 - 0.06, x1 + 0.06, PW - 0.09, PW, -1.0, 1.30, "TRIM", 0.008); k.box(x0, x1, PW - 0.095, PW - 0.085, -0.94, 1.24, "DARK", 0.0)
    for i in range(19): z = -0.91 + i * 0.11; k.add([(x0, PW - 0.14, z), (x1, PW - 0.14, z), (x1, PW - 0.09, z + 0.10), (x0, PW - 0.09, z + 0.10), (x0, PW - 0.135, z - 0.012), (x1, PW - 0.135, z - 0.012)], [(0, 1, 2, 3), (0, 1, 5, 4)], "LOUV")
LX, LZ = 6.75, 1.52
k.T = Matrix.Translation((LX, PW - 0.045, LZ)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); k.lathe([(0, 0.115), (0.03, 0.118), (0.045, 0.105)], "TRIM", 40); k.lathe([(0.045, 0.088), (0.09, 0.084), (0.125, 0.062), (0.14, 0.03)], "LGLASS", 36); k.lathe([(0.045, 0.022), (0.075, 0.034), (0.10, 0.030), (0.112, 0.014)], "BULB", 24)
for i in range(3): a = math.pi * i / 3; k.tube([(0.10 * math.cos(a), 0.10 * math.sin(a), 0.04), (0.098 * math.cos(a), 0.098 * math.sin(a), 0.09), (0.06 * math.cos(a), 0.06 * math.sin(a), 0.142), (0, 0, 0.15), (-0.06 * math.cos(a), -0.06 * math.sin(a), 0.142), (-0.098 * math.cos(a), -0.098 * math.sin(a), 0.09), (-0.10 * math.cos(a), -0.10 * math.sin(a), 0.04)], 0.0045, "RAIL", 8)
k.at(); k.box(LX - 0.55, LX + 0.55, PW - 0.09, PW, ZB + 0.1, 0.10, "TRIM", 0.01); k.tube([(LX, PW - 0.07, LZ + 0.12), (LX, PW - 0.07, PH)], 0.013, "CABLE", 8, cr=False)
for x, h, r in ((5.2, 2.0, 0.20), (9.6, 1.4, 0.26), (10.5, 1.4, 0.26)): k.at(x, PW + 2.2, PH); k.lathe([(0, r + 0.08), (0.06, r + 0.08), (0.08, r), (h, r), (h, r + 0.03), (h + 0.03, r + 0.03), (h + 0.03, r - 0.03)], "GALV", 36); k.at(x, PW + 2.2, PH + h + 0.16); k.lathe([(0, r + 0.12), (0.02, r + 0.13), (0.14, 0.03)], "GALV", 36)
k.at(); k.obj("plantroom")
k = Kit()                                                                                                    # beyond the roof: the next hall of the site, low hills
k.box(-46, -9, 74, 110, -14, 4.2, "BLOCK"); k.box(-46.3, -8.7, 73.7, 110, 4.2, 4.8, "TRIM")
for i in range(18): k.box(-45 + i * 2.05, -44.9 + i * 2.05, 73.8, 74, -14, 4.2, "BLOCK")
for i in range(6): x = -42 + i * 5.4; k.box(x, x + 3.6, 78, 82, 4.8, 6.7, "BLOCK", 0.05); [(k.at(x + 0.9 + q * 1.8, 80, 6.7), k.lathe([(0, 0.8), (0.5, 0.8), (0.55, 0.9)], "BLOCK", 24), k.at()) for q in (0, 1)]
for x, w in ((-40.6, 1.2), (-26.3, 1.2), (-24.2, 1.2), (-14.0, 1.2)): k.box(x, x + w, 73.6, 73.75, -3.0, -2.0, "FARWIN", 0.0)
vs = []; n = 160
for i in range(n + 1): x = -900 + i * 11.25; h = 10 + 9 * math.sin(i * 0.071 + 1) + 5 * math.sin(i * 0.19) + 1.5 * math.sin(i * 0.57); vs += [(x, 760, -60), (x, 760, h)]
k.add(vs, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)], "HILL"); k.box(-900, 900, 111, 760, -15, -14, "HILL", 0.0); k.obj("beyond")

# ── light: overcast blue hour, one warm lamp ─────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
WARM = (1.0, 0.72, 0.42)
area("service_key", WARM, 82, 0.85, (3.3, 2.7, 2.1), (0.05, 0.0, 0.2), spread=70)                            # the same warm lamp's twin on a mast just out of frame, raking over the hero from behind
area("lamp", WARM, 140, 0.18, (LX, PW - 0.24, LZ - 0.02), (LX, PW - 1.2, LZ - 1.4), spread=170)
area("aisle", (1.0, 0.78, 0.52), 130, 0.4, (1.35, 4.4, 0.04), (2.3, 2.2, -0.75), spread=120)
area("inside", (0.62, 0.80, 1.0), 1.2, 0.6, (0.0, -0.45, -1.3), (0.1, 0.3, 0.0), sy=0.2)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; s = sep(N, L, D)
rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, s[2], -0.05, 1.0, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#5b6b76"), (0.055, "#8496a1"), (0.12, "#6b8191"), (0.26, "#4d6577"), (1.0, "#3a5063")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
cl = noise(N, L, scaled(N, L, D, (1.0, 1.0, 3.0)), 3.4, 5.0, 0.52); L.new(mix(N, L, rng(N, L, cl, 0.40, 0.66, 0.0, 0.75), rp.outputs[0], lin("#3a4a57")), N["Background"].inputs[0]); N["Background"].inputs[1].default_value = 1.58

# ── everything that moves, as functions of the frame ─────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.05; cam.clip_end = 3000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 28; cam.dof.aperture_fstop = 2.2
CAM0 = Vector((-0.76, -1.52, 1.03)); YAW, PITCH = math.radians(29.0), math.radians(-15.2); FOCUS = Vector((0.03, 0.02, RIM + 0.02))
DIRC = Vector((math.sin(YAW) * math.cos(PITCH), math.cos(YAW) * math.cos(PITCH), math.sin(PITCH))); AIM = CAM0 + DIRC * 3.4; SIDE = Vector((math.cos(YAW), -math.sin(YAW), 0))
def cam_at(f):
    ph = TAU * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    loc = CAM0 + DIRC * (0.05 * push) + SIDE * (0.045 * math.sin(ph)) + Vector((0, 0, 0.015 * push)); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1)))
def fan_at(i, f): return FANS[i][2] + TAU * FANS[i][1] * (f - 1) / NF
def key_at(n, c, f): a = TAU * n * (f - 1) / NF; return math.sin(a) if c else math.cos(a)
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1)
    print("camera |301-1| %.2e m; %d fans, all whole turns: %s; hero %.1f deg a frame, fastest %.1f, blade spacing %.0f" % ((a[0] - b[0]).length, len(FANS), all(abs((fan_at(i, NF + 1) - fan_at(i, 1)) / TAU - FANS[i][1]) < 1e-9 for i in range(len(FANS))), 360 * TURNS[0] / NF, 360 * max(TURNS) / NF, 360 / BLADES)); raise SystemExit(0)
prev = None
for f in range(-1, NF + 4):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
for i, (o, _t, _p) in enumerate(FANS):                                                                        # a straight line in angle: two keys, linear
    for f in (-1, NF + 3): o.rotation_euler = (0, 0, fan_at(i, f)); o.keyframe_insert("rotation_euler", frame=f)
def curves(ad):
    act = ad.action
    for la in act.layers:
        for st in la.strips:
            for cb in st.channelbags: yield from cb.fcurves
for o, _t, _p in FANS:
    for fc in curves(o.animation_data):
        for q in fc.keyframe_points: q.interpolation = 'LINEAR'

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.06; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 0; cy.transparent_max_bounces = 6
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = not A.no_blur; sc.render.motion_blur_shutter = SHUT; sc.render.motion_blur_position = 'CENTER'
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
if A.border:
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = [float(v) for v in A.border.split(",")]
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = 0.4
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
