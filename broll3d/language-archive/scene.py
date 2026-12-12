"""language-archive: a vast archive hall of tall dark shelving, path-traced in Blender Cycles. Built from nothing.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s). Seamless loop:
  * everything static repeats every TRAVEL = PERIOD x SW = 3.6 m along the aisle (shelf sections are instanced
    prototypes, floor / ceiling / ladders / lamps are one instanced "bay"); procedural textures live in object space,
    so they repeat with the instances;
  * the camera dollies exactly TRAVEL from frame 1 to frame 301 (keyed every frame from math on the frame number,
    linear, so motion blur at the loop point matches); the gold point travels with the camera;
  * the cyan pulses are a function of world Y and t: period LP = 10.8 m, moving 14.4 m per loop, so
    TRAVEL - 14.4 = -LP and frame 301 == frame 1.
Haze is a mist pass mixed toward indigo in the compositor; the gold point has a soft glow shell, no volumes.
--preview : 640x360, 12 samples (look-dev). Run every render through the shared lock:
  flock /home/user/broll3d/cycles.lock python3 scene.py ...
Colour is light: warm brass pendants, under-shelf strip fixtures (dim warm, cyan pulses), a gold point far down the
aisle, violet-indigo haze. Surfaces are walnut, oak, leather and cloth bindings, paper, kraft, card and brass.
"""
import argparse, math, os, random, time
import bpy, bmesh
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
A = ap.parse_args()
if A.preview: A.res, A.samples = "640x360", 12
W, H = (int(v) for v in A.res.split("x"))

FPS, NF = 30, 300
SW = 0.9; PERIOD = 4; TRAVEL = SW * PERIOD          # shelf section width, sections per repeat, dolly per loop
AH = 1.2                                            # aisle half width (shelf front faces at x = +-AH)
DEP = 0.44                                          # shelf depth
PITCH = 0.40; NL = 15; PLINTH = 0.12; BT = 0.028    # shelf pitch, levels, plinth height, board thickness
TOPZ = PLINTH + NL * PITCH                          # top board bottom
LP, PULSE_TRAVEL = 10.8, 14.4                       # pulse spacing per row and distance per loop
I0, I1 = -6, 104                                    # section index range (y = i * SW)
J0, J1 = I0 // PERIOD - 1, I1 // PERIOD + 1         # bay index range
GOLD_AHEAD = 36.0
STRIP_I1 = 72                                       # strips beyond ~65 m are lost in the mist: not built (speed)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

def nodes(m):
    nt = m.node_tree; return nt, nt.nodes, nt.links, nt.nodes["Principled BSDF"]

def noise(N, L, scale, detail=6, rough=0.6, vec=None, dim='3D'):
    nz = N.new("ShaderNodeTexNoise"); nz.noise_dimensions = dim; nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail; nz.inputs["Roughness"].default_value = rough
    if vec is None:
        tc = N.new("ShaderNodeTexCoord"); vec = tc.outputs["Object"]
    L.new(vec, nz.inputs["Vector"]); return nz.outputs[0]

def mrange(N, L, src, a, b, c, d, smooth=False):
    r = N.new("ShaderNodeMapRange"); r.inputs[1].default_value = a; r.inputs[2].default_value = b
    r.inputs[3].default_value = c; r.inputs[4].default_value = d
    if smooth: r.interpolation_type = 'SMOOTHSTEP'
    L.new(src, r.inputs[0]); return r.outputs[0]

def mix(N, L, fac, a, b):
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'
    for i, v in ((6, a), (7, b)):
        if isinstance(v, (list, tuple)): mx.inputs[i].default_value = v
        else: L.new(v, mx.inputs[i])
    if isinstance(fac, float): mx.inputs[0].default_value = fac
    else: L.new(fac, mx.inputs[0])
    return mx.outputs[2]

def math_(N, L, op, a, b=None):
    n = N.new("ShaderNodeMath"); n.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): n.inputs[i].default_value = v
        else: L.new(v, n.inputs[i])
    return n.outputs[0]

def bump(N, L, b, height, strength, dist):
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength; bp.inputs["Distance"].default_value = dist
    L.new(height, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])

def attr(N, name, kind='Color'):
    a = N.new("ShaderNodeAttribute"); a.attribute_name = name; return a.outputs[kind]

# ---------------- materials ----------------
def walnut(name, c1="#1b120c", c2="#3a2617", rough=(0.38, 0.6)):
    """dark stained walnut: noise-distorted grain bands along the object's long axes, satin varnish"""
    m = mat(name, c1, 0.5, coat=0.04); nt, N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (6.0, 1.0, 0.25)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'; wv.inputs["Scale"].default_value = 3.0
    wv.inputs["Distortion"].default_value = 7.0; wv.inputs["Detail"].default_value = 2.0; L.new(mp.outputs[0], wv.inputs["Vector"])
    n1 = noise(N, L, 30.0, 3, 0.6)
    g = math_(N, L, 'MULTIPLY', wv.outputs["Fac"], n1)
    col = mix(N, L, mrange(N, L, g, 0.1, 0.55, 0.0, 1.0), lin(c1), lin(c2))
    L.new(col, b.inputs["Base Color"])
    L.new(mrange(N, L, noise(N, L, 9.0, 2, 0.6), 0.3, 0.7, rough[0], rough[1]), b.inputs["Roughness"])
    return m

def book_mat():
    """leather / bookcloth: per-book colour from the face attribute 'col', mottling, scuffed roughness, grain bump"""
    m = mat("book", "#4a2a20", 0.6); nt, N, L, b = nodes(m)
    base = attr(N, "col"); rnd = attr(N, "rnd", 'Fac')
    mot = noise(N, L, 55.0, 3, 0.65)
    dark = mix(N, L, 0.55, base, [0, 0, 0, 1])
    lite = mix(N, L, 0.25, base, lin("#cdbb98"))
    c = mix(N, L, mrange(N, L, mot, 0.3, 0.7, 0.0, 1.0), dark, base)
    sc_ = noise(N, L, 140.0, 2, 0.7)                                          # scuffs that catch light
    c = mix(N, L, mrange(N, L, sc_, 0.62, 0.75, 0.0, 0.6), c, lite)
    L.new(c, b.inputs["Base Color"])
    r = mrange(N, L, mot, 0.3, 0.7, 0.42, 0.78); r = math_(N, L, 'ADD', r, math_(N, L, 'MULTIPLY', rnd, 0.12))
    L.new(r, b.inputs["Roughness"]); b.inputs["Sheen Weight"].default_value = 0.25
    return m

def page_mat(name, axis):
    """page block: cream with fine page lines (wave bands along the stacking axis), yellowed, slightly dirty"""
    m = mat(name, "#d6c9a8", 0.75); nt, N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord")
    wv = N.new("ShaderNodeTexWave"); wv.bands_direction = axis; wv.inputs["Scale"].default_value = 260.0
    wv.inputs["Distortion"].default_value = 2.0; wv.inputs["Detail"].default_value = 0.0; L.new(tc.outputs["Object"], wv.inputs["Vector"])
    dirt = noise(N, L, 18.0, 2, 0.6)
    c = mix(N, L, mrange(N, L, dirt, 0.35, 0.75, 0.0, 0.7), lin("#ddd0b0"), lin("#9a8461"))
    c = mix(N, L, mrange(N, L, wv.outputs["Fac"], 0.0, 0.5, 0.35, 0.0), c, lin("#6e5c44"))
    L.new(c, b.inputs["Base Color"])
    return m

def card_mat(name, col, rough=0.8, wrinkle=0.15):
    m = mat(name, col, rough); nt, N, L, b = nodes(m)
    var = attr(N, "col"); n1 = noise(N, L, 25.0, 2, 0.6)
    c = mix(N, L, mrange(N, L, n1, 0.3, 0.7, 0.0, 0.5), var, mix(N, L, 0.6, var, [0, 0, 0, 1]))
    L.new(c, b.inputs["Base Color"])
    return m

def brass(name, rough=0.28):
    m = mat(name, "#b28f57", rough, 1.0); nt, N, L, b = nodes(m)
    n1 = noise(N, L, 12.0, 2, 0.6)
    t = mrange(N, L, n1, 0.45, 0.7, 0.0, 1.0)
    L.new(mix(N, L, t, lin("#c09a5e"), lin("#6f5530")), b.inputs["Base Color"])
    L.new(mrange(N, L, n1, 0.45, 0.7, rough, rough + 0.3), b.inputs["Roughness"])
    b.inputs["Anisotropic"].default_value = 0.5
    return m

def floor_mat():
    """oiled oak planks: per-plank tone from 'col', long grain, wax-worn roughness"""
    m = mat("oak", "#4a3424", 0.35, coat=0.25); nt, N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (14.0, 0.6, 14.0)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'; wv.inputs["Scale"].default_value = 1.6
    wv.inputs["Distortion"].default_value = 9.0; wv.inputs["Detail"].default_value = 2.0; L.new(mp.outputs[0], wv.inputs["Vector"])
    base = attr(N, "col")
    c = mix(N, L, mrange(N, L, wv.outputs["Fac"], 0.2, 0.8, 0.0, 0.55), base, mix(N, L, 0.5, base, [0, 0, 0, 1]))
    L.new(c, b.inputs["Base Color"])
    wear = noise(N, L, 1.6, 2, 0.6)
    L.new(mrange(N, L, wear, 0.35, 0.7, 0.22, 0.55), b.inputs["Roughness"])
    return m

def strip_mat():
    """diffuser of the under-shelf LED channels: dim warm white always, plus cyan pulses that run along each row
    toward the far end of the hall. Pulse = f(world Y, t), period LP, gated per row by a hash of (level, side)."""
    m = bpy.data.materials.new("strip"); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links
    N.remove(N["Principled BSDF"])
    geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Position"], sep.inputs[0])
    lvl = math_(N, L, 'ROUND', math_(N, L, 'DIVIDE', sep.outputs[2], PITCH))
    side = math_(N, L, 'SIGN', sep.outputs[0])
    cx = N.new("ShaderNodeCombineXYZ"); L.new(lvl, cx.inputs[0]); L.new(math_(N, L, 'MULTIPLY', side, 7.3), cx.inputs[1])
    cx.inputs[2].default_value = 0.37
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '3D'; L.new(cx.outputs[0], wn.inputs["Vector"])
    spc = N.new("ShaderNodeSeparateColor"); L.new(wn.outputs["Color"], spc.inputs[0])
    tv = N.new("ShaderNodeValue"); tv.name = "TIME"; tv.outputs[0].default_value = 0.0
    shift = math_(N, L, 'MULTIPLY', tv.outputs[0], PULSE_TRAVEL)
    u = math_(N, L, 'ADD', math_(N, L, 'DIVIDE', math_(N, L, 'SUBTRACT', sep.outputs[1], shift), LP), spc.outputs[0])
    d = math_(N, L, 'SUBTRACT', math_(N, L, 'FRACT', u), 0.5)          # >0 ahead of the head, <0 the tail
    front = mrange(N, L, d, 0.0, 0.03, 1.0, 0.0, smooth=True)
    back = mrange(N, L, d, -0.24, 0.0, 0.0, 1.0, smooth=True)
    p = math_(N, L, 'MULTIPLY', front, back); p = math_(N, L, 'POWER', p, 1.6)
    gate = math_(N, L, 'GREATER_THAN', spc.outputs[1], 0.45)
    amp = mrange(N, L, spc.outputs[2], 0.0, 1.0, 0.6, 1.0)
    p = math_(N, L, 'MULTIPLY', math_(N, L, 'MULTIPLY', p, gate), amp)
    # fade out with distance from the camera before the strips end (they stop at STRIP_I1 for speed), so the
    # hard end never shows and the image stays exactly periodic (pure emission, no transparency: cheap shadows)
    cd = N.new("ShaderNodeCameraData"); fade = mrange(N, L, cd.outputs["View Distance"], 44.0, 58.0, 1.0, 0.0, smooth=True)
    e1 = N.new("ShaderNodeEmission"); e1.inputs["Color"].default_value = (1.0, 0.70, 0.42, 1)
    L.new(math_(N, L, 'MULTIPLY', fade, STRIP_BASE), e1.inputs["Strength"])
    e2 = N.new("ShaderNodeEmission"); e2.inputs["Color"].default_value = lin("#22D3EE")
    L.new(math_(N, L, 'MULTIPLY', math_(N, L, 'MULTIPLY', p, STRIP_PEAK), fade), e2.inputs["Strength"])
    ad = N.new("ShaderNodeAddShader"); L.new(e1.outputs[0], ad.inputs[0]); L.new(e2.outputs[0], ad.inputs[1])
    L.new(ad.outputs[0], N["Material Output"].inputs["Surface"])
    return m, tv

STRIP_BASE, STRIP_PEAK = 1.2, 34.0
M = dict(
    wood=walnut("walnut"), book=book_mat(), pages=page_mat("pages", 'Y'), paper=page_mat("paper", 'Z'),
    gilt=mat("gilt", "#5e4a2c", 0.5, 0.6), kraft=card_mat("kraft", "#8a6a48", 0.85, 0.3),
    card=card_mat("card", "#8f8676", 0.8, 0.1), string=mat("string", "#6b5a43", 0.9),
    hole=mat("hole", "#050404", 0.9), alu=mat("alu", "#8c8c90", 0.4, 1.0),
)
M_STRIP, TIME = strip_mat()
SMATS = ["wood", "book", "pages", "paper", "gilt", "kraft", "card", "string", "hole", "alu"]
SI = {k: i for i, k in enumerate(SMATS)}

# ---------------- mesh builder: boxes (optionally transformed) with per-face material, colour and random ----------------
class MB:
    def __init__(s): s.v, s.f, s.mi, s.col, s.rnd = [], [], [], [], []
    def box(s, x0, x1, y0, y1, z0, z1, m=0, col=(1, 1, 1, 1), rnd=0.0, T=None, mats=None):
        """mats: optional per-face material overrides (-z, +z, -y, +y, ... ) as dict face_index -> material"""
        o = len(s.v)
        vs = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        if T is not None: vs = [tuple(T @ Vector(p)) for p in vs]
        s.v += vs
        for k, f in enumerate([(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]):
            s.f.append(tuple(o + i for i in f)); s.mi.append(mats.get(k, m) if mats else m); s.col.append(col); s.rnd.append(rnd)
    def cyl(s, p0, p1, r0, r1=None, seg=12, m=0, cap=True, col=(1, 1, 1, 1)):
        r1 = r0 if r1 is None else r1
        p0, p1 = Vector(p0), Vector(p1); ax = (p1 - p0).normalized()
        a = Vector((1, 0, 0)) if abs(ax.x) < 0.9 else Vector((0, 1, 0)); u = ax.cross(a).normalized(); v = ax.cross(u)
        o = len(s.v)
        for p, r in ((p0, r0), (p1, r1)):
            for k in range(seg):
                t = 2 * math.pi * k / seg; s.v.append(tuple(p + r * (math.cos(t) * u + math.sin(t) * v)))
        for k in range(seg):
            k2 = (k + 1) % seg; s.f.append((o + k, o + k2, o + seg + k2, o + seg + k)); s.mi.append(m); s.col.append(col); s.rnd.append(0)
        if cap:
            for base in (0, seg):
                s.f.append(tuple(o + base + k for k in range(seg))); s.mi.append(m); s.col.append(col); s.rnd.append(0)
    def obj(s, name, mats, coll=None, bevel=0.0, smooth=False):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        for m in mats: me.materials.append(m)
        for p, i in zip(me.polygons, s.mi): p.material_index = i
        ca = me.attributes.new("col", 'FLOAT_COLOR', 'FACE'); ca.data.foreach_set("color", [c for col in s.col for c in col])
        ra = me.attributes.new("rnd", 'FLOAT', 'FACE'); ra.data.foreach_set("value", s.rnd)
        o = bpy.data.objects.new(name, me)
        (coll or sc.collection).objects.link(o)
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 1; md.limit_method = 'ANGLE'; md.harden_normals = True
        if bevel or smooth:
            for p in me.polygons: p.use_smooth = True
        return o

def instance(coll, loc, rot=(0, 0, 0)):
    e = bpy.data.objects.new("i", None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = rot; sc.collection.objects.link(e); return e

# ---------------- shelf section prototypes ----------------
# local frame: Y = along the aisle (section spans -SW/2..SW/2), X = -depth (front face at X=0, back at X=-DEP), Z up.
BOOKCOLS = ["#5a2620", "#3d2a1e", "#8a6a45", "#1f2a44", "#161412", "#c2b289", "#4a4630", "#47505e", "#4a1f24",
            "#7a4b3f", "#2b1d16", "#6b4a2b", "#26303f", "#9b8a66", "#3a2f3d"]
def jitter(c, r, k=0.12):
    cl = lin(c); f = 1 + r.uniform(-k, k); return tuple(min(1, x * f * r.uniform(0.94, 1.06)) for x in cl[:3]) + (1.0,)

def make_section(seed):
    r = random.Random(seed); mb = MB(); hw = SW / 2
    B = lambda k, *a, **kw: mb.box(*a, m=SI[k], **kw)
    # carcass: upright (shared with the neighbour), plinth, back, boards with front lips, cornice
    B("wood", -DEP, 0.012, -hw, -hw + 0.04, 0, TOPZ + 0.25)
    B("wood", -DEP, -0.025, -hw, hw, 0, PLINTH)
    B("wood", -DEP - 0.02, -DEP, -hw, hw, PLINTH, TOPZ)
    for k in range(NL + 1):
        z = PLINTH + k * PITCH
        B("wood", -DEP, -0.02, -hw + 0.04, hw, z, z + BT)
        B("wood", -0.02, 0.0, -hw + 0.04, hw, z - (0.032 if k else 0.0), z + BT)            # front lip / fascia
        if k: B("alu", -0.075, -0.045, -hw + 0.045, hw - 0.005, z - 0.012, z - 0.004)      # LED channel housing
    B("wood", -DEP - 0.02, 0.03, -hw, hw, TOPZ + BT, TOPZ + 0.18); B("wood", -DEP - 0.02, 0.06, -hw, hw, TOPZ + 0.18, TOPZ + 0.25)
    for k in range(NL):
        z0 = PLINTH + k * PITCH + BT; clear = PITCH - BT - 0.004
        u = -hw + 0.045; uend = hw - 0.004
        top = k >= NL - 3; low = k <= 1
        while u < uend - 0.02:
            x = r.random()
            if low: kind = "box" if x < 0.45 else ("bundle" if x < 0.7 else ("gap" if x < 0.76 else "books"))
            elif top: kind = "bundle" if x < 0.45 else ("box" if x < 0.6 else ("gap" if x < 0.7 else ("stack" if x < 0.78 else "books")))
            else: kind = "books" if x < 0.74 else ("stack" if x < 0.82 else ("bundle" if x < 0.9 else ("gap" if x < 0.95 else "box")))
            if kind == "gap":
                u += r.uniform(0.03, 0.16); continue
            if kind == "books":                                         # a run of a set: similar height and binding
                n = r.randint(4, 18); base = r.choice(BOOKCOLS); hh = clear * r.uniform(0.58, 0.94); dd = r.uniform(0.17, 0.30)
                banded = r.random() < 0.22; th0 = r.uniform(0.022, 0.05); sb = r.uniform(0.008, 0.04)
                for b in range(n):
                    t = th0 * r.uniform(0.8, 1.25)
                    if u + t > uend: break
                    h = min(clear, hh * r.uniform(0.97, 1.03)); d = dd * r.uniform(0.97, 1.03); s = sb + r.uniform(-0.004, 0.006)
                    col = jitter(r.choice(BOOKCOLS) if r.random() < 0.12 else base, r)
                    lean = None
                    if b == n - 1 and r.random() < 0.35 and u + t + 0.12 < uend:      # last book of a run leans over
                        ang = r.uniform(0.12, 0.3)
                        lean = Matrix.Translation((0, u + t, z0)) @ Matrix.Rotation(-ang, 4, 'X') @ Matrix.Translation((0, -(u + t), -z0))
                    B("book", -s - d, -s, u, u + t, z0, z0 + h, col=col, rnd=r.random(), T=lean, mats={1: SI["pages"]})
                    if banded and lean is None:
                        for zb in (0.12, 0.2, 0.28, 0.36, 0.82)[: r.randint(2, 5)]:
                            zc = z0 + h * zb; B("gilt", -s - 0.004, -s + 0.002, u + 0.001, u + t - 0.001, zc, zc + 0.006)
                    u += t + (0.0 if r.random() < 0.8 else r.uniform(0.001, 0.006))
                    if lean is not None: u += h * math.sin(ang) + 0.01
            elif kind == "stack":                                       # books lying flat
                w = r.uniform(0.16, 0.26)
                if u + w > uend: u = uend; continue
                zz = z0; col0 = r.choice(BOOKCOLS)
                for b in range(r.randint(3, 7)):
                    t = r.uniform(0.025, 0.05)
                    if zz + t > z0 + clear - 0.02: break
                    ww = w * r.uniform(0.85, 1.0); dd = r.uniform(0.18, 0.28); s = r.uniform(0.01, 0.04); off = r.uniform(-0.01, 0.01)
                    T = Matrix.Translation((-s - dd / 2, u + w / 2, 0)) @ Matrix.Rotation(r.uniform(-0.06, 0.06), 4, 'Z') @ Matrix.Translation((s + dd / 2, -(u + w / 2), 0))
                    B("book", -s - dd, -s, u + off, u + off + ww, zz, zz + t, col=jitter(col0 if r.random() < 0.5 else r.choice(BOOKCOLS), r), rnd=r.random(), T=T, mats={3: SI["pages"], 5: SI["pages"]})
                    zz += t
                u += w + r.uniform(0.01, 0.03)
            elif kind == "bundle":                                      # tied paper bundles, some in kraft wrapping
                w = r.uniform(0.22, 0.33)
                if u + w > uend: u = uend; continue
                zz = z0; kraft = r.random() < 0.3
                for b in range(r.randint(1, 4)):
                    t = r.uniform(0.04, 0.10)
                    if zz + t > z0 + clear - 0.03: break
                    dd = r.uniform(0.26, 0.34); s = r.uniform(0.01, 0.05); off = r.uniform(-0.012, 0.012)
                    T = Matrix.Translation((-s - dd / 2, u + w / 2, 0)) @ Matrix.Rotation(r.uniform(-0.05, 0.05), 4, 'Z') @ Matrix.Translation((s + dd / 2, -(u + w / 2), 0))
                    col = jitter("#b8a888", r, 0.08)
                    if kraft: B("kraft", -s - dd, -s, u + off, u + off + w, zz, zz + t, col=jitter("#8a6a48", r), T=T)
                    else:     B("paper", -s - dd, -s, u + off, u + off + w, zz, zz + t, col=col, T=T, mats={1: SI["kraft"], 0: SI["kraft"]})
                    sy = u + off + w * r.uniform(0.35, 0.65)                  # string: over the top and down the front
                    B("string", -s - dd - 0.002, -s + 0.002, sy, sy + 0.004, zz + t, zz + t + 0.003, T=T)
                    B("string", -s, -s + 0.003, sy, sy + 0.004, zz, zz + t + 0.003, T=T)
                    zz += t
                u += w + r.uniform(0.01, 0.04)
            else:                                                       # archive boxes
                n = r.randint(2, 6); hh = min(clear - 0.02, r.uniform(0.25, 0.33)); col0 = jitter(r.choice(["#8f8676", "#7d7466", "#9a8f7c", "#5e5a55"]), r, 0.06)
                for b in range(n):
                    w = r.uniform(0.10, 0.13)
                    if u + w > uend: break
                    s = r.uniform(0.01, 0.025)
                    B("card", -s - 0.33, -s, u, u + w - 0.003, z0, z0 + hh, col=jitter("#8f8676", r, 0.1) if r.random() < 0.3 else col0)
                    B("hole", -s - 0.002, -s + 0.0005, u + w * 0.3, u + w * 0.7 - 0.003, z0 + hh * 0.72, z0 + hh * 0.8)
                    u += w
    coll = bpy.data.collections.new("sec%d" % seed)
    mb.obj("sec%d" % seed, [M[k] for k in SMATS], coll, bevel=0.0018)
    return coll

protos = [make_section(11 + i) for i in range(2 * PERIOD)]
for side in (-1, 1):
    for i in range(I0, I1):
        k = i % PERIOD + (0 if side < 0 else PERIOD)
        instance(protos[k], (side * AH, (i + 0.5) * SW, 0.0), (0, 0, 0 if side < 0 else math.pi))

# LED strips: one long diffuser per level and side (the shader is periodic in world Y)
mb = MB()
for side in (-1, 1):
    for k in range(1, NL + 1):
        z = PLINTH + k * PITCH; a, b = sorted((side * (AH - 0.049), side * (AH - 0.071)))
        for i in range(I0, STRIP_I1):                            # the diffuser face only (a downward quad)
            y0, y1 = i * SW + 0.04, (i + 1) * SW; zz = z - 0.0125; o = len(mb.v)
            mb.v += [(a, y0, zz), (a, y1, zz), (b, y1, zz), (b, y0, zz)]; mb.f.append((o, o + 1, o + 2, o + 3))
            mb.mi.append(0); mb.col.append((1, 1, 1, 1)); mb.rnd.append(0.0)
st = mb.obj("strips", [M_STRIP])

# ---------------- the bay: floor, ceiling, upper walls, rails, ladders, pendant; instanced every TRAVEL ----------------
M_OAK = floor_mat(); M_BRASS = brass("brass"); M_BRASS2 = brass("brass_rung", 0.35)
M_PLASTER = wear = mat("plaster", "#26222b", 0.85); M_DARKWOOD = walnut("beam", "#140d09", "#2a1b11")
M_RUBBER = mat("rubber", "#121212", 0.7); M_BULB = mat("bulb", "#000000", 0.3, 0, "#ffd9a8", 30.0)
M_SHADE_IN = mat("shade_in", "#e9dfcf", 0.5)
bay = bpy.data.collections.new("bay")
rb = random.Random(5)
fb = MB()                                                        # oak planks, 0.15 m wide, staggered ends that wrap
x = -AH - 0.04
while x < AH + 0.04:
    w = 0.15; cuts = sorted({0.0, TRAVEL} | {(rb.uniform(0, TRAVEL)) for _ in range(rb.randint(1, 2))})
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b - a < 0.25: continue
        tone = jitter(rb.choice(["#5a412c", "#4a3424", "#634830", "#3f2c1f"]), rb, 0.1)
        fb.box(x + 0.001, x + w - 0.001, a + 0.001, b - 0.001, -0.02, 0.0, 0, col=tone)
    x += w
fb.obj("planks", [M_OAK], bay, bevel=0.0015)
ub = MB(); ub.box(-AH - 0.1, AH + 0.1, 0, TRAVEL, -0.2, -0.019, 0); ub.obj("subfloor", [mat("sub", "#050403", 0.9)], bay)
CZ = 8.4
wb = MB()
for side in (-1, 1):
    a, b = sorted((side * (AH + DEP + 0.02), side * (AH + DEP + 0.14)))
    wb.box(a, b, 0, TRAVEL, TOPZ + 0.2, CZ, 0)                     # upper wall
    for yy in (0.0, TRAVEL / 2):                                   # pilasters
        a2, b2 = sorted((side * (AH + DEP + 0.02), side * (AH + DEP - 0.06)))
        wb.box(a2, b2, yy - 0.12, yy + 0.12, TOPZ + 0.25, CZ, 1)
wb.box(-AH - DEP - 0.2, AH + DEP + 0.2, 0, TRAVEL, CZ, CZ + 0.2, 0)
for yy in (0.0, TRAVEL / 2):                                       # ceiling beams
    wb.box(-AH - DEP - 0.1, AH + DEP + 0.1, yy - 0.12, yy + 0.12, CZ - 0.42, CZ, 1)
wb.box(-AH - DEP - 0.1, AH + DEP + 0.1, 0, TRAVEL, CZ - 0.08, CZ - 0.0, 1)
wb.obj("upper", [M_PLASTER, M_DARKWOOD], bay, bevel=0.006)

RZ = 4.6                                                           # library ladder rail height
rr = MB()
for side in (-1, 1):
    xr = side * (AH + 0.07)
    rr.cyl((xr, -0.001, RZ), (xr, TRAVEL + 0.001, RZ), 0.016, seg=14, m=0, cap=False)
    for k in range(PERIOD):
        yy = k * SW + 0.02; xa, xb = sorted((side * AH, side * (AH + 0.07)))
        rr.cyl((side * (AH + 0.01), yy, RZ), (xr, yy, RZ), 0.008, seg=8, m=0)
rr.obj("rails", [M_BRASS], bay, smooth=True)

def ladder(mb, side, y0):
    """rolling library ladder: brass stiles and rungs, hooked over the rail, wheels on the floor"""
    xb, xt = side * (AH - 0.62), side * (AH + 0.04); wdt = 0.46
    for yy in (y0, y0 + wdt):
        mb.cyl((xb, yy, 0.07), (xt, yy, RZ + 0.05), 0.017, seg=12, m=0)
        mb.cyl((xt, yy, RZ + 0.05), (side * (AH + 0.1), yy, RZ + 0.07), 0.012, seg=8, m=0)       # hook over the rail
        mb.cyl((side * (AH + 0.1), yy, RZ + 0.07), (side * (AH + 0.1), yy, RZ - 0.03), 0.01, seg=8, m=0)
        mb.cyl((xb, yy - 0.025, 0.04), (xb, yy + 0.025, 0.04), 0.04, seg=16, m=2)               # wheel
    n = 15
    for k in range(1, n + 1):
        f = k / (n + 1); xx = xb + (xt - xb) * f; zz = 0.07 + (RZ + 0.05 - 0.07) * f
        mb.cyl((xx, y0, zz), (xx, y0 + wdt, zz), 0.011, seg=10, m=1)
lb = MB(); ladder(lb, 1, 2.55)
lb.obj("ladders", [M_BRASS, M_BRASS2, M_RUBBER], bay, smooth=True)

# brass pendant over the aisle, one per bay: rod, enamel-lined dome shade, warm bulb, a real spot light
PZ = 4.3; py = TRAVEL * 0.5 + SW * 0.5
pb = MB(); pb.cyl((0, py, CZ - 0.42), (0, py, PZ + 0.2), 0.006, seg=8, m=0)
pb.cyl((0, py, PZ + 0.2), (0, py, PZ + 0.12), 0.035, seg=16, m=0)
for k in range(6):                                                 # dome: stacked frustums
    a0, a1 = k / 6 * math.pi / 2, (k + 1) / 6 * math.pi / 2
    r0, r1 = 0.04 + 0.2 * math.sin(a0), 0.04 + 0.2 * math.sin(a1)
    z0, z1 = PZ + 0.12 - 0.17 * (1 - math.cos(a0)), PZ + 0.12 - 0.17 * (1 - math.cos(a1))
    pb.cyl((0, py, z0), (0, py, z1), r0, r1, seg=32, m=0, cap=False)
pb.cyl((0, py, PZ - 0.05), (0, py, PZ - 0.065), 0.24, 0.245, seg=32, m=0, cap=False)
pb.obj("pendant", [M_BRASS], bay, smooth=True)
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.045)
me = bpy.data.meshes.new("bulb"); bm.to_mesh(me); bm.free(); me.materials.append(M_BULB)
for p in me.polygons: p.use_smooth = True
bo = bpy.data.objects.new("bulb", me); bo.location = (0, py, PZ + 0.03); bay.objects.link(bo)
sl = bpy.data.lights.new("pend", 'SPOT'); sl.energy = 320; sl.color = (1.0, 0.68, 0.40); sl.spot_size = math.radians(95)
sl.spot_blend = 0.6; sl.shadow_soft_size = 0.05
so = bpy.data.objects.new("pend", sl); so.location = (0, py, PZ + 0.0); bay.objects.link(so)
for j in range(J0, J1):
    instance(bay, (0, j * TRAVEL, 0))

# end wall far beyond the haze
eb = MB(); eb.box(-AH - DEP - 0.3, AH + DEP + 0.3, I1 * SW, I1 * SW + 0.3, 0, CZ + 0.3); eb.obj("endwall", [M_PLASTER])

# ---------------- gold point: travels with the camera (sits at a fixed distance, reads as the far end) ----------------
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=0.09)
me = bpy.data.meshes.new("gold"); bm.to_mesh(me); bm.free(); me.materials.append(mat("gold", "#000000", 0.3, 0, "#D9B13B", 120.0))
for p in me.polygons: p.use_smooth = True
gold = bpy.data.objects.new("gold", me); sc.collection.objects.link(gold); gold.visible_shadow = False
gl = bpy.data.lights.new("goldl", 'POINT'); gl.energy = 1600; gl.color = lin("#D9B13B")[:3]; gl.shadow_soft_size = 0.12
glo = bpy.data.objects.new("goldl", gl); sc.collection.objects.link(glo)

# ---------------- world + haze ----------------
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes["Background"]; bg.inputs[0].default_value = lin("#0d0a22"); bg.inputs[1].default_value = 0.25
for xv in (0.0,):                                              # violet cove light high along the aisle
    l = bpy.data.lights.new("violet", 'AREA'); l.shape = 'RECTANGLE'; l.size = 0.3; l.size_y = (I1 - I0) * SW; l.energy = 1400
    l.color = lin("#6f4fd8")[:3]; lo = bpy.data.objects.new("violet", l); sc.collection.objects.link(lo)
    lo.location = (xv, (I0 + I1) / 2 * SW, CZ - 0.5)
# aisle haze is a mist pass in the compositor (cheap, see the speed budget); the gold point sits in a soft
# camera-only glow shell (emission fading to the rim), standing in for the dust it lights up
mh = bpy.data.materials.new("halo"); mh.use_nodes = True; nh = mh.node_tree.nodes; lh = mh.node_tree.links; nh.remove(nh["Principled BSDF"])
lw = nh.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
fac = nh.new("ShaderNodeMath"); fac.operation = 'POWER'; fac.inputs[1].default_value = 3.0
inv = nh.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
lh.new(lw.outputs["Facing"], inv.inputs[1]); lh.new(inv.outputs[0], fac.inputs[0])
k = nh.new("ShaderNodeMath"); k.operation = 'MULTIPLY'; k.inputs[1].default_value = 0.55; lh.new(fac.outputs[0], k.inputs[0])
em = nh.new("ShaderNodeEmission"); em.inputs["Color"].default_value = lin("#e7c46a"); em.inputs["Strength"].default_value = 2.2
tr = nh.new("ShaderNodeBsdfTransparent"); mxs = nh.new("ShaderNodeMixShader")
lh.new(k.outputs[0], mxs.inputs[0]); lh.new(tr.outputs[0], mxs.inputs[1]); lh.new(em.outputs[0], mxs.inputs[2])
lh.new(mxs.outputs[0], nh["Material Output"].inputs["Surface"])
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=0.75)
me = bpy.data.meshes.new("halo"); bm.to_mesh(me); bm.free(); me.materials.append(mh)
for p in me.polygons: p.use_smooth = True
halo = bpy.data.objects.new("halo", me); sc.collection.objects.link(halo)
for v in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"): setattr(halo, v, False)
wd.mist_settings.start = 2.5; wd.mist_settings.depth = 75.0; wd.mist_settings.falloff = 'LINEAR'
sc.view_layers[0].use_pass_mist = True
ng = bpy.data.node_groups.new("comp", 'CompositorNodeTree'); sc.compositing_node_group = ng
ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
rl = ng.nodes.new("CompositorNodeRLayers"); go = ng.nodes.new("NodeGroupOutput")
fm = ng.nodes.new("ShaderNodeMath"); fm.operation = 'MULTIPLY'; fm.inputs[1].default_value = 0.82; ng.links.new(rl.outputs["Mist"], fm.inputs[0])
fx = ng.nodes.new("ShaderNodeMix"); fx.data_type = 'RGBA'; fx.inputs[7].default_value = (0.034, 0.024, 0.085, 1)
ng.links.new(fm.outputs[0], fx.inputs[0]); ng.links.new(rl.outputs["Image"], fx.inputs[6]); ng.links.new(fx.outputs[2], go.inputs[0])

# ---------------- camera: 35 mm, f/2.8, dolly of exactly TRAVEL per loop with a tiny periodic float ----------------
cam = bpy.data.cameras.new("cam"); cam.lens = 35; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.focus_distance = 5.5; cam.dof.aperture_fstop = 2.8; cam.dof.aperture_blades = 7
cam.dof.aperture_ratio = 1.0; cam.clip_start = 0.05; cam.clip_end = 400
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
def cam_at(f):
    t = (f - 1) / NF; w = 2 * math.pi * t
    loc = (0.1 + 0.02 * math.sin(w + 0.3), 0.3 + TRAVEL * t, 1.55 + 0.012 * math.sin(2 * w + 0.7))
    rot = (math.radians(93.2 + 0.18 * math.sin(w + 1.3)), math.radians(0.12 * math.sin(w + 2.1)), math.radians(-0.35 + 0.25 * math.sin(w + 0.4)))
    return loc, rot
for f in range(-3, NF + 5):
    loc, rot = cam_at(f)
    co.location = loc; co.rotation_euler = rot; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f)
    gold.location = (0.0, loc[1] + GOLD_AHEAD, 2.35); gold.keyframe_insert("location", frame=f)
    glo.location = gold.location; glo.keyframe_insert("location", frame=f)
    halo.location = gold.location; halo.keyframe_insert("location", frame=f)

# ---------------- render settings ----------------
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05; cy.adaptive_min_samples = 6
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_prefilter = 'ACCURATE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
cy.max_bounces = 2; cy.diffuse_bounces = 0; cy.glossy_bounces = 1; cy.transmission_bounces = 1; cy.volume_bounces = 0
cy.transparent_max_bounces = 2; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 5.0; cy.use_auto_tile = True; cy.tile_size = 4096; cy.seed = A.seed
sc.render.use_persistent_data = True
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = 0.0

os.makedirs(A.out, exist_ok=True)
_t0 = [time.time(), ""]
def _stats(st):                      # progress log: phase changes with elapsed time (sync / BVH / samples)
    ph = st.split("|")[-1].strip().split(" ")[0] if "|" in st else st
    if ph != _t0[1]: print("  [%.1fs] %s" % (time.time() - _t0[0], st.split("|")[-1].strip()), flush=True); _t0[1] = ph
bpy.app.handlers.render_stats.append(_stats)
for f in range(A.start, A.end + 1):
    TIME.outputs[0].default_value = ((f - 1) % NF) / NF
    print("CPU", [l for l in open("/proc/cpuinfo") if l.startswith("model name")][:1], os.cpu_count(), flush=True)
    V = {151: 'B', 152: 'C', 153: 'D', 154: 'E', 155: 'F'}.get(f, 'A'); print("VARIANT", V, flush=True)
    cy.use_light_tree = V != 'B'
    for o in bpy.data.objects:
        if "bv" in o.modifiers: o.modifiers["bv"].show_render = V != 'C'
    cy.glossy_bounces = 0 if V == 'D' else 1
    cy.light_sampling_threshold = 0.1 if V == 'E' else 0.01
    cam.dof.use_dof = V != 'F'
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); _t0[0] = t0; bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
