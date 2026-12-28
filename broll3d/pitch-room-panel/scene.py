"""pitch-room-panel, Blender Cycles: a desk microphone on the judges' table of a small pitch room, between two pitches.

Beyond it, soft: a low stage, one warm spotlight on an empty floor mark, a slim stand with a rough prototype and a small
screen. No people. Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything that moves is a
pure function of the frame number:
  - the line on the screen draws itself, the next slide comes within 8 frames, its line draws, and back again;
  - the spotlight warms and cools (never near nil), haze and a few specks of dust drift in its beam;
  - the free corner of the score sheet lifts and settles twice; the water in the glass trembles;
  - the camera drifts on one closed ellipse.
Gold appears once: the brass ring of the near microphone.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.

Units are metres, at real size. z = 0 is the table top; the lens stands over (0, 0) and looks along +y to the stage. The
table runs away to the right, turned by TURN. No texture files, logos or letters (marks are plain strokes, drawn here).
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
def geo(N): return N.new("ShaderNodeNewGeometry")
def ocoord(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def scaled(N, L, P, s):
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = s; L.new(P, mp.inputs[0]); return mp.outputs[0]
def sep(N, L, v): s = N.new("ShaderNodeSeparateXYZ"); L.new(v, s.inputs[0]); return s.outputs
def cxyz(N, L, *v):
    c = N.new("ShaderNodeCombineXYZ")
    for i, a in enumerate(v):
        if isinstance(a, (int, float)): c.inputs[i].default_value = a
        else: L.new(a, c.inputs[i])
    return c.outputs[0]
def attr(N, n): a = N.new("ShaderNodeAttribute"); a.attribute_name = n; return a.outputs["Fac"]
def vmth(N, L, op, a, b):
    m = N.new("ShaderNodeVectorMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if isinstance(v, tuple): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[0]
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
def glassy(name, ior, tint=(1, 1, 1, 1), rough=0.0):
    """Real refraction for the lens; shadow and diffuse rays pass (no caustics are traced)."""
    m, N, L, b = new_mat(name); out = N["Material Output"]; g = N.new("ShaderNodeBsdfGlass"); g.inputs["Color"].default_value = tint; g.inputs["Roughness"].default_value = rough; g.inputs["IOR"].default_value = ior
    t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (0.86, 0.89, 0.88, 1); lp = N.new("ShaderNodeLightPath"); mx = N.new("ShaderNodeMixShader"); L.new(mth(N, L, 'MAXIMUM', lp.outputs["Is Shadow Ray"], lp.outputs["Is Diffuse Ray"]), mx.inputs[0]); L.new(g.outputs[0], mx.inputs[1]); L.new(t.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0]); return m
def image(N, L, arr, name, vec, linear=False, ext='CLIP'):
    h, w = arr.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=False); im.colorspace_settings.name = 'Non-Color' if linear else 'sRGB'
    a = np.ones((h, w, 4), np.float32); a[..., :3] = arr.astype(np.float32) / 255; im.pixels.foreach_set(a[::-1].ravel()); im.update(); im.pack()
    t = N.new("ShaderNodeTexImage"); t.image = im; t.extension = ext; t.interpolation = 'Cubic'; L.new(vec, t.inputs[0]); return t.outputs[0]
def table_wood():
    """Ash stained nearly black under a hard-wearing satin varnish: open grain along the table, rubbed paler where arms rest, dust, hairlines."""
    m, N, L, b = new_mat("table_wood"); P = ocoord(N); x, y, z = sep(N, L, P); lam = mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', y, 0.092)); wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '1D'; L.new(lam, wn.inputs["W"]); rnd = wn.outputs["Value"]
    s = mth(N, L, 'ADD', x, mth(N, L, 'MULTIPLY', rnd, 23.0)); Q = cxyz(N, L, s, y, rnd); warp = noise(N, L, scaled(N, L, Q, (1.2, 5.0, 1)), 1.5, 2.0)
    ring = noise(N, L, cxyz(N, L, mth(N, L, 'MULTIPLY', s, 0.8), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', y, 210.0), mth(N, L, 'MULTIPLY', warp, 9.0)), rnd), 1.0, 3.0, 0.62)
    pore = rng(N, L, noise(N, L, scaled(N, L, Q, (0.035, 1, 1)), 1000.0, 1.0), 0.56, 0.68, 0.0, 1.0); pore = mth(N, L, 'MULTIPLY', pore, rng(N, L, ring, 0.40, 0.62, 0.15, 1.0))
    c = mix(N, L, rng(N, L, ring, 0.34, 0.66, 0.0, 1.0), lin("#120f0d"), lin("#37291f")); c = mix(N, L, rng(N, L, rnd, 0, 1, 0.0, 0.40), c, lin("#1b1512")); c = mix(N, L, mth(N, L, 'MULTIPLY', pore, 0.75), c, lin("#090706"))
    f_ = mth(N, L, 'FRACT', mth(N, L, 'DIVIDE', y, 0.092)); jt = rng(N, L, mth(N, L, 'MINIMUM', f_, mth(N, L, 'SUBTRACT', 1.0, f_)), 0.0, 0.006, 0.7, 0.0); c = mix(N, L, jt, c, lin("#070505"))
    worn = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, scaled(N, L, P, (1, 1.8, 1)), 7.0, 4.0, 0.62), 0.48, 0.72, 0.0, 1.0), 0.20); c = mix(N, L, worn, c, lin("#6b523d"))
    hair = None
    for i, a in enumerate((0.5, -0.8, 1.35)):
        sc1 = N.new("ShaderNodeMapping"); sc1.inputs["Rotation"].default_value = (0, 0, a); L.new(P, sc1.inputs[0]); h_ = rng(N, L, noise(N, L, scaled(N, L, sc1.outputs[0], (1, 0.014, 1)), 330.0 + 40 * i, 1.0, 0.4), 0.735, 0.775, 0.0, 0.7); hair = h_ if hair is None else mth(N, L, 'MAXIMUM', hair, h_)
    c = mix(N, L, mth(N, L, 'MULTIPLY', hair, 0.22), c, lin("#8a7158")); dust = rng(N, L, noise(N, L, P, 1000.0, 1.0), 0.745, 0.775, 0.0, 0.40); c = mix(N, L, dust, c, lin("#8f8a80")); L.new(c, b.inputs["Base Color"])
    smear = rng(N, L, noise(N, L, scaled(N, L, P, (1.0, 0.6, 1)), 5.0, 3.0, 0.55), 0.40, 0.68, 0.0, 0.14); r_ = mth(N, L, 'ADD', mth(N, L, 'ADD', 0.30, smear), mth(N, L, 'MULTIPLY', hair, 0.2)); r_ = mth(N, L, 'ADD', r_, mth(N, L, 'MULTIPLY', worn, 0.35)); L.new(r_, b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 0.42
    hg = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', pore, -0.22), mth(N, L, 'MULTIPLY', hair, -0.10)); hg = mth(N, L, 'ADD', hg, mth(N, L, 'MULTIPLY', jt, -0.5)); hg = mth(N, L, 'ADD', hg, mth(N, L, 'MULTIPLY', noise(N, L, scaled(N, L, P, (1, 3, 1)), 9.0, 2.0), 1.3)); bump(N, L, b, hg, 0.0003, 0.8); return m
def enamel(name, col, metal="#8b877d", rough=0.40, grain=900.0, amt=1.0):
    """Baked enamel on metal: fine shallow orange peel, worn to the metal along edges (the 'edge' attribute), dust, broad smears."""
    m, N, L, b = new_mat(name); P = ocoord(N); big = noise(N, L, P, 45.0, 3.0, 0.6); chip = noise(N, L, P, 420.0, 4.0, 0.65)
    w = rng(N, L, mth(N, L, 'ADD', attr(N, "edge"), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', chip, 0.5), 1.5)), 0.82, 0.92, 0.0, amt); dust = rng(N, L, noise(N, L, P, 1700.0, 1.0), 0.72, 0.76, 0.0, 0.35)
    c = mix(N, L, rng(N, L, big, 0.3, 0.7, 0, 1), [v * 0.8 for v in lin(col)[:3]] + [1], [v * 1.25 for v in lin(col)[:3]] + [1]); c = mix(N, L, dust, c, lin("#8c877b")); L.new(mix(N, L, w, c, lin(metal)), b.inputs["Base Color"]); L.new(w, b.inputs["Metallic"])
    L.new(mth(N, L, 'ADD', rng(N, L, big, 0.35, 0.65, rough - 0.06, rough + 0.10), mth(N, L, 'MULTIPLY', w, -0.05)), b.inputs["Roughness"]); bump(N, L, b, mth(N, L, 'ADD', noise(N, L, P, grain, 2.0), mth(N, L, 'MULTIPLY', w, -0.6)), 0.00007, 0.55); return m
def steel(name, col, rough, streak=False):
    m, N, L, b = new_mat(name); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0; g = noise(N, L, P, 160.0, 4.0, 0.65); L.new(mix(N, L, rng(N, L, g, 0.35, 0.7, 0, 0.6), lin(col), [v * 0.45 for v in lin(col)[:3]] + [1]), b.inputs["Base Color"]); L.new(rng(N, L, g, 0.3, 0.7, rough - 0.05, rough + 0.12), b.inputs["Roughness"]); return m
def brass():
    """Solid brass, thick, one even tone; dull only down in its two grooves and at its rims (the 'edge' attribute)."""
    m, N, L, b = new_mat("brass"); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0; fine = noise(N, L, P, 420.0, 3.0, 0.6); t = rng(N, L, mth(N, L, 'ADD', attr(N, "edge"), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', fine, 0.5), 0.35)), 0.35, 0.95, 0.0, 0.8)
    L.new(mix(N, L, t, lin("#c89a4c"), lin("#4a3518")), b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', 0.25, mth(N, L, 'MULTIPLY', t, 0.28)), b.inputs["Roughness"]); return m
def foam():
    m, N, L, b = new_mat("foam"); b.inputs["Base Color"].default_value = lin("#0b0b0c"); b.inputs["Roughness"].default_value = 0.95; b.inputs["Specular IOR Level"].default_value = 0.1; bump(N, L, b, noise(N, L, ocoord(N), 1500.0, 2.0), 0.0004, 0.8); return m
def mottled(name, a, b_, rough, scale=1.2, stretch=(1, 1, 1), spec=0.3, bmp=0.0):
    m, N, L, b = new_mat(name); P = scaled(N, L, ocoord(N), stretch); n = noise(N, L, P, scale, 5.0, 0.62); L.new(mix(N, L, rng(N, L, n, 0.3, 0.7, 0, 1), lin(a), lin(b_)), b.inputs["Base Color"]); L.new(rng(N, L, n, 0.3, 0.7, rough - 0.08, rough + 0.08), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = spec
    if bmp: bump(N, L, b, noise(N, L, P, scale * 9, 3.0), bmp, 0.6)
    return m
def brick():
    """Old brick under several coats of dark paint."""
    m, N, L, b = new_mat("brick"); P = ocoord(N); x, y, z = sep(N, L, P); t = N.new("ShaderNodeTexBrick"); t.inputs["Scale"].default_value = 1.0; t.inputs["Brick Width"].default_value = 0.235; t.inputs["Row Height"].default_value = 0.077; t.inputs["Mortar Size"].default_value = 0.007; t.inputs["Mortar Smooth"].default_value = 0.4
    t.inputs["Color1"].default_value = lin("#3d4345"); t.inputs["Color2"].default_value = lin("#2b3032"); t.inputs["Mortar"].default_value = lin("#171a1b"); L.new(cxyz(N, L, mth(N, L, 'ADD', x, y), z, 0.0), t.inputs["Vector"]); n = noise(N, L, P, 3.0, 4.0, 0.6)
    L.new(mix(N, L, rng(N, L, n, 0.35, 0.7, 0, 0.6), t.outputs["Color"], lin("#1f2426")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6; b.inputs["Specular IOR Level"].default_value = 0.35; bump(N, L, b, mth(N, L, 'MULTIPLY', t.outputs["Fac"], -1.0), 0.006, 0.8); return m

# ── unreadable marks: plain upright strokes and dots, one weight, straight lines, one pitch ──
def strokes(d, x0, x1, y, pitch, hgt, w, ink, r):
    x = x0
    while x < x1:
        for _ in range(r.randrange(2, 8)):
            if x > x1: break
            d.line([(x, y), (x, y - hgt * r.choice((.58, .58, .58, 1.0)))], fill=ink, width=w); x += pitch
        if r.random() < .18: d.ellipse((x - w * .7, y - w * 1.4, x + w * .7, y), fill=ink)
        x += pitch * 1.4
SW, SH = 0.210, 0.297
def sheet_img(seed):
    """A judge's score sheet: a row of strokes for each question, five empty boxes behind it, one of them struck through in pencil."""
    k = 7000; w, h = int(SW * k), int(SH * k); r = random.Random(seed); im = Image.new("RGB", (w, h), (84, 82, 76)); d = ImageDraw.Draw(im); ink, soft, lead = (20, 22, 25), (50, 50, 49), (28, 28, 31)
    strokes(d, 110, 760, 190, 26, 74, 9, ink, r); d.line([(110, 250), (w - 110, 250)], fill=ink, width=5); strokes(d, 110, 900, 330, 15, 34, 4, soft, r)
    for i in range(9):
        y = 440 + i * 152; strokes(d, 110, 110 + r.uniform(360, 560), y + 50, 17, 40, 5, ink, r); strokes(d, 110, 110 + r.uniform(260, 560), y + 98, 14, 28, 4, soft, r); pick = r.choice((1, 2, 3, 3, 4)) if i < 6 else -1
        for j in range(5):
            x = 760 + j * 122; d.rectangle((x, y, x + 78, y + 78), outline=ink, width=6)
            if j == pick:
                for q in range(3): o = r.uniform(-5, 5); d.line([(x + 6 + o, y + 84 + o), (x + 80 + o, y - 8 + o)], fill=lead, width=6)
        d.line([(110, y + 122), (w - 110, y + 122)], fill=(62, 60, 56), width=3)
    y = 440 + 9 * 152 + 60
    for i in range(3): d.line([(110, y + i * 78), (w - 110, y + i * 78)], fill=(56, 54, 51), width=3)
    for i in range(2): strokes(d, 130, 130 + (900, 520)[i], y + i * 78 - 8, 21, 44, 6, lead, r)
    return np.asarray(im.filter(ImageFilter.GaussianBlur(.8)))
def card_img(seed):
    r = random.Random(seed); im = Image.new("RGB", (900, 320), (62, 61, 58)); d = ImageDraw.Draw(im); strokes(d, 170, 740, 185, 26, 74, 9, (24, 26, 28), r); strokes(d, 170, 560, 255, 16, 32, 5, (44, 44, 43), r); return np.asarray(im)
def paper(name, arr, tl_=0.2):
    m, N, L, b = new_mat(name); uv = N.new("ShaderNodeUVMap").outputs[0]; im = image(N, L, arr, name, uv, False, 'EXTEND'); n = noise(N, L, uv, 3.0, 4.0, 0.6); c = mix(N, L, rng(N, L, n, .4, .8, 0, .25), im, lin("#5c564a")); L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.85; b.inputs["Specular IOR Level"].default_value = 0.2; bump(N, L, b, noise(N, L, uv, 260.0, 3.0), 0.00005, 0.5)
    tl = N.new("ShaderNodeBsdfTranslucent"); L.new(c, tl.inputs[0]); mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = tl_; L.new(b.outputs[0], mx.inputs[1]); L.new(tl.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m

# ── the two slides: a rising line over thin bars; drawn as masks (r = what is always there, g = the line, b = the bars) ──
def slide(k):
    w, h = 1280, 720; L_ = [Image.new("L", (w, h), 0) for _ in range(3)]; d = [ImageDraw.Draw(i) for i in L_]; r = random.Random(20 + k); P = LINES[k]
    if k == 0:
        d[0].line([(150, 120), (150, 610), (1150, 610)], fill=200, width=6, joint="curve"); strokes(d[0], 150, 620, 78, 19, 44, 9, 200, r)
        for i in range(9): x = 215 + i * 106; d[2].line([(x, 604), (x, 604 - (60, 78, 72, 110, 128, 160, 176, 232, 268)[i])], fill=255, width=7)
    else:
        d[0].line([(560, 120), (560, 610), (1190, 610)], fill=200, width=6, joint="curve"); strokes(d[0], 110, 560, 78, 19, 44, 9, 200, r)
        for i in range(5): strokes(d[0], 110, 110 + (330, 260, 350, 300, 190)[i], 220 + i * 92, 18, 38, 9, 150, r)
        for i in range(6): x = 620 + i * 104; d[2].line([(x, 604), (x, 604 - (250, 205, 190, 150, 118, 84)[i])], fill=255, width=7)
    P = [np.array(p, float) for p in P]; T = [(b - a) / np.linalg.norm(b - a) for a, b in zip(P, P[1:])]; nl = [np.array((-t[1], t[0])) for t in T]; up, dn = [], []; hw = 3.8                # one thin stroke: mitred corners, square ends
    for i, p in enumerate(P): a, b = nl[max(i - 1, 0)], nl[min(i, len(T) - 1)]; m = (a + b) / np.linalg.norm(a + b); q = hw / float(m @ a); up.append(tuple(p + m * q)); dn.append(tuple(p - m * q))
    d[1].polygon(up + dn[::-1], fill=255)
    return np.stack([np.asarray(i.filter(ImageFilter.GaussianBlur(.8))) for i in L_], -1)
LINES = [[(170, 560), (330, 520), (470, 532), (640, 430), (780, 440), (940, 300), (1120, 150)], [(585, 540), (700, 470), (800, 485), (930, 330), (1040, 290), (1165, 160)]]
CTRL = {}
def screen():
    """The projection: camera and mirrors see it; the light it throws on the room is one steady area lamp, so that nothing jumps."""
    m, N, L, b = new_mat("screen"); uv = N.new("ShaderNodeUVMap").outputs[0]; u, v, _ = sep(N, L, uv); col = []
    for k in (0, 1):
        s = sep(N, L, image(N, L, slide(k), "slide%d" % k, uv, True)); p = N.new("ShaderNodeValue"); CTRL["p%d" % k] = p.outputs[0]; on = rng(N, L, mth(N, L, 'SUBTRACT', p.outputs[0], u), 0.0, 0.012, 0.0, 1.0)
        c = mix(N, L, mth(N, L, 'MULTIPLY', s[0], 0.75), [0.022, 0.034, 0.042, 1], [0.26, 0.31, 0.33, 1]); c = mix(N, L, mth(N, L, 'MULTIPLY', s[2], 0.9), c, BAR_C); c = mix(N, L, mth(N, L, 'MULTIPLY', s[1], on), c, LINE_C); col.append(c)
    f = N.new("ShaderNodeValue"); CTRL["fade"] = f.outputs[0]; c = mix(N, L, f.outputs[0], col[0], col[1]); du, dv = mth(N, L, 'SUBTRACT', u, .5), mth(N, L, 'SUBTRACT', v, .45); vg = mth(N, L, 'SUBTRACT', 1.12, mth(N, L, 'MULTIPLY', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', du, du), mth(N, L, 'MULTIPLY', dv, dv)), 1.1))
    lp = N.new("ShaderNodeLightPath"); L.new(c, b.inputs["Emission Color"]); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', vg, SCREEN), mth(N, L, 'SUBTRACT', 1.0, lp.outputs["Is Diffuse Ray"])), b.inputs["Emission Strength"]); b.inputs["Base Color"].default_value = lin("#141515"); b.inputs["Roughness"].default_value = 0.95; b.inputs["Specular IOR Level"].default_value = 0.1; m.cycles.emission_sampling = 'NONE'; return m
SCREEN, LINE_C, BAR_C = 1.0, [0.43, 0.40, 0.34, 1], [0.22, 0.35, 0.42, 1]      # thin strokes lose most of their light to the blur
def beam_mat():
    """Haze in the spotlight: a cone that only glows where the lens looks through much of it; slow drifting wisps."""
    m, N, L, b = new_mat("beam"); g = N.new("ShaderNodeNewGeometry"); dt = N.new("ShaderNodeVectorMath"); dt.operation = 'DOT_PRODUCT'; L.new(g.outputs["Normal"], dt.inputs[0]); L.new(g.outputs["Incoming"], dt.inputs[1]); fc = mth(N, L, 'POWER', mth(N, L, 'ABSOLUTE', dt.outputs["Value"]), 4.6)
    P = N.new("ShaderNodeTexCoord").outputs["Object"]; z = sep(N, L, P)[2]; tot = None
    for q in (0, 1):
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, 0.45); L.new(P, mp.inputs[0]); w = N.new("ShaderNodeValue"); CTRL["haze%d" % q] = (mp.inputs["Location"], w.outputs[0]); t = mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', noise(N, L, mp.outputs[0], 2.6, 3.0, 0.55), 0.5), w.outputs[0]); tot = t if tot is None else mth(N, L, 'ADD', tot, t)
    fall = rng(N, L, z, -2.35, -.75, 0.60, 1.15); k = N.new("ShaderNodeValue"); CTRL["beam"] = k.outputs[0]; s = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', fc, fall), mth(N, L, 'MULTIPLY', k.outputs[0], rng(N, L, tot, -0.16, 0.16, 0.35, 1.65)))
    e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (1.0, 0.66, 0.36, 1); L.new(s, e.inputs[1]); tr = N.new("ShaderNodeBsdfTransparent"); ad = N.new("ShaderNodeAddShader"); L.new(e.outputs[0], ad.inputs[0]); L.new(tr.outputs[0], ad.inputs[1]); L.new(ad.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
def dusk():
    """What the window shows: the last blue of the day over a dark roof line."""
    m, N, L, b = new_mat("dusk"); x, y, z = sep(N, L, ocoord(N)); n = noise(N, L, scaled(N, L, ocoord(N), (1, 1, 2)), 0.8, 3.0); roof = mth(N, L, 'LESS_THAN', z, mth(N, L, 'ADD', .34, mth(N, L, 'MULTIPLY', mth(N, L, 'GREATER_THAN', x, -3.60), .34)))
    c = mix(N, L, rng(N, L, z, 0.2, 2.2, 0, 1), [0.115, 0.150, 0.165, 1], [0.045, 0.085, 0.115, 1]); c = mix(N, L, rng(N, L, n, .4, .7, 0, .4), c, [0.04, 0.06, 0.075, 1]); c = mix(N, L, roof, c, [0.010, 0.014, 0.018, 1]); e = N.new("ShaderNodeEmission"); L.new(c, e.inputs[0]); e.inputs[1].default_value = 1.6; L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m

# ── meshes ───────────────────────────────────────────────────────────────────
def mesh(name, v, f, mat, parent=None, smooth=True, attrs=None):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(v, float).tolist(), [], [tuple(int(i) for i in q) for q in f]); me.materials.append(mat)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    for k, a in (attrs or {}).items(): at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set("value", np.asarray(a, np.float32).ravel())
    me.update(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.parent = parent; return o
def rbox(name, hx, hy, hz, r, mat, parent=None, step=0.004, loc=(0, 0, 0), wear_w=0.006, deform=None, dark=None):
    """A soft box (half sizes, fillet r) on a fine grid, so wear can follow its edges. 'edge' = 1 on an edge, 0 a few mm away."""
    V, F, n0 = [], [], 0; h = np.array((hx, hy, hz))
    def ax(H):
        m = max(2, int(2 * (H - r) / step)); c = np.linspace(-(H - r), H - r, m + 1); q = np.linspace(0, 1, 5)[1:]
        return np.concatenate([-(H - r) - r * np.tan(q[::-1] * math.pi / 4), c, H - r + r * np.tan(q * math.pi / 4)])
    for d in range(3):
        a, b = [i for i in range(3) if i != d]; A_, B_ = np.meshgrid(ax(h[a]), ax(h[b]), indexing='ij')
        for s in (-1, 1):
            p = np.zeros(A_.shape + (3,)); p[..., a] = A_; p[..., b] = B_; p[..., d] = s * h[d]; i = np.arange(A_.size).reshape(A_.shape) + n0
            q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); q = q if (s > 0) == (d != 1) else q[:, ::-1]; V.append(p.reshape(-1, 3)); F.append(q); n0 += A_.size
    V = np.concatenate(V); F = np.concatenate(F); C_ = np.clip(V, -(h - r), h - r); D = V - C_; V = C_ + r * D / np.maximum(np.linalg.norm(D, axis=1), 1e-9)[:, None]
    g = np.sort(h - np.abs(V), axis=1)[:, 1]; e = np.exp(-(g / wear_w) ** 2) if dark is None else dark(V)
    if deform is not None: V = deform(V)
    o = mesh(name, V, F, mat, parent, attrs=dict(edge=e)); o.location = loc
    w = o.modifiers.new("weld", 'WELD'); w.merge_threshold = 1e-6; return o
def lathe(name, prof, mat, seg=64, parent=None, loc=(0, 0, 0)):
    """Turned about z: prof = [(z, r)]."""
    a = np.arange(seg) * 2 * math.pi / seg; v = [(r * math.cos(t), r * math.sin(t), z) for z, r in prof for t in a]
    f = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(prof) - 1) for k in range(seg)]
    o = mesh(name, v, f, mat, parent); o.location = loc; return o
def empty(name, loc=(0, 0, 0), rz=0.0): o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (0, 0, rz); return o
def slab(n, x0, x1, y0, y1, z0, z1, m): return rbox(n, (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2, 0.003, m, None, 5.0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def turned(name, prof, mat, seg=96, parent=None, loc=(0, 0, 0), edges=None, rnd=0.0009):
    """Turned about z from corner points [(z, r)]; each corner is rounded by rnd and marked in 'edge', so that wear sits there."""
    P = [np.array(p, float) for p in prof]; Q, E = [P[0]], [0.0]
    for i in range(1, len(P) - 1):
        a, b = P[i - 1] - P[i], P[i + 1] - P[i]; la, lb = np.linalg.norm(a), np.linalg.norm(b); a, b = a / max(la, 1e-9), b / max(lb, 1e-9); sharp = 1 + float(a @ b); q = min(rnd, la * .45, lb * .45); hard = 1.0 if sharp > 0.25 and (edges is None or i in edges) else 0.0
        far = min(0.004, la * .48); Q.append(P[i] + a * max(far, q * 1.2)); E.append(hard * .25)
        for t in np.linspace(0, 1, 6): Q.append((1 - t) ** 2 * (P[i] + a * q) + 2 * t * (1 - t) * P[i] + t * t * (P[i] + b * q)); E.append(hard)
        far = min(0.004, lb * .48); Q.append(P[i] + b * max(far, q * 1.2)); E.append(hard * .25)
    Q.append(P[-1]); E.append(0.0); o = lathe(name, [tuple(q) for q in Q], mat, seg, parent, loc); at = o.data.attributes.new("edge", 'FLOAT', 'POINT'); at.data.foreach_set("value", np.repeat(np.array(E, np.float32), seg)); return o
def sweep(name, C, R_, mat, parent=None, seg=20):
    """A round bar along the points C with a radius at each point."""
    C = [Vector(c) for c in C]; v, nr = [], None; R_ = [R_] * len(C) if isinstance(R_, float) else R_
    for i, p in enumerate(C):
        t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); v += [tuple(p + (nr * math.cos(k * TAU / seg) + bn * math.sin(k * TAU / seg)) * R_[i]) for k in range(seg)]
    f = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(C) - 1) for k in range(seg)] + [tuple(range(seg))[::-1], tuple(range(len(v) - seg, len(v)))]; return mesh(name, v, f, mat, parent)
def bez(p, n): p = [np.array(q, float) for q in p]; return [tuple((1 - t) ** 3 * p[0] + 3 * t * (1 - t) ** 2 * p[1] + 3 * t * t * (1 - t) * p[2] + t ** 3 * p[3]) for t in np.linspace(0, 1, n)]
WOOD, IRON, BODY, NICK, WIRE, BRASS, FOAM = table_wood(), enamel("base_enamel", "#15191a", rough=0.36), enamel("body_enamel", "#1b1d1e", rough=0.36, grain=1500.0), steel("nickel", "#8c8a84", 0.27), steel("wire", "#a5a29a", 0.32), brass(), foam()
RUB, BLACK, GLASS, WATER = plain("rubber", "#0c0c0d", 0.7, spec=0.3), plain("black", "#101112", 0.55), glassy("glass", 1.5), glassy("water", 1.333, (0.97, 0.985, 0.98, 1))
FL, STG = -0.74, -0.49                                                       # the floor; the top of the stage, 25 cm up
CAMZ, TURN = 0.245, math.radians(48)

# ── the judges' table: it runs away to the right; local x along it, local y toward the stage ──
TAB = empty("table_frame", (0, 0, 0), TURN)
rbox("table", 1.95, 0.44, 0.019, 0.006, WOOD, TAB, 0.05, (1.25, 0.36, -0.019), 0.01)
rbox("apron", 1.80, 0.012, 0.05, 0.002, WOOD, TAB, 0.2, (1.25, 0.72, -0.088))
for x in (-0.5, 1.2, 3.0): rbox("leg", 0.03, 0.30, 0.34, 0.004, BLACK, TAB, 0.2, (x, 0.36, -0.39))

# ── the microphone: cast base, short gooseneck, dynamic head behind a woven grille; it looks at the judge's chair (local -y) ──
DB, DR = 0.0835, 0.0252                                                       # where the grille's dome starts along the head, its radius
def grille(parent):
    """Woven wire: two families of wires pressed over a dome, and a slanted weave on the cone below the ring."""
    V, F = [], []
    def wire(P, r=0.00036, seg=6):
        P = [Vector(p) for p in P]; b = len(V); nr = None
        for i, p in enumerate(P):
            t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); V.extend(p + (nr * math.cos(k * TAU / seg) + bn * math.sin(k * TAU / seg)) * r for k in range(seg))
        F.extend((b + i * seg + k, b + i * seg + (k + 1) % seg, b + (i + 1) * seg + (k + 1) % seg, b + (i + 1) * seg + k) for i in range(len(P) - 1) for k in range(seg))
    n = 17; p_ = 1.0 / (n + .5)
    for fam in (0, 1):
        for i in range(-n, n + 1):
            c = i * p_; e = math.sqrt(max(0, 1 - c * c)); m = max(4, int(2 * e / p_ * 4)); P = []
            for s in np.linspace(-e, e, m + 1):
                u, v = (c, s) if fam == 0 else (s, c); r = math.hypot(u, v); th = min(r, 1.0) * math.pi / 2; wv = math.cos(math.pi * s / p_) * (1 if (i + fam) % 2 else -1); R_ = DR + 0.00034 * wv; a = math.atan2(v, u); P.append((R_ * math.sin(th) * math.cos(a), R_ * math.sin(th) * math.sin(a), DB + R_ * math.cos(th)))
            wire(P)
    for sgn in (-1, 1):
        for i in range(44):
            P = []
            for t in np.linspace(0, 1, 33): a = TAU * i / 44 + sgn * t * 0.95; wv = math.cos(math.pi * t * 13.3 + i * math.pi) * sgn; R_ = 0.0196 + (DR - 0.0196) * math.sin(t * math.pi / 2) ** .9 + 0.00032 * wv; P.append((R_ * math.cos(a), R_ * math.sin(a), 0.0640 + 0.0175 * t))
            wire(P)
    return mesh("grille", V, F, WIRE, parent)
PARTS = {}
def mic(lx, ly, rz=0.0, hero=False):
    """All microphones share the hero's meshes; only the hero carries the brass ring."""
    o = empty("mic", (lx, ly, 0), rz); o.parent = TAB; H_ = empty("head"); H_.parent = o; H_.location = (0, 0.010, 0.158); H_.rotation_euler = (math.radians(47), 0, 0)      # the head's own z points up and at the judge
    def put(n, par, mk):
        if n not in PARTS: PARTS[n] = mk(par); return PARTS[n]
        s = PARTS[n]; c = bpy.data.objects.new(n, s.data); sc.collection.objects.link(c); c.parent = par; c.location = s.location; c.rotation_euler = s.rotation_euler
        for md in s.modifiers: c.modifiers.new(md.name, md.type).merge_threshold = 1e-6
        return c
    put("foot", o, lambda p: turned("foot", [(0, 0), (0, .0520), (.0032, .0535), (.0032, 0)], RUB, 96, p)); put("base", o, lambda p: turned("base", [(.0030, 0), (.0030, .0565), (.0050, .0585), (.0130, .0585), (.0170, .0540), (.0245, .0410), (.0282, .0250), (.0290, .0)], IRON, 128, p, rnd=.0022))
    put("socket", o, lambda p: turned("socket", [(.022, 0), (.022, .0125), (.0345, .0125), (.0375, .0105), (.0405, .0105), (.0420, .0085), (.0420, 0)], NICK, 64, p, (0, .030, 0)))
    def on_slope(q, y, z): q.location = (0, y, z); q.rotation_euler = (math.radians(13), 0, 0); return q                                                            # let into the dome of the base, square to its slope
    put("plate", o, lambda p: on_slope(rbox("plate", .0165, .0098, .0030, .0010, NICK, p, .003), -.0325, .0250)); put("button", o, lambda p: on_slope(rbox("button", .0130, .0066, .0032, .0018, BODY, p, .0015, wear_w=.0018), -.0332, .0282))
    def neck(p):
        C = bez([(0, .030, .041), (0, .036, .095), (0, .055, .126), (0, .0125, .1555)], 620); ln = np.concatenate([[0], np.cumsum([math.dist(C[i], C[i + 1]) for i in range(len(C) - 1)])]); R_ = [.0054 + .00085 * abs(math.sin(math.pi * s / .0030)) ** .6 if .006 < s < ln[-1] - .008 else .0068 for s in ln]; return sweep("neck", C, R_, NICK, p, 28)
    put("neck", o, neck)
    put("collar", H_, lambda p: turned("collar", [(-.004, 0), (-.004, .0092), (.0060, .0092), (.0068, .0084), (.0085, .0084), (.0092, .0110), (.0150, .0118), (.0150, 0)], NICK, 64, p)); put("body", H_, lambda p: turned("body", [(.0148, 0), (.0148, .0123), (.0400, .0150), (.0560, .0186), (.0618, .0204), (.0640, .0204), (.0650, .0190), (.0650, 0)], BODY, 96, p))
    put("foam", H_, lambda p: lathe("foam", [(.0640, .0170), (.0800, .0232)] + [(DB + (DR - .0014) * math.sin(a), (DR - .0014) * math.cos(a)) for a in np.linspace(0, math.pi / 2, 14)], FOAM, 48, p)); put("grille", H_, grille)
    sl = put("switch_bed", H_, lambda p: rbox("switch_bed", .0045, .0090, .0012, .0008, NICK, p, .003, (0, 0, 0))); sl.location = (0, .0146, .0370); sl.rotation_euler = (math.radians(-97), 0, 0)
    ring = [(.0785, .0230), (.0785, .0266), (.0800, .0281), (.0822, .0281), (.0829, .0274), (.0836, .0281), (.0858, .0281), (.0873, .0266), (.0873, .0235)]
    if hero: turned("ring", ring, BRASS, 128, H_, edges=(1, 4, 7), rnd=.0007)
    else: put("ring_dark", H_, lambda p: turned("ring_dark", ring, BODY, 96, p, rnd=.0007))
    C = bez([(0, .060, .007), (.004, .11, .0035), (.02 + .05 * math.sin(lx * 7), .15, .0033), (.03, .235 + (.56 - ly), .0033)], 60) + [(.0302, .247 + (.56 - ly), .001), (.0304, .252 + (.56 - ly), -.012), (.031, .252 + (.56 - ly), -.2)]; sweep("cable", C, .0029, RUB, o, 12); return o
HX, HY = 0.425, 0.578
mic(HX, HY, math.radians(-14), True)
for i, x in enumerate((1.03, 1.66, 2.30)): mic(x, HY + (.02, -.01, .02)[i], (.12, -.2, .1)[i])

# ── the score sheet, its free corner in the draught; the pencil; a second judge's sheets further on ──
def leaf(name, mat, cx, cy, rz, z, bend=0.0):
    nx, ny = 30, 42; U, V_ = np.meshgrid(np.linspace(0, 1, nx + 1), np.linspace(0, 1, ny + 1)); X, Y = (U - .5) * SW, (V_ - .5) * SH; c = np.clip(((U - .55) / .45 * .8 + (V_ - .55) / .45 * .9) - .62, 0, None)           # 0 on the flat part, about 1 at the far right corner
    def pose(a): r = c * .070; return np.stack([X - a * a * r * .45 * c, Y - a * a * r * .40 * c, .00025 + .0006 * np.sin(U * 7 + rz * 9) ** 2 * np.sin(V_ * 5) ** 2 + a * r * np.sqrt(np.clip(c, 0, None))], -1).reshape(-1, 3)
    i = np.arange((nx + 1) * (ny + 1)).reshape(ny + 1, nx + 1); o = mesh(name, pose(bend), np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4), mat, TAB); uv = o.data.uv_layers.new(name="UVMap"); li = np.empty(len(o.data.loops), int); o.data.loops.foreach_get("vertex_index", li); uv.data.foreach_set("uv", np.stack([U.ravel(), V_.ravel()], -1)[li].astype(np.float32).ravel())
    o.location = (cx, cy, z); o.rotation_euler = (0, 0, rz); return o, pose
SHEET, SHEET2 = paper("sheet", sheet_img(3)), paper("sheet2", sheet_img(8))
leaf("under", SHEET2, .634, .452, math.radians(-3.5), .0002, .12); top, pose = leaf("top", SHEET, .622, .440, math.radians(5), .0012, .0)
top.shape_key_add(name="rest"); CURL = []
for a in (.35, .70, 1.05): k = top.shape_key_add(name="c%d" % (a * 100)); k.data.foreach_set("co", pose(a).ravel().astype(np.float32)); CURL.append((a, k))
for x in (1.27, 1.90): leaf("other", SHEET2, x, .42, math.radians(-6 + x * 4), .0004, .25)
PAINT, CEDAR, LEAD = enamel("pencil_paint", "#1f3034", metal="#8a6a48", rough=.32, amt=.8), plain("cedar", "#8d6847", .7), plain("lead", "#1d1d1f", .4)
def pencil(x, y, rz, z=.0052):
    o = empty("pencil", (x, y, z), rz); o.parent = TAB; o.rotation_euler = (0, math.pi / 2, rz)
    turned("wood", [(-.068, .0036), (.066, .0036)], PAINT, 6, o).data.polygons.foreach_set("use_smooth", [False] * 6); lathe("cone", [(.0655, .0037), (.084, .0011)], CEDAR, 24, o); lathe("tip", [(.0838, .0011), (.0885, .0003), (.0886, 0)], LEAD, 16, o); lathe("end", [(-.0682, 0), (-.0682, .0034), (-.067, .0036)], CEDAR, 6, o); return o
pencil(.640, .432, math.radians(152))
# name cards: folded, one at each place
def card(x, y, rz, seed):
    o = empty("card", (x, y, 0), rz); o.parent = TAB; w, h, d = .088, .052, .024
    for s in (-1, 1):
        me = mesh("fold", [(-w * -s, s * d, 0), (w * -s, s * d, 0), (w * -s, 0, h), (-w * -s, 0, h)], [(0, 1, 2, 3)], CARDS[seed % 2], o, False); u = me.data.uv_layers.new(name="UVMap"); u.data.foreach_set("uv", np.array([(0, 0), (1, 0), (1, 1), (0, 1)] if s < 0 else [(1, 0), (0, 0), (0, 1), (1, 1)], np.float32).ravel())
CARDS = [paper("card0", card_img(5), 0.05), paper("card1", card_img(6), 0.05)]
card(.80, .715, -.05, 0); card(1.42, .715, .06, 1); card(2.03, .715, -.04, 0)

# ── the glass of water; its surface trembles (two standing rings, whole cycles) ──
def tumbler(x, y, near=False, fill=.060):
    r0, r1, h = .0285, .0345, .098; o = empty("tumbler", (x, y, .0002)); o.parent = TAB; ri = lambda z: r0 - .0016 + (r1 - r0) * z / h; T_ = .0095; sg = 96 if near else 40
    pr = [(.0002, 0), (.0002, r0 - .003), (.0010, r0 - .0010), (.0030, r0)] + [(z, r0 + (r1 - r0) * z / h) for z in np.linspace(.006, h - .001, 14)] + [(h, r1 - .0004), (h + .0002, r1 - .0010), (h - .0002, r1 - .0016)]
    lathe("glass", pr + [(z, ri(z)) for z in np.linspace(h - .002, T_ + .004, 14)] + [(T_ + .0012, ri(T_) - .002), (T_, ri(T_) - .006), (T_, 0)], GLASS, sg, o); rs = np.linspace(ri(fill) - .0012, 0, 26)
    w = lathe("water", [(T_ + .0001, 0), (T_ + .0001, ri(T_) - .006), (T_ + .0013, ri(T_) - .0021)] + [(z, ri(z) - .0001) for z in np.linspace(T_ + .004, fill, 12)] + [(fill - .0008, r) for r in rs], WATER, sg, o)
    if near:
        V = np.array([v.co[:] for v in w.data.vertices]); w.shape_key_add(name="rest"); R_ = np.hypot(V[:, 0], V[:, 1]); surf = np.arange(len(V)) >= 15 * sg
        for n, kk in enumerate((420.0, 640.0)): q = V.copy(); q[:, 2] += np.where(surf, .000035 * np.cos(R_ * kk) * (1 - .4 * R_ / .03), 0); k = w.shape_key_add(name="w%d" % n); k.slider_min = -1; k.data.foreach_set("co", q.ravel().astype(np.float32)); WAVES.append(k)
WAVES = []
tumbler(.360, .705, True); tumbler(1.62, .70); 

# ── the room: polished concrete, painted brick, a window with the last of the day, a radiator, a dark curtain behind the stage ──
FLOOR, STAGE, WALL, FAB, STEEL_, TIM, FELT = mottled("concrete", "#232628", "#3a3d3e", .38, 1.6, spec=.4), mottled("stage", "#1b1714", "#3b322a", .55, 2.2, (1, 5, 1), .35), brick(), mottled("curtain", "#22282b", "#30373a", .9, 14.0, (1, 1, .1), .1), plain("dark_steel", "#1c2022", .45, .5), mottled("oiled_oak", "#4a3828", "#5f4a37", .5, 2.5, (1, 9, 1), .3), mottled("panel", "#2c3436", "#394244", .6, 3.0, spec=.3)
WY = 8.0; SASH, RAD = plain("sash", "#0b0d0e", .9, spec=.1), plain("radiator", "#4a5052", .5)
slab("floor", -8, 9, -3, WY + .3, FL - .1, FL, FLOOR); slab("wall_back", -8, -3.75, WY, WY + .25, FL, 3.4, WALL); slab("wall_sill", -3.75, -2.25, WY, WY + .25, FL, .16, WALL); slab("wall_rest", -2.25, 9, WY, WY + .25, FL, 3.4, WALL); slab("ceiling", -8, 9, -3, WY + .3, 3.3, 3.4, BLACK)
slab("wall_right", 6, 6.2, -3, WY, FL, 3.4, WALL); slab("wall_left", -6.2, -6, -3, WY, FL, 3.4, WALL); slab("wall_rear", -8, 9, -3.2, -3, FL, 3.4, BLACK)
mesh("outside", [(-6, WY + 1.2, -1), (0, WY + 1.2, -1), (0, WY + 1.2, 4), (-6, WY + 1.2, 4)], [(0, 1, 2, 3)], dusk(), smooth=False)
for x in (-3.75, -3.375, -3.0, -2.625, -2.25): slab("muntin", x - .017, x + .017, WY + .06, WY + .10, .16, 3.0, SASH)
for z in (.20, .62, 1.06, 1.5): slab("muntin", -3.75, -2.25, WY + .06, WY + .10, z - .015, z + .015, SASH)
slab("sill", -3.82, -2.18, WY - .06, WY + .1, .13, .17, STEEL_)
for i in range(15): rbox("rib", .030, .055, .27, .024, RAD, None, .05, (-3.55 + i * .078, WY - .12, -.30))
sweep("pipe", [(-2.40, WY - .10, -.52), (-2.2, WY - .10, -.52), (-2.12, WY - .10, -.50), (-2.10, WY - .10, -.42), (-2.10, WY - .10, 3.3)], .021, STEEL_)
rbox("stage", 2.75, 1.45, .012, .004, STAGE, None, .3, (.55, 5.85, STG - .012)); slab("riser", -2.17, 3.27, 4.425, 7.28, FL, STG - .024, BLACK); slab("nosing", -2.2, 3.3, 4.392, 4.402, STG - .045, STG + .002, steel("alu_edge", "#6e7274", .4)); slab("step", -1.75, -.85, 4.05, 4.40, FL + .09, FL + .125, STAGE); slab("step_body", -1.72, -.88, 4.08, 4.40, FL, FL + .09, BLACK)
nx = 420; xs = np.linspace(-1.75, 4.6, nx); fold = 7.42 + .055 * np.sin(xs * 33 + 1.3 * np.sin(xs * 4.1)) + .018 * np.sin(xs * 71 + 2); v = [(x, y + (.012 * math.sin(x * 9) if z < 0 else 0), z) for z in (STG - .2, 3.2) for x, y in zip(xs, fold)]; mesh("curtain", v, [(i, i + 1, nx + i + 1, nx + i) for i in range(nx - 1)], FAB)

# the screen: a small folding one on two legs, turned a little to the judges
SCR = empty("screen", (1.47, 6.75, 0), math.radians(-10)); SW2, Z0, Z1 = .755, .20, 1.05
o = mesh("projection", [(-SW2, 0, Z0), (SW2, 0, Z0), (SW2, 0, Z1), (-SW2, 0, Z1)], [(0, 1, 2, 3)], screen(), SCR, False); o.data.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array([(0, 0), (1, 0), (1, 1), (0, 1)], np.float32).ravel())
for n, x, z, hx, hz in (("l", -SW2 - .025, (Z0 + Z1) / 2, .025, (Z1 - Z0) / 2 + .05), ("r", SW2 + .025, (Z0 + Z1) / 2, .025, (Z1 - Z0) / 2 + .05), ("b", 0, Z0 - .025, SW2, .025), ("t", 0, Z1 + .025, SW2, .025)): rbox("frame_" + n, hx, .022, hz, .004, BLACK, SCR, .3, (x, 0, z))
for s in (-1, 1): rbox("leg", .018, .018, (Z0 - STG) / 2, .003, STEEL_, SCR, .3, (s * .70, .01, (Z0 + STG) / 2)); rbox("foot", .02, .28, .014, .004, STEEL_, SCR, .3, (s * .70, 0, STG + .014))

# the mark on the floor: two strips of cloth tape
MARK = Vector((-.30, 5.25, STG)); TAPE = plain("tape", "#7d776a", .8)
for a in (0, 90): rbox("tape", .27 if a else .20, .024, .0008, .0004, TAPE, None, .2, (MARK.x, MARK.y, STG + .001 + (a > 0) * .0008)).rotation_euler = (0, 0, math.radians(a - 14))
# the stand and the prototype on it: a milled block with cooling fins, a turned barrel, a loose board on posts and a cable
ST = empty("stand", (.33, 5.40, STG), math.radians(-14)); ALU, GREY = steel("milled", "#7d7e7c", .42), plain("board", "#1d3a30", .5)
rbox("top", .235, .185, .014, .004, TIM, ST, .1, (0, 0, .93)); rbox("front", .165, .010, .40, .003, FELT, ST, .1, (0, -.10, .50)); rbox("foot", .20, .17, .010, .004, STEEL_, ST, .2, (0, .02, .010))
for s in (-1, 1):
    for y in (-.082, .10): rbox("post", .011, .011, .455, .002, STEEL_, ST, .3, (s * .176, y, .47))
PR = empty("prototype", (0, -.01, .944), math.radians(8)); PR.parent = ST; PR.scale = (1.22,) * 3; PCB, COP = mottled("pcb", "#173428", "#214536", .45, 30.0), steel("tinned", "#a19c90", .4)       # an open frame on a milled base: bare board, heat sink, loose wires
rbox("base", .165, .105, .011, .003, ALU, PR, .05, (0, 0, .011))
for sx in (-1, 1):
    for sy in (-1, 1): rbox("upright", .0065, .0065, .098, .001, ALU, PR, .1, (sx * .150, sy * .088, .120))
    rbox("rail", .0065, .0945, .0065, .001, ALU, PR, .1, (sx * .150, 0, .2235))
rbox("rail", .1435, .0065, .0065, .001, ALU, PR, .1, (0, .088, .2235))
bd = empty("board", (-.035, -.030, .122), 0); bd.parent = PR; bd.rotation_euler = (math.radians(-12), 0, 0); rbox("pcb", .096, .0020, .070, .0008, PCB, bd, .1)
for x, z, w, h in ((-.040, -.018, .034, .032), (-.040, .050, .040, .006), (.040, .050, .018, .007)): rbox("chip", w, .004, h, .001, BLACK, bd, .1, (x, -.006, z))      # one large chip and two connectors: small parts spread about read as a face
for i in range(4): c_ = lathe("cap", [(0, 0), (0, .007), (.018, .007), (.0185, 0)], COP, 16, bd, (.076, -.002, -.045 + i * .019)); c_.rotation_euler = (math.pi / 2, 0, 0)
for sx in (-1, 1): rbox("bracket", .006, .010, .016, .001, ALU, PR, .1, (-.035 + sx * .075, -.040, .036))
rbox("sink", .036, .040, .006, .001, ALU, PR, .1, (.100, -.030, .028))
for i in range(6): rbox("fin", .0026, .040, .030, .0006, ALU, PR, .1, (.069 + i * .0124, -.030, .062))
for i, (col_, a, b_, h_) in enumerate((("#6e2a22", (-.10, -.034, .188), (.085, -.02, .094), .285), ("#77736a", (-.055, -.034, .188), (.105, -.03, .094), .262), ("#1b1c1e", (-.01, -.034, .188), (.125, -.02, .094), .240))): sweep("wire", bez([a, (a[0] - .01, -.06, h_), (b_[0] - .02, -.07, h_ + .01), b_], 30), .0034, plain("wire%d" % i, col_, .5), PR, 10)
sweep("cable", bez([(-.13, 0, 1.0), (-.22, .02, 1.02), (-.255, .06, .96), (-.25, .10, .62)], 30) + bez([(-.25, .10, .62), (-.245, .14, .25), (-.2, .2, .02), (.5, .6, .008)], 30)[1:], .006, RUB, ST, 10)

# ── light ────────────────────────────────────────────────────────────────────
LAMP = Vector((-.62, 4.95, 1.80)); sp = bpy.data.lights.new("spot", 'SPOT'); sp.spot_size = math.radians(25); sp.spot_blend = .5; sp.shadow_soft_size = .05; so = bpy.data.objects.new("spot", sp); sc.collection.objects.link(so); so.location = LAMP; so.rotation_euler = (MARK - LAMP).to_track_quat('-Z', 'Y').to_euler(); SPOT = 800.0
bh = 3.0; br = math.tan(math.radians(12.2)) * bh; bm = lathe("beam", [(-.15, .15 / bh * br), (-bh, br)], beam_mat(), 96); bm.location = LAMP; bm.rotation_euler = so.rotation_euler; bm.visible_diffuse = bm.visible_shadow = bm.visible_glossy = bm.visible_transmission = False
def soft(*a, **k): o = area(*a, **k); o.visible_camera = False; return o
key = soft("key", (1.0, .78, .55), 8.0, .22, (.80, .10, .70), (-.10, .68, .08), sy=.22, spread=70)                      # the judges' own lamp, behind the lens on the right
rim = soft("rim", (.55, .78, 1.0), 9.0, .5, (-1.25, 1.55, .75), (-.13, .70, .12), sy=.9, spread=80)                       # the window's dusk, from the left behind the microphone
fill = soft("fill", (.60, .80, 1.0), 1.2, 1.2, (-1.3, -.5, 1.1), (0, .8, 0), sy=1.0)
win = soft("window", (.50, .74, 1.0), 45.0, 1.4, (-3.0, WY - .1, 1.2), (-.8, 4.5, -.5), sy=1.8)
grz = soft("wall_graze", (.62, .80, .95), 150.0, 2.4, (-3.4, WY - 1.0, 3.1), (-3.2, WY, .3), sy=.3); grz.visible_glossy = False                   # daylight from a higher window, down the brick
acc = soft("stand_light", (1.0, .80, .60), 4.2, .16, (-.35, 4.0, 2.7), (.33, 5.40, .5), spread=24); acc.visible_glossy = True
scl = soft("screen_light", (.72, .88, 1.0), 5.0, 1.8, (1.30, 6.65, .55), (.8, 3.0, -.2), sy=1.0); scl.visible_glossy = False
wash = soft("wash", (1.0, .76, .52), 75.0, 3.2, (1.4, 5.2, 3.1), (1.4, 7.4, .6), sy=.2, spread=90); wash.visible_glossy = False           # house light left on low over the curtain
tpool = soft("table_pool", (1.0, .77, .54), 6.0, .4, (1.0, 1.35, 1.6), (.95, 1.35, 0), spread=70); tpool.visible_glossy = False
rcard = soft("ring_card", (1.0, .84, .62), .5, .35, (.25, .05, .42), (-.12, .66, .22), sy=.2)
only = bpy.data.collections.new("brass_only"); [only.objects.link(o) for o in bpy.data.objects if o.type == 'MESH' and o.data.materials and o.data.materials[0] == BRASS]; rcard.light_linking.receiver_collection = only
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.35, .5, .62, 1); wd.node_tree.nodes["Background"].inputs[1].default_value = .006

# ── dust in the beam: each speck keeps to its own closed path ──
DUSTM = bpy.data.materials.new("dust"); DUSTM.use_nodes = True; N, L = DUSTM.node_tree.nodes, DUSTM.node_tree.links; e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (1.0, .74, .46, 1); e.inputs[1].default_value = .30; L.new(e.outputs[0], N["Material Output"].inputs[0]); DUSTM.cycles.emission_sampling = 'NONE'; CTRL["dust"] = e.inputs[1]
RD, DU = random.Random(9), []; ax = (MARK - LAMP).normalized(); s1 = ax.orthogonal().normalized(); s2 = ax.cross(s1)
for i in range(46):
    t = RD.uniform(.50, .96) * (MARK - LAMP).length; r = math.tan(math.radians(7.0)) * t * math.sqrt(RD.random()); a = RD.uniform(0, TAU); o = lathe("dust", [(-1, 0), (-.7, .7), (0, 1), (.7, .7), (1, 0)], DUSTM, 8); o.scale = (RD.uniform(.0025, .0045),) * 3; o.visible_diffuse = o.visible_shadow = o.visible_glossy = o.visible_transmission = False
    DU.append((o, LAMP + ax * t + s1 * r * math.cos(a) + s2 * r * math.sin(a), RD.uniform(0, TAU), RD.uniform(.05, .13), RD.uniform(.05, .16), RD.choice((-1, 1))))

# ── what moves ───────────────────────────────────────────────────────────────
def ease(t): t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)
def seg(f, a, b): return ease((f - a) / (b - a))
def screen_at(f):
    """Slide 0 is on from frame 1, its line draws until 96; slide 1 comes at 146-154, draws 158-236; slide 0 is back at 292-300, its line not drawn yet."""
    g = (f - 1) % NF + 1; fade = seg(g, 146, 154) - seg(g, 292, 300.5); p0 = .15 + .75 * seg(g, 8, 96) if g < 200 else .15; p1 = .46 + .48 * seg(g, 156, 236) if g > 100 else .46; return p0, p1, fade
def lamp_at(f): a = TAU * (f - 1) / NF; return 1.0 + .24 * math.sin(a - .3) + .06 * math.sin(3 * a + 1.0)
def lamp_col(g): t = min(1, max(0, (g - .7) / .6)); return (1.0, .60 + .12 * t, .30 + .17 * t)
def haze_at(f, q): t = ((f - 1) / NF + .5 * q) % 1.0; w = math.sin(math.pi * t) ** 2; o = 1 - w; n = math.sqrt(w * w + o * o); return (3.1 * q + .10 * t, .7 * q, .42 * t), w / n
def curl_at(f): g = (f - 1) % NF; b = lambda c, w, h: h * math.exp(-((((g - c + 150) % NF) - 150) / w) ** 2); return .10 + b(62, 20, .72) + b(84, 15, .22) + b(212, 24, .50)
def wave_at(f, n): a = TAU * (f - 1) / NF; env = .55 + .45 * math.cos(2 * a - .8); return env * math.sin((9, 13)[n] * a + n)
def dust_at(f, d): a = TAU * (f - 1) / NF * d[5] + d[2]; return d[1] + Vector((d[3] * math.cos(a), .5 * d[3] * math.sin(a), d[4] * math.sin(a + .6)))
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 0; cam.clip_start = .02; cam.clip_end = 100
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = 40; cam.dof.aperture_fstop = 8.0
R48 = Matrix.Rotation(TURN, 3, 'Z'); FOCUS = R48 @ Vector((HX + .008, HY - .035, .215)); PITCH = math.radians(-7.2)
def cam_at(f):
    ph = TAU * (f - 1) / NF; push = .5 - .5 * math.cos(ph); loc = Vector((.016 * math.sin(ph), .022 * push, CAMZ + .005 * push)); aim = Vector((0, 1.6, CAMZ + 1.6 * math.tan(PITCH))); rot = (aim - loc).to_track_quat('-Z', 'Y'); return loc, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1)))
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera %.1e m" % (a[0] - b[0]).length, "screen", [abs(x - y) for x, y in zip(screen_at(1), screen_at(301))], "lamp %.1e" % abs(lamp_at(1) - lamp_at(301)), "curl %.1e" % abs(curl_at(1) - curl_at(301)), "waves", [abs(wave_at(1, n) - wave_at(301, n)) for n in (0, 1)], "dust %.1e" % max((dust_at(1, d) - dust_at(301, d)).length for d in DU), "haze", [abs(haze_at(1, q)[1] - haze_at(301, q)[1]) for q in (0, 1)]); raise SystemExit(0)
prev = None; BEAM = .066
def kv(sock, v, f): sock.default_value = v; sock.keyframe_insert("default_value", frame=f)
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    p0, p1, fade = screen_at(f); kv(CTRL["p0"], p0, f); kv(CTRL["p1"], p1, f); kv(CTRL["fade"], fade, f); g = lamp_at(f); sp.energy = SPOT * g; sp.color = lamp_col(g); sp.keyframe_insert("energy", frame=f); sp.keyframe_insert("color", frame=f); kv(CTRL["beam"], BEAM * g, f)
    for q in (0, 1): o_, w = haze_at(f, q); kv(CTRL["haze%d" % q][0], o_, f); kv(CTRL["haze%d" % q][1], w, f)
    c = curl_at(f); ks = [0.0] + [a for a, _ in CURL]
    for i, (a, k) in enumerate(CURL): lo = ks[i]; hi = ks[i + 2] if i + 2 < len(ks) else 9; k.value = max(0, min((c - lo) / (a - lo), 1 if i + 2 >= len(ks) else (hi - c) / (hi - a))); k.keyframe_insert("value", frame=f)
    for n, k in enumerate(WAVES): k.value = wave_at(f, n); k.keyframe_insert("value", frame=f)
    for d in DU: d[0].location = dust_at(f, d); d[0].keyframe_insert("location", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.045; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 8; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 7; cy.transparent_max_bounces = 10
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
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
