"""rack-network-cables, Blender Cycles: network cables plugged into the switch of an open server rack; the draught of the fans moves the loops.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything is a pure function of the frame number: every hanging loop sways
between its plug and its bundle at its own speed (whole cycles per loop), the port lights flicker with traffic, soft-edged and irregular,
and once in the loop the lamp of the next aisle comes on (motion sensor), rakes over the jackets and goes out again.
Gold appears once: one amber cable with its boot.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: print the motion check (301 = 1, largest steps) and stop.

Authored in millimetres, built in metres. The rack's front is the plane y = 0 and looks to negative y; x runs to the rack's right-hand
post, z up; the switch is centred on z = 0. tex/ is drawn on every run. No logos, digits or letters.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true")
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, MM = 30, 300, 0.001
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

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
def dust_on(N, L, P, G, amount):
    """Dust: a fine speckle that lies on surfaces facing up, thicker in patches."""
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(G.outputs["Normal"], sp.inputs[0])
    up = rng(N, L, sp.outputs[2], 0.1, 0.9, 0.25, 1.0)
    f = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 2800.0, 1.0), 0.67, 0.79, 0.0, 1.0), rng(N, L, noise(N, L, P, 90.0, 2.0), 0.40, 0.66, 0.15, 1.0))
    return mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', f, up), amount)
def coat(name, col, rough, grain=0.000012, gscale=5000.0, dust=0.35, metal=0.0, spec=0.5, var=0.09):
    """Moulded plastic, epoxy, paint: fine grain, patchy sheen, a film of dust. own: the pattern turns with the object."""
    m, N, L, b = new_mat(name); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec
    big = noise(N, L, P, 160.0, 3.0, 0.6); L.new(rng(N, L, big, 0.32, 0.70, rough - var * 0.7, rough + var), b.inputs["Roughness"])
    L.new(mix(N, L, dust_on(N, L, P, G, dust), lin(col), lin("#8d8982")), b.inputs["Base Color"])
    if grain: bump(N, L, b, noise(N, L, P, gscale, 1.0), grain, 0.5)
    return m
def metal(name, col, rough, stretch=(1, 1, 1), scale=2500.0, var=0.08, bmp=0.000004, tarnish=None, tk=0.6, dust=0.10):
    """Metal: a directional grain in sheen and height, rubbed and tarnished patches."""
    m, N, L, b = new_mat(name); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; L.new(P, mp.inputs[0])
    g = noise(N, L, mp.outputs[0], scale, 3.0, 0.6); big = noise(N, L, P, 210.0, 4.0, 0.62)
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - var, rough + var), rng(N, L, big, 0.45, 0.72, 0.0, 0.16)), b.inputs["Roughness"])
    c = lin(col); t = lin(tarnish) if tarnish else [v * 0.72 for v in c[:3]] + [1]
    cc = mix(N, L, rng(N, L, big, 0.44, 0.72, 0.0, tk), c, t); L.new(mix(N, L, dust_on(N, L, P, G, dust), cc, lin("#77736c")), b.inputs["Base Color"])
    if bmp: bump(N, L, b, g, bmp, 0.6)
    return m
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
LATE = []
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm = [], [], [], []; s.T = Matrix.Identity(4)
    def add(s, verts, faces, mat, smooth=False):
        n = len(s.v); T = s.T; s.v += [tuple(T @ Vector(p)) for p in verts]
        for i, f in enumerate(faces): s.f.append(tuple(k + n for k in f)); s.m.append(mat[i] if isinstance(mat, list) else mat); s.sm.append(smooth)
    def at(s, x=0, y=0, z=0, rz=0.0, tilt=(0, 0)): s.T = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(tilt[0], 4, 'X') @ Matrix.Rotation(tilt[1], 4, 'Y'); return s
    def wall(s): """Parts built lying on z = 0 are stood on the card's face (y = 0, facing -y).""" ; s.T = s.T @ Matrix.Rotation(math.pi / 2, 4, 'X'); return s
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.1, edge=None):
        lo, hi = (x0, y0, z0), (x1, y1, z1); vs, idx = [], {}
        for i in range(8):
            sg = [(i >> a) & 1 for a in range(3)]
            for ax in range(3): idx[i, ax] = len(vs); vs.append([(hi[a] if sg[a] else lo[a]) + (0 if a == ax else (-c if sg[a] else c)) for a in range(3)])
        fs, ms = [], []; e = mat if edge is None else edge
        for ax in range(3):
            a, b = [q for q in range(3) if q != ax]
            for sd in (0, 1): q = [sd << ax, (sd << ax) | (1 << a), (sd << ax) | (1 << a) | (1 << b), (sd << ax) | (1 << b)]; fs.append([idx[k, ax] for k in q]); ms.append(mat)
            for sa in (0, 1):
                for sb in (0, 1): k = (sa << a) | (sb << b); k2 = k | (1 << ax); fs.append([idx[k, a], idx[k2, a], idx[k2, b], idx[k, b]]); ms.append(e)
        for i in range(8): fs.append([idx[i, 0], idx[i, 1], idx[i, 2]]); ms.append(e)
        s.add(vs, fs, ms)
    def cbox(s, sx, sy, sz, mat, c=0.1, z=0.0, x=0.0, y=0.0, edge=None): s.box(x - sx / 2, x + sx / 2, y - sy / 2, y + sy / 2, z, z + sz, mat, c, edge)
    def lathe(s, prof, mat, seg=32, smooth=True, cap=True):
        """Turned part about z: prof = [(z, r)]; mat may be a list, one per ring."""
        vs = [(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z) for z, r in prof for k in range(seg)]
        for i in range(len(prof) - 1): s.add(vs[i * seg:(i + 2) * seg], [(k, (k + 1) % seg, (k + 1) % seg + seg, k + seg) for k in range(seg)], mat[i] if isinstance(mat, list) else mat, smooth)
        if cap: s.add(vs[-seg:], [tuple(range(seg))], mat[-1] if isinstance(mat, list) else mat)
    def prism(s, out, a0, a1, axis, mat, c=0.15, edge=None):
        """A closed outline pushed along an axis, with chamfered rims. axis 'y': outline is (x, z); axis 'x': outline is (y, z)."""
        n = len(out); ar = sum(out[i][0] * out[(i + 1) % n][1] - out[(i + 1) % n][0] * out[i][1] for i in range(n)); P = [Vector((*p, 0)) for p in (out if ar > 0 else out[::-1])]; ins = []
        for i in range(n):
            a = (P[i] - P[i - 1]).normalized(); b = (P[(i + 1) % n] - P[i]).normalized(); na, nb = Vector((-a.y, a.x, 0)), Vector((-b.y, b.x, 0)); m = na + nb
            m = m.normalized() if m.length > 1e-6 else na; ins.append(P[i] + m * (c / max(0.5, m.dot(na))))
        L_ = [(ins, a0), (P, a0 + c), (P, a1 - c), (ins, a1)] if c else [(P, a0), (P, a1)]
        vs = [((p.x, a, p.y) if axis == 'y' else (a, p.x, p.y)) for ring, a in L_ for p in ring]; fs, ms = [], []; e = mat if edge is None else edge
        for l in range(len(L_) - 1):
            for k in range(n): a, b = l * n + k, l * n + (k + 1) % n; fs.append((a, b, b + n, a + n)); ms.append(e)
        fs += [tuple(range(n)), tuple(range((len(L_) - 1) * n, len(L_) * n))]; ms += [mat, mat]; s.add(vs, fs, ms)
    def tube(s, pts, r, mat, seg=20, cr=True, flat=None):
        P = [Vector(p) for p in pts]; C = P
        if cr:
            P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
            for i in range(1, len(P) - 2):
                a, b, c, d = P[i - 1:i + 3]; n = max(4, int((c - b).length / 1.2))
                for k in range(n): t = k / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
            C.append(P[-2])
        vs, fs, nr = [], [], None
        for i, p in enumerate(C):
            t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr)
            for k in range(seg): a = 2 * math.pi * k / seg; vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * r)
        for i in range(len(C) - 1):
            for k in range(seg): a, b = i * seg + k, i * seg + (k + 1) % seg; fs.append((a, b, b + seg, a + seg))
        s.add(vs, fs, mat, smooth=True); s.add(vs[:seg], [tuple(range(seg))], mat); s.add(vs[-seg:], [tuple(range(seg))], mat)
    def obj(s, name, uvart=None, uvplane=None):
        me = bpy.data.meshes.new(name); V = np.asarray(s.v, np.float64); me.from_pydata((V * MM).tolist(), [], s.f)
        s.me = me; LATE.append((me, list(s.m))); me.polygons.foreach_set("use_smooth", s.sm)
        ul = me.uv_layers.new(name="UVMap")
        if uvart:
            li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li); a, b = uvplane
            uv = np.stack([(V[:, a] - uvart.x0) / (uvart.x1 - uvart.x0), (V[:, b] - uvart.y0) / (uvart.y1 - uvart.y0)], 1).astype(np.float32); ul.data.foreach_set("uv", uv[li].ravel())
        me.update(); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o


# ── the motion ───────────────────────────────────────────────────────────────
TAU = 2 * math.pi
def ss(f, a, b): t = min(1.0, max(0.0, (f - a) / (b - a))); return t * t * t * (t * (6 * t - 15) + 10)
def th(f): return TAU * ((f - 1) % NF) / NF
class Sway:
    """One hanging loop in the draught, which only stirs it: slow tones of 2 to 4 whole cycles a loop, mixed differently for each cable.
    span: how far its middle travels from end to end, in mm."""
    def __init__(s, seed, k, span):
        r = random.Random(seed); s.k, s.p, s.q, s.amp, s.mid = k, [r.uniform(0, TAU) for _ in range(5)], r.uniform(0.35, 0.7), 1.0, 0.0
        v = [s.at(f)[0] for f in range(1, NF + 1)]; s.amp, s.mid = span / (max(v) - min(v)), (max(v) + min(v)) / 2
    def at(s, f):
        t = th(f); k, p = s.k, s.p
        a = math.sin(k * t + p[0]) + s.q * math.sin((k + 1) * t + p[1]) + 0.3 * math.sin((5 - k) * t + p[2]); b = 0.6 * math.sin((k + 1) * t + p[3]) + 0.4 * math.sin(k * t + p[4])
        return s.amp * (a - s.mid), s.amp * 0.3 * b               # swing, bob (mm)
def aisle(f):
    """The lamp of the next aisle: comes on over a second and a half, stays, dims away. Never exactly 0."""
    f = (f - 1) % NF + 1; return 0.04 + 0.96 * (ss(f, 70, 122) - ss(f, 205, 268))
class Blink:
    """Traffic on a port: bursts of soft dips, each at least 7 frames from full to low, spaced irregularly."""
    def __init__(s, seed):
        r = random.Random(seed); s.ev = []; f = r.uniform(0, 30)
        while f < NF - 24: w = r.uniform(7, 11); s.ev.append((f, w, r.uniform(0.6, 0.92))); f += 2 * w + (r.uniform(2, 9) if r.random() < 0.65 else r.uniform(25, 60))
    def at(s, f):
        f = (f - 1) % NF; v = 1.0
        for a, w, d in s.ev: v = min(v, 1 - d * (ss(f, a, a + w) - ss(f, a + w, a + 2 * w)))
        return v

# ── drawn wear: scratches in the paint, and the strokes printed on the strips ───────────────────────────────────────────────
WX, WZ, WK = (-120.0, 160.0), (-80.0, 80.0), 12                   # the part of the front that is drawn, and its pixels per mm
def draw_front(ports):
    r = random.Random(5); sz = (int((WX[1] - WX[0]) * WK), int((WZ[1] - WZ[0]) * WK)); im = [Image.new("L", sz, 0) for _ in range(3)]; d = [ImageDraw.Draw(i) for i in im]
    P = lambda x, z: ((x - WX[0]) * WK, (WZ[1] - z) * WK)
    for i in range(230):                                          # short scratches, thick around the ports where plugs were fumbled
        if i < 150: x, z = r.choice(ports); x += r.gauss(0, 8); z += r.gauss(0, 7)
        else: x, z = r.uniform(*WX), r.uniform(*WZ)
        a = r.gauss(0.3, 0.7); l = r.expovariate(1 / 2.6) + 0.5; c = r.gauss(0, 0.12); q = []
        for k in range(9): q.append(P(x, z)); x += math.cos(a) * l / 8; z += math.sin(a) * l / 8; a += c
        d[0].line(q, fill=int(r.uniform(40, 130)), width=1 if r.random() < 0.8 else 2, joint="curve")
    p, w, h = 0.55, 0.15, 1.15                                      # printed strokes: one weight, one pitch, one height, straight baselines
    for x0, z0, n in PRINT:
        for i in range(n):
            x = x0 + i * p; q = r.random()
            if n > 5 and q < 0.18: continue
            a, b = P(x, z0 + h), P(x + w, z0); d[1].rectangle((*a, *b), fill=255)
    im[0] = im[0].filter(ImageFilter.GaussianBlur(0.7)); im[1] = im[1].filter(ImageFilter.GaussianBlur(0.8)); path = os.path.join(TEX, "front.png"); Image.merge("RGB", im).save(path); return path
def painted(name, col, rough, drawn=None, dust=0.45, wear=0.5):
    """Powder coat: a shallow orange-peel skin, patchy sheen, rubbed paler areas; scratches show the grey primer and bare steel."""
    m, N, L, b = new_mat(name); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Specular IOR Level"].default_value = 0.45
    big = noise(N, L, P, 45.0, 4.0, 0.62); peel = noise(N, L, P, 900.0, 2.0, 0.5); c = mix(N, L, rng(N, L, big, 0.35, 0.72, 0.0, wear), lin(col), [min(1, v * 1.9 + 0.006) for v in lin(col)[:3]] + [1])
    ro = rng(N, L, big, 0.30, 0.70, rough + 0.07, rough - 0.05); h = peel
    if drawn:
        s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); cb = N.new("ShaderNodeCombineXYZ")
        L.new(rng(N, L, s.outputs[0], WX[0] * MM, WX[1] * MM, 0, 1), cb.inputs[0]); L.new(rng(N, L, s.outputs[2], WZ[0] * MM, WZ[1] * MM, 0, 1), cb.inputs[1])
        t = N.new("ShaderNodeTexImage"); im = bpy.data.images.load(drawn); im.colorspace_settings.name = 'Non-Color'; t.image = im; t.interpolation = 'Cubic'; t.extension = 'CLIP'; L.new(cb.outputs[0], t.inputs[0])
        q = N.new("ShaderNodeSeparateColor"); L.new(t.outputs[0], q.inputs[0]); n = N.new("ShaderNodeSeparateXYZ"); L.new(G.outputs["Normal"], n.inputs[0]); front = rng(N, L, n.outputs[1], -0.9, -0.6, 1.0, 0.0)
        sc_ = mth(N, L, 'MULTIPLY', q.outputs[0], front); pr = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', q.outputs[1], front), rng(N, L, noise(N, L, P, 700.0, 3.0), 0.3, 0.55, 0.45, 0.8))
        c = mix(N, L, pr, c, lin("#6f706d")); c = mix(N, L, mth(N, L, 'MULTIPLY', sc_, 0.75), c, lin("#8e9192")); h = mth(N, L, 'SUBTRACT', peel, mth(N, L, 'MULTIPLY', sc_, 1.2))
    L.new(ro, b.inputs["Roughness"]); L.new(mix(N, L, dust_on(N, L, P, G, dust), c, lin("#8d8982")), b.inputs["Base Color"]); bump(N, L, b, h, 0.00004, 0.5); return m
def jacket(name, col, rough=0.50, spec=0.42, dust=0.30, print_=None):
    """Cable jacket: matte PVC; the twisted pairs show through as a slow, shallow twist; scuffs; a film of dust on top."""
    m, N, L, b = new_mat(name); G = geo(N); uv = N.new("ShaderNodeUVMap"); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Specular IOR Level"].default_value = spec
    s = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], s.inputs[0])                        # u: mm / 10 along the cable, v: once around
    tw = mth(N, L, 'SINE', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s.outputs[0], TAU / 2.6), mth(N, L, 'MULTIPLY', s.outputs[1], TAU * 2)))
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.8, 6.0, 6.0); rd = N.new("ShaderNodeCombineXYZ"); L.new(s.outputs[0], rd.inputs[0]); an_ = mth(N, L, 'MULTIPLY', s.outputs[1], TAU); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'COSINE', an_), 0.16), rd.inputs[1]); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'SINE', an_), 0.16), rd.inputs[2]); L.new(rd.outputs[0], mp.inputs[0]); scuff = noise(N, L, mp.outputs[0], 2.2, 4.0, 0.65); fine = noise(N, L, mp.outputs[0], 26.0, 2.0, 0.6)
    base = lin(col); c = mix(N, L, rng(N, L, scuff, 0.40, 0.72, 0.0, 0.75), base, [v * 0.70 for v in base[:3]] + [1])
    rub = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 330.0, 5.0, 0.72), 0.60, 0.70, 0.0, 1.0), 0.20); c = mix(N, L, rub, c, [min(1, v * 0.6 + 0.16) for v in base[:3]] + [1])
    L.new(mix(N, L, dust_on(N, L, P, G, dust), c, lin("#8d8982")), b.inputs["Base Color"]); L.new(rng(N, L, scuff, 0.32, 0.70, rough + 0.05, rough - 0.03), b.inputs["Roughness"])
    n1 = bump(N, L, b, tw, 0.00009, 0.5); bump(N, L, b, fine, 0.000006, 0.4, prev=n1); return m
def clear_mat():
    """Clear moulded plastic: refracts, faintly smoky, fine haze; it lets the light through to what is inside."""
    m, N, L, b = new_mat("clear_plastic"); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 1.49
    b.inputs["Base Color"].default_value = (0.86, 0.90, 0.92, 1); L.new(rng(N, L, noise(N, L, P, 420.0, 3.0, 0.6), 0.35, 0.7, 0.05, 0.16), b.inputs["Roughness"])
    lp = N.new("ShaderNodeLightPath"); tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (0.72, 0.76, 0.78, 1); mx = N.new("ShaderNodeMixShader"); out = [n for n in N if n.type == 'OUTPUT_MATERIAL'][0]
    ml = N.new("ShaderNodeBsdfDiffuse"); ml.inputs[0].default_value = (0.62, 0.68, 0.70, 1); hz = N.new("ShaderNodeMixShader"); fr = N.new("ShaderNodeLayerWeight"); fr.inputs[0].default_value = 0.35
    L.new(rng(N, L, fr.outputs[1], 0.0, 1.0, 0.11, 0.50), hz.inputs[0]); L.new(b.outputs[0], hz.inputs[1]); L.new(ml.outputs[0], hz.inputs[2])          # the haze of moulded polycarbonate, denser toward the edges
    L.new(lp.outputs["Is Shadow Ray"], mx.inputs[0]); L.new(hz.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0]); return m
def fabric(name, col):
    """Hook-and-loop tape: a napped, dead-matt weave that has caught some dust."""
    m, N, L, b = new_mat(name); P = N.new("ShaderNodeTexCoord").outputs["Object"]; G = geo(N); n = noise(N, L, P, 2600.0, 3.0, 0.7); b.inputs["Roughness"].default_value = 0.92; b.inputs["Specular IOR Level"].default_value = 0.15
    c = mix(N, L, rng(N, L, n, 0.35, 0.7, 0, 1), lin(col), [v * 1.8 + 0.003 for v in lin(col)[:3]] + [1]); L.new(mix(N, L, dust_on(N, L, P, G, 0.6), c, lin("#8d8982")), b.inputs["Base Color"])
    bump(N, L, b, n, 0.00035, 0.8); return m

# ── where the ports are ──────────────────────────────────────────────────────
PITCH = 14.0; ZR = 7.3                                            # port pitch, height of the two rows of the switch (+ upper, - lower)
UP = [i * PITCH for i in range(-6, 7)]; PPZ = 44.45; PPX = [-8.0 + 17.5 * i for i in range(-4, 6)]
HERO = 0
PRINT = [(x - 3.3, 17.6, 3 if i % 2 else 4) for i, x in enumerate(UP)] + [(x - 3.3, -19.4, 4 if i % 3 else 3) for i, x in enumerate(UP)] + [(x - 6, 57.8, 9) for x in PPX] + [(94.0, 8.0, 12), (94.0, 5.4, 8)]
FRONT = draw_front([(x, z) for x in UP for z in (ZR, -ZR)] + [(x, PPZ) for x in PPX])
NAMES = "PAINT PAINT2 EDGE SHIELD STEEL BLACK DARK TINPIN ZINC THROAT".split()
for i, n in enumerate(NAMES): globals()[n] = i
MATS = [painted("switch_paint", "#1b1f22", 0.46, FRONT), painted("rack_paint", "#15181a", 0.50, FRONT), metal("rubbed_edge", "#6e7274", 0.42, scale=700.0, tk=0.8), metal("port_shield", "#9a9c9c", 0.36, stretch=(0.1, 1, 1), scale=1500.0, tarnish="#4b4a47", tk=0.7),
        metal("screw_steel", "#5e6061", 0.50, scale=900.0, tarnish="#4a4642", tk=0.6), coat("port_plastic", "#0b0c0d", 0.42, dust=0.25), plain("port_dark", "#020202", 0.9, spec=0.0), metal("contact_tin", "#76756f", 0.42, bmp=0), metal("zinc_nut", "#7c8081", 0.45, scale=600.0, tk=0.6), coat("throat", "#85888a", 0.45, metal=0.45, dust=0.1)]
def done(k, name):
    o = k.obj(name); me, idx = LATE.pop()
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update(); return o

# ── sheet metal with round holes ─────────────────────────────────────────────
def perforated(k, x0, x1, z0, z1, y, p, r, mat, depth=1.2):
    """Real holes: each cell is a square with a round opening and its wall; rows are staggered by half a pitch."""
    nx, nz = max(1, round((x1 - x0) / p)), max(1, round((z1 - z0) / p)); px, pz = (x1 - x0) / nx, (z1 - z0) / nz; n = 16; V, F = [], []
    for j in range(nz):
        for i in range(nx):
            cx, cz = x0 + (i + 0.5) * px, z0 + (j + 0.5) * pz; b = len(V); sq = []
            for q in range(n):
                a = TAU * (q + 0.5) / n; c, s = math.cos(a), math.sin(a); m = max(abs(c), abs(s)); sq.append((cx + c / m * px / 2, y, cz + s / m * pz / 2)); 
            V += sq + [(cx + r * math.cos(TAU * (q + 0.5) / n), y, cz + r * math.sin(TAU * (q + 0.5) / n)) for q in range(n)] + [(cx + r * math.cos(TAU * (q + 0.5) / n), y + depth, cz + r * math.sin(TAU * (q + 0.5) / n)) for q in range(n)]
            for q in range(n): e = (q + 1) % n; F += [(b + q, b + e, b + n + e, b + n + q), (b + n + q, b + n + e, b + 2 * n + e, b + 2 * n + q)]
            for ca in (45, 135, 225, 315):                        # the four corners of the cell
                a = math.radians(ca); q = int((ca / 360) * n - 0.5 + 1e-6); V.append((cx + math.copysign(px / 2, math.cos(a)), y, cz + math.copysign(pz / 2, math.sin(a)))); F.append((b + q, len(V) - 1, b + (q + 1) % n))
    k.add(V, F, mat)

# ── one port, seen from the front: a folded metal shield round a stepped opening ───────────────────────────────────────────
def port(k, leds=True):
    """Origin at the centre of the plug, latch side up (+z). Opening 12.0 x 8.0, notch for the latch 6.6 wide."""
    X, Z0, Z1 = 6.85, -5.2, 8.6; S = SHIELD
    k.box(-X, -6.0, -0.9, 0.6, Z0, Z1, S, 0.18); k.box(6.0, X, -0.9, 0.6, Z0, Z1, S, 0.18); k.box(-6.1, 6.1, -0.9, 0.6, Z0, -4.0, S, 0.18); k.box(-6.1, 6.1, -0.9, 0.6, 7.3, Z1, S, 0.18)
    for sd in (-1, 1): k.box(*sorted((sd * 3.4, sd * 6.1)), -0.75, 0.6, 4.05, 7.4, S if not leds else BLACK, 0.12)
    k.box(-6.4, -6.0, 0.3, 15, -4.3, 4.3, THROAT, 0.05); k.box(6.0, 6.4, 0.3, 15, -4.3, 4.3, THROAT, 0.05); k.box(-6.2, 6.2, 0.3, 15, -4.4, -4.0, THROAT, 0.05)         # the lined throat
    k.box(-6.2, 6.2, 14.6, 15, -4.4, 7.4, DARK, 0.05); k.box(-3.8, 3.8, 0.4, 15, 7.2, 7.5, S, 0.05)
    for sd in (-1, 1):
        k.box(*sorted((sd * 3.4, sd * 6.2)), 0.5, 15, 4.0, 4.3, BLACK, 0.05); k.box(*sorted((sd * 3.4, sd * 3.7)), 0.5, 15, 4.0, 7.4, BLACK, 0.05)
        k.prism([(-0.6, -1.6), (3.0, -1.6), (3.0, 1.6), (-0.6, 1.6)], *sorted((sd * 5.55, sd * 5.8)), 'x', S, 0.05)                                       # the spring that touches the plug's shell
    for i in range(8): x = (i - 3.5) * 1.02; k.prism([(3, -3.9), (13, 1.8), (13, 1.3), (3.4, -4.1)], x - 0.2, x + 0.2, 'x', TINPIN, 0)

# ── the fronts ───────────────────────────────────────────────────────────────
def at_port(k, x, z, up): k.T = Matrix.Translation((x, 0, z)) @ (Matrix.Identity(4) if up else Matrix.Rotation(math.pi, 4, 'Y')); return k
def screw(k, x, z, y=-1.6, r=3.6):
    k.T = Matrix.Translation((x, y, z)) @ Matrix.Rotation(H90, 4, 'X') @ Matrix.Rotation(x * 7 + z, 4, 'Z')
    k.lathe([(-0.2, r + 1.7), (0.5, r + 1.7), (0.7, r + 1.5), (0.7, r)], ZINC, seg=36, cap=False); k.lathe([(0.6, r), (1.3, r * 0.98), (2.0, r * 0.86), (2.5, r * 0.62), (2.65, r * 0.46), (2.6, r * 0.42)], STEEL, seg=36, cap=False)
    k.lathe([(2.6, r * 0.42), (1.0, r * 0.38)], STEEL, seg=6, smooth=False, cap=False); k.lathe([(1.05, r * 0.40), (1.0, 0.01)], DARK, seg=6, smooth=False); k.at()
H90 = math.pi / 2; EARX = 88.0; EAR1 = 121.0; T = 1.6
k = Kit()
# the switch: strips above and below the port block, a vented field, the ear
XB = UP[-1] + 7.1; XA = UP[0] - 7.1
for z0, z1 in ((16.0, 21.9), (-21.9, -16.0)): k.box(-190, XB + 0.4, -T, 0, z0, z1, PAINT, 0.35, edge=EDGE)
k.box(XB, EAR1, -T, 0, -21.9, -13.5, PAINT, 0.35, edge=EDGE); k.box(XB, EAR1, -T, 0, 13.5, 21.9, PAINT, 0.35, edge=EDGE); k.box(XB + 17, EAR1, -T, 0, -14, 14, PAINT, 0.3)
k.box(-190, XA, -T, 0, -16.2, 16.2, PAINT, 0.3); k.box(XB - 0.2, XB + 1.5, -T, 0, -14, 14, PAINT, 0.2)
perforated(k, XB + 1.4, XB + 17.1, -13.6, 13.6, -T + 0.3, 3.9, 1.35, PAINT); k.box(XB, XB + 18, 8, 9, -14, 14, DARK, 0.1)
for x in UP: at_port(k, x, ZR, True); port(k); at_port(k, x, -ZR, False); port(k)
k.at(); k.box(XA - 1, XB + 1, 16, 17, -17, 17, DARK, 0.1); k.box(XA, XB, -0.55, 0.6, -2.3, -0.12, SHIELD, 0.2); k.box(XA, XB, -0.55, 0.6, 0.12, 2.3, SHIELD, 0.2)
# the patch panel above: a black steel strip, each jack in its own frame, a strip for labels
z = PPZ; k.box(-190, EAR1, -T, 0, z + 11.0, z + 21.9, PAINT2, 0.35, edge=EDGE); k.box(-190, EAR1, -T, 0, z - 21.9, z - 9.5, PAINT2, 0.35, edge=EDGE)
for a, b in zip([-190 + 7] + PPX, PPX + [EAR1 + 7.4]): k.box(a + 7.4, b - 7.4, -T, 0, z - 10, z + 11.5, PAINT2, 0.2)
for x in PPX: at_port(k, x, z + 1.0, False); port(k, leds=False); k.at()
# the cable manager below and a vented blank under it
z = -44.45; k.box(-190, EAR1, -T, 0, z + 14, z + 21.9, PAINT2, 0.35, edge=EDGE); k.box(-190, EAR1, -T, 0, z - 21.9, z - 16, PAINT2, 0.35, edge=EDGE); k.box(80, EAR1, -T, 0, z - 17, z + 15, PAINT2, 0.3); perforated(k, -160, 80.2, z - 16.2, z + 14.2, -T + 0.3, 5.06, 1.75, PAINT2)
z = -88.9; k.box(-190, EAR1, -T, 0, z - 21.9, z + 21.9, PAINT, 0.35, edge=EDGE)
for z in (0, PPZ, -PPZ, -2 * PPZ, 2 * PPZ):
    for s_ in (-15.9, 15.9): screw(k, 107.0, z + s_)
k.box(-190, EAR1, -T, 0, 2 * PPZ - 21.9, 2 * PPZ + 21.9, PAINT, 0.35, edge=EDGE)
k.box(-190, EAR1 + 6, 3, 4, -120, 120, DARK, 0.1)                 # nothing shines through the gaps
# the rack's post: an L of folded steel with square holes; cage nuts sit in some of them
PX0, PX1 = 100.0, 137.0; hz = []
for u in range(-6, 7): hz += [44.45 * u + d for d in (-15.9, 0.0, 15.9)]
hx0, hx1 = 123.2, 132.4
k.box(PX0, hx0, 0.2, 2.6, -330, 330, PAINT2, 0.3, edge=EDGE); k.box(hx1, PX1, 0.2, 2.6, -330, 330, PAINT2, 0.3, edge=EDGE); k.box(PX1 - 2.4, PX1, 0.2, 58, -330, 330, PAINT2, 0.4, edge=EDGE)
for a, b in zip(hz, hz[1:]): k.box(hx0 - 0.1, hx1 + 0.1, 0.2, 2.6, a + 4.6, b - 4.6, PAINT2, 0.15)
k.box(PX0, PX1 - 1, 12, 13, -330, 330, DARK, 0.1)
for i, zz in enumerate(hz):
    if i % 5 in (1, 2): k.box(hx0 + 0.6, hx1 - 0.6, -0.5, 5, zz - 4.0, zz + 4.0, ZINC, 0.5); k.at(127.8, -0.45, zz); k.T = k.T @ Matrix.Rotation(H90, 4, 'X'); k.lathe([(0.0, 3.6), (0.7, 3.4), (0.7, 2.6), (-3, 2.5)], ZINC, seg=24, cap=False); k.lathe([(0.1, 2.6), (0.05, 0.01)], DARK, seg=24); k.at()
def ring(k, pts, r=2.6): k.tube(pts, r, PAINT2, seg=18)
# steel loops: two on the manager for the bundle that runs along, two on the post for the one that drops
def loop_xz(x): return [(x, 0, -53), (x, -36, -52), (x, -53, -51), (x, -61, -45), (x, -62, -30), (x, -61, -20)]
for x in (112,): ring(k, loop_xz(x))
for zz in (95, -78, -190): ring(k, [(PX1 - 1, 40, zz), (PX1 + 12, 40, zz), (PX1 + 44, 36, zz), (PX1 + 50, 24, zz), (PX1 + 50, -30, zz), (PX1 + 42, -40, zz), (PX1 + 12, -42, zz), (PX1 + 2, -36, zz), (PX1 - 1, 5, zz)])
done(k, "rack_front")

# ── plug, boot, cable ────────────────────────────────────────────────────────
def mesh_np(name, V, F, mats, uv=None, smooth=True, midx=None):
    me = bpy.data.meshes.new(name); me.from_pydata((np.asarray(V, np.float64) * MM).tolist(), [], F); me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    for m in mats: me.materials.append(m)
    if midx is not None: me.polygons.foreach_set("material_index", midx)
    if uv is not None: li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li); me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32)[li].ravel())
    me.update(); return me
def grid_faces(n, m): return [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(n - 1) for j in range(m)]
CLEAR = clear_mat()
def plug_mesh():
    """The clear body (visible from the port's face to the boot), its latch, and the notches of the mould."""
    q = Kit(); q.prism([(-5.85, -3.35), (5.85, -3.35), (5.85, 3.3), (-5.85, 3.3)], -15.5, 9.0, 'y', 0, 0.55); q.box(-5.95, 5.95, -9.6, -8.2, -3.5, 3.45, 0, 0.25); q.box(-6.0, 6.0, -2.2, -1.2, -3.5, 3.45, 0, 0.25)
    latch = [(6.5, 3.2), (6.5, 4.0), (2.0, 5.2), (0.6, 5.2), (0.4, 4.7), (-6.0, 5.9), (-12.0, 7.2), (-20.0, 8.3), (-20.4, 7.8), (-20.0, 7.3), (-12.0, 6.2), (-6.0, 4.9), (0.0, 3.9), (4.0, 3.2)]
    q.prism(latch, -3.05, 3.05, 'x', 0, 0.22); o = q.obj("tmp"); LATE.pop(); me = o.data; bpy.data.objects.remove(o); me.materials.append(CLEAR); return me
WIRE = [plain("w%d" % i, c, 0.45) for i, c in enumerate(["#8a8d8a", "#4d6470", "#7d827c", "#33524c", "#5c6e78", "#8b8c86", "#4a4643", "#6d7274"])]
def wires_mesh(jk):
    """Inside the clear body: the jacket's end, pressed flat, and eight conductors that fan out into their row."""
    V, F, M = [], [], []; m = 20; secs = [(-17, 3.1, 3.1), (-13.0, 3.1, 3.0), (-11.2, 3.6, 2.4), (-9.6, 3.9, 2.2), (-9.4, 3.5, 1.9), (-9.4, 0.1, 0.1)]
    for y, a, b in secs: V += [(a * math.cos(TAU * j / m), y, -0.4 + b * math.sin(TAU * j / m)) for j in range(m)]
    F += grid_faces(len(secs), m); M += [8] * len(F)
    for i in range(8):
        x1 = (i - 3.5) * 1.02; n = 10; b0 = len(V); g = 10
        for t in range(n):
            u = t / (n - 1); e = u * u * (3 - 2 * u); c = Vector((x1 * (0.62 + 0.38 * e), -9.6 + 17 * u, (0.9 if i % 2 else -0.9) * (1 - e) - 0.4 - 1.2 * e)); V += [(c.x + 0.48 * math.cos(TAU * j / g), c.y, c.z + 0.48 * math.sin(TAU * j / g)) for j in range(g)]
        f = [(b0 + a, b0 + b, b0 + c, b0 + d) for a, b, c, d in grid_faces(n, g)]; F += f; M += [i] * len(f)
    return mesh_np("inside_plug", V, F, WIRE + [jk], uv=[(p[1] / 10, 0.3) for p in V], midx=M)
def boot_mesh(mat, rc):
    """Moulded strain relief: a square socket over the plug, two ears beside the latch, then a neck cut by staggered slots so that it bends."""
    ys = np.concatenate([[-9.0, -9.0, -9.15, -9.4], np.arange(-9.8, -44.0, -0.16), [-44.1, -44.25, -44.25]]); m = 120; an = TAU * np.arange(m) / m; V = []
    sm = lambda x, a, b: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
    for i, y in enumerate(ys):
        s = -y; t = float(sm(s, 18.0, 25.5)); w = 6.75 * (1 - t) + 4.75 * t; h = 5.0 * (1 - t) + 4.75 * t; ex = 7.0 * (1 - t) + 2.0 * t       # superellipse: square to round
        tp = float(sm(s, 26.0, 44.0)); w -= tp * (4.75 - rc - 0.75); h -= tp * (4.75 - rc - 0.75)
        c, sn = np.cos(an), np.sin(an); r = (np.abs(c / w) ** ex + np.abs(sn / h) ** ex) ** (-1 / ex)
        if s > 25.5:                                              # slots: pairs left and right, then top and bottom
            ph = (s - 26.6) / 2.55; kx = math.floor(ph); fr = (ph - kx) * 2.55
            if 0 <= kx < 6: d = float(sm(fr, 0.0, 0.32) * (1 - sm(fr, 1.0, 1.32))); face = np.abs(c) if kx % 2 == 0 else np.abs(sn); r = r - 1.25 * d * sm(face, 0.42, 0.56)
        if 11 < s < 18: g = float(sm(s, 11, 11.5) * (1 - sm(s, 17.2, 17.8))); r = r + g * 0.32 * sm(np.sin((s - 11.4) * TAU / 1.7), 0.0, 0.7) * sm(np.abs(c), 0.86, 0.92)   # grip ribs on the sides
        inset = [1.6, 0.35, 0.1, 0.0][i] if i < 4 else ([0.12, 0.4, 0.75][i - len(ys) + 3] if i >= len(ys) - 3 else 0.0)
        r = r - inset; V.append(np.stack([r * c, np.full(m, y), r * sn - 0.1], 1))
    V = np.concatenate(V).tolist(); F = grid_faces(len(ys), m); uv = [(p[1] / 10, math.atan2(p[2], p[0]) / TAU) for p in V]
    q = Kit()
    for sd in (-1, 1): q.prism([(-9.6, 4.0), (-9.6, 5.6), (-9.9, 6.4), (-10.6, 6.9), (-15.0, 7.3), (-17.0, 7.2), (-18.6, 6.7), (-20.4, 5.7), (-22.4, 4.7), (-24.0, 4.2), (-24.0, 3.6)], *sorted((sd * 3.6, sd * 5.6)), 'x', 0, 0.6)
    b = len(V); V += q.v; F += [tuple(i + b for i in f) for f in q.f]; uv += [(p[1] / 10, 0.25) for p in q.v]
    me = mesh_np("boot", V, F, [mat], uv=uv); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    me.polygons.foreach_set("use_smooth", [i < len(F) - len(q.f) for i in range(len(F))]); return me
PLUG = plug_mesh()
def bez(p0, p1, p2, p3, n=40):
    t = np.linspace(0, 1, n)[:, None]; p0, p1, p2, p3 = (np.array(p, float) for p in (p0, p1, p2, p3)); return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3
def path(*segs):
    P = [segs[0]] + [s[1:] for s in segs[1:]]; P = np.concatenate(P); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = int(d[-1] / 1.3); u = np.linspace(0, d[-1], n)
    P = np.stack([np.interp(u, d, P[:, i]) for i in range(3)], 1)
    for _ in range(6): P[1:-1] = 0.5 * P[1:-1] + 0.25 * (P[:-2] + P[2:])                                        # no kinks where two curves meet
    return P, u
QUEUE, BOOTS = [], []
def cable(*a, **kw): QUEUE.append([a, kw])                        # laid first, built once all of them have settled against each other
def weight(u, span, axis):
    q = np.clip((u - span[0]) / (span[1] - span[0]), 0, 1); return np.sin(math.pi * q) ** 2, np.array(axis, float) / np.linalg.norm(axis)
BOB = np.array([0.15, 0.1, 1.0])
def pairs(X, d):
    """All pairs of points closer than about d, found through a grid of cells."""
    c = np.floor(X / d).astype(np.int64) + 500; key = (c[:, 0] * 1000 + c[:, 1]) * 1000 + c[:, 2]; o = np.argsort(key, kind="stable"); K = key[o]; out = []
    for off in (0, 1, 999, 1000, 1001, 998999, 999000, 999001, 999999, 1000000, 1000001, 1000999, 1001000, 1001001):          # half of the 27 neighbours
        lo, hi = np.searchsorted(K, key + off), np.searchsorted(K, key + off, side="right"); n = hi - lo; a = np.repeat(np.arange(len(X)), n); b = o[np.repeat(lo, n) + np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)]
        k_ = (a < b) if off == 0 else np.ones(len(a), bool); a, b = a[k_], b[k_]; k_ = ((X[a] - X[b]) ** 2).sum(1) < d * d; out.append(np.stack([a[k_], b[k_]], 1))
    return np.concatenate(out)
def settle(rounds=420, gap=0.35):
    """No cable passes through another at any moment of the loop: the lines are pushed apart where they touch, over frames spread
    through the loop, while each stays fixed at its boot and smooth along its length."""
    L_, n0 = [], 0
    for a, kw in QUEUE:
        nm, P, u, rad, _, _, sway, span, axis = (list(a) + [None] * 3)[:9]; i = np.arange(0, len(P), 2); mv = (*weight(u, span, axis), sway) if sway else None
        L_.append(dict(P=P, i=i, Q=P[i].copy(), D=np.zeros((len(i), 3)), r=rad, mv=mv, w=None if mv is None else mv[0][i], pin=np.clip((u[i] - 3) / 26, 0, 1) if "combed" not in nm and "riser" not in nm else np.ones(len(i))))
    ID = np.concatenate([np.full(len(l["i"]), k_) for k_, l in enumerate(L_)] + [np.full(len(b), -1 - j) for j, b in enumerate(BOOTS)]); RR = np.concatenate([np.full(len(l["i"]), l["r"]) for l in L_] + [np.full(len(b), 5.2) for b in BOOTS]); own = {}
    fr = [1 + (37 * j) % NF for j in range(rounds)]
    for it, f in enumerate(fr):
        X = []
        for l in L_:
            q = l["Q"] + l["D"]
            if l["mv"]: a, b = l["mv"][2].at(f); q = q + l["w"][:, None] * (a * l["mv"][1] + b * BOB)
            X.append(q)
        X = np.concatenate(X + BOOTS); push = np.zeros_like(X); near = np.zeros((0, 2), int) if it % 3 else None
        if near is None: PAIR = pairs(X, 9.5); PAIR = PAIR[ID[PAIR[:, 0]] != ID[PAIR[:, 1]]]
        a, b = PAIR.T; d = X[a] - X[b]; g = np.sqrt((d * d).sum(1)) + 1e-6; ov = RR[a] + RR[b] + gap - g; h = ov > 0; a, b = a[h], b[h]; v = d[h] * (ov[h] * 0.3 / g[h])[:, None]
        for c in range(3): push[:, c] = np.bincount(a, v[:, c], len(X)) - np.bincount(b, v[:, c], len(X))
        n = 0
        for l in L_:
            m = len(l["i"]); p = push[n:n + m]; n += m; nn = np.linalg.norm(p, axis=1)[:, None]; p = p * np.minimum(1, 1.5 / (nn + 1e-9)); l["D"] += p
            for _ in range(2): l["D"][1:-1] = 0.5 * l["D"][1:-1] + 0.25 * (l["D"][:-2] + l["D"][2:])
            l["D"] *= l["pin"][:, None]
    for q, l in zip(QUEUE, L_):
        a = list(q[0]); t = np.arange(len(l["P"])); a[1] = l["P"] + np.stack([np.interp(t, l["i"], l["D"][:, c]) for c in range(3)], 1); q[0] = tuple(a)
def build(name, P, u, r, mat, seg, sway=None, span=None, axis=None):
    """A tube along P. span = (from, to) in mm of length: the free loop between plug and bundle; it moves most in its middle."""
    T_ = np.gradient(P, axis=0); T_ /= np.linalg.norm(T_, axis=1)[:, None]; nr = np.cross(T_[0], [0.31, 0.2, 0.93]); nr /= np.linalg.norm(nr); V, uv = [], []; an = TAU * np.arange(seg) / seg
    for i in range(len(P)): nr = nr - T_[i] * nr.dot(T_[i]); nr /= np.linalg.norm(nr); bn = np.cross(T_[i], nr); V.append(P[i] + r * (np.cos(an)[:, None] * nr + np.sin(an)[:, None] * bn)); uv.append(np.stack([np.full(seg, u[i] / 10), an / TAU], 1))
    V = np.concatenate(V); me = mesh_np(name, V, grid_faces(len(P), seg), [mat], uv=np.concatenate(uv)); c = np.empty(len(me.loops) * 2, np.float32); ul = me.uv_layers[0].data; ul.foreach_get("uv", c); c = c.reshape(-1, 4, 2); w = c[:, 1:3, 1]; w[w < c[:, :1, 1]] = 1.0; c[:, 1:3, 1] = w; ul.foreach_set("uv", c.ravel())      # the last strip runs on to v = 1, not back to 0
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if sway:
        w, ax = weight(u, span, axis)
        o.shape_key_add(name="rest"); KB = []
        for nm, dr in (("swing", ax), ("bob", BOB)):
            kb = o.shape_key_add(name=nm); D = V + np.repeat(w[:, None] * dr[None], seg, axis=0); kb.data.foreach_set("co", (D * MM).astype(np.float32).ravel()); kb.slider_min, kb.slider_max = -10, 10; KB.append(kb)
        MOVERS.append((KB, sway))
    LINES.append((name, P, r, (w, ax, sway) if sway else None))
    return o
MOVERS, LINES = [], []
def put(me, name, M): o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.matrix_world = Matrix.Translation(Vector(M[0]) * MM) @ M[1]; return o
COL = dict(gold=jacket("jacket_amber", "#b98a10", 0.46, dust=0.42), grey=jacket("jacket_greyblue", "#48596c", 0.50), char=jacket("jacket_charcoal", "#181c23", 0.50), teal=jacket("jacket_teal", "#2c4e58", 0.52))
RC = 3.15; BOOT, WIRES = {}, {}
def patch(name, c, x, z, up, segs, sway=None, span_end=None, axis=(0.7, -0.7, 0), r=None, tilt=0.0, seg=28, hang=(0, 0)):
    """One patch cord: plug, boot and the cable that leaves the boot; segs are curves that start at the boot's end.
    hang: how the loop has settled off its drawn curve (mm). It stirs in mid-span only: the last seventh, the bend into the bundle, stays still."""
    if c not in BOOT: BOOT[c] = boot_mesh(COL[c], RC if c == "gold" else 2.9); WIRES[c] = wires_mesh(COL[c])
    r = r or (RC if c == "gold" else 2.9); R_ = Matrix.Rotation(tilt, 4, 'X') @ (Matrix.Identity(4) if up else Matrix.Rotation(math.pi, 4, 'Y')); M = ((x, -0.6, z), R_)
    for me, n in ((PLUG, "plug"), (WIRES[c], "wires"), (BOOT[c], "boot")): put(me, name + "_" + n, ((x, -0.6 - (4.0 if n == "boot" else 0.0), z), R_))
    BOOTS.append(np.array([list(R_ @ Vector((0, y, -0.1))) for y in np.arange(-14, -46, -2.5)]) + np.array(M[0]))
    e = np.array(R_ @ Vector((0, -44, -0.1))) + np.array(M[0]); S0 = bez(e, *[np.array(p) for p in segs[0]]); P, u = path(S0, *segs[1:]); l0 = np.linalg.norm(np.diff(S0, axis=0), axis=1).sum()
    w, ax = weight(u, (6.0, l0 + (span_end or 0)), axis); w = w * (1 + 0.25 * np.cos(math.pi * np.clip((u - 6.0) / (l0 + (span_end or 0) - 6.0), 0, 1))); P = P + w[:, None] * (hang[0] * ax + hang[1] * BOB)
    return cable(name, P, u, r, COL[c], seg, sway, (4.0, l0 * 0.86), axis)
def B(k_, x): """Place k_ in the bundle that runs along the manager, at x; a slight weave so that it is combed, not extruded.""" ; y, z = BUN[k_]; return np.array([x, BY + y + 0.7 * math.sin(x / 37 + k_ * 2.1), BZ + z + 0.7 * math.cos(x / 31 + k_ * 1.7)])
BY, BZ = -42.0, -39.0; D_ = 6.0
BUN = [(-8.6, 6.6), (-2.4, 8.0), (3.0, 7.4), (8.8, 5.2), (-11.9, 0.0), (-6.0, 0.9), (0.0, 1.8), (6.0, 1.1), (-8.8, -5.4), (-3.0, -4.6), (3.0, -4.4), (9.0, -4.8), (-5.8, -10.3), (0.2, -10.4), (6.0, -10.0)]
def tail(k_, x0):
    """From x0 along the manager, through its loop, then over the edge of the post and down with the others."""
    y, z = BUN[k_]; a = np.array([B(k_, x) for x in np.linspace(x0, 122, 30)]); e = a[-1]; dn = np.array([163 + z * 0.95, -12 + y * 0.9, -120.0])
    return [a, bez(e, e + [34, 0, 2 - z * 0.2], dn + [0, 0, 46], dn), bez(dn, dn - [0, 0, 60], dn - [0, 0, 100], dn - [2, 0, 200], 30)]
def drop(k_, x, z, xe, out, sag):
    """The free loop: out of the boot, over its own weight, round into place k_ of the bundle at xe."""
    e = B(k_, xe); return [(np.array([x + 1, -44 - out, z - sag * 0.35]), e + np.array([-out * 0.95, -out * 0.42, -sag]), e)] + tail(k_, xe)
sw = lambda s, k_, a: Sway(s, k_, a)
HANG = [(0.58, -0.02), (2.07, -0.73), (-0.09, -0.33), (0.92, 0.03), (0.78, -0.30), (-1.07, 0.30), (3.24, -0.22), (1.18, 1.04), (0.12, -0.28), (-0.18, 0.05), (0.99, 1.13)]
# the amber cord, and the others of the switch: upper row latch up, lower row latch down
patch("amber", "gold", 0, ZR, True, drop(0, 0, ZR, 96, 42, 1), sw(3, 2, 1.8), 10, axis=(0.75, -0.66, 0.1), seg=44, hang=(3.90, 1.06))
for i, (px, up, c, kb, xe, out, sag, kf) in enumerate([(2, True, "grey", 1, 102, 36, 4, 7), (3, True, "char", 2, 106, 33, 4, 8), (5, True, "teal", 3, 112, 28, 4, 6), (6, True, "grey", 6, 116, 26, 4, 9),
        (1, False, "char", 5, 84, 24, 8, 8), (2, False, "teal", 4, 90, 26, 9, 7), (4, False, "grey", 7, 104, 20, 7, 9)]):
    x = px * PITCH; z = ZR if up else -ZR; patch("cord%d" % i, c, x, z, up, drop(kb, x, z, xe, out, sag), sw(20 + i, 2 + i % 2, 2.0 + 0.15 * i), 8, tilt=0.02 * math.sin(i * 2.3), hang=HANG[i])
# cords from further along the switch, already combed when they come into the picture
for i, (kb, c) in enumerate([(8, "grey"), (9, "char"), (10, "teal"), (12, "char"), (13, "grey"), (14, "char")]):
    a = np.array([B(kb, x) for x in np.linspace(-200, 60, 60)]); P, u = path(a, *tail(kb, 60)); cable("combed%d" % i, P, u, 2.9, COL[c], 22)
# cords of the patch panel: latch down, they hang free across to the bundle on the post
for i, (n, c, sg, kf) in enumerate([(5, "teal", 26, 5), (6, "grey", 30, 7), (8, "char", 24, 6), (9, "grey", 20, 8)]):
    x = PPX[n]; z = PPZ + 1; e = np.array([150 + 6.3 * i, -20 + 5 * (i % 2), 16.0 - 5 * i]); dn = np.array([152 + 6.2 * i, -2 + 6 * (i % 2), -110])
    patch("patch%d" % i, c, x, z, False, [(np.array([x + 2, -78 - 3 * i, z - 8]), e + [-26, -34, sg * 0.5], e), bez(e, e + [10, 13, -sg * 0.3], dn + [0, 0, 60], dn), bez(dn, dn - [0, 0, 60], dn - [0, 0, 100], dn - [0, 0, 200], 30)], sw(50 + i, 3 - i % 2, 2.9 - 0.2 * i), 30, axis=(0.6, -0.8, 0), hang=HANG[7 + i])
for i in range(3):                                                 # what already drops past, from the units above
    c = ["char", "grey", "char", "teal"][i % 4]; a = np.array([[149 + 6.1 * (i % 5) + 1.2 * math.sin(z / 60 + i), 10 + 6.2 * (i // 5) + 1.0 * math.cos(z / 50 + 2 * i), z] for z in np.linspace(330, -330, 60)]); P, u = path(a); cable("riser%d" % i, P, u, 2.95, COL[c], 18)

settle()
for a, kw in QUEUE: build(*a, **kw)

# ── the straps ───────────────────────────────────────────────────────────────
def strap(name, x0, w, pts, mat, seed, tail_at=0.12):
    """Hook-and-loop tape pulled round a bundle: it follows the cables' outline, overlaps itself, and its worn end has lifted."""
    from math import atan2
    C = np.mean(pts, axis=0); n = 160; an = TAU * (np.arange(n) / n + tail_at); rr = random.Random(seed)
    R0 = np.array([max((p - C).dot([math.cos(a), math.sin(a)]) + 2.95 for p in pts) for a in an])                      # support function of the bundle
    out = []; 
    for i in range(n): d = (R0[(i + 1) % n] - R0[i - 1]) / (2 * TAU / n); c, s = math.cos(an[i]), math.sin(an[i]); out.append(C + (R0[i] + 0.15) * np.array([c, s]) + d * np.array([-s, c]))
    out = np.array(out); lap = 34; turn = np.concatenate([out, out[:lap]]); m = len(turn); nrm = np.gradient(turn, axis=0); nrm = np.stack([nrm[:, 1], -nrm[:, 0]], 1); nrm /= np.linalg.norm(nrm, axis=1)[:, None]
    if ((turn[0] - C).dot(nrm[0])) < 0: nrm = -nrm
    off = np.zeros(m); off[n - 12:] = np.linspace(0, 1, lap + 12) ** 0.5 * 1.35; off[-14:] += np.linspace(0, 1, 14) ** 2 * 2.6; V, F = [], []; ws = np.linspace(-0.5, 0.5, 13)
    for i in range(m):
        e = [w * (0.5 + 0.012 * math.sin(i * 0.31 + seed) + rr.uniform(-0.008, 0.008)) for _ in (0, 1)]
        for s_ in (0, 1):
            for v in ws: th_ = 1.25 * (1 - (2 * abs(v)) ** 6 * 0.5); p = turn[i] + nrm[i] * (off[i] + (th_ if s_ == 0 else 0.0)); V.append((x0 + 2 * v * e[int(v > 0)], p[0], p[1]))
    q = len(ws)
    for i in range(m - 1):
        for j in range(q - 1): a = i * 2 * q + j; F += [(a, a + 1, a + 2 * q + 1, a + 2 * q), (a + q, a + q + 1, a + 3 * q + 1, a + 3 * q)]
        for j in (0, q - 1): a = i * 2 * q + j; F.append((a, a + q, a + 3 * q, a + 2 * q))
    a = (m - 1) * 2 * q; F += [(a + j, a + j + 1, a + q + j + 1, a + q + j) for j in range(q - 1)]
    for i in range(1500):                                         # nap: short fibres, most along the edges and at the worn end
        j = rr.randrange(m - 1) if rr.random() < 0.8 else m - 1 - rr.randrange(4); v = rr.choice((-0.5, 0.5)) if rr.random() < 0.6 else rr.uniform(-0.5, 0.5); l = rr.uniform(0.35, 1.0); g = Vector((rr.gauss(1.0 * (v * 2) ** 5, 0.5), *(nrm[j] * rr.uniform(0.3, 1.2)))) ; g = g.normalized() * l
        p = Vector((x0 + v * w, *(turn[j] + nrm[j] * (off[j] + 0.9)))); s = Vector((rr.uniform(-1, 1), rr.uniform(-1, 1), rr.uniform(-1, 1))).cross(g).normalized() * 0.045; b = len(V); mid = p + g * 0.6 + s * 4; V += [tuple(p - s), tuple(p + s), tuple(mid + s * 0.8), tuple(mid - s * 0.8), tuple(p + g + s * 9)]; F += [(b, b + 1, b + 2, b + 3), (b + 3, b + 2, b + 4)]
    me = mesh_np(name, V, F, [mat]); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
def at_x(x): return [min(P, key=lambda p: abs(p[0] - x))[1:] for nm, P, *_ in LINES if nm[:4] in ("ambe", "cord", "comb")]
TAPE = fabric("tape", "#0f1112")
strap("strap_a", 104, 14, at_x(104), TAPE, 3, tail_at=0.36)

# ── port lights ──────────────────────────────────────────────────────────────
LAMPS = []
def led(x, z, up, sd, col, seed, s0):
    m, N, L, b = new_mat("led_%d" % len(LAMPS)); b.inputs["Base Color"].default_value = lin("#141b19"); b.inputs["Roughness"].default_value = 0.35; b.inputs["Emission Color"].default_value = lin(col); m.cycles.emission_sampling = 'NONE'
    q = Kit(); at_port(q, x, z, up); q.box(*sorted((sd * 3.75, sd * 5.75)), -1.05, -0.6, 4.9, 6.5, 0, 0.22); o = q.obj("led_%d" % len(LAMPS)); LATE.pop(); o.data.materials.append(m); LAMPS.append((b.inputs["Emission Strength"], Blink(seed) if seed else None, s0))
used = {(0, 1), (2, 1), (3, 1), (5, 1), (6, 1), (1, 0), (2, 0), (4, 0), (5, 0)}
for i, x in enumerate(UP):
    for up in (1, 0):
        lit = (i - 6, up) in used
        for sd in (-1, 1): led(x, ZR if up else -ZR, up, sd, "#69c79a" if sd * (1 if up else -1) < 0 else "#a9c4c8", (100 + i * 4 + up * 2 + (sd > 0)) if lit and (sd * (1 if up else -1) < 0) else 0, 2.2 if lit and sd * (1 if up else -1) < 0 else (0.6 if lit else 0.0))

# ── camera ───────────────────────────────────────────────────────────────────
AZ, EL, DIST = math.radians(61), math.radians(8.5), 285.0         # AZ: between the line of sight and the front's normal
def dr(az): return Vector((math.sin(az), math.cos(az), 0)), Vector((math.cos(az), -math.sin(az), 0))
AIM = dr(AZ)[1] * 39.0 + Vector((0, 0, -11.0)); FOCUS = Vector((0, -22, 9.0))
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01; cam.clip_end = 60
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = 78; cam.dof.aperture_fstop = 9.0
def cam_at(f):
    ph = th(f); az = AZ + math.radians(1.1) * math.sin(ph + 0.4); el = EL + math.radians(0.4) * math.cos(ph); di = DIST - 6.0 * (0.5 - 0.5 * math.cos(ph)); d = dr(az)[0]
    loc = AIM - di * Vector((d.x * math.cos(el), d.y * math.cos(el), -math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y'); return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM

# ── the room behind: the next row of racks, seen past the post ──────────────────────────────────────────────────────────────
ROOM = [painted("far_frame", "#4a5154", 0.50), painted("far_unit", "#262c2f", 0.52), painted("far_unit_light", "#6d757a", 0.50), plain("far_dark", "#050607", 0.8, spec=0.1), COL["grey"], COL["char"], metal("far_steel", "#74787a", 0.5, scale=300.0), painted("floor", "#3a3f41", 0.55), plain("tape", "#6a6e70", 0.6)]
def rack(k, x, y, seed):
    """A 42-unit rack, 600 x 1100 x 2000, front to -y: frame, rails with units of different height, handles, vents, bays, cords at the side."""
    r = random.Random(seed); g = lambda a, b, c, d, e, f, m, ch=1.5: k.box(x + a, x + b, y + c, y + d, FL + e, FL + f, m, ch)
    g(0, 40, 0, 1100, 0, 2000, 0, 3); g(560, 600, 0, 1100, 0, 2000, 0, 3); g(0, 600, 0, 1100, 1950, 2000, 0, 3); g(0, 600, 0, 1100, 0, 70, 0, 3); g(40, 560, 60, 1080, 70, 1950, 3)
    g(52, 74, 22, 40, 70, 1950, 6, 1); g(526, 548, 22, 40, 70, 1950, 6, 1); z = 90
    while z < 1880:
        u = r.choice((1, 1, 2, 2, 2, 4)); h = 44.45 * u; q = r.random(); t = r.choice((1, 1, 2)); g(60, 540, 14, 60, z + 1.5, z + h - 1.5, t if q > 0.12 else 3)
        if q > 0.12:
            for sx in (78, 510): g(sx, sx + 12, -14, 14, z + 9, z + h - 9, 6, 3)
            if u == 1: 
                for b in range(3): g(110 + 130 * b, 220 + 130 * b, 9, 16, z + 12, z + 32, 3, 1)
            elif u == 2:
                for b in range(8): g(104 + 49 * b, 146 + 49 * b, 6, 16, z + 8, z + h - 8, 2 if t == 1 else 1, 2); g(110 + 49 * b, 140 + 49 * b, 4, 8, z + 40, z + h - 16, 3, 1)
            else:
                for b in range(6): g(110, 490, 8, 16, z + 16 + 25 * b, z + 30 + 25 * b, 3, 1)
        z += h
    for i in range(7): cx = x + 566 + 7.5 * (i % 4); k.tube([(cx + 6 * math.sin(zz / 300 + i), y - 6 - 7 * (i // 4), FL + zz) for zz in range(60, 1960, 240)], 4.0, 4 if i % 3 else 5, seg=8)
FL = -1050.0; q = Kit()
for i in range(7): rack(q, 420 + 606 * i, 560, 40 + i)
q.box(-3000, 9000, -3000, 9000, FL - 10, FL, 7, 1)
for i in range(16): q.box(-3000, 9000, -3000 + 600 * i, -2996 + 600 * i, FL, FL + 0.6, 3, 0); q.box(-1500 + 600 * i, -1496 + 600 * i, -3000, 9000, FL, FL + 0.6, 3, 0)
o = q.obj("next_row"); me, idx = LATE.pop(); [me.materials.append(m) for m in ROOM]; me.polygons.foreach_set("material_index", idx)
FARL = []
for i, (x, z) in enumerate([(2085, -330), (1765, -20), (2010, -560)]):
    m, N, L, b = new_mat("far_led_%d" % i); b.inputs["Emission Color"].default_value = lin("#69c79a"); b.inputs["Emission Strength"].default_value = 3.5; m.cycles.emission_sampling = 'NONE'; q = Kit(); q.box(x, x + 9, 540, 548, z, z + 9, 0, 1); o = q.obj("far_led"); LATE.pop(); o.data.materials.append(m)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.80, 0.58), 1.9, 60, (60, -230, 330), (15, -25, -5), sy=50, spread=60)                  # a warm work lamp above the rack, in front
area("fill", (0.60, 0.78, 1.0), 0.45, 380, (-420, -330, 60), (20, -20, 0), sy=300)                           # cool, from the side of the lens
area("room", (0.66, 0.80, 1.0), 13.0, 900, (1850, -60, 1300), (1950, 600, -450), sy=300, spread=75)
RIM = area("aisle_rim", (0.86, 0.92, 1.0), 3.8, 260, (900, -330, 420), (60, -30, -10), sy=160, spread=70)
POOL = area("aisle_pool", (1.0, 0.93, 0.84), 42.0, 600, (2100, 60, 1150), (2100, 540, -500), sy=300, spread=80)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.008, 0.0105, 0.0125, 1.0)

# ── the keys, for the whole loop in every run ────────────────────────────────
if A.loop_only:
    big = 0
    from bpy_extras.object_utils import world_to_camera_view as w2c
    loc, rot, _ = cam_at(150); co.location = loc; co.rotation_euler = rot; sc.render.resolution_x, sc.render.resolution_y = 960, 540; bpy.context.view_layer.update()
    for nm, P, _, mv in LINES:
        if mv:
            i = int(mv[0].argmax()); px = [w2c(sc, co, Vector(P[i] + mv[0][i] * (a * mv[1] + b * BOB)) * MM) for a, b in (mv[2].at(f) for f in range(1, NF + 1))]; px = [(p.x * 960, p.y * 540) for p in px]
            print("%s: mid-span travels %.1f px of 960, at most %.2f px a frame" % (nm, max(math.dist(p, q) for p in px[::4] for q in px[::4]), max(math.dist(p, q) for p, q in zip(px, px[1:] + px[:1]))))
    for KB, s in MOVERS:
        v = [s.at(f) for f in range(1, NF + 2)]; big = max(big, max(math.dist(a, b) for a, b in zip(v, v[1:]))); print("loop %d cycles: range %.1f mm, 301-1: %.1e" % (s.k, max(a for a, _ in v) - min(a for a, _ in v), math.dist(v[0], v[-1])))
    worst = {}
    for f in range(1, NF + 1, 6):
        Q = []
        for nm, P, rad, mv in LINES:
            if mv: a, b = mv[2].at(f); P = P + mv[0][:, None] * (a * mv[1] + b * BOB)
            Q.append((nm, P[::2], rad))
        for i in range(len(Q)):
            for j in range(i):
                D = np.linalg.norm(Q[i][1][:, None] - Q[j][1][None], axis=2); g = D.min() - Q[i][2] - Q[j][2]; ij = np.unravel_index(D.argmin(), D.shape)
                if g < worst.get((Q[i][0], Q[j][0]), (-0.3,))[0]: worst[(Q[i][0], Q[j][0])] = (g, f, [int(v) for v in Q[i][1][ij[0]]])
    for k_, v in sorted(worst.items(), key=lambda t: t[1][0]): print("too close:", k_, "%.1f mm at frame %d" % v[:2], v[2])
    print("largest step %.2f mm a frame" % big); raise SystemExit(0)
prev = None; E_RIM, E_POOL = RIM.data.energy, POOL.data.energy
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; cam.dof.keyframe_insert("focus_distance", frame=f); co.keyframe_insert("rotation_euler", frame=f); co.keyframe_insert("location", frame=f)
    a = aisle(f); RIM.data.energy = E_RIM * a; POOL.data.energy = E_POOL * a; RIM.data.keyframe_insert("energy", frame=f); POOL.data.keyframe_insert("energy", frame=f)
    for KB, s in MOVERS:
        for kb, v in zip(KB, s.at(f)): kb.value = v; kb.keyframe_insert("value", frame=f)
    for sock, bl, s0 in LAMPS:
        if bl: sock.default_value = s0 * bl.at(f); sock.keyframe_insert("default_value", frame=f)
        elif f == -4: sock.default_value = s0

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.15; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 4; cy.transparent_max_bounces = 6
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
if A.border: b = [float(v) for v in A.border.split(",")]; sc.render.use_border = True; sc.render.use_crop_to_border = True; sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = b
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
