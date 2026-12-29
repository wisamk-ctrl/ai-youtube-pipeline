"""server-memory-modules, Blender Cycles: a machine's head seats a memory module in a server board, lets go, and lifts it out again.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything is a pure function of the frame number, state(f):
  6..90 the head lowers the module down the slot's guides and presses it home; its lower edge pushes the latch's foot down, so the
  latch swings shut into the notch of the module; 97..148 the fingers open and the head backs off; 158..211 it comes back and
  grips; 214..297 it lifts the module, and the module swings the latch open again. The warm lamp rides on the head.
Gold appears once: the edge contacts of the moving module.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check the motion (301 = 1, latch clearance, order of events) and stop.

Authored in millimetres, built in metres. The board lies in z = 0; the slots run along x, their near latches at x < 0; module
faces look to negative y (the lens). A module's own origin is its near lower corner. tex/ is drawn on every run.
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
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, MM = 30, 300, 0.001
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

# ── the motion ───────────────────────────────────────────────────────────────
SEAT, UP, FOOT, OPEN = 3.0, 8.2, 6.0, math.radians(28)            # seated height, full lift, the latch foot's reach, its open angle
def ss(f, a, b): t = min(1.0, max(0.0, (f - a) / (b - a))); return t * t * t * (t * (6 * t - 15) + 10)
def state(f):
    """lift of the module, height of the head above its grip, opening of the fingers (mm); latch angle (rad); lamp travel along x (mm)."""
    f = (f - 1) % NF + 1
    lift = UP - (UP - 3.2) * ss(f, 4, 70) - 3.2 * ss(f, 70, 90) + 3.2 * ss(f, 214, 236) + (UP - 3.2) * ss(f, 228, 297)
    head = 9.0 * (ss(f, 106, 148) - ss(f, 158, 200)); grip = 1.5 * (ss(f, 97, 109) - ss(f, 200, 211))
    lat = min(OPEN, math.asin(min(1.0, max(0.0, lift) / FOOT)))
    ph = 2 * math.pi * (f - 1) / NF; return lift, head, grip, lat, 15.0 * math.sin(ph - 0.5)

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
def pcb_mat(name, path, base, over, silk, rough):
    """Solder mask over copper. Texture: R copper under the mask, G bare tinned pads, B silkscreen."""
    m, N, L, b = new_mat(name); uv = N.new("ShaderNodeUVMap"); t = N.new("ShaderNodeTexImage"); im = bpy.data.images.load(path); im.colorspace_settings.name = 'Non-Color'
    t.image = im; t.interpolation = 'Cubic'; t.extension = 'EXTEND'; L.new(uv.outputs[0], t.inputs[0]); s = N.new("ShaderNodeSeparateColor"); L.new(t.outputs[0], s.inputs[0])
    G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; big = noise(N, L, P, 130.0, 3.0, 0.6)
    c = mix(N, L, s.outputs[0], lin(base), lin(over)); c = mix(N, L, mth(N, L, 'MULTIPLY', s.outputs[2], 0.75), c, lin(silk)); c = mix(N, L, s.outputs[1], c, lin("#b9b7b0"))
    L.new(mix(N, L, dust_on(N, L, P, G, 0.5), c, lin("#8d8982")), b.inputs["Base Color"]); L.new(s.outputs[1], b.inputs["Metallic"])
    L.new(mth(N, L, 'ADD', rng(N, L, big, 0.32, 0.70, rough - 0.06, rough + 0.09), mth(N, L, 'MULTIPLY', s.outputs[2], 0.25)), b.inputs["Roughness"])
    n1 = bump(N, L, b, s.outputs[0], 0.000035, 0.6); bump(N, L, b, noise(N, L, P, 1500.0, 2.0), 0.000003, 0.4, prev=n1); return m
def gold_mat():
    """Hard gold over nickel: satin, with the fine upright scores that the slot's springs leave when a card goes in."""
    m, N, L, b = new_mat("contact_gold"); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, 0.03); L.new(P, mp.inputs[0])
    g = noise(N, L, mp.outputs[0], 7000.0, 2.0, 0.6); big = noise(N, L, P, 420.0, 3.0, 0.6)
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.35, 0.7, 0.27, 0.40), rng(N, L, big, 0.45, 0.7, 0.0, 0.05)), b.inputs["Roughness"])
    L.new(mix(N, L, rng(N, L, big, 0.46, 0.74, 0.0, 0.12), lin("#f6bf55"), lin("#a86a1c")), b.inputs["Base Color"]); bump(N, L, b, g, 0.000004, 0.7); return m
def fr4_mat():
    """The sawn edge of a circuit board: glass and resin in layers, thin copper lines between them, a routed grain."""
    m, N, L, b = new_mat("fr4"); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0])
    w = mth(N, L, 'SINE', mth(N, L, 'MULTIPLY', s.outputs[1], 2 * math.pi / 0.00026)); g = noise(N, L, P, 3000.0, 3.0, 0.7)
    c = mix(N, L, rng(N, L, w, 0.55, 0.95, 0.0, 0.55), lin("#2c2c1f"), lin("#1b160e")); L.new(mix(N, L, rng(N, L, g, 0.4, 0.7, 0.0, 0.6), c, lin("#403e2d")), b.inputs["Base Color"])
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
MBX, MBY, MT = (-90.0, 200.0), (-90.0, 150.0), 1.27                # the part of the server board that is built; a module's thickness
mb = Art(*MBX, *MBY, 20); cd = Art(-2.0, 135.4, -1.0, 32.0, 44)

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

NAMES = "MBOARD CARD FR4 GOLD PLAST STEEL LATCH TIN MLCC EPOXY RESIST ALUCAN FERRITE FIN HEAD PAD MARK DARK RUBBER CANMARK HOLE BALL SUBST ROD CONN".split()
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
def marks(k, sx, sy, z, rows, r=R, mat=None):
    """Laser marks: upright strokes and dots of one weight on one pitch, never letters."""
    mat = MARK if mat is None else mat; n = len(rows); h = sy / n * 0.62; p = h * 0.5; w = h * 0.15
    for i, frac in enumerate(rows):
        y = sy * (0.5 - (i + 1) / n) + 0.1 * h; c = 0
        while (c + 1) * p < sx * frac:
            q = r.random(); x = -sx / 2 + (c + 0.5) * p; c += 1
            if q < 0.16: continue
            t = w * 1.3 if q < 0.26 else h
            k.add([(x - w / 2, y, z), (x + w / 2, y, z), (x + w / 2, y + t, z), (x - w / 2, y + t, z)], [(0, 1, 2, 3)], mat)

H90 = math.pi / 2
# ── the memory package: a height field, so its moulded edges and the pin-1 dimple are real ───────────────────────────────
CW, CH, CT = 9.6, 13.2, 1.18                                      # width, height, top above the module's face
def chip_mesh():
    s = 0.09; u = np.linspace(-CW / 2, CW / 2, int(CW / s) + 1); v = np.linspace(-CH / 2, CH / 2, int(CH / s) + 1); U, V = np.meshgrid(u, v)
    r = 0.22; X, Y = np.abs(U) - CW / 2 + r, np.abs(V) - CH / 2 + r; d = -(np.hypot(np.maximum(X, 0), np.maximum(Y, 0)) + np.minimum(np.maximum(X, Y), 0) - r)
    fil, wall = 0.10, 0.09; q = np.clip(d - wall, 0, fil); t = CT - fil + np.sqrt(np.maximum(fil ** 2 - (fil - q) ** 2, 0))
    h = np.where(d < wall, 0.42 + np.clip(d / wall, 0, 1) * (CT - fil - 0.42), t)
    rd = np.hypot(U + CW / 2 - 1.15, V - CH / 2 + 1.15); h -= 0.13 * np.clip((0.52 - rd) / 0.13, 0, 1) ** 0.7                  # pin-1 dimple
    P = np.stack([U, V, h], -1).reshape(-1, 3) * MM; i = np.arange(U.size).reshape(U.shape); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    q = q[(d[:-1, :-1].ravel() > -0.02) & (d[1:, 1:].ravel() > -0.02) & (d[:-1, 1:].ravel() > -0.02) & (d[1:, :-1].ravel() > -0.02)]
    me = bpy.data.meshes.new("package"); me.from_pydata(P.tolist(), [], q.tolist()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    uv = np.stack([(U + CW / 2) / CW, (V + CH / 2) / CH], -1).reshape(-1, 2).astype(np.float32); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv[li].ravel()); me.update(); return me
def chip_marks():
    """The laser's work on a package: rows of upright strokes and dots, one weight, one pitch, straight baselines."""
    k = 80; im = Image.new("L", (int(CW * k), int(CH * k)), 0); d = ImageDraw.Draw(im); r = random.Random(41)
    p, w, h = 0.37, 0.105, 0.78
    for y0, words in ((3.7, (6, 3)), (5.05, (4, 7, 2)), (6.4, (8,)), (10.6, (3, 5))):
        x = 1.05
        for n in words:
            for _ in range(n):
                dot = r.random() < 0.13; t = w * 1.3 if dot else h; d.rectangle([x * k, (y0 - t) * k, (x + w) * k, y0 * k], fill=255); x += p
            x += p * 1.1
    path = os.path.join(TEX, "chip_marks.png"); im.filter(ImageFilter.GaussianBlur(1.1)).save(path); return path
def epoxy_mat():
    """Moulded epoxy: a fine shallow grain, a patchy sheen, faint wipe marks, dust toward the lower edge; the laser leaves a paler, rougher skin."""
    m, N, L, b = new_mat("memory_epoxy"); G = geo(N); oi = N.new("ShaderNodeObjectInfo"); tc = N.new("ShaderNodeTexCoord")
    ad = N.new("ShaderNodeVectorMath"); ad.operation = 'ADD'; L.new(tc.outputs["Object"], ad.inputs[0]); L.new(mth(N, L, 'MULTIPLY', oi.outputs["Random"], 3.0), ad.inputs[1]); P = ad.outputs[0]        # each package its own patch
    t = N.new("ShaderNodeTexImage"); im = bpy.data.images.load(chip_marks()); im.colorspace_settings.name = 'Non-Color'; t.image = im; t.interpolation = 'Cubic'; t.extension = 'EXTEND'; L.new(tc.outputs["UV"], t.inputs[0])
    mk = mth(N, L, 'MULTIPLY', t.outputs[0], rng(N, L, noise(N, L, P, 1500.0, 3.0), 0.3, 0.6, 0.55, 1.0))
    big = noise(N, L, P, 150.0, 3.0, 0.6); g = noise(N, L, P, 9000.0, 2.0, 0.6)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 5, 1); mp.inputs["Rotation"].default_value = (0, 0, 0.5); L.new(P, mp.inputs[0]); wipe = noise(N, L, mp.outputs[0], 260.0, 3.0, 0.6)
    ro = mth(N, L, 'ADD', rng(N, L, big, 0.32, 0.70, 0.43, 0.53), rng(N, L, wipe, 0.40, 0.70, -0.05, 0.05)); L.new(mth(N, L, 'ADD', ro, mth(N, L, 'MULTIPLY', mk, 0.15)), b.inputs["Roughness"])
    c = mix(N, L, rng(N, L, g, 0.3, 0.7, 0.0, 1.0), lin("#0a0b0c"), lin("#101113"))
    c = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 2300.0, 1.0), 0.70, 0.80, 0.0, 1.0), 0.22), c, lin("#8d8982")); film = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 420.0, 5.0, 0.7), 0.50, 0.78, 0.0, 1.0), 0.035)
    c = mix(N, L, film, c, lin("#8d8982")); L.new(mix(N, L, mth(N, L, 'MULTIPLY', mk, 0.62), c, lin("#8b8a86")), b.inputs["Base Color"])
    bump(N, L, b, g, 0.0000045, 0.55); b.inputs["Specular IOR Level"].default_value = 0.5; return m

# ── a module ─────────────────────────────────────────────────────────────────
ML, MH = 133.35, 31.25; NOTCH = (7.2, 10.9, 2.45)                 # length, height; the side notch for the latch: from, to, depth
CHX = [9.9 + 11.7 * i for i in range(5)] + [77.2 + 11.7 * i for i in range(5)]; CHZ = 17.3; RCD = 66.8
KEY = 71.0                                                        # the notch in the row of contacts
CNX = [x for x in (3.6 + 0.85 * i for i in range(149)) if abs(x - KEY) > 1.7]
YF = -MT / 2
km = Kit(); rm = random.Random(23)
out = [(0.5, 0), (KEY - 1.15, 0), (KEY - 1.15, 3.6), (KEY - 0.8, 4.0), (KEY + 0.8, 4.0), (KEY + 1.15, 3.6), (KEY + 1.15, 0), (ML - 0.5, 0), (ML, 0.5), (ML, MH - 0.5), (ML - 0.5, MH), (0.5, MH), (0, MH - 0.5), (0, NOTCH[1] + 0.3), (0.3, NOTCH[1]), (NOTCH[2] - 0.5, NOTCH[1]), (NOTCH[2], NOTCH[1] - 0.5), (NOTCH[2], NOTCH[0] + 0.5), (NOTCH[2] - 0.5, NOTCH[0]), (0.3, NOTCH[0]), (0, NOTCH[0] - 0.3), (0, 0.5)]
n = len(out); km.add([(x, y, z) for y in (YF, -YF) for x, z in out], [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], FR4)
km.add([(x, YF - 0.002, z) for x, z in out], [tuple(range(n))], CARD); km.add([(x, -YF + 0.002, z) for x, z in out], [tuple(range(n))], CARD)
cd.im[0].paste(120, (0, 0) + cd.sz); cd.rect(ML / 2, 1.8, ML - 5, 5.0, 0, 0)                                    # a poured plane, held back from the contacts
for i, x in enumerate(CNX):
    km.box(x - 0.29, x + 0.29, YF - 0.045, YF + 0.01, 0.35 + (0.35 if i % 9 == 4 else 0), 3.75, GOLD, c=0.02)
    top = 4.55 + (0.62 if i % 2 else 0); cd.line([(x, 3.7), (x, top)], 0.2, 0, 255); cd.via(x, top, 0.17)
def on(fn, x, z, rot=0.0, *a, **kw): km.at(x, YF, z).wall(); km.T = km.T @ Matrix.Rotation(rot + rm.uniform(-0.03, 0.03), 4, 'Z'); fn(km, *a, **kw); km.at()
def pads(x, z, L_, W_, up):
    for sd in (-1, 1): cd.rect(x + (0 if up else sd * L_ * 0.55), z + (sd * L_ * 0.55 if up else 0), W_ * 1.15 if up else L_ * 0.55, L_ * 0.55 if up else W_ * 1.15, 1, r=0.08)
def rpack(k):
    """Four resistors in one ceramic body, eight tinned ends."""
    k.cbox(2.0, 0.84, 0.38, RESIST, c=0.05, z=0.04)
    for i in range(4):
        for sd in (-1, 1): x = -0.75 + 0.5 * i; k.box(x - 0.15, x + 0.15, *sorted((sd * 0.30, sd * 0.56)), 0.0, 0.40, TIN, c=0.05); k.box(x - 0.15, x + 0.15, *sorted((sd * 0.54, sd * 0.76)), 0.0, 0.14, TIN, c=0.06)
for i in range(38):                                               # damping resistors in a row over the contacts, each group of four lines runs up to a package
    x = 5.6 + 3.35 * i
    if abs(x - KEY) < 2.2 or x > ML - 4: continue
    for j in range(4):
        dx = -0.75 + 0.5 * j; cd.rect(x + dx, 6.45, 0.30, 0.42, 1); cd.rect(x + dx, 7.75, 0.30, 0.42, 1); cd.line([(x + dx, 5.2), (x + dx, 6.4)], 0.13, 0, 255)
        cd.line([(x + dx, 7.8), (x + dx, 8.7 + 0.1 * j)], 0.13, 0, 255)
    on(rpack, x + rm.uniform(-0.04, 0.04), 7.1)
for i, cx in enumerate(CHX + [RCD]):                              # lines fanned out under and around each package; some folded to equal length
    w = CW / 2
    for j in range(7): xx = cx - w + 0.8 + j * 1.2; cd.bundle((xx, 8.6), [(90, 1.2), (45 if j % 2 else 135, 0.8), (90, 2.4)], 2, 0.34, 0.13)
    for j in range(8): xx = cx - w + 0.7 + j * 1.05; cd.bundle((xx, 23.0), [(90, 1.6), (45 if (j + i) % 3 else 135, 0.9), (90, 5.4 - 0.4 * (j % 4))], 2, 0.33, 0.13)
    q = [(cx + w - 6.2, 29.6)]
    for s in range(9): q += [(q[-1][0], 29.6 + (0.75 if s % 2 == 0 else -0.05))] ; q += [(q[-1][0] + 0.36, q[-1][1])]
    cd.line(q, 0.36, 0, 0); cd.line(q, 0.14, 0, 255); cd.ring(cx, CHZ, CW + 0.5, CH + 0.5, 0.11)
    a = cx - w - 0.05; cd.dot(a - 0.32, CHZ + CH / 2 - 1.1, 0.16, 2)
for i in range(150): cd.via(1.6 + 0.9 * i, 30.75, 0.13); cd.via(1.6 + 0.9 * i + (0.3 if i % 3 else 0), 24.55 if i % 4 else 26.6, 0.13)
GAPS = [a + 5.85 for a in CHX[:4]] + [61.4, 72.2] + [a + 5.85 for a in CHX[5:9]] + [3.55, ML - 3.4]
for x in GAPS:                                                    # decoupling capacitors, standing in the lanes between the packages
    for z in (12.6, 14.5, 18.9, 21.4):
        pads(x, z, 1.0, 0.5, True); on(chip2, x + rm.uniform(-0.05, 0.05), z, H90, 1.0, 0.5, 0.5, MLCC, r=rm)
for i, cx in enumerate(CHX + [RCD]):
    for j, dx in enumerate((-3.4, -1.2, 1.0, 3.4)):
        if (i + j) % 5 == 3: continue
        big = j == 3; d = (1.6, 0.8, 0.8) if big else (1.0, 0.5, 0.45 if j == 1 else 0.5); pads(cx + dx, 25.2, d[0], d[1], False); on(chip2, cx + dx, 25.2, 0.0, *d, RESIST if j == 1 else MLCC, r=rm)
for cx in CHX:                                                    # each package stands on its own small board, on solder balls
    km.box(cx - CW / 2 - 0.01, cx + CW / 2 + 0.01, YF - 0.44, YF - 0.26, CHZ - CH / 2 - 0.01, CHZ + CH / 2 + 0.01, SUBST, c=0.02)
    for j in range(15): km.at(cx - CW / 2 + 0.55, YF, CHZ - 5.6 + 0.8 * j).wall(); km.lathe([(0.0, 0.17), (0.07, 0.23), (0.14, 0.24), (0.21, 0.23), (0.28, 0.17)], BALL, seg=10); km.at()
    for j in range(10): km.at(cx - 3.6 + 0.8 * j, YF, CHZ - CH / 2 + 0.5).wall(); km.lathe([(0.0, 0.17), (0.07, 0.23), (0.14, 0.24), (0.21, 0.23), (0.28, 0.17)], BALL, seg=10); km.at()
def register(k): k.cbox(8.4, 11.0, 0.32, SUBST, c=0.04, z=0.25); k.cbox(6.2, 7.4, 0.55, EPOXY, c=0.10, z=0.55); marks(k, 4.6, 2.6, 1.105, [1.0, 0.7, 0.85])
on(register, RCD, CHZ)
module = km.obj("module_1", cd, (0, 2))
CHIP = chip_mesh(); EPX = epoxy_mat(); CHIP.materials.append(EPX)
def dress(mod, tag):
    for i, cx in enumerate(CHX):
        o = bpy.data.objects.new("package_%s_%d" % (tag, i), CHIP); sc.collection.objects.link(o); o.parent = mod; o.location = (cx * MM, YF * MM, CHZ * MM)
        o.rotation_euler = (H90, rm.uniform(-0.006, 0.006), 0)

# ── the slot, its guide tower and the latch ──────────────────────────────────
ST = 7.0; PX, PZ = -4.0, 3.2                                      # socket height; the latch's pivot
ks, kt = Kit(), Kit()
for sd in (-1, 1):
    S = lambda a, b: sorted((sd * a, sd * b))
    ks.box(-0.6, ML + 2, *S(1.75, 3.4), 0.3, ST, PLAST, c=0.25)
    for i in range(149):
        x = 3.6 + 0.85 * i
        if abs(x - KEY) < 1.6: continue
        ks.box(x + 0.425 - 0.13, x + 0.425 + 0.13, *S(0.92, 1.9), 1.6, ST - 0.3, PLAST, c=0.05); ks.tube([(x, sd * 1.72, 2.0), (x, sd * 1.5, 4.2), (x, sd * 1.05, 5.4), (x, sd * 1.35, 6.4)], 0.15, TIN, seg=6)
    for i in range(38): x = 2.0 + 3.4 * i; ks.box(x, x + 1.9, *S(3.35, 3.62), 0.3, 4.4, PLAST, c=0.10)               # ribs down the socket's side
    kt.prism([(-7.6, 0.3), (-0.4, 0.3), (-0.4, 9.0), (-1.4, 9.6), (-2.4, 7.4), (-5.8, 7.0), (-7.6, 5.2)], *S(2.35, 3.4), 'y', PLAST, c=0.0)            # the cheek that carries the pin
    a, b = S(0.82, 3.4); kt.prism([(a, ST - 0.4), (b, ST - 0.4), *(((b, 16.6), (b - 0.8, 18.0), (a + 0.1, 18.0), (a, 16.9)) if sd > 0 else ((b, 16.9), (b - 0.1, 18.0), (a + 0.8, 18.0), (a, 16.6)))], -0.6, 1.55, "x", PLAST, c=0.0)                      # the guide rib, with a lead-in
    kt.box(1.5, 3.0, *S(2.2, 3.2), ST - 0.4, 11.0, PLAST, c=0.3)                                                       # a buttress
ks.box(-7.4, ML, -2.4, 2.4, 0.2, 1.4, PLAST, c=0.1); ks.box(KEY - 0.85, KEY + 0.85, -1.9, 1.9, 1.0, ST - 0.35, PLAST, c=0.15)
ks.at(PX, -3.62, PZ); ks.T = ks.T @ Matrix.Rotation(-H90, 4, 'X'); ks.lathe([(0, 0.5), (0.1, 0.75), (7.1, 0.75), (7.24, 0.5)], STEEL, seg=20); ks.at()
slot_o = ks.obj("slot_1"); tower_o = kt.obj("tower_1")
def rounded(o, w):
    """Moulded parts: every edge gets a real radius."""
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bm.to_mesh(o.data); bm.free(); o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    b = o.modifiers.new("radius", 'BEVEL'); b.width = w * MM; b.segments = 3; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(25); b.harden_normals = True
rounded(tower_o, 0.28)
LBODY = [(-1.3, -1.5), (1.3, -1.5), (1.8, 0.5), (1.8, 10.4), (1.2, 11.4), (0.9, 15.4), (0.1, 16.5), (-5.2, 17.7), (-5.7, 17.3), (-5.6, 16.5), (-1.9, 15.3), (-1.2, 14.6), (-0.9, 11.0), (-1.3, 9.6)]
LHOOK = [(1.6, 6.4), (4.2, 7.3), (5.5, 8.15), (5.75, 8.7), (5.5, 9.2), (4.4, 9.5), (1.6, 10.2)]
LFOOT = [(1.0, -1.2), (6.2, -1.2), (6.2, -0.4), (6.0, -0.2), (1.0, -0.2)]
kl = Kit(); kl.prism(LBODY, -1.7, 1.7, 'y', LATCH, c=0.0); kl.prism(LHOOK, -0.62, 0.62, 'y', LATCH, c=0.0); kl.prism(LFOOT, -0.62, 0.62, 'y', LATCH, c=0.06)
for i in range(4):                                                # grip ribs on the thumb tab
    x = -1.6 - 0.95 * i; z = 16.5 - (x - 0.1) * 0.2264; kl.box(x - 0.17, x + 0.17, -2.1, 2.1, z - 0.3, z + 0.24, LATCH, c=0.0)
kl.prism([(-0.6, 16.4), (-5.2, 17.45), (-5.6, 17.1), (-5.5, 16.6), (-0.8, 15.5)], -2.35, 2.35, "y", LATCH, c=0.0)
for sd in (-1, 1): kl.box(-1.15, 1.6, *sorted((sd * 1.6, sd * 1.95)), 1.6, 9.2, LATCH, c=0.0)                  # stiffening ribs
latch_o = kl.obj("latch_1"); rounded(latch_o, 0.20)

# ── the machine's head ───────────────────────────────────────────────────────
kh, kf, kr = Kit(), Kit(), Kit(); BZ = 39.6                       # heights are the module's own; BZ: underside of the beam
kh.box(-13, 150, -8.5, 10, BZ, BZ + 17, HEAD, c=0.9, edge=ROD); kh.box(-13.3, 150, -9.6, -8.4, BZ + 3.6, BZ + 13, HEAD, c=0.4, edge=ROD)
for x in (-7, 27, 45, 61, 101):                                   # cap screws in the cover
    kh.at(x, -9.55, BZ + 6.4).wall(); kh.lathe([(0, 1.9), (0.9, 1.9), (1.3, 1.6), (1.31, 1.05)], STEEL, seg=26); kh.lathe([(1.315, 0.95), (1.32, 0.95)], HOLE, seg=6, smooth=False); kh.at()
FX = (17.0, 88.0)
for x in FX: kh.box(x - 7.5, x + 7.5, -7.6, 9, BZ - 3.4, BZ + 0.4, STEEL, c=0.45); kh.box(x - 9, x + 9, -5.6, 7, BZ - 1.2, BZ + 0.1, HEAD, c=0.3)
for x in (37.0, 63.0):                                            # spring plungers that press on the module's top edge
    kh.at(x, 0, MH + 0.02); kh.lathe([(0, 1.2), (0.25, 1.7), (1.5, 1.7), (1.7, 1.4)], PAD, seg=28); kh.lathe([(1.6, 1.25), (9.0, 1.25)], ROD, seg=24, cap=False); kh.lathe([(1.7, 2.4), (1.9, 2.6), (2.5, 2.6), (2.7, 2.4), (2.71, 1.0)], STEEL, seg=30)
    kh.lathe([(6.7, 1.0), (6.71, 3.1), (6.9, 3.4), (8.8, 3.4)], STEEL, seg=6, smooth=False); kh.tube([(2.05 * math.cos(a), 2.05 * math.sin(a), 2.95 + 3.6 * a / (2 * math.pi * 4)) for a in [2 * math.pi * i / 18 for i in range(73)]], 0.27, STEEL, seg=10, cr=False); kh.at()
kh.tube([(29, -11.5, BZ + 12), (30, -12.0, BZ + 3), (38, -12.4, BZ - 1.6), (52, -12.2, BZ - 2.2), (66, -12, BZ - 0.6), (74, -11, BZ + 6)], 1.35, RUBBER, seg=18)       # the sensor's cable under the beam
def finger(k, x, s):
    """One finger: a ground steel blade with a rubber pad; s = -1 is the one toward the lens."""
    pr = lambda pts: [(s * a, z) for a, z in pts]
    k.prism(pr([(1.55, 27.9), (2.6, 27.5), (3.3, 28.2), (3.9, 32.0), (5.6, 34.6), (5.6, BZ - 1.0), (2.2, BZ - 1.0), (2.2, 32.6), (1.55, 31.8)]), x - 3.4, x + 3.4, 'x', STEEL, c=0.16)
    k.prism(pr([(MT / 2 + 0.01, 27.9), (1.6, 27.6), (1.6, 31.6), (MT / 2 + 0.01, 31.1)]), x - 3.1, x + 3.1, 'x', PAD, c=0.10)
    k.at(x, s * 5.55, BZ - 3.0) if s < 0 else k.at(x, 5.55, BZ - 3.0)
    if s < 0: k.wall(); k.lathe([(0, 1.15), (0.5, 1.15), (0.7, 0.95), (0.71, 0.62)], ROD, seg=22); k.lathe([(0.715, 0.55), (0.72, 0.55)], HOLE, seg=6, smooth=False)
    k.at()
for x in FX: finger(kf, x, -1); finger(kr, x, 1)
head_o, fing_f, fing_r = kh.obj("head"), kf.obj("fingers_front"), kr.obj("fingers_back")

# ── the server board ─────────────────────────────────────────────────────────
NMOD, PITCH = 5, 9.4
TOP = {}; rb = random.Random(5)
def claim(x, y, sx, sy, gap=0.4):
    cells = [(i, j) for i in range(math.floor(x - sx / 2 - gap), math.ceil(x + sx / 2 + gap)) for j in range(math.floor(y - sy / 2 - gap), math.ceil(y + sy / 2 + gap))]
    if any(c in TOP for c in cells): return False
    for c in cells: TOP[c] = 1
    return True
for x in range(-10, 140):
    for y in range(-5, int(PITCH * (NMOD - 1)) + 6): TOP[x, y] = 1
mb.im[0].paste(140, (0, 0) + mb.sz)
for i in range(900): mb.via(rb.uniform(*MBX), rb.uniform(*MBY), 0.2)
for a in range(22): x = 4 + 6.0 * a; mb.bundle((x, -4.6), [(270, 7 + (a % 3) * 2.0), (225, 10), (270, 60)], 6, 0.52, 0.22)
for a in range(5): mb.bundle((-9.5, 2 + 9.4 * a), [(180, 7), (225, 8), (180, 60)], 6, 0.55, 0.22)
kb = Kit(); kb.box(*MBX, *MBY, -2.2, 0.0, FR4, c=0.0001); kb.add([(MBX[0], MBY[0], 0.004), (MBX[1], MBY[0], 0.004), (MBX[1], MBY[1], 0.004), (MBX[0], MBY[1], 0.004)], [(0, 1, 2, 3)], MBOARD)
def place(kind, x, y, up=False, **kw):
    size = {"choke": (10.6, 8.4), "can": (7.0, 7.0), "0805": (3.0, 1.6), "0603": (2.4, 1.1), "r0603": (2.4, 1.1), "ic": (kw.get("sx", 5) + 2, kw.get("sy", 4) + 2.2)}[kind]; sx, sy = size[::-1] if up else size
    if not claim(x, y, sx, sy, 0.1): return
    kb.at(x + rb.uniform(-0.06, 0.06), y, 0, (H90 if up else 0) + rb.uniform(-0.03, 0.03), (rb.uniform(-0.01, 0.01), rb.uniform(-0.01, 0.01)))
    def pad(dx, a, b): mb.rect(x + (0 if up else dx), y + (dx if up else 0), b if up else a, a if up else b, 1, r=0.12)
    if kind == "choke": choke(kb, 8.0, 5.0); pad(-4.4, 2.2, 5.4); pad(4.4, 2.2, 5.4)
    elif kind == "can": can(kb, 5.2, 6.4); mb.ring(x, y, 7.0, 7.0, 0.16)
    elif kind == "ic": ic(kb, kw.get("sx", 5), kw.get("sy", 4), 1.2, pitch=kw.get("pitch", 0.65), sides=kw.get("sides", 2)); mb.ring(x, y, sx + 0.3, sy + 0.3, 0.14)
    else: d = {"0805": (2.0, 1.25, 1.2, MLCC), "0603": (1.6, 0.8, 0.8, MLCC), "r0603": (1.6, 0.8, 0.45, RESIST)}[kind]; chip2(kb, *d, r=rb); pad(-d[0] * 0.55, d[0] * 0.55, d[1] * 1.15); pad(d[0] * 0.55, d[0] * 0.55, d[1] * 1.15)
    kb.at()
for i in range(9): place("0805", 9 + 11.7 * i, -9.2); place("0805", 12.4 + 11.7 * i, -9.2)
place("ic", -3.0, -15.5, sx=6.4, sy=4.4); place("ic", 36, -17, sx=9.0, sy=5.4); place("choke", -22, 6, True); place("choke", -22, 19, True); place("can", -16, -8); place("can", -31, 12); place("can", -31, 21)
for i in range(7): place("can" if i % 3 else "choke", -52 + 9.5 * i, 78 - 4 * (i % 2)); place("can", -30 + 8.5 * i, 88)
for i in range(46): place(rb.choice(["0603", "r0603", "0805"]), rb.uniform(-60, 110), rb.uniform(-60, -8), rb.random() < 0.5)
for i in range(5): mb.ring(ML / 2 - 3, PITCH * i, ML + 13, 8.0, 0.2)
kb.obj("server_board", mb, (0, 1))
# behind the bank: a finned heat sink over the processor, a power connector with its leads, the wall of the chassis
kk = Kit(); HY = PITCH * (NMOD - 1) + 11
kk.box(16, 176, HY - 1, HY + 80, 7, 13, FIN, c=0.5)
for i in range(20): x = 18 + 8.0 * i; kk.box(x - 1.1, x + 1.1, HY, HY + 78, 12.5, 41 + (0.0 if i % 7 else -6), FIN, c=0.18)
for x in (18, 98): kk.at(x + 4.0, HY - 3.6, 13); kk.lathe([(-6, 3.0), (3, 3.0), (3.6, 2.5), (3.7, 1.4)], STEEL, seg=30); kk.at()
kk.box(-22, 9, HY + 6, HY + 18, 0, 17, CONN, c=0.6); 
for i in range(5):
    x = -18.5 + 6.0 * i; kk.box(x - 2.4, x + 2.4, HY + 5.6, HY + 6.4, 5, 15, PLAST, c=0.3)
    kk.tube([(x, HY + 12, 16), (x - 0.5, HY + 13, 30), (x - 4 + i, HY + 18, 46), (x - 14 + i, HY + 30, 62)], 1.9, RUBBER, seg=14)
kk.obj("behind_the_bank")

# ── paint everything ─────────────────────────────────────────────────────────
def finish():
    d = dict(MBOARD=lambda: pcb_mat("server_board", mb.save("board.png"), "#090d0e", "#16211f", "#7d827c", 0.38), CARD=lambda: pcb_mat("module_board", cd.save("module.png", 0.9), "#08130f", "#142e24", "#8f948c", 0.34),
        FR4=fr4_mat, GOLD=gold_mat, PLAST=lambda: coat("slot_plastic", "#101214", 0.42), STEEL=lambda: metal("steel", "#747473", 0.32, stretch=(1, 1, 0.06)), LATCH=lambda: coat("latch_plastic", "#15191c", 0.46, grain=0.00003, gscale=3000.0, dust=0.40),
        TIN=lambda: metal("tin", "#b4b4b2", 0.32, scale=900.0, bmp=0.00001, var=0.06), MLCC=lambda: coat("ceramic", "#6b5644", 0.40, dust=0.2), EPOXY=lambda: coat("epoxy", "#191a1b", 0.50), RESIST=lambda: coat("resistor", "#121314", 0.34, dust=0.2),
        ALUCAN=lambda: metal("can_aluminium", "#8f9091", 0.34, stretch=(1, 1, 0.1)), FERRITE=lambda: coat("iron_powder", "#3a3b3c", 0.48, grain=0.00003, gscale=3200.0, metal=0.3), FIN=lambda: metal("fin", "#62686e", 0.42, stretch=(1, 0.08, 1), scale=2500.0),
        HEAD=lambda: coat("anodised", "#24282b", 0.36, metal=0.6, dust=0.25), PAD=lambda: coat("rubber_pad", "#1a1a1a", 0.60, dust=0.4), MARK=lambda: plain("laser_mark", "#5c5d5c", 0.6), DARK=lambda: plain("dark", "#030303", 0.9, spec=0.0), RUBBER=lambda: coat("cable_jacket", "#17181a", 0.45),
        CANMARK=lambda: plain("can_print", "#1c2a33", 0.45), HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1), BALL=lambda: plain("solder_ball", "#6f6f6d", 0.4, met=1.0), SUBST=lambda: coat("substrate", "#1d2f22", 0.42, dust=0.1), ROD=lambda: metal("worn_edge", "#a5a5a3", 0.28), CONN=lambda: coat("connector", "#34393c", 0.45))
    return [d[n]() for n in NAMES]
MATS = finish()
for me, idx in LATE:
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update()
def again(o, name, loc, rot=(0, 0, 0)):
    c = o.copy(); c.name = name; sc.collection.objects.link(c); c.location = Vector(loc) * MM; c.rotation_euler = rot; return c
dress(module, "1"); latch_o.location = Vector((PX, 0, PZ)) * MM
for i in range(1, NMOD):
    y = PITCH * i; m = again(module, "module_%d" % (i + 1), (0, y, SEAT), (0, 0, rm.uniform(-0.001, 0.001))); dress(m, str(i + 1)); again(slot_o, "slot_%d" % (i + 1), (0, y, 0)); again(tower_o, "tower_%d" % (i + 1), (0, y, 0)); again(latch_o, "latch_%d" % (i + 1), (PX, y, PZ), (0, rm.uniform(-0.012, 0.004), 0))

# ── camera ───────────────────────────────────────────────────────────────────
PSI, EL, DIST = math.radians(37), math.radians(7.5), 238.0        # PSI: between the line of sight and the module's normal
AIM, FOCUS = Vector((22.0, 0, 21.8)), Vector((11.0, -1.8, 21.0))
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 103; cam.dof.aperture_fstop = 10.0
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; ps = PSI + math.radians(1.5) * math.sin(ph + 0.6); el = EL + math.radians(0.5) * math.cos(ph); di = DIST - 7.0 * (0.5 - 0.5 * math.cos(ph))
    loc = AIM + di * Vector((-math.sin(ps) * math.cos(el), -math.cos(ps) * math.cos(el), math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
LAMP = Vector((-150, -56, 78))
lamp = area("head_lamp", (1.0, 0.79, 0.56), 0.10, 26, LAMP, (12, 0, 20), sy=26, spread=20)                 # warm, rides with the head, rakes along the faces
area("sheen", (1.0, 0.93, 0.85), 0.08, 150, (190, -210, 6), (30, 0, 16), sy=60)                            # what the gold and the epoxy mirror
area("fill", (0.56, 0.76, 1.0), 2.2, 170, (-70, 90, 250), (10, 30, 20), sy=140)                          # cool, from behind and above
area("far", (0.70, 0.84, 1.0), 0.50, 70, (70, 60, 150), (80, 110, 30), sy=50, spread=100)
def dirs(): d = Vector((math.sin(PSI), math.cos(PSI), 0)); return d, Vector((d.y, -d.x, 0))
def slab(k, r0, r1, d0, d1, z0, z1):
    D_, R_ = dirs(); v = [AIM.xy.to_3d() + R_ * r_ + D_ * d + Vector((0, 0, z)) for z in (z0, z1) for r_, d in ((r0, d0), (r1, d0), (r1, d1), (r0, d1))]
    k.add(v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (0, 1, 2, 3)], 0)
WL = AIM.xy.to_3d() + dirs()[0] * 215 + dirs()[1] * -20 + Vector((0, 0, 170)); area("wall_lamp", (0.80, 0.90, 1.0), 0.9, 60, WL, WL + dirs()[0] * 85 + dirs()[1] * -30 + Vector((0, 0, -130)), sy=40, spread=120)
def soft(name, col, rough, met, items):
    q = Kit(); [slab(q, *i) for i in items]; o = q.obj(name); LATE.pop(); m = plain(name, col, rough, met); [o.data.materials.append(m) for _ in NAMES]
soft("chassis_wall", "#1f2224", 0.55, 0.2, [(-400, 400, 300, 306, -60, 300)])
soft("chassis_folds", "#54585b", 0.45, 0.4, [(-96, -88, 280, 300, -20, 200), (-52, -45, 280, 300, -20, 200)])
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.0125, 0.0145, 1.0)

# ── checks of the motion, then the keys ──────────────────────────────────────
def inside(p, poly):
    c = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i - 1], poly[i]
        if (y1 > p[1]) != (y2 > p[1]) and p[0] < (x2 - x1) * (p[1] - y1) / (y2 - y1) + x1: c = not c
    return c
def dense(poly, n=12): return [(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for a, b in zip(poly, poly[1:] + poly[:1]) for t in range(n)]
if A.loop_only:
    a, b = state(1), state(NF + 1); print("state 301-1:", [round(q - p, 9) for p, q in zip(a, b)]); bad = 0; steps = [0, 0, 0, 0]
    for f in range(1, NF + 1):
        l, h, g, t, _ = state(f); nx = state(f + 1); steps = [max(s, abs(q - p)) for s, p, q in zip(steps, (l, h, g, math.degrees(t)), (nx[0], nx[1], nx[2], math.degrees(nx[3])))]
        z0 = SEAT + l; mod = [(x, z + z0) for x, z in out]; c, s = math.cos(t), math.sin(t)
        for nm, pl in (("hook", LHOOK), ("foot", LFOOT), ("body", LBODY)):
            w = [(PX + x * c - z * s, PZ + x * s + z * c) for x, z in pl]; hit = [p for p in dense(w) if inside((p[0], p[1] - 0.04), mod)] + [p for p in dense(mod) if inside((p[0], p[1] + 0.04), w)]
            if hit: bad += 1; print("frame %d lift %.2f angle %.1f: %s meets the module at %s" % (f, l, math.degrees(t), nm, [round(v, 2) for v in hit[0]]))
        if (h > 0.01 and g < 1.49) or (g > 0.01 and l > 0.001) or (h > 0.01 and l > 0.001): bad += 1; print("frame %d: order of events" % f, l, h, g)
    print("largest steps a frame: lift %.3f mm, head %.3f mm, grip %.3f mm, latch %.2f deg; faults: %d" % (*steps, bad)); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    l, h, g, t, tr = state(f); loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; cam.dof.keyframe_insert("focus_distance", frame=f); co.keyframe_insert("rotation_euler", frame=f)
    zh = SEAT + l + h; module.location = (0, 0, (SEAT + l) * MM); head_o.location = (0, 0, zh * MM); fing_f.location = (0, -g * MM, zh * MM); fing_r.location = (0, g * MM, zh * MM)
    latch_o.rotation_euler = (0, -t, 0); lamp.location = (LAMP + Vector((tr, 0, 0.8 * (l + h) - 6))) * MM
    for o in (co, module, head_o, fing_f, fing_r, lamp): o.keyframe_insert("location", frame=f)
    latch_o.keyframe_insert("rotation_euler", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.04; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 0; cy.transparent_max_bounces = 2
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
