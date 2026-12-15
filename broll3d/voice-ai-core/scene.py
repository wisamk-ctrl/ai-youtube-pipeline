"""voice-ai-core: a faceted glass core on a machined aluminium plinth in a dark acoustic studio (slatted oak wall,
wedge-foam gobos). Luminous ring-shaped voice waveforms (azure -> cyan) travel inward around the core and are absorbed
into it; the gold heart inside the glass pulses gently each time a ring arrives. Built from nothing, Blender Cycles.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--norender]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s), a SEAMLESS LOOP. Every animated value is a function of
the loop phase t = (frame - 1) / 300 with period 1:
  - ring k has life phase p_k = frac(C*t + k/K) with C an integer; every ring property (radius, wave amplitude,
    rotation, colour, brightness) is a function of p only, so all rings are identical instances and at t=1 every
    ring is exactly where it was at t=0. Rings are fully transparent at p ~ 0 and p ~ 1 (birth / absorption).
  - the core pulse is a sum of a periodic bump over the p_k; camera orbit, dolly and crystal sway are sin/cos of 2*pi*t.
Render through GitHub (gh_preview.sh); never on the local lock.
"""
import argparse, math, os, random, time
import bpy
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="out"); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--norender", action="store_true"); ap.add_argument("--seed", type=int, default=0)
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))

FPS, NF = 30, 300
TAU = 2 * math.pi
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
R = random.Random(11)

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def smooth(a, b, x):
    x = min(max((x - a) / (b - a), 0.0), 1.0); return x * x * (3 - 2 * x)

def fcurves(owner):
    ad = owner.animation_data.action
    try: return list(ad.fcurves)
    except AttributeError: return [fc for l in ad.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]

def linearise(owner):
    for fc in fcurves(owner):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'

# ------------------------------------------------------------------ node helpers
class NB:
    def __init__(s, nt): s.nt, s.N, s.L = nt, nt.nodes, nt.links
    def put(s, x, sock):
        if isinstance(x, (int, float, tuple, list)): sock.default_value = x
        else: s.L.new(x, sock)
    def m(s, op, a, b=None, c=None):
        n = s.N.new("ShaderNodeMath"); n.operation = op
        for i, x in enumerate((a, b, c)):
            if x is not None: s.put(x, n.inputs[i])
        return n.outputs[0]
    def v(s, op, a, b=None, scale=None):
        n = s.N.new("ShaderNodeVectorMath"); n.operation = op
        s.put(a, n.inputs[0])
        if b is not None: s.put(b, n.inputs[1])
        if scale is not None: s.put(scale, n.inputs["Scale"])
        return n.outputs[0] if op not in ('LENGTH', 'DOT_PRODUCT') else n.outputs["Value"]
    def noise(s, vec, scale, detail=2.0, rough=0.6):
        n = s.N.new("ShaderNodeTexNoise"); s.put(vec, n.inputs["Vector"]); n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough; return n.outputs[0]
    def rng(s, x, a, b, c, d):
        n = s.N.new("ShaderNodeMapRange"); s.put(x, n.inputs[0])
        for i, val in zip((1, 2, 3, 4), (a, b, c, d)): n.inputs[i].default_value = val
        return n.outputs[0]
    def mix(s, f, a, b):
        n = s.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; s.put(f, n.inputs[0]); s.put(a, n.inputs[6]); s.put(b, n.inputs[7]); return n.outputs[2]
    def coord(s, kind="Object"):
        return s.N.new("ShaderNodeTexCoord").outputs[kind]
    def bump(s, h, strength, dist, b=None):
        bp = s.N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength; bp.inputs["Distance"].default_value = dist
        s.L.new(h, bp.inputs["Height"]); return bp.outputs[0]

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
        m.cycles.emission_sampling = 'NONE'
    return m

def worn(m, scale=300.0, lo=0.35, hi=0.6, bumpv=0.0, bscale=2500.0, smudge=0.0):
    """roughness breakup, optional fine bump, darker smudges"""
    nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; oc = nb.coord("Object")
    nz = nb.noise(oc, scale, 3.0, 0.65)
    nb.L.new(nb.rng(nz, 0.3, 0.72, lo, hi), b.inputs["Roughness"])
    if smudge:
        base = b.inputs["Base Color"].default_value[:]
        sm = nb.noise(oc, scale * 0.25, 2.0, 0.5)
        nb.L.new(nb.mix(nb.rng(sm, 0.5, 0.75, 0.0, smudge), base, [c * 0.6 for c in base[:3]] + [1]), b.inputs["Base Color"])
    if bumpv:
        nb.L.new(nb.bump(nb.noise(oc, bscale, 2.0, 0.5), bumpv, 0.0002), b.inputs["Normal"])
    return m

# ------------------------------------------------------------------ mesh builder
class MB:
    def __init__(s): s.v, s.f, s.uv, s.mi = [], [], [], []
    def poly(s, P, m=0, uv=None):
        o = len(s.v); s.v += [tuple(p) for p in P]; s.f.append(tuple(range(o, o + len(P)))); s.mi.append(m)
        s.uv += uv if uv else [(0, 0)] * len(P)
    def box(s, x0, x1, y0, y1, z0, z1, m=0, M=None, uvc=None):
        o = len(s.v)
        P = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        if M is not None: P = [tuple(M @ Vector(p)) for p in P]
        s.v += P
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            s.f.append(tuple(o + i for i in f)); s.mi.append(m)
            s.uv += [uvc] * 4 if uvc else [(0, 0), (1, 0), (1, 1), (0, 1)]
    def lathe(s, prof, n=96, m=0, M=None):
        """revolve a (r, z) profile around Z. Each profile segment is its own band (hard edge between bands,
        smooth around), so put tiny chamfer segments into the profile where an edge should catch light."""
        for (r0, z0), (r1, z1) in zip(prof[:-1], prof[1:]):
            o = len(s.v)
            for (r, z) in ((r0, z0), (r1, z1)):
                for j in range(n):
                    a = TAU * j / n; p = Vector((r * math.cos(a), r * math.sin(a), z))
                    s.v.append(tuple(M @ p) if M else tuple(p))
            for j in range(n):
                a, b = o + j, o + (j + 1) % n
                if r0 < 1e-6 and r1 < 1e-6: continue
                s.f.append((a, b, b + n, a + n)); s.mi.append(m)
                s.uv += [(j / n, z0), ((j + 1) / n, z0), ((j + 1) / n, z1), (j / n, z1)]
    def obj(s, name, mats, bevel=0.0, smooth_=False, coll=None):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", [c for p in s.uv for c in p])
        for mm in mats: me.materials.append(mm)
        me.polygons.foreach_set("material_index", s.mi)
        o = bpy.data.objects.new(name, me); (coll or sc.collection).objects.link(o)
        if smooth_ or bevel: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = True
        return o

def icosphere(sub):
    t = (1 + 5 ** 0.5) / 2
    V = [Vector(v).normalized() for v in [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
                                          (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]]
    F = [(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
         (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    for _ in range(sub):
        cache = {}; NFc = []
        def mid(a, b):
            k = (min(a, b), max(a, b))
            if k not in cache: V.append((V[a] + V[b]).normalized()); cache[k] = len(V) - 1
            return cache[k]
        for a, b, c in F:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a); NFc += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        F = NFc
    return V, F

# ------------------------------------------------------------------ materials
def anodised(name, col, rough=(0.3, 0.45), metal=0.7, grooves=True):
    """anodised / machined aluminium: lathe grooves (rings around Z) as a fine bump, slight mottling"""
    m = mat(name, col, 0.35, metal); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; oc = nb.coord("Object")
    if grooves:
        wv = nb.N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'
        wv.inputs["Scale"].default_value = 260.0; wv.inputs["Distortion"].default_value = 1.5; wv.inputs["Detail"].default_value = 2.0
        nb.L.new(oc, wv.inputs["Vector"]); nb.L.new(nb.bump(wv.outputs["Fac"], 0.06, 0.0001), b.inputs["Normal"])
    b.inputs["Anisotropic"].default_value = 0.5
    tg = nb.N.new("ShaderNodeTangent"); tg.direction_type = 'RADIAL'; tg.axis = 'Z'; nb.L.new(tg.outputs[0], b.inputs["Tangent"])
    mo = nb.noise(oc, 22.0, 3.0, 0.6)
    nb.L.new(nb.rng(mo, 0.3, 0.7, rough[0], rough[1]), b.inputs["Roughness"])
    nb.L.new(nb.mix(nb.rng(mo, 0.35, 0.7, 0, 1), lin(col), [c * 1.2 for c in lin(col)[:3]] + [1]), b.inputs["Base Color"])
    return m

def lathe_plate(name, col):
    """turned face of a disc: concentric tool marks (rings), anisotropic circular highlight"""
    m = mat(name, col, 0.25, 1.0); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; oc = nb.coord("Object")
    wv = nb.N.new("ShaderNodeTexWave"); wv.wave_type = 'RINGS'; wv.rings_direction = 'Z'
    wv.inputs["Scale"].default_value = 180.0; wv.inputs["Distortion"].default_value = 0.6; wv.inputs["Detail"].default_value = 1.0
    nb.L.new(oc, wv.inputs["Vector"]); nb.L.new(nb.bump(wv.outputs["Fac"], 0.05, 0.0001), b.inputs["Normal"])
    b.inputs["Anisotropic"].default_value = 0.7
    tg = nb.N.new("ShaderNodeTangent"); tg.direction_type = 'RADIAL'; tg.axis = 'Z'; nb.L.new(tg.outputs[0], b.inputs["Tangent"])
    sm = nb.noise(oc, 30.0, 3.0, 0.6)
    nb.L.new(nb.rng(sm, 0.35, 0.75, 0.34, 0.5), b.inputs["Roughness"])
    return m

M_COLUMN = anodised("column", "#2b2d33", (0.32, 0.46), 0.75)
M_BRIGHT = anodised("bright", "#b9bcc2", (0.18, 0.3), 1.0)
M_PLATE = lathe_plate("plate", "#6c6f75")
M_BASE = worn(mat("baseplate", "#1d1e22", 0.4, 0.6), 40.0, 0.32, 0.55, smudge=0.5)
M_DARK = mat("recess", "#050506", 0.6)
M_LEDA = mat("ledring", "#000000", 0.4, 0, "#3B82F6", 14.0)

# glass core: clear crown glass, faint cool tint, polishing imperfections in roughness
M_GLASS = mat("glass", "#f2f7ff", 0.0)
gb = M_GLASS.node_tree.nodes["Principled BSDF"]; gb.inputs["Transmission Weight"].default_value = 1.0; gb.inputs["IOR"].default_value = 1.52
nbg = NB(M_GLASS.node_tree)
nbg.L.new(nbg.rng(nbg.noise(nbg.coord("Object"), 60.0, 3.0, 0.6), 0.45, 0.8, 0.0, 0.035), gb.inputs["Roughness"])
def heart_material():
    """gold heart: emission strongest facing the viewer (a glowing filament ball), strength animated"""
    m = bpy.data.materials.new("heart"); m.use_nodes = True; nt = m.node_tree; nb = NB(nt)
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    em = nt.nodes.new("ShaderNodeEmission"); em.name = "em"; em.inputs["Color"].default_value = lin("#E8BE52")
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    f = nb.m('ADD', nb.m('MULTIPLY', lw.outputs["Facing"], 0.6), 0.4)          # a touch brighter where it faces the viewer
    st = nt.nodes.new("ShaderNodeValue"); st.name = "str"; st.outputs[0].default_value = 10.0
    nb.L.new(nb.m('MULTIPLY', f, st.outputs[0]), em.inputs["Strength"])
    nt.links.new(em.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    m.cycles.emission_sampling = 'NONE'
    return m
M_HEART = heart_material()

def wood_slats():
    """oiled oak slats: vertical grain (stretched wave + noise), colour varies per slat (white noise on slat id in UV)"""
    m = mat("oak", "#6a4a30", 0.55); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; oc = nb.coord("Object")
    uv = nb.coord("UV")
    wn = nb.N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '3D'; nb.L.new(uv, wn.inputs["Vector"])
    st = nb.v('MULTIPLY', oc, (1.0, 1.0, 0.04))
    wv = nb.N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'
    wv.inputs["Scale"].default_value = 90.0; wv.inputs["Distortion"].default_value = 6.0; wv.inputs["Detail"].default_value = 1.0
    nb.L.new(nb.v('ADD', st, nb.v('SCALE', wn.outputs["Color"], scale=3.0)), wv.inputs["Vector"])
    grain = wv.outputs["Fac"]
    c1 = nb.mix(wn.outputs["Value"], lin("#5a3d26"), lin("#7d5a3a"))
    col = nb.mix(nb.rng(grain, 0.2, 0.9, 0.0, 0.55), c1, [c * 0.55 for c in lin("#5a3d26")[:3]] + [1])
    nb.L.new(col, b.inputs["Base Color"])
    nb.L.new(nb.rng(grain, 0.2, 0.9, 0.42, 0.62), b.inputs["Roughness"])
    return m
M_OAK = wood_slats()
M_FELT = mat("felt", "#121214", 0.95)

def foam():
    """charcoal acoustic foam: open-cell voronoi bump, slight sheen, faded patches"""
    m = mat("foam", "#2a2a2e", 1.0); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; oc = nb.coord("Object")
    nz = nb.noise(oc, 3.0, 2.0, 0.5)
    nb.L.new(nb.mix(nb.rng(nz, 0.35, 0.7, 0, 1), lin("#232327"), lin("#34343a")), b.inputs["Base Color"])
    return m
M_FOAM = foam()
M_FRAME = worn(mat("powder", "#1b1c20", 0.45), 120.0, 0.35, 0.6, bumpv=0.2, smudge=0.5)

def concrete():
    m = mat("floor", "#3a3a3e", 0.5); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; oc = nb.coord("Object")
    big = nb.noise(oc, 0.8, 4.0, 0.6); fine = nb.noise(oc, 90.0, 2.0, 0.5)
    nb.L.new(nb.mix(nb.rng(big, 0.3, 0.7, 0, 1), lin("#2b2b2f"), lin("#45454a")), b.inputs["Base Color"])
    nb.L.new(nb.rng(nb.m('ADD', big, nb.m('MULTIPLY', fine, 0.4)), 0.4, 1.0, 0.28, 0.62), b.inputs["Roughness"])
    return m
M_FLOOR = concrete()

# ------------------------------------------------------------------ plinth (turned aluminium, origin at the floor)
TOP = 0.975
pl = MB()
c = 0.0015
pl.lathe([(0.0, 0.0), (0.235, 0.0), (0.24, 0.005), (0.24, 0.022), (0.236, 0.026), (0.0, 0.026)], 128, 0)          # base disc
pl.lathe([(0.128, 0.026), (0.128, 0.90)], 128, 1)                                                                 # column
pl.lathe([(0.128, 0.90), (0.143, 0.90), (0.145, 0.902), (0.145, 0.930), (0.143, 0.932), (0.128, 0.932)], 128, 2)   # collar
pl.lathe([(0.128, 0.932), (0.128, 0.942), (0.156, 0.942), (0.160, 0.946), (0.160, TOP - c), (0.160 - c, TOP)], 128, 2)  # head
pl.lathe([(0.1585 - 0.0015, TOP), (0.152, TOP), (0.152, TOP - 0.004), (0.146, TOP - 0.004), (0.146, TOP)], 128, 3)  # LED groove
pl.lathe([(0.146, TOP), (0.0, TOP)], 128, 4)                                                                     # turned face
plo = pl.obj("plinth", [M_BASE, M_COLUMN, M_BRIGHT, M_DARK, M_PLATE], smooth_=True)
led = MB(); led.lathe([(0.151, TOP - 0.0012), (0.147, TOP - 0.0012)], 128, 0); led.obj("ledring", [M_LEDA], smooth_=True)
# cradle: a low turned cup the crystal rests in
cr = MB()
cr.lathe([(0.072, TOP), (0.072, TOP + 0.012), (0.069, TOP + 0.016), (0.060, TOP + 0.016), (0.052, TOP + 0.008), (0.040, TOP + 0.004),
          (0.0, TOP + 0.004)], 96, 0)
cr.obj("cradle", [M_COLUMN], smooth_=True)

# ------------------------------------------------------------------ the core: faceted crystal + gold heart
CORE_R = 0.092
CZ = TOP + 0.004 + CORE_R * 0.86
V, F = icosphere(1)
rr = random.Random(5)
V = [Vector((v.x, v.y, v.z * 1.08)) * CORE_R * rr.uniform(0.95, 1.04) for v in V]
cm = MB()
for f in F: cm.poly([V[i] for i in f], 0)
core = cm.obj("core", [M_GLASS])
core.modifiers.new("bv", 'BEVEL').width = 0.0012
core.modifiers["bv"].segments = 2; core.modifiers["bv"].limit_method = 'ANGLE'
core.location = (0, 0, CZ); core.visible_shadow = False
hv, hf = icosphere(3); hm = MB()
for f in hf: hm.poly([hv[i] * 0.015 for i in f], 0)
heart = hm.obj("heart", [M_HEART], smooth_=True); heart.location = (0, 0, CZ); heart.visible_shadow = False
hl = bpy.data.lights.new("heartl", 'POINT'); hl.color = lin("#E8BE52")[:3]; hl.shadow_soft_size = 0.03; hl.energy = 4.0
hlo = bpy.data.objects.new("heartl", hl); sc.collection.objects.link(hlo); hlo.location = (0, 0, CZ)
for _v in ("visible_camera", "visible_transmission"): setattr(hlo, _v, False)   # never seen as a sphere through the glass
# soft glow inside the crystal: camera/transmission-only shell, emission fading to its rim over transparency
def halo_material():
    m = bpy.data.materials.new("halo"); m.use_nodes = True; nt = m.node_tree; nb = NB(nt); nt.nodes.remove(nt.nodes["Principled BSDF"])
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
    k = nb.m('MULTIPLY', nb.m('POWER', nb.m('SUBTRACT', 1.0, lw.outputs["Facing"]), 4.0), 0.8)
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = lin("#E3B54A"); em.name = "em"
    em.inputs["Strength"].default_value = 2.0
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mx = nt.nodes.new("ShaderNodeMixShader")
    nb.L.new(k, mx.inputs[0]); nb.L.new(tr.outputs[0], mx.inputs[1]); nb.L.new(em.outputs[0], mx.inputs[2])
    nb.L.new(mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"]); m.cycles.emission_sampling = 'NONE'
    return m
M_HALO = halo_material()
hv2, hf2 = icosphere(3); hh = MB()
for f in hf2: hh.poly([hv2[i] * 0.036 for i in f], 0)
halo = hh.obj("halo", [M_HALO], smooth_=True); halo.location = (0, 0, CZ)
for _v in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_volume_scatter"): setattr(halo, _v, False)

# ------------------------------------------------------------------ voice rings
K, C = 5, 2                       # 5 rings alive at once, each one travels in twice per loop (5 s life)
RMAX, RMIN = 0.50, 0.112
A0 = 0.019                        # waveform half-height at the outer radius
TUBE = 0.0013
NSEG, NTUBE = 900, 6

def envelope(th):
    return (0.5 + 0.5 * math.sin(3 * th + 0.7)) ** 2 * (0.55 + 0.45 * math.sin(5 * th + 2.1)) + 0.10 * (0.5 + 0.5 * math.sin(7 * th + 4.0))

def wave(th):
    """speech-like waveform along the ring (periodic in theta): syllable envelope x mixed carriers"""
    env = (0.5 + 0.5 * math.sin(3 * th + 0.7)) ** 2 * (0.55 + 0.45 * math.sin(5 * th + 2.1)) + 0.10 * (0.5 + 0.5 * math.sin(7 * th + 4.0))
    car = math.sin(41 * th) * 0.75 + math.sin(67 * th + 1.3) * 0.25
    return env * car

def ring_mesh(name):
    """tube along r=RMAX, z=A0*wave. Shape keys: 'shrink' (centre line at RMIN, same z) and 'flat' (z -> 0).
    The cross-section offsets are kept in every key, so the tube keeps its thickness while it shrinks."""
    C0, C1, C2, ENV = [], [], [], []
    pts = []
    for i in range(NSEG):
        th = TAU * i / NSEG; pts.append((th, Vector((math.cos(th), math.sin(th), 0.0)), A0 * wave(th)))
    for i, (th, rad, z) in enumerate(pts):
        th2, rad2, z2 = pts[(i + 1) % NSEG]; th0, rad0, z0 = pts[i - 1]
        T = (rad2 * RMAX + Vector((0, 0, z2))) - (rad0 * RMAX + Vector((0, 0, z0))); T.normalize()
        N1 = (rad - T * rad.dot(T)).normalized(); N2 = T.cross(N1)
        for j in range(NTUBE):
            a = TAU * j / NTUBE; o = (N1 * math.cos(a) + N2 * math.sin(a)) * TUBE
            C0.append(rad * RMAX + Vector((0, 0, z)) + o); C1.append(rad * RMIN + Vector((0, 0, z)) + o); C2.append(rad * RMAX + o)
            ENV.append(min(envelope(th) / 1.0, 1.0))
    fcs = []
    for i in range(NSEG):
        for j in range(NTUBE):
            a = i * NTUBE + j; b = i * NTUBE + (j + 1) % NTUBE; i2 = ((i + 1) % NSEG) * NTUBE
            fcs.append((a, b, i2 + (j + 1) % NTUBE, i2 + j))
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in C0], [], fcs); me.update()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    at = me.attributes.new("env", 'FLOAT', 'POINT'); at.data.foreach_set("value", ENV)   # loudness along the ring
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    o.shape_key_add(name="Basis", from_mix=False)
    for nm, P in (("shrink", C1), ("flat", C2)):
        kb = o.shape_key_add(name=nm, from_mix=False); kb.data.foreach_set("co", [c for p in P for c in p])
        kb.slider_min, kb.slider_max = 0.0, 1.0
    return o

def ring_material(name):
    """additive glow: transparent + emission (a ring at zero strength is invisible, never a dark tube)"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.remove(nt.nodes["Principled BSDF"])
    em = nt.nodes.new("ShaderNodeEmission"); em.name = "em"; nb = NB(nt)
    st = nt.nodes.new("ShaderNodeValue"); st.name = "str"
    ea = nt.nodes.new("ShaderNodeAttribute"); ea.attribute_type = 'GEOMETRY'; ea.attribute_name = "env"
    nb.L.new(nb.m('MULTIPLY', st.outputs[0], nb.rng(ea.outputs["Fac"], 0.0, 1.0, 0.35, 1.25)), em.inputs["Strength"])   # loud parts brighter
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); ad = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(tr.outputs[0], ad.inputs[0]); nt.links.new(em.outputs[0], ad.inputs[1])
    nt.links.new(ad.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    m.cycles.emission_sampling = 'NONE'     # rings are not sampled as lights (speed); 'azfill' stands in
    return m

def ring_state(p):
    """everything about a ring as a function of its life phase p in [0,1)"""
    s = (1.0 - p) ** 1.25                                  # accelerates slightly as it is drawn in
    r = RMIN + (RMAX - RMIN) * s
    shrink = (RMAX - r) / (RMAX - RMIN)
    flat = smooth(0.30, 0.93, p)
    alpha = smooth(0.02, 0.22, p) * (1.0 - smooth(0.84, 0.975, p))
    gain = 1.0 + 0.35 * smooth(0.55, 0.92, p)
    rot = 0.35 + 1.1 * p                                   # the wave pattern swirls as it travels in
    az, cy_, gd = lin("#3B82F6"), lin("#22D3EE"), lin("#F2CF6E")
    k1 = smooth(0.15, 0.6, p); k2 = smooth(0.78, 0.97, p)
    col = [(az[i] * (1 - k1) + cy_[i] * k1) * (1 - k2) + gd[i] * k2 for i in range(3)] + [1.0]
    return shrink, flat, alpha * gain, rot, col

def pulse(t):
    """core pulse: a soft bump each time a ring is absorbed (fast rise, slow decay); periodic in t"""
    tot = 0.0
    for k in range(K):
        p = (C * t + k / K) % 1.0
        d = ((p - 0.95 + 0.5) % 1.0) - 0.5
        tot += math.exp(-(d / 0.035) ** 2) if d < 0 else math.exp(-d / 0.09)
    return tot

RINGS = []
for k in range(K):
    o = ring_mesh("ring%d" % k); m = ring_material("ringm%d" % k); o.data.materials.append(m)
    o.location = (0, 0, CZ); o.visible_shadow = False
    RINGS.append((o, m))

# ------------------------------------------------------------------ studio: slatted oak wall, felt, foam gobos, floor
WALL_Y = 2.6
fl = MB(); fl.box(-6, 6, -6, WALL_Y + 0.5, -0.02, 0.0, 0); fl.obj("floor", [M_FLOOR])
def rug_mat():
    """low-pile wool rug, charcoal-indigo: fibre-scale colour noise, worn path, slight sheen"""
    m = mat("rug", "#1f2030", 0.95); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; oc = nb.coord("Object")
    fib = nb.noise(oc, 400.0, 1.0, 0.5); blot = nb.noise(oc, 2.5, 2.0, 0.6)
    col = nb.mix(nb.rng(fib, 0.3, 0.7, 0, 1), lin("#1a1b28"), lin("#2a2b3c"))
    col = nb.mix(nb.rng(blot, 0.45, 0.75, 0, 0.5), col, lin("#34343f"))
    nb.L.new(col, b.inputs["Base Color"]); b.inputs["Sheen Weight"].default_value = 0.3
    return m
rg = MB(); rg.lathe([(0.0, 0.006), (1.35, 0.006), (1.36, 0.003), (1.36, 0.0)], 160, 0); rg.obj("rug", [rug_mat()], smooth_=True)
sl, fe = MB(), MB()
PITCH, SW, SD = 0.045, 0.027, 0.018
x = -3.0; i = 0
while x < 3.0:
    h = 2.9 + R.uniform(-0.001, 0.001)
    sl.box(x, x + SW, WALL_Y - SD, WALL_Y, 0.06, h, 0, uvc=(i * 0.137, i * 0.071)); x += PITCH; i += 1
fe.box(-3.1, 3.1, WALL_Y, WALL_Y + 0.012, 0.0, 3.0, 0)
fe.box(-3.1, 3.1, WALL_Y - 0.03, WALL_Y + 0.01, 0.0, 0.06, 1)                       # black skirting plinth
sl.obj("slats", [M_OAK], bevel=0.0015)
fe.obj("felt", [M_FELT, M_FRAME])

def gobo(cx, cy, yaw, w=1.0, h=1.75, z0=0.12):
    """freestanding acoustic gobo: powder-coated frame, wedge foam in 4 blocks per 0.5 m tile (alternating), feet"""
    M = Matrix.Translation((cx, cy, 0)) @ Matrix.Rotation(yaw, 4, 'Z')
    g, fm_ = MB(), MB()
    t = 0.035
    g.box(-w / 2 - t, w / 2 + t, 0, 0.05, z0 - t, z0, 0, M=M); g.box(-w / 2 - t, w / 2 + t, 0, 0.05, z0 + h, z0 + h + t, 0, M=M)
    g.box(-w / 2 - t, -w / 2, 0, 0.05, z0, z0 + h, 0, M=M); g.box(w / 2, w / 2 + t, 0, 0.05, z0, z0 + h, 0, M=M)
    g.box(-w / 2, w / 2, 0.035, 0.05, z0, z0 + h, 0, M=M)                                 # backing board
    for sx in (-1, 1):
        g.box(sx * w * 0.35 - 0.02, sx * w * 0.35 + 0.02, -0.18, 0.23, 0.0, 0.03, 0, M=M)  # feet
        g.box(sx * w * 0.35 - 0.015, sx * w * 0.35 + 0.015, 0.0, 0.04, 0.03, z0, 0, M=M)
    B = 0.125; nk = 4; d = 0.05
    nu, nv = int(round(w / B)), int(round(h / B))
    for iu in range(nu):
        for iv in range(nv):
            u0, v0 = -w / 2 + iu * B, z0 + iv * B
            vert = (iu + iv) % 2 == 0
            for k in range(nk):
                a0 = k * B / nk; a1 = (k + 1) * B / nk; am = (a0 + a1) / 2
                dd = d * (1.0 + R.uniform(-0.06, 0.06))
                if vert:   # ridge runs vertically
                    P = [(u0 + a0, 0.035, v0), (u0 + am, 0.035 - dd, v0), (u0 + a1, 0.035, v0),
                         (u0 + a0, 0.035, v0 + B), (u0 + am, 0.035 - dd, v0 + B), (u0 + a1, 0.035, v0 + B)]
                else:
                    P = [(u0, 0.035, v0 + a0), (u0, 0.035 - dd, v0 + am), (u0, 0.035, v0 + a1),
                         (u0 + B, 0.035, v0 + a0), (u0 + B, 0.035 - dd, v0 + am), (u0 + B, 0.035, v0 + a1)]
                P = [M @ Vector(p) for p in P]
                fm_.poly([P[0], P[3], P[4], P[1]]); fm_.poly([P[1], P[4], P[5], P[2]])
                fm_.poly([P[0], P[1], P[2]]); fm_.poly([P[5], P[4], P[3]])
    return g, fm_

GOBOS = [(-1.45, 1.95, math.radians(30)), (1.55, 2.05, math.radians(-26))]
for gi, (gx, gy, gyaw) in enumerate(GOBOS):
    g, f_ = gobo(gx, gy, gyaw)
    g.obj("gobo%d" % gi, [M_FRAME], bevel=0.002); f_.obj("foam%d" % gi, [M_FOAM])

# ------------------------------------------------------------------ lights
def add_light(name, kind, loc, energy, col, size=0.01, aim=None, spot=None):
    l = bpy.data.lights.new(name, kind); l.energy = energy; l.color = col[:3]
    if kind == 'AREA': l.shape = 'RECTANGLE'; l.size, l.size_y = size if isinstance(size, tuple) else (size, size)
    else: l.shadow_soft_size = size
    if spot: l.spot_size = math.radians(spot[0]); l.spot_blend = spot[1]
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    if aim is not None: o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o

warm = (1.0, 0.82, 0.62)
add_light("key", 'AREA', (-0.9, -0.7, 2.0), 90.0, warm, (0.7, 0.5), aim=(0, 0, CZ))                 # softbox, upper left
add_light("rim", 'AREA', (0.9, 1.0, 1.6), 45.0, [0.78, 0.88, 1.0], (0.12, 1.0), aim=(0, 0, CZ))       # cool strip, behind right
add_light("wash", 'AREA', (0.0, WALL_Y - 0.45, 3.1), 105.0, (1.0, 0.72, 0.48), (5.0, 0.12), aim=(0.0, WALL_Y, 1.2))  # grazing wall wash
add_light("violet", 'AREA', (-2.0, 0.6, 1.8), 60.0, lin("#6A4BDC"), (1.5, 1.5), aim=(0.0, 1.5, 0.8))
add_light("violet2", 'AREA', (2.2, 0.2, 1.2), 30.0, lin("#5a48c0"), (1.2, 1.2), aim=(0.0, 0.5, 0.9))
add_light("azfill", 'AREA', (0.0, -0.3, 0.35), 6.0, lin("#3B82F6"), (0.8, 0.4), aim=(0, 0, 0.7))       # ring spill on the column

wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes["Background"]; bg.inputs[0].default_value = lin("#0B0A2A"); bg.inputs[1].default_value = 0.2

# ------------------------------------------------------------------ camera: 50 mm, f/3.5, slow periodic orbit + breathe
cam = bpy.data.cameras.new("cam"); cam.lens = 50; cam.sensor_width = 36; cam.clip_start = 0.05; cam.clip_end = 50
cam.dof.use_dof = True; cam.dof.aperture_fstop = 2.4; cam.dof.aperture_blades = 7; cam.dof.aperture_rotation = math.radians(10)
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
TGT = Vector((0.0, 0.0, CZ + 0.035))

def cam_at(t):
    w = TAU * t
    az = math.radians(-9.0 + 5.0 * math.sin(w))
    el = math.radians(15.0 + 1.2 * math.sin(w + 1.1))
    d = 1.72 - 0.05 * (1 - math.cos(w)) / 2
    pos = TGT + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * d
    rot = (TGT - pos).to_track_quat('-Z', 'Y').to_euler()
    fd = (Vector((0, 0, CZ)) - pos).length - 0.02
    return pos, rot, fd

hs = M_HEART.node_tree.nodes["str"].outputs[0]
for f in range(-2, NF + 4):
    t = (f - 1) / NF
    pos, rot, fd = cam_at(t)
    co.location = pos; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.keyframe_insert("dof.focus_distance", frame=f)
    core.rotation_euler = (0.0, 0.0, math.radians(14.0) * math.sin(TAU * t)); core.keyframe_insert("rotation_euler", frame=f)
    pu = pulse(t)
    hs.default_value = 3.0 * (0.55 + 0.6 * pu); hs.keyframe_insert("default_value", frame=f)
    hl.energy = 1.2 * (0.5 + 0.65 * pu); hl.keyframe_insert("energy", frame=f)
    hs2 = M_HALO.node_tree.nodes["em"].inputs["Strength"]; hs2.default_value = 1.0 * (0.5 + 0.65 * pu); hs2.keyframe_insert("default_value", frame=f)
    for k, (o, m) in enumerate(RINGS):
        p = (C * t + k / K) % 1.0
        shrink, flat, a, rot_, col = ring_state(p)
        kbs = o.data.shape_keys.key_blocks
        kbs["shrink"].value = shrink; kbs["flat"].value = flat
        kbs["shrink"].keyframe_insert("value", frame=f); kbs["flat"].keyframe_insert("value", frame=f)
        o.rotation_euler = (0, 0, rot_); o.keyframe_insert("rotation_euler", frame=f)
        em = m.node_tree.nodes["em"]
        sv = m.node_tree.nodes["str"].outputs[0]; sv.default_value = 3.2 * a; sv.keyframe_insert("default_value", frame=f)
        em.inputs["Color"].default_value = col; em.inputs["Color"].keyframe_insert("default_value", frame=f)
for owner in [co, cam, core, M_HEART.node_tree, M_HALO.node_tree, hl] + [o.data.shape_keys for o, _ in RINGS] + [o for o, _ in RINGS] + [m.node_tree for _, m in RINGS]:
    linearise(owner)
# rings: no deformation blur across the wrap (p 1 -> 0 jumps radius); they are invisible there anyway, and the
# per-frame keys make the blur between neighbouring frames correct everywhere else.

# ------------------------------------------------------------------ render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.12; cy.adaptive_min_samples = 4
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 4; cy.volume_bounces = 0
cy.transparent_max_bounces = 8; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 4.0; cy.use_auto_tile = False; cy.seed = A.seed
try: cy.use_light_tree = False
except Exception: pass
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

# haze: mist pass mixed toward indigo in the compositor (no volumes)
sc.view_layers[0].use_pass_mist = True
ms = sc.world.mist_settings; ms.start = 1.2; ms.depth = 4.5; ms.falloff = 'QUADRATIC'
ng = bpy.data.node_groups.new("fog", 'CompositorNodeTree'); sc.compositing_node_group = ng
ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
Nn, Ll = ng.nodes, ng.links
rl = Nn.new('CompositorNodeRLayers'); out = Nn.new('NodeGroupOutput')
amt = Nn.new('ShaderNodeMapRange'); amt.inputs["To Max"].default_value = 0.55
Ll.new(rl.outputs["Mist"], amt.inputs["Value"])
mx = Nn.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MIX'
mx.inputs[7].default_value = [c * 0.16 for c in lin("#5a48c0")[:3]] + [1.0]
Ll.new(amt.outputs[0], mx.inputs[0]); Ll.new(rl.outputs["Image"], mx.inputs[6]); Ll.new(mx.outputs[2], out.inputs[0])

if A.norender:
    from bpy_extras.object_utils import world_to_camera_view
    for f in (1, 75, 150, 225, 300, 301):
        sc.frame_set(f); t = (f - 1) / NF
        pts = dict(core=Vector((0, 0, CZ)), ringL=Vector((-RMAX, 0, CZ)), ringR=Vector((RMAX, 0, CZ)), ringF=Vector((0, -RMAX, CZ)),
                   ringB=Vector((0, RMAX, CZ)), gobo0=Vector((GOBOS[0][0], GOBOS[0][1], 1.0)), gobo1=Vector((GOBOS[1][0], GOBOS[1][1], 1.0)),
                   wallTop=Vector((0, WALL_Y, 2.9)), floorWall=Vector((0, WALL_Y, 0)))
        s = "  ".join("%s=(%.2f,%.2f)" % (k, *world_to_camera_view(sc, co, v)[:2]) for k, v in pts.items())
        ps = ["%.2f" % ((C * t + k / K) % 1.0) for k in range(K)]
        print("f%d cam=%s fd=%.3f pulse=%.2f p=%s %s" % (f, tuple(round(c_, 3) for c_ in co.location), cam.dof.focus_distance, pulse(t), ps, s))
    nv = sum(len(o.data.vertices) for o in sc.objects if o.type == 'MESH'); print("verts", nv, "objects", len(sc.objects))
    raise SystemExit

os.makedirs(A.out, exist_ok=True)
try: print("CPU", [l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")][0], os.cpu_count(), flush=True)
except Exception: pass
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
