"""ai-model-lattice, Blender Cycles: a hand-built lattice sphere on a workshop bench, three nested layers of rods joined at turned metal
joints, each joint with a small glass filament bulb. Seen low and close, cut by the frame.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything is a pure function of the frame number:
  - the filaments (level_at): three times a loop a wave of warm light passes from the inner layer to the outer one. Each bulb warms in about
    18 frames, cools in about 42, and never goes below FLOOR;
  - the sphere, on a slow motor base: a few degrees one way and back (turn_at);
  - the camera, on a small closed ellipse (cam_at).
Gold appears once: the turned joint nearest the lens.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check the loop and the layout, and stop.

Authored in millimetres, built in metres. Bench top z = 0; the sphere turns about the z axis; the lens is at -y. No logos, digits or letters.
"""
import argparse, math, os, random, time
import bpy, bmesh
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
TAU = 2 * math.pi

# ── the motion ───────────────────────────────────────────────────────────────
WAVE, FLOOR = 100, 0.16
def ss(x, a, b): t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * t * (t * (6 * t - 15) + 10)
def level_at(f, delay):
    """how hot a filament is, FLOOR..1: it warms in 18 frames and cools in 42"""
    u = (f - 1 - 28 - delay) % WAVE
    return FLOOR + (1 - FLOOR) * ss(u, 0, 18) * (1 - ss(u, 24, 66))
def turn_at(f): return math.radians(3.2) * math.sin(TAU * (f - 1) / NF)
def heat(l):
    """colour and brightness of tungsten at level l: deeper orange when it is cooler"""
    return (1.0, 0.36 + 0.29 * l, 0.045 + 0.23 * l), l ** 1.5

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
def obco(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def dust_on(N, L, P, amount):
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeNewGeometry").outputs["Normal"], sp.inputs[0])
    up = rng(N, L, sp.outputs[2], 0.05, 0.95, 0.0, 1.0)
    f = mth(N, L, 'ADD', rng(N, L, noise(N, L, P, 1700.0, 0.0), 0.60, 0.76, 0.0, 0.75), rng(N, L, noise(N, L, P, 140.0, 1.0), 0.35, 0.70, 0.0, 0.40))
    return mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', f, up), amount)
def metal(name, col, rough, other, ok=0.7, oscale=260.0, grain=(1, 1, 1), gs=1800.0, var=0.06, bmp=0.000006, dust=0.35, burnt=None, pits=0.0):
    """Worked metal: patches of a second tone (oxide, tarnish), a directional grain, dust on top, and burnt or fluxed colour near the solder."""
    m, N, L, b = new_mat(name); P = obco(N); b.inputs["Metallic"].default_value = 1.0
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = grain; L.new(P, mp.inputs[0])
    g = noise(N, L, mp.outputs[0], gs, 1.0, 0.6); big = noise(N, L, P, oscale, 2.5, 0.66)
    L.new(mth(N, L, 'ADD', rng(N, L, g, 0.3, 0.7, rough - var, rough + var), rng(N, L, big, 0.42, 0.66, 0.0, 0.14)), b.inputs["Roughness"])
    c = mix(N, L, rng(N, L, big, 0.42, 0.62, 0.0, ok), lin(col), lin(other))
    if burnt:
        at = N.new("ShaderNodeAttribute"); at.attribute_name = "near"
        c = mix(N, L, mth(N, L, 'MULTIPLY', at.outputs["Fac"], rng(N, L, big, 0.30, 0.60, 0.45, 1.0)), c, lin(burnt))
    L.new(mix(N, L, dust_on(N, L, P, dust), c, lin("#8a857c")), b.inputs["Base Color"])
    n1 = bump(N, L, b, g, bmp, 0.6)
    if pits: bump(N, L, b, big, pits, 0.5, prev=n1)
    return m
def coat(name, col, rough, grain=0.00001, gs=1500.0, dust=0.4, spec=0.5, var=0.08, wear=None, ws=70.0):
    m, N, L, b = new_mat(name); P = obco(N); b.inputs["Specular IOR Level"].default_value = spec
    big = noise(N, L, P, ws, 5.0, 0.65); L.new(rng(N, L, big, 0.32, 0.70, rough - var, rough + var), b.inputs["Roughness"])
    c = lin(col)
    if wear: c = mix(N, L, rng(N, L, big, 0.56, 0.70, 0.0, 0.8), c, lin(wear))
    L.new(mix(N, L, dust_on(N, L, P, dust), c, lin("#8d8982")), b.inputs["Base Color"])
    if grain: bump(N, L, b, noise(N, L, P, gs, 2.0), grain, 0.5)
    return m
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
def cloth(name, c1, c2):
    """cotton-covered wire: a diagonal weave, fuzzy and dull; 'along' runs along the wire, 'around' round it"""
    m, N, L, b = new_mat(name); uv = N.new("ShaderNodeUVMap"); s = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs[0], s.inputs[0])
    w = mth(N, L, 'SINE', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s.outputs[0], TAU / 1.9), mth(N, L, 'MULTIPLY', s.outputs[1], TAU * 2)))
    w2 = mth(N, L, 'SINE', mth(N, L, 'SUBTRACT', mth(N, L, 'MULTIPLY', s.outputs[0], TAU / 1.9), mth(N, L, 'MULTIPLY', s.outputs[1], TAU * 2)))
    L.new(mix(N, L, rng(N, L, w, 0.2, 0.9, 0.0, 0.8), lin(c1), lin(c2)), b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.85; b.inputs["Specular IOR Level"].default_value = 0.2
    bump(N, L, b, mth(N, L, 'MULTIPLY', w, w2), 0.00008, 0.6); return m
def glass_mat(rough=0.03):
    """blown glass with a little film; the inner layers a touch duller, or their blurred glints break up into grains"""
    m, N, L, b = new_mat("bulb_glass"); P = obco(N); b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 1.47; b.inputs["Roughness"].default_value = rough
    b.inputs["Base Color"].default_value = (0.97, 0.95, 0.91, 1)
    d = N.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = lin("#8c867a"); mx = N.new("ShaderNodeMixShader")
    L.new(rng(N, L, noise(N, L, P, 420.0, 1.0, 0.65), 0.42, 0.72, 0.0008, 0.007), mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(d.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
def filament_mat():
    m, N, L, b = new_mat("filament"); N.remove(b); e = N.new("ShaderNodeEmission"); o = N.new("ShaderNodeObjectInfo"); L.new(o.outputs["Color"], e.inputs[0]); L.new(o.outputs["Alpha"], e.inputs[1])
    L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m

M = dict(
    ROD=metal("blackened_steel", "#232527", 0.46, "#4c4c4a", ok=0.5, oscale=700.0, burnt="#4a3826", dust=0.6, pits=0.00004),
    HUB=metal("turned_steel", "#464c54", 0.44, "#211f1d", ok=0.85, burnt=None, oscale=420.0, pits=0.00002, dust=0.55),
    EDGE=metal("worn_edge", "#8b8a86", 0.42, "#4a4641", dust=0.1),
    COP=metal("aged_copper", "#4a2d20", 0.48, "#1f1611", ok=0.9, burnt="#33261f", pits=0.000015),
    SOLDER=metal("solder", "#6a6d70", 0.46, "#413f3b", ok=0.6, oscale=520.0, pits=0.00009, bmp=0.00001, burnt="#4a3d2c"),
    COLLAR=metal("nickel_collar", "#6c6e70", 0.42, "#37322b", ok=0.7),
    GOLD=metal("gold_joint", "#d6a64a", 0.42, "#bd8c36", ok=0.35, var=0.04, dust=0.16, bmp=0.000004),
    GLASS=glass_mat(), GLASS2=glass_mat(0.14), FILA=filament_mat(), LEAD=plain("lead_wire", "#4a4744", 0.5, 1.0), STEM=plain("stem", "#5e5c56", 0.35),
    CLOTH=cloth("cotton_wire", "#1c1a17", "#4b4236"), CLOTH2=cloth("cotton_wire_green", "#151b18", "#35443b"),
    ENAM=coat("crackle_enamel", "#14191a", 0.45, grain=0.00006, gs=900.0, wear=None), BAKE=coat("bakelite", "#17100c", 0.34, grain=0, dust=0.3),
    BLACK=plain("black", "#050505", 0.7))
NAMES = list(M)

# ── a small mesh kit, in millimetres ─────────────────────────────────────────
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm, s.near, s.uv = [], [], [], [], [], []; s.T = Matrix.Identity(4)
    def add(s, verts, faces, mat, smooth=False, near=None, uv=None):
        n = len(s.v); s.v += [tuple(s.T @ Vector(p)) for p in verts]; s.near += near or [0.0] * len(verts); s.uv += uv or [(0, 0)] * len(verts)
        for i, f in enumerate(faces): s.f.append(tuple(k + n for k in f)); s.m.append(mat[i] if isinstance(mat, list) else mat); s.sm.append(smooth)
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.5, edge=None):
        lo, hi = (x0, y0, z0), (x1, y1, z1); vs, idx = [], {}
        for i in range(8):
            sg = [(i >> a) & 1 for a in range(3)]
            for ax in range(3): idx[i, ax] = len(vs); vs.append([(hi[a] if sg[a] else lo[a]) + (0 if a == ax else (-c if sg[a] else c)) for a in range(3)])
        fs, ms = [], []; e = edge or mat
        for ax in range(3):
            a, b = [q for q in range(3) if q != ax]
            for sd in (0, 1): q = [sd << ax, (sd << ax) | (1 << a), (sd << ax) | (1 << a) | (1 << b), (sd << ax) | (1 << b)]; fs.append([idx[k, ax] for k in q]); ms.append(mat)
            for sa in (0, 1):
                for sb in (0, 1): k = (sa << a) | (sb << b); k2 = k | (1 << ax); fs.append([idx[k, a], idx[k2, a], idx[k2, b], idx[k, b]]); ms.append(e)
        for i in range(8): fs.append([idx[i, 0], idx[i, 1], idx[i, 2]]); ms.append(e)
        s.add(vs, fs, ms)
    def lathe(s, prof, mat, seg=32, wob=None, near=0.0, soft=False, weld=False):
        """Turned part about z: prof = [(z, r)]; mat may be a list, one per band. soft: smooth along the profile too. wob(z, a): factor on r."""
        ring = lambda z, r: [(r * (wob(z, TAU * k / seg) if wob else 1) * math.cos(TAU * k / seg), r * (wob(z, TAU * k / seg) if wob else 1) * math.sin(TAU * k / seg), z) for k in range(seg)]
        q = [(k, (k + 1) % seg, (k + 1) % seg + seg, k + seg) for k in range(seg)]
        if weld:                                                  # one closed shell: the last ring is the first
            n = len(prof) - 1; s.add([p for z, r in prof[:-1] for p in ring(z, r)], [tuple(((a // seg + i) % n) * seg + a % seg for a in f) for i in range(n) for f in q], mat, True); return
        if soft: s.add([p for z, r in prof for p in ring(z, r)], [tuple(a + i * seg for a in f) for i in range(len(prof) - 1) for f in q], mat, True, [near] * seg * len(prof)); return
        for i in range(len(prof) - 1): s.add(ring(*prof[i]) + ring(*prof[i + 1]), q, mat[i] if isinstance(mat, list) else mat, True, [near] * 2 * seg)
    def tube(s, pts, r, mat, seg=12, near=None):
        """A round bar along points; r a number or a list; near: one value a point."""
        P = [Vector(p) for p in pts]; n = len(P); t = [(P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized() for i in range(n)]
        u = t[0].orthogonal().normalized(); vs, ne, uv = [], [], []; d = 0.0
        for i in range(n):
            u = (u - t[i] * u.dot(t[i])).normalized(); w = t[i].cross(u); R = r[i] if isinstance(r, list) else r; d += (P[i] - P[i - 1]).length if i else 0
            vs += [P[i] + R * (math.cos(TAU * k / seg) * u + math.sin(TAU * k / seg) * w) for k in range(seg + 1)]; ne += [near[i] if near else 0.0] * (seg + 1); uv += [(d, k / seg) for k in range(seg + 1)]
        g = seg + 1; s.add(vs, [(i * g + k, i * g + k + 1, (i + 1) * g + k + 1, (i + 1) * g + k) for i in range(n - 1) for k in range(seg)], mat, True, ne, uv)
        for a, c in ((0, 1), (n - 1, -1)): s.add(vs[a * g:a * g + seg], [tuple(range(seg))], mat, False, ne[a * g:a * g + seg])
    def obj(s, name, parent=None):
        me = bpy.data.meshes.new(name); me.from_pydata([tuple(c * MM for c in v) for v in s.v], [], s.f); used = sorted(set(s.m), key=NAMES.index)
        for k in used: me.materials.append(M[k])
        ix = {k: i for i, k in enumerate(used)}; me.polygons.foreach_set("material_index", [ix[k] for k in s.m]); me.polygons.foreach_set("use_smooth", s.sm)
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        at = me.attributes.new("near", 'FLOAT', 'POINT'); at.data.foreach_set("value", s.near)
        ul = me.uv_layers.new(name="UVMap"); li = [0] * len(me.loops); me.loops.foreach_get("vertex_index", li); ul.data.foreach_set("uv", [c for i in li for c in s.uv[i]])
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
        if parent: o.parent = parent
        return o

def frame_to(d, up=Vector((0, 0, 1))):
    """a rotation whose z looks along d"""
    d = d.normalized(); x = up.cross(d); x = x.normalized() if x.length > 1e-3 else Vector((1, 0, 0)); y = d.cross(x)
    return Matrix((x, y, d)).transposed().to_4x4()

# ── the network: three layers of points on nested spheres ────────────────────
C = Vector((0, 0, 122)); R1, R2, R3 = 86.0, 53.0, 26.0
def spread(n, seed, fixed=(), jit=0.0):
    """n points pushed apart over the unit sphere; the fixed ones stay; then knocked a little out of true"""
    g = random.Random(seed); P = [Vector(p).normalized() for p in fixed] + [Vector((g.gauss(0, 1), g.gauss(0, 1), g.gauss(0, 1))).normalized() for _ in range(n - len(fixed))]
    for it in range(260):
        Q = []
        for i, p in enumerate(P):
            if i < len(fixed): Q.append(p); continue
            F = Vector((0, 0, 0))
            for j, q in enumerate(P):
                if i != j: d = p - q; F += d / max(1e-3, d.length ** 3)
            Q.append((p + F * 0.9 / n).normalized())
        P = Q
    return [p if i < len(fixed) else (p + Vector((g.uniform(-jit, jit), g.uniform(-jit, jit), g.uniform(-jit, jit)))).normalized() for i, p in enumerate(P)]
def hull(P):
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in P]; bm.verts.index_update(); bmesh.ops.convex_hull(bm, input=vs); ix = {v: i for i, v in enumerate(vs)}
    E = sorted({tuple(sorted((ix[e.verts[0]], ix[e.verts[1]]))) for e in bm.edges}); bm.free(); return E
def thin_out(P, E, drop, seed, keep=3):
    """a network, not a dome: leave out some of the longest links, but every joint keeps at least `keep`"""
    g = random.Random(seed); E = list(E); deg = [sum(i in e for e in E) for i in range(len(P))]
    for e in sorted(E, key=lambda e: -(P[e[0]] - P[e[1]]).length * g.uniform(0.8, 1.2)):
        if drop <= 0: break
        if min(deg[e[0]], deg[e[1]]) > keep: E.remove(e); deg[e[0]] -= 1; deg[e[1]] -= 1; drop -= 1
    return E
HERO = Vector((0.36, -0.90, -0.16)).normalized()
P1 = spread(34, 11, fixed=((0, 0, -1), HERO), jit=0.07); P2 = spread(15, 5, jit=0.05); P3 = spread(7, 8, jit=0.03)
E1 = thin_out(P1, hull(P1), 20, 2); E2 = thin_out(P2, hull(P2), 7, 3); E3 = hull(P3)

rotor = bpy.data.objects.new("rotor", None); sc.collection.objects.link(rotor); rotor.location = C * MM
K, GK = Kit(), Kit(); rr = random.Random(21); BULBS = []
def arc(a, b, R, n=18, g=None):
    """a bar bent to the sphere between two joints, slightly out of true"""
    w = a.angle(b); bow = (g or rr).uniform(-0.8, 0.8); side = a.cross(b).normalized(); sb = rr.uniform(-0.7, 0.7)
    return [((math.sin((1 - t) * w) * a + math.sin(t * w) * b) / math.sin(w)) * (R + bow * math.sin(math.pi * t) ** 2) + side * sb * math.sin(TAU * t) for t in [i / n for i in range(n + 1)]]
def blob(g, amp=0.16):
    a = [(g.uniform(0, TAU), g.uniform(0.4, 1.0) * amp / k, k) for k in (1, 2, 3, 5)]
    return lambda z, t: 1 + sum(q * math.sin(k * t + p + z * 0.9) for p, q, k in a)
def joint(d, R, s, rods, gold=False, lamp=True, layer=0):
    """a turned joint at direction d: a short drum that takes the bars in its side, a neck, a screw collar and a bulb. rods: unit tangents."""
    F = Matrix.Translation(d * R) @ frame_to(d) @ Matrix.Rotation(rr.uniform(0, TAU), 4, 'Z') @ Matrix.Scale(s, 4); K.T = F
    h, e = ("GOLD", "GOLD") if gold else ("HUB", "EDGE")
    K.lathe([(-7.0, 0.01), (-7.0, 1.9), (-6.6, 2.3), (-4.8, 2.3), (-4.4, 2.8), (-4.0, 5.3), (-3.5, 5.8), (-1.0, 5.8), (-0.75, 5.5), (0.75, 5.5), (1.0, 5.8), (3.3, 5.8), (3.8, 5.3), (3.8, 4.2), (4.2, 3.7), (5.4, 3.7), (5.6, 3.4), (5.6, 0.01)],
            [h, e, h, h, h, e, h, h, h, h, h, e, h, h, h, h, h], seg=44)
    for q in range(2):                                            # two slotted screws in the top of the drum
        a = 1.1 + q * math.pi; K.T = F @ Matrix.Translation((4.72 * math.cos(a), 4.72 * math.sin(a), 3.75)) @ Matrix.Rotation(rr.uniform(0, 3), 4, 'Z')
        K.lathe([(0, 0.62), (0.35, 0.62), (0.45, 0.50), (0.45, 0.01)], "EDGE" if not gold else "GOLD", seg=12)
    for t in rods:                                                # the sleeve, the solder round it, the clamp screw
        K.T = Matrix.Translation(d * R) @ frame_to(t, d) @ Matrix.Scale(s, 4)
        K.lathe([(5.2, 2.15), (11.0, 2.15), (11.5, 1.8), (11.5, 1.0)], ["HUB", "EDGE", "HUB"], seg=20, near=0.5)
        w = blob(rr, 0.13); K.lathe([(5.0, 3.1), (5.5, 3.0), (5.9, 2.65), (6.4, 2.35), (7.0, 2.16), (7.2, 2.0)], "SOLDER", seg=20, wob=w, soft=True, near=0.25)
        w = blob(rr, 0.12); K.lathe([(11.1, 1.7), (11.5, 1.95), (12.0, 1.8), (12.7, 1.5), (13.6, 1.28), (14.0, 1.1)], "SOLDER", seg=16, wob=w, soft=True, near=0.8)
        K.T = K.T @ Matrix.Translation((0, 2.0, 8.9)) @ Matrix.Rotation(-math.pi / 2, 4, 'X'); K.lathe([(-0.2, 0.95), (0.9, 0.95), (1.1, 0.75), (1.1, 0.01)], ["HUB", "EDGE", "EDGE"], seg=14)
    if lamp:
        K.T = F; pr = [(5.5, 3.2)]
        for i in range(4): z = 5.7 + i * 0.75; pr += [(z, 3.2), (z + 0.2, 3.5), (z + 0.42, 3.5), (z + 0.62, 3.2)]                   # a screw thread
        K.lathe(pr + [(8.8, 3.75), (9.9, 3.75), (10.1, 3.5), (10.1, 2.6)], "COLLAR", seg=28)
        out = [(9.6, 2.9), (10.6, 3.0), (11.6, 3.5), (12.8, 4.25), (14.2, 4.75), (15.6, 4.85), (17.0, 4.55), (18.2, 3.85), (19.1, 2.85), (19.7, 1.95), (20.2, 1.25), (20.6, 0.85), (20.9, 0.5), (21.0, 0.02)]
        inn = [(19.6, 0.02), (19.45, 0.9), (18.8, 2.5), (17.95, 3.5), (16.9, 4.2), (15.6, 4.5), (14.2, 4.4), (12.9, 3.9), (11.7, 3.15), (10.7, 2.65), (9.6, 2.55)]
        GK.T = F; GK.lathe(out + inn + [(9.6, 2.9)], "GLASS" if layer == 2 and d.y < 0.15 else "GLASS2", seg=36, soft=True, weld=True)
        K.lathe([(9.6, 1.6), (11.0, 1.45), (11.9, 1.0), (12.3, 0.02)], "STEM", seg=14, soft=True)
        for sg in (-1, 1): K.tube([(sg * 0.6, 0, 11.4), (sg * 0.9, 0, 12.6), (sg * 2.35, 0, 14.6), (sg * 2.5, 0, 15.3)], 0.17, "LEAD", seg=6)
        fk = Kit(); fk.T = F; n, tr = 112, 8
        fk.tube([(-2.5 + 5.0 * i / n, 0.50 * math.cos(TAU * tr * i / n), 15.2 + 1.1 * math.sin(math.pi * i / n) + 0.50 * math.sin(TAU * tr * i / n)) for i in range(n + 1)], 0.14, "FILA", seg=5)
        o = fk.obj("filament", rotor); o.visible_shadow = False; o.visible_diffuse = False
        l = bpy.data.lights.new("bulb", 'POINT'); l.shadow_soft_size = 1.6 * s * MM; lo = bpy.data.objects.new("bulb", l); sc.collection.objects.link(lo); lo.parent = rotor
        lo.location = (F @ Vector((0, 0, 15.8))) * MM; lo.visible_camera = False; lo.visible_transmission = False
        ang = d.angle(Vector((0.3, -0.2, 1))) / math.pi; BULBS.append((o, l, layer, (0, 27, 54)[layer] + 15 * ang + rr.uniform(-2, 2), rr.uniform(0.88, 1.08), d))
def tangent(a, b): return (b - a * b.dot(a)).normalized()
def links(i, E, P): return [tangent(P[i], P[a if b == i else b]) for a, b in E if i in (a, b)]
for i, d in enumerate(P1): joint(d, R1, 1.0 if i else 1.15, links(i, E1, P1), gold=(i == 1), lamp=i > 0, layer=2)
for i, d in enumerate(P2): joint(d, R2, 0.84, links(i, E2, P2), layer=1)
for i, d in enumerate(P3): joint(d, R3, 0.66, links(i, E3, P3), layer=0)
K.T = Matrix.Identity(4)
for P, E, R, r, mat, s in ((P1, E1, R1, 1.25, "ROD", 1.0), (P2, E2, R2, 1.05, "COP", 0.84), (P3, E3, R3, 0.85, "ROD", 0.66)):
    for a, b in E:
        q = arc(P[a], P[b], R); tot = (q[-1] - q[0]).length; K.tube(q, r, mat, seg=14, near=[max(0.0, 1 - max(0.0, min(t, 1 - t) * tot - 12 * s) / 9) for t in [i / 18 for i in range(19)]])
        if R == R1 and rr.random() < 0.55:                        # a cotton-covered feed wire tied along the bar with binding wire
            sd = P[a].cross(P[b]).normalized() * rr.choice((-1, 1)); mm = "CLOTH" if rr.random() < 0.6 else "CLOTH2"; ph = rr.uniform(0, 6)
            K.tube([p * (1 - 0.0075) + sd * (1.5 + 0.35 * math.sin(ph + i * 0.9)) for i, p in enumerate(q)][3:-3], 0.72, mm, seg=10)
            for t in (5, 9, 13):
                c, ax = q[t], (q[t + 1] - q[t - 1]).normalized(); K.T = Matrix.Translation(c + sd * 0.75 - c.normalized() * 0.3) @ frame_to(ax, c.normalized())
                K.tube([(2.25 * math.cos(x * 0.5), 1.55 * math.sin(x * 0.5), -0.9 + 1.8 * x / 50) for x in range(51)], 0.24, "COP", seg=6); K.T = Matrix.Identity(4)
def spoke(a, b, r, mat, ca, cb):
    """a straight link between two layers, from under one joint to the side of the next"""
    d = (b - a).normalized(); o = d.orthogonal(); w = rr.uniform(-1.3, 1.3); q = [a.lerp(b, t) + o * w * math.sin(math.pi * t) for t in [i / 10 for i in range(11)]]; K.tube(q, r, mat, seg=12)
    for c, e in ((a, 1), (b, -1)): K.T = Matrix.Translation(c) @ frame_to(d * e); K.lathe([(-1.0, 1.9), (0.5, 1.95), (1.4, 1.6), (2.6, 1.15), (3.2, r * 0.9)], "SOLDER", seg=14, wob=blob(rr), soft=True); K.T = Matrix.Identity(4)
for i, d in enumerate(P1):
    if i == 0: continue
    for j in sorted(range(len(P2)), key=lambda j: (P2[j] - d).length)[:1 + (i % 3 == 1)]: spoke(d * (R1 - 6.8), P2[j] * R2 + (d * R1 - P2[j] * R2).normalized() * 5.2, 0.85, "COP", 0, 0)
for d in P2:
    j = min(range(len(P3)), key=lambda j: (P3[j] - d).length); spoke(d * (R2 - 5.6), P3[j] * R3 + (d * R2 - P3[j] * R3).normalized() * 4.2, 0.8, "COP", 0, 0)
for d in P3: spoke(d * (R3 - 4.4), d * 7.5, 0.9, "ROD", 0, 0)
# the core and the hollow spindle that carries the feed wires up from the base
K.lathe([(-9, 0.01), (-9, 5.2), (-8.2, 6.0), (-6, 6.0), (-5, 7.6), (-4, 8.2), (4, 8.2), (5, 7.6), (6, 6.0), (8.2, 6.0), (9, 5.2), (9, 0.01)], ["HUB", "EDGE", "HUB", "HUB", "EDGE", "HUB", "EDGE", "HUB", "HUB", "EDGE", "HUB"], seg=40)
K.lathe([(-R1 - 26, 3.1), (-8.5, 3.1)], "ROD", seg=28)
K.lathe([(-R1 - 7, 3.2), (-R1 - 7, 7.4), (-R1 - 7.7, 8.2), (-R1 - 13.5, 8.2), (-R1 - 14.2, 7.4), (-R1 - 14.2, 3.0)], ["HUB", "EDGE", "HUB", "EDGE", "HUB"], seg=40)   # split clamp under the lowest joint
K.T = Matrix.Translation((0, -8.0, -R1 - 10.6)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); K.lathe([(-0.5, 2.3), (2.4, 2.3), (2.8, 1.9), (2.8, 1.1), (1.6, 1.1), (1.6, 0.01)], ["HUB", "EDGE", "EDGE", "BLACK", "BLACK"], seg=24); K.T = Matrix.Identity(4)
lattice = K.obj("lattice", rotor); glass = GK.obj("glass", rotor); glass.visible_shadow = False; glass.visible_diffuse = False

# ── the base: a cast motor housing with two binding posts ────────────────────
B = Kit()
B.lathe([(0, 54), (0.8, 55), (5.5, 55), (6.6, 54), (7.4, 51), (9.5, 47), (13, 44.5), (15, 43.5), (15.6, 42.5), (15.6, 21)], ["ENAM"] * 9, seg=96)
B.lathe([(15.4, 22.6), (17.6, 22.6), (18.4, 21.8), (18.4, 12.0), (19.2, 11.0), (21.8, 11.0), (22.5, 10.3), (22.5, 3.0)], ["HUB", "EDGE", "HUB", "HUB", "HUB", "EDGE", "HUB"], seg=72)
for i in range(6):
    a = TAU * (i + 0.35) / 6; B.T = Matrix.Translation((33 * math.cos(a), 33 * math.sin(a), 15.6)) @ Matrix.Rotation(a * 3, 4, 'Z')
    B.lathe([(0, 3.1), (1.6, 3.1), (2.1, 2.6), (2.1, 0.01)], ["HUB", "EDGE", "HUB"], seg=24); B.box(-2.4, 2.4, -0.35, 0.35, 2.0, 2.14, "BLACK", c=0.02)
POSTS = [(47.5, -17.0), (49.5, -6.0)]
for x, y in POSTS:
    B.T = Matrix.Translation((x, y, 6.8)); B.lathe([(0, 4.2), (3.0, 4.2), (3.4, 3.8), (3.4, 1.4), (5.6, 1.4), (5.6, 3.9), (6.2, 4.3), (11.0, 4.3), (11.8, 3.6), (11.8, 0.01)], ["BAKE", "BAKE", "BAKE", "COLLAR", "BAKE", "BAKE", "BAKE", "BAKE", "BAKE"], seg=24)
B.T = Matrix.Identity(4); base = B.obj("base")
def smoothpath(P, n=90):
    P = [Vector(p) for p in P]; o = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for k in range(n // (len(P) - 1)): t = k / (n // (len(P) - 1)); o.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return o + [P[-1]]
W_ = Kit()
W_.tube(smoothpath([(47.5, -19, 11.3), (56, -24, 9), (68, -24, 2.2), (90, -6, 1.9), (101, 46, 1.9), (128, 120, 1.9), (200, 190, 1.9), (330, 230, 1.9)]), 1.7, "CLOTH", seg=16)
W_.tube(smoothpath([(51, -7, 11.3), (59, -8, 8), (70, -12, 2.2), (84, 6, 1.9), (92, 52, 1.9), (112, 130, 1.9), (190, 205, 1.9), (330, 250, 1.9)]), 1.7, "CLOTH2", seg=16)
g = random.Random(5)
for x, y, n in ((74, -46, 9), (-64, -58, 7), (58, -58, 12), (96, -34, 6)):          # cut ends of wire left on the bench
    a = g.uniform(0, 6); W_.tube([(x + n * t * math.cos(a) + 1.2 * math.sin(3 * t), y + n * t * math.sin(a), 0.75) for t in (0, 0.25, 0.5, 0.75, 1)], 0.7, g.choice(("COP", "SOLDER")), seg=8)
W_.T = Matrix.Translation((132, 34, 0))                            # a reel of the copper wire it was made from
W_.lathe([(0, 5), (0, 17.5), (0.8, 18.5), (2.6, 18.5), (3.4, 17.5), (3.4, 9)], "BAKE", seg=48); W_.lathe([(25.6, 9), (25.6, 17.5), (26.4, 18.5), (28.2, 18.5), (29, 17.5), (29, 5.5), (24, 5.5)], "BAKE", seg=48)
W_.tube([((14.2 + 0.5 * math.sin(i * 0.05)) * math.cos(i * TAU / 24), (14.2 + 0.5 * math.sin(i * 0.05)) * math.sin(i * TAU / 24), 4.2 + 20.6 * i / 408) for i in range(409)], 0.62, "COP", seg=8); W_.T = Matrix.Identity(4)
W_.obj("wires")

# ── the bench and the room ───────────────────────────────────────────────────
def bench_mat():
    """an old steel bench plate: dark mill scale worn through in places, wiped oil, long scratches, dust"""
    m, N, L, b = new_mat("bench"); P = obco(N); big = noise(N, L, P, 22.0, 3.0, 0.62); fine = noise(N, L, P, 260.0, 1.0, 0.6)
    sc_ = None
    for ang, s in ((0.3, 1.0), (-0.9, 1.3), (1.2, 0.8)):
        mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, ang); mp.inputs["Scale"].default_value = (6 * s, 420 * s, 1); L.new(P, mp.inputs[0])
        q = rng(N, L, noise(N, L, mp.outputs[0], 1.0, 1.0), 0.70, 0.76, 0.0, 1.0); sc_ = q if sc_ is None else mth(N, L, 'MAXIMUM', sc_, q)
    sc_ = mth(N, L, 'MULTIPLY', sc_, rng(N, L, big, 0.4, 0.6, 0.15, 0.8))
    c = mix(N, L, rng(N, L, big, 0.44, 0.64, 0.0, 1.0), lin("#191b1d"), lin("#3a342c")); c = mix(N, L, mth(N, L, 'MULTIPLY', sc_, 0.5), c, lin("#77736b"))
    L.new(mix(N, L, dust_on(N, L, P, 0.28), c, lin("#8a857c")), b.inputs["Base Color"]); b.inputs["Metallic"].default_value = 0.35; b.inputs["Specular IOR Level"].default_value = 0.4
    L.new(mth(N, L, 'ADD', rng(N, L, big, 0.35, 0.65, 0.42, 0.54), rng(N, L, fine, 0.3, 0.7, -0.04, 0.05)), b.inputs["Roughness"]); bump(N, L, b, fine, 0.00003, 0.5); return m
M.update(BENCH=bench_mat(), WALL=coat("wall", "#1b2124", 0.7, grain=0, ws=9.0), SHELF=coat("shelf", "#1d1712", 0.5, ws=30.0), CASE=coat("vice_paint", "#0f1515", 0.45, grain=0),
    PANE=plain("pane", "#000000", 0.5), JAR=plain("jar", "#3f4a47", 0.2, 0.0), BOXA=coat("box_a", "#3a2f22", 0.7), BOXB=coat("box_b", "#26302f", 0.6)); NAMES = list(M)
def dusk():
    """last daylight behind old glass: brighter low down, uneven, never a flat square"""
    m = M["PANE"]; N, L = m.node_tree.nodes, m.node_tree.links; P = obco(N); s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0])
    v = mth(N, L, 'MULTIPLY', rng(N, L, s.outputs[2], 0.07, 0.30, 0.20, 0.075), rng(N, L, noise(N, L, P, 7.0, 2.0), 0.3, 0.7, 0.45, 1.25)); L.new(v, N["Principled BSDF"].inputs["Emission Strength"])
dusk(); pn = M["PANE"].node_tree.nodes["Principled BSDF"]; pn.inputs["Emission Color"].default_value = (0.30, 0.52, 0.80, 1); pn.inputs["Emission Strength"].default_value = 0.17; M["PANE"].cycles.emission_sampling = 'NONE'
R_ = Kit(); R_.box(-700, 800, -260, 560, -40, 0, "BENCH", c=2.0); R_.obj("bench")
R_ = Kit()
# a bench vice, far left; wall, shelf with boxes and jars; a window with steel bars
R_.T = Matrix.Translation((-230, 290, 0)) @ Matrix.Rotation(0.5, 4, 'Z'); R_.box(-45, 45, -50, 60, 0, 26, "CASE", c=4); R_.box(-55, 55, -58, -36, 22, 96, "CASE", c=5); R_.box(-55, 55, -14, 10, 22, 96, "CASE", c=5); R_.box(-52, 52, -36, -33, 66, 96, "EDGE", c=1); R_.box(-16, 16, 10, 90, 40, 72, "CASE", c=5)
R_.T = Matrix.Translation((0, -58, 50)) @ Matrix.Identity(4); R_.T = Matrix.Translation((-230, 290, 0)) @ Matrix.Rotation(0.5, 4, 'Z') @ Matrix.Translation((0, -100, 48)) @ Matrix.Rotation(-math.pi / 2, 4, 'X'); R_.lathe([(0, 9), (45, 9)], "HUB", seg=24); R_.T = R_.T @ Matrix.Translation((0, 0, 6)) @ Matrix.Rotation(1.1, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'Y'); R_.lathe([(-60, 5), (60, 5)], "EDGE", seg=16)
R_.T = Matrix.Identity(4)
YW = 760; R_.box(-900, 1000, YW, YW + 20, -300, 900, "WALL", c=0.1); R_.box(-900, 20, YW - 130, YW, 86, 102, "SHELF", c=1.5)
g = random.Random(12); x = -520
while x < -30:
    w, h = g.uniform(45, 95), g.uniform(60, 140); kd = g.choice(("BOXA", "BOXB", "JAR", "CASE"))
    if kd == "JAR": R_.T = Matrix.Translation((x + w / 2, YW - 70, 102)); r = min(w, 70) / 2; R_.lathe([(0, r), (h * 0.7, r), (h * 0.8, r * 0.7), (h * 0.8, r * 0.78), (h * 0.95, r * 0.78), (h * 0.95, 0.01)], ["JAR", "JAR", "BLACK", "BLACK", "BLACK"], seg=28); R_.T = Matrix.Identity(4)
    else: R_.box(x, x + w, YW - 115, YW - 20, 102, 102 + h, kd, c=2)
    x += w + g.uniform(4, 30)
for i in range(3):
    for j in range(3): R_.box(70 + 92 * i, 136 + 92 * i, YW - 3, YW - 1, 70 + 102 * j, 144 + 102 * j, "PANE", c=0.2)
R_.obj("room")

# ── camera ───────────────────────────────────────────────────────────────────
AIM, CAM, FNUM, LENS = Vector((25, 0, 75)), Vector((50, -486, 87)), 8.0, 80
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01; cam.lens = LENS; cam.dof.aperture_fstop = FNUM
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
def cam_at(f):
    ph = TAU * (f - 1) / NF; loc = CAM + Vector((15 * math.sin(ph + 0.7), 9 * (0.5 - 0.5 * math.cos(ph)), 4.0 * math.cos(ph + 0.3))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    foc = C + HERO * (R1 + 6) ; return loc * MM, rot.to_euler(), (foc - loc).dot(rot @ Vector((0, 0, -1))) * MM

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM; o.visible_camera = False; o.visible_transmission = False
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.86, 0.69), 1.7, 90, (-330, -210, 330), (10, -40, 110), sy=60, spread=70)          # a bench lamp, out of shot, upper left: raking
area("window", (0.50, 0.73, 1.0), 7.0, 300, (300, 330, 330), (0, 0, 90), sy=300)                       # cool, from the window side, behind at the right
area("room", (0.62, 0.78, 1.0), 2.2, 300, (120, 300, 560), (-60, 740, 180), sy=200)                     # what is left of the daylight on the wall
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.009, 0.0115, 0.014, 1.0)
BULB_W, BULB_E = 0.046, 26.0
def lamps_at(f):
    for o, l, layer, delay, k, d in BULBS:
        c, p = heat(level_at(f, delay)); p *= k; g = (1.5, 1.3, 1.0)[layer]
        l.color = c; l.energy = BULB_W * p * g; o.color = (*c, BULB_E * p * (0.85 if d.y < -0.55 and layer == 2 else 0.15))      # those out of focus are kept down: no bright discs

if A.loop_only:
    print("turn", turn_at(301) - turn_at(1), "cam", (cam_at(301)[0] - cam_at(1)[0]).length, "level", max(abs(level_at(301, b[3]) - level_at(1, b[3])) for b in BULBS))
    print("largest level step", max(abs(level_at(f + 1, b[3]) - level_at(f, b[3])) for b in BULBS for f in range(1, 301)), "mean level by frame", [(f, round(sum(level_at(f, b[3]) for b in BULBS) / len(BULBS), 2)) for f in range(1, 101, 9)])
    print("joints", len(P1), len(P2), len(P3), "links", len(E1), len(E2), len(E3), "bulbs", len(BULBS), "faces", len(lattice.data.polygons)); raise SystemExit(0)
prev = None; rotor.rotation_mode = 'XYZ'
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; cam.dof.keyframe_insert("focus_distance", frame=f); co.keyframe_insert("rotation_euler", frame=f); co.keyframe_insert("location", frame=f)
    rotor.rotation_euler = (0, 0, turn_at(f)); rotor.keyframe_insert("rotation_euler", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
# no light tree: with 55 lamps that change and turn, Cycles regroups it at a few frames and the soft glow takes a small step there. Without it a
# lamp's sample is worth more, so the direct clamp is high: at 8 it cut the bright glints and the metal went flat.
cy.samples = A.samples; cy.sample_clamp_indirect = 4.0; cy.sample_clamp_direct = 400.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.14; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 6; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 6; cy.transparent_max_bounces = 4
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
    sc.frame_set(f); lamps_at(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); c0 = time.process_time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  (cpu %.0f s)  %dx%d samples=%d" % (f, time.time() - t0, time.process_time() - c0, W, H, A.samples), flush=True)
