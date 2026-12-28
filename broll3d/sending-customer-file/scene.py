"""sending-customer-file, Blender Cycles: a buff card customer folder leaning on an open office laptop that is sending it.

Late afternoon in an ordinary office: low sun through blinds, a desk phone, a tray of papers, more desks behind. No people.
Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything that moves is a pure function of the
frame number:
  - on the screen a drawn folder slides along a line and off the left edge while a thin line fills; the next one is there
    8 frames later (two folders a loop);
  - a corner of the top sheet lifts in moving air and settles, twice;
  - the bands of sun that come through the blinds move slowly up and down;
  - the camera makes one small closed ellipse.
Gold appears once: the brass binder clip that holds the photo.

  python scene.py --out out/still --start 62 --end 62 --samples 64 --threads 4
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.

Units are metres, at real size. The desk top is z = 0, x to the right, y away from the lens. No texture files, logos or
letters. Marks are plain upright strokes and dots; the photo is a blank grey silhouette.
"""
import argparse, math, os, random, time
import bpy
import numpy as np
from mathutils import Vector, Matrix
from PIL import Image, ImageDraw, ImageFilter

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true")
ap.add_argument("--border", default="", help="x0,x1,y0,y1 as fractions, y from the bottom: render only this part")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, TAU = 30, 300, 2 * math.pi
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── shader helpers ───────────────────────────────────────────────────────────
def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
def noise(N, L, vec, scale, detail=2.0, rough=0.5):
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
    L.new(vec, n.inputs["Vector"]); return n.outputs["Fac"]
def rng(N, L, src, a, b, c, d):
    m = N.new("ShaderNodeMapRange")
    for i, v in enumerate((a, b, c, d)): m.inputs[i + 1].default_value = v
    L.new(src, m.inputs[0]); return m.outputs[0]
def mth(N, L, op, a, b=None):
    m = N.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[0]
def mix(N, L, fac, a, b):
    m = N.new("ShaderNodeMix"); m.data_type = 'RGBA'
    for s, v in ((0, fac), (6, a), (7, b)):
        if isinstance(v, (int, float, list)): m.inputs[s].default_value = v
        else: L.new(v, m.inputs[s])
    return m.outputs[2]
def bump(N, L, b, h, dist, strength=0.6, prev=None):
    n = N.new("ShaderNodeBump"); n.inputs["Strength"].default_value = strength; n.inputs["Distance"].default_value = dist; L.new(h, n.inputs["Height"])
    if prev: L.new(prev, n.inputs["Normal"])
    L.new(n.outputs[0], b.inputs["Normal"]); return n.outputs[0]
def ocoord(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def scaled(N, L, P, s, rot=0.0):
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = s; mp.inputs["Rotation"].default_value = (0, 0, rot); L.new(P, mp.inputs[0]); return mp.outputs[0]
def sep(N, L, v): s = N.new("ShaderNodeSeparateXYZ"); L.new(v, s.inputs[0]); return s.outputs
def cxyz(N, L, *v):
    c = N.new("ShaderNodeCombineXYZ")
    for i, a in enumerate(v):
        if isinstance(a, (int, float)): c.inputs[i].default_value = a
        else: L.new(a, c.inputs[i])
    return c.outputs[0]
def attr(N, n, out="Fac"): a = N.new("ShaderNodeAttribute"); a.attribute_name = n; return a.outputs[out]
def image(N, L, arr, name, vec, linear=True, ext='CLIP'):
    h, w = arr.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False); im.colorspace_settings.name = 'Non-Color' if linear else 'sRGB'
    a = np.ones((h, w, 4), np.float32); a[..., :3] = arr.astype(np.float32) / 255; im.pixels.foreach_set(a[::-1].ravel()); im.update(); im.pack()
    t = N.new("ShaderNodeTexImage"); t.image = im; t.extension = ext; t.interpolation = 'Cubic' if linear else 'Linear'; L.new(vec, t.inputs[0]); return t.outputs[0]

# ── the used counter top: fine scratches, painted once, 0.4 mm a pixel ──
CX0, CX1, CY0, CY1 = -1.0, 1.0, -0.62, 0.42
def counter_marks():
    k = 2500; w, h = int((CX1 - CX0) * k), int((CY1 - CY0) * k); r = random.Random(11); im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im)
    for i in range(520):
        x, y = r.uniform(0, w), r.uniform(0, h); l = r.choice((30, 45, 70, 120, 210)) * r.uniform(.6, 1.4); a = r.gauss(0, .55) if r.random() < .7 else r.uniform(0, math.pi); b = r.gauss(0, .10); pts = []
        for q in range(9): t = q / 8; pts.append((x + l * t * math.cos(a + b * t), y + l * t * math.sin(a + b * t)))
        d.line(pts, fill=r.choice((40, 60, 80, 110, 160)), width=1)
    im = im.filter(ImageFilter.GaussianBlur(.6)); return np.stack([np.asarray(im)] * 3, -1)
def oak(name, dark, light, hero=False, rough=0.42, plank=0.105):
    """Oiled oak. 'st' = metres along the grain, metres across, a number of its own for each board."""
    m, N, L, b = new_mat(name); s, t, q = sep(N, L, attr(N, "st", "Vector")); pid = mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', t, plank)); wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '2D'; L.new(cxyz(N, L, pid, mth(N, L, 'FLOOR', mth(N, L, 'MULTIPLY', q, 7.0))), wn.inputs["Vector"]); rnd = wn.outputs["Value"]
    s2 = mth(N, L, 'ADD', s, mth(N, L, 'MULTIPLY', rnd, 37.0)); Q = cxyz(N, L, s2, t, mth(N, L, 'MULTIPLY', q, 3.1))
    warp = noise(N, L, scaled(N, L, Q, (1.1, 6.0, 1)), 1.3, 2.0, 0.5); ring = noise(N, L, cxyz(N, L, mth(N, L, 'MULTIPLY', s2, 0.9), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', t, 95.0), mth(N, L, 'MULTIPLY', warp, 7.0)), rnd), 1.0, 3.0, 0.62)
    c = mix(N, L, rng(N, L, ring, 0.32, 0.68, 0.0, 1.0), lin(dark), lin(light)); c = mix(N, L, rng(N, L, rnd, 0, 1, 0.0, 0.38), c, lin(dark))
    if hero:
        pore = rng(N, L, noise(N, L, scaled(N, L, Q, (1, 26.0, 1)), 85.0, 1.0, 0.5), 0.60, 0.70, 0.0, 1.0); fine = noise(N, L, scaled(N, L, Q, (1, 40.0, 1)), 38.0, 3.0, 0.65); c = mix(N, L, rng(N, L, fine, 0.35, 0.68, 0.0, 0.45), c, lin(dark)); c = mix(N, L, mth(N, L, 'MULTIPLY', pore, 0.55), c, lin("#1c120a"))
        fleck = rng(N, L, noise(N, L, scaled(N, L, Q, (1, 5.0, 1), 0.10), 42.0, 1.0, 0.4), 0.66, 0.74, 0.0, 0.30); c = mix(N, L, fleck, c, lin("#b08e64"))
        f_ = mth(N, L, 'FRACT', mth(N, L, 'DIVIDE', t, plank)); jt = rng(N, L, mth(N, L, 'MINIMUM', f_, mth(N, L, 'SUBTRACT', 1.0, f_)), 0.0, 0.006, 1.0, 0.0); c = mix(N, L, mth(N, L, 'MULTIPLY', jt, 0.8), c, lin("#120b06"))
        uv = cxyz(N, L, mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', s, CX0), CX1 - CX0), mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', t, CY0 + 2), CY1 - CY0), 0.0); scr = sep(N, L, image(N, L, counter_marks(), "marks", uv))[0]
        grime = rng(N, L, noise(N, L, Q, 14.0, 4.0, 0.65), 0.52, 0.72, 0.0, 0.30); c = mix(N, L, grime, c, lin("#2a1b0f")); c = mix(N, L, mth(N, L, 'MULTIPLY', scr, 0.55), c, lin("#c0a27a"))
        smear = rng(N, L, noise(N, L, scaled(N, L, Q, (1, 2.0, 1), .3), 7.0, 4.0, 0.6), 0.38, 0.66, 0.0, 0.15); L.new(mth(N, L, 'ADD', mth(N, L, 'ADD', 0.36, smear), mth(N, L, 'MULTIPLY', scr, 0.15)), b.inputs["Roughness"])
        hgt = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', pore, -0.12), mth(N, L, 'MULTIPLY', scr, -0.25)); hgt = mth(N, L, 'ADD', hgt, mth(N, L, 'MULTIPLY', jt, -0.8)); hgt = mth(N, L, 'ADD', hgt, mth(N, L, 'MULTIPLY', noise(N, L, scaled(N, L, Q, (1, 4.0, 1)), 8.0, 2.0, 0.5), 1.2)); bump(N, L, b, hgt, 0.00030, 0.9); b.inputs["Specular IOR Level"].default_value = 0.40
    else: b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = 0.25
    L.new(c, b.inputs["Base Color"]); return m
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
# ── unreadable writing: plain upright strokes and dots, one weight, straight lines, one pitch ──
def strokes(d, x0, x1, y, pitch, hgt, w, ink, r, fill=1.0):
    x = x0; end = x0 + (x1 - x0) * fill
    while x < end:
        for _ in range(r.randrange(2, 9)):
            if x > end: break
            h_ = hgt * r.choice((.55, .55, .55, .55, 1.0))
            d.line([(x, y), (x, y - h_)], fill=ink, width=w); x += pitch
        if r.random() < .16: d.ellipse((x - w * .7, y - w * 1.4, x + w * .7, y), fill=ink)
        x += pitch * 1.5

def speck(N, L, P, c, r, amount=.4, scale=1100.0):
    d = rng(N, L, noise(N, L, P, scale, 1.0, .5), .735, .77, 0, amount); return mix(N, L, d, c, lin("#a39c8d")), mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', d, .5))
def alu():
    """Bead-blasted aluminium, handled: broad faint smears, brighter where wrists rub it, a little dust."""
    m, N, L, b = new_mat("alu"); P = ocoord(N); b.inputs["Metallic"].default_value = .95; sm = rng(N, L, noise(N, L, scaled(N, L, P, (1, 1.7, 1), .5), 15.0, 4.0, .6), .40, .68, 0, 1); c = mix(N, L, mth(N, L, 'MULTIPLY', sm, .35), lin("#83868a"), lin("#5e5c58"))
    c, r = speck(N, L, P, c, mth(N, L, 'ADD', .34, mth(N, L, 'MULTIPLY', sm, .12)), .4); L.new(c, b.inputs["Base Color"]); L.new(r, b.inputs["Roughness"]); bump(N, L, b, noise(N, L, P, 4200.0, 1.0, .5), .000007, .35); return m
def keys():
    m, N, L, b = new_mat("keycap"); P = ocoord(N); sm = rng(N, L, noise(N, L, P, 55.0, 3.0, .6), .40, .66, 0, 1); c, r = speck(N, L, P, lin("#141517") and mix(N, L, sm, lin("#1f2123"), lin("#292b2d")), rng(N, L, sm, 0, 1, .52, .36), .35, 900.0); L.new(c, b.inputs["Base Color"]); L.new(r, b.inputs["Roughness"]); bump(N, L, b, noise(N, L, P, 3800.0, 1.0, .5), .000006, .3); return m
def soft(h):
    """The same outline with rounded corners (three rounds of corner cutting; the ends stay)."""
    for _ in range(3): h = [h[0]] + [((a[0] * p + b[0] * (1 - p)), (a[1] * p + b[1] * (1 - p))) for a, b in zip(h, h[1:]) for p in (.75, .25)] + [h[-1]]
    return h
# ── paper, card, print ───────────────────────────────────────────────────────
W_F, H_F, G_F, LEAN = .305, .228, .011, 50.0                                 # folder: width, height of a cover, gusset at the fold, lean of the back cover
TAB0, TAB1, TABH = .212, .288, .0135                                        # the tab: from, to, height
def card_hero():
    """Buff manila card, used for years: fibres, rubbed pale edges with a dark line of handling dirt, creases, broad faint smears."""
    m, N, L, b = new_mat("buff_card"); st = attr(N, "st", "Vector"); P = scaled(N, L, st, (1, 1, 0)); e = attr(N, "edge"); fib = noise(N, L, scaled(N, L, P, (1, 3.2, 1), .4), 900.0, 3.0, .65); big = noise(N, L, P, 13.0, 4.0, .62); mid = noise(N, L, P, 120.0, 3.0, .6)
    c = mix(N, L, rng(N, L, big, .32, .68, 0, 1), lin("#9c8763"), lin("#ae9a76")); c = mix(N, L, rng(N, L, fib, .34, .68, .42, 0), c, lin("#84704f")); st_ = rng(N, L, noise(N, L, scaled(N, L, P, (1, 1.5, 1), .7), 7.0, 5.0, .7), .50, .66, 0, .42); c = mix(N, L, st_, c, lin("#7f6a49")); sp = rng(N, L, noise(N, L, P, 1500.0, 1.0, .5), .72, .76, 0, .5); c = mix(N, L, sp, c, lin("#6d5535"))
    dirt = mth(N, L, 'MULTIPLY', rng(N, L, e, .10, .75, 0, 1), rng(N, L, noise(N, L, P, 34.0, 4.0, .65), .40, .66, .10, .75)); c = mix(N, L, dirt, c, lin("#6b5237"))                           # handling: darker toward the edges, in patches
    j = mth(N, L, 'ADD', e, mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', noise(N, L, P, 60.0, 5.0, .75), .5), 1.5)); rub = rng(N, L, j, .84, 1.12, 0, .85); c = mix(N, L, rub, c, lin("#d3c09c"))                                    # the skin is worn off at the very edge
    cr = attr(N, "crease"); cr = mth(N, L, 'MULTIPLY', cr, rng(N, L, mid, .35, .6, .35, 1)); c = mix(N, L, mth(N, L, 'MULTIPLY', cr, .7), c, lin("#cdb892"))
    L.new(c, b.inputs["Base Color"]); L.new(rng(N, L, big, .35, .68, .60, .74), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = .28
    n1 = bump(N, L, b, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', big, 2.0), mid), .00035, .45); bump(N, L, b, fib, .00006, .45, n1); return m
def paper(name, arr=None, col="#b9b3a3", thin=.16):
    m, N, L, b = new_mat(name); uv = N.new("ShaderNodeUVMap").outputs[0]; n = noise(N, L, scaled(N, L, uv, (1.4, 1, 1)), 3.5, 4.0, .6); t = image(N, L, arr, name, uv, False, 'EXTEND') if arr is not None else lin(col); c = mix(N, L, rng(N, L, n, .4, .8, 0, .22), t, lin("#8f8468")); L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .8; b.inputs["Specular IOR Level"].default_value = .22; bump(N, L, b, n, .0016, .3)
    tl = N.new("ShaderNodeBsdfTranslucent"); L.new(c, tl.inputs[0]); mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = thin; L.new(b.outputs[0], mx.inputs[1]); L.new(tl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
PW, PH = .268, .196                                                         # the sheets, landscape, punched along the top
def form(seed, photo=True, stock=(186, 181, 167)):
    """A customer form that says nothing: a heading, ruled boxes, pairs of short label and longer entry, all plain strokes."""
    k = 9; w, h = int(PW * 1000 * k), int(PH * 1000 * k); r = random.Random(seed); im = Image.new("RGB", (w, h), stock); d = ImageDraw.Draw(im); I, D, Ln = (44, 47, 54), (92, 94, 98), (112, 111, 106); mm = lambda v: int(round(v * k))
    strokes(d, mm(116), mm(196), mm(30), 19, 44, 8, I, r, 1); strokes(d, mm(116), mm(170), mm(38.5), 14, 24, 5, D, r, 1); x0 = 90 if photo else 14
    for i in range(3):
        y = 50 + i * 12.5; strokes(d, mm(x0), mm(x0 + 24), mm(y), 13, 22, 5, D, r, r.uniform(.6, 1)); strokes(d, mm(x0 + 34), mm(250), mm(y), 17, 34, 7, I, r, r.uniform(.45, .95)); d.line([(mm(x0 + 32), mm(y + 2.6)), (mm(254), mm(y + 2.6))], fill=Ln, width=6)
    y0, rh = 86, 11.6
    for i in range(9): d.line([(mm(14), mm(y0 + i * rh)), (mm(254), mm(y0 + i * rh))], fill=Ln, width=9 if i in (0, 1, 8) else 6)
    for x in (14, 78, 170, 254): d.line([(mm(x), mm(y0)), (mm(x), mm(y0 + 8 * rh))], fill=Ln, width=7)
    d.rectangle((mm(14), mm(y0), mm(254), mm(y0 + rh)), fill=tuple(int(q * .86) for q in stock), outline=Ln, width=5)
    for i in range(8):
        y = y0 + i * rh + 8.0; c, q, hh = (D, 13, 22) if i else (I, 14, 26)
        strokes(d, mm(17), mm(72), mm(y), q, hh, 5, c, r, r.uniform(.5, .95)); strokes(d, mm(82), mm(164), mm(y), 16 if i else 14, 30 if i else 26, 6, I, r, r.uniform(.45, .95)); strokes(d, mm(174), mm(248), mm(y), 16 if i else 14, 30 if i else 26, 6, I, r, r.uniform(.3, .85))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(.9)))
def portrait():
    """A passport-size photo with nobody in it: a flat grey head and shoulders on a pale ground, white border."""
    w, h = 760, 1040; im = Image.new("RGB", (w, h), (176, 176, 170)); d = ImageDraw.Draw(im); d.rectangle((44, 44, w - 44, h - 44), fill=(122, 134, 140)); s = Image.new("L", (w, h), 0); q = ImageDraw.Draw(s); c = w / 2
    q.ellipse((c - 132, 330, c + 132, 672), fill=255); q.rounded_rectangle((c - 62, 600, c + 62, 800), 30, fill=255); q.rounded_rectangle((c - 268, 762, c + 268, h + 260), 190, fill=255); s = np.asarray(s.filter(ImageFilter.GaussianBlur(3)), np.float32) / 255; mk = Image.new("L", (w, h), 0); ImageDraw.Draw(mk).rectangle((44, 44, w - 44, h - 44), fill=255); s = s * np.asarray(mk, np.float32) / 255
    a = np.asarray(im, np.float32); return a * (1 - s[..., None]) + np.array([62, 69, 74], np.float32) * s[..., None]
def label():
    w, h = 1240, 190; r = random.Random(9); im = Image.new("RGB", (w, h), (126, 132, 124)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, 26), fill=(66, 92, 98)); strokes(d, 60, 1080, 142, 24, 66, 10, (34, 38, 42), r, .9); return np.asarray(im.filter(ImageFilter.GaussianBlur(1)))
def brass():
    """Spring brass, one even tone, slightly tarnished: darker only in the bends and at the pinch ('edge')."""
    m, N, L, b = new_mat("brass"); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0; t = rng(N, L, attr(N, "edge"), .1, 1.0, 0, .75); L.new(mix(N, L, t, lin("#d89f4c"), lin("#573d1a")), b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', .27, mth(N, L, 'MULTIPLY', t, .22)), b.inputs["Roughness"]); return m

# ── the screen: one drawn folder slides off along a line, a thin line fills, the next is there 8 frames later ──
SWM, SHM = 289.0, 181.0; IX, IW, IH = 196.0, 92.0, 104.0                       # lit panel (mm); the folder's place (its middle), size of its tile
TRK, BAR0, BAR1, BARY, ISC = 78.0, 40.0, 249.0, 155.0, 1.32
def screen_maps():
    k = 7; w, h = int(SWM * k), int(SHM * k); r = random.Random(3); mm = lambda *v: tuple(int(round(q * k)) for q in v); im = Image.new("RGB", (w, h), (17, 23, 27)); d = ImageDraw.Draw(im)
    d.rectangle(mm(0, 0, SWM, 13), fill=(28, 37, 42)); strokes(d, 10 * k, 62 * k, int(9.3 * k), 17, 32, 6, (112, 124, 130), r, 1); strokes(d, 240 * k, 276 * k, int(9.3 * k), 17, 32, 6, (84, 95, 101), r, 1)
    for i in range(37):                                                     # the way out: a row of short dashes to the left edge
        x = 4 + i * 8.0
        if x < 284: d.rounded_rectangle(mm(x, TRK - .7, x + 4.2, TRK + .7), 5, fill=(58, 72, 79))
    d.rounded_rectangle(mm(BAR0, BARY - 1.1, BAR1, BARY + 1.1), 7, fill=(47, 58, 64)); strokes(d, BAR0 * k, 96 * k, int(168.5 * k), 17, 32, 6, (96, 108, 114), r, 1); strokes(d, 222 * k, 249 * k, int(168.5 * k), 17, 32, 6, (96, 108, 114), r, 1)
    k = 9; tw, th = int(IW * k), int(IH * k); t = Image.new("RGB", (tw, th), (0, 0, 0)); a = Image.new("L", (tw, th), 0)
    def part(fn, col): q = Image.new("L", (tw, th), 0); fn(ImageDraw.Draw(q)); q = q.filter(ImageFilter.GaussianBlur(1.2)); t.paste(Image.new("RGB", (tw, th), col), (0, 0), q); a.paste(255, (0, 0), q)
    part(lambda q: q.rounded_rectangle(mm(6, 4, 86, 74), 40, fill=255), (17, 23, 27))                                                         # it covers the dashes behind it
    part(lambda q: (q.rounded_rectangle(mm(12, 17, 80, 66), 22, fill=255), q.polygon([mm(48, 22), mm(51, 10), mm(74, 10), mm(77, 22)], fill=255)), (128, 103, 66))   # back cover with its tab, on the same side as the real one
    part(lambda q: q.rectangle(mm(16.5, 20, 75.5, 60), fill=255), (172, 172, 162))
    for i in range(2): part(lambda q: q.rectangle(mm(22, 23.5 + i * 4, 60 - i * 12, 24.7 + i * 4), fill=255), (104, 110, 112))
    part(lambda q: q.rounded_rectangle(mm(12, 32, 80, 66), 22, fill=255), (178, 146, 96)); q = Image.new("L", (tw, th), 0); strokes(ImageDraw.Draw(q), 14 * k, 78 * k, 90 * k, 21, 44, 9, 255, random.Random(8), 1); t.paste(Image.new("RGB", (tw, th), (150, 163, 168)), (0, 0), q); a.paste(255, (0, 0), q)
    return np.asarray(im.filter(ImageFilter.GaussianBlur(1))), np.asarray(t), np.stack([np.asarray(a)] * 3, -1)
SCR = []; SCR_E = .88
def screen_mat():
    m, N, L, b = new_mat("screen"); m.cycles.emission_sampling = 'FRONT'; bg, ic, al = screen_maps(); uv = N.new("ShaderNodeUVMap").outputs[0]; u = sep(N, L, uv); x, y = mth(N, L, 'MULTIPLY', u[0], SWM), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', 1.0, u[1]), SHM); go, fill, show = (N.new("ShaderNodeValue") for _ in range(3)); SCR.extend((go, fill, show))
    ty = TRK - 42.0 * ISC; v = cxyz(N, L, mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', x, mth(N, L, 'SUBTRACT', IX - IW * ISC / 2, go.outputs[0])), IW * ISC), mth(N, L, 'SUBTRACT', 1.0, mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', y, ty), IH * ISC)), 0.0)
    f = mth(N, L, 'MULTIPLY', image(N, L, al, "tile_a", v), show.outputs[0]); c = mix(N, L, f, image(N, L, bg, "scr_bg", uv, False), image(N, L, ic, "tile", v, False))
    by = mth(N, L, 'LESS_THAN', mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', y, BARY)), 1.1); on = mth(N, L, 'MULTIPLY', mth(N, L, 'GREATER_THAN', x, BAR0), mth(N, L, 'LESS_THAN', x, fill.outputs[0])); c = mix(N, L, mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', by, on), show.outputs[0]), c, lin("#a9bcc2"))
    L.new(c, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = SCR_E; P = ocoord(N); b.inputs["Base Color"].default_value = lin("#060708"); L.new(rng(N, L, noise(N, L, scaled(N, L, P, (1, 1, 1.6)), 9.0, 2.0, .5), .35, .70, .085, .115), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = .32; return m
def glow(name, col, s):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = lin(col); b.inputs["Emission Strength"].default_value = s; m.cycles.emission_sampling = 'NONE'; return m
def far_screen():
    """Other people's screens: a pale page and a darker side column, far out of focus."""
    m, N, L, b = new_mat("far_screen"); m.cycles.emission_sampling = 'NONE'; u = sep(N, L, N.new("ShaderNodeTexCoord").outputs["Object"]); n = noise(N, L, cxyz(N, L, mth(N, L, 'MULTIPLY', u[0], 2.0), 0.0, mth(N, L, 'MULTIPLY', u[2], 22.0)), 1.0, 1.0, .5); c = mix(N, L, rng(N, L, n, .46, .54, 0, 1), lin("#56686c"), lin("#2c3a40")); L.new(c, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = .5; b.inputs["Base Color"].default_value = (.01, .01, .01, 1); return m
def ink(name, arr, col):
    m, N, L, b = new_mat(name); t = image(N, L, arr, name, N.new("ShaderNodeUVMap").outputs[0]); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = .8; worn = rng(N, L, noise(N, L, ocoord(N), 130.0, 3.0, .6), .36, .60, .25, .80); L.new(mth(N, L, 'MULTIPLY', t, worn), b.inputs["Alpha"]); return m
def routing():
    """Printed on the inside of the cover: a small ruled table, a few rows filled in, plain strokes only."""
    w, h = 1500, 1000; r = random.Random(21); im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im); [d.line([(20, 20 + i * 136), (w - 20, 20 + i * 136)], fill=255, width=9 if i in (0, 1, 7) else 6) for i in range(8)]; [d.line([(x, 20), (x, 972)], fill=255, width=7) for x in (20, 560, 1040, w - 20)]
    for i in range(5):
        for x in (60, 600, 1080): strokes(d, x, x + 340, 20 + i * 136 + 100, 32, 78, 13, 255, r, r.uniform(.5, 1))
    return np.stack([np.asarray(im.filter(ImageFilter.GaussianBlur(1.5)))] * 3, -1)
def outside():
    """Late sky and blurred roofs behind the blinds: warm low, greyer above, a darker line of buildings."""
    m = bpy.data.materials.new("outside"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; s = sep(N, L, ocoord(N)); n = noise(N, L, scaled(N, L, ocoord(N), (1, 1, .15)), .9, 2.0, .5); c = mix(N, L, rng(N, L, s[2], -.3, 1.6, 0, 1), lin("#d9a56c"), lin("#8d9a9c")); z = mth(N, L, 'ADD', s[2], mth(N, L, 'MULTIPLY', n, -1.1)); c = mix(N, L, rng(N, L, z, -.30, -.24, 1, 0), c, lin("#4a4a46"))
    e = N.new("ShaderNodeEmission"); L.new(c, e.inputs[0]); e.inputs[1].default_value = 1.25; L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m

MATS = dict(DESK=oak("desk_veneer", "#33291f", "#6e5a43", hero=True), EDGE=plain("desk_edge", "#2a2622", .5), DESKF=oak("desk_far", "#3a2f25", "#66543f", rough=.55, plank=.6), BUFF=card_hero(), FORM=paper("form1", form(4)), FORM2=paper("form2", form(11, False, (120, 136, 134))), PAPER=paper("sheet"), PHOTO=plain("photo", "#888888", .3), LABEL=plain("label", "#888888", .7), BRASS=brass(), STAMP=ink("stamp", routing(), "#4a3f36"), STEEL=plain("steel", "#8b8d90", .30, 1.0),
    ALU=alu(), KEY=keys(), MARK=plain("key_marks", "#5d6062", .6), WELL=plain("key_well", "#08090a", .5), PAD=plain("pad", "#6b6d70", .30, .9), BEZEL=plain("bezel", "#060708", .20), RUBBER=plain("rubber", "#0c0c0c", .8), DARK=plain("slot", "#030303", .9, spec=0), SCREEN=screen_mat(),
    PHONE=plain("phone", "#1b1e20", .38), PHONEB=plain("phone_keys", "#5a5f60", .5), LCD=glow("phone_lcd", "#6d8580", .5), TRAY=plain("tray", "#23282a", .45), SHEETF=plain("paper_far", "#8d8778", .9), WALL=plain("wall", "#5b5a52", .9, spec=.2), FRAME=plain("window_frame", "#3a3c3b", .5), SLAT=plain("slat", "#8a7f6c", .55), OUT=outside(), FLOOR=plain("carpet", "#22272a", .95, spec=.1), LEG=plain("leg", "#33373a", .4, .5), MON=plain("monitor", "#111315", .4), MONS=far_screen(), CHAIR=plain("chair", "#26363b", .85), SCREENC=plain("divider", "#3c4c4e", .9), CAB=plain("cabinet", "#4b504e", .5),
    B1=plain("box1", "#3d4d58", .7), B2=plain("box2", "#6b4232", .7), B3=plain("box3", "#4f5b48", .7), B4=plain("box4", "#7b6a4e", .8), LEAF=plain("leaf", "#2c3f27", .5), POT=plain("pot", "#5b4034", .8))
for nm, fn in (("PHOTO", portrait), ("LABEL", label)): m = MATS[nm]; N, L = m.node_tree.nodes, m.node_tree.links; L.new(image(N, L, fn(), nm, N.new("ShaderNodeUVMap").outputs[0], False, 'EXTEND'), N["Principled BSDF"].inputs["Base Color"])

# ── meshes ───────────────────────────────────────────────────────────────────
R = random.Random(5)
class Kit:
    """Collects parts, one mesh in the end. Each point carries 'st' (grain coordinates) and 'edge'; each face a material."""
    def __init__(s): s.v, s.f, s.m, s.st, s.e, s.n, s.uv = [], [], [], [], [], [], {}; s.T = Matrix.Identity(4)
    def add(s, v, f, mat, st=None, edge=None, uv=None):
        n0 = len(s.v); s.v += [tuple(s.T @ Vector(p)) for p in v]; s.st += list(st) if st is not None else [(p[0], p[1] + p[2], .5) for p in v]; s.e += list(edge) if edge is not None else [0.0] * len(v)
        if uv is not None: s.uv.update({n0 + i: q for i, q in enumerate(uv)})
        s.f += [tuple(n0 + i for i in q) for q in f]; s.n += [mat] * len(f)
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=.003, grain=0):
        lo, hi = (x0, y0, z0), (x1, y1, z1); c = min(c, *[(b - a) * .45 for a, b in zip(lo, hi)]); v, ix = [], {}
        for a in (0, 1):
            for b in (0, 1):
                for g in (0, 1):
                    for d in range(3):
                        p = [(lo, hi)[k][i] for i, k in enumerate((a, b, g))]
                        for i, k in enumerate((a, b, g)):
                            if i != d: p[i] += c if k == 0 else -c
                        ix[a, b, g, d] = len(v); v.append(p)
        f = []
        for d in range(3):
            o = [i for i in range(3) if i != d]
            for k in (0, 1):
                q = []
                for u, w in ((0, 0), (1, 0), (1, 1), (0, 1)): t = [0, 0, 0]; t[d] = k; t[o[0]] = u; t[o[1]] = w; q.append(ix[(*t, d)])
                f.append(q)
            for u in (0, 1):
                for w in (0, 1):
                    t0, t1 = [0, 0, 0], [0, 0, 0]; t1[d] = 1
                    for t in (t0, t1): t[o[0]] = u; t[o[1]] = w
                    f.append([ix[(*t0, o[0])], ix[(*t1, o[0])], ix[(*t1, o[1])], ix[(*t0, o[1])]])
        for a in (0, 1):
            for b in (0, 1):
                for g in (0, 1): f.append([ix[a, b, g, d] for d in range(3)])
        q = R.random(); o = [i for i in range(3) if i != grain]; s.add(v, f, mat, [(p[grain] + 9 * q, p[o[0]] + p[o[1]] + 3 * q, q) for p in v])
    def lathe(s, prof, mat, seg=48, edge=None):
        a = np.arange(seg) * TAU / seg; v = [(r * math.cos(t), r * math.sin(t), z) for z, r in prof for t in a]; e = [x for x in (edge or [0] * len(prof)) for _ in a]
        s.add(v, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(prof) - 1) for k in range(seg)] + [tuple(range(seg))[::-1], tuple(range((len(prof) - 1) * seg, len(prof) * seg))], mat, edge=e)
    def tube(s, pts, r, mat, seg=10):
        P = [Vector(p) for p in pts]; v, nr = [], None
        for i, p in enumerate(P):
            t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); v += [tuple(p + nr * math.cos(k * TAU / seg) * r + bn * math.sin(k * TAU / seg) * r) for k in range(seg)]
        s.add(v, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(P) - 1) for k in range(seg)] + [tuple(range(seg))[::-1], tuple(range(len(v) - seg, len(v)))], mat)
    def rslab(s, w, d, r, z0, z1, mat, c=.0012, seg=8, cy=None):
        """A slab with round corners (radius r) and a small round-over c at top and bottom, centred on x and y."""
        def ring(o, z): return [(sx * (w / 2 - r) + (r - o) * math.cos(a), sy * (d / 2 - r) + (r - o) * math.sin(a), z) for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in np.linspace(a0 * math.pi / 2, (a0 + 1) * math.pi / 2, seg)]
        lv = [(c * (1 - math.sin(t)), z0 + c * (1 - math.cos(t))) for t in np.linspace(0, math.pi / 2, 4)] + [(c * (1 - math.cos(t)), z1 - c * (1 - math.sin(t))) for t in np.linspace(0, math.pi / 2, 4)]; m = seg * 4
        v = [p for o, z in lv for p in ring(o, z)]; s.add(v, [(i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k) for i in range(len(lv) - 1) for k in range(m)] + [tuple(range(m))[::-1], tuple(range(len(v) - m, len(v)))], mat)
    def obj(s, name, angle=38):
        import bmesh
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); ms = sorted(set(s.n)); [me.materials.append(MATS[k]) for k in ms]; me.polygons.foreach_set("material_index", [ms.index(k) for k in s.n]); me["mats"] = ms
        me.attributes.new("st", 'FLOAT_VECTOR', 'POINT').data.foreach_set("vector", np.asarray(s.st, np.float32).ravel()); me.attributes.new("edge", 'FLOAT', 'POINT').data.foreach_set("value", np.asarray(s.e, np.float32))
        if s.uv:
            ul = me.uv_layers.new(name="UVMap"); li = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li); ul.data.foreach_set("uv", np.array([s.uv.get(int(i), (0, 0)) for i in li], np.float32).ravel())
        b = bmesh.new(); b.from_mesh(me); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(me); b.free()
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.set_sharp_from_angle(angle=math.radians(angle)); me.update(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o

def grid(k, fn, nu, nv, mat, st=None):
    k.add([fn(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)], [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)], mat)
rad = math.radians; T3 = lambda x, y=None, z=0.0: Matrix.Translation(x if y is None else (x, y, z)); RZ = lambda a: Matrix.Rotation(rad(a), 4, 'Z'); RX = lambda a: Matrix.Rotation(rad(a), 4, 'X'); RY = lambda a: Matrix.Rotation(rad(a), 4, 'Y')

def curve(P, n=60):
    """A smooth path through points (Catmull-Rom)."""
    P = [Vector(p) for p in P]; P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]; o = []
    for i in range(1, len(P) - 2):
        for q in range(n): t = q / n; a, b, c, d = P[i - 1:i + 3]; o.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return o + [P[-2]]

# ── the laptop: invented, grey aluminium, no mark on it ──────────────────────
LP = Kit(); LW, LD, LH, LID = .310, .218, .0102, 72; LP.rslab(LW, LD, .011, .0022, .0022 + LH, "ALU", .0016, 10); zt = .0022 + LH; Z0 = Matrix.Identity(4)
for sx in (-1, 1):
    for sy in (-1, 1): LP.T = T3(sx * .128, sy * .088); LP.lathe([(0, .006), (.0024, .0065)], "RUBBER", 20)
LP.T = Z0; LP.box(-.1355, .1355, -.0165, .0885, zt - .001, zt + .00012, "WELL", .0001); LP.T = T3(0, -.0655); LP.rslab(.118, .070, .004, zt - .001, zt + .0002, "PAD", .0001)
ROWS = [[1] * 14, [1] * 14, [1.5] + [1] * 11 + [1.5], [1.75] + [1] * 10 + [2.25], [2.25] + [1] * 9 + [2.75], [1, 1, 1, 1.25, 5.5, 1.25, 1, 1, 1]]; rk_ = random.Random(2)
for j, row in enumerate(ROWS):
    y = .0800 - j * .0174; q = 14.0 / sum(row) * .0191; x = -7 * .0191; hy = .0052 if j == 0 else .0074
    for w in row:
        cx = x + w * q / 2; ww = w * q - .0024; LP.T = T3(cx, y); LP.rslab(ww, hy * 2, .0016, zt - .0004, zt + .0013, "KEY", .00035, 5)
        if w < 2.5:                                                         # legends: one or two upright strokes, never a letter
            for s_ in range(rk_.choice((1, 2, 2, 3))): LP.box(-.0016 + s_ * .0014 - (ww / 2 - .0062 if w > 1.2 else 0), -.0011 + s_ * .0014 - (ww / 2 - .0062 if w > 1.2 else 0), -.0014, .0014 if s_ % 2 == 0 else .0004, zt + .00129, zt + .00133, "MARK", .00001)
        x += w * q
LP.T = Z0
for sx in (-1, 1):                                                          # speaker holes beside the keys, large enough not to shimmer
    for i in range(16): LP.T = T3(sx * .1445, -.012 + i * .0062); LP.lathe([(zt - .001, .0009), (zt + .00005, .0009)], "DARK", 10)
hinge = T3(0, LD / 2 - .006, zt + .0008); LP.T = hinge @ T3(-.108, 0) @ RY(90); LP.lathe([(0, .0034), (.0005, .0040), (.2155, .0040), (.216, .0034)], "WELL", 20)
LM = hinge @ RX(LID) @ T3(0, (LD - .010) / 2 + .0008); LH2 = LD - .010; LP.T = LM; LP.rslab(LW, LH2, .011, -.0046, 0.0, "ALU", .0013, 10); LP.rslab(LW - .0035, LH2 - .0035, .0095, -.0002, .0004, "RUBBER", .0002, 10); LP.rslab(LW - .0065, LH2 - .0065, .0080, .0000, .00045, "BEZEL", .0001, 10)
sw, sh = SWM / 2000, SHM / 2000; LP.T = LM; LP.add([(-sw, -sh + .003, .0006), (sw, -sh + .003, .0006), (sw, sh + .003, .0006), (-sw, sh + .003, .0006)], [(0, 1, 2, 3)], "SCREEN", uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); LP.T = LM @ T3(0, LH2 / 2 - .0052, .0003); LP.lathe([(0, .0016), (.0003, .0015)], "DARK", 16)
LP.T = T3(-LW / 2, .062, .0072); LP.box(-.0205, .001, -.0055, .0055, -.0030, .0030, "ALU", .0016); LP.box(-.030, -.0200, -.0036, .0036, -.0022, .0022, "RUBBER", .0014)          # plug and its strain relief
lap = LP.obj("laptop"); bv = lap.modifiers.new("n", 'WEIGHTED_NORMAL'); bv.keep_sharp = True

# ── the folder: one sheet of card from the front edge of its open cover, round the fold, up the leaning back cover ──
FYAW = 13.0; LYAW = -31.0; CT = .034                                          # turn of the folder, turn of the laptop, where along the folder's top edge it touches the lid
cl, sl_ = math.cos(rad(LEAN)), math.sin(rad(LEAN)); FM = T3((-.075, -.02, 0)) @ RZ(FYAW); CREASE = {}
def back(s, l, n=0.0):
    """A point on the back cover: s along it, l up it, n out from its face. It sags a little between desk and laptop."""
    n = n - .0035 * math.sin(math.pi * min(1, max(0, l / H_F))); return (s, l * cl - n * sl_, .0011 + l * sl_ + n * cl)
def top(s):
    """Height of the back cover's upper edge: rounded corners, and the tab with sloping sides."""
    r = .007; e = min(s, W_F - s); h = H_F - (r - math.sqrt(max(0, r * r - (r - e) ** 2)) if e < r else 0); t = min(1, max(0, (s - TAB0 + .008) / .010)) * min(1, max(0, (TAB1 + .008 - s) / .010)); return h + TABH * t * t * (3 - 2 * t)
def front(s):
    r = .008; e = min(s, W_F - s); return H_F - .003 - (r - math.sqrt(max(0, r * r - (r - e) ** 2)) if e < r else 0)
TH = .0010; rj = random.Random(6); JX = [rj.uniform(-1, 1) for _ in range(40)]
def wob(a, k): q = a * 260; i = int(q) % 39; f = q - int(q); return .00013 * (JX[(i + k) % 39] * (1 - f) + JX[(i + 1 + k) % 39] * f)
def card_mid(s, a):
    """a in -1..0: the open cover from its front edge to the fold; 0..1: the gusset; 1..2: the back cover, fold to top."""
    if a <= 0:
        l = -a * (front(s) + wob(s, 0)); z = .0012 + .0050 * math.sin(math.pi * min(1, l / H_F)) ** 1.0; e = max(0, l - (H_F - .050)); c1 = max(0, e / .05 + (s - W_F + .05) / .05 - 1); c0 = max(0, e / .05 + (.05 - s) / .05 - 1); return Vector((s + wob(l, 9), -G_F - l, z + .007 * c1 ** 2 + .006 * c0 ** 2)), Vector((0, 0, 1))
    if a <= 1: return Vector((s, -G_F * (1 - a), .0012)), Vector((0, 0, 1))
    l = (a - 1) * (top(s) + wob(s, 5)); c1 = max(0, (l - H_F + .03) / .03 + (.026 - s) / .026 - 1); return Vector(back(s + wob(l, 14), l, .0 + .006 * c1 ** 2)), Vector((0, -sl_, cl))
def folder():
    k = Kit(); k.T = FM; ns = 170; us = np.concatenate([[0, .0007, .002], np.linspace(.0045, W_F - .0045, ns - 5), [W_F - .002, W_F - .0007, W_F]]); e_ = lambda n: np.concatenate([[0, .003, .010], np.linspace(.024, 1, n)])
    al = np.concatenate([-1 + e_(60)[:-1], [0, .12, .5, .88], 1 + (1 - e_(70))[::-1]]); al = np.unique(np.round(al, 6)); nu, nv = len(us), len(al); V, S, E, C = [], [], [], []
    for side in (1, -1):
        for a in al:
            for s in us:
                p, n = card_mid(float(s), float(a)); top_ = (front(s) if a <= 0 else top(s)); d = min(s, W_F - s, (1 + a) * top_ if a <= 0 else 9, (2 - a) * top_ if a > 1 else 9); th = TH / 2 * min(1, .35 + d / .0012); V.append(p + n * th * side); S.append((s, a * H_F, 0)); E.append(max(0, 1 - d / .012) if d > .0016 else 1.0 + .1 * (1 - d / .0016)); f = abs(a) * H_F if a <= 0 else ((a - 1) * H_F if a > 1 else 0)
                g_ = lambda d_, w_: math.exp(-(d_ / w_) ** 2); fold_ = [g_(f - c, .0007) for c in (0, .0065, .013)]             # scored fold lines, then bends from years of use
                fold_ += [.8 * g_(H_F - f + s * 1.1 - .031, .0006)] if a <= 0 else [.7 * g_(H_F - f + (W_F - s) * .9 - .040, .0006)]
                C.append(max(fold_) if (a <= 0 or a > 1) else .5)
    F_ = []; o = nu * nv
    for j in range(nv - 1):
        for i in range(nu - 1): q = (j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i); F_ += [q, tuple(o + t for t in q[::-1])]
    for i in range(nu - 1): F_ += [(i, i + 1, o + i + 1, o + i), ((nv - 1) * nu + i, (nv - 1) * nu + i + 1, o + (nv - 1) * nu + i + 1, o + (nv - 1) * nu + i)]
    for j in range(nv - 1): F_ += [(j * nu, (j + 1) * nu, o + (j + 1) * nu, o + j * nu), (j * nu + nu - 1, (j + 1) * nu + nu - 1, o + (j + 1) * nu + nu - 1, o + j * nu + nu - 1)]
    k.add(V, F_, "BUFF", st=S, edge=E); ob = k.obj("folder", 60); ob.data.attributes.new("crease", 'FLOAT', 'POINT').data.foreach_set("value", np.asarray(C, np.float32)); return ob
fold_ob = folder(); Q = Kit(); Q.T = FM; rx, ry = 40, 30
def on_cover(s, l): p = card_mid(s, -l / front(s))[0]; return (p.x, p.y, p.z + TH / 2 + .00012)
Q.add([on_cover(.030 + .118 * i / rx, .018 + .080 * (1 - j / ry)) for j in range(ry + 1) for i in range(rx + 1)], [(j * (rx + 1) + i, j * (rx + 1) + i + 1, (j + 1) * (rx + 1) + i + 1, (j + 1) * (rx + 1) + i) for j in range(ry) for i in range(rx)], "STAMP", uv=[(i / rx, j / ry) for j in range(ry + 1) for i in range(rx + 1)]); Q.obj("stamp", 180)

# ── the sheets on their prongs; a corner of the top one lifts ──
PS, PT = (W_F - PW) / 2, H_F - .006                                          # left edge and top edge of the sheets on the back cover
def sheet(name, mat, n, ds, dl, turn, seed, nu=90, nv=70, curl=0.0):
    rs = random.Random(seed); ph = 1.3; ct, st = math.cos(rad(turn)), math.sin(rad(turn)); me = Kit(); me.T = FM; P = []; uv = []
    for j in range(nv + 1):
        for i in range(nu + 1): P.append((PW * i / nu, PH * j / nv)); uv.append((i / nu, j / nv))
    def at(c):
        out = []; D = .118
        for a, b in P:                                                      # a, b from the lower left corner
            q = D - (a + b) / math.sqrt(2) if (a + b) / math.sqrt(2) < D else 0.0; da = 0.0; nn = n + .0011 * (1 - b / PH) * (1 + math.sin(9 * a / PW + ph))
            if q > 0 and c > 1e-6: kq = c * q; da = q - math.sin(kq) / c; nn += (1 - math.cos(kq)) / c
            a2, b2 = a + da / math.sqrt(2), b + da / math.sqrt(2); x, y = a2 - PW / 2, b2 - PH; out.append(tuple(FM @ Vector(back(PS + PW / 2 + ds + x * ct - y * st, PT + dl + x * st + y * ct, nn))))
        return out
    k = Kit(); k.add(at(curl), [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)], mat, uv=uv); return k.obj(name, 180), at
for i in range(4): sheet("sheet%d" % i, "FORM2" if i == 3 else "PAPER", .0009 + .00045 * i, (-.0022, .0026, -.0008, .0016)[i], (.0006, -.0016, .0012, -.0010)[i], (.5, -.7, .3, -.45)[i], i, 40, 30, curl=(.05, .15, .25, .4)[i])
CK = [1.6, 3.8, 6.0, 8.2, 10.4, 12.6]; topsheet, top_at = sheet("top_sheet", "FORM", .0029, 0, 0, .15, 8, curl=CK[0]); topsheet.shape_key_add(name="Basis"); KEYS = []
for c in CK[1:]: kb = topsheet.shape_key_add(name="c%.1f" % c); kb.data.foreach_set("co", np.asarray(top_at(c), np.float32).ravel()); KEYS.append(kb)

# plane of the back cover as a frame: x along, y up the cover, z out of its face
def on_back(s, l, n): p = FM @ Vector(back(s, l, n)); M = (FM.to_3x3() @ Matrix(((1, 0, 0), (0, cl, -sl_), (0, sl_, cl)))).to_4x4(); M.translation = p; return M
# ── prong fastener: strip, two prongs bent inward over it, two sliding keepers ──
Q = Kit(); FC, FL = .176, PT - .0125; Q.T = on_back(FC, FL, .0034); Q.rslab(.094, .0078, .0038, 0, .0009, "STEEL", .0003, 8)
for sg in (-1, 1):
    Q.T = on_back(FC, FL, .0034) @ T3((sg * .040, 0, 0)); Q.tube([(0, 0, -.001), (0, 0, .0012), (-sg * .0008, 0, .0019), (-sg * .002, 0, .0021)], .0011, "STEEL", 10); Q.box(min(0, -sg * .026) - .0006, max(0, -sg * .026) + .0006, -.0019, .0019, .0011, .0019, "STEEL", .0003)
    Q.T = Q.T @ T3((-sg * .013, 0, 0)); Q.box(-.0042, .0042, -.0050, .0050, .0002, .0028, "STEEL", .0007)
Q.obj("fastener")
# ── the photo and its brass binder clip ──
CS = .083; PHM = on_back(CS, H_F - .004, .0044) @ RZ(-2.5); Q = Kit(); Q.T = PHM; w, h = .043, .059; gx, gy = 12, 16
fp = lambda u, v: ((u - .5) * w, -h * (1 - v), .0002 + .0022 * (1 - v) ** 2 + .0012 * (2 * u - 1) ** 2 * (1 - v)); Q.add([fp(i / gx, j / gy) for j in range(gy + 1) for i in range(gx + 1)], [(j * (gx + 1) + i, j * (gx + 1) + i + 1, (j + 1) * (gx + 1) + i + 1, (j + 1) * (gx + 1) + i) for j in range(gy) for i in range(gx)], "PHOTO", uv=[(i / gx, j / gy) for j in range(gy + 1) for i in range(gx + 1)]); ph_ = Q.obj("photo", 180); sm_ = ph_.modifiers.new("t", 'SOLIDIFY'); sm_.thickness = .0003
CM = on_back(CS + .001, H_F, .0004) @ RZ(1.5) @ Matrix.Diagonal((1.2, 1.2, 1.12, 1)); Q = Kit(); Q.T = CM; CW = .0165
mid = [(-.0125, .0056), (-.0108, .0049), (.0085, .0100), (.0108, .0098), (.0118, .0080), (.0118, -.0060), (.0108, -.0078), (.0085, -.0080), (-.0108, -.0016), (-.0125, -.0022)]
def shell(pts, t):
    """A bent strip: the outline of a path with thickness t."""
    P = [Vector((*p, 0)) for p in pts]; a, b = [], []
    for i, p in enumerate(P): d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); n = Vector((-d.y, d.x, 0)); a.append(p + n * t / 2); b.append(p - n * t / 2)
    return [(p.x, p.y) for p in a + b[::-1]]
def dense(p, n=4): o = []; [o.extend([(a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n) for t in range(n)]) for a, b in zip(p, p[1:])]; return o + [p[-1]]
md = dense(soft(mid)[::1], 1); o = shell(md, .0011); m_ = len(o); half = m_ // 2; ed = [max(math.exp(-((p[0] - .0112) / .0016) ** 2) * .55, math.exp(-((p[0] + .0118) / .0022) ** 2) * .9) for p in o]
V, E = [], []
for x, ins in ((-CW, .0003), (-CW + .0004, 0), (CW - .0004, 0), (CW, .0003)):
    cen = shell(md, .0011 - 2 * ins); V += [(x, p[0], p[1]) for p in cen]; E += [e + (.35 if ins else 0) for e in ed]
F_ = [(r_ * m_ + i, r_ * m_ + (i + 1) % m_, (r_ + 1) * m_ + (i + 1) % m_, (r_ + 1) * m_ + i) for r_ in range(3) for i in range(m_)]
for r_ in (0, 3): F_ += [(r_ * m_ + i, r_ * m_ + i + 1, r_ * m_ + m_ - 2 - i, r_ * m_ + m_ - 1 - i) for i in range(half - 1)]
Q.add(V, F_, "BRASS", edge=E)
for sgn, n0, ln in ((1, .0062, .0095), (-1, -.0030, -.0095)):                      # the rolled lip and the wire handle, left standing up
    for a, b in ((-CW, -.0125), (-.0075, .0075), (.0125, CW)): Q.tube([(a, -.0130, n0), (a + .0003, -.0130, n0), (b - .0003, -.0130, n0), (b, -.0130, n0)], .0015, "BRASS", 14)
    hp = curve([(-.0070, -.0130, n0), (-.0105, -.0128, n0 + sgn * .0004), (-.0112, -.0095, n0 + sgn * .0022), (-.0085, .0070, n0 + ln * .72), (-.0068, .0200, n0 + ln * 1.05), (-.0045, .0262, n0 + ln * 1.2), (0, .0282, n0 + ln * 1.25), (.0045, .0262, n0 + ln * 1.2), (.0068, .0200, n0 + ln * 1.05), (.0085, .0070, n0 + ln * .72), (.0112, -.0095, n0 + sgn * .0022), (.0105, -.0128, n0 + sgn * .0004), (.0070, -.0130, n0)], 8); Q.tube(hp, .00095, "BRASS", 12)
clip = Q.obj("clip", 42)
# ── label on the tab ──
Q = Kit(); Q.T = on_back((TAB0 + TAB1) / 2, H_F + TABH - .0068, .0007); Q.add([(-.031, -.0048, 0), (.031, -.0048, 0), (.031, .0047, 0), (-.031, .0047, 0)], [(0, 1, 2, 3)], "LABEL", uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); Q.obj("label")

# ── the laptop goes where its lid holds the folder's top edge ──
hc = (H_F - .002) * sl_; tl = (hc - (zt + .0008)) / math.sin(rad(LID)); lx, ly = LW / 2 - .001, LD / 2 - .006 + tl * math.cos(rad(LID)) - .0005        # the lid's right edge at that height, in the laptop's own frame
tgt = FM @ Vector(back(CT, H_F - .002, -.0008)); LAPM = T3((tgt.x, tgt.y, 0)) @ RZ(LYAW) @ T3((-lx, -ly, 0)); lap.matrix_world = LAPM
CB = Kit(); p0 = LAPM @ Vector((-LW / 2 - .029, .062, .0072)); dx = (LAPM.to_3x3() @ Vector((-1, 0, 0))); CB.tube(curve([p0, p0 + dx * .022 + Vector((0, 0, -.003)), p0 + dx * .06 + Vector((0, .02, -.0050)), (-.62, .42, .0022), (-.60, .74, .0022)], 30), .0019, "RUBBER", 12); CB.obj("cable", 180)

# ── own desk, and what stands at its back: a desk phone, letter trays ──
D_ = Kit(); D_.box(-1.2, .95, -.62, 1.02, -.025, 0, "DESK", .003); D_.st = [(x + .1, y + 2, .5) for x, y, z in D_.v]; D_.obj("desk"); D_ = Kit(); D_.box(-1.1, -1.05, -.5, .6, -.74, -.025, "LEG"); D_.box(.85, .9, -.5, .6, -.74, -.025, "LEG"); D_.obj("desk_legs")
def phone(k, M):
    """A desk phone: wedge body, handset lying in its cradle on the left, small display, rows of keys, coiled cord."""
    pr = [(-.095, .0), (-.095, .020), (.070, .098), (.095, .098), (.095, 0)]; n = len(pr); k.T = M; k.add([(x, y, z) for x in (-.095, .110) for y, z in pr], [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], "PHONE"); S_ = M @ T3((0, -.095, .020)) @ RX(math.degrees(math.atan2(.078, .165)))
    k.T = S_; k.box(-.018, .095, .122, .170, .0, .004, "PHONE", .002); k.box(-.010, .087, .128, .164, .0035, .0045, "LCD", .0005)
    for i in range(3):
        for j in range(4): k.box(-.010 + i * .024, .008 + i * .024, .020 + j * .023, .036 + j * .023, 0, .0045, "PHONEB", .0015)
    for j in range(4): k.box(.070, .092, .020 + j * .023, .034 + j * .023, 0, .004, "PHONEB", .0015)
    k.T = S_ @ T3((-.060, .092, .0)); k.box(-.020, .020, -.090, -.044, 0, .034, "PHONE", .012); k.box(-.020, .020, .044, .090, 0, .034, "PHONE", .012); k.tube([(0, -.070, .032), (0, -.035, .043), (0, .035, .043), (0, .070, .032)], .0145, "PHONE", 16)
    k.T = M; co_ = [(-.085 + .012 * math.sin(t * 1.0) * 0 - .02 * u - .035 * math.sin(math.pi * u), -.085 - .05 * math.sin(math.pi * u) + .006 * math.cos(t), .012 + .006 * math.sin(t)) for u, t in ((i / 300, i / 300 * 30 * TAU) for i in range(301))]; k.tube(co_, .0016, "PHONE", 6)
PK = Kit(); phone(PK, T3((.400, .345, 0)) @ RZ(-17)); PK.obj("desk_phone", 40)
TK = Kit(); TM_ = T3((.60, .80, 0)) @ RZ(-16); rt = random.Random(2)
for j in range(3):
    z = .006 + j * .062; TK.T = TM_; TK.box(-.125, .125, -.165, .165, z, z + .003, "TRAY", .001); TK.box(-.125, -.121, -.165, .165, z, z + .040, "TRAY", .001); TK.box(.121, .125, -.165, .165, z, z + .040, "TRAY", .001); TK.box(-.125, .125, .161, .165, z, z + .040, "TRAY", .001)
    for x in (-.119, .119): TK.box(x - .004, x + .004, -.10, -.09, z, z + .062, "LEG", .001) if j < 2 else None
    for q in range((9, 5, 12)[j]): TK.T = TM_ @ T3((rt.gauss(0, .003), rt.gauss(-.006, .005), z + .0035 + q * .0022)) @ RZ(rt.gauss(0, 1.3)); TK.box(-.105, .105, -.150, .147, 0, .0018, "B4" if q in (4, 9) else "SHEETF", .0003)
TK.obj("trays")

# ── the office behind: benches with monitors and chairs, a run of cabinets, windows with blinds ──
O = Kit(); ro = random.Random(12)
def monitor(x, y, turn, on=False, w=.54): O.T = T3((x, y, 0)) @ RZ(turn); O.box(-w / 2, w / 2, -.012, .018, .115, .115 + w * .59, "MON", .005); O.box(-w / 2 + .012, w / 2 - .012, -.0135, -.011, .130, .103 + w * .59, "MONS" if on else "DARK", .0005); O.box(-.025, .025, .018, .034, .01, .30, "LEG", .004); O.box(-.11, .11, -.07, .09, 0, .010, "LEG", .003)
def chair(x, y, turn):
    """An office chair: one curved padded back on a spine, a seat, five feet."""
    O.T = T3((x, y, 0)) @ RZ(turn); nu, nv = 24, 20; V = []
    for sd in (0, 1):
        for j in range(nv + 1):
            for i in range(nu + 1): u, v = 2 * i / nu - 1, 2 * j / nv - 1; q = (1 - .22 * v * v) ** .5; e = (1 - u ** 6) ** .5 * (1 - v ** 6) ** .5; w = .235 * (1 - .10 * v) * (1 - .10 * abs(v) ** 5); V.append((w * u, .20 + .055 * (1 - u * u) + .035 * v * v + (.032 if sd else -.032) * e, .10 + .28 * v * (1 - .05 * u ** 4)))
    n = nu + 1; m = n * (nv + 1); f = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(nv) for i in range(nu)]; O.add(V, f + [tuple(m + q for q in p[::-1]) for p in f], "CHAIR"); O.box(-.24, .24, -.26, .20, -.29, -.22, "CHAIR", .03); O.tube([(0, 0, -.68), (0, 0, -.28)], .028, "LEG", 14); O.box(-.03, .03, .27, .31, -.27, .12, "LEG", .008)
    for sx in (-1, 1): O.box(sx * .27 - .035, sx * .27 + .035, -.16, .12, -.06, -.035, "LEG", .012); O.box(sx * .27 - .015, sx * .27 + .015, -.03, .03, -.26, -.05, "LEG", .006)
    for i in range(5): a = TAU * i / 5; O.tube([(0, 0, -.66), (.3 * math.cos(a), .3 * math.sin(a), -.70)], .016, "LEG", 8)
def bench(x0, x1, y0, y1): O.T = Matrix.Identity(4); O.box(x0, x1, y0, y1, -.028, 0, "DESKF", .004); [O.box(x - .025, x + .025, y0 + .05, y1 - .05, -.74, -.028, "LEG", .004) for x in (x0 + .08, (x0 + x1) / 2, x1 - .08)]
O.T = Matrix.Identity(4); O.box(-8, 8, -3, 9, -.78, -.74, "FLOOR")
bench(-2.6, 2.3, 2.55, 3.30); monitor(-.98, 3.02, 24, True, .50); chair(1.20, 2.35, 150)
O.T = T3((.12, 2.85, 0)) @ RZ(-20); O.box(-.16, .16, -.11, .11, .004, .018, "LEG", .003); O.T = O.T @ T3((0, .108, .018)) @ RX(72); O.box(-.16, .16, 0, .21, -.006, 0, "LEG", .003); O.box(-.150, .150, .010, .200, .0002, .0008, "MONS", .0002)
O.T = T3((.56, 2.95, 0)) @ RZ(-12)
for i, (w, h, m) in enumerate(((.055, .29, "B1"), (.055, .29, "B1"), (.045, .29, "B3"), (.060, .29, "B2"), (.055, .29, "B1"), (.040, .27, "B4"))): O.box(-.2 + i * .061, -.2 + i * .061 + w, -.13, .13, 0, h, m, .003); O.box(-.2 + i * .061 + .012, -.2 + i * .061 + w - .012, -.1315, -.129, .15, .23, "SHEETF", .0005)
O.T = T3((-1.75, 2.9, 0)) @ RZ(10); [O.box(-.11 + ro.gauss(0, .006), .11 + ro.gauss(0, .006), -.15, .15, i * .022, i * .022 + .019, m, .002) for i, m in enumerate(("B4", "SHEETF", "B1", "B4", "SHEETF", "B4"))]
bench(-3.2, 2.6, 4.0, 4.7); monitor(.35, 4.4, -12, True, .50); monitor(-2.2, 4.4, 14, True, .50); chair(-.30, 3.68, 168); chair(-1.65, 3.72, 190)
WY = 5.4; O.T = Matrix.Identity(4); O.box(-8, 8, WY, WY + .25, -.78, -.52, "WALL"); O.box(-8, 8, WY - .10, WY + .05, -.53, -.50, "FRAME", .008); O.box(-8, 8, WY, WY + .25, 1.75, 2.3, "WALL"); WN = (-3.6, -2.1, -.60, .90)
for a, b in zip((-8,) + tuple(x + 1.28 for x in WN), WN + (8,)): O.box(a, b, WY, WY + .25, -.52, 1.8, "WALL")
for x in WN:
    O.box(x, x + .05, WY + .05, WY + .11, -.52, 1.8, "FRAME"); O.box(x + 1.23, x + 1.28, WY + .05, WY + .11, -.52, 1.8, "FRAME"); O.box(x + .62, x + .66, WY + .06, WY + .11, -.52, 1.8, "FRAME"); O.box(x + .01, x + 1.27, WY - .035, WY + .005, -.485, -.465, "SLAT", .004)
    for i in range(46): O.T = T3((x + .64, WY - .015, -.44 + i * .046)) @ RX(-38); O.box(-.62, .62, -.024, .024, -.0012, .0012, "SLAT", .0008); O.T = Matrix.Identity(4)
    for q in (.2, 1.08): O.box(x + q - .010, x + q + .010, WY - .042, WY - .040, -.48, 1.8, "SLAT", .0005)
O.box(2.25, 4.4, 4.7, 5.2, -.74, .16, "CAB", .006); [O.box(2.30 + i * .52, 2.30 + i * .52 + .49, 4.685, 4.70, -.70 + j * .29, -.70 + (j + 1) * .29 - .02, "CAB", .006) for i in range(4) for j in range(3)]
O.add([(-14, 14, -5), (14, 14, -5), (14, 14, 7), (-14, 14, 7)], [(0, 1, 2, 3)], "OUT"); O.obj("office")

# ── the blinds at the left, never in view: they cut the sun into bands ──
SUNV = Vector((-.80, -.42, .40)).normalized(); BLD = Kit(); BD = 1.15; bm = Vector((-.02, -.05, .07)) + SUNV * BD; BM = Matrix.Translation(bm) @ RZ(math.degrees(math.atan2(SUNV.y, SUNV.x)) - 180)
for i in range(-14, 15): BLD.T = T3((0, 0, i * .052)) @ RY(2); BLD.box(-.026, .026, -.62, .62, -.0012, .0012, "DARK", .0004)
BLD.T = Matrix.Identity(4); [BLD.box(-.03, .03, a, b, -2, 2, "DARK") for a, b in ((-3, -.62), (.62, 3))]; [BLD.box(-.003, .003, y - .011, y + .011, -.8, .8, "DARK", .0004) for y in (-.40, .40)]; BLD.box(-.03, .03, -3, 3, -3, -.76, "DARK"); BLD.box(-.03, .03, -3, 3, .76, 3, "DARK")
blind = BLD.obj("blind_left"); blind.matrix_world = BM; blind.visible_camera = blind.visible_glossy = blind.visible_diffuse = False

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, gloss=False):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size; o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; o.visible_glossy = gloss; return o
def only(light, obs): c = bpy.data.collections.new(light.name + "_link"); [c.objects.link(o) for o in obs]; light.light_linking.receiver_collection = c
COOL, WARM = (.72, .87, 1.0), (1.0, .72, .45)
sl = bpy.data.lights.new("sun", 'SUN'); sl.color = (1.0, .77, .53); sl.energy = 6.5; sl.angle = rad(.7); so = bpy.data.objects.new("sun", sl); sc.collection.objects.link(so); so.rotation_euler = (-SUNV).to_track_quat('-Z', 'Y').to_euler()
area("room_left", (.86, .92, 1.0), 16, 1.5, (-1.5, -.7, .9), (0, 0, .05), sy=1.0); area("room_front", COOL, 9, 1.6, (1.0, -1.7, 1.3), (0, .1, .1), sy=1.0, gloss=True)
area("window_back", (1.0, .84, .66), 40, 3.6, (-.6, WY - .3, 1.0), (-.3, 1.5, -.2), sy=1.3); area("office_top", (.80, .90, 1.0), 75, 3.0, (0, 3.2, 2.0), (0, 3.2, 0), sy=2.4)
ck = area("clip_card", (1.0, .84, .60), 1.3, .16, (-.30, -.40, .42), clip.data.vertices[0].co, sy=.10, gloss=True); only(ck, [clip])
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = lin("#56646c"); wd.node_tree.nodes["Background"].inputs[1].default_value = .16

# ── camera and motion: everything keyed on every frame, past both ends of the loop ──
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.lens = 55; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.dof.aperture_fstop = 5.2; cam.clip_start = .05; cam.clip_end = 60
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
CAM0, AIM = Vector((.0, -.99, .275)), Vector((-.006, .06, .118)); FOCUS = FM @ Vector(back(.10, .15, .003))
def cam_at(f):
    ph = TAU * (f - 1) / NF; loc = CAM0 + Vector((.016 * math.sin(ph), .020 * (.5 - .5 * math.cos(ph)), .006 * math.sin(ph + 1.1))); q = (AIM - loc).to_track_quat('-Z', 'Y'); return loc, q.to_euler(), (FOCUS - loc).dot(q @ Vector((0, 0, -1)))
def sm(x): x = min(1, max(0, x)); return x * x * x * (x * (6 * x - 15) + 10)
HALF = 150; GO0, GO1, NEW = 14, 128, 136                                       # inside a half: the send starts, has left, the next one begins to show (8 frames)
def screen_at(f):
    """How far the folder has gone (mm), where the line ends (mm), how much of both is there."""
    g = (f - 1 + 5) % HALF; u = min(1, max(0, (g - GO0) / (GO1 - GO0))); e = u * u * (3 - 2 * u) * .45 + u * .55
    if g >= NEW: return 0.0, BAR0, sm((g - NEW + 1) / 8)
    return 262.0 * e, BAR0 + (BAR1 - BAR0) * min(1, e * 1.06), 1.0
def curl_at(f):
    """The free corner: a draught lifts it, it trembles, sinks back with one small bounce. Twice a loop, the second weaker."""
    c = 1.7
    for t0, a in ((22, 1.0), (176, .72)):
        d = (f - 1 - t0) % NF; up = sm(d / 26) * (1 - sm((d - 62) / 44)); c += a * 6.6 * up * (1 + .10 * math.sin(d * .42)); c += a * .9 * sm((d - 98) / 10) * (1 - sm((d - 108) / 16))
    return c
def blind_at(f): p = TAU * (f - 1) / NF; return .021 * math.sin(p) + .004 * math.sin(3 * p + .8)
if A.loop_only:
    for n_, g_ in dict(cam=lambda f: list(cam_at(f)[0]) + list(cam_at(f)[1]), screen=screen_at, curl=lambda f: [curl_at(f)], blind=lambda f: [blind_at(f)]).items(): print(n_, "|301 - 1| = %.1e" % max(abs(x - y) for x, y in zip(g_(1), g_(NF + 1))))
    raise SystemExit
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'; prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for n_, v in zip(SCR, screen_at(f)): n_.outputs[0].default_value = v; n_.outputs[0].keyframe_insert("default_value", frame=f)
    c = curl_at(f); i = min(len(CK) - 2, max(0, sum(c >= q for q in CK) - 1)); t = (c - CK[i]) / (CK[i + 1] - CK[i])
    for j, kb in enumerate(KEYS): kb.value = (1 - t if j == i - 1 else 0) + (t if j == i else 0); kb.keyframe_insert("value", frame=f)
    blind.location = bm + Vector((0, 0, blind_at(f))); blind.keyframe_insert("location", frame=f)
os.makedirs(A.out, exist_ok=True)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 4.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 2; cy.transparent_max_bounces = 4
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
if A.border:
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = [float(v) for v in A.border.split(",")]
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = 0.5
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
