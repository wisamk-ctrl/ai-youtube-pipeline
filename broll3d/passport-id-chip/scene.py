"""passport-id-chip (v2), Blender Cycles macro: an identity card lying on a passport booklet, its gold contact chip sharp.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Nothing in the scene moves but the camera and its focus: both
are functions of ph = 2*pi*(f-1)/300, keyed on every frame, so motion blur is real and frame 301 equals frame 1. The
camera runs a small closed arc around the chip (a lateral drift with a push-in), the focus slides a few millimetres
across the chip. The drift makes the lamp's glint travel over the gold contacts and the hologram patch change colour.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale (metres): a closed passport booklet (125 x 88 x 5 mm: navy leatherette with a pebbled grain, a
double gold foil border, three small lozenges as its only device, a hinge crease along the spine, a gilt page block;
no crest, no words) lies on the lacquered walnut desk of contract-seal-desk, its spine to the left and its short
edge toward the camera. An ID-1 card (85.6 x 54 x 0.76 mm, polycarbonate) lies on the cover and overhangs toward
the camera. The chip is real geometry: a 12.6 x 11.4 mm module of gold contact pads around a centre pad, separated
by etched grooves, embossed as a height field. Super 35 sensor, 50 mm, f/5.6, focused on the chip. No pen (v1 had
it cut by the frame's corner).
Light as in the approved contract clip: one warm key (a desk lamp, back left; its small bright core is what glints on
the gold), a cool window fill, a small warm kicker. Light linking keeps the lamp's core and its shade's glow on the
card and chip only, and gives the gilt page edge a dim warm card of its own. No violet.
Nothing to read: every "character" on the card is one of GLYPH_SEEDS' invented stroke marks (thin round-capped
strokes; none is a letter or a digit), set in words and lines. The photo window is an empty frosted panel.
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
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
ap.add_argument("--tex-only", action="store_true")   # look development only: write the textures and stop
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ── what to tune ─────────────────────────────────────────────────────────────
CARD_W, CARD_H, CARD_T, CARD_R = 0.0856, 0.05398, 0.00076, 0.00318        # ISO/IEC 7810 ID-1
CHIP_W, CHIP_H = 12.6, 11.4          # the contact module, millimetres
CHIP_AT = (8.6, 17.4)                # its top left corner on the card, millimetres from the card's top left
PPW, PPH, PPT = 0.125, 0.088, 0.0050 # the passport booklet
LENS, SENSOR, FSTOP = 50.0, 24.89, 5.6
DIST, ELEV, AZIM = 0.196, math.radians(30.0), math.radians(-23.0)   # camera to chip; elevation; azimuth (negative = from the left)
AIM = (-0.010, 0.012)                # where the camera points relative to the chip: metres to the right, metres up the card
PASS_DEG = 85.0                     # the passport's turn on the desk
EDGE_AT = (-0.0625, 0.02)             # the stretch of gilt edge the lens sees (passport coordinates)
CARD_ON = (-0.056, -0.035)            # where the card's centre lies on the passport (metres from the passport's centre)
KEY_E, GLINT_E, WINDOW_E, KICK_E = 3.3, 0.020, 1.6, 0.4
KEY_AT = (-0.26, 0.20, 0.34)
EDGE_E = 0.8
SHADE_E = 0.15                        # the lamp shade's soft glow: what the gold has to mirror

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
def rgb(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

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

def box(name, size, loc, mat, bevel=0.0, rot=0.0, parent=None):
    sx, sy, sz = (s / 2 for s in size)
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz), (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = add_obj(name, v, f, mat, smooth=False, parent=parent); o.location = loc; o.rotation_euler = (0, 0, rot)
    if bevel:
        b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = 4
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

def plate(name, w, h, r, thick, mat, parent=None, zfun=None, bevel=0.0, rings=18, seg=10):
    """A rounded rectangle, w x h, centred on the origin, its top face at z = zfun(x, y) (0 when None), thick below.
    The top is a fan of rings so it can bow; UVs are x/w + 0.5, y/h + 0.5."""
    edge = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg); edge.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    dense = []
    for i, p in enumerate(edge):                                   # subdivide the straight runs so the fan's faces stay small
        q = edge[(i + 1) % len(edge)]; n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) / 0.004))
        dense += [(p[0] + (q[0] - p[0]) * k / n, p[1] + (q[1] - p[1]) * k / n) for k in range(n)]
    nb = len(dense); verts, faces = [(0.0, 0.0)], []
    for j in range(1, rings + 1):
        t = j / rings; verts += [(x * t, y * t) for x, y in dense]
    for k in range(nb): faces.append((0, 1 + k, 1 + (k + 1) % nb))
    for j in range(1, rings):
        a0, b0 = 1 + (j - 1) * nb, 1 + j * nb
        for k in range(nb): faces.append((a0 + k, b0 + k, b0 + (k + 1) % nb, a0 + (k + 1) % nb))
    uvs = [(x / w + 0.5, y / h + 0.5) for x, y in verts]
    v3 = [(x, y, zfun(x, y) if zfun else 0.0) for x, y in verts]
    o = add_obj(name, v3, faces, mat, uvs=uvs, parent=parent)
    s = o.modifiers.new("thick", 'SOLIDIFY'); s.thickness = thick; s.offset = -1.0
    if bevel:
        b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = 3; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(50)
    return o

# ── the marks that stand for type ────────────────────────────────────────────
# Each mark is drawn by glyph_strokes(seed): a short walk over a 3 x 3 grid of anchors (x-height 1, ascender 1.55,
# descender -0.45), sometimes smoothed, sometimes with a second short stroke or a dot. The 20 seeds below were picked
# by eye from 160 candidates, in three passes at 200%: every mark that looked like a Latin letter or a digit, or came
# near one (a cup like a u, an arch like an n or h, a broken z, a flag like a P, a square c, a w), was thrown out.
GLYPH_SEEDS = [6, 8, 11, 29, 41, 49, 52, 64, 69, 75, 77, 84, 92, 95, 115, 116, 118, 120, 129, 136]

def chaikin(p, it=2):
    for _ in range(it):
        q = [p[0]]
        for a, b in zip(p, p[1:]):
            q += [(0.75 * a[0] + 0.25 * b[0], 0.75 * a[1] + 0.25 * b[1]), (0.25 * a[0] + 0.75 * b[0], 0.25 * a[1] + 0.75 * b[1])]
        q.append(p[-1]); p = q
    return p

def glyph_strokes(seed):
    r = random.Random(seed)
    w = r.choice([0.5, 0.62, 0.62, 0.75, 0.9])
    xs = [0, w / 2, w]; ys = [0, 0.5, 1.0]
    pts = [(i, j) for i in range(3) for j in range(3)]
    n = r.choice([3, 4, 4, 5])
    path = [r.choice(pts)]
    while len(path) < n:
        c = [q for q in pts if q not in path and max(abs(q[0] - path[-1][0]), abs(q[1] - path[-1][1])) <= r.choice([1, 1, 2])]
        if not c: break
        path.append(r.choice(c))
    P = [[xs[i], ys[j]] for i, j in path]
    k = r.random()
    if k < 0.25 and path[0][1] == 2: P[0][1] = 1.55
    elif k < 0.40 and path[-1][1] == 0: P[-1][1] = -0.45
    elif k < 0.5 and path[-1][1] == 2: P[-1][1] = 1.55
    P = [tuple(p) for p in P]
    smooth = r.random() < 0.6
    strokes = [P if not smooth else chaikin(P)]
    if r.random() < 0.65:
        free = [q for q in pts if q not in path]
        if len(free) >= 2 and r.random() < 0.7:
            a = r.choice(free); c = [q for q in free if q != a and max(abs(q[0] - a[0]), abs(q[1] - a[1])) == 1]
            if c:
                b = r.choice(c); strokes.append([(xs[a[0]], ys[a[1]]), (xs[b[0]], ys[b[1]])])
        elif free:
            a = r.choice(free); strokes.append([(xs[a[0]], ys[a[1]]), (xs[a[0]] + 0.001, ys[a[1]])])
    return w, strokes
GLYPHS = [glyph_strokes(s) for s in GLYPH_SEEDS]

# ── the card's print, drawn at twice its size and scaled down (thin strokes stay clean) ───────────────────────────
PXMM, SS = 40, 2                     # the texture's pixels per millimetre; the supersampling it is drawn at
def card_images(path_rgb, path_mask, seed=11):
    """tex/card.png (the print) and tex/card_mask.png (R: ink relief, G: the frosted photo window, B: the hologram)."""
    from PIL import Image, ImageDraw, ImageFilter, ImageChops
    Image.MAX_IMAGE_PIXELS = None
    r = random.Random(seed); S = PXMM * SS
    wm, hm = CARD_W * 1000, CARD_H * 1000
    w, h = int(round(wm * S)), int(round(hm * S))
    # ground: a pale pearl, cooler toward the left, warmer toward the lower right
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); u, v = xx / w, yy / h
    cool, warm, pearl = np.array(rgb("#c3d8e0"), np.float32), np.array(rgb("#e6d3ad"), np.float32), np.array(rgb("#dfe5e2"), np.float32)
    k1 = np.clip(1.1 - 1.5 * u - 0.3 * v, 0, 1)[..., None]; k2 = np.clip(1.4 * u + 0.6 * v - 0.9, 0, 1)[..., None]
    g = pearl * (1 - k1) * (1 - k2) + cool * k1 + warm * k2 * (1 - k1)
    im = Image.fromarray(np.clip(g, 0, 255).astype(np.uint8)); del yy, xx, u, v, k1, k2, g
    ink_m = Image.new("L", (w, h), 0); win_m = Image.new("L", (w, h), 0); holo_m = Image.new("L", (w, h), 0)
    P = lambda x, y: (x * S, y * S)

    def lines_layer(curves, width_mm, colour, opacity):
        lay = Image.new("L", (w, h), 0); d = ImageDraw.Draw(lay); wd = max(1, int(round(width_mm * S)))
        for c in curves: d.line([P(*p) for p in c], fill=int(255 * opacity), width=wd, joint="curve")
        im.paste(Image.new("RGB", (w, h), rgb(colour)), mask=lay)

    # security printing, all of it fine line work at low contrast
    fine = []                                                       # a field of slightly wavy hairlines
    for i in range(int(hm / 0.55) + 1):
        y0 = 0.3 + i * 0.55; fine.append([(x, y0 + 0.16 * math.sin(2 * math.pi * (x / 7.3 + 0.13 * i))) for x in np.arange(0, wm + 0.3, 0.3)])
    lines_layer(fine, 0.075, "#6f93a6", 0.6)
    band = []                                                       # a woven band across the card
    for k in range(22):
        ph = 2 * math.pi * k / 22
        band.append([(x, 26.5 + (9.5 + 3.0 * math.sin(2 * math.pi * x / wm * 2 + 1.0)) * math.sin(2 * math.pi * x / wm * 3.5 + ph)
                      + 2.0 * math.sin(2 * math.pi * x / wm * 1.0 + 0.5 * ph)) for x in np.arange(-1, wm + 1.2, 0.2)])
    lines_layer(band, 0.10, "#2f7d9c", 0.74)
    ros = []                                                        # a rosette behind the text
    for k in range(18):
        ph = 2 * math.pi * k / 18
        ros.append([(39.0 + 17.0 * (0.66 + 0.34 * math.sin(7 * a + ph)) * math.cos(a), 27.0 + 17.0 * (0.66 + 0.34 * math.sin(7 * a + ph)) * math.sin(a))
                    for a in np.linspace(0, 2 * math.pi, 900)])
    lines_layer(ros, 0.10, "#b47a25", 0.72)
    ros2 = []                                                       # a small tight rosette, lower left
    for k in range(12):
        ph = 2 * math.pi * k / 12
        ros2.append([(13.5 + 6.6 * (0.6 + 0.4 * math.sin(5 * a + ph)) * math.cos(a), 41.5 + 6.6 * (0.6 + 0.4 * math.sin(5 * a + ph)) * math.sin(a))
                     for a in np.linspace(0, 2 * math.pi, 500)])
    lines_layer(ros2, 0.09, "#2a6c90", 0.72)
    edge = []                                                       # a scalloped chain inside the card's edge
    for k in range(3):
        per = []
        n = 700
        for i in range(n + 1):
            t = i / n * 2 * (wm - 5 + hm - 5); a = 0.32 * math.sin(2 * math.pi * t / 1.9 + k * 2.1)
            x0, y0, x1, y1 = 2.5, 2.5, wm - 2.5, hm - 2.5
            if t < x1 - x0: p = (x0 + t, y0 + a)
            elif t < x1 - x0 + y1 - y0: p = (x1 - a, y0 + t - (x1 - x0))
            elif t < 2 * (x1 - x0) + y1 - y0: p = (x1 - (t - (x1 - x0) - (y1 - y0)), y1 - a)
            else: p = (x0 + a, y1 - (t - 2 * (x1 - x0) - (y1 - y0)))
            per.append(p)
        edge.append(per)
    lines_layer(edge, 0.07, "#587f93", 0.62)

    # the photo window: an empty frosted panel (no face, no silhouette), the line work running faintly over it
    WX0, WY0, WX1, WY1 = 57.0, 9.0, 79.6, 38.6
    d = ImageDraw.Draw(im)
    pan = Image.new("L", (w, h), 0); ImageDraw.Draw(pan).rounded_rectangle([P(WX0, WY0), P(WX1, WY1)], radius=1.0 * S, fill=255)
    grad = np.linspace(0, 1, h, dtype=np.float32)[:, None] * np.ones((1, w), np.float32)
    t = np.clip((grad * hm - WY0) / (WY1 - WY0), 0, 1)[..., None]
    pcol = np.array(rgb("#d9dee0"), np.float32) * (1 - t) + np.array(rgb("#c6cdd1"), np.float32) * t
    im.paste(Image.fromarray(pcol.astype(np.uint8)), mask=pan.point(lambda q: int(q * 0.9))); del grad, t, pcol
    d.rounded_rectangle([P(WX0, WY0), P(WX1, WY1)], radius=1.0 * S, outline=rgb("#8e9aa2"), width=int(0.11 * S))
    win_m.paste(255, mask=pan)

    # type: words of stroke marks
    def mark(dd, g, x, yb, xh, col, weight, also=None):
        gw, strokes = g; rad = max(1.0, weight * xh * S / 2)
        for s in strokes:
            q = [((x + px * xh) * S, (yb - py * xh) * S) for px, py in s]
            for tgt, fill in ((dd, col), (also, 255)):
                if tgt is None: continue
                tgt.line(q, fill=fill, width=int(round(2 * rad)), joint="curve")
                for cx, cy in (q[0], q[-1]): tgt.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=fill)
        return gw * xh
    dm = ImageDraw.Draw(ink_m)
    def text(x0, yb, x1, xh, col, weight=0.15, words=None, relief=True):
        x = x0; nw = 0
        while True:
            n = r.randint(2, 8); wl = 0.0; gs = [r.choice(GLYPHS) for _ in range(n)]
            wl = sum(g[0] * xh + 0.30 * xh for g in gs)
            if x + wl > x1 or (words is not None and nw >= words): break
            for g in gs: x += mark(d, g, x, yb, xh, col, weight, dm if relief else None) + 0.30 * xh
            x += 0.62 * xh; nw += 1
    NAVY, INK, LAB, SOFT = rgb("#1d3553"), rgb("#1a1c22"), rgb("#4d6072"), rgb("#6d7f8d")
    text(6.0, 8.3, 52.0, 2.05, NAVY, 0.16, words=3)                 # the heading
    text(6.0, 11.3, 50.0, 1.0, LAB, 0.14, words=5)
    text(57.5, 6.6, 80.0, 1.25, NAVY, 0.15, words=2)                # a number, top right
    fields = [(26.0, 16.2, 54.5, 3), (26.0, 22.6, 54.5, 4), (26.0, 29.0, 39.5, 2), (41.5, 29.0, 54.8, 2), (26.0, 35.4, 39.5, 2), (41.5, 35.4, 54.8, 2),
              (6.2, 34.6, 23.0, 2), (26.0, 40.5, 54.5, 3)]
    for fx, fy, fx1, nwords in fields:                               # a small label, the entry under it in a larger, darker hand
        text(fx, fy, fx1, 0.72, SOFT, 0.15, words=r.choice([2, 2, 3]), relief=False)
        text(fx, fy + 3.1, fx1, 1.42, INK, 0.19, words=nwords)
    for i, y in enumerate((2.05, 52.45)):                             # hairlines of the smallest type along the edges
        text(5.0, y, wm - 5.0, 0.36, LAB, 0.2, relief=False)
    text(57.5, 41.4, 79.5, 0.6, SOFT, 0.16, relief=False)
    text(6.0, 48.3, 50.0, 0.72, SOFT, 0.15, words=3, relief=False)    # the foot: a small line and a short entry, nothing fixed-pitch
    text(6.0, 50.9, 44.0, 1.05, LAB, 0.16, words=4, relief=False)
    # the pocket the chip module sits in: a dark hairline gap
    cx0, cy0 = CHIP_AT
    d.rounded_rectangle([P(cx0 - 0.16, cy0 - 0.16), P(cx0 + CHIP_W + 0.16, cy0 + CHIP_H + 0.16)], radius=1.7 * S, fill=rgb("#3a3a38"))

    # the hologram patch: a rosette of fine lines over the window's lower left corner
    dh = ImageDraw.Draw(holo_m); HX, HY, HR = 57.5, 36.2, 8.2
    dh.ellipse([P(HX - HR, HY - HR), P(HX + HR, HY + HR)], fill=70)
    for k in range(14):
        ph = 2 * math.pi * k / 14
        dh.line([P(HX + HR * (0.62 + 0.36 * math.sin(9 * a + ph)) * math.cos(a), HY + HR * (0.62 + 0.36 * math.sin(9 * a + ph)) * math.sin(a))
                 for a in np.linspace(0, 2 * math.pi, 700)], fill=255, width=int(0.13 * S), joint="curve")
    for rr in (HR, HR * 0.24): dh.ellipse([P(HX - rr, HY - rr), P(HX + rr, HY + rr)], outline=255, width=int(0.16 * S))
    for k in range(5):                                               # and a band of waves along the top right
        dh.line([P(x, 3.2 + 0.5 * k + 0.5 * math.sin(2 * math.pi * x / 4.2 + 0.7 * k)) for x in np.arange(60.0, 81.0, 0.15)], fill=200, width=int(0.12 * S), joint="curve")

    for k in range(26):                                              # and the laminate's own faint diffractive waves, all over the card
        y0 = -6 + k * 2.7
        dh.line([P(x, y0 + 0.22 * x + 1.1 * math.sin(2 * math.pi * x / 9.0 + 0.5 * k)) for x in np.arange(-1, wm + 1, 0.25)], fill=62, width=int(0.5 * S), joint="curve")
    fw, fh = w // SS, h // SS
    im = im.resize((fw, fh), Image.LANCZOS)
    arr = np.asarray(im).astype(np.float32)
    rs = np.random.RandomState(seed); arr += rs.normal(0, 1.1, arr.shape[:2])[..., None]
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(path_rgb)
    mk = Image.merge("RGB", [ink_m.resize((fw, fh), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8)), win_m.resize((fw, fh), Image.LANCZOS),
                             holo_m.resize((fw, fh), Image.LANCZOS)])
    mk.save(path_mask)

def chip_image(path, ppm=50):
    """tex/chip.png: the contact pads (white) and the etched grooves between them (black), ppm pixels a millimetre."""
    from PIL import Image, ImageDraw
    S = 4 * ppm; w, h = int(CHIP_W * S), int(CHIP_H * S)
    im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im)
    P = lambda x, y: (x * S, (CHIP_H - y) * S)                       # millimetres, origin bottom left
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=1.55 * S, fill=255)
    g = int(0.19 * S)
    def groove(pts):
        q = [P(*p) for p in pts]; d.line(q, fill=0, width=g, joint="curve")
        for x, y in (q[0], q[-1]): d.ellipse([x - g / 2, y - g / 2, x + g / 2, y + g / 2], fill=0)
    groove([(3.75, -1), (3.75, CHIP_H + 1)])                          # left column | centre
    groove([(8.85, -1), (8.85, 8.55)])                                # centre | right column; the top right pad joins the centre (ground)
    for y in (2.85, 5.70, 8.55):
        groove([(-1, y), (3.75, y)]); groove([(8.85, y), (CHIP_W + 1, y)])
    # the centre pad: a rounded island, bridged at the top
    cx0, cx1, cy0, cy1, rr = 4.6, 8.0, 3.55, 7.65, 0.6
    arc = lambda cx, cy, a0, a1: [(cx + rr * math.cos(math.radians(a)), cy + rr * math.sin(math.radians(a))) for a in np.linspace(a0, a1, 12)]
    groove([(7.1, cy1)] + arc(cx0 + rr, cy1 - rr, 90, 180)[:0] + [(cx0 + rr, cy1)] + arc(cx0 + rr, cy1 - rr, 90, 180) + arc(cx0 + rr, cy0 + rr, 180, 270) + arc(cx1 - rr, cy0 + rr, 270, 360) + arc(cx1 - rr, cy1 - rr, 0, 40))
    groove([(6.3, -1), (6.3, 1.75)]); groove([(3.75, 1.75), (8.85, 1.75)])       # two pads under the centre
    groove([(6.3, 9.75), (6.3, CHIP_H + 1)])
    im = im.resize((w // 4, h // 4), Image.LANCZOS); im.save(path)
    return np.asarray(im).astype(np.float32) / 255.0

def cover_image(path, ppm=16):
    """tex/cover.png: where the gold foil sits on the passport's cover: two hairline borders and a tiny abstract device
    (three small lozenges; not a crest, not the e-passport symbol, no words)."""
    from PIL import Image, ImageDraw
    S = 4 * ppm; w, h = int(PPW * 1000 * S), int(PPH * 1000 * S)
    im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im)
    d.rounded_rectangle([4.0 * S, 4.0 * S, w - 4.0 * S, h - 4.0 * S], radius=2.6 * S, outline=255, width=int(0.42 * S))
    d.rounded_rectangle([5.1 * S, 5.1 * S, w - 5.1 * S, h - 5.1 * S], radius=1.8 * S, outline=255, width=int(0.16 * S))
    cx, cy = w / 2, h * 0.50
    for k, s in ((-1, 1.7), (0, 2.6), (1, 1.7)):
        x = cx + k * 5.2 * S; d.polygon([(x, cy - s * S), (x + s * 0.62 * S, cy), (x, cy + s * S), (x - s * 0.62 * S, cy)], fill=255)
    im.resize((w // 4, h // 4), Image.LANCZOS).save(path)

card_png, mask_png, chip_png, cover_png = (os.path.join(TEX, n) for n in ("card.png", "card_mask.png", "chip.png", "cover.png"))
t0 = time.time()
card_images(card_png, mask_png); CHIP_PPM = 50; chip_h = chip_image(chip_png, CHIP_PPM); cover_image(cover_png)
print("textures %.1f s" % (time.time() - t0), flush=True)
if A.tex_only: raise SystemExit(0)

# ── materials ────────────────────────────────────────────────────────────────
def wood_mat():
    """Lacquered dark walnut (as in contract-seal-desk)."""
    m, N, L, b = new_mat("walnut")
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (22.0, 1.1, 1.0)
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(4)); L.new(tc.outputs["Object"], mp.inputs[0])
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 9.0; n1.inputs["Detail"].default_value = 9.0
    n1.inputs["Roughness"].default_value = 0.62; n1.inputs["Distortion"].default_value = 0.9; L.new(mp.outputs[0], n1.inputs["Vector"])
    wv = N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'; wv.inputs["Scale"].default_value = 1.4
    wv.inputs["Distortion"].default_value = 5.5; wv.inputs["Detail"].default_value = 3.0; wv.inputs["Detail Scale"].default_value = 1.6
    L.new(mp.outputs[0], wv.inputs["Vector"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'FLOAT'; mix.inputs[0].default_value = 0.22
    L.new(n1.outputs["Fac"], mix.inputs[2]); L.new(wv.outputs["Fac"], mix.inputs[3])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.25; e[0].color = lin("#0d0704"); e[1].position = 0.9; e[1].color = lin("#3b2314")
    mid = cr.color_ramp.elements.new(0.55); mid.color = lin("#1d1009")
    L.new(mix.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Base Color"])
    fine = N.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 260.0; fine.inputs["Detail"].default_value = 3.0
    mp2 = N.new("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (30.0, 1.0, 1.0); L.new(tc.outputs["Object"], mp2.inputs[0]); L.new(mp2.outputs[0], fine.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.28; rr.inputs[4].default_value = 0.46
    L.new(fine.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.12; bp.inputs["Distance"].default_value = 0.0004
    L.new(fine.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    b.inputs["Coat Weight"].default_value = 0.55; b.inputs["Coat Roughness"].default_value = 0.09
    return m

def metal_mat(name, col, rough=0.2, scratch=0.0, stretch=None, scale=900.0):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = col; b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = rough
    if scratch:
        tc = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 4.0
        if stretch:
            mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; L.new(tc.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], n.inputs["Vector"])
        else: L.new(tc.outputs["Object"], n.inputs["Vector"])
        rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = max(0.02, rough - scratch); rr.inputs[4].default_value = rough + scratch
        L.new(n.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08; bp.inputs["Distance"].default_value = 0.00003
        L.new(n.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def lacquer_mat(name, col):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = 0.22
    b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.035
    return m

GOLD = (1.0, 0.72, 0.29, 1.0)        # linear reflectance of gold
BRASS = (0.83, 0.62, 0.30, 1.0)

def cover_mat():
    """Navy leatherette with a fine pebbled grain; the foil lines are gold, pressed a little into it."""
    m, N, L, b = new_mat("cover")
    tc = N.new("ShaderNodeTexCoord")
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(cover_png); t.image.colorspace_settings.name = 'Non-Color'; t.extension = 'EXTEND'
    L.new(tc.outputs["UV"], t.inputs["Vector"])
    v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 1500.0; L.new(tc.outputs["Object"], v.inputs["Vector"])
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 900.0; n.inputs["Detail"].default_value = 3.0; L.new(tc.outputs["Object"], n.inputs["Vector"])
    cm = N.new("ShaderNodeMix"); cm.data_type = 'RGBA'; cm.inputs[6].default_value = lin("#14264f"); cm.inputs[7].default_value = lin("#213a6e")
    L.new(n.outputs["Fac"], cm.inputs[0])
    gm = N.new("ShaderNodeMix"); gm.data_type = 'RGBA'; gm.inputs[7].default_value = GOLD; L.new(t.outputs["Color"], gm.inputs[0]); L.new(cm.outputs[2], gm.inputs[6])
    L.new(gm.outputs[2], b.inputs["Base Color"]); L.new(t.outputs["Color"], b.inputs["Metallic"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.46; rr.inputs[4].default_value = 0.27; L.new(t.outputs["Color"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    hm = N.new("ShaderNodeMath"); hm.operation = 'MULTIPLY_ADD'; hm.inputs[1].default_value = -0.55; L.new(t.outputs["Color"], hm.inputs[0]); L.new(v.outputs["Distance"], hm.inputs[2])
    # the hinge: a crease pressed into the cover 7 mm from the spine (UV v runs across the booklet toward the spine)
    su = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["UV"], su.inputs[0])
    d1 = N.new("ShaderNodeMath"); d1.operation = 'SUBTRACT'; d1.inputs[1].default_value = 1.0 - 0.007 / PPH; L.new(su.outputs["Y"], d1.inputs[0])
    d2 = N.new("ShaderNodeMath"); d2.operation = 'ABSOLUTE'; L.new(d1.outputs[0], d2.inputs[0])
    d3 = N.new("ShaderNodeMapRange"); d3.interpolation_type = 'SMOOTHSTEP'; d3.inputs[1].default_value = 0.0; d3.inputs[2].default_value = 0.0011 / PPH; d3.inputs[3].default_value = -2.2; d3.inputs[4].default_value = 0.0
    L.new(d2.outputs[0], d3.inputs[0])
    hc = N.new("ShaderNodeMath"); hc.operation = 'ADD'; L.new(hm.outputs[0], hc.inputs[0]); L.new(d3.outputs[0], hc.inputs[1]); hm = hc
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.00030
    L.new(hm.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    b.inputs["Coat Weight"].default_value = 0.15; b.inputs["Coat Roughness"].default_value = 0.3
    return m

def gilt_mat():
    """The pages' gilt edge: gold over a stack of sheets (fine lines along the edge)."""
    m, N, L, b = new_mat("gilt")
    b.inputs["Base Color"].default_value = GOLD; b.inputs["Metallic"].default_value = 1.0
    tc = N.new("ShaderNodeTexCoord"); wv = N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'
    wv.inputs["Scale"].default_value = 1500.0; wv.inputs["Distortion"].default_value = 0.6; wv.inputs["Detail"].default_value = 1.0
    L.new(tc.outputs["Object"], wv.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.22; rr.inputs[4].default_value = 0.42; L.new(wv.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.00004
    L.new(wv.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def card_mat():
    """Printed polycarbonate under a clear, slightly worn laminate. The entries stand a few microns proud (laser
    relief), the photo window is frosted, and the hologram patch is a thin metallic layer whose colour depends on the
    direction it is seen from (cyan, azure, pale gold, amber; no violet)."""
    m, N, L, b = new_mat("polycarbonate")
    tc = N.new("ShaderNodeTexCoord")
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(card_png); t.extension = 'EXTEND'; t.interpolation = 'Cubic'
    k = N.new("ShaderNodeTexImage"); k.image = bpy.data.images.load(mask_png); k.image.colorspace_settings.name = 'Non-Color'; k.extension = 'EXTEND'; k.interpolation = 'Cubic'
    L.new(tc.outputs["UV"], t.inputs["Vector"]); L.new(tc.outputs["UV"], k.inputs["Vector"])
    sep = N.new("ShaderNodeSeparateColor"); L.new(k.outputs["Color"], sep.inputs[0])
    L.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.42; b.inputs["Specular IOR Level"].default_value = 0.35
    # the laminate: fine hairline wear in its roughness, frosted over the window
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (140.0, 2600.0, 1.0); mp.inputs["Rotation"].default_value = (0, 0, math.radians(17))
    L.new(tc.outputs["Object"], mp.inputs[0])
    sn = N.new("ShaderNodeTexNoise"); sn.inputs["Scale"].default_value = 1.0; sn.inputs["Detail"].default_value = 5.0; L.new(mp.outputs[0], sn.inputs["Vector"])
    sm = N.new("ShaderNodeTexNoise"); sm.inputs["Scale"].default_value = 85.0; sm.inputs["Detail"].default_value = 3.0; L.new(tc.outputs["Object"], sm.inputs["Vector"])
    r1 = N.new("ShaderNodeMapRange"); r1.inputs[1].default_value = 0.35; r1.inputs[2].default_value = 0.75; r1.inputs[3].default_value = 0.085; r1.inputs[4].default_value = 0.20
    L.new(sn.outputs["Fac"], r1.inputs[0])
    r2 = N.new("ShaderNodeMath"); r2.operation = 'MULTIPLY_ADD'; r2.inputs[1].default_value = 0.10; L.new(sm.outputs["Fac"], r2.inputs[0]); L.new(r1.outputs[0], r2.inputs[2])
    r3 = N.new("ShaderNodeMath"); r3.operation = 'MULTIPLY_ADD'; r3.inputs[1].default_value = 0.30; L.new(sep.outputs[1], r3.inputs[0]); L.new(r2.outputs[0], r3.inputs[2])
    b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat IOR"].default_value = 1.42; L.new(r3.outputs[0], b.inputs["Coat Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.000022
    L.new(sep.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Coat Normal"])
    # the hologram
    geo = N.new("ShaderNodeNewGeometry")
    dot = N.new("ShaderNodeVectorMath"); dot.operation = 'DOT_PRODUCT'; dot.inputs[1].default_value = Vector((0.83, 0.42, 0.36)).normalized()
    L.new(geo.outputs["Incoming"], dot.inputs[0])
    sx = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sx.inputs[0])
    a1 = N.new("ShaderNodeMath"); a1.operation = 'MULTIPLY_ADD'; a1.inputs[1].default_value = 7.0; L.new(dot.outputs["Value"], a1.inputs[0])
    a0 = N.new("ShaderNodeMath"); a0.operation = 'MULTIPLY_ADD'; a0.inputs[1].default_value = 55.0; L.new(sx.outputs["X"], a0.inputs[0]); L.new(sep.outputs[2], a0.inputs[2])
    L.new(a0.outputs[0], a1.inputs[2])
    fr = N.new("ShaderNodeMath"); fr.operation = 'FRACT'; L.new(a1.outputs[0], fr.inputs[0])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.0; e[0].color = lin("#2e9be6"); e[1].position = 1.0; e[1].color = lin("#2e9be6")
    for pos, col in ((0.24, "#22D3EE"), (0.5, "#f3e2a8"), (0.74, "#F59E0B")):
        el = e.new(pos); el.color = lin(col)
    L.new(fr.outputs[0], cr.inputs[0])
    hb = N.new("ShaderNodeBsdfPrincipled"); hb.inputs["Metallic"].default_value = 0.55; hb.inputs["Roughness"].default_value = 0.42
    L.new(cr.outputs[0], hb.inputs["Base Color"]); hb.inputs["Coat Weight"].default_value = 1.0; L.new(r3.outputs[0], hb.inputs["Coat Roughness"])
    hf = N.new("ShaderNodeMath"); hf.operation = 'MULTIPLY'; hf.inputs[1].default_value = 0.62; L.new(sep.outputs[2], hf.inputs[0])
    mx = N.new("ShaderNodeMixShader"); L.new(hf.outputs[0], mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(hb.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m

def chip_mat():
    """Gold-plated contacts with a fine rolled finish; the etched grooves show the dark carrier underneath."""
    m, N, L, b = new_mat("contacts")
    tc = N.new("ShaderNodeTexCoord")
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(chip_png); t.image.colorspace_settings.name = 'Non-Color'; t.extension = 'EXTEND'; t.interpolation = 'Cubic'
    L.new(tc.outputs["UV"], t.inputs["Vector"])
    st = N.new("ShaderNodeMapRange"); st.inputs[1].default_value = 0.35; st.inputs[2].default_value = 0.65; L.new(t.outputs["Color"], st.inputs[0])
    cm = N.new("ShaderNodeMix"); cm.data_type = 'RGBA'; cm.inputs[6].default_value = lin("#17130e"); cm.inputs[7].default_value = (1.0, 0.68, 0.24, 1.0)
    L.new(st.outputs[0], cm.inputs[0]); L.new(cm.outputs[2], b.inputs["Base Color"]); L.new(st.outputs[0], b.inputs["Metallic"])
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (5200.0, 260.0, 1.0); L.new(tc.outputs["Object"], mp.inputs[0])
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.0; n.inputs["Detail"].default_value = 4.0; L.new(mp.outputs[0], n.inputs["Vector"])
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 420.0; n2.inputs["Detail"].default_value = 3.0; L.new(tc.outputs["Object"], n2.inputs["Vector"])
    rg = N.new("ShaderNodeMapRange"); rg.inputs[3].default_value = 0.08; rg.inputs[4].default_value = 0.19; L.new(n.outputs["Fac"], rg.inputs[0])
    rg2 = N.new("ShaderNodeMath"); rg2.operation = 'MULTIPLY_ADD'; rg2.inputs[1].default_value = 0.10; L.new(n2.outputs["Fac"], rg2.inputs[0]); L.new(rg.outputs[0], rg2.inputs[2])
    rm = N.new("ShaderNodeMix"); rm.data_type = 'FLOAT'; rm.inputs[2].default_value = 0.6; L.new(st.outputs[0], rm.inputs[0]); L.new(rg2.outputs[0], rm.inputs[3])
    L.new(rm.outputs[0], b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.10; bp.inputs["Distance"].default_value = 0.00002
    L.new(n.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    b.inputs["Anisotropic"].default_value = 0.35
    return m

# ── the desk ─────────────────────────────────────────────────────────────────
add_obj("desk", [(-1.6, -1.2, 0), (1.6, -1.2, 0), (1.6, 1.8, 0), (-1.6, 1.8, 0)], [(0, 1, 2, 3)], wood_mat(), smooth=False)

# ── the passport booklet, closed; the card lies on its cover and overhangs the fore-edge toward the camera ─────────
CARD_ROT = math.radians(5.0)
CARD_C = Vector((0.0282, -0.0014, 0.0))                               # the card's centre: puts the chip near the origin
PASS_ROT = math.radians(PASS_DEG)
RZ = Matrix.Rotation(PASS_ROT, 4, 'Z')
PASS_C = CARD_C - RZ @ Vector((CARD_ON[0], CARD_ON[1], 0.0))
pp = bpy.data.objects.new("passport", None); sc.collection.objects.link(pp); pp.location = PASS_C; pp.rotation_euler = (0, 0, PASS_ROT)
on_pass = lambda x, y, z=0.0: PASS_C + RZ @ Vector((x, y, z))
cov = cover_mat()
plate("cover_back", PPW, PPH, 0.0035, 0.00065, cov, parent=pp, bevel=0.00018).location = (0, 0, 0.00065)
plate("cover_front", PPW, PPH, 0.0035, 0.00065, cov, parent=pp, bevel=0.00018, rings=30).location = (0, 0, PPT)
pages_o = plate("pages", PPW - 0.0018, PPH - 0.0012, 0.0030, PPT - 0.0013, gilt_mat(), parent=pp); pages_o.location = (0, 0.0006, PPT - 0.00065)
# the spine: the cover wrapped round the back of the page block
sp = lathe("spine", [(-PPW / 2 + 0.003, PPT / 2), (PPW / 2 - 0.003, PPT / 2)], cov, seg=48, axis='X'); sp.parent = pp
sp.location = (0, PPH / 2 - PPT / 2 + 0.0004, PPT / 2); sp.scale = (1, 1.0, 1.0)

card = bpy.data.objects.new("card", None); sc.collection.objects.link(card)
RC = Matrix.Rotation(CARD_ROT, 4, 'Z')
CARD_M = Matrix.Translation(CARD_C + RC @ Vector((0, -CARD_H / 2, 0)) + Vector((0, 0, PPT + CARD_T + 0.00012))) @ RC
card.matrix_world = CARD_M
BOW = lambda x, y: 0.00010 * (2 * x / CARD_W) ** 2                   # cards are never dead flat
cb = plate("card_body", CARD_W, CARD_H, CARD_R, CARD_T, card_mat(), parent=card, zfun=lambda x, y: BOW(x, y), bevel=0.00010, rings=24)
cb.location = (0, CARD_H / 2, 0)
def on_card(mx, my, lift=0.0):
    """Card millimetres (from its top left, y down, as the texture is drawn) to card-local metres and to world."""
    lx, ly = mx / 1000 - CARD_W / 2, CARD_H - my / 1000
    loc = Vector((lx, ly, BOW(lx, ly - CARD_H / 2) + lift))
    return loc, CARD_M @ loc

# the chip: a height field, one vertex per texture pixel; faces only where there is module
def chip():
    hh, ww = chip_h.shape
    from PIL import Image, ImageFilter
    sm = np.asarray(Image.fromarray((chip_h * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32) / 255.0
    body = np.asarray(Image.fromarray(((chip_h > 0.02) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3.0))).astype(np.float32) / 255.0
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
    u, v = (xx + 0.5) / ww, 1.0 - (yy + 0.5) / hh
    dome = 1.0 - ((u - 0.5) * 2) ** 2 * 0.5 - ((v - 0.5) * 2) ** 2 * 0.5
    rs = np.random.RandomState(5); lump = np.asarray(Image.fromarray(rs.rand(hh, ww).astype(np.float32) * 255).convert("L").filter(ImageFilter.GaussianBlur(22))).astype(np.float32) / 255.0
    z = 0.000030 * np.clip(body * 1.6 - 0.3, 0, 1) + 0.000055 * sm + 0.000020 * dome * sm + 0.00003 * (lump - 0.5) * sm
    o0, _ = on_card(CHIP_AT[0], CHIP_AT[1] + CHIP_H)                   # the module's bottom left, card-local
    X = o0.x + u * CHIP_W / 1000; Y = o0.y + v * CHIP_H / 1000
    Z = z + 0.00010 * (2 * X / CARD_W) ** 2 + 0.000004
    verts = np.stack([X, Y, Z], -1).reshape(-1, 3)
    inside = chip_h > 0.004
    quad = inside[:-1, :-1] & inside[1:, :-1] & inside[:-1, 1:] & inside[1:, 1:]
    idx = np.arange(hh * ww).reshape(hh, ww)
    a, b_, c, d = idx[:-1, :-1][quad], idx[1:, :-1][quad], idx[1:, 1:][quad], idx[:-1, 1:][quad]
    faces = np.stack([a, b_, c, d], -1)
    me = bpy.data.meshes.new("chip"); me.vertices.add(len(verts)); me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(faces.size); me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces)); me.polygons.foreach_set("loop_start", np.arange(0, faces.size, 4)); me.polygons.foreach_set("loop_total", np.full(len(faces), 4))
    me.update(calc_edges=True); me.validate()
    uvl = me.uv_layers.new(name="UVMap"); uvs = np.stack([u, v], -1).reshape(-1, 2)[faces.ravel()]; uvl.data.foreach_set("uv", uvs.ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    o = bpy.data.objects.new("chip", me); sc.collection.objects.link(o); me.materials.append(chip_mat()); o.parent = card
    return o
chip_o = chip()
CHIP_L, CHIP_P = on_card(CHIP_AT[0] + CHIP_W / 2, CHIP_AT[1] + CHIP_H / 2, 0.00008)
CARD_N = (CARD_M.to_3x3() @ Vector((0, 0, 1))).normalized()
CARD_X = (CARD_M.to_3x3() @ Vector((1, 0, 0))).normalized(); CARD_Y = (CARD_M.to_3x3() @ Vector((0, 1, 0))).normalized()

# ── what gives the shot depth ────────────────────────────────────────────────
brass = metal_mat("brass", BRASS, rough=0.28, scratch=0.08)
lb = lathe("lamp_base", [(0.0, 0.085), (0.004, 0.088), (0.016, 0.084), (0.022, 0.060), (0.026, 0.018), (0.30, 0.011)], brass, seg=96, axis='Z')
lb.location = (-0.30, 0.42, 0.0)

# ── light: a warm desk lamp (and its bright core), a cool window, a small warm kicker ────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, shape='RECTANGLE'):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = shape; l.size = size; l.size_y = sy or size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o

def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF
    push = 0.5 - 0.5 * math.cos(ph)                                   # 0 at frame 1, 1 at frame 151
    az = AZIM + math.radians(2.7) * math.sin(ph); el = ELEV + math.radians(1.6) * push; dist = DIST - 0.016 * push
    aim = CHIP_P + CARD_X * (AIM[0] - 0.0015 * math.sin(ph)) + CARD_Y * (AIM[1] + 0.001 * push)
    loc = aim + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist
    fwd = (aim - loc).normalized()
    fpt = CHIP_P + CARD_Y * (0.0016 * math.sin(ph + 0.9)) + CARD_X * (0.0010 * math.sin(ph))      # the focus slides across the chip
    return loc, fwd.to_track_quat('-Z', 'Y').to_euler(), (fpt - loc).dot(fwd)

# the lamp's core sits where the chip mirrors it into the lens a little after the loop's start, so the glint crosses the pads
loc_a, _, _ = cam_at(1 + NF * 0.12)
inc = (CHIP_P - loc_a).normalized(); mir = inc - 2 * inc.dot(CARD_N) * CARD_N
GLINT_P = CHIP_P + mir * 0.42
key = area("key", (1.0, 0.80, 0.58), KEY_E, 0.24, CHIP_P + Vector(KEY_AT), tuple(CHIP_P), sy=0.15)
glint = area("glint", (1.0, 0.72, 0.38), GLINT_E, 0.022, GLINT_P, tuple(CHIP_P), shape='DISK')
shade = area("shade", (1.0, 0.70, 0.40), SHADE_E, 0.36, CHIP_P + mir * 0.62 + Vector((-0.05, 0, 0.02)), tuple(CHIP_P), sy=0.26)
# the core and the shade's glow are for the card and its chip only (light linking): mirrored in the passport's cover and the
# desk they were a second lamp in the frame
hero = bpy.data.collections.new("hero")
for o in (cb, chip_o): hero.objects.link(o)
for l in (glint, shade): l.light_linking.receiver_collection = hero
# the gilt fore-edge faces the lens and mirrored only the dark room in front of the desk: a dim warm card for it alone
pg_c = bpy.data.collections.new("gilt"); pg_c.objects.link(pages_o)
ef = area("edge_fill", (1.0, 0.80, 0.56), EDGE_E, 0.30, loc_a + Vector((-0.04, -0.06, 0.10)), tuple(on_pass(*EDGE_AT, PPT / 2)), sy=0.20); ef.light_linking.receiver_collection = pg_c
area("window", (0.72, 0.84, 1.0), WINDOW_E, 0.9, (0.70, -0.30, 0.55), (0.0, -0.02, 0.0), sy=0.6)
area("kicker", (1.0, 0.72, 0.42), KICK_E, 0.08, (0.30, 0.02, 0.07), tuple(CHIP_P))
wm, WN, WL, wb = new_mat("window_glow"); em = WN.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.70, 0.83, 1.0, 1.0); em.inputs["Strength"].default_value = 1.1
WL.new(em.outputs[0], WN["Material Output"].inputs["Surface"])
for k, x in enumerate((-0.55, 0.0, 0.55)):
    box("pane%d" % k, (0.42, 0.02, 0.9), (0.35 + x, 2.3, 0.75), wm)

wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.020, 0.018, 0.016, 1.0); wd.node_tree.nodes["Background"].inputs[1].default_value = 1.0

# ── camera: a closed arc around the chip, keyed on every frame ───────────────
cam = bpy.data.cameras.new("cam"); cam.lens = LENS; cam.sensor_width = SENSOR
cam.dof.use_dof = True; cam.dof.aperture_fstop = FSTOP; cam.dof.aperture_blades = 9
cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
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
    x0, x1, y0, y1 = (float(v) for v in A.border.split(","))
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = x0, x1, y0, y1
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
