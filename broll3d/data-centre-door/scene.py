"""data-centre-door, Blender Cycles: the powered steel bolt of a data centre's sliding door, a card reader beside it, the dark hall behind.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). All motion is a pure function of the frame number:
  the reader's amber lamp brightens, the bolt draws back out of its keep, the leaf slides open, stands, slides shut and settles on its
  seal, the bolt drives home, the lamp goes back to its waiting level. The hall's cool light widens and narrows with the gap.
  The camera drifts a few millimetres on one closed ellipse.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.

The bolt lives on the fixed post and its keep on the leaf, so the lock is in the picture also while the door stands open.
Metres. The corridor is y < 0, the wall's face is y = 0, the opening runs from x = 0 to x = 1.52. The leaf hangs in front of the wall
and slides to +x. The hall is built along its own +Y and turned to stand behind the opening.
Gold once: the reader's lamp. The mark on the reader is the plain contactless wave. No letter, digit or logo anywhere.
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
def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = loc
    if parent: o.parent = parent
    return o
def ring(hw, hh, r, n=9):
    """A rounded rectangle, counter-clockwise, in mm."""
    r = max(0.01, min(r, hw, hh)); out = []
    for cx, cy, a0 in ((hw - r, hh - r, 0), (-hw + r, hh - r, 90), (-hw + r, -hh + r, 180), (hw - r, -hh + r, 270)):
        for k in range(n): a = math.radians(a0 + 90 * k / (n - 1)); out.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return out
def loft(name, hw, hh, r, prof, mat, parent, at=(0, 0), n=9, back=False):
    """A moulded body: rounded-rectangle rings, prof = [(inset, height)] from the wall outward (mm), closed at the front."""
    v, f = [], []; m = 4 * n
    for ins, h in prof: v += [((at[0] + a) * MM, -h * MM, (at[1] + b) * MM) for a, b in ring(hw - ins, hh - ins, r - ins, n)]
    for k in range(len(prof) - 1):
        for i in range(m): j = (i + 1) % m; f.append((k * m + i, k * m + j, (k + 1) * m + j, (k + 1) * m + i))
    f.append(tuple((len(prof) - 1) * m + i for i in range(m)))
    if back: f.append(tuple(reversed(range(m))))
    o = mesh(name, v, f, mat, parent); o.data.set_sharp_from_angle(angle=math.radians(40)); return o
def fillet(h0, h1, R, n=7, ins=0.0):
    return [(ins, h0)] + [(ins + R - R * math.cos(math.pi / 2 * k / n), h1 - R + R * math.sin(math.pi / 2 * k / n)) for k in range(n + 1)]
def cut(o, tools):
    """Pockets cut into a body; the edges stay crisp here and are rounded in the shader."""
    for t in tools:
        b = o.modifiers.new("cut", 'BOOLEAN'); b.operation = 'DIFFERENCE'; b.object = t; b.solver = 'EXACT'
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = me
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.set_sharp_from_angle(angle=math.radians(25))
    for t in tools: bpy.data.objects.remove(t)
def tube(name, pts, r, mat, parent=None, n=20, ribs=None):
    """A round section swept along a smooth path (metres). ribs = (pitch, depth) for a flexible conduit."""
    P = np.array(pts, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    s = np.linspace(0, d[-1], max(2, int(d[-1] / (ribs[0] / 8 if ribs else 0.004))))
    Q = np.stack([np.interp(s, d, P[:, k]) for k in range(3)], -1); T = np.gradient(Q, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    ref = np.array([0.0, 1.0, 0.0]); A_ = np.cross(T, ref); A_ /= np.linalg.norm(A_, axis=1)[:, None]; B_ = np.cross(T, A_)
    rr = r + (ribs[1] * np.sin(2 * np.pi * s / ribs[0]) if ribs else 0 * s); an = np.arange(n) * 2 * np.pi / n
    V = Q[:, None] + (A_[:, None] * np.cos(an)[None, :, None] + B_[:, None] * np.sin(an)[None, :, None]) * rr[:, None, None]
    m = len(s); i = np.arange(m * n).reshape(m, n); j = np.roll(i, -1, 1)
    f = np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4).tolist() + [tuple(range(n)), tuple(reversed(range((m - 1) * n, m * n)))]
    o = mesh(name, V.reshape(-1, 3), f, mat, parent); o.data.set_sharp_from_angle(angle=math.radians(50)); return o

def outward(o):
    import bmesh
    b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(o.data); b.free()
def turnx(name, prof, mat, parent, cy, cz=0.0, n=72):
    """A turned part whose axis runs along x: prof = [(x, r)] in mm, closed at both ends."""
    v, f = [], []; k = len(prof)
    for x, r in prof: v += [(x * MM, (cy + r * math.cos(2 * math.pi * i / n)) * MM, (cz + r * math.sin(2 * math.pi * i / n)) * MM) for i in range(n)]
    for q in range(k - 1): f += [(q * n + i, (q + 1) * n + i, (q + 1) * n + (i + 1) % n, q * n + (i + 1) % n) for i in range(n)]
    f += [tuple(range(n)), tuple(reversed(range((k - 1) * n, k * n)))]
    o = mesh(name, v, f, mat, parent); outward(o); o.data.set_sharp_from_angle(angle=math.radians(32)); return o
def fb(nu, nv, su, sv, seed):
    """Smooth random relief, about -1..1: su, sv = the size of its features in grid steps."""
    from PIL import Image
    a = np.random.default_rng(seed).random((max(3, int(nv / sv) + 2), max(3, int(nu / su) + 2))).astype(np.float32) * 2 - 1
    return np.asarray(Image.fromarray(a).resize((nu, nv), Image.BICUBIC), np.float32)

# ── materials ────────────────────────────────────────────────────────────────
def edge_of(g, radius):
    """(rounded normal, how sharply the surface turns within the radius)"""
    b = g.N.new("ShaderNodeBevel"); b.samples = 2; b.inputs[0].default_value = radius
    n = g.N.new("ShaderNodeNewGeometry").outputs["Normal"]; d = g.N.new("ShaderNodeVectorMath"); d.operation = 'DOT_PRODUCT'
    g.L.new(b.outputs[0], d.inputs[0]); g.L.new(n, d.inputs[1]); return b.outputs[0], g.math('SUBTRACT', 1.0, d.outputs["Value"])
def edge_box(g):
    """Edge wear for bodies that already have real bevels: how far the normal leaves the nearest axis. Far cheaper than edge_of."""
    t = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.N.new("ShaderNodeTexCoord").outputs["Normal"], t.inputs[0]); a = [g.math('ABSOLUTE', o) for o in t.outputs]
    return g.math('SUBTRACT', 1.0, g.math('MAXIMUM', a[0], g.math('MAXIMUM', a[1], a[2])))
def coat(name, col, rough, peel=0.2, wear=1.0, bare="#8f9aa6", dust=0.3, rubs=0.5):
    """Paint on steel: orange peel, dust, trolley rubs; rubbed through along its edges."""
    g = G(name); ed = edge_box(g)
    du = g.ramp(g.noise(30, 3), 0.42, 0.72); base = g.mix(g.math('MULTIPLY', du, dust), lin(col), lin("#5e5f5e"))
    r = g.math('ADD', rough, g.math('MULTIPLY', g.math('SUBTRACT', g.noise(45, 2, (1, 1, 0.45)), 0.5), 0.28))
    rub = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (18, 18, 900)), 0.64, 0.72), g.ramp(g.noise(9, 2), 0.52, 0.68))
    base = g.mix(g.math('MULTIPLY', rub, rubs), base, lin("#8a8882"))
    n = g.noise(330, 2, rough=0.65); lo = g.noise(14, 0)
    m = g.ramp(g.math('ADD', g.math('MULTIPLY', ed, 1.5 * wear), g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', n, 0.5), 0.9), g.math('MULTIPLY', g.math('SUBTRACT', lo, 0.5), 0.9))), 0.44, 0.52)
    m = g.math('MULTIPLY', m, g.ramp(ed, 0.015, 0.05))
    base = g.mix(m, base, lin(bare)); r = g.math('ADD', g.math('MULTIPLY', r, g.math('SUBTRACT', 1.0, m)), g.math('MULTIPLY', m, 0.48))
    g.set(Base_Color=base, Roughness=r, Metallic=m, Normal=g.bump(g.noise(700, 1.5), peel, 0.0001)); return g.m
def steel(name, col, rough, stretch, scale=1.0, amt=0.10, bump=0.08, smear=0.14, round_=0.0):
    g = G(name); gr = g.noise(scale, 2, stretch); oil = g.ramp(g.noise(16, 2), 0.36, 0.70)
    r = g.math('ADD', g.math('ADD', rough, g.math('MULTIPLY', oil, smear)), g.math('MULTIPLY', g.math('SUBTRACT', gr, 0.5), amt * 2))
    kw = {}
    if round_: kw["prev"] = edge_of(g, round_)[0]
    g.set(Metallic=1.0, Base_Color=g.mix(g.math('MULTIPLY', oil, 0.35), lin(col), lin("#6c6b68")), Roughness=r, Normal=g.bump(gr, bump, 0.00002, **kw)); return g.m
def plastic(name, col, rough, worn=False, tex=0.35, cut_edges=False):
    """Moulded polymer with a fine spark-eroded texture; polished where cards and fingers touch it."""
    g = G(name); bn, ed = edge_of(g, 0.0011) if cut_edges else (None, edge_box(g)); du = g.ramp(g.noise(60, 3), 0.45, 0.75)
    base = g.mix(g.math('MULTIPLY', du, 0.16), lin(col), lin("#4a4b4c")); base = g.mix(g.ramp(ed, 0.02, 0.35, 0, 0.32), base, lin("#6a6c6e"))
    r = g.math('ADD', rough, g.math('MULTIPLY', g.math('SUBTRACT', g.noise(70, 2), 0.5), 0.16)); t = tex
    if worn:                                      # a broad polished patch, off centre, with faint slanting card strokes
        mp = g.N.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (0.1, 0, -0.55); mp.inputs["Scale"].default_value = (26, 0, 40); g.L.new(g.co, mp.inputs[0])
        ln = g.N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; g.L.new(mp.outputs[0], ln.inputs[0])
        p = g.ramp(g.math('ADD', ln.outputs["Value"], g.math('MULTIPLY', g.math('SUBTRACT', g.noise(40, 3), 0.5), 1.0)), 0.35, 1.25, 1.0, 0.0)
        q = g.N.new("ShaderNodeMapping"); q.inputs["Rotation"].default_value = (0, math.radians(14), 0); g.L.new(g.co, q.inputs[0])
        s = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (16, 16, 900), vec=q.outputs[0]), 0.60, 0.72), g.math('ADD', 0.12, g.math('MULTIPLY', p, 0.45)))
        r = g.math('SUBTRACT', r, g.math('MULTIPLY', p, 0.13)); base = g.mix(g.math('MULTIPLY', s, 0.5), base, lin("#6e6f70"))
    if worn:
        sp = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, sp.inputs[0]); near = g.math('MAXIMUM', g.ramp(sp.outputs[0], 0.022, 0.033), g.ramp(sp.outputs[2], -0.036, -0.050))
        k = g.math('MULTIPLY', g.ramp(g.math('ADD', near, g.math('ADD', g.math('MULTIPLY', ed, 1.6), g.math('SUBTRACT', g.noise(95, 3, rough=0.6), 0.5))), 0.72, 1.25), g.ramp(near, 0.0, 0.4)); base = g.mix(g.math('MULTIPLY', k, 0.75), base, lin("#7d7c78")); r = g.math('ADD', r, g.math('MULTIPLY', k, -0.06))
    g.set(Base_Color=base, Roughness=r, Normal=g.bump(g.noise(1000, 1.5), t * 1.8, 0.00010, bn), Specular_IOR_Level=0.45); return g.m
def flat(name, col, rough, metallic=0.0):
    g = G(name); g.set(Base_Color=lin(col), Roughness=rough, Metallic=metallic); return g.m
RUBBER = flat("rubber", "#0e0f10", 0.70); RUBBER.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.12; BLACK = flat("black", "#030303", 0.7)
SHELL = plastic("shell", "#14171b", 0.46, cut_edges=True); PAD = plastic("pad", "#101113", 0.40, worn=True, tex=0.18); BASE = plastic("base", "#17181a", 0.52)
KEYP = steel("keyplate", "#6c7075", 0.42, (30, 30, 2600)); KEY = steel("key", "#a3a7ab", 0.47, (60, 60, 1200), amt=0.05, bump=0.02, smear=0.12)
SCREW = steel("screw", "#7e858c", 0.50, (300, 300, 300), amt=0.04, bump=0.02); PRINT = flat("print", "#424548", 0.55)
def paint(name, col, rough, x0, x1, yf):
    """Old enamel on the folded post: orange peel, scuffs, and chips that eat in from the corners by uneven amounts, primer showing round the steel."""
    g = G(name); sp = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, sp.inputs[0]); X, Y = sp.outputs[0], sp.outputs[1]
    dx = g.math('MINIMUM', g.math('ABSOLUTE', g.math('SUBTRACT', X, x0)), g.math('ABSOLUTE', g.math('SUBTRACT', X, x1))); d = g.math('MAXIMUM', dx, g.math('ABSOLUTE', g.math('SUBTRACT', Y, yf)))
    near = g.ramp(d, 0.0, 0.011, 1.0, 0.0); n = g.noise(120, 3, rough=0.6); lo = g.noise(22, 1)
    c = g.math('ADD', g.math('ADD', g.math('MULTIPLY', near, 0.21), g.math('MULTIPLY', n, 0.62)), g.math('MULTIPLY', lo, 0.60))
    prim, bare = g.ramp(c, 0.795, 0.805), g.ramp(c, 0.835, 0.85)
    du = g.ramp(g.noise(24, 3), 0.40, 0.72); base = g.mix(g.math('MULTIPLY', du, 0.16), lin(col), lin("#4a4c4d"))
    q = g.N.new("ShaderNodeMapping"); q.inputs["Rotation"].default_value = (0, math.radians(17), 0); g.L.new(g.co, q.inputs[0])
    rub = g.math('MULTIPLY', g.ramp(g.noise(1.0, 2, (22, 22, 800), vec=q.outputs[0]), 0.62, 0.72), g.ramp(g.noise(26, 1), 0.54, 0.66)); base = g.mix(g.math('MULTIPLY', rub, 0.17), base, lin("#70747a"))
    base = g.mix(prim, base, lin("#444746")); base = g.mix(bare, base, lin("#565b60")); r = g.math('ADD', g.math('ADD', rough, g.math('MULTIPLY', du, 0.14)), g.math('MULTIPLY', g.math('MAXIMUM', bare, g.math('MULTIPLY', near, 0.8)), 0.24))
    nr = g.bump(g.noise(300, 1), 0.80, 0.00030); nr = g.bump(prim, 0.8, -0.00018, nr)
    g.set(Base_Color=base, Metallic=g.math('MULTIPLY', bare, 0.8), Roughness=r, Normal=nr); return g.m
POST = paint("postpaint", "#20262a", 0.38, -0.094, 0.0, -0.072); STILE = steel("stile", "#8f979e", 0.38, (900, 900, 4), amt=0.10, bump=0.10, smear=0.16)
def cast(name, col, rough):
    """Phosphated cast steel: a fine sand-cast skin, oil in the corners, bright where hands and spanners rub the edges."""
    g = G(name); ed = edge_box(g); n = g.noise(160, 3, rough=0.6); oil = g.ramp(g.noise(30, 2), 0.38, 0.66)
    m = g.math('MULTIPLY', g.ramp(g.math('ADD', g.math('MULTIPLY', ed, 1.0), g.math('MULTIPLY', n, 0.9)), 0.68, 0.84), g.ramp(ed, 0.03, 0.10))
    g.set(Base_Color=g.mix(g.math('MULTIPLY', m, 0.55), g.mix(oil, lin(col), lin("#121315")), lin("#6c7277")), Metallic=g.math('ADD', 0.45, g.math('MULTIPLY', m, 0.5)),
          Roughness=g.math('ADD', rough, g.math('MULTIPLY', oil, -0.10)), Normal=g.bump(g.noise(520, 2), 0.45, 0.00016)); return g.m
CAST = cast("cast", "#222529", 0.54)
def bolt_mat():
    """Turned steel: rings from the lathe, long rubs from its travel, and a thin film of grease that has gathered dirt."""
    g = G("bolt"); ring = g.noise(1.0, 2, (1900, 6, 6)); rub = g.ramp(g.noise(1.0, 2, (9, 620, 620)), 0.55, 0.72); gr = g.ramp(g.noise(1.0, 3, (62, 95, 95)), 0.47, 0.62)
    base = g.mix(g.math('MULTIPLY', ring, 0.35), lin("#a9afb4"), lin("#7d8388")); base = g.mix(g.math('MULTIPLY', rub, 0.35), base, lin("#c3c7ca")); base = g.mix(g.math('MULTIPLY', gr, 0.42), base, lin("#4a4743"))
    r = g.math('ADD', g.math('ADD', 0.41, g.math('MULTIPLY', g.math('SUBTRACT', ring, 0.5), 0.16)), g.math('MULTIPLY', gr, -0.05))
    g.set(Base_Color=base, Metallic=1.0, Roughness=r, Normal=g.bump(ring, 0.30, 0.00005)); return g.m
BOLT = bolt_mat()
MILL = steel("mill", "#7f868c", 0.37, (5, 5, 1000), amt=0.12, bump=0.12, smear=0.14); ZINC = steel("zinc", "#5d6368", 0.44, (240, 240, 240), amt=0.06, bump=0.03, smear=0.12)
PLATE = steel("rubplate", "#8b8f93", 0.42, (5, 5, 1500), amt=0.08, bump=0.08, smear=0.07); CASE = coat("case", "#3a3e40", 0.40, 0.16, 1.1)
GALV = steel("galv", "#7c8287", 0.46, (120, 120, 120), amt=0.10, bump=0.03, smear=0.12)
def concrete():
    """Board-marked concrete. The relief is real geometry near the reader; here are its colours: stains, dust, dark pits."""
    g = G("concrete"); a = g.noise(5.0, 3, rough=0.62); b = g.noise(60, 3, rough=0.6); st, pit = g.attr("stain"), g.attr("pit")
    col = g.mix(g.ramp(a, 0.34, 0.68), lin("#343a42"), lin("#4e555e")); col = g.mix(g.ramp(b, 0.42, 0.70, 0, 0.45), col, lin("#343436"))
    col = g.mix(g.math('MULTIPLY', st, 0.85), col, lin("#242221")); col = g.mix(g.math('MULTIPLY', pit, 0.35), col, lin("#1f1e1d"))
    g.set(Base_Color=col, Roughness=0.82, Normal=g.bump(g.noise(420, 2), 0.45, 0.0005)); return g.m
CONC = concrete()
def glass(name, tint, rough=0.03, ior=1.5):
    """Thin glass: what is behind it, tinted, under a Fresnel reflection. No refraction, so no noise."""
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"])
    t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = tint; s = N.new("ShaderNodeBsdfGlossy"); s.inputs["Roughness"].default_value = rough
    fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = ior; mx = N.new("ShaderNodeMixShader"); L.new(fr.outputs[0], mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(s.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
PANE = glass("pane", (0.80, 0.88, 0.87, 1)); LENS = glass("lens", (1.0, 0.60, 0.07, 1), 0.10)
def tint_body(m, col, share):
    """A little of the moulded amber body itself, so the lens reads as glass and not as a hole."""
    N, L = m.node_tree.nodes, m.node_tree.links; o = N["Material Output"].inputs[0]; old = o.links[0].from_socket
    d = N.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = col; t = N.new("ShaderNodeBsdfTranslucent"); t.inputs[0].default_value = col
    a = N.new("ShaderNodeMixShader"); L.new(d.outputs[0], a.inputs[1]); L.new(t.outputs[0], a.inputs[2]); b = N.new("ShaderNodeMixShader"); b.inputs[0].default_value = share
    L.new(old, b.inputs[1]); L.new(a.outputs[0], b.inputs[2]); L.new(b.outputs[0], o)
tint_body(LENS, (0.85, 0.42, 0.03, 1), 0.38)

def screw(name, at, front, r, parent, turn=0.0):
    """A button head, six-lobed socket, and the pin that keeps an ordinary driver out."""
    v, f = [], []; n = 48; R = [(r, -1.5), (r, 0.25 * r), (0.93 * r, 0.40 * r), (0.76 * r, 0.52 * r)]
    for q, h in R: v += [(q * math.cos(2 * math.pi * i / n), h, q * math.sin(2 * math.pi * i / n)) for i in range(n)]
    for h in (0.56 * r, 0.05 * r):
        for i in range(n): a = 2 * math.pi * i / n; q = r * (0.45 + 0.07 * math.cos(6 * a + turn)); v.append((q * math.cos(a), h, q * math.sin(a)))
    for k in range(5): f += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
    f.append(tuple(5 * n + i for i in range(n)))
    o = mesh(name, [((at[0] + x) * MM, -(front + y) * MM, (at[1] + z) * MM) for x, y, z in v], f, SCREW, parent); o.data.set_sharp_from_angle(angle=math.radians(35))
    loft(name + "pin", 0.13 * r, 0.13 * r, 0.13 * r, [(0, 0), (0, front + 0.42 * r)], SCREW, parent, at, n=3); return o
# ── the wall ─────────────────────────────────────────────────────────────────
RZ = 0.95; RX = -0.147                                                       # the reader's centre
WT = 0.12; OPEN = 1.52
boxes("wall", [(-3.0, -0.0035, 0.006, WT, 0.0, 3.2), (OPEN, 4.0, 0, WT, 0, 3.2), (-0.01, OPEN + .01, 0, WT, 2.12, 3.2)], CONC, None, 0.0012, 2)
def board_marked():
    st = 0.6; u = np.arange(-490, -88, st); v = np.arange(-170, 190, st); nu, nv = len(u), len(v); U, V = np.meshgrid(u, v); r = np.random.default_rng(4)
    J = [-300, -112, -20, 71, 163, 400]; h = np.zeros((nv, nu), np.float32); pit = h * 0; tone = h * 0
    for k in range(5):
        m = (V >= J[k]) & (V < J[k + 1]); g_ = 0.55 * fb(nu, nv, 160, 3.2, 10 + k) + 0.35 * fb(nu, nv, 90, 7, 20 + k) + 0.18 * fb(nu, nv, 30, 2, 30 + k)      # the print of the plank's grain
        h[m] += (g_ * 0.27 + (1.6, -0.9, 0.7, -1.3, 0.9)[k])[m]; tone[m] = (0.1, 0.0, 0.22, 0.05, 0.3)[k]
    for j in J[1:5]:                                                         # at each joint a thin fin of cement, broken away in places, and a chipped arris
        d = V - j - 0.8 * fb(nu, nv, 60, 900, 40 + j % 7); fin = np.clip(fb(nu, nv, 26, 900, 50 + j % 11) * 1.6 + 0.5, 0, 1); h += 1.9 * fin * np.exp(-(d / 1.0) ** 2)
        ch = fb(nu, nv, 17, 13, 60 + j % 13) + 0.6 * fb(nu, nv, 7, 6, 61 + j % 13) - np.abs(d) / 7.5; c = np.clip((ch - 0.30) / 0.45, 0, 1); h -= 3.4 * c * (1 + 0.35 * fb(nu, nv, 5, 5, 62)); pit = np.maximum(pit, 0.30 * c)
    for _ in range(190):
        x, y, q = r.uniform(-465, -65), r.uniform(-165, 185), min(4.2, 0.6 + r.exponential(0.6)); e = np.hypot((U - x), (V - y) * r.uniform(0.8, 1.3)) / q
        w = np.clip(1.15 - e ** 2, 0, 1); h -= w * q * 0.75; pit = np.maximum(pit, np.clip(w * 1.5, 0, 1))
    h += 0.10 * fb(nu, nv, 2.2, 2.2, 70) + 0.5 * fb(nu, nv, 70, 60, 71)
    run = np.clip(fb(nu, nv, 24, 420, 72) * 0.9 + 0.5 * fb(nu, nv, 60, 80, 73), 0, 1); stain = np.clip(run + tone, 0, 1)      # water runs and planks that took up more oil
    P = np.stack([U, -h, V], -1).reshape(-1, 3) * MM; P[:, 2] += RZ; i = np.arange(nu * nv).reshape(nv, nu)
    mesh("boards", P, np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4), CONC, attrs={"stain": stain, "pit": pit})
board_marked()
boxes("post", [(-0.094, 0.0, -0.072, 0.004, 0.0, 2.3)], POST, None, 0.0030, 5)      # the lock post: a folded steel channel bolted to the wall
# ── the reader ───────────────────────────────────────────────────────────────
rd = empty("reader", (RX, 0, RZ)); HW, HH = 41.0, 60.0
rd.location.z = RZ + 0.004
loft("gasket", HW + 0.8, HH + 0.8, 14.8, [(0, 0), (0, 2.6), (1.5, 3.4)], RUBBER, rd)
loft("base", HW, HH, 14, fillet(2.6, 15.0, 0.9, 4), BASE, rd)
loft("parting", HW - 1.3, HH - 1.3, 12.7, [(0, 14), (0, 18)], RUBBER, rd)
sh = loft("shell", HW, HH, 14, [(0.9, 16.4), (0.25, 16.7), (0.0, 17.3)] + fillet(17.4, 38.0, 5.0, 9, 0.0)[1:], SHELL, rd, n=13, back=True)
PADC, PADW, PADH = (0, -8.5), 33.0, 41.5; LC = (22.0, 48.0); SC = [(-31.5, 49.5), (31.5, -0.0)][:1]
tl = [loft("t", PADW + 0.9, PADH + 0.9, 8.9, [(0, 35.0), (0, 45)], BLACK, rd, PADC, back=True), loft("t", 6.6, 6.6, 6.6, [(0, 28.0), (0, 45)], BLACK, rd, LC, back=True)]
tl += [loft("t", 4.6, 4.6, 4.6, [(0, 34.0), (0, 45)], BLACK, rd, c, n=7, back=True) for c in SC]
tl += [loft("t", 1.0, 1.0, 1.0, [(0, 31.0), (0, 45)], BLACK, rd, (-12 + 4.6 * i, 48.0), n=4, back=True) for i in range(5)]      # the sounder's holes
cut(sh, tl)
loft("pad", PADW, PADH, 8, fillet(34.0, 37.4, 1.3, 6), PAD, rd, PADC)
def outline(name, hw, hh, r, w, h, mat, parent, at):
    v, f = [], []; m = 36
    for q in (0, w): v += [((at[0] + a) * MM, -h * MM, (at[1] + b) * MM) for a, b in ring(hw - q, hh - q, r - q)]
    mesh(name, v, [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)], mat, parent)

for k, R in enumerate((8.0, 15.0, 22.0)):
    v, f = [], []; n = 18
    for i in range(n + 1): a = math.radians(-46 + 92 * i / n); v += [((PADC[0] - 13 + q * math.cos(a)) * MM, -37.45 * MM, (PADC[1] + q * math.sin(a)) * MM) for q in (R - 1.25, R + 1.25)]
    mesh("arc", v, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], PRINT, rd)
for i, c in enumerate(SC): screw("rs", c, 35.0, 3.9, rd, i * 1.1)
# the lamp: a steel ring, a polished cup, a small emitter at its bottom, an amber glass dome over it
def turned(name, prof, mat, at, parent, n=40):
    v, f = [], []
    for r, h in prof: v += [((at[0] + r * math.cos(2 * math.pi * i / n)) * MM, -h * MM, (at[1] + r * math.sin(2 * math.pi * i / n)) * MM) for i in range(n)]
    for k in range(len(prof) - 1): f += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
    f.append(tuple((len(prof) - 1) * n + i for i in range(n))); o = mesh(name, v, f, mat, parent); o.data.set_sharp_from_angle(angle=math.radians(50)); return o
turned("bezel", [(6.5, 28), (6.5, 38.6), (6.3, 39.2), (5.9, 39.4), (5.3, 39.1), (5.1, 38.4), (5.1, 36.4), (4.7, 34.4), (3.6, 32.2), (1.8, 31.0)], SCREW, LC, rd)
turned("dome", [(5.05, 38.2)] + [(5.05 * math.cos(a), 38.4 + 3.4 * math.sin(a)) for a in np.linspace(0.05, 1.5, 12)], LENS, LC, rd)
def emit(name, col, s):
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; N.remove(N["Principled BSDF"]); e = N.new("ShaderNodeEmission")
    e.inputs[0].default_value = col; e.inputs[1].default_value = s; m.node_tree.links.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m, e
EM, EME = emit("emitter", (1.0, 0.62, 0.12, 1), 8.0)
turned("emitter", [(1.5, 31), (1.5, 33.2), (1.2, 34.2), (0.5, 34.8)], EM, LC, rd)
def point(name, col, size, loc):
    l = bpy.data.lights.new(name, 'POINT'); l.color = col; l.shadow_soft_size = size; o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.visible_camera = False; return l
CUP = point("cup", (1.0, 0.60, 0.10), 0.0012, (RX + LC[0] * MM, -0.0368, RZ + 0.004 + LC[1] * MM)); GLOW = point("glow", (1.0, 0.52, 0.12), 0.004, (RX + LC[0] * MM, -0.049, RZ + 0.004 + LC[1] * MM))

# ── the leaf ─────────────────────────────────────────────────────────────────
leaf = empty("leaf"); LW = 1.64; FY, BY = -0.077, -0.021; BZ = RZ - 0.018       # front and back of the leaf; the lock bar's height
MR0, MR1 = RZ - 0.29, RZ - 0.135
boxes("stile1", [(0.016, 0.082, FY, BY, 0.02, 2.24)], STILE, leaf, 0.0028, 4)
boxes("stile2", [(LW - .09, LW, FY, BY, 0.02, 2.24)], STILE, leaf, 0.0028, 4)
boxes("rails", [(0.082, LW - .09, FY + .004, BY - .004, 2.10, 2.24), (0.082, LW - .09, FY + .004, BY - .004, MR0 - .01, MR1 - .012), (0.082, LW - .09, FY + .006, BY - .006, 0.02, MR0)], POST, leaf, 0.002, 3)
boxes("rubplate", [(0.108, LW - .094, FY - .0015, FY + .006, MR0, MR1 - .018)], PLATE, leaf, 0.0012, 3)
for i in range(9): screw("ps", ((0.14 + i * 0.17) * 1000, (MR1 - .034) * 1000), 78.2, 4.2, leaf, i * .7)
boxes("glazing", [(0.082, 0.092, -0.058, -0.040, MR1 - .012, 2.10), (LW - .101, LW - .09, -0.058, -0.040, MR1 - .012, 2.10), (0.082, LW - .09, -0.058, -0.040, MR1 - .012, MR1)], RUBBER, leaf, 0.0015, 2)
mesh("pane", [(0.088, -0.050, MR1 - .005), (LW - .095, -0.050, MR1 - .005), (LW - .095, -0.050, 2.11), (0.088, -0.050, 2.11)], [(0, 1, 2, 3)], PANE, leaf, smooth=False)
boxes("carrier", [(0.0085, 0.0165, -0.0715, -0.0215, 0.03, 2.23)], RUBBER, leaf, 0.0008, 2)                       # the seal's carrier strip and its rubber bulb
def bulb():
    pf = [(0.0100, -0.0605), (0.0060, -0.0600)] + [(0.0055 - 0.0065 * math.sin(a), -0.049 - 0.0105 * math.cos(a)) for a in np.linspace(0.15, math.pi - 0.15, 14)] + [(0.0060, -0.0380), (0.0100, -0.0375)]
    v = [(x, y, z) for z in (0.03, 2.23) for x, y in pf]; n = len(pf); mesh("bulb", v, [(i, n + i, n + i + 1, i + 1) for i in range(n - 1)], RUBBER, leaf)
bulb()
# the lock: a powered bolt in a cast body on the post, a milled keep on the leaf
def capscrew(at, front, parent, r=4.3, turn=0.0):
    """A socket cap screw on its washer: chamfered head, hexagon socket."""
    turned("washer", [(r + 1.7, front), (r + 1.7, front + 0.9), (r + 1.5, front + 1.1)], ZINC, at, parent, 36); n = 48; v, f = [], []; h1 = front + 1.1
    for q, h in ((r, h1), (r, h1 + 0.95 * r), (0.94 * r, h1 + 1.10 * r)): v += [(q * math.cos(2 * math.pi * i / n), h, q * math.sin(2 * math.pi * i / n)) for i in range(n)]
    for h in (h1 + 1.10 * r, h1 + 0.35 * r):
        for i in range(n): a = 2 * math.pi * i / n; q = 0.52 * r / math.cos((a + turn) % (math.pi / 3) - math.pi / 6) * 0.9; v.append((q * math.cos(a), h, q * math.sin(a)))
    for k in range(4): f += [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for i in range(n)]
    f.append(tuple(4 * n + i for i in range(n))); o = mesh("cap", [((at[0] + x) * MM, -y * MM, (at[1] + z) * MM) for x, y, z in v], f, ZINC, parent); o.data.set_sharp_from_angle(angle=math.radians(35))
BZ = RZ - 0.004; AX = 27.0; lk = empty("lockbody", (0, -0.072, BZ)); BR = 13.0       # the bolt's axis stands 27 mm off the post; the bolt is 26 mm thick
loft("flange", 41, 43, 6, fillet(0, 8.0, 1.6, 5), CAST, lk, (-49.0, 0), n=11)
loft("web1", 18.0, 18.0, 3, [(-4.0, 7.5), (-1.2, 9.4), (0, 12.5), (0, AX)], CAST, lk, (-72.0, 0)); loft("web2", 5.6, 16.5, 2, [(-3.5, 7.5), (-1.0, 9.2), (0, 12.0), (0, AX)], CAST, lk, (-22.0, 0))
turnx("drive", [(-90.5, 6), (-90.5, 7), (-92.0, 7.4), (-92.0, 18.0), (-90.0, 20.4), (-88.4, 21.0), (-60.5, 21.0), (-60.0, 20.4), (-60.0, 19.4), (-58.4, 19.4), (-58.4, 20.4), (-57.9, 21.0), (-54.0, 21.0), (-52.6, 20.2), (-52.0, 18.6), (-52.0, 13.2)], CAST, lk, -AX)      # the drive's housing
turnx("guide", [(-28.0, 13.3), (-28.0, 18.4), (-26.8, 19.6), (-17.6, 19.6), (-16.4, 18.4), (-16.4, 13.3)], CAST, lk, -AX); turnx("ring", [(-29.2, 13.3), (-29.2, 15.6), (-28.6, 16.2), (-15.8, 16.2), (-15.0, 15.4), (-15.0, 13.3)], MILL, lk, -AX)      # the front guide with its steel bush
turnx("wiper", [(-53, 15), (-51.0, 15.4), (-49.8, 13.3), (-50.8, 13.1)], RUBBER, lk, -AX)
for sx in (-1, 1):
    for sz in (-1, 1): capscrew((-49 + sx * 32.5, sz * 34.0), 8.0, lk, turn=sx * 0.4 + sz * 0.9)
bar = empty("bar", (0, 0, 0), lk); BOLT_OUT = 0.038                           # how far it travels
turnx("rod", [(-50.5, BR), (-30, BR), (0, BR), (0.6, BR - 1.0), (3.4, BR - 1.0), (4.0, BR), (8.0, BR), (8.6, BR - 1.0), (10.0, BR - 1.0), (10.6, BR), (32.0, BR), (32.7, BR - 0.35), (37.0, BR - 3.4), (37.6, BR - 4.4), (37.6, 3.2), (36.0, 1.2)], BOLT, bar, -AX, n=96)      # two turned grooves, which show how far it has gone, and a lead-in chamfer
kp = empty("keep", (0, FY, BZ), leaf); KA = AX - 5.0
loft("keepbase", 26, 43, 5, fillet(0, 6.0, 1.3, 5), MILL, kp, (44, 0), n=11)
kb = loft("keepblock", 19.5, 23.0, 3.0, fillet(5.5, 42.0, 2.0, 5), MILL, kp, (40, 0), n=9, back=True)
cut(kb, [turnx("t", [(10, 13.7), (80, 13.7)], BLACK, kp, -KA), turnx("t", [(10, 16.4), (20.6, 16.4), (23.4, 13.6)], BLACK, kp, -KA), loft("t", 8.0, 7.5, 7.4, [(0, KA), (0, 60)], BLACK, kp, (37.0, 0), back=True)])      # bored through, its mouth countersunk, a window to see the bolt by
for sz in (-1, 1):
    for sx in (-1, 1): capscrew((44 + sx * 17.0, sz * 34.5), 6.0, kp, 4.0, turn=sz * 0.7 + sx)

# ── the server hall, along its own +Y, turned to stand behind the opening ────
CAMX, CAMY = -0.492, -0.815
HAZ = math.radians(float(os.environ.get("HAZ", 61)))                          # the aisle's direction, from +x
hr0 = empty("hallroot", (CAMX, CAMY, 0)); hr0.rotation_euler = (0, 0, HAZ - math.pi / 2)
XL, XR, YL, YR, YE = -0.66, 1.10, 3.6, 2.4, 20.0; RW = 0.75; XC = (XL + XR) / 2
HAZE = (0.0040, 0.0052, 0.0060, 1.0)
def hall(name, col, rough, metallic=0.0, var=0.0):
    """Things never in focus; the air dims them toward a cool grey with distance (no volume needed)."""
    g = G(name); sx = g.N.new("ShaderNodeSeparateXYZ"); g.L.new(g.co, sx.inputs[0])
    g.set(Base_Color=lin(col), Roughness=rough, Metallic=metallic, Emission_Color=HAZE, Emission_Strength=g.ramp(sx.outputs[1], 4.0, 28.0, 0.0, 1.0))
    if var: g.set(Roughness=g.ramp(g.noise(3.0, 3), 0.35, 0.65, rough - var, rough + var))
    g.m.cycles.emission_sampling = 'NONE'; return g.m
M = {k: [] for k in ("frame", "post", "dark", "unit", "lip", "tray", "cable", "cable2", "door", "dframe", "handle")}; LED = [[], [], []]; hr = random.Random(21); U1 = 0.04445
for side, x, y_ in ((-1, XL, YL), (1, XR, YR)):
    for i in range(int((YE - y_) / RW)):
        y0 = y_ + i * RW; y1 = y0 + RW; s = side; X = lambda a, b: tuple(sorted((x + s * a, x + s * b))); D = 0.5
        M["frame"] += [(*X(0.02, D), y0 + .002, y0 + .020, 0.02, 2.1), (*X(0.02, D), y1 - .020, y1 - .002, 0.02, 2.1), (*X(0, D), y0, y1, 2.06, 2.12), (*X(0, D), y0, y1, 0.02, 0.09)]
        M["post"] += [(*X(0, 0.05), y0 + .004, y0 + .026, 0.09, 2.06), (*X(0, 0.05), y1 - .026, y1 - .004, 0.09, 2.06)]
        M["dark"].append((*X(0.13, 0.15), y0 + .03, y1 - .03, 0.09, 2.06)); z = 0.12; n = hr.choice((2, 4, 2))
        while z + n * U1 < 2.05:
            hU = n * U1
            if hr.random() < 0.92:
                M["unit"].append((*X(0.030, 0.12), y0 + .036, y1 - .036, z + .014, z + hU - .006)); M["lip"].append((*X(0.026, 0.12), y0 + .036, y1 - .036, z + .001, z + .013))
                if hr.random() < 0.17: q = hr.uniform(.0035, .008); yl = y0 + hr.uniform(.08, .66); zl = z + hr.uniform(.02, hU - .01); LED[hr.choice((0, 0, 1, 2))].append((*X(-0.012, -0.004), yl, yl + 2 * q, zl - q, zl + q))
            z += hU
        if i % 5 in (1, 4):                                                       # most racks have their perforated door on
            M["door"].append((*X(0.004, 0.006), y0 + .05, y1 - .05, 0.13, 2.02))
            M["dframe"] += [(*X(-0.004, 0.016), y0 + .028, y0 + .062, 0.10, 2.05), (*X(-0.004, 0.016), y1 - .062, y1 - .028, 0.10, 2.05), (*X(-0.004, 0.016), y0 + .03, y1 - .03, 2.00, 2.05), (*X(-0.004, 0.016), y0 + .03, y1 - .03, 0.10, 0.15)]
            M["handle"].append((*X(-0.026, -0.004), y0 + .036, y0 + .050, 1.00, 1.12))
for x in (XL - 0.36, XR - 0.04):                                             # wire-basket trays over the front edge of each row, full of cable
    M["tray"] += [(x, x + .004, 3, YE, 2.36, 2.44), (x + .396, x + .40, 3, YE, 2.36, 2.44)] + [(x, x + .40, 3 + k * .30, 3 + k * .30 + .014, 2.355, 2.362) for k in range(int((YE - 3) / .30))]
    for k in range(7): M[("cable", "cable2")[k % 3 == 1]].append((x + .02 + k * .052, x + .066 + k * .052, 3, YE, 2.365, 2.40 + .02 * (k % 2)))
    M["tray"] += [(xx, xx + .014, 3 + k * 1.8, 3 + k * 1.8 + .014, 2.36, 2.9) for xx in (x, x + .386) for k in range(int((YE - 3) / 1.8))]
for k in range(-4, 5):
    x0 = XC + k * .75 - .375; ye = YE + 0.9; M["frame"].append((x0 + .004, x0 + .746, ye, ye + .3, .02, 2.12)); M["dframe"] += [(x0 + .02, x0 + .07, ye - .02, ye, .1, 2.06), (x0 + .68, x0 + .73, ye - .02, ye, .1, 2.06), (x0 + .02, x0 + .73, ye - .02, ye, 2.0, 2.06)]
    M["lip"] += [(x0 + .09, x0 + .66, ye - .012, ye, .3 + j * .18, .318 + j * .18) for j in range(9)]
hm = {"frame": hall("frame", "#1b1f22", 0.42), "post": hall("hpost", "#4a5157", 0.42, 0.2), "dark": hall("dark", "#050506", 0.6), "unit": hall("unit", "#33383c", 0.42), "lip": hall("lip", "#6a7178", 0.40, 0.3),
      "tray": hall("tray", "#54585c", 0.4, 0.6), "cable": hall("cable", "#33485a", 0.5), "cable2": hall("cable2", "#8a8c8c", 0.5), "dframe": hall("dframe", "#3b4247", 0.38), "handle": hall("handle", "#4c5258", 0.4, 0.5)}
def perforated():
    """A sheet drilled with 5 mm holes: from this far a tone and a glimpse of what is behind, so it is drawn as that."""
    m = hall("perf", "#2b3135", 0.45, 0.2); N, L = m.node_tree.nodes, m.node_tree.links; t = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = 0.45
    L.new(N["Principled BSDF"].outputs[0], mx.inputs[1]); L.new(t.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
hm["door"] = perforated()
for k, it in M.items(): boxes("h_" + k, it, hm[k], hr0)
boxes("floor", [(-3 + j * .6 + .005, -3 + j * .6 + .595, 0.2 + k * 0.6 + .005, 0.2 + k * 0.6 + .595, -0.03, 0.0) for k in range(46) for j in range(10)], hall("floor", "#4b5054", 0.30, var=0.06), hr0)
boxes("ceiling", [(-3, 3, 1.0, YE + 2, 2.95, 2.97)], hall("ceil", "#3a3e41", 0.7), hr0); boxes("endwall", [(-3, 3, YE + 1, YE + 1.1, 0, 3.0)], hall("endw", "#5a6064", 0.6), hr0)
for k, c in enumerate(((0.72, 0.90, 1.0, 1), (0.60, 1.0, 0.88, 1), (0.80, 0.92, 1.0, 1))): boxes("leds%d" % k, LED[k], emit("led%d" % k, c, (2.6, 3.2, 1.8)[k])[0], hr0)

# the corridor: its far wall, only ever seen as a soft reflection in the glass
boxes("corr", [(-3, 7, -2.42, -2.40, 0, 3)], flat("corrm", "#2c2a28", 0.8)); boxes("cfloor", [(-3, 7, -2.42, 0.0, -0.05, -0.001)], flat("cfl", "#33322f", 0.5)); boxes("sill", [(-0.1, OPEN + .1, -0.10, WT, -0.02, 0.002)], GALV)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, parent=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.parent = parent
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
R0 = (RX, -0.03, RZ)
area("low", (0.86, 0.93, 1.0), 1.6, 1.4, 0.28, (2.6, -2.0, 0.30), (0.1, 0, RZ))                                 # what little the far end of the corridor sends back: the leaf's brushed edge needs something to mirror
KEYL = area("key", (1.0, 0.82, 0.62), 3.3, 0.07, 0.26, (-0.76, -0.50, RZ + 0.44), (0.0, -0.09, RZ)); KEYL.data.spread = math.radians(38)      # one shaded lamp, left and high, raking the wall
GL = area("graze", (1.0, 0.88, 0.74), 1.0, 0.10, 0.34, (-0.10, -0.62, RZ + 0.42), (-0.01, -0.10, BZ))      # the same warm corridor light, as the round steel mirrors it: it falls on the bolt alone
gc = bpy.data.collections.new("steel"); [gc.objects.link(bpy.data.objects[n]) for n in ("rod",)]; GL.light_linking.receiver_collection = gc
BOUNCE = area("bounce", (0.66, 0.84, 1.0), 1.0, 0.5, 0.9, (0.75, -0.95, RZ + 0.10), (0.0, -0.09, BZ))    # hall light thrown back by the corridor's far wall; follows the gap
hl = area("hall", (0.82, 0.92, 1.0), 520.0, 1.0, YE - 5, (XC, YE / 2 + 1.5, 2.80), (XC, YE / 2 + 1.5, 0), hr0); hl.visible_glossy = False
SP = area("spill", (0.70, 0.87, 1.0), 26.0, 0.8, 1.0, (0.30, 1.10, 1.75), (0.03, -0.09, BZ)); SP.visible_glossy = False      # the first ceiling light behind the door: it reaches bolt and keep only through the gap
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.0045, 0.0055, 1.0)

# ── motion ───────────────────────────────────────────────────────────────────
TRAVEL, F_OPEN, F_CLOSE, N_OPEN, N_CLOSE = 0.62, 54, 160, 96, 104
def sm(t): t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)
def table(a, b, n=4000):
    """Position of a driven leaf: speed ramps up over the share a, holds, ramps down over the share b."""
    t = (np.arange(n) + 0.5) / n; v = np.minimum(1, np.minimum(t / a, (1 - t) / b)); v = v * v * (3 - 2 * v); return np.r_[0, np.cumsum(v)] / v.sum()
TO, TC = table(0.62, 0.32), table(0.30, 0.66)
def tab(T, t): return float(np.interp(min(1, max(0, t)) * (len(T) - 1), np.arange(len(T)), T))
def leaf_x(f):
    f = (f - 1) % NF + 1
    x = TRAVEL * (tab(TO, (f - F_OPEN) / N_OPEN) - tab(TC, (f - F_CLOSE) / N_CLOSE)); t = f - (F_CLOSE + N_CLOSE - 5)
    return x - (0.0016 * sm(t / 5) * (1 - sm((t - 5) / 9)) if t > 0 else 0)                      # it presses into its seal and comes back
def bar_x(f): f = (f - 1) % NF + 1; return -BOLT_OUT * (sm((f - 30) / 20) - sm((f - 270) / 17))       # drawn back before the leaf moves, home when it stands
def lamp(f): f = (f - 1) % NF + 1; return 0.14 + 0.86 * (sm((f - 21) / 8) - sm((f - 289) / 8))

# ── camera ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.lens = float(os.environ.get("LENS", 85)); cam.sensor_width = 36; cam.clip_start = 0.02
cam.dof.use_dof = True; cam.dof.aperture_fstop = float(os.environ.get("FSTOP", 11.0)); cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = 0.3
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
AZ, EL = math.radians(float(os.environ.get("AZ", 57))), math.radians(float(os.environ.get("EL", 1.2)))
FOC = Vector((-0.020, -0.112, BZ))
def cam_at(f):
    p = 2 * math.pi * (f - 1) / NF; loc = Vector((CAMX + 0.007 * math.sin(p), CAMY + 0.004 * math.cos(p), RZ - 0.022 + 0.003 * math.cos(p)))
    aim = Vector((CAMX + math.cos(AZ), CAMY + math.sin(AZ), RZ - 0.022 + math.tan(EL))) + Vector((0.005 * math.sin(p), 0, 0)); ax = (aim - loc).normalized()
    return loc, ax.to_track_quat('-Z', 'Y').to_euler(), (FOC - loc).dot(ax)
prev = None
for f in range(-4, NF + 8):                                                 # the whole loop in every run, so that sections of the render match
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    x = leaf_x(f); leaf.location = (x, 0, 0); leaf.keyframe_insert("location", frame=f); bar.location = (bar_x(f), 0, 0); bar.keyframe_insert("location", frame=f)
    a = lamp(f); EME.inputs[1].default_value = 6.0 * a; EME.inputs[1].keyframe_insert("default_value", frame=f)
    CUP.energy = 0.0030 * a; CUP.keyframe_insert("energy", frame=f); GLOW.energy = 0.007 * a; GLOW.keyframe_insert("energy", frame=f)
    BOUNCE.data.energy = 0.10 + 2.2 * sm(max(0.0, x) / 0.34); BOUNCE.data.keyframe_insert("energy", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.15; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 4; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 4; cy.transparent_max_bounces = 10
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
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
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
