"""product-safety-bench, Blender Cycles: a child's wooden toy car held in a small steel fixture while a force gauge presses on its roof.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame:
  the test head comes down twice a loop. The brass tip meets the roof and stops; the head goes on for 7 mm, the plunger slides
  up into the gauge against its spring and the needle turns in proportion; the car settles 0.5 mm. Then it all lifts again;
  the camera drifts on one closed ellipse.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale: every number below is in millimetres (MM turns it into metres). The car: 116 mm long, painted beech. The gauge:
a 56 mm dial. The plate: 200 x 116 mm. The carton: 3 mm single-wall board with a real sine medium.
The brass tip is the only gold thing. The dial has plain ticks only. No letter, digit, mark or logo anywhere.
"""
import argparse, math, os, random, time
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300

import bpy
from mathutils import Vector, Matrix, Quaternion
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
MM = 0.001

# ── helpers ──────────────────────────────────────────────────────────────────
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
class G:
    """A small node-graph writer."""
    def __init__(s, name):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.N = s.m.node_tree.nodes; s.L = s.m.node_tree.links
        s.b = s.N["Principled BSDF"]; s.co = s.N.new("ShaderNodeTexCoord").outputs["Object"]
    def put(s, sock, v):
        if hasattr(v, "is_output"): s.L.new(v, sock)
        else: sock.default_value = v
    def set(s, **k):
        for n, v in k.items(): s.put(s.b.inputs[n.replace("_", " ")], v)
    def attr(s, n):
        a = s.N.new("ShaderNodeAttribute"); a.attribute_name = n; return a.outputs["Fac"]
    def noise(s, scale, detail=2.0, stretch=None, vec=None, rough=0.5):
        n = s.N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
        v = vec or s.co
        if stretch:
            mp = s.N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; s.L.new(v, mp.inputs[0]); v = mp.outputs[0]
        s.L.new(v, n.inputs["Vector"]); return n.outputs["Fac"]
    def ramp(s, x, a, b, c=0.0, d=1.0):
        r = s.N.new("ShaderNodeMapRange"); r.interpolation_type = 'SMOOTHSTEP'
        for i, v in enumerate((a, b, c, d)): r.inputs[i + 1].default_value = v
        s.put(r.inputs[0], x); return r.outputs[0]
    def math(s, op, a, b=0.0):
        n = s.N.new("ShaderNodeMath"); n.operation = op; s.put(n.inputs[0], a); s.put(n.inputs[1], b); return n.outputs[0]
    def mix(s, f, a, b):
        n = s.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def bump(s, h, strength, dist, prev=None):
        b = s.N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = dist
        s.L.new(h, b.inputs["Height"])
        if prev: s.L.new(prev, b.inputs["Normal"])
        return b.outputs[0]
def link(o, parent=None):
    sc.collection.objects.link(o)
    if parent: o.parent = parent
    return o
def empty(name, loc=(0, 0, 0), yaw=0.0, parent=None):
    o = bpy.data.objects.new(name, None); o.location = Vector(loc) * MM; o.rotation_euler = (0, 0, yaw); return link(o, parent)
def mesh(name, P, F, mats, parent=None, smooth=True, uv=None, attrs=None):
    """P: (n, 3) millimetres."""
    me = bpy.data.meshes.new(name); me.from_pydata((np.asarray(P, float).reshape(-1, 3) * MM).tolist(), [], F.tolist() if isinstance(F, np.ndarray) else F); me.update()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(m)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if uv is not None:
        li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li)
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32).reshape(-1, 2)[li].ravel())
    for k, a in (attrs or {}).items(): me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set("value", np.asarray(a, np.float32).ravel())
    return link(bpy.data.objects.new(name, me), parent)
BF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def boxes(name, items, mat, parent=None, bevel=0.0, seg=3, loc=None, rot=None):
    v, f = [], []
    for x0, x1, y0, y1, z0, z1 in items:
        n = len(v); v += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f += [tuple(n + i for i in q) for q in BF]
    o = mesh(name, v, f, mat, parent, smooth=bool(bevel))
    if bevel: b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel * MM; b.segments = seg; b.harden_normals = True
    if loc is not None: o.location = Vector(loc) * MM
    if rot is not None: o.rotation_euler = rot
    return o
def grid(name, fn, nu, nv, mat, parent=None, thick=0.0, wrap=False, attrs=None):
    """A surface: fn(U, V) -> (X, Y, Z, uvx, uvy), arrays, U and V in 0..1."""
    U, V = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1)); X, Y, Z, a, b = fn(U, V)
    i = np.arange((nu + 1) * (nv + 1)).reshape(nv + 1, nu + 1); F = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    o = mesh(name, np.stack(np.broadcast_arrays(X, Y, Z), -1), F, mat, parent, uv=np.stack(np.broadcast_arrays(a, b), -1), attrs=attrs)
    if thick: s = o.modifiers.new("t", 'SOLIDIFY'); s.thickness = thick * MM; s.offset = 0
    return o
AX = {'x': lambda u, c, s: (u, c, s), 'y': lambda u, c, s: (c, u, s), 'z': lambda u, c, s: (c, s, u)}
def lathe(name, prof, mat, parent=None, axis='z', seg=96, loc=(0, 0, 0), mod=None):
    """prof = [(along, radius)]; mod(along, angle, radius) -> radius lets a knurl or a thread be cut into it."""
    p = np.array(prof, float); a = np.linspace(0, 2 * math.pi, seg, endpoint=False); U, T = np.meshgrid(p[:, 0], a, indexing='ij'); R = np.repeat(p[:, 1:2], seg, 1)
    if mod: R = mod(U, T, R)
    P = np.stack(AX[axis](U, R * np.cos(T), R * np.sin(T)), -1); i = np.arange(len(p) * seg).reshape(len(p), seg); j = np.roll(i, -1, 1)
    F = np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)
    if axis == 'y': F = F[:, ::-1]
    o = mesh(name, P, F, mat, parent); o.location = Vector(loc) * MM; return o
def fil(prof, r, n=5):
    """Round every inner corner of a lathe profile with radius r (mm)."""
    out = [prof[0]]
    for a, b, c in zip(prof[:-2], prof[1:-1], prof[2:]):
        a, b, c = (np.array(q, float) for q in (a, b, c)); la, lc = np.linalg.norm(a - b), np.linalg.norm(c - b); k = min(r, la * .45, lc * .45)
        p0, p1 = b + (a - b) / la * k, b + (c - b) / lc * k
        out += [tuple((1 - t) ** 2 * p0 + 2 * t * (1 - t) * b + t * t * p1) for t in np.linspace(0, 1, n)]
    return out + [prof[-1]]
def dens(prof, step):
    out = []
    for a, b in zip(prof[:-1], prof[1:]):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step)); out += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    return out + [prof[-1]]
def knurl(n, u0, u1, depth, pitch):
    def f(U, T, R):
        q = np.clip(np.minimum(U - u0, u1 - U) / 0.6, 0, 1); a, b = T * n / (2 * math.pi), U / pitch
        tri = lambda x: np.abs((x % 1.0) * 2 - 1)
        return R - depth * q * np.maximum(1 - 2.2 * tri(a + b), 1 - 2.2 * tri(a - b)).clip(0, 1)
    return f
def thread(pitch, depth, u0, u1): return lambda U, T, R: R - depth * np.where((U > u0) & (U < u1), np.abs(((U / pitch - T / (2 * math.pi)) % 1.0) * 2 - 1), 0)
def rpoly(pts, n=9, grow=0.0):
    """[(x, y, r)] -> a closed outline with its corners rounded by true arcs."""
    out = []; m = len(pts); sg = 1.0 if sum(pts[i][0] * pts[(i + 1) % m][1] - pts[(i + 1) % m][0] * pts[i][1] for i in range(m)) > 0 else -1.0
    if grow:                                    # move every side outward by grow (inward if negative); convex corners gain radius, hollow ones lose it
        q = []
        for i in range(m):
            a, b, c = (np.array(pts[(i + k) % m][:2], float) for k in (-1, 0, 1)); d0, d1 = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b)
            n0, n1 = sg * np.array((d0[1], -d0[0])), sg * np.array((d1[1], -d1[0])); cr = sg * (d0[0] * d1[1] - d0[1] * d1[0])
            q.append((*(b + (n0 + n1) / (1 + n0 @ n1) * grow), max(0.25, pts[i][2] + (grow if cr > 0 else -grow))))
        pts = q
    for i in range(len(pts)):
        a, b, c = (np.array(pts[(i + k) % len(pts)][:2], float) for k in (-1, 0, 1)); r = pts[i][2]
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b); h = math.acos(float(np.clip(u @ v, -1, 1))) / 2
        t = r / math.tan(h); ct = b + (u + v) / np.linalg.norm(u + v) * r / math.sin(h); p, q = b + u * t - ct, b + v * t - ct
        a0 = math.atan2(p[1], p[0]); d = (math.atan2(q[1], q[0]) - a0 + math.pi) % (2 * math.pi) - math.pi
        out += [tuple(ct + r * np.array((math.cos(a0 + d * k / n), math.sin(a0 + d * k / n)))) for k in range(n + 1)]
    return out
def ext(name, loops, half, bev, mat, parent=None, plane='xz', loc=(0, 0, 0), res=6):
    """Corner lists [(x, y, r)], the first the outline, the rest holes, in the xz (or xy) plane, extruded half each way with a true round of bev."""
    from mathutils.geometry import delaunay_2d_cdt
    V, F = [], []; put = (lambda x, y, w: (x, -w, y)) if plane == 'xz' else (lambda x, y, w: (x, y, w)); caps = []
    for i, q in enumerate(loops):
        sg = -1 if i == 0 else 1; an = np.linspace(0, math.pi / 2, res + 1); rings = [(bev * (1 - math.sin(a)), half - bev + bev * math.cos(a)) for a in an]
        rings = rings + [(d, -w) for d, w in rings[::-1]]; base = len(V); n = 0
        for d, w in rings: o = rpoly(q, 10, sg * d if d > 1e-9 else 0.0); n = len(o); V += [put(x, y, w) for x, y in o]
        idx = base + np.arange(len(rings) * n).reshape(len(rings), n); nx = np.roll(idx, -1, 1)
        F += np.stack([idx[:-1], idx[1:], nx[1:], nx[:-1]], -1).reshape(-1, 4).tolist(); caps.append((rpoly(q, 10, sg * bev), idx[0], idx[-1]))
    P = [p for c in caps for p in c[0]]; top = np.concatenate([c[1] for c in caps]); bot = np.concatenate([c[2] for c in caps]); E, k = [], 0
    for c in caps: m = len(c[0]); E += [(k + t, k + (t + 1) % m) for t in range(m)]; k += m
    ov, _, tf, oi, _, _ = delaunay_2d_cdt([Vector(p) for p in P], E, [], 0, 1e-7)
    def inside(x, y): return sum(((P[a][1] > y) != (P[b][1] > y)) and x < (P[b][0] - P[a][0]) * (y - P[a][1]) / (P[b][1] - P[a][1]) + P[a][0] for a, b in E) % 2 == 1
    for t in tf:
        c = sum((ov[v] for v in t), Vector((0, 0))) / len(t)
        if inside(c.x, c.y): h = [oi[v][0] for v in t]; F += [[int(top[v]) for v in h], [int(bot[v]) for v in h[::-1]]]
    o = mesh(name, V, F, mat, parent); o.location = Vector(loc) * MM
    import bmesh
    b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data); b.free()
    w = o.modifiers.new("wn", 'WEIGHTED_NORMAL'); w.mode = 'FACE_AREA'; w.weight = 100; return o
def tube(name, pts, r, mat, parent=None, n=14, sub=10):
    """A round cable through the points (Catmull-Rom)."""
    p = [Vector(q) for q in pts]; p = [2 * p[0] - p[1]] + p + [2 * p[-1] - p[-2]]; c = []
    for i in range(1, len(p) - 2):
        for k in range(sub):
            t = k / sub; a, b, d, e = p[i - 1:i + 3]; c.append(0.5 * ((2 * b) + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t ** 3))
    c.append(p[-2]); V = []; up = Vector((0.13, 0.2, 1)).normalized()
    for i, q in enumerate(c):
        d = (c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]).normalized(); s = d.cross(up).normalized(); w = s.cross(d)
        V += [q + (s * math.cos(2 * math.pi * k / n) + w * math.sin(2 * math.pi * k / n)) * r for k in range(n)]
    i = np.arange(len(c) * n).reshape(len(c), n); j = np.roll(i, -1, 1)
    return mesh(name, [tuple(v) for v in V], np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4), mat, parent)

# ── generated images: kraft board, tape, the address label (written again on every run) ──────────────────────
from PIL import Image, ImageDraw, ImageFilter
TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex"); os.makedirs(TEX, exist_ok=True); FLUTE_MM = 6.6
def strokes(w, h, n, rng, lmin, lmax, wmax, lo, hi):
    """n short, slightly curved fibres on a mid-grey field (float, 0.5 = none)."""
    im = Image.new("L", (w, h), 128); d = ImageDraw.Draw(im)
    x, y, a = rng.uniform(0, w, n), rng.uniform(0, h, n), rng.normal(0, 0.9, n)
    ln, cv, wd, g = rng.uniform(lmin, lmax, n), rng.normal(0, 0.5, n), rng.randint(1, wmax + 1, n), rng.uniform(lo, hi, n)
    for i in range(n):
        ca, sa = math.cos(a[i]), math.sin(a[i]); cb, sb = math.cos(a[i] + cv[i]), math.sin(a[i] + cv[i]); q = ln[i] / 2
        d.line([(x[i], y[i]), (x[i] + ca * q, y[i] + sa * q), (x[i] + ca * q + cb * q, y[i] + sa * q + sb * q)], fill=int(g[i]), width=int(wd[i]))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(0.7)), np.float32) / 255.0
def clouds(w, h, cell, rng):
    s = rng.rand(int(h / cell) + 4, int(w / cell) + 4).astype(np.float32)
    im = Image.fromarray((s * 255).astype(np.uint8)).resize((w + int(3 * cell), h + int(3 * cell)), Image.BICUBIC)
    return np.asarray(im, np.float32)[:h, :w] / 255.0
def save_pair(name, col, hgt):
    cp, hp = os.path.join(TEX, name + "_col.png"), os.path.join(TEX, name + "_hgt.png")
    Image.fromarray(np.clip(col * 255, 0, 255).astype(np.uint8)).save(cp); Image.fromarray(np.clip(hgt * 255, 0, 255).astype(np.uint8)).save(hp)
    return cp, hp
def kraft(name, wmm, hmm, ppm, seed, base, flutes=True, fibre=1.0, spec=1.0):
    """Unbleached kraft liner: long fibres light and dark, cloudy formation, dark specks, faint flute washboarding."""
    w, h = int(wmm * ppm), int(hmm * ppm); rng = np.random.RandomState(seed); area_ = wmm * hmm
    fl = strokes(w, h, int(area_ * 2.6), rng, 0.8 * ppm, 3.4 * ppm, 2, 100, 160)
    fd = strokes(w, h, int(area_ * 0.16), rng, 0.6 * ppm, 2.6 * ppm, 2, 40, 90)
    big, mid = clouds(w, h, 34 * ppm, rng), clouds(w, h, 2.2 * ppm, rng); fine = rng.normal(0, 1, (h, w)).astype(np.float32)
    lum = 1 + fibre * (0.42 * (fl - 0.502) + 0.30 * np.minimum(0, fd - 0.49)) + 0.10 * (big - 0.5) + 0.09 * (mid - 0.5) + 0.012 * fine
    sp = Image.new("L", (w, h), 0); d = ImageDraw.Draw(sp)
    for _ in range(int(area_ * 0.02 * spec)):
        x, y, r = rng.uniform(0, w), rng.uniform(0, h), rng.uniform(0.05, 0.16) * ppm; d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=int(rng.uniform(60, 170)))
    lum *= 1 - 0.55 * np.asarray(sp.filter(ImageFilter.GaussianBlur(0.6)), np.float32) / 255
    hgt = 0.5 + 0.55 * (fl - 0.502) + 0.10 * (mid - 0.5) + 0.02 * fine
    if flutes:
        x = np.arange(w) / ppm; wb = (0.5 + 0.5 * np.cos(2 * math.pi * x / FLUTE_MM))[None, :] * (0.45 + 0.9 * clouds(w, h, 22 * ppm, rng))
        lum *= 1 - 0.030 * wb; hgt += 0.16 * wb - 0.08
    col = np.stack([base[k] / 255.0 * lum ** e for k, e in enumerate((0.92, 1.0, 1.12))], -1)
    return save_pair(name, col, hgt)
kraft_p = kraft("kraft", 200, 160, 8, 5, (158, 122, 84), fibre=1.7, spec=1.3)
paper_p = kraft("paper", 200, 200, 7, 9, (146, 116, 84), flutes=False, fibre=1.2, spec=0.8)
def label_image():
    """An address label: rows of equal upright strokes. No letters; nothing a scanner could read."""
    im = Image.new("RGB", (800, 560), (126, 124, 118)); d = ImageDraw.Draw(im); r = random.Random(4); K = (26, 26, 28)
    def row(x, y, x1, h):
        while x < x1:
            for _ in range(r.randint(2, 7)):
                d.rectangle([x, y, x + 4, y + h], fill=K); x += 12                                  # one height, one weight, one pitch: nothing that could pass for a letter
            x += 12
    row(50, 45, 330, 20); row(50, 80, 420, 20); d.rectangle([40, 125, 760, 129], fill=K)
    for k, w in enumerate((560, 640, 430)): row(60, 155 + 44 * k, w, 26)
    d.rectangle([40, 300, 760, 304], fill=K)
    for k, w in enumerate((690, 610, 690, 380)): row(60, 330 + 50 * k, w, 30)
    p = os.path.join(TEX, "label.png"); im.filter(ImageFilter.GaussianBlur(0.8)).save(p); return p
label_p = label_image()

# ── materials ────────────────────────────────────────────────────────────────
def img(g, p, data=False):
    t = g.N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(p); t.extension = 'REPEAT'
    if data: t.image.colorspace_settings.name = 'Non-Color'
    return t.outputs[0]
def nrm_axis(g, k):
    """|normal . axis| in the object's own frame: it finds the rounded edges."""
    s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.N.new("ShaderNodeTexCoord").outputs["Normal"], s.inputs[0]); return g.math('ABSOLUTE', s.outputs[k])
def up_dust(g, amt, scale=60):
    s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.N.new("ShaderNodeNewGeometry").outputs["Normal"], s.inputs[0])
    return g.math('MULTIPLY', g.math('MULTIPLY', g.ramp(s.outputs[2], 0.6, 0.98), g.ramp(g.noise(scale, 5), 0.35, 0.75)), amt)
def beech(g, dark="#6e543a", light="#8a7050", ax=(9, 190, 190)):
    gr = g.noise(1.0, 5, ax, rough=0.6); fl = g.ramp(g.noise(1.0, 1, (150, 1600, 1600)), 0.64, 0.72)
    return g.mix(g.math('MULTIPLY', fl, 0.45), g.mix(g.ramp(gr, 0.3, 0.7), lin(dark), lin(light)), lin("#5f3f22")), gr
def paint_mat(name, col):
    """Two coats of toy paint on beech: brush lines, softly worn to the wood along the rounded edges, dull where hands have been."""
    g = G(name); wood, gr = beech(g); ny = nrm_axis(g, 1)
    edge = g.math('MULTIPLY', g.ramp(ny, 0.45, 0.68), g.ramp(ny, 0.96, 0.80)); n = g.math('ADD', g.math('ADD', g.math('MULTIPLY', g.noise(75, 3), 0.40), g.math('MULTIPLY', g.noise(24, 2), 0.40)), g.math('MULTIPLY', g.noise(620, 3), 0.30))
    w = g.ramp(g.math('ADD', g.math('MULTIPLY', edge, 0.27), n), 0.835, 0.865)
    chip = g.ramp(g.math('ADD', g.noise(150, 3, rough=.6), g.math('MULTIPLY', g.noise(21, 1), 0.35)), 0.905, 0.92); w = g.math('MAXIMUM', w, chip)
    base = g.mix(g.math('MULTIPLY', g.ramp(g.noise(30, 4), 0.35, 0.7), 0.30), lin(col), [c * 0.62 for c in lin(col)[:3]] + [1]); br = g.noise(1.0, 2, (26, 1500, 1500))
    g.set(Base_Color=g.mix(w, g.mix(up_dust(g, 0.12), base, lin("#8d8a82")), wood), Specular_IOR_Level=0.45,
          Roughness=g.math('ADD', g.math('ADD', 0.30, g.math('MULTIPLY', w, 0.30)), g.math('MULTIPLY', g.ramp(g.noise(44, 4), 0.35, 0.7), 0.16)),
          Normal=g.bump(w, 0.6, -0.00012, g.bump(g.math('ADD', g.math('MULTIPLY', br, 0.6), g.math('MULTIPLY', gr, 0.6)), 0.35, 0.00005))); return g.m
def wood_mat(name, **k):
    g = G(name); c, gr = beech(g, **k); g.set(Base_Color=g.mix(g.math('MULTIPLY', g.ramp(g.noise(60, 4), 0.4, 0.75), 0.35), c, lin("#4a3522")), Roughness=g.ramp(gr, 0.2, 0.8, 0.38, 0.52), Normal=g.bump(gr, 0.3, 0.00006), Specular_IOR_Level=0.4); return g.m
def steel(name, col, rough, grain=(1, 1, 1), scale=2600.0, amt=0.10, bmp=0.10, stain=0.35):
    """Bare machined steel: a fine grain, oil and handling, a few dark stains, dust on what faces up."""
    g = G(name); gr = g.noise(scale, 2, grain); oil = g.ramp(g.noise(46, 4), 0.36, 0.68); st = g.math('MULTIPLY', g.ramp(g.noise(95, 5, rough=.65), 0.56, 0.72), stain)
    sc_ = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (1700, 60, 1700)), 0.70, 0.74), g.ramp(g.noise(40, 2), 0.45, 0.62))
    r = g.math('ADD', g.math('ADD', rough - 0.05, g.math('MULTIPLY', oil, 0.14)), g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', gr, 0.5), amt * 2), g.math('MULTIPLY', st, 0.25)))
    g.set(Metallic=1.0, Base_Color=g.mix(up_dust(g, 0.10), g.mix(st, g.mix(g.math('MULTIPLY', oil, 0.25), lin(col), lin("#6f6a62")), lin("#3a332c")), lin("#77736b")), Roughness=r,
          Normal=g.bump(sc_, 0.25, -0.00004, g.bump(gr, bmp, 0.00002))); return g.m
def cast(name, col, rough=0.42):
    """Painted casting: a fine shallow texture under the paint, rubbed at the edges, small knocks."""
    g = G(name); n = g.noise(240, 4, rough=.6); k = g.ramp(g.math('ADD', g.noise(130, 4, rough=.65), g.math('MULTIPLY', g.noise(18, 2), 0.3)), 0.86, 0.885)
    g.set(Base_Color=g.mix(k, g.mix(up_dust(g, 0.35), g.mix(g.math('MULTIPLY', g.ramp(g.noise(30, 4), .4, .7), .4), lin(col), [c * .6 for c in lin(col)[:3]] + [1]), lin("#77756f")), lin("#7c7f82")), Metallic=k,
          Roughness=g.math('ADD', rough - .06, g.math('MULTIPLY', g.ramp(g.noise(50, 4), .35, .7), 0.16)), Normal=g.bump(n, 0.35, 0.00012)); return g.m
def plain(name, col, rough, met=0.0, var=0.08, grain=0.0):
    g = G(name); g.set(Base_Color=lin(col), Metallic=met, Roughness=g.ramp(g.noise(70, 4), .35, .7, rough - var, rough + var))
    if grain: g.set(Normal=g.bump(g.noise(1500, 2), 0.4, grain))
    return g.m
def brass_mat():
    g = G("brass"); s = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, s.inputs[0]); t = g.ramp(g.noise(120, 3), 0.52, 0.8)
    dk = g.math('MULTIPLY', g.ramp(s.outputs[2], 0.0125, 0.0190), 0.40)                                      # tarnish gathers up by the collar; the end is kept bright by use
    ln = g.noise(1.0, 2, (60, 60, 5200))
    g.set(Metallic=1.0, Base_Color=g.mix(g.math('MAXIMUM', dk, g.math('MULTIPLY', t, 0.10)), lin("#dca243"), lin("#6d4413")), Emission_Color=lin("#dca243"), Emission_Strength=0.055, Roughness=g.math('ADD', 0.27, g.math('ADD', g.math('MULTIPLY', ln, 0.10), g.math('MULTIPLY', dk, 0.3))), Normal=g.bump(ln, 0.12, 0.00002)); return g.m
def board_mat(name, paths, rough=0.78, bmp=0.00016, k=1.0):
    g = G(name); c = img(g, paths[0]); g.set(Base_Color=g.mix(1 - k, c, (0, 0, 0, 1)) if k < 1 else c, Roughness=rough, Specular_IOR_Level=0.22, Normal=g.bump(img(g, paths[1], True), 1.0, bmp)); return g.m
def emit(name, col, s):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission")
    e.inputs[0].default_value = col; e.inputs[1].default_value = s; m.node_tree.links.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
def glass_mat():
    m = bpy.data.materials.new("glass"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"])
    t, gl, f, x = (N.new("ShaderNode" + n) for n in ("BsdfTransparent", "BsdfGlossy", "Fresnel", "MixShader")); gl.inputs["Roughness"].default_value = 0.06; f.inputs[0].default_value = 1.45
    for a, b in ((f.outputs[0], x.inputs[0]), (t.outputs[0], x.inputs[1]), (gl.outputs[0], x.inputs[2]), (x.outputs[0], N["Material Output"].inputs[0])): L.new(a, b)
    return m
PAINT = paint_mat("toy_paint", os.environ.get("CAR", "#1b4f5c")); BEECH = wood_mat("beech", ax=(150, 9, 150)); PEG = wood_mat("peg", dark="#6d4b2a", light="#94703f")
STEEL = steel("steel", "#a4a9ae", 0.30, (1, 0.02, 1)); TURNED = steel("turned", "#a8adb2", 0.25, (1, 0.03, 0.03), stain=0.2); PLATE = steel("plate", "#8b9095", 0.34, (0.02, 1, 1), stain=0.5)
BLUED = steel("blued", "#4a4d52", 0.36, stain=0.3); CAST = cast("cast", "#39444a"); RUBBER = plain("rubber", "#17181a", 0.62, grain=0.00006); BLACK = plain("black", "#08090a", 0.5); CABLE = plain("cable", "#121315", 0.45)
BRASS = brass_mat(); KRAFT = board_mat("kraft", kraft_p); KIN = board_mat("kraft_in", kraft_p, k=0.8); EDGE = plain("kraft_edge", "#6f5334", 0.9); PAPER = board_mat("paper", paper_p, rough=0.7, bmp=0.00008)
DIAL = plain("dial", "#0d0f11", 0.55, var=0.03); INK = plain("ink", "#dad6c8", 0.6, var=0.02)

# ── the bench and the fixture ────────────────────────────────────────────────
ZB = -26.0                                                                    # the bench top; z = 0 is where the wheels stand
g = G("bench"); sc1 = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (900, 14, 1)), 0.66, 0.71), g.ramp(g.noise(9, 3), 0.45, 0.65)); sc2 = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (16, 800, 1)), 0.67, 0.72), g.ramp(g.noise(7, 3), 0.5, 0.65))
s_ = g.math('MAXIMUM', sc1, sc2); du = g.ramp(g.noise(22, 5), 0.42, 0.75)
g.set(Base_Color=g.mix(g.math('MULTIPLY', s_, 0.55), g.mix(g.math('MULTIPLY', du, 0.35), lin("#1b2022"), lin("#3a3e3d")), lin("#7a7b77")), Roughness=g.math('ADD', 0.34, g.math('MULTIPLY', du, 0.22)), Normal=g.bump(g.noise(700, 2), 0.3, 0.00006, g.bump(s_, 0.3, -0.00005))); BENCH = g.m
boxes("bench", [(-900, 900, -400, 380, ZB - 30, ZB)], BENCH, bevel=3)
fx = [(-104, -0.1), (104, 0)]
SL = (-34, 34); hw = 58; segs = [(-hw, SL[0] - 5), (SL[0] + 5, SL[1] - 5), (SL[1] + 5, hw)]                 # two T-slots run along the plate
boxes("plate", [(-112, 112, a, b, -14, -3) for a, b in segs] + [(-112, 112, -hw, hw, ZB + 3, -13.9)], PLATE, bevel=1.0)
boxes("plate_feet", [(x, x + 18, y, y + 18, ZB, ZB + 3.2) for x in (-104, 86) for y in (-52, 34)], RUBBER)
boxes("pad", [(-54, 54, -31, 31, -3, 0.2)], RUBBER, bevel=0.8)
def hexbolt(x, y, z, r=6.2, turn=0.3, parent=None):
    lathe("washer", fil([(0, 3.4), (0, r + 3.4), (1.6, r + 3.4), (1.6, 3.4)], .4), TURNED, parent, loc=(x, y, z))
    o = ext("bolt", [[(r / .866 * math.cos(turn + k * math.pi / 3), r / .866 * math.sin(turn + k * math.pi / 3), 0.4) for k in range(6)]], 2.8, 0.7, BLUED, parent, 'xy', (x, y, z + 4.4), 3)
    lathe("bolt_socket", [(5.63, 0.01), (5.63, 3.0)], BLACK, parent, loc=(x, y, z - 1.2 + 2.85), seg=6)
# rear stop: an L of steel with a rubber face against the car's tail
ext("stop", [[(-101, -3, 1), (-62.5, -3, 1), (-62.5, 27, 2.5), (-74, 27, 4), (-74, 9, 5), (-101, 9, 2)]], 19, 0.9, STEEL)
boxes("stop_face", [(-62.6, -58.6, -15, 15, 9, 25)], RUBBER, bevel=1.0)
hexbolt(-88, 0, 9)
# front clamp: a block with a screw through it, a swivel pad on the car's nose, a knurled knob
SZ = 18.0
ext("clamp", [[(78, -3, 1), (118, -3, 1), (118, 8, 2), (100, 8, 5), (100, 31, 5), (82, 31, 5), (78, 26, 3)]], 17, 0.9, STEEL)
hexbolt(110, 0, 8, 4.6, 0.1)
th = lathe("clamp_screw", dens([(62, 4.6), (64, 5.0), (112, 5.0)], 0.22), TURNED, axis='x', seg=48, loc=(0, 0, SZ), mod=thread(1.6, 0.85, 65, 111))
lathe("swivel", fil([(58.3, 0.01), (58.3, 8.6), (62.6, 8.6), (64.4, 5.6), (65.5, 0.01)], .7), TURNED, axis='x', loc=(0, 0, SZ))
lathe("swivel_face", fil([(57.4, 0.01), (57.4, 8.0), (58.6, 8.0)], .5), RUBBER, axis='x', loc=(0, 0, SZ))
lathe("knob", dens(fil([(113, 0.01), (113, 7.5), (116, 7.5), (116, 12.4), (130, 12.4), (130, 5.0), (131, 0.01)], 1.0), 0.3), BLUED, axis='x', seg=360, loc=(0, 0, SZ), mod=knurl(40, 117, 129, 0.75, 2.2))

# ── the toy car ──────────────────────────────────────────────────────────────
ROOF, TX = 52.0, -9.0
car = empty("car")
body = [(-58, 8.5, 6), (58, 8.5, 6), (57, 29, 10), (29, 33, 16), (13, ROOF, 15), (-31, ROOF, 22), (-46, 33, 8), (-58, 29, 6)]
w1 = [(-3, 34, 2.5), (18.5, 34, 2.5), (9, 45, 3), (-3, 45, 2.5)]; w2 = [(-33.5, 34.5, 2.5), (-12, 34.5, 2.5), (-12, 45, 2.5), (-25.5, 45, 4)]   # at least 6.4 mm of wood round every window: two rounds of 3.2
ext("body", [body, w1, w2], 17.5, 3.2, PAINT, car, res=8)
for x in (-34, 34):
    lathe("axle", [(-27, 3), (27, 3)], PEG, car, 'y', 32, (x, 0, 15))
    for s in (-1, 1):
        q = lambda p: [(s * a, b) for a, b in p][::1]
        lathe("wheel", q(fil([(18.6, 3.2), (18.6, 12.6), (28.0, 12.6), (28.6, 10.0), (27.2, 8.6), (27.2, 3.2)], 1.1)), BEECH, car, 'y', 96, (x, 0, 15))
        lathe("tyre", q(fil([(19.0, 12.0), (19.0, 15.0), (27.6, 15.0), (27.6, 12.0)], 1.3)), RUBBER, car, 'y', 96, (x, 0, 15), mod=lambda U, T, R: R - 0.35 * (np.abs(np.abs(U) - 23.3) < 0.7) * (R > 14.5))
        lathe("hub", q([(26.8, 4.6)] + [(28.4 + 2.2 * math.sin(a), 4.8 * math.cos(a)) for a in np.linspace(0, math.pi / 2 - .01, 9)]), PEG, car, 'y', 48, (x, 0, 15))
for y in (-10.5, 10.5): lathe("lamp", [(56.0, 3.4)] + [(57.4 + 1.5 * math.sin(a), 3.5 * math.cos(a)) for a in np.linspace(0, math.pi / 2 - .01, 8)], BEECH, car, 'x', 40, (-0.4, y, 21))

# ── the stand and the gauge ──────────────────────────────────────────────────
CXY = (-93.0, 50.0); GY = math.radians(20)
boxes("stand_foot", [(-34, 34, -26, 30, ZB, ZB + 26)], CAST, bevel=5, loc=(CXY[0], CXY[1] + 22, 0)).location = (CXY[0] * MM, (CXY[1] + 34) * MM, 0)
CYL = (CXY[0], CXY[1] + 34); COLY = CYL[1]
lathe("column", [(ZB, 15), (330, 15)], TURNED, seg=96, loc=(CYL[0], COLY, 0))
head = empty("head"); HZ = 124.0                                              # the dial's centre when the head is up
gau = empty("gauge", (TX, 0, HZ), GY, head); DR = 28.0
lathe("case", fil([(9, 0.01), (9, DR - 4), (6, DR), (-9, DR), (-9, DR - 0.4)], 2.0), CAST, gau, 'y')
lathe("bezel", dens(fil([(-8.6, DR - 1), (-8.6, DR + 1.6), (-14.2, DR + 1.6), (-15.6, DR - 0.6), (-13.0, DR - 2.8), (-10.6, DR - 3.0)], 0.7), 0.4), TURNED, gau, 'y', 320, mod=knurl(110, -13.6, -9.2, 0.0, 9))
lathe("face", [(-10.8, 0.01), (-10.8, DR - 2)], DIAL, gau, 'y')
A0, A1 = math.radians(225), math.radians(-45); v, f = [], []
for k in range(51):
    a = A0 + (A1 - A0) * k / 50; big = k % 10 == 0; mid = k % 5 == 0; r1 = DR - 4.2; r0 = r1 - (5.4 if big else 3.9 if mid else 2.5); w = 0.42 if big else 0.27 if mid else 0.17
    c, s = math.cos(a), math.sin(a); n = len(v); v += [(c * r - s * q, -10.95, s * r + c * q) for r, q in ((r0, -w), (r1, -w), (r1, w), (r0, w))]; f.append((n, n + 1, n + 2, n + 3))
mesh("ticks", v, f, INK, gau, smooth=False)
arc = np.linspace(A0, A1, 121); r_ = DR - 4.0
mesh("arc", [(math.cos(a) * r, -10.95, math.sin(a) * r) for r in (r_, r_ + .28) for a in arc], [(i, i + 1, i + 122, i + 121) for i in range(120)], INK, gau, smooth=False)
needle = empty("needle", (0, 0, 0), 0, gau)
mesh("hand", [(-6.5, -12.0, -1.15), (0, -12.0, -0.9), (DR - 6.0, -12.0, -0.22), (DR - 6.0, -12.0, 0.22), (0, -12.0, 0.9), (-6.5, -12.0, 1.15)], [(0, 1, 2, 3, 4, 5)], INK, needle, smooth=False)
lathe("hub_n", fil([(-10.8, 3.0), (-12.8, 3.0), (-13.0, 0.01)], .5), BLUED, gau, 'y', 40)
lathe("glass", [(-13.4, 0.01), (-13.4, DR - 2.4)], glass_mat(), gau, 'y')
lathe("stem", fil([(-DR + 1.5, 6.4), (-DR - 4.5, 6.4), (-DR - 4.5, 7.6), (-DR - 9.0, 7.6), (-DR - 9.0, 3.4)], .5), TURNED, gau, loc=(0, 0, 0))
lathe("crown", fil([(DR - 1, 3.2), (DR + 4, 3.2), (DR + 4, 5.4), (DR + 9, 5.4), (DR + 9, 0.01)], .6), TURNED, gau)
probe = empty("probe", (TX, 0, ROOF))                                         # its origin is the very end of the tip
lathe("rod", [(18, 3.1), (60, 3.1)], TURNED, probe, seg=48)
tip = [(8.6 - 8.6 * math.cos(a), max(0.01, 8.6 * math.sin(a))) for a in np.linspace(0, math.pi / 2, 16)] + fil([(8.6, 8.6), (10.4, 8.6), (11.4, 6.6), (12.6, 6.6), (12.6, 8.2), (19.4, 8.2), (20.6, 6.6), (20.6, 3.0)], .6)[1:]
lathe("tip", dens(tip, 0.25), BRASS, probe, seg=288, mod=knurl(34, 13.2, 18.8, 0.6, 2.6))
# the arm from the gauge's back to the carriage on the column
bk = Vector((TX - math.sin(GY) * 9, math.cos(GY) * 9, 0)); en = Vector((CYL[0], COLY, 0)); dv = en - bk; ln_ = dv.length; yaw = math.atan2(dv.y, dv.x)
arm = empty("arm", (bk.x, bk.y, HZ), yaw, head)
ext("arm_b", [[(2, -9, 3), (ln_ - 10, -15, 4), (ln_ - 10, 15, 4), (2, 9, 3)]], 8, 2.2, CAST, arm)
lathe("mount", fil([(8.5, 0.01), (8.5, 13), (16, 13), (18, 10), (18, 0.01)], .8), CAST, gau, 'y')
lathe("carriage", fil([(-24, 15.2), (-24, 23), (24, 23), (24, 15.2)], 2.5), CAST, head, loc=(CYL[0], COLY, HZ)); 
for z in (-15, 15):
    lathe("lock", fil([(-31, 0.01), (-31, 4.6), (-26, 4.6), (-26, 6.5), (-22, 6.5)], .5), BLUED, head, 'y', 6 * 8, (CYL[0], COLY, HZ + z))
tube("lead", [(CYL[0] - 8, COLY - 20, HZ - 2), (CYL[0] - 22, COLY - 34, HZ - 10), (CYL[0] - 34, COLY - 30, HZ - 50), (CYL[0] - 48, COLY - 10, HZ - 100), (CYL[0] - 90, COLY + 20, ZB + 4), (CYL[0] - 200, COLY + 60, ZB + 3)], 2.6, CABLE)

# ── the carton it came in: x along its front, y away; open, its tape torn, packing paper pulled out ────────────
BW, BD_, BH = 172.0, 120.0, 92.0
box = empty("carton", (float(os.environ.get("BX", 66)), float(os.environ.get("BY", 92)), ZB), math.radians(12))
def tri(x): return np.abs((x % 1.0) * 2 - 1)
def board(name, o, eu, ev, lu, lv, uv0=(0, 0), bow=0.0, curl=0.0, seed=0):
    """Single-wall board: two liners and a sine medium. o corner, eu along the flutes' pitch, ev along the flutes, n = eu x ev outward."""
    o, eu, ev = (np.array(q, float) for q in (o, eu, ev)); n = np.cross(eu, ev); T = 3.0; r = np.random.RandomState(seed); ph = r.rand(4) * 6
    def P(u, v, h):
        b = bow * np.sin(math.pi * u / lu) * np.sin(math.pi * np.clip(v / lv, 0, 1)) + 0.4 * np.sin(u / 19 + ph[0]) * np.sin(v / 15 + ph[1]) + curl * (v / lv) ** 2
        vv = v + (v > lv * .98) * (0.35 * np.sin(u / 2.3 + ph[2]) * np.sin(u / 7.1 + ph[3]))
        q = o + u[..., None] * eu + vv[..., None] * ev + (h + b)[..., None] * n; return q[..., 0], q[..., 1], q[..., 2]
    for k, (h, m) in enumerate(((0.0, KRAFT), (-T, KIN))):
        grid(name + "_l%d" % k, lambda U, V: (*P(U * lu, V * lv, np.full_like(U, h)), uv0[0] + U * lu / 200, uv0[1] + V * lv / 160), 60, 40, m, box, thick=0.35)
    def med(U, V):
        s = np.sin(2 * math.pi * U * lu / FLUTE_MM); return (*P(U * lu, V * lv, -T / 2 + (T / 2 - .3) * np.sign(s) * np.abs(s) ** .8), U, V)
    grid(name + "_m", med, int(lu / FLUTE_MM * 14), 6, EDGE, box, thick=0.3)
board("front", (0, 0, 0), (1, 0, 0), (0, 0, 1), BW, BH, (0.02, 0.0), bow=1.6, seed=1)
board("right", (BW, 0, 0), (0, 1, 0), (0, 0, 1), BD_, BH, (0.3, 0.1), bow=1.2, seed=2)
board("left", (0, BD_, 0), (0, -1, 0), (0, 0, 1), BD_, BH, (0.5, 0.1), bow=1.2, seed=3)
board("back", (BW, BD_, 0), (-1, 0, 0), (0, 0, 1), BW, BH, (0.1, 0.2), seed=4)
def flap(name, o, eu, out, lu, lv, deg, **k):
    """A flap hinged at the top edge, folded deg down from straight up; its outer liner faces the way it falls."""
    a = math.radians(deg); board(name, o, eu, np.array(out, float) * math.sin(a) + np.array((0, 0, 1.0)) * math.cos(a), lu, lv, **k)
flap("f_front", (1, 0, BH + .6), (1, 0, 0), (0, -1, 0), BW - 2, 50, 118, uv0=(.02, .5), curl=2.0, seed=5)
flap("f_back", (BW - 1, BD_, BH + .6), (-1, 0, 0), (0, 1, 0), BW - 2, 58, 24, uv0=(.1, .4), curl=-3.0, seed=6)
flap("f_right", (BW, 1, BH + .6), (0, 1, 0), (1, 0, 0), BD_ - 2, 58, 58, uv0=(.4, .4), curl=2.5, seed=7)
flap("f_left", (0, BD_ - 1, BH + .6), (0, -1, 0), (-1, 0, 0), BD_ - 2, 58, 38, uv0=(.6, .3), curl=2.0, seed=8)
g = G("tape"); g.set(Base_Color=g.mix(g.ramp(g.noise(90, 3), .4, .7), lin("#63472a"), lin("#735434")), Roughness=0.60, Specular_IOR_Level=0.04, Normal=g.bump(g.noise(1.0, 3, (40, 260, 260)), 0.5, 0.0002)); TAPE = g.m
ft = math.radians(118); fv = np.array((0, -math.sin(ft), math.cos(ft))); fn_ = np.cross((1, 0, 0), fv)
def tape(U, V):
    """Pulled off one half of the lid: it still sticks to the front flap and hangs past its edge, torn and curling."""
    r = np.random.RandomState(3); rag = np.interp(U * 46, np.arange(0, 47, 1.0), r.uniform(-3, 3, 47)); L_ = 50 + 26 + (V > .97) * rag; x = 40 + U * 46; s = V * L_; over = np.clip(s - 49, 0, None)
    c = 0.032; ang = over * c; ds = np.where(over > 0, np.sin(ang) / c, 0) + np.minimum(s, 49); up = np.where(over > 0, (1 - np.cos(ang)) / c, 0)
    k = (-3.6 - up - 0.7 * np.maximum(0, np.sin(x / 5 + s / 9)) * (s > 30)); return x, fv[1] * ds + fn_[1] * k, BH + .6 + fv[2] * ds + fn_[2] * k, U, V
grid("tape", tape, 60, 90, TAPE, box, thick=0.12)
g = G("label"); g.set(Base_Color=img(g, label_p), Roughness=0.5, Specular_IOR_Level=0.3); LABEL = g.m
grid("label", lambda U, V: (22 + U * 62, -1.9 - 1.7 * np.sin(math.pi * (22 + U * 62) / BW) * np.sin(math.pi * (10 + V * 40) / BH) * 0 - 1.6 * np.sin(math.pi * (22 + U * 62) / BW), 8 + V * 40, U, V), 20, 14, LABEL, box, thick=0.1)
def crumple(name, base, lu, lv, seed, amp, cell, mat):
    """A sheet crushed and pulled open again: flat facets between straight creases (triangulated random points, two sizes)."""
    from mathutils.geometry import delaunay_2d_cdt
    r = np.random.RandomState(seed)
    def pts(c):
        nx, ny = max(2, int(lu / c)), max(2, int(lv / c)); gx, gy = np.meshgrid(np.arange(nx + 1) / nx, np.arange(ny + 1) / ny); j = r.uniform(-.42, .42, (2,) + gx.shape)
        gx = np.clip(np.where((gx > 0) & (gx < 1), gx + j[0] / nx, gx), 0, 1); gy = np.clip(np.where((gy > 0) & (gy < 1), gy + j[1] / ny, gy), 0, 1); return np.stack([gx.ravel() * lu, gy.ravel() * lv], 1)
    def tris(p): return np.array([f for f in delaunay_2d_cdt([Vector(q) for q in p.tolist()], [], [], 0, 1e-6)[2]], int)
    C = pts(cell); tc = tris(C); hc = r.uniform(-1, 1, (len(C), 3)); F_ = pts(cell / 4.6); D = np.zeros((len(F_), 3))
    for a, b, c in tc:                                                      # the small creases ride on the large facets
        A_, B_, C_ = C[a], C[b], C[c]; M_ = np.array([B_ - A_, C_ - A_]).T; w = np.linalg.solve(M_, (F_ - A_).T).T; ok = (w.min(1) > -1e-6) & (w.sum(1) < 1 + 1e-6)
        D[ok] = hc[a] + w[ok, :1] * (hc[b] - hc[a]) + w[ok, 1:] * (hc[c] - hc[a])
    D = (D + r.uniform(-.17, .17, D.shape)) * amp; X, Y, Z = base(F_[:, 0] / lu, F_[:, 1] / lv, D[:, 0], .45 * D[:, 1], .45 * D[:, 2])
    o = mesh(name, np.stack([X, Y, Z], 1), tris(F_), mat, box, smooth=False, uv=F_ / 200)
    b = o.modifiers.new("t", 'SOLIDIFY'); b.thickness = .12 * MM; return o
crumple("paper_in", lambda U, V, h, dx, dy: (10 + U * 148 + dx, 8 + V * 106 + dy, 74 + 36 * np.clip(np.sin(math.pi * U), 0, 1) ** .7 * np.clip(np.sin(math.pi * V), 0, 1) ** .7 + h), 210, 180, 2, 13, 36, PAPER)
def spill(U, V, h, dx, dy):
    """Pulled out over the left corner and down onto the bench."""
    s = V * 170; z = np.interp(s, [0, 40, 70, 150, 170], [98, 110, 98, 9, 4]); y = np.interp(s, [0, 40, 70, 150, 170], [60, 22, -8, -20, -44]); return -30 + U * 74 + dx - 10 * V, y - .6 * h + dy, np.maximum(z + .8 * h, 1.0)
if os.environ.get("SPILL", "1") == "1": crumple("paper_out", spill, 100, 190, 7, 11, 36, PAPER)

# ── behind: shelves of products waiting their turn, a bench lamp. Never in focus ──────────────────────────────
def soft(name, col, rough=.55, met=0.0): return plain(name, col, rough, met, .05)
SY = 760.0; back = empty("back", (0, 0, 0), math.radians(24))
frame_m = soft("rackm", "#5d666c", .4, .7); shelf_m = soft("shelfm", "#4a5054", .45, .3)
boxes("wall", [(-1600, 1600, SY + 420, SY + 440, -900, 1500)], soft("wallm", "#27343a", .8), back)
XS = (-960, -330, 420, 1050)
boxes("rack", [(x, x + 26, y, y + 26, -700, 900) for x in XS for y in (SY, SY + 330)], frame_m, back, 2)
LV = (-390.0, -96.0, 176.0)
boxes("shelves", [(XS[0], XS[-1] + 26, SY + 4, SY + 350, z - 24, z) for z in LV], shelf_m, back, 2)
cols = {"kr": soft("ckr", "#7d5e3f", .8), "bl": soft("cbl", "#2b4c60", .5), "rd": soft("crd", "#6e3127", .5), "gy": soft("cgy", "#6b6f70", .55), "gn": soft("cgn", "#38544a", .5), "dk": soft("cdk", "#24282b", .5)}
rb = random.Random(11); seq = ["kr", "bl", "kr", "gy", "rd", "kr", "gn", "dk", "kr", "bl", "gy", "kr", "rd"]; it = {k: [] for k in cols}; tp = []; pan = []; c = 0
for z in LV:
    x = XS[0] + 40
    while x < XS[-1] - 60:
        w, h, d = rb.uniform(90, 190), rb.uniform(80, 185), rb.uniform(120, 200)
        if any(abs(x + w / 2 - q - 13) < w / 2 + 16 for q in XS): x += 30; continue
        if z == LV[1] and -100 < x < 150: x += 30; continue                    # kept clear for the unboxed things below
        k = seq[c % len(seq)]; c += 1; y = SY + rb.uniform(15, 60); it[k].append((x, x + w, y, y + d, z, z + h))
        if k == "kr": tp.append((x + w / 2 - 16, x + w / 2 + 16, y - 1, y + d, z + h - 34, z + h + 1))
        else: pan.append((x + w * .16, x + w * .84, y - 1.2, y, z + h * .28, z + h * .72))                    # a plain printed panel on a retail box
        x += w + rb.uniform(8, 46)
for k, i in it.items(): boxes("bx_" + k, i, cols[k], back, 1.5)
boxes("bx_tape", tp, soft("btape", "#5e4329", .35), back); boxes("bx_panel", pan, soft("bpan", "#83827a", .6), back)
boxes("bx_x", [(-118, -14, SY + 40, SY + 190, LV[1], LV[1] + 150)], cols["rd"], back, 1.5); boxes("bx_xp", [(-104, -28, SY + 38.6, SY + 40, LV[1] + 48, LV[1] + 112)], bpy.data.materials["bpan"], back)
# a kettle and a stacking toy stand unboxed on the middle shelf
ke = (52, SY + 90, LV[1]); km = soft("kettle", "#6f767b", .32, 1.0)
lathe("kettle", fil([(0, 0.01), (0, 72), (22, 74), (24, 70), (120, 56), (168, 44), (176, 30), (182, 9), (196, 9), (198, 0.01)], 5), km, back, loc=ke); tube("k_handle", [(48, 0, 160), (88, 0, 158), (104, 0, 110), (92, 0, 50), (66, 0, 36)], 9, cols["dk"], back).location = Vector(ke) * MM
tube("k_spout", [(-52, 0, 110), (-76, 0, 140), (-88, 0, 160)], 11, km, back).location = Vector(ke) * MM
for k, (r, cn) in enumerate(((50, "rd"), (43, "bl"), (36, "gn"), (29, "gy"))): lathe("ring%d" % k, [(14 + 26 * k + 13 * math.sin(a), r - 13 + 13 * math.cos(a)) for a in np.linspace(-math.pi / 2, math.pi / 2, 13)], cols[cn], back, loc=(128, SY + 50, LV[1]))
lathe("ring_ball", [(112 - 15 * math.cos(a), 15 * math.sin(a) + .01) for a in np.linspace(0, math.pi, 13)], cols["rd"], back, loc=(128, SY + 50, LV[1]))
# the bench lamp: an enamel shade with a frosted bulb in it, on a jointed arm
LP = Vector((-318, 330, 92)); lmp = empty("lamp", LP); lmp.rotation_euler = (math.radians(-50), math.radians(14), 0)
lathe("shade", fil([(66, 12), (62, 24), (20, 40), (-34, 74), (-36, 74)], 3), soft("shade", "#25403f", .4), lmp)
g = G("enamel"); g.set(Base_Color=lin("#4f4a3c"), Roughness=0.45, Emission_Color=(1.0, 0.60, 0.30, 1), Emission_Strength=g.ramp(g.noise(9, 1), .3, .7, .05, .07)); g.m.cycles.emission_sampling = 'NONE'
lathe("shade_in", [(-36, 74), (-34, 72.5), (20, 38), (58, 23)], g.m, lmp)
lathe("socket", fil([(58, 0.01), (58, 17), (30, 17), (28, 13)], 1), soft("socket", "#1a1b1c", .5), lmp)
lathe("bulb", [(2 - 19 * math.cos(a) * (1.0 if a < 1.6 else 1.9), 18 * math.sin(a) + .01) for a in np.linspace(0, 2.6, 20)], emit("bulb", (1.0, 0.56, 0.24, 1), 1.1), lmp)
tube("larm", [LP + Vector((-22, 8, 62)), LP + Vector((-60, 20, 90)), LP + Vector((-170, 40, 40)), LP + Vector((-250, 60, -60))], 6, frame_m, sub=4)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx * MM; l.size_y = sy * MM; l.specular_factor = spec
    o = bpy.data.objects.new(name, l); link(o); o.location = Vector(loc) * MM
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
K = lambda n, d: float(os.environ.get(n, d))
area("key", (1.0, 0.80, 0.58), K("KEY", 7.8), 170, 170, (-330, -330, 380), (0, 0, 45))
area("fill", (0.72, 0.87, 1.0), K("FILL", 3.0), 420, 420, (520, -330, 260), (20, 0, 50))
area("rim", (0.78, 0.90, 1.0), K("RIM", 4.0), 120, 300, (150, 420, 400), (0, 0, 60))
area("shelf_l", (1.0, 0.76, 0.52), K("SHL", 9.0), 110, 110, (-300, 560, 300), (-200, 860, 60))
area("shelf_c", (0.66, 0.84, 1.0), K("SHC", 15.0), 1500, 200, (0, 420, 900), (-150, 900, 60))
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.015, 0.018, 1.0)

# ── motion and camera ────────────────────────────────────────────────────────
GAP, PRESS, GIVE, NC = 8.0, 7.0, 0.5, 150
def sm(x): x = min(1.0, max(0.0, x)); return x * x * x * (x * (6 * x - 15) + 10)
def travel(f):
    """How far the head has come down, mm: up for 0.7 s, down in 1.7 s, held 0.7 s, up in 1.7 s."""
    t = ((f - 1) % NC) / NC; return (GAP + PRESS + GIVE) * (sm((t - 0.07) / 0.35) - sm((t - 0.58) / 0.35))
def state(f):
    d = travel(f); over = max(0.0, d - GAP); q = over / (PRESS + GIVE); return d, GIVE * q, PRESS * q       # head, how far the car settles, how far the spring is compressed
cam = bpy.data.cameras.new("cam"); cam.lens = K("LENS", 85); cam.sensor_width = 36; cam.clip_start = 0.02
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = K("FSTOP", 5.6); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = 0.3
co = link(bpy.data.objects.new("cam", cam)); sc.camera = co
AIM = Vector((K("AX", 20), 0, K("AZ", 66.5))); FOC = Vector((TX + 6, -16, 60)); AZ0, EL0, DIST = math.radians(K("AZI", 24)), math.radians(K("ELE", 9)), K("DIST", 735)
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; a = AZ0 + math.radians(1.9) * math.sin(p); e = EL0 + math.radians(0.5) * math.cos(p); d = DIST - 12 * math.cos(p)
    loc = AIM + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * d; ax = (AIM - loc).normalized()
    return loc * MM, ax.to_track_quat('-Z', 'Y').to_euler(), (FOC - loc).dot(ax) * MM
prev = None
for f in range(-4, NF + 7):                                                 # past both ends, so the curves' end handles never reach a rendered frame
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    d, give, comp = state(f); head.location.z = -d * MM; car.location.z = -give * MM; probe.location.z = (ROOF + GAP - d + comp) * MM
    needle.rotation_euler = (0, -(A0 + math.radians(-208) * comp / PRESS), 0)
    for o, p in ((head, "location"), (car, "location"), (probe, "location"), (needle, "rotation_euler")): o.keyframe_insert(p, frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False         # must stay off: kept data lit the moving gauge wrongly in every frame but the first of a run
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.015; cy.adaptive_min_samples = min(A.samples, 24)
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.transparent_max_bounces = 4
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.seed = A.seed; cy.use_light_tree = False
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
if A.border:
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = [float(v) for v in A.border.split(",")]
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
