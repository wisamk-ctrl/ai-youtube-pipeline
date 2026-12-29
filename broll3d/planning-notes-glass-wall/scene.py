"""planning-notes-glass-wall, Blender Cycles: paper notes and marker lines on a glass office wall, the meeting room behind it at dusk.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Everything is a pure function of the frame number:
  - air from a ceiling vent passes along the glass twice a loop: the free lower edges lift, flutter and settle, nearest first;
  - the headlights of a car turning outside sweep through the room's windows, across the glass, the ink and the paper;
  - the camera drifts on one closed ellipse.
One amber note is the only gold. Nobody is there. Marks are plain upright strokes and dots, never letters.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: compare the moving values at frames 1 and 301 and stop.

Metres, real size. The glass is the plane y = 0 (notes and lens at y < 0, the room at y > 0); x runs along it, away from
the lens. z = 0 is 1.08 m above the floor. No texture files are written: drawn images stay in memory.
"""
import argparse, math, random, time, os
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
FPS, NF, TAU, MM = 30, 300, 2 * math.pi, 0.001
import bpy
import numpy as np
from mathutils import Vector, Matrix, Quaternion
from PIL import Image, ImageDraw, ImageFilter
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ── helpers ──────────────────────────────────────────────────────────────────
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]
class G:
    """A small node-graph writer."""
    def __init__(s, name, principled=True):
        s.m = bpy.data.materials.new(name); s.m.use_nodes = True; s.N = s.m.node_tree.nodes; s.L = s.m.node_tree.links
        s.b = s.N["Principled BSDF"]; s.out = s.N["Material Output"].inputs[0]
        if not principled: s.N.remove(s.b); s.b = None
        s.tc = s.N.new("ShaderNodeTexCoord"); s.co = s.tc.outputs["Object"]; s.uv = s.tc.outputs["UV"]
    def put(s, sock, v):
        if hasattr(v, "is_output"): s.L.new(v, sock)
        else: sock.default_value = v
    def set(s, **k):
        for n, v in k.items(): s.put(s.b.inputs[n.replace("_", " ")], v)
    def attr(s, n):
        a = s.N.new("ShaderNodeAttribute"); a.attribute_name = n; return a.outputs["Fac"]
    def noise(s, scale, detail=2.0, stretch=None, vec=None, rough=0.5, rot=None, off=(0, 0, 0)):
        n = s.N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
        v = vec or s.co
        if rot:
            q = s.N.new("ShaderNodeMapping"); q.inputs["Rotation"].default_value = rot; s.L.new(v, q.inputs[0]); v = q.outputs[0]
        mp = s.N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch or (1, 1, 1); mp.inputs["Location"].default_value = off
        s.L.new(v, mp.inputs[0]); s.L.new(mp.outputs[0], n.inputs["Vector"]); return n.outputs["Fac"]
    def ramp(s, x, a, b, c=0.0, d=1.0):
        r = s.N.new("ShaderNodeMapRange"); r.interpolation_type = 'SMOOTHSTEP'
        for i, v in enumerate((a, b, c, d)): r.inputs[i + 1].default_value = v
        s.put(r.inputs[0], x); return r.outputs[0]
    def math(s, op, a, b=0.0):
        n = s.N.new("ShaderNodeMath"); n.operation = op; s.put(n.inputs[0], a); s.put(n.inputs[1], b); return n.outputs[0]
    def mul(s, *a):
        r = a[0]
        for b in a[1:]: r = s.math('MULTIPLY', r, b)
        return r
    def mix(s, f, a, b):
        n = s.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]
    def bump(s, h, strength, dist, prev=None):
        b = s.N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = dist
        s.L.new(h, b.inputs["Height"])
        if prev: s.L.new(prev, b.inputs["Normal"])
        return b.outputs[0]
    def image(s, im, colour=False):
        t = s.N.new("ShaderNodeTexImage"); t.image = im; t.extension = 'EXTEND'; s.L.new(s.uv, t.inputs[0]); return t.outputs[0]
    def shader(s, kind, **k):
        n = s.N.new("ShaderNodeBsdf" + kind)
        for a, v in k.items(): s.put(n.inputs[a.replace("_", " ")], v)
        return n.outputs[0]
    def blend(s, f, a, b):
        n = s.N.new("ShaderNodeMixShader"); s.put(n.inputs[0], f); s.L.new(a, n.inputs[1]); s.L.new(b, n.inputs[2]); return n.outputs[0]
def to_image(name, arr, colour=False):
    """A picture kept in memory; arr is (h, w) or (h, w, 3), 0..1, top row first."""
    a = np.asarray(arr, np.float32); a = np.repeat(a[..., None], 3, 2) if a.ndim == 2 else a
    h, w = a.shape[:2]; im = bpy.data.images.new(name, w, h); im.colorspace_settings.name = 'sRGB' if colour else 'Non-Color'
    im.pixels.foreach_set(np.dstack([a, np.ones((h, w), np.float32)])[::-1].ravel()); im.update(); im.pack(); return im
def mesh(name, v, f, mats, smooth=True, attrs=None, uv=None, midx=None):
    me = bpy.data.meshes.new(name); v = v.tolist() if isinstance(v, np.ndarray) else [tuple(p) for p in v]
    me.from_pydata(v, [], f.tolist() if isinstance(f, np.ndarray) else f); me.update()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(m)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if midx is not None: me.polygons.foreach_set("material_index", midx)
    for k, a in (attrs or {}).items():
        at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set("value", np.asarray(a, np.float32).ravel())
    if uv is not None:
        l = me.uv_layers.new(name="UVMap"); idx = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", idx)
        l.data.foreach_set("uv", np.asarray(uv, np.float32)[idx].ravel())
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
BF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def boxes(name, items, mat, bevel=0.0, seg=3):
    v, f = [], []
    for x0, x1, y0, y1, z0, z1 in items:
        n = len(v); v += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f += [tuple(n + i for i in q) for q in BF]
    o = mesh(name, v, f, mat, smooth=bool(bevel))
    if bevel: b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = seg; b.harden_normals = True
    return o
def grid_faces(m, n, close=False):
    i = np.arange(m * n).reshape(m, n)
    if close: i = np.concatenate([i, i[:, :1]], 1)
    return np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
def lathe(name, prof, mat, loc, n=40, attrs=None):
    a = np.arange(n) * TAU / n; P = np.array([[(r * math.cos(t), r * math.sin(t), z) for t in a] for r, z in prof]).reshape(-1, 3)
    o = mesh(name, P, grid_faces(len(prof), n, True), mat); o.location = loc; return o
def tube(name, pts, r, mat, n=10):
    p = np.array(pts, float); t = np.gradient(p, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; V = []
    up = np.array([0.13, 0.31, 0.94])
    for q, d in zip(p, t):
        a = np.cross(d, up); a /= np.linalg.norm(a); b = np.cross(d, a); V += [q + r * (math.cos(k * TAU / n) * a + math.sin(k * TAU / n) * b) for k in range(n)]
    return mesh(name, np.array(V), grid_faces(len(p), n, True), mat)
def simple(name, col, rough, metallic=0.0, var=0.0, vs=6.0, col2=None, stretch=None):
    g = G(name); g.set(Base_Color=lin(col), Roughness=rough, Metallic=metallic)
    if var or col2:
        n = g.ramp(g.noise(vs, 4, stretch), 0.35, 0.65)
        if col2: g.set(Base_Color=g.mix(n, lin(col), lin(col2)))
        if var: g.set(Roughness=g.math('ADD', rough - var, g.mul(n, 2 * var)))
    return g.m
def emit(name, col, s):
    g = G(name, False); e = g.N.new("ShaderNodeEmission"); g.put(e.inputs[0], col); g.put(e.inputs[1], s); g.L.new(e.outputs[0], g.out); g.m.cycles.emission_sampling = 'NONE'; return g.m
def rot_to(a, b): return (Vector(b) - Vector(a)).to_track_quat('-Z', 'Y').to_euler()

# ── the glass: two faces, each mirrors by its angle; a thin film of dust and old wiping catches light and shadow ───────
def glass_mat(name, film_gain, film_base):
    g = G(name, False); geo = g.N.new("ShaderNodeNewGeometry")
    d = g.N.new("ShaderNodeVectorMath"); d.operation = 'DOT_PRODUCT'; g.L.new(geo.outputs["Normal"], d.inputs[0]); g.L.new(geo.outputs["Incoming"], d.inputs[1])
    c = g.math('ABSOLUTE', d.outputs["Value"]); F = g.math('ADD', 0.075, g.mul(0.96, g.math('POWER', g.math('SUBTRACT', 1.0, c), 5.0)))
    clean = g.blend(F, g.shader("Transparent", Color=(0.90, 0.955, 0.935, 1)), g.shader("Glossy", Color=(1, 1, 1, 1), Roughness=0.012))
    # wiping: broad arcs of a cloth, in patches; dust: a faint cloud
    wipe = g.mul(g.ramp(g.noise(1.0, 3, (5, 1, 26), rot=(0, math.radians(24), 0), rough=0.6), 0.45, 0.72), g.ramp(g.noise(5.0, 2, off=(3, 0, 1)), 0.44, 0.66))
    wipe2 = g.mul(g.ramp(g.noise(1.0, 3, (4, 1, 20), rot=(0, math.radians(-33), 0), rough=0.6, off=(4, 0, 2)), 0.48, 0.74), g.ramp(g.noise(4.0, 2, off=(9, 0, 5)), 0.48, 0.68))
    dust = g.noise(9.0, 4, off=(1, 0, 7))
    film = g.math('ADD', g.math('ADD', film_base, g.mul(dust, film_base)), g.mul(film_gain, g.math('MAXIMUM', wipe, wipe2)))
    fs = g.blend(0.5, g.shader("Diffuse", Color=lin("#c3cccc")), g.shader("Translucent", Color=lin("#c3cccc")))
    lp = g.N.new("ShaderNodeLightPath")                                        # light passing through needs only the tint: the film's drawing is worked out for the lens alone
    g.L.new(g.blend(lp.outputs["Is Camera Ray"], g.shader("Transparent", Color=(0.80, 0.85, 0.83, 1)), g.blend(film, clean, fs)), g.out); return g.m
X0, XJ, X1 = -2.2, 1.46, 5.9                                                   # the first panel ends at XJ, 4 mm gap, then the next
def pane(name, y, m):
    for k, (a, b) in enumerate(((X0, XJ - 0.002), (XJ + 0.002, X1))): mesh(name + str(k), [(a, y, -1.08), (b, y, -1.08), (b, y, 1.4), (a, y, 1.4)], [(0, 1, 2, 3)], m, smooth=False)
pane("glass_front", 0.0, glass_mat("glass_front", 0.085, 0.016)); pane("glass_back", 0.0075, glass_mat("glass_back", 0.02, 0.008))   # 12 mm glass looks about 7.5 mm deep
EDGE = simple("glass_edge", "#3f7a6c", 0.25)
boxes("edges", [(XJ - 0.0032, XJ - 0.002, 0.0, 0.0075, -1.08, 1.4), (XJ + 0.002, XJ + 0.0032, 0.0, 0.0075, -1.08, 1.4)], EDGE)
STEEL = simple("steel", "#8d9297", 0.32, 1.0, 0.08, 40)

# ── the notes ────────────────────────────────────────────────────────────────
INKS = {"navy": "#1a2740", "black": "#17181a", "teal": "#123b3c"}
def writing(seed, w, h, kind):
    """Unreadable marks in felt tip: upright strokes and dots, one weight, straight lines, one pitch."""
    r = random.Random(seed); S = 12; im = Image.new("L", (int(w * S), int(h * S)), 0); d = ImageDraw.Draw(im); lw = 0.95
    def seg(a, b, c, e):
        n = 14
        for k in range(n + 1):
            x, y = a + (c - a) * k / n, b + (e - b) * k / n; q = lw / 2 * (1.0 + 0.10 * math.sin(k * 0.7 + a)); d.ellipse([(x - q) * S, (y - q) * S, (x + q) * S, (y + q) * S], fill=255)
    pitch, lead, x0 = 2.15, 10.6, 8.0; y = 19.0; left = x0 + (9.5 if kind == "list" else 0); nl = {"list": 4, "text": 4, "head": 4, "short": 2}[kind]
    if kind == "short": y = 27.0
    for ln in range(nl):
        if kind == "list":
            b = 5.4; a, t = x0, y - 5.2; j = [r.uniform(-.35, .35) for _ in range(8)]
            c = [(a + j[0], t + j[1]), (a + b + j[2], t + j[3]), (a + b + j[4], t + b + j[5]), (a + j[6], t + b + j[7])]
            for k in range(4): seg(*c[k], *c[(k + 1) % 4])
            if ln < 3: seg(a + 1.0, t + 2.6, a + 2.5, t + 4.6); seg(a + 2.5, t + 4.6, a + 6.9, t - 1.7)      # done: a tick
        x = left; end = w - 8 - (r.uniform(4, 26) if ln else r.uniform(0, 8))
        while x < end:
            for _ in range(r.choice((2, 3, 4, 5, 6))):
                if x > end: break
                k = r.random(); top = 4.0 if k < 0.66 else 6.3
                if k > 0.93: seg(x, y - 0.1, x, y); 
                else: seg(x, y - top, x, y)
                if 0.55 < k < 0.63: seg(x, y - 6.2, x, y - 6.1)
                x += pitch
            x += pitch * 1.25
        if kind == "head" and ln == 0: seg(x0, y + 3.6, x0 + (w - 18) * 0.8, y + 3.2); y += 4.0
        y += lead
        if y > h - 7: break
    return np.asarray(im.filter(ImageFilter.GaussianBlur(1.1)), np.float32) / 255
def creases(seed, w, h):
    """Handling: two or three soft folds and a dented corner, as a height map."""
    r = np.random.default_rng(seed); S = 4; X, Y = np.meshgrid(np.arange(int(w * S)) / S, np.arange(int(h * S)) / S); z = np.zeros_like(X)
    for k in range(4):
        a = r.uniform(0, math.pi); cx, cy = r.uniform(0.2, 0.8) * w, r.uniform(0.45, 1.0) * h; q = (X - cx) * math.sin(a) - (Y - cy) * math.cos(a); t = (X - cx) * math.cos(a) + (Y - cy) * math.sin(a)
        z += r.uniform(0.35, 1.0) * np.exp(-np.abs(q) / r.uniform(0.7, 2.2)) * np.exp(-(t / r.uniform(12, 30)) ** 2) * r.choice((-1, 1))
    return np.clip(0.5 + 0.35 * z, 0, 1)
def paper(name, col, dark, ink, tex, crs, trans=0.30):
    g = G(name, False); mark = g.image(tex); fib = g.noise(2600, 3, rough=0.7); cloud = g.noise(26, 3); sx = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.uv, sx.inputs[0]); v = sx.outputs[1]
    base = g.mix(g.ramp(cloud, 0.3, 0.7, 0.0, 0.55), lin(col), lin(dark)); base = g.mix(g.ramp(fib, 0.45, 0.75, 0.0, 0.34), base, lin(dark))
    base = g.mix(g.ramp(v, 0.0, 0.07, 0.35, 0.0), base, lin(dark))              # the handled lower edge is a little dirtier
    m = g.mul(mark, g.ramp(g.noise(230, 3, off=(2, 2, 2)), 0.22, 0.55, 0.66, 0.97)); base = g.mix(m, base, lin(ink))
    nrm = g.bump(g.image(crs), 1.0, 0.0030, g.bump(g.math('ADD', fib, g.mul(cloud, 1.5)), 0.30, 0.00008))
    d = g.shader("Diffuse", Color=base, Roughness=0.6, Normal=nrm); t = g.shader("Translucent", Color=base, Normal=nrm)
    s = g.shader("Glossy", Color=(1, 1, 1, 1), Roughness=0.48, Normal=nrm)
    g.L.new(g.blend(0.025, g.blend(trans, d, t), s), g.out); return g.m
COL = {"white": ("#b2b0a5", "#8f8d82"), "bone": ("#9c988a", "#7d796c"), "teal": ("#4b6469", "#394e54"), "blue": ("#5c6c7a", "#475663"), "slate": ("#44525c", "#35414a"), "sage": ("#6b7771", "#55605a"), "gold": ("#d2a03e", "#bf8b2c")}
# x, z of the centre (mm), width, height, tilt, colour, marks, ink, resting curl and lift (degrees), twist
NOTES = [
    (-142, 34, 76, 76, -2.0, "blue", "text", "navy", 26, 26, 0.3),
    (-138, -62, 76, 76, 1.5, "white", "list", "black", 30, 24, -0.3),
    (0, 6, 76, 76, 2.2, "gold", "head", "black", 34, 30, 0.35),
    (10, 104, 76, 76, -1.6, "white", "text", "navy", 24, 26, -0.35),
    (6, -92, 76, 76, -2.6, "teal", "text", "black", 26, 28, 0.4),
    (142, 62, 76, 76, 1.4, "white", "list", "navy", 34, 30, -0.45),
    (150, -44, 76, 76, -2.4, "blue", "text", "navy", 28, 32, 0.45),
    (148, 164, 76, 76, 2.0, "slate", "short", "black", 24, 24, 0.3),
    (285, 10, 101, 76, 1.2, "bone", "head", "black", 30, 30, 0.35),
    (290, 112, 76, 76, -2.2, "teal", "text", "black", 32, 32, -0.4),
    (282, -104, 76, 76, 2.6, "sage", "text", "navy", 26, 30, 0.4),
    (440, 66, 76, 76, -1.2, "blue", "text", "navy", 30, 34, 0.35),
    (446, -34, 76, 76, 2.2, "white", "list", "black", 34, 32, -0.4),
    (436, 170, 76, 76, 1.0, "bone", "short", "black", 26, 28, 0.3),
    (450, -140, 76, 76, -2.0, "slate", "text", "black", 28, 30, 0.3),
    (640, 120, 76, 76, 2.4, "teal", "text", "black", 30, 34, 0.4),
    (632, 10, 101, 76, -1.4, "white", "text", "navy", 32, 34, -0.35),
    (650, -96, 76, 76, 1.0, "blue", "text", "navy", 26, 32, 0.3),
    (850, 70, 76, 76, -2.0, "bone", "text", "black", 30, 34, 0.4),
    (846, -44, 76, 76, 2.0, "teal", "text", "black", 32, 34, -0.4),
    (858, 186, 76, 76, 1.2, "blue", "text", "navy", 28, 30, 0.3),
    (1090, 110, 76, 76, 1.6, "white", "text", "black", 30, 36, 0.4),
    (1084, -10, 76, 76, -1.8, "slate", "text", "black", 30, 34, 0.4),
    (1300, 40, 76, 76, 1.2, "sage", "text", "navy", 32, 36, -0.4),
    (1310, 160, 76, 76, -1.4, "bone", "text", "navy", 30, 34, 0.4),
]
def sheet(w, h, end, twist, seed, n=33):
    """A note held by its top 17 mm: below that it leaves the glass, bending most in the first half. Width across, y toward the lens."""
    r = np.random.default_rng(seed); s = np.linspace(0, h, n); u = np.linspace(-0.5, 0.5, n); P = np.zeros((n, n, 3)); hold = 17.0
    for j, uu in enumerate(u):
        e = math.radians(end) * (1 + twist * uu * 2 * 0.8); q = np.clip((s - hold - 5 * twist * uu) / (h - hold), 0, 1)
        th = e * (0.80 * q ** 0.9 + 0.20 * q ** 3) ; th = np.where(q > 0, th, 0); ds = np.diff(s, prepend=0)
        P[:, j, 0] = uu * w; P[:, j, 1] = -np.cumsum(np.sin(th) * ds) - 0.12; P[:, j, 2] = h / 2 - np.cumsum(np.cos(th) * ds)
        P[:, j, 1] -= 0.5 * np.sin(uu * 7 + seed) * q                         # a slight wave along the free edge
    P[:, :, 1] = np.minimum(P[:, :, 1], -0.10)
    return P.reshape(-1, 3) * MM
KEYS = []
for i, (x, z, w, h, tilt, col, kind, ink, end, lift, tw) in enumerate(NOTES):
    m = paper("paper%d" % i, *COL[col], INKS[ink], to_image("wr%d" % i, writing(100 + i, w, h, kind)), to_image("cr%d" % i, creases(40 + i, w, h)), 0.20 if col == "gold" else 0.30)
    n = 33; P = sheet(w, h, end, tw, i); S, U = np.meshgrid(np.linspace(1, 0, n), np.linspace(0, 1, n), indexing="ij")
    o = mesh("note%d" % i, P, grid_faces(n, n), m, uv=np.stack([U.ravel(), S.ravel()], -1)); o.location = (x * MM, 0, z * MM); o.rotation_euler = (0, math.radians(tilt), 0)
    o.shape_key_add(name="Basis")
    for nm, Q in (("lift", sheet(w, h, end + lift, tw * 0.8, i)), ("twist", sheet(w, h, end + 4, tw - 0.55 * math.copysign(1, tw), i))):
        k = o.shape_key_add(name=nm); k.data.foreach_set("co", Q.astype(np.float32).ravel()); k.slider_min = -1; k.slider_max = 2; KEYS.append((i, nm, k))
def smooth(a): a = min(max(a, 0.0), 1.0); return a * a * a * (a * (6 * a - 15) + 10)
GUSTS = ((66, 1.0, 34), (212, 0.72, 24))                                       # start frame at x = 0, strength, how long it holds
def air(i, f):
    """How far note i is lifted: the gust reaches it later the farther along the glass it hangs (about 1.1 m/s)."""
    r = random.Random(900 + i); x = NOTES[i][0] * MM; v = tw = 0.0; per = r.uniform(15, 20); ph = r.uniform(0, TAU); g_ = r.uniform(0.75, 1.12); p = TAU * (f - 1) / NF
    for g0, st, hold in GUSTS:
        t = (f - g0 - (x + 0.14) * 27 - r.uniform(-3, 3) + 20) % NF - 20
        if t <= 0: continue
        e = smooth(t / 15) * (1 - smooth((t - 15 - hold) / 40)); st *= g_
        tail = smooth(t / 10) * math.exp(-max(t - 12, 0) / 34) * (1 - smooth((t - 90) / 30))
        v += st * (0.72 * e + 0.24 * tail * math.sin(TAU * t / per)); tw += st * (0.55 * e * math.sin(TAU * t / (per * 1.7) + ph))
    return v + 0.035 * math.sin(3 * p + ph) + 0.025 * math.sin(5 * p + 2 * ph), tw + 0.05 * math.sin(4 * p + ph)

# ── marker lines on the glass ────────────────────────────────────────────────
def ink_mat(name, col, alpha, soft=False):
    """Ink on glass: thinner in the middle of the stroke, denser along its edges, dry streaks along the pull."""
    g = G(name, False); a = g.attr("across"); l = g.attr("along"); sd = g.attr("sd")
    c = g.N.new("ShaderNodeCombineXYZ"); g.L.new(l, c.inputs[0]); g.L.new(a, c.inputs[1]); g.L.new(sd, c.inputs[2]); q = c.outputs[0]
    e = g.math('ABSOLUTE', a)
    if soft:
        s = g.ramp(g.noise(1.0, 3, (0.010, 2.2, 1), vec=q, rough=0.65), 0.40, 0.72); al = g.mul(alpha, s, g.ramp(e, 0.25, 1.0, 1.0, 0.0), g.attr("fade"))
    else:
        s = g.ramp(g.noise(1.0, 3, (0.05, 2.6, 1), vec=q, rough=0.65), 0.34, 0.60, 0.42, 1.0); pool = g.ramp(g.noise(1.0, 2, (0.09, 0.3, 1), vec=q), 0.35, 0.65, 0.72, 1.0)
        al = g.mul(alpha, g.math('MAXIMUM', s, g.ramp(e, 0.55, 0.9)), pool, g.ramp(e, 0.86, 1.0, 1.0, 0.0), g.attr("fade"))
    d = g.blend(0.42, g.shader("Diffuse", Color=lin(col)), g.shader("Translucent", Color=lin(col)))
    g.L.new(g.blend(al, g.shader("Transparent", Color=(1, 1, 1, 1)), d), g.out); return g.m
PALE, TEALI, GHOST, WIPE = ink_mat("ink_pale", "#b4bdbd", 0.92), ink_mat("ink_teal", "#6b9598", 0.92), ink_mat("ink_ghost", "#a9b4b4", 0.16), ink_mat("ink_wipe", "#b4bdbd", 0.15, True)
NS = [0]
def stroke(pts, w=3.0, mat=None, wob=0.7, dry=0.0):
    """A hand-drawn line through pts (mm on the glass): wobble, uneven width, round ends, drier toward its end."""
    NS[0] += 1; r = np.random.default_rng(NS[0]); p = np.array(pts, float); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; L = d[-1]; n = max(8, int(L / 1.2)); s = np.linspace(0, L, n)
    if len(p) > 2:                                                          # round the bends
        X = np.interp(s, d, p[:, 0]); Z = np.interp(s, d, p[:, 1]); k = 7; ker = np.ones(k) / k; X, Z = (np.convolve(np.pad(c, k // 2, mode="reflect", reflect_type="odd"), ker, "valid") for c in (X, Z))
    else: X, Z = np.interp(s, d, p[:, 0]), np.interp(s, d, p[:, 1])
    lo = lambda sc_, amp: amp * np.interp(s, np.arange(-1, L / sc_ + 2) * sc_, np.convolve(r.normal(size=int(L / sc_) + 5), [.25, .5, .25], "same")[:len(np.arange(-1, L / sc_ + 2))])
    tx, tz = np.gradient(X), np.gradient(Z); q = np.hypot(tx, tz) + 1e-9; nx, nz = -tz / q, tx / q; o = lo(38, wob) + lo(14, wob * 0.25); X, Z = X + nx * o, Z + nz * o
    hw = w / 2 * (1 + lo(17, 0.10)); end = np.minimum(s, L - s); hw = hw * np.sqrt(np.clip(1 - np.clip(1 - end / (w / 2), 0, 1) ** 2, 0.02, 1))
    a = np.linspace(-1, 1, 5); y = -0.02 - 0.004 * NS[0] % 0.05
    P = np.stack([np.stack([X + nx * hw * k, np.full(n, y), Z + nz * hw * k], -1) for k in a], 1).reshape(-1, 3) * MM
    fade = (1 - dry * np.clip(s / L, 0, 1) ** 2) if mat is not WIPE else np.clip(np.minimum(s, L - s) / (0.3 * L), 0, 1)
    return mesh("ink", P, grid_faces(n, 5), mat or PALE, attrs={"across": np.tile(a, n), "along": np.repeat(s, 5), "sd": np.full(5 * n, NS[0] * 7.3), "fade": np.repeat(fade, 5)})
def arrow(pts, mat=None, head=13, w=3.0, dry=0.35):
    stroke(pts, w, mat, dry=dry); (a, b), (c, e) = pts[-2], pts[-1]; t = math.atan2(e - b, c - a)
    for s in (2.62, -2.55): stroke([(c + head * math.cos(t + s), e + head * math.sin(t + s)), (c, e)], w, mat, wob=0.2)
def box(x0, x1, z0, z1, mat=None, w=3.0):
    """One pull of the marker round a group; it overshoots where it closes."""
    stroke([(x0 + 1, z1 + 5), (x0 - 1, z0 + 2), (x0 + 3, z0 - 1), (x1 - 2, z0 + 2), (x1 + 1, z0 + 5), (x1 - 1, z1 - 3), (x1 - 4, z1 + 1), (x0 - 9, z1 - 2)], w, mat, wob=1.2, dry=0.4)
arrow([(-98, 40), (-74, 34), (-46, 18)]); arrow([(-96, -58), (-70, -70), (-40, -84)], TEALI)
arrow([(43, 14), (66, 28), (96, 52)]); arrow([(43, -8), (70, -22), (104, -38)])
arrow([(52, 112), (76, 124), (103, 150)], TEALI); arrow([(48, -96), (90, -112), (150, -118), (236, -108)], TEALI)
arrow([(186, 66), (206, 52), (228, 22)]); arrow([(192, -40), (212, -30), (230, -6)])
arrow([(188, 160), (214, 150), (246, 126)], TEALI)
box(222, 348, -48, 57)
arrow([(352, 14), (374, 34), (396, 58)]); arrow([(352, -8), (376, -22), (402, -32)]); arrow([(332, 118), (362, 140), (392, 162)], TEALI)
arrow([(324, -110), (360, -132), (406, -142)])
box(392, 494, -84, 112, TEALI)
arrow([(498, 40), (540, 28), (576, 14)]); arrow([(478, 176), (540, 160), (596, 130)]); arrow([(492, -140), (548, -128), (606, -104)], TEALI)
arrow([(688, 14), (740, 36), (806, 64)]); arrow([(692, -92), (740, -80), (802, -54)]); arrow([(682, 126), (740, 160), (812, 182)], TEALI)
stroke([(742, 270), (738, 60), (744, -210)], 3.0, PALE, 1.6)                  # a column line of the progress board
arrow([(892, 70), (960, 88), (1046, 106)]); arrow([(890, -40), (960, -34), (1040, -14)], TEALI)
arrow([(1132, 104), (1190, 80), (1256, 46)]); arrow([(1130, -8), (1190, 6), (1256, 30)])
stroke([(744, 224), (1000, 230), (1400, 226)], 3.0, PALE, 1.6)
for x, z, L in ((-60, 74, 60), (70, -70, 52), (200, 118, 70), (330, -78, 60), (520, 90, 90), (760, -120, 100)):   # wiped, not quite gone
    stroke([(x, z), (x + L * 0.6, z + 3), (x + L, z + 1)], 3.2, GHOST, 1.0)
for x, z, L, w in ((-90, 70, 170, 46), (40, -60, 190, 52), (180, 112, 220, 58), (300, -76, 260, 60), (500, 100, 260, 70), (720, -130, 380, 80)):
    stroke([(x, z), (x + L * 0.5, z + 24), (x + L, z + 6)], w, WIPE, 3.0)

# ── the meeting room behind the glass (metres; the floor is 1.08 m below the hero) ──────────────────────────────
FL, XW, YB, CE = -1.08, 6.2, 4.7, 1.45                                         # floor, window wall, back wall, ceiling
WALL = simple("wall", "#4b5254", 0.8, col2="#434a4c", vs=1.2); DARKW = simple("panel", "#2c2722", 0.55, col2="#211c18", vs=2.0, stretch=(9, 9, 1)); FRAME = simple("frame", "#1b1d1f", 0.4)
CARPET = simple("carpet", "#2b3033", 0.95, col2="#23282b", vs=3); CEIL = simple("ceiling", "#4a4e50", 0.9); OAK = simple("table", "#5a4633", 0.34, var=0.08, col2="#453424", stretch=(2, 26, 26), vs=1.6)
SEAT = simple("seat", "#24343a", 0.75, col2="#1c2a30", vs=20); BLK = simple("black", "#0f1011", 0.45); ALU = simple("alu", "#7b8186", 0.35, 1.0)
for i in range(16):                                                         # carpet tiles, two tones
    boxes("carpet%d" % i, [(-2 + i * 0.55, -2 + i * 0.55 + 0.548, k * 0.55, k * 0.55 + 0.548, FL - 0.02, FL + 0.001 * ((i + k) % 2)) for k in range(9)], CARPET)
boxes("ceil", [(-2.2, XW, 0.02, YB, CE, CE + 0.05)], CEIL); boxes("beams", [(x, x + 0.16, 0.02, YB, CE - 0.16, CE) for x in (1.4, 3.0, 4.6)], WALL)
boxes("duct", [(-2, XW, 3.55, 3.95, CE - 0.48, CE - 0.18)], ALU, 0.03)
boxes("backwall", [(-2.2, XW, YB, YB + 0.1, FL, CE)], WALL); boxes("slats", [(1.0 + k * 0.11, 1.0 + k * 0.11 + 0.07, YB - 0.04, YB, FL + 0.1, CE - 0.1) for k in range(46)], DARKW, 0.004)
# window wall: sill with a radiator casing, mullions, a transom, roller blinds at different heights
SILL = FL + 0.80
boxes("dado", [(XW, XW + 0.18, 0.0, YB, FL, SILL)], WALL); boxes("sill", [(XW - 0.14, XW + 0.1, 0.0, YB, SILL, SILL + 0.035)], DARKW, 0.006); boxes("head", [(XW, XW + 0.18, 0.0, YB, 1.12, CE)], WALL)
WY = [0.02 + k * 0.94 for k in range(6)]
boxes("mull", [(XW - 0.01, XW + 0.08, y - 0.035, y + 0.035, SILL, 1.12) for y in WY] + [(XW, XW + 0.07, 0, YB, 0.62, 0.67), (XW, XW + 0.07, 0, YB, SILL + 0.03, SILL + 0.09)], FRAME, 0.006)
boxes("rad", [(XW - 0.09, XW - 0.03, y0 + 0.12 + k * 0.05, y0 + 0.12 + k * 0.05 + 0.038, FL + 0.15, SILL - 0.12) for y0 in WY[:5] for k in range(14)], WALL, 0.006)
BL = simple("blind", "#5c625f", 0.9)
boxes("blinds", [(XW - 0.045, XW - 0.043, WY[k] + 0.05, WY[k + 1] - 0.05, z, 1.12) for k, z in enumerate((0.70, 0.44, 0.78, 0.50, 0.86))], BL)
boxes("blindbar", [(XW - 0.054, XW - 0.034, WY[k] + 0.05, WY[k + 1] - 0.05, z - 0.025, z) for k, z in enumerate((0.70, 0.44, 0.78, 0.50, 0.86))], ALU, 0.004)
# the city at dusk: towers with a wall grid, two-tone faces and lit rooms, drawn once
def city():
    w, h = 2000, 900; y = np.linspace(0, 1, h)[:, None]; top, mid, hor = (np.array(c) / 255 for c in ((26, 40, 54), (58, 78, 90), (128, 122, 108)))
    t = np.clip(y / 0.74, 0, 1); a = np.where(t < 0.6, top + (mid - top) * (t / 0.6), mid + (hor - mid) * np.clip((t - 0.6) / 0.4, 0, 1) ** 1.4)
    im = Image.fromarray((np.broadcast_to(a[:, None, :], (h, w, 3)) * 255).astype(np.uint8)); d = ImageDraw.Draw(im); r = random.Random(4)
    for layer, (n, hz, c1, c2, lo_, hi_) in enumerate(((34, 0.80, (62, 78, 88), (52, 66, 76), 0.10, 0.34), (24, 0.90, (40, 52, 61), (30, 40, 48), 0.16, 0.48), (15, 1.0, (26, 35, 42), (18, 25, 31), 0.20, 0.62))):
        for k in range(n):
            bw = r.randint(46, 120); x = int((k + r.uniform(-0.3, 0.3)) * w / n); ht = int(r.uniform(lo_, hi_) * h); yb = int(hz * h); yt = yb - ht; s = int(bw * r.uniform(0.55, 0.75))
            d.rectangle([x, yt, x + s, h], fill=c1); d.rectangle([x + s, yt, x + bw, h], fill=c2); d.rectangle([x + s // 3, yt - r.randint(6, 26), x + s // 3 + 14, yt], fill=c2)
            px, py = r.choice(((9, 12), (11, 14), (8, 11)))
            for yy in range(yt + 8, h, py):
                for xx in range(x + 4, x + bw - 5, px):
                    c = c1 if xx < x + s else c2; lit = r.random() < 0.12
                    d.rectangle([xx, yy, xx + px - 4, yy + py - 5], fill=(r.randint(170, 215), r.randint(150, 172), r.randint(112, 134)) if lit else tuple(int(v * 0.72) for v in c))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255
g = G("city", False); e = g.N.new("ShaderNodeEmission"); g.L.new(g.image(to_image("city", city(), True)), e.inputs[0]); e.inputs[1].default_value = 1.7; g.L.new(e.outputs[0], g.out); g.m.cycles.emission_sampling = 'NONE'
c = mesh("city", [(34, -14, -9.5), (34, 34, -9.5), (34, 34, 12.0), (34, -14, 12.0)], [(0, 1, 2, 3)], g.m, uv=[(1, 0), (0, 0), (0, 1), (1, 1)]); c.visible_shadow = False
# the long table with laptops-closed clutter, and its chairs
TX0, TX1, TY0, TY1, TZ = 2.3, 5.2, 1.35, 2.55, FL + 0.74
boxes("table", [(TX0, TX1, TY0, TY1, TZ - 0.035, TZ)], OAK, 0.012); boxes("tablelegs", [(x, x + 0.07, y, y + 0.07, FL, TZ - 0.03) for x in (TX0 + 0.25, TX1 - 0.32) for y in (TY0 + 0.15, TY1 - 0.22)] + [(TX0 + 0.25, TX1 - 0.25, 1.9, 1.96, TZ - 0.10, TZ - 0.035)], BLK, 0.006)
boxes("pads", [(3.0, 3.21, 1.50, 1.80, TZ, TZ + 0.012), (4.2, 4.41, 2.15, 2.44, TZ, TZ + 0.016)], simple("pad", "#6f7270", 0.7), 0.002); boxes("spider", [(3.65, 3.85, 1.86, 2.04, TZ, TZ + 0.045)], BLK, 0.02)
GL = simple("glassware", "#7f9490", 0.5); 
for x, y in ((2.75, 1.7), (3.45, 2.3), (4.6, 1.65)): lathe("tumbler", [(0, 0), (.032, 0), (.034, .05), (.037, .11), (.034, .11), (.031, .012), (0, .012)], GL, (x, y, TZ), 24)
lathe("carafe", [(0, 0), (.05, 0), (.055, .06), (.045, .14), (.022, .20), (.026, .26), (.022, .26), (.018, .20), (0, .19)], GL, (3.95, 1.75, TZ), 24)
def chair(x, y, a, parts=[0]):
    """A five-star office chair: gas stem, padded seat, curved back on a spine, two arm loops."""
    M = Matrix.Translation((x, y, FL)) @ Matrix.Rotation(a, 4, 'Z'); S = 0.24; o = []
    for w_, d_, z0, th, back in ((0.48, 0.46, 0.46, 0.07, False), (0.46, 0.0, 0.56, 0.05, True)):
        u = np.linspace(-1, 1, 15); v = np.linspace(-1, 1, 15); V_, U_ = np.meshgrid(v, u, indexing="ij"); k = np.clip(1 - np.maximum(np.abs(U_) ** 6 + np.abs(V_) ** 6, 0), 0, 1) ** 0.5
        sx = U_ * w_ / 2 * (1 - 0.10 * (np.abs(V_) ** 4)); 
        if back: zz = 0.56 + (V_ + 1) * 0.25; yy = 0.22 + 0.05 * (V_ + 1) - 0.07 * (1 - U_ ** 2) * -1 * 0.6; f = np.stack([sx, yy - th / 2 * k, zz], -1); b = np.stack([sx, yy + th / 2 * k, zz], -1)
        else: yy = V_ * d_ / 2; zz = z0 - 0.03 * np.clip(-V_ - 0.5, 0, 1); f = np.stack([sx, yy, zz + th / 2 * k], -1); b = np.stack([sx, yy, zz - th / 2 * k], -1)
        fc = grid_faces(15, 15); o.append(mesh("chairpad", np.concatenate([f.reshape(-1, 3), b.reshape(-1, 3)]), np.concatenate([fc, fc[:, ::-1] + 225]), SEAT))
    o.append(tube("spine", [(0, 0.05, 0.42), (0, 0.22, 0.42), (0, 0.29, 0.50), (0, 0.33, 0.80)], 0.02, BLK)); o.append(tube("stem", [(0, 0, 0.09), (0, 0, 0.25), (0, 0, 0.43)], 0.026, ALU))
    for k in range(5): t = k * TAU / 5; o.append(tube("leg", [(0, 0, 0.10), (0.16 * math.cos(t), 0.16 * math.sin(t), 0.09), (0.30 * math.cos(t), 0.30 * math.sin(t), 0.06)], 0.018, ALU)); w_ = lathe("castor", [(0, -.012), (.028, -.012), (.028, .012), (0, .012)], BLK, (0.30 * math.cos(t), 0.30 * math.sin(t), 0.028), 16); w_.rotation_euler = (math.pi / 2, 0, t); o.append(w_)
    for s in (-1, 1): o.append(tube("arm", [(s * .20, 0, 0.43), (s * .28, 0, 0.45), (s * .28, 0.02, 0.60), (s * .27, 0.0, 0.67), (s * .27, -0.14, 0.67), (s * .27, 0.16, 0.67)], 0.015, BLK))
    for q in o: q.matrix_world = M @ (Matrix.Translation(q.location) @ q.rotation_euler.to_matrix().to_4x4())
for x, y, a in ((2.7, 1.08, math.pi + .15), (3.55, 1.02, math.pi - .25), (4.45, 1.10, math.pi + .05), (2.9, 2.85, .1), (3.8, 2.92, -.2), (4.7, 2.84, .22), (5.55, 1.95, -math.pi / 2 + .2), (1.85, 2.05, math.pi / 2 + .5)): chair(x, y, a)
# sideboard, plant, a dark wall screen, three pendant lamps (one left on)
boxes("side", [(3.3 + k * 0.6, 2.0 + k * 0.6 + 0.594, YB - 0.50, YB - 0.05, FL + 0.12, FL + 0.78) for k in range(4)], DARKW, 0.004); boxes("sidetop", [(3.28, 5.72, YB - 0.52, YB - 0.04, FL + 0.78, FL + 0.81)], OAK, 0.004)
boxes("screen", [(2.3, 3.75, YB - 0.11, YB - 0.06, -0.25, 0.60)], BLK, 0.006)
lathe("pot", [(0, 0), (.14, 0), (.19, .36), (.175, .36), (.165, .33), (0, .33)], simple("pot", "#5f6361", 0.7), (5.75, 3.6, FL), 32)
r_ = random.Random(3); LEAF = simple("leaf", "#2c4636", 0.5, col2="#1f3529"); lv, lf = [], []
for k in range(46):
    a = r_.uniform(0, TAU); el = r_.uniform(0.5, 1.45); L_ = r_.uniform(.5, 1.15); b0 = Vector((5.75, 3.6, FL + .33)); pts = [b0 + Vector((math.cos(a) * math.cos(el) * L_ * t, math.sin(a) * math.cos(el) * L_ * t, math.sin(el) * L_ * t - .35 * L_ * t ** 3)) for t in (0, .35, .55, .8, 1)]; sd = Vector((-math.sin(a), math.cos(a), 0)); n = len(lv)
    for p, wd in zip(pts, (.004, .008, .05, .045, .002)): lv += [p - sd * wd, p + sd * wd]
    lf += [(n + 2 * j, n + 2 * j + 1, n + 2 * j + 3, n + 2 * j + 2) for j in range(4)]
LSH = emit("lampshade", (1.0, 0.66, 0.40, 1), 0.3); g = LSH.node_tree; n1 = g.nodes.new("ShaderNodeTexCoord"); n2 = g.nodes.new("ShaderNodeSeparateXYZ"); n3 = g.nodes.new("ShaderNodeMapRange")
for i, v in enumerate((0.30, 0.54, 0.50, 0.10)): n3.inputs[i + 1].default_value = v
g.links.new(n1.outputs["Object"], n2.inputs[0]); g.links.new(n2.outputs[2], n3.inputs[0]); g.links.new(n3.outputs[0], [n for n in g.nodes if n.type == 'EMISSION'][0].inputs[1])   # brightest at its lower rim
lathe("lampfoot", [(0, 0), (.075, 0), (.09, .06), (.07, .20), (.02, .27), (.012, .36)], GL, (4.72, 4.4, FL + .81), 24)
lathe("lampshade", [(.17, .30), (.115, .54)], LSH, (4.72, 4.4, FL + .81), 32)
mesh("plant", lv, lf, LEAF)
SHADE = simple("shade", "#23282a", 0.45); LIN = emit("shade_in", (1.0, 0.66, 0.36, 1), 0.9); BULB = emit("bulb", (1.0, 0.70, 0.40, 1), 6.0)
PX = (2.95, 3.85, 4.75); PZ = 0.46
for k, x in enumerate(PX):
    lathe("shade", [(.018, .24), (.03, .20), (.05, .17), (.12, .10), (.17, 0.0)], SHADE, (x, 1.95, PZ)); lathe("shade_in", [(.045, .165), (.115, .095), (.165, 0.0)], LIN if k == 1 else SHADE, (x, 1.95, PZ))
    lathe("bulb", [(0, .02), (.02, .026), (.03, .05), (.026, .08), (.012, .11), (.012, .15)], BULB if k == 1 else GL, (x, 1.95, PZ), 20); tube("cord", [(x, 1.95, PZ + .24), (x, 1.95, 1.0), (x, 1.95, CE)], .004, BLK, 6)
# the lens's own side: a dim corridor that the glass mirrors
boxes("corr", [(-2.2, 7, -2.15, -2.05, FL, CE), (6.9, 7.0, -2.1, -0.02, FL, CE), (-2.2, 7, -2.1, -0.02, CE, CE + .05)], WALL); boxes("corrfloor", [(-2.2, 7, -2.1, 0, FL - .02, FL)], CARPET)
boxes("doors", [(x, x + 0.9, -2.05, -2.02, FL, FL + 2.1) for x in (0.6, 2.6, 4.6)], DARKW, 0.004); boxes("doorfr", [(x + a, x + a + .06, -2.05, -2.0, FL, FL + 2.16) for x in (0.6, 2.6, 4.6) for a in (-.06, .9)], FRAME)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, glossy=True):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = rot_to(loc, target); o.visible_camera = False; o.visible_glossy = glossy; return o
area("key", (1.0, 0.84, 0.67), 15.0, 0.06, 0.10, (0.46, -0.155, 0.60), (0.03, 0.0, 0.0), False)     # a corridor downlight, raking along the glass
area("key_far", (1.0, 0.85, 0.70), 12.0, 0.10, 0.2, (1.75, -0.25, 0.95), (0.9, 0.0, 0.05), False)  # the next one along
area("fill", (0.72, 0.87, 1.0), 1.7, 0.6, 0.5, (-0.75, -0.75, -0.05), (0.0, 0, 0), False)
for k in range(5): area("dusk%d" % k, (0.62, 0.80, 1.0), 26.0, 0.8, 1.2, (XW - 0.16, WY[k] + 0.47, 0.25), (0.6, WY[k] * 0.6 + 0.4, -0.5), False)
pl = bpy.data.lights.new("pendant", 'SPOT'); pl.energy = 95; pl.color = (1.0, 0.70, 0.42); pl.spot_size = math.radians(125); pl.spot_blend = 0.5; pl.shadow_soft_size = 0.03; po = bpy.data.objects.new("pendant", pl); sc.collection.objects.link(po); po.location = (PX[1], 1.95, PZ - 0.01); po.visible_camera = False
lp = bpy.data.lights.new("lamp", 'POINT'); lp.energy = 7; lp.color = (1.0, 0.68, 0.40); lp.shadow_soft_size = 0.08; lo_ = bpy.data.objects.new("lamp", lp); sc.collection.objects.link(lo_); lo_.location = (4.72, 4.4, FL + 1.42); lo_.visible_camera = False
area("corr_l", (0.95, 0.86, 0.76), 12, 0.3, 1.2, (3.6, -1.2, 1.40), (3.6, -1.6, -1), False)
hl = bpy.data.lights.new("headlight", 'SPOT'); hl.color = (1.0, 0.95, 0.86); hl.spot_size = math.radians(2.9); hl.spot_blend = 0.85; hl.shadow_soft_size = 0.035
ho = bpy.data.objects.new("headlight", hl); sc.collection.objects.link(ho); ho.scale = (1.0, 1.7, 1.0); ho.visible_camera = False; ho.visible_glossy = False
HP = 18500.0
def beam(f):
    """The car turns outside: its beam enters the window, slides along the glass toward the lens and passes on."""
    t = ((f - 60 - 1) % NF + 1) / 86.0; on = smooth(t / 0.22) * (1 - smooth((t - 0.80) / 0.20)) if 0 < t < 1 else 0.0
    k = min(max(t, 0), 1); x = 2.2 - 2.9 * k ** 0.85
    return Vector((8.4, 3.75 - 0.7 * k, 0.10)), Vector((x, 0.0, 0.02)), HP * max(on, 1e-5)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.013, 0.016, 1)

# ── camera ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.lens = 60.0; cam.sensor_width = 36; cam.clip_start = 0.02; cam.clip_end = 200
cam.dof.use_dof = True; cam.dof.aperture_fstop = 9.0; cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = 0.3
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
YAW = math.radians(27.5); FOC = Vector((0.008, -0.010, 0.0))
def cam_at(f):
    p = TAU * (f - 1) / NF; loc = Vector((-0.395 + 0.012 * math.sin(p), -0.300 + 0.008 * math.cos(p), -0.035 + 0.005 * math.sin(p)))
    ax = Vector((math.cos(YAW), math.sin(YAW), math.tan(math.radians(3.0)))).normalized(); ax = (loc * 0.0 + (Vector((-0.395, -0.300, -0.035)) + ax * 0.60 - loc)).normalized()
    return loc, (ax.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), math.radians(-1.6))).to_euler(), (FOC - loc).dot(ax)
if A.loop_only:
    d = max(max(abs(a - b) for a, b in zip(air(i, 1), air(i, 301))) for i in range(len(NOTES))); b1, b2 = beam(1), beam(301); c1, c2 = cam_at(1), cam_at(301)
    print("LOOP notes %.1e beam %.1e %.1e camera %.1e" % (d, (b1[0] - b2[0]).length + (b1[1] - b2[1]).length, abs(b1[2] - b2[2]), (c1[0] - c2[0]).length)); raise SystemExit
prev = pb = None
for f in range(-4, NF + 8):                                                   # the whole loop in every run
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    a, b, e = beam(f); r = rot_to(a, b)
    if pb: r.make_compatible(pb)
    pb = r.copy(); ho.location = a; ho.rotation_euler = r; hl.energy = e
    ho.keyframe_insert("location", frame=f); ho.keyframe_insert("rotation_euler", frame=f); hl.keyframe_insert("energy", frame=f)
    AI = [air(i, f) for i in range(len(NOTES))]
    for i, nm, k in KEYS: k.value = AI[i][nm == "twist"]; k.keyframe_insert("value", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'; cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 2; cy.transparent_max_bounces = 12
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.seed = A.seed; cy.use_light_tree = False; cy.sample_clamp_indirect = 4.0
sc.render.use_persistent_data = False; sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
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
    t0 = time.time(); sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
