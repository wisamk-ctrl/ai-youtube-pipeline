"""tape-library-robot, Blender Cycles: the picker of a data-centre tape library moves one tape cartridge from slot to slot.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). All motion is a pure function of the frame number (state(f)):
  frames 1..150: the jaws close on the cartridge in slot A, pull it into the picker, the picker glides three slots along its
  rail, pushes the cartridge into empty slot B, opens, backs off, comes in again; frames 151..300: the same from B to A.
  The cable chain rolls with the carriage, the belt pulleys turn with the gripper; the camera follows a little on a closed path.
Gold appears once: the pair of brass jaws.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check the motion (301 = 1, clearances, order of events) and stop.

Authored in millimetres, built in metres. The wall's front is the plane y = 0 and faces negative y; slots run along x at 30 mm,
z is up. A cartridge's own origin is the middle of its front edge, at its foot. No image textures, logos, digits or letters.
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
def own_pos(N, L):
    """The object's own frame, so that wear travels with moving parts; each object starts elsewhere in the pattern."""
    o = N.new("ShaderNodeObjectInfo"); v = N.new("ShaderNodeVectorMath"); v.operation = 'ADD'; L.new(N.new("ShaderNodeTexCoord").outputs["Object"], v.inputs[0]); L.new(o.outputs["Random"], v.inputs[1]); return v.outputs[0]
def geo(N): return N.new("ShaderNodeNewGeometry")
def dust_on(N, L, P, G, amount):
    """Dust: a fine speckle that lies on surfaces facing up, thicker in patches."""
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(G.outputs["Normal"], sp.inputs[0])
    up = rng(N, L, sp.outputs[2], 0.1, 0.9, 0.25, 1.0)
    f = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 2600.0, 1.0), 0.60, 0.74, 0.0, 1.0), rng(N, L, noise(N, L, P, 90.0, 2.0), 0.40, 0.66, 0.15, 1.0))
    return mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', f, up), amount)
def coat(name, col, rough, grain=0.000012, gscale=5000.0, dust=0.35, metal=0.0, spec=0.5, var=0.09, own=True):
    """Moulded plastic, epoxy, paint: fine grain, patchy sheen, a film of dust. own: the pattern turns with the object."""
    m, N, L, b = new_mat(name); G = geo(N); P = own_pos(N, L); b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec
    big = noise(N, L, P, 160.0, 3.0, 0.6); L.new(rng(N, L, big, 0.32, 0.70, rough - var * 0.7, rough + var), b.inputs["Roughness"])
    L.new(mix(N, L, dust_on(N, L, P, G, dust), lin(col), lin("#8d8982")), b.inputs["Base Color"])
    if grain: bump(N, L, b, noise(N, L, P, gscale, 1.0), grain, 0.5)
    return m
def metal(name, col, rough, stretch=(1, 1, 1), scale=2500.0, var=0.08, bmp=0.000004, tarnish=None, tk=0.6, dust=0.10, own=True):
    """Metal: a directional grain in sheen and height, rubbed and tarnished patches."""
    m, N, L, b = new_mat(name); G = geo(N); P = own_pos(N, L); b.inputs["Metallic"].default_value = 1.0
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
    m, N, L, b = new_mat(name); P = own_pos(N, L); n = noise(N, L, P, scale, 5.0, 0.60); f = rng(N, L, n, lo, hi, 0.0, 1.0)
    L.new(mix(N, L, f, lin(col), lin(bare)), b.inputs["Base Color"]); L.new(rng(N, L, f, 0.0, 1.0, met, 1.0), b.inputs["Metallic"]); L.new(rng(N, L, f, 0.0, 1.0, rough, 0.30), b.inputs["Roughness"]); return m
def brushed(name, col, rough, stretch, own=True, smear=0.03):
    """Clean worn metal: one even tone, fine brushing along one axis; only the sheen carries a faint, wide smear."""
    m, N, L, b = new_mat(name); P = own_pos(N, L); b.inputs["Metallic"].default_value = 1.0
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
# ── the timetable ────────────────────────────────────────────────────────────
PITCH, STEP, ROW = 30.0, 90.0, 132.0                               # slot pitch, glide (three slots), height of a row
YS, YP, OFF = -16.0, -130.0, 24.0                                  # front of a cartridge in its slot; in the picker; how far the jaws back off
def sm(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def ease(x): x = min(1.0, max(0.0, x)); return 0.5 * sm(x) + 0.5 * x * x * x * (x * (6 * x - 15) + 10)
def state(f):
    """-> picker x, gripper's front y, jaw opening 0..1, cartridge x, cartridge front y."""
    t = (f - 1) % NF; back = t >= 150; t -= 150 if back else 0; a, b = (STEP, 0.0) if back else (0.0, STEP)
    x = a + (b - a) * ease((t - 46) / 34); y = YS + (YP - YS) * (ease((t - 12) / 30) - ease((t - 84) / 30)); j = 1 - sm(t / 8) + sm((t - 117) / 8)
    g = y - OFF * (ease((t - 125) / 11) - ease((t - 139) / 11)); return x, g, j, x, y

# ── materials by name ────────────────────────────────────────────────────────
def shell_mat(name, col, dust=0.30):                               # spark-eroded moulded plastic: very fine, shallow grain
    return coat(name, col, 0.44, grain=0.000010, gscale=4200.0, dust=dust, spec=0.32, var=0.07)
def rail_mat():
    """Ground rail steel under a film of grease: dark, wet streaks drawn out along the travel."""
    m, N, L, b = new_mat("rail"); P = own_pos(N, L); b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.10, 1, 1); L.new(P, mp.inputs[0]); g = noise(N, L, mp.outputs[0], 260.0, 4.0, 0.6); fine = noise(N, L, mp.outputs[0], 5200.0, 2.0, 0.5)
    f = rng(N, L, g, 0.44, 0.60, 0.0, 1.0); L.new(mix(N, L, f, lin("#a3a4a3"), lin("#5a5043")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, f, 0.0, 1.0, 0.22, 0.34), rng(N, L, fine, 0.3, 0.7, 0.0, 0.05)), b.inputs["Roughness"]); bump(N, L, b, g, 0.00004, 0.5); return m
def alu(name, col, rough, met=1.0):
    """Bead-blasted, anodised aluminium: one even tone and a very fine grain, nothing larger."""
    m, N, L, b = new_mat(name); P = own_pos(N, L); g = noise(N, L, P, 6500.0, 1.0); b.inputs["Metallic"].default_value = met; b.inputs["Base Color"].default_value = lin(col)
    L.new(rng(N, L, g, 0.3, 0.7, rough - 0.03, rough + 0.03), b.inputs["Roughness"]); bump(N, L, b, g, 0.000003, 0.5); return m
def brass_mat(name, k, rough):
    """Brass brushed along the jaw's length (z), its face very slightly crowned so that light and dark run down it in bands; dull round the screws."""
    m, N, L, b = new_mat(name); P = N.new("ShaderNodeTexCoord").outputs["Object"]; sp = N.new("ShaderNodeSeparateXYZ"); L.new(P, sp.inputs[0]); y, z = sp.outputs[1], sp.outputs[2]; b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, 0.012); L.new(P, mp.inputs[0]); fine = noise(N, L, mp.outputs[0], 1900.0, 3.0, 0.6)
    c = N.new("ShaderNodeCombineXYZ"); L.new(y, c.inputs[1]); band = noise(N, L, c.outputs[0], 520.0, 1.0)                     # wide bands: depend on y alone
    dy = mth(N, L, 'SUBTRACT', y, 0.0188); d = None
    for zz in (0.046, 0.060):
        dz = mth(N, L, 'SUBTRACT', z, zz); q = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', dy, dy), mth(N, L, 'MULTIPLY', dz, dz))); d = q if d is None else mth(N, L, 'MINIMUM', d, q)
    dull = rng(N, L, d, 0.0030, 0.0052, 1.0, 0.0); t = mix(N, L, rng(N, L, band, 0.36, 0.64, 0.0, 1.0), [v * k for v in lin("#b08040")[:3]] + [1], [v * k for v in lin("#f0c67c")[:3]] + [1])
    t = mix(N, L, rng(N, L, fine, 0.35, 0.60, 0.35, 0.0), t, [v * k * 0.45 for v in lin("#b08040")[:3]] + [1])                        # the brushing itself
    L.new(mix(N, L, mth(N, L, 'MULTIPLY', dull, 0.6), t, lin("#7c5c30")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', mth(N, L, 'ADD', rng(N, L, fine, 0.3, 0.7, rough - 0.04, rough + 0.04), rng(N, L, band, 0.36, 0.64, 0.08, 0.0)), mth(N, L, 'MULTIPLY', dull, 0.16)), b.inputs["Roughness"])
    b.inputs["Anisotropic"].default_value = 0.65; tg = N.new("ShaderNodeCombineXYZ"); tg.inputs[2].default_value = 1.0; L.new(tg.outputs[0], b.inputs["Tangent"])
    crown = bump(N, L, b, mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', dy, dy), -1.0), 26.0, 1.0); bump(N, L, b, fine, 0.0000025, 0.5, prev=crown); return m
def grease_mat():
    m, N, L, b = new_mat("grease"); P = own_pos(N, L); b.inputs["Base Color"].default_value = lin("#0e0b08"); b.inputs["Roughness"].default_value = 0.22; bump(N, L, b, noise(N, L, P, 420.0, 3.0), 0.0004, 0.6); return m
MF = dict(SHELL=lambda: shell_mat("shell", "#0d1013"), SHELL2=lambda: shell_mat("shell_teal", "#101a1b"), LABEL=lambda: coat("label", "#1c1e20", 0.58, dust=0.08, spec=0.18), INK=lambda: plain("ink", "#050506", 0.7, spec=0.08), GEAR=lambda: alu("hub_plate", "#45484a", 0.40), HUB=lambda: coat("hub", "#0c0d0f", 0.58, dust=0.05, spec=0.14),
    HOLE=lambda: plain("hole", "#040404", 0.8, spec=0.1), DARK=lambda: plain("dark", "#050505", 0.9, spec=0.05), CASE=lambda: coat("shelf", "#0e1012", 0.46, dust=0.15, spec=0.3), CEDGE=lambda: worn("shelf_edge", "#131618", 0.42, bare="#6f6e6a", lo=0.50, hi=0.72), TAG=lambda: coat("slot_tag", "#1a1c1e", 0.5, dust=0.2, spec=0.3), FIN=lambda: coat("divider", "#1c1f22", 0.42, dust=0.15, metal=0.4),
    ANO=lambda: coat("anodised", "#121416", 0.34, grain=0.000008, gscale=5200.0, dust=0.12, metal=0.45, spec=0.5, var=0.06), AEDGE=lambda: worn("anodised_edge", "#121416", 0.30, bare="#8f8f8c", lo=0.42, hi=0.86, met=0.5, scale=42.0),
    STEEL=lambda: brushed("steel", "#989a9b", 0.30, (1, 0.012, 1)), SEDGE=lambda: brushed("steel_edge", "#c8c6c0", 0.26, (1, 0.012, 1)), BLOCK=lambda: alu("block", "#5b5e61", 0.36), RAIL=rail_mat, GREASE=grease_mat, SCREW=lambda: metal("screw", "#77777a", 0.27, scale=900.0),
    GOLD=lambda: brass_mat("brass", 1.0, 0.34), GEDGE=lambda: brass_mat("brass_edge", 0.36, 0.50), BELT=lambda: coat("belt", "#0e0e0f", 0.55, grain=0.00002, dust=0.15, spec=0.3), CHAIN=lambda: coat("chain", "#17191b", 0.38, grain=0.000015, dust=0.35, spec=0.45), WIPER=lambda: coat("wiper", "#121213", 0.45, dust=0.15),
    MOTOR=lambda: alu("laminate", "#1f2123", 0.42), CAST=lambda: alu("cast", "#4d5053", 0.38), CLEDGE=lambda: brushed("clean_edge", "#b4b4b1", 0.28, (1, 0.05, 1)), MARK=lambda: plain("belt_mark", "#3c3b38", 0.7, spec=0.1), GLASS=lambda: plain("lens_glass", "#0b1216", 0.05, spec=0.9), LENS=led_mat, WIRE=lambda: plain("wire", "#111214", 0.5, spec=0.3), FAR=lambda: plain("far_drive", "#2b3034", 0.6, spec=0.2), FARL=lambda: plain("far_lip", "#4b5054", 0.6, spec=0.2))
NAMES = list(MF)
for i, n in enumerate(NAMES): globals()[n] = i
def inst(me, name, x, y, z):
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = (x * MM, y * MM, z * MM); return o
def remade(kit, swap, name): kit.m = [swap.get(m, m) for m in kit.m]; return kit.obj(name)
def smo(d, w): t = np.clip(d / w + 0.5, 0, 1); return t * t * (3 - 2 * t)

# ── a tape cartridge: 102 x 105.4 x 21.5 mm ──────────────────────────────────
CX, CD, CH = 10.75, 102.0, 105.4; HU, HV = 54.0, 50.0              # half thickness, depth, height; hub centre
def cartridge(seed, shell):
    r = random.Random(seed); k = Kit()
    k.box(-5.4, -0.18, 0.0, CD, 0.0, CH, shell, c=0.3)
    for q in ((0, 1.7, 0, CH), (CD - 1.7, CD, 0, CH), (0.2, CD - 0.2, 0, 1.7), (0.2, CD - 0.2, CH - 1.7, CH)): k.box(-CX + 0.98, -5.2, *q, shell, c=0.05)      # side walls of the left shell
    k.box(0.18, CX, 0.0, CD, 0.0, CH, shell, c=1.0); k.box(-0.3, 0.3, 0.35, CD - 0.35, 0.35, CH - 0.35, DARK, c=0.1)
    # the hub side as a height field: h is the depth below the outer face
    st = 0.34; U, V = np.meshgrid(np.linspace(0, CD, int(CD / st)), np.linspace(0, CH, int(CH / st)), indexing='ij'); rr = np.hypot(U - HU, V - HV); an = np.arctan2(V - HV, U - HU)
    e = np.minimum(np.minimum(U, CD - U), np.minimum(V, CH - V)); h = np.where(e < 1.0, 1.0 - np.sqrt(np.clip(1 - (1 - np.clip(e, 0, 1)) ** 2, 0, 1)), 0.0)
    pan = np.minimum.reduce([U - 19.0, CD - 5.0 - U, V - 5.0, CH - 24.0 - V]); h += 0.7 * smo(pan, 0.7) * (1 - smo(31.0 - rr, 0.7))    # sunk field round the hub's boss
    h += 0.45 * smo(0.5 - np.abs(rr - 27.5), 0.4)                    # turned line on the boss
    h += 4.2 * smo(19.0 - rr, 0.6)                                 # the hub's well
    teeth = smo(np.cos(an * 36) * 0.5, 0.35) * smo(16.6 - rr, 0.4) * smo(rr - 11.4, 0.4); h -= 1.9 * teeth + 0.5 * smo(17.2 - rr, 0.4) * smo(rr - 10.8, 0.4)
    h -= 1.3 * smo(9.6 - rr, 0.5); h += 2.4 * smo(3.0 - rr, 0.4)
    nt = np.minimum.reduce([U - 2.2, 14.5 - U, V - 34.0, 72.0 - V]); h += 1.6 * smo(nt, 0.4)                                       # the notch the jaw drops into
    for i in range(7): h += 0.55 * smo(np.minimum(0.65 - np.abs(U - (4.6 + 1.9 * i)), np.minimum(V - 80.0, 100.0 - V)), 0.5)       # finger ribs
    lb = np.minimum.reduce([U - 24.0, 92.0 - U, V - 85.0, 99.5 - V]); h += 0.35 * smo(lb, 0.3)
    WE = [(24, 10), (96.0, 10), (96.0, 76), (24, 76)]
    for a, b in WE: h += 1.0 * smo(2.7 - np.hypot(U - a, V - b), 0.4)
    for g in (79.0,): h += 0.5 * smo(np.minimum(0.35 - np.abs(U - g), 5.0 - V), 0.3)
    n, m = U.shape; P = np.stack([-CX + h, U, V], -1).reshape(-1, 3); i = np.arange((n - 1) * (m - 1)); a = (i // (m - 1)) * m + i % (m - 1); q = np.stack([a, a + m, a + m + 1, a + 1], 1)
    rc = np.hypot(P[q].mean(1)[:, 1] - HU, P[q].mean(1)[:, 2] - HV); k.add(P.tolist(), q.tolist(), [GEAR if c < 9.4 else HUB if c < 18.6 else shell for c in rc], smooth=True)
    k.add([(-CX + 0.33, y, z) for y, z in ((24.6, 85.6), (91.4, 85.6), (91.4, 98.9), (24.6, 98.9))], [(0, 1, 2, 3)], LABEL)
    put = lambda y, z: (-CX + 0.31, 116.0 - y, z)
    for zt, b in ((97.2, 90.0), (93.4, 68.0), (89.6, 78.0)): strokes(k, 26.5, b, zt, 2.2, 1.9, 0.78, put, r, INK)
    for a, b in WE: screw(k, facing(-CX + 1.0, a, b, 'x'), r=2.0, h=0.7, turn=a)
    # the front edge: a sunk label in a frame
    k.box(-7.6, 7.6, -0.12, 0.3, 26.0, 99.0, LABEL, c=0.06); pf = lambda a, t: (t, -0.135, a)
    for t, b in ((5.6, 94.0), (1.4, 72.0), (-2.8, 84.0)): strokes(k, 30.0, b, t, 2.6, 2.1, 0.78, pf, r, INK)
    for i in range(5): k.box(-7.0, 7.0, -0.5, 0.3, 6.0 + 3.4 * i, 7.8 + 3.4 * i, shell, c=0.3)
    return k
carts = [cartridge(s, m).obj("cart_%d" % s) for s, m in ((1, SHELL), (2, SHELL), (3, SHELL2))]
for o in carts: o.hide_render = True
hero = inst(carts[1].data, "hero", 0, YS, 0)

# ── the wall ─────────────────────────────────────────────────────────────────
r0 = random.Random(8); I0, I1 = -15, 17; EMPTY = {(0, 0), (0, 3), (0, -1), (0, 2), (0, 9), (1, 5), (1, 6), (-1, -3), (1, -6), (0, -7), (-1, 8)}
for sh in (-2, -1, 0, 1, 2):
    for i in range(I0, I1):
        if (sh, i) in EMPTY: continue
        o = inst(carts[r0.choice([0, 0, 1, 1, 2])].data, "tape", i * PITCH + r0.uniform(-0.5, 0.5), YS + r0.uniform(-0.9, 0.9), sh * ROW); o.rotation_euler = (0, r0.uniform(-0.006, 0.006), 0)
xa, xb = (I0 - 0.5) * PITCH, (I1 - 0.5) * PITCH; k = Kit(); rs = random.Random(3)
for sh in range(-2, 4):
    z = sh * ROW
    k.box(xa, xb, -6.0, 112, z - 3.6, z - 0.3, CASE, c=0.5, edge=CEDGE); k.box(xa, xb, -6.0, -3.6, z - 22.0, z - 3.9, CASE, c=0.6, edge=CEDGE); k.box(xa, xb, -6.0, 112, z - 25.4, z - 22.2, CASE, c=0.5, edge=CEDGE)
    for i in range(I0, I1):
        x = i * PITCH; k.box(x - 15.6, x - 14.4, 1.5, 100, z - 0.4, z + 108.0, FIN, c=0.3, edge=CEDGE); k.box(x - 9, x + 9, -6.35, -5.9, z - 17.5, z - 7.5, TAG, c=0.15)
        strokes(k, x - 7.0, x + 7.0, z - 10.0, 4.6, 2.1, 0.7, lambda a, b: (a, -6.38, b), rs, LABEL)
        if i % 4 == 0: screw(k, facing(x + 15.0, -6.0, z - 12.5, 'y'), r=2.6, h=1.1, turn=x)
k.box(xa, xb, 112, 114, -300, 420, DARK, c=0.1)
k.box(xb, xb + 46, -10, 60, -400, 560, CASE, c=1.5, edge=CEDGE)
for z in range(-280, 480, 44): k.prism(rot_out(xb + 14, xb + 32, z, z + 14, 3.0), -10.05, -9.9, 'y', HOLE, c=0)
for j in range(-3, 6):                                              # beyond the post: the tape drives, one above the other
    z = j * 92.0; c = xb + 56; k.box(c, c + 190, -8, 60, z, z + 84, FAR, c=1.5, edge=FARL); k.box(c + 14, c + 134, -9, -7, z + 40, z + 66, HOLE, c=0.5, edge=FARL)
    k.box(c + 14, c + 134, -8.6, -7.9, z + 12, z + 20, FARL, c=0.2)
k.box(xb + 250, xb + 420, -40, 60, -400, 560, CASE, c=1.5); k.obj("wall")
LM = Kit(); LM.T = Matrix.Rotation(math.pi / 2, 4, 'X'); LM.lathe([(0, 4.6), (1.2, 4.4), (2.0, 3.0), (2.3, 0.6)], LENS, seg=24); lens = LM.obj("lens"); lens.hide_render = True; lamps = []
for j in range(-3, 6): o = inst(lens.data, "lamp", xb + 56 + 9, -8.2, j * 92.0 + 73); lamps.append(o); v = 0.8 if j % 3 else 0.25; o.color = (0.22 * v, 0.62 * v, 0.36 * v, 1)

# ── the track: beam, rail, belt, trough ──────────────────────────────────────
RY = -110.0; X0, X1 = -620.0, 900.0; k = Kit()
bm_ = [(-150, -46.0), (-128, -46.0), (-126, -48.5), (-94, -48.5), (-92, -46.0), (-70, -46.0), (-70, -100), (-150, -100), (-150, -80.0), (-143, -80.0), (-143, -85), (-136, -85), (-136, -63), (-143, -63), (-143, -68), (-150, -68)]
k.prism(bm_, X0, X1, 'x', ANO, c=0.6)
prof = [(-7.5, -48.5), (7.5, -48.5), (7.5, -42.5), (5.9, -40.6), (5.9, -38.6), (7.5, -36.6), (7.5, -33.6), (6.6, -32.6), (-6.6, -32.6), (-7.5, -33.6), (-7.5, -36.6), (-5.9, -38.6), (-5.9, -40.6), (-7.5, -42.5)]
rl = Kit(); rl.prism([(RY + a, z) for a, z in prof], X0, X1, 'x', RAIL, c=0.15)
for i in range(-10, 15):
    rl.at(i * 60.0 + 22, RY, -32.6); rl.lathe([(0.02, 4.7), (0.03, 4.1)], SCREW, seg=32, cap=False); rl.lathe([(0.025, 4.15), (0.026, 0.1)], HOLE, seg=32)
rl.at(); rl.obj("rail")
for z in (-94.0,): k.box(X0, X1, -206, -150, z - 2, z, ANO, c=0.4, edge=AEDGE); k.box(X0, X1, -206, -203.6, z - 2, z + 9, ANO, c=0.4, edge=AEDGE)      # trough for the cable chain
k.obj("beam")

def scratch(k, a, b, n, w=0.09):
    """A hairline scratch: a sliver of bare metal, wider in the middle, laid on a flat face with normal n."""
    a, b = Vector(a), Vector(b); t = (b - a).cross(Vector(n)).normalized() * w; m = (a + b) / 2; k.add([a, m + t, b, m - t], [(0, 1, 2, 3)], CLEDGE)

# ── the picker: carriage, deck, guides, back plate, belt drive ───────────────
PY0, PY1, PX = -186.0, -40.0, -26.0; k = Kit()
k.box(-32, 32, RY - 22, RY + 22, -42.0, -20.0, BLOCK, c=0.5, edge=CLEDGE)
for s in (-1, 1): k.box(min(s * 32, s * 37), max(s * 32, s * 37), RY - 21, RY + 21, -41.5, -21.0, WIPER, c=0.8); k.tube([(s * 38.0, RY + y, -34.0 + 0.8 * math.sin(y)) for y in (-9.5, -6, 0, 5, 9.5)], 1.5, GREASE, seg=12)
k.box(-38, 36, -170, -62, -20.0, -14.0, ANO, c=0.7, edge=AEDGE)
k.box(-38, 30, -206, -25, -14.0, -8.0, ANO, c=0.8, edge=AEDGE)
for x, y in ((-33, -160), (-33, -66), (-33, -112), (-9, -198), (22, -198)): screw(k, facing(x, y, -8.0, 'z'), r=3.0, h=2.2, turn=x + y)
k.box(-3.5, 3.5, -178, -26, -8.0, -3.6, STEEL, c=0.4, edge=SEDGE)
for s in (-1, 1): a, b = sorted((s * 9.2, s * 11.0)); k.box(a, b, -160, -27, -8.0, -0.15, WIPER, c=0.3)
k.prism([(-160, -8), (-24.5, -8), (-24.5, -1.0), (-26.5, 1.0), (-160, 1.0)], -13.2, -11.8, 'x', STEEL, c=0.25, edge=SEDGE)
# back plate with windows: four bars and a diagonal, cut from one plate
k.box(23, 27, -196, -26, -8, 10, ANO, c=0.6, edge=AEDGE); k.box(23, 27, -196, -26, 90, 112, ANO, c=0.6, edge=AEDGE); k.box(23, 27, -196, -176, 9, 91, ANO, c=0.6, edge=AEDGE); k.box(23, 27, -44, -26, 9, 91, ANO, c=0.6, edge=AEDGE); k.box(23, 27, -118, -104, 9, 91, ANO, c=0.6, edge=AEDGE)
for y in (-186, -111, -35): screw(k, facing(23, y, 101, 'x'), r=3.4, h=2.4, turn=y); screw(k, facing(23, y, 1, 'x'), r=3.0, h=2.0, turn=y * 2)
# camera head: a box, a barrel with a knurled ring and a front glass, looking at the slots
k.box(4, 23, -84, -58, 108, 132, ANO, c=1.0, edge=AEDGE); k.box(3, 24, -88, -83.8, 107, 133, CAST, c=0.45, edge=CLEDGE); scratch(k, (8.0, -88.02, 126.0), (13.5, -88.02, 128.2), (0, -1, 0)); scratch(k, (16.0, -88.02, 112.0), (18.6, -88.02, 116.5), (0, -1, 0)); scratch(k, (3.98, -78, 113.0), (3.98, -71.5, 115.4), (-1, 0, 0)); k.T = Matrix.Translation((13.5, -58, 120)) @ Matrix.Rotation(-math.pi / 2, 4, 'X')
k.lathe([(0, 9.6), (3, 9.6), (3.4, 9.0), (10, 9.0), (10.4, 10.6), (19, 10.6), (19.4, 9.8), (25, 9.8), (25.8, 9.2), (25.8, 7.6), (23.0, 7.0)], [ANO, AEDGE, ANO, AEDGE, ANO, AEDGE, ANO, AEDGE, AEDGE, DARK, DARK], seg=48, cap=False); k.lathe([(23.0, 7.2), (23.9, 5), (24.4, 0.5)], GLASS, seg=32)
for i in range(40): a = 2 * math.pi * i / 40; k.box(10.55 * math.cos(a) - 0.35, 10.55 * math.cos(a) + 0.35, 10.55 * math.sin(a) - 0.35, 10.55 * math.sin(a) + 0.35, 11.2, 18.2, ANO, c=0.12, edge=AEDGE)
k.at(); k.tube([(13, -88, 112), (13, -98, 110), (18, -108, 104), (21.5, -124, 101), (21.5, -168, 100), (21.5, -188, 84), (21.5, -192, 40), (21.5, -192, -9)], 1.7, WIRE)
for y, z in ((-130, 101), (-160, 100)): k.box(19.4, 23.2, y - 1.6, y + 1.6, z - 2.6, z + 2.6, CHAIN, c=0.4)
# belt drive along the deck
PR = 6.4; n = 40; loop = [(PX + (PR + 0.0) * math.cos(a), PY1 + PR * math.sin(a)) for a in np.linspace(0, math.pi, n)] + [(PX + PR * math.cos(a), PY0 + PR * math.sin(a)) for a in np.linspace(math.pi, 2 * math.pi, n)]
N_ = len(loop); vs = [(PX + (x - PX) * s, (PY1 if i < n else PY0) + (y - (PY1 if i < n else PY0)) * s, z) for z, s in ((-4.6, 1.0), (-4.6, 1.22), (1.4, 1.22), (1.4, 1.0)) for i, (x, y) in enumerate(loop)]
k.add(vs, [(a * N_ + i, a * N_ + (i + 1) % N_, ((a + 1) % 4) * N_ + (i + 1) % N_, ((a + 1) % 4) * N_ + i) for a in range(4) for i in range(N_)], BELT)
# the motor under the deck, a stacked-plate body between cast caps
k.box(PX - 17.5, PX + 17.5, PY0 - 17.5, PY0 + 17.5, -22.0, -14.1, CAST, c=0.9, edge=CLEDGE); k.box(PX - 17.2, PX + 17.2, PY0 - 17.2, PY0 + 17.2, -40, -22, MOTOR, c=1.2); k.box(PX - 17.5, PX + 17.5, PY0 - 17.5, PY0 + 17.5, -48, -40, CAST, c=0.9, edge=CLEDGE)
k.box(PX + 17, PX + 24, PY0 - 6, PY0 + 6, -47, -40, CHAIN, c=0.6); k.tube([(PX + 24, PY0, -43), (PX + 34, PY0, -43), (18, PY0 - 2, -34), (27, PY0, -26), (31, PY0, -26)], 2.2, WIRE)
k.box(24, 33, -202, -172, -21, -14.0, STEEL, c=0.5, edge=SEDGE); k.box(24, 32, -199, -175, -33, -20.5, CHAIN, c=0.8)                 # the chain's moving end
k.box(-30, -10, -146, -133, -43.6, -40.0, ANO, c=0.4, edge=AEDGE); k.box(-28, -12, -150, -146, -43.4, -14.5, ANO, c=0.4, edge=AEDGE)  # clamp on the long belt
picker = k.obj("picker")
BR, BS = PR * 1.22, PY1 - PY0; BL = 2 * BS + 2 * math.pi * PR           # belt: outer radius, straight run, length
def belt_at(s):
    """Place on the belt's outer face at arc length s, measured from the drive pulley up the gripper's side."""
    n, s = divmod(s, BL); q = math.pi * PR; w = 2 * math.pi * n
    if s < BS: return PX + BR, PY0 + s, w
    if s < BS + q: a = (s - BS) / PR; return PX + BR * math.cos(a), PY1 + BR * math.sin(a), w + a
    if s < 2 * BS + q: return PX - BR, PY1 - (s - BS - q), w + math.pi
    a = math.pi + (s - 2 * BS - q) / PR; return PX + BR * math.cos(a), PY0 + BR * math.sin(a), w + a
km = Kit(); km.box(-0.05, 0.05, -0.7, 0.7, -4.4, 1.2, MARK, c=0.02); mark = km.obj("belt_mark"); mark.hide_render = True          # rubbed places, unevenly spaced
marks = [(inst(mark.data, "mark_%d" % i, 0, 0, 0), s) for i, s in enumerate((12.0, 47.0, 95.0, 131.0, 178.0, 206.0, 251.0, 290.0))]
k = Kit(); k.box(X0 - 100, X1 + 100, -144.5, -135.5, -42.4, -41.4, BELT, c=0.1)
for i in range(int((X1 - X0) / 5)): k.box(X0 + 5 * i, X0 + 5 * i + 2.5, -144.4, -135.6, -43.6, -42.3, BELT, c=0.3)
xbelt = k.obj("long_belt")
def pulley():
    k = Kit(); k.lathe([(-6.0, 8.6), (-5.0, 8.6), (-4.9, 6.2), (1.6, 6.2), (1.7, 8.6), (2.7, 8.6), (3.0, 8.2), (3.0, 4.6), (7.0, 4.6), (7.4, 4.2), (7.4, 2.5)], CAST, seg=40, cap=False); k.lathe([(7.3, 2.6), (7.8, 2.3), (7.8, 0.1)], STEEL, seg=24)
    for i in range(3): a = i * 2.094; k.at(6.6 * math.cos(a), 6.6 * math.sin(a), 3.0); k.lathe([(0.02, 0.95), (0.03, 0.1)], HOLE, seg=16)
    k.at(); k.box(3.9, 4.75, -1.1, 1.1, 4.0, 6.2, HOLE, c=0.1); return k
pul = [pulley().obj("pulley_%d" % i) for i in range(2)]

# ── the gripper: slide, yoke, two fingers with brass jaws (origin: middle of the cartridge's front edge) ─────
k = Kit(); k.box(-8.6, 8.6, -45, -3.2, -6.8, 1.6, BLOCK, c=0.5, edge=SEDGE)
k.box(-12.4, 12.4, -46, -4.0, 1.7, 9.0, ANO, c=0.7, edge=AEDGE); k.box(-20.6, -12.0, -45, -34, 2.0, 7.4, ANO, c=0.6, edge=AEDGE); k.box(-21.6, -17.2, -44.4, -34.6, -5.0, 3.0, STEEL, c=0.4, edge=SEDGE)      # arm and clamp on the belt
for y in (-39.5,): screw(k, facing(-16.4, y, 7.4, 'z'), r=2.2, h=1.6, turn=y)
k.box(-10.4, 10.4, -15.0, -4.0, 8.8, 84, ANO, c=0.9, edge=AEDGE); k.box(-7, 7, -4.2, -0.55, 18, 30, WIPER, c=0.8); k.box(-7, 7, -4.2, -0.55, 66, 78, WIPER, c=0.8)       # yoke and its two rubber stops
k.box(-10.4, 10.4, -31, -14.8, 8.8, 20, ANO, c=0.8, edge=AEDGE)
k.box(-9.0, 9.0, -32, -15.0, 34, 72, CAST, c=0.6, edge=CLEDGE); k.box(-9.3, 9.3, -29, -18, 40, 66, MOTOR, c=0.4, edge=CLEDGE)
for y0, z0, y1, z1 in ((-31.0, 68.2, -26.4, 70.6), (-24.5, 36.2, -19.8, 37.3), (-30.6, 45, -29.9, 50.5)): scratch(k, (-9.02, y0, z0), (-9.02, y1, z1), (-1, 0, 0))                                            # solenoid that drives the fingers
for z in (30.5, 75.5): k.box(-14.4, 14.4, -14.6, -6.6, z - 2.2, z + 2.2, ANO, c=0.6, edge=AEDGE)                                               # ears that carry the pivot pins
for s in (-1, 1): k.at(s * 13.0, -10.6, 27.2); k.lathe([(0, 0.4), (0, 2.2), (51.4, 2.2), (52.2, 1.7), (52.2, 0.2)], SEDGE, seg=24)
k.at()
for z in (13.0, 79.5): screw(k, facing(-10.4, -9.5, z, 'x'), r=2.5, h=1.8, turn=z)
k.tube([(0, -32, 60), (0, -40, 62), (6, -46, 50), (9, -45, 26), (8, -41, 14), (8, -40, 8)], 1.6, WIRE)
grip = k.obj("gripper")
def finger(s):
    """A bent steel arm; its frame's origin is the pivot pin. s = -1 is the side that faces the lens."""
    k = Kit(); w = lambda a, b: sorted((s * a, s * b))
    out = [(-9.0, 35.5), (-9.0, 70.5), (5.0, 70.5), (9.5, 68.0), (24.0, 68.0), (24.0, 38.0), (9.5, 38.0), (5.0, 35.5)]; k.prism([(y, z) for y, z in out], *w(0.4, 3.4), 'x', STEEL, c=0.45, edge=SEDGE)
    k.prism(rot_out(-3.6, 5.6, 45.0, 61.0, 3.0), *w(3.38, 3.46), 'x', HOLE, c=0)
    k.at(0, 0, 33.6); k.lathe([(0, 2.3), (0, 3.9), (38.8, 3.9), (38.8, 2.3)], STEEL, seg=28, cap=False); k.at()
    a, b = w(-3.4 if s < 0 else -2.2, 0.6); k.prism(rot_out(14.0, 23.4, 38.6, 67.4, 1.2), a, b, 'x', GOLD, c=0.6, edge=GEDGE)
    a, b = w(0.5, 5.6 if s < 0 else 3.3); k.prism(rot_out(12.8, 24.8, 40.0, 66.0, 2.4), a, b, 'x', GOLD, c=1.5 if s < 0 else 0.8, edge=GEDGE)                                         # the jaw wraps over the arm's end
    if s < 0:                                                      # the far jaw is slim, to fit between two cartridges, and riveted from inside
        for z in (46.0, 60.0): k.T = facing(-5.6, 18.8, z, 'x'); k.lathe([(0.02, 3.1), (0.04, 0.2)], HOLE, seg=28); k.at(); screw(k, facing(-5.6, 18.8, z, 'x'), r=2.3, h=1.3, turn=z)
    return k
fing = [finger(s).obj("finger_%+d" % s) for s in (-1, 1)]; FP = (13.0, -10.6)

# ── the cable chain ──────────────────────────────────────────────────────────
LP, NL, CR, ZT, XF = 14.0, 17, 27.0, -27.0, 62.0; LC = LP * NL       # link pitch, links, bend radius, height of the upper run, fixed end
def chain_at(s, X):
    """Point and slope at arc length s from the carriage: out along +x, round the bend, back to the fixed end."""
    xs = X + 32.0; bend = (LC - math.pi * CR + xs + XF) / 2; t = bend - xs
    if s < t: return xs + s, ZT, 0.0
    if s < t + math.pi * CR: a = (s - t) / CR; return bend + CR * math.sin(a), ZT - CR + CR * math.cos(a), a
    return bend - (s - t - math.pi * CR), ZT - 2 * CR, math.pi
k = Kit()
for s in (-1, 1):
    a, b = sorted((s * 10.4, s * 12.4)); k.prism(rot_out(-8.4, 5.4, -6.4, 6.4, 3.0), a, b, 'y', CHAIN, c=0.4); a, b = sorted((s * 8.6, s * 10.3)); k.prism(rot_out(1.5, 9.2, -5.4, 5.4, 3.0), a, b, 'y', CHAIN, c=0.3)
    k.T = facing(-4.4, s * 12.4, 0, 'y') if s < 0 else Matrix.Identity(4)
    if s < 0: k.lathe([(0, 2.6), (0.5, 2.4), (0.5, 1.5), (0.1, 1.4)], CHAIN, seg=24)
    k.at()
for z in (-6.2, 4.8): k.box(-5.0, 2.6, -10.6, 10.6, z, z + 1.4, CHAIN, c=0.4)
k.box(-7.5, 7.5, -7.0, -2.6, -2.4, 2.0, WIRE, c=1.2); k.box(-7.5, 7.5, -1.4, 3.4, -2.4, 2.4, WIRE, c=1.2)
link = k.obj("link"); link.hide_render = True; links = [inst(link.data, "link_%02d" % i, 0, -187, 0) for i in range(NL)]
k = Kit(); k.box(XF - 22, XF - 3, -200, -174, -94, -73.5, CHAIN, c=0.8); k.obj("chain_foot")

MATS = [MF[n]() for n in NAMES]
for me, idx in LATE:
    for m in MATS: me.materials.append(m)
    me.polygons.foreach_set("material_index", idx); me.update()

# ── light ────────────────────────────────────────────────────────────────────
YAW, EL, DIST = math.radians(33), math.radians(10), 850.0            # YAW: angle between the line of sight and the row
AIM = Vector((4.0, -84.0, 36.5))
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.83, 0.64), 3.6, 80, (-300, -420, 400), (45, -80, 45), sy=130, spread=38)
area("rim", (0.58, 0.77, 1.0), 1.5, 260, (420, -520, 260), (60, -90, 20), sy=160, spread=80)
area("fill", (0.60, 0.79, 1.0), 0.45, 320, (-520, -300, -60), (20, -90, 30), sy=260)
area("rail_glow", (1.0, 0.84, 0.64), 0.35, 90, (-60, -430, 60), (0, -110, -40), sy=50, spread=60)
area("wall_wash", (0.66, 0.82, 1.0), 0.9, 160, (330, -260, 420), (420, 0, 20), sy=80, spread=80)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.012, 0.0135, 1.0)

# ── camera: follows the picker a little; closed path ─────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 82; cam.dof.aperture_fstop = 4.5
def slow(f):                                                       # the glide, seen by an unhurried operator: spread over 78 frames
    t = (f - 1) % NF; return STEP * (sm((t - 28) / 78) - sm((t - 178) / 78))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; X, g = state(f)[:2]; s = slow(f)
    yw, el = YAW + math.radians(1.2) * math.sin(ph), EL + math.radians(0.6) * math.cos(ph); aim = AIM + Vector((0.62 * s, -0.10 * s, 0))
    loc = aim + DIST * Vector((-math.cos(yw) * math.cos(el), -math.sin(yw) * math.cos(el), math.sin(el))); rot = (aim - loc).to_track_quat('-Z', 'Y')
    fy = sum(state(f + d)[1] for d in range(-8, 9)) / 17; fx = sum(state(f + d)[0] for d in range(-8, 9)) / 17                        # focus rides with the jaws, smoothly
    return loc * MM, rot.to_euler(), (Vector((fx - 16, fy + 14, 52)) - loc).dot(rot @ Vector((0, 0, -1))) * MM
OPEN = math.radians(7.5)
def pose(f):
    X, g, j, cx, cy = state(f); d = {picker: (X, 0, 0), xbelt: (X, 0, 0), grip: (X, g, 0), hero: (cx, cy, 0), pul[0]: (X + PX, PY0, 0), pul[1]: (X + PX, PY1, 0)}; r = {p: (0, 0, (g - YS) / 6.4) for p in pul}
    for s, o in zip((-1, 1), fing): d[o] = (X + s * FP[0], g + FP[1], 0); r[o] = (0, 0, -s * OPEN * j * (1.0 if s < 0 else 0.6))
    for o, s in marks: x, y, a = belt_at(s + g - YS); d[o] = (X + x, y, 0); r[o] = (0, 0, a)              # exactly the gripper's travel, as the pulleys turn
    for i, o in enumerate(links): x, z, a = chain_at((i + 0.5) * LP, X); d[o] = (x, -187, z); r[o] = (0, a, 0)
    return d, r
if A.loop_only:
    a, b = pose(1), pose(301); print("pose |301-1| %.1e" % max((Vector(a[q][o]) - Vector(b[q][o])).length for q in (0, 1) for o in a[q])); a, b = cam_at(1), cam_at(301); print("camera |301-1| %.1e" % (a[0] - b[0]).length)
    for f in range(1, 301):
        X, g, j, cx, cy = state(f); dep = cy > YP + 0.01
        if dep: assert min(abs(X), abs(X - STEP)) < 1e-6 or cy + CD < YS - 4, f                                                    # no glide while anything is in the wall
        if abs(state(f + 1)[4] - cy) > 1e-9: assert j < 1e-6, f                                                                    # the jaws are shut whenever the tape moves
        if j > 1e-6: assert abs(cy - YS) < 1e-6, f
        assert g + 14 < YS or min(abs(X), abs(X - STEP)) < 1e-6 or abs(g - YP) < 1e-6, f
    bd = [(LC - math.pi * CR + X + 32 + XF) / 2 for X in (0, STEP)]; print("bend at x = %.0f..%.0f, straight upper %.0f..%.0f, lower %.0f..%.0f" % (*bd, bd[0] - 32, bd[1] - STEP - 32, bd[0] - XF, bd[1] - XF))
    for nm, p in (("jaw", lambda f: (state(f)[0] - 16, state(f)[1] + 9, 52)), ("motor", lambda f: (state(f)[0] - 26, -203, -30)), ("tape foot", lambda f: (state(f)[3], state(f)[4] + 102, 0)), ("bend", lambda f: ((LC - math.pi * CR + state(f)[0] + 32 + XF) / 2 + CR, -187, -54)), ("lens", lambda f: (state(f)[0] + 13, -40, 130)), ("rail", lambda f: (state(f)[0] - 60, -110, -33))):
        q = []
        for f in range(1, 301, 5):
            l, e, _ = cam_at(f); v = e.to_matrix().transposed() @ (Vector(p(f)) * MM - l); q.append((v.x / -v.z * 82 / 36 * 2, v.y / -v.z * 82 / 36 * 2 * 16 / 9))
        print("%-10s x %.2f..%.2f  y %.2f..%.2f (frame = -1..1)" % (nm, min(a for a, b in q), max(a for a, b in q), min(b for a, b in q), max(b for a, b in q)))
    from mathutils.bvhtree import BVHTree; from mathutils import Euler
    def tree(o, loc, rot): m = Matrix.Translation(Vector(loc)) @ Euler(rot).to_matrix().to_4x4(); return BVHTree.FromPolygons([m @ (v.co / MM) for v in o.data.vertices], [tuple(p.vertices) for p in o.data.polygons])
    still = [(o.name, tree(o, o.location / MM, o.rotation_euler)) for o in bpy.data.objects if o.name == "wall" or (o.name.startswith("tape") and o.location.z == 0 and -0.07 < o.location.x < 0.19)]; hits = set()
    for f in (1, 4, 9, 14, 20, 28, 36, 42, 50, 58, 64, 72, 80, 90, 100, 108, 114, 120, 125, 130, 138, 145, 150):
        d, r = pose(f); mv = {n: tree(o, d[o], r.get(o, (0, 0, 0))) for n, o in (("picker", picker), ("gripper", grip), ("near finger", fing[0]), ("far finger", fing[1]), ("hero", hero))}
        for n, t in mv.items():
            for m, u in still + [(m, u) for m, u in mv.items() if (n, m) in (("hero", "picker"), ("hero", "gripper"), ("hero", "near finger"), ("hero", "far finger"), ("near finger", "picker"), ("far finger", "picker"))]:
                q = t.overlap(u)
                if q: hits.add((n, m.split(".")[0], f, len(q)))
        for i, p in enumerate(pul):                                  # the belt clamp against the pulleys
            if tree(p, d[p], r[p]).overlap(mv["gripper"]): hits.add(("gripper", "pulley %d" % i, f, 0))
    print("touching meshes:", sorted(hits) or "none"); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    d, r = pose(f)
    for o, v in d.items(): o.location = Vector(v) * MM; o.keyframe_insert("location", frame=f)
    for o, v in r.items(): o.rotation_euler = v; o.keyframe_insert("rotation_euler", frame=f)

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
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
