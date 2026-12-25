"""storage-drive-bay, Blender Cycles: a storage shelf full of hot-swap drives; one hard disk stands half way out on its tray.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Two things move, both pure functions of the frame number:
  - the camera, a small closed ellipse keyed on every frame as a function of ph = 2*pi*(f-1)/300;
  - a few activity lights on the drive trays, each with its own list of soft pulses on a 300-frame circle.
The pulled drive never moves. Gold appears once: the zinc-yellow catch that the open lever uncovers.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check camera and lights at frames 1 and 301 and stop.

Authored in millimetres, built in metres. The shelf's front is the plane y = 0 and faces negative y; the row of drives runs
along x, z is up. The pulled drive's bay is centred on x = 0, its disk stands in z = 0..101.6; the lens looks towards
positive x and y, so the disk's lid (normal -x) faces it.
All shapes and marks are built here from code: no image textures, no logos, digits or letters.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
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
def lid_mat():
    """The disk's lid: a satin stamped plate with a raised round face turned on a lathe, so its sheen runs out from the spindle."""
    m, N, L, b = new_mat("lid"); G = geo(N); P = G.outputs["Position"]; b.inputs["Metallic"].default_value = 1.0
    v = N.new("ShaderNodeVectorMath"); v.operation = 'SUBTRACT'; L.new(P, v.inputs[0]); v.inputs[1].default_value = (0, SPY * MM, SPZ * MM)
    s = N.new("ShaderNodeSeparateXYZ"); L.new(v.outputs[0], s.inputs[0])
    r = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s.outputs[1], s.outputs[1]), mth(N, L, 'MULTIPLY', s.outputs[2], s.outputs[2])))
    t = N.new("ShaderNodeVectorMath"); t.operation = 'CROSS_PRODUCT'; t.inputs[0].default_value = (1, 0, 0); L.new(v.outputs[0], t.inputs[1]); L.new(t.outputs[0], b.inputs["Tangent"])
    disc = rng(N, L, r, (DOME - 1.6) * MM, (DOME - 1.2) * MM, 1.0, 0.0); c = N.new("ShaderNodeCombineXYZ"); L.new(r, c.inputs[0])
    ring = noise(N, L, c.outputs[0], 2600.0, 3.0, 0.7); wide = noise(N, L, c.outputs[0], 260.0, 2.0, 0.6); cloud = noise(N, L, P, 45.0, 4.0, 0.62); grit = noise(N, L, P, 3800.0, 2.0, 0.6)
    L.new(mth(N, L, 'MULTIPLY', disc, 0.72), b.inputs["Anisotropic"])
    rr = mth(N, L, 'ADD', rng(N, L, ring, 0.3, 0.7, 0.27, 0.36), rng(N, L, cloud, 0.42, 0.72, 0.0, 0.17)); q = N.new("ShaderNodeMix"); L.new(disc, q.inputs[0]); q.inputs[2].default_value = 0.44; L.new(rr, q.inputs[3]); L.new(q.outputs[0], b.inputs["Roughness"])
    a = mix(N, L, rng(N, L, wide, 0.35, 0.65, 0.0, 1.0), lin("#8f9192"), lin("#a3a4a3")); a = mix(N, L, disc, lin("#7d8083"), a); a = mix(N, L, rng(N, L, cloud, 0.46, 0.74, 0.0, 0.5), a, lin("#6a6761"))
    L.new(mix(N, L, dust_on(N, L, P, G, 0.5), a, lin("#77736c")), b.inputs["Base Color"])
    h = N.new("ShaderNodeMix"); L.new(disc, h.inputs[0]); L.new(grit, h.inputs[2]); L.new(ring, h.inputs[3]); bump(N, L, b, h.outputs[0], 0.000006, 0.6); return m
def paper_mat():
    m, N, L, b = new_mat("paper"); b.inputs["Specular IOR Level"].default_value = 0.3; P = geo(N).outputs["Position"]; big = noise(N, L, P, 70.0, 4.0, 0.65); sp = noise(N, L, P, 900.0, 3.0, 0.7)
    c = mix(N, L, rng(N, L, big, 0.40, 0.72, 0.0, 1.0), lin("#383838"), lin("#323232")); L.new(mix(N, L, rng(N, L, sp, 0.62, 0.74, 0.0, 0.5), c, lin("#5f5a52")), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.52; bump(N, L, b, sp, 0.00001, 0.4); return m
def brushed(name, col, rough, stretch, own=False, smear=0.03):
    """Clean worn metal: one even tone, fine brushing along one axis; only the sheen carries a faint, wide smear."""
    m, N, L, b = new_mat(name); P = N.new("ShaderNodeTexCoord").outputs["Object"] if own else geo(N).outputs["Position"]; b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; L.new(P, mp.inputs[0]); g = noise(N, L, mp.outputs[0], 6000.0, 2.0, 0.55)
    c = lin(col); L.new(mix(N, L, rng(N, L, g, 0.3, 0.7, 0.0, 1.0), [v * 0.93 for v in c[:3]] + [1], c), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - 0.03, rough + 0.03), rng(N, L, noise(N, L, P, 60.0, 1.0), 0.35, 0.7, 0.0, smear)), b.inputs["Roughness"])
    bump(N, L, b, g, 0.000003, 0.5); return m
def led_mat():
    """A moulded light pipe: the object's colour sets hue and level."""
    m, N, L, b = new_mat("lens"); oi = N.new("ShaderNodeObjectInfo"); lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    k = rng(N, L, lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.35); vm = N.new("ShaderNodeVectorMath"); vm.operation = 'SCALE'
    L.new(oi.outputs["Color"], vm.inputs[0]); L.new(k, vm.inputs["Scale"]); L.new(vm.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 3.0
    b.inputs["Base Color"].default_value = (0.05, 0.052, 0.052, 1); b.inputs["Roughness"].default_value = 0.3; m.cycles.emission_sampling = 'NONE'; return m

# ── sizes ────────────────────────────────────────────────────────────────────
PITCH, NB, HERO, SHELF = 29.0, 15, 5, 133.35                       # bay pitch, bays in a row, the pulled one, height of a 3U shelf
PULL = 100.0; DY0 = -PULL + 17.0                                   # how far the tray is out; where the disk's front end stands
XL, DOME, SPY, SPZ = -11.4, 46.0, DY0 + 50.0, 50.8                 # plane of the lid's rim, radius of its raised face, spindle
BZ = -4.0, 106.0                                                   # a tray front's foot and head
FAR = "#15181a", "#3f4345", "#45443f"                            # vent, lever and plate of the trays far beyond the focus
MF = dict(FRAME=lambda: coat("tray_plastic", "#141619", 0.38, grain=0.00003, gscale=2600.0, dust=0.22, spec=0.32), RUB=lambda: worn("tray_rubbed", "#141619", 0.38, bare="#74736f", lo=0.47, hi=0.70),
    VENT=lambda: metal("vent_steel", "#85888a", 0.36, scale=1800.0, tarnish="#4b4a48", dust=0.9), DARK=lambda: plain("dark", "#050505", 0.9, spec=0.05),
    LEVER=lambda: metal("lever_steel", "#777b7f", 0.33, stretch=(1, 1, 0.012), scale=7000.0, var=0.035, tarnish="#55575a", tk=0.35, dust=0.35, own=True), LEDGE=lambda: worn("lever_edge", "#85888b", 0.30, bare="#d2cfc8", lo=0.40, hi=0.60, met=1.0, scale=160.0),
    STEEL=lambda: metal("steel", "#8d8e8e", 0.31, stretch=(1, 0.012, 1), tk=0.35), SCREW=lambda: metal("screw", "#8a8a88", 0.26, scale=900.0), HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1),
    CASE=lambda: coat("shelf_coat", "#101213", 0.46, dust=0.4, spec=0.28), CEDGE=lambda: worn("shelf_edge", "#101213", 0.42, bare="#8b8a86", lo=0.44, hi=0.62),
    CAST=lambda: metal("cast_aluminium", "#8f9294", 0.42, scale=1500.0, bmp=0.00002), LID=lid_mat, PAPER=paper_mat, INK=lambda: plain("ink", "#17181a", 0.5), PLATE=lambda: coat("label_plate", "#4c4b48", 0.5, dust=0.3), GOLD=lambda: brushed("zinc_yellow", "#f2ac3e", 0.36, (0.01, 1, 1)), GEDGE=lambda: brushed("zinc_edge", "#f3cb7c", 0.28, (0.01, 1, 1)),
    OLEVER=lambda: brushed("open_lever", "#74787c", 0.34, (1, 1, 0.01), own=True), OEDGE=lambda: brushed("open_lever_edge", "#c4c2bc", 0.28, (1, 1, 0.01), own=True),
    FFRAME=lambda: plain("far_tray", "#15181a", 0.6, spec=0.2), FVENT=lambda: plain("far_vent", FAR[0], 0.7, spec=0.1), FLEVER=lambda: plain("far_lever", FAR[1], 0.7, spec=0.1), FPLATE=lambda: plain("far_plate", FAR[2], 0.7, spec=0.1), LABINK=lambda: plain("label_ink", "#0a0a0b", 0.7, spec=0.12), LENS=led_mat, LINT=lambda: plain("lint", "#8b867d", 0.9, spec=0.1))
NAMES = list(MF)
for i, n in enumerate(NAMES): globals()[n] = i

# ── parts ────────────────────────────────────────────────────────────────────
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
def tray_front(k, r, catch=False):
    """The moulded front of a hot-swap tray: a vent at the left, a lever's bed at the right, a marked foot with a light pipe."""
    a, b = BZ
    k.box(-13.8, -12.5, 0, 16, a, b, FRAME, c=0.35, edge=RUB); k.box(12.5, 13.8, 0, 16, a, b, FRAME, c=0.35, edge=RUB)
    k.box(-12.7, 12.7, 0.25, 15, 98.2, b - 0.1, FRAME, c=0.4, edge=RUB); k.box(-12.7, 12.7, 0.25, 15, a + 0.1, 14.0, FRAME, c=0.4, edge=RUB)
    k.box(1.4, 2.7, 0.5, 15, 13, 99, FRAME, c=0.25, edge=RUB)
    k.box(-12.6, 12.6, 9.0, 15.5, 10, 100, DARK, c=0.1)
    dx = 3.35; xs = [-10.85 + dx * i for i in range(4)]; perf(k, xs, 15.0, 98.5, 2.0, dx, 4.0, 1.38, 1.0, VENT)
    k.box(-12.6, -12.52, 2.0, 3.0, 13, 99, VENT, c=0.0)
    k.box(2.7, 12.6, 6.0, 9.0, 13, 99, FRAME, c=0.1)                # the lever's bed
    k.box(-11.6, 0.6, -0.12, 0.6, 1.0, 11.6, PLATE, c=0.12)         # a marked plate
    put = lambda x, z: (x, -0.135, z)
    for zt in (10.2, 7.6): strokes(k, -10.6, -0.2, zt, 1.7, 1.05, 0.42, put, r, INK)
    k.box(-10.6, -3.0, -0.14, 0.0, 2.6, 4.2, INK, c=0.0)
    k.T = k.T @ facing(8.2, 0.25, 5.6, 'y'); k.lathe([(0.0, 3.1), (0.5, 3.1), (0.75, 2.8), (0.75, 2.15), (0.3, 2.05)], RUB, seg=32, cap=False); k.at()
def lint(k, r):
    for _ in range(9):                                             # fluff caught on the lips of the vent's holes
        x, z, a = r.uniform(-11, -1), 16 + 78 * r.random() ** 1.4, r.uniform(0, 6.28); l = r.uniform(1.0, 2.6); b = a + r.uniform(-1.2, 1.2)
        k.tube([(x, 1.93, z), (x + l * .5 * math.cos(a), 1.70, z + l * .5 * math.sin(a)), (x + l * .5 * math.cos(a) + l * .5 * math.cos(b), 1.9, z + l * .5 * math.sin(a) + l * .5 * math.sin(b))], 0.055, LINT, seg=6)
def lever_mesh():
    """Folded steel lever, closed: it stands up the tray's right side, hinged at its foot (origin at the hinge)."""
    k = Kit()
    out = [(-4.6, 5.0), (-4.6, -1.0), (-3.8, -1.9), (3.8, -1.9), (4.6, -1.0), (4.6, 5.0), (3.6, 5.0), (3.6, -0.5), (3.2, -0.9), (-3.2, -0.9), (-3.6, -0.5), (-3.6, 5.0)]
    n = len(out); Z = [(-4.0, 0.35), (-3.6, 0.0), (73.0, 0.0), (73.4, 0.2)]; vs = [(x, y, z) for z, c in Z for x, y in out]
    for l in range(3): k.add(vs[l * n:(l + 2) * n], [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], [LEDGE if l != 1 or i in (1, 3, 5, 11) else LEVER for i in range(n)])
    k.add(vs[:n], [tuple(range(n))], LEDGE); k.add(vs[-n:], [tuple(range(n))], LEDGE)
    tip = [(-1.9, 72.5), (-2.3, 76.0), (-3.6, 79.4), (-5.6, 81.2), (-6.1, 80.4), (-4.4, 78.8), (-3.2, 75.6), (-0.9, 72.5)]                      # finger tip, curled outwards
    k.prism(tip, -4.2, 4.2, 'x', LEVER, c=0.3, edge=LEDGE)
    for z in (22.0, 38.0, 54.0): k.box(-1.5, 1.5, -1.96, -1.5, z, z + 9.0, HOLE, c=0.2, edge=LEDGE)
    k.T = facing(-4.6, 1.8, 0.0, 'x'); k.lathe([(0, 2.6), (0.6, 2.6), (0.9, 2.2)], SCREW, seg=28); k.at(); return k
def finger(k):                                                     # the button that holds the lever's tip
    k.box(3.4, 11.8, -1.5, 6, 99.6, 104.2, FRAME, c=0.6, edge=RUB)

# ── the shelves and their trays ──────────────────────────────────────────────
r0 = random.Random(5); variants = []
for v in range(5):
    k = Kit(); tray_front(k, random.Random(40 + v)); finger(k); lint(k, random.Random(60 + v)); variants.append(k.obj("tray_%d" % v))
def remade(kit, swap, name):                                       # the same part in other finishes
    kit.m = [swap.get(m, m) for m in kit.m]; return kit.obj(name)
FARM = {FRAME: FFRAME, RUB: FFRAME, VENT: FVENT, LEVER: FLEVER, LEDGE: FLEVER, PLATE: FPLATE, SCREW: FFRAME, LINT: FVENT}      # matt, so that they catch the light without glints
k = Kit(); tray_front(k, random.Random(40)); finger(k); far = [remade(k, FARM, "far_tray"), remade(lever_mesh(), FARM, "far_lever")]
lev = lever_mesh().obj("lever"); lev_open = remade(lever_mesh(), {LEVER: OLEVER, LEDGE: OEDGE}, "lever_open"); LEDME = Kit(); LEDME.T = Matrix.Rotation(math.pi / 2, 4, 'X'); LEDME.lathe([(0, 2.1), (0.5, 2.05), (0.95, 1.7), (1.2, 1.0), (1.25, 0.4)], LENS, seg=24); lens = LEDME.obj("lens")
def inst(me, name, x, y, z, rx=0.0, rz=0.0):
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = (x * MM, y * MM, z * MM); o.rotation_euler = (rx, 0, rz); return o
HINGE = (7.65, 3.4, 18.0); lamps = []
def sm(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def pulses(r):
    """Bursts of work with rests between them, on the 300-frame circle: [(start, rise, hold, fall, height)]."""
    out = []; t = r.uniform(0, NF); end = t + NF
    while True:
        for _ in range(r.choice([1, 2, 2, 3])):
            p = (r.uniform(6, 9), r.uniform(2, 14), r.uniform(9, 14), r.uniform(0.65, 1.0)); n = sum(p[:3])
            if t + n + 3 > end: return out
            out.append((t % NF,) + p); t += n + r.uniform(4, 14)
        t += r.uniform(20, 80)
def level(led, f):
    base, ps = led; v = 0.0
    for s, a, h, d, k in ps:
        t = ((f - 1) % NF + 1 - s) % NF; v = max(v, k * (sm(t / a) if t < a else 1.0 if t < a + h else 1 - sm((t - a - h) / d)))
    return base + (1 - base) * v
GREEN, WHITE = (0.20, 0.62, 0.34), (0.80, 0.86, 0.90)
RACK2 = 372.0                                                      # where the next rack's first bay is centred
for sh in (-1, 0, 1):
    for i in range(NB + 9):
        x = (i - HERO) * PITCH if i < NB else RACK2 + (i - NB) * PITCH; hero = sh == 0 and i == HERO; z = sh * SHELF
        if hero: continue
        dy, dz, rz = r0.uniform(-0.5, 0.5), r0.uniform(-0.15, 0.15), r0.uniform(-0.004, 0.004)
        v_ = variants[r0.randrange(5)]; beyond = x > 180; inst((far[0] if beyond else v_).data, "tray", x, dy, z + dz, rz=rz); inst((far[1] if beyond else lev).data, "lever", x + HINGE[0], dy + HINGE[1] - 3.0, z + dz + HINGE[2], rx=r0.uniform(0.0, 0.012), rz=rz)
        o = inst(lens.data, "lamp", x + 8.2, dy + 0.1, z + dz + 5.6); q = random.Random("lamp %d %d" % (sh, i)); kind = q.random()
        lamps.append((o, GREEN if kind < 0.36 and i < NB else WHITE, (0.0 if kind > (0.80 if i < NB else 0.45) else 1.0) * (1.0 + 2.0 * sm((x - 60) / 300)), (0.10, pulses(q))))     # far, soft discs need more light to hold
for o in variants + [lev, lens] + far: o.hide_render = True

k = Kit(); xa, xb = -HERO * PITCH - 16.0, (NB - 1 - HERO) * PITCH + 16.0
for sh in (-1, 0, 1):
    z = sh * SHELF; k.at(0, 0, z)
    k.box(xa, xb, -0.6, 30, 107.0, 110.6, CASE, c=0.5, edge=CEDGE); k.box(xa, xb, -0.6, 30, -8.6, -5.0, CASE, c=0.5, edge=CEDGE)      # folded lips above and below the bays
    k.box(xa, xb, 5.0, 30, 110.4, SHELF - 8.4, CASE, c=0.2)
    for i in range(int((xb - xa) / 25)):                             # slots in the strip between two shelves
        for zz in (113.8, 118.6): k.prism(rot_out(xa + 4 + 25 * i, xa + 24 + 25 * i, zz, zz + 2.6, 1.25), 4.95, 5.2, 'y', HOLE, c=0)
    for i in range(NB + 1): xx = (i - HERO - 0.5) * PITCH; k.box(xx - 0.35, xx + 0.35, 1.2, 150, -5.2, 107.2, STEEL, c=0.1)
    k.box(xb, xb + 21, -1.4, 1.0, -8.4, SHELF - 9.2, CASE, c=0.5, edge=CEDGE)                                                      # the shelf's ear
    for zz in (8.0, 92.0): screw(k, facing(xb + 11, -1.4, zz, 'y'), r=4.6, h=2.4, turn=zz)
k.at(); k.box(xa, xb, 150, 154, -150, 260, DARK, c=0.1)
k.box(xb + 2, xb + 40, 1.2, 42, -400, 500, CASE, c=1.0, edge=CEDGE)                                                            # the rack's post
k.box(RACK2 - 74, RACK2 - 36, 1.2, 42, -400, 500, CASE, c=1.0, edge=CEDGE)
for sh in (-1, 0, 1):
    z = sh * SHELF; k.at(0, 0, z); c = RACK2 - 16.0; d = RACK2 + 9 * PITCH
    k.box(c, d, -0.6, 30, 107.0, 110.6, CASE, c=0.5, edge=CEDGE); k.box(c, d, -0.6, 30, -8.6, -5.0, CASE, c=0.5, edge=CEDGE); k.box(c, d, 5.0, 30, 110.4, SHELF - 8.4, CASE, c=0.2); k.box(c - 21, c, -1.4, 1.0, -8.4, SHELF - 9.2, CASE, c=0.5, edge=CEDGE)
k.at(); k.obj("shelves")

# ── the pulled tray and its disk ─────────────────────────────────────────────
rh = random.Random(77); k = Kit(); k.at(0, 0, 0); tray_front(k, rh); lint(k, random.Random(9))
hk = [(0.4, 58.0), (0.4, 93.0), (-2.0, 96.0), (-7.6, 94.4), (-8.4, 92.8), (-7.6, 91.8), (-3.0, 92.8), (-1.2, 90.4), (-1.2, 58.0)]     # the catch: one folded strip, hook at the top
k.prism([(y + 2.0, z) for y, z in hk], 3.6, 11.6, 'x', GOLD, c=0.22, edge=GEDGE)
k.box(3.0, 12.2, 1.4, 8.0, 54.0, 97.6, FRAME, c=0.2); screw(k, facing(7.6, 0.8, 64.0, 'y'), r=2.3, h=0.9, turn=0.2)
k.box(-13.9, -13.6, 8.3, 12.3, 6.0, 101.0, HOLE, c=0.1)               # spring fingers that earth the tray: bowed leaves in a long bed
for i in range(24):
    z = 6.6 + 3.93 * i; q = [(-13.7 - 0.8 * math.sin(math.pi * t / 10) ** 0.8, z + 3.45 * t / 10) for t in range(11)]; k.prism(q + [(x + 0.25, zz) for x, zz in q[::-1]], 8.9, 11.7, 'y', STEEL, c=0.08)
for z in (18.0, 84.0): k.prism(rot_out(2.4, 4.6, z, z + 16, 1.05), -13.86, -13.7, 'x', HOLE, c=0)
hero_front = k.obj("pulled_front"); hero_front.location = (0, -PULL * MM, 0)
OPEN = math.radians(47); lev_open.hide_render = True; lo = inst(lev_open.data, "pulled_lever", HINGE[0], -PULL + HINGE[1] - 3.0, HINGE[2], rx=OPEN)
k = Kit(); ye = 62.0
for zz, s in ((101.9, 1), (-0.3, -1)):                              # the tray's two rails, folded over the edge of the disk
    a, b = (zz, zz + 1.3) if s > 0 else (zz - 1.3, zz)
    k.box(-13.6, 13.6, -PULL + 14, ye, a, b, STEEL, c=0.25); z0, z1 = (zz - 2.6, zz + 1.2) if s > 0 else (zz - 1.2, zz + 2.6)
    k.box(-14.1, -13.3, -PULL + 15.5, ye, z0, z1, STEEL, c=0.22)
    k.box(-3.2, 3.2, -PULL + 18, ye, b - 0.1 if s > 0 else a - 1.1, b + 1.1 if s > 0 else a + 0.1, FRAME, c=0.4, edge=RUB)
    for y in (DY0 + 28.0, DY0 + 70.0): screw(k, facing(-8.2, y, 103.1, 'z'), r=2.5, turn=y) if s > 0 else None
k.box(XL, -XL, DY0, DY0 + 147, 0.0, 101.6, CAST, c=0.6)
tray = k.obj("pulled_tray")
def smo(d, w): t = np.clip(d / w + 0.5, 0, 1); return t * t * (3 - 2 * t)
def lid():
    """The lid as a height field: stamped rim, raised turned face, a groove and a cap at the spindle, screw wells."""
    st = 0.33; u = np.arange(0.4, 108.0, st); v = np.arange(0.4, 101.3, st); U, V = np.meshgrid(u, v, indexing='ij'); rr = np.hypot(U - 50, V - 50.8)
    ed = np.minimum(np.minimum(U - 1.4, V - 1.4), 100.2 - V); h = 0.55 * smo(ed, 0.7)
    dome = np.maximum(DOME - rr, np.minimum.reduce([U - 50, V - 14.0, 87.6 - V])); h += 0.95 * smo(dome, 1.7)
    h -= 0.42 * smo(1.0 - np.abs(rr - 14.2), 0.7); h += 0.35 * smo(9.6 - rr, 0.8); h -= 0.5 * smo(4.4 - rr, 0.6)
    h -= 0.22 * smo(0.45 - np.abs(rr - 41.0), 0.5)
    for a, b in WELLS: h -= 0.75 * smo(4.1 - np.hypot(U - a, V - b), 0.8) * (h > 0.2)
    h -= 1.4 * smo(1.0 - np.hypot(U - 21.0, V - 91.5), 0.5)          # breather hole
    n, m = U.shape; P = np.stack([XL - h, DY0 + U, V], -1).reshape(-1, 3) * MM; i = np.arange((n - 1) * (m - 1)); a = (i // (m - 1)) * m + i % (m - 1)
    me = bpy.data.meshes.new("lid"); me.from_pydata(P.tolist(), [], np.stack([a, a + m, a + m + 1, a + 1], 1).tolist()); me.polygons.foreach_set("use_smooth", np.ones(len(i), bool)); me.update()
    o = bpy.data.objects.new("lid", me); sc.collection.objects.link(o); LATE.append((me, [LID] * len(i)))
WELLS = [(7.2, 7.6), (7.2, 94.0), (84.0, 7.6), (84.0, 94.0)]
lid()
k = Kit(); XD = XL - 1.5                                            # the turned face's plane
for n, (a, b) in enumerate(WELLS): screw(k, facing(XL - 0.1, DY0 + a, b, 'x'), r=2.9, h=0.9, turn=n * 0.9 + 0.2)
screw(k, facing(XL - 1.2, SPY, SPZ, 'x'), r=3.6, h=1.0, turn=0.5)
LU0, LU1, LV0, LV1 = DY0 + 25.0, DY0 + 77.0, 13.5, 34.5
k.prism(rot_out(LU0, LU1, LV0, LV1, 1.2), XD - 0.10, XD + 0.02, 'x', PAPER, c=0.02)
put = lambda y, z: (XD - 0.112, LU0 + LU1 - y, z)
def bar(y0, y1, z0, z1): k.add([put(y0, z0), put(y1, z0), put(y1, z1), put(y0, z1)], [(0, 1, 2, 3)], LABINK)
bar(LU0 + 2, LU0 + 19, 28.4, 32.4)
for zt, a, b, h in ((32.4, 22, 49, 1.9), (29.6, 22, 41, 1.9), (25.6, 2, 49, 1.5), (23.0, 2, 38, 1.5), (20.4, 2, 45, 1.5), (17.8, 2, 30, 1.5)): strokes(k, LU0 + a, LU0 + b, zt, h, 1.3, 0.40, put, rh, LABINK)
bar(LU0 + 2, LU1 - 3, 26.6, 26.75)
k.obj("lid_parts")
MATS = [MF[n]() for n in NAMES]
for me, idx in LATE:
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update()

YAW, EL, DIST = math.radians(33), math.radians(9), 560.0             # YAW: angle between the line of sight and the row
AIM, FOCUS = Vector((0.0, -46.0, 56.0)), Vector((-13.0, -68.0, 60.0))
# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.78, 0.53), 1.15, 60, (-120, -300, 300), (6, -72, 66), sy=90, spread=44)
area("lever_glow", (1.0, 0.86, 0.68), 0.22, 60, (-60, -330, 120), (8, -145, 55), sy=60, spread=50)
area("sheen", (1.0, 0.90, 0.76), 0.13, 26, (-262, -66, 236), (-12, -36, 52), sy=70, spread=40)      # the streak across the turned lid
area("rim", (0.58, 0.77, 1.0), 0.66, 200, (300, -330, 170), (30, -60, 50), sy=120, spread=80)
area("fill", (0.60, 0.79, 1.0), 0.36, 260, (-420, -160, -120), (0, -30, 40), sy=200)
def room(right, dist, up): return Vector((math.cos(YAW), math.sin(YAW), 0)) * dist + Vector((math.sin(YAW), -math.cos(YAW), 0)) * right + Vector((0, 0, up))
def soft(name, col, rough, met, kit):                             # the room beyond: large shapes, only ever seen far out of focus
    o = kit.obj(name); LATE.pop(); o.data.materials.append(plain(name, col, rough, met))
def slab(k, r0, r1, d0, d1, z0, z1):
    v = [room(r_, d, z) for z in (z0, z1) for r_, d in ((r0, d0), (r1, d0), (r1, d1), (r0, d1))]; k.add(v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (0, 1, 2, 3)], 0)
q = Kit(); slab(q, -700, 1200, 1500, 1510, -900, 900); soft("room_wall", "#23272a", 0.7, 0.0, q)
q = Kit(); slab(q, 210, 290, 620, 700, -900, 900); soft("far_post", "#33383b", 0.5, 0.4, q)
q = Kit()
for i, (x, y, rr) in enumerate(((306, -4, 7), (320, -8, 8), (312, 10, 8), (328, 6, 7))): q.tube([(x + 3 * math.sin(i + t), y + 3 * math.cos(2 * i + t), -330 + 110 * t) for t in range(7)], rr, 0, seg=24)
soft("cable_bundle", "#33363a", 0.5, 0.0, q)
area("room_lamp", (0.86, 0.92, 1.0), 1.5, 90, (270, -120, 330), (470, 0, 20), sy=60, spread=75)      # the next rack, dimly
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.012, 0.0135, 1.0)

# ── camera: a closed ellipse, keyed on every frame ───────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 80; cam.dof.aperture_fstop = 5.6
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yw, el, di = YAW + math.radians(2.0) * math.sin(ph), EL + math.radians(1.0) * push, DIST - 22.0 * push
    loc = AIM + di * Vector((-math.cos(yw) * math.cos(el), -math.sin(yw) * math.cos(el), math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, %.2e rad; lights max |301-1| %.2e, largest step %.3f" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(a[1], b[1])), max(abs(level(l[3], 1) - level(l[3], 301)) for l in lamps), max(abs(level(l[3], f) - level(l[3], f + 1)) for l in lamps for f in range(1, 301)))); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
def set_lamps(f):
    for o, c, g, led in lamps: v = g * level(led, f); o.color = (c[0] * v, c[1] * v, c[2] * v, 1.0); o.update_tag()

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
    sc.frame_set(f); set_lamps(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
