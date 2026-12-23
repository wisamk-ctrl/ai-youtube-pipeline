"""search-field-typing, Blender Cycles: a question is typed into the prompt field of a laptop at night, and an answer begins.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). The display is drawn for every frame by numpy/PIL from the frame
number alone, so any frame renders the same in any chunk:
  frames 1..~22 the field is empty, the caret blinks; then a question is typed mark by mark at an uneven, human pace;
  a short hold; at T_SUB it is submitted: the line lifts out of the field and joins the conversation above, which moves
  up; an answer streams in word by word; the field is empty again. One question and answer arrive per loop and the
  conversation above is the same pattern repeated, so frame 301 is frame 1.
The camera (a small closed drift), its focus (it follows the caret, then eases back) are keyed on every frame.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --screen-only: write the display's picture instead of rendering.

Real-world scale (metres): a 14-inch 2880x1800 panel (0.105 mm pixels) in a dark aluminium laptop, the lid open 112
degrees, a keyboard with 19 mm pitch in front of it. The "text" is an invented script of thin strokes: no letter, no
digit, no logo. The caret is the only gold thing.
"""
import argparse, math, os, random, time
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--screen-only", action="store_true")
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

# ── the display, in millimetres from the panel's left edge and from the top of the drawn region ──────────────────
PW, PH = 302.0, 188.75                   # the panel
RH = 100.0                               # the drawn region: the panel's lowest 100 mm (above it the ground colour goes on)
PPM = 2880 / PW                          # panel pixels per millimetre
IW, IH = 2880, int(round(RH * PPM))
FX0, FX1 = 74.0, 228.0                   # the field
FY, FHT = 83.0, 13.0                     # its centre and height
TX = 83.0                                # where text begins, in the field and above it
XH, SW = 1.70, 0.235                      # x-height and stroke
PITCH = 4.8
HIST_Y = FY - FHT / 2 - 7.6              # the baseline of the conversation's lowest line
T_TYPE, T_SUB = 20, 206
A_START, A_LEN = 24, 58                  # after the submit: when the answer begins, how long it streams

def srgb(h): h = h.lstrip('#'); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)
G_TOP, G_BOT = srgb("#070d13"), srgb("#132230")
F_FILL, F_EDGE = srgb("#1b2f41"), srgb("#6c8ca9")
INK, INK2, DIM = srgb("#dbe6f0"), srgb("#a9bed2"), srgb("#4f6a85")
CARET, BTN, BTN_OFF = srgb("#e2a01c"), srgb("#4c7196"), srgb("#2a4157")

def sm(x):
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)

def _ring(w, y0=0.0, y1=1.0, gap=None, n=48):
    """A rounded-rectangle bowl in x-height units; gap = 0..3 opens it round one corner."""
    r = min(w, y1 - y0) * 0.44; hw, hh = w - 2 * r, (y1 - y0) - 2 * r
    segs = [("a", w - r, y0 + r, -90), ("l", w, y0 + r, 0, 1), ("a", w - r, y1 - r, 0), ("l", w - r, y1, -1, 0),
            ("a", r, y1 - r, 90), ("l", 0.0, y1 - r, 0, -1), ("a", r, y0 + r, 180), ("l", r, y0, 1, 0)]
    q = math.pi * r / 2; lens = [q, hh, q, hw, q, hh, q, hw]; tot = sum(lens)
    def at(u):
        u = (u % 1.0) * tot
        for sg, ln in zip(segs, lens):
            if u <= ln or sg is segs[-1]:
                k = min(1.0, u / ln) if ln > 0 else 0.0
                if sg[0] == "a":
                    a = math.radians(sg[3] + 90.0 * k); return (sg[1] + r * math.cos(a), sg[2] + r * math.sin(a))
                return (sg[1] + sg[3] * ln * k, sg[2] + sg[4] * ln * k)
            u -= ln
    if gap is None: return [[at(k / n) for k in range(n + 1)]]
    mid = (sum(lens[:2 * gap]) + lens[2 * gap] / 2) / tot
    u0, u1 = mid + 0.12, mid + 0.88
    return [[at(u0 + (u1 - u0) * k / n) for k in range(n + 1)]]

def glyph(r):
    """One mark: (advance, strokes) in x-height units, y = 0 at the top of the x-height, 1 at the baseline. Stems, bowls
    and bars joined the wrong way, so it has the colour of type and is no letter."""
    k = r.random(); UP, DN = -0.62, 1.40
    if k < 0.18:                                                      # a stem with two ticks, one each side, at different heights
        q = r.random(); top, bot = (UP, 1.0) if q < 0.5 else (0.0, DN) if q < 0.7 else (0.0, 1.0); a, b = r.choice([(0.26, 0.74), (0.74, 0.26)])
        return 0.52, [[(0.26, top), (0.26, bot)], [(0.0, a), (0.26, a)], [(0.26, b), (0.52, b)]]
    if k < 0.40:                                                      # an open bowl with an upright tick inside, off its floor or roof
        w = r.uniform(0.66, 0.78); g = r.randrange(4); st = _ring(w, gap=g); x = w * r.choice([0.42, 0.58])
        st.append([(x, 0.0), (x, 0.52)] if g in (1, 2) else [(x, 1.0), (x, 0.48)]); return w, st
    if k < 0.56:                                                      # an open bowl on a tall or hanging stem
        w = r.uniform(0.62, 0.72); up = r.random() < 0.6; x = w / 2      # (a hanging stem's bowl opens upward, so it is no question mark)
        st = _ring(w, gap=r.choice([1, 2]) if up else r.choice([0, 3]))
        st.append([(x, UP), (x, 0.0)] if up else [(x, 1.0), (x, DN)]); return w, st
    if k < 0.82:                                                      # two stems and a low bar that runs on, or a high one that overshoots both
        w = r.uniform(0.50, 0.60); q = r.random(); lt, lb, rt, rb = 0.0, 1.0, 0.0, 1.0
        if q < 0.28: lt = UP
        elif q < 0.42: rt = UP
        elif q < 0.56: rb = DN
        if r.random() < 0.55:
            ov = r.choice([-0.18, 0.18]); by = 0.76
            return w + max(0.0, ov), [[(0.0, lt), (0.0, lb)], [(w, rt), (w, rb)], [(min(0.0, ov), by), (w + max(0.0, ov), by)]]
        return w + 0.32, [[(0.16, lt), (0.16, lb)], [(w + 0.16, rt), (w + 0.16, rb)], [(0.0, 0.26), (w + 0.32, 0.26)]]
    if k < 0.91:                                                      # three stems of different heights on a low bar
        w = r.uniform(0.92, 1.04)
        return w, [[(0.0, 0.0), (0.0, 1.0)], [(w / 2, 0.34), (w / 2, r.choice([1.0, DN]))], [(w, r.choice([0.0, UP])), (w, 1.0)], [(0.0, 0.74), (w, 0.74)]]
    w = 1.06; h = w * 0.52                                            # two bowls, open at opposite corners
    a, b = r.choice([(2, 0), (1, 3)])
    return w, [_ring(h, gap=a)[0], [(x + w - h, y) for x, y in _ring(h, gap=b)[0]]]

def text_line(seed, words):
    """A line as [(x, advance, strokes, word index)] in millimetres from its start; ends with its width."""
    r = random.Random(seed); out = []; x = 0.0
    for wi, n in enumerate(words):
        for _ in range(n):
            w, st = glyph(r); out.append((x, w * XH, [[(px * XH, py * XH) for px, py in ln] for ln in st], wi)); x += (w + 0.34) * XH
        x += 0.46 * XH
    return out
Q = text_line(41, [3, 5, 2, 6, 3, 7, 2, 5, 4])
ANS = [text_line(51, [2, 6, 4, 3, 7, 2, 5, 4, 6, 3, 5]), text_line(52, [5, 3, 8, 2, 4, 6, 3, 3, 4, 7]), text_line(53, [4, 7, 2, 5, 3, 6, 4])]
PLACE = text_line(61, [3, 4, 7])
HT = PITCH * 1.5                                                      # a question's slot, and the space over the answer

def key_times():
    """The frame each mark is typed at: bursts inside words, a breath between words, one longer thought."""
    r = random.Random(9); t = [0.0]
    for i in range(1, len(Q)):
        g = r.uniform(0.62, 1.25)
        if Q[i][3] != Q[i - 1][3]: g += r.uniform(0.9, 1.8)           # the space bar
        if Q[i][3] == 4 and Q[i - 1][3] == 3: g += 2.6                # a thought
        t.append(t[-1] + g)
    span = T_SUB - 26 - T_TYPE
    return [T_TYPE + int(round(v / t[-1] * span)) for v in t]
KEYS = key_times()

def caret_x(f):
    n = sum(1 for k in KEYS if k <= f) if f < T_SUB else 0
    if n == 0: return TX - 0.75, n
    x, adv = Q[n - 1][0], Q[n - 1][1]
    if n < len(Q) and Q[n][3] != Q[n - 1][3] and f >= (KEYS[n - 1] + KEYS[n]) // 2: adv += 0.46 * XH      # the space is typed too
    return TX + x + adv + 0.60, n

def caret_on(f):
    """Solid while keys arrive, else a blink of 32 frames with soft edges, counted from the last event."""
    ev = [k for k in KEYS if k <= f] + ([T_SUB] if f >= T_SUB else [])
    dt = f - (max(ev) if ev else T_SUB - NF)
    u = dt % 32
    if f >= T_SUB and dt < 16: return sm((dt - 7) / 5.0)                   # it waits until the line has lifted past it
    return 1.0 if u < 17 else 1 - sm((u - 17) / 3.0) if u < 20 else 0.0 if u < 29 else sm((u - 28) / 4.0)

class Canvas:
    """A float picture; shapes are drawn 4x on a patch, reduced and blended."""
    S = 4
    def __init__(s): s.a = BASE.copy()
    def patch(s, x0, y0, x1, y1, draw, col, op=1.0, fade=None):
        from PIL import Image, ImageDraw
        a, b = max(0, int(x0 * PPM) - 2), max(0, int(y0 * PPM) - 2); c, d = min(IW, int(x1 * PPM) + 3), min(IH, int(y1 * PPM) + 3)
        if c <= a or d <= b or op <= 0: return
        im = Image.new("L", ((c - a) * s.S, (d - b) * s.S), 0); k = PPM * s.S
        draw(ImageDraw.Draw(im), lambda x: x * k - a * s.S, lambda y: y * k - b * s.S, k)
        m = np.asarray(im.resize((c - a, d - b), Image.BOX), np.float32)[..., None] / 255 * op
        if fade is not None: m = m * fade[b:d, None, None]
        s.a[b:d, a:c] += m * (col - s.a[b:d, a:c])
    def text(s, line, x0, base, col, ops, fade=None):
        """A line of marks with its baseline at base (mm). ops(i) = the opacity of mark i."""
        groups = {}
        for i, g in enumerate(line):
            o = round(ops(i), 2)
            if o > 0: groups.setdefault(o, []).append(g)
        for o, gs in groups.items():
            def draw(d, X, Y, k):
                w = max(2, int(round(SW * k))); h = w / 2
                for gx, adv, st, _ in gs:
                    for ln in st:
                        p = [(X(x0 + gx + px), Y(base - XH + py)) for px, py in ln]
                        d.line(p, fill=255, width=w, joint="curve")
                        for q in (p[0], p[-1]): d.ellipse([q[0] - h, q[1] - h, q[0] + h, q[1] + h], fill=255)
            s.patch(x0 + gs[0][0] - 1, base - XH * 1.9, x0 + gs[-1][0] + gs[-1][1] + 1, base + XH * 0.7, draw, col, o, fade)
    def rr(s, x0, y0, x1, y1, r, col, op=1.0):
        s.patch(x0, y0, x1, y1, lambda d, X, Y, k: d.rounded_rectangle([X(x0), Y(y0), X(x1), Y(y1)], radius=r * k, fill=255), col, op)

_yy, _xx = np.mgrid[0:IH, 0:IW].astype(np.float32) / PPM
_g = np.exp(-(((_xx - 151) / 80) ** 2 + ((_yy - FY) / 28) ** 2))[..., None]                                # the ground is a little lighter round the field
BASE = G_TOP + (G_BOT - G_TOP) * _g
FADE = np.clip((np.arange(IH) / PPM - 22) / 34, 0, 1).astype(np.float32); FADE = FADE * FADE * (3 - 2 * FADE)
DITH = np.random.default_rng(1).random((IH, IW, 1), np.float32) - 0.5

def screen_rgb(f):
    """The drawn region at frame f, sRGB floats, top row first."""
    f = (f - 1) % NF + 1
    c = Canvas()
    typing = sm((f - T_TYPE) / 40.0) * (1 - sm((f - T_SUB) / 10.0))
    # the field: an edge, a fill, the submit disc
    c.rr(FX0, FY - FHT / 2, FX1, FY + FHT / 2, FHT / 2, F_EDGE, 0.62 + 0.38 * typing)
    c.rr(FX0 + 0.26, FY - FHT / 2 + 0.26, FX1 - 0.26, FY + FHT / 2 - 0.26, FHT / 2 - 0.26, F_FILL)
    on = sm((f - KEYS[0]) / 6.0) * (1 - sm((f - T_SUB - 2) / 8.0)); press = max(0.0, 1 - abs(f - T_SUB) / 4.0)
    bx = FX1 - FHT / 2; br = 4.5 * (1 - 0.07 * press); bc = BTN_OFF + (BTN - BTN_OFF) * on
    c.rr(bx - br, FY - br, bx + br, FY + br, br, bc * (1 + 0.25 * press))
    def arrow(d, X, Y, k):
        w = int(0.62 * k); d.line([X(bx), Y(FY + 1.7), X(bx), Y(FY - 1.6)], fill=255, width=w)
        d.line([X(bx - 1.45), Y(FY - 0.2), X(bx), Y(FY - 1.75), X(bx + 1.45), Y(FY - 0.2)], fill=255, width=w, joint="curve")
    c.patch(bx - 3, FY - 3, bx + 3, FY + 3, arrow, INK, 0.35 + 0.6 * on)
    # the conversation, newest first, rising from the field
    base_f = FY + XH / 2 + 0.05
    y = HIST_Y
    for turn in range(0, 4):
        tb = f - T_SUB + turn * NF
        if tb < 0: continue
        dim = (1 - 0.50 * typing) if turn > 0 else 1.0     # every earlier turn, from the first key; not the line just sent
        # the answer: word by word, each word fading in over 5 frames; a line takes its place just before its first word
        nw = sum(l[-1][3] + 1 for l in ANS); acc = [0]
        for l in ANS: acc.append(acc[-1] + l[-1][3] + 1)
        tw = lambda n: A_START + A_LEN * n / nw
        for li in range(len(ANS) - 1, -1, -1):
            a = sm((tb - tw(acc[li]) + 9) / 9.0)
            l = ANS[li]; c.text(l, TX, y, INK2, lambda i: 0.86 * dim * sm((tb - tw(acc[li] + l[i][3])) / 5.0), FADE)
            y -= PITCH * a
        y -= (HT - PITCH) * sm((tb - A_START + 9) / 9.0)
        a = sm(tb / 15.0)
        yq = base_f + (y - base_f) * a
        c.text(Q, TX, yq, INK, lambda i: (1.0 - 0.10 * a) * dim, FADE)
        y -= HT * a
        if y < 0: break
    # what is being typed, the resting placeholder, the caret
    x, n = caret_x(f)
    if n: c.text(Q, TX, base_f, INK, lambda i: 0.0 if i >= n else 1.0 if f > KEYS[i] else 0.75)
    else: c.text(PLACE, TX + 0.6, base_f, DIM, lambda i: 0.85 if f < T_SUB else 0.85 * sm((f - T_SUB - 10) / 12.0))
    c.rr(x - 0.23, FY - 2.45, x + 0.23, FY + 2.45, 0.21, CARET, caret_on(f))
    return np.clip(c.a + DITH / 255, 0, 1)

if A.screen_only:
    from PIL import Image
    os.makedirs(A.out, exist_ok=True)
    for f in range(A.start, A.end + 1): Image.fromarray((screen_rgb(f) * 255 + 0.5).astype(np.uint8)).save(os.path.join(A.out, "screen_%04d.png" % f))
    raise SystemExit(0)

import bpy
from mathutils import Vector, Matrix, Quaternion
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    c = [float(v) for v in srgb(h)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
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
def slab(name, items, mat, bevel=0.0, parent=None, r=0.0, seg=3):
    """One mesh of many upright slabs with rounded corners: items = [((sx, sy, sz), (x, y, z of the top))]."""
    verts, faces = [], []
    for (sx, sy, sz), (x, y, z) in items:
        rr = min(r, sx / 2.01, sy / 2.01); pts = []
        for cx, cy, a0 in ((sx / 2 - rr, sy / 2 - rr, 0), (-sx / 2 + rr, sy / 2 - rr, 90), (-sx / 2 + rr, -sy / 2 + rr, 180), (sx / 2 - rr, -sy / 2 + rr, 270)):
            for k in range(6 if rr else 1):
                a = math.radians(a0 + 90 * k / 5); pts.append((x + cx + rr * math.cos(a), y + cy + rr * math.sin(a)))
        n = len(pts); s = len(verts)
        verts += [(p[0], p[1], z - sz) for p in pts] + [(p[0], p[1], z) for p in pts]
        faces += [tuple(range(s + n, s + 2 * n)), tuple(reversed(range(s, s + n)))] + [(s + i, s + (i + 1) % n, s + n + (i + 1) % n, s + n + i) for i in range(n)]
    o = add_obj(name, verts, faces, mat, smooth=False, parent=parent)
    if bevel:
        b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = seg; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(50)
        for p in o.data.polygons: p.use_smooth = True
    return o

# ── materials ────────────────────────────────────────────────────────────────
def grained(name, col, rough, metallic=0.0, scale=2500.0, bump=0.12, var=0.06, spec=0.5):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic; b.inputs["Specular IOR Level"].default_value = spec
    tc = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 2.0
    L.new(tc.outputs["Object"], n.inputs["Vector"])
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 70.0; n2.inputs["Detail"].default_value = 3.0; L.new(tc.outputs["Object"], n2.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[1].default_value = 0.35; rr.inputs[2].default_value = 0.65      # skin oil: broad, uneven sheen
    rr.inputs[3].default_value = rough - var; rr.inputs[4].default_value = rough + var; L.new(n2.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.00003
    L.new(n.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
alu = grained("alu", "#5a5d62", 0.36, metallic=1.0)
capm = grained("caps", "#0c0d0f", 0.40, bump=0.2, var=0.08)
well = grained("well", "#08090a", 0.5)
rubber = grained("rubber", "#060607", 0.6)

SCREEN_E, SPILL = 1.55, 30.0              # the panel seen by the lens; and as a light on the things round it
screen_img = bpy.data.images.new("screen", IW, IH, alpha=False)
def glass(N, L, b):
    """The laptop's coated glass: nearly clean, with faint wipe marks that only show where a lamp mirrors."""
    tc = N.new("ShaderNodeTexCoord")
    b.inputs["Base Color"].default_value = (0.003, 0.003, 0.004, 1.0); b.inputs["Specular IOR Level"].default_value = 0.32
    mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, math.radians(35)); mp.inputs["Scale"].default_value = (14.0, 120.0, 1.0)
    L.new(tc.outputs["Object"], mp.inputs[0]); st = N.new("ShaderNodeTexNoise"); st.inputs["Scale"].default_value = 1.0; st.inputs["Detail"].default_value = 3.0
    L.new(mp.outputs[0], st.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[1].default_value = 0.45; rr.inputs[2].default_value = 0.75; rr.inputs[3].default_value = 0.10; rr.inputs[4].default_value = 0.16
    L.new(st.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
def panel_mat():
    m, N, L, b = new_mat("panel"); glass(N, L, b)
    tc = N.new("ShaderNodeTexCoord"); t = N.new("ShaderNodeTexImage"); t.image = screen_img; t.extension = 'EXTEND'; t.interpolation = 'Cubic'
    L.new(tc.outputs["UV"], t.inputs["Vector"])
    lift = N.new("ShaderNodeMix"); lift.data_type = 'RGBA'; lift.blend_type = 'ADD'; lift.inputs[0].default_value = 1.0
    L.new(t.outputs["Color"], lift.inputs[6]); lift.inputs[7].default_value = (0.0008, 0.0014, 0.0024, 1.0); L.new(lift.outputs[2], b.inputs["Emission Color"])
    lp = N.new("ShaderNodeLightPath"); mr = N.new("ShaderNodeMapRange"); mr.inputs[3].default_value = SPILL; mr.inputs[4].default_value = SCREEN_E
    L.new(lp.outputs["Is Camera Ray"], mr.inputs[0])
    sp = N.new("ShaderNodeTexNoise"); sp.inputs["Scale"].default_value = 4500.0; L.new(tc.outputs["Object"], sp.inputs["Vector"])       # the coating's fine sparkle
    sr = N.new("ShaderNodeMapRange"); sr.inputs[3].default_value = 0.86; sr.inputs[4].default_value = 1.14; L.new(sp.outputs["Fac"], sr.inputs[0])
    mu = N.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; L.new(mr.outputs[0], mu.inputs[0]); L.new(sr.outputs[0], mu.inputs[1]); L.new(mu.outputs[0], b.inputs["Emission Strength"])
    # a little dust on the glass, lit by the practical and the panel: sparse specks 0.05 to 0.12 mm wide
    vo = N.new("ShaderNodeTexVoronoi"); vo.voronoi_dimensions = "2D"; vo.inputs["Scale"].default_value = 330.0; L.new(tc.outputs["Object"], vo.inputs["Vector"])
    sx = N.new("ShaderNodeSeparateXYZ"); L.new(vo.outputs["Color"], sx.inputs[0])
    sz = N.new("ShaderNodeMapRange"); sz.inputs[1].default_value = 0.66; sz.inputs[2].default_value = 1.0; sz.inputs[3].default_value = 0.0; sz.inputs[4].default_value = 0.034
    L.new(sx.outputs[0], sz.inputs[0])
    lt = N.new("ShaderNodeMath"); lt.operation = 'LESS_THAN'; L.new(vo.outputs["Distance"], lt.inputs[0]); L.new(sz.outputs[0], lt.inputs[1])
    op = N.new("ShaderNodeMath"); op.operation = 'MULTIPLY'; op.inputs[1].default_value = 0.55; L.new(lt.outputs[0], op.inputs[0])
    df = N.new("ShaderNodeEmission"); df.inputs["Color"].default_value = (0.62, 0.58, 0.52, 1.0); df.inputs["Strength"].default_value = 0.42
    mx = N.new("ShaderNodeMixShader"); L.new(op.outputs[0], mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(df.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m

# ── the laptop: hinge line = the X axis, the deck runs toward -Y at z = 0, the lid leans back ─────────────────────
LEAN = math.radians(22.0); V0 = 0.0100   # the panel's lower edge above the hinge, along the lid
lid = bpy.data.objects.new("lid", None); sc.collection.objects.link(lid); lid.rotation_euler = (math.radians(90) - LEAN, 0, 0)
LM = Matrix.Rotation(math.radians(90) - LEAN, 3, 'X')
def on_screen(xmm, ymm):
    """Display millimetres to world."""
    return LM @ Vector(((xmm - PW / 2) / 1000, V0 + (RH - ymm) / 1000, 0.0))
pw, ph = PW / 1000, PH / 1000
gl, GN, GL_, gb = new_mat("border"); glass(GN, GL_, gb)
slab("lid_glass", [((pw + 0.012, ph + 0.012, 0.001), (0, V0 + ph / 2, -0.0001))], gl, bevel=0.0003, parent=lid, r=0.006)
slab("lid_shell", [((pw + 0.0155, ph + 0.0155, 0.0042), (0, V0 + ph / 2, -0.0004))], alu, bevel=0.0008, parent=lid, r=0.008)
add_obj("panel", [(-pw / 2, V0, 0), (pw / 2, V0, 0), (pw / 2, V0 + ph, 0), (-pw / 2, V0 + ph, 0)], [(0, 1, 2, 3)], panel_mat(), smooth=False,
        uvs=[(0, 0), (1, 0), (1, PH / RH), (0, PH / RH)], parent=lid)
bar = add_obj("hinge", *(lambda n: ([(sx * 0.125, 0.0052 * math.cos(2 * math.pi * k / n) + 0.001, 0.0052 * math.sin(2 * math.pi * k / n) - 0.0038) for sx in (-1, 1) for k in range(n)],
              [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)]))(40), rubber)
slab("deck", [((pw + 0.0155, 0.215, 0.011), (0, -0.0055 - 0.1075, 0.0))], alu, bevel=0.0010, r=0.010)
KP = 0.0190; ky0 = -0.0230
slab("key_well", [((15 * KP + 0.002, 0.1035, 0.0004), (0, ky0 - 0.0495, 0.00012))], well, r=0.003)
caps = []
cw = KP - 0.0026
for i in range(14): caps.append((((15 * KP) / 14 - 0.0026, 0.0092, 0.0022), (-7.5 * KP + (i + 0.5) * 15 * KP / 14, ky0 - 0.0046, 0.0013)))       # the function row
rows = [[1] * 13 + [2], [1.5] + [1] * 12 + [1.5], [1.8] + [1] * 11 + [2.2], [2.3] + [1] * 10 + [2.7], [1, 1, 1, 1.3, 5.6, 1.3, 1, 1, 1, .8]]
for ri, row in enumerate(rows):
    x = -7.5 * KP; k = 15.0 / sum(row)
    for wd_ in row:
        w = wd_ * k * KP; caps.append(((w - 0.0026, cw, 0.0022), (x + w / 2, ky0 - 0.0092 - 0.0026 - cw / 2 - ri * KP, 0.0013))); x += w
slab("caps", caps, capm, bevel=0.0005, r=0.0016)
# each cap carries one small mark of the same invented script (never in focus)
lr = random.Random(3); lv, lf = [], []
for (sx, sy, _), (kx, ky, kz) in caps:
    if sx > 0.022: continue
    u = 0.0026 if sy > 0.012 else 0.0015; gw, st = glyph(lr)
    for ln in st:
        pts = ln[::6] + [ln[-1]] if len(ln) > 6 else ln
        for (ax, ay), (bx_, by_) in zip(pts, pts[1:]):
            p, q = Vector((kx + (ax - gw / 2) * u, ky - (ay - 0.5) * u, kz + 0.00003)), Vector((kx + (bx_ - gw / 2) * u, ky - (by_ - 0.5) * u, kz + 0.00003))
            if (q - p).length < 1e-6: continue
            t = (q - p).normalized() * 0.00016; o_ = Vector((-t.y, t.x, 0)); n = len(lv)
            lv += [tuple(p - t + o_), tuple(p - t - o_), tuple(q + t - o_), tuple(q + t + o_)]; lf.append((n, n + 1, n + 2, n + 3))
add_obj("legends", lv, lf, grained("legend", "#b9bec4", 0.6), smooth=False)
add_obj("desk", [(-2, -2, -0.0125), (2, -2, -0.0125), (2, 2, -0.0125), (-2, 2, -0.0125)], [(0, 1, 2, 3)], grained("desk", "#1a120c", 0.4), smooth=False)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size; l.specular_factor = spec
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False
    return o
area("key", (1.0, 0.70, 0.40), 6.0, 0.08, (0.55, -0.035, 0.13), (0.0, -0.05, 0.0), sy=0.10)        # the warm practical, from the far right, low across the keys
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.006, 0.010, 1.0)

# ── camera ───────────────────────────────────────────────────────────────────
# what the glass mirrors far away on the right: a lamp in the room, small, warm and dim. Placed along the mirrored line of sight.
ROLL = math.radians(5.0)
LENS, FSTOP, DIST, YAW, ELEV = 90.0, 5.6, 0.30, math.radians(41), math.radians(15)
cam = bpy.data.cameras.new("cam"); cam.lens = LENS; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = FSTOP; cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
XS = [caret_x(f)[0] for f in range(1, T_SUB)]; XEND = XS[-1]
def focus_x(f):
    """The operator's hand: the caret's place, smoothed while it types, then an unhurried pull back to the start."""
    f = (f - 1) % NF + 1
    num = den = 0.0
    for d in range(-24, 25):
        g = math.exp(-(d / 9.0) ** 2 / 2); j = min(max(f + d, 1), T_SUB - 1); num += g * XS[j - 1]; den += g
    x = num / den
    return x + (XS[0] - XEND) * sm((f - T_SUB - 2) / 44.0) if f > T_SUB - 26 else x
def cam_at(f):
    ph_ = 2 * math.pi * (f - 1) / NF
    fx = focus_x(f); foc = on_screen(fx - 0.8, FY)
    push = 0.5 - 0.5 * math.cos(ph_)
    aim = on_screen(108 + 13 * push, FY + 9.0)
    yaw = YAW + math.radians(1.6) * math.sin(ph_); d = DIST - 0.018 * push; el = ELEV
    loc = aim + Vector((-math.sin(yaw) * math.cos(el), -math.cos(yaw) * math.cos(el), math.sin(el))) * d
    rot = (aim - loc).to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), ROLL)
    return loc, rot.to_euler(), (foc - loc).dot((aim - loc).normalized())
def mirror_glow(xmm, ymm, d, r, col, st):
    c0 = cam_at(1)[0]; p = on_screen(xmm, ymm); n = LM @ Vector((0, 0, 1)); v = (p - c0).normalized(); v = v - 2 * v.dot(n) * n
    m, N, L, b = new_mat("lamp"); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = col; e.inputs[1].default_value = st
    L.new(e.outputs[0], N["Material Output"].inputs["Surface"])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=r, location=p + v * d); o = bpy.context.object
    o.data.materials.append(m); o.visible_camera = o.visible_diffuse = False
mirror_glow(172, 58, 1.6, 0.070, (1.0, 0.58, 0.26, 1.0), 9.0)
prev = None
for f in range(0, NF + 3):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy()
    co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)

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
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = [float(v) for v in A.border.split(",")]
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass

def set_screen(f):
    """update_tag matters: with persistent data, update() alone leaves the first frame's picture on the panel."""
    px = np.ones((IH, IW, 4), np.float32); px[..., :3] = screen_rgb(f)[::-1]
    screen_img.pixels.foreach_set(px.ravel()); screen_img.update(); screen_img.update_tag()

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    t0 = time.time(); set_screen(f); sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
