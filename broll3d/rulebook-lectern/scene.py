"""rulebook-lectern: a thick bound statute volume open on a walnut lectern in a quiet stone hall, late sun through
a mashrabiya screen, a page lifting in a draught and a gold ribbon marker stirring. Path-traced in Blender Cycles.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--check]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s) and loops seamlessly: everything that moves is a
function of the phase ph = 2*pi*(f-1)/300 (camera on a closed dolly ellipse, page lift, ribbon sway, sun crawl,
dust drift), so frame 301 == frame 1.

Built from nothing each run: procedural materials plus numpy/PIL textures generated into tex/ (page "type" is
ruled bars and blocks only, never letters; a mashrabiya lattice mask). No text, flags, emblems or faces.
Light is the palette: low amber sun through bronze mashrabiya (the pattern crawls across the pages), sky light
through the screen holes, an indigo ambient fill, a warm-white practical down the corridor, and gold on the one
thing that matters: the ribbon marker.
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
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
D = math.radians

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def smooth(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0.0, 1.0); return t * t * (3 - 2 * t)

# ================================================================== layout (metres)
TILT = D(18.0)                 # lectern top slope (rises away from the reader / camera)
TOPZ = 1.13                    # desk-top centre height
BW, BD, BT = 0.70, 0.52, 0.026 # board width (x), depth (along slope), thickness
LEDGE_H, LEDGE_T = 0.017, 0.020
MD = Matrix.Translation((0, 0, TOPZ)) @ Matrix.Rotation(TILT, 4, 'X')     # desk frame: x across, y up-slope, z normal
YB0 = -BD / 2 + LEDGE_T + 0.001                                           # book local y=0 sits against the ledge
MBK = MD @ Matrix.Translation((0, YB0, 0))                                # book frame
# book: a thick folio statute volume, open in the middle
PW, PH = 0.225, 0.318          # page width / height
X0 = 0.003                     # block starts this far from the gutter line
T_BLOCK = 0.027                # page-block thickness per half (~1200 leaves in all)
WC, XS, CT = 0.222, 0.012, 0.0032   # cover board width, inner-edge offset from gutter, board thickness
VT = D(4.0)                    # boards tilt up towards the spine (the rounded back holds the gutter up)
HC = PH + 0.008                # board height (3-4 mm squares)
YBLK = 0.004                   # block starts this far up from the board's tail edge
ROOM_X0, ROOM_X1, ROOM_Y0, ROOM_Y1, ROOM_Z = -2.45, 2.7, -4.0, 5.6, 4.6
SUN_EL = D(17.5)
SUN_AZ = D(14.0)               # horizontal: sun is to the -x side, rotated this much towards +y (behind the lectern)

def zb_top(x):
    """height of a board's top face above the desk at |x| (gutter is held up by the spine)"""
    ax = np.abs(np.asarray(x, float))
    return np.maximum(0.0, (XS + WC - ax)) * math.tan(VT) + CT

def prof(x):
    """page-block top-surface height above the board top at |x|: dives into the gutter, droops at the fore-edge"""
    ax = np.abs(np.asarray(x, float)); u = np.clip((ax - X0) / PW, 0, 1)
    return T_BLOCK * (1 - np.exp(-(ax - X0) / 0.0105)) * (1 - 0.13 * smooth(0.5, 1.0, u)) * (ax >= X0)

# ================================================================== textures generated in code
TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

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
    solid = np.clip((0.040 - d) / (1.5 / n) + 0.5, 0, 1)
    from PIL import Image
    Image.fromarray((solid * 255 + 0.5).astype(np.uint8)).save(path)

def make_page_png(path, seed, gutter_left):
    """Statute page 'type' as ink coverage (white = ink): justified two-column greeked bars, article headings,
    numbered-paragraph blocks, marginal notes, footnotes, running-head rule, folio block. No glyphs at all."""
    from PIL import Image, ImageDraw, ImageFilter
    S = 6.0                                    # px per mm
    Wpx, Hpx = int(PW * 1000 * S), int(PH * 1000 * S)
    im = Image.new('L', (Wpx, Hpx), 0); dr = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    mm = lambda v: int(round(v * S))
    gin, gout, top, bot = 17.0, 24.0, 22.0, 30.0
    xl = gin if gutter_left else gout; xr = PW * 1000 - (gout if gutter_left else gin)
    def bar(x0, y0, x1, h, v=255):
        dr.rounded_rectangle([mm(x0), mm(y0 - h), max(mm(x0) + 1, mm(x1)), mm(y0)], radius=max(1, mm(h) // 3), fill=v)
    def word(x0, y, x1, h, v):
        # a word as a run of glyph-sized cells: x-height, ascender or descender blocks, hairline gaps.
        # Random shapes, never letterforms: it reads as type texture only once blurred by distance/DOF.
        px0, px1, py = int(round(x0 * S)), int(round(x1 * S)), int(round(y * S)); hx = max(2, int(round(h * S)))
        x = px0
        while x < px1:
            gw = int(rng.integers(2, 6)); xe = min(px1, x + gw)
            r = rng.random(); val = int(v * rng.uniform(0.78, 1.0))
            if r < 0.20: top, btm = py - int(hx * 1.42), py
            elif r < 0.29: top, btm = py - hx, py + int(hx * 0.42)
            else: top, btm = py - hx, py
            if r > 0.93: top = py - int(hx * 0.55)
            dr.rectangle([x, top, max(x, xe - 1), btm], fill=val)
            x = xe + (1 if rng.random() < 0.8 else 0)
    def line_words(x0, x1, y, h, v, frac=1.0, gap=1.15):
        L = (x1 - x0) * frac; ws = []; acc = 0.0
        while acc < L:
            w = float(np.clip(rng.lognormal(1.45, 0.55), 0.9, 13.0)); ws.append(w); acc += w + gap
        tot = sum(ws); sp = (L - tot) / max(1, len(ws) - 1) if frac >= 0.999 else gap
        if frac >= 0.999 and sp < 0.4:
            ws = ws[:-1]; tot = sum(ws); sp = (L - tot) / max(1, len(ws) - 1)
        x = x0
        for w in ws:
            if x + w > x0 + L + 0.01: w = x0 + L - x
            if w > 0.4: word(x, y, x + w, h, v)
            x += w + sp
    # running head (centred, light) + rule
    cx = (xl + xr) / 2
    bar(cx - 23, 14.5, cx + 23, 1.2, 150); bar(xl, 17.2, xr, 0.22, 200)
    if rng.random() < 0.5: bar(xr - 9 if gutter_left else xl, 14.5, xr if gutter_left else xl + 9, 1.2, 170)
    # columns
    cg = 7.0; cw = (xr - xl - cg) / 2
    lead, xh = 3.45, 1.30
    foot_lines = int(rng.integers(3, 7)); foot_top = PH * 1000 - bot - foot_lines * 2.7 - 4.0
    for ci in range(2):
        c0 = xl + ci * (cw + cg); c1 = c0 + cw
        y = top + 4.0 + (2.0 if ci else 0.0)
        while y < foot_top - 2:
            r = rng.random()
            if r < 0.13 and y < foot_top - 18:      # article heading: space, bold centred bar, light title line
                y += 3.5; m = (c0 + c1) / 2; hw = rng.uniform(9, 15)
                bar(m - hw, y, m + hw, 1.75, 255); y += lead
                hw2 = rng.uniform(14, 30); line_words(m - hw2, m + hw2, y, 1.25, 190); y += lead + 1.6
                continue
            nl = int(rng.integers(2, 9)); numbered = rng.random() < 0.55
            for k in range(nl):
                if y >= foot_top - 2: break
                x0 = c0 + (4.0 if k == 0 else 0.0) + (5.5 if numbered else 0.0)
                if numbered and k == 0: bar(c0 + 4.0, y, c0 + 7.8, xh * 1.25, 255)
                frac = 1.0 if k < nl - 1 else rng.uniform(0.25, 0.9)
                line_words(x0, c1, y, xh, 235, frac); y += lead
            y += 1.3
    # marginal notes in the outer margin
    mx0 = (xr + 3.0) if gutter_left else 3.0; mx1 = mx0 + gout - 6.0
    y = top + rng.uniform(10, 40)
    while y < foot_top - 30:
        for k in range(int(rng.integers(2, 5))):
            line_words(mx0, mx1, y, 0.95, 160, rng.uniform(0.5, 1.0)); y += 2.6
        y += rng.uniform(25, 60)
    # footnotes
    bar(xl, foot_top + 1.0, xl + 32, 0.2, 200); y = foot_top + 4.0
    for k in range(foot_lines):
        x0 = xl + (3.0 if k == 0 else 0.0)
        line_words(x0, xr, y, 0.95, 210, 1.0 if k < foot_lines - 1 else rng.uniform(0.3, 0.8)); y += 2.7
    # folio
    fx = (xr - 6) if gutter_left else xl
    bar(fx, PH * 1000 - bot + 9.0, fx + 6, 1.3, 220)
    im = im.filter(ImageFilter.GaussianBlur(0.55))
    im.save(path, optimize=True)

MASH_PNG = os.path.join(TEX, "mashrabiya.png")
if not os.path.exists(MASH_PNG): make_mashrabiya_png(MASH_PNG)
PAGES = {}
for key, seed, gl in (("left", 11, False), ("right_under", 23, True), ("right_top", 37, True), ("back", 41, False)):
    p = os.path.join(TEX, "page2_%s.png" % key)
    if not os.path.exists(p): make_page_png(p, seed, gl)
    PAGES[key] = p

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

def math_n(N, L, op, a, b=None):
    n = N.new("ShaderNodeMath"); n.operation = op
    if isinstance(a, (int, float)): n.inputs[0].default_value = a
    else: L.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, (int, float)): n.inputs[1].default_value = b
        else: L.new(b, n.inputs[1])
    return n.outputs[0]

def mixc(N, L, fac, c1, c2, blend='MIX'):
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = blend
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

def wood_mat(name, dark="#311d12", light="#62402a", rough=0.30, coat=0.0, scale=(1.2, 26.0, 26.0)):
    """oiled walnut: long stretched grain with figure, pores, wipe-mark roughness, darker handled patina"""
    m, N, L, b = new_mat(name); pr(m, dark, rough, 0, coat)
    b.inputs["Coat Roughness"].default_value = 0.12
    vec = N.new("ShaderNodeTexCoord").outputs["Object"]
    mp = node(N, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = scale; L.new(vec, mp.inputs[0])
    n1 = node(N, "ShaderNodeTexNoise", Scale=1.6, Detail=2.0, Roughness=0.55, Distortion=1.4); L.new(mp.outputs[0], n1.inputs[0])
    wv = node(N, "ShaderNodeTexWave", Scale=0.55, Distortion=14.0, Detail=1.5); wv.wave_type = 'BANDS'; wv.bands_direction = 'Y'
    L.new(mp.outputs[0], wv.inputs[0])
    g = maprange(N, L, math_n(N, L, 'MULTIPLY', math_n(N, L, 'ADD', n1.outputs[0], 0.25), wv.outputs[1]), 0.05, 0.75)
    col = mixc(N, L, g, lin(dark), lin(light))
    big = node(N, "ShaderNodeTexNoise", Scale=3.0, Detail=2.0); L.new(vec, big.inputs[0])
    col = mixc(N, L, maprange(N, L, big.outputs[0], 0.4, 0.7, 0.0, 0.35), col, lin("#24150d"))
    L.new(col, b.inputs["Base Color"])
    mp2 = node(N, "ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (scale[0] * 7, scale[1] * 23, scale[2] * 23); L.new(vec, mp2.inputs[0])
    pores = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=0.0); L.new(mp2.outputs[0], pores.inputs[0])
    # fine scratches: very stretched noise across the grain
    mp3 = node(N, "ShaderNodeMapping"); mp3.inputs["Scale"].default_value = (90.0, 4.0, 90.0); L.new(vec, mp3.inputs[0])
    mp3.inputs["Rotation"].default_value = (0, 0, 0.5)
    scr = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=1.0); L.new(mp3.outputs[0], scr.inputs[0])
    scr_m = maprange(N, L, scr.outputs[0], 0.62, 0.70, 0.0, 1.0)
    bump(N, L, b, math_n(N, L, 'SUBTRACT', pores.outputs[0], math_n(N, L, 'MULTIPLY', scr_m, 0.4)), 0.10, 0.0015)
    r = maprange(N, L, big.outputs[0], 0.35, 0.7, rough - 0.10, rough + 0.16)
    L.new(math_n(N, L, 'MAXIMUM', r, math_n(N, L, 'MULTIPLY', scr_m, 0.6)), b.inputs["Roughness"])
    return m

def stone_mat(name, col="#c8b597", tile=(1.2, 0.6), rough=0.62, plane='wall', bumpk=0.35):
    """honed limestone blocks: open pores, soft cloudy tone, per-block tint, recessed joints, grime at the foot"""
    m, N, L, b = new_mat(name); pr(m, col, rough)
    vec = N.new("ShaderNodeTexCoord").outputs["Object"]
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(vec, sp.inputs[0])
    if plane == 'floor':
        hu, hv = sp.outputs[0], sp.outputs[1]
    else:
        hu, hv = math_n(N, L, 'ADD', sp.outputs[0], sp.outputs[1]), sp.outputs[2]
    row = math_n(N, L, 'FLOOR', math_n(N, L, 'DIVIDE', hv, tile[1]))
    hu_off = math_n(N, L, 'ADD', hu, math_n(N, L, 'MULTIPLY', math_n(N, L, 'FLOORED_MODULO', row, 2.0), tile[0] * 0.5))
    col_i = math_n(N, L, 'FLOOR', math_n(N, L, 'DIVIDE', hu_off, tile[0]))
    cid = N.new("ShaderNodeCombineXYZ"); L.new(col_i, cid.inputs[0]); L.new(row, cid.inputs[1])
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '3D'; L.new(cid.outputs[0], wn.inputs["Vector"])
    jx = math_n(N, L, 'PINGPONG', hu_off, tile[0] / 2); jz = math_n(N, L, 'PINGPONG', hv, tile[1] / 2)
    joint = maprange(N, L, math_n(N, L, 'MINIMUM', jx, jz), 0.0018, 0.0045, 1.0, 0.0)
    st = node(N, "ShaderNodeMapping"); st.inputs["Scale"].default_value = (2.5, 2.5, 6.0); L.new(vec, st.inputs[0])
    n1 = node(N, "ShaderNodeTexNoise", Scale=1.3, Detail=1.0, Roughness=0.6, Distortion=0.4); L.new(st.outputs[0], n1.inputs[0])
    pores = node(N, "ShaderNodeTexNoise", Scale=160.0, Detail=0.0); L.new(vec, pores.inputs[0])
    pore = maprange(N, L, pores.outputs[0], 0.62, 0.72, 0.0, 1.0)
    base = lin(col); dk = [x * 0.80 for x in base[:3]] + [1]
    c = mixc(N, L, maprange(N, L, n1.outputs[0], 0.35, 0.7), base, dk)
    c = mixc(N, L, math_n(N, L, 'MULTIPLY', wn.outputs["Value"], 0.45), c, [x * 0.88 for x in base[:3]] + [1])
    c = mixc(N, L, math_n(N, L, 'MULTIPLY', pore, 0.45), c, lin("#7d6c55"))
    c = mixc(N, L, joint, c, lin("#4a3f33"))
    if plane == 'wall':     # grime and damp darkening rising from the floor
        gr = node(N, "ShaderNodeTexNoise", Scale=3.0, Detail=3.0); L.new(vec, gr.inputs[0])
        foot = maprange(N, L, math_n(N, L, 'ADD', sp.outputs[2], math_n(N, L, 'MULTIPLY', gr.outputs[0], 0.25)), 0.15, 0.55, 0.45, 0.0)
        c = mixc(N, L, foot, c, lin("#5d4f3e"))
    L.new(c, b.inputs["Base Color"])
    if plane == 'floor':    # worn, polished traffic path with duller edges; soft, broken reflections
        sm = node(N, "ShaderNodeTexNoise", Scale=1.1, Detail=3.0, Roughness=0.65); L.new(vec, sm.inputs[0])
        r = maprange(N, L, sm.outputs[0], 0.3, 0.75, rough - 0.25, rough + 0.12)
        L.new(math_n(N, L, 'MAXIMUM', r, math_n(N, L, 'MULTIPLY', joint, 0.8)), b.inputs["Roughness"])
    if bumpk: bump(N, L, b, math_n(N, L, 'SUBTRACT', math_n(N, L, 'SUBTRACT', 1.0, joint), math_n(N, L, 'MULTIPLY', pore, 0.25)), bumpk, 0.004)
    return m

def simple(name, col, rough=0.5, metal=0.0, coat=0.0, noise_rough=0.0, aniso=0.0, nscale=18.0):
    m, N, L, b = new_mat(name); pr(m, col, rough, metal, coat)
    if aniso: b.inputs["Anisotropic"].default_value = aniso
    if noise_rough:
        nz = node(N, "ShaderNodeTexNoise", Scale=nscale, Detail=2.0); L.new(N.new("ShaderNodeTexCoord").outputs["Object"], nz.inputs[0])
        L.new(maprange(N, L, nz.outputs[0], 0.3, 0.7, rough - noise_rough, rough + noise_rough), b.inputs["Roughness"])
        bump(N, L, b, nz.outputs[0], 0.03, 0.001)
    return m

def leather_mat():
    """aged dark-brown calf binding: fine grain, scuffed lighter patches, rubbed edges"""
    m, N, L, b = new_mat("leather"); pr(m, "#2a1913", 0.48, 0, 0.10)
    b.inputs["Coat Roughness"].default_value = 0.3
    vec = N.new("ShaderNodeTexCoord").outputs["Object"]
    vo = node(N, "ShaderNodeTexVoronoi", Scale=320.0); L.new(vec, vo.inputs["Vector"])
    nz = node(N, "ShaderNodeTexNoise", Scale=9.0, Detail=5.0, Roughness=0.62); L.new(vec, nz.inputs[0])
    scuff = maprange(N, L, nz.outputs[0], 0.56, 0.72, 0.0, 1.0)
    c = mixc(N, L, scuff, lin("#2a1913"), lin("#5a3a28"))
    mot = node(N, "ShaderNodeTexNoise", Scale=2.5, Detail=2.0); L.new(vec, mot.inputs[0])
    c = mixc(N, L, maprange(N, L, mot.outputs[0], 0.4, 0.65, 0.0, 0.4), c, lin("#1a0f0b"))
    L.new(c, b.inputs["Base Color"])
    L.new(maprange(N, L, scuff, 0.0, 1.0, 0.42, 0.75), b.inputs["Roughness"])
    bump(N, L, b, math_n(N, L, 'ADD', vo.outputs["Distance"], math_n(N, L, 'MULTIPLY', scuff, -0.6)), 0.22, 0.0007)
    return m

def paper_layers(N, L, b, tc_vec):
    """shared paper body: warm off-white with fibre mottling, faint foxing, yellowing towards the edges (UV 0..1)"""
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc_vec, sp.inputs[0])
    fib = node(N, "ShaderNodeTexNoise", Scale=180.0, Detail=1.0, Roughness=0.7); L.new(tc_vec, fib.inputs[0])
    mot = node(N, "ShaderNodeTexNoise", Scale=5.0, Detail=3.0); L.new(tc_vec, mot.inputs[0])
    paper = mixc(N, L, maprange(N, L, mot.outputs[0], 0.35, 0.7), lin("#e9dfc8"), lin("#ddd0b2"))
    paper = mixc(N, L, maprange(N, L, fib.outputs[0], 0.45, 0.65, 0.0, 0.25), paper, lin("#cbbb98"))
    eu = math_n(N, L, 'MINIMUM', sp.outputs[0], math_n(N, L, 'SUBTRACT', 1.0, sp.outputs[0]))
    ev = math_n(N, L, 'MINIMUM', sp.outputs[1], math_n(N, L, 'SUBTRACT', 1.0, sp.outputs[1]))
    edge = maprange(N, L, math_n(N, L, 'MINIMUM', eu, math_n(N, L, 'MULTIPLY', ev, 1.4)), 0.0, 0.09, 0.55, 0.0)
    paper = mixc(N, L, edge, paper, lin("#bfa77a"))
    fox = node(N, "ShaderNodeTexNoise", Scale=40.0, Detail=1.0); L.new(tc_vec, fox.inputs[0])
    fx = maprange(N, L, fox.outputs[0], 0.66, 0.74, 0.0, 0.35)
    fxm = maprange(N, L, mot.outputs[0], 0.55, 0.62, 0.0, 1.0)
    paper = mixc(N, L, math_n(N, L, 'MULTIPLY', fx, fxm), paper, lin("#a88a5c"))
    return paper, fib.outputs[0]

def page_mat(name, img_front, img_back=None, translucent=0.30):
    """printed page: image = ink coverage (greeked bars), paper body, slight sheen on ink, back-lit translucency"""
    m, N, L, b = new_mat(name); pr(m, "#e6dcc4", 0.62, 0, 0, 0.35)
    uv = N.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    paper, fib = paper_layers(N, L, b, uv.outputs[0])
    def img_node(path):
        im = bpy.data.images.load(path); im.colorspace_settings.name = 'Non-Color'
        t = N.new("ShaderNodeTexImage"); t.image = im; t.interpolation = 'Linear'; t.extension = 'CLIP'
        L.new(uv.outputs[0], t.inputs[0]); return t.outputs["Color"]
    ink = img_node(img_front)
    if img_back:
        geo = N.new("ShaderNodeNewGeometry")
        fl = N.new("ShaderNodeVectorMath"); fl.operation = 'MULTIPLY_ADD'; L.new(uv.outputs[0], fl.inputs[0])
        fl.inputs[1].default_value = (-1, 1, 1); fl.inputs[2].default_value = (1, 0, 0)
        im2 = bpy.data.images.load(img_back); im2.colorspace_settings.name = 'Non-Color'
        t2 = N.new("ShaderNodeTexImage"); t2.image = im2; t2.interpolation = 'Linear'; t2.extension = 'CLIP'
        L.new(fl.outputs[0], t2.inputs[0])
        ink = mixc(N, L, geo.outputs["Backfacing"], ink, t2.outputs["Color"])
    sp = N.new("ShaderNodeSeparateColor"); L.new(ink, sp.inputs[0])
    inkv = math_n(N, L, 'MULTIPLY', sp.outputs[0], 0.92)
    col = mixc(N, L, inkv, paper, lin("#2b2420"))
    L.new(col, b.inputs["Base Color"])
    L.new(maprange(N, L, inkv, 0.0, 1.0, 0.66, 0.42), b.inputs["Roughness"])
    if translucent:
        out = [n for n in N if n.bl_idname == "ShaderNodeOutputMaterial"][0]
        tr = N.new("ShaderNodeBsdfTranslucent"); L.new(mixc(N, L, 0.25, col, lin("#f3d9a8")), tr.inputs["Color"])
        mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = translucent
        L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs["Surface"])
    return m

def page_edge_mat():
    """the fore-edge / head / tail of the page block: thousands of leaves as fine lines, grimy, slightly uneven"""
    m, N, L, b = new_mat("page_edges"); pr(m, "#d8cba8", 0.75, 0, 0, 0.3)
    uv = N.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], sp.inputs[0])
    # v = depth through the block (0 bottom .. 1 top); u = position along the edge
    wn = node(N, "ShaderNodeTexNoise", Scale=1.0, Detail=1.0)
    cxyz = N.new("ShaderNodeCombineXYZ")
    L.new(math_n(N, L, 'MULTIPLY', sp.outputs[0], 6.0), cxyz.inputs[0]); L.new(math_n(N, L, 'MULTIPLY', sp.outputs[1], 520.0), cxyz.inputs[1])
    L.new(cxyz.outputs[0], wn.inputs[0])
    lines = maprange(N, L, wn.outputs[0], 0.3, 0.7)
    grime = node(N, "ShaderNodeTexNoise", Scale=4.0, Detail=3.0); L.new(uv.outputs[0], grime.inputs[0])
    c = mixc(N, L, lines, lin("#cbbd98"), lin("#e3d8bb"))
    c = mixc(N, L, maprange(N, L, grime.outputs[0], 0.45, 0.7, 0.0, 0.5), c, lin("#9c8761"))
    L.new(c, b.inputs["Base Color"])
    bump(N, L, b, lines, 0.25, 0.0003)
    return m

def ribbon_mat():
    """woven silk ribbon, gold: anisotropic sheen along the weave, faint ribs"""
    m, N, L, b = new_mat("ribbon"); pr(m, "#d9b13b", 0.36, 0.0, 0.0, 0.7)
    b.inputs["Base Color"].default_value = [x * 0.42 for x in lin("#d9b13b")[:3]] + [1]
    b.inputs["Sheen Weight"].default_value = 0.35; b.inputs["Sheen Tint"].default_value = lin("#ffe7a0")
    b.inputs["Sheen Roughness"].default_value = 0.35
    b.inputs["Anisotropic"].default_value = 0.7
    uv = N.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    tg = N.new("ShaderNodeTangent"); tg.direction_type = 'UV_MAP'; tg.uv_map = "UVMap"; L.new(tg.outputs[0], b.inputs["Tangent"])
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], sp.inputs[0])
    rib = math_n(N, L, 'SINE', math_n(N, L, 'MULTIPLY', sp.outputs[1], 2 * math.pi * 26.0))
    bump(N, L, b, rib, 0.12, 0.0002)
    return m

def emissive(name, col, strength, base="#111111"):
    m, N, L, b = new_mat(name); pr(m, base, 0.35)
    b.inputs["Emission Color"].default_value = lin(col) if isinstance(col, str) else col
    b.inputs["Emission Strength"].default_value = strength
    return m

def mashrabiya_mat():
    """bronze-finished timber/metal strapwork; holes are true alpha so the sun casts the real pattern"""
    m, N, L, b = new_mat("mashrabiya"); pr(m, "#4a3524", 0.5, 0.4)
    img = bpy.data.images.load(MASH_PNG); img.colorspace_settings.name = 'Non-Color'
    tc = N.new("ShaderNodeTexCoord"); mp = node(N, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / 0.42,) * 3
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sp.inputs[0])
    yz = N.new("ShaderNodeCombineXYZ"); L.new(sp.outputs[1], yz.inputs[0]); L.new(sp.outputs[2], yz.inputs[1])
    L.new(yz.outputs[0], mp.inputs[0])
    it = N.new("ShaderNodeTexImage"); it.image = img; it.interpolation = 'Linear'; L.new(mp.outputs[0], it.inputs[0])
    L.new(maprange(N, L, it.outputs["Color"], 0.35, 0.65), b.inputs["Alpha"])
    try: m.surface_render_method = 'DITHERED'
    except Exception: pass
    return m

# ================================================================== geometry helpers
def mesh_obj(name, verts, faces, mats, mat_idx=None, uvs=None, smooth_=False, loc=None, matrix=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    for mt in mats: me.materials.append(mt)
    if mat_idx is not None: me.polygons.foreach_set('material_index', np.asarray(mat_idx, np.int32))
    if uvs is not None:
        lay = me.uv_layers.new(name="UVMap")
        loops = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', loops)
        lay.data.foreach_set('uv', np.asarray(uvs, np.float32)[loops].ravel())
    if smooth_: me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool))
    me.update()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if matrix is not None: o.matrix_world = matrix
    if loc is not None: o.location = loc
    return o

def add_bevel(o, width, segs=2, angle=40):
    bv = o.modifiers.new("bevel", 'BEVEL'); bv.width = width; bv.segments = segs; bv.limit_method = 'ANGLE'
    bv.angle_limit = math.radians(angle)
    for p in o.data.polygons: p.use_smooth = True
    try: o.modifiers.new("wn", 'WEIGHTED_NORMAL').keep_sharp = True
    except Exception: pass
    return o

def box(name, c, size, mat, bevel=0.0, matrix=None, rot=(0, 0, 0), segs=2):
    bm = bmesh.new()
    M = Matrix.Translation(Vector(c)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*size, 1))
    bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if matrix is not None: o.matrix_world = matrix
    if bevel: add_bevel(o, bevel, segs)
    return o

def prism(name, bottom, top, mat, bevel=0.0):
    """8-vertex hexahedron from 4 bottom + 4 top corners (counter-clockwise from above)"""
    v = list(bottom) + list(top)
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = mesh_obj(name, v, f, [mat])
    if bevel: add_bevel(o, bevel)
    return o

def plane_obj(name, verts, mat):
    return mesh_obj(name, verts, [list(range(len(verts)))], [mat])

# ================================================================== materials
M_WALNUT = wood_mat("walnut")
M_WALNUT_V = wood_mat("walnut_vert", scale=(14.0, 9.0, 1.6))      # grain running vertically (column, carcass sides)
M_FLOOR = stone_mat("floor_limestone", "#bfa985", (0.9, 0.9), 0.40, 'floor', 0.0)
M_WALL = stone_mat("wall_limestone", "#b39c7a", (1.1, 0.55), 0.7, 'wall', 0.0)
M_LEATHER = leather_mat()
M_BRONZE = simple("bronze", "#5e4129", 0.38, 1.0, noise_rough=0.1)
M_CEIL = wood_mat("ceiling_timber", dark="#1d120b", light="#2e1d12", rough=0.7, coat=0.0)
M_PLASTER = simple("plaster", "#bfae95", 0.9, noise_rough=0.05, nscale=4.0)
M_SAND = simple("sand_ground", "#c49e70", 0.9)
M_MASH = mashrabiya_mat()
M_PAGE_L = page_mat("page_left", PAGES["left"], translucent=0.0)
M_PAGE_RU = page_mat("page_right_under", PAGES["right_under"], translucent=0.0)
M_PAGE_TOP = page_mat("page_lift", PAGES["right_top"], PAGES["back"], translucent=0.32)
M_PAGE_TOP2 = page_mat("page_lift2", PAGES["right_under"], PAGES["left"], translucent=0.32)
M_EDGE = page_edge_mat()
M_RIBBON = ribbon_mat()
M_HEADBAND = simple("headband", "#6b5a3a", 0.55, 0.0, noise_rough=0.1, nscale=300.0)
M_LAMP = emissive("lamp_warm", (1.0, 0.72, 0.45, 1), 9.0, base="#2a2018")
M_MOTE = simple("dust", "#efe6d2", 0.9)
for _m in (M_LAMP,):
    _m.cycles.emission_sampling = 'NONE'

# ================================================================== room: a quiet limestone hall
plane_obj("floor", [(ROOM_X0, ROOM_Y0, 0), (ROOM_X1, ROOM_Y0, 0), (ROOM_X1, ROOM_Y1, 0), (ROOM_X0, ROOM_Y1, 0)], M_FLOOR)
plane_obj("ceiling", [(ROOM_X0, ROOM_Y0, ROOM_Z), (ROOM_X0, ROOM_Y1, ROOM_Z), (ROOM_X1, ROOM_Y1, ROOM_Z), (ROOM_X1, ROOM_Y0, ROOM_Z)], M_PLASTER)
for i, y in enumerate(np.arange(ROOM_Y0 + 0.4, ROOM_Y1, 1.1)):       # heavy timber beams
    box("beam_%d" % i, (0.1, float(y), ROOM_Z - 0.14), (ROOM_X1 - ROOM_X0, 0.2, 0.28), M_CEIL, bevel=0.01)
# west wall (sun side): three tall openings with mashrabiya screens, stone piers between
OPEN_Z0, OPEN_Z1 = 0.45, 3.5
OPENINGS = [(-2.3, -0.9), (-0.35, 1.25), (1.8, 3.4)]
WX = ROOM_X0
edges = [ROOM_Y0] + [v for o in OPENINGS for v in o] + [ROOM_Y1]
for i in range(0, len(edges), 2):
    y0, y1 = edges[i], edges[i + 1]
    box("wpier_%d" % i, (WX - 0.25, (y0 + y1) / 2, ROOM_Z / 2), (0.5, y1 - y0, ROOM_Z), M_WALL)
for i, (y0, y1) in enumerate(OPENINGS):
    box("wsill_%d" % i, (WX - 0.25, (y0 + y1) / 2, OPEN_Z0 / 2), (0.5, y1 - y0, OPEN_Z0), M_WALL)
    box("wlint_%d" % i, (WX - 0.25, (y0 + y1) / 2, (OPEN_Z1 + ROOM_Z) / 2), (0.5, y1 - y0, ROOM_Z - OPEN_Z1), M_WALL)
    # timber frame around the screen
    for (cy, cz, sy, sz) in (((y0 + y1) / 2, OPEN_Z0 + 0.03, y1 - y0, 0.06), ((y0 + y1) / 2, OPEN_Z1 - 0.03, y1 - y0, 0.06),
                             (y0 + 0.03, (OPEN_Z0 + OPEN_Z1) / 2, 0.06, OPEN_Z1 - OPEN_Z0), (y1 - 0.03, (OPEN_Z0 + OPEN_Z1) / 2, 0.06, OPEN_Z1 - OPEN_Z0)):
        box("wframe_%d_%.2f_%.2f" % (i, cy, cz), (WX - 0.12, cy, cz), (0.09, sy, sz), M_CEIL, bevel=0.006)
    plane_obj("screen_%d" % i, [(WX - 0.12, y0, OPEN_Z0), (WX - 0.12, y1, OPEN_Z0), (WX - 0.12, y1, OPEN_Z1), (WX - 0.12, y0, OPEN_Z1)], M_MASH)
plane_obj("outside_ground", [(-60, -60, -0.3), (WX - 0.6, -60, -0.3), (WX - 0.6, 60, -0.3), (-60, 60, -0.3)], M_SAND)
# east and south walls (plain limestone), north wall with a deep doorway to a dim corridor
box("east_wall", (ROOM_X1 + 0.25, (ROOM_Y0 + ROOM_Y1) / 2, ROOM_Z / 2), (0.5, ROOM_Y1 - ROOM_Y0, ROOM_Z), M_WALL)
box("south_wall", ((ROOM_X0 + ROOM_X1) / 2, ROOM_Y0 - 0.25, ROOM_Z / 2), (ROOM_X1 - ROOM_X0 + 1.0, 0.5, ROOM_Z), M_WALL)
DX0, DX1, DZ1 = -1.25, -0.15, 2.75
box("north_wall_a", ((ROOM_X0 + DX0) / 2 - 0.25, ROOM_Y1 + 0.3, ROOM_Z / 2), (DX0 - ROOM_X0 + 0.5, 0.6, ROOM_Z), M_WALL)
box("north_wall_b", ((DX1 + ROOM_X1) / 2 + 0.25, ROOM_Y1 + 0.3, ROOM_Z / 2), (ROOM_X1 - DX1 + 0.5, 0.6, ROOM_Z), M_WALL)
box("north_wall_c", ((DX0 + DX1) / 2, ROOM_Y1 + 0.3, (DZ1 + ROOM_Z) / 2), (DX1 - DX0, 0.6, ROOM_Z - DZ1), M_WALL)
# corridor beyond the doorway
box("corr_floor", ((DX0 + DX1) / 2, ROOM_Y1 + 2.5, -0.05), (2.6, 4.4, 0.1), M_FLOOR)
box("corr_left", (DX0 - 0.55, ROOM_Y1 + 2.5, 1.6), (0.3, 4.4, 3.2), M_WALL)
box("corr_right", (DX1 + 0.55, ROOM_Y1 + 2.5, 1.6), (0.3, 4.4, 3.2), M_WALL)
box("corr_end", ((DX0 + DX1) / 2, ROOM_Y1 + 4.6, 1.6), (2.6, 0.3, 3.2), M_WALL)
box("corr_ceil", ((DX0 + DX1) / 2, ROOM_Y1 + 2.5, 3.0), (2.6, 4.4, 0.1), M_PLASTER)
# pilasters on the east and north walls (stone, stepped) so the walls are not flat sheets
for i, y in enumerate((-1.6, 1.0, 3.6)):
    box("pil_e_%d" % i, (ROOM_X1 - 0.09, y, ROOM_Z / 2), (0.18, 0.5, ROOM_Z), M_WALL, bevel=0.01)
    box("pil_e_base_%d" % i, (ROOM_X1 - 0.12, y, 0.18), (0.24, 0.6, 0.36), M_WALL, bevel=0.012)
for i, x in enumerate((-1.95, 0.55, 1.9)):
    box("pil_n_%d" % i, (x, ROOM_Y1 - 0.09, ROOM_Z / 2), (0.5, 0.18, ROOM_Z), M_WALL, bevel=0.01)
    box("pil_n_base_%d" % i, (x, ROOM_Y1 - 0.12, 0.18), (0.6, 0.24, 0.36), M_WALL, bevel=0.012)
box("door_lintel", ((DX0 + DX1) / 2, ROOM_Y1 - 0.04, DZ1 + 0.12), (DX1 - DX0 + 0.4, 0.12, 0.24), M_WALL, bevel=0.01)
# a stone bench along the west wall under the screens
box("bench", (WX + 0.25, 0.4, 0.22), (0.45, 5.4, 0.08), M_WALL, bevel=0.01)
for y in (-2.0, 0.4, 2.8):
    box("bench_leg_%.1f" % y, (WX + 0.25, y, 0.09), (0.36, 0.18, 0.18), M_WALL, bevel=0.008)
# wall lantern down the corridor (a warm practical; seen only as soft bokeh)
box("lantern", ((DX0 + DX1) / 2 + 0.45, ROOM_Y1 + 3.2, 1.9), (0.12, 0.12, 0.2), M_LAMP)

# ================================================================== the lectern (walnut)
def dpt(x, y, z):
    return MD @ Vector((x, y, z))
box("desk_board", (0, 0, -BT / 2), (BW, BD, BT), M_WALNUT, bevel=0.004, matrix=MD)
box("desk_ledge", (0, -BD / 2 + LEDGE_T / 2, LEDGE_H / 2), (BW - 0.02, LEDGE_T, LEDGE_H), M_WALNUT, bevel=0.004, matrix=MD)
# a carved edge moulding under the board front
box("desk_mould", (0, -BD / 2 + 0.012, -BT - 0.009), (BW - 0.04, 0.026, 0.018), M_WALNUT, bevel=0.005, matrix=MD)
# carcass: a box whose top follows the slope
CX0, CX1, CY0, CY1, CZ0 = -0.31, 0.31, -0.19, 0.20, 0.90
def under_board(y):
    return (MD @ Vector((0, 0, -BT))).z + (y - (MD @ Vector((0, 0, -BT))).y) * math.tan(TILT)
prism("carcass", [(CX0, CY0, CZ0), (CX1, CY0, CZ0), (CX1, CY1, CZ0), (CX0, CY1, CZ0)],
      [(CX0, CY0, under_board(CY0)), (CX1, CY0, under_board(CY0)), (CX1, CY1, under_board(CY1)), (CX0, CY1, under_board(CY1))], M_WALNUT_V, bevel=0.005)
# raised front panel and a frame moulding on the carcass front
box("carcass_panel", (0, CY0 - 0.006, (CZ0 + under_board(CY0)) / 2 - 0.005), (0.48, 0.012, under_board(CY0) - CZ0 - 0.07), M_WALNUT_V, bevel=0.004)
box("carcass_skirt", (0, (CY0 + CY1) / 2, CZ0 - 0.012), (0.66, 0.43, 0.024), M_WALNUT, bevel=0.006)
# column (chamfered, with a collar) and stepped base
box("column", (0, 0.005, 0.50), (0.15, 0.15, 0.80), M_WALNUT_V, bevel=0.018, segs=1)
box("collar_top", (0, 0.005, 0.86), (0.2, 0.2, 0.05), M_WALNUT, bevel=0.008)
box("collar_bot", (0, 0.005, 0.135), (0.2, 0.2, 0.05), M_WALNUT, bevel=0.008)
box("base_1", (0, 0.005, 0.055), (0.56, 0.46, 0.07), M_WALNUT, bevel=0.012)
box("base_2", (0, 0.005, 0.10), (0.42, 0.34, 0.03), M_WALNUT, bevel=0.008)
for sx in (-1, 1):
    for sy in (-1, 1):
        box("foot_%d_%d" % (sx, sy), (sx * 0.24, 0.005 + sy * 0.19, 0.01), (0.07, 0.07, 0.02), M_BRONZE, bevel=0.004)

# ================================================================== the book
def build_board(side):
    """cover board (leather over board): tilted plate from the spine edge to the fore-edge"""
    xs = np.array([XS, XS + WC]) * side
    v = []
    for y in (0.0, HC):
        for x in xs:
            zt = float(zb_top(x)); v += [(x, y, zt - CT), (x, y, zt)]
    # vertex order: y0: (xa,bot),(xa,top),(xb,bot),(xb,top); y1 same
    f = [(0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6), (0, 1, 3, 2), (4, 6, 7, 5)]
    o = mesh_obj("board_%d" % side, v, f, [M_LEATHER], matrix=MBK)
    for p in o.data.polygons: p.use_smooth = False
    add_bevel(o, 0.0012, 2, 30)
    return o

def build_block(side, top_mat, nx=56):
    """page block: curved top surface (UV = page), fore-edge and head/tail faces (UV = along, depth)"""
    us = np.linspace(0, 1, nx) ** 1.6                       # denser near the gutter where it curves
    xs = side * (X0 + us * PW)
    zt = zb_top(xs) + prof(xs); zb = zb_top(np.where(np.abs(xs) < XS, XS, np.abs(xs)))
    zb = np.minimum(zb, zt - 0.0005)
    y0, y1 = YBLK, YBLK + PH
    V, F, MI, UV = [], [], [], []
    def addv(p, uv): V.append(p); UV.append(uv); return len(V) - 1
    # top surface
    ny = 6
    ys = np.linspace(y0, y1, ny)
    idx = [[addv((xs[i], ys[j], zt[i]), ((us[i] if side > 0 else 1 - us[i]), (ys[j] - y0) / PH)) for j in range(ny)] for i in range(nx)]
    for i in range(nx - 1):
        for j in range(ny - 1):
            q = (idx[i][j], idx[i + 1][j], idx[i + 1][j + 1], idx[i][j + 1])
            F.append(q if side > 0 else q[::-1]); MI.append(0)
    # head and tail faces: strips between bottom and top along x; uv = (x along, depth)
    for (yy, flip) in ((y0, False), (y1, True)):
        nd = 4
        g = [[addv((xs[i], yy, zb[i] + (zt[i] - zb[i]) * k / nd), (us[i], k / nd)) for k in range(nd + 1)] for i in range(nx)]
        for i in range(nx - 1):
            for k in range(nd):
                q = (g[i][k], g[i][k + 1], g[i + 1][k + 1], g[i + 1][k])
                if (side > 0) == flip: q = q[::-1]
                F.append(q); MI.append(1)
    # fore-edge
    nd = 6; i = nx - 1
    g = [[addv((xs[i], ys[j], zb[i] + (zt[i] - zb[i]) * k / nd), ((ys[j] - y0) / PH, k / nd)) for k in range(nd + 1)] for j in range(ny)]
    for j in range(ny - 1):
        for k in range(nd):
            q = (g[j][k], g[j + 1][k], g[j + 1][k + 1], g[j][k + 1])
            F.append(q if side > 0 else q[::-1]); MI.append(1)
    o = mesh_obj("block_%d" % side, V, F, [top_mat, M_EDGE], MI, UV, smooth_=True, matrix=MBK)
    return o

build_board(1); build_board(-1)
build_block(1, M_PAGE_RU); build_block(-1, M_PAGE_L)
# rounded leather back (spine) under the gutter: a hollow arc between the boards' inner edges
def build_spine():
    n = 24; V = []; F = []
    for j, y in enumerate((0.0, HC)):
        for i in range(n + 1):
            a = math.pi * i / n
            x = -XS * math.cos(a); z = float(zb_top(XS)) - CT - (float(zb_top(XS)) - CT - 0.0008) * math.sin(a)
            V.append((x, y, z))
    for i in range(n):
        F.append((i, i + 1, n + 1 + i + 1, n + 1 + i))
    o = mesh_obj("spine", V, F, [M_LEATHER], smooth_=True, matrix=MBK)
    s = o.modifiers.new("solid", 'SOLIDIFY'); s.thickness = 0.0025
    return o
build_spine()
# headbands at both ends of the gutter (little woven rolls)
for yy in (YBLK - 0.0012, YBLK + PH + 0.0012):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.0018, radius2=0.0018, depth=0.024,
                                            matrix=Matrix.Translation((0, yy, float(zb_top(XS)) - 0.001)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'))
    me = bpy.data.meshes.new("headband"); bm.to_mesh(me); bm.free(); me.materials.append(M_HEADBAND)
    o = bpy.data.objects.new("headband", me); sc.collection.objects.link(o); o.matrix_world = MBK

# ------------------------------------------------------------------ lifting pages (rebuilt every frame)
NU, NV = 44, 14
S_U = np.linspace(0, 1, NU) ** 1.35
def rest_curve():
    xs = X0 + np.linspace(0, 1, 400) * PW
    zs = zb_top(xs) + prof(xs)
    ds = np.hypot(np.diff(xs), np.diff(zs)); s = np.concatenate([[0], np.cumsum(ds)])
    th = np.arctan2(np.gradient(zs), np.gradient(xs))
    return xs, zs, s, th
RX, RZ, RS, RTH = rest_curve()
SLEN = PW            # each leaf is exactly page-width long; the rest curve is slightly longer, fine

def page_shape(lift, twist, flutter, ph, z_off, lag):
    """vertices (NU*NV, 3) of a leaf hinged at the gutter: rest shape + lift that bends in the hinge zone,
    a lagging tip (air under the leaf), head corner leading (twist) and a travelling ripple (flutter)."""
    s = S_U * SLEN
    th_r = np.interp(s, RS, RTH)
    x0, z0 = RX[0], RZ[0] + z_off
    P = np.zeros((NU, NV, 3))
    vs = np.linspace(0, 1, NV)
    for j, v in enumerate(vs):
        Lv = lift * (1.0 + twist * (v - 0.3))
        g = smooth(0.010, 0.05, s)
        tip = -lag * Lv * smooth(0.06, SLEN, s) ** 1.5
        rip = flutter * np.sin(2 * math.pi * (s / SLEN) * 1.3 - ph * 3.0 + v * 1.4) * smooth(0.03, 0.12, s)
        th = th_r + Lv * g + tip + rip
        dx = np.cos(th[:-1] * 0.5 + th[1:] * 0.5) * np.diff(s); dz = np.sin(th[:-1] * 0.5 + th[1:] * 0.5) * np.diff(s)
        x = x0 + np.concatenate([[0], np.cumsum(dx)]); z = z0 + np.concatenate([[0], np.cumsum(dz)])
        P[:, j, 0] = x; P[:, j, 1] = YBLK + 0.0006 + v * (PH - 0.0012); P[:, j, 2] = z
    return P.reshape(-1, 3)

def make_leaf(name, mat):
    V = page_shape(0, 0, 0, 0, 0.0004, 0)
    F = [(i * NV + j, (i + 1) * NV + j, (i + 1) * NV + j + 1, i * NV + j + 1) for i in range(NU - 1) for j in range(NV - 1)]
    UV = [(S_U[i], j / (NV - 1)) for i in range(NU) for j in range(NV)]
    return mesh_obj(name, V, F, [mat], None, UV, smooth_=True, matrix=MBK)
LEAF1 = make_leaf("leaf_lift", M_PAGE_TOP)
LEAF2 = make_leaf("leaf_stir", M_PAGE_TOP2)

def bump_c(ph, centre, width_pow=2.0):
    """periodic smooth bump in [0,1], peak at phase `centre`"""
    return ((1 + math.cos(ph - centre)) / 2) ** width_pow

def leaf_params(ph):
    # leaf 1: lifts in the draught, hangs near 65 degrees around mid-clip, settles back; small extra puffs
    l1 = 1.12 * bump_c(ph, math.pi, 2.2) + 0.05 * bump_c(ph, math.pi * 0.45, 6) + 0.035 * bump_c(ph, math.pi * 1.6, 8)
    # leaf 2 (the one beneath): only stirs as leaf 1 lifts away and lets the air under it
    l2 = 0.16 * bump_c(ph, math.pi * 0.95, 4.0) + 0.05 * bump_c(ph, math.pi * 1.35, 6)
    return l1, l2

# ------------------------------------------------------------------ ribbon marker (rebuilt every frame)
RIB_W = 0.0065
NR_LIE, NR_OVER, NR_FREE = 22, 10, 30
FREE_LEN = 0.085
def ribbon_points(ph):
    """centre points + width vectors (world) for the ribbon: lies in the gutter from head to tail, rolls over the
    tail of the block and the ledge, then hangs free below the desk edge and swings/twists in the draught"""
    P, Wv = [], []
    gx = -0.034
    zg = float(zb_top(gx) + prof(gx)) + 0.0007
    # lying in the gutter (book frame), slight lift near the tail where the draught catches it
    for k in range(NR_LIE):
        t = k / (NR_LIE - 1)
        y = YBLK + PH * 0.86 * (1 - t) + 0.004
        lift = 0.0018 * smooth(0.7, 1.0, t) * (0.6 + 0.4 * math.sin(ph + 0.6))
        P.append(MBK @ Vector((gx + 0.0025 * math.sin(5 * t + 0.4), y, zg + lift))); Wv.append((MBK.to_3x3() @ Vector((1, 0, 0))))
    # over the tail of the block, down onto the ledge top, over its front edge (desk frame)
    ztail = zg; yl = YBLK
    pts = [(yl - 0.002, ztail - 0.002), (yl - 0.005, ztail - 0.006), (yl - 0.008, LEDGE_H + 0.0012),
           (-0.004, LEDGE_H + 0.0012), (-0.012, LEDGE_H + 0.0012), (-0.0195, LEDGE_H + 0.0004),
           (-0.0213, LEDGE_H - 0.004), (-0.0213, LEDGE_H - 0.015), (-0.0213, -0.010), (-0.0213, -0.022)]
    for (yy, zz) in pts[:NR_OVER]:
        P.append(MBK @ Vector((gx, yy, zz))); Wv.append((MBK.to_3x3() @ Vector((1, 0, 0))))
    # free hang (world frame): gravity plus draught sway and twist, all periodic
    p = P[-1].copy()
    ds = FREE_LEN / NR_FREE
    for k in range(NR_FREE):
        s = (k + 1) / NR_FREE
        ax = 0.10 * s + (s ** 1.2) * (0.30 * math.sin(ph) + 0.10 * math.sin(2 * ph + 0.7) + 0.04 * math.sin(3 * ph + 2.0))
        ay = 0.32 * (1 - s) ** 3 * 1.0 - (s ** 1.3) * (0.10 + 0.07 * math.sin(ph + 1.3) + 0.03 * math.sin(2 * ph + 0.2))
        d = Vector((math.sin(ax), -math.sin(-ay) if False else math.sin(ay), -1.0)).normalized()
        p = p + d * ds
        tw = s * (0.9 * math.sin(ph + 0.4) + 0.3 * math.sin(2 * ph + 1.1))
        wv = Vector((math.cos(tw), math.sin(tw) * 0.9, 0.0))
        wv = (wv - d * wv.dot(d)).normalized()
        P.append(p.copy()); Wv.append(wv)
    return P, Wv

def ribbon_verts(ph):
    P, Wv = ribbon_points(ph)
    V = []
    for p, w in zip(P, Wv):
        V.append(p - w * RIB_W / 2); V.append(p + w * RIB_W / 2)
    return np.array([tuple(v) for v in V])

def make_ribbon():
    V = ribbon_verts(0.0); n = len(V) // 2
    F = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n - 1)]
    UV = [(k % 2, (k // 2) / (n - 1) * 14.0) for k in range(len(V))]
    o = mesh_obj("ribbon", V, F, [M_RIBBON], None, UV, smooth_=True)
    so = o.modifiers.new("solid", 'SOLIDIFY'); so.thickness = 0.0004; so.offset = 0.0
    return o
RIBBON = make_ribbon()

def set_verts(obj, V):
    me = obj.data; me.vertices.foreach_set('co', np.asarray(V, np.float32).ravel()); me.update()

# ------------------------------------------------------------------ dust motes drifting through the sun
rng = np.random.default_rng(5)
NM = 0
MOTE_BASE = np.stack([rng.uniform(-0.75, 0.55, NM), rng.uniform(-0.35, 0.9, NM), rng.uniform(1.12, 1.75, NM)], 1)
MOTE_PH = rng.uniform(0, 2 * math.pi, (NM, 3)); MOTE_R = rng.uniform(0.01, 0.035, (NM, 3)); MOTE_SZ = rng.uniform(0.0003, 0.0007, NM)
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
mote_me = bpy.data.meshes.new("mote"); bm.to_mesh(mote_me); bm.free(); mote_me.materials.append(M_MOTE)
MOTES = []
for i in range(NM):
    o = bpy.data.objects.new("mote_%d" % i, mote_me); sc.collection.objects.link(o); o.scale = (MOTE_SZ[i],) * 3
    o.visible_shadow = False
    MOTES.append(o)
def mote_pos(i, ph):
    b = MOTE_BASE[i]; r = MOTE_R[i]; q = MOTE_PH[i]
    return (b[0] + r[0] * math.sin(ph + q[0]) + 0.01 * math.sin(2 * ph + q[1]),
            b[1] + r[1] * math.sin(ph + q[1]),
            b[2] + r[2] * math.sin(ph + q[2]) + 0.006 * math.sin(3 * ph + q[0]))

# ================================================================== lighting
def light(name, kind, loc, energy, col, size=1.0, size_y=None, rot=(0, 0, 0)):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = col[:3]
    if kind == 'AREA':
        ld.shape = 'RECTANGLE'; ld.size = size; ld.size_y = size_y or size
    o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot
    o.visible_camera = False
    return o, ld

def sun_dir(ph):
    az = SUN_AZ + D(0.55) * math.sin(ph)          # the pattern crawls a few cm across the pages and back
    el = SUN_EL + D(0.25) * math.sin(ph + 1.0)
    return Vector((-math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
sun, sld = light("sun", 'SUN', (0, 0, 10), 9.5, (1.0, 0.60, 0.30))
sld.angle = D(0.3)
# indigo ambient from the ceiling (keeps shadows in the brand), warm-white practical down the corridor
_fo, _ = light("indigo_fill", 'AREA', (0.8, -0.5, ROOM_Z - 0.35), 40.0, lin("#4c46c8"), 5.0, 7.0)
_fo.visible_glossy = False
# sky through the screens: portal-like area lights just inside each opening (cheaper than sampling the world
# through the alpha screens); the world itself is seen only by camera and glossy rays
for _i, (_y0, _y1) in [(1, OPENINGS[1])]:
    _so, _ = light("skyport_%d" % _i, 'AREA', (WX + 0.02, (_y0 + _y1) / 2, (OPEN_Z0 + OPEN_Z1) / 2), 22.0, lin("#9fb8e8"),
                   OPEN_Z1 - OPEN_Z0, _y1 - _y0, rot=(0, D(-90), 0)); _.energy = 40.0
    _so.visible_glossy = False
# stand-in for the warm light bouncing off the sunlit floor pools and wall back onto the book (diffuse bounces are off)
_wb, _wbl = light("warm_bounce", 'SPOT', (0.9, -1.1, 1.7), 30.0, (1.0, 0.70, 0.44))
_wbl.spot_size = D(34); _wbl.spot_blend = 1.0; _wbl.shadow_soft_size = 0.5
_wb.rotation_euler = (MBK @ Vector((0, PH / 2, 0)) - _wb.location).to_track_quat('-Z', 'Y').to_euler()
_wb.visible_glossy = False
light("corridor", 'AREA', ((DX0 + DX1) / 2, ROOM_Y1 + 2.6, 2.85), 90.0, (1.0, 0.72, 0.48), 0.8, 2.0)
# soft warm bounce from the sunlit floor pools onto the lectern underside (cheap stand-in for a 2nd bounce)


w = bpy.data.worlds.new("sky"); sc.world = w
try: w.use_nodes = True
except Exception: pass
WN, WL = w.node_tree.nodes, w.node_tree.links; WN.clear()
_tc = WN.new("ShaderNodeTexCoord"); _sp = WN.new("ShaderNodeSeparateXYZ"); WL.new(_tc.outputs["Generated"], _sp.inputs[0])
_ramp = WN.new("ShaderNodeValToRGB"); WL.new(_sp.outputs[2], _ramp.inputs[0])
_ramp.color_ramp.elements[0].position = 0.0; _ramp.color_ramp.elements[0].color = (1.0, 0.70, 0.42, 1)
_ramp.color_ramp.elements[1].position = 0.45; _ramp.color_ramp.elements[1].color = (0.45, 0.58, 0.85, 1)
class _Sky: outputs = [_ramp.outputs[0]]
sky = _Sky
bg = WN.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = 2.2
try: w.visibility.diffuse = False; w.visibility.shadow = False
except Exception: pass
WL.new(sky.outputs[0], bg.inputs[0]); out = WN.new("ShaderNodeOutputWorld"); WL.new(bg.outputs[0], out.inputs[0])
ms = w.mist_settings; ms.start = 0.6; ms.depth = 7.5; ms.falloff = 'QUADRATIC'

# ================================================================== camera: closed dolly ellipse, push-in to the page edge
cam_d = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam_d.lens = 50.0; cam_d.sensor_width = 36.0; cam_d.clip_start = 0.05; cam_d.clip_end = 100
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 2.0; cam_d.dof.aperture_blades = 8; cam_d.dof.aperture_rotation = 0.2
BOOK_C = MBK @ Vector((0.0, PH * 0.45, 0.03))
SPINE_P = MBK @ Vector((0.0, PH * 0.62, float(zb_top(X0)) + 0.005))
RIB_P = MBK @ Vector((-0.034, 0.02, LEDGE_H + 0.01))
EDGE_P = MBK @ Vector((PW * 0.62, PH * 0.30, T_BLOCK + 0.012))
AZ0, AZ_A = D(24.0), D(9.0)
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF
    w_in = (1 - math.cos(ph)) / 2                          # 0 at frame 1 (wide), 1 at frame 151 (close)
    d = 1.30 - 0.78 * w_in
    az = AZ0 + AZ_A * math.sin(ph) - D(6) * w_in
    tgt = BOOK_C.lerp(EDGE_P.lerp(RIB_P, 0.45), w_in * 0.85)
    p = tgt + Vector((d * math.sin(az), -d * math.cos(az), 0.0))
    p.z = 1.21 + 0.15 * w_in + 0.012 * math.sin(2 * ph)
    focus = SPINE_P.lerp(RIB_P, smooth(0.15, 0.85, w_in).item())
    return p, tgt, focus, ph
for f in range(-2, NF + 4):
    p, t, fc, ph = cam_at(f)
    cam.location = p; cam.rotation_euler = (t - p).to_track_quat('-Z', 'Y').to_euler()
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
    fwd = (t - p).normalized()
    cam_d.dof.focus_distance = (fc - p).dot(fwd); cam_d.dof.keyframe_insert("focus_distance", frame=f)
    for i, o in enumerate(MOTES):
        o.location = mote_pos(i, ph); o.keyframe_insert("location", frame=f)
    sun.rotation_euler = sun_dir(ph).to_track_quat('Z', 'Y').to_euler(); sun.keyframe_insert("rotation_euler", frame=f)

def bake_modifiers():
    dg = bpy.context.evaluated_depsgraph_get()
    for o in list(sc.objects):
        if o.type != 'MESH' or not o.modifiers or o in (RIBBON,): continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        o.modifiers.clear(); old = o.data; o.data = me
        if old.users == 0: bpy.data.meshes.remove(old)
bake_modifiers()

def pose(f):
    ph = 2 * math.pi * (f - 1) / NF
    l1, l2 = leaf_params(ph)
    set_verts(LEAF2, page_shape(l2, 0.6, 0.010 * l2 / 0.16, ph + 0.8, 0.0002, 0.25))
    set_verts(LEAF1, page_shape(l1, 0.35, 0.018 * min(1.0, l1 / 0.5 + 0.2), ph, 0.0005, 0.34))
    set_verts(RIBBON, ribbon_verts(ph))

# ================================================================== render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.10; cy.adaptive_min_samples = 6
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try: cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
except Exception: pass
cy.max_bounces = 2; cy.diffuse_bounces = 0; cy.glossy_bounces = 1; cy.transmission_bounces = 1; cy.volume_bounces = 0
cy.transparent_max_bounces = 2; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_direct = 0.0; cy.sample_clamp_indirect = 4.0; cy.blur_glossy = 1.0
cy.use_auto_tile = False; cy.seed = 7
for _k, _v in (('use_light_tree', False), ('use_guiding', False)):
    try: setattr(cy, _k, _v)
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

def build_compositor():
    """depth haze from the mist pass: a dusty warm-indigo veil that thickens with distance (no volumes)"""
    vl = sc.view_layers[0]; vl.use_pass_mist = True
    ng = bpy.data.node_groups.new('haze', 'CompositorNodeTree')
    try: sc.compositing_node_group = ng
    except Exception: return
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    N, Lk = ng.nodes, ng.links
    rl = N.new('CompositorNodeRLayers'); out = N.new('NodeGroupOutput')
    amt = N.new('ShaderNodeMapRange'); amt.inputs['To Max'].default_value = 0.30
    Lk.new(rl.outputs['Mist'], amt.inputs['Value'])
    mx = N.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'SCREEN'
    mx.inputs[7].default_value = (0.060, 0.042, 0.085, 1.0)
    Lk.new(amt.outputs[0], mx.inputs[0]); Lk.new(rl.outputs['Image'], mx.inputs[6]); Lk.new(mx.outputs[2], out.inputs[0])
build_compositor()

# ================================================================== post: gentle lens finish (deterministic)
def post(path, frame):
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
    Hh, Ww, _ = im.shape
    yy, xx = np.mgrid[0:Hh, 0:Ww].astype(np.float32)
    cx, cyy = (Ww - 1) / 2, (Hh - 1) / 2
    nx, ny = (xx - cx) / cx, (yy - cyy) / cyy * (Hh / Ww)
    r2 = nx * nx + ny * ny
    def remap(ch, k):
        s = 1 + k * r2
        sx = np.clip(cx + (xx - cx) * s, 0, Ww - 1); sy = np.clip(cyy + (yy - cyy) * s, 0, Hh - 1)
        x0, y0 = np.floor(sx).astype(int), np.floor(sy).astype(int)
        x1, y1 = np.minimum(x0 + 1, Ww - 1), np.minimum(y0 + 1, Hh - 1)
        fx, fy = sx - x0, sy - y0
        return ch[y0, x0] * (1 - fx) * (1 - fy) + ch[y0, x1] * fx * (1 - fy) + ch[y1, x0] * (1 - fx) * fy + ch[y1, x1] * fx * fy
    a = im.copy()
    a[..., 0] = remap(im[..., 0], 0.0011); a[..., 2] = remap(im[..., 2], -0.0011)
    lum0 = a.mean(-1, keepdims=True)
    a += np.array([0.010, 0.006, 0.024], np.float32) * np.clip(1 - lum0 / 0.25, 0, 1) ** 2      # indigo toe
    a *= (1.0 - 0.26 * np.clip(r2 / 1.3, 0, 1) ** 1.3)[..., None]
    rng = np.random.default_rng(1000 + ((frame - 1) % NF))
    g = rng.normal(0, 1, (Hh, Ww)).astype(np.float32)
    lum = a.mean(-1, keepdims=True)
    a += g[..., None] * 0.009 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
    Image.fromarray((np.clip(a, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=6)

if A.check:
    from bpy_extras.object_utils import world_to_camera_view
    for f in (1, 75, 151, 225, 300):
        sc.frame_set(f); pose(f)
        p, t, fc, ph = cam_at(f)
        print("frame", f, "cam", tuple(round(v, 3) for v in cam.location), "focus", round(cam_d.dof.focus_distance, 3),
              "lift", tuple(round(v, 3) for v in leaf_params(ph)))
        pts = [("book_c", BOOK_C), ("spine", SPINE_P), ("ribbon_top", RIB_P), ("edge", EDGE_P),
               ("rib_end", Vector(RIBBON.data.vertices[-1].co)), ("leaf_tip", LEAF1.matrix_world @ LEAF1.data.vertices[(NU - 1) * NV + NV // 2].co),
               ("L_fore", MBK @ Vector((-PW, PH / 2, 0.03))), ("R_fore", MBK @ Vector((PW, PH / 2, 0.03))),
               ("head", MBK @ Vector((0, PH, 0.03))), ("door", Vector(((DX0 + DX1) / 2, ROOM_Y1, 1.4))),
               ("screen2", Vector((WX, 0.45, 2.0))), ("screen3", Vector((WX, 2.6, 2.0)))]
        for nm, pt in pts:
            v = world_to_camera_view(sc, cam, Vector(pt)); print("   %-10s x=%.2f y=%.2f z=%.2f" % (nm, v.x, v.y, v.z))
    dg = bpy.context.evaluated_depsgraph_get()
    for nm, pt in (("book_c", BOOK_C), ("edge", EDGE_P), ("L_page", MBK @ Vector((-0.1, 0.15, 0.03))), ("rib", RIB_P)):
        for ph in (0.0, math.pi):
            hit = sc.ray_cast(dg, Vector(pt) + sun_dir(ph) * 0.05, sun_dir(ph))
            print("   sun from %-7s ph=%.1f hit=%s at %s" % (nm, ph, hit[4].name if hit[0] else None, tuple(round(v, 2) for v in hit[1]) if hit[0] else ""))
    print("objects", len(sc.objects)); sys.exit(0)

os.makedirs(A.out, exist_ok=True)
try:
    _cpu = [l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")]
    _t = time.time(); _x = np.random.default_rng(0).random((900, 900)); [_x @ _x for _ in range(6)]
    print("CPU %s x%d  bench %.2f s" % (_cpu[0] if _cpu else "?", len(_cpu), time.time() - _t), flush=True)
except Exception: pass
_T = {"t0": time.time(), "last": ""}
def _stats(st):
    try: txt = str(st)
    except Exception: return
    key = txt.split("|")[-1].strip().split(" ")[0] if "|" in txt else txt[:20]
    if key != _T["last"]:
        _T["last"] = key; print("  [%.1f s] %s" % (time.time() - _T["t0"], txt.split("|")[-1].strip()[:70]), flush=True)
for f in range(A.start, A.end + 1):
    sc.frame_set((f - 1) % NF + 1); pose(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); _T["t0"] = t0; bpy.ops.render.render(write_still=True); dt = time.time() - t0
    if not A.no_post: post(sc.render.filepath, f)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, dt, W, H, A.samples), flush=True)
