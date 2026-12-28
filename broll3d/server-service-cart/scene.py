"""server-service-cart, Blender Cycles: a rack server drawn out on its rails with the lid off, in the middle of a check.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything that moves is a pure function of the frame number:
  - the row of five fans at the server's front, FAN_TURNS whole turns per loop (far under half a blade pitch per frame);
  - the meter's trace, which scrolls to the left; twice per loop it jumps, rings and settles;
  - the two probe leads, which sway a little in the fans' air;
  - ten status lights on the racks behind, which breathe and are never dark;
  - the camera, a small closed ellipse keyed on every frame.
Gold appears once: the brass earth terminal on the server's front corner, which holds the black clip.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check everything that moves at frames 1 and 301 and stop.

Authored in millimetres, built in metres. The server's front is the plane y = 0 and faces negative y; x runs along it from the
near corner, z is up from the server's floor. It has been drawn out of the rack, whose front is the plane y = RY.
All shapes are built here from code; tex/scratch.png (hairlines and scuffs of the sheet steel) is drawn on every run.
No logos, digits or letters: the marks round the meter's dial are plain strokes.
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
R = random.Random(11)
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

def hexa(r, a0): return [(r * math.cos(math.pi / 3 * i + a0), r * math.sin(math.pi / 3 * i + a0)) for i in range(6)]
def nut(k, z0, z1, af, a0, mat):                                    # a hexagon with turned chamfers: the corner radius shrinks at both faces
    n = 96; R = af / math.sqrt(3); rows = []
    for z, lim in ((z0, .90), (z0 + .5, .985), (z0 + .8, 2), (z1 - .8, 2), (z1 - .5, .985), (z1, .90)):
        o = []
        for i in range(n): a = 2 * math.pi * i / n; h = ((a - a0) % (math.pi / 3)) - math.pi / 6; q = min(af / 2 / math.cos(h), R * lim, R * .985); o.append((q * math.cos(a), q * math.sin(a), z))
        rows.append(o)
    loft(k, rows, mat, smooth=False)
def along(path, fn, n):
    """Rings along a path in a frame that does not twist; fn(length, angle) is the radius."""
    out, nr, l = [], None, 0.0
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); nr = Vector((1, 0, 0)) if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); l += (p - path[i - 1]).length if i else 0
        out.append([tuple(p + (nr * math.cos(a) + bn * math.sin(a)) * fn(l, a)) for a in (2 * math.pi * j / n for j in range(n))])
    return out
# ── small parts of a circuit board ────────────────────────────────────────────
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

# ── sizes ────────────────────────────────────────────────────────────────────
YAW = math.radians(31)                                              # angle between the line of sight and the server's front normal
TOP, SW, RY, CART = 66.0, 440.0, 360.0, -30.0                       # wall height and width of the server, the rack's front plane, the cart's top
FAN_TURNS, BLADES, FP, FR_, FZ = 9, 7, 64.0, 28.6, 33.0             # turns per loop, blades, fan pitch, throat radius, axis height
POST = (11.0, 21.0)                                                 # the earth terminal
MET = (190.0, -84.0); MYAW, MTILT = math.radians(-26), math.radians(-17)

# ── steel with a history ─────────────────────────────────────────────────────
def scratch_art():
    """R hairlines and scuffs, G broad handling smears; tiles in both directions, 150 mm wide."""
    q = 2048; r = random.Random(5); im = [Image.new("L", (q, q), 0) for _ in range(2)]; d = [ImageDraw.Draw(i) for i in im]
    def ln(x, y, a, l, c, w, v):
        pts = [(x + l * t * math.cos(a + c * t), y + l * t * math.sin(a + c * t)) for t in (0, .25, .5, .75, 1)]
        for ox in (-q, 0, q):
            for oy in (-q, 0, q): d[0].line([(px + ox, py + oy) for px, py in pts], fill=v, width=w, joint="curve")
    for _ in range(420): ln(r.uniform(0, q), r.uniform(0, q), r.gauss(0.15, .5), r.expovariate(1 / 90) + 15, r.uniform(-.2, .2), 1, r.randrange(40, 130))
    for _ in range(26): ln(r.uniform(0, q), r.uniform(0, q), r.gauss(0.5, .7), r.uniform(50, 260), r.uniform(-.2, .2), r.choice([2, 2, 3]), r.randrange(130, 235))
    for _ in range(40): x, y, s = r.uniform(200, q - 200), r.uniform(200, q - 200), r.uniform(60, 180); d[1].ellipse((x - s, y - s * .6, x + s, y + s * .6), fill=r.randrange(60, 200))
    im[0] = im[0].filter(ImageFilter.GaussianBlur(.6)); im[1] = im[1].filter(ImageFilter.GaussianBlur(50))
    f = os.path.join(TEX, "scratch.png"); Image.merge("RGB", im + [Image.new("L", (q, q), 0)]).save(f); return f
SCR = scratch_art()
def sheet(name, col, rough, stretch, dark="#5d5c58", bright="#dcd9d2", amt=0.8, dust=0.3, scale=3000.0, k_=1.0):
    """Sheet steel: rolled grain in sheen, faint mottled plating, hairlines that show brighter, smears that show duller."""
    m, N, L, b = new_mat(name); G = geo(N); P = G.outputs["Position"]; b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / .15,) * 3; L.new(P, mp.inputs[0]); t = N.new("ShaderNodeTexImage"); im = bpy.data.images.load(SCR, check_existing=True); im.colorspace_settings.name = 'Non-Color'
    t.image = im; t.projection = 'BOX'; t.projection_blend = 0.05; L.new(mp.outputs[0], t.inputs[0]); s = N.new("ShaderNodeSeparateColor"); L.new(t.outputs[0], s.inputs[0])
    m2 = N.new("ShaderNodeMapping"); m2.inputs["Scale"].default_value = stretch; L.new(P, m2.inputs[0]); g = noise(N, L, m2.outputs[0], scale, 3.0, 0.6); big = noise(N, L, P, 70.0, 4.0, 0.6)
    c = mix(N, L, rng(N, L, big, 0.38, 0.70, 0.0, 0.55), lin(col), lin(dark)); c = mix(N, L, mth(N, L, 'MULTIPLY', s.outputs[0], amt), c, lin(bright)); c = mix(N, L, dust_on(N, L, P, G, dust), c, lin("#8a857c")); L.new(c, b.inputs["Base Color"])
    r_ = mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - 0.05 * k_, rough + 0.05 * k_), rng(N, L, big, 0.4, 0.7, 0.0, 0.08)); L.new(mth(N, L, 'ADD', r_, mth(N, L, 'MULTIPLY', s.outputs[1], 0.10)), b.inputs["Roughness"])
    n1 = bump(N, L, b, g, 0.000004, 0.5); bump(N, L, b, mth(N, L, 'SUBTRACT', 1.0, s.outputs[0]), 0.00004, 0.5, prev=n1); return m
def brass_mat():
    """Thick turned brass, one even tone, a little tarnish only down in its grooves."""
    m, N, L, b = new_mat("brass"); P = geo(N).outputs["Position"]; b.inputs["Metallic"].default_value = 1.0
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.0016; ao.samples = 4
    film = rng(N, L, ao.outputs["AO"], 0.40, 0.85, 0.75, 0.0); L.new(mix(N, L, film, lin("#e2ac50"), lin("#7a5424")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, noise(N, L, P, 2600.0, 3.0, 0.7), 0.5, 0.75, 0.25, 0.33), mth(N, L, 'MULTIPLY', film, 0.2)), b.inputs["Roughness"]); return m
def glow_mat(name, base, k_):
    """A surface whose light is the object's own colour, so that it can change every frame; never sampled as a lamp."""
    m, N, L, b = new_mat(name); e = N.new("ShaderNodeObjectInfo"); b.inputs["Base Color"].default_value = lin(base); b.inputs["Roughness"].default_value = 0.35; L.new(e.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = k_; m.cycles.emission_sampling = 'NONE'; return m
def lcd_mat():
    """A small backlit panel: near black, a little lighter to its middle, with a faint ruled grid."""
    m, N, L, b = new_mat("lcd"); uv = N.new("ShaderNodeTexCoord"); s = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs["Object"], s.inputs[0]); b.inputs["Base Color"].default_value = lin("#0a0f0d"); b.inputs["Roughness"].default_value = 0.4
    def lines(o, n): return rng(N, L, mth(N, L, 'ABSOLUTE', mth(N, L, 'SINE', mth(N, L, 'MULTIPLY', o, math.pi / n))), 0.0, 0.10, 1.0, 0.0)
    g = mth(N, L, 'MAXIMUM', lines(s.outputs[0], .0065), lines(s.outputs[2], .0065)); L.new(mix(N, L, mth(N, L, 'MULTIPLY', g, 0.45), lin("#1b2a25"), lin("#4d665b")), b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.55; m.cycles.emission_sampling = 'NONE'; return m
def clear_mat():
    m, N, L, b = new_mat("window"); t = N.new("ShaderNodeBsdfTransparent"); g = N.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = 0.06; g.inputs["Color"].default_value = (.8, .85, .9, 1)
    f = N.new("ShaderNodeFresnel"); f.inputs[0].default_value = 1.45; x = N.new("ShaderNodeMixShader"); L.new(f.outputs[0], x.inputs[0]); L.new(t.outputs[0], x.inputs[1]); L.new(g.outputs[0], x.inputs[2]); L.new(x.outputs[0], N["Material Output"].inputs[0]); return m
def cloth_mat():
    m, N, L, b = new_mat("cloth"); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); b.inputs["Specular IOR Level"].default_value = 0.15; b.inputs["Roughness"].default_value = 0.9
    w = mth(N, L, 'MULTIPLY', mth(N, L, 'SINE', mth(N, L, 'MULTIPLY', s.outputs[0], 2 * math.pi / .0011)), mth(N, L, 'SINE', mth(N, L, 'MULTIPLY', s.outputs[1], 2 * math.pi / .0011))); big = noise(N, L, P, 60.0, 3.0, 0.6)
    L.new(mix(N, L, rng(N, L, big, 0.35, 0.7, 0.0, 1.0), lin("#2e3639"), lin("#1d2325")), b.inputs["Base Color"]); b.inputs["Sheen Weight"].default_value = 0.3; n1 = bump(N, L, b, w, 0.00012, 0.6); bump(N, L, b, noise(N, L, P, 1500.0, 2.0), 0.00006, 0.5, prev=n1); return m
def pcb():
    m, N, L, b = new_mat("board"); P = geo(N).outputs["Position"]; mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, .06, 1); L.new(P, mp.inputs[0]); g = noise(N, L, mp.outputs[0], 900.0, 1.0)
    L.new(mix(N, L, rng(N, L, g, 0.52, 0.56, 0.0, 1.0), lin("#08110f"), lin("#122420")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.38; return m

MF = dict(ZINC=lambda: sheet("zinc", "#a3a29d", 0.36, (1, 1, .05), dark="#7c7b77"), ZWALL=lambda: sheet("zinc_wall", "#9a9995", 0.38, (1, .04, 1), dark="#74736f"), ZEDGE=lambda: metal("zinc_edge", "#c9c6bf", 0.28, scale=1800.0, tarnish="#7f7b74", tk=0.5, dust=0.05),
    CARTM=lambda: sheet("cart_steel", "#77787a", 0.34, (.03, 1, 1), dark="#4d4d4d", amt=0.45, dust=0.5), RAIL=lambda: brushed("rail", "#9c9d9c", 0.33, (1, .03, 1)), STEEL=lambda: brushed("steel", "#979795", 0.29, (1, 1, .2)),
    SCREW=lambda: metal("screw", "#a2a19d", 0.27, scale=900.0), DARKM=lambda: metal("blued", "#3b3e42", 0.34, scale=1200.0), HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1), DARK=lambda: plain("dark", "#070808", 0.9, spec=0.05), WIRE=lambda: brushed("wire", "#8b8d8e", 0.28, (1, 1, 1)),
    FRAME=lambda: coat("fan_frame", "#16181a", 0.5, grain=0.00003, gscale=2600.0, dust=0.3, spec=0.3), BLADE=lambda: coat("blade", "#4b5458", 0.50, spec=0.3, dust=0.2, grain=0, own=True), HUB=lambda: coat("hub", "#1a1d1f", 0.5, spec=0.3, dust=0.2, grain=0, own=True), TAB=lambda: coat("pull_tab", "#1b2022", 0.42, dust=0.3),
    BRASS=brass_mat, BOARD=pcb, EPOXY=lambda: coat("epoxy", "#17181a", 0.48), PLAST=lambda: coat("socket", "#1a1c1e", 0.42), PALE=lambda: coat("socket_grey", "#5a5e60", 0.45, dust=0.3), TIN=lambda: metal("tin", "#c4c4c2", 0.26, scale=900.0, bmp=0.00002, var=0.10), ALUCAN=lambda: metal("can_aluminium", "#b4b5b6", 0.28, stretch=(1, 1, 0.1)),
    FERRITE=lambda: coat("iron_powder", "#434546", 0.46, grain=0.00004, gscale=3200.0, metal=0.35), FIN=lambda: metal("fin", "#8d9194", 0.36, stretch=(1, .06, 1), scale=3000.0, dust=0.15), MARK=lambda: plain("laser_mark", "#5c5d5c", 0.6), CANMARK=lambda: plain("can_print", "#1c2a33", 0.45), MLCC=lambda: coat("ceramic", "#6b5644", 0.38, dust=0.2),
    RIBBON=lambda: coat("ribbon", "#23282b", 0.5, grain=0, dust=0.15, spec=0.2), CORD=lambda: coat("braid", "#121415", 0.55, grain=0.00003, gscale=9000.0, dust=0.1, spec=0.2), CORD2=lambda: coat("braid_grey", "#252b2e", 0.55, grain=0.00003, gscale=9000.0, dust=0.1, spec=0.2), RUBK=lambda: coat("lead_black", "#0f1011", 0.42, grain=0, dust=0.05, spec=0.16), RUBR=lambda: coat("lead_red", "#300b08", 0.42, grain=0, dust=0.05, spec=0.2),
    HOLST=lambda: coat("holster", "#18252a", 0.55, grain=0.00005, gscale=1500.0, dust=0.45, spec=0.35), FASCIA=lambda: coat("fascia", "#0d0f10", 0.42, grain=0.00002, gscale=2600.0, dust=0.25), DIALM=lambda: coat("dial", "#171b1d", 0.38, dust=0.3), INK=lambda: plain("ink", "#8e8f8a", 0.6), LCD=lcd_mat, CLEAR=clear_mat, CLOTH=cloth_mat, DISH=lambda: brushed("dish", "#8f8f8d", 0.30, (1, 1, .05)), GRIP=lambda: coat("grip", "#0d0f10", 0.5, dust=0.2, spec=0.2), HANDLE=lambda: coat("handle", "#1c2a2f", 0.36, dust=0.2, spec=0.3))
NAMES = list(MF)
for i, n in enumerate(NAMES): globals()[n] = i
def quad(k, a, b, c, d, mat): k.add([a, b, c, d], [(0, 1, 2, 3)], mat)
def X4(M): return M
def tf(k, M, fn): o = k.T.copy(); k.T = o @ M; fn(); k.T = o

# ── the server's shell: folded sheet steel, 1.5 mm ───────────────────────────
k = Kit(); t = 1.5; LEN = 640.0
k.box(0, SW, 0, LEN, 0, t, ZWALL, c=.3, edge=ZEDGE)
k.box(0, t, 0.0, LEN, 0.4, TOP, ZWALL, c=.35, edge=ZEDGE); k.box(SW - t, SW, 0, LEN, 0.4, TOP, ZWALL, c=.35, edge=ZEDGE)
k.prism(rot_out(0.2, 20.5, 2.6, 46.0, 2.0), TOP - t, TOP, 'x', ZWALL, c=0) if False else None
flg = shape([(0.1, 0.4), (21.5, 0.4), (21.5, 44.0), (13.0, 50.0), (13.0, LEN), (0.1, LEN)][:4] + [(13.0, 52.0), (0.1, 52.0)], [.3, 3, 4, 2, 1, .3])          # the wide corner tab that carries the earth terminal
o = k.T.copy(); k.T = Matrix.Translation((0, 0, TOP)) @ Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
k.prism([(x, y) for x, y in flg], -t, 0, 'y', ZWALL, c=.3, edge=ZEDGE) if False else None; k.T = o
# the tab lies flat: outline in x and y, thickness along z
def flat(k, out, z0, z1, mat, c=.3, edge=None): o = k.T.copy(); k.T = o @ Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1))); k.prism(out, z0, z1, 'y', mat, c=c, edge=edge); k.T = o
flat(k, shape([(0.1, .4), (22.0, .4), (22.0, 40.0), (0.1, 40.0)], [.3, 3.5, 5, .3]), TOP - t, TOP, ZWALL, edge=ZEDGE)
k.box(0.2, 9.0, 40, LEN, TOP - t, TOP, ZWALL, c=.35, edge=ZEDGE); k.box(SW - 9, SW - .2, 0, LEN, TOP - t, TOP, ZWALL, c=.35, edge=ZEDGE)
for y in (62, 150, 262, 380): k.lathe([(0, 0)], HOLE) if False else None; k.at(5.0, y, TOP); k.lathe([(0.02, 1.7), (0.03, .1)], HOLE, seg=24); k.at()
for y in (150, 330): k.prism(rot_out(y, y + 26, 53, 57, 1.9), -.12, .2, 'x', HOLE, c=0)          # keyholes the lid's hooks drop into
for i, y in enumerate((14, 96, 214, 330)): screw(k, facing(0, y, 56.5 if i == 0 else 8.5, 'x'), r=2.6, h=1.1, turn=i * .8)
k.box(2, SW - 2, 6, 8, 0.5, 2.0, ZWALL)
# front frame round the fan modules: foot, right hand panel with drive doors
k.box(1.6, SW - 1.6, .3, 1.8, .6, 2.6, ZINC, c=.3, edge=ZEDGE)
k.box(326, SW - 1.6, .3, 2.0, 3, TOP - .4, ZINC, c=.4, edge=ZEDGE)
for i in range(2): k.box(330 + 52 * i, 379 + 52 * i, -3, .5, 6, 60, FASCIA, c=.8); k.box(333 + 52 * i, 339 + 52 * i, -4.5, -2.5, 10, 56, ZEDGE, c=.6)
k.obj("chassis")

# ── slide rails: inner channel on the server, outer channel on the rack, the ball cage between ─
k = Kit()
for sx in (0, 1):
    X = lambda a: -a if sx == 0 else SW + a
    def rb(a, b, y0, y1, z0, z1, m, c=.3, e=None): p, q = sorted((X(a), X(b))); k.box(p, q, y0, y1, z0, z1, m, c=c, edge=e)
    rb(.1, 1.6, 16, 700, 16, 46, RAIL, e=ZEDGE); rb(.1, 4.4, 16, 700, 14.6, 16.2, RAIL, e=ZEDGE); rb(.1, 4.4, 16, 700, 45.8, 47.4, RAIL, e=ZEDGE)
    rb(1.8, 3.4, 190, 420, 20, 42, STEEL, c=.4); [rb(3.3, 3.6, 200 + 26 * i, 218 + 26 * i, 24, 38, HOLE, c=.1) for i in range(8)]
    rb(6.2, 7.8, 300, 1000, 12, 50, RAIL, e=ZEDGE); rb(3.0, 7.8, 300, 1000, 10.4, 12.2, RAIL, e=ZEDGE); rb(3.0, 7.8, 300, 1000, 49.8, 51.6, RAIL, e=ZEDGE)
    for i, y in enumerate((30, 118, 246)):
        if sx == 0: screw(k, facing(-1.6, y, 31, 'x'), r=3.1, h=1.2, turn=i)
    rb(1.6, 3.2, 52, 100, 27, 35, TAB, c=.7)                        # the release lever
k.obj("rails")

# ── the row of fan modules ───────────────────────────────────────────────────
k = Kit(); cx = [36.0 + FP * i for i in range(5)]
wire = lambda pts, r_: k.tube(pts, r_, WIRE, seg=12, cr=False)
for i, x in enumerate(cx):
    a, b = x - FP / 2 + .8, x + FP / 2 - .8; cir = [(x + FR_ * math.cos(2 * math.pi * j / 96), FZ + FR_ * math.sin(2 * math.pi * j / 96)) for j in range(96)]
    holed(k, shape([(a, 3.2), (b, 3.2), (b, 62.6), (a, 62.6)], 2.2), cir, (x, FZ), 0.0, 1.5, 'y', ZINC, ch=.35, edge=ZEDGE, n=240)
    R_ = [[(x + r_ * math.cos(2 * math.pi * j / 96), y, FZ + r_ * math.sin(2 * math.pi * j / 96)) for j in range(96)] for y, r_ in ((1.4, FR_ + .5), (2.4, FR_ - .1), (34, FR_ - .1), (38, FR_ + 1))]; loft(k, R_, FRAME, cap=False)
    k.box(a + .4, b - .4, 2, 41, 61.2, 63.0, FRAME, c=.5); k.box(a + .4, a + 1.8, 2, 41, 3.5, 62, FRAME, c=.4); k.box(b - 1.8, b - .4, 2, 41, 3.5, 62, FRAME, c=.4)
    k.box(a + 2, b - 2, 41, 42, 4, 62, FRAME, c=.2)
    for y in (9, 15, 21, 27, 33): k.box(a + 12, b - 12, y, y + 2.2, 62.8, 63.9, FRAME, c=.4)            # finger ribs on the module's back
    p = [(x - 11, 37, 62.5), (x - 11, 37, 70.0), (x - 9.6, 37, 72.6), (x - 7, 37, 73.6), (x + 7, 37, 73.6), (x + 9.6, 37, 72.6), (x + 11, 37, 70.0), (x + 11, 37, 62.5)]
    k.T = Matrix.Translation((0, 37, 62.5)) @ Matrix.Rotation(1.36 if i == 2 else -.16 + .05 * i, 4, 'X') @ Matrix.Translation((0, -37, -62.5)); k.tube(p, 1.25, WIRE, seg=12, cr=False); k.at()                     # wire lifting handle
    for q in (9.0, 18.2, 27.2): wire([(x + q * math.cos(2 * math.pi * j / 72), -2.4, FZ + q * math.sin(2 * math.pi * j / 72)) for j in range(73)], .62)
    for j in range(4):
        an = math.pi / 4 + j * math.pi / 2; c, s_ = math.cos(an), math.sin(an); wire([(x + q * c, y, FZ + q * s_) for q, y in ((8.6, -1.2), (28.5, -1.2), (31.5, -1.0), (33.2, -.8))], .62)
        ex, ez = x + 35.2 * c, FZ + 35.2 * s_; lp = [(ex + 2.5 * math.cos(an + math.pi + .5 + t_ * (2 * math.pi - 1) / 20), -.7, ez + 2.5 * math.sin(an + math.pi + .5 + t_ * (2 * math.pi - 1) / 20)) for t_ in range(21)]; wire(lp, .7); screw(k, facing(ex, -.1, ez, 'y'), r=2.4, h=1.9, turn=i + j * .7)
    for j in range(3): an = j * 2 * math.pi / 3 + .4 + i; c, s_ = math.cos(an), math.sin(an); k.tube([(x + 6 * c, 31, FZ + 6 * s_), (x + 29 * c, 31, FZ + 29 * s_)], 1.6, FRAME, seg=10, cr=False)
k.obj("fan_modules")
def blade(k, a0, RH, RT):
    nr_, nc = 14, 9; vs = []
    for sd in (0, 1):
        for i in range(nr_):
            u = i / (nr_ - 1); r_ = RH - .6 + (RT - RH + .6) * u; sweep = .42 * u ** 1.3; chord = (.50 + .10 * math.sin(math.pi * u)) * (1 - .10 * u ** 6); pitch = 8.5 - 2.6 * u
            for j in range(nc): w = j / (nc - 1) - .5; a = a0 + sweep + chord * w; h = .6 * (1 - (2 * w) ** 4) + .10; y = pitch * w + (.25 - w * w) * 4 + (h / 2 if sd else -h / 2); vs.append((r_ * math.cos(a), y, r_ * math.sin(a)))
    m = nr_ * nc; fs = [(q := sd * m + i * nc + j, q + 1, q + 1 + nc, q + nc) for sd in (0, 1) for i in range(nr_ - 1) for j in range(nc - 1)]
    rim = [j for j in range(nc)] + [i * nc + nc - 1 for i in range(1, nr_)] + [(nr_ - 1) * nc + j for j in range(nc - 2, -1, -1)] + [i * nc for i in range(nr_ - 2, 0, -1)]
    k.add(vs, fs + [(rim[i], rim[(i + 1) % len(rim)], rim[(i + 1) % len(rim)] + m, rim[i] + m) for i in range(len(rim))], BLADE, smooth=True)
k = Kit(); RH = 11.0
for b_ in range(BLADES): blade(k, 2 * math.pi * b_ / BLADES, RH, FR_ - .9)
k.at(0, 4.5, 0).wall(); k.lathe([(0, RH), (8.4, RH), (9.6, RH - .5), (10.2, RH - 1.8), (10.4, RH - 3.0), (10.2, RH - 3.2), (10.2, 4.0), (10.0, 1.0)], HUB, seg=72); k.at()
fans = [k.obj("fan0")]; fans[0].location = (cx[0] * MM, 9.5 * MM, FZ * MM)
for i in range(1, 5): o = bpy.data.objects.new("fan%d" % i, fans[0].data); sc.collection.objects.link(o); o.location = (cx[i] * MM, 9.5 * MM, FZ * MM); fans.append(o)

# ── inside: board, memory, heat sinks, cables ────────────────────────────────
BZ = 23.0
k = Kit(); k.box(6, 334, 50, 430, BZ - 1.6, BZ, BOARD, c=.1); k.obj("board")
k = Kit()
def dimm(x, y0, L_=133.0):
    k.box(x - 3.2, x + 3.2, y0 - 6, y0 + L_ + 6, BZ, BZ + 8.5, PLAST, c=.4)
    for e, s_ in ((y0 - 4.5, -1), (y0 + L_ + 4.5, 1)): k.box(x - 2.6, x + 2.6, e - 3.0, e + 3.0, BZ + 6, BZ + 25, PALE, c=.7); k.box(x - 3.2, x + 3.2, e + s_ * 1 - 3.4, e + s_ * 1 + 3.4, BZ + 23, BZ + 27, PALE, c=.9)
    k.box(x - .65, x + .65, y0, y0 + L_, BZ + 4, BZ + 35, BOARD, c=.12)
    for i in range(9): y = y0 + 10 + 13.4 * i + (4 if i > 4 else 0); k.box(x - 1.75, x + 1.75, y - 4.8, y + 4.8, BZ + 16, BZ + 29.5, EPOXY, c=.18)
    for i in range(18): y = y0 + 6 + 7.0 * i; k.box(x - 1.1, x + 1.1, y - .6, y + .6, BZ + 31.2, BZ + 32.4, TIN, c=.1)
for i in range(6): dimm(40.0 + 9.4 * i, 104)
for i in range(6): dimm(200.0 + 9.4 * i, 104)
def sink(x0, x1, y0, y1, ztop):
    k.box(x0 - 2, x1 + 2, y0 - 2, y1 + 2, BZ + 10, BZ + 15.5, STEEL, c=.5); k.box(x0 + 8, x1 - 8, y0 + 8, y1 - 8, BZ, BZ + 10, PLAST, c=.4); n = int((x1 - x0) / 3.6)
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        if i in (0, n) or True: k.box(x - .35, x + .35, y0, y1, BZ + 15, ztop, FIN, c=.12)
    for x in (x0 + 7, x1 - 7):
        for y in (y0 + 7, y1 - 7): k.at(x, y, BZ + 15); k.lathe([(0, 4.6), (ztop - BZ - 18, 4.6), (ztop - BZ - 17.4, 4.2), (ztop - BZ - 17.4, 2.0), (ztop - BZ - 21, 1.9)], DARKM, seg=28); k.at()
sink(104, 186, 112, 206, 75.0); sink(264, 330, 112, 206, 75.0)
rb = random.Random(3)
def on(fn, x, y, rz=0.0, *a, **kw): k.at(x, y, BZ, rz); fn(k, *a, **kw); k.at()
for i in range(9): on(can, 42 + 10.4 * i, 88, rb.uniform(0, 6), 8.0, 11.5)
for i in range(20): on(choke, 40 + 13.5 * i, 258, 0, 10.0, 6.4)
for i in range(11): on(can, 34 + 10.2 * i, 274, rb.uniform(0, 6), 8.0, 12.0)
on(ic, 70, 310, 0, 26, 26, 2.4); on(ic, 150, 320, 0, 32, 32, 3.0)
for i in range(12): k.box(130 + 3.6 * i, 130.8 + 3.6 * i, 300, 340, BZ + 3, BZ + 26, FIN, c=.1)
for i in range(60): on(chip2, rb.uniform(20, 320), rb.choice([rb.uniform(56, 64), rb.uniform(200, 215), rb.uniform(255, 400)]), rb.choice([0, math.pi / 2]), 2.0, 1.25, 1.2, MLCC)
for i in range(4): k.box(180 + 34 * i, 186 + 34 * i, 250, 340, BZ, BZ + 11, PLAST if i % 2 else PALE, c=.5)
# the power terminal behind the fans: a moulded block with two steel studs
k.box(112, 150, 50, 70, BZ, 50, PLAST, c=1.0)
for x in (121, 141): k.at(x, 60, 50); nut(k, 0, 4.0, 9.5, x, STEEL); k.lathe([(4, 2.6), (15.0, 2.6), (15.8, 1.9)], STEEL, seg=24); k.at()
for i in range(2):                                               # the power units at the back: vented faces, screws, a label-free lid with ribs
    x0, x1 = 300 + 69 * i, 366 + 69 * i; k.box(x0, x1, 262, LEN, 3, 58, DARKM, c=.8, edge=ZEDGE)
    for a in range(9):
        for b in range(4): k.prism(rot_out(x0 + 7 + 6 * a, x0 + 11 + 6 * a, 12 + 11 * b, 20 + 11 * b, 1.9, 4), 261.6, 262.1, 'y', HOLE, c=0)
    for a in (0, 1): k.box(x0 + 9 + 26 * a, x0 + 31 + 26 * a, 284, LEN - 20, 57.6, 59.0, DARKM, c=.6)
    for a in (x0 + 5, x1 - 5): k.at(a, 268, 58); k.lathe([(0, 2.4), (1, 2.3), (1.5, 1.4)], SCREW, seg=20); k.at()
k.obj("inside")
k = Kit()                                                          # ribbon cable along the near wall
rp = curve([(22, 58, 30), (22, 60, 50), (22, 70, 66), (22, 96, 70.5), (23, 140, 64), (24, 190, 58), (25, 250, 64), (27, 320, 52), (30, 390, 40), (30, 440, 40)], 1.6); rows = []
nw = 20; pit = 1.05
for i, p in enumerate(rp):
    tn = (rp[min(i + 1, len(rp) - 1)] - rp[max(i - 1, 0)]).normalized(); up = Vector((1, 0, 0)).cross(tn).normalized(); tilt = .10 * math.sin(i * .03); sd = (Vector((1, 0, 0)) + up * tilt).normalized(); q = []
    for s_ in (1, -1):
        for j in (range(nw * 4 + 1) if s_ == 1 else range(nw * 4, -1, -1)): u = j / 4 - nw / 2; q.append(tuple(p + sd * u * pit + up * s_ * (.22 + .34 * abs(math.sin(math.pi * j / 4)))))
    rows.append(q)
loft(k, rows, RIBBON); k.box(9, 35, 53, 62, 14, 32, PLAST, c=.6); k.box(8, 36, 54.5, 60.5, 32, 35, PALE, c=.6)
def braid(rr):
    def f(l, a): m, pt = 9, rr * 1.75; u, v = a * m / math.pi / 2 + l / pt, a * m / math.pi / 2 - l / pt; wu, wv = abs(math.sin(math.pi * u)), abs(math.sin(math.pi * v)); over = (math.floor(u) + math.floor(v)) % 2; return rr + rr * .12 * max(wu * (1 if over else .55), wv * (.55 if over else 1)) ** .8
    return f
for i, (pts, rr, m) in enumerate((([(121, 62, 58), (122, 74, 74), (128, 92, 83), (146, 134, 86), (178, 188, 84), (222, 236, 74), (262, 262, 60), (296, 300, 52), (310, 345, 46)], 3.3, CORD), ([(141, 62, 58), (144, 76, 75), (156, 98, 83), (184, 140, 85), (222, 186, 82), (258, 226, 74), (286, 246, 62), (330, 252, 46), (344, 262, 36)], 3.3, CORD2),
        ([(46, 262, 30), (52, 272, 56), (76, 290, 76), (130, 300, 82), (210, 292, 74), (290, 262, 50)], 2.8, CORD), ([(226, 246, 30), (222, 262, 60), (196, 284, 84), (140, 316, 84), (90, 350, 66), (60, 420, 50)], 2.8, CORD2))): loft(k, along(curve(pts, .8), braid(rr), 72), m)
for x in (121, 141): k.box(x - 6, x + 6, 55, 66, 54.1, 55.7, STEEL, c=.4)
k.obj("cables")

# ── the earth terminal: the one piece of brass ───────────────────────────────
k = Kit(); k.at(POST[0], POST[1], TOP); nut(k, 0, 3.0, 13.0, .3, STEEL)
k.lathe([(3.0, 6.6), (3.4, 7.2), (5.4, 7.2), (5.9, 6.7), (6.1, 3.9), (12.6, 3.9), (12.8, 6.6)], BRASS, seg=72, cap=False)
ZK, n = 12.8, 144
def flute(a, d): q = (a * 18 / (2 * math.pi)) % 1.0; return d * (max(0.0, 1 - abs(q - .5) / .24) ** .7 if abs(q - .5) < .24 else 0.0)
rows = [[((r_ - flute(2 * math.pi * j / n, d)) * math.cos(2 * math.pi * j / n), (r_ - flute(2 * math.pi * j / n, d)) * math.sin(2 * math.pi * j / n), ZK + z) for j in range(n)] for z, r_, d in ((0, 6.4, 0), (.5, 7.3, 0), (1.1, 7.8, .1), (1.8, 7.9, .7), (10.2, 7.9, .7), (10.9, 7.8, .1), (11.5, 7.3, 0), (11.9, 6.4, 0), (12.0, 5.6, 0), (11.7, 5.2, 0), (11.7, 3.4, 0), (12.0, 3.2, 0), (14.6, 3.1, 0), (15.2, 2.6, 0), (15.4, 1.6, 0))]
loft(k, rows, BRASS); k.at(); post = k.obj("earth_terminal")

# ── crocodile clips: two pressed jaws, a spring, a rubber boot each ──────────
def clip(name, tip, back, rub, gap=7.0, roll=0.0):
    """tip: the point gripped; back: where the lead leaves. The jaws close on something `gap` thick."""
    tip, back = Vector(tip), Vector(back); ax = (tip - back).normalized(); up = Vector((0, 0, 1)); sd = up.cross(ax).normalized(); up = ax.cross(sd); M = Matrix.Translation(tip) @ Matrix((ax, sd, up)).transposed().to_4x4() @ Matrix.Rotation(roll, 4, 'X')
    k = Kit(); k.T = M                                             # local: x towards the tip, jaws open along y
    for s_ in (-1, 1):
        g = gap / 2; out = [(4.0, s_ * (g + .1)), (4.0, s_ * (g + 1.0)), (1.0, s_ * (g + 2.0)), (-9, s_ * (g + 2.4)), (-18, s_ * 4.4), (-34, s_ * 3.4), (-34, s_ * 2.4), (-18, s_ * 3.2), (-9, s_ * (g + 1.2)), (-5, s_ * (g + .9))] + [(-4 + 1.6 * i + (.8 if i % 1 else 0), s_ * (g + (.7 if i % 2 else 0.0))) for i in range(5)]
        flat(k, out, -3.0, 3.0, STEEL, c=.25, edge=STEEL)
    k.at(); k.T = M @ Matrix.Translation((-19, 0, 0)); k.lathe([(-3.6, 1.6), (-3.2, 2.0), (3.2, 2.0), (3.6, 1.6)], STEEL, seg=20); k.T = M
    rows = []
    for x, w, h in ((-13, 5.6, 4.0), (-13.4, 6.4, 4.8), (-15, 6.6, 5.0), (-24, 5.9, 4.7), (-34, 5.0, 4.2), (-41, 4.0, 3.6), (-42, 3.4, 3.1), (-43, 3.9, 3.5), (-44, 3.4, 3.1), (-45, 3.7, 3.3), (-46, 3.2, 2.9), (-47, 3.4, 3.1), (-50, 2.5, 2.4)): rows.append([(x, w * math.copysign(abs(math.cos(2 * math.pi * j / 48)) ** .8, math.cos(2 * math.pi * j / 48)), h * math.copysign(abs(math.sin(2 * math.pi * j / 48)) ** .8, math.sin(2 * math.pi * j / 48))) for j in range(48)])
    loft(k, rows, rub); k.at(); k.obj(name); return tuple(M @ Vector((-48, 0, 0))), -ax
CB, CBd = clip("clip_black", (POST[0], POST[1], TOP + 9.4), (60, 4, TOP + 17), RUBK, gap=7.6)
CR, CRd = clip("clip_red", (141, 60, 61.5), (176, 24, 80), RUBR, gap=5.2)

# ── the meter, standing on its leg on the cart ───────────────────────────────
MZ = Matrix.Translation((MET[0], MET[1], CART)) @ Matrix.Rotation(MYAW, 4, 'Z') @ Matrix.Scale(.84, 4); MM_ = MZ @ Matrix.Rotation(MTILT, 4, 'X')
MW, MH, MD = 37.0, 136.0, 30.0; k = Kit(); k.T = MM_
k.prism(shape([(-MW + 1.5, 0), (MW - 1.5, 0), (MW, 92), (MW + 1.5, 100), (MW + 1.5, MH), (-MW - 1.5, MH), (-MW - 1.5, 100), (-MW, 92)], [9, 9, 14, 14, 10, 10, 14, 14], 20), -MD, 0, 'y', HOLST, c=2.4)
k.prism(shape([(-MW + 5, 5), (MW - 5, 5), (MW - 4, MH - 5.5), (-MW + 4, MH - 5.5)], 6), -MD - .9, -MD + 1, 'y', FASCIA, c=.6)
for s_ in (-1, 1):
    for z in (24, 32, 40, 48, 56): a, b = sorted((s_ * (MW - 1.6), s_ * (MW + .8))); k.box(a, b, -MD + 5, -5, z, z + 4, HOLST, c=.8)        # grip ribs
holed(k, shape([(-29, 88), (29, 88), (29, 127), (-29, 127)], 3.5), shape([(-25.5, 91.5), (25.5, 91.5), (25.5, 123.5), (-25.5, 123.5)], 1.2), (0, 107.5), -MD - 2.0, -MD - .4, 'y', DIALM, ch=.5)
k.prism(shape([(-25.8, 91.2), (25.8, 91.2), (25.8, 123.8), (-25.8, 123.8)], 1.2), -MD - 1.45, -MD - 1.35, 'y', CLEAR, c=0)
o = k.T.copy(); k.T = o @ facing(0, -MD - .8, 52, 'y')
k.lathe([(0, 19.5), (1.4, 19.5), (2.0, 18.9), (2.0, 17.8), (1.6, 17.2)], DIALM, seg=96)
k.lathe([(1.6, 15.6), (2.4, 16.2), (6.0, 15.6), (6.8, 14.9), (7.0, 13.8)], DIALM, seg=96)
k.T = k.T @ Matrix.Rotation(.62, 4, 'Z'); k.box(-3.6, 3.6, -15.0, 15.0, 6.5, 13.0, DIALM, c=1.4); k.box(-.7, .7, 7.5, 14.4, 12.9, 13.15, INK, c=.05); k.T = o @ facing(0, -MD - .92, 52, 'y')
for i in range(13):                                               # plain strokes round the dial
    an = math.radians(-60 + 25 * i); c, s_ = math.cos(an), math.sin(an); r0, r1, w = 22.0, (25.4 if i % 3 else 27.0), .42
    k.add([(r0 * c - w * s_, r0 * s_ + w * c, .05), (r0 * c + w * s_, r0 * s_ - w * c, .05), (r1 * c + w * s_, r1 * s_ - w * c, .05), (r1 * c - w * s_, r1 * s_ + w * c, .05)], [(0, 1, 2, 3)], INK)
k.T = o
for i in range(3): k.prism(rot_out(-25 + 19 * i, -13 + 19 * i, 79, 83.5, 2.0), -MD - 2.2, -MD, 'y', PALE if i == 1 else DIALM, c=.5)
JZ = 15.0; JX = (-19.0, 0.0, 19.0)
for x in JX: k.T = o @ facing(x, -MD - .8, JZ, 'y'); k.lathe([(0, 6.6), (1.0, 6.6), (1.5, 6.1), (1.5, 4.7), (-.5, 4.5)], DIALM, seg=48); k.lathe([(.05, 4.4), (.06, .1)], HOLE, seg=32)
def plug(x, rub):
    k.T = o @ facing(x, -MD - .8, JZ, 'y'); k.lathe([(.2, 4.2), (4.0, 4.2), (4.2, 5.2), (13.5, 5.2), (14.5, 4.7), (20.0, 3.5), (20.6, 2.9), (21.6, 3.3), (22.6, 2.8), (23.6, 3.1), (24.6, 2.4)], rub, seg=40); return tuple(o @ Vector((x, -MD - 23.0, JZ))), (o.to_3x3() @ Vector((0, -1, 0))).normalized()
PB, PBd = plug(-19.0, RUBK); PR_, PRd = plug(0.0, RUBR)
k.T = MZ; k.prism([(28, 92), (31, 93), (74, 3), (74, .3), (69, .3)], -20, 20, 'x', FASCIA, c=.6); k.at(); meter = k.obj("meter")
# the display and its trace: own objects in the meter's frame, so that they can change
def framed(name, M, kit): ob = kit.obj(name); ob.matrix_world = Matrix.Translation(M.translation * MM) @ M.to_3x3().to_4x4(); return ob
k = Kit(); quad(k, (-25.6, 0, 91.4), (25.6, 0, 91.4), (25.6, 0, 123.6), (-25.6, 0, 123.6), LCD); lcd = framed("lcd", MM_ @ Matrix.Translation((0, -MD - 1.0, 0)), k)
NT = 240; k = Kit(); k.add([(-24.6 + 49.2 * i / (NT - 1), 0, 107 + s_) for s_ in (-.5, .5) for i in range(NT)], [(i, i + 1, i + 1 + NT, i + NT) for i in range(NT - 1)], 0); trace = framed("trace", MM_ @ Matrix.Translation((0, -MD - 1.15, 0)), k); LATE.pop()
TRM = glow_mat("trace_light", "#101512", 1.0); trace.data.materials.append(TRM); trace.color = (.50, .80, .62, 1)
def signal(s):                                                    # seconds; period 5: a step that rings and settles
    s = s % 5.0; rise = 1 / (1 + math.exp(-(s - .18) * 60)); fall = 1 / (1 + math.exp(-(s - 2.9) * 5)); return .55 * rise * math.exp(-1.7 * max(0, s - .18)) * math.sin(2 * math.pi * 1.9 * (s - .18)) + .34 * rise * (1 - math.exp(-3 * max(0, s - .18))) * (1 - fall)
def set_trace(f):
    T = 10.0 * (f - 1) / NF; z = np.array([signal(T + 5.0 - (1 - i / (NT - 1)) * 3.2) for i in range(NT)]) * 17.0 - 2.5 + 107.0; x = np.linspace(-24.6, 24.6, NT)
    dz, dx = np.gradient(z), np.gradient(x); l = np.hypot(dz, dx); nx, nz = -dz / l * .42, dx / l * .42
    co_ = np.concatenate([np.stack([x - nx, 0 * x, z - nz], 1), np.stack([x + nx, 0 * x, z + nz], 1)]) * MM; trace.data.vertices.foreach_set("co", co_.astype(np.float32).ravel()); trace.data.update(); trace.update_tag()

# ── the leads: the shape is a function of the frame ──────────────────────────
LEADS = []
def lead(name, pts, sway, mat, seed, r_=1.75):
    """pts: control points; sway: how far each one moves, in millimetres, along (x, y, z)."""
    ns, ng = 14, 26; LEADS.append((name, [Vector(p) for p in pts], [Vector(s_) for s_ in sway], seed, r_, ns, ng)); k = Kit(); P = shape_lead(LEADS[-1], 1)
    k.add(P, [(i * ns + j, i * ns + (j + 1) % ns, (i + 1) * ns + (j + 1) % ns, (i + 1) * ns + j) for i in range(len(P) // ns - 1) for j in range(ns)], mat, smooth=True); LEADS[-1] += (k.obj(name),)
def shape_lead(L_, f):
    _, pts, sw, seed, r_, ns, ng = L_[:7]; a = 2 * math.pi * (f - 1) / NF; P = []
    for i, (p, s_) in enumerate(zip(pts, sw)): w = .50 * math.sin(13 * a + seed) + .32 * math.sin(16 * a + 2.1 * seed + .5) + .18 * math.sin(5 * a + seed); v = .5 * math.sin(11 * a + 1.3 * seed) + .3 * math.sin(16 * a + seed); P.append(p + Vector((s_.x * w, s_.y * v, s_.z * (w + v) / 2)))
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1:i + 3]
        for j in range(ng): t = j / ng; C.append(.5 * ((2 * p1) + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (3 * p1 - 3 * p2 + p3 - p0) * t ** 3))
    C.append(P[-2]); out = []; nr = None
    for i, p in enumerate(C):
        t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = Vector((.2, .3, 1)).cross(t).normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); out += [tuple(p + (nr * math.cos(q) + bn * math.sin(q)) * r_) for q in (2 * math.pi * j / ns for j in range(ns))]
    return out
def set_leads(f):
    for L_ in LEADS: ob = L_[7]; ob.data.vertices.foreach_set("co", (np.array(shape_lead(L_, f), np.float32) * MM).ravel()); ob.data.update(); ob.update_tag()
def ext(p, d, l): return tuple(Vector(p) + Vector(d) * l)
O_ = (0, 0, 0); FL = CART + 1.8
lead("lead_black", [CB, ext(CB, CBd, 12), (84, -12, TOP + 2), (92, -25, 34), (97, -38, 0), (108, -62, FL + 2), (126, -100, FL), ext(PB, PBd, 16), PB], [O_, (0, .3, .3), (1.4, 1.6, 1.0), (3.2, 2.6, .4), (2.2, 1.6, .2), (.3, .3, 0), O_, O_, O_], RUBK, .4)
lead("lead_red", [CR, ext(CR, CRd, 12), (182, 2, 84), (176, -24, 62), (150, -48, 24), (134, -66, -10), (134, -96, FL), (146, -128, FL), ext(PR_, PRd, 14), PR_], [O_, (0, .3, .3), (.8, 1.2, .8), (1.8, 2.2, .4), (2.4, 2.2, .4), (.8, .8, .2), O_, O_, O_, O_], RUBR, 2.2)

# ── the cart: folded steel top with a raised rim; screwdriver, dish of screws, cloth ─
k = Kit(); CX0, CX1, CY0, CY1 = -150.0, 560.0, -330.0, 210.0
k.box(CX0, CX1, CY0, CY1, CART - 2, CART, CARTM, c=.4)
for a, b, c, d in ((CX0 - 2, CX0, CY0, CY1), (CX0, CX1, CY1, CY1 + 2)): k.box(a, b, c, d, CART - 40, CART + 9, CARTM, c=.6, edge=ZEDGE)
k.obj("cart")
k = Kit(); a = Vector((18, -92, CART)); b = Vector((112, -30, CART))
def driver(k, p, yaw):
    """A plain screwdriver lying down: fluted handle, ferrule, round shaft, ground tip."""
    k.T = Matrix.Translation(p) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Scale(.82, 4) @ Matrix.Translation((0, 0, 10.6)) @ Matrix.Rotation(math.radians(4.2), 4, 'Y') @ Matrix.Rotation(math.pi / 2, 4, 'Y'); n = 96; rows = []
    for z, r_, d in ((0, 5.5, 0), (.6, 8.0, 0), (2.4, 9.8, .2), (6, 10.6, .9), (30, 10.4, 1.3), (52, 9.4, 1.2), (66, 7.6, .6), (74, 6.6, 0), (82, 7.2, 0), (88, 7.6, 0), (92, 6.6, 0), (93, 5.0, 0)): rows.append([((r_ - d * (.5 - .5 * math.cos(6 * q)) ** 2) * math.cos(q), (r_ - d * (.5 - .5 * math.cos(6 * q)) ** 2) * math.sin(q), z) for q in (2 * math.pi * j / n for j in range(n))])
    loft(k, rows[:5], HANDLE, cap=True); loft(k, rows[4:8], GRIP, cap=False); loft(k, rows[7:], HANDLE)
    k.lathe([(92, 4.6), (97, 4.6), (97.6, 4.2), (98, 3.1), (186, 3.1), (188, 3.0), (197, 1.6), (199, .9)], STEEL, seg=40); k.at()
driver(k, (84, -114, CART), math.radians(133)); k.obj("screwdriver")
k = Kit(); k.at(-57, -13, CART)                                  # a shallow steel dish
k.lathe([(0, 33), (.8, 36.5), (3, 38.6), (9, 40.4), (10.6, 41.2), (11.4, 42.4), (11.0, 43.2), (10.2, 43.0), (9.9, 41.8), (9.0, 39.2)][:7] + [(11.9, 42.6), (11.8, 41.4), (10.4, 40.2), (8, 39.2), (3.2, 37.6), (1.8, 35.5), (1.4, 32), (1.4, .1)], DISH, seg=120, cap=False)
rs = random.Random(8); put = []
def bolt(k, L_):
    k.lathe([(0, 1.4), (.1, 3.0), (1.6, 3.1), (2.3, 2.5), (2.5, 1.5)], SCREW, seg=28); st = [((3.1 * (.50 if i % 2 else .34)) * math.cos(math.pi * i / 6), (3.1 * (.50 if i % 2 else .34)) * math.sin(math.pi * i / 6), 2.52) for i in range(12)]; k.add(st, [tuple(range(12))], HOLE)
    pr = [(0, 1.45)]; z = -.4
    while z > -L_: pr += [(z, 1.45), (z - .25, 1.12), (z - .5, 1.45)]; z -= .55
    k.lathe(pr + [(-L_ - .5, .9)], SCREW, seg=20)
for i in range(60):
    if len(put) >= 13: break
    q, an = 28 * math.sqrt(rs.random()), rs.uniform(0, 6.28); x, y = q * math.cos(an), q * math.sin(an)
    if any(math.hypot(x - a_, y - b_) < 8.6 for a_, b_ in put): continue
    put.append((x, y)); rz = rs.uniform(0, 6.28); k.T = Matrix.Translation((-57 + x, -13 + y, CART + 1.5 + 2.55)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(math.pi / 2 + .13, 4, 'Y') @ Matrix.Rotation(rs.uniform(0, 6), 4, 'Z'); bolt(k, 7.0)
k.at(); k.obj("dish")
def folded(name, w, d, layers, th, loc, rz, seed):
    """A cloth folded over and over: one continuous sheet, seen as a zigzag from its side, soft at the folds."""
    P = []; r_ = th * .62; n = 26
    for i in range(layers):
        z = th / 2 + i * th * 1.18; y0, y1 = (0, d - 1.5 * i) if i % 2 == 0 else (d - 1.5 * (i - 1), 0 + 1.2 * i)
        for j in range(n): u = j / (n - 1); P.append((y0 + (y1 - y0) * u, z))
        if i < layers - 1:
            s_ = 1 if i % 2 == 0 else -1
            for j in range(1, 8): q = -math.pi / 2 + math.pi * j / 8; P.append((y1 + s_ * th * .9 * math.cos(q), z + th * .59 * (1 + math.sin(q))))
    P = [Vector((0, *p)) for p in P]; nx = 60; k = Kit(); vs = []; m = len(P)
    r = random.Random(seed); ph = [r.uniform(0, 6.28) for _ in range(6)]
    for s_ in (-1, 1):
        for i, p in enumerate(P):
            t = (P[min(i + 1, m - 1)] - P[max(i - 1, 0)]).normalized(); nm = Vector((0, -t.z, t.y)); q = p + nm * s_ * th * .40
            for j in range(nx): x = -w / 2 + w * j / (nx - 1); h = q.z / (th * layers * 1.2); ed = 2.2 * math.sin(p.z * 1.1 + ph[0]) * (1 if j > nx / 2 else -1) * (2 * abs(j / (nx - 1) - .5)) ** 6; w_ = 2.3 * h * (math.sin(x * .055 + ph[1] + p.y * .03) + .6 * math.sin(p.y * .09 + ph[2] - x * .02) + .4 * math.sin(x * .13 + p.y * .11 + ph[3])); vs.append((x + ed, q.y + 1.2 * math.sin(x * .05 + ph[4] + h * 3), max(.05, q.z + w_ + 1.2 * h)))
    fs = [(sd * m * nx + i * nx + j, sd * m * nx + i * nx + j + 1, sd * m * nx + (i + 1) * nx + j + 1, sd * m * nx + (i + 1) * nx + j) for sd in (0, 1) for i in range(m - 1) for j in range(nx - 1)]
    rim = [j for j in range(nx)] + [i * nx + nx - 1 for i in range(1, m)] + [(m - 1) * nx + j for j in range(nx - 2, -1, -1)] + [i * nx for i in range(m - 2, 0, -1)]
    k.at(*loc, rz); k.add(vs, fs + [(rim[i], rim[(i + 1) % len(rim)], rim[(i + 1) % len(rim)] + m * nx, rim[i] + m * nx) for i in range(len(rim))], CLOTH, smooth=True); k.at(); return k.obj(name)
folded("cloth", 96, 72, 7, 2.5, (-98, 66, CART), -.35, 4)

MATS = [MF[n]() for n in NAMES]
for me, idx in LATE:
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update()

# ── the rack it came from, its neighbour, the aisle ──────────────────────────
def soft(name, col, rough, met, kit):                             # only ever seen far out of focus
    o = kit.obj(name); LATE.pop(); o.data.materials.append(plain(name, col, rough, met)); return o
P_ = Kit(); H_ = Kit(); U_ = Kit(); V_ = Kit(); D_ = Kit(); E_ = Kit(); LIGHTS = []; rr = random.Random(21)
def rack(x0, slots):
    for a in (x0 - 40, x0 + 449):
        P_.box(a, a + 31, RY, RY + 60, -700, 900, 0, c=1.5)
        for i in range(-20, 28): z = 22.2 * i; H_.box(a + 11, a + 20, RY - .4, RY + 1, z - 4.6, z + 4.6, 0, c=.2)
    for z0, z1, kind in slots:
        if kind == 'gap': continue
        x1 = x0 + 445; U_.box(x0 + 1, x1, RY - 3, RY + 200, z0, z1, 0, c=1.2); h = z1 - z0
        for a in (x0 - 28, x1 + 2): U_.box(a, a + 26, RY - 4, RY - 1, z0, z1, 0, c=.8)
        for a in (x0 + 10, x1 - 22): E_.tube([(a + 6, RY - 3, z0 + h * .18), (a + 6, RY - 24, z0 + h * .22), (a + 6, RY - 28, z0 + h * .5), (a + 6, RY - 24, z0 + h * .78), (a + 6, RY - 3, z0 + h * .82)], 4.0, 0, seg=16)
        for j in range(4): a = x0 + 46 + 92 * j; [V_.box(a, a + 80, RY - 5, RY - 2.5, z0 + h * (.14 + .125 * q), z0 + h * (.14 + .125 * q + .075), 0, c=.8) for q in range(6)]
def turn(M):
    for K_ in (P_, H_, U_, V_, E_): K_.T = M
rack(0, [(-90, -4, 's'), (-180, -92, 's'), (86, 172, 's'), (176, 262, 's')])
AISLE = Matrix.Translation((1150 - RY, 2700, 0)) @ Matrix.Rotation(-math.pi / 2, 4, 'Z'); turn(AISLE)      # beyond the row's end: a side aisle, its racks face it
for i in range(4): rack(530 * i, [(89 * j - 400, 89 * j - 314, 's') for j in range(11) if (i, j) not in ((1, 5), (3, 6), (2, 3))])
turn(Matrix.Identity(4))
D_.box(-8, 448, RY + 290, RY + 300, -700, 900, 0, c=1); D_.box(1500, 1510, 500, 3500, -700, 900, 0, c=1)
soft("posts", "#4a5257", 0.40, 0.6, P_); soft("post_holes", "#050606", 0.8, 0.0, H_); soft("units", "#2b3135", 0.45, 0.3, U_); soft("vents", "#0b0d0f", 0.6, 0.0, V_); soft("rack_dark", "#060708", 0.9, 0.0, D_); soft("unit_handles", "#8b9296", 0.3, 0.9, E_)
q = Kit(); q.box(-3000, 480, RY + 305, RY + 330, -900, 1500, 0, c=1); q.box(480, 4000, 3600, 3620, -900, 1500, 0, c=1); soft("back_wall", "#0c0e10", 0.8, 0.0, q)
GLOWM = glow_mat("status_light", "#0b0c0c", 1.0)
def light(M, x, z, col, k_, cyc, ph, r_=3.4):
    q = Kit(); q.T = M @ Matrix.Translation((x, RY - 5, z)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); q.lathe([(0, r_), (2, r_), (3, r_ * .7)], 0, seg=24); q.at(); o = q.obj("status"); LATE.pop(); o.data.materials.append(GLOWM); LIGHTS.append((o, col, k_, cyc, ph))
GRN, AMB, I4 = (.16, 1.0, .42), (1.0, .50, .08), Matrix.Identity(4)
for M, x, z, c, k_, cyc, ph, r_ in ((I4, 34, 100, GRN, 1.6, 2, .3, 3.2), (I4, 268, 99, AMB, 1.5, 1, 1.9, 3.2), (I4, 290, 99, GRN, 1.6, 3, 4.0, 3.2), (AISLE, 1500, -22, GRN, 2.6, 2, 2.6, 7), (AISLE, 1560, -110, GRN, 2.4, 3, 5.2, 7), (AISLE, 1650, -22, AMB, 2.2, 1, 3.3, 7), (AISLE, 1740, -200, GRN, 2.4, 2, .8, 7), (AISLE, 1760, -22, GRN, 2.4, 1, 4.4, 7), (AISLE, 1850, -110, GRN, 2.2, 3, 1.4, 7), (AISLE, 1880, -22, GRN, 2.2, 2, 5.0, 7)): light(M, x, z, c, k_, cyc, ph, r_)
def level(cyc, ph, f): return .35 + .65 * (.5 - .5 * math.cos(2 * math.pi * cyc * (f - 1) / NF + ph)) ** 1.3
def set_lights(f):
    for o, c, k_, cyc, ph in LIGHTS: v = k_ * level(cyc, ph, f); o.color = (c[0] * v, c[1] * v, c[2] * v, 1); o.update_tag()

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.77, 0.52), 2.8, 80, (-260, -170, 420), (70, 20, 40), sy=90, spread=50)          # the work lamp, warm, from the left and above
area("glint", (1.0, 0.86, 0.68), 0.35, 240, (330, -520, 260), (90, 0, 30), sy=60, spread=70)
area("inside", (1.0, 0.82, 0.60), 0.9, 60, (20, 250, 330), (72, 190, 50), sy=90, spread=45)              # the work lamp's spill on the memory
area("rim", (0.56, 0.76, 1.0), 2.4, 300, (330, 400, 420), (110, 90, 50), sy=140, spread=100)
area("fill", (0.60, 0.79, 1.0), 0.35, 500, (-420, -700, 160), (60, 0, 20), sy=300)
area("room_lamp", (0.62, 0.80, 1.0), 2.2, 200, (620, -60, 420), (330, RY, 90), sy=100, spread=80)
area("aisle_lamp", (0.62, 0.80, 1.0), 22.0, 500, (560, 700, 800), (1150, 1050, -80), sy=200, spread=90)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.0125, 0.014, 1.0)

# ── motion ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 85; cam.dof.aperture_fstop = 7.1; EL, DIST = math.radians(12.3), 930.0
AIM, FOCUS = Vector((84.0, -28.0, 53.5)), Vector((40.0, 2.0, 40.0))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yw, el, di = YAW + math.radians(1.9) * math.sin(ph), EL + math.radians(0.8) * push, DIST - 26.0 * push
    loc = AIM + di * Vector((-math.sin(yw) * math.cos(el), -math.cos(yw) * math.cos(el), math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM
def fan_at(f, i=0): return 0.35 + .77 * i - 2 * math.pi * FAN_TURNS * (f - 1) / NF
def set_state(f): set_trace(f); set_leads(f); set_lights(f)
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, %.2e rad; fans %.6f turns, %.2f deg a frame, blade pitch %.2f deg" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(a[1], b[1])), (fan_at(1) - fan_at(NF + 1)) / 2 / math.pi, 360 * FAN_TURNS / NF, 360 / BLADES))
    print("leads |301-1| %.2e mm; trace %.2e; lights %.2e" % (max((Vector(p) - Vector(q)).length for L_ in LEADS for p, q in zip(shape_lead(L_, 1), shape_lead(L_, NF + 1))), max(abs(signal(5 - s_ / 10) - signal(15 - s_ / 10)) for s_ in range(32)), max(abs(level(c, p, 1) - level(c, p, NF + 1)) for _, _, _, c, p in LIGHTS))); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for i, o in enumerate(fans): o.rotation_euler = (0, fan_at(f, i), 0); o.keyframe_insert("rotation_euler", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False                             # meshes change every frame
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 4; cy.transmission_bounces = 2; cy.transparent_max_bounces = 6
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
    sc.frame_set(f); set_state(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
