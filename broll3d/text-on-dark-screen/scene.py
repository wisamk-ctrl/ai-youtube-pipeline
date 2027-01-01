"""text-on-dark-screen, Blender Cycles: an answer writing itself on a dark monitor, macro along the glass, gold cursor.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything is a pure function of the frame number:
  - the page is a ring of six rows in two blocks (a paragraph, a short indented list) with a gap after each block. Words
    appear one at a time in uneven bursts (WORDS / PAUSE); at the end of a row the page moves up one row in SCROLL frames.
    After 300 frames the ring has gone round once, so frame 301 shows the same page as frame 1;
  - the cursor leads the text, solid while it writes, blinking when it rests; the finished block turns grey as the next begins;
  - the camera glides along the glass and back on a closed ellipse; its focus leans a little towards the cursor.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T] [--step K]
  --preview: 960x540, 16 samples.   --check: print the loop checks and the schedule, and stop.   --page FILE: save the page image only.

Real-world scale (metres). The glass is the plane y = 0, x runs along the lines, y away from the lens, z up. x = 0 is the
left end of the text column, z = 0 the baseline of the row being written. The marks are plain upright strokes and dots, one
weight, one pitch; no letter or digit is drawn. The page picture is computed in memory for every frame; no texture files.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="out"); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
ap.add_argument("--check", action="store_true"); ap.add_argument("--rays", action="store_true"); ap.add_argument("--page", default="")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, MM_ = 30, 300, .001

def sm(x):
    x = 0.0 if x < 0 else 1.0 if x > 1 else x
    return x * x * (3 - 2 * x)

# ── the page: rows of plain strokes, in millimetres ──────────────────────────
PITCH, STROKE, XH, ASC, DESC, LH, GAP = 1.2, .34, 1.95, 2.95, .85, 6.4, 3.4        # stroke pitch and weight, heights, row, gap after a block
#        block, indent (cells), words as numbers of strokes; the last word of a row may end in a dot or comma
ROWS = [(0, 0, [4, 7, 3, 9, 5, 4, 8, 2, 7, 5]), (0, 0, [8, 3, 6, 10, 4, 7, 3, 6, 4]), (0, 0, [5, 9, 3, 4, 7, 8]),
        (1, 5, [8, 4, 6, 3, 9]), (1, 5, [5, 10, 3, 6, 4, 7]), (1, 5, [9, 4, 7, 3])]
STOP = {(0, 5): ".", (1, 6): ".", (2, 5): ".", (3, 4): ".", (5, 3): "."}
K = len(ROWS); YR = []; y = 0.0                                                      # each row's baseline, measured down the ring
for i, r in enumerate(ROWS): YR.append(y); y += LH + (GAP if ROWS[(i + 1) % K][0] != r[0] else 0)
RING = y
def row_y(n): return YR[n % K] + RING * (n // K)

# ── the writing in time ──────────────────────────────────────────────────────
SCROLL, FADE = 8, 3                                                                  # frames for a row's scroll; for a word to come up
WORDS = [[5, 4, 3, 6, 4, 5, 3, 3, 5, 7], [5, 3, 4, 7, 4, 4, 3, 7, 4], [5, 4, 3, 3, 6, 4],
         [6, 3, 4, 3, 5], [5, 5, 3, 7, 3, 4], [6, 3, 5, 3]]                          # frames each word takes before the next
PAUSE = [1, 1, 24, 13, 1, 27]                                                        # rest at the end of a row, before the page moves
EV = []; t = 4                                                                       # (row, word, frame it appears); the row's scroll start
SCR = []
for i in range(K):
    for w, d in enumerate(WORDS[i]): EV.append((i, w, t)); t += d
    t += PAUSE[i]; SCR.append(t); t += SCROLL + 1
assert t == NF + 1, t
TX0, TX1, TZ0, TZ1, TEXEL = -9.0, 131.0, -12.0, 62.0, .04                             # the part of the page that carries marks (mm), mm per texel
TW, TH = int(round((TX1 - TX0) / TEXEL)), int(round((TZ1 - TZ0) / TEXEL)); RH0, RH1 = 1.6, 3.6     # a row's strip: below and above its baseline
def build_rows():
    """Each row as a coverage strip, with the column where each word ends."""
    from PIL import Image, ImageDraw
    SS = 4; r = random.Random(12); out = []; px = lambda v: v / TEXEL * SS
    for i, (blk, ind, words) in enumerate(ROWS):
        im = Image.new("L", (TW * SS, int((RH0 + RH1) / TEXEL) * SS), 0); d = ImageDraw.Draw(im); base = px(RH1); c = ind; ends = []; last = 0
        bar = lambda x, lo, hi, w=STROKE: d.rounded_rectangle([px(x - w / 2 - TX0), base - px(hi), px(x + w / 2 - TX0), base - px(lo)], radius=px(.07), fill=255)
        if ind: q = px(2.0 * PITCH - TX0); R = px(.46); z = base - px(XH / 2); d.ellipse([q - R, z - R, q + R, z + R], fill=255)
        for w, n in enumerate(words):
            for k in range(n):
                q = r.random(); hi, lo = (ASC, 0) if q < .27 and last != 1 else (XH, -DESC) if q > .93 else (XH, 0); last = 1 if hi == ASC else 0
                bar((c + k) * PITCH, lo, hi)
            c += n; s = STOP.get((i, w))
            if s: x = px((c - .25) * PITCH - TX0); R = px(.27); d.ellipse([x - R, base - 2 * R, x + R, base], fill=255); c += .4
            ends.append((c - .5) * PITCH); c += 1.55
        out.append((np.asarray(im.reduce(SS), np.float32) / 255, ends))
    return out
STRIPS = build_rows()
def x_start(i): return (ROWS[i][1] - .5) * PITCH
def state(f):
    """Ring row being written, how far the page has moved (mm), cursor x (mm), cursor level, word levels of the row, block change 0..1."""
    n, g = divmod(f - 1, NF); g += 1; i = 0
    for j in range(K):
        if g >= SCR[j]: i = j + 1
    base = YR[i] if i < K else RING; prev = (YR[i - 1] if i else base)
    s = sm((g - SCR[i - 1]) / SCROLL) if i else 1.0; ypos = prev + (base - prev) * s
    ri = i % K; lev = [sm((g - e[2] + 1) / FADE) if i < K else 0.0 for e in EV if e[0] == ri]
    x0 = x_start(ri); x = x0; e_ = STRIPS[ri][1]; p = x0
    for w, l in enumerate(lev): x += (e_[w] - p) * l; p = e_[w]
    if i and s < 1: xe = STRIPS[i - 1][1][-1]; x = xe if g - SCR[i - 1] < 1 else x      # the cursor goes to the new row in one step, as on a real screen
    since = min([(g - e[2]) % NF for e in EV]); nxt = min([(e[2] - g) % NF or NF for e in EV]); c = 1.0; u = since - 9
    if u >= 0 and u // 23 < int((since + nxt - 9) / 23 + .45): u %= 23; c = 1 - sm(u / 3) * (1 - sm((u - 10) / 3))      # at rest: off for 10 frames, on for 13, eased
    chg = s if i and ROWS[ri][0] != ROWS[i - 1][0] else 1.0
    return ri, n * RING + ypos, x, c, lev, chg, n * K + i
GREY, TAPS = .20, 5
def page(f):
    """Two layers, 0..1: the text and the cursor, on the texel grid (row 0 at the bottom)."""
    ri, ypos, cx, cl, lev, chg, cur = state(f); txt = np.zeros((TH, TW), np.float32); sh = STRIPS[0][0].shape[0]
    offs = [state(f + .5 * ((k + .5) / TAPS - .5))[1] for k in range(TAPS)]; offs = offs[:1] if max(offs) - min(offs) < 1e-6 else offs
    blk = lambda m: 2 * (m // K) + ROWS[m % K][0]
    for m in range(cur - 9, cur + 1):
        a, ends = STRIPS[m % K]; strip = a[::-1]; age = blk(cur) - blk(m)
        lv = 1.0 if age == 0 else 1 - (1 - GREY) * chg if age == 1 else GREY          # the finished block turns grey while the page moves
        if m == cur:
            mask = np.zeros(TW, np.float32); p = 0
            for w, e in enumerate(ends): q = TW if w == len(ends) - 1 else int((e + PITCH * .6 - TX0) / TEXEL); mask[p:q] = lev[w]; p = q
            mask *= np.clip((cx + .75 - (np.arange(TW) * TEXEL + TX0)) / .3, 0, 1)      # nothing shows under or ahead of the cursor
            strip = strip * mask[None]
        for o in offs:
            z = (o - row_y(m) - RH0 - TZ0) / TEXEL; i0 = math.floor(z); fr = z - i0
            for ii, wt in ((i0, 1 - fr), (i0 + 1, fr)):
                lo, hi = max(ii, 0), min(ii + sh, TH)
                if hi > lo and wt > 0: txt[lo:hi] += strip[lo - ii:hi - ii] * (lv * wt / len(offs))
    cur_ = np.zeros((TH, TW), np.float32); X = np.arange(TW) * TEXEL + TX0; Z = np.arange(TH) * TEXEL + TZ0
    bx = np.clip((.52 - np.abs(X - (cx + 1.35))) / TEXEL + .5, 0, 1)
    up = [0.0] if cx > x_start(ri) + 1e-6 and ypos < row_y(cur) - 1e-6 else [o - row_y(cur) for o in offs]      # it rises with its new row; standing still it lay over the finished one
    bz = sum(np.clip((2.05 - np.abs(Z - 1.10 - u_)) / TEXEL + .5, 0, 1) for u_ in up) / len(up); cur_[:] = bz[:, None] * bx[None] * (.03 + .97 * cl)
    return np.minimum(txt, 1), cur_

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
def rng(N, L, src, a, b, c, d, smooth=False):
    m = N.new("ShaderNodeMapRange")
    if smooth: m.interpolation_type = 'SMOOTHSTEP'
    for i, v in enumerate((a, b, c, d)): m.inputs[i + 1].default_value = v
    L.new(src, m.inputs[0]); return m.outputs[0]
def mth(N, L, op, a, b=None):
    m = N.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[0]
def world_pos(N): return N.new("ShaderNodeNewGeometry").outputs["Position"]
def coat_mat(name, col, rough, grain=0.00006, dust=0.10, metal=0.0, spec=0.5):
    """Powder coat or anodising: a fine orange-peel grain, patchy wear in the sheen, a film of dust that lies thicker in places."""
    m, N, L, b = new_mat(name); P = world_pos(N); c = lin(col)
    b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec
    big = noise(N, L, P, 23.0, 3.0, 0.6); L.new(rng(N, L, big, 0.32, 0.70, rough - 0.07, rough + 0.10), b.inputs["Roughness"])
    sp = noise(N, L, P, 1500.0, 1.0); f = mth(N, L, 'MULTIPLY', rng(N, L, sp, 0.55, 0.78, 0.0, 1.0), rng(N, L, big, 0.40, 0.66, 0.15, 1.0))
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.inputs[6].default_value = c; mx.inputs[7].default_value = lin("#8a8782")
    L.new(mth(N, L, 'MULTIPLY', f, dust), mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    if grain:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = grain
        L.new(noise(N, L, P, 2300.0, 1.0), bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
def plain(name, col, rough, metal=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec; return m
def comb(N, L, x, y):
    c = N.new("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y)):
        if isinstance(v, (int, float)): c.inputs[i].default_value = v
        else: L.new(v, c.inputs[i])
    return c.outputs[0]
def mixc(N, L, kind, fac, a, b):
    m = N.new("ShaderNodeMix"); m.data_type = 'RGBA'; m.blend_type = kind
    for i, v in ((0, fac), (6, a), (7, b)):
        if isinstance(v, (int, float, tuple, list)): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[2]
def panel_mat():
    m, N, L, b = new_mat("panel"); P = world_pos(N); uv = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeTexCoord").outputs["UV"], uv.inputs[0])
    M = lambda op, a, c=None: mth(N, L, op, a, c)

def worn_paint(name, col, rough, r=.0011, amount=1.0):
    """Hammered enamel over steel: rubbed to bare metal along the edges, chipped here and there, fine scratches, dust."""
    m, N, L, b = new_mat(name); P = world_pos(N); M = lambda op, a, c=None: mth(N, L, op, a, c)
    bv = N.new("ShaderNodeBevel"); bv.samples = 6; bv.inputs["Radius"].default_value = r; ge = N.new("ShaderNodeNewGeometry"); dt = N.new("ShaderNodeVectorMath"); dt.operation = 'DOT_PRODUCT'
    L.new(bv.outputs[0], dt.inputs[0]); L.new(ge.outputs["Normal"], dt.inputs[1]); edge = rng(N, L, dt.outputs["Value"], .999, .90, 0, 1)
    n1, n2 = noise(N, L, P, 95, 4, .65), noise(N, L, P, 520, 3, .6)
    rub = rng(N, L, M('ADD', M('MULTIPLY', edge, .54 * amount), M('ADD', M('MULTIPLY', n1, .55), M('MULTIPLY', n2, .25))), .63, .70, 0, 1)
    mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, .35, 0); mp.inputs["Scale"].default_value = (30, 30, 2600); L.new(P, mp.inputs[0])
    scr = M('MULTIPLY', rng(N, L, noise(N, L, mp.outputs[0], 1.0, 1.0), .73, .77, 0, 1), rng(N, L, n1, .5, .6, 0, .5)); wear = M('MAXIMUM', rub, scr)
    big = noise(N, L, P, 30, 3, .6); paint = mixc(N, L, 'MIX', rng(N, L, big, .3, .7, 0, 1), [v * .85 for v in lin(col)[:3]] + [1], [v * 1.2 for v in lin(col)[:3]] + [1])
    dust = M('MULTIPLY', rng(N, L, noise(N, L, P, 1400, 1), .55, .75, 0, 1), .10); paint = mixc(N, L, 'MIX', dust, paint, tuple(lin("#9a948a")))
    L.new(mixc(N, L, 'MIX', wear, paint, tuple(lin("#b9b4ab"))), b.inputs["Base Color"]); L.new(wear, b.inputs["Metallic"])
    L.new(M('ADD', M('MULTIPLY', wear, -.12), rng(N, L, big, .3, .7, rough - .06, rough + .08)), b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .55; bp.inputs["Distance"].default_value = .00010; L.new(M('SUBTRACT', M('MULTIPLY', noise(N, L, P, 620, 2, .5), 1.0), M('MULTIPLY', wear, .8)), bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

# ── a small mesh kit: everything a unit is made of goes into one mesh ────────
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm, s.uv = [], [], [], [], []
    def add(s, verts, faces, mat, smooth=False, uvs=None):
        n = len(s.v); s.v += [tuple(p) for p in verts]; s.uv += uvs or [(0, 0)] * len(verts)
        for i, f in enumerate(faces): s.f.append(tuple(k + n for k in f)); s.m.append(mat[i] if isinstance(mat, list) else mat); s.sm.append(smooth)
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.0004, edge=None):
        """A chamfered block; its chamfers can carry another material (a diamond-cut edge)."""
        lo, hi = (x0, y0, z0), (x1, y1, z1); vs, idx = [], {}
        for i in range(8):
            sg = [(i >> a) & 1 for a in range(3)]
            for ax in range(3):
                idx[i, ax] = len(vs); vs.append([(hi[a] if sg[a] else lo[a]) + (0 if a == ax else (-c if sg[a] else c)) for a in range(3)])
        fs, ms = [], []; e = mat if edge is None else edge
        for ax in range(3):
            a, b = [q for q in range(3) if q != ax]
            for sd in (0, 1):
                q = [sd << ax, (sd << ax) | (1 << a), (sd << ax) | (1 << a) | (1 << b), (sd << ax) | (1 << b)]; fs.append([idx[k, ax] for k in q]); ms.append(mat)
            for sa in (0, 1):
                for sb in (0, 1):
                    k = (sa << a) | (sb << b); k2 = k | (1 << ax); fs.append([idx[k, a], idx[k2, a], idx[k2, b], idx[k, b]]); ms.append(e)
        for i in range(8): fs.append([idx[i, 0], idx[i, 1], idx[i, 2]]); ms.append(e)
        s.add(vs, fs, ms)
    def lathe(s, c, prof, mat, seg=28, teeth=0.0):
        """Turned part on an axis along -y at c; prof = [(out, radius)]. teeth: knurl depth on the second-widest rings."""
        vs, fs = [], []; rm = max(r for _, r in prof)
        for o_, r in prof:
            for k in range(seg):
                a = 2 * math.pi * k / seg; q = r - (teeth if (k % 2 and r > rm * 0.97) else 0); vs.append((c[0] + q * math.cos(a), c[1] - o_, c[2] + q * math.sin(a)))
        for i in range(len(prof) - 1):
            for k in range(seg): a, b = i * seg + k, i * seg + (k + 1) % seg; fs.append((a, b, b + seg, a + seg))
        fs.append(tuple(range((len(prof) - 1) * seg, len(prof) * seg))); s.add(vs, fs, mat, smooth=teeth == 0)
    def screw(s, x, z, y=0.0, r=0.0034, mat=6):
        s.lathe((x, y, z), [(0, r), (0.0012, r), (0.0019, r * 0.82), (0.0021, r * 0.55)], mat); s.lathe((x, y - 0.0020, z), [(0, r * 0.45), (0.0002, r * 0.45)], 5, seg=6)
    def thumb(s, x, z, y=0.0):
        s.lathe((x, y, z), [(0, 0.0036), (0.002, 0.0036), (0.0021, 0.0052), (0.0026, 0.0056), (0.0098, 0.0056), (0.0104, 0.0051), (0.0105, 0.0030)], 2, seg=56, teeth=0.00035)
    def hexes(s, x0, x1, z0, z1, y, p, wall, depth, mat, cell=0.0004):
        """Honeycomb: every cell is a chamfered hexagonal hole with real walls; cells run on under the frame round it."""
        R = p / math.sqrt(3); r = (p - wall) / math.sqrt(3); dz = 1.5 * R; vs, fs = [], []
        for j in range(int((z1 - z0) / dz) + 2):
            for i in range(int((x1 - x0) / p) + 2):
                cx = x0 + (i + 0.5 * (j % 2)) * p; cz = z0 + j * dz
                if cx > x1 or cz > z1: continue
                n = len(vs)
                for q, yy in ((R, y), (r + cell, y), (r, y + cell), (r, y + depth)):
                    for k in range(6): a = math.radians(30 + 60 * k); vs.append((cx + q * math.cos(a), yy, cz + q * math.sin(a)))
                for l in range(3):
                    for k in range(6): a, b = n + l * 6 + k, n + l * 6 + (k + 1) % 6; fs.append((a, b, b + 6, a + 6))
        s.add(vs, fs, mat)
    def frame(s, x0, x1, z0, z1, m, y, t, mat, edge, r=0.004, c=0.0007):
        """A machined frame round an opening: flat face, bright chamfers inside and out."""
        (ml, mr, mb, mt) = m if isinstance(m, tuple) else (m,) * 4
        def ol(a0, a1, b0, b1, rr, sg=7):
            o = []
            for cx, cz, st in ((a1 - rr, b1 - rr, 0), (a0 + rr, b1 - rr, 90), (a0 + rr, b0 + rr, 180), (a1 - rr, b0 + rr, 270)):
                for k in range(sg + 1): a = math.radians(st + 90 * k / sg); o.append((cx + rr * math.cos(a), cz + rr * math.sin(a)))
            return o
        rings = [(ol(x0, x1, z0, z1, 0.0012), y + t), (ol(x0, x1, z0, z1, 0.0012), y + c), (ol(x0 + c, x1 - c, z0 + c, z1 - c, 0.0010), y),
                 (ol(x0 + ml - c, x1 - mr + c, z0 + mb - c, z1 - mt + c, r + c), y), (ol(x0 + ml, x1 - mr, z0 + mb, z1 - mt, r), y + c), (ol(x0 + ml, x1 - mr, z0 + mb, z1 - mt, r), y + t)]
        n = len(rings[0][0]); vs = [(px, yy, pz) for o, yy in rings for px, pz in o]; fs, ms = [], []
        for l, mm in enumerate((mat, edge, mat, edge, mat)):
            for k in range(n): a, b = l * n + k, l * n + (k + 1) % n; fs.append((a, b, b + n, a + n)); ms.append(mm)
        s.add(vs, fs, ms)
    def sweep(s, pts, prof, mat, up=(1, 0, 0), smooth=True, caps=True):
        """Sweep a closed profile [(a, b)] along points lying in a plane whose normal is up: a along up, b across."""
        up = Vector(up); vs, fs = [], []; n = len(prof); P = [Vector(p) for p in pts]
        for i, p in enumerate(P):
            t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); sd = t.cross(up)
            for a, b in prof: vs.append(p + up * a + sd * b)
        for i in range(len(P) - 1):
            for k in range(n): a, b = i * n + k, i * n + (k + 1) % n; fs.append((a, b, b + n, a + n))
        if caps: fs += [tuple(range(n)), tuple(range((len(P) - 1) * n, len(P) * n))]
        s.add(vs, fs, mat, smooth=smooth)
    def tube(s, pts, r, mat, seg=18, sleeve=None):
        """A cable through control points (Catmull-Rom), with UVs for the braid."""
        P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
        for i in range(1, len(P) - 2):
            a, b, c, d = P[i - 1:i + 3]; n = max(5, int((c - b).length / 0.004))
            for k in range(n):
                t = k / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
        C.append(P[-2]); vs, uv, fs = [], [], []; nr = None; ln = 0.0
        for i, p in enumerate(C):
            t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized()
            if nr is None: nr = t.orthogonal().normalized()
            nr = (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); ln += (p - C[i - 1]).length if i else 0
            for k in range(seg + 1): a = 2 * math.pi * k / seg; vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * r); uv.append((ln, k / seg))
        w = seg + 1
        for i in range(len(C) - 1):
            for k in range(seg): a = i * w + k; fs.append((a, a + 1, a + 1 + w, a + w))
        s.add(vs, fs, mat, smooth=True, uvs=uv)
    def mesh(s, name, mats=None):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f)
        for m in mats or MATS: me.materials.append(m)
        me.polygons.foreach_set("material_index", s.m); me.polygons.foreach_set("use_smooth", s.sm)
        ul = me.uv_layers.new(name="UVMap"); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li)
        ul.data.foreach_set("uv", np.asarray(s.uv, np.float32)[li].ravel()); me.update()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free(); return me
# ── the shot: numbers tuned by eye ───────────────────────────────────────────
LENS, FSTOP, HX = 100, 20, .053                                                         # focal length, f-stop, the hero's place on the row (m)
YAW, EL, DIST, ROLL, SHIFT = math.radians(50), math.radians(.4), .292, math.radians(-4.6), (.045, .02)
GLIDE, FOLLOW = .006, .30
MUG = (.86, .66); LAMP_AT, LAMP_TO = (.80, -.38, .108), (.25, -.02, -.10); PANE_E, BULB_E, SHADE_E = 1.0, 2.6, .55; WIN_AT, WIN_ROT = (1.55, -1.55), math.radians(46)
BOOKS = [(1.33, .66, .17, .235, .026, 5, 42), (1.33, .675, .15, .22, .018, 6, 36), (1.33, .67, .14, .20, .030, 7, 45)]
LIGHTS = [(("key", (1.0, .68, .38), 1.3, .06, (.40, -.060, .13), (.03, 0, -.01)), dict(sy=.08)),
          (("fill", (.52, .72, 1.0), .8, .5, (-.6, -.6, .5), (.05, 0, 0)), dict(spec=.0)),
          (("pool", (1.0, .68, .38), 3.4, .10, (.85, .50, .20), (1.12, .72, -.15)), dict()),
          (("back_cool", (.52, .72, 1.0), 5.0, .6, (.3, 1.5, .5), (1.1, .75, -.15)), dict(sy=.4)),
          (("wall", (1.0, .68, .38), 5.0, .15, (1.5, 1.05, .6), (1.1, 1.5, .1)), dict())]

def put(me, loc, rot=(0, 0, 0), name=None):
    o = bpy.data.objects.new(name or me.name, me); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; return o
def rrprof(w, h, r, sg=5):
    o = []
    for cx, cy, st in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(sg + 1): a = math.radians(st + 90 * k / sg); o.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return o

# ── the panel: the page behind glass ─────────────────────────────────────────
PAGE = bpy.data.images.new("page", TW, TH, alpha=False, float_buffer=False); PAGE.colorspace_settings.name = 'Non-Color'
BUF = np.ones((TH, TW, 4), np.float32); INK, GOLD = .62, .80
def panel_mat():
    m, N, L, b = new_mat("panel"); m.cycles.emission_sampling = 'NONE'; P = world_pos(N); M = lambda op, a, c=None: mth(N, L, op, a, c)
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(P, sp.inputs[0]); X, Z = sp.outputs[0], sp.outputs[2]
    t = N.new("ShaderNodeTexImage"); t.image = PAGE; t.extension = 'CLIP'; t.interpolation = 'Linear'
    L.new(comb(N, L, rng(N, L, X, TX0 * MM_, TX1 * MM_, 0, 1), rng(N, L, Z, TZ0 * MM_, TZ1 * MM_, 0, 1)), t.inputs[0])
    N_ = t; s = N.new("ShaderNodeSeparateColor"); L.new(N_.outputs[0], s.inputs[0])
    ink = mixc(N, L, 'MIX', s.outputs[0], (.0026, .0033, .0040, 1), tuple([v * INK for v in lin("#f3e8d8")[:3]] + [1]))         # an LCD's black is not black
    col = mixc(N, L, 'MIX', s.outputs[1], ink, tuple([v * GOLD for v in (1.0, .42, .03)] + [1]))
    L.new(col, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0
    # the glass: smooth, with two broad wiped smears, fine dust, more of it along the lower edge
    b.inputs["Base Color"].default_value = (.003, .003, .0035, 1); b.inputs["Specular IOR Level"].default_value = .5
    def smear(cx, cz, ang, lx, lz, seed):
        mp = N.new("ShaderNodeMapping"); mp.vector_type = 'TEXTURE'; mp.inputs["Location"].default_value = (cx, 0, cz); mp.inputs["Rotation"].default_value = (0, ang, 0); L.new(P, mp.inputs[0])
        q = N.new("ShaderNodeSeparateXYZ"); L.new(mp.outputs[0], q.inputs[0]); u, v = M('DIVIDE', q.outputs[0], lx), M('DIVIDE', q.outputs[2], lz)
        body = rng(N, L, M('ADD', M('MULTIPLY', u, u), M('MULTIPLY', v, v)), 0.0, 1.0, 1, 0, True)
        st = N.new("ShaderNodeMapping"); st.inputs["Scale"].default_value = (5, 1, 90); st.inputs["Location"].default_value = (seed, 0, seed); L.new(mp.outputs[0], st.inputs[0])
        return M('MULTIPLY', body, rng(N, L, noise(N, L, st.outputs[0], 1.0, 3.0, .55),   .25, .75, .55, 1))
    sme = M('MAXIMUM', smear(.098, .022, math.radians(-20), .060, .017, 3.1), smear(.010, .020, math.radians(-22), .05, .018, 7.7))
    L.new(rng(N, L, sme, 0, 1, .05, .16), b.inputs["Roughness"])
    def specks(scale, size, keep):
        vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = scale; L.new(P, vo.inputs["Vector"]); sx = N.new("ShaderNodeSeparateXYZ"); L.new(vo.outputs["Color"], sx.inputs[0])
        return M('MULTIPLY', rng(N, L, vo.outputs["Distance"], size * .45, size, 1, 0), M('MULTIPLY', M('GREATER_THAN', sx.outputs[0], keep), sx.outputs[1]))
    d = M('MAXIMUM', specks(620, .095, .35), specks(210, .060, .40)); patch = rng(N, L, noise(N, L, P, 34, 3, .6), .35, .7, .2, 1)
    low = rng(N, L, Z, -.0105, -.0045, .30, 0, True); film = M('MULTIPLY', low, rng(N, L, noise(N, L, P, 900, 3, .7), .35, .7, .1, 1))
    k = M('ADD', M('ADD', M('MULTIPLY', M('MULTIPLY', d, patch), DUST), M('MULTIPLY', sme, SMEAR)), M('MULTIPLY', film, .16))
    df = N.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (.60, .57, .52, 1); mx = N.new("ShaderNodeMixShader"); L.new(k, mx.inputs[0])
    L.new(b.outputs[0], mx.inputs[1]); L.new(df.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs["Surface"]); return m
DUST, SMEAR = .80, .065
def bezel_mat():
    """Moulded matte black plastic, fine shallow grain; rubbed grey and slightly shiny along the edges where hands and cloths pass; fine scratches, dust."""
    m, N, L, b = new_mat("bezel"); P = world_pos(N); M = lambda op, a, c=None: mth(N, L, op, a, c)
    bv = N.new("ShaderNodeBevel"); bv.samples = 3; bv.inputs["Radius"].default_value = .0013; ge = N.new("ShaderNodeNewGeometry"); dt = N.new("ShaderNodeVectorMath"); dt.operation = 'DOT_PRODUCT'
    L.new(bv.outputs[0], dt.inputs[0]); L.new(ge.outputs["Normal"], dt.inputs[1]); edge = rng(N, L, dt.outputs["Value"], .9995, .93, 0, 1)
    n1, n2 = noise(N, L, P, 130, 4, .65), noise(N, L, P, 700, 3, .6); rub = rng(N, L, M('ADD', M('MULTIPLY', edge, .42), M('ADD', M('MULTIPLY', n1, .62), M('MULTIPLY', n2, .30))), .66, .80, 0, 1)
    def scr(ang, seed, lo):
        mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, ang, 0); mp.inputs["Scale"].default_value = (34, 34, 2600); mp.inputs["Location"].default_value = (seed, 0, seed); L.new(P, mp.inputs[0])
        return M('MULTIPLY', rng(N, L, noise(N, L, mp.outputs[0], 1.0, 1.0), lo, lo + .04, 0, 1), rng(N, L, n1, .46, .60, 0, 1))
    sc_ = M('MAXIMUM', scr(.10, 1.7, .69), scr(-.45, 5.1, .72)); wear = M('MAXIMUM', rub, M('MULTIPLY', sc_, .8)); big = noise(N, L, P, 42, 3, .6)
    dust = M('MULTIPLY', M('MULTIPLY', rng(N, L, noise(N, L, P, 2100, 1), .60, .74, 0, 1), rng(N, L, big, .35, .65, .25, 1)), .34)
    c = mixc(N, L, 'MIX', rng(N, L, big, .3, .7, 0, 1), tuple(lin("#1c1e1f")), tuple(lin("#2b2c2c"))); c = mixc(N, L, 'MIX', wear, c, tuple(lin("#6b6660"))); L.new(mixc(N, L, 'MIX', dust, c, tuple(lin("#a89f92"))), b.inputs["Base Color"])
    L.new(M('ADD', rng(N, L, big, .3, .7, .44, .56), M('MULTIPLY', wear, -.08)), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = .42
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = .5; bp.inputs["Distance"].default_value = .00006
    L.new(M('SUBTRACT', noise(N, L, P, 1700, 2, .5), M('MULTIPLY', wear, .5)), bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); return m
def glow_mat(name, col, e):
    m, N, L, b = new_mat(name); m.cycles.emission_sampling = 'NONE'; b.inputs["Base Color"].default_value = (.02, .02, .02, 1); b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = e; return m
def wood_mat(name, ca, cb, rough):
    m, N, L, b = new_mat(name); P = world_pos(N); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (2.2, 38, 38); mp.inputs["Rotation"].default_value = (0, 0, .06); L.new(P, mp.inputs[0])
    g = noise(N, L, mp.outputs[0], 1.0, 5.0, .62); L.new(mixc(N, L, 'MIX', rng(N, L, g, .34, .68, 0, 1), tuple(lin(ca)), tuple(lin(cb))), b.inputs["Base Color"])
    L.new(rng(N, L, noise(N, L, P, 14, 3, .6), .3, .7, rough - .05, rough + .1), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = .4; return m

X0, X1, Z0, Z1 = -.062, .466, -.0125, .285                                              # the lit area; a 24-inch monitor
gl = bpy.data.meshes.new("glass"); gl.from_pydata([(X0, 0, Z0), (X1, 0, Z0), (X1, 0, Z1), (X0, 0, Z1)], [], [(0, 1, 2, 3)]); gl.materials.append(panel_mat()); put(gl, (0, 0, 0))
GASK, PAINT, CASE, DESK, PAGES, CL1, CL2, CL3, CER, STEEL, WALL, SHADE, BULB, PANE, DARK, SHIN = range(16)
MM = [plain("gasket", "#060606", .7, spec=.25), bezel_mat(), worn_paint("case", "#1d2022", .5, r=.002, amount=.8),
      wood_mat("desk", "#2a1a10", "#5d3e27", .42), plain("pages", "#a59a84", .85), plain("cloth1", "#223b3c", .75), plain("cloth2", "#5a2b20", .72), plain("cloth3", "#3b3a34", .8),
      plain("ceramic", "#3f5a5c", .28), coat_mat("steel", "#5b5f63", .40, metal=.8), plain("wall", "#2b3336", .9), plain("shade", "#2e3a38", .45), glow_mat("bulb", (1.0, .62, .30), BULB_E),
      glow_mat("pane", (.40, .62, .88), PANE_E), plain("dark", "#050505", .8, spec=.1), glow_mat("shade_in", (1.0, .52, .20), SHADE_E)]
k = Kit(); BZ, LIP = .0105, -.0026                                                      # bezel height; it stands this far in front of the glass
k.frame(X0 - .0010, X1 + .0010, Z0 - .0010, Z1 + .0010, .0018, -.0006, .004, GASK, GASK, r=.0010, c=.0003)
k.frame(X0 - BZ, X1 + BZ, Z0 - BZ, Z1 + BZ, BZ - .0004, LIP, .0095, PAINT, PAINT, r=.0014, c=.0006)
k.box(X0 - BZ + .0012, X1 + BZ - .0012, .0070, .0110, Z0 - BZ + .0012, Z1 + BZ - .0012, DARK, c=.0002)
k.box(X0 - BZ + .0004, X1 + BZ - .0004, .0100, .0290, Z0 - BZ + .0004, Z1 + BZ - .0004, CASE, c=.0030)
put(k.mesh("monitor", MM), (0, 0, 0))

# ── the desk behind and under it ─────────────────────────────────────────────
ZD = Z0 - BZ - .150; CX = (X0 + X1) / 2
def lathe_z(k, c, prof, mat, seg=64):
    vs = [(c[0] + r * math.cos(2 * math.pi * j / seg), c[1] + r * math.sin(2 * math.pi * j / seg), c[2] + z) for z, r in prof for j in range(seg)]
    fs = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(len(prof) - 1) for j in range(seg)]; k.add(vs, fs, mat, smooth=True)
k = Kit(); k.box(-1.1, 1.5, -.42, .98, ZD - .03, ZD, DESK, c=.002)
put(k.mesh("desk", MM), (0, 0, 0))
def book(x, y, z, w, d, h, mat, rot):
    k = Kit(); k.box(0, w, 0, d, 0, .0026, mat, c=.0008); k.box(0, w, 0, d, h - .0026, h, mat, c=.0008); k.box(0, .004, 0, d, 0, h, mat, c=.0008); k.box(.004, w - .004, .004, d - .004, .0026, h - .0026, PAGES, c=.0003)
    put(k.mesh("book", MM), (x, y, z), (0, 0, math.radians(rot)))
z = ZD
for x, y, w, d, h, mt, r in BOOKS: book(x, y, z, w, d, h, mt, r); z += h + .0004
def mug(x, y):
    k = Kit(); lathe_z(k, (0, 0, 0), [(0, 0), (0, .034), (.003, .037), (.010, .0395), (.090, .0405), (.0925, .0395), (.0915, .0375), (.012, .0365), (.008, .03), (.008, 0)], CER)
    k.sweep([(.0385 + .026 * math.sin(a), 0, .049 - .026 * math.cos(a)) for a in [math.pi * i / 14 for i in range(15)]], rrprof(.012, .0075, .003), CER, up=(0, 1, 0)); put(k.mesh("mug", MM), (x, y, ZD), (0, 0, math.radians(-35)))
mug(*MUG)
# the wall behind: a shelf edge and framed panels, only soft shapes
k = Kit(); k.box(-1.6, 2.6, 1.55, 1.6, -.9, 1.8, WALL, c=.001); k.box(-.2, 2.4, 1.25, 1.55, .02, .045, DESK, c=.002)
r = random.Random(4); x = .15
while x < 2.2: w = r.uniform(.018, .05); h = r.uniform(.17, .25); k.box(x, x + w, 1.30, 1.50, .046, .046 + h, r.choice([CL1, CL2, CL3, CASE]), c=.002); x += w + (.002 if r.random() < .85 else .12)
put(k.mesh("room", MM), (0, 0, 0))
# in front of the glass, seen only as reflections: a desk lamp and a window with bars
k = Kit(); O_ = (0, 0, 0); lathe_z(k, O_, [(.0, .060), (.012, .058), (.070, .036), (.080, .018), (.115, .016)], SHADE); lathe_z(k, O_, [(.001, .057), (.068, .034), (.075, .010)], SHIN)
lathe_z(k, O_, [(.004, .001), (.007, .012), (.020, .021), (.035, .019), (.055, .012), (.07, .011)], BULB)
hd = put(k.mesh("lamp_head", MM), LAMP_AT); hd.rotation_euler = (Vector(LAMP_AT) - Vector(LAMP_TO)).to_track_quat('Z', 'Y').to_euler()
k = Kit(); wx, wy = WIN_AT; WD = put(None, (wx, wy, 0), (0, 0, WIN_ROT), "window")
for i in range(3):
    for j in range(2): k.box(-.36 + i * .24, -.36 + i * .24 + .195, 0, .004, .01 + j * .26, .01 + j * .26 + .212, PANE, c=.001)
w_ = put(k.mesh("panes", MM), (0, 0, 0)); w_.parent = WD

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size; l.specular_factor = spec
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.visible_camera = False
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
WARM, COOL = (1.0, .68, .38), (.52, .72, 1.0)
for a_ in LIGHTS: area(*a_[0], **a_[1])
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.006, .009, .013, 1)

# ── camera ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = .02
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens, cam.dof.aperture_fstop = LENS, FSTOP
HERO = Vector((HX, 0, .001)); d_ = 60.0; w_ = np.exp(-.5 * ((np.arange(NF) + NF // 2) % NF - NF // 2) ** 2 / 16.0 ** 2); w_ /= w_.sum()
CURX = np.array([state(f)[2] for f in range(1, NF + 1)]); LEAN = np.real(np.fft.ifft(np.fft.fft(CURX) * np.fft.fft(w_)))      # the cursor's place, smoothed round the loop
def cam_at(f):
    g = (f - 1) % NF; ph = 2 * math.pi * g / NF; push = .5 - .5 * math.cos(ph); gx = GLIDE * math.sin(ph)
    yw, el, di = YAW + math.radians(.9) * math.sin(ph), EL + math.radians(.5) * push, DIST - .008 * push
    aim = HERO + Vector((gx, 0, 0)); loc = aim + di * Vector((-math.sin(yw) * math.cos(el), -math.cos(yw) * math.cos(el), math.sin(el)))
    rot = (aim - loc).to_track_quat('-Z', 'Y') @ Matrix.Rotation(ROLL, 3, 'Z').to_quaternion()
    foc = HERO + Vector((FOLLOW * (LEAN[g] * MM_ - HX), 0, 0))
    return loc, rot.to_euler(), (foc - loc).dot(rot @ Vector((0, 0, -1)))
cam.shift_x, cam.shift_y = SHIFT                                                        # the hero sits off centre
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)

def set_frame(f):
    BUF[..., 0], BUF[..., 1] = page(f); BUF[..., 2] = 0; PAGE.pixels.foreach_set(BUF.ravel()); PAGE.update(); PAGE.update_tag()
if A.page:
    from PIL import Image
    a, b_ = page(A.start); g_ = a[..., None] * np.array([.95, .9, .84]) * .8 + b_[..., None] * np.array([1, .7, .25]); Image.fromarray((np.clip(g_, 0, 1)[::-1] * 255).astype(np.uint8)).save(A.page); raise SystemExit(0)
if A.rays:
    loc, rot, fd = cam_at(A.start); m_ = rot.to_matrix(); print("cam", loc, fd)
    for v in (.98, .75, .5, .25, .12, .02):
        for u in (.02, .25, .5, .75, .98):
            q = m_ @ Vector(((u - .5 + SHIFT[0]) * 36 / LENS, ((v - .5) * 9 / 16 + SHIFT[1]) * 36 / LENS, -1)); g_ = loc + q * (-loc.y / q.y); q.normalize(); r_ = Vector((q.x, -q.y, q.z)); d1 = loc + q * ((ZD - loc.z) / q.z) if q.z < 0 else None
            print("u%.2f v%.2f glass x %.3f z %.3f | mirror at 0.6 m (%.2f %.2f %.2f) | behind: at y=.5 (%.2f, %.2f) desk %s" % (u, v, g_.x, g_.z, *(g_ + r_ * .6), (loc + q * ((.5 - loc.y) / q.y)).x, (loc + q * ((.5 - loc.y) / q.y)).z, d1 and "(%.2f %.2f)" % (d1.x, d1.y)))
    raise SystemExit(0)
if A.check:
    p, q = page(1), page(NF + 1); c1, c2 = cam_at(1), cam_at(NF + 1)
    print("page |301-1| %.1e  camera |301-1| %.1e" % (max(np.abs(a - b_).max() for a, b_ in zip(p, q)), (c1[0] - c2[0]).length + abs(c1[2] - c2[2])))
    S = [state(f) for f in range(1, NF + 2)]; v = np.diff([s[1] for s in S]); print("page moves %.1f mm a loop, fastest %.2f mm a frame, %d frames moving" % (v.sum(), v.max(), (v > 1e-6).sum()))
    print("cursor off at", [f + 1 for f, s in enumerate(S[:NF]) if s[3] < .5]); print("rows start", SCR, "words", [e[2] for e in EV]); raise SystemExit(0)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.08; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 0; cy.transparent_max_bounces = 2
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False
cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
if A.border:
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = (float(v) for v in A.border.split(","))
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); set_frame(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
