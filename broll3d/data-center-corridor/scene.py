"""data-center-corridor, Blender Cycles: an aisle between two rows of racks at night, from low down; one rack door stands ajar near the lens.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). All motion is a pure function of the frame number:
  the aisle's lighting works by motion sensor: its cool blue light comes up section by section from the far end towards the lens,
  stays, and goes down again the same way to a dim standby level; the camera glides past the door's edge on one closed ellipse.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.

Metres. The aisle runs to +Y, 1.2 m wide; the racks are 600 mm wide and 2 m high. The hero is one leaf of a split rack door: 300 mm wide,
perforated steel (6 mm holes, 8 mm pitch), a swing handle with a key cylinder, a lift-off hinge, a small amber "door open" lamp.
The ceiling fittings are area lights the camera does not see. Gold once: the lamp. No letter, digit or logo anywhere.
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
def mesh(name, v, f, mats, parent=None, smooth=True, attrs=None, midx=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in v] if not isinstance(v, np.ndarray) else v.tolist(), [], f.tolist() if isinstance(f, np.ndarray) else f); me.update()
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(m)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if midx is not None: me.polygons.foreach_set("material_index", midx)
    for k, a in (attrs or {}).items():
        at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set("value", np.asarray(a, np.float32).ravel())
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if parent: o.parent = parent
    return o
BF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
def boxes(name, items, mat, parent=None, bevel=0.0, seg=3):
    """items = [(x0, x1, y0, y1, z0, z1)] in metres."""
    v, f = [], []
    for x0, x1, y0, y1, z0, z1 in items:
        n = len(v); v += [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f += [tuple(n + i for i in q) for q in BF]
    o = mesh(name, v, f, mat, parent, smooth=bool(bevel))
    if bevel:
        b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = seg; b.harden_normals = True
    return o
def blur(a, s):
    r = int(3 * s) + 1; k = np.exp(-(np.arange(-r, r + 1) / s) ** 2 / 2); k /= k.sum()
    a = np.pad(a, r, mode="edge")
    a = np.apply_along_axis(lambda x: np.convolve(x, k, "valid"), 0, a)
    return np.apply_along_axis(lambda x: np.convolve(x, k, "valid"), 1, a)
def rrect(u, v, cu, cv, hu, hv, r):
    """Distance inside a rounded rectangle (positive inside), mm."""
    x, y = np.abs(u - cu) - hu + r, np.abs(v - cv) - hv + r
    return -(np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r)
def dome(d, h, R, wall=0.35):
    """The height of a body h high with a fillet R along its edge, d mm in from the edge. Its wall has a little draft."""
    q = np.clip(d - wall, 0, R); t = h - R + np.sqrt(np.maximum(R * R - (R - q) ** 2, 0))
    return np.where(d < wall, np.clip(d / wall, 0, 1) * (h - R), t)
def field(name, u, v, h, keep, mats, parent, y0=0.0, attrs=None, midx=None):
    """A height field on the door: u to the right, v up, h toward the lens (mm)."""
    nu, nv = len(u), len(v); U, V = np.meshgrid(u, v)
    P = np.stack([U, -(h + y0), V], -1).reshape(-1, 3) * MM
    i = np.arange(nu * nv).reshape(nv, nu); q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1)
    k = keep[:-1, :-1] | keep[1:, 1:] | keep[:-1, 1:] | keep[1:, :-1]
    mi = None if midx is None else midx[:-1, :-1][k].ravel()
    return mesh(name, P, q[k], mats, parent, attrs=attrs, midx=mi)
def convex(h, s, gain):
    b = blur(h, s); l = np.zeros_like(b)
    l[1:-1, 1:-1] = 4 * b[1:-1, 1:-1] - b[:-2, 1:-1] - b[2:, 1:-1] - b[1:-1, :-2] - b[1:-1, 2:]
    return np.clip(l * gain, 0, 1)

# ── materials of the door ────────────────────────────────────────────────────
def coat(name, col, rough, peel=0.25, wear=False, chips=0.0):
    """Powder coat: orange peel, dust and hand marks; worn through to steel where the attribute 'wear' says so."""
    g = G(name); dust = g.ramp(g.noise(38, 5), 0.42, 0.72)
    base = g.mix(g.math('MULTIPLY', dust, 0.35), lin(col), lin("#54565a"))
    r = g.math('ADD', rough, g.math('MULTIPLY', g.math('SUBTRACT', g.noise(55, 4, (1, 1, 0.45)), 0.5), 0.32))
    nrm = g.bump(g.noise(900, 1.5), peel, 0.00012)
    q = g.N.new("ShaderNodeMapping"); q.inputs["Rotation"].default_value = (0, math.radians(62), 0); g.L.new(g.co, q.inputs[0])      # rubs from trolleys and tools: thin, slanting, in patches
    rub = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (1500, 1500, 22), vec=q.outputs[0]), 0.66, 0.72), g.ramp(g.noise(17, 2), 0.50, 0.66))
    base = g.mix(g.math('MULTIPLY', rub, 0.55), base, lin("#8a8882"))
    met = 0.0
    if wear or chips:
        n = g.noise(420, 4, rough=0.65)
        w = g.math('ADD', g.attr("wear"), g.math('MULTIPLY', g.math('SUBTRACT', n, 0.5), 1.1)) if wear else None
        edge = g.ramp(w, 0.50, 0.60) if wear else g.ramp(n, 1 - chips, 1 - chips + 0.02)
        scr = g.math('MULTIPLY', g.attr("scr"), 0.8) if wear else 0.0
        met = g.math('MAXIMUM', edge, scr)
        base = g.mix(met, base, lin("#a3a8ac")); r = g.math('ADD', g.math('MULTIPLY', r, g.math('SUBTRACT', 1.0, met)), g.math('MULTIPLY', met, 0.48))
    g.set(Base_Color=base, Roughness=r, Normal=nrm, Metallic=g.math('MULTIPLY', met, 0.6)); return g.m
def steel(name, col, rough, grain=(2600, 1, 26), scale=1.0, amt=0.10, bump=0.10, polar=None):
    """Bare satin metal: a fine grain in one direction, oil from hands, scratches in 'scr'."""
    g = G(name)
    if polar:                                   # turned on a lathe: the grain runs round the centre
        sub = g.N.new("ShaderNodeVectorMath"); sub.operation = 'SUBTRACT'; g.L.new(g.co, sub.inputs[0]); sub.inputs[1].default_value = polar
        ln = g.N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; g.L.new(sub.outputs[0], ln.inputs[0])
        cb = g.N.new("ShaderNodeCombineXYZ"); g.L.new(ln.outputs["Value"], cb.inputs[0]); gr = g.noise(5200, 2, vec=cb.outputs[0])
    else: gr = g.noise(scale, 2, grain)
    oil = g.ramp(g.noise(46, 4), 0.36, 0.68); scr = g.attr("scr")
    r = g.math('ADD', g.math('ADD', rough - 0.05, g.math('MULTIPLY', oil, 0.14)), g.math('MULTIPLY', g.math('SUBTRACT', gr, 0.5), amt * 2))
    r = g.math('ADD', r, g.math('MULTIPLY', scr, 0.18))
    grime = g.math('MULTIPLY', g.attr("grime"), 0.85)
    g.set(Metallic=1.0, Base_Color=g.mix(grime, g.mix(g.math('MULTIPLY', oil, 0.25), lin(col), lin("#6f6a62")), lin("#0d0c0b")), Roughness=r,
          Normal=g.bump(scr, 0.35, -0.00006, g.bump(gr, bump, 0.00002)))
    return g.m
STILE = coat("stile", "#272b2e", 0.46, 0.30, wear=True)
HOUSE = coat("housing", "#0f1012", 0.40, 0.16, wear=True)
LEVER = coat("lever", "#141517", 0.36, 0.12, wear=True)
PERF = coat("perf", "#2c3134", 0.46, 0.10, wear=True)
PLUG = steel("plug", "#a2a8b0", 0.34, polar=(0, 0, 0), amt=0.12, bump=0.35)
SCREW = steel("screw", "#848d98", 0.42, polar=(0, 0, 0))
ZINC = steel("zinc", "#7f868d", 0.44, grain=(200, 200, 200), amt=0.06, bump=0.04)
g = G("black"); g.set(Base_Color=(0.004, 0.004, 0.004, 1), Roughness=0.6); BLACK = g.m

# ── the hero leaf ────────────────────────────────────────────────────────────
XL, XR, YA, YE, RW = -0.36, 0.84, -0.546, 12.054, 0.60                          # the rows' front planes, the row's ends, a rack's width
HINGE = Vector((XL + 0.026, 0.664, 0.700)); OPEN = math.radians(34)            # the leaf stands 34 degrees open; its far edge is free
door = bpy.data.objects.new("door", None); sc.collection.objects.link(door); door.location = HINGE; door.rotation_euler = (0, 0, math.pi / 2 - OPEN)
def bar(name, u0, u1, v0, v1, front, depth, R, mat, seed, dv=1.0):
    """A long folded-steel member: a cross-section with rounded edges swept up the door, its edges marked as worn."""
    rnd = np.random.default_rng(seed); prof = []
    for k in range(9): a = math.pi / 2 * k / 8; prof.append((u0 + R - R * math.cos(a), front - R + R * math.sin(a)))
    n = max(2, int((u1 - u0) / 1.5)); prof += [(u0 + R + (u1 - u0 - 2 * R) * k / n, front) for k in range(1, n)]
    for k in range(9): a = math.pi / 2 * k / 8; prof.append((u1 - R + R * math.sin(a), front - R + R * math.cos(a)))
    prof = [(u0, front - depth)] + prof + [(u1, front - depth)]
    p = np.array(prof); vs = np.arange(v0, v1 + dv, dv); n, m = len(p), len(vs)
    P = np.zeros((m, n, 3)); P[..., 0] = p[:, 0]; P[..., 1] = -p[:, 1]; P[..., 2] = vs[:, None]
    e = np.minimum(p[:, 0] - u0, u1 - p[:, 0]); w = np.clip(1.0 - np.abs(e - R * 0.35) / (R * 1.1), 0, 1) * 0.56
    lo = np.interp(vs, np.arange(v0 - 40, v1 + 80, 22.0), rnd.random(len(np.arange(v0 - 40, v1 + 80, 22.0))))
    wear = w[None, :] * (0.55 + 0.6 * lo[:, None]); i = np.arange(m * n).reshape(m, n)
    f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    return mesh(name, P.reshape(-1, 3) * MM, f, mat, door, attrs={"wear": wear, "scr": np.zeros(m * n)})
def scratches(shape, u, v, lines, soft=0.8):
    from PIL import Image, ImageDraw
    k = 3; im = Image.new("L", (shape[1] * k, shape[0] * k), 0); dr = ImageDraw.Draw(im)
    for (a, b), (c, e), op, w in lines:
        X = lambda q: (q - u[0]) / (u[1] - u[0]) * k; Y = lambda q: (q - v[0]) / (v[1] - v[0]) * k
        dr.line([X(a), Y(b), X(c), Y(e)], fill=int(255 * op), width=w)
    return np.asarray(im.resize((shape[1], shape[0]), Image.BOX), np.float32) / 255
bar("stile_hinge", 0, 40, -420, 420, 0.0, 22, 2.6, STILE, 1)
lock_ = bar("stile_lock", 230, 300, -420, 420, 0.0, 22, 2.6, STILE, 7)
def knocks(o):
    """Where trolleys and rails have caught the free edge: the paint is gone in uneven bites, up to a centimetre in, and scraped beside them."""
    n = len(o.data.vertices); co_ = np.empty(n * 3, np.float32); o.data.vertices.foreach_get("co", co_); co_ = co_.reshape(-1, 3) / MM; a = o.data.attributes["wear"]; w = np.empty(n, np.float32); a.data.foreach_get("value", w)
    r = np.random.default_rng(17); e = 300 - co_[:, 0]; z = co_[:, 2]; add = np.zeros(n)
    for z0, hz, deep, s in [(-118, 30, 6.5, .75), (-60, 9, 4.0, .6), (22, 16, 5.0, .7), (96, 7, 3.5, .6), (150, 22, 5.0, .6), (-190, 14, 8.0, .7)] + [(r.uniform(-230, 210), r.uniform(1.5, 5), r.uniform(1.5, 4), .62) for _ in range(12)]:
        add = np.maximum(add, 1.3 * s * np.exp(-((z - z0) / hz) ** 2) * np.exp(-(np.maximum(e, 0) / deep) ** 2))
    a.data.foreach_set("value", np.maximum(w * 1.12, add + w * .35).astype(np.float32))
knocks(lock_)
def rail(v0, v1):
    """A cross-member spot-welded behind the sheet, its front level with the stiles."""
    boxes("rail", [(0.0385, 0.2315, 0.0006, 0.018, v0 * MM, v1 * MM)], STILE, door, 0.0016)
rail(-196, -160)
def perforated():
    """One sheet of punched steel: hexagonal cells, each with a 6 mm hole that has a rolled edge and a wall. Real holes, no texture."""
    P, r, t, n = 8.0, 3.0, 1.5, 24; dy = P * math.sqrt(3) / 2; an = np.arange(n) * 2 * math.pi / n
    hexr = (P / 2) / np.cos((an + math.pi / 6) % (math.pi / 3) - math.pi / 6)  # the cell's outline: flats toward its six neighbours
    prof = [(None, 0.0), (r + 0.42, 0.0), (r + 0.12, 0.10), (r, 0.40), (r, t), (None, t)]
    ring_ = np.stack([np.stack([(hexr if q is None else q) * np.cos(an), np.full(n, d), (hexr if q is None else q) * np.sin(an)], -1) for q, d in prof])
    base = ring_.reshape(-1, 3); k = np.arange(n); f0 = np.concatenate([np.stack([a * n + k, (a + 1) * n + k, (a + 1) * n + (k + 1) % n, a * n + (k + 1) % n], -1) for a in range(5)])
    solid = np.concatenate([base[:n], ])
    V_, F_, wr, N4, m = [], [], [], [], 0; rnd = np.random.default_rng(3); lo = rnd.random((14, 30)); caps = []
    for j in range(-49, 50):
        for i in range(-1, 28):
            u, v = 32 + i * P + (P / 2 if j % 2 else 0), j * dy
            if not 34 < u < 238: continue
            hole = 47 < u < 224 and not (-203 < v < -153) and abs(v) < 400
            w = np.zeros(6 * n)
            if hole:
                q = lo[min(13, int((v + 420) / 62)), min(29, int(u / 11))]; w[n:3 * n] = 0.20 + 0.28 * q
                V_.append(base + (u, 0, v)); F_.append(f0 + m); wr.append(w); m += 6 * n
            else: V_.append(solid + (u, 0, v)); caps.append(list(range(m, m + n))); wr.append(w[:n]); m += n
    V_ = np.concatenate(V_) + (0, 2.6, 0); faces = np.concatenate(F_).tolist() + caps
    o = mesh("perforated", V_ * MM, faces, PERF, door, attrs={"wear": np.concatenate(wr), "scr": np.zeros(m)}); o.data.set_sharp_from_angle(angle=math.radians(35)); return o
perforated()

# the swing handle: a die-cast housing with a pocket, a tapered lever, the key cylinder under it
HU = 266.0; st = 0.25
u = np.arange(-19, 19 + st, st); v = np.arange(-106, 96 + st, st); U, V = np.meshgrid(u, v)
d = rrect(U, V, 0, -5, 18, 100, 10); h = dome(d, 9.0, 2.8)
pk = rrect(U, V, 0, 14, 13.2, 74, 9); h = np.where(pk > 0, np.maximum(9.0 - 6.5 * np.clip(pk / 1.2, 0, 1) ** 0.8, 2.5), h)
rc = np.hypot(U, V + 82); h = np.where((rc < 12.6) & (d > 3), h - 0.8 * np.clip((12.6 - rc) / 0.5, 0, 1), h)
rr = random.Random(4)
def lines(n, a, b, L, r):
    out = []
    for _ in range(n):
        p = (r.uniform(-a, a), r.uniform(*b)); q = r.uniform(-1.9, -1.2); l = r.uniform(*L); out.append((p, (p[0] + l * math.cos(q), p[1] + l * math.sin(q)), r.uniform(0.2, 0.8), r.choice([1, 1, 2])))
    return out
kx = [((x := 13 * math.cos(a_ := rr.uniform(0, 6.3))) and (x, -82 + 13 * math.sin(a_)), (x + rr.uniform(-4, 4), -82 + 13 * math.sin(a_) + rr.uniform(-4, 4)), rr.uniform(0.3, 1), 1) for _ in range(9)]
hw = convex(h, 1.9, 7.0) * 0.95
field("housing", u, v, h, d > 0, HOUSE, door, y0=0.2, attrs={"wear": hw, "scr": scratches(h.shape, u, v, kx + lines(8, 16, (-100, 90), (2, 9), rr))}).location = (HU * MM, 0, 0)
u = np.arange(-13, 13 + st, st); v = np.arange(-60, 86 + st, st); U, V = np.meshgrid(u, v)
wid = 9.0 + 3.0 * np.clip((V + 58) / 140, 0, 1)                                 # wider toward the pivot at its top
d = np.minimum(rrect(U, V, 0, 13, 12.2, 71, 8), wid - np.abs(U)); rise = 4.2 * np.clip((20 - V) / 76, 0, 1) ** 2
h = dome(d, 6.4, 2.6) + (1.5 * (1 - (U / 12.5) ** 2) + rise) * np.clip(d / 2.6, 0, 1)
pv = np.hypot(U, V - 70); h = np.where(pv < 6.2, h - 0.9 * np.clip((6.2 - pv) / 0.5, 0, 1), h)
grip = np.exp(-(((V + 32) / 26) ** 2)) * np.clip(1 - np.abs(U) / 13, 0, 1)      # where hands have polished the paint thin
lw = convex(h, 1.5, 5.0) * (0.62 + 0.5 * grip) + 0.10 * grip
field("lever", u, v, h, d > 0, LEVER, door, y0=4.4, attrs={"wear": lw, "scr": scratches(h.shape, u, v, lines(16, 10, (-54, 80), (3, 16), rr))}).location = (HU * MM, 0, 0)
s2 = 0.14
u = np.arange(-12, 12 + s2, s2); U, V = np.meshgrid(u, u); R = np.hypot(U, V)
h = dome(11.4 - R, 3.2, 1.4); h = np.where(R < 8.8, 2.5, h); h = np.where((R < 8.8) & (R > 8.45), 1.0, h); h = np.where(R <= 8.45, 2.7 - 0.4 * np.clip((R - 7.9) / 0.5, 0, 1), h)
slot = (np.abs(U - 0.35 * np.clip(3 * np.sin((V + 0.6) * 1.1), -1, 1)) < 0.65) & (np.abs(V) < 4.3); h = np.where(slot, -6.0, h)
cs = scratches(h.shape, u, u, [((3 * math.cos(q), 3 * math.sin(q)), (rr.uniform(4, 8) * math.cos(q), rr.uniform(4, 8) * math.sin(q)), rr.uniform(0.3, 0.9), 1) for q in [rr.uniform(0, 6.3) for _ in range(18)]])
field("cylinder", u, u, h, R < 11.4, [PLUG, BLACK], door, y0=7.6, attrs={"scr": cs, "grime": np.exp(-((R - 8.62) / 0.4) ** 2)}, midx=slot.astype(int)).location = (HU * MM, 0, -0.082)
def screw(uu, vv, front, r, turn):
    n = np.arange(-r - 0.4, r + 0.41, 0.15); U, V = np.meshgrid(n, n); R = np.hypot(U, V); T = np.arctan2(V, U)
    h = 0.52 * r * np.sqrt(np.maximum(1 - (R / (r * 1.06)) ** 2, 0)); inn = np.clip((r * (0.45 + 0.07 * np.cos(6 * T + turn)) - R) / 0.3, 0, 1); h = h * (1 - inn) + inn * 0.10 * r
    field("screw", n, n, h, R < r, SCREW, door, y0=front, attrs={"scr": 0 * R, "grime": inn * 0.8}).location = (uu * MM, 0, vv * MM)

# the "door open" lamp: a threaded bezel, a moulded amber lens over one lamp
def lens_mat():
    g = G("lamp"); lw_ = g.N.new("ShaderNodeLayerWeight"); lw_.inputs[0].default_value = 0.35
    rib = g.noise(900, 1); e = g.math('ADD', g.ramp(lw_.outputs["Facing"], 0.0, 0.75, 1.0, 0.16), g.math('MULTIPLY', g.math('SUBTRACT', rib, 0.5), 0.25))
    g.set(Base_Color=lin("#7a4600"), Roughness=0.34, Specular_IOR_Level=0.3, Emission_Color=(1.0, 0.43, 0.0, 1), Emission_Strength=g.math('MULTIPLY', e, 0.62)); g.m.cycles.emission_sampling = 'NONE'; return g.m
u = np.arange(-7.4, 7.4 + s2, s2); U, V = np.meshgrid(u, u); R = np.hypot(U, V)
h = np.where(R < 4.6, 1.6 + 2.6 * np.sqrt(np.maximum(1 - (R / 4.75) ** 2, 0)), dome(7.2 - R, 2.6, 1.0))
LV = 124.0
field("lamp", u, u, h, R < 7.2, [ZINC, lens_mat()], door, y0=0.0, attrs={"scr": 0 * R, "grime": np.exp(-((R - 4.8) / 0.45) ** 2)}, midx=(R < 4.6).astype(int)).location = (HU * MM, 0, LV * MM)

# the lift-off hinge: a leaf on the door, a leaf on the rack's post, three knuckles on one pin
def knuckle(z0, z1, r, mat):
    n = 40; pr = [(r - .8, z0), (r, z0 + .8), (r, z1 - .8), (r - .8, z1)]; v = [((-8 + q * math.cos(2 * math.pi * i / n)) * MM, (-1.0 + q * math.sin(2 * math.pi * i / n)) * MM, z * MM) for q, z in pr for i in range(n)]
    f = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(3) for i in range(n)] + [tuple(reversed(range(n))), tuple(range(3 * n, 4 * n))]
    o = mesh("knuckle", v, f, mat, door, attrs={"wear": np.array([.5, .25, .25, .5]).repeat(n), "scr": np.zeros(4 * n)}); o.data.set_sharp_from_angle(angle=math.radians(50))
HZ = 8.0
for a, b in ((-42, -15), (-14, 14), (15, 42)): knuckle(HZ + a, HZ + b, 6.6, ZINC if a == -14 else STILE)
knuckle(HZ - 46, HZ + 46, 3.4, ZINC)
boxes("hingeleaf", [(-0.004, 0.031, -0.0028, 0.0, (HZ - 40) * MM, (HZ + 40) * MM)], STILE, door, 0.0009)
for z in (-26, 26): screw(19, HZ + z, 2.8, 4.6, z)

# ── the aisle ────────────────────────────────────────────────────────────────
def soft(name, col, rough, metallic=0.0, var=0.0, scale=6.0, dust=0.0):
    """Paint and metal that is never in focus: broken gloss, dust on what faces up."""
    g = G(name); n = g.noise(scale, 3); base = lin(col)
    if dust: base = g.mix(g.math('MULTIPLY', g.ramp(g.noise(scale * 0.7, 4), 0.38, 0.70), dust), base, lin("#7a7c7c"))
    g.set(Base_Color=base, Roughness=g.ramp(n, 0.3, 0.7, rough - var, rough + var) if var else rough, Metallic=metallic); return g.m
def meshdoor():
    """A perforated door further off: finer than the lens resolves there, so it is its average, with the lips of the machines behind just showing."""
    g = G("meshdoor"); sp = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, sp.inputs[0]); c = g.N.new("ShaderNodeCombineXYZ")
    fl = g.math('FLOOR', g.math('DIVIDE', sp.outputs[1], RW)); g.L.new(fl, c.inputs[1]); g.L.new(sp.outputs[2], c.inputs[2])
    b = g.ramp(g.noise(1.0, 1, (1, 7.3, 13), vec=c.outputs[0]), 0.54, 0.62); fine = g.ramp(g.noise(1.0, 0, (1, 5.1, 46), vec=c.outputs[0]), 0.50, 0.60)
    s = g.math('MULTIPLY', b, fine); g.set(Base_Color=g.mix(g.math('MULTIPLY', s, 0.62), lin("#111417"), lin("#8a949b")), Roughness=0.50, Specular_IOR_Level=0.35); return g.m
MD = {"frame": soft("frame", "#2b3035", 0.42, var=0.08), "post": soft("post", "#4d555c", 0.42, var=0.10, dust=0.15), "carc": soft("carc", "#121416", 0.5), "mesh": meshdoor(), "handle": soft("handle", "#15181a", 0.36),
      "zinc": soft("zinc", "#7a8288", 0.42, 0.9, 0.08), "unit": soft("unit", "#2b3035", 0.42), "lip": soft("lip", "#b4bdc4", 0.40, 0.8), "cable": soft("cable", "#1c3a4c", 0.55), "cable2": soft("cable2", "#5a6165", 0.55), "cable3": soft("cable3", "#15181a", 0.55)}
M = {k: [] for k in MD}; hr = random.Random(31); LAMPS = []
def leaf(X, y0, y1, hside, z0=0.10, z1=1.965):
    """One closed perforated leaf, with its folded frame, cross rails, handle and hinges. hside: +1 when the hinges are at y1."""
    w = 0.036; M["post"] += [(*X(-.022, 0), y0, y0 + w, z0, z1), (*X(-.022, 0), y1 - w, y1, z0, z1), (*X(-.022, 0), y0 + w, y1 - w, z0, z0 + .05), (*X(-.022, 0), y0 + w, y1 - w, z1 - .05, z1), (*X(-.020, 0), y0 + w, y1 - w, 0.565, 0.605), (*X(-.020, 0), y0 + w, y1 - w, 1.36, 1.40)]
    M["mesh"].append((*X(-.012, -.010), y0 + w, y1 - w, z0 + .05, z1 - .05))
    yh = y0 + .020 if hside > 0 else y1 - .020; M["handle"] += [(*X(-.036, -.022), yh - .016, yh + .016, .87, 1.07), (*X(-.047, -.034), yh - .010, yh + .010, .91, 1.055)]; M["zinc"].append((*X(-.040, -.034), yh - .008, yh + .008, .880, .898))
    yg = y1 + .001 if hside > 0 else y0 - .001; M["zinc"] += [(*X(-.030, -.016), yg - .006, yg + .006, z, z + .085) for z in (.24, 1.0, 1.74)]
OPENR = (4, 5, 7, 10, 12, 13)
def machines(X, y0, y1, seed):
    """A rack without doors: rails, servers of several heights with ears, handles, drive bays and vents, blanking plates, a gap, patch leads down one side."""
    r = random.Random(seed); z = .11; a, b = y0 + .058, y1 - .058
    M["lip"] += [(*X(.028, .032), yy, yy + .020, .1, 1.96) for yy in (y0 + .036, y1 - .056)]
    while z < 1.90:
        n = r.choice((1, 1, 2, 2, 2, 4)); hU = n * .04445; kind = r.random()
        if z + hU > 1.96: break
        if kind < .10: M["carc"].append((*X(.30, .31), a, b, z, z + hU))        # nothing mounted here
        else:
            out = r.uniform(.012, .026); M["unit"].append((*X(out, .7), a, b, z + .002, z + hU - .003)); M["lip"].append((*X(out - .004, out), a, b, z + .002, z + .008))
            M["zinc"] += [(*X(out - .042, out - .032), yy, yy + .010, z + .010, z + hU - .010) for yy in (a + .006, b - .016)]
            if n > 1 and kind > .35:
                m = 8 if n == 2 else 12; w = (b - a - .08) / m
                M["handle"] += [(*X(out - .006, out), a + .04 + k * w + .003, a + .04 + (k + 1) * w - .003, z + .014, z + hU - .010) for k in range(m)]; M["zinc"] += [(*X(out - .009, out - .005), a + .04 + k * w + .006, a + .04 + k * w + .014, z + .018, z + hU - .016) for k in range(m)]
            if r.random() < .13 and sum(q[4] == seed for q in LAMPS) < 2: LAMPS.append((X(out - .010, out)[0], r.uniform(a + .05, b - .03), z + hU * .5 + r.uniform(-.006, .006), r.choice((0, 0, 1)), seed))
        z += hU
    for k in range(9):
        yy = y0 + .020 + (k % 3) * .012; zs = np.linspace(.15, 1.9, 40); ph = r.uniform(0, 6); an = np.arange(7) * 2 * math.pi / 7; x_ = X(.005, .006)[0]
        q = np.stack([x_ + .010 * (k // 3 - 1) + .006 * np.sin(zs * 5 + ph), yy + .008 * np.sin(zs * 3.7 + ph), zs], -1); V = q[:, None] + np.stack([np.cos(an) * .005, np.sin(an) * .005, 0 * an], -1)[None]; e = np.arange(280).reshape(-1, 7); j = np.roll(e, -1, 1)
        mesh("lead", V.reshape(-1, 3), np.stack([e[:-1], j[:-1], j[1:], e[1:]], -1).reshape(-1, 4), MD[r.choice(("cable", "cable2", "cable3"))])
NR = round((YE - YA) / RW); HERO = 2
for side, x in ((-1, XL), (1, XR)):
    X = lambda a, b: tuple(sorted((x + side * a, x + side * b)))              # a..b metres behind the front plane
    for i in range(NR):
        y0 = YA + i * RW; y1 = y0 + RW; hero = side < 0 and i == HERO
        M["frame"] += [(*X(0, .045), y0 + .001, y0 + .012, .02, 2.0), (*X(0, .045), y1 - .012, y1 - .001, .02, 2.0), (*X(-.004, .9), y0 + .001, y1 - .001, 1.97, 2.0), (*X(-.004, .9), y0 + .001, y1 - .001, .03, .095)]
        M["zinc"] += [(*X(.02, .05), yy, yy + .03, 0, .03) for yy in (y0 + .05, y1 - .08)]       # levelling feet
        M["carc"] += [(*X(.045, .9), y0 + .001, y0 + .004, .09, 1.97), (*X(.88, .9), y0, y1, .09, 1.97)]
        ym = (y0 + y1) / 2; op = hr.random()
        if side < 0:                                                          # split doors: this is the racks' back
            if not hero: leaf(X, y0 + .006, ym - .002, -1)
            leaf(X, ym + .002, y1 - .006, 1)
        elif i not in OPENR: leaf(X, y0 + .006, y1 - .006, 1 if i % 2 else -1)
        else: machines(X, y0, y1, i)
        if hero:                                                              # what stands behind the open leaf
            z = .14; k = 0
            while z < 1.9:
                n = (2, 1, 1, 2, 4, 1, 2)[k % 7]; hU = n * .04445; k += 1; M["unit"].append((*X(.12, .5), y0 + .06, y1 - .06, z + .002, z + hU - .002)); M["lip"].append((*X(.112, .12), y0 + .06, y1 - .06, z + .001, z + .009)); z += hU
            M["zinc"] += [(*X(.10, .13), y0 + .035, y0 + .058, .1, 1.95)]
        if not hero and (side, i) in ((1, 6), (-1, 5), (1, 9), (-1, 8), (1, 13), (1, 7), (-1, 12)): LAMPS.append((x - side * .006, hr.uniform(y0 + .12, y1 - .12), hr.uniform(.35, 1.75), hr.choice((0, 0, 1)), -1))
def tray(x0, x1, z, seed):
    """A wire basket over the row, full of cable that wanders and dips between the hangers."""
    r = random.Random(seed); it = [(xx, xx + .006, YA, YE, zz, zz + .006) for xx, zz in ((x0, z), (x0, z + .06), (x1, z), (x1, z + .06))]
    it += [(x0, x1, y, y + .006, z - .003, z + .003) for y in np.arange(YA, YE, .15)] + [(xx, xx + .006, y, y + .006, z, z + .06) for xx in (x0, x1) for y in np.arange(YA, YE, .15)]
    it += [(xx, xx + .012, y, y + .012, z, 3.4) for xx in (x0 - .012, x1 + .006) for y in np.arange(YA + .6, YE, 1.8)] + [(x0 - .02, x1 + .02, y - .01, y + .022, z - .03, z - .006) for y in np.arange(YA + .6, YE, 1.8)]
    M["zinc"] += it
    for k in range(11):
        cx, cz, rad, ph = r.uniform(x0 + .03, x1 - .03), z + r.uniform(.02, .075), r.choice((.008, .010, .014)), r.uniform(0, 6); ys = np.arange(YA, YE, .12); n = 7
        c = np.stack([cx + .018 * np.sin(ys * 1.3 + ph) + .008 * np.sin(ys * 3.1 + ph), ys, cz + .006 * np.sin(ys * 2.3 + ph)], -1); an = np.arange(n) * 2 * math.pi / n
        V = c[:, None] + np.stack([np.cos(an) * rad, 0 * an, np.sin(an) * rad], -1)[None]; q = np.arange(len(ys) * n).reshape(-1, n); j = np.roll(q, -1, 1)
        mesh("cable", V.reshape(-1, 3), np.stack([q[:-1], j[:-1], j[1:], q[1:]], -1).reshape(-1, 4), MD[r.choice(("cable", "cable2", "cable3"))])
tray(XL - .42, XL - .10, 2.16, 1); tray(XR + .10, XR + .42, 2.16, 2)
for k in range(9):                                                            # drops from the tray into the racks' tops
    s, x = hr.choice(((-1, XL), (1, XR))); y = YA + (2 + k * 2 + hr.uniform(.2, .7)) * RW; M["cable3"].append((*sorted((x + s * .14, x + s * .19)), y, y + .06, 1.99, 2.18))
for k, it in M.items():
    if it: boxes("m_" + k, it, MD[k], None, 0.0022 if k in ("post", "handle", "frame", "lip") else 0.0, 2)

def bridge(y, z):
    """A ladder tray that crosses the aisle from row to row, with its cable."""
    x0, x1 = XL - .3, XR + .3; it = [(x0, x1, y + d, y + d + .012, z, z + .07) for d in (0, .30)] + [(x, x + .02, y, y + .31, z + .008, z + .02) for x in np.arange(x0, x1, .22)] + [(x, x + .012, y + d, y + d + .012, z, 3.4) for x in (XL + .05, XR - .06) for d in (0, .30)]
    boxes("bridge", it, MD["zinc"], None, .001, 1); r = random.Random(int(y * 10))
    for k in range(9):
        xs = np.linspace(x0, x1, 40); ph = r.uniform(0, 6); rad = r.choice((.010, .013, .017)); an = np.arange(8) * math.pi / 4; q = np.stack([xs, y + .04 + k * .028 + .012 * np.sin(xs * 4 + ph), z + .035 + .012 * (k % 2) + .008 * np.sin(xs * 5 + ph)], -1)
        V = q[:, None] + np.stack([0 * an, np.cos(an) * rad, np.sin(an) * rad], -1)[None]; e = np.arange(320).reshape(-1, 8); j = np.roll(e, -1, 1)
        mesh("bcable", V.reshape(-1, 3), np.stack([e[:-1], j[:-1], j[1:], e[1:]], -1).reshape(-1, 4), MD[r.choice(("cable", "cable2", "cable3"))])
bridge(9.0, 2.34)
# the raised floor: 600 mm tiles, a dark joint, edges worn pale by trolleys; some tiles are pierced for the cold air
def floor_mat(vent):
    g = G("vent" if vent else "tile"); sp = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, sp.inputs[0])
    def edge(c, o): return g.math('MULTIPLY', g.math('SUBTRACT', 0.5, g.math('ABSOLUTE', g.math('SUBTRACT', g.math('FRACT', g.math('DIVIDE', g.math('SUBTRACT', c, o), RW)), 0.5))), RW)
    e = g.math('MINIMUM', edge(sp.outputs[0], XL), edge(sp.outputs[1], YA)); n = g.noise(34, 4, rough=0.65)
    wear = g.math('MULTIPLY', g.ramp(e, 0.004, 0.030, 1.0, 0.0), g.ramp(n, 0.44, 0.60)); grime = g.ramp(g.noise(2.6, 4), 0.38, 0.66)
    track = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (34, 1.1, 1)), 0.56, 0.68), 0.6); c = g.mix(g.math('MULTIPLY', grime, 0.6), lin("#363c41"), lin("#191c1f"))
    c = g.mix(g.math('MULTIPLY', track, 0.5), c, lin("#1b1e20")); c = g.mix(g.math('MULTIPLY', wear, 0.8), c, lin("#a3a9ac")); hole = 0.0
    tn = g.N.new("ShaderNodeTexWhiteNoise"); cb = g.N.new("ShaderNodeCombineXYZ"); g.L.new(g.math('FLOOR', g.math('DIVIDE', g.math('SUBTRACT', sp.outputs[0], XL), RW)), cb.inputs[0]); g.L.new(g.math('FLOOR', g.math('DIVIDE', g.math('SUBTRACT', sp.outputs[1], YA), RW)), cb.inputs[1]); g.L.new(cb.outputs[0], tn.inputs[0])
    c = g.mix(g.math('MULTIPLY', tn.outputs["Value"], 0.55), c, lin("#1c2023"))
    if vent:
        hx, hy = (g.math('SUBTRACT', g.math('FRACT', g.math('MULTIPLY', o, 40.0)), 0.5) for o in (sp.outputs[0], sp.outputs[1])); r = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', hx, hx), g.math('MULTIPLY', hy, hy)))
        hole = g.math('MULTIPLY', g.ramp(r, 0.38, 0.44, 1.0, 0.0), g.ramp(e, 0.040, 0.042)); c = g.mix(hole, c, lin("#030404"))
    g.set(Base_Color=c, Roughness=g.math('ADD', g.ramp(grime, 0, 1, 0.36, 0.52), g.math('MULTIPLY', wear, 0.12)), Specular_IOR_Level=g.math('MULTIPLY', g.math('SUBTRACT', 1.0, hole), 0.34) if vent else 0.34); return g.m
tiles = {0: [], 1: []}
for i in range(-2, 4):
    for j in range(NR + 2):
        v_ = i in (0, 1) and (i, j) in ((0, 6), (1, 7), (0, 9), (1, 9), (1, 12), (0, 13), (1, 5), (0, 16), (1, 17)); h_ = hr.uniform(-.0012, .0006)
        tiles[v_].append((XL + i * RW + .0022, XL + (i + 1) * RW - .0022, YA + j * RW + .0022, YA + (j + 1) * RW - .0022, -.03, h_))
for v_, it in tiles.items(): boxes("tiles%d" % v_, it, floor_mat(v_), None, 0.0016, 2)
boxes("void", [(-3, 3, YA - 1, YE + 2, -.35, -.32)], BLACK); boxes("ceiling", [(XL - 1.2, XR + 1.2, YA, YE + 1.4, 3.40, 3.42)], soft("ceil", "#1d2022", 0.8))
# the far end: a wall with a steel double door, its kick plates, frame and push bars, a riser pipe
WALL = soft("wall", "#59626a", 0.75, var=0.05, scale=2.0, dust=0.3); PANEL = soft("panel", "#262d33", 0.45, var=0.1, dust=0.1); yw = YE + 1.25; xc = (XL + XR) / 2
boxes("wall", [(XL - 1.4, XR + 1.4, yw, yw + .1, 0, 3.4)], WALL); boxes("ends", [(XL - 1.4, XL - .92, YE, yw, 0, 3.4), (XR + .92, XR + 1.4, YE, yw, 0, 3.4)], WALL)
boxes("jamb", [(xc - .80, xc - .74, yw - .05, yw, 0, 2.12), (xc + .74, xc + .80, yw - .05, yw, 0, 2.12), (xc - .80, xc + .80, yw - .05, yw, 2.06, 2.12)], MD["frame"], None, .004)
boxes("leaves", [(xc - .735, xc - .004, yw - .035, yw - .004, .01, 2.055), (xc + .004, xc + .735, yw - .035, yw - .004, .01, 2.055)], PANEL, None, .004)
boxes("doorfit", [(xc - .70, xc - .04, yw - .04, yw - .033, .02, .24), (xc + .04, xc + .70, yw - .04, yw - .033, .02, .24), (xc - .66, xc - .08, yw - .09, yw - .07, 1.0, 1.035), (xc + .08, xc + .66, yw - .09, yw - .07, 1.0, 1.035)], MD["zinc"], None, .003)
def emit(name, col, s):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission")
    e.inputs[0].default_value = col; e.inputs[1].default_value = s; m.node_tree.links.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
LM = [emit("st0", (0.45, 0.80, 1.0, 1), 2.2), emit("st1", (0.40, 1.0, 0.75, 1), 1.4)]
for x, y, z, k, _ in LAMPS: boxes("status", [(x - .004, x + .004, y - .005, y + .005, z - .005, z + .005)], LM[k])

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, spread=180):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy; l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
BLUE = (0.20, 0.52, 1.0)
NS = 6; SY = [0.95 + 2.25 * k for k in range(NS)]                               # the fittings over the aisle; 0 is the one above the hero
# each fitting is a pair that washes the opposite row's doors, as aisle lighting does
SEC = [[area("section%d%s" % (k, s), BLUE, 1.0, 0.22, 1.30, (xc + d * .42, y, 3.05), (xc - d * .60, y, 0.75), 140) for s, d in (("a", -1), ("b", 1))] for k, y in enumerate(SY)]
SP = [40.0, 58, 72, 78, 80, 44]
hero_c = bpy.data.collections.new("hero"); sc.collection.children.link(hero_c)
for o in [o for o in sc.objects if o.parent == door]: hero_c.objects.link(o)
def P(u, out, v): return door.matrix_basis @ Vector((u * MM, -out * MM, v * MM))
for name, col, en, sx, sy, at, tg in (("key", (1.0, 0.74, 0.50), 7.8, .07, .22, P(352, 175, 350), P(235, 0, -20)), ("fill", (0.30, 0.60, 1.0), 2.6, .5, .7, P(520, 900, 200), P(180, 0, 0))):
    o = area(name, col, en, sx, sy, at, tg); o.light_linking.receiver_collection = hero_c; o.light_linking.blocker_collection = hero_c
gl = bpy.data.lights.new("glow", 'POINT'); gl.color = (1.0, 0.42, 0.05); gl.shadow_soft_size = 0.003; gl.energy = 0.006; go = bpy.data.objects.new("glow", gl); sc.collection.objects.link(go); go.location = P(HU, 9, LV); go.visible_camera = False
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.0016, 0.0042, 0.0085, 1.0)

# ── camera and motion ────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.lens = float(os.environ.get("LENS", 45)); cam.sensor_width = 36; cam.clip_start = 0.02
cam.dof.use_dof = True; cam.dof.aperture_fstop = float(os.environ.get("FSTOP", 7.1)); cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
FOC = P(HU, 9, 10); YAW, PITCH = math.radians(5.4), math.radians(0.6)
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF
    loc = Vector((0.034 * math.sin(p), 0.030 * (1 - math.cos(p)) - 0.13, 0.665 + 0.006 * math.sin(p)))
    ax = Vector((-math.sin(YAW + 0.030 * math.sin(p)), math.cos(YAW + 0.030 * math.sin(p)), math.sin(PITCH))).normalized()
    return loc, ax.to_track_quat('-Z', 'Y').to_euler(), (FOC - loc).dot(ax)
STANDBY, ON0, OFF0, LAG, RAMP = 0.20, 3, 204, 12, 20                         # frames: the far end answers first, both ways
def level(k, f):
    """How bright section k is. The clip's first frame is the standby level, so the loop closes in the quiet."""
    f = (f - 1) % NF + 1; q = (NS - 1 - k) * LAG; s = lambda x: (lambda t: t * t * (3 - 2 * t))(min(1.0, max(0.0, x)))
    return STANDBY + (1 - STANDBY) * s((f - ON0 - q) / RAMP) * (1 - s((f - OFF0 - q) / (RAMP + 6)))
prev = None
for f in range(-4, NF + 8):                                                   # the whole loop in every run, past both ends
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for k, o in ((k, o) for k, pair in enumerate(SEC) for o in pair): o.data.energy = SP[k] * level(k, f); o.data.keyframe_insert("energy", frame=f)
# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.15; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 4; cy.transparent_max_bounces = 10
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = True; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
if A.border: b = [float(v) for v in A.border.split(",")]; sc.render.use_border = True; sc.render.use_crop_to_border = True; sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = b
os.makedirs(A.out, exist_ok=True)
if os.environ.get("DRY"): raise SystemExit
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
