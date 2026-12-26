"""lecture-hall-laptop, Blender Cycles: an open laptop and a paper notebook left on the top row of an old, steep lecture hall.

Curved oak rows go down to the board and the lectern; morning sun comes in through tall windows on the left. No people.
Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything that moves is a pure function of the
frame number:
  - the open leaf of the notebook lifts in the draught and settles again, twice (pose shape keys);
  - boughs outside the windows sway, so leaf shadow and sun cross the desk and the rows (whole cycles);
  - the sun breathes with thin cloud; the laptop's dim page breathes a little; a few specks of dust drift;
  - the camera drifts on one closed ellipse.
Gold appears once: the brass inkwell let into the desk.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.
  --layout: a quick ray-cast view of the bare geometry (no Cycles), for placing things.

Units are metres, at real size. The rows are arcs round (0, 0); the podium floor is z = 0; the board wall is at +y, the
windows at -x. phi is measured from -y, positive to the right as seen from the seats. No texture files, logos or letters.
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
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true"); ap.add_argument("--layout", action="store_true")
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

# ── the used desk top: scratches, pen dents, ink; painted once, 0.2 mm a pixel ──
DS0, DS1, DT = -0.95, 1.05, 0.44                                            # the stretch of the top row that is painted (metres along, metres deep)
def desk_marks():
    k = 5000; w, h = int((DS1 - DS0) * k), int(DT * k); r = random.Random(11); L_ = [Image.new("L", (w, h), 0) for _ in range(3)]; d = [ImageDraw.Draw(i) for i in L_]      # 0 scratches and dents, 1 ink, 2 worn varnish
    for i in range(420):                                                     # hairlines and scratches: most of them run with the arm, slightly bent
        x, y = r.uniform(0, w), h * r.random() ** 0.8; l = r.choice((60, 90, 140, 240, 420)) * r.uniform(.6, 1.4); a = r.gauss(0, .55) if r.random() < .7 else r.uniform(0, math.pi); b = r.gauss(0, .10); pts = []
        for q in range(9): t = q / 8; pts.append((x + l * t * math.cos(a + b * t), y + l * t * math.sin(a + b * t)))
        d[0].line(pts, fill=r.choice((60, 90, 120, 150, 210)), width=r.choice((2, 2, 2, 3)))
    for i in range(16):                                                     # a few deep ones
        x, y = r.uniform(0, w), r.uniform(.1, .95) * h; a = r.uniform(-.9, .9); l = r.uniform(120, 420); d[0].line([(x, y), (x + l * .5 * math.cos(a), y + l * .5 * math.sin(a)), (x + l * math.cos(a + .06), y + l * math.sin(a + .06))], fill=235, width=4)
    for i in range(46):                                                     # where people tapped a pen: small groups of dents
        x, y = r.uniform(0, w), r.uniform(.15, .8) * h
        for j in range(r.randrange(2, 11)): u, v = x + r.gauss(0, 45), y + r.gauss(0, 30); q = r.uniform(2.0, 3.6); d[0].ellipse((u - q, v - q, u + q, v + q), fill=255); d[1].ellipse((u - q, v - q, u + q, v + q), fill=230)
    for i in range(9):                                                      # edge knocks
        x, y = r.uniform(0, w), h - r.uniform(5, 40); q = r.uniform(6, 14); d[0].ellipse((x - q * 2, y - q, x + q * 2, y + q), fill=170)
    for cx, n_ in ((.98, 26), (1.12, 9), (.35, 14), (1.7, 12)):                                     # old ink, soaked into the grain
        for j in range(n_): u, v = (cx + r.gauss(0, .035)) * k, (.10 + r.gauss(0, .035)) * k; q = r.choice((2, 3, 3, 5, 8)); d[1].ellipse((u - q * 1.5, v - q, u + q * 1.5, v + q), fill=r.randrange(90, 200))
    L_[0] = L_[0].filter(ImageFilter.GaussianBlur(.7)); L_[1] = L_[1].filter(ImageFilter.GaussianBlur(1.6))
    ys = np.linspace(0, 1, h)[:, None]; worn = np.clip((ys - .52) / .42, 0, 1) * 200 * np.ones((1, w)); return np.stack([np.asarray(L_[0], float), np.asarray(L_[1], float), worn], -1)

def oak(name, dark="#2b1a0e", light="#7d5530", hero=False, rough=0.42, plank=0.105):
    """Old oak under worn varnish. 'st' = metres along the grain, metres across, a number of its own for each board."""
    m, N, L, b = new_mat(name); s, t, q = sep(N, L, attr(N, "st", "Vector")); pid = mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', t, plank)); wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '2D'; L.new(cxyz(N, L, pid, mth(N, L, 'FLOOR', mth(N, L, 'MULTIPLY', q, 7.0))), wn.inputs["Vector"]); rnd = wn.outputs["Value"]
    s2 = mth(N, L, 'ADD', s, mth(N, L, 'MULTIPLY', rnd, 37.0)); Q = cxyz(N, L, s2, t, mth(N, L, 'MULTIPLY', q, 3.1))
    warp = noise(N, L, scaled(N, L, Q, (1.1, 6.0, 1)), 1.3, 2.0, 0.5); ring = noise(N, L, cxyz(N, L, mth(N, L, 'MULTIPLY', s2, 0.9), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', t, 95.0), mth(N, L, 'MULTIPLY', warp, 7.0)), rnd), 1.0, 3.0, 0.62)
    c = mix(N, L, rng(N, L, ring, 0.32, 0.68, 0.0, 1.0), lin(dark), lin(light)); c = mix(N, L, rng(N, L, rnd, 0, 1, 0.0, 0.38), c, lin(dark))
    big = noise(N, L, Q, 3.0, 3.0, 0.6); c = mix(N, L, rng(N, L, big, 0.35, 0.7, 0.0, 0.45), c, lin(dark))
    joint = rng(N, L, mth(N, L, 'PINGPONG', t, plank / 2), 0.0, 0.0007, 0.75, 0.0) if False else None
    if hero:
        pore = rng(N, L, noise(N, L, scaled(N, L, Q, (1, 0.0 + 26.0, 1)), 85.0, 1.0, 0.5), 0.60, 0.70, 0.0, 1.0); fine = noise(N, L, scaled(N, L, Q, (1, 40.0, 1)), 38.0, 3.0, 0.65); c = mix(N, L, rng(N, L, fine, 0.35, 0.68, 0.0, 0.5), c, lin("#23150b")); c = mix(N, L, mth(N, L, 'MULTIPLY', pore, 0.65), c, lin("#120a05"))
        fleck = rng(N, L, noise(N, L, scaled(N, L, Q, (1, 5.0, 1), 0.10), 42.0, 1.0, 0.4), 0.66, 0.74, 0.0, 0.35); c = mix(N, L, fleck, c, lin("#a97c4c"))                             # medullary rays
        f_ = mth(N, L, 'FRACT', mth(N, L, 'DIVIDE', t, plank)); jt = rng(N, L, mth(N, L, 'MINIMUM', f_, mth(N, L, 'SUBTRACT', 1.0, f_)), 0.0, 0.006, 1.0, 0.0); c = mix(N, L, mth(N, L, 'MULTIPLY', jt, 0.8), c, lin("#0c0704"))
        uv = cxyz(N, L, mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', s, DS0), DS1 - DS0), mth(N, L, 'DIVIDE', t, DT), 0.0); mk = sep(N, L, image(N, L, desk_marks(), "desk_marks", uv)); scr, ink, worn = mk[0], mk[1], mk[2]
        w_ = mth(N, L, 'MULTIPLY', worn, rng(N, L, noise(N, L, scaled(N, L, Q, (1, 1.8, 1)), 9.0, 4.0, 0.65), 0.36, 0.60, 0.0, 1.0)); c = mix(N, L, mth(N, L, 'MULTIPLY', w_, 0.42), c, lin("#96714a"))
        grime = rng(N, L, noise(N, L, Q, 14.0, 4.0, 0.65), 0.52, 0.72, 0.0, 0.45); c = mix(N, L, grime, c, lin("#1c1109")); c = mix(N, L, mth(N, L, 'MULTIPLY', scr, 0.85), c, lin("#b08a60")); c = mix(N, L, mth(N, L, 'MULTIPLY', ink, 0.85), c, lin("#0b0d14"))
        dust = rng(N, L, noise(N, L, Q, 900.0, 1.0, 0.5), 0.73, 0.76, 0.0, 0.40); c = mix(N, L, dust, c, lin("#a39a8a"))
        smear = rng(N, L, noise(N, L, scaled(N, L, Q, (1, 2.0, 1), .3), 7.0, 4.0, 0.6), 0.38, 0.66, 0.0, 0.17); r_ = mth(N, L, 'ADD', 0.30, smear); r_ = mth(N, L, 'ADD', r_, mth(N, L, 'MULTIPLY', w_, 0.16)); r_ = mth(N, L, 'ADD', r_, mth(N, L, 'MULTIPLY', scr, 0.15)); L.new(r_, b.inputs["Roughness"])
        hgt = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', pore, -0.10), mth(N, L, 'MULTIPLY', scr, -0.45)); hgt = mth(N, L, 'ADD', hgt, mth(N, L, 'MULTIPLY', jt, -0.8)); hgt = mth(N, L, 'ADD', hgt, mth(N, L, 'MULTIPLY', noise(N, L, scaled(N, L, Q, (1, 4.0, 1)), 8.0, 2.0, 0.5), 1.6)); bump(N, L, b, hgt, 0.00030, 0.9); b.inputs["Specular IOR Level"].default_value = 0.42
    else:
        b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = 0.25
    L.new(c, b.inputs["Base Color"]); return m
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
def mottled(name, a, b_, rough, scale=1.2, stretch=(1, 1, 1), spec=0.3):
    m, N, L, b = new_mat(name); n = noise(N, L, scaled(N, L, ocoord(N), stretch), scale, 4.0, 0.6); L.new(mix(N, L, rng(N, L, n, 0.3, 0.7, 0, 1), lin(a), lin(b_)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = spec; return m
def alu():
    """Bead-blasted, dark anodised aluminium with broad faint smears and a little dust."""
    m, N, L, b = new_mat("alu"); P = ocoord(N); b.inputs["Metallic"].default_value = 0.92; g = noise(N, L, P, 5200.0, 1.0, 0.5); sm = rng(N, L, noise(N, L, scaled(N, L, P, (1, 1.8, 1), .5), 13.0, 3.0, 0.55), 0.42, 0.66, 0.0, 1.0)
    d = rng(N, L, noise(N, L, P, 1300.0, 1.0, 0.5), 0.75, 0.78, 0.0, 0.35); c = mix(N, L, mth(N, L, 'MULTIPLY', sm, 0.25), lin("#6d7072"), lin("#565552")); L.new(mix(N, L, d, c, lin("#a39e92")), b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', mth(N, L, 'ADD', 0.36, mth(N, L, 'MULTIPLY', sm, 0.10)), mth(N, L, 'MULTIPLY', d, 0.4)), b.inputs["Roughness"]); bump(N, L, b, g, 0.000006, 0.35); return m
def keycap():
    m, N, L, b = new_mat("keycap"); P = ocoord(N); sm = rng(N, L, noise(N, L, P, 40.0, 3.0, 0.6), 0.40, 0.66, 0.0, 1.0); b.inputs["Base Color"].default_value = lin("#151617"); L.new(rng(N, L, sm, 0, 1, 0.50, 0.36), b.inputs["Roughness"]); return m
def brass():
    """Solid cast brass, handled for decades: one even tone, darker only round screws and in corners (the 'edge' attribute)."""
    m, N, L, b = new_mat("brass"); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0; fine = noise(N, L, P, 420.0, 3.0, 0.6); t = rng(N, L, mth(N, L, 'ADD', attr(N, "edge"), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', fine, 0.5), 0.4)), 0.35, 0.95, 0.0, 0.85)
    L.new(mix(N, L, t, lin("#c4964a"), lin("#4a3518")), b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', 0.24, mth(N, L, 'MULTIPLY', t, 0.28)), b.inputs["Roughness"]); bump(N, L, b, noise(N, L, P, 900.0, 2.0, 0.6), 0.000010, 0.3); return m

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
def page_img(seed, rows, w_=0.145, h_=0.206, k=9000):
    r = random.Random(seed); w, h = int(w_ * k), int(h_ * k); im = Image.new("RGB", (w, h), (172, 161, 137)); d = ImageDraw.Draw(im); n = int((h_ - .030) / .0075)
    for i in range(n): y = (.022 + .0075 * i) * k; d.line([(0, y), (w, y)], fill=(150, 144, 130), width=2)
    for i in range(min(rows, n)):
        y = (.022 + .0075 * i) * k - 5
        if i in (0, 8, 15): strokes(d, .016 * k, .09 * k, y, 21, 46, 6, (38, 42, 58), r, .8); continue
        if i in (1, 9): continue
        strokes(d, .016 * k, (w_ - .012) * k, y, 20, 40, 5, (44, 48, 64), r, r.choice((1, .97, .93, .55)) if i % 5 == 4 else r.uniform(.9, 1))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(.8)))
def paper(name, arr):
    m, N, L, b = new_mat(name); uv = N.new("ShaderNodeUVMap").outputs[0]; im = image(N, L, arr, name, uv, False, 'EXTEND'); n = noise(N, L, scaled(N, L, uv, (1, 1.4, 1)), 3.0, 4.0, 0.6); L.new(mix(N, L, rng(N, L, n, .4, .8, 0, .3), im, lin("#8a7a5c")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.85; b.inputs["Specular IOR Level"].default_value = 0.2
    tl = N.new("ShaderNodeBsdfTranslucent"); L.new(im, tl.inputs[0]); mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.22; L.new(b.outputs[0], mx.inputs[1]); L.new(tl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
def screen_img():
    """A dim page of plain strokes in a grey window: a column of text, a side column, one plain block for a picture."""
    w, h = 1440, 900; r = random.Random(4); im = Image.new("RGB", (w, h), (30, 35, 39)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, 34), fill=(44, 50, 54)); d.rectangle((300, 70, 1120, h), fill=(132, 136, 132)); y = 140
    strokes(d, 380, 860, y, 19, 40, 7, (40, 44, 48), r); y += 60
    for i in range(24):
        if i == 7: y += 34; continue
        if y > h: break
        strokes(d, 380, 1040, y + 14, 13, 21, 4, (62, 66, 68), r, .5 if i in (6, 13) else 1); y += 38 if i not in (6, 13) else 60
    for i in range(16): strokes(d, 40, 250, 110 + i * 40, 13, 19, 4, (96, 104, 106), r, r.uniform(.4, .9))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(.6)))
def board():
    """A slate-green board, wiped badly: chalk left in broad arcs, and a few lines of plain strokes still on it."""
    r = random.Random(12); w, h = 2000, 760; im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im)
    for i in range(26): x, y = r.uniform(0, w), r.uniform(0, h); a = r.uniform(150, 420); d.arc((x - a, y - a * .7, x + a, y + a * .7), r.uniform(180, 230), r.uniform(280, 340), fill=r.randrange(8, 20), width=r.randrange(60, 130))
    im = im.filter(ImageFilter.GaussianBlur(26)); d = ImageDraw.Draw(im)
    for x0, n_, y0 in ((60, 4, 250), (720, 7, 110), (1420, 3, 420)):
        for i in range(n_): strokes(d, x0, x0 + 480, y0 + i * 62, 13, 34, 4, 120, r, r.uniform(.45, 1))
    m, N, L, b = new_mat("board"); uv = cxyz(N, L, mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', sep(N, L, ocoord(N))[0], BX0), BX1 - BX0), mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', sep(N, L, ocoord(N))[2], 1.3), 2.3), 0.0)
    t = image(N, L, np.stack([np.asarray(im.filter(ImageFilter.GaussianBlur(1)))] * 3, -1), "chalk", uv); L.new(mix(N, L, t, lin("#101a16"), lin("#c9c6b8")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .75; b.inputs["Specular IOR Level"].default_value = .2; return m
BX0, BX1 = -5.9, 1.6                                                        # the boards, along the front wall
GLOW = []        # emission_sampling is fixed below: on AUTO, Cycles starts or stops sampling a mesh as a light when its strength crosses a threshold, and the whole room jumps
def screen_mat(name, power, arr=None, col=None):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin("#050607"); b.inputs["Roughness"].default_value = 0.22; v = N.new("ShaderNodeValue"); v.outputs[0].default_value = power; GLOW.append((v, power)); m.cycles.emission_sampling = 'FRONT'; L.new(v.outputs[0], b.inputs["Emission Strength"])
    if arr is not None: L.new(image(N, L, arr, name, N.new("ShaderNodeUVMap").outputs[0], False), b.inputs["Emission Color"])
    else: b.inputs["Emission Color"].default_value = lin(col)
    return m
def outdoors():
    """What stands outside the windows: a pale morning sky low down between trees, never in focus."""
    m = bpy.data.materials.new("outdoors"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; P = ocoord(N); x, y, z = sep(N, L, P); n = noise(N, L, scaled(N, L, P, (1, 1, 0.8)), 0.75, 5.0, 0.6); tree = rng(N, L, mth(N, L, 'SUBTRACT', n, mth(N, L, 'MULTIPLY', z, 0.018)), 0.36, 0.50, 0.0, 1.0)
    c = mix(N, L, tree, mix(N, L, rng(N, L, z, 0, 9, 0, 1), lin("#c9bda0"), lin("#a9b9c0")), mix(N, L, rng(N, L, n, .4, .7, 0, 1), lin("#7d8765"), lin("#525e45"))); e = N.new("ShaderNodeEmission"); L.new(c, e.inputs[0]); e.inputs[1].default_value = OUT_STR; L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
OUT_STR = 0.85
MATS = dict(OAK=oak("oak_hero", "#33200f", "#8a6036", hero=True), OAKF=oak("oak_far", "#2e1d0d", "#573c22", rough=.85), OAKP=oak("oak_panel", "#2f1d0f", "#74502e", plank=.4), SEAT=oak("oak_seat", "#4a2c14", "#a87440", rough=.5, plank=.5), FLOOR=oak("oak_floor", "#17100a", "#38281b", rough=.55, plank=.14), IRON=plain("iron", "#14171a", .45, .3),
    ALU=alu(), KEY=keycap(), BLACK=plain("black", "#0a0b0c", .4), BEZEL=plain("bezel", "#060708", .22), RUBBER=plain("rubber", "#0c0c0c", .8), PAD=plain("pad", "#5c5f61", .33, .85), BRASS=brass(), DARK=plain("slot", "#030303", .9, spec=0), STEEL=plain("steel", "#8b8d90", .25, 1.0),
    LAC=plain("pen_lacquer", "#0d1f1c", .16), CLOTH=mottled("cover", "#14181c", "#1d2226", .8, 900.0), WALL=mottled("plaster", "#5f584a", "#716a58", .9), WALLD=mottled("plaster_window_side", "#565448", "#65624f", .9), BOARD=board(), CHALK=plain("chalk_rail", "#6b6558", .8), FRAME=plain("window_frame", "#4b4a40", .55), STONE=mottled("podium", "#2a2620", "#3a342b", .6), LEAF=plain("leaf", "#2b3a1c", .6), BARK=plain("bark", "#2a221a", .9), DUST=plain("dust", "#cfc8b8", .9), BOOK1=plain("book1", "#4a1f1a", .7), BOOK2=plain("book2", "#1e2c38", .7), PAPERF=plain("paper_far", "#8f8872", .9),
    PAGEL=paper("page_left", page_img(3, 23)), PAGER=paper("page_right", page_img(8, 13)), PAGEB=paper("page_blank", page_img(9, 0)), PEDGE=mottled("page_edges", "#8a7f66", "#a2967a", .9, 300.0, (1, 1, 14)), SCREEN=screen_mat("screen", .50, screen_img()), SCR2=screen_mat("screen_far", .50, screen_img()), OUT=outdoors())
FLAT = dict(OAK=(.5, .32, .18), OAKF=(.45, .29, .16), OAKP=(.33, .21, .12), SEAT=(.6, .4, .22), FLOOR=(.2, .15, .1), BRASS=(1, .75, .2), WALL=(.5, .5, .45), WALLD=(.45, .45, .4), BOARD=(.07, .1, .1), PAGEL=(.9, .85, .7), PAGER=(.9, .85, .7), PAGEB=(.8, .75, .6), SCREEN=(.5, .6, .65), SCR2=(.4, .6, .8), OUT=(.7, .8, .8), LEAF=(.2, .4, .1), ALU=(.6, .6, .62), PAD=(.5, .5, .5), FRAME=(.35, .35, .3))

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
    def sweep(s, prof, r0, p0, p1, mat, n=None, tdir=1, seed=None, s0=0.0, closed=True, ew=None):
        """A profile [(outward from r0, z)] carried round the arc from p0 to p1 (radians)."""
        n = n or max(4, int(abs(p1 - p0) / math.radians(1.5))); m = len(prof); q = R.random() if seed is None else seed; tl = [0.0]
        for a, b in zip(prof, prof[1:]): tl.append(tl[-1] + math.dist(a, b))
        v, st, e = [], [], []
        for i in range(n + 1):
            p = p0 + (p1 - p0) * i / n
            for k, (d, z) in enumerate(prof): v.append(((r0 + d) * math.sin(p), -(r0 + d) * math.cos(p), z)); st.append((p * r0 - s0, tl[k] * tdir, q)); e.append(ew[k] if ew else 0)
        f = [(i * m + k, i * m + (k + 1) % m, (i + 1) * m + (k + 1) % m, (i + 1) * m + k) for i in range(n) for k in range(m if closed else m - 1)]; s.add(v, f + ([tuple(range(m))[::-1], tuple(range(n * m, n * m + m))] if closed else []), mat, st, e)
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

# ── the hall ─────────────────────────────────────────────────────────────────
NR, R0, DR, RISE, DEEP, DESK = 6, 3.3, 0.90, 0.33, 0.42, 0.75                     # rows, radius of the lowest, step back, step up, desk depth, desk height
rad = math.radians; rk = lambda k: R0 + DR * k; zk = lambda k: RISE * (k + 1); SLOPE = rad(2.5); HR = NR - 1
AISLE = (rad(-33), rad(-24)); SEG = [(rad(-84), AISLE[0]), (AISLE[1], rad(66))]
def frame(k, phi, X=0.0, Y=0.0, rz=0.0):
    """On row k's desk top: X to the right along the row, Y from the sitter's edge toward the stage."""
    r = rk(k) + DEEP; return Matrix.Translation((r * math.sin(phi), -r * math.cos(phi), zk(k) + DESK)) @ Matrix.Rotation(phi, 4, 'Z') @ Matrix.Rotation(SLOPE, 4, 'X') @ Matrix.Translation((X, Y, 0)) @ Matrix.Rotation(rz, 4, 'Z')
PHI = rad(33); HS = PHI * (rk(HR))                                          # where the hero stands on the top row
hall, desk = Kit(), Kit()
def desk_prof(k, fine):
    """From the stage side: a low upstand, a pencil groove, the sloping top, a round nosing toward the sitter."""
    z = zk(k) + DESK; tp = lambda d: z + (DEEP - d) * math.tan(SLOPE); q = 7 if fine else 4
    p = [(0, z - .012), (0, z + .030), (.002, z + .0345), (.012, z + .0345), (.0145, z + .031), (.0150, tp(.015))] ; p += [(.030, tp(.03)), (.033, tp(.033) - .004), (.038, tp(.038) - .006), (.043, tp(.043) - .004), (.046, tp(.046))]
    p += [(d, tp(d)) for d in np.linspace(.07, DEEP - .016, 9 if fine else 3)]; rr = .014; p += [(DEEP - rr + rr * math.sin(a), z - rr + rr * math.cos(a)) for a in np.linspace(.15, math.pi, q)]; p += [(.03, z - .028)]; return p
for k in range(NR):
    r, z = rk(k), zk(k)
    for a, b in SEG:
        (desk if k == HR else hall).sweep(desk_prof(k, k == HR), r, a, b, "OAK" if k == HR else "OAKF", s0=HS if k == HR else 0, n=int((b - a) / rad(.6)) if k == HR else None)
        hall.sweep([(.0, z - RISE), (.0, z + DESK - .012), (.028, z + DESK - .012), (.028, z - RISE)], r, a, b, "OAKP")                                      # the front panel, also the back rest of the row below
        hall.sweep([(.0, z - .02), (.0, z), (DR + .01, z), (DR + .01, z - .02)], r, a, b, "FLOOR")
        for p in (a, b):                                                    # row ends: a solid board with a cap
            hall.T = Matrix.Translation(((r) * math.sin(p), -(r) * math.cos(p), 0)) @ Matrix.Rotation(p, 4, 'Z'); hall.box(-.02, .02, -DEEP - .03, .01, z - .01, z + DESK + .045, "OAKP", .006, 2); hall.box(-.028, .028, -DEEP - .045, .02, z + DESK + .045, z + DESK + .075, "SEAT", .008, 1)
        n = int((b - a) * (r + .5) / .56)
        for i in range(n):                                                  # fold-down seats, hung on the panel of the row above; a few were left down
            if k == HR: break
            p = a + (b - a) * (i + .5) / n; rs = rk(k + 1); M = Matrix.Translation((rs * math.sin(p), -rs * math.cos(p), z + .43)) @ Matrix.Rotation(p, 4, 'Z'); down = R.random() < .22; hall.T = M @ Matrix.Translation((0, .05, 0)) @ Matrix.Rotation(rad(3 if down else 81) , 4, 'X') if not down else M @ Matrix.Translation((0, .05, 0)) @ Matrix.Rotation(rad(-3), 4, 'X')
            nx = 7; w = .205; v, st = [], []
            for zz in (0, .020):
                for j in range(6):
                    for q in range(nx): x = -w + 2 * w * q / (nx - 1); y = .36 * j / 5; cr = .025 * (1 if j in (0, 5) else 0) * (1 if q in (0, nx - 1) else 0); v.append((x * (1 - (.10 if j == 5 else 0) * abs(x) / w), y - (cr if j == 5 else -cr), zz - .012 * (1 - (x / w) ** 2) * math.sin(math.pi * j / 5))); st.append((x + p * 40, y, p % 1))
            m = 6 * nx; f = [(j * nx + q, j * nx + q + 1, (j + 1) * nx + q + 1, (j + 1) * nx + q) for j in range(5) for q in range(nx - 1)]; f += [tuple(i_ + m for i_ in t[::-1]) for t in f]; rim = [q for q in range(nx)] + [j * nx + nx - 1 for j in range(1, 6)] + [5 * nx + q for q in range(nx - 2, -1, -1)] + [j * nx for j in range(4, 0, -1)]; f += [(rim[i_], rim[(i_ + 1) % len(rim)], rim[(i_ + 1) % len(rim)] + m, rim[i_] + m) for i_ in range(len(rim))]; hall.add(v, f, "SEAT", st)
            hall.T = M
            bv, bs = [], []                                                # its own back rest: a bent board on the panel, clear of the next one
            for y0 in (0, .016):
                for zz, wz in ((.27, .19), (.285, .205), (.40, .212), (.545, .205), (.56, .19)):
                    for q in range(7): x = -wz + 2 * wz * q / 6; bv.append((x, .022 + y0 + .022 * (x / .21) ** 2, zz)); bs.append((x + p * 40, zz, p % 1))
            fc = [(j * 7 + q, j * 7 + q + 1, (j + 1) * 7 + q + 1, (j + 1) * 7 + q) for j in range(4) for q in range(6)]; rm = list(range(7)) + [j * 7 + 6 for j in range(1, 5)] + [28 + q for q in range(5, -1, -1)] + [j * 7 for j in range(3, 0, -1)]
            hall.add(bv, fc + [tuple(i_ + 35 for i_ in t) for t in fc] + [(rm[i_], rm[(i_ + 1) % len(rm)], rm[(i_ + 1) % len(rm)] + 35, rm[i_] + 35) for i_ in range(len(rm))], "SEAT", bs)
            for sx in (-.23, .23): hall.box(sx - .012, sx + .012, 0, .075, -.10, .06, "IRON", .004)
        hall.T = Matrix.Identity(4)
        for i in range(0, n + 1, 3):                                        # cast iron standards under the desk
            p = a + (b - a) * (i + .02) / (n + .04); hall.T = Matrix.Translation((r * math.sin(p), -r * math.cos(p), z)) @ Matrix.Rotation(p, 4, 'Z'); hall.box(-.012, .012, -.10, -.05, 0, DESK - .03, "IRON", .004); hall.box(-.012, .012, -.34, -.05, DESK - .07, DESK - .028, "IRON", .004)
        hall.T = Matrix.Identity(4)
    a, b = AISLE; hall.sweep([(-.0, z - RISE), (-.0, z), (DR + .02, z), (DR + .02, z - RISE)], r, a, b, "FLOOR"); hall.sweep([(-.30, z - RISE), (-.30, z - RISE / 2), (.0, z - RISE / 2), (.0, z - RISE)], r, a, b, "FLOOR")      # steps up the aisle
top = zk(HR); hall.sweep([(.88, top - .4), (.88, top), (4, top), (4, top - .4)], rk(HR), rad(-84), rad(80), "FLOOR")
WX, WY, WT = -8.7, 3.6, 0.42                                                # window wall, board wall, wall thickness
hall.box(-9, 9, -9, WY + .1, -.1, 0, "STONE"); hall.box(-3.9, 3.2, .9, WY, 0, .16, "STONE", .01)       # floor and a low podium
# board wall: panelled below, two pairs of sliding boards, plaster above
hall.box(WX - .1, 9, WY, WY + .2, -.1, 12, "WALL"); hall.box(WX, 9, WY - .05, WY, 0, 1.05, "OAKP", .01); hall.box(WX, 9, WY - .08, WY, 1.05, 1.12, "SEAT", .015)
for i in range(18): x = WX + .15 + i * .92; hall.box(x, x + .72, WY - .075, WY - .045, .18, .92, "OAKF", .015, 2)
hall.box(BX0 - .12, BX1 + .12, WY - .06, WY, 1.12, 3.72, "OAKP", .01)
for i in range(3):
    x0 = BX0 + i * (BX1 - BX0) / 3; x1 = x0 + (BX1 - BX0) / 3 - .06
    for j, (z0, dy) in enumerate(((1.30, .13), (2.46, .10))): hall.box(x0, x1, WY - dy, WY - dy + .025, z0, z0 + 1.12, "BOARD", .004); [hall.box(x0 - .0, x1 + .0, WY - dy - .012, WY - dy + .028, q, q + .05, "SEAT", .008) for q in (z0 - .03, z0 + 1.10)]
    hall.box(x1 + .0, x1 + .06, WY - .16, WY - .02, 1.2, 3.72, "SEAT", .008, 2)
hall.box(BX0, BX1, WY - .22, WY - .05, 1.18, 1.215, "SEAT", .008)
# lectern and a long demonstration bench
LX, LY = -2.35, 1.35; hall.T = Matrix.Translation((LX, LY, .16)) @ Matrix.Rotation(rad(8), 4, 'Z'); hall.box(-.30, .30, -.22, .22, 0, .08, "OAKP", .01); hall.box(-.25, .25, -.17, .17, .08, .98, "OAKF", .01, 2); hall.box(-.19, .19, -.185, -.165, .18, .88, "SEAT", .012, 2); hall.box(-.29, .29, -.21, .21, .96, 1.0, "SEAT", .01)
hall.T = hall.T @ Matrix.Translation((0, 0, 1.0)) @ Matrix.Rotation(rad(-16), 4, 'X'); hall.box(-.33, .33, -.25, .27, .05, .08, "SEAT", .008); hall.box(-.33, .33, .22, .27, .08, .11, "SEAT", .006); hall.box(-.27, .27, -.18, .19, -.08, .05, "OAKF"); hall.box(-.12, .10, -.05, .18, .08, .09, "PAPERF", .001)
hall.T = Matrix.Translation((.9, 1.9, .16)); hall.box(-1.7, 1.7, -.38, .38, .86, .91, "SEAT", .008); hall.box(-1.6, 1.6, -.32, .32, 0, .86, "OAKP", .01)
[hall.box(-1.5 + i * .78, -1.5 + i * .78 + .66, -.345, -.315, .12, .78, "OAKF", .012, 2) for i in range(4)]; hall.T = Matrix.Identity(4)
# window wall: tall windows in deep reveals, glazing bars, a panelled sill
WW, WZ0, WZ1, WP = 1.55, 1.25, 8.6, 2.45; SUN_AZ, SUN_EL = rad(100), rad(20)            # the sun stands SUN_AZ left of +y
hp = frame(HR, PHI) @ Vector((0, .15, 0)); wy0 = hp.y + (hp.x - WX) * math.cos(SUN_AZ) / math.sin(SUN_AZ) + .10; WINS = [wy0 + WP * i for i in range(-2, 5) if wy0 + WP * i + WW / 2 < WY - .25]
ed = [-13] + [e for y in WINS for e in (y - WW / 2, y + WW / 2)] + [WY + .1]
for a, b in zip(ed[::2], ed[1::2]): hall.box(WX - WT, WX, a, b, -.1, 14, "WALLD", .02); hall.box(WX - .02, WX + .05, a, b, 0, 1.05, "OAKP", .01, 1); hall.box(WX, WX + .10, a, b, 1.05, 1.12, "SEAT", .015, 1)
for y in WINS:
    hall.box(WX - WT, WX, y - WW / 2 - .02, y + WW / 2 + .02, -.1, WZ0, "WALLD"); hall.box(WX - WT, WX, y - WW / 2 - .02, y + WW / 2 + .02, WZ1, 14, "WALLD"); hall.box(WX - .25, WX + .12, y - WW / 2 - .08, y + WW / 2 + .08, WZ0, WZ0 + .05, "SEAT", .015, 1); hall.box(WX - .02, WX + .05, y - WW / 2, y + WW / 2, 0, 1.2, "OAKP", .01, 1)
    X0, X1 = WX - .33, WX - .27
    for s_ in (-1, 0, 1): c_ = y + s_ * (WW / 2 - .035); w_ = .045 if s_ else .038; hall.box(X0, X1, c_ - w_, c_ + w_, WZ0, WZ1, "FRAME", .008)
    for z in (WZ0 + .09, 2.35, 3.40, 4.45, 5.5, 6.6, 7.6, WZ1 - .04): hall.box(X0 + .01, X1 - .01, y - WW / 2, y + WW / 2, z - .032, z + .032, "FRAME", .008)
# things left behind lower down: two more laptops, some books and paper
def small_laptop(k, phi, X, rz, ang=105):
    M = frame(k, phi, X, .19, rz); hall.T = M; hall.rslab(.31, .215, .008, .002, .015, "BLACK"); hall.box(-.13, .13, -.02, .08, .015, .0165, "KEY", .0005); hall.T = M @ Matrix.Translation((0, .105, .014)) @ Matrix.Rotation(rad(ang), 4, 'X'); hall.box(-.155, .155, 0, .205, -.006, 0, "BLACK", .002); hall.add([(-.144, .012, .0007), (.144, .012, .0007), (.144, .194, .0007), (-.144, .194, .0007)], [(0, 1, 2, 3)], "SCR2", uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); hall.T = Matrix.Identity(4)
def books(k, phi, X, items):
    z = 0
    for w, d, h, rz, mt in items: hall.T = frame(k, phi, X, .20, rz) @ Matrix.Translation((0, 0, z)); hall.box(-w / 2, w / 2, -d / 2, d / 2, 0, h, mt, .002); (hall.box(-w / 2 + .004, w / 2 + .001, -d / 2 - .0006, d / 2 + .0006, .003, h - .003, "PAPERF", .0005) if h > .012 else None); z += h
    hall.T = Matrix.Identity(4)
EXTRA = [("L", 4, 22.3, 0, -.12), ("L", 3, 29.5, 0, .10), ("L", 2, -52, 0, -.1), ("B", 4, 36, 1), ("B", 3, -45, 1), ("B", 4, -50, 0), ("B", 2, 14, 1)]
for e in EXTRA:
    if e[0] == "L": small_laptop(e[1], rad(e[2]), e[3], e[4])
    else: books(e[1], rad(e[2]), 0, [(.17, .24, .028, .2, "BOOK1"), (.16, .22, .02, -.1, "BOOK2")] if e[3] == 0 else [(.30, .21, .004, .1, "PAPERF"), (.15, .21, .016, .5, "BOOK2")])
HALL = hall.obj("hall")

# ── the hero desk's inkwell: a cast brass ring let into the oak, a hinged lid with a small knob, two screws ──
desk.obj("top_row"); ink_ = Kit(); HM = frame(HR, PHI); INK = (-0.485, 0.265)
ink_.T = HM @ Matrix.Translation((*INK, .0002)) @ Matrix.Rotation(rad(-25), 4, 'Z') @ Matrix.Scale(1.2, 4); ink_.lathe([(-.004, .0290), (.0012, .0290), (.0024, .0284), (.0030, .0272), (.0031, .0225), (.0026, .0218), (.0010, .0216)], "BRASS", 72, [.7, .5, .1, 0, .1, .6, .9])
ink_.lathe([(.0010, .0208), (.0038, .0208), (.0050, .0203), (.0056, .0192), (.0066, .0150), (.0074, .0090), (.0077, .0050), (.0080, .0036), (.0092, .0028), (.0106, .0032), (.0122, .0046), (.0136, .0046), (.0146, .0034), (.0150, .0012)], "BRASS", 72, [.9, .3, 0, 0, 0, .1, .5, .8, .5, .1, 0, 0, 0, 0])
T_ = ink_.T; ink_.T = T_ @ Matrix.Translation((-.0095, .0238, .0048)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'); ink_.lathe([(0, .0022), (.0006, .0028), (.0184, .0028), (.0190, .0022)], "BRASS", 24, [.5, .1, .1, .5]); ink_.T = T_
INKO = ink_.obj("inkwell")

# ── the laptop: invented, dark anodised aluminium, no mark on it ──
LP = Kit(); LW, LD, LH = .304, .212, .0098; LID = 108
LP.rslab(LW, LD, .011, .0022, .0022 + LH, "ALU", .0016, 10); zt = .0022 + LH
for sx in (-1, 1):
    for sy in (-1, 1): LP.T = Matrix.Translation((sx * .125, sy * .085, 0)); LP.lathe([(0, .006), (.0024, .0065)], "RUBBER", 20)
LP.T = Matrix.Identity(4); LP.box(-.1335, .1335, -.0165, .0865, zt - .001, zt + .00015, "BLACK", .0001); LP.rslab(.112, .066, .004, zt - .001, zt + .0002, "PAD", .0001); LP.v[-4 * 8 * 8:] = [(x, y - .0655, z) for x, y, z in LP.v[-4 * 8 * 8:]]
U = .01905 * .97; ROWS = [[1] * 14 , [1] * 13 + [1.0], [1.5] + [1] * 11 + [1.5], [1.75] + [1] * 10 + [2.25], [2.25] + [1] * 9 + [2.75], [1, 1, 1, 1.25, 5.5, 1.25, 1, 1, 1]]
for j, row in enumerate(ROWS):
    tot = sum(row); y = .0785 - j * .0171; u = 14.0 / tot * .0188; x = -7 * .0188
    for w in row: LP.box(x + .0013, x + w * u - .0013, y - .0072 + (.003 if j == 0 else 0), y + .0072 - (.001 if j == 0 else 0), zt - .0004, zt + .0011, "KEY", .0005); x += w * u
hinge = Matrix.Translation((0, LD / 2 - .006, zt + .0008)); LP.T = hinge @ Matrix.Translation((-.105, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'); LP.lathe([(0, .0034), (.0005, .0040), (.2095, .0040), (.21, .0034)], "BLACK", 20)
LM = hinge @ Matrix.Rotation(rad(LID), 4, 'X') @ Matrix.Translation((0, LD / 2 + .002, 0)); LP.T = LM; LP.rslab(LW, LD, .011, -.0046, 0.0, "ALU", .0013, 10); LP.rslab(LW - .004, LD - .004, .0095, -.0002, .0003, "BEZEL", .0001, 10)
sw, sh = .1445, .0905; LP.add([(-sw, -sh + .002, .00045), (sw, -sh + .002, .00045), (sw, sh + .002, .00045), (-sw, sh + .002, .00045)], [(0, 1, 2, 3)], "SCREEN", uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); LP.T = LM @ Matrix.Translation((0, .1005, .0002)); LP.lathe([(0, .0016), (.0003, .0015)], "DARK", 16)
lap = LP.obj("laptop"); lap.matrix_world = HM @ Matrix.Translation((-.215, .205, .0003)) @ Matrix.Rotation(rad(-7), 4, 'Z')

# ── the notebook: open, sewn, cloth boards; its top right leaf is free ──
PW, PH, TL, TR = .143, .203, .0055, .0075
def rest(l, T): return T * (1 - math.exp(-l / .012)) * (1 - .10 * (l / PW) ** 2) + .0022
NB = Kit(); NB.box(-PW - .004, PW + .004, -PH / 2 - .003, PH / 2 + .003, 0, .0020, "CLOTH", .0008); nu, nv = 40, 3
for sgn, T, mt in ((-1, TL, "PAGEL"), (1, TR, "PAGEB")):
    v, uv = [], []
    for i in range(nu + 1):
        l = PW * (i / nu) ** 1.5; x = sgn * (l * .994)
        for j in range(nv + 1): v.append((x, -PH / 2 + PH * j / nv, rest(l, T))); uv.append(((1 - l / PW) if sgn < 0 else l / PW, j / nv))
    NB.add(v, [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)], mt, uv=uv)
    out = [(sgn * PW * (i / nu) ** 1.5 * .994, rest(PW * (i / nu) ** 1.5, T)) for i in range(nu + 1)]; ex = out[-1][0] + sgn * .0008
    for y in (-PH / 2, PH / 2): q = [(x, y, z) for x, z in out] + [(x, y, .002) for x, z in out]; n = nu + 1; NB.add(q, [(i, i + 1, n + i + 1, n + i) for i in range(nu)], "PEDGE")
    NB.add([(out[-1][0], -PH / 2, out[-1][1]), (out[-1][0], PH / 2, out[-1][1]), (ex, PH / 2, .002), (ex, -PH / 2, .002)], [(0, 1, 2, 3)], "PEDGE")
NM = HM @ Matrix.Translation((.150, .195, .0003)) @ Matrix.Rotation(rad(-11), 4, 'Z'); nb = NB.obj("notebook", 60); nb.matrix_world = NM
NU, NV = 44, 24
def leaf(lift, ripple=0.0):
    """The free leaf: held at the sewing, bent up by the draught, the far corner first. lift 0 = lying on the block."""
    P_ = np.zeros((NU + 1, NV + 1, 3)); dl = PW / NU
    for j in range(NV + 1):
        v = j / NV; w = lift * (.50 + .50 * v); x, z = 0.0, rest(0, TR) + .0004
        for i in range(NU + 1):
            l = i * dl; P_[i, j] = (x, -PH / 2 + PH * v, z); th0 = math.atan((rest(l + dl, TR) - rest(l, TR)) / dl); u = l / PW
            th = th0 * (1 - .5 * w) + w * (.62 * min(1, u / .10) + .35 * math.sin(math.pi * min(1, u * 1.1)) - .55 * u) + ripple * .16 * u * math.sin(TAU * (.9 * u + .35 * v)); x += dl * math.cos(th); z += dl * math.sin(th)
    return P_.reshape(-1, 3)
LF = Kit(); LF.add(leaf(0), [(i * (NV + 1) + j, (i + 1) * (NV + 1) + j, (i + 1) * (NV + 1) + j + 1, i * (NV + 1) + j + 1) for i in range(NU) for j in range(NV)], "PAGER", uv=[(i / NU, j / NV) for i in range(NU + 1) for j in range(NV + 1)]); lf = LF.obj("leaf", 180); lf.matrix_world = NM
POSES = [0, .15, .35, .6, .85, 1.1]; lf.shape_key_add(name="Basis"); LK = []
for p in POSES[1:]: k = lf.shape_key_add(name="lift%.2f" % p); k.data.foreach_set("co", leaf(p).ravel()); LK.append(k)
RIP = lf.shape_key_add(name="ripple"); RIP.data.foreach_set("co", (leaf(0) + (leaf(.6, 1.0) - leaf(.6))).ravel()); RIP.slider_min = -1

# ── the pen: dark lacquer, steel clip, on the left page ──
PN = Kit(); PN.lathe([(0, .0007), (.003, .0012), (.012, .0030), (.013, .0036), (.055, .0050), (.0735, .0053)], "LAC", 32); PN.lathe([(.0735, .0055), (.0750, .0055)], "STEEL", 32); PN.lathe([(.0750, .0056), (.120, .0054), (.131, .0050), (.1335, .0044), (.1345, .0030)], "LAC", 32); PN.lathe([(.1345, .0030), (.1365, .0028), (.1370, .0015)], "STEEL", 24)
PN.box(-.0014, .0014, .0058, .0070, .088, .130, "STEEL", .0004); PN.box(-.0014, .0014, .0040, .0070, .127, .130, "STEEL", .0004); PN.T = Matrix.Translation((0, .0064, .090)); PN.lathe([(-.002, .0010), (0, .0017), (.002, .0010)], "STEEL", 16)
pen = PN.obj("pen"); pen.matrix_world = NM @ Matrix.Translation((-.098, -.062, .0131)) @ Matrix.Rotation(rad(66), 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'Y') @ Matrix.Rotation(rad(125), 4, 'Z')

# ── outside: a pale sky with trees, and boughs that sway in front of the windows ──
OB = Kit(); OB.add([(-17, -16, -2), (-17, 22, -2), (-17, 22, 16), (-17, -16, 16)], [(0, 1, 2, 3)], "OUT"); out_ = OB.obj("outdoors"); out_.visible_shadow = out_.visible_diffuse = False
BOUGHS = []
def bough(loc, seed, n):
    r = random.Random(seed); k = Kit()
    for b_ in range(5):
        a = r.uniform(-1.0, 1.0); ln = r.uniform(.8, 1.5); tip = Vector((r.uniform(-.3, .3), ln * math.sin(a), -ln * math.cos(a) * .8)); pts = [Vector((0, 0, .6)).lerp(tip, t) + Vector((0, .12 * math.sin(3 * t), .15 * math.sin(math.pi * t))) for t in np.linspace(0, 1, 7)]; k.tube(pts, .012, "BARK", 5)
        for i in range(n // 5):
            t = r.uniform(.25, 1.0); c_ = pts[0].lerp(tip, t) + Vector((r.gauss(0, .12), r.gauss(0, .16), r.gauss(-.05, .14))); l_ = r.uniform(.09, .15); w_ = l_ * .30; k.T = Matrix.Translation(c_) @ Matrix.Rotation(r.uniform(0, TAU), 4, 'Z') @ Matrix.Rotation(r.uniform(-1.2, 1.2), 4, 'X') @ Matrix.Rotation(r.uniform(.4, 2.6), 4, 'Y'); p = [(w_ * math.sin(math.pi * t_ ** .8), 0, l_ * t_) for t_ in np.linspace(0, 1, 6)]; k.add(p + [(-x, y, z) for x, y, z in p[1:-1][::-1]], [tuple(range(10))], "LEAF"); k.T = Matrix.Identity(4)
    o = k.obj("bough", 180); o.location = loc; o.visible_diffuse = o.visible_glossy = False; BOUGHS.append(o)
SUNV = Vector((-math.sin(SUN_AZ) * math.cos(SUN_EL), math.cos(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_EL)))                        # toward the sun
hb = hp + SUNV * ((hp.x - WX + 1.6) / -SUNV.x * -1 if SUNV.x > 0 else (hp.x - WX + 1.6) / -SUNV.x)
bough(hb + Vector((0, .42, .42)), 1, 70); bough(hb + Vector((-.5, -.55, .60)), 2, 70)
for i, y in enumerate(WINS):
    if abs(y - wy0) > .5: bough(Vector((WX - 1.7 - .3 * (i % 2), y + .4 * (-1) ** i, 4.3 + .5 * (i % 3))), 10 + i, 60); bough(Vector((WX - 2.3, y - .5 * (-1) ** i, 6.3)), 30 + i, 50)

bough(Vector((WX - 1.7, -6.45, 5.75)), 51, 150); bough(Vector((WX - 1.9, -7.0, 5.6)), 52, 120)      # these keep the sun on the third row down to flecks

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
SUN = 26.0; sl = bpy.data.lights.new("sun", 'SUN'); sl.color = (1.0, .74, .47); sl.energy = SUN; sl.angle = rad(.4); so = bpy.data.objects.new("sun", sl); sc.collection.objects.link(so); so.rotation_euler = (-SUNV).to_track_quat('-Z', 'Y').to_euler()
COOL = (.70, .85, 1.0)
for y in WINS: o = area("sky", COOL, 430, WW * .9, (WX + .02, y, 3.9), (WX + 6, y, 1.2), sy=5.6); o.visible_camera = o.visible_glossy = False
fill = area("fill", (.92, .93, 1.0), 260, 5.0, (6.5, -9.5, 8.0), (-3.5, -1.5, .8)); fill.visible_camera = fill.visible_glossy = False                      # the pale back wall and ceiling, giving some of the light back
card = area("brass_card", (1.0, .84, .62), .9, .30, HM @ Vector((-.75, .75, .45)), HM @ Vector((*INK, .01)), sy=.2); card2 = area("brass_front", (1.0, .88, .70), .5, .25, HM @ Vector((-.30, -.35, .45)), HM @ Vector((*INK, .01)))      # what the brass mirrors
only = bpy.data.collections.new("brass_only"); only.objects.link(INKO); card.light_linking.receiver_collection = card2.light_linking.receiver_collection = only
bounce = area("bounce", (1.0, .86, .68), 210, 3.0, (6.0, 1.8, 4.2), (-4.2, -3.2, 1.6), sy=2.0); bounce.visible_camera = bounce.visible_glossy = False            # sunlit floor and right wall, back on the fronts of the far rows
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = lin("#4a5a66"); wd.node_tree.nodes["Background"].inputs[1].default_value = 0.55

# ── dust: a few specks in the sun ──
rd = random.Random(21); DU = []
DK = Kit(); DK.lathe([(-.95, .3), (-.5, .87), (0, 1), (.5, .87), (.95, .3)], "DUST", 10); d0 = DK.obj("dust0", 180)
for i in range(16):
    o = d0 if i == 0 else bpy.data.objects.new("dust%d" % i, d0.data)
    if i: sc.collection.objects.link(o)
    s_ = rd.uniform(.00035, .00065); o.scale = (s_, s_, s_); o.visible_shadow = o.visible_diffuse = o.visible_glossy = False; DU.append((o, HM @ Vector((rd.uniform(-.55, .45), rd.uniform(-.15, .75), rd.uniform(.06, .42))), rd.uniform(0, TAU), rd.uniform(.03, .07), rd.choice((1, 1, 2)), rd.uniform(0, TAU)))

# ── camera and motion: everything keyed on every frame, past both ends of the loop ──
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.lens = 46; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.dof.aperture_fstop = 4.0; cam.clip_start = .05; cam.clip_end = 200
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
CAM0 = HM @ Vector((.40, -1.00, .61)); AIM = HM @ Vector((-.14, .55, .125)); FOCUS = HM @ Vector((-.02, .14, .02))
def cam_at(f):
    ph = TAU * (f - 1) / NF; side = HM.to_3x3() @ Vector((1, .25, 0)); loc = CAM0 + side * (.026 * math.sin(ph)) + Vector((0, 0, .010 * math.sin(ph + 1.1))) + (AIM - CAM0).normalized() * (.035 * (.5 - .5 * math.cos(ph)))
    q = (AIM - loc).to_track_quat('-Z', 'Y'); return loc, q.to_euler(), (FOCUS - loc).dot(q @ Vector((0, 0, -1)))
S_ = lambda f, c, p=0.0: math.sin(TAU * c * (f - 1) / NF + p)
def sm(x): x = min(1, max(0, x)); return x * x * x * (x * (6 * x - 15) + 10)
def gust(f, t0, up, hold, dn): t = ((f - 1) / FPS - t0) % 10.0; return sm(t / up) * (1 - sm((t - up - hold) / dn))
def lift_at(f):
    """Two draughts in ten seconds: a big one that nearly turns the leaf, a small one later. Between them it lies almost still."""
    a, b = gust(f, 1.6, .9, .7, 1.7), gust(f, 6.6, .7, .3, 1.3); return .05 + .02 * S_(f, 3) + .88 * a * (1 + .07 * S_(f, 11)) + .42 * b
def rip_at(f): return (.75 * gust(f, 1.6, .7, 1.1, 1.6) + .5 * gust(f, 6.6, .5, .6, 1.2) + .05) * S_(f, 13, .5)
def lk_at(f):
    l = lift_at(f); w = [0.0] * len(POSES)
    for i in range(len(POSES) - 1):
        if l <= POSES[i + 1] or i == len(POSES) - 2: t = min(1, (l - POSES[i]) / (POSES[i + 1] - POSES[i])); w[i] = 1 - t; w[i + 1] = t; break
    return w[1:]
def bough_at(f, i): g = .65 + .35 * S_(f, 1, i); return (.16 * g * S_(f, 2 + i % 2, i) + .025 * S_(f, 7, 2 * i), .03 * S_(f, 3, i), .13 * g * S_(f, 1 + i % 2, i * 1.7) + .03 * S_(f, 5, i))
def sun_at(f): return 1 + .16 * S_(f, 1, 2.2) + .07 * S_(f, 2, .4)
def glow_at(f): return 1 + .10 * S_(f, 1, .8)
def dust_at(f, d): _, p, a, r_, c, b = d; return p + Vector((r_ * S_(f, c, a), r_ * S_(f, c, b), r_ * .8 * S_(f, 1, a + b)))
if A.loop_only:
    for n_, g_ in dict(cam=lambda f: list(cam_at(f)[0]) + list(cam_at(f)[1]), leaf=lambda f: lk_at(f) + [rip_at(f)], boughs=lambda f: [x for i in range(9) for x in bough_at(f, i)], sun=lambda f: [sun_at(f), glow_at(f)], dust=lambda f: [x for d in DU for x in dust_at(f, d)]).items(): print(n_, "|301 - 1| = %.1e" % max(abs(x - y) for x, y in zip(g_(1), g_(NF + 1))))
    raise SystemExit
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for k, v in zip(LK, lk_at(f)): k.value = v; k.keyframe_insert("value", frame=f)
    RIP.value = rip_at(f); RIP.keyframe_insert("value", frame=f); sl.energy = SUN * sun_at(f); sl.keyframe_insert("energy", frame=f)
    for i, o in enumerate(BOUGHS): o.rotation_euler = bough_at(f, i); o.keyframe_insert("rotation_euler", frame=f)
    for v, p in GLOW: v.outputs[0].default_value = p * glow_at(f); v.outputs[0].keyframe_insert("default_value", frame=f)
    for d in DU: d[0].location = dust_at(f, d); d[0].keyframe_insert("location", frame=f)

os.makedirs(A.out, exist_ok=True)
if A.layout:
    from mathutils.bvhtree import BVHTree
    sc.frame_set(A.start); dg = bpy.context.evaluated_depsgraph_get(); V, F, C = [], [], []
    for o in sc.objects:
        if o.type != 'MESH' or o.name.startswith("dust"): continue
        e = o.evaluated_get(dg); me = e.to_mesh(); n0 = len(V); V += [e.matrix_world @ v.co for v in me.vertices]; ms = list(o.data["mats"])
        for p in me.polygons: F.append([n0 + i for i in p.vertices]); C.append(ms[p.material_index])
    t = BVHTree.FromPolygons(V, F); im = np.zeros((H, W, 3)); M = co.matrix_world; tx = 18 / cam.lens; o_ = M.translation
    for j in range(H):
        for i in range(W):
            d = M.to_3x3() @ Vector(((2 * (i + .5) / W - 1) * tx, (1 - 2 * (j + .5) / H) * tx * H / W, -1)).normalized(); h, n, q, dist = t.ray_cast(o_, d)
            if h is None: continue
            c = np.array(FLAT.get(C[q], (.25, .25, .27))); n = n if n.dot(d) < 0 else -n; l = max(0, n.dot(SUNV)); sh = 0
            if l > 0: sh = 1; g = t.ray_cast(h + n * .002, SUNV); sh = 0 if g[0] is not None and C[g[2]] != "OUT" else 1
            im[j, i] = c * (1 if C[q] in ("OUT", "SCREEN", "SCR2") else .28 + .15 * abs(n.z) + 1.0 * l ** .5 * sh)
    Image.fromarray((np.clip(im, 0, 1) ** .6 * 255).astype(np.uint8)).save(os.path.join(A.out, "layout.png")); print("polys", len(F)); raise SystemExit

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
