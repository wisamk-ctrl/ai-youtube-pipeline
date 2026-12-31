"""circuit-board-chip, Blender Cycles: a processor chip soldered on a circuit board, seen low and close, while an inspection lamp passes over.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Two things move, both pure functions of the frame number (lamp_at, cam_at):
  - the lamp of an optical inspection machine, out of shot: once a loop it crosses the board from the left to the right, low, so that its warm
    light rakes over the traces one after another, then the solder, the gold pads and the edge of the die, and moves on. It wraps round while its
    light is outside the picture and turned down to LOW of its power (never to 0: that would reshuffle the noise);
  - the camera, on a small closed ellipse.
Nothing glows by itself. Gold appears once: the row of open pads in front of the chip.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check the loop (301 = 1, largest steps) and the layout, and stop.

Authored in millimetres, built in metres. Board top z = 0; the chip's package is centred on the origin; the lens is at -x, -y.
Traces, vias and pads are real relief, not a picture. No logos, labels, digits or letters.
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
LOW = 1e-4
def ss(f, a, b): t = min(1.0, max(0.0, (f - a) / (b - a))); return t * t * t * (t * (6 * t - 15) + 10)
def lamp_at(f):
    """distance along the lamp's path (mm, 0 = over the chip) and its power (LOW..1)."""
    u = ((f - 1 + 150 - F0) % NF) - 150                          # frames since it was over the chip
    return u * SPEED, LOW + (1 - LOW) * ss(u, -150, -118) * (1 - ss(u, 118, 149))
F0, SPEED = 150, 0.49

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

LATE = []                                                         # meshes waiting for their materials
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

NAMES = "MASK TRACE FR4 GOLD PLAST TIN MLCC EPOXY RESIST ALUCAN FERRITE FIN MARK CANMARK HOLE BALL SUBM SUBT CORE DIE FILL WIRE LID CERAM SILK TAN".split()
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
    """Laser marks: upright strokes of one weight on one pitch, never letters."""
    mat = MARK if mat is None else mat; n = len(rows); h = sy / n * 0.62; p = h * 0.62; w = h * 0.16
    for i, frac in enumerate(rows):
        y = sy * (0.5 - (i + 1) / n) + 0.1 * h; c = 0
        while (c + 1) * p < sx * frac:
            q = r.random(); x = -sx / 2 + (c + 0.5) * p; c += 1
            if q < 0.16: continue
            t = h
            k.add([(x - w / 2, y, z), (x + w / 2, y, z), (x + w / 2, y + t, z), (x - w / 2, y + t, z)], [(0, 1, 2, 3)], mat)

H90 = math.pi / 2

# ── the board: copper under the mask as real relief, on an occupancy grid so that nets keep their distance ───────────────
X0, X1, Y0, Y1, Q = -110.0, 150.0, -90.0, 170.0, 8                # board, and grid cells per mm
OCC = np.zeros((int((Y1 - Y0) * Q), int((X1 - X0) * Q)), np.int32); NET = [10]; FLUX = []; BAD = []
def cells(x0, x1, y0, y1): return slice(max(0, int((y0 - Y0) * Q)), max(0, int(math.ceil((y1 - Y0) * Q)))), slice(max(0, int((x0 - X0) * Q)), max(0, int(math.ceil((x1 - X0) * Q))))
def disc(x, y, r):
    a, b = cells(x - r, x + r, y - r, y + r); yy, xx = np.ogrid[a, b]; return (a, b), np.hypot((xx + 0.5) / Q + X0 - x, (yy + 0.5) / Q + Y0 - y) <= r
def free(x, y, r, me=-1):
    s, m = disc(x, y, r); o = OCC[s]; return o.size > 0 and not np.any(m & (o != 0) & (o != me))
def take(x, y, r, me): s, m = disc(x, y, r); OCC[s][m & (OCC[s] == 0)] = me
def room(x0, x1, y0, y1): return not OCC[cells(x0, x1, y0, y1)].any()
def claim(x0, x1, y0, y1): OCC[cells(x0, x1, y0, y1)] = 1
kt = Kit(); kb = Kit(); rb = random.Random(5)                      # kt: relief of the board; kb: parts on it
TH = 0.060                                                        # height of copper plus mask over the bare board
def strip(P, w, z=0.0, h=TH, mat=None, sk=0.10):
    """One trace: a low rounded ridge along the points P (x, y)."""
    P = np.asarray(P, float); d = np.gradient(P, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9); n = np.stack([-d[:, 1], d[:, 0]], 1); a = w / 2
    pr = [(-a - sk, -0.002), (-a - 0.01, h * 0.55), (-a + 0.05, h * 0.97), (a - 0.05, h * 0.97), (a + 0.01, h * 0.55), (a + sk, -0.002)]; m = len(pr)
    V = [(p[0] + q[0] * s, p[1] + q[1] * s, z + t) for p, q in zip(P, n) for s, t in pr]
    kt.add(V, [(i * m + j, i * m + j + 1, (i + 1) * m + j + 1, (i + 1) * m + j) for i in range(len(P) - 1) for j in range(m - 1)], TRACE if mat is None else mat, smooth=True)
def fillet(P, r):
    P = [Vector(p) for p in P]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a - b), (c - b); lu, lv = u.length, v.length; u, v = u / lu, v / lv; ang = u.angle(v)
        if ang > math.pi - 0.02: continue
        t = min(r / math.tan(ang / 2), lu * 0.499, lv * 0.499); n = 7; p0, p2 = b + u * t, b + v * t
        for i in range(n): s = i / (n - 1); out.append(p0 * (1 - s) ** 2 + b * 2 * s * (1 - s) + p2 * s * s)
    return out + [P[-1]]
def dense(P, st):
    out = [P[0]]
    for a, b in zip(P, P[1:]): n = max(1, int((b - a).length / st)); out += [a.lerp(b, i / n) for i in range(1, n + 1)]
    return out
def via(x, y, r=0.26, tented=True, me=1, z=0.0):
    """tented: the mask runs over it and sags into the hole; open: a tinned ring and a dark hole."""
    kt.at(x, y, z)
    if tented: kt.lathe([(-0.002, r + 0.10), (TH * 0.55, r + 0.01), (TH, r - 0.05), (TH, r * 0.62), (TH * 0.45, r * 0.36), (TH * 0.2, r * 0.12)], TRACE, seg=14)
    else: kt.lathe([(-0.002, r + 0.03), (TH * 0.7, r), (TH * 0.95, r - 0.04), (TH * 0.95, r * 0.60), (0.004, r * 0.50)], TIN, seg=18, cap=False); kt.lathe([(0.004, r * 0.5), (0.003, r * 0.1)], HOLE, seg=18)
    kt.at(); take(x, y, r + 0.12, me)
def trace(P, w=0.24, clear=0.20, end=True, me=None, lead=0.0):
    """Walk along P until another net is in the way; end there in a via. Returns the end point."""
    if me is None: NET[0] += 1; me = NET[0]
    D_ = dense(fillet(P, 0.55), 0.12); r = w / 2 + clear; run = 0.0; last = len(D_) - 1
    for i, p in enumerate(D_):
        if i: run += (p - D_[i - 1]).length
        if run > lead and not free(p.x, p.y, r, me): last = i - 6; break
    if end and last < len(D_) - 1 or end == 2:
        while last > 8 and not free(D_[last].x, D_[last].y, 0.42, me): last -= 2
    if last < 12: return None
    D_ = D_[:last + 1]; keep = [D_[0]]
    for a, b, c in zip(D_, D_[1:], D_[2:]):
        if (b - a).normalized().dot((c - b).normalized()) < 0.99999: keep.append(b)
    keep.append(D_[-1]); strip([(p.x, p.y) for p in keep], w)
    for p in D_: take(p.x, p.y, w / 2 + 0.02, me)
    if end: via(D_[-1].x, D_[-1].y, 0.25, tented=rb.random() < 0.8, me=me)
    return D_[-1]
def legs(start, moves):
    P = [Vector(start)]
    for a, l in moves: P.append(P[-1] + Vector((math.cos(math.radians(a)), math.sin(math.radians(a)))) * l)
    return P
def bundle(start, moves, n, pitch=0.62, w=0.24, lead=1.2, stagger=0.9):
    """n parallel traces, mitred so that the gaps stay even; the ends are staggered so that their vias fit."""
    P = legs(start, moves); D = [(b - a).normalized() for a, b in zip(P, P[1:])]
    for i in range(n):
        o = (i - (n - 1) / 2) * pitch; q = []
        for j, p in enumerate(P):
            a, b = D[max(j - 1, 0)], D[min(j, len(D) - 1)]; na, nb = Vector((-a.y, a.x)), Vector((-b.y, b.x)); m = (na + nb).normalized(); q.append(p + m * (o / max(0.4, m.dot(na))))
        q[-1] = q[-1] - D[-1] * stagger * (i % 3); trace(q, w, clear=(pitch - w) / 2 - 0.02, lead=lead, end=2)
def serpentine(x, y, n, teeth, amp=1.7, per=1.30, run=4.0, tail=(), w=0.24, first=2.5):
    """length matching: n lines side by side leave to the left, each with its own number of meanders."""
    for i in range(n):
        yy = y + i * (amp + 0.62); P = [Vector((x, yy)), Vector((x - first - 0.9 * i, yy))]; c = P[-1].x
        for k in range(teeth[i % len(teeth)]): P += [Vector((c, yy + amp)), Vector((c - per / 2, yy + amp)), Vector((c - per / 2, yy)), Vector((c - per, yy))]; c -= per
        P.append(Vector((c - run - 1.2 * (n - i), yy))); P += legs(P[-1], tail)[1:]; trace(P, w, clear=0.17, lead=1.2, end=2)
def pour(x0, x1, y0, y1, cut=1.5):
    """a copper plane under the mask"""
    out = [(x0 + cut, y0), (x1 - cut, y0), (x1, y0 + cut), (x1, y1 - cut), (x1 - cut, y1), (x0 + cut, y1), (x0, y1 - cut), (x0, y0 + cut)]; ins = [(x + (0.12 if x < (x0 + x1) / 2 else -0.12), y + (0.12 if y < (y0 + y1) / 2 else -0.12)) for x, y in out]
    kt.add([(*p, -0.002) for p in out] + [(*p, TH * 0.9) for p in ins], [(i, (i + 1) % 8, (i + 1) % 8 + 8, i + 8) for i in range(8)] + [tuple(range(8, 16))], TRACE)
def pad(cx, cy, sx, sy, mat=None, z=0.0, h=0.05, k=None):
    (k or kt).box(cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, z - 0.01, z + h, TIN if mat is None else mat, c=0.03)
def silk(P, w=0.13):
    P = [Vector((*p, 0)) for p in P]
    for a, b in zip(P, P[1:]): d = (b - a).normalized() * w / 2; n = Vector((-d.y, d.x, 0)); kt.add([v + Vector((0, 0, 0.012)) for v in (a - d - n, b + d - n, b + d + n, a - d + n)], [(0, 1, 2, 3)], SILK)

# ── more parts ───────────────────────────────────────────────────────────────
SIZE = {"0805": (2.0, 1.25, 1.2, MLCC), "0603": (1.6, 0.8, 0.8, MLCC), "0402": (1.0, 0.5, 0.5, MLCC), "t0603": (1.6, 0.8, 0.75, TAN), "r0603": (1.6, 0.8, 0.45, RESIST), "r0402": (1.0, 0.5, 0.35, RESIST)}
def small(kind, x, y, up=False, k=None, z=0.0, force=False, r=rb):
    """a chip part with its two pads and solder; up: it lies along y"""
    L_, W_, H_, body = SIZE[kind]; a, b = L_ / 2 + 0.55, W_ / 2 + 0.2
    if up: a, b = b, a
    if k is None:
        if not force and not room(x - a, x + a, y - b, y + b): return False
        claim(x - a, x + a, y - b, y + b); FLUX.append((x, y, max(a, b)))
    t = k or kb; o = (H90 if up else 0.0); S = t.T.copy()
    for sd in (-1, 1): d = sd * L_ * 0.56; pad(x + (0 if up else d), y + (d if up else 0), *((W_ * 1.15, L_ * 0.52) if up else (L_ * 0.52, W_ * 1.15)), z=z, h=0.03, k=k)
    t.at(x + r.uniform(-0.05, 0.05), y + r.uniform(-0.05, 0.05), z + 0.02, o + r.uniform(-0.05, 0.05), (r.uniform(-0.015, 0.015), r.uniform(-0.015, 0.015))); chip2(t, L_, W_, H_, body, r=r); t.T = S; return True
def row(kind, x, y, n, step, up=False, along='x', skip=()):
    for i in range(n):
        if i not in skip: small(kind, x + (i * step if along == 'x' else 0), y + (i * step if along == 'y' else 0), up)
def qfn(x, y, s=5.0, h=0.85, pitch=0.5, r=rb):
    """a flat no-lead package: solder climbs the small tinned flanks in its sides"""
    e = s / 2; claim(x - e - 0.7, x + e + 0.7, y - e - 0.7, y + e + 0.7); FLUX.append((x, y, e + 0.8)); kb.at(x, y, 0.03, r.uniform(-0.012, 0.012)); kb.cbox(s, s, h, EPOXY, c=0.05); n = int((s - 0.9) / pitch) + 1
    for q in range(4):
        S = kb.T.copy(); kb.T = S @ Matrix.Rotation(q * H90, 4, 'Z')
        for i in range(n):
            u = (i - (n - 1) / 2) * pitch; kb.box(u - 0.13, u + 0.13, -e - 0.015, -e + 0.1, 0.0, 0.26, TIN, c=0.02); g = r.uniform(0.8, 1.15)
            kb.add([(u - 0.13, -e, 0.24 * g), (u + 0.13, -e, 0.24 * g), (u - 0.15, -e - 0.16, 0.09), (u + 0.15, -e - 0.16, 0.09), (u - 0.15, -e - 0.42, 0.0), (u + 0.15, -e - 0.42, 0.0)], [(0, 1, 3, 2), (2, 3, 5, 4)], TIN, smooth=True)
        kb.T = S
    marks(kb, s * 0.6, s * 0.42, h + 0.004, [1.0, 0.65, 0.85], r=r); kb.add([(-e + 0.6 + 0.2 * math.cos(a), e - 0.6 + 0.2 * math.sin(a), h + 0.004) for a in [2 * math.pi * i / 14 for i in range(14)]], [tuple(range(14))], MARK); kb.at()
def leaded(x, y, sx, sy, rot=0.0, h=1.1, pitch=0.65, sides=2):
    a, b = (sx, sy) if abs(math.cos(rot)) > 0.7 else (sy, sx); g = 1.5; claim(x - a / 2 - g, x + a / 2 + g, y - b / 2 - g, y + b / 2 + g); FLUX.append((x, y, min(a, b) / 2 + 1.2)); kb.at(x, y, 0.02, rot + rb.uniform(-0.01, 0.01)); ic(kb, sx, sy, h, pitch=pitch, sides=sides); kb.at()
def bga(x, y, sx, sy, h=0.75):
    claim(x - sx / 2 - 0.5, x + sx / 2 + 0.5, y - sy / 2 - 0.5, y + sy / 2 + 0.5); kb.at(x, y, 0.0, rb.uniform(-0.006, 0.006)); kb.cbox(sx, sy, 0.26, SUBM, c=0.02, z=0.32); kb.cbox(sx - 0.2, sy - 0.2, h, EPOXY, c=0.09, z=0.57); marks(kb, sx * 0.6, sy * 0.34, 0.575 + h, [1.0, 0.6, 0.8], r=rb)
    kb.add([(-sx / 2 + 0.9 + 0.3 * math.cos(a), -sy / 2 + 0.9 + 0.3 * math.sin(a), 0.575 + h) for a in [2 * math.pi * i / 16 for i in range(16)]], [tuple(range(16))], MARK)
    S = kb.T.copy()
    for ex, ey, n in [(0, -sy / 2 + 0.55, int(sx / 0.8) - 1), (-sx / 2 + 0.55, 0, int(sy / 0.8) - 1)]:
        for i in range(n): u = (i - (n - 1) / 2) * 0.8; kb.T = S @ Matrix.Translation((u if ex == 0 else ex, u if ey == 0 else ey, 0)); kb.lathe([(0.0, 0.17), (0.09, 0.24), (0.17, 0.26), (0.25, 0.24), (0.34, 0.17)], BALL, seg=10, cap=False)
    kb.at()
def coil(x, y, d=5.8, h=3.6):
    """an open power inductor: ferrite drum, wound with varnished copper wire, on a base with two tinned straps"""
    claim(x - d / 2 - 0.8, x + d / 2 + 0.8, y - d / 2 - 0.5, y + d / 2 + 0.5); FLUX.append((x, y, d / 2 + 0.7)); kb.at(x, y, 0.0, rb.uniform(-0.03, 0.03)); q = d / 2
    kb.lathe([(0.25, q * 0.9), (0.35, q), (0.75, q), (0.85, q * 0.95), (0.86, q * 0.6)], FERRITE, seg=44, cap=False); kb.lathe([(h - 0.75, q * 0.6), (h - 0.72, q * 0.93), (h - 0.62, q), (h - 0.12, q), (h, q * 0.95), (h + 0.001, q * 0.3)], FERRITE, seg=44)
    n = 6; z0, z1 = 0.90, h - 0.78; dz = (z1 - z0) / n; w = dz * 0.5; prof = []
    for i in range(n): prof += [(z0 + dz * (i + 0.5) - w * math.cos(a), q * 0.80 + w * math.sin(a)) for a in [math.pi * j / 6 for j in range(7)]]
    kb.lathe(prof, WIRE, seg=44, cap=False)
    for sd in (-1, 1): kb.box(*sorted((sd * (q - 0.9), sd * (q + 0.25))), -1.1, 1.1, 0.03, 0.32, TIN, c=0.06); pad(x + sd * (q + 0.05), y, 1.5, 2.8)
    kb.at()
def crystal(x, y, rot=0.0):
    """a quartz crystal: seam-welded nickel lid on a ceramic boat"""
    a, b = (5.0, 3.2) if abs(math.cos(rot)) > 0.7 else (3.2, 5.0); claim(x - a / 2 - 0.5, x + a / 2 + 0.5, y - b / 2 - 0.5, y + b / 2 + 0.5); FLUX.append((x, y, 2.6)); kb.at(x, y, 0.03, rot + rb.uniform(-0.015, 0.015))
    kb.cbox(5.0, 3.2, 0.75, CERAM, c=0.06); kb.cbox(4.55, 2.75, 0.10, LID, c=0.03, z=0.75); kb.cbox(4.15, 2.35, 0.14, LID, c=0.06, z=0.83)
    for sx in (-1, 1):
        for sy in (-1, 1): kb.cbox(1.1, 0.9, 0.12, TIN, c=0.03, x=sx * 2.1, y=sy * 1.25, z=-0.02)
    kb.at()

# ── the chip ─────────────────────────────────────────────────────────────────
HS, ZB, DX, DY = 14.0, 0.42, 6.6, 5.6                             # half the package, its stand-off, half the die
def loop_ring(out, inn, mat, k, seg_smooth=True):
    n = len(out); k.add(list(out) + list(inn), [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat, smooth=seg_smooth)
def rrect(hx, hy, r, z, wob=0.0, n=26, seed=1.0):
    """points round a rounded rectangle, n per side, with an uneven outline"""
    P = []
    for cx, cy, a0, ln, dx, dy in ((hx, -hy, -90, hy, 0, 1), (hx, hy, 0, hx, -1, 0), (-hx, hy, 90, hy, 0, -1), (-hx, -hy, 180, hx, 1, 0)):
        for i in range(6): a = math.radians(a0 + 90 * i / 5); P.append((cx - math.copysign(r, cx) + r * math.cos(a), cy - math.copysign(r, cy) + r * math.sin(a)))
        x, y = P[-1]
        for i in range(1, n): t = i / n; P.append((x + dx * (2 * ln - 2 * r) * t, y + dy * (2 * ln - 2 * r) * t))
    out = []
    for i, (x, y) in enumerate(P):
        t = 2 * math.pi * i / len(P); g = wob * (0.5 * math.sin(3 * t + seed) + 0.35 * math.sin(7 * t + 2 * seed) + 0.25 * math.sin(13 * t + seed * 3)); l = math.hypot(x, y); out.append((x + x / l * g, y + y / l * g, z))
    return out
def chip():
    k = Kit(); r = random.Random(23); z0, z1, z2 = ZB, ZB + 0.78, ZB + 1.18; claim(-HS - 0.4, HS + 0.4, -HS - 0.4, HS + 0.4); FLUX.append((0, 0, HS + 0.6))
    k.box(-HS, HS, -HS, HS, z0, z1, CORE, c=0.03); k.box(-HS + 0.30, HS - 0.30, -HS + 0.30, HS - 0.30, z1 - 0.02, z2, SUBM, c=0.05, edge=SUBM)
    n = 33; p = 0.80                                              # solder balls, the outer two rows
    for i in range(n):
        for j in range(n):
            if min(i, j, n - 1 - i, n - 1 - j) > 1 or (i > 1 and j > 1): continue
            k.at((i - (n - 1) / 2) * p, (j - (n - 1) / 2) * p, 0.0); k.lathe([(0.0, 0.20), (0.08, 0.26), (0.2, 0.295), (0.32, 0.27), (ZB + 0.01, 0.21)], BALL, seg=12, cap=False)
    k.at(); zt = z2
    # the substrate's own fine lines, fanning out from the die
    for sd in range(4):
        ax = sd % 2; hd, hw = (DX, DY) if ax == 0 else (DY, DX); s = 1 if sd < 2 else -1
        for i in range(24):
            u = (i - 11.5) * (2 * hw - 1.0) / 23; v = u * 1.0; t0 = hd + 1.0; t1 = HS - 1.15 - 0.55 * (i % 3); b = math.copysign(min(abs(u) * 0.75, 3.6), u); m0 = t0 + 1.1 + (3.6 - abs(b)) * 0.45; P = [(t0, u), (m0, u), (m0 + abs(b), u + b), (max(t1, m0 + abs(b) + 0.4), u + b)]
            Pw = [((s * a, s * c) if ax == 0 else (-s * c, s * a)) for a, c in P]; strip([(q.x, q.y) for q in fillet(Pw, 0.35)], 0.15, z=zt, h=0.035, mat=SUBT, sk=0.05); kt.at(*Pw[-1], zt); kt.lathe([(-0.002, 0.24), (0.03, 0.19), (0.034, 0.10), (0.018, 0.03)], SUBT, seg=12); kt.at()
    # capacitors round the die, in the groups a designer would draw
    for sy in (-1, 1):
        for i in range(11):
            if i in ((3, 7) if sy < 0 else (5,)): continue
            small("0402", -6.0 + 1.2 * i, sy * (DY + 2.75), True, k=k, z=zt, r=r)
        for i in range(7):
            if sy < 0 or i != 3: small("0603", -9.9 + 3.3 * i, sy * (HS - 1.75), k=k, z=zt, r=r)
    for sx in (-1, 1):
        for i in range(9):
            if i in ((4,) if sx < 0 else (2, 6)): continue
            small("0402", sx * (DX + 2.6), -4.8 + 1.2 * i, False, k=k, z=zt, r=r)
        for i in range(5): small("0402", sx * (HS - 1.7), -7.2 + 3.6 * i, True, k=k, z=zt, r=r)
    for x, y in ((-HS + 1.6, -HS + 1.6), (HS - 1.6, HS - 1.6), (HS - 1.6, -HS + 1.6)): kt.at(x, y, zt); kt.lathe([(-0.002, 0.42), (0.02, 0.40), (0.021, 0.02)], TIN, seg=20); kt.at()     # alignment dots
    # underfill: a dark resin that crept out from under the die and climbs its side
    zd = zt + 0.80; prof = [(1.05, 0.0, 0.26), (0.72, 0.035, 0.17), (0.45, 0.13, 0.10), (0.24, 0.28, 0.05), (0.09, 0.47, 0.02), (0.0, 0.60, 0.0)]
    rings = [rrect(DX + a, DY + a, 0.12 + a * 0.9, zt + b - 0.004, wob=w) for a, b, w in prof]
    for a, b in zip(rings, rings[1:]): loop_ring(a, b, FILL, k)
    # the die: sawn silicon, a fine chipped arris, a ground back
    N = 90; g = random.Random(4); e0 = rrect(DX, DY, 0.04, zt + 0.02, n=N); e1 = [(x, y, zd - 0.045 - 0.03 * g.random() ** 4) for x, y, z in e0]
    def inset(P, d, z): return [(x - math.copysign(min(d(i), abs(x)), x), y - math.copysign(min(d(i), abs(y)), y), z) for i, (x, y, _) in enumerate(P)]
    ch = [0.035 + 0.05 * g.random() ** 5 for _ in e0]; e2 = inset(e0, lambda i: ch[i], zd)
    loop_ring(e0, e1, DIE, k, False); loop_ring(e1, e2, DIE, k, False); k.add(e2, [tuple(range(len(e2)))], DIE)
    for y, groups in ((-1.0, (4, 2, 4)), (-2.7, (3, 4))):              # laser marks: plain upright strokes in groups, one weight, one pitch
        x = -4.6
        for n in groups:
            for _ in range(n): k.add([(x, y, zd + 0.002), (x + 0.15, y, zd + 0.002), (x + 0.15, y + 0.95, zd + 0.002), (x, y + 0.95, zd + 0.002)], [(0, 1, 2, 3)], MARK); x += 0.62
            x += 0.70
    a = [(5.3, -4.5), (5.9, -4.5), (5.9, -3.9)]; k.add([(x, y, zd + 0.002) for x, y in a], [(0, 1, 2)], MARK)
    return k.obj("chip")
chip()
for s in (-1, 1): silk([(s * 15.1, -12.6), (s * 15.1, -15.1), (s * 12.6, -15.1)], 0.16); silk([(s * 15.1, 12.6), (s * 15.1, 15.1), (s * 12.6, 15.1)], 0.16)

# ── the layout round it ──────────────────────────────────────────────────────
# gold: one row of open pads, a probe connector's landing, in front of the chip; one trace to each
GN, GP, GX, GY = 13, 1.6, 2.2, -24.6
for i in range(GN):
    x = GX + (i - (GN - 1) / 2) * GP; NET[0] += 1; me = NET[0]; claim(x - 0.62, x + 0.62, GY - 1.45, GY + 1.45); OCC[cells(x - 0.62, x + 0.62, GY - 1.45, GY + 1.45)] = me
    kt.box(x - 0.52, x + 0.52, GY - 1.35, GY + 1.35, -0.01, 0.075, GOLD, c=0.035); xs = GX + (i - (GN - 1) / 2) * 0.80; o = abs(x - xs); yt = -15.6 - (4.8 - o) * 0.45
    trace([(xs, -HS + 0.3), (xs, yt), (x, yt - o), (x, GY + 1.3)] if o > 0.05 else [(xs, -HS + 0.3), (x, GY + 1.3)], 0.30, lead=1.35, end=False, me=me)
    trace([(x, GY - 1.3), (x, GY - 4.0 - 0.9 * (i % 3)), (x - 3.0, GY - 7.0 - 0.9 * (i % 3)), (x - 3.0, GY - 17 - 1.1 * (i % 4))], 0.30, lead=0.3, end=2, me=me)
silk([(GX - 11.0, GY + 1.9), (GX - 11.4, GY + 1.9), (GX - 11.4, GY - 1.9), (GX - 11.0, GY - 1.9)], 0.15); silk([(GX + 11.0, GY + 1.9), (GX + 11.4, GY + 1.9), (GX + 11.4, GY - 1.9), (GX + 11.0, GY - 1.9)], 0.15)
# decoupling along the chip's sides, with gaps where the traces leave
row("0402", -13.0, -16.6, 4, 1.5, True); row("0603", 11.7, -16.9, 2, 1.9, True)
row("0402", -16.6, 10.0, 3, 1.5, False, 'y'); row("0603", -17.1, -3.2, 2, 1.9, False, 'y')
row("0603", 17.1, -11.0, 5, 1.9, False, 'y'); row("0402", 16.8, 4.0, 6, 1.5, False, 'y'); row("0603", -10.0, 17.1, 5, 1.9, True); row("0402", 3.0, 16.8, 6, 1.5, True)
# a supply block at the right: controller, coil, its capacitors
coil(22.6, -18.6); qfn(20.6, -27.6); row("0805", 25.9, -26.2, 3, 2.3, True); row("0402", 18.0, -32.6, 5, 1.4, True); row("r0402", 25.6, -30.6, 4, 1.4, True); row("r0603", 21.6, -12.4, 3, 1.9, True); row("0603", 28.4, -19.6, 3, 1.9, False, 'y')
qfn(-35.5, -5.5, 4.0); row("0402", -39.6, -7.2, 3, 1.4, False, 'y'); row("r0402", -37.3, -1.6, 4, 1.4, True); row("0603", -35.0, -10.2, 2, 1.9, True)
crystal(-24.5, 19.0); small("0402", -29.2, 18.2, True); small("0402", -29.2, 20.4, True)
# memory packages behind and at the right, then the supply for the chip: chokes, cans
bga(29.0, 9.0, 11.0, 14.0); bga(-8.5, 28.5, 14.0, 11.0); bga(9.0, 28.5, 14.0, 11.0); bga(29.0, 27.5, 11.0, 14.0)
row("0402", 22.0, 17.6, 5, 1.6, True); row("0402", -15.0, 36.0, 9, 1.6, True); row("0402", 3.0, 36.0, 9, 1.6, True); row("0603", 37.0, 3.0, 6, 2.0, False, 'y')
leaded(-32.0, 29.0, 9.0, 5.0, 0.0); row("0603", -36.0, 35.0, 5, 2.0, True)
def choke_at(x, y, s=10.0, h=5.4): claim(x - s / 2 - 1.2, x + s / 2 + 1.2, y - s / 2 - 0.5, y + s / 2 + 0.5); kb.at(x, y, 0, rb.uniform(-0.012, 0.012)); choke(kb, s, h, r=rb); kb.at()
def can_at(x, y, d=6.3, h=7.7): claim(x - d / 2 - 0.6, x + d / 2 + 0.6, y - d / 2 - 0.6, y + d / 2 + 0.6); kb.at(x, y, 0, rb.uniform(-3, 3)); can(kb, d, h, r=rb); kb.at()
choke_at(26.0, 48.0); choke_at(39.5, 48.0); choke_at(60.0, 40.0, 7.0, 4.0); choke_at(60.0, 50.0, 7.0, 4.0)
can_at(49.5, 45.0); can_at(49.5, 53.0); can_at(17.0, 47.0, 8.0, 10.5); can_at(-44.0, 45.0, 6.3, 7.7); can_at(-36.0, 45.0, 6.3, 7.7); can_at(72.0, 34.0, 8.0, 10.5)
leaded(-22.0, 45.5, 9.8, 6.4); leaded(0.0, 45.5, 9.8, 6.4); row("0805", -11.0, 45.5, 3, 2.4, True); row("0603", 24.0, 57.5, 8, 2.0, True)
leaded(51.0, -4.0, 9.8, 6.4, H90); leaded(49.0, 16.0, 7.0, 7.0, 0.0, sides=4, pitch=0.5); row("0603", 57.5, 10, 5, 2.0, False, 'y')
# traces: the lens looks along the 45 degree ones, so the lamp crosses them one by one
bundle((-HS + 0.3, -8.6), [(180, 5.2), (225, 17.5)], 7, pitch=0.95, w=0.32, stagger=1.7)
serpentine(-HS + 0.3, 1.6, 4, (9, 8, 10, 7), tail=[(225, 14), (180, 30)])
bundle((-9.8, -HS + 0.3), [(270, 6.0), (225, 11)], 4, pitch=0.95, w=0.32, stagger=1.5)
bundle((HS - 0.3, 9.0), [(0, 9.0)], 9); bundle((HS - 0.3, -4.0), [(0, 12), (45, 8), (0, 14)], 6); bundle((-7.0, HS - 0.3), [(90, 10)], 9); bundle((8.0, HS - 0.3), [(90, 10)], 9)
bundle((-HS + 0.3, 11.5), [(180, 6), (135, 16), (90, 20)], 5)
bundle((-52, 34), [(270, 22), (225, 20), (270, 40)], 8); bundle((-46, 12), [(180, 40)], 6)
bundle((12.0, -33.5), [(270, 6), (315, 12), (270, 20)], 7); bundle((36.0, -34.0), [(270, 5), (225, 30)], 6); bundle((40, -14), [(0, 6), (315, 14), (0, 30)], 6); bundle((37, 20), [(0, 6), (45, 12), (0, 30)], 7)
bundle((-20.5, 24.5), [(180, 8), (225, 20), (180, 30)], 5); bundle((-58, -6), [(0, 8), (315, 30), (270, 20)], 8); bundle((-30, -24), [(270, 10), (315, 16), (270, 20)], 4, pitch=1.0, w=0.32); bundle((-44, 26), [(270, 8), (225, 30)], 7)
bundle((4.0, -44.0), [(0, 14), (45, 6), (0, 20)], 6); bundle((-47, 4), [(270, 8), (225, 20)], 5); bundle((45, -20), [(270, 6), (315, 12), (270, 16)], 5)
for x0, x1, y0, y1 in ((-46, 70, 42, 58), (40, 60, -36, -28)): pour(x0, x1, y0, y1)
# the rest of the board: rows of like parts on a half-millimetre grid, then vias in lines
for _ in range(420):
    x, y = round(rb.uniform(-75, 90) * 2) / 2, round(rb.uniform(-52, 42) * 2) / 2; kd = rb.choice(["0402", "0402", "r0402", "0603", "r0603", "t0603", "0805"]); n = rb.choice([1, 2, 2, 3, 4, 5]); up = rb.random() < 0.6; al = 'x' if up else 'y'; s = SIZE[kd][1] + 0.85; L_ = SIZE[kd][0] + 1.4
    w, h = ((n - 1) * s + SIZE[kd][1] + 1.0, L_) if up else (L_, (n - 1) * s + SIZE[kd][1] + 1.0); ax, ay = (x + (n - 1) * s / 2, y) if up else (x, y + (n - 1) * s / 2)
    if ax * math.sin(0.58) + ay * math.cos(0.58) > -30 and room(ax - w / 2 - 0.6, ax + w / 2 + 0.6, ay - h / 2 - 0.6, ay + h / 2 + 0.6):
        row(kd, x, y, n, s, up, al)
        for i in range(n):                                       # short tails from its pads to vias
            if rb.random() < 0.75: sd = rb.choice((-1, 1)); px, py = (x + (i * s if up else 0), y + (0 if up else i * s)); d = SIZE[kd][0] * 0.8; q = Vector((px + (0 if up else sd * d), py + (sd * d if up else 0))); v = Vector((0, sd)) if up else Vector((sd, 0)); trace([q, q + v * rb.uniform(1.2, 3.0)], 0.26, lead=0.55, end=2)
for _ in range(1100):
    x, y = round(rb.uniform(-80, 90)), round(rb.uniform(-60, 42)); n = rb.choice([1, 2, 3, 4, 6]); dx, dy = rb.choice([(1.1, 0), (0, 1.1), (0.8, 0.8)])
    for i in range(n):
        if free(x + dx * i, y + dy * i, 0.55): via(x + dx * i, y + dy * i, 0.25, tented=rb.random() < (0.72 if y > -16 else 0.95))
for _ in range(160):                                             # test pads
    x, y = round(rb.uniform(-60, 70)), round(rb.uniform(-50, 42))
    if y > -18 and free(x, y, 0.9): kt.at(x, y); kt.lathe([(-0.002, 0.52), (0.04, 0.50), (0.05, 0.45), (0.05, 0.02)], TIN, seg=20); kt.at(); take(x, y, 0.8, 1)
kt.box(X0, X1, Y0, Y1, -1.6, 0.0, MASK, c=0.0001)
relief = kt.obj("board"); parts = kb.obj("parts")

# ── tall parts behind ────────────────────────────────────────────────────────
def sink(name, x0, x1, y0, y1, z0, h, n):
    k = Kit(); k.box(x0, x1, y0, y1, z0, z0 + 2.8, FERRITE, c=0.4); p = (x1 - x0) / n
    for i in range(n): x = x0 + p * (i + 0.5); k.box(x - 0.55, x + 0.55, y0 + 0.6, y1 - 0.6, z0 + 2.7, z0 + h, FIN, c=0.2)
    for x in (x0 + 4, x1 - 4): k.at(x, y0 - 2.6); k.lathe([(0.0, 2.2), (0.8, 2.2), (0.9, 1.3), (z0 + 1.0, 1.3), (z0 + 1.1, 2.4), (z0 + 2.2, 2.4), (z0 + 2.8, 1.6), (z0 + 2.81, 0.1)], FERRITE, seg=20); k.at()
    return k.obj(name)
sink("heat_sink", -66.0, 14.0, 60.0, 100.0, 2.0, 26.0, 18)
k = Kit()                                                        # a board connector: two housings, slotted walls, solder tails
for j, y in enumerate((86.0, 98.0)):
    k.box(24.0, 92.0, y - 4.2, y + 4.2, 0.4, 13.0, PLAST, c=0.5); k.box(26.0, 90.0, y - 1.6, y + 1.6, 12.9, 13.3, HOLE, c=0.05)
    for i in range(22): x = 26.5 + 3.0 * i; k.box(x - 0.7, x + 0.7, y - 4.8, y - 4.1, 1.5, 12.4, PLAST, c=0.2); k.box(x - 0.35, x + 0.35, y - 6.2, y - 4.0, 0.03, 0.4, TIN, c=0.08)
k.obj("connector")

# ── materials of this scene ──────────────────────────────────────────────────
def flux_map():
    """a stain map of the board: R faint flux residue round the solder, G dust that gathers against the parts"""
    s = 6; w, h = int((X1 - X0) * s), int((Y1 - Y0) * s); im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im); g = random.Random(77)
    for x, y, r in FLUX:
        for _ in range(3): a, b, q = x + g.uniform(-0.5, 0.5) * r, y + g.uniform(-0.5, 0.5) * r, r * g.uniform(0.7, 1.25); d.ellipse([(a - q - X0) * s, (Y1 - b - q) * s, (a + q - X0) * s, (Y1 - b + q) * s], fill=g.randint(110, 255))
    a = im.filter(ImageFilter.GaussianBlur(2.2)); b = im.filter(ImageFilter.GaussianBlur(9)); p = os.path.join(TEX, "residue.png"); Image.merge("RGB", (a, b, b)).save(p); return p
RES = flux_map()
def mask_mat(name, col, rough, res=True, spec=0.5):
    """matt solder mask: a patchy sheen, a shallow orange peel, flux residue that is a little darker and smoother, dust"""
    m, N, L, b = new_mat(name); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; big = noise(N, L, P, 120.0, 3.0, 0.6); b.inputs["Specular IOR Level"].default_value = spec
    ro = rng(N, L, big, 0.32, 0.70, rough - 0.05, rough + 0.07); c = lin(col); du = dust_on(N, L, P, G, 0.50)
    if res:
        mp = N.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (-X0 / (X1 - X0), -Y0 / (Y1 - Y0), 0); mp.inputs["Scale"].default_value = (1000 / (X1 - X0), 1000 / (Y1 - Y0), 1); L.new(P, mp.inputs[0])
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(RES); t.image.colorspace_settings.name = 'Non-Color'; t.extension = 'EXTEND'; L.new(mp.outputs[0], t.inputs[0]); s = N.new("ShaderNodeSeparateColor"); L.new(t.outputs[0], s.inputs[0])
        fx = mth(N, L, 'MULTIPLY', s.outputs[0], rng(N, L, noise(N, L, P, 420.0, 3.0, 0.6), 0.42, 0.60, 0.0, 1.0)); ro = mth(N, L, 'SUBTRACT', ro, mth(N, L, 'MULTIPLY', fx, 0.09)); c = mix(N, L, mth(N, L, 'MULTIPLY', fx, 0.40), c, lin("#3a2f20")); du = mth(N, L, 'MULTIPLY', du, rng(N, L, s.outputs[1], 0.0, 0.7, 0.6, 1.5))
    L.new(ro, b.inputs["Roughness"]); L.new(mix(N, L, du, c, lin("#8d8982")), b.inputs["Base Color"]); bump(N, L, b, noise(N, L, P, 900.0, 2.0), 0.000004, 0.4); return m
def die_mat():
    """the ground back of the silicon: a grey mirror gone dull, faint grinding arcs, a wiped haze"""
    m, N, L, b = new_mat("silicon"); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Metallic"].default_value = 0.85
    w = N.new("ShaderNodeTexWave"); w.wave_type = 'RINGS'; w.rings_direction = 'Z'; w.inputs["Scale"].default_value = 420.0; w.inputs["Distortion"].default_value = 0.6; mp = N.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (0.045, 0.030, 0); L.new(P, mp.inputs[0]); L.new(mp.outputs[0], w.inputs["Vector"])
    big = noise(N, L, P, 190.0, 3.0, 0.55); L.new(mth(N, L, 'ADD', rng(N, L, big, 0.34, 0.68, 0.25, 0.36), mth(N, L, 'MULTIPLY', w.outputs["Fac"], 0.012)), b.inputs["Roughness"])
    L.new(mix(N, L, dust_on(N, L, P, G, 0.35), mix(N, L, rng(N, L, big, 0.35, 0.7, 0.0, 0.35), lin("#6d747c"), lin("#565b61")), lin("#8d8982")), b.inputs["Base Color"]); return m
def core_mat():
    """the sawn side of the package: glass cloth and resin in layers, thin copper between"""
    m, N, L, b = new_mat("core"); P = N.new("ShaderNodeTexCoord").outputs["Object"]; s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); w = mth(N, L, 'SINE', mth(N, L, 'MULTIPLY', s.outputs[2], 2 * math.pi / 0.00020)); g = noise(N, L, P, 2600.0, 3.0, 0.7)
    c = mix(N, L, rng(N, L, w, 0.35, 0.9, 0.0, 0.75), lin("#37352a"), lin("#17130d")); L.new(mix(N, L, rng(N, L, g, 0.4, 0.7, 0.0, 0.5), c, lin("#4a4738")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6; bump(N, L, b, g, 0.00002, 0.6); return m
def pad_gold():
    """immersion gold over nickel on a flat pad: satin, one even tone"""
    m, N, L, b = new_mat("pad_gold"); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Metallic"].default_value = 1.0; b.inputs["Base Color"].default_value = lin("#cda43a"); g = noise(N, L, P, 1700.0, 2.0, 0.6); L.new(rng(N, L, g, 0.3, 0.7, 0.46, 0.52), b.inputs["Roughness"]); bump(N, L, b, g, 0.000003, 0.4); return m
MAKE = dict(MASK=lambda: mask_mat("solder_mask", "#081012", 0.46, spec=0.16), TRACE=lambda: mask_mat("mask_over_copper", "#20312f", 0.38, spec=0.55), SUBM=lambda: mask_mat("package_mask", "#0a1315", 0.42, res=False, spec=0.25), SUBT=lambda: mask_mat("package_lines", "#1c302f", 0.38, res=False),
    FR4=fr4_mat, CORE=core_mat, GOLD=pad_gold, DIE=die_mat, FILL=lambda: coat("underfill", "#0b0d10", 0.30, grain=0, dust=0.12, var=0.05),
    PLAST=lambda: coat("connector_plastic", "#14171a", 0.44), TIN=lambda: metal("solder", "#979794", 0.46, scale=1100.0, bmp=0.00001, var=0.05), BALL=lambda: metal("solder_ball", "#8b8b88", 0.45, scale=900.0, var=0.04),
    MLCC=lambda: coat("ceramic", "#5a493b", 0.46, dust=0.2), TAN=lambda: coat("ceramic_grey", "#4a4a48", 0.44, dust=0.2), RESIST=lambda: coat("resistor", "#121314", 0.38, dust=0.2), EPOXY=lambda: coat("epoxy", "#17181a", 0.48), CERAM=lambda: coat("alumina", "#3b3833", 0.5, dust=0.2),
    ALUCAN=lambda: metal("can_aluminium", "#7c7d7e", 0.44, stretch=(1, 1, 0.1)), FERRITE=lambda: coat("iron_powder", "#33353a", 0.50, grain=0.00002, gscale=3200.0, metal=0.3), WIRE=lambda: metal("varnished_copper", "#4a2817", 0.46, var=0.04), LID=lambda: metal("nickel", "#8e8b84", 0.44, stretch=(0.05, 1, 1), scale=3000.0, var=0.05),
    FIN=lambda: metal("fin", "#5a6066", 0.45, stretch=(1, 0.08, 1), scale=2000.0), MARK=lambda: plain("laser_mark", "#62635f", 0.6), CANMARK=lambda: plain("can_print", "#1c2a33", 0.5), HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1), SILK=lambda: plain("silkscreen", "#77766f", 0.6))
MATS = [MAKE[n]() for n in NAMES]
for me, idx in LATE:
    used = sorted(set(idx)); re = {v: i for i, v in enumerate(used)}
    for v in used: me.materials.append(MATS[v])
    me.polygons.foreach_set("material_index", [re[i] for i in idx]); me.update()

# ── camera ───────────────────────────────────────────────────────────────────
PSI, EL, DIST = math.radians(33), math.radians(15.5), 198.0         # PSI: between the line of sight and the chip's side
AIM, FOCUS = Vector((1.6, 4.8, 1.0)), Vector((-5.5, -7.5, 1.8))
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = 90; cam.dof.aperture_fstop = 13.0
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; ps = PSI + math.radians(1.6) * math.sin(ph + 0.6); el = EL + math.radians(0.5) * math.cos(ph); di = DIST - 7.0 * (0.5 - 0.5 * math.cos(ph))
    loc = AIM + di * Vector((-math.sin(ps) * math.cos(el), -math.cos(ps) * math.cos(el), math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM
VD, VR = Vector((math.sin(PSI), math.cos(PSI), 0)), Vector((math.cos(PSI), -math.sin(PSI), 0))      # away from the lens; to the right in the picture

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM; o.visible_camera = False
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
LAMP_W = 0.082                                                    # a line lamp: a 72 mm bar that lies along the view, low, a little left of the strip it lights
LOFF, LAIM = VR * -33 + VD * 12 + Vector((0, 0, 23)), VR * 6 + VD * -4
lamp = area("inspection_lamp", (1.0, 0.77, 0.52), LAMP_W, 72, LOFF, LAIM, sy=9, spread=62)
area("key", (1.0, 0.86, 0.70), 0.09, 60, VR * -190 + VD * 60 + Vector((0, 0, 75)), (0, 0, 0), sy=40, spread=60)       # weak and warm, so that the board is never lost
area("fill", (0.58, 0.77, 1.0), 0.58, 160, VR * 170 + VD * 90 + Vector((0, 0, 170)), (10, 20, 0), sy=120)             # cool, from behind at the right
area("front", (0.80, 0.88, 1.0), 0.26, 160, VR * 60 - VD * 230 + Vector((0, 0, 40)), (0, 0, 0), sy=60)                # lifts the sides that face the lens
k = Kit(); D_, w = VD * 200, 260
k.add([D_ - VR * w + Vector((0, 0, -40)), D_ + VR * w + Vector((0, 0, -40)), D_ + VR * w + Vector((0, 0, 200)), D_ - VR * w + Vector((0, 0, 200))], [(0, 1, 2, 3)], PLAST); k.obj("back_wall"); LATE.pop()[0].materials.append(plain("wall", "#23282c", 0.6, 0.2))
area("wall_lamp", (0.72, 0.85, 1.0), 0.8, 90, VD * 120 + VR * 30 + Vector((0, 0, 190)), VD * 200 + VR * 8 + Vector((0, 0, 55)), sy=60, spread=130)      # what the die mirrors when the lamp is away
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.0145, 0.017, 1.0)

if A.loop_only:
    a, b = lamp_at(1), lamp_at(NF + 1); print("lamp 301-1:", [round(q - p, 9) for p, q in zip(a, b)], "camera 301-1:", (cam_at(301)[0] - cam_at(1)[0]).length); print("wrap at", [(f, [round(v, 5) for v in lamp_at(f)]) for f in range(1, 301) if lamp_at(f)[1] < 0.001])
    print("faces", len(relief.data.polygons), len(parts.data.polygons), "nets", NET[0]); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; cam.dof.keyframe_insert("focus_distance", frame=f); co.keyframe_insert("rotation_euler", frame=f); co.keyframe_insert("location", frame=f)
    s, p = lamp_at(f); lamp.location = (LOFF + VR * s) * MM; lamp.data.energy = LAMP_W * p; lamp.keyframe_insert("location", frame=f); lamp.data.keyframe_insert("energy", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.055; cy.adaptive_min_samples = 0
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
