"""phone-assistant-chat, Blender Cycles still life: a chat with an assistant on a phone's screen, a black and gold pen.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Two things move, both pure functions of the frame number:
  - the camera, a small closed ellipse keyed on every frame as a function of ph = 2*pi*(f-1)/300;
  - the screen: an image drawn with PIL for each frame (screen_rgb(f)) and pushed into one Blender image. The
    conversation is a repeating pattern of two turns (four bubbles). In 300 frames exactly one whole pattern
    arrives, so the picture at frame 301 is the picture at frame 1.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--variant a|b]
  --preview: 960x540, 16 samples.
  --variant a (default), macro across the glass: the phone flat on a leather desk pad, the camera low (22 degrees)
      and close, 100 mm at f/4, focused on the last lines of the newest answer; the rest of the chat melts away;
      the pen lies beside the phone, its gold band in the focal plane.
  --variant b, the screen is the light: a dim room, the phone nearly upright against two books, 85 mm at f/2.8;
      an open notebook and the pen in front, a warm lamp far behind.

Real-world scale (metres). A generic slab phone (brushed aluminium frame, glass front, no logo, no notch). The
display is an emissive image under a glossy glass surface with a few faint smears. Nothing to read: the chat's
"text" is an invented script of thin strokes (stems, bowls open at a corner, bars off the middle, ascenders,
descenders, stops and commas) set in words and wrapped ragged-right, so it has the texture of type and spells nothing. Dark theme: charcoal answers, muted blue
questions, off-white text; the newest answer carries a thin gold edge. No violet.
"""
import argparse, math, os, random, time
import bpy
import numpy as np
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--variant", choices=("a", "b"), default="a", help="a: macro across the glass; b: the screen is the light")
ap.add_argument("--screen-only", action="store_true", help="write the screen images of the frames to --out and stop")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

# ── the screen: drawn per frame, a pure function of the frame number ─────────
# Layout units: 684 x 1468 (10 per mm of glass). Drawn at 4x, stored at 2x (1368 x 2936).
TW, TH, SS, OUT = 684, 1468, 4, 2
BG, A_FILL, U_FILL = (0, 0, 0), (37, 39, 44), (38, 70, 126)          # a dark theme: charcoal answers, muted blue questions
INK, U_INK, GREY, DIM = (198, 198, 192), (204, 211, 224), (128, 132, 140), (62, 65, 72)     # text at about 87%, not white
CYAN, GOLDC = (34, 211, 238), (217, 177, 59)
CHAT_TOP, CHAT_BOT = 200, 1278
SIDE, PAD, XH, PITCH, GAP, RAD = 34, 24, 15, 40, 16, 26                 # x-height 1.5 mm, leading about 1.35 em
SW = XH / 5.6                                # stroke width of the text marks
INNER = TW - 2 * SIDE
BLOCK = 150                                  # frames per turn (a question and its answer); two turns per loop
T_TYPING, T_ANSWER, STREAM = 22, 48, 74      # within a turn: the dots appear, the answer opens, its text streams in
T0 = 140                                     # frame 1 sits late in a turn: the answer is complete and at rest
H_IND = 2 * PAD + XH - 4

def sm(x):
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)
def mixc(a, b, t): return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))
def bh(nlines): return 2 * PAD + XH + (nlines - 1) * PITCH

def _ring(w, y0=0.0, y1=1.0, gap=None, n=64):
    """A rounded-rectangle bowl as a polyline in x-height units. gap = 0..3 opens it round one corner (a quarter of
    its outline is left out), so it is a bowl with a counter but never a closed letter-like ring."""
    r = min(w, y1 - y0) * 0.36; hw, hh = w - 2 * r, (y1 - y0) - 2 * r
    segs = [("a", w - r, y0 + r, -90), ("l", w, y0 + r, 0, 1), ("a", w - r, y1 - r, 0), ("l", w - r, y1, -1, 0),
            ("a", r, y1 - r, 90), ("l", 0.0, y1 - r, 0, -1), ("a", r, y0 + r, 180), ("l", r, y0, 1, 0)]
    lens = [math.pi * r / 2, hh, math.pi * r / 2, hw, math.pi * r / 2, hh, math.pi * r / 2, hw]; tot = sum(lens)
    def at(u):
        u = (u % 1.0) * tot
        for sg, ln in zip(segs, lens):
            if u <= ln or sg is segs[-1]:
                q = min(1.0, u / ln) if ln > 0 else 0.0
                if sg[0] == "a":
                    a = math.radians(sg[3] + 90.0 * q); return (sg[1] + r * math.cos(a), sg[2] + r * math.sin(a))
                return (sg[1] + sg[3] * ln * q, sg[2] + sg[4] * ln * q)
            u -= ln
    if gap is None: return [[at(k / n) for k in range(n + 1)]]
    mid = (sum(lens[:2 * gap]) + lens[2 * gap] / 2) / tot                       # the middle of that corner's arc
    u0, u1 = mid + 0.13, mid + 1.0 - 0.13
    return [[at(u0 + (u1 - u0) * k / n) for k in range(n + 1)]]
def glyph(r):
    """One text mark: (advance, strokes) in x-height units; y = 0 is the top of the x-height, 1 the baseline. Built
    from what type is built from (stems, bowls with counters, bars, ascenders, descenders) but joined the wrong way:
    bowls open at a corner, bars sit off the middle, stems overshoot their bars. No letter of any alphabet is drawn."""
    k = r.random(); A, D = -0.66, 1.36
    if k < 0.24:                                                               # a narrow stem, plain, tall or hanging, sometimes flagged
        q = r.random(); top, bot = (A, 1.0) if q < 0.38 else (0.0, D) if q < 0.55 else (0.0, 1.0)
        st = [[(0.10, top), (0.10, bot)]]; w = 0.20
        if r.random() < 0.45:
            fy = r.uniform(0.28, 0.72); fl = r.uniform(0.20, 0.30); st.append([(0.10, fy), (0.10 + fl, fy)]); w = 0.10 + fl
        return w, st
    if k < 0.44:                                                               # a bowl, open at one corner
        w = r.uniform(0.52, 0.64); return w, _ring(w, gap=r.randrange(4))
    if k < 0.60:                                                               # a bowl with a spur inside
        w = r.uniform(0.54, 0.66); st = _ring(w, gap=r.randrange(4)); by = r.choice([0.36, 0.64])
        st.append([(0.0, by), (w * 0.56, by)] if r.random() < 0.5 else [(w, by), (w * 0.44, by)]); return w, st
    if k < 0.80:                                                               # two stems and a bar off the middle; one stem may run tall or hang
        w = r.uniform(0.46, 0.58); by = r.choice([r.uniform(0.20, 0.34), r.uniform(0.66, 0.80)]); q = r.random()
        lt, lb, rt, rb = 0.0, 1.0, 0.0, 1.0
        if q < 0.26: lt = A
        elif q < 0.40: rt = A
        elif q < 0.52: rb = D
        elif q < 0.60: lb = D
        ov = r.choice([-0.20, 0.20])                                           # the bar runs on past one stem
        return w + max(0.0, ov), [[(0.0, lt), (0.0, lb)], [(w, rt), (w, rb)], [(min(0.0, ov), by), (w + max(0.0, ov), by)]]
    if k < 0.90:                                                               # three stems and a bar: a wide mark
        w = r.uniform(0.86, 1.00); by = r.choice([r.uniform(0.22, 0.34), r.uniform(0.66, 0.78)])
        return w, [[(0.0, 0.0), (0.0, 1.0)], [(w / 2, by), (w / 2, 1.0 if by < 0.5 else 0.0)], [(w, 0.0), (w, 1.0)], [(0.0, by), (w, by)]]
    w = r.uniform(0.90, 1.04); h = w * 0.52                                    # two bowls side by side, one open: another wide mark
    a = _ring(h, gap=None)[0]; b = [(x + w - h, y) for x, y in _ring(h, gap=r.choice([0, 1]))[0]]
    return w, [a, b]
def greek(seed, nwords, maxw, breaks=()):
    """Greeked text: words of text marks with the widths, spaces and stops of real sentences, wrapped ragged-right.
    Returns the lines as lists of (x, strokes, dots), in layout units."""
    r = random.Random(seed); lines = [[]]; x = 0.0
    for wi in range(nwords):
        cells = []; wx = 0.0
        for _ in range(r.choice([1, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 5, 5, 6, 6, 7, 8, 9, 10])):
            w, st = glyph(r); cells.append((wx, [[(px * XH, py * XH) for px, py in ln] for ln in st], None)); wx += (w + 0.30) * XH
        q = r.random()
        if q < 0.15: cells.append((wx - 0.10 * XH, [], "." if q < 0.09 else ",")); wx += 0.12 * XH   # a stop or a comma
        if (x > 0 and x + wx > maxw) or wi in breaks: lines.append([]); x = 0.0
        lines[-1] += [(x + cx, st, dt) for cx, st, dt in cells]; x += wx + XH * 0.42
    return lines
def bubble(seed, nwords, wfrac, breaks=()):
    lines = greek(seed, nwords, wfrac * INNER - 2 * PAD, breaks)
    wid = lambda c: c[0] + (max(p[0] for ln in c[1] for p in ln) if c[1] else 0.0)
    return {"lines": lines, "w": max(wid(c) for ln in lines for c in ln) + 2 * PAD + SW, "h": bh(len(lines)), "n": sum(len(ln) for ln in lines)}
# the repeating pattern: two turns. Long answers, so that one pattern is nearly as tall as the chat (no visible repeat)
USERS = [bubble(11, 5, 0.70), bubble(12, 16, 0.72)]
ASSTS = [bubble(21, 50, 0.82, breaks=(17, 36)), bubble(22, 57, 0.82, breaks=(13, 30, 45))]

def screen_rgb(f):
    """The display at frame f as uint8 RGB (TH*OUT, TW*OUT, 3), top row first."""
    from PIL import Image, ImageDraw
    S = SS
    im = Image.new("RGB", (TW * S, TH * S), BG); d = ImageDraw.Draw(im)
    def rr(x0, y0, x1, y1, r, fill, outline=None, width=0, corners=None):
        x0, y0, x1, y1 = (int(round(v * S)) for v in (x0, y0, x1, y1))
        if x1 - x0 < 4 or y1 - y0 < 4: return
        r = min(r * S, (x1 - x0) / 2 - 1, (y1 - y0) / 2 - 1)
        d.rounded_rectangle([x0, y0, x1, y1], radius=max(0, r), fill=fill, outline=outline, width=int(round(width * S)), corners=corners)
    def circ(cx, cy, r, fill): d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], fill=fill)
    def cells(row, x0, y0, col, xh=XH, upto=None, clip_y=None):
        """One line of text marks at (x0, y0 = top of the x-height): round-capped strokes, drawn 4x and reduced."""
        k = xh / XH; sw = max(2, int(round(SW * k * S))); hw = sw / 2.0
        if clip_y is not None and y0 + xh * 1.4 > clip_y: return
        for i, (cx, strokes, dot) in enumerate(row):
            if upto is not None and i >= upto: break
            for ln in strokes:
                pts = [((x0 + (cx + px) * k) * S, (y0 + py * k) * S) for px, py in ln]
                d.line(pts, fill=col, width=sw, joint="curve")
                for px, py in (pts[0], pts[-1]): d.ellipse([px - hw, py - hw, px + hw, py + hw], fill=col)
            if dot:
                px, py = (x0 + cx * k) * S, (y0 + xh * 0.93) * S; rd = hw * 1.15
                d.ellipse([px - rd, py - rd, px + rd, py + rd], fill=col)
                if dot == ",": d.line([px + rd * 0.3, py, px - rd * 0.9, py + rd * 2.6], fill=col, width=max(2, int(sw * 0.8)))
    t = (f - 1) % NF + T0
    y = float(CHAT_BOT)
    k = int(t // BLOCK)
    for kk in range(k, k - 5, -1):
        tb = t - kk * BLOCK                                    # frames since this turn began
        # the assistant's answer (newer, so lower): dots, then the bubble opens line by line as its text streams in
        B = ASSTS[kk % 2]
        a_in = sm((tb - T_TYPING) / 8.0)
        if a_in > 0:
            g = sm((tb - T_ANSWER) / 10.0)
            shown = B["n"] * min(1.0, max(0.0, (tb - T_ANSWER - 3) / float(STREAM)))
            acc = 0; li = 0; fl = 0.0
            for i, ln in enumerate(B["lines"]):
                if shown <= acc + len(ln) or i == len(B["lines"]) - 1: li = i; fl = min(1.0, (shown - acc) / len(ln)); break
                acc += len(ln)
            opened = min(float(len(B["lines"])), li + fl + 1.0) if shown > 0 else sm((tb - T_ANSWER) / 6.0)   # the bubble opens steadily, one line ahead of the text
            h = (H_IND + (bh(1) - H_IND) * opened) if opened < 1 else bh(1) + (opened - 1) * PITCH
            w = 104 + (B["w"] - 104) * g
            newest = g * (1 - sm((tb - T_ANSWER - BLOCK) / 16.0))  # the gold edge marks the newest answer only
            x0 = SIDE; by0 = y - h * a_in
            rr(x0, by0, x0 + w * (0.7 + 0.3 * a_in), y, RAD, mixc(BG, A_FILL, a_in), outline=mixc(A_FILL, (230, 186, 58), newest) if newest > 0.02 else None,
               width=3.4, corners=(True, True, True, False))
            dots = a_in * (1 - sm((tb - T_ANSWER) / 6.0))
            if dots > 0.02:
                for i in range(3):
                    pulse = 0.35 + 0.65 * (0.5 + 0.5 * math.cos(2 * math.pi * (tb / 30.0) - i * 1.25))
                    circ(x0 + 30 + i * 22, y - (H_IND / 2) * a_in, 5.5 * a_in, mixc(A_FILL, GREY, dots * pulse))
            acc = 0
            for i, ln in enumerate(B["lines"]):
                n = int(min(len(ln), max(0, shown - acc))); acc += len(ln)
                if n > 0: cells(ln, x0 + PAD, by0 + PAD + i * PITCH, INK, upto=n, clip_y=y - PAD * 0.35)
            y -= (h + GAP) * a_in
        # the user's question: it opens upward out of the entry field
        B = USERS[kk % 2]; w, h = B["w"], B["h"]
        a = sm(tb / 14.0)
        if a > 0:
            ws = 0.6 + 0.4 * a; x1 = TW - SIDE; la = sm((tb - 7) / 9.0)
            fill = mixc(BG, U_FILL, min(1.0, a * 1.6))
            rr(x1 - w * ws, y - h * a, x1, y, RAD * a, fill, corners=(True, True, False, True))
            if la > 0:
                for i, ln in enumerate(B["lines"]): cells(ln, x1 - w + PAD, y - h + PAD + i * PITCH, mixc(fill, U_INK, la))
            y -= (h + GAP) * a
        if y < CHAT_TOP - 400: break
    # the chat fades out under the header and stops at the entry field
    ramp = np.clip((np.arange(TH * S) / S - CHAT_TOP) / 110.0, 0, 1); ramp[int((CHAT_BOT + 4) * S):] = 0
    mask = Image.fromarray(np.repeat((ramp * 255).astype(np.uint8)[:, None], TW * S, axis=1), "L")
    im = Image.composite(im, Image.new("RGB", im.size, BG), mask); d = ImageDraw.Draw(im)
    # status row: tiny marks, none of them a character
    cells(greek(3, 1, 400)[0][:4], 50, 48, (200, 202, 206), xh=13)
    for i in range(4): d.rectangle([(574 + i * 7) * S, (60 - 4 - i * 3) * S, (578 + i * 7) * S, 60 * S], fill=(200, 202, 206))
    rr(612, 47, 644, 62, 4.5, None, outline=(150, 153, 160), width=1.4); rr(615, 50, 634, 59, 2.5, (200, 202, 206)); rr(645, 51, 648, 58, 1.5, (150, 153, 160))
    # header: a back chevron, a plain disc, a name and a status line of greeked cells, a menu of three dots
    d.line([54 * S, 118 * S, 42 * S, 130 * S, 54 * S, 142 * S], fill=(170, 173, 180), width=int(2.6 * S), joint="curve")
    circ(100, 130, 25, (52, 55, 62)); circ(100, 130, 9, (150, 153, 160))
    cells(greek(5, 2, 400)[0], 140, 112, INK, xh=17); cells(greek(6, 3, 400)[0], 140, 144, GREY, xh=11)
    for i in range(3): circ(632, 118 + i * 12, 2.6, (170, 173, 180))
    d.line([34 * S, 186 * S, (TW - 34) * S, 186 * S], fill=(26, 28, 32), width=S)
    # the entry field: greeked placeholder, a send disc with an arrowhead
    rr(34, 1302, 580, 1376, 37, (16, 17, 20), outline=(44, 47, 54), width=1.4); cells(greek(7, 3, 400)[0], 64, 1331, DIM, xh=15)
    circ(616, 1339, 31, U_FILL); d.polygon([(616 * S, 1325 * S), (604 * S, 1344 * S), (628 * S, 1344 * S)], fill=U_INK); rr(613.5, 1340, 618.5, 1354, 1, U_INK)
    rr(262, 1419, 422, 1425, 3, (130, 133, 140))
    # the panel ends 2 mm inside the glass, with round corners
    mask = Image.new("L", (TW * S, TH * S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([18 * S, 18 * S, (TW - 18) * S, (TH - 18) * S], radius=64 * S, fill=255)
    im = Image.composite(im, Image.new("RGB", im.size, (0, 0, 0)), mask)
    return np.asarray(im.resize((TW * OUT, TH * OUT), Image.LANCZOS))

if A.screen_only:
    print('lines', [len(b['lines']) for b in USERS + ASSTS], 'period', sum(b['h'] + GAP for b in USERS + ASSTS), 'chat', CHAT_BOT - CHAT_TOP)
    from PIL import Image
    os.makedirs(A.out, exist_ok=True)
    for f in range(A.start, A.end + 1): Image.fromarray(screen_rgb(f)).save(os.path.join(A.out, "screen_%04d.png" % f))
    raise SystemExit(0)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]

def add_obj(name, verts, faces, mat=None, smooth=True, uvs=None):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if uvs is not None:
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices: uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o

def box(name, size, loc, mat, bevel=0.0, rot=0.0, seg=4):
    sx, sy, sz = (s / 2 for s in size)
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz), (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = add_obj(name, v, f, mat, smooth=False); o.location = loc; o.rotation_euler = (0, 0, rot)
    if bevel:
        b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = seg
        for p in o.data.polygons: p.use_smooth = True
    return o

def lathe(name, profile, mat, seg=64, axis='X'):
    verts, faces = [], []
    for u, r in profile:
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append((u, r * math.cos(a), r * math.sin(a)) if axis == 'X' else (r * math.cos(a), r * math.sin(a), u))
    n = len(profile)
    for i in range(n - 1):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    faces.append(tuple(reversed(range(seg)))); faces.append(tuple(range((n - 1) * seg, n * seg)))
    return add_obj(name, verts, faces, mat)

def rr_outline(w, h, r, seg=16):
    """A rounded rectangle about the origin, counter-clockwise: [(point, outward normal)]."""
    out = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-(w / 2 - r), h / 2 - r, 90), (-(w / 2 - r), -(h / 2 - r), 180), (w / 2 - r, -(h / 2 - r), 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg); n = (math.cos(a), math.sin(a))
            out.append(((cx + r * n[0], cy + r * n[1]), n))
    return out

def loft(name, outline, profile, mat, bottom=None, top=None, uv_box=None):
    """Sweep a wall profile [(offset along the outline's normal, z)] round an outline; flat caps have their own
    vertices so their edge stays crisp. bottom/top: the offset of that cap, or None for an open end."""
    n = len(outline); verts, faces = [], []
    for dd, z in profile:
        for (p, nm) in outline: verts.append((p[0] + nm[0] * dd, p[1] + nm[1] * dd, z))
    for j in range(len(profile) - 1):
        for i in range(n):
            a, b = j * n + i, j * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
    for cap, z, flip in ((bottom, profile[0][1], True), (top, profile[-1][1], False)):
        if cap is None: continue
        s = len(verts)
        for (p, nm) in outline: verts.append((p[0] + nm[0] * cap, p[1] + nm[1] * cap, z))
        idx = list(range(s, s + n)); faces.append(tuple(reversed(idx)) if flip else tuple(idx))
    uvs = None
    if uv_box: uvs = [((v[0] - uv_box[0]) / (uv_box[1] - uv_box[0]), (v[1] - uv_box[2]) / (uv_box[3] - uv_box[2])) for v in verts]
    return add_obj(name, verts, faces, mat, uvs=uvs)

# ── materials ────────────────────────────────────────────────────────────────
def wood_mat():
    """Lacquered dark walnut: stretched noise bands for the grain, a second noise for figure, bump and a clear coat."""
    m, N, L, b = new_mat("walnut")
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (22.0, 1.1, 1.0)
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(62)); L.new(tc.outputs["Object"], mp.inputs[0])
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 9.0; n1.inputs["Detail"].default_value = 9.0
    n1.inputs["Roughness"].default_value = 0.62; n1.inputs["Distortion"].default_value = 0.9; L.new(mp.outputs[0], n1.inputs["Vector"])
    wv = N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'; wv.inputs["Scale"].default_value = 1.4
    wv.inputs["Distortion"].default_value = 5.5; wv.inputs["Detail"].default_value = 3.0; wv.inputs["Detail Scale"].default_value = 1.6
    L.new(mp.outputs[0], wv.inputs["Vector"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'FLOAT'; mix.inputs[0].default_value = 0.22
    L.new(n1.outputs["Fac"], mix.inputs[2]); L.new(wv.outputs["Fac"], mix.inputs[3])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.25; e[0].color = lin("#120a06"); e[1].position = 0.9; e[1].color = lin("#4a2d1a")
    mid = cr.color_ramp.elements.new(0.55); mid.color = lin("#26160c")
    L.new(mix.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Base Color"])
    fine = N.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 260.0; fine.inputs["Detail"].default_value = 3.0
    mp2 = N.new("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (30.0, 1.0, 1.0); mp2.inputs["Rotation"].default_value = (0, 0, math.radians(62))
    L.new(tc.outputs["Object"], mp2.inputs[0]); L.new(mp2.outputs[0], fine.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.28; rr.inputs[4].default_value = 0.46
    L.new(fine.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.12; bp.inputs["Distance"].default_value = 0.0004
    L.new(fine.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    b.inputs["Coat Weight"].default_value = 0.55; b.inputs["Coat Roughness"].default_value = 0.09
    return m

def paper_mat(name):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = lin("#e9e3d4"); b.inputs["Roughness"].default_value = 0.9
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 1.0, 2600.0)
    L.new(tc.outputs["Object"], mp.inputs[0])                    # the page edges: fine layers along z
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.0; n.inputs["Detail"].default_value = 1.0; L.new(mp.outputs[0], n.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.0002
    L.new(n.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def metal_mat(name, col, rough=0.2, scratch=0.0, brushed=False):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = col; b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = rough
    if scratch:
        tc = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 900.0; n.inputs["Detail"].default_value = 4.0
        if brushed:                                              # the grain runs round the frame: stretch the noise along x and y
            mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.03, 0.03, 6.0)
            L.new(tc.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], n.inputs["Vector"])
        else:
            L.new(tc.outputs["Object"], n.inputs["Vector"])
        rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = max(0.02, rough - scratch); rr.inputs[4].default_value = rough + scratch
        L.new(n.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08; bp.inputs["Distance"].default_value = 0.00003
        L.new(n.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def leather_mat(name, col):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = 0.5
    tc = N.new("ShaderNodeTexCoord"); v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 900.0
    L.new(tc.outputs["Object"], v.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.35; bp.inputs["Distance"].default_value = 0.00025
    L.new(v.outputs["Distance"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

VA = A.variant == "a"
# emission strength of the panel as seen by the camera, in mirror reflections, and as a light on the things round it
SCREEN_E, SCREEN_GLOSS, SCREEN_SPILL = (1.15, 1.6, 2.5) if VA else (1.0, 1.6, 90.0)
PIX = 0.00014                            # variant a: the pitch of the visible subpixel structure, metres
def screen_mat(img):
    """An emissive panel under glass: the picture emits, the surface on top is a clean gloss with a few smears."""
    m, N, L, b = new_mat("screen")
    def mth(op, a, c=None):
        n = N.new("ShaderNodeMath"); n.operation = op
        for k, v in enumerate((a, c)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[k].default_value = v
            else: L.new(v, n.inputs[k])
        return n.outputs[0]
    tc = N.new("ShaderNodeTexCoord")
    t = N.new("ShaderNodeTexImage"); t.image = img; t.extension = 'EXTEND'; t.interpolation = 'Cubic'
    b.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1.0); b.inputs["IOR"].default_value = 1.52
    if VA:
        # a macro of a display: each colour's emitters sit on a fine diamond lattice, the three lattices shifted by a
        # third of the pitch. It only shows where the lens is sharp; elsewhere it averages to the picture.
        xyz = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], xyz.inputs[0]); k = 2 * math.pi / PIX
        cy_ = mth('COSINE', mth('MULTIPLY', xyz.outputs["Y"], k))
        cc = N.new("ShaderNodeCombineXYZ")
        for ci, ph_ in enumerate((2.094, 0.0, -2.094)):
            cx_ = mth('COSINE', mth('ADD', mth('MULTIPLY', xyz.outputs["X"], k), ph_))
            L.new(mth('ADD', mth('MULTIPLY', mth('MULTIPLY', cx_, cy_), 0.42), 1.0), cc.inputs[ci])
        vm = N.new("ShaderNodeVectorMath"); vm.operation = 'MULTIPLY'; L.new(t.outputs["Color"], vm.inputs[0]); L.new(cc.outputs[0], vm.inputs[1])
        L.new(vm.outputs["Vector"], b.inputs["Emission Color"])
    else:
        L.new(t.outputs["Color"], b.inputs["Emission Color"])
    lp = N.new("ShaderNodeLightPath")
    st_ = mth('ADD', mth('ADD', SCREEN_SPILL, mth('MULTIPLY', lp.outputs["Is Camera Ray"], SCREEN_E - SCREEN_SPILL)),
              mth('MULTIPLY', lp.outputs["Is Glossy Ray"], SCREEN_GLOSS - SCREEN_SPILL))
    L.new(st_, b.inputs["Emission Strength"])
    # a clean glass with a few faint wipe smears: long streaks (a noise stretched 12:1 along one diagonal), kept
    # only inside a few broad patches; the roughness rises a little there, so the smears show only where a light mirrors
    mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, math.radians(32)); mp.inputs["Scale"].default_value = (13.0, 160.0, 1.0)
    L.new(tc.outputs["Object"], mp.inputs[0])
    st = N.new("ShaderNodeTexNoise"); st.inputs["Scale"].default_value = 1.0; st.inputs["Detail"].default_value = 2.0; L.new(mp.outputs[0], st.inputs["Vector"])
    r1 = N.new("ShaderNodeMapRange"); r1.interpolation_type = 'SMOOTHSTEP'; r1.inputs[1].default_value = 0.52; r1.inputs[2].default_value = 0.72
    L.new(st.outputs["Fac"], r1.inputs[0])
    pt = N.new("ShaderNodeTexNoise"); pt.inputs["Scale"].default_value = 17.0; pt.inputs["Detail"].default_value = 1.0; L.new(tc.outputs["Object"], pt.inputs["Vector"])
    r2 = N.new("ShaderNodeMapRange"); r2.interpolation_type = 'SMOOTHSTEP'; r2.inputs[1].default_value = 0.50; r2.inputs[2].default_value = 0.64
    L.new(pt.outputs["Fac"], r2.inputs[0])
    mu = N.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; L.new(r1.outputs[0], mu.inputs[0]); L.new(r2.outputs[0], mu.inputs[1])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.014; rr.inputs[4].default_value = 0.11
    L.new(mu.outputs[0], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    return m

ALU = (0.78, 0.79, 0.80, 1.0)

# ── the desk ─────────────────────────────────────────────────────────────────
add_obj("desk", [(-2.0, -2.6, 0), (2.0, -2.6, 0), (2.0, 1.9, 0), (-2.0, 1.9, 0)], [(0, 1, 2, 3)], wood_mat(), smooth=False)
Z0 = 0.0032 if VA else 0.0                                       # variant a: everything lies on a leather desk pad

# ── the phone: a generic slab, 71.5 x 150 x 8.4 mm ──────────────────────────
PWID, PLEN, PR = 0.0715, 0.150, 0.0105
TILT, YAW = (0.0, math.radians(27.0)) if VA else (math.radians(71.0), math.radians(7.0))
phone = bpy.data.objects.new("phone", None); sc.collection.objects.link(phone)
RZ = Matrix.Rotation(YAW, 4, 'Z')
P0 = Vector((0.0, 0.0, Z0 + 0.0003))                            # the middle of the bottom edge, on the desk
phone.location = P0; phone.rotation_euler = (TILT, 0, YAW)
def child(o, off=(0, PLEN / 2, 0)):
    o.parent = phone; o.location = Vector(o.location) + Vector(off); return o
BUL = 0.0013
out = rr_outline(PWID - 2 * BUL, PLEN - 2 * BUL, PR - BUL)
alu = metal_mat("aluminium", ALU, rough=0.30, scratch=0.07, brushed=True)
child(loft("frame", out, [(-0.0002, 0.0), (0.0006, 0.0005), (0.0011, 0.0014), (0.0013, 0.0030), (0.0013, 0.0052), (0.0011, 0.0066),
                          (0.0006, 0.0075), (0.0001, 0.0079), (-0.0003, 0.0080)], alu, bottom=-0.0002, top=-0.0003))
GL = -0.0004                                                    # the glass sits just inside the frame's lip
screen_img = bpy.data.images.new("screen", TW * OUT, TH * OUT, alpha=False); screen_img.colorspace_settings.name = 'sRGB'
gx, gy = PWID / 2 - BUL + GL, PLEN / 2 - BUL + GL
child(loft("glass", out, [(GL, 0.0079), (GL, 0.00825), (GL - 0.00012, 0.00842), (GL - 0.00040, 0.00850)], screen_mat(screen_img),
           top=GL - 0.00040, uv_box=(-gx, gx, -gy, gy)))
dark = new_mat("port")[0]; dark.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.006, 0.006, 0.007, 1)
child(box("power", (0.0012, 0.0170, 0.0022), (PWID / 2 + 0.0002, 0.028, 0.0042), alu, bevel=0.0004))
child(box("vol_up", (0.0012, 0.0110, 0.0022), (-PWID / 2 - 0.0002, 0.036, 0.0042), alu, bevel=0.0004))
child(box("vol_dn", (0.0012, 0.0110, 0.0022), (-PWID / 2 - 0.0002, 0.021, 0.0042), alu, bevel=0.0004))
child(box("port", (0.0086, 0.0006, 0.0026), (0.0, -PLEN / 2 + 0.00012, 0.0041), dark, bevel=0.00028))
for k in range(5):
    for sgn in (-1, 1):
        child(box("grille", (0.0011, 0.0006, 0.0011), (sgn * (0.0125 + k * 0.0026), -PLEN / 2 + 0.00012, 0.0041), dark, bevel=0.00028))
for sgn in (-1, 1):                                             # antenna breaks: thin plastic bands across the frame
    child(box("band", (PWID + 0.0002, 0.0011, 0.0050), (0.0, sgn * 0.052, 0.0040), new_mat("band")[0]))
bpy.data.materials["band"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.42, 0.43, 0.44, 1)
bpy.data.materials["band"].node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.35
PM = Matrix.Translation(P0) @ RZ @ Matrix.Rotation(TILT, 4, 'X')
def on_screen(px, py):
    """Screen pixels (from the top left of the glass) to world."""
    return PM @ Vector((-gx + 2 * gx * px / TW, PLEN / 2 + gy - 2 * gy * py / TH, 0.0085))
GOLD_PX = (SIDE + 0.36 * INNER, CHAT_BOT - 64)                   # the last lines of the newest answer at rest
GOLD_W = on_screen(*GOLD_PX)

# ── props ────────────────────────────────────────────────────────────────────
def book(name, w, d, t, col, loc, rot):
    """A closed hardback: two boards and a spine, the page block set back from the boards on the three open sides."""
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e); e.location = loc; e.rotation_euler = (0, 0, rot)
    cv = leather_mat(name + "_cover", col); pg = bpy.data.materials.get("pages") or paper_mat("pages")
    for nm, size, x, z, mt, bv in (("b", (w, d, 0.0024), 0.0, 0.0012, cv, 0.0009), ("p", (w - 0.0055, d - 0.007, t - 0.0048), -0.00075, t / 2, pg, 0.0),
                                   ("t", (w, d, 0.0024), 0.0, t - 0.0012, cv, 0.0009), ("s", (0.0024, d, t), -w / 2, t / 2, cv, 0.0010)):
        o = box(name + "_" + nm, size, (x, 0, z), mt, bevel=bv); o.parent = e
    return e

GOLD = (1.0, 0.72, 0.29, 1.0)
lacq, QN, QL, qb = new_mat("lacquer"); qb.inputs["Base Color"].default_value = lin("#060608"); qb.inputs["Roughness"].default_value = 0.22
qb.inputs["Coat Weight"].default_value = 1.0; qb.inputs["Coat Roughness"].default_value = 0.035
goldm = metal_mat("gold", GOLD, rough=0.12, scratch=0.03)
pen = bpy.data.objects.new("pen", None); sc.collection.objects.link(pen)
def part(name, profile, mat):
    o = lathe(name, profile, mat); o.parent = pen; return o
part("barrel", [(0.000, 0.0030), (0.002, 0.0046), (0.006, 0.0052), (0.060, 0.0058), (0.064, 0.0058)], lacq)
part("ring1", [(0.064, 0.0061), (0.0655, 0.0063), (0.067, 0.0061)], goldm)
part("cap", [(0.067, 0.0064), (0.126, 0.0066), (0.132, 0.0060), (0.136, 0.0046), (0.138, 0.0028)], lacq)
part("ring2", [(0.0700, 0.0067), (0.0745, 0.0069), (0.0790, 0.0067)], goldm)
part("tail", [(-0.0015, 0.0020), (0.000, 0.0031), (0.0018, 0.0046)], goldm)
clip = box("clip", (0.046, 0.0034, 0.0011), (0.106, 0.0, 0.0077), goldm, bevel=0.0004); clip.parent = pen
clipb = box("clip_ball", (0.005, 0.0040, 0.0022), (0.085, 0.0, 0.0070), goldm, bevel=0.0009); clipb.parent = pen
def lay_pen(ring_xy, ang, z, roll=0.0):
    """Put the pen down so its gold band (0.072 m along it) is over ring_xy, pointing along ang."""
    R = Matrix.Rotation(ang, 3, 'Z')
    pen.location = Vector((ring_xy[0], ring_xy[1], z + 0.0069)) - R @ Vector((0.072, 0, 0)); pen.rotation_euler = (roll, 0, ang)

def area(name, col, energy, size, loc, target, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
def glow(name, col, strength):
    m, N, L, b = new_mat(name); em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = col; em.inputs["Strength"].default_value = strength
    L.new(em.outputs[0], N["Material Output"].inputs["Surface"]); return m
steel = metal_mat("dark_steel", (0.10, 0.09, 0.08, 1.0), rough=0.32, scratch=0.08)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co

if VA:
    # ── variant a, macro across the glass: low and close, the newest answer sharp, the rest melting away ───────────
    pad = box("pad", (0.62, 0.40, Z0), (0.03, 0.10, Z0 / 2), leather_mat("pad_leather", "#2b1a11"), bevel=0.0012)
    lb = bpy.data.materials["pad_leather"].node_tree.nodes["Principled BSDF"]; lb.inputs["Roughness"].default_value = 0.42
    lay_pen((GOLD_W.x + 0.062, GOLD_W.y + 0.012), math.radians(113), Z0, roll=math.radians(-50))
    book("book1", 0.150, 0.215, 0.030, "#1f3144", (-0.13, 0.40, 0.0), math.radians(-14))
    book("book2", 0.135, 0.200, 0.022, "#3a1d14", (-0.125, 0.405, 0.030), math.radians(-6))
    lbase = lathe("lamp_base", [(0.0, 0.070), (0.004, 0.073), (0.014, 0.070), (0.020, 0.048), (0.024, 0.014), (0.30, 0.009)], steel, seg=96, axis='Z')
    lbase.location = (0.105, 0.275, Z0)
    KEY_E = 11.0
    key = area("key", (1.0, 0.78, 0.54), KEY_E, 0.16, (-0.42, 0.14, 0.22), tuple(GOLD_W), sy=0.10)     # far enough to the side that the glass never mirrors it to the lens
    area("fill", (0.68, 0.82, 1.0), 0.6, 0.28, (0.50, -0.30, 0.75), (0.0, 0.05, 0.0), sy=0.18)
    area("pen_kick", (1.0, 0.74, 0.46), 0.35, 0.06, (0.22, -0.02, 0.07), (GOLD_W.x + 0.064, GOLD_W.y + 0.012, 0.01))
    wd.node_tree.nodes["Background"].inputs[0].default_value = (0.016, 0.015, 0.014, 1.0)
    cam.lens = 100; cam.dof.aperture_fstop = 4.0
    AIM = GOLD_W + Vector((0.016, 0.022, 0.0))
    def cam_at(f):
        ph = 2 * math.pi * (f - 1) / NF
        push = 0.5 - 0.5 * math.cos(ph)                               # 0 at frame 1, 1 at frame 151
        loc = AIM + Vector((0.070 + 0.022 * math.sin(ph), -0.300 + 0.026 * push, 0.124 - 0.008 * push))
        tgt = AIM + Vector((0.003 * math.sin(ph), 0.003 * push, 0))
        return loc, (tgt - loc).to_track_quat('-Z', 'Y').to_euler(), (GOLD_W - loc).length
    # the lamp the glass mirrors: a warm shade placed along the mirrored line of sight, far enough to be a soft streak
    c0 = cam_at(1)[0]; s0 = on_screen(TW * 0.55, 520); vin = (s0 - c0).normalized(); refl = Vector((vin.x, vin.y, -vin.z))
    shade = lathe("shade", [(0.0, 0.075), (0.11, 0.045)], glow("shade_glow", (1.0, 0.66, 0.34, 1.0), 1.8), seg=64, axis='Z')
    shade.location = s0 + refl * 1.0 - Vector((0, 0, 0.055))
else:
    # ── variant b, the screen is the light: a dim room, the phone nearly upright against two books ───────────────
    hb = math.sin(TILT)                                               # the phone's back at height z is z / tan(TILT) behind its foot
    B1, B2 = 0.036, 0.030
    back_y = lambda z: z / math.tan(TILT) + 0.0002
    book("book1", 0.150, 0.215, B1, "#6a5138", RZ @ Vector((0.018, back_y(B1) + 0.075, 0.0)), YAW + math.radians(90))
    book("book2", 0.135, 0.200, B2, "#3a1d14", RZ @ Vector((0.010, back_y(B1 + B2) + 0.0675, B1)), YAW + math.radians(90 - 4))
    # an open notebook in front of the phone: blank cream pages that take the screen's light, the pen across them
    nb = bpy.data.objects.new("notebook", None); sc.collection.objects.link(nb); nb.location = (0.085, -0.150, 0.0); nb.rotation_euler = (0, 0, math.radians(9))
    o = box("nb_cover", (0.226, 0.160, 0.0022), (0, 0, 0.0011), leather_mat("nb_leather", "#15171b"), bevel=0.0008); o.parent = nb
    pgm = paper_mat("pages")
    for sgn in (-1, 1):
        o = box("nb_page", (0.108, 0.152, 0.0050), (sgn * 0.0545, 0, 0.0047), pgm, bevel=0.0006); o.parent = nb
        o.rotation_euler = (0, sgn * math.radians(1.6), 0)
    lay_pen((0.125, -0.140), math.radians(22), 0.0075, roll=math.radians(-55))
    lbase = lathe("lamp_base", [(0.0, 0.070), (0.004, 0.073), (0.014, 0.070), (0.020, 0.048), (0.024, 0.014), (0.34, 0.009)], steel, seg=96, axis='Z')
    lbase.location = (0.40, 2.10, -0.23)
    shade = lathe("shade", [(0.0, 0.085), (0.13, 0.050)], glow("shade_glow", (1.0, 0.60, 0.26, 1.0), 3.6), seg=64, axis='Z')
    shade.location = (0.40, 2.10, 0.10)
    KEY_E = 2.6
    key = area("lamp_light", (1.0, 0.66, 0.34), KEY_E, 0.14, (0.40, 2.00, 0.16), (0.05, 0.0, 0.03))     # what the practical throws forward
    area("room", (0.62, 0.78, 1.0), 18.0, 1.4, (-1.0, -0.6, 1.3), (0.0, 0.0, 0.0), sy=1.0)
    wall = add_obj("wall", [(-3, 2.7, 0), (3, 2.7, 0), (3, 2.7, 2.5), (-3, 2.7, 2.5)], [(0, 1, 2, 3)], new_mat("wall")[0], smooth=False)
    bpy.data.materials["wall"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = lin("#4a4640")
    wm = glow("window_glow", (0.55, 0.72, 1.0, 1.0), 0.35)
    for k, x in enumerate((-0.5, 0.0)):
        box("pane%d" % k, (0.40, 0.02, 0.95), (-1.15 + x, 2.66, 0.85), wm)
    wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.011, 0.013, 1.0)
    cam.lens = 85; cam.dof.aperture_fstop = 2.8
    AIM = Vector((0.095, 0.0, 0.066))
    def cam_at(f):
        ph = 2 * math.pi * (f - 1) / NF
        push = 0.5 - 0.5 * math.cos(ph)
        loc = AIM + Vector((0.10 + 0.07 * math.sin(ph), -1.02 + 0.08 * push, 0.075 - 0.012 * push))
        tgt = AIM + Vector((0.010 * math.sin(ph), 0, 0.004 * push))
        return loc, (tgt - loc).to_track_quat('-Z', 'Y').to_euler(), (GOLD_W - loc).length

prev = None
for f in range(0, NF + 3):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy()
    co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    key.data.energy = KEY_E * (1.0 + 0.03 * math.sin(2 * math.pi * (f - 1) / NF * 2)); key.data.keyframe_insert("energy", frame=f)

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
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass

def set_screen(f):
    rgb = screen_rgb(f)
    px = np.ones((TH * OUT, TW * OUT, 4), np.float32); px[..., :3] = rgb[::-1].astype(np.float32) / 255.0
    screen_img.pixels.foreach_set(px.ravel()); screen_img.update(); screen_img.update_tag()

sample = os.path.join(TEX, "screen_frame_0001.png")                 # a reference copy of the generated picture
if not os.path.exists(sample):
    from PIL import Image
    Image.fromarray(screen_rgb(1)).save(sample)

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    set_screen(f); sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
