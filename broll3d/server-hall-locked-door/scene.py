"""server-hall-locked-door, Blender Cycles: the lock of a steel mesh cage door, sharp; the rows of racks it guards, soft behind.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame:
  the camera drifts sideways on one closed ellipse, so the hall slides behind the woven wire;
  the lock's status light breathes twice; the servers' lights flicker softly, each group a whole number of times.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale (metres). The door: 60 mm steel stiles, 46 mm woven crimped mesh of 3.4 mm wire, a 46 mm wide cast
swing-handle lock with a key cylinder and a 5 mm light pipe. The hall: 750 mm black racks 2.1 m high, two rows, a 1.5 m aisle.
The lock is a set of height fields (0.2 mm grid), so its fillets are real and its paint is worn where the metal is convex.
The status light is the only gold thing. No letter, digit or logo anywhere.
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
        base = g.mix(met, base, lin("#8f9fb2")); r = g.math('ADD', g.math('MULTIPLY', r, g.math('SUBTRACT', 1.0, met)), g.math('MULTIPLY', met, 0.30))
    g.set(Base_Color=base, Roughness=r, Normal=nrm, Metallic=met); return g.m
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
STILE = coat("stile", "#26282a", 0.48, 0.30, wear=True)
HOUSE = coat("housing", "#111214", 0.34, 0.16, wear=True)
LEVER = steel("lever", "#a8aaac", 0.27)
PLUG = steel("plug", "#a2a8b0", 0.24, polar=(0, 0, 0), amt=0.16, bump=0.45)
g = G("black"); g.set(Base_Color=(0.004, 0.004, 0.004, 1), Roughness=0.6); BLACK = g.m
SCREW = steel("screw", "#848d98", 0.34, polar=(0, 0, 0))
def wire_mat():
    g = G("wire"); n = g.noise(300, 4, rough=0.65)
    met = g.ramp(g.math('ADD', g.attr("wear"), g.math('MULTIPLY', g.math('SUBTRACT', n, 0.5), 0.9)), 0.62, 0.74)
    g.set(Base_Color=g.mix(met, lin("#34363a"), lin("#8f9dae")), Metallic=met, Roughness=g.ramp(n, 0.3, 0.7, 0.30, 0.46), Normal=g.bump(g.noise(1500, 1), 0.2, 0.00008)); return g.m

# ── the door ─────────────────────────────────────────────────────────────────
LOCK_Z = 1.02; DYAW = math.radians(42)
door = bpy.data.objects.new("door", None); sc.collection.objects.link(door); door.location = (0, 0, LOCK_Z); door.rotation_euler = (0, 0, DYAW)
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
bar("stile", -32, 34, -420, 420, 0.0, 50, 3.0, STILE, 1)                      # the door's lock stile
bar("clamp", 34.6, 58, -420, 420, -7.0, 6, 1.4, STILE, 2)                     # the bar that clamps the mesh
bar("post", -110, -36.5, -420, 420, 2.0, 60, 3.5, STILE, 3)                   # the fixed post beside it, a 4.5 mm gap
boxes("gap", [(-0.040, -0.028, 0.030, 0.034, -0.42, 0.42)], BLACK, door)
boxes("bolt", [(-0.0385, -0.030, 0.010, 0.024, 0.006, 0.036)], STILE and SCREW, door, 0.0008)      # the bolt across the gap
boxes("backbar", [(0.036, 0.057, 0.0095, 0.016, -0.42, 0.42)], STILE, door)

st = 0.2
u = np.arange(-24, 24 + st, st); v = np.arange(-150, 72 + st, st); U, V = np.meshgrid(u, v)
CV, LV = 22.0, 48.5                                                          # the cylinder's and the light's height
d = rrect(U, V, 0, -42, 23, 108, 15)
h = dome(d, 12.0, 3.4)
pocket = rrect(U, V, 0, -70, 16.6, 77.5, 13.5)                                # the pocket the lever folds into
h = np.where(pocket > 0, np.maximum(12.0 - 9.0 * np.clip(pocket / 1.4, 0, 1) ** 0.8, 3.0), h)
rc = np.hypot(U, V - CV)
h = np.where((rc < 14.6) & (d > 3), h - 0.7 * np.clip((14.6 - rc) / 0.5, 0, 1), h)                         # a shallow seat round the cylinder
rl = np.hypot(U, V - LV); h = np.where(rl < 4.6, h - 0.9 * np.clip((4.6 - rl) / 0.6, 0, 1), h)             # and round the light
rng = np.random.default_rng(5)
def scratches(shape, u, v, lines, soft=0.8):
    from PIL import Image, ImageDraw
    k = 3; im = Image.new("L", (shape[1] * k, shape[0] * k), 0); dr = ImageDraw.Draw(im)
    for (a, b), (c, e), op, w in lines:
        X = lambda q: (q - u[0]) / (u[1] - u[0]) * k; Y = lambda q: (q - v[0]) / (v[1] - v[0]) * k
        dr.line([X(a), Y(b), X(c), Y(e)], fill=int(255 * op), width=w)
    return np.asarray(im.resize((shape[1], shape[0]), Image.BOX), np.float32) / 255
def key_marks(n, r0, r1, seed):
    """Where a hurried key missed the slot: short scratches fanning out from it."""
    r = random.Random(seed); out = []
    for _ in range(n):
        a = r.gauss(-math.pi / 2, 1.1) if r.random() < 0.65 else r.uniform(0, 2 * math.pi); s = r.uniform(r0, r1); L_ = r.uniform(1.0, 5.5); b = r.uniform(0, 2 * math.pi) if r1 > 10 else a + r.gauss(0, 0.45)
        p = (s * math.cos(a), CV + s * math.sin(a)); out.append((p, (p[0] + L_ * math.cos(b), p[1] + L_ * math.sin(b)), r.uniform(0.25, 1.0), r.choice([1, 1, 2])))
    return out
hs = scratches(h.shape, u, v, key_marks(9, 13.5, 17, 6) + [((r_ := random.Random(i)).uniform(-20, 20), r_.uniform(-140, 60)) and
     ((r_.uniform(-20, 20), y := r_.uniform(-140, 60)), (r_.uniform(-20, 20), y + r_.uniform(-9, 9)), r_.uniform(0.15, 0.5), 1) for i in range(10)])
hw = convex(h, 2.2, 9.0) * (0.55 + 0.45 * np.clip((40 - np.abs(V - 10)) / 40, 0, 1))
field("housing", u, v, h, d > 0, HOUSE, door, attrs={"wear": hw, "scr": hs})

# the lever: crowned across, a lifted lip at its free end over the pocket, so a finger can get under it
u = np.arange(-14, 14 + st, st); v = np.arange(-150, 8 + st, st); U, V = np.meshgrid(u, v)
d = rrect(U, V, 0, -73, 13.4, 78, 11.0)
rise = 1.0 + 2.8 * np.clip((V + 46) / 48, 0, 1) ** 2
h = dome(d, 6.0, 2.4) + (1.7 * (1 - (U / 13.4) ** 2) + rise) * np.clip(d / 2.4, 0, 1)
scoop = np.exp(-((U / 8.0) ** 2 + ((V + 12) / 9.0) ** 2) ** 1.6); h = h - 1.5 * scoop
r_ = random.Random(8); ls = scratches(h.shape, u, v, [((a := r_.uniform(-12, 12), b := r_.uniform(-120, 0)), (a + r_.uniform(-3, 3), b + r_.uniform(-14, 14)), r_.uniform(0.15, 0.8), 1) for _ in range(46)])
field("lever", u, v, h, d > 0, LEVER, door, y0=6.4, attrs={"scr": ls, "grime": np.clip(1 - d / 0.9, 0, 1) * 0.6})
boxes("lever_core", [(-0.0125, 0.0125, -0.0066, -0.003, -0.150, -0.030)], BLACK, door)

# the key cylinder: a turned ring, a hairline, the plug with a warded keyway
s2 = 0.12
u = np.arange(-14, 14 + s2, s2); v = np.arange(-14, 14 + s2, s2); U, V = np.meshgrid(u, v); R = np.hypot(U, V)
h = dome(13.2 - R, 3.4, 1.5); h = np.where(R < 10.2, 2.7 - 0.0 * R, h); h = np.where((R < 10.2) & (R > 9.85), 1.2, h)
h = np.where(R <= 9.85, 2.9 - 0.0045 * R ** 2 - 0.45 * np.clip((R - 9.3) / 0.55, 0, 1), h)
off = 0.42 * np.clip(3 * np.sin((V + 0.6) * 1.05), -1, 1)
slot = (np.abs(U - off) < 0.72) & (np.abs(V) < 5.0); lead = np.clip(1.0 - np.maximum(np.abs(U) - 1.55, np.abs(V) - 5.0) / 0.7, 0, 1)
h = np.where((R < 9.3), h - 0.5 * lead, h); h = np.where(slot, -7.0, h)
ks = scratches(h.shape, u, v + CV, key_marks(44, 1.5, 7.5, 12))
gr = np.maximum(np.exp(-((R - 10.0) / 0.45) ** 2), 0.8 * lead * (R < 9.3))
field("cylinder", u, v, h, R < 13.2, [PLUG, BLACK], door, y0=11.2, attrs={"scr": ks, "grime": gr}, midx=slot.astype(int)).location = (0, 0, CV * MM)

# the light pipe: a small gold dome in a dark ring
def light_mat():
    g = G("light"); g.set(Base_Color=lin("#2a1a02"), Roughness=0.40, Emission_Color=(1.0, 0.50, 0.004, 1.0)); return g.m
LIGHT = light_mat()
u = np.arange(-4.4, 4.4 + s2, s2); U, V = np.meshgrid(u, u); R = np.hypot(U, V)
h = np.where(R < 2.75, 0.9 + 0.75 * np.sqrt(np.maximum(1 - (R / 2.8) ** 2, 0)), dome(4.3 - R, 1.9, 0.7)); 
field("light", u, u, h, R < 4.3, [LEVER, LIGHT], door, y0=11.0, attrs={"scr": 0 * R, "grime": np.exp(-((R - 2.8) / 0.4) ** 2)}, midx=(R < 2.7).astype(int)).location = (0, 0, LV * MM)

# tamper-proof screws: a button head, a six-lobed socket with a pin in it
def screw(uu, vv, front, r, turn):
    n = np.arange(-r - 0.4, r + 0.41, 0.15); U, V = np.meshgrid(n, n); R = np.hypot(U, V); T = np.arctan2(V, U)
    h = 0.52 * r * np.sqrt(np.maximum(1 - (R / (r * 1.06)) ** 2, 0)); lob = r * (0.43 + 0.075 * np.cos(6 * T + turn)); inn = np.clip((lob - R) / 0.3, 0, 1)
    h = h * (1 - inn) + inn * 0.10 * r; h = np.where(R < r * 0.15, 0.40 * r, h)
    field("screw", n, n, h, R < r, SCREW, door, y0=front, attrs={"scr": 0 * R, "grime": np.clip(inn * (R > r * 0.15), 0, 1) * 0.8}).location = (uu * MM, 0, vv * MM)
for i, vv in enumerate(range(-300, 301, 75)): screw(46.3, vv + 28, -7.0, 4.6, i * 1.3)
for i, vv in enumerate((-150, -48, 54, 156)): screw(-73, vv, 2.0, 5.6, i * 0.9 + 0.4)

# the mesh: two families of crimped wire, woven, at 45 degrees
def weave():
    P, r, amp, ns = 46.0, 1.7, 1.75, 10; q = math.sqrt(0.5); V_, F_, wr = [], [], []; n0 = 0
    for fam in (0, 1):
        for i in range(-10, 38):
            ts = np.arange(-12 * P, 38 * P, P / 10); s = 1 if fam == 0 else -1
            c = s * np.cos(np.pi * (ts / P + i)); dep = amp * np.sign(c) * np.abs(c) ** 0.7
            a, b = (np.full_like(ts, i * P), ts) if fam == 0 else (ts, np.full_like(ts, i * P))
            uu, vv = (a + b) * q + 45, (b - a) * q
            ok = (uu > 47) & (uu < 1300) & (np.abs(vv) < 420)
            if ok.sum() < 3: continue
            idx = np.where(ok)[0]; sl = slice(idx[0], idx[-1] + 1); uu, vv, dep, m = uu[sl], vv[sl], dep[sl], idx[-1] - idx[0] + 1
            du, dv_ = (q, q) if fam == 0 else (q, -q); nu_, nv_ = -dv_, du
            sl_ = np.gradient(dep, P / 10); ln = np.sqrt(1 + sl_ ** 2)
            for k in range(ns):
                an = 2 * math.pi * k / ns; cn, sn = math.cos(an) * r, math.sin(an) * r
                V_.append(np.stack([uu + nu_ * cn - du * sn * sl_ / ln, -(dep + sn / ln) + 12.8, vv + nv_ * cn - dv_ * sn * sl_ / ln], -1))
                wr.append(np.clip(dep / amp, 0, 1) ** 6 * max(0, math.sin(an)) * 0.72)
            i_ = n0 + np.arange(ns * m).reshape(ns, m); j_ = np.roll(i_, -1, 0)
            F_.append(np.stack([i_[:, :-1], j_[:, :-1], j_[:, 1:], i_[:, 1:]], -1).reshape(-1, 4)); n0 += ns * m
    mesh("weave", np.concatenate(V_) * MM, np.concatenate(F_), wire_mat(), door, attrs={"wear": np.concatenate(wr)})
weave()

# ── the hall: the aisle runs toward +Y ───────────────────────────────────────
CX = 0.118                                                                    # the lens stands about here
XL, XR, Y0, NR, RW = CX - 0.70, CX + 0.80, 1.45, 34, 0.75
HAZE = (0.013, 0.016, 0.019, 1.0)
def hall(name, col, rough, metallic=0.0, var=0.0):
    """Plain materials for things never in focus; air dims them toward a cool grey with distance (no volume needed)."""
    g = G(name); geo = g.N.new("ShaderNodeNewGeometry"); sx = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(geo.outputs["Position"], sx.inputs[0])
    g.set(Base_Color=lin(col), Roughness=rough, Metallic=metallic, Emission_Color=HAZE, Emission_Strength=g.ramp(sx.outputs[1], 3.0, 34.0, 0.0, 1.0))
    if var: g.set(Roughness=g.ramp(g.noise(3.0, 3), 0.35, 0.65, rough - var, rough + var))
    g.m.cycles.emission_sampling = 'NONE'; return g.m
M = {k: [] for k in ("frame", "post", "dark", "unit", "lip", "tray", "cable", "cable2")}
NG = 9; LED = [[] for _ in range(NG)]; hr = random.Random(21); U1 = 0.04445
for side, x in ((-1, XL), (1, XR)):
    for i in range(NR):
        y0 = Y0 + i * RW; y1 = y0 + RW; s = side
        X = lambda a, b: tuple(sorted((x + s * a, x + s * b)))                # a..b metres behind the front plane
        M["frame"] += [(*X(0.02, 1.1), y0 + .002, y0 + .020, 0.02, 2.1), (*X(0.02, 1.1), y1 - .020, y1 - .002, 0.02, 2.1), (*X(0, 1.1), y0, y1, 2.06, 2.12), (*X(0, 1.1), y0, y1, 0.02, 0.09)]
        M["post"] += [(*X(0, 0.055), y0 + .004, y0 + .034, 0.09, 2.06), (*X(0, 0.055), y1 - .034, y1 - .004, 0.09, 2.06)]      # the bright vertical edges
        M["dark"].append((*X(0.13, 0.15), y0 + .03, y1 - .03, 0.09, 2.06))
        # one model of server fills most of a rack: a black front, a metal lip under it, its light always in the same place
        z = 0.12; n = hr.choice((2, 4, 4)); grp = hr.randrange(NG)
        while z + n * U1 < 2.05:
            hU = n * U1; full = hr.random() < 0.93
            if full:
                M["unit"].append((*X(0.004, 0.12), y0 + .036, y1 - .036, z + .020, z + hU - .006)); M["lip"].append((*X(0.000, 0.12), y0 + .036, y1 - .036, z + .001, z + .019))
                zl = z + .008 + hU / 2
                for ya, p in ((y1 - .085, min(0.94, (4.6 / y0) ** 2.6)),):      # a status light by the ear; fewer are lit far down the hall
                    if hr.random() < p: LED[grp if hr.random() < 0.6 else hr.randrange(NG)].append((*X(-0.010, 0.004), ya, ya + .016, zl - .006, zl + .006))
            z += hU
        if hr.random() < 0.4: yy = y0 + hr.uniform(.15, .4); M["cable"].append((*X(0.10, 0.16), yy, yy + .07, 2.1, 2.42))      # cables dropping from the tray
YE = Y0 + NR * RW
for x in (XL - 0.10, XR + 0.10 - 0.40):                                      # wire-basket trays over the front edge of each row, full of cable
    M["tray"] += [(x, x + .004, Y0, YE, 2.42, 2.50), (x + .396, x + .40, Y0, YE, 2.42, 2.50)] + [(x, x + .40, Y0 + k * .30, Y0 + k * .30 + .012, 2.415, 2.42) for k in range(int((YE - Y0) / .30))]
    for k in range(7): M[("cable", "cable2")[k % 3 == 1]].append((x + .02 + k * .052, x + .066 + k * .052, Y0, YE, 2.425, 2.46 + .02 * (k % 2)))
    M["tray"] += [(xx, xx + .012, Y0 + k * 1.8, Y0 + k * 1.8 + .012, 2.42, 3.0) for xx in (x, x + .388) for k in range(int((YE - Y0) / 1.8))]
hm = {"frame": hall("frame", "#0c0d0e", 0.42), "post": hall("post", "#c8cdd2", 0.38, 0.2), "dark": hall("dark", "#050506", 0.6), "unit": hall("unit", "#15171a", 0.38),
      "lip": hall("lip", "#b4bac1", 0.35, 0.3), "tray": hall("tray", "#8f9295", 0.35, 0.7), "cable": hall("cable", "#33485a", 0.5), "cable2": hall("cable2", "#8a8c8c", 0.5)}
for k, it in M.items(): boxes("h_" + k, it, hm[k])
boxes("floor", [(XL - 1.4, XR + 1.4, Y0 - 3.0 + k * 0.6 + .0015, Y0 - 3.0 + k * 0.6 + .5985, -0.03, 0.0) for k in range(60)], hall("floor", "#66696b", 0.24, var=0.07))
boxes("ceiling", [(XL - 1.4, XR + 1.4, Y0, YE + 2, 3.0, 3.02)], hall("ceil", "#2b2d2f", 0.7))
boxes("endwall", [(XL - 1.4, XR + 1.4, YE + 1.5, YE + 1.6, 0, 3.0)], hall("endw", "#4a4d50", 0.6))
def emit(name, col, s):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission")
    e.inputs[0].default_value = col; e.inputs[1].default_value = s; m.node_tree.links.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m, e
lum, _ = emit("luminaire", (1.0, 0.95, 0.88, 1), 2.4)
XC = (XL + XR) / 2
boxes("luminaires", [(XC - .075, XC + .075, y, y + 1.15, 2.86, 2.875) for y in np.arange(Y0 + 1.0, YE, 2.4)], lum)
LEDC = [(0.62, 0.86, 1.0, 1), (0.55, 1.0, 0.86, 1), (0.85, 0.94, 1.0, 1)]
LEDN = []
for k in range(NG):
    m, e = emit("led%d" % k, LEDC[(0, 2, 1, 0, 2, 0, 2, 2, 0)[k]], 8.0); LEDN.append(e); boxes("leds%d" % k, LED[k], m)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy; l.specular_factor = spec
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
LK = (0, 0, LOCK_Z)
area("key", (1.0, 0.84, 0.66), 28.0, 0.14, 0.40, (-0.34, -0.92, LOCK_Z + 0.42), LK)             # a warm lamp, left of the lens and above
area("fill", (0.80, 0.90, 1.0), 2.8, 0.50, 0.62, (0.98, -0.32, LOCK_Z + 0.26), LK)               # cool light from the corridor on the right: what the flat steel mirrors
hl = area("hall", (0.76, 0.89, 1.0), 380.0, 0.9, YE - Y0 - 2, (XC, (Y0 + YE) / 2 + 1, 2.84), (XC, (Y0 + YE) / 2 + 1, 0)); hl.visible_glossy = False
hf = area("hall_front", (0.76, 0.89, 1.0), 85.0, 1.0, 0.3, (XC, Y0 - 0.1, 2.75), (XC, Y0 + 6.0, 1.0)); hf.visible_glossy = False      # the first ceiling light: it picks out the racks' near edges
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.012, 0.015, 1.0)

# ── camera ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.lens = 75.0; cam.sensor_width = 36; cam.clip_start = 0.02
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = float(os.environ.get('FSTOP', 8.0)); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = 0.3
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
DM = Matrix.Translation((0, 0, LOCK_Z)) @ Matrix.Rotation(DYAW, 4, 'Z')
FOC = DM @ Vector((0.004, -0.0145, 0.022)); AIM0 = Vector((0.140, 0.0, LOCK_Z - 0.026))
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF
    loc = Vector((CX + 0.032 * math.sin(p), -0.892 + 0.012 * math.cos(p), LOCK_Z - 0.100 + 0.005 * math.cos(p)))
    aim = AIM0 + Vector((0.006 * math.sin(p), 0, 0))
    ax = (aim - loc).normalized()
    return loc, (ax.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), math.radians(-1.2))).to_euler(), (FOC - loc).dot(ax)
def light_at(f): return 0.95 * (0.80 + 0.20 * math.cos(4 * math.pi * (f - 1) / NF))               # two slow breaths a loop
def led_at(k, f):
    """Each group flickers a whole number of times a loop, never fully off and never abruptly."""
    p = 2 * math.pi * (f - 1) / NF; n = (3, 5, 0, 7, 4, 0, 9, 6, 11)[k]
    return 7.0 * (1.0 if n == 0 else 0.72 + 0.28 * math.tanh(2.2 * math.sin(n * p + k * 1.7) + 0.9 * math.sin((n + 2) * p + k)))
gl = bpy.data.lights.new("glow", 'POINT'); gl.color = (1.0, 0.55, 0.10); gl.shadow_soft_size = 0.002; go = bpy.data.objects.new("glow", gl); sc.collection.objects.link(go)
go.location = DM @ Vector((0, -0.0185, LV * MM)); go.visible_camera = False                      # what the light pipe throws on the housing round it
prev = None; es = LIGHT.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
for f in range(-4, NF + 7):                                                 # well past both ends, so the curves' end handles never reach a rendered frame
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    es.default_value = light_at(f); es.keyframe_insert("default_value", frame=f)
    gl.energy = 0.0035 * light_at(f) / 0.95; gl.keyframe_insert("energy", frame=f)
    for k, e in enumerate(LEDN): e.inputs[1].default_value = led_at(k, f); e.inputs[1].keyframe_insert("default_value", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.02; cy.adaptive_min_samples = 0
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
