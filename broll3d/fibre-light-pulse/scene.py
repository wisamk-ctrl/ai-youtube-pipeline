"""fibre-light-pulse, Blender Cycles: one lead plugged into a network switch; a short warm light runs along it into the port.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything is a pure function of the frame number:
  - the light, twice per loop: it runs at one constant speed down the lead, through the slots of the boot, into the plug;
  - the port's status light, which answers each arrival and fades again;
  - the camera, a small closed ellipse keyed on every frame as a function of ph = 2*pi*(f-1)/300.
At frame 1 (and 301) no light is on the lead. A real jacketed fibre shows nothing: the visible light is a cheat (notes.md).

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check camera and lights at frames 1 and 301 and stop.

Authored in millimetres, built in metres. The switch's front is the plane y = 0 and faces negative y; ports run along x,
z is up. The hero port is centred on x = 0, z = 0; its plug stands out along -y. The lens looks towards -x and +y.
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
    f = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 9000.0, 1.0), 0.62, 0.76, 0.0, 1.0), rng(N, L, noise(N, L, P, 90.0, 2.0), 0.40, 0.66, 0.15, 1.0))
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
def led_mat():
    """A moulded light pipe: the object's colour sets hue and level."""
    m, N, L, b = new_mat("lens"); oi = N.new("ShaderNodeObjectInfo"); lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    k = rng(N, L, lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.35); vm = N.new("ShaderNodeVectorMath"); vm.operation = 'SCALE'
    L.new(oi.outputs["Color"], vm.inputs[0]); L.new(k, vm.inputs["Scale"]); L.new(vm.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 3.0
    b.inputs["Base Color"].default_value = (0.05, 0.052, 0.052, 1); b.inputs["Roughness"].default_value = 0.3; m.cycles.emission_sampling = 'NONE'; return m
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
# ── the hero lead: a translucent jacket through which a short light passes ──
PULSE, LAMPV = [], []                                              # nodes that hold the light's place and level
def jacket_mat():
    """Smoke-grey PVC over aramid yarn. The light sits in the core: brightest mid-width, dim at the edges, uneven where the yarn lies."""
    m, N, L, b = new_mat("jacket"); G = geo(N); P = G.outputs["Position"]
    big = noise(N, L, P, 130.0, 3.0, 0.6); L.new(rng(N, L, big, 0.32, 0.70, 0.34, 0.50), b.inputs["Roughness"])
    s = N.new("ShaderNodeAttribute"); s.attribute_name = "s"; an = N.new("ShaderNodeAttribute"); an.attribute_name = "ang"
    c = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'MULTIPLY', s.outputs["Fac"], 0.05), c.inputs[0]); L.new(mth(N, L, 'ADD', an.outputs["Fac"], mth(N, L, 'MULTIPLY', s.outputs["Fac"], 0.10)), c.inputs[1])
    yarn = noise(N, L, c.outputs[0], 5.0, 3.0, 0.6)
    col = mix(N, L, rng(N, L, yarn, 0.35, 0.65, 0.0, 1.0), lin(JACK[0]), lin(JACK[1])); col = mix(N, L, rng(N, L, big, 0.50, 0.75, 0.0, 0.45), col, lin("#4d4c49"))
    base = mix(N, L, dust_on(N, L, P, G, 0.45), col, lin("#8d8982"))
    bump(N, L, b, noise(N, L, P, 2600.0, 2.0), 0.000014, 0.5)
    p = N.new("ShaderNodeValue"); PULSE.append(p); d = mth(N, L, 'SUBTRACT', s.outputs["Fac"], p.outputs[0])                    # > 0 behind the light
    q = mth(N, L, 'DIVIDE', mth(N, L, 'MAXIMUM', d, 0.0), TAIL); r = mth(N, L, 'DIVIDE', mth(N, L, 'MINIMUM', d, 0.0), NOSE); e = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', q, q), mth(N, L, 'MULTIPLY', r, r))
    g = mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', e, -0.5))
    L.new(mix(N, L, mth(N, L, 'MULTIPLY', g, 0.88), base, lin("#4a2c08")), b.inputs["Base Color"])                                     # the room's light on the jacket must not wash the glow out
    L.new(rng(N, L, g, 0.0, 1.0, 0.42, 0.08), b.inputs["Specular IOR Level"])
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5; f = mth(N, L, 'POWER', mth(N, L, 'SUBTRACT', 1.0, lw.outputs["Facing"]), 1.9)
    k = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', g, rng(N, L, f, 0.0, 1.0, 0.06, 1.0)), rng(N, L, yarn, 0.3, 0.7, 0.62, 1.12))
    L.new(mix(N, L, mth(N, L, 'POWER', g, 0.8), lin("#c06a00"), lin("#f4a800")), b.inputs["Emission Color"]); L.new(mth(N, L, 'MULTIPLY', k, GLOW), b.inputs["Emission Strength"])
    m.cycles.emission_sampling = 'NONE'; return m
JACK = "#33383a", "#474c4c"
NOSE, TAIL, GLOW = 2.6, 5.2, 4.1                                   # mm ahead of and behind the light's middle; strength

# ── materials ────────────────────────────────────────────────────────────────
MF = dict(PANEL=lambda: coat("panel_coat", "#17191b", 0.44, grain=0.00003, gscale=2200.0, dust=0.45, spec=0.32), PEDGE=lambda: worn("panel_edge", "#17191b", 0.40, bare="#6d6c69", lo=0.50, hi=0.70),
    CAGE=lambda: metal("cage_steel", "#565757", 0.44, stretch=(1, 0.05, 1), tk=0.6, dust=0.3), DARK=lambda: plain("dark", "#040404", 0.9, spec=0.05), HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1),
    CSIDE=lambda: metal("cage_side", "#2e2f2f", 0.55, tk=0.5, dust=0.3),
    ZINC=lambda: metal("die_cast", "#83868a", 0.36, scale=1500.0, bmp=0.00001, tarnish="#55565a", tk=0.55, dust=0.45), ZEDGE=lambda: metal("die_cast_edge", "#b4b3af", 0.28, scale=1500.0, dust=0.1),
    INSERT=lambda: coat("insert", "#101112", 0.40, dust=0.3), WIRE=lambda: metal("wire", "#a5a5a2", 0.24, scale=1200.0, dust=0.15), SLEEVE=lambda: coat("sleeve", "#1c1e20", 0.5, dust=0.5),
    PLUG=lambda: coat("plug_plastic", "#22303d", 0.36, grain=0.000016, gscale=2600.0, dust=0.55, spec=0.42, var=0.15), PLEDGE=lambda: coat("plug_edge", "#36485a", 0.34, dust=0.2),
    GPLUG=lambda: coat("plug_grey", "#2a2c2d", 0.38, dust=0.4), GPEDGE=lambda: coat("plug_grey_edge", "#45484a", 0.36, dust=0.2),
    BOOT=lambda: coat("boot_rubber", "#1b1d1f", 0.50, grain=0.00002, gscale=3000.0, dust=0.55, spec=0.35), RUBBER=lambda: coat("dust_plug", "#121314", 0.55, dust=0.32), CRIMP=lambda: metal("crimp", "#8d8d8b", 0.28),
    HAIR=lambda: plain("hairline", "#44484a", 0.5), SEAM=lambda: plain("seam", "#0b0c0d", 0.75, spec=0.12), INK=lambda: plain("ink", "#6d6f6e", 0.55), JINK=lambda: plain("jacket_ink", "#26292a", 0.5), SCREW=lambda: metal("screw", "#8a8a88", 0.28, scale=900.0),
    TEAL=lambda: coat("lead_teal", "#1b3638", 0.42, dust=0.4), SLATE=lambda: coat("lead_slate", "#2b2f32", 0.42, dust=0.4), PALE=lambda: coat("lead_grey", "#484c4e", 0.42, dust=0.4), VENT=lambda: metal("vent", "#5d6163", 0.4, scale=1800.0, dust=0.6), LINT=lambda: plain("lint", "#8d887e", 0.9, spec=0.1))
NAMES = list(MF)
for i, n in enumerate(NAMES): globals()[n] = i

# ── parts ────────────────────────────────────────────────────────────────────
P0, COLS = 16.25, range(-13, 2)                                     # port pitch; the hero is column 0
ZR = 0.0, -14.2                                                    # the two rows of ports
OW, OH = 7.35, 4.85                                                # half opening
UB, UT = -24.2, 19.0; XA, XB = -13.6 * P0, 47.0
def holed(k, xs, zs, holes, y, mat):
    """A plate at y with rectangular openings: quads between all breaks, none where an opening is; the openings get walls."""
    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            cx, cz = (xs[i] + xs[i + 1]) / 2, (zs[j] + zs[j + 1]) / 2
            if any(a < cx < b and c < cz < d for a, b, c, d in holes): continue
            k.add([(xs[i], y, zs[j]), (xs[i + 1], y, zs[j]), (xs[i + 1], y, zs[j + 1]), (xs[i], y, zs[j + 1])], [(0, 1, 2, 3)], mat)
def cage(k, x, z):
    """A pressed steel cage standing 1 mm out of the panel, with sprung leaves round its mouth."""
    a, b, t = 7.1, 4.6, 0.3
    k.box(x - a, x + a, -1.0, 14, z + b - t, z + b, CAGE, c=0.08); k.box(x - a, x + a, -1.0, 14, z - b, z - b + t, INSERT, c=0.08)
    k.box(x - a, x - a + t, -1.0, 14, z - b, z + b, CSIDE, c=0.08); k.box(x + a - t, x + a, -1.0, 14, z - b, z + b, CSIDE, c=0.08)
    leaf = [(-1.05, 0.0), (-1.15, 0.16), (-0.6, 0.62), (0.0, 0.74), (0.6, 0.6), (0.6, 0.45), (0.0, 0.55), (-0.5, 0.46), (-0.95, 0.1)]
    for i in range(6):
        c = x - a + 1.35 + 2.3 * i
        for s in (1, -1): k.prism([(y, z + s * (b - 0.05 + h)) for y, h in leaf], c - 0.85, c + 0.85, 'x', CAGE if s > 0 else INSERT, c=0.0)
    k.box(x - a, x + a, 12, 13, z - b, z + b, DARK, c=0.0)
def module(k):
    """The transceiver's nose: die-cast shell, a black plug socket and a wire bail with a moulded sleeve. Its front is y = -NY."""
    k.box(-6.7, 6.7, -NY, 6, -4.15, 4.15, ZINC, c=0.35, edge=ZEDGE)
    k.box(6.62, 6.76, -NY + 3.4, -1.6, -2.6, 2.2, INSERT, c=0.04)                                       # a sunk side label
    for z0, z1, x0, x1 in ((2.75, 3.95, -3.6, 3.6), (-3.7, -2.55, -3.6, 3.6), (-2.6, 2.8, -3.6, -2.55), (-2.6, 2.8, 2.55, 3.6)): k.box(x0, x1, -NY - 0.7, -NY + 1, z0, z1, INSERT, c=0.12)
    k.box(-2.6, 2.6, -NY - 0.1, -NY + 0.2, -2.6, 2.8, HOLE, c=0.0)
    r = 0.5; w = 7.25
    for s in (-1, 1):
        k.tube([(s * w, -NY + 4.0, -1.2), (s * w, -NY + 1.0, 0.8), (s * w, -NY - 0.9, 3.4), (s * (w - 0.6), -NY - 1.5, 5.0), (s * (w - 1.7), -NY - 1.6, 5.4), (s * 4.0, -NY - 1.6, 5.4)], r, WIRE, seg=14)
        k.T = Matrix.Translation((s * 6.6, -NY + 4.0, -1.2)) @ Matrix.Rotation(s * math.pi / 2, 4, 'Y'); k.lathe([(0, 1.15), (0.9, 1.15), (1.15, 0.9)], ZEDGE, seg=24); k.T = Matrix.Identity(4)
    k.T = Matrix.Translation((-4.9, -NY - 1.6, 5.4)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'); k.lathe([(0, 0.7), (0.25, 0.95), (9.55, 0.95), (9.8, 0.7)], SLEEVE, seg=24); k.T = Matrix.Identity(4)
NY = 8.0
def rounded(P, n=3):
    """The same outline with its corners cut round (Chaikin), so moulded parts have no facets."""
    for _ in range(n): P = [q for i in range(len(P)) for a, b in ((P[i], P[(i + 1) % len(P)]),) for q in ((a[0] * .8 + b[0] * .2, a[1] * .8 + b[1] * .2), (a[0] * .2 + b[0] * .8, a[1] * .2 + b[1] * .8))]
    return P
def plug(k, pl=None, ed=None, core=True):
    """An LC plug in its socket: square housing, the sprung latch, the clip that guards it, crimp and a slotted boot. u runs out from the nose."""
    pl = PLUG if pl is None else pl; ed = PLEDGE if ed is None else ed; Y = lambda u: -NY - u
    k.box(-2.25, 2.25, Y(8.2), Y(-3), -2.25, 2.25, pl, c=0.28, edge=ed)
    for s in (-1, 1):
        for i in range(4): k.box(s * 2.25 - 0.16, s * 2.25 + 0.16, Y(6.9 - 0.95 * i), Y(6.45 - 0.95 * i), -1.35, 1.35, pl, c=0.12)     # moulded grip ribs
    lat = [(Y(-0.6), 2.0), (Y(-0.6), 2.55), (Y(1.6), 3.15), (Y(5.0), 4.15), (Y(7.4), 4.95), (Y(8.1), 5.05), (Y(8.3), 4.7), (Y(7.7), 4.25), (Y(5.2), 3.40), (Y(2.4), 2.55), (Y(1.0), 2.0)]
    k.prism(rounded(lat), -1.15, 1.15, 'x', pl, c=0.14, edge=ed)
    k.box(-2.6, 2.6, Y(13.4), Y(8.0), -2.6, 2.6, pl, c=0.35, edge=ed); k.box(-2.68, 2.68, Y(9.5), Y(8.9), -2.68, 2.68, pl, c=0.12, edge=ed)
    tr = [(Y(13.0), 2.3), (Y(13.0), 3.3), (Y(12.0), 4.7), (Y(9.6), 5.95), (Y(6.6), 6.25), (Y(6.3), 5.9), (Y(6.7), 5.45), (Y(9.2), 5.15), (Y(11.0), 4.1), (Y(11.6), 2.3)]
    k.prism(rounded(tr), -1.7, 1.7, 'x', pl, c=0.18, edge=ed)
    k.T = Matrix.Translation((0, Y(13.4), 0)) @ Matrix.Rotation(math.pi / 2, 4, 'X')                    # z now runs out along the lead
    k.lathe([(-0.2, 2.35), (1.0, 2.35), (1.15, 2.2)], CRIMP, seg=36)
    n = 9; p = 1.62
    for i in range(n):
        ro = 2.62 - 0.075 * i; a = 1.1 + p * i; w = 0.98 if i else 1.5; k.lathe([(a, 1.45), (a, ro - 0.12), (a + 0.12, ro), (a + w - 0.12, ro), (a + w, ro - 0.12), (a + w, 1.45)], BOOT, seg=40, cap=False)
        if i < n - 1:
            for s in (-1, 1):
                q = k.T.copy(); k.T = q @ Matrix.Rotation(math.pi / 2 * (i % 2), 4, 'Z'); k.box(s * 1.95 - 0.42, s * 1.95 + 0.42, -0.8, 0.8, a + w - 0.1, a + p + 0.1, BOOT, c=0.0); k.T = q
    k.lathe([(1.1 + p * n - 0.7, 1.98), (1.1 + p * n + 1.6, 1.86), (1.1 + p * n + 1.9, 1.6)], BOOT, seg=40, cap=False); k.T = Matrix.Identity(4)
BOOTEND = 13.4 + 1.1 + 1.62 * 9 + 1.9
def stopper(k):
    k.box(-6.4, 6.4, -2.6, 5, -3.9, 3.9, RUBBER, c=0.5); k.box(-3.6, 3.6, -7.0, -2.0, -0.9, 0.9, RUBBER, c=0.35)

# ── the panel ────────────────────────────────────────────────────────────────
k = Kit(); holes = [(c * P0 - OW, c * P0 + OW, z - OH, z + OH) for c in COLS for z in ZR]
xs = sorted({XA, XB} | {v for h in holes for v in h[:2]}); zs = sorted({UB, UT} | {v for h in holes for v in h[2:]})
def bezel(k):
    holed(k, xs, zs, holes, 0.0, PANEL); k.box(XA, XB, -0.05, 6, UT - 1.0, UT, SEAM, c=0.4); k.box(XA, XB, -0.05, 6, UB, UB + 1.0, SEAM, c=0.4)
    for h in holes:
        k.box(h[0] - 0.02, h[0] + 0.12, -0.10, 6, h[2], h[3], PANEL, c=0.05); k.box(h[1] - 0.12, h[1] + 0.02, -0.10, 6, h[2], h[3], PANEL, c=0.05)
        k.box(h[0], h[1], -0.10, 6, h[3] - 0.12, h[3] + 0.02, PEDGE, c=0.05); k.box(h[0], h[1], -0.10, 6, h[2] - 0.02, h[2] + 0.12, PEDGE, c=0.05)
    for c in COLS:
        for z in ZR: cage(k, c * P0, z)
    for c in COLS:
        k.box(c * P0 - 6.9, c * P0 + 6.9, -0.03, 0.02, 13.2, 13.35, INK, c=0.0)
    for x, z in ((38.0, 12.0), (38.0, -17.5)): screw(k, facing(x, 0, z, 'y'), r=3.4, h=1.7, turn=x + z)
    k.box(XB, XB + 3, -1.2, 40, UB - 60, UT + 60, PANEL, c=0.4, edge=PEDGE)
bezel(k); k.box(XA, XB, 13, 16, UB, UT, DARK, c=0.0); panel = k.obj("switch_front")
k = Kit(); rs = random.Random(31)                                   # hairline scratches on the panel and on the plug's near side
def hair(put, a, b, l, t, w): d = (math.cos(t) * l, math.sin(t) * l); n = (-math.sin(t) * w, math.cos(t) * w); k.add([put(a, b), put(a + d[0] / 2 + n[0], b + d[1] / 2 + n[1]), put(a + d[0], b + d[1]), put(a + d[0] / 2 - n[0], b + d[1] / 2 - n[1])], [(0, 1, 2, 3)], HAIR)
for _ in range(9): hair(lambda x, z: (x, -0.02, z), rs.uniform(-22, 34), rs.uniform(6.4, 17), rs.uniform(1.2, 4.5), rs.gauss(0.15, 0.22), 0.022)
for _ in range(5): hair(lambda y, z: (2.262, y, z), rs.uniform(-15.5, -11), rs.uniform(-1.9, 1.7), rs.uniform(0.8, 2.2), rs.gauss(0.3, 0.5), 0.022)
for _ in range(5): hair(lambda y, z: (2.612, y, z), rs.uniform(-20.9, -18.2), rs.uniform(-2.1, 1.7), rs.uniform(0.6, 1.4), rs.gauss(0.8, 0.5), 0.022)
k.obj("scratches")
def inst(me, name, x, y, z, rx=0.0, rz=0.0):
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = (x * MM, y * MM, z * MM); o.rotation_euler = (rx, 0, rz); return o
inst(panel.data, "switch_below", 0, 0, -44.45)
k = Kit()                                                          # the unit above: a server's vented front
k.box(XA, XB, -2.0, 20, UT + 0.8, UT + 4.6, PANEL, c=0.4, edge=PEDGE); k.box(XA, XB, 3.0, 5, UT + 4, UT + 70, DARK, c=0.0)
hx = 5.6
for i in range(int((XB - XA) / hx)):
    for j in range(9):
        x, z = XA + 3 + hx * (i + 0.5 * (j % 2)), UT + 9.0 + 4.9 * j; n = 6; vs = []
        for rr, yy in ((3.24, -1.0), (2.55, -1.0), (2.45, 1.2)): vs += [(x + rr * math.cos(math.radians(60 * q + 30)), yy, z + rr * math.sin(math.radians(60 * q + 30))) for q in range(6)]
        k.add(vs, [(l * 6 + q, l * 6 + (q + 1) % 6, l * 6 + 6 + (q + 1) % 6, l * 6 + 6 + q) for l in range(2) for q in range(6)], VENT)
k.obj("vented_front")

# ── modules, plugs, leads ────────────────────────────────────────────────────
k = Kit(); module(k); mod = k.obj("module"); k = Kit(); plug(k); plg = k.obj("plug"); k = Kit(); plug(k, GPLUG, GPEDGE); gpl = k.obj("plug_grey"); k = Kit(); stopper(k); stp = k.obj("stopper")
r1 = random.Random(21); used = {}; FILL = {(-2, 0), (-3, 1), (-4, 0), (-5, 0), (-5, 1), (-6, 0), (-7, 1), (-8, 0), (-8, 1), (-9, 0), (-10, 0), (-10, 1), (-11, 0), (-12, 1), (-13, 0)}
inst(mod.data, "hero_module", 0, 0, 0); inst(plg.data, "hero_plug", 0, 0, 0)
def curve(pts, step=0.4):
    P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]; n = max(4, int((c - b).length / step))
        for q in range(n): t = q / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
    C.append(P[-2]); return C
RC = 1.5
PATH = [(0, -NY - 10, 0), (0, -NY - 22, 0), (0, -NY - BOOTEND, -0.05), (0.3, -52, -0.9), (0.6, -66, -3.6), (0.2, -80, -8.2), (-0.8, -94, -14.5), (-2.5, -110, -23.5), (-5, -128, -36), (-8, -150, -54)]
CL = curve(PATH); SL = [0.0]
for a, b in zip(CL, CL[1:]): SL.append(SL[-1] + (b - a).length)
def at_s(s):
    s = min(max(s, 0.0), SL[-1] - 1e-6); i = max(0, next(j for j, v in enumerate(SL) if v > s) - 1); return CL[i].lerp(CL[i + 1], (s - SL[i]) / (SL[i + 1] - SL[i])), (CL[i + 1] - CL[i]).normalized()
def frame_at(t): sd = t.cross(Vector((0, 0, 1))).normalized(); return (sd if sd.x > 0 else -sd), Vector((0, 0, 1)) - t * t.z
def hero_lead():
    seg = 40; vs, fs, ss, aa = [], [], [], []
    for i, p in enumerate(CL):
        t = (CL[min(i + 1, len(CL) - 1)] - CL[max(i - 1, 0)]).normalized(); sd, up = frame_at(t); up.normalize()
        for q in range(seg + 1): a = 2 * math.pi * q / seg - math.pi; vs.append((p + (sd * math.cos(a) + up * math.sin(a)) * RC) * MM); ss.append(SL[i]); aa.append(a)
    w = seg + 1
    for i in range(len(CL) - 1):
        for q in range(seg): fs.append((i * w + q, i * w + q + 1, i * w + w + q + 1, i * w + w + q))
    me = bpy.data.meshes.new("hero_lead"); me.from_pydata(vs, [], fs); me.polygons.foreach_set("use_smooth", np.ones(len(fs), bool)); me.update()
    for n, v in (("s", ss), ("ang", aa)): at = me.attributes.new(n, 'FLOAT', 'POINT'); at.data.foreach_set("value", v)
    o = bpy.data.objects.new("hero_lead", me); sc.collection.objects.link(o); me.materials.append(jacket_mat()); return o
hero_lead()
k = Kit(); rp = random.Random(12)                                   # the maker's line along the jacket: strokes and dots only
s = 47.0
while s < 112:
    if (s - 47) % 34 < 21 and rp.random() > 0.17:
        full = rp.random() > 0.22; p, t = at_s(s); sd, up = frame_at(t); up.normalize(); A0 = 0.18; n = 4 if full else 1; dh = 0.8 / RC / 4
        vs = []
        for j in range(n + 1): a = A0 + dh * j; o = p + (sd * math.cos(a) + up * math.sin(a)) * (RC + 0.012); vs += [o - t * 0.13, o + t * 0.13]
        k.add(vs, [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(n)], JINK)
    s += 0.8
k.obj("jacket_marks")
inst(stp.data, "stopper", P0, 0, 0); inst(stp.data, "stopper", P0, 0, ZR[1])
k = Kit(); LEADS = [TEAL, SLATE, PALE, SLATE, TEAL, SLATE]
def lead(k, x, z, r, mat, dz=0.0):
    y0 = -NY - BOOTEND + 6; j = lambda a: r.uniform(-a, a); sw = r.uniform(18, 46); dp = r.uniform(14, 24)
    k.tube([(x, -NY - 16, z), (x, y0, z), (x - 0.5, y0 - 9, z - 1.0 + j(.4)), (x - 3 + j(1.5), y0 - dp, z - 7 + j(2)), (x - 8 + j(3), y0 - dp - 5 + j(2), z - 22 + j(3)), (x - sw * 0.6, y0 - dp + 1 + j(4), z - 46), (x - sw, y0 - dp + 8 + j(5), z - 84), (x - sw * 1.2, y0 - dp + 10, z - 130)], 1.25, mat, seg=20)
for c in COLS:
    for n, z in enumerate(ZR + (ZR[0] - 44.45, ZR[1] - 44.45)):
        if (c, n) == (0, 0) or c > 0: continue
        full = (c, n) in FILL if n < 2 else r1.random() < 0.6; x = c * P0
        if full: inst(mod.data, "module", x, 0, z); inst((plg if (c * 3 + n) % 5 == 0 or c == -2 else gpl).data, "plug", x, 0, z, rz=r1.uniform(-0.012, 0.012)); lead(k, x, z, r1, r1.choice(LEADS)); used[c, n] = 1
        elif r1.random() < 0.5: inst(stp.data, "stopper", x, 0, z)
k.obj("leads")
for o in (mod, plg, gpl, stp): o.hide_render = True
MATS = [MF[n]() for n in NAMES]
for me, idx in LATE:
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update()

# ── the light's timetable ────────────────────────────────────────────────────
def sm(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
S0, SEND, T0, RUN, EVERY = 88.0, -14.0, 8, 90, 150                 # where the light starts (outside the frame) and ends (inside the plug); first start, frames on the way
def place(f): t = ((f - 1 - T0) % EVERY) / RUN; return S0 + (SEND - S0) * t if t < 1 else 1e4
ARRIVE = T0 + RUN * (S0 - 6.0) / (S0 - SEND)                         # the light reaches the plug's housing
def answer(f):
    t = (f - 1 - ARRIVE - 3) % EVERY; return sm(t / 5) if t < 5 else 1.0 if t < 27 else 1 - sm((t - 27) / 14)

# ── light ────────────────────────────────────────────────────────────────────
YAW, EL, DIST = math.radians(31), math.radians(15), 186.0            # YAW: angle between the line of sight and the panel
AIM, FOCUS = Vector((0.0, -34.0, -1.0)), Vector((1.5, -29.5, 0.8))
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.86, 0.70), 0.24, 60, (110, -190, 190), (0, -26, 0), sy=80, spread=50)
area("rim", (0.62, 0.79, 1.0), 0.20, 120, (-190, -210, 150), (-10, -30, 0), sy=80, spread=70)
area("fill", (0.62, 0.79, 1.0), 0.05, 200, (240, -120, -60), (0, -30, 0), sy=140)
area("far", (0.80, 0.89, 1.0), 0.19, 90, (-60, -260, 130), (-135, -30, -30), sy=60, spread=40)
spill = []
for i in range(2):                                                 # the little light the pulse sheds on what is near it
    l = bpy.data.lights.new("spill", 'POINT'); l.color = lin("#f0a02c")[:3]; l.shadow_soft_size = 2.3 * MM; o = bpy.data.objects.new("spill", l); sc.collection.objects.link(o)
    o.visible_camera = o.visible_glossy = False; spill.append(o)
K = Kit(); K.T = Matrix.Rotation(math.pi / 2, 4, 'X'); K.lathe([(-0.2, 1.05), (0.12, 1.05), (0.26, 0.9), (0.32, 0.4)], 0, seg=24); lens = K.obj("lens"); LATE.pop(); lm = led_mat(); lb = lm.node_tree.nodes["Principled BSDF"]; lb.inputs["Base Color"].default_value = (0.03, 0.032, 0.032, 1); lb.inputs["Roughness"].default_value = 0.6; lb.inputs["Specular IOR Level"].default_value = 0.2; lens.data.materials.append(lm); lens.hide_render = True
hero_lamp = inst(lens.data, "hero_lamp", -4.6, 0, 9.9); lamps = [(hero_lamp, None)]
rl = random.Random(8)
for u in (0, -44.45):
    for c in COLS:
        for n, dx in ((0, -4.6), (1, 4.6)):
            if u == 0 and c == 0 and n == 0: continue
            on = (c, n) in used and rl.random() < 0.45 and c < -2 if u == 0 else rl.random() < 0.3 and c < -1
            lamps.append((inst(lens.data, "lamp", c * P0 + dx, 0, 9.9 + u), 0.30 if on else 0.0))
GREEN = (0.34, 0.66, 0.48)
def set_lights(f):
    p = place(f)
    for n in PULSE: n.outputs[0].default_value = p
    for i, o in enumerate(spill):
        s = p + (-1.0, 3.5)[i]; q = sm((S0 - s) / 12) * sm((s - 13.0) / 14.0) if p < 1e3 else 0.0
        o.location = at_s(s)[0] * MM; o.data.energy = SPILL * (1.3, 1.1)[i] * max(q, 1e-5)  # never off: a light that leaves the scene reshuffles the noise of the whole picture
    a = answer(f)
    for o, v in lamps: v = 0.02 + 0.68 * a if v is None else v; o.color = tuple(g * v for g in GREEN) + (1.0,); o.update_tag()
SPILL = 0.0016
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.012, 0.0135, 1.0)

# ── camera: a closed ellipse, keyed on every frame ───────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 85; cam.dof.aperture_fstop = 9.0
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yw, el, di = YAW + math.radians(2.3) * math.sin(ph), EL + math.radians(1.0) * push, DIST - 11.0 * push
    loc = AIM + di * Vector((math.cos(yw) * math.cos(el), -math.sin(yw) * math.cos(el), math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, %.2e rad" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(a[1], b[1]))), "| light at 1, 301:", place(1), place(301), "| answer:", answer(1), answer(301), "| arrives at frame %.1f" % (ARRIVE + 1), "| mm per frame %.2f" % ((S0 - SEND) / RUN)); raise SystemExit
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 4.0; cy.sample_clamp_direct = 12.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.045; cy.adaptive_min_samples = 0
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
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); set_lights(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
