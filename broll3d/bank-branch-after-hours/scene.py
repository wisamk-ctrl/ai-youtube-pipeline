"""bank-branch-after-hours: a modern Gulf bank branch at night, path-traced in Blender Cycles.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--check]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s) and loops seamlessly. Everything animated is a
function of the phase ph = 2*pi*(f-1)/300: the camera breathes along a slow push-in (forward on -cos(ph), a small
side drift on sin(ph)), light pulses leave the terminal at phase 0, 1/3 and 2/3 and travel the floor channel to the
back office in exactly one loop, the screen ripples three times per loop and the rack LEDs breathe at whole-number
rates. Frame 301 == frame 1.
--preview : 640x360, 12 samples. Final: 16 samples (contract floor), adaptive, OIDN albedo+normal, ACCURATE.

Built from nothing each run: procedural materials plus one numpy-drawn screen layout (tex/, abstract shapes only).
The empty marble banking hall is lit only by what a branch leaves on at night: a few warm downlight pools, the one
self-service terminal still awake (azure/cyan screen, a gold ring = the one thing that matters), its faint cyan
pulses running along a recessed floor channel to the glazed back office, where a single rack breathes; cool indigo
city glow through the finned windows; cheap depth haze from the mist pass. No text, logos, people or faces.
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

# ------------------------------------------------------------------ layout (metres; +y = towards the back office)
X0, X1, Y0, Y1, RZ = -8.0, 8.0, -5.0, 16.0, 6.0
OFF_Y1 = 20.5                       # back office depth
K = Vector((0.85, 2.9, 0.0))        # self-service terminal
K_ROT = math.radians(-24.0)         # turned a little towards the camera
CH_A = Vector((0.62, 3.25, 0.0))    # floor channel: from behind the terminal ...
CH_B = Vector((-0.30, 15.92, 0.0))  # ... to the back-office glass door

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

# ================================================================== screen layout drawn in code (abstract only)
TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)
SCREEN_PNG = os.path.join(TEX, "kiosk_screen_v1.png")
SW_M, SH_M = 0.36, 0.576            # screen size in metres (portrait 10:16)

def make_screen_png(path, w=640, h=1024):
    from PIL import Image
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = (xx + 0.5) / w; v = 1.0 - (yy + 0.5) / h          # v up
    X = (u - 0.5); Y = (v - 0.5) * (h / w)                  # width units
    def c(hx): return np.array(lin(hx)[:3], np.float32)
    img = (c("#050a1e")[None, None] * (1 - v[..., None]) + c("#0b1a44")[None, None] * v[..., None])
    img *= (1.0 - 0.35 * (X ** 2 * 2.2 + (Y / 1.6) ** 2 * 1.4))[..., None]
    def sm(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
    def over(img, mask, col, a=1.0): return img * (1 - mask[..., None] * a) + col[None, None] * (mask[..., None] * a)
    def add(img, mask, col): return img + col[None, None] * mask[..., None]
    # orb (centre 0.5, 0.60) in width units: Y of v=0.60
    oy = (0.60 - 0.5) * (h / w)
    r = np.sqrt(X ** 2 + (Y - oy) ** 2)
    core = sm(0.17, 0.0, r)
    img = add(img, core ** 1.6 * 0.9, c("#3b82f6"))
    img = add(img, sm(0.10, 0.0, r) ** 2 * 0.9, c("#22d3ee"))
    img = add(img, np.exp(-((r - 0.165) / 0.004) ** 2) * 0.8, c("#5aa8ff"))
    img = add(img, np.exp(-(r / 0.34) ** 2) * 0.18, c("#1d3d9a"))          # soft halo
    # four rounded tiles (no text, just a small glyph circle and two soft bars each)
    def rrect(cx, cy, hw, hh, rad):
        dx = np.maximum(np.abs(X - cx) - hw + rad, 0); dy = np.maximum(np.abs(Y - cy) - hh + rad, 0)
        d = np.sqrt(dx ** 2 + dy ** 2) - rad
        return d
    for (cx, vv) in ((-0.205, 0.275), (0.205, 0.275), (-0.205, 0.145), (0.205, 0.145)):
        cy = (vv - 0.5) * (h / w)
        d = rrect(cx, cy, 0.175, 0.075, 0.03)
        img = over(img, sm(0.003, -0.003, d), c("#0f2a6e"), 0.85)
        img = add(img, np.exp(-(np.abs(d) / 0.002) ** 2) * 0.35, c("#3b82f6"))
        gd = np.sqrt((X - (cx - 0.11)) ** 2 + (Y - cy) ** 2)
        img = add(img, sm(0.032, 0.026, gd) * 0.55, c("#22d3ee"))
        for k, (bw, by) in enumerate(((0.07, 0.018), (0.045, -0.016))):
            bd = rrect(cx + 0.0 + bw - 0.06, cy + by, bw, 0.007, 0.007)
            img = add(img, sm(0.002, -0.002, bd) * (0.28 if k == 0 else 0.16), c("#9cc2ff"))
    # header: three soft dots
    for i in (-1, 0, 1):
        dd = np.sqrt((X - i * 0.04) ** 2 + (Y - (0.92 - 0.5) * (h / w)) ** 2)
        img = add(img, sm(0.011, 0.007, dd) * 0.35, c("#9cc2ff"))
    # fine pixel structure (sub-pixel at distance, texture up close)
    img *= (0.94 + 0.06 * (np.sin(xx * math.pi * 0.5) ** 2))[..., None]
    out = np.clip(img, 0, 1)
    srgb = np.where(out <= 0.0031308, out * 12.92, 1.055 * np.power(out, 1 / 2.4) - 0.055)
    Image.fromarray((srgb * 255 + 0.5).astype(np.uint8)).save(path)

if not os.path.exists(SCREEN_PNG): make_screen_png(SCREEN_PNG)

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

# ================================================================== materials
def marble_mat():
    """polished cream marble, 1.2 x 0.6 m slabs: veins, per-slab tint, hairline joints, polish worn duller and
    a touch darker along the customer walkways, faint scuffs"""
    m, N, L, b = new_mat("marble"); pr(m, "#e3d8c6", 0.12, 0, 0, 0.5)
    vec = obj_co(N); x, y, z = sep(N, L, vec)
    tw, th = 1.2, 0.6
    fx = mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', x, tw))
    yo = mth(N, L, 'ADD', y, mth(N, L, 'MULTIPLY', mth(N, L, 'MODULO', fx, 2.0), th / 2))   # running bond
    fy = mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', yo, th))
    cid = N.new("ShaderNodeCombineXYZ"); L.new(fx, cid.inputs[0]); L.new(fy, cid.inputs[1])
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '3D'; L.new(cid.outputs[0], wn.inputs["Vector"])
    off = N.new("ShaderNodeVectorMath"); off.operation = 'MULTIPLY_ADD'
    L.new(wn.outputs["Color"], off.inputs[0]); off.inputs[1].default_value = (37.0, 53.0, 11.0); L.new(vec, off.inputs[2])
    sk = N.new("ShaderNodeMapping"); sk.inputs["Scale"].default_value = (0.8, 1.6, 1.0)
    sk.inputs["Rotation"].default_value = (0, 0, 0.6); L.new(off.outputs[0], sk.inputs[0])
    vn = node(N, "ShaderNodeTexNoise", Scale=0.55, Detail=5.0, Roughness=0.62, Distortion=1.6); L.new(sk.outputs[0], vn.inputs[0])
    dv = mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', vn.outputs[0], 0.5))
    vein = maprange(N, L, dv, 0.0, 0.007, 0.55, 0.0)
    vein2 = maprange(N, L, dv, 0.0, 0.09, 0.28, 0.0)
    v = mth(N, L, 'MAXIMUM', vein, vein2)
    cloud = node(N, "ShaderNodeTexNoise", Scale=1.4, Detail=3.0); L.new(off.outputs[0], cloud.inputs[0])
    base = mixc(N, L, maprange(N, L, cloud.outputs[0], 0.3, 0.7), lin("#ebe1cf"), lin("#d4c5ad"))
    tint = mixc(N, L, mth(N, L, 'MULTIPLY', wn.outputs["Value"], 0.45), base, lin("#c9b9a0"))
    col = mixc(N, L, v, tint, lin("#8f8371"))
    jx = mth(N, L, 'PINGPONG', x, tw / 2); jy = mth(N, L, 'PINGPONG', yo, th / 2)
    joint = maprange(N, L, mth(N, L, 'MINIMUM', jx, jy), 0.001, 0.0025, 1.0, 0.0)
    col = mixc(N, L, joint, col, lin("#6e6556"))
    # walkway wear: broad paths (entrance -> terminal, queue lane, aisle) dull the polish and darken slightly
    wear_n = node(N, "ShaderNodeTexNoise", Scale=0.35, Detail=2.0); L.new(vec, wear_n.inputs[0])
    aisle = maprange(N, L, mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', x, 0.3)), 0.6, 2.4, 1.0, 0.0)
    queue = maprange(N, L, mth(N, L, 'ABSOLUTE', mth(N, L, 'ADD', x, 4.3)), 0.3, 1.1, 1.0, 0.0)
    wear = mth(N, L, 'MULTIPLY', mth(N, L, 'MAXIMUM', aisle, queue), maprange(N, L, wear_n.outputs[0], 0.3, 0.7, 0.5, 1.0))
    col = mixc(N, L, mth(N, L, 'MULTIPLY', wear, 0.18), col, lin("#a69a88"))
    L.new(col, b.inputs["Base Color"])
    # scuffs: thin stretched noise streaks
    sm_ = N.new("ShaderNodeMapping"); sm_.inputs["Scale"].default_value = (6.0, 40.0, 6.0)
    sm_.inputs["Rotation"].default_value = (0, 0, 0.3); L.new(vec, sm_.inputs[0])
    sn = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=1.0); L.new(sm_.outputs[0], sn.inputs[0])
    scuff = maprange(N, L, sn.outputs[0], 0.66, 0.74)
    rn = node(N, "ShaderNodeTexNoise", Scale=0.8, Detail=3.0, Roughness=0.7); L.new(vec, rn.inputs[0])
    r = maprange(N, L, rn.outputs[0], 0.3, 0.75, 0.06, 0.17)
    r = mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', wear, 0.16))
    r = mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', scuff, 0.12))
    L.new(mth(N, L, 'MAXIMUM', r, mth(N, L, 'MULTIPLY', joint, 0.55)), b.inputs["Roughness"])
    bump(N, L, b, mth(N, L, 'SUBTRACT', 1.0, joint), 0.3, 0.0015)
    return m

def wood_mat(name, dark="#3a2417", light="#6b4529", rough=0.32, coat=0.0, along='X'):
    m, N, L, b = new_mat(name); pr(m, dark, rough, 0, coat)
    b.inputs["Coat Roughness"].default_value = 0.1
    vec = obj_co(N)
    mp = node(N, "ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.2, 26.0, 26.0) if along == 'X' else (26.0, 1.2, 26.0) if along == 'Y' else (26.0, 26.0, 1.2)
    L.new(vec, mp.inputs[0])
    n1 = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=3.0, Roughness=0.55, Distortion=0.6); L.new(mp.outputs[0], n1.inputs[0])
    wv = node(N, "ShaderNodeTexWave", Scale=0.9, Distortion=7.0, Detail=2.0); wv.wave_type = 'BANDS'
    wv.bands_direction = 'Y' if along == 'X' else 'X'
    L.new(mp.outputs[0], wv.inputs[0])
    g = maprange(N, L, mth(N, L, 'MULTIPLY', n1.outputs[0], wv.outputs[1]), 0.05, 0.55)
    L.new(mixc(N, L, g, lin(dark), lin(light)), b.inputs["Base Color"])
    sm = node(N, "ShaderNodeTexNoise", Scale=2.5, Detail=1.0); L.new(vec, sm.inputs[0])
    L.new(maprange(N, L, sm.outputs[0], 0.35, 0.7, rough - 0.08, rough + 0.14), b.inputs["Roughness"])
    bump(N, L, b, g, 0.06, 0.001)
    return m

def stone_mat(name="travertine", col="#cbb99c", tile=(1.6, 0.8), rough=0.55):
    m, N, L, b = new_mat(name); pr(m, col, rough)
    vec = obj_co(N); x, y, z = sep(N, L, vec)
    hcoord = mth(N, L, 'ADD', x, y)
    jx = mth(N, L, 'PINGPONG', hcoord, tile[0] / 2); jz = mth(N, L, 'PINGPONG', z, tile[1] / 2)
    joint = maprange(N, L, mth(N, L, 'MINIMUM', jx, jz), 0.002, 0.004, 1.0, 0.0)
    st = N.new("ShaderNodeMapping"); st.inputs["Scale"].default_value = (3.0, 3.0, 14.0); L.new(vec, st.inputs[0])
    n1 = node(N, "ShaderNodeTexNoise", Scale=1.5, Detail=4.0, Roughness=0.6, Distortion=0.4); L.new(st.outputs[0], n1.inputs[0])
    pores = node(N, "ShaderNodeTexVoronoi", Scale=80.0); L.new(vec, pores.inputs["Vector"])
    pore = maprange(N, L, pores.outputs["Distance"], 0.02, 0.08, 1.0, 0.0)
    c = mixc(N, L, maprange(N, L, n1.outputs[0], 0.35, 0.7), lin(col), [x_ * 0.85 for x_ in lin(col)[:3]] + [1])
    c = mixc(N, L, mth(N, L, 'MULTIPLY', pore, 0.5), c, lin("#8c7b62"))
    c = mixc(N, L, joint, c, lin("#3a3229"))
    # faint grime gathering low on the wall
    gz = maprange(N, L, z, 0.0, 0.6, 0.18, 0.0)
    c = mixc(N, L, gz, c, lin("#5e5446"))
    L.new(c, b.inputs["Base Color"])
    bump(N, L, b, mth(N, L, 'SUBTRACT', mth(N, L, 'SUBTRACT', 1.0, joint), mth(N, L, 'MULTIPLY', pore, 0.3)), 0.4, 0.004)
    return m

def simple(name, col, rough=0.5, metal=0.0, coat=0.0, noise_rough=0.0, aniso=0.0, smudge=0.0):
    m, N, L, b = new_mat(name); pr(m, col, rough, metal, coat)
    if aniso: b.inputs["Anisotropic"].default_value = aniso
    if noise_rough or smudge:
        vec = obj_co(N)
        nz = node(N, "ShaderNodeTexNoise", Scale=18.0, Detail=2.0); L.new(vec, nz.inputs[0])
        r = maprange(N, L, nz.outputs[0], 0.3, 0.7, rough - noise_rough, rough + noise_rough)
        if smudge:      # fingerprints / wipe marks: blotchy low-frequency roughness lift
            sv = node(N, "ShaderNodeTexVoronoi", Scale=34.0); L.new(vec, sv.inputs["Vector"])
            sn = node(N, "ShaderNodeTexNoise", Scale=7.0, Detail=3.0); L.new(vec, sn.inputs[0])
            blot = mth(N, L, 'MULTIPLY', maprange(N, L, sv.outputs["Distance"], 0.25, 0.05), maprange(N, L, sn.outputs[0], 0.45, 0.65))
            r = mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', blot, smudge))
        L.new(r, b.inputs["Roughness"])
        if noise_rough: bump(N, L, b, nz.outputs[0], 0.03, 0.001)
    return m

def brushed_steel(name="steel", col="#b4b7bb", rough=0.26):
    m, N, L, b = new_mat(name); pr(m, col, rough, 1.0)
    b.inputs["Anisotropic"].default_value = 0.65
    vec = obj_co(N)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.0, 2.0, 600.0); L.new(vec, mp.inputs[0])
    hl = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=1.0); L.new(mp.outputs[0], hl.inputs[0])
    sv = node(N, "ShaderNodeTexVoronoi", Scale=26.0); L.new(vec, sv.inputs["Vector"])
    sn = node(N, "ShaderNodeTexNoise", Scale=6.0, Detail=3.0); L.new(vec, sn.inputs[0])
    blot = mth(N, L, 'MULTIPLY', maprange(N, L, sv.outputs["Distance"], 0.25, 0.05), maprange(N, L, sn.outputs[0], 0.45, 0.65))
    r = mth(N, L, 'ADD', maprange(N, L, hl.outputs[0], 0.3, 0.7, rough - 0.05, rough + 0.05), mth(N, L, 'MULTIPLY', blot, 0.18))
    L.new(r, b.inputs["Roughness"])
    L.new(mixc(N, L, mth(N, L, 'MULTIPLY', blot, 0.4), lin(col), lin("#8d9096")), b.inputs["Base Color"])
    return m

def leather_mat(name="leather", col="#6a4630"):
    m, N, L, b = new_mat(name); pr(m, col, 0.48, 0, 0.1)
    vec = obj_co(N)
    vo = node(N, "ShaderNodeTexVoronoi", Scale=240.0); L.new(vec, vo.inputs["Vector"])
    nz = node(N, "ShaderNodeTexNoise", Scale=5.0, Detail=4.0); L.new(vec, nz.inputs[0])
    L.new(maprange(N, L, nz.outputs[0], 0.3, 0.7, 0.36, 0.62), b.inputs["Roughness"])
    L.new(mixc(N, L, maprange(N, L, nz.outputs[0], 0.3, 0.7), lin(col), [c * 0.75 for c in lin(col)[:3]] + [1]), b.inputs["Base Color"])
    bump(N, L, b, vo.outputs["Distance"], 0.16, 0.0008)
    return m

def plaster_mat():
    m, N, L, b = new_mat("plaster"); pr(m, "#d6cec2", 0.85)
    vec = obj_co(N)
    nz = node(N, "ShaderNodeTexNoise", Scale=3.0, Detail=4.0); L.new(vec, nz.inputs[0])
    L.new(mixc(N, L, maprange(N, L, nz.outputs[0], 0.35, 0.65), lin("#d9d1c5"), lin("#c9bfb1")), b.inputs["Base Color"])
    bump(N, L, b, nz.outputs[0], 0.05, 0.002)
    return m

def emissive(name, col, strength, base="#111111", sample=False):
    m, N, L, b = new_mat(name); pr(m, base, 0.35)
    b.inputs["Emission Color"].default_value = lin(col) if isinstance(col, str) else col
    b.inputs["Emission Strength"].default_value = strength
    if not sample: m.cycles.emission_sampling = 'NONE'
    return m

def clear_glass(name="glass", refl=0.09):
    """cheap architectural glass: transparent + a faint glossy reflection with gentle smudges (no transmission rays)"""
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (0.92, 0.95, 0.94, 1)
    gl = N.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.03
    vec = obj_co(N)
    sn = node(N, "ShaderNodeTexNoise", Scale=4.0, Detail=3.0); L.new(vec, sn.inputs[0])
    L.new(maprange(N, L, sn.outputs[0], 0.4, 0.7, 0.02, 0.12), gl.inputs["Roughness"])
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.15
    f = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', lw.outputs["Fresnel"], 0.5), refl)
    mx = N.new("ShaderNodeMixShader"); L.new(f, mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(gl.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs[0])
    return m

def frosted_glass():
    m = bpy.data.materials.new("frosted")
    try: m.use_nodes = True
    except Exception: pass
    N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    tl = N.new("ShaderNodeBsdfTranslucent"); tl.inputs[0].default_value = (0.45, 0.45, 0.44, 1)
    tr = N.new("ShaderNodeBsdfTransparent")
    gl = N.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.08
    a = N.new("ShaderNodeMixShader"); a.inputs[0].default_value = 0.45; L.new(tl.outputs[0], a.inputs[1]); L.new(tr.outputs[0], a.inputs[2])
    bmx = N.new("ShaderNodeMixShader"); bmx.inputs[0].default_value = 0.08; L.new(a.outputs[0], bmx.inputs[1]); L.new(gl.outputs[0], bmx.inputs[2])
    L.new(bmx.outputs[0], out.inputs[0])
    return m

def screen_mat():
    """kiosk screen: the numpy layout as emission behind an anti-glare coated glass; a ripple leaves the orb each
    time a pulse leaves the terminal (3x per loop) and a thin gold ring breathes once per loop"""
    m, N, L, b = new_mat("kiosk_screen"); pr(m, "#020306", 0.12, 0, 0.6, 0.5)
    b.inputs["Coat Roughness"].default_value = 0.06
    gen = N.new("ShaderNodeTexCoord").outputs["Generated"]
    u, _, v = sep(N, L, gen)
    uv = N.new("ShaderNodeCombineXYZ"); L.new(u, uv.inputs[0]); L.new(v, uv.inputs[1])
    it = N.new("ShaderNodeTexImage"); it.image = bpy.data.images.load(SCREEN_PNG); it.interpolation = 'Linear'
    it.extension = 'EXTEND'; L.new(uv.outputs[0], it.inputs[0])
    ph = phase_node(N)
    dx = mth(N, L, 'SUBTRACT', u, 0.5); dy = mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', v, 0.60), SH_M / SW_M)
    r = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', dx, dx), mth(N, L, 'MULTIPLY', dy, dy)))
    f3 = mth(N, L, 'FRACT', mth(N, L, 'MULTIPLY', ph, 3.0))
    rr = mth(N, L, 'ADD', 0.17, mth(N, L, 'MULTIPLY', f3, 0.30))
    d = mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', r, rr), 0.010)
    ring = mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', d, d), -1.0))
    fade = mth(N, L, 'POWER', mth(N, L, 'SUBTRACT', 1.0, f3), 1.6)
    ring = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', ring, fade), 0.55)
    # gold ring (the one thing that matters), breathing gently once per loop
    dg = mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', r, 0.205), 0.008)
    gring = mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', dg, dg), -1.0))
    breathe = mth(N, L, 'ADD', 0.75, mth(N, L, 'MULTIPLY', mth(N, L, 'COSINE', mth(N, L, 'MULTIPLY', ph, 2 * math.pi)), 0.25))
    gring = mth(N, L, 'MULTIPLY', gring, breathe)
    col = N.new("ShaderNodeMix"); col.data_type = 'RGBA'; col.blend_type = 'ADD'; col.inputs[0].default_value = 1.0
    L.new(it.outputs["Color"], col.inputs[6])
    cr = N.new("ShaderNodeMix"); cr.data_type = 'RGBA'; cr.blend_type = 'MULTIPLY'; cr.inputs[0].default_value = 1.0
    cr.inputs[6].default_value = lin("#22d3ee"); L.new(ring, cr.inputs[7]); L.new(cr.outputs[2], col.inputs[7])
    cg = N.new("ShaderNodeMix"); cg.data_type = 'RGBA'; cg.blend_type = 'MULTIPLY'; cg.inputs[0].default_value = 1.0
    cg.inputs[6].default_value = [c * 2.4 for c in lin("#d9b13b")[:3]] + [1]; L.new(gring, cg.inputs[7])
    col2 = N.new("ShaderNodeMix"); col2.data_type = 'RGBA'; col2.blend_type = 'ADD'; col2.inputs[0].default_value = 1.0
    L.new(col.outputs[2], col2.inputs[6]); L.new(cg.outputs[2], col2.inputs[7])
    L.new(col2.outputs[2], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 3.2
    m.cycles.emission_sampling = 'NONE'
    return m

def channel_mat(length):
    """recessed floor channel lens (frosted acrylic): a faint azure base glow and three cyan pulses with soft
    comet tails, travelling from the terminal (gen.x = 0) to the back-office door (gen.x = 1) once per loop"""
    m, N, L, b = new_mat("channel_lens"); pr(m, "#8f9aa8", 0.35, 0, 0, 0.5)
    gen = N.new("ShaderNodeTexCoord").outputs["Generated"]
    gx, gy, _ = sep(N, L, gen)
    ph = phase_node(N)
    tot = None
    for k in range(3):
        p = mth(N, L, 'FRACT', mth(N, L, 'ADD', ph, k / 3.0))
        d = mth(N, L, 'SUBTRACT', p, gx)                          # >0 behind the head (towards the terminal)
        hd = mth(N, L, 'DIVIDE', d, 0.010)
        head = mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', hd, hd), -1.0))
        tail = mth(N, L, 'MULTIPLY', mth(N, L, 'EXPONENT', mth(N, L, 'DIVIDE', mth(N, L, 'MAXIMUM', d, 0.0), -0.045)),
                   mth(N, L, 'GREATER_THAN', d, 0.0))
        pk = mth(N, L, 'MAXIMUM', head, mth(N, L, 'MULTIPLY', tail, 0.45))
        fade = mth(N, L, 'MINIMUM', mth(N, L, 'MINIMUM', mth(N, L, 'DIVIDE', p, 0.06), mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', 1.0, p), 0.06)), 1.0)
        pk = mth(N, L, 'MULTIPLY', pk, fade)
        tot = pk if tot is None else mth(N, L, 'MAXIMUM', tot, pk)
    # across the lens: brighter centre line, soft edges
    ac = maprange(N, L, mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', gy, 0.5)), 0.15, 0.5, 1.0, 0.35)
    base = 0.025
    inten = mth(N, L, 'MULTIPLY', mth(N, L, 'ADD', base, mth(N, L, 'MULTIPLY', tot, 7.0)), ac)
    col = mixc(N, L, mth(N, L, 'MINIMUM', tot, 1.0), lin("#3b82f6"), lin("#22d3ee"))
    L.new(col, b.inputs["Emission Color"]); L.new(inten, b.inputs["Emission Strength"])
    m.cycles.emission_sampling = 'NONE'
    return m

def rack_led_mat():
    """front of the single rack: dark perforated server bezels (42U) with two status LEDs per unit that breathe at
    whole-number rates per loop (never flash), plus a soft swell each time a pulse arrives (3x per loop)"""
    m, N, L, b = new_mat("rack_front"); pr(m, "#16171a", 0.45, 0.6)
    gen = N.new("ShaderNodeTexCoord").outputs["Generated"]
    u, _, v = sep(N, L, gen)
    ph = phase_node(N)
    su = mth(N, L, 'MULTIPLY', u, 6.0); sv = mth(N, L, 'MULTIPLY', v, 42.0)
    cu = mth(N, L, 'FLOOR', su); cv = mth(N, L, 'FLOOR', sv)
    fu = mth(N, L, 'FRACT', su); fv = mth(N, L, 'FRACT', sv)
    cid = N.new("ShaderNodeCombineXYZ"); L.new(cu, cid.inputs[0]); L.new(cv, cid.inputs[1])
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '3D'; L.new(cid.outputs[0], wn.inputs["Vector"])
    rnd = wn.outputs["Value"]
    sepc = N.new("ShaderNodeSeparateColor"); L.new(wn.outputs["Color"], sepc.inputs[0])
    rnd2, rnd3 = sepc.outputs[0], sepc.outputs[1]
    du = mth(N, L, 'SUBTRACT', fu, 0.5); dv = mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', fv, 0.5), 0.33)
    dot = maprange(N, L, mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', du, du), mth(N, L, 'MULTIPLY', dv, dv))), 0.09, 0.05)
    on = mth(N, L, 'GREATER_THAN', rnd, 0.45)
    rate = mth(N, L, 'ADD', 1.0, mth(N, L, 'FLOOR', mth(N, L, 'MULTIPLY', rnd2, 4.0)))      # 1..4 breaths per loop
    br = mth(N, L, 'ADD', 0.45, mth(N, L, 'MULTIPLY', 0.55, mth(N, L, 'SINE', mth(N, L, 'MULTIPLY', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', ph, rate), rnd3), 2 * math.pi))))
    f3 = mth(N, L, 'FRACT', mth(N, L, 'MULTIPLY', ph, 3.0))
    swell = mth(N, L, 'MULTIPLY', mth(N, L, 'EXPONENT', mth(N, L, 'DIVIDE', f3, -0.06)), mth(N, L, 'MINIMUM', mth(N, L, 'DIVIDE', f3, 0.01), 1.0))
    inten = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', dot, on), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', br, 9.0), mth(N, L, 'MULTIPLY', swell, 7.0)))
    amber = mth(N, L, 'GREATER_THAN', rnd2, 0.93)
    col = mixc(N, L, mth(N, L, 'GREATER_THAN', rnd3, 0.5), lin("#22d3ee"), lin("#3b82f6"))
    col = mixc(N, L, amber, col, lin("#f59e0b"))
    L.new(col, b.inputs["Emission Color"]); L.new(inten, b.inputs["Emission Strength"])
    # perforation bump on the bezels
    vo = node(N, "ShaderNodeTexVoronoi", Scale=180.0); L.new(gen, vo.inputs["Vector"])
    bump(N, L, b, vo.outputs["Distance"], 0.4, 0.002)
    m.cycles.emission_sampling = 'NONE'
    return m

def city_mat():
    """night city beyond the windows (always far out of focus): indigo sky glow and scattered warm/cool windows"""
    m = bpy.data.materials.new("city")
    try: m.use_nodes = True
    except Exception: pass
    N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    out = N.new("ShaderNodeOutputMaterial"); em = N.new("ShaderNodeEmission")
    vec = obj_co(N); x, y, z = sep(N, L, vec)
    sky = mixc(N, L, maprange(N, L, z, -2.0, 30.0), lin("#2a2a6a"), lin("#0a0c22"))
    vo = node(N, "ShaderNodeTexVoronoi", Scale=0.9); L.new(vec, vo.inputs["Vector"])
    win = maprange(N, L, vo.outputs["Distance"], 0.12, 0.05)
    keep = mth(N, L, 'GREATER_THAN', vo.outputs["Color"], 0.55)
    low = maprange(N, L, z, 14.0, 4.0)
    lights = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', win, keep), low)
    lc = mixc(N, L, maprange(N, L, vo.outputs["Distance"], 0.0, 0.12), lin("#ffcf8a"), lin("#9cc2ff"))
    c = N.new("ShaderNodeMix"); c.data_type = 'RGBA'; c.blend_type = 'ADD'; c.inputs[0].default_value = 1.0
    L.new(sky, c.inputs[6])
    cm = N.new("ShaderNodeMix"); cm.data_type = 'RGBA'; cm.blend_type = 'MULTIPLY'; cm.inputs[0].default_value = 1.0
    L.new(lc, cm.inputs[6]); L.new(mth(N, L, 'MULTIPLY', lights, 2.5), cm.inputs[7]); L.new(cm.outputs[2], c.inputs[7])
    L.new(c.outputs[2], em.inputs[0]); em.inputs[1].default_value = 1.0
    L.new(em.outputs[0], out.inputs[0])
    m.cycles.emission_sampling = 'NONE'
    return m

M_MARBLE = marble_mat()
M_TRAV = stone_mat()
M_DARKSTONE = stone_mat("dark_granite", "#2a2826", (2.4, 1.2), 0.22)
M_COLSTONE = stone_mat("column_stone", "#d2c3a8", (0.5, 0.9), 0.5)
M_WALNUT = wood_mat("walnut", along='X')
M_WALNUT_Y = wood_mat("walnut_y", along='Y')
M_WALNUT_V = wood_mat("walnut_v", dark="#2f1d12", light="#55361f", rough=0.45, along='Z')
M_STEEL = brushed_steel()
M_STEEL_D = brushed_steel("steel_dark", "#5a5d62", 0.35)
M_BRONZE = simple("bronze", "#6a4a2c", 0.33, 1.0, noise_rough=0.08)
M_BLACK = simple("black_satin", "#0c0c0e", 0.42, 0.0, noise_rough=0.08)
M_GLASS_BLK = simple("black_glass", "#040405", 0.08, 0.0, 0.0, noise_rough=0.03, smudge=0.25)
M_PLASTER = plaster_mat()
M_LEATHER = leather_mat()
M_FABRIC = simple("belt_fabric", "#1b1c24", 0.9)
M_SOIL = simple("soil", "#2a2018", 0.95)
M_LEAF = simple("leaf", "#2e3b24", 0.5, noise_rough=0.1)
M_GLASS = clear_glass()
M_FROST = frosted_glass()
M_SCREEN = screen_mat()
CH_LEN = (CH_B - CH_A).length
M_CHANNEL = channel_mat(CH_LEN)
M_RACK = rack_led_mat()
M_CITY = city_mat()
M_DL_LENS = emissive("downlight_lens", (1.0, 0.80, 0.58, 1), 40.0)
M_DL_OFF = simple("downlight_off", "#2a2724", 0.3)
M_CARD_LED = emissive("card_led", "#22d3ee", 6.0)
M_OFFICE_LAMP = emissive("office_lamp", (1.0, 0.85, 0.66, 1), 8.0)
M_MON_OFF = simple("monitor_off", "#050506", 0.1, noise_rough=0.02, smudge=0.2)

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
    def quad(self, pts, mat):
        vs = [self.bm.verts.new(p) for p in pts]; f = self.bm.faces.new(vs); f.material_index = self.mi(mat)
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
plane_obj("floor", [(X0, Y0, 0), (X1, Y0, 0), (X1, Y1, 0), (X0, Y1, 0)], M_MARBLE)

# coffered ceiling: plaster soffit, deep beams on a 2.5 m grid, bronze shadow-gap at the beam soffits
BX = [-7.5 + 2.5 * i for i in range(7)]
BY = [Y0 + 1.0 + 2.5 * i for i in range(9)]
mb = MB()
mb.box((0, (Y0 + Y1) / 2, RZ + 0.05), (X1 - X0, Y1 - Y0, 0.1), M_PLASTER)
for bx in BX: mb.box((bx, (Y0 + Y1) / 2, RZ - 0.22), (0.34, Y1 - Y0, 0.44), M_PLASTER)
for by in BY: mb.box((0, by, RZ - 0.22), (X1 - X0, 0.34, 0.44), M_PLASTER)
mb.obj("ceiling", bevel=0.01)

# downlights: one can per coffer (most off for the night); the lit ones carry a spot lamp
mb = MB(); mb.cyl((0, 0, 0.02), 0.10, 0.04, M_BRONZE, 24); mb.cyl((0, 0, -0.003), 0.065, 0.01, M_DL_OFF, 24)
DL_OFF = proto(mb.obj("dl_off_proto", bevel=0.004))
mb = MB(); mb.cyl((0, 0, 0.02), 0.10, 0.04, M_BRONZE, 24); mb.cyl((0, 0, -0.003), 0.065, 0.01, M_DL_LENS, 24)
DL_ON = proto(mb.obj("dl_on_proto", bevel=0.004))
CX_ = [(BX[i] + BX[i + 1]) / 2 for i in range(len(BX) - 1)]
CY_ = [(BY[i] + BY[i + 1]) / 2 for i in range(len(BY) - 1)]
SPOTS = [(1.25, 2.25), (-6.25, 4.75), (-6.25, 9.75), (-3.75, 7.25), (3.75, 7.25), (-1.25, 14.75), (6.25, 12.25)]
k = 0
for cx in CX_:
    for cy in CY_:
        on = any(abs(cx - sx) < 0.1 and abs(cy - sy) < 0.1 for sx, sy in SPOTS)
        inst(DL_ON if on else DL_OFF, "dl_%d" % k, (cx, cy, RZ - 0.02)); k += 1

# back wall: travertine above a full-width bronze-framed glass partition into the back office
PART_X0, PART_X1, PART_Z = -3.6, 3.6, 3.1
mb = MB()
mb.box((0, Y1 + 0.15, (PART_Z + RZ + 0.5) / 2), (X1 - X0, 0.3, RZ + 0.5 - PART_Z), M_TRAV)
mb.box(((X0 + PART_X0) / 2, Y1 + 0.15, PART_Z / 2), (PART_X0 - X0, 0.3, PART_Z), M_TRAV)
mb.box(((X1 + PART_X1) / 2, Y1 + 0.15, PART_Z / 2), (X1 - PART_X1, 0.3, PART_Z), M_TRAV)
mb.box((0, Y1 + 0.005, PART_Z + 0.04), (PART_X1 - PART_X0 + 0.3, 0.04, 0.06), M_BRONZE)       # head reveal
mb.obj("back_wall", bevel=0.004)
# partition: mullions, door, glass, frosted privacy band
mb = MB()
mull = [PART_X0, -2.1, -0.95, 0.35, 1.5, 2.55, PART_X1]
for mx_ in mull: mb.box((mx_, Y1 + 0.02, PART_Z / 2), (0.06, 0.12, PART_Z), M_BRONZE)
mb.box((0, Y1 + 0.02, 0.03), (PART_X1 - PART_X0, 0.12, 0.06), M_BRONZE)
mb.box((0, Y1 + 0.02, PART_Z - 0.03), (PART_X1 - PART_X0, 0.12, 0.06), M_BRONZE)
mb.box((0.2, Y1 - 0.06, 1.15), (0.025, 0.03, 1.3), M_STEEL)                                     # door pull
for zz in (0.75, 1.55): mb.box((0.2, Y1 - 0.03, zz), (0.02, 0.04, 0.02), M_STEEL)
mb.obj("partition_frame", bevel=0.004)
plane_obj("partition_glass", [(PART_X0, Y1 + 0.02, 0.06), (PART_X1, Y1 + 0.02, 0.06), (PART_X1, Y1 + 0.02, PART_Z - 0.06), (PART_X0, Y1 + 0.02, PART_Z - 0.06)], M_GLASS)
plane_obj("frost_band", [(PART_X0, Y1 + 0.012, 1.05), (PART_X1, Y1 + 0.012, 1.05), (PART_X1, Y1 + 0.012, 1.42), (PART_X0, Y1 + 0.012, 1.42)], M_FROST)

# back office: walnut wall, low ceiling, a desk, and the single rack
mb = MB()
mb.box((0, OFF_Y1 + 0.1, 1.6), (9.0, 0.2, 3.4), M_WALNUT_V)
mb.box((-4.4, (Y1 + OFF_Y1) / 2, 1.6), (0.2, OFF_Y1 - Y1, 3.4), M_PLASTER)
mb.box((4.4, (Y1 + OFF_Y1) / 2, 1.6), (0.2, OFF_Y1 - Y1, 3.4), M_PLASTER)
mb.box((0, (Y1 + OFF_Y1) / 2, PART_Z + 0.08), (9.0, OFF_Y1 - Y1, 0.1), M_PLASTER)
mb.box((0, (Y1 + OFF_Y1) / 2, -0.01), (9.0, OFF_Y1 - Y1 + 0.4, 0.02), M_DARKSTONE)
# desk + monitor (off) + task lamp
mb.box((-1.7, 18.6, 0.74), (1.8, 0.8, 0.04), M_WALNUT); mb.box((-2.5, 18.6, 0.37), (0.05, 0.7, 0.72), M_BLACK)
mb.box((-0.9, 18.6, 0.37), (0.05, 0.7, 0.72), M_BLACK)
mb.box((-1.7, 18.85, 1.05), (0.62, 0.03, 0.38), M_MON_OFF); mb.box((-1.7, 18.9, 0.82), (0.05, 0.05, 0.12), M_STEEL_D)
mb.cyl((-2.35, 18.75, 0.77), 0.06, 0.02, M_BLACK, 16); mb.cyl((-2.35, 18.75, 1.0), 0.008, 0.45, M_STEEL_D, 8)
mb.cyl((-2.30, 18.70, 1.22), 0.06, 0.09, M_BLACK, 16, r2=0.03, rot=(0.5, 0, 0))
mb.obj("office", bevel=0.004)
# the rack: 600 x 1000 x 2000 mm, black steel with the LED front
RACK = Vector((1.35, 19.2, 0.0))
mb = MB()
mb.box((RACK.x, RACK.y, 1.0), (0.6, 1.0, 2.0), M_BLACK)
mb.box((RACK.x, RACK.y - 0.505, 1.0), (0.6, 0.02, 2.0), M_STEEL_D)
mb.obj("rack_body", bevel=0.008)
plane_obj("rack_leds", [(RACK.x - 0.25, RACK.y - 0.518, 0.1), (RACK.x + 0.25, RACK.y - 0.518, 0.1), (RACK.x + 0.25, RACK.y - 0.518, 1.92), (RACK.x - 0.25, RACK.y - 0.518, 1.92)], M_RACK)
# small warm ceiling panel in the office (practical)
plane_obj("office_panel", [(-2.4, 17.6, PART_Z + 0.02), (-0.6, 17.6, PART_Z + 0.02), (-0.6, 19.2, PART_Z + 0.02), (-2.4, 19.2, PART_Z + 0.02)][::-1], M_OFFICE_LAMP)

# left: staff wall, fluted walnut with bronze base, and the teller counter
mb = MB()
mb.box((X0 - 0.1, (Y0 + Y1) / 2, RZ / 2), (0.2, Y1 - Y0, RZ + 0.5), M_BLACK)
y = Y0 + 0.04
while y < Y1:
    mb.box((X0 + 0.04, y, 0.15 + (RZ - 0.6) / 2), (0.08, 0.05, RZ - 0.6), M_WALNUT_V); y += 0.085
mb.box((X0 + 0.09, (Y0 + Y1) / 2, 0.08), (0.18, Y1 - Y0, 0.16), M_BRONZE)
mb.obj("staff_wall", bevel=0.006)

CT_X = -5.0; CT_Y0, CT_Y1 = 0.6, 12.6
mb = MB()
mb.box((CT_X - 0.42, (CT_Y0 + CT_Y1) / 2, 0.52), (0.8, CT_Y1 - CT_Y0, 1.0), M_DARKSTONE)             # body
mb.box((CT_X - 0.40, (CT_Y0 + CT_Y1) / 2, 1.045), (0.96, CT_Y1 - CT_Y0 + 0.1, 0.05), M_WALNUT_Y)     # top
mb.box((CT_X + 0.0, (CT_Y0 + CT_Y1) / 2, 0.04), (0.06, CT_Y1 - CT_Y0, 0.08), M_BRONZE)              # kick
y = CT_Y0 + 0.06
while y < CT_Y1 - 0.03:                                                                             # fluted front
    mb.box((CT_X + 0.0, y, 0.55), (0.05, 0.05, 0.86), M_TRAV); y += 0.075
for i in range(7):                                                                                  # station posts
    yy = CT_Y0 + i * (CT_Y1 - CT_Y0) / 6
    mb.box((CT_X - 0.45, yy, 1.4), (0.05, 0.05, 0.7), M_BRONZE)
mb.box((CT_X - 0.45, (CT_Y0 + CT_Y1) / 2, 1.76), (0.06, CT_Y1 - CT_Y0, 0.04), M_BRONZE)
for i in range(6):                                                                                  # staff monitors (off), seen from the back
    yy = CT_Y0 + (i + 0.5) * (CT_Y1 - CT_Y0) / 6
    mb.box((CT_X - 0.62, yy, 1.32), (0.04, 0.55, 0.34), M_BLACK, rot=(0, 0, 0.12 * (hash01(i) - 0.5)))
    mb.box((CT_X - 0.66, yy, 1.12), (0.06, 0.06, 0.12), M_STEEL_D)
    mb.box((CT_X - 0.20, yy + 0.18, 1.075), (0.22, 0.30, 0.012), M_BLACK)                            # signature pad (off)
mb.obj("counter", bevel=0.006)
plane_obj("counter_glass", [(CT_X - 0.45, CT_Y0, 1.08), (CT_X - 0.45, CT_Y1, 1.08), (CT_X - 0.45, CT_Y1, 1.74), (CT_X - 0.45, CT_Y0, 1.74)], M_GLASS)

# right: tall glazing with vertical bronze fins, night city beyond
WIN_Z0, WIN_Z1 = 0.35, 5.5
mb = MB()
mb.box((X1 + 0.2, (Y0 + Y1) / 2, WIN_Z0 / 2), (0.4, Y1 - Y0, WIN_Z0), M_TRAV)
mb.box((X1 + 0.2, (Y0 + Y1) / 2, (WIN_Z1 + RZ + 0.5) / 2), (0.4, Y1 - Y0, RZ + 0.5 - WIN_Z1), M_TRAV)
y = Y0 + 0.5
while y < Y1:
    mb.box((X1 - 0.05, y, (WIN_Z0 + WIN_Z1) / 2), (0.36, 0.07, WIN_Z1 - WIN_Z0), M_BRONZE); y += 1.0
mb.box((X1 + 0.05, (Y0 + Y1) / 2, 2.9), (0.1, Y1 - Y0, 0.07), M_BRONZE)
mb.obj("window_wall", bevel=0.006)
plane_obj("window_glass", [(X1 + 0.12, Y0, WIN_Z0), (X1 + 0.12, Y0, WIN_Z1), (X1 + 0.12, Y1, WIN_Z1), (X1 + 0.12, Y1, WIN_Z0)], M_GLASS)
plane_obj("city", [(40, -60, -6), (40, -60, 40), (40, 80, 40), (40, 80, -6)], M_CITY)
# front wall (behind camera)
mb = MB(); mb.box((0, Y0 - 0.15, RZ / 2), (X1 - X0, 0.3, RZ + 0.5), M_PLASTER); mb.obj("front_wall")

# columns: stone-clad drums with bronze base and capital rings
mb = MB()
mb.cyl((0, 0, RZ / 2), 0.38, RZ, M_COLSTONE, 48)
mb.cyl((0, 0, 0.06), 0.405, 0.12, M_BRONZE, 48)
mb.cyl((0, 0, RZ - 0.6), 0.40, 0.05, M_BRONZE, 48)
COL = proto(mb.obj("column_proto", bevel=0.004))
for i, (cx, cy) in enumerate(((-3.1, 6.0), (3.1, 6.0), (-3.1, 11.0), (3.1, 11.0))):
    inst(COL, "column_%d" % i, (cx, cy, 0))

# ================================================================== furniture
def stanchion_proto():
    mb = MB()
    mb.cyl((0, 0, 0.012), 0.16, 0.024, M_STEEL_D, 32, r2=0.15)
    mb.cyl((0, 0, 0.48), 0.03, 0.92, M_STEEL, 24)
    mb.cyl((0, 0, 0.95), 0.036, 0.06, M_STEEL, 24)
    return proto(mb.obj("stanchion_proto", bevel=0.003))
ST = stanchion_proto()
ST_X = -3.7; st_ys = [1.6 + 1.7 * i for i in range(6)]
mb = MB()
for i, sy in enumerate(st_ys):
    inst(ST, "stanchion_%d" % i, (ST_X, sy, 0))
    if i:   # retractable belt between posts with a very slight sag
        y0_, y1_ = st_ys[i - 1] + 0.036, sy - 0.036
        n = 8
        for j in range(n):
            ya = y0_ + (y1_ - y0_) * j / n; yb = y0_ + (y1_ - y0_) * (j + 1) / n
            za = 0.93 - 0.02 * math.sin(math.pi * j / n); zb = 0.93 - 0.02 * math.sin(math.pi * (j + 1) / n)
            mb.quad([(ST_X, ya, za - 0.025), (ST_X, yb, zb - 0.025), (ST_X, yb, zb + 0.025), (ST_X, ya, za + 0.025)], M_FABRIC)
mb.obj("belts")

def lounge_proto():
    """3-seat lounge bench: steel sled frame, tan leather seat and back cushions"""
    mb = MB(); w = 0.66
    for sx in (-1.5 * w, 1.5 * w):
        mb.box((sx, 0, 0.2), (0.03, 0.62, 0.03), M_STEEL); mb.box((sx, 0.29, 0.1), (0.03, 0.03, 0.2), M_STEEL)
        mb.box((sx, -0.29, 0.1), (0.03, 0.03, 0.2), M_STEEL); mb.box((sx, 0, 0.015), (0.03, 0.66, 0.03), M_STEEL)
    mb.box((0, 0, 0.23), (3 * w + 0.06, 0.6, 0.04), M_BLACK)
    for i in range(3):
        cx = (i - 1) * w
        mb.box((cx, -0.02, 0.32), (w - 0.02, 0.58, 0.14), M_LEATHER)
        mb.box((cx, 0.27, 0.62), (w - 0.02, 0.12, 0.46), M_LEATHER, rot=(math.radians(-8), 0, 0))
    return proto(mb.obj("lounge_proto", bevel=0.03, segs=3))
LG = lounge_proto()
for i, (lx, ly, rz) in enumerate(((5.0, 4.6, math.pi / 2), (5.0, 8.4, math.pi / 2), (6.6, 6.5, math.pi / 2 + 0.03))):
    inst(LG, "lounge_%d" % i, (lx, ly, 0), rz)

def side_table_proto():
    mb = MB(); mb.cyl((0, 0, 0.5), 0.26, 0.03, M_DARKSTONE, 40); mb.cyl((0, 0, 0.25), 0.03, 0.5, M_BRONZE, 16)
    mb.cyl((0, 0, 0.01), 0.18, 0.02, M_BRONZE, 32)
    return proto(mb.obj("side_table_proto", bevel=0.004))
inst(side_table_proto(), "side_table", (5.0, 6.5, 0))

def planter(name, loc, seed):
    mb = MB(); mb.cyl((0, 0, 0.3), 0.26, 0.6, M_DARKSTONE, 40, r2=0.22); mb.cyl((0, 0, 0.585), 0.235, 0.02, M_SOIL, 32)
    for j in range(26):     # tall sword leaves, each a slightly bent, tapered blade
        a = 2 * math.pi * hash01(j, seed); h = 0.6 + 0.6 * hash01(j + 50, seed); lean = 0.08 + 0.18 * hash01(j + 9, seed)
        r0 = 0.12 * hash01(j + 3, seed); bx, by = r0 * math.cos(a), r0 * math.sin(a)
        wv = 0.035 + 0.02 * hash01(j + 7, seed); dx, dy = math.cos(a), math.sin(a); px, py = -dy, dx
        pts = []
        for s in range(5):
            t = s / 4; z = 0.6 + h * t; off = lean * t * t
            ww = wv * (1 - t) ** 0.7 + 0.002
            pts.append(((bx + dx * off - px * ww, by + dy * off - py * ww, z), (bx + dx * off + px * ww, by + dy * off + py * ww, z)))
        for s in range(4):
            mb.quad([pts[s][0], pts[s][1], pts[s + 1][1], pts[s + 1][0]], M_LEAF)
    return mb.obj(name, loc)
planter("planter_a", (6.9, 3.2, 0), 1.0)
planter("planter_b", (-3.3, 13.8, 0), 2.0)

# ================================================================== the self-service terminal
TILT = math.radians(-11.0)
HEAD_C = Vector((0, 0.03, 1.43))
def head_pt(local):     # a point given relative to the head centre in the head's tilted frame
    return HEAD_C + Euler((TILT, 0, 0)).to_matrix() @ Vector(local)
mb = MB()
mb.box((0, 0.02, 0.03), (0.54, 0.42, 0.06), M_STEEL_D)                                   # plinth
mb.box((0, 0.03, 0.56), (0.46, 0.34, 1.0), M_STEEL)                                    # body
mb.box((0, -0.141, 0.62), (0.36, 0.02, 0.40), M_STEEL_D)                              # recessed lower door
mb.box((0, -0.143, 0.415), (0.37, 0.022, 0.006), M_BLACK)                                # door seam
for j in range(9):                                                                     # vent slots
    mb.box((0, -0.1435, 0.16 + j * 0.022), (0.30, 0.02, 0.008), M_BLACK)
mb.box((0, -0.143, 0.83), (0.30, 0.022, 0.09), M_GLASS_BLK)                             # receipt window
for sx in (-1, 1): mb.box((sx * 0.231, 0.03, 0.56), (0.004, 0.30, 0.98), M_BLACK)       # side panel seams
mb.box((0, -0.10, 1.045), (0.60, 0.40, 0.035), M_DARKSTONE)                            # granite ledge
for i in range(4):                                                                     # keypad 3x4 (steel keys)
    for j in range(3):
        mb.box((0.13 + (j - 1) * 0.026, -0.235 + i * 0.024, 1.068), (0.021, 0.019, 0.008), M_STEEL)
mb.box((0.13, -0.199, 1.064), (0.095, 0.115, 0.004), M_BLACK)
mb.box((-0.14, -0.22, 1.08), (0.10, 0.06, 0.035), M_BLACK)                              # card reader
mb.box((-0.14, -0.2515, 1.085), (0.07, 0.003, 0.004), M_CARD_LED)
mb.box((0, -0.150, 0.93), (0.14, 0.01, 0.012), M_BLACK)                                # receipt slot
mb.box(tuple(HEAD_C), (0.54, 0.16, 0.76), M_STEEL, rot=(TILT, 0, 0))                   # head
mb.box(tuple(head_pt((0, -0.082, 0))), (0.50, 0.006, 0.72), M_GLASS_BLK, rot=(TILT, 0, 0))   # bezel glass
for sx in (-1, 1):                                                                     # privacy hood fins
    mb.box(tuple(head_pt((sx * 0.262, -0.12, 0.0))), (0.018, 0.09, 0.74), M_STEEL, rot=(TILT, 0, 0))
mb.box(tuple(head_pt((0, -0.12, 0.372))), (0.54, 0.09, 0.018), M_STEEL, rot=(TILT, 0, 0))
KIOSK = mb.obj("kiosk", loc=tuple(K), rot=(0, 0, K_ROT), bevel=0.012, segs=3)
sw, shh = SW_M / 2, SH_M / 2
me = bpy.data.meshes.new("kiosk_screen")
me.from_pydata([(-sw, 0, -shh), (sw, 0, -shh), (sw, 0, shh), (-sw, 0, shh)], [], [[0, 1, 2, 3]]); me.materials.append(M_SCREEN)
SCREEN = bpy.data.objects.new("kiosk_screen", me); sc.collection.objects.link(SCREEN)
SCREEN.parent = KIOSK; SCREEN.location = head_pt((0, -0.0862, 0.02)); SCREEN.rotation_euler = (TILT, 0, 0)

# floor channel: brushed-steel trims either side of a frosted lens, flush with the marble
d = CH_B - CH_A; ang = math.atan2(d.y, d.x); mid = (CH_A + CH_B) / 2
mb = MB()
for s in (-1, 1): mb.box((0, s * 0.033, -0.004), (CH_LEN + 0.02, 0.012, 0.012), M_STEEL_D)
mb.box((-CH_LEN / 2 - 0.006, 0, -0.004), (0.012, 0.078, 0.012), M_STEEL)
mb.box((CH_LEN / 2 + 0.006, 0, -0.004), (0.012, 0.078, 0.012), M_STEEL)
mb.obj("channel_trim", loc=(mid.x, mid.y, 0.0), rot=(0, 0, ang), bevel=0.002)
me = bpy.data.meshes.new("channel_lens")
me.from_pydata([(-CH_LEN / 2, -0.027, 0.0005), (CH_LEN / 2, -0.027, 0.0005), (CH_LEN / 2, 0.027, 0.0005), (-CH_LEN / 2, 0.027, 0.0005)], [], [[0, 1, 2, 3]])
me.materials.append(M_CHANNEL); ch = bpy.data.objects.new("channel_lens", me); sc.collection.objects.link(ch)
ch.location = (mid.x, mid.y, 0.0); ch.rotation_euler = (0, 0, ang)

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
    o, ld = light("spot_%d" % i, 'SPOT', (sx, sy, RZ - 0.06), 2600.0 if i else 2000.0, WARM)
    ld.spot_size = math.radians(46); ld.spot_blend = 0.5; ld.shadow_soft_size = 0.05
# wall-washers: scalloped warm pools on the travertine above the back office and on the fluted staff wall
for i, (wx, pw) in enumerate(((-6.0, 640.0), (-3.5, 760.0), (-1.0, 560.0), (1.5, 720.0), (4.0, 820.0), (6.5, 600.0))):
    o, ld = light("wash_back_%d" % i, 'SPOT', (wx, Y1 - 0.55, RZ - 0.1), pw, WARM,
                  rot=(math.radians(24 + 3 * (hash01(i, 3) - 0.5)), math.radians(4 * (hash01(i, 5) - 0.5)), 0))
    ld.spot_size = math.radians(70); ld.spot_blend = 0.45; ld.shadow_soft_size = 0.04
for i, wy in enumerate((1.5, 5.0, 8.5, 12.0)):
    o, ld = light("wash_staff_%d" % i, 'SPOT', (X0 + 0.55, wy, RZ - 0.1), 450.0, WARM, rot=(0, math.radians(22), 0))
    ld.spot_size = math.radians(70); ld.spot_blend = 0.45; ld.shadow_soft_size = 0.04
# terminal screen spill (the screen itself is not light-sampled)
scr_w = SCREEN.matrix_world if False else None
kM = Matrix.Translation(K) @ Euler((0, 0, K_ROT)).to_matrix().to_4x4()
sp_loc = kM @ head_pt((0, -0.10, 0.02))
o, ld = light("screen_spill", 'AREA', tuple(sp_loc), 32.0, lin("#3d8bf0"), SW_M, SH_M, rot=(math.pi / 2 + TILT, 0, K_ROT), glossy=False)
# back office: warm ceiling panel + the rack's own cool glow
light("office_fill", 'AREA', (-1.5, 18.4, PART_Z - 0.03), 160.0, (1.0, 0.82, 0.62), 1.8, 1.6)
light("rack_glow", 'AREA', (RACK.x, RACK.y - 0.75, 1.0), 10.0, lin("#2fb6e0"), 0.5, 1.8, rot=(math.pi / 2, 0, 0), glossy=False)
# cool city glow through the windows and an indigo ambient fill (keeps the shadows in the brand)
light("window_glow", 'AREA', (X1 + 0.6, 5.5, 2.9), 900.0, lin("#4a5fd8"), 20.0, 5.0, rot=(0, math.radians(-90), 0), glossy=False)
light("indigo_fill", 'AREA', (0.0, 6.0, RZ - 0.5), 120.0, lin("#4c46c8"), 12.0, 16.0)
# pulse lights: a small cyan point light rides with each pulse to throw a faint pool on the marble
PULSE_L = []
for k in range(3):
    o, ld = light("pulse_%d" % k, 'POINT', (0, 0, 0.06), 0.0, lin("#22d3ee"), glossy=False)
    ld.shadow_soft_size = 0.04; PULSE_L.append((o, ld, k))

# world: near-black indigo (the interior carries the light)
w = bpy.data.worlds.new("night"); sc.world = w
try: w.use_nodes = True
except Exception: pass
WN, WL = w.node_tree.nodes, w.node_tree.links; WN.clear()
bg = WN.new("ShaderNodeBackground"); bg.inputs[0].default_value = lin("#0b0b1c"); bg.inputs[1].default_value = 1.0
out = WN.new("ShaderNodeOutputWorld"); WL.new(bg.outputs[0], out.inputs[0])
w.mist_settings.start = 2.0; w.mist_settings.depth = 24.0; w.mist_settings.falloff = 'QUADRATIC'

# ================================================================== camera: slow breathing push-in
cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.lens = 32.0; cam_d.sensor_width = 36.0; cam_d.clip_start = 0.05; cam_d.clip_end = 200
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 2.4; cam_d.dof.aperture_blades = 7; cam_d.dof.aperture_rotation = 0.25
C_MID = Vector((-0.55, -1.75, 1.34))
LOOK = Vector((0.75, 15.5, 0.85))
FWD = (LOOK - C_MID); FWD.z = 0; FWD.normalize(); SIDE = Vector((FWD.y, -FWD.x, 0))
PUSH, DRIFT = 0.65, 0.20
SCREEN_C = kM @ head_pt((0, -0.0862, 0.02))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF
    p = C_MID + FWD * (-PUSH * math.cos(ph)) + SIDE * (DRIFT * math.sin(ph)); p.z = C_MID.z + 0.035 * math.sin(ph)
    t = LOOK + SIDE * (0.5 * math.sin(ph))
    return p, t, ph
for f in range(-2, NF + 4):
    p, t, ph = cam_at(f)
    cam.location = p; cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
    cam_d.dof.focus_distance = (SCREEN_C - p).length; cam_d.dof.keyframe_insert("focus_distance", frame=f)
    phase = (f - 1) / NF                        # unwrapped: shaders take fract() of whole-number multiples
    for n in PHASE_NODES:
        n.outputs[0].default_value = phase; n.outputs[0].keyframe_insert("default_value", frame=f)
    for (o, ld, k) in PULSE_L:
        pk = (phase + k / 3.0) % 1.0
        fade = min(pk / 0.06, (1 - pk) / 0.06, 1.0)
        pos = CH_A + (CH_B - CH_A) * pk
        o.location = (pos.x, pos.y, 0.07); o.keyframe_insert("location", frame=f)
        ld.energy = 2.2 * max(fade, 0.0); ld.keyframe_insert("energy", frame=f)

# ================================================================== render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05; cy.adaptive_min_samples = 8
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try: cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
except Exception: pass
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 0; cy.volume_bounces = 0
cy.transparent_max_bounces = 6; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_direct = 0.0; cy.sample_clamp_indirect = 4.0; cy.blur_glossy = 1.0
try:
    cy.use_fast_gi = True; cy.fast_gi_method = 'REPLACE'; cy.ao_bounces_render = 1; w.light_settings.distance = 4.0
except Exception: pass
cy.use_auto_tile = False; cy.seed = 7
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

# cheap haze: mist pass in the compositor, an indigo veil that thickens with distance (no volumes)
HAZE = (0.018, 0.017, 0.046)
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
    out *= vig[..., None]
    lum = out.mean(-1, keepdims=True)
    out += np.clip(1.0 - lum * 3.0, 0, 1) * np.array([0.008, 0.005, 0.020], np.float32)
    rng = np.random.default_rng(1000 + frame)
    g = rng.normal(0.0, 1.0, (Hh, Ww)).astype(np.float32)
    out += g[..., None] * 0.011 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=6)

if A.check:
    from bpy_extras.object_utils import world_to_camera_view
    for f in (1, 76, 151, 226, 300):
        sc.frame_set(f)
        print("frame", f, "cam", tuple(round(v, 2) for v in cam.location), "focus", round(cam_d.dof.focus_distance, 2))
        pts = [("screen", SCREEN_C), ("kiosk_base", K), ("door", Vector((0.2, Y1, 1.2))), ("rack", Vector((RACK.x, RACK.y - 0.5, 1.0))),
               ("ch_A", CH_A), ("ch_mid", (CH_A + CH_B) / 2), ("col_L6", Vector((-3.1, 6, 1.5))), ("col_R6", Vector((3.1, 6, 1.5))),
               ("counter_near", Vector((CT_X, 2.0, 1.0))), ("lounge0", Vector((5.0, 4.6, 0.5))), ("ceiling_far", Vector((0, 15, RZ)))]
        for nm, pt in pts:
            v = world_to_camera_view(sc, cam, Vector(pt)); print("   %-12s x=%.2f y=%.2f z=%.1f" % (nm, v.x, v.y, v.z))
    print("objects", len(sc.objects)); sys.exit(0)

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True); dt = time.time() - t0
    if not A.no_post: post(sc.render.filepath, f)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, dt, W, H, A.samples), flush=True)
