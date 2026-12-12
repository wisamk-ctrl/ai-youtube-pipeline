"""power-cost-meters: close-up of a low-voltage switch room feeding an AI cluster, path-traced in Blender Cycles.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--check]
Frames are 1-based; a clip is frames 1..300 (30 fps, 10 s). SEAMLESS LOOP: every animated value is a periodic function
of the frame with period 300 (camera slider = one sine cycle, needles = sums of whole-cycle sines, counter drums and
meter discs turn whole revolutions), so frame 301 == frame 1. Keys are written for every frame from -2 to 304, so
motion blur across the loop point matches too.
--preview : 640x360, 12 samples (look-dev).  --check : build only and print where key points land in frame.
Run every render through the shared lock:  flock /home/user/broll3d/cycles.lock python3 scene.py ...

What is seen: a lineup of light-grey switchgear cubicles receding along the left of frame. Each instrument door has
an electromechanical energy meter (spinning aluminium disc, mechanical counter drums with blank marks, no digits),
a 2x2 block of analog panel meters with gently moving needles, amber pilot lamps and a selector switch. Below,
through polycarbonate windows, thick laminated copper busbars with bolted joints, droppers, cable lugs and brass
cable glands. At the end of the room a glass door to the server hall spills cyan light along the floor.
Colour is light, not paint: amber pilot lamps (gold #D9B13B on the hero feeder), cyan spill and LEDs from the server
hall, warm-white ceiling fixtures, a violet/indigo ambient in the shadows.
"""
import argparse, math, os, random, time
import numpy as np
import bpy, bmesh
from mathutils import Vector, Euler

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="frames"); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--check", action="store_true")
ap.add_argument("--threads", type=int, default=0); ap.add_argument("--haze", action="store_true"); ap.add_argument("--no-post", action="store_true")
A = ap.parse_args()
if A.preview: A.res = "640x360"
W, H = (int(v) for v in A.res.split("x"))
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

FPS, NF = 30, 300
CW = 0.6; NCUB = 10; X0 = -1.5                      # cubicle width, count, lineup start (front face at y=0, facing -y)
XEND = X0 + NCUB * CW                               # 4.5
WALL_X = 4.9; CORR_Y = -1.35                        # end wall with the glass door; opposite corridor wall
DOOR_Y0, DOOR_Y1, DOOR_H = -1.05, -0.15, 2.1
HERO = 2                                            # hero cubicle index

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
TAU = 2 * math.pi

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# =====================================================================================================================
# textures generated here (PIL): analog meter dials and the energy-meter face plate. No digits, no text.
# =====================================================================================================================
def make_textures():
    from PIL import Image, ImageDraw, ImageFilter
    rng = np.random.default_rng(7)
    def paper(S, col):
        base = np.ones((S, S, 3), np.float32) * np.array(col, np.float32)
        n = rng.normal(0, 1, (S // 8, S // 8)).astype(np.float32)
        n = np.asarray(Image.fromarray(((n * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC)) / 255.0 - 0.5
        base *= (1.0 + 0.035 * n[..., None])
        return base
    # --- analog dial: 90 degree scale, pivot low, minor/major ticks, amber overload band
    for name, nmin, band in (("dial_a", 50, (0.82, 1.0)), ("dial_v", 40, (0.0, 0.12))):
        S = 2048; img = Image.fromarray((paper(S, (236, 231, 218)).clip(0, 255)).astype(np.uint8)).convert("RGBA")
        d = ImageDraw.Draw(img); px, py = S * 0.5, S * 0.86; R = S * 0.56
        a0, a1 = math.radians(135), math.radians(45)
        def pt(a, r): return (px + r * math.cos(a), py - r * math.sin(a))
        # amber band (overload / low range) as a thin arc sector
        for k in range(200):
            t = band[0] + (band[1] - band[0]) * k / 199; a = a0 + (a1 - a0) * t
            d.line([pt(a, R + S * 0.012), pt(a, R + S * 0.040)], fill=(214, 140, 28, 255), width=int(S * 0.006))
        d.arc([px - R, py - R, px + R, py + R], start=-135, end=-45, fill=(20, 20, 22, 255), width=int(S * 0.0045))
        for i in range(nmin + 1):
            t = i / nmin; a = a0 + (a1 - a0) * t
            major = i % 10 == 0; mid = i % 5 == 0
            L = S * (0.085 if major else 0.055 if mid else 0.035); wdt = int(S * (0.0065 if major else 0.0042 if mid else 0.0028))
            d.line([pt(a, R), pt(a, R - L)], fill=(18, 18, 20, 255), width=wdt)
        # thin mirror arc (anti-parallax mirror strip, silvery)
        d.arc([px - R * 0.8, py - R * 0.8, px + R * 0.8, py + R * 0.8], start=-133, end=-47, fill=(170, 172, 176, 255), width=int(S * 0.012))
        # small blank calibration dot and a printed rectangle frame (no text)
        d.ellipse([px - S * 0.012, py - R * 0.42 - S * 0.012, px + S * 0.012, py - R * 0.42 + S * 0.012], fill=(30, 30, 32, 255))
        d.rectangle([S * 0.035, S * 0.035, S * 0.965, S * 0.965], outline=(60, 60, 62, 255), width=int(S * 0.004))
        img = img.filter(ImageFilter.GaussianBlur(1.2)).resize((1024, 1024), Image.LANCZOS)
        img.save(os.path.join(TEX, name + ".png"))
    # --- energy meter face plate with two windows (register, disc slot) as alpha holes
    S = 2048; Wd, Hd = 0.130, 0.164
    img = Image.fromarray((paper(S, (229, 226, 214)).clip(0, 255)).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    def r2p(x, z): return (S * (x / Wd + 0.5), S * (0.5 - z / Hd))
    def rect(x0, z0, x1, z1, **k):
        p0, p1 = r2p(x0, z1), r2p(x1, z0); d.rectangle([p0[0], p0[1], p1[0], p1[1]], **k)
    rect(-0.044, 0.020, 0.036, 0.044, fill=(22, 22, 24, 255))                 # black mask around the register
    rect(-0.040, 0.024, 0.032, 0.040, fill=(0, 0, 0, 0))                     # register window (hole)
    rect(-0.040, -0.041, 0.040, -0.019, outline=(30, 30, 32, 255), width=10)  # printed frame round the disc slot
    rect(-0.036, -0.037, 0.036, -0.023, fill=(0, 0, 0, 0))                   # disc slot (hole)
    for i in range(41):                                                     # tick scale above the slot
        x = -0.035 + 0.07 * i / 40; L = 0.004 if i % 5 == 0 else 0.0022
        p0, p1 = r2p(x, -0.0175), r2p(x, -0.0175 + L); d.line([p0, p1], fill=(25, 25, 27, 255), width=5)
    p0 = r2p(0.0, -0.048); d.polygon([(p0[0] - 40, p0[1] + 40), (p0[0] + 40, p0[1] + 40), (p0[0], p0[1] - 10)], fill=(25, 25, 27, 255))
    rect(-0.060, -0.078, 0.060, 0.078, outline=(70, 70, 72, 255), width=8)
    for (x, z) in ((-0.052, 0.068), (0.052, 0.068), (-0.052, -0.068), (0.052, -0.068)):   # printed blank fields
        rect(x - 0.008, z - 0.004, x + 0.008, z + 0.004, outline=(110, 110, 112, 255), width=4)
    img.resize((1024, 1024), Image.LANCZOS).save(os.path.join(TEX, "kwh_face.png"))
make_textures()

# =====================================================================================================================
# materials
# =====================================================================================================================
def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = col if isinstance(col, (list, tuple)) else lin(col)
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

def nn(m): return m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]

def noise(m, scale, coord="Object", detail=2, rough=0.6, stretch=None):
    detail = min(detail, 3)                 # keep procedural shading cheap (1440p budget)
    N, L, _ = nn(m); tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = detail; nz.inputs["Roughness"].default_value = rough
    if stretch:
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch
        L.new(tc.outputs[coord], mp.inputs[0]); L.new(mp.outputs[0], nz.inputs["Vector"])
    else: L.new(tc.outputs[coord], nz.inputs["Vector"])
    return nz.outputs[0]

def rng_map(m, src, a, b, c, d):
    N, L, _ = nn(m); mr = N.new("ShaderNodeMapRange")
    mr.inputs[1].default_value = a; mr.inputs[2].default_value = b; mr.inputs[3].default_value = c; mr.inputs[4].default_value = d
    L.new(src, mr.inputs[0]); return mr.outputs[0]

def rough_var(m, scale, lo, hi):
    _, L, b = nn(m); L.new(rng_map(m, noise(m, scale), 0.35, 0.7, lo, hi), b.inputs["Roughness"]); return m

def bump(m, height, strength, dist):
    N, L, b = nn(m); bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = strength; bp.inputs["Distance"].default_value = dist
    L.new(height, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); return m

def mixcol(m, fac, c0, c1, to="Base Color"):
    N, L, b = nn(m); mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'
    for i, c in ((6, c0), (7, c1)):
        if isinstance(c, (list, tuple)): mx.inputs[i].default_value = c
        else: L.new(c, mx.inputs[i])
    L.new(fac, mx.inputs[0]); L.new(mx.outputs[2], b.inputs[to]); return mx.outputs[2]

def paint(name, col, grime="#5a5650"):
    """powder-coated steel: orange-peel bump, wipe marks in roughness, grime collecting low and at edges"""
    m = mat(name, col, 0.42, 0.0)
    rough_var(m, 9.0, 0.30, 0.55)
    g = rng_map(m, noise(m, 4.0, detail=8, rough=0.7), 0.45, 0.85, 0.0, 0.35)
    mixcol(m, g, lin(col), lin(grime))
    return m

def metal(name, col, rough, aniso=0.0, var=(0.0, 0.0), scale=30.0):
    m = mat(name, col, rough, 1.0); _, _, b = nn(m)
    if aniso: b.inputs["Anisotropic"].default_value = aniso
    if var[1] > 0: rough_var(m, scale, var[0], var[1])
    return m

def copper(name):
    """laminated busbar copper: bright where wiped, tarnished brown-violet in patches, fine drawn-bar streaks"""
    m = mat(name, [0.93, 0.56, 0.40, 1], 0.24, 1.0)
    st = noise(m, 8.0, stretch=(0.05, 1.0, 1.0), detail=10)                 # drawn streaks along the bar (x)
    _, L, b = nn(m); L.new(rng_map(m, st, 0.3, 0.7, 0.16, 0.42), b.inputs["Roughness"])
    t = rng_map(m, noise(m, 6.0, detail=8, rough=0.7), 0.5, 0.75, 0.0, 1.0)
    mixcol(m, t, [0.93, 0.56, 0.40, 1], [0.52, 0.27, 0.20, 1])
    bump(m, noise(m, 60.0, stretch=(0.08, 1.0, 1.0)), 0.08, 0.0005)
    return m

def glass(name, tint=(1, 1, 1), rough=0.03, smudge=0.10, spec=1.0):
    """thin glass / polycarbonate (no refraction offset): transparent + fresnel specular, with smudged roughness"""
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]; b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["IOR"].default_value = 1.5
    b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = 0.5 * spec
    if smudge: L.new(rng_map(m, noise(m, 14.0, detail=8), 0.4, 0.75, rough, rough + smudge), b.inputs["Roughness"])
    tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (*tint, 1)
    ad = N.new("ShaderNodeAddShader"); L.new(tr.outputs[0], ad.inputs[0]); L.new(b.outputs[0], ad.inputs[1])
    L.new(ad.outputs[0], N["Material Output"].inputs["Surface"])
    return m

def img_mat(name, file, rough=0.45, alpha=False):
    m = mat(name, "#ffffff", rough); N, L, b = nn(m)
    it = N.new("ShaderNodeTexImage"); it.image = bpy.data.images.load(os.path.join(TEX, file)); it.interpolation = 'Linear'
    L.new(it.outputs["Color"], b.inputs["Base Color"])
    if alpha: L.new(it.outputs["Alpha"], b.inputs["Alpha"])
    rough_var(m, 40.0, rough - 0.08, rough + 0.08)
    return m

def angle_fac(m, axes=(1, 2)):
    """0..1 angle around the object's local axis (radial gradient of two object coordinates)"""
    N, L, _ = nn(m); tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); cb = N.new("ShaderNodeCombineXYZ")
    L.new(tc.outputs["Object"], sp.inputs[0]); L.new(sp.outputs[axes[0]], cb.inputs[0]); L.new(sp.outputs[axes[1]], cb.inputs[1])
    gr = N.new("ShaderNodeTexGradient"); gr.gradient_type = 'RADIAL'; L.new(cb.outputs[0], gr.inputs["Vector"])
    return gr.outputs["Fac"], sp

def math_node(m, op, a, b=None):
    N, L, _ = nn(m); n = N.new("ShaderNodeMath"); n.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): n.inputs[i].default_value = v
        else: L.new(v, n.inputs[i])
    return n.outputs[0]

def drum_mat(name, dark=False):
    """counter drum: 10 blank block marks round the circumference (no digits)"""
    paper_c, ink = (lin("#e9e4d6"), lin("#141416")) if not dark else (lin("#18181a"), lin("#d8d2c2"))
    m = mat(name, paper_c, 0.5); fac, sp = angle_fac(m, (1, 2))
    f = math_node(m, 'FRACT', math_node(m, 'MULTIPLY', fac, 10.0))
    band = math_node(m, 'MULTIPLY', math_node(m, 'GREATER_THAN', f, 0.30), math_node(m, 'LESS_THAN', f, 0.68))
    wid = math_node(m, 'LESS_THAN', math_node(m, 'ABSOLUTE', sp.outputs[0]), 0.0024)
    mark = math_node(m, 'MULTIPLY', band, wid)
    mixcol(m, mark, paper_c, ink)
    return m

def disc_mat(name):
    """meter rotor disc: aluminium with a black sector mark and fine edge graduations"""
    m = mat(name, [0.86, 0.87, 0.88, 1], 0.28, 1.0); fac, sp = angle_fac(m, (0, 1))
    blk = math_node(m, 'LESS_THAN', math_node(m, 'FRACT', math_node(m, 'ADD', fac, 0.02)), 0.07)
    tick = math_node(m, 'LESS_THAN', math_node(m, 'FRACT', math_node(m, 'MULTIPLY', fac, 100.0)), 0.3)
    N, L, b = nn(m); vl = N.new("ShaderNodeVectorMath"); vl.operation = 'LENGTH'
    cb = N.new("ShaderNodeCombineXYZ"); L.new(sp.outputs[0], cb.inputs[0]); L.new(sp.outputs[1], cb.inputs[1]); L.new(cb.outputs[0], vl.inputs[0])
    rim = math_node(m, 'GREATER_THAN', vl.outputs["Value"], 0.0385)
    k = math_node(m, 'MAXIMUM', blk, math_node(m, 'MULTIPLY', tick, rim))
    mixcol(m, k, [0.86, 0.87, 0.88, 1], [0.02, 0.02, 0.02, 1])
    L.new(rng_map(m, k, 0, 1, 0.28, 0.6), b.inputs["Roughness"]); L.new(rng_map(m, k, 0, 1, 1.0, 0.0), b.inputs["Metallic"])
    return m

def lamp_mat(name, col, on):
    m = mat(name, col, 0.12, 0.0, coat=1.0); N, L, b = nn(m)
    b.inputs["Transmission Weight"].default_value = 0.3
    if on:
        lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.35
        s = rng_map(m, lw.outputs["Facing"], 0.0, 1.0, on, on * 0.25)
        b.inputs["Emission Color"].default_value = lin(col); L.new(s, b.inputs["Emission Strength"])
    else:
        b.inputs["Base Color"].default_value = [c * 0.35 for c in lin(col)[:3]] + [1]
    return m

M = dict(
    paint=paint("paint", "#8e908d"), paint_dk=paint("paint_dk", "#818380"), carcass=mat("carcass", "#1d1e22", 0.6, 0.3),
    plinth=mat("plinth", "#141416", 0.55), galv=metal("galv", [0.55, 0.56, 0.58, 1], 0.45, var=(0.35, 0.6), scale=12.0),
    bezel=rough_var(mat("bezel", "#111113", 0.38), 30.0, 0.3, 0.5), case=rough_var(mat("case", "#2a2c30", 0.4), 20.0, 0.32, 0.5),
    dial_a=img_mat("dial_a", "dial_a.png", 0.42), dial_v=img_mat("dial_v", "dial_v.png", 0.42),
    face=img_mat("face", "kwh_face.png", 0.45, alpha=True), needle=mat("needle", "#0c0c0d", 0.35), cap=mat("cap", "#0b0b0c", 0.25),
    glass=glass("glass"), poly=glass("poly", (0.96, 0.97, 0.98), 0.04, 0.08, 0.45), doorglass=glass("doorglass", (0.88, 0.95, 0.97), 0.02, 0.06),
    drum=drum_mat("drum"), drum_d=drum_mat("drum_d", True), disc=disc_mat("disc"), mask=mat("mask", "#070708", 0.6),
    chrome=metal("chrome", [0.86, 0.87, 0.89, 1], 0.12, var=(0.08, 0.2)), steel=metal("steel", [0.70, 0.71, 0.73, 1], 0.33, var=(0.25, 0.45)),
    brass=metal("brass", [0.86, 0.70, 0.38, 1], 0.3, var=(0.22, 0.45), scale=50.0), tin=metal("tin", [0.78, 0.79, 0.80, 1], 0.3, var=(0.22, 0.4)),
    copper=copper("copper"), epoxy=rough_var(mat("epoxy", "#2e2622", 0.35), 20.0, 0.28, 0.45), cable=rough_var(mat("cable", "#121214", 0.5), 15.0, 0.38, 0.6),
    sleeve=mat("sleeve", "#1b1a1e", 0.45), label=mat("label", "#1a1b1e", 0.3),
    knob=rough_var(mat("knob", "#0f0f11", 0.3), 30.0, 0.22, 0.4),
    lamp_on=lamp_mat("lamp_on", "#F59E0B", 22.0), lamp_gold=lamp_mat("lamp_gold", "#D9B13B", 26.0), lamp_off=lamp_mat("lamp_off", "#F59E0B", 0),
    lamp_cy=lamp_mat("lamp_cy", "#22D3EE", 0), alu=metal("alu", [0.78, 0.79, 0.81, 1], 0.35, aniso=0.5, var=(0.3, 0.45)),
)

# =====================================================================================================================
# mesh building
# =====================================================================================================================
class MB:
    def __init__(s): s.v, s.f, s.mi, s.uv = [], [], [], []
    def box(s, x0, x1, y0, y1, z0, z1, m=0):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1)); o = len(s.v)
        s.v += [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            s.f.append(tuple(o + i for i in f)); s.mi.append(m); s.uv.append(None)
    def quad(s, x0, x1, z0, z1, y, m=0):
        """front-facing (-y) quad with 0..1 UVs"""
        o = len(s.v); s.v += [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
        s.f.append((o, o + 1, o + 2, o + 3)); s.mi.append(m); s.uv.append([(0, 0), (1, 0), (1, 1), (0, 1)])
    def lathe(s, prof, n, c=(0, 0, 0), axis='-y', m=0, rot0=0.0):
        """revolve profile [(r, t)] about an axis through c; t runs along the axis"""
        rings = []
        for r, t in prof:
            ring = []
            for j in range(1 if r < 1e-7 else n):
                a = rot0 + TAU * j / n; u, w = r * math.cos(a), r * math.sin(a)
                if axis == '-y': p = (c[0] + u, c[1] - t, c[2] + w)
                elif axis == 'z': p = (c[0] + u, c[1] + w, c[2] + t)
                else: p = (c[0] + t, c[1] + u, c[2] + w)          # 'x'
                ring.append(len(s.v)); s.v.append(p)
            rings.append(ring)
        for ra, rb in zip(rings, rings[1:]):
            if len(ra) == 1 and len(rb) == 1: continue
            for j in range(n):
                k = (j + 1) % n
                if len(ra) == 1: f = (ra[0], rb[j], rb[k])
                elif len(rb) == 1: f = (ra[j], ra[k], rb[0])
                else: f = (ra[j], ra[k], rb[k], rb[j])
                s.f.append(f); s.mi.append(m); s.uv.append(None)
    def poly(s, verts, m=0):
        o = len(s.v); s.v += verts; s.f.append(tuple(range(o, o + len(verts)))); s.mi.append(m); s.uv.append(None)
    def obj(s, name, mats, parent=None, loc=(0, 0, 0), bevel=0.0, smooth=False, coll=None):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        for mm in mats: me.materials.append(mm)
        for p, i in zip(me.polygons, s.mi): p.material_index = i
        if any(u is not None for u in s.uv):
            ul = me.uv_layers.new(name="UV")
            for p, u in zip(me.polygons, s.uv):
                if u is None: continue
                for li, uv in zip(p.loop_indices, u): ul.data[li].uv = uv
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); (coll or sc.collection).objects.link(o)
        if parent: o.parent = parent
        o.location = loc
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = True
            for p in me.polygons: p.use_smooth = True
        elif smooth:
            for p in me.polygons: p.use_smooth = True
            me.set_sharp_from_angle(angle=math.radians(38))
        return o

def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e); e.location = loc
    if parent: e.parent = parent
    return e

def fcurve(ob, path, idx):
    ad = ob.animation_data.action
    try: curves = list(ad.fcurves)
    except AttributeError: curves = [fc for l in ad.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
    for fc in curves:
        if fc.data_path == path and fc.array_index == idx: return fc

def anim(ob, path, idx, fn):
    """one linear key per frame from -2 to NF+4; fn must be periodic in NF (or advance by whole turns)"""
    ob.keyframe_insert(path, index=idx, frame=0); fc = fcurve(ob, path, idx)
    frames = list(range(-2, NF + 5)); kp = fc.keyframe_points; kp.clear(); kp.add(len(frames))
    co = []
    for f in frames: co += [float(f), float(fn(f))]
    kp.foreach_set("co", co); kp.foreach_set("interpolation", [1] * len(frames))   # 1 == LINEAR
    fc.extrapolation = 'LINEAR'; fc.update()

# =====================================================================================================================
# instruments (local frame: x right, z up, door surface at y=0, front = -y)
# =====================================================================================================================
LAMP_LIGHTS = []
def analog_meter(parent, loc, kind, rnd):
    e = empty("am", loc, parent); s = 0.096; o = 0.042
    mb = MB()
    mb.box(-s/2, s/2, 0, -0.003, -s/2, s/2, 0)                                       # flange
    mb.box(-s/2 + 0.002, -o, -0.003, -0.011, -s/2 + 0.002, s/2 - 0.002, 0); mb.box(o, s/2 - 0.002, -0.003, -0.011, -s/2 + 0.002, s/2 - 0.002, 0)
    mb.box(-o, o, -0.003, -0.011, -s/2 + 0.002, -o, 0); mb.box(-o, o, -0.003, -0.011, o, s/2 - 0.002, 0)
    mb.obj("bezel", [M["bezel"]], e, bevel=0.0012)
    q = MB(); q.quad(-o, o, -o, o, -0.004, 0); q.obj("dial", [M["dial_a" if kind == "a" else "dial_v"]], e)
    g = MB(); g.quad(-o, o, -o, o, -0.0095, 0); g.obj("glass", [M["glass"]], e)
    pz = o - 0.86 * 2 * o                                                         # pivot height (matches the texture)
    nd = MB(); L = 0.0455
    nd.poly([(-0.0009, -0.0052, -0.012), (0.0009, -0.0052, -0.012), (0.00025, -0.0052, L), (-0.00025, -0.0052, L)], 0)   # needle blade
    nd.box(-0.0022, 0.0022, -0.0050, -0.0054, -0.016, -0.008, 0)                   # counterweight
    nd.lathe([(0.0035, 0.0), (0.0035, 0.0018), (0.0022, 0.0026), (0, 0.0028)], 20, (0, -0.0055, 0), '-y', 0)   # pivot cap
    ne = nd.obj("needle", [M["needle"]], e, loc=(0, 0, pz), smooth=True)
    base, a1, a2, p1, p2, f1 = rnd.uniform(0.35, 0.72), rnd.uniform(0.02, 0.05), rnd.uniform(0.008, 0.02), rnd.uniform(0, TAU), rnd.uniform(0, TAU), rnd.choice([3, 4, 5])
    if kind == "v": base, a1, a2 = rnd.uniform(0.78, 0.84), 0.006, 0.003
    anim(ne, "rotation_euler", 1, lambda f: math.radians(-45 + 90 * (base + a1 * math.sin(TAU * f / NF + p1) + a2 * math.sin(TAU * f1 * f / NF + p2)
                                                                   + 0.004 * math.sin(TAU * 11 * f / NF + p1 * 2))))
    return e

def energy_meter(parent, loc, rnd, revs_disc, revs_drum):
    e = empty("kwh", loc, parent); hw, hh = 0.075, 0.093
    mb = MB()
    mb.box(-hw, hw, 0, -0.005, -hh, hh, 0)                                           # base flange
    w, h, t = 0.068, 0.085, 0.003                                                    # body walls (open front)
    mb.box(-w, -w + t, -0.005, -0.050, -h, h, 0); mb.box(w - t, w, -0.005, -0.050, -h, h, 0)
    mb.box(-w, w, -0.005, -0.050, -h, -h + t, 0); mb.box(-w, w, -0.005, -0.050, h - t, h, 0)
    mb.box(-w, w, -0.0052, -0.0062, -h, h, 1)                                        # dark interior back
    for sx in (-1, 1):                                                               # sealing screws on the flange
        mb.lathe([(0, 0), (0.0035, 0.0), (0.0035, 0.0015), (0.0025, 0.0025), (0, 0.0028)], 14, (sx * 0.06, -0.005, -0.088), '-y', 2)
    mb.obj("kwhbody", [M["case"], M["mask"], M["steel"], M["galv"]], e, bevel=0.001)
    f = MB(); f.quad(-0.065, 0.065, -0.082, 0.082, -0.050, 0); f.obj("face", [M["face"]], e)
    c = MB(); c.box(-0.0700, 0.0700, -0.046, -0.064, -0.0870, 0.0870, 0); c.obj("cover", [M["glass"]], e)
    # counter drums: 6 drums, rightmost two turn (whole revolutions per loop); blank block marks, no digits
    for i in range(6):
        x = -0.0325 + i * 0.0118; dm = MB()
        dm.lathe([(0, -0.0048), (0.0085, -0.0048), (0.0085, 0.0048), (0, 0.0048)], 40, (0, 0, 0), 'x', 0)
        o = dm.obj("drum", [M["drum_d" if i == 5 else "drum"]], e, loc=(x, -0.0405, 0.032), smooth=True)
        ph = rnd.uniform(0, TAU)
        if i == 5: anim(o, "rotation_euler", 0, lambda fr, ph=ph: ph + TAU * revs_drum * fr / NF)
        elif i == 4: anim(o, "rotation_euler", 0, lambda fr, ph=ph: ph + TAU * fr / NF + 0.12 * math.sin(TAU * fr / NF))
        else: o.rotation_euler[0] = ph
    ax = MB(); ax.box(-0.040, 0.034, -0.040, -0.041, 0.0315, 0.0325, 0); ax.obj("axle", [M["steel"]], e)
    dk = MB(); dk.lathe([(0, -0.0006), (0.042, -0.0006), (0.042, 0.0006), (0, 0.0006)], 96, (0, 0, 0), 'z', 0)
    do = dk.obj("disc", [M["disc"]], e, loc=(0, -0.006, -0.030), smooth=True)
    ph = rnd.uniform(0, TAU); anim(do, "rotation_euler", 2, lambda fr: ph + TAU * revs_disc * fr / NF)
    return e

def loc_world_x(o): return o.location.x

def pilot_lamp(parent, loc, mname, light_col=None, energy=0.0):
    e = empty("lamp", loc, parent); mb = MB()
    mb.lathe([(0, 0), (0.0145, 0.0), (0.0145, 0.0022), (0.0138, 0.0036), (0.0112, 0.0042), (0.0105, 0.0030)], 40, (0, 0, 0), '-y', 0)
    mb.obj("lampring", [M["chrome"]], e, smooth=True)
    ln = MB(); ln.lathe([(0.0106, 0.0030), (0.0102, 0.0065), (0.0085, 0.0100), (0.0055, 0.0121), (0, 0.0130)], 36, (0, 0, 0), '-y', 0)
    ln.obj("lens", [M[mname]], e, smooth=True)
    if light_col and loc_world_x(parent) < 1.5:          # only the nearer lamps need a real light for their spill
        l = bpy.data.lights.new("lampl", 'POINT'); l.energy = energy; l.shadow_soft_size = 0.008; l.color = lin(light_col)[:3]
        lo = bpy.data.objects.new("lampl", l); sc.collection.objects.link(lo); lo.parent = e; lo.location = (0, -0.022, 0)
    return e

def selector(parent, loc, ang):
    e = empty("sel", loc, parent); mb = MB()
    mb.lathe([(0, 0), (0.022, 0.0), (0.022, 0.003), (0.019, 0.006), (0.016, 0.007), (0, 0.007)], 40, (0, 0, 0), '-y', 0)
    mb.obj("selbase", [M["knob"]], e, smooth=True)
    k = MB(); k.box(-0.0055, 0.0055, -0.007, -0.024, -0.019, 0.019, 0); k.lathe([(0, 0.007), (0.010, 0.007), (0.010, 0.016), (0, 0.016)], 24, (0, 0, 0), '-y', 0)
    ko = k.obj("knob", [M["knob"]], e, bevel=0.0015); ko.rotation_euler[1] = ang
    return e

# =====================================================================================================================
# switchgear lineup
# =====================================================================================================================
def cubicle(i, rnd):
    x0 = X0 + i * CW; e = empty("cub%d" % i, (x0, 0, 0)); hero = i == HERO
    mats = [M["paint"], M["carcass"], M["plinth"], M["steel"], M["label"], M["paint_dk"]]
    mb = MB(); g = 0.0018
    mb.box(0, CW, 0, 0.02, 0, 2.30, 1)                                       # carcass front frame (visible in the seams)
    mb.box(g, CW - g, -0.004, 0.0, 0, 0.10, 2)                               # plinth
    mb.box(g, CW - g, -0.022, 0.0, 1.422, 2.118, 0)                          # instrument door
    mb.box(g, CW - g, -0.022, 0.0, 0.10 + g, 0.948, 5)                       # lower door
    mb.box(g, CW - g, -0.012, 0.0, 2.122, 2.30, 0)                           # top cover
    # busbar door: frame round a polycarbonate window
    mb.box(g, 0.07, -0.022, 0.0, 0.952, 1.418, 0); mb.box(0.53, CW - g, -0.022, 0.0, 0.952, 1.418, 0)
    mb.box(0.07, 0.53, -0.022, 0.0, 0.952, 1.0, 0); mb.box(0.07, 0.53, -0.022, 0.0, 1.35, 1.418, 0)
    for z in np.linspace(0.30, 0.78, 9):                                     # louvres on the lower door
        mb.box(0.12, 0.48, -0.022, -0.030, z, z + 0.018, 5)
    for (za, zb) in ((1.422, 2.118), (0.952, 1.418), (0.10, 0.948)):          # hinges and quarter-turn locks
        for z in (za + 0.08, zb - 0.12):
            mb.lathe([(0.008, 0), (0.008, 0.04)], 16, (g + 0.001, -0.026, z), 'z', 3)
        mb.lathe([(0, 0), (0.011, 0), (0.011, 0.004), (0.009, 0.006), (0, 0.006)], 20, (CW - 0.04, -0.022, (za + zb) / 2), '-y', 3)
    mb.box(0.20, 0.40, -0.022, -0.024, 2.06, 2.085, 4)                       # blank engraved designation plate
    mb.obj("cub%d" % i, mats, e, bevel=0.0016)
    # busbar chamber left open behind the door frame (a polycarbonate sheet here only mirrored the cyan spill and hid the copper)
    # instruments
    revs_disc = 6 if hero else rnd.choice([3, 4, 5, 7]); revs_drum = 2 if hero else rnd.choice([1, 1, 2])
    energy_meter(e, (0.155, -0.022, 1.60), rnd, revs_disc, revs_drum)
    for r, zz in enumerate((1.66, 1.545)):
        for c, xx in enumerate((0.355, 0.475)):
            analog_meter(e, (xx, -0.022, zz), "v" if (r == 1 and c == 1) else "a", rnd)
    states = [True, True, rnd.random() < 0.5] if not hero else [True, True, True]
    for k, xx in enumerate((0.085, 0.155, 0.225)):
        if hero and k == 1: pilot_lamp(e, (xx, -0.022, 1.468), "lamp_gold", "#D9B13B", 0.05)
        elif states[k]: pilot_lamp(e, (xx, -0.022, 1.468), "lamp_on", "#F59E0B", 0.035)
        else: pilot_lamp(e, (xx, -0.022, 1.468), "lamp_off")
    selector(e, (0.415, -0.022, 1.80), math.radians(rnd.choice([-45, 0, 45])))
    lb = MB()
    for (xx, zz) in ((0.155, 1.725), (0.415, 1.86), (0.155, 1.86)):
        lb.box(xx - 0.035, xx + 0.035, -0.022, -0.0235, zz - 0.007, zz + 0.007, 0)
    lb.obj("labels", [M["label"]], e, bevel=0.0005)
    return e

def busbars():
    """3 phases x 2 laminations of 10 x 60 mm copper running the full lineup, with supports, joints, droppers, glands"""
    cu = MB(); ins = MB(); st = MB(); bo = MB(); ca = MB(); br = MB(); tn = MB()
    zc = (1.115, 1.195, 1.275)
    for z in zc:
        for y0 in (0.118, 0.134): cu.box(X0 - 0.2, XEND + 0.1, y0, y0 + 0.010, z - 0.03, z + 0.03, 0)
    for i in range(NCUB):
        x0 = X0 + i * CW; rnd = random.Random(100 + i)
        st.box(x0, x0 + CW, 0.55, 0.56, 0.98, 1.38, 0)                            # back plate
        st.box(x0, x0 + 0.004, 0.0, 0.10, 0.98, 1.38, 0); st.box(x0, x0 + 0.004, 0.16, 0.56, 0.98, 1.38, 0)   # partition (bars pass through)
        st.box(x0, x0 + CW, 0.0, 0.56, 0.985, 0.99, 0); st.box(x0, x0 + CW, 0.0, 0.56, 1.375, 1.38, 0)        # gland plate, roof
        xs = x0 + 0.30
        st.box(xs - 0.03, xs + 0.03, 0.17, 0.21, 1.0, 1.37, 0)                     # support channel
        ins.box(xs - 0.022, xs + 0.022, 0.146, 0.17, 1.06, 1.33, 0)                # insulator block behind the bars
        ins.box(xs - 0.018, xs + 0.018, 0.100, 0.116, 1.06, 1.33, 0)               # front clamp bar
        for z in zc:
            for dz in (-0.015, 0.015):
                bo.lathe([(0, 0), (0.0068, 0), (0.0068, 0.006), (0, 0.006)], 6, (xs, 0.100, z + dz), '-y', 0)
                bo.lathe([(0.0035, 0), (0.0035, 0.014)], 10, (xs, 0.094, z + dz), '-y', 0)
        if i > 0:                                                                   # bolted splice joints at the section boundary
            for z in zc:
                cu.box(x0 - 0.06, x0 + 0.06, 0.106, 0.118, z - 0.03, z + 0.03, 0)
                for dx in (-0.03, 0.03):
                    for dz in (-0.014, 0.014):
                        bo.lathe([(0, 0), (0.0075, 0), (0.0075, 0.0065), (0, 0.0065)], 6, (x0 + dx, 0.106, z + dz), '-y', 0, rot0=0.3)
                        bo.lathe([(0, 0), (0.010, 0), (0.010, 0.0015), (0, 0.0015)], 20, (x0 + dx, 0.106, z + dz), '-y', 0)
        # droppers to the outgoing cable lugs, cable glands on the gland plate
        for k, z in enumerate(zc):
            xd = x0 + 0.13 + 0.09 * k; yd = 0.085 - 0.012 * k
            cu.box(xd - 0.02, xd + 0.02, yd, yd + 0.010, 1.06, z + 0.025, 0)
            cu.box(xd - 0.02, xd + 0.02, yd + 0.010, 0.118, z - 0.025, z + 0.025, 0)
            ins.box(xd - 0.024, xd + 0.024, yd - 0.002, yd + 0.012, 1.06, min(z - 0.04, 1.14), 1) if z > 1.12 else None
            for dz in (-0.012, 0.012): bo.lathe([(0, 0), (0.0068, 0), (0.0068, 0.006), (0, 0.006)], 6, (xd, yd, z + dz), '-y', 0)
            # tinned compression lug + cable + gland
            tn.box(xd - 0.012, xd + 0.012, yd - 0.006, yd, 1.065, 1.10, 0)
            tn.lathe([(0.011, 0), (0.011, 0.035)], 18, (xd, yd - 0.016, 1.030), 'z', 0)
            bo.lathe([(0, 0), (0.0068, 0), (0.0068, 0.006), (0, 0.006)], 6, (xd, yd - 0.006, 1.085), '-y', 0)
            ca.lathe([(0.0135, 0), (0.0135, 0.050)], 24, (xd, yd - 0.016, 0.990), 'z', 0)
            br.lathe([(0.022, 0.0), (0.022, 0.010)], 6, (xd, yd - 0.016, 0.990), 'z', 0, rot0=rnd.uniform(0, 1))
            br.lathe([(0.0195, 0.010), (0.0195, 0.022), (0.0170, 0.030), (0.0140, 0.034)], 24, (xd, yd - 0.016, 0.990), 'z', 0)
        if True:                                                                    # compartment light (practical, warm)
            l = bpy.data.lights.new("cl", 'AREA'); l.size = 0.35; l.size_y = 0.05; l.shape = 'RECTANGLE'; l.energy = 28.0
            l.color = (1.0, 0.8, 0.6); lo = bpy.data.objects.new("cl", l); sc.collection.objects.link(lo)
            lo.location = (x0 + 0.3, 0.05, 1.37)
    cu.obj("busbars", [M["copper"]], bevel=0.0015); ins.obj("insul", [M["epoxy"], M["sleeve"]], bevel=0.002)
    st.obj("interior", [M["carcass"]]); bo.obj("bolts", [M["steel"]], smooth=True); ca.obj("cables", [M["cable"]], smooth=True)
    br.obj("glands", [M["brass"]], smooth=True); tn.obj("lugs", [M["tin"]], smooth=True)

rnd = random.Random(11)
for i in range(NCUB): cubicle(i, rnd)
busbars()
mb = MB()                                                                            # lineup end cover
mb.box(XEND, XEND + 0.01, -0.02, 0.6, 0, 2.30, 0); mb.box(X0 - 0.01, X0, -0.02, 0.6, 0, 2.30, 0)
mb.obj("endcovers", [M["paint"]], bevel=0.002)

# =====================================================================================================================
# room: floor, rubber mat, walls, ceiling trays, light fixtures, glass door, server hall behind
# =====================================================================================================================
def floor_mat():
    m = mat("floor", "#5d6067", 0.3, 0.0); rough_var(m, 2.0, 0.18, 0.5)
    g = rng_map(m, noise(m, 1.5, detail=8, rough=0.7), 0.4, 0.8, 0.0, 1.0); mixcol(m, g, lin("#5d6067"), lin("#4a4c52"))
    return m
def mat_rubber():
    m = mat("rubber", "#141416", 0.62); N, L, _ = nn(m); tc = N.new("ShaderNodeTexCoord"); wv = N.new("ShaderNodeTexWave")
    wv.wave_type = 'BANDS'; wv.bands_direction = 'Y'; wv.inputs["Scale"].default_value = 60.0; wv.inputs["Distortion"].default_value = 0.0
    L.new(tc.outputs["Object"], wv.inputs["Vector"]); bump(m, wv.outputs["Fac"], 0.5, 0.0015)
    rough_var(m, 3.0, 0.5, 0.75); return m
def wall_mat(col):
    m = mat("wall", col, 0.8); N, L, b = nn(m); tc = N.new("ShaderNodeTexCoord"); bk = N.new("ShaderNodeTexBrick")
    bk.inputs["Scale"].default_value = 1.0; bk.inputs["Brick Width"].default_value = 0.40; bk.inputs["Row Height"].default_value = 0.20
    bk.inputs["Mortar Size"].default_value = 0.008; bk.inputs["Color1"].default_value = (1, 1, 1, 1); bk.inputs["Color2"].default_value = (0.92, 0.92, 0.92, 1)
    bk.inputs["Mortar"].default_value = (0, 0, 0, 1)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (math.pi / 2, 0, 0)
    L.new(tc.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], bk.inputs["Vector"])
    bump(m, bk.outputs["Fac"], 0.4, 0.003); return m
M.update(floor=floor_mat(), rubber=mat_rubber(), wall=wall_mat("#7e8086"), ceil=mat("ceil", "#2a2a30", 0.8),
         rack=rough_var(mat("rack", "#0d0d10", 0.45, 0.4), 20.0, 0.35, 0.55), tray=metal("tray", [0.62, 0.63, 0.66, 1], 0.4, var=(0.3, 0.55)),
         diff=mat("diff", "#000000", 0.5, 0, "#fff1dc", 6.0), cyl=mat("cyled", "#000000", 0.4, 0, "#22D3EE", 150.0),
         azl=mat("azled", "#000000", 0.4, 0, "#3B82F6", 150.0), cystrip=mat("cystrip", "#000000", 0.5, 0, "#22D3EE", 25.0), hallpanel=mat("hallpanel", "#000000", 0.5, 0, "#bff3fb", 7.0),
         seal=mat("seal", "#101012", 0.6))

mb = MB(); mb.box(-3.0, 12.0, -3.0, 2.0, -0.05, 0.0, 0); mb.obj("floor", [M["floor"]])
mb = MB(); mb.box(X0 - 0.2, XEND, -0.95, -0.03, 0.0, 0.006, 0); mb.obj("mat", [M["rubber"]], bevel=0.003)
mb = MB()
mb.box(-3.0, WALL_X, CORR_Y - 0.15, CORR_Y, 0, 3.0, 0)                               # opposite wall
mb.box(-3.0, WALL_X, 0.70, 0.85, 0, 3.0, 0)                                          # wall behind the lineup
mb.box(WALL_X, WALL_X + 0.15, CORR_Y - 0.15, DOOR_Y0 - 0.05, 0, 3.0, 0)              # end wall with door opening
mb.box(WALL_X, WALL_X + 0.15, DOOR_Y1 + 0.05, 0.85, 0, 3.0, 0)
mb.box(WALL_X, WALL_X + 0.15, DOOR_Y0 - 0.05, DOOR_Y1 + 0.05, DOOR_H + 0.05, 3.0, 0)
mb.box(-3.2, -3.0, CORR_Y, 0.85, 0, 3.0, 0)
mb.obj("walls", [M["wall"]])
mb = MB(); mb.box(-3.0, WALL_X, CORR_Y - 0.2, 0.85, 3.0, 3.1, 0); mb.obj("ceiling", [M["ceil"]])
# cable ladder above the lineup with heavy cables
mb = MB(); cb = MB()
for y in (-0.25, 0.25): mb.box(X0 - 1, WALL_X, y - 0.004, y + 0.004, 2.55, 2.65, 0)
for x in np.arange(X0 - 1, WALL_X, 0.3): mb.box(x, x + 0.03, -0.25, 0.25, 2.55, 2.57, 0)
for k in range(7): cb.lathe([(0.022, X0 - 1), (0.022, WALL_X)], 16, (0, -0.2 + 0.065 * k, 2.595), 'x', 0)
mb.obj("ladder", [M["tray"]], bevel=0.002); cb.obj("trunk", [M["cable"]], smooth=True)
# ceiling fixtures (warm white): visible diffusers + area lights
fx = MB(); hs = MB()
for x in (-1.6, 0.0, 1.6, 3.2):
    fx.box(x, x + 1.2, -0.80, -0.68, 2.915, 2.92, 0); hs.box(x - 0.01, x + 1.21, -0.81, -0.67, 2.92, 2.99, 0)
    l = bpy.data.lights.new("fx", 'AREA'); l.shape = 'RECTANGLE'; l.size = 1.2; l.size_y = 0.12; l.energy = 16
    l.color = (1.0, 0.80, 0.60); lo = bpy.data.objects.new("fx", l); sc.collection.objects.link(lo); lo.location = (x + 0.6, -0.74, 2.91)
fx.obj("diffusers", [M["diff"]]); hs.obj("housings", [M["alu"]])
# violet/indigo ambient: a long soft cove source over the corridor (keeps the shadows in the brand)
l = bpy.data.lights.new("violet", 'AREA'); l.shape = 'RECTANGLE'; l.size = 6.0; l.size_y = 0.5; l.energy = 220; l.color = lin("#6a4ce0")[:3]
lo = bpy.data.objects.new("violet", l); sc.collection.objects.link(lo); lo.location = (1.0, -1.15, 2.95)
# soft key from behind camera left (an out-of-shot fixture): shapes the hero dials and puts a softbox in the glass
def aimed_area(name, loc, target, size, energy, col, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.energy = energy; l.color = col
    if sy: l.shape = 'RECTANGLE'; l.size, l.size_y = size, sy
    else: l.size = size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
aimed_area("key", (-1.6, -1.1, 2.35), (-0.15, 0.0, 1.60), 0.7, 4.0, (1.0, 0.86, 0.72))

# glass door in the end wall
dg = MB(); df = MB(); fw = 0.055; xd = WALL_X + 0.05
df.box(xd - 0.03, xd + 0.03, DOOR_Y0 - 0.05, DOOR_Y0, 0, DOOR_H + 0.05, 0); df.box(xd - 0.03, xd + 0.03, DOOR_Y1, DOOR_Y1 + 0.05, 0, DOOR_H + 0.05, 0)
df.box(xd - 0.03, xd + 0.03, DOOR_Y0, DOOR_Y1, DOOR_H, DOOR_H + 0.05, 0)
df.box(xd - 0.02, xd + 0.02, DOOR_Y0, DOOR_Y0 + fw, 0.01, DOOR_H - 0.005, 0); df.box(xd - 0.02, xd + 0.02, DOOR_Y1 - fw, DOOR_Y1, 0.01, DOOR_H - 0.005, 0)
df.box(xd - 0.02, xd + 0.02, DOOR_Y0, DOOR_Y1, 0.01, 0.13, 0); df.box(xd - 0.02, xd + 0.02, DOOR_Y0, DOOR_Y1, DOOR_H - 0.06, DOOR_H - 0.005, 0)
df.box(xd - 0.07, xd - 0.05, DOOR_Y0 + 0.08, DOOR_Y1 - 0.08, 1.02, 1.05, 0)           # push bar
for yy in (DOOR_Y0 + 0.1, DOOR_Y1 - 0.1): df.box(xd - 0.05, xd - 0.02, yy - 0.01, yy + 0.01, 1.02, 1.05, 0)
df.obj("doorframe", [M["alu"]], bevel=0.003)
dg.v += [(xd, DOOR_Y0 + fw, 0.13), (xd, DOOR_Y1 - fw, 0.13), (xd, DOOR_Y1 - fw, DOOR_H - 0.06), (xd, DOOR_Y0 + fw, DOOR_H - 0.06)]
dg.f.append((0, 1, 2, 3)); dg.mi.append(0); dg.uv.append(None); dg.obj("doorglass", [M["doorglass"]])

# server hall: cold aisle running away from the door, racks with cyan/azure status LEDs, cyan-lit ceiling
rk = MB(); led = MB(); rr = random.Random(5)
for side, yf in ((1, 0.05), (-1, -2.15)):
    for j in range(9):
        x = 5.6 + j * 0.62
        rk.box(x + 0.01, x + 0.61, yf, yf + side * 1.1, 0, 2.05, 0)
        for u in range(40):
            if rr.random() < 0.45:
                z = 0.15 + u * 0.044; yl = yf - side * 0.002; xl = x + rr.uniform(0.05, 0.5)
                led.box(xl, xl + 0.006, yl, yl - side * 0.003, z, z + 0.004, 0 if rr.random() < 0.7 else 1)
    led.box(5.6, 11.2, yf - side * 0.01, yf - side * 0.02, 2.06, 2.08, 2)
rk.box(5.05, 12.5, -3.0, 2.0, 3.0, 3.1, 0); rk.box(12.0, 12.1, -3.0, 2.0, 0, 3.0, 0)
rk.obj("racks", [M["rack"]], bevel=0.002); led.obj("leds", [M["cyl"], M["azl"], M["cystrip"]])
aimed_area("hall_spill", (5.25, (DOOR_Y0 + DOOR_Y1) / 2, 1.25), (0.5, -0.5, 0.6), 0.8, 180.0, lin("#22D3EE")[:3], sy=1.9)
for x in (6.5, 8.5, 10.5):
    aimed_area("hall_top", (x, -1.05, 2.9), (x, -1.05, 0), 1.6, 380.0, lin("#3fc6e6")[:3], sy=0.4)
hp = MB()
for x in (6.5, 8.5, 10.5): hp.box(x - 0.8, x + 0.8, -1.25, -0.85, 2.985, 2.995, 0)
hp.obj("hallpanels", [M["hallpanel"]])

# haze: thin in the switch room, denser in the server hall (gives the doorway its glow)
def haze(name, dens, col, box):
    mv = bpy.data.materials.new(name); mv.use_nodes = True; nv = mv.node_tree.nodes; nv.remove(nv["Principled BSDF"])
    vs = nv.new("ShaderNodeVolumePrincipled"); vs.inputs["Density"].default_value = dens; vs.inputs["Color"].default_value = lin(col)
    vs.inputs["Anisotropy"].default_value = 0.35; mv.node_tree.links.new(vs.outputs[0], nv["Material Output"].inputs["Volume"])
    mb = MB(); mb.box(*box, 0); o = mb.obj(name, [mv]); o.visible_shadow = False
if A.haze:                       # optional volumetrics (off by default: too slow for the 1440p budget)
    haze("haze_room", 0.02, "#c7b8f0", (-2.0, WALL_X - 0.02, CORR_Y + 0.01, -0.03, 0.01, 2.95))
    haze("haze_hall", 0.06, "#bfe9f2", (WALL_X + 0.16, 11.9, -2.1, 0.0, 0.01, 2.95))

wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = lin("#0d0a24"); wd.node_tree.nodes["Background"].inputs[1].default_value = 0.3

# =====================================================================================================================
# camera: 50 mm, f/2.2, macro slider -- one sine cycle along the lineup per loop
# =====================================================================================================================
CAM0 = Vector((-0.90, -0.34, 1.60)); TGT = Vector((0.60, -0.02, 1.50)); SLIDE = 0.045
LENS = 40
if os.environ.get("CAMP"):
    _p = [float(v) for v in os.environ["CAMP"].split(",")]; CAM0, TGT, LENS = Vector(_p[0:3]), Vector(_p[3:6]), _p[6]
cam = bpy.data.cameras.new("cam"); cam.lens = LENS; cam.sensor_width = 36; cam.sensor_fit = 'HORIZONTAL'
cam.dof.use_dof = True; cam.dof.aperture_fstop = 2.8; cam.dof.aperture_blades = 7; cam.dof.aperture_rotation = 0.2
cam.clip_start = 0.02
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
co.rotation_euler = (TGT - CAM0).to_track_quat('-Z', 'Y').to_euler()
co.location = CAM0
FOCUS = Vector((-0.145, -0.075, 1.60))                                             # hero energy meter cover
fe = empty("focus", FOCUS); cam.dof.focus_object = fe
anim(co, "location", 0, lambda f: CAM0.x + SLIDE * math.sin(TAU * (f - 1) / NF))
anim(co, "location", 1, lambda f: CAM0.y + 0.012 * math.sin(TAU * (f - 1) / NF + 0.8))
anim(co, "location", 2, lambda f: CAM0.z + 0.006 * math.sin(TAU * (f - 1) / NF))

# =====================================================================================================================
# render settings
# =====================================================================================================================
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.06; cy.adaptive_min_samples = 4
try: cy.denoising_prefilter = 'ACCURATE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
except Exception: pass
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 2; cy.volume_bounces = 0
cy.transparent_max_bounces = 8; cy.volume_step_rate = 3.0; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0; cy.use_auto_tile = True; cy.tile_size = 1024; cy.seed = 0
sc.render.use_persistent_data = True
for k in ('cyl', 'azl', 'cystrip', 'hallpanel', 'diff', 'lamp_on', 'lamp_gold'):   # small emitters: their real lights do the lighting
    M[k].cycles.emission_sampling = 'NONE'
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = -0.9

def post(path, frame):
    """gentle lens finish: soft vignette, faint lateral chromatic aberration, fine grain (deterministic, loops)"""
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0; Hh, Ww, _ = im.shape
    yy, xx = np.mgrid[0:Hh, 0:Ww].astype(np.float32); nx = (xx - Ww / 2) / (Ww / 2); ny = (yy - Hh / 2) / (Hh / 2)
    vig = 1.0 - 0.18 * ((nx * nx + ny * ny) * 0.6) ** 1.25
    out = np.empty_like(im)
    for ch, k in ((0, 1.0007), (1, 1.0), (2, 0.9993)):
        sx = (xx - Ww / 2) * k + Ww / 2; sy = (yy - Hh / 2) * k + Hh / 2
        x0 = np.clip(np.floor(sx).astype(int), 0, Ww - 2); y0 = np.clip(np.floor(sy).astype(int), 0, Hh - 2)
        fx = np.clip(sx - x0, 0, 1); fy = np.clip(sy - y0, 0, 1); c = im[..., ch]
        out[..., ch] = (c[y0, x0] * (1 - fx) * (1 - fy) + c[y0, x0 + 1] * fx * (1 - fy) + c[y0 + 1, x0] * (1 - fx) * fy + c[y0 + 1, x0 + 1] * fx * fy)
    out *= vig[..., None]
    g = np.random.default_rng(1000 + (frame - 1) % NF).normal(0.0, 1.0, (Hh, Ww)).astype(np.float32)
    out += g[..., None] * 0.010 * (0.35 + 0.65 * np.sqrt(np.clip(out.mean(-1, keepdims=True), 0, 1)))
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=6)

if A.check:
    from bpy_extras.object_utils import world_to_camera_view
    pts = dict(kwh=FOCUS, kwh_tl=Vector((-0.225, -0.08, 1.69)), grid_r=Vector((0.82, -0.03, 1.66)), lamps=Vector((-0.215, -0.03, 1.468)),
               door_l=Vector((WALL_X, DOOR_Y0, 1.0)), door_r=Vector((WALL_X, DOOR_Y1, 1.0)), door_top=Vector((WALL_X, -0.6, DOOR_H)),
               bus3=Vector((X0 + 4 * CW + 0.3, 0.12, 1.195)), bus2=Vector((X0 + 3 * CW + 0.3, 0.12, 1.195)))
    for f in (1, 75, 150, 225):
        sc.frame_set(f); bpy.context.view_layer.update()
        print("frame", f, " ".join("%s=(%.2f,%.2f)" % (k, *world_to_camera_view(sc, co, v)[:2]) for k, v in pts.items()),
              "focus=%.3f" % (co.matrix_world.translation - FOCUS).length)
    raise SystemExit

def _bench(f):
    """temporary speed probe (only if bench.json exists next to the script): per-frame setting toggles"""
    p = os.path.join(HERE, "bench.json")
    if not os.path.exists(p): return
    import json; v = json.load(open(p)).get(str(f), "")
    if v == "matov":
        mo = bpy.data.materials.get("OV") or mat("OV", "#808080", 0.5); bpy.context.view_layer.material_override = mo
    else: bpy.context.view_layer.material_override = None
    cam.dof.use_dof = v != "nodof"
    cy.use_auto_tile = v != "notile"; cy.adaptive_min_samples = 0 if v == "amin0" else 4
    sc.render.use_motion_blur = v != "nomb"; cy.use_denoising = v != "nodn"; cy.max_bounces = 1 if v == "b1" else 3
    for o in sc.objects:
        if o.type == 'MESH' and o.name.split('.')[0] in ("glass", "cover", "doorglass", "face"): o.hide_render = v == "noglass"
        if o.type == 'LIGHT': o.hide_render = (v == "fewlights" and o.data.type == 'POINT')
    print("BENCH", f, v, flush=True)

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    _bench(f)
    t0 = time.time(); bpy.ops.render.render(write_still=True); t1 = time.time()
    if not A.no_post: post(sc.render.filepath, f)
    print("FRAME %d  %.1f s (render %.1f, post %.1f)  %dx%d samples=%d" % (f, time.time() - t0, t1 - t0, time.time() - t1, W, H, A.samples), flush=True)
