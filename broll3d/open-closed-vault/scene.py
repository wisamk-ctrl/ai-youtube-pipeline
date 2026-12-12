"""open-closed-vault: two server cabinets side by side in a clean lab, path-traced in Blender Cycles. Built from nothing.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--build-only]
Frames are 1-based; a clip is frames 1..300 (30 fps, 10 s). Seamless loop: the camera arcs around a point between the
two cabinets on a pure sine (one full cycle per 300 frames, keyed on every frame from 0 to 302 with linear
interpolation), and the few breathing activity LEDs run whole cycles too, so frame 301 == frame 1.
--preview : 640x360, 12 samples (look-dev). Final: 16 samples (adaptive + OIDN). --haze adds a thin volume (slow).
Locally, every render goes through the shared lock (flock ../cycles.lock python3 scene.py ...).
Left: a sealed brushed-steel vault cabinet with a heavy round spun-steel door and hand wheel (closed model).
Right: a glass-walled cabinet whose server boards, cables and amber light are fully visible (open weights); the one
gold-lit tray is "the thing that matters". Colour is light, not paint: amber LED posts and a gold tray strip inside the
glass cabinet, azure wall wash, cyan floor cove, violet fill; surfaces are steel, aluminium, glass, concrete.
Textures (glass smudges/fingerprints, steel scratches, PCB) are generated with numpy into ./tex at build time.
"""
import argparse, math, os, random, time
import numpy as np
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="out"); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--haze", action="store_true"); ap.add_argument("--build-only", action="store_true")
A = ap.parse_args()
if A.preview: A.res, A.samples = "640x360", 12
W, H = (int(v) for v in A.res.split("x"))
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

FPS, NF = 30, 300
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
TAU = 2 * math.pi

# =====================================================================================================================
# generated textures (numpy, deterministic)
# =====================================================================================================================
def upsample(a, h, w):
    """bilinear resize of a small 2D array to (h, w), wrapping (tileable)"""
    sh, sw = a.shape
    y = np.arange(h) * sh / h; x = np.arange(w) * sw / w
    y0 = np.floor(y).astype(int); x0 = np.floor(x).astype(int); fy = (y - y0)[:, None]; fx = (x - x0)[None, :]
    fy = fy * fy * (3 - 2 * fy); fx = fx * fx * (3 - 2 * fx)
    y1 = (y0 + 1) % sh; x1 = (x0 + 1) % sw
    a00 = a[y0][:, x0]; a01 = a[y0][:, x1]; a10 = a[y1][:, x0]; a11 = a[y1][:, x1]
    return (a00 * (1 - fx) + a01 * fx) * (1 - fy) + (a10 * (1 - fx) + a11 * fx) * fy

def fbm(rs, h, w, base=4, octaves=6, gain=0.55):
    out = np.zeros((h, w)); amp, tot, s = 1.0, 0.0, base
    for _ in range(octaves):
        out += amp * upsample(rs.rand(s, max(1, int(s * w / h))), h, w); tot += amp; amp *= gain; s *= 2
    return out / tot

def blur(a, n=1):
    for _ in range(n):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5.0
    return a

def stroke(img, rs, x0, y0, ang, length, val, curve=0.0, width=1):
    t = np.arange(0, length, 0.5)
    a = ang + curve * (t / max(length, 1) - 0.5)
    xs = (x0 + np.cumsum(np.cos(a)) * 0.5).astype(int) % img.shape[1]
    ys = (y0 + np.cumsum(np.sin(a)) * 0.5).astype(int) % img.shape[0]
    fade = np.sin(np.linspace(0, math.pi, len(t))) ** 0.5
    for d in range(width):
        np.maximum.at(img, ((ys + d) % img.shape[0], xs), val * fade)

def oval(img, cx, cy, rx, ry, ang, val, rs, mottle=0.5):
    h, w = img.shape; r = int(max(rx, ry) * 1.3) + 2
    y0, y1, x0, x1 = max(0, int(cy) - r), min(h, int(cy) + r), max(0, int(cx) - r), min(w, int(cx) + r)
    if y1 <= y0 or x1 <= x0: return
    yy, xx = np.mgrid[y0:y1, x0:x1]; dx, dy = xx - cx, yy - cy
    c, s = math.cos(ang), math.sin(ang); u = (dx * c + dy * s) / rx; v = (-dx * s + dy * c) / ry
    d = np.sqrt(u * u + v * v); m = np.clip(1 - d, 0, 1) ** 0.7
    rid = 0.5 + 0.5 * np.sin(d * 9.0 * max(rx, ry) / 6.0 + rs.rand() * 6)     # suggestion of ridges on big prints
    m = m * ((1 - mottle) + mottle * rid * rs.rand(*m.shape) ** 0.3)
    img[y0:y1, x0:x1] = np.maximum(img[y0:y1, x0:x1], val * m)

def save_img(name, arr, color=False):
    """arr: HxWx3 float 0..1 (row 0 = top). Saved to tex/ and loaded back as a Blender image."""
    p = os.path.join(TEX, name + ".png"); h, w = arr.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False)
    rgba = np.ones((h, w, 4), np.float32); rgba[..., :3] = np.clip(arr, 0, 1)
    im.pixels.foreach_set(rgba[::-1].ravel())
    im.filepath_raw = p; im.file_format = 'PNG'; im.save()
    im.colorspace_settings.name = 'sRGB' if color else 'Non-Color'
    return im

def tex_glass():
    rs = np.random.RandomState(11); h, w = 2432, 1024          # 0.78 x 1.84 m pane: ~0.76 mm/px
    sm = fbm(rs, h, w, 3, 6) ** 2.2 * 0.18                      # thin uneven film
    wipe = np.zeros((h, w))
    for _ in range(26):                                          # cleaning-cloth swirls
        cx, cy, R = rs.uniform(0, w), rs.uniform(0, h), rs.uniform(90, 330)
        a0 = rs.uniform(0, TAU); L = rs.uniform(1.5, 4.5)
        for k in range(14):
            r = R + k * 3.0; t = np.linspace(a0, a0 + L, int(R * L))
            xs = (cx + r * np.cos(t)).astype(int); ys = (cy + r * np.sin(t)).astype(int)
            ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
            np.maximum.at(wipe, (ys[ok], xs[ok]), rs.uniform(0.15, 0.4) * np.sin(np.linspace(0, math.pi, len(t)))[ok])
    wipe = blur(wipe, 3) * (0.4 + fbm(rs, h, w, 8, 4))
    fp = np.zeros((h, w))
    hx, hy = 70, h * 0.47                                        # handle side: dense prints and a palm smear
    for _ in range(70):
        oval(fp, hx + rs.normal(0, 60), hy + rs.normal(0, 210), rs.uniform(10, 15), rs.uniform(13, 20), rs.uniform(-0.6, 0.6),
             rs.uniform(0.45, 0.95), rs)
    for _ in range(4):
        oval(fp, hx + rs.uniform(30, 160), hy + rs.uniform(-260, 200), rs.uniform(45, 70), rs.uniform(70, 110), rs.uniform(-0.4, 0.4),
             rs.uniform(0.25, 0.45), rs, 0.8)
    for _ in range(55):                                          # stray prints elsewhere
        oval(fp, rs.uniform(0, w), rs.uniform(h * 0.15, h * 0.9), rs.uniform(9, 14), rs.uniform(12, 19), rs.uniform(-1, 1),
             rs.uniform(0.3, 0.8), rs)
    for _ in range(14):                                          # finger drags
        stroke(fp, rs, rs.uniform(0, w), rs.uniform(h * 0.2, h * 0.85), rs.uniform(-0.4, 0.4) + math.pi / 2 * rs.randint(0, 2),
               rs.uniform(60, 260), rs.uniform(0.3, 0.6), rs.uniform(-0.8, 0.8), 8)
    fp = blur(fp, 1)
    dust = (rs.rand(h, w) > 0.9975) * rs.uniform(0.4, 1.0, (h, w)); dust = blur(dust, 1) * 3
    dust += np.clip(np.linspace(-1.0, 1.0, h)[:, None], 0, 1) ** 3 * fbm(rs, h, w, 16, 4) * 0.3   # more dust low down
    smudge = np.clip(sm + wipe * 0.6 + fp, 0, 1)
    return save_img("glass_smudge", np.dstack([smudge, np.clip(dust, 0, 1), fp]))

def tex_steel():
    rs = np.random.RandomState(5); n = 2048                     # box-projected at ~1.4 m per tile
    sc_ = np.zeros((n, n))
    for _ in range(1400):
        horiz = rs.rand() < 0.7
        ang = rs.normal(0, 0.12) if horiz else rs.uniform(0, TAU)
        stroke(sc_, rs, rs.uniform(0, n), rs.uniform(0, n), ang, rs.exponential(70) + 8, rs.uniform(0.15, 0.9) ** 2, rs.normal(0, 0.3))
    for _ in range(40):                                          # a few deeper gouges/tool marks
        stroke(sc_, rs, rs.uniform(0, n), rs.uniform(0, n), rs.uniform(0, TAU), rs.uniform(30, 160), 1.0, rs.normal(0, 0.6), 2)
    fp = np.zeros((n, n))
    for _ in range(160):
        cx, cy = rs.uniform(0, n), rs.uniform(0, n)
        for k in range(rs.randint(1, 5)):
            oval(fp, cx + k * 22 + rs.normal(0, 4), cy + rs.normal(0, 10), rs.uniform(9, 13), rs.uniform(12, 18), rs.normal(0, 0.3),
                 rs.uniform(0.3, 0.8), rs)
    grime = fbm(rs, n, n, 4, 7)
    return save_img("steel_wear", np.dstack([np.clip(sc_, 0, 1), blur(fp, 1), grime]))

def tex_pcb():
    rs = np.random.RandomState(9); n = 1024
    base = np.array([0.020, 0.035, 0.085])                     # deep-blue solder mask
    img = np.ones((n, n, 3)) * base
    tr = np.zeros((n, n))
    for _ in range(420):                                         # manhattan + 45-degree traces under the mask
        x, y = rs.randint(0, n), rs.randint(0, n); wdt = rs.choice([1, 1, 2, 3])
        for seg in range(rs.randint(2, 5)):
            d = rs.randint(0, 8) * math.pi / 4 if rs.rand() < 0.3 else rs.randint(0, 4) * math.pi / 2
            L = rs.randint(20, 180)
            for t in range(L):
                xx, yy = int(x + t * math.cos(d)) % n, int(y + t * math.sin(d)) % n; tr[yy:yy + wdt, xx:xx + wdt] = 1
            x, y = int(x + L * math.cos(d)) % n, int(y + L * math.sin(d)) % n
    img += tr[..., None] * np.array([0.03, 0.05, 0.10])
    pads = np.zeros((n, n))
    for _ in range(900):                                         # ENIG gold pads and vias
        x, y = rs.randint(0, n - 8), rs.randint(0, n - 8); s = rs.choice([2, 3, 4, 6])
        pads[y:y + s, x:x + s] = 1
    for _ in range(40):                                          # fine-pitch pad rows
        x, y = rs.randint(0, n - 120), rs.randint(0, n - 10); hz = rs.rand() < 0.5
        for k in range(rs.randint(8, 30)):
            if hz: pads[y:y + 6, x + k * 4:x + k * 4 + 2] = 1
            else: pads[y + k * 4:y + k * 4 + 2, x:x + 6] = 1
    img = img * (1 - pads[..., None]) + pads[..., None] * np.array([0.62, 0.48, 0.26])
    silk = np.zeros((n, n))
    for _ in range(60):                                          # component outlines only (no text)
        x, y = rs.randint(0, n - 100), rs.randint(0, n - 100); a, b = rs.randint(20, 100), rs.randint(14, 80)
        silk[y, x:x + a] = silk[y + b, x:x + a] = 1; silk[y:y + b, x] = silk[y:y + b + 1, x + a] = 1
    img = img * (1 - silk[..., None] * 0.8) + silk[..., None] * 0.55
    return save_img("pcb", img, color=True)

IMG_GLASS, IMG_STEEL, IMG_PCB = tex_glass(), tex_steel(), tex_pcb()

# =====================================================================================================================
# helpers
# =====================================================================================================================
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    b.distribution = 'GGX'
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

def node(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        if k.startswith("i_"): n.inputs[k[2:].replace("_", " ")].default_value = v
        else: setattr(n, k, v)
    return n

def math_(nt, op, a, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): n.inputs[i].default_value = v
        else: nt.links.new(v, n.inputs[i])
    return n.outputs[0]

def maprange(nt, v, a, b, c, d):
    n = nt.nodes.new("ShaderNodeMapRange"); n.inputs[1].default_value = a; n.inputs[2].default_value = b
    n.inputs[3].default_value = c; n.inputs[4].default_value = d; nt.links.new(v, n.inputs[0]); return n.outputs[0]

def mixcol(nt, fac, c1, c2):
    n = nt.nodes.new("ShaderNodeMix"); n.data_type = 'RGBA'
    for sock, v in ((n.inputs[0], fac), (n.inputs[6], c1), (n.inputs[7], c2)):
        if isinstance(v, (int, float)): sock.default_value = v
        elif isinstance(v, (list, tuple)): sock.default_value = v
        else: nt.links.new(v, sock)
    return n.outputs[2]

def steel_wear_tex(nt, scale=0.7, coord="Object"):
    tc = nt.nodes["Texture Coordinate"] if "Texture Coordinate" in nt.nodes else nt.nodes.new("ShaderNodeTexCoord")
    mp = node(nt, "ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs[coord], mp.inputs[0])
    im = node(nt, "ShaderNodeTexImage", image=IMG_STEEL, projection='BOX', projection_blend=0.0)
    nt.links.new(mp.outputs[0], im.inputs[0])
    sp = node(nt, "ShaderNodeSeparateColor"); nt.links.new(im.outputs[0], sp.inputs[0])
    return tc, sp.outputs[0], sp.outputs[1], sp.outputs[2]

def brushed(name, col="#b4b8bf", r_lo=0.16, r_hi=0.32, brush="x", aniso=0.75, dark="#55585e", wear_scale=0.7, metal=1.0,
            streak=0.06, prints=1.0):
    """brushed stainless: anisotropic highlights along the grain, streak bump, scratches, fingerprints and grime from the
    generated steel_wear map (box projected). brush: 'x' or 'z' straight grain, 'radial' spun (concentric) grain."""
    m = mat(name, col, r_lo, metal); nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    tc, scr, fp, gr = steel_wear_tex(nt, wear_scale)
    gr2 = maprange(nt, gr, 0.3, 0.75, 0.0, 1.0)
    rough = math_(nt, 'ADD', maprange(nt, gr2, 0, 1, r_lo, r_hi), math_(nt, 'MULTIPLY', scr, 0.12))
    rough = math_(nt, 'ADD', rough, math_(nt, 'MULTIPLY', fp, 0.25 * prints), clamp=True)
    L.new(rough, b.inputs["Roughness"])
    c = mixcol(nt, math_(nt, 'MULTIPLY', gr2, 0.18), lin(col), lin(dark))
    c = mixcol(nt, math_(nt, 'MULTIPLY', fp, 0.25 * prints), c, lin("#8a8578"))
    c = mixcol(nt, math_(nt, 'MULTIPLY', scr, 0.12), c, lin("#cfd2d8"))
    L.new(c, b.inputs["Base Color"])
    b.inputs["Anisotropic"].default_value = aniso
    an = math_(nt, 'MULTIPLY', math_(nt, 'SUBTRACT', 1.0, math_(nt, 'MULTIPLY', fp, 0.8)), aniso)
    L.new(an, b.inputs["Anisotropic"])
    # grain: tangent + a streak bump
    if brush == "radial":
        tg = node(nt, "ShaderNodeTangent", direction_type='RADIAL', axis='Z'); L.new(tg.outputs[0], b.inputs["Tangent"])
        sep = node(nt, "ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
        rr = math_(nt, 'SQRT', math_(nt, 'ADD', math_(nt, 'POWER', sep.outputs[0], 2.0), math_(nt, 'POWER', sep.outputs[1], 2.0)))
        cv = node(nt, "ShaderNodeCombineXYZ"); L.new(math_(nt, 'MULTIPLY', rr, 900.0), cv.inputs[0])
        L.new(math_(nt, 'MULTIPLY', sep.outputs[2], 40.0), cv.inputs[2])
        sv = cv.outputs[0]
    else:
        cvt = node(nt, "ShaderNodeCombineXYZ"); cvt.inputs[0].default_value = 1.0 if brush == "x" else 0.0
        cvt.inputs[2].default_value = 1.0 if brush == "z" else 0.0; L.new(cvt.outputs[0], b.inputs["Tangent"])
        vm = node(nt, "ShaderNodeVectorMath", operation='MULTIPLY')
        vm.inputs[1].default_value = (3.0, 700.0, 700.0) if brush == "x" else (700.0, 700.0, 3.0)
        L.new(tc.outputs["Object"], vm.inputs[0]); sv = vm.outputs[0]
    nz = node(nt, "ShaderNodeTexNoise", i_Scale=1.0, i_Detail=2.0, i_Roughness=0.6); L.new(sv, nz.inputs["Vector"])
    h = nz.outputs[0]                     # grain only: scratches live in roughness/colour (keeps the bump cheap)
    bp = node(nt, "ShaderNodeBump", i_Strength=streak, i_Distance=0.0004); L.new(h, bp.inputs["Height"])
    L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def anodised(name, col="#17181c", rough=0.35):
    m = mat(name, col, rough, 0.9); nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    tc, scr, fp, gr = steel_wear_tex(nt, 1.3)
    L.new(math_(nt, 'ADD', maprange(nt, gr, 0.3, 0.75, rough - 0.08, rough + 0.12), math_(nt, 'MULTIPLY', fp, 0.25), clamp=True), b.inputs["Roughness"])
    L.new(mixcol(nt, math_(nt, 'MULTIPLY', scr, 0.5), lin(col), lin("#8d9096")), b.inputs["Base Color"])
    return m

def hole_mask(nt, scale, radius, plane="XZ", square=False):
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); com = N.new("ShaderNodeCombineXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    a, b = {"YZ": (1, 2), "XY": (0, 1), "XZ": (0, 2)}[plane]
    L.new(sep.outputs[a], com.inputs[0]); L.new(sep.outputs[b], com.inputs[1])
    v = N.new("ShaderNodeTexVoronoi"); v.voronoi_dimensions = '2D'; v.inputs["Scale"].default_value = scale
    v.inputs["Randomness"].default_value = 0.0; L.new(com.outputs[0], v.inputs["Vector"])
    if square: v.distance = 'CHEBYCHEV'
    return maprange(nt, v.outputs["Distance"], radius + 0.03, radius - 0.03, 0.0, 1.0)

def perforated(name, col, scale, radius=0.33, plane="XZ", metal=0.8, rough=0.4, square=False):
    m = mat(name, col, rough, metal); nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    hole = hole_mask(nt, scale, radius, plane, square)
    L.new(mixcol(nt, hole, lin(col), (0.002, 0.002, 0.003, 1)), b.inputs["Base Color"])
    bp = node(nt, "ShaderNodeBump", i_Strength=0.8, i_Distance=0.0015); L.new(math_(nt, 'SUBTRACT', 1.0, hole), bp.inputs["Height"])
    L.new(bp.outputs[0], b.inputs["Normal"]); return m

def emis(name, col, strength):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree; nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = lin(col); e.inputs[1].default_value = strength
    nt.links.new(e.outputs[0], nt.nodes["Material Output"].inputs[0])
    try: m.cycles.emission_sampling = 'NONE'    # emitters are seen, not sampled: area lights do the lighting
    except Exception: pass
    return m

class MB:
    """mesh builder: boxes, cylinders, lathes, tori; one material index per part"""
    def __init__(s): s.v, s.f, s.mi, s.sm = [], [], [], []
    def box(s, x0, x1, y0, y1, z0, z1, m=0):
        o = len(s.v)
        s.v += [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            s.f.append(tuple(o + i for i in f)); s.mi.append(m); s.sm.append(False)
    def cbox(s, cx, cy, cz, sx, sy, sz, m=0):
        s.box(cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2, cz - sz / 2, cz + sz / 2, m)
    def cyl(s, p0, p1, r, n=16, m=0, smooth=True):
        p0, p1 = np.array(p0, float), np.array(p1, float); ax = p1 - p0; ax /= np.linalg.norm(ax)
        t = np.cross(ax, [0, 0, 1.0] if abs(ax[2]) < 0.9 else [1.0, 0, 0]); t /= np.linalg.norm(t); u = np.cross(ax, t)
        o = len(s.v)
        for p in (p0, p1):
            for k in range(n):
                a = TAU * k / n; s.v.append(tuple(p + r * (math.cos(a) * t + math.sin(a) * u)))
        for k in range(n):
            s.f.append((o + k, o + (k + 1) % n, o + n + (k + 1) % n, o + n + k)); s.mi.append(m); s.sm.append(smooth)
        s.f.append(tuple(o + k for k in range(n))[::-1]); s.mi.append(m); s.sm.append(False)
        s.f.append(tuple(o + n + k for k in range(n))); s.mi.append(m); s.sm.append(False)
    def lathe(s, prof, n=96, m=0, center=(0, 0, 0), mats=None):
        """revolve (r, z) profile about local Z; r == 0 closes with a fan. mats: per-segment material list"""
        cx, cy, cz = center; rows = []
        for (r, z) in prof:
            if r <= 1e-6: rows.append([len(s.v)]); s.v.append((cx, cy, cz + z))
            else:
                rows.append(list(range(len(s.v), len(s.v) + n)))
                s.v += [(cx + r * math.cos(TAU * k / n), cy + r * math.sin(TAU * k / n), cz + z) for k in range(n)]
        for i in range(len(rows) - 1):
            a, b = rows[i], rows[i + 1]; mm = mats[i] if mats else m
            for k in range(n):
                if len(a) == 1: f = (a[0], b[k], b[(k + 1) % n])
                elif len(b) == 1: f = (a[k], a[(k + 1) % n], b[0])
                else: f = (a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])
                s.f.append(f); s.mi.append(mm); s.sm.append(True)
    def torus(s, R, r, center, n=64, nr=12, m=0):
        cx, cy, cz = center; o = len(s.v)
        for i in range(n):
            a = TAU * i / n
            for j in range(nr):
                b = TAU * j / nr; rr = R + r * math.cos(b)
                s.v.append((cx + rr * math.cos(a), cy + rr * math.sin(a), cz + r * math.sin(b)))
        for i in range(n):
            for j in range(nr):
                s.f.append((o + i * nr + j, o + ((i + 1) % n) * nr + j, o + ((i + 1) % n) * nr + (j + 1) % nr, o + i * nr + (j + 1) % nr))
                s.mi.append(m); s.sm.append(True)
    def obj(s, name, mats, coll=None, bevel=0.0, seg=2, sharp=40):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        for m in mats: me.materials.append(m)
        for p, i, sm in zip(me.polygons, s.mi, s.sm): p.material_index = i; p.use_smooth = sm or bool(bevel)
        try: me.set_sharp_from_angle(angle=math.radians(sharp))
        except Exception: pass
        o = bpy.data.objects.new(name, me); (coll or sc.collection).objects.link(o)
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = seg; md.limit_method = 'ANGLE'
            md.angle_limit = math.radians(50); md.harden_normals = True
        return o

def instance(coll, loc, rot=(0, 0, 0)):
    e = bpy.data.objects.new("i_" + coll.name, None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = rot; sc.collection.objects.link(e); return e

def area(name, col, energy, size, loc, rot=(0, 0, 0), size_y=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.shape = 'RECTANGLE' if size_y else 'SQUARE'; l.size = size
    if size_y: l.size_y = size_y
    l.energy = energy; l.color = lin(col)[:3] if isinstance(col, str) else col
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; return o

def cable(name, pts, r, m, coll=None):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 2
    cu.resolution_u = 6; cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    cu.materials.append(m); o = bpy.data.objects.new(name, cu); (coll or sc.collection).objects.link(o); return o

def linearise(idb):
    ad = idb.animation_data.action if idb.animation_data else None
    if not ad: return
    try: curves = list(ad.fcurves)
    except AttributeError: curves = [fc for l in ad.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
    for fc in curves:
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

# =====================================================================================================================
# materials
# =====================================================================================================================
M = {}
M["vault_front"] = brushed("vault_front", "#b6b9bf", 0.2, 0.27, "x", 0.8, wear_scale=1.1, prints=0.35)
M["vault_side"] = brushed("vault_side", "#a9adb4", 0.22, 0.32, "z", 0.75, wear_scale=1.0, prints=0.25)
M["vault_door"] = brushed("vault_door", "#bfc2c8", 0.14, 0.26, "radial", 0.85, wear_scale=1.4, prints=0.5)
M["vault_dark"] = brushed("vault_dark", "#3a3c41", 0.3, 0.5, "x", 0.4, dark="#1b1c1f", prints=0.3)
M["chrome"] = brushed("chrome", "#d4d6db", 0.07, 0.18, "radial", 0.4, wear_scale=2.0, streak=0.02)
M["bolt"] = mat("bolt", "#8e9198", 0.3, 1.0)
M["gap"] = mat("gap", "#050506", 0.7)
M["rubber"] = mat("rubber", "#0b0b0c", 0.75)
M["keypad"] = mat("keypad", "#05070c", 0.08, 0.0, coat=0.0)
M["keyglow"] = emis("keyglow", "#3B82F6", 1.6)
M["led_cyan"] = emis("led_cyan", "#22D3EE", 25.0)
M["alu_frame"] = anodised("alu_frame", "#16171b", 0.32)
M["alu_raw"] = brushed("alu_raw", "#a7abb2", 0.28, 0.45, "x", 0.5, wear_scale=2.0, streak=0.03, prints=0.3)
M["alu_raw_z"] = brushed("alu_raw_z", "#9ea2a9", 0.25, 0.42, "z", 0.5, wear_scale=2.0, streak=0.03, prints=0.6)
M["back_perf"] = perforated("back_perf", "#1c1d22", 160.0, 0.36, "XZ", 0.6, 0.45)
M["top_perf"] = perforated("top_perf", "#1c1d22", 120.0, 0.36, "XY", 0.6, 0.45)
M["rail"] = perforated("rail", "#2b2d33", 55.0, 0.30, "XZ", 0.8, 0.35, square=True)
M["heatsink"] = mat("heatsink", "#b8bcc4", 0.32, 1.0)
M["dimm"] = mat("dimm", "#16171b", 0.45, 0.5)
M["fan"] = mat("fan", "#0d0d10", 0.55)
M["chip"] = mat("chip", "#0b0c0e", 0.3, 0.0)
M["copper"] = mat("copper", "#b87a4b", 0.3, 1.0)
M["port"] = mat("port", "#07070a", 0.5, 0.3)
M["led_amber"] = emis("led_amber", "#F59E0B", 18.0)
M["led_gold"] = emis("led_gold", "#D9B13B", 14.0)
M["diff_amber"] = emis("diff_amber", "#F59E0B", 10.0)
M["cab_black"] = mat("cab_black", "#0e0e10", 0.5)
M["cab_blue"] = mat("cab_blue", "#1f3f9e", 0.45)
M["cab_grey"] = mat("cab_grey", "#8f9299", 0.5)
M["cab_yellow"] = mat("cab_yellow", "#d9a21c", 0.5)
pcb = mat("pcb", "#0d1b3d", 0.32, 0.0, coat=0.3); nt = pcb.node_tree
tcp = nt.nodes.new("ShaderNodeTexCoord"); ip = node(nt, "ShaderNodeTexImage", image=IMG_PCB)
nt.links.new(tcp.outputs["Generated"], ip.inputs[0]); nt.links.new(ip.outputs[0], nt.nodes["Principled BSDF"].inputs["Base Color"])
M["pcb"] = pcb

# activity LEDs: slow breathing, whole cycles per loop (1, 2, 3 per 10 s), never flashing
for i, (col, cyc, ph) in enumerate((("#3B82F6", 1, 0.0), ("#22D3EE", 2, 1.3), ("#3B82F6", 3, 2.1))):
    m = emis("act%d" % i, col, 10.0); M["act%d" % i] = m
    s = m.node_tree.nodes["Emission"].inputs[1]
    for f in range(0, NF + 3):
        s.default_value = 10.0 * (0.55 + 0.45 * math.sin(TAU * cyc * (f - 1) / NF + ph)); s.keyframe_insert("default_value", frame=f)
    linearise(m.node_tree)

def glass_mat(name, w, h, off=(0, 0)):
    """8 mm float glass: clear transmission; smudges, prints and dust from glass_smudge raise roughness and add a faint
    diffuse film; a black ceramic frit border (screen-printed) around the edge, as real cabinet doors have."""
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin("#f2f7f5"); b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["Thin Wall"].default_value = True
    b.inputs["IOR"].default_value = 1.52; b.inputs["Roughness"].default_value = 0.0
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = node(nt, "ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], sep.inputs[0])
    uv = node(nt, "ShaderNodeCombineXYZ")
    L.new(math_(nt, 'ADD', math_(nt, 'MULTIPLY', sep.outputs[0], w / 0.78), off[0]), uv.inputs[0])
    L.new(math_(nt, 'ADD', math_(nt, 'MULTIPLY', sep.outputs[2], h / 1.84), off[1]), uv.inputs[1])
    im = node(nt, "ShaderNodeTexImage", image=IMG_GLASS, extension='REPEAT'); L.new(uv.outputs[0], im.inputs[0])
    sp = node(nt, "ShaderNodeSeparateColor"); L.new(im.outputs[0], sp.inputs[0])
    smud, dust = sp.outputs[0], sp.outputs[1]
    L.new(math_(nt, 'ADD', math_(nt, 'MULTIPLY', smud, 0.45), math_(nt, 'MULTIPLY', dust, 0.2), clamp=True), b.inputs["Roughness"])
    film = node(nt, "ShaderNodeBsdfDiffuse"); film.inputs[0].default_value = lin("#c9c6bf")
    fac = math_(nt, 'ADD', math_(nt, 'MULTIPLY', smud, 0.14), math_(nt, 'MULTIPLY', dust, 0.25), clamp=True)
    mx = nt.nodes.new("ShaderNodeMixShader"); L.new(fac, mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(film.outputs[0], mx.inputs[2])
    # frit border: distance to the pane edge in metres
    fx = math_(nt, 'MINIMUM', math_(nt, 'MULTIPLY', sep.outputs[0], w), math_(nt, 'MULTIPLY', math_(nt, 'SUBTRACT', 1.0, sep.outputs[0]), w))
    fz = math_(nt, 'MINIMUM', math_(nt, 'MULTIPLY', sep.outputs[2], h), math_(nt, 'MULTIPLY', math_(nt, 'SUBTRACT', 1.0, sep.outputs[2]), h))
    fr = maprange(nt, math_(nt, 'MINIMUM', fx, fz), 0.03, 0.0285, 0.0, 1.0)
    frit = node(nt, "ShaderNodeBsdfPrincipled"); frit.inputs["Base Color"].default_value = lin("#060607"); frit.inputs["Roughness"].default_value = 0.18
    mx2 = nt.nodes.new("ShaderNodeMixShader"); L.new(fr, mx2.inputs[0]); L.new(mx.outputs[0], mx2.inputs[1]); L.new(frit.outputs[0], mx2.inputs[2])
    L.new(mx2.outputs[0], nt.nodes["Material Output"].inputs[0])
    return m

# =====================================================================================================================
# the lab: polished concrete floor with saw cuts, panelled walls, ceiling fixtures, coloured coves
# =====================================================================================================================
fl = mat("floor", "#7d7f85", 0.3); nt = fl.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
tcf = nt.nodes.new("ShaderNodeTexCoord")
n1 = node(nt, "ShaderNodeTexNoise", i_Scale=1.6, i_Detail=5.0, i_Roughness=0.62); L.new(tcf.outputs["Object"], n1.inputs["Vector"])
n2 = node(nt, "ShaderNodeTexNoise", i_Scale=40.0, i_Detail=2.0, i_Roughness=0.7); L.new(tcf.outputs["Object"], n2.inputs["Vector"])
col = mixcol(nt, maprange(nt, n1.outputs[0], 0.35, 0.68, 0, 1), lin("#8b8d93"), lin("#5f6168"))
sepf = node(nt, "ShaderNodeSeparateXYZ"); L.new(tcf.outputs["Object"], sepf.inputs[0])
def sawcut(v, pitch):
    return maprange(nt, math_(nt, 'ABSOLUTE', math_(nt, 'SUBTRACT', math_(nt, 'FRACT', math_(nt, 'DIVIDE', v, pitch)), 0.5)), 0.4985, 0.4995, 0, 1)
cut = math_(nt, 'MAXIMUM', sawcut(sepf.outputs[0], 1.5), sawcut(math_(nt, 'ADD', sepf.outputs[1], 0.4), 1.5))
L.new(mixcol(nt, math_(nt, 'MULTIPLY', cut, 0.85), col, lin("#202124")), b.inputs["Base Color"])
L.new(math_(nt, 'ADD', maprange(nt, n2.outputs[0], 0.3, 0.75, 0.1, 0.42), math_(nt, 'MULTIPLY', cut, 0.5), clamp=True), b.inputs["Roughness"])
bpf = node(nt, "ShaderNodeBump", i_Strength=0.25, i_Distance=0.002)
L.new(math_(nt, 'SUBTRACT', 0.0, cut), bpf.inputs["Height"]); L.new(bpf.outputs[0], b.inputs["Normal"])
mb = MB(); mb.box(-8, 8, -9, 2.6, -0.05, 0.0); mb.obj("floor", [fl])

M_WALL = perforated("wall", "#606067", 70.0, 0.22, "XZ", 0.0, 0.75); nt = M_WALL.node_tree
nw = node(nt, "ShaderNodeTexNoise", i_Scale=6.0, i_Detail=3.0); tw = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tw.outputs["Object"], nw.inputs["Vector"])
bc = nt.nodes["Principled BSDF"].inputs["Base Color"].links[0].from_node      # vary the panel paint under the holes
nt.links.new(mixcol(nt, maprange(nt, nw.outputs[0], 0.4, 0.6, 0, 0.3), lin("#66666c"), lin("#4a4a50")), bc.inputs[6])
M_SKIRT = brushed("skirt", "#6d7077", 0.25, 0.4, "x", 0.5, prints=0.2)
M_CEIL = mat("ceil", "#2a2a30", 0.8)
WY = 2.45; CZ = 3.3
mb = MB()
for i in range(-7, 7):                                     # back wall: 1.2 m panels with 6 mm shadow gaps
    x = i * 1.2; mb.box(x + 0.003, x + 1.197, WY, WY + 0.03, 0.16, CZ - 0.12, 0)
for j in range(-8, 2):                                     # side walls
    y = j * 1.2
    for sx in (-5.5, 5.5): mb.box(sx - 0.015, sx + 0.015, y + 0.003, y + 1.197, 0.16, CZ - 0.12, 0)
for i in range(-7, 7): mb.box(i * 1.2 + 0.003, i * 1.2 + 1.197, -8.0, -7.97, 0.16, CZ - 0.12, 0)
mb.box(-8, 8, WY + 0.03, WY + 0.2, 0, CZ + 0.2, 2)        # backing (dark, seen only in the gaps)
mb.box(-8, 8, -9, WY + 0.2, CZ, CZ + 0.05, 1)            # ceiling
mb.obj("walls", [M_WALL, M_CEIL, M["gap"]])
mb = MB(); mb.box(-8, 8, WY - 0.06, WY, 0.0, 0.10, 0); mb.box(-8, 8, WY - 0.04, WY, 0.135, 0.16, 0); mb.obj("skirt", [M_SKIRT], bevel=0.003)
# cyan floor cove: an LED strip hidden in the slot between skirting and wall panels, grazing the floor
mb = MB(); mb.box(-8, 8, WY - 0.005, WY, 0.10, 0.135, 0); mb.obj("cove_cyan", [emis("cyan_cove", "#22D3EE", 9.0)])
area("cove_cyan_l", "#22D3EE", 90, 10.0, (0, WY - 0.03, 0.12), (math.radians(-100), 0, 0), size_y=0.02)
# azure wall wash from a ceiling slot along the back wall
mb = MB(); mb.box(-8, 8, WY - 0.12, WY - 0.02, CZ - 0.012, CZ, 0); mb.obj("slot_azure", [emis("azure_slot", "#3B82F6", 6.0)])
area("wash_azure", "#3B82F6", 28, 10.0, (0, WY - 0.08, CZ - 0.02), (math.radians(-12), 0, 0), size_y=0.06, spread=70)

# ceiling: linear fixtures (dim diffuser mesh + area light), warm-neutral white
M_DIFF = emis("diffuser", "#fff3e6", 5.0); M_HOUS = anodised("housing", "#232429", 0.4)
mb = MB(); hb = MB()
for (x, y, ln) in ((0.0, -0.9, 2.4), (0.0, -3.6, 2.4), (-2.6, -1.8, 2.0), (2.6, -1.8, 2.0)):
    mb.box(x - 0.04, x + 0.04, y - ln / 2, y + ln / 2, CZ - 0.06, CZ - 0.058, 0)
    hb.box(x - 0.06, x + 0.06, y - ln / 2 - 0.02, y + ln / 2 + 0.02, CZ - 0.058, CZ, 0)
    area("fx", (1.0, 0.93, 0.84), 110 if y > -2 else 70, 0.08, (x, y, CZ - 0.065), size_y=ln, spread=110)
mb.obj("diffusers", [M_DIFF]); hb.obj("housings", [M_HOUS])
# recessed warm downlights close to the back wall: scallops of light falling off down the panels
for x in (-2.7, -0.9, 0.9, 2.7):
    sp = bpy.data.lights.new("scallop", 'SPOT'); sp.energy = 40; sp.color = (1.0, 0.86, 0.68); sp.spot_size = math.radians(70)
    sp.spot_blend = 0.6; sp.shadow_soft_size = 0.03
    so = bpy.data.objects.new("scallop", sp); sc.collection.objects.link(so); so.location = (x, WY - 0.35, CZ - 0.02)
    so.rotation_euler = (math.radians(20), 0, 0)        # aimed slightly toward the wall
mb = MB()
for x in (-2.7, -0.9, 0.9, 2.7): mb.cyl((x, WY - 0.35, CZ - 0.004), (x, WY - 0.35, CZ - 0.001), 0.04, 24, 0)
mb.obj("downlights", [emis("dl", "#ffe2c0", 3.0)])
# a big soft panel high behind the camera: gives the steel and glass a believable highlight to reflect
# (kept well off to the left: centred behind the camera its mirror image sat on the front glass as a milky slab)
mb = MB(); mb.box(-4.6, -2.6, -7.95, -7.9, 1.4, 2.9, 0); mb.obj("softpanel", [emis("softpanel", "#f4efe8", 0.45)])
area("soft", (1.0, 0.95, 0.9), 120, 2.0, (-3.6, -7.85, 2.15), (math.radians(90), 0, 0), size_y=1.5)
# violet fill: long low-energy sources above and behind, keeps the shadows in the brand
area("violet_a", "#7b4fe0", 85, 6.0, (0, 1.2, CZ - 0.1), size_y=1.5)
area("violet_b", "#6a46d6", 120, 6.0, (0, -3.0, CZ - 0.1), size_y=2.0)

# background racks, far and out of focus, with a few small LEDs (bokeh)
mb = MB(); lb = MB(); rr = random.Random(4)
for x in (-4.4, -3.75, -3.1, 3.1, 3.75, 4.4):
    mb.box(x - 0.3, x + 0.3, 1.2, 2.3, 0.0, 2.1, 0)
    for k in range(rr.randint(5, 10)):
        z = rr.uniform(0.3, 1.9); xx = x + rr.uniform(-0.22, 0.2); lb.box(xx, xx + 0.006, 1.195, 1.2, z, z + 0.004, rr.randint(0, 1))
mb.obj("bg_racks", [perforated("bg_perf", "#121318", 110.0, 0.34, "XZ", 0.5, 0.5)], bevel=0.004)
lb.obj("bg_leds", [emis("bgl0", "#22D3EE", 30.0), emis("bgl1", "#3B82F6", 30.0)])

# =====================================================================================================================
# LEFT: the sealed vault cabinet
# =====================================================================================================================
VX = -0.66; CW, CD, CH = 0.86, 1.0, 2.05; FY = -CD / 2   # front face plane y
DZ = 1.12; DR = 0.33                                    # door centre height, door radius
mb = MB()   # body panels with real seams: side panels split, top plate, front plate
x0, x1 = VX - CW / 2, VX + CW / 2
mb.box(x0 + 0.01, x1 - 0.01, FY + 0.03, -FY - 0.01, 0.09, CH - 0.01, 3)                         # inner carcass (dark gaps)
for (za, zb) in ((0.10, 1.06), (1.064, CH - 0.03)):
    mb.box(x0, x0 + 0.012, FY + 0.035, -FY, za, zb, 1); mb.box(x1 - 0.012, x1, FY + 0.035, -FY, za, zb, 1)
mb.box(x0, x1, FY + 0.035, -FY, CH - 0.026, CH, 1)                                                   # top plate
mb.box(x0 + 0.003, x1 - 0.003, FY, FY + 0.032, 0.10, CH - 0.004, 0)                                  # front plate (thick)
mb.box(x0 + 0.03, x1 - 0.03, FY + 0.03, -FY - 0.03, 0.0, 0.1, 3)                                     # plinth, set back
bevobj = mb.obj("vault_body", [M["vault_front"], M["vault_side"], M["bolt"], M["vault_dark"]], bevel=0.004, seg=3)
mb = MB()
for zb in (0.18, 0.205, 0.23, 0.255, 0.28):                                                          # vent louvres in the front plate
    mb.box(VX - 0.28, VX + 0.28, FY - 0.0005, FY + 0.004, zb, zb + 0.009, 0)
mb.obj("vault_vents", [M["gap"]])
mb = MB()                                                                                             # rivets along the side seams
for sx in (x0 - 0.001, x1 + 0.001):
    for z in np.arange(0.16, CH - 0.05, 0.12):
        for y in (FY + 0.07, -FY - 0.05): mb.cyl((sx, y, z), (sx + (0.004 if sx > VX else -0.004), y, z), 0.0055, 10, 0)
for x in np.arange(x0 + 0.05, x1 - 0.02, 0.1):
    mb.cyl((x, FY - 0.0, CH - 0.03), (x, FY - 0.004, CH - 0.03), 0.0055, 10, 0)
    mb.cyl((x, FY - 0.0, 0.13), (x, FY - 0.004, 0.13), 0.0055, 10, 0)
mb.obj("rivets", [M["bolt"]])
mb = MB()                                                                                             # levelling feet
for fx in (x0 + 0.06, x1 - 0.06):
    for fy in (FY + 0.07, -FY - 0.07): mb.cyl((fx, fy, 0.0), (fx, fy, 0.025), 0.028, 20, 0); mb.cyl((fx, fy, 0.025), (fx, fy, 0.09), 0.009, 12, 0)
mb.obj("vault_feet", [M["bolt"]])

# door: built about local Z (axis), rotated so +Z faces the camera (-Y). Spun-steel lathe profile.
door = MB()
prof = [(0.0, -0.01), (DR, -0.01), (DR, 0.040), (DR - 0.004, 0.046), (DR - 0.018, 0.047), (DR - 0.022, 0.043), (DR - 0.030, 0.043),
        (DR - 0.034, 0.049), (DR - 0.040, 0.056), (0.262, 0.056), (0.258, 0.060), (0.252, 0.064), (0.115, 0.064), (0.110, 0.068),
        (0.104, 0.074), (0.064, 0.076), (0.060, 0.082), (0.0, 0.084)]
door.lathe(prof, 128, 0)
door_o = door.obj("vault_door", [M["vault_door"]])
door_o.location = (VX, FY, DZ); door_o.rotation_euler = (math.radians(90), 0, 0)
ring = MB()                                                                                           # heavy frame ring on the plate
ring.lathe([(DR + 0.006, -0.002), (DR + 0.006, 0.022), (DR + 0.010, 0.030), (DR + 0.040, 0.032), (DR + 0.052, 0.026),
            (DR + 0.058, 0.012), (DR + 0.060, -0.002)], 128, 0)
ring_o = ring.obj("vault_ring", [M["vault_door"]]); ring_o.location = (VX, FY, DZ); ring_o.rotation_euler = (math.radians(90), 0, 0)
gp = MB(); gp.lathe([(DR + 0.0062, -0.002), (DR + 0.0001, -0.002)], 128, 0)                          # dark annulus at the gap floor
gp_o = gp.obj("vault_gap", [M["gap"]]); gp_o.location = (VX, FY - 0.003, DZ); gp_o.rotation_euler = (math.radians(90), 0, 0)
# bolts on the door face, hand wheel, spokes and knobs (local coords, then same transform)
hw = MB()
for k in range(24):
    a = TAU * (k + 0.5) / 24; r = DR - 0.026
    hw.cyl((r * math.cos(a), r * math.sin(a), 0.043), (r * math.cos(a), r * math.sin(a), 0.051), 0.0075, 6, 0, smooth=False)
for k in range(12):                                                                                   # ring bolts
    a = TAU * k / 12; r = DR + 0.035
    hw.cyl((r * math.cos(a), r * math.sin(a), 0.031), (r * math.cos(a), r * math.sin(a), 0.037), 0.0065, 6, 0, smooth=False)
HZ = 0.084
hw.lathe([(0.0, HZ), (0.045, HZ), (0.045, HZ + 0.03), (0.04, HZ + 0.036), (0.03, HZ + 0.04), (0.0, HZ + 0.042)], 48, 1)   # hub
WR = 0.19; WZ = HZ + 0.075
hw.torus(WR, 0.014, (0, 0, WZ), 96, 14, 1)
for k in range(4):
    a = TAU * k / 4 + math.pi / 4; c, s = math.cos(a), math.sin(a)
    hw.cyl((0.03 * c, 0.03 * s, HZ + 0.025), (WR * c, WR * s, WZ), 0.0105, 16, 1)
    hw.cyl((WR * c, WR * s, WZ), ((WR + 0.04) * c, (WR + 0.04) * s, WZ), 0.0105, 16, 1)                    # spoke runs past the rim
    hw.cyl(((WR + 0.035) * c, (WR + 0.035) * s, WZ), ((WR + 0.075) * c, (WR + 0.075) * s, WZ), 0.017, 20, 2)   # grip knob
hw_o = hw.obj("vault_wheel", [M["bolt"], M["chrome"], M["vault_dark"]])
hw_o.location = (VX, FY, DZ); hw_o.rotation_euler = (math.radians(90), 0, 0)
# hinge on the outer (left) side: two heavy barrels and arms
hg = MB(); hx = VX - DR - 0.04
for zc in (DZ + 0.2, DZ - 0.2):
    hg.cyl((hx, FY - 0.045, zc - 0.075), (hx, FY - 0.045, zc + 0.075), 0.032, 32, 0)
    hg.lathe([(0, 0), (0.033, 0), (0.033, 0.006), (0.02, 0.012), (0, 0.013)], 32, 0, center=(hx, FY - 0.045, zc + 0.075))
    hg.box(hx, VX - DR + 0.06, FY - 0.062, FY - 0.028, zc - 0.05, zc + 0.05, 0)
    hg.box(hx - 0.045, hx + 0.02, FY - 0.03, FY, zc - 0.07, zc + 0.07, 0)
hg.obj("vault_hinge", [M["vault_dark"]], bevel=0.003)
# biometric keypad (dark glass, faint azure key backlight, no glyphs) and one cyan status LED
kp = MB(); kx, kz = VX + 0.27, DZ + 0.52
kp.box(kx - 0.055, kx + 0.055, FY - 0.012, FY, kz - 0.08, kz + 0.08, 0)
kp.obj("keypad_frame", [M["vault_dark"]], bevel=0.003)
kg = MB(); kg.box(kx - 0.045, kx + 0.045, FY - 0.0135, FY - 0.012, kz - 0.07, kz + 0.07, 0); kg.obj("keypad_glass", [M["keypad"]])
kk = MB()
for i in range(3):
    for j in range(4):
        cx, cz = kx - 0.026 + i * 0.026, kz + 0.045 - j * 0.026
        kk.box(cx - 0.0085, cx + 0.0085, FY - 0.0128, FY - 0.0124, cz - 0.0085, cz + 0.0085, 0)
kk.obj("keypad_keys", [M["keyglow"]])
st = MB(); st.cyl((kx, FY - 0.012, kz + 0.105), (kx, FY - 0.016, kz + 0.105), 0.004, 16, 0); st.obj("vault_led", [M["led_cyan"]])

# =====================================================================================================================
# RIGHT: the glass cabinet with visible internals
# =====================================================================================================================
GX = 0.66; gx0, gx1 = GX - CW / 2, GX + CW / 2; gy0, gy1 = FY, -FY
P = 0.04
fr = MB()
for (cx, cy) in ((gx0 + P / 2, gy0 + P / 2), (gx1 - P / 2, gy0 + P / 2), (gx0 + P / 2, gy1 - P / 2), (gx1 - P / 2, gy1 - P / 2)):
    fr.cbox(cx, cy, (0.1 + CH - 0.09) / 2, P, P, CH - 0.19, 0)
fr.box(gx0, gx1, gy0, gy1, CH - 0.09, CH, 0)                      # top cap
fr.box(gx0, gx1, gy0, gy1, 0.06, 0.1, 0)                           # base frame
fr.box(gx0 + 0.03, gx1 - 0.03, gy0 + 0.03, gy1 - 0.03, 0.0, 0.06, 1)   # plinth
fr.obj("glass_frame", [M["alu_frame"], M["vault_dark"]], bevel=0.003, seg=3)
tp = MB(); tp.box(gx0 + 0.05, gx1 - 0.05, gy0 + 0.05, gy1 - 0.05, CH + 0.0005, CH + 0.002, 0); tp.obj("top_vent", [M["top_perf"]])
bk = MB(); bk.box(gx0 + P, gx1 - P, gy1 - 0.03, gy1 - 0.025, 0.1, CH - 0.09, 0); bk.obj("back_panel", [M["back_perf"]])
# glass panes: built in local XZ (x = width, z = height), 8 mm thick
def pane(name, w, h, loc, rotz, off):
    # one quad shaded as thin-walled 8 mm glass: half the intersections of a solid slab (render budget)
    pb = MB(); pb.v = [(0, 0, 0), (w, 0, 0), (w, 0, h), (0, 0, h)]; pb.f = [(0, 1, 2, 3)]; pb.mi = [0]; pb.sm = [False]
    o = pb.obj(name, [glass_mat(name + "_m", w, h, off)])
    o.location = loc; o.rotation_euler = (0, 0, rotz); return o
DW, DH = CW - 0.03, CH - 0.2
pane("glass_front", DW, DH, (gx0 + 0.015, gy0 - 0.012, 0.105), 0.0, (0.0, 0.0))
pane("glass_side_l", CD - 0.08, DH, (gx0 - 0.006, gy0 + 0.04, 0.105), math.radians(90), (0.37, 0.21))
pane("glass_side_r", CD - 0.08, DH, (gx1 + 0.006, gy1 - 0.04, 0.105), math.radians(-90), (0.61, 0.53))
# door hardware: brushed pull bar on the left edge on standoffs, two hinges on the right
hd = MB(); hxp = gx0 + 0.06
hd.cyl((hxp, gy0 - 0.06, 0.82), (hxp, gy0 - 0.06, 1.42), 0.012, 24, 0)
for z in (0.86, 1.38): hd.cyl((hxp, gy0 - 0.016, z), (hxp, gy0 - 0.06, z), 0.008, 16, 0)
hd.obj("glass_handle", [M["alu_raw_z"]])
hgb = MB()
for z in (0.3, 1.85): hgb.box(gx1 - 0.06, gx1 - 0.005, gy0 - 0.024, gy0 - 0.004, z - 0.045, z + 0.045, 0)
hgb.obj("glass_hinges", [M["alu_frame"]], bevel=0.002)
# rails
rl = MB()
for x in (GX - 0.245, GX + 0.235):
    for y in (gy0 + 0.08, gy1 - 0.12): rl.box(x, x + 0.012, y, y + 0.024, 0.12, CH - 0.11, 0)
rl.obj("rails", [M["rail"]])
# amber LED posts on the inside of the front corners (fixture + its light)
lp = MB()
for x in (gx0 + P, gx1 - P - 0.008):
    lp.box(x, x + 0.008, gy0 + 0.005, gy0 + 0.022, 0.16, CH - 0.14, 0)
lp.obj("amber_posts", [M["diff_amber"]])
for x, ry in ((gx0 + P + 0.012, -90), (gx1 - P - 0.012, 90)):        # light leaves along local -Z: inward
    area("amber_post", "#F59E0B", 45, CH - 0.3, (x, gy0 + 0.014, CH / 2), (0, math.radians(ry), 0), size_y=0.012)
area("amber_top", "#F2A33A", 70, 0.6, (GX, 0.0, CH - 0.1), size_y=0.85)

# server trays: three prototypes as collections, instanced on a 0.165 m pitch; the middle one is the gold tray
def make_tray(seed, gold=False):
    r = random.Random(seed); coll = bpy.data.collections.new("tray%d" % seed)
    mats = [M["alu_raw"], M["pcb"], M["heatsink"], M["dimm"], M["fan"], M["chip"], M["copper"], M["port"], M["alu_frame"]]
    I = {k: i for i, k in enumerate(["alu", "pcb", "hs", "dimm", "fan", "chip", "cu", "port", "blk"])}
    a = MB(); B = lambda k, *v: a.box(*v, I[k])
    B("alu", -0.235, 0.235, -0.40, 0.38, 0.0, 0.003)                    # chassis pan
    B("alu", -0.235, -0.232, -0.40, 0.38, 0.003, 0.04); B("alu", 0.232, 0.235, -0.40, 0.38, 0.003, 0.04)
    B("blk", -0.25, -0.235, -0.41, -0.39, 0.0, 0.07); B("blk", 0.235, 0.25, -0.41, -0.39, 0.0, 0.07)   # rack ears
    B("blk", -0.235, 0.235, -0.41, -0.395, 0.0, 0.016)                   # low front lip with ports
    for k in range(r.randint(5, 9)):
        x = -0.17 + k * 0.035; B("port", x, x + 0.016, -0.413, -0.40, 0.003, 0.013)
    B("pcb", -0.215, 0.215, -0.37, 0.27, 0.006, 0.0076)
    for k in range(8):                                                   # standoffs
        B("cu", -0.2 + (k % 4) * 0.13, -0.195 + (k % 4) * 0.13, -0.33 + (k // 4) * 0.55, -0.325 + (k // 4) * 0.55, 0.003, 0.006)
    if gold:                                                             # accelerator: big package, copper cold plate
        for sx in (-0.1, 0.1):
            B("chip", sx - 0.07, sx + 0.07, -0.18, 0.0, 0.0076, 0.011); B("cu", sx - 0.05, sx + 0.05, -0.16, -0.02, 0.011, 0.018)
            for k in range(22):
                x = sx - 0.055 + k * 0.005; B("hs", x, x + 0.0009, -0.165, -0.015, 0.018, 0.058)
            B("hs", sx - 0.058, sx + 0.058, -0.165, -0.015, 0.058, 0.0605)
    else:
        for sx in (-0.1, 0.1):                                           # CPU sockets: heatsink fins along airflow (y)
            B("cu", sx - 0.045, sx + 0.045, -0.15, -0.04, 0.0076, 0.013)
            n = 18 if r.random() < 0.5 else 14
            for k in range(n):
                x = sx - 0.045 + k * (0.09 / n); B("hs", x, x + 0.0008, -0.155, -0.035, 0.013, 0.055)
    for sx in (-0.1, 0.1):                                               # DIMMs both sides of each socket
        for side in (-1, 1):
            for k in range(4):
                x = sx + side * (0.058 + k * 0.009); B("dimm", x - 0.001, x + 0.001, -0.16, -0.03, 0.0076, 0.038)
    for k in range(5):                                                   # fan wall
        x = -0.2 + k * 0.081; B("fan", x, x + 0.074, 0.06, 0.1, 0.004, 0.07)
    B("alu", -0.215, -0.05, 0.22, 0.38, 0.003, 0.06)                     # PSU
    B("alu", 0.05, 0.215, 0.22, 0.38, 0.003, 0.06)
    for k in range(r.randint(10, 18)):                                   # small chips, VRMs, caps
        x = r.uniform(-0.2, 0.18); y = r.uniform(-0.36, 0.02); s = r.uniform(0.006, 0.02)
        if abs(x - 0.1) < 0.06 or abs(x + 0.1) < 0.06:
            if -0.17 < y < -0.02: continue
        B("chip", x, x + s, y, y + s, 0.0076, 0.0076 + r.uniform(0.0015, 0.004))
    for k in range(r.randint(1, 2)):                                     # a riser card standing up
        x = r.uniform(-0.18, 0.12); B("pcb", x, x + 0.002, 0.12, 0.2, 0.0076, 0.065)
    a.obj("tray%d" % seed, mats, coll, bevel=0.0006, seg=1)
    leds = MB()
    for k in range(3):
        x = 0.19 - k * 0.012; leds.box(x, x + 0.004, -0.4135, -0.411, 0.006, 0.009, k)
    leds.obj("trayled%d" % seed, [M["act0"], M["act1"], M["act2"]] if r.random() < 0.5 else [M["act1"], M["act2"], M["act0"]], coll)
    if gold:
        g = MB(); g.box(-0.2, 0.2, -0.4145, -0.4125, 0.0165, 0.0185, 0); g.obj("goldstrip", [M["led_gold"]], coll)
    return coll

trays = [make_tray(1), make_tray(2), make_tray(3)]; gold_tray = make_tray(7, gold=True)
TZ = [0.2 + i * 0.165 for i in range(11)]
GOLD_I = 5
for i, z in enumerate(TZ):
    instance(gold_tray if i == GOLD_I else trays[i % 3], (GX, -0.02, z))
area("gold_kiss", "#D9B13B", 14, 0.3, (GX, -0.2, TZ[GOLD_I] + 0.13), size_y=0.3)      # warm gold light on the gold tray

# cables: from front ports, sagging forward and across to a vertical bundle on the right post
rc = random.Random(21); cmats = [M["cab_black"], M["cab_black"], M["cab_blue"], M["cab_grey"], M["cab_yellow"]]
BX = GX + 0.30
for i, z in enumerate(TZ):
    for k in range(rc.randint(2, 4)):
        x = GX - 0.17 + rc.randint(0, 7) * 0.035 + 0.008; zz = z + 0.008; m = rc.choice(cmats)
        sag = rc.uniform(0.02, 0.07); ybend = gy0 + rc.uniform(0.035, 0.05)
        pts = [(x, -0.433, zz), (x, ybend - 0.005, zz - 0.01), ((x + BX) / 2, ybend, zz - sag), (BX - 0.03, ybend + 0.01, zz - sag * 0.6),
               (BX + rc.uniform(-0.01, 0.01), ybend + 0.02, zz - 0.15)]
        cable("c%d_%d" % (i, k), pts, 0.0028 if m != M["cab_yellow"] else 0.0018, m)
for k in range(9):                                                        # the vertical bundle
    m = cmats[k % 5]; dx = (k % 3) * 0.007; dy = (k // 3) * 0.007
    cable("bundle%d" % k, [(BX + dx, gy0 + 0.06 + dy, CH - 0.15), (BX + dx + 0.002, gy0 + 0.065 + dy, 1.0), (BX + dx, gy0 + 0.06 + dy, 0.12)], 0.003, m)
for k in range(6):                                                        # power cords at the back
    x = GX - 0.15 + k * 0.06
    cable("pwr%d" % k, [(x, 0.36, TZ[k * 2 % 11] + 0.03), (x + 0.02, 0.43, TZ[k * 2 % 11] - 0.05), (GX + 0.3, 0.43, 0.3)], 0.0045, M["cab_black"])

# =====================================================================================================================
# world, haze, camera
# =====================================================================================================================
wd = bpy.data.worlds.new("w"); sc.world = wd
try: wd.use_nodes = True
except Exception: pass
N, L = wd.node_tree.nodes, wd.node_tree.links
N["Background"].inputs[0].default_value = lin("#0d0b26"); N["Background"].inputs[1].default_value = 0.2

if A.haze:                               # optional; off for the final (render budget)
    mv = bpy.data.materials.new("haze")
    try: mv.use_nodes = True
    except Exception: pass
    nv = mv.node_tree.nodes; nv.remove(nv["Principled BSDF"])
    vs = nv.new("ShaderNodeVolumePrincipled"); vs.inputs["Density"].default_value = 0.012; vs.inputs["Color"].default_value = lin("#b8a8ee")
    vs.inputs["Anisotropy"].default_value = 0.35
    mv.node_tree.links.new(vs.outputs[0], nv["Material Output"].inputs["Volume"])
    mb = MB(); mb.box(-5.4, 5.4, -7.9, WY - 0.01, 0.001, CZ - 0.01, 0); hz = mb.obj("haze", [mv]); hz.visible_shadow = False

cam = bpy.data.cameras.new("cam"); cam.lens = 35; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = 2.8; cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = 0.2
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
tgt = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tgt); tgt.location = (0.0, 0.0, 1.0)
tc_ = co.constraints.new('TRACK_TO'); tc_.target = tgt; tc_.track_axis = 'TRACK_NEGATIVE_Z'; tc_.up_axis = 'UP_Y'
def cam_at(f):
    p = TAU * (f - 1) / NF
    th = math.radians(17.0) * math.sin(p + 0.75)                   # the arc: favours one cabinet, then the other
    r = 4.55 - 0.18 * math.cos(p + 0.75)                            # breathes in as it crosses the middle
    z = 1.28 + 0.07 * math.sin(2 * p + 0.4)
    return (r * math.sin(th), -r * math.cos(th), z), r
for f in range(0, NF + 3):
    (x, y, z), r = cam_at(f)
    co.location = (x, y, z); co.keyframe_insert("location", frame=f)
    cam.dof.focus_distance = math.sqrt(x * x + y * y + (z - 1.0) ** 2) - 0.45; cam.dof.keyframe_insert("focus_distance", frame=f)
linearise(co); linearise(cam)

# =====================================================================================================================
# render settings
# =====================================================================================================================
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.1; cy.adaptive_min_samples = 4; cy.light_sampling_threshold = 0.05
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try: cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
except Exception: pass
cy.max_bounces = 4; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 3; cy.volume_bounces = 0
cy.transparent_max_bounces = 8; cy.volume_step_rate = 6.0; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 4.0; cy.blur_glossy = 1.0; cy.use_auto_tile = True; cy.tile_size = 2560; cy.seed = 0
sc.render.use_persistent_data = True
try: cy.use_guiding = False; cy.use_light_tree = False
except Exception: pass
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = 0.0
# gentle grade: slight lift toward indigo in the shadows, a touch of warmth in the highlights
try:
    sc.view_settings.use_curve_mapping = True; cm = sc.view_settings.curve_mapping
    cm.black_level = (0.0, 0.0, 0.004); cm.white_level = (1.0, 1.0, 1.02); cm.update()
except Exception: pass

if A.build_only:
    print("built:", len(bpy.data.objects), "objects"); raise SystemExit
try: print("CPU:", [l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")][0], os.cpu_count(), "threads")
except Exception: pass
_t0 = [time.time(), ""]
def _stats(st):                       # timing breakdown in the log: print each new render phase with elapsed time
    ph = st.split("|")[-1].strip().split(" ")[0] if "|" in st else st
    if ph != _t0[1]: _t0[1] = ph; print("  %6.1f s  %s" % (time.time() - _t0[0], st.split("|")[-1].strip()[:80]), flush=True)
bpy.app.handlers.render_stats.append(_stats)
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); _t0[0] = t0; bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
