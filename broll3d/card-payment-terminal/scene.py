"""card-payment-terminal, Blender Cycles: a bank card standing on the reader of a payment terminal on a shop counter.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything is a pure function of the frame number:
  - the camera drifts on one small closed ellipse, focus held on the card's chip;
  - four status lights under the card come on one after another, stay, and go out together;
  - the terminal's small screen fades from the amount to a tick and back again.
Gold appears once: the card's contact chip.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check every animated value at frames 1 and 301 and stop.

Authored in millimetres, built in metres. The counter's top is z = 0. The terminal's front edge is y = 0, its keypad faces
the customer (negative y, the lens), x runs across it. From the front: keys, screen, lights, a gutter in which the card
stands, the reader's sloping face it leans on, and the paper slot behind. tex/ is drawn again on every run.
There are no logos, digits or letters; printed marks are upright strokes and dots.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--border", default=""); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, MM = 30, 300, 0.001
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── materials ────────────────────────────────────────────────────────────────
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
def geo(N): return N.new("ShaderNodeNewGeometry")
def dust_on(N, L, P, G, amount):
    """Dust: a fine speckle that lies on surfaces facing up, thicker in patches."""
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(G.outputs["Normal"], sp.inputs[0])
    up = rng(N, L, sp.outputs[2], 0.1, 0.9, 0.25, 1.0)
    f = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 2600.0, 1.0), 0.60, 0.74, 0.0, 1.0), rng(N, L, noise(N, L, P, 90.0, 2.0), 0.40, 0.66, 0.15, 1.0))
    return mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', f, up), amount)
def scratches(N, L, P, scale, ang, thin=0.035, stretch=0.05):
    """Hairlines: the thin zero-crossings of a noise pulled out along one direction, broken up by a second noise."""
    mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, math.radians(ang)); L.new(P, mp.inputs[0])
    m2 = N.new("ShaderNodeMapping"); m2.inputs["Scale"].default_value = (1, stretch, 1); L.new(mp.outputs[0], m2.inputs[0])
    n = noise(N, L, m2.outputs[0], scale, 1.0); a = mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', n, 0.5)); ln = rng(N, L, a, 0.0, thin, 1.0, 0.0)
    return mth(N, L, 'MULTIPLY', ln, rng(N, L, noise(N, L, P, scale * 0.45, 2.0), 0.54, 0.66, 0.0, 1.0))
def plain(name, col, rough, met=0.0, spec=0.5, emit=None, es=0.0):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = es
    return m
def shell_mat(name, col, worn, rough, rad=0.5, dust=0.5):
    """Spark-eroded ABS that has stood on a counter for years: fine grain, edges rubbed smooth and paler, hairlines, dust."""
    m, N, L, b = new_mat(name); G = geo(N); P = G.outputs["Position"]
    bv = N.new("ShaderNodeBevel"); bv.samples = 4; bv.inputs["Radius"].default_value = rad * MM
    dt = N.new("ShaderNodeVectorMath"); dt.operation = 'DOT_PRODUCT'; L.new(bv.outputs[0], dt.inputs[0]); L.new(G.outputs["True Normal"], dt.inputs[1])
    edge = mth(N, L, 'MULTIPLY', rng(N, L, dt.outputs["Value"], 0.995, 0.90, 0.0, 1.0), rng(N, L, noise(N, L, P, 120.0, 4.0, 0.7), 0.40, 0.62, 0.10, 1.0))
    big = noise(N, L, P, 55.0, 4.0, 0.62); sc1 = scratches(N, L, P, 420.0, 28); sc2 = scratches(N, L, P, 360.0, -52)
    hair = mth(N, L, 'MAXIMUM', sc1, sc2)
    c = mix(N, L, mth(N, L, 'MULTIPLY', edge, 0.75), lin(col), lin(worn)); c = mix(N, L, mth(N, L, 'MULTIPLY', hair, 0.35), c, lin(worn))
    L.new(mix(N, L, dust_on(N, L, P, G, dust), c, lin("#85817a")), b.inputs["Base Color"])
    r = rng(N, L, big, 0.34, 0.68, rough - 0.07, rough + 0.07); L.new(mth(N, L, 'SUBTRACT', r, mth(N, L, 'MULTIPLY', edge, 0.14)), b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = 0.45
    bump(N, L, b, noise(N, L, P, 1900.0, 2.0, 0.6), 0.00005, 0.35, prev=bv.outputs[0]); return m
def rubber_mat(name, col, mark="#8f9290"):
    """Silicone keys: dull, a shine in the middle where thumbs land."""
    m, N, L, b = new_mat(name); G = geo(N); P = G.outputs["Position"]; uv = N.new("ShaderNodeTexCoord").outputs["UV"]
    vm = N.new("ShaderNodeVectorMath"); vm.operation = 'DISTANCE'; L.new(uv, vm.inputs[0]); vm.inputs[1].default_value = (0.5, 0.5, 0)
    shine = mth(N, L, 'MULTIPLY', rng(N, L, vm.outputs["Value"], 0.05, 0.42, 1.0, 0.0), rng(N, L, noise(N, L, P, 180.0, 3.0), 0.35, 0.65, 0.4, 1.0))
    L.new(rng(N, L, shine, 0, 1, 0.62, 0.36), b.inputs["Roughness"]); L.new(mix(N, L, dust_on(N, L, P, G, 0.55), lin(col), lin("#8d8982")), b.inputs["Base Color"])
    b.inputs["Specular IOR Level"].default_value = 0.4; bump(N, L, b, noise(N, L, P, 2300.0, 2.0), 0.00002, 0.35); return m
def wood_mat():
    """Oiled dark oak boards along x: grain, open pores, board joints, ring marks of a hundred parcels, a worn sheen."""
    m, N, L, b = new_mat("counter"); G = geo(N); P = G.outputs["Position"]
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(P, sp.inputs[0]); bw = 0.092
    yb = mth(N, L, 'DIVIDE', mth(N, L, 'ADD', sp.outputs[1], 0.031), bw); bid = mth(N, L, 'FLOOR', yb); fr = mth(N, L, 'FRACT', yb)
    joint = rng(N, L, mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', fr, 0.5)), 0.488, 0.497, 0.0, 1.0)
    off = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'MULTIPLY', bid, 3.71), off.inputs[0]); L.new(mth(N, L, 'MULTIPLY', bid, 1.37), off.inputs[2])
    va = N.new("ShaderNodeVectorMath"); va.operation = 'ADD'; L.new(P, va.inputs[0]); L.new(off.outputs[0], va.inputs[1])
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.075, 1.0, 1.0); L.new(va.outputs[0], mp.inputs[0])
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 150.0; n1.inputs["Detail"].default_value = 7.0; n1.inputs["Roughness"].default_value = 0.62; n1.inputs["Distortion"].default_value = 0.7; L.new(mp.outputs[0], n1.inputs["Vector"])
    mp2 = N.new("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (0.035, 1.0, 1.0); L.new(va.outputs[0], mp2.inputs[0])
    pores = rng(N, L, noise(N, L, mp2.outputs[0], 1500.0, 2.0, 0.6), 0.60, 0.70, 0.0, 1.0)
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements; e[0].position = 0.28; e[0].color = lin("#24150c"); e[1].position = 0.78; e[1].color = lin("#7d5232"); q = e.new(0.52); q.color = lin("#4c2f1b")
    L.new(n1.outputs["Fac"], cr.inputs[0]); wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '1D'; L.new(bid, wn.inputs["W"])
    tone = rng(N, L, wn.outputs["Value"], 0, 1, 0.0, 0.45); c = mix(N, L, tone, cr.outputs[0], lin("#1d120b"))
    sa, sb = scratches(N, L, P, 95.0, 74, 0.012, 0.04), scratches(N, L, P, 120.0, -38, 0.010, 0.04); scr = mth(N, L, 'MAXIMUM', sa, sb)
    c = mix(N, L, mth(N, L, 'MULTIPLY', scr, 0.55), c, lin("#8a6547")); c = mix(N, L, mth(N, L, 'MULTIPLY', pores, 0.6), c, lin("#0d0704")); c = mix(N, L, joint, c, lin("#050302"))
    L.new(mix(N, L, dust_on(N, L, P, G, 0.22), c, lin("#8d8982")), b.inputs["Base Color"])
    wear = noise(N, L, P, 16.0, 4.0, 0.6)
    L.new(mth(N, L, 'ADD', rng(N, L, wear, 0.34, 0.68, 0.24, 0.44), mth(N, L, 'MULTIPLY', pores, 0.2)), b.inputs["Roughness"])
    h = mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', n1.outputs["Fac"], 0.35), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', pores, 0.5), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', joint, 3.0), mth(N, L, 'MULTIPLY', scr, 0.5))))
    bump(N, L, b, h, 0.00022, 0.55); return m

# ── drawn textures ───────────────────────────────────────────────────────────
CW, CH, CT, CR = 85.6, 53.98, 0.76, 3.18                           # ISO 7810 card
CHIP_W, CHIP_H, CHIP_AT = 12.6, 11.4, (9.0, 18.6)                  # contact module; its top left corner from the card's top left
def strokes(d, x, y, h, n, pitch, w, fill, r, dots=True):
    """A row of upright strokes on one baseline: n marks, now and then a dot instead. Never a letter."""
    for i in range(n):
        if dots and r.random() < 0.16: d.ellipse([x - w * 0.6, y - w * 1.2, x + w * 0.6, y], fill=fill)
        else: d.rectangle([x - w / 2, y - h * r.choice((0.72, 0.72, 1.0)), x + w / 2, y], fill=fill)
        x += pitch
    return x
def card_images():
    k = 40; w, h = int(CW * k), int(CH * k); r = random.Random(4)
    im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im); x = 9.6 * k
    for n in (4, 7, 2, 5):                                          # one short line, uneven groups, uneven heights: nothing to take for a number
        for _ in range(n):
            if r.random() < 0.2: d.ellipse([x - 0.26 * k, 45.98 * k, x + 0.26 * k, 46.5 * k], fill=150)
            else: d.rectangle([x - 0.15 * k, (46.5 - 2.3 * r.choice((0.45, 0.6, 0.78, 1.0))) * k, x + 0.15 * k, 46.5 * k], fill=150)
            x += 1.35 * k
        x += 1.2 * k
    im = im.filter(ImageFilter.GaussianBlur(1.2)); im.save(os.path.join(TEX, "card_print.png"))
def chip_image(ppm=40):
    """The contact pads (white) and the etched grooves between them (black)."""
    S = 4 * ppm; w, h = int(CHIP_W * S), int(CHIP_H * S); im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im); P = lambda x, y: (x * S, (CHIP_H - y) * S)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=1.55 * S, fill=255); g = int(0.20 * S)
    def groove(pts):
        q = [P(*p) for p in pts]; d.line(q, fill=0, width=g, joint="curve")
        for x, y in (q[0], q[-1]): d.ellipse([x - g / 2, y - g / 2, x + g / 2, y + g / 2], fill=0)
    groove([(3.75, -1), (3.75, CHIP_H + 1)]); groove([(8.85, -1), (8.85, 8.55)])
    for y in (2.85, 5.70, 8.55): groove([(-1, y), (3.75, y)]); groove([(8.85, y), (CHIP_W + 1, y)])
    x0, x1, y0, y1, rr = 4.6, 8.0, 3.55, 7.65, 0.6; arc = lambda cx, cy, a0, a1: [(cx + rr * math.cos(math.radians(a)), cy + rr * math.sin(math.radians(a))) for a in np.linspace(a0, a1, 12)]
    groove([(7.1, y1), (x0 + rr, y1)] + arc(x0 + rr, y1 - rr, 90, 180) + arc(x0 + rr, y0 + rr, 180, 270) + arc(x1 - rr, y0 + rr, 270, 360) + arc(x1 - rr, y1 - rr, 0, 40))
    groove([(6.3, -1), (6.3, 1.75)]); groove([(3.75, 1.75), (8.85, 1.75)]); groove([(6.3, 9.75), (6.3, CHIP_H + 1)])
    im = im.resize((w // 4, h // 4), Image.LANCZOS); im.save(os.path.join(TEX, "chip.png")); return np.asarray(im).astype(np.float32) / 255.0
SCW, SCH = 62.0, 35.0
def screen_images():
    """Two states of a small reflective LCD: the amount to pay with a card sign, then a tick. Strokes, dots and plain signs only."""
    k = 24; w, h = int(SCW * k), int(SCH * k)
    for name in ("screen_a", "screen_b"):
        r = random.Random(9); im = Image.new("L", (w, h), 26); d = ImageDraw.Draw(im)
        strokes(d, 4.0 * k, 4.6 * k, 1.7 * k, 9, 1.25 * k, 0.32 * k, 120, r); strokes(d, 50.0 * k, 4.6 * k, 1.7 * k, 7, 1.25 * k, 0.32 * k, 120, r); d.rectangle([3.4 * k, 6.4 * k, w - 3.4 * k, 6.6 * k], fill=70)
        if name == "screen_a":
            x = strokes(d, 5.2 * k, 20.5 * k, 8.6 * k, 3, 3.4 * k, 1.1 * k, 235, random.Random(2), False); strokes(d, x + 1.6 * k, 20.5 * k, 8.6 * k, 2, 3.4 * k, 1.1 * k, 235, random.Random(3), False)
            d.rounded_rectangle([41 * k, 11.2 * k, 57.6 * k, 21.6 * k], radius=1.4 * k, outline=215, width=int(0.75 * k)); d.rectangle([41.4 * k, 13.7 * k, 57.2 * k, 15.6 * k], fill=215)
        else:
            c = (31 * k, 16.6 * k); R0 = 8.2 * k; d.ellipse([c[0] - R0, c[1] - R0, c[0] + R0, c[1] + R0], outline=235, width=int(1.0 * k))
            d.line([(c[0] - 3.7 * k, c[1] + 0.3 * k), (c[0] - 1.0 * k, c[1] + 3.1 * k), (c[0] + 4.1 * k, c[1] - 3.0 * k)], fill=240, width=int(1.35 * k), joint="curve")
        strokes(d, 20.5 * k, 31.0 * k, 2.3 * k, 13, 1.7 * k, 0.42 * k, 150, r)          # header and foot are the same in both, so they hold still through the fade
        im.filter(ImageFilter.GaussianBlur(1.6)).save(os.path.join(TEX, name + ".png"))
def receipt_image():
    k = 14; w, h = 57 * k, 150 * k; r = random.Random(21); im = Image.new("L", (w, h), 255); d = ImageDraw.Draw(im); y = 8 * k
    while y < h - 5 * k:
        if r.random() < 0.18: y += 3 * k; continue
        strokes(d, 5 * k, y, 2.1 * k, r.randint(7, 16), 1.45 * k, 0.36 * k, 70, r); strokes(d, 41 * k, y, 2.1 * k, 7, 1.45 * k, 0.36 * k, 70, r, False); y += 4.1 * k
    im.save(os.path.join(TEX, "receipt.png"))
card_images(); chip_px = chip_image(); screen_images(); receipt_image()
def tex(N, L, name, uv):
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(TEX, name)); t.image.colorspace_settings.name = 'Non-Color'; t.interpolation = 'Cubic'; t.extension = 'EXTEND'; L.new(uv, t.inputs[0]); return t.outputs[0]

def card_mat():
    """Matt laminated PVC, dark petrol: soft-touch grain, hairlines from a wallet, one thumb's grease; the print is flat silver ink."""
    m, N, L, b = new_mat("card"); tc = N.new("ShaderNodeTexCoord"); O = tc.outputs["Object"]; pr = tex(N, L, "card_print.png", tc.outputs["UV"])
    big = noise(N, L, O, 45.0, 4.0, 0.6); hair = mth(N, L, 'MAXIMUM', scratches(N, L, O, 260.0, 63, 0.007, 0.03), scratches(N, L, O, 300.0, -71, 0.006, 0.03))
    sm = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, O, 1100.0, 1.0), 0.45, 0.55, 0.0, 1.0), rng(N, L, big, 0.55, 0.68, 0.0, 1.0))
    c = mix(N, L, mth(N, L, 'MULTIPLY', hair, 0.6), lin("#0f3a44"), lin("#3f6a70")); c = mix(N, L, mth(N, L, 'MULTIPLY', pr, 0.9), c, lin("#a9adab"))
    sp = rng(N, L, noise(N, L, O, 2400.0, 1.0), 0.70, 0.76, 0.0, 0.5); L.new(mix(N, L, sp, c, lin("#8d8982")), b.inputs["Base Color"])
    L.new(mth(N, L, 'SUBTRACT', rng(N, L, big, 0.3, 0.7, 0.40, 0.52), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', sm, 0.08), mth(N, L, 'MULTIPLY', pr, 0.08))), b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = 0.45; n1 = bump(N, L, b, noise(N, L, O, 3600.0, 2.0), 0.000012, 0.4); bump(N, L, b, pr, 0.00006, 0.5, prev=n1); return m
def chip_mat():
    m, N, L, b = new_mat("contacts"); tc = N.new("ShaderNodeTexCoord"); st = rng(N, L, tex(N, L, "chip.png", tc.outputs["UV"]), 0.35, 0.65, 0.0, 1.0)
    big = noise(N, L, tc.outputs["Object"], 330.0, 3.0, 0.6); hair = scratches(N, L, tc.outputs["Object"], 900.0, 84, 0.05, 0.03)
    au = mix(N, L, rng(N, L, big, 0.45, 0.75, 0.0, 0.55), (lin("#f2b440")), lin("#a8691c")); L.new(mix(N, L, st, lin("#17130e"), au), b.inputs["Base Color"]); L.new(st, b.inputs["Metallic"])
    r = mth(N, L, 'ADD', rng(N, L, big, 0.3, 0.7, 0.16, 0.30), mth(N, L, 'MULTIPLY', hair, 0.18)); rm = N.new("ShaderNodeMix"); rm.data_type = 'FLOAT'; L.new(st, rm.inputs[0]); rm.inputs[2].default_value = 0.6; L.new(r, rm.inputs[3]); L.new(rm.outputs[0], b.inputs["Roughness"])
    bump(N, L, b, hair, 0.000004, 0.5); return m
def screen_mat():
    """The LCD under a scuffed window: one keyed value cross-fades the two drawings, whose signs stand in different places."""
    m, N, L, b = new_mat("screen"); tc = N.new("ShaderNodeTexCoord"); G = geo(N); P = G.outputs["Position"]; a, c = tex(N, L, "screen_a.png", tc.outputs["UV"]), tex(N, L, "screen_b.png", tc.outputs["UV"])
    f = N.new("ShaderNodeValue"); f.name = f.label = "STATE"; mm = N.new("ShaderNodeMix"); mm.data_type = 'FLOAT'; L.new(f.outputs[0], mm.inputs[0]); L.new(a, mm.inputs[2]); L.new(c, mm.inputs[3]); lv = mth(N, L, 'MAXIMUM', mm.outputs[0], 0.10)
    col = mix(N, L, lv, lin("#0c1a1e"), lin("#b9d2cf")); L.new(col, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.55
    b.inputs["Base Color"].default_value = lin("#070a0b"); sm = noise(N, L, P, 70.0, 4.0, 0.65); L.new(rng(N, L, sm, 0.35, 0.68, 0.10, 0.27), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 0.5
    bump(N, L, b, scratches(N, L, P, 300.0, 33, 0.02, 0.03), 0.000006, 0.5); return m, f
def paper_mat():
    m, N, L, b = new_mat("thermal_paper"); tc = N.new("ShaderNodeTexCoord"); t = tex(N, L, "receipt.png", tc.outputs["UV"]); L.new(mix(N, L, t, lin("#4a4c50"), lin("#96948f")), b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.5; b.inputs["Subsurface Weight"].default_value = 0.0; bump(N, L, b, noise(N, L, tc.outputs["Object"], 900.0, 3.0), 0.00001, 0.3); return m

# ── mesh helpers, in millimetres ─────────────────────────────────────────────
def mesh(name, v, f, mat=None, smooth=True, uv=None, M=None, link=True, fix=True):
    me = bpy.data.meshes.new(name); V = np.asarray(v, np.float64); me.from_pydata((V * MM).tolist(), [], [tuple(int(i) for i in q) for q in f]); me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    if uv is not None:
        ul = me.uv_layers.new(name="UVMap"); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li); ul.data.foreach_set("uv", np.asarray(uv, np.float32)[li].ravel())
    if fix: bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
    if mat: me.materials.append(mat)
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if M: T = M.copy(); T.translation = T.translation * MM; o.matrix_world = T
    return o
def rrect(w, h, r, n=8):
    p = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1): a = math.radians(a0 + 90 * i / n); p.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return p
def rings(levels, cap0=True):
    """Stacked closed outlines [(outline, z)]: faces between them, a cap on the last (and the first)."""
    n = len(levels[0][0]); v = [(x, y, z) for o, z in levels for x, y in o]; f = []
    for l in range(len(levels) - 1): f += [(l * n + k, l * n + (k + 1) % n, (l + 1) * n + (k + 1) % n, (l + 1) * n + k) for k in range(n)]
    f.append(tuple(range((len(levels) - 1) * n, len(levels) * n)))
    if cap0: f.append(tuple(range(n))[::-1])
    return v, f
def lathe(name, prof, mat, M=None, seg=48, cap=True):
    v = [(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z) for z, r in prof for k in range(seg)]
    f = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(prof) - 1) for k in range(seg)]
    if cap: f += [tuple(range(seg))[::-1], tuple(range(len(v) - seg, len(v)))]
    return mesh(name, v, f, mat, M=M)
def tube(name, C, r, mat, seg=14, M=None):
    C = [Vector(p) for p in C]; vs, fs, nr = [], [], None
    for i, p in enumerate(C):
        t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr)
        for k in range(seg): a = 2 * math.pi * k / seg; vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * r)
    for i in range(len(C) - 1):
        for k in range(seg): a, b = i * seg + k, i * seg + (k + 1) % seg; fs.append((a, b, b + seg, a + seg))
    fs += [tuple(range(seg))[::-1], tuple(range(len(vs) - seg, len(vs)))]; return mesh(name, vs, fs, mat, M=M)
def cube(name, x0, x1, y0, y1, z0, z1, mat=None, bev=0.0, M=None):
    v = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]; f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = mesh(name, v, f, mat, smooth=False, M=M)
    if bev: b = o.modifiers.new("b", 'BEVEL'); b.width = bev * MM; b.segments = 3
    return o
def apply(o):
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me

# ── the terminal ─────────────────────────────────────────────────────────────
TW, TILT, LEAN = 94.0, math.radians(21), math.radians(61)
FZ, FY, FL = 21.0, 3.0, 116.0                                       # the sloping face: height and position of its lower end, length
def on_face(x, s, up=0.0):                                          # s: millimetres up the face from its lower end
    return Vector((x, FY + s * math.cos(TILT) - up * math.sin(TILT), FZ + s * math.sin(TILT) + up * math.cos(TILT)))
FACE = Matrix.Translation(on_face(0, 0)) @ Matrix.Rotation(TILT, 4, 'X')
P1 = on_face(0, FL); GUT = Vector((0, P1.y + 4.6, P1.z - 3.0))      # the gutter's inner corner: the card's lower edge stands here
HUMP = 41.0; HT = GUT + HUMP * Vector((0, math.cos(LEAN), math.sin(LEAN)))
def fillet(P, R_):
    out = []
    for i, p in enumerate(P):
        r = R_[i]; p = Vector(p)
        if not r: out.append(tuple(p)); continue
        a, b = (Vector(P[i - 1]) - p).normalized(), (Vector(P[(i + 1) % len(P)]) - p).normalized(); an = a.angle(b); d = r / math.tan(an / 2); c = p + (a + b).normalized() * (r / math.sin(an / 2)); s, e = p + a * d - c, p + b * d - c; w = s.angle_signed(e) if hasattr(s, "angle_signed") else 0
        for k in range(9): t = k / 8; q = (s * (1 - t) + e * t).normalized() * r + c; out.append(tuple(q))
    return out
prof = [(0, 3.0), (0, 17.5), (FY, FZ), (P1.y, P1.z), (P1.y + 1.2, GUT.z), (GUT.y, GUT.z), (HT.y, HT.z), (HT.y + 9, HT.z + 1.5), (HT.y + 46, HT.z - 12), (HT.y + 50, 3.0)]
prof = fillet(prof, [0, 3, 3, 1.0, 0.5, 0, 3.5, 5, 9, 0]); n = len(prof)
body = mesh("terminal", [(x, y, z) for x in (-TW / 2, TW / 2) for y, z in prof], [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(k, (k + 1) % n, (k + 1) % n + n, k + n) for k in range(n)], shell_mat("shell", "#1b1d1e", "#5b5f60", 0.46))
bv = body.modifiers.new("b", 'BEVEL'); bv.width = 2.4 * MM; bv.segments = 5; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(60); bv.use_clamp_overlap = True; apply(body)
CUT = []
def pocket(cx, s, w, h, r, depth): v, f = rings([(rrect(w, h, r), -depth), (rrect(w, h, r), 8.0)]); CUT.append(mesh("cut", [(x + cx, y + s, z) for x, y, z in v], f, M=FACE))
KW, KH, KX, KY = 21.0, 9.6, 25.5, 12.6; KEYS = []
for row in range(5):
    for col in range(3): cx, s = (col - 1) * KX, 11.0 + row * KY; KEYS.append((cx, s, row, col)); pocket(cx, s, KW + 1.0, KH + 1.0, 3.4, 2.4)
SS = 90.0; pocket(0, SS, SCW + 9, SCH + 5.5, 4.0, 1.1)               # the screen's window
LS, LX = FL - 3.4, [-19.5, -6.5, 6.5, 19.5]                          # the lights: small round lenses sunk in the ledge just under the card
for x in LX: pocket(x, LS, 3.1, 3.1, 1.549, 1.5)
z0, z1, rr_ = 12.6, 13.2, 60                                         # the parting line of the two shells: a real groove, 0.9 mm deep
yb = HT.y + 49; o_ = [(-60, -12), (60, -12), (60, yb + 12), (-60, yb + 12)]; i_ = [(-TW / 2 + 0.9, 0.9), (TW / 2 - 0.9, 0.9), (TW / 2 - 0.9, yb - 0.9), (-TW / 2 + 0.9, yb - 0.9)]
v = [(x, y, z) for z in (z0, z1) for x, y in o_ + i_]; f = []
for k in range(4): j = (k + 1) % 4; f += [(k, j, 4 + j, 4 + k), (8 + k, 12 + k, 12 + j, 8 + j), (k, 8 + k, 8 + j, j), (4 + k, 4 + j, 12 + j, 12 + k)]
CUT.append(mesh("cut", v, f))
for k in range(5): CUT.append(cube("cut", -TW / 2 - 5, -TW / 2 + 1.6, GUT.y + 2, GUT.y + 24, 34 + k * 4.4, 35.7 + k * 4.4))      # sound slots in the left side
DOOR, SCR = (84.0, 27.0), (158.0, 24.0)                              # left side: the hairline of a battery door, and one sunk screw
v = [(-TW / 2 + dx, DOOR[0] + y, DOOR[1] + z) for dx in (0.7, -4.0) for o in (rrect(40, 18, 3.0), rrect(39.0, 17.0, 2.5)) for y, z in o]; m_ = len(rrect(40, 18, 3.0)); f = []
for k in range(m_): j = (k + 1) % m_; f += [(k, j, m_ + j, m_ + k), (2 * m_ + k, 3 * m_ + k, 3 * m_ + j, 2 * m_ + j), (k, 2 * m_ + k, 2 * m_ + j, j), (m_ + k, m_ + j, 3 * m_ + j, 3 * m_ + k)]
CUT.append(mesh("cut", v, f)); SIDE = Matrix.Translation((-TW / 2, SCR[0], SCR[1])) @ Matrix.Rotation(math.radians(-90), 4, 'Y')
CUT.append(lathe("cut", [(-2.2, 2.9), (4.0, 2.9)], None, SIDE, seg=36))
SLOT_Y = HT.y + 12.5; CUT.append(cube("cut", -30.5, 30.5, SLOT_Y - 1.6, SLOT_Y + 1.6, HT.z - 14, HT.z + 12))
v, f = [], []; ro = [rrect(TW - 9, HUMP - 7, 4.0), rrect(TW - 10.6, HUMP - 8.6, 3.2)]; m_ = len(ro[0])      # a fine groove marks out the reader's field
for z in (-0.6, 5.0):
    for o in ro: v += [(x, y + HUMP / 2 - 0.4, z) for x, y in o]
for k in range(m_): j = (k + 1) % m_; f += [(k, j, m_ + j, m_ + k), (2 * m_ + k, 3 * m_ + k, 3 * m_ + j, 2 * m_ + j), (k, 2 * m_ + k, 2 * m_ + j, j), (m_ + k, m_ + j, 3 * m_ + j, 3 * m_ + k)]
CUT.append(mesh("cut", v, f, M=Matrix.Translation(GUT) @ Matrix.Rotation(LEAN, 4, 'X')))
for c in CUT: bo = body.modifiers.new("c", 'BOOLEAN'); bo.object = c; bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'
bpy.context.view_layer.update(); apply(body)
for c in CUT: bpy.data.objects.remove(c, do_unlink=True)
FLAT = [Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)), FACE.to_3x3() @ Vector((0, 0, 1)), Vector((0, -math.sin(LEAN), math.cos(LEAN)))]
body.data.polygons.foreach_set("use_smooth", [len(q.vertices) <= 4 and max(abs(q.normal.dot(a_)) for a_ in FLAT) < 0.9995 for q in body.data.polygons])      # only the rounded edges are smooth; body.data.set_sharp_from_angle(angle=math.radians(32))
steel = plain("screw", "#4a4b4b", 0.42, met=1.0); lathe("screw", [(-2.2, 2.6), (-0.55, 2.6), (-0.35, 2.35), (-0.3, 1.1), (-1.3, 1.0), (-1.3, 0.05)], steel, SIDE, seg=36, cap=False)
foot = plain("foot", "#0b0b0b", 0.8)
for x in (-34, 34):
    for y in (16, HT.y + 32): lathe("foot", [(0, 6), (3.4, 6)], foot, Matrix.Translation((x, y, 0)))
rub = [rubber_mat("key", "#34383a"), rubber_mat("key_red", "#5c2320"), rubber_mat("key_grey", "#565a5b"), rubber_mat("key_green", "#24503a")]; ink = plain("key_ink", "#8c8f8d", 0.6)
for cx, s, row, col in KEYS:
    lv = [(rrect(KW, KH, 3.0), -2.6), (rrect(KW, KH, 3.0), 0.7), (rrect(KW - 0.5, KH - 0.5, 2.8), 1.25), (rrect(KW - 1.6, KH - 1.6, 2.4), 1.62), (rrect(KW - 4.5, KH - 4.0, 1.8), 1.72), (rrect(KW - 12, KH - 8, 0.7), 1.68)]
    v, f = rings(lv, cap0=False); uv = [(x / KW + 0.5, y / KH + 0.5) for x, y, z in v]; mt = rub[1 + col] if row == 0 else rub[0]
    mesh("key", v, f, mt, uv=uv, M=FACE @ Matrix.Translation((cx, s, 0)))
    if row and (row, col) != (1, 0) and (row, col) != (1, 2):         # printed marks: a short row of upright strokes
        for j in range(4 + (row + col) % 2):
            x = (j - 1.75) * 1.15; h = 1.7 if (j + row + col) % 3 else 1.25; cube("mark", x - 0.17, x + 0.17, -0.8, -0.8 + h, 1.60, 1.735, ink, M=FACE @ Matrix.Translation((cx, s, 0)))
    if (row, col) == (3, 1): lathe("nib", [(1.6, 0.8), (1.95, 0.6), (2.05, 0.3)], rub[0], FACE @ Matrix.Translation((cx, s - 3.0, 0)), seg=16)
smat, STATE = screen_mat(); bez = plain("window_border", "#060707", 0.16)
v, f = rings([(rrect(SCW + 8.4, SCH + 4.9, 3.7), -1.3), (rrect(SCW + 8.4, SCH + 4.9, 3.7), -0.45), (rrect(SCW + 7.8, SCH + 4.3, 3.4), -0.22)]); mesh("window", v, f, bez, smooth=False, M=FACE @ Matrix.Translation((0, SS, 0)))
q = [(-SCW / 2, -SCH / 2, -0.20), (SCW / 2, -SCH / 2, -0.20), (SCW / 2, SCH / 2, -0.20), (-SCW / 2, SCH / 2, -0.20)]; mesh("screen", q, [(0, 1, 2, 3)], smat, uv=[(0, 0), (1, 0), (1, 1), (0, 1)], smooth=False, M=FACE @ Matrix.Translation((0, SS, 0)), fix=False)
LED = []
for i, x in enumerate(LX):
    m, N, L, b = new_mat("light_%d" % i); b.inputs["Base Color"].default_value = lin("#1d2521"); b.inputs["Roughness"].default_value = 0.28; b.inputs["Emission Color"].default_value = lin("#5f9a72")
    e = N.new("ShaderNodeValue"); e.outputs[0].default_value = 0.0; vm = N.new("ShaderNodeVectorMath"); vm.operation = 'LENGTH'; L.new(N.new("ShaderNodeTexCoord").outputs["Object"], vm.inputs[0])
    L.new(mth(N, L, 'MULTIPLY', e.outputs[0], rng(N, L, vm.outputs["Value"], 0.0003, 0.0014, 1.0, 0.30)), b.inputs["Emission Strength"])      # brightest over the diode, dim at the rim
    lathe("light", [(-1.5, 1.45), (-0.60, 1.45), (-0.34, 1.26), (-0.16, 0.9), (-0.08, 0.45), (-0.06, 0.08)], m, FACE @ Matrix.Translation((x, LS, 0)), seg=32); LED.append(e.outputs[0])

# ── the card: its lower edge in the gutter, its back against the reader ──────
CARD_X = -15.0                                                      # pushed to the left: it overhangs the terminal's side
CM = Matrix.Translation(GUT + Vector((CARD_X, 0, 0.0))) @ Matrix.Rotation(LEAN, 4, 'X') @ Matrix.Translation((0, CH / 2 + 0.75, CT / 2 + 0.05))
o0, o1 = rrect(CW, CH, CR, 12), rrect(CW - 0.2, CH - 0.2, CR - 0.1, 12)
v, f = rings([(o1, -CT / 2), (o0, -CT / 2 + 0.1), (o0, CT / 2 - 0.1), (o1, CT / 2)]); mesh("card", v, f, card_mat(), smooth=False, uv=[(x / CW + 0.5, y / CH + 0.5) for x, y, z in v], M=CM)
hh, ww = chip_px.shape; blur = lambda a, r: np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r))).astype(np.float32) / 255
yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32); u, w_ = (xx + 0.5) / ww, 1 - (yy + 0.5) / hh; lump = blur(np.random.RandomState(5).rand(hh, ww).astype(np.float32), 16)
Z = CT / 2 + 0.012 + 0.06 * blur(chip_px, 1.4) + 0.03 * (1 - ((u - .5) * 2) ** 2 * .5 - ((w_ - .5) * 2) ** 2 * .5) + 0.10 * (lump - lump.mean()); X = -CW / 2 + CHIP_AT[0] + u * CHIP_W; Y = CH / 2 - CHIP_AT[1] - CHIP_H + w_ * CHIP_H
full = Image.new("L", (ww, hh), 0); ImageDraw.Draw(full).rounded_rectangle([0, 0, ww - 1, hh - 1], radius=1.55 * ww / CHIP_W, fill=255); full = np.asarray(full) > 127
qd = full[:-1, :-1] & full[1:, :-1] & full[:-1, 1:] & full[1:, 1:]; idx = np.arange(hh * ww).reshape(hh, ww); F = np.stack([idx[:-1, :-1][qd], idx[1:, :-1][qd], idx[1:, 1:][qd], idx[:-1, 1:][qd]], -1)
mesh("chip", np.stack([X, Y, Z], -1).reshape(-1, 3), F, chip_mat(), uv=np.stack([u, w_], -1).reshape(-1, 2), M=CM, fix=False)

# ── the receipt: up out of the slot, curling back over itself; torn end ──────
pw, C, a = 56.0, [], math.radians(97); p = Vector((SLOT_Y - 0.4, HT.z - 6))
S = 96; ln = 66.0
for i in range(S + 1):
    t = i / S; C.append((p.x, p.y)); a = math.radians(97) + (-math.radians(10) * math.sin(min(t, .5) * 2 * math.pi)) - math.radians(235) * max(0, (t - 0.36) / 0.64) ** 1.35; p = p + Vector((math.cos(a), math.sin(a))) * ln / S
nx = 57; rr = random.Random(3); tear = [0.9 * abs((k * 0.5) % 1 - 0.5) + rr.uniform(0, .3) for k in range(nx)]
v, uv = [], []
for i, (y, z) in enumerate(C):
    for k in range(nx): x = -pw / 2 + pw * k / (nx - 1); e = i / S; v.append((x + 5.0 * max(0, e - .35) ** 1.5, y + 0.6 * math.sin(k / nx * 3.1 + 2 * e) * e, z + 0.9 * e * math.sin(k / nx * 4 + 1) + (tear[k] if i == S else 0))); uv.append((k / (nx - 1), 1 - e * ln / 150))
f = [(i * nx + k, i * nx + k + 1, (i + 1) * nx + k + 1, (i + 1) * nx + k) for i in range(S) for k in range(nx - 1)]; mesh("receipt", v, f, paper_mat(), uv=uv, fix=False)

# ── the coiled lead, the counter ─────────────────────────────────────────────
def crom(P, n=24):
    P = [Vector(p) for p in P]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
    for i in range(1, len(P) - 2):
        a, b, c, d = P[i - 1:i + 3]
        for k in range(n): t = k / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
    return C + [P[-2]]
lead = plain("lead", "#151617", 0.42)
WR, HR = 1.6, 4.5
ax = crom([(58, 66, HR + WR), (76, 60, HR + WR), (100, 74, HR + WR), (112, 108, HR + WR), (104, 150, HR + WR), (122, 190, HR + WR), (176, 214, HR + WR), (250, 214, HR + WR), (340, 180, HR + WR)], 260)
ln_ = [0.0]
for i in range(1, len(ax)): ln_.append(ln_[-1] + (ax[i] - ax[i - 1]).length)
COIL = []
for i in range(0, len(ax)):
    t = (ax[min(i + 1, len(ax) - 1)] - ax[max(i - 1, 0)]).normalized(); s_ = t.cross(Vector((0, 0, 1))).normalized(); u_ = s_.cross(t); ph = 2 * math.pi * ln_[i] / 4.9; k_ = min(1, ln_[i] / 5)
    COIL.append(ax[i] + (s_ * math.cos(ph) + u_ * math.sin(ph)) * HR * k_)
tube("coil", COIL, WR, lead, seg=12); tube("lead", crom([(46, 74, 9), (52, 70, 9), (58, 66, HR + WR)], 10), WR, lead)
lathe("grommet", [(0, 4.6), (9, 3.4)], lead, Matrix.Translation((46.5, 73, 9)) @ Matrix.Rotation(math.radians(90), 4, 'Y'))
cube("counter", -1100, 1400, -420, 430, -34, 0, wood_mat(), bev=4)

# ── camera frame, the shop ───────────────────────────────────────────────────
YAW, EL, DIST = math.radians(-26), math.radians(8.0), 575.0          # the lens stands to the left of the terminal's axis
CHIP_C = CM @ Vector((-CW / 2 + CHIP_AT[0] + CHIP_W / 2, CH / 2 - CHIP_AT[1] - CHIP_H / 2, CT / 2))
AIM = CHIP_C + Vector((36.0, 0, -13.5))
def room(right, dist, up): return Vector((AIM.x + math.cos(YAW) * right - math.sin(YAW) * dist, AIM.y + math.sin(YAW) * right + math.cos(YAW) * dist, up))
RM = lambda r, d, u: Matrix.Translation(room(r, d, u)) @ Matrix.Rotation(YAW, 4, 'Z')
RS = random.Random(17); wall = plain("wall", "#57483a", 0.8); board = plain("shelf", "#4a3120", 0.5); GOODS = [plain("g%d" % i, c, r) for i, (c, r) in enumerate((("#6d4a2c", .5), ("#7c6f5c", .6), ("#2f4a45", .3), ("#3b423e", .4), ("#5b3a24", .5), ("#8b7a5e", .6), ("#22282b", .3)))]
cube("wall", -2600, 2600, 0, 30, -1400, 1800, wall, M=RM(0, 2350, 0))
for up in (-640, -375, -110, 155, 420):                                     # shelves of jars, bottles, tins and boxes
    cube("shelf", -380, 1500, -300, 0, up - 32, up, board, M=RM(0, 2340, 0)); x = -330
    while x < 1450:
        w = RS.choice((80, 95, 120, 150)); h = RS.uniform(95, 205); g = RS.choice(GOODS); n_ = RS.randint(1, 3); kind = RS.random()
        for _ in range(n_):
            if kind < .55: lathe("jar", [(0, w / 2), (h * .78, w / 2), (h * .9, w * .34), (h, w * .34)], g, RM(x + w / 2, 2180, up), seg=24)
            else: cube("box", 0, w * .92, -160, -20, up, up + h, g, M=RM(x, 2300, 0))
            x += w + 26
        x += RS.choice((50, 110, 190))
for x in (-385, 600, 1500): cube("upright", x, x + 40, -310, 0, -1400, 1300, board, M=RM(0, 2340, 0))
# the window, on the left: cool panes between dark bars
pane = plain("pane", "#000000", 0.5, emit="#8fb0c4", es=0.36); bar = plain("bar", "#15181a", 0.5)
for i in range(2):
    for j in range(3): cube("pane", -1330 + i * 400, -970 + i * 400, 0, 10, -660 + j * 400, -300 + j * 400, pane, M=RM(0, 2300, 0))
cube("frame", -1400, -500, 12, 40, -700, 1100, bar, M=RM(0, 2300, 0))
# pendant lamps: a dark shade, a warm bulb under it
shade = plain("shade", "#1c1a18", 0.45); bulb = plain("bulb", "#000000", 0.5, emit="#ffb469", es=1.5)
for r, d, u in ((-190, 1250, 25), (222, 1700, 40)):
    lathe("shade", [(0, 105), (40, 98), (95, 52), (125, 22), (150, 16)], shade, RM(r, d, u), cap=False); lathe("bulb", [(-30, 10), (-24, 28), (0, 40), (26, 30), (40, 12)], bulb, RM(r, d, u), seg=24); tube("flex", [room(r, d, u + 140), room(r, d, u + 900)], 5, shade)
# a small paper carrier bag waiting at the far end of the counter
kraft = plain("kraft", "#6e5034", 0.75); BAG = RM(140, 300, 0) @ Matrix.Rotation(math.radians(24), 4, 'Z')
v = [(x * w_ * 0.8, y * d_ * 0.8, z * 0.78) for z, w_, d_ in ((0, 1, 1), (60, 1.0, 0.95), (112, 1.02, 0.5)) for x, y in ((-41, -24), (0, -25), (41, -24), (41, 24), (0, 21), (-41, 24))]
f = [(l * 6 + k, l * 6 + (k + 1) % 6, l * 6 + 6 + (k + 1) % 6, l * 6 + 6 + k) for l in range(2) for k in range(6)]; mesh("bag", v, f, kraft, smooth=False, M=BAG)
for y in (-12, 11): tube("handle", [BAG @ Vector((14 * math.cos(a), y * 0.8, 82 + 34 * math.sin(a))) for a in np.linspace(0, math.pi, 24)], 1.7, kraft)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
WARM, COOL = (1.0, 0.76, 0.50), (0.80, 0.90, 1.0)
nrm = (CM.to_3x3() @ Vector((0, 0, 1))).normalized(); view = Vector((math.sin(YAW) * math.cos(EL), -math.cos(YAW) * math.cos(EL), math.sin(EL)))
mir = (2 * nrm.dot(view) * nrm - view).normalized()                  # where the flat chip looks: the lamp that lights the gold hangs near here
area("key", WARM, 1.5, 150, room(420, 60, 330), CHIP_C, sy=120, spread=110)
gl = area("gold", (1.0, 0.82, 0.58), 0.062, 70, CHIP_C + mir * 420 + Vector((95, 0, 55)), CHIP_C, sy=60, spread=70)
only = bpy.data.collections.new("chip_only"); only.objects.link(bpy.data.objects["chip"]); gl.light_linking.receiver_collection = only      # this lamp exists for the contacts alone
area("window_fill", COOL, 1.05, 320, room(-560, 260, 330), CHIP_C, sy=260, spread=120)
area("shop_warm", (1.0, 0.78, 0.54), 11, 500, room(300, 1300, -80), room(380, 2300, -160), sy=300)
cw = area("counter_warm", WARM, 1.6, 200, room(-420, 260, 300), Vector((-150, 120, 0)), sy=120, spread=80)         # a lamp over the counter
wood_only = bpy.data.collections.new("wood_only"); [wood_only.objects.link(bpy.data.objects[n]) for n in ("counter", "coil")]; cw.light_linking.receiver_collection = wood_only
area("back_cool", COOL, 0.75, 260, room(-330, 620, 260), Vector((0, 100, 20)), sy=160)              # through the shop window, low across the oiled wood
area("shop_cool", COOL, 7, 500, room(-900, 1700, 500), room(-100, 2300, 100), sy=500)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.0115, 0.013, 1.0)

# ── motion: pure functions of the frame ──────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = 85; cam.dof.aperture_fstop = 5.6
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yw, el, di = YAW + math.radians(2.2) * math.sin(ph), EL + math.radians(0.7) * push, DIST - 16.0 * push
    loc = AIM + di * Vector((math.sin(yw) * math.cos(el), -math.cos(yw) * math.cos(el), math.sin(el))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (CHIP_C - loc).dot(rot @ Vector((0, 0, -1))) * MM
def ease(t): t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)
def led_at(i, f): g = (f - 1) % NF + 1; return ease((g - (78 + 15 * i)) / 9) * (1 - ease((g - 205) / 26))
def state_at(f): g = (f - 1) % NF + 1; return ease((g - 135) / 8) * (1 - ease((g - 246) / 8))
LED_E, LED_0 = 0.62, 0.0
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, %.2e rad; lights %s; screen %s" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(a[1], b[1])), [led_at(i, 301) - led_at(i, 1) for i in range(4)], state_at(301) - state_at(1))); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for i, s in enumerate(LED): s.default_value = LED_0 + LED_E * led_at(i, f); s.keyframe_insert("default_value", frame=f)
    STATE.outputs[0].default_value = state_at(f); STATE.outputs[0].keyframe_insert("default_value", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 4; cy.transmission_bounces = 0; cy.transparent_max_bounces = 2
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
if A.border:
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = [float(v) for v in A.border.split(',')]
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
