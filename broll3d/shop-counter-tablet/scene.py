"""shop-counter-tablet, Blender Cycles: the staff tablet in a worn leather folio, left on the oak counter of a small homeware shop.

Morning sun comes through a shop window on the left. On the screen a stock list is ticked off row by row. No people.
Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything that moves is a pure function of the
frame number:
  - twelve rows get their tick, one after another; after every sixth the list scrolls on by six rows in 8 frames;
  - a price tag on a string swings at the natural speed of its length (0.63 s a swing) and dies down, twice a loop;
  - somebody walks past the window and later back: only the shadow is seen, crossing the counter and the shelves;
  - the camera makes one small closed ellipse.

  python scene.py --out out/still --start 100 --end 100 --samples 64 --threads 4
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.

Units are metres, at real size. The counter top is z = 0, its long side runs along x, the lens is at -y, the window at -x.
No texture files, logos or letters. Marks on the screen are plain upright strokes and dots.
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
def leather(name, col, worn, rough=0.46, grain=1500.0):
    """Full-grain hide with a fine shallow grain; the edges rubbed to the tan under the dye."""
    m, N, L, b = new_mat(name); P = ocoord(N); big = noise(N, L, P, 16.0, 4.0, 0.62); mid = noise(N, L, P, 80.0, 3.0, 0.6)
    v = N.new("ShaderNodeTexVoronoi"); v.feature = 'SMOOTH_F1'; v.inputs["Smoothness"].default_value = 0.35; v.inputs["Scale"].default_value = grain; L.new(P, v.inputs["Vector"]); peb = rng(N, L, v.outputs["Distance"], 0.15, 0.62, 1.0, 0.0)
    k = lin(col)[:3]; c = mix(N, L, rng(N, L, big, 0.32, 0.68, 0.0, 1.0), [x * 0.75 for x in k] + [1], [x * 1.3 for x in k] + [1]); c = mix(N, L, rng(N, L, peb, 0.0, 0.35, 0.22, 0.0), c, [x * 0.3 for x in k] + [1])
    j = mth(N, L, 'ADD', attr(N, "edge"), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', mid, 0.5), 0.7)); wear = rng(N, L, j, 0.55, 1.05, 0.0, 0.75); rub = rng(N, L, noise(N, L, P, 9.0, 3.0, 0.6), 0.52, 0.72, 0.0, 0.42); wear = mth(N, L, 'MAXIMUM', wear, rub); c = mix(N, L, wear, c, lin(worn)); L.new(c, b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, big, 0.3, 0.7, rough - 0.06, rough + 0.10), mth(N, L, 'MULTIPLY', wear, 0.10)), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 0.32
    n1 = bump(N, L, b, mth(N, L, 'ADD', mid, mth(N, L, 'MULTIPLY', big, 1.6)), 0.00020, 0.5); bump(N, L, b, peb, 0.00005, 0.35, n1); return m
def brass():
    """Solid cast brass, handled for years: one even tone, a little darker only at the rim and round the button ('edge')."""
    m, N, L, b = new_mat("brass"); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0; t = rng(N, L, attr(N, "edge"), 0.2, 1.0, 0.0, 0.7)
    L.new(mix(N, L, t, lin("#e0a04c"), lin("#5a3d17")), b.inputs["Base Color"]); b.inputs["Emission Color"].default_value = lin("#d98f35"); b.inputs["Emission Strength"].default_value = 0.035; m.cycles.emission_sampling = 'NONE'; sm = rng(N, L, noise(N, L, P, 38.0, 3.0, 0.55), 0.35, 0.68, 0.0, 0.07); L.new(mth(N, L, 'ADD', mth(N, L, 'ADD', 0.23, sm), mth(N, L, 'MULTIPLY', t, 0.22)), b.inputs["Roughness"]); return m
def glaze(name, a, foot, rough=0.30):
    """Stoneware: a glaze that runs a little thinner and darker at the lip, fine iron specks."""
    m, N, L, b = new_mat(name); P = ocoord(N); n = noise(N, L, P, 11.0, 3.0, 0.6); sp = rng(N, L, noise(N, L, P, 420.0, 1.0, 0.5), 0.70, 0.75, 0.0, 0.6); k = lin(a)[:3]
    c = mix(N, L, rng(N, L, n, 0.3, 0.7, 0.0, 1.0), [x * 0.78 for x in k] + [1], [min(1, x * 1.15) for x in k] + [1]); c = mix(N, L, sp, c, lin("#2a1d14")); L.new(mix(N, L, attr(N, "edge"), c, lin(foot)), b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', rough, mth(N, L, 'MULTIPLY', attr(N, "edge"), 0.4)), b.inputs["Roughness"]); return m
def linen(name, col):
    m, N, L, b = new_mat(name); P = ocoord(N); n = noise(N, L, P, 320.0, 3.0, 0.7); k = lin(col)[:3]; L.new(mix(N, L, rng(N, L, n, 0.3, 0.7, 0, 1), [x * .72 for x in k] + [1], [x * 1.15 for x in k] + [1]), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.9; b.inputs["Specular IOR Level"].default_value = 0.1; bump(N, L, b, n, 0.0006, 0.5); return m
def card_mat(name, col):
    m, N, L, b = new_mat(name); P = ocoord(N); n = noise(N, L, scaled(N, L, P, (1, 1, .25)), 700.0, 3.0, 0.7); k = lin(col)[:3]; L.new(mix(N, L, rng(N, L, n, 0.3, 0.7, 0, 1), [x * .80 for x in k] + [1], [x * 1.12 for x in k] + [1]), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.8; b.inputs["Specular IOR Level"].default_value = 0.2; return m

# ── the screen: a stock list of twelve goods that goes round, six rows in view ──
SW, SH, HEAD, ROW, PX = 226.0, 157.0, 22.0, 22.5, 8                           # millimetres; pixels per millimetre
BG, INK, DIM, LINE = (27, 31, 31), (176, 182, 174), (104, 111, 107), (52, 58, 57)
TILE = [(92, 104, 98), (112, 96, 80), (78, 94, 104)]; OBJ = [(206, 200, 184), (186, 170, 146), (168, 184, 178), (196, 182, 160)]
def ups(d, x, y, n, h, pitch, w, ink, r, gaps=True):
    """Plain upright strokes on one line, one weight, one pitch; a gap now and then, a dot at times."""
    for i in range(n):
        if gaps and i and r.random() < .17: x += pitch * 1.3
        q = h * r.choice((.62, .62, .62, 1.0)); d.rectangle([round(x * PX), round((y - q) * PX), round((x + w) * PX), round(y * PX)], fill=ink); x += pitch
    return x
def soft(h):
    """The same outline with rounded corners (three rounds of corner cutting; the ends stay)."""
    for _ in range(3): h = [h[0]] + [((a[0] * p + b[0] * (1 - p)), (a[1] * p + b[1] * (1 - p))) for a, b in zip(h, h[1:]) for p in (.75, .25)] + [h[-1]]
    return h
def good(d, kind, cx, y0, col):
    """Side view of one thing on the shelf, about 13 mm high, standing on y0 (millimetres)."""
    P = lambda pts: d.polygon([((cx + x) * PX, (y0 - z) * PX) for x, z in pts], fill=col); mir = lambda h: P(soft(h) + [(-x, z) for x, z in soft(h)[::-1]])
    if kind == 0: mir([(2.2, 0), (2.4, .8), (4.6, 2.6), (6.0, 5.4), (6.4, 7.4)])                                                          # bowl
    if kind == 1:                                                                                                                       # jug
        d.arc([(cx + .8) * PX, (y0 - 10.4) * PX, (cx + 6.6) * PX, (y0 - 3.4) * PX], -110, 110, fill=col, width=int(1.1 * PX)); mir([(2.8, 0), (3.9, 2.2), (4.0, 5), (2.9, 8.5), (2.5, 10.4), (3.0, 12.4)]); P([(-2.6, 12.4), (-4.6, 12.7), (-2.4, 9.8)])
    if kind == 2: P([(-2.7, 0), (2.7, 0), (2.7, .8), (.55, 1.3), (.55, 6.4), (5.2, 6.4), (3.1, 12.8), (-3.1, 12.8), (-5.2, 6.4), (-.55, 6.4), (-.55, 1.3), (-2.7, .8)])                                              # lamp
    if kind == 3: mir([(2.0, 0), (3.6, 2.4), (3.9, 4.6), (2.6, 7.6), (1.1, 9.4), (1.1, 11.6), (1.7, 12.7)])                                 # vase
    if kind == 4: mir([(3.2, 0), (3.5, .5), (3.5, 8.0)]); d.arc([(cx + 1.6) * PX, (y0 - 6.9) * PX, (cx + 6.0) * PX, (y0 - 1.6) * PX], -100, 100, fill=col, width=int(1.0 * PX))      # cup
    if kind == 5:                                                                                                                       # folded cloth
        for j in range(3): d.rounded_rectangle([(cx - 5.6 + .3 * j) * PX, (y0 - 2.9 - 3.3 * j) * PX, (cx + 5.6 - .5 * j) * PX, (y0 - 3.3 * j) * PX], radius=int(1.3 * PX), fill=col)
def list_images():
    r = random.Random(4); w, h = int(SW * PX), int(12 * ROW * PX); a = Image.new("RGB", (w, h), BG); t = Image.new("L", (w, h), 0); d, e = ImageDraw.Draw(a), ImageDraw.Draw(t)
    for i, kind in enumerate((0, 1, 2, 5, 3, 4, 1, 0, 3, 2, 4, 5)):
        y = i * ROW; d.rectangle([9 * PX, round((y + ROW) * PX) - 3, (SW - 9) * PX, round((y + ROW) * PX) - 1], fill=LINE)
        d.rounded_rectangle([10 * PX, (y + 2.2) * PX, 30 * PX, (y + ROW - 2.4) * PX], radius=int(2.2 * PX), fill=TILE[(i * 2 + i // 4) % 3]); good(d, kind, 20 if kind not in (1, 4) else 19.2, y + ROW - 4.6, OBJ[(i * 3) % 4])
        ups(d, 38, y + 10.2, r.randrange(15, 25), 4.6, 2.3, .85, INK, r); ups(d, 38, y + 17.4, r.randrange(9, 20), 3.2, 2.3, .8, DIM, r)
        ups(d, 146, y + 13.6, r.randrange(2, 5), 4.6, 2.3, .85, INK, r, False)
        cx, cy = 201, y + ROW / 2; d.ellipse([(cx - 6.6) * PX, (cy - 6.6) * PX, (cx + 6.6) * PX, (cy + 6.6) * PX], outline=(84, 92, 88), width=int(.8 * PX))
        e.ellipse([(cx - 6.6) * PX, (cy - 6.6) * PX, (cx + 6.6) * PX, (cy + 6.6) * PX], fill=110); e.line([((cx + x) * PX, (cy + z) * PX) for x, z in ((-3.2, .2), (-.9, 2.6), (3.5, -2.5))], fill=255, width=int(1.5 * PX), joint="curve")
    b = Image.new("RGB", (w, int(HEAD * PX)), (36, 41, 41)); d = ImageDraw.Draw(b); ups(d, 10, 14.2, 13, 5.6, 2.7, 1.05, INK, r); d.ellipse([197 * PX, 6.6 * PX, 205 * PX, 14.6 * PX], outline=DIM, width=9); d.line([(203.8 * PX, 13.4 * PX), (207.6 * PX, 17.2 * PX)], fill=DIM, width=10); ups(d, 146, 14.0, 5, 3.4, 2.3, .8, DIM, r, False); d.rectangle([0, HEAD * PX - 4, w, HEAD * PX], fill=LINE)
    return np.asarray(a), np.stack([np.asarray(t)] * 3, -1), np.asarray(b)
SCR = []; SCR_E = 0.85
def screen_mat():
    """List, ticks and heading in one shader. Two keyed values: how far the list has gone, and how many rows are ticked."""
    m, N, L, b = new_mat("screen"); m.cycles.emission_sampling = 'FRONT'; la, ti, he = list_images(); uv = sep(N, L, N.new("ShaderNodeUVMap").outputs[0]); x, y = uv[0], mth(N, L, 'SUBTRACT', 1.0, uv[1])
    go, done = N.new("ShaderNodeValue"), N.new("ShaderNodeValue"); SCR.extend((go, done)); mm = mth(N, L, 'MULTIPLY', y, SH); row = mth(N, L, 'ADD', mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', mm, HEAD), ROW), go.outputs[0]); v = cxyz(N, L, x, mth(N, L, 'SUBTRACT', 1.0, mth(N, L, 'DIVIDE', row, 12.0)), 0.0)
    c = image(N, L, la, "list", v, False, 'REPEAT'); tk = image(N, L, ti, "ticks", v, True, 'REPEAT'); k = mth(N, L, 'SUBTRACT', done.outputs[0], mth(N, L, 'FLOOR', row)); k = rng(N, L, k, 0.0, 1.0, 0.0, 1.0)
    disc = mth(N, L, 'MULTIPLY', rng(N, L, tk, 0.15, 0.42, 0.0, 1.0), k); mark = mth(N, L, 'MULTIPLY', rng(N, L, tk, 0.55, 0.95, 0.0, 1.0), k); c = mix(N, L, disc, c, lin("#4f7f68")); c = mix(N, L, mark, c, lin("#e6e8dc"))
    top = image(N, L, he, "heading", cxyz(N, L, x, mth(N, L, 'SUBTRACT', 1.0, mth(N, L, 'DIVIDE', mm, HEAD)), 0.0), False); c = mix(N, L, mth(N, L, 'LESS_THAN', mm, HEAD), c, top); L.new(c, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = SCR_E
    b.inputs["Base Color"].default_value = lin("#060707"); sm = rng(N, L, noise(N, L, scaled(N, L, ocoord(N), (1, 1.7, 1), .5), 17.0, 3.0, 0.55), 0.40, 0.68, 0.0, 1.0); L.new(rng(N, L, sm, 0, 1, 0.10, 0.34), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 0.5; return m

MATS = dict(OAK=oak("oak_counter", "#4c331d", "#9b774c", hero=True), OAKF=oak("oak_shelf", "#4a3019", "#8d673e", rough=.6, plank=.4), LEATHER=leather("leather", "#3d2114", "#8a5a36"), THREAD=plain("stitch", "#a98b62", .8), ALU=plain("alu", "#4b4e50", .36, .9), BEZEL=plain("bezel", "#060708", .16), SCREEN=screen_mat(),
    BRASS=brass(), IRON=plain("iron", "#17191a", .42, .4), BASE=plain("bell_base", "#0e0f10", .32), WALL=plain("wall", "#66736a", .75, spec=.2), PANEL=plain("panel", "#44524c", .6, spec=.25), CREAM=glaze("cream", "#7d7667", "#6a4c36"), OATG=glaze("oatmeal", "#544e42", "#5b4030", .56), CELADON=glaze("celadon", "#5f7a6c", "#5b4030"), INKB=glaze("ink", "#24384a", "#5b4030"), RUST=glaze("rust", "#57352a", "#3c261a", .4), STONE=glaze("stone", "#77736a", "#4b392b", .45), DARKG=glaze("darkglaze", "#1f2423", "#50392b"),
    OAT=linen("oat", "#81765f"), SLATE=linen("slate", "#46545c"), BRICK=linen("brick", "#744636"), SAGE=linen("sage", "#5c6a55"), CHALK=linen("chalk", "#807b70"), KRAFT=card_mat("kraft", "#6e563d"), TAG=card_mat("tag", "#b0a083"), TAGF=card_mat("tag_far", "#7d705a"), STRING=plain("string", "#97886d", .9, spec=.1), EYE=plain("eyelet", "#3a3c3d", .4, .8), WOOD=oak("beech", "#6b4c2e", "#a07a50", rough=.55, plank=.5), DARK=plain("dark", "#050505", .9, spec=0))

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
def rr(w, h, r, o=0.0, seg=9, cy=0.0): return [(sx * (w / 2 - r) + (r - o) * math.cos(a), cy + sy * (h / 2 - r) + (r - o) * math.sin(a)) for sx, sy, a0 in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)) for a in np.linspace(a0 * math.pi / 2, (a0 + 1) * math.pi / 2, seg)]
def loops(k, lv, mat, caps=True):
    """Closed outlines one after the other: [(points in xy, z, edge)]."""
    n = len(lv[0][0]); k.add([(x, y, z) for o, z, _ in lv for x, y in o], [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(lv) - 1) for j in range(n)] + ([tuple(range(n))[::-1], tuple(range((len(lv) - 1) * n, len(lv) * n))] if caps else []), mat, edge=[e for o, z, e in lv for _ in o])
def hide(k, w, h, r, z0, z1, cy=0.0, c=.0012):
    """A sheet of leather with rounded, rubbed edges."""
    o = lambda q: rr(w, h, r, q, cy=cy); loops(k, [(o(.006), z0, 0), (o(c), z0, .8), (o(.3 * c), z0 + .3 * c, 1), (o(0), z0 + c, 1), (o(0), z1 - c, 1), (o(.3 * c), z1 - .3 * c, 1.1), (o(c), z1, .9), (o(.0035), z1 - .0002, .25), (o(.0065), z1 - .0001, 0)], "LEATHER")
def stitches(k, pts, z, pitch=.0046, ln=.0031, r=.00042):
    P = [Vector((*p, z)) for p in pts]; P.append(P[0]); d = 0.0; nxt = 0.0
    for a, b in zip(P, P[1:]):
        l = (b - a).length
        while nxt < d + l and l > 1e-6: q = a.lerp(b, (nxt - d) / l); t = (b - a).normalized(); k.tube([q - t * ln / 2 - Vector((0, 0, r)), q - t * ln * .25 + Vector((0, 0, r * .4)), q + t * ln * .25 + Vector((0, 0, r * .4)), q + t * ln / 2 - Vector((0, 0, r))], r, "THREAD", 6); nxt += pitch
        d += l
rad = math.radians; T3 = Matrix.Translation; RZ = lambda a: Matrix.Rotation(rad(a), 4, 'Z'); RX = lambda a: Matrix.Rotation(rad(a), 4, 'X'); RY = lambda a: Matrix.Rotation(rad(a), 4, 'Y')

# ── counter ──
C = Kit(); C.box(-1.6, 1.6, -.62, .42, -.04, 0, "OAK", .004); C.st = [(x, y + 2, .5) for x, y, z in C.v]; C.box(-1.5, 1.5, -.5, .36, -.9, -.04, "PANEL"); C.obj("counter")

# ── tablet in its folio ──
LEAN = 62.0; TM = T3((-.078, .0, 0)) @ RZ(TURN := 27); TW, TH, TT = .2475, .1785, .0062
F = Kit(); F.T = TM; hide(F, .268, .232, .012, 0, .0042, cy=.024); stitches(F, rr(.268, .232, .012, .0046, cy=.024), .0041)
F.T = TM @ T3((0, -.0085, .0040)); F.rslab(.225, .009, .0042, 0, .0062, "LEATHER", .0026)                                                      # the sewn ridge the tablet stands behind
TT_ = TM @ T3((0, 0, .0062)) @ RX(LEAN) @ T3((0, TH / 2 + .0035, 0)); F.T = TT_; w, h, r_ = TW + .0085, TH + .0085, .0145
loops(F, [(rr(w, h, r_, .002), -.0095, .3), (rr(w, h, r_, .0004), -.0091, 1), (rr(w, h, r_), -.0080, 1), (rr(w, h, r_), -.0006, .9), (rr(w, h, r_, .0004), .0008, 1.1), (rr(w, h, r_, .0013), .0013, 1.0), (rr(w, h, r_, .003), .0012, .3), (rr(w, h, r_, .0052), .0011, .5), (rr(w, h, r_, .0060), .0006, 1), (rr(w, h, r_, .0061), -.0004, .8), (rr(w, h, r_, .0058), -.0060, 0)], "LEATHER"); stitches(F, rr(w, h, r_, .0033), .00115, .0040, .0026, .00034)
pt = Vector((0, -.022, -.0095)); a = TT_ @ pt; b = TM @ Vector((0, .128, .004)); up = (a - b); l = up.length; ex = (TM.to_3x3() @ Vector((1, 0, 0))).normalized(); ey = up.normalized(); ez = ex.cross(ey); pm = Matrix((ex, ey, ez)).transposed().to_4x4(); pm.translation = (a + b) / 2; F.T = pm; hide(F, .205, l + .004, .006, -.0018, .0018)       # the prop behind
folio = F.obj("folio", 50)
G = Kit(); G.T = TT_; G.rslab(TW, TH, .0115, -TT, 0, "ALU", .0011); o = lambda q: rr(TW - .0012, TH - .0012, .0112, q); loops(G, [(o(0), -.0002, 0), (o(.0001), .00030, 0), (o(.0005), .00045, 0)], "BEZEL")
x0, x1, y0, y1 = -SW / 2000, SW / 2000, -SH / 2000, SH / 2000; ro = rr(SW / 1000, SH / 1000, .0035, 0, 6); n0 = len(G.v); G.add([(x, y, .00052) for x, y in ro], [tuple(range(len(ro)))], "SCREEN", uv=[((x - x0) / (x1 - x0), (y - y0) / (y1 - y0)) for x, y in ro]); tablet = G.obj("tablet", 40)

# ── the counter bell: thick cast dome on a black foot ──
BX, BY = .122, -.046; B = Kit(); B.T = T3((BX, BY, 0)); B.lathe([(0, .0375), (.0012, .0390), (.0050, .0390), (.0078, .0365), (.0086, .0330), (.0090, .012), (.017, .009)], "BASE", 72); bell_base = B.obj("bell_base")
B = Kit(); B.T = T3((BX, BY, .0125)); R0 = .0345
dome = [(.0034 + .0305 * math.sin(t), R0 * math.cos(t) ** .93) for t in np.linspace(.10, 1.40, 22)]
B.lathe([(.0004, .0300), (.0000, .0330), (.0002, .0348), (.0010, .0358), (.0022, .0360), (.0032, .0355), (.0040, .0347)] + dome[1:] + [(.0341, .0040)], "BRASS", 96, edge=[1, 1, .7, .2, 0, .3, .7] + [0] * 19 + [.5, 1.0] + [1.0])
B.lathe([(.0335, .0052), (.0350, .0054), (.0358, .0050), (.0362, .0030), (.0405, .0029), (.0411, .0044), (.0420, .0056), (.0438, .0060), (.0452, .0054), (.0460, .0036), (.0463, .0012)], "BRASS", 48, edge=[1, .4, .3, .9, .9, .3, 0, 0, 0, 0, 0]); bell = B.obj("bell", 60)

# ── a roll of wrapping paper on its iron cutter, a ball of twine ──
K = Kit(); KM = T3((.306, .290, 0)) @ RZ(38); K.T = KM; RR, KL = .037, .34; zc = .060
for x in (-KL / 2 - .014, KL / 2 + .014): K.T = KM @ T3((x, 0, 0)); K.box(-.003, .003, -.070, .060, 0, .010, "IRON", .002); [K.tube([(0, sg * .046, .008), (0, sg * .006, zc - .006), (0, 0, zc)], .0038, "IRON", 10) for sg in (-1, 1)]
K.T = KM; K.box(-KL / 2 - .014, KL / 2 + .014, -.066, -.056, .004, .010, "IRON", .002); K.box(-KL / 2 - .014, KL / 2 + .014, .045, .055, .002, .010, "IRON", .002); K.box(-KL / 2 - .014, KL / 2 + .014, -.0530, -.0505, .034, .052, "IRON", .001)
K.T = KM @ T3((-KL / 2, 0, zc)) @ RY(90); K.lathe([(-.022, .008), (KL + .022, .008)], "IRON", 24); K.lathe([(-.004, .017), (KL + .004, .017)], "WOOD", 32); K.lathe([(0, .017), (0, RR - .001), (.001, RR), (KL - .001, RR), (KL, RR - .001), (KL, .017)], "KRAFT", 72)
K.T = KM; rp = [(-RR * math.cos(t) - .0004, zc + RR * math.sin(t)) for t in np.linspace(1.2, 0, 8)] + [(-.0385, .048), (-.0535, .034), (-.064, .020), (-.082, .0095), (-.104, .0050), (-.122, .0065)]
grid(K, lambda u, v: (-KL / 2 + .004 + (KL - .008) * u, np.interp(v, np.linspace(0, 1, len(rp)), [p[0] for p in rp]) - (.0035 * abs((u * 60) % 1 - .5) if v == 1 else 0), np.interp(v, np.linspace(0, 1, len(rp)), [p[1] for p in rp]) + .004 * v * math.sin(5 * u + 1) ** 2), 120, 42, "KRAFT"); K.obj("paper_roll")
Y = Kit(); Y.T = T3((.052, .150, .0285)) @ RX(35) @ RY(20); rn = random.Random(3)
for j in range(9):
    q = Matrix.Rotation(rn.uniform(0, TAU), 4, Vector((rn.gauss(0, 1), rn.gauss(0, 1), rn.gauss(0, 1))).normalized()); Y.tube([q @ Vector((.0275 * math.cos(t) * math.cos(.09 * (t / TAU - 4)), .0275 * math.sin(t) * math.cos(.09 * (t / TAU - 4)), .0275 * math.sin(.09 * (t / TAU - 4)))) for t in np.linspace(0, 8 * TAU, 260)], .0011, "STRING", 5)
Y.lathe([(-.026, .004), (-.018, .019), (0, .0265), (.018, .019), (.026, .004)], "STRING", 24); Y.obj("twine")

# ── the iron towel bar near the lens, where the next goods will hang: so far a price tag on a string ──
BARY, BARZ = -.235, .262; TX = .086; I = Kit(); I.tube([(.030, BARY, BARZ), (.62, BARY, BARZ)], .0045, "IRON", 20); I.T = T3((.028, BARY, BARZ)) @ RY(-90); I.lathe([(-.006, .0040), (-.004, .0072), (0, .0088), (.004, .0072), (.0078, .003)], "IRON", 28); I.T = Matrix.Identity(4); I.tube([(.60, BARY, 0), (.60, BARY, BARZ)], .006, "IRON", 16); I.T = T3((.60, BARY, 0)); I.lathe([(0, .07), (.006, .07), (.008, .066)], "IRON", 48); I.obj("bar")
def towel(k, x0, x1, y, z, r, drop0, drop1, mat, seed, amp=.006, nw=5):
    """Cloth over a bar: front and back fall, soft upright folds that open toward the hem."""
    q = random.Random(seed); ph = [q.uniform(0, TAU) for _ in range(4)]; L_ = drop0 + math.pi * r + drop1
    def f(u, v):
        s = v * L_; fold = lambda t: amp * (.15 + 1.0 * min(1, t / .12)) * (math.sin(nw * TAU * u + ph[0]) + .45 * math.sin((nw * 1.7) * TAU * u + ph[1] + 2 * t))
        if s < drop0: t = drop0 - s; return (x0 + (x1 - x0) * (u + .015 * math.sin(6 * t + ph[2])), y - r - .0008 - fold(t), z - t)
        if s < drop0 + math.pi * r: a = (s - drop0) / r; return (x0 + (x1 - x0) * u, y - (r + .0008) * math.cos(a), z + (r + .0008) * math.sin(a))
        t = s - drop0 - math.pi * r; return (x0 + (x1 - x0) * u, y + r + .0008 + .5 * abs(fold(t)), z - t)
    grid(k, f, 110, 90, mat)
def tagmesh(k, w, h, mat, hole=True, t=.0006):
    c = w * .20; o = [(-w / 2, -h), (w / 2, -h), (w / 2, -c), (w / 2 - c, 0), (-w / 2 + c, 0), (-w / 2, -c)]; n = len(o); k.add([(x, sg * t / 2, z) for sg in (-1, 1) for x, z in o], [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)], mat)
    if hole:
        M0 = k.T
        for sg in (-1, 1): k.T = M0 @ T3((0, sg * t / 2, -.0075)) @ RX(90 * sg); a = np.linspace(0, TAU, 25)[:-1]; loops(k, [([(r * math.cos(x), r * math.sin(x)) for x in a], z, 0) for r, z in ((.0036, 0), (.0033, .0005), (.0024, .0006), (.0019, .0001))], "EYE", False); k.add([(.0020 * math.cos(x), .0020 * math.sin(x), .0002) for x in a], [tuple(range(24))], "DARK")
        k.T = M0
SL = .058; Q = Kit(); Q.T = T3((0, 0, -SL + .0075)); tagmesh(Q, .034, .060, "TAG"); Q.T = Matrix.Identity(4)                                              # its origin is the bar's axis: the pivot
for sg in (-1, 1): Q.tube([(sg * .0002, sg * .0012, -SL), (sg * .0008, sg * .0030, -SL * .55), (sg * .0006, sg * .0052, -.004), (sg * .0004, sg * .0045, .002), (0, sg * .0025, .0048), (0, 0, .0056)], .00080, "STRING", 7)
tag = Q.obj("tag"); tag.location = (TX, BARY, BARZ)

# ── behind: painted shelves with stoneware and folded linen, a rail with towels ──
YS = 1.52; S = Kit(); S.box(-2.4, 2.4, YS + .36, YS + .40, -.9, 1.6, "WALL")
for i in range(26): S.box(-2.4 + i * .19, -2.4 + i * .19 + .185, YS + .345, YS + .362, -.9, 1.6, "WALL", .006)
SHZ = (-.215, .115, .445)
for z in SHZ: S.box(-1.7, .22, YS, YS + .345, z - .028, z, "OAKF", .003)
for x in (-1.10, -.40, .20): S.box(x, x + .030, YS + .004, YS + .345, -.9, 1.5, "PANEL", .003)
S.obj("shelves")
V = Kit(); rv = random.Random(8)
def pot(x, y, z, prof, mat, s=1.0, th=.004):
    """A thrown pot: outside, lip, inside; the unglazed foot has edge = 1."""
    p = [(a * s, b * s) for a, b in prof]; V.T = T3((x, y, z)); inn = [(max(a, .006), max(b - th, .002)) for a, b in p[::-1]]; full = [(0, p[0][1] * .9)] + p + [(p[-1][0] + .0015, p[-1][1] - th / 2)] + inn; V.lathe(full, mat, 40, edge=[1, 1, .8] + [0] * (len(full) - 3))
BOWL = [(.002, .030), (.008, .031), (.012, .040), (.030, .062), (.055, .078), (.078, .084)]; JUG = [(.002, .046), (.010, .052), (.050, .066), (.090, .064), (.135, .046), (.165, .040), (.190, .048)]; VASE = [(.002, .034), (.010, .038), (.060, .064), (.105, .066), (.150, .042), (.185, .022), (.225, .020), (.240, .027)]; CUPP = [(.002, .034), (.008, .037), (.050, .039), (.088, .040)]; CROCK = [(.002, .060), (.010, .066), (.060, .072), (.130, .072), (.150, .066), (.162, .070)]
def jug(x, y, z, mat, s=1.0, turn=0): pot(x, y, z, JUG, mat, s); V.T = T3((x, y, z)) @ RZ(turn); V.tube([(s * a, 0, s * b) for a, b in ((.043, .172), (.066, .180), (.092, .160), (.098, .125), (.088, .085), (.062, .060))], .0075 * s, mat, 12)
def bowls(x, y, z, mats, s=1.0):
    for i, m in enumerate(mats): pot(x + .002 * i, y, z + i * .024 * s, BOWL, m, s)
def plate(x, y, z, r, mat, lean=74, turn=0): V.T = T3((x, y, z)) @ RZ(turn) @ RX(lean) @ T3((0, r, 0)); V.lathe([(-.004, r * .55), (0, r * .60), (.010, r * .93), (.016, r), (.018, r * .995), (.013, r * .92), (.005, r * .62), (.004, r * .02)], mat, 56)
def fold(x, y, z, w, d, mats, th=.017):
    for i, m in enumerate(mats): V.T = T3((x + rv.gauss(0, .004), y + rv.gauss(0, .003), z + i * (th + .0008))) @ RZ(rv.gauss(0, 1.2)); [V.rslab(w - .004 * j, d, .010, j * th / 2 + .0003, (j + 1) * th / 2, m, th * .24, 5) for j in range(2)]
def smalltag(x, y, z, ln, a, w=.030, h=.050): V.T = T3((x, y, z)) @ RY(a); V.tube([(0, 0, 0), (0, -.001, -ln)], .0009, "STRING", 5); V.T = V.T @ T3((0, -.002, -ln + .006)); tagmesh(V, w, h, "TAGF", False, .001)
y = YS + .13; z = SHZ[0]
fold(-1.0 + .12, y, z, .21, .22, ("OAT", "SLATE", "OAT", "CHALK", "BRICK", "OAT", "SLATE")); jug(-.66, y, z, "CELADON", 1.1, 20); 
bowls(-.27, y, z, ("CREAM", "CREAM", "CREAM", "INKB", "INKB")); pot(-.10, y + .05, z, VASE, "RUST", 1.0); fold(.065, y, z, .20, .22, ("SLATE", "SLATE", "SAGE", "SAGE", "OAT", "OAT", "BRICK", "OAT"))
z = SHZ[1]; pot(-.99, y, z, CROCK, "STONE", 1.15); pot(-.80, y, z, VASE, "CREAM", 1.05); bowls(-.57, y, z, ("RUST", "STONE", "STONE"), .95)
plate(-.255, y + .10, z, .115, "CELADON", 76, 6); jug(-.13, y - .02, z, "OATG", 1.05, -10); [pot(x, y - .01, z, CUPP, m, 1.0) for x, m in ((.01, "INKB"), (.10, "CELADON"))]
z = SHZ[2]; bowls(-.7, y, z, ("CREAM", "CREAM")); jug(-.3, y, z, "INKB"); pot(.1, y, z, CROCK, "CELADON")
smalltag(-.665, YS - .004, SHZ[1] - .004, .030, 4); smalltag(-.20, YS - .004, SHZ[1] - .004, .032, -5); smalltag(.09, YS - .004, SHZ[1] - .004, .030, 3); smalltag(-.045, y - .075, SHZ[1] + .150, .025, -6, .026, .042)
V.obj("goods", 45)
H_ = Kit(); RZH = .355; H_.tube([(.27, YS + .10, RZH), (1.25, YS + .10, RZH)], .008, "OAKF", 16); [H_.box(x - .008, x + .008, YS + .10, YS + .35, RZH - .012, RZH + .012, "IRON") for x in (.285, 1.2)]
for i, (x, w, d, m) in enumerate(((.305, .115, .50, "OAT"), (.430, .105, .44, "BRICK"), (.545, .12, .52, "SLATE"), (.690, .11, .46, "OAT"), (.890, .13, .47, "CHALK"), (1.035, .13, .5, "SAGE"))): towel(H_, x, x + w, YS + .10, RZH, .0085, d, d * .9, m, 20 + i, .009, 2.5)
H_.obj("rail", 180)

# ── the shop window (never seen): it cuts the sun into panes; somebody walks past behind it ──
WX = -2.0; J = Kit(); J.box(WX - .05, WX, -4, -.75, -.9, 3, "DARK"); J.box(WX - .05, WX, 2.55, 5, -.9, 3, "DARK"); J.box(WX - .05, WX, -4, 5, -.9, .02, "DARK"); J.box(WX - .05, WX, -4, 5, 1.50, 3, "DARK")
for y in (.02, .86, 1.70): J.box(WX - .05, WX, y - .025, y + .025, 0, 1.6, "DARK")
J.box(WX - .05, WX, -4, 5, .93, .975, "DARK"); gobo = J.obj("shop_window"); gobo.visible_camera = gobo.visible_glossy = gobo.visible_diffuse = False
def passer_by():
    """Somebody walks past: only their shadow is seen, a sheet that lets the sun through at its edges. A solid figure darkened the tag and the paper roll in one frame, like a flicker; this fades in and out over about 12."""
    me = bpy.data.meshes.new("walker"); me.from_pydata([(0, -.85, -.9), (0, .85, -.9), (0, .85, 1.25), (0, -.85, 1.25)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new("walker", me); sc.collection.objects.link(o)
    m = bpy.data.materials.new("walker_soft"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear(); x = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeTexCoord").outputs["Object"], x.inputs[0]); a = N.new("ShaderNodeMath"); a.operation = 'ABSOLUTE'; L.new(x.outputs[1], a.inputs[0])
    def ramp(v, lo, hi):
        r = N.new("ShaderNodeMapRange"); r.interpolation_type = 'SMOOTHSTEP'; L.new(v, r.inputs["Value"]); r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = lo, hi; return r.outputs[0]
    k = N.new("ShaderNodeMath"); k.operation = 'MAXIMUM'; L.new(ramp(a.outputs[0], .10, .82), k.inputs[0]); L.new(ramp(x.outputs[2], .85, 1.2), k.inputs[1])
    t, u = N.new("ShaderNodeBsdfTransparent"), N.new("ShaderNodeOutputMaterial"); L.new(k.outputs[0], t.inputs[0]); L.new(t.outputs[0], u.inputs[0]); me.materials.append(m); return o
walker = passer_by(); walker.visible_camera = walker.visible_glossy = walker.visible_diffuse = False; PX_ = -2.55

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
SUNV = Vector((-.93, -.24, .29)).normalized(); SUN = 10.5; sl = bpy.data.lights.new("sun", 'SUN'); sl.color = (1.0, .78, .54); sl.energy = SUN; sl.angle = rad(2.2); so = bpy.data.objects.new("sun", sl); sc.collection.objects.link(so); so.rotation_euler = (-SUNV).to_track_quat('-Z', 'Y').to_euler()
COOL, WARM = (.74, .87, 1.0), (1.0, .80, .58)
sky = area("sky", COOL, 26, 2.4, (-1.9, .7, .95), (.3, .5, 0), sy=1.3); front = area("front", COOL, 5, 1.6, (.9, -2.0, 1.5), (0, .2, .05), sy=1.0); shop = area("shop", (1.0, .90, .76), 22, 1.6, (.3, .3, 2.0), (.1, 1.8, .1), sy=.6)
for o in (sky, front, shop): o.visible_camera = False
low = area('low', (.92, .95, 1.0), 9, 1.5, (.1, .55, .62), (.0, 1.9, -.12), sy=.25, spread=120); low.visible_camera = low.visible_glossy = False; low2 = area('low2', (.95, .95, 1.0), 1.6, 1.3, (-.1, .62, .0), (-.1, 1.9, -.10), sy=.10); low2.visible_camera = low2.visible_glossy = False; sky.visible_glossy = True; shop.visible_glossy = False
b1 = area("bell_card", (1.0, .86, .64), .50, .16, (BX - .22, BY - .30, .30), (BX, BY, .03), sy=.10); only = bpy.data.collections.new("bell_only"); only.objects.link(bell); b1.light_linking.receiver_collection = only
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = lin("#5a6468"); wd.node_tree.nodes["Background"].inputs[1].default_value = 0.22

# ── camera and motion: everything keyed on every frame, past both ends of the loop ──
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.lens = 75; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.dof.aperture_fstop = 5.0; cam.clip_start = .05; cam.clip_end = 60
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
AIM = Vector((-.008, .02, .122)); EL, DIST = rad(7.0), 1.12; FOCUS = TT_ @ Vector((.01, -.012, 0))
S_ = lambda f, c, p=0.0: math.sin(TAU * c * (f - 1) / NF + p)
def cam_at(f):
    ph = TAU * (f - 1) / NF; push = .5 - .5 * math.cos(ph); yw = rad(1.5) * math.sin(ph); el = EL + rad(.5) * push; di = DIST - .030 * push
    loc = AIM + di * Vector((math.sin(yw) * math.cos(el), -math.cos(yw) * math.cos(el), math.sin(el))); q = (AIM - loc).to_track_quat('-Z', 'Y'); return loc, q.to_euler(), (FOCUS - loc).dot(q @ Vector((0, 0, -1)))
def sm(x): x = min(1, max(0, x)); return x * x * x * (x * (6 * x - 15) + 10)
TICK = [12 + 21 * i for i in range(6)] + [162 + 21 * i for i in range(6)]; SCROLL = (139, 289)                                                    # first frame of each tick (5 frames) and of each scroll (8 frames)
def screen_at(f):
    n, g = divmod(f - 1, NF); g += 1; return 12.0 * n + 6 * sum(sm((g - s) / 8) for s in SCROLL), 12.0 * n + sum(sm((g - t) / 5) for t in TICK)
def tag_at(f):
    """Pendulum: the tag's middle hangs 97 mm under the bar, so 0.625 s a swing, 16 in the loop. A draught starts it twice, then it dies down."""
    t = ((f - 1) / FPS); env = 0
    for t0, a in ((.9, 1.0), (5.9, .75)): d = (t - t0) % 10.0; env += a * sm(d / .9) * math.exp(-d / 2.1) * (1 - sm((d - 8.6) / 1.4))
    return rad(2.0) * S_(f, 7, 1.0) * .3, rad(1.0 + 17 * env) * S_(f, 16), rad(-14) + rad(16) * S_(f, 2, .6) * (.4 + .6 * min(1, env))
def walk_at(f): return .75 - 2.75 * math.cos(TAU * (f - 1) / NF)
def sky_at(f): return 1 - .34 * math.exp(-((walk_at(f) - .75) / .8) ** 2)
if A.loop_only:
    for n_, g_ in dict(cam=lambda f: list(cam_at(f)[0]) + list(cam_at(f)[1]), screen=lambda f: [v % 12 for v in screen_at(f)], tag=tag_at, walk=lambda f: [walk_at(f), sky_at(f)]).items(): print(n_, "|301 - 1| = %.1e" % max(abs(x - y) for x, y in zip(g_(1), g_(NF + 1))))
    raise SystemExit
prev = None; SKY = sky.data.energy
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for n_, v in zip(SCR, screen_at(f)): n_.outputs[0].default_value = v; n_.outputs[0].keyframe_insert("default_value", frame=f)
    tag.rotation_euler = tag_at(f); tag.keyframe_insert("rotation_euler", frame=f); walker.location = (PX_, walk_at(f), 0); walker.keyframe_insert("location", frame=f); sky.data.energy = SKY * sky_at(f); sky.data.keyframe_insert("energy", frame=f)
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
