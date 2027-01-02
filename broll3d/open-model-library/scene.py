"""open-model-library, Blender Cycles: an old motor-driven rotary archive (paternoster shelving) in a dark record office. Its oak and steel
shelves carry cast-glass blocks, each with its own small wire model inside, slowly upward past a wide open front with no doors and no glass.
One block has been taken out and stands on the oak counter in front, close to the lens: the hero.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Everything is a pure function of the frame number:
  - the chain drive (rise_at) lifts the front shelves evenly by exactly three shelves a loop and lowers the rear ones by the same; there are
    three shelf designs, so frame 301 is frame 1. The chain has 18 links in that distance (wide and narrow ones take turns, so the number is even): 1.14 mm a frame against a link of 19 mm;
  - the camera, on a small closed ellipse (cam_at).
Gold appears once: the brass model inside the hero block.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check the loop and stop.

Authored in millimetres, built in metres. Counter top z = 0; machine front y = 0; the lens is at -y, -x. No logos, digits or letters.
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
P_, LINK, NS = 114.0, 19.0, 3                    # shelf spacing, chain link, number of different shelves
def rise_at(f): return NS * P_ * (f - 1) / NF

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

HX, HY, HW, HH, HROT = -22.0, -104.0, 86.0, 100.0, math.radians(-7)          # the hero block: place, size, turn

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
def oak(name, c1, c2, c3, rough, counter=False):
    """old oiled oak: long straight grain along x, pores, a few fine scratches. The lens looks along the counter at 4 degrees, so across the
    grain only streaks of 5 mm and more survive; nothing in it is as wide as it is long, or it turns into clouds. counter: also a darker, worn
    front edge and dust round the block. The object's alpha is the tone of the board"""
    m, N, L, b = new_mat(name); P = obco(N)
    def st(sx, sy, sz, rz=0.0):
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (sx, sy, sz); mp.inputs["Rotation"].default_value = (0, 0, rz); L.new(P, mp.inputs[0]); return mp.outputs[0]
    broad = noise(N, L, st(0.9, 55, 60), 1.0, 2.0, 0.5); band = noise(N, L, st(1.6, 170, 260), 1.0, 2.0, 0.6); fibre = noise(N, L, st(9, 900, 1100), 1.0, 1.0, 0.6); pore = noise(N, L, st(34, 620, 1500), 1.0, 1.0)
    c = mix(N, L, rng(N, L, broad, 0.38, 0.62, 0.0, 1.0), lin(c1), lin(c2)); c = mix(N, L, rng(N, L, band, 0.50, 0.66, 0.0, 0.85), c, lin(c3)); c = mix(N, L, rng(N, L, fibre, 0.35, 0.7, 0.0, 0.35), c, lin(c3))
    pf = rng(N, L, pore, 0.62, 0.72, 0.0, 0.75); c = mix(N, L, pf, c, lin("#080503")); s_ = None
    for ang, k in ((0.10, 1.0), (-0.16, 1.3), (0.55, 0.8)):
        q = rng(N, L, noise(N, L, st(7 * k, 420 * k, 1, ang), 1.0, 0.0), 0.79, 0.82, 0.0, 1.0); s_ = q if s_ is None else mth(N, L, 'MAXIMUM', s_, q)
    c = mix(N, L, mth(N, L, 'MULTIPLY', s_, 0.45), c, lin("#75614a")); ro = rng(N, L, band, 0.3, 0.7, rough - 0.04, rough + 0.06); du = dust_on(N, L, P, 0.10)
    tone = N.new("ShaderNodeMix"); tone.data_type = 'RGBA'; tone.blend_type = 'MULTIPLY'; tone.inputs[0].default_value = 1.0; al = N.new("ShaderNodeObjectInfo").outputs["Alpha"]; cc = N.new("ShaderNodeCombineColor")
    for i in range(3): L.new(al, cc.inputs[i])
    L.new(c, tone.inputs[6]); L.new(cc.outputs[0], tone.inputs[7]); c = tone.outputs[2]
    if counter:
        w = N.new("ShaderNodeSeparateXYZ"); W_ = N.new("ShaderNodeNewGeometry").outputs["Position"]; L.new(W_, w.inputs[0])
        e = rng(N, L, mth(N, L, 'ADD', w.outputs[1], mth(N, L, 'MULTIPLY', noise(N, L, st(7, 60, 60), 1.0, 2.0), 0.022)), -0.197, -0.176, 0.72, 0.0); c = mix(N, L, e, c, lin("#0f0905"))      # handled for years: dark, smoother
        v = N.new("ShaderNodeVectorMath"); v.operation = 'DISTANCE'; L.new(W_, v.inputs[0]); v.inputs[1].default_value = (HX * MM, HY * MM, 0)
        ring = rng(N, L, v.outputs["Value"], 0.056, 0.100, 1.0, 0.0); sp = rng(N, L, noise(N, L, st(1500, 1500, 1500), 1.0, 1.0), 0.45, 0.72, 0.25, 0.85); du = mth(N, L, 'MAXIMUM', du, mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', ring, sp), 0.24))
    L.new(mix(N, L, du, c, lin("#8a8378")), b.inputs["Base Color"]); b.inputs["Specular IOR Level"].default_value = 0.16; L.new(ro, b.inputs["Roughness"])
    n1 = bump(N, L, b, fibre, 0.00005, 0.4); bump(N, L, b, mth(N, L, 'SUBTRACT', 1.0, mth(N, L, 'MAXIMUM', pf, mth(N, L, 'MULTIPLY', s_, 0.5))), 0.00012, 0.5, prev=n1); return m
def glass(name, tint, rough, film=1.0, wave=0.00025):
    """thick cast glass: slightly uneven faces, dust on top, broad faint smears. Shadow rays go straight through, tinted, so that lamp light
    reaches the model inside and the board below without caustics"""
    m, N, L, b = new_mat(name); P = obco(N); b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 1.49
    b.inputs["Base Color"].default_value = (*tint, 1); big = noise(N, L, P, 38.0, 2.0, 0.6); L.new(rng(N, L, big, 0.40, 0.70, rough, rough + 0.10 * film), b.inputs["Roughness"])
    bump(N, L, b, noise(N, L, P, 30.0, 0.0), wave, 0.5)
    sp = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeNewGeometry").outputs["Normal"], sp.inputs[0]); up = rng(N, L, sp.outputs[2], 0.3, 0.95, 0.0, 1.0)
    d1 = mth(N, L, 'ADD', rng(N, L, noise(N, L, P, 1500.0, 0.0), 0.58, 0.74, 0.0, 0.5), rng(N, L, noise(N, L, P, 60.0, 3.0), 0.35, 0.70, 0.04, 0.34))
    dust = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', d1, up), rng(N, L, noise(N, L, P, 90.0, 4.0, 0.7), 0.50, 0.80, 0.004 * film, 0.07 * film))
    d = N.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = lin("#8c8477"); mx = N.new("ShaderNodeMixShader"); L.new(dust, mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(d.outputs[0], mx.inputs[2])
    t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (*[v * 0.86 for v in tint], 1); m2 = N.new("ShaderNodeMixShader"); L.new(N.new("ShaderNodeLightPath").outputs["Is Shadow Ray"], m2.inputs[0]); L.new(mx.outputs[0], m2.inputs[1]); L.new(t.outputs[0], m2.inputs[2])
    L.new(m2.outputs[0], N["Material Output"].inputs[0]); return m
def sky():
    m, N, L, b = new_mat("pane"); P = obco(N); b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = (0.34, 0.55, 0.80, 1)
    L.new(rng(N, L, noise(N, L, P, 3.0, 2.0), 0.3, 0.7, 0.10, 0.24), b.inputs["Emission Strength"]); m.cycles.emission_sampling = 'NONE'; return m

M = dict(
    OAK=oak("counter_oak", "#2b1d12", "#48331f", "#150d07", 0.60, counter=True), OAKS=oak("shelf_oak", "#2a1c12", "#3c2919", "#150d08", 0.55),
    FRAME=coat("machine_paint", "#1d2624", 0.46, grain=0.00003, gs=700.0, wear="#3f3e39", ws=26.0, dust=0.3), FEDGE=metal("paint_worn_edge", "#34332f", 0.54, "#2b2a27", ok=0.9, oscale=90.0, dust=0.1),
    STEEL=metal("dark_steel", "#34383b", 0.46, "#1f1d1b", ok=0.8, oscale=120.0, dust=0.3, pits=0.00002), EDGE=metal("worn_edge", "#85827c", 0.45, "#4a4641", dust=0.1),
    CAP=metal("corner_steel", "#2b2d2f", 0.63, "#1d1a17", ok=0.95, oscale=120.0, gs=900.0, dust=0.30, burnt="#2b2926", pits=0.00003), CAPE=metal("corner_steel_rubbed", "#3a3936", 0.56, "#2c2926", ok=0.9, oscale=150.0, dust=0.15), CHAIN=metal("oiled_chain", "#3a3835", 0.46, "#15120f", ok=0.9, oscale=300.0, dust=0.1),
    MILL=metal("milled_steel", "#4a4e52", 0.46, "#3a3937", ok=0.6, grain=(1, 9, 1), gs=500.0), MILL2=metal("blued_steel", "#2f363d", 0.46, "#1b1c1e", ok=0.8), MILL3=coat("anodised", "#1a2226", 0.42, wear="#4c4f50", ws=60.0),
    BRASS=metal("brass_model", "#cfaa62", 0.33, "#b8924c", ok=0.25, oscale=60.0, var=0.015, dust=0.0, bmp=0.000003), WIRE=metal("tinned_wire", "#8a8d90", 0.44, "#55524d", ok=0.5, dust=0), WIRE2=metal("copper_wire", "#40332b", 0.50, "#2a1d17", ok=0.6, dust=0), WIRE3=metal("black_wire", "#3b3e42", 0.46, "#222222", ok=0.3, dust=0),
    GLASSH=glass("hero_glass", (0.84, 0.845, 0.79), 0.045, 1.3, wave=0.0009), GCLEAR=glass("clear_glass", (0.86, 0.90, 0.88), 0.05, 0.3), GSMOKE=glass("smoked_glass", (0.60, 0.54, 0.47), 0.05, 0.3), GGREEN=glass("bottle_glass", (0.50, 0.59, 0.52), 0.05, 0.3), GGREY=glass("grey_glass", (0.52, 0.58, 0.62), 0.05, 0.3),
    CARD=coat("card", "#12100c", 0.8, grain=0, dust=0.1), INK=plain("ink", "#040302", 0.8), BLACK=plain("black", "#050505", 0.7), PANE=sky(), WALL=coat("wall", "#1c2224", 0.75, grain=0, ws=3.0, wear="#2b302f"),
    LABEL=coat("box_label", "#37332a", 0.8, grain=0, ws=12.0), DOOR=coat("door_paint", "#1f2a2b", 0.6, grain=0, ws=8.0, wear="#2b3535"), RACK=coat("standing_rack", "#171a19", 0.8, grain=0, ws=8.0, spec=0.15, dust=0.1), BOXA=coat("box_a", "#33291d", 0.75, ws=12.0), BOXB=coat("box_b", "#1e2827", 0.7, ws=12.0), BOXC=coat("box_c", "#2a1a16", 0.7, ws=12.0), FLOOR=coat("floor", "#15181a", 0.42, grain=0, ws=5.0))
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

# ── blocks: cast glass in steel corners, each with its own model inside ──────
GLASS_R, CAPT = 2.6, 1.5
def bm_box(hx, hy, hz, r, seg=5):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0); bmesh.ops.scale(bm, vec=(hx, hy, hz), verts=bm.verts)
    if r: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=r, segments=seg, profile=0.5, affect='EDGES')
    return bm
def tmp(bm, name="t"):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
def boolean(a, b, op):
    md = a.modifiers.new("b", 'BOOLEAN'); md.operation = op; md.object = b; md.solver = 'EXACT'
def bake(o, drop=()):
    """the mesh after its modifiers, as vertices and faces"""
    bpy.context.view_layer.update(); ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); me = bpy.data.meshes.new_from_object(ev); v = [tuple(p.co) for p in me.vertices]; f = [tuple(p.vertices) for p in me.polygons]; big = [p.area for p in me.polygons]
    for q in (o, *drop): bpy.data.objects.remove(q, do_unlink=True)
    bpy.data.meshes.remove(me); return v, f, big
def make_cap(cut):
    """a pressed steel corner, the kind on a flight case: three triangles folded round the corner at the origin (+,+,+)"""
    o = tmp(bm_box(30, 30, 30, GLASS_R + CAPT)); o.data.transform(Matrix.Translation((-30 + CAPT,) * 3)); i = tmp(bm_box(30, 30, 30, GLASS_R)); i.data.transform(Matrix.Translation((-30.02,) * 3))
    c = tmp(bm_box(60, 60, 60, 0)); R = Vector((1, 1, 1)).normalized().to_track_quat('Z', 'X').to_matrix().to_4x4(); c.data.transform(Matrix.Translation(Vector((1, 1, 1)).normalized() * (60 - cut / math.sqrt(3))) @ R)
    boolean(o, i, 'DIFFERENCE'); boolean(o, c, 'INTERSECT'); b = o.modifiers.new("v", 'BEVEL'); b.width = 0.35; b.segments = 2; b.limit_method = 'ANGLE'; b.angle_limit = math.radians(40); return bake(o, (i, c))
CAPM = make_cap(25.0)
def fine(v, f, lim=2.2):
    """the same skin in small triangles, so that it can be bent and rubbed"""
    bm = bmesh.new(); q = [bm.verts.new(p) for p in v]
    for t in f:
        try: bm.faces.new([q[i] for i in t])
        except ValueError: pass
    for _ in range(6):
        bmesh.ops.triangulate(bm, faces=bm.faces[:]); e = [e for e in bm.edges if e.calc_length() > lim]
        if not e: break
        bmesh.ops.subdivide_edges(bm, edges=e, cuts=1)
    bmesh.ops.triangulate(bm, faces=bm.faces[:]); bm.verts.index_update(); out = [tuple(p.co) for p in bm.verts], [tuple(p.index for p in t.verts) for t in bm.faces]; bm.free(); return out
CAPH = fine(*CAPM[:2])
def lip(cut, out=0.0, n=7):
    """the line where the corner's cut edge runs: straight across each face and round each fold (a closed loop in one plane)"""
    R, c = GLASS_R + CAPT + out, -GLASS_R; A = [(c + R * math.sin(a), c + R * math.cos(a)) for a in [math.pi / 2 * i / n for i in range(n + 1)]]; q = []
    for k in range(3):                                            # fold between axes k and k+1, running along k+2
        for a, b in A: p = [0, 0, 0]; p[k], p[(k + 1) % 3] = b, a; p[(k + 2) % 3] = -cut - a - b; q.append(Vector(p))
    q2 = []
    for i, p in enumerate(q):
        e = q[(i + 1) % len(q)]; m = 10 if (p - e).length > 6 else 1; q2 += [p.lerp(e, j / m) for j in range(m)]
    return q2 + [q2[0]]
def caps(K, hx, hy, hz, mat="CAP", s=1.0, hero=False):
    T0 = K.T.copy(); v, f, _ = CAPM
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                S = Matrix.Diagonal((sx * s, sy * s, sz * s, 1)); K.T = T0 @ Matrix.Translation((sx * hx, sy * hy, sz * hz)) @ S; 
                if not hero: K.add(v, f, mat, True, [0.5] * len(v))
                else:                                             # sprung a little off the glass at its edge, dented, rubbed on the folds
                    vh, fh = CAPH; ph = [rr.uniform(0, 6) for _ in range(3)]; am = [rr.uniform(0.15, 0.75) for _ in range(3)]
                    def warp(p):
                        p = Vector(p); ax = max(range(3), key=lambda a: p[a]); d = min(1.0, max(0.0, (-p[(ax + 1) % 3] - p[(ax + 2) % 3]) / 27)); p[ax] += am[ax] * d ** 3 + 0.16 * d * math.sin(0.33 * p[(ax + 1) % 3] + ph[ax]) * math.sin(0.29 * p[(ax + 2) % 3] + ph[ax]); return p
                    def rub(p): h = sorted(p); return max(0.0, min(1.0, 1 + (h[1] + 1.0) / 4.5))
                    K.add([warp(p) for p in vh], fh, mat, True, [rub(p) for p in vh]); K.tube([warp(p) for p in lip(24.6, 0.05)], 0.95, mat, seg=12, near=[0.75] * len(lip(24.6))); K.tube([warp(p) for p in lip(20.4, -0.25)], 0.62, mat, seg=10, near=[0.45] * len(lip(20.4)))      # the rolled lip, and a pressed bead inside it
                for ax in range(3):                                # a dome-headed screw in each triangle
                    p = [-6.6 * s] * 3; p[ax] = (CAPT - 0.1) * s; n = [0, 0, 0]; n[ax] = 1; q = Vector((sx * (hx + p[0]), sy * (hy + p[1]), sz * (hz + p[2])))
                    K.T = T0 @ Matrix.Translation(q) @ frame_to(Vector([n[i] * (sx, sy, sz)[i] for i in range(3)])) @ Matrix.Rotation(rr.uniform(0, 3), 4, 'Z') @ Matrix.Scale(s, 4)
                    K.lathe([(0, 2.1), (0.45, 2.1), (0.95, 1.6), (1.2, 0.8), (1.25, 0.01)], ["CAP"] * 4, seg=16); K.box(-1.5, 1.5, -0.22, 0.22, 1.1, 1.28, "BLACK", c=0.02)
    K.T = T0
rr = random.Random(8)
def bead(K, p, r, mat, seg=14):
    T0 = K.T.copy(); K.T = T0 @ Matrix.Translation(p); n = 8; K.lathe([(-r * math.cos(math.pi * i / n), max(0.01, r * math.sin(math.pi * i / n))) for i in range(n + 1)], mat, seg=seg, soft=True); K.T = T0
def near_edges(P, k, lim=1e9):
    E = set()
    for i, p in enumerate(P):
        for j in sorted(range(len(P)), key=lambda j: (P[j] - p).length)[1:k + 1]:
            if (P[j] - p).length < lim: E.add((min(i, j), max(i, j)))
    return sorted(E)
def model(kind, g):
    """points and links of a small wire model inside a unit box (-1..1)"""
    if kind == "layers":                                          # layers of points, each joined to the next: narrow, wide, narrow
        P, lay = [], []
        for l, (n, r) in enumerate(((4, 0.42), (8, 0.82), (11, 0.95), (8, 0.74), (3, 0.30))):
            row = []
            for i in range(n):
                inner = n >= 8 and i % 4 == 3; a = TAU * (i + 0.5 * (l % 2)) / n + 0.35 * l + g.uniform(-0.10, 0.10); q = r * (0.38 if inner else 1.0)
                row.append(len(P)); P.append(Vector((q * math.cos(a), q * math.sin(a), -0.92 + 0.46 * l + g.uniform(-0.04, 0.04))))
            lay.append(row)
        E = set()
        for a, b in zip(lay, lay[1:]):
            for i in a:
                for j in sorted(b, key=lambda j: (P[j] - P[i]).length)[:3]: E.add((i, j))
            for j in b:
                for i in sorted(a, key=lambda i: (P[j] - P[i]).length)[:2]: E.add((i, j))
        return P, sorted(E)
    if kind == "ball": P = [Vector((math.sqrt(1 - z * z) * math.cos(2.4 * i), math.sqrt(1 - z * z) * math.sin(2.4 * i), z)) * 0.92 for i, z in enumerate([1 - 2 * (i + 0.5) / 26 for i in range(26)])]; return P, near_edges(P, 4)
    if kind == "helix":
        P = [Vector((0.72 * math.cos(0.62 * i + s), 0.72 * math.sin(0.62 * i + s), -0.95 + 1.9 * i / 15)) for s in (0, math.pi) for i in range(16)]; return P, [(i, i + 1) for i in range(31) if i != 15] + [(i, i + 16) for i in range(0, 16)]
    if kind == "cubic":
        r = (-0.8, 0.0, 0.8); P = [Vector((x, y, z)) for x in r for y in r for z in (-0.9, -0.3, 0.3, 0.9)]; P = [Matrix.Rotation(0.45 * p.z, 3, 'Z') @ p * 0.9 for p in P]; return P, near_edges(P, 5, 0.85)
    if kind == "tree":
        P, E = [Vector((0, 0, -0.95))], []
        def grow(i, d, l, n):
            if n == 0: return
            for s in range(3 if n == 3 else 2):
                e = (d + Vector((g.uniform(-1, 1), g.uniform(-1, 1), g.uniform(-0.1, 0.5))) * 0.75).normalized(); q = P[i] + e * l; q = Vector([max(-0.92, min(0.92, c)) for c in q]); P.append(q); E.append((i, len(P) - 1)); grow(len(P) - 1, e, l * 0.78, n - 1)
        P.append(Vector((0, 0, -0.35))); E.append((0, 1)); grow(1, Vector((0, 0, 1)), 0.55, 3); return P, E
    if kind == "ring": P = [Vector(((0.66 + 0.26 * math.cos(b)) * math.cos(a), 0.30 * math.sin(b) * 1.1, (0.66 + 0.26 * math.cos(b)) * math.sin(a))) for a in [TAU * i / 10 for i in range(10)] for b in [TAU * j / 4 + 0.3 * 0 for j in range(4)]]; return P, near_edges(P, 4)
    if kind == "sheet": P = [Vector((x, y, 0.55 * (x * x - y * y))) for x in (-0.9, -0.45, 0, 0.45, 0.9) for y in (-0.9, -0.45, 0, 0.45, 0.9)]; return P, [(i, j) for i in range(25) for j in range(i + 1, 25) if (abs(i // 5 - j // 5) + abs(i % 5 - j % 5)) == 1]
    P = [Vector((g.uniform(-0.9, 0.9), g.uniform(-0.9, 0.9), g.uniform(-0.9, 0.9))) for _ in range(22)]; return P, near_edges(P, 3)
def put_model(K, kind, g, hx, hy, hz, r, rb, mat, seg=8):
    P, E = model(kind, g); P = [Vector((p.x * hx, p.y * hy, p.z * hz)) for p in P]
    for a, b in E:
        o = (P[b] - P[a]).orthogonal().normalized() * g.uniform(-0.5, 0.5); K.tube([P[a].lerp(P[b], t) + o * math.sin(math.pi * t) for t in (0, 0.25, 0.5, 0.75, 1)], r, mat, seg=seg)
    for p in P: bead(K, p, rb * g.uniform(0.85, 1.15), mat, seg=seg + 6)
def glass_box(G, hx, hy, hz, mat, chips=0, g=None, seeds=0, fine=False):
    o = tmp(bm_box(hx, hy, hz, GLASS_R, seg=5)); drop = []
    for i in range(chips):                                        # conchoidal chips along the open edges, away from the steel corners
        ax = g.choice((0, 1, 2, 2, 0)); h = (hx, hy, hz); c = [0, 0, 0]
        for k in range(3): c[k] = g.choice((-1, 1)) * h[k]
        if i < 6: c = [g.choice((-1, 1)) * h[0], -h[1], h[2]] if ax != 1 else [-h[0], -h[1], h[2]]
        c[ax] = g.uniform(-0.55, 0.55) * h[ax]; R = g.uniform(4.5, 11.0); dep = g.uniform(1.8, 4.0); d = Vector([0 if k == ax else math.copysign(1, c[k]) * g.uniform(0.6, 1.4) for k in range(3)]).normalized()
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=R); ph = [g.uniform(0, 6) for _ in range(3)]
        for v in bm.verts: q = v.co.normalized(); v.co *= 1 + 0.05 * math.sin(3.1 * q.x + ph[0]) + 0.05 * math.sin(4.3 * q.y + ph[1]) + 0.05 * math.sin(5.1 * q.z + ph[2])
        s = tmp(bm); s.data.transform(Matrix.Translation(Vector(c) + d * (R - dep)) @ Matrix.Diagonal((1.0 + 0.5 * (ax == 0), 1.0 + 0.5 * (ax == 1), 1.0 + 0.5 * (ax == 2), 1))); boolean(o, s, 'DIFFERENCE'); drop.append(s)
    v, f, area = bake(o, drop); G.add(v, f, mat, True); lim = min(hx * hy, hy * hz, hx * hz) * 1.2
    for i, a in enumerate(area):
        if a > lim: G.sm[len(G.sm) - len(f) + i] = False
    for i in range(seeds):                                        # a few air bubbles, drawn out a little as the glass set
        p = Vector((g.uniform(-0.85, 0.85) * hx, g.uniform(-0.85, 0.85) * hy, g.uniform(-0.9, 0.9) * hz)); T0 = G.T.copy(); G.T = T0 @ Matrix.Translation(p) @ Matrix.Diagonal((1, 1, g.uniform(1.0, 1.7), 1)); r = g.uniform(0.35, 1.0); n = 8
        G.lathe([(-r * math.cos(math.pi * i / n), max(0.002, r * math.sin(math.pi * i / n))) for i in range(n + 1)], mat, seg=14, soft=True); G.T = T0

solid_n = [0]
def block(K, G, g, kind, w, d, h, gm, wm):
    """a shelf block standing on z = 0 of the current transform"""
    T0 = K.T.copy(); hx, hy, hz = w / 2 - CAPT, d / 2 - CAPT, h / 2 - CAPT; T = T0 @ Matrix.Translation((0, 0, h / 2)); K.T = T; G.T = T
    if kind == "drum":                                            # a round one in two steel rings
        r = w / 2 - 2; n = 48; G.lathe([(-hz, 0.01), (-hz, r - 2), (-hz + 2, r), (hz - 2, r), (hz, r - 2), (hz, 0.01)], gm, seg=n)
        for s in (-1, 1): K.lathe([(s * hz * 1.0 + s * CAPT, r - 6), (s * hz + s * CAPT, r + 0.8), (s * hz + s * 0.8, r + 1.6), (s * (hz - 8), r + 1.6), (s * (hz - 8.7), r + 1.0), (s * (hz - 8.7), r + 0.1)], ["CAP", "EDGE", "CAP", "EDGE", "CAP"], seg=n)
        put_model(K, g.choice(("ball", "helix", "tree")), g, r * 0.62, r * 0.62, hz * 0.68, 0.62, 2.0, wm)
    elif kind == "solid":                                         # machined from one piece: steps, pockets, bores
        mm = ("MILL2", "MILL3", "MILL")[solid_n[0] % 3]; e = "EDGE"; K.T = T0
        K.box(-hx, hx, -hy, hy, 0, h * 0.13, mm, c=1.0, edge=e); K.box(-hx * 0.88, hx * 0.88, -hy * 0.88, hy * 0.88, h * 0.13, h * 0.18, "BLACK", c=0.3)
        o = tmp(bm_box(hx, hy, h * 0.41, 1.2, seg=2)); o.data.transform(Matrix.Translation((0, 0, h * 0.59))); drop = []; q = hx * 0.60; R90 = Matrix.Rotation(math.pi / 2, 4, 'X'); pat = solid_n[0] % 3; solid_n[0] += 1
        holes = [(ix * q, iz * h * 0.25, q * (0.34 if (ix + iz) % 2 else 0.22)) for ix in (-1, 0, 1) for iz in (-1, 0, 1)] if pat == 0 else [(0, 0, hx * 0.52)] + [(i * hx * 0.72, j * h * 0.30, 3.0) for i in (-1, 1) for j in (-1, 1)] if pat == 1 else []
        for x, z, r in holes: bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=r, radius2=r, depth=36); c = tmp(bm); c.data.transform(Matrix.Translation((x, -hy, h * 0.59 + z)) @ R90); drop.append(c)
        if pat == 2:
            for i in (-1.5, -0.5, 0.5, 1.5): c = tmp(bm_box(hx * 0.13, 15, h * 0.29, 2.5, seg=3)); c.data.transform(Matrix.Translation((i * hx * 0.45, -hy, h * 0.59))); drop.append(c)
        for c in drop: boolean(o, c, 'DIFFERENCE')
        bv = o.modifiers.new("v", 'BEVEL'); bv.width = 0.7; bv.segments = 2; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(50); v, f, _ = bake(o, drop); K.T = T0; K.add(v, f, mm)   # really cut: bores or slots, dark inside
    else:
        glass_box(G, hx, hy, hz, gm); caps(K, hx, hy, hz, s=0.86); K.T = T; put_model(K, kind, g, hx * 0.72, hy * 0.72, hz * 0.76, 0.85, 2.5, wm)
    K.T = T0; G.T = T0

# ── one shelf: an oak board in a steel angle, its blocks, a card holder at each place ──
XL, XR, YF, YB = -470.0, 168.0, 22.0, 232.0; PL = 74.0
def card_holder(K, x, z, g, y=YF - 4):
    """a pressed label holder on the shelf's front steel; the marks are plain strokes of one weight on straight lines"""
    K.box(x - 15, x + 15, y - 0.8, y, z - 7.0, z + 7.0, "STEEL", c=0.3, edge="FEDGE")
    for a in ((x - 15, x - 13, z - 7.0, z + 7.0), (x + 13, x + 15, z - 7.0, z + 7.0), (x - 13, x + 13, z - 7.0, z - 5.0)): K.box(a[0], a[1], y - 2.2, y - 0.8, a[2], a[3], "STEEL", c=0.35, edge="FEDGE")
    K.box(x - 12.9, x + 12.9, y - 1.3, y - 0.8, z - 5.0, z + 6.2, "CARD", c=0.05)
    xx = x - 10.2
    while xx < x + 9.5:                                           # wide apart: the lens blurs 3 mm here
        if g.random() < 0.85: K.box(xx, xx + 1.5, y - 1.42, y - 1.3, z - 2.4, z + (4.6 if g.random() < 0.7 else 1.2), "INK", c=0.01)
        xx += 4.1
KINDS = ["ball", "cubic", "helix", "sheet", "tree", "ring", "cloud", "layers"]; GM = ["GCLEAR", "GSMOKE", "GGREY", "GCLEAR", "GGREEN", "GSMOKE"]; WM = ["WIRE", "WIRE2", "WIRE", "WIRE3"]
GAPS = {0: (2,), 1: (4,), 2: (1, 6)}; SOLID = {0: (3,), 1: (1,), 2: (4,)}
def shelf(n):
    g = random.Random(40 + n); K, G = Kit(), Kit()
    K.box(XL, XR, YF, YB, -16, 0, "OAKS", c=1.2); K.box(XL, XR, YF - 4, YF, -24, 3.5, "STEEL", c=0.8, edge="EDGE"); K.box(XL, XR, YF, YF + 26, -19.5, -16, "STEEL", c=0.5); K.box(XL, XR, YB, YB + 3, -24, 14, "STEEL", c=0.8, edge="EDGE")
    K.box(XR, XR + 4, YF - 4, YB + 3, -24, 30, "STEEL", c=0.5, edge="STEEL"); K.box(XR - 20, XR, YF, YB, -19, -16, "STEEL", c=0.4)
    K.T = Matrix.Translation((XR + 4, 36, 6)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'); K.lathe([(0, 11), (4, 11), (4.8, 10), (4.8, 6), (18, 6), (18, 0.01)], ["STEEL", "EDGE", "STEEL", "EDGE", "STEEL"], seg=28); K.T = Matrix.Identity(4)
    for i in range(8):
        x = XR - 42 - PL * i; card_holder(K, x, -9.5, g)
        for sc_x in (-37,): K.T = Matrix.Translation((x + sc_x, YF - 4, -10)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); K.lathe([(0, 2.6), (0.6, 2.6), (1.3, 1.8), (1.5, 0.01)], ["STEEL", "CAPE", "CAPE"], seg=16); K.T = Matrix.Identity(4)
        for row in (0, 1):
            if row == 0 and i in GAPS[n]: continue
            if row == 1 and g.random() < 0.08: continue
            q = g.random(); k = "solid" if row == 0 and i in SOLID[n] else "drum" if q < 0.26 else KINDS[(i * 3 + n * 2 + row * 5) % 8]; w = g.uniform(52, 64); h = g.uniform(54, 80); K.T = Matrix.Translation((x + g.uniform(-4, 4), (66 if row == 0 else 168) + g.uniform(-5, 6), 0)) @ Matrix.Rotation(g.gauss(0, 0.09), 4, 'Z')
            block(K, G, g, k, w, w if k == "drum" else g.uniform(52, 64), h, g.choice(GM), g.choice(WM)); K.T = Matrix.Identity(4); G.T = Matrix.Identity(4)
    return K.obj("shelf_%d" % n), G.obj("shelf_glass_%d" % n)
DES = [shelf(n) for n in range(NS)]
front = bpy.data.objects.new("front_run", None); rear = bpy.data.objects.new("rear_run", None)
for o in (front, rear): sc.collection.objects.link(o)
def inst(src, par, loc, rot=0.0):
    o = bpy.data.objects.new(src.name, src.data); sc.collection.objects.link(o); o.parent = par; o.location = Vector(loc) * MM; o.rotation_euler = (0, 0, rot); return o
Z0 = -34.0
for k in range(-10, 8):
    for s in DES[k % NS]: inst(s, front, (0, 0, Z0 + k * P_))
for k in range(-7, 11):
    for s in DES[(k + 1) % NS]: inst(s, rear, (0, 330, Z0 + 40 + k * P_))
for a, b in DES: bpy.data.objects.remove(a); bpy.data.objects.remove(b)
# the roller chain that lifts them, on the end wall inside the machine
C_ = Kit(); XC = XR + 24; YC = 36.0
for i in (0, 1):                                 # one wide and one narrow link; the chain is this pair repeated, wear included, so that it loops
    z = i * LINK; w = 5.0 if i % 2 else 3.2
    for s in (-1, 1):                                             # link plates: two round ends and a waist
        x = XC + s * w; C_.box(x - 0.7, x + 0.7, YC - 5.0, YC + 5.0, z, z + LINK, "CHAIN", c=0.4, edge="CHAIN")
        for zz in (z, z + LINK): C_.T = Matrix.Translation((x - 0.8, YC, zz)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'); C_.lathe([(0, 0.01), (0, 7.0), (0.4, 7.6), (1.2, 7.6), (1.6, 7.0), (1.6, 0.01)], "CHAIN", seg=24); C_.T = Matrix.Identity(4)
    C_.T = Matrix.Translation((XC - 7.2, YC, z)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'); C_.lathe([(0, 0.01), (0, 2.6), (0.6, 3.2), (13.8, 3.2), (14.4, 2.6), (14.4, 0.01)], "EDGE", seg=14); C_.T = Matrix.Translation((XC - 2.4, YC, z)) @ Matrix.Rotation(math.pi / 2, 4, 'Y'); C_.lathe([(0, 6.6), (4.8, 6.6)], "CHAIN", seg=20); C_.T = Matrix.Identity(4)
ch = C_.obj("chain", front); ch.location = (0, 0, 0)
for i in range(-34, 30):
    if i: inst(ch, front, (0, 0, 2 * LINK * i))
    inst(ch, rear, (0, 330, 2 * LINK * i))

# ── the machine's frame and the counter ──────────────────────────────────────
F_ = Kit(); X1 = XR + 47
F_.box(X1 - 4, X1 + 40, 604, 640, -900, 900, "FRAME", c=2.0, edge="FEDGE"); F_.box(X1 - 4, X1 + 6, 268, 300, -900, 900, "FRAME", c=1.0, edge="FEDGE")   # the end is open: posts, rails and the chain guides only
F_.box(X1 - 5, X1 + 48, -14, 20, -900, 900, "FRAME", c=2.2, edge="FEDGE")                                        # front post
F_.box(X1 + 8, X1 + 35, -17, -14, -900, 900, "FRAME", c=1.0, edge="FEDGE")                                       # its cover strip
for z in range(-3, 6):
    F_.T = Matrix.Translation((X1 + 21.5, -17, z * 74 + 20)) @ Matrix.Rotation(math.pi / 2, 4, 'X') @ Matrix.Rotation(z * 1.3, 4, 'Z'); F_.lathe([(0, 5.4), (0.9, 5.4), (1.0, 4.6)], ["STEEL", "EDGE"], seg=24); F_.lathe([(0.9, 4.6), (4.0, 4.6), (4.6, 4.0), (4.6, 0.01)], ["STEEL", "EDGE", "STEEL"], seg=6); F_.T = Matrix.Identity(4)
F_.box(XC - 11, X1, 54, 58, -900, 900, "STEEL", c=0.6, edge="FEDGE"); F_.box(XC - 11, XC - 8, 46, 54, -900, 900, "STEEL", c=0.5, edge="FEDGE")                     # chain guide
for z in (-240, 205): F_.box(X1, X1 + 6, 18, 620, z, z + 34, "FRAME", c=1.0, edge="FEDGE")
F_.box(-700, X1 + 60, 640, 644, -900, 900, "FRAME", c=0.2)
F_.obj("frame")
T_ = Kit()                                                        # the counter: two oak boards, a steel nosing, brackets
T_.box(-700, X1 + 62, -20, -16, -34, 0.6, "STEEL", c=0.8, edge="EDGE"); T_.box(-700, X1 + 62, -203, -190, -60, -24, "STEEL", c=1.0, edge="EDGE")
for x in (-280, -120, 40, 200):
    for y in (-34, -192): T_.T = Matrix.Translation((x, y, -0.1)) @ Matrix.Rotation(x, 4, 'Z'); T_.lathe([(0, 4.6), (0.3, 4.5), (0.8, 3.0), (0.9, 0.01)], ["STEEL", "EDGE", "STEEL"], seg=24); T_.box(-3.4, 3.4, -0.5, 0.5, 0.7, 0.95, "BLACK", c=0.02); T_.T = Matrix.Identity(4)
T_.box(-700, X1 + 62, -196, -190, -900, -60, "FRAME", c=0.5)                                                    # the cabinet under it: a painted panel with pressed slots
for i in range(-14, 12): T_.box(i * 24 - 5, i * 24 + 5, -199, -196, -140, -72, "FRAME", c=1.4, edge="FEDGE")
T_.obj("counter")

for i, (x0, x1, y0, y1, dz, tone) in enumerate(((-700, 300, -206, -158.6, -0.2, 0.92), (-700, 74, -157.8, -111, 0.0, 1.10), (74.9, 300, -157.8, -111, -0.3, 0.84), (-700, 300, -110.2, -64, -0.1, 0.88), (-700, 300, -63.2, -20, 0.0, 1.0))):
    K = Kit(); d = Vector((137.0 * i + 50, 61.0 * i, 17.0 * i)); K.T = Matrix.Translation(-d); K.box(x0, min(x1, X1 + 62), y0, y1, -24, dz, "OAK", c=2.4 if i == 0 else 0.9); o = K.obj("board"); o.location = d * MM; o.color = (1, 1, 1, tone)      # its own piece of wood: its own grain and tone

# ── the hero ─────────────────────────────────────────────────────────────────
K, G = Kit(), Kit(); g = random.Random(5); gc = random.Random(17); hx, hz = HW / 2 - CAPT, HH / 2 - CAPT
HT = Matrix.Translation((HX, HY, HH / 2)) @ Matrix.Rotation(HROT, 4, 'Z')
glass_box(G, hx, hx, hz, "GLASSH", chips=17, g=gc, seeds=16); caps(K, hx, hx, hz, hero=True); put_model(K, "layers", g, hx * 0.72, hx * 0.72, hz * 0.74, 0.60, 2.3, "BRASS", seg=14)
P_h = [Vector((p.x * hx * 0.72, p.y * hx * 0.72, p.z * hz * 0.74)) for p in model("layers", random.Random(5))[0]]
for a, n in ((0, 4), (4, 8), (12, 11), (23, 8), (31, 3)):         # a ring of the same wire ties each layer
    lay = sorted(P_h[a:a + n], key=lambda p: math.atan2(p.y, p.x)); lay = [p for p in lay if p.xy.length > 0.6 * max(q.xy.length for q in lay)]
    for p, q in zip(lay, lay[1:] + lay[:1]): K.tube([p.lerp(q, t) * (1 + 0.05 * math.sin(math.pi * t)) for t in (0, 0.25, 0.5, 0.75, 1)], 0.60, "BRASS", seg=12)
K2, G2 = Kit(), Kit(); K2.T = G2.T = Matrix.Translation((128, -74, 0)) @ Matrix.Rotation(0.32, 4, 'Z'); block(K2, G2, random.Random(4), "helix", 62, 60, 78, "GSMOKE", "WIRE"); K2.obj("second_model"); G2.obj("second_glass")   # another one that has been taken out
for k_, n_ in ((K, "hero_model"), (G, "hero_glass")): o = k_.obj(n_); o.matrix_world = Matrix.Translation(HT.translation * MM) @ HT.to_3x3().to_4x4()

# ── the archive behind: a dark aisle of standing racks, a tall window at its end ──
R_ = Kit(); g = random.Random(3)
AX = Matrix.Translation((905, 760, 0)) @ Matrix.Rotation(math.radians(-41), 4, 'Z')                            # the aisle runs away from the lens
YR = 1300.0                                                       # a standing rack across the aisle, facing the lens: uprights, shelves, rows of file boxes
for i in range(5): x = 110 - 470 * i; R_.box(x - 24, x + 24, YR - 6, YR + 330, -1000, 1100, "RACK", c=2)
for z in range(-3, 4):
    zz = z * 330 - 120; R_.box(-1900, 110, YR, YR + 330, zz - 22, zz, "RACK", c=1.5)
    for i in range(4):
        x = 110 - 470 * (i + 1) + 30
        while x < 110 - 470 * i - 110:
            w = g.uniform(78, 104); hh = g.uniform(225, 285); u = g.uniform(8, 30)
            if g.random() < 0.9:
                R_.box(x, x + w, YR + u, YR + 320, zz, zz + hh, g.choice(("BOXA", "BOXB", "BOXC", "BOXA")), c=3); R_.box(x + w * 0.22, x + w * 0.78, YR + u - 1.5, YR + u, zz + hh * 0.52, zz + hh * 0.80, "LABEL", c=0.3)
                R_.T = AX @ Matrix.Translation((x + w / 2, YR + u - 1, zz + 46)) @ Matrix.Rotation(math.pi / 2, 4, 'X'); R_.lathe([(0, 16), (1.5, 16), (1.5, 11), (-0.5, 11)], "STEEL", seg=24); R_.lathe([(0.3, 11), (0.3, 0.01)], "BLACK", seg=24); R_.T = AX      # the finger hole
            x += w + g.uniform(3, 9)
YD = 1660.0                                                       # the wall behind it, with a panelled door in its frame; the upper part is glazed
R_.box(-2500, 168, YD, YD + 60, -1000, 1400, "WALL", c=0.5); R_.box(168, 236, YD - 26, YD + 60, -1000, 1300, "DOOR", c=5); R_.box(236, 700, YD + 20, YD + 52, -1000, 1300, "DOOR", c=1)
for z0, z1 in ((-560, -150),): R_.box(262, 600, YD + 8, YD + 20, z0, z1, "DOOR", c=6)
for j in range(4): R_.box(262, 420, YD + 16, YD + 19, -40 + 205 * j, 145 + 205 * j, "PANE", c=0.2); R_.box(440, 600, YD + 16, YD + 19, -40 + 205 * j, 145 + 205 * j, "PANE", c=0.2)
R_.box(-1500, 1500, -900, YD, -1040, -1000, "FLOOR", c=0.5)
R_.T = Matrix.Identity(4); R_.obj("archive")

# ── camera ───────────────────────────────────────────────────────────────────
LENS, FNUM = 80, 6.3; AIM = Vector((42, -104, 74)); YAW, PIT, DIST = math.radians(31), math.radians(3.6), 900.0
CAM = AIM + DIST * Vector((-math.sin(YAW) * math.cos(PIT), -math.cos(YAW) * math.cos(PIT), math.sin(PIT)))
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.01; cam.lens = LENS; cam.dof.aperture_fstop = FNUM
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
FOC = HT @ Vector((-hx * 0.55, -hx, 6))
def cam_at(f):
    ph = TAU * (f - 1) / NF; loc = CAM + Vector((20 * math.sin(ph), -6 * math.sin(ph) + 13 * (0.5 - 0.5 * math.cos(ph)), 5.0 * math.cos(ph + 0.6))); rot = (AIM - loc).to_track_quat('-Z', 'Y')
    return loc * MM, rot.to_euler(), (FOC - loc).dot(rot @ Vector((0, 0, -1))) * MM

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size * MM; l.size_y = (sy or size) * MM
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc) * MM; o.visible_camera = False; o.visible_transmission = False
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
area("key", (1.0, 0.82, 0.60), 20.0, 130, (-620, -420, 400), (60, 60, 60), sy=90, spread=80)                       # a reading lamp on the counter, out of shot on the left: raking
area("window", (0.55, 0.75, 1.0), 5.8, 420, (800, 1060, 400), (-60, 60, 40), sy=420, spread=110)                # cool daylight from the aisle, behind at the right, through the open end of the machine
area("aisle", (0.58, 0.75, 1.0), 75.0, 500, tuple(AX @ Vector((700, 250, 900))), tuple(AX @ Vector((-60, 1350, -60))), sy=500)   # the same daylight on the standing rack and the door
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.010, 0.0125, 0.015, 1.0)

if A.loop_only:
    print("rise over a loop", rise_at(301) - rise_at(1), "= shelves", (rise_at(301) - rise_at(1)) / P_, "links", (rise_at(301) - rise_at(1)) / LINK, "mm a frame", rise_at(2) - rise_at(1)); print("cam", (cam_at(301)[0] - cam_at(1)[0]).length); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; cam.dof.keyframe_insert("focus_distance", frame=f); co.keyframe_insert("rotation_euler", frame=f); co.keyframe_insert("location", frame=f)
    front.location = (0, 0, rise_at(f) * MM); rear.location = (0, 0, -rise_at(f) * MM); front.keyframe_insert("location", frame=f); rear.keyframe_insert("location", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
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
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); c0 = time.process_time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  (cpu %.0f s)  %dx%d samples=%d" % (f, time.time() - t0, time.process_time() - c0, W, H, A.samples), flush=True)
