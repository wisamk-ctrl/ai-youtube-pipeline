"""share-order-book: a dim allocation hall at night, a glass order wall filling with gold, path-traced in Cycles.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--check]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s) and loops seamlessly. Everything animated is a
function of the phase ph = (f-1)/300:
  - the camera drifts on a small closed ellipse down the centre aisle (sin/cos of 2*pi*ph);
  - every row of the wall runs its own allocation cycle c = fract(ph*n + off) with n = 1 or 2 whole cycles per loop
    and a random offset: an azure demand bar slides in, a segmented gold allocation bar grows into it and settles,
    the row holds, then fades to black and starts again. A row's sizes change only while it is dark, so nothing pops,
    and the staggered offsets keep the wall about three quarters full at every moment. Frame 301 == frame 1.
--preview : 640x360, 12 samples. Final: 16 samples (contract floor), adaptive, OIDN albedo+normal, ACCURATE.

Built from nothing each run, procedural only. No digits, labels, text, logos, axes or people.
"""
import argparse, math, os, sys, time
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
if '--' in argv: argv = argv[argv.index('--') + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(HERE, "out")); ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=1); ap.add_argument("--res", default="1920x1080")
ap.add_argument("--samples", type=int, default=16); ap.add_argument("--preview", action="store_true")
ap.add_argument("--threads", type=int, default=0); ap.add_argument("--no-post", action="store_true")
ap.add_argument("--check", action="store_true", help="build only, print framing checks, no render")
A = ap.parse_args(argv)
if A.preview: A.res, A.samples = "640x360", 12
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300

# ------------------------------------------------------------------ layout (metres; +y = towards the order wall)
X0, X1, Y0, Y1, RZ = -10.8, 13.5, -5.0, 20.6, 7.6
WALL_Y = 20.0                                   # front face of the glass order wall
WX0, WW, WZ0, WH = -6.0, 16.0, 1.45, 4.8        # wall extent (x from WX0, z from WZ0)
DESK_ROWS = [0.6, 4.1, 7.6, 11.1]               # desk front edges (traders face the wall)
BANK_X = [(-7.2, -1.4), (-3.4, 2.4)]             # two desk banks either side of the centre aisle

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
try: bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
except Exception: pass

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def hash01(k, s=0.0):
    v = math.sin(k * 12.9898 + s * 78.233) * 43758.5453
    return v - math.floor(v)

# ================================================================== node helpers
def new_mat(name):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]

def pr(m, col, rough=0.5, metal=0.0, coat=0.0, spec=0.5):
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col) if isinstance(col, str) else col
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat; b.inputs["Specular IOR Level"].default_value = spec
    return b

def node(N, t, **kw):
    n = N.new(t)
    for k, v in kw.items():
        if k in n.inputs: n.inputs[k].default_value = v
        else: setattr(n, k, v)
    return n

def mth(N, L, op, a, b=None):
    n = N.new("ShaderNodeMath"); n.operation = op
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): n.inputs[i].default_value = x
        else: L.new(x, n.inputs[i])
    return n.outputs[0]

def mixc(N, L, fac, c1, c2):
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'
    if isinstance(fac, (int, float)): mx.inputs[0].default_value = fac
    else: L.new(fac, mx.inputs[0])
    for sock, c in ((mx.inputs[6], c1), (mx.inputs[7], c2)):
        if isinstance(c, (list, tuple)): sock.default_value = c
        else: L.new(c, sock)
    return mx.outputs[2]

def maprange(N, L, v, a, b, c=0.0, d=1.0):
    n = N.new("ShaderNodeMapRange"); n.inputs[1].default_value = a; n.inputs[2].default_value = b
    n.inputs[3].default_value = c; n.inputs[4].default_value = d; L.new(v, n.inputs[0]); return n.outputs[0]

def bump(N, L, b, h, strength, dist=0.002):
    bn = N.new("ShaderNodeBump"); bn.inputs["Strength"].default_value = strength
    bn.inputs["Distance"].default_value = dist; L.new(h, bn.inputs["Height"]); L.new(bn.outputs[0], b.inputs["Normal"])
    return bn

def sep(N, L, v):
    s = N.new("ShaderNodeSeparateXYZ"); L.new(v, s.inputs[0]); return s.outputs[0], s.outputs[1], s.outputs[2]

def obj_co(N): return N.new("ShaderNodeTexCoord").outputs["Object"]

PHASE_NODES = []
def phase_node(N):
    n = N.new("ShaderNodeValue"); n.name = "PHASE"; n.outputs[0].default_value = 0.0
    PHASE_NODES.append(n); return n.outputs[0]

class X:
    """tiny expression builder over shader Math nodes (keeps the wall shader readable)"""
    N = L = None
    def __init__(s, sock): s.s = sock
    @staticmethod
    def op(name, a, b=None):
        n = X.N.new("ShaderNodeMath"); n.operation = name
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, X): X.L.new(v.s, n.inputs[i])
            else: n.inputs[i].default_value = float(v)
        return X(n.outputs[0])
    def __add__(s, o): return X.op('ADD', s, o)
    def __radd__(s, o): return X.op('ADD', o, s)
    def __sub__(s, o): return X.op('SUBTRACT', s, o)
    def __rsub__(s, o): return X.op('SUBTRACT', o, s)
    def __mul__(s, o): return X.op('MULTIPLY', s, o)
    def __rmul__(s, o): return X.op('MULTIPLY', o, s)
    def __truediv__(s, o): return X.op('DIVIDE', s, o)
    def __rtruediv__(s, o): return X.op('DIVIDE', o, s)
    def __neg__(s): return X.op('MULTIPLY', s, -1.0)
def fract(a): return X.op('FRACT', a)
def floor(a): return X.op('FLOOR', a)
def fabs(a): return X.op('ABSOLUTE', a)
def fmin(a, b): return X.op('MINIMUM', a, b)
def fmax(a, b): return X.op('MAXIMUM', a, b)
def fmod(a, b): return X.op('FLOORED_MODULO', a, b)
def gt(a, b): return X.op('GREATER_THAN', a, b)
def lt(a, b): return X.op('LESS_THAN', a, b)
def fexp(a): return X.op('EXPONENT', a)
def powr(a, b): return X.op('POWER', a, b)
def clamp01(a): return fmin(fmax(a, 0.0), 1.0)
def sstep(e0, e1, v):
    n = X.N.new("ShaderNodeMapRange"); n.interpolation_type = 'SMOOTHSTEP'; n.clamp = True
    for i, val in ((1, e0), (2, e1), (0, v)):
        if isinstance(val, X): X.L.new(val.s, n.inputs[i])
        else: n.inputs[i].default_value = float(val)
    return X(n.outputs[0])
def hash3(a, b, c):
    """per-cell random numbers from integer ids: returns 4 values in [0,1)"""
    cb = X.N.new("ShaderNodeCombineXYZ")
    for i, v in enumerate((a, b, c)):
        if isinstance(v, X): X.L.new(v.s, cb.inputs[i])
        else: cb.inputs[i].default_value = float(v)
    wn = X.N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '3D'; X.L.new(cb.outputs[0], wn.inputs["Vector"])
    sp = X.N.new("ShaderNodeSeparateColor"); X.L.new(wn.outputs["Color"], sp.inputs[0])
    return X(wn.outputs["Value"]), X(sp.outputs[0]), X(sp.outputs[1]), X(sp.outputs[2])
def colmul(col, v):
    """colour constant (linear rgb list) times scalar X -> colour socket"""
    n = X.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; n.blend_type = 'MULTIPLY'; n.inputs[0].default_value = 1.0
    n.inputs[6].default_value = col[:3] + [1.0]
    cb = X.N.new("ShaderNodeCombineColor")
    for i in range(3): X.L.new(v.s, cb.inputs[i])
    X.L.new(cb.outputs[0], n.inputs[7]); return n.outputs[2]
def coladd(a, b):
    n = X.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; n.blend_type = 'ADD'; n.inputs[0].default_value = 1.0
    X.L.new(a, n.inputs[6]); X.L.new(b, n.inputs[7]); return n.outputs[2]

# ================================================================== materials
def granite_floor():
    """polished black granite, 1.2 m slabs: mica flecks, per-slab tone, hairline joints, polish dulled along the
    walkways and in faint wipe marks, so the wall's reflection breaks up the way real stone does"""
    m, N, L, b = new_mat("granite_floor"); pr(m, "#111113", 0.08, 0, 0, 0.55)
    vec = obj_co(N); x, y, z = sep(N, L, vec)
    t = 1.2
    fx = mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', x, t)); fy = mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', y, t))
    cid = N.new("ShaderNodeCombineXYZ"); L.new(fx, cid.inputs[0]); L.new(fy, cid.inputs[1])
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '3D'; L.new(cid.outputs[0], wn.inputs["Vector"])
    fl = node(N, "ShaderNodeTexVoronoi", Scale=140.0); fl.voronoi_dimensions = '2D'; L.new(vec, fl.inputs["Vector"])
    fleck = mth(N, L, 'MULTIPLY', maprange(N, L, fl.outputs["Distance"], 0.12, 0.0), mth(N, L, 'GREATER_THAN', fl.outputs["Color"], 0.72))
    fl2 = node(N, "ShaderNodeTexNoise", Scale=60.0, Detail=0.0); L.new(vec, fl2.inputs[0])
    cloud = node(N, "ShaderNodeTexNoise", Scale=0.9, Detail=2.0, Roughness=0.6); L.new(vec, cloud.inputs[0])
    base = mixc(N, L, maprange(N, L, cloud.outputs[0], 0.3, 0.7), lin("#0c0c0e"), lin("#1b1a1d"))
    base = mixc(N, L, mth(N, L, 'MULTIPLY', wn.outputs["Value"], 0.5), base, lin("#17161a"))
    base = mixc(N, L, maprange(N, L, fl2.outputs[0], 0.55, 0.7, 0.0, 0.35), base, lin("#2c2a2e"))
    col = mixc(N, L, mth(N, L, 'MULTIPLY', fleck, 0.7), base, lin("#8a8782"))
    jx = mth(N, L, 'PINGPONG', x, t / 2); jy = mth(N, L, 'PINGPONG', y, t / 2)
    joint = maprange(N, L, mth(N, L, 'MINIMUM', jx, jy), 0.0008, 0.002, 1.0, 0.0)
    col = mixc(N, L, joint, col, lin("#050505"))
    L.new(col, b.inputs["Base Color"])
    # roughness: mostly mirror polish, broad soft dull patches, the aisle and the desk lanes a little more worn
    rn = node(N, "ShaderNodeTexNoise", Scale=0.6, Detail=1.0, Roughness=0.65); L.new(vec, rn.inputs[0])
    r = maprange(N, L, rn.outputs[0], 0.35, 0.75, 0.03, 0.12)
    aisle = maprange(N, L, mth(N, L, 'ABSOLUTE', x), 0.3, 1.0, 0.015, 0.0)
    r = mth(N, L, 'ADD', r, aisle)
    wm = N.new("ShaderNodeMapping"); wm.inputs["Scale"].default_value = (2.0, 9.0, 2.0)
    wm.inputs["Rotation"].default_value = (0, 0, 0.25); L.new(vec, wm.inputs[0])
    wipe = node(N, "ShaderNodeTexNoise", Scale=1.3, Detail=0.0); L.new(wm.outputs[0], wipe.inputs[0])
    r = mth(N, L, 'ADD', r, maprange(N, L, wipe.outputs[0], 0.58, 0.72, 0.0, 0.05))
    r = mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', wn.outputs["Value"], 0.03))
    L.new(mth(N, L, 'MAXIMUM', r, mth(N, L, 'MULTIPLY', joint, 0.5)), b.inputs["Roughness"])
    bump(N, L, b, mth(N, L, 'SUBTRACT', 1.0, joint), 0.25, 0.0012)
    return m

def wood_mat(name, dark="#3a2417", light="#6b4529", rough=0.32, coat=0.0, along='X'):
    m, N, L, b = new_mat(name); pr(m, dark, rough, 0, coat)
    b.inputs["Coat Roughness"].default_value = 0.1
    vec = obj_co(N)
    mp = node(N, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.2, 26.0, 26.0) if along == 'X' else (26.0, 1.2, 26.0) if along == 'Y' else (26.0, 26.0, 1.2)
    L.new(vec, mp.inputs[0])
    n1 = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=1.0, Roughness=0.55, Distortion=0.6); L.new(mp.outputs[0], n1.inputs[0])
    wv = node(N, "ShaderNodeTexWave", Scale=0.9, Distortion=7.0, Detail=0.0); wv.wave_type = 'BANDS'
    wv.bands_direction = 'Y' if along == 'X' else 'X'
    L.new(mp.outputs[0], wv.inputs[0])
    if name == 'desk_oak': g = maprange(N, L, mth(N, L, 'MULTIPLY', n1.outputs[0], wv.outputs[1]), 0.05, 0.55)
    else: g = maprange(N, L, n1.outputs[0], 0.35, 0.65)      # architectural walnut far away: stretched noise is enough
    L.new(mixc(N, L, g, lin(dark), lin(light)), b.inputs["Base Color"])
    sm = node(N, "ShaderNodeTexNoise", Scale=2.5, Detail=1.0); L.new(vec, sm.inputs[0])
    L.new(maprange(N, L, sm.outputs[0], 0.35, 0.7, rough - 0.08, rough + 0.14), b.inputs["Roughness"])
    if name == 'desk_oak': bump(N, L, b, g, 0.06, 0.001)
    return m

def stone_mat(name, col, tile=(1.6, 0.8), rough=0.55):
    m, N, L, b = new_mat(name); pr(m, col, rough)
    vec = obj_co(N); x, y, z = sep(N, L, vec)
    hcoord = mth(N, L, 'ADD', x, y)
    jx = mth(N, L, 'PINGPONG', hcoord, tile[0] / 2); jz = mth(N, L, 'PINGPONG', z, tile[1] / 2)
    joint = maprange(N, L, mth(N, L, 'MINIMUM', jx, jz), 0.002, 0.004, 1.0, 0.0)
    st = N.new("ShaderNodeMapping"); st.inputs["Scale"].default_value = (3.0, 3.0, 14.0); L.new(vec, st.inputs[0])
    n1 = node(N, "ShaderNodeTexNoise", Scale=1.5, Detail=2.0, Roughness=0.6, Distortion=0.4); L.new(st.outputs[0], n1.inputs[0])
    pores = node(N, "ShaderNodeTexNoise", Scale=70.0, Detail=0.0); L.new(vec, pores.inputs[0])     # cheap pores
    pore = maprange(N, L, pores.outputs[0], 0.62, 0.72, 0.0, 1.0)
    c = mixc(N, L, maprange(N, L, n1.outputs[0], 0.35, 0.7), lin(col), [x_ * 0.8 for x_ in lin(col)[:3]] + [1])
    c = mixc(N, L, mth(N, L, 'MULTIPLY', pore, 0.4), c, [x_ * 0.6 for x_ in lin(col)[:3]] + [1])
    c = mixc(N, L, joint, c, lin("#060606"))
    L.new(c, b.inputs["Base Color"])
    rr = node(N, "ShaderNodeTexNoise", Scale=2.0, Detail=2.0); L.new(vec, rr.inputs[0])
    L.new(maprange(N, L, rr.outputs[0], 0.3, 0.7, rough - 0.08, rough + 0.1), b.inputs["Roughness"])
    bump(N, L, b, mth(N, L, 'SUBTRACT', 1.0, joint), 0.35, 0.003)
    return m

def simple(name, col, rough=0.5, metal=0.0, coat=0.0, noise_rough=0.0, aniso=0.0, smudge=0.0):
    m, N, L, b = new_mat(name); pr(m, col, rough, metal, coat)
    if aniso: b.inputs["Anisotropic"].default_value = aniso
    if noise_rough or smudge:
        vec = obj_co(N)
        nz = node(N, "ShaderNodeTexNoise", Scale=18.0, Detail=1.0); L.new(vec, nz.inputs[0])
        r = maprange(N, L, nz.outputs[0], 0.3, 0.7, rough - noise_rough, rough + noise_rough)
        if smudge:
            sv = node(N, "ShaderNodeTexVoronoi", Scale=34.0); L.new(vec, sv.inputs["Vector"])
            sn = node(N, "ShaderNodeTexNoise", Scale=7.0, Detail=3.0); L.new(vec, sn.inputs[0])
            blot = mth(N, L, 'MULTIPLY', maprange(N, L, sv.outputs["Distance"], 0.25, 0.05), maprange(N, L, sn.outputs[0], 0.45, 0.65))
            r = mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', blot, smudge))
        L.new(r, b.inputs["Roughness"])
        if noise_rough: bump(N, L, b, nz.outputs[0], 0.03, 0.001)
    return m

def brushed(name, col, rough=0.28):
    m, N, L, b = new_mat(name); pr(m, col, rough, 1.0)
    b.inputs["Anisotropic"].default_value = 0.6
    vec = obj_co(N)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (600.0, 2.0, 2.0); L.new(vec, mp.inputs[0])
    hl = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=1.0); L.new(mp.outputs[0], hl.inputs[0])
    L.new(maprange(N, L, hl.outputs[0], 0.3, 0.7, rough - 0.06, rough + 0.06), b.inputs["Roughness"])
    return m

def fabric_mat(name, col):
    m, N, L, b = new_mat(name); pr(m, col, 0.85)
    vec = obj_co(N)
    wv = node(N, "ShaderNodeTexWave", Scale=260.0, Distortion=0.0); L.new(vec, wv.inputs[0])
    nz = node(N, "ShaderNodeTexNoise", Scale=9.0, Detail=3.0); L.new(vec, nz.inputs[0])
    L.new(mixc(N, L, maprange(N, L, nz.outputs[0], 0.35, 0.65), lin(col), [c * 0.7 for c in lin(col)[:3]] + [1]), b.inputs["Base Color"])
    try: b.inputs["Sheen Weight"].default_value = 0.4
    except Exception: pass
    bump(N, L, b, wv.outputs[0], 0.15, 0.0006)
    return m

def emissive(name, col, strength, base="#111111"):
    m, N, L, b = new_mat(name); pr(m, base, 0.35)
    b.inputs["Emission Color"].default_value = lin(col) if isinstance(col, str) else col
    b.inputs["Emission Strength"].default_value = strength
    m.cycles.emission_sampling = 'NONE'
    return m

def clear_glass(name="glass", refl=0.07):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (0.9, 0.93, 0.93, 1)
    gl = N.new("ShaderNodeBsdfGlossy")
    vec = obj_co(N)
    sn = node(N, "ShaderNodeTexNoise", Scale=4.0, Detail=3.0); L.new(vec, sn.inputs[0])
    L.new(maprange(N, L, sn.outputs[0], 0.4, 0.7, 0.02, 0.12), gl.inputs["Roughness"])
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.15
    f = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', lw.outputs["Fresnel"], 0.5), refl)
    mx = N.new("ShaderNodeMixShader"); L.new(f, mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(gl.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs[0])
    return m

def city_mat():
    m = bpy.data.materials.new("city")
    try: m.use_nodes = True
    except Exception: pass
    N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    out = N.new("ShaderNodeOutputMaterial"); em = N.new("ShaderNodeEmission")
    vec = obj_co(N); x, y, z = sep(N, L, vec)
    sky = mixc(N, L, maprange(N, L, z, -2.0, 30.0), lin("#262566"), lin("#08091e"))
    vo = node(N, "ShaderNodeTexVoronoi", Scale=0.9); L.new(vec, vo.inputs["Vector"])
    win = maprange(N, L, vo.outputs["Distance"], 0.12, 0.05)
    keep = mth(N, L, 'GREATER_THAN', vo.outputs["Color"], 0.6)
    low = maprange(N, L, z, 14.0, 4.0)
    lights = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', win, keep), low)
    lc = mixc(N, L, maprange(N, L, vo.outputs["Distance"], 0.0, 0.12), lin("#ffcf8a"), lin("#9cc2ff"))
    c = N.new("ShaderNodeMix"); c.data_type = 'RGBA'; c.blend_type = 'ADD'; c.inputs[0].default_value = 1.0
    L.new(sky, c.inputs[6])
    cm = N.new("ShaderNodeMix"); cm.data_type = 'RGBA'; cm.blend_type = 'MULTIPLY'; cm.inputs[0].default_value = 1.0
    L.new(lc, cm.inputs[6]); L.new(mth(N, L, 'MULTIPLY', lights, 2.0), cm.inputs[7]); L.new(cm.outputs[2], c.inputs[7])
    L.new(c.outputs[2], em.inputs[0]); em.inputs[1].default_value = 1.0
    L.new(em.outputs[0], out.inputs[0])
    m.cycles.emission_sampling = 'NONE'
    return m

# ------------------------------------------------------------------ the order wall
# content layout in wall metres (u across from WX0, v up from WZ0): four books, one per 4 m glass pane, five
# bold rows each. The mullions sit in the gaps between books.
NB, MARG, GAP = 4, 0.25, 0.50
BW = (WW - 2 * MARG - (NB - 1) * GAP) / NB      # 3.5 m per book
PER = BW + GAP                                  # 4.0 m = pane width
NR, RM = 4, 0.42                                # rows per book, top/bottom margin
RP = (WH - 2 * RM) / NR                         # 0.79 m row pitch
BH = 0.40                                       # bar height
BX0, BTAIL = 0.22, 0.25                         # bar start inside a book, right margin
LMAX = BW - BX0 - BTAIL
LED_D = 0.30                                    # LED surface sits this far behind the front glass

def order_wall_mat():
    """LED surface behind the structural glass. Four abstract order books, five bold rows each. Per row an azure
    demand bar slides in, a gold allocation bar grows into it with a soft glowing head, settles with a gentle
    swell, holds, then the row fades out before its next cycle. Soft emissive falloff and a faint halo around
    every bar. No glyphs, digits, axes or labels."""
    m, N, L, b = new_mat("order_wall"); pr(m, "#020203", 0.45, 0, 0, 0.3)
    X.N, X.L = N, L
    vec = obj_co(N); xs, _, zs = sep(N, L, vec)
    u = X(xs); v = X(zs); ph = X(phase_node(N))
    # LED cabinets 0.5 x 0.5 m: a few % brightness mismatch and hairline seams (what real walls look like)
    cu = floor(u / 0.5); cv = floor(v / 0.5)
    c1, c2, _, _ = hash3(cu, cv, 3.0)
    cab = 0.955 + 0.075 * c1
    su = fabs(u / 0.5 - floor(u / 0.5 + 0.5)) * 0.5; sv = fabs(v / 0.5 - floor(v / 0.5 + 0.5)) * 0.5
    seam = 1.0 - 0.4 * (1.0 - sstep(0.0015, 0.004, fmin(su, sv)))
    # books and rows
    ub = u - MARG
    bi = floor(ub / PER); lx = ub - bi * PER
    inbook = sstep(-0.15, 0.0, ub) * (1.0 - sstep(BW, BW + 0.2, lx)) * lt(bi, NB - 0.5)
    vr = v - RM
    ri = floor(vr / RP); lz = vr - ri * RP
    inrow = gt(ri, -0.5) * lt(ri, NR - 0.5)
    vy = fabs(lz - RP / 2)                                     # distance from the row centre line
    dy = fmax(vy - BH / 2, 0.0)
    # per-row cycle: n = 1 or 2 whole cycles per loop, random offset
    r0, r1, r2, r3 = hash3(bi, ri, 11.0)
    n = 1.0 + gt(r0, 0.6)
    pc = ph * n + r1
    c = fract(pc)
    k = fmod(floor(pc), n)                                     # which cycle of the loop -> new sizes per cycle
    h0, h1, h2, _ = hash3(bi * 17.0 + ri, k, 29.0)
    D = LMAX * (0.45 + 0.55 * h0)                              # demand (orders)
    Aa = D * (0.35 + 0.55 * h1)                                # allocation (what is filled)
    dIn = sstep(0.0, 0.12, c)
    gt_ = clamp01((c - 0.14) / 0.36)
    g = 1.0 - powr(1.0 - gt_, 3.0)                             # ease-out growth
    fo = 1.0 - sstep(0.85, 0.975, c)                           # row fade before the next cycle
    x = lx - BX0
    dlen = D * (1.0 - powr(1.0 - dIn, 3.0))
    glen = Aa * g
    def bar(length, soft, halo_w):
        dx = fmax(fmax(-1.0 * x, x - length), 0.0)
        d = X.op('SQRT', dx * dx + dy * dy)
        body = 1.0 - sstep(0.0, soft, d)
        prof = 0.82 + 0.18 * (1.0 - sstep(0.0, BH / 2, vy))    # slightly brighter centre line
        halo = fexp(-1.0 * (d / halo_w) * (d / halo_w))
        return body * prof, halo
    dbody, dhalo = bar(dlen, 0.035, 0.10)
    gbody, ghalo = bar(glen, 0.03, 0.13)
    dgate = sstep(0.0, 0.06, dIn); ggate = sstep(0.0, 0.03, gt_)   # nothing visible at zero length
    vis = fo * inbook * inrow
    head = fexp(-1.0 * powr(fabs(x - glen) / 0.18, 2.0)) * sstep(0.0, 0.04, gt_) * (1.0 - 0.8 * sstep(0.65, 1.0, gt_))
    settle = sstep(0.48, 0.50, c) * fexp(-1.0 * fmax(c - 0.50, 0.0) / 0.10) * 0.9      # glows briefly as it settles
    # the energy stream: gold light enters at the book's left edge and runs along the row's centre line into the
    # growing bar, pooling at its head. Dashes travel right at a whole number of wavelengths per loop (seamless).
    flow = 0.5 + 0.5 * X.op('COSINE', (x / 0.42 - ph * 36.0) * (2.0 * math.pi))
    flow = powr(flow, 3.0)
    s_on = sstep(0.10, 0.16, c) * (1.0 - sstep(0.44, 0.56, c))
    s_x = sstep(-BX0, -BX0 + 0.06, x) * (1.0 - sstep(glen - 0.02, glen + 0.06, x))
    s_y = fexp(-1.0 * (vy / 0.035) * (vy / 0.035))
    stream_i = s_y * s_x * s_on * (0.25 + 0.75 * flow) * fo * inbook * inrow
    pool = fexp(-1.0 * powr(fabs(x - glen) / 0.22, 2.0)) * fexp(-1.0 * (vy / 0.25) * (vy / 0.25)) * s_on * ggate * fo * inbook * inrow
    gold_i = (gbody * (0.85 + 0.9 * head + settle) + ghalo * 0.16) * ggate * vis
    dem_i = (dbody * (1.0 - gbody * 0.92) + dhalo * 0.10) * dgate * vis * (0.8 + 0.2 * h2)
    col = colmul([0.0016, 0.0018, 0.005], X.op('ADD', 1.0, 0.0))                          # wall black level
    col = coladd(col, colmul([c_ * 0.20 for c_ in lin("#3b82f6")[:3]], dem_i))
    gcol = [c_ ** 1.3 * 0.62 for c_ in lin("#d9b13b")[:3]]     # deeper gold so AgX keeps it gold, not cream
    col = coladd(col, colmul(gcol, gold_i))
    col = coladd(col, colmul([c_ ** 1.15 * 1.5 for c_ in lin("#e6c25a")[:3]], stream_i))   # hotter, paler core
    col = coladd(col, colmul(gcol, pool * 0.45))
    # a real screen: 16 mm LED pixel grid (faint moire on camera, as when filming a real wall) (dots, dark between), cabinet mismatch, and the colour/brightness shift
    # of LEDs seen off-axis (slightly cooler and dimmer at grazing angles)
    pu = fract(u / 0.016) - 0.5; pv = fract(v / 0.016) - 0.5
    dot = 1.0 - sstep(0.08, 0.20, pu * pu + pv * pv)
    grid = 0.84 + 0.18 * dot
    col = colmul_sock(col, cab * seam * grid)
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.5
    fac = X(lw.outputs["Facing"])
    tint = N.new("ShaderNodeMix"); tint.data_type = 'RGBA'; tint.inputs[6].default_value = (1.0, 1.0, 1.0, 1.0)
    tint.inputs[7].default_value = (0.80, 0.90, 1.08, 1.0); L.new(powr(fac, 1.6).s, tint.inputs[0])
    tm = N.new("ShaderNodeMix"); tm.data_type = 'RGBA'; tm.blend_type = 'MULTIPLY'; tm.inputs[0].default_value = 1.0
    L.new(col, tm.inputs[6]); L.new(tint.outputs[2], tm.inputs[7]); col = tm.outputs[2]
    L.new(col, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0
    m.cycles.emission_sampling = 'NONE'
    return m

def colmul_sock(colsock, v):
    n = X.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; n.blend_type = 'MULTIPLY'; n.inputs[0].default_value = 1.0
    X.L.new(colsock, n.inputs[6])
    cb = X.N.new("ShaderNodeCombineColor")
    for i in range(3): X.L.new(v.s, cb.inputs[i])
    X.L.new(cb.outputs[0], n.inputs[7]); return n.outputs[2]

M_FLOOR = granite_floor()
M_WALL = order_wall_mat()
M_DARKSTONE = stone_mat("dark_stone", "#26242a", (2.4, 1.2), 0.35)
M_WALNUT = wood_mat("walnut", along='X', rough=0.3)
M_WALNUT_Y = wood_mat("walnut_y", along='Y', dark="#2c1b11", light="#55361f", rough=0.4)
M_WALNUT_V = wood_mat("walnut_v", dark="#2f1d12", light="#55361f", rough=0.42, along='Z')
M_OAK_TOP = wood_mat("desk_oak", dark="#5a4330", light="#8a6a4b", rough=0.28, coat=0.3, along='X')
M_BLACKSTEEL = simple("black_steel", "#0d0d0f", 0.35, 0.8, noise_rough=0.06)
M_BRONZE = simple("bronze", "#5a3f26", 0.3, 1.0, noise_rough=0.06)
M_ALU = brushed("aluminium", "#a9abae", 0.3)
M_PLASTIC = simple("black_plastic", "#0b0b0c", 0.5, 0.0, noise_rough=0.08)
M_SCREEN_OFF = simple("monitor_off", "#030304", 0.06, 0.0, noise_rough=0.02, smudge=0.25)
M_KEYS = simple("keys", "#141416", 0.55, noise_rough=0.1)
M_MESH = fabric_mat("chair_mesh", "#17171b")
M_SEAT = fabric_mat("seat_fabric", "#222129")
M_PANEL = fabric_mat("desk_panel", "#1b1c22")
M_CEIL = simple("ceiling_black", "#0a0a0c", 0.8)
M_GLASS = clear_glass()
M_WALLGLASS = clear_glass("wall_glass", 0.11)
M_CITY = city_mat()
M_DL_LENS = emissive("downlight_lens", (1.0, 0.80, 0.58, 1), 12.0)
M_LED_C = emissive("led_cyan", "#22d3ee", 5.0)
M_LED_A = emissive("led_amber", "#f59e0b", 4.0)
M_FLUTE = stone_mat("fluted_stone", "#7a6a58", (3.0, 1.5), 0.45)
M_PAPER = simple("paper", "#d9d5cc", 0.85)
M_CABLE = simple("cable", "#0a0a0b", 0.4, noise_rough=0.05)
M_SHADE = emissive("lamp_shade", (1.0, 0.72, 0.45, 1), 4.0, base="#c9b49a")
M_GLOBE = emissive("pendant_globe", (1.0, 0.74, 0.48, 1), 1.2, base="#d0c0a8")

def soffit_mat():
    """the soffit above the walnut baffles, washed by hidden warm cove light: a soft mottled glow seen between
    the baffles gives the ceiling depth (emission, not light-sampled, so it costs nothing)"""
    m, N, L, b = new_mat("soffit"); pr(m, "#0a0a0c", 0.8)
    vec = obj_co(N); x, y, z = sep(N, L, vec)
    nz = node(N, "ShaderNodeTexNoise", Scale=0.35, Detail=1.0); L.new(vec, nz.inputs[0])
    band = mth(N, L, 'ADD', 0.35, mth(N, L, 'MULTIPLY', 0.65, maprange(N, L, nz.outputs[0], 0.35, 0.65)))
    far = maprange(N, L, y, -4.0, 20.0, 0.6, 1.0)
    b.inputs["Emission Color"].default_value = (1.0, 0.66, 0.40, 1)
    L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', band, far), 0.55), b.inputs["Emission Strength"])
    m.cycles.emission_sampling = 'NONE'
    return m
M_SOFFIT = soffit_mat()

# ================================================================== geometry helpers
class MB:
    def __init__(self): self.bm = bmesh.new(); self.mats = []
    def mi(self, mat):
        if mat not in self.mats: self.mats.append(mat)
        return self.mats.index(mat)
    def _tagf(self, verts, mat):
        idx = self.mi(mat)
        for f in {f for v in verts for f in v.link_faces}: f.material_index = idx
    def box(self, c, size, mat, rot=(0, 0, 0)):
        M = Matrix.Translation(Vector(c)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M); self._tagf(r["verts"], mat)
    def cyl(self, c, r1, depth, mat, segs=24, r2=None, rot=(0, 0, 0)):
        M = Matrix.Translation(Vector(c)) @ Euler(rot).to_matrix().to_4x4()
        r = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=segs, radius1=r1, radius2=r1 if r2 is None else r2, depth=depth, matrix=M)
        self._tagf(r["verts"], mat)
    def obj(self, name, loc=(0, 0, 0), rot=(0, 0, 0), bevel=0.0, segs=2, smooth=True):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new(name); self.bm.to_mesh(me); self.bm.free()
        for m in self.mats: me.materials.append(m)
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot
        if bevel:
            if smooth:
                for p in me.polygons: p.use_smooth = True
            bv = o.modifiers.new("bevel", 'BEVEL'); bv.width = bevel; bv.segments = segs; bv.limit_method = 'ANGLE'
            bv.angle_limit = math.radians(40)
        try: o.modifiers.new("wn", 'WEIGHTED_NORMAL').keep_sharp = True
        except Exception: pass
        return o

_BAKED = {}
def inst(src, name, loc, rotz=0.0):
    if src.name not in _BAKED:
        dg = bpy.context.evaluated_depsgraph_get()
        _BAKED[src.name] = bpy.data.meshes.new_from_object(src.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    o = bpy.data.objects.new(name, _BAKED[src.name]); sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (0, 0, rotz)
    return o

def proto(o):
    o.hide_render = True; o.hide_viewport = True; return o

def plane_obj(name, verts, mat):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], [list(range(len(verts)))]); me.materials.append(mat)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o

# ================================================================== architecture
plane_obj("floor", [(X0, Y0, 0), (X1, Y0, 0), (X1, Y1, 0), (X0, Y1, 0)], M_FLOOR)

# the order wall: LED surface recessed LED_D behind a front of 4 m structural glass panes. Deep bevelled black
# mullions between the panes (in the book gaps) and a deep frame make a real niche, so the bars sit behind
# the glass with visible parallax and the glass carries the room's reflections.
WCX = WX0 + WW / 2
wo = plane_obj("order_wall", [(0, 0, 0), (WW, 0, 0), (WW, 0, WH), (0, 0, WH)], M_WALL)
wo.location = (WX0, WALL_Y + LED_D, WZ0)
mb = MB()
fr = 0.16; dep = LED_D + 0.06; yc = WALL_Y + LED_D / 2 - 0.01
mb.box((WCX, yc, WZ0 - fr / 2), (WW + 2 * fr, dep, fr), M_BLACKSTEEL)
mb.box((WCX, yc, WZ0 + WH + fr / 2), (WW + 2 * fr, dep, fr), M_BLACKSTEEL)
for sx in (-1, 1): mb.box((WCX + sx * (WW / 2 + fr / 2), yc, WZ0 + WH / 2), (fr, dep, WH + 2 * fr), M_BLACKSTEEL)
for j in range(1, NB):                                   # mullions in the book gaps
    jx = WX0 + j * PER
    mb.box((jx, yc, WZ0 + WH / 2), (0.075, dep, WH), M_BLACKSTEEL)
    mb.box((jx, WALL_Y - 0.035, WZ0 + WH / 2), (0.11, 0.04, WH), M_BLACKSTEEL)        # pressure cap
mb.obj("wall_frame", bevel=0.012, segs=3)
for j in range(NB):                                      # the panes (single surface: one transparent hit, cheaper)
    gx0, gx1 = WX0 + j * PER + 0.04, WX0 + (j + 1) * PER - 0.04
    plane_obj("wall_glass_%d" % j, [(gx0, WALL_Y, WZ0), (gx1, WALL_Y, WZ0), (gx1, WALL_Y, WZ0 + WH), (gx0, WALL_Y, WZ0 + WH)], M_WALLGLASS)
# a slim silicone joint where two 2 m glass leaves meet inside each pane (crosses the bars, reads as glass)
mb = MB()
for j in range(NB):
    mb.box((WX0 + (j + 0.5) * PER, WALL_Y - 0.009, WZ0 + WH / 2), (0.012, 0.004, WH), M_PLASTIC)
mb.obj("glass_joints")

# back wall: dark stone surround, a low stone plinth under the wall, walnut fins above it
mb = MB()
mb.box(((X0 + X1) / 2, Y1 + 0.15, RZ / 2), (X1 - X0, 0.3, RZ + 0.2), M_DARKSTONE)            # behind the LEDs
SY = (WALL_Y + Y1) / 2; SD = Y1 - WALL_Y; OX0, OX1 = WX0 - fr, WX0 + WW + fr; OZ0, OZ1 = WZ0 - fr, WZ0 + WH + fr
mb.box(((X0 + OX0) / 2, SY, RZ / 2), (OX0 - X0, SD, RZ + 0.2), M_DARKSTONE)                 # surround with the niche
mb.box(((X1 + OX1) / 2, SY, RZ / 2), (X1 - OX1, SD, RZ + 0.2), M_DARKSTONE)
mb.box((WCX, SY, OZ0 / 2), (OX1 - OX0, SD, OZ0), M_DARKSTONE)
mb.box((WCX, SY, (OZ1 + RZ + 0.2) / 2), (OX1 - OX0, SD, RZ + 0.2 - OZ1), M_DARKSTONE)
mb.box((WCX, WALL_Y - 0.25, 0.14), (WW + 1.0, 0.5, 0.28), M_DARKSTONE)
mb.obj("back_wall", bevel=0.006)
mb = MB()
x = WX0 - 0.5
while x < WX0 + WW + 0.5:
    mb.box((x, WALL_Y - 0.06, (WZ0 + WH + 0.25 + RZ) / 2), (0.05, 0.12, RZ - (WZ0 + WH + 0.25)), M_WALNUT_V); x += 0.16
mb.obj("wall_fins", bevel=0.004)

# ceiling: black soffit above walnut baffles running towards the wall (lead the eye in)
mb = MB()
mb.box(((X0 + X1) / 2, (Y0 + Y1) / 2, RZ + 0.05), (X1 - X0, Y1 - Y0, 0.1), M_SOFFIT)
x = X0 + 0.25
while x < X1:
    mb.box((x, (Y0 + Y1) / 2, RZ - 0.45), (0.06, Y1 - Y0 - 0.6, 0.30), M_WALNUT_Y); x += 0.36
mb.obj("ceiling", bevel=0.004)

# downlights in the baffle gaps over the desks (the ones left on for the night)
SPOTS = [(-2.2, 4.6), (0.3, 8.1), (-6.6, 9.3), (6.6, 9.3), (0.0, 8.0), (0.0, 14.6), (-4.6, 14.0), (4.6, 14.0)]
mb = MB()
for sx, sy in SPOTS:
    mb.cyl((sx, sy, RZ - 0.02), 0.07, 0.02, M_DL_LENS, 20)
mb.obj("dl_lenses")

# left: fluted walnut wall; right: tall glazing with black fins and the night city beyond
mb = MB()
mb.box((X0 - 0.1, (Y0 + Y1) / 2, RZ / 2), (0.2, Y1 - Y0, RZ + 0.5), M_CEIL)
y = Y0 + 0.04
while y < Y1:
    mb.box((X0 + 0.04, y, 0.12 + (RZ - 0.5) / 2), (0.08, 0.05, RZ - 0.5), M_WALNUT_V); y += 0.09
mb.box((X0 + 0.09, (Y0 + Y1) / 2, 0.06), (0.18, Y1 - Y0, 0.12), M_BLACKSTEEL)
mb.obj("left_wall", bevel=0.006)
WIN_Z0, WIN_Z1 = 0.3, 6.9
mb = MB()
mb.box((X1 + 0.2, (Y0 + Y1) / 2, WIN_Z0 / 2), (0.4, Y1 - Y0, WIN_Z0), M_DARKSTONE)
mb.box((X1 + 0.2, (Y0 + Y1) / 2, (WIN_Z1 + RZ + 0.5) / 2), (0.4, Y1 - Y0, RZ + 0.5 - WIN_Z1), M_DARKSTONE)
y = Y0 + 0.5
while y < Y1:
    mb.box((X1 - 0.08, y, (WIN_Z0 + WIN_Z1) / 2), (0.32, 0.06, WIN_Z1 - WIN_Z0), M_BLACKSTEEL); y += 1.5
mb.box((X1 + 0.05, (Y0 + Y1) / 2, 3.4), (0.1, Y1 - Y0, 0.06), M_BLACKSTEEL)
mb.obj("window_wall", bevel=0.005)
plane_obj("window_glass", [(X1 + 0.12, Y0, WIN_Z0), (X1 + 0.12, Y0, WIN_Z1), (X1 + 0.12, Y1, WIN_Z1), (X1 + 0.12, Y1, WIN_Z0)], M_GLASS)
plane_obj("city", [(40, -60, -6), (40, -60, 40), (40, 80, 40), (40, 80, -6)], M_CITY)
mb = MB(); mb.box((0, Y0 - 0.15, RZ / 2), (X1 - X0, 0.3, RZ + 0.5), M_CEIL); mb.obj("front_wall")

# columns: square, clad in dark stone with a black-steel base
mb = MB()
mb.box((0, 0, RZ / 2), (0.8, 0.8, RZ), M_DARKSTONE); mb.box((0, 0, 0.06), (0.84, 0.84, 0.12), M_BLACKSTEEL)
COL = proto(mb.obj("column_proto", bevel=0.01))
for i, (cx, cy) in enumerate(((9.6, 6.0), (9.6, 13.5))):
    inst(COL, "column_%d" % i, (cx, cy, 0))

# fluted stone on the surround either side of the order wall (warm washer scallops graze the flutes)
mb = MB()
for (fx0, fx1) in ((X0 + 0.05, OX0 - 0.05), (OX1 + 0.05, X1 - 0.3)):
    x = fx0 + 0.06
    while x < fx1 - 0.05:
        mb.box((x, WALL_Y - 0.035, RZ / 2), (0.085, 0.07, RZ), M_FLUTE); x += 0.13
mb.obj("flutes", bevel=0.02, segs=2)

# left mezzanine: a stone-faced slab along the left wall with a frameless glass balustrade and a bronze rail,
# slim steel columns, puck downlights underneath and two warm floor-standing practicals glowing behind the glass
MZ_X, MZ_Y0, MZ_Z = -8.0, 4.2, 3.5
MZ_LAMPS = [(-8.75, 9.2), (-8.7, 15.2)]
mb = MB()
mb.box(((X0 + MZ_X) / 2, (MZ_Y0 + WALL_Y) / 2, MZ_Z + 0.15), (MZ_X - X0, WALL_Y - MZ_Y0, 0.30), M_DARKSTONE)     # slab
mb.box((MZ_X - 0.01, (MZ_Y0 + WALL_Y) / 2, MZ_Z + 0.15), (0.03, WALL_Y - MZ_Y0, 0.32), M_BRONZE)                # edge fascia
mb.box(((X0 + MZ_X) / 2, MZ_Y0 - 0.01, MZ_Z + 0.15), (MZ_X - X0, 0.03, 0.32), M_BRONZE)
mb.box((MZ_X + 0.06, (MZ_Y0 + WALL_Y) / 2, MZ_Z + 0.34), (0.08, WALL_Y - MZ_Y0, 0.08), M_BLACKSTEEL)            # glass shoe
mb.box((MZ_X + 0.06, (MZ_Y0 + WALL_Y) / 2, MZ_Z + 1.36), (0.07, WALL_Y - MZ_Y0, 0.05), M_BRONZE)                # handrail
mb.box(((X0 + MZ_X) / 2 + 0.03, MZ_Y0 + 0.06, MZ_Z + 1.36), (MZ_X - X0 - 0.06, 0.07, 0.05), M_BRONZE)
for cy_ in (11.0, 16.0):
    mb.cyl((MZ_X + 0.35, cy_, MZ_Z / 2), 0.11, MZ_Z, M_BRONZE, 24)
    mb.cyl((MZ_X + 0.35, cy_, 0.03), 0.16, 0.06, M_BLACKSTEEL, 24)
MZ_PUCKS = [(MZ_X - 0.9, y_) for y_ in (5.6, 8.6, 11.6, 14.6, 17.6)]
for (px, py) in MZ_PUCKS: mb.cyl((px, py, MZ_Z - 0.005), 0.05, 0.01, M_DL_LENS, 16)
for (lx_, ly_) in MZ_LAMPS:                                                                    # floor-standing practicals
    mb.cyl((lx_, ly_, MZ_Z + 0.31), 0.16, 0.02, M_BLACKSTEEL, 24)
    mb.cyl((lx_, ly_, MZ_Z + 0.75), 0.012, 0.85, M_BRONZE, 8)
    mb.cyl((lx_, ly_, MZ_Z + 1.25), 0.2, 0.3, M_SHADE, 32, r2=0.16)
mb.obj("mezzanine", bevel=0.006)
mb = MB()
mb.box((MZ_X + 0.06, (MZ_Y0 + WALL_Y) / 2, MZ_Z + 0.86), (0.012, WALL_Y - MZ_Y0 - 0.1, 0.96), M_GLASS)
mb.box(((X0 + MZ_X) / 2 + 0.03, MZ_Y0 + 0.06, MZ_Z + 0.86), (MZ_X - X0 - 0.1, 0.012, 0.96), M_GLASS)
mb.obj("balustrade_glass")
# glass panel joints in the balustrade
mb = MB()
y_ = MZ_Y0 + 1.6
while y_ < WALL_Y - 0.2:
    mb.box((MZ_X + 0.06, y_, MZ_Z + 0.86), (0.02, 0.01, 0.96), M_BLACKSTEEL); y_ += 1.6
mb.obj("balustrade_joints")

# two globe pendants on long drops, close to the lens on the left (soft, out of focus)
PENDANTS = [(-9.0, 0.5, 2.6), (-8.45, 6.3, 2.75)]
mb = MB()
for (px, py, pz) in PENDANTS:
    top = RZ if py < MZ_Y0 else MZ_Z
    mb.cyl((px, py, (pz + top) / 2), 0.004, top - pz, M_BLACKSTEEL, 6)
    mb.cyl((px, py, pz + 0.17), 0.035, 0.05, M_BRONZE, 16)
    s_ = bmesh.ops.create_uvsphere(mb.bm, u_segments=24, v_segments=12, radius=0.12,
                                   matrix=Matrix.Translation(Vector((px, py, pz))))
    mb._tagf(s_["verts"], M_GLOBE)
mb.obj("pendants", bevel=0.0)
for o_ in (bpy.data.objects["pendants"],):
    for p_ in o_.data.polygons: p_.use_smooth = True

# ================================================================== trading desks (traders face the wall)
DZ = 0.74
def cable(mb, pts, r=0.0045, mat=None):
    """a cable as a chain of thin cylinders through the given points (smooth enough at this scale)"""
    mat = mat or M_CABLE
    for a_, b_ in zip(pts[:-1], pts[1:]):
        a_, b_ = Vector(a_), Vector(b_); d_ = b_ - a_
        q = d_.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        M = Matrix.Translation((a_ + b_) / 2) @ q
        r_ = bmesh.ops.create_cone(mb.bm, cap_ends=False, segments=8, radius1=r, radius2=r, depth=d_.length + r, matrix=M)
        mb._tagf(r_["verts"], mat)

def bez(p0, p1, p2, n=10):
    return [tuple((1 - t) ** 2 * Vector(p0) + 2 * (1 - t) * t * Vector(p1) + t * t * Vector(p2)) for t in [i / n for i in range(n + 1)]]

def station_proto(name, nmon, seed):
    """one 1.6 m station on its own: monitors on a black arm bar (off), keyboard, mouse, a dealer phone, a PC
    tower under the desk with a tiny status LED; desk top is shared per bank and built separately"""
    mb = MB()
    mw, mh = 0.62, 0.37
    if nmon == 2: xs = [(-0.33, 0.10), (0.33, -0.10)]
    else: xs = [(-0.64, 0.24), (0.0, 0.0), (0.64, -0.24)]
    my = 0.20
    mb.box((0, my + 0.08, DZ + 0.02), (0.30, 0.22, 0.012), M_BLACKSTEEL)                      # base plate
    mb.box((0, my + 0.10, DZ + 0.22), (0.05, 0.04, 0.42), M_BLACKSTEEL)                       # pole
    mb.box((0, my + 0.08, DZ + 0.42), (abs(xs[0][0]) * 2 + 0.1, 0.04, 0.04), M_BLACKSTEEL)    # arm bar
    for (mx_, rz) in xs:
        rot = (math.radians(-6), 0, rz)
        R = Euler(rot).to_matrix()
        c = Vector((mx_, my, DZ + 0.43))
        mb.box(tuple(c), (mw, 0.045, mh), M_PLASTIC, rot=rot)                                 # housing
        mb.box(tuple(c + R @ Vector((0, -0.0215, 0.008))), (mw - 0.03, 0.003, mh - 0.045), M_SCREEN_OFF, rot=rot)
        for (bx_, bz_, bw_, bh_) in ((0, mh / 2 - 0.007, mw, 0.014), (0, -mh / 2 + 0.012, mw, 0.024),
                                      (mw / 2 - 0.007, 0, 0.014, mh), (-mw / 2 + 0.007, 0, 0.014, mh)):   # bezel lip, 6 mm proud
            mb.box(tuple(c + R @ Vector((bx_, -0.0255, bz_))), (bw_, 0.008, bh_), M_PLASTIC, rot=rot)
        mb.box(tuple(c + R @ Vector((0, 0.035, 0))), (0.16, 0.03, 0.16), M_PLASTIC, rot=rot)   # VESA hump
    mb.box((0, -0.16, DZ + 0.012), (0.44, 0.14, 0.022), M_PLASTIC)                            # keyboard
    mb.box((0, -0.165, DZ + 0.025), (0.41, 0.11, 0.006), M_KEYS)
    mb.box((0.33, -0.15, DZ + 0.015), (0.06, 0.10, 0.03), M_PLASTIC)                          # mouse
    mb.box((-0.55, -0.05, DZ + 0.04), (0.24, 0.2, 0.07), M_PLASTIC, rot=(math.radians(12), 0, 0.1))   # dealer phone
    mb.box((-0.55, -0.02, DZ + 0.09), (0.05, 0.18, 0.04), M_PLASTIC, rot=(0, 0, 0.1))
    mb.box((0.55, 0.05, 0.25), (0.2, 0.45, 0.44), M_PLASTIC)                                  # PC tower
    mb.box((0.62, -0.177, 0.43), (0.012, 0.004, 0.012), M_LED_C if hash01(seed) > 0.35 else M_LED_A)
    # cables: monitor feeds down the pole, keyboard lead across the desk, a power loop sagging under the desk
    cable(mb, bez((0.04, my + 0.12, DZ + 0.40), (0.06, my + 0.14, DZ + 0.15), (0.03, my + 0.2, DZ + 0.004)), 0.005)
    cable(mb, bez((0.0, -0.09, DZ + 0.012), (0.08, 0.06, DZ + 0.004), (0.02, my + 0.18, DZ + 0.004)), 0.003)
    cable(mb, bez((0.42, 0.25, DZ - 0.07), (0.30, 0.18, 0.18), (0.50, 0.20, 0.47)), 0.006)
    cable(mb, bez((-0.2, 0.3, DZ - 0.07), (-0.05, 0.25, 0.10), (0.46, 0.28, 0.03)), 0.006)
    if seed == 1.0:                                                         # closed laptop, a glass, papers
        mb.box((-0.30, -0.24, DZ + 0.009), (0.31, 0.22, 0.016), M_ALU, rot=(0, 0, 0.18))
        mb.cyl((0.52, -0.22, DZ + 0.048), 0.036, 0.095, M_GLASS, 24, r2=0.032)
        cable(mb, bez((-0.45, -0.22, DZ + 0.006), (-0.62, -0.05, DZ + 0.004), (-0.40, my + 0.15, DZ + 0.004)), 0.0032)
    elif seed == 2.0:
        for k_ in range(3):
            mb.box((-0.18 + 0.012 * k_, -0.30 + 0.008 * k_, DZ + 0.002 + 0.0022 * k_), (0.21, 0.297, 0.0018), M_PAPER,
                   rot=(0, 0, 0.25 - 0.09 * k_))
        mb.cyl((0.50, -0.28, DZ + 0.048), 0.036, 0.095, M_GLASS, 24, r2=0.032)
    else:
        mb.box((-0.26, -0.30, DZ + 0.008), (0.21, 0.29, 0.016), M_SEAT, rot=(0, 0, -0.2))       # closed notebook
        mb.box((0.10, -0.36, DZ + 0.002), (0.21, 0.297, 0.0018), M_PAPER, rot=(0, 0, 0.5))
        mb.box((-0.55, 0.12, DZ + 0.009), (0.31, 0.22, 0.016), M_ALU, rot=(0, 0, -0.35))
    return proto(mb.obj(name, bevel=0.003))

ST2 = station_proto("station2_proto", 2, 1.0)
ST3 = station_proto("station3_proto", 3, 2.0)
ST2B = station_proto("station2b_proto", 2, 3.0)

def chair_proto():
    mb = MB()
    for i in range(5):
        a = 2 * math.pi * i / 5
        mb.box((0.17 * math.cos(a), 0.17 * math.sin(a), 0.06), (0.34, 0.04, 0.03), M_ALU, rot=(0, 0, a))
        mb.cyl((0.33 * math.cos(a), 0.33 * math.sin(a), 0.03), 0.025, 0.04, M_PLASTIC, 12)
    mb.cyl((0, 0, 0.25), 0.03, 0.36, M_BLACKSTEEL, 16)
    mb.box((0, 0, 0.47), (0.5, 0.48, 0.08), M_SEAT)                                           # seat
    mb.box((0, -0.27, 0.80), (0.46, 0.04, 0.56), M_MESH, rot=(math.radians(-8), 0, 0))        # back (user faces +y)
    mb.box((0, -0.27, 0.53), (0.06, 0.06, 0.16), M_BLACKSTEEL)
    for sx in (-1, 1):
        mb.box((sx * 0.25, -0.05, 0.62), (0.04, 0.26, 0.03), M_PLASTIC)
        mb.box((sx * 0.25, -0.12, 0.54), (0.03, 0.03, 0.15), M_BLACKSTEEL)
    return proto(mb.obj("chair_proto", bevel=0.012, segs=2))
CH = chair_proto()

si = 0
for ri_, dy in enumerate(DESK_ROWS):
    for bi_, (bx0, bx1) in enumerate(BANK_X):
        if (bi_ == 0 and ri_ > 0) or (bi_ == 1 and ri_ not in (1, 2)): continue          # left of the aisle only the near row: keeps the floor open to the wall
        mb = MB()
        L_ = bx1 - bx0; cx = (bx0 + bx1) / 2
        mb.box((cx, dy + 0.4, DZ - 0.015), (L_, 0.8, 0.03), M_OAK_TOP)                          # top
        mb.box((cx, dy + 0.78, 0.42), (L_ - 0.1, 0.03, 0.58), M_PANEL)                          # modesty panel
        mb.box((cx, dy + 0.4, DZ - 0.05), (L_ - 0.1, 0.62, 0.04), M_BLACKSTEEL)                 # rail / cable tray
        for lx_ in np.linspace(bx0 + 0.04, bx1 - 0.04, 5):
            mb.box((lx_, dy + 0.4, (DZ - 0.03) / 2), (0.04, 0.7, DZ - 0.03), M_BLACKSTEEL)      # slab legs
        mb.obj("desk_%d_%d" % (ri_, bi_), bevel=0.004)
        n_st = 3
        for j in range(n_st):
            sx = bx0 + (j + 0.5) * L_ / n_st
            hv = hash01(si, 1.3)
            src = ST3 if hv > 0.66 else (ST2 if hv > 0.33 else ST2B)
            inst(src, "station_%d" % si, (sx, dy + 0.4, 0), 0.0)
            # chair: mostly tucked in, a few pushed back and turned
            if hash01(si, 2.1) > 0.12:
                pull = 0.25 + 0.55 * hash01(si, 3.3) ** 2
                inst(CH, "chair_%d" % si, (sx + 0.25 * (hash01(si, 4.4) - 0.5), dy - pull, 0), 0.7 * (hash01(si, 5.5) - 0.5) ** 3 * 4)
            si += 1

# a loose chair pushed away from the near desk, close to the lens (soft foreground, back to camera)
inst(CH, "chair_fg", (-8.15, 2.5, 0), 0.32)

# ================================================================== lighting
def light(name, kind, loc, energy, col, size=1.0, size_y=None, rot=(0, 0, 0), glossy=True):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = col[:3]
    if kind == 'AREA':
        ld.shape = 'RECTANGLE'; ld.size = size; ld.size_y = size_y or size
    o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot
    o.visible_camera = False
    if not glossy: o.visible_glossy = False
    return o, ld

WARM = (1.0, 0.76, 0.52)
for i, (sx, sy) in enumerate(SPOTS):
    o, ld = light("spot_%d" % i, 'SPOT', (sx, sy, RZ - 0.06), 2600.0 + 400 * hash01(i, 9), WARM)
    ld.spot_size = math.radians(38); ld.spot_blend = 0.55; ld.shadow_soft_size = 0.04
# the wall's own glow on the room (the wall emission itself is not light-sampled): gold + a little azure
WL_GOLD = light("wall_glow_gold", 'AREA', (WCX, WALL_Y - 0.25, WZ0 + WH / 2), 3200.0, lin("#e0b456"), WW, WH, rot=(-math.pi / 2, 0, 0), glossy=False)
WL_AZ = light("wall_glow_azure", 'AREA', (WCX, WALL_Y - 0.25, WZ0 + WH / 2), 450.0, lin("#3b6fe0"), WW, WH, rot=(-math.pi / 2, 0, 0), glossy=False)
# warm grazing washers on the dark stone either side of the order wall (scallops give the surround texture)
for i, wx in enumerate((-9.6, -8.0, 11.4, 12.9)):
    o, ld = light("wash_back_%d" % i, 'SPOT', (wx, WALL_Y - 0.5, RZ - 0.5), 520.0 + 120 * hash01(i, 6), WARM,
                  rot=(math.radians(22), math.radians(3 * (hash01(i, 2) - 0.5)), 0))
    ld.spot_size = math.radians(64); ld.spot_blend = 0.5; ld.shadow_soft_size = 0.04
# under the mezzanine: puck downlights; on it: two warm practicals; the two globe pendants by the lens
for i, (px, py) in enumerate(MZ_PUCKS):
    o, ld = light("puck_%d" % i, 'SPOT', (px, py, MZ_Z - 0.03), 420.0 + 90 * hash01(i, 12), WARM)
    ld.spot_size = math.radians(55); ld.spot_blend = 0.6; ld.shadow_soft_size = 0.03
for i, (lx_, ly_) in enumerate(MZ_LAMPS):
    o, ld = light("practical_%d" % i, 'POINT', (lx_, ly_, MZ_Z + 1.25), 70.0, (1.0, 0.70, 0.45))
    ld.shadow_soft_size = 0.15
for i, (px, py, pz) in enumerate(PENDANTS):
    o, ld = light("pendant_%d" % i, 'POINT', (px, py, pz), 95.0 if i == 0 else 60.0, (1.0, 0.72, 0.47))
    ld.shadow_soft_size = 0.14
o, ld = light("wash_flute_low", 'SPOT', (-7.1, WALL_Y - 0.6, MZ_Z - 0.15), 380.0, WARM, rot=(math.radians(20), 0, 0))
ld.spot_size = math.radians(60); ld.spot_blend = 0.5; ld.shadow_soft_size = 0.04
# cool city glow through the windows and an indigo ambient fill (keeps the shadows in the brand)
light("window_glow", 'AREA', (X1 + 0.6, 7.0, 3.4), 1100.0, lin("#4a5fd8"), 24.0, 6.5, rot=(0, math.radians(-90), 0), glossy=False)
light("indigo_fill", 'AREA', (0.0, 7.0, RZ - 0.8), 300.0, lin("#4c46c8"), 16.0, 22.0)

# world: near-black indigo
w = bpy.data.worlds.new("night"); sc.world = w
try: w.use_nodes = True
except Exception: pass
WN, WLk = w.node_tree.nodes, w.node_tree.links; WN.clear()
bg = WN.new("ShaderNodeBackground"); bg.inputs[0].default_value = lin("#0b0b1c"); bg.inputs[1].default_value = 1.0
out = WN.new("ShaderNodeOutputWorld"); WLk.new(bg.outputs[0], out.inputs[0])
w.mist_settings.start = 2.0; w.mist_settings.depth = 30.0; w.mist_settings.falloff = 'QUADRATIC'

# ================================================================== camera: a small closed drift down the centre aisle
cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.lens = 40.0; cam_d.sensor_width = 36.0; cam_d.clip_start = 0.05; cam_d.clip_end = 200
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 1.8; cam_d.dof.aperture_blades = 7; cam_d.dof.aperture_rotation = 0.25
C_MID = Vector((-9.2, -2.6, 1.72))
LOOK = Vector((0.9, WALL_Y, 3.0))
FOCUS_PT = Vector((WCX - 2.0, WALL_Y, WZ0 + WH / 2))
SWAY, PUSH = 0.55, 0.30
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF
    p = C_MID + Vector((SWAY * math.sin(ph), -PUSH * math.cos(ph), 0.03 * math.sin(2 * ph)))
    t = LOOK + Vector((-0.9 * math.sin(ph), 0, 0))
    return p, t
for f in range(-2, NF + 4):
    p, t = cam_at(f)
    cam.location = p; cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
    cam_d.dof.focus_distance = (FOCUS_PT - p).length; cam_d.dof.keyframe_insert("focus_distance", frame=f)
    phase = (f - 1) / NF
    for n_ in PHASE_NODES:
        n_.outputs[0].default_value = phase; n_.outputs[0].keyframe_insert("default_value", frame=f)

# ================================================================== render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.06; cy.adaptive_min_samples = 8
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try: cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
except Exception: pass
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 0; cy.volume_bounces = 0
cy.transparent_max_bounces = 4; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_direct = 0.0; cy.sample_clamp_indirect = 4.0; cy.blur_glossy = 1.0
try:
    cy.use_fast_gi = True; cy.fast_gi_method = 'REPLACE'; cy.ao_bounces_render = 1; w.light_settings.distance = 4.0
except Exception: pass
cy.use_auto_tile = False; cy.seed = 11
cy.use_light_tree = False             # ~18% faster here with no visible change (few, large lights)
sc.render.use_persistent_data = True
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = 1.0

# cheap haze: mist pass in the compositor, an indigo veil that thickens with distance (no volumes)
HAZE = (0.014, 0.012, 0.034)
try:
    sc.view_layers[0].use_pass_mist = True
    ng = bpy.data.node_groups.new("haze_comp", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new("CompositorNodeRLayers")
    go = ng.nodes.new("NodeGroupOutput")
    mx = ng.nodes.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'ADD'
    ml = ng.nodes.new("ShaderNodeMath"); ml.operation = 'MULTIPLY'; ml.inputs[1].default_value = 1.0
    ng.links.new(rl.outputs["Mist"], ml.inputs[0]); ng.links.new(ml.outputs[0], mx.inputs[0])
    ng.links.new(rl.outputs["Image"], mx.inputs[6]); mx.inputs[7].default_value = HAZE + (1.0,)
    ng.links.new(mx.outputs[2], go.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True
except Exception as e:
    print("compositor haze unavailable:", e)

# ================================================================== post: gentle lens finish (deterministic)
def post(path, frame):
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
    Hh, Ww, _ = im.shape
    yy, xx = np.mgrid[0:Hh, 0:Ww].astype(np.float32)
    nx = (xx - Ww / 2) / (Ww / 2); ny = (yy - Hh / 2) / (Hh / 2)
    vig = 1.0 - 0.20 * (0.78 * (nx * nx + ny * ny)) ** 1.3
    out = np.empty_like(im)
    for ch_, kk in ((0, 1.0008), (1, 1.0), (2, 0.9992)):
        sx = (xx - Ww / 2) * kk + Ww / 2; sy = (yy - Hh / 2) * kk + Hh / 2
        x0 = np.clip(np.floor(sx).astype(int), 0, Ww - 2); y0 = np.clip(np.floor(sy).astype(int), 0, Hh - 2)
        fx = np.clip(sx - x0, 0, 1); fy = np.clip(sy - y0, 0, 1); c = im[..., ch_]
        out[..., ch_] = (c[y0, x0] * (1 - fx) * (1 - fy) + c[y0, x0 + 1] * fx * (1 - fy) + c[y0 + 1, x0] * (1 - fx) * fy + c[y0 + 1, x0 + 1] * fx * fy)
    # light scattering in the hall's haze: a wide, faint bloom of the bright parts (the wall, the globes)
    small = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).resize((Ww // 8, Hh // 8), Image.BILINEAR)
    sm = np.asarray(small).astype(np.float32) / 255.0
    sm = np.clip(sm - 0.45, 0, 1) * 1.8
    from PIL import ImageFilter
    bl = Image.fromarray((np.clip(sm, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=max(2, Ww // 160)))
    bl = np.asarray(bl.resize((Ww, Hh), Image.BILINEAR)).astype(np.float32) / 255.0
    out = out + bl * 0.10
    out *= vig[..., None]
    lum = out.mean(-1, keepdims=True)
    out += np.clip(1.0 - lum * 3.0, 0, 1) * np.array([0.008, 0.005, 0.020], np.float32)
    rng = np.random.default_rng(1000 + ((frame - 1) % NF))
    g = rng.normal(0.0, 1.0, (Hh, Ww)).astype(np.float32)
    out += g[..., None] * 0.010 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=6)

if A.check:
    from bpy_extras.object_utils import world_to_camera_view
    print("BW %.3f RP %.3f LMAX %.3f" % (BW, RP, LMAX))
    print("wall light dir", tuple(round(c, 2) for c in (WL_GOLD[0].matrix_world.to_3x3() @ Vector((0, 0, -1)))))
    for f in (1, 76, 151, 226, 300, 301):
        sc.frame_set(f)
        print("frame", f, "cam", tuple(round(v, 3) for v in cam.location), "focus", round(cam_d.dof.focus_distance, 2),
              "phase", round(PHASE_NODES[0].outputs[0].default_value, 4))
        pts = [("wall_TL", Vector((WX0, WALL_Y, WZ0 + WH))), ("wall_BR", Vector((WX0 + WW, WALL_Y, WZ0))),
               ("wall_C", FOCUS_PT), ("d0_Lend", Vector((-7.2, DESK_ROWS[0], 1.2))), ("d0_Lin", Vector((-1.4, DESK_ROWS[0], 1.2))),
               ("d1_Lend", Vector((-7.2, DESK_ROWS[1], 1.2))), ("rb1_L", Vector((-3.4, 4.1, 1.2))), ("rb3_R", Vector((2.4, 11.1, 1.2))), ("rb1_R", Vector((2.4, 4.1, 1.2))), ("rb3_L", Vector((-3.4, 11.1, 1.2))), ("floor12L", Vector((-5.0, 12.0, 0.0))),
               ("pend0", Vector(PENDANTS[0])), ("pend1", Vector(PENDANTS[1])), ("chairfg", Vector((-8.15, 2.25, 1.05))),
               ("mz_edge4", Vector((MZ_X, MZ_Y0, MZ_Z))), ("mz_rail12", Vector((MZ_X, 12.0, MZ_Z + 1.36))), ("lamp1", Vector((MZ_LAMPS[0][0], MZ_LAMPS[0][1], MZ_Z + 1.25)))]
        for nm, pt in pts:
            v = world_to_camera_view(sc, cam, Vector(pt)); print("   %-10s x=%.2f y=%.2f z=%.1f" % (nm, v.x, v.y, v.z))
    print("objects", len(sc.objects)); sys.exit(0)

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True); dt = time.time() - t0
    if not A.no_post: post(sc.render.filepath, f)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, dt, W, H, A.samples), flush=True)
