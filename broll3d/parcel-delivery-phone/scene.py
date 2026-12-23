"""parcel-delivery-phone, Blender Cycles still life: a kraft parcel, a phone leaning on it, a gold dot on a route.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Two things move, both pure functions of the frame number:
  - the camera, a small closed ellipse keyed on every frame as a function of ph = 2*pi*(f-1)/300;
  - the phone's screen: an image drawn with PIL for each frame (screen_rgb(f)) and pushed into one Blender image. A
    single gold dot travels an invented street route once a loop, settles on the destination, fades there while a new
    one fades in at the start.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --screen-only: write the screen images of the frames and stop.

Real-world scale (metres). The carton is a full-overlap box: its outer flap covers the top and ends at the front edge,
so the cut end of the board (two liners and a real sine-wave medium) faces the lens; reinforced paper tape runs over that
edge and down the front. Kraft fibres, washboarding, label and map are generated here with numpy/PIL. The map is a
warped, irregular invented grid: no real city. Text marks are the invented thin-stroke script of phone-assistant-chat;
the label's bars are uneven in height and spacing and encode nothing.
v2: the phone is cropped hard by the right and bottom edges; the focal plane crosses the dent and the dot.
"""
import argparse, math, os, random, time
import bpy
import numpy as np
from mathutils import Vector, Matrix
from PIL import Image, ImageDraw, ImageFilter

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--screen-only", action="store_true", help="write the screen images of the frames to --out and stop")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

# ── text marks: the invented thin-stroke script of phone-assistant-chat ──────
XH = 15; SW = XH / 5.6
def sm(x):
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)
def mixc(a, b, t): return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))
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
def marks(d, row, x0, y0, col, xh, S):
    """One line of text marks at (x0, y0 = top of the x-height), round-capped strokes, in units scaled by S."""
    k = xh / XH; sw = max(2, int(round(SW * k * S))); hw = sw / 2.0
    for cx, strokes, dot in row:
        for ln in strokes:
            pts = [((x0 + (cx + px) * k) * S, (y0 + py * k) * S) for px, py in ln]
            d.line(pts, fill=col, width=sw, joint="curve")
            for px, py in (pts[0], pts[-1]): d.ellipse([px - hw, py - hw, px + hw, py + hw], fill=col)
        if dot:
            px, py = (x0 + cx * k) * S, (y0 + xh * 0.93) * S; rd = hw * 1.15
            d.ellipse([px - rd, py - rd, px + rd, py + rd], fill=col)

# ── the screen: an invented street map, one route, one gold dot ──────────────
TW, TH, SS, OUT = 684, 1468, 4, 2                                # 10 units per mm of glass
LAND, STREET, EDGE, BLDG = (134, 126, 113), (176, 167, 151), (118, 110, 98), (126, 118, 105)
CARD = (214, 207, 192)
INK, GREY, ROUTE = (44, 42, 40), (92, 87, 79), (38, 38, 42)
GOLDC = (255, 184, 20)
def warp(u, v):
    """Street-grid coordinates (units) to the screen: rotated and gently bent, so nothing is ruler straight."""
    x = u - 30 + 26 * math.sin(v / 210.0 + 0.6) + 10 * math.sin(u / 95.0 + v / 160.0)
    y = v + 20 * math.sin(u / 170.0 + 1.1) + 8 * math.sin(v / 90.0 - u / 130.0)
    a = math.radians(-11); dx, dy = x - 342, y - 500
    return (342 + dx * math.cos(a) - dy * math.sin(a), 500 + dx * math.sin(a) + dy * math.cos(a))
GX = [-260, -150, -70, 40, 152, 186, 330, 398, 512, 590, 700, 790, 900]
GY = [-240, -130, -40, 62, 150, 214, 318, 392, 486, 560, 662, 730, 838, 930, 1010, 1120, 1210, 1330, 1450, 1560, 1700]
def seg(p, q, n=26): return [warp(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(n + 1)]
def base_map():
    S = SS; r = random.Random(41)
    im = Image.new("RGB", (TW * S, TH * S), LAND); d = ImageDraw.Draw(im)
    P = lambda pts: [(x * S, y * S) for x, y in pts]
    for i in range(len(GX) - 1):                                 # blocks: a few faint building footprints
        for j in range(len(GY) - 1):
            x0, x1, y0, y1 = GX[i] + 11, GX[i + 1] - 11, GY[j] + 11, GY[j + 1] - 11
            if r.random() < 0.62: continue                       # most blocks are left empty
            x = x0
            while x < x1 - 10:
                w = min(r.uniform(16, 40), x1 - x); y = y0
                while y < y1 - 10:
                    h = min(r.uniform(16, 38), y1 - y)
                    if r.random() < 0.40:
                        ins = r.uniform(1.5, 5); c = mixc(BLDG, LAND, r.uniform(0.0, 0.6))
                        d.polygon(P([warp(x + ins, y + ins), warp(x + w - ins, y + ins), warp(x + w - ins, y + h - ins), warp(x + ins, y + h - ins)]), fill=c)
                    y += h
                x += w
    ways = []
    for i, x in enumerate(GX):
        ways.append((seg((x, -300), (x, 1700), 120), 13 if i in (3, 8) else 7))
    for j, y in enumerate(GY):
        ways.append((seg((-300, y), (950, y), 90), 14 if j in (6, 13) else 7))
    ways.append(([warp(-200 + 9 * k, 980 - 8.2 * k) for k in range(130)], 15))
    for g, c in ((2.4, EDGE), (0.0, STREET)):
        for pts, w in ways: d.line(P(pts), fill=c, width=int((w + g) * S), joint="curve")
    return im
NODES = [(186, 204), (186, 150), (152, 150), (152, 2)]     # the route, corner by corner, on the streets
def route_pts():
    dense = []
    for a, b in zip(NODES[:-1], NODES[1:]): dense += [(a[0] + (b[0] - a[0]) * k / 60, a[1] + (b[1] - a[1]) * k / 60) for k in range(60)]
    dense.append(NODES[-1]); a = np.array(dense, float)
    step = np.r_[0, np.cumsum(np.hypot(*np.diff(a, axis=0).T))]; u = np.linspace(0, step[-1], 900)
    a = np.c_[np.interp(u, step, a[:, 0]), np.interp(u, step, a[:, 1])]
    k = 17; pad = np.r_[np.repeat(a[:1], k, 0), a, np.repeat(a[-1:], k, 0)]                      # round the corners a little
    a = np.c_[np.convolve(pad[:, 0], np.ones(2 * k + 1) / (2 * k + 1), "valid"), np.convolve(pad[:, 1], np.ones(2 * k + 1) / (2 * k + 1), "valid")]
    p = np.array([warp(x, y) for x, y in a]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    return p, s / s[-1]
RP, RS = route_pts()
def route_at(q): return float(np.interp(q, RS, RP[:, 0])), float(np.interp(q, RS, RP[:, 1]))
F_GO, TRAVEL = 262, 236                                          # leaves its start at frame 262, arrives 236 frames later (frame 198)
def dot_state(f):
    """(progress along the route, opacity, arrival ring 0..1) at frame f; periodic in NF."""
    t = (f - F_GO) % NF; x = t / TRAVEL
    if x < 1:                                                    # ease out of rest, cruise, a long soft arrival
        a, b = 0.12, 0.30; v = 1 / (1 - a / 2 - b / 2)
        q = v * x * x / (2 * a) if x < a else v * (x - a / 2) if x < 1 - b else 1 - v * (1 - x) ** 2 / (2 * b)
        return q, 1.0, 0.0
    t -= TRAVEL                                                  # 64 frames: settle 0..22, fade 22..42, the new dot 44..62
    if t < 43: return 1.0, 1 - sm((t - 22) / 20.0), sm(t / 14.0) * (1 - sm((t - 20) / 20.0))
    return 0.0, sm((t - 44) / 18.0), 0.0
_BASE = None
def screen_rgb(f):
    """The display at frame f as uint8 RGB (TH*OUT, TW*OUT, 3), top row first."""
    global _BASE
    S = SS
    if _BASE is None:
        im = base_map(); d = ImageDraw.Draw(im)
        pts = [(x * S, y * S) for x, y in RP[::12]] + [(RP[-1][0] * S, RP[-1][1] * S)]
        d.line(pts, fill=STREET, width=int(14.5 * S), joint="curve"); d.line(pts, fill=ROUTE, width=int(7.5 * S), joint="curve")
        ex, ey = RP[0]; d.ellipse([(ex - 9) * S, (ey - 9) * S, (ex + 9) * S, (ey + 9) * S], fill=ROUTE); d.ellipse([(ex - 4) * S, (ey - 4) * S, (ex + 4) * S, (ey + 4) * S], fill=CARD)
        # a sheet at the bottom, out of frame
        d.rounded_rectangle([0, 1090 * S, TW * S, TH * S], radius=36 * S, fill=CARD)
        for i in range(4): marks(d, greek(60 + i, 9, 560)[0], 60, 1140 + i * 50, INK if i == 0 else GREY, 15, S)
        for i in range(4): d.rectangle([(560 + i * 7) * S, (58 - 4 - i * 3) * S, (564 + i * 7) * S, 58 * S], fill=INK)
        d.rounded_rectangle([598 * S, 45 * S, 630 * S, 60 * S], radius=4.5 * S, outline=INK, width=int(1.6 * S)); d.rectangle([601 * S, 48 * S, 620 * S, 57 * S], fill=INK)
        _BASE = im
    im = _BASE.copy()
    q, op, ring = dot_state(f); x, y = route_at(q); ex, ey = route_at(1.0)
    box_ = lambda cx, cy, r: [(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S]
    d = ImageDraw.Draw(im)
    d.ellipse(box_(ex, ey, 17), fill=CARD); d.ellipse(box_(ex, ey, 13.5), fill=ROUTE); d.ellipse(box_(ex, ey, 7), fill=CARD)        # the destination: a dark ring
    if op > 0.003:
        x0, y0 = int((x - 60) * S), int((y - 60) * S); n = 120 * S                                   # only the patch round the dot
        patch = im.crop((x0, y0, x0 + n, y0 + n)); over = patch.copy()
        c = n / 2 + ((x - 60) * S - x0); cy_ = n / 2 + ((y - 60) * S - y0); e = lambda r, oy=0.0: [c - r * S, cy_ - r * S + oy * S, c + r * S, cy_ + r * S + oy * S]
        halo = Image.new("L", (n, n), 0); ImageDraw.Draw(halo).ellipse(e(34 + 9 * ring), fill=int(110 + 40 * ring))
        over.paste(GOLDC, (0, 0), halo.filter(ImageFilter.GaussianBlur(2.0 * S)))
        shd = Image.new("L", (n, n), 0); ImageDraw.Draw(shd).ellipse(e(22.5, 3), fill=120)
        over.paste((40, 34, 24), (0, 0), shd.filter(ImageFilter.GaussianBlur(3 * S)))
        do = ImageDraw.Draw(over); do.ellipse(e(22.5), fill=(247, 243, 232)); do.ellipse(e(19), fill=GOLDC)
        im.paste(Image.blend(patch, over, op), (x0, y0))
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([18 * S, 18 * S, (TW - 18) * S, (TH - 18) * S], radius=64 * S, fill=255)
    im = Image.composite(im, Image.new("RGB", im.size, (0, 0, 0)), mask)
    return np.asarray(im.resize((TW * OUT, TH * OUT), Image.LANCZOS))

if A.screen_only:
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

# ── generated textures: kraft board, paper tape, the label ───────────────────
def strokes(w, h, n, rng, lmin, lmax, wmax, lo, hi):
    """n short, slightly curved fibres on a mid-grey field (float, 0.5 = none)."""
    im = Image.new("L", (w, h), 128); d = ImageDraw.Draw(im)
    x, y, a = rng.uniform(0, w, n), rng.uniform(0, h, n), rng.normal(0, 0.9, n)
    ln, cv, wd, g = rng.uniform(lmin, lmax, n), rng.normal(0, 0.5, n), rng.randint(1, wmax + 1, n), rng.uniform(lo, hi, n)
    for i in range(n):
        ca, sa = math.cos(a[i]), math.sin(a[i]); cb, sb = math.cos(a[i] + cv[i]), math.sin(a[i] + cv[i]); q = ln[i] / 2
        d.line([(x[i], y[i]), (x[i] + ca * q, y[i] + sa * q), (x[i] + ca * q + cb * q, y[i] + sa * q + sb * q)], fill=int(g[i]), width=int(wd[i]))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255.0
def clouds(w, h, cell, rng):
    s = rng.rand(int(h / cell) + 4, int(w / cell) + 4).astype(np.float32)
    im = Image.fromarray((s * 255).astype(np.uint8)).resize((w + int(3 * cell), h + int(3 * cell)), Image.BICUBIC)
    return np.asarray(im, np.float32)[:h, :w] / 255.0
def save_pair(name, col, hgt):
    cp, hp = os.path.join(TEX, name + "_col.png"), os.path.join(TEX, name + "_hgt.png")
    Image.fromarray(np.clip(col * 255, 0, 255).astype(np.uint8)).save(cp); Image.fromarray(np.clip(hgt * 255, 0, 255).astype(np.uint8)).save(hp)
    return cp, hp
def kraft(name, wmm, hmm, ppm, seed, base, flutes=True, fibre=1.0, spec=1.0):
    """Unbleached kraft liner: long fibres light and dark, cloudy formation, dark specks, faint flute washboarding."""
    w, h = int(wmm * ppm), int(hmm * ppm); rng = np.random.RandomState(seed); area_ = wmm * hmm
    fl = strokes(w, h, int(area_ * 2.6), rng, 0.8 * ppm, 3.4 * ppm, 2, 100, 160)
    fd = strokes(w, h, int(area_ * 0.16), rng, 0.6 * ppm, 2.6 * ppm, 2, 40, 90)
    big, mid = clouds(w, h, 34 * ppm, rng), clouds(w, h, 2.2 * ppm, rng); fine = rng.normal(0, 1, (h, w)).astype(np.float32)
    lum = 1 + fibre * (0.42 * (fl - 0.502) + 0.30 * np.minimum(0, fd - 0.49)) + 0.10 * (big - 0.5) + 0.09 * (mid - 0.5) + 0.012 * fine
    sp = Image.new("L", (w, h), 0); d = ImageDraw.Draw(sp)
    for _ in range(int(area_ * 0.02 * spec)):
        x, y, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0.05, 0.16) * ppm; d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=int(rng.uniform(60, 170)))
    lum *= 1 - 0.55 * np.asarray(sp.filter(ImageFilter.GaussianBlur(0.6)), np.float32) / 255
    hgt = 0.5 + 0.55 * (fl - 0.502) + 0.10 * (mid - 0.5) + 0.02 * fine
    if flutes:
        x = np.arange(w) / ppm; wb = (0.5 + 0.5 * np.cos(2 * math.pi * x / FLUTE_MM))[None, :] * (0.45 + 0.9 * clouds(w, h, 22 * ppm, rng))
        lum *= 1 - 0.030 * wb; hgt += 0.16 * wb - 0.08
    col = np.stack([base[k] / 255.0 * lum ** e for k, e in enumerate((0.92, 1.0, 1.12))], -1)
    return save_pair(name, col, hgt)
FLUTE_MM = 6.6
kraft_p = kraft("kraft", 270, 210, 10, 5, (178, 143, 103), fibre=1.7, spec=1.3)
tape_p = kraft("tape", 50, 260, 12, 8, (186, 153, 111), flutes=False, fibre=1.5, spec=0.8)
edge_p = kraft("edge", 270, 8, 12, 9, (172, 139, 102), flutes=False, fibre=1.6)
LBL_W, LBL_H = 100, 70
def label_image():
    """A thermal label, 10 units per mm: greeked address rows, rules, a pattern of bars that encodes nothing."""
    S = 2; r = random.Random(77); w, h = LBL_W * 10, LBL_H * 10
    im = Image.new("RGB", (w * S, h * S), (232, 230, 223)); d = ImageDraw.Draw(im); K, G = (48, 47, 49), (96, 94, 95)
    R = lambda a, b, c, e, f: d.rectangle([a * S, b * S, c * S, e * S], fill=f)
    marks(d, greek(31, 3, 300)[0], 40, 44, G, 13, S); marks(d, greek(32, 4, 400)[0], 40, 72, G, 13, S)
    marks(d, greek(33, 2, 300)[0], 640, 56, K, 17, S)
    R(30, 116, w - 30, 119, K)
    x = 60.0                                                    # bars: random widths, ragged tops and bottoms, gaps, some leaning: no symbology
    while x < w - 80:
        bw = r.choice([3, 4, 6, 8, 11]); a, b = 146 + r.uniform(0, 26), 300 - r.uniform(0, 26)
        d.polygon([(x * S, a * S), ((x + bw) * S, (a + 3) * S), ((x + bw + 1.5) * S, b * S), ((x + 1.5) * S, (b - 3) * S)], fill=K)
        x += bw + r.choice([4, 5.5, 7, 9, 15])
    marks(d, greek(40, 7, 700)[0], 150, 322, G, 13, S); R(30, 352, w - 30, 355, K)
    for k, n in enumerate((5, 5, 4)): marks(d, greek(34 + k, n, 480)[0], 60, 392 + 46 * k, K, 16, S)
    R(620, 355, 623, 560, K)
    for k in range(3): marks(d, greek(37 + k, 3, 280)[0], 652, 390 + 34 * k, G, 13, S)
    R(30, 560, w - 30, 563, K); marks(d, greek(41, 9, 800)[0], 40, 600, G, 12, S); marks(d, greek(42, 9, 800)[0], 40, 636, G, 12, S)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(0.8)), np.float32); rs = np.random.RandomState(3)
    a = a + (a < 120) * rs.normal(0, 9, a.shape[:2])[..., None] + rs.normal(0, 1.5, a.shape[:2])[..., None]       # thermal print is slightly uneven
    p = os.path.join(TEX, "label.png"); Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(p); return p
label_p = label_image()

def board_mat(name, paths, rough=0.78, spec=0.25, bump=0.00016, sheen=0.0, threads=False):
    m, N, L, b = new_mat(name)
    def img(p, data=False):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p); t.extension = 'REPEAT'
        if data: t.image.colorspace_settings.name = 'Non-Color'
        return t
    c, h = img(paths[0]), img(paths[1], True); L.new(c.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = spec
    hh = h.outputs[0]
    if threads:                                                 # the reinforcing yarns of gummed tape, a flat diamond, felt through the paper
        tc = N.new("ShaderNodeTexCoord"); xyz = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["UV"], xyz.inputs[0]); prev_ = hh
        for sgn in (-1, 1):
            e1 = N.new("ShaderNodeMath"); e1.operation = 'MULTIPLY'; e1.inputs[1].default_value = 0.050 * sgn / 0.0125; L.new(xyz.outputs["X"], e1.inputs[0])
            e2 = N.new("ShaderNodeMath"); e2.operation = 'MULTIPLY'; e2.inputs[1].default_value = 0.260 / 0.034; L.new(xyz.outputs["Y"], e2.inputs[0])
            e3 = N.new("ShaderNodeMath"); e3.operation = 'ADD'; L.new(e1.outputs[0], e3.inputs[0]); L.new(e2.outputs[0], e3.inputs[1])
            pp = N.new("ShaderNodeMath"); pp.operation = 'PINGPONG'; pp.inputs[1].default_value = 0.5; L.new(e3.outputs[0], pp.inputs[0])
            mr = N.new("ShaderNodeMapRange"); mr.interpolation_type = 'SMOOTHSTEP'; mr.inputs[1].default_value = 0.0; mr.inputs[2].default_value = 0.045
            mr.inputs[3].default_value = 0.16; mr.inputs[4].default_value = 0.0; L.new(pp.outputs[0], mr.inputs[0])
            ad = N.new("ShaderNodeMath"); ad.operation = 'ADD'; L.new(prev_, ad.inputs[0]); L.new(mr.outputs[0], ad.inputs[1]); prev_ = ad.outputs[0]
        hh = prev_
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 1.0; bp.inputs["Distance"].default_value = bump
    L.new(hh, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

# ── the parcel: x along the front, y away from the lens, the front face at y = 0 ──────────────────────────────
BX0, BX1, BD, BH = -0.088, 0.142, 0.180, 0.151                   # 230 x 180 x 151 mm
T_BOARD, FL = 0.0032, FLUTE_MM / 1000.0
CORNER = Vector((BX0, 0.0, BH))
def crush(p):
    """The knocked corner: the front left top corner is pushed in and down, with a few soft creases round it."""
    p = Vector(p); k_ = Vector((p.x - 0.026, 1.3 * p.y, p.z - BH)).length / 0.021                 # a second, smaller knock on the top edge
    if k_ < 1:
        f_ = (1 - k_ * k_) ** 2; p = p + Vector((0.0, 0.0016, -0.0030)) * f_ + Vector((0, -0.0007, 0.0)) * f_ * math.sin(11 * k_ + 160 * (p.x - 0.026))
    q = (p - CORNER); r_ = q.length / 0.036
    if r_ >= 1: return p
    f_ = (1 - r_ * r_) ** 2; cr = math.sin(17 * r_ + 2.2 * math.atan2(q.z, q.x + 1e-6)) * 0.0011 * f_ * min(1.0, r_ * 3)
    return Vector(p) + Vector((0.0052, 0.0062, -0.0085)) * f_ + Vector((0.4, -0.8, 0.45)) * cr
def bow(x, z):
    """Panels are never flat: a slow bulge of a millimetre."""
    return -0.0011 * math.sin(math.pi * (x - BX0) / (BX1 - BX0)) * math.sin(math.pi * z / BH) + 0.0002 * math.sin(41 * x + 3) * math.sin(57 * z)
def grid(name, nu, nv, fn, mat, close_u=False):
    """A surface fn(u, v) -> (point, uv) sampled on a grid."""
    vs, uv, fc = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            p, t = fn(i / nu, j / nv); vs.append(tuple(p)); uv.append(t)
    for j in range(nv):
        for i in range(nu): a = j * (nu + 1) + i; fc.append((a, a + 1, a + nu + 2, a + nu + 1))
    return add_obj(name, vs, fc, mat, uvs=uv)
kraft_m = board_mat("kraft", kraft_p); edge_m = board_mat("kraft_edge", edge_p, rough=0.9, spec=0.1, bump=0.00025)
RV, RT = 0.0028, 0.0022                                          # the scored folds: vertical corners, the top edge
per = [(BD - RV, 'L'), (math.pi / 2 * RV, 'c1'), (BX1 - BX0 - 2 * RV, 'F'), (math.pi / 2 * RV, 'c2'), (BD - RV, 'R')]; PT = sum(p[0] for p in per)
def wall_pt(s, inset):
    """Horizontal outline of the carton: left side, front, right side; s is arc length; inset pulls in at the top fold."""
    L1, C, F = per[0][0], per[1][0], per[2][0]; r = RV
    if s < L1: return BX0 + inset, BD - s, (1, 0)
    s -= L1
    if s < C: a = s / r; return BX0 + r - (r - inset) * math.cos(a), r - (r - inset) * math.sin(a), None
    s -= C
    if s < F: return BX0 + r + s, inset, None
    s -= F
    if s < C: a = s / r; return BX1 - r + (r - inset) * math.sin(a), r - (r - inset) * math.cos(a), None
    s -= C; return BX1 - inset, r + s, None
def body(u, v):
    s = u * PT; tot = BH - RT + math.pi / 2 * RT; t = v * tot
    if t < BH - RT: z, ins = t, 0.0
    else: a = (t - (BH - RT)) / RT; z = BH - RT + RT * math.sin(a); ins = RT * (1 - math.cos(a))
    x, y, _ = wall_pt(s, ins); uu = s - per[0][0] - per[1][0]
    if BX0 + 0.001 < x < BX1 - 0.001 and y < 0.01: y += bow(x, z)
    return crush((x, y, z)), ((uu + 0.0) / 0.270 + 0.02, t / 0.210)
grid("carton", 700, 190, body, kraft_m)
grid("carton_top", 90, 60, lambda u, v: (crush((BX0 + RT + u * (BX1 - BX0 - 2 * RT), RT + v * (BD - 2 * RT), BH - 0.0002)), (u, v)), kraft_m)
TX0, TX1 = -0.0600, -0.0120                                       # the tape's edges, 48 mm
def lift(x, y):
    """The flap's gap above the box: pinned under the tape, breathing up to 2 mm away from it, hinged at the back."""
    d_ = max(0.0, TX0 - x, x - TX1); return 0.0004 + (0.0021 * sm(d_ / 0.075) + 0.0003 * math.sin(60 * x)) * max(0.0, 1 - y / BD) ** 1.3
rz = np.random.RandomState(12); _nz = [rz.normal(0, 1, 600) for _ in range(6)]
def nz(k, x, per_mm):
    a = (x - BX0) * 1000 * per_mm; i = int(math.floor(a)); f_ = a - i; f_ = f_ * f_ * (3 - 2 * f_); g = _nz[k]; return g[i % 600] * (1 - f_) + g[(i + 1) % 600] * f_
def squash(x):
    """Where the cut edge took a knock: the board is a little thinner there."""
    return 1 - 0.30 * math.exp(-((x - 0.027) / 0.007) ** 2) - 0.12 * math.exp(-((x - 0.083) / 0.008) ** 2) + 0.03 * nz(0, x, 0.12)
def flap_z(x, y, h):                                             # h: 0 underside .. 1 top
    k = squash(x); k = k + (1 - k) * min(1.0, y / 0.012); return BH + lift(x, y) + T_BOARD * k * h
FY = 0.0016                                                      # the cut end sits 1.6 mm behind the face
def cut_y(x, layer): return FY + 0.00016 * nz(1 + layer, x, 1.7) + 0.0002 * nz(4, x, 0.25)
LT = 0.00036 / T_BOARD                                          # liner thickness as a fraction of the board
NX = 1100
def flap_layer(name, h0, h1, layer, mat_face):
    fx = lambda u: BX0 + 0.0006 + u * (BX1 - BX0 - 0.0012)
    dy = lambda v, x: cut_y(x, layer) + (BD - 0.002) * v ** 2.2
    grid(name + "_top", NX, 40, lambda u, v: (crush((fx(u), dy(v, fx(u)), flap_z(fx(u), dy(v, fx(u)), h1))), (u * 0.96 + 0.01, 0.35 + dy(v, fx(u)) / 0.210)), mat_face)
    grid(name + "_bot", NX, 40, lambda u, v: (crush((fx(u), dy(v, fx(u)), flap_z(fx(u), dy(v, fx(u)), h0))), (u * 0.96 + 0.01, dy(v, fx(u)) / 0.210)), mat_face)
    grid(name + "_cut", NX, 2, lambda u, v: (crush((fx(u), dy(0, fx(u)), flap_z(fx(u), 0, h0 + (h1 - h0) * v))), (u, 0.2 + v * 0.05)), edge_m)
    for sx, uq in (("l", 0.0), ("r", 1.0)):
        grid(name + "_side" + sx, 60, 1, lambda u, v, q=uq: (crush((fx(q), dy(u, fx(q)), flap_z(fx(q), dy(u, fx(q)), h0 + (h1 - h0) * v))), (u, 0.4 + v * 0.05)), edge_m)
flap_layer("liner_out", 1 - LT, 1.0, 0, kraft_m); flap_layer("liner_in", 0.0, LT, 1, kraft_m)
def medium(u, v):
    """The fluting: a sine web between the liners, its cut end facing the lens; phase and height wander a little."""
    x = BX0 + 0.0006 + u * (BX1 - BX0 - 0.0012); y = cut_y(x, 2) + 0.00012 + 0.045 * v
    s_ = math.sin(2 * math.pi * x / FL + 0.22 * nz(5, x, 0.10)); s_ = math.copysign(abs(s_) ** 0.82, s_)
    return crush((x, y, flap_z(x, y, 0.5 + s_ * (0.5 - LT * 1.35)))), (u, v * 0.9)
o = grid("medium", 2400, 3, medium, edge_m); sd = o.modifiers.new("t", 'SOLIDIFY'); sd.thickness = 0.00030; sd.offset = 0.0

# ── the tape: over the flap's end and down the front, its end torn on a serrated blade ──────────────────────────
tape_m = board_mat("tape", tape_p, rough=0.42, spec=0.45, bump=0.00007, threads=True)
def tape(u, v):
    x = TX0 + u * (TX1 - TX0); x += 0.00015 * nz(2, x, 0.3)
    zt = flap_z(x, 0.0, 1.0) + 0.00012
    zend = 0.1220 + 0.0024 * u + 0.0011 * abs(((u * 48 / 3.1) % 1.0) * 2 - 1) + 0.0003 * nz(3, x + v * 0.0, 1.1)
    path = [(0.150, zt), (0.030, zt), (FY + 0.0012, zt), (FY + 0.0002, zt - 0.0002), (FY - 0.0007, zt - 0.0011), (0.0004, BH - 0.0016), (-0.0002, BH - 0.0042), (-0.0002, BH - 0.010), (-0.0002, zend)]
    ln = [0.0]
    for a, b in zip(path[:-1], path[1:]): ln.append(ln[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    vv = v * 0.30 / 0.35 if v < 0.35 else 0.30 + (v - 0.35) * 0.70 / 0.65        # denser samples at the fold
    t = np.interp(vv, [0, 0.30, 0.62, 1.0], [0.0, 0.140, 0.160, ln[-1]])
    y = float(np.interp(t, ln, [p[0] for p in path])); z = float(np.interp(t, ln, [p[1] for p in path]))
    if y > 0.004: z = flap_z(x, y, 1.0) + 0.00012
    if y < 0.0006 and z < BH - 0.004: y += bow(x, z) - 0.00012 - 0.00025 * max(0.0, math.sin(170 * x + 260 * z)) * max(0.0, math.sin(90 * z - 70 * x)) - (0.0008 * max(0, u - 0.86) / 0.14 * sm((0.1355 - z) / 0.014))
    return crush((x, y, z)), (u, t / 0.260)
o = grid("tape", 200, 260, tape, tape_m); sd = o.modifiers.new("t", 'SOLIDIFY'); sd.thickness = 0.00016; sd.offset = 0.0

# ── the label, on the front beside the tape's end; one corner has let go ─────────────────────────────────────
lm, LN_, LL, lb_ = new_mat("label"); lt_ = LN_.new("ShaderNodeTexImage"); lt_.image = bpy.data.images.load(label_p); lt_.extension = 'EXTEND'; lt_.interpolation = 'Cubic'
LL.new(lt_.outputs[0], lb_.inputs["Base Color"]); lb_.inputs["Roughness"].default_value = 0.42; lb_.inputs["Specular IOR Level"].default_value = 0.35
LX, LZ, LROT = -0.0770, 0.0648, math.radians(1.6)
def label(u, v):
    a, c = u * 0.078, v * 0.0546; x = LX + a * math.cos(LROT) - c * math.sin(LROT); z = LZ + a * math.sin(LROT) + c * math.cos(LROT)
    k = max(0.0, (1 - u) * 1.0 + v - 1.80) / 0.20
    y = bow(x, z) - 0.00022 - 0.0042 * k * k - 0.00022 * max(0.0, math.sin(95 * x - 130 * z + 1)) * max(0.0, math.sin(210 * z + 40 * x)) + 0.00004 * math.cos(2 * math.pi * x / FL)
    return crush((x, y, z)), (u, v)
o = grid("label", 160, 110, label, lm); sd = o.modifiers.new("t", 'SOLIDIFY'); sd.thickness = 0.00012; sd.offset = 0.0

# ── the desk and the phone ───────────────────────────────────────────────────
add_obj("desk", [(-2.4, -1.4, 0), (2.4, -1.4, 0), (2.4, 1.15, 0), (-2.4, 1.15, 0)], [(0, 1, 2, 3)], wood_mat(), smooth=False)
def screen_mat(img):
    """An emissive panel under glass: the picture emits, the surface is a clean gloss with a few faint wipe smears."""
    m, N, L, b = new_mat("screen"); tc = N.new("ShaderNodeTexCoord")
    t = N.new("ShaderNodeTexImage"); t.image = img; t.extension = 'EXTEND'; t.interpolation = 'Cubic'
    b.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1.0); b.inputs["IOR"].default_value = 1.52
    L.new(t.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = SCREEN_E
    mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, math.radians(32)); mp.inputs["Scale"].default_value = (13.0, 160.0, 1.0)
    L.new(tc.outputs["Object"], mp.inputs[0])
    st = N.new("ShaderNodeTexNoise"); st.inputs["Scale"].default_value = 1.0; st.inputs["Detail"].default_value = 2.0; L.new(mp.outputs[0], st.inputs["Vector"])
    r1 = N.new("ShaderNodeMapRange"); r1.interpolation_type = 'SMOOTHSTEP'; r1.inputs[1].default_value = 0.50; r1.inputs[2].default_value = 0.72; L.new(st.outputs["Fac"], r1.inputs[0])
    pt = N.new("ShaderNodeTexNoise"); pt.inputs["Scale"].default_value = 17.0; pt.inputs["Detail"].default_value = 1.0; L.new(tc.outputs["Object"], pt.inputs["Vector"])
    r2 = N.new("ShaderNodeMapRange"); r2.interpolation_type = 'SMOOTHSTEP'; r2.inputs[1].default_value = 0.46; r2.inputs[2].default_value = 0.62; L.new(pt.outputs["Fac"], r2.inputs[0])
    mu = N.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; L.new(r1.outputs[0], mu.inputs[0]); L.new(r2.outputs[0], mu.inputs[1])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.016; rr.inputs[4].default_value = 0.16; L.new(mu.outputs[0], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    return m
SCREEN_E, MIRROR_E = 0.62, 4.6
PWID, PLEN, PR = 0.0715, 0.150, 0.0105
TILT, YAW = math.radians(53.0), math.radians(-4.0)
PX = 0.0705                                                      # the phone's middle, along the front of the box
LEDGE = 0.0145                                                   # it stands on a flat mailer, below the frame
box("mailer", (0.20, 0.13, LEDGE), (0.085, -0.068, LEDGE / 2), kraft_m, bevel=0.002)
P0 = Vector((PX, -PLEN * math.cos(TILT) - 0.5 * PWID * abs(math.sin(YAW)) - 0.0012, LEDGE + 0.0004))      # its top edge rests on the board
phone = bpy.data.objects.new("phone", None); sc.collection.objects.link(phone)
phone.rotation_mode = 'QUATERNION'; PR_M = Matrix.Rotation(YAW, 4, 'Z') @ Matrix.Rotation(TILT, 4, 'X'); PM = Matrix.Translation(P0) @ PR_M
phone.location = P0; phone.rotation_quaternion = PR_M.to_quaternion()
def child(o, off=(0, PLEN / 2, 0)): o.parent = phone; o.location = Vector(o.location) + Vector(off); return o
BUL = 0.0013; GL = -0.0004
outl = rr_outline(PWID - 2 * BUL, PLEN - 2 * BUL, PR - BUL)
alu = metal_mat("aluminium", (0.40, 0.405, 0.415, 1.0), rough=0.38, scratch=0.07, brushed=True)
child(loft("frame", outl, [(-0.0002, 0.0), (0.0006, 0.0005), (0.0011, 0.0014), (0.0013, 0.0030), (0.0013, 0.0052), (0.0011, 0.0066),
                          (0.0006, 0.0075), (0.0001, 0.0079), (-0.0003, 0.0080)], alu, bottom=-0.0002, top=-0.0003))
screen_img = bpy.data.images.new("screen", TW * OUT, TH * OUT, alpha=False); screen_img.colorspace_settings.name = 'sRGB'
gx, gy = PWID / 2 - BUL + GL, PLEN / 2 - BUL + GL
child(loft("glass", outl, [(GL, 0.0079), (GL, 0.00825), (GL - 0.00012, 0.00842), (GL - 0.00040, 0.00850)], screen_mat(screen_img),
           top=GL - 0.00040, uv_box=(-gx, gx, -gy, gy)))
child(box("power", (0.0012, 0.0170, 0.0022), (PWID / 2 + 0.0002, 0.028, 0.0042), alu, bevel=0.0004))
child(box("vol_up", (0.0012, 0.0110, 0.0022), (-PWID / 2 - 0.0002, 0.036, 0.0042), alu, bevel=0.0004))
child(box("vol_dn", (0.0012, 0.0110, 0.0022), (-PWID / 2 - 0.0002, 0.021, 0.0042), alu, bevel=0.0004))
def on_screen(px, py): return PM @ Vector((-gx + 2 * gx * px / TW, PLEN / 2 + gy - 2 * gy * py / TH, 0.0085))

# ── light and the room behind ────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
def glow(name, col, strength):
    m, N, L, b = new_mat(name); em = N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = col; em.inputs["Strength"].default_value = strength
    L.new(em.outputs[0], N["Material Output"].inputs["Surface"]); return m
DOT_W = on_screen(135, 190)                                      # the middle of the route: the focal plane
KEY_E = 15.0
key = area("key", (1.0, 0.84, 0.64), KEY_E, 0.035, (-0.58, -0.34, 0.47), (0.0, 0.0, 0.13), sy=0.035)       # low sun through a window, raking the front from the left
area("fill", (0.70, 0.83, 1.0), 2.3, 0.6, (0.05, -0.70, 1.05), (0.0, 0.0, 0.10), sy=0.4)
gob = new_mat("gobo")[0]; gob.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1)
K0, K1 = Vector((-0.58, -0.34, 0.47)), Vector((0.0, 0.0, 0.13)); kd = (K1 - K0).normalized(); kx = kd.cross(Vector((0, 0, 1))).normalized(); ku = kx.cross(kd)
def card(name, x0, x1, y0, y1, lean, t=0.80):
    """A dark card between the key and the parcel, in the light's own plane (metres from the beam's middle): the window frame."""
    c = K0.lerp(K1, t); f_ = lambda x, y: tuple(c + kx * (x + lean * y) + ku * y)
    o = add_obj(name, [f_(x0, y0), f_(x1, y0), f_(x1, y1), f_(x0, y1)], [(0, 1, 2, 3)], gob, smooth=False); o.visible_camera = False; o.visible_glossy = False; return o
card("sill", -0.4, 0.4, -0.5, -0.0190, 0.10); card("jamb", -0.4, -0.036, -0.4, 0.4, 0.45); card("mullion", 0.058, 0.074, -0.4, 0.4, 0.45)
area("rim", (1.0, 0.82, 0.62), 2.0, 0.30, (0.10, 0.62, 0.52), (0.0, 0.05, 0.15), sy=0.2)
wall = add_obj("wall", [(-4, 2.4, -1), (4, 2.4, -1), (4, 2.4, 3), (-4, 2.4, 3)], [(0, 1, 2, 3)], new_mat("wall")[0], smooth=False)
bpy.data.materials["wall"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = lin("#8a7a66")
area("wall_wash", (1.0, 0.78, 0.55), 14.0, 0.8, (1.6, 1.3, 1.5), (2.2, 2.4, 0.2))
wg = glow("window_glow", (0.86, 0.92, 1.0, 1.0), 0.55)        # a far window: small panes between dark bars
for i in range(3):
    for k in range(3): box("pane", (0.15, 0.02, 0.21), (1.30 + 0.175 * i, 2.34, 0.02 + 0.235 * k), wg)
lampg = glow("lamp_glow", (1.0, 0.58, 0.26, 1.0), 1.3)
sh_ = lathe("shade", [(0.0, 0.085), (0.12, 0.055)], lampg, seg=48, axis='Z'); sh_.location = (2.28, 2.1, 0.02)
pot = lathe("pot", [(0.0, 0.050), (0.10, 0.064), (0.105, 0.066)], new_mat("pot")[0], seg=64, axis='Z'); pot.location = (0.95, 0.95, 0.0)
bpy.data.materials["pot"].node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = lin("#5b6468")
lf = new_mat("leaf")[0]; lf.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = lin("#3f4a30"); lf.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.45
rl = random.Random(4)
for k in range(26):                                              # a plain house plant, only ever a soft shape
    a, tl, ln_, wd_ = rl.uniform(0, 6.283), rl.uniform(0.35, 1.25), rl.uniform(0.12, 0.24), rl.uniform(0.018, 0.034)
    def leaf(u, v, a=a, tl=tl, ln_=ln_, wd_=wd_):
        s_ = v * ln_; ang = tl - 1.1 * v; r_ = s_ * math.cos(ang); z = 0.10 + s_ * math.sin(tl) * (1 - 0.25 * v); w_ = wd_ * math.sin(math.pi * min(1, v * 0.94 + 0.05)) * (u * 2 - 1)
        return (0.95 + r_ * math.cos(a) - w_ * math.sin(a), 0.95 + r_ * math.sin(a) + w_ * math.cos(a), z), (u, v)
    grid("leaf", 4, 12, leaf, lf)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.050, 0.046, 0.042, 1.0)

# ── camera: a closed ellipse, keyed on every frame ───────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
cam.lens = 90; cam.dof.aperture_fstop = 3.2; cam.clip_start = 0.02
AIM = Vector((0.0155, 0.0, 0.1315)); AZ, EL, DIST = math.radians(-38), math.radians(8.5), 0.300
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)                  # 0 at frame 1, 1 at frame 151
    az, el, di = AZ + math.radians(2.4) * math.sin(ph), EL - math.radians(1.0) * push, DIST - 0.030 * push
    loc = AIM + di * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    rot = (AIM + Vector((0.002 * math.sin(ph), 0, 0.001 * push)) - loc).to_track_quat('-Z', 'Y')
    return loc, rot.to_euler(), (DOT_W - loc).dot(rot @ Vector((0, 0, -1))) - 0.0020          # focus distance along the lens axis
# what the glass mirrors: a tall window on the far side of the room, placed along the mirrored line of sight
c0 = cam_at(1)[0]; s0 = on_screen(440, 120); vin = (s0 - c0).normalized(); nrm = (PR_M.to_3x3() @ Vector((0, 0, 1))).normalized()
refl = vin - 2 * vin.dot(nrm) * nrm; wc = s0 + refl * 0.045; rx = refl.cross(Vector((0, 0, 1))).normalized(); ru = rx.cross(refl)
mg = glow("mirror_window", (1.0, 0.94, 0.86, 1.0), MIRROR_E)
for x0, x1 in ((-0.0115, -0.0010), (0.0010, 0.0115)):
    f_ = lambda x, y: tuple(wc + rx * (x + 0.45 * y) + ru * y)
    o = add_obj("mirror_pane", [f_(x0, -0.014), f_(x1, -0.014), f_(x1, 0.022), f_(x0, 0.022)], [(0, 1, 2, 3)], mg, smooth=False)
    o.visible_camera = o.visible_diffuse = o.visible_shadow = False
prev = None
for f in range(0, NF + 3):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy()
    co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)

if os.environ.get("DBG"):                                       # where the glass shows the mirrored window, in screen units
    Mi = PM.inverted()
    for f in (1, 76, 135, 151, 226):
        c_ = cam_at(f)[0]; cm = c_ - 2 * (c_ - on_screen(0, 0)).dot(nrm) * nrm
        for ob in [o for o in sc.collection.objects if o.name.startswith("mirror_pane")]:
            out_ = []
            for v in ob.data.vertices:
                d_ = v.co - cm; t_ = (on_screen(0, 0) - cm).dot(nrm) / d_.dot(nrm); l_ = Mi @ (cm + d_ * t_)
                out_.append((int((l_.x + gx) / (2 * gx) * TW), int((PLEN / 2 + gy - l_.y) / (2 * gy) * TH)))
            print("line MIR", f, ob.name, out_)
# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 8.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.04; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 6; cy.transparent_max_bounces = 4
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False      # a handful of lamps: the tree cost a quarter of the time
cy.seed = A.seed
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

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    set_screen(f); sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
