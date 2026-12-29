"""water-pipe-valve, Blender Cycles: a cast gate valve on a painted water main in a plant room, turned by a gearmotor through a roller chain.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). What moves, all pure functions of the frame number:
  - the drive: gearmotor sprocket, roller chain, chain wheel and handwheel turn the valve open, wait, and turn it closed again;
  - the stem: its left-hand, two-start thread climbs through the turning brass nut by one lead per turn (it does not rotate itself);
  - the pressure gauge's needle, which follows the valve a little late and trembles as the pump runs;
  - the camera, a small closed ellipse keyed on every frame.
Gold appears once: the brass stem nut on top of the handwheel.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check every moving value at frames 1 and 301 and stop.

Millimetres, z up, the main along x with its axis at the origin. The valve has its own frame: stem along local z, leaning 26 degrees towards
the lens. Cast parts are distance fields turned into meshes here; everything else is turned or extruded here. No files, logos, digits or letters.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1); ap.add_argument("--border", default="")
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, MM, PI = 30, 300, 0.001, math.pi
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; COLL = sc.collection
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── motion, as plain functions of the frame ──────────────────────────────────
T_OPEN, T_RUN, T_SHUT, RAMP, TURN = 14.0, 125.0, 164.0, 20.0, math.radians(210)
def run(u):
    """0..1 over T_RUN frames: a motor that starts softly, runs at one speed and stops softly."""
    u = min(max(u, 0.0), T_RUN); r = RAMP
    def up(t): return t / 2 - r / (2 * PI) * math.sin(PI * t / r)       # distance covered while the speed rises from 0 to 1 (raised cosine)
    s = up(u) if u < r else (r / 2 + u - r if u <= T_RUN - r else (T_RUN - r) - up(T_RUN - u))
    return s / (T_RUN - r)
def opened(f):
    f = (f - 1) % NF + 1
    if f < T_OPEN: f += NF
    return run(f - T_OPEN) - run(f - T_SHUT)
def wheel_at(f): return TURN * opened(f)                             # anticlockwise from above opens
LEAD = 20.0
def stem_at(f): return LEAD * wheel_at(f) / (2 * PI)
def needle_at(f):
    p = 2 * PI * (f - 1) / NF; s = sum(opened(f - 5 - 1.5 * i) for i in range(10)) / 10
    return math.radians(98 - 142 * s + (.5 + .8 * s) * (math.sin(17 * p + .6) + .6 * math.sin(23 * p)) + 1.6 * s * math.sin(5 * p + 1))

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
def bump(N, L, b, h, dist, strength=0.6):
    n = N.new("ShaderNodeBump"); n.inputs["Strength"].default_value = strength; n.inputs["Distance"].default_value = dist; L.new(h, n.inputs["Height"]); L.new(n.outputs[0], b.inputs["Normal"])
def obj_co(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def up_z(N, L): s = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeNewGeometry").outputs["Normal"], s.inputs[0]); return s.outputs[2]
def attr(N, name): a = N.new("ShaderNodeAttribute"); a.attribute_name = name; return a.outputs["Fac"]
def cast(name, col, col2, rough=.44, grain=.0003, gsc=430.0, wear=1.0, dust=.35, grip=None, spec=.42, bare="#6b6660", primer="#5a4238"):
    """Painted casting. 'edge' (stored per vertex) is above 0 on outer corners and below 0 in creases: paint chips on the first, dirt sits in the second.
    grip: (inner radius, outer radius, height) of a rim whose paint hands have rubbed through to polished iron."""
    m, N, L, b = new_mat(name); P = obj_co(N); e = attr(N, "edge"); big = noise(N, L, P, 13.0, 3.0, .55); mid = noise(N, L, P, 95.0, 4.0, .62)
    k = mix(N, L, rng(N, L, big, .35, .68, 0, 1), lin(col), lin(col2))
    k = mix(N, L, rng(N, L, mth(N, L, 'ADD', e, mth(N, L, 'MULTIPLY', mid, .10)), .035, -.09, 0, .8), k, lin("#15171a"))
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 1, .12); L.new(P, mp.inputs[0]); k = mix(N, L, rng(N, L, noise(N, L, mp.outputs[0], 70.0, 4.0, .65), .52, .72, 0, .45), k, lin("#1a1f22"))   # old water runs
    k = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, up_z(N, L), .35, .95, 0, dust), rng(N, L, mid, .3, .7, .3, 1)), k, lin("#8b867d"))
    c = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', rng(N, L, e, .05, .30, 0, .22), wear), mid)
    chip, core = rng(N, L, c, .655, .668, 0, 1), rng(N, L, c, .685, .70, 0, 1); hurt = chip
    k = mix(N, L, chip, k, lin(primer)); k = mix(N, L, core, k, lin(bare)); met = mth(N, L, 'MULTIPLY', core, .8); r_ = rng(N, L, mid, .3, .7, rough - .04, rough + .07)
    if grip:
        s = N.new("ShaderNodeSeparateXYZ"); L.new(P, s.inputs[0]); rad = mth(N, L, 'SQRT', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', s.outputs[0], s.outputs[0]), mth(N, L, 'MULTIPLY', s.outputs[1], s.outputs[1])))
        on = mth(N, L, 'MULTIPLY', rng(N, L, rad, grip[0] * MM, grip[1] * MM, 0, 1), rng(N, L, s.outputs[2], (grip[2] - 7) * MM, (grip[2] + 2) * MM, 0, 1))
        w = mth(N, L, 'ADD', mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', noise(N, L, P, 9.0, 1.0), .75), mth(N, L, 'MULTIPLY', noise(N, L, P, 150.0, 4.0, .65), .32)), mth(N, L, 'MULTIPLY', on, .32))
        g1, g2 = rng(N, L, w, .845, .853, 0, 1), rng(N, L, w, .857, .875, 0, 1); k = mix(N, L, g1, k, lin(primer)); k = mix(N, L, g2, k, lin("#9b968d")); met = mth(N, L, 'MAXIMUM', met, mth(N, L, 'MULTIPLY', g2, .95)); hurt = mth(N, L, 'MAXIMUM', hurt, g1)
        r_ = mth(N, L, 'SUBTRACT', r_, mth(N, L, 'MULTIPLY', g2, .10))
    L.new(k, b.inputs["Base Color"]); L.new(met, b.inputs["Metallic"]); L.new(r_, b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = spec
    h = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', noise(N, L, P, gsc, 2.0, .5), .5), mth(N, L, 'MULTIPLY', noise(N, L, P, gsc / 7, 2.0, .5), 1.0)); bump(N, L, b, mth(N, L, 'SUBTRACT', h, mth(N, L, 'MULTIPLY', hurt, .9)), grain, .8); return m
def paint(name, col, col2, rough=.42, dust=.3, chips=.0, sc_=6.0, wob=.00012, spec=.42):
    """Brushed-on enamel on rolled steel: faint waviness, uneven sheen, dust on top, a few chips."""
    m, N, L, b = new_mat(name); P = obj_co(N); big = noise(N, L, P, sc_, 4.0, .6); fine = noise(N, L, P, 110.0, 4.0, .65); k = mix(N, L, rng(N, L, big, .35, .7, 0, 1), lin(col), lin(col2))
    k = mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, up_z(N, L), .3, .95, 0, dust), rng(N, L, fine, .3, .7, .35, 1)), k, lin("#8b867d"))
    if chips: c = rng(N, L, mth(N, L, 'ADD', fine, mth(N, L, 'MULTIPLY', noise(N, L, P, 9.0, 1.0), .5)), .98 - chips, .995 - chips, 0, 1); k = mix(N, L, c, k, lin("#3f3833"))
    L.new(k, b.inputs["Base Color"]); L.new(rng(N, L, fine, .3, .7, rough - .05, rough + .08), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = spec; bump(N, L, b, noise(N, L, P, 60.0, 2.0), wob, .6); return m
def metal(name, col, dirt, rough, sc_=120.0, amt=.6, bmp=.000012, var=.08):
    m, N, L, b = new_mat(name); P = obj_co(N); n = noise(N, L, P, sc_, 4.0, .62); L.new(mix(N, L, rng(N, L, n, .40, .70, 0, amt), lin(col), lin(dirt)), b.inputs["Base Color"]); b.inputs["Metallic"].default_value = 1.0
    L.new(rng(N, L, n, .3, .7, rough - var * .4, rough + var), b.inputs["Roughness"]); bump(N, L, b, noise(N, L, P, 1400.0, 2.0), bmp, .5); return m
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
def glow(name, col, e):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = (.02, .02, .02, 1); b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = e; m.cycles.emission_sampling = 'NONE'; return m
def stem_mat():
    """Turned steel stem: bright crests, grease gone dark in the thread, thicker near the nut."""
    m, N, L, b = new_mat("stem"); P = obj_co(N); v = attr(N, "deep"); n = noise(N, L, P, 170.0, 3.0, .6); g = rng(N, L, mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', v, .62), n), .72, .92, 0, 1)
    L.new(mix(N, L, g, lin("#a5a29b"), lin("#2a2118")), b.inputs["Base Color"]); L.new(rng(N, L, g, 0, 1, 1, .15), b.inputs["Metallic"]); L.new(rng(N, L, g, 0, 1, .27, .20), b.inputs["Roughness"]); bump(N, L, b, mth(N, L, 'ADD', g, mth(N, L, 'MULTIPLY', n, .3)), .00025, .5); return m
def brass_mat():
    """One even tone; darker only where it meets the hub (creases of the vertex curvature)."""
    m, N, L, b = new_mat("brass"); P = obj_co(N); b.inputs["Metallic"].default_value = 1.0; L.new(mix(N, L, rng(N, L, attr(N, "edge"), -.02, -.3, 0, .8), lin("#d6a556"), lin("#4c3619")), b.inputs["Base Color"])
    L.new(rng(N, L, noise(N, L, P, 420.0, 3.0, .6), .3, .7, .28, .32), b.inputs["Roughness"]); return m
def pane_mat():
    m = bpy.data.materials.new("gauge_glass"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.remove(N["Principled BSDF"]); t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (.93, .95, .94, 1); g = N.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value = .20
    fr = N.new("ShaderNodeFresnel"); fr.inputs[0].default_value = 1.5; mx = N.new("ShaderNodeMixShader"); L.new(fr.outputs[0], mx.inputs[0]); L.new(t.outputs[0], mx.inputs[1]); L.new(g.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], N["Material Output"].inputs[0]); return m
def concrete():
    m, N, L, b = new_mat("concrete"); P = obj_co(N); n = noise(N, L, P, 1.6, 5.0, .65); f = noise(N, L, P, 26.0, 4.0, .6); L.new(mix(N, L, rng(N, L, n, .35, .7, 0, 1), lin("#555857"), lin("#3b3f40")), b.inputs["Base Color"]); L.new(rng(N, L, f, .3, .7, .7, .9), b.inputs["Roughness"]); bump(N, L, b, f, .002, .4); return m
MF = dict(BLUE=lambda: cast("cast_blue", "#2a4052", "#203342"), IRON=lambda: cast("wheel_black", "#101214", "#0b0c0e", rough=.36, wear=.22, dust=.04, spec=.28, grip=(148, 166, 470)), GBOX=lambda: cast("gearbox_grey", "#4a5052", "#3c4244", wear=.8, dust=.45),
    PIPE=lambda: paint("pipe_green", "#1b312c", "#152723", .42, .15, .0), PIPE2=lambda: paint("pipe_grey", "#474d4e", "#363c3e", .45, .3), PIPE3=lambda: paint("pipe_blue", "#2f4553", "#263945", .42, .3), MOTOR=lambda: paint("motor_paint", "#46525a", "#38434a", .42, .4, .03), PLATE=lambda: paint("bracket_paint", "#4a5458", "#3d474b", .42, .3, .05),
    STEEL=lambda: metal("steel", "#8a8987", "#4c4843", .33), ZINC=lambda: metal("zinc", "#83868a", "#54524e", .40, 160.0, .7), DARK=lambda: metal("oiled", "#3c3b3a", "#1c1a18", .34, 140.0, .7), LINK=lambda: metal("chain", "#5a5753", "#282420", .33, 210.0, .75), LINK2=lambda: metal("chain_new", "#a6a39d", "#5f5a52", .28, 210.0, .5),
    STEM=stem_mat, BRASS=brass_mat, PANE=pane_mat, GASKET=lambda: plain("gasket", "#201d1b", .8, spec=.2), RUBBER=lambda: plain("rubber", "#101112", .55), HOLE=lambda: plain("hole", "#050505", .8), DIAL=lambda: paint("dial", "#414544", "#383c3b", .75, .0, 0, 22.0, .00001, .08), INK=lambda: plain("ink", "#0b0a08", .8, spec=.05), NEEDLE=lambda: plain("needle", "#0a0a0a", .5, spec=.15),
    WALL=concrete, GLASS=lambda: glow("lamp_glass", (1.0, .60, .28), 1.5), FLOOR=lambda: plain("floor", "#2a2d2e", .55), WIN=lambda: glow("window", (.44, .58, .70), .62), FRAME=lambda: plain("win_frame", "#1b2023", .5), LAMP=lambda: glow("lamp", (1.0, .74, .42), 6.0))
NAMES = list(MF)
for i_, n_ in enumerate(NAMES): globals()[n_] = i_
LATE = []

# ── a mesh kit, in millimetres ───────────────────────────────────────────────
RX = lambda d: Matrix.Rotation(math.radians(d), 4, 'X')
RY = lambda d: Matrix.Rotation(math.radians(d), 4, 'Y')
RZ = lambda d: Matrix.Rotation(math.radians(d), 4, 'Z')
TR = lambda x, y, z: Matrix.Translation((x, y, z))
class Kit:
    def __init__(s): s.v, s.f, s.m, s.sm = [], [], [], []; s.T = Matrix.Identity(4)
    def add(s, verts, faces, mat, smooth=False):
        n = len(s.v); s.v += [tuple(s.T @ Vector(p)) for p in verts]
        for i, f in enumerate(faces): s.f.append(tuple(k + n for k in f)); s.m.append(mat[i] if isinstance(mat, list) else mat); s.sm.append(smooth)
    def box(s, x0, x1, y0, y1, z0, z1, mat, c=0.6):
        s.prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, mat, c)
    def prism(s, out, a0, a1, mat, c=0.5):
        """A closed outline (x, y) pushed along z, with chamfered rims."""
        n = len(out); ar = sum(out[i][0] * out[(i + 1) % n][1] - out[(i + 1) % n][0] * out[i][1] for i in range(n)); P = [Vector(p) for p in (out if ar > 0 else out[::-1])]; ins = []
        for i in range(n):
            a = (P[i] - P[i - 1]).normalized(); b = (P[(i + 1) % n] - P[i]).normalized(); na, nb = Vector((-a.y, a.x)), Vector((-b.y, b.x)); m = na + nb
            m = m.normalized() if m.length > 1e-6 else na; ins.append(P[i] + m * (c / max(0.5, m.dot(na))))
        R = [(ins, a0), (P, a0 + c), (P, a1 - c), (ins, a1)]; vs = [(p.x, p.y, a) for ring, a in R for p in ring]
        fs = [(l * n + k, l * n + (k + 1) % n, (l + 1) * n + (k + 1) % n, (l + 1) * n + k) for l in range(3) for k in range(n)] + [tuple(range(n)), tuple(range(3 * n, 4 * n))]; s.add(vs, fs, mat)
    def lathe(s, prof, mat, seg=48, smooth=True, cap=True):
        """Turned part about z: prof = [(z, r)]. Flat-shaded rings where two neighbours meet sharply are avoided by doubling the corner."""
        P = []
        for i, p in enumerate(prof):
            P.append(p)
            if smooth and 0 < i < len(prof) - 1:
                a, b = Vector(p) - Vector(prof[i - 1]), Vector(prof[i + 1]) - Vector(p)
                if a.length > 1e-6 and b.length > 1e-6 and a.angle(b) > .6: P.append(None); P.append(p)
        run_, runs = [], []
        for p in P + [None]:
            if p is None:
                if len(run_) > 1: runs.append(run_)
                run_ = []
            else: run_.append(p)
        for q in runs:
            vs = [(r * math.cos(2 * PI * k / seg), r * math.sin(2 * PI * k / seg), z) for z, r in q for k in range(seg)]
            s.add(vs, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(q) - 1) for k in range(seg)], mat, smooth)
        if cap:
            for z, r in (prof[0], prof[-1]): s.add([(r * math.cos(2 * PI * k / seg), r * math.sin(2 * PI * k / seg), z) for k in range(seg)], [tuple(range(seg))], mat)
    def tube(s, pts, r, mat, seg=32, step=12.0):
        P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; C = []
        for i in range(1, len(P) - 2):
            a, b, c, d = P[i - 1:i + 3]; n = max(3, int((c - b).length / step))
            for k in range(n): t = k / n; C.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - 3 * c + d - a) * t ** 3))
        s.sweep(C + [P[-2]], r, mat, seg)
    def sweep(s, C, r, mat, seg=32):
        vs, nr = [], None
        for i, p in enumerate(C):
            t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr)
            for k in range(seg): a = 2 * PI * k / seg; vs.append(p + (nr * math.cos(a) + bn * math.sin(a)) * r)
        s.add(vs, [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(C) - 1) for k in range(seg)], mat, True)
        for q in (vs[:seg], vs[-seg:]): s.add(q, [tuple(range(seg))], mat)
    def elbow(s, corner, d0, d1, R, r, mat, seg=40):
        """A quarter bend that joins a pipe arriving along d0 with one leaving along d1."""
        c, d0, d1 = Vector(corner), Vector(d0), Vector(d1); o = c - d0 * R + d1 * R; s.sweep([o - d1 * R * math.cos(a) + d0 * R * math.sin(a) for a in (PI / 2 * i / 16 for i in range(17))], r, mat, seg)
    def nut(s, af, h, mat, washer=None):
        """Hexagon nut with the turned chamfer that cuts its corners, on a washer; sits on z = 0, axis z."""
        z0 = 0.0
        if washer: s.lathe([(0, washer - .4), (.4, washer), (2.6, washer), (3.0, washer - .5), (3.0, 1)], mat, 32); z0 = 3.0
        R, n = af / 2 / math.cos(PI / 6), 48; vs = []
        for lv in range(4):
            for k in range(n):
                a = 2 * PI * k / n; rh = af / 2 / math.cos((a + PI / 6) % (PI / 3) - PI / 6); cut = (rh - af / 2) * .62
                r = rh if lv in (1, 2) else af / 2 * .97; z = (z0 + (0 if lv == 0 else cut + .3)) if lv < 2 else (z0 + h - (cut + .3 if lv == 2 else 0)); vs.append((r * math.cos(a), r * math.sin(a), z))
        s.add(vs, [(l * n + k, l * n + (k + 1) % n, (l + 1) * n + (k + 1) % n, (l + 1) * n + k) for l in range(3) for k in range(n)] + [tuple(range(3 * n, 4 * n))], mat)
    def stud(s, r, z0, z1, mat, pitch=2.5):
        n = max(1, int((z1 - z0) / pitch)); p = []
        for i in range(n): p += [(z0 + (z1 - z0) * i / n, r * .86), (z0 + (z1 - z0) * (i + .5) / n, r)]
        s.lathe(p + [(z1, r * .82)], mat, 20, True)
    def obj(s, name, M=None, parent=None):
        me = bpy.data.meshes.new(name); me.from_pydata((np.asarray(s.v, np.float64) * MM).tolist(), [], s.f); LATE.append((me, list(s.m))); me.polygons.foreach_set("use_smooth", s.sm); me.update()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new(name, me); COLL.objects.link(o); o.parent = parent
        if M is not None: o.matrix_world = M
        return o

# ── cast shapes: distance fields made into meshes ────────────────────────────
def rcyl(rho, h, r, h0, h1, e=2.5):
    a, b = rho - r + e, np.abs(h - (h0 + h1) / 2) - (h1 - h0) / 2 + e; return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - e
def rbox(x, y, z, c, s, e=4.0):
    q = [np.abs(v - c[i]) - s[i] / 2 + e for i, v in enumerate((x, y, z))]; return np.sqrt(sum(np.maximum(v, 0) ** 2 for v in q)) + np.minimum(np.maximum(np.maximum(q[0], q[1]), q[2]), 0) - e
def smin(a, b, k): h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25
def seg_d(x, y, z, p, q, r0, r1):
    d = [q[i] - p[i] for i in range(3)]; t = np.clip(((x - p[0]) * d[0] + (y - p[1]) * d[1] + (z - p[2]) * d[2]) / sum(v * v for v in d), 0, 1); return np.sqrt((x - p[0] - t * d[0]) ** 2 + (y - p[1] - t * d[1]) ** 2 + (z - p[2] - t * d[2]) ** 2) - (r0 + (r1 - r0) * t)
def field_obj(name, fn, lo, hi, h, mat, M=None, parent=None, er=3.5):
    """Surface nets: one vertex in each crossed cell, then pulled onto the true surface. Stores the 'edge' attribute from local curvature."""
    ax = [np.arange(lo[i] - h * 1.5, hi[i] + h * 2.5, h, dtype=np.float32) for i in range(3)]; D = fn(*np.meshgrid(*ax, indexing='ij')).astype(np.float32); In = D < 0; n = [len(a) - 1 for a in ax]
    c = [In[i:n[0] + i, j:n[1] + j, k:n[2] + k] for i in (0, 1) for j in (0, 1) for k in (0, 1)]; al, an = c[0].copy(), c[0].copy()
    for q in c[1:]: al &= q; an |= q
    cell = an & ~al; idx = -np.ones(cell.shape, np.int64); C = np.argwhere(cell); idx[cell] = np.arange(len(C)); acc, cnt = np.zeros((len(C), 3)), np.zeros(len(C)); cr = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    for a in cr:
        for d in range(3):
            if a[d]: continue
            b = list(a); b[d] = 1; da, db = D[tuple((C + a).T)], D[tuple((C + b).T)]; x = (da < 0) != (db < 0); t = np.where(x, da / np.where(da == db, 1, da - db), 0); p = C + np.array(a, float); p[:, d] += t; acc[x] += p[x]; cnt[x] += 1
    V = (acc / cnt[:, None]) * h + np.array([a[0] for a in ax]); F = []
    for d in range(3):
        u, v = (d + 1) % 3, (d + 2) % 3; s0 = [slice(None)] * 3; s1 = [slice(None)] * 3; s0[d] = slice(0, -1); s1[d] = slice(1, None); a, b = In[tuple(s0)], In[tuple(s1)]; E = np.argwhere(a != b); fl = a[tuple(E.T)]; q = []
        for du, dv in ((1, 1), (0, 1), (0, 0), (1, 0)): e = E.copy(); e[:, u] -= du; e[:, v] -= dv; q.append(idx[tuple(e.T)])
        q = np.stack(q, 1); q[~fl] = q[~fl][:, ::-1]; F.append(q)
    F = np.concatenate(F)
    for _ in range(3):
        g = np.stack([(fn(*(V + np.eye(3)[i] * .3).T) - fn(*(V - np.eye(3)[i] * .3).T)) / .6 for i in range(3)], 1); V = V - (fn(*V.T) / np.maximum((g * g).sum(1), .2))[:, None] * g
    e = sum(fn(*(V + np.eye(3)[i] * s_ * er).T) for i in range(3) for s_ in (-1, 1)) / 6 / er
    me = bpy.data.meshes.new(name); me.from_pydata((V * MM).tolist(), [], F.tolist()); LATE.append((me, [mat] * len(F))); me.polygons.foreach_set("use_smooth", [True] * len(F)); a = me.attributes.new("edge", 'FLOAT', 'POINT'); a.data.foreach_set("value", e.astype(np.float32)); me.update()
    o = bpy.data.objects.new(name, me); COLL.objects.link(o); o.parent = parent
    if M is not None: o.matrix_world = M
    print("%-12s %7d faces, edge %.2f..%.2f" % (name, len(F), e.min(), e.max())); return o

LEAN = 26.0; V_ = RX(LEAN); VF = V_.copy()                            # the valve's frame (no translation, so mm or m alike)
hero = bpy.data.objects.new("valve_frame", None); COLL.objects.link(hero); hero.matrix_world = VF
# levels along the stem, mm
Z_BF, Z_HEAD0, Z_HEAD1, Z_CH, Z_RIM, Z_NUT = 196.0, 362.0, 392.0, 421.0, 470.0, 484.0
PR, FR_, BR = 110.0, 170.0, 146.0                                    # pipe, flange and bolt-circle radii

def body(x, y, z):
    rx = np.hypot(y, z); rz = np.hypot(x, y); d = rcyl(rx, x, 112, -122, 122, 3)
    bowl = (np.sqrt((x / 118) ** 2 + (y / 132) ** 2 + (z / 138) ** 2) - 1) * 122; d = smin(d, bowl, 26)
    neck = np.maximum((np.sqrt((x / 88) ** 2 + (y / 104) ** 2) - 1) * 94, np.maximum(-z, z - (Z_BF - 6))); d = smin(d, neck, 26)
    for s in (-1, 1): d = smin(d, rcyl(rx, s * x, FR_, 118, 144, 3), 9)
    d = smin(d, rcyl(rz, z, 136, Z_BF - 24, Z_BF - 1.5, 3), 9)
    for a in (-.62, .62): d = smin(d, rbox(x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a), z, (0, -112, 120), (12, 44, 110), 4), 14)
    return smin(d, rcyl(np.hypot(x, z - 52), -y, 27, 60, 139, 3), 8)   # a blank boss for a drain plug
def bonnet(x, y, z):
    rz = np.hypot(x, y); d = rcyl(rz, z, 136, Z_BF + 1.5, Z_BF + 23, 3); t = np.clip((z - 215) / 72, 0, 1); d = smin(d, np.maximum((rz - (94 - 52 * t ** 1.5)) * .82, np.maximum(210 - z, z - 292)), 16)
    d = smin(d, rcyl(rz, z, 36, 280, 306, 3), 10); d = smin(d, np.maximum((np.sqrt((x / 40) ** 2 + (y / 62) ** 2) - 1) * 46, np.abs(z - 297) - 8), 6)
    for s in (-1, 1):
        P = [(s * 90, 206), (s * 94, 262), (s * 91, 312), (s * 74, 350), (s * 40, 378)]; y_ = y * .5
        P = [P[0]] + P + [P[-1]]; C = [tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - 3 * c + e - a) * t ** 3) for a, b, c, e in zip(*P[i:i + 4])) for i in range(4) for t in (0, .25, .5, .75)] + [P[-1]]; arm = 1e3
        for p, q in zip(C, C[1:]): arm = np.minimum(arm, seg_d(x, y_, z, (p[0], 0, p[1]), (q[0], 0, q[1]), 11, 11))
        d = smin(d, arm, 8)
    d = smin(d, rcyl(rz, z, 45, Z_HEAD0, Z_HEAD1, 3), 12); return np.maximum(d, 24 - rz)
def wheel(x, y, z):
    rz = np.hypot(x, y); d = np.sqrt((rz - 160) ** 2 + ((z - Z_RIM) * 1.08) ** 2) - 12.5; d = smin(d, rcyl(rz, z, 36, 442, Z_NUT - 1, 4), 6); a = np.arctan2(y, x); st = 2 * PI / 5; q = (a + st / 2) % st - st / 2; u, v = rz * np.cos(q), rz * np.sin(q)
    zc = 462 + 8 * np.clip((u - 30) / 128, 0, 1) - 7 * np.sin(PI * np.clip((u - 30) / 128, 0, 1)); w = 13 - 4.0 * np.clip((u - 30) / 128, 0, 1); sp = np.maximum((np.sqrt((v / w) ** 2 + ((z - zc) / 7.2) ** 2 + 1e-6) - 1) * 7.0, np.maximum(28 - u, u - 158)); return np.maximum(smin(d, sp, 13), 20 - rz)
def nut_f(x, y, z):
    rz = np.hypot(x, y); h = np.full(np.shape(x), -1e3)
    for i in range(3): a = PI / 3 * i + .2; h = np.maximum(h, np.abs(x * math.cos(a) + y * math.sin(a)) - 33)
    hx = np.maximum(h, np.maximum(rz - 36.6, np.abs(z - (Z_NUT + 19)) - 13)) ; hx = np.maximum(hx, (rz - 36 + (z - Z_NUT - 32) * 1.7) * .5) - 1.6
    return np.maximum(smin(hx, rcyl(rz, z, 41, Z_NUT - 1, Z_NUT + 7, 2.5), 3), 17.2 - rz)
field_obj("valve_body", body, (-146, -172, -172), (146, 172, 197), 2.6, BLUE, VF)
field_obj("bonnet", bonnet, (-138, -138, 196), (138, 138, 394), 2.2, BLUE, VF)
wh = field_obj("handwheel", wheel, (-174, -174, 440), (174, 174, 485), 1.9, IRON, None, hero)
nt = field_obj("stem_nut", nut_f, (-43, -43, 482), (43, 43, 520), 1.0, BRASS, None, hero, 2.0)

# gasket, bonnet bolts, gland, pipe flange bolts
k = Kit(); k.lathe([(Z_BF - 1.7, 133.6), (Z_BF + 1.7, 133.6)], GASKET, 128)
for i in range(8):
    a = 22.5 + 45 * i; T = RZ(a) @ TR(117, 0, 0); k.T = T @ TR(0, 0, Z_BF + 22.5) @ RZ(37 * i); k.nut(27, 14, ZINC, 16); k.stud(8, 16, 24 + (i % 3) * 1.5, ZINC); k.T = T @ TR(0, 0, Z_BF - 23.5) @ RX(180) @ RZ(20 * i); k.nut(27, 13, ZINC, 16)
k.T = Matrix.Identity(4); k.lathe([(306, 25), (316, 25)], STEEL, 48)
ov = [(33 * math.cos(t) * (1 if abs(math.sin(t)) < .5 else 1), 60 * math.sin(t)) for t in (2 * PI * i / 64 for i in range(64))]; k.prism(ov, 316, 328, DARK, 1.2); k.lathe([(328, 27), (333, 26), (333, 18)], DARK, 48)
for s in (-1, 1): k.T = TR(0, 47 * s, 328) @ RZ(10 * s); k.nut(19, 10, STEEL, 11); k.stud(6, 10, 34, STEEL, 1.75); k.T = TR(0, 47 * s, 304); k.stud(6, 0, 14, STEEL, 1.75)
k.T = TR(0, -139, 52) @ RX(90); k.nut(30, 13, ZINC, 19); k.obj("valve_fixings", VF)
k = Kit(); X90 = RY(90)
for s in (-1, 1):
    for i in range(8):
        a = 22.5 + 45 * i; T = RX(a) @ TR(0, 0, BR); k.T = T @ TR(s * 176.5, 0, 0) @ RY(90 * s) @ RZ(29 * i + 8 * s); k.nut(32, 17, ZINC, 19); k.stud(10, 20, 30 + (i * 3 % 5), ZINC); k.T = T @ TR(s * 117.5, 0, 0) @ RY(-90 * s) @ RZ(13 * i); k.nut(32, 15, ZINC, 19)
k.obj("flange_bolts", VF)

# the main: weld-neck flanges, welds, pipe
k = Kit(); k.T = X90
for s in (-1, 1):
    k.T = RY(90 * s); k.lathe([(144.2, 150), (147.8, 150)], GASKET, 128)
    k.lathe([(148, 160), (148, FR_ - 2), (150, FR_), (174, FR_), (176, FR_ - 2), (176, 134), (180, 129), (212, PR + 1.5), (222, PR)], PIPE, 160, cap=False)
    k.lathe([(219, PR), (221, PR + 2.4), (224, PR + 3.2), (227, PR + 2.4), (229, PR)], PIPE, 160, cap=False); k.lathe([(222, PR), (3200 if s > 0 else 1700, PR)], PIPE, 160, cap=False)
k.T = X90; k.lathe([(-900, PR), (-898, PR + 3), (-893, PR + 3), (-891, PR)], PIPE, 160, cap=False); k.obj("water_main")

# ── the drive: plate, gearmotor, chain wheels, chain ─────────────────────────
CP, N1, N2 = 25.4, 27, 11; R1, R2 = N1 * CP / (2 * PI), N2 * CP / (2 * PI); NL = 44
def chain_len(c): b = math.asin((R1 - R2) / c); return 2 * c * math.cos(b) + R1 * (PI + 2 * b) + R2 * (PI - 2 * b)
lo_, hi_ = 160.0, 500.0
for _ in range(60): m_ = (lo_ + hi_) / 2; lo_, hi_ = (m_, hi_) if chain_len(m_) < NL * CP else (lo_, m_)
CC, BETA, DDIR = lo_, math.asin((R1 - R2) / lo_), -14.0; DF = RZ(DDIR)     # chain frame: big wheel at the origin, small one on +x
print("chain: %d links, centres %.1f mm, wheels %.1f and %.1f mm" % (NL, CC, R1, R2))
def on_chain(s):
    """Point on the chain line at distance s, starting where the upper straight leaves the small wheel, running anticlockwise."""
    s %= NL * CP; b = BETA; run_ = CC * math.cos(b); a1 = R1 * (PI + 2 * b); n = Vector((math.sin(b), math.cos(b)))
    if s < run_: p0, p1 = Vector((CC, 0)) + R2 * n, R1 * n; return p0 + (p1 - p0) * (s / run_)
    s -= run_
    if s < a1: a = PI / 2 - b + s / R1; return Vector((math.cos(a), math.sin(a))) * R1
    s -= a1
    if s < run_: n2 = Vector((n.x, -n.y)); p0, p1 = R1 * n2, Vector((CC, 0)) + R2 * n2; return p0 + (p1 - p0) * (s / run_)
    s -= run_; a = -PI / 2 + b + s / R2; return Vector((CC + R2 * math.cos(a), R2 * math.sin(a)))
def toothed(k, n, R, t, bore, mat, holes=0):
    """Chain wheel: seats of the roller's radius between tapered teeth; lightening holes are drawn as a second outline."""
    rr, out = 8.1, []
    for i in range(n):
        for j in range(16):
            u = (j / 16 - .5); a = 2 * PI * (i + u) / n; ph = abs(u) * 2 * PI * R / n
            r = R - math.sqrt(max(rr * rr - ph * ph, 0)) if ph < rr * .93 else R - 3 + (ph - rr * .93) / (CP / 2 - rr * .93) * 10.5
            out.append((r * math.cos(a), r * math.sin(a)))
    m = len(out); vs, fs = [], []
    if holes:
        inn = [];
        for j in range(m): inn.append((R * .82 * math.cos(2 * PI * j / m - PI / n), R * .82 * math.sin(2 * PI * j / m - PI / n)))
        for ring, z in ((inn, -t / 2), (out, -t / 2 + 1), (out, t / 2 - 1), (inn, t / 2), (inn, -t / 2)): vs += [(x, y, z) for x, y in ring]
        k.add(vs, [(l * m + j, l * m + (j + 1) % m, (l + 1) * m + (j + 1) % m, (l + 1) * m + j) for l in range(4) for j in range(m)], mat)
        for h in range(holes):                                     # flat arms between rim and hub
            a = 2 * PI * h / holes; o = k.T.copy(); k.T = o @ Matrix.Rotation(a, 4, 'Z'); k.prism([(bore - 4, -17), (R * .84, -13), (R * .84, 13), (bore - 4, 17)], -t / 2 + 1.5, t / 2 - 1.5, mat, .8); k.T = o
    else: k.prism(out, -t / 2, t / 2, mat, .8)
k = Kit(); k.T = TR(0, 0, Z_CH); toothed(k, N1, R1, 14, 44, DARK, 5); k.T = Matrix.Identity(4); k.lathe([(Z_HEAD1 + .5, 44), (Z_HEAD1 + 2, 46), (440, 46), (442, 44)], DARK, 96)
cw = k.obj("chain_wheel", None, hero)
sp_root = bpy.data.objects.new("pinion_axis", None); COLL.objects.link(sp_root); sp_root.parent = hero; pc = DF @ Vector((CC, 0, 0)); sp_root.location = (pc.x * MM, pc.y * MM, 0)
k = Kit(); k.T = TR(0, 0, Z_CH); toothed(k, N2, R2, 14, 20, DARK); k.T = Matrix.Identity(4); k.lathe([(396, 25), (398, 27), (412, 27)], DARK, 48); k.lathe([(428, 27), (440, 27), (442, 25)], DARK, 48); k.lathe([(384, 15), (447, 15), (449, 13)], STEEL, 40); k.box(-4, 4, 11, 19, 436, 447, STEEL, .5)
k.T = TR(26, 0, 435) @ RY(90); k.lathe([(0, 4), (3, 4)], ZINC, 16); pin = k.obj("pinion", None, sp_root)

# chain links: rollers and inner plates; pins and outer plates; two bright new links show how far it has run
def plate8(k, z0, z1, mat, hw=11.2, waist=8.2):
    o = [(CP + hw * math.cos(a), hw * math.sin(a)) for a in (math.radians(-125 + 250 * i / 20) for i in range(21))] + [(CP / 2, waist)] + [(hw * math.cos(a), hw * math.sin(a)) for a in (math.radians(55 + 250 * i / 20) for i in range(21))] + [(CP / 2, -waist)]; k.prism(o, z0, z1, mat, .6)
def link_mesh(name, outer, mat):
    k = Kit()
    for s in (-1, 1): z = 12.9 if outer else 9.4; k.T = TR(0, 0, -z if s < 0 else z); plate8(k, -1.6, 1.6, mat)
    for x in (0, CP):
        k.T = TR(x, 0, 0)
        if outer: k.lathe([(-17.2, 3.2), (-16.6, 3.9), (16.6, 3.9), (17.2, 3.2)], LINK2, 20)
        else: k.lathe([(-7.7, 7.6), (-7.2, 7.95), (7.2, 7.95), (7.7, 7.6)], LINK2, 28)
    o = k.obj(name, None, None); me = o.data; bpy.data.objects.remove(o); return me
LM = [link_mesh("link_in", False, LINK), link_mesh("link_out", True, LINK), link_mesh("link_out_new", True, LINK2)]
ch_root = bpy.data.objects.new("chain_frame", None); COLL.objects.link(ch_root); ch_root.parent = hero; ch_root.matrix_local = DF @ TR(0, 0, Z_CH * MM); LINKS = []
for i in range(NL): o = bpy.data.objects.new("link_%02d" % i, LM[0] if i % 2 == 0 else (LM[2] if i % 22 == 1 else LM[1])); COLL.objects.link(o); o.parent = ch_root; LINKS.append(o)
S0 = CC * math.cos(BETA) + (R1 * (PI / 2 + BETA))                      # a roller sits here at frame 1: on the axis, far side of the big wheel
def link_pose(i, f): s = S0 + i * CP + R1 * wheel_at(f); a, b = on_chain(s), on_chain(s + CP); return a.x, a.y, math.atan2(b.y - a.y, b.x - a.x)
W0 = math.radians(DDIR + 180)             # the phases that put a tooth gap under a roller
# phase of the pinion: a roller's place on its arc at frame 1
_run = CC * math.cos(BETA); _arc0 = 2 * _run + R1 * (PI + 2 * BETA); _k = math.ceil((_arc0 - S0) / CP); P0 = math.radians(DDIR) + (-PI / 2 + BETA + (S0 + _k * CP - _arc0) / R2)

# bracket plate, clamped round the yoke head, with the gearbox hung below it
def hull(c, R0, c2, w, l):
    a = [(R0 * math.cos(t), R0 * math.sin(t)) for t in (math.radians(62 + 236 * i / 40) for i in range(41))]; return a + [(c2 - l, -w), (c2 + l - 10, -w), (c2 + l, -w + 10), (c2 + l, w - 10), (c2 + l - 10, w), (c2 - l, w)]
k = Kit(); k.T = DF; k.prism(hull(0, 62, CC, 66, 66), 370, 382, PLATE, 1.2)
for x, y in ((CC - 50, -50), (CC + 50, -50), (CC - 50, 50), (CC + 50, 50)): k.T = DF @ TR(x, y, 382) @ RZ(x + y); k.nut(17, 9, ZINC, 10); k.stud(5, 9, 15, ZINC, 1.5)
for a in (75, 165, 255, 330): k.T = DF @ RZ(a) @ TR(53, 0, 382); k.nut(13, 8, ZINC, 8)
for y in (-40, 40): k.T = DF @ TR(0, y, 0) @ RX(90); k.prism([(44, 370), (CC - 62, 370), (CC - 62, 360), (66, 318), (44, 318)], -4, 4, PLATE, .8)
k.T = DF; k.lathe([(338, 47), (340, 49), (368, 49), (370, 47)], PLATE, 64); k.T = DF @ TR(CC, 0, 0); k.lathe([(382, 30), (386, 30), (387, 27), (387, 16)], DARK, 48); k.obj("bracket", VF)
MDIR = 25.0 - DDIR; GF = DF @ TR(CC, 0, 0) @ RZ(MDIR)                # gearbox frame: the motor leaves along +x
def gbox(x, y, z):
    d = rbox(x, y, z, (0, 0, 316), (112, 104, 104), 9); d = smin(d, rcyl(np.hypot(y, z - 312), x, 50, 40, 74, 3), 8); d = smin(d, rcyl(np.hypot(y, z - 312), -x, 34, 40, 66, 3), 6); d = smin(d, rcyl(np.hypot(x, y), z, 42, 256, 280, 3), 6)
    for i in range(5): d = smin(d, rbox(x, y, z, (0, 0, 288 + 14 * i), (104, 113, 4.2), 1.5), 3)
    return d
field_obj("gearbox", gbox, (-68, -58, 254), (76, 58, 370), 2.0, GBOX, VF @ Matrix.Translation(GF.translation * MM) @ GF.to_3x3().to_4x4())
k = Kit(); k.T = GF @ TR(0, 0, 312) @ RY(90); ML0, ML1 = 74, 252
k.lathe([(ML0, 66), (ML0, 70), (ML0 + 2, 71), (ML0 + 13, 71), (ML0 + 15, 69), (ML0 + 15, 50)], MOTOR, 96, cap=False); k.lathe([(ML0 + 15, 50), (ML1 - 48, 50)], MOTOR, 96, cap=False)
for i in range(36):
    o = k.T.copy(); k.T = o @ RZ(10 * i); k.box(47, 61, -1.3, 1.3, ML0 + 19, ML1 - 52, MOTOR, .5); k.T = o
k.lathe([(ML1 - 52, 50), (ML1 - 52, 62), (ML1 - 50, 63.5), (ML1 - 8, 63.5), (ML1 - 2, 60), (ML1, 54), (ML1, 48)], MOTOR, 96, cap=False); k.lathe([(ML1 - 3, 50), (ML1 - 3, 3)], HOLE, 64)
for r in (14, 26, 38, 48): k.lathe([(ML1 - 1, r - 1.2), (ML1 + 1, r), (ML1 - 1, r + 1.2)], STEEL, 64, cap=False)
for a in (45, 135, 225, 315): o = k.T.copy(); k.T = o @ RZ(a) @ TR(62, 0, ML0) @ RX(180); k.nut(13, 8, ZINC, 7.5); k.T = o
k.T = GF @ TR(150, -58, 312) @ RX(90); k.box(-34, 34, -30, 30, 0, 26, MOTOR, 3); k.box(-36, 36, -32, 32, 26, 34, MOTOR, 2)                    # terminal box with its cable
for x in (-29, 29):
    for y in (-25, 25): o = k.T.copy(); k.T = o @ TR(x, y, 34); k.lathe([(0, 3.8), (2, 3.8), (2.8, 2.4)], ZINC, 16); k.T = o
g0 = k.T.copy(); k.T = g0 @ TR(0, -30, 13) @ RX(90); k.nut(24, 9, DARK); k.lathe([(9, 9), (18, 9), (20, 7)], DARK, 32); k.obj("motor", VF)
gl = VF @ g0 @ Vector((0, -48, 13)); k = Kit(); k.tube([gl, gl + (VF @ g0).to_3x3() @ Vector((0, -30, 0)), Vector((gl.x + 12, gl.y + 70, gl.z - 95)), Vector((gl.x + 40, gl.y + 230, gl.z - 110)), Vector((gl.x + 60, gl.y + 420, gl.z - 180)), Vector((gl.x + 70, gl.y + 470, -500))], 6.5, RUBBER, 20, 6.0); k.obj("motor_cable")

# ── the rising stem ──────────────────────────────────────────────────────────
def stem():
    z = np.arange(338.0, 560.0, .75); n = 96; th = np.arange(n) * 2 * PI / n; Zg, Tg = np.meshgrid(z, th, indexing='ij'); u = (Zg / (LEAD / 2) + Tg / PI) % 1.0        # two starts, left hand: z falls as the angle grows
    t = np.abs(u - .5) * 2; deep = np.clip((t - .38) / .30, 0, 1); fade = np.clip((Zg - 372) / 4, 0, 1); r = 17.0 - 3.1 * deep * fade - np.maximum(Zg - 556, 0) * 1.0
    v = np.stack([r * np.cos(Tg), r * np.sin(Tg), Zg], -1).reshape(-1, 3); m = len(z); k = Kit(); k.add([tuple(p) for p in v], [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)], STEM, True)
    o = k.obj("stem", None, hero); at = o.data.attributes.new("deep", 'FLOAT', 'POINT'); at.data.foreach_set("value", (deep * fade).reshape(-1).astype(np.float32)); return o
st = stem(); k = Kit(); k.lathe([(556, 13.0), (559.4, 12.6), (559.4, 4.4)], STEEL, 64, cap=False); k.lathe([(559.4, 4.4), (554, .5)], HOLE, 32, cap=False); k.lathe([(230, 14), (338, 14)], STEEL, 48)
k.lathe([(341, 15), (341, 25), (342, 26), (352, 26), (353, 25), (353, 15)], STEEL, 48); k.box(-6, 6, -60, -22, 343.5, 350.5, STEEL, .8); k.obj("stem_ends", None, st)                          # travel pointer, clamped on the stem

# ── pressure gauge on its cock ───────────────────────────────────────────────
GX, GZ, GR = -352.0, 292.0, 62.0; CAMAZ = math.radians(-32); G0 = TR(GX, 0, GZ) @ RZ(-24) @ RX(90)                       # dial faces the lens, z out of the dial
k = Kit(); k.T = TR(GX, 0, 0); k.lathe([(96, 30), (112, 28), (118, 22), (132, 21), (133, 19)], PIPE, 64); k.T = TR(GX, 0, 131) @ RZ(12); k.nut(30, 14, STEEL); k.lathe([(12, 11), (40, 11)], STEEL, 32)
k.T = TR(GX, 0, 160) @ RZ(-24); k.lathe([(-6, 15), (-5, 17), (5, 17), (6, 15)], STEEL, 6, False); k.lathe([(6, 14), (28, 14)], STEEL, 40); k.lathe([(28, 15), (29, 17), (39, 17), (40, 15)], STEEL, 6, False)
k.T = TR(GX, 0, 177) @ RZ(-24) @ RX(90); k.lathe([(-15, 11), (20, 11), (21, 10)], STEEL, 32); k.nut(0.1, .1, STEEL); k.T = k.T @ TR(0, 0, 21); k.prism([(-7, -8), (7, -8), (6, 58), (3, 62), (-3, 62), (-6, 58)][::-1], 0, 4.5, DARK, .8); k.T = k.T @ TR(0, 0, 4.5); k.nut(12, 6, ZINC)
k.T = TR(GX, 0, 199) @ RZ(5); k.lathe([(-2, 9), (10, 9)], STEEL, 32); k.lathe([(8, 12), (9, 13.5), (25, 13.5), (26, 12)], STEEL, 6, False); k.lathe([(26, 10), (34, 10)], STEEL, 32)
k.T = G0 @ TR(0, 0, -14); k.lathe([(-20, GR - 6), (-18, GR - 2), (10, GR - 2), (10, GR + 5), (12, GR + 7), (22, GR + 7), (25.5, GR + 4), (26, GR + .5), (24, GR - 1.5), (14, GR - 2)], DARK, 160, cap=False); k.lathe([(-20, GR - 6), (-20, 2)], DARK, 96, cap=False)
k.lathe([(11.0, GR - 1), (11.1, .5)], DIAL, 96, cap=False)
def tick(a, r0, r1, w): o = G0 @ TR(0, 0, -2.7); k.T = o @ Matrix.Rotation(a, 4, 'Z'); k.add([(-w / 2, r0, 0), (w / 2, r0, 0), (w / 2, r1, 0), (-w / 2, r1, 0)], [(0, 1, 2, 3)], INK)
for i in range(31): M5 = i % 5 == 0; tick(math.radians(135 - 9 * i), 41 if M5 else 47, 54, 2.8 if M5 else 1.4)
k.T = G0 @ TR(0, 0, -3); k.lathe([(0, 6.5), (5, 6.2), (6, 5)], INK, 40); k.obj("gauge")
k = Kit(); k.prism([(-2.6, -17), (2.6, -17), (1.9, 20), (.7, 50), (-.7, 50), (-1.9, 20)], -.5, .5, NEEDLE, .2); needle = k.obj("needle"); needle.matrix_world = G0
k = Kit(); k.T = G0; k.lathe([(6.5, GR - 1.6)] + [(6.5 + 4.6 * (1 - u * u), (GR - 1.6) * u) for u in (.9, .8, .7, .6, .5, .4, .3, .2, .1, .01)], PANE, 96, cap=False); k.obj("gauge_glass")

# ── the plant room behind ────────────────────────────────────────────────────
FLOOR_Z = -900.0
def flange_pair(k, T, r, mat):
    k.T = T; R = r * 1.55
    for s in (0, 1): z = -26 + 27 * s; k.lathe([(z, r), (z, R - 2), (z + 2, R), (z + 23, R), (z + 25, R - 2), (z + 25, r)], mat, 64, cap=False)
    n = 8
    for i in range(n): k.T = T @ RZ(360 * i / n) @ TR(r * 1.3, 0, 25); k.nut(24, 13, ZINC, 14); k.T = T @ RZ(360 * i / n) @ TR(r * 1.3, 0, -26) @ RX(180); k.nut(24, 13, ZINC, 14)
def small_valve(k, T, r, mat):
    """Gate valve on a pipe running along T's x; its wheel up T's z."""
    k.T = T @ RY(90); k.lathe([(-r * 1.6, r), (-r * 1.6, r * 1.6), (-r * 1.35, r * 1.6), (-r * 1.35, r * 1.1), (0, r * 1.3), (r * 1.35, r * 1.1), (r * 1.35, r * 1.6), (r * 1.6, r * 1.6), (r * 1.6, r)], mat, 48, cap=False)
    k.T = T; k.lathe([(0, r), (r * 1.6, r * .95), (r * 1.6, r * 1.35), (r * 1.95, r * 1.35), (r * 1.95, r * .8), (r * 2.6, r * .42), (r * 3.2, r * .36)], mat, 40); k.lathe([(r * 3.2, r * .17), (r * 4.7, r * .17)], STEEL, 20)
    zc = r * 3.7; Rw = r * 1.5; k.sweep([Vector((Rw * math.cos(t), Rw * math.sin(t), zc)) for t in (2 * PI * i / 48 for i in range(49))], r * .12, DARK, 14)
    for i in range(5): t = 2 * PI * i / 5; k.sweep([Vector((0, 0, zc - 4)), Vector((Rw * math.cos(t), Rw * math.sin(t), zc))], r * .09, DARK, 10)
def hanger(k, x, y, z, r):
    k.T = TR(x, y, z) @ RX(90); k.lathe([(-20, r + 1), (-20, r + 8), (20, r + 8), (20, r + 1)], ZINC, 48, cap=False); k.T = TR(x, y, z); k.box(-16, 16, -6, 6, r + 4, r + 46, ZINC, 1); k.lathe([(r + 40, 7), (2600, 7)], ZINC, 14); k.T = TR(x, y, z + r + 46); k.nut(24, 14, ZINC)
def pump(k, x, y, zb, s, mat):
    """In-line circulating pump in a riser: volute with side flanges, lantern, finned upright motor."""
    k.T = TR(x, y, zb) @ Matrix.Scale(s, 4); k.lathe([(-70, 70), (-60, 130), (-20, 158), (20, 158), (60, 130), (75, 90), (75, 120), (92, 120), (92, 80), (150, 72), (150, 125), (168, 125)], mat, 64)
    k.lathe([(168, 108), (430, 108)], MOTOR, 64)
    for i in range(32): o = k.T.copy(); k.T = o @ RZ(360 / 32 * i); k.box(104, 126, -2.5, 2.5, 178, 420, MOTOR, .8); k.T = o
    k.lathe([(420, 112), (420, 128), (424, 131), (492, 131), (506, 122), (512, 96), (512, 1)], MOTOR, 64); o = k.T.copy(); k.T = o @ TR(0, -118, 290) @ RX(90); k.box(-52, 52, -48, 48, 0, 60, MOTOR, 5); k.T = o
    for sg in (-1, 1): k.T = o @ RY(90 * sg); k.lathe([(80, 78), (225, 72), (225, 130), (247, 130), (247, 72)], mat, 48)
k = Kit()
y, z, r = 1450, 215, 98; k.T = TR(0, y, z) @ RY(90); k.lathe([(-1200, r), (4200, r)], PIPE, 64); flange_pair(k, TR(690, y, z) @ RY(90), r, PIPE); flange_pair(k, TR(1730, y, z) @ RY(90), r, PIPE); hanger(k, 330, y, z, r); hanger(k, 1330, y, z, r)
y, z, r = 2050, 1010, 62; k.T = TR(0, y, z) @ RY(90); k.lathe([(-600, r), (4600, r)], PIPE2, 48); flange_pair(k, TR(900, y, z) @ RY(90), r, PIPE2); hanger(k, 560, y, z, r); hanger(k, 2120, y, z, r)
for px in (560, 1950, 2750):                                       # a row of pumps between their pipes
    pump(k, px, 2450, 120, 1.0, PIPE3); zc = 120
    for sg in (-1, 1): k.T = TR(px, 2450, zc) @ RY(90 * sg); k.lathe([(247, 72), (300, 72)], PIPE, 40); k.elbow((px + sg * 400, 2450, zc), (sg, 0, 0), (0, 0, -1 if sg < 0 else 1), 100, 72, PIPE)
    k.T = TR(px - 400, 2450, 0); k.lathe([(-900, 72), (zc - 100, 72)], PIPE, 40); k.T = TR(px + 400, 2450, 0); k.lathe([(zc + 100, 72), (2600, 72)], PIPE, 40); small_valve(k, TR(px + 400, 2450, 560) @ RX(90) @ RZ(90), 72, PIPE3)
k.obj("plant")
WY, WX0, WX1, WZ0, WZ1 = 4200, 2050, 4150, 450, 2100
k = Kit(); k.box(-3000, WX0, WY, WY + 300, FLOOR_Z, 3400, WALL, 1); k.box(WX1, 8000, WY, WY + 300, FLOOR_Z, 3400, WALL, 1); k.box(WX0, WX1, WY, WY + 300, FLOOR_Z, WZ0, WALL, 6); k.box(WX0, WX1, WY, WY + 300, WZ1, 3400, WALL, 1)
for x in range(-600, 7000, 1200):                                  # joints and tie holes of the formwork, a pier
    k.box(x - 7, x + 7, WY - 4, WY + 2, FLOOR_Z, 400, HOLE, 1)
    for zz in (-300, 250):
        for dx in (300, 900): k.T = TR(x + dx, WY - 2, zz) @ RX(90); k.lathe([(0, 17), (1, 17)], HOLE, 20); k.T = Matrix.Identity(4)
k.box(-3000, 8000, WY - 5, WY + 1, -80, -68, HOLE, 1); k.box(1720, 2060, WY - 220, WY, FLOOR_Z, 3400, WALL, 12); k.box(-3000, 8000, -4000, WY, FLOOR_Z - 50, FLOOR_Z, FLOOR, 1); k.box(WX0 - 60, WX1 + 60, WY - 60, WY + 40, WZ0 - 40, WZ0, WALL, 6)
k.box(WX0, WX1, WY + 180, WY + 185, WZ0, WZ1, WIN, 1); nx, nz = 5, 4
for i in range(nx + 1): x = WX0 + (WX1 - WX0) * i / nx; k.box(x - 20, x + 20, WY + 130, WY + 175, WZ0, WZ1, FRAME, 3)
for i in range(nz + 1): zz = WZ0 + (WZ1 - WZ0) * i / nz; k.box(WX0, WX1, WY + 135, WY + 170, zz - 18, zz + 18, FRAME, 3)
lx, lz = 1400, 960; k.T = TR(lx, WY - 6, lz) @ RX(90)                   # a bulkhead lamp: cast base, glass, wire guard, bulb
k.lathe([(0, 105), (30, 105), (40, 98), (40, 78)], MOTOR, 48); k.lathe([(40, 74), (90, 66), (125, 42), (136, 2)], GLASS, 48); k.lathe([(42, 14), (70, 30), (95, 30), (112, 2)], LAMP, 24); o = k.T.copy()
for a in (0, 90): k.T = o @ RZ(a + 20); k.sweep([Vector((92 * math.cos(t), 0, 36 + 112 * math.sin(t))) for t in (PI * i / 20 for i in range(21))], 5, DARK, 10)
k.T = o; k.sweep([Vector((78 * math.cos(t), 78 * math.sin(t), 98)) for t in (2 * PI * i / 40 for i in range(41))], 5, DARK, 10); k.T = TR(lx, WY - 22, 0); k.lathe([(lz + 100, 10), (3400, 10)], ZINC, 12); k.T = Matrix.Identity(4)
k.obj("room")
for me, idx in LATE: me["_i"] = 0
MATS = [MF[n]() for n in NAMES]
for me, idx in LATE:
    used = sorted(set(idx)); mp = {m: i for i, m in enumerate(used)}
    for m in used: me.materials.append(MATS[m])
    me.polygons.foreach_set("material_index", [mp[m] for m in idx]); me.update()

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l_ = bpy.data.lights.new(name, 'AREA'); l_.color = col; l_.energy = energy; l_.shape = 'RECTANGLE'; l_.size = size; l_.size_y = sy or size
    if spread: l_.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l_); COLL.objects.link(o); a, b = Vector(loc), Vector(target); o.location = a; o.rotation_euler = (b - a).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = False; return o
WARM, COOL = (1.0, .72, .45), (.60, .77, 1.0)
area("key", WARM, 28, .42, (-1.15, -1.25, 1.35), (0, -.1, .2), sy=.30, spread=75)
area("window_near", COOL, 30, 1.5, (1.5, 1.0, 1.7), (.05, -.05, .2), sy=1.0, spread=110)
area("under", (.85, .90, 1.0), 5, .5, (.75, -1.2, .12), (.12, -.12, .30), spread=80)
area("fill", COOL, 7, 1.8, (.9, -2.2, .7), (.1, 0, .15), sy=1.2)
area("glass_card", COOL, 1.3, .30, (-.80, -2.45, .62), (GX * MM, 0, GZ * MM), sy=.70)                       # a window behind the lens, seen in the gauge's glass
area("room_win", COOL, 120, 2.0, (3.2, 3.9, 1.7), (1.4, 1.6, -.2), sy=1.4, spread=130)
area("room_lamp", WARM, 30, .5, (.1, 1.9, 2.1), (1.0, 2.7, .4), spread=110)
area("bulkhead", WARM, 5, .22, (1.40, 3.9, .98), (1.40, 4.2, .90))
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (.012, .015, .018, 1)

# ── camera and keys ──────────────────────────────────────────────────────────
AIM, FOCUS, DIST, EL, AZ = Vector((52.0, -40.0, 284.0)), Vector((-20.0, -175.0, 330.0)), 2300.0, math.radians(-3.5), CAMAZ
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.lens = 74; cam.dof.use_dof = True; cam.dof.aperture_fstop = 4.0; cam.dof.aperture_blades = 9; cam.clip_start = .05; cam.clip_end = 60
co = bpy.data.objects.new("cam", cam); COLL.objects.link(co); sc.camera = co
def cam_at(f):
    ph = 2 * PI * (f - 1) / NF; push = .5 - .5 * math.cos(ph); az = AZ + math.radians(2.2) * math.sin(ph); el = EL + math.radians(.7) * push; d = DIST - 110 * push
    loc = AIM + d * Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))); v = (AIM - loc).normalized(); return loc * MM, v.to_track_quat('-Z', 'Y').to_euler(), (FOCUS - loc).dot(v) * MM
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("|301-1|: camera %.1e m, wheel %.1e rad, stem %.1e mm, needle %.1e rad, links %.1e" % ((a[0] - b[0]).length, abs(wheel_at(1) - wheel_at(301)), abs(stem_at(1) - stem_at(301)), abs(needle_at(1) - needle_at(301)), max(abs(x - y) for i in range(NL) for x, y in zip(link_pose(i, 1), link_pose(i, 301)))))
    v = [math.degrees(wheel_at(f + 1) - wheel_at(f)) for f in range(1, 301)]; print("wheel: up to %.2f deg a frame (spokes 72); chain %.2f mm a frame (pitch %.1f); stem rises %.1f mm" % (max(v), math.radians(max(v)) * R1, CP, max(stem_at(f) for f in range(1, 301)))); raise SystemExit
FR = list(range(-4, NF + 8))                                         # the whole loop, whatever is rendered
def keys(o, path, rows):
    """rows: one tuple of channel values per frame in FR; straight lines between frames."""
    n = len(rows[0]); cur = getattr(o, path)
    if n == 1 and isinstance(cur, float): setattr(o, path, rows[0][0]); o.keyframe_insert(path, frame=FR[0])
    else: setattr(o, path, rows[0]); o.keyframe_insert(path, frame=FR[0])
    bag = o.animation_data.action.layers[0].strips[0].channelbags[0]
    for c in range(n):
        fc = next(q for q in bag.fcurves if q.data_path == path and q.array_index == c); fc.keyframe_points.add(len(FR) - 1); fc.keyframe_points.foreach_set("co", [v for f, r in zip(FR, rows) for v in (f, r[c])]); fc.keyframe_points.foreach_set("interpolation", [1] * len(FR)); fc.update()
def smooth(rows, ang):                                               # angles without jumps of a whole turn
    out = [list(rows[0])]
    for r in rows[1:]:
        r = list(r)
        for c in ang: r[c] += 2 * PI * round((out[-1][c] - r[c]) / (2 * PI))
        out.append(r)
    return out
cs = [cam_at(f) for f in FR]; keys(co, "location", [tuple(c[0]) for c in cs]); keys(co, "rotation_euler", smooth([tuple(c[1]) for c in cs], (0, 1, 2))); keys(cam.dof, "focus_distance", [(c[2],) for c in cs]) if False else None
for f, c in zip(FR, cs): cam.dof.focus_distance = c[2]; cam.dof.keyframe_insert("focus_distance", frame=f)
for o in (wh, nt): keys(o, "rotation_euler", [(0, 0, wheel_at(f)) for f in FR])
keys(cw, "rotation_euler", [(0, 0, W0 + wheel_at(f)) for f in FR]); keys(pin, "rotation_euler", [(0, 0, P0 + wheel_at(f) * N1 / N2) for f in FR]); keys(st, "location", [(0, 0, stem_at(f) * MM) for f in FR])
for i, o in enumerate(LINKS):
    q = smooth([link_pose(i, f) for f in FR], (2,)); keys(o, "location", [(a * MM, b * MM, 0) for a, b, _ in q]); keys(o, "rotation_euler", [(0, 0, c) for _, _, c in q])
eu = [(G0 @ Matrix.Rotation(needle_at(f), 4, 'Z')).to_euler() for f in FR]; needle.location = (G0.translation + G0.to_3x3() @ Vector((0, 0, 1.2))) * MM; keys(needle, "rotation_euler", smooth([tuple(e) for e in eu], (0, 1, 2)))

# ── render ───────────────────────────────────────────────────────────────────
# persistent data stays off: with it, parts that stop moving keep wrong shading, and sections of the loop would not match
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF; sc.render.use_persistent_data = False; sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 2; cy.transparent_max_bounces = 6
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'; sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
if A.border: b_ = [float(v) for v in A.border.split(',')]; sc.render.use_border = sc.render.use_crop_to_border = True; sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = b_
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f); t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
