"""server-power-switch, Blender Cycles: the guarded brass toggle on the power unit at the back of a rack server.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Three things move, all pure functions of the frame number:
  - the cooling fan beside the switch, FAN_TURNS whole turns per loop at a constant speed (far under half a blade pitch per frame);
  - the pilot lamp's filament, which breathes twice per loop and is never dark;
  - the camera, a small closed ellipse keyed on every frame.
The switch never moves: it stands at I. Gold appears once: the brass lever.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check camera, fan and lamp at frames 1 and 301 and stop.

Authored in millimetres, built in metres. The unit's face is the plane y = 0 and faces negative y; x runs along it, z is up.
The switch's pivot is on x = z = 0. The lens looks towards positive x and y, so things that stick out of the face point right.
All shapes are built here from code; tex/face.png (scratches, engraving, grime of the face) is drawn on every run.
No logos, digits or letters: I and O are the ordinary on and off symbols, all other marks are plain strokes and dots.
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
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex"); os.makedirs(TEX, exist_ok=True)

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
def metal(name, col, rough, stretch=(1, 1, 1), scale=2500.0, var=0.08, bmp=0.000004, tarnish=None, tk=0.6, dust=0.10, own=False):
    """Metal: a directional grain in sheen and height, rubbed and tarnished patches."""
    m, N, L, b = new_mat(name); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"] if own else G.outputs["Position"]; b.inputs["Metallic"].default_value = 1.0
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
    def obj(s, name):
        me = bpy.data.meshes.new(name); V = np.asarray(s.v, np.float64); me.from_pydata((V * MM).tolist(), [], s.f)
        s.me = me; LATE.append((me, list(s.m))); me.polygons.foreach_set("use_smooth", s.sm)
        me.update(); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o

def worn(name, col, rough, bare="#a9a6a0", lo=0.42, hi=0.60, met=0.0, scale=95.0):
    """The rubbed edge of a coated part: bare metal shows through the paint in uneven runs."""
    m, N, L, b = new_mat(name); P = geo(N).outputs["Position"]; n = noise(N, L, P, scale, 5.0, 0.60); f = rng(N, L, n, lo, hi, 0.0, 1.0)
    L.new(mix(N, L, f, lin(col), lin(bare)), b.inputs["Base Color"]); L.new(rng(N, L, f, 0.0, 1.0, met, 1.0), b.inputs["Metallic"]); L.new(rng(N, L, f, 0.0, 1.0, rough, 0.30), b.inputs["Roughness"]); return m
def brushed(name, col, rough, stretch, own=False, smear=0.03):
    """Clean worn metal: one even tone, fine brushing along one axis; only the sheen carries a faint, wide smear."""
    m, N, L, b = new_mat(name); P = N.new("ShaderNodeTexCoord").outputs["Object"] if own else geo(N).outputs["Position"]; b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; L.new(P, mp.inputs[0]); g = noise(N, L, mp.outputs[0], 6000.0, 2.0, 0.55)
    c = lin(col); L.new(mix(N, L, rng(N, L, g, 0.3, 0.7, 0.0, 1.0), [v * 0.93 for v in c[:3]] + [1], c), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - 0.03, rough + 0.03), rng(N, L, noise(N, L, P, 60.0, 1.0), 0.35, 0.7, 0.0, smear)), b.inputs["Roughness"])
    bump(N, L, b, g, 0.000003, 0.5); return m
def strokes(k, a0, a1, zt, h, pitch, w, put, r, mat, gaps=0.16, dots=0.2):
    """One line of unreadable marks: plain upright strokes and dots, one weight, one baseline, one pitch."""
    a = a0
    while a + w <= a1:
        q = r.random()
        if q > gaps:
            t = zt - h; top = t + w if q < gaps + dots else zt
            k.add([put(a, t), put(a + w, t), put(a + w, top), put(a, top)], [(0, 1, 2, 3)], mat)
        a += pitch
def perf(k, xs, z0, z1, y, dx, p, rad, depth, mat):
    """Perforated plate: every round hole has a rolled lip and a real wall; neighbouring columns are staggered."""
    for c, x in enumerate(xs):
        z = z0 + (0.5 * p if c % 2 else 0.0)
        while z < z1:
            vs, fs = [], []; n = 16; sq = []
            for i in range(n):
                s_ = (i // 4 + 0) % 4; t = (i % 4) / 4 * 2 - 1; q = [(1, t), (-t, 1), (-1, -t), (t, -1)][s_]; sq.append((q[0] * dx / 2, q[1] * p / 2))
            an = [math.atan2(b / p, a / dx) for a, b in sq]
            for ring, yy in ((None, y), (rad + 0.22, y), (rad, y + 0.22), (rad, y + depth)):
                for i in range(n): a, b = sq[i] if ring is None else (ring * math.cos(an[i]), ring * math.sin(an[i])); vs.append((x + a, yy, z + b))
            for l in range(3):
                for i in range(n): a, b = l * n + i, l * n + (i + 1) % n; fs.append((a, b, b + n, a + n))
            k.add(vs, fs, mat); z += p
def screw(k, T, r=2.6, h=0.9, turn=0.3):
    """Pan head with a star socket; T maps the head's own frame (axis +z, sunk side at z = 0) into the part."""
    o = k.T.copy(); k.T = o @ T @ Matrix.Rotation(turn, 4, 'Z'); k.lathe([(0, r), (h * 0.55, r), (h * 0.9, r * 0.86), (h, r * 0.62)], SCREW, seg=32)
    st = [((r * (0.50 if i % 2 else 0.36)) * math.cos(math.pi * i / 6), (r * (0.50 if i % 2 else 0.36)) * math.sin(math.pi * i / 6), h + 0.02) for i in range(12)]; k.add(st, [tuple(range(12))], HOLE); k.T = o
def facing(x, y, z, d):                                            # frames for things that look to -x, -y or up
    return Matrix.Translation((x, y, z)) @ {'x': Matrix.Rotation(-math.pi / 2, 4, 'Y'), 'y': Matrix.Rotation(math.pi / 2, 4, 'X'), 'z': Matrix.Identity(4)}[d]

def rot_out(u0, u1, v0, v1, r, n=6):
    o = []
    for cx, cy, s_ in ((u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180), (u1 - r, v0 + r, 270)): o += [(cx + r * math.cos(math.radians(s_ + 90 * i / n)), cy + r * math.sin(math.radians(s_ + 90 * i / n))) for i in range(n + 1)]
    return o
# ── sizes ────────────────────────────────────────────────────────────────────
FX0, FX1, FZ0, FZ1 = -190.0, 139.0, -64.0, 45.5                    # the power unit's face
FAN, FANR, FAN_TURNS, BLADES = (91.0, 8.5), 33.0, 5, 7            # the fan's axis, throat radius, turns per loop, blades
INLET, LAMP, VENT = (57.0, -39.0), (35.0, 31.0), (-124.0, -44.0, -44.0, 30.0)
EARX, EART, LEVER_UP = 15.5, 3.0, math.radians(19)                 # half gap and thickness of the guard, the lever's throw
SWZ = 27.0                                                         # half height of the guard's foot

# ── the face's wear and engraving, drawn ─────────────────────────────────────
def face_art():
    """R bare metal (scratches, chips), G engraved and filled marks, B grime and hand polish. 16 px per mm."""
    q = 16; sz = (int((FX1 - FX0) * q), int((FZ1 - FZ0) * q)); im = [Image.new("L", sz, 0) for _ in range(3)]; d = [ImageDraw.Draw(i) for i in im]; r = random.Random(12)
    def p(x, z): return ((x - FX0) * q, (FZ1 - z) * q)
    def ln(pts, w, ch, v): d[ch].line([p(*a) for a in pts], fill=v, width=max(1, round(w * q)), joint="curve")
    for _ in range(150):                                           # fine hairlines, mostly near the switch
        x, z = (r.gauss(4, 26), r.gauss(0, 26)) if r.random() < .6 else (r.uniform(FX0, FX1), r.uniform(FZ0, FZ1)); a = r.gauss(1.1, .7); l = r.expovariate(1 / 5.0) + 1; c = r.uniform(-.25, .25)
        pts = [(x + l * t * math.cos(a + c * t), z + l * t * math.sin(a + c * t)) for t in (0, .33, .66, 1)]; ln(pts, r.choice([.06, .06, .09]), 0, r.randrange(35, 120))
    for _ in range(9):                                             # deeper scuffs where something slid past
        x, z = r.uniform(18, 48), r.uniform(-20, 24); a = r.uniform(.5, 1.3); l = r.uniform(4, 13); ln([(x, z), (x + l * math.cos(a), z + l * math.sin(a))], r.uniform(.12, .22), 0, r.randrange(130, 230))
    for _ in range(105):                                           # chips: at the guard's foot, the corners of openings, the rim
        k = r.random()
        if k < .35: x, z = r.choice([-1, 1]) * (EARX + 2.2 + r.expovariate(.55)), r.choice([-19, -6, 14, 22]) + r.gauss(0, 3.5)
        elif k < .6: x, z = r.uniform(-60, FX1), FZ1 - abs(r.gauss(0, .35))
        else: a = r.uniform(0, 6.28); x, z = FAN[0] + (FANR + 7 + r.gauss(0, 3)) * math.cos(a), FAN[1] + (FANR + 7 + r.gauss(0, 3)) * math.sin(a)
        s = r.uniform(.12, .5); d[0].polygon([p(x + s * r.uniform(.5, 1.2) * math.cos(t * 1.05), z + s * r.uniform(.5, 1.2) * math.sin(t * 1.05)) for t in range(6)], fill=r.randrange(150, 255))
    ln([(0, 31.6), (0, 41.0)], 1.5, 1, 255)                        # I
    a, b = p(-4.9, -31.2), p(4.9, -41.0); d[1].ellipse((*a, *b), outline=255, width=round(1.5 * q))   # O
    def row(x0, x1, zt, h, pitch, w, gaps):
        x = x0
        while x + w <= x1:
            t = r.random()
            if t > gaps: ln([(x, zt - h), (x, zt if t > gaps + .2 else zt - h + w)], w, 1, 200)
            x += pitch
    row(27.5, 43.5, 22.0, 1.7, 1.15, .42, .16)
    row(-34, -20.5, 40.6, 1.7, 1.15, .42, .16); row(-34, -24, 37.6, 1.7, 1.15, .42, .16)
    # ch 1: the fill is chipped a little; a soft rim gives the engraving its slope
    n = np.asarray(im[1], np.float32); rs = np.random.default_rng(4); g = np.asarray(Image.fromarray((rs.random((sz[1] // 5, sz[0] // 5)) * 255).astype(np.uint8)).resize(sz, Image.BICUBIC), np.float32)
    im[1] = Image.fromarray(np.where(g > 212, n * .35, n).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.9)); im[0] = im[0].filter(ImageFilter.GaussianBlur(.6))
    for _ in range(26): x, z = r.gauss(0, 13), r.choice([-1, 1]) * r.uniform(28, 44); a, b = p(x - 6, z + 5), p(x + 6, z - 5); d[2].ellipse((*a, *b), fill=min(255, 70 + r.randrange(120)))
    im[2] = im[2].filter(ImageFilter.GaussianBlur(3.2 * q))
    f = os.path.join(TEX, "face.png"); Image.merge("RGB", im).save(f); return f
def face_mat():
    """Powder coat: a dark paint with orange peel, scratched to the steel, engraved, polished dull where hands touch it."""
    m, N, L, b = new_mat("face"); G = geo(N); P = G.outputs["Position"]; s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); c = N.new("ShaderNodeCombineXYZ")
    L.new(rng(N, L, s.outputs[0], FX0 * MM, FX1 * MM, 0, 1), c.inputs[0]); L.new(rng(N, L, s.outputs[2], FZ0 * MM, FZ1 * MM, 0, 1), c.inputs[1])
    t = N.new("ShaderNodeTexImage"); im = bpy.data.images.load(face_art()); im.colorspace_settings.name = 'Non-Color'; t.image = im; t.extension = 'EXTEND'; L.new(c.outputs[0], t.inputs[0])
    q = N.new("ShaderNodeSeparateColor"); L.new(t.outputs[0], q.inputs[0]); bare, ink, hand = q.outputs
    big = noise(N, L, P, 55.0, 4.0, 0.62); peel = noise(N, L, P, 1150.0, 1.5, 0.5); fine = noise(N, L, P, 4200.0, 2.0, 0.6)
    k = mix(N, L, rng(N, L, big, 0.36, 0.68, 0.0, 1.0), lin("#13171a"), lin("#1c2124")); k = mix(N, L, mth(N, L, 'MULTIPLY', hand, 0.5), k, lin("#262828"))
    k = mix(N, L, dust_on(N, L, P, G, 0.75), k, lin("#8d8982")); k = mix(N, L, ink, k, lin("#8b877c")); k = mix(N, L, bare, k, lin("#a7a49d")); L.new(k, b.inputs["Base Color"])
    L.new(mth(N, L, 'MULTIPLY', bare, 0.9), b.inputs["Metallic"]); b.inputs["Specular IOR Level"].default_value = 0.30
    r_ = mth(N, L, 'ADD', rng(N, L, big, 0.32, 0.70, 0.36, 0.50), rng(N, L, fine, 0.35, 0.65, -0.03, 0.03)); L.new(mth(N, L, 'SUBTRACT', r_, mth(N, L, 'MULTIPLY', hand, 0.10)), b.inputs["Roughness"])
    n1 = bump(N, L, b, peel, 0.00010, 0.55); n2 = bump(N, L, b, mth(N, L, 'SUBTRACT', 1.0, ink), 0.0004, 0.8, prev=n1); bump(N, L, b, mth(N, L, 'SUBTRACT', 1.0, bare), 0.00006, 0.7, prev=n2); return m
def brass_mat():
    """The lever: thick handled brass, one even tone, polished by fingers; fine hairlines and a duller film only down in its grooves."""
    m, N, L, b = new_mat("brass"); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Metallic"].default_value = 1.0
    s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); hair = noise(N, L, P, 2600.0, 3.0, 0.7); wide = noise(N, L, P, 140.0, 2.0, 0.5)
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.0016; ao.samples = 4
    film = mth(N, L, 'MAXIMUM', rng(N, L, ao.outputs["AO"], 0.45, 0.85, 0.8, 0.0), rng(N, L, s.outputs[2], 0.004, 0.009, 0.7, 0.0))
    L.new(mix(N, L, film, lin("#edb757"), lin("#7d5726")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', mth(N, L, 'ADD', rng(N, L, hair, 0.52, 0.75, 0.17, 0.26), rng(N, L, wide, 0.4, 0.7, 0.0, 0.06)), mth(N, L, 'MULTIPLY', film, 0.2)), b.inputs["Roughness"])
    return m
def glass_mat():
    m, N, L, b = new_mat("lamp_glass"); b.inputs["Base Color"].default_value = lin("#9fd9bd"); b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["Roughness"].default_value = 0.04; b.inputs["IOR"].default_value = 1.5; return m
def filament_mat():
    m, N, L, b = new_mat("filament"); e = N.new("ShaderNodeObjectInfo"); b.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1); L.new(e.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0; return m
def cord_mat(): return coat("braid", "#1f2122", 0.60, grain=0.00003, gscale=9000.0, dust=0.25, spec=0.3)

MF = dict(FACE=face_mat, FEDGE=lambda: worn("face_edge", "#1b2024", 0.42, bare="#8f8d88", lo=0.46, hi=0.64), BRASS=brass_mat,
    GUARD=lambda: metal("guard_steel", "#85878a", 0.34, stretch=(1, 1, 0.03), scale=5200.0, var=0.06, bmp=0.000006, tarnish="#3f3e3d", tk=0.75, dust=0.25), GEDGE=lambda: metal("guard_edge", "#bdbbb5", 0.27, scale=1800.0, tarnish="#6d6a65", tk=0.5, dust=0.05),
    STEEL=lambda: metal("steel", "#8d8e8e", 0.30, scale=1500.0, tarnish="#55534f", tk=0.5), SCREW=lambda: metal("screw", "#8a8a88", 0.27, scale=900.0), DARKM=lambda: metal("blued", "#3b3e42", 0.34, scale=1200.0),
    HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1), DARK=lambda: plain("dark", "#060707", 0.9, spec=0.05), VENTM=lambda: metal("vent_steel", "#43474a", 0.40, scale=1800.0, tarnish="#35363a", dust=0.7),
    WIRE=lambda: metal("wire", "#5e6265", 0.34, scale=1500.0, tarnish="#4e4c49", tk=0.6, dust=0.3), FRAME=lambda: coat("fan_frame", "#0d0f10", 0.5, grain=0.00003, gscale=2600.0, dust=0.2, spec=0.2), BLADE=lambda: coat("blade", "#525b62", 0.62, spec=0.16, dust=0.25, grain=0, own=True), HUB=lambda: coat("hub", "#131517", 0.7, spec=0.12, dust=0.3, grain=0, own=True),
    PLUG=lambda: coat("plug_rubber", "#0b0c0d", 0.50, grain=0.00004, gscale=2200.0, dust=0.12, spec=0.14), INLETM=lambda: coat("inlet_plastic", "#0e0f10", 0.34, dust=0.25), CORD=cord_mat, GLASS=glass_mat, FILA=filament_mat, CUP=lambda: metal("cup", "#7c807e", 0.30, scale=900.0, bmp=0), RUBBER=lambda: coat("boot", "#101112", 0.55, dust=0.4))
MF['SHELL'] = lambda: coat('shell', '#171b1e', 0.44, grain=0.00006, gscale=1150.0, dust=0.5, spec=0.35)
NAMES = list(MF)
for i, n in enumerate(NAMES): globals()[n] = i

def shape(poly, r, n=8):
    """A convex outline with rounded corners."""
    o = []; m = len(poly); r = r if isinstance(r, (list, tuple)) else [r] * m
    for i in range(m):
        p, a, b = Vector(poly[i]), Vector(poly[i - 1]), Vector(poly[(i + 1) % m]); u, v = (a - p).normalized(), (b - p).normalized(); h = u.angle(v) / 2; t = r[i] / math.tan(h); c = p + (u + v).normalized() * (r[i] / math.sin(h)); s_, e = p + u * t - c, p + v * t - c
        w = s_.angle_signed(e)
        for k in range(n + 1): q = s_.copy(); q.rotate(Matrix.Rotation(-w * k / n, 2)); o.append(tuple(c + q))
    return o
def rays(poly, c, n):
    """The outline as seen from c at n even angles, so that two outlines can be joined point to point."""
    o = []
    for k in range(n):
        a = 2 * math.pi * k / n; d = (math.cos(a), math.sin(a)); best = 0
        for i in range(len(poly)):
            (x1, y1), (x2, y2) = poly[i - 1], poly[i]; ex, ey = x2 - x1, y2 - y1; den = d[0] * ey - d[1] * ex
            if abs(den) < 1e-9: continue
            t = ((x1 - c[0]) * ey - (y1 - c[1]) * ex) / den; s_ = ((x1 - c[0]) * d[1] - (y1 - c[1]) * d[0]) / den
            if t > best and -1e-6 <= s_ <= 1 + 1e-6: best = t
        o.append((c[0] + best * d[0], c[1] + best * d[1]))
    return o
def holed(k, outer, inner, c, a0, a1, axis, mat, ch=0.4, edge=None, n=192):
    """A plate with one hole, chamfered on every rim. axis 'x': outlines are (y, z); 'y': outlines are (x, z)."""
    O, I = rays(outer, c, n), rays(inner, c, n)
    def off(P, s_):                                                # along the outline's own normal, so that straight chamfers stay straight
        o = []
        for i in range(n):
            u, v = Vector(P[i]) - Vector(P[i - 1]), Vector(P[(i + 1) % n]) - Vector(P[i]); t = (u.normalized() + v.normalized()).normalized(); o.append((P[i][0] + s_ * t.y, P[i][1] - s_ * t.x))
        return o
    R = [(off(I, ch), a0), (off(O, -ch), a0), (O, a0 + ch), (O, a1 - ch), (off(O, -ch), a1), (off(I, ch), a1), (I, a1 - ch), (I, a0 + ch)]
    vs = [((x, a, z) if axis == 'y' else (a, x, z)) for ring, a in R for x, z in ring]; e = mat if edge is None else edge; m = [mat, e, mat, e, mat, e, mat, e]
    for l in range(8): k.add([vs[l * n + i] for i in range(n)] + [vs[(l + 1) % 8 * n + i] for i in range(n)], [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], m[l])
def loft(k, rings, mat, smooth=True, cap=True):
    n = len(rings[0]); vs = [p for r_ in rings for p in r_]
    k.add(vs, [(l * n + i, l * n + (i + 1) % n, (l + 1) * n + (i + 1) % n, (l + 1) * n + i) for l in range(len(rings) - 1) for i in range(n)], mat, smooth)
    if cap: k.add(rings[0], [tuple(range(n))], mat); k.add(rings[-1], [tuple(range(n))], mat)
def curve(pts, step):
    P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]; n = max(4, int((c - b).length / step))
        for k_ in range(n): t = k_ / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
    return C + [P[-2]]

# ── the power unit's face ────────────────────────────────────────────────────
k = Kit(); vx0, vx1, vz0, vz1 = VENT; fr = FANR + 1.0
xs = [FX0 + .5, vx0, vx1, FAN[0] - fr, FAN[0] + fr, FX1 - .5]; zs = [FZ0 + .5, vz0, FAN[1] - fr, vz1, FZ1 - .5]
zs = sorted({FZ0 + .5, vz0, FAN[1] - fr, vz1, FAN[1] + fr, FZ1 - .5}); eps = 1e-6
for i in range(len(xs) - 1):
    for j in range(len(zs) - 1):
        a, b, c, d = xs[i], xs[i + 1], zs[j], zs[j + 1]
        if (a >= vx0 - eps and b <= vx1 + eps and c >= vz0 - eps and d <= vz1 + eps) or (a >= FAN[0] - fr - eps and b <= FAN[0] + fr + eps and c >= FAN[1] - fr - eps and d <= FAN[1] + fr + eps): continue
        k.add([(a, 0, c), (b, 0, c), (b, 0, d), (a, 0, d)], [(0, 1, 2, 3)], FACE)
sq = [(FAN[0] - fr, FAN[1] - fr), (FAN[0] + fr, FAN[1] - fr), (FAN[0] + fr, FAN[1] + fr), (FAN[0] - fr, FAN[1] + fr)]; cir = [(FAN[0] + FANR * math.cos(2 * math.pi * i / 160), FAN[1] + FANR * math.sin(2 * math.pi * i / 160)) for i in range(160)]
O, I = rays(sq, FAN, 160), rays(cir, FAN, 160); vs = [(x, 0, z) for x, z in O] + [(FAN[0] + (x - FAN[0]) * 1.012, 0, FAN[1] + (z - FAN[1]) * 1.012) for x, z in I] + [(x, .4, z) for x, z in I] + [(x, 2.0, z) for x, z in I]
for l, mm in ((0, FACE), (1, FEDGE), (2, FEDGE)): k.add(vs[l * 160:(l + 2) * 160], [(i, (i + 1) % 160, (i + 1) % 160 + 160, i + 160) for i in range(160)], mm)
for a, b in (((FX0 + .5, FZ1 - .5), (FX1 - .5, FZ1 - .5)), ((FX1 - .5, FZ1 - .5), (FX1 - .5, FZ0 + .5))):       # the folded edges: top and right
    n = Vector((b[1] - a[1], 0, -(b[0] - a[0]))).normalized() * -1; q = [(0, 0), (.15, .02), (.35, .15), (.48, .35), (.5, .6), (.5, 60)]
    for (o0, y0), (o1, y1) in zip(q, q[1:]): k.add([(a[0] + n.x * o0, y0, a[1] + n.z * o0), (b[0] + n.x * o0, y0, b[1] + n.z * o0), (b[0] + n.x * o1, y1, b[1] + n.z * o1), (a[0] + n.x * o1, y1, a[1] + n.z * o1)], [(0, 1, 2, 3)], FEDGE if y1 < 1 else SHELL, smooth=False)
k.box(FX0, FX1 - 1, 40, 60, FZ0, FZ1 - 1, DARK, c=0.1)
k.box(vx0 - 1, vx1 + 1, 6, 7, vz0 - 1, vz1 + 1, DARK, c=0.1)
p_ = 5.6; dx = p_ * .866; nc = int((vx1 - vx0) / dx); perf(k, [vx0 + dx * (i + .5) for i in range(nc)], vz0 + p_ / 2, vz1 - p_ * .6, 0.7, dx, p_, 2.0, 1.2, VENTM)
for i in range(nc):                                                # plain plate where a column of holes ends early
    a = vx0 + dx * i; z = vz0 + p_ / 2 + (p_ / 2 if i % 2 else 0); lo = z - p_ / 2
    while z < vz1 - p_ * .6: z += p_
    for c, d in ((vz0, lo), (z - p_ / 2, vz1)):
        if d > c + .01: k.add([(a, .7, c), (a + dx, .7, c), (a + dx, .7, d), (a, .7, d)], [(0, 1, 2, 3)], VENTM)
for a, b, c, d in ((vx0 - 1.2, vx1 + 1.2, vz1 - 1.6, vz1 + 1.0), (vx0 - 1.2, vx1 + 1.2, vz0 - 1.0, vz0 + 1.2), (vx1 - 1.0, vx1 + 1.2, vz0, vz1), (vx0 - 1.2, vx0 + 1, vz0, vz1)): k.box(a, b, -0.35, 1.6, c, d, FACE, c=0.3, edge=FEDGE)      # a pressed rim round the vent
for i, (x, z) in enumerate(((-32.0, -36.0), (-32.0, 29.0), (142.0, 36.0), (142.0, -52.0), (27.0, -54.0))): k.at(); screw(k, facing(x, 0.0, z, 'y'), r=3.3, h=1.7, turn=i * .7 + .2)
k.at(); k.obj("unit_face")

# ── the switch: guard, nut, brass lever ──────────────────────────────────────
k = Kit(); hole = [(10.6 * math.cos(2 * math.pi * i / 64), 10.6 * math.sin(2 * math.pi * i / 64)) for i in range(64)]
holed(k, shape([(-EARX - .2, -SWZ), (EARX + .2, -SWZ), (EARX + .2, SWZ), (-EARX - .2, SWZ)], 1.0), hole, (0, 0), -2.6, 0.0, 'y', GUARD, ch=.35, edge=GEDGE)
ear = shape([(0.0, -SWZ), (0.0, SWZ), (-22.5, SWZ - 8.5), (-22.5, -SWZ + 8.5)], [.6, .6, 7.5, 7.5], 10); win = shape([(-5.6, -SWZ + 8.6), (-5.6, SWZ - 8.6), (-17.0, SWZ - 13.2), (-17.0, -SWZ + 13.2)], 3.2, 10)
for s_ in (-1, 1): a, b = sorted((s_ * EARX, s_ * (EARX + EART))); holed(k, ear, win, (-11.0, 0.0), a, b, 'x', GUARD, ch=.55, edge=GEDGE, n=480)
for z in (-21.5, 21.5): screw(k, facing(0, -2.6, z, 'y'), r=2.7, h=1.5, turn=z)
guard = k.obj("guard")
k = Kit(); k.T = facing(0, 0, 0, 'y')                              # z now points out of the face
k.lathe([(2.6, 10.0), (3.5, 10.0), (3.7, 9.6)], DARKM, seg=48)     # washer
def hexa(r, a0): return [(r * math.cos(math.pi / 3 * i + a0), r * math.sin(math.pi / 3 * i + a0)) for i in range(6)]
def nut(k, z0, z1, af, a0, mat):                                    # a hexagon with turned chamfers: the corner radius shrinks at both faces
    n = 96; R = af / math.sqrt(3); rows = []
    for z, lim in ((z0, .90), (z0 + .5, .985), (z0 + .8, 2), (z1 - .8, 2), (z1 - .5, .985), (z1, .90)):
        o = []
        for i in range(n): a = 2 * math.pi * i / n; h = ((a - a0) % (math.pi / 3)) - math.pi / 6; q = min(af / 2 / math.cos(h), R * lim, R * .985); o.append((q * math.cos(a), q * math.sin(a), z))
        rows.append(o)
    loft(k, rows, mat, smooth=False)
nut(k, 3.7, 8.6, 17.0, .22, STEEL)
th = [(8.6, 6.2)]
for i in range(5): z = 8.7 + .8 * i; th += [(z, 5.55), (z + .15, 5.55), (z + .4, 6.15), (z + .55, 6.15)]
k.lathe(th + [(12.7, 5.9), (13.1, 5.4), (13.0, 4.7), (12.0, 4.5)], STEEL, seg=64, cap=False); k.lathe([(12.0, 4.6), (12.05, 0.1)], HOLE, seg=48)
k.lathe([(11.0, 4.45)] + [(12.0 + 3.0 * math.sin(t * .15), 4.45 * math.cos(t * .15)) for t in range(0, 8)], RUBBER, seg=48)         # the seal round the pivot
k.obj("bushing")
k = Kit(); LL = 46.0                                                # a machined taper: collar, plain cone, three grooves, a crowned end
def cone(z): return 3.1 + 3.1 * max(0.0, (z - 8.0) / (LL - 8.0))
pr = [(-1.0, 3.1), (4.4, 3.1), (4.7, 3.9), (5.1, 4.25), (6.9, 4.25), (7.3, 3.9), (7.6, 3.15)] + [(8.0 + i * 2.2, cone(8.0 + i * 2.2)) for i in range(11)]
for g in (32.6, 35.4, 38.2): pr += [(g - .75, cone(g)), (g - .55, cone(g) - .16), (g - .35, cone(g) - .65), (g + .35, cone(g) - .65), (g + .55, cone(g) - .16), (g + .75, cone(g))]
pr += [(40.4, cone(40.4)), (LL - 2.6, cone(LL - 2.6))] + [(LL - 2.6 + 1.7 * math.sin(math.pi / 2 * i / 6), cone(LL - 2.6) - 1.7 * (1 - math.cos(math.pi / 2 * i / 6))) for i in range(1, 7)]
pr += [(LL - .9 + .9 * (1 - (q / 4.4) ** 2), max(.02, q)) for q in (4.3, 3.6, 2.8, 2.0, 1.0, 0.0)]
k.lathe(pr, BRASS, seg=96, cap=False); lever = k.obj("lever"); lever.location = (0, -11.5 * MM, 0); lever.rotation_euler = (math.pi / 2 - LEVER_UP, 0, 0)

# ── the pilot lamp ───────────────────────────────────────────────────────────
k = Kit(); k.T = facing(LAMP[0], 0, LAMP[1], 'y'); nut(k, 0, 2.2, 13.5, .1, STEEL)
k.lathe([(2.2, 6.0), (4.0, 6.0), (4.6, 5.7), (4.8, 5.2), (4.7, 4.75), (3.6, 4.6)], STEEL, seg=64, cap=False)
k.lathe([(3.4, 4.6), (1.4, 3.6), (.9, 2.2), (.8, .05)], CUP, seg=48)
o = [(4.62 * math.cos(math.pi / 2 * i / 14), 4.62 * math.sin(math.pi / 2 * i / 14)) for i in range(15)]
gl = [(3.6, 4.55), (4.6, 4.55)] + [(4.6 + 3.5 * s_ / 4.62, max(.02, c * 4.55 / 4.62)) for c, s_ in o[1:]]
k.lathe(gl, GLASS, seg=64, cap=False); k.lathe([(z - (.9 if i > 1 else 0), max(.01, r_ - .75)) for i, (z, r_) in enumerate(gl)], GLASS, seg=64, cap=False)
for s_ in (-1, 1): k.tube([(s_ * 1.7, 0, .8), (s_ * 1.8, 0, 2.6), (s_ * 1.5, 0, 4.1)], .16, STEEL, seg=8)
lamp_ob = k.obj("lamp"); k = Kit(); k.T = facing(LAMP[0], 0, LAMP[1], 'y')
k.tube([(-1.45 + 2.9 * i / 96 , .24 * math.cos(i * 2 * math.pi / 12) + 1.5 * math.sin(math.pi * i / 96), 4.1 + .3 * math.sin(math.pi * i / 96) + .24 * math.sin(i * 2 * math.pi / 12)) for i in range(97)], .085, FILA, seg=8, cr=False)
fila = k.obj("filament")

# ── the fan behind its wire guard ────────────────────────────────────────────
k = Kit(); C = FAN; RH, RT = 12.5, FANR - .9
wire = lambda pts, r_: k.tube(pts, r_, WIRE, seg=14, cr=False)
for q in (11.0, 21.6, 32.2): wire([(C[0] + q * math.cos(2 * math.pi * i / 96), -2.6, C[1] + q * math.sin(2 * math.pi * i / 96)) for i in range(97)], .8)
for i in range(4):
    a = math.pi / 4 + i * math.pi / 2 + .02; c, s_ = math.cos(a), math.sin(a); wire([(C[0] + q * c, y, C[1] + q * s_) for q, y in ((10.4, -1.1), (30, -1.1), (34.5, -1.1), (36.5, -.9), (37.8, -.8))], .8)
    q = 40.6; ex, ez = C[0] + q * c, C[1] + q * s_; lp = [(ex + 3.0 * math.cos(a + math.pi + .5 + t * (2 * math.pi - 1.0) / 20), -.9, ez + 3.0 * math.sin(a + math.pi + .5 + t * (2 * math.pi - 1.0) / 20)) for t in range(21)]; wire(lp, .9)
    screw(k, facing(ex, -.2, ez, 'y'), r=3.0, h=2.4, turn=i)
k.at(); n = 120                                                    # the fan's own throat and the struts that hold its motor
R = [[(C[0] + r_ * math.cos(2 * math.pi * i / n), y, C[1] + r_ * math.sin(2 * math.pi * i / n)) for i in range(n)] for y, r_ in ((2.0, FANR + .6), (3.2, FANR), (22, FANR), (26, FANR + 2))]; loft(k, R, FRAME, cap=False)
for i in range(3): a = i * 2 * math.pi / 3 + .4; c, s_ = math.cos(a), math.sin(a); k.tube([(C[0] + 6 * c, 23, C[1] + 6 * s_), (C[0] + 34 * c, 23, C[1] + 34 * s_)], 1.8, FRAME, seg=10, cr=False)
k.obj("fan_guard")
def blade(k, a0):
    nr_, nc = 14, 9; vs = []
    for sd in (0, 1):
        for i in range(nr_):
            u = i / (nr_ - 1); r_ = RH - .6 + (RT - RH + .6) * u; sweep = .42 * u ** 1.3; chord = (.52 + .10 * math.sin(math.pi * u)) * (1 - .10 * u ** 6); pitch = 9.5 - 2.6 * u
            for j in range(nc): w = j / (nc - 1) - .5; a = a0 + sweep + chord * w; h = .6 * (1 - (2 * w) ** 4) + .10; y = pitch * w + 1.0 * (.25 - w * w) * 4 + (h / 2 if sd else -h / 2); vs.append((r_ * math.cos(a), y, r_ * math.sin(a)))
    m = nr_ * nc; fs = [(q := sd * m + i * nc + j, q + 1, q + 1 + nc, q + nc) for sd in (0, 1) for i in range(nr_ - 1) for j in range(nc - 1)]
    rim = [j for j in range(nc)] + [i * nc + nc - 1 for i in range(1, nr_)] + [(nr_ - 1) * nc + j for j in range(nc - 2, -1, -1)] + [i * nc for i in range(nr_ - 2, 0, -1)]
    k.add(vs, fs + [(rim[i], rim[(i + 1) % len(rim)], rim[(i + 1) % len(rim)] + m, rim[i] + m) for i in range(len(rim))], BLADE, smooth=True)
k = Kit()
for b_ in range(BLADES): blade(k, 2 * math.pi * b_ / BLADES)
k.at(0, 5.0, 0).wall(); k.lathe([(0, RH), (9.0, RH), (10.2, RH - .5), (10.8, RH - 1.8), (11.0, RH - 3.0), (10.8, RH - 3.2), (10.8, 4.0), (10.6, 1.0)], HUB, seg=72); k.at()
fan = k.obj("fan"); fan.location = (C[0] * MM, 8.0 * MM, C[1] * MM)

# ── the mains inlet, its plug, the retaining bail and the braided cord ───────
k = Kit(); ix, iz = INLET
k.prism([(ix + x, iz + z) for x, z in shape([(-26, -4), (-15.5, -12.6), (15.5, -12.6), (26, -4), (26, 4), (15.5, 12.6), (-15.5, 12.6), (-26, 4)], 1.8, 6)], -2.8, .1, 'y', INLETM, c=.5)
for s_ in (-1, 1): screw(k, facing(ix + 20.5 * s_, -2.8, iz, 'y'), r=2.9, h=1.5, turn=s_ + .4)
base = shape([(-14.2, -9.2), (14.2, -9.2), (14.2, 3.6), (8.6, 9.2), (-8.6, 9.2), (-14.2, 3.6)], 2.0, 8)
def ring(y, sx, sz, dz=0.0): return [(ix + x * sx, y, iz + z * sz + dz) for x, z in base]
rows = [(-1.0, .97, .97), (-20.0, 1.0, 1.0), (-20.4, 1.0, 1.0), (-20.8, .94, .93), (-22.6, .94, .93), (-23.0, 1.0, 1.0), (-23.6, 1.0, 1.0), (-31.0, .97, .96), (-34.0, .90, .91), (-36.6, .76, .80), (-38.2, .60, .70), (-38.8, .45, .58)]
loft(k, [ring(*r_) for r_ in rows], PLUG, smooth=True)
for i in range(4): zc_ = iz - 6.5 + 4.3 * i; k.box(ix - 14.5, ix - 13.2, -33, -25, zc_ - .8, zc_ + .8, PLUG, c=.4); k.box(ix + 13.2, ix + 14.5, -33, -25, zc_ - .8, zc_ + .8, PLUG, c=.4)
path = curve([(ix, -36.0, iz), (ix, -49.0, iz - .3), (ix + .3, -62.0, iz - 4.5), (ix + .6, -70.0, iz - 15), (ix + .4, -72.5, iz - 32), (ix - 1, -72.0, iz - 60), (ix - 2, -72.0, iz - 110)], .42)
def along(path, fn, n):
    """Rings along a path in a frame that does not twist; fn(length, angle) is the radius."""
    out, nr, l = [], None, 0.0
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); nr = Vector((1, 0, 0)) if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); l += (p - path[i - 1]).length if i else 0
        out.append([tuple(p + (nr * math.cos(a) + bn * math.sin(a)) * fn(l, a)) for a in (2 * math.pi * j / n for j in range(n))])
    return out
def boot(l, a): t = min(1, l / 17.0); f = 7.0 - 1.9 * t; return f - (.45 if (l % 2.4) > 1.7 and 4 < l < 15 else 0)
loft(k, along(path[:int(18 / .42)], boot, 48), PLUG, smooth=True)
def braid(l, a):
    m, pt = 9, 7.6; u, v = a * m / math.pi / 2 + l / pt, a * m / math.pi / 2 - l / pt; wu, wv = abs(math.sin(math.pi * u)), abs(math.sin(math.pi * v)); over = (math.floor(u) + math.floor(v)) % 2; return 4.35 + .55 * max(wu * (1 if over else .55), wv * (.55 if over else 1)) ** .8
loft(k, along(path[int(15 / .42):], braid, 108), CORD, smooth=True)
bw = [(ix - 18.2, -3.0, iz - 1.0), (ix - 18.4, -8, iz - .8), (ix - 17.6, -22, iz + 3.0), (ix - 16.0, -34, iz + 7.6), (ix - 13.0, -39.0, iz + 9.0), (ix - 9.0, -40.2, iz + 8.2), (ix, -40.4, iz + 7.4), (ix + 9.0, -40.2, iz + 8.2), (ix + 13.0, -39.0, iz + 9.0), (ix + 16.0, -34, iz + 7.6), (ix + 17.6, -22, iz + 3.0), (ix + 18.4, -8, iz - .8), (ix + 18.2, -3.0, iz - 1.0)]
k.tube(bw, 1.0, WIRE, seg=14)
for s_ in (-1, 1): k.box(ix + 18.2 * s_ - 2.0, ix + 18.2 * s_ + 2.0, -5.4, -2.6, iz - 3.2, iz + 1.4, STEEL, c=.5)
k.obj("mains_plug")

# ── the servers above and below ──────────────────────────────────────────────
k = Kit()
k.box(-260, FX1 + 4, 0.5, 60, FZ1 + 2.6, FZ1 + 91, SHELL, c=.8, edge=FEDGE)
for i in range(22):
    for z in (FZ1 + 9, FZ1 + 15.5): k.prism(rot_out(-200 + 16 * i, -188.5 + 16 * i, z, z + 3.2, 1.55), .45, .6, 'y', HOLE, c=0)
k.box(-260, FX1 + 4, 5.0, 60, FZ0 - 60, FZ0 - 5, SHELL, c=.8, edge=FEDGE)
k.obj("neighbours")
LATE_N = len(LATE)
MATS = [MF[n]() for n in NAMES]
for me, idx in LATE:
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update()

YAW, EL, DIST = math.radians(32), math.radians(8.5), 430.0           # YAW: angle between the line of sight and the face
AIM, FOCUS = Vector((17.0, -17.0, 1.0)), Vector((0.0, -36.0, 8.0))
# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.79, 0.54), 0.66, 60, (20, -180, 260), (6, -24, 6), sy=70, spread=30)
bg = area("brass_glow", (1.0, 0.90, 0.74), 0.26, 46, (-190, -230, 60), (0, -34, 10), sy=170, spread=36)
area("rim", (0.58, 0.77, 1.0), 0.60, 150, (300, -200, 170), (30, -20, 5), sy=110, spread=80)
area("fill", (0.60, 0.79, 1.0), 0.10, 260, (-120, -420, -160), (30, 0, 0), sy=200)
link = bpy.data.collections.new("brass_glow_receivers"); bg.light_linking.receiver_collection = link; link.objects.link(lamp_ob)     # its mirror image would sit on the lamp's glass and hide the filament
link.collection_objects[0].light_linking.link_state = 'EXCLUDE'
def room(right, dist, up): return Vector((math.cos(YAW), math.sin(YAW), 0)) * dist + Vector((math.sin(YAW), -math.cos(YAW), 0)) * right + Vector((0, 0, up))
def soft(name, col, rough, met, kit):                             # the room beyond: large shapes, only ever seen far out of focus
    o = kit.obj(name); LATE.pop(); o.data.materials.append(plain(name, col, rough, met))
def slab(k, r0, r1, d0, d1, z0, z1):
    v = [room(r_, d, z) for z in (z0, z1) for r_, d in ((r0, d0), (r1, d0), (r1, d1), (r0, d1))]; k.add(v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (0, 1, 2, 3)], 0)
q = Kit(); q.box(206, 226, -8, 40, -500, 500, 0, c=1.5); soft("rack_post", "#3a4045", 0.42, 0.5, q)
q = Kit()
for i, (x, y, rr) in enumerate(((158, 14, 6), (172, 4, 7), (188, 12, 7))): q.tube([(x + 4 * math.sin(i + t), y + 4 * math.cos(2 * i + t), -330 + 110 * t) for t in range(7)], rr, 0, seg=24)
soft("power_cords", "#1d2022", 0.5, 0.0, q)
q = Kit()                                                          # the next rack: server after server, each with a lip and a dark vent
for i in range(-6, 7): z = 88.9 * i + 20; q.box(230, 780, 6, 40, z, z + 82, 0, c=1.5)
soft("next_rack", "#30363b", 0.5, 0.2, q)
q = Kit()
for i in range(-6, 7):
    z = 88.9 * i + 20
    for j in range(4): q.box(262 + 110 * j, 330 + 110 * j, 5, 7, z + 16, z + 66, 0, c=.5)
soft("next_vents", "#0c0e10", 0.7, 0.0, q)
q = Kit(); q.box(774, 806, -8, 40, -500, 500, 0, c=1.5); soft("next_post", "#434a50", 0.42, 0.4, q)
q = Kit(); slab(q, -900, 1500, 1600, 1610, -900, 900); soft("room_wall", "#23282c", 0.7, 0.0, q)
q = Kit()                                                          # a few of its lights, large in the blur
for x, z in ((248, 20), (248, -69), (360, 20), (360, 109)): q.at(x, 4, z + 26).wall(); q.lathe([(0, 3.6), (2, 3.6), (2.5, 2.8)], 0, seg=24)
o = q.obj("next_lights"); LATE.pop(); m, N, L, b = new_mat("next_light"); b.inputs["Base Color"].default_value = (.03, .035, .035, 1); b.inputs["Emission Color"].default_value = (0.50, 0.80, 0.86, 1); b.inputs["Emission Strength"].default_value = 0.8; o.data.materials.append(m)
area("room_lamp", (0.80, 0.90, 1.0), 1.6, 110, (250, -260, 300), (290, 0, 0), sy=70, spread=80)
lamp_glow = area("pilot_glow", (0.45, 1.0, 0.68), 0.0009, 5, (LAMP[0], -9.5, LAMP[1]), (LAMP[0], 0, LAMP[1]))
lamp_glow.light_linking.receiver_collection = link
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.012, 0.0135, 1.0)

# ── motion: camera on a closed ellipse, the fan in whole turns, the lamp's breath ─
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 90; cam.dof.aperture_fstop = 8.0
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yw, el, di = YAW + math.radians(2.6) * math.sin(ph), EL + math.radians(1.0) * push, DIST - 20.0 * push
    loc = AIM + di * Vector((-math.cos(yw) * math.cos(el), -math.sin(yw) * math.cos(el), math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM
def fan_at(f): return 0.35 - 2 * math.pi * FAN_TURNS * (f - 1) / NF
def glow(f): return 0.10 + 0.90 * (0.5 - 0.5 * math.cos(4 * math.pi * (f - 1) / NF + 2.0)) ** 1.4
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, %.2e rad; fan %.6f turns, %.2f deg a frame, blade pitch %.2f deg; lamp |301-1| %.2e" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(a[1], b[1])), (fan_at(1) - fan_at(NF + 1)) / 2 / math.pi, 360 * FAN_TURNS / NF, 360 / BLADES, abs(glow(1) - glow(NF + 1)))); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; fan.rotation_euler = (0, fan_at(f), 0)
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f); fan.keyframe_insert("rotation_euler", frame=f)
GLOW0 = lamp_glow.data.energy
def set_lamps(f): v = glow(f); fila.color = (13 * v, 11.5 * v, 7.5 * v, 1.0); fila.update_tag(); lamp_glow.data.energy = GLOW0 * v
# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 8; cy.diffuse_bounces = 2; cy.glossy_bounces = 4; cy.transmission_bounces = 6; cy.transparent_max_bounces = 4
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
    sc.frame_set(f); set_lamps(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
