"""emergency-stop-button, Blender Cycles: a worn red mushroom-head emergency stop on a hammered steel operator panel, a robot at work behind.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). What moves, all pure functions of the frame number:
  - the six-axis robot in the hall: works at one fixture, swings across, works at the second, swings back, once per loop;
  - its work lamp: a soft light that travels with the arm, so a reflection slides over the red dome;
  - the load gauge's needle, which follows the arm (a little late) and breathes;
  - the camera, a small closed ellipse keyed on every frame.
The button never moves: nobody is there to press it. Gold appears once: the gauge's brass bezel.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check every moving value at frames 1 and 301 and stop.

The panel is authored in millimetres in its own frame (z out of the sheet, y up the slope, x to the right, the button at the origin),
then tilted 18 degrees and set 1.1 m above the floor. The hall is in metres. All shapes are built here from code; tex/*.png are drawn on
every run. No logos, digits or letters: marks are plain strokes; the two bent arrows on the button are the usual turn-to-release sign.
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
TILT = Matrix.Translation((0, 0, 1.1)) @ Matrix.Rotation(math.radians(18), 4, 'X')          # panel frame to the hall
PX0, PX1, PY0, PY1 = -230.0, 260.0, -88.0, 92.0                    # the sloping sheet
DR, DZ, DRIM = 31.0, 46.0, 28.5                                    # the red head: radius, top, height of its rim
KEYSW, PUSH, TAG = (108.0, 10.0), (66.0, -36.0), (104.0, -16.0)
RX0, RY0, RHT = 45.0, 50.0, 47.0                                   # the instrument riser: left end, foot, height
LEAN = math.radians(16); FR = Matrix.Translation((0, RY0, 0)) @ Matrix.Rotation(math.pi / 2 - LEAN, 4, 'X')                 # the riser's front face: local x right, y up the face, z out of it
RSCREWS = [FR @ Vector((RX0 + 5, y, 0)) for y in (42, 6)]
def on_panel(o): o.matrix_world = TILT; return o

# ── drawn wear ───────────────────────────────────────────────────────────────
def hair(d, r, p, q, x, z, l, a, w, v, ch=0):
    c = r.uniform(-.25, .25); d.line([p(x + l * t * math.cos(a + c * t), z + l * t * math.sin(a + c * t)) for t in (0, .33, .66, 1)], fill=v, width=max(1, round(w * q)), joint="curve")
def panel_art():
    """R bare steel (scratches, chips), G hand polish and grime."""
    q = 12; sz = (int((PX1 - PX0) * q), int((PY1 - PY0) * q)); im = [Image.new("L", sz, 0) for _ in range(3)]; d = [ImageDraw.Draw(i) for i in im]; r = random.Random(21)
    def p(x, z): return ((x - PX0) * q, (PY1 - z) * q)
    for _ in range(170):
        x, z = (r.gauss(12, 48), r.gauss(-12, 34)) if r.random() < .7 else (r.uniform(PX0, PX1), r.uniform(PY0, PY1)); hair(d[0], r, p, q, x, z, r.expovariate(1 / 6.0) + 1.5, r.gauss(.5, .8), r.choice([.08, .08, .12]), r.randrange(40, 130))
    for _ in range(9): hair(d[0], r, p, q, r.uniform(-60, 80), r.uniform(-70, 20), r.uniform(6, 17), r.uniform(-.3, 1.1), r.uniform(.16, .28), r.randrange(130, 220))
    for _ in range(80):                                            # chips: round the plate, at the front fold, at the riser's foot
        k = r.random(); a = r.uniform(0, 6.28)
        if k < .3: x, z = 46.5 * math.cos(a) + r.gauss(0, 1), 46.5 * math.sin(a) + r.gauss(0, 1)
        elif k < .7: x, z = r.uniform(PX0, PX1), PY0 + abs(r.gauss(0, 1.6))
        else: x, z = KEYSW[0] + 17 * math.cos(a) + r.gauss(0, 1.5), KEYSW[1] + 17 * math.sin(a) + r.gauss(0, 1.5)
        s = r.uniform(.2, .75); d[0].polygon([p(x + s * r.uniform(.5, 1.2) * math.cos(t * 1.05), z + s * r.uniform(.5, 1.2) * math.sin(t * 1.05)) for t in range(6)], fill=r.randrange(150, 255))
    for _ in range(40): x, z = r.gauss(25, 32), r.gauss(-30, 24); a, b = p(x - 11, z + 9), p(x + 11, z - 9); d[1].ellipse((*a, *b), fill=r.randrange(60, 170))
    im[0] = im[0].filter(ImageFilter.GaussianBlur(.7)); im[1] = im[1].filter(ImageFilter.GaussianBlur(7 * q)); f = os.path.join(TEX, "panel.png"); Image.merge("RGB", im).save(f); return f
def round_art(name, R_, seed, n, plate):
    """Seen from above. R pale scratches, G black print (plate only), B broad dull smears."""
    q = 24 if not plate else 18; s_ = int(2 * R_ * q); im = [Image.new("L", (s_, s_), 0) for _ in range(3)]; d = [ImageDraw.Draw(i) for i in im]; r = random.Random(seed)
    def p(x, z): return ((x + R_) * q, (R_ - z) * q)
    for _ in range(n):
        t, a = r.uniform(0, 6.28), R_ * math.sqrt(r.random()) * .97; hair(d[0], r, p, q, a * math.cos(t), a * math.sin(t), r.expovariate(1 / 4.5) + .8, r.gauss(.7, .7), r.choice([.05, .06, .09]) * (1.8 if plate else 1), r.randrange(40, 150) + (45 if plate else 0))
    for _ in range(16): t, a = r.uniform(0, 6.28), R_ * math.sqrt(r.uniform(.15, .9)); hair(d[0], r, p, q, a * math.cos(t), a * math.sin(t), r.uniform(3, 10), r.gauss(.4, .5), r.uniform(.12, .24), r.randrange(110, 220))
    for _ in range(46 if plate else 40):                           # nicks at the rim
        t = r.uniform(0, 6.28); a = R_ - abs(r.gauss(0, .8 if plate else 1.6)) - .2; x, z = a * math.cos(t), a * math.sin(t); s = r.uniform(.15, .8 if plate else .5)
        d[0].polygon([p(x + s * r.uniform(.5, 1.6) * math.cos(k * 1.05), z + s * r.uniform(.5, 1.2) * math.sin(k * 1.05)) for k in range(6)], fill=r.randrange(110, 230))
    if plate:                                                      # one straight row of plain strokes
        x = -12.6
        while x < 12.6:
            if r.random() > .14: d[1].rectangle((*p(x, -36.2), *p(x + .75, -39.8)), fill=205)
            x += 1.8
        im[1] = im[1].filter(ImageFilter.GaussianBlur(.8))      # faded evenly: patchy wear turns strokes into something like letters
    for _ in range(20): x, z = r.gauss(0, R_ * .4), r.gauss(0, R_ * .4); a, b = p(x - 7, z + 5), p(x + 7, z - 5); d[2].ellipse((*a, *b), fill=r.randrange(60, 200))
    im[0] = im[0].filter(ImageFilter.GaussianBlur(.6)); im[2] = im[2].filter(ImageFilter.GaussianBlur(3 * q)); f = os.path.join(TEX, name); Image.merge("RGB", im).save(f); return f
def drawn(N, L, f, x0, x1, y0, y1):
    c = N.new("ShaderNodeTexCoord").outputs["Object"]; s = N.new("ShaderNodeSeparateXYZ"); L.new(c, s.inputs[0]); k = N.new("ShaderNodeCombineXYZ")
    L.new(rng(N, L, s.outputs[0], x0 * MM, x1 * MM, 0, 1), k.inputs[0]); L.new(rng(N, L, s.outputs[1], y0 * MM, y1 * MM, 0, 1), k.inputs[1])
    t = N.new("ShaderNodeTexImage"); im = bpy.data.images.load(f); im.colorspace_settings.name = 'Non-Color'; t.image = im; t.extension = 'EXTEND'; L.new(k.outputs[0], t.inputs[0])
    q = N.new("ShaderNodeSeparateColor"); L.new(t.outputs[0], q.inputs[0]); return c, s, q.outputs
def hammer(N, L, P, scale):
    """Hammer finish: shallow round dimples a few mm wide that the paint pulled into as it dried."""
    v = N.new("ShaderNodeTexVoronoi"); v.voronoi_dimensions = '2D'; v.feature = 'SMOOTH_F1'; v.inputs["Scale"].default_value = scale; v.inputs["Smoothness"].default_value = 0.55
    w = N.new("ShaderNodeVectorMath"); w.operation = 'ADD'; n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale * .8; L.new(P, n.inputs["Vector"]); m = N.new("ShaderNodeVectorMath"); m.operation = 'SCALE'; m.inputs[3].default_value = .9 / scale
    L.new(n.outputs[1], m.inputs[0]); L.new(P, w.inputs[0]); L.new(m.outputs[0], w.inputs[1]); L.new(w.outputs[0], v.inputs["Vector"]); return v.outputs["Distance"]
def hammer_mat(name, art=True):
    m, N, L, b = new_mat(name); G = geo(N); P = N.new("ShaderNodeTexCoord").outputs["Object"]; sx = N.new("ShaderNodeSeparateXYZ"); L.new(P, sx.inputs[0]); cx = N.new("ShaderNodeCombineXYZ"); L.new(sx.outputs[0] if art else mth(N, L, 'ADD', sx.outputs[0], mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', sx.outputs[1], sx.outputs[2]), .5)), cx.inputs[0]); L.new(mth(N, L, 'ADD', sx.outputs[1], sx.outputs[2]), cx.inputs[1]); h = hammer(N, L, cx.outputs[0], 430.0); big = noise(N, L, P, 38.0, 3.0, 0.6)
    k = mix(N, L, rng(N, L, h, 0.15, 0.6, 0.0, 1.0), lin("#2d3638"), lin("#1e2527")); k = mix(N, L, rng(N, L, big, 0.4, 0.7, 0.0, .45), k, lin("#1b2022")); r_ = rng(N, L, big, 0.32, 0.70, 0.45, 0.54)
    b.inputs["Specular IOR Level"].default_value = 0.34; b.inputs["Metallic"].default_value = 0.0
    k = mix(N, L, dust_on(N, L, P, G, 0.18), k, lin("#8d8982"))
    if art:
        _, _, (bare, hand, _b) = drawn(N, L, panel_art(), PX0, PX1, PY0, PY1); k = mix(N, L, mth(N, L, 'MULTIPLY', hand, 0.45), k, lin("#1b1f20")); k = mix(N, L, bare, k, lin("#a7a49d"))
        L.new(rng(N, L, bare, 0, 1, 0, .9), b.inputs["Metallic"]); r_ = mth(N, L, 'SUBTRACT', r_, mth(N, L, 'MULTIPLY', hand, 0.05)); h = mth(N, L, 'SUBTRACT', h, mth(N, L, 'MULTIPLY', bare, .25))
    else:
        vt = N.new("ShaderNodeVectorTransform"); vt.vector_type = 'NORMAL'; vt.convert_from = 'WORLD'; vt.convert_to = 'OBJECT'; L.new(G.outputs["True Normal"], vt.inputs[0]); tn = N.new("ShaderNodeSeparateXYZ"); L.new(vt.outputs[0], tn.inputs[0])
        crest = mth(N, L, 'MULTIPLY', rng(N, L, tn.outputs[2], .45, .60, 0, 1), rng(N, L, tn.outputs[2], .97, .88, 0, 1)); corner = rng(N, L, sx.outputs[0], (RX0 + 9) * MM, RX0 * MM, 0, .22); fine = noise(N, L, P, 420.0, 4.0, .65)
        bare = mth(N, L, 'MULTIPLY', crest, rng(N, L, mth(N, L, 'ADD', fine, corner), .60, .65, 0, 1))
        for p_ in RSCREWS:                                         # the driver slipped here now and then
            d_ = N.new("ShaderNodeVectorMath"); d_.operation = 'DISTANCE'; d_.inputs[1].default_value = Vector(p_) * MM; L.new(P, d_.inputs[0]); bare = mth(N, L, 'MAXIMUM', bare, rng(N, L, mth(N, L, 'ADD', rng(N, L, d_.outputs["Value"], .0026, .0046, .30, 0), fine), .68, .72, 0, 1))
        k = mix(N, L, bare, k, lin("#9a9891")); L.new(mth(N, L, 'MULTIPLY', bare, .9), b.inputs["Metallic"])
    L.new(k, b.inputs["Base Color"]); L.new(r_, b.inputs["Roughness"]); bump(N, L, b, h, 0.00017, 0.45); return m
def red_mat():
    """Moulded red plastic, years old: palms have polished the crown, the rim is nicked and greyed, dirt sits in the arrows."""
    m, N, L, b = new_mat("red"); G = geo(N); P, s, (scr, _g, smear) = drawn(N, L, round_art("dome.png", DR, 8, 210, False), -DR, DR, -DR, DR); nz = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeTexCoord").outputs["Normal"], nz.inputs[0]); scr = mth(N, L, 'MULTIPLY', scr, rng(N, L, nz.outputs[2], .15, .60, 0, 1)); at = N.new("ShaderNodeAttribute"); at.attribute_name = "arrow"; arrow = at.outputs["Fac"]
    ln_ = N.new("ShaderNodeVectorMath"); ln_.operation = 'LENGTH'; fl = N.new("ShaderNodeVectorMath"); fl.operation = 'MULTIPLY'; fl.inputs[1].default_value = (1, 1, 0); L.new(P, fl.inputs[0]); L.new(fl.outputs[0], ln_.inputs[0]); rad = ln_.outputs["Value"]
    big = noise(N, L, P, 70.0, 4.0, 0.62); fine = noise(N, L, P, 900.0, 3.0, 0.6)
    k = mix(N, L, rng(N, L, big, 0.35, 0.7, 0.0, 1.0), lin("#920f0b"), lin("#780c09")); rim = mth(N, L, 'MULTIPLY', rng(N, L, rad, .0245, .0308, 0, 1), rng(N, L, noise(N, L, P, 420.0, 4.0, .7), .52, .72, 0, .28)); k = mix(N, L, rim, k, lin("#a84a40"))
    k = mix(N, L, mth(N, L, 'MULTIPLY', arrow, rng(N, L, noise(N, L, P, 380.0, 4.0, .7), .34, .56, .25, .92)), k, lin("#aaa391")); k = mix(N, L, mth(N, L, 'MULTIPLY', scr, .7), k, lin("#c98178"))
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (.35, 1.2, 1); mp.inputs["Rotation"].default_value = (0, 0, .5); L.new(P, mp.inputs[0]); ab = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, mp.outputs[0], 900.0, 4.0, .75), .52, .70, 0, .6), rng(N, L, noise(N, L, P, 75.0, 2.0), .54, .68, 0, 1)); k = mix(N, L, ab, k, lin("#b06a60"))
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.0012; ao.samples = 2; k = mix(N, L, rng(N, L, ao.outputs["AO"], .55, .95, .7, 0), k, lin("#2a100c")); k = mix(N, L, dust_on(N, L, P, G, .22), k, lin("#9b8f86")); L.new(k, b.inputs["Base Color"])
    r_ = mth(N, L, 'ADD', rng(N, L, rad, .010, .029, .27, .37), rng(N, L, smear, 0, 1, 0, .07)); r_ = mth(N, L, 'ADD', r_, rng(N, L, big, .3, .7, -.03, .04)); L.new(mth(N, L, 'ADD', r_, mth(N, L, 'MULTIPLY', arrow, .2)), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = .5
    h = mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', noise(N, L, P, 240.0, 2.0), .8), mth(N, L, 'MULTIPLY', scr, .5)); bump(N, L, b, h, 0.00009, 0.5); return m
def yellow_mat():
    m, N, L, b = new_mat("yellow"); G = geo(N); P, s, (scr, ink, smear) = drawn(N, L, round_art("plate.png", 46.0, 15, 170, True), -46, 46, -46, 46); nz = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeTexCoord").outputs["Normal"], nz.inputs[0]); scr = mth(N, L, 'MULTIPLY', scr, rng(N, L, nz.outputs[2], .1, .6, .25, 1)); big = noise(N, L, P, 45.0, 4.0, .62)
    k = mix(N, L, rng(N, L, big, .36, .7, 0, 1), lin("#776a16"), lin("#5a5117")); k = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, smear, .1, .8, .06, .62), rng(N, L, noise(N, L, P, 260.0, 5.0, .7), .35, .65, .2, 1)), k, lin("#4a4223")); k = mix(N, L, ink, k, lin("#141412")); k = mix(N, L, scr, k, lin("#4e4b42")); b.inputs["Specular IOR Level"].default_value = .25
    ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.012; ao.samples = 2; k = mix(N, L, rng(N, L, ao.outputs["AO"], .25, .9, .85, 0), k, lin("#2c2712")); k = mix(N, L, dust_on(N, L, P, G, .45), k, lin("#7e7766")); L.new(k, b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, big, .3, .7, .46, .58), rng(N, L, smear, 0, 1, 0, .08)), b.inputs["Roughness"]); bump(N, L, b, mth(N, L, 'SUBTRACT', noise(N, L, P, 500.0, 2.0), scr), .00005, .5); return m
def brass_mat():
    m, N, L, b = new_mat("brass"); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Metallic"].default_value = 1.0; ao = N.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = 0.0015; ao.samples = 2
    L.new(mix(N, L, rng(N, L, ao.outputs["AO"], .45, .85, .75, 0), lin("#cd9f55"), lin("#5a4020")), b.inputs["Base Color"]); L.new(rng(N, L, noise(N, L, P, 1500.0, 3.0, .6), .3, .7, .22, .30), b.inputs["Roughness"]); return m
def pane_mat():
    m = bpy.data.materials.new("gauge_glass"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (.92, .94, .93, 1); g = N.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = .04
    fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = 1.45; mx = N.new("ShaderNodeMixShader"); L.new(fr.outputs[0], mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(g.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
MF = dict(HAMMER=lambda: hammer_mat("hammer_panel"), HAM2=lambda: hammer_mat("hammer_riser", False), FOLD=lambda: worn("fold_edge", "#2c3537", .36, bare="#9a9891", lo=.50, hi=.66, met=.3, scale=170.0), RED=red_mat, YELLOW=yellow_mat, BRASS=brass_mat, PANE=pane_mat,
    REDN=lambda: coat("red_neck", "#5e100d", .45, dust=.1), BLACKP=lambda: coat("black_plastic", "#121314", .40, grain=.00003, gscale=2400.0, dust=.3, spec=.35), RUBBER=lambda: coat("gasket", "#0b0b0b", .65, dust=.2, spec=.2),
    CHROME=lambda: metal("chrome", "#b2b3b2", .20, scale=1500.0, tarnish="#77746d", tk=.4, dust=.05), STEEL=lambda: metal("steel", "#8d8e8e", .30, scale=1500.0, tarnish="#55534f", tk=.5), SCREW=lambda: metal("screw", "#8a8a88", .29, scale=900.0), BLUED=lambda: metal('blued', '#34373a', .36, scale=1200.0, tarnish='#26282a', tk=.5, dust=.2), KNURL=lambda: metal("knurl", "#6b6e70", .32, scale=1200.0, tarnish="#3f4142", tk=.5),
    HOLE=lambda: plain("hole", "#040404", .8, spec=.1), DIAL=lambda: plain("dial", "#15181a", .55), TICK=lambda: plain("tick", "#a9a493", .6), NEEDLE=lambda: plain("needle", "#b9b29c", .45), TAGM=lambda: metal("tag", "#5c5e5e", .38, scale=1600.0, tarnish="#45433f", tk=.5, dust=.2), INK=lambda: plain("ink", "#0c0c0c", .5),
    CONDUIT=lambda: metal("conduit", "#5d6062", .38, scale=900.0, tarnish="#4a4a48", tk=.6, dust=.3), GREENP=lambda: coat("green_push", "#1a2c24", .50, grain=.000006, dust=.10, spec=.30, var=.05))
NAMES = list(MF)
for i, n in enumerate(NAMES): globals()[n] = i

# ── the panel: one folded sheet ──────────────────────────────────────────────
def sheet(k, prof, x0, x1, mats, edge):
    """A folded sheet: profile (y, z) along x, with closed, slightly rounded ends."""
    n = len(prof)
    for x, xx, sg in ((x0, x0 + .8, 1), (x1, x1 - .8, -1)):
        k.add([(xx, y, z) for y, z in prof] + [(x, y, z - .8) for y, z in prof], [(i, i + 1, i + 1 + n, i + n) for i in range(n - 1)], edge)
    k.add([(x0 + .8, y, z) for y, z in prof] + [(x1 - .8, y, z) for y, z in prof], [(i, i + 1, i + 1 + n, i + n) for i in range(n - 1)], mats, True)
def fold(y0, z0, y1, z1, r, a0, a1, n=8): return [(y0 + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), z0 + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
k = Kit(); r = 4.0
f1 = fold(PY0 + r, -r, 0, 0, r, 180, 90); f2 = fold(PY1 - r, -r, 0, 0, r, 90, 0); prof = [(PY0, -70)] + f1 + f2 + [(PY1, -90)]
sheet(k, prof, PX0, PX1, [HAMMER] + [FOLD] * 8 + [HAMMER] + [FOLD] * 8 + [HAMMER], FOLD)
P3 = Matrix.Identity(4)
for x, y in ((-46, -76), (118, -76), (-46, 80), (12, 80)): screw(k, facing(x, y, 0, 'z'), r=4.2, h=2.0, turn=x)
on_panel(k.obj("panel"))

# ── the hero: plate, collar, neck, head ──────────────────────────────────────
k = Kit(); k.lathe([(0, 45.2), (.3, 45.6), (2.1, 45.6), (2.6, 45.0), (2.6, 17.0)], YELLOW, seg=192, smooth=False, cap=False); on_panel(k.obj("yellow_plate"))
k = Kit(); k.lathe([(2.6, 21.5), (3.4, 21.8), (4.2, 21.5), (4.2, 19)], RUBBER, seg=96); k.lathe([(4.2, 20.2), (4.8, 20.9), (9.4, 20.9), (10.4, 20.0), (10.4, 16.4), (9.6, 16)], BLUED, seg=128, cap=False)
for i in range(6): a = 2 * math.pi * i / 6 + .3; k.at(20.4 * math.cos(a), 20.4 * math.sin(a), 0, a); k.box(-.4, .75, -2.2, 2.2, 5.2, 9.8, HOLE, c=.1)
k.T = Matrix.Identity(4); k.lathe([(7, 16.3), (13.5, 16.3), (14.2, 15.6), (14.2, 13.4)], BLACKP, seg=96, cap=False); k.lathe([(10, 13.4), (30, 13.4)], REDN, seg=96, cap=False); on_panel(k.obj("collar"))
def arrow_field(X, Y):
    """Signed distance, mm (negative inside), to two bent arrows about the centre: turn to release."""
    D = np.full(X.shape, 1e3); R_, w, sp = 18.0, 1.55, math.radians(74)
    for a0 in (math.radians(200), math.radians(20)):
        r_ = np.hypot(X, Y); t = (np.arctan2(Y, X) - a0) % (2 * math.pi); t = np.where(t > math.pi * 1.6, t - 2 * math.pi, t); s_ = t * R_
        body = np.maximum(np.abs(r_ - R_) - w, np.maximum(-s_, s_ - sp * R_)); u = s_ - sp * R_                                  # head: a triangle on the arc's end
        head = np.maximum(-u, (np.abs(r_ - R_) - (3.9 - u * .62)) * .85); D = np.minimum(D, np.minimum(body, head))
    return D
def dome():
    prof = [(DRIM - 5.0, 14.0), (DRIM - 2.6, 24.0), (DRIM - 2.0, 28.6), (DRIM - 1.4, 30.2), (DRIM - .2, 30.9), (DRIM + 1.5, DR), (DRIM + 4.0, DR)]
    c0, n = 960, 116; cr = 6.2                                     # rounded shoulder, then a shallow crown
    zc = DRIM + 4.0; sh = [(zc + cr * math.sin(a), DR - cr + cr * math.cos(a)) for a in (math.radians(64) * i / 14 for i in range(1, 15))]
    zs, rs = sh[-1]; top = [(DZ - (DZ - zs) * (x / rs) ** 2.15, x) for x in (rs * (1 - i / n) for i in range(1, n))]
    P_ = prof + sh + top; ang = np.arange(c0) * 2 * math.pi / c0; Z = np.array([p[0] for p in P_])[:, None]; Rr = np.array([p[1] for p in P_])[:, None]
    X, Y = Rr * np.cos(ang), Rr * np.sin(ang); D = arrow_field(X, Y); f = 1 / (1 + np.exp(np.clip(D / .11, -40, 40))); f[:len(prof)] = 0; Zz = Z - .55 * f
    vs = np.stack([X, Y, np.broadcast_to(Zz, X.shape)], -1).reshape(-1, 3); m = len(P_)
    fs = [(i * c0 + j, i * c0 + (j + 1) % c0, (i + 1) * c0 + (j + 1) % c0, (i + 1) * c0 + j) for i in range(m - 1) for j in range(c0)] + [tuple(range((m - 1) * c0, m * c0))]
    k = Kit(); k.add([tuple(v) for v in vs], fs, RED, True); o = k.obj("red_head"); a = o.data.attributes.new("arrow", 'FLOAT', 'POINT'); a.data.foreach_set("value", f.reshape(-1).astype(np.float32)); return on_panel(o)
dome()

# ── beside it: key switch, tag, guarded push button, knob ────────────────────
k = Kit(); k.at(*KEYSW, 0); k.lathe([(0, 15.6), (.8, 16.0), (1.8, 15.6), (1.8, 14)], RUBBER, seg=96); n = 72                    # knurled ring nut
vs = [((rr + (.45 if (j % 2) else 0) * kn) * math.cos(2 * math.pi * j / (2 * n)), (rr + (.45 if (j % 2) else 0) * kn) * math.sin(2 * math.pi * j / (2 * n)), z) for z, rr, kn in ((1.8, 13.6, 0), (2.5, 14.3, 1), (7.2, 14.3, 1), (8.0, 13.6, 0), (8.0, 11.2, 0), (7.6, 11, 0)) for j in range(2 * n)]
k.add(vs, [(l * 2 * n + j, l * 2 * n + (j + 1) % (2 * n), (l + 1) * 2 * n + (j + 1) % (2 * n), (l + 1) * 2 * n + j) for l in range(5) for j in range(2 * n)], CHROME)
k.lathe([(7.0, 11.0), (10.4, 11.0), (11.2, 10.3), (11.2, 7.4), (10.7, 7.0), (10.7, 1)], BLACKP, seg=96); k.lathe([(10.7, 6.9), (11.8, 6.7), (12.0, 6.2)], STEEL, seg=64)
T = k.T; k.T = T @ Matrix.Rotation(math.radians(-28), 4, 'Z'); k.box(-3.6, 3.6, -1.0, 1.0, 11, 19.5, STEEL, c=.25)                 # the key: blade shoulder, then a moulded bow
bow = [(-4.4, 17.5), (4.4, 17.5), (6.2, 20.5), (9.6, 24.5), (10.6, 30), (8.6, 35.2), (4.2, 38), (-4.2, 38), (-8.6, 35.2), (-10.6, 30), (-9.6, 24.5), (-6.2, 20.5)]
holed(k, shape(bow, 1.4, 5), [(3.0 * math.cos(2 * math.pi * i / 48), 33.0 + 2.2 * math.sin(2 * math.pi * i / 48)) for i in range(48)], (0, 31), -1.9, 1.9, 'y', BLACKP, ch=.6, n=144)
k.T = Matrix.Identity(4); on_panel(k.obj("key_switch"))
k = Kit(); k.at(*TAG, 0); k.box(-15, 15, -4.6, 4.6, 0, .9, TAGM, c=.2, edge=STEEL)
rt = random.Random(4); strokes(k, -10.2, 10.2, 1.5, 3.0, 1.5, .6, lambda a, t: (a, t, .93), rt, INK, gaps=.15, dots=0)
for s_ in (-1, 1): k.at(TAG[0] + 12.7 * s_, TAG[1], .9); k.lathe([(0, 1.3), (.4, 1.2), (.7, .7)], SCREW, seg=20)
k.at(*PUSH, 0); k.lathe([(0, 15), (.6, 15.4), (1.4, 15.0)], RUBBER, seg=96); k.lathe([(1.4, 14.0), (2.0, 14.6), (11.6, 14.6), (12.6, 13.8), (12.6, 12.4), (12.0, 11.9), (3.0, 11.9)], CHROME, seg=128, cap=False); k.lathe([(3, 11.3), (9.8, 11.3), (10.8, 10.9), (11.5, 10.0), (11.9, 8.4), (12.2, 5.8), (12.35, 3.0), (12.4, .4)], GREENP, seg=96)
k.at(-74, 40, 0); k.lathe([(0, 13), (1.2, 13), (1.6, 12.4)], STEEL, seg=96); n = 48; vs = [((rr + (.6 if (j % 4 < 2) else 0) * kn) * math.cos(2 * math.pi * j / (4 * n)), (rr + (.6 if (j % 4 < 2) else 0) * kn) * math.sin(2 * math.pi * j / (4 * n)), z) for z, rr, kn in ((1.8, 10.2, 0), (2.4, 10.8, 1), (15.5, 10.4, 1), (16.4, 9.6, 0), (16.4, .5, 0)) for j in range(4 * n)]
k.add(vs, [(l * 4 * n + j, l * 4 * n + (j + 1) % (4 * n), (l + 1) * 4 * n + (j + 1) % (4 * n), (l + 1) * 4 * n + j) for l in range(4) for j in range(4 * n)], KNURL); k.box(-.5, .5, 2.5, 9.6, 16.3, 16.6, TICK, c=.05)
k.T = Matrix.Identity(4); on_panel(k.obj("controls"))

# ── the riser with the load gauge ────────────────────────────────────────────
k = Kit(); dy = RHT * math.tan(LEAN); r = 3.5
prof = [(RY0, 0), (RY0 + dy - r * .7, RHT - r * 1.6)] + [(RY0 + dy + r - r * math.cos(a), RHT - r + r * math.sin(a)) for a in (math.radians(16 + 74 * i / 7) for i in range(8))] + [(PY1 - 6, RHT), (PY1 - 3, RHT - 3), (PY1 - 3, 0)]
nP = len(prof); sheet(k, prof, RX0, PX1 - 14, HAM2, FOLD); k.add([(RX0 + .3, y, z - .4) for y, z in prof], [tuple(range(nP))], HAM2)
k.box(RX0 - .2, PX1 - 14, RY0 - 9, RY0 + 2, 0, 1.6, HAM2, c=.4, edge=FOLD)                                                        # its foot flange, screwed down
for x in (RX0 + 9, RX0 + 66, RX0 + 122): screw(k, facing(x, RY0 - 4.8, 1.6, 'z'), r=2.9, h=1.4, turn=x)
k.T = FR
for x, y in ((RX0 + 5, 42), (RX0 + 5, 6)): screw(k, Matrix.Translation((x, y, 0)), r=2.4, h=1.1, turn=x + y)
on_panel(k.obj("riser"))
GC, GR = (RX0 + 32.0, 24.0), 20.0; GF = FR @ Matrix.Translation((GC[0], GC[1], 0)); k = Kit(); k.T = GF
k.lathe([(.5, GR - 1), (.6, .5)], DIAL, seg=96)
def tick(a, r0, r1, w): k.T = GF @ Matrix.Rotation(a, 4, 'Z'); k.add([(-w / 2, r0, .75), (w / 2, r0, .75), (w / 2, r1, .75), (-w / 2, r1, .75)], [(0, 1, 2, 3)], TICK)
for i in range(21): tick(math.radians(120 - 12 * i), 12.6 if i % 5 == 0 else 14.8, 17.2, 1.0 if i % 5 == 0 else .5)
k.T = GF; k.lathe([(.7, 2.6), (2.6, 2.5), (3.0, 2.0)], STEEL, seg=40); on_panel(k.obj("gauge"))
k = Kit(); k.T = GF; pr = [(0, GR), (0, GR + 1.0), (.8, GR + 1.6), (3.6, GR + 1.6), (4.6, GR + 1.0), (5.0, GR + .1), (4.7, GR - .7), (3.8, GR - 1.3), (.6, GR - 1.5)]; k.lathe(pr, BRASS, seg=160, cap=False); on_panel(k.obj("gauge_bezel"))
k = Kit(); k.add([(-.75, -6.5, 1.9), (.75, -6.5, 1.9), (.6, 6, 1.9), (.18, 15.6, 1.9), (-.18, 15.6, 1.9), (-.6, 6, 1.9)], [(0, 1, 2, 3, 4, 5)], NEEDLE); needle = k.obj("needle")
k = Kit(); k.T = GF; k.lathe([(3.6, GR - 1.3), (3.65, .4)], PANE, seg=96); on_panel(k.obj("gauge_pane"))
# further along: a small riveted plate with one row of strokes
k = Kit(); k.T = FR @ Matrix.Translation((RX0 + 84, 31, 0)); k.box(-17, 17, -6, 6, 0, .9, TAGM, c=.2, edge=STEEL); rt = random.Random(9); strokes(k, -11.5, 11.5, 1.8, 3.6, 1.8, .7, lambda a, t: (a, t, .93), rt, INK, gaps=.15, dots=0); T = k.T
for s_ in (-1, 1): k.T = T @ Matrix.Translation((14.4 * s_, 0, .9)); k.lathe([(0, 1.3), (.4, 1.2), (.7, .7)], SCREW, seg=20)
on_panel(k.obj("riser_plate"))

# ── cable gland and armoured conduit at the back edge ────────────────────────
k = Kit(); gx, gy = -72.0, 78.0; k.at(gx, gy, 0); k.lathe([(0, 12.6), (.6, 13), (1.6, 12.6)], RUBBER, seg=64); k.lathe([(1.6, 12.4), (2.4, 13.4), (8.4, 13.4), (9.2, 12.4)], KNURL, seg=6, smooth=False); k.lathe([(9.2, 9.6), (13, 9.6)], KNURL, seg=48); k.at(gx, gy, 0, .3); k.lathe([(13, 11.4), (13.8, 12.4), (20.5, 12.4), (21.5, 11.0), (25, 9.4), (26, 8.0)], KNURL, seg=6, smooth=False)
k.T = Matrix.Identity(4); path = curve([(gx, gy, 24), (gx - 1, gy + 2, 48), (gx - 9, gy + 14, 78), (gx - 28, gy + 36, 98), (gx - 60, gy + 70, 92), (gx - 90, gy + 100, 40), (gx - 100, gy + 112, -60)], .8); rings, nr, l = [], None, 0.0
for i, p in enumerate(path):
    t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); nr = Vector((1, 0, 0)) if nr is None else nr; nr = (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); l += (p - path[i - 1]).length if i else 0; u = (l / 4.6) % 1.0; rr = 7.9 + (.95 * math.sin(math.pi * min(u / .72, 1)) ** .6 if u < .72 else 0)
    rings.append([tuple(p + (nr * math.cos(a) + bn * math.sin(a)) * rr) for a in (2 * math.pi * j / 40 for j in range(40))])
loft(k, rings, CONDUIT); on_panel(k.obj("conduit"))
LATE_N = len(LATE); MATS = [MF[n]() for n in NAMES]
for me, idx in LATE:
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update()

# ── camera frame ─────────────────────────────────────────────────────────────
YAW, EL, DIST, LENS, FSTOP = math.radians(15), math.radians(16.5), 420.0, 75.0, 11.0
AIM, FOCUS = Vector((13.0, 0.0, 33.5)), Vector((-3.0, -19.0, 40.0))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yw, el, di = YAW - math.radians(2.8) * math.sin(ph), EL + math.radians(.8) * push, DIST - 26.0 * push; aim = AIM + Vector((-5.0, 0, 0)) * push
    loc = aim + di * Vector((-math.sin(yw) * math.cos(el), -math.cos(yw) * math.cos(el), math.sin(el))); W_ = lambda v: TILT @ (v * MM)
    d = (W_(aim) - W_(loc)).normalized(); q = d.to_track_quat('-Z', 'Y'); return W_(loc), q.to_euler(), (W_(FOCUS) - W_(loc)).dot(d)
C0 = cam_at(1); CP = C0[0]; VD = Vector((math.sin(YAW), math.cos(YAW), 0)); VR = Vector((math.cos(YAW), -math.sin(YAW), 0))      # the hall is laid out along the line of sight
def hall(right, dist, z): p = CP + VD * dist + VR * right; return Vector((p.x, p.y, z))
HALL = Matrix.Translation((CP.x, CP.y, 0)) @ Matrix.Rotation(-YAW, 4, 'Z')                                                           # x right, y away, z up, metres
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

# ── the hall ─────────────────────────────────────────────────────────────────
COLL, PI = sc.collection, math.pi
def paint(name, col, rough, dirt="#2b2b2a", met=0.0, scale=3.0):
    m, N, L, b = new_mat(name); P = N.new("ShaderNodeTexCoord").outputs["Object"]; g = noise(N, L, P, scale, 4.0, .62); L.new(mix(N, L, rng(N, L, g, .45, .75, 0, .5), lin(col), lin(dirt)), b.inputs["Base Color"]); L.new(rng(N, L, g, .3, .7, rough - .05, rough + .1), b.inputs["Roughness"]); b.inputs["Metallic"].default_value = met; return m
def glow(name, col, e):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = (.02, .02, .02, 1); b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = e; m.cycles.emission_sampling = 'NONE'; return m
RW, RD, RS, RK = paint("robot_paint", "#a3a5a3", .38), paint("robot_dark", "#2b2f32", .42), paint("robot_steel", "#8a8d8f", .3, met=.9), paint("robot_cable", "#101112", .5)
Z_T, A1, HS, L2, L3, W5OFF, TOOL = .36, .15, .34, .68, .66, .11, .30; LT = W5OFF + TOOL; RSC = 1.25
def build_robot(root):
    """Six axes: root > turret (z) > upper arm (y) > forearm (y) > wrist (y) > spindle. Same joints as agent-robot-cell's arms, other tool."""
    MI = [RW, RD, RS, RK]; W_, D_, S_, R_ = range(4); b = MB()
    b.bx(-.33, .33, -.33, .33, 0, .025, D_); b.bx(-.27, .27, -.27, .27, .025, .2, D_); b.cyl((0, 0, .29), .19, .14, 'Z', D_, seg=48); b.obj("r_base", MI, root, bevel=.006); t = MB()
    t.cyl((0, 0, .06), .175, .12, 'Z', W_, seg=48); t.bx(-.13, .25, -.16, .12, .06, .46, W_); t.cyl((A1, -.165, HS), .12, .03, 'Y', D_, seg=40); t.cyl((-.02, -.17, .26), .075, .05, 'Y', D_, seg=32); turret = t.obj("r_turret", MI, root, (0, 0, Z_T), bevel=.035); u = MB()
    u.cyl((0, .205, 0), .14, .16, 'Y', W_, seg=48); u.cyl((0, .30, 0), .10, .035, 'Y', D_, seg=40); u.tbox((0, .205, L2 / 2), 'Z', .2, .13, .15, .12, L2 - .06, W_); u.cyl((0, .205, L2), .11, .15, 'Y', W_, seg=48); u.cyl((0, .29, L2), .075, .03, 'Y', D_, seg=32); u.bx(-.115, -.095, .17, .24, .2, .5, D_); upper = u.obj("r_upper", MI, turret, (A1, 0, HS), bevel=.03); f = MB()
    f.cyl((0, .02, 0), .115, .23, 'Y', W_, seg=48); f.bx(-.26, 0, -.1, .1, -.085, .11, W_); f.cyl((-.29, 0, .01), .075, .07, 'X', D_, seg=32); f.cyl((-.33, 0, .01), .05, .02, 'X', S_, seg=24); f.cyl((.31, 0, 0), .085, .48, 'X', W_, seg=40, r2=.066); f.cyl((.12, 0, 0), .09, .025, 'X', D_, seg=40)
    f.bx(.53, .66, .058, .078, -.055, .055, D_); f.bx(.53, .66, -.078, -.058, -.055, .055, D_); f.cyl((.60, 0, 0), .06, .03, 'X', D_, seg=32); fore = f.obj("r_fore", MI, upper, (0, 0, L2), bevel=.012); w = MB()
    w.cyl((0, 0, 0), .055, .11, 'Y', W_, seg=40); w.cyl((.05, 0, 0), .045, .07, 'X', D_, seg=32); w.cyl((.1, 0, 0), .05, .02, 'X', S_, seg=32)                    # wrist, then a grinding spindle on its mount
    w.bx(.11, .135, -.07, .07, -.07, .07, D_); w.cyl((.20, 0, 0), .058, .13, 'X', D_, seg=32); w.cyl((.285, 0, 0), .045, .04, 'X', S_, seg=32, r2=.022); w.cyl((.33, 0, 0), .012, .06, 'X', S_, seg=16); w.cyl((.375, 0, 0), .05, .03, 'X', S_, seg=32); w5 = w.obj("r_wrist", MI, fore, (L3, 0, 0), bevel=.006)
    return dict(turret=turret, upper=upper, fore=fore, w5=w5)
def cables(rb):
    bpy.context.view_layer.update(); pts = [("turret", (-.10, 0, .47)), ("turret", (-.12, .10, .50)), ("upper", (-.125, .20, .12)), ("upper", (-.125, .20, .40)), ("upper", (-.11, .20, .62)), ("fore", (-.22, 0, .16)), ("fore", (.05, 0, .135)), ("fore", (.30, 0, .105)), ("fore", (.5, 0, .085))]
    cu = bpy.data.curves.new("r_cable", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = .02 * RSC; cu.bevel_resolution = 3; cu.resolution_u = 10; sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1); sp.order_u = 3; sp.use_endpoint_u = True; g = {}
    for i, (lk, p) in enumerate(pts): sp.points[i].co = (*(rb[lk].matrix_world @ Vector(p)), 1.0); g.setdefault(lk, []).append(i)
    cu.materials.append(RK); co_ = bpy.data.objects.new("r_cable", cu); COLL.objects.link(co_)
    for lk, idx in g.items(): h = co_.modifiers.new("hook_" + lk, 'HOOK'); h.object = rb[lk]; h.vertex_indices_set(idx); h.matrix_inverse = rb[lk].matrix_world.inverted()
def ik(tip):
    th = math.atan2(tip.y, tip.x); wx = math.hypot(tip.x, tip.y) - A1; wz = tip.z + LT - (Z_T + HS); c = (wx * wx + wz * wz - L2 * L2 - L3 * L3) / (2 * L2 * L3); g = -math.acos(max(-1, min(1, c)))
    al = math.atan2(wz, wx) - math.atan2(L3 * math.sin(g), L2 + L3 * math.cos(g)); j2 = PI / 2 - al; phi = -(al + g); return th, j2, phi - j2, PI / 2 - phi
def ss(u): u = min(1.0, max(0.0, u)); return u * u * u * (u * (u * 6 - 15) + 10)
TH0, TH1 = -50.0, 14.0
def side(f):                                                       # 0 at the first fixture, 1 at the second; one there-and-back a loop
    t = ((f - 1) / NF) % 1.0; return ss((t - .20) / .23) - ss((t - .70) / .23)
def tip_at(f):
    """The spindle's tip, robot units: strokes along the work at each fixture, up and over in between."""
    p = 2 * PI * (f - 1) / NF; s_ = side(f); work = (2 * s_ - 1) ** 4; th = math.radians(TH0 + (TH1 - TH0) * s_) + work * .055 * math.sin(6 * p); r_ = .78 + .10 * s_ + work * .05 * math.sin(6 * p + 1.2) - .10 * (1 - work); return Vector((r_ * math.cos(th), r_ * math.sin(th), RTIP + .20 * (1 - work) + work * .012 * math.sin(3 * p)))
RTIP = .86
ROOT = HALL @ Matrix.Translation((-1.04, 6.2, 0)) @ Matrix.Rotation(math.radians(0), 4, 'Z') @ Matrix.Scale(RSC, 4)
root = bpy.data.objects.new("robot", None); COLL.objects.link(root); root.matrix_world = ROOT; rb = build_robot(root)
def pose(f): return ik(tip_at(f))
def set_pose(f, key=False):
    for (n_, ax), v in zip((("turret", 2), ("upper", 1), ("fore", 1), ("w5", 1)), pose(f)):
        rb[n_].rotation_euler[ax] = v
        if key: rb[n_].keyframe_insert("rotation_euler", index=ax, frame=f)
rb["turret"].location  # (kept: joints are children, so their places follow)
cables(rb)
HB = {n_: MB() for n_ in ("dark", "mid", "steel", "wall", "win", "lamp", "pit")}
def hb(n_, *a): HB[n_].bx(*a)
hb("wall", -12, 12, 17.0, 17.2, 0, 9); hb("wall", -12, 12, 1.0, 17, -.1, 0)
for i in range(-3, 4):                                             # tall steel windows in the far wall, small panes
    x = 2.7 * i + .5; hb("win", x - .95, x + .95, 16.9, 16.95, 2.0, 6.6)
    for j in range(5): hb("dark", x - 1 + .5 * j - .03, x - 1 + .5 * j + .03, 16.8, 16.88, 1.95, 6.65)
    for j in range(8): hb("dark", x - 1, x + 1, 16.8, 16.88, 2.0 + .65 * j - .03, 2.0 + .65 * j + .03)
for x in (-5.6, -2.55, 2.0, 5.2):                                  # columns as real I-sections, crane rail on brackets
    for y in (11.5,): hb("mid", x - .17, x + .17, y - .02, y + .02, 0, 7); hb("mid", x - .19, x - .15, y - .17, y + .17, 0, 7); hb("mid", x + .15, x + .19, y - .17, y + .17, 0, 7); hb("mid", x - .3, x + .3, y - .5, y, 3.1, 3.3)
hb("mid", -9, 9, 10.95, 11.25, 3.3, 3.36); hb("mid", -9, 9, 11.07, 11.13, 3.36, 3.8); hb("mid", -9, 9, 10.95, 11.25, 3.8, 3.86)
def press(x, y, s_):                                               # a C-frame press: frame plates, ram, bolster, guide rods, motor
    for d in (-.45, .45): hb("mid", x - .55 * s_, x + .75 * s_, y + d - .05, y + d + .05, 0, 2.9 * s_)
    hb("dark", x - .5, x + .7, y - .4, y + .4, 2.0 * s_, 2.8 * s_); hb("steel", x - .3, x + .4, y - .35, y + .35, 1.55 * s_, 1.68 * s_); hb("steel", x - .4, x + .6, y - .5, y + .5, .92, 1.04); HB["dark"].cyl((x + .1, y, 3.05 * s_), .22, .6, 'X', 0, seg=32)
    for d in (-.24, .24): HB["steel"].cyl((x + d, y - .3, 1.8 * s_), .035, .6, 'Z', 0, seg=20)
press(-3.2, 9.8, 1.0); press(2.3, 9.8, .95)
for a, ra in ((TH0, .78), (TH1, .88)):                                                # the robot's two fixtures: table, clamps, a turned casting
    c = HALL.inverted() @ (ROOT @ Vector((ra * math.cos(math.radians(a)), ra * math.sin(math.radians(a)), 0))); zt = (RTIP - .03) * RSC
    hb("dark", c.x - .42, c.x + .42, c.y - .35, c.y + .35, zt - .42, zt - .32); HB["dark"].cyl((c.x, c.y, (zt - .42) / 2), .14, zt - .42, 'Z', 0, seg=32); HB["steel"].cyl((c.x, c.y, zt - .23), .24, .18, 'Z', 0, seg=48, r2=.20); HB["steel"].cyl((c.x, c.y, zt - .08), .12, .14, 'Z', 0, seg=48)
    for d in (-.33, .33): hb("steel", c.x + d - .04, c.x + d + .04, c.y - .05, c.y + .05, zt - .32, zt - .1)
for x, y, z in ((-2.9, 13.5, 2.95), (1.35, 13.5, 2.95)): HB["lamp"].cyl((x, y, z), .20, .05, 'Z', 0, seg=32); HB["dark"].cyl((x, y, z + .17), .24, .30, 'Z', 0, seg=32, r2=.07); HB["dark"].cyl((x, y, z + 1.4), .015, 2.2, 'Z', 0, seg=8)
HM = dict(dark=paint("h_dark", "#15181a", .5), mid=paint("h_mid", "#3b464b", .5), steel=paint("h_steel", "#7b7f82", .32, met=.9), wall=paint("h_wall", "#20262a", .75), win=glow("h_window", (.30, .42, .52), .27), lamp=glow("h_lamp", (1.0, .74, .44), 2.2), pit=paint("h_pit", "#0b0c0d", .8))
for n_, mb in HB.items(): o = mb.obj("hall_" + n_, [HM[n_]], None, bevel=0.0, smooth=False); o.matrix_world = HALL

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None, frame=None):
    F = TILT @ Matrix.Scale(MM, 4) if frame is None else frame; u = MM if frame is None else 1.0
    l_ = bpy.data.lights.new(name, 'AREA'); l_.color = col; l_.energy = energy; l_.shape = 'RECTANGLE'; l_.size = size * u; l_.size_y = (sy or size) * u
    if spread: l_.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l_); COLL.objects.link(o); a, b = F @ Vector(loc), F @ Vector(target); o.location = a; o.rotation_euler = (b - a).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
area("key", (1.0, .80, .57), .62, 110, (-250, -40, 300), (0, 0, 20), sy=80, spread=60)
area("sky", (.62, .78, 1.0), .27, 260, (240, 260, 330), (20, 0, 10), sy=160, spread=90)
area("fill", (.62, .79, 1.0), .09, 320, (120, -460, 180), (20, 0, 20), sy=220)
area("bezel_glow", (1.0, .86, .66), .07, 60, (-60, -230, 210), (70, 55, 25), sy=120, spread=24)
area("robot_key", (1.0, .88, .74), 190, 1.0, (-2.6, 4.2, 3.6), (-.5, 6.2, 1.5), sy=1.0, frame=HALL); area("robot_rim", (.60, .78, 1.0), 170, 2.0, (1.2, 9.0, 4.2), (-.5, 6.2, 1.5), sy=1.2, frame=HALL); area("hall_fill", (.60, .76, 1.0), 120, 5, (1.0, 8.0, 6.6), (0, 11.5, 1), sy=4, frame=HALL)
work = area("work_lamp", (.86, .93, 1.0), .14, 34, (0, 200, 190), (0, 0, 44), sy=120, spread=70)                                  # the lamp on the robot's arm, as the button sees it
def work_at(f): s_ = side(f - 3); return Vector((-150 + 235 * s_, 175 + 20 * math.sin(math.pi * s_), 175 + 25 * math.sin(math.pi * s_)))
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.010, .012, .0135, 1)

# ── motion ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = .01; cam.clip_end = 60; cam.lens = LENS; cam.dof.aperture_fstop = FSTOP
co = bpy.data.objects.new("cam", cam); COLL.objects.link(co); sc.camera = co
def needle_at(f): p = 2 * PI * (f - 1) / NF; s_ = side(f - 7); w_ = (2 * s_ - 1) ** 4; return math.radians(26 - 44 * (1 - w_) + 5.0 * math.sin(6 * p + .4) * w_ + 2.2 * math.sin(2 * p) + 1.0 * math.sin(11 * p))
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("|301-1|: camera %.1e m, joints %.1e, needle %.1e, lamp %.1e" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(pose(1), pose(NF + 1))), abs(needle_at(1) - needle_at(NF + 1)), (work_at(1) - work_at(NF + 1)).length)); raise SystemExit
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f); set_pose(f, True)
    M_ = TILT @ Matrix.Scale(MM, 4) @ GF @ Matrix.Rotation(needle_at(f), 4, 'Z') @ Matrix.Scale(1 / MM, 4); needle.location = M_.translation; needle.rotation_euler = M_.to_euler(); needle.keyframe_insert("location", frame=f); needle.keyframe_insert("rotation_euler", frame=f)
    a = TILT @ (work_at(f) * MM); work.location = a; work.rotation_euler = (TILT @ (Vector((0, 0, 44)) * MM) - a).to_track_quat('-Z', 'Y').to_euler(); work.keyframe_insert("location", frame=f); work.keyframe_insert("rotation_euler", frame=f)
# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 6; cy.transparent_max_bounces = 4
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
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
