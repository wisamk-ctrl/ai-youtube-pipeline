"""regulation-chamber: an empty modern Gulf council chamber at late afternoon, path-traced in Blender Cycles.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s) and loops seamlessly: the camera travels a closed
ellipse around the horseshoe (azimuth ~ sin, distance ~ cos of 2*pi*(f-1)/300), so frame 301 == frame 1 and the
camera never stops or reverses abruptly. The display wall's slow glow drift uses the same phase.
--preview : 640x360, 12 samples (look-dev). Every render goes through the shared lock:
  flock /home/user/broll3d/cycles.lock python3 scene.py ...

Built from nothing each run. Only procedural materials plus one numpy-generated mashrabiya mask (tex/).
Light is the palette: low warm-amber sun through bronze mashrabiya screens, a soft azure/indigo display wall,
warm-white cove light, an indigo ambient fill, azure standby LEDs on a few microphones, and a single gold LED on
the presiding microphone (the one thing that matters). No people, text, flags or emblems.
"""
import argparse, math, os, sys, time
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
if '--' in argv: argv = argv[argv.index('--') + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=1); ap.add_argument("--res", default="1920x1080")
ap.add_argument("--samples", type=int, default=128); ap.add_argument("--preview", action="store_true")
ap.add_argument("--threads", type=int, default=0); ap.add_argument("--no-post", action="store_true")
ap.add_argument("--check", action="store_true", help="build only, print framing checks, no render")
A = ap.parse_args(argv)
if A.preview: A.res, A.samples = "640x360", 12
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300

# ------------------------------------------------------------------ layout (metres; +y = north, display wall)
CX, CY = 0.0, 1.0            # horseshoe centre
R1, R2 = 4.6, 6.6            # desk radii, tier 1 (floor) and tier 2 (platform)
TIER2_Z = 0.32
ROOM_X0, ROOM_X1, ROOM_Y0, ROOM_Y1, ROOM_Z = -11.0, 11.0, -10.5, 9.6, 6.6
SCREEN_X = -10.8             # mashrabiya plane (west wall)
SUN_EL = math.radians(17.0)
SUN_H = (-math.cos(math.radians(22)), -math.sin(math.radians(22)))   # horizontal direction TO the sun (WSW)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ================================================================== textures generated in code
def make_mashrabiya_png(path, n=1024):
    """one repeat of an 8-fold star-and-octagon lattice (white = solid strapwork); anti-aliased"""
    u = (np.arange(n) + 0.5) / n - 0.5
    x, y = np.meshgrid(u, u); ax, ay = np.abs(x), np.abs(y)
    s = 0.5 / math.sqrt(2)
    per = lambda v: np.abs((v + 0.5) % 1.0 - 0.5)
    dv = np.minimum(np.abs(ax - s), np.abs(ay - s))
    dd = np.minimum(per((x + y) - 0.5), per((x - y) - 0.5)) / math.sqrt(2)
    st = np.minimum(np.abs(np.maximum(ax, ay) - 0.19), np.abs(ax + ay - 0.19 * math.sqrt(2)) / math.sqrt(2))
    d = np.minimum(np.minimum(dv, dd), st)
    solid = np.clip((0.034 - d) / (1.5 / n) + 0.5, 0, 1)
    from PIL import Image
    Image.fromarray((solid * 255 + 0.5).astype(np.uint8)).save(path)

TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)
MASH_PNG = os.path.join(TEX, "mashrabiya_v2.png")
if not os.path.exists(MASH_PNG): make_mashrabiya_png(MASH_PNG)

# ================================================================== material helpers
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

def math_n(N, L, op, a, b=None, v1=None):
    n = N.new("ShaderNodeMath"); n.operation = op
    if isinstance(a, (int, float)): n.inputs[0].default_value = a
    else: L.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)): n.inputs[1].default_value = b
        else: L.new(b, n.inputs[1])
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

def arc_coords(N, L, radius):
    """object-space (arc length, radius, z) so wood grain follows the curved desks (objects sit at horseshoe centre)"""
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sp.inputs[0])
    ang = math_n(N, L, 'ARCTAN2', sp.outputs[1], sp.outputs[0])
    s = math_n(N, L, 'MULTIPLY', ang, radius)
    r = N.new("ShaderNodeVectorMath"); r.operation = 'LENGTH'
    cxy = N.new("ShaderNodeCombineXYZ"); L.new(sp.outputs[0], cxy.inputs[0]); L.new(sp.outputs[1], cxy.inputs[1])
    L.new(cxy.outputs[0], r.inputs[0])
    out = N.new("ShaderNodeCombineXYZ"); L.new(s, out.inputs[0]); L.new(r.outputs["Value"], out.inputs[1])
    L.new(sp.outputs[2], out.inputs[2])
    return out.outputs[0]

def wood_mat(name, dark="#3a2417", light="#6b4529", rough=0.30, coat=0.0, curved_r=None):
    """oiled walnut: long stretched grain with figure, fine pores, wipe-mark roughness variation"""
    m, N, L, b = new_mat(name); pr(m, dark, rough, 0, coat)
    b.inputs["Coat Roughness"].default_value = 0.08
    if curved_r: vec = arc_coords(N, L, curved_r)
    else: vec = N.new("ShaderNodeTexCoord").outputs["Object"]
    mp = node(N, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.2, 26.0, 26.0); L.new(vec, mp.inputs[0])
    n1 = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=3.0, Roughness=0.55, Distortion=0.6); L.new(mp.outputs[0], n1.inputs[0])
    wv = node(N, "ShaderNodeTexWave", Scale=0.9, Distortion=7.0, Detail=2.0); wv.wave_type = 'BANDS'; wv.bands_direction = 'Y'
    L.new(mp.outputs[0], wv.inputs[0])
    g = math_n(N, L, 'MULTIPLY', n1.outputs[0], wv.outputs[1])
    g = maprange(N, L, g, 0.05, 0.55)
    col = mixc(N, L, g, lin(dark), lin(light))
    L.new(col, b.inputs["Base Color"])
    mp2 = node(N, "ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (8.0, 600.0, 600.0); L.new(vec, mp2.inputs[0])
    pores = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=0.0); L.new(mp2.outputs[0], pores.inputs[0])
    bump(N, L, b, math_n(N, L, 'ADD', pores.outputs[0], g), 0.12, 0.0015)
    sm = node(N, "ShaderNodeTexNoise", Scale=2.5, Detail=1.0); L.new(vec, sm.inputs[0])
    L.new(maprange(N, L, sm.outputs[0], 0.35, 0.7, rough - 0.08, rough + 0.12), b.inputs["Roughness"])
    return m

def marble_mat():
    """honed cream marble in 1.2 m tiles: veins, per-tile variation, hairline joints, slight gloss variation"""
    m, N, L, b = new_mat("marble"); pr(m, "#e6dccb", 0.16, 0, 0, 0.5)
    tc = N.new("ShaderNodeTexCoord"); vec = tc.outputs["Object"]
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(vec, sp.inputs[0])
    tile = 1.2
    fx = math_n(N, L, 'FLOOR', math_n(N, L, 'DIVIDE', sp.outputs[0], tile))
    fy = math_n(N, L, 'FLOOR', math_n(N, L, 'DIVIDE', sp.outputs[1], tile))
    cid = N.new("ShaderNodeCombineXYZ"); L.new(fx, cid.inputs[0]); L.new(fy, cid.inputs[1])
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '3D'; L.new(cid.outputs[0], wn.inputs["Vector"])
    # veins: distorted noise, offset per tile so tiles don't continue each other
    off = N.new("ShaderNodeVectorMath"); off.operation = 'MULTIPLY_ADD'
    L.new(wn.outputs["Color"], off.inputs[0]); off.inputs[1].default_value = (37.0, 53.0, 11.0); L.new(vec, off.inputs[2])
    vn = node(N, "ShaderNodeTexNoise", Scale=0.7, Detail=4.0, Roughness=0.62, Distortion=1.4); L.new(off.outputs[0], vn.inputs[0])
    vein = maprange(N, L, math_n(N, L, 'ABSOLUTE', math_n(N, L, 'SUBTRACT', vn.outputs[0], 0.5)), 0.0, 0.018, 1.0, 0.0)
    vein2 = maprange(N, L, math_n(N, L, 'ABSOLUTE', math_n(N, L, 'SUBTRACT', vn.outputs[0], 0.5)), 0.0, 0.07, 0.35, 0.0)
    v = math_n(N, L, 'MAXIMUM', vein, vein2)
    cloud = node(N, "ShaderNodeTexNoise", Scale=1.6, Detail=2.0); L.new(off.outputs[0], cloud.inputs[0])
    base = mixc(N, L, maprange(N, L, cloud.outputs[0], 0.3, 0.7), lin("#ece3d3"), lin("#d9cbb4"))
    tint = mixc(N, L, math_n(N, L, 'MULTIPLY', wn.outputs["Value"], 0.5), base, lin("#cdbfa8"))
    col = mixc(N, L, v, tint, lin("#9d917f"))
    # joints
    jx = math_n(N, L, 'PINGPONG', sp.outputs[0], tile / 2); jy = math_n(N, L, 'PINGPONG', sp.outputs[1], tile / 2)
    j = math_n(N, L, 'MINIMUM', jx, jy)
    joint = maprange(N, L, j, 0.0015, 0.003, 1.0, 0.0)
    col = mixc(N, L, joint, col, lin("#8a8072"))
    L.new(col, b.inputs["Base Color"])
    sm = node(N, "ShaderNodeTexNoise", Scale=0.9, Detail=2.0, Roughness=0.7); L.new(vec, sm.inputs[0])
    r = maprange(N, L, sm.outputs[0], 0.3, 0.75, 0.09, 0.26)
    L.new(math_n(N, L, 'MAXIMUM', r, math_n(N, L, 'MULTIPLY', joint, 0.6)), b.inputs["Roughness"])
    bump(N, L, b, math_n(N, L, 'SUBTRACT', 1.0, joint), 0.25, 0.0015)
    return m

def stone_mat(name="travertine", col="#cdbca0", tile=(1.6, 0.8), rough=0.6):
    """honed travertine panels with open pores and recessed joints (walls)"""
    m, N, L, b = new_mat(name); pr(m, col, rough)
    tc = N.new("ShaderNodeTexCoord"); vec = tc.outputs["Object"]
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(vec, sp.inputs[0])
    h = math_n(N, L, 'ADD', sp.outputs[0], sp.outputs[1])     # wall-plane horizontal (works for x- or y-walls)
    jx = math_n(N, L, 'PINGPONG', h, tile[0] / 2); jz = math_n(N, L, 'PINGPONG', sp.outputs[2], tile[1] / 2)
    joint = maprange(N, L, math_n(N, L, 'MINIMUM', jx, jz), 0.002, 0.004, 1.0, 0.0)
    st = N.new("ShaderNodeMapping"); st.inputs["Scale"].default_value = (3.0, 3.0, 14.0); L.new(vec, st.inputs[0])
    n1 = node(N, "ShaderNodeTexNoise", Scale=1.5, Detail=4.0, Roughness=0.6, Distortion=0.4); L.new(st.outputs[0], n1.inputs[0])
    pores = node(N, "ShaderNodeTexVoronoi", Scale=90.0); L.new(vec, pores.inputs["Vector"])
    pore = maprange(N, L, pores.outputs["Distance"], 0.02, 0.08, 1.0, 0.0)
    c = mixc(N, L, maprange(N, L, n1.outputs[0], 0.35, 0.7), lin(col), [x * 0.86 for x in lin(col)[:3]] + [1])
    c = mixc(N, L, math_n(N, L, 'MULTIPLY', pore, 0.5), c, lin("#8c7b62"))
    c = mixc(N, L, joint, c, lin("#3a3229"))
    L.new(c, b.inputs["Base Color"])
    bump(N, L, b, math_n(N, L, 'SUBTRACT', math_n(N, L, 'SUBTRACT', 1.0, joint), math_n(N, L, 'MULTIPLY', pore, 0.3)), 0.4, 0.004)
    return m

def simple(name, col, rough=0.5, metal=0.0, coat=0.0, noise_rough=0.0, aniso=0.0):
    m, N, L, b = new_mat(name); pr(m, col, rough, metal, coat)
    if aniso: b.inputs["Anisotropic"].default_value = aniso
    if noise_rough:
        nz = node(N, "ShaderNodeTexNoise", Scale=18.0, Detail=2.0); L.new(N.new("ShaderNodeTexCoord").outputs["Object"], nz.inputs[0])
        L.new(maprange(N, L, nz.outputs[0], 0.3, 0.7, rough - noise_rough, rough + noise_rough), b.inputs["Roughness"])
        bump(N, L, b, nz.outputs[0], 0.03, 0.001)
    return m

def leather_mat():
    m, N, L, b = new_mat("leather"); pr(m, "#2e221c", 0.5, 0, 0.12)
    vec = N.new("ShaderNodeTexCoord").outputs["Object"]
    vo = node(N, "ShaderNodeTexVoronoi", Scale=260.0); L.new(vec, vo.inputs["Vector"])
    nz = node(N, "ShaderNodeTexNoise", Scale=6.0, Detail=4.0); L.new(vec, nz.inputs[0])
    L.new(maprange(N, L, nz.outputs[0], 0.3, 0.7, 0.38, 0.62), b.inputs["Roughness"])
    bump(N, L, b, vo.outputs["Distance"], 0.18, 0.0008)
    return m

def carpet_mat():
    m, N, L, b = new_mat("carpet"); pr(m, "#20264a", 0.95, 0, 0, 0.2)
    b.inputs["Sheen Weight"].default_value = 0.0; b.inputs["Sheen Tint"].default_value = lin("#8a90c8")
    vec = N.new("ShaderNodeTexCoord").outputs["Object"]
    nz = node(N, "ShaderNodeTexNoise", Scale=400.0, Detail=2.0); L.new(vec, nz.inputs[0])
    nz2 = node(N, "ShaderNodeTexNoise", Scale=3.0, Detail=3.0); L.new(vec, nz2.inputs[0])
    c = mixc(N, L, maprange(N, L, nz2.outputs[0], 0.35, 0.65), lin("#1c2244"), lin("#272e58"))
    L.new(c, b.inputs["Base Color"]); bump(N, L, b, nz.outputs[0], 0.35, 0.002)
    return m

def emissive(name, col, strength, base="#111111"):
    m, N, L, b = new_mat(name); pr(m, base, 0.35)
    b.inputs["Emission Color"].default_value = lin(col) if isinstance(col, str) else col
    b.inputs["Emission Strength"].default_value = strength
    return m

def mashrabiya_mat():
    """bronze-finished aluminium strapwork; holes are true alpha so the sun casts the pattern"""
    m, N, L, b = new_mat("mashrabiya"); pr(m, "#5a4330", 0.42, 0.75)
    img = bpy.data.images.load(MASH_PNG); img.colorspace_settings.name = 'Non-Color'
    tc = N.new("ShaderNodeTexCoord"); mp = node(N, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / 0.80,) * 3
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sp.inputs[0])
    yz = N.new("ShaderNodeCombineXYZ"); L.new(sp.outputs[1], yz.inputs[0]); L.new(sp.outputs[2], yz.inputs[1])
    L.new(yz.outputs[0], mp.inputs[0])
    it = N.new("ShaderNodeTexImage"); it.image = img; it.interpolation = 'Linear'; L.new(mp.outputs[0], it.inputs[0])
    L.new(maprange(N, L, it.outputs["Color"], 0.35, 0.65), b.inputs["Alpha"])
    nz = node(N, "ShaderNodeTexNoise", Scale=12.0, Detail=2.0); L.new(tc.outputs["Object"], nz.inputs[0])
    L.new(mixc(N, L, maprange(N, L, nz.outputs[0], 0.3, 0.7), lin("#6b5038"), lin("#4a3627")), b.inputs["Base Color"])
    L.new(maprange(N, L, nz.outputs[0], 0.3, 0.7, 0.32, 0.55), b.inputs["Roughness"])
    try: m.surface_render_method = 'DITHERED'
    except Exception: pass
    return m

def display_mat():
    """video wall: dark glass, 6x3 tiles with hairline seams, a soft idle glow (azure/indigo, a breath of magenta)
    that drifts in a closed loop. No text, no imagery."""
    m, N, L, b = new_mat("display"); pr(m, "#020308", 0.06, 0, 0, 0.6)
    b.inputs["Coat Weight"].default_value = 0.55; b.inputs["Coat Roughness"].default_value = 0.07
    tc = N.new("ShaderNodeTexCoord"); gen = tc.outputs["Generated"]          # 0..1 across the wall
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(gen, sp.inputs[0])
    u, v = sp.outputs[0], sp.outputs[2]
    phase = node(N, "ShaderNodeValue"); phase.name = "PHASE"; phase.outputs[0].default_value = 0.0
    cs = math_n(N, L, 'MULTIPLY', math_n(N, L, 'COSINE', phase.outputs[0]), 0.35)
    sn = math_n(N, L, 'MULTIPLY', math_n(N, L, 'SINE', phase.outputs[0]), 0.35)
    q = N.new("ShaderNodeCombineXYZ")
    L.new(math_n(N, L, 'ADD', math_n(N, L, 'MULTIPLY', u, 2.67), cs), q.inputs[0])
    L.new(math_n(N, L, 'ADD', v, sn), q.inputs[1])
    nz = node(N, "ShaderNodeTexNoise", Scale=0.9, Detail=2.0, Roughness=0.4); L.new(q.outputs[0], nz.inputs[0])
    blob = maprange(N, L, nz.outputs[0], 0.38, 0.68)
    # vertical falloff: brighter low-centre horizon band
    du = math_n(N, L, 'ABSOLUTE', math_n(N, L, 'SUBTRACT', u, 0.5))
    hz = maprange(N, L, math_n(N, L, 'ADD', math_n(N, L, 'MULTIPLY', du, 0.9), math_n(N, L, 'ABSOLUTE', math_n(N, L, 'SUBTRACT', v, 0.42))), 0.0, 0.75, 1.0, 0.0)
    col = mixc(N, L, blob, lin("#141a5c"), lin("#3b82f6"))
    col = mixc(N, L, maprange(N, L, u, 0.7, 1.0, 0.0, 0.35), col, lin("#7a3fb8"))
    # fine pixel-grid shimmer (scale-correct LED pitch; sub-pixel at distance, just texture up close)
    seams_u = math_n(N, L, 'PINGPONG', math_n(N, L, 'MULTIPLY', u, 6.0), 0.5)
    seams_v = math_n(N, L, 'PINGPONG', math_n(N, L, 'MULTIPLY', v, 3.0), 0.5)
    seam = maprange(N, L, math_n(N, L, 'MINIMUM', seams_u, math_n(N, L, 'MULTIPLY', seams_v, 0.5)), 0.0015, 0.004, 1.0, 0.0)
    inten = math_n(N, L, 'MULTIPLY', math_n(N, L, 'ADD', math_n(N, L, 'MULTIPLY', hz, 1.0), 0.18), math_n(N, L, 'SUBTRACT', 1.0, seam))
    inten = math_n(N, L, 'MULTIPLY', inten, math_n(N, L, 'ADD', math_n(N, L, 'MULTIPLY', blob, 0.8), 0.35))
    L.new(col, b.inputs["Emission Color"])
    L.new(math_n(N, L, 'MULTIPLY', inten, 1.9), b.inputs["Emission Strength"])
    return m, phase

# ================================================================== geometry helpers
class MB:
    """bmesh builder: many parts, one mesh, per-part material index"""
    def __init__(self): self.bm = bmesh.new(); self.mats = []
    def mi(self, mat):
        if mat not in self.mats: self.mats.append(mat)
        return self.mats.index(mat)
    def _tag(self, verts, mat):
        idx = self.mi(mat); vs = set(verts)
        for f in self.bm.faces:
            if f.material_index == 0 and all(v in vs for v in f.verts): f.material_index = idx
    def box(self, c, size, mat, rot=(0, 0, 0)):
        M = Matrix.Translation(Vector(c)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1))
        r = bmesh.ops.create_cube(self.bm, size=1.0, matrix=M); self._tagf(r["verts"], mat)
    def cyl(self, c, r1, depth, mat, segs=24, r2=None, rot=(0, 0, 0)):
        M = Matrix.Translation(Vector(c)) @ Euler(rot).to_matrix().to_4x4()
        r = bmesh.ops.create_cone(self.bm, cap_ends=True, segments=segs, radius1=r1, radius2=r1 if r2 is None else r2, depth=depth, matrix=M)
        self._tagf(r["verts"], mat)
    def _tagf(self, verts, mat):
        idx = self.mi(mat); vs = set(verts)
        fs = {f for v in verts for f in v.link_faces}
        for f in fs: f.material_index = idx
    def tube(self, pts, rad, mat, segs=10):
        pts = [Vector(p) for p in pts]; rings = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            a = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))
            n1 = t.cross(a).normalized(); n2 = t.cross(n1)
            rings.append([self.bm.verts.new(p + rad * (math.cos(2 * math.pi * k / segs) * n1 + math.sin(2 * math.pi * k / segs) * n2)) for k in range(segs)])
        fs = []
        for r0, r1 in zip(rings[:-1], rings[1:]):
            for k in range(segs): fs.append(self.bm.faces.new((r0[k], r0[(k + 1) % segs], r1[(k + 1) % segs], r1[k])))
        fs.append(self.bm.faces.new(rings[0][::-1])); fs.append(self.bm.faces.new(rings[-1]))
        idx = self.mi(mat)
        for f in fs: f.material_index = idx
    def sector(self, r0, r1, a0, a1, z0, z1, mat, n=None, c=(0, 0)):
        if n is None: n = max(8, int(abs(a1 - a0) * max(r0, r1) / 0.08))
        bm = self.bm; V = []
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n; ca, sa = math.cos(a), math.sin(a)
            V.append([bm.verts.new((c[0] + r * ca, c[1] + r * sa, z)) for (r, z) in ((r0, z0), (r1, z0), (r1, z1), (r0, z1))])
        fs = []
        for i in range(n):
            for k in range(4): fs.append(bm.faces.new((V[i][k], V[i + 1][k], V[i + 1][(k + 1) % 4], V[i][(k + 1) % 4])))
        fs.append(bm.faces.new(V[0][::-1])); fs.append(bm.faces.new(V[n]))
        idx = self.mi(mat)
        for f in fs: f.material_index = idx
    def obj(self, name, loc=(0, 0, 0), bevel=0.0, segs=2, smooth=True):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces[:])
        me = bpy.data.meshes.new(name); self.bm.to_mesh(me); self.bm.free()
        for m in self.mats: me.materials.append(m)
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = loc
        if smooth and bevel:
            for p in me.polygons: p.use_smooth = True
        if bevel:
            bv = o.modifiers.new("bevel", 'BEVEL'); bv.width = bevel; bv.segments = segs; bv.limit_method = 'ANGLE'
            bv.angle_limit = math.radians(40); bv.harden_normals = False
            try: o.modifiers.new("wn", 'WEIGHTED_NORMAL').keep_sharp = True
            except Exception: pass
        else:
            try: o.modifiers.new("wn", 'WEIGHTED_NORMAL').keep_sharp = True
            except Exception: pass
        return o

def inst(src, name, loc, rotz):
    o = bpy.data.objects.new(name, src.data); sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (0, 0, rotz)
    for md in src.modifiers:
        n = o.modifiers.new(md.name, md.type)
        for attr in ("width", "segments", "limit_method", "angle_limit", "keep_sharp"):
            if hasattr(md, attr): setattr(n, attr, getattr(md, attr))
    return o

# ================================================================== materials
M_WOOD_D1 = wood_mat("walnut_desk1", curved_r=R1)
M_WOOD_D2 = wood_mat("walnut_desk2", curved_r=R2)
M_WOOD_P = wood_mat("walnut_dais", curved_r=8.0)
M_WOOD_WALL = wood_mat("walnut_wall", dark="#2f1d12", light="#55361f", rough=0.5, coat=0.0)
M_MARBLE = marble_mat()
M_TRAV = stone_mat()
M_DARKSTONE = stone_mat("dark_stone", "#2b2724", (2.4, 1.2), 0.35)
M_CARPET = carpet_mat()
M_LEATHER = leather_mat()
M_ALU = simple("brushed_alu", "#b9bcc0", 0.28, 1.0, aniso=0.6)
M_BRONZE = simple("bronze", "#6a4a2c", 0.35, 1.0, noise_rough=0.08)
M_BLACK = simple("black_satin", "#0c0c0e", 0.45, 0.0, noise_rough=0.08)
M_FOAM = simple("mic_foam", "#101012", 0.9)
M_GLASS_BLK = simple("black_glass", "#050506", 0.18, 0.0, 0.0, noise_rough=0.06)
M_PLASTER = simple("plaster", "#d8cfc2", 0.85, noise_rough=0.05)
M_CEIL = wood_mat("ceiling_slats", dark="#2a1a10", light="#3e2717", rough=0.6, coat=0.0)
M_LED_OFF = simple("led_off", "#1a1a1c", 0.3)
M_LED_AZ = emissive("led_azure", "#3b82f6", 14.0)
M_LED_GOLD = emissive("led_gold", "#d9b13b", 22.0)
M_LED_CYAN = emissive("led_cyan", "#22d3ee", 6.0)
M_COVE = emissive("cove_warm", (1.0, 0.78, 0.55, 1), 6.0)
M_MASH = mashrabiya_mat()
M_DISP, DISP_PHASE = display_mat()
M_SAND = simple("sand_ground", "#c8a77c", 0.9)

# speed: small/complex emitters are seen by the camera and in reflections but are not light-sampled
# (the display's glow on the room comes from the matching display_spill area light; the downlights and LEDs are
# far too small to light anything). This keeps the heavy display shader out of every shadow ray.
for _m in (M_DISP, M_COVE, M_LED_AZ, M_LED_GOLD, M_LED_CYAN):
    _m.cycles.emission_sampling = 'NONE'

# ================================================================== architecture
def plane_obj(name, verts, mat):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], [list(range(len(verts)))]); me.materials.append(mat)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o

# floor (marble) and ceiling
plane_obj("floor", [(ROOM_X0, ROOM_Y0, 0), (ROOM_X1, ROOM_Y0, 0), (ROOM_X1, ROOM_Y1, 0), (ROOM_X0, ROOM_Y1, 0)], M_MARBLE)
mb = MB()
# slatted ceiling: dark backing + slats running E-W
mb.box((0, (ROOM_Y0 + ROOM_Y1) / 2, ROOM_Z + 0.25), (ROOM_X1 - ROOM_X0, ROOM_Y1 - ROOM_Y0, 0.1), M_BLACK)
y = ROOM_Y0 + 0.1
while y < ROOM_Y1:
    mb.box((0, y, ROOM_Z + 0.1), (ROOM_X1 - ROOM_X0, 0.05, 0.16), M_CEIL); y += 0.14
mb.obj("ceiling")

# recessed downlights in the slatted ceiling (practical fixtures, warm white, emissive lenses only)
mb = MB(); mb.cyl((0, 0, 0.02), 0.11, 0.04, M_BRONZE, 24); mb.cyl((0, 0, -0.002), 0.075, 0.01, M_COVE, 24)
DL = mb.obj("downlight_proto", bevel=0.004); DL.hide_render = True; DL.hide_viewport = True
k = 0
for gx in np.arange(-8.4, 8.5, 2.8):
    for gy in np.arange(-7.5, 8.0, 2.5):
        inst(DL, "downlight_%d" % k, (float(gx), float(gy), ROOM_Z - 0.02), 0.0); k += 1

# north wall: travertine, with a dark stone surround framing the display wall
mb = MB(); mb.box((0, ROOM_Y1 + 0.15, ROOM_Z / 2), (ROOM_X1 - ROOM_X0, 0.3, ROOM_Z + 0.6), M_TRAV); mb.obj("north_wall")
mb = MB(); mb.box((0, ROOM_Y1 - 0.06, 2.95), (10.2, 0.12, 4.3), M_DARKSTONE)
for sx in (-1, 1):     # recessed bronze reveals and a stepped reveal so the surround is not one flat slab
    mb.box((sx * 5.13, ROOM_Y1 - 0.05, 2.95), (0.05, 0.1, 4.3), M_BRONZE)
    mb.box((sx * 4.62, ROOM_Y1 - 0.135, 2.95), (0.04, 0.03, 3.3), M_BRONZE)
mb.box((0, ROOM_Y1 - 0.05, 5.12), (10.3, 0.1, 0.05), M_BRONZE)
mb.box((0, ROOM_Y1 - 0.16, 1.05), (10.2, 0.2, 0.08), M_DARKSTONE)      # stone sill below the video wall
mb.obj("display_surround", bevel=0.006)
# display wall (video wall), 6x3 cabinets, 1.4 x 0.95 m each
DW, DH, DZ = 8.4, 2.85, 1.55
me = bpy.data.meshes.new("display"); me.from_pydata([(-DW / 2, 0, DZ), (DW / 2, 0, DZ), (DW / 2, 0, DZ + DH), (-DW / 2, 0, DZ + DH)], [], [[0, 1, 2, 3]])
me.materials.append(M_DISP); disp = bpy.data.objects.new("display", me); sc.collection.objects.link(disp)
disp.location = (0, ROOM_Y1 - 0.125, 0)
mb = MB()   # thin black bezel frame around the video wall
for (cx, cz, sx, sz) in ((0, DZ - 0.03, DW + 0.12, 0.06), (0, DZ + DH + 0.03, DW + 0.12, 0.06), (-DW / 2 - 0.03, DZ + DH / 2, 0.06, DH), (DW / 2 + 0.03, DZ + DH / 2, 0.06, DH)):
    mb.box((cx, ROOM_Y1 - 0.13, cz), (sx, 0.04, sz), M_BLACK)
mb.obj("bezel", bevel=0.004)

# east wall: fluted walnut ribs over a dark backing, with a warm grazing cove at the top
mb = MB(); mb.box((ROOM_X1 + 0.1, (ROOM_Y0 + ROOM_Y1) / 2, ROOM_Z / 2), (0.2, ROOM_Y1 - ROOM_Y0, ROOM_Z + 0.6), M_BLACK)
y = ROOM_Y0 + 0.05
while y < ROOM_Y1:
    mb.box((ROOM_X1 - 0.035, y, 0.2 + (ROOM_Z - 0.6) / 2), (0.07, 0.045, ROOM_Z - 0.6), M_WOOD_WALL); y += 0.075
mb.box((ROOM_X1 - 0.08, (ROOM_Y0 + ROOM_Y1) / 2, 0.1), (0.16, ROOM_Y1 - ROOM_Y0, 0.2), M_BRONZE)
mb.obj("east_wall", bevel=0.006)

# south wall (behind camera): plaster
mb = MB(); mb.box((0, ROOM_Y0 - 0.15, ROOM_Z / 2), (ROOM_X1 - ROOM_X0, 0.3, ROOM_Z + 0.6), M_PLASTER); mb.obj("south_wall")

# west wall: tall openings filled with bronze mashrabiya panels in a mullion grid; stone above and below
OPEN_Z0, OPEN_Z1 = 0.35, 5.6
OPEN_Y0, OPEN_Y1 = -8.6, 8.4
mb = MB()
mb.box((SCREEN_X - 0.35, (ROOM_Y0 + ROOM_Y1) / 2, OPEN_Z0 / 2), (0.5, ROOM_Y1 - ROOM_Y0, OPEN_Z0), M_TRAV)
mb.box((SCREEN_X - 0.35, (ROOM_Y0 + ROOM_Y1) / 2, (OPEN_Z1 + ROOM_Z + 0.6) / 2), (0.5, ROOM_Y1 - ROOM_Y0, ROOM_Z + 0.6 - OPEN_Z1), M_TRAV)
mb.box((SCREEN_X - 0.35, (ROOM_Y0 + OPEN_Y0) / 2, (OPEN_Z0 + OPEN_Z1) / 2), (0.5, OPEN_Y0 - ROOM_Y0, OPEN_Z1 - OPEN_Z0), M_TRAV)   # piers: no coplanar overlap
mb.box((SCREEN_X - 0.35, (ROOM_Y1 + OPEN_Y1) / 2, (OPEN_Z0 + OPEN_Z1) / 2), (0.5, ROOM_Y1 - OPEN_Y1, OPEN_Z1 - OPEN_Z0), M_TRAV)
mb.obj("west_wall")
NPAN = 8; pw = (OPEN_Y1 - OPEN_Y0) / NPAN
mb = MB()
for i in range(NPAN + 1):
    mb.box((SCREEN_X + 0.02, OPEN_Y0 + i * pw, (OPEN_Z0 + OPEN_Z1) / 2), (0.16, 0.09, OPEN_Z1 - OPEN_Z0), M_BRONZE)
for zz in (OPEN_Z0 + 0.02, 2.95, OPEN_Z1 - 0.02):
    mb.box((SCREEN_X + 0.02, (OPEN_Y0 + OPEN_Y1) / 2, zz), (0.16, OPEN_Y1 - OPEN_Y0, 0.08), M_BRONZE)
mb.obj("mullions", bevel=0.008)
# the screen itself: a perforated bronze sheet (alpha holes, so the sun casts the real pattern)
me = bpy.data.meshes.new("mashrabiya")
me.from_pydata([(SCREEN_X, OPEN_Y0, OPEN_Z0), (SCREEN_X, OPEN_Y1, OPEN_Z0), (SCREEN_X, OPEN_Y1, OPEN_Z1), (SCREEN_X, OPEN_Y0, OPEN_Z1)], [], [[0, 1, 2, 3]])
me.materials.append(M_MASH); mash = bpy.data.objects.new("mashrabiya", me); sc.collection.objects.link(mash)
# outside: a sand-coloured ground for bounce, sky from the world
plane_obj("outside_ground", [(-80, -60, -0.4), (-11.5, -60, -0.4), (-11.5, 60, -0.4), (-80, 60, -0.4)], M_SAND)

# ================================================================== furniture
def desk_tier(name, R, z0, a_ranges, mat_wood):
    mb = MB()
    for a0, a1 in a_ranges:
        mb.sector(R - 0.36, R + 0.46, a0, a1, z0 + 0.735, z0 + 0.775, mat_wood)            # desktop
        mb.sector(R - 0.36, R - 0.27, a0, a1, z0 + 0.775, z0 + 0.93, mat_wood)             # front upstand
        mb.sector(R - 0.34, R - 0.29, a0, a1, z0 + 0.07, z0 + 0.735, mat_wood)             # modesty panel
        mb.sector(R - 0.32, R - 0.30, a0, a1, z0, z0 + 0.07, M_BRONZE)                     # recessed plinth
        mb.sector(R - 0.25, R - 0.215, a0, a1, z0 + 0.775, z0 + 0.79, M_ALU)               # cable-channel lid
    return mb.obj(name, (CX, CY, 0), bevel=0.006)

def chair_proto():
    mb = MB()
    for k in range(5):
        a = 2 * math.pi * k / 5
        mb.box((0.16 * math.cos(a), 0.16 * math.sin(a), 0.06), (0.32, 0.045, 0.03), M_ALU, rot=(0, 0, a))
        mb.cyl((0.31 * math.cos(a), 0.31 * math.sin(a), 0.025), 0.025, 0.03, M_BLACK, 12, rot=(math.pi / 2, 0, a))
    mb.cyl((0, 0, 0.23), 0.028, 0.34, M_ALU, 16)
    mb.box((0, 0.02, 0.42), (0.5, 0.48, 0.035), M_BLACK)
    mb.box((0, 0.03, 0.47), (0.53, 0.52, 0.09), M_LEATHER)
    mb.box((0, -0.25, 0.86), (0.52, 0.09, 0.70), M_LEATHER, rot=(math.radians(-9), 0, 0))
    for sx in (-1, 1):
        mb.box((sx * 0.29, 0.02, 0.66), (0.055, 0.36, 0.035), M_LEATHER)
        mb.box((sx * 0.29, -0.06, 0.56), (0.03, 0.03, 0.18), M_ALU)
    return mb.obj("chair_proto", bevel=0.026, segs=3)

def mic_proto(led):
    mb = MB()
    mb.cyl((0, 0, 0.008), 0.034, 0.016, M_BLACK, 24)
    pts = [(0, 0, 0.016), (0, 0, 0.12), (0, -0.01, 0.24), (0, -0.05, 0.32), (0, -0.11, 0.36), (0, -0.16, 0.37)]
    mb.tube(pts, 0.0055, M_BLACK, 8)
    mb.cyl((0, -0.165, 0.37), 0.0105, 0.008, led, 16, rot=(math.pi / 2, 0, 0))
    mb.cyl((0, -0.20, 0.37), 0.012, 0.06, M_FOAM, 16, rot=(math.pi / 2, 0, 0))
    mb.box((0, 0.03, 0.03), (0.15, 0.1, 0.03), M_BLACK, rot=(math.radians(-8), 0, 0))       # delegate unit
    mb.box((0.05, 0.075, 0.03), (0.02, 0.004, 0.006), M_LED_CYAN if led is not M_LED_OFF else M_LED_OFF)
    mb.box((0, 0.03, 0.046), (0.12, 0.06, 0.002), M_ALU, rot=(math.radians(-8), 0, 0))     # grille plate
    return mb.obj("mic_" + led.name, bevel=0.002, segs=1)

def tablet_proto():
    mb = MB(); mb.box((0, 0, 0.006), (0.27, 0.19, 0.012), M_GLASS_BLK); mb.box((0, 0, 0.002), (0.29, 0.21, 0.004), M_ALU)
    return mb.obj("tablet_proto", bevel=0.002, segs=1)

D = math.radians
GAP = D(4.5)
T1_RANGES = [(D(158), D(232) - GAP), (D(232) + GAP, D(308) - GAP), (D(308) + GAP, D(382))]
T2_RANGES = [(D(163), D(232) - GAP * 0.7), (D(232) + GAP * 0.7, D(308) - GAP * 0.7), (D(308) + GAP * 0.7, D(377))]
desk_tier("desks_tier1", R1, 0.0, T1_RANGES, M_WOOD_D1)
desk_tier("desks_tier2", R2, TIER2_Z, T2_RANGES, M_WOOD_D2)

# tier-2 platform (carpeted top, travertine riser with a bronze nosing) and carpet under tier 1
mb = MB()
mb.sector(R2 - 0.8, R2 + 1.6, D(150), D(390), 0.0, TIER2_Z - 0.01, M_TRAV)
mb.sector(R2 - 0.8, R2 + 1.6, D(150), D(390), TIER2_Z - 0.01, TIER2_Z, M_CARPET)
mb.sector(R2 - 0.82, R2 - 0.78, D(150), D(390), TIER2_Z - 0.03, TIER2_Z + 0.004, M_BRONZE)
mb.obj("platform", (CX, CY, 0), bevel=0.004)
mb = MB(); mb.sector(R1 - 0.55, R2 - 0.8, D(150), D(390), 0.0, 0.012, M_CARPET); mb.obj("carpet1", (CX, CY, 0), bevel=0.003)
# presiding dais (north): raised platform with a gentle curved bench desk facing south
PC = (0.0, 15.0); PR = 8.4
mb = MB()
mb.sector(PR - 1.7, PR + 1.3, D(252), D(288), 0.0, 0.44, M_TRAV)
mb.sector(PR - 1.72, PR - 1.68, D(252), D(288), 0.40, 0.445, M_BRONZE)
mb.sector(PR - 1.7, PR + 1.3, D(252), D(288), 0.44, 0.45, M_CARPET)
mb.obj("dais", (PC[0], PC[1], 0), bevel=0.004)
mb = MB(); z0 = 0.45
mb.sector(PR - 0.46, PR + 0.36, D(259), D(281), z0 + 0.735, z0 + 0.775, M_WOOD_P)
mb.sector(PR + 0.27, PR + 0.36, D(259), D(281), z0 + 0.775, z0 + 0.95, M_WOOD_P)
mb.sector(PR + 0.28, PR + 0.34, D(259), D(281), z0 + 0.07, z0 + 0.735, M_WOOD_P)
mb.sector(PR + 0.29, PR + 0.31, D(259), D(281), z0, z0 + 0.07, M_BRONZE)
mb.obj("presiding_desk", (PC[0], PC[1], 0), bevel=0.006)

CHAIR = chair_proto(); CHAIR.hide_render = True; CHAIR.hide_viewport = True
MIC = {k: mic_proto(v) for k, v in (("off", M_LED_OFF), ("az", M_LED_AZ), ("gold", M_LED_GOLD))}
for o in MIC.values(): o.hide_render = True; o.hide_viewport = True
TAB = tablet_proto(); TAB.hide_render = True; TAB.hide_viewport = True

def seat_row(tag, R, z0, ranges, spacing, active, c=(CX, CY), outward=True, chair_jit=0.0):
    k = 0
    for a0, a1 in ranges:
        span = (a1 - a0) * R; n = max(1, int(span // spacing)); step = (a1 - a0) / n
        for i in range(n):
            a = a0 + step * (i + 0.5); ca, sa = math.cos(a), math.sin(a)
            sgn = 1 if outward else -1
            facing = a + (math.pi if outward else 0.0)          # chair +Y towards the horseshoe centre (or away)
            rot = facing - math.pi / 2
            jit = math.sin(k * 12.9898) * 43758.5453; jit = jit - math.floor(jit)
            rc = R + sgn * (0.86 + 0.12 * jit)
            inst(CHAIR, f"chair_{tag}_{k}", (c[0] + rc * ca, c[1] + rc * sa, z0), rot + chair_jit * (jit - 0.5))
            kind = active.get(k, "off")
            rm = R + sgn * 0.02
            inst(MIC[kind], f"mic_{tag}_{k}", (c[0] + rm * ca, c[1] + rm * sa, z0 + 0.775), rot)
            at = a + sgn * 0.33 / R; rt = R + sgn * 0.18
            inst(TAB, f"tab_{tag}_{k}", (c[0] + rt * math.cos(at), c[1] + rt * math.sin(at), z0 + 0.775), rot + 0.04 * (jit - 0.5))
            k += 1

seat_row("t1", R1, 0.0, T1_RANGES, 1.22, {2: "az", 9: "az"}, chair_jit=0.5)
seat_row("t2", R2, TIER2_Z, T2_RANGES, 1.22, {4: "az", 13: "az", 17: "az"}, chair_jit=0.5)
# presiding: three seats behind the bench (north side), facing south; the centre one carries the gold LED
for i, a in enumerate((D(265), D(270), D(275))):
    ca, sa = math.cos(a), math.sin(a); rot = a - math.pi / 2     # facing south (towards the dais centre PC is north)
    rot = a + math.pi - math.pi / 2 + math.pi
    inst(CHAIR, f"chair_p{i}", (PC[0] + (PR - 0.86) * ca, PC[1] + (PR - 0.86) * sa, 0.45), rot)
    inst(MIC["gold" if i == 1 else "off"], f"mic_p{i}", (PC[0] + (PR + 0.0) * ca, PC[1] + (PR + 0.0) * sa, 0.45 + 0.775), rot)
    inst(TAB, f"tab_p{i}", (PC[0] + (PR - 0.18) * math.cos(a - 0.04), PC[1] + (PR - 0.18) * math.sin(a - 0.04), 0.45 + 0.775), rot)

# ================================================================== lighting
def light(name, kind, loc, energy, col, size=1.0, size_y=None, rot=(0, 0, 0)):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = col[:3]
    if kind == 'AREA':
        ld.shape = 'RECTANGLE'; ld.size = size; ld.size_y = size_y or size
    o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot
    o.visible_camera = False
    return o, ld

to_sun = Vector((SUN_H[0] * math.cos(SUN_EL), SUN_H[1] * math.cos(SUN_EL), math.sin(SUN_EL)))
sun, sld = light("sun", 'SUN', (0, 0, 20), 11.0, (1.0, 0.74, 0.50))
sun.rotation_euler = to_sun.to_track_quat('Z', 'Y').to_euler(); sld.angle = math.radians(0.35)
# warm cove light around the ceiling edge of the horseshoe (practical), and an indigo ambient fill
for (x, y, sx, sy) in ((0, 7.5, 14.0, 0.3),):
    light("cove_" + str(x), 'AREA', (x, y, ROOM_Z - 0.15), 180.0 if sx > 1 else 260.0, (1.0, 0.80, 0.60), sx, sy)
light("indigo_fill", 'AREA', (2.0, -1.0, ROOM_Z - 0.3), 340.0, lin("#4c46c8"), 12.0, 12.0)
light("display_spill", 'AREA', (0, ROOM_Y1 - 0.6, 3.0), 120.0, lin("#3b5fe0"), 8.0, 2.6, rot=(math.radians(-90), 0, 0))
# east-wall grazers (warm white, from a hidden bronze slot at floor level)
if False: light("east_graze", 'AREA', (ROOM_X1 - 0.3, 0, 0.25), 220.0, (1.0, 0.76, 0.52), 0.15, 18.0, rot=(0, math.radians(-20), 0))

# world: Nishita sky, sun direction matched to the lamp (disc off; the lamp carries the direct light)
w = bpy.data.worlds.new("sky"); sc.world = w
try: w.use_nodes = True
except Exception: pass
WN, WL = w.node_tree.nodes, w.node_tree.links; WN.clear()
sky = WN.new("ShaderNodeTexSky"); sky.sky_type = 'MULTIPLE_SCATTERING' if 'MULTIPLE_SCATTERING' in sky.bl_rna.properties['sky_type'].enum_items.keys() else 'SINGLE_SCATTERING'
sky.sun_disc = False; sky.sun_elevation = SUN_EL; sky.sun_rotation = math.atan2(SUN_H[0], SUN_H[1])
sky.altitude = 100.0; sky.air_density = 1.2; sky.aerosol_density = 2.0
bg = WN.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = 0.35
WL.new(sky.outputs[0], bg.inputs[0]); out = WN.new("ShaderNodeOutputWorld"); WL.new(bg.outputs[0], out.inputs[0])

# (no volumetric haze: too slow for the 60 s/frame budget; depth comes from light falloff, DOF and the lens finish)

# ================================================================== camera: closed elliptical arc around the horseshoe
cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.lens = 30.0; cam_d.sensor_width = 36.0; cam_d.clip_start = 0.1; cam_d.clip_end = 200
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 2.2; cam_d.dof.aperture_blades = 7; cam_d.dof.aperture_rotation = 0.3
TGT = Vector((0.2, 4.8, 1.45))
AZ0, AZ_A = math.radians(-52.0), math.radians(6.5)
DIST0, DIST_A = 11.6, 0.55
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF
    az = AZ0 + AZ_A * math.sin(ph); d = DIST0 + DIST_A * math.cos(ph)
    p = TGT + Vector((d * math.cos(az), d * math.sin(az), 0)); p.z = 2.55 + 0.10 * math.cos(ph)
    t = TGT + Vector((0.35 * math.sin(ph), 0.0, 0.05 * math.sin(ph)))
    return p, t, ph
FOCUS = Vector((CX + R1 * math.cos(D(335)), CY + R1 * math.sin(D(335)), 0.9))   # tier-1 desk nearest the camera
for f in range(-2, NF + 4):
    p, t, ph = cam_at(f)
    cam.location = p; cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
    cam_d.dof.focus_distance = (FOCUS - p).length; cam_d.dof.keyframe_insert("focus_distance", frame=f)
    DISP_PHASE.outputs[0].default_value = ph; DISP_PHASE.outputs[0].keyframe_insert("default_value", frame=f)

# ================================================================== render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.06; cy.adaptive_min_samples = 6   # flat walls/floor/display stop early
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try: cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
except Exception: pass
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 0; cy.volume_bounces = 0
cy.transparent_max_bounces = 4; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_direct = 0.0; cy.sample_clamp_indirect = 6.0; cy.blur_glossy = 1.0
cy.use_auto_tile = True; cy.tile_size = 2048; cy.seed = 7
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

# ================================================================== post: gentle lens finish (deterministic)
def post(path, frame):
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
    Hh, Ww, _ = im.shape
    yy, xx = np.mgrid[0:Hh, 0:Ww].astype(np.float32)
    nx = (xx - Ww / 2) / (Ww / 2); ny = (yy - Hh / 2) / (Hh / 2)
    vig = 1.0 - 0.17 * (0.78 * (nx * nx + ny * ny)) ** 1.3
    out = np.empty_like(im)
    for ch, k in ((0, 1.0007), (1, 1.0), (2, 0.9993)):      # faint lateral chromatic aberration
        sx = (xx - Ww / 2) * k + Ww / 2; sy = (yy - Hh / 2) * k + Hh / 2
        x0 = np.clip(np.floor(sx).astype(int), 0, Ww - 2); y0 = np.clip(np.floor(sy).astype(int), 0, Hh - 2)
        fx = np.clip(sx - x0, 0, 1); fy = np.clip(sy - y0, 0, 1); c = im[..., ch]
        out[..., ch] = (c[y0, x0] * (1 - fx) * (1 - fy) + c[y0, x0 + 1] * fx * (1 - fy) + c[y0 + 1, x0] * (1 - fx) * fy + c[y0 + 1, x0 + 1] * fx * fy)
    out *= vig[..., None]
    # gentle grade: lift shadows toward indigo, keep highlights warm
    lum = out.mean(-1, keepdims=True)
    sh = np.clip(1.0 - lum * 3.0, 0, 1)
    out += sh * np.array([0.010, 0.006, 0.024], np.float32)
    rng = np.random.default_rng(1000 + frame)
    g = rng.normal(0.0, 1.0, (Hh, Ww)).astype(np.float32)
    out += g[..., None] * 0.010 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=6)

# BENCH-START (temporary speed experiments, removed before delivery)
_bp = os.path.join(HERE, "bench.json")
if os.path.exists(_bp) and A.start == A.end:
    import json
    _b = json.load(open(_bp)).get(str(A.start), "")
    print("BENCH variant", A.start, _b, flush=True)
    if _b == "fastprefilter": cy.denoising_prefilter = 'FAST'
    if _b == "noworld": sc.world.cycles.sampling_method = 'NONE'; bg.inputs["Strength"].default_value = 0.0
    if _b == "nomblur": sc.render.use_motion_blur = False
    if _b == "sunonly":
        for o in sc.objects:
            if o.type == 'LIGHT' and o.name != "sun": o.hide_render = True
    if _b == "noalpha":
        L_ = M_MASH.node_tree.links
        for l in list(M_MASH.node_tree.nodes["Principled BSDF"].inputs["Alpha"].links): L_.remove(l)
        mash.hide_render = True
    if _b == "flatshade":
        ov = bpy.data.materials.new("ov"); sc.view_layers[0].material_override = ov
    if _b == "nodenoise": cy.use_denoising = False
# BENCH-END
if A.check:
    from bpy_extras.object_utils import world_to_camera_view
    for f in (1, 76, 151, 226):
        sc.frame_set(f)
        print("frame", f, "cam", tuple(round(v, 2) for v in cam.location), "focus", round(cam_d.dof.focus_distance, 2))
        for nm, pt in (("display_c", (0, ROOM_Y1 - 0.12, 3.0)), ("display_L", (-DW / 2, ROOM_Y1, 3)), ("display_R", (DW / 2, ROOM_Y1, 3)),
                       ("screen_N", (SCREEN_X, OPEN_Y1, 3)), ("screen_mid", (SCREEN_X, 0, 3)), ("screen_S", (SCREEN_X, OPEN_Y0, 3)),
                       ("pres_mic", (0, PC[1] - PR, 1.6)),
                       *[("t1_%d" % a, (CX + R1 * math.cos(D(a)), CY + R1 * math.sin(D(a)), 0.9)) for a in (200, 250, 290, 320, 350)],
                       *[("t2_%d" % a, (CX + R2 * math.cos(D(a)), CY + R2 * math.sin(D(a)), 1.2)) for a in (200, 250, 290, 320, 350)], ("t1_near", tuple(FOCUS)), ("hs_centre", (CX, CY, 0))):
            v = world_to_camera_view(sc, cam, Vector(pt)); print("   %-10s x=%.2f y=%.2f z=%.1f" % (nm, v.x, v.y, v.z))
    print("objects", len(sc.objects)); sys.exit(0)
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True); dt = time.time() - t0
    if not A.no_post: post(sc.render.filepath, f)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, dt, W, H, A.samples), flush=True)
