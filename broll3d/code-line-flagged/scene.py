"""code-line-flagged (v3), Blender Cycles: a close, off-axis look at one monitor of code at night; one line carries
a small gold mark.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). The text does not move (someone is reading). What moves is a
function of ph = 2*pi*(f-1)/300 and is keyed on every frame, so frame 301 equals frame 1:
  the camera (a small closed ellipse, real motion blur), the focus (it breathes a few millimetres along the marked
  line) and a soft block cursor on that line (CURSOR_BLINKS whole fades per loop).

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale (metres): a 27-inch 2560x1440 panel (0.2336 mm pixels) in a thin black-glass border and a narrow
aluminium edge. The picture on it is drawn pixel for pixel by numpy into tex/: an editor in a restrained dark theme,
70 lines of "characters" on a monospace grid. Every character is a glyph cell (an x-height, ascender, descender or
cap-height body with a nick or a hole, thin tall cells for brackets, dots and dashes), so it reads as type that
cannot quite be resolved and no letterform exists at any distance. One statement is flagged: its glyphs are tinted gold,
a gold squiggle runs under all of it, with a gold gutter mark, a soft gold band and a tick in the scrollbar. 90 mm, f/2.8, about 38 degrees to the panel, a little below the line.
Light: the panel itself, one warm practical that rims the bezel and rakes the glass (dust), far soft sources for
bokeh. No violet, no bloom.
"""
import argparse, math, os, random, time
import bpy
import numpy as np
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
ap.add_argument("--grid", type=float, default=-1.0)   # look development only: override GRID
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ── what to tune ─────────────────────────────────────────────────────────────
PX_W, PX_H = 2560, 1440          # the panel's pixels
SW, SH = 0.598, 0.3364           # a 27-inch 16:9 panel
CW, LH = 8, 20                   # a character cell in panel pixels: 320 columns, 72 lines, about 70 in view
TOP = 6                          # pixels above the first line
FIND_IND = 4                     # its indent level
FL = 21                          # the line with the finding (0 = top)
SCREEN = 1.15                    # emission strength of the picture
GRID = 0.5 if A.grid < 0 else A.grid     # how much of each pixel's RGB stripe structure shows (1 = the real thing)
CURSOR_BLINKS = 6
RIM_W, RIM_SPEC = 1.5, 0.03
AIM = (0.0, -0.006)              # where the camera points, relative to the gold mark (metres along the panel, up)
LENS, FSTOP, DIST, ANGLE = 90.0, 2.8, 0.60, math.radians(38)

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
def rgb(h):
    h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)

def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]

def add_obj(name, verts, faces, mat=None, smooth=True, uvs=None, parent=None):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if uvs is not None:
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices: uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if mat: me.materials.append(mat)
    if parent: o.parent = parent
    return o

def boxes(name, items, mat, bevel=0.0, parent=None, seg=3):
    """One mesh of many axis-aligned boxes: items = [((sx, sy, sz), (x, y, z))]."""
    verts, faces = [], []
    for size, loc in items:
        sx, sy, sz = (s / 2 for s in size); n = len(verts)
        verts += [(loc[0] + a, loc[1] + b, loc[2] + c) for a, b, c in
                  [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz), (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]]
        faces += [tuple(n + i for i in f) for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]]
    o = add_obj(name, verts, faces, mat, smooth=False, parent=parent)
    if bevel:
        b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = seg
        for p in o.data.polygons: p.use_smooth = True
    return o

# ── the editor's picture, pixel for pixel ────────────────────────────────────
BGC, BANDC = rgb("#0d1117"), rgb("#161b22")
TXT, PUN, COM = rgb("#c9d1d9"), rgb("#8b949e"), rgb("#5f6b79")
KEY, FUN, STR, NUM = rgb("#7f9fc4"), rgb("#7fb3aa"), rgb("#c4b38a"), rgb("#c9a37a")
GUT, GUTHI, GUIDE = rgb("#3b4350"), rgb("#8b949e"), rgb("#1b212a")
GOLDC = rgb("#D9B13B")
XH, ASC, DESC, BASE = 7, 4, 3, 14        # x-height, ascender and descender in pixels; the baseline's row in a cell

def glyph(a, x, y, kind, rnd):
    """Write one glyph cell's coverage (0..1) into a at cell origin (x, y). No letterform: a body with a nick or a
    hole; x = x-height, a = ascender, d = descender, c = cap height (figures), then the thin and small signs."""
    b = y + BASE
    if kind in "xadc":
        w = rnd.choice([4, 5, 5, 5, 6]); x0 = x + 1 + (rnd.random() < 0.3 and w < 6)
        top = b - XH - (ASC if kind in "ac" else 0); bot = b + (DESC if kind == "d" else 0)
        if kind == "a" and rnd.random() < 0.5: w = max(4, w - 1)
        g = np.ones((bot - top, w), np.float32)
        for cy, cx in ((0, 0), (0, -1), (-1, 0), (-1, -1)):                 # corners: one or two are rounded off
            if rnd.random() < 0.45: g[cy, cx] = 0.30
        if kind in "xd" and rnd.random() < 0.38:                             # a counter: a small hole, off centre
            hy = rnd.randint(1, g.shape[0] - 3); hx = rnd.randint(1, w - 2)
            g[hy:hy + rnd.choice([1, 1, 2]), hx:hx + 1] = 0.15
        if rnd.random() < 0.45:                                             # a nick in one side
            ny = rnd.randint(1, g.shape[0] - 2); g[ny, 0 if rnd.random() < 0.5 else -1] = 0.2
        if rnd.random() < 0.5: g[:, -1] *= 0.6                              # the last column is half covered (antialiasing)
        a[top:bot, x0:x0 + w] = np.maximum(a[top:bot, x0:x0 + w], g)
    elif kind == "|":   a[b - XH - ASC:b + 2, x + 3:x + 5] = [[0.95, 0.5]] if rnd.random() < 0.5 else [[0.5, 0.95]]
    elif kind == ".":   a[b - 2:b, x + 3:x + 5] = 0.9
    elif kind == ",":   a[b - 2:b, x + 3:x + 5] = 0.9; a[b:b + 2, x + 3] = 0.6
    elif kind == ":":   a[b - 2:b, x + 3:x + 5] = 0.9; a[b - XH:b - XH + 2, x + 3:x + 5] = 0.9
    elif kind == "-":   a[b - 4:b - 2, x + 1:x + 7] = 0.85
    elif kind == "=":   a[b - 5:b - 4, x + 1:x + 7] = 0.85; a[b - 2:b - 1, x + 1:x + 7] = 0.85
    elif kind == "'":   a[b - XH - ASC:b - XH - ASC + 4, x + 3:x + 5] = 0.8

def word(rnd, n, cap=False):
    if cap: return "c" * n
    return "".join(rnd.choice("xxxxxxxaaad") for _ in range(n))

def code_line(rnd, indent, finding=False):
    """One line as [(kind, colour)] and whether it opens a block."""
    out = []; opens = False
    def put(s, col): out.extend((ch, col) for ch in s)
    def ident(col=None, lo=3, hi=11): put(word(rnd, rnd.randint(lo, hi)), TXT if col is None else col)
    def args():
        put("|", PUN)
        for i in range(rnd.choice([0, 1, 1, 2, 2, 3])):
            if i: put(", ", PUN)
            q = rnd.random()
            if q < 0.22: put("'", STR); put(word(rnd, rnd.randint(3, 12)), STR); put("'", STR)
            elif q < 0.34: put(word(rnd, rnd.randint(1, 4), cap=True), NUM)
            else:
                ident()
                if rnd.random() < 0.3: put(".", PUN); ident(lo=2, hi=7)
        put("|", PUN)
    if finding:                                                              # the flagged statement: about 48 cells, all of it marked
        ident(lo=6, hi=6); put(" = ", PUN); ident(FUN, 5, 5); put(".", PUN); ident(FUN, 7, 7); put("|", PUN)
        ident(lo=7, hi=7); put(".", PUN); ident(lo=5, hi=5); put(", ", PUN); put(word(rnd, 2, cap=True), NUM); put("|", PUN)
        put(".", PUN); ident(FUN, 6, 6); put("|", PUN); put("'", STR); put(word(rnd, 7), STR); put("'", STR); put("|", PUN)
        warm = rgb("#ecc45a")                                                # its glyphs take a warm gold tint
        out = [(ch, col * 0.30 + warm * 0.70) for ch, col in out]
        return out, False, (0, len(out))
    k = rnd.random()
    if k < 0.10:                                                              # a comment
        put("--", COM); put(" ", COM)
        for i in range(rnd.randint(2, 9)): put(word(rnd, rnd.randint(2, 9)) + " ", COM)
        return out, False, None
    if k < 0.30:                                                              # a block opener
        put(word(rnd, rnd.choice([2, 3, 3, 5, 6])), KEY); put(" ", TXT); ident()
        if rnd.random() < 0.6: args()
        elif rnd.random() < 0.5: put(" ", TXT); put(word(rnd, 2), KEY); put(" ", TXT); ident()
        put(":", PUN); return out, True, None
    if k < 0.42:                                                              # keyword then expression
        put(word(rnd, rnd.choice([3, 5, 6])), KEY); put(" ", TXT); ident()
        if rnd.random() < 0.5: put(".", PUN); ident(FUN, 3, 9); args()
        return out, False, None
    ident()
    if rnd.random() < 0.35: put(".", PUN); ident(lo=2, hi=8)
    if rnd.random() < 0.7:
        put(" = ", PUN)
        q = rnd.random()
        if q < 0.2: put("'", STR); put(word(rnd, rnd.randint(4, 18)), STR); put("'", STR)
        elif q < 0.3: put(word(rnd, rnd.randint(1, 5), cap=True), NUM)
        else:
            ident(FUN if rnd.random() < 0.6 else None)
            if rnd.random() < 0.5: put(".", PUN); ident(FUN, 3, 9)
            if rnd.random() < 0.75: args()
            if rnd.random() < 0.45: put(".", PUN); ident(FUN, 3, 8); args()
            if rnd.random() < 0.2: put(" - ", PUN); ident(lo=2, hi=6)
    else: args()
    return out, False, None

def editor_tex(seed=5):
    from PIL import Image
    rnd = random.Random(seed)
    img = np.empty((PX_H, PX_W, 3), np.float32); img[:] = BGC
    cur = np.zeros((PX_H, PX_W), np.float32)
    nl = (PX_H - TOP) // LH; C0 = 8                                            # code starts at column 8, after the gutter
    y = TOP + FL * LH; img[y:y + LH, :] = BANDC * 0.85 + GOLDC * 0.10             # the current-line band, softly gold
    indent = 2; mark = None
    for i in range(nl):
        y = TOP + i * LH; a = np.zeros((PX_H, PX_W), np.float32)
        # the gutter: a line number, right-aligned, in cap-height cells
        n = len(str(400 + i))
        ga = np.zeros_like(a)
        for d in range(n): glyph(ga, (5 - n + d) * CW + 2, y, "c", rnd)
        gc = GUTHI if i == FL else GUT
        img[y:y + LH, :6 * CW + 2] += ga[y:y + LH, :6 * CW + 2, None] * (gc - img[y:y + LH, :6 * CW + 2])
        if i == FL:
            toks, opens, span = code_line(rnd, FIND_IND, finding=True); ind = FIND_IND
        elif rnd.random() < 0.13 and abs(i - FL) > 1:
            toks, opens, span, ind = [], False, None, indent
        else:
            if rnd.random() < 0.22 and indent > 0: indent -= rnd.choice([1, 1, 2]) if indent > 1 else 1
            if abs(i - FL) <= 2: indent = FIND_IND
            toks, opens, span = code_line(rnd, indent); ind = indent
        for g in range(ind):                                                   # indent guides
            gx = (C0 + g * 4) * CW; img[y:y + LH, gx] = GUIDE
        x = (C0 + ind * 4) * CW
        cols = np.zeros((PX_H if False else LH, PX_W, 3), np.float32)
        for j, (ch, col) in enumerate(toks):
            cx = x + j * CW
            if cx > PX_W - 30 * CW: break
            if ch != " ":
                glyph(a, cx, y, ch, rnd); cols[:, cx:cx + CW] = col
        al = a[y:y + LH, :, None]
        img[y:y + LH] = img[y:y + LH] * (1 - al) + cols * al
        if opens: indent = min(6, indent + 1)
        if i == FL:
            s0, s1 = span; xa, xb = x + s0 * CW, x + s1 * CW
            for px in range(xa, xb):                                           # the squiggle: a 6-pixel zigzag, 3 pixels deep, 2 thick
                zy = y + BASE + 3 + (0, 1, 2, 3, 2, 1)[(px - xa) % 6]
                img[zy, px] = GOLDC; img[zy + 1, px] = GOLDC; img[zy + 2, px] = img[zy + 2, px] * 0.5 + GOLDC * 0.5
            yy, xx = np.mgrid[0:12, 0:12]; dot = np.clip(5.9 - np.hypot(yy - 5.5, xx - 5.5), 0, 1).astype(np.float32)   # the gutter mark
            gy = y + BASE - 10
            reg = img[gy:gy + 12, 3:15]; reg[:] = reg * (1 - dot[..., None]) + GOLDC * dot[..., None]
            cx = x + (len(toks) + 0) * CW                                       # the cursor: a block after the line's last sign
            cur[y + BASE - XH - ASC:y + BASE + 3, cx + 1:cx + CW] = 1.0
            mark = ((xa + xb) / 2, y + BASE - 3, cx)
    img[:, PX_W - 12:PX_W - 2] = rgb("#12171e"); img[int(PX_H * 0.24):int(PX_H * 0.37), PX_W - 11:PX_W - 3] = rgb("#2a313b")   # a scrollbar
    ty = TOP + FL * LH + LH // 2; img[ty - 2:ty + 2, PX_W - 12:PX_W - 2] = GOLDC                 # and the finding's tick in it
    img[:, 7 * CW + 3] = GUIDE
    p = os.path.join(TEX, "editor.png"); Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(p)
    pc = os.path.join(TEX, "cursor.png"); Image.fromarray((cur * 255).astype(np.uint8)).save(pc)
    # one panel pixel: three stripes and the black matrix between them
    S = 48; t = np.zeros((S, S, 3), np.float32); yy = (np.arange(S) + 0.5) / S; xx = (np.arange(S) + 0.5) / S
    vy = np.clip((0.46 - np.abs(yy - 0.5)) / 0.05, 0, 1)
    for c, cen in enumerate((1 / 6, 0.5, 5 / 6)): t[:, :, c] = vy[:, None] * np.clip((0.125 - np.abs(xx - cen)) / 0.03, 0, 1)[None, :]
    t /= t.mean(axis=(0, 1)); t /= t.max()
    pg = os.path.join(TEX, "subpixel.png"); Image.fromarray((t * 255).astype(np.uint8)).save(pg)
    return p, pc, pg, float(1.0 / (t.mean())), mark

p_ed, p_cur, p_grid, GRID_GAIN, MARK = editor_tex()
def panel_xyz(px, py):
    """Panel pixel to world: the panel is the XZ plane at y = 0, facing -Y, centred on the origin."""
    return Vector((-SW / 2 + px / PX_W * SW, 0.0, SH / 2 - py / PX_H * SH))
GOLD_P = panel_xyz(MARK[0], MARK[1])

# ── materials ────────────────────────────────────────────────────────────────
def plain_mat(name, col, rough=0.45, metallic=0.0, coat=0.0, noise=0.0, nscale=600.0):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = col if isinstance(col, (list, tuple)) else lin(col)
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metallic
    b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.06
    if noise:
        tc = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = nscale; n.inputs["Detail"].default_value = 3.0
        L.new(tc.outputs["Object"], n.inputs["Vector"])
        rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = max(0.03, rough - noise); rr.inputs[4].default_value = rough + noise
        L.new(n.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08; bp.inputs["Distance"].default_value = 0.00004
        L.new(n.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def glass_surface(N, L, b, dust=True):
    """Anti-glare glass: matte, with a fine sparkle in its roughness, and a little dust that only shows where the
    practical rakes it. Returns the surface shader socket."""
    tc = N.new("ShaderNodeTexCoord")
    b.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1.0); b.inputs["Specular IOR Level"].default_value = 0.13    # a matte panel under a raking lamp: more than this and the warm veil eats the blacks
    sp = N.new("ShaderNodeTexNoise"); sp.inputs["Scale"].default_value = 9000.0; sp.inputs["Detail"].default_value = 1.0
    L.new(tc.outputs["Object"], sp.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.30; rr.inputs[4].default_value = 0.46
    L.new(sp.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.05; bp.inputs["Distance"].default_value = 0.00002
    L.new(sp.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    if not dust: return b.outputs[0], sp
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 420.0; vo.inputs["Randomness"].default_value = 1.0
    L.new(tc.outputs["Object"], vo.inputs["Vector"])
    near = N.new("ShaderNodeMath"); near.operation = 'LESS_THAN'; near.inputs[1].default_value = 0.055; L.new(vo.outputs["Distance"], near.inputs[0])
    sx = N.new("ShaderNodeSeparateXYZ"); L.new(vo.outputs["Color"], sx.inputs[0])
    few = N.new("ShaderNodeMath"); few.operation = 'GREATER_THAN'; few.inputs[1].default_value = 0.93; L.new(sx.outputs[0], few.inputs[0])
    dm = N.new("ShaderNodeMath"); dm.operation = 'MULTIPLY'; L.new(near.outputs[0], dm.inputs[0]); L.new(few.outputs[0], dm.inputs[1])
    df = N.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (0.55, 0.52, 0.48, 1.0)
    mx = N.new("ShaderNodeMixShader"); L.new(dm.outputs[0], mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(df.outputs[0], mx.inputs[2])
    return mx.outputs[0], sp

ANIM = {}
def panel_mat():
    m, N, L, b = new_mat("panel")
    tc = N.new("ShaderNodeTexCoord")
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p_ed); t.extension = 'EXTEND'; t.interpolation = 'Closest'
    L.new(tc.outputs["UV"], t.inputs["Vector"])
    c = N.new("ShaderNodeTexImage"); c.image = bpy.data.images.load(p_cur); c.image.colorspace_settings.name = 'Non-Color'
    c.extension = 'EXTEND'; c.interpolation = 'Closest'; L.new(tc.outputs["UV"], c.inputs["Vector"])
    cv = N.new("ShaderNodeValue"); ANIM["cursor"] = cv
    ca = N.new("ShaderNodeMath"); ca.operation = 'MULTIPLY'; L.new(c.outputs["Color"], ca.inputs[0]); L.new(cv.outputs[0], ca.inputs[1])
    mc = N.new("ShaderNodeMix"); mc.data_type = 'RGBA'; L.new(ca.outputs[0], mc.inputs[0]); L.new(t.outputs["Color"], mc.inputs[6])
    mc.inputs[7].default_value = lin("#aeb6bf"); col = mc.outputs[2]
    # an LCD's black is not black, and the panel dims a little toward its edges and when seen from the side
    lift = N.new("ShaderNodeMix"); lift.data_type = 'RGBA'; lift.blend_type = 'ADD'; lift.inputs[0].default_value = 1.0
    L.new(col, lift.inputs[6]); lift.inputs[7].default_value = (0.0016, 0.0020, 0.0030, 1.0); col = lift.outputs[2]
    if GRID > 0:                                                    # the RGB stripes of each pixel and the black matrix
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (PX_W, PX_H, 1.0); L.new(tc.outputs["UV"], mp.inputs[0])
        g = N.new("ShaderNodeTexImage"); g.image = bpy.data.images.load(p_grid); g.image.colorspace_settings.name = 'Non-Color'
        g.extension = 'REPEAT'; g.interpolation = 'Linear'; L.new(mp.outputs[0], g.inputs["Vector"])
        gg = N.new("ShaderNodeMix"); gg.data_type = 'RGBA'; gg.blend_type = 'MULTIPLY'; gg.inputs[0].default_value = GRID
        L.new(col, gg.inputs[6]); L.new(g.outputs["Color"], gg.inputs[7])
        ga = N.new("ShaderNodeMix"); ga.data_type = 'RGBA'; ga.blend_type = 'MULTIPLY'; ga.inputs[0].default_value = 1.0
        k = 1.0 + GRID * (GRID_GAIN - 1.0); ga.inputs[7].default_value = (k, k, k, 1.0); L.new(gg.outputs[2], ga.inputs[6]); col = ga.outputs[2]
    surf, sp = glass_surface(N, L, b)
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35
    ang = N.new("ShaderNodeMapRange"); ang.inputs[3].default_value = SCREEN; ang.inputs[4].default_value = SCREEN * 0.55
    L.new(lw.outputs["Facing"], ang.inputs[0])
    spk = N.new("ShaderNodeMapRange"); spk.inputs[3].default_value = 0.90; spk.inputs[4].default_value = 1.10     # the anti-glare sparkle
    L.new(sp.outputs["Fac"], spk.inputs[0])
    st = N.new("ShaderNodeMath"); st.operation = 'MULTIPLY'; L.new(ang.outputs[0], st.inputs[0]); L.new(spk.outputs[0], st.inputs[1])
    L.new(col, b.inputs["Emission Color"]); L.new(st.outputs[0], b.inputs["Emission Strength"])
    L.new(surf, N["Material Output"].inputs["Surface"])
    return m

def emit_mat(name, col, strength):
    m, N, L, b = new_mat(name)
    e = N.new("ShaderNodeEmission"); e.inputs["Color"].default_value = col; e.inputs["Strength"].default_value = strength
    L.new(e.outputs[0], N["Material Output"].inputs["Surface"]); return m

# ── the monitor ──────────────────────────────────────────────────────────────
BZ = 0.0055                      # the black border under the same glass
m_border, BN, BL, bb = new_mat("border_glass"); bsurf, _ = glass_surface(BN, BL, bb); BL.new(bsurf, BN["Material Output"].inputs["Surface"])
alu = plain_mat("edge_alu", (0.70, 0.70, 0.72, 1.0), rough=0.26, metallic=1.0, noise=0.08, nscale=1400.0)
shell = plain_mat("shell", "#0b0b0d", rough=0.5, noise=0.06)
fw, fh = SW + 2 * BZ, SH + 2 * BZ
boxes("front", [((fw, 0.004, fh), (0, 0.0022, 0))], m_border, bevel=0.0004)
boxes("edge", [((fw + 0.0030, 0.0075, fh + 0.0030), (0, 0.0048, 0))], alu, bevel=0.0011)
boxes("shell", [((fw - 0.006, 0.02, fh - 0.006), (0, 0.018, 0))], shell, bevel=0.006)
x, z = SW / 2, SH / 2
add_obj("panel", [(-x, 0.0, -z), (x, 0.0, -z), (x, 0.0, z), (-x, 0.0, z)], [(0, 1, 2, 3)], panel_mat(), smooth=False, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    l.specular_factor = spec
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    o.visible_camera = False
    return o
# the warm practical: from the far (left) side, a little in front of the glass, so it rims the edge and rakes the dust
area("rim", (1.0, 0.72, 0.44), RIM_W, 0.10, (-0.62, -0.085, GOLD_P.z + 0.10), (GOLD_P.x, 0.0, GOLD_P.z), sy=0.20, spec=RIM_SPEC)

wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.006, 0.007, 0.010, 1.0); wd.node_tree.nodes["Background"].inputs[1].default_value = 1.0

# ── camera: a closed ellipse, keyed on every frame; the focus breathes along the marked line ─────────────────────
cam = bpy.data.cameras.new("cam"); cam.lens = LENS; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = FSTOP; cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF
    push = 0.5 - 0.5 * math.cos(ph)                                   # 0 at frame 1, 1 at frame 151
    ang = ANGLE + math.radians(2.2) * math.sin(ph)
    d = DIST - 0.035 * push
    loc = GOLD_P + Vector((d * math.cos(ang), -d * math.sin(ang), -0.050 + 0.010 * math.sin(ph)))
    tgt = GOLD_P + Vector((AIM[0] - 0.004 * push, 0.0, AIM[1] + 0.003 * math.sin(ph)))
    foc = GOLD_P + Vector((0.006 * math.sin(ph + 0.6), 0.0, 0.0))    # the sharp zone slides about a character each way
    view = (tgt - loc).normalized()
    return loc, (tgt - loc).to_track_quat('-Z', 'Y').to_euler(), (foc - loc).dot(view)
prev = None
for f in range(0, NF + 3):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy()
    co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    cv = ANIM["cursor"]                                               # a soft fade, CURSOR_BLINKS whole times per loop
    cv.outputs[0].default_value = 0.85 * (0.5 + 0.5 * math.cos(2 * math.pi * CURSOR_BLINKS * (f - 1) / NF)) ** 1.5
    cv.outputs[0].keyframe_insert("default_value", frame=f)

# ── what is behind: only light, far out of focus. Placed along the rays of the frame-1 camera (u, v in 0..1). ────
def ray_point(u, v, d):
    loc, rot, _ = cam_at(1); m = rot.to_matrix()
    return loc + m @ (Vector(((u - 0.5) * 36.0 / LENS, (v - 0.5) * 20.25 / LENS, -1.0)).normalized() * d)
def glow(name, u, v, d, size, col, strength, rz=0.0):
    o = boxes(name, [(size, (0, 0, 0))], emit_mat(name, col, strength)); o.location = ray_point(u, v, d); o.rotation_euler = (0, 0, rz)
glow("far_wall", 0.02, 0.50, 3.2, (2.4, 0.01, 1.6), (1.0, 0.62, 0.36, 1.0), 0.012, math.radians(-40))
glow("far_screen", 0.085, 0.40, 1.7, (0.50, 0.004, 0.28), (0.30, 0.44, 0.60, 1.0), 0.30, math.radians(-25))
for k, (u, v, d, r, colr, st) in enumerate([(0.045, 0.80, 2.4, 0.030, (1.0, 0.52, 0.20, 1.0), 1.1), (0.150, 0.93, 2.8, 0.024, (1.0, 0.60, 0.28, 1.0), 0.9),
                                            (0.115, 0.14, 2.6, 0.020, (0.45, 0.70, 1.0, 1.0), 0.7), (0.010, 0.24, 3.0, 0.030, (1.0, 0.55, 0.22, 1.0), 0.8)]):
    glow("point%d" % k, u, v, d, (r, r, r), colr, st)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 8.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.04; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 6; cy.transparent_max_bounces = 4
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
if A.border:
    bx = [float(v) for v in A.border.split(",")]
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = bx
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
