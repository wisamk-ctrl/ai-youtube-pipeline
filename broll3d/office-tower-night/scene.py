"""office-tower-night, Blender Cycles: part of one glass office tower at dusk, its floors going dark bank by bank.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything that moves is a pure function of the frame number:
  - the camera, a closed ellipse, ph = 2*pi*(f-1)/300 (the towers mirrored in the glass slide with it);
  - the ceiling lights, one bank at a time (OFF_AT / ON_AT below); two rooms stay lit; no light ever reaches 0;
  - the vertical blind in the last lit room, swaying in the draught of the open vent, SWAYS whole cycles a loop;
  - the red warning light on a neighbouring roof, RED_CYCLES slow swells a loop.
Gold appears once: the brass floor lamp in the last lit room.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: check the moving parts at frames 1 and 301 and stop.

Units are metres, at real size. The glass stands in the plane y = 0, rooms behind it (y > 0), x runs along the front, the
building's corner is at x = 9. z = 0 is the middle of the picture. The city is invented. No texture files, logos, letters or people.
"""
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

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
ap.add_argument("--border", default="", help="x0,x1,y0,y1 as fractions, y from the bottom: render only this part")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
SWAYS, RED_CYCLES, GROUND = 3, 3, -78.0
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── materials ────────────────────────────────────────────────────────────────
HAZE = [v * 0.80 for v in lin("#50605f")[:3]] + [1]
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
def geo(N): return N.new("ShaderNodeNewGeometry")
def ocoord(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def scaled(N, L, P, s):
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = s; L.new(P, mp.inputs[0]); return mp.outputs[0]
def sep(N, L, v): s = N.new("ShaderNodeSeparateXYZ"); L.new(v, s.inputs[0]); return s.outputs
def haze(m, reach):
    """Evening air: seen from the lens, a surface fades toward the horizon's colour with distance. Cheap, and free of noise."""
    N, L = m.node_tree.nodes, m.node_tree.links; out = N["Material Output"]; b = N["Principled BSDF"]
    lp = N.new("ShaderNodeLightPath"); f = mth(N, L, 'SUBTRACT', 1.0, mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', lp.outputs["Ray Length"], -1.0 / reach)))
    f = mth(N, L, 'MULTIPLY', f, lp.outputs["Is Camera Ray"]); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = HAZE; e.inputs[1].default_value = 1.0
    mx = N.new("ShaderNodeMixShader"); L.new(f, mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0]); return m
def paint_mat(name, col, rough=0.42, dirt="#3b3630", streak=0.55, rust=0.0, own=False, peel=0.0002):
    """Weathered enamel on steel: a slight orange peel, rain streaks down upright faces, dust above, rust at chips."""
    m, N, L, b = new_mat(name); G = geo(N); P = ocoord(N) if own else G.outputs["Position"]; up = sep(N, L, G.outputs["Normal"])[2]
    s = noise(N, L, scaled(N, L, P, (1, 1, 0.03)), 42.0, 4.0, 0.62); big = noise(N, L, P, 2.6, 4.0, 0.6); fine = noise(N, L, P, 70.0, 3.0, 0.65)
    side = rng(N, L, mth(N, L, 'ABSOLUTE', up), 0.25, 0.7, 1.0, 0.0)
    f = mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', rng(N, L, s, 0.44, 0.62, 0.0, streak), side), rng(N, L, big, 0.35, 0.6, 0.35, 1.0))
    c = mix(N, L, rng(N, L, big, 0.3, 0.7, 0.0, 0.45), lin(col), [v * 0.70 for v in lin(col)[:3]] + [1]); c = mix(N, L, f, c, lin(dirt))
    c = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, up, 0.4, 0.9, 0.0, 0.6), rng(N, L, fine, 0.35, 0.65, 0.4, 1.0)), c, lin("#6d675c"))
    if rust:
        ch = mth(N, L, 'MULTIPLY', rng(N, L, noise(N, L, P, 24.0, 5.0, 0.72), 0.635, 0.655, 0.0, 1.0), rust); c = mix(N, L, ch, c, lin("#4a2a18")); L.new(mth(N, L, 'ADD', rng(N, L, big, 0.3, 0.7, rough - 0.08, rough + 0.12), mth(N, L, 'MULTIPLY', ch, 0.4)), b.inputs["Roughness"])
    else: L.new(rng(N, L, big, 0.3, 0.7, rough - 0.08, rough + 0.12), b.inputs["Roughness"])
    L.new(c, b.inputs["Base Color"]); bump(N, L, b, fine, peel, 0.5); return m
def metal(name, col, rough, var=0.10, scale=60.0, tarnish="#4c4a46", tk=0.5, stretch=(1, 1, 1), bmp=0.00015, met=1.0):
    m, N, L, b = new_mat(name); P = ocoord(N); b.inputs["Metallic"].default_value = met
    g = noise(N, L, scaled(N, L, P, stretch), scale, 4.0, 0.62); big = noise(N, L, P, 17.0, 4.0, 0.62)
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - var, rough + var), rng(N, L, big, 0.45, 0.72, 0.0, 0.16)), b.inputs["Roughness"])
    L.new(mix(N, L, rng(N, L, big, 0.42, 0.70, 0.0, tk), lin(col), lin(tarnish)), b.inputs["Base Color"]); bump(N, L, b, g, bmp, 0.6); return m
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
# ── a small mesh kit ─────────────────────────────────────────────────────────
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm = [], [], [], []; s.T = Matrix.Identity(4)
    def add(s, verts, faces, mat, smooth=False):
        n = len(s.v); T = s.T; s.v += [tuple(T @ Vector(p)) for p in verts]
        for i, f in enumerate(faces): s.f.append(tuple(k + n for k in f)); s.m.append(mat[i] if isinstance(mat, list) else mat); s.sm.append(smooth)
    def at(s, x=0, y=0, z=0, rz=0.0, rx=0.0, ry=0.0): s.T = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, 'Z') @ Matrix.Rotation(rx, 4, 'X') @ Matrix.Rotation(ry, 4, 'Y'); return s
    def along(s, p, d, roll=0.0): """Local z along d, origin at p."""; s.T = Matrix.Translation(p) @ Vector(d).to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Rotation(roll, 4, 'Z'); return s
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.003):
        lo, hi = (x0, y0, z0), (x1, y1, z1); vs, idx = [], {}
        for i in range(8):
            sg = [(i >> a) & 1 for a in range(3)]
            for ax in range(3): idx[i, ax] = len(vs); vs.append([(hi[a] if sg[a] else lo[a]) + (0 if a == ax else (-c if sg[a] else c)) for a in range(3)])
        fs = []
        for ax in range(3):
            a, b = [q for q in range(3) if q != ax]
            for sd in (0, 1): q = [sd << ax, (sd << ax) | (1 << a), (sd << ax) | (1 << a) | (1 << b), (sd << ax) | (1 << b)]; fs.append([idx[k, ax] for k in q])
            for sa in (0, 1):
                for sb in (0, 1): k = (sa << a) | (sb << b); k2 = k | (1 << ax); fs.append([idx[k, a], idx[k2, a], idx[k2, b], idx[k, b]])
        for i in range(8): fs.append([idx[i, 0], idx[i, 1], idx[i, 2]])
        s.add(vs, fs, mat)
    def lathe(s, prof, mat, seg=48, smooth=True, cap=True):
        """Turned part about z: prof = [(z, r)]."""
        vs = [(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z) for z, r in prof for k in range(seg)]; fs = []
        for i in range(len(prof) - 1): fs += [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for k in range(seg)]
        s.add(vs, fs, mat, smooth)
        if cap: s.add(vs[-seg:], [tuple(range(seg))], mat); s.add(vs[:seg], [tuple(range(seg))], mat)
    def disc(s, r, z0, z1, mat, seg=0, c=0.003): s.lathe([(z0, r - c), (z0 + c, r), (z1 - c, r), (z1, r - c)], mat, 180 if r > 0.15 else 72, smooth=False)
    def hexa(s, x, y, z, mat, r=0.012, h=0.010, rot=0.0, washer=True, stud=0.006):
        T = s.T; s.T = T @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(rot, 4, 'Z')
        if washer: s.lathe([(0, r * 1.45), (0.0018, r * 1.45), (0.0022, r * 1.35)], mat, 20, smooth=False)
        s.lathe([(0.002, r), (h * 0.85, r), (h, r * 0.86)], mat, 6, smooth=False)
        if stud: s.lathe([(h, r * 0.52), (h + stud, r * 0.52), (h + stud + 0.0015, r * 0.40)], mat, 14, smooth=False)
        s.T = T
    def tube(s, pts, r, mat, seg=20, cr=True, step=0.03, strands=0, lay=0.0):
        """A round bar through the points; strands > 0 gives a stranded cable, one turn every lay metres."""
        P = [Vector(p) for p in pts]; C = P
        if cr:
            P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
            for i in range(1, len(P) - 2):
                a, b, c, d = P[i - 1:i + 3]; n = max(3, int((c - b).length / step))
                for k in range(n): t = k / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
            C.append(P[-2])
        vs, fs, nr, run = [], [], None, 0.0
        for i, p in enumerate(C):
            if i: run += (p - C[i - 1]).length
            t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr)
            for k in range(seg):
                a = 2 * math.pi * k / seg; q = r if not strands else r * (0.80 + 0.20 * abs(math.sin(strands * a / 2)) ** 0.75); a += (2 * math.pi * run / lay if lay else 0.0); vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * q)
        for i in range(len(C) - 1):
            for k in range(seg): a, b = i * seg + k, i * seg + (k + 1) % seg; fs.append((a, b, b + seg, a + seg))
        s.add(vs, fs, mat, smooth=True); s.add(vs[:seg], [tuple(range(seg))], mat); s.add(vs[-seg:], [tuple(range(seg))], mat)
    def bar(s, p, q, w, mat): s.tube([p, q], w * 0.707, mat, seg=4, cr=False)
    def obj(s, name, loc=(0, 0, 0)):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); used = sorted(set(s.m))
        for u in used: me.materials.append(MATS[u])
        me.polygons.foreach_set("material_index", [used.index(q) for q in s.m]); me.polygons.foreach_set("use_smooth", s.sm)
        me.update(); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.location = loc; return o

    def loft(s, prof, z0, z1, mat, c=0.004, smooth=False):
        """An upright prism with the outline prof [(x, y)], its two ends chamfered by c."""
        n = len(prof); cx = sum(p[0] for p in prof) / n; cy = sum(p[1] for p in prof) / n
        ring = lambda z, q: [(x + (cx - x) * q, y + (cy - y) * q, z) for x, y in prof]; k = c / max(1e-6, max(abs(p[0] - cx) for p in prof))
def facade():
    """City fronts from the building's own grid (uv in metres, one offset per building): piers, floors, glass, a few lit rooms."""
    m, N, L, b = new_mat("facade"); uv = N.new("ShaderNodeUVMap").outputs[0]; s = sep(N, L, uv); at = N.new("ShaderNodeVertexColor"); at.layer_name = "kind"; k = list(sep(N, L, at.outputs[0])) + [1.0]
    bay = rng(N, L, k[0], 0.0, 1.0, 3.2, 7.5); u = mth(N, L, 'DIVIDE', s[0], bay); v = mth(N, L, 'DIVIDE', s[1], 3.7); fu, fv = mth(N, L, 'FRACT', u), mth(N, L, 'FRACT', v)
    pier = rng(N, L, k[0], 0, 1, 0.34, 0.14); gu = mth(N, L, 'GREATER_THAN', fu, pier); gv = mth(N, L, 'GREATER_THAN', fv, rng(N, L, k[1], 0, 1, 0.42, 0.20)); g = mth(N, L, 'MULTIPLY', gu, gv)
    c = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'FLOOR', u), c.inputs[0]); L.new(mth(N, L, 'FLOOR', v), c.inputs[1]); w = N.new("ShaderNodeTexWhiteNoise"); w.noise_dimensions = '2D'; L.new(c.outputs[0], w.inputs["Vector"])
    c2 = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', u, 3.0)), c2.inputs[0]); L.new(mth(N, L, 'FLOOR', v), c2.inputs[1]); w2 = N.new("ShaderNodeTexWhiteNoise"); w2.noise_dimensions = '2D'; L.new(c2.outputs[0], w2.inputs["Vector"])
    on = mth(N, L, 'MULTIPLY', mth(N, L, 'GREATER_THAN', w2.outputs[0], mth(N, L, 'SUBTRACT', 1.0, k[2])), mth(N, L, 'GREATER_THAN', w.outputs[0], 0.35)); on = mth(N, L, 'MULTIPLY', on, g); on = mth(N, L, 'MULTIPLY', on, mth(N, L, 'MULTIPLY', rng(N, L, fv, 0.25, 0.95, 0.30, 1.35), rng(N, L, mth(N, L, 'ABSOLUTE', mth(N, L, 'SUBTRACT', fu, 0.67)), 0.015, 0.03, 0.25, 1.0)))      # brighter toward the ceiling, a bar down the middle
    wall = mix(N, L, k[1], lin("#6b706f"), lin("#353d42")); L.new(mix(N, L, g, wall, mix(N, L, w.outputs[0], lin("#0a0e11"), lin("#1c2429"))), b.inputs["Base Color"])
    L.new(rng(N, L, g, 0, 1, 0.85, 0.12), b.inputs["Roughness"]); L.new(mix(N, L, w.outputs[0], (*[1.0, 0.52, 0.20], 1), (*[1.0, 0.66, 0.36], 1)) if False else mix(N, L, w.outputs[0], [1.0, 0.50, 0.19, 1], [1.0, 0.66, 0.38, 1]), b.inputs["Emission Color"])
    es = mth(N, L, 'MULTIPLY', on, rng(N, L, w.outputs[0], 0.35, 1.0, 0.20, 0.95)); nx = sep(N, L, geo(N).outputs["Normal"])[0]
    side = rng(N, L, nx, 0.0, -0.7, 0.0, 1.0); body = mix(N, L, side, [0.018, 0.030, 0.037, 1], [0.075, 0.076, 0.070, 1])      # the last of the light from the left: each block shows a paler side and a dark one
    body = mix(N, L, g, body, mix(N, L, w.outputs[0], [0.006, 0.010, 0.013, 1], [0.030, 0.040, 0.043, 1])); body = mix(N, L, 1.0, [0, 0, 0, 1], body)
    lamp_ = N.new("ShaderNodeVectorMath"); lamp_.operation = 'SCALE'; L.new(b.inputs["Emission Color"].links[0].from_socket, lamp_.inputs[0]); L.new(es, lamp_.inputs["Scale"]); ad = N.new("ShaderNodeVectorMath"); ad.operation = 'ADD'; L.new(lamp_.outputs[0], ad.inputs[0]); L.new(body, ad.inputs[1])
    L.new(ad.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0; return m
AIR = 2700.0
def fabric(name, col, glow=0.35):
    """Blind cloth: some of the room's light comes through it, soft upright folds."""
    m, N, L, b = new_mat(name); P = geo(N).outputs["Position"]; big = noise(N, L, scaled(N, L, P, (1, 1, 0.25)), 1.7, 3.0, 0.5)
    c = mix(N, L, rng(N, L, big, 0.3, 0.7, 0.0, 1.0), [v * 0.84 for v in lin(col)[:3]] + [1], lin(col)); L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.9; b.inputs["Specular IOR Level"].default_value = 0.1
    t = N.new("ShaderNodeBsdfTranslucent"); L.new(c, t.inputs[0]); mx = N.new("ShaderNodeMixShader"); mx.inputs[0].default_value = glow; L.new(b.outputs[0], mx.inputs[1]); L.new(t.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
def glass(name, tint, ior):
    """One sheet that lets light straight through and mirrors by angle: clear, no refraction, no noise. Faint film of dust near the edges."""
    m, N, L, b = new_mat(name); N.remove(b); P = geo(N).outputs["Position"]
    t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = tint; g = N.new("ShaderNodeBsdfGlossy"); g.inputs[0].default_value = (0.80, 0.97, 0.94, 1); g.inputs["Roughness"].default_value = 0.0
    G = geo(N); dt = N.new("ShaderNodeVectorMath"); dt.operation = 'DOT_PRODUCT'; L.new(G.outputs["Normal"], dt.inputs[0]); L.new(G.outputs["Incoming"], dt.inputs[1]); f0 = ((ior - 1) / (ior + 1)) ** 2      # Schlick by hand: the Fresnel node mirrors everything from behind
    fr = mth(N, L, 'ADD', f0, mth(N, L, 'MULTIPLY', 1 - f0, mth(N, L, 'POWER', mth(N, L, 'SUBTRACT', 1.0, mth(N, L, 'ABSOLUTE', dt.outputs["Value"])), 5.0))); mx = N.new("ShaderNodeMixShader"); L.new(fr, mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(g.outputs[0], mx.inputs[2])
    d = N.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = lin("#8f8d86"); st = noise(N, L, scaled(N, L, P, (1, 1, 0.12)), 5.0, 4.0, 0.6); big = noise(N, L, P, 0.8, 3.0, 0.6)
    m2 = N.new("ShaderNodeMixShader"); L.new(mth(N, L, 'MULTIPLY', rng(N, L, st, 0.40, 0.75, 0.0, 0.07), rng(N, L, big, 0.35, 0.65, 0.2, 1.0)), m2.inputs[0]); L.new(mx.outputs[0], m2.inputs[1]); L.new(d.outputs[0], m2.inputs[2]); L.new(m2.outputs[0], N["Material Output"].inputs[0]); return m
def ceiling():
    m, N, L, b = new_mat("ceiling"); s = sep(N, L, geo(N).outputs["Position"]); g = None
    for a in (s[0], s[1]): f = mth(N, L, 'FRACT', mth(N, L, 'DIVIDE', a, 0.6)); e = mth(N, L, 'LESS_THAN', f, 0.05); g = e if g is None else mth(N, L, 'MAXIMUM', g, e)
    L.new(mix(N, L, mth(N, L, 'MULTIPLY', g, 0.35), lin("#c9c6bd"), lin("#77756f")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.9; b.inputs["Specular IOR Level"].default_value = 0.1; return m
def wood(name, a, c, rough=0.4, axis=(6, 6, 0.5)):
    m, N, L, b = new_mat(name); P = ocoord(N); n = noise(N, L, scaled(N, L, P, axis), 3.0, 5.0, 0.6); L.new(mix(N, L, rng(N, L, n, 0.32, 0.68, 0, 1), lin(a), lin(c)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; return m
def mottled(name, a, c, sc_=2.0, rough=0.9):
    m, N, L, b = new_mat(name); n = noise(N, L, geo(N).outputs["Position"], sc_, 5.0, 0.6); L.new(mix(N, L, rng(N, L, n, 0.32, 0.68, 0, 1), lin(a), lin(c)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = rough; b.inputs["Specular IOR Level"].default_value = 0.25; return m
def leafy():
    m, N, L, b = new_mat("leaves"); L.new(mix(N, L, noise(N, L, geo(N).outputs["Position"], 9.0), lin("#1f3a1c"), lin("#5a7a3a")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.45; return m
def books():
    m, N, L, b = new_mat("binders"); s = sep(N, L, ocoord(N)); c = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', s[0], 0.075)), c.inputs[0]); L.new(mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', s[2], 0.36)), c.inputs[1])
    w = N.new("ShaderNodeTexWhiteNoise"); w.noise_dimensions = '2D'; L.new(c.outputs[0], w.inputs["Vector"]); r = N.new("ShaderNodeValToRGB"); L.new(w.outputs[0], r.inputs[0]); r.color_ramp.interpolation = 'CONSTANT'
    cols = ["#2b2f31", "#7d7566", "#39505a", "#5b2f24", "#9a9384", "#33402f", "#6c4f2e"]
    while len(r.color_ramp.elements) < len(cols): r.color_ramp.elements.new(0.5)
    for i, e in enumerate(r.color_ramp.elements): e.position = i / len(cols); e.color = lin(cols[i])
    L.new(r.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.6; return m
def brass():
    m, N, L, b = new_mat("brass"); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0; n = noise(N, L, P, 5.0, 3.0, 0.5); L.new(mix(N, L, rng(N, L, n, 0.35, 0.7, 0, 0.12), lin("#cba33c"), lin("#957428")), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.27; return m
def emit(name, col, base="#d8d4c8"):
    """A lamp's front: a plain diffuser when dark. Its strength is keyed, so it never counts as a light for sampling."""
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(base); b.inputs["Roughness"].default_value = 0.6; b.inputs["Emission Color"].default_value = (*col, 1); m.cycles.emission_sampling = 'NONE'; return m, b.inputs["Emission Strength"]
MATS = dict(ALU=paint_mat("anodised_bars", "#8d9496", 0.34, dirt="#23221f", streak=0.45), SPAN=paint_mat("spandrel_panels", "#62717a", 0.30, dirt="#20211f", streak=0.42), GASK=plain("gasket", "#0b0c0d", 0.7), SLAB=plain("slab", "#55534e", 0.9), GLASS=glass("panes", (0.84, 0.90, 0.89, 1), 2.05), GLASSI=glass("inner_glass", (0.88, 0.92, 0.91, 1), 1.4),
    CEIL=ceiling(), CARPET=mottled("carpet", "#3c4245", "#53585a", 1.2), CARPETW=mottled("carpet_warm", "#57483a", "#6d5b49", 1.4), WALL=mottled("wall_paint", "#b9b2a3", "#c6bfb0", 0.7), WALLG=mottled("wall_green", "#2c473c", "#385648", 0.7), WALN=wood("walnut", "#3a2213", "#6b4427"), OAK=wood("oak", "#8a6a45", "#a98558", 0.45, (0.8, 9, 9)), DESK=wood("desk_top", "#a99f8e", "#bdb4a3", 0.45, (0.8, 8, 8)),
    CONC=mottled("concrete", "#6e6b65", "#87837b", 2.2), DARK=plain("dark_plastic", "#17191a", 0.45), STEEL=plain("grey_steel", "#6f7374", 0.35, 0.8), CLOTH=mottled("chair_cloth", "#2f3a3e", "#435056", 14.0), CLOTHW=mottled("sofa_cloth", "#6a4a2e", "#7d5a3a", 6.0), FELT=mottled("felt_screens", "#66746c", "#7c8a80", 9.0), SCREEN=plain("screen_off", "#07090a", 0.18), WHITE=plain("whiteboard", "#c9cac5", 0.22), PEN1=plain("pen_blue", "#2c4a63", 0.6), PEN2=plain("pen_red", "#8a3527", 0.6), PAPER=plain("paper", "#cfcabd", 0.8), CARD=mottled("cardboard", "#8a6540", "#9d7750", 5.0), POT=mottled("clay_pot", "#5d574e", "#746d62", 6.0), SOIL=plain("soil", "#1a1410", 1.0), LEAF=leafy(), BOOKS=books(),
    ROLL=fabric("roller_cloth", "#a9a394", 0.40), VERT=fabric("vertical_blind", "#c2b69e", 0.42), BRASS=brass(), SHADEIN=plain("shade_inside", "#e2d9c4", 0.6), STONE=haze(mottled("stone_piers", "#8b8c88", "#9d9d97", 0.3), AIR), STONE2=haze(mottled("metal_piers", "#4e585d", "#5a656a", 0.3), AIR), ART1=mottled("canvas_a", "#7a4a2c", "#c3a878", 2.6), ART2=mottled("canvas_b", "#2d4a50", "#a9b0a2", 2.2), FACADE=haze(facade(), AIR), ROOF=haze(plain("roofs", "#1d2225", 0.9, spec=0.2), AIR), STREET=haze(plain("streets", "#12171a", 0.95, spec=0.1), AIR))

R = random.Random(12)
def inst(me_ob, x, y, z, rz=0.0, s=1.0):
    o = bpy.data.objects.new(me_ob.name + "_i", me_ob.data); sc.collection.objects.link(o); o.location = (x, y, z); o.rotation_euler[2] = rz; o.scale = (s,) * 3; return o
def proto(k, name): o = k.obj(name); sc.collection.objects.unlink(o); return o

# ── the tower's own grid ─────────────────────────────────────────────────────
BAY, FH, CLR, XC, DEEP = 1.5, 3.9, 2.85, 9.0, 8.6                  # bay, floor to floor, clear height, the corner, depth to the core
FZ = [-7.75 + FH * i for i in range(-1, 5)]; NBAY = 19               # finished floor levels; FZ[1] is the lowest one in the picture
bx = lambda b: XC - BAY * b                                         # bays are counted from the corner to the left
k = Kit()
for z in FZ:                                                       # slabs, ceilings, spandrels, bars, for the front and for the side at the corner
    k.box(bx(NBAY), XC - 0.12, 0.10, DEEP + 0.4, z - 0.40, z - 0.004, "SLAB", 0.004)
    for b in range(NBAY):
        x0, x1 = bx(b + 1), bx(b); zc = z + CLR
        k.box(x0 + 0.036, x1 - 0.036, -0.020, 0.03, zc + 0.09, zc + 0.555, "SPAN", 0.010); k.box(x0 + 0.036, x1 - 0.036, -0.020, 0.03, zc + 0.575, z + FH - 0.055, "SPAN", 0.010)      # two pressed panels with a joint
        k.box(x0, x1, 0.012, 0.10, zc + 0.03, z + FH, "GASK", 0.002)
    k.box(bx(NBAY), XC + 0.03, -0.075, 0.07, z - 0.050, z + 0.030, "ALU", 0.006); k.box(bx(NBAY), XC + 0.03, -0.075, 0.07, z + CLR + 0.005, z + CLR + 0.080, "ALU", 0.006)
    k.box(bx(NBAY), XC + 0.36, -0.36, -0.03, z + CLR + 0.100, z + CLR + 0.135, "ALU", 0.008)                                                          # a shallow sun blade over the glass
    for b in range(0, NBAY + 1, 1): k.box(bx(b) - 0.012, bx(b) + 0.012, -0.34, -0.02, z + CLR + 0.045, z + CLR + 0.102, "ALU", 0.003)
    for j in range(6):
        y0, y1 = BAY * j, BAY * (j + 1); k.box(XC - 0.03, XC + 0.02, y0 + 0.036, y1 - 0.036, z + CLR + 0.09, z + FH - 0.055, "SPAN", 0.01)
    k.box(XC - 0.07, XC + 0.075, 0, 9.0, z - 0.050, z + 0.030, "ALU", 0.006); k.box(XC - 0.07, XC + 0.075, 0, 9.0, z + CLR + 0.005, z + CLR + 0.080, "ALU", 0.006); k.box(XC + 0.03, XC + 0.36, -0.36, 9.0, z + CLR + 0.100, z + CLR + 0.135, "ALU", 0.008)
zb, zt = FZ[0], FZ[-1] + FH
for b in range(1, NBAY + 1):
    x = bx(b); k.box(x - 0.032, x + 0.032, -0.155, 0.09, zb, zt, "ALU", 0.006); k.box(x - 0.044, x + 0.044, -0.030, -0.006, zb, zt, "GASK", 0.002)
for j in range(1, 7): k.box(XC - 0.09, XC + 0.155, BAY * j - 0.032, BAY * j + 0.032, zb, zt, "ALU", 0.006)
k.box(XC - 0.11, XC + 0.12, -0.12, 0.11, zb, zt, "ALU", 0.012); k.obj("curtain_wall")
k = Kit()
for z in FZ: k.box(bx(NBAY), XC - 0.10, 0.10, DEEP + 0.4, z + CLR, z + CLR + 0.03, "CEIL", 0.001)
k.obj("ceilings")

# panes: each its own sheet, a hair out of true and slightly pillowed, so each mirrors its own piece of dusk
VENT = (3, 9)                                                       # floor 3 of FZ, bay 9: the open vent in the last lit room
gk = Kit(); vk = Kit(); TR = 2.12
def pane(kit, x0, x1, z0, z1, side=False, tilt=0.0022):
    nx, nz = 6, 8; tx, tz, bow = R.gauss(0, tilt), R.gauss(0, tilt), R.gauss(0.0016, 0.0010); vs = []
    for j in range(nz + 1):
        for i in range(nx + 1):
            u, w = i / nx, j / nz; y = 0.012 + tx * (u - 0.5) * (x1 - x0) + tz * (w - 0.5) * (z1 - z0) - bow * 16 * u * (1 - u) * w * (1 - w); X = x0 + (x1 - x0) * u; vs.append((XC - y, X, z0 + (z1 - z0) * w) if side else (X, y, z0 + (z1 - z0) * w))
    kit.add(vs, [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(nz) for i in range(nx)], "GLASS", True)
fr = Kit()
for fi, z in enumerate(FZ):
    for b in range(NBAY):
        x0, x1 = bx(b + 1) + 0.03, bx(b) - 0.03; vent = (b % 3 == 0)
        if vent:                                                    # every third bay has a top-hung vent above a transom
            pane(gk, x0, x1, z + 0.03, z + TR - 0.03); fr.box(x0, x1, -0.06, 0.06, z + TR - 0.032, z + TR + 0.032, "ALU", 0.005)
            op = (fi, b) == VENT; T = fr.T; a = math.radians(-17 if op else 0); h = CLR - TR - 0.05
            fr.T = Matrix.Translation((0, -0.035, z + CLR - 0.005)) @ Matrix.Rotation(a, 4, 'X')
            for q in ((x0 + 0.004, x1 - 0.004, -0.045, 0.0), (x0 + 0.004, x1 - 0.004, -h, -h + 0.045)): fr.box(q[0], q[1], -0.022, 0.022, q[2], q[3], "ALU", 0.004)
            for q in ((x0 + 0.004, x0 + 0.045), (x1 - 0.045, x1 - 0.004)): fr.box(q[0], q[1], -0.022, 0.022, -h, 0, "ALU", 0.004)
            vk.T = fr.T @ Matrix.Translation((0, 0, 0)); pane(vk, x0 + 0.04, x1 - 0.04, -h + 0.04, -0.04); fr.T = T
        else: pane(gk, x0, x1, z + 0.03, z + CLR + 0.01)
    for j in range(6): pane(gk, BAY * j + 0.03, BAY * (j + 1) - 0.03, z + 0.03, z + CLR + 0.01, side=True)
gk.obj("panes"); vk.obj("vent_panes"); fr.obj("vents")

# ── furniture, each built once ───────────────────────────────────────────────
def chair():
    k = Kit()
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3; k.tube([(0.03 * math.cos(a), 0.03 * math.sin(a), 0.105), (0.30 * math.cos(a), 0.30 * math.sin(a), 0.07)], 0.018, "DARK", 6, cr=False); k.at(0.30 * math.cos(a), 0.30 * math.sin(a), 0.03); k.lathe([(-0.03, 0.02), (0.0, 0.03), (0.03, 0.02)], "DARK", 10); k.at()
    k.lathe([(0.08, 0.03), (0.40, 0.022), (0.42, 0.09)], "DARK", 12)
    n = 9; vs = [(0.25 * math.cos(t) * (1 if abs(math.cos(t)) < .9 else .98), 0.24 * math.sin(t), z) for z in (0.43, 0.445, 0.49, 0.505) for t in [2 * math.pi * i / 20 for i in range(20)]]; vs = [(x * (0.93 if j in (0, 3) else 1), y * (0.93 if j in (0, 3) else 1), z) for j in range(4) for x, y, z in vs[j * 20:(j + 1) * 20]]
    k.add(vs, [(j * 20 + i, j * 20 + (i + 1) % 20, (j + 1) * 20 + (i + 1) % 20, (j + 1) * 20 + i) for j in range(3) for i in range(20)] + [tuple(range(60, 80)), tuple(range(20))], "CLOTH", True)
    vs = []; m = 12                                                 # a curved, tapering back, rounded at the top
    for dy in (0.0, 0.035):
        for j in range(m + 1):
            w = j / m; hw = 0.215 * (1 - 0.16 * w) * (1 if w < 0.86 else math.sqrt(max(0.05, 1 - ((w - 0.86) / 0.15) ** 2)))
            for i in range(9): u = i / 4 - 1; vs.append((hw * u, 0.21 + dy + 0.05 * w + 0.05 * math.sin(w * 3) - 0.045 * u * u, 0.56 + 0.56 * w))
    q = (m + 1) * 9; fs = [(s_ * q + j * 9 + i, s_ * q + j * 9 + i + 1, s_ * q + (j + 1) * 9 + i + 1, s_ * q + (j + 1) * 9 + i) for s_ in (0, 1) for j in range(m) for i in range(8)]; rim = [i for i in range(9)] + [j * 9 + 8 for j in range(1, m + 1)] + [m * 9 + i for i in range(7, -1, -1)] + [j * 9 for j in range(m - 1, 0, -1)]
    fs += [(rim[i], rim[(i + 1) % len(rim)], q + rim[(i + 1) % len(rim)], q + rim[i]) for i in range(len(rim))]; k.add(vs, fs, "CLOTH", True); k.tube([(0, 0.05, 0.43), (0, 0.25, 0.45), (0, 0.27, 0.62)], 0.02, "DARK", 8)
    for sx in (-1, 1): k.tube([(sx * 0.20, 0.05, 0.44), (sx * 0.27, 0.05, 0.47), (sx * 0.28, 0.06, 0.64)], 0.014, "DARK", 6); k.box(sx * 0.28 - 0.03, sx * 0.28 + 0.03, -0.09, 0.15, 0.64, 0.665, "DARK", 0.008)
    return proto(k, "chair")
def desk(w=1.6, d=0.8, top="DESK", screen=True):
    """A desk along x; its user sits at -y."""
    k = Kit(); k.box(-w / 2, w / 2, -d / 2, d / 2, 0.715, 0.742, top, 0.004)
    for sx in (-1, 1): k.box(sx * (w / 2 - 0.09) - 0.025, sx * (w / 2 - 0.09) + 0.025, -d / 2 + 0.06, d / 2 - 0.02, 0.66, 0.714, "STEEL", 0.003); k.box(sx * (w / 2 - 0.09) - 0.025, sx * (w / 2 - 0.09) + 0.025, -d / 2 + 0.10, -d / 2 + 0.15, 0, 0.66, "STEEL", 0.003); k.box(sx * (w / 2 - 0.09) - 0.025, sx * (w / 2 - 0.09) + 0.025, d / 2 - 0.10, d / 2 - 0.05, 0, 0.66, "STEEL", 0.003)
    if screen: k.box(-w / 2 + 0.02, w / 2 - 0.02, d / 2 - 0.02, d / 2 + 0.012, 0.60, 1.16, "FELT", 0.008)
    k.box(w / 2 - 0.56, w / 2 - 0.16, -d / 2 + 0.12, d / 2 - 0.12, 0.05, 0.60, "STEEL", 0.006); return k
def monitor(k, x, y, a, z=0.742):
    T = k.T; k.T = T @ Matrix.Translation((x, y, z)) @ Matrix.Rotation(a, 4, 'Z'); k.box(-0.11, 0.11, -0.08, 0.09, 0, 0.012, "DARK", 0.004); k.box(-0.02, 0.02, 0.02, 0.05, 0.01, 0.30, "DARK", 0.004); k.box(-0.30, 0.30, 0.0, 0.028, 0.13, 0.48, "DARK", 0.006); k.box(-0.292, 0.292, -0.002, 0.001, 0.14, 0.472, "SCREEN", 0.0005); k.T = T
def desk_set(kind):
    k = desk()
    if kind != 2: monitor(k, -0.32, 0.12, 0.12); monitor(k, 0.32, 0.12, -0.12)
    else: monitor(k, 0.0, 0.12, 0.05)
    k.box(-0.24, 0.20, -0.22, -0.09, 0.742, 0.760, "DARK", 0.004)
    if kind == 0:
        for i in range(5): T = k.T; k.T = Matrix.Translation((0.52, -0.12, 0.742 + 0.012 * i)) @ Matrix.Rotation(0.1 * (i % 3) - 0.1, 4, 'Z'); k.box(-0.15, 0.15, -0.11, 0.11, 0, 0.011, "PAPER", 0.001); k.T = T
    if kind == 1: k.box(0.44, 0.72, -0.05, 0.30, 0.742, 1.02, "BOOKS", 0.004); k.at(-0.62, -0.12, 0.742); k.lathe([(0, 0.035), (0.09, 0.042)], "PAPER", 16); k.at()
    if kind == 2: k.at(-0.55, 0.20, 0.742); k.lathe([(0, 0.05), (0.12, 0.07)], "POT", 18); leaves(k, 26, 0.12, 0.30, 0.11); k.at()
    return proto(k, "desk%d" % kind)
def leaves(k, n, z0, h, w, r=None):
    """Arching pointed leaves from the middle of a pot; k.T must be the pot's place."""
    r = r or random.Random(n); T = k.T
    for i in range(n):
        a = i * 2.39996 + r.uniform(-.2, .2); L_ = h * r.uniform(0.65, 1.1); up = r.uniform(0.25, 1.0); pts = []; seg = 6; wd = w * r.uniform(0.7, 1.1) * 0.5
        for j in range(seg + 1): t = j / seg; o = L_ * (0.18 + 0.62 * (1 - up)) * t * (1 + 0.5 * t); zz = z0 + L_ * (0.45 + 0.6 * up) * t - L_ * 0.42 * t * t * (1.25 - up); hw = wd * math.sin(math.pi * min(1, 0.06 + t * 0.94)) ** 0.7; pts += [(o, -hw, zz), (o, 0, zz - hw * 0.35), (o, hw, zz)]
        k.T = T @ Matrix.Rotation(a, 4, 'Z'); k.add(pts, [(j * 3 + q, j * 3 + q + 1, j * 3 + q + 4, j * 3 + q + 3) for j in range(seg) for q in (0, 1)], "LEAF", True)
    k.T = T
def plant(n, h, w, ph=0.42, pr=0.19): k = Kit(); k.lathe([(0, pr * 0.72), (ph - 0.03, pr), (ph, pr * 1.04), (ph, pr * 0.9), (ph - 0.04, pr * 0.88)], "POT", 28, cap=False); k.disc(pr * 0.88, ph - 0.06, ph - 0.04, "SOIL"); leaves(k, n, ph - 0.05, h, w); return proto(k, "plant%d" % n)
CHAIR, DESKS, PLANTS = chair(), [desk_set(i) for i in range(3)], [plant(34, 1.05, 0.17), plant(46, 1.35, 0.13), plant(22, 0.85, 0.24)]
def shelf(w, h, d=0.36):
    k = Kit(); k.box(-w / 2, w / 2, 0, 0.02, 0, h, "WALN", 0.002)
    for i in range(int(w / 0.8) + 1): x = -w / 2 + i * w / int(w / 0.8); k.box(x - 0.014, x + 0.014, -d, 0, 0, h, "WALN", 0.002)
    n = int(h / 0.36)
    for j in range(n + 1): k.box(-w / 2, w / 2, -d, 0, j * h / n - 0.012, j * h / n + 0.012, "WALN", 0.002)
    r = random.Random(int(w * 100 + h * 10))
    for j in range(n):
        for i in range(int(w / 0.8)):
            x = -w / 2 + i * w / int(w / 0.8) + 0.03; e = x + w / int(w / 0.8) - 0.06; f = r.choice((0, .45, .7, 1, 1)); k.box(x, x + (e - x) * f + 0.001, -d + r.uniform(0.04, 0.10), -0.02, j * h / n + 0.013, j * h / n + r.uniform(0.24, 0.31), "BOOKS", 0.001)
    return proto(k, "shelf")
SHELF, LOW = shelf(1.6, 2.16), shelf(1.6, 1.08)
def table(l, w): k = Kit(); k.box(-l / 2, l / 2, -w / 2, w / 2, 0.71, 0.745, "WALN", 0.008); [k.box(sx * l * 0.3 - 0.05, sx * l * 0.3 + 0.05, -w * 0.3, w * 0.3, 0, 0.71, "DARK", 0.01) for sx in (-1, 1)]; return proto(k, "table")
TABLE = table(3.0, 1.2)
def board(k, x0, x1, y, z):
    """A used whiteboard: a frame, a tray, two papers, upright strokes and dots only."""
    k.box(x0, x1, y - 0.030, y, z + 0.85, z + 2.05, "STEEL", 0.006); k.box(x0 + 0.025, x1 - 0.025, y - 0.034, y - 0.028, z + 0.875, z + 2.025, "WHITE", 0.001); k.box(x0 + 0.2, x1 - 0.2, y - 0.10, y - 0.02, z + 0.835, z + 0.855, "STEEL", 0.004); r = random.Random(4)
    for row, pen, n in ((1.80, "PEN1", 15), (1.62, "PEN1", 11), (1.30, "PEN2", 9), (1.12, "PEN1", 13)):
        for i in range(n):
            if i % 5 != 4: k.box(x0 + 0.14 + i * 0.062, x0 + 0.154 + i * 0.062, y - 0.0355, y - 0.0335, z + row, z + row + 0.085, pen, 0.0005)
    for q in (0.42, 0.20): k.box(x1 - q - 0.15, x1 - q + 0.02, y - 0.038, y - 0.033, z + 1.40, z + 1.66, "PAPER", 0.0005)

# ── rooms and light banks, floor by floor ────────────────────────────────────
BANKS = []                                                          # floor, middle x, panel strength and lights at full power, always off?
NEUT, WARM = (1.0, 0.77, 0.52), (1.0, 0.71, 0.43)
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
def bank(fi, b0, b1, deep=DEEP, col=NEUT, gain=1.0, off=False):
    """One switch: the ceiling panels of bays b0..b1 (b0 is the right end) and the light they give."""
    x0, x1 = bx(b1), bx(b0); z = FZ[fi] + CLR; n = len(BANKS); m, s = emit("panel_%d" % n, col); MATS["P%d" % n] = m; k = Kit(); rows = [1.75, 4.15, 6.55] if deep > 6 else [1.35, 3.25]; cols = max(1, round((x1 - x0) / 2.25)); ls = []
    for y in rows:
        for i in range(cols):
            x = x0 + (i + 0.5) * (x1 - x0) / cols; k.box(x - 0.33, x + 0.33, y - 0.63, y + 0.63, z - 0.012, z + 0.002, "STEEL", 0.002); k.box(x - 0.295, x + 0.295, y - 0.595, y + 0.595, z - 0.014, z - 0.010, "P%d" % n, 0.001)
        o = area("bank_%d" % n, col, 1.0, (x1 - x0) * 0.72, ((x0 + x1) / 2, y, z - 0.03), ((x0 + x1) / 2, y, z - 1), sy=1.0); ls.append((o.data, (x1 - x0) * 2.6 * 13.0 * gain))
    k.obj("panels_%d" % n); BANKS.append(dict(floor=fi, x=(x0 + x1) / 2, em=s, es=2.8 * gain, li=ls, off=off)); return n
W_ = Kit()                                                          # walls, columns, boards
def wall_x(x, z, mat="WALL", y0=0.16, y1=DEEP, t=0.05): W_.box(x - t, x + t, y0, y1, z, z + CLR, mat, 0.003)
def wall_y(b0, b1, y, z, mat="WALL"): W_.box(bx(b1), bx(b0), y, y + 0.1, z, z + CLR, mat, 0.003); W_.box(bx(b1), bx(b0), y - 0.012, y, z, z + 0.10, "DARK", 0.002)
def glazed_x(x, z, y0=0.2, y1=DEEP):
    for y in np.linspace(y0, y1, 5): W_.box(x - 0.025, x + 0.025, y - 0.02, y + 0.02, z, z + CLR, "DARK", 0.003)
    for h in (0.02, 2.2, CLR - 0.03): W_.box(x - 0.025, x + 0.025, y0, y1, z + h - 0.02, z + h + 0.02, "DARK", 0.003)
    W_.box(x - 0.004, x + 0.004, y0, y1, z, z + CLR, "GLASSI", 0.0001)
def core(b0, b1, z, r, warm=False):
    wall_y(b0, b1, DEEP, z, "WALN" if warm else "WALL"); x = bx(b1) + 0.9
    while x < bx(b0) - 1.0:
        t = r.random()
        if t < 0.34: W_.box(x - 0.5, x + 0.5, DEEP - 0.03, DEEP + 0.01, z, z + 2.15, "WALN" if not warm else "DARK", 0.005); W_.box(x + 0.38, x + 0.41, DEEP - 0.08, DEEP - 0.03, z + 0.9, z + 1.2, "STEEL", 0.004)
        elif t < 0.60: W_.box(x - 0.55, x + 0.55, DEEP - 0.04, DEEP, z + 1.05, z + 1.95, r.choice(("ART1", "ART2")), 0.004)
        elif t < 0.86: inst(LOW, x, DEEP - 0.02, z)
        x += r.uniform(1.9, 2.8)
def openplan(b0, b1, z, r):
    """Rows of desks square to the glass, two and two, chairs left as people left them."""
    x = bx(b1) + 1.55; n = 0
    while x < bx(b0) - 1.2:
        for y in (1.55, 3.2, 5.45, 7.1):
            for sd in (-1, 1):
                if r.random() < 0.08: continue
                inst(r.choice(DESKS), x + sd * 0.42, y, z, sd * math.pi / 2 * (1 if sd > 0 else 1)); inst(CHAIR, x + sd * r.uniform(1.05, 1.32), y + r.uniform(-.15, .15), z, sd * math.pi / 2 + r.uniform(-.7, .7) + (0 if sd > 0 else 0))
        x += 3.3; n += 1
def meeting(b0, b1, z, r):
    xm = (bx(b0) + bx(b1)) / 2; inst(TABLE, xm, 3.0, z)
    for i in range(3):
        for sd in (-1, 1): inst(CHAIR, xm - 0.95 + 0.95 * i, 3.0 + sd * r.uniform(0.85, 1.0), z, (0 if sd < 0 else math.pi) + r.uniform(-.35, .35) + math.pi * 0)
def lounge(b0, b1, z, r):
    xm = (bx(b0) + bx(b1)) / 2; k = Kit(); k.at(xm + 0.9, 2.2, z, rz=math.radians(-68)); k.box(-1.0, 1.0, -0.42, 0.42, 0.14, 0.42, "CLOTHW", 0.05); k.box(-1.0, 1.0, 0.26, 0.48, 0.35, 0.82, "CLOTHW", 0.06)
    for sx in (-1, 1): k.box(sx * 1.02 - 0.10, sx * 1.02 + 0.10, -0.42, 0.46, 0.14, 0.60, "CLOTHW", 0.05); [k.box(sx * 0.9 - 0.02, sx * 0.9 + 0.02, sy * 0.34 - 0.02, sy * 0.34 + 0.02, 0, 0.15, "DARK", 0.003) for sy in (-1, 1)]
    k.at(xm - 0.7, 2.1, z); k.lathe([(0, 0.24), (0.015, 0.24), (0.02, 0.03), (0.42, 0.03), (0.425, 0.42), (0.45, 0.42)], "WALN", 32); k.at(); k.obj("sofa"); inst(PLANTS[1], min(xm + 1.7, XC - 1.5), 0.95, z, 1.0)
RD = random.Random(5)
HB0, HB1, HD = 7, 11, 4.7                                           # the last lit room: its bays and its depth
LAY = {1: [("open", 0, 3), ("open", 3, 6), ("open", 6, 9), ("meet", 9, 12), ("open", 12, 15), ("open", 15, 19)],
       2: [("open", 0, 2), ("room2", 2, 5), ("open", 5, 8), ("open", 8, 11), ("meet", 11, 14), ("open", 14, 19)],
       3: [("lounge", 0, 2), ("open", 2, 5), ("open", 5, 7), ("hero", HB0, HB1), ("open", 11, 14), ("open", 14, 19)],
       4: [("open", 0, 3), ("open", 3, 6), ("open", 6, 9), ("meet", 9, 12), ("open", 12, 15), ("open", 15, 19)],
       0: [("open", 0, 6), ("open", 6, 12), ("open", 12, 19)], 5: [("open", 0, 9), ("open", 9, 19)]}      # floors 0 and 5 are outside the picture
for fi, rooms in LAY.items():
    z = FZ[fi]; W_.box(bx(NBAY), XC - 0.1, 0.12, DEEP, z - 0.004, z + 0.001, "CARPET", 0.0005)
    if fi in (0, 5): core(0, NBAY, z, RD)
    for i, (kind, b0, b1) in enumerate(rooms):
        if fi in (0, 5): bank(fi, b0, b1, off=fi == 5 or i == 1); continue
        r = random.Random(fi * 31 + i)
        if kind == "hero": n = bank(fi, b0, b1, HD, WARM, 1.35); HERO = n
        else: n = bank(fi, b0, b1, DEEP, WARM if kind in ("lounge",) else NEUT, 0.9 if kind != "room2" else 0.72)
        if kind == "room2": SECOND = n
        core(b0, b1, z, r, kind in ("meet", "room2"))
        if kind == "open": openplan(b0, b1, z, r)
        if kind == "meet": meeting(b0, b1, z, r); glazed_x(bx(b1), z); glazed_x(bx(b0), z); inst(PLANTS[0], bx(b1) + 0.5, 0.8, z, r.random() * 6)
        if kind == "lounge": lounge(b0, b1, z, r); glazed_x(bx(b1), z)
        if kind == "room2":
            meeting(b0, b1, z, r); wall_x(bx(b1), z, "WALL"); wall_x(bx(b0), z, "WALL"); k = Kit(); k.T = Matrix.Translation((bx(b0) - 0.05, 4.4, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "Z"); board(k, 0.0, 2.7, 0.0, z); k.obj("board2"); wall_y(b0, b1, 5.6, z, "WALL"); inst(PLANTS[2], bx(b0) - 0.6, 0.9, z)
    for b in (6, 12, 18): W_.at(bx(b) + (0.42 if fi == 3 else 0), 1.25, z); W_.lathe([(0, 0.26), (CLR, 0.26)], "CONC", 32, cap=False); W_.at()
    W_.at(XC - 0.75, 0.80, z); W_.lathe([(0, 0.26), (CLR, 0.26)], "CONC", 32, cap=False); W_.at()

# the last lit room: a brass floor lamp, a desk being cleared, a plant, shelves, a whiteboard, the vertical blind
z = FZ[3]; hx0, hx1 = bx(HB1), bx(HB0); W_.box(hx0, hx1, 0.12, HD, z, z + 0.006, "CARPETW", 0.001); wall_x(hx0, z, "WALN", y1=HD); wall_x(hx1, z, "WALL", y1=HD); wall_y(HB0, HB1, HD, z, "WALLG")
inst(SHELF, hx0 + 4.05, HD - 0.02, z); 
k = desk(1.9, 0.85, "OAK", False); monitor(k, -0.45, 0.10, 0.25)
k.at(0.42, 0.02, 0.742, rz=0.18); w, d, h, t = 0.21, 0.16, 0.27, 0.006                            # an open archive box, half packed
for q in ((-w, w, -d, -d + t), (-w, w, d - t, d), (-w, -w + t, -d, d), (w - t, w, -d, d)): k.box(*q, 0, h, "CARD", 0.001)
for sx in (-1, 1): T = k.T; k.T = T @ Matrix.Translation((sx * w, 0, h)) @ Matrix.Rotation(sx * 0.65, 4, 'Y'); k.box(0 if sx > 0 else -0.15, 0.15 if sx > 0 else 0, -d, d, -0.004, 0.0, "CARD", 0.001); k.T = T
k.box(-w + 0.02, w - 0.02, -d + 0.02, d - 0.02, 0.0, 0.20, "BOOKS", 0.002); T = k.T; k.T = T @ Matrix.Translation((-0.05, 0.03, 0.14)) @ Matrix.Rotation(0.25, 4, 'Y'); k.box(-0.11, 0.11, -0.01, 0.01, 0, 0.27, "WALN", 0.004); k.box(-0.09, 0.09, -0.013, -0.008, 0.02, 0.25, "ART2", 0.001); k.T = T; k.at()
o = k.obj("hero_desk"); o.location = (hx0 + 2.0, 1.95, z); o.rotation_euler[2] = math.radians(8); inst(CHAIR, hx0 + 2.0, 3.0, z, math.pi + 0.5); inst(PLANTS[1], hx0 + 5.45, 3.95, z, 2.2)
LP = Vector((hx0 + 2.42, 0.80, z)); k = Kit(); k.at(*LP); k.lathe([(0, 0.17), (0.022, 0.175), (0.030, 0.165), (0.034, 0.03), (0.05, 0.022)], "BRASS", 48)
pts = [(0, 0, 0.04), (0, 0, 0.9), (0, 0, 1.50)] + [(0.24 - 0.24 * math.cos(a), 0, 1.62 + 0.24 * math.sin(a)) for a in [math.pi * i / 8 for i in range(1, 7)]]; k.tube(pts, 0.024, "BRASS", 20, step=0.03)
SH = Vector(pts[-1]) + Vector((0.06, 0, -0.10)); k.T = Matrix.Translation(LP + SH) @ Matrix.Rotation(-0.30, 4, 'Y') @ Matrix.Scale(1.25, 4)
k.lathe([(0.11, 0.03), (0.10, 0.05), (0.06, 0.085), (0.0, 0.135), (-0.09, 0.185), (-0.13, 0.20), (-0.135, 0.197)], "BRASS", 48, cap=False); k.lathe([(0.095, 0.045), (0.05, 0.080), (0.0, 0.130), (-0.09, 0.180), (-0.135, 0.197)], "SHADEIN", 48, cap=False); MATS["BULB"] = emit("bulb", (1.0, 0.62, 0.30))[0]; MATS["BULB"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 9.0
k.lathe([(0.04, 0.02), (0.0, 0.03), (-0.05, 0.045), (-0.08, 0.035), (-0.095, 0.005)], "BULB", 24); k.obj("brass_lamp")
pl = bpy.data.lights.new("lamp_light", 'POINT'); pl.color = (1.0, 0.70, 0.40); pl.energy = 26; pl.shadow_soft_size = 0.05; po = bpy.data.objects.new("lamp_light", pl); sc.collection.objects.link(po); po.location = LP + SH + Vector((0.03, 0, -0.16))
W_.obj("walls")

# roller blinds, drawn to where each desk's owner left them
k = Kit(); RB = random.Random(21)
for fi in range(6):
    z = FZ[fi] + CLR; hang = 0.0
    for b in range(NBAY):
        if fi == 3 and HB0 <= b < HB1 or fi == 2 and 2 <= b < 5: continue
        if b % 3 == 0 or RB.random() < 0.3: hang = RB.choice((0, 0, 0, 0.0, 0.35, 0.6, 0.95, 1.4, 2.1))
        h = max(0, hang + RB.choice((0, 0, 0, 0.12, -0.1))) if hang else 0; x0, x1 = bx(b + 1) + 0.05, bx(b) - 0.05; k.box(x0, x1, 0.14, 0.23, z - 0.085, z - 0.002, "ALU", 0.008)
        if h > 0.1:
            n = 14; vs = [(x0 + 0.02 + (x1 - x0 - 0.04) * i / n, 0.185 + 0.004 * math.sin(i * 0.9 + b * 2) * (1 - q * 0.5), z - 0.08 - h * q) for q in (0, 1) for i in range(n + 1)]; k.add(vs, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], "ROLL", True); k.box(x0 + 0.02, x1 - 0.02, 0.174, 0.196, z - 0.105 - h, z - 0.08 - h, "ALU", 0.006)
k.obj("roller_blinds")

# the vertical blind: strips on a rail, moved by the open vent; two shape keys (a sine and a cosine) make a travelling sway
VL, VS, VX0, VX1 = 2.62, 0.082, bx(9) + 0.10, bx(7) - 0.10
def strips(ph=None):
    k = Kit(); n = int((VX1 - VX0) / VS)
    for i in range(n):
        x = VX0 + VS * (i + 0.5); a = math.radians(38 + 5 * math.sin(i * 1.7)); e = 0.45 + 0.55 * math.exp(-((x - bx(8.6)) / 1.1) ** 2); vs = []
        for j in range(9):
            q = j / 8; dy = dx = tw = 0.0
            if ph is not None: w = math.sin(ph - 1.5 * (x - VX0)); dy = 0.17 * e * q ** 1.15 * w; dx = -0.07 * e * q * w; tw = 0.22 * e * q * w
            for u in (-1, 0, 1): c, s_ = math.cos(a + tw), math.sin(a + tw); bow = 0.004 * (1 - u * u); vs.append((x + dx + u * 0.0445 * c - bow * s_, 0.30 + dy + u * 0.0445 * s_ + bow * c, FZ[3] + CLR - 0.07 - VL * q))
        k.add(vs, [(j * 3 + u, j * 3 + u + 1, j * 3 + u + 4, j * 3 + u + 3) for j in range(8) for u in (0, 1)], "VERT", True)
    return k
vb = strips().obj("vertical_blind"); vb.shape_key_add(name="Basis"); SW = []
for nm, ph in (("s", 0.0), ("c", math.pi / 2)):
    sk = vb.shape_key_add(name=nm, from_mix=False); sk.slider_min, sk.slider_max = -1.0, 1.0; SW.append(sk)
    for i, v in enumerate(strips(ph).v): sk.data[i].co = v
k = Kit(); k.box(VX0 - 0.03, VX1 + 0.03, 0.27, 0.33, FZ[3] + CLR - 0.065, FZ[3] + CLR - 0.002, "ALU", 0.006); k.obj("blind_rail")
# ── when each bank goes dark and comes back ──────────────────────────────────
OFF, ON = {}, {}; t = 18
def by(fi, rev=False): return [n for n in sorted(range(len(BANKS)), key=lambda n: BANKS[n]["x"] * (-1 if rev else 1)) if BANKS[n]["floor"] == fi and not BANKS[n]["off"] and n not in (HERO, SECOND)]
for fi, rev in ((4, False), (2, True), (1, False), (3, True)):
    for n in by(fi, rev): OFF[n] = t; t += 4
    t += 6
for n in by(0): OFF[n] = OFF[by(1)[2]] + 2
t = 194
q2, q3, q4, q1 = by(2), by(3), by(4, True), by(1, True)
for seq, gap in ((q2, 4), (q1, 4), (q4[1::2] + q4[0::2], 4), (q3, 4)):
    for n in seq: ON[n] = t; t += gap
    t += 3
for n in by(0): ON[n] = ON[q1[2]] + 2
def smooth(x): x = min(1.0, max(0.0, x)); return x * x * (3 - 2 * x)
def bank_at(n, f):
    f = (f - 1) % NF + 1
    if BANKS[n]["off"]: return 2e-4
    if n not in OFF: return 1.0
    return 2e-4 + (1 - 2e-4) * (1 - smooth((f - OFF[n]) / 3.0) + smooth((f - ON[n]) / 4.0))
def red_at(f): s = 0.5 - 0.5 * math.cos(2 * math.pi * RED_CYCLES * (f - 1) / NF + 0.8); return 0.03 + 0.97 * s ** 1.5
def sway_at(f): p = 2 * math.pi * (f - 1) / NF; e = 0.78 + 0.22 * math.sin(p + 0.7); return e * math.sin(SWAYS * p), e * math.cos(SWAYS * p)
# a small night light by the core of every floor, always on, so a dark floor keeps its depth
for fi in range(1, 5):
    for b in (4, 12): area("night_%d" % fi, WARM, 4.5, 1.6, (bx(b), DEEP - 0.6, FZ[fi] + CLR - 0.04), (bx(b), DEEP - 0.5, FZ[fi]))

# ── the camera's fixed numbers (the city is placed through them) ─────────────
TH = math.radians(35); DIST, CAMZ, LENS, FSTOP = 62.0, -3.2, 102, 0.9; FWD = Vector((math.sin(TH), math.cos(TH), 0)); RGT = Vector((math.cos(TH), -math.sin(TH), 0))

class City:
    def __init__(s): s.v, s.f, s.uv, s.k, s.m = [], [], [], [], []
    def prism(s, pts0, z0, pts1, z1, kind, off):
        """A storey stack: outline pts0 at z0 to pts1 at z1, uv in metres along the wall."""
        n = len(pts0); b = len(s.v); s.v += [(x, y, z0) for x, y in pts0] + [(x, y, z1) for x, y in pts1]; run = 0.0
        for i in range(n):
            j = (i + 1) % n; w = math.dist(pts0[i], pts0[j]); s.f.append((b + i, b + j, b + n + j, b + n + i)); s.uv += [(off + run, z0 - GROUND), (off + run + w, z0 - GROUND), (off + run + w, z1 - GROUND), (off + run, z1 - GROUND)]; run += w; s.k += [kind] * 4; s.m.append(0)
        s.f.append(tuple(range(b + n, b + 2 * n))); s.uv += [(0, 0)] * n; s.k += [kind] * n; s.m.append(1)
C = City(); GRID = math.radians(33)
def outline(x, y, w, d, cut=0.0, rot=GRID, sx=1.0, dx=0.0):
    w *= sx; d *= sx; c = cut * min(w, d); p = [(-w / 2 + c, -d / 2), (w / 2 - c, -d / 2), (w / 2, -d / 2 + c), (w / 2, d / 2 - c), (w / 2 - c, d / 2), (-w / 2 + c, d / 2), (-w / 2, d / 2 - c), (-w / 2, -d / 2 + c)] if cut else [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    ca, sa = math.cos(rot), math.sin(rot); return [(x + (a + dx) * ca - b * sa, y + (a + dx) * sa + b * ca) for a, b in p]
def tower(sx, top, dist, ws, style, lit=0.10, rot=GRID):
    """sx, top, ws: where it stands, how high it reaches and how wide it looks, in metres at the mast's distance."""
    q = dist / DIST; x, y = sx * q, dist - DIST; h = CAMZ + (top - CAMZ) * q; w = ws * q / (abs(math.cos(rot)) + 0.7 * abs(math.sin(rot))); d = 0.7 * w; o = R.randrange(1000) * 7.5 * 3
    kind = (R.choice((0.0, 0.0, 0.35, 0.8)), R.random(), lit, 1.0); H = h - GROUND; O = lambda *a, **k: outline(x, y, w, d, *a, rot=rot, **k); g = GROUND
    solid = (0.0, 0.0, 0.0, 1.0)
    if style == "slab": C.prism(O(), g, O(), h - 3, kind, o); C.prism(O(sx=1.015), h - 3, O(sx=1.015), h - 1.5, solid, o); C.prism(O(sx=0.45, dx=w * 0.12), h - 1.5, O(sx=0.45, dx=w * 0.12), h + 4.5, solid, o); C.prism(O(sx=0.14, dx=-w * 0.3), h - 1.5, O(sx=0.14, dx=-w * 0.3), h + 2.5, solid, o)
    if style == "step":
        for a, b, s_ in ((0, 0.62, 1.0), (0.62, 0.84, 0.80), (0.84, 0.95, 0.58), (0.95, 1.0, 0.30)): C.prism(O(0.10, sx=s_), g + H * a, O(0.10, sx=s_), g + H * b, kind, o); C.prism(O(0.10, sx=s_ * 1.03), g + H * b - 1.2, O(0.10, sx=s_ * 1.03), g + H * b, solid, o)
    if style == "wedge":
        C.prism(O(), g, O(), g + H * 0.86, kind, o); p0 = O(); p1 = O(sx=1.0); b = len(C.v); z0, z1, z2 = g + H * 0.86, h, g + H * 0.90; C.v += [(px, py, z0) for px, py in p0] + [(px, py, z) for (px, py), z in zip(p1, (z2, z1, z1, z2))]
        for i in range(4): j = (i + 1) % 4; C.f.append((b + i, b + j, b + 4 + j, b + 4 + i)); wl = math.dist(p0[i], p0[j]); C.uv += [(o, z0 - g), (o + wl, z0 - g), (o + wl, H), (o, H)]; C.k += [kind] * 4; C.m.append(0)
        C.f.append((b + 4, b + 5, b + 6, b + 7)); C.uv += [(0, 0)] * 4; C.k += [solid] * 4; C.m.append(1)
    if style == "taper": C.prism(O(0.22), g, O(0.22), g + H * 0.45, kind, o); C.prism(O(0.22), g + H * 0.45, O(0.22, sx=0.74), g + H * 0.95, kind, o); C.prism(O(0.22, sx=0.70), g + H * 0.95, O(0.22, sx=0.60), h, solid, o)
    if style == "twin": C.prism(O(sx=1.0), g, O(sx=1.0), g + H * 0.90, kind, o); C.prism(O(sx=0.46, dx=-w * 0.26), g + H * 0.90, O(sx=0.46, dx=-w * 0.26), h, kind, o); C.prism(O(sx=0.40, dx=w * 0.28), g + H * 0.90, O(sx=0.40, dx=w * 0.28), g + H * 0.955, solid, o)
def city_obj(name, mirror=False):
    me = bpy.data.meshes.new(name); me.from_pydata(C.v, [], C.f); me.materials.append(MATS["FACADE"]); me.materials.append(MATS["ROOF"]); me.polygons.foreach_set("material_index", C.m)
    uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", np.array(C.uv, dtype=np.float32).ravel()); ca = me.color_attributes.new("kind", 'FLOAT_COLOR', 'CORNER'); ca.data.foreach_set("color", np.array(C.k, dtype=np.float32).ravel())
    M = Matrix.Rotation(-TH, 4, 'Z'); me.transform((Matrix.Scale(-1, 4, (0, 1, 0)) @ M) if mirror else M); me.update(); sc.collection.objects.link(bpy.data.objects.new(name, me))
MATS["FACADE"].cycles.emission_sampling = 'NONE'
C = City()                                                          # the towers beyond the corner: metres at the glass, seen from the lens
NB = Kit()
def neighbour(sx, top, dist, nf, ns, kind, mat, plant):
    """A nearer tower with real depth: window glass set back behind piers and floor bands, a parapet and plant rooms on the roof."""
    q = dist / DIST; x, y = sx * q, dist - DIST; h = CAMZ + (top - CAMZ) * q; B_, F_ = 3.2, 3.7; n = int((h - GROUND) / F_); h = GROUND + n * F_; w, d = nf * B_ + 1.09, ns * B_ + 1.09; ca, sa = math.cos(GRID), math.sin(GRID); T0 = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(GRID, 4, 'Z'); band = 0.42 + (0.20 - 0.42) * kind[1]
    for (ax, ay, ux, uy, ln, m_) in ((-w / 2, -d / 2, 1, 0, w, nf), (-w / 2, d / 2, 0, -1, d, ns)):
        a, e = (ax, ay), (ax + ux * ln, ay + uy * ln); b = len(C.v); g = lambda p, z: tuple(T0 @ Vector((p[0], p[1], z))); C.v += [g(a, GROUND), g(e, GROUND), g(e, h), g(a, h)]; C.f.append((b, b + 1, b + 2, b + 3)); C.uv += [(0, 0), (ln, 0), (ln, h - GROUND), (0, h - GROUND)]; C.k += [kind] * 4; C.m.append(0)
        NB.T = T0 @ Matrix.Translation((ax, ay, 0)) @ Matrix((Vector((ux, uy, 0)), Vector((-uy, ux, 0)), Vector((0, 0, 1)))).transposed().to_4x4()
        for i in range(m_ + 1): NB.box(i * B_ - 0.02, i * B_ + 1.11, -0.55, 0.05, -40, h, mat, 0.03)
        for j in range(int((-40 - GROUND) / F_), n): NB.box(0, ln, -0.28, 0.05, GROUND + j * F_, GROUND + (j + band) * F_, mat, 0.03)
        NB.box(-0.55, ln + 0.55, -0.62, 0.3, h - 0.3, h + 1.5, mat, 0.05)
    NB.T = T0; NB.box(-w / 2, w / 2, -d / 2, d / 2, h - 0.5, h + 0.6, "ROOF", 0.05)
    for x0, x1, y0, y1, hh in plant:
        NB.box(x0 * w, x1 * w, y0 * d, y1 * d, h, h + hh, mat, 0.08)
        for i in range(int(hh / 0.5) - 1): NB.box(x0 * w + 1.0, x1 * w - 1.0, y0 * d - 0.12, y0 * d, h + 0.5 + i * 0.5, h + 0.78 + i * 0.5, "ROOF", 0.02)
    return T0, h
T0, H0 = neighbour(9.9, 2.6, 330, 5, 5, (0.0, 0.0, 0.24, 1.0), "STONE", ((-0.30, 0.22, -0.2, 0.3, 5.2), (0.27, 0.42, -0.1, 0.2, 2.6)))
neighbour(12.4, -0.4, 400, 8, 5, (0.0, 1.0, 0.13, 1.0), "STONE2", ((-0.2, 0.35, -0.2, 0.3, 4.2),))
for t in [(6.9, 0.6, 620, 1.7, "twin", .10), (12.6, 4.0, 760, 1.5, "taper", .08), (12.2, 3.0, 470, 2.0, "slab", .1)]: tower(*t)
for i in range(16): tower(5.0 + i * 0.72, R.uniform(-3.2, 0.6), R.uniform(700, 1700), R.uniform(0.8, 1.5), R.choice(("slab", "slab", "step", "twin", "wedge")), 0.06)
for i in range(9): tower(5.5 + i * 1.1, R.uniform(-6.2, -4.0), R.uniform(230, 480), R.uniform(1.6, 2.8), R.choice(("slab", "twin", "step")), 0.12)
city_obj("city_beyond"); C = City()                                 # and the towers behind the lens, which the panes mirror
for t in [(-9.5, 1.8, 330, 4.2, "slab", .03), (-4.2, 5.4, 420, 3.0, "step", .03), (0.6, -0.4, 300, 4.4, "slab", .03), (4.6, 3.2, 520, 2.6, "taper", .02), (7.8, 0.8, 380, 2.8, "twin", .02), (-13.5, 4.0, 480, 3.0, "wedge", .02)]: tower(*t)
for i in range(22): tower(-16 + i * 1.25, R.uniform(-4.5, -0.4), R.uniform(520, 1300), R.uniform(1.0, 2.4), R.choice(("slab", "slab", "step", "twin")), 0.015)
city_obj("city_mirrored", True)
k = Kit(); k.box(-9000, 9000, -9000, 9000, GROUND - 1, GROUND, "STREET", 0.01); k.obj("ground")
# the warning light on the neighbour's roof
RD_, RS = emit("red_lamp", (1.0, 0.045, 0.012), "#3a0a06"); MATS["REDL"] = RD_; RP = Matrix.Rotation(-TH, 4, "Z") @ T0 @ Vector((-3.6, -1.5, 0)); RZ = H0 + 6.7; no = NB.obj("neighbours"); no.rotation_euler[2] = -TH
k = Kit(); k.at(RP.x, RP.y, RZ); k.lathe([(-1.8, 0.13), (0, 0.13), (0.02, 0.25), (0.12, 0.25)], "DARK", 16); k.lathe([(0.12, 0.32), (0.8, 0.30), (0.95, 0.1)], "REDL", 20); k.obj("red_lamp")

# ── light: the dusk sky; everything warm comes from the rooms ──
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; el = sep(N, L, D)[2]
rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, el, -0.05, 0.95, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#3f4649"), (0.050, "#8b8473"), (0.085, "#75817f"), (0.14, "#4f6b7a"), (0.26, "#335064"), (1.0, "#22394a")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
cl = noise(N, L, scaled(N, L, D, (1.0, 1.0, 4.0)), 5.0, 4.0, 0.5); L.new(mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, cl, 0.42, 0.66, 0.0, 0.7), rng(N, L, el, 0.02, 0.12, 0.35, 1.0)), rp.outputs[0], lin("#2b3b45")), N["Background"].inputs[0]); bg = N["Background"]; west = rng(N, L, sep(N, L, D)[1], 0.1, -0.7, 1.1, 2.5); L.new(west, bg.inputs[1])      # the afterglow stands behind the lens: it lights the front and shows in the panes

# ── camera: a closed ellipse; everything keyed on every frame, past both ends of the loop ──
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.5; cam.clip_end = 20000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = LENS; cam.dof.aperture_fstop = FSTOP; cam.shift_y = -CAMZ / DIST * LENS / 36
FOCUS = Vector((-5.0, 0.8, 0))
def cam_at(f):
    """The lens stays level (uprights stay upright); it glides sideways and a little up while it turns to hold the front."""
    ph = 2 * math.pi * (f - 1) / NF; s, c = math.sin(ph), 0.5 - 0.5 * math.cos(ph)
    loc = -FWD * DIST + RGT * (1.5 * s) + FWD * (1.8 * c) + Vector((0, 0, CAMZ + 0.30 * c)); yaw = -TH + 0.93 * math.atan2(1.5 * s, DIST); d = Vector((-math.sin(yaw), math.cos(yaw), 0)); return loc, (math.pi / 2, 0.0, yaw), (FOCUS - loc).dot(d)
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, yaw %.2e" % ((a[0] - b[0]).length, a[1][2] - b[1][2])); print("blind", [x - y for x, y in zip(sway_at(1), sway_at(NF + 1))], "red", red_at(NF + 1) - red_at(1), "banks", max(abs(bank_at(n, 1) - bank_at(n, NF + 1)) for n in range(len(BANKS)))); print("off", sorted((v, BANKS[n]["floor"], round(BANKS[n]["x"], 1)) for n, v in OFF.items())); print("on", sorted((v, BANKS[n]["floor"], round(BANKS[n]["x"], 1)) for n, v in ON.items())); raise SystemExit(0)
FR = range(-4, NF + 8)
for f in FR:
    loc, rot, fd = cam_at(f); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for sk, v in zip(SW, sway_at(f)): sk.value = v; sk.keyframe_insert("value", frame=f)
    RS.default_value = 6.0 * red_at(f); RS.keyframe_insert("default_value", frame=f)
for n, bk in enumerate(BANKS):
    if bk["off"] or n not in OFF: v = bank_at(n, 1); bk["em"].default_value = bk["es"] * v; [setattr(l, "energy", e * v) for l, e in bk["li"]]; continue
    for f in FR:
        v = bank_at(n, f)
        if f not in (-4, NF + 7) and v == bank_at(n, f - 1) == bank_at(n, f + 1): continue      # flat stretches need no keys between their ends
        bk["em"].default_value = bk["es"] * v; bk["em"].keyframe_insert("default_value", frame=f)
        for l, e in bk["li"]: l.energy = e * v; l.keyframe_insert("energy", frame=f)
def curves(act):
    for ly in act.layers:
        for st in ly.strips:
            for bg in st.channelbags: yield from bg.fcurves
for act in bpy.data.actions:
    for fc in curves(act): fc.extrapolation = 'CONSTANT'; fc.keyframe_points.foreach_set("interpolation", [1] * len(fc.keyframe_points)); fc.update()

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.10; cy.adaptive_min_samples = 24
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 0; cy.transparent_max_bounces = 16
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = True; cy.seed = A.seed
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
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)

