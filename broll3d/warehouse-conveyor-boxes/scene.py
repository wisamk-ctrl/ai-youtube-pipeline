"""warehouse-conveyor-boxes, Blender Cycles: shipping cartons riding a powered roller conveyor towards the lens, a dark warehouse behind.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). What moves, all pure functions of the frame number:
  - the cartons: three kinds in turn (A, B, C, A, ...), one pitch apart, all at the same steady speed. In 300 frames the line travels exactly
    three pitches, so every carton ends where the next one of its own kind stood. They rock by hundredths of a degree over the rollers;
  - the rollers: no slip. Three pitches are fourteen turns of a 50 mm roller, so each roller is back in its own position too;
  - the amber lamp on the photo-eye: bright while a carton breaks the beam, dim in the gaps (three times a loop, 6-frame fades);
  - the camera, a small closed ellipse keyed on every frame.
Speed: 7.33 mm a frame (220 mm a second) against 75 mm between rollers = a tenth; a roller turns 16.8 degrees a frame.
Gold appears once: the lamp.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check every moving value at frames 1 and 301 and stop.

Millimetres, z up, z = 0 on top of the rollers; the line runs along y, towards the lens (-y). Everything is built and drawn here: no files, logos,
digits or letters; marks are plain upright strokes and dots, and nothing on a label can be scanned.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix
from PIL import Image, ImageDraw, ImageFilter

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1); ap.add_argument("--border", default="")
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, MM, PI = 30, 300, 0.001, math.pi
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; COLL = sc.collection
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── motion, as plain functions of the frame ──────────────────────────────────
RR, RP_ = 25.0, 75.0                                                 # roller radius, distance between rollers
KINDS, TURNS = 3, 14
TRAVEL = TURNS * 2 * PI * RR; PITCH = TRAVEL / KINDS; VEL = TRAVEL / NF
Y0 = -60.0                                                           # where carton 0 (kind A) stands in frame 1
def carton_y(i, f): return Y0 + i * PITCH - VEL * (f - 1)
def carton_rock(i, f):
    """Lift in mm and pitch in radians: small, and only a function of where the carton is over the rollers."""
    y = carton_y(i, f); a = 2 * PI * y / RP_; b = 2 * PI * y / 412.0 + (i % KINDS)
    return .10 * math.sin(a) + .16 * math.sin(b), 2.2e-4 * math.cos(a + 1.0) + 5e-4 * math.sin(b + .7)
def roller_a(f): return VEL * (f - 1) / RR
YS = 60.0                                                            # the photo-eye's place along the line
def sm(x): x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)
def lamp_at(f):
    """0..1: how far a carton covers the beam, faded over 6 frames."""
    on = 0.0
    for i in range(-8, 12):
        d = carton_y(i, f) - YS; hl = KIND[i % KINDS]["L"] / 2; on = max(on, sm((hl - abs(d)) / (6 * VEL) + .5))
    return on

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
def bump(N, L, b, h, dist, strength=0.6):
    n = N.new("ShaderNodeBump"); n.inputs["Strength"].default_value = strength; n.inputs["Distance"].default_value = dist; L.new(h, n.inputs["Height"]); L.new(n.outputs[0], b.inputs["Normal"])
def obj_co(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def up_z(N, L): s = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeNewGeometry").outputs["Normal"], s.inputs[0]); return s.outputs[2]
def attr(N, name): a = N.new("ShaderNodeAttribute"); a.attribute_name = name; return a.outputs["Fac"]
def paint(name, col, col2, rough=.42, dust=.3, chips=.0, sc_=6.0, wob=.00012, spec=.42):
    """Brushed-on enamel on rolled steel: faint waviness, uneven sheen, dust on top, a few chips."""
    m, N, L, b = new_mat(name); P = obj_co(N); big = noise(N, L, P, sc_, 4.0, .6); fine = noise(N, L, P, 110.0, 4.0, .65); k = mix(N, L, rng(N, L, big, .35, .7, 0, 1), lin(col), lin(col2))
    k = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, up_z(N, L), .3, .95, 0, dust), rng(N, L, fine, .3, .7, .35, 1)), k, lin("#8b867d"))
    if chips: c = rng(N, L, mth(N, L, 'ADD', fine, mth(N, L, 'MULTIPLY', noise(N, L, P, 9.0, 1.0), .5)), .98 - chips, .995 - chips, 0, 1); k = mix(N, L, c, k, lin("#3f3833"))
    L.new(k, b.inputs["Base Color"]); L.new(rng(N, L, fine, .3, .7, rough - .05, rough + .08), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = spec; bump(N, L, b, noise(N, L, P, 60.0, 2.0), wob, .6); return m
def metal(name, col, dirt, rough, sc_=120.0, amt=.6, bmp=.000012, var=.08):
    m, N, L, b = new_mat(name); P = obj_co(N); n = noise(N, L, P, sc_, 4.0, .62); L.new(mix(N, L, rng(N, L, n, .40, .70, 0, amt), lin(col), lin(dirt)), b.inputs["Base Color"]); b.inputs["Metallic"].default_value = 1.0
    L.new(rng(N, L, n, .3, .7, rough - var * .4, rough + var), b.inputs["Roughness"]); bump(N, L, b, noise(N, L, P, 1400.0, 2.0), bmp, .5); return m
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
def glow(name, col, e):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = (.02, .02, .02, 1); b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = e; m.cycles.emission_sampling = 'NONE'; return m
def image(N, path, data=False, ext='REPEAT'):
    t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path); t.extension = ext; t.interpolation = 'Cubic'
    if data: t.image.colorspace_settings.name = 'Non-Color'
    return t
def stretch(N, L, P, s, rot=(0, 0, 0)):
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = s; mp.inputs["Rotation"].default_value = rot; L.new(P, mp.inputs[0]); return mp.outputs[0]
def kraft_mat(name, tint, dirt, paths):
    """Unbleached corrugated board: fibres and flute washboarding from the texture; rubbed pale on folds, grey with handling, a few long scuffs."""
    m, N, L, b = new_mat(name); P = obj_co(N); c = image(N, paths[0]); h = image(N, paths[1], True); e = attr(N, "edge")
    mu = N.new("ShaderNodeMix"); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = 1.0; L.new(c.outputs[0], mu.inputs[6]); mu.inputs[7].default_value = (*tint, 1); k = mu.outputs[2]
    big, mid, fine = noise(N, L, P, 6.0, 3.0, .55), noise(N, L, P, 42.0, 4.0, .65), noise(N, L, P, 260.0, 3.0, .6)
    k = mix(N, L, rng(N, L, mth(N, L, 'ADD', big, mth(N, L, 'MULTIPLY', mid, .5)), .72, .98, 0, dirt), k, lin("#3e342a"))                    # handling dirt in soft patches
    s1 = noise(N, L, stretch(N, L, P, (30, 5, 95), (math.radians(14), 0, 0)), 1.0, 4.0, .6)
    k = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, s1, .66, .74, 0, .55), rng(N, L, mid, .35, .6, 0, 1)), k, lin("#c2a27a"))                    # scuffs: the liner's skin rubbed off
    s2 = noise(N, L, stretch(N, L, P, (24, 4, 120), (math.radians(-9), 0, 0)), 1.0, 3.0, .6)
    k = mix(N, L, rng(N, L, s2, .70, .78, 0, .30), k, lin("#2c2621"))                                                                      # rubber and steel marks
    w = mth(N, L, 'ADD', e, mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', mid, .5), 1.5)); k = mix(N, L, rng(N, L, w, .62, 1.05, 0, .62), k, lin("#c0a27c"))
    k = mix(N, L, rng(N, L, mth(N, L, 'ADD', e, mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', fine, .5), 1.8)), .95, 1.25, 0, .7), k, lin("#5a4632"))
    L.new(k, b.inputs["Base Color"]); L.new(rng(N, L, mid, .3, .7, .68, .84), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = .22
    bump(N, L, b, mth(N, L, 'ADD', h.outputs[0], mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', fine, e), .9)), .00022, 1.0); return m
def edge_mat(name, paths, col="#a98a64"):
    m, N, L, b = new_mat(name); P = obj_co(N); n = noise(N, L, P, 900.0, 3.0, .65); L.new(mix(N, L, rng(N, L, n, .3, .7, 0, .7), lin(col), lin("#6e5439")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .92; b.inputs["Specular IOR Level"].default_value = .1; bump(N, L, b, n, .0002, .7); return m
def tape_mat():
    """Brown polypropylene tape: glossy film, milky where it never touched the board, dull along its rubbed edges."""
    m, N, L, b = new_mat("tape"); P = obj_co(N); T = N.new("ShaderNodeTexCoord").outputs["UV"]; f = noise(N, L, P, 160.0, 3.0, .6)     # UV: 1 = 100 mm, v runs along the tape
    air = mth(N, L, 'MAXIMUM', rng(N, L, noise(N, L, stretch(N, L, T, (34, 1.6, 1)), 1.0, 1.0, .4), .70, .74, 0, .8), attr(N, "air")); w = noise(N, L, stretch(N, L, T, (16, .9, 1)), 1.0, 2.0, .5)      # long narrow bubbles and creases
    L.new(mix(N, L, mth(N, L, 'MULTIPLY', air, .40), lin("#614d39"), lin("#8f7a61")), b.inputs["Base Color"]); L.new(rng(N, L, mth(N, L, 'ADD', f, mth(N, L, 'MULTIPLY', air, .3)), .3, 1.0, .36, .52), b.inputs["Roughness"]); L.new(rng(N, L, up_z(N, L), .3, .8, .34, .03), b.inputs["Specular IOR Level"])
    bump(N, L, b, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', air, .5), mth(N, L, 'MULTIPLY', w, .7)), .00030, .7); return m
def decal_mat(name, path, rough=.6, spec=.3, crease=0.0):
    m, N, L, b = new_mat(name); t = image(N, path, ext='EXTEND'); L.new(t.outputs[0], b.inputs["Base Color"]); L.new(t.outputs[1], b.inputs["Alpha"]); b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = spec
    if crease: P = obj_co(N); bump(N, L, b, noise(N, L, P, 38.0, 4.0, .6), crease, .6)
    return m
def strap_mat():
    m, N, L, b = new_mat("strap"); P = obj_co(N); n = noise(N, L, P, 120.0, 4.0, .6); L.new(mix(N, L, rng(N, L, n, .4, .75, 0, .6), lin("#1b1e20"), lin("#4b4a46")), b.inputs["Base Color"]); L.new(rng(N, L, n, .3, .7, .34, .52), b.inputs["Roughness"]); bump(N, L, b, noise(N, L, P, 420.0, 1.0), .00015, .7); return m
def roller_mat():
    """Galvanised tube. The middle, where cartons ride, is polished in fine rings; the ends stay dull and grey. Smudges, a weld seam and rubber
    marks are fixed to the tube, so its turning can be seen. Every roller gets its own shift of the pattern."""
    m, N, L, b = new_mat("roller"); P = obj_co(N); oi = N.new("ShaderNodeObjectInfo"); ad = N.new("ShaderNodeVectorMath"); ad.operation = 'ADD'; L.new(P, ad.inputs[0])
    cm = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'MULTIPLY', oi.outputs["Random"], 9.0), cm.inputs[0]); L.new(cm.outputs[0], ad.inputs[1]); Q = ad.outputs[0]
    s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); ax = mth(N, L, 'ABSOLUTE', s.outputs[0]); track = rng(N, L, mth(N, L, 'ADD', ax, mth(N, L, 'MULTIPLY', noise(N, L, Q, 14.0, 2.0), .05)), .205, .160, 0, 1)
    ring = noise(N, L, stretch(N, L, Q, (420, 3, 3)), 1.0, 3.0, .6); sp = N.new("ShaderNodeTexVoronoi"); sp.inputs["Scale"].default_value = 90.0; L.new(Q, sp.inputs["Vector"]); sg = N.new("ShaderNodeSeparateColor"); L.new(sp.outputs["Color"], sg.inputs[0])
    blot = noise(N, L, stretch(N, L, Q, (9, 24, 24)), 1.0, 3.0, .6); rub = noise(N, L, stretch(N, L, Q, (16, 34, 34), (.3, 0, 0)), 1.7, 2.0, .5)
    k = mix(N, L, sg.outputs[0], lin("#74787a"), lin("#868a8b")); k = mix(N, L, mth(N, L, 'MULTIPLY', track, .75), k, lin("#a7a6a2")); k = mix(N, L, rng(N, L, ring, .5, .72, 0, .35), k, lin("#55534f"))
    seam = N.new("ShaderNodeMath"); seam.operation = 'ARCTAN2'; L.new(s.outputs[2], seam.inputs[0]); L.new(s.outputs[1], seam.inputs[1]); sa = mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', seam.outputs[0], 1.0)); weld = rng(N, L, sa, .10, .05, 0, 1)
    dark = mth(N, L, 'MAXIMUM', rng(N, L, blot, .56, .68, 0, .62), mth(N, L, 'MAXIMUM', rng(N, L, rub, .56, .70, 0, .70), mth(N, L, 'MULTIPLY', weld, .9))); k = mix(N, L, dark, k, lin("#2b2926"))
    L.new(k, b.inputs["Base Color"]); L.new(rng(N, L, dark, 0, 1, 1, .55), b.inputs["Metallic"])
    r_ = mth(N, L, 'ADD', rng(N, L, track, 0, 1, .46, .30), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', dark, .22), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', ring, .5), .16))); L.new(r_, b.inputs["Roughness"])
    bump(N, L, b, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', ring, .4), mth(N, L, 'MULTIPLY', weld, .8)), .00006, .6); return m
def rail_mat():
    """Powder-coated steel, rubbed to bare metal along the upper edges and in long streaks where cartons and trolleys touched it."""
    m, N, L, b = new_mat("rail"); P = obj_co(N); s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); big = noise(N, L, P, 5.0, 3.0, .6); mid = noise(N, L, P, 70.0, 4.0, .65); st = noise(N, L, stretch(N, L, P, (90, 5, 90)), 1.0, 4.0, .65)
    k = mix(N, L, rng(N, L, big, .35, .7, 0, 1), lin("#26343a"), lin("#1c282d")); up = up_z(N, L); k = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, up, .5, .95, 0, .34), rng(N, L, mid, .35, .65, .2, 1)), k, lin("#7e776b"))
    w = mth(N, L, 'ADD', mth(N, L, 'ADD', st, mth(N, L, 'MULTIPLY', mid, .35)), mth(N, L, 'MULTIPLY', attr(N, "worn"), .30)); c0, c1 = rng(N, L, w, .855, .875, 0, 1), rng(N, L, w, .885, .905, 0, 1)
    k = mix(N, L, c0, k, lin("#4a4a48")); k = mix(N, L, c1, k, lin("#8b8983")); L.new(k, b.inputs["Base Color"]); L.new(mth(N, L, 'MULTIPLY', c1, .9), b.inputs["Metallic"]); L.new(rng(N, L, mid, .3, .7, .36, .50), b.inputs["Roughness"])
    bump(N, L, b, mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', noise(N, L, P, 500.0, 2.0), .35), c0), .00012, .7); return m
def concrete(name, a, b_, r0, r1):
    m, N, L, b = new_mat(name); P = obj_co(N); n = noise(N, L, P, .9, 5.0, .65); f = noise(N, L, P, 9.0, 4.0, .6); L.new(mix(N, L, rng(N, L, n, .35, .7, 0, 1), lin(a), lin(b_)), b.inputs["Base Color"]); b.inputs["Specular IOR Level"].default_value = .28; L.new(rng(N, L, mth(N, L, 'ADD', n, mth(N, L, 'MULTIPLY', f, .4)), .5, .9, r0, r1), b.inputs["Roughness"]); return m
def amber_glass():
    """Moulded amber glass: clear body, no caustics needed, the element inside is seen through it."""
    m, N, L, b = new_mat("amber_glass"); b.inputs["Base Color"].default_value = (1.0, .52, .05, 1); b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["Roughness"].default_value = .10; b.inputs["IOR"].default_value = 1.40; b.inputs["Emission Color"].default_value = (1.0, .47, .03, 1); m.cycles.emission_sampling = 'NONE'; return m
def dusk_mat():
    """The evening beyond the dock door: a low warm sky, darker upwards, seen only as a blur."""
    m, N, L, b = new_mat("dusk"); N.remove(b); e = N.new("ShaderNodeEmission"); s = N.new("ShaderNodeSeparateXYZ"); L.new(obj_co(N), s.inputs[0]); cr = N.new("ShaderNodeValToRGB"); el = cr.color_ramp.elements; el[0].position = 0; el[0].color = (.34, .17, .075, 1); el[1].position = 1; el[1].color = (.050, .070, .092, 1); q = el.new(.38); q.color = (.17, .135, .105, 1)
    L.new(rng(N, L, s.outputs[2], -.75, 9.0, 0, 1), cr.inputs[0]); L.new(cr.outputs[0], e.inputs[0]); e.inputs[1].default_value = DUSK_E; m.cycles.emission_sampling = 'FRONT'; L.new(e.outputs[0], N["Material Output"].inputs[0]); return m
DUSK_E = 1.3

# ── drawn textures ───────────────────────────────────────────────────────────
def fibres(w, h, n, r, lmin, lmax, lo, hi):
    im = Image.new("L", (w, h), 128); d = ImageDraw.Draw(im); x, y, a = r.uniform(0, w, n), r.uniform(0, h, n), r.normal(PI / 2, .9, n); ln, cv, g = r.uniform(lmin, lmax, n), r.normal(0, .5, n), r.uniform(lo, hi, n)
    for i in range(n):
        ca, sa = math.cos(a[i]), math.sin(a[i]); cb, sb = math.cos(a[i] + cv[i]), math.sin(a[i] + cv[i]); q = ln[i] / 2; d.line([(x[i], y[i]), (x[i] + ca * q, y[i] + sa * q), (x[i] + ca * q + cb * q, y[i] + sa * q + sb * q)], fill=int(g[i]), width=1)
    return np.asarray(im.filter(ImageFilter.GaussianBlur(.6)), np.float32) / 255
def clouds(w, h, cell, r):
    s = r.rand(int(h / cell) + 4, int(w / cell) + 4).astype(np.float32); im = Image.fromarray((s * 255).astype(np.uint8)).resize((w + int(3 * cell), h + int(3 * cell)), Image.BICUBIC); return np.asarray(im, np.float32)[:h, :w] / 255
FLUTE, KT = 7.9, 474.0                                               # flute pitch and texture tile (60 flutes), mm
def kraft_tex():
    cp, hp = os.path.join(TEX, "kraft_col.png"), os.path.join(TEX, "kraft_hgt.png")
    if os.path.exists(cp) and os.path.exists(hp): return cp, hp
    ppm = 6; w = h = int(KT * ppm); r = np.random.RandomState(5); ar = KT * KT; fl = fibres(w, h, int(ar * 1.5), r, 1.2 * ppm, 4.5 * ppm, 96, 164); fd = fibres(w, h, int(ar * .07), r, .8 * ppm, 3.2 * ppm, 40, 90)
    big, mid = clouds(w, h, 34 * ppm, r), clouds(w, h, 2.6 * ppm, r); fine = r.normal(0, 1, (h, w)).astype(np.float32); x = np.arange(w) / ppm; wb = (.5 + .5 * np.cos(2 * PI * x / FLUTE))[None, :] * (.45 + .9 * clouds(w, h, 22 * ppm, r))
    lum = (1 + .75 * (fl - .502) + .5 * np.minimum(0, fd - .49) + .14 * (big - .5) + .12 * (mid - .5) + .012 * fine) * (1 - .055 * wb); hgt = .5 + .5 * (fl - .502) + .12 * (mid - .5) + .36 * wb - .18
    base = (156, 127, 95); col = np.stack([base[k] / 255 * lum ** e for k, e in enumerate((.92, 1.0, 1.12))], -1)
    Image.fromarray(np.clip(col * 255, 0, 255).astype(np.uint8)).save(cp); Image.fromarray(np.clip(hgt * 255, 0, 255).astype(np.uint8)).save(hp); return cp, hp
def row(d, r, x, y, x1, xh, col, S):
    """One line of marks: upright strokes of one weight and one pitch on a straight baseline, a few taller, a dot now and then. Nothing to read."""
    p = xh * .84; w = max(1, int(xh * .15 * S))
    while x < x1:
        for _ in range(r.choice([2, 3, 4, 5, 6, 7])):
            if x >= x1: return
            t = r.random(); top = y - xh * (1.45 if t < .28 else 1.0)
            if t > .92: d.rectangle([x * S, (y - xh * .16) * S, x * S + w, y * S], fill=col)
            else: d.rectangle([x * S, top * S, x * S + w, y * S], fill=col)
            x += p
        x += p
def label_tex(name, seed, w, h, tone):
    """One even matt tone; the only wear is a few hairline scuffs and a slightly rubbed edge."""
    S = 8; r = random.Random(seed); im = Image.new("RGBA", (w * S, h * S), (*tone, 255)); d = ImageDraw.Draw(im); K, G = (46, 44, 43, 255), (82, 78, 73, 255); R = lambda a, b, c, e, f: d.rectangle([a * S, b * S, c * S, e * S], fill=f)
    R(4, 4, w - 4, 4.5, K); R(4, h - 4.5, w - 4, h - 4, K); R(4, 4, 4.5, h - 4, K); R(w - 4.5, 4, w - 4, h - 4, K)
    row(d, r, 8, 12, w * .52, 3.0, G, S); row(d, r, 8, 18, w * .46, 3.0, G, S); R(w * .60, 4, w * .604, 24, K); row(d, r, w * .64, 14, w - 10, 5.0, K, S); R(4, 24, w - 4, 24.5, K)
    for i in range(3): row(d, r, 8, 34 + i * 8.0, w * (.86 - .16 * i), 4.6, K, S)
    R(4, 56, w - 4, 56.5, K); R(8, 61, 8 + 17, h - 8, K); row(d, r, 12, h - 16, 22, 3, (*tone, 255), S)
    for i in range(int((h - 66) / 6)): row(d, r, 31, 65 + i * 6.0, w - 9 - 9 * (i % 3), 3.0, G, S)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(.8)), np.float32).copy(); q = np.random.RandomState(seed); sf = Image.new("L", im.size, 0); ds = ImageDraw.Draw(sf)
    for _ in range(5): x, y, n, g = q.uniform(8, w - 34), q.uniform(8, h - 8), q.uniform(12, 30), q.uniform(-.25, .25); ds.line([(x * S, y * S), ((x + n) * S, (y + n * g) * S)], fill=int(q.uniform(70, 130)), width=2)
    ds.rectangle([0, 0, w * S - 1, h * S - 1], outline=90, width=5); sf = np.asarray(sf.filter(ImageFilter.GaussianBlur(1.0)), np.float32)[..., None] / 255; a[..., :3] += (np.array(tone) * 1.25 - a[..., :3]) * sf
    a[..., :3] += (a[..., :1] < 110) * q.normal(0, 3, a.shape[:2])[..., None]; p = os.path.join(TEX, name + ".png"); Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(p); return p
def ink_tex(name, seed, w, h, arrows):
    """Flexo print straight on the board: two up-arrows over a bar, or rows of marks; the ink is thin and skips the hollows between flutes."""
    S = 6; r = random.Random(seed); im = Image.new("L", (w * S, h * S), 0); d = ImageDraw.Draw(im)
    if arrows:
        for x in (w * .30, w * .70):
            q = w * .15; d.polygon([((x) * S, h * .06 * S), ((x + q) * S, h * .40 * S), ((x + q * .42) * S, h * .40 * S), ((x + q * .42) * S, h * .80 * S), ((x - q * .42) * S, h * .80 * S), ((x - q * .42) * S, h * .40 * S), ((x - q) * S, h * .40 * S)], fill=255)
        d.rectangle([w * .10 * S, h * .87 * S, w * .90 * S, h * .95 * S], fill=255)
    else:
        row(d, r, 3, h * .36, w - 4, h * .22, 255, S); row(d, r, 3, h * .66, w * .72, h * .13, 255, S); row(d, r, 3, h * .90, w * .58, h * .13, 255, S)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255; q = np.random.RandomState(seed); x = np.arange(w * S) / S; a = a * (.80 - .22 * (.5 + .5 * np.cos(2 * PI * x / FLUTE))[None, :] - .5 * np.clip(clouds(w * S, h * S, 26, q) - .55, 0, 1) + .05 * q.normal(0, 1, a.shape))
    out = np.zeros((h * S, w * S, 4), np.uint8); out[..., :3] = (34, 30, 29); out[..., 3] = np.clip(a * 255, 0, 255); p = os.path.join(TEX, name + ".png"); Image.fromarray(out).save(p); return p
KP = kraft_tex()
# ── the cartons, in their own millimetres: x across, y along (front end at -L/2), z up from the rollers ───────────────────────────────
TB, LT = 4.4, .45                                                    # board and liner thickness
KIND = [
    dict(name="A", L=430.0, W=330.0, H=246.0, fol=True, tint=(1.0, .97, .93), dirt=.45, straps=[], bul=(3.2, 2.4), tape=(-14.0, 50.0, 78.0),
         corners=[((1, -1, 1), 46, (-8, 10, -13)), ((-1, -1, 1), 30, (4, 4, -7)), ((1, -1, 0), 34, (-5, 7, 5)), ((1, 1, 1), 40, (-6, -5, -9))],
         knocks=[((62.0, -215.0, 246.0), 26, (0, 2.5, -4.5)), ((165.0, 40.0, 246.0), 34, (-4.5, 0, -5.0)), ((165.0, -215.0, 118.0), 24, (-3.5, 4.5, 0))],
         dents=[("+x", -60.0, 120.0, 62, 38, 9.0, .7), ("+x", 110.0, 70.0, 40, 48, 7.0, 2.0), ("-y", 88.0, 58.0, 44, 30, 1.2, .3)]),
    dict(name="B", L=390.0, W=350.0, H=214.0, fol=False, tint=(.90, .86, .80), dirt=.62, straps=[-92.0, 96.0], bul=(4.2, 3.4), tape=(3.0, 50.0, 62.0),
         corners=[((1, -1, 1), 34, (-6, 7, -9)), ((-1, -1, 1), 44, (8, 9, -12)), ((1, -1, 0), 30, (-4, 5, 5))],
         knocks=[((175.0, 10.0, 214.0), 28, (-3.5, 0, -4.0)), ((-60.0, -195.0, 214.0), 24, (0, 3.0, -4.0))],
         dents=[("+x", 0.0, 90.0, 50, 44, 8.0, 1.2), ("-y", -70.0, 90.0, 60, 40, 1.8, 2.4)]),
    dict(name="C", L=440.0, W=310.0, H=268.0, fol=True, tint=(1.05, .99, .90), dirt=.40, straps=[150.0], bul=(3.0, 2.6), tape=(8.0, 50.0, 92.0),
         corners=[((1, -1, 1), 38, (-9, 6, -10)), ((-1, -1, 1), 36, (5, 6, -9)), ((-1, -1, 0), 30, (5, 5, 4)), ((1, -1, 0), 42, (-7, 7, 6))],
         knocks=[((-80.0, -220.0, 268.0), 30, (0, 3.0, -5.0)), ((155.0, -90.0, 268.0), 26, (-3.5, 0, -4.0)), ((155.0, -220.0, 160.0), 28, (-4.0, 4.0, 0))],
         dents=[("+x", 30.0, 90.0, 70, 40, 9.0, .2), ("-y", 60.0, 165.0, 40, 44, 1.5, 1.7)])]
def deform(P, K):
    """Everything on a carton goes through here, so tape, straps and labels follow its bulges, dents and crushed corners."""
    P = np.asarray(P, float); Q = P.copy(); hw, hl, h = K["W"] / 2, K["L"] / 2, K["H"]; x, y, z = P.T
    nx = np.clip(1 - (hw - np.abs(x)) / 30, 0, 1); ny = np.clip(1 - (hl - np.abs(y)) / 30, 0, 1); nx, ny = nx * nx * (3 - 2 * nx), ny * ny * (3 - 2 * ny); cz = np.sin(PI * np.clip(z / h, 0, 1)); cy = np.cos(PI * np.clip(y / K["L"], -.5, .5)); cx = np.cos(PI * np.clip(x / K["W"], -.5, .5))
    Q[:, 0] += np.sign(x) * nx * cz * cy * (K["bul"][0] + .9 * np.sin(y / 37 + 1) * np.sin(z / 41)); Q[:, 1] += np.sign(y) * ny * cz * cx * (K["bul"][1] + .8 * np.sin(x / 33 + 2) * np.sin(z / 38 + 1))
    for face, a, b, ra, rb, dep, an in K["dents"]:
        if face == "+x": u, v, near, ax, sg = y - a, z - b, np.clip(1 - np.abs(hw - x) / 12, 0, 1), 0, -1
        else: u, v, near, ax, sg = x - a, z - b, np.clip(1 - np.abs(-hl - y) / 12, 0, 1), 1, 1
        r = np.sqrt((u / ra) ** 2 + (v / rb) ** 2); f = np.where(r < 1, (1 - np.minimum(r, 1) ** 2) ** 2, 0); t = (u * math.cos(an) + v * math.sin(an)) / (.62 * min(ra, rb)); Q[:, ax] += sg * near * dep * f * (.80 + .34 * np.abs(np.sin(t * PI / 2 + .4)))
    for (sx, sy, sz), R, mv in K["corners"]:
        q = P - np.array([sx * hw, sy * hl, h * sz]); r = np.linalg.norm(q, axis=1) / R; f = .72 * (1 - np.minimum(r, 1)) ** 1.35; fold = np.abs(((r * 2.6 + .25 * np.sin(3 * np.arctan2(q[:, 2], q[:, 0] + q[:, 1] + 1e-6))) % 1) * 2 - 1) - .5
        Q += np.array(mv) * f[:, None] + (np.array([-.5 * sx, -.6 * sy, .4]) * (2.6 * f * np.minimum(1, 3 * r) * fold)[:, None])
    for c, R, mv in K["knocks"]:
        r = np.linalg.norm(P - np.array(c), axis=1) / R; f = .85 * (1 - np.minimum(r, 1)) ** 1.3; Q += np.array(mv) * (f * (1 + .3 * np.abs(np.sin(6 * r))))[:, None]
    for ys in K["straps"]:                                           # a tight strap bites into the folds
        fy = np.exp(-((y - ys) / 15) ** 2); e = np.exp(-(np.hypot(hw - np.abs(x), np.minimum(h - z, 9e9)) / 17) ** 2) + np.exp(-(np.hypot(hw - np.abs(x), z) / 17) ** 2) * .5; Q[:, 0] -= np.sign(x) * 2.6 * fy * e; Q[:, 2] -= 2.8 * fy * e * (z > h / 2)
    return Q
def edge_of(P, K):
    """1 on a fold of the carton, falling to 0 within about 15 mm."""
    x, y, z = np.asarray(P, float).T; d = np.sort(np.stack([K["W"] / 2 - np.abs(x), K["L"] / 2 - np.abs(y), K["H"] - z, z]), axis=0)[1]; return np.exp(-np.maximum(d, 0) / 6.0)
class Skin:
    """Collects grids of points into one mesh with UVs (metres) and the 'edge' and 'air' attributes."""
    def __init__(s, K): s.K, s.v, s.f, s.uv, s.m, s.e, s.a, s.n = K, [], [], [], [], [], [], 0
    def grid(s, P, UV, mat, flip=False, air=None, edge=None):
        """P: (rows, columns, 3) undeformed."""
        nv, nu = P.shape[:2]; p = P.reshape(-1, 3); i = np.arange((nv - 1) * (nu - 1)); a = (i // (nu - 1)) * nu + i % (nu - 1) + s.n; q = np.stack([a, a + 1, a + nu + 1, a + nu], 1); s.f.append(q[:, ::-1] if flip else q)
        s.v.append(deform(p, s.K)); s.uv.append(np.asarray(UV, float).reshape(-1, 2)); s.m.append(np.full(len(q), mat)); s.e.append(edge_of(p, s.K) if edge is None else np.full(len(p), edge)); s.a.append(np.zeros(len(p)) if air is None else np.asarray(air).reshape(-1)); s.n += len(p)
    def mesh(s, name, mats):
        me = bpy.data.meshes.new(name); V, F = np.concatenate(s.v) * MM, np.concatenate(s.f); me.from_pydata(V.tolist(), [], F.tolist()); me.polygons.foreach_set("use_smooth", [True] * len(F)); uv = np.concatenate(s.uv); l = me.uv_layers.new(name="UVMap"); l.data.foreach_set("uv", uv[F.reshape(-1)].reshape(-1).astype(np.float32))
        for nm, q in (("edge", s.e), ("air", s.a)): at = me.attributes.new(nm, 'FLOAT', 'POINT'); at.data.foreach_set("value", np.concatenate(q).astype(np.float32))
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set("material_index", np.concatenate(s.m).astype(np.int32)); me.update(); print("carton %-10s %7d faces" % (name, len(F))); return me
KRAFT_, EDGE_, WEB_, TAPE_, STRAP_, SEAL_, LAB_, INK_, INK2_, LAB2_ = range(10)
def wander(x, seed, per):                                            # smooth random line, one knot every 'per' mm
    q = np.random.RandomState(seed).normal(0, 1, 4000); a = (x + 1000) / per; i = np.floor(a).astype(int); t = a - i; t = t * t * (3 - 2 * t); return q[i % 4000] * (1 - t) + q[(i + 1) % 4000] * t
def carton(K, seed):
    S = Skin(K); hw, hl, h, r = K["W"] / 2, K["L"] / 2, K["H"], 3.6; fol = K["fol"]
    # body: once round the outline (from the middle of the back), rows from the bottom fold to the top fold
    segs = [((0, hl), (-(hw - r), hl), (0, 1)), ((-(hw - r), hl - r), 90), ((-hw, hl - r), (-hw, -(hl - r)), (-1, 0)), ((-(hw - r), -(hl - r)), 180), ((-(hw - r), -hl), (hw - r, -hl), (0, -1)), ((hw - r, -(hl - r)), 270), ((hw, -(hl - r)), (hw, hl - r), (1, 0)), ((hw - r, hl - r), 0), ((hw - r, hl), (0, hl), (0, 1))]
    X, Nn = [], []
    for sg in segs:
        if len(sg) == 3:
            a, b, n = np.array(sg[0], float), np.array(sg[1], float), sg[2]; k = max(2, int(np.linalg.norm(b - a) / 3.0))
            for i in range(k): X.append(a + (b - a) * i / k); Nn.append(n)
        else:
            for i in range(6): t = math.radians(sg[1] + 90 * i / 6); X.append(np.array(sg[0]) + r * np.array((math.cos(t), math.sin(t)))); Nn.append((math.cos(t), math.sin(t)))
    X.append(np.array(segs[-1][1], float)); Nn.append((0, 1)); X, Nn = np.array(X), np.array(Nn, float); s_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(X, axis=0), axis=1))]
    zt = np.full(len(X), h - TB - .3) if fol else np.where(np.abs(Nn[:, 0]) > .8, h, h - TB - .3)
    prof = [(r - r * math.sin(t), r - r * math.cos(t)) for t in np.linspace(PI / 2, 0, 5)]
    P = []; UV = []
    for zz, ins in prof: P.append(np.c_[X - Nn * ins, np.full(len(X), zz)]); UV.append(np.c_[s_ / KT, np.full(len(X), zz / KT)])
    nz = int(h / 3.0)
    for i in range(1, nz + 1): z = r + (zt - 2 * r) * i / nz; P.append(np.c_[X, z]); UV.append(np.c_[s_ / KT, z / KT])
    for t in np.linspace(0, PI / 2, 6)[1:]: P.append(np.c_[X - Nn * (r * (1 - math.cos(t))), zt - r + r * math.sin(t)]); UV.append(np.c_[s_ / KT, (zt + r * (t - 1)) / KT])
    P.append(np.c_[X - Nn * 14, zt]); UV.append(np.c_[s_ / KT, (zt + 14) / KT]); S.grid(np.array(P), np.array(UV), KRAFT_)
    # the flap(s) on top
    tx, tw, tl = K["tape"]
    def gap(x, y): return (.4 + 2.8 * np.clip((np.abs(x - tx) - tw / 2) / 120, 0, 1) ** 1.3 * np.clip(.5 - y / K["L"], 0, 1) ** 1.6 + .3 * np.sin(x / 19)) if fol else 0 * x
    def topz(x, y): return h - TB + gap(x, y) + TB * (1 - (.16 * np.exp(-((x - 60) / 9) ** 2) + .10 * np.exp(-((x + 70) / 12) ** 2)) * np.exp(-(y + hl) / 14))
    fy = 1.8; yf = lambda x, k: -hl + fy + .18 * wander(x, seed + k, .8) + .22 * wander(x, seed + 4, 5)
    def top(x0, x1, k):
        xs = np.linspace(x0, x1, 160); v = np.linspace(0, 1, 60) ** 1.8; xx = np.tile(xs, (60, 1)); y = yf(xs, 1)[None] * (1 - v[:, None]) + (hl - 2) * v[:, None]; S.grid(np.dstack([xx, y, topz(xx, y)]), np.dstack([(xx + 300) / KT, (y + 300) / KT]), KRAFT_)
        xs = np.linspace(x0, x1, int((x1 - x0) * 3.2)); ya, yb = yf(xs, 1), yf(xs, 2); zc = topz(xs, ya); q = lambda y, z: np.c_[xs, y, z]; u = np.c_[xs / KT, xs * 0]
        thick = zc - (h - TB + gap(xs, ya)); zb = zc - thick
        for hi, yy in ((zc, ya), (zb + LT, yb)): S.grid(np.array([q(yy, hi - LT), q(yy, hi)]), np.array([u, u]), EDGE_, edge=0)          # cut ends of the two liners
        S.grid(np.array([q(ya + 14, zc - LT), q(ya, zc - LT)]), np.array([u, u]), EDGE_, edge=0); S.grid(np.array([q(yb, zb + LT), q(yb + 14, zb + LT)]), np.array([u, u]), EDGE_, edge=0); S.grid(np.array([q(yb + 14, zb), q(yb + 14, zc)]), np.array([u, u]), WEB_, edge=0)
        if fol:                                                      # the medium: a sine web, its cut end facing the lens
            sn = np.sin(2 * PI * xs / FLUTE + .25 * wander(xs, seed + 6, 14)); sn = np.sign(sn) * np.abs(sn) ** .82; mid = (zc + zb) / 2 + sn * (thick / 2 - LT - .16); ym = yf(xs, 3) + .15; t = .19
            S.grid(np.array([q(ym + 13, mid - t), q(ym, mid - t), q(ym, mid + t), q(ym + 13, mid + t)]), np.array([u] * 4), EDGE_, edge=0)
        else: S.grid(np.array([q(ya + .9, zb + LT), q(ya + .9, zc - LT)]), np.array([u, u]), WEB_, edge=0)
    if fol: top(-hw + .7, hw - .7, 0)
    else: top(-hw + r, -1.6, 0); top(1.6, hw - r, 1)
    if fol:                                                          # the flap's side ends: liner, hollow, liner
        for sx in (-1, 1):
            ys = np.linspace(-hl + fy, hl - 2, 220); xo = sx * (hw - .7 + .12 * wander(ys, seed + 9, 1.2)); zc = topz(sx * hw + 0 * ys, ys); q = lambda dx, z: np.c_[xo - sx * dx, ys, z]; u = np.c_[ys / KT, ys * 0]
            for a in ((q(0, zc), q(0, zc - LT)), (q(0, zc - LT), q(1.4, zc - LT)), (q(1.4, zc - TB + LT), q(0, zc - TB + LT)), (q(0, zc - TB + LT), q(0, zc - TB))): S.grid(np.array(a), np.array([u, u]), EDGE_, edge=0)
            S.grid(np.array([q(1.4, zc - LT), q(1.4, zc - TB + LT)]), np.array([u, u]), WEB_, edge=0)
    # tape: along the top, over the cut edge, down the front; torn on a serrated blade, its end lifting at one corner
    nu, us = 66, np.linspace(0, 1, 66); xs = tx - tw / 2 + tw * us; path = [(hl - 5, 'top'), (-hl + 40, 'top'), (-hl + fy + 1.6, 'top')]; rowsP, rowsU, air = [], [], []; t = 0.0
    for y in np.r_[np.linspace(hl - 5, -hl + 40, 50), np.linspace(-hl + 37, -hl + 3.6, 14)]: z = topz(xs, y + 0 * xs) + .22 - (0 if fol else .7 * np.exp(-(xs / 2.2) ** 2)); rowsP.append(np.c_[xs, y + 0 * xs, z]); rowsU.append(hl - y)
    base = hl * 2 - 3; ztop = topz(xs, -hl + 0 * xs)
    for y, dz in ((-hl + 1.7, -.1), (-hl + .8, -.8), (-hl + .15, -2.0), (-hl - .15, -3.8), (-hl - .22, -6.0)): rowsP.append(np.c_[xs, y + 0 * xs, ztop + dz]); rowsU.append(base - dz)
    rag = 2.6 * us + 1.2 * np.abs(((us * tw / 3.2) % 1) * 2 - 1) + .3 * wander(xs, seed + 12, 1.0)
    for v in np.linspace(0, 1, 46)[1:]:
        z = (h - TB - 3.4) * (1 - v) + (h - tl + rag) * v; bub = 0 * xs; q = np.clip((v - .80) / .20, 0, 1); cn = np.clip((us - .45) / .55, 0, 1) if seed % 2 else np.clip((.5 - us) / .5, 0, 1)
        lift = 5.0 * q ** 2 * cn ** 1.5 + .5 * q * q; rowsP.append(np.c_[xs, -hl - .22 - bub - lift, z + .25 * lift]); rowsU.append(base + h - z.mean()); air.append(np.clip(bub * 3.0 + lift * .8, 0, 1))
    rowsP = np.array(rowsP); aa = np.zeros(rowsP.shape[:2]); aa[-len(air):] = air; S.grid(rowsP, np.dstack([np.tile(us * tw, (len(rowsP), 1)) / 100, np.tile(np.array(rowsU)[:, None], (1, nu)) / 100]), TAPE_, air=aa)
    # straps round the girth, each with a crimped steel seal on the near side
    for ys in K["straps"]:
        o, rc = .5, 4.0; pts = []
        for cx, cz, a0 in ((hw - rc, h - rc, 0), (-(hw - rc), h - rc, 90), (-(hw - rc), rc, 180), (hw - rc, rc, 270)):
            for i in range(9): a = math.radians(a0 + 90 * i / 8); pts.append((cx + (rc + o) * math.cos(a), cz + (rc + o) * math.sin(a), math.cos(a), math.sin(a)))
        pts.append(pts[0]); pts = np.array(pts); fine_ = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            k = max(1, int(np.hypot(*(b - a)[:2]) / 5)); fine_ += [a + (b - a) * i / k for i in range(1, k + 1)]
        q = np.array(fine_); hwid = 7.8; sec = [(-hwid, -.4), (-hwid, .35), (-hwid + .4, .75), (hwid - .4, .75), (hwid, .35), (hwid, -.4)]; S.grid(np.array([np.c_[q[:, 0] + q[:, 2] * d, np.full(len(q), ys + w), np.maximum(q[:, 1] + q[:, 3] * d, .05)] for w, d in sec]), np.zeros((6, len(q), 2)), STRAP_)
        zs = np.linspace(h * .56 - 17, h * .56 + 17, 40); crimp = .5 * (np.exp(-((zs - h * .56 - 7) / 1.3) ** 2) + np.exp(-((zs - h * .56 + 7) / 1.3) ** 2)); sec = [(-9.4, .2), (-9.4, 1.7), (-8.6, 2.1), (8.6, 2.1), (9.4, 1.7), (9.4, .2)]
        S.grid(np.array([np.c_[hw + o + d - crimp * (d > 1), np.full(40, ys + w * 1.0) - np.sign(w) * crimp * 1.6, zs] for w, d in sec]), np.zeros((6, 40, 2)), SEAL_)
    def decal(face, a, b, w, hh, rot, off, mat, curl=0.0):
        uu, vv = np.meshgrid(np.linspace(0, 1, 60), np.linspace(0, 1, 44)); c, s = math.cos(rot), math.sin(rot); p = (uu - .5) * w; q = (vv - .5) * hh; A_, B_ = a + p * c - q * s, b + p * s + q * c; k = np.clip((uu + vv - 1.72) / .28, 0, 1); o = off + curl * k * k
        S.grid(np.dstack([A_, -hl - o, B_]) if face == "-y" else np.dstack([hw + o, A_, B_]), np.dstack([uu, vv]), mat, edge=0)
    for d in K["decals"]: decal(*d)
    return S
KIND[0]["decals"] = [("-y", 82.0, 128.0, 104, 92, -.028, .25, LAB_, 0.0), ("+x", 108.0, 170.0, 62, 58, .0, .08, INK_)]
KIND[1]["decals"] = [("-y", -98.0, 78.0, 104, 60, .0, .08, INK2_), ("+x", 0.0, 150.0, 120, 62, .0, .08, INK2_), ("-y", 104.0, 92.0, 62, 58, .0, .08, INK_)]
KIND[2]["decals"] = [("+x", -92.0, 150.0, 120, 92, .035, .25, LAB2_, 0.0), ("-y", 88.0, 80.0, 62, 58, .0, .08, INK_), ("-y", -88.0, 128.0, 80, 46, .0, .08, INK2_)]
RX = lambda d: Matrix.Rotation(math.radians(d), 4, 'X')
RY = lambda d: Matrix.Rotation(math.radians(d), 4, 'Y')
RZ = lambda d: Matrix.Rotation(math.radians(d), 4, 'Z')
TR = lambda x, y, z: Matrix.Translation((x, y, z))
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm = [], [], [], []; s.T = Matrix.Identity(4)
    def add(s, verts, faces, mat, smooth=False):
        n = len(s.v); s.v += [tuple(s.T @ Vector(p)) for p in verts]
        for i, f in enumerate(faces): s.f.append(tuple(k + n for k in f)); s.m.append(mat[i] if isinstance(mat, list) else mat); s.sm.append(smooth)
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.6):
        s.prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, mat, c)
    def prism(s, out, a0, a1, mat, c=0.5):
        """A closed outline (x, y) pushed along z, with chamfered rims."""
        n = len(out); ar = sum(out[i][0] * out[(i + 1) % n][1] - out[(i + 1) % n][0] * out[i][1] for i in range(n)); P = [Vector(p) for p in (out if ar > 0 else out[::-1])]; ins = []
        for i in range(n):
            a = (P[i] - P[i - 1]).normalized(); b = (P[(i + 1) % n] - P[i]).normalized(); na, nb = Vector((-a.y, a.x)), Vector((-b.y, b.x)); m = na + nb
            m = m.normalized() if m.length > 1e-6 else na; ins.append(P[i] + m * (c / max(0.5, m.dot(na))))
        R = [(ins, a0), (P, a0 + c), (P, a1 - c), (ins, a1)]; vs = [(p.x, p.y, a) for ring, a in R for p in ring]
        fs = [(l * n + k, l * n + (k + 1) % n, (l + 1) * n + (k + 1) % n, (l + 1) * n + k) for l in range(3) for k in range(n)] + [tuple(range(n)), tuple(range(3 * n, 4 * n))]; s.add(vs, fs, mat)
    def lathe(s, prof, mat, seg=48, smooth=True, cap=True):
        """Turned part about z: prof = [(z, r)]. Flat-shaded rings where two neighbours meet sharply are avoided by doubling the corner."""
        P = []
        for i, p in enumerate(prof):
            P.append(p)
            if smooth and 0 < i < len(prof) - 1:
                a, b = Vector(p) - Vector(prof[i - 1]), Vector(prof[i + 1]) - Vector(p)
                if a.length > 1e-6 and b.length > 1e-6 and a.angle(b) > .6: P.append(None); P.append(p)
        run_, runs = [], []
        for p in P + [None]:
            if p is None:
                if len(run_) > 1: runs.append(run_)
                run_ = []
            else: run_.append(p)
        for q in runs:
            vs = [(r * math.cos(2 * PI * k / seg), r * math.sin(2 * PI * k / seg), z) for z, r in q for k in range(seg)]
            s.add(vs, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(q) - 1) for k in range(seg)], mat, smooth)
        if cap:
            for z, r in (prof[0], prof[-1]): s.add([(r * math.cos(2 * PI * k / seg), r * math.sin(2 * PI * k / seg), z) for k in range(seg)], [tuple(range(seg))], mat)
    def tube(s, pts, r, mat, seg=32, step=12.0):
        P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
        for i in range(1, len(P) - 2):
            a, b, c, d = P[i - 1:i + 3]; n = max(3, int((c - b).length / step))
            for k in range(n): t = k / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
        s.sweep(C + [P[-2]], r, mat, seg)
    def sweep(s, C, r, mat, seg=32):
        vs, nr = [], None
        for i, p in enumerate(C):
            t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr)
            for k in range(seg): a = 2 * PI * k / seg; vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * r)
        s.add(vs, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(C) - 1) for k in range(seg)], mat, True)
        for q in (vs[:seg], vs[-seg:]): s.add(q, [tuple(range(seg))], mat)
    def elbow(s, corner, d0, d1, R, r, mat, seg=40):
        """A quarter bend that joins a pipe arriving along d0 with one leaving along d1."""
        c, d0, d1 = Vector(corner), Vector(d0), Vector(d1); o = c - d0 * R + d1 * R; s.sweep([o - d1 * R * math.cos(a) + d0 * R * math.sin(a) for a in (PI / 2 * i / 16 for i in range(17))], r, mat, seg)
    def nut(s, af, h, mat, washer=None):
        """Hexagon nut with the turned chamfer that cuts its corners, on a washer; sits on z = 0, axis z."""
        z0 = 0.0
        if washer: s.lathe([(0, washer - .4), (.4, washer), (2.6, washer), (3.0, washer - .5), (3.0, 1)], mat, 32); z0 = 3.0
        R, n = af / 2 / math.cos(PI / 6), 48; vs = []
        for lv in range(4):
            for k in range(n):
                a = 2 * PI * k / n; rh = af / 2 / math.cos((a + PI / 6) % (PI / 3) - PI / 6); cut = (rh - af / 2) * .62
                r = rh if lv in (1, 2) else af / 2 * .97; z = (z0 + (0 if lv == 0 else cut + .3)) if lv < 2 else (z0 + h - (cut + .3 if lv == 2 else 0)); vs.append((r * math.cos(a), r * math.sin(a), z))
        s.add(vs, [(l * n + k, l * n + (k + 1) % n, (l + 1) * n + (k + 1) % n, (l + 1) * n + k) for l in range(3) for k in range(n)] + [tuple(range(3 * n, 4 * n))], mat)
    def stud(s, r, z0, z1, mat, pitch=2.5):
        n = max(1, int((z1 - z0) / pitch)); p = []
        for i in range(n): p += [(z0 + (z1 - z0) * i / n, r * .86), (z0 + (z1 - z0) * (i + .5) / n, r)]
        s.lathe(p + [(z1, r * .82)], mat, 20, True)
    def obj(s, name, M=None, parent=None):
        me = bpy.data.meshes.new(name); me.from_pydata((np.asarray(s.v, np.float64) * MM).tolist(), [], s.f); LATE.append((me, list(s.m))); me.polygons.foreach_set("use_smooth", s.sm); me.update()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); COLL.objects.link(o); o.parent = parent
        if M is not None: o.matrix_world = M
        return o

MF = dict(ROLL=roller_mat, RAIL=rail_mat, CAP=lambda: plain("bearing", "#0d0e0f", .5, spec=.3), STEEL=lambda: metal("steel", "#85837f", "#4a4641", .36), ZINC=lambda: metal("zinc", "#7d8083", "#4d4b47", .42, 160.0, .7), HOLE=lambda: plain("hole", "#040404", .8),
    SBODY=lambda: paint("sensor", "#1d2123", "#16191b", .42, .25, .0, 30.0, .00004), CABLE=lambda: plain("cable", "#0c0d0e", .45), SMARK=lambda: plain("sensor_marks", "#6f6e69", .6), BRASS=lambda: metal("brass", "#c9973f", "#8a6428", .30, 240.0, .35, var=.05), AMBER=amber_glass, CUP=lambda: metal("cup", "#c08a35", "#a87628", .25, 300.0, .3), LBASE=lambda: plain("lamp_base", "#101112", .4),
    FLOOR=lambda: concrete("floor", "#252727", "#191b1c", .42, .62), LINE=lambda: plain("floor_line", "#5d5a50", .6), WALL=lambda: concrete("wall", "#3c4143", "#2d3234", .8, .9), UPR=lambda: paint("upright", "#3b3d3d", "#2d2f30", .5, .2), BEAM=lambda: paint("beam", "#5a3a2c", "#4a3026", .5, .2), WOOD=lambda: paint("pallet_wood", "#6d5840", "#4c3d2c", .85, .1, 0, 9.0, .0003, .15), CART=lambda: paint("far_carton", "#8a6b49", "#6d5236", .85, .1, 0, 2.5, .0003, .15), CART2=lambda: paint("far_carton2", "#6f573d", "#584430", .85, .1, 0, 2.5, .0003, .15), TAPEF=lambda: plain("far_tape", "#4e3823", .4), WRAP=lambda: plain("wrap", "#4a5257", .28), DOOR=lambda: paint("door", "#454c50", "#394045", .5, .1), DUSK=dusk_mat, RUB=lambda: plain("rubber", "#0c0d0e", .6), YARD=lambda: plain("yard", "#14120f", .7))
NAMES = list(MF)
for i_, n_ in enumerate(NAMES): globals()[n_] = i_
LATE = []
# ── cartons ──────────────────────────────────────────────────────────────────
lbl = decal_mat("label", label_tex("label", 7, 104, 92, (150, 146, 136)), .8, .12); lbl2 = decal_mat("label2", label_tex("label2", 8, 120, 92, (92, 89, 82)), .8, .12); inkm, ink2 = decal_mat("ink", ink_tex("ink", 3, 62, 58, True), .75, .15), decal_mat("ink2", ink_tex("ink2", 4, 120, 62, False), .75, .15)
common = [edge_mat("board_edge", KP), edge_mat("board_web", KP, "#4a3826"), tape_mat(), strap_mat(), metal("seal", "#7c7b78", "#3f3c38", .36, 220.0, .6), lbl, inkm, ink2, lbl2]
CARTONS = []; meshes = [carton(K, 11 + 7 * i).mesh("carton_" + K["name"], [kraft_mat("kraft_" + K["name"], K["tint"], K["dirt"], KP)] + common) for i, K in enumerate(KIND)]
for i in range(-5, 15):
    o = bpy.data.objects.new("carton_%02d" % (i + 5), meshes[i % KINDS]); COLL.objects.link(o); CARTONS.append((i, o))

# ── the conveyor ─────────────────────────────────────────────────────────────
Y_NEAR, Y_FAR = -1350.0, 5250.0; XE = 246.0
def roller_mesh():
    k = Kit(); k.T = RY(90)
    k.lathe([(-XE, RR - 4), (-XE, RR - 1.2), (-XE + 1.2, RR)] + [(-150, RR), (0, RR), (150, RR), (XE - 1.2, RR), (XE, RR - 1.2), (XE, RR - 4)], ROLL, 72, cap=False)
    for s in (-1, 1): k.T = RY(90 * s); k.lathe([(XE - 2, RR - 3.6), (XE - 1, RR - 4), (XE - .5, 14), (XE + 1.5, 13), (XE + 1.5, 7), (XE + 1.0, 6.5)], CAP, 40); k.prism([(6.4 * math.cos(PI / 3 * i), 6.4 * math.sin(PI / 3 * i)) for i in range(6)], XE, 264, STEEL, .5)
    o = k.obj("roller"); me = o.data; bpy.data.objects.remove(o); return me
rme = roller_mesh(); ROLLERS = []; q = random.Random(9); n0 = int(Y_NEAR / RP_)
for i in range(n0, int(Y_FAR / RP_) + 1):
    o = bpy.data.objects.new("roller_%03d" % (i - n0), rme); COLL.objects.link(o); o.location = (0, i * RP_ * MM, -RR * MM); ROLLERS.append((o, q.uniform(0, 2 * PI)))
def rail(s):
    """A folded C channel; s = +1 the near side. The upper flange carries the wear."""
    w, lipz = 38.0, 11.0; top = -9.0; out = [(258, top - 3), (258 + 3, top), (258 + w - 2.5, top), (258 + w, top - 2.5), (258 + w, top - lipz), (258 + w - 2.6, top - lipz), (258 + w - 2.6, top - 2.6), (261, top - 2.6), (261, -132), (258 + w, -132), (258 + w, -135), (258, -135)]
    ys = np.arange(Y_NEAR, Y_FAR + 1, 150.0); vs = [(s * x, y, z) for y in ys for x, z in out]; n = len(out); fs = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(ys) - 1) for i in range(n)]; k = Kit(); k.add(vs, fs, RAIL); o = k.obj("rail"); a = o.data.attributes.new("worn", 'FLOAT', 'POINT'); a.data.foreach_set("value", [1.0 if i in (0, 1, 2, 3) else (.35 if i in (4, 5) else 0.0) for y in ys for i in range(n)])
rail(1); rail(-1); k = Kit()
for i in range(n0, int(Y_FAR / RP_) + 1):                            # axle ends through hexagon holes in the web, a clip on each
    for s in (-1, 1): k.T = TR(s * 261, i * RP_, -RR) @ RY(90 * s); k.lathe([(-.2, 11), (1.4, 11), (1.6, 10.5), (1.6, 6)], ZINC, 24); k.prism([(6.4 * math.cos(PI / 3 * j), 6.4 * math.sin(PI / 3 * j)) for j in range(6)], 0, 7, STEEL, .6)
bolt = lambda x, y, z: (setattr(k, "T", TR(x, y, z) @ RZ((x * 7 + y * 3) % 60)), k.nut(13, 6.0, ZINC, washer=12.5), k.lathe([(9, 3.9), (12.4, 3.8), (13, 3.2)], ZINC, 16))
for y in np.arange(Y_NEAR + 60, Y_FAR, 300.0):
    for s in (-1, 1): bolt(s * 279, y, -9)
    for dy in (100, 200): k.T = TR(279, y + dy, -9.0); k.prism([(-4.5 + 4.5 * math.cos(t) * .9, (8 if 0 <= j <= 8 else -8) + 4.5 * math.sin(t)) for j, t in enumerate(np.linspace(0, 2 * PI, 17)[:-1])], -.2, .12, HOLE, .05)
for y in np.arange(-750, Y_FAR, 1500.0):                             # legs, feet and cross members
    for s in (-1, 1): k.T = Matrix.Identity(4); k.box(s * 278 - 20, s * 278 + 20, y - 20, y + 20, -750, -132, RAIL, 2); k.box(s * 278 - 45, s * 278 + 45, y - 45, y + 45, -750, -742, RAIL, 2)
    k.box(-262, 262, y - 15, y + 15, -420, -390, RAIL, 2)
k.T = Matrix.Identity(4)                                             # the far guide bar on its brackets
k.sweep([Vector((-232, y, 78)) for y in (Y_NEAR, 0, 2000, Y_FAR)], 7.5, STEEL, 20)
for y in np.arange(-900, Y_FAR, 600.0): k.box(-262, -256, y - 16, y + 16, -9, 92, ZINC, 1); k.box(-292, -256, y - 16, y + 16, -9, -5, ZINC, .8); k.T = TR(-258, y, 78) @ RY(90); k.lathe([(0, 6), (22, 6)], STEEL, 16); k.T = Matrix.Identity(4)
for a, b in ((Y_FAR - 300, 12500), (-7500, -1500)):                  # closed housings at both ends: cartons begin and end inside them, unseen
    for bx in ((-340, 340, a, a + 8, 1, 420), (-340, 340, b - 8, b, -140, 420), (-340, -332, a, b, 1, 420), (332, 340, a, b, 1, 420), (-340, 340, a, b, 412, 420), (-340, 340, a + 8, b, -200, -192)): k.box(*bx, RUB, 1)
k.obj("frame")

# ── the photo-eye and its lamp (the only gold) ───────────────────────────────
k = Kit(); SX = 279.0; k.T = TR(SX, YS, 0)
k.box(-19, 17, -24, 24, -9, -6, ZINC, .8)                            # bent bracket: a foot on the flange, an upright with two slots
k.box(14, 17, -24, 24, -8, 128, ZINC, .8); k.box(-15, 17, -24, 24, 125, 128, ZINC, .8)
for z in (22, 104): k.box(16.6, 17.25, -3.4, 3.4, z - 9, z + 9, HOLE, .05)
for y in (-15, 15): bolt(SX - 4, YS + y, -6)
k.T = TR(SX, YS, 0); k.box(-13, 13.6, -12, 12, 36, 92, SBODY, 2.2); k.box(-13.8, -12.8, -8, 8, 44, 84, HOLE, .3)
k.lathe([(24, 5.6), (25, 6.2), (34, 6.2), (36, 5.0)], SBODY, 28); k.T = TR(SX, YS - 12.2, 0)
for i in range(5):
    for j in range(3): k.box(-8 + i * 3.1, -7.2 + i * 3.1, -.12, .1, 80 - j * 6.0, 83.2 - j * 6.0 + (1.2 if (i * 3 + j) % 4 == 0 else 0), SMARK, .02)
for z in (28, 98): k.T = TR(SX + 17, YS + (0 if z > 60 else 0), z) @ RY(90); k.nut(10, 5.0, ZINC, washer=9.0)
k.T = TR(0, 0, 0); k.tube([(SX, YS, 26), (SX, YS + 2, 12), (SX + 7, YS + 34, 3), (SX + 24, YS + 70, -14), (SX + 23, YS + 130, -60), (SX - 6, YS + 230, -100), (SX - 10, YS + 420, -112), (SX - 9, YS + 900, -110), (SX - 10, YS + 1500, -114)], 2.9, CABLE, 14, 8.0)
ZL = 128.0; k.T = TR(SX, YS, ZL); k.lathe([(0, 15.5), (.8, 16.5), (9, 16.5), (10, 15.8), (10, 10)], LBASE, 56)
nk = 36; pr = [((15.8 if j % 2 else 15.0) * math.cos(PI * j / nk), (15.8 if j % 2 else 15.0) * math.sin(PI * j / nk)) for j in range(2 * nk)]; k.prism(pr, 10, 17.5, BRASS, .5); k.lathe([(17.5, 14.2), (18.4, 14.6), (20.2, 14.6), (21, 13.9), (21, 11.6)], BRASS, 64, cap=False)
k.lathe([(17.6, 3), (17.8, 6), (20.5, 10.4), (22.0, 11.3)], CUP, 48, cap=False); k.lathe([(17, 2.2), (24, 2.2), (24.6, 1.8)], LBASE, 20)
dome = [(20.6, 12.4), (28, 12.4)] + [(31 + 14.0 * math.sin(t) * .86, 12.4 * math.cos(t)) for t in np.linspace(0, PI / 2 - .04, 14)]; inn = [(z - (0 if i < 2 else 1.7 * i / 15), max(.05, r - 1.7)) for i, (z, r) in enumerate(dome)]
k.lathe(dome[:-1] + [(dome[-1][0], .3)], AMBER, 56); k.lathe(inn[:-1] + [(inn[-1][0], .2)], AMBER, 56); k.obj("sensor")
fil = bpy.data.materials.new("filament"); fil.use_nodes = True; fn, fl_ = fil.node_tree.nodes, fil.node_tree.links; fn.remove(fn["Principled BSDF"]); fe = fn.new("ShaderNodeEmission"); fe.inputs[0].default_value = (1.0, .62, .20, 1); fl_.new(fe.outputs[0], fn["Material Output"].inputs[0]); fil.cycles.emission_sampling = 'NONE'
kf = Kit(); kf.sweep([Vector((SX + 2.6 * math.cos(t), YS + 2.6 * math.sin(t), ZL + 26 + t * .42)) for t in np.linspace(0, 6 * PI, 90)], .85, 0, 10); of = kf.obj("filament"); LATE.pop(); of.data.materials.append(fil)
kf = Kit()
for a in (0, PI): kf.sweep([Vector((SX + 2.6 * math.cos(a), YS + 2.6 * math.sin(a), z)) for z in (ZL + 22, ZL + 26 + (0 if a == 0 else 7.6))], .5, STEEL, 8)
kf.obj("posts")

# ── the warehouse ────────────────────────────────────────────────────────────
FZ = -750.0; k = Kit(); k.box(-16000, 9000, -4000, 26000, FZ - 60, FZ, FLOOR, 1)
for x in (-1500, -3300): k.box(x - 50, x + 50, -3000, 15000, FZ - .5, FZ + .6, LINE, .1)
def pallet(k, x, y, z):                                              # 1200 along x, 1000 along y
    for i in range(7): a = x - 600 + i * 183; k.box(a, a + 100, y - 500, y + 500, z + 122, z + 144, WOOD, 2)
    for yy in (-450, 0, 450):
        k.box(x - 600, x + 600, y + yy - 50, y + yy + 50, z + 100, z + 122, WOOD, 2); k.box(x - 600, x + 600, y + yy - 50, y + yy + 50, z, z + 22, WOOD, 2)
        for xx in (-540, 0, 540): k.box(x + xx - 60, x + xx + 60, y + yy - 50, y + yy + 50, z + 22, z + 100, WOOD, 2)
def load(k, x, y, z, r):
    kind = r.random(); pallet(k, x, y, z); z += 146; nz_ = r.choice([2, 3, 3, 4]); hh = r.choice([290, 330, 360]); nx_, ny_ = r.choice([(3, 2), (2, 2), (3, 3)]); wx, wy = 1160 / nx_, 980 / ny_
    for l in range(nz_):
        for i in range(nx_):
            for j in range(ny_):
                if l == nz_ - 1 and r.random() < .28: continue
                cx, cy = x - 580 + (i + .5) * wx + r.uniform(-9, 9), y - 490 + (j + .5) * wy + r.uniform(-9, 9); m = CART if r.random() < .6 else CART2; k.box(cx - wx / 2 + 5, cx + wx / 2 - 5, cy - wy / 2 + 5, cy + wy / 2 - 5, z + l * hh + 2, z + (l + 1) * hh - 3, m, 5); k.box(cx + wx / 2 - 5.5, cx + wx / 2 - 3.5, cy - 26, cy + 26, z + (l + 1) * hh - 90, z + (l + 1) * hh - 3, TAPEF, .2); k.box(cx - wx / 2 + 6, cx + wx / 2 - 4, cy - 26, cy + 26, z + (l + 1) * hh - 3.5, z + (l + 1) * hh - 2, TAPEF, .2)
    if kind < .30: k.box(x - 588, x + 588, y - 498, y + 498, z, z + hh * (nz_ - 1), WRAP, 14)
def rack(k, x, y0, n, along, r, levels=(0, 1650, 3300)):
    """Pallet racking: n bays of 2.7 m. along 'y': faces +x. along 'x': faces -y."""
    base = TR(x, y0, FZ) if along == 'y' else TR(x, y0, FZ) @ RZ(-90); D = 1100; k.T = base
    for i in range(n + 1):
        y = i * 2700
        for xx in (0, -D):
            k.box(xx - 90, xx, y - 50, y - 47, 0, 5200, UPR, 1); k.box(xx - 90, xx - 86, y - 50, y + 50, 0, 5200, UPR, 1); k.box(xx - 90, xx, y + 47, y + 50, 0, 5200, UPR, 1); k.box(xx - 110, xx + 20, y - 80, y + 80, 0, 8, UPR, 1)
        for j in range(8):
            a, b = Vector((-45, y, 200 + j * 600)), Vector((-D - 45, y, 800 + j * 600)); a, b = (a, b) if j % 2 else (Vector((b.x, y, a.z)), Vector((a.x, y, b.z))); k.sweep([a, b], 17, UPR, 6)
    for i in range(n):
        y = i * 2700
        for lv in levels:
            if lv:
                for xx in (0, -D): k.box(xx - 48, xx + 4, y + 52, y + 2648, lv - 130, lv, BEAM, 3)
                for yy in (52, 2608): k.box(4, 9, y + yy, y + yy + 40, lv - 180, lv + 30, BEAM, 1)
            for s in (720, 1980):
                if r.random() < .86: load(k, -560 + r.uniform(-20, 20), y + s + r.uniform(-40, 40), lv, r)
    k.T = Matrix.Identity(4)
r = random.Random(21); rack(k, -3900, 3000, 5, 'y', r); rack(k, 2600, 5200, 4, 'y', r)
WY = 17500.0; DX0, DX1, DZ1 = -4250.0, -1550.0, FZ + 3300             # end wall with a dock door, raised most of the way
k.box(-16000, DX0, WY, WY + 250, FZ, 9000, WALL, 1); k.box(DX1, 9000, WY, WY + 250, FZ, 9000, WALL, 1); k.box(DX0, DX1, WY, WY + 250, DZ1, 9000, WALL, 1)
for x0, x1 in ((DX0 - 60, DX0 + 60), (DX1 - 60, DX1 + 60)): k.box(x0, x1, WY - 90, WY + 10, FZ, DZ1 + 200, UPR, 3)
for i in range(3): z = DZ1 - 1100 + i * 480; k.box(DX0 + 40, DX1 - 40, WY - 50, WY - 10, z, z + 470, DOOR, 6); k.box(DX0 + 60, DX1 - 60, WY - 62, WY - 48, z + 200, z + 260, DOOR, 3)
for x in (DX0 + 260, DX1 - 260): k.box(x - 110, x + 110, WY - 160, WY - 10, FZ, FZ + 460, RUB, 10)
k.box(-40000, 9000, WY + 40000, WY + 40010, FZ, 16000, DUSK, 1); k.box(-40000, 9000, WY + 250, WY + 40000, FZ - 60, FZ - 5, YARD, 1)
q = random.Random(4); x = -30000
while x < 4000: w = q.uniform(900, 3800); k.box(x, x + w, WY + 38000, WY + 39000, FZ, FZ + q.uniform(1350, 2300), YARD, 5); x += w       # a low skyline, black against the sky
k.obj("room")
for me, idx in LATE: me["_i"] = 0
MATS = [MF[n]() for n in NAMES]
for me, idx in LATE:
    used = sorted(set(idx)); mp = {m: i for i, m in enumerate(used)}
    for m in used: me.materials.append(MATS[m])
    me.polygons.foreach_set("material_index", [mp[m] for m in idx]); me.update()

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l_ = bpy.data.lights.new(name, 'AREA'); l_.color = col; l_.energy = energy; l_.shape = 'RECTANGLE'; l_.size = size; l_.size_y = sy or size
    if spread: l_.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l_); COLL.objects.link(o); a, b = Vector(loc), Vector(target); o.location = a; o.rotation_euler = (b - a).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
WARM, COOL = (1.0, .80, .58), (.60, .77, 1.0)
area("key", WARM, 7.4, .20, (1.75, -.45, 1.45), (.05, .10, .08), sy=.20, spread=42)                        # low sun through a side door: rakes the near faces and the rollers
area("front_fill", COOL, 8.5, 1.4, (-.9, -2.4, 1.3), (0, -.1, .12), sy=1.0)
area("top", COOL, 9, 1.0, (-.5, 1.6, 2.3), (0, .9, 0), sy=2.4, spread=120)
area("back_glint", (1.0, .78, .55), 12, .9, (-1.6, 4.2, 1.5), (0, .6, 0), sy=.5, spread=90)
area("racks", (.84, .90, 1.0), 150, 2.2, (-.6, 5.0, 3.2), (-4.0, 8.5, .6), sy=5.0, spread=130)
area("door_floor", WARM, 25, 2.4, (-2.9, 17.0, 1.0), (-2.6, 10.0, -.75), sy=1.4, spread=120)
pl = bpy.data.lights.new("lamp_spill", 'POINT'); pl.color = (1.0, .50, .13); pl.shadow_soft_size = .012; po = bpy.data.objects.new("lamp_spill", pl); COLL.objects.link(po); po.location = ((SX - 1) * MM, (YS - 22) * MM, (ZL + 34) * MM); po.visible_camera = False
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.010, .013, .017, 1)

# ── camera and keys ──────────────────────────────────────────────────────────
CAM, AZ, TILT = Vector((760.0, -1690.0, 345.0)), math.radians(20.0), math.radians(-5.3)
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.lens = 76; cam.dof.use_dof = True; cam.dof.aperture_fstop = 5.6; cam.dof.aperture_blades = 9; cam.clip_start = .05; cam.clip_end = 80
co = bpy.data.objects.new("cam", cam); COLL.objects.link(co); sc.camera = co; FOCUS = Vector((150.0, YS - 130, 120.0))
AIM = CAM + 1750 * Vector((-math.sin(AZ) * math.cos(TILT), math.cos(AZ) * math.cos(TILT), math.sin(TILT)))
def cam_at(f):
    ph = 2 * PI * (f - 1) / NF; push = .5 - .5 * math.cos(ph); loc = CAM + Vector((22 * math.sin(ph), 30 * push, 9 * math.sin(ph + .8) - 9 * math.sin(.8))); v = (AIM - loc).normalized(); return loc * MM, v.to_track_quat('-Z', 'Y').to_euler(), (FOCUS - loc).dot(v) * MM
if A.loop_only:
    from mathutils import Euler
    a, b = cam_at(1), cam_at(NF + 1); slots = lambda f: sorted((round(carton_y(i, f), 4), i % KINDS) for i in range(-9, 18) if -1500 < carton_y(i, f) < 5000)
    print("|301-1|: camera %.1e m, rollers %.1e turns off a whole number, lamp %.1e, cartons in sight identical: %s" % ((a[0] - b[0]).length, abs((roller_a(301) - roller_a(1)) / (2 * PI) - TURNS), abs(lamp_at(1) - lamp_at(301)), slots(1) == slots(301)))
    print("pitch %.1f mm, %.2f mm a frame (%.3f of the roller spacing), roller %.1f deg a frame; lamp on %d of 300 frames" % (PITCH, VEL, VEL / RP_, math.degrees(VEL / RR), sum(lamp_at(f) > .5 for f in range(1, 301))))
    def px(p, f=1):
        l, e, _ = cam_at(f); q = e.to_matrix().transposed() @ (Vector(p) * MM - l); s = 76 / 36 * 1920; return round(960 - q.x / q.z * s), round(540 + q.y / q.z * s)
    print("lamp", px((SX, YS, ZL + 25)), "sensor", px((SX, YS, 60)))
    for f in range(1, 101, 11): print(f, [(KIND[i % 3]["name"], round(carton_y(i, f)), px((KIND[i % 3]["W"] / 2, carton_y(i, f) - KIND[i % 3]["L"] / 2, 0), f), px((-KIND[i % 3]["W"] / 2, carton_y(i, f) - KIND[i % 3]["L"] / 2, KIND[i % 3]["H"]), f)) for i in range(-2, 8) if -700 < carton_y(i, f) < 1300])
    raise SystemExit
FR = list(range(-4, NF + 8))                                         # the whole loop, whatever is rendered
def keys(o, path, rows):
    """rows: one tuple of channel values per frame in FR; straight lines between frames."""
    cur = getattr(o, path); n = len(rows[0]); setattr(o, path, rows[0][0] if isinstance(cur, float) else rows[0]); o.keyframe_insert(path, frame=FR[0]); bag = o.animation_data.action.layers[0].strips[0].channelbags[0]
    for c in range(n):
        fc = next(q for q in bag.fcurves if q.data_path == path and q.array_index == c); fc.keyframe_points.add(len(FR) - 1); fc.keyframe_points.foreach_set("co", [v for f, r in zip(FR, rows) for v in (f, r[c])]); fc.keyframe_points.foreach_set("interpolation", [1] * len(FR)); fc.update()
cs = [cam_at(f) for f in FR]; keys(co, "location", [tuple(c[0]) for c in cs]); keys(co, "rotation_euler", [tuple(c[1]) for c in cs])
for f, c in zip(FR, cs): cam.dof.focus_distance = c[2]; cam.dof.keyframe_insert("focus_distance", frame=f)
for i, o in CARTONS:
    rk = [carton_rock(i, f) for f in FR]; keys(o, "location", [(0, carton_y(i, f) * MM, (a + .25) * MM) for f, (a, _) in zip(FR, rk)]); keys(o, "rotation_euler", [(b, 0, 0) for _, b in rk])
for o, p0 in ROLLERS: keys(o, "rotation_euler", [(p0 + roller_a(f), 0, 0) for f in FR])
LO = .035
lv = [LO + (1 - LO) * lamp_at(f) for f in FR]; pl.energy = .1; fe.inputs[1].default_value = 1.0
keys(pl, "energy", [(.16 * v,) for v in lv])
for f, v in zip(FR, lv): fe.inputs[1].default_value = 9.0 * v; fe.inputs[1].keyframe_insert("default_value", frame=f)
ge = MATS[AMBER].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
for f, v in zip(FR, lv): ge.default_value = .42 * v; ge.keyframe_insert("default_value", frame=f)      # light scattered in the moulded glass
# ── render ───────────────────────────────────────────────────────────────────
# persistent data stays off: with it, parts that stop moving keep wrong shading, and sections of the loop would not match
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF; sc.render.use_persistent_data = False; sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.transparent_max_bounces = 6
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.25
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'; sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
if A.border: b_ = [float(v) for v in A.border.split(',')]; sc.render.use_border = sc.render.use_crop_to_border = True; sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = b_
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f); t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
