"""subsea-cable: a double-armoured subsea fibre cable on the Gulf seabed, path-traced in Blender Cycles. Built from nothing.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s). Seamless loop: everything the camera can see repeats
every P metres along +Y (the cable axis). The seabed, cable, rubble, marine snow and fish are built for one tile of
length P and placed as linked duplicates at k*P; all procedural textures use a periodic embedding of y
(y -> R cos, R sin with R = P / 2pi) so tiles join without seams. The camera tracks exactly one period from frame 1
to frame 301; every other motion (caustics, fish, pulse, camera sway, focus) completes whole cycles in 300 frames.
--preview : 640x360, 12 samples (look-dev). Final: 16 samples, adaptive 0.05 + OpenImageDenoise (albedo+normal, accurate prefilter).
Only bpy + numpy + stdlib; no external files are read, nothing is written except the frames in --out.
Water is not a path-traced volume (too slow for the 60 s/frame budget at 2560x1440): Beer-Lambert extinction per
colour channel is applied in the compositor from the mist pass (true camera distance), with an in-scatter colour
graded indigo-violet (low) to cyan-teal (overhead) and soft looping light shafts that live only in that in-scatter.
Light: a teal-filtered Blender sun with soft moving surface caustics (evaluated in the sand and rock shaders at the
point where each sun ray meets the surface), a wide violet-blue sky sun for the downwelling ambient, and the only coloured
practical: a faint electric-cyan pulse travelling along the optical fibres inside a quarter-section cutaway.
The exposed copper conductor is the warm gold accent.
"""
import argparse, math, os, time
import numpy as np
import bpy, bmesh

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
A = ap.parse_args()
if A.preview: A.res, A.samples = "640x360", 12
W, H = (int(v) for v in A.res.split("x"))

FPS, NF = 30, 300
P = 4.5                     # tile period along the cable (m); camera travels one period per loop (0.45 m/s)
RP = P / (2 * math.pi)      # radius of the periodic embedding
TILES = range(-1, 5)
S = 1.15                    # cable cross-section scale (outer diameter ~97 mm: shallow-water double armour)
CUT_Y = P / 2               # centre of the cutaway inside each tile
CAM_Y0 = -1.20              # camera y at frame 1 (cutaway is 1.2 m ahead at mid-clip)
rng = np.random.default_rng(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
COL = sc.collection

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ============================================================ periodic noise (numpy) for geometry
_TBL = np.random.default_rng(11).random(65536)
def vnoise(x, y, n_y, cell_x, seed):
    """smooth value noise in [0,1], periodic in y with n_y cells per period P"""
    cy = P / n_y
    gx, gy = x / cell_x, y / cy
    ix, iy = np.floor(gx).astype(np.int64), np.floor(gy).astype(np.int64)
    fx, fy = gx - ix, gy - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    def h(a, b):
        b = np.mod(b, n_y)
        k = (a * 73856093) ^ (b * 19349663) ^ (seed * 83492791)
        return _TBL[k & 65535]
    v00, v10, v01, v11 = h(ix, iy), h(ix + 1, iy), h(ix, iy + 1), h(ix + 1, iy + 1)
    return (v00 * (1 - fx) + v10 * fx) * (1 - fy) + (v01 * (1 - fx) + v11 * fx) * fy

def fbm(x, y, n_y, cell_x, seed, oct=4):
    s, a, t = 0.0, 1.0, 0.0
    for o in range(oct):
        s = s + a * vnoise(x, y, n_y * 2 ** o, cell_x / 2 ** o, seed + o); t += a; a *= 0.5
    return s / t

# ============================================================ cable path, burial and seabed height
R_OUT = 0.042 * S
def cable_x(y):  return 0.045 * np.sin(2 * np.pi * y / P) + 0.012 * np.sin(4 * np.pi * y / P + 1.0)
def cable_dx(y): return 0.045 * 2 * np.pi / P * np.cos(2 * np.pi * y / P) + 0.012 * 4 * np.pi / P * np.cos(4 * np.pi * y / P + 1.0)
def h_low(x, y): return 0.05 * (fbm(x, y, 3, 1.6, 3, 3) - 0.5)
def bury(y):
    b = 0.34 + 0.10 * np.sin(4 * np.pi * y / P + 1.3)
    d = np.mod(y - CUT_Y + P / 2, P) - P / 2          # periodic distance to the cutaway
    g = np.exp(-(d / 0.85) ** 2)
    return b * (1 - g) + 0.08 * g
def cable_z(y):  return h_low(cable_x(y), y) + R_OUT - 2 * R_OUT * bury(y)

RIP_N = 22                                              # ripple wavenumber along y must fit the period
RIP_KY = 2 * np.pi * RIP_N / P
RIP_KX = 2 * np.pi / 0.115 * 0.82
def seabed_h(x, y, want_trough=False):
    xc = cable_x(y); d = np.abs(x - xc)
    warp = (fbm(x, y, 9, 0.5, 21, 3) - 0.5) * 7.0
    ph = RIP_KX * x + RIP_KY * y + warp
    r = np.sin(ph) + 0.32 * np.sin(2 * ph + 0.6)
    amp = (0.35 + 0.65 * vnoise(x, y, 5, 0.9, 31)) * np.clip((d - R_OUT * 0.9) / 0.35, 0, 1) ** 1.5
    rip = 0.0085 * r * amp
    b = bury(y)
    side = np.where(x > xc, 1.0, 0.55)
    mound = (0.30 + 0.9 * b) * R_OUT * np.exp(-(np.maximum(d - R_OUT * 0.75, 0) / 0.09) ** 2) * side
    grain = 0.0025 * (fbm(x, y, 45, 0.1, 41, 3) - 0.5)
    h = h_low(x, y) + rip + mound + grain
    if want_trough: return h, np.clip(-r, 0, 1.3) * amp
    return h

# ============================================================ mesh helpers
def mesh_obj(name, V, F, mats, mat_idx=None, normals=None, uv=None, attrs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(V, dtype=float).tolist(), [], [tuple(f) for f in F])
    n = len(me.polygons)
    me.polygons.foreach_set("use_smooth", [True] * n)
    if mat_idx is not None: me.polygons.foreach_set("material_index", np.asarray(mat_idx, dtype=np.int32))
    for m in mats: me.materials.append(m)
    if uv is not None:
        lv = np.zeros(len(me.loops), dtype=np.int32); me.loops.foreach_get("vertex_index", lv)
        u = me.uv_layers.new(name="UVMap"); u.data.foreach_set("uv", np.asarray(uv, dtype=np.float32)[lv].ravel())
    if attrs:
        for k, v in attrs.items():
            a = me.attributes.new(k, 'FLOAT', 'POINT'); a.data.foreach_set("value", np.asarray(v, dtype=np.float32))
    me.update()
    if normals is not None:
        nn = np.asarray(normals, dtype=float); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
        me.normals_split_custom_set_from_vertices(nn.tolist())
    return me

def place(me, name, loc, rot=(0, 0, 0)):
    ob = bpy.data.objects.new(name, me); COL.objects.link(ob); ob.location = loc; ob.rotation_euler = rot
    return ob

def drv(target, path, expr, idx=-1):
    fc = target.driver_add(path, idx) if idx >= 0 else target.driver_add(path)
    fc.driver.type = 'SCRIPTED'; fc.driver.expression = expr
    return fc

# ============================================================ shader helpers
class NT:
    def __init__(self, m):
        self.t = m.node_tree; self.N = self.t.nodes; self.L = self.t.links
    def n(self, typ, **kw):
        x = self.N.new(typ)
        for k, v in kw.items(): setattr(x, k, v)
        return x
    def link(self, a, b): self.L.new(a, b)
    def set(self, sock, v):
        if hasattr(v, "is_output"): self.L.new(v, sock)
        else: sock.default_value = v
    def math(self, op, a, b=0.0, c=None, clamp=False):
        m = self.n("ShaderNodeMath", operation=op); m.use_clamp = clamp
        self.set(m.inputs[0], a); self.set(m.inputs[1], b)
        if c is not None: self.set(m.inputs[2], c)
        return m.outputs[0]
    def maprange(self, v, a, b, c, d, clamp=True):
        m = self.n("ShaderNodeMapRange"); m.clamp = clamp; self.set(m.inputs[0], v)
        m.inputs[1].default_value, m.inputs[2].default_value, m.inputs[3].default_value, m.inputs[4].default_value = a, b, c, d
        return m.outputs[0]
    def mixc(self, f, a, b):
        m = self.n("ShaderNodeMix", data_type='RGBA'); self.set(m.inputs[0], f); self.set(m.inputs[6], a); self.set(m.inputs[7], b)
        return m.outputs[2]
    def periodic(self, phase=None, src="world"):
        """(x, R cos, R sin) vector and z, periodic in world y with period P"""
        if src == "world":
            g = self.n("ShaderNodeNewGeometry"); pos = g.outputs["Position"]
        else:
            g = self.n("ShaderNodeTexCoord"); pos = g.outputs["Object"]
        sp = self.n("ShaderNodeSeparateXYZ"); self.link(pos, sp.inputs[0])
        ang = self.math('MULTIPLY', sp.outputs[1], 2 * math.pi / P)
        if phase is not None: ang = self.math('ADD', ang, phase)
        c = self.math('MULTIPLY', self.math('COSINE', ang), RP); s = self.math('MULTIPLY', self.math('SINE', ang), RP)
        cb = self.n("ShaderNodeCombineXYZ"); self.link(sp.outputs[0], cb.inputs[0]); self.link(c, cb.inputs[1]); self.link(s, cb.inputs[2])
        return cb.outputs[0], sp.outputs[2]
    def noise(self, vec, w, scale, detail=4.0, rough=0.55):
        x = self.n("ShaderNodeTexNoise", noise_dimensions='3D'); self.link(vec, x.inputs["Vector"])
        x.inputs["Scale"].default_value = scale; x.inputs["Detail"].default_value = detail; x.inputs["Roughness"].default_value = rough
        return x
    def voronoi(self, vec, w, scale, feature='F1', dims='3D'):
        x = self.n("ShaderNodeTexVoronoi", voronoi_dimensions=dims, feature=feature); self.link(vec, x.inputs["Vector"])
        if dims == '4D': self.set(x.inputs["W"], w)
        x.inputs["Scale"].default_value = scale
        return x
    def bump(self, h, strength, dist, normal=None):
        b = self.n("ShaderNodeBump"); b.inputs["Strength"].default_value = strength; b.inputs["Distance"].default_value = dist
        self.link(h, b.inputs["Height"])
        if normal is not None: self.link(normal, b.inputs["Normal"])
        return b.outputs[0]

def principled(name, col, rough=0.5, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    return m, NT(m), b

# ---------------- sand: pale Gulf carbonate sand, darker detritus in ripple troughs, shell grit, fine grain bump
def mat_sand():
    m, t, b = principled("sand", "#9d9178", 0.92)
    v, w = t.periodic()
    n1 = t.noise(v, w, 0.9, 3, 0.6)
    tr = t.n("ShaderNodeAttribute", attribute_name="trough").outputs["Fac"]
    c = t.mixc(t.maprange(n1.outputs[0], 0.35, 0.65, 0, 1), lin("#8f8469"), lin("#a89c80"))
    c = t.mixc(t.maprange(n1.outputs[0], 0.55, 0.75, 0, 0.3), c, lin("#b5ab93"))
    c = t.mixc(t.math('MULTIPLY', tr, 0.55, clamp=True), c, lin("#6f6552"))
    fine = t.noise(v, w, 380.0, 1, 0.5)
    grit = t.maprange(fine.outputs[0], 0.62, 0.72, 0, 1)
    c = t.mixc(t.math('MULTIPLY', grit, 0.5), c, lin("#cfc8b8"))
    t.link(c, b.inputs["Base Color"])
    hh = t.math('ADD', t.math('MULTIPLY', fine.outputs[0], 1.0), t.math('MULTIPLY', grit, 0.6))
    t.link(t.bump(hh, 0.35, 0.0015), b.inputs["Normal"])
    t.link(t.maprange(n1.outputs[0], 0.3, 0.7, 0.86, 0.97), b.inputs["Roughness"])
    return m

# ---------------- cable serving: black polypropylene yarn over bitumen, helical rib, sediment, fouling, barnacles
def mat_serving():
    m, t, b = principled("serving", "#1b1c1e", 0.7)
    uvn = t.n("ShaderNodeUVMap"); sp = t.n("ShaderNodeSeparateXYZ"); t.link(uvn.outputs[0], sp.inputs[0])
    rib = t.math('ADD', t.math('MULTIPLY', sp.outputs[0], 2 * math.pi / 0.0145), t.math('MULTIPLY', sp.outputs[1], 2 * math.pi * 26))
    ribh = t.math('POWER', t.math('ABSOLUTE', t.math('SINE', rib)), 0.6)
    v, w = t.periodic()
    nz = t.noise(v, w, 2.2, 5, 0.6); nf = t.noise(v, w, 14.0, 4, 0.6)
    geo = t.n("ShaderNodeNewGeometry"); nsp = t.n("ShaderNodeSeparateXYZ"); t.link(geo.outputs["Normal"], nsp.inputs[0])
    up = t.maprange(nsp.outputs[2], 0.15, 0.85, 0, 1)
    sed = t.math('MULTIPLY', up, t.maprange(nz.outputs[0], 0.38, 0.62, 0.15, 1.0))
    foul = t.maprange(t.math('ADD', nz.outputs[0], t.math('MULTIPLY', nf.outputs[0], 0.35)), 0.72, 0.86, 0, 1)
    c = t.mixc(t.maprange(nf.outputs[0], 0.3, 0.7, 0, 1), lin("#17181a"), lin("#26262a"))
    c = t.mixc(t.math('MULTIPLY', sed, 0.8), c, lin("#8c7f66"))
    c = t.mixc(t.math('MULTIPLY', foul, 0.85), c, lin("#4b4532"))
    bar = t.voronoi(v, w, 95.0)
    barm = t.math('MULTIPLY', t.maprange(bar.outputs["Distance"], 0.32, 0.12, 0, 1), foul)
    c = t.mixc(barm, c, lin("#b9b2a1"))
    t.link(c, b.inputs["Base Color"])
    t.link(t.maprange(t.math('ADD', sed, foul), 0, 1, 0.62, 0.95), b.inputs["Roughness"])
    hh = t.math('ADD', t.math('MULTIPLY', ribh, t.maprange(sed, 0, 1, 1.0, 0.35)), t.math('MULTIPLY', barm, 2.2))
    hh = t.math('ADD', hh, t.math('MULTIPLY', nf.outputs[0], 0.5))
    t.link(t.bump(hh, 0.6, 0.0016), b.inputs["Normal"])
    return m

def mat_armour():
    m, t, b = principled("armour", "#8e9297", 0.32, 1.0)
    v, w = t.periodic()
    n = t.noise(v, w, 40.0, 4, 0.6); n2 = t.noise(v, w, 6.0, 3, 0.5)
    rust = t.maprange(n2.outputs[0], 0.62, 0.72, 0, 0.8)
    bit = t.maprange(n2.outputs[0], 0.38, 0.30, 0, 1)
    c = t.mixc(t.maprange(n.outputs[0], 0.3, 0.7, 0, 1), lin("#7f8388"), lin("#a2a5a8"))
    c = t.mixc(rust, c, lin("#6b4a33")); c = t.mixc(bit, c, lin("#111111"))
    t.link(c, b.inputs["Base Color"])
    inv = t.math('SUBTRACT', 1.0, t.math('MAXIMUM', rust, bit))
    t.link(inv, b.inputs["Metallic"])
    t.link(t.maprange(n.outputs[0], 0.3, 0.7, 0.25, 0.5), b.inputs["Roughness"])
    t.link(t.bump(n.outputs[0], 0.25, 0.0008), b.inputs["Normal"])
    return m

def mat_copper():
    m, t, b = principled("copper", "#c9894f", 0.24, 1.0)
    v, w = t.periodic(); n = t.noise(v, w, 60.0, 3, 0.5)
    t.link(t.mixc(t.maprange(n.outputs[0], 0.4, 0.7, 0, 0.45), lin("#d49a5c"), lin("#9a6440")), b.inputs["Base Color"])
    t.link(t.maprange(n.outputs[0], 0.3, 0.7, 0.18, 0.34), b.inputs["Roughness"])
    return m

def mat_pe():
    m, t, b = principled("pe", "#131417", 0.38)
    v, w = t.periodic(); n = t.noise(v, w, 30.0, 3, 0.5)
    t.link(t.maprange(n.outputs[0], 0.3, 0.7, 0.3, 0.48), b.inputs["Roughness"])
    return m

def mat_tube():
    m, t, b = principled("tube", "#a9acb0", 0.2, 1.0)
    return m

def mat_fibre():
    """glass fibres with a faint cyan pulse travelling along +Y (object space, so identical in every tile)"""
    m, t, b = principled("fibre", "#dcebf0", 0.12)
    b.inputs["Transmission Weight"].default_value = 0.0
    b.inputs["Emission Color"].default_value = lin("#22D3EE")
    tc = t.n("ShaderNodeTexCoord"); sp = t.n("ShaderNodeSeparateXYZ"); t.link(tc.outputs["Object"], sp.inputs[0])
    val = t.n("ShaderNodeValue"); val.label = "loopT"
    drv(val.outputs[0], "default_value", "(frame - 1) / 300")
    lam = P / 10; npulse = 15
    ph = t.math('SUBTRACT', t.math('DIVIDE', sp.outputs[1], lam), t.math('MULTIPLY', val.outputs[0], npulse))
    fr = t.math('FRACT', ph)
    g = t.math('EXPONENT', t.math('MULTIPLY', t.math('POWER', t.math('DIVIDE', t.math('SUBTRACT', fr, 0.5), 0.13), 2.0), -1.0))
    t.link(t.math('ADD', t.math('MULTIPLY', g, 9.0), 0.35), b.inputs["Emission Strength"])
    try: m.cycles.emission_sampling = 'NONE'   # seen directly; not worth light-sampling 12 thin tubes
    except Exception: pass
    return m

def mat_rock():
    m, t, b = principled("rock", "#8a816d", 0.88)
    v, w = t.periodic(); n = t.noise(v, w, 9.0, 5, 0.62); n2 = t.noise(v, w, 2.0, 3, 0.5)
    geo = t.n("ShaderNodeNewGeometry"); nsp = t.n("ShaderNodeSeparateXYZ"); t.link(geo.outputs["Normal"], nsp.inputs[0])
    c = t.mixc(t.maprange(n.outputs[0], 0.3, 0.7, 0, 1), lin("#77705f"), lin("#a39a84"))
    alg = t.math('MULTIPLY', t.maprange(nsp.outputs[2], 0.2, 0.9, 0, 1), t.maprange(n2.outputs[0], 0.45, 0.6, 0, 0.8))
    c = t.mixc(alg, c, lin("#6a6340"))
    dust = t.math('MULTIPLY', t.maprange(nsp.outputs[2], 0.55, 0.95, 0, 0.75), t.maprange(n.outputs[0], 0.3, 0.6, 0.4, 1))
    c = t.mixc(dust, c, lin("#a39678")); t.link(c, b.inputs["Base Color"])
    t.link(t.bump(t.math('ADD', n.outputs[0], t.math('MULTIPLY', t.noise(v, w, 45.0, 3, 0.6).outputs[0], 0.5)), 0.8, 0.003), b.inputs["Normal"])
    return m

def mat_coral():
    m, t, b = principled("coral", "#a89e88", 0.92)
    v, w = t.periodic(); n = t.noise(v, w, 12.0, 4, 0.6)
    vo = t.voronoi(v, w, 420.0)
    pit = t.maprange(vo.outputs["Distance"], 0.0, 0.3, 0, 1)
    c = t.mixc(t.maprange(n.outputs[0], 0.35, 0.7, 0, 1), lin("#91876f"), lin("#b9b09b"))
    c = t.mixc(t.maprange(n.outputs[0], 0.68, 0.8, 0, 0.7), c, lin("#7a7055"))
    t.link(c, b.inputs["Base Color"])
    t.link(t.bump(t.math('ADD', pit, t.math('MULTIPLY', n.outputs[0], 0.6)), 0.6, 0.0012), b.inputs["Normal"])
    return m

def mat_fish():
    m, t, b = principled("fish", "#4a5056", 0.38, 0.55)
    return m

def mat_snow():
    m, t, b = principled("snow", "#d6dbd3", 0.8)
    b.inputs["Transmission Weight"].default_value = 0.35
    return m

SURF = 7.5                                    # water surface height above the seabed (m)
SUN_ROT = (math.radians(-24), 0, math.radians(28))
import mathutils
_L = mathutils.Euler(SUN_ROT).to_matrix() @ mathutils.Vector((0, 0, -1))   # direction the sunlight travels
TO_SUN = (-_L.x, -_L.y, -_L.z)

def add_caustics(m, lo=0.80, hi=1.22):
    """Sunlight focused by the moving surface: evaluate a two-layer caustic network at the point where the sun ray
    through this shading point meets the surface, and multiply the albedo by it. Same look as a transparent caustic
    sheet in the sun's shadow rays, at a fraction of the cost. Loops: each layer drifts one period per clip."""
    t = NT(m); b = t.N["Principled BSDF"]; src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else None
    g = t.n("ShaderNodeNewGeometry"); sp = t.n("ShaderNodeSeparateXYZ"); t.link(g.outputs["Position"], sp.inputs[0])
    k = t.math('DIVIDE', t.math('SUBTRACT', SURF, sp.outputs[2]), TO_SUN[2])
    xs = t.math('ADD', sp.outputs[0], t.math('MULTIPLY', k, TO_SUN[0])); ys = t.math('ADD', sp.outputs[1], t.math('MULTIPLY', k, TO_SUN[1]))
    val = t.n("ShaderNodeValue"); drv(val.outputs[0], "default_value", "(frame - 1) / 300")
    def layer(sign, off, scale):
        ang = t.math('ADD', t.math('MULTIPLY', ys, 2 * math.pi / P), t.math('MULTIPLY', val.outputs[0], sign * 2 * math.pi))
        cb = t.n("ShaderNodeCombineXYZ"); t.link(t.math('ADD', xs, off), cb.inputs[0])
        t.link(t.math('ADD', t.math('MULTIPLY', t.math('COSINE', ang), RP), off * 0.7), cb.inputs[1])
        t.link(t.math('SUBTRACT', t.math('MULTIPLY', t.math('SINE', ang), RP), off), cb.inputs[2])
        vo = t.n("ShaderNodeTexVoronoi", voronoi_dimensions='3D', feature='DISTANCE_TO_EDGE'); vo.inputs["Scale"].default_value = scale
        vo.inputs["Randomness"].default_value = 0.85; t.link(cb.outputs[0], vo.inputs["Vector"])
        return t.maprange(vo.outputs["Distance"], 0.0, 0.16, 1.0, 0.0)
    l1 = layer(1.0, 0.0, 2.6); l2 = layer(-1.0, 3.7, 3.4)
    net = t.math('POWER', t.math('MAXIMUM', l1, t.math('MULTIPLY', l2, 0.8)), 1.6)
    c = t.maprange(net, 0, 1, lo, hi)
    mx = t.n("ShaderNodeMix", data_type='RGBA', blend_type='MULTIPLY'); mx.inputs[0].default_value = 1.0
    if src is not None: t.link(src, mx.inputs[6])
    else: mx.inputs[6].default_value = b.inputs["Base Color"].default_value
    cc = t.n("ShaderNodeCombineXYZ"); t.link(c, cc.inputs[0]); t.link(c, cc.inputs[1]); t.link(c, cc.inputs[2])
    t.link(cc.outputs[0], mx.inputs[7]); t.link(mx.outputs[2], b.inputs["Base Color"])
    return m

M_SAND, M_SERV, M_ARM, M_CU, M_PE, M_TUBE, M_FIB = mat_sand(), mat_serving(), mat_armour(), mat_copper(), mat_pe(), mat_tube(), mat_fibre()
M_ROCK, M_CORAL, M_FISH, M_SNOW = mat_rock(), mat_coral(), mat_fish(), mat_snow()
for _m in (M_SAND, M_ROCK): add_caustics(_m)

# ============================================================ seabed tile (periodic heights, analytic normals)
def build_seabed():
    xs = np.concatenate([np.arange(-14.0, -3.0, 0.10), np.arange(-3.0, 3.0, 0.025), np.arange(3.0, 14.0001, 0.10)])
    ys = np.linspace(0, P, int(round(P / 0.025)) + 1)
    X, Y = np.meshgrid(xs, ys)
    Z, TR = seabed_h(X, Y, True)
    e = 0.004
    dzx = (seabed_h(X + e, Y) - seabed_h(X - e, Y)) / (2 * e)
    dzy = (seabed_h(X, Y + e) - seabed_h(X, Y - e)) / (2 * e)
    Nn = np.stack([-dzx, -dzy, np.ones_like(Z)], -1).reshape(-1, 3)
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    nx, ny = len(xs), len(ys)
    i, j = np.meshgrid(np.arange(ny - 1), np.arange(nx - 1), indexing='ij')
    a = (i * nx + j).ravel()
    F = np.stack([a, a + 1, a + nx + 1, a + nx], -1)
    return mesh_obj("seabed", V, F, [M_SAND], normals=Nn, attrs={"trough": TR.ravel()})

# ============================================================ cable tile (quarter-section cutaway, stepped layers)
SECT_A0 = math.radians(-14.0)       # cut sector starts here (theta measured in the x-z plane from +x)
SECT_N = 31; DTH = math.radians(4.0); NTH = 90   # 31 x 4 deg = 124 deg sector, 90 x 4 = 360
WIN = {"serv": 1.16, "arm2": 1.00, "arm1": 0.86, "pe": 0.72, "cu": 0.60, "tube": 0.50}

def ysamples(e0, e1, w0, w1, dy):
    pts = []
    for a, b_ in ((e0, w0), (w0, w1), (w1, e1)):
        if b_ - a < 1e-6: continue
        n = max(1, int(math.ceil((b_ - a) / dy))); pts.append(np.linspace(a, b_, n + 1)[:-1])
    pts.append([e1]); return np.unique(np.concatenate(pts))

class Acc:
    def __init__(self): self.V, self.F, self.N, self.UV, self.MI = [], [], [], [], []; self.nv = 0
    def add(self, V, F, Nn, UV, mi):
        o = self.nv; self.V.append(V); self.F.append([tuple(int(v) + o for v in f) for f in F]); self.N.append(Nn); self.UV.append(UV)
        self.MI.append(np.full(len(F), mi)); self.nv += len(V)
    def build(self, name, mats, custom_normals=True):
        V = np.concatenate(self.V); Nn = np.concatenate(self.N) if custom_normals else None; UV = np.concatenate(self.UV)
        F = [f for arr in self.F for f in arr]
        return mesh_obj(name, V, F, mats, np.concatenate(self.MI), Nn, UV)

def centre(y): return cable_x(y), cable_z(y)

def shell(acc, ri, ro, e0, e1, win, mi, dy):
    w0, w1 = CUT_Y - win / 2, CUT_Y + win / 2
    ys = ysamples(e0, e1, w0, w1, dy); th = SECT_A0 + DTH * np.arange(NTH)
    ny = len(ys); xc, zc = centre(ys); dxc = cable_dx(ys)
    Yg, Tg = np.meshgrid(ys, th, indexing='ij')
    ct, st = np.cos(Tg), np.sin(Tg)
    XC, ZC, DX = xc[:, None], zc[:, None], dxc[:, None]
    def ring(r):
        V = np.stack([XC + r * ct, Yg, ZC + r * st], -1).reshape(-1, 3)
        Nn = np.stack([ct, -DX * ct, st], -1).reshape(-1, 3)
        return V, Nn
    Vo, No = ring(ro); Vi, Ni = ring(ri)
    UVo = np.stack([Yg, (Tg - SECT_A0) / (2 * np.pi)], -1).reshape(-1, 2)
    ymid = 0.5 * (ys[:-1] + ys[1:])
    rem = np.zeros((ny - 1, NTH), bool)
    rem[(ymid > w0) & (ymid < w1), :SECT_N] = True
    idx = lambda i, j: i * NTH + (j % NTH)
    Fo, Fi = [], []
    for i in range(ny - 1):
        for j in range(NTH):
            if rem[i, j]: continue
            a, b_, c, d = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            Fo.append((a, b_, c, d)); Fi.append((d, c, b_, a))
    nO = len(Vo)
    acc.add(np.concatenate([Vo, Vi]), Fo + [tuple(v + nO for v in f) for f in Fi], np.concatenate([No, -Ni]),
            np.concatenate([UVo, UVo]), mi)
    # walls (own vertices, flat normals)
    WV, WF, WN = [], [], []
    def wall(p0o, p0i, p1i, p1o, want):
        q = np.array([p0o, p0i, p1i, p1o]); n = np.cross(q[1] - q[0], q[3] - q[0]); n /= np.linalg.norm(n) + 1e-12
        if np.dot(n, want) < 0: q = q[::-1]; n = -n
        k = len(WV) * 4; WV.append(q); WF.append((k, k + 1, k + 2, k + 3)); WN.append(np.repeat(n[None], 4, 0))
    for i in range(ny - 1):
        for j in range(NTH):
            if rem[i, j]: continue
            for dj in (-1, 1):                          # theta neighbours
                if rem[i, (j + dj) % NTH]:
                    jj = j + 1 if dj == 1 else j
                    a, b_ = idx(i, jj), idx(i + 1, jj)
                    tdir = np.array([-math.sin(th[jj % NTH]), 0, math.cos(th[jj % NTH])]) * dj
                    wall(Vo[a], Vi[a], Vi[b_], Vo[b_], tdir)
            for di in (-1, 1):                          # y neighbours
                ii = i + di
                if 0 <= ii < ny - 1 and rem[ii, j]:
                    r_ = i + 1 if di == 1 else i
                    a, b_ = idx(r_, j), idx(r_, j + 1)
                    wall(Vo[a], Vi[a], Vi[b_], Vo[b_], np.array([0, di, 0.0]))
    if WV:
        V = np.concatenate(WV); acc.add(V, WF, np.concatenate(WN), np.stack([V[:, 1], V[:, 0] * 7], -1), mi)

def tube_along(acc, pts, rad, mi, nseg=8, uvy=None):
    """sweep a circle along a polyline; capped ends"""
    pts = np.asarray(pts); n = len(pts)
    if n < 2: return
    T = np.gradient(pts, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    ref = np.array([0, 0, 1.0]); N1 = np.cross(T, ref); N1 /= np.linalg.norm(N1, axis=1, keepdims=True) + 1e-12
    N2 = np.cross(T, N1)
    a = 2 * np.pi * np.arange(nseg) / nseg
    dirs = np.cos(a)[None, :, None] * N1[:, None, :] + np.sin(a)[None, :, None] * N2[:, None, :]
    V = (pts[:, None, :] + rad * dirs).reshape(-1, 3); Nn = dirs.reshape(-1, 3)
    F = []
    for i in range(n - 1):
        for j in range(nseg):
            F.append((i * nseg + j, i * nseg + (j + 1) % nseg, (i + 1) * nseg + (j + 1) % nseg, (i + 1) * nseg + j))
    UV = np.stack([np.repeat(pts[:, 1], nseg), np.tile(a / (2 * np.pi), n)], -1)
    # caps: centre vertices with axial normals
    c0, c1 = len(V), len(V) + 1
    V = np.concatenate([V, pts[[0]], pts[[-1]]]); Nn = np.concatenate([Nn, -T[[0]], T[[-1]]])
    UV = np.concatenate([UV, [[pts[0, 1], 0]], [[pts[-1, 1], 0]]])
    for j in range(nseg):
        F.append((c0, (j + 1) % nseg, j)); F.append((c1, (n - 1) * nseg + j, (n - 1) * nseg + (j + 1) % nseg))
    acc.add(V, F, Nn, UV, mi)

def wires(acc, rc, rw, count, lay, win, e0, e1, mi, seed):
    w0, w1 = CUT_Y - win / 2, CUT_Y + win / 2
    ys = np.arange(e0, e1 + 1e-9, 0.006)
    rg = np.random.default_rng(seed)
    for k in range(count):
        ph = 2 * np.pi * k / count + rg.normal(0, 0.01)
        phi = ph + 2 * np.pi * ys / lay
        xc, zc = centre(ys)
        pts = np.stack([xc + rc * np.cos(phi), ys, zc + rc * np.sin(phi)], -1)
        rel = np.mod(phi - SECT_A0, 2 * np.pi)
        cut = (ys > w0) & (ys < w1) & (rel < SECT_N * DTH)
        run = []
        for i in range(len(ys)):
            if not cut[i]: run.append(pts[i])
            else:
                if len(run) > 1: tube_along(acc, run, rw, mi)
                run = []
        if len(run) > 1: tube_along(acc, run, rw, mi)

def build_cable():
    acc = Acc()
    ws0, ws1 = CUT_Y - WIN["serv"] / 2 - 0.04, CUT_Y + WIN["serv"] / 2 + 0.04
    shell(acc, 0.0320 * S, R_OUT, 0.0, P, WIN["serv"], 0, 0.02)
    wires(acc, 0.0280 * S, 0.0038 * S, 22, 0.62, WIN["arm2"], ws0, ws1, 1, 1)
    wires(acc, 0.0205 * S, 0.0033 * S, 18, -0.52, WIN["arm1"], ws0, ws1, 1, 2)
    shell(acc, 0.0075 * S, 0.0170 * S, ws0, ws1, WIN["pe"], 2, 0.01)
    cu0, cu1 = CUT_Y - WIN["pe"] / 2 - 0.03, CUT_Y + WIN["pe"] / 2 + 0.03
    shell(acc, 0.0050 * S, 0.0075 * S, cu0, cu1, WIN["cu"], 3, 0.01)
    t0, t1 = CUT_Y - WIN["cu"] / 2 - 0.03, CUT_Y + WIN["cu"] / 2 + 0.03
    shell(acc, 0.0040 * S, 0.0050 * S, t0, t1, WIN["tube"], 4, 0.01)
    # optical fibres: 12 strands in a slow helix inside the steel tube
    f0, f1 = CUT_Y - WIN["tube"] / 2 - 0.03, CUT_Y + WIN["tube"] / 2 + 0.03
    ys = np.arange(f0, f1 + 1e-9, 0.008); xc, zc = centre(ys)
    for k in range(12):
        rr = (0.0012 if k < 4 else 0.0026) * S; ph = 2 * np.pi * k / (4 if k < 4 else 8) + (0.4 if k >= 4 else 0)
        phi = ph + 2 * np.pi * ys / 0.35
        pts = np.stack([xc + rr * np.cos(phi), ys, zc + rr * np.sin(phi)], -1)
        tube_along(acc, pts, 0.00085 * S, 5, nseg=6)
    return acc.build("cable", [M_SERV, M_ARM, M_PE, M_CU, M_TUBE, M_FIB])

# ============================================================ rubble tile: coral sticks, rocks, gravel
def ico(sub):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    V = np.array([v.co[:] for v in bm.verts]); F = [tuple(v.index for v in f.verts) for f in bm.faces]; bm.free()
    return V, F
ICO2, ICO1 = ico(2), ico(1)

def rotm(yaw, pitch, roll):
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]]); Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    return Rz @ Ry @ Rx

def build_rubble():
    acc = Acc(); rg = np.random.default_rng(5)
    def pos(nclust=True):
        while True:
            if nclust and rg.random() < 0.65:
                c = CL[rg.integers(len(CL))]; x, y = c[0] + rg.normal(0, 0.35), c[1] + rg.normal(0, 0.35)
            else: x, y = rg.uniform(-5.5, 5.5), rg.uniform(0, P)
            y = y % P
            if abs(x - cable_x(y)) > R_OUT * 1.05: return x, y
    CL = [(rg.uniform(-3, 3.5), rg.uniform(0, P)) for _ in range(7)] + [(cable_x(y) + s * 0.12, y) for y, s in ((0.6, 1), (3.6, -1), (1.4, -1))]
    def put(V0, F0, sc_, x, y, sink, R_, mi):
        V = (V0 * sc_) @ R_.T; z = seabed_h(np.array([x]), np.array([y]))[0]
        V = V + np.array([x, y, z - sink])
        Nn = V0 / (np.linalg.norm(V0, axis=1, keepdims=True) + 1e-9); Nn = (Nn / np.maximum(sc_, 1e-4)) @ R_.T
        acc.add(V, F0, Nn, V[:, :2] * 3, mi)
    Vb, Fb = ICO2
    for k in range(80):                                        # rocks
        x, y = pos(); s = 0.012 + 0.05 * rg.random() ** 2.4
        k_ = rg.normal(0, 1, (9, 3)) * np.array([1.8] * 4 + [4.5] * 5)[:, None]; a_ = np.concatenate([rg.uniform(0.08, 0.18, 4), rg.uniform(0.02, 0.05, 5)]); p_ = rg.uniform(0, 6.28, 9)
        disp = 1 + (a_[None] * np.sin(Vb @ k_.T + p_[None])).sum(1)
        cutn = rg.normal(0, 1, 3); cutn /= np.linalg.norm(cutn); disp = np.minimum(disp, (0.55 + 0.3 * rg.random()) / np.maximum(Vb @ cutn, 1e-3))
        V0 = Vb * disp[:, None]
        put(V0, Fb, np.array([s * rg.uniform(0.9, 1.4), s * rg.uniform(0.8, 1.2), s * rg.uniform(0.65, 0.95)]), x, y,
            s * 0.18, rotm(rg.uniform(0, 6.28), rg.normal(0, 0.15), rg.normal(0, 0.15)), 0)
    Vg, Fg = ICO1
    for k in range(380):                                       # gravel and shell grit
        x, y = pos(); s = 0.004 + 0.009 * rg.random() ** 2
        disp = 1 + 0.15 * np.sin(Vg @ rg.normal(0, 2.5, 3) + rg.uniform(0, 6))
        put(Vg * disp[:, None], Fg, np.array([s, s * rg.uniform(0.7, 1.1), s * 0.55]), x, y, s * 0.2,
            rotm(rg.uniform(0, 6.28), 0, 0), int(rg.random() < 0.6))
    for k in range(100):                                       # branching coral rubble sticks
        x, y = pos(); L = 0.03 + 0.09 * rg.random() ** 1.7; r = 0.0045 + 0.007 * rg.random()
        yaw = rg.uniform(0, 6.28); z0 = seabed_h(np.array([x]), np.array([y]))[0] + r * 0.45
        def stick(p0, d, L, r):
            n = max(4, int(L / 0.008)); t = np.linspace(0, 1, n)
            bend = np.cross(d, [0, 0, 1.0]); bend /= np.linalg.norm(bend) + 1e-9
            pts = p0[None] + t[:, None] * L * d[None] + (np.sin(t * 3.1) * rg.normal(0, 0.15) * L)[:, None] * bend[None]
            rr = r * (1 - 0.35 * t) * (1 + 0.22 * np.sin(t * 31 + rg.uniform(0, 6)) * np.sin(t * 13 + rg.uniform(0, 6)))
            nseg = 7; a = 2 * np.pi * np.arange(nseg) / nseg
            N1 = bend; N2 = np.cross(d, N1)
            dirs = np.cos(a)[:, None] * N1[None] + np.sin(a)[:, None] * N2[None]
            V = (pts[:, None, :] + rr[:, None, None] * dirs[None]).reshape(-1, 3)
            Nn = np.repeat(dirs[None], n, 0).reshape(-1, 3)
            F = [(i * nseg + j, i * nseg + (j + 1) % nseg, (i + 1) * nseg + (j + 1) % nseg, (i + 1) * nseg + j)
                 for i in range(n - 1) for j in range(nseg)]
            c0, c1 = len(V), len(V) + 1
            V = np.concatenate([V, pts[[0]], pts[[-1]]]); Nn = np.concatenate([Nn, [-d], [d]])
            F += [(c0, (j + 1) % nseg, j) for j in range(nseg)] + [(c1, (n - 1) * nseg + j, (n - 1) * nseg + (j + 1) % nseg) for j in range(nseg)]
            acc.add(V, F, Nn, V[:, :2] * 3, 1)
            return pts
        d = np.array([math.cos(yaw), math.sin(yaw), rg.normal(0, 0.08)]); d /= np.linalg.norm(d)
        pts = stick(np.array([x, y, z0]), d, L, r)
        if rg.random() < 0.55:
            m_ = pts[len(pts) // 2]; yaw2 = yaw + rg.choice([-1, 1]) * rg.uniform(0.4, 0.8)
            d2 = np.array([math.cos(yaw2), math.sin(yaw2), rg.uniform(0.0, 0.25)]); d2 /= np.linalg.norm(d2)
            stick(m_, d2, L * rg.uniform(0.35, 0.6), r * 0.75)
    return acc.build("rubble", [M_ROCK, M_CORAL], False)

# ============================================================ marine snow and fish
def build_snow():
    acc = Acc(); rg = np.random.default_rng(9)
    V0 = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1.0]])
    F0 = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    n = 2200
    X = rg.uniform(-3.2, 3.6, n); Y = rg.uniform(0, P, n); Z = 0.06 + 2.4 * rg.random(n) ** 1.3
    Sz = 0.0010 + 0.0030 * rg.random(n) ** 3
    for i in range(n):
        s = Sz[i] * rg.uniform(0.6, 1.4, 3); V = V0 * s + [X[i], Y[i], Z[i]]
        acc.add(V, F0, V0, np.zeros((6, 2)), 0)
    return acc.build("snow", [M_SNOW], False)

def build_fish():
    L = 0.20; ns, nr = 22, 10
    s = np.linspace(0, 1, ns)
    hgt = 0.052 * np.sin(np.pi * np.clip(s / 0.86, 0, 1) ** 0.7) ** 0.9 + 0.006
    wid = 0.42 * hgt * (1 - 0.5 * s)
    a = 2 * np.pi * np.arange(nr) / nr
    V = []
    for i in range(ns):
        for j in range(nr):
            V.append((wid[i] * math.cos(a[j]), -L / 2 + s[i] * L * 0.86, hgt[i] * math.sin(a[j]) - 0.004 * s[i]))
    F = [(i * nr + j, i * nr + (j + 1) % nr, (i + 1) * nr + (j + 1) % nr, (i + 1) * nr + j) for i in range(ns - 1) for j in range(nr)]
    k = len(V); yt = -L / 2 + L * 0.86
    V += [(0, yt - 0.01, 0.0), (0, L / 2 + 0.012, 0.05), (0, L / 2 - 0.006, 0.0), (0, L / 2 + 0.012, -0.045)]
    F += [(k, k + 1, k + 2), (k, k + 2, k + 3), (k + 2, k + 1, k), (k + 3, k + 2, k)]
    k = len(V)                                                       # dorsal fin
    V += [(0, -0.02, 0.05), (0, 0.035, 0.07), (0, 0.05, 0.035)]
    F += [(k, k + 1, k + 2), (k + 2, k + 1, k)]
    V = np.array(V); V[:, 1] *= -1                                    # head towards -Y
    F = [f[::-1] for f in F]
    me = mesh_obj("fish", V, F, [M_FISH])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return me

# ============================================================ assemble tiles
t_build = time.time()
ME_SEA, ME_CAB, ME_RUB, ME_SNOW, ME_FISH = build_seabed(), build_cable(), build_rubble(), build_snow(), build_fish()
for k in TILES:
    place(ME_SEA, "seabed_%d" % k, (0, k * P, 0)); place(ME_CAB, "cable_%d" % k, (0, k * P, 0))
    place(ME_RUB, "rubble_%d" % k, (0, k * P, 0))
    place(ME_SNOW, "snow_%d" % k, (0, k * P, 0))   # static: it drifts past by parallax, and keeps the motion BVH small
frg = np.random.default_rng(13)
FISH = [(frg.uniform(-1.6, 2.4), frg.uniform(0, P), frg.uniform(0.45, 1.1), frg.uniform(0, 6.28), frg.uniform(0.75, 1.15)) for _ in range(6)]
for k in range(-1, 7):
    for i, (fx, fy, fz, ph, s) in enumerate(FISH):
        fo = place(ME_FISH, "fish_%d_%d" % (k, i), (fx, 0, fz)); fo.scale = (s, s, s)
        drv(fo, "location", "%f - %f * (frame - 1) / 300" % (k * P + fy, P), 1)
        drv(fo, "location", "%f + 0.05 * sin(2 * pi * (frame - 1) / 300 + %f)" % (fz, ph), 2)
        drv(fo, "location", "%f + 0.08 * sin(2 * pi * 2 * (frame - 1) / 300 + %f)" % (fx, ph), 0)
        drv(fo, "rotation_euler", "0.10 * sin(2 * pi * 24 * (frame - 1) / 300 + %f)" % ph, 2)

# ============================================================ lights: sun (caustics are in the surface shaders); downwelling sky
sun = bpy.data.lights.new("sun", 'SUN'); sun.energy = 4.0; sun.angle = math.radians(1.2); sun.color = (0.62, 0.90, 0.92)
so = bpy.data.objects.new("sun", sun); COL.objects.link(so)
so.rotation_euler = SUN_ROT

wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; t = NT(wd)
tc = t.n("ShaderNodeTexCoord"); sp = t.n("ShaderNodeSeparateXYZ"); t.link(tc.outputs["Generated"], sp.inputs[0])
up = t.maprange(sp.outputs[2], -0.1, 0.9, 0, 1)
ramp = t.n("ShaderNodeValToRGB"); t.link(up, ramp.inputs[0])
ramp.color_ramp.elements[0].color = lin("#151236"); ramp.color_ramp.elements[1].color = lin("#3f9fb5")
e = ramp.color_ramp.elements.new(0.35); e.color = lin("#2a2c7a")
bg = t.N["Background"]; t.link(ramp.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.0
blockers = bpy.data.collections.new("blockers")
for ob in list(COL.objects):
    if ob.type == 'MESH': blockers.objects.link(ob)
sky = bpy.data.lights.new("sky", 'SUN'); sky.energy = 1.4; sky.angle = math.radians(150); sky.color = (0.50, 0.50, 1.0)
sko = bpy.data.objects.new("sky", sky); COL.objects.link(sko); sko.rotation_euler = (math.radians(-8), 0, 0)
try:
    sko.light_linking.blocker_collection = blockers
except Exception as ex:
    print("shadow linking unavailable:", ex)


# ============================================================ camera: 32 mm, f/3.2, tracking one period per loop
cam = bpy.data.cameras.new("cam"); cam.lens = 28; cam.sensor_width = 36; cam.clip_start = 0.05; cam.clip_end = 80
cam.dof.use_dof = True; cam.dof.aperture_fstop = 3.2; cam.dof.aperture_blades = 7; cam.dof.aperture_ratio = 1.0
co = bpy.data.objects.new("cam", cam); COL.objects.link(co); sc.camera = co
T_ = "((frame - 1) / 300)"
drv(co, "location", "0.30 + 0.02 * sin(2 * pi * %s + 0.4)" % T_, 0)
drv(co, "location", "%f + %f * %s" % (CAM_Y0, P, T_), 1)
drv(co, "location", "0.34 + 0.012 * sin(4 * pi * %s + 0.9)" % T_, 2)
drv(co, "rotation_euler", "%f + 0.008 * sin(4 * pi * %s + 1.7)" % (math.radians(90 - 10), T_), 0)
drv(co, "rotation_euler", "0.006 * sin(2 * pi * %s + 2.1)" % T_, 1)
drv(co, "rotation_euler", "%f + 0.012 * sin(2 * pi * %s + 0.3)" % (math.radians(9), T_), 2)
drv(cam.dof, "focus_distance", "2.35 + 1.05 * cos(2 * pi * %s)" % T_)

# ============================================================ render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 2; cy.diffuse_bounces = 0; cy.glossy_bounces = 1; cy.transmission_bounces = 1; cy.volume_bounces = 0
cy.transparent_max_bounces = 4; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0; cy.use_auto_tile = False; cy.seed = 0
sc.render.use_persistent_data = True
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = 0.0

# ---------------- water in the compositor (replaces a path-traced volume: ~10x faster at the same look)
# Per-channel Beer-Lambert extinction from the mist pass (true camera distance), in-scattered water colour graded
# from indigo-violet low in frame to cyan-teal overhead, and soft light shafts that only live in the in-scatter term.
sc.world.mist_settings.start = 0.0; sc.world.mist_settings.depth = 20.0; sc.world.mist_settings.falloff = 'LINEAR'
bpy.context.view_layer.use_pass_mist = True
SIG = (0.42, 0.20, 0.17)            # extinction per metre (red absorbed first): ~7 m visibility, Gulf turbidity
FOG_GAIN = 1.0
SHAFT_T = None
try:
    ng = bpy.data.node_groups.new("comp", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    N_, L_ = ng.nodes, ng.links
    def cm(op, a, b=0.0, clamp=False):
        m = N_.new("ShaderNodeMath"); m.operation = op; m.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if hasattr(v, "is_output"): L_.new(v, m.inputs[i])
            else: m.inputs[i].default_value = v
        return m.outputs[0]
    rl = N_.new("CompositorNodeRLayers")
    dist = cm('MULTIPLY', rl.outputs["Mist"], 20.0)
    # screen coordinates 0..1
    ic = N_.new("CompositorNodeImageCoordinates"); L_.new(rl.outputs["Image"], ic.inputs[0])
    sxy = N_.new("ShaderNodeSeparateXYZ"); L_.new(ic.outputs["Pixel"], sxy.inputs[0])
    u = cm('DIVIDE', sxy.outputs[0], float(W)); v = cm('DIVIDE', sxy.outputs[1], float(H))
    ramp = N_.new("ShaderNodeValToRGB"); L_.new(v, ramp.inputs[0]); cr = ramp.color_ramp
    def lc(h, g): c = lin(h); return (c[0] * g, c[1] * g, c[2] * g, 1.0)
    cr.elements[0].position = 0.0; cr.elements[0].color = lc("#1b1846", 0.55)
    cr.elements[1].position = 1.0; cr.elements[1].color = lc("#5fc3d4", 0.42)
    e = cr.elements.new(0.45); e.color = lc("#22507a", 0.40)
    # light shafts: rays converging on a point above the top-right of frame, slowly drifting (whole cycles per loop)
    kx = cm('DIVIDE', cm('SUBTRACT', u, 0.70), cm('SUBTRACT', 1.85, v))
    tv = N_.new("ShaderNodeValue"); SHAFT_T = tv
    ang = cm('MULTIPLY', tv.outputs[0], 2 * math.pi)
    cx = N_.new("ShaderNodeCombineXYZ")
    L_.new(cm('MULTIPLY', kx, 9.0), cx.inputs[0]); L_.new(cm('MULTIPLY', cm('COSINE', ang), 0.9), cx.inputs[1])
    L_.new(cm('MULTIPLY', cm('SINE', ang), 0.9), cx.inputs[2])
    nz = N_.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.0; nz.inputs["Detail"].default_value = 2.0
    L_.new(cx.outputs[0], nz.inputs["Vector"])
    mr = N_.new("ShaderNodeMapRange"); L_.new(nz.outputs[0], mr.inputs[0])
    mr.inputs[1].default_value, mr.inputs[2].default_value = 0.42, 0.78; mr.inputs[3].default_value, mr.inputs[4].default_value = 0.0, 1.0
    vf = cm('POWER', cm('MAXIMUM', v, 0.0), 1.6)
    shaft = cm('ADD', 1.0, cm('MULTIPLY', cm('MULTIPLY', mr.outputs[0], vf), 0.85))
    sep = N_.new("CompositorNodeSeparateColor"); L_.new(rl.outputs["Image"], sep.inputs[0])
    sepf = N_.new("CompositorNodeSeparateColor"); L_.new(ramp.outputs[0], sepf.inputs[0])
    com = N_.new("CompositorNodeCombineColor")
    for i, ch in enumerate(("Red", "Green", "Blue")):
        T = cm('EXPONENT', cm('MULTIPLY', dist, -SIG[i]))
        fog = cm('MULTIPLY', cm('MULTIPLY', sepf.outputs[ch], shaft), FOG_GAIN)
        L_.new(cm('ADD', cm('MULTIPLY', sep.outputs[ch], T), cm('MULTIPLY', fog, cm('SUBTRACT', 1.0, T))), com.inputs[ch])
    ld = N_.new("CompositorNodeLensdist")
    ld.inputs["Distortion"].default_value = -0.012; ld.inputs["Dispersion"].default_value = 0.010
    L_.new(com.outputs[0], ld.inputs["Image"])
    cb = N_.new("CompositorNodeColorBalance"); cols = [x for x in cb.inputs if x.type == "RGBA"]
    cols[0].default_value = (0.99, 0.985, 1.02, 1); cols[2].default_value = (1.02, 1.0, 0.98, 1)
    cb.inputs["Factor"].default_value = 1.0; L_.new(ld.outputs[0], cb.inputs["Image"])
    r2 = cm('ADD', cm('POWER', cm('MULTIPLY', cm('SUBTRACT', u, 0.5), 1.0), 2.0), cm('POWER', cm('MULTIPLY', cm('SUBTRACT', v, 0.5), 0.75), 2.0))
    vig = cm('SUBTRACT', 1.0, cm('MULTIPLY', cm('POWER', r2, 1.3), 1.15), clamp=True)
    mp = N_.new("ShaderNodeMapRange"); mp.inputs["From Min"].default_value = 0.0; mp.inputs["To Min"].default_value = 0.70
    L_.new(vig, mp.inputs["Value"])
    mxn = N_.new("ShaderNodeMix"); mxn.data_type = "RGBA"; mxn.blend_type = "MULTIPLY"; mxn.inputs["Factor"].default_value = 1.0
    L_.new(cb.outputs[0], mxn.inputs[6]); L_.new(mp.outputs[0], mxn.inputs[7])
    go = N_.new("NodeGroupOutput"); L_.new(mxn.outputs[2], go.inputs[0])
    sc.compositing_node_group = ng; sc.render.use_compositing = True
except Exception as ex:
    print("compositor setup FAILED:", ex); raise

_last = {"k": None, "t": time.time()}
def _stats(st):                 # log render phases (path tracing / denoising / compositing) with timestamps
    k = st.split("|")[-1].strip().split(" ")[0] if "|" in st else st[:20]
    if k != _last["k"]:
        print("  [%.1f s] %s" % (time.time() - _last["t"], st.strip()[-90:]), flush=True); _last["k"] = k
bpy.app.handlers.render_stats.append(_stats)
print("scene built in %.1f s" % (time.time() - t_build), flush=True)
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    if SHAFT_T is not None: SHAFT_T.outputs[0].default_value = (f - 1) / 300.0
    sc.render.filepath = os.path.join(os.path.abspath(A.out), "frame_%04d.png" % f)
    t0 = time.time(); _last["t"] = t0; bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
