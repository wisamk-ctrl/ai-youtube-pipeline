"""processor-tray, Blender Cycles: trays of finished processors half drawn out of a smoke-grey anti-static bag.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Every moving thing is a function of the frame number, keyed on every
frame, so any frame renders the same in any chunk and frame 301 is frame 1:
  a soft, hand-sized inspection lamp glides over the trays, away and back, so that the lids light up row after row;
  the camera makes a small closed drift.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --tex-only: write the lid drawings and stop.

Real-world scale (metres): matrix trays with the outline of the usual thick carrier tray (322.6 x 135.9 mm, 10.2 mm stacking
pitch), 3 x 8 pockets; 35 x 35 mm packages with a nickel-plated stepped lid. One part lies face down and shows its gold
contacts: the only gold. The marks on the lids are invented strokes: no letter, digit or logo anywhere.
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

# ── drawings: the laser marks on the lids (four serials side by side) and the wear of handling ───────────────────
from PIL import Image, ImageDraw, ImageFilter
PL, PPMM, NVAR = 27.0, 40, 4                                       # the lid's flat top in mm, pixels per mm, variants
def ticks(d, r, x, y, h, groups):
    """One engraved line: groups of plain upright strokes, all one weight, on one baseline and one pitch. Only their heights differ."""
    p, w = 0.74 * PPMM, 8; x, y, h = x * PPMM, y * PPMM, h * PPMM
    for k in groups:
        last = None
        for _ in range(k):
            a = r.choice([q for q in (0.0, 0.0, 0.34, 0.62) if q != last or q == 0.0]); last = a
            d.rectangle([round(x), round(y + h * a), round(x) + w - 1, round(y + h)], fill=255); x += p
        x += p
def marks():
    n = int(PL * PPMM); im = Image.new("L", (n * NVAR, n), 0)
    for v in range(NVAR):
        t = Image.new("L", (n, n), 0); d = ImageDraw.Draw(t); c = random.Random(5); r = random.Random(100 + v)
        ticks(d, c, 2.9, 5.4, 1.9, (4, 6, 4))                        # the same on every part
        ticks(d, c, 2.9, 9.2, 1.45, (7, 3, 5)); ticks(d, r, 2.9, 12.2, 1.45, (5, 8))
        ticks(d, r, 2.9, 22.2, 1.45, (3, 7, 4))                      # serial
        s, q, w = 0.68, 7, 0.40; x0, y0 = 18.5, 18.4                # a square of separate dots, a few left out and never two side by side: no code, no figure
        out = set()
        for i, j in r.sample([(i, j) for i in range(q) for j in range(q) if 0 < i + j < 2 * q - 2], 30):
            if len(out) < 9 and not any((i + a, j + b) in out for a in (-1, 0, 1) for b in (-1, 0, 1)): out.add((i, j))
        for i in range(q):
            for j in range(q):
                if (i, j) not in out: d.rectangle([(x0 + i * s) * PPMM, (y0 + j * s) * PPMM, (x0 + i * s + w) * PPMM - 1, (y0 + j * s + w) * PPMM - 1], fill=255)
        d.ellipse([2.6 * PPMM, 24.6 * PPMM, 3.2 * PPMM, 25.2 * PPMM], fill=255)       # the corner mark: a plain dot
        im.paste(t, (v * n, 0))
    p = os.path.join(TEX, "marks.png"); im.filter(ImageFilter.GaussianBlur(0.8)).save(p); return p
def wear():
    """R: hairline scratches   G: glove smears.  Tiles, 60 mm across."""
    n, r = 2048, random.Random(11); k = n / 60.0
    s = Image.new("L", (n, n), 0); d = ImageDraw.Draw(s)
    def seg(pts, col, w):
        for ox in (-n, 0, n):
            for oy in (-n, 0, n): d.line([(x + ox, y + oy) for x, y in pts], fill=col, width=w)
    for _ in range(150):
        x, y, a, l = r.random() * n, r.random() * n, r.gauss(0.5, 0.9), r.choice([2, 3, 5, 9, 16]) * k; c = r.uniform(-0.25, 0.25)
        seg([(x + math.cos(a + c * t / 8) * l * t / 8, y + math.sin(a + c * t / 8) * l * t / 8) for t in range(9)], r.randint(50, 210), r.choice([1, 1, 2]))
    g = np.zeros((n // 4, n // 4), np.float32); m = n // 4; yy, xx = np.mgrid[0:m, 0:m].astype(np.float32)
    for _ in range(16):                                            # smears: long soft ovals with a streaky inside
        cx, cy, a = r.random() * m, r.random() * m, r.uniform(0, math.pi); u = (xx - cx + m / 2) % m - m / 2; v = (yy - cy + m / 2) % m - m / 2
        p, q = u * math.cos(a) + v * math.sin(a), -u * math.sin(a) + v * math.cos(a); L_, W_ = r.uniform(40, 95), r.uniform(18, 38)
        g += np.exp(-(p / L_) ** 4 - (q / W_) ** 2) * (0.75 + 0.25 * np.sin(q * r.uniform(0.35, 0.6) + 2 * np.sin(p * 0.02))) * r.uniform(0.35, 1.0)
    g = Image.fromarray(np.uint8(np.clip(g, 0, 1) * 255)).resize((n, n), Image.BICUBIC)
    p = os.path.join(TEX, "wear.png"); Image.merge("RGB", (s.filter(ImageFilter.GaussianBlur(0.6)), g, Image.new("L", (n, n), 0))).save(p); return p
MARKS, WEAR = marks(), wear()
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

class Mesh:
    """Collects slabs into one mesh, a material for each."""
    def __init__(s): s.v, s.f, s.mi, s.sm, s.mats = [], [], [], [], []
    def mat(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)
    def rings(s, outline, prof, mat, mat_top=None):
        n, b, k = len(outline), len(s.v), len(prof); i0 = s.mat(mat); it = s.mat(mat_top or mat)
        vs = [(x - nx * i, y - ny * i, z) for i, z in prof for x, y, nx, ny in outline]; s.v += vs
        for r in range(k - 1):
            for i in range(n): s.f.append((b + r * n + i, b + (r + 1) * n + i, b + (r + 1) * n + (i + 1) % n, b + r * n + (i + 1) % n)); s.mi.append(i0); s.sm.append(True)
        for ring, m, rev in ((0, it, False), (k - 1, i0, True)):
            c = len(s.v); s.v += vs[ring * n:(ring + 1) * n]; q = tuple(range(c, c + n)); s.f.append(q[::-1] if rev else q); s.mi.append(m); s.sm.append(False)
    def slab(s, x0, x1, y0, y1, z0, z1, mat, r=0.4, b=0.25, seg=3, bs=3, mat_top=None):       # all in mm
        o = rrect((x0 + x1) / 2 * MM, (y0 + y1) / 2 * MM, (x1 - x0) * MM, (y1 - y0) * MM, r * MM, seg)
        s.rings(o, edge_prof(z1 * MM, z0 * MM, b * MM, bs), mat, mat_top)
    def done(s, name):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f)
        for m in s.mats: me.materials.append(m)
        me.polygons.foreach_set("material_index", s.mi); me.polygons.foreach_set("use_smooth", s.sm); me.update(); return me
def put(name, me, loc, rot=(0, 0, 0), col=(0, 0, 0, 1)):
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; o.color = col; return o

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
# ── materials ────────────────────────────────────────────────────────────────
def tray_mat():
    """Carbon-filled moulding compound: near black, a fine moulded grain, pale scuffs, a little dust."""
    m, N, L, b = new_mat("tray"); g = G(N, L); P = N.new("ShaderNodeNewGeometry").outputs["Position"]
    grain, broad, scuff = g.noise(P, 2600.0, 0.0), g.noise(P, 38.0, 2.0), g.noise(P, 210.0, 3.0)
    k = g.m('MULTIPLY', g.rng(scuff, 0.56, 0.74, 0.0, 1.0, True), 0.5)
    c = g.mix(g.rng(broad, 0.3, 0.7, 0.0, 1.0), lin("#1b1c1d"), lin("#262829")); L.new(g.mix(k, c, lin("#4a4c4c")), b.inputs["Base Color"])
    L.new(g.m('ADD', g.rng(broad, 0.3, 0.7, 0.36, 0.50), g.m('MULTIPLY', k, 0.2)), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 0.55
    bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = 0.000022; L.new(grain, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); return m
def lid_mat(top):
    """Brushed nickel plate. On the flat top also the laser marks, hairlines and glove smears. Object colour: r, g shift the wear, b the serial."""
    m, N, L, b = new_mat("nickel_top" if top else "nickel"); g = G(N, L); P = N.new("ShaderNodeTexCoord").outputs["Object"]; X, Y, Z = g.xyz(P)
    oi = N.new("ShaderNodeObjectInfo"); sp = N.new("ShaderNodeSeparateColor"); L.new(oi.outputs["Color"], sp.inputs[0]); r1, r2, r3 = sp.outputs
    off = g.vec(g.m('ADD', g.m('MULTIPLY', X, 1.0), g.m('MULTIPLY', r1, 0.9)), g.m('ADD', g.m('MULTIPLY', Y, 0.022), r2), r1)      # brushed along Y
    brush = g.noise(off, 2600.0, 1.0); wide = g.noise(off, 900.0, 1.0)
    base = g.mix(g.rng(wide, 0.3, 0.7, 0.0, 1.0), lin("#aeaaa3"), lin("#bcb8b1")); rough = g.m('ADD', g.rng(wide, 0.3, 0.7, 0.195, 0.24), g.rng(brush, 0.25, 0.75, -0.035, 0.035))
    b.inputs["Metallic"].default_value = 1.0
    if top:
        def tex(p, vec, ext):
            t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p); t.image.colorspace_settings.name = 'Non-Color'; t.extension = ext; L.new(vec, t.inputs[0]); return t.outputs[0]
        U, V = g.m('ADD', g.m('DIVIDE', X, PL * MM), 0.5), g.m('ADD', g.m('DIVIDE', Y, PL * MM), 0.5)
        mk = tex(MARKS, g.vec(g.m('DIVIDE', g.m('ADD', U, g.m('FLOOR', g.m('MULTIPLY', r3, NVAR - 0.001))), float(NVAR)), V), 'EXTEND')
        we = N.new("ShaderNodeSeparateColor"); L.new(tex(WEAR, g.vec(g.m('ADD', g.m('DIVIDE', X, 0.060), g.m('MULTIPLY', r1, 7.3)), g.m('ADD', g.m('DIVIDE', Y, 0.060), g.m('MULTIPLY', r2, 5.7))), 'REPEAT'), we.inputs[0]); scr, sme = we.outputs[0], we.outputs[1]
        base = g.mix(g.m('MULTIPLY', mk, 0.92), base, lin("#2e2d2c"))
        rough = g.m('ADD', g.m('ADD', rough, g.m('MULTIPLY', mk, 0.30)), g.m('ADD', g.m('MULTIPLY', sme, 0.085), g.m('MULTIPLY', scr, 0.10)))
        L.new(g.rng(mk, 0.0, 1.0, 1.0, 0.35), b.inputs["Metallic"])
        h = g.m('SUBTRACT', g.m('MULTIPLY', brush, 0.35), g.m('ADD', g.m('MULTIPLY', scr, 1.3), g.m('MULTIPLY', mk, 0.8)))
    else: h = g.m('MULTIPLY', brush, 0.35)
    L.new(base, b.inputs["Base Color"]); L.new(rough, b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = 0.0000022; L.new(h, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"]); return m
def film_mat():
    """Metal-coated shielding film: smoke grey, neutral, half see-through; glossier where it turns away from the eye."""
    m, N, L, b = new_mat("film"); g = G(N, L); P = N.new("ShaderNodeNewGeometry").outputs["Position"]
    b.inputs["Base Color"].default_value = lin("#747879"); b.inputs["Metallic"].default_value = 0.9
    L.new(g.rng(g.noise(P, 60.0, 1.0), 0.3, 0.7, 0.17, 0.29), b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = 0.00012; L.new(g.noise(P, 260.0, 1.0), bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (0.58, 0.60, 0.60, 1)
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.35; at_ = N.new("ShaderNodeAttribute"); at_.attribute_name = "hem"
    f = g.m('ADD', g.rng(lw.outputs["Facing"], 0.0, 1.0, FILM_MIN, FILM_MAX), g.m('MULTIPLY', at_.outputs["Fac"], 0.35))
    mx = N.new("ShaderNodeMixShader"); L.new(f, mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(b.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs["Surface"]); return m
FILM_MIN, FILM_MAX = 0.34, 0.72
tray_m, nick, nick_t, film = tray_mat(), lid_mat(False), lid_mat(True), film_mat()
subs = surf("substrate", "#1c2a25", 0.34, scale=1400.0, bump=0.000004, var=0.05)
glue = surf("adhesive", "#0c0c0c", 0.5)
capm = surf("capacitor", "#4a3b30", 0.4); solder = surf("solder", "#a5a7a8", 0.3, metallic=1.0)
gold = surf("gold_contacts", "#dc9c2c", 0.28, metallic=1.0, scale=1500.0, bump=0.0000015, var=0.05, mott=0.07)

# ── the tray ─────────────────────────────────────────────────────────────────
TX, TY, WALL, COLS, ROWS, PITCH_Z = 135.9, 322.6, 4.2, 3, 8, 10.2
CX, CY = (TX - 2 * WALL) / COLS, (TY - 2 * WALL) / ROWS; LEDGE, HOLE = 5.0, 28.5
def pocket(c, r): return -TX / 2 + WALL + (c + 0.5) * CX, WALL + (r + 0.5) * CY                    # centre, mm; the tray's near end is y = 0
def tray_mesh():
    M = Mesh(); t = tray_m; hx = TX / 2 - 0.7
    M.slab(-hx, -hx + WALL, 0, TY, 1.6, 10.0, t, 1.6, 0.35); M.slab(hx - WALL, hx, 0, TY, 1.6, 10.0, t, 1.6, 0.35)
    M.slab(-hx, hx, 0, WALL, 1.62, 9.98, t, 1.6, 0.35); M.slab(-hx, hx, TY - WALL, TY, 1.62, 9.98, t, 1.6, 0.35)
    M.slab(-hx + 1.3, -hx + 3.4, 1.3, TY - 1.3, 0, 2.0, t, 0.5, 0.2); M.slab(hx - 3.4, hx - 1.3, 1.3, TY - 1.3, 0, 2.0, t, 0.5, 0.2)      # the foot that nests in the tray below
    M.slab(-hx + 1.3, hx - 1.3, 1.3, 3.4, 0, 2.0, t, 0.5, 0.2)
    for sx in (-1, 1):                                             # a flange along the top and ribs down the outside
        a, b_ = sorted((sx * (hx - 0.3), sx * TX / 2)); M.slab(a, b_, 2.0, TY - 2.0, 7.9, 9.4, t, 0.3, 0.25)
        n = 26
        for k in range(n + 1):
            y = 6 + k * (TY - 12) / n; M.slab(a, b_ - 0.0 if sx > 0 else b_, y - 0.9, y + 0.9, 2.4, 8.3, t, 0.3, 0.2, 2, 2)
    for k in range(11): x = -hx + 6 + k * (2 * hx - 12) / 10; M.slab(x - 0.9, x + 0.9, -0.6, 0.6, 2.4, 9.2, t, 0.3, 0.2, 2, 2)
    # floor: strips round the openings
    e = [-hx + 2] + [v for c in range(COLS) for v in (pocket(c, 0)[0] - HOLE / 2, pocket(c, 0)[0] + HOLE / 2)] + [hx - 2]
    for i in range(0, len(e), 2): M.slab(e[i], e[i + 1], 2, TY - 2, 3.4, LEDGE, t, 0.3, 0.2)
    e = [2] + [v for r in range(ROWS) for v in (pocket(0, r)[1] - HOLE / 2, pocket(0, r)[1] + HOLE / 2)] + [TY - 2]
    for i in range(0, len(e), 2): M.slab(-hx + 2, hx - 2, e[i], e[i + 1], 3.41, LEDGE - 0.01, t, 0.3, 0.2)
    # ribs between the pockets, with taller guides at the corners and a notch at the middle for the pick-up tool
    xs = [-TX / 2 + WALL + c * CX for c in range(COLS + 1)]; ys = [WALL + r * CY for r in range(ROWS + 1)]
    for i, x in enumerate(xs):
        w = 1.9 if 0 < i < COLS else 1.0
        for r in range(ROWS):
            y = ys[r]; M.slab(x - w, x + w, y, y + 13.2, LEDGE - 0.2, 7.3, t, 0.5, 0.3); M.slab(x - w, x + w, y + CY - 13.2, y + CY, LEDGE - 0.2, 7.3, t, 0.5, 0.3)
            for yy in (y + 5.0, y + CY - 9.6): M.slab(x - w - 0.75, x + w + 0.75, yy, yy + 4.6, LEDGE - 0.2, 8.5, t, 0.7, 0.55)
    for j, y in enumerate(ys):
        w = 0.95
        M.slab(-hx + 2, hx - 2, y - w, y + w, LEDGE - 0.2, 6.9, t, 0.4, 0.3)
        for c in range(COLS):
            for xx in (xs[c] + 6.2, xs[c] + CX - 11.4): M.slab(xx, xx + 5.2, y - w - 0.55, y + w + 0.55, LEDGE - 0.2, 8.3, t, 0.6, 0.5)
    return M.done("tray")
# ── the part: substrate, adhesive, stepped lid, small capacitors ─────────────
PK = 35.0
def part_mesh(under):
    M = Mesh(); h = PK / 2
    M.slab(-h, h, -h, h, 0, 1.25, subs, 0.5, 0.08); M.slab(-15.1, 15.1, -15.1, 15.1, 1.2, 1.42, glue, 2.0, 0.05)
    M.slab(-15.6, 15.6, -15.6, 15.6, 1.40, 2.25, nick, 2.2, 0.16, 6)
    o = rrect(0, 0, PL * MM, PL * MM, 1.9 * MM, 8)
    cove = [(-0.45 + 0.45 * math.sin(math.pi / 2 * k / 4), 2.24 + 0.45 - 0.45 * math.cos(math.pi / 2 * k / 4)) for k in range(5)]
    M.rings(o, [(i * MM, z * MM) for i, z in [(0.42, 3.95), (0.26, 3.94), (0.12, 3.88), (0.03, 3.76), (0.0, 3.6)] + cove[::-1]], nick, nick_t)
    for k in range(9):                                             # decoupling capacitors down two sides
        y = -11.2 + k * 2.8
        if k in (4,): continue
        M.slab(-16.95, -16.15, y - 0.42, y + 0.42, 1.25, 1.75, capm, 0.05, 0.05, 1, 1)
        for s_ in (-1, 1): M.slab(-16.97, -16.13, y + s_ * 0.62 - 0.22, y + s_ * 0.62 + 0.22, 1.25, 1.77, solder, 0.06, 0.05, 1, 1)
    if under:                                                      # the land side: contact pads round a bay of capacitors
        p = 1.27; n = 26
        for i in range(n):
            for j in range(n):
                u, v = (i - (n - 1) / 2) * p, (j - (n - 1) / 2) * p
                if max(abs(u), abs(v)) < 5.2 or (i < 2 and j < 2) or (i, j) in ((n - 1, 0), (0, n - 1)): continue
                M.slab(u - 0.36, u + 0.36, v - 0.36, v + 0.36, -0.06, 0.02, gold, 0.16, 0.025, 2, 1)
        for i in range(4):
            for j in range(3):
                u, v = -3.45 + i * 2.3, -2.9 + j * 2.9; M.slab(u - 0.42, u + 0.42, v - 0.42, v + 0.42, -0.5, 0.0, capm, 0.05, 0.05, 1, 1)
                for s_ in (-1, 1): M.slab(u - 0.44, u + 0.44, v + s_ * 0.62 - 0.2, v + s_ * 0.62 + 0.2, -0.52, 0.0, solder, 0.06, 0.05, 1, 1)
    return M.done("part_under" if under else "part")
tray_me, part_me, under_me = tray_mesh(), part_mesh(False), part_mesh(True)

NT = 4; TOP = (NT - 1) * PITCH_Z                                   # trays in a stack; height of the top tray's foot
HERO, GOLD = (1, 2), (2, 2)                                        # (column, row) of the sharp part and of the one that lies face down
def stack(name, ox, oy, n, rot, seed, gold_at=None):
    """A stack of trays with its top one full. ox, oy in mm."""
    r = random.Random(seed); R_ = Matrix.Rotation(rot, 4, 'Z'); O = Matrix.Translation((ox * MM, oy * MM, 0)) @ R_
    for k in range(n):
        j = Matrix.Translation((r.uniform(-0.35, 0.35) * MM, r.uniform(-0.5, 0.5) * MM, k * PITCH_Z * MM)); o = put("%s_tray%d" % (name, k), tray_me, (0, 0, 0)); o.matrix_world = O @ j
    top = O @ j
    for row in range(ROWS):
        for c in range(COLS):
            x, y = pocket(c, row); dx, dy = r.gauss(0, 0.28), r.gauss(0, 0.28); tx, ty, tz = r.gauss(0, 0.0045), r.gauss(0, 0.0045), r.gauss(0, 0.007)
            col = (r.random(), r.random(), r.random(), 1.0); dead = gold_at == (c, row)
            if dead: loc, e = Matrix.Translation((x * MM, (y + 0.3) * MM, (LEDGE + 2.25) * MM)), Matrix.Rotation(math.pi, 4, 'Y') @ Matrix.Rotation(0.022, 4, 'Z') @ Matrix.Rotation(0.006, 4, 'X')
            else:
                loc = Matrix.Translation(((x + dx) * MM, (y + dy) * MM, (LEDGE + PK / 2 * (abs(tx) + abs(ty))) * MM)); e = Matrix.Rotation(tz, 4, 'Z') @ Matrix.Rotation(tx, 4, 'X') @ Matrix.Rotation(ty, 4, 'Y')
            o = put("%s_part_%d_%d" % (name, c, row), under_me if dead else part_me, (0, 0, 0), col=col); o.matrix_world = top @ loc @ e
stack("a", 0, 0, NT, 0.0, 4, GOLD)
stack("b", -178, -46, NT - 1, 0.012, 9)

# ── the bag: film pulled back over the far half of the stack, lying slack beside it ──────────────────────────────
def crinkle(x, y, seed, n, amp, wr, lr, box, along=0.0, spread=1.6):
    """Creased film: many straight, sharp-backed folds of limited length, added up. x, y in mm."""
    r = np.random.RandomState(seed); h = np.zeros_like(x)
    for _ in range(n):
        cx, cy, a = r.uniform(box[0], box[1]), r.uniform(box[2], box[3]), along + r.normal(0, spread); w, l = r.uniform(*wr), r.uniform(*lr)
        u = (x - cx) * np.cos(a) + (y - cy) * np.sin(a); v = -(x - cx) * np.sin(a) + (y - cy) * np.cos(a); v = v + 0.004 * r.uniform(-1, 1) * u * np.abs(u) / 3
        ridge = np.exp(-(np.sqrt(v * v + 0.16) - 0.4) / w); h += r.choice([-1, 1], p=[0.4, 0.6]) * r.uniform(0.3, 1) * amp * (w / wr[1]) ** 0.7 * ridge * np.exp(-(u / l) ** 4)
    return h
def ss(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)
SEAM_R, SEAM_L, END = 118.0, -92.0, 440.0
def mouth(x): return BAG_Y + 0.16 * (x - 20) + 7 * np.sin(x * 0.045 + 0.6) + 3 * np.sin(x * 0.13)
BAG_Y = 128.0
def bag():
    nx, ny = 420, 420; zt = TOP + 10.0
    U, V = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny) ** 1.15); X = SEAM_L + (SEAM_R - SEAM_L) * U; m = mouth(X); Y = m + (END - m) * V
    box = (SEAM_L, SEAM_R, BAG_Y - 20, 360); d = Y - m
    big = crinkle(X, Y, 1, 60, 7.0, (6, 20), (25, 80), box, 0.3, 1.0); fine = crinkle(X, Y, 2, 340, 1.7, (1.5, 6), (6, 30), box, 0.0, 1.8)
    over = zt + 2.0 + 2.2 * np.cos((X) / 43.0) + 9.0 * np.exp(-d / 34.0) * (0.7 + 0.5 * np.sin(X * 0.055 + 1.0))         # rests on the parts' tray, gapes at the mouth
    hx = TX / 2
    fr = ss((X - hx) / (SEAM_R - hx)); fl = ss((-hx - X) / (-hx - SEAM_L)); side = 1 - (1 - fr) * (1 - fl)
    z = over * (1 - side) + 1.5 * side + (big + fine) * (0.35 + 0.65 * np.clip(side * 1.6, 0, 1) + 0.35 * np.exp(-d / 40.0))
    z = z * (1 - ss((Y - TY - 8) / 70)) + 2.0 * ss((Y - TY - 8) / 70)
    lo = np.where((np.abs(X) < hx + 1.5) & (Y > -2) & (Y < TY + 2), zt + 0.35, 0.8)
    q = z - lo; z = lo + np.where(q > 1.5, q, 1.5 * np.exp(np.minimum(q, 1.5) / 1.5 - 1))      # pressed against what is under it, never through it
    P = np.stack([X, Y, z], -1).reshape(-1, 3) * MM; idx = np.arange(nx * ny).reshape(ny, nx)
    f = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    o = add_obj("bag_top", P.tolist(), f.tolist(), film); at_ = o.data.attributes.new("hem", 'FLOAT', 'POINT'); at_.data.foreach_set("value", np.exp(-(d / 1.0) ** 2).reshape(-1).astype(np.float32))
    # the under sheet, on the bench
    nx, ny = 260, 260; U, V = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 1, ny)); X = SEAM_L + (SEAM_R - SEAM_L) * U; m = mouth(X) - 26 - 8 * np.sin(X * 0.03); Y = m + (END - m) * V; d = Y - m
    z = 0.9 + crinkle(X, Y, 5, 160, 2.2, (2, 9), (8, 45), box, 0.4, 1.6) * np.clip((np.abs(X) - hx) / 12, 0, 1); z = np.maximum(z, 0.25 + 0.2 * np.sin(X * 0.4) ** 2); z = np.where(np.abs(X) < hx, 0.0, z)
    P = np.stack([X, Y, z], -1).reshape(-1, 3) * MM; idx = np.arange(nx * ny).reshape(ny, nx); f = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    f = f[(np.abs(X.reshape(-1)[f]) > hx - 4).any(1)]                                      # nothing is seen under the trays
    o = add_obj("bag_under", P.tolist(), f.tolist(), film); at_ = o.data.attributes.new("hem", 'FLOAT', 'POINT'); at_.data.foreach_set("value", np.exp(-(d / 1.0) ** 2).reshape(-1).astype(np.float32))
bag()

# ── camera ───────────────────────────────────────────────────────────────────
LENS, FSTOP, YAW, ROLL = 80.0, 5.0, math.radians(27), math.radians(2.0)
DIST, ELEV = 0.345, math.radians(24)
hx_, hy_ = pocket(*HERO); HEROP = Vector((hx_ * MM, hy_ * MM, (TOP + LEDGE + 3.95) * MM))
AIM = HEROP + Vector((0.013, 0.012, 0.0))                          # the middle of the picture; the sharp part sits left of it and below
cam = bpy.data.cameras.new("cam"); cam.lens = LENS; cam.sensor_width = 36; cam.clip_start = 0.01
cam.dof.use_dof = True; cam.dof.aperture_fstop = FSTOP; cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    yaw = YAW + math.radians(1.9) * math.sin(ph); el = ELEV - math.radians(0.7) * push; ds = DIST - 0.014 * push
    loc = AIM + Vector((math.sin(yaw) * math.cos(el), -math.cos(yaw) * math.cos(el), math.sin(el))) * ds
    ax = (AIM - loc).normalized(); rot = ax.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), ROLL)
    return loc, rot.to_euler(), (HEROP + Vector((0, -0.003, 0)) - loc).dot(ax)
C0 = cam_at(1)[0]

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False
    return o
area("key", (1.0, 0.70, 0.42), 5.0, 0.16, (-0.60, 0.10, 0.27), HEROP, sy=0.10)                     # warm, low, from the left
area("fill", (0.70, 0.87, 0.92), 4.2, 0.4, (0.80, -0.22, 0.26), (0.07, 0.10, 0.02), sy=0.3)                      # cool, from behind the lens on the right
area("rim", (0.72, 0.88, 0.93), 1.3, 0.5, (0.45, 0.95, 0.40), (0.05, 0.2, 0.04), sy=0.16)           # cool, from behind, along the bag and the tray's edges
lamp = area("lamp", (0.90, 0.97, 1.0), 1.0, 0.150, (0, 0, 0.3), (0, 0, 0), sy=0.034)              # the gliding inspection lamp
lamp.data.spread = math.radians(110)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.0165, 0.017, 1.0)
LAMP_Z, LAMP_W = 0.115, 0.055
def lamp_at(f):
    """The lamp stands where the lids of the row it is over send it into the lens: away and back once a loop, at rest at both ends."""
    t = 0.5 - 0.5 * math.cos(2 * math.pi * (f - 1) / NF); y = (pocket(0, 0)[1] - 22 + t * (pocket(0, 5)[1] + 10 - pocket(0, 0)[1] + 22)) * MM
    T = Vector((HEROP.x, y, HEROP.z)); d = Vector((T.x - C0.x, T.y - C0.y, 0)); k = (LAMP_Z - T.z) / (C0.z - T.z)
    P = T + d * k; P.z = LAMP_Z
    e = LAMP_W * (0.11 + 0.75 * sm((t - 0.33) / 0.30)) * (1.0 - 0.38 * sm((t - 0.55) / 0.45))      # held back over the nearest parts and over the film
    return P, (T - P).to_track_quat('-Z', 'Y').to_euler(), e

# ── the room and the bench: only ever seen out of focus ──────────────────────
FWD = Vector((-math.sin(YAW), math.cos(YAW), 0)); RGT = Vector((math.cos(YAW), math.sin(YAW), 0))
def at(r, dp, up): p = C0 + RGT * r + FWD * dp; return Vector((p.x, p.y, up))
def cab(name, r, dp, z0, w, h, dd, mat):
    v = [at(r + sx * w / 2, dp + sy * dd, z0 + sz * h) for sz in (0, 1) for sx, sy in ((-1, 0), (1, 0), (1, 1), (-1, 1))]
    return add_obj(name, v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], mat, smooth=False)
bench = surf("bench", "#4d5253", 0.30, metallic=0.85, scale=260.0, bump=0.000004, stretch=(1.0, 0.05, 1.0), var=0.06)
wall = surf("wall", "#46524f", 0.5, scale=20.0); dark = surf("dark", "#1b2222", 0.4, scale=20.0)
add_obj("bench", [(-1.2, -0.6, 0), (1.2, -0.6, 0), (1.2, 1.05, 0), (-1.2, 1.05, 0)], [(0, 1, 2, 3)], bench, smooth=False)
cab("wall_l", -0.9, 2.2, -1, 1.2, 2.4, 0.5, wall); cab("wall_m", 0.15, 2.5, -1, 0.8, 2.4, 0.5, dark); cab("wall_r", 1.2, 2.2, -1, 1.2, 2.4, 0.5, wall)

def glow(name, col, st):
    m, N, L, b = new_mat(name); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = lin(col); L.new(e.outputs[0], N["Material Output"].inputs["Surface"]); g = G(N, L)
    X, Y, Z = g.xyz(N.new("ShaderNodeTexCoord").outputs["Generated"]); u = N.new("ShaderNodeUVMap"); x, y, _ = g.xyz(u.outputs[0])      # fades to nothing at its edges
    w = g.m('MULTIPLY', g.m('SINE', g.m('MULTIPLY', x, math.pi)), g.m('SINE', g.m('MULTIPLY', y, math.pi))); L.new(g.m('MULTIPLY', g.m('MULTIPLY', w, w), st), e.inputs[1]); return m
def card(name, r, dp, up, w, h, mat, lean=0.0):
    c = at(r, dp, up); q = [c + RGT * (x * w / 2) + Vector((0, 0, z * h / 2)) + FWD * (lean * z) for x, z in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    o = add_obj(name, q, [(0, 1, 2, 3)], mat, smooth=False); uv = o.data.uv_layers.new(name="UVMap")
    for i, c_ in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))): uv.data[i].uv = c_
    return o
card("warm_wall", -0.75, 2.1, 0.75, 1.5, 1.5, glow("warm", "#e6d8c6", 0.32))       # what the resting lids mirror: a warm wall on the left,
card("cool_wall", 0.75, 2.1, 0.90, 1.6, 1.6, glow("cool", "#b4cfd6", 0.60))        # a cool one on the right,
card("mid_wall", -0.08, 2.05, 0.68, 0.8, 0.8, glow("mid", "#d3d8d6", 2.9))          # and one between them that keeps the sharp part readable while the lamp is away

# ── motion, keyed on every frame ─────────────────────────────────────────────
prev = pl = None
for f in range(-5, NF + 8):                                        # keys well past both ends, so the curves round 1 and 301 are alike
    loc, rot, fd = cam_at(f); lp, lr_, en = lamp_at(f)
    if prev: rot.make_compatible(prev); lr_.make_compatible(pl)
    prev, pl = rot.copy(), lr_.copy()
    co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; lamp.location = lp; lamp.rotation_euler = lr_
    for o in (co, lamp): o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
    lamp.data.energy = en; lamp.data.keyframe_insert("energy", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 8.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.04; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 1; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.transparent_max_bounces = 6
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
