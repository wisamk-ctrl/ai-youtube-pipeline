"""graphics-card-board, Blender Cycles: a graphics card seated in its slot on a motherboard, seen low along the board.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Two things move, both pure functions of the frame number:
  - the camera, a small closed ellipse keyed on every frame as a function of ph = 2*pi*(f-1)/300;
  - the card's fan, FAN_TURNS whole turns per loop at a constant speed (far under half a blade pitch per frame).
Gold appears once: the contacts of the card's edge connector.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check camera and fan at frames 1 and 301 and stop.

Authored in millimetres, built in metres. The board lies in z = 0; the slot runs along x with its latch at x = 0 and the
card's bracket end at negative x; the fan side of the card faces negative y (the lens), the processor side positive y.
All shapes are built here from code; tex/ (copper, pads, marks of the two circuit boards) is drawn on every run.
There are no logos, labels, digits or letters.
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
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, MM = 30, 300, 0.001
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)
FAN_TURNS, BLADES = 1, 11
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
    f = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 2600.0, 1.0), 0.60, 0.74, 0.0, 1.0), rng(N, L, noise(N, L, P, 90.0, 2.0), 0.40, 0.66, 0.15, 1.0))
    return mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', f, up), amount)
def coat(name, col, rough, grain=0.000012, gscale=5000.0, dust=0.35, metal=0.0, spec=0.5, var=0.09, own=False):
    """Moulded plastic, epoxy, paint: fine grain, patchy sheen, a film of dust. own: the pattern turns with the object."""
    m, N, L, b = new_mat(name); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"] if own else G.outputs["Position"]; b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec
    big = noise(N, L, P, 160.0, 3.0, 0.6); L.new(rng(N, L, big, 0.32, 0.70, rough - var * 0.7, rough + var), b.inputs["Roughness"])
    L.new(mix(N, L, dust_on(N, L, P, G, dust), lin(col), lin("#8d8982")), b.inputs["Base Color"])
    if grain: bump(N, L, b, noise(N, L, P, gscale, 1.0), grain, 0.5)
    return m
def metal(name, col, rough, stretch=(1, 1, 1), scale=2500.0, var=0.08, bmp=0.000004, tarnish=None, tk=0.6, dust=0.10):
    """Metal: a directional grain in sheen and height, rubbed and tarnished patches."""
    m, N, L, b = new_mat(name); G = geo(N); P = G.outputs["Position"]; b.inputs["Metallic"].default_value = 1.0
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
def pcb_mat(name, path, base, over, silk, rough):
    """Solder mask over copper. Texture: R copper under the mask, G bare tinned pads, B silkscreen."""
    m, N, L, b = new_mat(name); uv = N.new("ShaderNodeUVMap"); t = N.new("ShaderNodeTexImage"); im = bpy.data.images.load(path); im.colorspace_settings.name = 'Non-Color'
    t.image = im; t.interpolation = 'Cubic'; t.extension = 'EXTEND'; L.new(uv.outputs[0], t.inputs[0]); s = N.new("ShaderNodeSeparateColor"); L.new(t.outputs[0], s.inputs[0])
    G = geo(N); P = G.outputs["Position"]; big = noise(N, L, P, 130.0, 3.0, 0.6)
    c = mix(N, L, s.outputs[0], lin(base), lin(over)); c = mix(N, L, mth(N, L, 'MULTIPLY', s.outputs[2], 0.75), c, lin(silk)); c = mix(N, L, s.outputs[1], c, lin("#b9b7b0"))
    L.new(mix(N, L, dust_on(N, L, P, G, 0.5), c, lin("#8d8982")), b.inputs["Base Color"]); L.new(s.outputs[1], b.inputs["Metallic"])
    L.new(mth(N, L, 'ADD', rng(N, L, big, 0.32, 0.70, rough - 0.06, rough + 0.09), mth(N, L, 'MULTIPLY', s.outputs[2], 0.25)), b.inputs["Roughness"])
    n1 = bump(N, L, b, s.outputs[0], 0.00006, 0.8); bump(N, L, b, noise(N, L, P, 1500.0, 2.0), 0.000006, 0.5, prev=n1); return m
def gold_mat():
    """Hard gold over nickel: satin, with the fine upright scores that the slot's springs leave when a card goes in."""
    m, N, L, b = new_mat("contact_gold"); G = geo(N); P = G.outputs["Position"]; b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, 0.03); L.new(P, mp.inputs[0])
    g = noise(N, L, mp.outputs[0], 7000.0, 2.0, 0.6); big = noise(N, L, P, 420.0, 3.0, 0.6)
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.35, 0.7, 0.27, 0.40), rng(N, L, big, 0.45, 0.7, 0.0, 0.12)), b.inputs["Roughness"])
    L.new(mix(N, L, rng(N, L, big, 0.46, 0.74, 0.0, 0.7), lin("#f6bf55"), lin("#a86a1c")), b.inputs["Base Color"]); bump(N, L, b, g, 0.000004, 0.7); return m
def fr4_mat():
    """The sawn edge of a circuit board: glass and resin in layers, thin copper lines between them, a routed grain."""
    m, N, L, b = new_mat("fr4"); G = geo(N); P = G.outputs["Position"]; s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0])
    w = mth(N, L, 'SINE', mth(N, L, 'MULTIPLY', s.outputs[1], 2 * math.pi / 0.00026)); g = noise(N, L, P, 3000.0, 3.0, 0.7)
    c = mix(N, L, rng(N, L, w, 0.55, 0.95, 0.0, 0.55), lin("#6d6a48"), lin("#3a2f1e")); L.new(mix(N, L, rng(N, L, g, 0.4, 0.7, 0.0, 0.6), c, lin("#8f8b68")), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.62; bump(N, L, b, g, 0.00003, 0.7); return m

# ── the copper of the two boards, drawn ──────────────────────────────────────
class Art:
    """Board art in millimetres over a rectangle; three greyscale layers saved as one RGB image."""
    def __init__(s, x0, x1, y0, y1, ppm):
        s.x0, s.x1, s.y0, s.y1, s.k = x0, x1, y0, y1, ppm; s.sz = (int((x1 - x0) * ppm), int((y1 - y0) * ppm)); s.im = [Image.new("L", s.sz, 0) for _ in range(3)]; s.d = [ImageDraw.Draw(i) for i in s.im]
    def p(s, x, y): return ((x - s.x0) * s.k, (s.y1 - y) * s.k)
    def line(s, pts, w, ch=0, v=255):
        q = [s.p(*p) for p in pts]; s.d[ch].line(q, fill=v, width=max(1, round(w * s.k)), joint="curve")
    def rect(s, cx, cy, sx, sy, ch, v=255, r=0.0):
        a, b = s.p(cx - sx / 2, cy + sy / 2), s.p(cx + sx / 2, cy - sy / 2); s.d[ch].rounded_rectangle((*a, *b), radius=r * s.k, fill=v)
    def ring(s, cx, cy, sx, sy, w, ch=2, v=255): a, b = s.p(cx - sx / 2, cy + sy / 2), s.p(cx + sx / 2, cy - sy / 2); s.d[ch].rectangle((*a, *b), outline=v, width=max(1, round(w * s.k)))
    def dot(s, x, y, r, ch=0, v=255): a, b = s.p(x - r, y + r), s.p(x + r, y - r); s.d[ch].ellipse((*a, *b), fill=v)
    def via(s, x, y, r=0.32): s.dot(x, y, r + 0.17, 0, 0); s.dot(x, y, r, 0, 255); s.dot(x, y, r * 0.42, 0, 70)
    def bundle(s, start, moves, n, pitch, w):
        """n parallel traces: start point, then (heading in degrees, length) legs. Corners are mitred so the gaps stay even."""
        P = [Vector((*start, 0))]; D = []
        for a, l in moves: d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)); D.append(d); P.append(P[-1] + d * l)
        for i in range(n):
            o = (i - (n - 1) / 2) * pitch; q = []
            for j, p in enumerate(P):
                a, b = D[max(j - 1, 0)], D[min(j, len(D) - 1)]; na, nb = Vector((-a.y, a.x, 0)), Vector((-b.y, b.x, 0)); m = (na + nb).normalized(); q.append(p + m * (o / max(0.4, m.dot(na))))
            s.line([(v.x, v.y) for v in q], w + 0.34, 0, 0); s.line([(v.x, v.y) for v in q], w, 0, 255)
            for v in (q[0], q[-1]): s.via(v.x, v.y, 0.24)
    def save(s, name, blur=0.6):
        s.im[0] = s.im[0].filter(ImageFilter.GaussianBlur(blur)); path = os.path.join(TEX, name); Image.merge("RGB", s.im).save(path); return path
MBX, MBY, PPM = (-120.0, 104.0), (-150.0, 150.0), 18
mb = Art(*MBX, *MBY, PPM); CX, CZ = (-150.0, 17.0), (2.0, 112.0); cd = Art(*CX, *CZ, 26)

LATE = []                                                         # meshes waiting for their materials (the board art is drawn while parts are placed)
# ── a small mesh kit, in millimetres ─────────────────────────────────────────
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

NAMES = "MBOARD CARD FR4 GOLD PLAST STEEL LATCH TIN MLCC EPOXY RESIST ALUCAN FERRITE COPPER FIN SHROUD BLADE BACK MARK DARK RUBBER SCORE CANMARK SPREAD HOLE".split()
for i, n in enumerate(NAMES): globals()[n] = i
R = random.Random(11)

# ── parts lying on a board at z = 0 ──────────────────────────────────────────
def chip2(k, L_, W_, H_, body, art=None, xy=None, rot=0, r=R):
    """A two-terminal chip part with tinned ends and an uneven solder fillet at each."""
    e = L_ * 0.22; k.cbox(L_ - 0.12, W_ * 0.97, H_ * 0.97, body, c=0.05, z=0.03)
    for sd in (-1, 1):
        k.box(*(sorted((sd * L_ / 2, sd * (L_ / 2 - e)))), -W_ / 2, W_ / 2, 0.02, H_, TIN, c=0.07)
        h = H_ * r.uniform(0.45, 0.8); d = L_ * r.uniform(0.18, 0.26); w = W_ * 0.5; x = sd * (L_ / 2 - 0.02); y0 = []; n = 5
        for i in range(n): t = i / (n - 1); y0.append((x + sd * d * t, h * (1 - t) ** 2.0 + 0.03))
        vs = [(px, sy * (w * (1 + 0.12 * i / (n - 1))), pz) for sy in (-1, 1) for i, (px, pz) in enumerate(y0)] + [(x, -w, 0), (x, w, 0)]
        k.add(vs, [(i, i + 1, i + 1 + n, i + n) for i in range(n - 1)] + [tuple(range(n)) + (2 * n,), tuple(range(n, 2 * n)) + (2 * n + 1,)], TIN, smooth=True)
def marks(k, sx, sy, z, rows, r=R, mat=None):
    """Laser marks as broken bars: never letters."""
    mat = MARK if mat is None else mat; n = len(rows)
    for i, frac in enumerate(rows):
        y = sy * (0.5 - (i + 0.5) / n); x = -sx / 2; end = -sx / 2 + sx * frac; h = sy / n * 0.42
        while x < end:
            w = r.uniform(0.25, 0.7) * h * 1.6; w = min(w, end - x)
            if w > 0.08: k.add([(x, y - h / 2, z), (x + w, y - h / 2, z), (x + w, y + h / 2, z), (x, y + h / 2, z)], [(0, 1, 2, 3)], mat)
            x += w + h * 0.35
def choke(k, s_=10.0, h=5.4, r=R):
    """A moulded power choke: pressed iron powder, softened corners, two tinned straps."""
    k.cbox(s_, s_, h - 0.4, FERRITE, c=0.7, z=0.4); k.cbox(s_ - 1.6, s_ - 1.6, 0.12, FERRITE, c=0.05, z=h - 0.05)
    for sd in (-1, 1): k.box(*sorted((sd * (s_ / 2 - 0.3), sd * (s_ / 2 + 0.28))), -s_ * 0.24, s_ * 0.24, 0.05, h * 0.5, TIN, c=0.10); k.box(*sorted((sd * (s_ / 2), sd * (s_ / 2 + 1.1))), -s_ * 0.27, s_ * 0.27, 0.0, 0.32, TIN, c=0.14)
    marks(k, s_ * 0.5, s_ * 0.3, h + 0.085, [0.8, 1.0])
def can(k, d=6.3, h=8.0, r=R):
    """A polymer capacitor: drawn aluminium can, crimp groove, moulded base, dark printed segment."""
    q = d / 2; k.cbox(d + 0.4, d + 0.4, 0.9, PLAST, c=0.35)
    k.lathe([(0.8, q * 0.9), (1.2, q), (1.9, q), (2.2, q * 0.93), (2.6, q * 0.93), (2.9, q), (h - 0.5, q), (h - 0.16, q * 0.96), (h, q * 0.88), (h - 0.02, q * 0.84), (h - 0.07, q * 0.82)], ALUCAN, seg=44)
    a0, a1 = math.radians(205), math.radians(335); n = 18; p = [(q * 0.80 * math.cos(a0 + (a1 - a0) * i / n), q * 0.80 * math.sin(a0 + (a1 - a0) * i / n), h - 0.05) for i in range(n + 1)]; k.add(p, [tuple(range(n + 1))], CANMARK)
    k.T = k.T @ Matrix.Translation((0, q * 0.14, 0)); marks(k, q * 0.95, q * 0.5, h - 0.045, [0.7, 1.0], mat=CANMARK)
def ic(k, sx, sy, h=1.0, pins=0, pitch=0.65, sides=2):
    k.cbox(sx, sy, h, EPOXY, c=0.12, z=0.08); marks(k, sx * 0.62, sy * 0.42, h + 0.09, [1.0, 0.7, 0.85])
    k.add([(-sx / 2 + 0.5 + 0.22 * math.cos(a), -sy / 2 + 0.5 + 0.22 * math.sin(a), h + 0.09) for a in [2 * math.pi * i / 14 for i in range(14)]], [tuple(range(14))], MARK)
    for ax in range(sides // 2):
        S0, S1 = (sx, sy) if ax == 0 else (sy, sx); n = pins or int((S0 - 0.8) / pitch)
        for i in range(n):
            u = (i - (n - 1) / 2) * pitch
            for sd in (-1, 1):
                prof = [(S1 / 2 - 0.1, h * 0.62), (S1 / 2 + 0.28, h * 0.62), (S1 / 2 + 0.42, h * 0.5), (S1 / 2 + 0.52, 0.16), (S1 / 2 + 1.05, 0.13)]; w = pitch * 0.24
                vs = [((u + sw * w, sd * a, b + t) if ax == 0 else (sd * a, u + sw * w, b + t)) for t in (0, 0.13) for sw in (-1, 1) for a, b in prof]; m = len(prof); fs = []
                for j in range(m - 1): fs += [(j, j + 1, j + 1 + m, j + m), (j + 2 * m, j + 1 + 2 * m, j + 1 + 3 * m, j + 3 * m), (j, j + 1, j + 1 + 2 * m, j + 2 * m), (j + m, j + 1 + m, j + 1 + 3 * m, j + 3 * m)]
                k.add(vs, fs + [(m - 1, 2 * m - 1, 4 * m - 1, 3 * m - 1)], TIN)
def blob(k, r, h, r2=R):
    q = r2.uniform(0.9, 1.12); k.lathe([(0.0, r * 1.05 * q), (h * 0.25, r * 0.92 * q), (h * 0.6, r * 0.66 * q), (h * 0.88, r * 0.36 * q), (h, r * 0.12)], TIN, seg=18)
def slot(k, x0, x1, armour, r=R):
    """A card-edge socket: moulded body, a spring bay per contact, and (on the main one) a folded steel shield with solder feet."""
    T, w = 11.2, 3.75
    for sd in (-1, 1):
        a, b = sorted((sd * 1.75, sd * w)); k.box(x0 - 2.0, x1 + 1.0, a, b, 0.4, T, PLAST, c=0.28)
        n = int((x1 - x0) / 1.0)
        for i in range(n + 1): x = x0 + 0.5 + i - 0.5; a, b = sorted((sd * 0.92, sd * 1.9)); k.box(x - 0.17, x + 0.17, a, b, 2.0, T - 0.35, PLAST, c=0.06)
        for i in range(n): x = x0 + 0.5 + i; k.tube([(x, sd * 1.72, 2.5), (x, sd * 1.60, 6.0), (x, sd * 1.05, 8.8), (x, sd * 1.35, 10.2)], 0.17, TIN, seg=8)
        for i in range(int((x1 - x0) / 2.0)): x = x0 + 1.0 + 2.0 * i; a, b = sorted((sd * (w - 0.1), sd * (w + 0.22))); k.box(x - 0.45, x + 0.45, a, b, 0.5, 4.2 if armour else 9.6, PLAST, c=0.1)
        if armour:
            t = 0.30; y0, y1 = sd * (w + 0.03), sd * (w + 0.03 + t); X = x0 - 1.6; L_ = x1 + 0.6 - X; nb = 9; pw = L_ / nb
            legs = [(X + (i + 0.5) * pw - 1.1, X + (i + 0.5) * pw + 1.1) for i in range(nb)]; wins = [(X + i * pw - 1.7, X + i * pw + 1.7) for i in range(1, nb)]
            xs = sorted({X, X + L_} | {q for p in legs + wins for q in p}); zs = [0.05, T - 6.6, T - 5.1, T - 3.6, T + 0.30]
            def full(i, j):
                if not (0 <= i < len(xs) - 1 and 0 <= j < 4): return False
                c = (xs[i] + xs[i + 1]) / 2; return any(p < c < q for p, q in legs) if j == 0 else not any(p < c < q for p, q in wins) if j == 2 else True
            V = lambda i, j, y: (xs[i], y, zs[j])
            for i in range(len(xs) - 1):                       # the side: one folded sheet, short punched slots in a line, a foot between each two
                for j in range(4):
                    if not full(i, j): continue
                    for y in (y0, y1): SH.add([V(i, j, y), V(i + 1, j, y), V(i + 1, j + 1, y), V(i, j + 1, y)], [(0, 1, 2, 3)], STEEL)
                    for di, dj, p, q in ((-1, 0, (0, 0), (0, 1)), (1, 0, (1, 0), (1, 1)), (0, -1, (0, 0), (1, 0)), (0, 1, (0, 1), (1, 1))):
                        if not full(i + di, j + dj): SH.add([V(i + p[0], j + p[1], y0), V(i + q[0], j + q[1], y0), V(i + q[0], j + q[1], y1), V(i + p[0], j + p[1], y1)], [(0, 1, 2, 3)], STEEL)
            a, b = sorted((sd * 2.05, sd * (w + 0.05))); SH.box(X, X + L_, a, b, T + 0.02, T + 0.30, STEEL, c=0.06)                  # the rim folded in over the top
            for i in range(nb):
                px = X + (i + 0.5) * pw; f0, f1 = sorted((y0, sd * (w + 1.5))); k.box(px - 1.1, px + 1.1, f0, f1, 0.05, 0.38, STEEL, c=0.08)
                S = k.T; k.T = S @ Matrix.Translation((px + r.uniform(-0.1, 0.1), sd * (w + 1.35), 0.0)) @ Matrix.Diagonal((1.55, 0.95, 1, 1)); blob(k, 1.0, 0.62); k.T = S
                mb.rect(k.ox + px, k.oy + sd * (w + 1.4), 3.4, 2.3, 1, r=0.3)
    k.box(x0 - 3.0, x0 - 1.0, -w, w, 0.4, T, PLAST, c=0.3); k.box(x0, x1, -1.8, 1.8, 0.3, 2.2, PLAST, c=0.1)
def latch_end(k):
    """The slot's latch: two cheeks, a pin, and the lever whose nose holds the hook of the card."""
    for sd in (-1, 1): a, b = sorted((sd * 2.75, sd * 3.75)); k.prism([(0.2, 0.4), (8.0, 0.4), (8.0, 7.6), (7.0, 9.6), (5.2, 10.4), (0.2, 11.2)], a, b, 'y', PLAST, c=0.22)
    k.box(0.2, 8.0, -3.2, 3.2, 0.4, 1.8, PLAST, c=0.2); S = k.T; k.T = S @ Matrix.Translation((5.9, -4.0, 4.6)) @ Matrix.Rotation(-math.pi / 2, 4, 'X'); k.lathe([(0, 0.55), (0.12, 0.8), (8.0, 0.8), (8.1, 0.55)], STEEL, seg=20); k.T = S
    for sd in (-1, 1):
        a, b = sorted((sd * 0.95, sd * 2.6)); k.prism([(2.2, 2.4), (7.2, 2.4), (7.8, 7.5), (8.8, 10.0), (8.4, 12.6), (6.4, 13.9), (3.4, 13.6), (2.0, 12.0), (2.6, 9.0)], a, b, 'y', LATCH, c=0.30)
    k.prism([(5.5, 2.4), (7.2, 2.4), (7.8, 7.5), (8.8, 10.0), (8.4, 12.6), (6.4, 13.9), (5.5, 13.8)], -1.2, 1.2, 'y', LATCH, c=0.05)
    k.prism([(6.4, 11.2), (8.6, 9.7), (12.0, 11.0), (15.6, 13.2), (16.6, 14.6), (16.2, 15.5), (15.2, 15.6), (12.0, 13.9), (8.8, 13.0), (6.6, 13.6)], -4.3, 4.3, 'y', LATCH, c=0.42)
    for i in range(4): x = 11.0 + 1.25 * i; z = 13.55 + 0.47 * i; k.box(x - 0.26, x + 0.26, -3.5, 3.5, z - 0.5, z + 0.32, LATCH, c=0.2)

# ── the motherboard ──────────────────────────────────────────────────────────
TOP = {}                                                          # occupied cells of the board, 1 mm grid
def claim(x, y, sx, sy, gap=0.5):
    cells = [(i, j) for i in range(math.floor(x - sx / 2 - gap), math.ceil(x + sx / 2 + gap)) for j in range(math.floor(y - sy / 2 - gap), math.ceil(y + sy / 2 + gap))]
    if any(c in TOP for c in cells): return False
    for c in cells: TOP[c] = 1
    return True
rb = random.Random(5)
mb.im[0].paste(150, (0, 0) + mb.sz)                               # a poured plane; the traces are cut into it
for i in range(620):                                              # stitching vias
    x, y = rb.uniform(*MBX), rb.uniform(*MBY); mb.via(x, y, 0.22)
for a in range(16):                                               # pairs that leave the slot for the processor
    x = -86 + 5.3 * a; mb.bundle((x, 4.2), [(90, 6 + a * 0.35), (45 if a % 5 else 90, 9), (90, 60)], 4, 0.62, 0.24)
for a in range(9):
    x = -80 + 9 * a; mb.bundle((x, -5.0), [(270, 8 + 2.2 * a), (315, 14 + a), (0, 30 + 3 * a), (315, 40)], 5, 0.58, 0.24)
for a in range(5): mb.bundle((20 + 3 * a, -46 - 6 * a), [(90, 24), (45, 10), (90, 50)], 6, 0.55, 0.22)
for a in range(4): mb.bundle((14, 6 + 7 * a), [(0, 10), (45, 9), (0, 40)], 8, 0.55, 0.22)
kb = Kit(); kb.ox = kb.oy = 0
kb.box(*MBX, *MBY, -1.6, 0.0, FR4, c=0.0001); kb.add([(MBX[0], MBY[0], 0.004), (MBX[1], MBY[0], 0.004), (MBX[1], MBY[1], 0.004), (MBX[0], MBY[1], 0.004)], [(0, 1, 2, 3)], MBOARD)
def place(kind, x, y, rz=0.0, r=rb, **kw):
    """Seat a part, draw its pads and outline, and let it sit very slightly off true."""
    size = {"choke": (12.4, 10.4), "can": (8.2, 8.2), "bigcan": (9.6, 9.6), "0805": (3.0, 1.6), "0603": (2.4, 1.1), "0402": (1.6, 0.8), "r0603": (2.4, 1.1), "r0402": (1.6, 0.8), "ic": (kw.get("sx", 5) + 2, kw.get("sy", 4) + 2.2), "fet": (6.6, 6.0)}[kind]
    q = abs(math.cos(rz)) > 0.7; sx, sy = size if q else size[::-1]
    if not claim(x, y, sx, sy, 0.15): return False
    j = r.uniform(-0.035, 0.035); kb.at(x + r.uniform(-0.06, 0.06), y + r.uniform(-0.06, 0.06), 0, rz + j, (r.uniform(-0.012, 0.012), r.uniform(-0.012, 0.012)))
    def pad(dx, dy, a, b): (mb.rect(x + dx, y + dy, a, b, 1, r=0.12) if q else mb.rect(x + dy, y + dx, b, a, 1, r=0.12))
    if kind == "choke": choke(kb); pad(-5.4, 0, 2.6, 6.4); pad(5.4, 0, 2.6, 6.4); mb.ring(x, y, sx + 0.6, sy + 0.6, 0.16)
    elif kind in ("can", "bigcan"): can(kb, *((6.3, 7.7) if kind == "can" else (8.0, 10.5))); mb.ring(x, y, sx + 0.1, sy + 0.1, 0.16); pad(-sx / 2, 0, 1.4, 1.0); pad(sx / 2, 0, 1.4, 1.0)
    elif kind == "ic": ic(kb, kw.get("sx", 5), kw.get("sy", 4), kw.get("h", 1.2), pitch=kw.get("pitch", 0.65), sides=kw.get("sides", 2)); mb.ring(x, y, sx + 0.4, sy + 0.4, 0.14)
    elif kind == "fet": kb.cbox(6.0, 5.0, 0.9, EPOXY, c=0.1, z=0.05); marks(kb, 3.6, 2.0, 0.96, [1, 0.6]); pad(0, 0, 6.8, 4.2)
    else:
        d = {"0805": (2.0, 1.25, 1.25, MLCC), "0603": (1.6, 0.8, 0.8, MLCC), "0402": (1.0, 0.5, 0.5, MLCC), "r0603": (1.6, 0.8, 0.45, RESIST), "r0402": (1.0, 0.5, 0.35, RESIST)}[kind]
        chip2(kb, *d); pad(-d[0] * 0.55, 0, d[0] * 0.55, d[1] * 1.15); pad(d[0] * 0.55, 0, d[0] * 0.55, d[1] * 1.15)
    kb.at(); return True
SL0 = -89.0
SH = Kit(); slot(kb, SL0, 0.0, True); latch_end(kb)
for x in range(int(SL0) - 6, 18):
    for y in range(-7, 7): TOP[x, y] = 1
kb.at(-45, -60.96); kb.ox, kb.oy = -45, -60.96                    # a short second socket nearer the lens, two card widths down
slot(kb, 0.0, 22.0, False); kb.at(); kb.ox = kb.oy = 0
for x in range(-52, -18):
    for y in range(-67, -55): TOP[x, y] = 1
H90 = math.pi / 2
# the processor side: power stages, behind and to the right of the latch
for i in range(4): place("choke", 27.0 + 0.4 * i, 24 + 13.5 * i, 0)
for i in range(4): place("can", 13.5, 19.5 + 10.2 * i)
for i in range(3): place("bigcan", 41, 18.0 + 11.6 * i)
for i in range(5): place("fet", 15 + 0.0 * i, 62 + 7.5 * i, H90)
# the near side
for x, y in ((20.5, -20.5), (29.5, -19.5)): place("can", x, y)
place("ic", 33, -36, 0.0, sx=9, sy=9, h=1.3, pitch=0.5, sides=4); place("ic", 8.5, -30.5, H90, sx=5, sy=4)
place("choke", 47.0, -22, H90); place("ic", -14, -26, 0, sx=6.4, sy=4.4); place("ic", -46, -34, 0, sx=9.5, sy=4.4); place("can", 24, 7.0)
for i in range(6): place("0805", 4.0 + 2.4 * i, -11.5, H90)
for i in range(9): place("0603", -36 + 3.1 * i, -13.0, H90)
for i in range(5): place("r0603", 41 + 1.9 * i, -44, H90)
for i in range(620):
    x, y = rb.uniform(-88, 98), rb.uniform(-100, 100); kd = rb.choice(["0402", "0402", "0603", "r0402", "r0402", "r0603", "0805"]); a = rb.choice([0, H90]); n = rb.choice([1, 1, 2, 3, 4])
    if x > 8 and y > 14 and i % 3: continue                       # fewer small bright ends in the far blur
    for j in range(n): dx, dy = (0, 1.55 * j) if a == 0 else (1.55 * j, 0); place(kd, x + dx, y + dy, a)
for i in range(15): kb.box(-34 + 5.0 * i, -31.4 + 5.0 * i, 96, 122, 4, 27, SPREAD, c=0.5, edge=STEEL)              # the power stages' heat sink
kb.box(-36, 40, 95, 123, 1, 8, SPREAD, c=0.6)
for i in range(4):                                                # memory: four long sockets, two of them filled
    x = 50 + 9.4 * i; kb.box(x - 3.2, x + 3.2, 12, 146, 0, 7.6, PLAST, c=0.4); kb.box(x - 3.6, x + 3.6, 6.0, 13, 0, 13.0, LATCH, c=0.8)
    if i in (1, 3): kb.box(x - 0.65, x + 0.65, 14, 145, 5, 36, CARD, c=0.05); kb.box(x - 3.0, x + 3.0, 15, 144, 10, 38, SPREAD, c=0.7, edge=STEEL)
kb.obj("motherboard_and_parts", mb, (0, 1)); so = SH.obj("slot_shield")
bm = bmesh.new(); bm.from_mesh(so.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(so.data); bm.free()
bv = so.modifiers.new("rounded_edges", 'BEVEL'); bv.width = 0.09 * MM; bv.segments = 2; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(40)

# ── the graphics card ────────────────────────────────────────────────────────
# A cheat: the pads run up to 3.8 mm above the socket. On a real, fully seated card they are almost hidden.
PT, ZB, ZTOP, XE = 1.57, 3.2, 111.0, 15.5                         # board thickness, tongue's lower edge, card's top edge, card's near end
kc = Kit(); YF, YK = -PT / 2, PT / 2
out = [(-88.4, ZB), (-1.2, ZB), (-0.6, ZB + 0.6), (-0.6, 14.4), (-0.2, 15.0), (1.4, 15.0), (1.8, 14.6), (1.8, 6.0), (2.3, 5.2), (4.4, 5.2), (5.2, 6.2), (5.2, 8.6), (4.0, 9.4), (4.0, 12.6), (4.6, 15.4), (XE - 1.5, 15.4), (XE, 16.9), (XE, ZTOP), (-149, ZTOP), (-149, 14.6), (-89, 14.6), (-89, ZB + 0.6)]
n = len(out); kc.add([(x, y, z) for y in (YF, YK) for x, z in out], [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], FR4)
kc.add([(x, YF - 0.002, z) for x, z in out], [tuple(range(n))], CARD); kc.add([(x, YK + 0.002, z) for x, z in out], [tuple(range(n))], CARD)
rc = random.Random(23); cd.im[0].paste(140, (0, 0) + cd.sz)
cd.rect(-44.5, 9.0, 91, 13.2, 0, 0)                               # no copper pour between the contacts
FT = 15.0
for i in range(88):
    x = -88.0 + i; short = i in (3, 86)
    if 75 <= 87 - i <= 76: continue
    for y0, y1 in ((YF - 0.05, YF + 0.01), (YK - 0.01, YK + 0.05)): zc = 12.0; kc.T = Matrix.Translation((x, 0, zc)) @ Matrix.Rotation(rc.uniform(-0.012, 0.012), 4, 'Z') @ Matrix.Rotation(rc.uniform(-0.003, 0.003), 4, 'X'); kc.box(-0.33, 0.33, y0, y1, ZB + (2.4 if short else 0.9) - zc, FT + rc.uniform(-0.03, 0.03) - zc, GOLD, c=0.03); kc.at()
    pw = i % 4 == 1; top = 16.6 + (0.7 if i % 2 else 0)
    cd.line([(x, FT - 0.2), (x, top)], 0.42 if pw else 0.24, 0, 255); cd.via(x, top, 0.25)
CAPS = [x for i in range(22) for x in (-84.4 + 4.0 * i, -83.4 + 4.0 * i)]
for x in CAPS:                                                    # the coupling capacitors over the contacts, in pairs
    if x > -1.5: continue
    cd.line([(x, 17.0), (x, 34)], 0.22, 0, 255)
    for dz in (-0.55, 0.55): cd.rect(x, 19.6 + dz, 0.62, 0.62, 1, r=0.1)
    kc.at(x + rc.uniform(-0.04, 0.04), YF, 19.6 + rc.uniform(-0.05, 0.05)).wall(); kc.T = kc.T @ Matrix.Rotation(H90 + rc.uniform(-0.05, 0.05), 4, 'Z'); chip2(kc, 1.0, 0.52, 0.5, MLCC); kc.at()
for i in range(260): cd.via(rc.uniform(-148, XE - 1), rc.uniform(17, 110), 0.2)
def on_card(fn, x, z, rot=0.0, *a, **kw): kc.at(x, YF, z).wall(); kc.T = kc.T @ Matrix.Rotation(rot + rc.uniform(-0.03, 0.03), 4, 'Z'); fn(kc, *a, **kw); kc.at()
def cpad(x, z, L_, W_, rot):
    for sd in (-1, 1): cd.rect(x + (0 if rot else sd * L_ * 0.55), z + (sd * L_ * 0.55 if rot else 0), W_ * 1.15 if rot else L_ * 0.55, L_ * 0.55 if rot else W_ * 1.15, 1, r=0.12)
for i in range(5):                                                # the bare strip of card beyond the cooler: small parts, a hole, a socket for the fan lead
    for x in (11.2, 13.2):
        z = 21.0 + 2.1 * i; cpad(x, z, 1.6, 0.8, False)
        if (i, x) != (3, 13.2): on_card(chip2, x, z, 0.0, 1.6, 0.8, 0.8 if x < 12 else 0.45, MLCC if x < 12 else RESIST)
for i in range(4): cpad(6.6, 18.0 + 0.0 * i, 2.0, 1.25, True)
for x in (6.6, 8.6): cpad(x, 18.6, 2.0, 1.25, True); on_card(chip2, x, 18.6, H90, 2.0, 1.25, 1.25, MLCC)
on_card(ic, 11.4, 37.5, H90, 5.0, 4.0, 1.1); cd.ring(11.4, 37.5, 7.2, 6.4, 0.14)
for z in (50, 62): on_card(choke, 8.5, z, H90, 7.0, 4.0)
cd.dot(12.0, 47, 2.6, 1); kc.at(12.0, YF, 47).wall(); kc.lathe([(0, 2.3), (0.5, 2.3), (1.1, 1.9), (1.3, 1.2)], STEEL, seg=28); kc.lathe([(1.29, 1.0), (1.32, 1.0)], HOLE, seg=6, smooth=False); kc.at()
for x0, z0, x1, z1 in ((XE - 1.0, 17, XE - 1.0, 110), (1.0, 16, 9.5, 16)): cd.line([(x0, z0), (x1, z1)], 0.14, 2, 160)
kc.box(-148, 8.0, YK + 2.6, YK + 3.8, 17.5, ZTOP + 1, BACK, c=0.25, edge=STEEL)         # backplate
for x in (-2.0,): kc.box(x - 3, x + 3, YK, YK + 2.6, 22, 28, STEEL, c=0.3)
card = kc.obj("card", cd, (0, 2))

# cooler: a stack of folded fins, soldered to copper heat pipes that loop back at the near end
kf = Kit(); rf = random.Random(3); Z0, Z1, Y0, Y1, FE, FP = 24.6, 108.0, -36.5, -3.6, 0.6, 1.75
def fin_outline():
    o = [(Y1, Z0 + 5.0), (Y1 - 5.0, Z0), (Y0 + 1.4, Z0), (Y0, Z0 + 1.4)]
    z = Z0 + 5.0
    while z < Z1 - 8: o += [(Y0, z), (Y0 + 1.3, z + 1.0), (Y0 + 1.3, z + 3.4), (Y0, z + 4.4)]; z += 10.6                          # bites in the leading edge
    return o + [(Y0, Z1), (Y1, Z1)]
FO = fin_outline(); NFIN = 76
for i in range(NFIN):
    x = FE - i * FP; kf.T = Matrix.Translation((x + rf.uniform(-0.05, 0.05), rf.uniform(-0.06, 0.06), rf.uniform(-0.05, 0.05))) @ Matrix.Rotation(rf.uniform(-0.0012, 0.0012), 4, 'Z')
    kf.prism(FO, -0.17, 0.17, 'x', FIN, c=0.05)
    for za in (Z0 + 2.4, Z0 + 13.0, Z0 + 23.6): kf.box(-FP + 0.22, 0.17, Y0 + 0.02, Y0 + 0.36, za - 0.2, za + 1.9, FIN, c=0.05)     # folded tabs that keep the pitch
    for ya in (-30.0, -13.0): kf.box(-FP + 0.22, 0.17, ya - 1.2, ya + 1.2, Z0 + 0.02, Z0 + 0.34, FIN, c=0.05)
kf.at()
PR = 3.0
PIPES = [((-9.0, 34.0), (-27.0, 31.5), 7.6), ((-10.5, 44.0), (-28.5, 42.0), 9.2), ((-9.0, 54.0), (-27.5, 52.0), 7.8), ((-10.0, 64.0), (-28.0, 62.0), 9.0), ((-9.0, 74.0), (-27.0, 72.0), 8.0)]
for (ya, za), (yb, zb), reach in PIPES:
    a, b = Vector((0, ya, za)), Vector((0, yb, zb)); mid = (a + b) / 2; hw = (b - a) / 2; pts = [(-20, ya, za)]
    lead = 0.9
    for i in range(33): t = math.pi * i / 32; p = mid - hw * math.cos(t); s_ = math.sin(t); pts.append((FE + lead + (reach - lead) * s_ ** 0.8 if 0 < i < 32 else FE + lead, p.y, p.z))
    pts.append((-20, yb, zb)); kf.at(); kf.tube(pts, PR, COPPER, seg=28, cr=False)
    for y, z in ((ya, za), (yb, zb)): kf.T = Matrix.Translation((FE, y, z)) @ Matrix.Rotation(H90, 4, 'Y'); kf.lathe([(0.0, PR + 0.9), (0.25, PR + 0.55), (0.9, PR + 0.30), (1.25, PR + 0.12), (1.3, PR - 0.05)], FIN, seg=32, cap=False)
kf.at(); kf.box(-105, -30, -5.0, -1.2, 30, 90, COPPER, c=0.3)
fins = kf.obj("cooler")

# shroud: a moulded frame with a round throat; its lower edge leaves the foot of the fins bare
ks = Kit(); FC, FR = (-46.0, 67.0), 40.0; YS0, YS1 = -45.0, -37.2
def edge_ring(rad, n=144): return [(FC[0] + rad * math.cos(2 * math.pi * i / n), FC[1] + rad * math.sin(2 * math.pi * i / n)) for i in range(n)]
def shroud_out(d, n=144):
    """Outer outline by angle: a rectangle with cut corners, never closer to the throat than its rim."""
    o = []; X0, X1, Zl, Zh, cc = -140.0 - FC[0] + d, -5.0 - FC[0] - d, 43.0 - FC[1] + d, 112.0 - FC[1] - d, 14.0
    for i in range(n):
        a = 2 * math.pi * i / n; c, s_ = math.cos(a), math.sin(a); t = 1e9
        for nx, nz, lim in ((1, 0, X1), (-1, 0, -X0), (0, 1, Zh), (0, -1, -Zl), (.7071, -.7071, (X1 - Zl - cc) * .7071), (.7071, .7071, (X1 + Zh - cc) * .7071)):
            q = c * nx + s_ * nz
            if q > 1e-6: t = min(t, lim / q)
        t = max(t, FR + 3.4 - d); o.append((FC[0] + t * c, FC[1] + t * s_))
    return o
rings = [(edge_ring(FR), YS1 + 1), (edge_ring(FR), YS0 + 1.6), (edge_ring(FR + 0.5), YS0 + 0.5), (edge_ring(FR + 1.5), YS0), (shroud_out(1.0), YS0 + 0.0), (shroud_out(0.3), YS0 + 0.3), (shroud_out(0.0), YS0 + 1.0), (shroud_out(0.0), YS1)]
nn = 144; vs = [(x, y, z) for o, y in rings for x, z in o]
ks.add(vs, [(l * nn + k, l * nn + (k + 1) % nn, (l + 1) * nn + (k + 1) % nn, (l + 1) * nn + k) for l in range(len(rings) - 1) for k in range(nn)], SHROUD, smooth=False)
for a in (-38, 38, 142, 218):                                     # screws round the throat
    q = FR + 6.2; x, z = FC[0] + q * math.cos(math.radians(a)), FC[1] + q * math.sin(math.radians(a))
    ks.at(x, YS0 + 0.02, z).wall(); ks.lathe([(0.0, 2.3), (0.02, 1.9), (0.5, 1.9), (0.9, 1.5), (1.0, 0.95)], STEEL, seg=28); ks.lathe([(1.001, 0.85), (1.02, 0.85)], HOLE, seg=6, smooth=False); ks.at()
for i in range(4):                                                # the fan lead, down to the card
    ks.tube([(-8.5, -38.5, 84 - 1.3 * i), (0.5, -37 + 0.4 * i, 82 - 1.3 * i), (10.5, -22, 79.5 - 1.2 * i), (12.0, -8, 79 - 1.2 * i), (11.5, -3, 79 - 1.2 * i)], 0.55, RUBBER, seg=10)
sh = ks.obj("shroud")

# fan: hub and swept blades about an axis along y
kn = Kit(); RH, RT = 14.5, FR - 1.1
def blade(k, a0):
    nr_, nc = 14, 9; vs = []
    for sd in (0, 1):
        for i in range(nr_):
            u = i / (nr_ - 1); r_ = RH - 0.6 + (RT - RH + 0.6) * u; sweep = 0.62 * u ** 1.3; chord = (0.40 + 0.06 * math.sin(math.pi * u)) * (1 - 0.10 * u ** 6); pitch = 7.2 - 2.4 * u
            for j in range(nc):
                w = j / (nc - 1) - 0.5; a = a0 + sweep + chord * w; th = 0.75 * (1 - (2 * w) ** 4) + 0.10; y = pitch * w + 1.0 * (0.25 - w * w) * 4 + (th / 2 if sd else -th / 2)
                vs.append((r_ * math.cos(a), y, r_ * math.sin(a)))
    m = nr_ * nc; fs = []
    for sd in (0, 1):
        for i in range(nr_ - 1):
            for j in range(nc - 1): q = sd * m + i * nc + j; fs.append((q, q + 1, q + 1 + nc, q + nc))
    rim = [j for j in range(nc)] + [i * nc + nc - 1 for i in range(1, nr_)] + [(nr_ - 1) * nc + j for j in range(nc - 2, -1, -1)] + [i * nc for i in range(nr_ - 2, 0, -1)]
    fs += [(rim[i], rim[(i + 1) % len(rim)], rim[(i + 1) % len(rim)] + m, rim[i] + m) for i in range(len(rim))]; k.add(vs, fs, BLADE, smooth=True)
for b_ in range(BLADES): blade(kn, 2 * math.pi * b_ / BLADES)
kn.at(0, 4.5, 0).wall(); kn.lathe([(0, RH), (8.4, RH), (9.6, RH - 0.5), (10.2, RH - 1.8), (10.4, RH - 3.0), (10.2, RH - 3.2), (10.2, 4.0), (10.0, 1.0)], BLADE, seg=72); kn.at()

# ── paint everything ─────────────────────────────────────────────────────────
MATS = []
def finish():
    d = dict(MBOARD=lambda: pcb_mat("motherboard", mb.save("board.png"), "#0a1512", "#1c3e36", "#8f948c", 0.36), CARD=lambda: pcb_mat("card_board", cd.save("card.png"), "#0b1210", "#1a2b27", "#8f948c", 0.34),
        FR4=fr4_mat, GOLD=gold_mat, PLAST=lambda: coat("slot_plastic", "#141516", 0.42), STEEL=lambda: metal("steel", "#7a7a7a", 0.26, stretch=(0.04, 1, 1)), LATCH=lambda: coat("latch_plastic", "#41484c", 0.42, dust=0.30),
        TIN=lambda: metal("tin", "#c4c4c2", 0.24, scale=900.0, bmp=0.00002, var=0.10), MLCC=lambda: coat("ceramic", "#6b5644", 0.38, dust=0.2), EPOXY=lambda: coat("epoxy", "#191a1b", 0.50), RESIST=lambda: coat("resistor", "#121314", 0.30, dust=0.2),
        ALUCAN=lambda: metal("can_aluminium", "#c6c7c8", 0.26, stretch=(1, 1, 0.1)), FERRITE=lambda: coat("iron_powder", "#4a4b4c", 0.46, grain=0.00004, gscale=3200.0, metal=0.35), COPPER=lambda: metal("copper", "#5c4335", 0.50, scale=1500.0, tarnish="#2e2520", tk=0.90),
        FIN=lambda: metal("fin", "#a2a6aa", 0.30, stretch=(1, 1, 0.08), scale=3500.0), SHROUD=lambda: coat("shroud", "#1d2022", 0.40, grain=0.00003, gscale=2600.0), BLADE=lambda: coat("blade", "#1f2326", 0.26, dust=0.25, grain=0, own=True),
        BACK=lambda: coat("backplate", "#202325", 0.42, metal=0.5), MARK=lambda: plain("laser_mark", "#5c5d5c", 0.6), DARK=lambda: plain("dark", "#030303", 0.9, spec=0.0), RUBBER=lambda: plain("lead", "#111213", 0.45), SCORE=lambda: plain("score", "#888888", 0.4),
        CANMARK=lambda: plain("can_print", "#1c2a33", 0.45), SPREAD=lambda: coat("spreader", "#2a2f33", 0.36, metal=0.7), HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1))
    return [d[n]() for n in NAMES]
fan = kn.obj("fan"); fan.location = (FC[0] * MM, -42.0 * MM, FC[1] * MM)
MATS = finish()
for me, idx in LATE:
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update()

YAW, EL, DIST = math.radians(41), math.radians(11.5), 246.0           # YAW: angle between the line of sight and the card
# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.79, 0.54), 0.27, 60, (300, -190, 100), (-10, -5, 16), sy=90, spread=60)              # warm and low from the right, under the cooler's edge on to the contacts
area("glint", (1.0, 0.86, 0.68), 0.85, 130, (-200, -170, 18), (-20, 0, 13), sy=28)          # a long low card that the contacts and the slot's steel mirror
area("fill", (0.56, 0.76, 1.0), 2.9, 260, (120, 330, 260), (20, 40, 0), sy=160)                # cool, from high behind the card
area("top", (0.62, 0.80, 1.0), 0.72, 200, (-60, -260, 260), (-30, -40, 50), sy=120)
def room(right, dist, up):                                       # millimetres in the lens's own frame: to the right, beyond the slot, above the board
    return Vector((-math.cos(YAW), math.sin(YAW), 0)) * dist + Vector((math.sin(YAW), math.cos(YAW), 0)) * right + Vector((0, 0, up))
def soft(name, col, rough, met, kit):                             # the inside of the case: large shapes, only ever seen far out of focus
    o = kit.obj(name); LATE.pop(); m = plain(name, col, rough, met)
    for _ in NAMES: o.data.materials.append(m)
def slab(k, r0, r1, d0, d1, z0, z1):
    v = [room(r_, d, z) for z in (z0, z1) for r_, d in ((r0, d0), (r1, d0), (r1, d1), (r0, d1))]; k.add(v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (0, 1, 2, 3)], 0)
q = Kit(); slab(q, -500, 700, 640, 650, -420, 420); soft("case_wall", "#1b1d1f", 0.6, 0.0, q)
q = Kit(); slab(q, 118, 420, 430, 440, -400, 400); soft("case_panel", "#181b1d", 0.5, 0.3, q)
q = Kit(); slab(q, 104, 120, 422, 440, -400, 400); soft("case_panel_fold", "#3c3f41", 0.5, 0.4, q)          # its folded edge catches the light
q = Kit()
for x, d, rr in ((42, 205, 6.0), (68, 222, 7.0)):                 # two sleeved cable looms on their way up the case
    q.tube([room(x + 30, d, -150), room(x + 22, d - 2, -80), room(x + 10, d - 4, -25), room(x - 6, d, 25), room(x - 30, d + 8, 90)], rr, 0, seg=24)
soft("cable_bundle", "#2d2e2e", 0.5, 0.0, q)
area("room_lamp", (1.0, 0.95, 0.87), 0.20, 60, room(-70, 185, 95), room(75, 300, -10), sy=60, spread=110)      # behind the board and facing away from it
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.009, 0.0115, 0.013, 1.0)

# ── camera: a closed ellipse; fan: whole turns; both keyed on every frame ────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 80; cam.dof.aperture_fstop = 5.6
AIM, FOCUS = Vector((-19.0, -6.0, 25.0)), Vector((-3.0, -3.0, 12.5))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yw, el, di = YAW + math.radians(2.0) * math.sin(ph), EL + math.radians(0.8) * push, DIST - 11.0 * push
    loc = AIM + di * Vector((math.cos(yw) * math.cos(el), -math.sin(yw) * math.cos(el), math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM
def fan_at(f): return 1.5857 + 2 * math.pi * FAN_TURNS * (f - 1) / NF
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, %.2e rad; fan %.6f turns; %.2f deg a frame, blade pitch %.2f deg" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(a[1], b[1])), (fan_at(NF + 1) - fan_at(1)) / 2 / math.pi, 360 * FAN_TURNS / NF, 360 / BLADES)); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; fan.rotation_euler = (0, fan_at(f), 0)
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f); fan.keyframe_insert("rotation_euler", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 4; cy.transmission_bounces = 0; cy.transparent_max_bounces = 2
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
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
