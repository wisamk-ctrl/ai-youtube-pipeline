"""laptop-model-test, Blender Cycles: a laptop left running a test on an engineer's desk late in the evening.

The screen compares two blocks of cells, expected (left, always there) against actual (right, filling row by row); a few that
differ turn muted amber, and a plain line under them settles. Lamp light from the left, blue evening behind. No people.
Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything that moves is a pure function of the
frame number:
  - the actual cells and the line arrive one after another (frames 4..286), then clear within 8 frames and start again;
  - faint steam rises from the mug (two noise layers, each reset only while it is invisible);
  - the camera drifts on one closed ellipse.
Gold appears once: the brass mechanical pencil on the notebook.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.

Units are metres, at real size. The desk top is z = 0, x to the right, y away from the sitter. No texture files, logos or letters.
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
    def lathe(s, prof, mat, seg=48, edge=None, caps=True):
        a = np.arange(seg) * TAU / seg; v = [(r * math.cos(t), r * math.sin(t), z) for z, r in prof for t in a]; e = [x for x in (edge or [0] * len(prof)) for _ in a]
        s.add(v, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(prof) - 1) for k in range(seg)] + ([tuple(range(seg))[::-1], tuple(range((len(prof) - 1) * seg, len(prof) * seg))] if caps else []), mat, edge=e)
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
rad = math.radians; T3 = lambda x, y, z=0.0: Matrix.Translation((x, y, z)); RX = lambda a: Matrix.Rotation(rad(a), 4, 'X'); RY = lambda a: Matrix.Rotation(rad(a), 4, 'Y'); RZ = lambda a: Matrix.Rotation(rad(a), 4, 'Z')

# ── the screen: maps painted once, a clock value drives what has arrived ──────
SWM, SHM = 289.0, 181.0                                                     # millimetres of lit panel
CP, NC, NRW, GX0, GX1, GY = 9.6, 11, 11, 31.0, 151.0, 25.0                   # cell pitch, columns, rows, left edge of both blocks, top
PX0, PX1, PY0, PY1 = 31.0, 256.0, 141.0, 171.0                              # the line plot
T_FIRST, T_LAST = 4, 286                                                    # frames in which cells arrive
def screen_maps():
    k = 9; w, h = int(SWM * k), int(SHM * k); r = random.Random(17); mm = lambda *v: tuple(int(round(q * k)) for q in v)
    st = Image.new("RGB", (w, h), (15, 19, 23)); ds = ImageDraw.Draw(st); rv = Image.new("RGB", (w, h), (0, 0, 0)); dr = ImageDraw.Draw(rv)
    ar = np.zeros((h, w), np.float32); bd = np.zeros((h, w), np.float32); br = np.zeros((h, w), np.float32)
    g = np.random.default_rng(5); f = g.random((NRW + 2, NC + 2)); f = (f[:-2, 1:-1] + f[2:, 1:-1] + f[1:-1, :-2] + f[1:-1, 2:] + 2.6 * f[1:-1, 1:-1]) / 6.6; lv = np.argsort(np.argsort(f.ravel())).reshape(f.shape) * 5 // f.size
    GREY = [(34, 42, 48), (48, 59, 67), (66, 79, 88), (87, 101, 110), (112, 127, 135)]; AMB = (134, 101, 58)
    bad = {(1, 7), (3, 2), (4, 9), (6, 5), (6, 6), (8, 1), (9, 8)}
    n = NC * NRW; at = lambda i, j: (i * NC + j) / n                          # 0..1 through the test
    ds.rectangle(mm(0, 0, SWM, 9), fill=(20, 29, 31)); strokes(ds, 8 * k, 58 * k, int(6.3 * k), 18, 24, 5, (86, 96, 102), r, 1)
    for gx, l in ((GX0, 34), (GX1, 26)): strokes(ds, gx * k, (gx + l) * k, int(20.5 * k), 19, 27, 5, (128, 139, 145), r, 1)
    for i in range(NRW):
        y = GY + i * CP; strokes(ds, 13 * k, 25 * k, int((y + 6.2) * k), 18, 22, 5, (78, 88, 94), r, 1)
        for j in range(NC):
            for gx, d in ((GX0, ds), (GX1, dr)):
                x = gx + j * CP; b = mm(x + .9, y + .9, x + CP - .9, y + CP - .9); c = GREY[lv[i, j]]
                if d is dr: ds.rounded_rectangle(b, int(.7 * k), outline=(50, 60, 66), width=5, fill=(18, 22, 26)); c = AMB if (i, j) in bad else c
                d.rounded_rectangle(b, int(.7 * k), fill=c)
        y0, y1 = mm(y, y + CP); ar[y0:y1] = at(i + 1, 0)                     # right margin: the row's verdict comes with its last cell
        for j in range(NC): x0, x1 = mm(GX1 + j * CP, GX1 + (j + 1) * CP); ar[y0:y1, x0:x1] = at(i, j)
        x0, x1 = mm(GX0 - 1.5, GX1 + NC * CP + 1.5); bd[y0:y1, x0:x1] = 1; br[y0:y1] = at(i, 0)
        cx, cy_ = mm(GX1 + NC * CP + 9, y + CP / 2); q = int(1.7 * k); dr.ellipse((cx - q, cy_ - q, cx + q, cy_ + q), fill=AMB if any(a == i for a, _ in bad) else (112, 126, 133))
    # the line: swings wide at first, then settles on the level it is measured against
    X = np.linspace(0, 1, 900); jit = np.interp(X, np.linspace(0, 1, 64), g.normal(0, 1, 64)); lev = .30; Y = lev + .62 * np.exp(-4.2 * X) * np.cos(17 * X ** .8) + jit * .085 * np.exp(-2.4 * X) + .012 * np.sin(40 * X); pts = [mm(PX0 + (PX1 - PX0) * a, PY1 - (PY1 - PY0) * b) for a, b in zip(X, Y)]
    ds.line([mm(PX0, PY0), mm(PX0, PY1), mm(PX1, PY1)], fill=(66, 76, 82), width=5); yl = PY1 - (PY1 - PY0) * lev
    for i in range(38): x = PX0 + i * 6; (ds.line([mm(x, yl), mm(x + 3, yl)], fill=(86, 97, 104), width=5) if x + 3 < PX1 else None)
    dr.line(pts, fill=(168, 184, 190), width=10, joint="curve"); y0 = mm(PY0 - 6)[0]; ar[y0:] = np.clip((np.arange(w) / k - PX0) / (PX1 - PX0), 0, 1)
    bl = lambda i: np.asarray(i.filter(ImageFilter.GaussianBlur(1.6)))
    return bl(st), bl(rv), np.stack([ar, np.asarray(Image.fromarray((bd * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255, br], -1)
CLOCK, CLEAR = [], []
def fimage(N, L, arr, name, vec):
    h, w = arr.shape[:2]; im = bpy.data.images.new(name, w, h, alpha=False, float_buffer=True); im.colorspace_settings.name = 'Non-Color'; a = np.ones((h, w, 4), np.float32); a[..., :3] = arr; im.pixels.foreach_set(a[::-1].ravel()); im.update(); im.pack()
    t = N.new("ShaderNodeTexImage"); t.image = im; t.extension = 'EXTEND'; t.interpolation = 'Closest'; L.new(vec, t.inputs[0]); return t.outputs[0]
def vmath(N, L, op, a, b):
    m = N.new("ShaderNodeVectorMath"); m.operation = op; L.new(a, m.inputs[0])
    if op == 'SCALE': (L.new(b, m.inputs["Scale"]) if not isinstance(b, (int, float)) else setattr(m.inputs["Scale"], "default_value", b))
    elif isinstance(b, (tuple, list)): m.inputs[1].default_value = b[:3]
    else: L.new(b, m.inputs[1])
    return m.outputs[0]
def screen():
    m, N, L, b = new_mat("screen"); uv = N.new("ShaderNodeUVMap").outputs[0]; P = ocoord(N); s_, r_, t_ = screen_maps(); S, V = image(N, L, s_, "scr_static", uv, False), image(N, L, r_, "scr_arrive", uv, False); M = sep(N, L, fimage(N, L, t_, "scr_time", uv))
    ck, cl = N.new("ShaderNodeValue"), N.new("ShaderNodeValue"); CLOCK.append(ck.outputs[0]); CLEAR.append(cl.outputs[0]); age = mth(N, L, 'SUBTRACT', ck.outputs[0], M[0])
    on = mth(N, L, 'MULTIPLY', rng(N, L, age, 0.0, .014, 0.0, 1.0), rng(N, L, age, .014, .085, 1.55, 1.0)); on = mth(N, L, 'MULTIPLY', on, cl.outputs[0])            # comes on a little bright, then calms down
    ra = mth(N, L, 'SUBTRACT', ck.outputs[0], M[2]); q = 1.0 / NRW; band = mth(N, L, 'MULTIPLY', rng(N, L, ra, -.012, .012, 0, 1), rng(N, L, ra, q - .012, q + .012, 1, 0)); band = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', band, M[1]), cl.outputs[0])
    bc = vmath(N, L, 'SCALE', cxyz(N, L, .020, .030, .037), band); c = vmath(N, L, 'ADD', vmath(N, L, 'ADD', S, vmath(N, L, 'SCALE', V, on)), bc)
    u = sep(N, L, uv); ex = mth(N, L, 'MULTIPLY', mth(N, L, 'PINGPONG', u[0], .5), 2.0); fall = rng(N, L, ex, 0, .30, .74, 1.0)                               # the backlight is weaker near the edges
    grain = rng(N, L, noise(N, L, P, 2600.0, 1.0, .5), .3, .7, .86, 1.14); cloud = rng(N, L, noise(N, L, P, 14.0, 2.0, .5), .3, .7, .88, 1.08)                  # matt panel grain, uneven backlight
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .5; ang = rng(N, L, lw.outputs["Facing"], .02, .62, 1.0, .50)                                 # and dimmer the more it is seen from the side
    k = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', fall, grain), mth(N, L, 'MULTIPLY', cloud, ang)); L.new(c, b.inputs["Emission Color"]); L.new(mth(N, L, 'MULTIPLY', k, SCR), b.inputs["Emission Strength"])
    dust = rng(N, L, noise(N, L, P, 620.0, 1.0, .5), .735, .775, 0, 1.0); film = rng(N, L, noise(N, L, scaled(N, L, P, (1, 1, 1.6)), 16.0, 4.0, .6), .42, .70, 0.0, 1.0)
    L.new(mix(N, L, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', dust, .55), mth(N, L, 'MULTIPLY', film, .030)), lin("#07090a"), lin("#a8a296")), b.inputs["Base Color"]); L.new(mth(N, L, 'ADD', .17, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', film, .13), mth(N, L, 'MULTIPLY', dust, .4))), b.inputs["Roughness"])
    m.cycles.emission_sampling = 'FRONT'; return m
SCR = 1.05

# ── materials ────────────────────────────────────────────────────────────────
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
def speck(N, L, P, c, r, amount=.4, scale=1100.0):
    d = rng(N, L, noise(N, L, P, scale, 1.0, .5), .735, .77, 0, amount); return mix(N, L, d, c, lin("#a39c8d")), mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', d, .5))
def alu():
    """Bead-blasted aluminium, handled: broad faint smears, brighter where wrists rub it, a little dust."""
    m, N, L, b = new_mat("alu"); P = ocoord(N); b.inputs["Metallic"].default_value = .95; sm = rng(N, L, noise(N, L, scaled(N, L, P, (1, 1.7, 1), .5), 15.0, 4.0, .6), .40, .68, 0, 1); c = mix(N, L, mth(N, L, 'MULTIPLY', sm, .35), lin("#83868a"), lin("#5e5c58"))
    c, r = speck(N, L, P, c, mth(N, L, 'ADD', .34, mth(N, L, 'MULTIPLY', sm, .12)), .4); L.new(c, b.inputs["Base Color"]); L.new(r, b.inputs["Roughness"]); bump(N, L, b, noise(N, L, P, 4200.0, 1.0, .5), .000007, .35); return m
def keys():
    m, N, L, b = new_mat("keycap"); P = ocoord(N); sm = rng(N, L, noise(N, L, P, 55.0, 3.0, .6), .40, .66, 0, 1); c, r = speck(N, L, P, lin("#141517") and mix(N, L, sm, lin("#1f2123"), lin("#292b2d")), rng(N, L, sm, 0, 1, .52, .36), .35, 900.0); L.new(c, b.inputs["Base Color"]); L.new(r, b.inputs["Roughness"]); bump(N, L, b, noise(N, L, P, 3800.0, 1.0, .5), .000006, .3); return m
def brass():
    m, N, L, b = new_mat("brass"); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0; t = rng(N, L, attr(N, "edge"), .2, 1.0, 0, .8); L.new(mix(N, L, t, lin("#dd9a45"), lin("#4d3616")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, noise(N, L, scaled(N, L, P, (1, 1, .3)), 300.0, 2.0, .6), .3, .7, .22, .31), mth(N, L, 'MULTIPLY', t, .25)), b.inputs["Roughness"]); return m
def lino():
    """Desk linoleum, dark grey-green: fine marbling, rubbed paler in front of the sitter, scuffs and dust."""
    m, N, L, b = new_mat("lino"); P = ocoord(N); a = noise(N, L, scaled(N, L, P, (1, 2.2, 1), .4), 70.0, 5.0, .65); c = mix(N, L, rng(N, L, a, .32, .68, 0, 1), lin("#20262a"), lin("#353c3e")); big = noise(N, L, P, 5.0, 3.0, .6); c = mix(N, L, rng(N, L, big, .42, .7, 0, .35), c, lin("#4a4d4a"))
    sc_ = rng(N, L, noise(N, L, scaled(N, L, P, (3, 160, 1), .5), 3.0, 2.0, .5), .70, .74, 0, .35); sc_ = mth(N, L, 'MULTIPLY', sc_, rng(N, L, noise(N, L, P, 9.0, 2.0, .5), .5, .6, 0, 1)); c = mix(N, L, sc_, c, lin("#70726c"))
    c, r = speck(N, L, P, c, rng(N, L, big, .35, .7, .40, .58), .45, 800.0); L.new(c, b.inputs["Base Color"]); L.new(r, b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = .45; bump(N, L, b, noise(N, L, P, 900.0, 3.0, .6), .000025, .35); return m
def glaze():
    """Stoneware, a speckled blue-grey glaze that breaks brown on the edges."""
    m, N, L, b = new_mat("glaze"); P = ocoord(N); n = noise(N, L, P, 26.0, 4.0, .6); c = mix(N, L, rng(N, L, n, .35, .7, 0, 1), lin("#2c3a42"), lin("#42525a")); d = rng(N, L, noise(N, L, P, 420.0, 1.0, .5), .69, .73, 0, .8); c = mix(N, L, d, c, lin("#1a1512")); c = mix(N, L, attr(N, "edge"), c, lin("#6e4f35")); L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .24; bump(N, L, b, noise(N, L, P, 60.0, 2.0, .5), .0002, .35); return m
def enamel():
    m, N, L, b = new_mat("enamel"); P = ocoord(N); n = noise(N, L, P, 40.0, 4.0, .6); c = mix(N, L, rng(N, L, n, .4, .7, 0, .5), lin("#1b1d1f"), lin("#2a2b2b")); c = mix(N, L, mth(N, L, 'MULTIPLY', attr(N, "edge"), rng(N, L, noise(N, L, P, 210.0, 3.0, .6), .50, .56, 0, 1)), c, lin("#8a857c")); c, r = speck(N, L, P, c, .30, .35, 700.0); L.new(c, b.inputs["Base Color"]); L.new(r, b.inputs["Roughness"]); return m
def shade_in():
    """The white inside of the shade; its glow is fixed, so the bulb beside it does not burn it out."""
    m, N, L, b = new_mat("shade_in"); P = ocoord(N); b.inputs["Base Color"].default_value = lin("#8d8574"); b.inputs["Roughness"].default_value = .5; z = sep(N, L, P)[2]; b.inputs["Emission Color"].default_value = (1.0, .60, .28, 1); L.new(rng(N, L, z, .0, .075, .30, 1.15), b.inputs["Emission Strength"]); m.cycles.emission_sampling = 'NONE'; return m
def glow(name, col, s):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin("#30302c"); b.inputs["Roughness"].default_value = .15; b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = s; m.cycles.emission_sampling = 'NONE'; return m
def braid():
    m, N, L, b = new_mat("braid"); st = sep(N, L, attr(N, "st", "Vector")); a = mth(N, L, 'SINE', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', st[0], 2600.0), mth(N, L, 'MULTIPLY', st[1], 4 * TAU))); c_ = mth(N, L, 'SINE', mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', st[0], 2600.0), mth(N, L, 'MULTIPLY', st[1], 4 * TAU))); h = mth(N, L, 'MULTIPLY', a, c_)
    L.new(mix(N, L, rng(N, L, h, -1, 1, 0, 1), lin("#1a1b1c"), lin("#4a4b4a")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .75; bump(N, L, b, h, .00012, .5); return m
def sketch_page(seed, left):
    """Squared paper with an engineer's pencil: rows of plain strokes, two small grids with a few cells shaded, a curve that settles."""
    k = 9000; r = random.Random(seed); w, h = int(.143 * k), int(.203 * k); im = Image.new("RGB", (w, h), (142, 134, 116)); d = ImageDraw.Draw(im); P_ = (52, 52, 54)
    for i in range(0, 60): q = int(i * .005 * k); d.line([(q, 0), (q, h)], fill=(124, 124, 116), width=2); d.line([(0, q), (w, q)], fill=(124, 124, 116), width=2)
    def wob(p, n=10, a=3): return [(p[0][0] + (p[1][0] - p[0][0]) * t / n + r.gauss(0, a * .4), p[0][1] + (p[1][1] - p[0][1]) * t / n + r.gauss(0, a * .4)) for t in range(n + 1)]
    def grid(x0, y0, n, m_, c, marks):
        for i in range(n + 1): d.line(wob([(x0 + i * c, y0 - 4), (x0 + i * c, y0 + m_ * c + 5)]), fill=P_, width=5)
        for i in range(m_ + 1): d.line(wob([(x0 - 5, y0 + i * c), (x0 + n * c + 4, y0 + i * c)]), fill=P_, width=5)
        for a, b_ in marks:
            for q in range(7): d.line([(x0 + a * c + 8 + q * (c - 12) / 7, y0 + b_ * c + c - 8), (x0 + a * c + 14 + q * (c - 12) / 7, y0 + b_ * c + 8)], fill=(70, 69, 68), width=5)
    c = int(.0075 * k)
    if left:
        for i in range(19): strokes(d, .014 * k, .125 * k, int((.022 + i * .009) * k), 22, 44, 6, P_, r, r.choice((1, .9, .8, .5)))
    else:
        for i in range(5): strokes(d, .014 * k, .125 * k, int((.022 + i * .009) * k), 22, 44, 6, P_, r, r.choice((1, .9, .7)))
        grid(int(.018 * k), int(.075 * k), 5, 5, c, [(1, 0), (3, 2), (0, 4), (4, 3)]); grid(int(.076 * k), int(.075 * k), 5, 5, c, [(1, 0), (2, 2), (0, 4), (4, 3)])
        x0, y0 = .018 * k, .170 * k; d.line(wob([(x0, y0 - .04 * k), (x0, y0)]), fill=P_, width=6); d.line(wob([(x0, y0), (x0 + .1 * k, y0)]), fill=P_, width=6); d.line([(x0 + t * .098 * k, y0 - .012 * k - .022 * k * math.exp(-4 * t) * math.cos(15 * t)) for t in np.linspace(0, 1, 60)], fill=P_, width=7)
        for i in range(2): strokes(d, .014 * k, .09 * k, int((.183 + i * .009) * k), 22, 44, 6, P_, r, .9)
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.0)), np.float32); g = np.random.default_rng(seed).random((h // 90 + 2, w // 90 + 2)); g = np.asarray(Image.fromarray((g * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255; return np.clip(a * (.90 + .14 * g)[..., None], 0, 255)      # graphite rubbed about by a sleeve
def paper(name, arr):
    m, N, L, b = new_mat(name); uv = N.new("ShaderNodeUVMap").outputs[0]; L.new(image(N, L, arr, name, uv, False, 'EXTEND'), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .85; b.inputs["Specular IOR Level"].default_value = .2; bump(N, L, b, noise(N, L, uv, 7.0, 3.0, .6), .0012, .35); return m
def facade():
    """Offices over the road at blue hour: two blocks at different distances, floors, piers, blinds, some rooms still lit, a strip of sky."""
    r = random.Random(8); w, h = 1800, 1100; im = Image.new("RGB", (w, h)); d = ImageDraw.Draw(im)
    for y in range(h): t = y / h; d.line([(0, y), (w, y)], fill=(int(32 + 34 * t), int(47 + 38 * t), int(54 + 34 * t)))
    def block(x0, x1, y0, wall, side, cw, ch, lit, glass):
        d.rectangle((x0, y0, x1, h), fill=wall); d.rectangle((x1, y0 + 18, x1 + 60, h), fill=side); d.rectangle((x0 - 6, y0 - 12, x1 + 6, y0 + 6), fill=side)
        for y in range(y0 + 26, h, ch):
            x = x0 + 14
            while x + cw < x1:
                t_ = r.uniform(.75, 1.3); g = tuple(int(q * t_) for q in glass); c_ = g
                if r.random() < lit: s = r.uniform(.55, 1.0); c_ = tuple(int(q * s) for q in r.choice(((205, 158, 96), (196, 164, 116), (150, 160, 158))))
                bx = (x, y, x + cw - 9, y + ch - 14); d.rectangle(bx, fill=c_)
                if r.random() < .5: q = r.uniform(.2, .8); d.rectangle((bx[0], y, bx[2], y + (ch - 14) * q), fill=tuple(int(a * .55 + b_ * .3) for a, b_ in zip(c_, wall)))
                if c_ != g and r.random() < .6: q = r.uniform(.1, .6); d.rectangle((x + (cw - 9) * q, y + (ch - 14) * .5, x + (cw - 9) * (q + .3), y + ch - 14), fill=(48, 42, 36))
                d.line([(x + (cw - 9) // 2, y), (x + (cw - 9) // 2, y + ch - 14)], fill=side, width=4); x += cw
    block(980, 1800, 170, (42, 53, 55), (22, 30, 32), 38, 50, .34, (33, 45, 47)); block(-10, 900, 60, (44, 53, 55), (20, 27, 29), 62, 78, .34, (30, 40, 42)); return np.asarray(im)
def emis(name, arr, s):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; e = N.new("ShaderNodeEmission"); L.new(image(N, L, arr, name, N.new("ShaderNodeUVMap").outputs[0], False, 'EXTEND'), e.inputs[0]); e.inputs[1].default_value = s; L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
def pane():
    m = bpy.data.materials.new("pane"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; t, g, x, f = N.new("ShaderNodeBsdfTransparent"), N.new("ShaderNodeBsdfGlossy"), N.new("ShaderNodeMixShader"), N.new("ShaderNodeFresnel"); t.inputs[0].default_value = (.9, .93, .93, 1); g.inputs["Roughness"].default_value = .03; f.inputs[0].default_value = 1.5
    L.new(f.outputs[0], x.inputs[0]); L.new(t.outputs[0], x.inputs[1]); L.new(g.outputs[0], x.inputs[2]); L.new(x.outputs[0], N["Material Output"].inputs[0]); return m
STEAM = []
def steam():
    """Two layers of stretched noise on a card; each climbs for one loop and jumps back only while its weight is zero."""
    m = bpy.data.materials.new("steam"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; uv = N.new("ShaderNodeUVMap").outputs[0]; u = sep(N, L, uv); tot = None
    for i in range(2):
        y, w_ = N.new("ShaderNodeValue"), N.new("ShaderNodeValue"); STEAM.append((y.outputs[0], w_.outputs[0])); yy = mth(N, L, 'SUBTRACT', u[1], y.outputs[0]); bend = mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', noise(N, L, cxyz(N, L, 0.0, mth(N, L, 'MULTIPLY', yy, 2.2), 7.0 * i), 1.0, 1.0), .5), mth(N, L, 'MULTIPLY', u[1], .9))
        n = noise(N, L, cxyz(N, L, mth(N, L, 'MULTIPLY', mth(N, L, 'ADD', u[0], bend), 2.6), mth(N, L, 'MULTIPLY', yy, 1.7), 3.0 + 11.0 * i), 1.0, 2.0, .5); v = mth(N, L, 'MULTIPLY', rng(N, L, n, .50, .74, 0, 1), w_.outputs[0]); tot = v if tot is None else mth(N, L, 'ADD', tot, v)
    side = rng(N, L, mth(N, L, 'PINGPONG', u[0], .5), .04, .34, 0, 1); ends = mth(N, L, 'MULTIPLY', rng(N, L, u[1], 0, .12, 0, 1), rng(N, L, u[1], .35, .98, 1, 0)); a = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', tot, side), mth(N, L, 'MULTIPLY', ends, .17))
    t, e, x = N.new("ShaderNodeBsdfTransparent"), N.new("ShaderNodeEmission"), N.new("ShaderNodeMixShader"); e.inputs[0].default_value = (1.0, .82, .62, 1); e.inputs[1].default_value = .55; L.new(a, x.inputs[0]); L.new(t.outputs[0], x.inputs[1]); L.new(e.outputs[0], x.inputs[2]); L.new(x.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
MATS = dict(SCREEN=screen(), ALU=alu(), KEY=keys(), MARK=plain("key_marks", "#5d6062", .6), WELL=plain("key_well", "#08090a", .5), PAD=plain("pad", "#6b6d70", .30, .9), BEZEL=plain("bezel", "#060708", .20), RUBBER=plain("rubber", "#0c0c0c", .8), DARK=plain("slot", "#030303", .9, spec=0), STEEL=plain("steel", "#8b8d90", .28, 1.0), BRASS=brass(), LEAD=plain("lead", "#26272a", .4),
    LINO=lino(), PLY=plain("desk_edge", "#5a4128", .5), GLAZE=glaze(), COFFEE=plain("coffee", "#120a06", .06), ENAMEL=enamel(), SHIN=shade_in(), BULB=glow("bulb", (1.0, .72, .42), 2.6), BRAID=braid(), CLOTH=plain("cover", "#23201d", .8), PEDGE=plain("page_edges", "#6f6755", .9), PL=paper("page_l", sketch_page(3, True)), PR=paper("page_r", sketch_page(6, False)),
    WALL=plain("wall", "#2c3033", .9), FRAME=plain("window_frame", "#30363a", .45), SILL=plain("sill", "#3a3f41", .5), OUT=emis("offices", facade(), 1.7), PANE=pane(), B1=plain("book1", "#3d2320", .7), B2=plain("book2", "#26343c", .7), B3=plain("book3", "#4a4335", .7), POT=plain("pot", "#5b3d2d", .8), LEAF=plain("leaf", "#22331f", .45), STEAM=steam())

# ── the laptop: invented, grey aluminium, no mark on it ──────────────────────
LP = Kit(); LW, LD, LH, LID = .310, .218, .0102, 107; LP.rslab(LW, LD, .011, .0022, .0022 + LH, "ALU", .0016, 10); zt = .0022 + LH; Z0 = Matrix.Identity(4)
for sx in (-1, 1):
    for sy in (-1, 1): LP.T = T3(sx * .128, sy * .088); LP.lathe([(0, .006), (.0024, .0065)], "RUBBER", 20)
LP.T = Z0; LP.box(-.1355, .1355, -.0165, .0885, zt - .001, zt + .00012, "WELL", .0001); LP.T = T3(0, -.0655); LP.rslab(.118, .070, .004, zt - .001, zt + .0002, "PAD", .0001)
ROWS = [[1] * 14, [1] * 14, [1.5] + [1] * 11 + [1.5], [1.75] + [1] * 10 + [2.25], [2.25] + [1] * 9 + [2.75], [1, 1, 1, 1.25, 5.5, 1.25, 1, 1, 1]]; rk_ = random.Random(2)
for j, row in enumerate(ROWS):
    y = .0800 - j * .0174; q = 14.0 / sum(row) * .0191; x = -7 * .0191; hy = .0052 if j == 0 else .0074
    for w in row:
        cx = x + w * q / 2; ww = w * q - .0024; LP.T = T3(cx, y); LP.rslab(ww, hy * 2, .0016, zt - .0004, zt + .0013, "KEY", .00035, 5)
        if w < 2.5:                                                         # legends: one or two upright strokes, never a letter
            for s_ in range(rk_.choice((1, 2, 2, 3))): LP.box(-.0016 + s_ * .0014 - (ww / 2 - .0062 if w > 1.2 else 0), -.0011 + s_ * .0014 - (ww / 2 - .0062 if w > 1.2 else 0), -.0014, .0014 if s_ % 2 == 0 else .0004, zt + .00129, zt + .00133, "MARK", .00001)
        x += w * q
LP.T = Z0
for sx in (-1, 1):                                                          # speaker holes beside the keys, large enough not to shimmer
    for i in range(16): LP.T = T3(sx * .1445, -.012 + i * .0062); LP.lathe([(zt - .001, .0009), (zt + .00005, .0009)], "DARK", 10)
hinge = T3(0, LD / 2 - .006, zt + .0008); LP.T = hinge @ T3(-.108, 0) @ RY(90); LP.lathe([(0, .0034), (.0005, .0040), (.2155, .0040), (.216, .0034)], "WELL", 20)
LM = hinge @ RX(LID) @ T3(0, (LD - .010) / 2 + .0008); LH2 = LD - .010; LP.T = LM; LP.rslab(LW, LH2, .011, -.0046, 0.0, "ALU", .0013, 10); LP.rslab(LW - .0035, LH2 - .0035, .0095, -.0002, .0004, "RUBBER", .0002, 10); LP.rslab(LW - .0065, LH2 - .0065, .0080, .0000, .00045, "BEZEL", .0001, 10)
sw, sh = SWM / 2000, SHM / 2000; LP.T = LM; LP.add([(-sw, -sh + .003, .0006), (sw, -sh + .003, .0006), (sw, sh + .003, .0006), (-sw, sh + .003, .0006)], [(0, 1, 2, 3)], "SCREEN", uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); LP.T = LM @ T3(0, LH2 / 2 - .0052, .0003); LP.lathe([(0, .0016), (.0003, .0015)], "DARK", 16)
LAPM = RZ(3); LP.T = T3(-LW / 2, .062, .0072); LP.box(-.0205, .001, -.0055, .0055, -.0030, .0030, "ALU", .0016); LP.box(-.030, -.0200, -.0036, .0036, -.0022, .0022, "RUBBER", .0014)          # plug and its strain relief
lap = LP.obj("laptop"); lap.matrix_world = LAPM; bv = lap.modifiers.new("n", 'WEIGHTED_NORMAL'); bv.keep_sharp = True

def curve(P, n=60):
    """A smooth path through points (Catmull-Rom)."""
    P = [Vector(p) for p in P]; P = [2 * P[0] - P[1]] + P + [2 * P[-1] - P[-2]]; o = []
    for i in range(1, len(P) - 2):
        for q in range(n): t = q / n; a, b, c, d = P[i - 1:i + 3]; o.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return o + [P[-2]]
def cable(k, pts, r, mat, seg=14):
    n0 = len(k.v); k.tube(pts, r, mat, seg); l = [0.0]
    for a, b in zip(pts, pts[1:]): l.append(l[-1] + (Vector(b) - Vector(a)).length)
    k.st[n0:] = [(l[i // seg], (i % seg) / seg, 0) for i in range(len(k.v) - n0)]
CB = Kit(); p0 = LAPM @ Vector((-LW / 2 - .029, .062, .0072)); cable(CB, curve([p0, p0 + Vector((-.022, .003, -.0032)), (-.225, .10, .0022), (-.205, .17, .0022), (-.12, .25, .0022), (.05, .33, .0022), (.18, .47, .0022), (.20, .80, .0022)], 40), .0020, "BRAID"); CB.obj("cable", 180)

# ── desk, room, window, what is over the road ────────────────────────────────
RM = Kit(); RM.box(-1.1, 1.5, -.62, .74, -.004, 0, "LINO", .0012); RM.box(-1.1, 1.5, -.62, .74, -.030, -.004, "PLY", .001); RM.obj("desk")
W_ = Kit(); WY = 1.02
W_.box(-3, 4, WY, WY + .3, -.9, -.01, "WALL"); W_.box(-3, 4, WY - .10, WY + .16, -.012, .016, "SILL", .006); W_.box(-3, -.42, WY, WY + .3, 0, 2.2, "WALL"); W_.box(2.3, 4, WY, WY + .3, 0, 2.2, "WALL")
for x, w in ((-.42, .05), (.70, .032), (1.62, .032), (2.3, .05)): W_.box(x - w, x + w, WY + .16, WY + .22, .016, 2.2, "FRAME", .008, 2)
W_.box(-.42, 2.3, WY + .155, WY + .225, .016, .085, "FRAME", .008)
W_.add([(-9, 16, -7.2), (17, 16, -7.2), (17, 16, 8.7), (-9, 16, 8.7)], [(0, 1, 2, 3)], "OUT", uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); W_.add([(-.4, WY + .19, .02), (2.3, WY + .19, .02), (2.3, WY + .19, 2.2), (-.4, WY + .19, 2.2)], [(0, 1, 2, 3)], "PANE")
x = .02
for w, h, mt, t in ((.032, .232, "B1", 0), (.022, .205, "B2", 0), (.040, .245, "B3", 0), (.026, .215, "B2", 0), (.030, .226, "B1", -9)): W_.T = T3(x, WY + .02, .016) @ RY(t); W_.box(0, w - .001, -.08, .08, 0, h, mt, .003); x += w + (.0 if t == 0 else .03)
W_.T = T3(1.02, WY + .03, .016); W_.lathe([(0, .045), (.004, .048), (.095, .062), (.097, .066), (.118, .068), (.120, .064), (.108, .060)], "POT", 40); rl = random.Random(4)
for i in range(13):                                                         # a snake plant: stiff upright leaves
    a, l, le, w = rl.uniform(0, TAU), rl.uniform(.16, .34), rl.uniform(.05, .22), rl.uniform(.016, .024); W_.T = T3(1.02 + .03 * math.cos(a), WY + .03 + .03 * math.sin(a), .12) @ Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation(le, 4, 'Y'); v = []
    for q in range(9): t = q / 8; s_ = w * (math.sin(math.pi * (.18 + .82 * t)) ** .7 if t < 1 else 0); tw = .5 * t; v += [(.03 * t * t - s_ * math.sin(tw), -s_ * math.cos(tw), l * t), (.03 * t * t + .004, 0, l * t), (.03 * t * t + s_ * math.sin(tw), s_ * math.cos(tw), l * t)]
    W_.add(v, [(q * 3 + e, q * 3 + e + 1, q * 3 + e + 4, q * 3 + e + 3) for q in range(8) for e in (0, 1)], "LEAF")
W_.T = Z0; W_.obj("room")

# ── the lamp: an enamelled shade on a jointed arm, a frosted bulb ─────────────
LAMP = Vector((-.215, .415, .186)); AXIS = T3(*LAMP) @ RZ(-36) @ RX(-16); LK = Kit(); LK.T = Z0
out = [(0, .0665), (-.0012, .0672), (-.0006, .0684), (.0010, .0686), (.004, .0676), (.020, .0655), (.040, .0585), (.056, .0470), (.067, .0330), (.074, .0225), (.080, .0205), (.118, .0195), (.122, .0170)]; LK.lathe(out[1:], "ENAMEL", 72, [1, 1, .7, 0] + [0] * 8, caps=False)
shade = LK.obj("shade"); shade.matrix_world = AXIS; IN = Kit(); IN.lathe([(.0002, .0664), (.020, .0635), (.039, .0565), (.054, .0455), (.064, .0320), (.069, .0150)], "SHIN", 72, caps=False); inn = IN.obj("shade_inside"); inn.matrix_world = AXIS
BU = Kit(); BU.lathe([(.004, .004), (.0052, .012), (.0095, .0205), (.018, .0262), (.028, .0275), (.038, .0255), (.050, .0180), (.060, .0135), (.066, .0130)], "BULB", 40); bu = BU.obj("bulb", 180); bu.matrix_world = AXIS
AR = Kit(); j0 = AXIS @ Vector((0, 0, .110)); AR.tube([j0, j0 + Vector((-.05, .03, .05)), j0 + Vector((-.30, .16, .30))], .0055, "STEEL", 16); AR.T = T3(*j0); AR.lathe([(-.012, .013), (-.010, .015), (.010, .015), (.012, .013)], "ENAMEL", 32); AR.obj("lamp_arm")

# ── the mug ──────────────────────────────────────────────────────────────────
MG = Kit(); prof = [(0, .030), (.0015, .0325), (.004, .0340), (.012, .0385), (.035, .0410), (.070, .0405), (.088, .0400), (.0905, .0392), (.0915, .0380), (.0905, .0366), (.086, .0362), (.030, .0365), (.012, .032)]; MG.lathe(prof, "GLAZE", 72, [1, .9, .4, 0, 0, 0, .3, .9, 1, .9, .2, 0, 0]); MG.lathe([(.0735, .0364), (.0738, .0363)], "COFFEE", 48)
hp = curve([(.039, 0, .072), (.056, 0, .076), (.069, 0, .062), (.068, 0, .042), (.055, 0, .026), (.039, 0, .022)], 10); MG.tube(hp, .0058, "GLAZE", 16); MUG = Vector((-.085, .385, 0)); mg = MG.obj("mug", 50); mg.matrix_world = T3(*MUG) @ RZ(-150)
SK = Kit(); SK.add([(-.055, 0, 0), (.055, 0, 0), (.055, 0, .20), (-.055, 0, .20)], [(0, 1, 2, 3)], "STEAM", uv=[(0, 0), (1, 0), (1, 1), (0, 1)]); sk = SK.obj("steam"); sk.matrix_world = T3(MUG.x, MUG.y, .078) @ RZ(-27); sk.visible_shadow = sk.visible_diffuse = sk.visible_glossy = False

# ── the notebook: open, sewn, squared paper, its top leaf lifting a little ─────
PW, PH, TL, TR = .143, .203, .0060, .0080
def rest(l, T): return T * (1 - math.exp(-l / .012)) * (1 - .10 * (l / PW) ** 2) + .0022
NB = Kit(); NB.box(-PW - .004, PW + .004, -PH / 2 - .003, PH / 2 + .003, 0, .0020, "CLOTH", .0008); nu, nv = 40, 16
for sgn, T, mt in ((-1, TL, "PL"), (1, TR, "PEDGE")):
    v, uv = [], []
    for i in range(nu + 1):
        l = PW * (i / nu) ** 1.5
        for j in range(nv + 1): v.append((sgn * l * .994, -PH / 2 + PH * j / nv, rest(l, T))); uv.append(((1 - l / PW) if sgn < 0 else l / PW, j / nv))
    NB.add(v, [(i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1) for i in range(nu) for j in range(nv)], mt, uv=uv)
    for lay in range(7):                                                    # the block of pages: a few leaves stand out by a hair
        z0, z1 = lay / 7, (lay + 1) / 7; ex = .0003 * ((lay * 5) % 3); pr = [(sgn * (PW * (i / nu) ** 1.5 * .994 + (ex if i == nu else 0)), .002 + (rest(PW * (i / nu) ** 1.5, T) - .002) * z0, .002 + (rest(PW * (i / nu) ** 1.5, T) - .002) * z1) for i in range(nu + 1)]; n = nu + 1
        for y in (-PH / 2 - ex, PH / 2 + ex): NB.add([(a, y, b) for a, b, c in pr] + [(a, y, c) for a, b, c in pr], [(i, i + 1, n + i + 1, n + i) for i in range(nu)], "PEDGE")
        a, b, c = pr[-1]; NB.add([(a, -PH / 2, b), (a, PH / 2, b), (a, PH / 2, c), (a, -PH / 2, c)], [(0, 1, 2, 3)], "PEDGE")
def leaf(p, v_): c = max(0, p + (1 - v_) - 1.25); return rest(p * PW, TR) + .0003 + .010 * c ** 2                # the near outer corner is dog-eared
nu2, nv2 = 60, 60; NB.add([(PW * (i / nu2) ** 1.3 * .997, -PH / 2 + PH * j / nv2, leaf((i / nu2) ** 1.3, j / nv2)) for i in range(nu2 + 1) for j in range(nv2 + 1)], [(i * (nv2 + 1) + j, (i + 1) * (nv2 + 1) + j, (i + 1) * (nv2 + 1) + j + 1, i * (nv2 + 1) + j + 1) for i in range(nu2) for j in range(nv2)], "PR", uv=[((i / nu2) ** 1.3, j / nv2) for i in range(nu2 + 1) for j in range(nv2 + 1)])
NM = T3(-.348, .050, .0002) @ RZ(4); nb = NB.obj("notebook", 60); nb.matrix_world = NM

# ── the pencil: turned brass, knurled grip, steel clip; it lies on its clip and grip ──
PN = Kit(); PN.lathe([(-.0050, .0003), (.0, .0003)], "LEAD", 12); PN.lathe([(0, .0006), (.0035, .0007), (.0040, .0012), (.0145, .0034), (.0150, .0039), (.0165, .0042), (.0170, .0039)], "BRASS", 64, [.5, .3, .5, 0, .5, 0, .8])
ns, nz = 144, 120; v = []; e = []
for i in range(nz + 1):                                                     # the knurl is real geometry: crossed grooves, 24 a turn
    z = .0170 + .0300 * i / nz; en = min(1, i / 4, (nz - i) / 4)
    for q in range(ns): a = TAU * q / ns; s1, s2 = (24 * a / TAU + z / .00125) % 1, (24 * a / TAU - z / .00125) % 1; g = min(1, 2.2 * min(abs(s1 - .5), abs(s2 - .5)) * 2); rr = .0043 - .00030 * (1 - g) * en; v.append((rr * math.cos(a), rr * math.sin(a), z)); e.append(.75 * (1 - g) * en)
PN.add(v, [(i * ns + q, i * ns + (q + 1) % ns, (i + 1) * ns + (q + 1) % ns, (i + 1) * ns + q) for i in range(nz) for q in range(ns)], "BRASS", edge=e)
PN.lathe([(.0470, .0040), (.0474, .0038), (.0482, .0038), (.0486, .0042), (.0492, .0044), (.1190, .0044), (.1200, .0042), (.1204, .0036)], "BRASS", 64, [.8, .9, .9, .5, 0, 0, .3, .9]); PN.lathe([(.1204, .0032), (.1290, .0032), (.1302, .0029), (.1306, .0018)], "BRASS", 48, [.8, 0, 0, 0])
PN.box(-.0017, .0017, .0056, .0063, .0780, .1160, "STEEL", .0003); PN.box(-.0017, .0017, .0040, .0063, .1130, .1160, "STEEL", .0003); PN.T = T3(0, .0051, .0795); PN.lathe([(-.0018, .0008), (0, .0012), (.0018, .0008)], "STEEL", 20)
pen = PN.obj("pencil", 50); pen.matrix_world = NM @ T3(.046, -.006, .0089 + .0044) @ RZ(27) @ RY(90) @ RZ(140)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size; o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
def only(light, obs, excl=False):
    c = bpy.data.collections.new(light.name + "_link"); [c.objects.link(o) for o in obs]; light.light_linking.receiver_collection = c
    if excl:
        for q in c.collection_objects: q.light_linking.link_state = 'EXCLUDE'
WARM, COOL = (1.0, .74, .47), (.62, .85, .93)
pl = bpy.data.lights.new("bulb_light", 'POINT'); pl.color = WARM; pl.energy = 3.2; pl.shadow_soft_size = .026; po = bpy.data.objects.new("bulb_light", pl); sc.collection.objects.link(po); po.matrix_world = AXIS @ T3(0, 0, .024); po.visible_camera = po.visible_glossy = False; only(po, [shade, inn, bu], True); bu.visible_shadow = False
lp2 = area("lamp_reach", WARM, 9.0, .12, (-.66, .16, .46), (-.10, -.02, 0)); lp2.visible_glossy = True          # the lamp's light where its own shade and the lid would cut it off
area("window", COOL, 9.0, 1.9, (.9, WY + .1, .75), (.1, -.2, 0), sy=1.1).visible_glossy = True
area("room_back", COOL, 9.0, 1.3, (.75, -1.35, 1.25), (0, .1, .1), sy=.8)       # a dim cool room behind the lens: the sheen on the glass and on the near keys
kick = area("pencil_card", (1.0, .80, .52), .9, .22, (-.50, -.16, .22), pen.matrix_world @ Vector((0, 0, .06)), sy=.10); only(kick, [pen])
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = lin("#3b4854"); wd.node_tree.nodes["Background"].inputs[1].default_value = .10

# ── camera and motion: keyed on every frame, past both ends of the loop ───────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.lens = 76; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.dof.aperture_fstop = 6.7; cam.clip_start = .05; cam.clip_end = 60
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
CAM0, AIM, FOCUS = Vector((-.50, -.68, .165)), Vector((-.070, .120, .086)), Vector((-.105, .070, .07))
def cam_at(f):
    ph = TAU * (f - 1) / NF; loc = CAM0 + Vector((.9, -.42, 0)) * (.016 * math.sin(ph)) + Vector((0, 0, .006 * math.sin(ph + 1.1))) + (AIM - CAM0).normalized() * (.022 * (.5 - .5 * math.cos(ph))); q = (AIM - loc).to_track_quat('-Z', 'Y'); return loc, q.to_euler(), (FOCUS - loc).dot(q @ Vector((0, 0, -1)))
def ease(x): x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def fl(f): return (f - 1) % NF + 1
def clock_at(f): return (fl(f) - T_FIRST) / (T_LAST - T_FIRST)
def clear_at(f): g = fl(f); return 0.0 if g == 1 else 1 - ease((g - 292) / 8)            # zero on frames 300 and 1, where the clock jumps back
def steam_at(f, i): p = ((f - 1) / NF * 2 + .5 * i) % 1.0; return p * .95 + 3 * i, math.sin(math.pi * p) ** 2          # two climbs a loop; weight zero at the jump
if A.loop_only:
    for n_, g_ in dict(cam=lambda f: list(cam_at(f)[0]) + list(cam_at(f)[1]), screen=lambda f: [clock_at(f), clear_at(f)], steam=lambda f: [x for i in (0, 1) for x in steam_at(f, i)]).items(): print(n_, "|301 - 1| = %.1e" % max(abs(x - y) for x, y in zip(g_(1), g_(NF + 1))))
    raise SystemExit
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'; prev = None
def key(s, v, f): s.default_value = v; s.keyframe_insert("default_value", frame=f)
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    key(CLOCK[0], clock_at(f), f); key(CLEAR[0], clear_at(f), f)
    for i, (y, w) in enumerate(STEAM): a, b = steam_at(f, i); key(y, a, f); key(w, b, f)
def linear(idb):
    for ly in idb.animation_data.action.layers:
        for s_ in ly.strips:
            for cb in s_.channelbags:
                for fc in cb.fcurves:
                    for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
linear(MATS["SCREEN"].node_tree); linear(MATS["STEAM"].node_tree)

os.makedirs(A.out, exist_ok=True)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 4.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 1; cy.transparent_max_bounces = 8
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
