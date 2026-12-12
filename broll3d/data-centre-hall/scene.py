"""data-centre-hall: a cold aisle between rows of server racks, path-traced in Blender Cycles. Built from nothing.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Frames are 1-based; a clip is frames 1..300 (30 fps, 10 s). Seamless loop: the aisle repeats every PERIOD racks and
the camera dollies exactly one period (PERIOD x 0.6 m) from frame 1 to frame 301, so frame 301 == frame 1
(F-curves are linear with linear extrapolation, so motion blur at the loop point matches too).
--preview : 960x540, 16 samples (look-dev). --haze mist (default, compositor fog from the mist pass) | volume | none. Run every render through the shared lock:
  flock /home/user/broll3d/cycles.lock python3 scene.py ...
Colour is light, not paint: cyan rack-top LED strips, magenta kick strips, blue/cyan server LEDs, amber/gold LEDs on
the busy racks; surfaces are black powder-coat, galvanised steel and grey floor laminate.
"""
import argparse, math, os, random, time
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--haze", choices=["mist", "volume", "none"], default="mist"); ap.add_argument("--seed", type=int, default=0)
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))

FPS, NF = 30, 300
RW = 0.6; PERIOD = 6; TRAVEL = PERIOD * RW
I0, I1 = -4, 64
LEN0, LEN1 = I0 * RW, I1 * RW

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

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

def wear(m, scale=40.0, lo=0.3, hi=0.6, dust=0.0):
    """roughness variation (smudges, wipe marks) and optional dust on up-facing faces"""
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 6; nz.inputs["Roughness"].default_value = 0.65
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.35; mr.inputs[2].default_value = 0.7
    mr.inputs[3].default_value = lo; mr.inputs[4].default_value = hi
    L.new(nz.outputs[0], mr.inputs[0]); L.new(mr.outputs[0], b.inputs["Roughness"])
    if dust:
        geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
        up = N.new("ShaderNodeMapRange"); up.inputs[1].default_value = 0.6; up.inputs[2].default_value = 0.95; L.new(sep.outputs[2], up.inputs[0])
        k = N.new("ShaderNodeMath"); k.operation = 'MULTIPLY'; L.new(up.outputs[0], k.inputs[0]); L.new(nz.outputs[0], k.inputs[1])
        k2 = N.new("ShaderNodeMath"); k2.operation = 'MULTIPLY'; k2.inputs[1].default_value = dust; L.new(k.outputs[0], k2.inputs[0])
        mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.inputs[6].default_value = b.inputs["Base Color"].default_value
        mx.inputs[7].default_value = lin("#5a5a60"); L.new(k2.outputs[0], mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    return m

def hole_mask(nt, scale, radius, plane="YZ"):
    """1 inside the holes of a regular round-hole grid (zero-randomness voronoi) on a plane of object space"""
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); com = N.new("ShaderNodeCombineXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    a, b = {"YZ": (1, 2), "XY": (0, 1), "XZ": (0, 2)}[plane]
    L.new(sep.outputs[a], com.inputs[0]); L.new(sep.outputs[b], com.inputs[1])
    v = N.new("ShaderNodeTexVoronoi"); v.voronoi_dimensions = '2D'; v.inputs["Scale"].default_value = scale
    v.inputs["Randomness"].default_value = 0.0; L.new(com.outputs[0], v.inputs["Vector"])
    r = N.new("ShaderNodeMapRange"); r.inputs[1].default_value = radius + 0.02; r.inputs[2].default_value = radius - 0.02
    L.new(v.outputs["Distance"], r.inputs[0])
    return r.outputs[0]

def perforated_door(name, col):
    """matte powder-coated steel mesh door (no clear coat: a glossy door mirrors the opposite LED strips as long
    streaks). Near the camera the holes are see-through; beyond ~2.5 m they are far below a pixel and become opaque
    dark holes with bump, which anti-alias cleanly instead of turning into denoiser grain."""
    m = mat(name, col, 0.6, 0.35); wear(m, 25.0, 0.5, 0.7); nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    hole = hole_mask(nt, 150.0, 0.36)
    cd = N.new("ShaderNodeCameraData"); far = N.new("ShaderNodeMapRange")
    far.inputs[1].default_value = 2.0; far.inputs[2].default_value = 3.0; L.new(cd.outputs["View Distance"], far.inputs[0])
    # near: holes are see-through; far: holes are opaque and dark (filters cleanly, no stochastic transparency grain)
    near = N.new("ShaderNodeMath"); near.operation = 'SUBTRACT'; near.inputs[0].default_value = 1.0; L.new(far.outputs[0], near.inputs[1])
    op = N.new("ShaderNodeMath"); op.operation = 'MULTIPLY'; L.new(hole, op.inputs[0]); L.new(near.outputs[0], op.inputs[1])
    dk = N.new("ShaderNodeMix"); dk.data_type = 'RGBA'; dk.inputs[6].default_value = lin(col); dk.inputs[7].default_value = (0.004, 0.004, 0.006, 1)
    L.new(hole, dk.inputs[0]); L.new(dk.outputs[2], b.inputs["Base Color"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.9; bump.inputs["Distance"].default_value = 0.001
    inv = N.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(hole, inv.inputs[1])
    L.new(inv.outputs[0], bump.inputs["Height"]); L.new(bump.outputs[0], b.inputs["Normal"])
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    L.new(op.outputs[0], mx.inputs[0]); L.new(N["Principled BSDF"].outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m

def perforated_bezel(name, col, scale):
    m = mat(name, col, 0.38, 0.85); nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    hole = hole_mask(nt, scale, 0.33)
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.inputs[6].default_value = lin(col); mx.inputs[7].default_value = (0.002, 0.002, 0.003, 1)
    L.new(hole, mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.8; bump.inputs["Distance"].default_value = 0.0015
    inv = N.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(hole, inv.inputs[1])
    L.new(inv.outputs[0], bump.inputs["Height"]); L.new(bump.outputs[0], b.inputs["Normal"])
    return m

class MB:
    def __init__(s): s.v, s.f, s.mi = [], [], []
    def box(s, x0, x1, y0, y1, z0, z1, m=0):
        o = len(s.v)
        s.v += [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            s.f.append(tuple(o + i for i in f)); s.mi.append(m)
    def obj(s, name, mats, coll=None, bevel=0.0):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        for m in mats: me.materials.append(m)
        for p, i in zip(me.polygons, s.mi): p.material_index = i
        o = bpy.data.objects.new(name, me)
        (coll or sc.collection).objects.link(o)
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = True
            for p in me.polygons: p.use_smooth = True
        return o

def instance(coll, loc, rot=(0, 0, 0)):
    e = bpy.data.objects.new("i", None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = rot; sc.collection.objects.link(e); return e

# ---------------- materials ----------------
M = dict(
    frame=wear(mat("frame", "#141419", 0.55, 0.45), 18.0, 0.45, 0.7, dust=0.5),
    bez=perforated_bezel("bezel", "#4a4e5a", 240.0), bez2=perforated_bezel("bezel2", "#202129", 320.0),
    rail=mat("rail", "#9a9ca6", 0.3, 1.0), handle=mat("handle", "#d0d2da", 0.22, 1.0), blank=mat("blank", "#111117", 0.6, 0.2),
    ledc=mat("ledc", "#000000", 0.4, 0, "#22D3EE", 80), ledb=mat("ledb", "#000000", 0.4, 0, "#3B82F6", 80),
    leda=mat("leda", "#000000", 0.4, 0, "#F59E0B", 80), gold=mat("goldbar", "#000000", 0.4, 0, "#D9B13B", 30),
    door=perforated_door("door", "#1a1a20"), doorframe=wear(mat("doorframe", "#121216", 0.55, 0.4), 20.0, 0.45, 0.7),
    cab_g=mat("cab_g", "#3a3d46", 0.55), cab_b=mat("cab_b", "#2347b8", 0.5), cab_a=mat("cab_a", "#c98a1a", 0.5), mgr=mat("mgr", "#0e0e12", 0.6, 0.3),
)
RMATS = ["frame", "bez", "bez2", "rail", "handle", "blank", "ledc", "ledb", "leda", "gold", "door", "doorframe", "cab_g", "cab_b", "cab_a", "mgr"]
RI = {k: i for i, k in enumerate(RMATS)}

U = 0.0445
def make_rack(seed, hot=False, door=True):
    """one rack as a collection: bevelled cabinet + servers (one mesh), door (own mesh, no bevel)"""
    r = random.Random(seed); mb, dm = MB(), MB(); D, Wd, Hh = 1.1, RW, 2.1
    B = lambda k, *a: mb.box(*a, RI[k]); Dd = lambda k, *a: dm.box(*a, RI[k])
    B("frame", -D, -0.03, -Wd/2, Wd/2, 0, Hh)
    B("frame", -0.03, 0.0, -Wd/2, -Wd/2 + 0.025, 0, Hh); B("frame", -0.03, 0.0, Wd/2 - 0.025, Wd/2, 0, Hh)
    B("frame", -0.03, 0.0, -Wd/2, Wd/2, Hh - 0.08, Hh); B("frame", -0.03, 0.0, -Wd/2, Wd/2, 0, 0.09)
    B("rail", -0.045, -0.02, -0.262, -0.245, 0.09, Hh - 0.08); B("rail", -0.045, -0.02, 0.245, 0.262, 0.09, Hh - 0.08)
    z = 0.10
    while z < Hh - 0.12:
        u = r.choice([2, 4, 4]) if hot else r.choice([1, 1, 2, 2, 2, 4]); h = u * U
        if z + h > Hh - 0.1: break
        if r.random() < 0.12 and not hot: B("blank", -0.035, -0.022, -0.245, 0.245, z + 0.001, z + h - 0.001)
        else:
            B("bez" if r.random() < 0.6 else "bez2", -0.04, -0.012, -0.243, 0.243, z + 0.0015, z + h - 0.0015)
            B("handle", -0.012, 0.004, -0.243, -0.226, z + 0.004, z + h - 0.004); B("handle", -0.012, 0.004, 0.226, 0.243, z + 0.004, z + h - 0.004)
            for k in range(r.randint(1, 4)):
                y = -0.215 + k * 0.012
                if r.random() < 0.85: B(("gold" if r.random() < 0.3 else "leda") if hot else ("ledc" if r.random() < 0.6 else "ledb"), -0.012, -0.008, y, y + 0.004, z + h - 0.012, z + h - 0.009)
            if not door:                                    # patch cords from ports to the side cable managers
                for k in range(r.randint(0, 4)):
                    y = r.uniform(-0.05, 0.2); cm = r.choice(["cab_g", "cab_g", "cab_b", "cab_a"])
                    B(cm, -0.006, -0.002, y, 0.27, z + h * 0.5 - 0.0015, z + h * 0.5 + 0.0015)
        z += h
    if not door:                                            # vertical cable managers with cable bundles
        B("mgr", -0.03, 0.01, 0.262, 0.29, 0.1, Hh - 0.08)
        for k in range(6): B(["cab_g", "cab_b", "cab_g", "cab_a", "cab_g", "cab_b"][k], -0.004, 0.0, 0.265 + k * 0.004, 0.268 + k * 0.004, 0.1, Hh - 0.1)
        coll = bpy.data.collections.new("rack%d" % seed); mats = [M[k] for k in RMATS]
        mb.obj("cab%d" % seed, mats, coll, bevel=0.0012); return coll
    Dd("door", 0.020, 0.023, -Wd/2 + 0.03, Wd/2 - 0.03, 0.12, Hh - 0.10)
    B("doorframe", 0.018, 0.026, -Wd/2 + 0.01, -Wd/2 + 0.03, 0.10, Hh - 0.08); B("doorframe", 0.018, 0.026, Wd/2 - 0.03, Wd/2 - 0.01, 0.10, Hh - 0.08)
    B("doorframe", 0.018, 0.026, -Wd/2 + 0.01, Wd/2 - 0.01, 0.10, 0.12); B("doorframe", 0.018, 0.026, -Wd/2 + 0.01, Wd/2 - 0.01, Hh - 0.10, Hh - 0.08)
    B("handle", 0.026, 0.040, Wd/2 - 0.06, Wd/2 - 0.045, 0.95, 1.25)
    coll = bpy.data.collections.new("rack%d" % seed)
    mats = [M[k] for k in RMATS]
    mb.obj("cab%d" % seed, mats, coll, bevel=0.0012); dm.obj("door%d" % seed, mats, coll)
    return coll

protos = [make_rack(i, door=(i in (1, 4))) for i in range(PERIOD)] + [make_rack(100, hot=True, door=False)]
order = list(range(PERIOD)); random.Random(3).shuffle(order)
HOT = {(-1, 2), (1, 4)}
for side in (-1, 1):
    for i in range(I0, I1):
        k = i % PERIOD
        src = protos[-1] if (side, k) in HOT else protos[order[(k + (3 if side > 0 else 0)) % PERIOD]]
        instance(src, (side * 0.9, (i + 0.5) * RW, 0.0), (0, 0, 0 if side == -1 else math.pi))

# ---------------- raised floor: individual tiles with gaps; perforated tiles in front of the racks ----------------
def tile_mat(name, perf):
    m = mat(name, "#9ea3b2", 0.32, 0.0); nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 900.0
    smg = N.new("ShaderNodeTexNoise"); smg.inputs["Scale"].default_value = 3.0; smg.inputs["Detail"].default_value = 8
    L.new(tc.outputs["Generated"], smg.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.35; mr.inputs[2].default_value = 0.7
    mr.inputs[3].default_value = 0.16; mr.inputs[4].default_value = 0.5        # scuffs and wipe marks
    L.new(smg.outputs[0], mr.inputs[0]); L.new(mr.outputs[0], b.inputs["Roughness"])
    mixc = N.new("ShaderNodeMix"); mixc.data_type = 'RGBA'; mixc.inputs[6].default_value = lin("#a3a8b6"); mixc.inputs[7].default_value = lin("#8c919f")
    L.new(nz.outputs[0], mixc.inputs[0])
    if perf:
        hole = hole_mask(nt, 55.0, 0.30, plane="XY")
        mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.inputs[7].default_value = (0.003, 0.003, 0.004, 1)
        L.new(mixc.outputs[2], mx.inputs[6]); L.new(hole, mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
        bump = N.new("ShaderNodeBump"); bump.inputs["Distance"].default_value = 0.004; bump.inputs["Strength"].default_value = 1.0
        inv = N.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0; L.new(hole, inv.inputs[1])
        L.new(inv.outputs[0], bump.inputs["Height"]); L.new(bump.outputs[0], b.inputs["Normal"])
    else:
        L.new(mixc.outputs[2], b.inputs["Base Color"])
    return m
T = 0.6; g = 0.0025
tcs = bpy.data.collections.new("tile"); tcp = bpy.data.collections.new("tileperf")
tm = MB(); tm.box(-T/2 + g, T/2 - g, -T/2 + g, T/2 - g, -0.03, 0.0); tm.obj("tile", [tile_mat("tile", False)], tcs, bevel=0.0015)
tm = MB(); tm.box(-T/2 + g, T/2 - g, -T/2 + g, T/2 - g, -0.03, 0.0); tm.obj("tileperf", [tile_mat("tileperf", True)], tcp, bevel=0.0015)
for j in range(I0, I1):
    for c, x in enumerate((-0.6, 0.0, 0.6)):
        instance(tcp if (c != 1 and j % 2 == 0) else tcs, (x, (j + 0.5) * T, 0.0))
mb = MB(); mb.box(-3, 3, LEN0 - 2, LEN1 + 40, -0.6, -0.04, 0); mb.obj("void", [mat("void", "#050507", 0.9)])

# ---------------- room: ceiling grid, trays and cables, LED strips ----------------
M_CEIL = mat("ceil", "#1a1a22", 0.75); M_TRAY = wear(mat("tray", "#8e939c", 0.35, 1.0), 30.0, 0.25, 0.5)
M_FIB = mat("fiber", "#E0A11B", 0.5); M_CAB = mat("cable", "#2347b8", 0.5); M_WALL = mat("wall", "#15151c", 0.8)
mb = MB()
mb.box(-3, 3, LEN0 - 2, LEN1 + 40, 3.4, 3.5, 0)
for side in (-1, 1): mb.box(side * 1.6 - 0.02, side * 1.6 + 0.02, LEN0 - 2, LEN1 + 40, 0, 3.4, 1)
for j in range(I0, I1, 2): mb.box(-1.6, 1.6, j * RW - 0.015, j * RW + 0.015, 3.36, 3.4, 0)
mb.obj("room", [M_CEIL, M_WALL])
mb = MB()
for side in (-1, 1):
    x = side * 1.25
    mb.box(x - 0.2, x + 0.2, LEN0, LEN1, 2.55, 2.56, 0); mb.box(x - 0.2, x - 0.19, LEN0, LEN1, 2.56, 2.68, 0); mb.box(x + 0.19, x + 0.2, LEN0, LEN1, 2.56, 2.68, 0)
    for k in range(9):
        cx = x - 0.16 + k * 0.04; mb.box(cx, cx + 0.026, LEN0, LEN1, 2.56, 2.586 + 0.012 * (k % 3), 1 if k % 3 else 2)
    for i in range(I0, I1, 2):
        y = i * RW; mb.box(x - 0.21, x - 0.2, y, y + 0.01, 2.55, 3.4, 0); mb.box(x + 0.2, x + 0.21, y, y + 0.01, 2.55, 3.4, 0)
for side in (-1, 1):
    xb = side * 0.55                                              # busway (power), tap-off boxes every 1.2 m
    mb.box(xb - 0.06, xb + 0.06, LEN0, LEN1, 2.92, 3.08, 0)
    for i in range(I0, I1, 2):
        y = (i + 0.6) * RW; mb.box(xb - 0.09, xb + 0.09, y, y + 0.22, 2.8, 2.92, 0)
        mb.box(xb - 0.012 * side, xb, y + 0.1, y + 0.118, 2.2, 2.8, 2)     # drop cable to the rack
    xl = side * 0.95                                              # ladder tray with cables
    mb.box(xl - 0.15, xl - 0.14, LEN0, LEN1, 2.78, 2.84, 0); mb.box(xl + 0.14, xl + 0.15, LEN0, LEN1, 2.78, 2.84, 0)
    for i in range(I0 * 2, I1 * 2): y = i * RW / 2; mb.box(xl - 0.14, xl + 0.14, y, y + 0.015, 2.78, 2.79, 0)
    for k in range(6): cx = xl - 0.12 + k * 0.045; mb.box(cx, cx + 0.03, LEN0, LEN1, 2.79, 2.81 + 0.01 * (k % 2), 1 if k % 2 else 2)
mb.obj("trays", [M_TRAY, M_FIB, M_CAB])
M_CYAN = mat("cyanstrip", "#000000", 0.5, 0, "#22D3EE", 14.0); M_MAG = mat("magstrip", "#000000", 0.5, 0, "#D946EF", 16.0)
mb = MB()
for side in (-1, 1):
    xs = side * 0.89; a, b = sorted((xs, xs - side * 0.02))
    mb.box(a, b, LEN0, LEN1, 2.16, 2.175, 0); mb.box(a, b, LEN0, LEN1, 0.005, 0.02, 1)
mb.obj("strips", [M_CYAN, M_MAG])

# overhead fixtures: area lights do the lighting, dim diffuser meshes are what the camera sees
M_DIFF = mat("diffuser", "#000000", 0.5, 0, "#eef4ff", 4.0); M_HOUS = mat("housing", "#2a2b33", 0.4, 0.8)
mb = MB(); hb = MB()
for i in range(I0, I1, 2):
    y = (i + 0.2) * RW
    mb.box(-0.055, 0.055, y, y + 1.0, 3.315, 3.32, 0); hb.box(-0.07, 0.07, y - 0.01, y + 1.01, 3.32, 3.36, 0)
    l = bpy.data.lights.new("fx", 'AREA'); l.shape = 'RECTANGLE'; l.size = 0.11; l.size_y = 1.0; l.energy = 32
    l.color = (0.93, 0.96, 1.0); l.use_shadow = True
    lo = bpy.data.objects.new("fx", l); sc.collection.objects.link(lo); lo.location = (0, y + 0.5, 3.31)
mb.obj("diffusers", [M_DIFF]); hb.obj("housings", [M_HOUS])

# violet ambient fill from above the aisle (a long soft source, like a coloured cove light)
for xv in (-0.5, 0.5):
    l = bpy.data.lights.new("violet", 'AREA'); l.shape = 'RECTANGLE'; l.size = 0.4; l.size_y = LEN1 - LEN0; l.energy = 650
    l.color = lin("#7b4fe0")[:3]; lo = bpy.data.objects.new("violet", l); sc.collection.objects.link(lo); lo.location = (xv, (LEN0 + LEN1) / 2, 3.25)

# ---------------- world: Blender's bundled studio-light HDRI for reflections; camera sees deep violet ----------------
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
bg = N["Background"]; env = N.new("ShaderNodeTexEnvironment")
hdr = os.path.join(os.path.dirname(bpy.__file__), "%d.%d" % bpy.app.version[:2], "datafiles", "studiolights", "world", "interior.exr")
if os.path.exists(hdr): env.image = bpy.data.images.load(hdr); L.new(env.outputs[0], bg.inputs[0])
bg.inputs[1].default_value = 0.12
lp = N.new("ShaderNodeLightPath"); bg2 = N.new("ShaderNodeBackground"); bg2.inputs[0].default_value = lin("#0B0A2A"); bg2.inputs[1].default_value = 0.4
mx = N.new("ShaderNodeMixShader"); L.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); L.new(bg.outputs[0], mx.inputs[1]); L.new(bg2.outputs[0], mx.inputs[2])
L.new(mx.outputs[0], N["World Output"].inputs[0])

if A.haze == "volume":                  # true volumetric haze (light shafts) -- about 1.5x slower than the mist pass
    mv = bpy.data.materials.new("haze"); mv.use_nodes = True; nv = mv.node_tree.nodes; nv.remove(nv["Principled BSDF"])
    vs = nv.new("ShaderNodeVolumePrincipled"); vs.inputs["Density"].default_value = 0.014; vs.inputs["Color"].default_value = lin("#b9a2f2")
    vs.inputs["Anisotropy"].default_value = 0.3
    mv.node_tree.links.new(vs.outputs[0], nv["Material Output"].inputs["Volume"])
    mb = MB(); mb.box(-1.55, 1.55, LEN0, LEN1, 0.001, 3.3, 0); hz = mb.obj("haze", [mv]); hz.visible_shadow = False

# ---------------- camera: 24 mm full frame, f/2.2, linear dolly of exactly one pattern period ----------------
cam = bpy.data.cameras.new("cam"); cam.lens = 24; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.focus_distance = 4.5; cam.dof.aperture_fstop = 2.2; cam.dof.aperture_blades = 8
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
co.rotation_euler = (math.radians(91.0), 0, 0)
for f, y in ((1, -0.8), (NF + 1, -0.8 + TRAVEL)):
    co.location = (0.08, y, 1.42); co.keyframe_insert("location", frame=f)
ad = co.animation_data.action
try: curves = ad.fcurves
except AttributeError: curves = [fc for l in ad.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
for fc in curves:
    for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    fc.extrapolation = 'LINEAR'

# ---------------- render settings ----------------
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 2; cy.volume_bounces = 0
cy.use_fast_gi = True; cy.fast_gi_method = 'REPLACE'; sc.world.light_settings.ao_factor = 1.0; sc.world.light_settings.distance = 3.0
cy.ao_bounces_render = 1
cy.transparent_max_bounces = 6; cy.volume_step_rate = 4.0; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 8.0; cy.use_auto_tile = True; cy.tile_size = 1024; cy.seed = A.seed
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

if A.haze == "mist":                    # depth haze from the mist pass, mixed in the compositor (scene-linear)
    sc.view_layers[0].use_pass_mist = True
    ms = sc.world.mist_settings; ms.start = 1.0; ms.depth = 45.0; ms.falloff = 'LINEAR'
    ng = bpy.data.node_groups.new("fog", 'CompositorNodeTree'); sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    Nn, Ll = ng.nodes, ng.links
    rl = Nn.new('CompositorNodeRLayers'); out = Nn.new('NodeGroupOutput')
    amt = Nn.new('ShaderNodeMapRange'); amt.inputs["To Max"].default_value = 0.85
    Ll.new(rl.outputs["Mist"], amt.inputs["Value"])
    mx = Nn.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MIX'
    mx.inputs[7].default_value = [c * 0.55 for c in lin("#6a58c8")[:3]] + [1.0]     # violet-blue haze glow
    Ll.new(amt.outputs[0], mx.inputs[0]); Ll.new(rl.outputs["Image"], mx.inputs[6]); Ll.new(mx.outputs[2], out.inputs[0])

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
