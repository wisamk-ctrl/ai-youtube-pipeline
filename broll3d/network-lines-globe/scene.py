"""network-lines-globe, Blender Cycles: a big display globe of blued steel with cast bronze land, wired up as a network, seen low and close.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based; frame 301 = frame 1). Three things move, all pure functions of the frame number:
  - the globe turns on its motor drive through a slow arc and back, with eased ends (face_at); the warm lamp stands still, so the shadows of the
    wires, coasts and mountains travel over the metal;
  - six small lamps in the pins along one route brighten in turn, softly (lamp_at);
  - the camera, on a small closed ellipse (cam_at).
Gold appears once: one wire and its two pins.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check the loop and the layout, and stop.

Authored in millimetres (globe radius 600), built in metres. Land, coasts and heights are real data, made by build_geo.py (see there for the
sources). Physical coastlines only: no borders, names, letters or digits; the only marks are the plain degree strokes on the meridian ring.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true")
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, MM = 30, 300, 0.001
HERE = os.path.dirname(os.path.abspath(__file__)); GEO = os.path.join(HERE, "geo")
G_ = np.load(os.path.join(GEO, "globe.npz")); R, LAT0, LON0, CAP, RMAX, THICK = (float(v) for v in G_["cfg"])

# ── the motion ───────────────────────────────────────────────────────────────
FACE_LAT, FACE_LON, SWING = 17.0, 43.0, 12.0                      # the latitude and mean longitude turned to the lens; the arc each way, degrees
def face_at(f): return FACE_LON - SWING * math.cos(2 * math.pi * (f - 1) / NF)
def ss(t): t = min(1.0, max(0.0, t)); return t * t * t * (t * (6 * t - 15) + 10)
def lamp_at(i, f):
    """brightness 0..1 of the i-th lamp: up in 14 frames, stays, dies down in 40; each lamp 24 frames after the one before, once a loop."""
    u = (f - 1 + 28 - 24 * i) % NF; return ss(u / 14) * (1 - ss((u - 34) / 40))
LAMP_LOW, LAMP_HIGH = 0.12, 3.6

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
def objco(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def attr(N, n): a = N.new("ShaderNodeAttribute"); a.attribute_name = n; return a.outputs["Fac"]
def lonlat(N, L, P):
    """degrees of latitude and longitude, and the cosine of the latitude, from the globe's own coordinates"""
    s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); x, y, z = s.outputs; r = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', x, x), mth(N, L, 'MULTIPLY', y, y)))
    return mth(N, L, 'MULTIPLY', mth(N, L, 'ARCTAN2', z, r), 180 / math.pi), mth(N, L, 'MULTIPLY', mth(N, L, 'ARCTAN2', y, x), 180 / math.pi), mth(N, L, 'DIVIDE', r, R * MM)
def sea_mat():
    """Blued steel, turned on a lathe: a fine grain along the parallels, patchy oxide, an engraved net of lines, dust and dirt along the foot of the coasts."""
    m, N, L, b = new_mat("blued_steel"); P = objco(N); la, lo, cs = lonlat(N, L, P); b.inputs["Metallic"].default_value = 1.0
    uv = N.new("ShaderNodeUVMap"); t = N.new("ShaderNodeTexImage"); im = bpy.data.images.load(os.path.join(GEO, "coast.png")); im.colorspace_settings.name = 'Non-Color'; t.image = im; t.extension = 'EXTEND'; L.new(uv.outputs[0], t.inputs[0]); d = t.outputs[0]
    v = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'MULTIPLY', la, 1.0), v.inputs[0]); L.new(mth(N, L, 'MULTIPLY', lo, 0.045), v.inputs[1]); g = noise(N, L, v.outputs[0], 4.2, 3.0, 0.6)
    big = noise(N, L, P, 5.5, 2.0, 0.6); mid = noise(N, L, P, 30.0, 3.0, 0.65)
    k = math.pi / 180 * R; q = mth(N, L, 'MINIMUM', mth(N, L, 'MULTIPLY', mth(N, L, 'PINGPONG', la, 7.5), k), mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', mth(N, L, 'PINGPONG', lo, 7.5), k), cs)); line = rng(N, L, q, 0.35, 0.85, 1.0, 0.0)
    foot = mth(N, L, 'MULTIPLY', rng(N, L, d, 0.02, 0.42, 1.0, 0.0), rng(N, L, mid, 0.34, 0.62, 0.35, 1.0))
    c = mix(N, L, rng(N, L, big, 0.36, 0.66, 0.0, 1.0), lin("#435260"), lin("#28333d")); c = mix(N, L, rng(N, L, mid, 0.52, 0.74, 0.0, 0.35), c, lin("#5d5a52")); c = mix(N, L, mth(N, L, 'MULTIPLY', line, 0.85), c, lin("#0b0d0f"))
    L.new(mix(N, L, mth(N, L, 'MULTIPLY', foot, 0.8), c, lin("#4a4336")), b.inputs["Base Color"]); L.new(rng(N, L, foot, 0.0, 1.0, 1.0, 0.45), b.inputs["Metallic"])
    ro = mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, 0.36, 0.46), rng(N, L, mid, 0.42, 0.72, 0.0, 0.13)); L.new(mth(N, L, 'ADD', ro, mth(N, L, 'MULTIPLY', foot, 0.25)), b.inputs["Roughness"])
    b.inputs["Anisotropic"].default_value = 0.45; tn = N.new("ShaderNodeTangent"); tn.direction_type = 'RADIAL'; tn.axis = 'Z'; L.new(tn.outputs[0], b.inputs["Tangent"])
    n1 = bump(N, L, b, g, 0.00006, 0.35); bump(N, L, b, line, 0.0006, 0.8, prev=n1).node.invert = True; return m
def land_mat():
    """Cast bronze, chemically darkened: brown-black in the hollows with a breath of green, rubbed to metal on the heights and the coast's edge."""
    m, N, L, b = new_mat("cast_bronze"); P = objco(N); h, d = attr(N, "h"), attr(N, "d")
    big = noise(N, L, P, 9.0, 2.0, 0.62); mid = noise(N, L, P, 60.0, 3.0, 0.62); fine = noise(N, L, P, 420.0, 2.0, 0.6)
    rub = mth(N, L, 'MULTIPLY', rng(N, L, h, THICK + 1.2, THICK + 6.0, 0.0, 1.0), rng(N, L, mid, 0.35, 0.65, 0.3, 1.0)); lip = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, d, 0.3, 0.7, 0.0, 1.0), rng(N, L, d, 1.2, 2.6, 1.0, 0.0)), rng(N, L, big, 0.36, 0.62, 0.25, 1.0)); worn = mth(N, L, 'MAXIMUM', mth(N, L, 'MULTIPLY', rub, 0.75), mth(N, L, 'MULTIPLY', lip, 0.85))
    pat = mth(N, L, 'MULTIPLY', rng(N, L, h, THICK + 2.4, THICK - 0.6, 0.0, 1.0), rng(N, L, big, 0.43, 0.65, 0.0, 1.0)); pat = mth(N, L, 'MULTIPLY', pat, rng(N, L, mid, 0.36, 0.66, 0.25, 1.0))
    c = mix(N, L, rng(N, L, mid, 0.34, 0.68, 0.0, 1.0), lin("#4d3a2a"), lin("#2c221a")); c = mix(N, L, mth(N, L, 'MULTIPLY', pat, 0.8), c, lin("#48625a")); c = mix(N, L, worn, c, lin("#87694c")); c = mix(N, L, rng(N, L, fine, 0.50, 0.72, 0.0, 0.45), c, lin("#1c1612")); dust = mth(N, L, 'MULTIPLY', rng(N, L, h, THICK + 1.6, THICK - 0.4, 0.0, 1.0), mth(N, L, 'MULTIPLY', rng(N, L, big, 0.5, 0.34, 0.0, 1.0), rng(N, L, mid, 0.42, 0.62, 0.0, 0.42))); L.new(mix(N, L, dust, c, lin("#6b6252")), b.inputs["Base Color"])
    L.new(mth(N, L, 'SUBTRACT', 0.92, mth(N, L, 'MULTIPLY', pat, 0.55)), b.inputs["Metallic"])
    L.new(mth(N, L, 'ADD', mth(N, L, 'SUBTRACT', rng(N, L, mid, 0.3, 0.7, 0.50, 0.62), mth(N, L, 'MULTIPLY', worn, 0.03)), mth(N, L, 'MULTIPLY', pat, 0.2)), b.inputs["Roughness"])
    n1 = bump(N, L, b, mid, 0.0005, 0.16); bump(N, L, b, fine, 0.0004, 0.4, prev=n1); return m
def metal(name, col, rough, tarnish, scale=60.0, tk=0.7, var=0.05, met=1.0, bmp=0.0):
    m, N, L, b = new_mat(name); P = objco(N); b.inputs["Metallic"].default_value = met; n = noise(N, L, P, scale, 4.0, 0.6)
    L.new(rng(N, L, n, 0.3, 0.7, rough - var, rough + var), b.inputs["Roughness"]); L.new(mix(N, L, rng(N, L, n, 0.42, 0.7, 0.0, tk), lin(col), lin(tarnish)), b.inputs["Base Color"])
    if bmp: bump(N, L, b, noise(N, L, P, scale * 14, 2.0), bmp, 0.5)
    return m
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
def emit(name, col, s):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin("#101010"); b.inputs["Emission Color"].default_value = lin(col); b.inputs["Emission Strength"].default_value = s; m.cycles.emission_sampling = 'NONE'; return m
def jewel(i):
    """a small lamp behind a ground glass dome: the filament shows as a hot core, the rim of the glass stays amber-brown"""
    m, N, L, b = new_mat("lamp_%d" % i); b.inputs["Base Color"].default_value = lin("#3f2e1f"); b.inputs["Roughness"].default_value = 0.22; b.inputs["Coat Weight"].default_value = 0.5
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.5; f = rng(N, L, lw.outputs["Facing"], 0.05, 0.75, 1.0, 0.06); f = mth(N, L, 'POWER', f, 1.7)
    v = N.new("ShaderNodeValue"); v.name = "power"; L.new(mth(N, L, 'MULTIPLY', f, v.outputs[0]), b.inputs["Emission Strength"]); L.new(mix(N, L, f, lin("#b8571a"), lin("#ffb45c")), b.inputs["Emission Color"])
    m.cycles.emission_sampling = 'FRONT'; return m

# ── a small mesh kit, in millimetres ─────────────────────────────────────────
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm = [], [], [], []; s.T = Matrix.Identity(4)
    def add(s, verts, faces, mat, smooth=False):
        n = len(s.v); T = s.T; s.v += [tuple(T @ Vector(p)) for p in verts]; s.f += [tuple(k + n for k in f) for f in faces]; s.m += [mat] * len(faces); s.sm += [smooth] * len(faces)
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=1.0):
        lo, hi = (x0, y0, z0), (x1, y1, z1); vs, idx, fs = [], {}, []
        for i in range(8):
            sg = [(i >> a) & 1 for a in range(3)]
            for ax in range(3): idx[i, ax] = len(vs); vs.append([(hi[a] if sg[a] else lo[a]) + (0 if a == ax else (-c if sg[a] else c)) for a in range(3)])
        for ax in range(3):
            a, b = [q for q in range(3) if q != ax]
            for sd in (0, 1): fs.append([idx[k, ax] for k in (sd << ax, (sd << ax) | (1 << a), (sd << ax) | (1 << a) | (1 << b), (sd << ax) | (1 << b))])
            for sa in (0, 1):
                for sb in (0, 1): k = (sa << a) | (sb << b); k2 = k | (1 << ax); fs.append([idx[k, a], idx[k2, a], idx[k2, b], idx[k, b]])
        for i in range(8): fs.append([idx[i, 0], idx[i, 1], idx[i, 2]])
        s.add(vs, fs, mat)
    def lathe(s, prof, mat, seg=32, smooth=True, cap=True):
        vs = [(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z) for z, r in prof for k in range(seg)]
        s.add(vs, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(prof) - 1) for k in range(seg)], mat, smooth)
        if cap: s.add(vs[-seg:], [tuple(range(seg))], mat)
    def tube(s, C, r, mat, seg=16):
        vs, fs, nr = [], [], None; C = [Vector(p) for p in C]
        for i, p in enumerate(C):
            t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr)
            for k in range(seg): a = 2 * math.pi * k / seg; vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * r)
        s.add(vs, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(C) - 1) for k in range(seg)], mat, True)
    def obj(s, name, mats, sharp=35.0):
        me = bpy.data.meshes.new(name); me.from_pydata((np.asarray(s.v, np.float64) * MM).tolist(), [], s.f); used = sorted(set(s.m)); re = {v: i for i, v in enumerate(used)}
        for v in used: me.materials.append(mats[v])
        me.polygons.foreach_set("material_index", [re[i] for i in s.m]); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        me.polygons.foreach_set("use_smooth", s.sm); me.set_sharp_from_angle(angle=math.radians(sharp)); me.update(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o

# ── the picture's frame of reference ─────────────────────────────────────────
# D: from the globe's centre to the lens; RT, UP: right and up in the picture. The lens is a little below the globe's middle.
EL = math.radians(-7.0); D = Vector((0, -math.cos(EL), math.sin(EL))); RT = Vector((1, 0, 0)); UP = RT.cross(-D).normalized()
LENS, DIST = 80.0, 2350.0
HW = 20.25 / LENS * DIST                                          # height of the picture at the globe's middle
OX, OY = -0.55, -0.17                                             # where the globe's middle lies in the picture, in picture heights from the centre
LEAN = math.radians(14.0)                                         # the axis leans in the picture
fl = math.radians(FACE_LAT); AX = (math.sin(fl) * D + math.cos(fl) * (math.cos(LEAN) * UP + math.sin(LEAN) * RT)).normalized()
E1 = (D - AX * D.dot(AX)).normalized(); E2 = AX.cross(E1); BASE = Matrix((E1, E2, AX)).transposed()

# ── the globe ────────────────────────────────────────────────────────────────
tilt = bpy.data.objects.new("axis", None); sc.collection.objects.link(tilt); tilt.rotation_mode = 'QUATERNION'; tilt.rotation_quaternion = BASE.to_quaternion()
spin = bpy.data.objects.new("drive", None); sc.collection.objects.link(spin); spin.parent = tilt
def unit(lon, lat): lo, la = np.radians(lon), np.radians(lat); return np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)], -1)
C0 = unit(LON0, LAT0); EA = unit(LON0 + 90, 0.0); NO = np.cross(C0, EA)
def plane2unit(p):
    r = np.hypot(p[:, 0], p[:, 1]); c = 2 * np.arctan(r / (2 * R)); q = np.where(r < 1e-9, 1, r); s = np.sin(c) / q; return np.cos(c)[:, None] * C0 + (p[:, 0] * s)[:, None] * EA + (p[:, 1] * s)[:, None] * NO
def unit2plane(u): c = u @ C0; k = 2 * R / (1 + np.maximum(c, -0.98)); return np.stack([k * (u @ EA), k * (u @ NO)], -1)
def unpack():  # geo/globe.npz holds seven whole-number columns as differences, bytes grouped by place, xz (see pack() in build_geo.py; trim_geo.py then drops what the camera never sees)
    import lzma
    n, m = (int(v) for v in G_["n"]); b = np.frombuffer(lzma.decompress(G_["z"].tobytes()), np.uint8); out = []; i = 0
    for k in (n, n, n, n, m, m, m): out.append(np.cumsum(np.ascontiguousarray(b[i:i + 4 * k].reshape(4, k).T).view("<i4").ravel().astype(np.int64))); i += 4 * k
    x, y, h, d, a, e, c = out; sp, sh, sd = G_["scale"] if "scale" in G_ else (500.0, 2000.0, 500.0); return np.stack([x, y], 1) / sp, h / sh, d / sd, np.stack([a, a + e, a + c], 1).astype(np.int32)
lp, lh, ld, lt = unpack()
me = bpy.data.meshes.new("land"); co = plane2unit(lp.astype(np.float64)) * (R + lh)[:, None] * MM; me.vertices.add(len(co)); me.vertices.foreach_set("co", co.astype(np.float32).ravel())
me.loops.add(len(lt) * 3); me.loops.foreach_set("vertex_index", lt.ravel()); me.polygons.add(len(lt)); me.polygons.foreach_set("loop_start", np.arange(len(lt), dtype=np.int32) * 3)
for n, a in (("h", lh), ("d", ld)): me.attributes.new(n, 'FLOAT', 'POINT').data.foreach_set("value", np.asarray(a, np.float32))
me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(len(lt), bool)); me.set_sharp_from_angle(angle=math.radians(50)); me.materials.append(land_mat())
land = bpy.data.objects.new("land", me); sc.collection.objects.link(land); land.parent = spin
nt, nf = 360, 720; th = np.linspace(0, math.pi, nt + 1); fi = np.arange(nf) / nf * 2 * math.pi; TH, FI = np.meshgrid(th, fi, indexing='ij'); u = np.cos(TH)[..., None] * C0 + (np.sin(TH) * np.cos(FI))[..., None] * EA + (np.sin(TH) * np.sin(FI))[..., None] * NO
rr = 2 * R * np.tan(np.minimum(TH, 2.6) / 2); uvv = np.stack([rr * np.cos(FI), rr * np.sin(FI)], -1) / (2 * RMAX) + 0.5
i, j = np.meshgrid(np.arange(nt), np.arange(nf), indexing='ij'); j2 = (j + 1) % nf; quad = np.stack([i * nf + j, (i + 1) * nf + j, (i + 1) * nf + j2, i * nf + j2], -1).reshape(-1, 4)
me = bpy.data.meshes.new("sea"); me.vertices.add(u.size // 3); me.vertices.foreach_set("co", (u.reshape(-1, 3) * R * MM).astype(np.float32).ravel()); me.loops.add(quad.size); me.loops.foreach_set("vertex_index", quad.ravel().astype(np.int32)); me.polygons.add(len(quad)); me.polygons.foreach_set("loop_start", np.arange(len(quad), dtype=np.int32) * 4)
me.uv_layers.new(name="UVMap").data.foreach_set("uv", uvv.reshape(-1, 2)[quad.ravel()].astype(np.float32).ravel()); me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(len(quad), bool)); me.materials.append(sea_mat())
sea = bpy.data.objects.new("sea", me); sc.collection.objects.link(sea); sea.parent = spin

# ── pins, wires, rivets ──────────────────────────────────────────────────────
WIRE, GOLD, PIN, RIVET, RING, TICK, BOLT, LAMP0 = 0, 1, 2, 3, 4, 5, 6, 10
MATS = {WIRE: metal("wire_nickel", "#5c5a56", 0.50, "#383631", scale=26.0, tk=0.8), GOLD: metal("gold", "#f0b13c", 0.40, "#dfa032", scale=20.0, tk=0.5, var=0.03), PIN: metal("pin_nickel", "#84827b", 0.42, "#4d4a44", scale=90.0, tk=0.8),
        RIVET: metal("rivet", "#4d5964", 0.46, "#2b323a", scale=120.0), RING: metal("ring_steel", "#3a3e42", 0.46, "#23262a", scale=16.0, bmp=0.00004), TICK: plain("degree_strokes", "#8c887c", 0.5, 0.6), BOLT: metal("bolt", "#6a6c6d", 0.42, "#35383b", scale=50.0)}
for i in range(6): MATS[LAMP0 + i] = jewel(i)
HUB = dict(dubai=(55.2, 25.1), jeddah=(39.4, 21.6), riyadh=(46.7, 24.7), cairo=(31.2, 30.0), istanbul=(28.7, 41.1), marseille=(5.6, 43.7), frankfurt=(8.7, 50.1), london=(-0.6, 51.6), madrid=(-3.7, 40.4), athens=(23.6, 38.2), nairobi=(37.0, -1.3), djibouti=(42.6, 11.5),
    lagos=(3.6, 6.8), johannesburg=(28.0, -26.2), mumbai=(73.2, 19.1), chennai=(79.9, 13.0), karachi=(67.2, 25.2), delhi=(77.2, 28.6), singapore=(102.6, 2.6), hongkong=(113.8, 23.0), tashkent=(69.3, 41.3), moscow=(37.6, 55.8), beijing=(116.3, 39.9), casablanca=(-7.3, 33.2), khartoum=(32.5, 15.6), stockholm=(17.6, 59.4), bangkok=(100.5, 14.1), capetown=(18.9, -33.6), addis=(38.7, 9.0), dakar=(-16.7, 14.8), tehran=(51.4, 35.7))
GOLDEN = ("dubai", "marseille"); ROUTE = ["london", "istanbul", "cairo", "jeddah", "karachi", "mumbai"]
LINKS = [("dubai", "riyadh"), ("riyadh", "jeddah"), ("dubai", "mumbai"), ("dubai", "karachi"), ("jeddah", "cairo"), ("cairo", "athens"), ("cairo", "istanbul"), ("istanbul", "frankfurt"), ("marseille", "frankfurt"), ("marseille", "madrid"), ("london", "frankfurt"), ("london", "madrid"), ("athens", "marseille"), ("djibouti", "jeddah"), ("djibouti", "nairobi"), ("djibouti", "mumbai"), ("nairobi", "johannesburg"),
    ("lagos", "casablanca"), ("lagos", "nairobi"), ("casablanca", "madrid"), ("khartoum", "cairo"), ("khartoum", "addis"), ("addis", "nairobi"), ("mumbai", "chennai"), ("mumbai", "delhi"), ("karachi", "delhi"), ("chennai", "singapore"), ("singapore", "hongkong"), ("delhi", "bangkok"), ("bangkok", "hongkong"), ("moscow", "istanbul"), ("moscow", "stockholm"), ("stockholm", "frankfurt"), ("tashkent", "moscow"), ("tashkent", "delhi"), ("hongkong", "beijing"), ("johannesburg", "capetown"), ("lagos", "capetown"), ("dakar", "lagos"), ("dakar", "casablanca"), ("tehran", "dubai"), ("tehran", "istanbul"), ("tehran", "tashkent"), GOLDEN]
def ground(uv):
    q = unit2plane(uv[None])[0]; e = np.hypot(*(lp - q).T); k = int(e.argmin()); return max(0.0, float(lh[k])) if e[k] < 3.0 else 0.0
k = Kit(); tip = {}; near = {}
for n, (lo, la) in HUB.items():
    p = unit(lo, la); g = ground(p); z = Vector(p); near[n] = g; k.T = Matrix.Translation(z * (R + g - 0.6)) @ z.to_track_quat('Z', 'Y').to_matrix().to_4x4(); mt = GOLD if n in GOLDEN else PIN
    k.lathe([(0, 6.0), (1.6, 6.0), (2.0, 5.6), (2.0, 3.6), (2.5, 2.9), (6.4, 2.7), (7.0, 3.4)], mt, cap=False)
    if n in ROUTE: k.lathe([(7.0, 3.4), (7.6, 5.0), (8.2, 5.4), (10.8, 5.4), (11.3, 5.1), (11.3, 4.3), (10.9, 4.2)], mt, cap=False); k.lathe([(10.6, 4.25), (12.4, 4.1), (13.7, 3.3), (14.5, 2.0), (14.8, 0.6)], LAMP0 + ROUTE.index(n)); tip[n] = 9.0
    else: k.lathe([(7.0, 3.4), (7.5, 4.3), (8.6, 4.95), (9.8, 5.05), (10.0, 4.8), (10.25, 4.8), (10.45, 5.0), (11.6, 4.7), (12.7, 3.8), (13.3, 2.6), (13.45, 2.1)], mt); tip[n] = 9.6
k.T = Matrix.Identity(4)
for a, b in LINKS:
    pa, pb = unit(*HUB[a]), unit(*HUB[b]); om = math.acos(float(np.clip(pa @ pb, -1, 1))); n = max(24, int(om * R / 4)); t = np.linspace(0, 1, n + 1); hi = (0.13 * om * R + 5.0) * (1.12 if (a, b) == GOLDEN else 1.0); hi = min(hi, 38.0)
    s = ((np.sin((1 - t) * om) / math.sin(om))[:, None] * pa + (np.sin(t * om) / math.sin(om))[:, None] * pb) * (R + (near[a] + tip[a]) * (1 - t) + (near[b] + tip[b]) * t + hi * (4 * t * (1 - t)) ** 0.85)[:, None]
    k.tube(s, 2.0 if (a, b) == GOLDEN else 1.45, GOLD if (a, b) == GOLDEN else WIRE)
from PIL import Image
CI = np.asarray(Image.open(os.path.join(GEO, "coast.png"))); shp = set()
for la in range(-60, 76, 15):
    for lo in range(-60, 180, 15):
        p = unit(lo, la); q = unit2plane(p[None])[0]; x, y = int((q[0] + RMAX) / (2 * RMAX) * CI.shape[0]), int((RMAX - q[1]) / (2 * RMAX) * CI.shape[0])
        if ground(p) == 0 and 0 <= x < CI.shape[0] and 0 <= y < CI.shape[0] and CI[y, x] > 110: z = Vector(p); k.T = Matrix.Translation(z * (R - 0.2)) @ z.to_track_quat('Z', 'Y').to_matrix().to_4x4(); k.lathe([(0, 3.3), (0.5, 3.2), (1.2, 2.6), (1.7, 1.6), (1.85, 0.7)], RIVET, seg=24)
net = k.obj("network", MATS); net.parent = spin

# ── the meridian ring: it carries the bearings, stands still, and has a stroke for every degree ──
k = Kit(); RI, RO, TW = R + 50.0, R + 78.0, 15.0                    # inner and outer radius, half its width
prof = [(-TW, RI + 3), (-TW + 3, RI), (TW - 3, RI), (TW, RI + 3), (TW, RO - 3), (TW - 3, RO), (-TW + 3, RO), (-TW, RO - 3)]; seg = 720
vs = [(r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z) for z, r in prof for i in range(seg)]; n = len(prof)
k.add(vs, [(a * seg + i, a * seg + (i + 1) % seg, ((a + 1) % n) * seg + (i + 1) % seg, ((a + 1) % n) * seg + i) for a in range(n) for i in range(seg)], RING, True)
for i in range(360):
    c, s = math.cos(math.radians(i)), math.sin(math.radians(i)); L_ = 13.0 if i % 10 == 0 else 9.0 if i % 5 == 0 else 6.0; a, b, w = RI + 5, RI + 5 + L_, 0.75
    for sd in (1,): k.add([(a * c - w * s, a * s + w * c, sd * (TW + 0.12)), (b * c - w * s, b * s + w * c, sd * (TW + 0.12)), (b * c + w * s, b * s - w * c, sd * (TW + 0.12)), (a * c + w * s, a * s - w * c, sd * (TW + 0.12))], [(0, 1, 2, 3)], TICK)
for i in range(0, 360, 15):
    c, s = math.cos(math.radians(i + 7.5)), math.sin(math.radians(i + 7.5)); k.T = Matrix.Translation((c * (RO - 7), s * (RO - 7), TW)); k.lathe([(0, 4.2), (1.8, 4.2), (2.6, 3.4), (2.6, 1.9), (1.4, 1.7)], BOLT, seg=24)
k.T = Matrix.Identity(4)
for sg in (1, -1):                                                 # the two bearings, on the axis (the ring's own y)
    k.T = Matrix.Rotation(-math.pi / 2 * sg, 4, 'X'); k.lathe([(R - 4, 46), (R + 6, 46), (R + 9, 43), (R + 9, 27), (R + 14, 24), (RI + 2, 24)], BOLT, seg=64, cap=False); k.lathe([(RI - 6, 30), (RO + 14, 30), (RO + 18, 26), (RO + 18, 9)], RING, seg=48)
ring = k.obj("meridian_ring", MATS); RN = E1; ring.rotation_mode = 'QUATERNION'; ring.rotation_quaternion = Matrix((AX.cross(RN), AX, RN)).transposed().to_quaternion()

# ── the room behind: a tall window at dusk, its reveal and sill, a bookcase; far out of focus, so only large, real forms ──
k = Kit(); YW = 4300.0; X0, X1, Z0, Z1, S1, S2, S3 = 1330.0, 2690.0, -420.0, 2300.0, 0, 1, 2; WALL, WOOD, FRAME, SKY, TOWER, LITW, BRASS = range(7); BK = 10
RM = {WALL: metal("wall_plaster", "#2b2d2d", 0.8, "#1d2021", scale=3.0, met=0.0), WOOD: metal("oak", "#2e2119", 0.5, "#1a130f", scale=9.0, met=0.0), FRAME: plain("window_frame", "#23282b", 0.45), SKY: emit("dusk", "#5a6b78", 0.16), TOWER: emit("houses", "#1a2530", 0.12), LITW: emit("house_windows", "#d09a68", 0.22), BRASS: plain("lamp_shade", "#4d4030", 0.45, 0.8)}
for i, c in enumerate(("#3c2520", "#22302f", "#2d2a35".replace("35", "2c"), "#4a3b28", "#1f2830", "#52493a", "#331d1b")): RM[BK + i] = plain("book_%d" % i, c, 0.6)
k.box(-3500, X0, YW, YW + 300, -1500, 3200, WALL); k.box(X1, 5000, YW, YW + 300, -1500, 3200, WALL); k.box(X0 - 1, X1 + 1, YW, YW + 300, -1500, Z0, WALL)
k.box(X0 - 70, X1 + 70, YW - 90, YW + 200, Z0 - 45, Z0, FRAME, c=6)                                                        # sill
for a, b in ((X0 - 90, X0), (X1, X1 + 90)): k.box(a, b, YW - 35, YW, Z0, Z1, FRAME, c=8)                                    # architraves
for i in range(5): x = X0 + (X1 - X0) * i / 4; w = 34 if i in (0, 2, 4) else 15; k.box(x - w, x + w, YW + 130, YW + 185, Z0, Z1, FRAME, c=8)
for j in range(8): z = Z0 + 420 * j; w = 30 if j in (0, 4) else 13; k.box(X0, X1, YW + 135, YW + 180, z - w, z + w, FRAME, c=6)
k.add([(-1000, YW + 4000, -3000), (9000, YW + 4000, -3000), (9000, YW + 4000, 9000), (-1000, YW + 4000, 9000)], [(0, 1, 2, 3)], SKY)
rb = random.Random(5); x = 1500.0
while x < 6500:
    w = rb.uniform(380, 800); h = rb.uniform(500, 1500); k.box(x, x + w, YW + 3300, YW + 3500, -3000, h, TOWER, c=2)
    for zz in range(int(-600), int(h - 160), 190):
        for xx in range(int(x + 70), int(x + w - 90), 130):
            if rb.random() < 0.16: k.add([(xx, YW + 3295, zz), (xx + 52, YW + 3295, zz), (xx + 52, YW + 3295, zz + 90), (xx, YW + 3295, zz + 90)], [(0, 1, 2, 3)], LITW)
    x += w + rb.uniform(-20, 120)
bx0, bx1, by = -1200.0, X0 - 180, YW - 330                                                                                  # bookcase, left of the window
for x in np.arange(bx1, bx0, -620.0): k.box(x - 22, x + 22, by, YW, -1500, 2300, WOOD, c=4)
for z in np.arange(-1100, 2300, 340.0):
    k.box(bx0, bx1, by + 6, YW, z - 15, z + 15, WOOD, c=3); x = bx0 + 30
    while x < bx1 - 40:
        w = rb.uniform(24, 62); h = rb.uniform(200, 285); d = rb.uniform(20, 70)
        if rb.random() < 0.9: k.box(x, x + w - 2, by + d, YW - 20, z + 15, z + 15 + h, BK + rb.randrange(7), c=3)
        x += w
room = k.obj("room", RM)

# ── camera ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.05; cam.clip_end = 60
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = LENS; cam.dof.aperture_fstop = 5.6
AIM = RT * (-OX * HW) + UP * (-OY * HW)
FOCUS = (D * 0.93 + RT * 0.28 + UP * 0.15).normalized() * (R + 6)    # the skin of the globe near the Gulf
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; loc = D * (DIST - 30 * (0.5 - 0.5 * math.cos(ph))) + RT * (26 * math.sin(ph + 0.5)) + UP * (9 * math.cos(ph)); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1))) * MM

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM; o.visible_camera = False
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def at(r, u, d): return RT * r + UP * u + D * d
area("key", (1.0, 0.79, 0.56), 45.0, 110, at(-1050, 3200, 700), at(330, -30, 480), spread=18)
area("fill", (0.60, 0.78, 1.0), 26.0, 1100, at(1900, 500, 700), at(100, 0, 300), sy=1500)
area("top", (0.72, 0.84, 1.0), 14.0, 1600, at(300, 1900, 900), at(0, 0, 0), sy=700)
area("rim", (0.62, 0.79, 1.0), 22.0, 500, at(1500, 700, -1300), at(500, 200, 0), sy=1500)
area("dusk", (0.55, 0.74, 1.0), 26.0, 1300, (2010, 4400, 900), (900, 2500, -200), sy=2500)
area("shelf", (1.0, 0.74, 0.46), 7.0, 700, (500, 3400, 2500), (700, 4000, 700), sy=120, spread=110)
area("low", (1.0, 0.86, 0.70), 5.0, 900, at(-1500, -900, 1500), at(-200, -200, 500), sy=600)
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.012, 0.014, 1.0)

if A.loop_only:
    print("camera 301-1:", (cam_at(301)[0] - cam_at(1)[0]).length, "face 301-1:", face_at(301) - face_at(1), "lamps:", max(abs(lamp_at(i, 301) - lamp_at(i, 1)) for i in range(6)))
    print("fastest turn, mm a frame:", max(abs(face_at(f + 1) - face_at(f)) for f in range(1, 301)) * math.pi / 180 * R, "axis off vertical:", math.degrees(AX.angle(Vector((0, 0, 1)))), "land faces", len(land.data.polygons)); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; cam.dof.keyframe_insert("focus_distance", frame=f); co.keyframe_insert("rotation_euler", frame=f); co.keyframe_insert("location", frame=f)
    spin.rotation_euler = (0, 0, -math.radians(face_at(f))); spin.keyframe_insert("rotation_euler", index=2, frame=f)
    for i in range(6): v = MATS[LAMP0 + i].node_tree.nodes["power"].outputs[0]; v.default_value = LAMP_LOW + (LAMP_HIGH - LAMP_LOW) * lamp_at(i, f); v.keyframe_insert("default_value", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 5.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.10; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 3; cy.transmission_bounces = 0; cy.transparent_max_bounces = 2
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.35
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
