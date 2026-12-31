"""control-room-gauges, Blender Cycles: a large round panel gauge on a worn grey-green operator's console, a power control room at night behind.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). One cause drives everything that moves, the load on the network:
  - a breaker closes on the wall mimic board (two lamps change over within 8 frames), the load climbs, and later it drops again;
  - the hero needle follows it with the overshoot of a real movement; the two small gauges answer in their own way;
  - the strip-chart recorder feeds paper at a constant speed, its pen rides the same load;
  - the trend lines on the monitors draw on from the right with the same three values;
  - the camera, a small closed ellipse keyed on every frame.
No switch, knob or toggle moves: nobody is there to turn it. Gold appears once: the lit amber lamp.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check every moving value at frames 1 and 301 and stop.

The console is authored in millimetres (x along it, y away from the operator, z up, origin on the fold between slope and top), the room in
metres on the same axes. All shapes are built here from code; tex/*.png are drawn on every run. No logos, digits or letters.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1); ap.add_argument("--border", default="")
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
# ── sizes and frames ─────────────────────────────────────────────────────────
DECK = 0.97                                                        # height of the console's flat top, metres
SLOPE = math.radians(38)
PX0, PX1, SL, DY = -420.0, 760.0, 235.0, 150.0                     # the folded sheet: ends, length of the slope, depth of the top
BASE = Matrix.Translation((0, 0, DECK))
T3 = lambda *p: Matrix.Translation(p)
def RX(a): return Matrix.Rotation(a, 4, 'X')
def RY(a): return Matrix.Rotation(a, 4, 'Y')
def RZ(a): return Matrix.Rotation(a, 4, 'Z')
SF = RX(SLOPE)                                                     # the slope's own frame: x right, y up the slope, z out of it
def mm_m(M): M = M.copy(); M.translation = M.translation * MM; return M
def put(o, M=Matrix.Identity(4)): o.matrix_world = BASE @ mm_m(M); return o
def fil(prof, r, mats, edge, n=4):
    """Rounds the corners of a turned profile; the rounded rings get the edge material."""
    P = [Vector((p[1], p[0])) for p in prof]; o, m = [P[0]], []
    for i in range(1, len(P) - 1):
        a, p, b = P[i - 1], P[i], P[i + 1]; ri = min(r, (a - p).length * .45, (b - p).length * .45); s_, e = p + (a - p).normalized() * ri, p + (b - p).normalized() * ri; m.append(mats[i - 1])
        for k_ in range(n + 1):
            t = k_ / n; o.append(s_ * (1 - t) ** 2 + p * 2 * t * (1 - t) + e * t * t)
            if k_: m.append(edge)
    o.append(P[-1]); m.append(mats[-1]); return [(q.y, q.x) for q in o], m

# ── the load and what follows it ─────────────────────────────────────────────
TAU = 2 * math.pi
def st(u): u = min(1.0, max(0.0, u)); return u * u * u * (u * (u * 6 - 15) + 10)
T_ON, T_OFF = 52, 188                                              # the breaker closes and opens
def load(t):
    t = (t - 1) % NF; p = TAU * t / NF; up = st((t - T_ON) / 50) - st((t - T_OFF) / 54)
    return .25 + .47 * up + .012 * math.sin(3 * p + .6) + .009 * math.sin(7 * p + 2.0) + .02 * up * math.sin(5 * p)
def follow(src, period, zeta):
    """A moving-coil movement: a damped spring pulled by the signal. Run for six loops, the last one is kept, so it closes on itself."""
    w = TAU / period; x, v, sub, out = src(1), 0.0, 10, np.zeros(NF)
    for i in range(NF * 6 * sub): t = 1 + i / sub; (out.__setitem__((i // sub) % NF, x) if i % sub == 0 else None); a = w * w * (src(t) - x) - 2 * zeta * w * v; v += a / sub; x += v / sub
    return out
S0 = follow(load, 32, .22)
S1 = follow(lambda t: .66 - .42 * (load(t - 5) - .25) + .010 * math.sin(TAU * 4 * (t - 1) / NF + 1), 19, .30)       # voltage: sags when the load comes on
S2 = follow(lambda t: .30 + .55 * (load(t - 16) - .25) + .012 * math.sin(TAU * 5 * (t - 1) / NF), 46, .55)           # a slow follower
H_ = [(k_, random.Random(k_).uniform(.5, 1), random.Random(k_ + 99).uniform(0, 6.28)) for k_ in (5, 8, 11, 13, 17, 22, 27)]
SH = np.full(NF, .5)                                               # a steady feeder
def grid_hum(f, sh=0): return sum(a / k_ ** .6 * math.sin(k_ * TAU * (f - 1) / NF + p + sh * k_) for k_, a, p in H_)        # small, uneven swings of a live network
def at(S, f):
    f = (f - 1) % NF; i = int(f); u = f - i; return float(S[i % NF] * (1 - u) + S[(i + 1) % NF] * u)
def breaker(f): t = (f - 1) % NF; return st((t - T_ON + 8) / 8) - st((t - T_OFF + 8) / 8)

# ── drawn wear ───────────────────────────────────────────────────────────────
LAMPS = [(112, -26, "A"), (146, -26, "G"), (180, -26, "W")]        # indicator lamps on the slope: x, up the slope, kind
SELS = [(-66, -52, 38), (12, -58, -42), (92, -72, 40)]             # rotary selectors: x, up the slope, how far turned
TOGS = [(150, -78, 1), (188, -78, -1)]                             # guarded toggles
SMALL = [(252, -56), (358, -56)]                                   # the two small gauges
def ys(v): return v * math.cos(SLOPE)
def hair(d, r, p, q, x, z, l, a, w, v): c = r.uniform(-.25, .25); d.line([p(x + l * t * math.cos(a + c * t), z + l * t * math.sin(a + c * t)) for t in (0, .33, .66, 1)], fill=v, width=max(1, round(w * q)), joint="curve")
AX0, AX1, AY0, AY1 = -260.0, 460.0, -190.0, 152.0
def panel_art():
    """Seen from above. R bare steel (scratches, chips), G hand polish, B grime that settles round fittings."""
    q = 9; sz = (int((AX1 - AX0) * q), int((AY1 - AY0) * q)); im = [Image.new("L", sz, 0) for _ in range(3)]; d = [ImageDraw.Draw(i) for i in im]; r = random.Random(4)
    def p(x, z): return ((x - AX0) * q, (AY1 - z) * q)
    for _ in range(260): hair(d[0], r, p, q, r.uniform(AX0, AX1), r.uniform(AY0, AY1), r.expovariate(1 / 6.0) + 1.5, r.gauss(.4, .9), r.choice([.1, .1, .14]), r.randrange(30, 105))
    for _ in range(14): hair(d[0], r, p, q, r.uniform(-120, 320), r.uniform(-120, 90), r.uniform(6, 18), r.uniform(-.4, 1.1), r.uniform(.16, .26), r.randrange(110, 200))
    fit = [(x, v, 25, 17) for x, v, _ in SELS] + [(x, v, 15, 15) for x, v, _ in LAMPS] + [(x, v, 14, 16) for x, v, _ in TOGS] + [(x, v, 53, 53) for x, v in SMALL]
    for _ in range(90):
        x, v, a, b = r.choice(fit[:8]); t = r.uniform(0, TAU); s = r.uniform(.2, .7); cx, cy = x + (a + abs(r.gauss(0, 2))) * math.cos(t), ys(v + (b + abs(r.gauss(0, 2))) * math.sin(t))
        d[0].polygon([p(cx + s * r.uniform(.5, 1.2) * math.cos(k * 1.05), cy + s * r.uniform(.5, 1.2) * math.sin(k * 1.05)) for k in range(6)], fill=r.randrange(130, 235))
    for x, v, _ in SELS + TOGS:                                    # fingers rub the paint round the switches
        for _ in range(9): cx, cy = r.gauss(x, 15), ys(r.gauss(v - 6, 14)); a, b = p(cx - 14, cy + 10), p(cx + 14, cy - 10); d[1].ellipse((*a, *b), fill=r.randrange(70, 170))
    for x, v, a, b in fit: u, w = p(x - a - 3, ys(v + b + 3)), p(x + a + 3, ys(v - b - 3)); d[2].ellipse((*u, *w), fill=210)
    u, w = p(-62, 66), p(62, 6); d[2].rectangle((*u, *w), fill=230)
    im[0] = im[0].filter(ImageFilter.GaussianBlur(.8)); im[1] = im[1].filter(ImageFilter.GaussianBlur(7 * q)); im[2] = im[2].filter(ImageFilter.GaussianBlur(2.2 * q)); f = os.path.join(TEX, "console.png"); Image.merge("RGB", im).save(f); return f
def ocoord(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def drawn(N, L, f, x0, x1, y0, y1):
    c = ocoord(N); s = N.new("ShaderNodeSeparateXYZ"); L.new(c, s.inputs[0]); k = N.new("ShaderNodeCombineXYZ")
    L.new(rng(N, L, s.outputs[0], x0 * MM, x1 * MM, 0, 1), k.inputs[0]); L.new(rng(N, L, s.outputs[1], y0 * MM, y1 * MM, 0, 1), k.inputs[1])
    t = N.new("ShaderNodeTexImage"); im = bpy.data.images.load(f); im.colorspace_settings.name = 'Non-Color'; t.image = im; t.extension = 'EXTEND'; L.new(k.outputs[0], t.inputs[0])
    q = N.new("ShaderNodeSeparateColor"); L.new(t.outputs[0], q.inputs[0]); return c, s, q.outputs
def hammer(N, L, P, scale):
    """Hammer finish: shallow round dimples a few mm wide that the paint pulled into as it dried."""
    v = N.new("ShaderNodeTexVoronoi"); v.voronoi_dimensions = '2D'; v.feature = 'SMOOTH_F1'; v.inputs["Scale"].default_value = scale; v.inputs["Smoothness"].default_value = 0.55
    w = N.new("ShaderNodeVectorMath"); w.operation = 'ADD'; n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale * .8; L.new(P, n.inputs["Vector"]); m = N.new("ShaderNodeVectorMath"); m.operation = 'SCALE'; m.inputs[3].default_value = .9 / scale
    L.new(n.outputs[1], m.inputs[0]); L.new(P, w.inputs[0]); L.new(m.outputs[0], w.inputs[1]); L.new(w.outputs[0], v.inputs["Vector"]); return v.outputs["Distance"]
ENA, ENB = "#43544e", "#384843"                                    # the grey-green enamel, light and dark
def hammer_mat(name, art=True):
    m, N, L, b = new_mat(name); G = geo(N); P = ocoord(N); sx = N.new("ShaderNodeSeparateXYZ"); L.new(P, sx.inputs[0]); cx = N.new("ShaderNodeCombineXYZ")
    L.new(sx.outputs[0] if art else mth(N, L, 'ADD', sx.outputs[0], sx.outputs[1]), cx.inputs[0]); L.new(mth(N, L, 'ADD', sx.outputs[1] if art else mth(N, L, 'MULTIPLY', sx.outputs[1], .5), sx.outputs[2]), cx.inputs[1]); h = hammer(N, L, cx.outputs[0], 400.0); big = noise(N, L, P, 26.0, 3.0, 0.6)
    k = mix(N, L, rng(N, L, h, 0.15, 0.6, 0.0, 1.0), lin(ENA), lin(ENB)); k = mix(N, L, rng(N, L, big, 0.4, 0.7, 0.0, .45), k, lin("#303e39")); r_ = rng(N, L, big, 0.32, 0.70, 0.42, 0.52); b.inputs["Specular IOR Level"].default_value = 0.38
    k = mix(N, L, dust_on(N, L, P, G, 0.22), k, lin("#8d8a80"))
    if art:
        _, _, (bare, hand, grime) = drawn(N, L, panel_art(), AX0, AX1, AY0, AY1); k = mix(N, L, mth(N, L, 'MULTIPLY', hand, 0.35), k, lin("#2a332e")); k = mix(N, L, mth(N, L, 'MULTIPLY', grime, .55), k, lin("#1f221d")); k = mix(N, L, bare, k, lin("#a7a49d"))
        L.new(rng(N, L, bare, 0, 1, 0, .9), b.inputs["Metallic"]); r_ = mth(N, L, 'ADD', mth(N, L, 'SUBTRACT', r_, mth(N, L, 'MULTIPLY', hand, 0.09)), mth(N, L, 'MULTIPLY', grime, .1)); h = mth(N, L, 'SUBTRACT', h, mth(N, L, 'MULTIPLY', bare, .25))
    L.new(k, b.inputs["Base Color"]); L.new(r_, b.inputs["Roughness"]); bump(N, L, b, h, 0.00030, 0.55); return m
def crackle_mat(name, col, col2, rough=.46):
    """Crackle enamel: the paint shrank into a fine net of soft ridges."""
    m, N, L, b = new_mat(name); G = geo(N); P = ocoord(N); a = noise(N, L, P, 620.0, 2.0, .55); h = rng(N, L, mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', a, .5)), 0, .10, 1, 0); big = noise(N, L, P, 30.0, 3.0, .6)
    k = mix(N, L, h, lin(col2), lin(col)); k = mix(N, L, rng(N, L, big, .42, .7, 0, .4), k, lin(col2)); k = mix(N, L, dust_on(N, L, P, G, .35), k, lin("#8a877d")); L.new(k, b.inputs["Base Color"]); L.new(rng(N, L, big, .3, .7, rough - .04, rough + .07), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = .42
    bump(N, L, b, h, .00016, .5); return m
def dial_mat():
    """Printed enamel face, decades old: warm white, a little browner toward the rim, a few faint foxed areas."""
    m, N, L, b = new_mat("dial"); P = ocoord(N); fl = N.new("ShaderNodeVectorMath"); fl.operation = 'MULTIPLY'; fl.inputs[1].default_value = (1, 1, 0); L.new(P, fl.inputs[0]); ln_ = N.new("ShaderNodeVectorMath"); ln_.operation = 'LENGTH'; L.new(fl.outputs[0], ln_.inputs[0])
    n = noise(N, L, P, 40.0, 4.0, .6); k = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, ln_.outputs["Value"], .030, .068, 0, .75), rng(N, L, n, .3, .7, .5, 1)), lin("#a39e91"), lin("#7c7566")); k = mix(N, L, rng(N, L, n, .55, .75, 0, .25), k, lin("#867e6c"))
    L.new(k, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .55; b.inputs["Specular IOR Level"].default_value = .3; bump(N, L, b, noise(N, L, P, 900.0, 1.0), .00001, .4); return m
def front_fresnel(N, L, ior):
    """Fresnel on the outside only: from behind, the node would treat the thin pane as solid glass and shut the light in."""
    fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = ior; return mth(N, L, 'MULTIPLY', fr.outputs[0], mth(N, L, 'SUBTRACT', 1.0, geo(N).outputs["Backfacing"]))
def glass_mat(name, tint, rad, smear=1.0):
    """Gauge glass: a clear, slightly domed pane. Broad wiped smears and a little dust along the rim scatter light; nothing else."""
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); P = ocoord(N)
    t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (*tint, 1); g = N.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = .10; fr = front_fresnel(N, L, 1.52)
    mx = N.new("ShaderNodeMixShader"); L.new(fr, mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(g.outputs[0], mx.inputs[2])
    mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, .6); mp.inputs["Scale"].default_value = (.45, 1.6, 1); L.new(P, mp.inputs[0]); s_ = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, mp.outputs[0], 32.0, 3.0, .5), .42, .72, 0, 1), rng(N, L, noise(N, L, P, 14.0, 1.0), .4, .62, .1, 1))
    fl = N.new("ShaderNodeVectorMath"); fl.operation = 'MULTIPLY'; fl.inputs[1].default_value = (1, 1, 0); L.new(P, fl.inputs[0]); ln_ = N.new("ShaderNodeVectorMath"); ln_.operation = 'LENGTH'; L.new(fl.outputs[0], ln_.inputs[0]); up = N.new("ShaderNodeSeparateXYZ"); L.new(P, up.inputs[0])
    rim = mth(N, L, 'MULTIPLY', rng(N, L, ln_.outputs["Value"], rad * .90 * MM, rad * MM, 0, 1), rng(N, L, up.outputs[1], .2 * rad * MM, -rad * MM, .05, 1)); rim = mth(N, L, 'MULTIPLY', rim, rng(N, L, noise(N, L, P, 260.0, 3.0, .6), .35, .6, .3, 1))
    d = N.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = lin("#a8a49a"); r2 = N.new("ShaderNodeBsdfGlossy"); r2.inputs["Roughness"].default_value = .38; ha = N.new("ShaderNodeMixShader"); ha.inputs[0].default_value = .5; L.new(d.outputs[0], ha.inputs[1]); L.new(r2.outputs[0], ha.inputs[2])
    m2 = N.new("ShaderNodeMixShader"); L.new(mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s_, .13 * smear), mth(N, L, 'MULTIPLY', rim, .24 * smear)), m2.inputs[0]); L.new(mx.outputs[0], m2.inputs[1]); L.new(ha.outputs[0], m2.inputs[2]); L.new(m2.outputs[0], N["Material Output"].inputs[0]); return m
def lens_mat(name, tint, edge, glowc=None, e=0.0):
    """A lamp's coloured glass, thin and see-through: deeper colour where it is seen edge on; lit, it carries some light itself."""
    m = bpy.data.materials.new(name); m.use_nodes = True; m.cycles.emission_sampling = 'NONE'; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .45
    t = N.new("ShaderNodeBsdfTransparent"); L.new(mix(N, L, lw.outputs["Facing"], [*tint, 1], [*edge, 1]), t.inputs[0]); body = t.outputs[0]
    if glowc:
        em = N.new("ShaderNodeEmission"); L.new(mix(N, L, lw.outputs["Facing"], [*glowc, 1], [glowc[0] * .75, glowc[1] * .42, glowc[2] * .3, 1]), em.inputs[0]); L.new(rng(N, L, lw.outputs["Facing"], 0, .9, e, e * .55), em.inputs[1]); a = N.new("ShaderNodeAddShader"); L.new(body, a.inputs[0]); L.new(em.outputs[0], a.inputs[1]); body = a.outputs[0]
    g = N.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = .10; fr = front_fresnel(N, L, 1.5); mx = N.new("ShaderNodeMixShader"); L.new(fr, mx.inputs[0]); L.new(body, mx.inputs[1]); L.new(g.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
def glow(name, col, e):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = (.02, .02, .02, 1); b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = e; m.cycles.emission_sampling = 'NONE'; return m
HG = 66.0                                                          # radius of the hero's visible face
MF = dict(HAMMER=lambda: hammer_mat("hammer_console"), HAM2=lambda: hammer_mat("hammer_box", False), FOLD=lambda: worn("fold_edge", "#384641", .40, bare="#96948c", lo=.51, hi=.65, met=.3, scale=110.0),
    CRACK=lambda: crackle_mat("crackle", "#27312e", "#141a18"), CRACKE=lambda: worn("crackle_edge", "#222a26", .42, bare="#8f8d86", lo=.56, hi=.68, met=.3, scale=140.0),
    BEZEL=lambda: metal("bezel", "#8f908d", .30, scale=1300.0, tarnish="#5c5a54", tk=.55, dust=.08, own=True), BEZELE=lambda: metal("bezel_edge", "#b0b0ab", .26, scale=1500.0, tarnish="#77746c", tk=.4, dust=.04, own=True),
    DIAL=dial_mat, PRINT=lambda: plain("print", "#141311", .55), GREENB=lambda: plain("band_green", "#4d6a50", .6), INNER=lambda: plain("inner_wall", "#1a1b1a", .6),
    NEED=lambda: plain("needle", "#0c0c0c", .42), HUBC=lambda: coat("hub_cap", "#111111", .34, dust=.12), PANE=lambda: glass_mat("gauge_glass", (.93, .95, .94), HG), PANE2=lambda: glass_mat("gauge_glass_small", (.93, .95, .94), 40.0, .8), PANE3=lambda: glass_mat("window_glass", (.90, .93, .92), 80.0, .7),
    BAKE=lambda: coat("bakelite", "#15110e", .33, grain=.000006, dust=.22, spec=.5), BAKEE=lambda: worn("bakelite_edge", "#15110e", .33, bare="#4a3c30", lo=.45, hi=.62, scale=160.0), IVORY=lambda: plain("pointer_fill", "#a59c84", .6),
    PLATE=lambda: metal("legend_plate", "#34383a", .42, scale=1500.0, tarnish="#25282a", tk=.6, dust=.25), PMARK=lambda: plain("legend_marks", "#84826f", .6),
    STEEL=lambda: metal("steel", "#8d8e8c", .32, scale=1500.0, tarnish="#5a5852", tk=.5), CHROME=lambda: metal("lever_chrome", "#a9aaa8", .24, scale=1500.0, tarnish="#77746d", tk=.4, dust=.05), SCREW=lambda: metal("screw", "#85857f", .34, scale=900.0, tarnish="#4c4a44", tk=.6), HOLE=lambda: plain("hole", "#040404", .8, spec=.1), GASKET=lambda: coat("gasket", "#0b0b0b", .65, dust=.3, spec=.2),
    LAMB=lambda: lens_mat("lens_amber", (1.0, .60, .16), (.75, .24, .02), (1.0, .50, .045), .50), LGRN=lambda: lens_mat("lens_green", (.34, .62, .44), (.05, .20, .11)), LCLR=lambda: lens_mat("lens_clear", (.80, .82, .78), (.36, .40, .38)), BULB=lambda: lens_mat("bulb_glass", (.95, .95, .93), (.6, .6, .58)),
    FILA=lambda: glow("filament_lit", (1.0, .66, .30), 38.0), FILD=lambda: plain("filament_cold", "#56524c", .4, .9), CUP=lambda: plain("lamp_cup", "#8f8f8a", .38, .9), PAPER=lambda: plain("chart_paper", "#aaa38f", .8, spec=.1), PGRID=lambda: plain("chart_grid", "#566a5e", .8, spec=.1), TRACE=lambda: plain("chart_ink", "#151a26", .7, spec=.1))
NAMES = list(MF)
for i, n in enumerate(NAMES): globals()[n] = i

# ── the console: one folded sheet ────────────────────────────────────────────
def sheet(k, prof, x0, x1, mats, edge):
    n = len(prof)
    for x, xx, sg in ((x0, x0 + .8, 1), (x1, x1 - .8, -1)): k.add([(xx, y, z) for y, z in prof] + [(x, y, z - .8) for y, z in prof], [(i, i + 1, i + 1 + n, i + n) for i in range(n - 1)], edge)
    k.add([(x0 + .8, y, z) for y, z in prof] + [(x1 - .8, y, z) for y, z in prof], [(i, i + 1, i + 1 + n, i + n) for i in range(n - 1)], mats, True)
def bent(P, r, n=8):
    """A sheet's section with rounded folds; also which strips belong to a fold."""
    P = [Vector(p) for p in P]; o, fl = [P[0]], []
    for i in range(1, len(P) - 1):
        a, p, b = P[i - 1], P[i], P[i + 1]; s_, e = p + (a - p).normalized() * r, p + (b - p).normalized() * r; fl.append(False)
        for j in range(n + 1): t = j / n; o.append(s_ * (1 - t) ** 2 + p * 2 * t * (1 - t) + e * t * t); fl += [True] if j else []
    o.append(P[-1]); fl.append(False); return [tuple(q) for q in o], fl
fy, fz = -SL * math.cos(SLOPE), -SL * math.sin(SLOPE)
prof, fl = bent([(fy - 2, fz - 60), (fy, fz), (0, 0), (DY, 0), (DY, -400)], 5.0)
k = Kit(); sheet(k, prof, PX0, PX1, [FOLD if q else HAMMER for q in fl], FOLD); put(k.obj("console"))
k = Kit()
for x in (-104, 212, 420): k.T = T3(x, 22, 0); screw(k, Matrix.Identity(4), r=4.0, h=2.0, turn=x)
for x in (-104, 212): k.T = SF @ T3(x, -14, 0); screw(k, Matrix.Identity(4), r=3.6, h=1.8, turn=x * .7)
put(k.obj("console_screws"))

# ── a round panel gauge, drawn at the hero's size and scaled ─────────────────
A0, SWEEP = 210.0, 240.0
def ang(v): return math.radians(A0 - SWEEP * v)
def arc(k, r0, r1, v0, v1, z, mat, n=160):
    vs = []
    for i in range(n + 1): a = ang(v0 + (v1 - v0) * i / n); vs += [(r0 * math.cos(a), r0 * math.sin(a), z), (r1 * math.cos(a), r1 * math.sin(a), z)]
    k.add(vs, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], mat)
def tick(k, v, r0, r1, w, z, mat):
    a = ang(v); c, s = math.cos(a), math.sin(a); k.add([(r * c - o * s, r * s + o * c, z) for r, o in ((r0, -w / 2), (r1, -w / 2), (r1, w / 2), (r0, w / 2))], [(0, 1, 2, 3)], mat)
def gauge(name, M, s=1.0, sub=5, pane=None, seed=1, band=(.34, .60)):
    """M: the gauge's frame (z toward the reader). Returns the needle, whose own z axis is the pivot."""
    SC = Matrix.Scale(s, 4); k = Kit(); k.T = SC.copy(); r = random.Random(seed); zd = -9.0
    pf, ms = fil([(-5, 73), (3.5, 74), (8.5, 73.2), (10.5, 71), (10.2, 68.2), (4.8, 66.4), (3.6, HG)], 1.2, [BEZEL] * 6, BEZELE); k.lathe(pf, ms, seg=192, cap=False); k.lathe([(4.2, HG + .4), (zd, HG - .3)], INNER, seg=128, cap=False)
    a = k.T.copy(); k.T = a @ T3(0, -70.0, 9.6) @ RX(-.35); k.lathe([(-1, 2.6), (.7, 2.6), (1.1, 2.2)], HUBC, seg=24); k.box(-2.0, 2.0, -.28, .28, 1.0, 1.12, HOLE, .02); k.T = a                    # the zero-adjust screw
    k.lathe([(zd - .5, HG), (zd, HG - .2), (zd, .1)], DIAL, seg=128); z = zd + .06
    for i in range(10 * sub + 1):
        v = i / (10 * sub); b_ = i % sub == 0; h_ = sub % 2 == 0 and i % sub == sub // 2; tick(k, v, 48.0 if b_ else 52.0, 58.0, 1.5 if b_ else .55, z, PRINT)
    arc(k, 57.7, 58.3, -.003, 1.003, z, PRINT); arc(k, 59.4, 61.6, *band, z, GREENB); arc(k, 42.6, 42.95, 0, 1, z, PRINT); [tick(k, i / 24, 39.6 if i % 4 == 0 else 41.0, 42.7, .8 if i % 4 == 0 else .4, z, PRINT) for i in range(25)];
    strokes(k, -11, 11, -23.0, 2.6, 1.9, .62, lambda a_, t: (a_, t, z), r, PRINT, gaps=.12, dots=0); strokes(k, -7, 7, -28.6, 1.8, 1.4, .45, lambda a_, t: (a_, t, z), r, PRINT, gaps=.12, dots=0)
    for sx in (-1, 1): k.T = SC @ T3(26 * sx, -49, zd); k.lathe([(0, 2.4), (.8, 2.3), (1.2, 1.5)], SCREW, seg=28); k.box(-2.0, 2.0, -.25, .25, 1.0, 1.25, HOLE, .02)
    o = put(k.obj(name), M); g = Kit(); g.T = SC.copy(); R_ = HG + .6; g.lathe([(4.4 + 4.2 * (1 - (q / 14) ** 2), max(.02, R_ * q / 14)) for q in range(14, -1, -1)], pane, seg=128, cap=False); put(g.obj(name + "_glass"), M)
    n = Kit(); n.T = SC.copy(); w0, w1, L_ = 1.5, .28, 55.0; zz = zd + 4.6                                  # a knife needle: a ridge along its length, a weighted tail
    n.add([(4, -w0, zz), (L_, -w1, zz), (L_, w1, zz), (4, w0, zz), (4, 0, zz + 1.1), (L_, 0, zz + .35)], [(0, 1, 5, 4), (3, 4, 5, 2), (0, 3, 2, 1), (1, 2, 5), (0, 4, 3)], NEED)
    n.add([(-4, -1.6, zz), (-20, -3.6, zz), (-20, 3.6, zz), (-4, 1.6, zz), (-4, -1.6, zz + .9), (-20, -3.6, zz + .9), (-20, 3.6, zz + .9), (-4, 1.6, zz + .9)], [(4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)], NEED)
    n.T = SC.copy(); n.lathe([(zd + .1, 3), (zz - .5, 3), (zz - .4, 7.6), (zz + 2.6, 7.4), (zz + 3.4, 6.6), (zz + 3.7, 3)], HUBC, seg=64); nd = n.obj(name + "_needle"); return nd, M
HERO = T3(0, -6, 84) @ RX(math.radians(90 - 9))
NEEDLES = [(*gauge("hero", HERO, 1.0, 5, PANE, 3), S0)]
k = Kit(); pf, ms = fil([(-62, 56), (-61, 66), (-14, 68), (-11, 72), (-10.5, 85), (-5, 85.4), (-4.4, 73)], 2.2, [CRACK] * 6, CRACKE, 5); k.lathe([(-62, 1)] + pf, [CRACK] + ms, seg=160, cap=False)
for i in range(4): k.T = RZ(math.pi / 4 + i * math.pi / 2) @ T3(79.2, 0, -4.7); screw(k, Matrix.Identity(4), r=3.7, h=2.2, turn=i * .8)
put(k.obj("hero_case"), HERO)
k = Kit()                                                          # the cast saddle it stands on, bolted to the console's top
def rr(w, d, r_, z, cy=0): return [(x, y + cy, z) for x, y in rot_out(-w / 2, w / 2, -d / 2, d / 2, r_, 6)]
loft(k, [rr(116, 58, 8, 0, 36), rr(118, 60, 9, .8, 36), rr(118, 60, 9, 6.2, 36), rr(114, 56, 8, 8, 36)], CRACK); loft(k, [rr(78, 44, 10, 7, 34), rr(68, 38, 10, 12, 34), rr(64, 36, 10, 24, 35), rr(70, 38, 10, 46, 37)], CRACK)
for sx in (-1, 1):
    for y in (18, 54): k.T = T3(48 * sx, y, 8); k.lathe([(0, 6.2), (.9, 6.2), (1.1, 5)], STEEL, seg=32); k.lathe([(1, 4.9), (4.6, 4.9), (5.2, 4.2)], SCREW, seg=6, smooth=False)
put(k.obj("hero_foot"))
for i, (x, v) in enumerate(SMALL):
    M = SF @ T3(x, v, 6.5); NEEDLES.append((*gauge("small%d" % i, M, .60, 4 if i else 5, PANE2, 11 + i, ((.50, .74), (.2, .5))[i]), (S1, S2)[i])); k = Kit(); pf, ms = fil([(-6.6, 51.5), (-3.8, 51.5), (-2.8, 50), (-2.4, 44)], .8, [CRACK] * 3, CRACKE); k.lathe(pf, ms, seg=128, cap=False)
    for j in range(3): k.T = RZ(.5 + j * TAU / 3) @ T3(47.6, 0, -2.7); screw(k, Matrix.Identity(4), r=2.3, h=1.2, turn=j)
    put(k.obj("small_flange%d" % i), M)

# ── switches and lamps on the slope ──────────────────────────────────────────
rk = random.Random(9)
for x, v, turn in SELS:
    k = Kit(); k.box(-25, 25, -24, 24, 0, 1.6, PLATE, .3, STEEL); z = 1.66
    for a in (-60, -20, 20, 60): t = math.radians(90 - a); c, s = math.cos(t), math.sin(t); k.add([(q * c - o * s, q * s + o * c, z) for q, o in ((19.0, -.5), (22.6, -.5), (22.6, .5), (19.0, .5))], [(0, 1, 2, 3)], PMARK)
    strokes(k, -10, 10, -19.4, 2.0, 1.7, .55, lambda a_, t: (a_, t, z), rk, PMARK, gaps=.15, dots=0)
    for sx in (-1, 1):
        for sy in (-1, 1): k.T = T3(21.6 * sx, 20.6 * sy, 1.6); screw(k, Matrix.Identity(4), r=1.7, h=.9, turn=rk.uniform(0, 3))
    k.T = RZ(math.radians(-turn)); pf, ms = fil([(1.6, 17), (6.4, 16.6), (8.2, 14.5), (8.6, 4)], .9, [BAKE] * 3, BAKEE); k.lathe(pf, ms, seg=96, cap=False)
    def bar(w, l, z_): return [(w * (abs(math.cos(t)) ** .62) * math.copysign(1, math.cos(t)), 1.5 + l * (abs(math.sin(t)) ** .72) * math.copysign(1, math.sin(t)), z_) for t in (TAU * j / 72 for j in range(72))]
    rs = [bar(7.2, 19.5, 7.6), bar(5.6, 18.6, 11), bar(5.0, 18.2, 20), bar(4.7, 17.9, 23.4), bar(3.9, 17.1, 25.0), bar(2.6, 15.6, 25.7)]
    for j in range(5): loft(k, rs[j:j + 2], BAKEE if j == 3 else BAKE, cap=False)
    k.add(rs[-1], [tuple(range(72))], BAKE); k.box(-.7, .7, 5.0, 16.4, 25.5, 25.9, IVORY, .1); put(k.obj("selector"), SF @ T3(x, v, 0))
for x, v, up in TOGS:
    k = Kit(); k.box(-15, 15, -21, 21, 0, 1.2, PLATE, .3, STEEL); k.lathe([(1.2, 8.6), (1.9, 8.6), (2.1, 7)], STEEL, seg=48); k.lathe([(2, 7.4), (4.8, 7.4), (5.2, 6.6)], STEEL, seg=6, smooth=False); k.lathe([(5, 5.4), (9.4, 5.4), (10.2, 4.6), (10.3, 2.6)], CHROME, seg=48)
    strokes(k, -7, 7, -17.4, 1.8, 1.6, .5, lambda a_, t: (a_, t, 1.27), rk, PMARK, gaps=.12, dots=0); k.T = T3(0, 0, 8.6) @ RX(math.radians(-19 * up)); k.lathe([(0, 2.0), (5, 2.1), (12, 2.9), (17, 3.5), (19.4, 3.3), (20.6, 2.3), (21, .8)], CHROME, seg=48); k.T = Matrix.Identity(4)
    for sx in (-1, 1): k.prism(shape([(-16, 1), (16, 1), (12, 15), (-12, 15)], [.6, .6, 5, 5]), sx * 12.6 - .9, sx * 12.6 + .9, 'x', STEEL, .35, STEEL)
    for sy in (-1, 1): k.T = T3(0, 18.6 * sy, 1.2); screw(k, Matrix.Identity(4), r=1.6, h=.9, turn=rk.uniform(0, 3))
    put(k.obj("toggle"), SF @ T3(x, v, 0))
for x, v, kind in LAMPS:
    M = SF @ T3(x, v, 0); lit = kind == "A"; k = Kit(); k.lathe([(0, 14.4), (.8, 14.6), (1.6, 14.2)], GASKET, seg=64); pf, ms = fil([(1.4, 13.6), (6.2, 13.6), (7.6, 12.6), (8.0, 11.2), (5.0, 10.8)], .7, [BEZEL] * 4, BEZELE); k.lathe(pf, ms, seg=96, cap=False); k.lathe([(5.2, 10.9), (1.8, 7.5), (1.7, .1)], CUP, seg=48)
    k.lathe([(1.8, 3.4), (5.4, 3.4), (5.6, 2.6)], STEEL, seg=32); fz_ = 10.6                                                            # the bulb's cap, then two posts and the coil between them
    for sx in (-1, 1): k.tube([(1.1 * sx, 0, 5.4), (1.9 * sx, 0, 8), (2.7 * sx, 0, fz_)], .22, FILD, 8)
    k.tube([(-2.7 + 5.4 * i / 40, .62 * math.cos(i * TAU / 8), fz_ + .62 * math.sin(i * TAU / 8)) for i in range(41)], .27 if lit else .2, FILA if lit else FILD, 8); put(k.obj("lamp" + kind), M)
    g = Kit(); g.lathe([(5.4, 3.1), (7.6, 4.0), (10.4, 4.5), (13.0, 3.9), (14.6, 2.3), (15.1, .05)], BULB, seg=32, cap=False); put(g.obj("bulb" + kind), M)
    g = Kit(); g.lathe([(6.4, 11.0), (8.6, 11.0)] + [(8.6 + 10.2 * math.sin(t), max(.02, 11.0 * math.cos(t))) for t in (math.pi / 2 * j / 14 for j in range(1, 15))], dict(A=LAMB, G=LGRN, W=LCLR)[kind], seg=64, cap=False); put(g.obj("lens" + kind), M)

# ── the strip-chart recorder on the console's top ────────────────────────────
RECF = T3(292, 44, 0) @ RZ(math.radians(-6)); RW2, RH, PW, PZ0, PZ1, PENZ = 62.0, 92.0, 76.0, 20.0, 80.0, 62.0
k = Kit(); k.prism(rot_out(-RW2, RW2, 3, RH, 5, 6), 0, 88, 'y', HAM2, 1.4, HAM2); holed(k, rot_out(-RW2 + 4, RW2 - 4, 7, RH - 4, 5, 6), rot_out(-RW2 + 15, RW2 - 15, PZ0, PZ1, 3, 6), (0, 50), -9, 0.2, 'y', CRACK, 1.2, CRACKE)
for sx in (-1, 1):
    for z in (14, RH - 11): k.T = T3((RW2 - 10) * sx, -9, z) @ RX(math.pi / 2); screw(k, Matrix.Identity(4), r=2.6, h=1.4, turn=z)
    k.T = T3(44 * sx, 20, 0); k.lathe([(-.2, 7), (3.4, 7)], GASKET, seg=24)
    k.T = T3(44 * sx, 70, 0); k.lathe([(-.2, 7), (3.4, 7)], GASKET, seg=24)
k.T = Matrix.Identity(4); yp = -2.0; k.add([(-47, yp, PZ0 - 1), (47, yp, PZ0 - 1), (47, yp, PZ1 + 1), (-47, yp, PZ1 + 1)], [(0, 1, 2, 3)], HOLE); k.add([(-PW / 2, yp - .3, PZ0 - 1), (PW / 2, yp - .3, PZ0 - 1), (PW / 2, yp - .3, PZ1 + 1), (-PW / 2, yp - .3, PZ1 + 1)], [(0, 1, 2, 3)], PAPER)
for i in range(11): x = -30 + 6 * i; w = .3 if i % 5 == 0 else .16; k.add([(x - w, yp - .34, PZ0), (x + w, yp - .34, PZ0), (x + w, yp - .34, PZ1), (x - w, yp - .34, PZ1)], [(0, 1, 2, 3)], PGRID)
k.tube([(-46, yp - 4.5, PENZ + 5), (46, yp - 4.5, PENZ + 5)], .9, STEEL, 16); put(k.obj("recorder"), RECF); g = Kit(); g.add([(-48, -6, PZ0 - 1), (48, -6, PZ0 - 1), (48, -6, PZ1 + 1), (-48, -6, PZ1 + 1)], [(0, 1, 2, 3)], PANE3); put(g.obj("recorder_glass"), RECF)
FEED = 60.0 / NF                                                   # mm of paper a frame: ten grid lines a loop
k = Kit()
for i in range(13): z = 6.0 * i; k.add([(-30.3, 0, z - .15), (30.3, 0, z - .15), (30.3, 0, z + .15), (-30.3, 0, z + .15)], [(0, 1, 2, 3)], PGRID); [k.add([(sx * 34.5 + 1.0 * math.cos(t), 0, z + 3 + 1.0 * math.sin(t)) for t in (TAU * j / 12 for j in range(12))], [tuple(range(12))], HOLE) for sx in (-1, 1) if i < 12]
chart = k.obj("chart_moving"); NTR = 150
k = Kit(); k.add([(0, 0, 0)] * (2 * NTR), [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(NTR - 1)], TRACE); ink = put(k.obj("chart_trace"), RECF)
k = Kit(); k.box(-3.2, 3.2, -2.4, 1.6, 2.6, 7.4, HUBC, .4); k.tube([(0, -.6, 3), (0, -.4, 1.4), (0, 2.0, 0)], .55, STEEL, 12); pen = k.obj("pen")
def penx(f): return 60 * (at(S0, f) + .012 * grid_hum(f, 2)) - 30
def set_chart(f):
    put(chart, RECF @ T3(0, yp - .36, PZ0 - 6 - round((f - 1) * FEED, 6) % 6.0)); put(pen, RECF @ T3(penx(f), yp - 2.6, PENZ)); co_ = []
    P = [(penx(f - (j * .30) / FEED), PENZ - j * .30) for j in range(NTR)]
    for j in range(NTR):
        a, b = P[max(j - 1, 0)], P[min(j + 1, NTR - 1)]; dx, dz = b[0] - a[0], b[1] - a[1]; l = math.hypot(dx, dz); nx, nz = -dz / l * .36, dx / l * .36; co_ += [(P[j][0] - nx, yp - .42, P[j][1] - nz), (P[j][0] + nx, yp - .42, P[j][1] + nz)]
    ink.data.vertices.foreach_set("co", (np.array(co_, np.float32) * MM).ravel()); ink.data.update(); ink.update_tag()
MATS = [MF[n]() for n in NAMES]
for me, idx in LATE:
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update()
for o in sc.collection.objects:
    if o.type == 'MESH' and o.name != "chart_trace": md = o.modifiers.new("wn", 'WEIGHTED_NORMAL'); md.keep_sharp = True; md.weight = 60

# ── camera ───────────────────────────────────────────────────────────────────
YAW, DIST, LENS, FSTOP = math.radians(24), 715.0, 52.0, 11.0
AIM, PITCH, CZ, FOCUS = Vector((78.0, 0.0, 84.0)), math.radians(-1.7), 92.0, Vector((-6.0, -14.0, 92.0))
def cam_at(f):
    ph = TAU * (f - 1) / NF; push = .5 - .5 * math.cos(ph); yw = YAW - math.radians(1.7) * math.sin(ph); di = DIST - 18.0 * push; h = CZ + 7.0 * push
    loc = Vector((AIM.x - di * math.sin(yw), AIM.y - di * math.cos(yw), h)); d = Vector((math.sin(yw) * math.cos(PITCH), math.cos(yw) * math.cos(PITCH), math.sin(PITCH) - 7.0 * push / 900)).normalized()
    q = d.to_track_quat('-Z', 'Y'); return BASE @ (loc * MM), q.to_euler(), (FOCUS - loc).dot(d) * MM

# ── the control room, metres ─────────────────────────────────────────────────
COLL, PI = sc.collection, math.pi
class MB:
    def __init__(s): s.bm = bmesh.new()
    def _tag(s, g, mi):
        for f in {f for v in g['verts'] for f in v.link_faces}: f.material_index = mi
    def box(s, c, size, mi=0, rot=None):
        Mx = Matrix.Translation(c) @ (rot if rot is not None else Matrix()) @ Matrix.Diagonal((size[0], size[1], size[2], 1))
        g = bmesh.ops.create_cube(s.bm, size=1.0, matrix=Mx); s._tag(g, mi); return g
    def bx(s, x0, x1, y0, y1, z0, z1, mi=0):
        return s.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), mi)
    def cyl(s, c, r, depth, axis='Z', mi=0, seg=32, r2=None, scale=None, spin=0.0):
        rot = {'Z': Matrix(), 'X': Matrix.Rotation(PI / 2, 4, 'Y'), 'Y': Matrix.Rotation(-PI / 2, 4, 'X')}[axis]
        Mx = Matrix.Translation(c) @ rot
        if scale: Mx = Mx @ Matrix.Diagonal((scale[0], scale[1], 1, 1))
        if spin: Mx = Mx @ Matrix.Rotation(spin, 4, 'Z')
        g = bmesh.ops.create_cone(s.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                                  depth=depth, matrix=Mx)
        s._tag(g, mi); return g
    def tbox(s, c, axis, w0, h0, w1, h1, length, mi=0):
        """tapered rectangular beam along axis: section w0 x h0 at the start, w1 x h1 at the end"""
        return s.cyl(c, 0.7071, length, axis, mi, seg=4, r2=0.7071 * (w1 / w0), scale=(w0, h0), spin=PI / 4) if abs(w1 / w0 - h1 / h0) < 1e-6 \
            else s.cyl(c, 0.7071, length, axis, mi, seg=4, r2=0.7071 * (w1 / w0), scale=(w0, h0), spin=PI / 4)
    def obj(s, name, mats, parent=None, loc=(0, 0, 0), bevel=0.0, seg=3, smooth=True):
        me = bpy.data.meshes.new(name); s.bm.to_mesh(me); s.bm.free()
        for m in mats: me.materials.append(m)
        if smooth:
            for p in me.polygons: p.use_smooth = True
        o = bpy.data.objects.new(name, me); COLL.objects.link(o)
        o.parent = parent; o.location = loc
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = seg; md.limit_method = 'ANGLE'
            md.angle_limit = math.radians(35); md.harden_normals = True
        return o

def paint(name, col, rough, dirt="#20221f", met=0.0, scale=3.0):
    m, N, L, b = new_mat(name); P = ocoord(N); g = noise(N, L, P, scale, 4.0, .62); L.new(mix(N, L, rng(N, L, g, .45, .75, 0, .5), lin(col), lin(dirt)), b.inputs["Base Color"]); L.new(rng(N, L, g, .3, .7, rough - .05, rough + .1), b.inputs["Roughness"]); b.inputs["Metallic"].default_value = met; return m
RM = dict(body=paint("row_body", "#4a584f", .5), top=paint("row_top", "#2a2f2d", .5), dark=paint("room_dark", "#14181a", .55), trim=paint("row_trim", "#5e6664", .45, met=.5), face=plain("far_dials", "#a89f88", .6), ring=plain("far_rings", "#1a1d1d", .5), hand=plain("far_needles", "#0b0b0b", .5), wall=paint("room_wall", "#2c3436", .8), floor=paint("room_floor", "#22282a", .42), board=paint("board", "#3a4745", .6, dirt="#303b39", scale=1.2),
    joint=plain("board_joint", "#222b2a", .7), pale=plain("line_pale", "#b7b8ab", .6), sage=plain("line_sage", "#557160", .6), blue=plain("line_blue", "#577486", .6), scr=plain("screen_off", "#06090a", .28), lgreen=glow("board_green", (.42, .95, .62), 1.3), lpale=glow("board_pale", (1.0, .93, .80), 1.2), key=plain("far_key", "#7a7a70", .5))
HB = {n_: MB() for n_ in RM}
def hb(n_, *a): HB[n_].bx(*a)
hb("floor", -6, 9, -2, 5.2, -.1, 0); hb("wall", -6, 9, 4.86, 5.0, 0, 4.2); hb("dark", -6, 9, 4.72, 4.86, 0, .86); hb("dark", -6, 9, 4.70, 4.88, .84, .90); hb("dark", -6, 9, 4.70, 4.88, 2.94, 3.02)
# the mimic board: square tiles, three busbars, feeders with breakers, transformers and generators
Y = 4.78; hb("board", -6, 9, Y, 4.88, .90, 2.94)
for i in range(-20, 31): hb("joint", .3 * i - .005, .3 * i + .005, Y - .003, Y, .9, 2.94)
for j in range(7): hb("joint", -6, 9, Y - .003, Y, .9 + .3 * j - .005, .9 + .3 * j + .005)
def ln(m, x0, z0, x1, z1, w=.014): hb(m, min(x0, x1) - w / 2, max(x0, x1) + w / 2, Y - .012, Y - .002, min(z0, z1) - w / 2, max(z0, z1) + w / 2)
def ringm(m, x, z, r, w=.014):
    vs, n = [], 48; bm = HB[m].bm; v = [[bm.verts.new((x + q * math.cos(TAU * i / n), Y - .014, z + q * math.sin(TAU * i / n))) for i in range(n)] for q in (r - w / 2, r + w / 2)]
    for i in range(n): bm.faces.new((v[0][i], v[0][(i + 1) % n], v[1][(i + 1) % n], v[1][i]))
def sq(m, x, z, a=.075, open_=False):
    if not open_: hb(m, x - a / 2, x + a / 2, Y - .016, Y - .002, z - a / 2, z + a / 2); return
    for s_ in (-1, 1): ln(m, x - a / 2, z + s_ * a / 2, x + a / 2, z + s_ * a / 2, .022); ln(m, x + s_ * a / 2, z - a / 2, x + s_ * a / 2, z + a / 2, .022)
BL = []                                                            # lamps on the board: x, z, kind
def trafo(x, z, m1, m2): ringm(m1, x, z + .045, .062); ringm(m2, x, z - .045, .062)
B1, B2, B3 = 1.84, 1.46, 1.15
ln("pale", -4.6, B1, 2.55, B1, .021); ln("pale", 2.95, B1, 7.4, B1, .021); ln("sage", -4.4, B2, 7.0, B2, .012); ln("blue", -3.8, B3, 6.4, B3, .012)
rb_ = random.Random(6)
for i, x in enumerate((-3.9, -3.0, -2.1, -1.2, -.15, .45, 1.05, 1.95, 2.35, 3.25, 3.85, 4.45, 5.3, 6.2)):
    if i % 3 == 0: ln("pale", x, B1, x, B1 - .13); trafo(x, B1 - .21, "pale", "sage"); ln("sage", x, B1 - .32, x, B2)
    elif i % 3 == 1: ln("sage", x, B2, x, B2 - .10); sq("sage", x, B2 - .14, .08); ln("sage", x, B2 - .18, x, B3); BL.append((x + .10, B2 - .14, "lgreen"))
    else: ln("pale", x, B1, x, B2); sq("pale", x, B1 - .13, .08); BL.append((x + .10, B1 - .13, "lpale" if i % 2 else "lgreen"))
    ln("pale", x + .12, B1, x + .12, B1 + .22) if i % 2 else ringm("pale", x + .2, B1 + .30, .085); (sq("pale", x + .12, B1 + .28, .12, True) if i % 2 else ln("pale", x + .2, B1, x + .2, B1 + .215))
    if i % 4 == 1: ln("blue", x + .2, B3, x + .2, B3 - .11); ringm("blue", x + .2, B3 - .175, .065)
def dot(m, x, z, r=.026): HB[m].cyl((x, Y - .010, z), r, .014, 'Y', 0, seg=28)
# the open part of the board: a tie from the top busbar, a breaker in it, a junction on the middle one, a feeder with its transformer below
ln("pale", 3.00, B1, 3.00, B2 + .245); sq("pale", 3.00, B2 + .20, .075); ln("pale", 3.00, B2 + .20, 3.00, B2); dot("pale", 3.00, B2); dot("pale", 2.35, B2); dot("pale", 3.00, B1); dot("pale", 2.35, B1)
ln("sage", 2.66, B2, 2.66, B2 - .035); dot("sage", 2.66, B2, .022); trafo(2.66, B2 - .142, "pale", "sage"); ln("sage", 2.66, B2 - .249, 2.66, B3); dot("blue", 2.66, B3, .022)
for x, z, m in BL: HB[m].cyl((x, Y - .02, z), .019, .02, 'Y', 0, seg=24)
SWX, SWZ = 2.75, B1                                                # the breaker that changes over: it bridges the gap in the top busbar
hb("ring", SWX - .17, SWX + .17, Y - .012, Y - .002, SWZ - .075, SWZ + .075); [ln("pale", SWX + s_ * .185, SWZ, SWX + s_ * .12, SWZ) for s_ in (-1, 1)]

def row(y, x0, x1, seed, dials=True):
    """One run of operators' consoles seen from the operator's side: plinth, panels, writing shelf, sloped instrument front, flat top."""
    r = random.Random(seed); hb("dark", x0, x1, y + .12, y + .74, 0, .10); hb("body", x0, x1, y + .10, y + .78, .10, .70); hb("top", x0, x1, y - .02, y + .80, .70, .735); hb("trim", x0, x1, y - .03, y - .015, .70, .735)
    F = T3(0, y + .34, .735) @ RX(math.radians(72)); a = RX(math.radians(72)); g = HB["body"]; g.box(F @ Vector(((x0 + x1) / 2, .11, -.10)), (x1 - x0, .24, .20), 0, a); hb("body", x0, x1, y + .42, y + .80, .735, .955); hb("top", x0, x1, y + .40, y + .82, .955, .972)
    n = int((x1 - x0) / .92)
    for i in range(n + 1): x = x0 + (x1 - x0) * i / n; hb("dark", x - .006, x + .006, y + .094, y + .785, .1, .7); HB["dark"].box(F @ Vector((x, .11, .001)), (.010, .235, .004), 0, a)
    if dials:
        x = x0 + .12
        while x < x1 - .1:
            q = r.random()
            if q < .74:
                R_ = r.choice((.052, .052, .042)); c = F @ Vector((x, .135, .008)); M = Matrix.Translation(c) @ a; v = r.uniform(.2, .8)
                for nm, rad, dz in (("ring", R_ + .009, 0), ("face", R_, .006)): g_ = bmesh.ops.create_cone(HB[nm].bm, cap_ends=True, segments=40, radius1=rad, radius2=rad, depth=.012, matrix=M @ T3(0, 0, dz))
                HB["hand"].box((M @ T3(0, 0, .0135) @ RZ(math.radians(210 - 240 * v)) @ Vector((R_ * .38, 0, 0))), (R_ * .8, .005, .002), 0, a @ RZ(math.radians(210 - 240 * v)))
                for j in range(3): HB["key"].cyl(F @ Vector((x - .03 + .03 * j, .035, .006)), .008, .016, 'Z', 0, seg=12)
                x += .145
            else: x += .11
row(1.95, -2.6, 4.6, 5); row(3.35, -3.0, 5.6, 8)
# monitors: a dark case, a real screen with a faint grid; their lines are one ribbon mesh each
SCREENS = []
# The lens spreads any line at that distance over 15 pixels, however thin it is drawn. The traces and the grid are therefore drawn on a copy of the screen
# shrunk toward the lens (same place in the picture, just behind the gauge and the recorder), where they stay fine. Its parent follows the lens, so nothing slides.
NEARS = []
def monitor(x, y, z, turn, w=.50, series=((S0, "t_pale"), (S1, "t_sage"), (S2, "t_blue")), lag=0.0, ns=.27):
    near = bpy.data.objects.new("near_plane", None); COLL.objects.link(near); near.scale = (ns, ns, ns); NEARS.append((near, ns))
    h = w * .60; M = T3(x, y, z) @ RZ(math.radians(turn)) @ RX(math.radians(-5)); b = MB(); b.bx(-w / 2 - .016, w / 2 + .016, 0, .045, .075, .075 + h + .034, 0); b.bx(-.03, .03, .03, .07, 0, .22, 0); b.bx(-.12, .12, -.05, .12, 0, .012, 0); o = b.obj("monitor", [RM["dark"]], None, bevel=.005); o.matrix_world = M
    b = MB(); b.bx(-w / 2, w / 2, -.0015, .001, .092, .092 + h, 0); o = b.obj("screen", [SCRM], None, smooth=False); o.matrix_world = M; b = MB()
    for i in range(1, 6): b.bx(-w / 2 + w * i / 6 - .0006, -w / 2 + w * i / 6 + .0006, -.0022, -.0018, .10, .084 + h, 0)
    for i in range(1, 4): b.bx(-w / 2 + .01, w / 2 - .01, -.0022, -.0018, .092 + h * i / 4 - .0006, .092 + h * i / 4 + .0006, 0)
    o = b.obj("screen_grid", [GRIDM], near, smooth=False); o.matrix_local = M; n = 170
    for s_, (S, mt) in enumerate(series):
        me = bpy.data.meshes.new("trend"); me.from_pydata([(0, 0, 0)] * (2 * n) + [(0, 0, 0)] * 20, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n - 1)] + [tuple(range(2 * n, 2 * n + 20))]); me.materials.append(TM[mt]); o = bpy.data.objects.new("trend", me); COLL.objects.link(o); o.parent = near; o.matrix_local = M; SCREENS.append((o, S, w, h, n, .30 - .17 * s_ if len(series) > 1 else .1, lag))
SCRM = glow("screen_on", (.42, .66, .74), .018); SCRM.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .3; GRIDM = glow("screen_grid", (.40, .60, .66), .045); TM = dict(t_pale=glow("t_pale", (.80, .90, .88), .27), t_sage=glow("t_sage", (.38, .74, .54), .30), t_blue=glow("t_blue", (.34, .60, .78), .33))
monitor(2.16, 2.50, .972, -26, series=((S1, "t_sage"), (S2, "t_blue")), lag=10, ns=.222); monitor(.22, 2.55, .972, -3, series=((S0, "t_sage"), (SH, "t_pale")), lag=0, ns=.272)
def set_screens(f):
    """The newest value is written at the right; older ones move left. The screen shows 290 of the loop's 300 frames, so it never repeats itself."""
    for o, S, w, h, n, off, lag in SCREENS:
        head = w * .40; span = head + w / 2 - .012; X = [head - span * i / (n - 1) for i in range(n)]; Z = [.092 + h * (.12 + off + .53 * at(S, f - lag - 290.0 * i / (n - 1)) + .030 * grid_hum(f - lag - 290.0 * i / (n - 1), off)) for i in range(n)]; c = []
        for i in range(n):
            a, b = max(i - 1, 0), min(i + 1, n - 1); dx, dz = X[b] - X[a], Z[b] - Z[a]; l = math.hypot(dx, dz); nx, nz = -dz / l * .0008, dx / l * .0008; c += [(X[i] - nx, -.003, Z[i] - nz), (X[i] + nx, -.003, Z[i] + nz)]
        c += [(X[0] + .0024 * math.cos(TAU * j / 20), -.0032, Z[0] + .0024 * math.sin(TAU * j / 20)) for j in range(20)]; o.data.vertices.foreach_set("co", np.array(c, np.float32).ravel()); o.data.update(); o.update_tag()
for n_, mb in HB.items(): mb.obj("room_" + n_, [RM[n_]], None, smooth=False)
def state_lamp(name, x, z, col, e):
    m, N, L, b = new_mat(name); i = N.new("ShaderNodeObjectInfo"); b.inputs["Base Color"].default_value = (.03, .03, .03, 1); L.new(i.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0; m.cycles.emission_sampling = 'NONE'
    b = MB(); b.cyl((x, Y - .022, z), .033, .02, 'Y', 0, seg=32); return b.obj(name, [m], None, smooth=False), tuple(c * e for c in col)
SLA, SLB = state_lamp("breaker_closed", SWX + .062, SWZ, (.42, .95, .62), 2.2), state_lamp("breaker_open", SWX - .062, SWZ, (1.0, .93, .80), 1.8)
def set_lamps(f):
    b = breaker(f)
    for (o, c), v in ((SLA, b), (SLB, 1 - b)): v = .05 + .95 * v; o.color = (*[q * v for q in c], 1); o.update_tag()

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None, mm=True):
    F = BASE @ Matrix.Scale(MM, 4) if mm else Matrix.Identity(4); u = MM if mm else 1.0
    l_ = bpy.data.lights.new(name, 'AREA'); l_.color = col; l_.energy = energy; l_.shape = 'RECTANGLE'; l_.size = size * u; l_.size_y = (sy or size) * u
    if spread: l_.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l_); COLL.objects.link(o); a, b = F @ Vector(loc), F @ Vector(target); o.location = a; o.rotation_euler = (b - a).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
WARM, COOL = (1.0, .78, .54), (.62, .80, 1.0)
area("key", WARM, .62, 56, (-285, -235, 262), (40, -10, 45), sy=44, spread=80)
area("sky", COOL, .55, 420, (330, 330, 520), (90, -20, 10), sy=220, spread=100)
area("fill", COOL, .10, 420, (330, -640, 160), (90, 0, 40), sy=260)
area("pane_sheen", (.72, .86, 1.0), .22, 170, (400, -560, 420), (0, -10, 90), sy=300, spread=120)
area("board_wash", (.72, .86, 1.0), 46, 4.6, (2.1, 3.6, 3.3), (1.4, 4.78, 1.55), sy=.25, spread=110, mm=False)
area("row_wash", COOL, 16, 3.0, (1.2, 1.5, 3.0), (1.3, 2.3, .8), sy=.6, spread=110, mm=False)
area("row_rim", COOL, 7.5, .9, (-.1, 1.9, 2.2), (1.12, 1.72, 1.0), sy=.6, spread=80, mm=False)
area("row_warm", WARM, 2.2, .5, (-.9, .55, 1.9), (1.12, 1.72, 1.0), sy=.5, spread=70, mm=False)
pl = bpy.data.lights.new("amber_glow", 'POINT'); pl.color = (1.0, .48, .10); pl.energy = .010; pl.shadow_soft_size = .007; po = bpy.data.objects.new("amber_glow", pl); COLL.objects.link(po); po.location = BASE @ (SF @ Vector((LAMPS[0][0], LAMPS[0][1], 26)) * MM); po.visible_glossy = False
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.010, .0125, .0145, 1)

# ── motion ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = .01; cam.clip_end = 60; cam.lens = LENS; cam.dof.aperture_fstop = FSTOP
co = bpy.data.objects.new("cam", cam); COLL.objects.link(co); sc.camera = co
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("|301-1|: camera %.1e m, needles %s, breaker %.1e" % ((a[0] - b[0]).length, ["%.1e" % abs(at(S, 1) - at(S, NF + 1)) for S in (S0, S1, S2)], abs(breaker(1) - breaker(NF + 1))))
    for n_, S in (("hero", S0), ("small 1", S1), ("small 2", S2)): d = np.abs(np.diff(np.append(S, S[0]))) * SWEEP; print("%s: %.3f..%.3f of the scale, fastest %.2f deg/frame at %d, closing step %.3f deg" % (n_, S.min(), S.max(), d.max(), d.argmax() + 1, d[-1]))
    raise SystemExit
prev, pn = None, [None] * len(NEEDLES)
for f in range(-4, NF + 8):                                        # the whole loop, in every run
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; [(e_.__setattr__("location", loc * (1 - q_)), e_.keyframe_insert("location", frame=f)) for e_, q_ in NEARS]; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for i, (o, M, S) in enumerate(NEEDLES):
        W_ = BASE @ mm_m(M @ RZ(ang(at(S, f)))); e = W_.to_euler()
        if pn[i]: e.make_compatible(pn[i])
        pn[i] = e.copy(); o.location = W_.translation; o.rotation_euler = e; o.keyframe_insert("rotation_euler", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 5.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.06; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 4; cy.transparent_max_bounces = 8
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
if A.border: b_ = [float(v) for v in A.border.split(',')]; sc.render.use_border = sc.render.use_crop_to_border = True; sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = b_
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); set_chart(f); set_screens(f); set_lamps(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
