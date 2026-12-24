"""gpu-rack-status-lights, Blender Cycles: a close raking view along racks of dense GPU servers, status lights at work.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Two things move, both pure functions of the frame number:
  - the camera, a small closed ellipse keyed on every frame as a function of ph = 2*pi*(f-1)/300;
  - the status lights: every light has its own fixed list of soft pulses on a 300-frame circle (level(led, f)); the
    level is written to the object's colour, which drives the emission of one shared lens material.
Exactly one light is gold.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --levels-only: check the light levels over the loop and stop.

Real-world scale (metres): 19-inch rack units (1U = 44.45 mm, 482.6 mm across the ears), racks on a 600 mm pitch.
x runs along the rack fronts, y into the rack (the lens is at negative y), z up; z = 0 is the lower edge of the hero
server. All shapes are built here from code; there are no logos, labels, digits or letters.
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
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--levels-only", action="store_true", help="print loop checks of the light levels and stop")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, U = 30, 300, 0.04445

def sm(x):
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)

# ── the lights in time ───────────────────────────────────────────────────────
def make_pulses(seed, kind):
    """A light's programme on the 300-frame circle: [(start, rise, hold, fall, height)]. Pulses never overlap, and no
    light starts more than about two a second."""
    r = random.Random(seed); out = []; t = r.uniform(0, NF); end = t + NF
    if kind == "act":                                            # bursts of work with rests between them
        while True:
            for _ in range(r.choice([1, 2, 2, 3, 4])):
                p = (r.uniform(6, 9), r.uniform(1, 9), r.uniform(8, 13), r.uniform(0.65, 1.0)); n = p[0] + p[1] + p[2]
                if t + n + 3 > end: return out
                out.append((t % NF,) + p); t += n + r.uniform(3, 12)
            t += r.uniform(12, 62)
    if kind == "slow":                                           # a long, uneven swell
        while True:
            p = (r.uniform(16, 26), r.uniform(10, 50), r.uniform(20, 32), r.uniform(0.8, 1.0)); n = sum(p[:3])
            if t + n + 8 > end: return out
            out.append((t % NF,) + p); t += n + r.uniform(14, 50)
    return out
GOLD_PULSES = [(286.0, 18.0, 58.0, 26.0, 1.0), (128.0, 16.0, 34.0, 24.0, 1.0), (222.0, 14.0, 20.0, 22.0, 0.9)]
def level(led, f):
    """Brightness 0..1 of a light at frame f; periodic in NF."""
    base, pulses = led; f = (f - 1) % NF + 1
    v = 0.0
    for s, a, h, d, k in pulses:
        t = (f - s) % NF
        if t < a: v = max(v, k * sm(t / a))
        elif t < a + h: v = max(v, k)
        elif t < a + h + d: v = max(v, k * (1 - sm((t - a - h) / d)))
    return base + (1 - base) * v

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
def rng(N, L, src, a, b, c, d, smooth=False):
    m = N.new("ShaderNodeMapRange")
    if smooth: m.interpolation_type = 'SMOOTHSTEP'
    for i, v in enumerate((a, b, c, d)): m.inputs[i + 1].default_value = v
    L.new(src, m.inputs[0]); return m.outputs[0]
def mth(N, L, op, a, b=None):
    m = N.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[0]
def world_pos(N): return N.new("ShaderNodeNewGeometry").outputs["Position"]
def coat_mat(name, col, rough, grain=0.00006, dust=0.10, metal=0.0, spec=0.5):
    """Powder coat or anodising: a fine orange-peel grain, patchy wear in the sheen, a film of dust that lies thicker in places."""
    m, N, L, b = new_mat(name); P = world_pos(N); c = lin(col)
    b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec
    big = noise(N, L, P, 23.0, 3.0, 0.6); L.new(rng(N, L, big, 0.32, 0.70, rough - 0.07, rough + 0.10), b.inputs["Roughness"])
    sp = noise(N, L, P, 1500.0, 1.0); f = mth(N, L, 'MULTIPLY', rng(N, L, sp, 0.55, 0.78, 0.0, 1.0), rng(N, L, big, 0.40, 0.66, 0.15, 1.0))
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.inputs[6].default_value = c; mx.inputs[7].default_value = lin("#8a8782")
    L.new(mth(N, L, 'MULTIPLY', f, dust), mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    if grain:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = grain
        L.new(noise(N, L, P, 2300.0, 1.0), bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
def metal_mat(name, col, rough, stretch=(1, 1, 1), scale=700.0, var=0.09, bump=0.000012):
    """Machined metal: a directional grain in roughness and height, plus fingerprints and rubbed patches."""
    m, N, L, b = new_mat(name); P = world_pos(N); b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; L.new(P, mp.inputs[0])
    g = noise(N, L, mp.outputs[0], scale, 3.0, 0.6); big = noise(N, L, P, 60.0, 3.0, 0.6)
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - var, rough + var), rng(N, L, big, 0.45, 0.72, 0.0, 0.14)), b.inputs["Roughness"])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; c = lin(col); mx.inputs[6].default_value = c; mx.inputs[7].default_value = [v * 0.78 for v in c[:3]] + [1]
    L.new(rng(N, L, big, 0.5, 0.75, 0.0, 0.75), mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    if bump:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = bump
        L.new(g, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
def braid_mat(name, ca, cb, metal, rough, carriers=8, pitch=0.0075, bump=0.00035):
    """A braided sleeve, from the tube's own UV (u = metres along it, v = once round): two crossing sets of strands."""
    m, N, L, b = new_mat(name); uv = N.new("ShaderNodeUVMap"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], sp.inputs[0])
    ku = mth(N, L, 'MULTIPLY', sp.outputs[0], 2 * math.pi / pitch); kv = mth(N, L, 'MULTIPLY', sp.outputs[1], 2 * math.pi * carriers)
    s1 = mth(N, L, 'SINE', mth(N, L, 'ADD', ku, kv)); s2 = mth(N, L, 'SINE', mth(N, L, 'SUBTRACT', ku, kv))
    h = mth(N, L, 'MULTIPLY', s1, s2); fine = mth(N, L, 'SINE', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', ku, 5.0), mth(N, L, 'MULTIPLY', kv, mth(N, L, 'SIGN', h))))
    ha = mth(N, L, 'ADD', mth(N, L, 'ABSOLUTE', h), mth(N, L, 'MULTIPLY', fine, 0.10))
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.9; bp.inputs["Distance"].default_value = bump; L.new(ha, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.inputs[6].default_value = [v * 0.25 for v in lin(ca)[:3]] + [1]
    m2 = N.new("ShaderNodeMix"); m2.data_type = 'RGBA'; m2.inputs[6].default_value = lin(ca); m2.inputs[7].default_value = lin(cb); L.new(rng(N, L, h, -0.1, 0.1, 0.0, 1.0), m2.inputs[0])
    L.new(m2.outputs[2], mx.inputs[7]); L.new(rng(N, L, ha, 0.0, 0.42, 0.0, 1.0), mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    return m
def plain(name, col, rough, metal=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec; return m
def led_mat():
    """A moulded light pipe: brightest where it faces the lens; the object's colour sets hue and level."""
    m, N, L, b = new_mat("lens"); oi = N.new("ShaderNodeObjectInfo"); lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    k = rng(N, L, lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.35); vm = N.new("ShaderNodeVectorMath"); vm.operation = 'SCALE'
    L.new(oi.outputs["Color"], vm.inputs[0]); L.new(k, vm.inputs["Scale"]); L.new(vm.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = LED_E
    b.inputs["Base Color"].default_value = (0.035, 0.036, 0.036, 1); b.inputs["Roughness"].default_value = 0.30; b.inputs["Specular IOR Level"].default_value = 0.06
    m.cycles.emission_sampling = 'NONE'                          # hundreds of tiny lamps: seen, not sampled
    return m
LED_E = 14.0
GRAPH, ANOD, ALU, EDGE, HEXM, DARK, STEEL, RUB, SILV, TAB = range(10)
MATS = [coat_mat("graphite", "#22262c", 0.46), coat_mat("anodised", "#5f656c", 0.36, grain=0.00002, dust=0.05, metal=0.75),
        metal_mat("aluminium", "#d2d3d4", 0.27, stretch=(1, 1, 0.05)), metal_mat("cut_edge", "#d8d5cf", 0.20, var=0.05, bump=0),
        coat_mat("hexsteel", "#767b81", 0.40, grain=0.00002, dust=0.12, metal=0.6), plain("dark", "#030303", 0.9, spec=0.0),
        metal_mat("zinc", "#9a9a98", 0.33, var=0.06), plain("rubber", "#121315", 0.55, spec=0.35),
        metal_mat("nickel", "#bdb9b2", 0.24, stretch=(0.06, 1, 1)), plain("tab", "#1b2a38", 0.42)]
LENS = led_mat()

# ── a small mesh kit: everything a unit is made of goes into one mesh ────────
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm, s.uv = [], [], [], [], []
    def add(s, verts, faces, mat, smooth=False, uvs=None):
        n = len(s.v); s.v += [tuple(p) for p in verts]; s.uv += uvs or [(0, 0)] * len(verts)
        for i, f in enumerate(faces): s.f.append(tuple(k + n for k in f)); s.m.append(mat[i] if isinstance(mat, list) else mat); s.sm.append(smooth)
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.0004, edge=None):
        """A chamfered block; its chamfers can carry another material (a diamond-cut edge)."""
        lo, hi = (x0, y0, z0), (x1, y1, z1); vs, idx = [], {}
        for i in range(8):
            sg = [(i >> a) & 1 for a in range(3)]
            for ax in range(3):
                idx[i, ax] = len(vs); vs.append([(hi[a] if sg[a] else lo[a]) + (0 if a == ax else (-c if sg[a] else c)) for a in range(3)])
        fs, ms = [], []; e = mat if edge is None else edge
        for ax in range(3):
            a, b = [q for q in range(3) if q != ax]
            for sd in (0, 1):
                q = [sd << ax, (sd << ax) | (1 << a), (sd << ax) | (1 << a) | (1 << b), (sd << ax) | (1 << b)]; fs.append([idx[k, ax] for k in q]); ms.append(mat)
            for sa in (0, 1):
                for sb in (0, 1):
                    k = (sa << a) | (sb << b); k2 = k | (1 << ax); fs.append([idx[k, a], idx[k2, a], idx[k2, b], idx[k, b]]); ms.append(e)
        for i in range(8): fs.append([idx[i, 0], idx[i, 1], idx[i, 2]]); ms.append(e)
        s.add(vs, fs, ms)
    def lathe(s, c, prof, mat, seg=28, teeth=0.0):
        """Turned part on an axis along -y at c; prof = [(out, radius)]. teeth: knurl depth on the second-widest rings."""
        vs, fs = [], []; rm = max(r for _, r in prof)
        for o_, r in prof:
            for k in range(seg):
                a = 2 * math.pi * k / seg; q = r - (teeth if (k % 2 and r > rm * 0.97) else 0); vs.append((c[0] + q * math.cos(a), c[1] - o_, c[2] + q * math.sin(a)))
        for i in range(len(prof) - 1):
            for k in range(seg): a, b = i * seg + k, i * seg + (k + 1) % seg; fs.append((a, b, b + seg, a + seg))
        fs.append(tuple(range((len(prof) - 1) * seg, len(prof) * seg))); s.add(vs, fs, mat, smooth=teeth == 0)
    def screw(s, x, z, y=0.0, r=0.0034, mat=6):
        s.lathe((x, y, z), [(0, r), (0.0012, r), (0.0019, r * 0.82), (0.0021, r * 0.55)], mat); s.lathe((x, y - 0.0020, z), [(0, r * 0.45), (0.0002, r * 0.45)], 5, seg=6)
    def thumb(s, x, z, y=0.0):
        s.lathe((x, y, z), [(0, 0.0036), (0.002, 0.0036), (0.0021, 0.0052), (0.0026, 0.0056), (0.0098, 0.0056), (0.0104, 0.0051), (0.0105, 0.0030)], 2, seg=56, teeth=0.00035)
    def hexes(s, x0, x1, z0, z1, y, p, wall, depth, mat, cell=0.0004):
        """Honeycomb: every cell is a chamfered hexagonal hole with real walls; cells run on under the frame round it."""
        R = p / math.sqrt(3); r = (p - wall) / math.sqrt(3); dz = 1.5 * R; vs, fs = [], []
        for j in range(int((z1 - z0) / dz) + 2):
            for i in range(int((x1 - x0) / p) + 2):
                cx = x0 + (i + 0.5 * (j % 2)) * p; cz = z0 + j * dz
                if cx > x1 or cz > z1: continue
                n = len(vs)
                for q, yy in ((R, y), (r + cell, y), (r, y + cell), (r, y + depth)):
                    for k in range(6): a = math.radians(30 + 60 * k); vs.append((cx + q * math.cos(a), yy, cz + q * math.sin(a)))
                for l in range(3):
                    for k in range(6): a, b = n + l * 6 + k, n + l * 6 + (k + 1) % 6; fs.append((a, b, b + 6, a + 6))
        s.add(vs, fs, mat)
    def frame(s, x0, x1, z0, z1, m, y, t, mat, edge, r=0.004, c=0.0007):
        """A machined frame round an opening: flat face, bright chamfers inside and out."""
        (ml, mr, mb, mt) = m if isinstance(m, tuple) else (m,) * 4
        def ol(a0, a1, b0, b1, rr, sg=7):
            o = []
            for cx, cz, st in ((a1 - rr, b1 - rr, 0), (a0 + rr, b1 - rr, 90), (a0 + rr, b0 + rr, 180), (a1 - rr, b0 + rr, 270)):
                for k in range(sg + 1): a = math.radians(st + 90 * k / sg); o.append((cx + rr * math.cos(a), cz + rr * math.sin(a)))
            return o
        rings = [(ol(x0, x1, z0, z1, 0.0012), y + t), (ol(x0, x1, z0, z1, 0.0012), y + c), (ol(x0 + c, x1 - c, z0 + c, z1 - c, 0.0010), y),
                 (ol(x0 + ml - c, x1 - mr + c, z0 + mb - c, z1 - mt + c, r + c), y), (ol(x0 + ml, x1 - mr, z0 + mb, z1 - mt, r), y + c), (ol(x0 + ml, x1 - mr, z0 + mb, z1 - mt, r), y + t)]
        n = len(rings[0][0]); vs = [(px, yy, pz) for o, yy in rings for px, pz in o]; fs, ms = [], []
        for l, mm in enumerate((mat, edge, mat, edge, mat)):
            for k in range(n): a, b = l * n + k, l * n + (k + 1) % n; fs.append((a, b, b + n, a + n)); ms.append(mm)
        s.add(vs, fs, ms)
    def sweep(s, pts, prof, mat, up=(1, 0, 0), smooth=True, caps=True):
        """Sweep a closed profile [(a, b)] along points lying in a plane whose normal is up: a along up, b across."""
        up = Vector(up); vs, fs = [], []; n = len(prof); P = [Vector(p) for p in pts]
        for i, p in enumerate(P):
            t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); sd = t.cross(up)
            for a, b in prof: vs.append(p + up * a + sd * b)
        for i in range(len(P) - 1):
            for k in range(n): a, b = i * n + k, i * n + (k + 1) % n; fs.append((a, b, b + n, a + n))
        if caps: fs += [tuple(range(n)), tuple(range((len(P) - 1) * n, len(P) * n))]
        s.add(vs, fs, mat, smooth=smooth)
    def tube(s, pts, r, mat, seg=18, sleeve=None):
        """A cable through control points (Catmull-Rom), with UVs for the braid."""
        P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
        for i in range(1, len(P) - 2):
            a, b, c, d = P[i - 1:i + 3]; n = max(5, int((c - b).length / 0.004))
            for k in range(n):
                t = k / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
        C.append(P[-2]); vs, uv, fs = [], [], []; nr = None; ln = 0.0
        for i, p in enumerate(C):
            t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized()
            if nr is None: nr = t.orthogonal().normalized()
            nr = (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); ln += (p - C[i - 1]).length if i else 0
            for k in range(seg + 1): a = 2 * math.pi * k / seg; vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * r); uv.append((ln, k / seg))
        w = seg + 1
        for i in range(len(C) - 1):
            for k in range(seg): a = i * w + k; fs.append((a, a + 1, a + 1 + w, a + w))
        s.add(vs, fs, mat, smooth=True, uvs=uv)
    def mesh(s, name, mats=None):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f)
        for m in mats or MATS: me.materials.append(m)
        me.polygons.foreach_set("material_index", s.m); me.polygons.foreach_set("use_smooth", s.sm)
        ul = me.uv_layers.new(name="UVMap"); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
        ul.data.foreach_set("uv", np.asarray(s.uv, np.float32)[li].ravel()); me.update()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); return me
def put(me, loc, rot=(0, 0, 0), name=None):
    o = bpy.data.objects.new(name or me.name, me); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; return o
def rrprof(w, h, r, sg=5):
    o = []
    for cx, cy, st in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(sg + 1): a = math.radians(st + 90 * k / sg); o.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return o
def bow_path(x, z0, z1, out, rad, y=0.0):
    """A pull handle's centre line: out from the panel, round a bend, up, and back."""
    p = [(x, y + 0.0002, z0), (x, y - out + rad, z0)]
    p += [(x, y - out + rad - rad * math.sin(a), z0 + rad - rad * math.cos(a)) for a in [math.pi / 2 * k / 10 for k in range(1, 11)]]
    p += [(x, y - out - 0.0, z0 + rad + (z1 - z0 - 2 * rad) * k / 6) for k in range(1, 6)]
    p += [(x, y - out + rad - rad * math.cos(a), z1 - rad + rad * math.sin(a)) for a in [math.pi / 2 * k / 10 for k in range(0, 11)]]
    p += [(x, y + 0.0002, z1)]; return p

# ── the units. Local origin: left ear's outer edge, lower edge of the unit; front plane at y = 0 ────────────────
W19, EAR = 0.4826, 0.0213
LEDS = []                                                        # (x, y, z, kind, diameter), local, per unit type
def ears(k, h, handle):
    for x0, x1, sx in ((0.0006, EAR + 0.012, 0.0085), (W19 - EAR - 0.012, W19 - 0.0006, W19 - 0.0085)):
        k.box(x0, x1, 0.0, 0.0024, 0.0006, h - 0.0006, GRAPH, c=0.0005, edge=ALU)
        if h > 0.05:
            for z in (0.0078, h - 0.0078): k.screw(sx, z, r=0.0043)
        else: k.thumb(sx, h / 2)
    if handle:
        for x in (EAR + 0.0115, W19 - EAR - 0.0115):
            k.sweep(bow_path(x, 0.0145, h - 0.0145, 0.036, 0.010), rrprof(0.0095, 0.0078, 0.0021), ALU)
            for z in (0.0145, h - 0.0145): k.lathe((x, 0, z), [(0, 0.0082), (0.0016, 0.0082), (0.0024, 0.0074), (0.0025, 0.0050)], STEEL, seg=36)
def unit_gpu():
    """2U accelerator server: two framed honeycomb intakes over a rail with one light per accelerator."""
    k, h, led = Kit(), 2 * U, []; ears(k, h, True); X0, X1 = EAR + 0.0235, W19 - EAR - 0.0235
    k.box(EAR, W19 - EAR, 0.012, 0.5, 0.001, h - 0.001, DARK, c=0.0003)
    mid = (X0 + X1) / 2
    for a, b in ((X0, mid - 0.0006), (mid + 0.0006, X1)):
        k.frame(a, b, 0.0235, h - 0.0012, (0.0055, 0.0055, 0.0045, 0.0050), -0.0032, 0.0075, ANOD, EDGE, r=0.005)
        k.hexes(a + 0.004, b - 0.004, 0.0260, h - 0.0045, -0.0004, 0.0068, 0.0010, 0.0085, HEXM)
        for x in (a + 0.0028, b - 0.0028):
            k.screw(x, h - 0.0045 + 0.0006, y=-0.0032, r=0.0015)
    k.box(X0, X1, -0.0016, 0.010, 0.0012, 0.0225, GRAPH, c=0.0006, edge=ALU)
    n = 8; w = (X1 - X0) / n
    for i in range(n):
        x = X0 + w * i
        k.box(x + 0.0012, x + w - 0.0012, -0.0030, 0.0, 0.0030, 0.0207, ANOD, c=0.0006, edge=ALU)       # a small service door per accelerator
        k.box(x + 0.010, x + w - 0.016, -0.0072, -0.003, 0.0098, 0.0140, ALU, c=0.0008)                  # its finger pull
        for j, kd in ((0, "gpu"), (1, "act")):
            lx, lz = x + w - 0.0062 - 0.0050 * 0, 0.0158 - 0.0078 * j; k.lathe((lx, -0.0030, lz), [(0, 0.0020), (0.0006, 0.0019), (0.0006, 0.0014), (0.0002, 0.0014)], DARK, seg=20); led.append((lx, -0.0033, lz, kd, 0.0027))
    k.box(0.0040, 0.0178, -0.0016, 0.0002, 0.0215, h - 0.0165, RUB, c=0.0005)                            # the control strip on the left ear
    for i, kd in enumerate(("pw", "ear", "act")):
        z = 0.0300 + 0.0115 * i; k.lathe((0.0109, -0.0016, z), [(0, 0.0042), (0.0008, 0.0041), (0.0009, 0.0033), (0.0003, 0.0031)] if kd == "ear" else [(0, 0.0030), (0.0008, 0.0029), (0.0009, 0.0022), (0.0003, 0.0021)], STEEL, seg=28); led.append((0.0109, -0.0020, z, kd, 0.0036))
    k.lathe((0.0109, -0.0016, 0.0645), [(0, 0.0042), (0.0010, 0.0041), (0.0011, 0.0034), (0.0006, 0.0033), (0.0010, 0.0024)], STEEL, seg=36)
    return k.mesh("gpu_2u"), led
def unit_sled():
    """2U chassis of ten upright accelerator sleds, each with its own honeycomb, latch lever and two lights."""
    k, h, led = Kit(), 2 * U, []; ears(k, h, False); X0, X1 = EAR + 0.0010, W19 - EAR - 0.0010; n = 10; w = (X1 - X0) / n
    k.box(EAR, W19 - EAR, 0.012, 0.5, 0.001, h - 0.001, DARK, c=0.0003)
    k.box(X0, X1, -0.001, 0.02, 0.0008, 0.0030, GRAPH, edge=ALU); k.box(X0, X1, -0.001, 0.02, h - 0.0030, h - 0.0008, GRAPH, edge=ALU)
    r = random.Random(7)
    for i in range(n):
        a = X0 + w * i + 0.0007; b = a + w - 0.0014; d = r.uniform(-0.0006, 0.0004)
        k.frame(a, b, 0.0036, h - 0.0036, (0.0045, 0.0045, 0.0200, 0.0045), -0.0022 + d, 0.012, ANOD, ALU, r=0.003, c=0.0005)
        k.hexes(a + 0.0025, b - 0.0025, 0.0215, h - 0.0065, 0.0004 + d, 0.0056, 0.0009, 0.008, HEXM)
        lx = a + 0.0085; y = -0.0022 + d                          # the latch: a bent lever, hinged low, bright where fingers rub it
        k.sweep([(lx, y - 0.0030, 0.0100), (lx, y - 0.0068, 0.0170), (lx, y - 0.0100, 0.0300), (lx, y - 0.0118, 0.0480), (lx, y - 0.0125, 0.0640), (lx, y - 0.0160, 0.0700), (lx, y - 0.0205, 0.0728)], rrprof(0.0078, 0.0024, 0.0009, 3), ALU)
        k.box(lx - 0.0055, lx + 0.0055, y - 0.0050, y + 0.001, 0.0062, 0.0130, STEEL, c=0.0008)
        for j, kd in ((0, "gpu"), (1, "act")):
            px = b - 0.0125 + 0.0072 * j; pz = 0.0128; k.lathe((px, y, pz), [(0, 0.0021), (0.0006, 0.0020), (0.0006, 0.0015), (0.0002, 0.0015)], DARK, seg=20); led.append((px, y - 0.0003, pz, kd, 0.0028))
    return k.mesh("sled_2u"), led
PORTS = [(EAR + 0.0225 + 0.0232 * i, 0.0082 + 0.0168 * j) for i in range(17) for j in range(2)]
def unit_switch():
    """1U fabric switch: two rows of cages, a light over and under each."""
    k, h, led = Kit(), U, []; ears(k, h, False); X0, X1 = EAR + 0.0010, W19 - EAR - 0.0010
    k.box(EAR, W19 - EAR, 0.012, 0.4, 0.001, h - 0.001, DARK, c=0.0003)
    k.box(X0, X1, 0.0, 0.011, 0.0008, 0.0048, GRAPH, edge=ALU); k.box(X0, X1, 0.0, 0.011, h - 0.0098, h - 0.0008, GRAPH, edge=ALU); k.box(X0, PORTS[0][0] - 0.0100, 0.0, 0.011, 0.004, h - 0.009, GRAPH, edge=ALU)
    for x, z in PORTS: k.frame(x - 0.0106, x + 0.0106, z - 0.0032, z + 0.0132 - 0.0014, 0.0014, -0.0016, 0.013, SILV, SILV, r=0.0006, c=0.0003)
    for i in range(17):
        x = PORTS[2 * i][0]
        for j, dx in enumerate((-0.0042, 0.0042)):
            z = h - 0.0056; k.lathe((x + dx, 0.0, z), [(0, 0.0018), (0.0005, 0.0017), (0.0005, 0.0013), (0.0002, 0.0013)], DARK, seg=18); led.append((x + dx, -0.0003, z, "link" if j else "act", 0.0022))
    return k.mesh("switch_1u"), led
def unit_blank():
    """1U cable tidy: a brush of slots, no lights."""
    k = Kit(); ears(k, U, False); k.box(EAR, W19 - EAR, 0.0006, 0.01, 0.0008, U - 0.0008, GRAPH, edge=ALU)
    for i in range(34): x = 0.045 + 0.0118 * i; k.box(x, x + 0.0062, -0.0004, 0.0008, 0.0100, U - 0.0100, DARK, c=0.0001)
    return k.mesh("blank_1u"), []
TYPES = {"G": (unit_gpu(), 2), "S": (unit_sled(), 2), "N": (unit_switch(), 1), "B": (unit_blank(), 1)}

# ── racks ────────────────────────────────────────────────────────────────────
PITCH = 0.600
STACKS = {-1: (-9, "GNSGNSGG"), 0: (-8, "SGNSN" "G" "SGNSGN"), 1: (-8, "GSSBSSGNSG"), 2: (-9, "SGNGSNGSGN"), 3: (-8, "GSGNSGSGN")}
_z = STACKS[0][0]                                                # the hero is the G whose lower edge is z = 0
for ch in "SGNSN": _z += TYPES[ch][1]
assert _z == 0, _z
lens_me = None
def lens_mesh():
    k = Kit(); k.lathe((0, 0, 0), [(0, 0.5), (0.10, 0.49), (0.26, 0.42), (0.38, 0.28), (0.44, 0.12)], 0, seg=24); return k.mesh("lens", [LENS])
lens_me = lens_mesh()
GREEN, WHITE, GOLD = (0.10, 0.90, 0.36), (0.82, 0.93, 1.0), (1.0, 0.43, 0.0)
lamps = []                                                       # (object, colour, gain, (base, pulses))
def lamp(p, kind, dia, key, hero=False):
    r = random.Random("lamp %s" % (key,)); q = r.random(); gain = 1.0
    if hero: col, led, gain = GOLD, (0.12, GOLD_PULSES), 0.10
    elif kind == "pw": col, led, gain = WHITE, (1.0, []), 0.14
    elif kind == "ear": col, led, gain = WHITE, (0.22, make_pulses(r.random(), "slow")), 0.16
    elif kind == "gpu": col, led, gain = (WHITE, (0.30, make_pulses(r.random(), "slow")), 0.36) if q < 0.60 else (GREEN, (0.35, make_pulses(r.random(), "slow")), 0.42)
    elif kind == "link": col, led, gain = GREEN, ((0.0, []) if q < 0.62 else (1.0, [])), 0.17
    else: col, led, gain = (GREEN if q < 0.56 else WHITE), (0.05, make_pulses(r.random(), "act") if q < 0.90 else []), (0.80 if q < 0.56 else 0.66)
    gain *= 1.0 + 3.2 * sm((abs(p[0] - 0.01) - 0.05) / 0.45)     # the soft ones need more light to hold as discs
    o = put(lens_me, p, name="lamp")
    if hero: dia = 0.0058; o.visible_shadow = False             # its spill comes from a point inside the lens
    o.scale = (dia, dia * 0.8, dia); lamps.append((o, col, gain, led)); return o
cab = {"black": braid_mat("braid_black", "#17181b", "#24262a", 0.0, 0.50), "copper": braid_mat("braid_copper", "#94664c", "#6b4634", 1.0, 0.36, carriers=9),
       "blue": braid_mat("braid_blue", "#1c3348", "#27435c", 0.0, 0.48), "grey": braid_mat("braid_grey", "#5d6166", "#44474c", 0.35, 0.45)}
CN = list(cab); CMATS = MATS + [cab[c] for c in CN]
rj = random.Random(20)
def plug(k, x, z, r, near):
    """A pluggable copper assembly: nickel shell, seam, strain relief, pull tab. Returns where the cable starts."""
    x += r.uniform(-0.0003, 0.0003); y1 = -0.0300 - r.uniform(0, 0.0012)
    k.box(x - 0.0088, x + 0.0088, y1, 0.010, z, z + 0.0084, SILV, c=0.0007)
    k.box(x - 0.0092, x + 0.0092, y1 + 0.0035, y1 + 0.0120, z - 0.0003, z + 0.0087, STEEL, c=0.0004)
    if near:
        for q in (-0.0058, 0.0058): k.lathe((x + q, y1, z + 0.0042), [(0, 0.0012), (0.0004, 0.0011), (0.0005, 0.0006)], STEEL, seg=14)
    k.sweep([(x, y1 + 0.001, z + 0.0042), (x, y1 - 0.004, z + 0.0042), (x, y1 - 0.0105, z + 0.0042)], rrprof(0.0082, 0.0066, 0.0028), RUB)
    k.sweep([(x, y1 + 0.004, z + 0.0092), (x, y1 - 0.008, z + 0.0096), (x, y1 - 0.022, z + 0.0098 + r.uniform(-0.001, 0.002))], rrprof(0.0105, 0.0011, 0.0005, 2), TAB)
    return Vector((x, y1 - 0.009, z + 0.0042))
def cables(rack, z0, seed):
    """The cables of one switch: out of the cages, a loose bend, then along the front to the riser at the nearer side."""
    r = random.Random(seed); near = rack == 0; k = Kit(); X = rack * PITCH
    for n, (x, z) in enumerate(PORTS):
        if r.random() < 0.26: continue
        s = plug(k, x, z, r, near); left = x < 0.235 + r.uniform(-0.03, 0.03); side = -0.032 + r.uniform(-0.016, 0.016) if left else W19 + 0.040 + r.uniform(-0.016, 0.022)
        q = r.random(); c = 10 + (0 if q < 0.52 else 1 if q < 0.61 else 2 if q < 0.84 else 3); rad = 0.0029 if c != 11 else 0.0033
        lay = r.uniform(0.0, 1.0); yb = -0.058 - 0.020 * lay; dz = -0.030 - 0.026 * r.random() - (0.012 if z < 0.01 else 0.0); sgn = -1 if left else 1; dist = abs(side - x)
        pts = [s, s + Vector((0, -0.010, -0.0006)), Vector((x + sgn * 0.012, yb - 0.004, z + dz * 0.36))]
        m = max(1, int(dist / 0.07))
        for i in range(1, m + 1): t = i / (m + 1); pts.append(Vector((x + (side - x) * t, yb + 0.012 * t + r.uniform(-0.003, 0.003), z + dz * (0.7 + 0.5 * math.sin(math.pi * t)) + r.uniform(-0.004, 0.004))))
        pts += [Vector((side, -0.022 + r.uniform(-0.01, 0.01), z + dz * 1.2 - 0.01)), Vector((side + r.uniform(-0.006, 0.006), 0.012, z + dz - 0.10)), Vector((side + r.uniform(-0.008, 0.008), 0.016, z + dz - 0.30))]
        k.tube(pts, rad, c, seg=20 if near else 12)
    o = put(k.mesh("cables", CMATS), (X, 0, z0)); return o
for rk, (u0, seq) in STACKS.items():
    z = u0 * U
    for i, ch in enumerate(seq):
        (me, leds), n = TYPES[ch]; seat = Vector((rj.uniform(-0.0004, 0.0004), rj.uniform(-0.0005, 0.0005), 0)); o = Vector((rk * PITCH, 0, z)) + seat; put(me, o)
        hero = rk == 0 and abs(z) < 1e-6
        for j, (lx, ly, lz, kd, d) in enumerate(leds): lamp(o + Vector((lx, ly, lz)), kd, d, (rk, i, j), hero=hero and kd == "ear")
        if ch == "N": cables(rk, z, 100 * rk + i)
        z += n * U
    k = Kit()                                                    # the frame: folded steel uprights and a riser full of cable
    for x0, x1 in ((-0.0170, -0.0010), (W19 + 0.0010, W19 + 0.0170)): k.box(x0, x1, -0.0020, 0.06, -0.50, 0.60, GRAPH, c=0.0010, edge=GRAPH)
    for a in range(-9, 11):
        for x in (-0.009, W19 + 0.009): k.box(x - 0.0036, x + 0.0036, -0.0022, 0.0, a * U + 0.006, a * U + 0.013, DARK, c=0.0001)
    r = random.Random(900 + rk)
    for i in range(26):
        x = W19 + 0.022 + r.uniform(0, 0.074); y = 0.020 + r.uniform(0, 0.035); c = 10 + r.choice([0, 0, 0, 2, 3, 0])
        k.tube([(x + r.uniform(-0.006, 0.006), y + r.uniform(-0.004, 0.004), -0.5 + 0.16 * j) for j in range(8)], 0.0031, c, seg=10)
    k.box(W19 + 0.018, PITCH - 0.018, 0.062, 0.066, -0.5, 0.6, DARK)
    put(k.mesh("upright", CMATS), (rk * PITCH, 0, 0))
HERO = Vector((0.0109, -0.0030, 0.0415))
if A.levels_only:
    L_ = np.array([[level(l[3], f) for f in range(1, NF + 2)] for l in lamps]); d = np.abs(np.diff(L_, axis=1))
    print("line lamps %d  gold %d  max |f301-f1| %.2e  largest step per frame %.3f" % (len(lamps), sum(l[1] == GOLD for l in lamps), np.abs(L_[:, -1] - L_[:, 0]).max(), d.max())); raise SystemExit(0)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.81, 0.60), 2.5, 0.06, (0.80, -0.80, 0.62), (0.16, 0.0, 0.045), sy=0.12, spread=30)            # a warm lamp further down the row, raking back along the fronts
area("fill", (0.45, 0.70, 1.0), 15.0, 0.9, (-0.5, -1.3, 1.0), (0.3, 0.0, 0.0), sy=0.5)                 # cool light from above and behind the lens
area("sheen", (1.0, 0.86, 0.70), 0.7, 0.10, (-0.10, -0.42, 0.42), (0.03, -0.03, 0.05), sy=0.50)              # a slim card that draws a highlight down the machined handle
area("far", (1.0, 0.72, 0.46), 20.0, 0.25, (2.3, -0.8, 0.9), (1.6, 0.0, 0.0), sy=0.25)
gl = bpy.data.lights.new("gold_spill", 'POINT'); gl.color = (1.0, 0.52, 0.12); gl.shadow_soft_size = 0.0016; gl.energy = 0.0
glo = bpy.data.objects.new("gold_spill", gl); sc.collection.objects.link(glo); glo.location = (0.0109, -0.0036, 0.0415); glo.visible_glossy = False
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.007, 0.011, 0.018, 1.0)

# ── camera: a closed ellipse, keyed on every frame ───────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 80; cam.dof.aperture_fstop = 2.8; cam.clip_start = 0.02
AIM = Vector((0.115, -0.010, 0.040)); YAW, EL, DIST = math.radians(26), math.radians(6), 0.90      # YAW: angle between the line of sight and the rack fronts
def cam_at(f):
    ph = 2 * math.pi * ((f - 1) % NF) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yw, el, di = YAW + math.radians(1.6) * math.sin(ph), EL + math.radians(0.8) * push, DIST - 0.045 * push
    loc = AIM + di * Vector((-math.cos(yw) * math.cos(el), -math.sin(yw) * math.cos(el), math.sin(el)))
    rot = (AIM + Vector((0.004 * math.sin(ph), 0, 0.0015 * push)) - loc).to_track_quat('-Z', 'Y')
    return loc, rot.to_euler(), (HERO - loc).dot(rot @ Vector((0, 0, -1))) + 0.004
prev = None
for f in range(-4, NF + 7):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.04; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.transparent_max_bounces = 2
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False
cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
def set_lamps(f):
    for o, c, g, led in lamps:
        v = g * level(led, f); o.color = (c[0] * v, c[1] * v, c[2] * v, 1.0); o.update_tag()
        if c is GOLD: gl.energy = 0.006 * level(led, f); gl.update_tag()
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); set_lamps(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
