"""embassy-security-gate, Blender Cycles: the lock and brass lever of a forged iron gate, an intercom and a security camera on
the stone pier beside it, sharp; a stately stone entrance with columns and a lit doorway, soft behind. Evening. Nobody is seen.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Every moving part is a pure function of the frame:
  - the security camera pans across and back once, with a rest at each end;
  - leaves between the street lamp and the gate sway, so their shadows move over stone and iron (whole cycles);
  - the plain, unlit cloth on the facade's pole and the porch lantern move in the same light wind (whole cycles);
  - the viewpoint drifts on a closed ellipse.
Gold appears once: the worn brass lever and its rose.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.

Units are metres, at real size. The gate stands in the plane y = 0, the premises lie toward +y, the ground is z = 0.
The building is invented. No texture files, logos, plaques, arms, national colours or letters.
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

def powell(name, col, rough, met=0.0, emit=None):
    m = plain(name, col, rough, met); b = m.node_tree.nodes["Principled BSDF"]
    if emit: b.inputs["Emission Color"].default_value = lin(emit[0]); b.inputs["Emission Strength"].default_value = emit[1]; m.cycles.emission_sampling = 'NONE'
    return m
def attr(N, n): a = N.new("ShaderNodeAttribute"); a.attribute_name = n; return a.outputs["Fac"]
def iron(name="iron", amount=1.0):
    """A gate that is kept painted: black gloss over an older grey coat over dark bare iron. The chips are nested contours of one noise,
    so each coat shows as a thin rim; the attribute 'wear' (edges, 1 = a sharp edge; joints, above 1) brings them on. Rust: only a few
    small, dull brown spots, where a joint has lost its paint."""
    m, N, L, b = new_mat(name); P = ocoord(N); w = attr(N, "wear"); G = geo(N)
    n = noise(N, L, P, 62.0, 7.0, 0.62); patch = noise(N, L, P, 9.0, 3.0, 0.55); fine = noise(N, L, P, 520.0, 3.0, 0.6); drip = noise(N, L, scaled(N, L, P, (1, 1, 0.05)), 90.0, 4.0, 0.6)
    k = mth(N, L, 'ADD', mth(N, L, 'ADD', n, mth(N, L, 'MULTIPLY', mth(N, L, 'MINIMUM', w, 0.95), 0.135 * amount)), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', patch, 0.5), 0.34))
    e1, e2, e3 = (rng(N, L, k, a, a + 0.006, 0.0, 1.0) for a in (0.655, 0.672, 0.688))
    dust = mth(N, L, 'MULTIPLY', rng(N, L, drip, 0.42, 0.68, 0.0, 0.45), rng(N, L, patch, 0.35, 0.65, 0.3, 1.0))
    c = mix(N, L, dust, lin("#101214"), lin("#25251f")); c = mix(N, L, e1, c, lin("#343836")); c = mix(N, L, e2, c, lin("#1d1d1e"))
    c = mix(N, L, e3, c, mix(N, L, rng(N, L, fine, 0.35, 0.65, 0.0, 1.0), lin("#1c1c1d"), lin("#3d3b38")))      # rubbed bare iron
    spot = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', e3, rng(N, L, w, 1.15, 1.5, 0.0, 1.0)), rng(N, L, noise(N, L, P, 150.0, 3.0, 0.6), 0.52, 0.60, 0.0, 0.85)); c = mix(N, L, spot, c, lin("#3a2617"))
    stain = mth(N, L, 'MULTIPLY', rng(N, L, w, 1.05, 1.8, 0.0, 0.35), rng(N, L, drip, 0.36, 0.60, 0.15, 1.0)); c = mix(N, L, stain, c, lin("#1f1a16")); L.new(c, b.inputs["Base Color"])
    r = mth(N, L, 'ADD', rng(N, L, patch, 0.3, 0.7, 0.24, 0.40), mth(N, L, 'MULTIPLY', dust, 0.35)); r = mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', mth(N, L, 'MAXIMUM', e1, stain), 0.32)); L.new(r, b.inputs["Roughness"])
    depth = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', mth(N, L, 'ADD', mth(N, L, 'ADD', e1, e2), e3), -0.33), mth(N, L, 'MULTIPLY', fine, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', e3, 0.45), 0.06)))
    ham = noise(N, L, P, 44.0, 2.0, 0.5); h1 = N.new("ShaderNodeBump"); h1.inputs["Strength"].default_value = 0.55; h1.inputs["Distance"].default_value = 0.0016; L.new(ham, h1.inputs["Height"])
    bump(N, L, b, depth, 0.0007, 1.0, h1.outputs[0]); return m
def stone(name="stone", close=True, tint=("#6b6862", "#514f4a"), scale=1.0):
    """Limestone: grey-buff, darker where water runs, pitted. Close up its shape is real geometry; far off, only colour."""
    m, N, L, b = new_mat(name); P = ocoord(N); big = noise(N, L, P, 4.0 * scale, 5.0, 0.62); mid = noise(N, L, P, 30.0 * scale, 5.0, 0.66); run = noise(N, L, scaled(N, L, P, (1, 1, 0.07)), 26.0 * scale, 4.0, 0.62)
    c = mix(N, L, rng(N, L, big, 0.32, 0.68, 0.0, 1.0), lin(tint[0]), lin(tint[1])); c = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, run, 0.46, 0.66, 0.0, 0.62), rng(N, L, big, 0.35, 0.6, 0.4, 1.0)), c, lin("#35322b"))
    c = mix(N, L, rng(N, L, mid, 0.52, 0.70, 0.0, 0.35), c, lin("#7e7b75"))
    if close:
        fine = noise(N, L, P, 420.0, 4.0, 0.7); c = mix(N, L, attr(N, "pit"), c, lin("#26231d")); c = mix(N, L, rng(N, L, fine, 0.4, 0.68, 0.0, 0.30), c, lin("#4a453a")); bump(N, L, b, fine, 0.0006, 0.75)
    L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.88; b.inputs["Specular IOR Level"].default_value = 0.3; return m
def brass(name="brass"):
    """Handled brass: one even tone, a soft polish, fine rubbing marks along the lever; dull only at its root (attribute 'tarn')."""
    m, N, L, b = new_mat(name); P = ocoord(N); t = attr(N, "tarn"); g = noise(N, L, scaled(N, L, P, (0.10, 1, 1)), 900.0, 3.0, 0.6); s = noise(N, L, P, 120.0, 3.0, 0.6)
    b.inputs["Metallic"].default_value = 1.0; L.new(mix(N, L, t, lin("#d3a552"), lin("#4a3213")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, 0.21, 0.25), rng(N, L, s, 0.45, 0.7, 0.0, 0.03)), mth(N, L, 'MULTIPLY', t, 0.22)), b.inputs["Roughness"]); bump(N, L, b, g, 0.00005, 0.5); return m
def glow(name, col, k):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = lin(col); e.inputs[1].default_value = k
    L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
def hallway():
    """The lit hall seen through the open door: brighter toward its ceiling lamp."""
    m = glow("hall_wall", "#ffffff", 1.25); N, L = m.node_tree.nodes, m.node_tree.links; e = next(n for n in N if n.type == 'EMISSION'); L.new(mix(N, L, rng(N, L, sep(N, L, ocoord(N))[2], 1.0, 4.0, 0.0, 1.0), lin("#8f6034"), lin("#efc48c")), e.inputs[0]); return m
MATS = dict(IRON=iron(), STONE=stone(), FAR=stone("far_stone", False, ("#8f8775", "#7a7263"), 0.25), BRASS=brass(), DARK=plain("dark", "#020202", 0.9, spec=0.0),
            PANEL=metal("panel", "#44484a", 0.36, var=0.05, scale=300.0, tarnish="#3a3937", tk=0.5, stretch=(1, 1, 0.03)), SCREW=metal("screws", "#7d7f80", 0.33), WORN=metal("worn_steel", "#77756f", 0.36, scale=150.0, tarnish="#2e2a26", tk=0.6), BOLT=metal("bolt", "#2b2a29", 0.42, var=0.08, scale=260.0, stretch=(.05, 1, 1)), RUBBER=plain("rubber", "#0b0c0d", 0.55),
            CAM=metal("cam_shell", "#585e61", 0.42, var=0.07, scale=90.0, tarnish="#2c2d2c", tk=0.55, met=0.0, bmp=0.0002), CAMD=plain("cam_dark", "#0c0d0e", 0.35), GLASS=plain("lens_glass", "#020304", 0.05, spec=0.9), BUTTON=metal("button", "#6f7274", 0.32, scale=200.0, tk=0.12),
            DOOR=plain("door", "#15201d", 0.35), WARM=hallway(), PANE=glow("panes", "#b58a5c", 0.36), DIM=glow("dim_panes", "#2c3a44", 0.35), LAMP=glow("lamp", "#ffc888", 3.2), WOOD=plain("frame", "#56544c", 0.6), PAVE=stone("paving", False, ("#4a4842", "#33322e"), 0.4),
            BOLL=plain("bollard", "#0b0c0d", 0.35), LEAF=plain("leaf", "#1b2412", 0.6), CLOTH=plain("cloth", "#2b343c", 0.85, spec=0.1), HEDGE=plain("hedge", "#10160e", 0.9), SLATE=plain("roof", "#1a1e21", 0.7))

# ── forged iron: every bar is swept along a path in a plane y = const, with worn corners as an attribute ──
R0 = random.Random(4)
def fbm(shape, scale, seed, octs=4, gain=0.5):
    """Smooth random relief on a grid, mean 0, about +-1; scale = the largest lump in cells."""
    from PIL import Image
    r = np.random.default_rng(seed); o = np.zeros(shape); a = 1.0
    for _ in range(octs):
        n = (max(2, int(shape[0] / scale) + 2), max(2, int(shape[1] / scale) + 2)); o += a * np.asarray(Image.fromarray(r.standard_normal(n).astype(np.float32)).resize((shape[1], shape[0]), Image.BICUBIC)); a *= gain; scale = max(1.5, scale / 2)
    return o / 1.6
class Forge:
    def __init__(s): s.v, s.f, s.w, s.n = [], [], [], 0
    def sweep(s, path, w, t, y=0.0, r=0.0022, twist=0.0, rough=0.0006, joints=(), taper=None):
        """path = [(x, z)], densely spaced; w = width in the plane, t = thickness toward the lens. twist = turns per metre."""
        p = np.array(path, float); m = len(p); d = np.gradient(p, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]; run = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
        sec, wr = [], []
        for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for q in (0, 22.5, 45, 67.5, 90): a = math.radians(a0 + q); sec.append((sx * (w / 2 - r) + r * math.cos(a), sy * (t / 2 - r) + r * math.sin(a))); wr.append(1.0 if 0 < q < 90 else 0.6)
            nx, ny = ((0, 1), (-1, 0), (0, -1), (1, 0))[a0 // 90]                       # points along the next flat side
            for k in (0.25, 0.5, 0.75):
                A_ = np.array(sec[-1 if k == 0.25 else -1 - int(k * 4 - 1)]); L_ = (w - 2 * r) if ny else (t - 2 * r); q_ = np.array(A_) + np.array((-ny, nx)) * L_ * k; sec.append(tuple(q_)); wr.append(0.0)
        sec = np.array(sec); wr = np.array(wr); c = len(sec); jit = fbm((m, c), 9, R0.randrange(9999), 2) * rough; jit = (jit + np.roll(jit, c // 2, 1)) * 0.6; bend = fbm((m, 2), 40, R0.randrange(9999), 1) * rough * 1.2
        sc_ = np.ones(m) if taper is None else np.interp(run / run[-1], *taper)
        an = 2 * math.pi * twist * run; ca, sa = np.cos(an)[:, None], np.sin(an)[:, None]; k = (1 + jit / (min(w, t) / 2)) * sc_[:, None]
        a, b = (sec[:, 0] * ca - sec[:, 1] * sa) * k + bend[:, :1], (sec[:, 0] * sa + sec[:, 1] * ca) * k + bend[:, 1:]
        V = np.stack([p[:, :1] + d[:, 1:] * a, y + b, p[:, 1:] - d[:, :1] * a], -1).reshape(-1, 3); W_ = np.repeat(wr[None], m, 0)
        for jx, jz, jr, amt in joints: W_ = W_ + amt * np.exp(-(np.hypot(p[:, 0] - jx, p[:, 1] - jz) / jr) ** 2)[:, None]
        i = s.n + np.arange(m * c).reshape(m, c); j = np.roll(i, -1, 1); s.f += np.stack([i[:-1], i[1:], j[1:], j[:-1]], -1).reshape(-1, 4).tolist(); s.f += [i[0].tolist(), i[-1][::-1].tolist()]
        s.v.append(V); s.w.append(W_.ravel()); s.n += m * c
    def line(s, a, b, w, t, **k): n = max(3, int(math.dist(a, b) / 0.004)); s.sweep([(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)], w, t, **k)
    def obj(s, name, mat="IRON"):
        me = bpy.data.meshes.new(name); me.from_pydata(np.concatenate(s.v).tolist(), [], s.f); me.materials.append(MATS[mat]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        at = me.attributes.new("wear", 'FLOAT', 'POINT'); at.data.foreach_set("value", np.concatenate(s.w).astype(np.float32)); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
def sheet(name, x, z, h, y0, mat, attrs, keep=None):
    """A height field facing the lens: h metres toward -y."""
    X, Z = np.meshgrid(x, z); V = np.stack([X, y0 - h, Z], -1).reshape(-1, 3); nx, nz = len(x), len(z); i = np.arange(nx * nz).reshape(nz, nx); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1)
    q = q.reshape(-1, 4) if keep is None else q[keep[:-1, :-1] | keep[1:, 1:]]; me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], q.tolist()); me.materials.append(MATS[mat]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    for k, a in attrs.items(): at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set("value", np.asarray(a, np.float32).ravel())
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
def rr(X, Z, cx, cz, hx, hz, r):
    x, y = np.abs(X - cx) - hx + r, np.abs(Z - cz) - hz + r; return -(np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r)
def edge(d, h, R): q = np.clip(d, 0, R); return h - R + np.sqrt(np.maximum(R * R - (R - q) ** 2, 0))

# ── the gate ─────────────────────────────────────────────────────────────────
LZ = 1.055; F = Forge(); BAY = 0.118; RAIL = 0.925
F.line((0.095, 0.55), (0.095, 1.62), 0.038, 0.030, joints=[(0.095, RAIL, .03, 1.1), (0.095, LZ + .10, .022, .8), (0.095, LZ - .10, .022, .8)])      # the lock stile
F.line((0.150, 0.55), (0.150, 1.62), 0.040, 0.040, y=0.004, joints=[(0.15, LZ, .05, .8)])                                                  # the fixed jamb on the pier
xs = [-0.082 - BAY * i for i in range(11)]
for i, x in enumerate(xs):
    tw = i % 2 == 1; j = [(x, RAIL, .024, 1.3)]
    if tw:                                                                                          # every second bar is twisted cold over a hand's length
        F.line((x, 0.55), (x, 1.02), 0.018, 0.018, joints=j); n = 70; F.sweep([(x, 1.018 + 0.150 * k / n) for k in range(n + 1)], 0.018, 0.018, twist=10.0 / 0.75 * 0.75, joints=[(x, 1.02, .012, .7), (x, 1.165, .012, .7)], rough=0.0002); F.line((x, 1.166), (x, 1.62), 0.018, 0.018)
    else: F.line((x, 0.55), (x, 1.62), 0.018, 0.018, joints=j + ([(x, LZ + .06, .02, .6)] if i == 0 else []))
F.line((-1.4, RAIL), (0.078, RAIL), 0.034, 0.012, y=-0.014, rough=0.0005, joints=[(x, RAIL, .020, 1.2) for x in xs] + [(0.075, RAIL, .02, 1.5)])      # the lock rail, let over the bars
F.line((-1.4, RAIL), (0.078, RAIL), 0.034, 0.012, y=0.014)
def scroll(cx, cz, r0, turns, start, sx, lead):
    """A C-scroll: a spiral that opens into a straight lead."""
    pts = []; n = int(turns * 90)
    for k in range(n + 1): a = start + 2 * math.pi * turns * k / n; r = 0.0055 + (r0 - 0.0055) * (k / n) ** 1.15; pts.append((cx + sx * r * math.cos(a), cz + r * math.sin(a)))
    return pts
for i in range(0, 10):                                                                                 # a row of scrolls standing on the lock rail? below it: pairs, back to back, in each bay
    xm = (xs[i] + (xs[i - 1] if i else xs[0] + BAY)) / 2 if i else None
    if xm is None: continue
    for s_ in (1, -1):
        cx = xm + s_ * 0.0245; cz = RAIL - 0.0413
        F.sweep(scroll(cx, cz, 0.0235, 1.55, 0.4 * math.pi, s_, 0), 0.0065, 0.016, r=0.0018, rough=0.0003, joints=[(cx, cz + .024, .012, 1.0)])
F.obj("ironwork")

# rivets through the rail, at each bar; the collars
K = Kit()
def rivet(x, y, z, r, mat="IRON"): K.face((x, y, z), (1, 0, 0), (0, -1, 0)); K.lathe([(0, r), (r * .25, r * .97), (r * .5, r * .78), (r * .66, r * .45), (r * .72, 0.0001)], mat, 20)
for x in xs: rivet(x + R0.uniform(-.001, .001), -0.0195, RAIL + R0.uniform(-.001, .001), 0.0062)
# the lock case: a forged plate with a hammered face, its folded sides, a raised border, six rivets
gx, gz = np.arange(-0.081, 0.0805, 0.0008), np.arange(LZ - 0.105, LZ + 0.1055, 0.0008); X, Z = np.meshgrid(gx, gz)
d = rr(X, Z, 0, LZ, 0.079, 0.103, 0.007); h = edge(d, 0.046, 0.0045) + fbm(X.shape, 26, 3, 3) * 0.00055 * np.clip(d / .006, 0, 1)
inner = rr(X, Z, 0, LZ, 0.0655, 0.0895, 0.004); h -= 0.0028 * np.clip(inner / 0.0022, 0, 1); lip = np.exp(-(inner / .0022) ** 2)
w = np.exp(-((d - .0015) / .0022) ** 2) * 1.0 + lip * 0.75
for rx in (-.0715, .0715):
    for rz in (-.0955, 0, .0955): w += 0.8 * np.exp(-(np.hypot(X - rx, Z - LZ - rz) / .010) ** 2)
w += 0.55 * np.exp(-(np.hypot((X - .036) / .8, Z - LZ + .045) / .020) ** 2) + 0.9 * np.clip((LZ - .085 - Z) / .02, 0, 1)
sheet("lock_face", gx, gz, np.where(d > 0, h, 0), -0.0005, "IRON", dict(wear=w), d > 0)
K.T = Matrix.Identity(4); K.box(-0.0785, 0.0785, -0.0400, 0.020, LZ - 0.1025, LZ + 0.1025, "IRON", 0.004)
for rx in (-.0722, .0722):
    for rz in (-.0962, 0, .0962): rivet(rx, -0.0455, LZ + rz, 0.0056)
# bolt and strike across the 11 mm gap; the strike plate on the jamb with two slotted screws
K.T = Matrix.Identity(4); K.box(0.076, 0.136, -0.030, -0.016, LZ + 0.000, LZ + 0.021, "BOLT", 0.0015); K.box(0.128, 0.171, -0.0225, -0.016, LZ - 0.048, LZ + 0.062, "IRON", 0.0016); K.box(0.124, 0.146, -0.036, -0.020, LZ - 0.016, LZ + 0.036, "IRON", 0.0025)
for z in (-.037, .051): K.face((0.158, -0.0225, LZ + z), (1, 0, 0), (0, -1, 0)); K.lathe([(0, .0055), (.0012, .0052), (.0020, .0040), (.0022, .0001)], "SCREW", 24)
# keyhole: an iron escutcheon, the hole, a pear-shaped cover hung to one side on its pin
kx, kz = 0.036, LZ - 0.047; K.face((kx, -0.0430, kz), (1, 0, 0), (0, -1, 0)); K.lathe([(0, .0195), (.0030, .0192), (.0042, .0175), (.0046, .0150), (.0038, .0125), (.0036, .0001)], "WORN", 48)
K.lathe([(.0037, .0052), (.0040, .0001)], "DARK", 24); K.box(-.0024, .0024, -.0118, 0, .0036, .0040, "DARK", 0.0001)
K.obj("lock_parts")
# the brass lever: a turned rose, a neck, and a thick swept lever that ends in a small curl toward the lens
sx_, sz_ = 0.036, LZ + 0.026; bv, bf, bt = [], [], []
def ring_strip(rings, tarn):
    n0 = len(bv); c = len(rings[0]); [bv.extend(r) for r in rings]; [bt.extend([t] * c) for t in tarn]
    for i in range(len(rings) - 1): bf.extend([(n0 + i * c + k, n0 + i * c + (k + 1) % c, n0 + (i + 1) * c + (k + 1) % c, n0 + (i + 1) * c + k) for k in range(c)])
    bf.append(tuple(n0 + k for k in range(c))[::-1]); bf.append(tuple(n0 + (len(rings) - 1) * c + k for k in range(c)))
def turned(prof): ring_strip([[(sx_ + r * math.cos(a), -0.0428 - z, sz_ + r * math.sin(a)) for a in (2 * math.pi * k / 72 for k in range(72))] for z, r, _ in prof], [t for *_, t in prof])
turned([(0, .0262, .9), (.0012, .0270, .5), (.0030, .0274, 0), (.0046, .0268, 0), (.0058, .0250, 0), (.0062, .0228, .15), (.0058, .0208, .55), (.0064, .0190, .25), (.0082, .0172, 0), (.0100, .0150, 0), (.0112, .0128, .2), (.0116, .0112, .7), (.0140, .0100, .35), (.0200, .0094, .05), (.0300, .0096, 0), (.0385, .0108, 0), (.0420, .0112, 0)])
ctl = [(0.006, -.0440, 0.0, .0104, .0112), (-.004, -.0462, .0010, .0112, .0118), (-.018, -.0476, .0034, .0104, .0112), (-.040, -.0480, .0050, .0088, .0104), (-.066, -.0476, .0030, .0084, .0112), (-.090, -.0480, -.0022, .0088, .0120), (-.108, -.0510, -.0052, .0086, .0114), (-.1185, -.0545, -.0062, .0088, .0112), (-.1255, -.0580, -.0064, .0078, .0098), (-.1295, -.0602, -.0064, .0052, .0066), (-.1312, -.0612, -.0064, .0020, .0026)]
def cr(P_, t): i = min(int(t), len(P_) - 2); u = t - i; g_ = lambda k: np.array(P_[max(0, min(len(P_) - 1, k))]); a, b, c, d_ = g_(i - 1), g_(i), g_(i + 1), g_(i + 2); return 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d_) * u * u + (3 * b - 3 * c + d_ - a) * u ** 3)
S_ = [cr(ctl, t) for t in np.linspace(0, len(ctl) - 1.001, 110)]; rings = []
for i, q in enumerate(S_):
    t = Vector((S_[min(i + 1, 109)] - S_[max(i - 1, 0)])[:3]).normalized(); up = Vector((0, 0, 1)); n_ = t.cross(up).normalized(); up = n_.cross(t); e = min(1.0, math.sqrt(max(0.02, i / 5)))
    rings.append([tuple(Vector((sx_ + q[0], -0.0428 + q[1] + 0.0072, sz_ + q[2])) + n_ * (q[3] * e * math.copysign(abs(math.cos(a)) ** 0.85, math.cos(a))) + up * (q[4] * e * math.copysign(abs(math.sin(a)) ** 0.85, math.sin(a)))) for a in (2 * math.pi * k / 40 for k in range(40))])
ring_strip(rings, [0.0] * 110)
me = bpy.data.meshes.new("lever"); me.from_pydata(bv, [], bf); me.materials.append(MATS["BRASS"]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); at = me.attributes.new("tarn", 'FLOAT', 'POINT'); at.data.foreach_set("value", bt)
bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); lever = bpy.data.objects.new("lever", me); sc.collection.objects.link(lever)
# the keyhole cover, its own object so that it hangs true
C = Kit(); C.face((0, 0, 0), (1, 0, 0), (0, -1, 0)); pr = [(.0105 * math.cos(a) * (1 - .35 * math.sin(a)), -.017 + .0165 * math.sin(a)) for a in (2 * math.pi * k / 40 for k in range(40))]; C.loft(pr, 0, .0028, "WORN", 0.0008); C.lathe([(0, .0052), (.0038, .0050), (.0050, .0036), (.0053, .0001)], "WORN", 24); cover = C.obj("cover", (kx - .004, -0.0476, kz + .021)); cover.rotation_euler = (0, math.radians(68), 0)

# ── the pier: dressed limestone blocks with sunk joints, pitted faces and chipped edges, all in real relief ──
PX0, J0 = 0.172, 0.905; CO = 0.300; px, pz = np.arange(PX0, 0.74, 0.0013), np.arange(0.70, 1.52, 0.0013); X, Z = np.meshgrid(px, pz)
wob = fbm(X.shape, 60, 7, 5, .6) * .0016; dz = np.minimum((Z - J0) % CO, CO - (Z - J0) % CO); dv = np.where(((Z - J0) // CO) % 2 == 0, np.abs(X - 0.60), np.abs(X - 0.50)); dj = np.minimum(np.minimum(dz, dv), X - PX0 + .0075) + wob
chip = np.clip(fbm(X.shape, 34, 9, 4, .6) - 0.85, 0, 1) * np.exp(-np.maximum(dj - .008, 0) / .008); face_ = 0.016 * np.clip((dj - .0055) / .0085, 0, 1) ** 0.8
pit = np.clip(fbm(X.shape, 11, 11, 3, .6) - 1.05, 0, 1) * np.clip(fbm(X.shape, 90, 12, 2) + .75, 0, 1); tool = np.where(dj > .034, fbm(X.shape, 16, 13, 4, .62) * .00125 - .0006, .0002 * np.sin(X * 900 + Z * 200)); h = face_ + tool - .0075 * chip - .0045 * pit + fbm(X.shape, 170, 14, 2) * .0011
pit_a = np.clip(1.1 * pit + .75 * np.clip(1 - (dj - .002) / .010, 0, 1), 0, 1); sheet("pier_face", px, pz, h, 0.016, "STONE", dict(pit=pit_a * .8))
K = Kit(); K.box(PX0 + .002, 0.76, 0.017, 0.60, 0.0, 2.6, "STONE", 0.004); K.box(PX0 - .03, 0.80, -.03, .63, 2.6, 2.75, "STONE", 0.01); K.obj("pier_core")

# ── the intercom ─────────────────────────────────────────────────────────────
IX, IZ = 0.287, 1.013; IY = -0.0010; gx, gz = np.arange(IX - .049, IX + .0495, .0005), np.arange(IZ - .083, IZ + .0835, .0005); X, Z = np.meshgrid(gx, gz); d = rr(X, Z, IX, IZ, .048, .082, .008); h = edge(d, .024, .0032)
spk = np.zeros_like(h)
for i in range(9):
    for j in range(5):
        if (i in (0, 8)) and (j in (0, 4)): continue
        spk = np.maximum(spk, np.clip((.00175 - np.hypot(X - IX - (i - 4) * .0068, Z - IZ - .0065 - (j - 2) * .0068)) / .0005, 0, 1))
h -= .004 * spk; rb = np.hypot(X - IX, Z - IZ + .049); h -= .0016 * np.clip((.0195 - rb) / .0008, 0, 1); win = rr(X, Z, IX, IZ + .053, .034, .0145, .0045); h -= .0012 * np.clip(win / .0008, 0, 1)
P_ = sheet("intercom", gx, gz, h, IY, "PANEL", {}, d > 0); P_.data.materials.append(MATS["DARK"])
idx = np.zeros(len(P_.data.polygons), np.int32); ctr = np.empty(len(idx) * 3); P_.data.polygons.foreach_get("center", ctr); ctr = ctr.reshape(-1, 3); idx[(ctr[:, 1] > IY - .0218) & (ctr[:, 2] < IZ + .03) & (rr(ctr[:, 0], ctr[:, 2], IX, IZ, .048, .082, .008) > .006) & (np.hypot(ctr[:, 0] - IX, ctr[:, 2] - IZ + .049) > .021)] = 1; P_.data.polygons.foreach_set("material_index", idx)
K = Kit(); K.box(IX - .053, IX + .053, -.0065, .016, IZ - .087, IZ + .087, "RUBBER", .003)
K.face((IX, IY - .0222, IZ - .049), (1, 0, 0), (0, -1, 0)); K.lathe([(0, .0165), (.0030, .0165), (.0042, .0155), (.0044, .0142), (.0036, .0128), (.0030, .0001)], "BUTTON", 64)
K.face((IX, IY - .0228, IZ + .053), (1, 0, 0), (0, -1, 0)); K.loft([(sx * (.0290) + .0045 * math.cos(a), sy * .0095 + .0045 * math.sin(a)) for sx, sy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)) for a in (math.radians(a0 + q) for q in (0, 30, 60, 90))], 0, .0012, "GLASS", .0005); 
K.at(IX - .012, IY - .0241, IZ + .053, rx=math.pi / 2); K.lathe([(0, .0085), (.0006, .0082), (.0007, .0062), (.0003, .0055), (.0003, .0001)], "CAMD", 40)
for a in (-1, 1):
    for b in (-1, 1): K.face((IX + a * .0405, IY - .0236, IZ + b * .0745), (1, 0, 0), (0, -1, 0)); K.lathe([(0, .0034), (.0009, .0031), (.0013, .0020), (.0005, .0014), (.0005, .0001)], "SCREW", 24)
K.T = Matrix.Identity(4); K.box(IX - .056, IX + .056, -.046, .006, IZ + .0875, IZ + .0905, "PANEL", .001); K.obj("intercom_parts")      # a folded rain hood

# ── the security camera: a wall plate and arm that stay, a head that pans on a vertical pin ──
CX_, CZ_ = 0.300, 1.196; HEAD = Vector((CX_, -0.078, CZ_ - 0.012)); K = Kit()
K.face((CX_, .002, CZ_ + .006), (1, 0, 0), (0, -1, 0)); K.lathe([(0, .031), (.006, .031), (.0085, .0290), (.0095, .0240), (.0100, .0150), (.0180, .0120), (.0600, .0112), (.0720, .0125)], "CAM", 56)
for i in range(3): a = 0.5 + 2 * math.pi * i / 3; K.face((CX_ + .0225 * math.cos(a), -.0070, CZ_ + .006 + .0225 * math.sin(a)), (1, 0, 0), (0, -1, 0)); K.lathe([(0, .0036), (.0020, .0034), (.0028, .0022), (.0016, .0016), (.0016, .0001)], "SCREW", 20)
K.at(HEAD.x, HEAD.y, HEAD.z + .006); K.lathe([(0, .0150), (.0020, .0160), (.0240, .0160), (.0275, .0140), (.0290, .0090), (.0291, .0001)], "CAM", 48)
K.T = Matrix.Identity(4); K.tube([(CX_ + .031, -.004, CZ_ - .012), (CX_ + .052, -.016, CZ_ - .020), (CX_ + .066, -.010, CZ_ + .010), (CX_ + .064, .000, CZ_ + .070), (CX_ + .064, .002, CZ_ + .40)], .0036, "RUBBER", 14, step=.006); K.obj("cam_mount")
K = Kit(); K.T = Matrix.Rotation(math.radians(6), 4, 'X') @ Matrix.Rotation(math.pi / 2, 4, 'X')                                      # local z now runs along the barrel, out of the lens end (-y)
def octo(w, h, c, dy=0.0): return [(x, y + dy) for x, y in ((w - c, h), (w - c * .3, h - c * .3), (w, h - c), (w, -h + c), (w - c * .3, -h + c * .3), (w - c, -h), (-w + c, -h), (-w + c * .3, -h + c * .3), (-w, -h + c), (-w, h - c), (-w + c * .3, h - c * .3), (-w + c, h))]
K.loft(octo(.0275, .0250, .009, -.030), -.052, .078, "CAM", .004); K.loft(octo(.0245, .0220, .008, -.030), .077, .0815, "CAMD", .0012)
K.lathe([(.0, .0001), (.0, .0001)], "CAMD", 8)
T_ = K.T; K.T = T_ @ Matrix.Translation((0, -.030, .080)); K.lathe([(0, .0185), (.0050, .0185), (.0056, .0175), (.0056, .0150), (.0020, .0125), (.0012, .0100)], "CAM", 56); K.lathe([(.0012, .0135), (.0022, .0110), (.0032, .0070), (.0036, .0001)], "GLASS", 48); K.T = T_
hood = [(-.0325, -.030), (-.0325, -.008), (-.0290, .0005), (.0290, .0005), (.0325, -.008), (.0325, -.030), (.0310, -.030), (.0310, -.0085), (.0280, -.0010), (-.0280, -.0010), (-.0310, -.0085), (-.0310, -.030)]
n = len(hood); vs = [(x, y, z) for z in (-.058, .104) for x, y in hood]; K.add(vs, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(i, i + 1, n - 2 - i, n - 1 - i) for i in range(5)] + [(n + i, n + i + 1, 2 * n - 2 - i, 2 * n - 1 - i) for i in range(5)], "CAM")
K.T = Matrix.Identity(4); K.at(0, 0, -.004); K.lathe([(0, .0125), (.009, .0125), (.0095, .0110)], "CAMD", 40); head = K.obj("cam_head", HEAD)

# ── leaves out of the picture, between the street lamp and the gate: only their shadows are seen ──
KEY = Vector((-1.75, -3.35, 3.25)); HERO = Vector((0.12, 0, 1.08)); twigs = []
def twig(at_, seed, n):
    r = random.Random(seed); k = Kit(); k.T = Matrix.Identity(4)
    for i in range(n):
        b = Vector((r.uniform(-.30, .30), r.uniform(-.12, .12), r.uniform(-.42, .0))); L_ = r.uniform(.050, .078); w_ = L_ * r.uniform(.22, .30); q = Matrix.Translation(b) @ Matrix.Rotation(r.uniform(0, 6.28), 4, 'Z') @ Matrix.Rotation(r.uniform(-.9, .9), 4, 'X') @ Matrix.Rotation(r.uniform(.4, 2.6), 4, 'Y')
        k.T = q; pts = [(w_ * math.sin(math.pi * t ** .8), 0, L_ * t) for t in np.linspace(0, 1, 8)]; k.add(pts + [(-x, y, z) for x, y, z in pts[1:-1][::-1]], [tuple(range(14))], "LEAF")
        k.T = Matrix.Identity(4); k.tube([(b.x * .25, b.y * .3, b.z * .35 + .02), tuple(b)], .0016, "LEAF", 5, cr=False)
    k.tube([(0, 0, .25), (0, 0, -.1)], .004, "LEAF", 6, cr=False); o = k.obj("twig", at_); o.visible_glossy = False; o.visible_camera = False; o.visible_diffuse = False; return o
u_ = (KEY - HERO)
for i, (dx, dz_, t, n) in enumerate(((-.26, .30, .17, 24), (.10, .33, .18, 22), (.36, .22, .165, 26), (.40, -.06, .175, 14))): p = HERO + u_ * t; twigs.append((twig(p + Vector((dx, .1 * i, dz_)), 31 + i, n), i))

# ── the building: a stone front with a columned porch, steps and a lit doorway, 26 m behind the gate ──
YAW = math.radians(24); DIST = 1.72; AIM = Vector((0.010, 0, LZ + 0.012)); fwd = Vector((-math.sin(YAW), math.cos(YAW), 0)); side_ = Vector((math.cos(YAW), math.sin(YAW), 0))
BC = AIM + fwd * 36 + side_ * (-4.7); BC.z = 0; B = Kit(); FL = 0.90; COLZ = 4.55
def win(x, z, w_, h_, mat, yy=0.0):
    B.box(x - w_ / 2, x + w_ / 2, .14 + yy, .16 + yy, z, z + h_, mat, .001); B.box(x - w_ / 2 - .16, x + w_ / 2 + .16, -.07 + yy, .02 + yy, z + h_, z + h_ + .22, "FAR", .01); B.box(x - w_ / 2 - .22, x + w_ / 2 + .22, -.16 + yy, .02 + yy, z + h_ + .22, z + h_ + .34, "FAR", .01); B.box(x - w_ / 2 - .18, x + w_ / 2 + .18, -.12 + yy, .02 + yy, z - .16, z, "FAR", .01)
    for s_ in (-1, 1): B.box(*sorted((x + s_ * w_ / 2, x + s_ * (w_ / 2 + .15))), -.05 + yy, .02 + yy, z, z + h_, "FAR", .01)
    for k in range(1, 3): B.box(x - w_ / 2 + w_ * k / 3 - .025, x - w_ / 2 + w_ * k / 3 + .025, .09 + yy, .13 + yy, z, z + h_, "WOOD", .004)
    for k in range(1, 4): B.box(x - w_ / 2, x + w_ / 2, .09 + yy, .13 + yy, z + h_ * k / 4 - .025, z + h_ * k / 4 + .025, "WOOD", .004)
def wall(x0, x1, z0, z1, holes):
    """Ashlar courses 0.42 m high with sunk joints, left open at the windows."""
    z = z0
    while z < z1 - .05:
        zt = min(z + .42, z1); cut = sorted((a, b) for a, b, c_, e in holes if zt > c_ + .02 and z < e - .02); a = x0
        for p, q in cut + [(x1, x1)]:
            if p > a: B.box(a, p, 0, .5, z + .02, zt - .02, "FAR", .012)
            a = q
        z = zt
W0 = [(-4.6, 1.75, 1.15, 2.3, "PANE"), (-7.4, 1.75, 1.15, 2.3, "DIM"), (4.6, 1.75, 1.15, 2.3, "PANE"), (7.4, 1.75, 1.15, 2.3, "DIM"), (-4.6, 6.3, 1.1, 1.9, "DIM"), (-7.4, 6.3, 1.1, 1.9, "DIM"), (0, 6.3, 1.1, 1.9, "PANE"), (-1.9, 6.3, 1.1, 1.9, "DIM"), (1.9, 6.3, 1.1, 1.9, "DIM"), (4.6, 6.3, 1.1, 1.9, "DIM"), (7.4, 6.3, 1.1, 1.9, "DIM")]
DW, DH = 0.86, 3.25
wall(-9.5, 9.5, 0, 9.0, [(x - w_ / 2, x + w_ / 2, z, z + h_) for x, z, w_, h_, _ in W0] + [(-DW, DW, FL, FL + DH)]); [win(x, z, w_, h_, m_) for x, z, w_, h_, m_ in W0]; B.box(-9.5, 9.5, .02, .5, 0, .8, "FAR"); B.box(-9.52, 9.52, .10, .45, 0, 9.0, "FAR") if 0 else None
B.box(-9.7, 9.7, -.25, .5, 5.35, 5.60, "FAR", .03); B.box(-9.9, 9.9, -.45, .5, 9.0, 9.4, "FAR", .05); B.box(-9.5, -1.4, .5, 1, 0, 9, "DARK"); B.box(1.4, 9.5, .5, 1, 0, 9, "DARK"); B.box(-1.4, 1.4, .5, 1, FL + 3.4, 9, "DARK")
# doorway: panelled doors standing open, a hall wall glowing behind, a transom with bars
B.box(-1.4, 1.4, 2.2, 2.3, FL, FL + 3.4, "WARM", .01); B.box(-1.4, 1.4, .5, 2.3, FL + 3.35, FL + 3.4, "WOOD"); B.box(-DW, DW, .30, .36, FL + 2.42, FL + 2.52, "DOOR"); B.box(-.03, .03, .30, .36, FL + 2.5, FL + DH, "DOOR", .005)
for s_ in (-1, 1):
    B.box(*sorted((s_ * (DW + .0), s_ * (DW + .26))), -.10, .1, FL, FL + DH, "FAR", .02); B.at(s_ * (DW - .02), .33, 0, rz=s_ * math.radians(-100)); B.box(*sorted((0, -s_ * .82)), -.03, .03, FL + .01, FL + 2.42, "DOOR", .006); B.T = Matrix.Identity(4)
B.box(-DW - .3, DW + .3, -.2, .1, FL + DH, FL + DH + .3, "FAR", .03)
# the porch: floor, five steps, four columns with bases and capitals, a beam and a low parapet with balusters
B.box(-3.3, 3.3, -2.9, 0, 0, FL, "FAR", .02)
for i in range(5): B.box(-2.5, 2.5, -2.9 - .34 * (i + 1), -2.9 - .34 * i + .01, 0, FL - .15 * (i + 1) , "FAR", .015) if FL - .15 * (i + 1) > .02 else None
COLS = (-2.85, -1.45, 1.45, 2.85)
for x in COLS:
    B.at(x, -2.45, FL); B.box(-.34, .34, -.34, .34, 0, .14, "FAR", .01); B.lathe([(.14, .33), (.20, .335), (.25, .30), (.29, .27), (.34, .285), (.38, .262)] + [(.38 + (COLZ - FL - .74) * k / 8, .262 - .038 * (k / 8) ** 1.7) for k in range(1, 9)] + [(COLZ - FL - .34, .25), (COLZ - FL - .30, .225), (COLZ - FL - .22, .24), (COLZ - FL - .13, .315)], "FAR", 40); B.box(-.35, .35, -.35, .35, COLZ - FL - .13, COLZ - FL, "FAR", .01)
B.T = Matrix.Identity(4); B.box(-3.3, 3.3, -2.85, 0, COLZ, COLZ + .42, "FAR", .02); B.box(-3.55, 3.55, -3.1, 0, COLZ + .42, COLZ + .58, "FAR", .03); B.box(-3.35, 3.35, -2.85, -2.6, COLZ + .58, COLZ + .72, "FAR", .02); B.box(-3.35, 3.35, -2.9, -2.55, COLZ + 1.32, COLZ + 1.45, "FAR", .02)
for k in range(19): B.at(-3.15 + 6.3 * k / 18, -2.72, COLZ + .72); B.lathe([(0, .07), (.05, .07), (.09, .045), (.22, .085), (.40, .05), (.54, .045), (.56, .07), (.60, .07)], "FAR", 16)
B.T = Matrix.Identity(4)
for x in (-6.4, -5.0, -3.4, 3.4, 5.0): B.at(x + .3, -8.0, 0); B.lathe([(0, .11), (.05, .11), (.08, .085), (.80, .08), (.84, .095), (.90, .10), (.97, .07), (1.0, .001)], "BOLL", 24)
B.T = Matrix.Identity(4); B.box(-40, 40, -34, 0, -.1, 0.0, "PAVE", .01)
K_ = B.obj("building", BC); BROT = YAW + math.radians(-6); K_.rotation_euler = (0, 0, BROT); BM = Matrix.Translation(BC) @ Matrix.Rotation(BROT, 4, 'Z')
# the porch lantern on its rod: a black frame with four panes round a small lamp
LAN = Kit(); LAN.tube([(0, 0, 0), (0, 0, -.62)], .014, "BOLL", 8, cr=False)
for a, b in ((-1, -1), (-1, 1), (1, -1), (1, 1)): LAN.bar(Vector((a * .13, b * .13, -1.16)), Vector((a * .17, b * .17, -.74)), .024, "BOLL")
LAN.lathe([(-.62, .03), (-.66, .06), (-.74, .27)], "BOLL", 4, smooth=False); LAN.box(-.15, .15, -.15, .15, -1.19, -1.15, "BOLL"); LAN.lathe([(-1.10, .045), (-1.05, .075), (-.95, .075), (-.88, .04)], "LAMP", 16); lan = LAN.obj("lantern", BM @ Vector((0, -1.45, COLZ))); lan.rotation_euler[2] = BROT + .5; lan.visible_shadow = False
# a bare pole set in the front at 45 degrees and a plain dark cloth on it (no emblem, no stripes, no light on it)
FP, FD = Vector((1.0, -.05, 6.35)), Vector((-.70, -.55, .52)).normalized(); FL_ = 3.1; NU, NV = 22, 26; cv, uvs = [], []
for j in range(NV):
    for i in range(NU): u, v = i / (NU - 1), j / (NV - 1); p = FP + FD * (.75 + 2.2 * u); cv.append((p.x * 1.0 , p.y + .0, p.z - 1.45 * v * (1 - .0 * u))); uvs.append((u, v))
me = bpy.data.meshes.new("cloth"); me.from_pydata(cv, [], [(j * NU + i, j * NU + i + 1, (j + 1) * NU + i + 1, (j + 1) * NU + i) for j in range(NV - 1) for i in range(NU - 1)]); me.materials.append(MATS["CLOTH"]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); cloth = bpy.data.objects.new("cloth", me); sc.collection.objects.link(cloth); cloth.matrix_world = BM
cloth.shape_key_add(name="Basis"); nrm = FD.cross(Vector((0, 0, -1))).normalized(); keys = []
for nm, g_ in (("fold", None), ("w1s", (2.0, 0)), ("w1c", (2.0, 1)), ("w2s", (3.4, 0)), ("w2c", (3.4, 1))):
    k = cloth.shape_key_add(name=nm); k.slider_min = -2; k.slider_max = 2
    for q, (u, v) in enumerate(uvs):
        b_ = Vector(cv[q])
        if g_ is None: o_ = nrm * (.10 * v ** .7 * math.sin(2 * math.pi * 2.6 * u + .8 * v)) + Vector((FD.x, FD.y, 0)) * (-.42 * v * (u - .1))      # hanging folds, the free side falls in toward the wall
        else: w_, ph_ = g_; o_ = nrm * (.13 * v * (.35 + .65 * u) * math.sin(2 * math.pi * (w_ * .5 * u + .55 * v) + ph_ * math.pi / 2)) * (1 if w_ == 2.0 else .45)
        k.data[q].co = b_ + o_
    keys.append(k)
keys[0].value = 1.0
PO = Kit(); PO.tube([FP, FP + FD * FL_], .030, "BOLL", 12, cr=False); PO.along(FP + FD * FL_, FD); PO.lathe([(0, .03), (.03, .055), (.07, .055), (.11, .001)], "BOLL", 14); PO.obj("pole").matrix_world = BM

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
WARM_ = (1.0, 0.74, 0.48); COOL = (0.52, 0.74, 1.0); bw = lambda x, y, z: BM @ Vector((x, y, z))
area("street_lamp", (1.0, 0.80, 0.55), 62, .085, KEY, HERO, spread=60)
area("sky_right", COOL, 60, 1.6, (2.6, -2.2, 2.6), HERO)
area("sky_behind", COOL, 60, 1.4, (-2.3, 2.6, 2.6), HERO, sy=1.8)                      # evening sky over the forecourt: a cool edge on every bar
area("brass_card", (1.0, .86, .66), 1.6, .30, (-.75, -1.25, 1.50), (0, -.08, LZ), sy=.5)
area("hall_spill", (1.0, .66, .36), 160, 1.4, bw(0, 1.6, FL + 2.2), bw(0, -3.5, .6), sy=1.8)
area("porch_down", (1.0, .72, .42), 90, .5, bw(0, -1.45, COLZ - 1.0), bw(0, -1.4, 0))
for x in (-6.0, -3.6, 3.6, 6.0): area("wall_washer", (1.0, .76, .50), 60, .3, bw(x, -1.0, .15), bw(x, .1, 4.2), spread=110)
for x in (-2.15, 2.15): area("column_washer", (1.0, .80, .56), 120, .25, bw(x, -3.6, 1.0), bw(x * .9, -2.4, 4.2), spread=110)
for x in (-2.6, 0, 2.6): area("upper_washer", (1.0, .76, .50), 9, .3, bw(x, -1.3, 5.75), bw(x, .1, 8.0), spread=120)
area("dusk_on_front", COOL, 3000, 9, bw(-9, -20, 14), bw(0, 0, 6))
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = lin("#33495a"); wd.node_tree.nodes["Background"].inputs[1].default_value = 0.62

# ── camera and motion: everything keyed on every frame, past both ends of the loop ──
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.lens = 80; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.dof.aperture_fstop = 5.6; cam.clip_start = .1; cam.clip_end = 500
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; TAU = 2 * math.pi; FOCUS = Vector((0.03, -0.055, LZ + .01))
def cam_at(f):
    ph = TAU * (f - 1) / NF; y = YAW + math.radians(1.7) * math.sin(ph); D = DIST - .05 * (.5 - .5 * math.cos(ph)); loc = AIM + Vector((math.sin(y) * D, -math.cos(y) * D, -.115 + .012 * math.sin(ph + .9)))
    q = (AIM - loc).to_track_quat('-Z', 'Y'); return loc, q.to_euler(), (FOCUS - loc).dot(q @ Vector((0, 0, -1)))
W_ = lambda f, c, p=0.0: math.sin(TAU * c * (f - 1) / NF + p)
def pan_at(f): s = math.cos(TAU * (f - 1) / NF); return math.radians(-7) + math.radians(14) * math.tanh(1.1 * s) / math.tanh(1.1)
def gust(f): return .62 + .38 * W_(f, 2, .7)
def twig_at(f, i): g_ = gust(f); return (.050 * g_ * W_(f, 7 + i, i) + .030 * W_(f, 3, i * .9), .070 * g_ * W_(f, 8 - i, 2 + i) + .045 * W_(f, 2, i), .08 * W_(f, 5, i))
def lan_at(f): return (.030 * W_(f, 5, .4) + .012 * W_(f, 6), .042 * W_(f, 5, 1.7) + .012 * W_(f, 4, 1.0))
def cloth_at(f): a, b = TAU * 5 * (f - 1) / NF, TAU * 8 * (f - 1) / NF; g_ = gust(f); return (g_ * math.cos(a), -g_ * math.sin(a), g_ * math.cos(b), -g_ * math.sin(b))
if A.loop_only:
    for n_, g_ in dict(cam=lambda f: list(cam_at(f)[0]) + list(cam_at(f)[1]), pan=lambda f: [pan_at(f)], twigs=lambda f: twig_at(f, 0) + twig_at(f, 1) + twig_at(f, 2), lantern=lan_at, cloth=cloth_at).items(): print(n_, "|301 - 1| = %.1e" % max(abs(x - y) for x, y in zip(g_(1), g_(NF + 1))))
    raise SystemExit
prev = None
for f in range(-2, NF + 5):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    head.rotation_euler = (0, 0, pan_at(f)); head.keyframe_insert("rotation_euler", frame=f)
    for o, i in twigs: o.rotation_euler = twig_at(f, i); o.keyframe_insert("rotation_euler", frame=f)
    lan.rotation_euler[0], lan.rotation_euler[1] = lan_at(f); lan.keyframe_insert("rotation_euler", frame=f)
    for k, v in zip(keys[1:], cloth_at(f)): k.value = v; k.keyframe_insert("value", frame=f)

if os.environ.get("DBG"):
    for o in sc.objects:
        if o.name in ("ironwork", "lock_face", "lock_parts", "lever", "cover", "pier_face", "pier_core", "intercom", "intercom_parts", "cam_mount", "cam_head"): o.hide_render = True
    cam.dof.use_dof = False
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
