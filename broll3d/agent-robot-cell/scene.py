"""agent-robot-cell: a modern automation cell, path-traced in Blender Cycles. Built from nothing every run.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--check]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s) and loops seamlessly (frame 301 == frame 1).
Run every render through the shared lock:  flock /home/user/broll3d/cycles.lock python3 scene.py ...

What is seen: three six-axis industrial arms (white and graphite paint, scuffed, with dress-pack cables that flex over
the joints) run a cyclic parcel task. Line 1 (foreground): parcels ride the infeed belt to an end stop, arm R1 picks
each one with a four-cup vacuum gripper, turns it 90 degrees and sets it on an inspection plate lit by cyan machine-
vision bars; arm R2 picks it from the plate, turns it back and places it on the outfeed belt. Line 2 (behind a mesh
safety fence, out of focus): arm R3 transfers parcels from belt to belt. One parcel every 5 s per line; the two parcel
sizes alternate, so every motion repeats exactly every 10 s. Kinematics are solved analytically per frame (IK for the
wrist centre, tool always vertical) and baked as linear per-frame keys, so motion blur is correct.
Camera: 42 mm, f/2.8, a slow push-in that eases back out over the loop (cosine with a time warp: ~6 s in, ~4 s out).
Colour as light: cyan-white overhead task fixtures, cyan vision bars, steady amber stack lights, warm high-bay rim,
violet/indigo haze in the shadows. Surfaces keep real colours (white/graphite paint, kraft cardboard, aluminium, concrete).
"""
import argparse, math, os, sys, time
import numpy as np
import bpy, bmesh
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--check", action="store_true")
ap.add_argument("--threads", type=int, default=0)
A = ap.parse_args(argv)
if A.preview: A.res, A.samples = "640x360", 12
W, H = (int(v) for v in A.res.lower().split("x"))

FPS, NF = 30, 300
TP = 5.0            # one parcel per line every 5 s
V = 0.25            # belt speed m/s (2.5 m per loop: belt texture period 0.5 m -> whole periods)
ZB = 0.80           # belt / plate top
VAR = [(0.34, 0.26, 0.20), (0.30, 0.23, 0.15)]   # parcel lx, ly, h (alternate: n % 2)
PI = math.pi

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
COLL = sc.collection

# =============================================================================== materials
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0, aniso=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    b.inputs["Anisotropic"].default_value = aniso
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

def _n(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items(): n.inputs[k].default_value = v
    return n

def noise(nt, scale, detail=6.0, rough=0.6, vec=None, dim=None):
    n = _n(nt, "ShaderNodeTexNoise", Scale=scale, Detail=detail, Roughness=rough)
    if dim: n.noise_dimensions = dim
    if vec is not None: nt.links.new(vec, n.inputs["Vector"])
    return n

def mrange(nt, src, a, b, c, d):
    r = _n(nt, "ShaderNodeMapRange"); r.inputs[1].default_value = a; r.inputs[2].default_value = b
    r.inputs[3].default_value = c; r.inputs[4].default_value = d; nt.links.new(src, r.inputs[0]); return r.outputs[0]

def mixc(nt, fac, a, b):
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = 'RGBA'
    if isinstance(a, list): mx.inputs[6].default_value = a
    else: nt.links.new(a, mx.inputs[6])
    if isinstance(b, list): mx.inputs[7].default_value = b
    else: nt.links.new(b, mx.inputs[7])
    if isinstance(fac, float): mx.inputs[0].default_value = fac
    else: nt.links.new(fac, mx.inputs[0])
    return mx.outputs[2]

def math_(nt, op, a, b=None):
    m = nt.nodes.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: nt.links.new(v, m.inputs[i])
    return m.outputs[0]

def bump(nt, height, strength, dist=0.002):
    b = _n(nt, "ShaderNodeBump", Strength=strength, Distance=dist); nt.links.new(height, b.inputs["Height"])
    nt.links.new(b.outputs[0], nt.nodes["Principled BSDF"].inputs["Normal"]); return b

def paint(name, col, rough=0.36, scuff="#7a7c80", grime="#55565a", gamt=0.35, coat=0.2, scale=1.0, metal=0.0):
    """industrial enamel: low-frequency grime, sharp scuffs/chips (rougher, different colour), orange-peel bump"""
    m = mat(name, col, rough, metal, coat=coat); nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = noise(nt, 2.2 * scale, 3, 0.62, tc.outputs["Object"])
    g = mrange(nt, n1.outputs[0], 0.48, 0.78, 0.0, gamt)
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 1.0, 3.5); L.new(tc.outputs["Object"], mp.inputs["Vector"])
    n2 = noise(nt, 14.0 * scale, 5, 0.78, mp.outputs[0])
    s = mrange(nt, n2.outputs[0], 0.635, 0.665, 0.0, 1.0)
    c = mixc(nt, g, lin(col), lin(grime)); c = mixc(nt, s, c, lin(scuff)); L.new(c, b.inputs["Base Color"])
    r = mrange(nt, n1.outputs[0], 0.3, 0.75, rough - 0.06, rough + 0.12)
    r2 = math_(nt, 'MAXIMUM', r, mrange(nt, n2.outputs[0], 0.635, 0.665, 0.0, 0.62)); L.new(r2, b.inputs["Roughness"])
    cw = mrange(nt, n2.outputs[0], 0.62, 0.66, coat, 0.0); L.new(cw, b.inputs["Coat Weight"])
    n3 = noise(nt, 420.0, 1, 0.5, tc.outputs["Object"])
    h = math_(nt, 'ADD', math_(nt, 'MULTIPLY', n3.outputs[0], 0.25), mrange(nt, n2.outputs[0], 0.63, 0.67, 0.0, -0.6))
    bump(nt, h, 0.12, 0.002)
    return m

def brushed(name, col, rough=0.28, aniso=0.55, axis=(1.0, 40.0, 40.0)):
    m = mat(name, col, rough, 1.0, aniso=aniso); nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = axis
    L.new(tc.outputs["Object"], mp.inputs["Vector"]); n = noise(nt, 6.0, 4, 0.7, mp.outputs[0])
    L.new(mrange(nt, n.outputs[0], 0.3, 0.7, rough - 0.08, rough + 0.1), b.inputs["Roughness"])
    nd = noise(nt, 3.0, 2, 0.6, tc.outputs["Object"])
    L.new(mixc(nt, mrange(nt, nd.outputs[0], 0.5, 0.75, 0.0, 0.35), lin(col), lin("#5d5f63")), b.inputs["Base Color"])
    bump(nt, n.outputs[0], 0.05, 0.001)
    return m

def cardboard(name, col):
    m = mat(name, col, 0.86); nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    b.inputs["Specular IOR Level"].default_value = 0.35
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = noise(nt, 9.0, 3, 0.6, tc.outputs["Object"]); n2 = noise(nt, 60.0, 3, 0.7, tc.outputs["Object"])
    c = mixc(nt, mrange(nt, n1.outputs[0], 0.35, 0.7, 0.0, 1.0), lin(col), lin("#7d5a36"))
    c = mixc(nt, mrange(nt, n2.outputs[0], 0.62, 0.7, 0.0, 0.5), c, lin("#5f4328"))       # scuffs / dirt specks
    L.new(c, b.inputs["Base Color"])
    wv = _n(nt, "ShaderNodeTexWave", Scale=95.0, Distortion=1.5); wv.wave_type = 'BANDS'; L.new(tc.outputs["Object"], wv.inputs["Vector"])
    h = math_(nt, 'ADD', math_(nt, 'MULTIPLY', wv.outputs["Factor"], 0.12), n2.outputs[0])     # faint flute ribs + fibre
    bump(nt, h, 0.18, 0.002)
    return m

def concrete_floor():
    m = mat("floor", "#4b4b50", 0.45); nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = noise(nt, 0.35, 3, 0.6, tc.outputs["Object"]); n2 = noise(nt, 4.0, 5, 0.62, tc.outputs["Object"])
    n3 = noise(nt, 40.0, 3, 0.6, tc.outputs["Object"])
    ca = mixc(nt, mrange(nt, n2.outputs[0], 0.35, 0.7, 0.0, 1.0), lin("#57575c"), lin("#3a3a3f"))
    cb = mixc(nt, mrange(nt, n1.outputs[0], 0.4, 0.65, 0.0, 1.0), ca, lin("#46454a"))
    br = _n(nt, "ShaderNodeTexBrick", Scale=1.0); br.offset = 0.0; br.squash = 1.0
    br.inputs["Brick Width"].default_value = 3.0; br.inputs["Row Height"].default_value = 3.0
    br.inputs["Mortar Size"].default_value = 0.006; br.inputs["Mortar Smooth"].default_value = 0.4; br.inputs["Bias"].default_value = 0.0
    br.inputs["Mortar"].default_value = lin("#1d1d20")
    L.new(cb, br.inputs["Color1"]); L.new(mixc(nt, 0.25, cb, lin("#616066")), br.inputs["Color2"])
    L.new(tc.outputs["Object"], br.inputs["Vector"]); L.new(br.outputs["Color"], b.inputs["Base Color"])
    tire = noise(nt, 1.2, 2, 0.5, tc.outputs["Object"])     # polished paths vs matte areas
    r = mrange(nt, tire.outputs[0], 0.4, 0.62, 0.22, 0.6)
    r = math_(nt, 'ADD', r, mrange(nt, n3.outputs[0], 0.4, 0.7, -0.05, 0.08)); L.new(r, b.inputs["Roughness"])
    h = math_(nt, 'SUBTRACT', math_(nt, 'MULTIPLY', n3.outputs[0], 0.4), br.outputs["Factor"])
    bump(nt, h, 0.12, 0.004)
    return m

def mesh_panel(name, col, cell=0.05, wire=0.006):
    """welded wire mesh: square cells, wires opaque, cells transparent"""
    m = mat(name, col, 0.5, 0.6); nt = m.node_tree; L = nt.links; N = nt.nodes
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sp.inputs[0])
    def band(c):
        f = math_(nt, 'FRACT', math_(nt, 'DIVIDE', c, cell))
        d = math_(nt, 'MINIMUM', f, math_(nt, 'SUBTRACT', 1.0, f))
        return math_(nt, 'LESS_THAN', d, wire / cell / 2)
    wv = math_(nt, 'MAXIMUM', band(sp.outputs[0]), band(sp.outputs[2]))
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    L.new(wv, mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(N["Principled BSDF"].outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m

def belt_texture():
    """tileable rubber belt image (period 0.5 m along travel), numpy -> in-memory image; deterministic"""
    rng = np.random.default_rng(7); w, h = 512, 256
    f = rng.normal(0, 1, (h, w)); F = np.fft.fft2(f)
    ky = np.fft.fftfreq(h)[:, None]; kx = np.fft.fftfreq(w)[None, :]
    k = np.sqrt((kx * 4.0) ** 2 + ky ** 2) + 1e-3
    fine = np.real(np.fft.ifft2(F * (k ** -0.9) * np.exp(-(k / 0.25) ** 2)))
    fine = (fine - fine.mean()) / fine.std()
    streak = np.real(np.fft.ifft2(np.fft.fft2(rng.normal(0, 1, (h, w))) * np.exp(-((kx * 0.2) ** 2 + (ky * 30) ** 2) * 2000)))
    streak = (streak - streak.mean()) / (streak.std() + 1e-6)
    v = 0.035 + 0.008 * fine + 0.010 * np.clip(streak, 0, None)
    img = bpy.data.images.new("belt_tex", w, h, alpha=False, float_buffer=True)
    px = np.ones((h, w, 4), np.float32); px[..., 0] = v; px[..., 1] = v; px[..., 2] = v * 1.04
    img.pixels.foreach_set(px.ravel()); img.pack()
    return img

def belt_mat(img):
    m = mat("belt", "#0c0c0d", 0.8); nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.0, 1.0 / 0.56, 1.0)
    L.new(tc.outputs["Object"], mp.inputs["Vector"])
    fc = mp.inputs["Location"].driver_add("default_value", 0)
    fc.driver.type = 'SCRIPTED'; fc.driver.expression = "-(frame - 1) * %.10f" % (2.0 * V / FPS)   # texture units / frame
    ti = nt.nodes.new("ShaderNodeTexImage"); ti.image = img; ti.extension = 'REPEAT'; ti.interpolation = 'Cubic'
    L.new(mp.outputs[0], ti.inputs["Vector"]); L.new(ti.outputs["Color"], b.inputs["Base Color"])
    L.new(mrange(nt, ti.outputs["Color"], 0.04, 0.09, 0.9, 0.62), b.inputs["Roughness"])
    bump(nt, ti.outputs["Color"], 0.25, 0.003)
    return m

BELT_IMG = belt_texture()
M = dict(
    white=paint("robot_white", "#d9d9d5", 0.34, scuff="#8d8f93", grime="#9a9a96", gamt=0.45),
    graph=paint("robot_graphite", "#2a2c30", 0.4, scuff="#6c6e72", grime="#1b1c1f", gamt=0.4, coat=0.15),
    graph_r3=paint("robot_graphite_b", "#303236", 0.4, scuff="#6c6e72", grime="#1d1e21", gamt=0.4),
    steel=brushed("steel", "#a9acb2", 0.3), alu=brushed("alu", "#c3c6cb", 0.32, 0.5),
    anod=mat("anodised", "#3a3d43", 0.35, 0.85),
    rubber=mat("rubber", "#0d0d0e", 0.7), cable=mat("cable", "#121214", 0.42, coat=0.2), cable2=mat("cable2", "#2b2d33", 0.5),
    plinth=paint("plinth", "#232428", 0.5, scuff="#56585c", grime="#131315", gamt=0.5, coat=0.0, scale=0.6),
    frame=paint("frame_black", "#17181b", 0.5, scuff="#4a4c50", grime="#0e0e10", coat=0.0),
    belt=belt_mat(BELT_IMG),
    box0=cardboard("kraft_a", "#a27a4e"), box1=cardboard("kraft_b", "#97704a"),
    tape=mat("tape", "#b99d72", 0.33), label=mat("label", "#e6e4dc", 0.6),
    plate=brushed("plate", "#8f9298", 0.38, 0.3),
    floor=concrete_floor(),
    mesh=mesh_panel("fence_mesh", "#1d1e22"),
    cab=paint("cabinet", "#2c2e33", 0.45, scuff="#5e6064", grime="#1a1b1e", gamt=0.3, coat=0.1, scale=0.7),
    wall=mat("wall", "#24262c", 0.6, 0.3), conc=mat("column", "#3b3b40", 0.8),
    dark=mat("dark", "#08080a", 0.6), lens=mat("lens", "#050507", 0.08, coat=1.0),
    linepaint=mat("linepaint", "#b9b7ae", 0.7),
    cyanbar=mat("cyan_led", "#000000", 0.4, 0, "#22D3EE", 14.0),
    taskdiff=mat("task_diffuser", "#000000", 0.4, 0, "#a6eef8", 5.0),
    amber=mat("amber_lens", "#3a2200", 0.25, 0, "#F59E0B", 7.0),
    amber_dim=mat("amber_led", "#000000", 0.3, 0, "#F59E0B", 3.0),
    lensclear=mat("lens_clear", "#6a6c70", 0.25),
    warmdiff=mat("warm_diffuser", "#000000", 0.5, 0, "#ffcf9a", 2.0),
    azure=mat("azure_led", "#000000", 0.5, 0, "#3B82F6", 3.0),
)
# floor line paint: worn, partly see-through to the concrete
nt = M["linepaint"].node_tree; tc = nt.nodes.new("ShaderNodeTexCoord"); nz = noise(nt, 6.0, 4, 0.7, tc.outputs["Object"])
nt.links.new(mixc(nt, mrange(nt, nz.outputs[0], 0.45, 0.62, 0.0, 1.0), lin("#b9b7ae"), lin("#4b4b50")), nt.nodes["Principled BSDF"].inputs["Base Color"])

# =============================================================================== mesh builder
class MB:
    def __init__(s): s.bm = bmesh.new()
    def _tag(s, g, mi):
        for f in {f for v in g['verts'] for f in v.link_faces}: f.material_index = mi
    def box(s, c, size, mi=0, rot=None):
        Mx = Matrix.Translation(c) @ (rot if rot is not None else Matrix()) @ Matrix.Diagonal((size[0], size[1], size[2], 1))
        g = bmesh.ops.create_cube(s.bm, size=1.0, matrix=Mx); s._tag(g, mi); return g
    def bx(s, x0, x1, y0, y1, z0, z1, mi=0):
        return s.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0), mi)
    def cyl(s, c, r, depth, axis='Z', mi=0, seg=32, r2=None, scale=None, spin=0.0):
        rot = {'Z': Matrix(), 'X': Matrix.Rotation(PI / 2, 4, 'Y'), 'Y': Matrix.Rotation(-PI / 2, 4, 'X')}[axis]
        Mx = Matrix.Translation(c) @ rot
        if scale: Mx = Mx @ Matrix.Diagonal((scale[0], scale[1], 1, 1))
        if spin: Mx = Mx @ Matrix.Rotation(spin, 4, 'Z')
        g = bmesh.ops.create_cone(s.bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                                  depth=depth, matrix=Mx)
        s._tag(g, mi); return g
    def tbox(s, c, axis, w0, h0, w1, h1, length, mi=0):
        """tapered rectangular beam along axis: section w0 x h0 at the start, w1 x h1 at the end"""
        return s.cyl(c, 0.7071, length, axis, mi, seg=4, r2=0.7071 * (w1 / w0), scale=(w0, h0), spin=PI / 4) if abs(w1 / w0 - h1 / h0) < 1e-6 \
            else s.cyl(c, 0.7071, length, axis, mi, seg=4, r2=0.7071 * (w1 / w0), scale=(w0, h0), spin=PI / 4)
    def obj(s, name, mats, parent=None, loc=(0, 0, 0), bevel=0.0, seg=3, smooth=True):
        me = bpy.data.meshes.new(name); s.bm.to_mesh(me); s.bm.free()
        for m in mats: me.materials.append(m)
        if smooth:
            for p in me.polygons: p.use_smooth = True
        o = bpy.data.objects.new(name, me); COLL.objects.link(o)
        o.parent = parent; o.location = loc
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = seg; md.limit_method = 'ANGLE'
            md.angle_limit = math.radians(35); md.harden_normals = True
        return o

def empty(name, loc=(0, 0, 0), parent=None):
    e = bpy.data.objects.new(name, None); COLL.objects.link(e); e.parent = parent; e.location = loc; return e

def area(name, loc, rot, size, size_y, energy, col, shape='RECTANGLE', vis_cam=False):
    l = bpy.data.lights.new(name, 'AREA'); l.shape = shape; l.size = size; l.size_y = size_y; l.energy = energy
    l.color = col[:3] if len(col) > 3 else col
    o = bpy.data.objects.new(name, l); COLL.objects.link(o); o.location = loc; o.rotation_euler = rot
    o.visible_camera = vis_cam; return o

def point(name, loc, energy, col, r=0.02):
    l = bpy.data.lights.new(name, 'POINT'); l.energy = energy; l.color = col[:3]; l.shadow_soft_size = r
    o = bpy.data.objects.new(name, l); COLL.objects.link(o); o.location = loc; o.visible_camera = False; return o

# =============================================================================== robot
Z_T, A1, HS, L2, L3, W5OFF, TOOL = 0.36, 0.15, 0.34, 0.68, 0.66, 0.11, 0.13
LT = W5OFF + TOOL

def build_robot(name, base, yaw0, mw, md):
    """mw: main paint, md: accent paint. Hierarchy root > turret(j1 z) > upper(j2 y) > fore(j3 y) > w5(j5 y) > flange(j6 x)."""
    MI = [mw, md, M["steel"], M["rubber"], M["anod"], M["plinth"], M["cable"], M["amber_dim"]]
    W_, D_, S_, R_, AN, PL, CB, AMB = range(8)
    root = empty(name, (base[0], base[1], 0.0)); root.rotation_euler = (0, 0, yaw0)
    # pedestal + base (fixed)
    b = MB()
    b.bx(-0.33, 0.33, -0.33, 0.33, 0.0, 0.025, PL)
    b.bx(-0.27, 0.27, -0.27, 0.27, 0.025, 0.20, PL)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl((sx * 0.29, sy * 0.29, 0.03), 0.014, 0.022, 'Z', S_, seg=6)
            b.cyl((sx * 0.21, sy * 0.21, 0.205), 0.012, 0.016, 'Z', S_, seg=6)
    b.cyl((0, 0, 0.21), 0.2, 0.02, 'Z', S_, seg=48)
    b.cyl((0, 0, 0.29), 0.19, 0.14, 'Z', D_, seg=48)
    b.bx(-0.27, -0.17, -0.09, 0.09, 0.24, 0.33, D_)          # rear connector box
    b.cyl((-0.275, -0.04, 0.285), 0.028, 0.03, 'X', S_, seg=16); b.cyl((-0.275, 0.045, 0.285), 0.022, 0.03, 'X', S_, seg=16)
    b.bx(-0.205, -0.195, -0.06, -0.03, 0.305, 0.315, AMB)    # tiny status LED
    b.obj(name + "_base", MI, root, bevel=0.006)
    # turret (j1)
    t = MB()
    t.cyl((0, 0, 0.06), 0.175, 0.12, 'Z', W_, seg=48)
    t.bx(-0.13, 0.25, -0.16, 0.12, 0.06, 0.46, W_)
    t.cyl((A1, -0.165, HS), 0.12, 0.03, 'Y', D_, seg=40)
    t.cyl((-0.02, -0.17, 0.26), 0.075, 0.05, 'Y', D_, seg=32)   # J1 motor cover
    t.bx(-0.16, -0.12, -0.05, 0.05, 0.3, 0.44, D_)             # cable inlet block
    turret = t.obj(name + "_turret", MI, root, (0, 0, Z_T), bevel=0.035)
    # upper arm (j2), arm along +z, offset to +y
    u = MB()
    u.cyl((0, 0.205, 0), 0.14, 0.16, 'Y', W_, seg=48)
    u.cyl((0, 0.30, 0), 0.10, 0.035, 'Y', D_, seg=40)
    u.cyl((0, 0.32, 0), 0.06, 0.01, 'Y', S_, seg=32)
    u.tbox((0, 0.205, L2 / 2), 'Z', 0.2, 0.13, 0.15, 0.12, L2 - 0.06, W_)
    u.cyl((0, 0.205, L2), 0.11, 0.15, 'Y', W_, seg=48)
    u.cyl((0, 0.29, L2), 0.075, 0.03, 'Y', D_, seg=32)
    u.bx(-0.115, -0.095, 0.17, 0.24, 0.2, 0.5, D_)            # cable guide rail on the back
    upper = u.obj(name + "_upper", MI, turret, (A1, 0, HS), bevel=0.03)
    # forearm (j3), arm along +x
    f = MB()
    f.cyl((0, 0.02, 0), 0.115, 0.23, 'Y', W_, seg=48)
    f.bx(-0.26, 0.0, -0.1, 0.1, -0.085, 0.11, W_)
    f.cyl((-0.29, 0, 0.01), 0.075, 0.07, 'X', D_, seg=32)       # J4 motor
    f.cyl((-0.33, 0, 0.01), 0.05, 0.02, 'X', S_, seg=24)
    f.cyl((0.31, 0, 0), 0.085, 0.48, 'X', W_, seg=40, r2=0.066)
    f.cyl((0.12, 0, 0), 0.09, 0.025, 'X', D_, seg=40)           # J4 seam ring
    f.bx(0.53, 0.66, 0.058, 0.078, -0.055, 0.055, D_); f.bx(0.53, 0.66, -0.078, -0.058, -0.055, 0.055, D_)   # wrist fork
    f.cyl((0.60, 0, 0), 0.06, 0.03, 'X', D_, seg=32)
    fore = f.obj(name + "_fore", MI, upper, (0, 0, L2), bevel=0.012)
    # wrist j5
    w = MB()
    w.cyl((0, 0, 0), 0.055, 0.11, 'Y', W_, seg=40)
    w.cyl((0.05, 0, 0), 0.045, 0.07, 'X', D_, seg=32)
    w.cyl((0.1, 0, 0), 0.05, 0.02, 'X', S_, seg=32)
    w5 = w.obj(name + "_w5", MI, fore, (L3, 0, 0), bevel=0.008)
    # flange + vacuum gripper j6 (tool axis +x, gripper "forward" = local +z, long side along z)
    g = MB()
    g.cyl((0.02, 0, 0), 0.04, 0.04, 'X', S_, seg=32)
    g.bx(0.04, 0.075, -0.085, 0.085, -0.13, 0.13, AN)
    g.bx(0.03, 0.04, -0.02, 0.02, -0.09, 0.09, AN)
    for sy in (-0.05, 0.05):
        for sz in (-0.08, 0.08):
            g.cyl((0.085, sy, sz), 0.009, 0.02, 'X', S_, seg=12)
            g.cyl((0.106, sy, sz), 0.013, 0.022, 'X', R_, seg=20, r2=0.02)
            g.cyl((0.124, sy, sz), 0.024, 0.012, 'X', R_, seg=24, r2=0.025)
    g.cyl((0.058, 0.1, 0.0), 0.012, 0.03, 'Y', S_, seg=12)       # vacuum fitting
    flange = g.obj(name + "_tool", MI, w5, (W5OFF, 0, 0), bevel=0.004, seg=2)
    return dict(root=root, turret=turret, upper=upper, fore=fore, w5=w5, flange=flange, base=base, yaw0=yaw0, name=name)

def add_cables(rb):
    """dress-pack cables: NURBS curves hooked to the links so they flex over shoulder and elbow"""
    bpy.context.view_layer.update()
    pts = [("turret", (-0.10, 0.0, 0.47)), ("turret", (-0.12, 0.10, 0.50)), ("upper", (-0.125, 0.20, 0.12)),
           ("upper", (-0.125, 0.20, 0.40)), ("upper", (-0.11, 0.20, 0.62)), ("fore", (-0.22, 0.0, 0.16)),
           ("fore", (0.05, 0.0, 0.135)), ("fore", (0.30, 0.0, 0.105)), ("fore", (0.5, 0.0, 0.085))]
    for k, (dy, rad, mm) in enumerate(((0.0, 0.018, M["cable"]), (0.032, 0.011, M["cable2"]))):
        cu = bpy.data.curves.new(rb["name"] + "_cable%d" % k, 'CURVE'); cu.dimensions = '3D'
        cu.bevel_depth = rad; cu.bevel_resolution = 3; cu.resolution_u = 10; cu.use_fill_caps = True
        sp = cu.splines.new('NURBS'); sp.points.add(len(pts) - 1); sp.order_u = 3; sp.use_endpoint_u = True
        groups = {}
        for i, (lk, p) in enumerate(pts):
            wpos = rb[lk].matrix_world @ Vector((p[0], p[1] + dy, p[2]))
            sp.points[i].co = (wpos.x, wpos.y, wpos.z, 1.0); groups.setdefault(lk, []).append(i)
        cu.materials.append(mm)
        co = bpy.data.objects.new(cu.name, cu); COLL.objects.link(co)
        for lk, idx in groups.items():
            h = co.modifiers.new("hook_" + lk, 'HOOK'); h.object = rb[lk]; h.vertex_indices_set(idx)
            h.matrix_inverse = rb[lk].matrix_world.inverted()

def ik(rb, tip, psi):
    bx, by = rb["base"]; dx, dy = tip.x - bx, tip.y - by
    th = math.atan2(dy, dx); r = math.hypot(dx, dy)
    wx = r - A1; wz = tip.z + LT - (Z_T + HS)
    c = (wx * wx + wz * wz - L2 * L2 - L3 * L3) / (2 * L2 * L3)
    reach = c
    c = max(-1.0, min(1.0, c)); g = -math.acos(c)
    alpha = math.atan2(wz, wx) - math.atan2(L3 * math.sin(g), L2 + L3 * math.cos(g))
    j2 = PI / 2 - alpha; phi = -(alpha + g); j3 = phi - j2; j5 = PI / 2 - phi
    return [th - rb["yaw0"], j2, j3, j5, th - psi], reach

# =============================================================================== task timing
def ss(u):
    u = min(1.0, max(0.0, u)); return u * u * u * (u * (u * 6 - 15) + 10)

LIFT = 0.24
T_APP, T_DOWN, T_GRIP, T_UP0, T_UP1, T_XF, T_PD, T_REL, T_PU0, T_PU1 = 0.70, 1.05, 1.15, 1.30, 1.65, 2.75, 3.10, 3.20, 3.35, 3.70

def cyl_lerp(rb, a, b, s, lift=0.0):
    bx, by = rb["base"]
    ta, tb = math.atan2(a.y - by, a.x - bx), math.atan2(b.y - by, b.x - bx)
    d = (tb - ta + PI) % (2 * PI) - PI
    ra, rbb = math.hypot(a.x - bx, a.y - by), math.hypot(b.x - bx, b.y - by)
    th = ta + d * s; r = ra + (rbb - ra) * s
    return Vector((bx + r * math.cos(th), by + r * math.sin(th), a.z + (b.z - a.z) * s + lift * math.sin(PI * s)))

class Line:
    """one parcel stream: infeed belt -> arm -> (plate -> arm)* -> outfeed belt"""
    def __init__(s, y, x_start, x_stop, x_end, arms, places, K):
        s.y, s.x_start, s.x_stop, s.x_end, s.arms, s.places, s.K = y, x_start, x_stop, x_end, arms, places, K
    def task(s, i, n):
        """pick tip, pick yaw, place tip, place yaw for arm i handling parcel n"""
        lx, ly, h = VAR[n % 2]
        if i == 0: P = Vector((s.x_stop - lx / 2 - 0.008, s.y, ZB + h)); psp = 0.0
        else: P, _, psp = None, None, None; P, psp = s.task(i - 1, n)[2:4]
        kind, px, py, dpsi = s.places[i]
        Q = Vector((px + (lx / 2 if kind == "belt" else 0.0), py, ZB + h))
        return P, psp, Q, psp + dpsi
    def tp(s, i, n): return s.arms[i]["c"] + n * TP
    def spawn(s, n):
        lx = VAR[n % 2][0]; xs = s.x_stop - lx / 2 - 0.008
        return s.tp(0, n) + 0.30 - (xs - s.x_start) / V
    def death(s, n):
        Q = s.task(len(s.arms) - 1, n)[2]
        return s.tp(len(s.arms) - 1, n) + T_REL + (s.x_end - Q.x) / V
    def pose(s, n, t):
        lx, ly, h = VAR[n % 2]
        if t < s.tp(0, n) + T_GRIP:
            P = s.task(0, n)[0]; x = P.x - V * max(0.0, s.tp(0, n) + 0.30 - t)
            return Vector((x, s.y, ZB)), 0.0
        for i, rb in enumerate(s.arms):
            g, r = s.tp(i, n) + T_GRIP, s.tp(i, n) + T_REL
            if t < g:
                P, psp = s.task(i, n)[0:2]; return Vector((P.x, P.y, ZB)), psp
            if t < r:
                tip, psi = arm_state(rb, s, i, t); return Vector((tip.x, tip.y, tip.z - h)), psi
        Q, psq = s.task(len(s.arms) - 1, n)[2:4]
        return Vector((Q.x + V * (t - s.tp(len(s.arms) - 1, n) - T_REL), Q.y, ZB)), psq

def arm_state(rb, line, i, t):
    n = math.floor((t - rb["c"]) / TP); u = t - rb["c"] - n * TP
    P, psp, Q, psq = line.task(i, n)
    Ap, Bq = P + Vector((0, 0, LIFT)), Q + Vector((0, 0, LIFT))
    Rd, psr = rb["ready"], rb["psr"]
    if u < T_APP: s = ss(u / T_APP); return cyl_lerp(rb, Rd, Ap, s), psr + (psp - psr) * s
    if u < T_DOWN: return Ap.lerp(P, ss((u - T_APP) / (T_DOWN - T_APP))), psp
    if u < T_UP0: return P.copy(), psp
    if u < T_UP1: return P.lerp(Ap, ss((u - T_UP0) / (T_UP1 - T_UP0))), psp
    if u < T_XF: s = ss((u - T_UP1) / (T_XF - T_UP1)); return cyl_lerp(rb, Ap, Bq, s, 0.06), psp + (psq - psp) * s
    if u < T_PD: return Bq.lerp(Q, ss((u - T_XF) / (T_PD - T_XF))), psq
    if u < T_PU0: return Q.copy(), psq
    if u < T_PU1: return Q.lerp(Bq, ss((u - T_PU0) / (T_PU1 - T_PU0))), psq
    s = ss((u - T_PU1) / (TP - T_PU1)); return cyl_lerp(rb, Bq, Rd, s), psq + (psr - psq) * s

# =============================================================================== layout
# line 1 (foreground) along x at y=0: infeed belt A ends at x=-0.80, inspection plate at x=0, outfeed belt B from x=+0.80
R1 = build_robot("R1", (-0.55, 0.86), -PI / 2, M["white"], M["graph"])
R2 = build_robot("R2", (0.56, 0.86), -PI / 2, M["white"], M["graph"])
R3 = build_robot("R3", (0.0, 4.05), -PI / 2, M["graph_r3"], M["white"])
for rb in (R1, R2, R3): add_cables(rb)
R1.update(c=0.0, ready=Vector((-0.62, 0.12, ZB + 0.62)), psr=0.6)
R2.update(c=4.2, ready=Vector((0.86, 0.15, ZB + 0.62)), psr=0.9)
R3.update(c=2.4, ready=Vector((-0.3, 3.45, ZB + 0.62)), psr=0.0)
LINE1 = Line(0.0, -4.6, -0.80, 4.6, [R1, R2], [("plate", 0.0, 0.0, PI / 2), ("belt", 0.80 + 0.13, 0.0, -PI / 2)], 8)
LINE2 = Line(3.4, -6.5, -0.55, 6.5, [R3], [("belt", 0.55 + 0.13, 3.4, 0.0)], 10)

def conveyor(name, x0, x1, y, stop=False):
    mb = MB(); bt = MB()
    bt.bx(x0, x1, y - 0.28, y + 0.28, ZB - 0.025, ZB, 0)
    for xe in (x0, x1): bt.cyl((xe, y, ZB - 0.0125), 0.0125, 0.56, 'Y', 0, seg=16)
    bt.obj(name + "_belt", [M["belt"]], bevel=0.003, seg=1)
    for sy in (-1, 1):
        yy = y + sy * 0.315
        mb.bx(x0 - 0.05, x1 + 0.05, yy - 0.025, yy + 0.025, ZB - 0.11, ZB + 0.005, 0)       # side extrusion
        mb.bx(x0 - 0.05, x1 + 0.05, yy + sy * 0.024, yy + sy * 0.027, ZB - 0.07, ZB - 0.055, 3)   # T-slot shadow
        mb.bx(x0, x1, yy - 0.004, yy + 0.004, ZB + 0.045, ZB + 0.07, 1)                    # side guide rail
        xg = x0 + 0.3
        while xg < x1 - 0.1:
            mb.bx(xg - 0.012, xg + 0.012, yy - 0.004, yy + 0.004, ZB, ZB + 0.06, 1); xg += 0.9
        xl = x0 + 0.2
        while xl < x1:
            mb.bx(xl - 0.025, xl + 0.025, yy - 0.025, yy + 0.025, 0.06, ZB - 0.11, 0)          # legs
            mb.cyl((xl, yy, 0.03), 0.035, 0.06, 'Z', 2, seg=16); mb.cyl((xl, yy, 0.005), 0.05, 0.01, 'Z', 3, seg=20)
            if sy == 1: mb.bx(xl - 0.02, xl + 0.02, y - 0.3, y + 0.3, 0.25, 0.29, 0)
            xl += 1.5
    for xe in (x0, x1):
        for sy in (-1, 1): mb.cyl((xe, y + sy * 0.345, ZB - 0.0125), 0.03, 0.012, 'Y', 2, seg=24)
    # drive motor under the outfeed end
    mb.cyl((x1 - 0.25, y - 0.43, ZB - 0.17), 0.06, 0.2, 'Y', 4, seg=28)
    mb.bx(x1 - 0.32, x1 - 0.18, y - 0.36, y - 0.3, ZB - 0.24, ZB - 0.1, 4)
    if stop:
        mb.bx(x1 - 0.02, x1 + 0.02, y - 0.3, y + 0.3, ZB + 0.005, ZB + 0.06, 2)
        mb.bx(x1 - 0.05, x1 + 0.02, y - 0.36, y - 0.3, ZB - 0.02, ZB + 0.09, 0)          # photo-eye bracket
        mb.bx(x1 - 0.12, x1 - 0.04, y - 0.39, y - 0.335, ZB + 0.06, ZB + 0.1, 4)
        mb.cyl((x1 - 0.08, y - 0.332, ZB + 0.08), 0.008, 0.004, 'Y', 5, seg=12)
    mb.obj(name + "_frame", [M["alu"], M["steel"], M["anod"], M["dark"], M["anod"], M["amber_dim"]], bevel=0.003, seg=2)

conveyor("A", -6.5, -0.80, 0.0, stop=True)
conveyor("B", 0.80, 6.5, 0.0)
conveyor("C", -7.5, -0.55, 3.4, stop=True)
conveyor("D", 0.55, 7.5, 3.4)

# inspection plate + machine-vision bars (cyan) on two front posts, vision camera on the left post
ip = MB()
ip.bx(-0.3, 0.3, -0.3, 0.3, ZB - 0.03, ZB, 0)
for sx in (-1, 1):
    for sy in (-1, 1): ip.bx(sx * 0.24 - 0.025, sx * 0.24 + 0.025, sy * 0.24 - 0.025, sy * 0.24 + 0.025, 0.0, ZB - 0.03, 1)
ip.bx(-0.22, 0.22, -0.26, -0.22, 0.22, 0.25, 1); ip.bx(-0.22, 0.22, 0.22, 0.26, 0.22, 0.25, 1)
for sx in (-1, 1):
    ip.bx(sx * 0.44 - 0.02, sx * 0.44 + 0.02, -0.02, 0.02, 0.0, 0.9, 1)
    ip.bx(sx * 0.44 - 0.05, sx * 0.44 + 0.05, -0.05, 0.05, 0.0, 0.012, 2)
ip.obj("plate", [M["plate"], M["alu"], M["steel"]], bevel=0.004, seg=2)
for sx in (-1, 1):
    hb = MB(); ang = math.atan2(0.42, sx * 0.38) if sx else 0
    hb.bx(-0.03, 0.03, -0.17, 0.17, -0.025, 0.025, 0)
    hb.bx(0.029, 0.033, -0.15, 0.15, -0.012, 0.012, 1)
    o = hb.obj("visionbar%d" % sx, [M["anod"], M["cyanbar"]], loc=(sx * 0.44, 0.0, 0.93), bevel=0.004, seg=2)
    yaw = 0.0 if sx < 0 else PI; o.rotation_euler = (0, math.radians(35), yaw)
    lo = area("vision%d" % sx, (sx * 0.42, 0.0, 0.92), (0, 0, 0), 0.30, 0.03, 5.0, lin("#22D3EE"))
    d = Vector((0, 0, ZB + 0.1)) - lo.location
    lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
vc = MB()
vc.bx(-0.05, 0.05, -0.06, 0.06, -0.05, 0.05, 0); vc.cyl((0.0, 0.0, -0.07), 0.028, 0.04, 'Z', 0, seg=24)
vc.cyl((0.0, 0.0, -0.092), 0.022, 0.004, 'Z', 1, seg=24); vc.cyl((0, 0, -0.094), 0.032, 0.003, 'Z', 2, seg=32, r2=0.03)
v = vc.obj("visioncam", [M["anod"], M["lens"], M["cyanbar"]], loc=(-0.44, 0.12, 0.98), bevel=0.004, seg=2)
v.rotation_euler = (Vector((0.44, -0.12, ZB - 0.98)).to_track_quat('-Z', 'Y').to_euler())

# safety fence between the lines, behind the robots
fy = 1.95
fb = MB(); fm = MB()
xs = [-4.2 + 1.4 * i for i in range(7)]
for x in xs:
    fb.bx(x - 0.03, x + 0.03, fy - 0.03, fy + 0.03, 0.0, 2.2, 0)
    fb.bx(x - 0.08, x + 0.08, fy - 0.08, fy + 0.08, 0.0, 0.01, 0)
for x0, x1 in zip(xs[:-1], xs[1:]):
    for z in (0.15, 2.12): fb.bx(x0 + 0.03, x1 - 0.03, fy - 0.015, fy + 0.015, z, z + 0.03, 0)
    fm.bx(x0 + 0.03, x1 - 0.03, fy - 0.002, fy + 0.002, 0.18, 2.12, 0)
fb.obj("fence_posts", [M["frame"]], bevel=0.004, seg=2)
fm.obj("fence_mesh", [M["mesh"]], smooth=False)

# controller cabinets (left, in front of the fence), with vents, seams, steady amber stack light
cb = MB()
for i, x in enumerate((-3.05, -2.45)):
    cb.bx(x - 0.29, x + 0.29, 1.35, 1.85, 0.1, 2.0, 0)
    cb.bx(x - 0.3, x + 0.3, 1.33, 1.87, 0.0, 0.1, 2)
    cb.bx(x - 0.275, x + 0.275, 1.338, 1.35, 0.15, 1.95, 0)
    cb.bx(x + 0.2, x + 0.215, 1.325, 1.338, 0.9, 1.2, 1)              # handle
    for k in range(10): cb.bx(x - 0.2, x + 0.1, 1.335, 1.345, 0.3 + k * 0.035, 0.315 + k * 0.035, 2)   # vent slats
    cb.bx(x - 0.12, x - 0.06, 1.334, 1.338, 1.72, 1.76, 3)                # amber LED
cb.obj("cabinets", [M["cab"], M["steel"], M["dark"], M["amber_dim"]], bevel=0.006, seg=2)

def stack_light(name, loc, h=0.0):
    s = MB()
    s.cyl((0, 0, 0.02), 0.035, 0.04, 'Z', 0, seg=24); s.cyl((0, 0, 0.11), 0.012, 0.14 + h, 'Z', 3, seg=12)
    z = 0.18 + h
    s.cyl((0, 0, z + 0.035), 0.033, 0.07, 'Z', 1, seg=32)          # amber (lit, steady)
    s.cyl((0, 0, z + 0.075), 0.034, 0.008, 'Z', 0, seg=32)
    s.cyl((0, 0, z + 0.115), 0.033, 0.07, 'Z', 2, seg=32)          # clear (off)
    s.cyl((0, 0, z + 0.16), 0.034, 0.02, 'Z', 0, seg=32, r2=0.028)
    s.obj(name, [M["frame"], M["amber"], M["lensclear"], M["steel"]], loc=loc, bevel=0.004, seg=2)
    point(name + "_l", (loc[0], loc[1], loc[2] + z + 0.035), 6.0, lin("#F59E0B"), 0.03)

stack_light("beacon_cab", (-2.45, 1.6, 2.0))
stack_light("beacon_fence", (2.8, fy - 0.07, 0.0), h=1.6)
stack_light("beacon_back", (-2.0, 4.6, 0.0), h=1.3)

# floor, safety lines, cable ducts from the pedestals to the fence
fl = MB(); fl.bx(-30, 30, -20, 40, -0.2, 0.0, 0); fl.obj("floor", [M["floor"]], smooth=False)
ln = MB()
for (x0, x1, y0, y1) in ((-2.4, 2.4, -0.85, -0.79), (-2.4, -2.34, -0.85, 1.9), (2.34, 2.4, -0.85, 1.9)):
    ln.bx(x0, x1, y0, y1, 0.0, 0.0012, 0)
for k in range(9):            # hatched keep-out at the cell entrance (right)
    x = 1.25 + k * 0.12; ln.box((x, -1.05, 0.0006), (0.05, 0.34, 0.0012), 0, rot=Matrix.Rotation(0.6, 4, 'Z'))
ln.obj("floorlines", [M["linepaint"]], smooth=False)
dc = MB()
for bx_, by_ in ((-0.55, 0.86), (0.56, 0.86)):
    dc.bx(bx_ - 0.09, bx_ + 0.09, by_ + 0.33, fy - 0.05, 0.0, 0.035, 0)
    dc.bx(bx_ - 0.05, bx_ + 0.05, by_ + 0.26, by_ + 0.36, 0.0, 0.05, 0)
dc.bx(-3.0, 0.65, fy - 0.24, fy - 0.07, 0.0, 0.035, 0)
dc.obj("ducts", [M["plinth"]], bevel=0.008, seg=2)

# overhead task fixtures (cyan-white), hung on wires
ov = MB(); od = MB()
for x0, x1, y in ((-1.9, 0.1, 0.25), (0.3, 2.3, 0.25), (-1.9, 0.1, 3.5), (0.3, 2.3, 3.5)):
    ov.bx(x0, x1, y - 0.07, y + 0.07, 2.78, 2.86, 0)
    od.bx(x0 + 0.03, x1 - 0.03, y - 0.05, y + 0.05, 2.774, 2.78, 0)
    for xw in (x0 + 0.15, x1 - 0.15): ov.cyl((xw, y, 4.9), 0.003, 4.08, 'Z', 1, seg=6)
    area("task", ((x0 + x1) / 2, y, 2.76), (0, 0, 0), x1 - x0 - 0.06, 0.1, 230.0 if y < 1 else 160.0, lin("#93e7f4"))
ov.obj("fixtures", [M["anod"], M["steel"]], bevel=0.004, seg=2); od.obj("diffusers", [M["taskdiff"]], smooth=False)

# ---------------- hall: back wall with corrugated cladding, steel columns, pallet racking, warm high-bays
wl = MB(); wl.bx(-30, 30, 15.0, 15.3, 0.0, 9.0, 0); w_o = wl.obj("wall", [M["wall"]], smooth=False)
nt = M["wall"].node_tree; tc = nt.nodes.new("ShaderNodeTexCoord")
wv = _n(nt, "ShaderNodeTexWave", Scale=6.0, Distortion=0.0); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'
nt.links.new(tc.outputs["Object"], wv.inputs["Vector"]); bump(nt, wv.outputs["Factor"], 0.4, 0.02)
cl = MB()
for x in (-7.5, -1.5, 4.5, 10.5):
    for y in (8.0,):
        cl.bx(x - 0.2, x + 0.2, y - 0.012, y + 0.012, 0.0, 9.0, 0)
        for sy in (-1, 1): cl.bx(x - 0.2, x + 0.2, y + sy * 0.2 - 0.012, y + sy * 0.2 + 0.012, 0.0, 9.0, 0)
        cl.bx(x - 0.012, x + 0.012, y - 0.2, y + 0.2, 0.0, 9.0, 0)
        cl.bx(x - 0.35, x + 0.35, y - 0.35, y + 0.35, 0.0, 0.25, 1)
cl.obj("columns", [M["frame"], M["conc"]], bevel=0.004, seg=1)
rk = MB(); rbx = MB(); rng = np.random.default_rng(3)
for x in np.arange(-12.0, 13.0, 2.7):
    for y in (11.0, 12.1):
        rk.bx(x - 0.04, x + 0.04, y - 0.04, y + 0.04, 0.0, 5.0, 0)
for lvl in (0.15, 1.75, 3.35):
    for y in (11.0, 12.1): rk.bx(-12.0, 12.4, y - 0.05, y + 0.05, lvl, lvl + 0.12, 1)
    for x in np.arange(-12.0, 10.0, 2.7):
        k = 0.0
        while k < 2.5:
            wdt = rng.uniform(0.6, 1.1)
            if k + wdt > 2.6: break
            if rng.random() < 0.85:
                hh = rng.uniform(0.6, 1.2); rbx.bx(x + 0.1 + k, x + k + wdt, 11.05, 12.05, lvl + 0.12, lvl + 0.12 + hh, int(rng.random() < 0.5))
            k += wdt + 0.08
rk.obj("racking", [M["frame"], M["plinth"]], smooth=False); rbx.obj("rackboxes", [mat("rackbox_a", "#5e5245", 0.85), mat("rackbox_b", "#4a4540", 0.85)], smooth=False)
for x in (-9.0, -3.0, 3.0, 9.0):
    for y in (6.0, 12.0):
        area("highbay", (x, y, 7.5), (0, 0, 0), 0.6, 0.6, 70.0, lin("#ffcf9a"), shape='DISK')
for x in (-10.0, -4.0, 2.0, 8.0):
    area("wallwash", (x, 14.6, 0.3), (math.radians(-80), 0, 0), 1.2, 0.08, 40.0, lin("#3B82F6"))
wwm = MB()
for x in (-10.0, -4.0, 2.0, 8.0): wwm.bx(x - 0.6, x + 0.6, 14.9, 15.0, 0.05, 0.12, 0)
wwm.obj("wallwash_fix", [M["azure"]], smooth=False)

# key/rim/fill
area("rim_warm", (3.2, 4.2, 4.0), (0, 0, 0), 2.0, 2.0, 420.0, lin("#ffd3a3"))
bpy.data.objects["rim_warm"].rotation_euler = (Vector((0.0, 0.6, 1.0)) - Vector((3.2, 4.2, 4.0))).to_track_quat('-Z', 'Y').to_euler()
area("fill", (-2.5, -4.0, 2.6), (0, 0, 0), 3.0, 2.0, 30.0, lin("#c9d0ff"))
bpy.data.objects["fill"].rotation_euler = (Vector((0.0, 0.5, 0.9)) - Vector((-2.5, -4.0, 2.6))).to_track_quat('-Z', 'Y').to_euler()
area("violet_amb", (0.0, 2.0, 6.5), (0, 0, 0), 14.0, 10.0, 260.0, lin("#6d4be0"))

# world: studio HDRI only for reflections; camera sees deep indigo
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
bg = N["Background"]; env = N.new("ShaderNodeTexEnvironment")
hdr = os.path.join(os.path.dirname(bpy.__file__), "%d.%d" % bpy.app.version[:2], "datafiles", "studiolights", "world", "interior.exr")
if os.path.exists(hdr): env.image = bpy.data.images.load(hdr); L.new(env.outputs[0], bg.inputs[0])
bg.inputs[1].default_value = 0.06
lp = N.new("ShaderNodeLightPath"); bg2 = N.new("ShaderNodeBackground"); bg2.inputs[0].default_value = lin("#0b0a24"); bg2.inputs[1].default_value = 0.5
mx = N.new("ShaderNodeMixShader"); L.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); L.new(bg.outputs[0], mx.inputs[1]); L.new(bg2.outputs[0], mx.inputs[2])
L.new(mx.outputs[0], N["World Output"].inputs[0])

# haze (homogeneous, violet-tinted): depth fade and soft beams under the fixtures
mv = bpy.data.materials.new("haze"); mv.use_nodes = True; nv = mv.node_tree.nodes; nv.remove(nv["Principled BSDF"])
vs = nv.new("ShaderNodeVolumePrincipled"); vs.inputs["Density"].default_value = 0.022; vs.inputs["Color"].default_value = lin("#b6a6f0")
vs.inputs["Anisotropy"].default_value = 0.35
mv.node_tree.links.new(vs.outputs[0], nv["Material Output"].inputs["Volume"])
# (volume kept defined but unused: the 1440p speed budget uses a mist pass in the compositor instead)
wd.mist_settings.start = 2.5; wd.mist_settings.depth = 18.0; wd.mist_settings.falloff = 'QUADRATIC'
bpy.context.view_layer.use_pass_mist = True

# =============================================================================== parcels
def parcel_mesh(name, v):
    lx, ly, h = VAR[v]; p = MB()
    p.bx(-lx / 2, lx / 2, -ly / 2, ly / 2, 0.0, h, 0)
    p.bx(-lx / 2 - 0.0015, lx / 2 + 0.0015, -0.024, 0.024, h - 0.002, h + 0.0012, 1)           # tape over the top
    for sx in (-1, 1): p.bx(sx * lx / 2 - 0.0012, sx * lx / 2 + 0.0012, -0.024, 0.024, h - 0.07, h, 1)
    p.bx(-lx / 2 + 0.03, -lx / 2 + 0.13, -ly / 2 - 0.0012, -ly / 2 + 0.001, h * 0.35, h * 0.35 + 0.06, 2)   # blank label
    return p, [M["box%d" % v], M["tape"], M["label"]]

PARCELS = []
for line, tag in ((LINE1, "p1"), (LINE2, "p2")):
    for s_ in range(line.K):
        p, mats = parcel_mesh("%s_%d" % (tag, s_), s_ % 2)
        PARCELS.append((line, s_, p.obj("%s_%d" % (tag, s_), mats, bevel=0.006, seg=2, smooth=True)))

# =============================================================================== camera
cam = bpy.data.cameras.new("cam"); cam.lens = 42; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = 2.8; cam.dof.aperture_blades = 7; cam.dof.aperture_rotation = 0.2
co = bpy.data.objects.new("cam", cam); COLL.objects.link(co); sc.camera = co
tgt = empty("cam_target"); foc = empty("focus", (0.0, 0.3, 1.0)); cam.dof.focus_object = foc
tc_ = co.constraints.new('TRACK_TO'); tc_.target = tgt; tc_.track_axis = 'TRACK_NEGATIVE_Z'; tc_.up_axis = 'UP_Y'
C0, T0 = Vector((-1.05, -4.55, 1.9)), Vector((0.08, 0.55, 0.98))
def cam_at(t):
    ph = t / 10.0
    w = ph - 0.35 * math.sin(2 * PI * ph) / (2 * PI)                            # slower in, quicker out
    d = 0.5 - 0.5 * math.cos(2 * PI * w)                                       # 0 -> 1 -> 0
    fwd = (T0 - C0).normalized()
    pos = C0 + fwd * (0.95 * d) + Vector((0.18 * math.sin(2 * PI * ph), 0, -0.06 * d))
    tg = T0 + Vector((0.06 * math.sin(2 * PI * ph), 0, -0.03 * d))
    return pos, tg

# =============================================================================== bake animation (per-frame linear keys)
def keys(obj, path, index, frames, vals):
    if obj.animation_data is None: obj.animation_data_create()
    if obj.animation_data.action is None: obj.animation_data.action = bpy.data.actions.new(obj.name + "_a")
    fc = obj.animation_data.action.fcurve_ensure_for_datablock(obj, path, index=index)
    kp = fc.keyframe_points; kp.add(len(frames))
    co_ = np.empty(2 * len(frames)); co_[0::2] = frames; co_[1::2] = vals
    kp.foreach_set("co", co_); kp.foreach_set("interpolation", [1] * len(frames)); fc.update()

def unwrap(a):
    a = np.array(a, float); return np.unwrap(a)

FR = list(range(-1, NF + 4))
TT = [(f - 1) / FPS for f in FR]
maxreach = -9
for rb, line, i in ((R1, LINE1, 0), (R2, LINE1, 1), (R3, LINE2, 0)):
    J = []
    for t in TT:
        tip, psi = arm_state(rb, line, i, t); j, reach = ik(rb, tip, psi); maxreach = max(maxreach, reach); J.append(j)
    J = np.array(J)
    for k in (0, 4): J[:, k] = unwrap(J[:, k])
    keys(rb["turret"], "rotation_euler", 2, FR, J[:, 0]); keys(rb["upper"], "rotation_euler", 1, FR, J[:, 1])
    keys(rb["fore"], "rotation_euler", 1, FR, J[:, 2]); keys(rb["w5"], "rotation_euler", 1, FR, J[:, 3])
    keys(rb["flange"], "rotation_euler", 0, FR, J[:, 4])

for line, s_, ob in PARCELS:
    P = []
    for t in TT:
        act = None; nb = int(math.floor((t - 200) / TP))
        n0 = nb + ((s_ - nb) % line.K)
        cands = [n for n in range(n0, n0 + line.K * 30, line.K) if line.spawn(n) - 1.0 <= t <= line.death(n) + 1.0]
        live = [n for n in cands if line.spawn(n) <= t <= line.death(n)]
        if live:
            loc, yaw = line.pose(live[0], t); P.append((loc.x, loc.y, loc.z, yaw))
        else:
            nxt = min((n for n in range(n0, n0 + line.K * 30, line.K) if line.spawn(n) > t), key=line.spawn)
            prv = [n for n in range(n0 - line.K * 30, n0 + line.K * 30, line.K) if line.death(n) < t]
            dn = (line.spawn(nxt) - t); dp = (t - max(line.death(n) for n in prv)) if prv else 1e9
            x = line.x_start if dn < dp else line.x_end
            P.append((x, line.y, -5.0, 0.0))
    P = np.array(P); P[:, 3] = unwrap(P[:, 3])
    for k in range(3): keys(ob, "location", k, FR, P[:, k])
    keys(ob, "rotation_euler", 2, FR, P[:, 3])

CP = [cam_at(t) for t in TT]
for k in range(3):
    keys(co, "location", k, FR, [c[0][k] for c in CP]); keys(tgt, "location", k, FR, [c[1][k] for c in CP])

# =============================================================================== render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try: cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
except Exception as e: print('denoise passes:', e)
cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 1; cy.transmission_bounces = 1; cy.volume_bounces = 0
cy.use_fast_gi = True; cy.fast_gi_method = 'REPLACE'; cy.ao_bounces_render = 1; wd.light_settings.distance = 3.0
cy.transparent_max_bounces = 4; cy.volume_step_rate = 4.0; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0; cy.blur_glossy = 1.0; cy.use_auto_tile = True; cy.tile_size = 1024; cy.seed = 11
try: cy.use_light_tree = True
except Exception: pass
sc.render.use_persistent_data = True
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = -0.1

def compositor():
    """gentle grade + lens: faint dispersion, slight barrel, soft vignette, cool lift / warm gain"""
    ng = bpy.data.node_groups.new("grade", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = ng; Nn, Lk = ng.nodes, ng.links
    rl = Nn.new("CompositorNodeRLayers")
    ld = Nn.new("CompositorNodeLensdist"); ld.inputs["Distortion"].default_value = -0.01; ld.inputs["Dispersion"].default_value = 0.01
    try: ld.inputs["Fit"].default_value = True
    except Exception: pass
    # depth haze from the mist pass: violet-indigo, stronger with distance (replaces a volume for speed)
    pw = Nn.new("ShaderNodeMath"); pw.operation = 'POWER'; pw.inputs[1].default_value = 1.3
    Lk.new(rl.outputs["Mist"], pw.inputs[0])
    sm = Nn.new("ShaderNodeMath"); sm.operation = 'MULTIPLY'; sm.inputs[1].default_value = 0.62; Lk.new(pw.outputs[0], sm.inputs[0])
    hzm = Nn.new("ShaderNodeMix"); hzm.data_type = "RGBA"; hzm.blend_type = "MIX"
    hzm.inputs[7].default_value = [c * 0.55 for c in lin("#3a2f78")[:3]] + [1.0]
    Lk.new(sm.outputs[0], hzm.inputs["Factor"]); Lk.new(rl.outputs["Image"], hzm.inputs[6])
    Lk.new(hzm.outputs[2], ld.inputs["Image"])
    cbn = Nn.new("CompositorNodeColorBalance"); cols = [s for s in cbn.inputs if s.type == "RGBA"]
    try:
        cols[0].default_value = (0.99, 0.985, 1.025, 1); cols[2].default_value = (1.02, 1.0, 0.975, 1)
    except Exception: pass
    cbn.inputs["Factor"].default_value = 1.0; Lk.new(ld.outputs[0], cbn.inputs["Image"])
    # soft vignette as a numpy-made image (a large compositor blur is very slow on CPU at 1440p)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r2 = ((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (W / 2)) ** 2
    vg = (1.0 - 0.26 * np.clip(r2 / 1.25, 0, 1) ** 1.5).astype(np.float32)
    vim = bpy.data.images.new("vignette", W, H, alpha=False, float_buffer=True)
    px = np.repeat(vg.ravel(), 4); px[3::4] = 1.0; vim.pixels.foreach_set(px)
    vin = Nn.new("CompositorNodeImage"); vin.image = vim
    mxn = Nn.new("ShaderNodeMix"); mxn.data_type = "RGBA"; mxn.blend_type = "MULTIPLY"; mxn.inputs["Factor"].default_value = 1.0
    Lk.new(cbn.outputs[0], mxn.inputs[6]); Lk.new(vin.outputs[0], mxn.inputs[7])
    go = Nn.new("NodeGroupOutput"); Lk.new(mxn.outputs[2], go.inputs[0])
    sc.render.use_compositing = True
try: compositor()
except Exception as e: print("compositor skipped:", e)

# =============================================================================== check / render
if A.check:
    print("max IK cos (must be < 1):", round(maxreach, 3))
    errs = []
    for f in (1, 40, 75, 120, 160, 210, 260, 300):
        sc.frame_set(f); t = (f - 1) / FPS
        for rb, line, i in ((R1, LINE1, 0), (R2, LINE1, 1), (R3, LINE2, 0)):
            tip, psi = arm_state(rb, line, i, t)
            mw_ = rb["flange"].matrix_world; got = mw_ @ Vector((TOOL, 0, 0))
            fwd = mw_.to_3x3() @ Vector((0, 0, 1)); yaw = math.atan2(fwd.y, fwd.x)
            errs.append(((got - tip).length, abs((yaw - psi + PI) % (2 * PI) - PI)))
    print("FK check max pos err %.5f  yaw err %.5f" % (max(e[0] for e in errs), max(e[1] for e in errs)))
    dmin = (9, 0)
    for f in range(1, NF + 1, 2):
        sc.frame_set(f)
        pa = [R1[k].matrix_world @ Vector(o) for k, o in (("fore", (0, 0, 0)), ("fore", (0.3, 0, 0)), ("w5", (0, 0, 0)), ("flange", (TOOL, 0, 0)))]
        pb = [R2[k].matrix_world @ Vector(o) for k, o in (("fore", (0, 0, 0)), ("fore", (0.3, 0, 0)), ("w5", (0, 0, 0)), ("flange", (TOOL, 0, 0)))]
        d = min((a - b).length for a in pa for b in pb)
        if d < dmin[0]: dmin = (d, f)
    print("min R1-R2 keypoint distance %.3f at frame %d" % dmin)
    for f in (1, 301):
        sc.frame_set(f); print(f, [tuple(round(c, 4) for c in rb["fore"].matrix_world.translation) for rb in (R1, R2, R3)],
                              round(co.location.y, 4))
    sys.exit(0)

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    if f == 101:   # TEMP profiling
        for o in bpy.data.objects:
            if o.name.startswith(("highbay", "wallwash")): o.hide_render = True
    if f == 102:
        for o in bpy.data.objects:
            if o.name.startswith(("highbay", "wallwash")): o.hide_render = False
            for m in o.modifiers:
                if m.type == 'BEVEL': m.show_render = False
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
