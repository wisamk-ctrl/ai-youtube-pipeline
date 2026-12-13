"""benchmark-gauge-lab: a metrology lab. A CMM probe checks a row of identical machined parts on a granite table.

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Everything is built from nothing in metres at real scale. A 1.8 x 1.1 m black-grey granite surface plate (lapped,
with steel threaded inserts on a 100 mm grid) carries nine black-anodised fixtures, each holding the same machined
aluminium block (bore with counterbore, four counterbored bolt holes, a milled shoulder, chamfered edges, fly-cut
top). Every fixture has a small light-pipe status lamp: eight glow cool cyan under cool-white spot pools (passed),
the centre one glows amber under an amber spot (stopped). The CMM's ceramic Z ram comes down from above the frame
and its touch probe (articulating head, probe module, carbide stylus, ruby ball) re-measures the stopped part:
two touches on the top face, one on the front face, then home. Camera: 50 mm, f/2.5, at part height, sliding along
the row on a cosine (period 300 frames = 10 s @ 30 fps), so frame 301 == frame 1; focus held on the stopped part.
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

# camera
LENS = 50.0
FSTOP = 2.5
CAM_BASE = Vector((-0.74, -0.215, 0.115))
CAM_SLIDE = 0.065          # half travel along the row (m)
AIM = Vector((0.02, 0.0, 0.078))

# parts row
PITCH = 0.15
NPARTS = 9
STOP_INDEX = 4             # the centre one (x = 0)
PART_X, PART_Y, PART_Z = 0.080, 0.060, 0.032
FIX_X, FIX_Y, FIX_T = 0.120, 0.090, 0.012
BUTTON_H = 0.004
PART_Z0 = FIX_T + BUTTON_H                 # part bottom
ZTOP = PART_Z0 + PART_Z                    # part top face (0.048)
BALL_R = 0.002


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


def mixc(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


COOL = mixc((1.0, 1.0, 1.0), CYAN, 0.28)       # cool-white lab spots


# ----------------------------------------------------------------------------------------------- motion
def cam_pos(f):
    a = 2 * math.pi * f / PERIOD
    return CAM_BASE + Vector((-CAM_SLIDE * math.cos(a), 0.012 * math.sin(a), 0.004 * math.cos(a)))


def smoothstep(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


# probe tip (ball centre) waypoints relative to the stopped part centre (x, y) and its top face (z)
_HY = PART_Y / 2
WAYPOINTS = [
    (0, (0.000, -0.004, 0.050)),
    (16, (0.000, -0.004, 0.050)),
    (58, (-0.024, -0.016, 0.007)),
    (70, (-0.024, -0.016, BALL_R)),            # touch 1, top face
    (80, (-0.024, -0.016, BALL_R)),
    (92, (-0.024, -0.016, 0.008)),
    (116, (0.022, -0.016, 0.008)),
    (128, (0.022, -0.016, BALL_R)),            # touch 2, top face
    (138, (0.022, -0.016, BALL_R)),
    (150, (0.022, -0.016, 0.010)),
    (172, (0.008, -_HY - 0.012, 0.010)),
    (194, (0.008, -_HY - 0.012, -0.012)),
    (207, (0.008, -_HY - BALL_R, -0.012)),     # touch 3, front face
    (217, (0.008, -_HY - BALL_R, -0.012)),
    (229, (0.008, -_HY - 0.012, -0.012)),
    (252, (0.008, -_HY - 0.012, 0.014)),
    (286, (0.000, -0.004, 0.050)),
    (PERIOD, (0.000, -0.004, 0.050)),
]


def probe_tip(f):
    f = f % PERIOD
    for (f0, p0), (f1, p1) in zip(WAYPOINTS[:-1], WAYPOINTS[1:]):
        if f0 <= f <= f1:
            t = smoothstep((f - f0) / max(1e-6, (f1 - f0)))
            p = [p0[i] + (p1[i] - p0[i]) * t for i in range(3)]
            return Vector((p[0], p[1], ZTOP + p[2]))
    return Vector((0, -0.004, ZTOP + 0.050))


# ----------------------------------------------------------------------------------------------- node helpers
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


# ----------------------------------------------------------------------------------------------- materials
def mat_granite():
    """Black-grey granite surface plate: lapped (satin), crystal speckle at two scales, cloudy mottling,
    wipe marks and dust, M8 steel threaded inserts on a 100 mm grid."""
    m = new_mat("granite")
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    co = tc.outputs["Object"]
    v1 = nb.n("ShaderNodeTexVoronoi", i_Scale=330.0)
    nb.l(co, v1.inputs["Vector"])
    s1 = nb.n("ShaderNodeSeparateColor")
    nb.l(v1.outputs["Color"], s1.inputs[0])
    v2 = nb.n("ShaderNodeTexVoronoi", i_Scale=950.0)
    nb.l(co, v2.inputs["Vector"])
    s2 = nb.n("ShaderNodeSeparateColor")
    nb.l(v2.outputs["Color"], s2.inputs[0])
    mott = nb.n("ShaderNodeTexNoise", i_Scale=4.0, i_Detail=4.0, i_Roughness=0.6)
    nb.l(co, mott.inputs["Vector"])
    light = nb.math("GREATER_THAN", s1.outputs[0], 0.86)
    black = nb.math("LESS_THAN", s1.outputs[1], 0.30)
    fine = nb.math("GREATER_THAN", s2.outputs[2], 0.90)
    col = nb.mix(nb.math("MULTIPLY", mott.outputs["Fac"], 0.8), (0.030, 0.030, 0.033), (0.050, 0.049, 0.052))
    col = nb.mix(black, col, (0.010, 0.010, 0.011))
    col = nb.mix(nb.math("MULTIPLY", light, 0.85), col, (0.17, 0.165, 0.16))
    col = nb.mix(nb.math("MULTIPLY", fine, 0.6), col, (0.11, 0.11, 0.115))
    # threaded inserts, 100 mm grid
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(co, sep.inputs[0])
    pitch = 0.10
    fx = nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", nb.math("ADD", sep.outputs[0], 0.05), pitch)), 0.5)
    fy = nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", nb.math("ADD", sep.outputs[1], 0.05), pitch)), 0.5)
    d = nb.math("MULTIPLY", nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", fx, fx),
                                                     nb.math("MULTIPLY", fy, fy))), pitch)
    ring = nb.math("SUBTRACT", nb.smooth(d, 0.0038, 0.0042), nb.smooth(d, 0.0062, 0.0066))
    bore = nb.math("SUBTRACT", 1.0, nb.smooth(d, 0.0038, 0.0042))
    col = nb.mix(ring, col, (0.42, 0.42, 0.41))
    col = nb.mix(bore, col, (0.004, 0.004, 0.004))
    # wipe marks: long stretched noise
    wm = nb.n("ShaderNodeMapping")
    wm.inputs["Scale"].default_value = (1.0, 9.0, 1.0)
    wm.inputs["Rotation"].default_value = (0, 0, math.radians(28))
    nb.l(co, wm.inputs[0])
    wn = nb.n("ShaderNodeTexNoise", i_Scale=6.0, i_Detail=6.0, i_Roughness=0.65)
    nb.l(wm.outputs[0], wn.inputs["Vector"])
    wipe = nb.smooth(wn.outputs["Fac"], 0.50, 0.68)
    # dust
    dv = nb.n("ShaderNodeTexVoronoi", i_Scale=420.0)
    nb.l(co, dv.inputs["Vector"])
    dn = nb.n("ShaderNodeTexNoise", i_Scale=12.0, i_Detail=2.0)
    nb.l(co, dn.inputs["Vector"])
    dust = nb.math("MULTIPLY", nb.math("LESS_THAN", dv.outputs["Distance"], 0.06),
                   nb.math("GREATER_THAN", dn.outputs["Fac"], 0.55))
    col = nb.mix(nb.math("MULTIPLY", dust, 0.7), col, (0.30, 0.30, 0.31))
    p = principled(nb, Roughness=0.3, IOR=1.55)
    nb.l(col, p.inputs["Base Color"])
    r = nb.math("MULTIPLY_ADD", mott.outputs["Fac"], 0.10, 0.24)
    r = nb.math("ADD", r, nb.math("MULTIPLY", wipe, 0.14))
    r = nb.math("ADD", r, nb.math("MULTIPLY", dust, 0.5))
    r = nb.math("SUBTRACT", r, nb.math("MULTIPLY", ring, 0.05))
    r = nb.math("ADD", r, nb.math("MULTIPLY", bore, 0.5))
    nb.l(r, p.inputs["Roughness"])
    nb.l(nb.math("MULTIPLY", ring, 1.0), p.inputs["Metallic"])
    h = nb.math("ADD", nb.math("MULTIPLY", s2.outputs[0], 0.15), nb.math("MULTIPLY", bore, -1.0))
    bump = nb.n("ShaderNodeBump", i_Strength=0.6, i_Distance=0.0002)
    nb.l(h, bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])
    return m


def mat_granite_side():
    m = new_mat("granite_side")
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    v1 = nb.n("ShaderNodeTexVoronoi", i_Scale=330.0)
    nb.l(tc.outputs["Object"], v1.inputs["Vector"])
    s1 = nb.n("ShaderNodeSeparateColor")
    nb.l(v1.outputs["Color"], s1.inputs[0])
    col = nb.mix(nb.math("GREATER_THAN", s1.outputs[0], 0.86), (0.028, 0.028, 0.031), (0.12, 0.12, 0.12))
    p = principled(nb, Roughness=0.62, IOR=1.55)
    nb.l(col, p.inputs["Base Color"])
    return m


def mat_aluminium():
    """Machined 6061: fly-cut arcs on the top face, horizontal side-milling lines on the walls, anisotropic,
    per-part handling smudges (offset by Object Info random), slight edge brightness from real chamfers."""
    m = new_mat("aluminium_machined")
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    geo = nb.n("ShaderNodeNewGeometry")
    oi = nb.n("ShaderNodeObjectInfo")
    sepn = nb.n("ShaderNodeSeparateXYZ")
    nb.l(geo.outputs["Normal"], sepn.inputs[0])
    top = nb.smooth(nb.math("ABSOLUTE", sepn.outputs[2]), 0.6, 0.9)
    # fly-cut arcs around a centre 90 mm off the part
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.09, 0.05, 0.0)
    nb.l(tc.outputs["Object"], mp.inputs[0])
    rings = nb.n("ShaderNodeTexWave", wave_type="RINGS", i_Scale=520.0, i_Distortion=0.6, i_Detail=2.0)
    nb.l(mp.outputs[0], rings.inputs["Vector"])
    # side milling lines (horizontal)
    bands = nb.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", i_Scale=420.0,
                 i_Distortion=0.8, i_Detail=2.0)
    nb.l(tc.outputs["Object"], bands.inputs["Vector"])
    marks = nb.mix(top, bands.outputs["Fac"], rings.outputs["Fac"])
    sm_v = nb.n("ShaderNodeVectorMath", operation="ADD")
    nb.l(tc.outputs["Object"], sm_v.inputs[0])
    cmb = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("MULTIPLY", oi.outputs["Random"], 37.0), cmb.inputs[0])
    nb.l(nb.math("MULTIPLY", oi.outputs["Random"], 11.0), cmb.inputs[1])
    nb.l(cmb.outputs[0], sm_v.inputs[1])
    sm = nb.n("ShaderNodeTexNoise", i_Scale=55.0, i_Detail=6.0, i_Roughness=0.62)
    nb.l(sm_v.outputs[0], sm.inputs["Vector"])
    smr = nb.smooth(sm.outputs["Fac"], 0.52, 0.72)
    fine = nb.n("ShaderNodeTexNoise", i_Scale=2500.0, i_Detail=2.0)
    nb.l(tc.outputs["Object"], fine.inputs["Vector"])
    p = principled(nb, Metallic=1.0, Roughness=0.2, Anisotropic=0.55)
    col = nb.mix(smr, (0.86, 0.87, 0.88), (0.70, 0.70, 0.70))
    col = nb.mix(nb.math("MULTIPLY", marks, 0.25), col, (0.93, 0.93, 0.94))
    nb.l(col, p.inputs["Base Color"])
    r = nb.math("MULTIPLY_ADD", marks, 0.10, 0.15)
    r = nb.math("ADD", r, nb.math("MULTIPLY", smr, 0.14))
    r = nb.math("ADD", r, nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, top), 0.06))
    nb.l(r, p.inputs["Roughness"])
    tan = nb.n("ShaderNodeTangent", direction_type="RADIAL", axis="Z")
    nb.l(tan.outputs[0], p.inputs["Tangent"])
    b = nb.n("ShaderNodeBump", i_Strength=1.0, i_Distance=0.000006)
    nb.l(nb.math("ADD", marks, nb.math("MULTIPLY", fine.outputs["Fac"], 0.5)), b.inputs["Height"])
    nb.l(b.outputs[0], p.inputs["Normal"])
    return m


def mat_anodised():
    """Black hard-anodised fixture plate: satin, fine grain, smudges, lighter worn spots."""
    m = new_mat("anodised_black")
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    oi = nb.n("ShaderNodeObjectInfo")
    gm = nb.n("ShaderNodeMapping")
    gm.inputs["Scale"].default_value = (140.0, 1.0, 1.0)
    nb.l(tc.outputs["Object"], gm.inputs[0])
    grain = nb.n("ShaderNodeTexNoise", i_Scale=300.0, i_Detail=2.0)
    nb.l(gm.outputs[0], grain.inputs["Vector"])
    v = nb.n("ShaderNodeVectorMath", operation="ADD")
    nb.l(tc.outputs["Object"], v.inputs[0])
    nb.l(oi.outputs["Random"], v.inputs[1])
    sm = nb.n("ShaderNodeTexNoise", i_Scale=40.0, i_Detail=5.0, i_Roughness=0.6)
    nb.l(v.outputs[0], sm.inputs["Vector"])
    smr = nb.smooth(sm.outputs["Fac"], 0.5, 0.72)
    wear = nb.smooth(sm.outputs["Fac"], 0.74, 0.80)
    col = nb.mix(nb.math("MULTIPLY", grain.outputs["Fac"], 0.6), (0.010, 0.010, 0.012), (0.018, 0.018, 0.021))
    col = nb.mix(nb.math("MULTIPLY", wear, 0.6), col, (0.06, 0.06, 0.065))
    p = principled(nb, Roughness=0.42, IOR=1.5)
    nb.l(col, p.inputs["Base Color"])
    r = nb.math("MULTIPLY_ADD", grain.outputs["Fac"], 0.12, 0.34)
    r = nb.math("SUBTRACT", r, nb.math("MULTIPLY", smr, 0.12))
    nb.l(r, p.inputs["Roughness"])
    return m


def mat_simple(name, color, rough, metallic=0.0, coat=0.0, noise_bump=0.0, smudges=0.0, scale=1.0, aniso=0.0):
    m = new_mat(name)
    nb = NB(m)
    p = principled(nb, Base_Color=(*color, 1), Roughness=rough, Metallic=metallic, Coat_Weight=coat,
                   Anisotropic=aniso)
    tc = nb.n("ShaderNodeTexCoord")
    rough_s = None
    if noise_bump > 0:
        nz = nb.n("ShaderNodeTexNoise", i_Scale=1500.0 * scale, i_Detail=3.0)
        nb.l(tc.outputs["Object"], nz.inputs["Vector"])
        b = nb.n("ShaderNodeBump", i_Strength=1.0, i_Distance=0.00001)
        nb.l(nb.math("MULTIPLY", nz.outputs["Fac"], noise_bump), b.inputs["Height"])
        nb.l(b.outputs[0], p.inputs["Normal"])
        rough_s = nb.math("MULTIPLY_ADD", nz.outputs["Fac"], rough * 0.4, rough * 0.8)
    if smudges > 0:
        sm = nb.n("ShaderNodeTexNoise", i_Scale=45.0 * scale, i_Detail=5.0, i_Roughness=0.62)
        nb.l(tc.outputs["Object"], sm.inputs["Vector"])
        smr = nb.smooth(sm.outputs["Fac"], 0.52, 0.72)
        base_r = rough_s if rough_s is not None else nb.math("ADD", 0.0, rough)
        rough_s = nb.math("ADD", base_r, nb.math("MULTIPLY", smr, smudges))
    if aniso > 0:
        tan = nb.n("ShaderNodeTangent", direction_type="RADIAL", axis="Z")
        nb.l(tan.outputs[0], p.inputs["Tangent"])
    if rough_s is not None:
        nb.l(rough_s, p.inputs["Roughness"])
    return m


def mat_emit(name, color, strength, diffuse=(0.5, 0.5, 0.5)):
    """Light-pipe lens: emission over a frosted dielectric (so it still has a surface)."""
    m = new_mat(name)
    nb = NB(m)
    p = principled(nb, Base_Color=(*diffuse, 1), Roughness=0.35, IOR=1.49)
    p.inputs["Emission Color"].default_value = (*color, 1)
    p.inputs["Emission Strength"].default_value = strength
    return m


# ----------------------------------------------------------------------------------------------- geometry
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bm_box(bm, c, sz, rz=0.0):
    mt = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Diagonal((*sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mt)


def bm_cyl(bm, c, r, h, segs=32, r2=None, axis="Z"):
    rot = Matrix.Identity(4)
    if axis == "X":
        rot = Matrix.Rotation(math.pi / 2, 4, "Y")
    elif axis == "Y":
        rot = Matrix.Rotation(math.pi / 2, 4, "X")
    mt = Matrix.Translation(Vector(c)) @ rot
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=h, matrix=mt)


def mesh_obj(name, build, mat, bevel=0.0, segs=2, smooth_angle=None, parent=None, angle=30):
    bm = bmesh.new()
    build(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    if mat is not None:
        me.materials.append(mat)
    if bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = segs
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(angle)
        md.harden_normals = True
    for poly in me.polygons:
        poly.use_smooth = True
    if parent is not None:
        ob.parent = parent
    return ob


def bake(ob, name, sharp_deg=32.0):
    """Apply modifiers into a new mesh (so instances share it), mark sharp edges by angle, delete the source."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    me.name = name
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(sharp_deg)
    for e in bm.edges:
        if e.is_manifold and e.calc_face_angle(0.0) > lim:
            e.smooth = False
        else:
            e.smooth = True
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    for c in list(ob.children):
        bpy.data.objects.remove(c, do_unlink=True)
    bpy.data.objects.remove(ob, do_unlink=True)
    return me


def instance(name, me, loc, rz=0.0, parent=None):
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.rotation_euler = (0, 0, rz)
    if parent is not None:
        ob.parent = parent
    return ob


def build_part_mesh(M):
    """Machined block 80 x 60 x 32 mm: chamfered edges, through bore with counterbore, four counterbored
    bolt holes, a milled shoulder along the back edge, a shallow slot across the -x end."""
    blk = mesh_obj("part_src", lambda bm: bm_box(bm, (0, 0, PART_Z / 2), (PART_X, PART_Y, PART_Z)),
                   M["alu"], bevel=0.0009, segs=1)

    def cut(bm):
        bm_cyl(bm, (0, 0, PART_Z / 2), 0.0125, PART_Z * 3, segs=64)
        bm_cyl(bm, (0, 0, PART_Z), 0.0172, 0.010, segs=64)
        for sx in (-1, 1):
            for sy in (-1, 1):
                bm_cyl(bm, (sx * 0.029, sy * 0.020, PART_Z / 2), 0.0034, PART_Z * 3, segs=24)
                bm_cyl(bm, (sx * 0.029, sy * 0.020, PART_Z), 0.0056, 0.0094, segs=32)
        bm_box(bm, (0, PART_Y / 2, PART_Z), (PART_X * 1.2, 0.024, 0.024))       # shoulder, 12 x 12 mm
        bm_box(bm, (-PART_X / 2, 0, PART_Z), (0.024, 0.016, 0.012))            # end slot
        for sy in (-1, 1):                                                       # tapped holes in both ends
            for sx in (-1, 1):
                bm_cyl(bm, (sx * PART_X / 2, sy * 0.017, 0.012), 0.0024, 0.020, segs=20, axis="X")
                bm_cyl(bm, (sx * PART_X / 2, sy * 0.017, 0.012), 0.0031, 0.0012, segs=20, axis="X")
        bm_cyl(bm, (0, -PART_Y / 2, 0.011), 0.0045, 0.022, segs=28, axis="Y")     # cross port, front face
    cutter = mesh_obj("part_cut", cut, None)
    cutter.hide_render = True
    bo = blk.modifiers.new("bool", "BOOLEAN")
    bo.object = cutter
    bo.solver = "EXACT"
    bo.use_self = True
    bo.use_hole_tolerant = True
    me = bake(blk, "part_mesh", 30.0)
    bpy.data.objects.remove(cutter, do_unlink=True)
    return me


def build_fixture_meshes(M):
    """Fixture: anodised plate, three hardened rest buttons, two dowel pins, four cap screws, lamp bezel."""
    plate = mesh_obj("fix_src", lambda bm: bm_box(bm, (0, 0, FIX_T / 2), (FIX_X, FIX_Y, FIX_T)),
                     M["anod"], bevel=0.0008, segs=2)

    def pocket(bm):        # recess for the lamp on the -x face
        bm_box(bm, (-FIX_X / 2, 0, FIX_T * 0.5), (0.004, 0.034, 0.0052))
        for sx in (-1, 1):
            for sy in (-1, 1):  # counterbores for the screws
                bm_cyl(bm, (sx * 0.051, sy * 0.036, FIX_T), 0.0049, 0.004, segs=24)
    cutter = mesh_obj("fix_cut", pocket, None)
    bo = plate.modifiers.new("bool", "BOOLEAN")
    bo.object = cutter
    bo.solver = "EXACT"
    bo.use_self = True
    bo.use_hole_tolerant = True
    bv = plate.modifiers["bevel"]
    plate.modifiers.move(plate.modifiers.find("bool"), 0)
    plate_me = bake(plate, "fixture_plate", 30.0)
    bpy.data.objects.remove(cutter, do_unlink=True)

    def steel(bm):
        for (x, y) in ((-0.026, -0.018), (0.026, -0.018), (0.0, 0.020)):
            bm_cyl(bm, (x, y, FIX_T + BUTTON_H / 2), 0.0052, BUTTON_H, segs=28)
            bm_cyl(bm, (x, y, FIX_T + BUTTON_H - 0.0002), 0.0052, 0.0004, segs=28, r2=0.0046)
        for (x, y) in ((-PART_X / 2 - 0.0034, 0.008), (0.020, PART_Y / 2 + 0.0034)):
            bm_cyl(bm, (x, y, FIX_T + 0.006), 0.003, 0.012, segs=20)
    steel_o = mesh_obj("fix_steel_src", steel, M["steel"], bevel=0.0003, segs=2)
    steel_me = bake(steel_o, "fixture_steel", 40.0)

    def screws(bm):
        for sx in (-1, 1):
            for sy in (-1, 1):
                bm_cyl(bm, (sx * 0.051, sy * 0.036, FIX_T - 0.0025), 0.0043, 0.0042, segs=24)
    scr = mesh_obj("fix_screws_src", screws, M["blacksteel"], bevel=0.0004, segs=2)
    screws_me = bake(scr, "fixture_screws", 40.0)

    def hexes(bm):
        for sx in (-1, 1):
            for sy in (-1, 1):
                bm_cyl(bm, (sx * 0.051, sy * 0.036, FIX_T - 0.0004), 0.0021, 0.0002, segs=6)
    hx = mesh_obj("fix_hex_src", hexes, M["void"])
    hex_me = bake(hx, "fixture_hex", 80.0)

    lamp_me = {}
    for key in ("ok", "stop"):
        lo = mesh_obj(f"lamp_{key}_src", lambda bm: bm_box(bm, (-FIX_X / 2 + 0.0012, 0, FIX_T * 0.5),
                                                           (0.0016, 0.030, 0.0040)),
                      M["lamp_" + key], bevel=0.0005, segs=2)
        lamp_me[key] = bake(lo, f"lamp_{key}", 40.0)
    return plate_me, steel_me, screws_me, hex_me, lamp_me


def build_probe(M):
    """Z ram (ceramic, 50 mm square), flange, motorised articulating head, probe module, stylus, ruby ball.
    The empty 'probe' sits at the ball centre."""
    root = link(bpy.data.objects.new("probe", None))
    z = BALL_R
    mesh_obj("ruby", lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=BALL_R),
             M["ruby"], parent=root)
    SL = 0.024
    mesh_obj("stylus", lambda bm: bm_cyl(bm, (0, 0, z + SL / 2), 0.0007, SL, segs=16, r2=0.0012),
             M["carbide"], parent=root)
    z += SL
    mesh_obj("stylus_base", lambda bm: bm_cyl(bm, (0, 0, z + 0.002), 0.0022, 0.004, segs=20),
             M["steel"], bevel=0.0003, parent=root)
    z += 0.004
    mesh_obj("module_tip", lambda bm: bm_cyl(bm, (0, 0, z + 0.004), 0.0045, 0.008, segs=32, r2=0.0066),
             M["chrome"], bevel=0.0004, parent=root)
    z += 0.008
    mesh_obj("module", lambda bm: bm_cyl(bm, (0, 0, z + 0.014), 0.0066, 0.028, segs=40),
             M["chrome"], bevel=0.0005, parent=root)
    mesh_obj("module_ring", lambda bm: bm_cyl(bm, (0, 0, z + 0.006), 0.0068, 0.0016, segs=40),
             M["paint"], bevel=0.0003, parent=root)
    z += 0.028
    mesh_obj("thread", lambda bm: bm_cyl(bm, (0, 0, z + 0.003), 0.0050, 0.006, segs=32),
             M["steel"], bevel=0.0003, parent=root)
    z += 0.006
    # articulating head: A-axis knuckle (horizontal cylinder) + body
    mesh_obj("knuckle", lambda bm: bm_cyl(bm, (0, 0, z + 0.012), 0.012, 0.030, segs=48, axis="Y"),
             M["paint"], bevel=0.0012, segs=3, parent=root)
    mesh_obj("knuckle_caps", lambda bm: [bm_cyl(bm, (0, s * 0.0152, z + 0.012), 0.009, 0.0012, segs=40, axis="Y")
                                         for s in (-1, 1)],
             M["alu_dark"], bevel=0.0003, parent=root)
    z += 0.022
    mesh_obj("head_body", lambda bm: bm_cyl(bm, (0, 0, z + 0.022), 0.019, 0.044, segs=64),
             M["paint"], bevel=0.0015, segs=3, parent=root)
    z += 0.044
    mesh_obj("flange", lambda bm: bm_box(bm, (0, 0, z + 0.004), (0.064, 0.064, 0.008)),
             M["alu_dark"], bevel=0.0010, segs=2, parent=root)
    z += 0.008
    mesh_obj("ram", lambda bm: bm_box(bm, (0, 0, z + 0.45), (0.050, 0.050, 0.90)),
             M["ceramic"], bevel=0.0025, segs=3, parent=root)
    # scale covers: dark recessed strips on two faces of the ram, and a wiper seal band near the bottom
    mesh_obj("ram_strips", lambda bm: [bm_box(bm, (0, -0.0252, z + 0.45), (0.014, 0.0016, 0.90)),
                                       bm_box(bm, (-0.0252, 0, z + 0.45), (0.0016, 0.014, 0.90))],
             M["alu_dark"], bevel=0.0004, parent=root)
    # a cable loom down the back of the ram into the head
    mesh_obj("cable", lambda bm: bm_cyl(bm, (0.0, 0.031, z + 0.45), 0.0035, 0.90, segs=16),
             M["cable"], parent=root)
    return root


def build_background(M):
    """Far lab, only ever seen as bokeh through f/2.8: walls, cabinets with indicator LEDs, a monitor's glow,
    a warm task lamp on a far bench, a second machine."""
    def box(name, c, sz, mat, bevel=0.0):
        return mesh_obj(name, lambda bm: bm_box(bm, c, sz), mat, bevel=bevel)

    box("wall_far", (4.2, 0.5, 1.5), (0.1, 9.0, 3.0), M["wall"])
    box("wall_left", (1.5, 3.8, 1.5), (6.0, 0.1, 3.0), M["wall"])
    box("floor", (1.5, 0.5, -0.95), (8.0, 9.0, 0.1), M["floor"])
    # granite stand (steel frame) under the plate
    box("stand", (0.0, 0.15, -0.55), (1.5, 0.9, 0.7), M["paint"], bevel=0.01)
    # cabinets on the far wall
    box("cab1", (3.85, 1.05, 0.0), (0.6, 0.6, 1.9), M["cabinet"], bevel=0.004)
    box("cab2", (3.85, 1.70, 0.0), (0.6, 0.6, 1.9), M["cabinet"], bevel=0.004)
    leds = []
    rng = np.random.default_rng(4)
    for k in range(7):
        leds.append(((3.54, 0.85 + 0.035 * k, 0.42 + 0.03 * (k % 2)), (0.01, 0.012, 0.006)))
    for k in range(5):
        leds.append(((3.54, 1.55 + 0.05 * k, 0.55), (0.01, 0.012, 0.006)))
    mesh_obj("cab_leds", lambda bm: [bm_box(bm, c, s) for c, s in leds], M["bg_azure"])
    mesh_obj("cab_leds2", lambda bm: [bm_box(bm, (3.54, 1.2 + 0.05 * k, 0.28), (0.01, 0.012, 0.006))
                                      for k in range(3)], M["bg_cyan"])
    # far bench with monitor glow (no content, just a soft panel) and a warm task lamp
    box("bench_far", (3.4, -0.7, 0.0), (0.9, 2.0, 0.05), M["cabinet"], bevel=0.003)
    box("bench_far_body", (3.4, -0.7, -0.5), (0.85, 1.95, 0.95), M["wall"])
    box("monitor_back", (3.62, -0.45, 0.33), (0.04, 0.62, 0.38), M["paint"], bevel=0.006)
    box("monitor_glow", (3.595, -0.45, 0.33), (0.01, 0.58, 0.34), M["bg_screen"])
    box("lamp_head", (3.30, -1.25, 0.42), (0.16, 0.08, 0.04), M["paint"], bevel=0.01)
    box("lamp_glow", (3.30, -1.25, 0.399), (0.14, 0.06, 0.004), M["bg_warm"])
    ld = bpy.data.lights.new("task_lamp", "SPOT")
    ld.color = WARM
    ld.energy = 40.0
    ld.spot_size = math.radians(70)
    ld.spot_blend = 0.8
    ld.shadow_soft_size = 0.05
    ob = link(bpy.data.objects.new("task_lamp", ld))
    ob.location = (3.30, -1.25, 0.39)
    # a second machine in the far right: dark enclosure with a cool window strip
    box("machine2", (2.6, -1.9, 0.2), (0.9, 0.8, 1.6), M["cabinet"], bevel=0.01)
    box("machine2_win", (2.14, -1.9, 0.35), (0.01, 0.5, 0.25), M["bg_cool"])


# ----------------------------------------------------------------------------------------------- scene
def area(name, loc, target, size, color, energy, size_y=None, spread=180.0, cam_visible=False):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = size
    ld.size_y = size_y or size
    ld.color = color
    ld.energy = energy
    ld.spread = math.radians(spread)
    ob = link(bpy.data.objects.new(name, ld))
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    ob.visible_camera = cam_visible
    return ob


def spot(name, loc, target, color, energy, size_deg, blend, soft):
    sd = bpy.data.lights.new(name, "SPOT")
    sd.color = color
    sd.energy = energy
    sd.spot_size = math.radians(size_deg)
    sd.spot_blend = blend
    sd.shadow_soft_size = soft
    so = link(bpy.data.objects.new(name, sd))
    so.location = loc
    so.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    so.visible_camera = False
    return so


def build_scene(preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    try:
        bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    except Exception:
        pass
    rng = np.random.default_rng(11)

    M = {}
    M["granite"] = mat_granite()
    M["granite_side"] = mat_granite_side()
    M["alu"] = mat_aluminium()
    M["anod"] = mat_anodised()
    M["steel"] = mat_simple("hardened_steel", (0.56, 0.56, 0.57), 0.17, metallic=1.0, noise_bump=0.2, aniso=0.4)
    M["blacksteel"] = mat_simple("black_oxide", (0.05, 0.05, 0.055), 0.32, metallic=1.0, noise_bump=0.3)
    M["void"] = mat_simple("void", (0.0, 0.0, 0.0), 0.9)
    M["chrome"] = mat_simple("probe_steel", (0.62, 0.62, 0.63), 0.12, metallic=1.0, smudges=0.12, scale=4.0,
                             aniso=0.5)
    M["carbide"] = mat_simple("carbide", (0.30, 0.30, 0.31), 0.18, metallic=1.0)
    M["ruby"] = mat_simple("ruby", (0.24, 0.012, 0.085), 0.04, coat=1.0)
    M["paint"] = mat_simple("head_paint", (0.020, 0.020, 0.023), 0.36, coat=0.25, noise_bump=0.25, smudges=0.12,
                            scale=3.0)
    M["alu_dark"] = mat_simple("alu_anodised_grey", (0.12, 0.12, 0.13), 0.30, metallic=1.0, noise_bump=0.2,
                               aniso=0.3)
    M["ceramic"] = mat_simple("ram_alu", (0.55, 0.55, 0.56), 0.34, metallic=1.0, noise_bump=0.15, smudges=0.10,
                              scale=2.0, aniso=0.4)
    M["cable"] = mat_simple("cable_pvc", (0.012, 0.012, 0.013), 0.55)
    M["lamp_ok"] = mat_emit("lamp_cyan", CYAN, 9.0, diffuse=(0.35, 0.55, 0.6))
    M["lamp_stop"] = mat_emit("lamp_amber", AMBER, 30.0, diffuse=(0.6, 0.45, 0.2))
    M["wall"] = mat_simple("wall_paint", (0.045, 0.045, 0.05), 0.85)
    M["floor"] = mat_simple("floor_epoxy", (0.05, 0.05, 0.055), 0.4)
    M["cabinet"] = mat_simple("cabinet", (0.09, 0.09, 0.095), 0.5)
    M["bg_azure"] = mat_emit("bg_led_azure", AZURE, 30.0, diffuse=(0.1, 0.1, 0.1))
    M["bg_cyan"] = mat_emit("bg_led_cyan", CYAN, 25.0, diffuse=(0.1, 0.1, 0.1))
    M["bg_screen"] = mat_emit("bg_screen", mixc(AZURE, (0.6, 0.7, 1.0), 0.4), 0.6, diffuse=(0.02, 0.02, 0.02))
    M["bg_warm"] = mat_emit("bg_warm", WARM, 18.0, diffuse=(0.5, 0.5, 0.5))
    M["bg_cool"] = mat_emit("bg_cool", mixc(CYAN, (1, 1, 1), 0.5), 2.5, diffuse=(0.05, 0.05, 0.05))

    # granite plate: 1.8 x 1.1 x 0.20 m, top at z = 0
    gr = mesh_obj("granite", lambda bm: bm_box(bm, (0, 0.15, -0.10), (1.8, 1.1, 0.20)), M["granite"],
                  bevel=0.004, segs=3)
    gr.data.materials.append(M["granite_side"])
    for poly in gr.data.polygons:
        if poly.normal.z < 0.7:
            poly.material_index = 1

    part_me = build_part_mesh(M)
    plate_me, steel_me, screws_me, hex_me, lamp_me = build_fixture_meshes(M)

    for i in range(NPARTS):
        x = (i - (NPARTS - 1) / 2) * PITCH
        stop = i == STOP_INDEX
        jx, jy = (0.0, 0.0) if stop else (float(rng.uniform(-0.004, 0.004)), float(rng.uniform(-0.004, 0.004)))
        fz = 0.0 if stop else math.radians(float(rng.uniform(-1.5, 1.5)))
        g = link(bpy.data.objects.new(f"station_{i}", None))
        g.location = (x + jx, jy, 0.0)
        g.rotation_euler = (0, 0, fz)
        instance(f"fixture_{i}", plate_me, (0, 0, 0), parent=g)
        instance(f"fixture_steel_{i}", steel_me, (0, 0, 0), parent=g)
        instance(f"fixture_screws_{i}", screws_me, (0, 0, 0), parent=g)
        instance(f"fixture_hex_{i}", hex_me, (0, 0, 0), parent=g)
        instance(f"lamp_{i}", lamp_me["stop" if stop else "ok"], (0, 0, 0), parent=g)
        pj = 0.0 if stop else math.radians(float(rng.uniform(-0.8, 0.8)))
        instance(f"part_{i}", part_me, (float(rng.uniform(-0.0006, 0.0006)) if not stop else 0.0, 0, PART_Z0),
                 rz=pj, parent=g)
        # light pools: cool-white spots on passed parts, amber on the stopped one (angled past the ram)
        if stop:
            spot(f"spot_{i}", (x + 0.20, -0.30, 0.56), (x, 0.0, 0.03), AMBER, 150.0, 20.0, 0.75, 0.04)
            # low amber softbox behind the stopped part: seen in its top face, rims the stylus and head
            amber_rim = area("amber_rim", (x + 0.30, 0.07, 0.10), (x, 0.0, 0.05), 0.12, AMBER, 9.0,
                             size_y=0.05, spread=40.0)
            stop_objs = [o for o in g.children]
        else:
            e = 40.0 * float(rng.uniform(0.85, 1.1))
            spot(f"spot_{i}", (x + 0.03, -0.07, 0.62), (x, 0.0, 0.02), COOL, e, 17.0, 0.7, 0.03)

    # reference sphere on its post, far side of the plate (a CMM always has one)
    mesh_obj("ref_base", lambda bm: bm_cyl(bm, (0.25, 0.27, 0.006), 0.024, 0.012, segs=48), M["anod"],
             bevel=0.001)
    mesh_obj("ref_post", lambda bm: bm_cyl(bm, (0.25, 0.27, 0.06), 0.005, 0.10, segs=24), M["steel"])
    mesh_obj("ref_sphere", lambda bm: bmesh.ops.create_uvsphere(
        bm, u_segments=48, v_segments=24, radius=0.0125, matrix=Matrix.Translation((0.25, 0.27, 0.118))),
        mat_simple("ref_ceramic", (0.62, 0.62, 0.60), 0.32))

    # CMM Y-rail along the back edge of the plate and the bridge's far leg (mostly out of frame)
    mesh_obj("rail", lambda bm: bm_box(bm, (0, 0.66, 0.03), (1.7, 0.05, 0.06)), M["alu_dark"], bevel=0.002)

    area("back_soft", (1.55, 0.45, 0.38), (0.0, 0.0, 0.02), 0.9, mixc((1, 1, 1), CYAN, 0.45), 8.0, size_y=0.30)
    probe = build_probe(M)
    # light linking: the amber softbox only reaches the stopped station and the probe; the cool back light
    # reaches everything except the stopped station. So the passed parts carry cool sheen, the stopped one amber.
    try:
        amber_set = bpy.data.collections.new("amber_receivers")
        for o in stop_objs + list(probe.children):
            amber_set.objects.link(o)
        amber_rim.light_linking.receiver_collection = amber_set
        cool_ex = bpy.data.collections.new("cool_excluded")
        for o in stop_objs:
            cool_ex.objects.link(o)
        back = bpy.data.objects["back_soft"]
        back.light_linking.receiver_collection = cool_ex
        for it in cool_ex.collection_objects:
            it.light_linking.link_state = "EXCLUDE"
    except Exception as e:
        print("light linking skipped:", e)
    stop_x = 0.0
    for f in range(0, PERIOD + 2):
        p = probe_tip(f)
        probe.location = (stop_x + p.x, p.y, p.z)
        probe.keyframe_insert("location", frame=f)

    build_background(M)

    # --------------------------------------------------------------------------------------- lights
    area("key_fill", (-1.1, -1.0, 0.75), (0.0, 0.0, 0.05), 1.2, (0.86, 0.90, 1.0), 12.0, size_y=0.6)
    area("ram_side", (-0.35, -0.55, 0.30), (0.0, 0.0, 0.12), 0.25, (0.9, 0.93, 1.0), 2.5, size_y=0.5)
    area("ceiling", (0.8, 0.2, 2.6), (0.8, 0.2, 0.0), 2.5, (0.85, 0.88, 1.0), 8.0, size_y=0.4)

    w = bpy.data.worlds.new("world")
    scn.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.0045, 0.0035, 0.0120, 1)
    bg.inputs[1].default_value = 1.0
    w.mist_settings.start = 0.6
    w.mist_settings.depth = 3.5
    w.mist_settings.falloff = "LINEAR"

    # --------------------------------------------------------------------------------------- camera
    cam_d = bpy.data.cameras.new("cam65")
    cam_d.lens = LENS
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.02
    cam_d.clip_end = 20.0
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = FSTOP
    cam_d.dof.aperture_blades = 7
    cam_d.dof.aperture_rotation = math.radians(12)
    cam_d.dof.aperture_ratio = 1.0
    cam = link(bpy.data.objects.new("camera", cam_d))
    scn.camera = cam
    aim = link(bpy.data.objects.new("aim", None))
    aim.location = AIM
    focus = link(bpy.data.objects.new("focus", None))
    focus.location = (stop_x - 0.012, -0.022, ZTOP - 0.002)
    cam_d.dof.focus_object = focus
    tr = cam.constraints.new("TRACK_TO")
    tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    for f in range(0, PERIOD + 2):
        cam.location = cam_pos(f)
        cam.keyframe_insert("location", frame=f)
    return scn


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
    try:
        c.use_auto_tile = False
    except Exception:
        pass
    c.max_bounces = 3
    c.diffuse_bounces = 1
    c.glossy_bounces = 2
    c.transmission_bounces = 1
    c.transparent_max_bounces = 2
    c.volume_bounces = 0
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 3.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.use_animated_seed = False
    c.seed = 23
    c.use_light_tree = True
    c.texture_limit_render = "OFF"
    vs = scn.view_settings
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = 0.0
    scn.view_layers[0].use_pass_mist = True
    setup_compositor(scn)


def setup_compositor(scn):
    """Indigo haze from the mist pass, slight lens dispersion, gentle cool shadows / warm highlights."""
    try:
        ng = bpy.data.node_groups.new("grade", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        N = ng.nodes.new
        L = ng.links.new
        rl = N("CompositorNodeRLayers")
        out = N("NodeGroupOutput")
        haze = N("ShaderNodeMix"); haze.data_type = "RGBA"; haze.blend_type = "SCREEN"
        mf = N("ShaderNodeMath"); mf.operation = "MULTIPLY"; mf.inputs[1].default_value = 0.20
        L(rl.outputs["Mist"], mf.inputs[0])
        L(mf.outputs[0], haze.inputs[0])
        L(rl.outputs["Image"], haze.inputs[6])
        haze.inputs[7].default_value = (0.030, 0.024, 0.080, 1)
        lens = N("CompositorNodeLensdist")
        lens.inputs["Distortion"].default_value = 0.0
        lens.inputs["Dispersion"].default_value = 0.012
        lens.inputs["Fit"].default_value = False
        L(haze.outputs[2], lens.inputs["Image"])
        cb = N("CompositorNodeColorBalance")
        cb.inputs["Factor"].default_value = 1.0
        cb.inputs[4].default_value = (0.99, 0.985, 1.025, 1)
        cb.inputs[6].default_value = (1.0, 1.0, 1.0, 1)
        cb.inputs[8].default_value = (1.025, 1.0, 0.98, 1)
        L(lens.outputs[0], cb.inputs["Image"])
        L(cb.outputs[0], out.inputs[0])
        scn.compositing_node_group = ng
        scn.render.use_compositing = True
    except Exception as e:
        print("compositor setup skipped:", e)


def vignette(path, strength=0.32):
    """Soft optical vignette (elliptical falloff) applied to the saved PNG."""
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
    scn = build_scene(args.preview)
    setup_render(scn, args)
    print(f"scene built in {time.time() - t0:.1f}s", flush=True)
    for f in range(args.start, args.end + 1):
        t0 = time.time()
        scn.frame_set(f)
        scn.render.filepath = os.path.join(os.path.abspath(args.out), f"frame_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        vignette(scn.render.filepath)
        print(f"frame {f} rendered in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
