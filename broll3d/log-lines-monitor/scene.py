"""log-lines-monitor, Blender Cycles: a raking close view of a rack console's screen while a system log scrolls up it.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything is a pure function of the frame number:
  - the log is a ring of ROWS rows; scroll(f) runs through it exactly once, in uneven bursts with rests (BURSTS), every
    burst eased in and out; one row of the ring is gold and travels with the others;
  - the camera is a small closed ellipse, keyed on every frame, ph = 2*pi*(f-1)/300; the focus stays on the place where the gold row rests;
  - a few soft lights in the rack behind swell slowly on a 300-frame circle.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T] [--step K]
  --preview: 960x540, 16 samples.   --check: print the loop checks of the log, the lights and the camera, and stop.

Real-world scale (metres): a 15-inch 4:3 panel (1600x1200, 0.19 mm pixels) sunk in a painted steel bezel. The picture
is computed panel pixel by panel pixel in the shader: the log slides under a fixed grid of pixels, averaged over the
shutter (Cycles does not blur a moving texture). The marks are plain upright strokes in words; no letter or digit is
drawn. The rack units behind come from gpu-rack-status-lights. x runs along the screen, y away from the lens, z up.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
ap.add_argument("--check", action="store_true")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, U = 30, 300, 0.04445
LAMP, ROLL = 0.55, math.radians(-2.5)                              # strength of the lights behind; camera roll
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

def sm(x):
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)

# ── the log in time ──────────────────────────────────────────────────────────
ROWS = 24                                                        # rows in the ring = rows scrolled per loop
BURSTS = [(22, 16, 1), (46, 32, 4), (92, 14, 1), (116, 26, 3), (152, 38, 6), (198, 34, 5), (240, 16, 1), (262, 26, 3)]   # (first frame, frames, rows)
assert sum(b[2] for b in BURSTS) == ROWS and all(a[0] + a[1] < b[0] for a, b in zip(BURSTS, BURSTS[1:])) and sum(BURSTS[-1][:2]) < NF
def scroll(f):
    """Rows scrolled at frame f (may be fractional), 0 at frame 1; scroll(f + 300) = scroll(f) + ROWS."""
    n, f = divmod(f - 1, NF); f += 1; s = 0.0
    for a, d, k in BURSTS:
        t = f - a; r = min(9.0, d / 2)
        I = lambda u: r * (u ** 3 - u ** 4 / 2)                  # the integral of an eased start of r frames
        if t >= d: s += k
        elif t > 0: s += k / (d - r) * (I(t / r) if t < r else r / 2 + t - r if t < d - r else d - r - I((d - t) / r))
    return n * ROWS + s

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── materials ────────────────────────────────────────────────────────────────
def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
def noise(N, L, vec, scale, detail=2.0, rough=0.5):
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
    L.new(vec, n.inputs["Vector"]); return n.outputs["Fac"]
def rng(N, L, src, a, b, c, d, smooth=False):
    m = N.new("ShaderNodeMapRange")
    if smooth: m.interpolation_type = 'SMOOTHSTEP'
    for i, v in enumerate((a, b, c, d)): m.inputs[i + 1].default_value = v
    L.new(src, m.inputs[0]); return m.outputs[0]
def mth(N, L, op, a, b=None):
    m = N.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[0]
def world_pos(N): return N.new("ShaderNodeNewGeometry").outputs["Position"]
def coat_mat(name, col, rough, grain=0.00006, dust=0.10, metal=0.0, spec=0.5):
    """Powder coat or anodising: a fine orange-peel grain, patchy wear in the sheen, a film of dust that lies thicker in places."""
    m, N, L, b = new_mat(name); P = world_pos(N); c = lin(col)
    b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec
    big = noise(N, L, P, 23.0, 3.0, 0.6); L.new(rng(N, L, big, 0.32, 0.70, rough - 0.07, rough + 0.10), b.inputs["Roughness"])
    sp = noise(N, L, P, 1500.0, 1.0); f = mth(N, L, 'MULTIPLY', rng(N, L, sp, 0.55, 0.78, 0.0, 1.0), rng(N, L, big, 0.40, 0.66, 0.15, 1.0))
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.inputs[6].default_value = c; mx.inputs[7].default_value = lin("#8a8782")
    L.new(mth(N, L, 'MULTIPLY', f, dust), mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    if grain:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = grain
        L.new(noise(N, L, P, 2300.0, 1.0), bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
def metal_mat(name, col, rough, stretch=(1, 1, 1), scale=700.0, var=0.09, bump=0.000012):
    """Machined metal: a directional grain in roughness and height, plus fingerprints and rubbed patches."""
    m, N, L, b = new_mat(name); P = world_pos(N); b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; L.new(P, mp.inputs[0])
    g = noise(N, L, mp.outputs[0], scale, 3.0, 0.6); big = noise(N, L, P, 60.0, 3.0, 0.6)
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - var, rough + var), rng(N, L, big, 0.45, 0.72, 0.0, 0.14)), b.inputs["Roughness"])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; c = lin(col); mx.inputs[6].default_value = c; mx.inputs[7].default_value = [v * 0.78 for v in c[:3]] + [1]
    L.new(rng(N, L, big, 0.5, 0.75, 0.0, 0.75), mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    if bump:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = bump
        L.new(g, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
def braid_mat(name, ca, cb, metal, rough, carriers=8, pitch=0.0075, bump=0.00035):
    """A braided sleeve, from the tube's own UV (u = metres along it, v = once round): two crossing sets of strands."""
    m, N, L, b = new_mat(name); uv = N.new("ShaderNodeUVMap"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], sp.inputs[0])
    ku = mth(N, L, 'MULTIPLY', sp.outputs[0], 2 * math.pi / pitch); kv = mth(N, L, 'MULTIPLY', sp.outputs[1], 2 * math.pi * carriers)
    s1 = mth(N, L, 'SINE', mth(N, L, 'ADD', ku, kv)); s2 = mth(N, L, 'SINE', mth(N, L, 'SUBTRACT', ku, kv))
    h = mth(N, L, 'MULTIPLY', s1, s2); fine = mth(N, L, 'SINE', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', ku, 5.0), mth(N, L, 'MULTIPLY', kv, mth(N, L, 'SIGN', h))))
    ha = mth(N, L, 'ADD', mth(N, L, 'ABSOLUTE', h), mth(N, L, 'MULTIPLY', fine, 0.10))
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.9; bp.inputs["Distance"].default_value = bump; L.new(ha, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.inputs[6].default_value = [v * 0.25 for v in lin(ca)[:3]] + [1]
    m2 = N.new("ShaderNodeMix"); m2.data_type = 'RGBA'; m2.inputs[6].default_value = lin(ca); m2.inputs[7].default_value = lin(cb); L.new(rng(N, L, h, -0.1, 0.1, 0.0, 1.0), m2.inputs[0])
    L.new(m2.outputs[2], mx.inputs[7]); L.new(rng(N, L, ha, 0.0, 0.42, 0.0, 1.0), mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    return m
def plain(name, col, rough, metal=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec; return m
def led_mat():
    """A moulded light pipe: brightest where it faces the lens; the object's colour sets hue and level."""
    m, N, L, b = new_mat("lens"); oi = N.new("ShaderNodeObjectInfo"); lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    k = rng(N, L, lw.outputs["Facing"], 0.0, 1.0, 1.0, 0.35); vm = N.new("ShaderNodeVectorMath"); vm.operation = 'SCALE'
    L.new(oi.outputs["Color"], vm.inputs[0]); L.new(k, vm.inputs["Scale"]); L.new(vm.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = LED_E
    b.inputs["Base Color"].default_value = (0.035, 0.036, 0.036, 1); b.inputs["Roughness"].default_value = 0.30; b.inputs["Specular IOR Level"].default_value = 0.06
    m.cycles.emission_sampling = 'NONE'                          # hundreds of tiny lamps: seen, not sampled
    return m
LED_E = 14.0
GRAPH, ANOD, ALU, EDGE, HEXM, DARK, STEEL, RUB, SILV, TAB = range(10)
MATS = [coat_mat("graphite", "#22262c", 0.46), coat_mat("anodised", "#5f656c", 0.36, grain=0.00002, dust=0.05, metal=0.75),
        metal_mat("aluminium", "#d2d3d4", 0.27, stretch=(1, 1, 0.05)), metal_mat("cut_edge", "#d8d5cf", 0.20, var=0.05, bump=0),
        coat_mat("hexsteel", "#767b81", 0.40, grain=0.00002, dust=0.12, metal=0.6), plain("dark", "#030303", 0.9, spec=0.0),
        metal_mat("zinc", "#9a9a98", 0.33, var=0.06), plain("rubber", "#121315", 0.55, spec=0.35),
        metal_mat("nickel", "#bdb9b2", 0.24, stretch=(0.06, 1, 1)), plain("tab", "#1b2a38", 0.42)]
LENS = led_mat()


# ── the picture: invented script on a character grid ─────────────────────────
PX_W, PX_H, PIX = 1600, 1200, 0.00019008
SW, SH = PX_W * PIX, PX_H * PIX
CW, LH, BASE, XH, HEAD, SS = 8, 20, 14, 7, 44, 8                # cell, row, baseline, x-height (panel pixels), header, supersampling
def rgb(h): h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)
class Page:
    """Coverage and colour of a strip of rows, drawn 8 times too large and reduced to panel pixels."""
    def __init__(s, h): s.h = h; s.layers = {}
    def lay(s, col):
        from PIL import Image, ImageDraw
        if col not in s.layers: im = Image.new("L", (PX_W * SS, s.h * SS), 0); s.layers[col] = (im, ImageDraw.Draw(im))
        return s.layers[col][1]
    def put(s, col0, y, text, col, r):
        """One upright stroke per cell, never a shape: x = x-height, a = ascender, d = descender, f = figure (near one
        height, even spacing), then the small signs. Heights and widths vary, so a run of cells has a word's outline and no letters."""
        d = s.lay(col); b = y + BASE
        for i, t in enumerate(text):
            x = col0 + i * CW
            if t in "xadf":
                w = r.choice([3.0, 4.2, 5.4, 5.4] if t == "f" else [2.6, 3.4, 4.2, 5.0, 5.0]); x += (CW - w) / 2 + (0 if t == "f" else r.uniform(-.5, .5))
                top = {"x": XH + r.choice([-1.0, 0, 0, 0, .6]), "a": XH + r.choice([2.6, 3.6, 3.6]), "d": XH, "f": XH + r.choice([.6, 1.8, 2.8, 2.8])}[t]; low = r.choice([2.2, 3.0]) if t == "d" else 0
                d.rounded_rectangle([x * SS, (b - top) * SS, (x + w) * SS, (b + low) * SS], radius=.7 * SS, fill=255)
            else:
                for px, py, w, h in {":": ((3, 1.6, 2, 2), (3, 6.6, 2, 2)), ".": ((3, 1.8, 2, 2),), ",": ((3, 1.8, 2, 3.4),), "-": ((1.2, 4.4, 5.6, 1.6),), "|": ((3.3, 9.6, 1.4, 11.6),)}.get(t, ()):
                    d.rectangle([(x + px) * SS, (b - py) * SS, (x + px + w) * SS, (b - py + h) * SS], fill=255)
    def rect(s, x0, y0, x1, y1, col, v=255): s.lay(col).rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], fill=v)
    def disc(s, cx, cy, r, col, ring=0):
        d = s.lay(col); d.ellipse([(cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS], fill=255)
        if ring: d.ellipse([(cx - r + ring) * SS, (cy - r + ring) * SS, (cx + r - ring) * SS, (cy + r - ring) * SS], fill=0)
    def flat(s, img):
        for col, (im, _) in s.layers.items():
            a = np.asarray(im.reduce(SS), np.float32)[..., None] / 255; img[:] = img * (1 - a) + rgb(col) * a
        return img
BG, ZEB, C_T, C_LV, C_SRC, C_MSG, C_DIM, C_OK, C_INF, GOLDC = "#10171d", "#141c23", "#8296a6", "#a9b6c0", "#7ba0b8", "#d3d8da", "#5d6c78", "#7fa79b", "#7f94a8", "#e3b23c"
GOLD_ROW = 13                                                     # its place in the ring = rows under the header at frame 1
X_T, X_M, X_L, X_S, X_X = 28, 138, 162, 212, 304                 # columns: time, mark, level, source, message
def word(r, n): return "".join(r.choice("xxxxxxxxaaad") for _ in range(n))
def log_strip():
    r = random.Random(41); pg = Page(ROWS * LH); img = np.empty((ROWS * LH, PX_W, 3), np.float32); img[:] = rgb(BG)
    for i in range(0, ROWS, 2): img[i * LH:(i + 1) * LH] = rgb(ZEB)
    img[GOLD_ROW * LH:(GOLD_ROW + 1) * LH] = rgb(ZEB) * 0.86 + rgb(GOLDC) * 0.14
    srcs = [word(r, n) for n in (6, 9, 7, 4, 8, 10)]; lv = {"a": 4, "b": 5, "c": 4, "g": 5}
    def msg(n):
        o = ""
        while len(o) < n:
            q = r.random(); w = lambda: word(r, r.choice([2, 2, 3, 3, 4, 4, 5, 5, 6, 7, 8, 9, 11]))
            o += "f" * r.randint(1, 5) if q < .14 else "f" * r.randint(1, 3) + "." + "f" * r.randint(1, 2) if q < .22 else w() + "|" + w() if q < .30 else w() + "-" + "f" * r.randint(2, 4) if q < .36 else w()
            o += (r.choice(",:") if r.random() < .10 else "") + " "
        return o
    cont = 0
    for i in range(ROWS):
        y = i * LH; g = i == GOLD_ROW; c = (lambda k: GOLDC if g else k)
        if cont and abs(i - GOLD_ROW) > 1:                       # a continuation of the entry above: no stamp, indented, dim
            pg.put(X_X + 2 * CW, y, msg(r.choice([24, 38, 55])), C_DIM, r); cont -= 1; continue
        pg.put(X_T, y, "ff:ff:", c(C_T), random.Random(3)); pg.put(X_T + 6 * CW, y, "ff.fff", c(C_T), r)     # hours and minutes stay the same
        k = "g" if g else r.choices("abc", [.55, .3, .15])[0]; cy = y + BASE - 4.6
        if k == "a": pg.disc(X_M + 5, cy, 3.4, C_OK)
        elif k == "b": pg.disc(X_M + 5, cy, 3.4, C_INF)
        elif k == "c": pg.rect(X_M + 1, cy - 1, X_M + 9, cy + 1, C_LV)
        else: pg.rect(X_M, cy - 5, X_M + 10, cy + 5, GOLDC); pg.rect(0, y, 6, y + LH, GOLDC)
        pg.put(X_L, y, word(r, lv[k]), c(C_LV if k != "a" else C_DIM), r); pg.put(X_S, y, r.choice(srcs), c(C_SRC), r)
        pg.put(X_X, y, msg(78 if g else r.choice([12, 18, 26, 34, 42, 52, 63, 76, 95])), c(C_MSG), r)
        cont = r.choice([1, 1, 2]) if r.random() < .14 and not cont else 0
    return pg.flat(img)
def head_strip():
    r = random.Random(8); pg = Page(HEAD); img = np.empty((HEAD, PX_W, 3), np.float32); img[:] = rgb("#172028"); img[HEAD - 1:] = rgb("#2c3a46")
    for x, n in ((X_T, 5), (X_L, 5), (X_S, 6), (X_X, 7)): pg.put(x, HEAD - 25, word(r, n), "#6f808d", r)
    return pg.flat(img)
def save_tex():
    from PIL import Image
    out = []
    for n, a in (("log", log_strip()), ("head", head_strip())): p = os.path.join(TEX, n + ".png"); Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(p); out.append(p)
    S = 32; t = np.zeros((S, S, 3), np.float32); u = (np.arange(S) + .5) / S     # one panel pixel: three stripes in a black matrix
    v = np.clip((0.44 - np.abs(u - .5)) / .06, 0, 1)
    for c, cen in enumerate((1 / 6, .5, 5 / 6)): t[:, :, c] = v[:, None] * np.clip((.135 - np.abs(u - cen)) / .04, 0, 1)[None]
    p = os.path.join(TEX, "subpixel.png"); Image.fromarray((t * 255).astype(np.uint8)).save(p); return out + [p, 1 / float(t.mean())]
P_LOG, P_HEAD, P_SUB, SUB_GAIN = save_tex()

# ── the panel ────────────────────────────────────────────────────────────────
SCREEN, GRID, TAPS = 1.0, 0.40, 5
SCR = []                                                         # one value node per shutter tap: the log's offset in rows
def tex(N, path, ext, interp, data=False):
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path); t.extension = ext; t.interpolation = interp
    if data: t.image.colorspace_settings.name = 'Non-Color'
    return t
def comb(N, L, x, y):
    c = N.new("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y)):
        if isinstance(v, (int, float)): c.inputs[i].default_value = v
        else: L.new(v, c.inputs[i])
    return c.outputs[0]
def mixc(N, L, kind, fac, a, b):
    m = N.new("ShaderNodeMix"); m.data_type = 'RGBA'; m.blend_type = kind
    for i, v in ((0, fac), (6, a), (7, b)):
        if isinstance(v, (int, float, tuple, list)): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[2]
def panel_mat():
    m, N, L, b = new_mat("panel"); P = world_pos(N); uv = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeTexCoord").outputs["UV"], uv.inputs[0])
    M = lambda op, a, c=None: mth(N, L, op, a, c)
    ux, vy = M('MULTIPLY', uv.outputs[0], PX_W), M('MULTIPLY', M('SUBTRACT', 1.0, uv.outputs[1]), PX_H)       # panel pixels, from the top left
    cx, cy = M('ADD', M('FLOOR', ux), .5), M('ADD', M('FLOOR', vy), .5)                                       # the pixel's centre: one colour per pixel
    cu = M('DIVIDE', cx, PX_W); acc = None
    for k in range(TAPS):
        s = N.new("ShaderNodeValue"); SCR.append(s); t = tex(N, P_LOG, 'REPEAT', 'Linear')
        L.new(comb(N, L, cu, M('SUBTRACT', 1.0, M('DIVIDE', M('ADD', M('DIVIDE', M('SUBTRACT', cy, HEAD), LH), s.outputs[0]), ROWS))), t.inputs[0])
        acc = t.outputs[0] if acc is None else mixc(N, L, 'MIX', 1 / (k + 1), acc, t.outputs[0])
    h = tex(N, P_HEAD, 'EXTEND', 'Closest'); L.new(comb(N, L, cu, M('SUBTRACT', 1.0, M('DIVIDE', cy, HEAD))), h.inputs[0])
    col = mixc(N, L, 'MIX', M('LESS_THAN', cy, HEAD), acc, h.outputs[0])
    col = mixc(N, L, 'ADD', 1.0, col, (.0022, .0028, .0036, 1))                                               # an LCD's black is not black
    g = tex(N, P_SUB, 'REPEAT', 'Linear', True); L.new(comb(N, L, ux, vy), g.inputs[0])
    col = mixc(N, L, 'MULTIPLY', GRID, col, g.outputs[0]); k = 1 + GRID * (SUB_GAIN - 1); col = mixc(N, L, 'MULTIPLY', 1.0, col, (k, k, k, 1))
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = .35
    b.inputs["Emission Strength"].default_value = 1.0; L.new(col, b.inputs["Emission Color"]); L.new(rng(N, L, lw.outputs["Facing"], 0, 1, SCREEN, SCREEN * .6), b.inputs["Emission Strength"])
    # the glass: matte, wiped smears in its sheen, fine dust
    b.inputs["Base Color"].default_value = (.004, .004, .005, 1); b.inputs["Specular IOR Level"].default_value = .16
    mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, .5, 0); mp.inputs["Scale"].default_value = (12, 1, 55); L.new(P, mp.inputs[0])
    wipe = noise(N, L, mp.outputs[0], 1.0, 4.0, .6); L.new(rng(N, L, wipe, .35, .7, .20, .40), b.inputs["Roughness"])
    def specks(scale, size, keep):
        vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = scale; L.new(P, vo.inputs["Vector"]); sx = N.new("ShaderNodeSeparateXYZ"); L.new(vo.outputs["Color"], sx.inputs[0])
        return M('MULTIPLY', rng(N, L, vo.outputs["Distance"], size * .5, size, 1, 0), M('MULTIPLY', M('GREATER_THAN', sx.outputs[0], keep), sx.outputs[1]))
    d = M('MAXIMUM', specks(700, .12, .62), specks(260, .06, .72)); patch = rng(N, L, noise(N, L, P, 28, 3, .6), .35, .7, .25, 1)
    df = N.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (.62, .58, .52, 1); mx = N.new("ShaderNodeMixShader"); L.new(M('MULTIPLY', M('MULTIPLY', d, patch), .85), mx.inputs[0])
    L.new(b.outputs[0], mx.inputs[1]); L.new(df.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs["Surface"]); return m
def worn_paint(name, col, rough, r=.0011, amount=1.0):
    """Hammered enamel over steel: rubbed to bare metal along the edges, chipped here and there, fine scratches, dust."""
    m, N, L, b = new_mat(name); P = world_pos(N); M = lambda op, a, c=None: mth(N, L, op, a, c)
    bv = N.new("ShaderNodeBevel"); bv.samples = 6; bv.inputs["Radius"].default_value = r; ge = N.new("ShaderNodeNewGeometry"); dt = N.new("ShaderNodeVectorMath"); dt.operation = 'DOT_PRODUCT'
    L.new(bv.outputs[0], dt.inputs[0]); L.new(ge.outputs["Normal"], dt.inputs[1]); edge = rng(N, L, dt.outputs["Value"], .999, .90, 0, 1)
    n1, n2 = noise(N, L, P, 95, 4, .65), noise(N, L, P, 520, 3, .6)
    rub = rng(N, L, M('ADD', M('MULTIPLY', edge, .54 * amount), M('ADD', M('MULTIPLY', n1, .55), M('MULTIPLY', n2, .25))), .63, .70, 0, 1)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, .35, 0); mp.inputs["Scale"].default_value = (30, 30, 2600); L.new(P, mp.inputs[0])
    scr = M('MULTIPLY', rng(N, L, noise(N, L, mp.outputs[0], 1.0, 1.0), .73, .77, 0, 1), rng(N, L, n1, .5, .6, 0, .5)); wear = M('MAXIMUM', rub, scr)
    big = noise(N, L, P, 30, 3, .6); paint = mixc(N, L, 'MIX', rng(N, L, big, .3, .7, 0, 1), [v * .85 for v in lin(col)[:3]] + [1], [v * 1.2 for v in lin(col)[:3]] + [1])
    dust = M('MULTIPLY', rng(N, L, noise(N, L, P, 1400, 1), .55, .75, 0, 1), .10); paint = mixc(N, L, 'MIX', dust, paint, tuple(lin("#9a948a")))
    L.new(mixc(N, L, 'MIX', wear, paint, tuple(lin("#b9b4ab"))), b.inputs["Base Color"]); L.new(wear, b.inputs["Metallic"])
    L.new(M('ADD', M('MULTIPLY', wear, -.12), rng(N, L, big, .3, .7, rough - .06, rough + .08)), b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .55; bp.inputs["Distance"].default_value = .00010; L.new(M('SUBTRACT', M('MULTIPLY', noise(N, L, P, 620, 2, .5), 1.0), M('MULTIPLY', wear, .8)), bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

# ── a small mesh kit: everything a unit is made of goes into one mesh ────────
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm, s.uv = [], [], [], [], []
    def add(s, verts, faces, mat, smooth=False, uvs=None):
        n = len(s.v); s.v += [tuple(p) for p in verts]; s.uv += uvs or [(0, 0)] * len(verts)
        for i, f in enumerate(faces): s.f.append(tuple(k + n for k in f)); s.m.append(mat[i] if isinstance(mat, list) else mat); s.sm.append(smooth)
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.0004, edge=None):
        """A chamfered block; its chamfers can carry another material (a diamond-cut edge)."""
        lo, hi = (x0, y0, z0), (x1, y1, z1); vs, idx = [], {}
        for i in range(8):
            sg = [(i >> a) & 1 for a in range(3)]
            for ax in range(3):
                idx[i, ax] = len(vs); vs.append([(hi[a] if sg[a] else lo[a]) + (0 if a == ax else (-c if sg[a] else c)) for a in range(3)])
        fs, ms = [], []; e = mat if edge is None else edge
        for ax in range(3):
            a, b = [q for q in range(3) if q != ax]
            for sd in (0, 1):
                q = [sd << ax, (sd << ax) | (1 << a), (sd << ax) | (1 << a) | (1 << b), (sd << ax) | (1 << b)]; fs.append([idx[k, ax] for k in q]); ms.append(mat)
            for sa in (0, 1):
                for sb in (0, 1):
                    k = (sa << a) | (sb << b); k2 = k | (1 << ax); fs.append([idx[k, a], idx[k2, a], idx[k2, b], idx[k, b]]); ms.append(e)
        for i in range(8): fs.append([idx[i, 0], idx[i, 1], idx[i, 2]]); ms.append(e)
        s.add(vs, fs, ms)
    def lathe(s, c, prof, mat, seg=28, teeth=0.0):
        """Turned part on an axis along -y at c; prof = [(out, radius)]. teeth: knurl depth on the second-widest rings."""
        vs, fs = [], []; rm = max(r for _, r in prof)
        for o_, r in prof:
            for k in range(seg):
                a = 2 * math.pi * k / seg; q = r - (teeth if (k % 2 and r > rm * 0.97) else 0); vs.append((c[0] + q * math.cos(a), c[1] - o_, c[2] + q * math.sin(a)))
        for i in range(len(prof) - 1):
            for k in range(seg): a, b = i * seg + k, i * seg + (k + 1) % seg; fs.append((a, b, b + seg, a + seg))
        fs.append(tuple(range((len(prof) - 1) * seg, len(prof) * seg))); s.add(vs, fs, mat, smooth=teeth == 0)
    def screw(s, x, z, y=0.0, r=0.0034, mat=6):
        s.lathe((x, y, z), [(0, r), (0.0012, r), (0.0019, r * 0.82), (0.0021, r * 0.55)], mat); s.lathe((x, y - 0.0020, z), [(0, r * 0.45), (0.0002, r * 0.45)], 5, seg=6)
    def thumb(s, x, z, y=0.0):
        s.lathe((x, y, z), [(0, 0.0036), (0.002, 0.0036), (0.0021, 0.0052), (0.0026, 0.0056), (0.0098, 0.0056), (0.0104, 0.0051), (0.0105, 0.0030)], 2, seg=56, teeth=0.00035)
    def hexes(s, x0, x1, z0, z1, y, p, wall, depth, mat, cell=0.0004):
        """Honeycomb: every cell is a chamfered hexagonal hole with real walls; cells run on under the frame round it."""
        R = p / math.sqrt(3); r = (p - wall) / math.sqrt(3); dz = 1.5 * R; vs, fs = [], []
        for j in range(int((z1 - z0) / dz) + 2):
            for i in range(int((x1 - x0) / p) + 2):
                cx = x0 + (i + 0.5 * (j % 2)) * p; cz = z0 + j * dz
                if cx > x1 or cz > z1: continue
                n = len(vs)
                for q, yy in ((R, y), (r + cell, y), (r, y + cell), (r, y + depth)):
                    for k in range(6): a = math.radians(30 + 60 * k); vs.append((cx + q * math.cos(a), yy, cz + q * math.sin(a)))
                for l in range(3):
                    for k in range(6): a, b = n + l * 6 + k, n + l * 6 + (k + 1) % 6; fs.append((a, b, b + 6, a + 6))
        s.add(vs, fs, mat)
    def frame(s, x0, x1, z0, z1, m, y, t, mat, edge, r=0.004, c=0.0007):
        """A machined frame round an opening: flat face, bright chamfers inside and out."""
        (ml, mr, mb, mt) = m if isinstance(m, tuple) else (m,) * 4
        def ol(a0, a1, b0, b1, rr, sg=7):
            o = []
            for cx, cz, st in ((a1 - rr, b1 - rr, 0), (a0 + rr, b1 - rr, 90), (a0 + rr, b0 + rr, 180), (a1 - rr, b0 + rr, 270)):
                for k in range(sg + 1): a = math.radians(st + 90 * k / sg); o.append((cx + rr * math.cos(a), cz + rr * math.sin(a)))
            return o
        rings = [(ol(x0, x1, z0, z1, 0.0012), y + t), (ol(x0, x1, z0, z1, 0.0012), y + c), (ol(x0 + c, x1 - c, z0 + c, z1 - c, 0.0010), y),
                 (ol(x0 + ml - c, x1 - mr + c, z0 + mb - c, z1 - mt + c, r + c), y), (ol(x0 + ml, x1 - mr, z0 + mb, z1 - mt, r), y + c), (ol(x0 + ml, x1 - mr, z0 + mb, z1 - mt, r), y + t)]
        n = len(rings[0][0]); vs = [(px, yy, pz) for o, yy in rings for px, pz in o]; fs, ms = [], []
        for l, mm in enumerate((mat, edge, mat, edge, mat)):
            for k in range(n): a, b = l * n + k, l * n + (k + 1) % n; fs.append((a, b, b + n, a + n)); ms.append(mm)
        s.add(vs, fs, ms)
    def sweep(s, pts, prof, mat, up=(1, 0, 0), smooth=True, caps=True):
        """Sweep a closed profile [(a, b)] along points lying in a plane whose normal is up: a along up, b across."""
        up = Vector(up); vs, fs = [], []; n = len(prof); P = [Vector(p) for p in pts]
        for i, p in enumerate(P):
            t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); sd = t.cross(up)
            for a, b in prof: vs.append(p + up * a + sd * b)
        for i in range(len(P) - 1):
            for k in range(n): a, b = i * n + k, i * n + (k + 1) % n; fs.append((a, b, b + n, a + n))
        if caps: fs += [tuple(range(n)), tuple(range((len(P) - 1) * n, len(P) * n))]
        s.add(vs, fs, mat, smooth=smooth)
    def tube(s, pts, r, mat, seg=18, sleeve=None):
        """A cable through control points (Catmull-Rom), with UVs for the braid."""
        P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
        for i in range(1, len(P) - 2):
            a, b, c, d = P[i - 1:i + 3]; n = max(5, int((c - b).length / 0.004))
            for k in range(n):
                t = k / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
        C.append(P[-2]); vs, uv, fs = [], [], []; nr = None; ln = 0.0
        for i, p in enumerate(C):
            t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized()
            if nr is None: nr = t.orthogonal().normalized()
            nr = (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); ln += (p - C[i - 1]).length if i else 0
            for k in range(seg + 1): a = 2 * math.pi * k / seg; vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * r); uv.append((ln, k / seg))
        w = seg + 1
        for i in range(len(C) - 1):
            for k in range(seg): a = i * w + k; fs.append((a, a + 1, a + 1 + w, a + w))
        s.add(vs, fs, mat, smooth=True, uvs=uv)
    def mesh(s, name, mats=None):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f)
        for m in mats or MATS: me.materials.append(m)
        me.polygons.foreach_set("material_index", s.m); me.polygons.foreach_set("use_smooth", s.sm)
        ul = me.uv_layers.new(name="UVMap"); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
        ul.data.foreach_set("uv", np.asarray(s.uv, np.float32)[li].ravel()); me.update()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); return me
def put(me, loc, rot=(0, 0, 0), name=None):
    o = bpy.data.objects.new(name or me.name, me); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; return o
def rrprof(w, h, r, sg=5):
    o = []
    for cx, cy, st in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(sg + 1): a = math.radians(st + 90 * k / sg); o.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return o
def bow_path(x, z0, z1, out, rad, y=0.0):
    """A pull handle's centre line: out from the panel, round a bend, up, and back."""
    p = [(x, y + 0.0002, z0), (x, y - out + rad, z0)]
    p += [(x, y - out + rad - rad * math.sin(a), z0 + rad - rad * math.cos(a)) for a in [math.pi / 2 * k / 10 for k in range(1, 11)]]
    p += [(x, y - out - 0.0, z0 + rad + (z1 - z0 - 2 * rad) * k / 6) for k in range(1, 6)]
    p += [(x, y - out + rad - rad * math.cos(a), z1 - rad + rad * math.sin(a)) for a in [math.pi / 2 * k / 10 for k in range(0, 11)]]
    p += [(x, y + 0.0002, z1)]; return p

# ── the units. Local origin: left ear's outer edge, lower edge of the unit; front plane at y = 0 ────────────────
W19, EAR = 0.4826, 0.0213
LEDS = []                                                        # (x, y, z, kind, diameter), local, per unit type
def ears(k, h, handle):
    for x0, x1, sx in ((0.0006, EAR + 0.012, 0.0085), (W19 - EAR - 0.012, W19 - 0.0006, W19 - 0.0085)):
        k.box(x0, x1, 0.0, 0.0024, 0.0006, h - 0.0006, GRAPH, c=0.0005, edge=ALU)
        if h > 0.05:
            for z in (0.0078, h - 0.0078): k.screw(sx, z, r=0.0043)
        else: k.thumb(sx, h / 2)
    if handle:
        for x in (EAR + 0.0115, W19 - EAR - 0.0115):
            k.sweep(bow_path(x, 0.0145, h - 0.0145, 0.036, 0.010), rrprof(0.0095, 0.0078, 0.0021), ALU)
            for z in (0.0145, h - 0.0145): k.lathe((x, 0, z), [(0, 0.0082), (0.0016, 0.0082), (0.0024, 0.0074), (0.0025, 0.0050)], STEEL, seg=36)
def unit_gpu():
    """2U accelerator server: two framed honeycomb intakes over a rail with one light per accelerator."""
    k, h, led = Kit(), 2 * U, []; ears(k, h, True); X0, X1 = EAR + 0.0235, W19 - EAR - 0.0235
    k.box(EAR, W19 - EAR, 0.012, 0.5, 0.001, h - 0.001, DARK, c=0.0003)
    mid = (X0 + X1) / 2
    for a, b in ((X0, mid - 0.0006), (mid + 0.0006, X1)):
        k.frame(a, b, 0.0235, h - 0.0012, (0.0055, 0.0055, 0.0045, 0.0050), -0.0032, 0.0075, ANOD, EDGE, r=0.005)
        k.hexes(a + 0.004, b - 0.004, 0.0260, h - 0.0045, -0.0004, 0.0068, 0.0010, 0.0085, HEXM)
        for x in (a + 0.0028, b - 0.0028):
            k.screw(x, h - 0.0045 + 0.0006, y=-0.0032, r=0.0015)
    k.box(X0, X1, -0.0016, 0.010, 0.0012, 0.0225, GRAPH, c=0.0006, edge=ALU)
    n = 8; w = (X1 - X0) / n
    for i in range(n):
        x = X0 + w * i
        k.box(x + 0.0012, x + w - 0.0012, -0.0030, 0.0, 0.0030, 0.0207, ANOD, c=0.0006, edge=ALU)       # a small service door per accelerator
        k.box(x + 0.010, x + w - 0.016, -0.0072, -0.003, 0.0098, 0.0140, ALU, c=0.0008)                  # its finger pull
        for j, kd in ((0, "gpu"), (1, "act")):
            lx, lz = x + w - 0.0062 - 0.0050 * 0, 0.0158 - 0.0078 * j; k.lathe((lx, -0.0030, lz), [(0, 0.0020), (0.0006, 0.0019), (0.0006, 0.0014), (0.0002, 0.0014)], DARK, seg=20); led.append((lx, -0.0033, lz, kd, 0.0027))
    k.box(0.0040, 0.0178, -0.0016, 0.0002, 0.0215, h - 0.0165, RUB, c=0.0005)                            # the control strip on the left ear
    for i, kd in enumerate(("pw", "ear", "act")):
        z = 0.0300 + 0.0115 * i; k.lathe((0.0109, -0.0016, z), [(0, 0.0042), (0.0008, 0.0041), (0.0009, 0.0033), (0.0003, 0.0031)] if kd == "ear" else [(0, 0.0030), (0.0008, 0.0029), (0.0009, 0.0022), (0.0003, 0.0021)], STEEL, seg=28); led.append((0.0109, -0.0020, z, kd, 0.0036))
    k.lathe((0.0109, -0.0016, 0.0645), [(0, 0.0042), (0.0010, 0.0041), (0.0011, 0.0034), (0.0006, 0.0033), (0.0010, 0.0024)], STEEL, seg=36)
    return k.mesh("gpu_2u"), led
def unit_sled():
    """2U chassis of ten upright accelerator sleds, each with its own honeycomb, latch lever and two lights."""
    k, h, led = Kit(), 2 * U, []; ears(k, h, False); X0, X1 = EAR + 0.0010, W19 - EAR - 0.0010; n = 10; w = (X1 - X0) / n
    k.box(EAR, W19 - EAR, 0.012, 0.5, 0.001, h - 0.001, DARK, c=0.0003)
    k.box(X0, X1, -0.001, 0.02, 0.0008, 0.0030, GRAPH, edge=ALU); k.box(X0, X1, -0.001, 0.02, h - 0.0030, h - 0.0008, GRAPH, edge=ALU)
    r = random.Random(7)
    for i in range(n):
        a = X0 + w * i + 0.0007; b = a + w - 0.0014; d = r.uniform(-0.0006, 0.0004)
        k.frame(a, b, 0.0036, h - 0.0036, (0.0045, 0.0045, 0.0200, 0.0045), -0.0022 + d, 0.012, ANOD, ALU, r=0.003, c=0.0005)
        k.hexes(a + 0.0025, b - 0.0025, 0.0215, h - 0.0065, 0.0004 + d, 0.0056, 0.0009, 0.008, HEXM)
        lx = a + 0.0085; y = -0.0022 + d                          # the latch: a bent lever, hinged low, bright where fingers rub it
        k.sweep([(lx, y - 0.0030, 0.0100), (lx, y - 0.0068, 0.0170), (lx, y - 0.0100, 0.0300), (lx, y - 0.0118, 0.0480), (lx, y - 0.0125, 0.0640), (lx, y - 0.0160, 0.0700), (lx, y - 0.0205, 0.0728)], rrprof(0.0078, 0.0024, 0.0009, 3), ALU)
        k.box(lx - 0.0055, lx + 0.0055, y - 0.0050, y + 0.001, 0.0062, 0.0130, STEEL, c=0.0008)
        for j, kd in ((0, "gpu"), (1, "act")):
            px = b - 0.0125 + 0.0072 * j; pz = 0.0128; k.lathe((px, y, pz), [(0, 0.0021), (0.0006, 0.0020), (0.0006, 0.0015), (0.0002, 0.0015)], DARK, seg=20); led.append((px, y - 0.0003, pz, kd, 0.0028))
    return k.mesh("sled_2u"), led
PORTS = [(EAR + 0.0225 + 0.0232 * i, 0.0082 + 0.0168 * j) for i in range(17) for j in range(2)]
def unit_switch():
    """1U fabric switch: two rows of cages, a light over and under each."""
    k, h, led = Kit(), U, []; ears(k, h, False); X0, X1 = EAR + 0.0010, W19 - EAR - 0.0010
    k.box(EAR, W19 - EAR, 0.012, 0.4, 0.001, h - 0.001, DARK, c=0.0003)
    k.box(X0, X1, 0.0, 0.011, 0.0008, 0.0048, GRAPH, edge=ALU); k.box(X0, X1, 0.0, 0.011, h - 0.0098, h - 0.0008, GRAPH, edge=ALU); k.box(X0, PORTS[0][0] - 0.0100, 0.0, 0.011, 0.004, h - 0.009, GRAPH, edge=ALU)
    for x, z in PORTS: k.frame(x - 0.0106, x + 0.0106, z - 0.0032, z + 0.0132 - 0.0014, 0.0014, -0.0016, 0.013, SILV, SILV, r=0.0006, c=0.0003)
    for i in range(17):
        x = PORTS[2 * i][0]
        for j, dx in enumerate((-0.0042, 0.0042)):
            z = h - 0.0056; k.lathe((x + dx, 0.0, z), [(0, 0.0018), (0.0005, 0.0017), (0.0005, 0.0013), (0.0002, 0.0013)], DARK, seg=18); led.append((x + dx, -0.0003, z, "link" if j else "act", 0.0022))
    return k.mesh("switch_1u"), led
def unit_blank():
    """1U cable tidy: a brush of slots, no lights."""
    k = Kit(); ears(k, U, False); k.box(EAR, W19 - EAR, 0.0006, 0.01, 0.0008, U - 0.0008, GRAPH, edge=ALU)
    for i in range(34): x = 0.045 + 0.0118 * i; k.box(x, x + 0.0062, -0.0004, 0.0008, 0.0100, U - 0.0100, DARK, c=0.0001)
    return k.mesh("blank_1u"), []
TYPES = {"G": (unit_gpu(), 2), "S": (unit_sled(), 2), "N": (unit_switch(), 1), "B": (unit_blank(), 1)}


# ── the console's screen: a sunk panel, a worn steel bezel, a vented case ────────────────────────────────────────
BZ, FACE = 0.0215, -0.0042                                       # bezel width; its face stands this far in front of the glass
PAINT, GASK, CASE = 10, 11, 12
MM = MATS + [worn_paint("bezel", "#282d30", .38, r=.0032), plain("gasket", "#050505", .75, spec=.25), worn_paint("case", "#23272a", .46, r=.003, amount=.9)]
x0, x1, z0, z1 = -SW / 2, SW / 2, -SH / 2, SH / 2
add = bpy.data.meshes.new("panel"); add.from_pydata([(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)], [], [(0, 1, 2, 3)]); ul = add.uv_layers.new(name="UVMap")
for i, q in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): ul.data[i].uv = q
add.materials.append(panel_mat()); put(add, (0, 0, 0))
k = Kit()
k.frame(x0 - .0016, x1 + .0016, z0 - .0016, z1 + .0016, .0026, -.0012, .006, GASK, GASK, r=.0012, c=.0005)
k.frame(x0 - BZ, x1 + BZ, z0 - BZ, z1 + BZ, BZ - .0008, FACE, .0125, PAINT, PAINT, r=.0045, c=.0014)
k.box(x0 - BZ + .0030, x1 + BZ - .0030, .0088, .0098, z0 - BZ + .003, z1 + BZ - .003, DARK, c=.0002)             # the shadow gap behind the front plate
k.box(x0 - BZ + .0012, x1 + BZ - .0012, .0106, .038, z0 - BZ + .0012, z1 + BZ - .0012, CASE, c=.0022)
for i in range(16):                                              # louvres down the side of the case
    z = z1 - .004 - .0085 * i; k.box(x0 - BZ + .0004, x0 - BZ + .004, .0165, .0325, z - .0034, z, DARK, c=.0002); k.box(x0 - BZ - .0010, x0 - BZ + .003, .016, .033, z - .0002, z + .0016, CASE, c=.0006)
for sx in (-1, 1):
    for z in (z1 + BZ / 2, z1 - .085, z0 + .085, z0 - BZ / 2): k.screw(sx * (SW / 2 + BZ / 2), z, y=FACE, r=.0042)
for x in (-.05, .05): k.screw(x, z1 + BZ / 2, y=FACE, r=.0042)
put(k.mesh("console", MM), (0, 0, 0))

# ── the rack behind: whole units, far out of focus, and only a few lights ─────
RACK = bpy.data.objects.new("rack", None); sc.collection.objects.link(RACK); RACK.location = (-.055, .46, 0.0); RACK.rotation_euler = (0, 0, math.radians(-8))
def lens_mesh():
    k = Kit(); k.lathe((0, 0, 0), [(0, .5), (.10, .49), (.26, .42), (.38, .28), (.44, .12)], 0, seg=24); return k.mesh("lens", [LENS])
LM = lens_mesh(); lamps = []
def swell(seed):
    r = random.Random(seed); return r.choice([1, 2, 2, 3]), r.uniform(0, 2 * math.pi), r.uniform(.25, .55)
def level(s, f): n, p, d = s; return 1 - d * (.5 - .5 * math.cos(2 * math.pi * n * ((f - 1) % NF) / NF + p))
WHITE_, GREEN_ = (.80, .92, 1.0), (.30, .85, .55); nl = -1
KEEP = {144: WHITE_, 145: GREEN_, 155: WHITE_, 163: WHITE_}     # the units' lights that are on: only those seen beside the screen
for rk in (-1, 0, 1, 2):
    z = -7 * U
    for i, ch in enumerate(("GNSGSNGG", "SGNSGBSG", "GSNGSGNG", "SGSNGSGS")[rk + 1]):
        (me, leds), n = TYPES[ch]; o = put(me, (rk * .6, 0, z)); o.parent = RACK
        for lx, ly, lz, kd, d in leds:
            if kd not in ("gpu", "ear", "link"): continue
            nl += 1
            if nl in KEEP:
                q = put(LM, (rk * .6 + lx, ly - .001, z + lz), name="lamp"); q.parent = RACK; q.scale = (.0070,) * 3; lamps.append((q, KEEP[nl], LAMP, swell(nl)))
        z += n * U
    k = Kit()
    for a, b_ in ((-.017, -.001), (W19 + .001, W19 + .017)): k.box(a, b_, -.002, .06, -.6, .75, GRAPH, c=.001)
    k.box(W19 + .018, .6 - .018, .05, .06, -.6, .75, DARK); put(k.mesh("upright"), (rk * .6, 0, 0)).parent = RACK

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size; l.specular_factor = spec
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.visible_camera = False
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
CORNER = Vector((x0, 0, z1))
area("lamp", (1.0, .70, .42), 6.0, .07, CORNER + Vector((-.30, -.16, .26)), CORNER + Vector((.05, 0, -.03)), sy=.12)     # the warm lamp: over the left shoulder of the screen, raking the bezel and the dust
area("fill", (.50, .72, 1.0), 2.2, .7, CORNER + Vector((-.5, -.9, .1)), CORNER, sy=.5)
area("rack_cool", (.55, .74, 1.0), 12.0, .5, (-.75, -.15, .75), (.1, .46, .15), sy=.4)
area("rack_warm", (1.0, .70, .44), 9.0, .12, (.62, .16, .62), (.05, .46, .15), sy=.25)
area("mirror", (1.0, .74, .48), .5, .16, (.42, -.42, .16), (0, 0, .06), sy=.10)                                            # its glow in the glass, right of the frame
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.007, .010, .015, 1)

# ── camera ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = .02
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 85; cam.dof.aperture_fstop = 4.5
YAW, EL, DIST = math.radians(36), math.radians(-8), .52          # angle off the screen's normal, height (below the target), distance
AIM = CORNER + Vector((.024, 0, -.034)); HERO = CORNER + Vector((.022, 0, -(HEAD + (GOLD_ROW + .5) * LH) * PIX))     # the gold row's stamp and mark at frame 1
def cam_at(f):
    ph = 2 * math.pi * ((f - 1) % NF) / NF; push = .5 - .5 * math.cos(ph)
    yw, el, di = YAW + math.radians(1.7) * math.sin(ph), EL + math.radians(.7) * push, DIST - .016 * push
    loc = AIM + di * Vector((-math.sin(yw) * math.cos(el), -math.cos(yw) * math.cos(el), math.sin(el)))
    rot = (AIM + Vector((.002 * math.sin(ph), 0, 0)) - loc).to_track_quat('-Z', 'Y') @ Matrix.Rotation(ROLL, 3, 'Z').to_quaternion()
    return loc, rot.to_euler(), (HERO - loc).dot(rot @ Vector((0, 0, -1)))
prev = None
for f in range(-4, NF + 7):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)

SHUT = .5
def set_frame(f):
    """The log's offset at each shutter tap (kept in one turn of the ring) and the rack's lights."""
    out = []
    for i, s in enumerate(SCR):
        v = scroll(f + SHUT * ((i + .5) / TAPS - .5)) % ROWS; s.outputs[0].default_value = v; out.append(v)
    SCR[0].id_data.update_tag()
    for o, c, g, s in lamps: v = g * level(s, f); o.color = (c[0] * v, c[1] * v, c[2] * v, 1); o.update_tag(); out.append(v)
    return out
if A.check:
    a, b_ = set_frame(1), set_frame(NF + 1); S = [scroll(f) for f in range(1, NF + 2)]; v = np.diff(S)
    c1, c2 = cam_at(1), cam_at(NF + 1)
    print("log and lights |301-1| %.1e  camera |301-1| %.1e  rows/loop %.3f  fastest %.3f row/frame  at rest %d frames  lamps %d" % (
        max(abs(p - q) for p, q in zip(a, b_)), (c1[0] - c2[0]).length + abs(c1[2] - c2[2]), S[-1] - S[0], v.max(), (v < 1e-6).sum(), len(lamps))); 
    lo = 0.0; gone = []
    for f in range(1, NF + 1):                                   # rows under the header inside the frame: must stay below ROWS, or a row would show twice
        loc, rot, _ = cam_at(f); m = rot.to_matrix(); z = min((loc + q * (-loc.y / q.y)).z for u in (-.5, .5) for q in [m @ Vector((u * 36 / cam.lens, -.5 * 20.25 / cam.lens, -1))])
        n = ((z1 - z) / PIX - HEAD) / LH; lo = max(lo, n); g = (GOLD_ROW - scroll(f)) % ROWS
        if g > n and g < ROWS - 1: gone.append(f)
    print("rows in view at most %.1f of %d; no gold in frames %s" % (lo, ROWS, (gone[0], gone[-1], len(gone)) if gone else "none")); raise SystemExit(0)


# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.04; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.transparent_max_bounces = 2
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False
cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
if A.border:
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = (float(v) for v in A.border.split(","))
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); set_frame(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
