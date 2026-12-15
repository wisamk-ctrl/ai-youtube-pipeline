"""release-hold-gate: AI model capsules queued at a sealed amber release gate, one held.

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

A clean, dark industrial release bay, built from nothing at real scale (metres). Twin steel rails run across a
polished concrete floor to a monumental machined gate in a board-formed concrete wall. The two gate leaves are shut;
a heavy circular lock hub sits across their seam with four locking bars and an amber seal ring that breathes slowly.
On the rails a short queue of identical model capsules waits on carriers: each capsule is a faceted smoked-crystal
body inside a machined steel cage, glowing cyan from within. The lead capsule is held under an inspection gantry
right in front of the gate: a scan collar slides once along it per loop and bathes it in gold light; its core glows
gold. Nothing else moves: the camera makes a slow cosine drift.

Loop: every animated value is a function of the phase u = 2*pi*(f-1)/300, so frame 301 == frame 1. The capsules do
not change place, the collar does one full cosine stroke, the seal breathes two full cycles, the camera one cycle.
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

# layout (track along +Y, gate face at GATE_Y facing -Y)
GATE_Y = 13.0
GAUGE = 1.0
LEAD_Y = 10.9
QUEUE_SPACING = 2.1
NQUEUE = 3                      # waiting capsules behind the lead one
CAP_L = 1.60                    # capsule length
CAP_R = 0.36                    # capsule facet radius
CAP_Z = 0.99                    # capsule axis height
SIDES = 8

# camera
LENS = 38.0
FSTOP = 2.8
CAM_BASE = Vector((4.6, 2.6, 1.75))
AIM = Vector((-0.5, 10.6, 2.1))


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


COOL = mixc((1.0, 1.0, 1.0), CYAN, 0.22)


# ----------------------------------------------------------------------------------------------- motion
def phase(f):
    return 2 * math.pi * (f - 1) / PERIOD


def cam_pos(f):
    a = phase(f)
    return CAM_BASE + Vector((0.22 * math.cos(a), 0.30 * (math.cos(a) - 1) * 0.5, 0.03 * math.sin(a)))


def collar_y(f):
    return LEAD_Y - 0.56 * math.cos(phase(f))


def seal_level(f):
    """Amber seal breathing, two full cycles per loop, 0.72..1.0."""
    return 0.86 - 0.14 * math.cos(2 * phase(f))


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


# ----------------------------------------------------------------------------------------------- materials
def mat_concrete_floor():
    """Power-trowelled, sealed concrete: cloudy tone, fine aggregate, trowel swirls, saw-cut joints on a 3 m
    grid, scuffs and a satin sealer whose roughness varies (so the amber and gold sources reflect unevenly)."""
    m = new_mat("floor_concrete")
    nb = NB(m)
    co = nb.n("ShaderNodeTexCoord").outputs["Object"]
    cloud = nb.noise(co, 0.35, 3.0, 0.6)
    mott = nb.noise(co, 2.2, 3.0, 0.6)
    fine = nb.noise(co, 180.0, 1.0)
    agg = nb.n("ShaderNodeTexVoronoi", i_Scale=60.0)
    nb.l(co, agg.inputs["Vector"])
    aggm = nb.math("LESS_THAN", agg.outputs["Distance"], 0.10)
    col = nb.mix(cloud, (0.080, 0.080, 0.086), (0.135, 0.132, 0.135))
    col = nb.mix(nb.math("MULTIPLY", mott, 0.35), col, (0.06, 0.06, 0.066))
    col = nb.mix(nb.math("MULTIPLY", aggm, 0.35), col, (0.18, 0.18, 0.18))
    # saw-cut joints, 3 m grid (offset so no joint runs under the rails)
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(co, sep.inputs[0])
    jx = nb.math("ABSOLUTE", nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", nb.math("ADD", sep.outputs[0], 3.0), 3.0)), 0.5))
    jy = nb.math("ABSOLUTE", nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", nb.math("ADD", sep.outputs[1], 0.4), 3.0)), 0.5))
    joint = nb.math("MAXIMUM", nb.smooth(jx, 0.4985, 0.4995), nb.smooth(jy, 0.4985, 0.4995))
    col = nb.mix(nb.math("MULTIPLY", joint, 0.9), col, (0.015, 0.015, 0.017))
    # scuffs: long stretched noise along the track direction
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (3.0, 0.25, 1.0)
    nb.l(co, mp.inputs[0])
    sc = nb.smooth(nb.noise(mp.outputs[0], 3.0, 3.0, 0.65), 0.56, 0.70)
    col = nb.mix(nb.math("MULTIPLY", sc, 0.35), col, (0.05, 0.05, 0.055))
    p = principled(nb, Roughness=0.3)
    nb.l(col, p.inputs["Base Color"])
    r = nb.math("MULTIPLY_ADD", mott, 0.22, 0.05)
    r = nb.math("ADD", r, nb.math("MULTIPLY", sc, 0.25))
    r = nb.math("ADD", r, nb.math("MULTIPLY", joint, 0.5))
    r = nb.math("ADD", r, nb.math("MULTIPLY", nb.smooth(cloud, 0.45, 0.62), 0.22))
    nb.l(r, p.inputs["Roughness"])
    h = nb.math("ADD", nb.math("MULTIPLY", fine, 0.25), nb.math("MULTIPLY", joint, -1.0))
    b = nb.n("ShaderNodeBump", i_Strength=0.25, i_Distance=0.002)
    nb.l(h, b.inputs["Height"])
    nb.l(b.outputs[0], p.inputs["Normal"])
    return m


def mat_concrete_wall():
    """Board-formed concrete: 1.2 x 0.6 m form panels with seams, form-tie holes, vertical streaking, mottling."""
    m = new_mat("wall_concrete")
    nb = NB(m)
    co = nb.n("ShaderNodeTexCoord").outputs["Object"]
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(co, sep.inputs[0])
    # wall lies in the XZ plane (local); panels 1.2 x 0.6
    u = nb.math("DIVIDE", sep.outputs[0], 1.2)
    v = nb.math("DIVIDE", sep.outputs[2], 0.6)
    fu = nb.math("SUBTRACT", nb.math("FRACT", u), 0.5)
    fv = nb.math("SUBTRACT", nb.math("FRACT", v), 0.5)
    seam = nb.math("MAXIMUM", nb.smooth(nb.math("ABSOLUTE", fu), 0.494, 0.499),
                   nb.smooth(nb.math("ABSOLUTE", fv), 0.488, 0.497))
    # tie holes at panel quarter points
    tu = nb.math("SUBTRACT", nb.math("FRACT", nb.math("MULTIPLY", u, 2.0)), 0.5)
    tv = nb.math("SUBTRACT", nb.math("FRACT", v), 0.5)
    d = nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", nb.math("MULTIPLY", tu, 0.6), nb.math("MULTIPLY", tu, 0.6)),
                                nb.math("MULTIPLY", nb.math("MULTIPLY", tv, 0.6), nb.math("MULTIPLY", tv, 0.6))))
    tie = nb.math("SUBTRACT", 1.0, nb.smooth(d, 0.012, 0.016))
    # per-panel tone (snap to panel and hash)
    pc = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("FLOOR", u), pc.inputs[0])
    nb.l(nb.math("FLOOR", v), pc.inputs[1])
    wn = nb.n("ShaderNodeTexWhiteNoise", noise_dimensions="3D")
    nb.l(pc.outputs[0], wn.inputs["Vector"])
    mott = nb.noise(co, 1.6, 3.0, 0.62)
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (5.0, 5.0, 0.35)
    nb.l(co, mp.inputs[0])
    streak = nb.smooth(nb.noise(mp.outputs[0], 2.0, 4.0, 0.6), 0.5, 0.75)
    fine = nb.noise(co, 90.0, 1.0)
    col = nb.mix(mott, (0.085, 0.084, 0.090), (0.150, 0.146, 0.150))
    col = nb.mix(nb.math("MULTIPLY", wn.outputs["Value"], 0.45), col, (0.10, 0.10, 0.108))
    col = nb.mix(nb.math("MULTIPLY", streak, 0.5), col, (0.05, 0.05, 0.056))
    col = nb.mix(seam, col, (0.035, 0.035, 0.04))
    col = nb.mix(tie, col, (0.01, 0.01, 0.012))
    p = principled(nb, Roughness=0.82)
    nb.l(col, p.inputs["Base Color"])
    b = nb.n("ShaderNodeBump", i_Strength=0.4, i_Distance=0.004)
    nb.l(nb.math("SUBTRACT", nb.math("MULTIPLY", fine, 0.3), nb.math("ADD", seam, tie)), b.inputs["Height"])
    nb.l(b.outputs[0], p.inputs["Normal"])
    return m


def mat_gate_steel():
    """Machined dark gunmetal: horizontal brushing, fine grime in noise patches, worn brighter edges by roughness."""
    m = new_mat("gate_steel")
    nb = NB(m)
    co = nb.n("ShaderNodeTexCoord").outputs["Object"]
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.0, 2.0, 160.0)
    nb.l(co, mp.inputs[0])
    brush = nb.noise(mp.outputs[0], 6.0, 3.0, 0.5)
    grime = nb.smooth(nb.noise(co, 1.4, 3.0, 0.62), 0.50, 0.70)
    spots = nb.smooth(nb.noise(co, 9.0, 3.0, 0.6), 0.62, 0.72)
    col = nb.mix(nb.math("MULTIPLY", brush, 0.6), (0.20, 0.205, 0.215), (0.29, 0.29, 0.30))
    col = nb.mix(nb.math("MULTIPLY", grime, 0.7), col, (0.10, 0.10, 0.105))
    p = principled(nb, Metallic=1.0, Roughness=0.3, Anisotropic=0.35)
    nb.l(col, p.inputs["Base Color"])
    r = nb.math("MULTIPLY_ADD", brush, 0.12, 0.24)
    r = nb.math("ADD", r, nb.math("MULTIPLY", grime, 0.22))
    r = nb.math("ADD", r, nb.math("MULTIPLY", spots, 0.12))
    nb.l(r, p.inputs["Roughness"])
    b = nb.n("ShaderNodeBump", i_Strength=0.15, i_Distance=0.0005)
    nb.l(brush, b.inputs["Height"])
    nb.l(b.outputs[0], p.inputs["Normal"])
    return m


def mat_simple(name, color, rough, metallic=0.0, coat=0.0, noise_bump=0.0, smudges=0.0, scale=1.0, aniso=0.0):
    m = new_mat(name)
    nb = NB(m)
    p = principled(nb, Base_Color=(*color, 1), Roughness=rough, Metallic=metallic, Coat_Weight=coat,
                   Anisotropic=aniso)
    co = nb.n("ShaderNodeTexCoord").outputs["Object"]
    rough_s = None
    if noise_bump > 0:
        nz = nb.noise(co, 400.0 * scale, 2.0)
        b = nb.n("ShaderNodeBump", i_Strength=1.0, i_Distance=0.00003)
        nb.l(nb.math("MULTIPLY", nz, noise_bump), b.inputs["Height"])
        nb.l(b.outputs[0], p.inputs["Normal"])
        rough_s = nb.math("MULTIPLY_ADD", nz, rough * 0.4, rough * 0.8)
    if smudges > 0:
        smr = nb.smooth(nb.noise(co, 6.0 * scale, 4.0, 0.62), 0.52, 0.72)
        base_r = rough_s if rough_s is not None else nb.math("ADD", 0.0, rough)
        rough_s = nb.math("ADD", base_r, nb.math("MULTIPLY", smr, smudges))
    if rough_s is not None:
        nb.l(rough_s, p.inputs["Roughness"])
    return m


def mat_crystal(name, core, strength, halo):
    """Faceted smoked crystal around a glowing core, faked without transmission (speed). The surface is a dark,
    glossy dielectric (facet reflections are real). The core is computed per pixel: the view ray is continued
    through the capsule and its closest approach to the capsule axis (object Y) gives a bright filament with a
    soft halo, so the core sits *inside* the body and shifts with parallax as the camera drifts. A faint
    per-facet in-scatter keeps the body reading as filled glass. Capsules are never rotated, so world ray
    directions equal object directions."""
    m = new_mat(name)
    nb = NB(m)
    co = nb.n("ShaderNodeTexCoord").outputs["Object"]
    geo = nb.n("ShaderNodeNewGeometry")
    P = nb.n("ShaderNodeSeparateXYZ")
    nb.l(co, P.inputs[0])
    D = nb.n("ShaderNodeSeparateXYZ")                     # D = incoming (points to camera); ray dir = -D
    nb.l(geo.outputs["Incoming"], D.inputs[0])
    px, py, pz = P.outputs[0], P.outputs[1], P.outputs[2]
    dx, dy, dz = D.outputs[0], D.outputs[1], D.outputs[2]
    dd = nb.math("ADD", nb.math("ADD", nb.math("MULTIPLY", dx, dx), nb.math("MULTIPLY", dz, dz)), 1e-4)
    # perpendicular distance in XZ of the ray line to the axis: |px*dz - pz*dx| / |d_xz|
    cross = nb.math("ABSOLUTE", nb.math("SUBTRACT", nb.math("MULTIPLY", px, dz), nb.math("MULTIPLY", pz, dx)))
    dist = nb.math("DIVIDE", cross, nb.math("SQRT", dd))
    # axial position of the closest approach: y* = py - (px*dx + pz*dz)/dd * dy  (sign: ray dir is -D)
    t = nb.math("DIVIDE", nb.math("ADD", nb.math("MULTIPLY", px, dx), nb.math("MULTIPLY", pz, dz)), dd)
    ys = nb.math("SUBTRACT", py, nb.math("MULTIPLY", t, dy))
    along = nb.math("SUBTRACT", 1.0, nb.smooth(nb.math("ABSOLUTE", ys), 0.40, 0.66))
    d2 = nb.math("MULTIPLY", dist, dist)
    fil = nb.math("EXPONENT", nb.math("MULTIPLY", d2, -1.0 / (0.030 ** 2)))
    halo_t = nb.math("EXPONENT", nb.math("MULTIPLY", d2, -1.0 / (0.10 ** 2)))
    # filament structure: slow beads along the axis
    cmb = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("MULTIPLY", ys, 1.0), cmb.inputs[1])
    beads = nb.noise(cmb.outputs[0], 7.0, 2.0, 0.5)
    # stacked layers: bright nodes every 0.13 m along the core (reads as an ordered internal structure)
    layers = nb.math("POWER", nb.math("MULTIPLY_ADD", nb.math("COSINE", nb.math("MULTIPLY", ys, 2 * math.pi / 0.09)),
                                      0.5, 0.5), 3.0)
    corev = nb.math("ADD", nb.math("MULTIPLY", fil, nb.math("MULTIPLY_ADD", beads, 0.8, 0.6)),
                    nb.math("MULTIPLY", halo_t, nb.math("MULTIPLY_ADD", layers, 0.10, 0.24)))
    corev = nb.math("MULTIPLY", corev, along)
    # in-scatter: facets looked into straight glow faintly, varied per facet
    lw = nb.n("ShaderNodeLayerWeight", i_Blend=0.35)
    look_in = nb.math("POWER", nb.math("SUBTRACT", 1.0, lw.outputs["Facing"]), 2.0)
    wn = nb.n("ShaderNodeTexWhiteNoise", noise_dimensions="3D")
    nfl = nb.n("ShaderNodeVectorMath", operation="SNAP")
    nfl.inputs[1].default_value = (0.05, 0.05, 0.05)
    nb.l(geo.outputs["Normal"], nfl.inputs[0])
    nb.l(nfl.outputs[0], wn.inputs["Vector"])
    facet = nb.math("MULTIPLY_ADD", wn.outputs["Value"], 0.6, 0.5)
    scat = nb.math("MULTIPLY", nb.math("MULTIPLY", look_in, facet), halo)
    glow = nb.math("ADD", corev, scat)
    p = principled(nb, Base_Color=(0.004, 0.006, 0.009, 1), Roughness=0.05, IOR=1.52, Specular_IOR_Level=0.6)
    p.inputs["Emission Color"].default_value = (*core, 1)
    sm = nb.n("ShaderNodeMath", operation="MULTIPLY")
    sm.inputs[1].default_value = strength
    nb.l(glow, sm.inputs[0])
    nb.l(sm.outputs[0], p.inputs["Emission Strength"])
    smr = nb.smooth(nb.noise(co, 7.0, 3.0, 0.62), 0.56, 0.74)
    nb.l(nb.math("MULTIPLY_ADD", smr, 0.10, 0.04), p.inputs["Roughness"])
    m.cycles.emission_sampling = "NONE"
    return m


def mat_emit(name, color, strength, diffuse=(0.4, 0.4, 0.4)):
    m = new_mat(name)
    nb = NB(m)
    p = principled(nb, Base_Color=(*diffuse, 1), Roughness=0.35, IOR=1.49)
    p.inputs["Emission Color"].default_value = (*color, 1)
    p.inputs["Emission Strength"].default_value = strength
    m.cycles.emission_sampling = "NONE"
    return m


# ----------------------------------------------------------------------------------------------- geometry helpers
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bm_box(bm, c, sz, rz=0.0):
    mt = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Diagonal((*sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mt)


def bm_cyl(bm, c, r, h, segs=32, r2=None, axis="Z", rot=0.0):
    R = Matrix.Rotation(rot, 4, "Z")
    if axis == "X":
        R = Matrix.Rotation(math.pi / 2, 4, "Y") @ R
    elif axis == "Y":
        R = Matrix.Rotation(math.pi / 2, 4, "X") @ R
    mt = Matrix.Translation(Vector(c)) @ R
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r,
                          radius2=r if r2 is None else r2, depth=h, matrix=mt)


def bm_ring(bm, c, r_in, r_out, depth, segs=32, axis="Y", rot=0.0):
    """Tube ring (annulus extruded along axis)."""
    vs = []
    for k in range(segs):
        a = rot + 2 * math.pi * k / segs
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for (r, d) in ((r_out, -depth / 2), (r_out, depth / 2), (r_in, depth / 2), (r_in, -depth / 2)):
            if axis == "Y":
                p = Vector((c[0] + r * ca, c[1] + d, c[2] + r * sa))
            elif axis == "Z":
                p = Vector((c[0] + r * ca, c[1] + r * sa, c[2] + d))
            else:
                p = Vector((c[0] + d, c[1] + r * ca, c[2] + r * sa))
            ring.append(bm.verts.new(p))
        vs.append(ring)
    for k in range(segs):
        a, b = vs[k], vs[(k + 1) % segs]
        for j in range(4):
            j2 = (j + 1) % 4
            bm.faces.new((a[j], b[j], b[j2], a[j2]))


def mesh_obj(name, build, mat, bevel=0.0, segs=2, parent=None, angle=30, smooth=True):
    bm = bmesh.new()
    build(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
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
        poly.use_smooth = smooth
    if parent is not None:
        ob.parent = parent
    return ob


def bake(ob, name, sharp_deg=32.0):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    me.name = name
    bm = bmesh.new()
    bm.from_mesh(me)
    lim = math.radians(sharp_deg)
    for e in bm.edges:
        e.smooth = not (e.is_manifold and e.calc_face_angle(0.0) > lim)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    bpy.data.objects.remove(ob, do_unlink=True)
    return me


def instance(name, me, loc, rz=0.0, parent=None):
    ob = link(bpy.data.objects.new(name, me))
    ob.location = loc
    ob.rotation_euler = (0, 0, rz)
    if parent is not None:
        ob.parent = parent
    return ob


# ----------------------------------------------------------------------------------------------- capsule
def capsule_profile():
    """(y, radius) rings along the capsule axis: truncated points, long shoulders, a slight waist ridge."""
    h = CAP_L / 2
    return [(-h, 0.10), (-h + 0.30, CAP_R), (-0.05, CAP_R * 1.035), (0.05, CAP_R * 1.035),
            (h - 0.30, CAP_R), (h, 0.10)]


def bm_capsule(bm, scale=1.0):
    rings = []
    off = math.pi / SIDES          # a flat facet at the bottom
    for (y, r) in capsule_profile():
        ring = []
        for k in range(SIDES):
            a = off + 2 * math.pi * k / SIDES
            ring.append(bm.verts.new((r * scale * math.cos(a), y * scale, r * scale * math.sin(a))))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(SIDES):
            a, b = rings[i], rings[i + 1]
            bm.faces.new((a[k], a[(k + 1) % SIDES], b[(k + 1) % SIDES], b[k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def build_capsule_meshes(M):
    """Returns crystal mesh, cage mesh, hardware mesh (end collars, caps), all centred on the capsule axis."""
    cr = mesh_obj("crystal_src", lambda bm: bm_capsule(bm, 0.985), None, smooth=False)
    me_crystal = cr.data
    me_crystal.name = "capsule_crystal"
    for poly in me_crystal.polygons:
        poly.use_smooth = False
    bpy.data.objects.remove(cr, do_unlink=True)

    cage = mesh_obj("cage_src", lambda bm: bm_capsule(bm, 1.0), M["cage"])
    wf = cage.modifiers.new("wire", "WIREFRAME")
    wf.thickness = 0.026
    wf.use_even_offset = True
    wf.use_relative_offset = False
    wf.offset = 0.6
    wf.use_replace = True
    bv = cage.modifiers.new("bevel", "BEVEL")
    bv.width = 0.004
    bv.segments = 1
    bv.limit_method = "ANGLE"
    me_cage = bake(cage, "capsule_cage", 40.0)

    h = CAP_L / 2

    def hw(bm):
        for s in (-1, 1):
            # machined end collar + cap boss + coupling pin
            bm_cyl(bm, (0, s * (h - 0.01), 0), 0.15, 0.07, segs=SIDES, axis="Y", rot=math.pi / SIDES)
            bm_cyl(bm, (0, s * (h + 0.035), 0), 0.10, 0.05, segs=32, axis="Y")
            bm_cyl(bm, (0, s * (h + 0.075), 0), 0.045, 0.05, segs=24, axis="Y")
        # waist band
        bm_ring(bm, (0, 0, 0), CAP_R * 1.0, CAP_R * 1.075, 0.06, segs=SIDES, axis="Y", rot=math.pi / SIDES)
    hwo = mesh_obj("cap_hw_src", hw, M["machined"], bevel=0.004, segs=2)
    me_hw = bake(hwo, "capsule_hw", 35.0)
    return me_crystal, me_cage, me_hw


def build_carrier_mesh(M):
    """Carrier sled on four flanged wheels: deck plate, two padded saddles, wheel bogies, buffers."""
    def deck(bm):
        bm_box(bm, (0, 0, 0.29), (1.10, 1.46, 0.08))                       # deck
        for s in (-1, 1):
            bm_box(bm, (0, s * 0.42, 0.46), (0.62, 0.12, 0.26))            # saddle posts
            bm_box(bm, (0, s * 0.42, 0.355), (0.78, 0.20, 0.05))           # saddle feet
            bm_box(bm, (0, s * 0.80, 0.29), (0.50, 0.14, 0.06))            # buffer beam
            for x in (-0.18, 0.18):
                bm_cyl(bm, (x, s * 0.88, 0.29), 0.04, 0.08, segs=20, axis="Y")   # buffers
        for sx in (-1, 1):
            bm_box(bm, (sx * 0.50, 0, 0.205), (0.10, 1.36, 0.10))          # side frames
    d = mesh_obj("carrier_src", deck, M["paint_dark"], bevel=0.008, segs=2)
    me_deck = bake(d, "carrier_deck", 35.0)

    def wheels(bm):
        for sx in (-1, 1):
            for sy in (-1, 1):
                bm_cyl(bm, (sx * GAUGE / 2, sy * 0.52, 0.13), 0.10, 0.07, segs=32, axis="X")
                bm_cyl(bm, (sx * (GAUGE / 2 - 0.045), sy * 0.52, 0.13), 0.12, 0.018, segs=32, axis="X")  # flange
                bm_cyl(bm, (sx * (GAUGE / 2 + 0.05), sy * 0.52, 0.13), 0.045, 0.05, segs=16, axis="X")  # hub
    w = mesh_obj("wheels_src", wheels, M["machined"], bevel=0.004, segs=2)
    me_wheels = bake(w, "carrier_wheels", 35.0)

    def pads(bm):
        zt = CAP_Z - CAP_R * math.cos(math.pi / SIDES)
        for s in (-1, 1):
            bm_box(bm, (0, s * 0.42, zt - 0.018), (0.34, 0.15, 0.036))
            # angled pads on the next facets
            for sx in (-1, 1):
                bm_box(bm, (sx * 0.25, s * 0.42, zt + 0.06), (0.12, 0.15, 0.04), rz=0.0)
    pd = mesh_obj("pads_src", pads, M["rubber"], bevel=0.006, segs=2)
    me_pads = bake(pd, "carrier_pads", 35.0)
    return me_deck, me_wheels, me_pads


def place_capsule(i, y, mats, meshes, held=False):
    me_crystal, me_cage, me_hw, me_deck, me_wheels, me_pads = meshes
    g = link(bpy.data.objects.new(f"capsule_{i}", None))
    g.location = (0, y, 0)
    cr = instance(f"crystal_{i}", me_crystal, (0, 0, CAP_Z), parent=g)
    instance(f"cage_{i}", me_cage, (0, 0, CAP_Z), parent=g)
    instance(f"hw_{i}", me_hw, (0, 0, CAP_Z), parent=g)
    instance(f"deck_{i}", me_deck, (0, 0, 0), parent=g)
    instance(f"wheels_{i}", me_wheels, (0, 0, 0), parent=g)
    instance(f"pads_{i}", me_pads, (0, 0, 0), parent=g)
    # object-level material on the crystal: the held (static) capsule gets the gold core
    cr.material_slots[0].link = "OBJECT"
    cr.material_slots[0].material = mats["crystal_gold" if held else "crystal_cyan"]
    return g


# ----------------------------------------------------------------------------------------------- track
def build_track(M):
    def rails(bm):
        for sx in (-1, 1):
            x = sx * GAUGE / 2
            bm_box(bm, (x, GATE_Y - 9.0, 0.015), (0.07, 28.0, 0.05))           # rail head (top at 0.04)
            bm_box(bm, (x, GATE_Y - 9.0, -0.01), (0.16, 28.0, 0.012))          # base flange flush
    r = mesh_obj("rails", rails, M["rail"], bevel=0.006, segs=2)

    def channel(bm):
        for sx in (-1, 1):
            for d in (-0.11, 0.11):
                bm_box(bm, (sx * GAUGE / 2 + d, GATE_Y - 9.0, -0.002), (0.035, 28.0, 0.008))  # embed edge angles
    mesh_obj("rail_angles", channel, M["galv"], bevel=0.002, segs=1)

    # rail clips every 0.75 m
    def clips(bm):
        y = GATE_Y - 22.5
        while y < GATE_Y - 0.3:
            for sx in (-1, 1):
                for d in (-0.07, 0.07):
                    bm_box(bm, (sx * GAUGE / 2 + d, y, 0.003), (0.05, 0.09, 0.02))
                    bm_cyl(bm, (sx * GAUGE / 2 + d * 1.4, y, 0.012), 0.014, 0.018, segs=6)
            y += 0.75
    mesh_obj("rail_clips", clips, M["blacksteel"], bevel=0.003, segs=1)

    # centre trench cover plates between rails (segmented, with lifting holes)
    def plates(bm):
        y = GATE_Y - 22.5
        while y < GATE_Y - 0.2:
            bm_box(bm, (0, y + 0.74, -0.001), (0.62, 1.46, 0.012))
            y += 1.5
    mesh_obj("trench_plates", plates, M["plate"], bevel=0.004, segs=1)


# ----------------------------------------------------------------------------------------------- gate + wall
def build_gate(M):
    LW, LH, LT = 2.75, 7.2, 0.55           # leaf width, height, thickness
    gy = GATE_Y
    # wall: big slab with an opening 5.9 x 7.6 m
    W_OPEN, H_OPEN = 2 * LW + 0.4, LH + 0.4

    def wall(bm):
        bm_box(bm, (-(W_OPEN / 2 + 6.0), gy + 0.9, 6.0), (12.0, 1.2, 12.0))
        bm_box(bm, ((W_OPEN / 2 + 6.0), gy + 0.9, 6.0), (12.0, 1.2, 12.0))
        bm_box(bm, (0, gy + 0.9, H_OPEN + (12.0 - H_OPEN) / 2), (W_OPEN, 1.2, 12.0 - H_OPEN))
    wo = mesh_obj("wall", wall, M["wall"], bevel=0.02, segs=2)
    wo.location.y = 0.0

    # steel portal liner around the opening (jambs + head), with a deep reveal
    def portal(bm):
        t = 0.32
        for sx in (-1, 1):
            bm_box(bm, (sx * (W_OPEN / 2 + t / 2), gy + 0.20, H_OPEN / 2), (t, 0.55, H_OPEN))
            bm_box(bm, (sx * (W_OPEN / 2 + t + 0.06), gy + 0.26, H_OPEN / 2), (0.12, 0.44, H_OPEN + 0.6))
        bm_box(bm, (0, gy + 0.20, H_OPEN + t / 2), (W_OPEN + 2 * t, 0.55, t))
        bm_box(bm, (0, gy + 0.26, H_OPEN + t + 0.06), (W_OPEN + 2 * t + 0.24, 0.44, 0.12))
        # floor sill
        bm_box(bm, (0, gy + 0.10, 0.02), (W_OPEN + 0.6, 0.70, 0.04))
    mesh_obj("portal", portal, M["gate"], bevel=0.012, segs=2)

    # leaves: stacked machined panels with recessed seams, vertical stiffeners, edge frames
    def leaves(bm):
        for sx in (-1, 1):
            cx = sx * (LW / 2 + 0.012)
            # panel courses
            ncourse = 8
            ch = LH / ncourse
            for k in range(ncourse):
                z = 0.2 + ch * (k + 0.5)
                bm_box(bm, (cx, gy + 0.40, z), (LW - 0.02, LT - 0.06, ch - 0.035))
            # recessed backing (fills seams)
            bm_box(bm, (cx, gy + 0.48, 0.2 + LH / 2), (LW - 0.04, LT - 0.06, LH - 0.02))
            # heavy edge frames (outer stile, meeting stile, top and bottom rails)
            bm_box(bm, (cx + sx * (LW / 2 - 0.11), gy + 0.36, 0.2 + LH / 2), (0.22, LT, LH))
            bm_box(bm, (cx - sx * (LW / 2 - 0.09), gy + 0.36, 0.2 + LH / 2), (0.18, LT, LH))
            bm_box(bm, (cx, gy + 0.36, 0.2 + 0.11), (LW, LT, 0.22))
            bm_box(bm, (cx, gy + 0.36, 0.2 + LH - 0.11), (LW, LT, 0.22))
            # vertical stiffener ribs, proud of the face
            for fx in (-0.28, 0.28):
                bm_box(bm, (cx + fx * LW * 0.9 / 0.56 * 0.5, gy + 0.08, 0.2 + LH / 2), (0.10, 0.10, LH - 0.44))
    mesh_obj("leaves", leaves, M["gate"], bevel=0.008, segs=2)

    # bolts along the stiffeners and frames (shared mesh)
    def bolts(bm):
        for sx in (-1, 1):
            cx = sx * (LW / 2 + 0.012)
            xs = [cx + sx * (LW / 2 - 0.11), cx - sx * (LW / 2 - 0.09)]
            for x in xs:
                for k in range(15):
                    z = 0.55 + k * (LH - 0.7) / 14
                    bm_cyl(bm, (x, gy + 0.105, z), 0.028, 0.03, segs=6, axis="Y")
            for fx in (-0.28, 0.28):
                x = cx + fx * LW * 0.9 / 0.56 * 0.5
                for k in range(12):
                    z = 0.7 + k * (LH - 1.1) / 11
                    bm_cyl(bm, (x, gy + 0.02, z), 0.022, 0.025, segs=6, axis="Y")
    mesh_obj("bolts", bolts, M["blacksteel"], bevel=0.003, segs=1)

    # hinges: big knuckles on the outer edges
    def hinges(bm):
        for sx in (-1, 1):
            x = sx * (W_OPEN / 2 - 0.02)
            for z in (1.0, 3.9, 6.6):
                bm_cyl(bm, (x, gy + 0.06, z), 0.13, 0.7, segs=24)
                bm_cyl(bm, (x, gy + 0.06, z), 0.15, 0.08, segs=24)
    mesh_obj("hinges", hinges, M["gate"], bevel=0.01, segs=2)

    # lock hub across the seam: back plate, outer bezel, seal ring groove, inner boss, 4 locking bars
    HZ = 3.8
    hub_c = (0, gy - 0.02, HZ)

    def hub(bm):
        bm_cyl(bm, (0, gy + 0.01, HZ), 0.98, 0.16, segs=96, axis="Y")
        bm_ring(bm, (0, gy - 0.12, HZ), 0.80, 0.94, 0.14, segs=96, axis="Y")
        bm_cyl(bm, (0, gy - 0.10, HZ), 0.56, 0.20, segs=96, axis="Y")
        bm_cyl(bm, (0, gy - 0.22, HZ), 0.34, 0.10, segs=64, axis="Y")
        bm_cyl(bm, (0, gy - 0.28, HZ), 0.14, 0.06, segs=48, axis="Y")
        # four radial locking dogs at the diagonals, thrown out across both leaves, each in a keeper block
        for k in range(4):
            ang = math.pi / 4 + k * math.pi / 2
            ca, sa = math.cos(ang), math.sin(ang)
            mt = Matrix.Translation((1.12 * ca, gy - 0.06, HZ + 1.12 * sa)) @ Matrix.Rotation(-ang, 4, "Y") @ \
                Matrix.Diagonal((0.42, 0.14, 0.20, 1))
            bmesh.ops.create_cube(bm, size=1.0, matrix=mt)
            mt = Matrix.Translation((1.36 * ca, gy - 0.02, HZ + 1.36 * sa)) @ Matrix.Rotation(-ang, 4, "Y") @ \
                Matrix.Diagonal((0.16, 0.20, 0.36, 1))
            bmesh.ops.create_cube(bm, size=1.0, matrix=mt)
        # meeting-stile cover strip along the seam above and below the hub
        bm_box(bm, (0, gy + 0.05, (0.25 + HZ - 1.0) / 2), (0.16, 0.10, HZ - 1.0 - 0.25))
        bm_box(bm, (0, gy + 0.05, (HZ + 1.0 + 7.35) / 2), (0.16, 0.10, 7.35 - HZ - 1.0))
    mesh_obj("hub", hub, M["machined_dark"], bevel=0.008, segs=2)

    def hub_bolts(bm):
        for k in range(24):
            a = 2 * math.pi * (k + 0.5) / 24
            bm_cyl(bm, (0.87 * math.cos(a), gy - 0.205, HZ + 0.87 * math.sin(a)), 0.024, 0.03, segs=6, axis="Y")
        for k in range(12):
            a = 2 * math.pi * k / 12
            bm_cyl(bm, (0.46 * math.cos(a), gy - 0.21, HZ + 0.46 * math.sin(a)), 0.022, 0.03, segs=6, axis="Y")
    mesh_obj("hub_bolts", hub_bolts, M["blacksteel"], bevel=0.003, segs=1)

    # amber seal: a recessed light ring between bezel and boss, behind a frosted lens ring
    seal = mesh_obj("seal_ring", lambda bm: bm_ring(bm, (0, gy - 0.165, HZ), 0.60, 0.78, 0.03, segs=96, axis="Y"),
                    M["seal"])
    # beacons in the portal head corners (enclosed lenses)
    def beacons(bm):
        for sx in (-1, 1):
            bm_cyl(bm, (sx * (W_OPEN / 2 - 0.25), gy - 0.12, H_OPEN - 0.30), 0.09, 0.12, segs=32, axis="Y")
    mesh_obj("beacons", beacons, M["beacon"], bevel=0.01, segs=2)

    def beacon_housing(bm):
        for sx in (-1, 1):
            bm_ring(bm, (sx * (W_OPEN / 2 - 0.25), gy - 0.12, H_OPEN - 0.30), 0.09, 0.13, 0.16, segs=32, axis="Y")
            bm_box(bm, (sx * (W_OPEN / 2 - 0.25), gy - 0.02, H_OPEN - 0.30), (0.34, 0.08, 0.34))
    mesh_obj("beacon_housing", beacon_housing, M["paint_dark"], bevel=0.006, segs=2)

    # guide bollards at the gate approach (steel posts with a sleeve)
    def bollards(bm):
        for sx in (-1, 1):
            for y in (gy - 0.9, gy - 2.7):
                bm_cyl(bm, (sx * 2.2, y, 0.55), 0.10, 1.1, segs=32)
                bm_cyl(bm, (sx * 2.2, y, 1.12), 0.10, 0.04, segs=32, r2=0.07)
    mesh_obj("bollards", bollards, M["machined_dark"], bevel=0.006, segs=2)
    return seal, HZ


def build_hall(M):
    """Floor, side walls, ceiling trusses with linear high-bays, wall details (conduits, cable tray, boxes)."""
    mesh_obj("floor", lambda bm: bm_box(bm, (0, 5.0, -0.1), (30.0, 40.0, 0.2)), M["floor"])

    # side walls: precast ribbed panels
    def side(bm):
        for sx in (-1, 1):
            x = sx * 8.5
            bm_box(bm, (x + sx * 0.2, 2.0, 6.0), (0.4, 26.0, 12.0))
            for k in range(14):
                bm_box(bm, (x - sx * 0.08, -10.0 + k * 1.75 + 0.9, 6.0), (0.16, 0.22, 12.0))
    mesh_obj("side_walls", side, M["wall_side"], bevel=0.01, segs=1)

    # left wall details: cable tray, conduits, junction boxes, azure wall-washer fixtures
    def tray(bm):
        bm_box(bm, (-8.2, 2.0, 4.6), (0.30, 24.0, 0.02))
        for sz in (-1, 1):
            pass
        bm_box(bm, (-8.06, 2.0, 4.66), (0.02, 24.0, 0.12))
        for k in range(24):
            bm_box(bm, (-8.25, -10.0 + k, 4.55), (0.40, 0.04, 0.04))
    mesh_obj("tray", tray, M["galv"], bevel=0.003, segs=1)

    def conduits(bm):
        for i, z in enumerate((3.6, 3.75, 3.9)):
            bm_cyl(bm, (-8.22, 2.0, z), 0.025, 24.0, segs=12, axis="Y")
        for k in range(6):
            bm_box(bm, (-8.2, -6.0 + k * 3.2, 3.2), (0.12, 0.30, 0.40))
    mesh_obj("conduits", conduits, M["galv"], bevel=0.004, segs=1)

    def washers(bm):
        for k in range(5):
            bm_box(bm, (-8.1, -4.0 + k * 3.5, 6.2), (0.16, 1.2, 0.10))
    mesh_obj("washer_housings", washers, M["paint_dark"], bevel=0.01, segs=1)

    # ceiling trusses at 9 m with linear high-bay fixtures
    def trusses(bm):
        for k in range(7):
            y = -4.0 + k * 3.0
            bm_box(bm, (0, y, 9.6), (17.0, 0.12, 0.30))
            bm_box(bm, (0, y, 8.9), (17.0, 0.10, 0.10))
            for j in range(18):
                x = -8.0 + j * 0.94
                mt = Matrix.Translation((x, y, 9.25)) @ Matrix.Rotation(0.75 if j % 2 else -0.75, 4, "Y") @ \
                    Matrix.Diagonal((0.05, 0.05, 0.92, 1))
                bmesh.ops.create_cube(bm, size=1.0, matrix=mt)
        bm_box(bm, (0, 6.0, 10.2), (17.0, 26.0, 0.2))
    mesh_obj("trusses", trusses, M["paint_dark"], bevel=0.0, segs=1)

    def highbays(bm):
        for k in range(6):
            y = -2.5 + k * 3.0
            for x in (-2.8, 2.8):
                bm_box(bm, (x, y, 8.6), (0.22, 1.4, 0.08))
    mesh_obj("highbay_housings", highbays, M["alu_dark"], bevel=0.01, segs=1)

    def hb_lens(bm):
        for k in range(6):
            y = -2.5 + k * 3.0
            for x in (-2.8, 2.8):
                bm_box(bm, (x, y, 8.555), (0.16, 1.3, 0.01))
    mesh_obj("highbay_lens", hb_lens, M["hb_lens"])


def build_scanner(M):
    """Inspection gantry around the held capsule: two portal arches, two top guide rails, and a sliding scan collar
    (octagonal ring with a gold emitting inner band) hung from a carriage. Returns the collar root empty."""
    y0, y1 = LEAD_Y - 1.15, LEAD_Y + 1.15
    W = 1.05            # half width between columns
    TOP = 2.15

    def arches(bm):
        for y in (y0, y1):
            bm_box(bm, (-W, y, TOP / 2), (0.20, 0.24, TOP))                     # column (far side only)
            bm_box(bm, (-W, y, 0.03), (0.42, 0.46, 0.06))                       # base plate
            bm_box(bm, (-W - 0.12, y, 0.40), (0.04, 0.16, 0.50))                # gusset
            bm_box(bm, (-0.05, y, TOP + 0.11), (2 * W + 0.10, 0.22, 0.22))      # cantilever beam
            bm_box(bm, (W * 0.55, y, TOP - 0.08), (0.08, 0.18, 0.18))           # beam end block
        for sx in (-1, 1):                                                      # guide rails
            bm_box(bm, (sx * 0.42, LEAD_Y, TOP - 0.02), (0.08, y1 - y0 + 0.22, 0.10))
    mesh_obj("scanner_frame", arches, M["enamel"], bevel=0.01, segs=2)

    def frame_bolts(bm):
        for y in (y0, y1):
            for sx in (-1, 1):
                if sx > 0:
                    continue
                for dx in (-0.15, 0.15):
                    for dy in (-0.17, 0.17):
                        bm_cyl(bm, (sx * W + dx, y + dy, 0.065), 0.018, 0.02, segs=6)
    mesh_obj("scanner_bolts", frame_bolts, M["blacksteel"])

    # cable chain on top (dark)
    mesh_obj("scanner_chain", lambda bm: bm_box(bm, (0.0, LEAD_Y - 0.3, TOP + 0.28), (0.14, 1.9, 0.06)),
             M["rubber"], bevel=0.01, segs=1)

    root = link(bpy.data.objects.new("collar", None))
    R_IN, R_OUT = 0.60, 0.70
    rot = math.pi / SIDES

    def collar(bm):
        bm_ring(bm, (0, 0, CAP_Z), R_IN, R_OUT, 0.11, segs=SIDES, axis="Y", rot=rot)
        bm_ring(bm, (0, 0, CAP_Z), R_OUT - 0.01, R_OUT + 0.03, 0.05, segs=SIDES, axis="Y", rot=rot)
        for sx in (-1, 1):                     # hangers up to the carriage
            bm_box(bm, (sx * 0.42, 0, (CAP_Z + R_OUT * 0.92 + TOP - 0.08) / 2), (0.06, 0.10, TOP - 0.08 - CAP_Z - R_OUT * 0.92))
            bm_box(bm, (sx * 0.42, 0, TOP - 0.10), (0.14, 0.26, 0.06))        # carriage blocks
        bm_box(bm, (0, 0, TOP - 0.13), (0.92, 0.18, 0.05))                    # carriage beam
    mesh_obj("collar_body", collar, M["enamel"], bevel=0.006, segs=2, parent=root)
    band = mesh_obj("collar_band", lambda bm: bm_ring(bm, (0, 0, CAP_Z), R_IN - 0.012, R_IN + 0.001, 0.05,
                                                       segs=SIDES, axis="Y", rot=rot), M["gold_emit"], parent=root)
    # gold lights riding on the collar, aimed into the capsule from above-left and above-right
    lights = []
    for sx in (-1, 1):
        ld = bpy.data.lights.new(f"collar_gold_{sx}", "AREA")
        ld.shape = "RECTANGLE"
        ld.size = 0.28
        ld.size_y = 0.06
        ld.color = GOLD
        ld.energy = 36.0
        ld.spread = math.radians(70)
        ob = link(bpy.data.objects.new(f"collar_gold_{sx}", ld))
        p = Vector((sx * 0.48, 0, CAP_Z + 0.42))
        ob.location = p
        ob.rotation_euler = (Vector((0, 0, CAP_Z)) - p).to_track_quat("-Z", "Y").to_euler()
        ob.visible_camera = False
        ob.parent = root
        lights.append(ob)
    # under-light inside the ring (lights the carrier and floor gold)
    ld = bpy.data.lights.new("collar_gold_low", "AREA")
    ld.size = 0.4
    ld.size_y = 0.06
    ld.shape = "RECTANGLE"
    ld.color = GOLD
    ld.energy = 14.0
    ob = link(bpy.data.objects.new("collar_gold_low", ld))
    ob.location = (0, 0, CAP_Z - 0.50)
    ob.rotation_euler = (0, 0, 0)
    ob.rotation_euler = (math.pi, 0, 0)
    ob.visible_camera = False
    ob.parent = root
    return root


# ----------------------------------------------------------------------------------------------- lights
def area(name, loc, target, size, color, energy, size_y=None, spread=180.0, glossy=True):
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
    ob.visible_camera = False
    ob.visible_glossy = glossy
    return ob


def spot(name, loc, target, color, energy, size_deg, blend, soft, glossy=True):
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
    so.visible_glossy = glossy
    return so


def point(name, loc, color, energy, soft):
    pd = bpy.data.lights.new(name, "POINT")
    pd.color = color
    pd.energy = energy
    pd.shadow_soft_size = soft
    po = link(bpy.data.objects.new(name, pd))
    po.location = loc
    po.visible_camera = False
    return po


# ----------------------------------------------------------------------------------------------- scene
def build_scene(preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene

    M = {}
    M["floor"] = mat_concrete_floor()
    M["wall"] = mat_concrete_wall()
    M["wall_side"] = mat_simple("wall_precast", (0.075, 0.075, 0.082), 0.8, noise_bump=0.3, smudges=0.1, scale=0.2)
    M["gate"] = mat_gate_steel()
    M["machined"] = mat_simple("machined_steel", (0.55, 0.55, 0.56), 0.22, metallic=1.0, noise_bump=0.3,
                               smudges=0.14, scale=1.0)
    M["machined_dark"] = mat_simple("hub_steel", (0.30, 0.30, 0.31), 0.26, metallic=1.0, noise_bump=0.3,
                                    smudges=0.16, scale=0.8)
    M["blacksteel"] = mat_simple("black_oxide", (0.04, 0.04, 0.045), 0.35, metallic=1.0, noise_bump=0.3)
    M["rail"] = mat_simple("rail_steel", (0.42, 0.42, 0.43), 0.18, metallic=1.0, noise_bump=0.4, smudges=0.2,
                           scale=0.6)
    M["galv"] = mat_simple("galvanised", (0.38, 0.39, 0.40), 0.42, metallic=1.0, noise_bump=0.3, smudges=0.12,
                           scale=0.5)
    M["plate"] = mat_simple("cover_plate", (0.16, 0.16, 0.17), 0.38, metallic=1.0, noise_bump=0.5, smudges=0.2,
                            scale=0.5)
    M["paint_dark"] = mat_simple("paint_graphite", (0.030, 0.031, 0.036), 0.45, coat=0.15, noise_bump=0.2,
                                 smudges=0.15, scale=0.8)
    M["enamel"] = mat_simple("enamel_grey", (0.16, 0.165, 0.175), 0.32, coat=0.3, noise_bump=0.15, smudges=0.14,
                             scale=0.8)
    M["alu_dark"] = mat_simple("alu_dark", (0.10, 0.10, 0.11), 0.35, metallic=1.0)
    M["rubber"] = mat_simple("rubber", (0.015, 0.015, 0.016), 0.7)
    M["cage"] = mat_simple("cage_steel", (0.58, 0.58, 0.60), 0.20, metallic=1.0, noise_bump=0.2, smudges=0.12,
                           scale=1.5)
    M["crystal_cyan"] = mat_crystal("crystal_cyan", mixc(CYAN, AZURE, 0.12), 10.0, 0.016)
    M["crystal_gold"] = mat_crystal("crystal_gold", mixc(GOLD, (1.0, 0.85, 0.55), 0.15), 9.0, 0.016)
    M["seal"] = mat_emit("seal_amber", mixc(AMBER, (1.0, 0.72, 0.20), 0.30), 2.2, diffuse=(0.5, 0.35, 0.15))
    M["beacon"] = mat_emit("beacon_amber", AMBER, 5.0, diffuse=(0.5, 0.35, 0.15))
    M["gold_emit"] = mat_emit("collar_gold", mixc(GOLD, (1, 0.9, 0.7), 0.2), 18.0, diffuse=(0.5, 0.42, 0.2))
    M["hb_lens"] = mat_emit("highbay_lens", COOL, 6.0, diffuse=(0.6, 0.6, 0.6))
    M["washer"] = mat_emit("washer_lens", AZURE, 8.0)

    build_hall(M)
    build_track(M)
    seal, HZ = build_gate(M)

    me_crystal, me_cage, me_hw = build_capsule_meshes(M)
    me_crystal.materials.append(M["crystal_cyan"])
    me_deck, me_wheels, me_pads = build_carrier_mesh(M)
    meshes = (me_crystal, me_cage, me_hw, me_deck, me_wheels, me_pads)
    place_capsule(0, LEAD_Y, M, meshes, held=True)
    for i in range(1, NQUEUE + 1):
        y = LEAD_Y - 0.20 - i * QUEUE_SPACING
        place_capsule(i, y, M, meshes, held=False)
        # cyan spill from the capsule's own glow onto its carrier and the floor
        area(f"cap_spill_{i}", (0, y, CAP_Z - 0.40), (0, y, 0), 0.9, mixc(CYAN, AZURE, 0.15), 14.0, size_y=0.5,
             glossy=False)

    collar = build_scanner(M)
    for f in range(0, PERIOD + 2):
        collar.location = (0, collar_y(f), 0)
        collar.keyframe_insert("location", frame=f)

    # --------------------------------------------------------------------------------------- lights
    # gold inspection wash from the gantry head onto the held capsule (fixed)
    spot("scan_gold_key", (0.6, LEAD_Y - 0.4, 3.4), (0, LEAD_Y, CAP_Z), GOLD, 260.0, 34.0, 0.7, 0.15)
    # amber seal light onto the floor and the held capsule's nose (breathing)
    seal_light = area("seal_wash", (0, GATE_Y - 0.35, HZ), (0, GATE_Y - 6.0, 0.0), 1.4, AMBER, 220.0, spread=110.0,
                      glossy=False)
    # cool wall-washer grazing down the gate face (reveals the panel courses and ribs)
    area("gate_graze", (0, GATE_Y - 1.2, 8.6), (0, GATE_Y, 2.0), 6.0, COOL, 420.0, size_y=0.25, spread=60.0)
    # overhead high-bay pools along the queue (cool), soft
    for k in range(3):
        y = 2.5 + k * 3.0
        area(f"highbay_{k}", (0.8, y, 8.5), (0.3, y, 0.0), 1.4, COOL, 260.0, size_y=0.25, spread=90.0)
    # azure wall-wash from the left wall fixtures (background colour, not on the capsules' glass)
    for k in range(4):
        area(f"wash_{k}", (-8.0, -2.5 + k * 3.5, 6.1), (-8.4, -2.5 + k * 3.5, 0.0), 1.2, AZURE, 90.0, size_y=0.12,
             spread=100.0, glossy=False)
    # floor uplights grazing the board-formed wall either side of the portal (azure / cool)
    def upl(bm):
        for x in (-6.2, -8.8, -11.4, 6.2, 8.8):
            bm_box(bm, (x, GATE_Y + 0.17, 0.05), (1.1, 0.16, 0.10))
    mesh_obj("uplight_housings", upl, M["paint_dark"], bevel=0.01, segs=1)
    mesh_obj("uplight_lens", lambda bm: [bm_box(bm, (x, GATE_Y + 0.17, 0.101), (1.0, 0.08, 0.004))
                                         for x in (-6.2, -8.8, -11.4, 6.2, 8.8)], M["washer"])
    for k, x in enumerate((-6.2, -8.8, -11.4, 6.2, 8.8)):
        col = mixc(AZURE, COOL, 0.35) if k % 2 == 0 else mixc(AZURE, (0.55, 0.45, 1.0), 0.5)
        area(f"uplight_{k}", (x, GATE_Y + 0.12, 0.14), (x, GATE_Y + 0.55, 6.0), 1.0, col, 70.0, size_y=0.06,
             spread=55.0, glossy=False)
    # faint indigo fill from camera side
    area("fill", (5.0, 1.0, 3.0), (0, 10, 1.0), 4.0, (0.45, 0.42, 1.0), 40.0, glossy=False)

    for f in range(0, PERIOD + 2):
        s = seal_level(f)
        seal.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.2 * s
        seal.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].keyframe_insert(
            "default_value", frame=f)
        seal_light.data.energy = 220.0 * s
        seal_light.data.keyframe_insert("energy", frame=f)

    w = bpy.data.worlds.new("world")
    scn.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.010, 0.008, 0.028, 1)
    bg.inputs[1].default_value = 1.0
    w.mist_settings.start = 2.0
    w.mist_settings.depth = 22.0
    w.mist_settings.falloff = "QUADRATIC"

    # --------------------------------------------------------------------------------------- camera
    cam_d = bpy.data.cameras.new("cam")
    cam_d.lens = LENS
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.05
    cam_d.clip_end = 80.0
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = FSTOP
    cam_d.dof.aperture_blades = 7
    cam_d.dof.aperture_rotation = math.radians(10)
    cam = link(bpy.data.objects.new("camera", cam_d))
    scn.camera = cam
    aim = link(bpy.data.objects.new("aim", None))
    aim.location = AIM
    focus = link(bpy.data.objects.new("focus", None))
    focus.location = (0.25, LEAD_Y - 0.5, CAP_Z + 0.2)
    cam_d.dof.focus_object = focus
    tr = cam.constraints.new("TRACK_TO")
    tr.target = aim
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    for f in range(0, PERIOD + 2):
        cam.location = cam_pos(f)
        cam.keyframe_insert("location", frame=f)
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if ad and ad.action:
            pass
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
    c.adaptive_threshold = 0.1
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
    c.glossy_bounces = 1
    c.transmission_bounces = 0
    c.transparent_max_bounces = 2
    c.volume_bounces = 0
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 3.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.use_animated_seed = False
    c.seed = 31
    c.use_light_tree = False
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
        mf = N("ShaderNodeMath"); mf.operation = "MULTIPLY"; mf.inputs[1].default_value = 0.30
        L(rl.outputs["Mist"], mf.inputs[0])
        L(mf.outputs[0], haze.inputs[0])
        L(rl.outputs["Image"], haze.inputs[6])
        haze.inputs[7].default_value = (0.040, 0.030, 0.105, 1)
        lens = N("CompositorNodeLensdist")
        lens.inputs["Distortion"].default_value = 0.0
        lens.inputs["Dispersion"].default_value = 0.010
        lens.inputs["Fit"].default_value = False
        L(haze.outputs[2], lens.inputs["Image"])
        cb = N("CompositorNodeColorBalance")
        cb.inputs["Factor"].default_value = 1.0
        cb.inputs[4].default_value = (0.985, 0.985, 1.03, 1)
        cb.inputs[6].default_value = (1.0, 1.0, 1.0, 1)
        cb.inputs[8].default_value = (1.025, 1.0, 0.98, 1)
        L(lens.outputs[0], cb.inputs["Image"])
        L(cb.outputs[0], out.inputs[0])
        scn.compositing_node_group = ng
        scn.render.use_compositing = True
    except Exception as e:
        print("compositor setup skipped:", e)


def vignette(path, strength=0.30):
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
