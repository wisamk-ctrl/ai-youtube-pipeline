"""call-centre-headset, Blender Cycles: a used telephone headset hanging on its stand at an agent's desk, close and low; call centre soft behind.

A call comes in and nobody is there. Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything
that moves is a pure function of the frame number:
  - the amber lamp on the headset's desk amplifier pulses seven times (frames 20 to 272) and lights the cups and microphone;
  - the agent's own monitor behind goes from its waiting list to an incoming-call card within 8 frames, and back at the end;
    the light it sheds on the headset and the desk phone's display follow;
  - the camera makes one small closed ellipse. The headset hangs still: nobody has touched it.
Gold appears once: the lamp.

  python scene.py --out out/still --start 34 --end 34 --samples 64 --threads 4
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.

Units are metres, at real size. The desk top is z = 0, x to the right, y away from the lens. No texture files, logos or
letters. Marks are plain upright strokes and dots.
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
# ── the used desk top: dark veneer, fine scratches painted once ──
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
# ── materials ────────────────────────────────────────────────────────────────
def vm(N, L, op, a, b):
    m = N.new("ShaderNodeVectorMath"); m.operation = op; L.new(a, m.inputs[0])
    if isinstance(b, tuple): m.inputs[1].default_value = b
    else: L.new(b, m.inputs[1])
    return m.outputs[0]
def vor(N, L, P, scale, feat='SMOOTH_F1'):
    v = N.new("ShaderNodeTexVoronoi"); v.feature = feat; v.inputs["Scale"].default_value = scale; L.new(P, v.inputs["Vector"]); return v.outputs["Distance"]
def leatherette(name, col, worn, rough=.46):
    """Protein leather on a used cushion: fine shallow grain, broad faint smears, the high edge rubbed paler and smoother."""
    m, N, L, b = new_mat(name); P = ocoord(N); big = noise(N, L, P, 38.0, 4.0, .6); mid = noise(N, L, P, 240.0, 3.0, .6); g = vor(N, L, P, 820.0)
    c = mix(N, L, rng(N, L, big, .32, .68, 0, 1), [v * .8 for v in lin(col)[:3]] + [1], [v * 1.25 for v in lin(col)[:3]] + [1]); j = mth(N, L, 'ADD', attr(N, "edge"), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', mid, .5), .55)); w = rng(N, L, j, .50, 1.0, 0, .55)
    c = mix(N, L, w, c, lin(worn)); d = rng(N, L, noise(N, L, P, 1100.0, 1.0, .5), .745, .79, 0, .2); c = mix(N, L, d, c, lin("#8f897c")); L.new(c, b.inputs["Base Color"]); b.inputs["Specular IOR Level"].default_value = .42
    L.new(mth(N, L, 'ADD', rng(N, L, big, .3, .7, rough - .05, rough + .12), mth(N, L, 'MULTIPLY', w, -.06)), b.inputs["Roughness"]); n1 = bump(N, L, b, mth(N, L, 'ADD', mid, big), .00016, .5); bump(N, L, b, g, .00013, .6, n1); return m
def brushed(name, col, rough=.30, dark="#4a4b4c", along=True):
    """Spring steel, brushed along its length ('st'), handled: broad smears, dull patches."""
    m, N, L, b = new_mat(name); st = attr(N, "st", "Vector"); br = noise(N, L, scaled(N, L, st, (14, 2300, 1)), 1.0, 2.0, .6); P = ocoord(N); sm = rng(N, L, noise(N, L, P, 42.0, 4.0, .6), .38, .68, 0, 1); b.inputs["Metallic"].default_value = 1.0
    c = mix(N, L, rng(N, L, br, .3, .7, 0, 1), [v * .80 for v in lin(col)[:3]] + [1], lin(col)); c = mix(N, L, mth(N, L, 'MULTIPLY', sm, .35), c, lin(dark)); e = rng(N, L, attr(N, "edge"), .4, 1, 0, .5); c = mix(N, L, e, c, lin("#c8c8c4")); L.new(c, b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', mth(N, L, 'ADD', rough, mth(N, L, 'MULTIPLY', sm, .14)), rng(N, L, br, .3, .7, -.04, .06)), b.inputs["Roughness"]); bump(N, L, b, br, .000012, .4); return m
def shellp(name, col, rough=.44, worn="#5b5a57", grain=1500.0, dust=.30):
    """Moulded plastic with a spark-eroded skin: rubbed shiny and paler at the edges, a little dust, broad smears."""
    m, N, L, b = new_mat(name); P = ocoord(N); big = noise(N, L, P, 30.0, 4.0, .62); mid = noise(N, L, P, 210.0, 3.0, .6); g = noise(N, L, P, grain, 1.0, .5); c = mix(N, L, rng(N, L, big, .35, .68, 0, 1), lin(col), [v * 1.45 for v in lin(col)[:3]] + [1])
    j = mth(N, L, 'ADD', attr(N, "edge"), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', mid, .5), .8)); w = rng(N, L, j, .70, 1.15, 0, .7); c = mix(N, L, w, c, lin(worn)); d = rng(N, L, noise(N, L, P, 850.0, 1.0, .5), .735, .785, 0, dust * .7); b.inputs["Specular IOR Level"].default_value = .36; c = mix(N, L, d, c, lin("#98927f")); L.new(c, b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, big, .34, .68, rough - .05, rough + .12), mth(N, L, 'MULTIPLY', w, -.10)), b.inputs["Roughness"]); bump(N, L, b, g, .00006, .5); return m
def foam():
    m, N, L, b = new_mat("foam"); P = ocoord(N); v = vor(N, L, P, 1900.0, 'F1'); n = noise(N, L, P, 500.0, 3.0, .6); c = mix(N, L, rng(N, L, v, .10, .55, 0, 1), lin("#19191a"), lin("#3d3d3f")); L.new(mix(N, L, rng(N, L, n, .55, .75, 0, .35), c, lin("#4a4843")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .95; b.inputs["Specular IOR Level"].default_value = .15
    bump(N, L, b, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', v, 1.0), n), .00022, .7); return m
def cloth(name, col, scale=900.0, rough=.92):
    m, N, L, b = new_mat(name); P = ocoord(N); n = noise(N, L, P, scale, 2.0, .7); big = noise(N, L, P, 6.0, 3.0, .6); c = mix(N, L, rng(N, L, n, .3, .7, 0, 1), [v * .65 for v in lin(col)[:3]] + [1], [v * 1.3 for v in lin(col)[:3]] + [1]); L.new(mix(N, L, rng(N, L, big, .4, .7, 0, .3), c, [v * .6 for v in lin(col)[:3]] + [1]), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = .15; return m
def glow(name, col, s):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = lin(col); b.inputs["Emission Strength"].default_value = s; m.cycles.emission_sampling = 'NONE'; return m

# ── the agent's own monitor: a waiting list; an incoming-call card takes its place ──
def handset_icon(d, cx, cy, s, ink):
    """A telephone receiver, drawn: a bow with two pads."""
    pts = [(cx + s * math.cos(a), cy + .55 * s - s * .95 * math.sin(a)) for a in np.linspace(.42, math.pi - .42, 40)]; d.line(pts, fill=ink, width=int(s * .36), joint="curve")
    for sg in (-1, 1): d.rounded_rectangle((cx + sg * s * .86 - s * .30, cy + s * .02, cx + sg * s * .86 + s * .30, cy + s * .50), int(s * .12), fill=ink)
def own_screens():
    k = 4; w, h = 520 * k, 292 * k; out = []
    for call in (0, 1):
        r = random.Random(4); im = Image.new("RGB", (w, h), (15, 22, 25)); d = ImageDraw.Draw(im); mm = lambda *v: tuple(int(q * k) for q in v); d.rectangle(mm(0, 0, 520, 17), fill=(27, 39, 44)); strokes(d, 14 * k, 92 * k, 12 * k, 13, 24, 5, (104, 118, 124), r, 1); d.rectangle(mm(0, 17, 104, 292), fill=(20, 29, 33))
        for i in range(8): d.ellipse(mm(12, 34 + i * 30, 26, 48 + i * 30), fill=(58, 84, 88) if i != 2 else (96, 132, 132)); strokes(d, 34 * k, 92 * k, int((45 + i * 30) * k), 13, 24, 5, (88, 104, 110), r, r.uniform(.5, 1))
        for i in range(9):
            y = 40 + i * 27; d.line(mm(122, y + 10, 500, y + 10), fill=(35, 48, 53), width=4); v = .45 if call else 1.0
            for a, b in ((124, 220), (246, 372), (408, 496)): strokes(d, a * k, b * k, y * k, 15, 28, 6, tuple(int(q * v) for q in (112, 130, 134)), r, r.uniform(.45, .95))
        if call:
            d.rectangle(mm(262, 206, 510, 284), fill=(34, 56, 61), outline=(66, 98, 102), width=5); d.ellipse(mm(276, 219, 328, 271), fill=(66, 98, 99)); handset_icon(d, 302 * k, 245 * k, 15 * k, (22, 38, 42))
            strokes(d, 344 * k, 498 * k, 236 * k, 17, 34, 7, (150, 170, 170), r, .95); strokes(d, 344 * k, 494 * k, 253 * k, 13, 24, 5, (108, 132, 134), r, .9); strokes(d, 344 * k, 494 * k, 268 * k, 13, 24, 5, (108, 132, 134), r, .6)
        out.append(np.asarray(im.filter(ImageFilter.GaussianBlur(1))))
    return out
def lcd_screens():
    out = []
    for call in (0, 1):
        r = random.Random(7); im = Image.new("RGB", (980, 360), (66, 82, 78) if not call else (98, 122, 116)); d = ImageDraw.Draw(im); I = (22, 30, 30)
        if call: handset_icon(d, 130, 160, 62, I); strokes(d, 270, 900, 150, 24, 70, 11, I, r, .9); strokes(d, 270, 900, 260, 24, 60, 10, I, r, .6)
        else: strokes(d, 60, 900, 120, 24, 60, 10, I, r, .7); strokes(d, 60, 900, 220, 24, 60, 10, I, r, .45)
        d.line((40, 300, 940, 300), fill=I, width=5); out.append(np.asarray(im.filter(ImageFilter.GaussianBlur(1))))
    return out
SW = {}                                                                     # name -> the value node that carries 0 (waiting) .. 1 (call)
def switch_mat(name, pair, s0, s1):
    m, N, L, b = new_mat(name); m.cycles.emission_sampling = 'FRONT'; uv = N.new("ShaderNodeUVMap").outputs[0]; v = N.new("ShaderNodeValue"); SW[name] = v; c = mix(N, L, v.outputs[0], image(N, L, pair[0], name + "0", uv, False), image(N, L, pair[1], name + "1", uv, False)); L.new(c, b.inputs["Emission Color"])
    L.new(rng(N, L, v.outputs[0], 0, 1, s0, s1), b.inputs["Emission Strength"]); b.inputs["Base Color"].default_value = lin("#050607"); b.inputs["Roughness"].default_value = .32; return m
def far_screen(name, seed, s):
    """Other agents' screens: a header, a dark side column, rows of entries; far out of focus."""
    k = 3; r = random.Random(seed); im = Image.new("RGB", (520 * k, 292 * k), (20, 30, 35)); d = ImageDraw.Draw(im); d.rectangle((0, 0, 520 * k, 20 * k), fill=(34, 48, 54)); d.rectangle((0, 20 * k, 112 * k, 292 * k), fill=(15, 23, 27))
    for i in range(9): [strokes(d, a * k, b * k, (52 + i * 27) * k, 13, 24, 4, (112, 130, 134), r, r.uniform(.4, 1)) for a, b in ((14, 98), (136, 250), (274, 392), (418, 502))]
    m, N, L, b = new_mat(name); m.cycles.emission_sampling = 'NONE'; L.new(image(N, L, np.asarray(im), name, N.new("ShaderNodeUVMap").outputs[0], False), b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = s; b.inputs["Base Color"].default_value = lin("#050607"); b.inputs["Roughness"].default_value = .35; return m
def wallboard():
    """The wall board: one dim, irregular line of the day's calls over a faint ground."""
    r = random.Random(3); im = Image.new("RGB", (1200, 560), (15, 22, 25)); d = ImageDraw.Draw(im); y, P = 400.0, []
    for i in range(55): y = min(480, max(150, y + r.gauss(-2.5, 19) + .06 * (300 - y))); P.append((60 + i * 20, y))
    d.polygon(P + [(P[-1][0], 510), (60, 510)], fill=(19, 28, 32)); d.line(P, fill=(74, 100, 104), width=9, joint="curve"); d.line((60, 510, 1140, 510), fill=(48, 62, 67), width=5); return np.asarray(im.filter(ImageFilter.GaussianBlur(1)))
LAMPV = {}
def amber():
    """The lamp's glass: ribbed amber, dark at the rim, a hot small filament seen through it when it is lit."""
    m, N, L, b = new_mat("amber"); m.cycles.emission_sampling = 'NONE'; g = N.new("ShaderNodeNewGeometry"); P = ocoord(N); v = N.new("ShaderNodeValue"); LAMPV["glass"] = v; f = N.new("ShaderNodeLayerWeight"); f.inputs[0].default_value = .5; face = mth(N, L, 'SUBTRACT', 1.0, f.outputs["Facing"])
    h = rng(N, L, sep(N, L, P)[2], .0, .0125, 1.0, .25); core = mth(N, L, 'POWER', face, 2.6); b.inputs["Base Color"].default_value = lin("#6a2c02"); b.inputs["Roughness"].default_value = .16; b.inputs["Coat Weight"].default_value = .6; b.inputs["Coat Roughness"].default_value = .06
    L.new(mix(N, L, rng(N, L, core, .15, .85, 0, 1), lin("#cc6200"), lin("#ff9a10")), b.inputs["Emission Color"]); k = mth(N, L, 'ADD', .16, mth(N, L, 'MULTIPLY', core, .95)); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', k, mth(N, L, 'ADD', .35, h)), v.outputs[0]), b.inputs["Emission Strength"]); return m
def pane():
    """Night outside the far windows: deep blue-grey, a paler band low down."""
    m, N, L, b = new_mat("pane"); m.cycles.emission_sampling = 'NONE'; s = sep(N, L, ocoord(N)); n = noise(N, L, scaled(N, L, ocoord(N), (1, 1, .3)), 1.2, 2.0, .5); L.new(mix(N, L, rng(N, L, mth(N, L, 'ADD', s[2], n), .2, 2.4, 0, 1), lin("#4a5c66"), lin("#1c2a34")), b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = .26; b.inputs["Base Color"].default_value = lin("#0a0d10"); b.inputs["Roughness"].default_value = .1; return m

MATS = dict(HIDE=leatherette("cushion", "#1a1918", "#57514a"), STEEL=brushed("band_steel", "#a7a8a8"), POST=brushed("post_steel", "#8f9191", .34), SHELL=shellp("cup_shell", "#18191b", .44, "#706d66", 1150.0, .42), HUB=shellp("hub", "#0f1011", .36), FOAM=foam(), MESH=cloth("speaker_cloth", "#17181a", 1500.0), BOOM=shellp("boom", "#0e0f10", .40, dust=.15), CORD=shellp("cord", "#121313", .50, dust=.25), BASE=shellp("base_paint", "#1a1b1c", .46, "#2c2d2e", 1100.0, .12), FELT=plain("felt", "#101010", .95),
    AMP=shellp("amp_case", "#24282a", .46, "#7b7a74", 1100.0), KNOB=shellp("knob", "#0d0e0f", .38), DARK=plain("dark", "#060606", .6), PLATE=brushed("amp_plate", "#5e6163", .38), MARK=plain("marks_print", "#8d928f", .7), SCREW=plain("screw", "#77797a", .32, 1.0), CHROME=plain("bezel_metal", "#9a9b9b", .24, 1.0), AMBER=amber(), THREAD=plain("thread", "#4b443c", .8),
    LINO=oak("desk_top", "#241b15", "#4c3b2c", hero=True), EDGE=plain("desk_edge", "#2c2119", .5), OWN=switch_mat("own", own_screens(), .34, .50), LCD=switch_mat("lcd", lcd_screens(), .08, .26), PHONE=shellp("phone_case", "#17191b", .42, dust=.2), PKEY=shellp("phone_key", "#2c3031", .5, dust=.1), KEYC=shellp("keycap", "#1a1b1d", .42, dust=.2), MON=plain("monitor_case", "#0e0f11", .42), LEG=plain("leg", "#3c3f41", .42, .6),
    DESKF=plain("desk_far", "#5a5347", .52), SCREENF=cloth("divider", "#3a4546", 260.0), SCREENG=cloth("divider2", "#4a4a40", 260.0), RAIL=plain("rail", "#7c8082", .38, .9), CHAIR=cloth("chair", "#38423f", 300.0), CARPET=cloth("carpet", "#4a5154", 60.0), WALL=plain("wall", "#565a57", .85), WALLD=plain("wall_dark", "#2c3436", .85), FRAME=plain("frame", "#22282b", .5), PANE=pane(), F1=far_screen("far1", 1, .55), F2=far_screen("far2", 2, .46), F3=far_screen("far3", 3, .36), OFF=plain("screen_off", "#050607", .22),
    BOARD=glow("board", "#808080", .75), PAPER=plain("paper_far", "#8b8678", .9), MUG=plain("mug", "#54382c", .4), CAB=plain("cab", "#474d4e", .5), LAMPW=glow("desk_lamp", "#e0a873", 1.1), SHADE=plain("shade", "#2b3a35", .45), BOOK1=plain("book1", "#33454d", .7), BOOK2=plain("book2", "#5c4236", .7), LEAF=plain("leaf", "#2a3b27", .5))
m = MATS["BOARD"]; N, L = m.node_tree.nodes, m.node_tree.links; L.new(image(N, L, wallboard(), "wallboard", N.new("ShaderNodeUVMap").outputs[0], False), N["Principled BSDF"].inputs["Emission Color"])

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
def soft(h):
    """The same outline with rounded corners (three rounds of corner cutting; the ends stay)."""
    for _ in range(3): h = [h[0]] + [((a[0] * p + b[0] * (1 - p)), (a[1] * p + b[1] * (1 - p))) for a, b in zip(h, h[1:]) for p in (.75, .25)] + [h[-1]]
    return h
def along(p, d, up=(0, 0, 1)):
    """A frame at p whose z points along d."""
    M = Vector(d).normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4(); M.translation = Vector(p); return M
def loft(k, rings, mat, st=None, edge=None, cap=True):
    """Closed rings of equal length, joined; ends capped."""
    m = len(rings[0]); v = [p for r in rings for p in r]; f = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(len(rings) - 1) for j in range(m)]
    k.add(v, f + ([tuple(range(m))[::-1], tuple(range(len(v) - m, len(v)))] if cap else []), mat, st, edge)
def sweep(k, path, half, mat, side=Vector((0, 1, 0)), rnd=5.0, seg=28, taper=None, s0=0.0):
    """A strip with a rounded-rectangle section (half width along 'side', half thickness across) along a path."""
    P = [Vector(p) for p in path]; rings, st, ed = [], [], []; s = s0
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); n = side.cross(t).normalized(); s += (p - P[i - 1]).length if i else 0; tp = taper(i / (len(P) - 1)) if taper else (1, 1); r = []
        for j in range(seg):
            a = TAU * j / seg; c, q = math.cos(a), math.sin(a); u = math.copysign(abs(c) ** (2 / rnd), c) * half[0] * tp[0]; w = math.copysign(abs(q) ** (2 / rnd), q) * half[1] * tp[1]; r.append(p + side * u + n * w); st.append((s, u + w, .5)); ed.append(max(0, abs(u) / (half[0] * tp[0] + 1e-9) - .82) / .18)
        rings.append(r)
    loft(k, rings, mat, st, ed)

# ── the headset, in its own frame: origin where the pad rests on the peg, X toward the cup with the microphone, Y forward, Z up ──
HP = Vector((-.047, .0, .2265)); HYAW = 235.0; HB = Kit(); BA, BB, PADT = .0665, .080, .0080                                # half width and height of the band; thickness of its pad
def band(th, off=0.0):
    """Centre line of the steel band; off moves inward."""
    x, z = (BA - off) * math.sin(th), PADT + .0012 - off - (BB) * (1 - math.cos(th)); return Vector((x, 0, z))
TH = np.linspace(-1.42, 1.42, 150); sweep(HB, [band(t) for t in TH], (.0056, .00062), "STEEL", rnd=6.0)
def padtaper(u): e = min(u, 1 - u) / .10; q = 1 if e >= 1 else math.sqrt(max(.04, 1 - (1 - e) ** 2)); return (.80 + .20 * q, q)
tp_ = np.concatenate([np.linspace(-.88, -.70, 24)[:-1], np.linspace(-.70, .70, 90), np.linspace(.70, .88, 24)[1:]]); rw = random.Random(3); WR = [(rw.uniform(-.7, .7), rw.uniform(.02, .05), rw.uniform(.2, .55)) for _ in range(9)]
def pad_rings():
    rings, ed = [], []
    for i, t in enumerate(tp_):
        u = i / (len(tp_) - 1); a, b_ = padtaper(u); c = band(t, .0008 + PADT / 2 - .0006); tn = (band(t + .01) - band(t - .01)).normalized(); n = Vector((0, 1, 0)).cross(tn); r = []
        sag = 1 - .10 * sum(w_ * math.exp(-((t - c_) / w) ** 2) for c_, w, w_ in WR) - .16 * math.exp(-(t / .10) ** 2)                   # shallow creases from wear, and the dent where it hangs
        for j in range(44):
            g = TAU * j / 44; cc, ss = math.cos(g), math.sin(g); y = math.copysign(abs(cc) ** .72, cc) * .0094 * a; w = math.copysign(abs(ss) ** .80, ss) * PADT / 2 * b_ * (sag if ss < 0 else 1); r.append(c + Vector((0, y, 0)) - n * w * (1 if n.z < 0 else -1)); ed.append(.62 * max(0, abs(cc) - .75) / .25)
        rings.append(r)
    return rings, ed
rg, ed = pad_rings(); loft(HB, rg, "HIDE", None, ed)
for sy in (-1, 1):                                                          # a sewn seam along both sides of the pad
    for i in range(6, len(tp_) - 6, 1):
        if i % 2: continue
        q0, q1 = [band(tp_[i] + d, .0008 + PADT / 2 - .0006) + Vector((0, sy * .0093, 0)) for d in (.002, .017)]; HB.tube([q0, (q0 + q1) / 2 + Vector((0, sy * .0003, 0)), q1], .00033, "THREAD", 6)
CZ, CX = -.1385, .0620                                                      # cup centre: height, distance from the middle
def boom_path():
    P = [(.0, .0, .0), (.003, .012, -.002), (.0040, .034, -.0075), (.002, .064, -.0165), (-.005, .092, -.0225), (-.014, .112, -.0240), (-.021, .121, -.0235)]; return curve(P, 14)
for sg in (1, -1):
    e0 = band(1.42 * sg); top_ = Vector((sg * (CX + .0066), 0, CZ + .0420)); d_ = (top_ - e0).normalized()
    arm = curve([e0 - d_ * .020, e0, e0 + d_ * .012, top_ + Vector((0, 0, .004)), top_], 10); sweep(HB, arm, (.0042, .0008), "STEEL", rnd=6.0)                                                 # the slide: a narrower steel tongue
    g0 = band(1.20 * sg); g1 = band(1.42 * sg); sl = [g0 + (g1 - g0) * t + (d_ * .004 if t == 1 else Vector((0, 0, 0))) for t in np.linspace(0, 1, 12)]; sweep(HB, sl, (.0078, .0026), "SHELL", rnd=4.5, taper=lambda u: (1 - .10 * abs(2 * u - 1) ** 6, 1 - .35 * abs(2 * u - 1) ** 6))   # its sleeve
    for i in range(5): q = e0 + d_ * (.0068 + i * .0042); HB.T = along(q + Vector((sg * .0004, 0, 0)), (sg, 0, -.12)); HB.lathe([(0, .0009), (.0006, .0008)], "DARK", 14)                                                    # five stops along the tongue
    HB.T = Matrix.Identity(4); fk = [Vector((sg * (CX + .0066), .0362 * math.sin(a), CZ + .0362 * math.cos(a))) for a in np.linspace(-math.pi / 2, math.pi / 2, 60)]
    rr = []; st = []; ee = []                                               # the fork: a half ring round the cup, flat bar
    for i, p in enumerate(fk):
        n = Vector((0, p.y, p.z - CZ)).normalized(); w = .0030 + .0020 * math.exp(-((i - 29.5) / 9) ** 2); r = []
        for j in range(20): a = TAU * j / 20; c, q = math.cos(a), math.sin(a); u = math.copysign(abs(c) ** .5, c) * w; v = math.copysign(abs(q) ** .5, q) * .0014; r.append(p + Vector((sg * u, 0, 0)) + n * v); st.append((i * .002, u, .5)); ee.append(max(0, abs(c) - .8) / .2)
        rr.append(r)
    loft(HB, rr, "SHELL", st, ee)
    for sy in (-1, 1): HB.T = along((sg * (CX + .0066), sy * .0328, CZ), (0, sy, 0)); HB.lathe([(0, .0032), (.0040, .0032), (.0050, .0027), (.0052, .0015), (.0047, .0012)], "SCREW", 24)   # pivots
    HB.T = T3((sg * (CX + .0066), 0, CZ + .0420)); HB.rslab(.0080, .0125, .0025, -.0065, .0030, "SHELL", .0012, 6)
    M = T3((sg * CX, 0, CZ)) @ RY(90 * sg) @ RX(3 * sg) @ Matrix.Diagonal((.87, .87, .66, 1))                        # cup axis outward; a little out of line, as they hang
    HB.T = M; HB.lathe([(-.001, .0335), (0, .0368), (.0020, .0374), (.0052, .0372), (.0095, .0356), (.0125, .0325), (.0145, .0290), (.0149, .0272), (.0141, .0262), (.0141, .0140), (.0147, .0132)], "SHELL", 110, [0, .2, .75, .2, 0, .15, .5, .95, .2, 0, 0])
    HB.lathe([(.0139, .0258), (.01445, .0256), (.0146, .0250), (.0146, .0150), (.0144, .0145)], "PLATE", 110, [0, .5, .2, 0, 0])
    # cushion: a padded ring with small radial gathers toward its hole
    nu, nv = 220, 40; rc = random.Random(5 + sg); GA = [(rc.uniform(0, TAU), rc.uniform(.03, .07), rc.uniform(.3, 1.0)) for _ in range(34)]; V, E, F_ = [], [], []
    for i in range(nu):
        a = TAU * i / nu; gg = sum(w * math.exp(-((math.atan2(math.sin(a - c), math.cos(a - c))) / s) ** 2) for c, s, w in GA); squash = 1 - .05 * math.sin(a * 2 + 1.0) - .04 * math.sin(3 * a)
        for j in range(nv):
            t = TAU * j / nv; c, q = math.cos(t), math.sin(t); inn = max(0, -c) ** 1.4 * max(0, q + .55); r = .0272 + .0108 * math.copysign(abs(c) ** .80, c); z = .0088 * math.copysign(abs(q) ** .78, q) * squash; k_ = 1 - .055 * gg * inn; r = .0272 + (r - .0272) * k_; z = z - .00050 * gg * inn; V.append((r * math.cos(a), r * math.sin(a), -.0095 - z)); E.append(.80 * max(0, q) ** 3 * (.75 + .25 * math.sin(a * 2 + 2.2)))
    F_ = [(i * nv + j, i * nv + (j + 1) % nv, ((i + 1) % nu) * nv + (j + 1) % nv, ((i + 1) % nu) * nv + j) for i in range(nu) for j in range(nv)]; HB.add(V, F_, "HIDE", edge=E)
    HB.lathe([(-.0105, .0215), (-.0100, .0218), (-.0090, .0218)], "MESH", 60)
    for i in range(74): a = TAU * i / 74; HB.tube([(.0379 * math.cos(b_), .0379 * math.sin(b_), -.0060) for b_ in (a, a + .022, a + .044)], .00034, "THREAD", 6)                         # sewn edge of the cushion
    if sg == 1:                                                             # hub, boom and microphone
        HB.lathe([(.0144, .0142), (.0150, .0148), (.0192, .0146), (.0210, .0132), (.0214, .0112), (.0208, .0104), (.0208, .0004)], "HUB", 80, [0, .3, .3, .9, .7, 0, 0])
        HB.T = M @ T3((0, 0, .0206)); HB.lathe([(0, .0030), (.0004, .0029), (.0006, .0022)], "SCREW", 24); HB.box(-.0019, .0019, -.0003, .0003, .0005, .00064, "DARK", .00003)   # the screw that holds the hub
        HB.T = Matrix.Identity(4); O_ = Vector((CX + .0118, 0, CZ)); bp = [O_ + p for p in boom_path()]; n_ = len(bp)
        rings = []
        for i, p in enumerate(bp):
            t = (bp[min(i + 1, n_ - 1)] - bp[max(i - 1, 0)]).normalized(); a = t.cross(Vector((0, 0, 1))).normalized(); b_ = t.cross(a); u = i / (n_ - 1); r = .0040 if u < .20 else (.0040 - .0022 * min(1, (u - .20) / .10) if u < .30 else .0018); rings.append([p + a * math.cos(q) * r + b_ * math.sin(q) * r for q in np.linspace(0, TAU, 20, endpoint=False)])
        loft(HB, rings, "BOOM"); tip = bp[-1]; dr = (bp[-1] - bp[-5]).normalized(); HB.T = along(tip - dr * .006, dr); HB.lathe([(-.0075, .0020), (-.007, .0032), (.001, .0036), (.0014, .0030)], "BOOM", 28, [0, .8, .6, 0]); rf = random.Random(1); BUM = [(rf.uniform(0, TAU), rf.uniform(-.005, .017), rf.uniform(-.00035, .00035)) for _ in range(60)]
        nu, nv = 64, 40; V = []
        for i in range(nv + 1):
            q = i / nv; z = .0005 + .0195 * q; r0 = .0069 * max(0, 1 - abs(2 * q - 1) ** 2.8) ** .5
            for j in range(nu): a = TAU * j / nu; dd = sum(h * math.exp(-((math.atan2(math.sin(a - c), math.cos(a - c)) * .0065) ** 2 + (z - z0) ** 2) / .0000035) for c, z0, h in BUM); r = max(.0002, r0 + dd * min(1, r0 / .004)); V.append((r * math.cos(a), r * math.sin(a), z))
        HB.add(V, [(i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + (j + 1) % nu, (i + 1) * nu + j) for i in range(nv) for j in range(nu)], "FOAM")
        HB.T = Matrix.Identity(4); CEX = Vector((CX + .0040, -.005, CZ - .0318)); HB.T = along(CEX + Vector((0, 0, .003)), (.10, -.06, -1)); HB.lathe([(0, .0034), (.004, .0036), (.0042, .0029), (.0062, .0029), (.0064, .0034), (.0082, .0034), (.0084, .0027), (.0104, .0027), (.0106, .0031), (.0122, .0031), (.0124, .0024), (.0160, .0020)], "HUB", 26)
    HB.T = Matrix.Identity(4)
head = HB.obj("headset", 34); HM0 = T3(HP) @ RZ(HYAW)

# ── the stand: painted steel foot, brushed post bent over into a peg with a rubber sleeve ──
SB = Kit(); SB.T = T3((HP.x, HP.y, 0)) @ RZ(HYAW) @ T3((0, -.022, 0)); SB.lathe([(0, .050), (.0012, .0515), (.0014, .0560), (.0026, .0570), (.0062, .0570), (.0078, .0556), (.0084, .0535), (.0084, .0085), (.0088, .0083), (.0088, .001)], "BASE", 120, [0] * 10)
PR = .0046; pz = -PR - .0022; SB.T = HM0; zc = pz; pp = curve([(0, -.056, -.2265 + .008), (0, -.056, -.16), (0, -.056, -.08), (0, -.056, zc - .030), (0, -.0515, zc - .011), (0, -.038, zc - .001), (0, -.024, zc), (0, .022, zc)], 16); rings = []; st = []
for i, p in enumerate(pp):
    t = (pp[min(i + 1, len(pp) - 1)] - pp[max(i - 1, 0)]).normalized(); n = Vector((1, 0, 0)); b_ = t.cross(n); rings.append([p + n * PR * math.cos(q) + b_ * PR * math.sin(q) for q in np.linspace(0, TAU, 28, endpoint=False)]); st += [(i * .0025, q * PR, .3) for q in np.linspace(0, TAU, 28, endpoint=False)]
loft(SB, rings, "POST", st); SB.T = HM0 @ along((0, -.020, zc), (0, 1, 0)); SB.lathe([(0, .0054), (.0004, .0066), (.0398, .0066), (.0402, .0054)], "HUB", 36, [0, .7, .7, 0]); SB.T = HM0 @ along((0, .021, zc), (0, 1, 0)); SB.lathe([(0, .0060), (.0008, .0078), (.0040, .0080), (.0060, .0070), (.0068, .0040), (.0069, .0004)], "POST", 40)
SB.T = HM0 @ T3((0, -.056, -.2265 + .0082)); SB.lathe([(0, .0095), (.0035, .0092), (.0048, .0080), (.0050, .0048)], "SCREW", 6); SB.obj("stand", 34)

# ── the amplifier the headset plugs into: a small worn metal box, a knob, two keys, and the lamp ──
AM = T3((.071, -.074, 0)) @ RZ(-16); AK = Kit(); AW, AD, AH = .092, .078, .0245; AK.T = AM
for sx in (-1, 1):
    for sy in (-1, 1): AK.T = AM @ T3((sx * .036, sy * .029, 0)); AK.lathe([(0, .0050), (.0026, .0056)], "DARK", 20)
AK.T = AM; AK.rslab(AW, AD, .0085, .0024, AH, "AMP", .0022, 10); AK.rslab(AW - .011, AD - .011, .0050, AH - .001, AH + .0007, "PLATE", .0004, 8); zt = AH + .0007
for sx in (-1, 1):
    for sy in (-1, 1): AK.T = AM @ T3((sx * .0362, sy * .0292, zt)) @ RZ(37 * sx + 20 * sy); AK.lathe([(-.001, .0021), (.0004, .0021), (.0008, .0014)], "SCREW", 20); AK.box(-.0013, .0013, -.00022, .00022, .0006, .00084, "DARK", .00003)
KN = (.021, .010); AK.T = AM @ T3((*KN, zt)) @ RZ(140); nk = 40; rings = []; ee = []
for z, r, fl in ((0, .0118, 0), (.0012, .0125, 1), (.0102, .0118, 1), (.0118, .0108, .4), (.0124, .0092, 0), (.0122, .0004, 0)): rings.append([((r + fl * .00045 * math.cos(q * 20)) * math.cos(q), (r + fl * .00045 * math.cos(q * 20)) * math.sin(q), z) for q in np.linspace(0, TAU, 160, endpoint=False)]); ee += [.95 if fl == .4 else .2] * 160
loft(AK, rings, "KNOB", None, ee); AK.box(.0042, .0100, -.0005, .0005, .0121, .0126, "MARK", .0001)
AK.T = AM
for i in range(2): AK.T = AM @ T3((-.026 + i * .0165, -.022, 0)); AK.rslab(.0128, .0088, .0022, zt - .001, zt + .0028 - .0006 * i, "KNOB", .0008, 6); [AK.box(-.0030 + q * .0020, -.0024 + q * .0020, -.0098 + .0025, -.0068 + .0025 - .0012 * (q % 2), zt - .001, zt - .0005, "MARK", .00002) for q in range(0)]
LPOS = AM @ Vector((-.0195, .0135, zt)); AK.T = Matrix.Translation(LPOS); AK.lathe([(-.001, .0118), (.0014, .0118), (.0024, .0110), (.0026, .0100), (.0010, .0096)], "CHROME", 64, [0, .5, .9, .4, 0])
AK.T = AM @ T3((-AW / 2, .002, .013)) @ RY(-90); AK.lathe([(-.001, .0062), (.0012, .0062), (.0018, .0055), (.0018, .0036)], "SCREW", 30); AK.lathe([(.0010, .0043), (.0150, .0043), (.0162, .0036), (.0164, .0026), (.0230, .0021)], "HUB", 26, [0, .4, .8, 0, 0]); amp = AK.obj("amplifier", 34)
LK = Kit(); nl = 96; rings = []                                                # the lamp's dome, with flutes moulded in the glass; its own origin
for q in np.linspace(0, 1, 26): a = q * math.pi / 2; r = .0094 * math.cos(a) ** .85 if q < 1 else .0002; z = .0012 + .0105 * math.sin(a) ** .9; rings.append([((r + .00022 * math.cos(12 * p_) * math.cos(a)) * math.cos(p_), (r + .00022 * math.cos(12 * p_) * math.cos(a)) * math.sin(p_), z) for p_ in np.linspace(0, TAU, nl, endpoint=False)])
loft(LK, rings, "AMBER"); dome = LK.obj("lamp_glass", 50); dome.location = LPOS

# ── the cord: from the cup, down in a slack bow, round on the desk, into the amplifier; its top follows the headset ──
c0 = HM0 @ (Vector((CX + .0040, -.005, CZ - .0318)) + Vector((.0013, -.0008, -.0125))); d0 = (HM0.to_3x3() @ Vector((.10, -.06, -1))).normalized(); c1 = AM @ Vector((-AW / 2 - .0225, .002, .013)); dA = AM.to_3x3() @ Vector((-1, 0, 0)); cr = .0019
CP = curve([c0, c0 + d0 * .012, (c0.x - .006, c0.y - .010, .0085), (c0.x + .004, c0.y - .026, cr + .0004), (c0.x + .040, c0.y - .038, cr), (c0.x + .066, c0.y - .030, cr), (c0.x + .080, c0.y - .008, cr), c1 + dA * .016 + Vector((0, .003, -.0085)), c1 + dA * .004, c1], 26); CK = Kit(); CK.tube(CP, cr, "CORD", 16); cord = CK.obj("cord", 180)
CK = Kit(); a0 = AM @ Vector((.018, AD / 2, .012)); CK.T = AM @ T3((.018, AD / 2, .012)) @ RX(-90); CK.lathe([(-.001, .0052), (.012, .0050), (.0135, .0040), (.020, .0024)], "HUB", 24); CK.T = Matrix.Identity(4); CK.tube(curve([a0 + Vector((.004, .018, 0)), a0 + Vector((.008, .036, -.006)), a0 + Vector((.016, .075, -.0100)), (.17, .19, .0021), (.20, .30, .0021)], 20), .0021, "CORD", 12); CK.obj("cord2", 180)
def chair(x, y, turn):
    """An office chair: one curved padded back on a spine, a seat, five feet."""
    O.T = T3((x, y, 0)) @ RZ(turn); nu, nv = 24, 20; V = []
    for sd in (0, 1):
        for j in range(nv + 1):
            for i in range(nu + 1): u, v = 2 * i / nu - 1, 2 * j / nv - 1; q = (1 - .22 * v * v) ** .5; e = (1 - u ** 6) ** .5 * (1 - v ** 6) ** .5; w = .235 * (1 - .10 * v) * (1 - .10 * abs(v) ** 5); V.append((w * u, .20 + .055 * (1 - u * u) + .035 * v * v + (.032 if sd else -.032) * e, .10 + .28 * v * (1 - .05 * u ** 4)))
    n = nu + 1; m = n * (nv + 1); f = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(nv) for i in range(nu)]; O.add(V, f + [tuple(m + q for q in p[::-1]) for p in f], "CHAIR"); O.box(-.24, .24, -.26, .20, -.29, -.22, "CHAIR", .03); O.tube([(0, 0, -.68), (0, 0, -.28)], .028, "LEG", 14); O.box(-.03, .03, .27, .31, -.27, .12, "LEG", .008)
    for sx in (-1, 1): O.box(sx * .27 - .035, sx * .27 + .035, -.16, .12, -.06, -.035, "LEG", .012); O.box(sx * .27 - .015, sx * .27 + .015, -.03, .03, -.26, -.05, "LEG", .006)
    for i in range(5): a = TAU * i / 5; O.tube([(0, 0, -.66), (.3 * math.cos(a), .3 * math.sin(a), -.70)], .016, "LEG", 8)
# ── own desk: top with a beech edge, the monitor, keyboard, desk phone ──
D_ = Kit(); D_.box(-.95, .85, -.5, .60, -.004, 0, "LINO", .001); D_.box(-.95, .85, -.5, .604, -.028, -.0042, "EDGE", .003); D_.box(-.9, -.84, -.3, .55, -.74, -.028, "LEG"); D_.box(.74, .8, -.3, .55, -.74, -.028, "LEG"); D_.st = [(x + .1, y + 2, .5) for x, y, z in D_.v]; D_.obj("desk")
def monitor(O, M, mat, w=.535):
    """A 24-inch monitor: thin frame, recessed panel, chin, swelling back, column with a joint, flat foot."""
    h = w * .562; O.T = M; z0 = .115; O.box(-w / 2 - .008, w / 2 + .008, -.010, .012, z0 - .016, z0 + h + .008, "MON", .004); O.box(-w / 2 + .05, w / 2 - .05, .010, .042, z0 + .03, z0 + h - .05, "MON", .014)
    O.add([(-w / 2, -.0106, z0), (w / 2, -.0106, z0), (w / 2, -.0106, z0 + h), (-w / 2, -.0106, z0 + h)], [(0, 1, 2, 3)], mat, uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); O.box(-.028, .028, .040, .056, .008, z0 + .19, "LEG", .006); O.box(-.05, .05, .036, .050, z0 + .09, z0 + .19, "LEG", .004); O.box(-.125, .125, -.085, .115, 0, .009, "LEG", .004)
MK = Kit(); monitor(MK, T3((-.225, .45, 0)) @ RZ(14), "OWN"); MK.obj("own_monitor", 40)
def keyboard(O, M, detail=True):
    O.T = M @ RX(3); O.rslab(.440, .135, .008, .002, .016, "MON", .003, 6)
    rows = [15, 15, 14, 13, 12, 8]
    for j, n in enumerate(rows):
        for i in range(n):
            w = .290 / n; O.box(-.212 + i * w + .0012, -.212 + (i + 1) * w - .0012, .042 - j * .0192, .058 - j * .0192, .015, .0205, "KEYC", .0018)
        for i in range(3 if j not in (3,) else 0): O.box(.086 + i * .0193, .103 + i * .0193, .042 - j * .0192, .058 - j * .0192, .015, .0205, "KEYC", .0018)
        for i in range(4): O.box(.148 + i * .0165, .162 + i * .0165, .042 - j * .0192, .058 - j * .0192, .015, .0205, "KEYC", .0018)
KB = Kit(); keyboard(KB, T3((-.34, .13, 0)) @ RZ(16)); KB.obj("keyboard", 34)
def phone(k, M, lcd="LCD", full=True):
    """A desk phone: stepped wedge, display in a raised hood, keys in rows, handset in two cups, coiled cord."""
    k.T = M; pr = soft([(-.098, .002), (-.100, .016), (-.092, .023), (.062, .083), (.074, .110), (.094, .112), (.100, .100), (.100, .002)]); n = len(pr); xs = ((-.098, .94), (-.094, 1.0), (.112, 1.0), (.116, .94)); cy_, cz_ = .01, .045
    k.add([(x, cy_ + (y - cy_) * s, cz_ + (z - cz_) * s) for x, s in xs for y, z in pr], [tuple(range(n)), tuple(range(4 * n - 1, 3 * n - 1, -1))] + [(q * n + i, q * n + (i + 1) % n, (q + 1) * n + (i + 1) % n, (q + 1) * n + i) for q in range(3) for i in range(n)], "PHONE")
    an = math.degrees(math.atan2(.060, .154)); S_ = M @ T3((0, -.092, .0225)) @ RX(an); k.T = S_
    for i in range(3):
        for j in range(4): k.T = S_ @ T3((-.004 + i * .0225, .026 + j * .0195, 0)); k.rslab(.0185, .0140, .004, -.002, .0042, "PKEY", .0012, 5)
    for j in range(5): k.T = S_ @ T3((.088, .022 + j * .0180, 0)); k.rslab(.030, .0098, .003, -.002, .0032, "PKEY", .001, 5)
    H_ = M @ T3((.0325, .071, .098)) @ RX(62); k.T = H_; k.rslab(.126, .050, .006, -.004, .0045, "MON", .002, 6); k.add([(-.056, -.019, .0049), (.056, -.019, .0049), (.056, .021, .0049), (-.056, .021, .0049)], [(0, 1, 2, 3)], lcd, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
    k.T = S_ @ T3((-.064, .084, .0)); hp = [(0, -.086, .016), (0, -.080, .030), (0, -.060, .041), (0, -.02, .047), (0, .02, .047), (0, .060, .041), (0, .080, .030), (0, .086, .016)]; hh = curve(hp, 6); sweep(k, hh, (.0205, .0085), "PHONE", side=Vector((1, 0, 0)), rnd=3.2, seg=24, taper=lambda u: (.86 + .22 * abs(2 * u - 1) ** 3, 1.0))
    for sy in (-1, 1): k.T = S_ @ T3((-.064, .084 + sy * .064, 0)); k.lathe([(.004, .0205), (.026, .0225), (.036, .0215)], "PHONE", 32); k.lathe([(-.002, .026), (.003, .0258), (.004, .024)], "PHONE", 32)
    if full: k.T = M; k.tube([(-.085 - .02 * u - .045 * math.sin(math.pi * u), -.085 + .13 * u - .05 * math.sin(math.pi * u) + .0055 * math.cos(t), .0078 + .0055 * math.sin(t)) for u, t in ((i / 560, i / 560 * 40 * TAU) for i in range(561))], .0015, "PHONE", 6)
PK = Kit(); phone(PK, T3((.205, .30, 0)) @ RZ(-20)); PK.obj("desk_phone", 36)

# ── the floor behind: rows of agents' places, each fully fitted ──
ro = random.Random(12)
def small_headset(O, M):
    """Another agent's headset on its stand, simplified but whole."""
    O.T = M; O.lathe([(0, .054), (.007, .054), (.008, .050)], "MON", 32); O.tube([(0, .05, .005), (0, .05, .20), (0, .035, .215), (0, -.02, .216)], .0045, "RAIL", 8); O.tube([(.066 * math.sin(t), 0, .225 - .08 * (1 - math.cos(t))) for t in np.linspace(-1.7, 1.7, 30)], .0055, "MON", 8)
    for sg in (-1, 1): O.T = M @ T3((sg * .06, 0, .085)) @ RY(90 * sg); O.lathe([(-.018, .022), (-.016, .035), (-.004, .037), (.002, .036), (.013, .030), (.014, .012)], "MON", 28)
    O.T = M; O.tube([(.074, 0, .085), (.072, -.06, .062), (.045, -.11, .055)], .002, "MON", 6)
def station(name, scr, seed, div, lamp=False):
    """One place, 1.45 m wide: desk, fabric divider on an aluminium rail, two screens, keys, phone, headset, chair, drawers, clutter."""
    global O
    r = random.Random(seed); O = Kit(); I_ = Matrix.Identity(4); W_ = 1.45; O.box(0, W_, 0, .74, -.028, 0, "DESKF", .004); O.box(.03, .07, .05, .70, -.74, -.028, "LEG", .004); O.box(W_ - .07, W_ - .03, .05, .70, -.74, -.028, "LEG", .004)
    O.box(.01, W_ - .01, .745, .775, -.30, .30, div, .006); O.box(0, W_, .740, .780, .298, .316, "RAIL", .003); O.box(0, W_, .740, .780, -.32, -.302, "RAIL", .003); [O.box(x - .011, x + .011, .738, .782, -.72, .316, "RAIL", .003) for x in (.011, W_ - .011)]; O.box(W_ / 2 - .002, W_ / 2 + .002, .7435, .746, -.29, .296, "FRAME", .0005)
    O.box(W_ - .015, W_ + .015, .10, .74, -.02, .26, div, .006); O.box(W_ - .019, W_ + .019, .09, .74, .258, .274, "RAIL", .003)
    x0 = .42 + r.uniform(-.04, .04); monitor(O, T3((x0, .50, 0)) @ RZ(10 + r.uniform(-5, 5)), scr[0], .50); monitor(O, T3((x0 + .55, .50, 0)) @ RZ(-12 + r.uniform(-5, 5)), scr[1], .50); O.T = T3((x0 + .2, .20, 0)) @ RZ(r.uniform(-6, 6)); O.rslab(.44, .135, .008, .002, .018, "MON", .003, 5); [O.box(-.21, .21, .040 - j * .0192, .056 - j * .0192, .017, .021, "KEYC", .001) for j in range(6)]
    hx, px = (1.29, .20) if seed in (2, 4) else (.14, 1.22); phone(O, T3((px, .30, 0)) @ RZ(-20), "OFF", False); small_headset(O, T3((hx, .30, 0)) @ RZ(r.uniform(20, 70))); O.T = T3((1.02, .22, 0)); O.lathe([(0, .036), (.003, .040), (.090, .041), (.092, .039), (.088, .036), (.010, .034)], "MUG", 28)
    O.T = T3((.70, .62, 0)) @ RZ(r.uniform(-8, 8)); [O.box(-.105 + r.gauss(0, .004), .105, -.148, .02 + r.gauss(0, .004), i * .008, i * .008 + .006, ("PAPER", "BOOK1", "PAPER", "BOOK2")[i % 4], .001) for i in range(5)]
    for i in range(4): O.T = T3((.2 + i * .17 + r.uniform(-.02, .02), .7425, .17 + r.uniform(-.05, .05))) @ RY(r.uniform(-3, 3)); O.box(-.05, .05, -.001, .001, -.065, .065, ("PAPER", "BOOK1", "PAPER", "PAPER")[(i + seed) % 4], .0004)
    O.T = I_; O.box(1.0, 1.38, .12, .68, -.68, -.045, "CAB", .005); [O.box(1.01, 1.37, .108, .122, -.67 + j * .205, -.67 + j * .205 + .195, "CAB", .005) for j in range(3)]; [O.box(1.13, 1.25, .098, .110, -.53 + j * .205, -.52 + j * .205, "RAIL", .002) for j in range(3)]
    chair(.62 + r.uniform(-.12, .12), -.22 + r.uniform(-.14, .05), 180 + r.uniform(-38, 38))
    if lamp:
        O.T = T3((.12, .60, 0)); O.lathe([(0, .07), (.012, .068), (.018, .02)], "SHADE", 32); O.tube([(0, 0, .01), (-.03, .0, .26), (.10, -.06, .42)], .006, "RAIL", 8); O.T = T3((.13, -.0, .0)) @ T3((.12, .53, .42)) @ RY(14) @ RX(-10) @ T3((-.13, 0, 0)); O.lathe([(-.06, .085), (-.058, .087), (.02, .040), (.045, .026), (.05, .012)], "SHADE", 36); O.lathe([(-.050, .070), (-.049, .070)], "LAMPW", 30)
    return O.obj(name, 38)
chair_src = None
STN = [station("st0", ("F1", "F2"), 1, "SCREENF"), station("st1", ("F2", "OFF"), 2, "SCREENG"), station("st2", ("OFF", "F3"), 3, "SCREENF"), station("st3", ("F3", "F1"), 4, "SCREENF", True)]
[setattr(o, "location", (0, 0, -50)) for o in STN]; FLOOR_ROT = RZ(-19)
def place(i, x, y, turn=0):
    o = bpy.data.objects.new("place", STN[i].data); sc.collection.objects.link(o); o.matrix_world = FLOOR_ROT @ T3((x, y, 0)) @ RZ(turn); return o
for j, (y, off, pat) in enumerate(((2.45, -5.35, (1, 2, 0)), (4.15, -5.35, (2, 0, 3)), (5.85, -6.8, (2, 1, 0, 1)), (7.55, -6.8, (0, 3, 1, 0)))):
    for i, p in enumerate(pat): place(p, off + i * 1.45, y)
    for i, p in enumerate(pat): place((p + 1) % 4, off + (len(pat)) * 1.45 + 1.00 + i * 1.45, y + .35)                             # over the aisle
O = Kit(); cp = (FLOOR_ROT @ Vector((-.47, 4.75, 0))); chair(cp.x, cp.y, 205); O.obj("chair_aisle", 38)
O = Kit(); O.T = FLOOR_ROT; O.box(-14, 14, -4, 12, -.78, -.74, "CARPET"); WY = 9.4; O.box(-14, 14, WY, WY + .2, -.74, -.05, "WALLD"); O.box(-14, 14, WY - .06, WY + .02, -.06, -.02, "FRAME", .008); O.box(-14, 14, WY, WY + .2, 1.75, 2.6, "WALL")
for i in range(12):
    x = -9 + i * 1.55; O.box(x - .16, x + .16, WY - .05, WY + .2, -.74, 2.0, "WALL", .01); O.box(x + .16, x + 1.39, WY + .10, WY + .12, -.02, 1.75, "PANE"); O.box(x + .75, x + .80, WY + .02, WY + .10, -.02, 1.75, "FRAME", .004); O.box(x + .16, x + 1.39, WY + .02, WY + .10, 1.05, 1.10, "FRAME", .004)
for x, y in ((-3.55, 6.75), (3.3, 6.75)):                                       # two columns with a dark kick band
    O.box(x - .2, x + .2, y - .2, y + .2, -.74, 2.6, "WALL", .015); O.box(x - .205, x + .205, y - .205, y + .205, -.74, -.60, "FRAME", .01)
O.T = FLOOR_ROT @ T3((-1.75, WY - .12, .60)); O.box(-.82, .82, -.03, .03, -.40, .40, "MON", .008); O.add([(-.79, -.032, -.37), (.79, -.032, -.37), (.79, -.032, .37), (-.79, -.032, .37)], [(0, 1, 2, 3)], "BOARD", uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); O.obj("hall", 38)

# ── light: night shift. A warm pool from the left, cool dim ceiling light over the floor ──
def area(name, col, energy, size, loc, target, sy=None, gloss=True):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size; o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; o.visible_glossy = gloss; return o
COOL, WARM = (.70, .86, 1.0), (1.0, .74, .48); HC = (-.05, 0, .11)
area("key", (1.0, .80, .58), 5.3, .17, (-.60, .10, .31), (-.05, -.03, .085), sy=.13); rm = area("rim", COOL, 3.2, .45, (.46, .60, .52), HC, sy=.25); hl = bpy.data.collections.new("hero_link"); [hl.objects.link(o) for o in (head, cord, amp, dome, bpy.data.objects["stand"])]; rm.light_linking.receiver_collection = hl   # the hero only: on the desk it glared
area("rim_all", COOL, 1.0, .55, (.50, .62, .62), HC, sy=.30); area("fill", COOL, 1.3, 1.0, (.55, -1.0, .55), (.0, 0, .06), sy=.7)
mk = area("mic_card", (1.0, .86, .68), .45, .16, (.30, -.42, .16), (.03, -.11, .07), sy=.10); mk.light_linking.receiver_collection = hl   # a small card for the microphone's near side
sg_ = area("screen_glow", (.62, .92, .95), 1.0, .36, (-.20, .40, .26), (-.03, -.03, .09), sy=.2, gloss=False)   # what the agent's screen sheds on the headset
for i, (x, y, e, c) in enumerate(((-1.4, 2.2, 120, COOL), (1.6, 3.2, 160, COOL), (-1.9, 5.2, 190, WARM), (1.2, 7.4, 230, COOL))): area("ceil%d" % i, c, e, 1.3, tuple(FLOOR_ROT @ Vector((x, y, 2.1))), tuple(FLOOR_ROT @ Vector((x, y, 0))), sy=.9, gloss=False)
pl = bpy.data.lights.new("lamp_light", 'POINT'); pl.color = (1.0, .47, .09); pl.shadow_soft_size = .008; po = bpy.data.objects.new("lamp_light", pl); sc.collection.objects.link(po); po.location = Vector(LPOS) + Vector((-.004, -.002, .022)); po.visible_camera = False; po.visible_glossy = False
lk = bpy.data.collections.new("lamp_link"); [lk.objects.link(o) for o in list(sc.collection.objects) if o.type == 'MESH' and o is not dome]; po.light_linking.receiver_collection = lk   # the glass is lit from within, not by its own light
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = lin("#51626c"); wd.node_tree.nodes["Background"].inputs[1].default_value = .05

# ── camera and motion: everything keyed on every frame, past both ends of the loop ──
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.lens = 85; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.dof.aperture_fstop = 13.0; cam.clip_start = .05; cam.clip_end = 60
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
CAM0, AIM = Vector((-.013, -.668, .074)), Vector((-.011, .0, .0760)); FOCUS = HM0 @ Vector((CX + .004, .034, CZ))
def cam_at(f):
    ph = TAU * (f - 1) / NF; loc = CAM0 + Vector((.012 * math.sin(ph), .014 * (.5 - .5 * math.cos(ph)), .004 * math.sin(ph + 1.1))); q = (AIM - loc).to_track_quat('-Z', 'Y'); return loc, q.to_euler(), (FOCUS - loc).dot(q @ Vector((0, 0, -1)))
def sm(x): x = min(1, max(0, x)); return x * x * x * (x * (6 * x - 15) + 10)
T0, PER, NP = 20, 36, 7; T1 = T0 + PER * NP                                    # the call: first frame, frames a pulse, pulses
def lamp_at(f):
    """0..1. A filament lamp: up in 7 frames, held, down in 15; it never goes fully dark between pulses."""
    g = (f - 1) % NF + 1 - T0
    if g < 0 or g >= PER * NP: return .0
    p = g % PER; return sm(p / 7) * (1 - sm((p - 15) / 16))
def call_at(f): g = (f - 1) % NF + 1; return sm((g - T0 - 2) / 8) * (1 - sm((g - T1 + 2) / 8))
if A.loop_only:
    for n_, g_ in dict(cam=lambda f: list(cam_at(f)[0]) + list(cam_at(f)[1]), lamp=lambda f: [lamp_at(f)], call=lambda f: [call_at(f)]).items(): print(n_, "|301 - 1| = %.1e" % max(abs(x - y) for x, y in zip(g_(1), g_(NF + 1))))
    raise SystemExit
head.matrix_world = HM0; GLOW = (.10, .42)                                    # the screen's light: waiting, call
LAMP_ON, LAMP_OFF = 1.0, .035; LAMP_W = 2.3
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'; prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    c = call_at(f)
    for n_ in SW.values(): n_.outputs[0].default_value = c; n_.outputs[0].keyframe_insert("default_value", frame=f)
    v = LAMP_OFF + (LAMP_ON - LAMP_OFF) * lamp_at(f); LAMPV["glass"].outputs[0].default_value = 1.7 * v; LAMPV["glass"].outputs[0].keyframe_insert("default_value", frame=f); pl.energy = LAMP_W * v; pl.keyframe_insert("energy", frame=f)
    sg_.data.energy = GLOW[0] + (GLOW[1] - GLOW[0]) * c; sg_.data.keyframe_insert("energy", frame=f)
os.makedirs(A.out, exist_ok=True)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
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
