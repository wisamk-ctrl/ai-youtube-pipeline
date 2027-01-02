"""layered-hardware-stack, Blender Cycles: a compute module opened up layer by layer on an assembly fixture, seen low and close at its near corner.

From the bottom: a machined aluminium cooling plate with copper tubes and hose fittings; a heavy black power board with copper bars, chokes and cans;
a green board on a milled stiffener with four large processors; a slate board with upright memory modules; a worn steel top frame.
Four steel guide rods carry every layer; springs between the layers hold them apart.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). One thing drives everything, a pure function of the frame number (stroke): two motor-driven lead
screws turn and pull the top frame down; the springs share the travel, so each layer moves in proportion; then the screws turn back.
  - screw angle = 2 pi * drop / LEAD, so the thread always moves with its nut;   - the camera glides on a small closed ellipse.
Nothing glows. Gold appears once: the row of blade contacts under the processor board, which enters its socket as the stack closes.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check the loop, the clearances and the speeds, and stop.

Authored in millimetres, built in metres. Top of the cooling plate z = 0; the module's near corner is the origin; the lens is at -x, -y.
No logos, labels, digits or letters.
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
TAU = 2 * math.pi
DROP = (0.0, 8.0, 21.0, 36.0, 49.0)                               # how far each layer comes down at full stroke: power, processors, memory, frame (0 = cooling plate)
HOLD, LEAD, PITCH = 12, 18.0, 6.0                                 # frames of rest at each end; three-start thread: 18 mm per turn, crests 6 mm apart
def stroke(f):
    """0 = open, 1 = as far closed as the fixture goes; eased at both ends"""
    u = (f - 1) % NF; n = NF // 2 - HOLD; u = NF - u if u > NF // 2 else u
    t = min(1.0, max(0.0, (u - HOLD / 2) / n)); return 0.5 - 0.5 * math.cos(math.pi * t)
def spin(f): return TAU * DROP[4] * stroke(f) / LEAD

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
    f = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 1100.0, 1.0), 0.62, 0.80, 0.0, 1.0), rng(N, L, noise(N, L, P, 90.0, 2.0), 0.40, 0.66, 0.15, 1.0))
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
    def prism(s, out, a0, a1, axis, mat, c=0.15, edge=None, side=None):
        """A closed outline pushed along an axis, with chamfered rims. axis 'y': outline is (x, z); axis 'x': outline is (y, z)."""
        n = len(out); ar = sum(out[i][0] * out[(i + 1) % n][1] - out[(i + 1) % n][0] * out[i][1] for i in range(n)); P = [Vector((*p, 0)) for p in (out if ar > 0 else out[::-1])]; ins = []
        for i in range(n):
            a = (P[i] - P[i - 1]).normalized(); b = (P[(i + 1) % n] - P[i]).normalized(); na, nb = Vector((-a.y, a.x, 0)), Vector((-b.y, b.x, 0)); m = na + nb
            m = m.normalized() if m.length > 1e-6 else na; ins.append(P[i] + m * (c / max(0.5, m.dot(na))))
        L_ = [(ins, a0), (P, a0 + c), (P, a1 - c), (ins, a1)] if c else [(P, a0), (P, a1)]
        vs = [((p.x, a, p.y) if axis == 'y' else (a, p.x, p.y) if axis == 'x' else (p.x, p.y, a)) for ring, a in L_ for p in ring]; fs, ms = [], []; e = mat if edge is None else edge
        for l in range(len(L_) - 1):
            for k in range(n): a, b = l * n + k, l * n + (k + 1) % n; fs.append((a, b, b + n, a + n)); ms.append(e if l != 1 else mat if side is None else side)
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
        me.update(); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for f_ in bm.faces: f_.smooth = True
        for e_ in bm.edges: e_.smooth = len(e_.link_faces) == 2 and e_.calc_face_angle(0.0) < 0.42        # round where it is round, crisp at real edges
        bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o

NAMES = ("BOARDB BOARDG BOARDS FR4 FR4D FR4S MODG GOLD ALU ALU2 ALUEDGE EDGE COPPER COPEDGE STEEL STEEL2 TURNED IRON FRAME BED ROD THREAD SPRING BLACKS NICK DARKMARK PADGREY RUBBER WIREG WIREB BAR BAREDGE LATCH SPREAD PLAST TIN MLCC TANT "
         "RESIST EPOXY ALUCAN FERRITE FIN MARK CANMARK HOLE SUBM BENCH CASE CASE2 BOXA BOXB WALL PANE").split()
for i, n in enumerate(NAMES): globals()[n] = i
H90 = math.pi / 2; R = random.Random(11)
def nut(k, z0, z1, af, a0, mat):                                    # a hexagon with turned chamfers: the corner radius shrinks at both faces
    n = 96; R = af / math.sqrt(3); rows = []
    for z, lim in ((z0, .90), (z0 + .5, .985), (z0 + .8, 2), (z1 - .8, 2), (z1 - .5, .985), (z1, .90)):
        o = []
        for i in range(n): a = 2 * math.pi * i / n; h = ((a - a0) % (math.pi / 3)) - math.pi / 6; q = min(af / 2 / math.cos(h), R * lim, R * .985); o.append((q * math.cos(a), q * math.sin(a), z))
        rows.append(o)
    loft(k, rows, mat, smooth=False)
def loft(k, rings, mat, smooth=True, cap=True):
    n = len(rings[0]); vs = [p for r_ in rings for p in r_]
    k.add(vs, [(l * n + i, l * n + (i + 1) % n, (l + 1) * n + (i + 1) % n, (l + 1) * n + i) for l in range(len(rings) - 1) for i in range(n)], mat, smooth)
    if cap: k.add(rings[0], [tuple(range(n))], mat); k.add(rings[-1], [tuple(range(n))], mat)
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
    vs = [((x, a, z) if axis == 'y' else (a, x, z) if axis == 'x' else (x, z, a)) for ring, a in R for x, z in ring]; e = mat if edge is None else edge; m = [mat, e, mat, e, mat, e, mat, e]
    for l in range(8): k.add([vs[l * n + i] for i in range(n)] + [vs[(l + 1) % 8 * n + i] for i in range(n)], [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], m[l])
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

# ── the layout: heights of each layer with the stack open ────────────────────
LX, LY, IN = 240.0, 180.0, 16.0                                   # module footprint, and how far in the guide rods stand
Z1, T1 = 24.0, 5.0                                                # power board: underside, thickness
Z2, ST, T2 = 61.0, 4.5, 4.0                                       # processor board: underside of its stiffener, stiffener, board
Z3, T3 = 105.0, 3.5                                                # memory board
Z4, T4 = 152.5, 14.0                                              # top frame
RODS = [(IN, IN), (LX - IN, IN), (IN, LY - IN), (LX - IN, LY - IN)]
SCREWS = [(-25.0, 120.0), (LX + 25.0, 62.0)]                      # the lead screws stand outside the boards
FU, FD = 3.5, 2.0                                                 # bush flanges: height above and below each layer
def rect(x0, x1, y0, y1, r, n=14):
    o = []
    for cx, cy, a0 in ((x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180), (x1 - r, y0 + r, 270)): o += [(cx + r * math.cos(math.radians(a0 + 90 * i / n)), cy + r * math.sin(math.radians(a0 + 90 * i / n))) for i in range(n + 1)]
    return o
def cap(k, x, y, z, r=2.75, h=3.0, mat=None):
    """socket cap screw, head up, on a washer"""
    m = BLACKS if mat is None else mat; T = k.T.copy(); k.T = T @ Matrix.Translation((x, y, z)); k.lathe([(0, r * 1.45), (0.5, r * 1.45), (0.55, r * 1.2)], STEEL, seg=28); k.lathe([(0.5, r), (h + 0.1, r), (h + 0.5, r - 0.4), (h + 0.5, r * 0.60), (h - 1.2, r * 0.58)], m, seg=28, cap=False)
    k.lathe([(h - 1.1, r * 0.66), (h - 1.11, 0.05)], HOLE, seg=6, smooth=False); k.T = T
def hexbolt(k, x, y, z, af=8.0, h=4.0, a=0.2, mat=None):
    T = k.T.copy(); k.T = T @ Matrix.Translation((x, y, z)); k.lathe([(0, af * 0.82), (0.9, af * 0.82), (1.0, af * 0.74)], STEEL, seg=32); nut(k, 1.0, 1.0 + h, af, a, STEEL if mat is None else mat); k.T = T
def bushes(k, t):
    """flanged guide bushes, a pair to each corner; the board's top is z = t, its underside z = 0"""
    for i, (x, y) in enumerate(RODS):
        k.at(x, y, t); k.lathe([(-0.1, 12.6), (2.0, 12.6), (2.5, 12.1), (2.5, 9.3), (FU - 0.4, 9.3), (FU, 8.9), (FU, 5.3), (FU - 2, 5.25)], TURNED, seg=56, cap=False)
        for j in range(3): a = TAU * j / 3 + 0.5 + i; k.lathe([(0, 0.1)], STEEL) if False else cap(k, 10.7 * math.cos(a), 10.7 * math.sin(a), 2.3, r=1.35, h=1.0)
        k.at(x, y, -FD); k.lathe([(0.0, 5.3), (0.0, 11.6), (0.5, 12.2), (FD + 0.1, 12.2)], TURNED, seg=56, cap=False)
    k.at()
def tray(name, t, x0, x1, y0, y1, r, art, mask, edge):
    """a board with its corners rounded, the top wears the art; returned unparented"""
    k = Kit(); k.prism(rect(x0, x1, y0, y1, r), 0.0, t, 'z', mask, c=0.25, edge=edge, side=edge); return k.obj(name, art, (0, 1))
def group(k, kind, x, y, n, step, up, z, along='x', r=None):
    """a row of chip parts with pads"""
    S = {"0805": (2.0, 1.25, 1.2, MLCC), "1210": (3.2, 2.5, 2.2, MLCC), "0603": (1.6, 0.8, 0.8, MLCC), "r0805": (2.0, 1.25, 0.6, RESIST), "t": (3.5, 2.8, 1.9, TANT)}[kind]; r = r or R
    for i in range(n): k.at(x + (i * step if along == 'x' else 0), y + (i * step if along == 'y' else 0), z, (H90 if up else 0) + r.uniform(-0.03, 0.03)); chip2(k, *S, r=r)
    k.at()
LAYERS = []
def layer(i, z, *obs):
    for o in obs: LAYERS.append((o, i, z))

# ── 0: the cooling plate, bolted to the fixture's bed ────────────────────────
ZP, ZBED = -22.0, -32.0
k = Kit(); k.prism(rect(0, LX, 0, LY, 5), ZP, 0.0, 'z', ALU, c=0.8, edge=ALUEDGE)
for x0, x1, y0, y1 in ((36, 112, 30, 92), (128, 204, 30, 92), (36, 112, 100, 158), (128, 204, 100, 158)): k.prism(rect(x0, x1, y0, y1, 4), 0.0, 3.2, 'z', ALU, c=0.5, edge=ALUEDGE); k.prism(rect(x0 + 5, x1 - 5, y0 + 5, y1 - 5, 3), 3.2, 5.6, 'z', PADGREY, c=0.5)
for x, y in ((120, 9), (60, 9), (180, 9), (120, 171), (8, 90)): cap(k, x, y, 0.0, r=3.6, h=4.0)
for i, (x, y) in enumerate(RODS): k.at(x, y, 0.0); k.lathe([(0, 11.5), (1.2, 11.5), (1.4, 11.2)], STEEL, seg=40); nut(k, 1.3, 6.0, 16.0, 0.35 + i, STEEL); k.at()
# the long side: two sealed cross-drillings, a shallow milled step with its tool marks, small vent screw
for x in (40.0, 204.0):
    k.at(x, 0.0, -11.0); k.T = k.T @ Matrix.Rotation(H90, 4, 'X'); k.lathe([(-0.5, 8.6), (0.35, 8.6), (0.6, 8.2), (0.6, 6.6)], ALUEDGE, seg=48, cap=False); k.lathe([(0.4, 6.7), (1.6, 6.7), (2.1, 6.2), (2.1, 3.5), (-1.2, 3.4)], STEEL, seg=40, cap=False); k.lathe([(-0.6, 3.7), (-0.61, 0.05)], HOLE, seg=6, smooth=False)
k.at(0, 0, 0)
for x in (30.0, 120.0, 210.0):
    for y in (26.0, 154.0): k.box(x - 14, x + 14, y - 14, y + 14, ZBED, ZP + 0.2, IRON, c=0.8, edge=EDGE)
# copper tubes pressed into grooves, crossing under the power board; two come out on the left and end in fittings
for y in (58.0, 76.0, 104.0, 122.0):
    k.tube([(9.5, y, -6), (10.5, y, -1), (14, y, 2.6), (20, y, 4.0), (40, y, 4.0), (120, y, 4.0), (200, y, 4.0), (222, y, 2), (226, y, -6)], 5.2, COPPER, seg=28); k.at(10.2, y, 0.0); k.lathe([(0, 7.6), (0.9, 7.2), (1.8, 5.6)], TURNED, seg=32, cap=False); k.at()
def bend(x, sx, n=8, r=10.0, y=-11.5): return [(x + sx * r * (1 - math.cos(H90 * i / n)), y + r * (1 - math.sin(H90 * i / n)), -11) for i in range(n + 1)]
pipe = [(68, 4, -11), (68, 1, -11)] + bend(68, 1) + [(90 + 6 * i, -11.5, -11) for i in range(11)] + bend(172, -1)[::-1] + [(172, 1, -11), (172, 4, -11)]
k.tube(pipe, 5.0, COPPER, seg=36, cr=False)
for x in (68.0, 172.0): k.at(x, 0.0, -11.0); k.T = k.T @ Matrix.Rotation(H90, 4, 'X'); k.lathe([(-0.2, 9.0), (0.9, 9.0), (1.3, 8.6), (1.3, 7.2)], ALUEDGE, seg=44, cap=False); nut(k, 1.2, 5.0, 14.0, 0.2, STEEL); k.lathe([(4.9, 6.2), (6.0, 6.0), (6.4, 5.0)], TURNED, seg=36, cap=False); k.at()
for x in (103.0, 137.0): k.box(x - 4.5, x + 4.5, -17.6, 0.2, -17.2, -4.8, STEEL, c=1.4); k.at(x, -17.5, -11.0); k.T = k.T @ Matrix.Rotation(H90, 4, 'X'); k.lathe([(0, 2.8), (1.6, 2.8), (2.1, 2.3), (2.1, 1.5), (0.6, 1.4)], BLACKS, seg=24, cap=False); k.lathe([(0.7, 1.6), (0.69, 0.05)], HOLE, seg=6, smooth=False); k.at()
plate = k.obj("cooling_plate")
k = Kit()
HOSE = []
for y, zf in ((38.0, -10.5), (66.0, -10.5)):
    k.at(0, y, zf); k.T = k.T @ Matrix.Rotation(-H90, 4, 'Y'); k.lathe([(-0.2, 11.0), (1.0, 11.0), (1.4, 10.6), (1.4, 8.2)], STEEL, seg=44, cap=False); nut(k, 1.4, 9.0, 17.0, 0.25 + y, STEEL); k.lathe([(8.8, 7.0), (11.0, 7.0), (11.2, 6.2), (12.6, 6.2)], STEEL, seg=36); nut(k, 12.0, 19.5, 15.0, 0.6 + y, TURNED)
    k.lathe([(19.0, 6.0), (23.0, 6.0), (23.4, 5.5), (26, 5.5)], TURNED, seg=36); k.at()
    path = [(-22, y, zf), (-34, y, zf), (-50, y - 3, zf - 1), (-74, y - 16, zf - 7), (-104, y - 44, ZBED + 8.0), (-150, y - 100, ZBED + 7.6), (-210, y - 190, ZBED + 7.6)]
    k.tube(path, 7.4, RUBBER, seg=28)
    k.at(-29, y, zf); k.T = k.T @ Matrix.Rotation(-H90, 4, 'Y'); k.lathe([(0, 7.5), (0.1, 8.5), (5.9, 8.5), (6, 7.5)], STEEL, seg=40, cap=False); k.at(-32, y, zf + 9.4); k.box(-3.0, 3.0, -3.6, 3.6, -1.5, 3.0, STEEL, c=0.5); k.at()
k.obj("fittings")

# ── 1: the power board ───────────────────────────────────────────────────────
def traces(a, seed, n, keep, w=0.75):
    g = random.Random(seed)
    for _ in range(n):
        x, y = g.uniform(10, LX - 10), g.uniform(6, LY - 10); m = g.choice([3, 4, 6, 8]); h = g.choice([0, 90, 180, 270]); q = g.choice([-45, 45]); l = g.uniform(12, 50)
        a.bundle((x, y), [(h, l), (h + q, g.uniform(6, 26)), (h, g.uniform(10, 50))], m, w * 2.3, w)
    for _ in range(n * 6):
        x, y = g.uniform(6, LX - 6), g.uniform(4, LY - 6)
        for i in range(g.choice([1, 2, 3, 4])): a.via(x + 2.2 * i, y, 0.5)
g1 = random.Random(3); a1 = Art(0, LX, 0, LY, 9); traces(a1, 31, 26, None, 1.6)
k = Kit(); t = T1
def choke_(x, y, s, h, rz=0.0): k.at(x, y, t, rz + g1.uniform(-0.012, 0.012)); choke(k, s, h, r=g1); k.at()
def can_(x, y, d, h): k.at(x, y, t, g1.uniform(-3, 3)); can(k, d, h, r=g1); k.at()
# the socket for the blade contacts, at the front by the near corner
SX0, SX1, SY = 44.0, 116.0, 8.0                                   # the row of blades: from, to, and its plane
k.box(SX0 - 9, SX1 + 9, SY - 5.2, SY - 2.0, t, t + 10.0, PLAST, c=0.5); k.box(SX0 - 9, SX1 + 9, SY + 2.0, SY + 5.2, t, t + 10.0, PLAST, c=0.5); k.box(SX0 - 9, SX1 + 9, SY - 2.2, SY + 2.2, t, t + 1.2, HOLE, c=0.05)
for x in (SX0 - 7.2, SX1 + 7.2): k.box(x - 4.2, x + 4.2, SY - 5.6, SY + 5.6, t, t + 10.4, PLAST, c=0.6); k.at(x, SY, t + 10.4); k.lathe([(0.02, 3.3), (0.35, 3.2), (0.35, 2.4), (-0.2, 1.9)], STEEL, seg=28, cap=False); k.lathe([(0.1, 2.3), (0.09, 0.1)], HOLE, seg=24); k.at()
NB = 13; BP = (SX1 - SX0) / (NB - 1)
for i in range(NB): x = SX0 + BP * i; k.box(x - 2.0, x + 2.0, SY - 5.45, SY - 5.1, t + 1.6, t + 8.4, PLAST, c=0.12); k.box(x - 1.1, x + 1.1, SY - 7.4, SY - 5.0, t, t + 0.7, TIN, c=0.15)
# copper bars along the front and across the board, on feet, with lugs and bolts
def bar(x0, x1, y0, y1, z0, z1, bolts, feet):
    for x, y in feet: k.box(x - 4, x + 4, y - 4, y + 4, t, t + z0 + 0.05, PLAST, c=0.4)
    k.prism(rect(x0, x1, y0, y1, 1.6, 3), t + z0, t + z1, 'z', BAR, c=0.8, edge=BAREDGE)
    for x, y in bolts: hexbolt(k, x, y, t + z1, 8.0, 3.8, g1.uniform(0, 1))
bar(134, 226 - 18, 3.0, 15.0, 3.0, 7.5, [(141, 9), (171, 9), (201, 9)], [(150, 9), (190, 9)])
bar(30, 210, 56, 66, 3.0, 7.0, [(38, 61), (202, 61)], [(60, 61), (120, 61), (180, 61)])
for i in range(5): choke_(50 + 17.5 * i, 28.0, 13.0, 9.0)
for i in range(4): can_(146 + 15.5 * i, 29.0, 11.0, 13.5)
for i in range(7): choke_(44 + 20 * i, 44.0, 11.0, 7.0) if i % 2 == 0 else can_(44 + 20 * i, 44.0, 9.0, 12.5)
for i in range(6): can_(13.0 if i < 5 else 26, 40 + 14.5 * i, 11.0, 14.0)
for i in range(5): k.at(50 + 34 * i, 86, t); k.cbox(24, 18, 6.0, EPOXY, c=0.5); k.cbox(20, 14, 0.5, FIN, c=0.15, z=6.0); k.at()
for i in range(8): choke_(40 + 22 * i, 112.0, 14.0, 9.0)
for i in range(11): can_(36 + 17 * i, 134.0, 11.0, 13.5)
group(k, "1210", 128.0, 41.5, 5, 3.6, True, t); group(k, "1210", 46, 18.4, 18, 4.2, True, t); group(k, "0805", 128, 20.0, 14, 2.6, True, t); group(k, "t", 190, 42, 6, 4.6, True, t)
bushes(k, t)
p1 = k.obj("power_parts"); b1 = tray("power_board", T1, 0, LX, 0, LY, 6, a1, BOARDB, FR4D); layer(1, Z1, p1, b1)

# ── 2: the processor board ───────────────────────────────────────────────────
g2 = random.Random(8); a2 = Art(0, LX, 0, LY, 9); traces(a2, 52, 34, None, 0.8)
a2.bundle((120, 24), [(270, 6), (315, 9), (0, 40), (315, 5)], 7, 1.9, 0.8); a2.bundle((34, 30), [(270, 8), (315, 8), (0, 20)], 5, 1.9, 0.8)
k = Kit(); t = ST + T2
holed(k, rect(1.2, LX - 1.2, 1.2, LY - 1.2, 6), rect(16, LX - 16, 15, LY - 15, 6), (LX / 2, LY / 2), 0.0, ST + 0.05, 'z', ALU2, ch=0.5, edge=ALUEDGE, n=360)
k.box(114, 126, 14, LY - 14, 0.0, ST, ALU2, c=0.5, edge=ALUEDGE)
for x in (36.0, 126.0, 168.0, 206.0): k.at(x, 1.2, ST / 2); k.T = k.T @ Matrix.Rotation(H90, 4, 'X'); k.lathe([(-0.3, 1.9), (0.5, 1.9), (0.8, 1.6), (0.8, 1.0), (0.0, 0.9), (-0.2, 0.05)], BLACKS, seg=22)
k.at()
# the blade contacts: a black carrier under the stiffener, a tongue, one row of gold blades in front, tapered guide pins at its ends
ZB = -14.5
k.box(SX0 - 11, SX1 + 11, SY - 4.6, SY + 4.6, -4.6, 0.1, PLAST, c=0.5); k.box(SX0 - 3.4, SX1 + 3.4, SY - 0.9, SY + 1.1, ZB, -4.5, PLAST, c=0.3)
for i in range(NB): x = SX0 + BP * i; k.box(x - 1.9, x + 1.9, SY - 1.5, SY - 0.8, ZB + 0.9, -4.4, GOLD, c=0.28)
for x in (SX0 - 7.2, SX1 + 7.2): k.at(x, SY, 0); k.lathe([(-4.5, 2.9), (-5.4, 2.9), (-5.5, 1.75), (-14.0, 1.75), (-17.5, 0.75), (-17.8, 0.3)], STEEL, seg=24); k.at()
# four processors in steel retention frames; two wear a finned heat spreader
def processor(x, y, kind):
    k.at(x, y, t, g2.uniform(-0.003, 0.003)); k.box(-35, 35, -29, 29, 0, 4.6, PLAST, c=0.5); T = k.T.copy()
    holed(k, rect(-37, 37, -31, 31, 4), rect(-28.5, 28.5, -23, 23, 2.5), (0, 0), 4.2, 6.6, 'z', STEEL2, ch=0.35, edge=EDGE, n=200)
    for sx in (-1, 1):
        for sy in (-1, 1): cap(k, sx * 32.5, sy * 26.5, 6.6, r=2.4, h=2.2)
    k.box(-27.5, 27.5, -22, 22, 4.0, 7.4, SUBM, c=0.12, edge=SUBM)
    if kind == 0:
        k.prism(rect(-25.5, 25.5, -20, 20, 2.0), 7.4, 9.6, 'z', NICK, c=0.35); k.prism(rect(-21.5, 21.5, -17, 17, 2.4), 9.6, 13.0, 'z', NICK, c=0.6); marks(k, 30, 12, 13.03, [1.0, 0.65, 0.85], r=g2, mat=DARKMARK)
    else:
        k.prism(rect(-26.5, 26.5, -21.5, 21.5, 1.6), 7.4, 10.0, 'z', FIN, c=0.4)
        for i in range(11): u = -24.0 + 4.8 * i; k.box(u - 0.95, u + 0.95, -21, 21, 9.9, 17.2, FIN, c=0.35)
    k.T = T; k.at()
processor(75, 47, 0); processor(164, 47, 1); processor(75, 127, 1); processor(164, 127, 0)
def sparse(k, kind, x, y, ns, step, z, r, gap=3.0, along='x'):
    """groups of like parts with gaps between them, as a designer lays them out"""
    for n in ns: group(k, kind, x if along == 'x' else x, y, n, step, along == 'x', z, along, r=r); x, y = (x + n * step + gap, y) if along == 'x' else (x, y + n * step + gap)
sparse(k, "1210", 37, 9.5, (4, 3, 5), 4.3, t, g2, 5.0); sparse(k, "1210", 158, 9.5, (3, 4), 4.3, t, g2, 6.0); sparse(k, "1210", 117.5, 30, (4, 3, 4), 4.3, t, g2, 5.0, 'y'); sparse(k, "t", 32.0, 30, (3, 4), 5.0, t, g2, 6.0, 'y'); sparse(k, "t", 210, 26, (5, 5), 5.0, t, g2, 6.0, 'y')
for x, y, sx, sy in ((110, 9.0, 10, 7), (130, 9.0, 12, 8), (146, 9.0, 8, 7)): k.at(x, y, t, g2.uniform(-0.01, 0.01)); ic(k, sx, sy, 1.5, pitch=1.5); k.at()
# socket for the memory board, along the left side
k.box(4, 14, 44, 132, t, t + 12.0, PLAST, c=0.6); k.box(7.4, 10.6, 47, 129, t + 11.9, t + 12.05, HOLE, c=0.02)
for i in range(15): k.box(3.5, 4.1, 48.5 + 5.7 * i, 51.0 + 5.7 * i, t + 1.5, t + 10.6, PLAST, c=0.12)
bushes(k, t)
p2 = k.obj("processor_parts"); b2 = tray("processor_board", T2, 0, LX, 0, LY, 6, a2, BOARDG, FR4); layer(2, Z2, p2); layer(2, Z2 + ST, b2)

# ── 3: the memory board ──────────────────────────────────────────────────────
g3 = random.Random(21); a3 = Art(0, LX, 0, LY, 9); traces(a3, 77, 20, None, 0.8)
k = Kit(); t = T3; YM0, YM1 = 19.0, 163.0
k.box(5.5, 12.5, 46, 130, -10.0, 0.1, PLAST, c=0.5); k.box(7.9, 10.1, 48, 128, -15.0, -9.9, PLAST, c=0.3)
def module(x, lean, seat, spread):
    """one memory module in its socket, standing along y; seat: how far a latch stands open"""
    k.at(x, 0, t, 0, (0, lean)); k.box(-3.4, 3.4, YM0 + 3, YM1 - 3, 0, 3.0, PLAST, c=0.4); k.box(-3.3, -1.2, YM0 + 4, YM1 - 4, 2.9, 5.6, PLAST, c=0.3); k.box(1.2, 3.3, YM0 + 4, YM1 - 4, 2.9, 5.6, PLAST, c=0.3)
    k.box(-0.75, 0.75, YM0 + 3.4, YM1 - 3.4, 3.2, 27.6, MODG, c=0.18, edge=FR4)
    for s_ in (0, 1):                                            # the latch towers and their levers
        y, d = (YM0, 1) if s_ == 0 else (YM1, -1); q = sorted((y - 1.5 * d, y + 6.5 * d)); k.box(-3.7, -1.3, q[0], q[1], 0, 12.5, PLAST, c=0.5); k.box(1.3, 3.7, q[0], q[1], 0, 12.5, PLAST, c=0.5)
        a = seat * d; P_ = [(0, 2.0), (5.0, 2.0), (4.4, 11), (3.0, 15.5), (-2.6, 17.6), (-3.6, 15.6), (0.0, 13.0)]; k.prism([(y + d * (px - 1.6) - a * pz * 0.05, pz) for px, pz in P_], -1.15, 1.15, 'x', LATCH, c=0.25)
    if spread:
        for sg in (-1, 1):
            q = sorted((sg * 0.8, sg * 2.5)); k.box(q[0], q[1], YM0 + 8, YM1 - 8, 9.5, 28.4, SPREAD, c=0.35, edge=EDGE)
            for j in range(3): k.box(*sorted((sg * 2.4, sg * 2.9)), YM0 + 16 + 42 * j, YM0 + 40 + 42 * j, 13.5, 24, SPREAD, c=0.25, edge=EDGE)
        for y in (YM0 + 30, YM1 - 30): k.box(-3.1, 3.1, y - 4, y + 4, 28.0, 28.9, STEEL, c=0.3)
    else:
        for sg in (-1, 1):
            for j in range(8):
                y = YM0 + 15.5 + 14.6 * j + (4.5 if j > 3 else 0); k.box(*sorted((sg * 0.8, sg * 2.0)), y - 5.2, y + 5.2, 12.6, 25.0, EPOXY, c=0.15)
                for u in (-3.0, 0.0, 3.0): k.box(*sorted((sg * 0.7, sg * 1.45)), y + u - 0.6, y + u + 0.6, 9.6, 11.4, MLCC if j % 3 else TANT, c=0.1)
    k.at()
MX0, MP_, NM = 40.0, 17.0, 10
for i in range(NM): module(MX0 + MP_ * i, g3.uniform(-0.010, 0.010), 0.0, i in (4, 5, 8, 9))
for x0, nn in ((35, (3, 2, 4)), (118, (3, 3)), (172, (4, 2))): sparse(k, "1210", x0, 8.0, nn, 4.3, t, g3, 5.0)
for x in (91.0, 103.0, 160.0): k.at(x, 8.5, t, g3.uniform(-0.01, 0.01)); ic(k, 8, 7, 1.5, pitch=1.5); k.at()
sparse(k, "0805", 30, 30, (4, 5), 3.6, t, g3, 6.0, 'y')
# a shrouded header on the left edge: where the loom arrives
k.box(3.0, 13.5, 66, 104, t, t + 9.0, PLAST, c=0.5); k.box(-0.5, 6.0, 69, 101, t + 2.0, t + 8.0, LATCH, c=0.4)
bushes(k, t)
p3 = k.obj("memory_parts"); b3 = tray("memory_board", T3, 0, LX, 0, LY, 6, a3, BOARDS, FR4S); layer(3, Z3, p3, b3)

# ── 4: the top frame, with ears for the lead nuts ────────────────────────────
k = Kit(); cx, cy = LX / 2, LY / 2
holed(k, rect(-5, LX + 5, -5, LY + 5, 9), rect(33, LX - 33, 31, LY - 31, 8), (cx, cy), 0.0, T4, 'z', FRAME, ch=1.0, edge=EDGE, n=480)
k.box(cx - 9, cx + 9, 28, LY - 28, 1.5, T4 - 1.5, FRAME, c=0.9, edge=EDGE)
for sx, (x, y) in zip((-1, 1), SCREWS):
    k.prism(rect(*sorted((sx * 19.0 + x, x - sx * 32.0)), y - 21, y + 21, 7), 0.6, T4 - 0.6, 'z', FRAME, c=0.9, edge=EDGE)
    k.at(x, y, 0); k.lathe([(0.7, 17.5), (-6.5, 17.5), (-7.0, 17.0), (-7.0, 11.4), (-20.0, 11.4), (-20.6, 10.8), (-20.6, 7.2), (-18, 7.1)], IRON, seg=56, cap=False)
    k.lathe([(T4 - 0.7, 12.0), (T4 + 1.6, 12.0), (T4 + 2.0, 11.6), (T4 + 2.0, 7.3), (T4 - 2, 7.2)], TURNED, seg=48, cap=False)
    for j in range(4): a = H90 * j + 0.78; k.at(x + 14.4 * math.cos(a), y + 14.4 * math.sin(a), -7.0); k.T = k.T @ Matrix.Rotation(math.pi, 4, 'X'); cap(k, 0, 0, 0, r=2.1, h=2.4)
    k.at()
for x, y in ((62, -5), (120, -5), (178, -5)):                      # tapped holes and a pair of screws in the long side
    k.at(x, y, T4 / 2); k.T = k.T @ Matrix.Rotation(H90, 4, 'X'); k.lathe([(0.02, 4.3), (0.25, 4.1), (0.25, 3.3), (-0.3, 3.0)], EDGE, seg=36, cap=False); k.lathe([(0.1, 3.3), (0.09, 0.05)], HOLE, seg=30)
for x in (50, 91, 149, 190): cap(k.at(), x, 10.5, T4, r=3.6, h=4.2)
for x in (50, 91, 149, 190): cap(k, x, LY - 10.5, T4, r=3.6, h=4.2)
for x, y in RODS: k.at(x, y, T4); k.lathe([(-0.1, 12.0), (1.4, 12.0), (1.9, 11.5), (1.9, 5.3)], TURNED, seg=56, cap=False); k.at(x, y, -FD); k.lathe([(0.0, 5.3), (0.0, 11.6), (0.5, 12.2), (FD + 0.1, 12.2)], TURNED, seg=56, cap=False)
k.at(); layer(4, Z4, k.obj("top_frame"))

# ── the guide rods, with split stop collars that the open frame rests against ─
k = Kit()
for i, (x, y) in enumerate(RODS):
    k.at(x, y, 0); k.lathe([(-4, 5.0), (150, 5.0), (199, 5.0), (199.6, 4.5), (200.4, 4.5), (201, 5.0), (300, 5.0)], ROD, seg=48)
    zc = Z4 + T4 + 2.0; k.at(x, y, zc, 2.6 + i); k.lathe([(0.0, 5.2), (0.0, 11.0), (0.6, 11.6), (10.4, 11.6), (11, 11.0), (11, 5.1)], TURNED, seg=56, cap=False); k.box(4.9, 12.0, -0.8, 0.8, 0.02, 10.98, HOLE, c=0.02)
    k.at(x, y, zc, 2.6 + i); k.T = k.T @ Matrix.Translation((9.0, 7.6, 5.5)) @ Matrix.Rotation(-H90, 4, 'X'); k.lathe([(-1.0, 2.7), (1.2, 2.7), (1.6, 2.3), (1.6, 1.4), (0.3, 1.3)], BLACKS, seg=24)
k.at(); k.obj("rods")

# ── springs: same wire, as many turns as each gap needs; a shape key closes them ─────────────────────────────────────────
SPR = []
def helix(n, L, r=8.1, w=0.95, per=22, seg=10):
    """closed, ground ends; the pitch in between takes up the length"""
    N_ = int(n * per); d = 2 * w; free_ = (L - 2 * w - 2 * 0.9 * d) / (n - 1.8); P, z = [], 0.0; vs = []
    for i in range(N_ + 1):
        q = i / per; P.append((r * math.cos(TAU * q), r * math.sin(TAU * q), w + z)); e = min(q, n - q); z += (d + (free_ - d) * ss01((e - 0.75) / 0.35)) / per
    k_ = (L - 2 * w) / (P[-1][2] - w); P = [Vector((x, y, w + (zz - w) * k_)) for x, y, zz in P]; return P
def ss01(t): t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)
SEATS = [(0, 6.2, Z1 - FD, 3.0), (1, Z1 + T1 + FU, Z2 - FD, 5.6), (2, Z2 + ST + T2 + FU, Z3 - FD, 5.2), (3, Z3 + T3 + FU, Z4 - FD, 7.6)]
for i, z0, z1, n in SEATS:
    L0 = z1 - z0; L1 = L0 - (DROP[i + 1] - DROP[i]); k = Kit(); q = Kit(); k.tube(helix(n, L0), 0.95, SPRING, seg=10, cr=False); q.tube(helix(n, L1), 0.95, SPRING, seg=10, cr=False)
    SPR.append((i, L0, L1, n)); first = None
    for j, (x, y) in enumerate(RODS):
        if first is None:
            o = k.obj("spring_%d" % i); first = o; o.shape_key_add(name="open"); sk = o.shape_key_add(name="closed"); co_ = np.asarray(q.v, np.float64) * MM; sk.data.foreach_set("co", co_.ravel()); KEYS = globals().setdefault("KEYS", []); KEYS.append(sk)
        else: o = bpy.data.objects.new("spring_%d_%d" % (i, j), first.data); sc.collection.objects.link(o)
        o.location = (x * MM, y * MM, 0); o.rotation_euler = (0, 0, 0.9 + 1.7 * j + 2.1 * i); layer(i, z0, o)

# ── the loom: four wires from the power board up to the memory board; they bulge as the ends come together ────────────────
def wire(j, s_):
    y = 73 + 4.3 * j; za, zb = Z1 + T1 + 4.5 - DROP[1] * s_, Z3 + T3 + 5.0 - DROP[3] * s_; b = 13.5 + 2.2 * math.sin(j * 2.2) + 5.5 * s_; P = [(0.0, y, za), (-3.5, y, za), (-b * 0.80, y + 0.8 + 1.5 * math.sin(1.7 * j), za + 9), (-b, y + 3.4 * math.sin(j * 1.9 + 1), (za + zb) / 2 - 2), (-b * 0.80, y - 0.5 + 2.0 * math.sin(2.6 * j), zb - 9), (-3.5, y, zb), (0.5, y, zb)]
    P = [Vector(p) for p in P]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
    for i in range(1, len(P) - 2):
        a, b_, c, d = P[i - 1:i + 3]
        for m in range(12): u = m / 12; C.append(0.5 * ((2 * b_) + (c - a) * u + (2 * a - 5 * b_ + 4 * c - d) * u * u + (3 * b_ - 3 * c + d - a) * u ** 3))
    return C + [P[-2]]
k, q = Kit(), Kit()
for j in range(6): m = (WIREB, WIREB, WIREG, WIREB, WIREG, WIREB)[j]; k.tube(wire(j, 0), 1.35, m, seg=14, cr=False); q.tube(wire(j, 1), 1.35, m, seg=14, cr=False)
o = k.obj("loom"); o.shape_key_add(name="open"); sk = o.shape_key_add(name="closed"); sk.data.foreach_set("co", (np.asarray(q.v, np.float64) * MM).ravel()); KEYS.append(sk)
k = Kit(); k.box(2.0, 12.5, 70, 98, T1, T1 + 8.5, PLAST, c=0.5); k.box(-1.5, 5.0, 72, 96, T1 + 1.8, T1 + 7.4, LATCH, c=0.4); layer(1, Z1, k.obj("loom_plug"))

# ── the lead screws: three-start thread, a clamp coupling and a bearing block; the motor sits under the bed, unseen ──────────────
def thread(k, z0, z1, r=7.0, dp=1.5, seg=60):
    st = int(round(LEAD / PITCH)); pr = [(0.0, r - dp), (0.17, r - dp), (0.36, r - 0.1), (0.42, r), (0.68, r), (0.74, r - 0.1), (0.93, r - dp)]; m = len(pr); n = int((z1 - z0) / PITCH) + 2 * st; vs = []
    for a in range(seg):
        for j in range(-st, n):
            for u, rr in pr: z = z0 + (j + u) * PITCH + LEAD * a / seg; vs.append((rr * math.cos(TAU * a / seg), rr * math.sin(TAU * a / seg), min(z1, max(z0, z))))
    row_ = (n + st) * m; fs = []
    for a in range(seg):
        for j in range(row_ - 1):
            if a < seg - 1: q_ = (a * row_ + j, (a + 1) * row_ + j, (a + 1) * row_ + j + 1, a * row_ + j + 1)
            else:
                j2 = j + st * m
                if j2 + 1 >= row_: continue
                q_ = (a * row_ + j, j2, j2 + 1, a * row_ + j + 1)
            z = [vs[i][2] for i in q_]
            if max(z) - min(z) > 1e-6: fs.append(q_)
    k.add(vs, fs, THREAD, smooth=True)
TURN = []
for i, (x, y) in enumerate(SCREWS):
    k = Kit(); thread(k, 2.0, 300.0); k.lathe([(-34, 5.2), (-20, 5.2), (-20, 5.2), (2.5, 5.2), (2.5, 5.5)], ROD, seg=40, cap=False)
    k.lathe([(-14.5, 5.3), (-14.5, 12.5), (-13.8, 13.2), (1.8, 13.2), (2.5, 12.5), (2.5, 5.3)], TURNED, seg=60, cap=False); k.box(5.0, 13.6, -0.9, 0.9, -14.4, 2.4, HOLE, c=0.02); k.box(-13.6, -5.0, -0.9, 0.9, -14.4, 2.4, HOLE, c=0.02)
    for z in (-10.2, -1.9): k.at(9.6, 9.0, z); k.T = k.T @ Matrix.Rotation(-H90, 4, 'X'); k.lathe([(-2.6, 2.6), (-0.4, 2.6), (0.0, 2.2), (0.0, 1.3), (-1.4, 1.2)], BLACKS, seg=22); k.at()
    o = k.obj("lead_screw_%d" % i); o.location = (x * MM, y * MM, 0); o.rotation_euler = (0, 0, 0); TURN.append((o, 0.7 + 1.9 * i))
    k = Kit(); k.at(x, y, 0); k.prism(rect(-23, 23, -23, 23, 4), ZBED, ZBED + 13.5, 'z', IRON, c=0.9, edge=EDGE); k.lathe([(ZBED + 13.4, 14.5), (ZBED + 15.4, 14.5), (ZBED + 15.9, 14.0), (ZBED + 15.9, 5.4)], TURNED, seg=48, cap=False)
    for sx in (-1, 1):
        for sy in (-1, 1): cap(k, sx * 17, sy * 17, ZBED + 13.5, r=3.4, h=4.0)
    k.at(); k.obj("bearing_block_%d" % i)

# ── the fixture's bed and the workshop behind it: placed in the lens's own frame (right, beyond the near corner, height) ──
PSI, EL, DIST = math.radians(37.0), math.radians(12.0), 810.0
VD, VR = Vector((math.sin(PSI), math.cos(PSI), 0)), Vector((math.cos(PSI), -math.sin(PSI), 0))
def frame(r_, d_, z_=0.0, turn=0.0): M_ = Matrix((VR, VD, Vector((0, 0, 1)))).transposed().to_4x4(); return Matrix.Translation(VR * r_ + VD * d_ + Vector((0, 0, z_))) @ M_ @ Matrix.Rotation(turn, 4, 'Z')
k = Kit(); k.box(-330, 470, -210, 330, ZBED - 30, ZBED - 9, IRON, c=2.0, edge=EDGE); ys = [-210, -148, -136, -62, -50, 24, 36, 110, 122, 196, 208, 282, 294, 330]
for y0, y1 in zip(ys[::2], ys[1::2]): k.box(-330, 470, y0, y1, ZBED - 9.5, ZBED, BED, c=0.9, edge=BED)           # T-slots
k.obj("bed")
k = Kit(); k.T = frame(0, 0); k.box(-1500, 1500, -500, 1200, ZBED - 80, ZBED - 62, BENCH, c=3); BK = k
k.T = frame(-235, 620, ZBED - 62, 0.35)                           # a steel cabinet of small drawers
k.box(-95, 95, -60, 60, 0, 250, CASE, c=3)
for i in range(5):
    for j in range(2): x0, z0 = -90 + 91 * j, 8 + 47 * i; k.box(x0, x0 + 87, -64, -58, z0, z0 + 42, CASE2, c=1.5); k.box(x0 + 30, x0 + 57, -66, -63, z0 + 12, z0 + 30, CASE, c=0.8); k.box(x0 + 36, x0 + 51, -70, -65, z0 + 31, z0 + 34, IRON, c=1.0)
k.T = frame(-60, 560, ZBED - 62, -0.3); k.box(-45, 45, -50, 60, 0, 26, CASE, c=4); k.box(-60, 60, -58, -34, 22, 110, CASE, c=6); k.box(-60, 60, -12, 14, 22, 110, CASE, c=6); k.box(-56, 56, -34, -30, 76, 110, STEEL, c=1); k.box(-18, 18, 14, 100, 40, 80, CASE, c=6)    # a vice
k.T = k.T @ Matrix.Translation((0, -58, 62)) @ Matrix.Rotation(H90, 4, 'X'); k.lathe([(0, 11), (56, 11), (58, 9)], STEEL, seg=24); k.T = k.T @ Matrix.Translation((0, 0, 46)) @ Matrix.Rotation(1.1, 4, 'Z') @ Matrix.Rotation(H90, 4, 'Y'); k.lathe([(-80, 5.5), (80, 5.5)], STEEL, seg=16)
k.T = frame(190, 640, ZBED - 62, 0.2); k.box(-80, 80, -80, 80, 0, 24, CASE, c=5); k.lathe([(20, 22), (420, 22)], STEEL, seg=32); k.box(-45, 45, -150, 40, 230, 330, CASE2, c=14); k.T = k.T @ Matrix.Translation((0, -105, 0)); k.lathe([(232, 17), (190, 17), (180, 12), (150, 12), (140, 7), (95, 5)], STEEL, seg=28)       # a drill press
k.T = frame(0, 0); YW = 1150; k.box(-1500, 1500, YW, YW + 20, -400, 1200, WALL, c=0.1)
for i in range(4):
    for j in range(3): k.box(-640 + 150 * i, -506 + 150 * i, YW - 5, YW - 1, -40 + 160 * j, 104 + 160 * j, PANE, c=0.2)
BK.obj("workshop")

# ── materials of this scene ──────────────────────────────────────────────────
def board_mat(name, art, base, over, rough, spec=0.3):
    m = pcb_mat(name, art, base, over, "#77766f", rough); m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = spec; return m
def edge_core(name, a_, b_, c_, period=1.5):
    """the routed side of a thick board: a few plies of glass and resin, rubbed"""
    m, N, L, b = new_mat(name); P = N.new("ShaderNodeTexCoord").outputs["Object"]; s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); g = noise(N, L, P, 420.0, 3.0, 0.65)
    w = mth(N, L, 'SINE', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s.outputs[2], TAU / (period * MM)), mth(N, L, 'MULTIPLY', g, 0.5)))
    c = mix(N, L, rng(N, L, w, 0.1, 0.9, 0.0, 0.7), lin(a_), lin(b_)); L.new(mix(N, L, rng(N, L, g, 0.50, 0.75, 0.0, 0.35), c, lin(c_)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6; bump(N, L, b, g, 0.00006, 0.5); return m
def steelish(name, col, other, rough, ok=0.7, oscale=60.0, grain=(1, 1, 1), gs=1100.0, met=1.0, bmp=0.000006, scr=0.5, dust=0.25, lift="#a5a29b", var=0.05):
    """worked metal near the lens: two tones in patches, a grain, fine crossing scratches, grime"""
    m, N, L, b = new_mat(name); P = N.new("ShaderNodeTexCoord").outputs["Object"]; G = geo(N); b.inputs["Metallic"].default_value = met
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = grain; L.new(P, mp.inputs[0]); g = noise(N, L, mp.outputs[0], gs, 2.0, 0.6); big = noise(N, L, P, oscale, 4.0, 0.66); s_ = None
    for an, k_ in ((0.3, 1.0), (-0.8, 1.3), (1.25, 0.8)):
        q = N.new("ShaderNodeMapping"); q.inputs["Rotation"].default_value = (an * 0.9, an * 0.7, an); q.inputs["Scale"].default_value = (22 * k_, 900 * k_, 900 * k_); L.new(P, q.inputs[0]); v = rng(N, L, noise(N, L, q.outputs[0], 1.0, 1.0), 0.70, 0.78, 0.0, 1.0); s_ = v if s_ is None else mth(N, L, 'MAXIMUM', s_, v)
    s_ = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', s_, rng(N, L, big, 0.38, 0.62, 0.1, 1.0)), scr)
    c = mix(N, L, rng(N, L, big, 0.40, 0.66, 0.0, ok), lin(col), lin(other)); c = mix(N, L, rng(N, L, g, 0.3, 0.7, 0.0, 0.25), c, [v * 0.6 for v in lin(col)[:3]] + [1]); c = mix(N, L, s_, c, lin(lift))
    L.new(mix(N, L, dust_on(N, L, P, G, dust), c, lin("#8a857c")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - var, rough + var), rng(N, L, big, 0.42, 0.66, 0.0, 0.14)), b.inputs["Roughness"]); bump(N, L, b, g, bmp, 0.6); return m
def milled(name, col, other, rough, tool=0.0019, ax=0):
    """a milled aluminium face: the cutter's arcs as a faint even ripple, stains, scratches"""
    m = steelish(name, col, other, rough, ok=0.55, oscale=42.0, gs=900.0, scr=0.6); N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]; P = N.new("ShaderNodeTexCoord").outputs["Object"]; s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0])
    u = s.outputs[ax]; v = mth(N, L, 'ADD', s.outputs[1 - ax], s.outputs[2]); arc = mth(N, L, 'ADD', u, mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', v, v), 22.0)); w = mth(N, L, 'SINE', mth(N, L, 'MULTIPLY', arc, TAU / tool))
    old = b.inputs["Roughness"].links[0].from_socket; L.new(mth(N, L, 'ADD', old, mth(N, L, 'MULTIPLY', w, 0.035)), b.inputs["Roughness"]); nb = b.inputs["Normal"].links[0].from_socket; bump(N, L, b, w, 0.000006, 0.5, prev=nb); return m
def worn_edge(name, dark, bright):
    m, N, L, b = new_mat(name); P = N.new("ShaderNodeTexCoord").outputs["Object"]; f = rng(N, L, noise(N, L, P, 95.0, 4.0, 0.66), 0.40, 0.62, 0.0, 1.0); L.new(mix(N, L, f, lin(dark), lin(bright)), b.inputs["Base Color"]); b.inputs["Metallic"].default_value = 1.0; L.new(rng(N, L, f, 0, 1, 0.50, 0.42), b.inputs["Roughness"]); return m
def even_gold():
    m, N, L, b = new_mat("blade_gold"); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Metallic"].default_value = 1.0; b.inputs["Base Color"].default_value = lin("#d9a93f"); L.new(rng(N, L, noise(N, L, P, 500.0, 2.0), 0.3, 0.7, 0.40, 0.46), b.inputs["Roughness"]); return m
def pane():
    """last daylight behind old glass"""
    m, N, L, b = new_mat("pane"); P = N.new("ShaderNodeTexCoord").outputs["Object"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = (0.30, 0.50, 0.76, 1); L.new(rng(N, L, noise(N, L, P, 5.0, 2.0), 0.3, 0.7, 0.06, 0.16), b.inputs["Emission Strength"]); m.cycles.emission_sampling = 'NONE'; return m
MAKE = dict(BOARDB=lambda: board_mat("mask_black", a1.save("power.png"), "#0b0c0e", "#17191b", 0.44), BOARDG=lambda: board_mat("mask_green", a2.save("proc.png"), "#0b241b", "#183f2f", 0.42), BOARDS=lambda: board_mat("mask_slate", a3.save("mem.png"), "#15212b", "#25394a", 0.44),
    FR4=lambda: edge_core("fr4", "#3f3d2a", "#282517", "#5f5b44", 1.3), FR4D=lambda: edge_core("fr4_dark", "#25221b", "#15130f", "#37332a", 1.6), FR4S=lambda: edge_core("fr4_slate", "#3b3d3c", "#232321", "#5c5b54", 1.2), MODG=lambda: coat("module_green", "#0a1e18", 0.48, dust=0.12), GOLD=even_gold,
    ALU=lambda: milled("milled_aluminium", "#8d8f91", "#6a6864", 0.42), ALU2=lambda: milled("milled_aluminium_2", "#7d8082", "#5d5c59", 0.44), ALUEDGE=lambda: worn_edge("aluminium_edge", "#7f807f", "#b9b7b2"), EDGE=lambda: worn_edge("worn_edge", "#3c3a37", "#9b9790"),
    COPPER=lambda: steelish("aged_copper", "#6b4430", "#36241b", 0.40, ok=0.35, oscale=28.0, lift="#8f5a40", scr=0.3), COPEDGE=lambda: worn_edge("copper_edge", "#4a3022", "#875a43"), STEEL=lambda: steelish("plated_steel", "#77777a", "#4e4b45", 0.42, oscale=140.0), STEEL2=lambda: steelish("pressed_steel", "#6b6d70", "#4b4a47", 0.42, oscale=90.0),
    TURNED=lambda: steelish("turned_steel", "#6d6e70", "#45423d", 0.42, oscale=120.0, grain=(0.1, 0.1, 1), gs=1500.0), IRON=lambda: coat("cast_iron_paint", "#1d2422", 0.50, grain=0.00003, gscale=800.0), FRAME=lambda: steelish("mill_scale_steel", "#4a4a4c", "#2b2725", 0.46, ok=0.9, oscale=34.0, gs=700.0, scr=0.9, bmp=0.00001, lift="#9a968e"),
    BED=lambda: steelish("ground_bed", "#3e4042", "#2a2725", 0.50, ok=0.8, oscale=16.0, grain=(0.05, 1, 1), gs=500.0), ROD=lambda: steelish("ground_rod", "#85868a", "#605d58", 0.40, oscale=90.0, grain=(0.15, 0.15, 1), scr=0.15, var=0.03), THREAD=lambda: steelish("rolled_thread", "#6c6b68", "#3a342c", 0.44, ok=0.8, oscale=70.0, scr=0.0),
    SPRING=lambda: steelish("spring_wire", "#63656a", "#3a3835", 0.42, oscale=160.0, scr=0.0), BLACKS=lambda: coat("black_screw", "#15161a", 0.42, metal=0.5, dust=0.2), NICK=lambda: steelish("nickel_lid", "#a4a7aa", "#7b7c7d", 0.42, ok=0.5, oscale=50.0, grain=(1, 0.06, 1), gs=1300.0, scr=0.5, met=0.8), DARKMARK=lambda: plain("lid_mark", "#34342f", 0.6),
    PADGREY=lambda: coat("thermal_pad", "#4d5358", 0.72, grain=0.00003, gscale=900.0), RUBBER=lambda: coat("rubber", "#0b0c0e", 0.50, grain=0.00001, gscale=700.0, dust=0.15, spec=0.3), WIREG=lambda: coat("wire_grey", "#171c20", 0.62, dust=0.1, grain=0, spec=0.22), WIREB=lambda: coat("wire_black", "#08090a", 0.60, dust=0.1, grain=0, spec=0.22),
    BAR=lambda: steelish("copper_bar", "#a57c66", "#6b5142", 0.38, ok=0.6, oscale=45.0, grain=(0.05, 1, 1), gs=900.0, lift="#c08a6c", scr=0.5), BAREDGE=lambda: worn_edge("bar_edge", "#8a5a44", "#c08c70"), LATCH=lambda: coat("latch", "#2b2d2e", 0.48, dust=0.2), SPREAD=lambda: steelish("spreader", "#4b5057", "#363a3f", 0.44, oscale=50.0),
    PLAST=lambda: coat("connector_plastic", "#111316", 0.50, spec=0.35), TIN=lambda: metal("solder", "#8d8d8a", 0.46, scale=900.0, bmp=0.00001, var=0.05), MLCC=lambda: coat("ceramic", "#5a493b", 0.48, dust=0.2), TANT=lambda: coat("tantalum", "#3d3a35", 0.48, dust=0.2), RESIST=lambda: coat("resistor", "#121314", 0.40, dust=0.2), EPOXY=lambda: coat("epoxy", "#17181a", 0.48),
    ALUCAN=lambda: metal("can_aluminium", "#7c7d7e", 0.44, stretch=(1, 1, 0.1)), FERRITE=lambda: coat("iron_powder", "#35373b", 0.52, grain=0.00002, gscale=1600.0, metal=0.3), FIN=lambda: metal("fin", "#5f656b", 0.46, stretch=(1, 0.08, 1), scale=1500.0), MARK=lambda: plain("laser_mark", "#62635f", 0.6), CANMARK=lambda: plain("can_print", "#1c2a33", 0.5),
    HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1), SUBM=lambda: coat("package_mask", "#14302a", 0.42), BENCH=lambda: coat("bench", "#1b1612", 0.55, grain=0), CASE=lambda: coat("machine_paint", "#0b1011", 0.5, grain=0), CASE2=lambda: coat("drawer_paint", "#1a252b", 0.5, grain=0), BOXA=lambda: coat("box_a", "#3a2f22", 0.7, grain=0), BOXB=lambda: coat("box_b", "#26302f", 0.6, grain=0), WALL=lambda: coat("wall", "#20282c", 0.7, grain=0), PANE=pane)
MATS = {i: MAKE[n]() for i, n in enumerate(NAMES) if any(i in set(x) for _, x in LATE)}
for me, idx in LATE:
    used = sorted(set(idx)); re = {v: i for i, v in enumerate(used)}
    for v in used: me.materials.append(MATS[v])
    me.polygons.foreach_set("material_index", [re[i] for i in idx]); me.update()

# ── camera ───────────────────────────────────────────────────────────────────
AIM, FOCUS = Vector((0, 0, 87.0)) + VR * 8.0, Vector((44.0, 7.0, 60.0))
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = 90; cam.dof.aperture_fstop = 7.6
def cam_at(f):
    ph = TAU * ((f - 1) % NF) / NF; ps = PSI + math.radians(1.8) * math.sin(ph + 0.6); el = EL + math.radians(0.6) * math.cos(ph); di = DIST - 24.0 * (0.5 - 0.5 * math.cos(ph)); aim = AIM + Vector((0, 0, -27.0 * (0.5 - 0.5 * math.cos(ph))))
    loc = aim + di * Vector((-math.sin(ps) * math.cos(el), -math.cos(ps) * math.cos(el), math.sin(el))); rot = (aim - loc).to_track_quat('-Z', 'Y')
    foc = FOCUS - Vector((0, 0, DROP[2] * stroke(f))); return loc * MM, rot.to_euler(), (foc - loc).dot(rot @ Vector((0, 0, -1))) * MM

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM; o.visible_camera = False
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
CZ = Vector((0, 0, 1))
area("key", (1.0, 0.84, 0.66), 4.3, 130, VR * -390 - VD * 560 + CZ * 250, Vector((60, 20, 75)), sy=90, spread=48)      # a work lamp at the left, out of shot, raking in between the layers
area("window", (0.55, 0.76, 1.0), 9.0, 420, VR * 420 + VD * 560 + CZ * 420, Vector((120, 90, 80)), sy=300)             # cool, from behind at the right
area("front", (0.74, 0.86, 1.0), 1.15, 420, VR * 360 - VD * 620 + CZ * 120, Vector((120, 0, 70)), sy=260)               # lifts the long side a little
area("room", (0.60, 0.77, 1.0), 4.5, 500, frame(-200, 500, 700).translation, frame(-150, 800, 0).translation, sy=300)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.007, 0.009, 0.0115, 1.0)

def set_keys(f):
    s_ = stroke(f)
    for o, i, z in LAYERS: o.location.z = (z - DROP[i] * s_) * MM; o.keyframe_insert("location", index=2, frame=f)
    for q_ in KEYS: q_.value = s_; q_.keyframe_insert("value", frame=f)
    for o, a0 in TURN: o.rotation_euler = (0, 0, a0 + spin(f)); o.keyframe_insert("rotation_euler", index=2, frame=f)
if A.loop_only:
    print("stroke 301-1", stroke(301) - stroke(1), "spin", spin(301) - spin(1), "camera", (cam_at(301)[0] - cam_at(1)[0]).length)
    print("largest step of the frame %.3f mm, of the screw %.1f deg, thread crest %.3f of its pitch" % (max(abs(stroke(f + 1) - stroke(f)) for f in range(1, 301)) * DROP[4], math.degrees(max(abs(spin(f + 1) - spin(f)) for f in range(1, 301))), max(abs(stroke(f + 1) - stroke(f)) for f in range(1, 301)) * DROP[4] / PITCH))
    for i, L0, L1, n in SPR: print("spring", i, "open %.1f closed %.1f solid %.1f" % (L0, L1, n * 1.9))
    dg = bpy.context.evaluated_depsgraph_get(); tops = {}
    def zr(o, z): v = [q.co.z / MM + z for q in o.data.vertices]; return min(v), max(v)
    for o, i, z in LAYERS: a, b = zr(o, z); print("%-18s layer %d  open %.1f..%.1f  closed %.1f..%.1f" % (o.name, i, a, b, a - DROP[i], b - DROP[i])) if "spring" not in o.name else None
    print("faces", sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH')); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; cam.dof.keyframe_insert("focus_distance", frame=f); co.keyframe_insert("rotation_euler", frame=f); co.keyframe_insert("location", frame=f)
    set_keys(f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.085; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 0; cy.transparent_max_bounces = 2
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
