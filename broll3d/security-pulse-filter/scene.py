"""security-pulse-filter: macro of a fibre patch panel behind a locked cage. Light pulses run along the patch cords;
on one cord an amber pulse reaches a small inline filter module and stops dead, while cyan pulses pass through.
Path-traced in Blender Cycles, built from nothing.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--norender]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s), a seamless loop: every animated value is a function of
the loop phase t = (frame - 1) / 300 with period 1 (pulses move an integer number of spacings per loop, the amber
pulse repeats twice per loop, camera drift / dolly / rack focus are periodic), so frame 301 == frame 1.
--norender builds the scene and prints where key points land in the frame (no rendering).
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
R = random.Random(7)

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
        if isinstance(x, (int, float)): sock.default_value = x
        elif isinstance(x, (tuple, list)): sock.default_value = x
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
    def attr(s, name):
        n = s.N.new("ShaderNodeAttribute"); n.attribute_type = 'OBJECT'; n.attribute_name = name; return n.outputs["Fac"]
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

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
        m.cycles.emission_sampling = 'NONE'
    return m

def worn(m, scale=300.0, lo=0.35, hi=0.6, bump=0.0, bscale=2500.0, dust=0.0, smudge=0.0):
    """roughness breakup (wipes, handling), optional orange-peel bump, dust on up-facing faces, darker smudges"""
    nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; oc = nb.coord("Object")
    nz = nb.noise(oc, scale, 3.0, 0.65)
    nb.L.new(nb.rng(nz, 0.3, 0.72, lo, hi), b.inputs["Roughness"])
    base = b.inputs["Base Color"].default_value[:]
    col = base
    if smudge:
        sm = nb.noise(oc, scale * 0.25, 2.0, 0.5)
        col = nb.mix(nb.rng(sm, 0.5, 0.75, 0.0, smudge), col, [c * 0.55 for c in base[:3]] + [1])
    if dust:
        geo = nb.N.new("ShaderNodeNewGeometry"); sep = nb.N.new("ShaderNodeSeparateXYZ"); nb.L.new(geo.outputs["Normal"], sep.inputs[0])
        up = nb.rng(sep.outputs[2], 0.5, 0.95, 0.0, 1.0)
        dn = nb.noise(oc, scale * 3.0, 4.0, 0.7)
        k = nb.m('MULTIPLY', up, nb.rng(dn, 0.35, 0.75, 0.0, dust))
        col = nb.mix(k, col, lin("#5c5a58"))
    if col is not base: nb.L.new(col, b.inputs["Base Color"])
    if bump:
        bn = nb.noise(oc, bscale, 2.0, 0.5); bp = nb.N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.0002; nb.L.new(bn, bp.inputs["Height"]); nb.L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def clock(m):
    """Value node = loop phase t (0 at frame 1, 1 at frame 301, linear, extrapolated)"""
    nt = m.node_tree; v = nt.nodes.new("ShaderNodeValue"); v.name = "clock"
    s = v.outputs[0]
    s.default_value = 0.0; s.keyframe_insert("default_value", frame=1)
    s.default_value = 1.0; s.keyframe_insert("default_value", frame=NF + 1)
    linearise(nt)
    return s

# ------------------------------------------------------------------ mesh builder (boxes + swept tubes, with UVs)
class MB:
    def __init__(s): s.v, s.f, s.uv, s.mi = [], [], [], []
    def box(s, x0, x1, y0, y1, z0, z1, m=0, M=None):
        o = len(s.v)
        P = [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        if M is not None: P = [tuple(M @ Vector(p)) for p in P]
        s.v += P
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            s.f.append(tuple(o + i for i in f)); s.uv += [(0, 0), (1, 0), (1, 1), (0, 1)]; s.mi.append(m)
    def tube(s, pts, rfun, nseg=8, m=0, cap=False):
        """sweep a circle along pts (parallel transport); uv.x = arc length in metres from pts[0]; returns arc lengths"""
        n = len(pts); T = []
        for i in range(n):
            T.append((pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized())
        up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
        Nv = (up - T[0] * up.dot(T[0])).normalized(); o = len(s.v); u = 0.0; us = []
        for i in range(n):
            if i: u += (pts[i] - pts[i - 1]).length; Nv = (Nv - T[i] * Nv.dot(T[i])).normalized()
            B = T[i].cross(Nv); r = rfun(i / (n - 1), u)
            for j in range(nseg):
                a = TAU * j / nseg; s.v.append(tuple(pts[i] + (Nv * math.cos(a) + B * math.sin(a)) * r))
            us.append(u)
        for i in range(n - 1):
            for j in range(nseg):
                a = o + i * nseg + j; b = o + i * nseg + (j + 1) % nseg
                s.f.append((a, b, b + nseg, a + nseg)); s.mi.append(m)
                s.uv += [(us[i], j / nseg), (us[i], (j + 1) / nseg), (us[i + 1], (j + 1) / nseg), (us[i + 1], j / nseg)]
        if cap:
            for i, rev in ((0, True), (n - 1, False)):
                ring = [o + i * nseg + j for j in range(nseg)]
                s.f.append(tuple(reversed(ring)) if rev else tuple(ring)); s.mi.append(m); s.uv += [(us[i], 0)] * nseg
        return us
    def obj(s, name, mats, bevel=0.0, smooth_=False, coll=None):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        uvl = me.uv_layers.new(name="UVMap"); flat = [c for p in s.uv for c in p]
        uvl.data.foreach_set("uv", flat)
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set("material_index", s.mi)
        o = bpy.data.objects.new(name, me); (coll or sc.collection).objects.link(o)
        if smooth_ or bevel: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = True
        return o

def catmull(pts, step=0.0025):
    P = [Vector(p) for p in pts]; P = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        # centripetal-ish tangents (scaled by neighbouring chord lengths) keep uneven spacing from overshooting
        d1 = (p2 - p1).length; m1 = (p2 - p0) * (d1 / max((p2 - p0).length, 1e-6)); m2 = (p3 - p1) * (d1 / max((p3 - p1).length, 1e-6))
        n = max(2, int(d1 / step))
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            out.append((2*t3 - 3*t2 + 1) * p1 + (t3 - 2*t2 + t) * m1 + (-2*t3 + 3*t2) * p2 + (t3 - t2) * m2)
    out.append(P[-2].copy())
    return out

# ------------------------------------------------------------------ materials
M_POWDER = worn(mat("powder", "#2a2b30", 0.45, 0.0), 260.0, 0.32, 0.62, bump=0.25, dust=0.45, smudge=0.6)
M_RAIL = worn(mat("zinc", "#8e9196", 0.32, 1.0), 180.0, 0.22, 0.48, dust=0.3, smudge=0.4)
M_PLAST = worn(mat("plastic", "#202125", 0.38, 0.0), 400.0, 0.3, 0.5, dust=0.35)
M_PLAST2 = worn(mat("plastic2", "#222327", 0.5, 0.0), 300.0, 0.38, 0.68, bump=0.45, bscale=1600.0, dust=0.7, smudge=0.7)
M_HOLE = mat("hole", "#030304", 0.8)
M_CAP = worn(mat("dustcap", "#0a0a0c", 0.5), 500.0, 0.4, 0.65, dust=0.6)
M_CONN = worn(mat("lcbody", "#24262c", 0.35), 600.0, 0.28, 0.45)
M_BOOT = worn(mat("boot", "#0b0b0d", 0.5), 500.0, 0.42, 0.62, dust=0.25)
M_FERR = mat("ferrule", "#c9c6bd", 0.25, 0.0)
M_STEEL = worn(mat("steel", "#b8bcc4", 0.25, 1.0), 900.0, 0.18, 0.38)
M_SFP = worn(mat("sfp", "#9a9ea6", 0.3, 1.0), 400.0, 0.22, 0.42)
JACKETS = [worn(mat("jacket%d" % i, c, r), 220.0, r - 0.08, r + 0.1, bump=0.12, bscale=2600.0, dust=0.45, smudge=0.5)
           for i, (c, r) in enumerate([("#1b1b1e", 0.5), ("#242529", 0.46), ("#161b2c", 0.44), ("#2a2a2d", 0.52), ("#1e1f23", 0.48)])]
M_LEDC = mat("ledc", "#000000", 0.4, 0, "#22D3EE", 60); M_LEDB = mat("ledb", "#000000", 0.4, 0, "#3B82F6", 60)
M_LEDW = mat("ledw", "#000000", 0.4, 0, "#9fe8ff", 20)

def anodised(name, col):
    """dark anodised aluminium: brushed along local Y (stretched noise bump), slight mottling"""
    m = mat(name, col, 0.3, 0.55); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; oc = nb.coord("Object")
    st = nb.v('MULTIPLY', oc, (3000.0, 30.0, 3000.0))
    br = nb.noise(st, 1.0, 3.0, 0.6)
    bp = nb.N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.12; bp.inputs["Distance"].default_value = 0.0001
    nb.L.new(br, bp.inputs["Height"]); nb.L.new(bp.outputs[0], b.inputs["Normal"])
    mo = nb.noise(oc, 90.0, 3.0, 0.6)
    nb.L.new(nb.rng(mo, 0.3, 0.7, 0.34, 0.5), b.inputs["Roughness"])
    nb.L.new(nb.mix(nb.rng(mo, 0.4, 0.7, 0, 1), lin(col), [c * 1.25 for c in lin(col)[:3]] + [1]), b.inputs["Base Color"])
    return m
M_FILTER = anodised("filterbody", "#5e5d60")
M_FILTER2 = anodised("filterlid", "#403f43")

# pulse cord: dark smoke jacket; the light core shows as a centre-weighted glow
def pulse_material():
    m = mat("pulsecord", "#111216", 0.4); m.cycles.emission_sampling = 'NONE'
    nb = NB(m.node_tree); b = nb.N["Principled BSDF"]; t = clock(m)
    uv = nb.N.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"; sep = nb.N.new("ShaderNodeSeparateXYZ"); nb.L.new(uv.outputs[0], sep.inputs[0])
    u = sep.outputs[0]
    # cyan/azure train: heads at h = off + n*S*t (mod S), exponential tail behind each head, soft front
    S = nb.m('MAXIMUM', nb.attr("pS"), 0.01); tail = nb.m('MAXIMUM', nb.attr("ptail"), 0.001)
    h = nb.m('ADD', nb.attr("poff"), nb.m('MULTIPLY', nb.m('MULTIPLY', nb.attr("pn"), S), t))
    g = nb.m('FLOORED_MODULO', nb.m('SUBTRACT', h, u), S)
    tailI = nb.m('EXPONENT', nb.m('MULTIPLY', nb.m('DIVIDE', g, tail), -1.0))
    front = nb.m('EXPONENT', nb.m('MULTIPLY', nb.m('SUBTRACT', S, g), -1.0 / 0.0015))
    Ic = nb.m('MULTIPLY', nb.m('ADD', tailI, nb.m('MULTIPLY', front, 0.7)), nb.attr("pbr"))
    # amber: one pulse every 5 s (two per loop), travels at va, stops dead at uf (the filter's input face) and fades
    va = nb.m('MAXIMUM', nb.attr("va"), 0.01); uf = nb.attr("uf")
    tau = nb.m('FRACT', nb.m('MULTIPLY', t, 2.0))
    hraw = nb.m('ADD', nb.attr("ua0"), nb.m('MULTIPLY', va, nb.m('MULTIPLY', tau, 5.0)))
    since = nb.m('DIVIDE', nb.m('MAXIMUM', nb.m('SUBTRACT', hraw, uf), 0.0), va)          # seconds since it stopped
    ha = nb.m('MINIMUM', hraw, nb.m('SUBTRACT', uf, 0.0005))
    teff = nb.m('ADD', nb.m('MULTIPLY', 0.03, nb.m('EXPONENT', nb.m('MULTIPLY', since, -1.0 / 0.18))), 0.0025)
    d = nb.m('SUBTRACT', ha, u)
    behind = nb.m('MINIMUM', nb.m('MAXIMUM', nb.m('MULTIPLY', nb.m('ADD', d, 0.0012), 1.0 / 0.0012), 0.0), 1.0)
    Ia = nb.m('EXPONENT', nb.m('MULTIPLY', nb.m('DIVIDE', nb.m('MAXIMUM', d, 0.0), teff), -1.0))
    fade = nb.m('POWER', nb.m('MAXIMUM', nb.m('SUBTRACT', 1.0, nb.m('DIVIDE', since, 1.4)), 0.0), 2.0)
    before = nb.m('LESS_THAN', u, uf)
    Ia = nb.m('MULTIPLY', nb.m('MULTIPLY', nb.m('MULTIPLY', Ia, behind), nb.m('MULTIPLY', fade, before)), nb.m('MULTIPLY', nb.attr("amber"), 2.4))
    cc = nb.mix(nb.attr("ptype"), lin("#22D3EE"), lin("#3B82F6"))
    col = nb.v('ADD', nb.v('SCALE', cc, scale=Ic), nb.v('SCALE', lin("#F59E0B")[:3], scale=Ia))
    lw = nb.N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
    core = nb.m('ADD', nb.m('POWER', nb.m('SUBTRACT', 1.0, lw.outputs["Facing"]), 2.0), 0.12)
    nb.L.new(col, b.inputs["Emission Color"]); nb.put(nb.m('MULTIPLY', core, 40.0), b.inputs["Emission Strength"])
    nb.L.new(nb.rng(nb.noise(nb.coord("Object"), 200.0), 0.3, 0.7, 0.32, 0.5), b.inputs["Roughness"])
    return m
M_PULSE = pulse_material()

# ------------------------------------------------------------------ rack: rails, patch panels, managers, switch
U = 0.04445
RAILX = 0.2325                               # EIA-310 hole centres at +-232.5 mm
rails = MB()
for sx in (-1, 1):
    x0, x1 = sorted((sx * 0.2215, sx * 0.2475))
    zb, zt = -0.40, 0.45
    holes = []
    k = int(math.floor(zb / U)) - 1
    while k * U < zt + U:
        for o in (0.00635, 0.022225, 0.0381): holes.append(k * U + o)
        k += 1
    holes = [z for z in holes if zb < z < zt]
    hx0, hx1 = sorted((sx * (RAILX - 0.00475), sx * (RAILX + 0.00475)))
    rails.box(x0, hx0, 0.0, 0.002, zb, zt, 0); rails.box(hx1, x1, 0.0, 0.002, zb, zt, 0)
    z = zb
    for hz in holes:
        rails.box(hx0, hx1, 0.0, 0.002, z, hz - 0.00475, 0); z = hz + 0.00475
        rails.box(hx0, hx1, 0.004, 0.006, hz - 0.006, hz + 0.006, 1)                 # dark behind the hole
    rails.box(hx0, hx1, 0.0, 0.002, z, zt, 0)
    xo = sx * 0.2475; rails.box(min(xo, xo + sx * 0.002), max(xo, xo + sx * 0.002), 0.0, 0.06, zb, zt, 0)
rails.obj("rails", [M_RAIL, M_HOLE], bevel=0.0003)

panel, adapt, caps, scr = MB(), MB(), MB(), MB()
def screw(mb, x, y, z, r=0.0029):
    """pan-head screw facing -y with a cross recess"""
    pts = [Vector((x, y + 0.0002, z)), Vector((x, y - 0.0016, z)), Vector((x, y - 0.0021, z))]
    mb.tube(pts, lambda f, u: r * (1.0 if f < 0.6 else 0.82), 12, 0, cap=True)
    mb.box(x - r * 0.62, x + r * 0.62, y - 0.0022, y - 0.0019, z - 0.00035, z + 0.00035, 1)
    mb.box(x - 0.00035, x + 0.00035, y - 0.0022, y - 0.0019, z - r * 0.62, z + r * 0.62, 1)

def adapter_x(g, j): return -0.192 + g * 0.101 + (j + 0.5) * 0.0135

def patch_panel(z0, fill, seed):
    """1U panel: plate with 24 LC duplex adapter cut-outs in 4 groups of 6, ears with screws, folded lips.
    Returns the populated ports [(x, zc)]."""
    r = random.Random(seed); zc = z0 + U / 2; ports = []
    y0, y1 = -0.0018, 0.0
    panel.box(-0.2413, 0.2413, y0, y1, z0 + 0.0003, z0 + 0.0102, 0); panel.box(-0.2413, 0.2413, y0, y1, z0 + 0.0342, z0 + U - 0.0003, 0)
    xs = [adapter_x(g, j) for g in range(4) for j in range(6)]
    edges = [-0.2413] + [e for x in xs for e in (x - 0.0063, x + 0.0063)] + [0.2413]
    for a, b in zip(edges[0::2], edges[1::2]): panel.box(a, b, y0, y1, z0 + 0.0102, z0 + 0.0342, 0)
    panel.box(-0.219, 0.219, y0, 0.03, z0 + 0.0003, z0 + 0.0013, 0); panel.box(-0.219, 0.219, y0, 0.03, z0 + U - 0.0013, z0 + U - 0.0003, 0)
    for sx in (-1, 1):
        for oz in (0.00635, 0.0381): screw(scr, sx * RAILX, y0, z0 + oz)
    for k, x in enumerate(xs):
        # adapter flange (proud of the plate) around two square sockets
        fy0, fy1 = -0.0034, y0
        adapt.box(x - 0.0071, x + 0.0071, fy0, fy1, zc - 0.0062, zc - 0.0049, 0); adapt.box(x - 0.0071, x + 0.0071, fy0, fy1, zc + 0.0049, zc + 0.0062, 0)
        adapt.box(x - 0.0071, x - 0.0055, fy0, fy1, zc - 0.0049, zc + 0.0049, 0); adapt.box(x + 0.0055, x + 0.0071, fy0, fy1, zc - 0.0049, zc + 0.0049, 0)
        adapt.box(x - 0.0007, x + 0.0007, fy0, fy1, zc - 0.0049, zc + 0.0049, 0)
        adapt.box(x - 0.0055, x + 0.0055, 0.0015, 0.004, zc - 0.0049, zc + 0.0049, 1)
        if k in fill: ports.append((x, zc))
        elif r.random() < 0.75: caps.box(x - 0.0060, x + 0.0060, -0.0085, fy0, zc - 0.0045, zc + 0.0045, 0)
    return ports

P0_FILL = set(range(1, 6)) | {6, 7, 9, 10, 11} | {12, 13, 14, 15, 17} | {18, 20, 21}
P1_FILL = {0, 1, 2, 4, 6, 7, 8, 9, 11, 12, 13, 16, 17, 19, 22}
P2_FILL = {1, 2, 3, 5, 6, 8, 9, 10, 13, 14, 15, 18, 19, 20, 23}
ports0 = patch_panel(0.0, P0_FILL, 1)
ports1 = patch_panel(U, P1_FILL, 2)
ports2 = patch_panel(3 * U, P2_FILL, 3)
panel.obj("panels", [M_POWDER], bevel=0.0003)
adapt.obj("adapters", [M_PLAST, M_HOLE], bevel=0.00025)
caps.obj("dustcaps", [M_CAP], bevel=0.0012)
scr.obj("screws", [M_STEEL, M_HOLE], smooth_=True)

# finger cable managers (black plastic combs)
mgr = MB()
FING = [-0.205 + i * 0.0355 for i in range(13)]
def manager(z0):
    mgr.box(-0.2413, 0.2413, -0.003, 0.0, z0 + 0.0003, z0 + U - 0.0003, 0)
    for x in FING:                                  # moulded fingers: tapered, slightly uneven (warped by cable load)
        dep = -0.066 + R.uniform(-0.003, 0.003); sag = R.uniform(-0.0015, 0.0008); xx = x + R.uniform(-0.0008, 0.0008)
        mgr.box(xx - 0.0022, xx + 0.0022, dep + 0.004, -0.003, z0 + 0.004, z0 + U - 0.004, 0)
        mgr.box(xx - 0.0016, xx + 0.0016, dep + 0.004, -0.02, z0 + 0.0025, z0 + 0.004, 0)
        mgr.box(xx - 0.0042, xx + 0.0042, dep, dep + 0.004, z0 + 0.006 + sag, z0 + U - 0.006 + sag, 0)          # rounded tip
        mgr.box(xx - 0.0030, xx + 0.0030, dep + 0.004, dep + 0.009, z0 + U - 0.009 + sag, z0 + U - 0.006 + sag, 0)  # retaining hook
    for sx in (-1, 1):
        for oz in (0.00635, 0.0381): screw(scr2, sx * RAILX, -0.003, z0 + oz)
scr2 = MB()
manager(-U); manager(2 * U)
mgr.obj("managers", [M_PLAST2], bevel=0.0014)
scr2.obj("screws2", [M_STEEL, M_HOLE], smooth_=True)

# switch below: SFP cages in two rows with port LEDs
sw, swl = MB(), MB()
z0 = -2 * U
sw.box(-0.2413, 0.2413, -0.002, 0.0, z0 + 0.0003, z0 + U - 0.0003, 0)
sfp_ports = []
for row, zr in enumerate((z0 + 0.0125, z0 + 0.0285)):
    for i in range(12):
        x = -0.17 + i * 0.0152 + (i // 4) * 0.008
        sw.box(x - 0.0068, x + 0.0068, -0.004, -0.002, zr - 0.0046, zr + 0.0046, 2)
        sw.box(x - 0.0058, x + 0.0058, -0.0038, 0.004, zr - 0.0037, zr + 0.0037, 1)
        if (i * 7 + row * 3) % 5 != 0:
            sfp_ports.append((x, zr))
            ledm = 0 if (i + row) % 3 else 1
            swl.box(x + 0.0042, x + 0.0058, -0.0042, -0.004, zr + (0.0048 if row else -0.0058), zr + (0.0058 if row else -0.0048), ledm)
for sx in (-1, 1):
    for oz in (0.00635, 0.0381): screw(scr2, sx * RAILX, -0.002, z0 + oz)
sw.obj("switch", [M_POWDER, M_HOLE, M_SFP], bevel=0.0003)
swl.obj("switchleds", [M_LEDC, M_LEDB])

# ------------------------------------------------------------------ LC duplex uniboot connectors + cords
conn, boots = MB(), MB()
def lc_connector(x, zc, flip=1):
    """two LC bodies in a duplex clip, latch tabs, one ribbed boot; the cord leaves at y=-0.040"""
    for dx in (-0.00315, 0.00315):
        conn.box(x + dx - 0.0022, x + dx + 0.0022, -0.0175, 0.003, zc - 0.0022, zc + 0.0022, 0)
        # latch arm rising from the body
        L = Matrix.Translation((x + dx, -0.012, zc + 0.0022)) @ Matrix.Rotation(math.radians(14), 4, 'X')
        conn.box(-0.0014, 0.0014, -0.0055, 0.0045, 0.0, 0.0008, 0, M=L)
    conn.box(x - 0.0062, x + 0.0062, -0.0205, -0.0145, zc - 0.0030, zc + 0.0028, 1)     # duplex clip
    conn.box(x - 0.0058, x + 0.0058, -0.0175, -0.0150, zc + 0.0028, zc + 0.0042, 1)
    pts = [Vector((x, -0.0200, zc)), Vector((x, -0.0420, zc))]
    pts = catmull(pts, 0.0008)
    boots.tube(pts, lambda f, u: (0.0034 - 0.0017 * f) * (1.0 + (0.07 * math.sin(u * 2400.0) if 0.15 < f < 0.9 else 0.0)), 14, 0)

def jitter(s=0.002): return Vector((R.uniform(-s, s), R.uniform(-s, s), R.uniform(-s, s)))

dark = [MB() for _ in JACKETS]
pulse_cords = []        # (pts, props)
def cord(pts, step=0.0025, pulse=None):
    c = catmull(pts, step)
    if pulse is None:
        rr = R.uniform(0.00145, 0.0017); dark[R.randrange(len(dark))].tube(c, lambda f, u, rr=rr: rr, 8, 0)
    else:
        pulse_cords.append((c, pulse))
    return c

def gap_for(x):
    g = min(range(len(FING) - 1), key=lambda i: abs((FING[i] + FING[i + 1]) / 2 - x))
    return (FING[g] + FING[g + 1]) / 2

def route_down(x, zc, zm, k, out_x):
    """port -> forward -> droop into the manager channel below/above (zm = channel centre) -> run sideways"""
    xg = gap_for(x) + R.uniform(-0.006, 0.006); up = zm > zc
    dz = 1 if up else -1; drop = abs(zm - zc)
    lp = R.uniform(0.0, 0.012)
    pts = [Vector((x, -0.040, zc)), Vector((x, -0.052 - lp * 0.5, zc + dz * 0.002)),
           Vector(((x * 0.6 + xg * 0.4), -0.064 - lp, zc + dz * drop * 0.35)) + jitter(0.0015),
           Vector((xg, -0.060 - lp * 0.4, zm - dz * 0.010)) + jitter(0.001),
           Vector((xg + 0.010, -0.040, zm + R.uniform(-0.008, 0.008))),
           Vector((xg + 0.045, -0.030 + R.uniform(-0.012, 0.012), zm + R.uniform(-0.009, 0.009))),
           Vector((out_x, -0.030 + R.uniform(-0.014, 0.014), zm + R.uniform(-0.01, 0.01)))]
    return pts

# filter module placement
FA = Vector((0.80, 0.42, 0.43)).normalized()                    # cord direction through the filter (rising back)
FC = Vector((0.020, -0.110, -0.024))                              # filter centre
FW = FA.cross(Vector((0, -0.45, 1.0)).normalized()).normalized(); FT = FW.cross(FA)   # width axis, thickness axis
FLEN, FWID, FTH = 0.046, 0.036, 0.015
FILTER_PORTS = [12, 13, 14, 15]
AMBER_CH = 1
filter_entries = []

pulse_spec = {}
for k, (x, zc) in enumerate(ports0):
    idx = sorted(P0_FILL)[k]
    lc_connector(x, zc)
    if idx in FILTER_PORTS:
        ch = FILTER_PORTS.index(idx); off = (ch - 1.5) * 0.0074
        E = FC - FA * (FLEN / 2) + FW * off; X = FC + FA * (FLEN / 2) + FW * off
        far = E - FA * 0.30 + FW * off * 2.5 + Vector((0, -0.01, -0.035))
        pts = [far, E - FA * 0.16 + FW * off * 1.4 + Vector((0, 0, -0.012)) + jitter(0.002), E - FA * 0.07 + FW * off * 0.4 + Vector((0, 0, -0.003)), E - FA * 0.022, E - FA * 0.010, E, X, X + FA * 0.011,
               Vector(((X.x + x) / 2, -0.061, zc - 0.007)), Vector((x, -0.049, zc - 0.0007)), Vector((x, -0.040, zc))]
        spec = dict(pS=0.30 + ch * 0.04, pn=[11, 9, 10, 8][ch], poff=ch * 0.071, ptail=0.014, pbr=1.0, ptype=ch % 2)
        if ch == AMBER_CH: spec.update(amber=1.0, va=0.16, pbr=0.75)
        c = cord(pts, 0.002, spec); filter_entries.append((ch, E, c))
    else:
        cord(route_down(x, zc, -U / 2, k, 0.34))
for x, zc in ports1:
    lc_connector(x, zc); cord(route_down(x, zc, 2.5 * U, 0, 0.34))
for x, zc in ports2:
    lc_connector(x, zc); cord(route_down(x, zc, 2.5 * U, 0, 0.34))
for i, (x, zc) in enumerate(sfp_ports):                         # SFP fibre cords from the switch, falling away
    lc_connector(x, zc)
    cord([Vector((x, -0.040, zc)), Vector((x, -0.058, zc - 0.004)) + jitter(0.001), Vector((x + R.uniform(-0.01, 0.01), -0.075, zc - 0.035)),
          Vector((x * 0.85 + R.uniform(-0.02, 0.02), -0.07 + R.uniform(-0.01, 0.01), -0.30))])
conn.obj("lcbodies", [M_CONN, M_PLAST2], bevel=0.0004)
boots.obj("boots", [M_BOOT], smooth_=True)
for i, mb in enumerate(dark):
    if mb.v: mb.obj("cords%d" % i, [JACKETS[i]], smooth_=True)

# a few non-filter cords also carry cyan/azure traffic: re-route chosen P0/P1 cords as pulse cords
extra = 0
for (x, zc), zm in [(ports0[2], -U / 2), (ports1[5], 2.5 * U), (ports0[8], -U / 2), (ports1[11], 2.5 * U), (ports2[6], 2.5 * U)]:
    pts = route_down(x, zc, zm, 0, 0.34); pts.reverse()          # u runs from the channel end toward the port
    S = R.uniform(0.32, 0.42)
    cord(pts, 0.0025, dict(pS=S, pn=R.choice([6, 7, 8]), poff=R.uniform(0, S), ptail=0.012, pbr=R.uniform(0.45, 0.8), ptype=extra % 2))
    extra += 1

AMBER_UF = None
for ci, (c, spec) in enumerate(pulse_cords):
    mb = MB(); us = mb.tube(c, lambda f, u: 0.0016, 10, 0)
    o = mb.obj("pulse%d" % ci, [M_PULSE], smooth_=True)
    for kk in ("pn", "pS", "poff", "ptail", "pbr", "ptype", "amber", "va", "uf", "ua0"): o[kk] = 0.0
    for kk, vv in spec.items(): o[kk] = float(vv)
    for ch, E, cc in filter_entries:
        if cc is c:
            j = min(range(len(c)), key=lambda i: (c[i] - E).length); uf = us[j]
            o["uf"] = uf - 0.0105                     # stops dead at the tip of the input strain-relief boot
            if spec.get("amber"):
                o["ua0"] = o["uf"] - spec["va"] * 5.0 * 0.62     # stops at 62% of its 5 s cycle
                AMBER_UF = (E, c[min(j + 3, len(c) - 1)])
    pass

# ------------------------------------------------------------------ the inline filter module
fm, fmd = MB(), MB()
Mf = Matrix((FW.to_4d(), FA.to_4d(), FT.to_4d(), (0, 0, 0, 1))).transposed(); Mf.translation = FC
Mf[3][3] = 1.0
hw, hl, ht = FWID / 2, FLEN / 2, FTH / 2
fm.box(-hw, hw, -hl + 0.004, hl - 0.004, -ht, ht * 0.15, 0, M=Mf)                         # body
fmd.box(-hw + 0.0006, hw - 0.0006, -hl + 0.0046, hl - 0.0046, ht * 0.15 + 0.0004, ht, 0, M=Mf)  # lid (seam between)
for sy in (-1, 1):                                                                            # end caps (darker)
    yb0, yb1 = sorted((sy * (hl - 0.0045), sy * hl))
    fm.box(-hw - 0.0005, hw + 0.0005, yb0, yb1, -ht - 0.0005, ht + 0.0005, 1, M=Mf)
fsc = MB()
for sx in (-1, 1):                                                                            # socket-head cap screws in the lid
    for sy in (-1, 1):
        p = Mf @ Vector((sx * (hw - 0.0032), sy * (hl - 0.0085), ht))
        fsc.tube([p - FT * 0.0004, p + FT * 0.0006], lambda f, u: 0.0017, 12, 0, cap=True)
        q = p + FT * 0.00065
        fsc.box(-0.0008, 0.0008, -0.0008, 0.0008, -0.0001, 0.00003, 1, M=Matrix.Translation(q) @ Mf.to_3x3().to_4x4())
fsc.obj("filterscrews", [M_STEEL, M_HOLE], smooth_=True)
# vent slots along the lid
for i in range(7):
    yy = -0.010 + i * 0.0033
    fmd.box(-hw + 0.007, hw - 0.007, yy - 0.0006, yy + 0.0006, ht - 0.0003, ht + 0.00002, 1, M=Mf)
# strain-relief boots on both faces, one per channel
for ch in range(4):
    off = (ch - 1.5) * 0.0074
    for sy in (-1, 1):
        a = FC + FW * off + FA * (sy * hl); b = a + FA * (sy * (0.010 if sy < 0 else 0.016))
        bb = MB(); bb.tube(catmull([a, b], 0.0006), lambda f, u: (0.0031 - 0.0014 * f) * (1.0 + 0.08 * math.sin(u * 2600.0) * (f > 0.12)), 14, 0)
        bb.obj("fboot%d%d" % (ch, sy > 0), [M_BOOT], smooth_=True)
fo = fm.obj("filter", [M_FILTER, M_FILTER2], bevel=0.0006); fo.modifiers["bv"].segments = 3
fd = fmd.obj("filterlid", [M_FILTER2, M_HOLE], bevel=0.0004)

# amber ring at the blocked channel's input face (glows when the pulse is stopped there)
M_RING = mat("ambering", "#000000", 0.4, 0, "#F59E0B", 0.0)
ring = MB()
offA = (AMBER_CH - 1.5) * 0.0074
ra = FC + FW * offA - FA * (hl + 0.0102)
ring.tube([ra - FA * 0.0003, ra + FA * 0.0006], lambda f, u: 0.0020, 20, 0)
ring.obj("ambering", [M_RING], smooth_=True)

# ------------------------------------------------------------------ cage: welded mesh between camera and rack, frame tube
M_MESH = worn(mat("cagemesh", "#2e2f33", 0.5, 0.5), 120.0, 0.4, 0.7, dust=0.3)
cage = MB(); YC = -0.226
for i in range(-8, 14):
    x = i * 0.05 + 0.012
    cage.tube([Vector((x, YC, -0.45)), Vector((x, YC, 0.50))], lambda f, u: 0.002, 8, 0)
for k in range(-9, 11):
    z = k * 0.05 + 0.021
    cage.tube([Vector((-0.42, YC - 0.004, z)), Vector((0.72, YC - 0.004, z))], lambda f, u: 0.002, 8, 0)
cage.box(0.405, 0.435, YC - 0.03, YC + 0.0, -0.45, 0.5, 0)                     # door frame tube at the right
cage.obj("cage", [M_MESH], smooth_=True)

# ------------------------------------------------------------------ neighbouring rack (far left, out of focus) + room
nb_, nl = MB(), MB()
for k in range(-6, 8):
    z0 = k * U * 2
    nb_.box(-0.95, -0.29, 0.03, 0.05, z0 + 0.001, z0 + 2 * U - 0.001, 0)
    for i in range(10):
        if R.random() < 0.55:
            x = -0.31 - R.uniform(0, 0.6); zz = z0 + R.uniform(0.01, 0.08)
            nl.box(x - 0.0015, x + 0.0015, 0.027, 0.03, zz - 0.001, zz + 0.001, R.randrange(3))
nb_.box(-3, 3, 0.25, 0.27, -2, 2, 0)                                           # back wall of the cage bay
nb_.obj("nrack", [M_POWDER])
nl.obj("nleds", [M_LEDC, M_LEDB, M_LEDW])
fl = MB(); fl.box(-3, 3, -3, 1, -0.62, -0.60, 0); fl.obj("floor", [worn(mat("floor", "#2c2d31", 0.4), 6.0, 0.25, 0.5)])

# ------------------------------------------------------------------ lights
def add_light(name, kind, loc, energy, col, size=0.01, aim=None, spot=None):
    l = bpy.data.lights.new(name, kind); l.energy = energy; l.color = col[:3]
    if kind == 'AREA': l.shape = 'RECTANGLE'; l.size, l.size_y = size if isinstance(size, tuple) else (size, size)
    else: l.shadow_soft_size = size
    if spot: l.spot_size = math.radians(spot[0]); l.spot_blend = spot[1]
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    if aim is not None:
        o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o

warm = (1.0, 0.83, 0.66)
add_light("key", 'SPOT', (-0.30, -0.42, 0.42), 180.0, warm, 0.006, aim=(0.02, -0.07, -0.01), spot=(22, 0.45))
add_light("rim", 'AREA', (0.06, -0.03, 0.34), 3.0, [0.75, 0.86, 1.0], (0.35, 0.06), aim=(0.03, -0.06, 0.0))
add_light("violet", 'AREA', (-0.55, 0.10, 0.25), 4.0, lin("#6A4BDC"), (0.5, 0.5), aim=(0.0, -0.05, 0.0))
add_light("bounce", 'AREA', (0.30, -0.25, -0.25), 1.5, lin("#3B82F6"), (0.3, 0.3), aim=(0.02, -0.08, -0.03))
amb = add_light("amberglow", 'POINT', tuple(ra - FA * 0.004 + FT * 0.003), 0.0, lin("#F59E0B"), 0.0015)

# ------------------------------------------------------------------ world: deep violet, faint
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes["Background"]; bg.inputs[0].default_value = lin("#0B0A2A"); bg.inputs[1].default_value = 0.10

# ------------------------------------------------------------------ camera: 60 mm macro, f/3.2; periodic dolly + rack focus
cam = bpy.data.cameras.new("cam"); cam.lens = 50; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = 3.2; cam.dof.aperture_blades = 7; cam.dof.aperture_rotation = math.radians(12)
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
TG0 = Vector((0.010, -0.075, -0.016))
DIR = Vector((0.60, -0.74, 0.32)).normalized()
P_FOCUS_PANEL = Vector((0.032, -0.024, 0.0222))
P_FOCUS_FILTER = FC - FA * (FLEN * 0.30) + FT * ht

def amber_env(t):
    """seconds since the amber pulse stopped -> glow at the blocked face (matches the shader's fade)"""
    tau = (t * 2.0) % 1.0; s = (tau - 0.62) * 5.0
    if s < 0: return 0.0
    rise = smooth(0.0, 0.12, s); return rise * max(0.0, 1.0 - s / 1.4) ** 2

def rack(t):
    """0 = focus on the panel ports, 1 = on the filter. Panel -> filter as the amber pulse arrives, back late."""
    return smooth(0.10, 0.27, t) * (1.0 - smooth(0.66, 0.86, t))

def cam_at(t):
    d = 0.285 + 0.075 * (1 - math.cos(TAU * t)) / 2                  # pull back to reveal the mesh, mid-loop
    right = DIR.cross(Vector((0, 0, 1))).normalized(); upv = right.cross(DIR).normalized()
    tg = TG0 + Vector((0.004 * math.sin(TAU * t), 0.0, 0.003 * math.sin(TAU * t + 1.0)))
    pos = tg + DIR * d + right * (0.010 * math.sin(TAU * t)) + upv * (0.004 * math.sin(TAU * t + 0.6))
    rot = (tg - pos).to_track_quat('-Z', 'Y').to_euler()
    w = rack(t); fp = P_FOCUS_PANEL.lerp(P_FOCUS_FILTER, w)
    fwd = (tg - pos).normalized(); fd = (fp - pos).dot(fwd)
    return pos, rot, fd

for f in range(0, NF + 3):
    t = (f - 1) / NF
    pos, rot, fd = cam_at(t)
    co.location = pos; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.keyframe_insert("dof.focus_distance", frame=f)
    e = amber_env(t)
    amb.data.energy = 0.30 * e; amb.data.keyframe_insert("energy", frame=f)
    st = M_RING.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]; st.default_value = 9.0 * e; st.keyframe_insert("default_value", frame=f)
for owner in (co, cam, amb.data, M_RING.node_tree): linearise(owner)

# ------------------------------------------------------------------ render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.06; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 1; cy.volume_bounces = 0
cy.transparent_max_bounces = 2; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0; cy.use_auto_tile = False; cy.seed = A.seed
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

# haze from the mist pass (scene-linear), violet-indigo, mixed in the compositor
sc.view_layers[0].use_pass_mist = True
ms = sc.world.mist_settings; ms.start = 0.30; ms.depth = 0.9; ms.falloff = 'QUADRATIC'
ng = bpy.data.node_groups.new("fog", 'CompositorNodeTree'); sc.compositing_node_group = ng
ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
Nn, Ll = ng.nodes, ng.links
rl = Nn.new('CompositorNodeRLayers'); out = Nn.new('NodeGroupOutput')
amt = Nn.new('ShaderNodeMapRange'); amt.inputs["To Max"].default_value = 0.7
Ll.new(rl.outputs["Mist"], amt.inputs["Value"])
mx = Nn.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MIX'
mx.inputs[7].default_value = [c * 0.18 for c in lin("#5a48c0")[:3]] + [1.0]
Ll.new(amt.outputs[0], mx.inputs[0]); Ll.new(rl.outputs["Image"], mx.inputs[6]); Ll.new(mx.outputs[2], out.inputs[0])

if A.norender:
    from bpy_extras.object_utils import world_to_camera_view
    for f in (1, 75, 100, 150, 225, 290, 300, 301):
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
        pts = dict(filter=FC, entry=ra, in7=ra - FA * 0.06, in16=ra - FA * 0.15, panelport=P_FOCUS_PANEL, port_left=Vector((-0.19, -0.03, 0.022)),
                   port_right=Vector((0.2, -0.03, 0.022)), mgr=Vector((0.03, -0.06, -0.022)), p2=Vector((0.03, -0.03, 0.155)))
        s = "  ".join("%s=(%.2f,%.2f)" % (k, *world_to_camera_view(sc, co, v)[:2]) for k, v in pts.items())
        print("f%d cam=%s fd=%.3f amber=%.2f  %s" % (f, tuple(round(c, 3) for c in co.location), cam.dof.focus_distance, amb.data.energy, s))
    nv = sum(len(o.data.vertices) for o in sc.objects if o.type == 'MESH'); print("verts", nv, "objects", len(sc.objects))
    raise SystemExit

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
