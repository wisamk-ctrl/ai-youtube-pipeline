"""padlock-key-cabinet, Blender Cycles: a used laminated steel padlock with its brass key in it, on the gate of an equipment cage.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Nothing is random per frame:
  the lock and the brass key in it stay still; the ring and the spare key sway in the draught of the equipment's fans,
  every part of the sway a whole number of cycles; the camera drifts on one closed ellipse.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.

Real-world scale (metres, parts written in mm). Gate and post: 34 mm steel tube, 2 mm apart, each with a welded 5 mm lug;
the shackle passes through both lugs and rests on the lower edge of their holes. Padlock: 60 x 27 x 32 mm, twelve punched
steel plates held by four rivets, 9 mm shackle. The brass key is the only gold thing. No letter, digit or logo anywhere.
"""
import argparse, math, os, random, time
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=0)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
A = ap.parse_args()
A.end = A.end or A.start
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

# ── materials ────────────────────────────────────────────────────────────────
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
def scratches(shape, u, v, lines):
    from PIL import Image, ImageDraw
    k = 3; im = Image.new("L", (shape[1] * k, shape[0] * k), 0); dr = ImageDraw.Draw(im)
    for (a, b), (c, e), op, w in lines:
        X = lambda q: (q - u[0]) / (u[1] - u[0]) * k; Y = lambda q: (q - v[0]) / (v[1] - v[0]) * k
        dr.line([X(a), Y(b), X(c), Y(e)], fill=int(255 * op), width=w)
    return np.asarray(im.resize((shape[1], shape[0]), Image.BOX), np.float32) / 255
def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = [c * MM for c in loc]; o.parent = parent; return o
def grid(m, n, close=True):
    """Quads of an m x n vertex grid; the second index runs round and closes."""
    i = np.arange(m * n).reshape(m, n); j = np.roll(i, -1, 1) if close else i[:, 1:]; i = i if close else i[:, :-1]
    return np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)

def plate_mat():
    """Punched steel plate, handled for years: brown-black in the hollows, bare and rubbed where hands and the gate touch it."""
    g = G("plate"); w = g.attr("wear"); gr = g.attr("grime")
    st = g.noise(1.0, 3, (2600, 2600, 90)); pat = g.ramp(g.noise(70, 6, rough=0.62), 0.30, 0.74); fine = g.noise(620, 4, rough=0.7)
    bare = g.ramp(g.math('ADD', w, g.math('MULTIPLY', g.math('SUBTRACT', fine, 0.5), 0.60)), 0.30, 0.62)
    base = g.mix(pat, lin("#303234"), lin("#555554")); base = g.mix(bare, base, lin("#a9aaa8"))
    rust = g.math('MULTIPLY', g.ramp(g.math('ADD', g.noise(330, 6, rough=0.75), g.math('ADD', g.math('MULTIPLY', gr, 0.15), g.math('MULTIPLY', g.noise(60, 2), 0.30))), 0.69, 0.82), g.math('SUBTRACT', 1.0, bare))
    dirt = g.math('MAXIMUM', g.math('MULTIPLY', gr, 0.92), g.math('MULTIPLY', rust, 0.72))
    base = g.mix(g.math('MULTIPLY', gr, 0.92), g.mix(g.math('MULTIPLY', rust, 0.8), base, lin("#3b2517")), lin("#0b0a09"))
    r = g.math('ADD', g.ramp(bare, 0, 1, 0.37, 0.24), g.math('MULTIPLY', g.math('SUBTRACT', st, 0.5), 0.22)); r = g.math('ADD', r, g.math('MULTIPLY', dirt, 0.3))
    n = g.bump(g.attr("scr"), 0.5, -0.00008, g.bump(fine, 0.07, 0.00004, g.bump(st, 0.8, 0.00007)))
    g.set(Base_Color=base, Metallic=g.math('SUBTRACT', 1.0, g.math('MULTIPLY', dirt, 0.8)), Roughness=r, Normal=n); return g.m
PLATE = plate_mat()
SHACK = steel("shackle", "#a3a6a8", 0.22, grain=(1700, 1700, 1700), amt=0.05, bump=0.05)
DARKST = steel("darksteel", "#75777a", 0.30, polar=(0, 0, 0), amt=0.14, bump=0.35)
NICKEL = steel("nickel", "#62605c", 0.36, grain=(120, 900, 2200), amt=0.07, bump=0.12)
RINGM = steel("ring", "#8f9193", 0.24, grain=(900, 900, 900), amt=0.05, bump=0.05)
def brass():
    """Worn brass: one even tone, only its polish changes."""
    g = G("brass"); scr = g.attr("scr"); gr = g.noise(1.0, 2, (160, 900, 2600)); hand = g.ramp(g.noise(120, 3), 0.35, 0.68)
    r = g.math('ADD', g.math('ADD', 0.27, g.math('MULTIPLY', hand, 0.10)), g.math('MULTIPLY', g.math('SUBTRACT', gr, 0.5), 0.12))
    g.set(Metallic=1.0, Base_Color=g.mix(g.math('MULTIPLY', g.attr("grime"), 0.80), lin("#b98a34"), lin("#2a1a08")), Roughness=g.math('ADD', r, g.math('MULTIPLY', scr, 0.15)),
          Normal=g.bump(scr, 0.40, -0.00006, g.bump(gr, 0.10, 0.00002))); return g.m
BRASS = brass()
g = G("black"); g.set(Base_Color=(0.004, 0.004, 0.004, 1), Roughness=0.6); BLACK = g.m
TUBE = coat("tube", "#191c1e", 0.44, 0.34, wear=True)

# ── the gate, its post, and the two lugs ─────────────────────────────────────
GZ = 1.05; gate = empty("gate"); gate.location = (0, 0, GZ); YL = -27.0      # the shackle's bar sits 27 mm in front of the tubes
def tube(name, u0, u1, v0, v1, front, depth, R, mat, seed, dv=1.0):
    """A long square tube: rounded edges swept up the gate, its paint worn along the edges."""
    rnd = np.random.default_rng(seed); prof = [(u0, front - depth)]
    for k in range(9): a = math.pi / 2 * k / 8; prof.append((u0 + R - R * math.cos(a), front - R + R * math.sin(a)))
    n = max(2, int((u1 - u0) / 1.5)); prof += [(u0 + R + (u1 - u0 - 2 * R) * k / n, front) for k in range(1, n)]
    for k in range(9): a = math.pi / 2 * k / 8; prof.append((u1 - R + R * math.sin(a), front - R + R * math.cos(a)))
    prof.append((u1, front - depth)); p = np.array(prof); vs = np.arange(v0, v1 + dv, dv); n, m = len(p), len(vs)
    P = np.zeros((m, n, 3)); P[..., 0] = p[:, 0]; P[..., 1] = -p[:, 1]; P[..., 2] = vs[:, None]
    e = np.minimum(p[:, 0] - u0, u1 - p[:, 0]); w = np.clip(1.0 - np.abs(e - R * 0.35) / (R * 1.1), 0, 1) * 0.56; xs = np.arange(v0 - 40, v1 + 80, 17.0)
    lo = np.interp(vs, xs, rnd.random(len(xs))); wear = w[None, :] * (0.50 + 0.62 * lo[:, None])
    if name in ("t_gate", "t_post"):                                          # where the lock has knocked and rubbed for years
        U, V = np.meshgrid(p[:, 0], vs); wear += 0.40 * np.exp(-((V + 46) / 13) ** 2 - ((np.abs(U) - 22) / 9) ** 2)
    return mesh(name, P.reshape(-1, 3) * MM, grid(m, n, False), mat, gate, attrs={"wear": wear, "scr": np.zeros(m * n)})
tube("t_gate", -35, -1, -360, 330, 0, 34, 3.0, TUBE, 1); tube("t_post", 1, 35, -360, 330, 0, 34, 3.0, TUBE, 2)
def lug(x0, x1, seed):
    """A 5 mm plate with a round nose and a drilled hole, its face at right angles to the gate."""
    n = 96; cy, cz, R, r = YL, 1.1, 14.0, 6.9; an = np.linspace(0, 2 * np.pi, n, endpoint=False); c, s = np.cos(an), np.sin(an)
    oy = np.where(c < 0, cy + R * c, 0.0); oz = np.where(c < 0, cz + R * s, 0.0)
    t = np.clip(np.minimum(-cy / np.maximum(c, 1e-6), 15.5 / np.maximum(np.abs(s), 1e-6)), 0, 99); oy = np.where(c >= 0, cy + c * t, oy); oz = np.where(c >= 0, cz + s * np.minimum(t, R / np.maximum(np.abs(s), 1e-6)), oz)
    oy = np.where(c >= 0, np.minimum(cy + c * np.minimum(t, R / np.maximum(np.abs(s), 1e-6)), 0.6), oy)
    iy, iz = cy + r * c, cz + r * s; e = 0.7; rows, wr = [], []
    def ring_(x, q, inner, w):                                                # q: how far the ring is pulled in from the edge
        if inner: rows.append(np.stack([np.full(n, x), cy + (r + q) * c, cz + (r + q) * s], 1))
        else: rows.append(np.stack([np.full(n, x), oy + (cy - oy) * q / R, oz + (cz - oz) * q / R], 1))
        wr.append(np.full(n, w))
    for x, q, i, w in ((x0, e, 1, .7), (x0 + e * .3, e * .3, 1, .9), (x0 + e, 0, 1, .7), (x1 - e, 0, 1, .7), (x1 - e * .3, e * .3, 1, .9), (x1, e, 1, .7), (x1, 2.4, 1, .25), (x1, 3.0, 0, .12), (x1, e, 0, .5), (x1 - e * .3, e * .3, 0, .62), (x1 - e, 0, 0, .5),
                       (x0 + e, 0, 0, .5), (x0 + e * .3, e * .3, 0, .62), (x0, e, 0, .5), (x0, 3.0, 0, .12), (x0, 2.4, 1, .25), (x0, e, 1, .7)): ring_(x, q, i, w)
    P = np.concatenate(rows); mesh("lug", P * MM, grid(len(rows), n), TUBE, gate, attrs={"wear": np.concatenate(wr) * 0.72, "scr": np.zeros(len(P))})
lug(-6.2, -1.2, 1); lug(1.2, 6.2, 2)
def weld(pts, r, seed):
    """A weld bead under paint: a row of overlapping ripples."""
    rnd = random.Random(seed); pts = np.array(pts, float); n = len(pts); k = 14; V = np.zeros((n, k, 3)); tn = np.gradient(pts, axis=0); tn /= np.linalg.norm(tn, axis=1)[:, None]
    for i in range(n):
        a = np.array([0, -1.0, 0]); a -= tn[i] * a.dot(tn[i]); a /= np.linalg.norm(a) + 1e-9; b = np.cross(tn[i], a)
        rr = r * (0.88 + 0.20 * abs(math.sin(i * 0.42)) + 0.05 * rnd.random()) * min(1, (min(i, n - 1 - i) + 2) / 8)
        for q in range(k): an = 2 * math.pi * q / k; V[i, q] = pts[i] + rr * (a * math.cos(an) + b * math.sin(an))
    mesh("weld", V.reshape(-1, 3) * MM, grid(n, k), TUBE, gate, attrs={"wear": np.full(n * k, .10), "scr": np.zeros(n * k)})
for sx in (-1, 1): weld([(sx * 6.4, 0.3, z) for z in np.arange(-13.0, 15.2, 0.35)], 2.6, 3 + sx)
def gridmesh(x0, x1, seed):
    """Welded wire mesh, 50 mm squares of 4 mm wire, clamped behind the tube."""
    rnd = random.Random(seed); g = G("wire"); g.set(Base_Color=lin("#17191b"), Metallic=0.0, Roughness=0.46); ns = 12
    def rod(p, q, r=2.0):
        p, q = np.array(p, float), np.array(q, float); a = np.array([0, 1.0, 0]); b = np.cross((q - p) / np.linalg.norm(q - p), a); an = np.linspace(0, 2 * np.pi, ns, endpoint=False)
        c = r * (np.cos(an)[:, None] * a + np.sin(an)[:, None] * b); mesh("wire", np.concatenate([p + c, q + c]) * MM, grid(2, ns), g.m, gate)
    for x in np.arange(x0, x1, 50): rod((x, 20, -360), (x, 20, 330))
    for z in np.arange(-335, 330, 50): rod((x0 - 40 if x0 > 0 else x0 - 5, 24, z + 8), (x1 + 5, 24, z + 8))
gridmesh(66, 700, 1); gridmesh(-716, -40, 2)

# ── the padlock ──────────────────────────────────────────────────────────────
# local frame: origin at the top of the shackle's centre line, z down the lock, front = -y
lock = empty("lock", gate, (0, YL, 0))
HU, HV, RC = 30.0, 13.5, 7.5; TOP, NP, TH = -27.0, 12, 2.65; BOT = TOP - NP * TH; RS, SX = 4.5, 19.0
def outline(n=260):
    """A rounded rectangle walked at an even pace; returns points and outward normals."""
    a, b = HU - RC, HV - RC; seg = [2 * b, math.pi / 2 * RC, 2 * a, math.pi / 2 * RC] * 2; L_ = sum(seg); P, N = [], []
    for s in np.linspace(0, L_, n, endpoint=False):
        k = 0
        while s > seg[k]: s -= seg[k]; k += 1
        c = [(a, b), (-a, b), (-a, -b), (a, -b)]
        if k % 2: q = (k - 1) // 2; an = q * math.pi / 2 + s / RC; nn = (math.cos(an), math.sin(an)); P.append((c[q][0] + RC * nn[0], c[q][1] + RC * nn[1]))
        else: nn = [(1, 0), (0, 1), (-1, 0), (0, -1)][k // 2]; q = {0: (HU, -b + s), 2: (a - s, HV), 4: (-HU, b - s), 6: (-a + s, -HV)}[k]; P.append(q)
        N.append(nn)
    return np.array(P, float), np.array(N, float)
def plates():
    P, N = outline(); n = len(P); rnd = np.random.default_rng(11); V, F, W_, G_, S_ = [], [], [], [], []; n0 = 0
    ang = np.arctan2(P[:, 1] / HV, P[:, 0] / HU)
    # one plate's edge from top to bottom: a groove, a sharp break at the top, a flat, a rolled lower corner
    prof = [(2.2, 0.00, 0, 1.0), (0.42, 0.00, .1, .9), (0.16, 0.05, .55, .35), (0.03, 0.17, .85, .0), (0.0, 0.40, .50, 0), (0.0, 0.95, .10, 0), (0.01, 1.45, .10, 0), (0.05, 1.80, .5, 0), (0.17, 2.08, .75, 0), (0.38, 2.29, .5, .15), (0.70, 2.42, .1, .7), (1.1, 2.46, 0, 1.0), (2.2, 2.46, 0, 1.0)]
    for k in range(NP):
        z0 = TOP - k * TH; dx, dy = rnd.normal(0, 0.09, 2); rot = rnd.normal(0, 0.0016); grow = rnd.normal(0, 0.06)
        dents = [(rnd.uniform(-math.pi, math.pi), rnd.uniform(0.02, 0.05), rnd.uniform(0.12, 0.5)) for _ in range(3)]
        lo = 0.55 + 0.45 * np.sin(ang * 3 + k * 0.7) * np.sin(ang * 5 - k * 0.45 + 1)
        corner = (np.abs(np.abs(ang) - math.pi / 4) < .5) | (np.abs(np.abs(ang) - 3 * math.pi / 4) < .5)
        for q, (ins, dz, w, gm) in enumerate(prof):
            dn = sum(d * np.exp(-(np.angle(np.exp(1j * (ang - a0))) / s0) ** 2) for a0, s0, d in dents) * (1.0 if dz < 0.5 else 0.25) * (dz > 0)
            r_ = P + N * (grow - ins - dn)[:, None] if hasattr(dn, "shape") else P + N * (grow - ins)
            x, y = r_[:, 0] + dx - rot * r_[:, 1], r_[:, 1] + dy + rot * r_[:, 0]
            V.append(np.stack([x, y, np.full(n, z0 - dz)], 1)); W_.append(np.clip(w * (0.42 + 0.50 * lo + 0.18 * corner) + 1.2 * dn, 0, 1)); G_.append(np.full(n, gm)); S_.append(np.zeros(n))
        F.append(grid(len(prof), n)[:, ::-1] + n0); n0 += n * len(prof)
    mesh("plates", np.concatenate(V) * MM, np.concatenate(F), PLATE, lock, attrs={"wear": np.concatenate(W_), "grime": np.concatenate(G_), "scr": np.concatenate(S_)})
plates()
def down(name, u, v, h, keep, mats, parent, z, attrs, midx=None, loc=(0, 0)):
    """A height field that faces the floor."""
    o = field(name, u, v, h, keep, mats, parent, attrs=attrs, midx=midx); o.rotation_euler = (math.pi / 2, 0, 0); o.location = (loc[0] * MM, loc[1] * MM, z * MM); return o
# the bottom plate's face, with four hammered rivets and the round seat of the cylinder
s2 = 0.16; CR = 8.2
u = np.arange(-31, 31 + s2, s2); v = np.arange(-14.5, 14.5 + s2, s2); U, V = np.meshgrid(u, v); d = rrect(U, V, 0, 0, HU - .1, HV - .1, RC)
h = dome(d, 0.55, 0.55, 0.05); rng = np.random.default_rng(4); gm = np.zeros_like(h)
for i, (ru, rv) in enumerate(((-21.5, -6.4), (21.5, -6.4), (-21.5, 6.4), (21.5, 6.4))):
    a = np.arctan2(V - rv, U - ru); R = np.hypot(U - ru, V - rv) * (1 + 0.035 * np.sin(3 * a + i * 2) + 0.02 * np.sin(7 * a + i)); q = np.clip(1 - (R / 3.7) ** 2.6, 0, None)
    top = 1.25 * q ** 0.55; fl = 0.98 + 0.05 * np.sin(1.9 * (U - ru) + i) * np.cos(2.3 * (V - rv)); h = np.where(R < 3.7, 0.55 + np.minimum(top, fl), h); gm = np.maximum(gm, np.exp(-((R - 3.95) / 0.42) ** 2))
R = np.hypot(U, V); h = np.where(R < CR, 0.55 - 0.9 * np.clip((CR - R) / 0.6, 0, 1), h); gm = np.maximum(gm, 0.9 * np.exp(-((R - CR + .3) / 0.45) ** 2))
r_ = random.Random(3); L_ = [((a := r_.uniform(-27, 27), b := r_.uniform(-11, 11)), (a + r_.uniform(-6, 6), b + r_.uniform(-3, 3)), r_.uniform(.15, .7), 1) for _ in range(40)]
for _ in range(16): a = r_.uniform(0, 6.28); q = r_.uniform(8.5, 12); L_.append(((q * math.cos(a), q * math.sin(a)), (q * math.cos(a) + r_.uniform(-3, 3), q * math.sin(a) + r_.uniform(-2, 2)), r_.uniform(.3, .9), 1))
sb = scratches(h.shape, u, v, L_)
down("bottom", u, v, h, d > 0, PLATE, lock, BOT + .1, {"wear": np.clip(convex(h, 1.2, 6.0) * .9 + sb * .55 + .10, 0, 1), "grime": gm, "scr": sb})
# the turning plug, flush with a thin ring, its keyway along the lock's width
turn = empty("turn", lock)
u = np.arange(-8.4, 8.4 + .1, .1); U, V = np.meshgrid(u, u); R = np.hypot(U, V)
down("cyl_ring", u, u, np.where(R > 6.6, dome(np.minimum(8.0 - R, R - 6.6), 1.0, .35, .05), 0), (R < 8.0) & (R > 6.5), DARKST, lock, BOT - .0, {"scr": 0 * R, "grime": np.exp(-((R - 6.6) / .25) ** 2)})
slot = (np.abs(U) < 4.9) & (np.abs(V) < 1.45); lead = np.clip(1 - np.maximum(np.abs(U) - 4.9, np.abs(V) - 1.45) / .6, 0, 1); h = 0.8 - .35 * np.clip((R - 6.0) / .4, 0, 1) - .45 * lead
down("plug", u, u, np.where(slot, -7.0, h), R < 6.45, [DARKST, BLACK], turn, BOT - .05, {"scr": scratches(U.shape, u, u, [((a := r_.gauss(0, 3), b := r_.gauss(0, 2)), (a + r_.gauss(0, 1.6), b + r_.gauss(0, 1.2)), r_.uniform(.3, 1), 1) for _ in range(40)]), "grime": np.maximum(lead * .7, np.exp(-((R - 6.4) / .3) ** 2))}, slot.astype(int))
def shackle():
    """9 mm hardened bar bent to a U; a dull band where the lugs have rubbed it."""
    c = [(SX, TOP - 6), (SX, TOP), (SX, TOP * .85 - 2)] + [(SX * math.cos(a), SX * math.sin(a) - SX) for a in np.linspace(0, math.pi, 72)]; c += [(-SX, TOP * .85 - 2), (-SX, TOP), (-SX, TOP - 6)]
    c = np.array(c); t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; m, n = len(c), 56; an = np.linspace(0, 2 * np.pi, n, endpoint=False); P = np.zeros((m, n, 3))
    P[..., 0] = c[:, None, 0] + RS * np.cos(an) * -t[:, None, 1]; P[..., 2] = c[:, None, 1] + RS * np.cos(an) * t[:, None, 0]; P[..., 1] = RS * np.sin(an)
    rub = np.exp(-((np.abs(P[..., 0]) - 4.2) / 3.0) ** 2) * np.clip(-(P[..., 2] - c[:, None, 1]) / RS, 0, 1) * (c[:, None, 1] > -8)
    rnd = np.random.default_rng(2); sc_ = np.clip(rnd.normal(0, .25, (m, n)), 0, 1) * rub
    gm = np.exp(-((P[..., 2] - TOP) / 1.2) ** 2)
    mesh("shackle", P.reshape(-1, 3) * MM, grid(m, n)[:, ::-1], SHACK, lock, attrs={"scr": sc_, "grime": np.maximum(gm, .35 * rub)})
shackle()

# ── keys ─────────────────────────────────────────────────────────────────────
def smin(a, b, k): h_ = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h_) + a * h_ - k * h_ * (1 - h_)
def key(name, mat, parent, bow, thick, seed, cuts, blade, hole, loc, flip=1):
    """A coined key: v = 0 at the shoulder, the bow on one side and the cut blade on the other. Two mirrored height fields."""
    s = .11; hw, r0 = bow["w"], bow["len"]; u = np.arange(-hw - 1, hw + 1.01, s); v = np.arange(-r0 - 1, blade + 1.01, s); U, V = np.meshgrid(u, v)
    b_ = bow["sdf"](U, V); neck = rrect(U, V, 0, -2.2, 5.6, 2.9, 1.2)
    edge = np.interp(v, np.arange(len(cuts)) * 2.6 + 3.2, cuts, left=0, right=cuts[-1])[:, None]                # the bitting: how deep each cut goes
    bl = np.minimum(np.minimum(4.2 - np.abs(U), U + 4.2 - edge), np.minimum(blade - .3 - V - .55 * np.abs(U + .5), V + 3)); body = -smin(-b_, -neck, 2.2); d = np.maximum(body, bl)
    ro = np.hypot(U, V - hole[0]); d = np.minimum(d, ro - hole[1]); t = thick / 2; h = dome(d, t, .42, .06) + bow["crown"] * np.clip(1 - (np.hypot(U, V + r0 * .55) / (hw * 1.15)) ** 2, 0, 1)
    inner = np.minimum(b_ - 2.0, ro - hole[1] - 1.5); q = np.clip(inner / 1.0, 0, 1); h = h - bow["coin"] * q * q * (3 - 2 * q)                     # the coined hollow of the bow
    gv = (V > -1) & (np.abs(U - 1.0) < .85) & (d > .2); h = h - .5 * np.clip((.85 - np.abs(U - 1.0)) / .3, 0, 1) * np.clip((V + .5) / 1.5, 0, 1) * (V > -.5)          # the milled groove
    gm = np.clip(np.exp(-((inner - .75) / .35) ** 2) * .9 * bow["coin"] + .6 * gv * (np.abs(np.abs(U - 1.0) - .7) < .22), 0, 1)
    for m, y in ((1, 0), (-1, 1)):
        rr = random.Random(seed + y); L_ = [((a := rr.uniform(-hw, hw), b := rr.uniform(-r0, blade)), (a + rr.gauss(0, 2.4), b + rr.gauss(0, 3.4)), rr.uniform(.2, 1), rr.choice((1, 1, 2))) for _ in range(150)]
        o = field(name, u, v, h, d > 0, mat, parent, attrs={"scr": scratches(h.shape, u, v, L_), "grime": gm}); o.location = [c * MM for c in loc]
        o.scale = (1, m, flip)
def bow_a(U, V):                                                             # a broad rounded triangle
    a = rrect(U, V, 0, -13.4, 11.4, 8.8, 7.4); b = 6.2 - np.hypot(U, V + 6.4); return -smin(-a, -b, 3.0)
def bow_b(U, V):                                                             # a round bow with flats
    R = np.hypot(U, V + 9.6); return np.minimum(9.0 - R, 8.3 - np.abs(U))
KZ = BOT - 5.0                                                               # the shoulder stops 4 mm short of the plug's face
key("brass_key", BRASS, turn, {"w": 12, "len": 23, "sdf": bow_a, "crown": .55, "coin": .26}, 2.4, 21, [0, 1.6, .8, 2.2, 1.2, .5], 15, (-18.4, 2.5), (0, 0, KZ))
WR, RR = .75, 7.0                                                             # ring wire (two coils side by side) and radius
hz = KZ - 18.4 - 2.5; ring = empty("ring", turn, (0, 0, hz)); rc = -RR + WR   # pivot: the lower edge of the key's hole
def coil():
    m, n = 220, 14; t = np.linspace(0, 4 * np.pi, m); an = np.linspace(0, 2 * np.pi, n, endpoint=False); P = np.zeros((m, n, 3)); off = np.interp(t, [0, 2 * np.pi - .5, 2 * np.pi + .5, 4 * np.pi], [-WR, -WR, WR, WR]) * 1.02
    rad = RR + WR * np.cos(an)[None, :]; tt = t[:, None] + 2.2                # the ring lies in the y-z plane, through the key's hole
    P[..., 1] = rad * np.cos(tt); P[..., 2] = rad * np.sin(tt) + rc; P[..., 0] = off[:, None] + WR * np.sin(an)[None, :]
    o = mesh("coil", P.reshape(-1, 3) * MM, grid(m, n), RINGM, ring, attrs={"scr": np.zeros(m * n), "grime": np.zeros(m * n)})
    for q in (0, m - 1): mesh("coil_end", P[q] * MM, [tuple(range(n))], RINGM, ring, smooth=False, attrs={"scr": np.zeros(n), "grime": np.zeros(n)})
coil()
spare = empty("spare", ring, (0, 0, rc - RR + WR))                           # its hole's upper edge rests on the ring's lowest wire
key("spare_key", NICKEL, spare, {"w": 9.6, "len": 19, "sdf": bow_b, "crown": .5, "coin": .2}, 2.2, 31, [0, .9, 2.0, .6, 1.7, 2.4, 1.0, .4], 27, (-14.6, 2.3), (0, 0, -16.9), flip=-1)

# ── the equipment behind the gate: always out of focus ───────────────────────
def soft(name, col, rough, metallic=0.0):
    g = G(name); g.set(Base_Color=lin(col), Roughness=rough, Metallic=metallic); return g.m
RK = empty("racks"); RK.location = (-0.62, 1.25, 0); RK.rotation_euler = (0, 0, math.radians(20))
M = {k: [] for k in ("frame", "unit", "unit2", "lip", "cable", "cable2", "handle")}; hr = random.Random(9)
for i in range(-3, 5):
    x0 = i * .64; M["frame"] += [(x0, x0 + .045, -.02, .9, 0, 2.2), (x0 + .595, x0 + .64, -.02, .9, 0, 2.2), (x0, x0 + .64, .5, .52, 0, 2.2)]; z = .35
    while z < 2.1:
        hU = hr.choice((.089, .133, .178, .178)); kd = hr.random()
        if kd < .80:
            M["unit" if kd < .5 else "unit2"].append((x0 + .055, x0 + .585, .0, .45, z + .006, z + hU - .010)); M["lip"].append((x0 + .055, x0 + .585, -.006, .45, z - .006, z + .006))
            M["handle"] += [(x0 + .075, x0 + .095, -.045, -.03, z + .02, z + hU - .02), (x0 + .545, x0 + .565, -.045, -.03, z + .02, z + hU - .02)]
        z += hU
for k, (c, r, m) in {"frame": ("#1b1e20", .4, 0), "unit": ("#24282b", .42, 0), "unit2": ("#4d5458", .4, .6), "lip": ("#8d959b", .35, .6), "handle": ("#9aa1a6", .3, .9)}.items(): boxes("r_" + k, M[k], soft("r_" + k, c, r, m), RK)
def cable(pts, r, mat):
    c = bpy.data.curves.new("cable", 'CURVE'); c.dimensions = '3D'; c.bevel_depth = r; c.bevel_resolution = 4; c.materials.append(mat); s = c.splines.new('BEZIER'); s.bezier_points.add(len(pts) - 1)
    for b, p in zip(s.bezier_points, pts): b.co = p; b.handle_left_type = b.handle_right_type = 'AUTO'
    o = bpy.data.objects.new("cable", c); sc.collection.objects.link(o); o.parent = RK
cm = [soft("cb%d" % i, c, .45) for i, c in enumerate(("#39444b", "#262f35", "#454c50"))]
for b in range(-3, 5):
    for k in range(7): x = b * .64 + .02 + hr.gauss(0, .022); cable([(x + hr.gauss(0, .01), -.05 - .02 * hr.random(), 2.2), (x, -.06 - .03 * hr.random(), 1.5), (x + hr.gauss(0, .012), -.06, 1.0), (x + hr.gauss(0, .02), -.05, .3)], .011, cm[k % 3])
def emit(name, col, s):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission")
    e.inputs[0].default_value = col; e.inputs[1].default_value = s; m.node_tree.links.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m, e
LEDN = []; LB = [[] for _ in range(4)]; q = 0
for x0, x1, _, _, z0, z1 in M["unit"] + M["unit2"]:                          # a few status lights, each a soft disc
    if .9 < z0 < 2.0 and hr.random() < .7: q += 1; xx = x0 + hr.choice((.07, .07, .16, .30)); LB[q % 4].append((xx, xx + .024, -.012, 0, (z0 + z1) / 2 - .012, (z0 + z1) / 2 + .012))
for k, c in enumerate(((.42, .80, 1, 1), (.55, .86, 1, 1), (.42, 1, .74, 1), (.6, .88, 1, 1))):
    m, e = emit("led%d" % k, c, 25.0); LEDN.append(e); boxes("led%d" % k, LB[k], m, RK)
boxes("wall", [(-4, 4, 3.4, 3.5, 0, 3)], soft("wall", "#3b4145", .7)); boxes("floor", [(-4, 4, -2, 3.5, -.02, 0)], soft("floor", "#3a3d3f", .4))

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, spec=1.0):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy; l.specular_factor = spec
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
LK = (0, YL * MM, GZ - .055)
def only(lamp, objs):
    """A flagged lamp: it lights these parts and nothing else."""
    c = bpy.data.collections.new(lamp.name + "_on"); [c.objects.link(o) for o in objs]; lamp.light_linking.receiver_collection = c
def under(o): return [c for c in o.children_recursive if c.type == 'MESH']
KEYPARTS = under(turn); LOCKPARTS = under(lock); GATEPARTS = [o for o in under(gate) if o not in LOCKPARTS and not o.name.startswith("wire")]
WARM = (1.0, .85, .68); KP = (-.50, -.37, GZ + .16)
only(area("key", WARM, 8.4, .14, .34, KP, LK), LOCKPARTS)                     # a warm lamp, left and a little above
only(area("key_gate", WARM, 4.2, .14, .34, KP, LK), GATEPARTS)                # the same lamp, cut by a net on the gate and by a flag on the wire
area("low", (1.0, .82, .62), 3.6, .34, .16, (.02, -.30, GZ - .40), LK)        # its bounce off the floor: fills the underside and the keys
only(area("card", (1.0, .89, .70), 3.4, .66, .24, (.40, -.44, GZ + .20), LK), KEYPARTS)      # a warm card for the keys' faces to mirror
rim = area("rim", (.72, .87, 1.0), 6.0, .14, .50, (.46, -.02, GZ + .10), LK); only(rim, [o for o in LOCKPARTS + GATEPARTS + [w for w in under(gate) if w.name.startswith("wire")] if o not in KEYPARTS])      # cool light down the aisle
area("room", (.74, .88, 1.0), 60.0, 1.6, .6, (-.2, .55, 2.5), (-.55, 1.4, 1.0)).visible_glossy = False
area("room2", (1.0, .80, .58), 8.0, .3, .3, (.9, .9, 1.7), (.2, 1.6, 1.0)).visible_glossy = False
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.010, .012, .015, 1)

# ── motion ───────────────────────────────────────────────────────────────────
KEY_DEG = 48.0                                                                # the key rests where its face catches the warm card
def sway(f):
    """Degrees: ring sideways, ring front-back, spare on the ring sideways, spare front-back, spare's twist.
    The pair is a pendulum about 33 mm long to its centre of mass: near 2.5 swings a second, so 24 to 27 cycles a loop.
    Close frequencies beat, which is what gusts do to it; the 2- and 3-cycle parts are the draught's steady push."""
    p = 2 * math.pi * (f - 1) / NF; S = lambda n, a=0.0: math.sin(n * p + a)
    side = 1.7 * S(25) + 0.8 * S(27, 1.1) + 0.5 * S(24, 2.6); push = 1.9 * S(2, .4) + 1.3 * S(3, 2.0)
    fb = 0.6 * S(26, .7) + 0.3 * S(23, 2.2) + 0.7 * S(3, .9)
    return side + push, fb, .30 * side, .30 * fb, 4.5 * S(7, .5) + 2.5 * S(10, 1.9)
cam = bpy.data.cameras.new("cam"); cam.lens = 80.0; cam.sensor_width = 36; cam.clip_start = .02
cam.dof.use_dof = not os.environ.get('NODOF'); cam.dof.aperture_fstop = float(os.environ.get('FSTOP', 5.6)); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
AZ, EL, DIST = math.radians(float(os.environ.get('AZ', 34))), math.radians(float(os.environ.get('EL', -23))), float(os.environ.get('DIST', .462))
AIM0 = Vector((float(os.environ.get("AX", .016)), YL * MM, GZ - float(os.environ.get("AZZ", .0665)))); FOC = Vector((.004, YL * MM - .012, GZ - .070))
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; a = AZ + math.radians(2.6) * math.sin(p); e = EL + math.radians(.8) * math.cos(p); d = DIST - .010 * math.cos(p)
    loc = AIM0 + d * Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); ax = (AIM0 - loc).normalized()
    return loc, (ax.to_track_quat('-Z', 'Y') @ Quaternion((0, 0, 1), math.radians(-1.0))).to_euler(), (FOC - loc).dot(ax)
turn.rotation_euler = (0, 0, math.radians(KEY_DEG))
prev = None
for f in range(-4, NF + 7):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    a = [math.radians(v) for v in sway(f)]
    ring.rotation_euler = (a[1], a[0], 0); ring.keyframe_insert("rotation_euler", frame=f)
    spare.rotation_euler = (a[3], a[2], math.radians(8) + a[4]); spare.keyframe_insert("rotation_euler", frame=f)
    p = 2 * math.pi * (f - 1) / NF
    for k, e in enumerate(LEDN): e.inputs[1].default_value = 1.45 * (1 + .30 * math.sin((2, 3, 1, 4)[k] * p + k * 1.9)); e.inputs[1].keyframe_insert("default_value", frame=f)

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
