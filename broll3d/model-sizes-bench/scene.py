"""model-sizes-bench: three compute units of graded size on a lab workbench, smallest wakes first.

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Built from nothing, in metres at real scale. On a steel workbench covered with a worn grey-blue ESD mat stand,
left to right: a palm-sized fanless edge box (130 x 110 x 36 mm, finned anodised aluminium), a 2U rack server
(440 mm wide, sixteen 2.5" drive trays) and a 6U multi-GPU chassis (fan wall behind a perforated grille, eight
GPU sleds, NVMe bays). Patch cables link them. Status lights idle in dim cyan and warm to gold one unit after
the other: the edge box first, then the server, then the big chassis (whose sleds come up in a cascade), then
they cool back down in reverse, so frame 301 == frame 1. Camera: 50 mm, f/2.2, slow lateral slide on a cosine
(period 300 frames = 10 s @ 30 fps) with a gentle rack focus to whichever unit is waking. Haze comes from the
mist pass in the compositor (no volumes). A warm overhead spot makes the light pool on the bench.
"""
import argparse
import math
import os
import sys
import time

import numpy as np

import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PERIOD = 300

# ------------------------------------------------------------------------------------------------- camera
SLIDE_A = 0.08           # slider half travel (m)
AIM = (0.03, 0.0, 0.125)  # aim point at the slider centre
CAM_DIST = 1.80
CAM_EL = math.radians(3.2)
CAM_YAW = math.radians(-6.0)  # slight look to the right (camera sits a little left of centre)
LENS = 38.0
FSTOP = 1.8

# unit placements: (x centre, y of front face, yaw deg)
UNITS = {
    "S": (-0.455, -0.115, 4.0),
    "M": (-0.085, -0.060, -1.2),
    "L": (0.415, -0.030, 1.0),
}


def parse_args():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=1)
    p.add_argument("--res", default="1920x1080")
    p.add_argument("--samples", type=int, default=16)
    p.add_argument("--preview", action="store_true")
    return p.parse_args(argv)


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


CYAN = srgb("#22D3EE")
AZURE = srgb("#3B82F6")
AMBER = srgb("#F59E0B")
GOLD = srgb("#D9B13B")
WARM = (1.0, 0.86, 0.70)


# --------------------------------------------------------------------------------------------- timing (loop)
def phase(f):
    return ((f - 1) % PERIOD) / PERIOD


def ss(a, b, x):
    t = min(max((x - a) / (b - a), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def warm(t, on0, on1, off0, off1):
    return ss(on0, on1, t) * (1.0 - ss(off0, off1, t))


# warm windows per unit (phase 0..1); all start and end at 0 so the loop is seamless
WIN = {
    "S": (0.03, 0.11, 0.86, 0.95),
    "M": (0.17, 0.27, 0.80, 0.90),
    "L": (0.30, 0.44, 0.72, 0.84),
}


def cam_x(f):
    return AIM[0] - SLIDE_A * math.cos(2 * math.pi * (f - 1) / PERIOD)


# ------------------------------------------------------------------------------------------------ node helper
class NB:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.n("ShaderNodeOutputMaterial")

    def n(self, t, **kw):
        node = self.nt.nodes.new(t)
        for k, v in kw.items():
            if k.startswith("i_"):
                node.inputs[k[2:].replace("_", " ")].default_value = v
            else:
                setattr(node, k, v)
        return node

    def l(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, c=None, clamp=False):
        m = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for idx, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[idx].default_value = v
            else:
                self.l(v, m.inputs[idx])
        return m.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        m = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for sock, v in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, tuple):
                sock.default_value = (*v[:3], 1.0)
            else:
                self.l(v, sock)
        return m.outputs[2]

    def smooth(self, x, a, b):
        mr = self.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        mr.inputs[1].default_value = a
        mr.inputs[2].default_value = b
        self.l(x, mr.inputs[0])
        return mr.outputs[0]

    def noise(self, vec, scale, detail=2.0, rough=0.55):
        nz = self.n("ShaderNodeTexNoise", i_Scale=scale, i_Detail=detail, i_Roughness=rough)
        self.l(vec, nz.inputs["Vector"])
        return nz.outputs["Fac"]


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def principled(nb, **kw):
    p = nb.n("ShaderNodeBsdfPrincipled")
    for k, v in kw.items():
        p.inputs[k.replace("_", " ")].default_value = v
    nb.l(p.outputs[0], nb.out.inputs["Surface"])
    return p


def hex_holes(nb, u, v, pitch, r, soft=0.12):
    """1 inside the holes of a hex-pattern perforated plate (u, v: plane coordinates in metres)."""
    b = pitch * math.sqrt(3.0) / 2.0

    def dist(ou, ov):
        du = nb.math("MULTIPLY", nb.math("SUBTRACT", nb.math("FRACT", nb.math("ADD", nb.math("DIVIDE", u, pitch), 0.5 + ou)), 0.5), pitch)
        dv = nb.math("MULTIPLY", nb.math("SUBTRACT", nb.math("FRACT", nb.math("ADD", nb.math("DIVIDE", v, 2 * b), 0.5 + ov)), 0.5), 2 * b)
        return nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", du, du), nb.math("MULTIPLY", dv, dv)))

    d = nb.math("MINIMUM", dist(0.0, 0.0), dist(0.5, 0.5))
    return nb.math("SUBTRACT", 1.0, nb.smooth(d, r * (1 - soft), r * (1 + soft)))


# --------------------------------------------------------------------------------------------------- materials
def obj_coords(nb):
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    return tc, sep


def mat_powder(name, color, rough=0.42, scuff=0.10, orange=0.6):
    """Powder-coated steel: orange-peel texture, handling smudges (glossier), fine scuffs (lighter), dust."""
    m = new_mat(name)
    nb = NB(m)
    tc, sep = obj_coords(nb)
    p = principled(nb, Base_Color=(*color, 1), Roughness=rough, Metallic=0.0, Coat_Weight=0.0)
    peel = nb.noise(tc.outputs["Object"], 900.0, 2.0)
    smudge = nb.smooth(nb.noise(tc.outputs["Object"], 14.0, 4.0, 0.6), 0.52, 0.70)
    scr = nb.n("ShaderNodeTexWave", wave_type="BANDS", i_Scale=9.0, i_Distortion=14.0, i_Detail=3.0)
    nb.l(tc.outputs["Object"], scr.inputs["Vector"])
    sk = nb.math("MULTIPLY", nb.math("GREATER_THAN", scr.outputs["Fac"], 0.993),
                 nb.math("GREATER_THAN", nb.noise(tc.outputs["Object"], 6.0), 0.55))
    vor = nb.n("ShaderNodeTexVoronoi", i_Scale=420.0)
    nb.l(tc.outputs["Object"], vor.inputs["Vector"])
    dust = nb.math("MULTIPLY", nb.math("LESS_THAN", vor.outputs["Distance"], 0.06),
                   nb.math("GREATER_THAN", nb.noise(tc.outputs["Object"], 30.0), 0.55))
    col = nb.mix(nb.math("MULTIPLY", sk, scuff * 4), color, tuple(min(1, c * 3.0 + 0.04) for c in color))
    col = nb.mix(dust, col, (0.20, 0.20, 0.21))
    nb.l(col, p.inputs["Base Color"])
    r = nb.math("SUBTRACT", nb.math("MULTIPLY_ADD", peel, 0.10, rough - 0.05), nb.math("MULTIPLY", smudge, 0.16))
    r = nb.math("ADD", r, nb.math("MULTIPLY", dust, 0.4))
    nb.l(r, p.inputs["Roughness"])
    bump = nb.n("ShaderNodeBump", i_Strength=0.25 * orange, i_Distance=0.0001)
    nb.l(peel, bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])
    return m


def mat_anodised(name, color=(0.055, 0.057, 0.065), rough=0.30):
    """Bead-blasted anodised aluminium (edge box): fine grain, slight sheen variation, a few bright nicks."""
    m = new_mat(name)
    nb = NB(m)
    tc, sep = obj_coords(nb)
    p = principled(nb, Base_Color=(*color, 1), Roughness=rough, Metallic=1.0, Anisotropic=0.2)
    grain = nb.noise(tc.outputs["Object"], 2600.0, 2.0)
    smudge = nb.smooth(nb.noise(tc.outputs["Object"], 25.0, 4.0, 0.6), 0.5, 0.72)
    vor = nb.n("ShaderNodeTexVoronoi", i_Scale=260.0)
    nb.l(tc.outputs["Object"], vor.inputs["Vector"])
    nick = nb.math("MULTIPLY", nb.math("LESS_THAN", vor.outputs["Distance"], 0.035),
                   nb.math("GREATER_THAN", nb.noise(tc.outputs["Object"], 18.0), 0.6))
    col = nb.mix(nick, color, (0.55, 0.56, 0.58))
    col = nb.mix(nb.math("MULTIPLY", smudge, 0.5), col, tuple(c * 1.25 for c in color))
    nb.l(col, p.inputs["Base Color"])
    nb.l(nb.math("SUBTRACT", nb.math("MULTIPLY_ADD", grain, 0.12, rough - 0.04), nb.math("MULTIPLY", smudge, 0.10)),
         p.inputs["Roughness"])
    bump = nb.n("ShaderNodeBump", i_Strength=0.15, i_Distance=0.00005)
    nb.l(grain, bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])
    return m


def mat_perf(name, base=(0.36, 0.37, 0.39), pitch=0.0032, r=0.00125, transparent=False, axis="XZ"):
    """Zinc-plated perforated steel, hex hole pattern. Holes are dark (or see-through for the fan grille)."""
    m = new_mat(name)
    nb = NB(m)
    tc, sep = obj_coords(nb)
    u = sep.outputs[0] if axis[0] == "X" else sep.outputs[1]
    v = sep.outputs[2] if axis[1] == "Z" else sep.outputs[1]
    hole = hex_holes(nb, u, v, pitch, r)
    spangle = nb.n("ShaderNodeTexVoronoi", i_Scale=90.0)
    nb.l(tc.outputs["Object"], spangle.inputs["Vector"])
    smudge = nb.smooth(nb.noise(tc.outputs["Object"], 18.0, 4.0, 0.6), 0.5, 0.72)
    dirt = nb.smooth(nb.noise(tc.outputs["Object"], 60.0, 3.0, 0.6), 0.45, 0.75)
    col = nb.mix(nb.math("MULTIPLY", spangle.outputs["Distance"], 0.35), base, tuple(c * 0.8 for c in base))
    col = nb.mix(nb.math("MULTIPLY", dirt, 0.55), col, (0.10, 0.10, 0.11))
    p = nb.n("ShaderNodeBsdfPrincipled")
    p.inputs["Metallic"].default_value = 0.85
    nb.l(col, p.inputs["Base Color"])
    nb.l(nb.math("ADD", nb.math("MULTIPLY_ADD", spangle.outputs["Distance"], 0.12, 0.30),
                 nb.math("MULTIPLY", dirt, 0.15)), p.inputs["Roughness"])
    if transparent:
        tr = nb.n("ShaderNodeBsdfTransparent")
        mx = nb.n("ShaderNodeMixShader")
        nb.l(hole, mx.inputs[0])
        nb.l(p.outputs[0], mx.inputs[1])
        nb.l(tr.outputs[0], mx.inputs[2])
        nb.l(mx.outputs[0], nb.out.inputs["Surface"])
    else:
        dark = nb.n("ShaderNodeBsdfDiffuse")
        dark.inputs[0].default_value = (0.004, 0.004, 0.005, 1)
        mx = nb.n("ShaderNodeMixShader")
        nb.l(hole, mx.inputs[0])
        nb.l(p.outputs[0], mx.inputs[1])
        nb.l(dark.outputs[0], mx.inputs[2])
        nb.l(mx.outputs[0], nb.out.inputs["Surface"])
    return m


def mat_esd_mat():
    """Grey-blue dissipative bench mat: matte mottled vinyl, glossier wipe marks, scuffs, dust, two old cuts."""
    m = new_mat("esd_mat")
    nb = NB(m)
    tc, sep = obj_coords(nb)
    base = (0.015, 0.016, 0.019)
    mott = nb.noise(tc.outputs["Object"], 40.0, 4.0, 0.6)
    fine = nb.noise(tc.outputs["Object"], 900.0, 2.0)
    wipe = nb.smooth(nb.noise(tc.outputs["Object"], 3.0, 3.0, 0.6), 0.50, 0.66)
    sc = nb.n("ShaderNodeTexWave", wave_type="BANDS", i_Scale=5.0, i_Distortion=22.0, i_Detail=4.0)
    nb.l(tc.outputs["Object"], sc.inputs["Vector"])
    scuff = nb.math("MULTIPLY", nb.math("GREATER_THAN", sc.outputs["Fac"], 0.996),
                    nb.math("GREATER_THAN", nb.noise(tc.outputs["Object"], 4.0), 0.52))
    vor = nb.n("ShaderNodeTexVoronoi", i_Scale=300.0)
    nb.l(tc.outputs["Object"], vor.inputs["Vector"])
    dust = nb.math("MULTIPLY", nb.math("LESS_THAN", vor.outputs["Distance"], 0.05),
                   nb.math("GREATER_THAN", nb.noise(tc.outputs["Object"], 12.0), 0.5))
    col = nb.mix(nb.math("MULTIPLY_ADD", mott, 0.7, -0.2), base, (0.022, 0.023, 0.027))
    col = nb.mix(nb.math("MULTIPLY", wipe, 0.4), col, (0.012, 0.015, 0.020))
    col = nb.mix(nb.math("MULTIPLY", scuff, 0.5), col, (0.035, 0.037, 0.040))
    col = nb.mix(nb.math("MULTIPLY", dust, 0.35), col, (0.08, 0.08, 0.08))
    p = principled(nb, Roughness=0.85)
    p.inputs["Specular IOR Level"].default_value = 0.22
    nb.l(col, p.inputs["Base Color"])
    r = nb.math("SUBTRACT", nb.math("MULTIPLY_ADD", fine, 0.08, 0.84), nb.math("MULTIPLY", wipe, 0.08))
    r = nb.math("ADD", r, nb.math("MULTIPLY", dust, 0.3))
    nb.l(r, p.inputs["Roughness"])
    bump = nb.n("ShaderNodeBump", i_Strength=0.3, i_Distance=0.0003)
    nb.l(nb.math("ADD", fine, nb.math("MULTIPLY", mott, 0.5)), bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])
    return m


def mat_block_wall():
    """Painted concrete-block wall: 400 x 200 mm blocks, recessed grout, uneven paint, damp-dark patches."""
    m = new_mat("block_wall")
    nb = NB(m)
    tc, sep = obj_coords(nb)
    x, z = sep.outputs[0], sep.outputs[2]
    row = nb.math("FLOOR", nb.math("DIVIDE", z, 0.2))
    xo = nb.math("ADD", x, nb.math("MULTIPLY", nb.math("MODULO", row, 2.0), 0.2))
    fx = nb.math("MULTIPLY", nb.math("ABSOLUTE", nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", xo, 0.4)), 0.5)), 0.4)
    fz = nb.math("MULTIPLY", nb.math("ABSOLUTE", nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", z, 0.2)), 0.5)), 0.2)
    gx = nb.smooth(fx, 0.193, 0.197)
    gz = nb.smooth(fz, 0.093, 0.097)
    grout = nb.math("MAXIMUM", gx, gz)
    pore = nb.noise(tc.outputs["Object"], 160.0, 3.0, 0.7)
    patch = nb.noise(tc.outputs["Object"], 1.6, 3.0, 0.6)
    base = (0.050, 0.052, 0.060)
    col = nb.mix(nb.math("MULTIPLY_ADD", patch, 0.9, -0.3), base, (0.032, 0.034, 0.042))
    col = nb.mix(nb.math("MULTIPLY", grout, 0.6), col, (0.026, 0.027, 0.032))
    p = principled(nb, Roughness=0.85)
    nb.l(col, p.inputs["Base Color"])
    bump = nb.n("ShaderNodeBump", i_Strength=0.6, i_Distance=0.004)
    nb.l(nb.math("SUBTRACT", nb.math("MULTIPLY", pore, 0.25), grout), bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])
    return m


def mat_led(name, strength=14.0, idle=(0.25, 0.80, 0.95)):
    """LED lens. Object colour drives it: R = warm (0 idle cyan .. 1 gold), G = brightness."""
    m = new_mat(name)
    nb = NB(m)
    oi = nb.n("ShaderNodeObjectInfo")
    sp = nb.n("ShaderNodeSeparateColor")
    nb.l(oi.outputs["Color"], sp.inputs[0])
    col = nb.mix(sp.outputs[0], idle, (1.0, 0.50, 0.09))
    p = principled(nb, Base_Color=(0.02, 0.02, 0.02, 1), Roughness=0.15, Coat_Weight=0.0)
    nb.l(col, p.inputs["Emission Color"])
    nb.l(nb.math("MULTIPLY", sp.outputs[1], strength), p.inputs["Emission Strength"])
    try:
        m.cycles.emission_sampling = "NONE"
    except Exception:
        pass
    return m


def mat_simple(name, color, rough, metallic=0.0, coat=0.0, aniso=0.0, smudge=0.0, bumpscale=0.0):
    m = new_mat(name)
    nb = NB(m)
    p = principled(nb, Base_Color=(*color, 1), Roughness=rough, Metallic=metallic, Coat_Weight=coat,
                   Anisotropic=aniso)
    tc = nb.n("ShaderNodeTexCoord")
    if smudge > 0:
        sm = nb.smooth(nb.noise(tc.outputs["Object"], 40.0, 4.0, 0.6), 0.5, 0.72)
        nb.l(nb.math("MULTIPLY_ADD", sm, smudge, rough), p.inputs["Roughness"])
    if bumpscale > 0:
        b = nb.n("ShaderNodeBump", i_Strength=0.3, i_Distance=0.00005)
        nb.l(nb.noise(tc.outputs["Object"], bumpscale, 2.0), b.inputs["Height"])
        nb.l(b.outputs[0], p.inputs["Normal"])
    return m


def mat_emit(name, color, strength):
    m = new_mat(name)
    nb = NB(m)
    em = nb.n("ShaderNodeEmission")
    em.inputs[0].default_value = (*color, 1)
    em.inputs[1].default_value = strength
    nb.l(em.outputs[0], nb.out.inputs["Surface"])
    try:
        m.cycles.emission_sampling = "NONE"
    except Exception:
        pass
    return m


# ---------------------------------------------------------------------------------------------------- geometry
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def boxes_object(name, boxes, mat, bevel=0.0004, segs=2, smooth=True, parent=None, mats=None, front_mat=None):
    """Boxes (centre, size, [rz]) merged into one mesh. front_mat: material index 1 on faces facing -Y."""
    bm = bmesh.new()
    for b in boxes:
        c, sz = b[0], b[1]
        rz = b[2] if len(b) > 2 else 0.0
        mat_ = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Diagonal((*sz, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat_)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    me.materials.append(mat)
    if front_mat is not None:
        me.materials.append(front_mat)
        for poly in me.polygons:
            if poly.normal.y < -0.5:
                poly.material_index = 1
    if bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = segs
        md.limit_method = "ANGLE"
        md.harden_normals = True
    if smooth:
        for poly in me.polygons:
            poly.use_smooth = True
    if parent is not None:
        ob.parent = parent
    return ob


def cyl_object(name, items, mat, segs=20, parent=None, axis="Y", bevel=0.0):
    """Cylinders (centre, radius, length) along an axis, merged into one mesh."""
    bm = bmesh.new()
    rot = {"Y": Matrix.Rotation(math.pi / 2, 4, "X"), "Z": Matrix.Identity(4),
           "X": Matrix.Rotation(math.pi / 2, 4, "Y")}[axis]
    for c, r, ln in items:
        M = Matrix.Translation(Vector(c)) @ rot @ Matrix.Diagonal((r, r, ln, 1.0))
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=1.0, radius2=1.0, depth=1.0, matrix=M)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = True
    if bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = 2
        md.limit_method = "ANGLE"
        md.harden_normals = True
    if parent is not None:
        ob.parent = parent
    return ob


def catmull(pts, n=12):
    P = [Vector(p) for p in pts]
    P = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-2])
    return out


def cable(name, pts, r, mat, parent=None):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 3
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    P = catmull(pts)
    sp.points.add(len(P) - 1)
    for i, p in enumerate(P):
        sp.points[i].co = (p.x, p.y, p.z, 1.0)
    ob = link(bpy.data.objects.new(name, cu))
    cu.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def group(key):
    x, y, yaw = UNITS[key]
    e = link(bpy.data.objects.new("unit_" + key, None))
    e.location = (x, y, 0.0)
    e.rotation_euler = (0, 0, math.radians(yaw))
    return e


def world_of(parent, local):
    return parent.matrix_world @ Vector(local)


def fan_object(name, centre, radius, mat, parent, nblades=7):
    """Axial fan rotor (hub + swept blades) facing -Y; spun by a driver (whole turns per loop)."""
    bm = bmesh.new()
    hub_r = radius * 0.36
    bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=hub_r, radius2=hub_r, depth=0.012,
                          matrix=Matrix.Rotation(math.pi / 2, 4, "X"))
    for k in range(nblades):
        a = 2 * math.pi * k / nblades
        # blade: thin slab from hub to tip, pitched 30 deg and swept
        M = (Matrix.Rotation(a, 4, "Y") @ Matrix.Translation(Vector((0.0, 0.0, (hub_r + radius) / 2))) @
             Matrix.Rotation(math.radians(30), 4, "Z") @ Matrix.Rotation(math.radians(12), 4, "Y") @
             Matrix.Diagonal((radius * 0.55, 0.0012, radius - hub_r, 1.0)))
        bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = True
    md = ob.modifiers.new("bevel", "BEVEL")
    md.width = 0.0006
    md.segments = 2
    ob.parent = parent
    ob.location = centre
    return ob


def frame_driver(owner, path, expr, index=-1):
    fc = owner.driver_add(path, index) if index >= 0 else owner.driver_add(path)
    fc.driver.type = "SCRIPTED"
    fc.driver.expression = expr
    return fc


def handle(name, x, z0, z1, proud, mat, parent, r=0.0035):
    """Rack-ear pull handle: a bent bar standing proud of the front."""
    pts = [(x, 0.0, z0), (x, -proud * 0.85, z0 + 0.004), (x, -proud, (z0 + z1) / 2),
           (x, -proud * 0.85, z1 - 0.004), (x, 0.0, z1)]
    return cable(name, pts, r, mat, parent)


# ---------------------------------------------------------------------------------------------------- the units
LEDS = []      # (object, unit key, delay within the unit's window 0..1, idle level, warm level)
FANS = []


def led_boxes(name, centres, size, M, parent, unit, delay, lvl_idle=0.18, lvl_warm=1.0):
    ob = boxes_object(name, [(c, size) for c in centres], M["led"], bevel=0.0003, segs=1, parent=parent)
    LEDS.append((ob, unit, delay, lvl_idle, lvl_warm))
    return ob


def port_rj45(prefix, x, z, M, parent, unit, boxes_dark, boxes_metal):
    w, h = 0.0158, 0.0135
    boxes_dark.append(((x, -0.0002, z), (w - 0.002, 0.004, h - 0.002)))
    t = 0.0009
    boxes_metal += [((x, -0.0006, z + h / 2 - t / 2), (w, 0.0012, t)),
                    ((x, -0.0006, z - h / 2 + t / 2), (w, 0.0012, t)),
                    ((x - w / 2 + t / 2, -0.0006, z), (t, 0.0012, h)),
                    ((x + w / 2 - t / 2, -0.0006, z), (t, 0.0012, h))]


def build_small(M):
    """Fanless edge box, 130 x 110 x 36 mm, finned top."""
    g = group("S")
    W, D, H = 0.130, 0.110, 0.030
    boxes_object("S_body", [((0, D / 2, H / 2 + 0.003), (W, D, H))], M["anod"], bevel=0.0025, segs=3, parent=g)
    # rubber feet
    cyl_object("S_feet", [((sx * W * 0.38, D / 2 + sy * D * 0.38, 0.0015), 0.006, 0.003)
                          for sx in (-1, 1) for sy in (-1, 1)], M["rubber"], axis="Z", parent=g)
    # heatsink fins on top (slightly uneven, machined)
    nf = 17
    fins = []
    for i in range(nf):
        x = -W * 0.44 + i * (W * 0.88) / (nf - 1)
        fins.append(((x, D / 2 + 0.001, H + 0.003 + 0.0055), (0.0016, D * 0.93, 0.011)))
    boxes_object("S_fins", fins, M["anod"], bevel=0.0005, segs=2, parent=g)
    # front panel: two RJ45, two USB-A, power button, status LEDs
    dark, metal = [], []
    for i, x in enumerate((-0.036, -0.016)):
        port_rj45("S", x, 0.0165, M, g, "S", dark, metal)
    for x in (0.010, 0.026):
        dark.append(((x, -0.0002, 0.0165), (0.0125, 0.004, 0.0052)))
        metal += [((x, -0.0006, 0.0165 + 0.0029), (0.0135, 0.0012, 0.0007)),
                  ((x, -0.0006, 0.0165 - 0.0029), (0.0135, 0.0012, 0.0007))]
    boxes_object("S_ports_dark", dark, M["black"], bevel=0.0, parent=g)
    boxes_object("S_ports_metal", metal, M["tin"], bevel=0.0001, segs=1, parent=g)
    cyl_object("S_button", [((0.047, -0.0006, 0.0175), 0.0028, 0.0016)], M["chrome"], segs=24, parent=g)
    led_boxes("S_led", [(0.047, -0.0004, 0.0095), (0.054, -0.0004, 0.0095), (0.040, -0.0004, 0.0095)],
              (0.0030, 0.0012, 0.0022), M, g, "S", 0.0, 0.22, 1.5)
    # rear power lead and the antenna stub of the edge box
    # light-pipe strip along the lower front edge
    led_boxes("S_pipe", [(-0.006, -0.0003, 0.0052)], (0.100, 0.0010, 0.0016), M, g, "S", 0.05, 0.12, 1.0)
    return g


def build_mid(M):
    """2U rack server, 440 mm wide, 520 mm deep, sixteen 2.5-inch trays."""
    g = group("M")
    W, D, H = 0.432, 0.52, 0.0875
    boxes_object("M_body", [((0, D / 2, H / 2), (W, D, H))], M["chassis"], bevel=0.0012, segs=2, parent=g)
    # lid panel with seam and screws
    boxes_object("M_lid", [((0, 0.16 + (D - 0.16) / 2, H + 0.0006), (W - 0.004, D - 0.16, 0.0012))],
                 M["chassis"], bevel=0.0004, segs=1, parent=g)
    cyl_object("M_screws", [((x, 0.17, H + 0.0011), 0.0028, 0.0012) for x in (-0.18, 0.0, 0.18)], M["tin"],
               axis="Z", parent=g)
    # rack ears
    ears = [((sx * (W / 2 + 0.010), 0.0015, H / 2), (0.020, 0.003, H)) for sx in (-1, 1)]
    boxes_object("M_ears", ears, M["chassis"], bevel=0.0008, segs=2, parent=g)
    for sx in (-1, 1):
        handle(f"M_handle{sx}", sx * (W / 2 + 0.010), 0.016, H - 0.016, 0.018, M["handle"], g, r=0.0028)
    # front bezel frame around the drive cage
    bay_x0, bay_x1 = -0.170, 0.190
    n = 16
    bw = (bay_x1 - bay_x0) / n
    trays, latches, leds, pipes = [], [], [], []
    rng = np.random.default_rng(3)
    for i in range(n):
        x = bay_x0 + (i + 0.5) * bw
        seat = float(rng.uniform(-0.0004, 0.0009))  # trays never seat perfectly evenly
        trays.append(((x, -0.002 - seat, H / 2 - 0.004), (bw - 0.0016, 0.004, H - 0.022)))
        latches.append(((x + bw * 0.30, -0.0045 - seat, H / 2 - 0.006), (0.0040, 0.0016, H - 0.034)))
        leds.append((x - bw * 0.22, -0.0043 - seat, H - 0.0135))
        pipes.append((x - bw * 0.36, -0.0042 - seat, H / 2 - 0.006))
    boxes_object("M_trays", trays, M["chassis_dark"], bevel=0.0005, segs=1, parent=g, front_mat=M["perf_fine"])
    boxes_object("M_latches", latches, M["plastic"], bevel=0.0006, segs=2, parent=g)
    for k in range(4):
        led_boxes(f"M_led{k}", leds[k * 4:(k + 1) * 4], (0.0026, 0.0010, 0.0016), M, g, "M", 0.10 + 0.22 * k)
        led_boxes(f"M_pipe{k}", pipes[k * 4:(k + 1) * 4], (0.0013, 0.0010, 0.046), M, g, "M", 0.10 + 0.22 * k,
                  0.10, 0.75)
    # left control panel: power button, three status LEDs, a USB port; right: vent slot plate
    cyl_object("M_button", [((-0.200, -0.001, H * 0.66), 0.0036, 0.002)], M["chrome"], segs=24, parent=g)
    led_boxes("M_panel_led", [(-0.200, -0.0006, H * 0.44), (-0.200, -0.0006, H * 0.36), (-0.200, -0.0006, H * 0.28)],
              (0.0030, 0.0012, 0.0018), M, g, "M", 0.0, 0.25, 1.1)
    boxes_object("M_vent", [((0.204, -0.0005, H / 2), (0.020, 0.002, H - 0.02))], M["chassis_dark"],
                 bevel=0.0003, parent=g, front_mat=M["perf_fine"])
    dark, metal = [], []
    port_rj45("M", -0.200, 0.016, M, g, "M", dark, metal)
    boxes_object("M_ports_dark", dark, M["black"], bevel=0.0, parent=g)
    boxes_object("M_ports_metal", metal, M["tin"], bevel=0.0001, segs=1, parent=g)
    return g


def build_large(M):
    """6U multi-GPU chassis: fan wall behind a perforated grille, eight GPU sleds, eight NVMe bays."""
    g = group("L")
    W, D, H = 0.432, 0.78, 0.262
    boxes_object("L_body", [((0, D / 2, H / 2), (W, D, H))], M["chassis"], bevel=0.0015, segs=2, parent=g)
    boxes_object("L_lid", [((0, 0.25 + (D - 0.25) / 2, H + 0.0006), (W - 0.004, D - 0.25, 0.0012)),
                           ((0, 0.125, H + 0.0006), (W - 0.004, 0.246, 0.0012))],
                 M["chassis"], bevel=0.0004, segs=1, parent=g)
    cyl_object("L_screws", [((x, y, H + 0.0011), 0.0030, 0.0012) for x in (-0.19, -0.06, 0.06, 0.19)
                            for y in (0.03, 0.26)], M["tin"], axis="Z", parent=g)
    # side intake vents (perforated panels on both flanks)
    boxes_object("L_sidevent", [((sx * (W / 2 + 0.0004), 0.20, 0.135), (0.0012, 0.30, 0.17)) for sx in (-1, 1)],
                 M["perf_side"], bevel=0.0, smooth=False, parent=g)
    boxes_object("M_sideseam", [((sx * (W / 2 + 0.0003), 0.40, 0.131), (0.0008, 0.004, 0.25)) for sx in (-1, 1)],
                 M["black"], bevel=0.0, parent=g)
    # blank sticker (asset tag, no print) on the lid
    boxes_object("L_sticker", [((0.12, 0.10, H + 0.00125), (0.050, 0.022, 0.0002))], M["sticker"], bevel=0.0,
                 parent=g)
    ears = [((sx * (W / 2 + 0.010), 0.0015, H / 2), (0.020, 0.003, H)) for sx in (-1, 1)]
    boxes_object("L_ears", ears, M["chassis"], bevel=0.0008, segs=2, parent=g)
    for sx in (-1, 1):
        handle(f"L_handle_lo{sx}", sx * (W / 2 + 0.010), 0.025, 0.105, 0.026, M["handle"], g, r=0.0034)
        handle(f"L_handle_hi{sx}", sx * (W / 2 + 0.010), 0.150, 0.235, 0.026, M["handle"], g, r=0.0034)
    # fan wall: recessed cavity (dark), five 80 mm rotors, perforated see-through grille in front
    fz0, fz1 = 0.172, 0.255
    boxes_object("L_fan_frame", [((0, 0.006, (fz0 + fz1) / 2 - 0.002), (W - 0.010, 0.012, fz1 - fz0 + 0.004))],
                 M["chassis"], bevel=0.0006, parent=g, front_mat=M["black"])
    boxes_object("L_fan_back", [((0, 0.040, (fz0 + fz1) / 2), (W - 0.02, 0.004, fz1 - fz0))], M["black"],
                 bevel=0.0, parent=g)
    for k in range(5):
        x = -0.164 + k * 0.082
        f = fan_object(f"L_fan{k}", (x, 0.024, (fz0 + fz1) / 2), 0.037, M["fan"], g)
        FANS.append((f, k))
        cyl_object(f"L_fanring{k}", [((x, 0.030, (fz0 + fz1) / 2), 0.0405, 0.020)], M["black"], segs=32, parent=g)
    gr = boxes_object("L_grille", [((0, -0.0005, (fz0 + fz1) / 2 - 0.002), (W - 0.016, 0.0010, fz1 - fz0 - 0.004))],
                      M["perf_see"], bevel=0.0, smooth=False, parent=g)
    # GPU sleds
    sz0, sz1 = 0.044, 0.164
    n = 8
    sx0, sx1 = -0.200, 0.200
    sw = (sx1 - sx0) / n
    faces, pulls, rails = [], [], []
    rng = np.random.default_rng(11)
    for i in range(n):
        x = sx0 + (i + 0.5) * sw
        seat = float(rng.uniform(-0.0005, 0.0012))
        faces.append(((x, -0.0025 - seat, (sz0 + sz1) / 2), (sw - 0.0022, 0.005, sz1 - sz0)))
        pulls.append(((x, -0.0105 - seat, sz0 + 0.012), (sw * 0.66, 0.006, 0.0055)))
        rails.append(((x - sw * 0.30, -0.0070 - seat, sz0 + 0.0090), (0.0030, 0.004, 0.009)))
        rails.append(((x + sw * 0.30, -0.0070 - seat, sz0 + 0.0090), (0.0030, 0.004, 0.009)))
        led_boxes(f"L_sled_pipe{i}", [(x - sw * 0.33, -0.0054 - seat, (sz0 + sz1) / 2 + 0.010)],
                  (0.0024, 0.0010, 0.088), M, g, "L", 0.05 + 0.085 * i, 0.10, 1.0)
        led_boxes(f"L_sled_led{i}", [(x + sw * 0.30, -0.0054 - seat, sz1 - 0.010 - j * 0.0065) for j in range(3)],
                  (0.0034, 0.0010, 0.0022), M, g, "L", 0.05 + 0.085 * i, 0.16, 1.0)
    boxes_object("L_sleds", faces, M["chassis_dark"], bevel=0.0006, segs=1, parent=g, front_mat=M["perf_coarse"])
    boxes_object("L_pulls", pulls + rails, M["handle"], bevel=0.0012, segs=2, parent=g)
    # NVMe bays along the bottom
    bz0, bz1 = 0.007, 0.038
    nb_ = 8
    bays, bleds = [], []
    for i in range(nb_):
        x = sx0 + (i + 0.5) * sw
        bays.append(((x, -0.0018, (bz0 + bz1) / 2), (sw - 0.002, 0.0036, bz1 - bz0)))
        bleds.append((x - sw * 0.34, -0.0040, bz1 - 0.006))
    boxes_object("L_bays", bays, M["chassis_dark"], bevel=0.0004, segs=1, parent=g, front_mat=M["perf_fine"])
    led_boxes("L_bay_led", bleds, (0.0024, 0.0010, 0.0016), M, g, "L", 0.75, 0.18, 0.9)
    # ear controls
    cyl_object("L_button", [((-(W / 2 + 0.010), -0.001, 0.135), 0.0042, 0.002)], M["chrome"], segs=24, parent=g)
    led_boxes("L_ear_led", [(-(W / 2 + 0.010), -0.0006, 0.125), (-(W / 2 + 0.010), -0.0006, 0.118)],
              (0.0032, 0.0012, 0.0018), M, g, "L", 0.0, 0.25, 1.1)
    dark, metal = [], []
    port_rj45("L", -(W / 2 + 0.010), 0.140 - 0.090, M, g, "L", dark, metal)
    boxes_object("L_ports_dark", dark, M["black"], bevel=0.0, parent=g)
    boxes_object("L_ports_metal", metal, M["tin"], bevel=0.0001, segs=1, parent=g)
    return g


# ------------------------------------------------------------------------------------------------- the scene
def build_scene(preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    M = {
        "anod": mat_anodised("anod"),
        "chassis": mat_powder("chassis", (0.030, 0.032, 0.037), rough=0.40),
        "chassis_dark": mat_powder("chassis_dark", (0.018, 0.019, 0.022), rough=0.45),
        "perf_fine": mat_perf("perf_fine", pitch=0.0026, r=0.0010),
        "perf_coarse": mat_perf("perf_coarse", pitch=0.0042, r=0.00165),
        "perf_side": mat_perf("perf_side", base=(0.05, 0.052, 0.058), pitch=0.0050, r=0.0019, axis="YZ"),
        "perf_see": mat_perf("perf_see", pitch=0.0050, r=0.0021, transparent=True),
        "black": mat_simple("black", (0.006, 0.006, 0.007), 0.6),
        "rubber": mat_simple("rubber", (0.012, 0.012, 0.013), 0.75, bumpscale=600.0),
        "tin": mat_simple("tin", (0.62, 0.62, 0.60), 0.28, metallic=1.0),
        "chrome": mat_simple("chrome", (0.70, 0.70, 0.70), 0.18, metallic=1.0, smudge=0.1),
        "handle": mat_simple("handle", (0.55, 0.56, 0.58), 0.32, metallic=1.0, aniso=0.5, smudge=0.12),
        "plastic": mat_simple("plastic", (0.020, 0.021, 0.024), 0.38, smudge=0.1),
        "fan": mat_simple("fan", (0.010, 0.010, 0.011), 0.45),
        "sticker": mat_simple("sticker", (0.55, 0.55, 0.53), 0.45, smudge=0.15),
        "led": mat_led("led"),
        "patch": mat_simple("patch", (0.08, 0.17, 0.32), 0.48, bumpscale=900.0),
        "power": mat_simple("power", (0.010, 0.010, 0.011), 0.5, bumpscale=900.0),
        "plug": mat_simple("plug", (0.55, 0.58, 0.60), 0.15, coat=0.0),
        "steel": mat_powder("bench_steel", (0.045, 0.047, 0.052), rough=0.45, scuff=0.0),
        "wood": mat_simple("wood_core", (0.05, 0.04, 0.03), 0.7),
        "mat": mat_esd_mat(),
        "wall": mat_block_wall(),
        "floor": mat_simple("floor", (0.03, 0.03, 0.035), 0.6),
        "card": mat_simple("cardboard", (0.20, 0.13, 0.07), 0.8, bumpscale=200.0),
    }

    # ------------------------------------------------------------------ bench
    BX0, BX1, BY0, BY1 = -1.35, 1.45, -1.45, 0.95
    boxes_object("bench_top", [(((BX0 + BX1) / 2, (BY0 + BY1) / 2, -0.022), (BX1 - BX0, BY1 - BY0, 0.036))],
                 M["wood"], bevel=0.003, parent=None)
    boxes_object("esd_mat", [(((BX0 + BX1) / 2 - 0.05, (BY0 + BY1) / 2 + 0.005, -0.0015),
                              (BX1 - BX0 - 0.18, BY1 - BY0 - 0.05, 0.003))], M["mat"], bevel=0.0012, segs=3)
    boxes_object("bench_apron", [(((BX0 + BX1) / 2, BY0 + 0.025, -0.075), (BX1 - BX0 - 0.02, 0.05, 0.07))],
                 M["steel"], bevel=0.003, segs=2)
    boxes_object("floor", [((0, 0, -0.92), (12, 12, 0.02))], M["floor"], bevel=0.0)
    # back wall
    boxes_object("wall", [((0, 2.0, 0.6), (9.0, 0.2, 4.0))], M["wall"], bevel=0.0, smooth=False)

    # ------------------------------------------------------------------ units
    S = build_small(M)
    Mi = build_mid(M)
    L = build_large(M)
    bpy.context.view_layer.update()

    # patch cables: S port -> mid port, mid port -> large ear port, lying on the mat with slack
    def wp(g, p):
        return tuple(world_of(g, p))

    sp = wp(S, (-0.036, -0.012, 0.0165))
    mp_ = wp(Mi, (-0.200, -0.014, 0.016))
    lp = wp(L, (-(0.216 + 0.010), -0.016, 0.050))
    c1 = [sp, (sp[0] + 0.004, sp[1] - 0.040, 0.010), (sp[0] + 0.03, sp[1] - 0.085, 0.0038),
          (sp[0] + 0.16, sp[1] - 0.105, 0.0038), (mp_[0] - 0.06, mp_[1] - 0.120, 0.0038),
          (mp_[0] - 0.012, mp_[1] - 0.070, 0.0045), (mp_[0], mp_[1] - 0.030, mp_[2] - 0.004), mp_]
    cable("patch1", c1, 0.0030, M["patch"])
    c2 = [(mp_[0] + 0.008, mp_[1], mp_[2] - 0.003), (mp_[0] + 0.010, mp_[1] - 0.034, 0.008),
          (mp_[0] + 0.06, mp_[1] - 0.10, 0.0038), (mp_[0] + 0.25, mp_[1] - 0.16, 0.0038),
          (lp[0] - 0.08, lp[1] - 0.13, 0.0038), (lp[0] - 0.012, lp[1] - 0.06, 0.010),
          (lp[0], lp[1] - 0.028, lp[2] - 0.010), lp]
    cable("patch2", c2, 0.0030, M["patch"])
    # RJ45 plugs (clear body + boot) at the four ends
    plugs = []
    for p in (sp, mp_, (mp_[0] + 0.008, mp_[1], mp_[2] - 0.003), lp):
        plugs.append(((p[0], p[1] + 0.004, p[2]), (0.0118, 0.018, 0.0105)))
    boxes_object("plugs", plugs, M["plug"], bevel=0.0012, segs=2)
    boots = [((p[0], p[1] - 0.006, p[2] - 0.0005), (0.0105, 0.012, 0.0090)) for p in (sp, mp_, lp)]
    boxes_object("boots", boots, M["patch"], bevel=0.0025, segs=2)
    # power leads trailing off the back of each unit
    for key, g, (lx, ly, lz, dep) in (("S", S, (0.04, 0.110, 0.012, 0.0)), ("M", Mi, (0.15, 0.52, 0.04, 0.0)),
                                      ("L", L, (0.15, 0.78, 0.08, 0.0))):
        a = wp(g, (lx, ly, lz))
        pts = [a, (a[0] + 0.01, a[1] + 0.06, max(a[2] - 0.02, 0.006)), (a[0] + 0.05, a[1] + 0.15, 0.0055),
               (a[0] + 0.20, BY1 - 0.08, 0.0055), (a[0] + 0.40, BY1 + 0.05, -0.05)]
        cable("power_" + key, pts, 0.0048 if key != "S" else 0.0026, M["power"])
    # a loose coiled patch lead and a screwdriver: the bench is in use
    coil = []
    for k in range(60):
        a = 2 * math.pi * k / 20
        rr = 0.075 + 0.004 * math.sin(k * 1.7)
        coil.append((-0.86 + rr * math.cos(a) * 1.15, 0.42 + rr * math.sin(a), 0.0038 + 0.0055 * (k / 60)))
    cable("coil", coil, 0.0028, M["power"])

    # ------------------------------------------------------------------ background: shelving left, rack right
    shelf = []
    for z in (-0.35, 0.10, 0.55, 1.0):
        shelf.append(((-1.55, 1.55, z), (1.2, 0.45, 0.025)))
    for x in (-2.13, -0.97):
        for y in (1.34, 1.76):
            shelf.append(((x, y, 0.3), (0.03, 0.03, 2.4)))
    boxes_object("shelf", shelf, M["steel"], bevel=0.003)
    boxes_object("boxes", [((-1.85, 1.55, 0.25), (0.38, 0.32, 0.27)), ((-1.42, 1.58, 0.21), (0.30, 0.30, 0.20)),
                           ((-1.10, 1.52, 0.69), (0.26, 0.36, 0.25)), ((-1.75, 1.55, 0.70), (0.42, 0.30, 0.26))],
                 M["card"], bevel=0.004)
    rack = [((1.75, 1.55, 0.25), (0.62, 0.9, 2.3))]
    boxes_object("rack", rack, M["chassis"], bevel=0.004, front_mat=M["perf_coarse"])
    rack_leds = []
    rng = np.random.default_rng(5)
    for row in range(16):
        z = -0.35 + row * 0.095
        for k in range(int(rng.integers(2, 6))):
            rack_leds.append(((1.52 + rng.uniform(0, 0.45), 1.093, z + rng.uniform(-0.01, 0.01)), (0.006, 0.002, 0.004)))
    boxes_object("rack_leds_c", rack_leds[0::3], mat_emit("rack_led_c", CYAN, 30.0), bevel=0.0)
    boxes_object("rack_leds_a", rack_leds[1::3], mat_emit("rack_led_a", AZURE, 30.0), bevel=0.0)
    boxes_object("rack_leds_m", rack_leds[2::3], mat_emit("rack_led_m", AMBER, 18.0), bevel=0.0)

    # ------------------------------------------------------------------ lights
    def area(name, loc, rot, size, energy, color, spread=None, shape="RECTANGLE", sy=None):
        d = bpy.data.lights.new(name, "AREA")
        d.shape = shape
        d.size = size
        d.size_y = sy if sy else size
        d.energy = energy
        d.color = color
        if spread is not None:
            d.spread = math.radians(spread)
        ob = link(bpy.data.objects.new(name, d))
        ob.location = loc
        ob.rotation_euler = rot
        return ob

    def aim(ob, target):
        d = Vector(target) - ob.location
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    # warm overhead pool on the bench (soft spot, strong falloff to the edges)
    sd_ = bpy.data.lights.new("key_spot", "SPOT")
    sd_.energy = 300.0
    sd_.color = WARM
    sd_.spot_size = math.radians(38)
    sd_.spot_blend = 0.9
    sd_.shadow_soft_size = 0.22
    key = link(bpy.data.objects.new("key_spot", sd_))
    key.location = (0.05, 0.45, 1.75)
    aim(key, (0.0, 0.12, 0.0))
    # cyan rim from behind-left, grazing the lids and fins
    rim = area("rim_cyan", (-0.9, 1.2, 1.25), (0, 0, 0), 0.6, 22.0, CYAN, spread=40, sy=0.25)
    aim(rim, (-0.05, 0.2, 0.20))
    # azure kicker from behind-right
    kick = area("kick_azure", (1.3, 1.1, 0.70), (0, 0, 0), 0.5, 35.0, AZURE, spread=45, sy=0.25)
    aim(kick, (0.35, 0.2, 0.18))
    # low soft front fill so the faceplates read (very weak, cool)
    fill = area("fill", (0.0, -1.3, 0.9), (0, 0, 0), 1.2, 3.5, (0.72, 0.78, 1.0), spread=60, sy=0.5)
    aim(fill, (0.0, 0.0, 0.10))
    # wall wash: soft azure/indigo pool on the block wall behind the units
    ww = bpy.data.lights.new("wall_wash", "SPOT")
    ww.energy = 80.0
    ww.color = (0.40, 0.42, 1.0)
    ww.spot_size = math.radians(55)
    ww.spot_blend = 1.0
    ww.shadow_soft_size = 0.3
    wwo = link(bpy.data.objects.new("wall_wash", ww))
    wwo.location = (0.25, 1.2, 1.9)
    aim(wwo, (0.35, 1.9, 0.35))
    # per-unit spill from the status lights (gold when warm), scaled with the size of the unit
    SPILL = {}
    for key_, g, loc, pw in (("S", S, (0.0, -0.020, 0.012), 0.7), ("M", Mi, (0.0, -0.030, 0.06), 1.0),
                             ("L", L, (0.0, -0.040, 0.12), 2.6)):
        d = bpy.data.lights.new("spill_" + key_, "AREA")
        d.shape = "RECTANGLE"
        d.size = {"S": 0.10, "M": 0.36, "L": 0.38}[key_]
        d.size_y = {"S": 0.01, "M": 0.06, "L": 0.13}[key_]
        d.spread = math.radians(100)
        ob = link(bpy.data.objects.new("spill_" + key_, d))
        ob.location = world_of(g, loc)
        ob.rotation_euler = (math.radians(-58), 0, math.radians(UNITS[key_][2]))   # facing -Y
        ob.visible_camera = False
        ob.visible_glossy = False
        SPILL[key_] = (d, pw)

    # world: deep indigo ambient
    w = bpy.data.worlds.new("world")
    scn.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.0050, 0.0038, 0.0140, 1)
    bg.inputs[1].default_value = 1.0
    w.mist_settings.start = 2.2
    w.mist_settings.depth = 2.4
    w.mist_settings.falloff = "LINEAR"

    # ------------------------------------------------------------------ camera
    cam_d = bpy.data.cameras.new("cine50")
    cam_d.lens = LENS
    cam_d.sensor_width = 36.0
    cam_d.sensor_fit = "HORIZONTAL"
    cam_d.clip_start = 0.05
    cam_d.clip_end = 20.0
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = FSTOP
    cam_d.dof.aperture_blades = 7
    cam_d.dof.aperture_rotation = math.radians(12)
    cam = link(bpy.data.objects.new("camera", cam_d))
    scn.camera = cam
    fwd = Vector((math.sin(-CAM_YAW) * math.cos(CAM_EL), math.cos(CAM_YAW) * math.cos(CAM_EL), -math.sin(CAM_EL)))
    off = -CAM_DIST * fwd
    cam.location = (AIM[0] + off.x, AIM[1] + off.y, AIM[2] + off.z)
    cam.rotation_euler = (math.pi / 2 - CAM_EL, 0.0, CAM_YAW)
    frame_driver(cam, "location", f"{AIM[0] + off.x:.5f}-{SLIDE_A}*cos(2*pi*(frame-1)/{PERIOD})", 0)
    # fans: whole turns per loop
    for f, k in FANS:
        turns = 9 + (k % 2)
        frame_driver(f, "rotation_euler", f"-2*pi*{turns}*(frame-1)/{PERIOD} + {0.7 * k:.2f}", 1)
    return scn, dict(cam=cam, cam_d=cam_d, fwd=fwd, off=off, spill=SPILL, groups={"S": S, "M": Mi, "L": L})


def update_frame(scn, ctx, f):
    """Per-frame state that does not need motion blur: status lights, spill, rack focus."""
    t = phase(f)
    lvl = {}
    for ob, unit, delay, li, lw in LEDS:
        on0, on1, off0, off1 = WIN[unit]
        # the large chassis brings its sleds up in a cascade inside its window
        d = delay * (0.18 if unit == "L" else 0.10)
        wv = warm(t, on0 + d, on1 + d, off0 + d * 0.5, off1 + d * 0.5)
        ob.color = (wv, li + (lw - li) * wv, 0.0, 1.0)
    for key, (d, pw) in ctx["spill"].items():
        wv = warm(t, *WIN[key])
        d.color = tuple((1 - wv) * c0 + wv * c1 for c0, c1 in zip((0.35, 0.85, 1.0), (1.0, 0.58, 0.18)))
        d.energy = pw * (0.6 + 13.0 * wv)
    # rack focus: small unit at the loop start/end, then the mid, then the big chassis, and back
    wS = 1 - ss(0.14, 0.22, t) + ss(0.76, 0.86, t)
    wM = ss(0.14, 0.22, t) * (1 - ss(0.28, 0.36, t)) + ss(0.64, 0.72, t) * (1 - ss(0.76, 0.86, t))
    wL = ss(0.28, 0.36, t) * (1 - ss(0.64, 0.72, t))
    P = Vector((0, 0, 0))
    for key, wv in (("S", wS), ("M", wM), ("L", wL)):
        g = ctx["groups"][key]
        P += wv * world_of(g, (0.0, -0.005, {"S": 0.03, "M": 0.06, "L": 0.11}[key]))
    C = Vector((ctx["cam"].location.x, ctx["cam"].location.y, ctx["cam"].location.z))
    ctx["cam_d"].dof.focus_distance = (P - C).dot(ctx["fwd"])


def setup_render(scn, args):
    w, h = (int(x) for x in args.res.lower().split("x"))
    r = scn.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = w, h
    r.resolution_percentage = 100
    r.fps = 30
    scn.frame_start, scn.frame_end = 1, PERIOD
    r.use_persistent_data = True
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    c = scn.cycles
    c.device = "CPU"
    c.samples = args.samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.05
    c.adaptive_min_samples = 0
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    c.max_bounces = 4
    c.diffuse_bounces = 1
    c.glossy_bounces = 2
    c.transmission_bounces = 1
    c.transparent_max_bounces = 6
    c.volume_bounces = 0
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 3.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.use_animated_seed = False
    c.seed = 23
    c.use_light_tree = True
    try:
        c.use_auto_tile = False
    except Exception:
        pass
    c.texture_limit_render = "OFF"
    vs = scn.view_settings
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = 0.2
    scn.view_layers[0].use_pass_mist = True
    setup_compositor(scn)


def setup_compositor(scn):
    """Indigo haze from the mist pass, a whisper of lens dispersion, gentle cool shadows / warm highlights."""
    try:
        ng = bpy.data.node_groups.new("grade", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        N = ng.nodes.new
        L = ng.links.new
        rl = N("CompositorNodeRLayers")
        out = N("NodeGroupOutput")
        haze = N("ShaderNodeMix"); haze.data_type = "RGBA"; haze.blend_type = "SCREEN"
        mf = N("ShaderNodeMath"); mf.operation = "MULTIPLY"; mf.inputs[1].default_value = 0.55
        L(rl.outputs["Mist"], mf.inputs[0])
        L(mf.outputs[0], haze.inputs[0])
        L(rl.outputs["Image"], haze.inputs[6])
        haze.inputs[7].default_value = (0.030, 0.026, 0.085, 1)
        lens = N("CompositorNodeLensdist")
        lens.inputs["Distortion"].default_value = 0.0
        lens.inputs["Dispersion"].default_value = 0.008
        lens.inputs["Fit"].default_value = False
        L(haze.outputs[2], lens.inputs["Image"])
        cb = N("CompositorNodeColorBalance")
        cb.inputs["Factor"].default_value = 1.0
        cb.inputs[4].default_value = (0.985, 0.985, 1.03, 1)
        cb.inputs[6].default_value = (1.0, 1.0, 1.0, 1)
        cb.inputs[8].default_value = (1.03, 1.0, 0.97, 1)
        L(lens.outputs[0], cb.inputs["Image"])
        L(cb.outputs[0], out.inputs[0])
        scn.compositing_node_group = ng
        scn.render.use_compositing = True
    except Exception as e:
        print("compositor setup skipped:", e)


def vignette(path, strength=0.32):
    from PIL import Image
    im = np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255.0
    h, w = im.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx / (w - 1) - 0.5) / 0.62
    ny = (yy / (h - 1) - 0.5) / 0.55
    r2 = nx * nx + ny * ny
    v = 1.0 - strength * np.clip(r2, 0, 1.6) ** 1.4 / 1.6 ** 1.4
    lin = np.where(im <= 0.04045, im / 12.92, ((im + 0.055) / 1.055) ** 2.4) * v[..., None]
    out = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(np.maximum(lin, 0), 1 / 2.4) - 0.055)
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path)


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    scn, ctx = build_scene(args.preview)
    setup_render(scn, args)
    print(f"scene built in {time.time() - t0:.1f}s", flush=True)
    for f in range(args.start, args.end + 1):
        t0 = time.time()
        scn.frame_set(f)
        update_frame(scn, ctx, f)
        scn.render.filepath = os.path.join(os.path.abspath(args.out), f"frame_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        vignette(scn.render.filepath)
        print(f"frame {f} rendered in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
