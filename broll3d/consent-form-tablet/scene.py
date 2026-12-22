"""consent-form-tablet, Blender Cycles still life: a consent form on a tablet lying on a walnut desk, one row ticked in gold.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Nothing on the screen moves. The camera, its focus and, very
slightly, the lamp are functions of ph = 2*pi*(f-1)/300, keyed on every frame so motion blur is real and frame 301
equals frame 1. The camera runs a small closed ellipse (a lateral drift with a push-in); the focus slides a few
millimetres along the line that joins the gold row and the signature.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --tex-only: write tex/form.png (and tex/specimen.png) and stop.

Real-world scale (metres): an 11-inch tablet (aluminium body, black border under one sheet of glass) on the lacquered
walnut desk of contract-seal-desk, the same capped black lacquer pen with gold trim lying on the glass. 90 mm at f/4
from low over the tablet's bottom left corner. The plane of focus crosses the glass on a slant, so it holds the gold
checkbox on the left and the signature further right. Colour is light: the screen's own cool white, one warm key
(a desk lamp), a cool window fill; the lamp's shade and the window show in the glass as soft reflections. No violet.
Nothing to read: the form's "type" is an invented stroke alphabet (stems, arches, loops, bars; ascenders and
descenders; words, sentences, capitals) drawn with PIL at three times size and reduced with Lanczos. No glyph is a
Latin letter or digit; the signature is a loop curve that spells nothing.
"""
import argparse, math, os, random, time
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=""); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--tex-only", action="store_true")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

# ── what to tune ─────────────────────────────────────────────────────────────
SWM, SHM = 164.0, 232.0          # the lit screen, millimetres (portrait)
BEZ = 8.0                        # the black border under the glass
TEXP, TEXSS = 16, 3              # texture pixels per millimetre, and how many times larger it is drawn
SCREEN = 1.25                    # emission of a white screen pixel
LENS, FSTOP = 90.0, 4.0
DIST, ELEV = 0.43, math.radians(30.0)
ROT = math.radians(20.0)         # the tablet is turned, so the camera looks from its bottom left corner
GOLD_ROW = (26.0, 141.0)         # screen millimetres (x right, y down): the gold checkbox
SIGN_MID = (98.0, 172.0)         # ... and the middle of the signature
AIM = (79.0, 166.0)              # where the camera looks
PEN_TAIL, PEN_CAP = (84.0, 231.0), (184.0, 136.0)   # it crosses the plane of focus at its gold ring

# ── the form, drawn in millimetres ───────────────────────────────────────────
def arc(cx, cy, rx, ry, a0, a1, n=18):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
def flip(strokes): return [[(x, 1 - y) for x, y in s] for s in strokes]
def mirror(strokes): return [[(1 - x, y) for x, y in s] for s in strokes]

def alphabet():
    """An invented alphabet: name -> (width in x-heights, strokes, dots). x runs 0..1 across the glyph, y is in
    x-heights above the baseline (ascenders reach 1.45, descenders -0.42). Built from stems, arches, loops and bars in
    combinations that are not Latin letters or digits."""
    g = {}
    a1 = [[(1, 0), (1, 1)], arc(0.5, 0.62, 0.5, 0.38, 0, 200), [(0, 0), (0.45, 0)]]
    g["a"] = (0.58, a1, []); g["a_f"] = (0.58, flip(a1), [])
    g["pin"] = (0.50, [arc(0.5, 0.70, 0.5, 0.30, 0, 360, 28), [(0.5, 0.40), (0.5, 0)]], [])
    c1 = [[(-0.14, 1), (1.0, 1)], [(0.1, 1), (0.1, 0.42)], arc(0.55, 0.42, 0.45, 0.42, 180, 360), [(1, 0.42), (1, 0.62)]]
    g["c"] = (0.62, c1, []); g["c_f"] = (0.62, flip(c1), [])
    g["arch"] = (0.60, [[(0, 0), (0, 0.55)], arc(0.5, 0.55, 0.5, 0.45, 180, 0), [(1, 0.55), (1, 0)]], [(0.5, 0.2)])
    g["hook"] = (0.52, [[(0.3, 1), (1, 1)], [(0.3, 1), (0.3, -0.17)], arc(0.62, -0.17, 0.32, 0.25, 180, 310)], [])
    g["tall"] = (0.58, [[(1, 0), (1, 1.45)], arc(0.5, 0.6, 0.5, 0.4, 0, 180), [(0, 0.6), (0, 0)], [(-0.16, 0), (0.3, 0)]], [])
    g["step"] = (0.64, [[(0, 0.42), (0, 0.72)], arc(0.25, 0.72, 0.25, 0.28, 180, 0), [(0.5, 0.72), (0.5, 0.42)], [(0.5, 0.42), (1, 0.42)], [(1, 0.42), (1, 0)]], [])
    b1 = [[(0, 1), (1, 1)], [(1, 1), (1, 0)], [(0, 0.5), (0, 0)], [(0, 0), (0.55, 0)]]
    g["box"] = (0.56, b1, []); g["box_f"] = (0.56, flip(b1), []); g["box_m"] = (0.56, mirror(b1), [])
    g["tail"] = (0.58, [[(0, 0.55), (0, -0.24)], arc(0.27, -0.24, 0.27, 0.2, 180, 320), arc(0.5, 0.55, 0.5, 0.45, 180, 0), [(1, 0.55), (1, 0)], [(0.74, 0), (1.2, 0)]], [])
    g["flag"] = (0.56, [[(1, 0), (1, 1.45)], [(0.05, 1), (1, 1)], [(0.05, 1), (0.05, 0.5)]], [(0.05, 0.14)])
    t1 = [[(-0.1, 0), (1, 0)], [(0.25, 0), (0.25, 1)], [(0.85, 0), (0.85, 0.55)]]
    g["two"] = (0.60, t1, []); g["two_m"] = (0.60, mirror(t1), [])
    g["high"] = (0.56, [[(0, 1.45), (0.8, 1.45)], [(0, 1.45), (0, 0)], [(1, 0.5), (1, 0)], [(1, 0), (0.45, 0)]], [])
    g["thin"] = (0.30, [[(0.2, 0), (0.2, 1)]], [(1.0, 0.5)])
    return g
GLYPHS = alphabet()
G_NAMES = sorted(GLYPHS); G_CAPS = ["a", "c", "box", "two_m", "arch"]
BG, CARD, INK, GREY, RULE = (228, 232, 238), (247, 249, 252), (27, 33, 46), (104, 112, 126), (203, 208, 216)
GOLDC, GOLD_WASH, SIGN_INK = (217, 177, 59), (249, 233, 178), (22, 32, 82)

def form_image(path, specimen=None):
    from PIL import Image, ImageDraw
    S = TEXP * TEXSS
    def px(v): return v * S
    def draw_glyph(d, name, x, base, xh, col, sw, ys=1.0, ws=1.0):
        w, strokes, dots = GLYPHS[name]; r = sw * xh / 2
        for s in strokes:
            pts = [(px(x + gx * w * ws * xh), px(base - gy * ys * xh)) for gx, gy in s]
            d.line(pts, fill=col, width=max(1, int(round(px(2 * r)))), joint="curve")
            for qx, qy in (pts[0], pts[-1]): d.ellipse([qx - px(r), qy - px(r), qx + px(r), qy + px(r)], fill=col)
        for gx, gy in dots:
            qx, qy = px(x + gx * w * ws * xh), px(base - gy * ys * xh); rr = px(r * 1.25)
            d.ellipse([qx - rr, qy - rr, qx + rr, qy + rr], fill=col)
        return (w * ws + 0.26) * xh
    def text(d, rng, x0, base, x1, xh, col, sw=0.13, cap=True, words=999):
        """One line of words in the invented alphabet, from x0 to at most x1. Returns where it ended."""
        x = x0; first = cap; until_stop = rng.randint(5, 12); last = None
        for _ in range(words):
            n = rng.choice([1, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5, 6, 6, 7, 7, 8, 9, 10])
            names = []
            for i in range(n):
                nm = rng.choice(G_CAPS if (first and i == 0) else G_NAMES + ["thin"])
                while nm == last: nm = rng.choice(G_NAMES)
                names.append(nm); last = nm
            wd = sum((GLYPHS[nm][0] * (1.18 if (first and i == 0) else 1.0) + 0.26) * xh for i, nm in enumerate(names))
            if x + wd > x1: break
            for i, nm in enumerate(names):
                big = first and i == 0
                x += draw_glyph(d, nm, x, base, xh, col, sw, ys=1.42 if big else 1.0, ws=1.18 if big else 1.0)
            first = False; until_stop -= 1; r = sw * xh / 2
            if until_stop == 0:                                   # a full stop
                d.ellipse([px(x - 0.04 * xh - r * 1.3), px(base - r * 2.2), px(x - 0.04 * xh + r * 1.3), px(base + r * 0.4)], fill=col)
                x += 0.2 * xh; first = True; until_stop = rng.randint(5, 12)
            elif rng.random() < 0.09:                             # a comma
                d.line([(px(x - 0.02 * xh), px(base - r)), (px(x - 0.12 * xh), px(base + 0.3 * xh))], fill=col, width=max(1, int(px(1.7 * r))))
                x += 0.12 * xh
            x += 0.60 * xh
        return x
    def rrect(d, x0, y0, x1, y1, r, fill=None, outline=None, width=0.0):
        d.rounded_rectangle([px(x0), px(y0), px(x1), px(y1)], radius=px(r), fill=fill, outline=outline, width=int(round(px(width))))
    def tick(d, x0, y0, s, col):
        pts = [(px(x0 + s * 0.22), px(y0 + s * 0.53)), (px(x0 + s * 0.42), px(y0 + s * 0.72)), (px(x0 + s * 0.79), px(y0 + s * 0.29))]
        wd = int(px(s * 0.125)); d.line(pts, fill=col, width=wd, joint="curve")
        for qx, qy in pts: d.ellipse([qx - wd / 2, qy - wd / 2, qx + wd / 2, qy + wd / 2], fill=col)

    if specimen:                                                  # the alphabet at a size a person can check
        sp = Image.new("RGB", (int(px(150)), int(px(46))), CARD); ds = ImageDraw.Draw(sp); x = 4.0
        for nm in G_NAMES: x += draw_glyph(ds, nm, x, 16, 8.0, INK, 0.13) + 1.5
        x = 4.0
        for nm in G_CAPS: x += draw_glyph(ds, nm, x, 38, 8.0, INK, 0.13, ys=1.42, ws=1.18) + 2
        text(ds, random.Random(3), x + 6, 38, 146, 4.0, INK)
        sp.resize((sp.width // TEXSS, sp.height // TEXSS), Image.LANCZOS).save(specimen)

    rng = random.Random(11)
    im = Image.new("RGB", (int(px(SWM)), int(px(SHM))), BG); d = ImageDraw.Draw(im)
    # the browser's bar: three round controls and an address field (far from the camera, never sharp)
    d.rectangle([0, 0, px(SWM), px(12.5)], fill=(214, 219, 226)); d.line([0, px(12.5), px(SWM), px(12.5)], fill=(190, 196, 205), width=int(px(0.15)))
    for k in range(3): d.ellipse([px(8 + 7 * k), px(4.6), px(11.2 + 7 * k), px(7.8)], fill=(150, 157, 168))
    rrect(d, 34, 2.8, 138, 9.8, 3.4, fill=(243, 245, 248)); text(d, rng, 40, 7.6, 96, 1.7, GREY, cap=False, words=3)
    rrect(d, 146, 4.2, 156, 8.4, 1.0, outline=(150, 157, 168), width=0.35)
    # the form's card
    rrect(d, 9.2, 19.4, 155.2, 227.4, 3.2, fill=(206, 211, 219)); rrect(d, 9, 19, 155, 227, 3.2, fill=CARD)
    text(d, rng, 20, 35, 120, 3.7, INK, sw=0.17, words=3)                                     # the heading
    text(d, rng, 20, 43.5, 128, 1.9, GREY)
    d.line([px(20), px(48.5), px(144), px(48.5)], fill=RULE, width=int(px(0.25)))
    y = 58.0
    for rows in (3, 3):                                                                     # two short paragraphs
        for i in range(rows):
            text(d, rng, 20, y, 144 - (rng.uniform(24, 70) if i == rows - 1 else rng.uniform(0, 5)), 2.3, INK, cap=(i == 0)); y += 6.1
        y += 4.4
    # the checkbox rows; the last is the one that matters
    rows_y = (102.0, 115.0, 128.0, GOLD_ROW[1]); ends = (138, 118, 143, 112)
    for k, cy in enumerate(rows_y):
        gold = k == len(rows_y) - 1
        if gold: rrect(d, 15.5, cy - 7.4, 148.5, cy + 7.4, 2.4, fill=GOLD_WASH, outline=GOLDC, width=0.5)
        rrect(d, 21.5, cy - 4.5, 30.5, cy + 4.5, 1.7, fill=GOLDC if gold else INK); tick(d, 21.5, cy - 4.5, 9.0, (255, 255, 255))
        text(d, rng, 36, cy + 1.45, ends[k], 2.8, INK, sw=0.135)
    # the signature field
    text(d, rng, 20, 157.6, 90, 1.9, GREY, words=4)
    rrect(d, 20, 161, 144, 192, 2.6, fill=(253, 254, 255), outline=(176, 183, 194), width=0.3)
    d.line([px(28), px(185.5), px(136), px(185.5)], fill=(150, 157, 168), width=int(px(0.22)))
    pts = []                                                       # ink: loops that spell nothing
    for i in range(1400):
        t = i / 1399
        x = 38 + 62 * t + 8.6 * math.sin(2 * math.pi * 3.2 * t + 0.4) * (1 - 0.5 * t)
        yy = 176.0 - 8.4 * math.sin(2 * math.pi * 2.6 * t) * (1 - 0.35 * t) - 4.0 * math.sin(2 * math.pi * 6.1 * t) * (1 - t)
        pts.append((x, yy, t))
    for k in range(260):                                           # the stroke that underlines it, in one move
        t = k / 259; pts.append((100 + 20 * t, 179.5 - 4.5 * t + 3.2 * math.sin(t * 2.6), 1.0 + t))
    for i, (x, yy, t) in enumerate(pts):
        sp = 1.0
        if 0 < i < len(pts) - 1: sp = math.hypot(pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]) * 6.0
        ends_ = min(1.0, i / 40.0, (len(pts) - 1 - i) / 60.0 + 0.25)
        r = (0.43 - 0.15 * min(1.0, sp)) * (0.5 + 0.5 * ends_)   # a slower pen leaves a wider line
        d.ellipse([px(x - r), px(yy - r), px(x + r), px(yy + r)], fill=SIGN_INK)
    # two controls and a line of small print
    rrect(d, 20, 199, 58, 212.5, 6.7, outline=(120, 128, 142), width=0.32); text(d, rng, 29, 207.4, 52, 2.2, INK, cap=False, words=1)
    rrect(d, 92, 199, 144, 212.5, 6.7, fill=INK); text(d, rng, 104, 207.4, 136, 2.2, (245, 247, 250), cap=False, words=2)
    text(d, rng, 20, 221.4, 140, 1.6, GREY)
    im = im.resize((im.width // TEXSS, im.height // TEXSS), Image.LANCZOS)
    mask = Image.new("L", im.size, 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=3.2 * TEXP, fill=255)
    out = Image.new("RGB", im.size, (0, 0, 0)); out.paste(im, (0, 0), mask); out.save(path)

form_png = os.path.join(TEX, "form.png")
form_image(form_png, specimen=os.path.join(TEX, "specimen.png") if A.tex_only else None)
if A.tex_only: raise SystemExit(0)

import bpy, bmesh
from mathutils import Vector, Matrix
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

def box(name, size, loc, mat, bevel=0.0, rot=0.0):
    sx, sy, sz = (s / 2 for s in size)
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz), (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = add_obj(name, v, f, mat, smooth=False); o.location = loc; o.rotation_euler = (0, 0, rot)
    if bevel:
        b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = 4
        for p in o.data.polygons: p.use_smooth = True
    return o

def lathe(name, profile, mat, seg=64, axis='X'):
    """Surface of revolution of [(u, r)] about the axis; capped where r reaches 0 is left open (profiles end at r>0)."""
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

# ── materials ────────────────────────────────────────────────────────────────
def wood_mat():
    """Lacquered dark walnut: stretched noise bands for the grain, a second noise for figure, bump and a clear coat."""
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

def metal_mat(name, col, rough=0.2, scratch=0.0, nscale=900.0):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = col; b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = rough
    if scratch:
        tc = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = nscale; n.inputs["Detail"].default_value = 4.0
        L.new(tc.outputs["Object"], n.inputs["Vector"])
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

def leather_mat(name, col):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = 0.5
    tc = N.new("ShaderNodeTexCoord"); v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 900.0
    L.new(tc.outputs["Object"], v.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.35; bp.inputs["Distance"].default_value = 0.00025
    L.new(v.outputs["Distance"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def emit_mat(name, col, strength):
    m, N, L, b = new_mat(name)
    e = N.new("ShaderNodeEmission"); e.inputs["Color"].default_value = col; e.inputs["Strength"].default_value = strength
    L.new(e.outputs[0], N["Material Output"].inputs["Surface"]); return m

def glass_mat():
    """The tablet's front: the picture as emission under one sheet of polished glass. The glass carries what a used
    tablet carries: faint smears (patches of higher roughness that break the lamp's reflection up) and a little dust."""
    m, N, L, b = new_mat("screen_glass")
    tc = N.new("ShaderNodeTexCoord")
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(form_png); t.extension = 'CLIP'; t.interpolation = 'Cubic'
    L.new(tc.outputs["UV"], t.inputs["Vector"])
    b.inputs["Base Color"].default_value = (0.003, 0.003, 0.004, 1.0); b.inputs["IOR"].default_value = 1.5
    sm = N.new("ShaderNodeTexNoise"); sm.inputs["Scale"].default_value = 46.0; sm.inputs["Detail"].default_value = 5.0
    sm.inputs["Roughness"].default_value = 0.6; sm.inputs["Distortion"].default_value = 1.6
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 2.6, 1.0); mp.inputs["Rotation"].default_value = (0, 0, math.radians(35))
    L.new(tc.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], sm.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[1].default_value = 0.50; rr.inputs[2].default_value = 0.78
    rr.inputs[3].default_value = 0.016; rr.inputs[4].default_value = 0.11
    L.new(sm.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.35          # a panel dims a little seen from the side
    ang = N.new("ShaderNodeMapRange"); ang.inputs[3].default_value = SCREEN; ang.inputs[4].default_value = SCREEN * 0.72
    L.new(lw.outputs["Facing"], ang.inputs[0])
    L.new(t.outputs["Color"], b.inputs["Emission Color"]); L.new(ang.outputs[0], b.inputs["Emission Strength"])
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 700.0; vo.inputs["Randomness"].default_value = 1.0
    L.new(tc.outputs["Object"], vo.inputs["Vector"])
    near = N.new("ShaderNodeMath"); near.operation = 'LESS_THAN'; near.inputs[1].default_value = 0.05; L.new(vo.outputs["Distance"], near.inputs[0])
    sx = N.new("ShaderNodeSeparateXYZ"); L.new(vo.outputs["Color"], sx.inputs[0])
    few = N.new("ShaderNodeMath"); few.operation = 'GREATER_THAN'; few.inputs[1].default_value = 0.93; L.new(sx.outputs[0], few.inputs[0])
    dm = N.new("ShaderNodeMath"); dm.operation = 'MULTIPLY'; L.new(near.outputs[0], dm.inputs[0]); L.new(few.outputs[0], dm.inputs[1])
    df = N.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (0.55, 0.52, 0.48, 1.0)
    mx = N.new("ShaderNodeMixShader"); L.new(dm.outputs[0], mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(df.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m

GOLD = (1.0, 0.72, 0.29, 1.0)        # linear reflectance of gold
BRASS = (0.83, 0.62, 0.30, 1.0)

# ── the desk ─────────────────────────────────────────────────────────────────
add_obj("desk", [(-1.6, -1.2, 0), (1.6, -1.2, 0), (1.6, 1.8, 0), (-1.6, 1.8, 0)], [(0, 1, 2, 3)], wood_mat(), smooth=False)

# ── the tablet ───────────────────────────────────────────────────────────────
SW, SH, BZ = SWM / 1000, SHM / 1000, BEZ / 1000
BW, BH, BT = SW + 2 * BZ, SH + 2 * BZ, 0.0062            # the body
def rounded(w, h, r, seg=14):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg); pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts
tab = bpy.data.objects.new("tablet", None); sc.collection.objects.link(tab)
out = rounded(BW, BH, 0.0115); n = len(out)
verts = [(x, y, 0.0004) for x, y in out] + [(x, y, BT) for x, y in out]
faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
alu = metal_mat("alu", (0.44, 0.45, 0.47, 1.0), rough=0.34, scratch=0.07, nscale=2400.0)
body = add_obj("body", verts, faces, alu); body.parent = tab
bv = body.modifiers.new("bevel", 'BEVEL'); bv.width = 0.0011; bv.segments = 4; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(40)
body.modifiers.new("wn", 'WEIGHTED_NORMAL')
gin = rounded(BW - 0.0022, BH - 0.0022, 0.0105); GZ = BT + 0.00012
front = add_obj("front", [(x, y, GZ) for x, y in gin], [tuple(range(len(gin)))], glass_mat(), smooth=False,
                uvs=[((x + SW / 2) / SW, (y + SH / 2) / SH) for x, y in gin]); front.parent = tab
rimm, RN, RL, rb = new_mat("glass_edge"); rb.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1.0); rb.inputs["Roughness"].default_value = 0.08
edge = add_obj("glass_edge", [(x, y, BT - 0.0002) for x, y in gin] + [(x, y, GZ) for x, y in gin],
               [(i, (i + 1) % len(gin), len(gin) + (i + 1) % len(gin), len(gin) + i) for i in range(len(gin))], rimm); edge.parent = tab
tab.rotation_euler = (0, 0, ROT)
def on_tab(sx, sy, z=0.0):
    """Screen millimetres (x right, y down from the lit area's top left corner) to world, z above the glass."""
    lx, ly = (sx - SWM / 2) / 1000, (SHM / 2 - sy) / 1000; c, s = math.cos(ROT), math.sin(ROT)
    return Vector((lx * c - ly * s, lx * s + ly * c, GZ + z))
GOLD_P, SIGN_P, TGT = on_tab(*GOLD_ROW), on_tab(*SIGN_MID), on_tab(*AIM)
FOC_P = on_tab(GOLD_ROW[0] + 7.0, GOLD_ROW[1])            # between the gold box and the first mark of its label

# ── the pen: capped, black lacquer with gold trim, lying on the glass below the signature ────────────────────────
black = lacquer_mat("lacquer", "#060608"); gold = metal_mat("gold", GOLD, rough=0.12, scratch=0.03)
pen = bpy.data.objects.new("pen", None); sc.collection.objects.link(pen)
def part(name, profile, mat):
    o = lathe(name, profile, mat); o.parent = pen; return o
part("barrel", [(0.000, 0.0030), (0.002, 0.0046), (0.006, 0.0052), (0.060, 0.0058), (0.064, 0.0058)], black)
part("ring1", [(0.064, 0.0061), (0.0655, 0.0063), (0.067, 0.0061)], gold)
part("cap", [(0.067, 0.0064), (0.126, 0.0066), (0.132, 0.0060), (0.136, 0.0046), (0.138, 0.0028)], black)
part("ring2", [(0.0700, 0.0067), (0.0745, 0.0069), (0.0790, 0.0067)], gold)
part("tail", [(-0.0015, 0.0020), (0.000, 0.0031), (0.0018, 0.0046)], gold)
clip = box("clip", (0.046, 0.0034, 0.0011), (0.106, 0.0, 0.0077), gold, bevel=0.0004); clip.parent = pen
clipb = box("clip_ball", (0.005, 0.0040, 0.0022), (0.085, 0.0, 0.0070), gold, bevel=0.0009); clipb.parent = pen
p0, p1 = on_tab(*PEN_TAIL), on_tab(*PEN_CAP)
pen.location = (p0.x, p0.y, GZ + 0.0067)                 # the cap (6.6 mm) carries it: the barrel end floats 1 mm, as a capped pen does
pen.rotation_euler = (math.radians(24), math.radians(-0.45), math.atan2(p1.y - p0.y, p1.x - p0.x))

# ── what the glass reflects: a lamp's shade and a far window ─────────────────
brass = metal_mat("brass", BRASS, rough=0.28, scratch=0.08)
def lamp(loc):
    lb = lathe("lamp_base", [(0.0, 0.085), (0.004, 0.088), (0.016, 0.084), (0.022, 0.060), (0.026, 0.018), (0.68, 0.011)], brass, seg=96, axis='Z')
    lb.location = (loc[0], loc[1], 0.0)
    sh = lathe("lamp_shade", [(0.0, 0.048), (0.075, 0.034)], emit_mat("shade", (1.0, 0.58, 0.27, 1.0), 17.0), seg=96, axis='Z')
    sh.location = (loc[0], loc[1], loc[2])
lamp((TGT.x - 0.065, TGT.y + 1.20, 0.505))
book1 = box("book1", (0.17, 0.24, 0.034), (0.30, 0.52, 0.017), leather_mat("book_a", "#1b2430"), bevel=0.003, rot=math.radians(-12))
book2 = box("book2", (0.16, 0.225, 0.028), (0.305, 0.525, 0.048), leather_mat("book_b", "#3a1d14"), bevel=0.003, rot=math.radians(-4))

# ── light: a warm desk lamp, a cool window, a small warm kicker ───────────────
def area(name, col, energy, size, loc, target, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
KEY_E = 7.5
PEN_MID = (p0 + p1) / 2
key = area("key", (1.0, 0.80, 0.58), KEY_E, 0.16, (-0.30, 0.16, 0.36), tuple(PEN_MID), sy=0.10)
area("window", (0.72, 0.84, 1.0), 3.0, 0.9, (0.70, -0.30, 0.55), (0.0, -0.05, 0.0), sy=0.6)
area("kicker", (1.0, 0.72, 0.42), 0.7, 0.08, (0.32, -0.10, 0.07), tuple(PEN_MID))
wm = emit_mat("window_glow", (0.70, 0.83, 1.0, 1.0), 1.1)
for k, x in enumerate((-0.55, 0.0, 0.55)):
    box("pane%d" % k, (0.42, 0.02, 0.9), (0.35 + x, 2.3, 0.75), wm)

wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.020, 0.018, 0.016, 1.0); wd.node_tree.nodes["Background"].inputs[1].default_value = 1.0

# ── camera: a closed ellipse, keyed on every frame; the focus slides along the gold row / signature line ─────────
cam = bpy.data.cameras.new("cam"); cam.lens = LENS; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = FSTOP; cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF
    push = 0.5 - 0.5 * math.cos(ph)                                   # 0 at frame 1, 1 at frame 151
    d = DIST - 0.045 * push
    loc = TGT + Vector((0.030 * math.sin(ph) - 0.012, -d * math.cos(ELEV), d * math.sin(ELEV) - 0.012 * push))
    tgt = TGT + Vector((0.006 * math.sin(ph) - 0.004 * push, 0.003 * push, 0))
    foc = FOC_P + Vector((0.0, 0.0015 * math.sin(ph + 0.6), 0.0))    # the plane of focus always passes the gold checkbox; as the camera swings,
    # the slanted line it draws on the glass sweeps along the signature (about 4 cm of it), which is the focus slide
    view = (tgt - loc).normalized()
    return loc, (tgt - loc).to_track_quat('-Z', 'Y').to_euler(), (foc - loc).dot(view)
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

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
