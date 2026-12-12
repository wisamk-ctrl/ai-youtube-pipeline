"""liquid-cooling, Blender Cycles path-traced macro of a liquid-cooled server blade. Builds everything from nothing.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based): the blade is a row of identical modules (cold plate + fittings + tubes + DIMM bank + VRM
fins + SMD parts) at pitch P; the camera rig (camera, its key/rim/fill lights) slides exactly P from frame 1 to frame 301, so
frame 301 == frame 1 (linear F-curves with linear extrapolation, so motion blur matches at the loop point).

Usage (bpy 5.x as a Python module:  pip install bpy):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
  --preview: 960x540, 16 samples. Run every render through the shared lock:
  flock /home/user/broll3d/cycles.lock python3 scene.py ...
Real-world scale (metres): 50 mm macro lens at f/2.8, glass tubing with real refraction, coolant with volume absorption
(cyan = cool supply, amber = warm return), nickel-plated copper cold plates, chrome/brass fittings, PCB with trace and glass-weave bump, smudged chrome/acrylic/tubing.
Colour comes from the coloured coolant, coloured anodised RAM spreaders and the practical lights (cyan/blue fill,
magenta rim, warm amber kicker); the board and metals are real-world neutrals.
"""
import argparse, math, os, random, time
import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF, P = 30, 300, 0.22
KS = range(-3, 6)                                     # module indices built

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0, trans=0.0, ior=1.45, aniso=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    b.inputs["Transmission Weight"].default_value = trans; b.inputs["IOR"].default_value = ior
    b.inputs["Anisotropic"].default_value = aniso
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

def liquid(name, col, dens, tint="#ffffff"):
    """clear coolant: transmission tinted per interface (reads at low bounce counts) + light volume absorption"""
    m = mat(name, tint, 0.0, 0.0, trans=1.0, ior=1.33); nt = m.node_tree
    va = nt.nodes.new("ShaderNodeVolumeAbsorption"); va.inputs["Color"].default_value = lin(col); va.inputs["Density"].default_value = dens
    nt.links.new(va.outputs[0], nt.nodes["Material Output"].inputs["Volume"]); return m

def pcb_mat():
    """deep-blue solder mask over copper traces, gold pads and vias. The pattern is a numpy image generated in memory
    each run (deterministic), one module wide and repeating in x, so the board tiles seamlessly with the module
    pitch P. Image lookups are far cheaper on CPU than the procedural voronoi/wave version (and bump costs 3 lookups)."""
    import numpy as np
    TW, TH = 1024, 2560                                   # x spans P (0.22 m), y spans the board depth (0.54 m)
    h = np.zeros((TH, TW), np.float32); pad = np.zeros((TH, TW), np.float32)
    r = random.Random(5)
    def seg(x, y, l, horiz, w):
        if horiz:
            xs = np.arange(x, x + l) % TW; h[max(0, y):min(TH, y + w)][:, xs] = 1.0
        else:
            xs = np.arange(x, x + w) % TW; h[max(0, y):min(TH, y + l)][:, xs] = 1.0
    for k in range(900):                                  # Manhattan traces with 45-degree-free doglegs
        x, y = r.randrange(TW), r.randrange(TH); w = r.choice([2, 2, 3, 3, 5])
        for j in range(r.randint(1, 4)):
            l = r.randint(20, 260); horiz = r.random() < 0.5
            seg(x, y, l, horiz, w)
            if horiz: x = (x + l) % TW
            else: y = min(TH - 1, y + l)
    for k in range(1400):                                 # vias and pads (exposed gold)
        x, y = r.randrange(TW), r.randrange(TH - 8); s_ = r.choice([4, 5, 6, 9])
        xs = np.arange(x, x + s_) % TW; pad[y:y + s_][:, xs] = 1.0
        if s_ <= 6: pad[y + s_ // 2 - 1:y + s_ // 2 + 1][:, (np.arange(x + s_ // 2 - 1, x + s_ // 2 + 1) % TW)] = 0.0
    base = np.array(lin("#0b1430")[:3], np.float32); tr = np.array(lin("#1c2d66")[:3], np.float32); gd = np.array(lin("#b8892b")[:3], np.float32)
    col = base[None, None] * (1 - h[..., None]) + tr[None, None] * h[..., None]
    col = col * (1 - pad[..., None]) + gd[None, None] * pad[..., None]
    def img(name, rgb):
        im = bpy.data.images.new(name, TW, TH, float_buffer=True); im.colorspace_settings.name = 'Non-Color'
        px = np.concatenate([rgb, np.ones((TH, TW, 1), np.float32)], axis=2)
        im.pixels.foreach_set(px.ravel()); im.pack(); return im
    imc = img("pcb_col", col); imd = img("pcb_dat", np.stack([np.maximum(h, pad), pad, np.zeros_like(h)], axis=2))
    m = mat("pcb", "#0b1430", 0.5, 0.0, coat=0.5); nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    b.inputs["Coat Roughness"].default_value = 0.15
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / P, 1 / 0.54, 1); mp.inputs["Location"].default_value = (0, 0.24 / 0.54, 0)
    L.new(tc.outputs["Object"], mp.inputs[0])
    tc_ = N.new("ShaderNodeTexImage"); tc_.image = imc; tc_.extension = 'REPEAT'; L.new(mp.outputs[0], tc_.inputs[0])
    td = N.new("ShaderNodeTexImage"); td.image = imd; td.extension = 'REPEAT'; L.new(mp.outputs[0], td.inputs[0])
    L.new(tc_.outputs["Color"], b.inputs["Base Color"])
    sp = N.new("ShaderNodeSeparateColor"); L.new(td.outputs["Color"], sp.inputs[0])
    L.new(sp.outputs[1], b.inputs["Metallic"])
    ro = N.new("ShaderNodeMapRange"); ro.inputs[3].default_value = 0.5; ro.inputs[4].default_value = 0.25; L.new(sp.outputs[1], ro.inputs[0])
    L.new(ro.outputs[0], b.inputs["Roughness"])
    co = N.new("ShaderNodeMapRange"); co.inputs[3].default_value = 0.5; co.inputs[4].default_value = 0.0; L.new(sp.outputs[1], co.inputs[0])
    L.new(co.outputs[0], b.inputs["Coat Weight"])            # pads are bare metal, no solder-mask coat
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.35; bump.inputs["Distance"].default_value = 0.00005
    L.new(sp.outputs[0], bump.inputs["Height"]); L.new(bump.outputs[0], b.inputs["Normal"]); L.new(bump.outputs[0], b.inputs["Coat Normal"])
    return m

def smudge(m, lo, hi, scale=60.0):
    """fingerprints and wipe marks: patchy roughness instead of a perfect polish"""
    nt = m.node_tree; N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 3; nz.inputs["Roughness"].default_value = 0.7; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.45; mr.inputs[2].default_value = 0.75
    mr.inputs[3].default_value = lo; mr.inputs[4].default_value = hi
    L.new(nz.outputs[0], mr.inputs[0]); L.new(mr.outputs[0], N["Principled BSDF"].inputs["Roughness"]); return m

def brushed(name, col, rough):
    m = mat(name, col, rough, 1.0, aniso=0.6); nt = m.node_tree; N, L = nt.nodes, nt.links
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3000.0; nz.inputs["Detail"].default_value = 2
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 0.002, 1)
    tc = N.new("ShaderNodeTexCoord"); L.new(tc.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], nz.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs[3].default_value = rough * 0.6; mr.inputs[4].default_value = rough * 1.5
    L.new(nz.outputs[0], mr.inputs[0]); L.new(mr.outputs[0], N["Principled BSDF"].inputs["Roughness"]); return m

M = dict(pcb=pcb_mat(), nickel=brushed("nickel", "#c9ccd2", 0.16), copper=mat("copper", "#d98a5a", 0.22, 1.0),
         chrome=smudge(mat("chrome", "#e8e8ee", 0.06, 1.0), 0.05, 0.16, 90.0), brass=mat("brass", "#D9B13B", 0.2, 1.0),
         black=mat("blackplastic", "#0c0b12", 0.45, 0.0, coat=0.2), chip=mat("chip", "#141419", 0.3),
         alu=brushed("alu", "#a7adb8", 0.3), sc=mat("spreadc", "#1D4ED8", 0.3, 1.0), sm=mat("spreadm", "#a02a86", 0.3, 1.0),
         tube=smudge(mat("tubewall", "#ffffff", 0.03, 0.0, trans=1.0, ior=1.5), 0.02, 0.12, 40.0), cool=liquid("cool", "#7FEFFA", 150.0, tint="#5fe0f2"),
         warm=liquid("warm", "#FFD27A", 150.0, tint="#ffc457"), acryl=smudge(mat("acrylic", "#ffffff", 0.02, 0.0, trans=1.0, ior=1.49), 0.02, 0.2, 70.0),
         smd=mat("smd", "#8f7f66", 0.5), led=mat("led", "#000000", 0.3, 0.0, "#22D3EE", 30))
M["led"].cycles.emission_sampling = 'NONE'

class MB:
    def __init__(s): s.v, s.f, s.mi = [], [], []
    def box(s, x0, x1, y0, y1, z0, z1, m=0):
        o = len(s.v); s.v += [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]: s.f.append(tuple(o + i for i in f)); s.mi.append(m)
    def obj(s, name, mats, bevel=0.0, coll=None):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        for m in mats: me.materials.append(M[m])
        for p, i in zip(me.polygons, s.mi): p.material_index = i
        o = bpy.data.objects.new(name, me); (coll or sc.collection).objects.link(o)
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'NONE'
            for p in me.polygons: p.use_smooth = True
        return o

MOD = bpy.data.collections.new("module")                       # one module, instanced along x
def link_active():
    o = bpy.context.active_object
    for c in o.users_collection: c.objects.unlink(o)
    MOD.objects.link(o); return o
sc.collection.children.link(MOD)
def cyl(m, r, d, loc, rot=(0, 0, 0), verts=48, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=d, location=loc, rotation=rot)
    o = link_active(); o.data.materials.append(M[m]); bpy.ops.object.shade_smooth()
    if bevel: md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 2; md.harden_normals = True
def ring(m, R, r, loc, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=rot); o = link_active(); o.data.materials.append(M[m])
def tube(pts, r, m, coll):
    cu = bpy.data.curves.new("t", 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 8; cu.use_fill_caps = True
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts): bp.co = p; bp.handle_left_type = bp.handle_right_type = 'AUTO'
    cu.resolution_u = 24; o = bpy.data.objects.new("t", cu); coll.objects.link(o); o.data.materials.append(M[m]); return o

# ---------------- one module (CPU at local x=0) ----------------
rnd = random.Random(11)
cx, cy = 0.0, 0.0
mb = MB(); sm = MB()
def bad(x, y):
    return (abs(x - cx) < 0.065 and abs(y - cy) < 0.065) or (0.06 < x < 0.14 and -0.075 < y < 0.21) or (abs(x) < 0.05 and -0.11 < y < -0.065)
for k in range(70):                                      # decoupling-cap rows, as on real boards
    x0 = rnd.uniform(-P / 2, P / 2 - 0.03); y0 = rnd.uniform(-0.20, 0.16); horiz = rnd.random() < 0.5; n = rnd.randint(4, 12)
    for j in range(n):
        x, y = (x0 + j * 0.0026, y0) if horiz else (x0, y0 + j * 0.0026)
        if bad(x, y) or x > P / 2: continue
        sm.box(x, x + (0.0008 if horiz else 0.0016), y, y + (0.0016 if horiz else 0.0008), 0, 0.0006, 0)
for k in range(120):
    x = rnd.uniform(-P / 2, P / 2); y = rnd.uniform(-0.20, 0.17)
    if abs(x - cx) < 0.065 and abs(y - cy) < 0.065: continue
    if 0.06 < x < 0.14 and -0.075 < y < 0.21: continue
    if abs(x) < 0.05 and -0.11 < y < -0.065: continue
    w, d, h = (0.0016, 0.0008, 0.0006) if rnd.random() < .7 else (0.0032, 0.0016, 0.0009)
    if rnd.random() < 0.5: w, d = d, w
    (sm if rnd.random() < .6 else mb).box(x, x + w, y, y + d, 0, h, 0)
for k in range(10):
    x = rnd.uniform(-P / 2, P / 2 - 0.012); y = rnd.uniform(-0.2, 0.15)
    if (abs(x) < 0.075 and abs(y) < 0.075) or (0.055 < x < 0.145) or (abs(x) < 0.06 and y < -0.06): continue
    s = rnd.choice([0.006, 0.009, 0.012]); mb.box(x, x + s, y, y + s, 0, 0.0012, 0)
mb.obj("ics", ["chip"], 0.0002, MOD); sm.obj("smd", ["smd"], 0.0001, MOD)
MB_ = MB(); MB_.box(cx - 0.05, cx + 0.05, cy - 0.055, cy + 0.055, 0, 0.006); MB_.obj("socket", ["black"], 0.0008, MOD)
MB_ = MB(); MB_.box(cx - 0.042, cx + 0.042, cy - 0.046, cy + 0.046, 0.006, 0.014); MB_.obj("base", ["copper"], 0.0006, MOD)
MB_ = MB(); MB_.box(cx - 0.04, cx + 0.04, cy - 0.044, cy + 0.044, 0.014, 0.030); MB_.obj("plate", ["nickel"], 0.0015, MOD)
MB_ = MB(); MB_.box(cx - 0.032, cx + 0.032, cy - 0.036, cy + 0.036, 0.030, 0.036); MB_.obj("acryl", ["acryl"], 0.001, MOD)
for sx in (-1, 1):
    for sy in (-1, 1):
        p = (cx + sx * 0.047, cy + sy * 0.051)
        cyl("chrome", 0.0035, 0.004, (p[0], p[1], 0.022), verts=32, bevel=0.0006); cyl("nickel", 0.0016, 0.02, (p[0], p[1], 0.012), verts=16)
        for k in range(7): ring("chrome", 0.0026, 0.0005, (p[0], p[1], 0.008 + k * 0.0018))
for dx, liq, by, h in ((-0.018, "cool", 0.20, 0.10), (0.018, "warm", 0.235, 0.085)):
    x, y = cx + dx, cy + 0.024
    cyl("brass", 0.0085, 0.006, (x, y, 0.039), verts=6, bevel=0.0007); cyl("chrome", 0.0068, 0.012, (x, y, 0.048), bevel=0.0008)
    for k in range(3): ring("chrome", 0.0068, 0.0007, (x, y, 0.0435 + k * 0.004))
    s = 1 if dx > 0 else 0
    pts = [(x, y, 0.052), (x, y + 0.005, 0.075), (x + 0.01 * s, y + 0.05, h), (x + 0.02 * s, by, h - 0.01)]
    tube(pts, 0.0062, "tube", MOD); tube(pts, 0.0050, liq, MOD)
slots, mc, mm, tops = MB(), MB(), MB(), MB()
for k in range(8):
    x = 0.07 + k * 0.0075; y0, y1 = -0.065, 0.195
    slots.box(x - 0.0022, x + 0.0022, y0 - 0.006, y1 + 0.006, 0, 0.007)
    (mc if k % 2 == 0 else mm).box(x - 0.0014, x + 0.0014, y0, y1, 0.007, 0.040); tops.box(x - 0.0006, x + 0.0006, y0 + 0.004, y1 - 0.004, 0.040, 0.042)
slots.obj("slots", ["black"], 0.0004, MOD); mc.obj("dimm_c", ["sc"], 0.0006, MOD); mm.obj("dimm_m", ["sm"], 0.0006, MOD); tops.obj("dimm_top", ["black"], 0, MOD)
fins = MB()
for k in range(16): x = cx - 0.045 + k * 0.006; fins.box(x, x + 0.0012, cy - 0.105, cy - 0.072, 0, 0.022)
fins.box(cx - 0.046, cx + 0.046, cy - 0.106, cy - 0.071, 0, 0.003); fins.obj("vrm", ["alu"], 0.0003, MOD)
leds = MB()
for k in range(4): leds.box(-0.09 + k * 0.006, -0.09 + k * 0.006 + 0.002, -0.15, -0.148, 0, 0.0008)
leds.obj("leds", ["led"], 0, MOD)
sc.collection.children.unlink(MOD)
for k in KS:
    e = bpy.data.objects.new("mod%d" % k, None); e.instance_type = 'COLLECTION'; e.instance_collection = MOD
    e.location = (k * P, 0, 0); sc.collection.objects.link(e)

# long parts: board, manifolds (rings at P/2 so they repeat), back chassis
X0, X1 = KS[0] * P - P, KS[-1] * P + P
b = MB(); b.box(X0, X1, -0.24, 0.30, -0.0016, 0.0); b.obj("pcb", ["pcb"])
b = MB(); b.box(X0, X1, 0.30, 0.33, -0.002, 0.03); b.box(X0, X1, 0.33, 0.36, -0.05, 0.25, 1); b.obj("chassis", ["alu", "black"])
for y, z, liq in ((0.20, 0.09, "cool"), (0.235, 0.075, "warm")):
    p = [(X0, y, z), ((X0 + X1) / 2, y, z), (X1, y, z)]
    tube(p, 0.011, "tube", sc.collection); tube(p, 0.0095, liq, sc.collection)
    n = int((X1 - X0) / (P / 2))
    for k in range(n + 1):
        x = KS[0] * P + k * P / 2 - P
        bpy.ops.mesh.primitive_torus_add(major_radius=0.0118, minor_radius=0.0014, location=(x, y, z), rotation=(0, math.pi / 2, 0))
        bpy.context.active_object.data.materials.append(M["chrome"])

# ---------------- camera rig (camera + its lights move together) ----------------
rig = bpy.data.objects.new("rig", None); sc.collection.objects.link(rig)
cam = bpy.data.cameras.new("cam"); cam.lens = 50; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = 2.8; cam.dof.aperture_blades = 7; cam.dof.aperture_ratio = 1.0
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; co.parent = rig
co.location = (-0.25, -0.38, 0.21)
tgt = Vector((0.02, 0.06, 0.03)); co.rotation_euler = (tgt - co.location).to_track_quat('-Z', 'Y').to_euler()
cam.dof.focus_distance = (Vector((-0.018, 0.024, 0.045)) - co.location).length
def area(name, col, energy, size, loc, target, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = lin(col)[:3]; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.parent = rig; o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
area("key", "#eef4ff", 30, 0.6, (-0.35, -0.25, 0.55), (0.0, 0.03, 0.0), sy=0.3)
area("rim", "#D946EF", 60, 0.5, (0.25, 0.55, 0.25), (0.0, 0.05, 0.03), sy=0.15)
area("fill", "#3B82F6", 12, 0.5, (0.5, -0.2, 0.12), (0.0, 0.0, 0.02))
area("kick", "#F59E0B", 6, 0.2, (-0.5, 0.15, 0.1), (0.0, 0.0, 0.02))
for f, x in ((1, 0.0), (NF + 1, P)):
    rig.location = (x, 0, 0); rig.keyframe_insert("location", frame=f)
ad = rig.animation_data.action
try: curves = ad.fcurves
except AttributeError: curves = [fc for l in ad.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
for fc in curves:
    for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    fc.extrapolation = 'LINEAR'      # motion blur around frame 0 / 359 sees the same speed

# world: bundled studio HDRI for reflections, dark violet to the camera
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
bg = N["Background"]; env = N.new("ShaderNodeTexEnvironment")
hdr = os.path.join(os.path.dirname(bpy.__file__), "%d.%d" % bpy.app.version[:2], "datafiles", "studiolights", "world", "studio.exr")
if os.path.exists(hdr): env.image = bpy.data.images.load(hdr); L.new(env.outputs[0], bg.inputs[0])
bg.inputs[1].default_value = 0.35
lp = N.new("ShaderNodeLightPath"); bg2 = N.new("ShaderNodeBackground"); bg2.inputs[0].default_value = lin("#0B0A2A"); bg2.inputs[1].default_value = 0.3
mx = N.new("ShaderNodeMixShader"); L.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); L.new(bg.outputs[0], mx.inputs[1]); L.new(bg2.outputs[0], mx.inputs[2])
L.new(mx.outputs[0], N["World Output"].inputs[0])

sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True; cy_clamp = 8.0
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = cy_clamp; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 5; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 4; cy.transparent_max_bounces = 4
cy.use_fast_gi = True; cy.fast_gi_method = 'REPLACE'; cy.ao_bounces_render = 1; sc.world.light_settings.distance = 0.05
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 1.0; cy.use_auto_tile = True; cy.tile_size = 1024; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
