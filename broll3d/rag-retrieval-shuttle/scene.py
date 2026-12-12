"""rag-retrieval-shuttle: an automated storage-and-retrieval aisle, path-traced in Blender Cycles. Built from nothing.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s) and loops seamlessly: every animated value is a function
of t = ((frame - 1) / 30) mod 10, keyed on every frame from -2 to 303 with linear interpolation, so frame 301 == frame 1
(motion blur at the loop point included).
--preview : 640x360, 12 samples (look-dev). Run every render through the shared lock:
  flock /home/user/broll3d/cycles.lock python3 scene.py ...

What is seen: a tall, narrow aisle of galvanised pallet-style shelving filled with sheet-steel storage bins (blank label
cards). A multi-level shuttle runs on worn steel rails at the third level: its telescopic arms reach into the left rack,
draw out one bin that glows gold inside, the shuttle carries it toward camera, pauses, returns and pushes it back.
Other shuttles idle and shift further down the aisle. Colour is light: cyan linear LED fixtures under the beams and
cool overhead lines, a violet ambient haze, amber/cyan status LEDs on the shuttles, gold from inside the one bin.
"""
import argparse, math, os, random, time
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=96)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--exposure", type=float, default=0.0); ap.add_argument("--no-post", action="store_true")
ap.add_argument("--build-only", action="store_true"); ap.add_argument("--frames", default="", help="comma list, overrides --start/--end")
A = ap.parse_args()
if A.preview: A.res, A.samples = "640x360", 12
W, H = (int(v) for v in A.res.split("x"))

FPS, NF, SEC = 30, 300, 10.0
BAY = 1.9                      # bay length along the aisle (upright centre to upright centre)
K0, K1 = -2, 22                # bays k0..k1-1  -> y from -3.8 to 41.8
NLEV = 16; Z0 = 0.15; DZ = 0.42  # shelf levels: z_l = Z0 + l * DZ
XF = 0.50                      # rack front face (aisle half width)
BIN_X = 0.82                   # bin centre distance from aisle centre when stored
SL = 2                         # shuttle level
SLOT_OFF = [0.284, 0.728, 1.172, 1.616]
K_GOLD, I_GOLD = 3, 3
Y_FAR = K_GOLD * BAY + SLOT_OFF[I_GOLD]          # 7.316
Y_NEAR = 2.15
zl = lambda l: Z0 + l * DZ

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0, aniso=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    if aniso: b.inputs["Anisotropic"].default_value = aniso
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

def nodes(m):
    nt = m.node_tree; return nt, nt.nodes, nt.links, nt.nodes["Principled BSDF"]

def noise(N, L, vec, scale, detail=6.0, rough=0.6):
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
    if vec is not None: L.new(vec, n.inputs["Vector"])
    return n.outputs[0]

def mrange(N, L, src, a, b, c, d, clamp=True):
    r = N.new("ShaderNodeMapRange"); r.inputs[1].default_value = a; r.inputs[2].default_value = b
    r.inputs[3].default_value = c; r.inputs[4].default_value = d; r.clamp = clamp; L.new(src, r.inputs[0]); return r.outputs[0]

def mixc(N, L, fac, ca, cb):
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'
    for i, c in ((6, ca), (7, cb)):
        if isinstance(c, (list, tuple)): mx.inputs[i].default_value = c
        else: L.new(c, mx.inputs[i])
    if isinstance(fac, (int, float)): mx.inputs[0].default_value = fac
    else: L.new(fac, mx.inputs[0])
    return mx.outputs[2]

def math_(N, L, op, a, b=None):
    m = N.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[0]

def world_pos(N):
    return N.new("ShaderNodeNewGeometry").outputs["Position"]

def wear(m, scale=30.0, lo=0.3, hi=0.6, grime=0.0, grime_col="#3a3a3e", world=True):
    """roughness variation (smudges, wipe marks) + optional grime in the low-frequency noise"""
    nt, N, L, b = nodes(m)
    vec = world_pos(N) if world else N.new("ShaderNodeTexCoord").outputs["Object"]
    nz = noise(N, L, vec, scale)
    L.new(mrange(N, L, nz, 0.35, 0.7, lo, hi), b.inputs["Roughness"])
    if grime:
        g = noise(N, L, vec, scale * 0.15, 4.0, 0.5)
        f = mrange(N, L, g, 0.45, 0.75, 0.0, grime)
        L.new(mixc(N, L, f, tuple(b.inputs["Base Color"].default_value), lin(grime_col)), b.inputs["Base Color"])
    return m

def hole_mask(nt, scale, radius, plane="YZ", aspect=1.0):
    """1 inside the holes of a regular grid (zero-randomness voronoi) on a plane of object space; aspect>1 = slots"""
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); com = N.new("ShaderNodeCombineXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    a, b = {"YZ": (1, 2), "XY": (0, 1), "XZ": (0, 2)}[plane]
    L.new(sep.outputs[a], com.inputs[0]); L.new(math_(N, L, 'DIVIDE', sep.outputs[b], aspect), com.inputs[1])
    v = N.new("ShaderNodeTexVoronoi"); v.voronoi_dimensions = '2D'; v.inputs["Scale"].default_value = scale
    v.inputs["Randomness"].default_value = 0.0; L.new(com.outputs[0], v.inputs["Vector"])
    return mrange(N, L, v.outputs["Distance"], radius + 0.03, radius - 0.03, 0.0, 1.0)

def perforate(m, scale, radius, plane, aspect=1.0, depth=0.0015):
    nt, N, L, b = nodes(m)
    hole = hole_mask(nt, scale, radius, plane, aspect)
    base = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else tuple(b.inputs["Base Color"].default_value)
    L.new(mixc(N, L, hole, base, (0.003, 0.003, 0.004, 1)), b.inputs["Base Color"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.8; bump.inputs["Distance"].default_value = depth
    L.new(math_(N, L, 'SUBTRACT', 1.0, hole), bump.inputs["Height"]); L.new(bump.outputs[0], b.inputs["Normal"])
    return m

class MB:
    def __init__(s): s.v, s.f, s.mi = [], [], []
    def box(s, x0, x1, y0, y1, z0, z1, m=0):
        x0, x1 = min(x0, x1), max(x0, x1); y0, y1 = min(y0, y1), max(y0, y1); z0, z1 = min(z0, z1), max(z0, z1)
        o = len(s.v)
        s.v += [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            s.f.append(tuple(o + i for i in f)); s.mi.append(m)
    def cyl(s, cx, cy, cz, r, half, axis='x', n=16, m=0):
        o = len(s.v); ring = []
        for side in (-1, 1):
            for k in range(n):
                a = 2 * math.pi * k / n; u, w = r * math.cos(a), r * math.sin(a)
                if axis == 'x': s.v.append((cx + side * half, cy + u, cz + w))
                elif axis == 'y': s.v.append((cx + u, cy + side * half, cz + w))
                else: s.v.append((cx + u, cy + w, cz + side * half))
        for k in range(n):
            k2 = (k + 1) % n; s.f.append((o + k, o + k2, o + n + k2, o + n + k)); s.mi.append(m)
        s.f.append(tuple(o + k for k in reversed(range(n)))); s.mi.append(m)
        s.f.append(tuple(o + n + k for k in range(n))); s.mi.append(m)
    def obj(s, name, mats, coll=None, bevel=0.0, smooth=False):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        for m in mats: me.materials.append(m)
        for p, i in zip(me.polygons, s.mi): p.material_index = i
        o = bpy.data.objects.new(name, me)
        (coll or sc.collection).objects.link(o)
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = True
            smooth = True
        if smooth:
            for p in me.polygons: p.use_smooth = True
        return o

def instance(coll, loc, rot=(0, 0, 0), parent=None):
    e = bpy.data.objects.new("i", None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = rot; sc.collection.objects.link(e)
    if parent: e.parent = parent
    return e

def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e)
    if parent: e.parent = parent
    e.location = loc; return e

def coll_unlinked(name):
    return bpy.data.collections.new(name)       # not linked to the scene: only shown through instances

# =============================================================================================== materials
def galv(name, col="#a2a7ae", rough=(0.3, 0.55)):
    """hot-dip galvanised steel: metallic, spangle (voronoi cells) in colour and roughness, handling smudges"""
    m = mat(name, col, 0.4, 1.0); nt, N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord")
    v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 90.0; L.new(tc.outputs["Object"], v.inputs["Vector"])
    vc = mrange(N, L, v.outputs["Color"], 0.0, 1.0, 0.0, 1.0)
    sep = N.new("ShaderNodeSeparateColor"); L.new(v.outputs["Color"], sep.inputs[0])
    sm = noise(N, L, world_pos(N), 6.0, 5.0, 0.55)
    r = mrange(N, L, math_(N, L, 'ADD', math_(N, L, 'MULTIPLY', sep.outputs[0], 0.35), sm), 0.3, 1.2, rough[0], rough[1])
    L.new(r, b.inputs["Roughness"])
    L.new(mixc(N, L, mrange(N, L, sep.outputs[1], 0, 1, 0, 0.35), lin(col), lin("#7f848c")), b.inputs["Base Color"])
    return m

def powder_bin():
    """sheet-steel bin, light grey powder coat; per-bin tint / gloss (Object Info random), grime towards the bottom"""
    m = mat("bin", "#8b9099", 0.5, 0.0); nt, N, L, b = nodes(m)
    oi = N.new("ShaderNodeObjectInfo"); tc = N.new("ShaderNodeTexCoord")
    col = mixc(N, L, mrange(N, L, oi.outputs["Random"], 0, 1, 0, 1), lin("#7c828c"), lin("#9b9ea3"))
    # grime: low on the bin + noise
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    low = mrange(N, L, sep.outputs[2], 0.0, 0.18, 1.0, 0.0)
    nz = noise(N, L, world_pos(N), 14.0, 6.0, 0.6)
    g = math_(N, L, 'MULTIPLY', low, mrange(N, L, nz, 0.4, 0.7, 0.15, 0.7))
    sc_ = noise(N, L, world_pos(N), 60.0, 8.0, 0.7)                     # scuffs
    g2 = math_(N, L, 'MAXIMUM', g, mrange(N, L, sc_, 0.62, 0.72, 0.0, 0.35))
    L.new(mixc(N, L, g2, col, lin("#4a4b4f")), b.inputs["Base Color"])
    rr = mrange(N, L, math_(N, L, 'ADD', math_(N, L, 'MULTIPLY', oi.outputs["Random"], 0.3), nz), 0.3, 1.2, 0.34, 0.62)
    L.new(rr, b.inputs["Roughness"])
    return m

def worn_rim():
    """rolled rim: powder coat chipped through to bright steel in noise patches"""
    m = mat("rim", "#8b9099", 0.45, 0.0); nt, N, L, b = nodes(m)
    nz = noise(N, L, world_pos(N), 90.0, 8.0, 0.7)
    chip = mrange(N, L, nz, 0.58, 0.64, 0.0, 1.0)
    L.new(mixc(N, L, chip, lin("#878c95"), lin("#c4c7cc")), b.inputs["Base Color"])
    L.new(chip, b.inputs["Metallic"])
    L.new(mrange(N, L, chip, 0, 1, 0.5, 0.25), b.inputs["Roughness"])
    return m

def rail_mat():
    """running rail: wheel track polished bright on the top face, dark polyurethane wheel marks, oxidised edges,
    grimy sides. Everything in world space so instanced rail segments do not repeat."""
    m = mat("rail", "#5b5e63", 0.55, 1.0); nt, N, L, b = nodes(m)
    P = world_pos(N); sep = N.new("ShaderNodeSeparateXYZ"); L.new(P, sep.inputs[0])
    nrm = N.new("ShaderNodeNewGeometry").outputs["Normal"]; sn = N.new("ShaderNodeSeparateXYZ"); L.new(nrm, sn.inputs[0])
    top = mrange(N, L, sn.outputs[2], 0.7, 0.95, 0.0, 1.0)
    dx = math_(N, L, 'ABSOLUTE', math_(N, L, 'SUBTRACT', math_(N, L, 'ABSOLUTE', sep.outputs[0]), 0.478))
    track = mrange(N, L, dx, 0.013, 0.007, 0.0, 1.0)
    # streaky noise stretched along the aisle (y)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (260.0, 2.0, 260.0); L.new(P, mp.inputs["Vector"])
    st = noise(N, L, mp.outputs[0], 1.0, 6.0, 0.65)
    blot = noise(N, L, P, 3.0, 4.0, 0.5)
    polished = math_(N, L, 'MULTIPLY', math_(N, L, 'MULTIPLY', top, track), mrange(N, L, st, 0.3, 0.6, 0.55, 1.0))
    marks = math_(N, L, 'MULTIPLY', math_(N, L, 'MULTIPLY', top, track), mrange(N, L, math_(N, L, 'ADD', st, math_(N, L, 'MULTIPLY', blot, 0.4)), 0.72, 0.86, 0.0, 0.85))
    base = mixc(N, L, mrange(N, L, blot, 0.4, 0.7, 0.0, 0.6), lin("#5f6267"), lin("#3e3a37"))     # oxidised / grimy steel
    c1 = mixc(N, L, polished, base, lin("#c9ccd1"))
    c2 = mixc(N, L, marks, c1, lin("#161616"))
    L.new(c2, b.inputs["Base Color"])
    r = mixc(N, L, polished, (0.6, 0.6, 0.6, 1), (0.14, 0.14, 0.14, 1))
    r2 = mixc(N, L, marks, r, (0.75, 0.75, 0.75, 1))
    L.new(r2, b.inputs["Roughness"])
    L.new(mrange(N, L, marks, 0, 1, 1.0, 0.1), b.inputs["Metallic"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.25; bump.inputs["Distance"].default_value = 0.0004
    L.new(st, bump.inputs["Height"]); L.new(bump.outputs[0], b.inputs["Normal"])
    return m

def concrete():
    m = mat("concrete", "#6c6e72", 0.5, 0.0); nt, N, L, b = nodes(m)
    P = world_pos(N)
    n1 = noise(N, L, P, 1.2, 8.0, 0.6); n2 = noise(N, L, P, 40.0, 8.0, 0.7); n3 = noise(N, L, P, 0.25, 3.0, 0.5)
    col = mixc(N, L, mrange(N, L, n1, 0.35, 0.7, 0, 1), lin("#5a5c60"), lin("#7a7b7e"))
    col = mixc(N, L, mrange(N, L, n2, 0.4, 0.8, 0, 0.35), col, lin("#45464a"))
    L.new(col, b.inputs["Base Color"])
    L.new(mrange(N, L, math_(N, L, 'ADD', n3, math_(N, L, 'MULTIPLY', n2, 0.3)), 0.45, 0.95, 0.18, 0.7), b.inputs["Roughness"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.08; bump.inputs["Distance"].default_value = 0.002
    L.new(n2, bump.inputs["Height"]); L.new(bump.outputs[0], b.inputs["Normal"])
    return m

M = dict(
    upright=perforate(galv("upright"), 26.0, 0.22, "YZ", aspect=2.6, depth=0.002),
    beam=galv("beam", "#9a9fa7", (0.35, 0.6)),
    angle=galv("angle", "#8e939a", (0.4, 0.65)),
    brace=galv("brace", "#979ca3", (0.35, 0.6)),
    rail=rail_mat(),
    bin=powder_bin(), rim=worn_rim(),
    label=wear(mat("label", "#d9d6cc", 0.7, 0.0), 80.0, 0.55, 0.8, grime=0.35, grime_col="#a39d90"),
    sleeve=mat("sleeve", "#d6d4ce", 0.12, 0.0),
    kraft=wear(mat("kraft", "#9a7a52", 0.8, 0.0), 25.0, 0.7, 0.9, grime=0.4, grime_col="#7a5f3e"),
    tape=mat("tape", "#b8965f", 0.35, 0.0),
    bag=wear(mat("bag", "#5c6066", 0.35, 0.3), 40.0, 0.25, 0.5),
    back=perforate(mat("backmesh", "#2a2c31", 0.6, 0.6), 60.0, 0.3, "YZ"),
    graphite=wear(mat("graphite", "#1e2025", 0.45, 0.2), 25.0, 0.38, 0.6, grime=0.3, grime_col="#34353a"),
    alu=wear(mat("alu", "#b4b8bf", 0.3, 1.0, aniso=0.6), 20.0, 0.22, 0.4),
    steel=mat("steel", "#9fa3aa", 0.28, 1.0),
    wheel=mat("wheel", "#2b2c30", 0.6, 0.0),
    led_c=mat("led_c", "#000000", 0.4, 0, "#22D3EE", 25.0),
    led_a=mat("led_a", "#000000", 0.4, 0, "#F59E0B", 20.0),
    concrete=concrete(), wall=wear(mat("wall", "#2a2a30", 0.8), 3.0, 0.7, 0.9, grime=0.4, grime_col="#1a1a1f"),
    housing=mat("housing", "#2b2d33", 0.4, 0.8),
    strip=mat("strip", "#000000", 0.5, 0, "#22D3EE", 9.0),
    diffuser=mat("diffuser", "#000000", 0.5, 0, "#e2f6ff", 5.0),
)
perforate(M["alu"], 220.0, 0.3, "YZ")       # vent perforation on the shuttle covers (object space)

# =============================================================================================== bins
BL, BW, BH, T = 0.60, 0.40, 0.30, 0.006
BIN_MATS = ["bin", "rim", "label", "sleeve"]
def bin_geo(mb):
    x0, x1, y0, y1 = -BL/2, BL/2, -BW/2, BW/2; f = 0.008                      # f: feet height
    mb.box(x0, x1, y0, y1, f, f + T, 0)                                       # floor
    mb.box(x0, x0 + T, y0, y1, f, BH, 0)                                      # back
    mb.box(x0, x1, y0, y0 + T, f, BH, 0); mb.box(x0, x1, y1 - T, y1, f, BH, 0)
    mb.box(x1 - T, x1, y0, y1, f, 0.235, 0)                                   # front with a hand-grip slot
    mb.box(x1 - T, x1, y0, -0.06, 0.235, 0.265, 0); mb.box(x1 - T, x1, 0.06, y1, 0.235, 0.265, 0)
    mb.box(x1 - T, x1, y0, y1, 0.265, BH, 0)
    r = 0.011                                                                 # rolled rim
    mb.box(x0 - r, x1 + r, y0 - r, y0, BH - 0.018, BH, 1); mb.box(x0 - r, x1 + r, y1, y1 + r, BH - 0.018, BH, 1)
    mb.box(x0 - r, x0, y0, y1, BH - 0.018, BH, 1); mb.box(x1, x1 + r, y0, y1, BH - 0.018, BH, 1)
    for z in (0.085, 0.17):                                                   # pressed stiffening ribs
        mb.box(x0 + 0.03, x1 - 0.03, y0 - 0.004, y0, z, z + 0.014, 0); mb.box(x0 + 0.03, x1 - 0.03, y1, y1 + 0.004, z, z + 0.014, 0)
    mb.box(x1, x1 + 0.005, -0.095, 0.095, 0.115, 0.205, 0)                    # label holder frame
    mb.box(x1 + 0.005, x1 + 0.0055, -0.088, 0.088, 0.122, 0.198, 2)           # blank card
    mb.box(x1 + 0.0055, x1 + 0.0065, -0.090, 0.090, 0.120, 0.200, 3)          # clear sleeve
    mb.box(x0 + 0.02, x1 - 0.02, y0 + 0.02, y0 + 0.05, 0, f, 0); mb.box(x0 + 0.02, x1 - 0.02, y1 - 0.05, y1 - 0.02, 0, f, 0)

def sleeve_glass():
    m = bpy.data.materials["sleeve"]; nt, N, L, b = nodes(m)
    b.inputs["Transmission Weight"].default_value = 0.85; b.inputs["IOR"].default_value = 1.45
    m.use_backface_culling = False

bin_master = MB(); bin_geo(bin_master)
_bin_obj = bin_master.obj("binmesh", [M[k] for k in BIN_MATS], coll_unlinked("_binproto"), bevel=0.0016)
BIN_ME = _bin_obj.data

def bin_variant(name, contents):
    c = coll_unlinked(name)
    o = bpy.data.objects.new(name + "_b", BIN_ME); c.objects.link(o)
    md = o.modifiers.new("bv", 'BEVEL'); md.width = 0.0016; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = True
    if contents:
        mb = MB(); contents(mb); mb.obj(name + "_c", [M["kraft"], M["tape"], M["bag"]], c, bevel=0.003)
    return c

def cont_boxes1(mb):
    mb.box(-0.28, 0.04, -0.185, 0.185, 0.014, 0.23, 0); mb.box(-0.13, -0.11, -0.185, 0.185, 0.23, 0.2305, 1)
    mb.box(0.06, 0.28, -0.17, 0.09, 0.014, 0.16, 0)
def cont_boxes2(mb):
    mb.box(-0.28, -0.02, -0.18, 0.0, 0.014, 0.19, 0); mb.box(-0.28, -0.02, 0.01, 0.185, 0.014, 0.25, 0)
    mb.box(0.0, 0.27, -0.18, 0.18, 0.014, 0.12, 0); mb.box(0.0, 0.27, -0.01, 0.01, 0.12, 0.1205, 1)
def cont_bags(mb):
    r = random.Random(5)
    for k in range(7):
        x = r.uniform(-0.22, 0.2); y = r.uniform(-0.13, 0.13); h = r.uniform(0.02, 0.05); z = 0.014 + r.uniform(0, 0.06)
        mb.box(x - 0.06, x + 0.06, y - 0.045, y + 0.045, z, z + h, 2)

VARS = [bin_variant("binE", None), bin_variant("binB1", cont_boxes1), bin_variant("binB2", cont_boxes2), bin_variant("binP", cont_bags)]

# =============================================================================================== rack bays
def bay_geo():
    """one bay of the LEFT rack (x < 0), from y=0 to y=BAY, uprights at y=0 (the next bay supplies the other end)"""
    s = MB(); r = MB()
    Htop = zl(NLEV - 1) + 0.42
    xr = XF + BL + 0.06                                    # rear posts
    for xp in (XF, xr):                                    # upright posts: 80 x 70 mm open section, perforated face
        s.box(-xp - 0.07, -xp, -0.04, 0.04, 0.0, Htop, 0)
        s.box(-xp - 0.09, -xp + 0.02, -0.06, 0.06, 0.0, 0.008, 1)                 # base plate
    for k in range(int(Htop / 1.1)):                       # bracing between front and rear post
        z = 0.2 + k * 1.1
        s.box(-xr, -XF - 0.07, -0.015, 0.015, z, z + 0.035, 3)
        n = 8
        for i in range(n):                                 # diagonal as a staircase of thin boxes
            a = i / n; b = (i + 1) / n
            s.box(-XF - 0.07 - a * (xr - XF - 0.07), -XF - 0.07 - b * (xr - XF - 0.07), -0.012, 0.012,
                  z + 0.035 + a * 1.06, z + 0.035 + b * 1.06 + 0.02, 3)
    for l in range(NLEV):
        z = zl(l)
        s.box(-XF - 0.045, -XF, 0.04, BAY - 0.04, z - 0.075, z - 0.012, 1)          # front beam (box section)
        s.box(-xr - 0.07, -xr + 0.005, 0.04, BAY - 0.04, z - 0.075, z - 0.012, 1)    # rear beam
        for i, off in enumerate(SLOT_OFF):                 # support angles under each bin
            for dy in (-0.17, 0.17):
                y = off + dy
                s.box(-xr, -XF - 0.045, y - 0.016, y + 0.016, z - 0.004, z, 2); s.box(-xr, -XF - 0.045, y - 0.016, y - 0.012, z - 0.04, z, 2)
        # running rail: top flat 40 mm at x = -0.458..-0.498, web down to the beam
        r.box(-0.498, -0.458, 0.0, BAY - 0.0015, z - 0.008, z, 0)
        r.box(-0.5, -0.492, 0.0, BAY - 0.0015, z - 0.06, z - 0.008, 0)
        r.box(-0.5, -0.466, 0.0, BAY - 0.0015, z - 0.066, z - 0.058, 0)
    c = coll_unlinked("bay")
    s.obj("bay_s", [M["upright"], M["beam"], M["angle"], M["brace"]], c, bevel=0.0018)
    r.obj("bay_r", [M["rail"]], c, bevel=0.0012)
    bk = MB(); bk.box(-xr - 0.12, -xr - 0.115, 0, BAY, 0, Htop, 0); bk.obj("bay_back", [M["back"]], c)
    return c

BAYC = bay_geo()
for k in range(K0, K1):
    instance(BAYC, (0, k * BAY, 0))                         # left
    instance(BAYC, (0, (k + 1) * BAY, 0), (0, 0, math.pi))  # right (rotated: x -> -x, y -> -y)
# end uprights
instance(BAYC, (0, K1 * BAY, 0)); instance(BAYC, (0, (K1 + 1) * BAY, 0), (0, 0, math.pi))

# bins
rnd = random.Random(11)
for side in (-1, 1):
    for k in range(K0, K1):
        for l in range(NLEV):
            for i, off in enumerate(SLOT_OFF):
                if side == -1 and l == SL and k == K_GOLD and i == I_GOLD: continue
                if rnd.random() < 0.05: continue
                v = VARS[rnd.choices(range(4), weights=(0.42, 0.2, 0.18, 0.2))[0]]
                y = k * BAY + off + rnd.uniform(-0.004, 0.004)
                x = side * (BIN_X + rnd.uniform(-0.012, 0.012))
                instance(v, (x, y, zl(l)), (0, 0, (0 if side < 0 else math.pi) + math.radians(rnd.uniform(-0.6, 0.6))))

# =============================================================================================== shuttle
def shuttle_parts():
    """returns (body MB, arm-stage MBs). Local frame: x across the aisle, y along it, z=0 at the rail top."""
    b = MB()
    for sx in (-1, 1):
        b.box(sx * 0.395, sx * 0.452, -0.39, 0.39, -0.115, 0.06, 0)                 # side frames (graphite)
        b.box(sx * 0.452, sx * 0.456, -0.36, 0.36, -0.10, 0.045, 1)                # aluminium skin
        for sy in (-1, 1):
            b.cyl(sx * 0.478, sy * 0.30, 0.036, 0.034, 0.012, 'x', 20, 3)          # polyurethane running wheel
            b.cyl(sx * 0.478, sy * 0.30, 0.036, 0.012, 0.017, 'x', 12, 4)          # hub
            b.cyl(sx * 0.44, sy * 0.22, -0.035, 0.016, 0.006, 'z', 12, 3)          # guide roller under the rail
    for sy in (-1, 1):
        b.box(-0.395, 0.395, sy * 0.255, sy * 0.39, -0.125, 0.045, 0)              # drive / electronics modules
        b.box(-0.37, 0.37, sy * 0.39, sy * 0.394, -0.11, 0.03, 1)                  # vented aluminium end cover
        b.box(-0.39, 0.39, sy * 0.385, sy * 0.40, 0.03, 0.05, 0)                   # bumper lip
        b.box(-0.39, 0.39, sy * 0.385, sy * 0.40, -0.125, -0.11, 0)
    b.box(-0.30, 0.30, -0.394 - 0.002, -0.394, -0.02, -0.012, 5)                   # cyan status light bar (camera end)
    b.box(0.31, 0.335, -0.396, -0.394, -0.02, -0.004, 6)                           # amber steady LED
    b.box(-0.335, -0.31, 0.396, 0.394, -0.02, -0.004, 6)
    b.box(-0.39, 0.39, -0.255, 0.255, -0.03, -0.004, 0)                            # load deck
    for i in range(12):                                                            # deck slats
        y = -0.24 + i * 0.0436; b.box(-0.37, 0.37, y, y + 0.03, -0.004, -0.001, 2)
    for sy in (-1, 1): b.box(-0.34, 0.34, sy * 0.236, sy * 0.25, -0.004, 0.125, 1)  # fixed arm base
    a1 = MB(); a2 = MB()
    for sy in (-1, 1):
        a1.box(-0.33, 0.33, sy * 0.229, sy * 0.236, 0.008, 0.115, 2)
        a2.box(-0.32, 0.32, sy * 0.221, sy * 0.229, 0.014, 0.108, 1)
    return b, a1, a2

def finger_geo(mb, sy):
    mb.box(-0.009, 0.009, 0, -sy * 0.055, -0.012, 0.012, 0)

SH_MATS = [M["graphite"], M["alu"], M["steel"], M["wheel"], M["steel"], M["led_c"], M["led_a"]]
def make_shuttle(name):
    root = empty(name)
    b, a1, a2 = shuttle_parts()
    bo = b.obj(name + "_body", SH_MATS, bevel=0.0015); bo.parent = root
    s1 = empty(name + "_s1", parent=root); s2 = empty(name + "_s2", parent=root)
    o1 = a1.obj(name + "_a1", SH_MATS, bevel=0.001); o1.parent = s1
    o2 = a2.obj(name + "_a2", SH_MATS, bevel=0.001); o2.parent = s2
    fingers = []
    for end, ex in (("rear", -0.31), ("front", 0.31)):
        for sy in (-1, 1):
            f = MB(); finger_geo(f, sy); fo = f.obj("%s_f%s%d" % (name, end, sy), [M["graphite"]], bevel=0.001)
            fo.parent = s2; fo.location = (ex, sy * 0.225, 0.1); fingers.append((end, sy, fo))
    return root, s1, s2, fingers

def set_finger(fingers, end, amt):
    """amt 0: folded up (vertical), 1: deployed across the bin end"""
    for e, sy, fo in fingers:
        if e == end: fo.rotation_euler = (sy * (1 - amt) * math.pi / 2, 0, 0)

SH, S1, S2, FING = make_shuttle("shuttle")
pivot = empty("binpivot", parent=SH)
gold_bin = bpy.data.objects.new("goldbin", BIN_ME); sc.collection.objects.link(gold_bin); gold_bin.parent = pivot
md = gold_bin.modifiers.new("bv", 'BEVEL'); md.width = 0.0016; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = True
# the gold: a stack of thin gilded data cartridges inside, lit from within
M_GOLD = mat("goldglow", "#D9B13B", 0.3, 0.0, "#D9B13B", 4.0)
M_GOLDM = mat("goldmetal", "#D9B13B", 0.22, 1.0)
gm = MB(); r = random.Random(7)
for i in range(9):
    x = -0.23 + i * 0.054; h = 0.24 + r.uniform(-0.025, 0.012)
    gm.box(x, x + 0.04, -0.15, 0.15, 0.016, 0.016 + h, i % 2)
gc = gm.obj("goldcontents", [M_GOLD, M_GOLDM], bevel=0.002); gc.parent = pivot; gc.location = (0, 0, 0)
gl = bpy.data.lights.new("goldlight", 'POINT'); gl.color = lin("#E0B54A")[:3]; gl.shadow_soft_size = 0.08
glo = bpy.data.objects.new("goldlight", gl); sc.collection.objects.link(glo); glo.parent = pivot; glo.location = (0, 0, 0.27)
GOLD_EM = M_GOLD.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]

# background shuttles (they idle and shift further down the aisle)
BG = []
for lev, y0, amp, ph in ((5, 15.2, -4.2, 0.15), (9, 21.5, 5.0, 0.55), (12, 11.8, 3.6, 0.35), (0, 18.0, -3.0, 0.7)):
    root, s1, s2, fg = make_shuttle("bg%d" % lev); root.location = (0, y0, zl(lev)); BG.append((root, y0, amp, ph))
    set_finger(fg, "rear", 0); set_finger(fg, "front", 0)

# =============================================================================================== building
mb = MB()
for i in range(-1, 8):                                          # slabs with saw-cut joints
    for j in range(-1, 2):
        mb.box(j * 3.0 - 1.5 + 0.004, j * 3.0 + 1.5 - 0.004, i * 6.0 + 0.004, (i + 1) * 6.0 - 0.004, -0.2, 0.0, 0)
mb.obj("floor", [M["concrete"]], bevel=0.002)
mb = MB(); mb.box(-6, 6, -8, 50, -0.4, -0.19, 0); mb.obj("subfloor", [mat("joint", "#0b0b0d", 0.9)])
HT = zl(NLEV - 1) + 0.42
mb = MB()
mb.box(-6, 6, -8, 50, HT + 0.9, HT + 1.0, 0)                    # roof deck
mb.box(-6, 6, 44.0, 44.2, 0, HT + 1.0, 1)                       # end wall
mb.box(-6, 6, -8.2, -8.0, 0, HT + 1.0, 1)
for side in (-1, 1): mb.box(side * 2.6, side * 2.7, -8, 50, 0, HT + 1.0, 1)
mb.obj("building", [M["wall"], M["wall"]])

# safety mesh frame + maintenance door at the far end of the aisle with an amber wall light (practical)
mb = MB()
mb.box(-0.45, 0.45, 43.9, 44.0, 0, 2.1, 0); mb.box(-0.5, 0.5, 43.85, 43.95, 2.1, 2.18, 1)
mb.box(-0.5, -0.45, 43.85, 43.95, 0, 2.18, 1); mb.box(0.45, 0.5, 43.85, 43.95, 0, 2.18, 1)
mb.obj("door", [mat("doorleaf", "#3a3d44", 0.5, 0.3), M["housing"]], bevel=0.004)
mb = MB(); mb.box(-0.12, 0.12, 43.8, 43.9, 2.35, 2.45, 0); mb.obj("walllamp", [mat("amberlamp", "#000000", 0.5, 0, "#F59E0B", 12.0)])
la = bpy.data.lights.new("amberwall", 'AREA'); la.size = 0.24; la.size_y = 0.1; la.energy = 60; la.color = lin("#F59E0B")[:3]
lo = bpy.data.objects.new("amberwall", la); sc.collection.objects.link(lo); lo.location = (0, 43.75, 2.4); lo.rotation_euler = (math.radians(-60), 0, 0)

# cyan linear LED fixtures under the front beams (housing + diffuser + a long area light that does the lighting)
Y0, Y1 = K0 * BAY, K1 * BAY
mb = MB(); db = MB()
for side in (-1, 1):
    for l in (3, 7, 11):
        z = zl(l) - 0.075
        a, b2 = sorted((side * 0.50, side * 0.545))
        mb.box(a, b2, Y0, Y1, z - 0.028, z, 0)
        db.box(a + 0.008, b2 - 0.008, Y0, Y1, z - 0.031, z - 0.028, 0)
        L_ = bpy.data.lights.new("cyan", 'AREA'); L_.shape = 'RECTANGLE'; L_.size = 0.03; L_.size_y = Y1 - Y0
        L_.energy = 240 if l == 3 else 340; L_.color = lin("#22D3EE")[:3]
        lo = bpy.data.objects.new("cyan", L_); sc.collection.objects.link(lo); lo.location = (side * 0.522, (Y0 + Y1) / 2, z - 0.035)
        lo.rotation_euler = (0, math.radians(side * 28), 0)      # aimed down and into the aisle / opposite rack face
mb.obj("striphousing", [M["housing"]], bevel=0.002); db.obj("stripdiffuser", [M["strip"]])

# overhead cool-white line fixtures above the aisle
mb = MB(); hb = MB()
for j in range(-1, 12):
    y = j * 3.8 + 0.5
    mb.box(-0.06, 0.06, y, y + 1.5, HT + 0.395, HT + 0.4, 0); hb.box(-0.075, 0.075, y - 0.01, y + 1.51, HT + 0.4, HT + 0.46, 0)
    l = bpy.data.lights.new("fx", 'AREA'); l.shape = 'RECTANGLE'; l.size = 0.12; l.size_y = 1.5; l.energy = 150
    l.color = lin("#d8f2ff")[:3]
    lo = bpy.data.objects.new("fx", l); sc.collection.objects.link(lo); lo.location = (0, y + 0.75, HT + 0.39)
mb.obj("diffusers", [M["diffuser"]]); hb.obj("housings", [M["housing"]])

# violet ambient: long soft coves high above both racks
for xv in (-1.6, 1.6):
    l = bpy.data.lights.new("violet", 'AREA'); l.shape = 'RECTANGLE'; l.size = 0.8; l.size_y = Y1 - Y0; l.energy = 4200
    l.color = lin("#7a4fe6")[:3]; lo = bpy.data.objects.new("violet", l); sc.collection.objects.link(lo)
    lo.location = (xv, (Y0 + Y1) / 2, HT + 0.8)

# world: deep indigo
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes["Background"]; bg.inputs[0].default_value = lin("#1a1040"); bg.inputs[1].default_value = 0.6

# haze: a violet mist pass mixed in the compositor (cheap; volumetrics were too slow for the 1440p budget)
sc.view_layers[0].use_pass_mist = True
wd.mist_settings.start = 1.5; wd.mist_settings.depth = 46.0; wd.mist_settings.falloff = 'LINEAR'

# =============================================================================================== animation
def sstep(a, b, t):
    x = min(1.0, max(0.0, (t - a) / (b - a))); return x * x * x * (x * (x * 6 - 15) + 10)

D = BIN_X
def state(t):
    """shuttle y, arm extension e (<=0, toward the left rack), bin x (local), rear/front finger deploy"""
    if t < 1.35: e = -D * sstep(0.3, 1.1, t)
    elif t < 2.2: e = -D * (1 - sstep(1.35, 2.2, t))
    elif t < 8.6: e = 0.0
    elif t < 9.3: e = -D * sstep(8.6, 9.3, t)
    else: e = -D * (1 - sstep(9.45, 9.95, t))
    if t < 1.35: bx = -D
    elif t < 2.2: bx = e
    elif t < 8.6: bx = 0.0
    elif t < 9.3: bx = e
    else: bx = -D
    y = Y_FAR + (Y_NEAR - Y_FAR) * sstep(2.35, 5.3, t) + (Y_FAR - Y_NEAR) * sstep(5.95, 8.5, t)
    fr = sstep(1.08, 1.32, t) * (1 - sstep(2.2, 2.45, t))
    ff = sstep(8.35, 8.58, t) * (1 - sstep(9.3, 9.45, t))
    return y, e, bx, fr, ff

def bg_y(y0, amp, ph, t):
    u = (t / SEC + ph) % 1.0
    return y0 + amp * (sstep(0.05, 0.35, u) - sstep(0.55, 0.85, u))

cam = bpy.data.cameras.new("cam"); cam.lens = 28; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = 2.8; cam.dof.aperture_blades = 7; cam.dof.aperture_rotation = 0.3
cam.clip_start = 0.05; cam.clip_end = 200
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co

def cam_pose(t):
    w = 2 * math.pi * t / SEC
    x = 0.10 + 0.045 * math.sin(w)
    y = -0.35 + 0.12 * (0.5 - 0.5 * math.cos(w))
    z = 1.70 + 0.018 * math.sin(2 * w + 0.4)
    rx = math.radians(90 - 9.0 + 0.5 * math.sin(w + 0.9)); rz = math.radians(2.2 + 0.7 * math.sin(w + 0.5))
    return (x, y, z), (rx, 0, rz)

for f in range(-2, NF + 4):
    t = ((f - 1) / FPS) % SEC
    y, e, bx, fr, ff = state(t)
    SH.location = (0, y, zl(SL)); SH.keyframe_insert("location", frame=f)
    S1.location = (e * 0.5, 0, 0); S1.keyframe_insert("location", frame=f)
    S2.location = (e, 0, 0); S2.keyframe_insert("location", frame=f)
    pivot.location = (bx, 0, 0); pivot.keyframe_insert("location", frame=f)
    for end, amt in (("rear", fr), ("front", ff)):
        set_finger(FING, end, amt)
    for _, _, fo in FING: fo.keyframe_insert("rotation_euler", frame=f)
    out = min(1.0, max(0.0, (bx + D) / D))
    GOLD_EM.default_value = 4.0 + 10.0 * out; GOLD_EM.keyframe_insert("default_value", frame=f)
    gl.energy = 14.0 + 46.0 * out; gl.keyframe_insert("energy", frame=f)
    for root, y0, amp, ph in BG:
        root.location = (0, bg_y(y0, amp, ph, t), root.location[2]); root.keyframe_insert("location", frame=f)
    p, r_ = cam_pose(t)
    co.location = p; co.rotation_euler = r_; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f)
    # focus follows the bin (a focus puller would): distance along the view axis
    fd = math.sqrt((0 - p[0]) ** 2 + (y - p[1]) ** 2 + (zl(SL) + 0.2 - p[2]) ** 2)
    cam.dof.focus_distance = fd; cam.keyframe_insert("dof.focus_distance", frame=f)

# =============================================================================================== render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.04
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try: cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
except Exception: pass
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 2; cy.volume_bounces = 0
cy.transparent_max_bounces = 8; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0; cy.use_auto_tile = True; cy.tile_size = 1024; cy.seed = 0
cy.blur_glossy = 0.5
sc.render.use_persistent_data = True
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = A.exposure

def compositor():
    """gentle grade + lens: slight dispersion and barrel, soft vignette, cool shadows / warm highlights"""
    try:
        ng = bpy.data.node_groups.new("grade", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        N = ng.nodes.new; L = ng.links.new
        rl = N("CompositorNodeRLayers"); out = N("NodeGroupOutput")
        hz = N("ShaderNodeMath"); hz.operation = "POWER"; hz.inputs[1].default_value = 0.8
        L(rl.outputs["Mist"], hz.inputs[0])
        hf = N("ShaderNodeMath"); hf.operation = "MULTIPLY"; hf.inputs[1].default_value = 0.62; L(hz.outputs[0], hf.inputs[0])
        haze = N("ShaderNodeMix"); haze.data_type = "RGBA"; haze.blend_type = "MIX"
        L(hf.outputs[0], haze.inputs[0]); L(rl.outputs["Image"], haze.inputs[6])
        haze.inputs[7].default_value = (0.055, 0.032, 0.15, 1)       # violet / indigo air
        lens = N("CompositorNodeLensdist")
        lens.inputs["Distortion"].default_value = -0.01; lens.inputs["Dispersion"].default_value = 0.01
        try: lens.inputs["Fit"].default_value = True
        except Exception: pass
        L(haze.outputs[2], lens.inputs["Image"])
        ell = N("CompositorNodeEllipseMask"); ell.inputs["Size"].default_value = (1.05, 0.95)
        blur = N("CompositorNodeBlur"); s = int(300 * W / 1920); blur.inputs["Size"].default_value = (s, s)
        L(ell.outputs[0], blur.inputs["Image"])
        vig = N("ShaderNodeMath"); vig.operation = "MULTIPLY_ADD"; vig.inputs[1].default_value = 0.3; vig.inputs[2].default_value = 0.7
        L(blur.outputs[0], vig.inputs[0])
        vc = N("CompositorNodeCombineColor")
        for i in range(3): L(vig.outputs[0], vc.inputs[i])
        mul = N("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs[0].default_value = 1.0
        L(lens.outputs[0], mul.inputs[6]); L(vc.outputs[0], mul.inputs[7])
        cb = N("CompositorNodeColorBalance"); cb.inputs["Factor"].default_value = 1.0
        cols = [s_ for s_ in cb.inputs if s_.type == "RGBA"]
        cols[0].default_value = (0.99, 0.985, 1.025, 1); cols[1].default_value = (1, 1, 1, 1); cols[2].default_value = (1.02, 1.0, 0.98, 1)
        L(mul.outputs[2], cb.inputs["Image"]); L(cb.outputs[0], out.inputs[0])
        sc.compositing_node_group = ng; sc.render.use_compositing = True
    except Exception as ex:
        print("compositor setup skipped:", ex)
if not A.no_post: compositor()

def grain(path, f):
    """fine luminance-weighted film grain, seeded by frame (deterministic, loops with the clip)"""
    try:
        import numpy as np
        from PIL import Image
        im = np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255.0
        rng = np.random.default_rng(1000 + ((f - 1) % NF))
        n = rng.normal(0.0, 1.0, im.shape[:2]).astype(np.float32)
        lum = im.mean(axis=2)
        amp = (0.010 + 0.012 * np.sqrt(np.clip(lum, 0, 1)) * (1 - lum)) * (W / 1920) ** 0.0
        im = np.clip(im + (n * amp)[..., None], 0, 1)
        Image.fromarray((im * 255 + 0.5).astype(np.uint8)).save(path)
    except Exception as ex:
        print("grain skipped:", ex)

if A.build_only:
    from bpy_extras.object_utils import world_to_camera_view
    for f in (1, 60, 150, 200, 285):
        sc.frame_set(f); bpy.context.view_layer.update()
        p = world_to_camera_view(sc, co, SH.matrix_world.translation)
        pb = world_to_camera_view(sc, co, gold_bin.matrix_world.translation)
        print("frame %d shuttle y=%.2f screen=(%.2f, %.2f)  bin screen=(%.2f, %.2f) focus=%.2f" % (f, SH.location.y, p.x, p.y, pb.x, pb.y, cam.dof.focus_distance))
    raise SystemExit

os.makedirs(A.out, exist_ok=True)
for f in ([int(v) for v in A.frames.split(',')] if A.frames else range(A.start, A.end + 1)):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    if not A.no_post: grain(sc.render.filepath, f)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
