"""training-vs-inference: one enormous training pod burning at full load beside a field of small inference cabinets
that light up one request at a time. Path-traced in Blender Cycles, built from nothing by this script.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--shimmer on|off]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s) and loops seamlessly: every moving thing completes whole
cycles in 300 frames. The camera sways on one sine cycle; fan rotors turn a whole number of turns (linear F-curves,
linear extrapolation, so motion blur at the seam matches); the request pulses and the server lights are pure functions
of t = (frame-1)/30 with a whole number of pulse slots per loop (K below) and slot hashes taken modulo K.

Left: the training pod. A single long enclosure 4.6 m tall, its end face a wall of 60 spinning exhaust fans lit amber
from inside, its long side a wall of rack doors and amber status lights, with exhaust ducts rising to the roof deck. Hot
air shimmers in front of the fans (a camera-only refraction sheet with a looping noise normal).
Right: rows of small inference cabinets. Fibres run from the far wall along overhead ladder trays and drop into each
cabinet; cyan request pulses stream along them toward the camera, and when one arrives, one server in that cabinet
lights its cyan bar and fades. Colour is light, not paint: amber from the pod, cyan from fibres and server bars, cool
white pools from pendant spots, violet ambient and violet-blue mist.
"""
import argparse, math, os, random, time
import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--shimmer", choices=["on", "off"], default="off"); ap.add_argument("--seed", type=int, default=0)
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300

# request pulses: speed V (m/s), slot spacing LAM (m); V*10 s / LAM = K whole slots per loop
V, LAM = 3.6, 1.2
K = round(V * NF / FPS / LAM)
YW, ZT = 27.5, 3.75            # fibres leave the far wall at y=YW, run at height ZT, then drop into the cabinets
HC = 1.15                     # inference cabinet height
PX0, PX1, PY0, PY1, PH = -8.2, -1.3, 5.0, 30.0, 4.6      # training pod box

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

class G:
    """tiny shader-graph helper: numbers become default values, sockets become links"""
    def __init__(s, m): s.nt = m.node_tree; s.N = s.nt.nodes; s.L = s.nt.links; s.b = s.N.get("Principled BSDF")
    def put(s, v, sock):
        if v is None: return
        if isinstance(v, (int, float)): sock.default_value = v
        elif isinstance(v, (tuple, list)): sock.default_value = v
        else: s.L.new(v, sock)
    def m(s, op, a, b=None, c=None):
        n = s.N.new("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b, c)): s.put(v, n.inputs[i])
        return n.outputs[0]
    def node(s, t, **kw):
        n = s.N.new(t)
        for k, v in kw.items(): setattr(n, k, v)
        return n
    def wn(s, w):
        n = s.node("ShaderNodeTexWhiteNoise", noise_dimensions='1D'); s.put(w, n.inputs["W"]); return n.outputs["Value"]
    def sep(s, v):
        n = s.N.new("ShaderNodeSeparateXYZ"); s.L.new(v, n.inputs[0]); return n.outputs
    def noise(s, vec, scale, detail=2.0, rough=0.55):
        n = s.N.new("ShaderNodeTexNoise"); s.put(vec, n.inputs["Vector"]); n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough; return n.outputs[0]
    def mr(s, v, a, b, c, d, clamp=True):
        n = s.N.new("ShaderNodeMapRange"); n.clamp = clamp; s.put(v, n.inputs[0])
        for i, x in zip((1, 2, 3, 4), (a, b, c, d)): s.put(x, n.inputs[i])
        return n.outputs[0]
    def mix(s, f, a, b):
        n = s.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; s.put(f, n.inputs[0]); s.put(a, n.inputs[6]); s.put(b, n.inputs[7])
        return n.outputs[2]
    def coord(s, kind="Object"):
        return s.N.new("ShaderNodeTexCoord").outputs[kind]
    def pos(s):
        return s.N.new("ShaderNodeNewGeometry").outputs["Position"]

CLOCKS = []
def clock(g):
    n = g.N.new("ShaderNodeValue"); CLOCKS.append(n); return n.outputs[0]

def wear(m, scale=30.0, lo=0.35, hi=0.65, dust=0.0, dust_col="#55545a"):
    """roughness variation (scuffs, wipe marks), low-contrast tone mottling, dust on up-facing faces"""
    g = G(m); tc = g.coord("Object")
    nz = g.noise(tc, scale, 3.0, 0.6)
    g.L.new(g.mr(nz, 0.3, 0.72, lo, hi), g.b.inputs["Roughness"])
    base = tuple(g.b.inputs["Base Color"].default_value)
    tone = g.noise(tc, scale * 0.17, 2.0)
    col = g.mix(g.mr(tone, 0.3, 0.7, 0.0, 1.0), [c * 0.8 for c in base[:3]] + [1], [min(1, c * 1.2) for c in base[:3]] + [1])
    if dust:
        nrm = g.sep(g.N.new("ShaderNodeNewGeometry").outputs["Normal"])
        up = g.mr(nrm[2], 0.55, 0.95, 0.0, 1.0)
        k = g.m('MULTIPLY', g.m('MULTIPLY', up, g.mr(nz, 0.35, 0.7, 0.3, 1.0)), dust)
        col = g.mix(k, col, lin(dust_col))
    g.L.new(col, g.b.inputs["Base Color"])
    return m

def hole_mask(g, scale, radius, plane="XZ"):
    """1 inside the holes of a regular round-hole grid on a plane of object space (fract/length: no voronoi)"""
    p = g.sep(g.coord("Object")); a, b = {"YZ": (1, 2), "XY": (0, 1), "XZ": (0, 2)}[plane]
    com = g.N.new("ShaderNodeCombineXYZ"); g.L.new(p[a], com.inputs[0]); g.L.new(p[b], com.inputs[1])
    v = g.N.new("ShaderNodeVectorMath"); v.operation = 'SCALE'; v.inputs["Scale"].default_value = scale; g.L.new(com.outputs[0], v.inputs[0])
    fr = g.N.new("ShaderNodeVectorMath"); fr.operation = 'FRACTION'; g.L.new(v.outputs[0], fr.inputs[0])
    sb = g.N.new("ShaderNodeVectorMath"); sb.operation = 'SUBTRACT'; sb.inputs[1].default_value = (0.5, 0.5, 0.0); g.L.new(fr.outputs[0], sb.inputs[0])
    ln = g.N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; g.L.new(sb.outputs[0], ln.inputs[0])
    return g.mr(ln.outputs["Value"], radius + 0.03, radius - 0.03, 0.0, 1.0)

def far_fade(g, d0, d1):
    cd = g.N.new("ShaderNodeCameraData"); return g.mr(cd.outputs["View Distance"], d0, d1, 0.0, 1.0)

# ---------------- mesh builder ----------------
class MB:
    def __init__(s): s.v, s.f, s.mi, s.att = [], [], [], {}
    def add(s, verts, faces, m, **att):
        o = len(s.v); s.v += verts
        for f in faces: s.f.append(tuple(o + i for i in f)); s.mi.append(m)
        for k, val in att.items(): s.att.setdefault(k, []).extend([val] * len(verts))
        return s
    def box(s, x0, x1, y0, y1, z0, z1, m=0, **att):
        return s.add([(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)],
                     [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)], m, **att)
    def rod(s, a, b, r, m=0, n=6, **att):
        """n-gon prism from point a to point b (closed ends)"""
        a, b = Vector(a), Vector(b); d = (b - a).normalized()
        u = d.orthogonal().normalized(); w = d.cross(u)
        ring = [(math.cos(2 * math.pi * i / n) * u + math.sin(2 * math.pi * i / n) * w) * r for i in range(n)]
        verts = [tuple(a + q) for q in ring] + [tuple(b + q) for q in ring]
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        return s.add(verts, faces, m, **att)
    def ring(s, c, r, t, axis="y", m=0, seg=40, n=4):
        """torus-like ring of tube radius t around centre c, in the plane normal to axis"""
        verts = []
        for i in range(seg):
            a = 2 * math.pi * i / seg; ca, sa = math.cos(a), math.sin(a)
            for j in range(n):
                b = 2 * math.pi * j / n; rr = r + t * math.cos(b); h = t * math.sin(b)
                if axis == "y": verts.append((c[0] + rr * ca, c[1] + h, c[2] + rr * sa))
                else: verts.append((c[0] + rr * ca, c[1] + rr * sa, c[2] + h))
        faces = [(i * n + j, i * n + (j + 1) % n, ((i + 1) % seg) * n + (j + 1) % n, ((i + 1) % seg) * n + j) for i in range(seg) for j in range(n)]
        return s.add(verts, faces, m)
    def obj(s, name, mats, coll=None, bevel=0.0, smooth=False):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set("material_index", s.mi)
        for k, vals in s.att.items():
            if isinstance(vals[0], (tuple, list)):
                at = me.attributes.new(k, 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set("vector", [c for v in vals for c in v])
            else:
                at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set("value", vals)
        o = bpy.data.objects.new(name, me)
        (coll or sc.collection).objects.link(o)
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = True
        if bevel or smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        return o

def instance(coll, loc, rot=(0, 0, 0)):
    e = bpy.data.objects.new("i", None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = rot; sc.collection.objects.link(e); return e

def no_light_sampling(*ms):
    for m in ms: m.cycles.emission_sampling = 'NONE'

def lin_curves(obj):
    ad = obj.animation_data.action
    try: curves = ad.fcurves
    except AttributeError: curves = [fc for l in ad.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
    for fc in curves:
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'

# ---------------- request-pulse maths (shared by fibres and server lights) ----------------
def pulse_slot(g, key, d, T):
    """slot phase at path distance d: q = (V*T - d)/LAM + phi(key). Returns (fract, gate, slot hash)."""
    phi = g.wn(g.m('MULTIPLY_ADD', key, 0.37, 0.11))
    q = g.m('ADD', g.m('DIVIDE', g.m('SUBTRACT', g.m('MULTIPLY', T, V), d), LAM), phi)
    n = g.m('FLOOR', q); f = g.m('SUBTRACT', q, n)
    nm = g.m('FLOORED_MODULO', n, float(K))
    h1 = g.wn(g.m('MULTIPLY_ADD', nm, 1.618, g.m('MULTIPLY_ADD', key, 0.0137, 3.3)))
    h2 = g.wn(g.m('MULTIPLY_ADD', nm, 2.718, g.m('MULTIPLY_ADD', key, 0.0213, 7.7)))
    gate = g.m('GREATER_THAN', h1, 0.42)
    return f, gate, h2

def key_of(g, xy_vec):
    p = g.sep(xy_vec)
    return g.m('MULTIPLY_ADD', g.m('ROUND', g.m('MULTIPLY', p[0], 10.0)), 131.0, g.m('ROUND', g.m('MULTIPLY', p[1], 10.0)))

# ======================= materials =======================
M_FLOOR = mat("floor", "#6f6c69", 0.3)
def floor_shader(m):
    g = G(m); p = g.pos(); ps = g.sep(p)
    big = g.noise(p, 0.35, 3.0, 0.6); mid = g.noise(p, 2.2, 4.0, 0.6); fine = g.noise(p, 60.0, 2.0)
    col = g.mix(g.mr(big, 0.35, 0.65, 0, 1), lin("#4f4c4a"), lin("#7a7672"))
    col = g.mix(g.mr(mid, 0.55, 0.75, 0, 0.5), col, lin("#3d3a39"))                 # stains
    col = g.mix(g.mr(fine, 0.3, 0.7, 0, 0.25), col, lin("#8a8580"))                  # aggregate speckle
    # saw-cut joints every 3 m (dark, rough)
    jx = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', g.m('MULTIPLY_ADD', ps[0], 1 / 3.0, 0.5)), 0.5))
    jy = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', g.m('MULTIPLY_ADD', ps[1], 1 / 3.0, 0.5)), 0.5))
    j = g.mr(g.m('MINIMUM', jx, jy), 0.0012, 0.0024, 1.0, 0.0)
    col = g.mix(j, col, lin("#1c1b1b"))
    g.L.new(col, g.b.inputs["Base Color"])
    rough = g.mr(mid, 0.3, 0.7, 0.14, 0.5)
    rough = g.m('MAXIMUM', g.m('ADD', rough, g.mr(g.noise(p, 9.0, 3.0), 0.5, 0.8, 0.0, 0.25)), g.m('MULTIPLY', j, 0.9))
    g.L.new(rough, g.b.inputs["Roughness"])
    bm = g.N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.08; bm.inputs["Distance"].default_value = 0.002
    g.L.new(g.m('SUBTRACT', fine, j), bm.inputs["Height"]); g.L.new(bm.outputs[0], g.b.inputs["Normal"])
    return m
floor_shader(M_FLOOR)

M_PAINT = wear(mat("pod_paint", "#1c1d22", 0.5, 0.35), 14.0, 0.38, 0.7, dust=0.45)
M_PAINT2 = wear(mat("pod_paint2", "#2a2b31", 0.5, 0.3), 9.0, 0.35, 0.65, dust=0.3)
M_STEEL = wear(mat("steel", "#8d9098", 0.3, 1.0), 25.0, 0.22, 0.5)
M_GALV = wear(mat("galv", "#9a9ea6", 0.35, 1.0), 6.0, 0.25, 0.6, dust=0.35)
M_RUBBER = wear(mat("rubber", "#0d0d0f", 0.62), 30.0, 0.5, 0.75)
M_BLADE = mat("blade", "#101114", 0.35)
M_DUCT = wear(mat("duct", "#5e6168", 0.4, 0.9), 4.0, 0.3, 0.6, dust=0.5)
M_CEIL = wear(mat("deck", "#2a2b31", 0.6, 0.5), 3.0, 0.45, 0.75)
M_BEAM = wear(mat("beam", "#3b3d45", 0.5, 0.4), 6.0, 0.4, 0.7, dust=0.4)
M_WALL = wear(mat("wall", "#4a4744", 0.85), 1.5, 0.7, 0.9)
M_CAB = wear(mat("cab", "#16171c", 0.5, 0.4), 18.0, 0.4, 0.7, dust=0.55)
M_BLANK = mat("blank", "#121317", 0.6, 0.2)
M_HANDLE = mat("handle", "#c9ccd4", 0.25, 1.0)

def bezel(name, col, scale):
    m = mat(name, col, 0.4, 0.85); g = G(m)
    hole = hole_mask(g, scale, 0.33, "XZ")
    g.L.new(g.mix(hole, lin(col), (0.002, 0.002, 0.003, 1)), g.b.inputs["Base Color"])
    return m
M_BEZ = bezel("bezel", "#50535d", 210.0); M_BEZ2 = bezel("bezel2", "#23242b", 280.0)

# pod rack door: perforated steel; holes leak the amber interior light. Beyond ~6 m the holes are far below a pixel,
# so the leak fades to its average (no moire, no denoiser grain).
M_DOOR = mat("pod_door", "#18191e", 0.55, 0.45)
def pod_door(m):
    g = G(m); hole = hole_mask(g, 110.0, 0.34, "YZ")
    ff = far_fade(g, 4.0, 7.0)
    leak = g.m('ADD', g.m('MULTIPLY', hole, g.m('SUBTRACT', 1.0, ff)), g.m('MULTIPLY', ff, 0.36))
    p = g.pos()
    inner = g.mr(g.noise(p, 0.6, 2.0), 0.35, 0.7, 0.35, 1.0)                       # uneven heat inside
    ps = g.sep(p); vert = g.mr(ps[2], 0.3, 4.2, 0.5, 1.0)                              # hotter higher up
    g.L.new(g.mix(hole, lin("#18191e"), (0.01, 0.006, 0.002, 1)), g.b.inputs["Base Color"])
    g.b.inputs["Emission Color"].default_value = lin("#F59E0B")
    g.L.new(g.m('MULTIPLY', g.m('MULTIPLY', leak, inner), g.m('MULTIPLY', vert, 2.2)), g.b.inputs["Emission Strength"])
    nz = g.noise(g.coord("Object"), 12.0, 3.0); g.L.new(g.mr(nz, 0.3, 0.7, 0.4, 0.7), g.b.inputs["Roughness"])
pod_door(M_DOOR)

# pod amber status LEDs: always on (full load), fast loop-safe activity shimmer + slow breathing
M_PLED = mat("pod_led", "#000000", 0.4, 0.0, "#F59E0B", 1.0)
def pod_led(m):
    g = G(m); T = clock(g); ps = g.sep(g.pos())
    seed = g.m('MULTIPLY_ADD', g.m('ROUND', g.m('MULTIPLY', ps[1], 50)), 7.31, g.m('ROUND', g.m('MULTIPLY', ps[2], 50)))
    tick = g.m('FLOORED_MODULO', g.m('FLOOR', g.m('MULTIPLY', T, 12.0)), 120.0)       # 12 Hz ticks, 120 per loop
    fl = g.mr(g.wn(g.m('MULTIPLY_ADD', tick, 0.731, g.m('MULTIPLY', seed, 0.0191))), 0.0, 1.0, 0.55, 1.0)
    br = g.m('MULTIPLY_ADD', g.m('SINE', g.m('ADD', g.m('MULTIPLY', T, 2 * math.pi / 5.0), g.m('MULTIPLY', ps[1], 0.35))), 0.12, 0.88)
    gold = g.m('GREATER_THAN', g.wn(g.m('MULTIPLY', seed, 0.0071)), 0.93)
    g.L.new(g.mix(gold, lin("#F59E0B"), lin("#D9B13B")), g.b.inputs["Emission Color"])
    g.L.new(g.m('MULTIPLY', g.m('MULTIPLY', fl, br), 14.0), g.b.inputs["Emission Strength"])
pod_led(M_PLED)

# amber glow plane behind the fan wall (the pod's hot interior seen through the fans)
M_GLOW = mat("fan_glow", "#000000", 0.6, 0.0, "#F59E0B", 1.0)
def fan_glow(m):
    g = G(m); T = clock(g); p = g.pos(); ps = g.sep(p)
    nz = g.mr(g.noise(p, 1.7, 3.0), 0.3, 0.7, 0.45, 1.3)
    br = g.m('MULTIPLY_ADD', g.m('SINE', g.m('MULTIPLY', T, 2 * math.pi / 5.0)), 0.06, 1.0)
    vert = g.mr(ps[2], 0.4, 4.2, 0.7, 1.15)
    g.L.new(g.mix(g.mr(ps[2], 0.5, 4.2, 0.0, 1.0), lin("#F59E0B"), lin("#f7b347")), g.b.inputs["Emission Color"])
    g.L.new(g.m('MULTIPLY', g.m('MULTIPLY', nz, br), g.m('MULTIPLY', vert, 2.8)), g.b.inputs["Emission Strength"])
fan_glow(M_GLOW)

# fibre: dark translucent jacket; cyan request pulses travel along the path distance d = (YW - y) + (ZT - z)
M_FIB = mat("fibre", "#3d5560", 0.3, 0.0, "#22D3EE", 0.0)
def fibre(m):
    g = G(m); T = clock(g); ps = g.sep(g.pos())
    d = g.m('ADD', g.m('SUBTRACT', YW, ps[1]), g.m('SUBTRACT', ZT, ps[2]))
    at = g.N.new("ShaderNodeAttribute"); at.attribute_type = 'GEOMETRY'; at.attribute_name = "cab"
    key = key_of(g, at.outputs["Vector"])
    f, gate, h2 = pulse_slot(g, key, d, T)
    head = g.mr(f, 0.0, 0.006, 0.3, 1.0)                                           # soft head
    e = g.m('MULTIPLY', g.m('MULTIPLY', gate, g.m('EXPONENT', g.m('MULTIPLY', f, -LAM / 0.09))), head)
    g.L.new(g.mix(g.m('GREATER_THAN', h2, 0.8), lin("#22D3EE"), lin("#3B82F6")), g.b.inputs["Emission Color"])
    g.L.new(g.m('MULTIPLY_ADD', e, 16.0, 0.035), g.b.inputs["Emission Strength"])
fibre(M_FIB)

# inference server light bar: when a pulse reaches this cabinet, one server (chosen by the slot hash) lights and fades
NSLOT = 6
M_SBAR = mat("server_bar", "#000000", 0.4, 0.0, "#22D3EE", 0.0)
def server_bar(m):
    g = G(m); T = clock(g)
    oi = g.N.new("ShaderNodeObjectInfo"); loc = g.sep(oi.outputs["Location"])
    key = key_of(g, oi.outputs["Location"])
    Lj = g.m('ADD', g.m('SUBTRACT', YW, g.m('ADD', loc[1], 0.5)), ZT - (HC + 0.06))
    f, gate, h2 = pulse_slot(g, key, Lj, T)
    at = g.N.new("ShaderNodeAttribute"); at.attribute_type = 'GEOMETRY'; at.attribute_name = "slot"
    sel = g.m('FLOOR', g.m('MULTIPLY', h2, float(NSLOT)))
    match = g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', sel, at.outputs["Factor"])), 0.5)
    rise = g.mr(f, 0.0, 0.06, 0.0, 1.0)
    b = g.m('MULTIPLY', g.m('MULTIPLY', gate, match), g.m('MULTIPLY', rise, g.m('EXPONENT', g.m('MULTIPLY', f, -2.6))))
    g.L.new(g.m('MULTIPLY_ADD', b, 26.0, 0.35), g.b.inputs["Emission Strength"])
server_bar(M_SBAR)
M_SLED = mat("standby", "#000000", 0.4, 0.0, "#3B82F6", 6.0)
M_TOPLED = mat("top_ring", "#000000", 0.4, 0.0, "#22D3EE", 0.0)
def top_ring(m):     # the fibre entry ring on the cabinet roof also blinks on arrival (any server)
    g = G(m); T = clock(g); oi = g.N.new("ShaderNodeObjectInfo"); loc = g.sep(oi.outputs["Location"])
    key = key_of(g, oi.outputs["Location"])
    Lj = g.m('ADD', g.m('SUBTRACT', YW, g.m('ADD', loc[1], 0.5)), ZT - (HC + 0.06))
    f, gate, h2 = pulse_slot(g, key, Lj, T)
    b = g.m('MULTIPLY', gate, g.m('MULTIPLY', g.mr(f, 0.0, 0.05, 0.0, 1.0), g.m('EXPONENT', g.m('MULTIPLY', f, -3.5))))
    g.L.new(g.m('MULTIPLY_ADD', b, 18.0, 0.25), g.b.inputs["Emission Strength"])
top_ring(M_TOPLED)
M_LENS = mat("pendant_lens", "#000000", 0.4, 0.0, "#e9f1ff", 6.0)
no_light_sampling(M_PLED, M_GLOW, M_FIB, M_SBAR, M_SLED, M_TOPLED, M_LENS, M_DOOR)

# ======================= room =======================
mb = MB()
mb.box(-14, 14, -8, 30, -0.2, 0.0, 0)
mb.obj("floor", [M_FLOOR])
mb = MB()
mb.box(-14, 14, 29.0, 29.4, 0, 6.6, 0)                     # far wall
mb.box(-11.4, -11.0, -8, 30, 0, 6.6, 0); mb.box(12.0, 12.4, -8, 30, 0, 6.6, 0)
for y in range(-6, 30, 6):                                 # wall pilasters
    mb.box(-11.0, -10.6, y - 0.3, y + 0.3, 0, 6.6, 0); mb.box(11.6, 12.0, y - 0.3, y + 0.3, 0, 6.6, 0)
mb.obj("walls", [M_WALL])
# roof deck (corrugated) and steel beams
M_DECK = M_CEIL
g = G(M_DECK); wv = g.N.new("ShaderNodeTexWave"); wv.inputs["Scale"].default_value = 3.0; wv.wave_type = 'BANDS'; wv.bands_direction = 'X'
g.L.new(g.coord("Object"), wv.inputs["Vector"]); bm = g.N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 0.6
g.L.new(wv.outputs["Fac"], bm.inputs["Height"]); g.L.new(bm.outputs[0], g.b.inputs["Normal"])
mb = MB(); mb.box(-14, 14, -8, 30, 6.6, 6.7, 0); mb.obj("deck", [M_DECK])
mb = MB()
for y in range(-6, 30, 3):                                 # I-beams across the hall
    mb.box(-14, 14, y - 0.09, y + 0.09, 6.0, 6.02, 0); mb.box(-14, 14, y - 0.09, y + 0.09, 6.58, 6.6, 0); mb.box(-14, 14, y - 0.006, y + 0.006, 6.02, 6.58, 0)
for x in (-9.0, -4.5, 0.0, 4.5, 9.0):                      # purlins
    mb.box(x - 0.05, x + 0.05, -8, 30, 6.42, 6.58, 0)
mb.obj("beams", [M_BEAM], bevel=0.004)
# sprinkler mains and conduit (grey), busway
mb = MB()
for x in (-6.0, 2.5, 7.0):
    mb.rod((x, -8, 5.75), (x, 29, 5.75), 0.05, 0, 10)
    for y in range(-6, 29, 3): mb.rod((x, y, 5.75), (x, y, 5.45), 0.012, 0, 6); mb.box(x - 0.02, x + 0.02, y - 0.02, y + 0.02, 5.4, 5.45, 1)
mb.obj("pipes", [M_GALV, M_STEEL], smooth=True)

# ======================= training pod =======================
pod = MB()
pod.box(PX0, PX1, PY0, PY1, 0.0, 0.12, 1)                                   # plinth
pod.box(PX0 + 0.05, PX1 - 0.05, PY0 + 0.32, PY1, 0.12, PH - 0.05, 0)        # body (fan plenum in front of it)
pod.box(PX0, PX1, PY0, PY1, PH - 0.18, PH, 1)                               # roof cornice
pod.box(PX0 + 0.3, PX1 - 0.3, PY0 + 0.3, PY1 - 0.3, PH, PH + 0.06, 0)       # roof plate
# end face frame around the fan wall
fx0, fz0, NFX, NFZ, FP = -7.85, 0.42, 11, 7, 0.6
pod.box(PX0, PX1, PY0 - 0.06, PY0 + 0.02, 0.12, fz0 - 0.02, 1)
pod.box(PX0, PX1, PY0 - 0.06, PY0 + 0.02, fz0 + NFZ * FP + 0.02, PH - 0.18, 1)
pod.box(PX0, fx0 - 0.02, PY0 - 0.06, PY0 + 0.02, 0.12, PH - 0.18, 1)
pod.box(fx0 + NFX * FP + 0.02, PX1, PY0 - 0.06, PY0 + 0.02, 0.12, PH - 0.18, 1)
# side face: rack doors with posts; LED columns on every post
NDOOR = int((PY1 - PY0 - 0.4) / 0.62)
doors = MB(); leds = MB()
for i in range(NDOOR):
    y0 = PY0 + 0.3 + i * 0.62
    pod.box(PX1 - 0.05, PX1 + 0.03, y0 - 0.03, y0 + 0.03, 0.12, PH - 0.18, 1)        # post
    doors.box(PX1 - 0.02, PX1 + 0.01, y0 + 0.04, y0 + 0.58, 0.22, PH - 0.3, 0)
    pod.box(PX1 + 0.01, PX1 + 0.03, y0 + 0.08, y0 + 0.1, 1.6, 2.1, 2)               # handle
    for k in range(40):
        z = 0.35 + k * 0.096
        if random.Random(i * 97 + k).random() < 0.9:
            leds.box(PX1 + 0.03, PX1 + 0.036, y0 - 0.006, y0 + 0.006, z, z + 0.012, 0)
pod.box(PX1 - 0.05, PX1 + 0.03, PY0 + 0.3 + NDOOR * 0.62 - 0.03, PY0 + 0.3 + NDOOR * 0.62 + 0.03, 0.12, PH - 0.18, 1)
# roof: two exhaust ducts to the deck, a cable tray and power drops
for xc, yc in ((-6.2, 8.5), (-3.4, 14.5), (-6.0, 21.0)):
    pod.box(xc - 0.6, xc + 0.6, yc - 0.6, yc + 0.6, PH + 0.06, 6.0, 3)
    for z in (PH + 0.4, PH + 0.9, 5.4):
        pod.box(xc - 0.63, xc + 0.63, yc - 0.63, yc + 0.63, z, z + 0.05, 3)            # duct flanges
for xc in (-2.3, -2.0):
    pod.rod((xc, PY0 + 1.0, PH + 0.06), (xc, PY0 + 1.0, 5.2), 0.035, 4, 10)
    pod.rod((xc, PY0 + 1.0, 5.2), (xc, PY1, 5.2), 0.035, 4, 10)
pod.box(-7.6, -7.2, PY0 + 0.4, PY1, PH + 0.06, PH + 0.16, 2)
pod.obj("pod", [M_PAINT, M_PAINT2, M_STEEL, M_DUCT, M_RUBBER], bevel=0.006)
doors.obj("pod_doors", [M_DOOR])
leds.obj("pod_leds", [M_PLED])

# fan wall: housings (static, one mesh), rotors (instanced, animated), amber glow behind
fh = MB(); SEG = 32; R0 = 0.27
BLANKED = {(2, 1), (7, 4), (9, 0), (4, 6)}            # dead / blanked-off fan modules break the grid
for ix in range(NFX):
    for iz in range(NFZ):
        cx, cz = fx0 + (ix + 0.5) * FP, fz0 + (iz + 0.5) * FP; y = PY0 - 0.04
        if (ix, iz) in BLANKED:
            fh.box(cx - FP / 2 + 0.004, cx + FP / 2 - 0.004, y - 0.01, y + 0.01, cz - FP / 2 + 0.004, cz + FP / 2 - 0.004, 2)
            for k in range(9): fh.box(cx - 0.22, cx + 0.22, y - 0.016, y - 0.01, cz - 0.2 + k * 0.05, cz - 0.185 + k * 0.05, 1)
            continue
        verts, faces = [], []
        for s in range(SEG):
            a = 2 * math.pi * s / SEG; ca, sa = math.cos(a), math.sin(a)
            m_ = max(abs(ca), abs(sa)); hx = FP / 2 - 0.004
            verts += [(cx + R0 * ca, y, cz + R0 * sa), (cx + hx * ca / m_, y, cz + hx * sa / m_)]
        for s in range(SEG):
            a0, a1 = 2 * s, 2 * ((s + 1) % SEG); faces.append((a0, a1, a1 + 1, a0 + 1))
        fh.add(verts, faces, 0)
        sh = [(cx + R0 * math.cos(2 * math.pi * s / SEG), y + dy, cz + R0 * math.sin(2 * math.pi * s / SEG)) for dy in (0.0, 0.16) for s in range(SEG)]
        fh.add(sh, [(s, (s + 1) % SEG, SEG + (s + 1) % SEG, SEG + s) for s in range(SEG)], 0)
        for r in (0.1, 0.17, 0.24):                                                    # finger guard
            fh.ring((cx, y - 0.025, cz), r, 0.0025, "y", 1, 36, 4)
        for a in (0.4, 0.4 + math.pi / 2, 0.4 + math.pi, 0.4 + 1.5 * math.pi):
            fh.rod((cx + 0.04 * math.cos(a), y - 0.025, cz + 0.04 * math.sin(a)), (cx + R0 * math.cos(a), y - 0.025, cz + R0 * math.sin(a)), 0.003, 1, 4)
        fh.ring((cx, y - 0.025, cz), 0.04, 0.004, "y", 1, 16, 4)
        for a in (0.0, 2.1, 4.2):                                                      # motor struts at the back
            fh.rod((cx + 0.06 * math.cos(a), y + 0.13, cz + 0.06 * math.sin(a)), (cx + R0 * math.cos(a), y + 0.13, cz + R0 * math.sin(a)), 0.008, 2, 4)
fh.obj("fan_housings", [M_PAINT, M_STEEL, M_PAINT2], smooth=False)
mb = MB(); mb.box(fx0, fx0 + NFX * FP, PY0 + 0.26, PY0 + 0.28, fz0, fz0 + NFZ * FP, 0); mb.obj("fan_glow", [M_GLOW])

rotor_c = bpy.data.collections.new("rotor"); rb = MB()
rb.rod((0, 0.03, 0), (0, 0.11, 0), 0.075, 0, 16)
for bi in range(7):
    a0 = 2 * math.pi * bi / 7; verts = []
    for ri, r in enumerate((0.078, 0.14, 0.2, 0.262)):
        sw = 0.33 + 0.12 * ri; sk = 0.08 * ri                                          # widening, skewed blades
        for t, dy in ((-sw / 2, 0.05), (sw / 2, -0.01)):
            a = a0 + sk + t; verts.append((r * math.cos(a), 0.07 + dy * (1 - 0.15 * ri), r * math.sin(a)))
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(3)]
    rb.add(verts, faces, 0)
rb.obj("rotor", [M_BLADE], rotor_c, smooth=True)
rr = random.Random(5)
for ix in range(NFX):
    for iz in range(NFZ):
        if (ix, iz) in BLANKED: continue
        e = instance(rotor_c, (fx0 + (ix + 0.5) * FP, PY0 - 0.04, fz0 + (iz + 0.5) * FP))
        ph = rr.random() * 2 * math.pi; rev = rr.choice([38, 40, 42, 44, 46])        # whole turns per loop
        e.rotation_euler = (0, ph, 0); e.keyframe_insert("rotation_euler", index=1, frame=1)
        e.rotation_euler = (0, ph - 2 * math.pi * rev, 0); e.keyframe_insert("rotation_euler", index=1, frame=NF + 1)
        lin_curves(e)

# heat shimmer: camera-only refraction sheet in front of the fans with a looping, rising noise normal
if A.shimmer == "on":
    ms = bpy.data.materials.new("shimmer"); ms.use_nodes = True; g = G(ms); g.N.remove(g.b)
    T = clock(g); p = g.coord("Object")
    def drift(tt):
        v = g.N.new("ShaderNodeVectorMath"); v.operation = 'ADD'; g.L.new(p, v.inputs[0])
        cz = g.N.new("ShaderNodeCombineXYZ"); g.put(g.m('MULTIPLY', tt, -0.55), cz.inputs[2]); g.put(g.m('MULTIPLY', tt, 0.08), cz.inputs[0])
        g.L.new(cz.outputs[0], v.inputs[1]); return g.noise(v.outputs[0], 3.2, 3.0, 0.6)
    a = g.m('DIVIDE', T, NF / FPS)
    hgt = g.m('ADD', g.m('MULTIPLY', drift(T), g.m('SUBTRACT', 1.0, a)), g.m('MULTIPLY', drift(g.m('SUBTRACT', T, NF / FPS)), a))
    bm = g.N.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = 1.0; bm.inputs["Distance"].default_value = 0.05
    g.L.new(hgt, bm.inputs["Height"])
    rf = g.N.new("ShaderNodeBsdfRefraction"); rf.inputs["IOR"].default_value = 1.035; rf.inputs["Roughness"].default_value = 0.0
    rf.inputs["Color"].default_value = (1, 1, 1, 1); g.L.new(bm.outputs[0], rf.inputs["Normal"])
    tr = g.N.new("ShaderNodeBsdfTransparent"); ps = g.sep(g.coord("Generated"))
    edge = g.m('MULTIPLY', g.mr(ps[0], 0.0, 0.15, 0, 1), g.mr(ps[0], 1.0, 0.85, 0, 1))
    edge = g.m('MULTIPLY', edge, g.m('MULTIPLY', g.mr(ps[2], 0.0, 0.1, 0, 1), g.mr(ps[2], 1.0, 0.7, 0, 1)))
    mx = g.N.new("ShaderNodeMixShader"); g.L.new(edge, mx.inputs[0]); g.L.new(tr.outputs[0], mx.inputs[1]); g.L.new(rf.outputs[0], mx.inputs[2])
    g.L.new(mx.outputs[0], g.N["Material Output"].inputs["Surface"])
    mb = MB(); mb.box(fx0 - 0.2, fx0 + NFX * FP + 0.2, PY0 - 0.5, PY0 - 0.499, 0.2, PH + 0.6, 0)
    so = mb.obj("shimmer", [ms])
    so.visible_shadow = False; so.visible_diffuse = False; so.visible_glossy = False; so.visible_transmission = False

# ======================= inference field =======================
NCOL, NROW, CW, RP, RY0 = 14, 7, 0.62, 2.3, 4.6
def cab_x(c): return 0.95 + c * CW
def cab_y(r): return RY0 + r * RP

CAB_MATS = [M_CAB, M_BEZ, M_BEZ2, M_HANDLE, M_BLANK, M_SBAR, M_SLED, M_TOPLED, M_RUBBER]
# MB.add only records attributes for the parts that pass them; give every vertex a slot value
class MBS(MB):
    def add(s, verts, faces, m, **att):
        att.setdefault("slot", -10.0); return MB.add(s, verts, faces, m, **att)
def build_cab(seed):
    r = random.Random(seed); mb = MBS(); B = mb.box
    B(-0.3, 0.3, 0.03, 1.0, 0.06, HC, 0); B(-0.29, 0.29, 0.05, 0.95, 0.0, 0.06, 8)
    B(-0.3, -0.268, 0.0, 0.03, 0.06, HC, 0); B(0.268, 0.3, 0.0, 0.03, 0.06, HC, 0); B(-0.3, 0.3, 0.0, 0.03, HC - 0.05, HC, 0)
    B(-0.3, 0.3, 0.0, 0.03, 0.06, 0.1, 0)
    z, slot = 0.1, 0
    while z < HC - 0.06:
        u = r.choice([2, 2, 3, 4]); h = u * 0.0445
        if z + h > HC - 0.05: h = HC - 0.05 - z
        if h < 0.04: break
        if r.random() < 0.14 or h < 0.08: B(-0.262, 0.262, 0.004, 0.03, z + 0.001, z + h - 0.001, 4)
        else:
            B(-0.24, 0.24, -0.004, 0.026, z + 0.002, z + h - 0.002, 1 if r.random() < 0.55 else 2)
            B(-0.262, -0.24, -0.012, 0.03, z + 0.003, z + h - 0.003, 3); B(0.24, 0.262, -0.012, 0.03, z + 0.003, z + h - 0.003, 3)
            bw = r.choice([0.22, 0.3, 0.4])
            B(-0.2, -0.2 + bw, -0.009, -0.003, z + h - 0.016, z + h - 0.01, 5, slot=float(slot))
            for k in range(r.randint(1, 3)):
                xx = 0.2 - k * 0.014; B(xx, xx + 0.006, -0.009, -0.003, z + 0.012, z + 0.018, 6)
            slot += 1
        z += h
    B(-0.1, 0.1, 0.42, 0.58, HC, HC + 0.06, 8)
    B(-0.05, 0.05, 0.47, 0.53, HC + 0.06, HC + 0.064, 7)
    for k in range(r.randint(2, 4)):
        xx = -0.2 + k * 0.1; mb.rod((xx, 0.97, HC), (xx, 0.97, HC + 0.5 + 0.1 * k), 0.008, 8, 6)
    coll = bpy.data.collections.new("cab%d" % seed)
    mb.obj("cab%d" % seed, CAB_MATS, coll, bevel=0.0012)
    return coll

CABS = [build_cab(s) for s in range(7)]
rr = random.Random(11); PRESENT = []
for r_ in range(NROW):
    for c in range(NCOL):
        if rr.random() < 0.05: continue
        instance(CABS[rr.randrange(len(CABS))], (cab_x(c), cab_y(r_), 0.0)); PRESENT.append((c, r_))

# fibres: one per cabinet; along the column's ladder tray at ZT from the far wall, then down into the entry box
fb = MB(); tray = MB()
for (c, r_) in PRESENT:
    x, y = cab_x(c), cab_y(r_); off = (r_ - (NROW - 1) / 2) * 0.016
    cab = (x, y, 0.0)
    fb.rod((x + off, YW, ZT), (x + off, y + 0.5, ZT), 0.0065, 0, 6, cab=cab)
    fb.rod((x + off, y + 0.5, ZT), (x + off * 0.3, y + 0.5, HC + 0.06), 0.0065, 0, 6, cab=cab)
fb.obj("fibres", [M_FIB], smooth=True)
for c in range(NCOL):
    x = cab_x(c)
    tray.box(x - 0.08, x - 0.07, RY0 - 0.6, YW, ZT - 0.03, ZT + 0.03, 0); tray.box(x + 0.07, x + 0.08, RY0 - 0.6, YW, ZT - 0.03, ZT + 0.03, 0)
    yy = RY0 - 0.6
    while yy < YW:
        tray.box(x - 0.07, x + 0.07, yy, yy + 0.012, ZT - 0.03, ZT - 0.018, 0); yy += 0.3
    for yy in [RY0 - 0.5 + 1.8 * k for k in range(int((YW - RY0) / 1.8) + 1)]:
        tray.rod((x - 0.085, yy, ZT - 0.03), (x - 0.085, yy, 6.0), 0.005, 1, 6); tray.rod((x + 0.085, yy, ZT - 0.03), (x + 0.085, yy, 6.0), 0.005, 1, 6)
        tray.box(x - 0.1, x + 0.1, yy - 0.02, yy + 0.02, ZT - 0.05, ZT - 0.03, 0)
tray.obj("trays", [M_GALV, M_STEEL])
mb = MB(); mb.box(0.4, 9.5, YW, 29.0, ZT - 0.2, ZT + 0.25, 0); mb.obj("fibre_entry", [M_PAINT2], bevel=0.01)

# ======================= lights =======================
def light(kind, name, loc, rot, energy, col, **kw):
    l = bpy.data.lights.new(name, kind); l.energy = energy; l.color = col[:3]
    for k, v in kw.items(): setattr(l, k, v)
    o = bpy.data.objects.new(name, l); o.location = loc; o.rotation_euler = rot; sc.collection.objects.link(o); return o

AMB = lin("#F59E0B"); COOL = (0.82, 0.9, 1.0); WARMW = (1.0, 0.84, 0.66)
# heat glow from the fan wall onto the floor in front of the pod
fl_ = light('AREA', "fanglow", ((fx0 + fx0 + NFX * FP) / 2, PY0 - 0.35, 1.3), (math.radians(-55), 0, 0), 700, AMB,
      shape='RECTANGLE', size=NFX * FP, size_y=1.2, spread=math.radians(90))
fl_.visible_camera = False; fl_.visible_glossy = False; fl_.visible_transmission = False
# pendant spots over the inference field: strong pools with falloff
pend = MB()
for x in (2.6, 6.8):
    for y in (4.9, 9.7, 14.5, 19.3):
        light('SPOT', "pend", (x, y, 5.0), (0, 0, 0), 1500, COOL, spot_size=math.radians(62), spot_blend=0.75, shadow_soft_size=0.12)
        pend.rod((x, y, 5.0), (x, y, 5.32), 0.11, 0, 16); pend.rod((x, y, 5.32), (x, y, 6.0), 0.006, 1, 6)
        pend.add([(x + 0.09 * math.cos(a), y + 0.09 * math.sin(a), 4.995) for a in [2 * math.pi * i / 16 for i in range(16)]], [tuple(range(16))], 2)
pend.obj("pendants", [M_PAINT, M_STEEL, M_LENS], smooth=True)
# grazing warm-white spots down the pod's long side (shows panel texture, pools in the aisle)
for y in (8.0, 15.0, 22.0):
    d = Vector((PX1 - 0.3, y + 1.0, 1.0)) - Vector((0.2, y, 5.4))
    light('SPOT', "podkey", (0.2, y, 5.4), d.to_track_quat('-Z', 'Y').to_euler(), 700, WARMW, spot_size=math.radians(50), spot_blend=0.8, shadow_soft_size=0.15)
# violet ambient from the roof (keeps the shadows in the brand) and an azure back light at the far wall
vl_ = light('AREA', "violet", (0.0, 12.0, 6.3), (0, 0, 0), 1400, lin("#6a4fd0"), shape='RECTANGLE', size=20.0, size_y=30.0)
bk_ = light('AREA', "back", (2.0, 28.6, 3.0), (math.radians(-90), 0, 0), 700, lin("#3B82F6"), shape='RECTANGLE', size=22.0, size_y=5.0)
for o_ in (vl_, bk_): o_.visible_camera = False; o_.visible_glossy = False

# ======================= world =======================
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes["Background"]; bg.inputs[0].default_value = lin("#0B0A2A"); bg.inputs[1].default_value = 0.25

# ======================= camera =======================
cam = bpy.data.cameras.new("cam"); cam.lens = 30; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.focus_distance = 11.0; cam.dof.aperture_fstop = 1.6; cam.dof.aperture_blades = 7; cam.dof.aperture_ratio = 1.0
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
C0 = Vector((0.55, -3.2, 2.95)); TGT = Vector((0.5, 14.0, 1.2))
for f in range(-2, NF + 4):
    th = 2 * math.pi * (f - 1) / NF
    p = C0 + Vector((0.42 * math.sin(th), 0.3 * (math.cos(th) - 1), 0.06 * math.sin(2 * th)))
    t = TGT + Vector((0.25 * math.sin(th), 0, 0))
    co.location = p; co.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f)
lin_curves(co)

# ======================= render settings =======================
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.07; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 2; cy.volume_bounces = 0
cy.transparent_max_bounces = 4; cy.caustics_reflective = cy.caustics_refractive = False
cy.use_fast_gi = True; cy.fast_gi_method = 'REPLACE'; sc.world.light_settings.ao_factor = 1.0; sc.world.light_settings.distance = 3.0
cy.ao_bounces_render = 1
cy.sample_clamp_indirect = 6.0; cy.use_auto_tile = False; cy.seed = A.seed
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

# compositor: violet-blue depth haze from the mist pass, a touch of lateral dispersion, soft vignette
sc.view_layers[0].use_pass_mist = True
ms_ = sc.world.mist_settings; ms_.start = 3.0; ms_.depth = 34.0; ms_.falloff = 'QUADRATIC'
ng = bpy.data.node_groups.new("grade", 'CompositorNodeTree'); sc.compositing_node_group = ng
ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
Nn, Ll = ng.nodes, ng.links
rl = Nn.new('CompositorNodeRLayers'); out = Nn.new('NodeGroupOutput')
amt = Nn.new('ShaderNodeMapRange'); amt.inputs["To Max"].default_value = 0.82; Ll.new(rl.outputs["Mist"], amt.inputs["Value"])
mx = Nn.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MIX'
mx.inputs[7].default_value = [c * 0.32 for c in lin("#5a4cc0")[:3]] + [1.0]
Ll.new(amt.outputs[0], mx.inputs[0]); Ll.new(rl.outputs["Image"], mx.inputs[6])
last = mx.outputs[2]
try:
    ld = Nn.new('CompositorNodeLensdist'); ld.inputs["Dispersion"].default_value = 0.006
    Ll.new(last, ld.inputs["Image"]); last = ld.outputs[0]
except Exception as e: print("lensdist skipped:", e)
try:
    el = Nn.new('CompositorNodeEllipseMask'); el.inputs["Size"].default_value = (1.25, 1.15)
    bl = Nn.new('CompositorNodeBlur'); bl.inputs["Size"].default_value = (max(4, W // 6), max(4, W // 6)) if hasattr(bl.inputs["Size"].default_value, "__len__") else max(4, W // 6)
    Ll.new(el.outputs[0], bl.inputs["Image"])
    vg = Nn.new('ShaderNodeMapRange'); vg.inputs["To Min"].default_value = 0.72; Ll.new(bl.outputs[0], vg.inputs["Value"])
    mul = Nn.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs[0].default_value = 1.0
    Ll.new(last, mul.inputs[6]); Ll.new(vg.outputs[0], mul.inputs[7]); last = mul.outputs[2]
except Exception as e: print("vignette skipped:", e)
Ll.new(last, out.inputs[0])

# ======================= render =======================
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    for n in CLOCKS: n.outputs[0].default_value = (f - 1) / FPS
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
