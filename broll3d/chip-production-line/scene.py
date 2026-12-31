"""chip-production-line, Blender Cycles: finished chips ride past the lens in a row of machined carriers; a suction head lifts each one for a check.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything is a pure function of the frame number:
  row(f)   the carriers stand nose to tail and are pushed on by exactly one pitch, three times a loop (three pitches in 300 frames);
  head(f)  in every stop the head comes down, its suction cup touches the lid (cup and spring give a little), lifts the chip in front of
           the side camera, sets it back in the same pocket, lets go and rises. A second head further down does the same 7 frames later.
All carriers and chips are the same mesh with the same wear, so the picture after three pitches is the picture at the start.
Gold appears once: the contact pads along the front edge of the chips.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check the motion (301 = 1, clearances, order of events) and stop.

Authored in millimetres, built in metres. The track runs along y, toward the lens (-y); z = 0 is the floor of a pocket. tex/ is drawn on
every run. There are no logos, digits or letters.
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
P, CYC, REST, LIFT, CUP, SPR = 90.0, 100, 20.0, 18.0, 0.7, 0.9     # pitch; frames per step; the raised head's gap; lift; give of the cup and of the spring
LAG = 7                                                            # the second head works this many frames later
def ss(f, a, b): t = min(1.0, max(0.0, (f - a) / (b - a))); return t * t * t * (t * (6 * t - 15) + 10)
def row(f):
    """How far the row has been pushed (mm). Not wrapped: frame 301 is three whole pitches further than frame 1."""
    n, u = divmod(f - 1, CYC); return P * (n + ss(u, 3, 45))
def head(f):
    """Heights over 'cup just touching the lid' (mm): body, rod, chip; how far the cup is squeezed; the number of the step."""
    n, u = divmod(f - 1, CYC); d = REST + CUP + SPR; low = -CUP - SPR
    if u < 14: b = low + d * ss(u + CYC, 95, 113)
    else: b = REST - d * ss(u, 37, 57) + (LIFT + SPR) * ss(u, 58, 75) - (LIFT + SPR) * ss(u, 78, 94) + d * ss(u, 95, 113)
    held = 57 <= u <= 95; rod = max(b, -CUP)
    return b, rod, (rod + CUP if held else 0.0), (CUP if held else min(CUP, max(0.0, -rod))), int(n)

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
        vs = [((p.x, a, p.y) if axis == 'y' else (a, p.x, p.y) if axis == 'x' else (p.x, p.y, a)) for ring, a in L_ for p in ring]; fs, ms = [], []; e = mat if edge is None else edge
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
    def loft(s, sx, sy, r, prof, mat, top=None, seg=8, x=0.0, y=0.0):
        """Rounded rectangle pushed up through rings [(inset, z)], bottom first; the last ring is capped flat with its own material."""
        o = []
        for ox, oy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
            for k in range(seg + 1): a = math.radians(a0 + 90 * k / seg); o.append((x + ox * (sx / 2 - r) + r * math.cos(a), y + oy * (sy / 2 - r) + r * math.sin(a), math.cos(a), math.sin(a)))
        n = len(o); vs = [(px - nx * i, py - ny * i, z) for i, z in prof for px, py, nx, ny in o]
        s.add(vs, [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(prof) - 1) for i in range(n)], mat, True)
        s.add(vs[-n:], [tuple(range(n))], mat if top is None else top); s.add(vs[:n], [tuple(range(n))[::-1]], mat)
    def solid(s, x0, x1, y0, y1, z0, z1): s.add([(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], ANOD)
    def drum(s, r, z0, z1, n=28): s.add([(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for z in (z0, z1) for i in range(n)], [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], ANOD)
    def screw(s, x, y, z, r=2.75, h=3.0, mat=None):
        """Socket cap screw, head up."""
        m = SCREW if mat is None else mat; T = s.T.copy(); s.T = s.T @ Matrix.Translation((x, y, z)); s.lathe([(0, r), (h - 0.35, r), (h, r - 0.35), (h, r * 0.62), (h - 1.4, r * 0.6)], m, seg=28); s.lathe([(h - 1.39, r * 0.6), (h - 1.38, r * 0.6)], HOLE, seg=6, smooth=False); s.T = T
    def mesh(s, name):
        me = bpy.data.meshes.new(name); me.from_pydata((np.asarray(s.v, np.float64) * MM).tolist(), [], s.f)
        for m in MATS: me.materials.append(m)
        me.polygons.foreach_set("material_index", s.m); me.polygons.foreach_set("use_smooth", s.sm); me.update()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); return me
    def obj(s, name): o = bpy.data.objects.new(name, s.mesh(name)); sc.collection.objects.link(o); return o
SOLVER = 'MANIFOLD'
def machined(k, cuts, name, bevel=0.3, edge=None, seg=2):
    """Solid minus cutters, then every edge broken; the broken edges get the rubbed material."""
    o = k.obj(name); tmp = []
    for i, c in enumerate(cuts):
        c.v = [(x, y, z + 0.137 * i if z > 8 else z) for x, y, z in c.v]; q = c.obj("cut"); tmp.append(q); m = o.modifiers.new("cut", 'BOOLEAN'); m.object = q; m.operation = 'DIFFERENCE'; m.solver = SOLVER
    b = o.modifiers.new("edge", 'BEVEL'); b.width = bevel * MM; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(30); b.harden_normals = True
    if edge is not None: b.material = edge
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.name = name
    for q in tmp: bpy.data.objects.remove(q)
    o.modifiers.clear(); o.data = me; z = [v.co.z for v in me.vertices]; assert max(z) < 1.3 * MM and min(z) > -9.1 * MM, "cut failed: %s" % ((min(z), max(z)),); return o
def again(o, name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    c = o.copy(); c.name = name; sc.collection.objects.link(c); c.location = Vector(loc) * MM; c.rotation_euler = rot; c.parent = parent; return c

# ── drawings: the laser marks on the lid and the wear of handling ────────────
PL, PPMM = 46.0, 28
def marks():
    """Rows of plain upright strokes and dots: one weight, one pitch, straight baselines."""
    n = int(PL * PPMM); im = Image.new("L", (n, n), 0); d = ImageDraw.Draw(im); r = random.Random(7); p, w = 1.5, 0.42
    for y0, h, words in ((10.0, 4.2, (5, 7, 4)), (16.4, 3.2, (8, 3, 6)), (22.0, 3.2, (4, 9)), (39.6, 3.2, (6, 3, 7))):
        x = 5.0
        for c in words:
            for _ in range(c):
                t = w * 1.25 if r.random() < 0.14 else h; d.rectangle([x * PPMM, (y0 - t) * PPMM, (x + w) * PPMM, y0 * PPMM], fill=255); x += p
            x += p * 1.2
    d.ellipse([4.8 * PPMM, 41.6 * PPMM, 5.9 * PPMM, 42.7 * PPMM], fill=255)
    q = os.path.join(TEX, "marks.png"); im.filter(ImageFilter.GaussianBlur(0.8)).save(q); return q
def wear():
    """R: hairline scratches   G: glove smears.  Tiles, 60 mm across."""
    n, r = 2048, random.Random(11); k = n / 60.0
    s = Image.new("L", (n, n), 0); d = ImageDraw.Draw(s)
    def seg(pts, col, w):
        for ox in (-n, 0, n):
            for oy in (-n, 0, n): d.line([(x + ox, y + oy) for x, y in pts], fill=col, width=w)
    for _ in range(150):
        x, y, a, l = r.random() * n, r.random() * n, r.gauss(0.5, 0.9), r.choice([2, 3, 5, 9, 16]) * k; c = r.uniform(-0.25, 0.25)
        seg([(x + math.cos(a + c * t / 8) * l * t / 8, y + math.sin(a + c * t / 8) * l * t / 8) for t in range(9)], r.randint(50, 210), r.choice([1, 1, 2]))
    g = np.zeros((n // 4, n // 4), np.float32); m = n // 4; yy, xx = np.mgrid[0:m, 0:m].astype(np.float32)
    for _ in range(16):                                            # smears: long soft ovals with a streaky inside
        cx, cy, a = r.random() * m, r.random() * m, r.uniform(0, math.pi); u = (xx - cx + m / 2) % m - m / 2; v = (yy - cy + m / 2) % m - m / 2
        p, q = u * math.cos(a) + v * math.sin(a), -u * math.sin(a) + v * math.cos(a); L_, W_ = r.uniform(40, 95), r.uniform(18, 38)
        g += np.exp(-(p / L_) ** 4 - (q / W_) ** 2) * (0.75 + 0.25 * np.sin(q * r.uniform(0.35, 0.6) + 2 * np.sin(p * 0.02))) * r.uniform(0.35, 1.0)
    g = Image.fromarray(np.uint8(np.clip(g, 0, 1) * 255)).resize((n, n), Image.BICUBIC)
    p = os.path.join(TEX, "wear.png"); Image.merge("RGB", (s.filter(ImageFilter.GaussianBlur(0.6)), g, Image.new("L", (n, n), 0))).save(p); return p
# ── the materials of this scene ──────────────────────────────────────────────
def edge_mat():
    """A broken edge of an anodised part: the coating is rubbed through here and there, bright metal below."""
    m, N, L, b = new_mat("rubbed_edge"); Q = N.new("ShaderNodeTexCoord").outputs["Object"]; f = rng(N, L, noise(N, L, Q, 130.0, 4.0, 0.65), 0.42, 0.62, 0.0, 1.0)
    L.new(mix(N, L, f, lin("#3b3e40"), lin("#a3a19c")), b.inputs["Base Color"]); L.new(rng(N, L, f, 0, 1, 0.45, 0.36), b.inputs["Roughness"]); L.new(rng(N, L, f, 0, 1, 0.6, 1.0), b.inputs["Metallic"]); return m
def milled(name, col, rough, met, tool=0.0022, ax=0, amp=0.0000022, dust=0.25):
    """Anodised, milled face: the arcs of the cutter as a faint, even ripple of sheen, patches of handling, dust."""
    m, N, L, b = new_mat(name); G_ = geo(N); Q = N.new("ShaderNodeTexCoord").outputs["Object"]; s = N.new("ShaderNodeSeparateXYZ"); L.new(Q, s.inputs[0])
    big = noise(N, L, Q, 45.0, 4.0, 0.6); fine = noise(N, L, Q, 1500.0, 2.0); u, v = s.outputs[ax], s.outputs[1 - ax]
    arc = mth(N, L, 'ADD', u, mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', v, v), 14.0)); w = mth(N, L, 'SINE', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', arc, 2 * math.pi / tool), mth(N, L, 'MULTIPLY', big, 6.0)))
    r = mth(N, L, 'ADD', rng(N, L, big, 0.3, 0.7, rough - 0.07, rough + 0.09), mth(N, L, 'MULTIPLY', w, 0.022)); L.new(mth(N, L, 'ADD', r, rng(N, L, fine, 0.3, 0.7, -0.03, 0.03)), b.inputs["Roughness"])
    c = lin(col); c = mix(N, L, rng(N, L, big, 0.35, 0.7, 0.0, 1.0), c, [x * 1.35 for x in c[:3]] + [1]); L.new(mix(N, L, dust_on(N, L, Q, G_, dust), c, lin("#8d8982")), b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = met; bump(N, L, b, w, amp, 0.6); return m
def lid_mat(top):
    """Brushed nickel plate; on the flat top also laser marks, hairlines and faint smears."""
    m, N, L, b = new_mat("nickel_top" if top else "nickel"); Q = N.new("ShaderNodeTexCoord").outputs["Object"]; mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 0.02, 1); L.new(Q, mp.inputs[0])
    br, wide = noise(N, L, mp.outputs[0], 2600.0, 2.0), noise(N, L, mp.outputs[0], 900.0, 2.0); b.inputs["Metallic"].default_value = 1.0
    base = mix(N, L, rng(N, L, wide, 0.3, 0.7, 0, 1), *((lin("#999c9f"), lin("#a1a4a6")) if top else (lin("#74777a"), lin("#7d8082")))); ro = mth(N, L, 'ADD', rng(N, L, wide, 0.3, 0.7, 0.33, 0.35), rng(N, L, br, 0.25, 0.75, -0.035, 0.035)); h = mth(N, L, 'MULTIPLY', br, 0.4)
    if top:
        def tex(p, scale, ext):
            t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p); t.image.colorspace_settings.name = 'Non-Color'; t.extension = ext; t.interpolation = 'Cubic'
            q = N.new("ShaderNodeMapping"); q.inputs["Scale"].default_value = (1 / scale, 1 / scale, 1); q.inputs["Location"].default_value = (0.5, 0.5, 0); L.new(Q, q.inputs[0]); L.new(q.outputs[0], t.inputs[0]); return t.outputs[0]
        mk = tex(marks(), PL * MM, 'EXTEND'); we = N.new("ShaderNodeSeparateColor"); L.new(tex(wear(), 0.085, 'REPEAT'), we.inputs[0]); scr, sme = we.outputs[0], we.outputs[1]
        base = mix(N, L, mth(N, L, 'MULTIPLY', mk, 0.95), base, lin("#2b2a29")); base = mix(N, L, mth(N, L, 'MULTIPLY', sme, 0.10), base, lin("#74767a"))
        ro = mth(N, L, 'ADD', mth(N, L, 'ADD', ro, mth(N, L, 'MULTIPLY', mk, 0.28)), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', sme, 0.05), mth(N, L, 'MULTIPLY', scr, 0.10))); L.new(rng(N, L, mk, 0, 1, 1.0, 0.35), b.inputs["Metallic"])
        h = mth(N, L, 'SUBTRACT', h, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', scr, 1.2), mth(N, L, 'MULTIPLY', mk, 0.8)))
    L.new(base, b.inputs["Base Color"]); L.new(ro, b.inputs["Roughness"]); bump(N, L, b, h, 0.0000025, 1.0); return m
def rail_mat():
    """Ground steel guide: grain along the travel, a bright rubbed lane, darker grease film in patches."""
    m, N, L, b = new_mat("rail_steel"); Q = N.new("ShaderNodeTexCoord").outputs["Object"]; mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 0.02, 1); L.new(Q, mp.inputs[0])
    g = noise(N, L, mp.outputs[0], 1300.0, 2.0); gr = rng(N, L, noise(N, L, Q, 38.0, 4.0, 0.65), 0.46, 0.66, 0.0, 1.0); b.inputs["Metallic"].default_value = 1.0
    c = mix(N, L, rng(N, L, g, 0.3, 0.7, 0, 1), lin("#6d6e6d"), lin("#8b8a87")); L.new(mix(N, L, mth(N, L, 'MULTIPLY', gr, 0.65), c, lin("#35302a")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, 0.32, 0.44), mth(N, L, 'MULTIPLY', gr, 0.10)), b.inputs["Roughness"]); bump(N, L, b, g, 0.000003, 0.6); return m
def glass_mat():
    m, N, L, b = new_mat("cover_glass"); t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (0.66, 0.72, 0.72, 1); g = N.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = 0.12; g.inputs[0].default_value = (0.8, 0.85, 0.9, 1)
    fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = 1.5; x = N.new("ShaderNodeMixShader"); L.new(fr.outputs[0], x.inputs[0]); L.new(t.outputs[0], x.inputs[1]); L.new(g.outputs[0], x.inputs[2]); L.new(x.outputs[0], N["Material Output"].inputs["Surface"]); return m
def glow(name, col, st):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin("#20201e"); b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = st; m.cycles.emission_sampling = 'NONE'; return m
SPEC = dict(
    ANOD=lambda: milled("anodised_dark", "#33373a", 0.40, 0.65), ANODY=lambda: milled("anodised_grey", "#54585a", 0.40, 0.75, ax=1), EDGE=edge_mat, RAIL=rail_mat,
    BLACK=lambda: coat("black_oxide", "#191b1d", 0.42, metal=0.6, dust=0.25), PLAST=lambda: coat("hard_plastic", "#16181a", 0.44, grain=0.00001, gscale=2600.0), CUPR=lambda: coat("cup_rubber", "#121112", 0.52, grain=0.000008, gscale=2500.0, dust=0.12, spec=0.35),
    HOSE=lambda: coat("hose", "#1c3140", 0.30, grain=0, dust=0.15), SCREW=lambda: metal("screw", "#5d5d5c", 0.42, scale=1200.0, bmp=0), HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1), ROD=lambda: metal("ground_rod", "#9b9b98", 0.40, stretch=(1, 1, 8.0), scale=300.0, bmp=0),
    NICK=lambda: lid_mat(False), NICKT=lambda: lid_mat(True), SUBST=lambda: coat("substrate", "#101b17", 0.38, grain=0.000003, gscale=1800.0, dust=0.12), LAMIN=lambda: coat("substrate_edge", "#26281d", 0.6, dust=0.1),
    GOLD=lambda: metal("contact_gold", "#eeb04a", 0.36, scale=700.0, var=0.03, bmp=0, tk=0.0, dust=0.0), MLCC=lambda: coat("ceramic", "#5d4a3b", 0.42, dust=0.1), TIN=lambda: metal("tin", "#8f8f8d", 0.45, scale=900.0, bmp=0),
    DECK=lambda: coat("deck", "#1b2023", 0.46, metal=0.4, dust=0.3), PAINT=lambda: coat("machine_paint", "#3c4549", 0.45, dust=0.2), GLASS=glass_mat, WARM=lambda: glow("lamp_warm", (1.0, 0.68, 0.40), 1.7), COOL=lambda: glow("lamp_cool", (0.62, 0.80, 1.0), 1.15), LENS=lambda: plain("lens", "#0b1118", 0.12, spec=0.9))
NAMES = list(SPEC); MATS = [SPEC[n]() for n in NAMES]
for i, n in enumerate(NAMES): globals()[n] = i
# Seen directly a material has its full grain; in reflections and bounced light it is one even tone (saves a fifth of the time).
FAR_TONE = dict(ANOD=("#383c3e", 0.42, 0.65), ANODY=("#5a5e60", 0.42, 0.75), EDGE=("#6a6a68", 0.42, 0.8), RAIL=("#6b6966", 0.41, 1), BLACK=("#1f2122", 0.43, 0.6), PLAST=("#1a1c1e", 0.45, 0), CUPR=("#141314", 0.53, 0), HOSE=("#1e3341", 0.31, 0), SCREW=("#565655", 0.45, 1),
    ROD=("#90908d", 0.43, 1), NICK=("#787c7e", 0.34, 1), NICKT=("#999c9e", 0.36, 1), SUBST=("#121d19", 0.39, 0), LAMIN=("#28291f", 0.6, 0), GOLD=("#eeb04a", 0.38, 1), MLCC=("#5f4c3d", 0.43, 0), TIN=("#868684", 0.48, 1), DECK=("#22272a", 0.47, 0.4), PAINT=("#40494d", 0.46, 0))
for n, (c_, r_, m_) in FAR_TONE.items():
    N, L = MATS[NAMES.index(n)].node_tree.nodes, MATS[NAMES.index(n)].node_tree.links; full = N["Principled BSDF"]; q = N.new("ShaderNodeBsdfPrincipled"); q.inputs["Base Color"].default_value = lin(c_); q.inputs["Roughness"].default_value = r_; q.inputs["Metallic"].default_value = m_
    lp, mx = N.new("ShaderNodeLightPath"), N.new("ShaderNodeMixShader"); L.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); L.new(q.outputs[0], mx.inputs[1]); L.new(full.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])

# ── the chip ─────────────────────────────────────────────────────────────────
SB, ST, LT = 62.0, 1.8, 5.2                                        # substrate, its thickness, the lid's top
kc = Kit(); r_ = random.Random(3)
kc.loft(SB, SB, 0.8, [(0.05, 0.0), (0, 0.05), (0, ST - 0.05), (0.05, ST)], LAMIN, SUBST)
kc.loft(50, 50, 2.2, [(0.6, ST), (0.5, ST + 0.25), (0.0, ST + 0.3), (0, 2.85), (0.06, 3.0), (0.25, 3.1), (1.5, 3.15), (1.7, 3.2), (1.85, 3.4), (1.9, 4.7), (2.0, 4.95), (2.2, 5.12), (2.5, LT)], NICK, NICKT, seg=10)
for i in range(19):                                                # contact pads along the front edge, folded down over it
    x = -25.2 + 2.8 * i; kc.box(x - 0.7, x + 0.7, -SB / 2 - 0.06, -SB / 2 + 3.9, ST - 0.02, ST + 0.06, GOLD, c=0.02); kc.box(x - 0.7, x + 0.7, -SB / 2 - 0.07, -SB / 2 + 0.05, 0.35, ST + 0.04, GOLD, c=0.02)
def cap(x, y, up, L_=2.0, W_=1.25, H_=1.05):
    T = kc.T.copy(); kc.at(x + r_.uniform(-0.06, 0.06), y + r_.uniform(-0.06, 0.06), ST, (math.pi / 2 if up else 0) + r_.uniform(-0.03, 0.03)); kc.cbox(L_ - 0.1, W_ * 0.96, H_ * 0.96, MLCC, c=0.08, z=0.02)
    for sd in (-1, 1): kc.box(*sorted((sd * L_ / 2, sd * L_ * 0.27)), -W_ / 2, W_ / 2, 0.0, H_, TIN, c=0.12)
    kc.T = T
for sd in (-1, 1):
    for y in (-21.5, -17.6, -14.3, -7.0, -3.1, 4.4, 8.6, 11.7, 19.0, 23.1): cap(sd * 28.0, y, sd > 0 and y < 10)
for x in (-21, -16.5, -12, -2, 2.5, 13, 18, 22.4): cap(x, 28.0, False)
chip_me = kc.mesh("chip")

# ── the carrier: an anodised plate with a milled pocket, wear strips that run in the guides ──────────────────────────────
CW2, CL2, TOPZ = 43.0, P / 2 - 0.35, 1.2
body = Kit(); body.solid(-CW2, CW2, -CL2, CL2, -9.0, TOPZ)
c1 = Kit(); q = SB / 2 + 0.35; c1.solid(-q, q, -q, q, 0.0, 9)
c2 = Kit()
for sx in (-1, 1):
    for sy in (-1, 1): c2.at(sx * (q - 0.6), sy * (q - 0.6), 0.0); c2.drum(2.4, -0.0005, 9)          # corner reliefs of the pocket
c3 = Kit(); c3.solid(-21, 21, -21, 21, -20, 9)                                                             # through opening under the chip
c4 = Kit(); c4.solid(-12.0, 12.0, -60, -q + 1, -3.2, 9); c5 = Kit(); c5.solid(-14, 14, q - 1, 60, -3.2, 9)
c6 = Kit(); c6.solid(-60, -q + 1, -15, 15, -3.2, 9); c7 = Kit(); c7.solid(q - 1, 60, -15, 15, -3.2, 9)
c8 = Kit()
for sx in (-1, 1):
    for y in (-29, 29): c8.at(sx * 37.2, y, 0); c8.drum(2.9, -2.4, 9)                             # counterbores
carrier = machined(body, [c1, c2, c3, c4, c5, c6, c7, c8], "carrier", 0.32, EDGE); ka = Kit()
for sx in (-1, 1):
    for y in (-29, 29): ka.screw(sx * 37.2, y, -2.38, 2.5, 2.6)
    ka.box(*sorted((sx * 40, sx * 47.5)), -CL2 + 0.4, CL2 - 0.4, -8.0, -4.6, PLAST, c=0.35)
    for y in (-20.5, 20.5):                                        # guides that let the chip down into place
        a = lambda u: sx * u; ka.prism([(a(31.35), -0.5), (a(31.35), 2.6), (a(32.5), 4.0), (a(34.6), 4.0), (a(35.0), 3.6), (a(35.0), -0.5)], y - 3.4, y + 3.4, 'y', PLAST, c=0.3)
    ka.at(sx * 38.0, 0, TOPZ); ka.T = ka.T @ Matrix.Translation((0, 39.5, 0)); ka.lathe([(-0.4, 3.0), (0.25, 3.0), (0.45, 2.8), (0.45, 1.75), (-3, 1.7)], ROD, seg=30, cap=False); ka.at()       # locating bush
ka.box(-20, 20, -20, 20, -8.9, -8.0, HOLE, c=0.01)
carrier_fit = ka.obj("carrier_parts")
# ── the row ──────────────────────────────────────────────────────────────────
S2, NEAR, FAR = 4, -6, 13                                         # the second head stands four pitches further on; carriers -6..13 around the first head at frame 1
rowE = bpy.data.objects.new("row", None); sc.collection.objects.link(rowE); chips = {}
for i in range(NEAR, FAR + 1):
    for o in (carrier, carrier_fit): again(o, "%s_%d" % (o.name, i), (0, P * i, 0), parent=rowE)
    c = bpy.data.objects.new("chip_%d" % i, chip_me); sc.collection.objects.link(c); c.location = (0, P * i * MM, 0); c.parent = rowE; chips[i] = c
for o in (carrier, carrier_fit): bpy.data.objects.remove(o)

# ── guides and deck ──────────────────────────────────────────────────────────
Y0, Y1 = -330.0, 900.0; kr = Kit()
for sx in (-1, 1):
    S = lambda a, b: sorted((sx * a, sx * b))
    kr.box(*S(43.6, 57), Y0, Y1, -22, -9.0, RAIL, c=0.5); kr.box(*S(48.2, 57), Y0, Y1, -8.98, -3.6, RAIL, c=0.6); kr.box(*S(44.2, 57), Y0, Y1, -3.55, -0.9, RAIL, c=0.7)
    for i in range(-7, 20): kr.screw(sx * 52.3, 22 + 45.0 * i, -0.95, 2.75, 2.8)
    kr.box(*S(38, 62), Y0, Y1, -46, -22.1, ANODY, c=0.8, edge=EDGE)
kr.box(-420, 420, Y0, Y1 + 200, -56, -46, DECK, c=0.5)
for i in range(-6, 12):
    for j in range(-9, 10):
        if abs(j * 40) < 70: continue
        kr.at(j * 40, i * 50, -46); kr.lathe([(0.02, 5.0), (0.04, 3.4)], SCREW, seg=22, cap=False); kr.lathe([(0.03, 3.4), (0.05, 3.4)], HOLE, seg=22); kr.at()
for y in (68.0, 338.0):                                             # a proximity sensor on the guide that counts the carriers, its lead down to the deck
    kr.box(48.5, 63, y - 7, y + 7, -0.85, 9.5, BLACK, c=0.6, edge=EDGE); kr.at(45.0, y, 4.6); kr.T = kr.T @ Matrix.Rotation(math.pi / 2, 4, 'Y')
    kr.lathe([(0, 2.6), (0.4, 3.0)] + [(0.4 + 0.6 * i, 3.9 if i % 2 else 4.1) for i in range(1, 38)] + [(23.2, 3.4), (26.5, 3.0), (27.0, 2.0)], ROD, seg=32); kr.lathe([(19, 4.2), (19.05, 6.6), (22, 6.6), (22.05, 4.2)], SCREW, seg=6, smooth=False, cap=False); kr.at()
    kr.tube([(71.5, y, 4.6), (79, y, 3.6), (81, y + 3, -4), (72, y + 8, -14), (66.5, y + 18, -21), (65, y + 40, -24), (65, y + 90, -24), (65, y + 200, -24), (65, y + 420, -24)], 1.7, BLACK, seg=16)
    for d in (34, 90, 146): kr.box(62, 67.6, y + d - 4, y + d + 4, -28, -20.5, BLACK, c=0.5, edge=EDGE)
kr.obj("guides")

# ── the pick-up head: heights are measured from the lip of the cup ───────────
HC = 12.0; BZ = HC + 18.0                                          # height of the cup; underside of the body
ku, kd, ks, kb = Kit(), Kit(), Kit(), Kit()
ku.lathe([(0.0, 11.6), (0.25, 12.6), (0.7, 12.9), (1.5, 12.2), (3.6, 9.4), (4.4, 8.6), (5.0, 8.8), (6.4, 10.4), (7.0, 10.7), (7.6, 10.2), (9.0, 7.6), (9.6, 7.0), (HC, 6.8)], CUPR, seg=64)
kd.lathe([(HC - 0.6, 7.4), (HC - 0.3, 7.7), (HC + 1.6, 7.7), (HC + 1.9, 7.4), (HC + 1.92, 5.2)], ROD, seg=48, cap=False); kd.lathe([(HC + 1.9, 6.4), (HC + 4.4, 6.4), (HC + 4.41, 3.5)], SCREW, seg=6, smooth=False); kd.lathe([(HC + 4.3, 3.4), (BZ + 6, 3.4)], ROD, seg=36)
kd.lathe([(HC + 4.5, 3.4), (HC + 4.6, 6.2), (HC + 5.8, 6.2), (HC + 5.9, 3.4)], BLACK, seg=40, cap=False)
SL = BZ - 1.4 - (HC + 5.9)                                         # free length of the spring
turns = 5; n = 26 * turns; ks.tube([(4.9 * math.cos(2 * math.pi * i / 26), 4.9 * math.sin(2 * math.pi * i / 26), 0.45 + (SL - 0.9) * i / n) for i in range(n + 1)], 0.62, SCREW, seg=10, cr=False)
kb.lathe([(BZ - 1.5, 3.7), (BZ - 1.4, 8.0), (BZ + 0.4, 8.0)], ROD, seg=44, cap=False)
kb.box(-13, 13, -13, 13, BZ, BZ + 15, BLACK, c=0.8, edge=EDGE); kb.box(-14, 12, -12.5, 12.5, BZ + 15.1, BZ + 62, ANODY, c=0.9, edge=EDGE)
for x in (-9.5, 7.5): kb.box(x - 1.1, x + 1.1, -12.7, -11.6, BZ + 17, BZ + 62, HOLE, c=0.1)
for y in (-6.0, 6.0): kb.box(11.4, 12.2, y - 1.1, y + 1.1, BZ + 17, BZ + 62, HOLE, c=0.1)
for sx, sy in ((-9.5, -13), (9.5, -13)): kb.at(sx, sy, BZ + 7.5).wall(); kb.screw(0, 0, -0.5, 2.3, 2.4); kb.at()
Rx = lambda: Matrix.Rotation(math.pi / 2, 4, 'Y')
for y, z in ((-9.6, 22), (9.6, 22), (-9.6, 50), (9.6, 50)): kb.at(12, y, BZ + z); kb.T = kb.T @ Rx(); kb.screw(0, 0, -0.6, 2.6, 2.8); kb.at()
kb.box(-7.5, 5.5, -17.5, -12.3, BZ + 20, BZ + 36, PLAST, c=0.7); kb.tube([(-1, -15, BZ + 35), (-1, -15.4, BZ + 44), (-3, -15.5, BZ + 60), (-9, -14, BZ + 84)], 1.3, BLACK, seg=14)                                                                # a small vacuum sensor on the front
for x in (-4.6, 2.6): kb.at(x, -17.5, BZ + 32).wall(); kb.screw(0, 0, -0.4, 1.3, 1.0); kb.at()
kb.at(15, 0, BZ + 9); kb.T = Matrix.Translation((13, 0, BZ + 7.5)) @ Rx(); kb.lathe([(-0.1, 4.2), (4.0, 4.2), (4.01, 3.2)], SCREW, seg=6, smooth=False, cap=False); kb.lathe([(4.0, 4.4), (10, 4.4), (10.5, 3.9), (10.51, 2.9)], PLAST, seg=36, cap=False); kb.lathe([(10.4, 3.5), (12.0, 3.5), (12.1, 2.6)], ROD, seg=36, cap=False); kb.at()     # push-in fitting for the hose
kb.box(-46, -16.8, -13, 13, BZ + 24, BZ + 40, BLACK, c=0.8, edge=EDGE); kb.box(-66, -45.8, -19, 19, BZ + 10, BZ + 58, ANODY, c=1.0, edge=EDGE); kb.box(-64.8, -47, -19.3, 19.3, BZ + 7.6, BZ + 9.9, PLAST, c=0.4)          # arm and the carriage of the linear guide
for y in (-13.5, 13.5):
    for z in (16, 52): kb.at(-45.8, y, BZ + z); kb.T = kb.T @ Rx(); kb.screw(0, 0, -0.5, 2.6, 2.8); kb.at()
def hose_pts(z):                                                   # from the fitting up to a clip on the fixed bridge, out of the picture
    return [(24.5, 0, BZ + 7.5 + z), (32, 0.5, BZ + 8.5 + z), (38.5, 2, BZ + 15 + z * 0.93), (41, 4, BZ + 28 + z * 0.75), (39, 7, BZ + 50 + z * 0.45), (33, 10, BZ + 78 + z * 0.15), (28, 12, BZ + 110)]

def hose_v(z):                                                     # the same tube with the same point count at every height
    k = Kit(); C = []; Q = [Vector(p) for p in hose_pts(z)]; Q = [Q[0] * 2 - Q[1]] + Q + [Q[-1] * 2 - Q[-2]]
    for i in range(1, len(Q) - 2):
        a, b, c, d = Q[i - 1:i + 3]
        for t in [j / 10 for j in range(10)]: C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
    k.tube(C + [Q[-2]], 2.6, HOSE, seg=20, cr=False); return k
hose_me = hose_v(-REST).mesh("hose"); fx = Kit()                   # fixed: column, guide rail, bridge, the side camera
fx.box(-98, -76, -15, 15, -46, 190, ANODY, c=1.2, edge=EDGE); fx.box(-76, -66.2, -8, 8, LT + BZ - 4, 190, RAIL, c=0.8)
for x in (-93, -83): fx.box(x - 1.6, x + 1.6, -15.3, -14, -40, 190, HOLE, c=0.3)
for z in range(6): fx.at(-66.3, 0, LT + BZ + 8 + 26 * z); fx.T = fx.T @ Rx(); fx.lathe([(0, 2.9), (0.05, 2.9)], HOLE, seg=24); fx.at()
fx.box(-112, 60, 16, 30, 128, 150, ANODY, c=1.0, edge=EDGE)
cam_dir = Vector((66, -34, 0)).normalized()                        # the side camera, beside the column, looks at the lifted chip
fx.at(-74, 44, 16, math.atan2(cam_dir.y, cam_dir.x)); fx.box(-36, 0, -13, 13, -13, 13, BLACK, c=1.2, edge=EDGE); T = fx.T.copy(); fx.T = T @ Rx()
fx.lathe([(-0.2, 11.5), (5, 11.5), (5.2, 10.4), (9, 10.4), (9.2, 11.8), (20, 11.8), (20.6, 11.2), (20.7, 9.6), (18.0, 9.0)], BLACK, seg=48, cap=False); fx.lathe([(17.9, 9.1), (18.4, 6.0), (18.6, 0.2)], LENS, seg=40); fx.T = T
fx.box(-30, -8, -7, 7, -62, -13, ANODY, c=0.8, edge=EDGE); fx.at()
HEADS = []

cup0, rod0, spr0, bod0, fix0 = ku.obj("cup"), kd.obj("rod"), ks.obj("spring"), kb.obj("body"), fx.obj("station")
for h in (0, 1):
    y = h * S2 * P; o = [x if h == 0 else again(x, x.name + "_2") for x in (cup0, rod0, spr0, bod0)]
    if h: again(fix0, "station_2", (0, y, 0))
    hm = hose_me if h == 0 else hose_me.copy(); hs = bpy.data.objects.new("hose_%d" % h, hm); sc.collection.objects.link(hs); hs.location = (0, y * MM, LT * MM)
    hs.shape_key_add(name="low"); k2 = hs.shape_key_add(name="high"); V = np.asarray(hose_v(REST).v, np.float32) * MM; k2.data.foreach_set("co", V.ravel()); k2.value = 0; HEADS.append((y, o, k2))

# ── behind: the next machines of the line, their glazed covers, lamps in housings, a cable chain ─────────────────────────
bk = Kit(); gl = Kit()
def lamp(k, x, y, z, mat, r=9.0):
    """A round work lamp let into a housing, facing +x and -y toward us."""
    T = k.T.copy(); k.T = T @ Matrix.Translation((x, y, z)); k.cbox(2.6 * r, 2.2 * r, 2.6 * r, BLACK, c=1.5, z=-1.3 * r); k.T = k.T @ Matrix.Translation((0, -1.1 * r, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'X')
    k.lathe([(-0.5, r * 1.12), (3, r * 1.12), (3.4, r * 1.02), (3.4, r * 0.9), (0.6, r * 0.8)], ROD, seg=36, cap=False); k.lathe([(0.5, r * 0.82), (0.9, r * 0.5), (1.0, 0.1)], mat, seg=36); k.T = T
def module(x, y, rz, w=190.0, h=230.0, d=150.0, lamps=(), seed=0):
    """One machine of the line: a base cabinet, a frame of aluminium profiles, a glazed door with a handle, and its own works inside."""
    r = random.Random(seed); T = Matrix.Translation((x, y, -46)) @ Matrix.Rotation(rz, 4, 'Z'); bk.T = T; gl.T = T; b = 15.0; w2 = w / 2
    bk.box(-w2, w2, 0, d, 0, 18, PAINT, c=2.0); bk.box(-w2 + 14, w2 - 14, -1.2, 1, 4, 14, BLACK, c=0.8)
    for u in (-w2, w2 - b):
        for v in (0, d - b): bk.box(u, u + b, v, v + b, 18, h, ANODY, c=1.4, edge=EDGE)
        bk.box(u + 5.5, u + 9.5, -0.3, 2, 22, h, HOLE, c=0.2)
    bk.box(-w2, w2, 0, b, h - b, h, ANODY, c=1.4); bk.box(-w2 + b, w2 - b, d - 4, d, 18, h, PAINT, c=0.6)
    gl.add([(-w2 + b + 3, 3, 23), (w2 - b - 3, 3, 23), (w2 - b - 3, 3, h - b - 3), (-w2 + b + 3, 3, h - b - 3)], [(0, 1, 2, 3)], GLASS)
    for a, c, e, f in ((-w2 + b + 1, w2 - b - 1, 20, 27), (-w2 + b + 1, w2 - b - 1, h - b - 8, h - b - 1), (-w2 + b + 1, -w2 + b + 8, 20, h - b), (w2 - b - 8, w2 - b - 1, 20, h - b)): bk.box(a, c, 0.5, 6, e, f, BLACK, c=0.8)
    bk.tube([(w2 - b - 13, 1, 48), (w2 - b - 13, -9, 50), (w2 - b - 13, -9, 92), (w2 - b - 13, 1, 94)], 2.6, ROD, seg=14, cr=False)
    for i, u in enumerate((-w2 * 0.45, w2 * 0.15)):               # works inside: columns with a head over a nest
        zc = 66 + r.uniform(-6, 10); bk.box(u - 12, u + 12, 80, 104, 18, h - 20, ANODY, c=1.2, edge=EDGE); bk.box(u - 17, u + 17, 46, 80, zc, zc + 38, BLACK, c=1.2, edge=EDGE); T2 = bk.T.copy(); bk.T = bk.T @ Matrix.Translation((u, 62, 0)); bk.lathe([(zc - 26, 5), (zc - 22, 9), (zc - 16, 5), (zc, 5)], BLACK, seg=24); bk.T = T2
        bk.box(u - 24, u + 24, 36, 92, 18, 32, BLACK, c=1.5)
    for u, z, m in lamps: lamp(bk, u, 26, z, m)
    bk.at(); gl.at()
module(-165, 335, math.radians(26), w=210, lamps=((22, 80, WARM), (60, 80, COOL)), seed=1); module(-122, 560, math.radians(26), w=230, lamps=((-22, 68, COOL), (18, 68, WARM), (58, 68, COOL)), seed=2); module(-360, 215, math.radians(34), lamps=((0, 80, WARM),), seed=3)
def chain(k, pts, w=22.0, hh=15.0, pitch=17.0, mat=None):
    """A cable chain: separate links, each a pair of side plates with a bar across."""
    Q = [Vector(p) for p in pts]; D_ = [0.0]
    for a, b in zip(Q, Q[1:]): D_.append(D_[-1] + (b - a).length)
    def at(s_):
        for i in range(len(Q) - 1):
            if s_ <= D_[i + 1]: t = (s_ - D_[i]) / (D_[i + 1] - D_[i]); return Q[i].lerp(Q[i + 1], t)
        return Q[-1]
    for i in range(int(D_[-1] / pitch)):
        a, b = at(i * pitch), at((i + 1) * pitch); t = (b - a).normalized(); y_ = Vector((1, 0, 0)); z_ = y_.cross(t); m = Matrix((y_, t, z_)).transposed().to_4x4(); m.translation = (a + b) / 2; T = k.T.copy(); k.T = m
        for sd in (-1, 1): k.box(*sorted((sd * w / 2, sd * (w / 2 - 3))), -pitch * 0.56, pitch * 0.56, -hh / 2, hh / 2, PLAST, c=1.0); 
        k.box(-w / 2, w / 2, -4.5, 4.5, hh / 2 - 2.2, hh / 2 + 0.3, PLAST, c=0.7); k.T = T
R_ = 34.0; chain(bk, [(-128, 60, -36), (-128, 150, -36), (-128, 235, -36)] + [(-128, 235 + R_ * math.sin(a), -36 + R_ - R_ * math.cos(a)) for a in [math.pi * i / 12 for i in range(1, 13)]] + [(-128, 150, -36 + 2 * R_), (-128, 60, -36 + 2 * R_)])
bk.box(-146, -110, 40, 290, -46, -44, RAIL, c=0.4)
bk.obj("line_behind"); gl.obj("covers")
wk = Kit(); wk.box(-1600, 1600, 1300, 1310, -300, 1200, PAINT, c=1.0); wk.obj("hall_wall")

# ── camera ───────────────────────────────────────────────────────────────────
PSI, EL, DIST = math.radians(32), math.radians(11.5), 560.0        # PSI: between the line of sight and the track
AIM, FOCUS = Vector((36.0, 26.0, 29.0)), Vector((6.0, -26.0, 3.5))
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01; cam.clip_end = 20
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 90; cam.dof.aperture_fstop = 8.0
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; ps = PSI + math.radians(0.7) * math.sin(ph); el = EL + math.radians(0.25) * math.cos(ph)
    loc = AIM + DIST * Vector((math.sin(ps) * math.cos(el), -math.cos(ps) * math.cos(el), math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.76, 0.50), 3.2, 70, (-250, -60, 150), (0, 20, 5), sy=70, spread=70)                    # warm lamp of the machine, raking across the track from the left
area("row", (1.0, 0.86, 0.70), 1.5, 90, (-240, 200, 180), (10, 230, 0), sy=60, spread=80)                   # its neighbour over the next stations
area("fill", (0.56, 0.76, 1.0), 2.6, 320, (330, -160, 330), (0, 60, 0), sy=240)                         # cool, from the right, well below the key
area("back", (0.62, 0.80, 1.0), 3.0, 240, (120, 620, 420), (0, 300, 0), sy=160)
def inside(n, x, y, rz, col, en): M_ = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(rz), 4, 'Z'); area(n, col, en, 90, M_ @ Vector((0, 40, 150)), M_ @ Vector((0, 80, 0)), sy=30, spread=150)
inside("inside_1", -165, 335, 26, (1.0, 0.82, 0.62), 2.2); inside("inside_2", -122, 560, 26, (0.72, 0.86, 1.0), 3.2)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.0125, 0.0145, 1.0)

# ── checks of the motion, then the keys ──────────────────────────────────────
if A.loop_only:
    a, b = head(1), head(NF + 1); print("head 301-1:", [round(q - p, 9) for p, q in zip(a[:4], b[:4])], " row 301-1 in pitches:", (row(NF + 1) - row(1)) / P); bad = 0; big = [0, 0, 0]
    for f in range(1, NF + 1):
        b, r, c, s, n = head(f); b2, r2, c2, _, _ = head(f + 1); v = row(f + 1) - row(f - 1); big = [max(x, y) for x, y in zip(big, (row(f + 1) - row(f), abs(b2 - b), abs(c2 - c)))]
        lip = LT + r + s
        if abs(lip - (LT + c)) > 1e-6 and c > 0: bad += 1; print(f, "chip not at the cup", lip, LT + c)
        if v > 1e-6 and (c > 0 or r < 0.05): bad += 1; print(f, "row moves while the cup is on a chip", v, r)
        if lip < LT + c - 1e-6: bad += 1; print(f, "cup inside the lid")
        if r - b < -1e-6 or r - b > SPR + 1e-6: bad += 1; print(f, "spring", r - b)
    print("largest steps a frame: row %.2f mm (%.1f%% of the pitch), body %.2f mm, chip %.2f mm; faults: %d" % (big[0], 100 * big[0] / P, big[1], big[2], bad)); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; cam.dof.keyframe_insert("focus_distance", frame=f); co.keyframe_insert("rotation_euler", frame=f); co.keyframe_insert("location", frame=f)
    rowE.location = (0, -row(f) * MM, 0); rowE.keyframe_insert("location", frame=f); up = {i: 0.0 for i in chips}
    for h, (y, (cup, rod, spr, bod), key) in enumerate(HEADS):
        b, r, c, s, n = head(f - h * LAG); up[n + 1 + h * S2] = c; z = LT + r
        cup.location = (0, y * MM, (z + s) * MM); cup.scale = (1 + 0.04 * s, 1 + 0.04 * s, (HC - s) / HC); rod.location = (0, y * MM, z * MM); bod.location = (0, y * MM, (LT + b) * MM)
        spr.location = (0, y * MM, (z + HC + 5.9) * MM); spr.scale = (1, 1, (SL - (r - b)) / SL); key.value = (b + REST) / (2 * REST)
        for o in (cup, rod, spr, bod): o.keyframe_insert("location", frame=f)
        cup.keyframe_insert("scale", frame=f); spr.keyframe_insert("scale", frame=f); key.keyframe_insert("value", frame=f)
    for i, o in chips.items(): o.location.z = up[i] * MM; o.keyframe_insert("location", index=2, frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.055; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 0; cy.transparent_max_bounces = 3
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
