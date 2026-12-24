"""wafer-inspection-light, Blender Cycles: a patterned 300 mm silicon wafer on a ceramic robot blade; a narrow light scans it.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Every moving thing is a function of the frame number, keyed on every
frame, so any frame renders the same in any chunk and frame 301 is frame 1:
  the inspection line crosses the wafer once per loop, along the die rows; it is dark for the short time it jumps back;
  the film colours are computed from the angle between lens, wafer and line, so they run through steel, teal, green and
  straw as the line passes; the camera makes a small closed drift.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --tex-only: write the die drawings and stop.

Real-world scale (metres): wafer 300 mm across, 0.775 mm thick, rounded edge, a 1 mm notch, 2.2 mm edge exclusion that cuts
the outer dies; dies of 13 x 16.5 mm (four to a 26 x 33 mm exposure field) between scribe lanes with test pads. The notch
rests on a 3 mm titanium-nitride coated pin, the only gold object. No letter, digit or logo anywhere.
"""
import argparse, math, os, random, time
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--tex-only", action="store_true")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)
MM = 0.001

# ── the die drawings ─────────────────────────────────────────────────────────
# R: film phase (which colour the block returns)   G: how much it returns   B: which way its lines run (0 along x, 1 along y)
from PIL import Image, ImageDraw, ImageFilter
DW, DH, PPMM = 13.0, 16.5, 160                                    # a die with its share of the lanes, and texture pixels per mm
IW, IH = int(DW * PPMM), int(DH * PPMM)
def die_image(seed, kind):
    r = random.Random(seed); rs = np.random.RandomState(seed)
    im = Image.new("RGB", (IW, IH), (96, 44, 0)); d = ImageDraw.Draw(im)
    P = lambda v: int(round(v * PPMM))
    def R(x0, y0, x1, y1, c): d.rectangle([P(x0), P(y0), P(x1) - 1, P(y1) - 1], fill=c)
    def sram(x0, y0, x1, y1, ph, g, nx, ny, o):
        """A memory macro: banks of a regular array, split by darker sense-amplifier rows."""
        R(x0, y0, x1, y1, (ph - 14, int(g * 0.45), o)); bx, by = (x1 - x0) / nx, (y1 - y0) / ny
        for i in range(nx):
            for j in range(ny):
                R(x0 + i * bx + 0.035, y0 + j * by + 0.035, x0 + (i + 1) * bx - 0.035, y0 + (j + 1) * by - 0.035, (ph + r.randint(-3, 3), g, o))
    def logic(x0, y0, x1, y1, ph, g, o, cell=0.16):
        """Placed-and-routed logic: uneven rows, denser and thinner patches."""
        R(x0, y0, x1, y1, (ph, g, o)); y = y0
        while y < y1 - 1e-6:
            hh = min(cell * r.choice([0.5, 0.5, 1, 1, 1.5]), y1 - y); x = x0
            while x < x1 - 1e-6:
                ww = min(r.choice([0.1, 0.2, 0.3, 0.5, 0.9]), x1 - x); k = r.random()
                R(x, y, x + ww, y + hh, (int(ph + r.gauss(0, 7)), int(max(20, min(255, g * (0.62 + 0.55 * k)))), o)); x += ww
            y += hh
    L = 0.09                                                          # half a scribe lane
    m = 0.30
    R(L, L, DW - L, DH - L, (120, 150, 0)); R(L + 0.07, L + 0.07, DW - L - 0.07, DH - L - 0.07, (100, 58, 0))     # seal ring
    x0, y0, x1, y1 = m, m, DW - m, DH - m
    if kind == 0:                                                     # the product: a processor
        io = 0.85
        for sx in (x0, x1 - io):                                      # memory interfaces down both sides
            n = 8; h = (y1 - y0) / n
            for k in range(n):
                ph = 170 if k % 4 != 3 else 60
                sram(sx, y0 + k * h + 0.04, sx + io, y0 + (k + 1) * h - 0.04, ph, 205, 3, 6, 255)
        cx0, cx1 = x0 + io + 0.12, x1 - io - 0.12; cw = cx1 - cx0
        R(cx0, y0, cx1, y0 + 0.55, (52, 90, 0))
        for k in range(26): R(cx0 + k * cw / 26 + 0.06, y0 + 0.10, cx0 + (k + 1) * cw / 26 - 0.06, y0 + 0.44, (228, 235, 0))     # a row of link pads
        top, bot = y0 + 0.72, y1 - 2.35; mid = (top + bot) / 2
        logic(cx0, mid - 0.42, cx1, mid + 0.42, 78, 150, 0, 0.12)      # the fabric across the middle
        cols = 4
        for half, (a, b) in enumerate(((top, mid - 0.52), (mid + 0.52, bot))):
            for c in range(cols):                                     # compute clusters, mirrored about the fabric
                a0, a1 = cx0 + c * cw / cols + 0.05, cx0 + (c + 1) * cw / cols - 0.05; hh = b - a
                f = (lambda t: a + t * hh) if half == 0 else (lambda t: b - t * hh)
                def S(t0, t1): q = sorted((f(t0), f(t1))); return q[0] + 0.03, q[1] - 0.03
                w_ = a1 - a0
                q = S(0, 0.30); sram(a0, q[0], a1, q[1], 132, 190, 4, 5, 0)
                q = S(0.30, 0.62); logic(a0, q[0], a0 + w_ * 0.58, q[1], 100, 165, 255); sram(a0 + w_ * 0.61, q[0], a1, q[1], 188, 225, 2, 7, 255)
                q = S(0.62, 0.74); logic(a0, q[0], a1, q[1], 60, 120, 0, 0.1)
                q = S(0.74, 1.0); sram(a0, q[0], a0 + w_ * 0.40, q[1], 150, 215, 2, 4, 255); logic(a0 + w_ * 0.43, q[0], a1, q[1], 112, 180, 0)
        z = bot + 0.15                                                # controllers, analogue corners, a large cache
        sram(cx0, z, cx0 + cw * 0.46, y1, 142, 200, 9, 4, 0); logic(cx0 + cw * 0.48, z, cx0 + cw * 0.78, y1, 88, 150, 255)
        R(cx0 + cw * 0.80, z, cx1, y1, (40, 80, 0))
        for k in range(5):                                            # inductors and big capacitors
            u, v = cx0 + cw * (0.835 + 0.07 * (k % 3)), z + 0.45 + 0.9 * (k // 3); s = 0.24
            for q, col in ((s, (200, 235, 0)), (s * 0.72, (40, 60, 0)), (s * 0.5, (200, 235, 0)), (s * 0.28, (40, 60, 0))): d.ellipse([P(u - q), P(v - q), P(u + q), P(v + q)], fill=col)
    else:                                                             # a drop-in test die: rows of large pads and gratings
        R(x0, y0, x1, y1, (66, 70, 0)); rows = 9
        for j in range(rows):
            y = y0 + j * (y1 - y0) / rows; h = (y1 - y0) / rows
            for i in range(11): R(x0 + i * (x1 - x0) / 11 + 0.16, y + 0.14, x0 + (i + 1) * (x1 - x0) / 11 - 0.16, y + 0.92, (228, 235, 0))
            x = x0 + 0.1
            while x < x1 - 1.2: w_ = r.choice([0.8, 1.2, 1.9]); R(x, y + 1.05, min(x + w_, x1 - 0.1), y + h - 0.12, (r.choice([40, 90, 130, 170]), r.choice([110, 170, 220]), r.choice([0, 255]))); x += w_ + 0.12
    for k in range(9):                                                # process-control pads in the lanes
        t = 1.0 + k * 0.42; R(t, 0.0, t + 0.26, 0.07, (228, 240, 0)); R(0.0, t + 4, 0.07, t + 4.26, (228, 240, 0))
    a = np.asarray(im, np.float32); lum = rs.normal(0, 7, a.shape[:2]).astype(np.float32); a = a.copy(); a[..., 1] += lum
    p = os.path.join(TEX, "die_%d.png" % kind); Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(p); return p
die_p = [die_image(7, 0), die_image(19, 1)]
if A.tex_only: raise SystemExit

import bpy
from mathutils import Vector, Matrix, Quaternion
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def srgb(h): h = h.lstrip('#'); return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
def lin(h): return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in srgb(h)] + [1.0]
def sm(x): x = 0.0 if x < 0 else 1.0 if x > 1 else x; return x * x * (3 - 2 * x)
def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
def add_obj(name, verts, faces, mat=None, smooth=True):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces); me.update()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o
def loft(name, outline, prof, mat, cap=True):
    """Rings of a closed outline [(x, y, nx, ny)], each (inset, z) of prof; capped at both ends with flat faces."""
    n = len(outline); vs = [(x - nx * i, y - ny * i, z) for i, z in prof for x, y, nx, ny in outline]
    fc = [(k * n + i, (k + 1) * n + i, (k + 1) * n + (i + 1) % n, k * n + (i + 1) % n) for k in range(len(prof) - 1) for i in range(n)]
    o = add_obj(name, vs, fc, mat); o0 = None
    if cap:
        b = (len(prof) - 1) * n
        add_obj(name + "_top", vs[:n], [tuple(range(n))], mat, smooth=False); add_obj(name + "_bot", vs[b:b + n], [tuple(reversed(range(n)))], mat, smooth=False)
    return o
def rrect(cx, cy, sx, sy, r, seg=10):
    out = []
    for ox, oy, a0 in ((sx / 2 - r, sy / 2 - r, 0), (-sx / 2 + r, sy / 2 - r, 90), (-sx / 2 + r, -sy / 2 + r, 180), (sx / 2 - r, -sy / 2 + r, 270)):
        for k in range(seg + 1): a = math.radians(a0 + 90 * k / seg); out.append((cx + ox + r * math.cos(a), cy + oy + r * math.sin(a), math.cos(a), math.sin(a)))
    return out
def edge_prof(z1, z0, b, seg=5):
    """A slab's side with rounded edges of radius b, top first."""
    up = [(b - b * math.sin(math.pi / 2 * k / seg), z1 - b + b * math.cos(math.pi / 2 * k / seg)) for k in range(seg + 1)]
    return up + [(i, z0 + (z1 - z)) for i, z in reversed(up)]
def slab(name, cx, cy, sx, sy, z1, z0, r, b, mat): return loft(name, rrect(cx, cy, sx, sy, r), edge_prof(z1, z0, b), mat)
def lathe(name, x, y, prof, mat, n=96):
    return loft(name, [(x, y, -math.cos(2 * math.pi * k / n), -math.sin(2 * math.pi * k / n)) for k in range(n)], prof, mat)      # prof = (radius, z), top first

class G:
    """Small helper for shader arithmetic."""
    def __init__(s, N, L): s.N, s.L = N, L
    def put(s, v, sock):
        if hasattr(v, "is_output"): s.L.new(v, sock)
        else: sock.default_value = v
    def m(s, op, a, b=None, c=None):
        n = s.N.new("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b, c)):
            if v is not None: s.put(v, n.inputs[i])
        return n.outputs[0]
    def rng(s, v, a, b, c, d, smooth=False):
        n = s.N.new("ShaderNodeMapRange"); n.interpolation_type = 'SMOOTHSTEP' if smooth else 'LINEAR'; s.put(v, n.inputs[0])
        for i, q in enumerate((a, b, c, d)): n.inputs[i + 1].default_value = q
        return n.outputs[0]
    def mix(s, f, a, b, mode='MIX'):
        n = s.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; n.blend_type = mode; s.put(f, n.inputs[0]); s.put(a, n.inputs[6]); s.put(b, n.inputs[7]); return n.outputs[2]
    def noise(s, vec, scale, detail=2.0):
        n = s.N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; s.L.new(vec, n.inputs["Vector"]); return n.outputs["Fac"]
    def xyz(s, vec): n = s.N.new("ShaderNodeSeparateXYZ"); s.L.new(vec, n.inputs[0]); return n.outputs
    def vec(s, x, y, z=0.0):
        n = s.N.new("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)): s.put(v, n.inputs[i])
        return n.outputs[0]

# ── the wafer ────────────────────────────────────────────────────────────────
RW, TH = 0.150, 0.000775
EXCL = 0.0022                                                      # edge exclusion
PITCH_X, PITCH_Y = DW * MM, DH * MM
OFF = (0.0041, 0.0062)                                             # the grid's shift against the wafer's centre
# colours a film of a few hundred nanometres can return, kept to steel, teal, green, straw: the ring closes through grey, never through magenta
FILM = [(0.00, "#8fa3ab"), (0.13, "#4b8aa3"), (0.27, "#1b7a90"), (0.40, "#0f8a84"), (0.51, "#2f9670"), (0.61, "#8f9a4a"), (0.71, "#cf9c36"), (0.82, "#d6b67a"), (0.92, "#b4ada0"), (1.00, "#8fa3ab")]
def film_ramp(N, L, v):
    r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements
    while len(e) < len(FILM): e.new(0.5)
    for q, (p, h) in zip(e, FILM): q.position = p; q.color = lin(h)
    L.new(v, r.inputs[0]); return r.outputs[0]
SCAN = {}                                                          # the sockets the frame number drives
def wafer_mat():
    m, N, L, b = new_mat("wafer"); g = G(N, L)
    tc = N.new("ShaderNodeTexCoord"); P = tc.outputs["Object"]; X, Y, Z = g.xyz(P)
    geo = N.new("ShaderNodeNewGeometry"); Vx, Vy, Vz = g.xyz(geo.outputs["Incoming"])
    u, v = g.m('DIVIDE', g.m('ADD', X, OFF[0]), PITCH_X), g.m('DIVIDE', g.m('ADD', Y, OFF[1]), PITCH_Y)
    uv = g.vec(u, v); iu, iv = g.m('FLOOR', u), g.m('FLOOR', v)
    def tex(p):
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p); t.image.colorspace_settings.name = 'Non-Color'; t.extension = 'REPEAT'; L.new(uv, t.inputs[0]); return t.outputs[0]
    wn = N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '2D'; L.new(g.vec(iu, iv), wn.inputs["Vector"]); hsh = wn.outputs["Value"]
    fu, fv = g.m('FLOOR', g.m('DIVIDE', iu, 2.0)), g.m('FLOOR', g.m('DIVIDE', iv, 2.0))
    wf = N.new("ShaderNodeTexWhiteNoise"); wf.noise_dimensions = '2D'; L.new(g.vec(fu, fv), wf.inputs["Vector"]); fld = wf.outputs["Value"]
    test = g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', hsh, 0.52)), 0.028)                # a few drop-in test dies
    die = g.mix(test, tex(die_p[0]), tex(die_p[1])); sp = N.new("ShaderNodeSeparateColor"); L.new(die, sp.inputs[0]); FR, FG, FB = sp.outputs
    r_ = g.m('SQRT', g.m('ADD', g.m('MULTIPLY', X, X), g.m('MULTIPLY', Y, Y)))
    wob = g.m('MULTIPLY', g.m('SUBTRACT', g.noise(P, 60.0), 0.5), 0.0007)
    inside = g.rng(g.m('ADD', r_, wob), RW - EXCL - 0.00006, RW - EXCL + 0.00006, 1.0, 0.0)     # where the film was washed off the rim
    nd = g.m('SQRT', g.m('ADD', g.m('MULTIPLY', X, X), g.m('POWER', g.m('ADD', Y, RW), 2.0)))
    inside = g.m('MULTIPLY', inside, g.rng(nd, 0.0040, 0.00412, 0.0, 1.0))                       # and round the notch
    # film phase: the block, the exposure field, a slow bullseye and drift over the wafer, and the angle it is seen at
    slow = g.m('ADD', g.m('MULTIPLY', g.m('POWER', g.m('DIVIDE', r_, RW), 2.0), 0.22), g.m('MULTIPLY', g.noise(P, 11.0), 0.30))
    ph0 = g.m('ADD', g.m('ADD', g.m('MULTIPLY', FR, 0.34), slow), g.m('MULTIPLY', fld, 0.035))
    ph0 = g.m('SUBTRACT', ph0, g.m('MULTIPLY', Vz, 0.55))
    # the inspection line: it runs along Y at height HL over x = scan; d is the signed distance across it
    sv = N.new("ShaderNodeValue"); pw = N.new("ShaderNodeValue"); SCAN["x"], SCAN["p"] = sv.outputs[0], pw.outputs[0]
    d = g.m('SUBTRACT', X, sv.outputs[0]); HL = 0.040
    s_ = g.m('DIVIDE', d, g.m('SQRT', g.m('ADD', g.m('MULTIPLY', d, d), HL * HL)))              # sine of the angle the light arrives at
    ph = g.m('FRACT', g.m('ADD', g.m('ADD', ph0, 2.0), g.m('MULTIPLY', s_, g.rng(FB, 0.0, 1.0, 0.95, 0.70))))
    glow = film_ramp(N, L, ph)
    q = g.m('DIVIDE', d, 0.024); wide = g.m('DIVIDE', 1.0, g.m('POWER', g.m('ADD', 1.0, g.m('MULTIPLY', q, q)), 1.7))
    q2 = g.m('DIVIDE', d, 0.0014); core = g.m('EXPONENT', g.m('MULTIPLY', g.m('MULTIPLY', q2, q2), -1.0))
    amt = g.m('MULTIPLY', g.m('MULTIPLY', wide, inside), g.m('MULTIPLY', g.m('MULTIPLY', g.m('POWER', FG, 2.2), 1.25), pw.outputs[0]))
    amt = g.m('MULTIPLY', amt, g.rng(hsh, 0.0, 1.0, 0.90, 1.08))
    e1 = g.mix(1.0, glow, g.vec(amt, amt, amt), 'MULTIPLY')
    ck = g.m('MULTIPLY', g.m('MULTIPLY', core, pw.outputs[0]), g.m('ADD', g.m('MULTIPLY', g.m('MULTIPLY', FG, inside), 0.80), 0.04))
    e2 = g.mix(1.0, (0.86, 0.96, 1.0, 1.0), g.vec(ck, ck, ck), 'MULTIPLY')
    L.new(g.mix(1.0, e1, e2, 'ADD'), b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.6
    # what it mirrors: polished silicon, tinted by the film at rest
    rest = film_ramp(N, L, g.m('FRACT', g.m('ADD', ph0, 2.0)))
    rest = g.mix(1.0, rest, g.vec(*[g.rng(FG, 0.15, 0.95, 0.22, 1.0)] * 3), 'MULTIPLY')
    L.new(g.mix(inside, lin("#8d9193"), rest), b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 1.0
    L.new(g.m('ADD', g.m('MULTIPLY', inside, g.rng(FG, 0.2, 1.0, 0.10, 0.20)), 0.05), b.inputs["Roughness"])
    return m
def wafer_outline():
    """The rim with its notch: a 90 degree V, 1 mm deep, with a rounded root and rounded shoulders. The notch faces -Y."""
    pts = []; h = 0.00104; rr = 0.0009
    def dep(x):                                                    # how far the rim is cut in at x, soft minimum of the V and nothing
        a = h + rr * (math.sqrt(2) - 1) - math.sqrt(x * x + rr * rr) * 1.0; k = 0.00016
        return k * math.log(1 + math.exp(a / k)) if a / k < 50 else a
    xs = [math.radians(-1.2) + math.radians(2.4) * k / 240 for k in range(241)]
    n = 1600; xs += [math.radians(1.2) + (2 * math.pi - math.radians(2.4)) * k / n for k in range(1, n)]
    for a in xs:
        x, y = RW * math.sin(a), -RW * math.cos(a)
        if abs(a) < math.radians(1.25): y += dep(x) - 0.0
        pts.append((x, y))
    out = []; N_ = len(pts)
    for i in range(N_):
        (ax, ay), (bx, by) = pts[i - 1], pts[(i + 1) % N_]; tx, ty = bx - ax, by - ay; l = math.hypot(tx, ty); out.append((pts[i][0], pts[i][1], ty / l, -tx / l))
    return out
wm = wafer_mat()
half = [(0.42, 0.0), (0.30, -0.022), (0.20, -0.060), (0.11, -0.120), (0.045, -0.200), (0.010, -0.285), (0.0, -0.360)]
prof = [(i * MM, z * MM) for i, z in half] + [(i * MM, -TH - z * MM) for i, z in reversed(half)]
loft("wafer", wafer_outline(), prof, wm)

# ── other materials ──────────────────────────────────────────────────────────
def surf(name, col, rough, metallic=0.0, spec=0.5, scale=900.0, bump=0.00001, var=0.08, stretch=None, mott=0.12):
    m, N, L, b = new_mat(name); g = G(N, L); P = N.new("ShaderNodeTexCoord").outputs["Object"]
    if stretch:
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; L.new(P, mp.inputs[0]); Q = mp.outputs[0]
    else: Q = P
    fine, broad = g.noise(Q, scale, 3.0), g.noise(P, 55.0, 4.0)
    c = lin(col); L.new(g.mix(g.rng(broad, 0.3, 0.7, 0.0, 1.0), [v * (1 - mott) for v in c[:3]] + [1], [v * (1 + mott) for v in c[:3]] + [1]), b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = metallic; b.inputs["Specular IOR Level"].default_value = spec
    L.new(g.m('ADD', g.rng(broad, 0.35, 0.65, rough - var, rough + var), g.rng(fine, 0.3, 0.7, -var * 0.5, var * 0.5)), b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 1.0; bp.inputs["Distance"].default_value = bump; L.new(fine, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
sic = surf("silicon_carbide", "#1f2121", 0.33, spec=0.7, scale=1500.0, bump=0.000016)
peek = surf("peek", "#1a1714", 0.46, scale=1200.0)
steel = surf("steel", "#6d7072", 0.30, metallic=1.0, scale=260.0, bump=0.000002, stretch=(1.0, 14.0, 1.0))
black = surf("black_oxide", "#17181a", 0.32, metallic=0.6, spec=0.6, scale=900.0, bump=0.000004)
tin = surf("titanium_nitride", "#d6a02c", 0.20, metallic=1.0, scale=700.0, bump=0.0000012, var=0.05, mott=0.05)
hole = surf("hole", "#050505", 0.6)

# ── the robot's blade: a slim ceramic tongue under the wafer, with a sliding pin that presses into the notch ──────
ZB = -TH - 0.0017                                                 # its top face
slab("blade", 0.0, -0.170, 0.032, 0.250, ZB, ZB - 0.0030, 0.006, 0.0005, sic)
slab("slot", 0.0, -0.176, 0.0112, 0.054, ZB + 0.00004, ZB - 0.0008, 0.0055, 0.00003, hole)
slab("slide", 0.0, -0.1660, 0.0092, 0.030, ZB + 0.0010, ZB - 0.0006, 0.0042, 0.0003, steel)
for y in (-0.1600, -0.1715):                                       # cap screws with hex sockets
    lathe("screw", 0.0, y, [(0.0014, ZB + 0.00225), (0.0019, ZB + 0.00225), (0.0021, ZB + 0.0020), (0.0021, ZB + 0.0010)], black)
    n = 6; o = [(0.0, y, -math.cos(2 * math.pi * k / n + 0.3), -math.sin(2 * math.pi * k / n + 0.3)) for k in range(n)]
    loft("socket", o, [(0.00105, ZB + 0.00227), (0.00105, ZB + 0.0010)], hole)
PY = -RW + 0.00104 - 0.00215
lathe("pin", 0.0, PY, [(0.0002, 0.00195), (0.00085, 0.00192), (0.00118, 0.00180), (0.00138, 0.00155), (0.0015, 0.0012), (0.0015, -0.00125), (0.00158, -0.00135), (0.0022, -0.00140),
      (0.0024, -0.00155), (0.0024, ZB + 0.0010)], tin)
for sx in (-1, 1): slab("pad", sx * 0.0115, -0.1405, 0.0060, 0.0120, -TH, ZB, 0.0028, 0.0004, peek)      # what the wafer rests on

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False
    return o
NOTCH = Vector((0.0, -RW, 0.0))
area("key", (1.0, 0.74, 0.46), 1.5, 0.05, (-0.42, -0.30, 0.20), NOTCH, sy=0.05)                    # warm, low, from the left
area("fill", (0.62, 0.86, 0.90), 1.3, 0.5, (0.35, -0.75, 0.60), NOTCH, sy=0.3)                      # cool, from behind the lens
HL = 0.030                                                         # the inspection line itself, so that it also lights pin, rim and blade
line = area("line", (0.86, 0.96, 1.0), 1.0, 0.0020, (0, -0.02, HL), (0, -0.02, 0), sy=0.300); line.rotation_euler = (0, 0, 0); line.visible_glossy = False
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.0145, 0.0148, 1.0)

# ── camera ───────────────────────────────────────────────────────────────────
LENS, FSTOP, YAW, ROLL = 90.0, 5.6, math.radians(30), math.radians(-3.0)
HD, HC = 0.232, 0.060                                              # the lens: horizontal distance from the notch, height above the wafer
PITCH, PAN = math.radians(10.9), math.radians(2.6)                # how far the axis points down, and to the right of the notch
cam = bpy.data.cameras.new("cam"); cam.lens = LENS; cam.sensor_width = 36; cam.clip_start = 0.01
cam.dof.use_dof = True; cam.dof.aperture_fstop = FSTOP; cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yaw = YAW + math.radians(1.8) * math.sin(ph); hd = HD - 0.010 * push; hc = HC - 0.002 * push
    loc = NOTCH + Vector((-math.sin(yaw) * hd, -math.cos(yaw) * hd, hc))
    a = yaw + PAN; ax = Vector((math.sin(a) * math.cos(PITCH), math.cos(a) * math.cos(PITCH), -math.sin(PITCH)))
    rot = ax.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), ROLL)
    return loc, rot.to_euler(), (Vector((0.004, -RW + 0.0035, 0.0)) - loc).dot(ax)

# ── the cleanroom: large soft shapes, only ever seen out of focus or mirrored in the wafer ───────────────────────
C0 = cam_at(1)[0]; FWD = Vector((math.sin(YAW), math.cos(YAW), 0)); RGT = Vector((math.cos(YAW), -math.sin(YAW), 0))
def at(r, dp, up): p = C0 + RGT * r + FWD * dp; return Vector((p.x, p.y, up))
def glow(name, col, st):
    m, N, L, b = new_mat(name); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = lin(col); e.inputs[1].default_value = st; L.new(e.outputs[0], N["Material Output"].inputs["Surface"]); return m
def card(name, r, dp, up, w, h, mat, lean=0.0):
    c = at(r, dp, up); q = [c + RGT * (x * w / 2) + Vector((0, 0, z * h / 2)) + FWD * (lean * z) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return add_obj(name, q, [(0, 1, 2, 3)], mat, smooth=False)
def cab(name, r, dp, z0, w, h, dd, mat):
    v = [at(r + sx * w / 2, dp + sy * dd, z0 + sz * h) for sz in (0, 1) for sx, sy in ((-1, 0), (1, 0), (1, 1), (-1, 1))]
    return add_obj(name, v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], mat, smooth=False)
tool = surf("tool", "#586462", 0.5, scale=30.0); toold = surf("tool_dark", "#1c2423", 0.4, scale=30.0)
floor = surf("floor", "#5d6864", 0.25, scale=20.0)
add_obj("floor", [(-9, -9, -0.95), (9, -9, -0.95), (9, 9, -0.95), (-9, 9, -0.95)], [(0, 1, 2, 3)], floor, smooth=False)
cab("tool_l", -0.95, 2.3, -0.95, 1.10, 2.1, 0.8, tool); cab("tool_m", 0.22, 2.7, -0.95, 0.85, 1.9, 0.8, toold); cab("tool_r", 1.35, 2.4, -0.95, 1.1, 2.2, 0.8, tool)
white, amber = glow("panel", "#dcebf0", 5.0), glow("litho_bay", "#e9bf84", 0.85)
card("bay_window", -0.50, 2.28, -0.10, 0.42, 0.72, amber)            # the amber window of a lithography bay
card("tool_window", 0.98, 2.38, 0.15, 0.13, 1.30, white)
card("status", 0.52, 2.68, -0.16, 0.10, 0.34, glow("cool", "#a9c3c8", 0.42)); card("status2", 0.30, 2.68, -0.16, 0.05, 0.34, bpy.data.materials["cool"])
for k in range(4): card("ceiling", 0.1 + 0.05 * k, 3.0 + 1.1 * k, 1.15 + 0.25 * k, 2.4, 0.12, white, lean=0.35)
area("room", (0.84, 1.0, 0.98), 160.0, 2.4, at(0.0, 1.2, 2.2), at(0.0, 2.6, 0.0), sy=1.2)

# ── motion, keyed on every frame ─────────────────────────────────────────────
X0, X1, T0 = -0.055, 0.125, 0                                      # the line's path (m), its first frame
def scan(f):
    """Where the line is and how strong: one pass per loop at a constant speed, dark at both ends of the path."""
    t = ((f - 1 - T0) % NF) / NF
    return X0 + (X1 - X0) * t, sm(t / 0.07) * sm((1 - t) / 0.07)
LINE_W = 0.30
prev = None
def key(sock, v, f): sock.default_value = v; sock.keyframe_insert("default_value", frame=f)
for f in range(-5, NF + 8):                                        # keys well past both ends, so the curves round 1 and 301 are alike
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy()
    co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    x, p = scan(f); key(SCAN["x"], x, f); key(SCAN["p"], p, f)
    line.location.x = x; line.keyframe_insert("location", frame=f); line.data.energy = LINE_W * p; line.data.keyframe_insert("energy", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 8.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 4; cy.transmission_bounces = 2; cy.transparent_max_bounces = 4
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    t0 = time.time(); sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
