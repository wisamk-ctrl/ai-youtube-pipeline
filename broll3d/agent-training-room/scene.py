#!/usr/bin/env python3
"""agent-training-room: trainees at laptops seen from behind, glowing agent graph above desks.

A modern training room in the evening. Rows of training tables with people seen only from behind,
laptop screens glowing with abstract node diagrams, a large instructor display at the front with an
abstract diagram, dusk city through the front glazing, and above the desks a softly glowing holographic
node graph of an AI agent (gold core node, cyan hubs, thin light paths) that slowly turns while
light pulses travel inward along its paths.

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Everything is built from nothing in code (Blender 5.3 bpy, Cycles CPU). 30 fps, 300-frame seamless loop:
the graph is 3-fold symmetric and turns exactly 120 degrees per loop; pulses, glows and the camera move
run whole cycles of the loop.
"""
import argparse
import math
import os
import sys
import time

import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

FPS = 30
NF = 300
HERE = os.path.dirname(os.path.abspath(__file__))
TAG = '[agent-training-room]'

# ----------------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------------
def s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexl(h, a=1.0):
    h = h.lstrip('#')
    return tuple(s2l(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)) + (a,)


def hexs(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def kelvin(t):
    """Approximate linear RGB of a blackbody (normalised)."""
    t = t / 100.0
    if t <= 66:
        r = 255
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * ((t - 60) ** -0.1332047592)
        g = 288.1221695283 * ((t - 60) ** -0.0755148492)
        b = 255
    c = [s2l(min(max(v, 0), 255) / 255.0) for v in (r, g, b)]
    m = max(c)
    return tuple(v / m for v in c)


def link(nt, a, b):
    nt.links.new(a, b)


def sock(nt, node_in, v):
    if isinstance(v, (int, float)):
        node_in.default_value = v
    elif isinstance(v, tuple):
        node_in.default_value = v
    else:
        nt.links.new(v, node_in)


def MATH(nt, op, a, b=None, c=None, clamp=False):
    n = nt.nodes.new('ShaderNodeMath')
    n.operation = op
    n.use_clamp = clamp
    for i, v in enumerate((a, b, c)):
        if v is not None:
            sock(nt, n.inputs[i], v)
    return n.outputs[0]


def MIXC(nt, fac, a, b):
    n = nt.nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    sock(nt, n.inputs[0], fac)
    sock(nt, n.inputs[6], a)
    sock(nt, n.inputs[7], b)
    return n.outputs[2]


def SEP(nt, v):
    n = nt.nodes.new('ShaderNodeSeparateXYZ')
    link(nt, v, n.inputs[0])
    return n.outputs


def COMB(nt, x, y, z):
    n = nt.nodes.new('ShaderNodeCombineXYZ')
    for i, v in enumerate((x, y, z)):
        sock(nt, n.inputs[i], v)
    return n.outputs[0]


def NOISE(nt, vec, scale, detail=4.0, rough=0.55, dist=0.0):
    n = nt.nodes.new('ShaderNodeTexNoise')
    if vec is not None:
        link(nt, vec, n.inputs['Vector'])
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    n.inputs['Distortion'].default_value = dist
    return n.outputs


def RAMP(nt, fac, stops, interp='LINEAR'):
    n = nt.nodes.new('ShaderNodeValToRGB')
    n.color_ramp.interpolation = interp
    els = n.color_ramp.elements
    while len(els) > 1:
        els.remove(els[-1])
    els[0].position = stops[0][0]
    els[0].color = stops[0][1]
    for p, c in stops[1:]:
        e = els.new(p)
        e.color = c
    sock(nt, n.inputs[0], fac)
    return n.outputs[0]


def BUMP(nt, height, strength, distance=1.0, normal=None):
    n = nt.nodes.new('ShaderNodeBump')
    n.inputs['Strength'].default_value = strength
    n.inputs['Distance'].default_value = distance
    link(nt, height, n.inputs['Height'])
    if normal is not None:
        link(nt, normal, n.inputs['Normal'])
    return n.outputs[0]


def new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out


def principled(nt, **kw):
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    for k, v in kw.items():
        sock(nt, b.inputs[k], v)
    return b


def simple_mat(name, base, rough=0.5, metal=0.0, **kw):
    m, nt, out = new_mat(name)
    b = principled(nt, **{'Base Color': base, 'Roughness': rough, 'Metallic': metal}, **kw)
    link(nt, b.outputs[0], out.inputs[0])
    return m


def geo_pos(nt):
    return nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']


def obj_coords(nt):
    return nt.nodes.new('ShaderNodeTexCoord').outputs['Object']


# ----------------------------------------------------------------------------------------------
# mesh helpers
# ----------------------------------------------------------------------------------------------
def link_obj(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def obj_from_bm(name, bm, mat=None, parent=None, smooth=False):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.shade_smooth()
    ob = link_obj(bpy.data.objects.new(name, me))
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for mm in mat:
                me.materials.append(mm)
        else:
            me.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def bevel(ob, w, seg=3):
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = w
    m.segments = seg
    m.limit_method = 'ANGLE'
    m.harden_normals = True
    ob.data.shade_smooth()
    return ob


def box(name, size, loc, mat, parent=None, bev=0.003, rot=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    ob = obj_from_bm(name, bm, mat, parent)
    ob.location = loc
    ob.rotation_euler = rot
    if bev > 0:
        bevel(ob, bev)
    return ob


def cyl(name, r, h, loc, mat, parent=None, seg=40, r2=None, caps=True, rot=(0, 0, 0), bev=0.0, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=seg, radius1=r,
                          radius2=r if r2 is None else r2, depth=h)
    ob = obj_from_bm(name, bm, mat, parent, smooth=smooth)
    ob.location = loc
    ob.rotation_euler = rot
    if bev > 0:
        bevel(ob, bev)
    return ob


def sphere(name, radii, loc, mat, parent=None, rot=(0, 0, 0), seg=32):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * radii[0], v.co.y * radii[1], v.co.z * radii[2]))
    ob = obj_from_bm(name, bm, mat, parent, smooth=True)
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def plane(name, w, h, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Plane in local XY with UVs, w along x, h along y."""
    bm = bmesh.new()
    bm.loops.layers.uv.new('UVMap')
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5, calc_uvs=True)
    for v in bm.verts:
        v.co = Vector((v.co.x * w, v.co.y * h, 0))
    ob = obj_from_bm(name, bm, mat, parent)
    ob.location = loc
    ob.rotation_euler = rot
    return ob


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    e = link_obj(bpy.data.objects.new(name, None))
    e.location = loc
    e.rotation_euler = rot
    if parent is not None:
        e.parent = parent
    return e


def bm_ellip(bm, c, r, rot=None):
    M = Matrix.Translation(Vector(c))
    if rot is not None:
        M = M @ rot.to_4x4()
    M = M @ Matrix.Diagonal((r[0], r[1], r[2], 1.0))
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0, matrix=M)


def bm_capsule(bm, p0, p1, r0, r1):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    M = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=r0, radius2=r1,
                          depth=d.length, matrix=M)
    bm_ellip(bm, p0, (r0, r0, r0))
    bm_ellip(bm, p1, (r1, r1, r1))


def bm_torus(bm, c, R, r, rot=None, n1=32, n2=10):
    M = Matrix.Translation(Vector(c))
    if rot is not None:
        M = M @ rot.to_4x4()
    verts = []
    for i in range(n1):
        a = 2 * math.pi * i / n1
        ring = []
        for j in range(n2):
            b = 2 * math.pi * j / n2
            p = Vector(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b)))
            ring.append(bm.verts.new(M @ p))
        verts.append(ring)
    for i in range(n1):
        for j in range(n2):
            a, b = verts[i][j], verts[(i + 1) % n1][j]
            c2, d = verts[(i + 1) % n1][(j + 1) % n2], verts[i][(j + 1) % n2]
            bm.faces.new((a, b, c2, d))


def remeshed(name, bm, mat, parent, voxel=0.011, smooth_iter=6):
    ob = obj_from_bm(name, bm, mat, parent)
    m = ob.modifiers.new('remesh', 'REMESH')
    m.mode = 'VOXEL'
    m.voxel_size = voxel
    m.use_smooth_shade = True
    s = ob.modifiers.new('smooth', 'SMOOTH')
    s.factor = 0.7
    s.iterations = smooth_iter
    return ob


# ----------------------------------------------------------------------------------------------
# 2D UI drawing (numpy) for the screens: shapes only, no text
# ----------------------------------------------------------------------------------------------
class Canvas:
    def __init__(self, w, h, top, bot):
        self.w, self.h = w, h
        t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
        self.img = (top[None, None, :] * (1 - t) + bot[None, None, :] * t) * np.ones((h, w, 3), np.float32)
        self.clip = (0, 0, w, h)

    def _region(self, x0, y0, x1, y1):
        cx0, cy0, cx1, cy1 = self.clip
        xa = int(max(math.floor(x0), cx0, 0))
        ya = int(max(math.floor(y0), cy0, 0))
        xb = int(min(math.ceil(x1), cx1, self.w))
        yb = int(min(math.ceil(y1), cy1, self.h))
        if xb <= xa or yb <= ya:
            return None
        yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float32)
        return xa, ya, xb, yb, xx + 0.5, yy + 0.5

    def _blend(self, reg, a, col):
        xa, ya, xb, yb = reg[:4]
        a = a[..., None]
        dst = self.img[ya:yb, xa:xb]
        self.img[ya:yb, xa:xb] = dst * (1 - a) + col * a

    @staticmethod
    def _sdf_rr(xx, yy, x, y, w, h, r):
        cx, cy = x + w / 2, y + h / 2
        r = min(r, w / 2, h / 2)
        qx = np.abs(xx - cx) - (w / 2 - r)
        qy = np.abs(yy - cy) - (h / 2 - r)
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r

    def rr(self, x, y, w, h, r, col, a=1.0, col2=None):
        if a <= 0.002 or w <= 0 or h <= 0:
            return
        reg = self._region(x - 1, y - 1, x + w + 1, y + h + 1)
        if reg is None:
            return
        xx, yy = reg[4], reg[5]
        d = self._sdf_rr(xx, yy, x, y, w, h, r)
        al = np.clip(0.5 - d, 0, 1) * a
        if col2 is None:
            c = col
        else:
            t = np.clip((yy - y) / max(h, 1), 0, 1)[..., None]
            c = col * (1 - t) + col2 * t
        self._blend(reg, al, c)

    def glow(self, x, y, w, h, r, col, a, soft):
        if a <= 0.002:
            return
        reg = self._region(x - soft * 3, y - soft * 3, x + w + soft * 3, y + h + soft * 3)
        if reg is None:
            return
        d = self._sdf_rr(reg[4], reg[5], x, y, w, h, r)
        al = np.exp(-np.maximum(d, 0) / soft) * a
        self._blend(reg, al, col)

    def arc(self, cx, cy, ro, ri, a0, a1, col, a=1.0):
        reg = self._region(cx - ro - 1, cy - ro - 1, cx + ro + 1, cy + ro + 1)
        if reg is None:
            return
        dx, dy = reg[4] - cx, reg[5] - cy
        rr_ = np.hypot(dx, dy)
        al = np.clip(ro - rr_ + 0.5, 0, 1) * np.clip(rr_ - ri + 0.5, 0, 1)
        if a1 - a0 < 2 * math.pi - 1e-3:
            ang = (np.arctan2(dx, -dy)) % (2 * math.pi)   # 0 at 12 o'clock, clockwise
            m = ((ang - a0) % (2 * math.pi)) <= (a1 - a0)
            al = al * m
        self._blend(reg, al * a, col)

    def poly(self, pts, col, a=1.0):
        """Convex polygon, any winding, anti-aliased."""
        pts = np.array(pts, np.float32)
        x0, y0 = pts.min(0)
        x1, y1 = pts.max(0)
        reg = self._region(x0 - 1, y0 - 1, x1 + 1, y1 + 1)
        if reg is None:
            return
        xx, yy = reg[4], reg[5]
        area = 0.0
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            area += p[0] * q[1] - q[0] * p[1]
        sgn = 1.0 if area > 0 else -1.0
        d = None
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            e = q - p
            n = np.array([e[1], -e[0]], np.float32) * sgn
            n /= np.linalg.norm(n)
            di = (xx - p[0]) * n[0] + (yy - p[1]) * n[1]
            d = di if d is None else np.maximum(d, di)
        al = np.clip(0.5 - d, 0, 1) * a
        self._blend(reg, al, col)

def np_to_image(name, arr, img=None, path=None):
    """Write the generated picture to PNG and (re)load it as a file image so Cycles always sees it."""
    from PIL import Image
    Image.fromarray(np.clip(arr * 255 + 0.5, 0, 255).astype(np.uint8)).save(path)
    if img is None:
        img = bpy.data.images.load(path)
        img.name = name
        img.colorspace_settings.name = 'sRGB'
    else:
        img.filepath = path
        img.reload()
    return img

def MIXVEC(nt, v, scale):
    n = nt.nodes.new('ShaderNodeVectorMath')
    n.operation = 'MULTIPLY'
    link(nt, v, n.inputs[0])
    n.inputs[1].default_value = scale
    return n.outputs[0]

def keyboard_mat():
    m, nt, out = new_mat('keyboard')
    oc = obj_coords(nt)
    br = nt.nodes.new('ShaderNodeTexBrick')
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Brick Width'].default_value = 0.019
    br.inputs['Row Height'].default_value = 0.019
    br.inputs['Mortar Size'].default_value = 0.0035
    br.offset = 0.25
    link(nt, oc, br.inputs['Vector'])
    gap = br.outputs['Fac']
    col = MIXC(nt, gap, hexl('#D9DADC'), hexl('#5E6166'))
    b = principled(nt, **{'Base Color': col, 'Roughness': 0.4, 'Normal': BUMP(nt, MATH(nt, 'SUBTRACT', 1, gap), 0.4, 0.002)})
    link(nt, b.outputs[0], out.inputs[0])
    return m

def fabric_mat(name, col, rough, wscale, sheen=0.4, wrinkle=0.2):
    m, nt, out = new_mat(name)
    oc = obj_coords(nt)
    w = nt.nodes.new('ShaderNodeTexWave')
    w.bands_direction = 'X'
    w.inputs['Scale'].default_value = wscale * 0.25
    w.inputs['Distortion'].default_value = 6
    w.inputs['Detail'].default_value = 0
    link(nt, oc, w.inputs['Vector'])
    weave = NOISE(nt, oc, 900, 0)[0]
    folds = NOISE(nt, oc, 7.0, 1, 0.5, 1.5)[0]
    h = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', w.outputs['Fac'], wrinkle), MATH(nt, 'MULTIPLY', weave, 0.05))
    h = MATH(nt, 'ADD', h, MATH(nt, 'MULTIPLY', folds, wrinkle * 1.6))
    b = principled(nt, **{'Base Color': col, 'Roughness': rough, 'Sheen Weight': sheen, 'Sheen Roughness': 0.4,
                          'Normal': BUMP(nt, h, 0.5, 0.01)})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def no_light(m):
    """Emitters that are not real light sources: do not add them to the light tree (big speed win)."""
    try:
        m.cycles.emission_sampling = 'NONE'
    except Exception:
        pass
    return m

def glass_mat():
    """Architectural glazing: transparent with Fresnel reflections (lets sky light in without caustics)."""
    m, nt, out = new_mat('glazing')
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.12
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs['Color'].default_value = (0.86, 0.91, 0.92, 1)
    gl = nt.nodes.new('ShaderNodeBsdfGlossy')
    gl.inputs['Roughness'].default_value = 0.02
    gl.inputs['Color'].default_value = (1, 1, 1, 1)
    fac = MATH(nt, 'ADD', 0.05, MATH(nt, 'MULTIPLY', lw.outputs['Fresnel'], 0.6), clamp=True)
    mx = nt.nodes.new('ShaderNodeMixShader')
    link(nt, fac, mx.inputs[0])
    link(nt, tr.outputs[0], mx.inputs[1])
    link(nt, gl.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs[0])
    return m


def screen_mat(name, img, strength):
    m, nt, out = new_mat(name)
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    tex.interpolation = 'Linear'
    tc = nt.nodes.new('ShaderNodeTexCoord')
    link(nt, tc.outputs['UV'], tex.inputs[0])
    b = principled(nt, **{'Base Color': (0.004, 0.004, 0.005, 1), 'Roughness': 0.14, 'Specular IOR Level': 0.35,
                          'Emission Strength': strength})
    link(nt, tex.outputs['Color'], b.inputs['Emission Color'])
    link(nt, b.outputs[0], out.inputs[0])
    return m

def iter_fcurves(action):
    try:
        return list(action.fcurves)
    except Exception:
        pass
    out = []
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                out.extend(cb.fcurves)
    return out

def pot_mat():
    m, nt, out = new_mat('pot')
    oc = obj_coords(nt)
    n1 = NOISE(nt, oc, 8, 2, 0.6)[0]
    col = RAMP(nt, n1, [(0.35, hexl('#3B3936')), (0.65, hexl('#4C4945'))])
    b = principled(nt, **{'Base Color': col, 'Roughness': 0.7, 'Normal': BUMP(nt, NOISE(nt, oc, 90, 3)[0], 0.08, 0.005)})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def leaf_mat():
    m, nt, out = new_mat('leaf')
    oc = obj_coords(nt)
    sx = SEP(nt, oc)
    w = nt.nodes.new('ShaderNodeTexWave')
    w.bands_direction = 'Z'
    w.inputs['Scale'].default_value = 9
    w.inputs['Distortion'].default_value = 4
    link(nt, oc, w.inputs['Vector'])
    col = RAMP(nt, w.outputs['Fac'], [(0.3, hexl('#1E3A22')), (0.7, hexl('#2F5232')), (0.95, hexl('#536B3E'))])
    b = principled(nt, **{'Base Color': col, 'Roughness': 0.38, 'Subsurface Weight': 0.08,
                          'Normal': BUMP(nt, w.outputs['Fac'], 0.05, 0.003)})
    link(nt, b.outputs[0], out.inputs[0])
    return m

def blade_mesh(rng, height, width, bend, twist):
    bm = bmesh.new()
    segs = 10
    rows = []
    for i in range(segs + 1):
        t = i / segs
        wdt = width * (1 - t ** 2.2) * (0.6 + 0.4 * math.sin(math.pi * min(t * 1.3, 1.0)))
        wdt = max(wdt, 0.0008)
        z = height * t
        off = bend * t * t
        ang = twist * t
        ca, sa = math.cos(ang), math.sin(ang)
        l = Vector((-wdt / 2 * ca, -wdt / 2 * sa + off, z))
        r = Vector((wdt / 2 * ca, wdt / 2 * sa + off, z))
        mid = Vector((0, off - 0.004 * wdt / max(width, 1e-3), z))
        rows.append((bm.verts.new(l), bm.verts.new(mid), bm.verts.new(r)))
    for i in range(segs):
        a, b = rows[i], rows[i + 1]
        bm.faces.new((a[0], a[1], b[1], b[0]))
        bm.faces.new((a[1], a[2], b[2], b[1]))
    return bm


def build_snake_plant(M, name, loc, scale, rng, parent=None, pot_r=None, pot_h=None):
    pot_r = pot_r or 0.17 * scale
    pot_h = pot_h or 0.42 * scale
    root = empty(name, loc=loc, parent=parent)
    cyl(name + '_pot', pot_r, pot_h, (0, 0, pot_h / 2), M['pot'], root, seg=48, r2=pot_r * 1.06, bev=0.004)
    cyl(name + '_soil', pot_r * 0.95, 0.01, (0, 0, pot_h - 0.02), M['soil'], root, seg=32)
    nb = int(10 + 6 * scale)
    for i in range(nb):
        bm = blade_mesh(rng, rng.uniform(0.55, 1.0) * 0.85 * scale, rng.uniform(0.05, 0.075) * scale ** 0.5,
                        rng.uniform(0.03, 0.12) * scale, rng.uniform(-0.8, 0.8))
        ob = obj_from_bm(name + '_blade', bm, M['leaf'], root, smooth=True)
        s = ob.modifiers.new('solid', 'SOLIDIFY')
        s.thickness = 0.003
        a = rng.uniform(0, 2 * math.pi)
        rr_ = rng.uniform(0, pot_r * 0.55)
        ob.location = (rr_ * math.cos(a), rr_ * math.sin(a), pot_h - 0.03)
        ob.rotation_euler = (rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), a + math.pi / 2)
    return root



# ----------------------------------------------------------------------------------------------
# 2D drawing for screens and the city backdrop (shapes only, never text)
# ----------------------------------------------------------------------------------------------
C = {k: hexs(v) for k, v in dict(
    bg0='#0A0F1D', bg1='#0D1426', panel='#121A2C', panel2='#0F1828', grey='#56617A', grey2='#2F394D',
    white='#F4F7FB', azure='#3B82F6', azure_l='#6AA5FA', cyan='#22D3EE', cyan_d='#0E6F86',
    amber='#F59E0B', magenta='#D946EF', gold='#D9B13B', gold_l='#F2D57A', black='#000000').items()}


def cv_line(cv, x0, y0, x1, y1, wd, col, a=1.0):
    reg = cv._region(min(x0, x1) - wd - 1, min(y0, y1) - wd - 1, max(x0, x1) + wd + 1, max(y0, y1) + wd + 1)
    if reg is None:
        return
    xx, yy = reg[4], reg[5]
    dx, dy = x1 - x0, y1 - y0
    L2 = max(dx * dx + dy * dy, 1e-6)
    t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / L2, 0, 1)
    d = np.hypot(xx - (x0 + t * dx), yy - (y0 + t * dy)) - wd / 2
    cv._blend(reg, np.clip(0.5 - d, 0, 1) * a, col)


def cv_poly(cv, pts, wd, col, a=1.0):
    """Polyline drawn as one alpha mask (no darker joints)."""
    pts = np.array(pts, np.float32)
    x0, y0 = pts.min(0)
    x1, y1 = pts.max(0)
    reg = cv._region(x0 - wd - 1, y0 - wd - 1, x1 + wd + 1, y1 + wd + 1)
    if reg is None:
        return
    xx, yy = reg[4], reg[5]
    dmin = np.full(xx.shape, 1e9, np.float32)
    for i in range(len(pts) - 1):
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        dx, dy = bx - ax, by - ay
        L2 = max(dx * dx + dy * dy, 1e-6)
        t = np.clip(((xx - ax) * dx + (yy - ay) * dy) / L2, 0, 1)
        dmin = np.minimum(dmin, np.hypot(xx - (ax + t * dx), yy - (ay + t * dy)))
    cv._blend(reg, np.clip(0.5 - (dmin - wd / 2), 0, 1) * a, col)


def wire_pts(p0, p1, n=28):
    (x0, y0), (x1, y1) = p0, p1
    mx = (x1 - x0) * 0.5
    out = []
    for i in range(n + 1):
        t = i / n
        bx = (1 - t) ** 3 * x0 + 3 * (1 - t) ** 2 * t * (x0 + mx) + 3 * (1 - t) * t * t * (x1 - mx) + t ** 3 * x1
        by = (1 - t) ** 3 * y0 + 3 * (1 - t) ** 2 * t * y0 + 3 * (1 - t) * t * t * y1 + t ** 3 * y1
        out.append((bx, by))
    return out


def disc(cv, x, y, r, col, a=1.0):
    cv.arc(x, y, r, 0, 0, 2 * math.pi, col, a)


def ring(cv, x, y, r, wd, col, a=1.0):
    cv.arc(x, y, r, r - wd, 0, 2 * math.pi, col, a)


def chrome(cv, w, h, s, rng):
    cv.rr(0, 0, w, 34 * s, 0, hexs('#0B1222'), 1.0)
    for i in range(3):
        disc(cv, (18 + i * 16) * s, 17 * s, 4.5 * s, C['grey2'], 1.0)
    cv.rr(w * 0.36, 11 * s, w * 0.28, 12 * s, 6 * s, hexs('#162036'), 1.0)
    cv.rr(0, 34 * s, 44 * s, h - 34 * s, 0, hexs('#0B1222'), 1.0)
    for i in range(5):
        cv.rr(12 * s, (52 + i * 40) * s, 20 * s, 20 * s, 6 * s, C['cyan'] if i == 0 else C['grey2'],
              0.75 if i == 0 else 0.9)


def laptop_ui(variant, w=800, h=500):
    rng = np.random.default_rng(300 + variant)
    cv = Canvas(w, h, C['bg0'], C['bg1'])
    s = w / 800.0
    chrome(cv, w, h, s, rng)
    X0 = 60 * s
    if variant == 0:      # node editor: boxes and wires, one gold node
        for gx in range(int(X0), w, int(24 * s)):
            for gy in range(int(50 * s), h, int(24 * s)):
                disc(cv, gx, gy, 1.1 * s, C['grey2'], 0.8)
        nodes = [(90, 80, 'azure'), (90, 250, 'azure'), (90, 380, 'cyan'), (330, 170, 'gold'),
                 (560, 90, 'magenta'), (560, 250, 'cyan'), (560, 390, 'amber')]
        bw, bh = 150 * s, 74 * s
        P = [(x * s, y * s, c) for x, y, c in nodes]
        for i in (0, 1, 2):
            cv_poly(cv, wire_pts((P[i][0] + bw, P[i][1] + bh / 2), (P[3][0], P[3][1] + bh / 2)), 2.6 * s,
                    C['azure_l'], 0.85)
        for i in (4, 5, 6):
            cv_poly(cv, wire_pts((P[3][0] + bw, P[3][1] + bh / 2), (P[i][0], P[i][1] + bh / 2)), 2.6 * s,
                    C['cyan'], 0.85)
        for x, y, c in P:
            if c == 'gold':
                cv.glow(x, y, bw, bh, 12 * s, C['gold'], 0.5, 18 * s)
            cv.rr(x, y, bw, bh, 12 * s, C['panel'], 1.0)
            cv.rr(x, y, bw, 20 * s, 10 * s, C[c], 0.95)
            cv.rr(x, y + 12 * s, bw, 8 * s, 0, C[c], 0.95)
            cv.rr(x + 14 * s, y + 34 * s, bw * (0.35 + 0.4 * rng.random()), 9 * s, 4 * s, C['grey'], 0.8)
            cv.rr(x + 14 * s, y + 52 * s, bw * (0.25 + 0.3 * rng.random()), 9 * s, 4 * s, C['grey2'], 1.0)
            disc(cv, x, y + bh / 2, 5 * s, C['white'], 0.9)
            disc(cv, x + bw, y + bh / 2, 5 * s, C['white'], 0.9)
    elif variant == 1:    # graph view with a gold centre
        cx, cy = 420 * s, 270 * s
        pts = []
        for i in range(9):
            a = 2 * math.pi * i / 9 + 0.3
            r = (130 + 60 * (i % 3)) * s
            pts.append((cx + r * math.cos(a), cy + r * 0.75 * math.sin(a)))
        for i, p in enumerate(pts):
            cv_line(cv, cx, cy, p[0], p[1], 2.2 * s, C['cyan'], 0.7)
            q = pts[(i + 1) % 9]
            cv_line(cv, p[0], p[1], q[0], q[1], 1.6 * s, C['azure'], 0.5)
        for i, p in enumerate(pts):
            col = [C['cyan'], C['azure_l'], C['magenta']][i % 3]
            disc(cv, p[0], p[1], 13 * s, col, 0.95)
            disc(cv, p[0], p[1], 5 * s, C['white'], 0.7)
        cv.glow(cx - 30 * s, cy - 30 * s, 60 * s, 60 * s, 30 * s, C['gold'], 0.6, 26 * s)
        disc(cv, cx, cy, 30 * s, C['gold_l'], 1.0)
        ring(cv, cx, cy, 44 * s, 3 * s, C['gold'], 0.9)
        cv.rr(640 * s, 60 * s, 140 * s, 420 * s, 14 * s, C['panel'], 1.0)
        for i in range(6):
            cv.rr(656 * s, (80 + i * 64) * s, 108 * s, 44 * s, 10 * s, C['grey2'], 1.0)
            cv.rr(656 * s, (80 + i * 64) * s, (30 + 70 * rng.random()) * s, 44 * s, 10 * s,
                  [C['cyan'], C['azure'], C['magenta'], C['amber']][i % 4], 0.8)
    elif variant == 2:    # dashboard: bars, ring, area chart
        cv.rr(X0, 50 * s, 440 * s, 230 * s, 14 * s, C['panel'], 1)
        for i in range(10):
            hh = (40 + 150 * rng.random()) * s
            cv.rr(X0 + (24 + i * 40) * s, 260 * s - hh, 22 * s, hh, 5 * s, [C['cyan'], C['azure']][i % 2], 0.9)
        cv.rr(520 * s, 50 * s, 260 * s, 230 * s, 14 * s, C['panel'], 1)
        cv.arc(650 * s, 165 * s, 78 * s, 54 * s, 0, 2 * math.pi, C['magenta'], 0.22)
        cv.arc(650 * s, 165 * s, 78 * s, 54 * s, 0, 4.3, C['magenta'], 0.95)
        disc(cv, 650 * s, 165 * s, 22 * s, C['gold'], 0.9)
        cv.rr(X0, 300 * s, 720 * s, 180 * s, 14 * s, C['panel'], 1)
        xs = np.linspace(X0 + 20 * s, 760 * s, 36)
        ys = 450 * s - 110 * s * (0.45 + 0.3 * np.sin(xs / (70 * s)) + 0.2 * rng.random(36))
        for i in range(35):
            cv.poly([(xs[i], ys[i]), (xs[i + 1], ys[i + 1]), (xs[i + 1], 465 * s), (xs[i], 465 * s)], C['cyan'], 0.18)
        cv_poly(cv, list(zip(xs, ys)), 3 * s, C['cyan'], 0.95)
    elif variant == 3:    # task board: columns of coloured tiles
        cols = [C['azure'], C['cyan'], C['magenta'], C['amber']]
        for c_ in range(4):
            x = X0 + c_ * 182 * s
            cv.rr(x, 50 * s, 168 * s, 430 * s, 14 * s, C['panel'], 1)
            cv.rr(x + 14 * s, 64 * s, 60 * s, 10 * s, 5 * s, cols[c_], 0.9)
            n = 4 - (c_ % 2)
            for r_ in range(n):
                y = (90 + r_ * 92) * s
                cv.rr(x + 12 * s, y, 144 * s, 78 * s, 10 * s, hexs('#18233A'), 1)
                cv.rr(x + 12 * s, y, 6 * s, 78 * s, 3 * s, cols[(c_ + r_) % 4], 0.95)
                cv.rr(x + 28 * s, y + 18 * s, (60 + 60 * rng.random()) * s, 9 * s, 4 * s, C['grey'], 0.8)
                cv.rr(x + 28 * s, y + 38 * s, (40 + 50 * rng.random()) * s, 9 * s, 4 * s, C['grey2'], 1)
                if c_ == 2 and r_ == 1:
                    disc(cv, x + 132 * s, y + 58 * s, 9 * s, C['gold'], 0.95)
    else:                 # training progress: stepper, progress bars, mini graph
        y0 = 90 * s
        for i in range(6):
            x = X0 + (40 + i * 125) * s
            if i < 5:
                cv_line(cv, x, y0, x + 125 * s, y0, 4 * s, C['cyan'] if i < 3 else C['grey2'], 0.9)
        for i in range(6):
            x = X0 + (40 + i * 125) * s
            if i < 3:
                disc(cv, x, y0, 15 * s, C['cyan'], 1.0)
            elif i == 3:
                cv.glow(x - 15 * s, y0 - 15 * s, 30 * s, 30 * s, 15 * s, C['gold'], 0.5, 14 * s)
                disc(cv, x, y0, 15 * s, C['gold_l'], 1.0)
            else:
                ring(cv, x, y0, 15 * s, 3 * s, C['grey'], 0.9)
        cv.rr(X0, 140 * s, 330 * s, 340 * s, 14 * s, C['panel'], 1)
        for i in range(6):
            y = (165 + i * 50) * s
            cv.rr(X0 + 20 * s, y, 290 * s, 16 * s, 8 * s, C['grey2'], 1)
            cv.rr(X0 + 20 * s, y, (60 + 220 * rng.random()) * s, 16 * s, 8 * s,
                  [C['azure'], C['cyan'], C['magenta']][i % 3], 0.9)
        cv.rr(410 * s, 140 * s, 370 * s, 340 * s, 14 * s, C['panel'], 1)
        pts = [(595, 310)] + [(595 + 120 * math.cos(2 * math.pi * i / 6 + 0.4),
                                310 + 110 * math.sin(2 * math.pi * i / 6 + 0.4)) for i in range(6)]
        pts = [(x * s, y * s) for x, y in pts]
        for i in range(1, len(pts)):
            cv_line(cv, *pts[0], *pts[i], 2 * s, C['azure'], 0.7)
            cv_line(cv, *pts[i], *pts[1 + i % 6], 1.6 * s, C['azure'], 0.45)
        for i, p in enumerate(pts):
            disc(cv, p[0], p[1], 10 * s, C['gold'] if i == 0 else C['cyan'], 0.95)
    return np.clip(cv.img, 0, 1)


def front_ui(w=1600, h=900):
    """Instructor display: an abstract agent diagram (inputs -> agent core -> tools) and a course stepper."""
    rng = np.random.default_rng(77)
    cv = Canvas(w, h, hexs('#0A1020'), hexs('#0C1328'))
    cv.rr(0, 0, w, 54, 0, hexs('#0B1222'), 1.0)
    disc(cv, 36, 27, 9, C['cyan'], 0.8)
    for i in range(4):
        cv.rr(80 + i * 96, 21, 70, 12, 6, C['grey2'], 1.0)
    # inputs (left)
    L = [(90, 170), (90, 340), (90, 510)]
    R = [(1250, 150), (1250, 330), (1250, 510)]
    bw, bh = 260, 120
    cx, cy = 800, 390
    for (x, y) in L:
        cv_poly(cv, wire_pts((x + bw, y + bh / 2), (cx - 150, cy)), 4, C['azure_l'], 0.85)
    for (x, y) in R:
        cv_poly(cv, wire_pts((cx + 150, cy), (x, y + bh / 2)), 4, C['cyan'], 0.85)
    icons = ['bars', 'disc', 'grid']
    for k, (x, y) in enumerate(L):
        cv.rr(x - 2, y - 2, bw + 4, bh + 4, 20, C['azure'], 0.6)
        cv.rr(x, y, bw, bh, 18, C['panel'], 1.0)
        if icons[k] == 'bars':
            for i in range(4):
                hh = 20 + 50 * rng.random()
                cv.rr(x + 30 + i * 22, y + 95 - hh, 14, hh, 4, C['azure_l'], 0.9)
        elif icons[k] == 'disc':
            cv.arc(x + 65, y + 60, 32, 20, 0, 2 * math.pi, C['azure_l'], 0.3)
            cv.arc(x + 65, y + 60, 32, 20, 0, 4.0, C['azure_l'], 0.95)
        else:
            for i in range(3):
                for j in range(3):
                    cv.rr(x + 30 + i * 24, y + 26 + j * 24, 18, 18, 4, C['azure_l'], 0.4 + 0.2 * ((i + j) % 3))
        cv.rr(x + 140, y + 38, 90, 12, 6, C['grey'], 0.85)
        cv.rr(x + 140, y + 64, 60, 12, 6, C['grey2'], 1.0)
    tc = [C['cyan'], C['magenta'], C['amber']]
    for k, (x, y) in enumerate(R):
        cv.rr(x - 2, y - 2, bw + 4, bh + 4, 20, tc[k], 0.55)
        cv.rr(x, y, bw, bh, 18, C['panel'], 1.0)
        cv.rr(x + 26, y + 30, 60, 60, 14, tc[k], 0.85)
        cv.rr(x + 110, y + 38, 120, 12, 6, C['grey'], 0.85)
        cv.rr(x + 110, y + 64, 80, 12, 6, C['grey2'], 1.0)
    # agent core: ring of nodes around a gold centre
    nodes = []
    for i in range(8):
        a = 2 * math.pi * i / 8 + math.pi / 8
        nodes.append((cx + 150 * math.cos(a), cy + 150 * math.sin(a)))
    for i, p in enumerate(nodes):
        cv_line(cv, cx, cy, p[0], p[1], 3, C['cyan'], 0.6)
        q = nodes[(i + 1) % 8]
        cv_line(cv, p[0], p[1], q[0], q[1], 2.5, C['azure'], 0.5)
    ring(cv, cx, cy, 205, 3, C['cyan'], 0.35)
    for i, p in enumerate(nodes):
        disc(cv, p[0], p[1], 18, [C['cyan'], C['azure_l']][i % 2], 0.95)
    cv.glow(cx - 50, cy - 50, 100, 100, 50, C['gold'], 0.55, 40)
    disc(cv, cx, cy, 52, C['gold_l'], 1.0)
    ring(cv, cx, cy, 72, 5, C['gold'], 0.95)
    # course stepper (bottom)
    y0 = 790
    xs = [260 + i * 216 for i in range(6)]
    for i in range(5):
        cv_line(cv, xs[i], y0, xs[i + 1], y0, 6, C['cyan'] if i < 3 else C['grey2'], 0.9)
    for i, x in enumerate(xs):
        if i < 3:
            disc(cv, x, y0, 22, C['cyan'], 1.0)
            disc(cv, x, y0, 8, C['bg0'], 0.9)
        elif i == 3:
            cv.glow(x - 22, y0 - 22, 44, 44, 22, C['gold'], 0.5, 20)
            disc(cv, x, y0, 22, C['gold_l'], 1.0)
        else:
            ring(cv, x, y0, 22, 5, C['grey'], 0.9)
    return np.clip(cv.img, 0, 1)


def soften(img, sigma):
    from PIL import Image, ImageFilter
    im = Image.fromarray(np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(sigma))).astype(np.float32) / 255.0


def skyline(w=2400, h=640, seed=5):
    """Dusk sky with a distant city (sRGB float image). Card spans z = +18 m (top) .. -12 m (bottom)."""
    rng = np.random.default_rng(seed)
    zs = 18.0 - 30.0 * (np.arange(h) + 0.5) / h
    z0 = 1.2
    t = np.clip((zs - z0) / 16.8, 0, 1)
    stops_t = [0.0, 0.03, 0.10, 0.28, 0.55, 1.0]
    stops_c = [hexs('#E4935A'), hexs('#B9707A'), hexs('#6A4C8C'), hexs('#3A2F78'), hexs('#211D5A'), hexs('#110F33')]
    sky = np.stack([np.interp(t, stops_t, [c[i] for c in stops_c]) for i in range(3)], -1).astype(np.float32)
    img = np.repeat(sky[:, None, :], w, axis=1)
    hz = int((18.0 - z0) / 30.0 * h)
    img[hz:] = hexs('#0A0C1A')
    hcol = hexs('#B9707A')
    # ground lights below the horizon, denser and finer toward it
    n = 9000
    rows = hz + 1 + (rng.random(n) ** 4.0 * (h - hz - 2)).astype(int)
    cols = rng.integers(0, w, n)
    warm = rng.random(n) < 0.75
    inten = 0.35 + 0.65 * rng.random(n)
    for r_, c_, wm, it in zip(rows, cols, warm, inten):
        col = hexs('#FFC98A') if wm else hexs('#DDE6FF')
        img[r_, c_] = img[r_, c_] * (1 - it) + col * it
    # towers in three depth layers
    for layer, (count, hmin, hmax, haze) in enumerate([(70, 10, 70, 0.62), (45, 25, 140, 0.35), (22, 50, 230, 0.12)]):
        for _ in range(count):
            bw = int(rng.uniform(18, 70) * (1 + 0.4 * layer))
            x0 = int(rng.integers(-bw, w))
            th = int(rng.uniform(hmin, hmax))
            top = hz - th
            x1 = min(x0 + bw, w)
            x0c = max(x0, 0)
            if x1 <= x0c:
                continue
            body = hexs('#0E1228') * (1 - haze) + hcol * 0.55 * haze
            img[top:hz + 4, x0c:x1] = body
            # lit windows
            pitch_x, pitch_y = 4 + layer, 5 + layer
            litp = rng.uniform(0.12, 0.35)
            for yy in range(top + 3, hz, pitch_y):
                for xx in range(x0c + 2, x1 - 2, pitch_x):
                    if rng.random() < litp:
                        col = hexs('#FFD49A') if rng.random() < 0.7 else hexs('#E4ECFF')
                        it = (0.35 + 0.6 * rng.random()) * (1 - 0.6 * haze)
                        img[yy:yy + 2, xx:xx + 1 + (layer > 0)] = body * (1 - it) + col * it
    # soft haze band at the horizon
    band = np.exp(-((np.arange(h) - hz) / 18.0) ** 2)[:, None, None]
    img = img * (1 - 0.35 * band) + hcol * 0.35 * band
    return np.clip(img, 0, 1)


# ----------------------------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------------------------
def white_noise(nt, vec):
    t = nt.nodes.new('ShaderNodeTexWhiteNoise')
    t.noise_dimensions = '3D'
    link(nt, vec, t.inputs['Vector'])
    return t.outputs['Value']


def holo_mat(name, col, strength, power=1.6, base_alpha=1.0):
    """Light-like hologram material: bright core, edges fading to transparent. Returns (mat, strength socket)."""
    m, nt, out = new_mat(name)
    no_light(m)
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.5
    a = MATH(nt, 'MULTIPLY', MATH(nt, 'POWER', MATH(nt, 'SUBTRACT', 1.0, lw.outputs['Facing']), power), base_alpha,
             clamp=True)
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = col
    val = nt.nodes.new('ShaderNodeValue')
    val.outputs[0].default_value = strength
    link(nt, val.outputs[0], em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mx = nt.nodes.new('ShaderNodeMixShader')
    link(nt, a, mx.inputs[0])
    link(nt, tr.outputs[0], mx.inputs[1])
    link(nt, em.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs[0])
    return m, val.outputs[0]


def build_materials():
    M = {}
    # carpet tiles: fibre bump, per-tile tone shift, faint seams
    m, nt, out = new_mat('carpet')
    p = geo_pos(nt)
    sx = SEP(nt, p)
    tile = COMB(nt, MATH(nt, 'FLOOR', MATH(nt, 'DIVIDE', sx[0], 0.5)), MATH(nt, 'FLOOR', MATH(nt, 'DIVIDE', sx[1], 0.5)), 0.0)
    tv = white_noise(nt, tile)
    fib = NOISE(nt, p, 900.0, 0, 0.7)[0]
    mott = NOISE(nt, p, 6.0, 1, 0.6)[0]
    base = RAMP(nt, MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', mott, 0.6), MATH(nt, 'MULTIPLY', tv, 0.4)),
                [(0.25, hexl('#1E222C')), (0.55, hexl('#272C38')), (0.85, hexl('#313746'))])
    base = MIXC(nt, MATH(nt, 'MULTIPLY', fib, 0.35), base, hexl('#15181F'))
    jx = MATH(nt, 'PINGPONG', sx[0], 0.25)
    jy = MATH(nt, 'PINGPONG', sx[1], 0.25)
    seam = MATH(nt, 'MAXIMUM', MATH(nt, 'LESS_THAN', jx, 0.003), MATH(nt, 'LESS_THAN', jy, 0.003))
    base = MIXC(nt, MATH(nt, 'MULTIPLY', seam, 0.5), base, hexl('#111318'))
    b = principled(nt, **{'Base Color': base, 'Roughness': 0.92,
                          'Normal': BUMP(nt, fib, 0.35, 0.004)})
    link(nt, b.outputs[0], out.inputs[0])
    M['carpet'] = m

    # light oak laminate table tops
    m, nt, out = new_mat('oak')
    oc = obj_coords(nt)
    w = nt.nodes.new('ShaderNodeTexWave')
    w.wave_type = 'BANDS'
    w.bands_direction = 'Y'
    w.inputs['Scale'].default_value = 2.0
    w.inputs['Distortion'].default_value = 12.0
    w.inputs['Detail'].default_value = 0.0
    link(nt, MIXVEC(nt, oc, (0.5, 9.0, 1.0)), w.inputs['Vector'])
    n2 = NOISE(nt, oc, 30, 0)[0]
    smudge = NOISE(nt, oc, 3.0, 1, 0.6)[0]
    fac = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', w.outputs['Fac'], 0.75), MATH(nt, 'MULTIPLY', n2, 0.25))
    col = RAMP(nt, fac, [(0.15, hexl('#9C8063')), (0.55, hexl('#B79C7C')), (0.9, hexl('#C8B092'))])
    rough = MATH(nt, 'ADD', 0.28, MATH(nt, 'MULTIPLY', smudge, 0.22))
    b = principled(nt, **{'Base Color': col, 'Roughness': rough,
                          })
    link(nt, b.outputs[0], out.inputs[0])
    M['oak'] = m

    m, nt, out = new_mat('powder_black')
    pn = NOISE(nt, obj_coords(nt), 400, 2)[0]
    b = principled(nt, **{'Base Color': hexl('#141516'), 'Roughness': 0.42, 'Normal': BUMP(nt, pn, 0.04, 0.005)})
    link(nt, b.outputs[0], out.inputs[0])
    M['black'] = m

    # perforated dark steel for modesty panels
    m, nt, out = new_mat('perforated')
    oc = obj_coords(nt)
    v = nt.nodes.new('ShaderNodeTexVoronoi')
    v.feature = 'F1'
    v.inputs['Scale'].default_value = 90.0
    v.inputs['Randomness'].default_value = 0.0
    link(nt, oc, v.inputs['Vector'])
    hole = MATH(nt, 'LESS_THAN', v.outputs['Distance'], 0.28)
    b = principled(nt, **{'Base Color': MIXC(nt, hole, hexl('#24262A'), hexl('#050506')),
                          'Roughness': 0.5, 'Metallic': MATH(nt, 'SUBTRACT', 0.7, MATH(nt, 'MULTIPLY', hole, 0.7)),
                          'Normal': BUMP(nt, MATH(nt, 'SUBTRACT', 1.0, hole), 0.5, 0.002)})
    link(nt, b.outputs[0], out.inputs[0])
    M['perf'] = m

    m, nt, out = new_mat('alu')
    oc = obj_coords(nt)
    br = NOISE(nt, MIXVEC(nt, oc, (1.0, 400.0, 400.0)), 3.0, 2)[0]
    b = principled(nt, **{'Base Color': hexl('#B9BCC0'), 'Metallic': 1.0,
                          'Roughness': MATH(nt, 'ADD', 0.24, MATH(nt, 'MULTIPLY', br, 0.1)), 'Anisotropic': 0.6})
    link(nt, b.outputs[0], out.inputs[0])
    M['alu'] = m
    M['spacegrey'] = simple_mat('spacegrey', hexl('#4A4D52'), 0.32, 1.0)
    M['alu_dark'] = simple_mat('alu_dark', hexl('#3A3C40'), 0.35, 1.0)
    M['bezel'] = simple_mat('bezel', hexl('#0E0F11'), 0.38)
    M['keys'] = keyboard_mat()
    M['ceramic'] = simple_mat('ceramic', hexl('#E9E6E0'), 0.18, **{'Coat Weight': 0.4, 'Coat Roughness': 0.05})
    M['paper'] = simple_mat('paper', hexl('#E3DFD5'), 0.8)
    M['leather'] = simple_mat('leather', hexl('#2B2420'), 0.55)
    M['bottle'] = simple_mat('bottle', hexl('#8FA3B8'), 0.12, 0.0, **{'Transmission Weight': 0.0,
                                                                      'Coat Weight': 0.6, 'Coat Roughness': 0.05})
    M['cap'] = simple_mat('cap', hexl('#1B1C1F'), 0.4)
    M['pot'] = pot_mat()
    M['leaf'] = leaf_mat()
    M['soil'] = simple_mat('soil', hexl('#2A211A'), 0.95)

    # walls: warm grey paint with roller texture; charcoal front feature wall with plaster
    for key, colr, sc in (('wall', '#B8B2A9', 8.0), ('front_wall', '#2C2E34', 5.0)):
        m, nt, out = new_mat(key)
        p = geo_pos(nt)
        n1 = NOISE(nt, p, sc, 2, 0.6)[0]
        n2 = NOISE(nt, p, 220.0, 0, 0.5)[0]
        cl = MIXC(nt, MATH(nt, 'MULTIPLY', n1, 0.18), hexl(colr), hexl('#000000'))
        b = principled(nt, **{'Base Color': cl, 'Roughness': MATH(nt, 'ADD', 0.72, MATH(nt, 'MULTIPLY', n1, 0.15)),
                              'Normal': BUMP(nt, n2, 0.06, 0.003)})
        link(nt, b.outputs[0], out.inputs[0])
        M[key] = m

    # acoustic ceiling tiles: 0.6 m grid, fissured surface, T-bar lines
    m, nt, out = new_mat('ceiling')
    p = geo_pos(nt)
    sx = SEP(nt, p)
    gx = MATH(nt, 'PINGPONG', MATH(nt, 'ADD', sx[0], 0.3), 0.3)
    gy = MATH(nt, 'PINGPONG', sx[1], 0.3)
    tbar = MATH(nt, 'MAXIMUM', MATH(nt, 'LESS_THAN', gx, 0.012), MATH(nt, 'LESS_THAN', gy, 0.012))
    fis = NOISE(nt, p, 140.0, 1, 0.7, 0.0)[0]
    tilev = white_noise(nt, COMB(nt, MATH(nt, 'FLOOR', MATH(nt, 'DIVIDE', sx[0], 0.6)),
                                 MATH(nt, 'FLOOR', MATH(nt, 'DIVIDE', sx[1], 0.6)), 1.0))
    base = MIXC(nt, MATH(nt, 'MULTIPLY', tilev, 0.10), hexl('#CFCCC6'), hexl('#9E9A93'))
    base = MIXC(nt, MATH(nt, 'MULTIPLY', fis, 0.25), base, hexl('#8E8A84'))
    base = MIXC(nt, tbar, base, hexl('#E6E6E4'))
    b = principled(nt, **{'Base Color': base, 'Roughness': MATH(nt, 'SUBTRACT', 0.92, MATH(nt, 'MULTIPLY', tbar, 0.5)),
                          'Metallic': MATH(nt, 'MULTIPLY', tbar, 0.3),
                          })
    link(nt, b.outputs[0], out.inputs[0])
    M['ceiling'] = m

    M['felt'] = simple_mat('felt', hexl('#111216'), 0.95)
    M['felt_panel'] = cheap_fabric('felt_panel', '#3C4150', 300.0)
    M['mullion'] = simple_mat('mullion', hexl('#1C1E21'), 0.35, 0.8)
    M['glass'] = glass_mat()
    M['blind'] = cheap_fabric('blind', '#8E8A84', 400.0)
    M['shell'] = cheap_fabric('chair_shell', '#2A2D34', 600.0)
    M['shell2'] = cheap_fabric('chair_shell2', '#3A3E48', 600.0)
    M['fixture'] = simple_mat('fixture', hexl('#1A1B1D'), 0.35, 0.9)
    M['led'] = emit_strip('led_strip', kelvin(3500), 14.0)
    M['walnut'] = simple_mat('walnut', hexl('#3B2A1E'), 0.45, **{'Coat Weight': 0.15})
    # people
    M['kandura'] = fabric_mat('kandura', hexl('#A9A59C'), 0.85, 12, sheen=0.6, wrinkle=0.3)
    M['ghutra'] = soft_edges(fabric_mat('ghutra', hexl('#B5B1A8'), 0.85, 18, sheen=0.7, wrinkle=0.35), 0.45)
    M['abaya'] = fabric_mat('abaya', hexl('#0B0B0E'), 0.6, 14, sheen=0.25, wrinkle=0.3)
    M['agal'] = simple_mat('agal', hexl('#0A0A0A'), 0.6)
    M['hair'] = soft_edges(hair_mat('hair', '#0E0A08'), 0.9)
    M['hair2'] = soft_edges(hair_mat('hair2', '#1E140D'), 0.9)
    M['skin'] = simple_mat('skin', hexl('#7E5440'), 0.5)
    M['skin2'] = simple_mat('skin2', hexl('#9E7056'), 0.5)
    # dark clothing: the trainees are silhouettes, rim-lit by the screen and the hologram
    for k, c in (('shirt_blue', '#2C3A52'), ('shirt_navy', '#151A26'), ('shirt_taupe', '#2E261F'),
                 ('shirt_char', '#1C1E23'), ('shirt_beige', '#4A4338'), ('knit_rose', '#2E2023'),
                 ('knit_sand', '#3A3128')):
        M[k] = person_cloth(k, hexl(c))
        M[k + '_c'] = fabric_mat(k + '_c', hexl(c), 0.8, 30, sheen=0.15, wrinkle=0.15)
    for k, c in (('scarf_mauve', '#2E2433'), ('scarf_navy', '#141927'), ('scarf_sand', '#43372D')):
        M[k] = fabric_mat(k, hexl(c), 0.75, 18, sheen=0.2, wrinkle=0.3)
    return M


def cheap_fabric(name, colr, scale):
    """Woven fabric for large/background items: one noise for weave tone, no bump."""
    m, nt, out = new_mat(name)
    n = NOISE(nt, obj_coords(nt), scale, 0)[0]
    b = principled(nt, **{'Base Color': MIXC(nt, MATH(nt, 'MULTIPLY', n, 0.35), hexl(colr), hexl('#000000')),
                          'Roughness': 0.85})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def soft_edges(m, amount):
    """Fade the material to transparent at grazing angles: fuzzy hair outline / thin fabric edge."""
    nt = m.node_tree
    out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
    src = out.inputs[0].links[0].from_socket
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.5
    f = MATH(nt, 'MULTIPLY', MATH(nt, 'POWER', MATH(nt, 'DIVIDE', MATH(nt, 'SUBTRACT', lw.outputs['Facing'], 0.55),
                                                     0.45, clamp=True), 1.5), amount)
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mx = nt.nodes.new('ShaderNodeMixShader')
    link(nt, f, mx.inputs[0])
    link(nt, src, mx.inputs[1])
    link(nt, tr.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs[0])
    return m


def person_cloth(name, col):
    """Jacket/shirt fabric: weave, wrinkles and sewn seams (centre back and yoke) in object space."""
    m, nt, out = new_mat(name)
    oc = obj_coords(nt)
    sx = SEP(nt, oc)
    w = nt.nodes.new('ShaderNodeTexWave')
    w.bands_direction = 'Z'
    w.inputs['Scale'].default_value = 5.0
    w.inputs['Distortion'].default_value = 6
    link(nt, oc, w.inputs['Vector'])
    weave = NOISE(nt, oc, 900, 0)[0]
    ax = MATH(nt, 'ABSOLUTE', sx[0])
    back = MATH(nt, 'LESS_THAN', sx[1], 0.02)
    cb = MATH(nt, 'MULTIPLY', MATH(nt, 'LESS_THAN', ax, 0.0028),
              MATH(nt, 'MULTIPLY', MATH(nt, 'GREATER_THAN', sx[2], 0.12), MATH(nt, 'LESS_THAN', sx[2], 0.56)))
    yoke = MATH(nt, 'MULTIPLY', MATH(nt, 'LESS_THAN', MATH(nt, 'ABSOLUTE', MATH(nt, 'SUBTRACT', sx[2], 0.555)), 0.0028),
                MATH(nt, 'LESS_THAN', ax, 0.2))
    seam = MATH(nt, 'MULTIPLY', MATH(nt, 'MAXIMUM', cb, yoke), back)
    h = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', w.outputs['Fac'], 0.3), MATH(nt, 'MULTIPLY', weave, 0.06))
    h = MATH(nt, 'SUBTRACT', h, MATH(nt, 'MULTIPLY', seam, 0.8))
    b = principled(nt, **{'Base Color': MIXC(nt, MATH(nt, 'MULTIPLY', seam, 0.6), col, (0.0, 0.0, 0.0, 1.0)),
                          'Roughness': 0.82, 'Sheen Weight': 0.18, 'Sheen Roughness': 0.35, 'Sheen Tint': col,
                          'Normal': BUMP(nt, h, 0.5, 0.006)})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def hair_mat(name, colr):
    m, nt, out = new_mat(name)
    oc = obj_coords(nt)
    w = nt.nodes.new('ShaderNodeTexWave')
    w.bands_direction = 'Z'
    w.inputs['Scale'].default_value = 60.0
    w.inputs['Distortion'].default_value = 8.0
    w.inputs['Detail'].default_value = 1.0
    link(nt, oc, w.inputs['Vector'])
    b = principled(nt, **{'Base Color': MIXC(nt, MATH(nt, 'MULTIPLY', w.outputs['Fac'], 0.5), hexl(colr), hexl('#3A2A1E')),
                          'Roughness': 0.38, 'Anisotropic': 0.7, 'Sheen Weight': 0.1,
                          'Normal': BUMP(nt, w.outputs['Fac'], 0.6, 0.004)})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def emit_strip(name, colour, strength):
    m, nt, out = new_mat(name)
    no_light(m)
    b = principled(nt, **{'Base Color': hexl('#F2EEE8'), 'Roughness': 0.6, 'Emission Color': colour + (1.0,),
                          'Emission Strength': strength})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def backdrop_mat(img, strength):
    m, nt, out = new_mat('city_backdrop')
    no_light(m)
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = img
    tex.interpolation = 'Cubic'
    tc = nt.nodes.new('ShaderNodeTexCoord')
    link(nt, tc.outputs['UV'], tex.inputs[0])
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = strength
    link(nt, tex.outputs['Color'], em.inputs['Color'])
    link(nt, em.outputs[0], out.inputs[0])
    return m


# ----------------------------------------------------------------------------------------------
# world
# ----------------------------------------------------------------------------------------------
def build_world(strength):
    w = bpy.data.worlds.new('dusk')
    try:
        w.use_nodes = True
    except Exception:
        pass
    bpy.context.scene.world = w
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputWorld')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    z = SEP(nt, tc.outputs['Generated'])[2]
    fac = MATH(nt, 'POWER', MATH(nt, 'MAXIMUM', z, 0.0), 0.6)
    col = RAMP(nt, fac, [(0.0, hexl('#7A5A86')), (0.15, hexl('#3E3278')), (0.5, hexl('#1E1A55')),
                         (1.0, hexl('#0C0B2A'))])
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = strength
    link(nt, col, bg.inputs['Color'])
    link(nt, bg.outputs[0], out.inputs[0])


# ----------------------------------------------------------------------------------------------
# room
# ----------------------------------------------------------------------------------------------
XL, XR = -4.5, 4.5          # side walls
YB, YF = -1.2, 9.8          # back wall, front wall
CEIL = 3.3
ROWS = [1.75, 4.0, 5.8, 7.6]  # table centre lines


def build_room(M, rng, backdrop):
    W, D = XR - XL, YF - YB
    plane('floor', W, D, M['carpet'], loc=(0, (YF + YB) / 2, 0))
    plane('ceiling', W, D, M['ceiling'], loc=(0, (YF + YB) / 2, CEIL), rot=(math.radians(180), 0, 0))
    plane('backwall', W, CEIL, M['wall'], loc=(0, YB, CEIL / 2), rot=(math.radians(-90), 0, 0))
    plane('leftwall', D, CEIL, M['wall'], loc=(XL, (YF + YB) / 2, CEIL / 2), rot=(math.radians(90), 0, math.radians(-90)))
    # skirting
    box('skirt_l', (0.012, D, 0.08), (XL + 0.006, (YF + YB) / 2, 0.04), M['fixture'], None, 0.002)
    box('skirt_r', (0.012, D, 0.08), (XR - 0.006, (YF + YB) / 2, 0.04), M['fixture'], None, 0.002)
    # left wall: felt acoustic panels
    for i, (y0, wd) in enumerate(((1.0, 1.4), (3.2, 1.4), (5.4, 1.4), (7.6, 1.4))):
        box('felt_panel', (0.035, wd, 1.2), (XL + 0.02, y0 + wd / 2, 1.75), M['felt_panel'], None, 0.012)
    # right wall: oak slats on black felt
    plane('rightwall', D, CEIL, M['felt'], loc=(XR, (YF + YB) / 2, CEIL / 2), rot=(math.radians(90), 0, math.radians(90)))
    sl = box('slat', (0.03, 0.035, CEIL - 0.25), (XR - 0.025, YB + 0.3, (CEIL - 0.25) / 2 + 0.1), M['oak'], None, 0.004)
    ar = sl.modifiers.new('arr', 'ARRAY')
    ar.count = int((D - 0.6) / 0.075)
    ar.use_relative_offset = False
    ar.use_constant_offset = True
    ar.constant_offset_displace = (0, 0.075, 0)
    sl.modifiers.move(len(sl.modifiers) - 1, 0)
    # front wall: solid centre section with the display, glazing either side
    SW = 2.3
    box('front_solid', (2 * SW, 0.24, CEIL), (0, YF + 0.12, CEIL / 2), M['front_wall'], None, 0.01)
    for sgn in (-1, 1):
        xa, xb = sgn * SW, sgn * XR
        cxg, wg = (xa + xb) / 2, abs(xb - xa)
        n = 2
        for k in range(n + 1):
            x = xa + (xb - xa) * k / n
            box('mullion', (0.06, 0.14, CEIL), (x, YF + 0.1, CEIL / 2), M['mullion'], None, 0.004)
        box('transom', (wg, 0.08, 0.05), (cxg, YF + 0.1, 0.9), M['mullion'], None, 0.003)
        box('sill', (wg, 0.25, 0.05), (cxg, YF + 0.02, 0.025), M['mullion'], None, 0.004)
        # roller blind pulled a little way down
        box('blind', (wg - 0.1, 0.01, 0.42), (cxg, YF + 0.03, CEIL - 0.23), M['blind'], None, 0.002)
        box('blind_rail', (wg - 0.06, 0.03, 0.025), (cxg, YF + 0.03, CEIL - 0.45), M['fixture'], None, 0.003)
        box('blind_box', (wg, 0.12, 0.08), (cxg, YF + 0.02, CEIL - 0.04), M['fixture'], None, 0.004)
    # dusk city backdrop far beyond the glazing
    # (baked into one emissive card right behind the mullions: the view through the glazing is projected from
    # the camera onto the card, so it matches a city 75 m away; no glass, no far geometry, nothing to trace)
    yc = YF + 0.2
    C0 = CAM_BASE
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    vs = []
    for (x, z) in ((XL, 0.0), (XR, 0.0), (XR, CEIL), (XL, CEIL)):
        vs.append(bm.verts.new((x, yc, z)))
    f = bm.faces.new((vs[3], vs[2], vs[1], vs[0]))
    for lp in f.loops:
        x, _, z = lp.vert.co
        t = (75.0 - C0.y) / (yc - C0.y)
        xf, zf = C0.x + (x - C0.x) * t, C0.z + (z - C0.z) * t
        lp[uvl].uv = ((xf + 60.0) / 120.0, (zf + 12.0) / 30.0)
    bd = obj_from_bm('city_card', bm, backdrop)
    bd.visible_diffuse = False
    bd.visible_shadow = False
    box('slab_out', (W, 0.6, 0.5), (0, YF + 0.45, -0.25), M['mullion'], None, 0.01)
    # ceiling services: linear slot diffusers, speakers, sprinkler heads
    for x in (-1.05, 1.1):
        box('slot', (0.06, 8.4, 0.012), (x, 4.6, CEIL - 0.005), M['fixture'], None, 0.002)
        box('slot_in', (0.035, 8.36, 0.004), (x, 4.6, CEIL - 0.012), M['felt'], None, 0.0)
    for (x, y) in ((-3.2, 3.0), (3.2, 3.0), (-3.2, 7.0), (3.2, 7.0)):
        cyl('speaker', 0.10, 0.012, (x, y, CEIL - 0.006), M['perf'], None, seg=32, bev=0.003)
    for (x, y) in ((-3.4, 1.4), (0.0, 1.6), (3.4, 1.4), (-3.4, 5.0), (0.0, 3.6), (3.4, 5.0), (-1.6, 8.6), (1.8, 8.6)):
        cyl('sprinkler', 0.018, 0.02, (x, y, CEIL - 0.01), M['alu'], None, seg=12)


DX = -0.72


def build_display(M, img_mat):
    w, h = 2.9, 2.9 * 9 / 16
    zc = 1.45
    box('display_body', (w + 0.05, 0.06, h + 0.05), (DX, YF - 0.03, zc), M['bezel'], None, 0.008)
    scr = plane('display_screen', w, h, img_mat, None, loc=(DX, YF - 0.0605, zc), rot=(math.radians(90), 0, math.radians(180)))
    # low walnut credenza below it
    box('credenza', (2.6, 0.45, 0.5), (DX + 0.2, YF - 0.25, 0.27), M['walnut'], None, 0.01)
    box('credenza_base', (2.5, 0.40, 0.04), (DX + 0.2, YF - 0.25, 0.02), M['fixture'], None, 0.003)
    for k in range(-1, 2):
        box('credenza_gap', (0.004, 0.452, 0.4), (DX + 0.2 + k * 0.65 + 0.325, YF - 0.25, 0.28), M['fixture'], None, 0.0)
    # soft light from the display onto the front of the room
    L = bpy.data.lights.new('display_spill', 'AREA')
    L.shape = 'RECTANGLE'
    L.size, L.size_y = w, h
    L.energy = 70.0
    L.color = (0.55, 0.72, 1.0)
    ob = link_obj(bpy.data.objects.new('display_spill', L))
    ob.location = (DX, YF - 0.12, zc)
    ob.rotation_euler = (math.radians(90), 0, 0)   # light emits along local -Z -> toward -Y
    return scr


def build_tchair(M, parent, name, mat):
    box(name + '_seat', (0.46, 0.44, 0.035), (0, 0.0, 0.455), mat, parent, 0.014)
    box(name + '_back', (0.44, 0.028, 0.23), (0, -0.20, 0.76), mat, parent, 0.012, rot=(math.radians(-10), 0, 0))
    for sx in (-0.2, 0.2):
        box(name + '_post', (0.018, 0.018, 0.33), (sx, -0.19, 0.61), M['alu'], parent, 0.004,
            rot=(math.radians(-8), 0, 0))
        for sy in (-0.18, 0.18):
            cyl(name + '_leg', 0.011, 0.44, (sx, sy, 0.22), M['alu'], parent, seg=12)
        box(name + '_rail', (0.02, 0.40, 0.012), (sx, 0, 0.42), M['alu'], parent, 0.003)


def build_table(M, name, x0, x1, y):
    L = x1 - x0
    cx = (x0 + x1) / 2
    box(name + '_top', (L, 0.70, 0.025), (cx, y, 0.735), M['oak'], None, 0.004)
    box(name + '_edge', (L, 0.004, 0.026), (cx, y - 0.351, 0.735), M['fixture'], None, 0.0)
    for x in (x0 + 0.08, cx, x1 - 0.08):
        box(name + '_post', (0.05, 0.05, 0.70), (x, y + 0.12, 0.37), M['black'], None, 0.004)
        box(name + '_foot', (0.06, 0.62, 0.03), (x, y + 0.02, 0.015), M['black'], None, 0.004)
        box(name + '_arm', (0.05, 0.60, 0.035), (x, y, 0.705), M['black'], None, 0.004)
    box(name + '_panel', (L - 0.16, 0.012, 0.34), (cx, y + 0.30, 0.52), M['perf'], None, 0.002)
    box(name + '_tray', (L - 0.3, 0.12, 0.05), (cx, y + 0.18, 0.66), M['black'], None, 0.003)
    # power/data boxes on the table centre line
    for x in np.arange(x0 + 0.55, x1 - 0.3, 1.1):
        box(name + '_pwr', (0.16, 0.06, 0.035), (float(x), y + 0.27, 0.765), M['alu_dark'], None, 0.004)


def build_laptop(M, img_mat, loc, rot_z=0.0, name='lap', open_deg=104.0, mat='alu'):
    e = empty(name, loc=loc, rot=(0, 0, rot_z))
    box(name + '_base', (0.31, 0.215, 0.012), (0, 0, 0.006), M[mat], e, 0.004)
    box(name + '_kbd', (0.27, 0.10, 0.002), (0, -0.01, 0.0125), M['keys'], e, 0.0005)
    hinge = empty(name + '_hinge', loc=(0, 0.105, 0.012), rot=(math.radians(90 - open_deg), 0, 0), parent=e)
    box(name + '_lid', (0.31, 0.006, 0.212), (0, 0.003, 0.106), M[mat], hinge, 0.003)
    box(name + '_bz', (0.304, 0.001, 0.206), (0, -0.0003, 0.106), M['bezel'], hinge, 0.0)
    plane(name + '_scr', 0.28, 0.18, img_mat, hinge, loc=(0, -0.0012, 0.110), rot=(math.radians(90), 0, 0))
    return e


def build_props(M, x, y, rng, k):
    r = rng.random()
    if r < 0.4:
        c = cyl('bottle', 0.035, 0.22, (x + 0.3, y + 0.12, 0.86), M['bottle'], None, seg=24, bev=0.0)
        cyl('bottle_cap', 0.022, 0.035, (x + 0.3, y + 0.12, 0.985), M['cap'], None, seg=16)
    elif r < 0.7:
        c = cyl('cup', 0.041, 0.095, (x + 0.28, y + 0.05, 0.795), M['ceramic'], None, seg=28)
    n = box('notebook', (0.21, 0.148, 0.012), (x - 0.30, y - 0.10, 0.754), M['leather' if k % 2 else 'paper'],
            None, 0.002, rot=(0, 0, float(rng.uniform(-0.3, 0.3))))


# ----------------------------------------------------------------------------------------------
# people (seen from behind only; no face is modelled)
# ----------------------------------------------------------------------------------------------
def fold_displace(ob, name, scale, noise, strength, parent):
    """Cloth folds / hair strands as real geometry: noise displacement, stretched by a scaled empty."""
    tex = bpy.data.textures.new(name + '_tex', 'CLOUDS')
    tex.noise_scale = noise
    tex.noise_depth = 2
    e = empty(name + '_texspace', parent=parent)
    e.scale = scale
    d = ob.modifiers.new('folds', 'DISPLACE')
    d.texture = tex
    d.texture_coords = 'OBJECT'
    d.texture_coords_object = e
    d.strength = strength
    d.mid_level = 0.5
    return ob


PEOPLE = []   # every person mesh: excluded from the room downlights, rim-lit from the front only


def person_mesh(ob):
    PEOPLE.append(ob)
    return ob


def build_person(M, name, loc, rot_deg, style, voxel, near=False):
    kind, top, extra = style
    root = empty(name, loc=loc, rot=(0, 0, math.radians(rot_deg)))
    build_tchair(M, root, name + '_chair', M['shell'] if sum(map(ord, name)) % 2 else M['shell2'])
    body = empty(name + '_body', loc=(0, 0, 0.45), parent=root)
    o = Vector((0, 0, -0.45))

    def P(x, y, z):
        return tuple(Vector((x, y, z)) + o)

    # slouched seated torso: rounded upper back, shoulders and head forward of the hips
    cloth = bmesh.new()
    bm_ellip(cloth, P(0, 0.02, 0.57), (0.18, 0.16, 0.11))
    for sx in (-1, 1):
        bm_capsule(cloth, P(0.1 * sx, 0.04, 0.56), P(0.11 * sx, 0.44, 0.55), 0.08, 0.065)
        bm_capsule(cloth, P(0.11 * sx, 0.44, 0.53), P(0.12 * sx, 0.48, 0.08), 0.055, 0.045)
        bm_ellip(cloth, P(0.158 * sx, 0.085, 1.05), (0.075, 0.07, 0.058))
        bm_capsule(cloth, P(0.195 * sx, 0.08, 1.02), P(0.215 * sx, 0.24, 0.83), 0.05, 0.043)
        bm_capsule(cloth, P(0.215 * sx, 0.24, 0.83), P(0.12 * sx, 0.52, 0.79), 0.041, 0.034)
    bm_ellip(cloth, P(0, 0.025, 0.75), (0.155, 0.108, 0.15))
    bm_ellip(cloth, P(0, 0.06, 0.94), (0.175, 0.125, 0.15))
    if kind in ('kandura', 'abaya'):
        bm_capsule(cloth, P(0, 0.02, 0.50), P(0, 0.32, 0.12), 0.2, 0.2)
    HX, HY, HZ = 0.0, 0.125, 1.30          # head centre (forward and slightly down: looking at the laptop)
    fold_scale = (2.6, 2.6, 0.7)           # horizontal wrinkles across the back
    head = bmesh.new()
    if kind == 'kandura':
        bm_ellip(head, P(0, HY, HZ + 0.02), (0.09, 0.1, 0.112))
        for i in range(9):
            t = i / 8.0
            bm_ellip(head, P(0, HY - 0.05 - 0.09 * t, HZ + 0.04 - 0.36 * t), (0.088 + 0.11 * t, 0.024, 0.05),
                     Euler((math.radians(-16), 0, 0)).to_matrix())
        agal = bmesh.new()
        bm_torus(agal, P(0, HY, HZ + 0.075), 0.09, 0.011, rot=Euler((math.radians(-16), 0, 0)).to_matrix())
        bm_torus(agal, P(0, HY, HZ + 0.05), 0.094, 0.011, rot=Euler((math.radians(-16), 0, 0)).to_matrix())
        person_mesh(obj_from_bm(name + '_agal', agal, M['agal'], body, smooth=True))
        c = person_mesh(remeshed(name + '_cloth', cloth, M['kandura'], body, voxel))
        fold_displace(c, name + '_cf', (0.5, 0.5, 2.5), 0.05, 0.012, body)
        g = person_mesh(remeshed(name + '_ghutra', head, M['ghutra'], body, voxel * 0.7, 4))
        fold_displace(g, name + '_gf', (0.35, 0.35, 3.0), 0.035, 0.010, body)   # vertical drape folds
    elif kind in ('abaya', 'hijab'):
        bm_ellip(head, P(0, HY, HZ), (0.097, 0.11, 0.12))
        bm_ellip(head, P(0, 0.07, 1.13), (0.17, 0.115, 0.12))
        bm_ellip(head, P(0, 0.035, 1.06), (0.21, 0.095, 0.15))
        c = person_mesh(remeshed(name + '_cloth', cloth, M[top], body, voxel))
        fold_displace(c, name + '_cf', fold_scale, 0.045, 0.016, body)
        sc = person_mesh(remeshed(name + '_scarf', head, M[extra], body, voxel * 0.7, 4))
        fold_displace(sc, name + '_sf', (0.6, 0.6, 2.0), 0.04, 0.008, body)
    else:   # 'short' hair or 'bun', shirt or jacket with a collar
        hair = bmesh.new()
        skin = bmesh.new()
        bm_ellip(hair, P(0, HY + 0.002, HZ + 0.032), (0.095, 0.108, 0.114))
        bm_ellip(hair, P(0, HY - 0.04, HZ - 0.035), (0.08, 0.065, 0.07))      # back of the head to the nape
        if kind == 'bun':
            bm_ellip(hair, P(0, HY - 0.10, HZ + 0.06), (0.05, 0.045, 0.046))
            bm_capsule(hair, P(0, HY - 0.08, HZ - 0.02), P(0, HY - 0.07, HZ - 0.11), 0.065, 0.05)
        bm_ellip(skin, P(0, HY + 0.01, HZ), (0.079, 0.094, 0.104))
        bm_capsule(skin, P(0, 0.075, 1.08), P(0, HY - 0.005, HZ - 0.07), 0.06, 0.057)
        for sx in (-1, 1):
            bm_ellip(skin, P(0.081 * sx, HY + 0.012, HZ - 0.005), (0.014, 0.026, 0.032))
        c = person_mesh(remeshed(name + '_top', cloth, M[top], body, voxel))
        fold_displace(c, name + '_cf', fold_scale, 0.045, 0.016, body)
        # collar: a turned-down band around the neck base, higher at the back
        col = bmesh.new()
        tilt = Euler((math.radians(-24), 0, 0)).to_matrix()
        bm_torus(col, P(0, 0.085, 1.115), 0.072, 0.016, rot=tilt, n1=40, n2=10)
        bm_torus(col, P(0, 0.083, 1.095), 0.082, 0.012, rot=tilt, n1=40, n2=10)
        person_mesh(obj_from_bm(name + '_collar', col, M[top + '_c'], body, smooth=True))
        h = person_mesh(remeshed(name + '_hair', hair, M[extra], body, 0.0055 if near else 0.0075, 3))
        fold_displace(h, name + '_hs', (0.22, 0.22, 2.4), 0.008, 0.013, body)      # strand clumps
        person_mesh(remeshed(name + '_skin', skin, M['skin' if sum(map(ord, name)) % 3 else 'skin2'], body,
                             voxel * 0.75, 6))
        head.free()
    return root, body


# ----------------------------------------------------------------------------------------------
# the hologram: agent node graph (3-fold symmetric so a 120-degree turn per loop is seamless)
# ----------------------------------------------------------------------------------------------
G_CENTRE = Vector((0.55, 5.5, 2.14))
G_SCALE = 1.0
K_PULSE = 3                 # pulse cycles per loop (3.33 s each)
LEAF_PH = (0.0, 0.05, 0.10)
HUB_PH = (0.22,)            # hub->core pulse leaves the hub as the leaf pulses arrive


def graph_layout():
    nodes = {'core': Vector((0, 0, 0))}
    kinds = {'core': 'core'}
    edges = []
    for b in range(3):
        a = 2 * math.pi * b / 3
        h = 'h%d' % b
        nodes[h] = Vector((0.42 * math.cos(a), 0.42 * math.sin(a), 0.10))
        kinds[h] = 'hub'
        edges.append(('core', h, 'main'))
        for j in range(3):
            aj = a + (j - 1) * 0.62
            rj = (0.82, 0.92, 0.84)[j]
            l = 'l%d%d' % (b, j)
            nodes[l] = Vector((rj * math.cos(aj), rj * math.sin(aj), (-0.20, 0.24, 0.02)[j]))
            kinds[l] = 'leaf_m' if j == 1 else 'leaf'
            edges.append((h, l, 'branch'))
        s = 's%d' % b
        asb = a + math.pi / 3
        nodes[s] = Vector((1.04 * math.cos(asb), 1.04 * math.sin(asb), -0.06))
        kinds[s] = 'sat'
        t = 't%d' % b
        nodes[t] = Vector((0.30 * math.cos(asb), 0.30 * math.sin(asb), 0.44))
        kinds[t] = 'top'
        edges.append(('core', t, 'cross'))
        edges.append((t, h, 'cross'))
    for b in range(3):
        nb = (b + 1) % 3
        edges.append(('l%d2' % b, 's%d' % b, 'cross'))
        edges.append(('s%d' % b, 'l%d0' % nb, 'cross'))
        edges.append(('t%d' % b, 'h%d' % nb, 'cross'))
    for k in nodes:
        nodes[k] = nodes[k] * G_SCALE
    return nodes, kinds, edges


def bm_tube(bm, p0, p1, r, seg=10):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    Mx = Matrix.Translation((p0 + p1) / 2) @ q.to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=False, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=d.length,
                          matrix=Mx)


def bm_ball(bm, c, r, seg=20):
    Mx = Matrix.Translation(Vector(c)) @ Matrix.Diagonal((r, r, r, 1.0))
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1.0, matrix=Mx)


def holo_only(ob):
    """Hologram parts are light, not matter: no shadows, no diffuse bounce (point lights do the spill)."""
    ob.visible_shadow = False
    ob.visible_diffuse = False
    return ob


def build_graph(M):
    HC = {k: hexl(v) for k, v in dict(cyan='#22D3EE', azure='#4C8EF7', magenta='#D946EF', amber='#F59E0B',
                                      gold='#E0B843', white='#D8F6FF').items()}
    mats = {}
    mats['main'], _ = holo_mat('holo_main', HC['cyan'], 5.0, 1.4)
    mats['branch'], _ = holo_mat('holo_branch', HC['azure'], 5.5, 1.4)
    mats['cross'], _ = holo_mat('holo_cross', HC['azure'], 2.6, 1.6, 0.8)
    mats['glow_c'], _ = holo_mat('holo_glow_c', HC['cyan'], 0.8, 3.0, 0.5)
    mats['hub'], _ = holo_mat('holo_hub', HC['cyan'], 4.0, 1.0)
    mats['leaf'], _ = holo_mat('holo_leaf', HC['azure'], 3.4, 1.0)
    mats['leaf_m'], _ = holo_mat('holo_leaf_m', HC['magenta'], 4.5, 1.0)
    mats['sat'], _ = holo_mat('holo_sat', HC['amber'], 6.0, 1.0)
    mats['top'], _ = holo_mat('holo_top', HC['cyan'], 6.0, 1.0)
    mats['hot'], _ = holo_mat('holo_hot', HC['white'], 7.0, 0.8)
    mats['core'], core_s = holo_mat('holo_core', HC['gold'], 14.0, 0.7)
    mats['core_glow'], core_g = holo_mat('holo_core_glow', HC['gold'], 2.2, 3.5, 0.45)
    mats['ring'], _ = holo_mat('holo_ring', HC['gold'], 7.0, 1.2)
    mats['pulse'], _ = holo_mat('holo_pulse', HC['white'], 28.0, 0.8)
    mats['pulse_glow'], _ = holo_mat('holo_pulse_glow', HC['white'], 2.5, 2.6, 0.7)

    root = empty('graph_root', loc=G_CENTRE)
    spin = empty('graph_spin', parent=root)
    nodes, kinds, edges = graph_layout()
    R_NODE = {'hub': 0.040, 'leaf': 0.031, 'leaf_m': 0.033, 'sat': 0.024, 'top': 0.024}
    # edges, grouped by look; each edge stops at the node surfaces
    for kind_e, r in (('main', 0.0055), ('branch', 0.0048), ('cross', 0.0032)):
        bm = bmesh.new()
        bmg = bmesh.new()
        for a, b, k in edges:
            if k != kind_e:
                continue
            pa, pb = nodes[a], nodes[b]
            d = (pb - pa).normalized()
            ra = 0.09 if a == 'core' else R_NODE[kinds[a]]
            rb = 0.09 if b == 'core' else R_NODE[kinds[b]]
            bm_tube(bm, pa + d * ra * 0.9, pb - d * rb * 0.9, r)
            if kind_e == 'main':
                bm_tube(bmg, pa + d * ra * 1.4, pb - d * rb * 1.4, r * 2.5, 12)
        holo_only(obj_from_bm('edges_' + kind_e, bm, mats[kind_e], spin, smooth=True))
        if kind_e == 'main':
            holo_only(obj_from_bm('edges_glow_' + kind_e, bmg, mats['glow_c'], spin, smooth=True))
        else:
            bmg.free()
    # nodes, grouped by kind; each with a hot white kernel
    hot = bmesh.new()
    for kind_n in ('hub', 'leaf', 'leaf_m', 'sat', 'top'):
        bm = bmesh.new()
        for n, k in kinds.items():
            if k == kind_n:
                bm_ball(bm, nodes[n], R_NODE[k], 24)
                bm_ball(hot, nodes[n], R_NODE[k] * 0.32, 12)
        holo_only(obj_from_bm('nodes_' + kind_n, bm, mats[kind_n], spin, smooth=True))
    holo_only(obj_from_bm('node_kernels', hot, mats['hot'], spin, smooth=True))
    # hub halos: thin rings around each hub, perpendicular to the hub's radius (3-fold symmetric)
    bm = bmesh.new()
    for b in range(3):
        a = 2 * math.pi * b / 3
        bm_torus(bm, nodes['h%d' % b], 0.062 * G_SCALE / 0.82, 0.0022,
                 rot=Euler((0, math.radians(90), a)).to_matrix(), n1=40, n2=6)
    holo_only(obj_from_bm('hub_halos', bm, mats['main'], spin, smooth=True))
    # gold core: bright sphere, soft glow shell, two horizontal rings (rotationally symmetric)
    bm = bmesh.new()
    bm_ball(bm, (0, 0, 0), 0.075, 32)
    holo_only(obj_from_bm('core', bm, mats['core'], spin, smooth=True))
    bm = bmesh.new()
    bm_ball(bm, (0, 0, 0), 0.125, 32)
    holo_only(obj_from_bm('core_glow', bm, mats['core_glow'], spin, smooth=True))
    bm = bmesh.new()
    bm_torus(bm, (0, 0, 0), 0.155, 0.0032, n1=64, n2=6)
    bm_torus(bm, (0, 0, -0.014), 0.19, 0.0022, n1=72, n2=6)
    holo_only(obj_from_bm('core_rings', bm, mats['ring'], spin, smooth=True))
    # ceiling projector that casts it
    zp = CEIL - G_CENTRE.z - 0.06
    cyl('projector', 0.11, 0.07, (0, 0, zp), M['fixture'], root, seg=48, bev=0.004)
    cyl('projector_stem', 0.02, 0.05, (0, 0, zp + 0.055), M['fixture'], root, seg=16)
    lens = cyl('projector_lens', 0.05, 0.004, (0, 0, zp - 0.037), mats['main'], root, seg=48)
    holo_only(lens)
    # pulses: identical model and colour; travel leaf->hub and hub->core
    pulses = []
    bm_p = bmesh.new()
    bm_ball(bm_p, (0, 0, 0), 0.0115, 16)
    me_p = bpy.data.meshes.new('pulse')
    bm_p.to_mesh(me_p)
    bm_p.free()
    me_p.shade_smooth()
    me_p.materials.append(mats['pulse'])
    bm_g = bmesh.new()
    bm_ball(bm_g, (0, 0, 0), 0.028, 16)
    me_g = bpy.data.meshes.new('pulse_glow')
    bm_g.to_mesh(me_g)
    bm_g.free()
    me_g.shade_smooth()
    me_g.materials.append(mats['pulse_glow'])
    for b in range(3):
        h = 'h%d' % b
        segs = [('l%d%d' % (b, j), h, LEAF_PH[j]) for j in range(3)] + [(h, 'core', HUB_PH[0])]
        for a, c, ph in segs:
            ra = 0.09 if a == 'core' else R_NODE[kinds[a]]
            rc = 0.09 if c == 'core' else R_NODE[kinds[c]]
            d = (nodes[c] - nodes[a]).normalized()
            ob = holo_only(link_obj(bpy.data.objects.new('pulse', me_p)))
            ob.parent = spin
            gl = holo_only(link_obj(bpy.data.objects.new('pulse_glow', me_g)))
            gl.parent = ob
            pulses.append((ob, nodes[a] + d * ra, nodes[c] - d * rc, ph))
    # light the room from the hologram (on the axis: invariant under the turn)
    Lc = bpy.data.lights.new('holo_cyan', 'POINT')
    Lc.energy = 75.0
    Lc.color = (0.35, 0.85, 1.0)
    Lc.shadow_soft_size = 0.6
    lc = link_obj(bpy.data.objects.new('holo_cyan', Lc))
    lc.parent = root
    lc.location = (0, 0, -0.1)
    Lg = bpy.data.lights.new('holo_gold', 'POINT')
    Lg.energy = 6.0
    Lg.color = (1.0, 0.74, 0.30)
    Lg.shadow_soft_size = 0.1
    lg = link_obj(bpy.data.objects.new('holo_gold', Lg))
    lg.parent = root
    return root, spin, pulses, core_s, core_g, Lg


def smooth01(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def pulse_state(t, ph):
    u = (K_PULSE * t + ph) % 1.0
    vis = smooth01(0.0, 0.10, u) * (1.0 - smooth01(0.80, 0.88, u))
    return u, vis


def core_flash(t):
    """Gold core brightens each time the hub->core pulses arrive (u ~ 0.84)."""
    u = (K_PULSE * t + HUB_PH[0]) % 1.0
    d = (u - 0.86 + 0.5) % 1.0 - 0.5
    return math.exp(-(d / 0.06) ** 2)


# ----------------------------------------------------------------------------------------------
# lights
# ----------------------------------------------------------------------------------------------
def build_lights(M):
    # recessed downlights over the table blocks (evening presentation mode: pools on the tables, dark ceiling)
    for x in (-2.35, 2.35):
        for i, y in enumerate(ROWS):
            s = bpy.data.lights.new('down', 'SPOT')
            s.energy = 150.0 + 12.0 * i
            s.color = kelvin(3100)
            s.spot_size = math.radians(80)
            s.spot_blend = 0.75
            s.shadow_soft_size = 0.05
            ob = link_obj(bpy.data.objects.new('down', s))
            ob.location = (x, y - 0.15, CEIL - 0.02)
            cyl('down_trim', 0.07, 0.006, (x, y - 0.15, CEIL - 0.003), M['fixture'], None, seg=32)
            cyl('down_disc', 0.05, 0.004, (x, y - 0.15, CEIL - 0.007), M['led'], None, seg=24)
    # warm wall washers on the front feature wall either side of the display
    for x in (-1.95, 1.95):
        s = bpy.data.lights.new('wash', 'SPOT')
        s.energy = 150.0
        s.color = kelvin(3000)
        s.spot_size = math.radians(60)
        s.spot_blend = 0.8
        s.shadow_soft_size = 0.04
        ob = link_obj(bpy.data.objects.new('wash', s))
        ob.location = (x, YF - 0.55, CEIL - 0.03)
        ob.rotation_euler = (math.radians(28), 0, 0)
        cyl('wash_disc', 0.045, 0.006, (x, YF - 0.55, CEIL - 0.004), M['led'], None, seg=24)


def bake_modifiers():
    """Evaluate remesh/displace/array once and keep the result as plain meshes, so the motion-blur
    sub-frame evaluations do not re-run them (they are static shapes; all motion is object-level)."""
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in [o for o in bpy.data.objects if o.type == 'MESH' and len(o.modifiers)]:
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        ob.modifiers.clear()
        ob.data = me


def link_people_lights():
    """Trainees are lit only from the front (display glow, hologram, a cool rim): the room downlights and
    wall washers skip them, so they stay true silhouettes with a rim instead of evenly lit figures."""
    col = bpy.data.collections.new('people')
    bpy.context.scene.collection.children.link(col)
    for ob in PEOPLE:
        col.objects.link(ob)
    try:
        for L in [o for o in bpy.data.objects if o.type == 'LIGHT' and o.name.startswith(('down', 'wash'))]:
            L.light_linking.receiver_collection = col
        for co in col.collection_objects:
            co.light_linking.link_state = 'EXCLUDE'
        a = bpy.data.lights.new('rim', 'AREA')
        a.shape = 'RECTANGLE'
        a.size, a.size_y = 4.5, 1.2
        a.energy = 140.0
        a.color = (0.62, 0.80, 1.0)
        rim = link_obj(bpy.data.objects.new('rim', a))
        rim.location = (0.0, YF - 0.4, 2.7)
        rim.rotation_euler = (math.radians(-70), 0, 0)    # faces back down the room, from the display wall
        col2 = bpy.data.collections.new('people_rim')
        bpy.context.scene.collection.children.link(col2)
        for ob in PEOPLE:
            col2.objects.link(ob)
        rim.light_linking.receiver_collection = col2       # INCLUDE: lights the trainees only
    except Exception as e:
        print(TAG, 'light linking unavailable:', e)


# ----------------------------------------------------------------------------------------------
# camera & animation
# ----------------------------------------------------------------------------------------------
CAM_BASE = Vector((-0.30, -0.95, 1.45))
CAM_TGT = Vector((0.12, 8.0, 1.58))


def cam_state(f):
    th = 2 * math.pi * (f - 1) / NF
    pos = CAM_BASE + Vector((0.20 * math.sin(th), 0.16 * (1 - math.cos(th)) * 0.5, 0.012 * math.sin(2 * th)))
    tgt = CAM_TGT + Vector((0.10 * math.sin(th + 0.5), 0.0, 0.03 * math.cos(th)))
    rot = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
    return pos, rot


def animate(cam, graph, people):
    root, spin, pulses, core_s, core_g, Lg = graph
    for f in range(-2, NF + 5):
        t = (f - 1) / NF
        th = 2 * math.pi * t
        pos, rot = cam_state(f)
        cam.location = pos
        cam.rotation_euler = rot
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        spin.rotation_euler = (0, 0, 2 * math.pi / 3 * t)
        spin.keyframe_insert('rotation_euler', frame=f)
        root.location = G_CENTRE + Vector((0, 0, 0.012 * math.sin(th)))
        root.keyframe_insert('location', frame=f)
        for ob, pa, pb, ph in pulses:
            u, vis = pulse_state(t, ph)
            e = u / 0.88
            ob.location = pa.lerp(pb, min(e, 1.0))
            sc = max(vis, 0.0)
            ob.scale = (sc, sc, sc)
            ob.keyframe_insert('location', frame=f)
            ob.keyframe_insert('scale', frame=f)
        fl = core_flash(t)
        breath = 0.5 + 0.5 * math.sin(2 * th * 2)
        core_s.default_value = 16.0 * (1.0 + 0.5 * fl + 0.08 * breath)
        core_s.keyframe_insert('default_value', frame=f)
        core_g.default_value = 1.6 * (1.0 + 0.8 * fl + 0.1 * breath)
        core_g.keyframe_insert('default_value', frame=f)
        Lg.energy = 14.0 * (1.0 + 0.9 * fl)
        Lg.keyframe_insert('energy', frame=f)
        for i, b in enumerate(people):
            lean = -2.0 - 7.0 * ((i * 0.618) % 1.0)          # most lean a little toward their laptop
            b.rotation_euler = (math.radians(lean + 1.0 * math.sin(th + i * 2.0) + 0.5 * math.sin(2 * th + i)), 0.0,
                                math.radians(1.3 * math.sin(th + i * 1.3)))
            b.keyframe_insert('rotation_euler', frame=f)
    for ob in bpy.data.objects:
        if ob.type == 'LIGHT':
            ob.visible_camera = False
        elif ob.type == 'MESH':
            ob.cycles.use_deform_motion = False   # everything moves as whole objects: skip deform blur      # area/point lights must not show as glowing surfaces in shot
    for act in bpy.data.actions:
        for fc in iter_fcurves(act):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'


# ----------------------------------------------------------------------------------------------
# scene assembly
# ----------------------------------------------------------------------------------------------
WORLD_STRENGTH = 0.8
# (row, seat x, style) ; style = (kind, top/body material, head material)
SEATS = [
    (0, -1.22, ('short', 'shirt_navy', 'hair')),
    (0, 1.25, ('hijab', 'knit_sand', 'scarf_navy')),
    (1, -2.40, ('short', 'shirt_char', 'hair')),
    (1, -1.22, ('hijab', 'knit_rose', 'scarf_sand')),
    (1, 1.25, ('short', 'shirt_blue', 'hair')),
    (1, 2.45, ('bun', 'shirt_char', 'hair2')),
    (2, -3.50, ('short', 'shirt_beige', 'hair')),
    (2, -2.40, ('bun', 'knit_rose', 'hair')),
    (2, -1.22, ('short', 'shirt_taupe', 'hair2')),
    (2, 1.25, ('abaya', 'abaya', 'abaya')),
    (2, 2.45, ('short', 'knit_sand', 'hair2')),
    (3, -3.50, ('hijab', 'shirt_char', 'scarf_mauve')),
    (3, -1.22, ('short', 'shirt_blue', 'hair2')),
    (3, 1.25, ('short', 'shirt_beige', 'hair')),
    (3, 2.45, ('bun', 'knit_sand', 'hair')),
    (3, 3.55, ('short', 'shirt_navy', 'hair')),
]
EMPTY_SEATS = [(0, -2.40), (1, 3.55), (2, 3.55), (3, -2.40), (0, 2.45)]


def build_scene(preview, ui_dir):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    rng = np.random.default_rng(42)
    M = build_materials()
    build_world(WORLD_STRENGTH)

    imgs = []
    sky_img = np_to_image('skyline', soften(skyline(), 2.5), path=os.path.join(ui_dir, '.skyline.png'))
    imgs.append(sky_img)
    build_room(M, rng, backdrop_mat(sky_img, 0.8))
    lap_imgs = [np_to_image('lap%d' % i, laptop_ui(i), path=os.path.join(ui_dir, '.lap%d.png' % i)) for i in range(5)]
    imgs += lap_imgs
    lap_mats = [no_light(screen_mat('lapscr%d' % i, lap_imgs[i], 3.0)) for i in range(5)]
    front_img = np_to_image('front', front_ui(), path=os.path.join(ui_dir, '.front.png'))
    imgs.append(front_img)
    fm = no_light(screen_mat('front_screen', front_img, 0.6))
    for n in fm.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            n.inputs['Specular IOR Level'].default_value = 0.08
            n.inputs['Roughness'].default_value = 0.5
    build_display(M, fm)
    for im in imgs:
        im.pack()

    # tables: two blocks per row either side of the centre aisle
    for r, y in enumerate(ROWS):
        build_table(M, 'tL%d' % r, -4.1, -0.62, y)
        build_table(M, 'tR%d' % r, 0.62, 4.1, y)
    people = []
    k = 0
    for (r, x, style) in SEATS:
        y = ROWS[r]
        kind, top, extra = style
        if kind == 'kandura':
            style = ('kandura', 'kandura', 'ghutra')
        voxel = (0.010, 0.012, 0.018, 0.022)[r]      # back rows are far and soft: coarser
        jitter = float(rng.uniform(-0.06, 0.06))
        _, body = build_person(M, 'p%d' % k, (x + jitter, y - 0.62, 0), float(rng.uniform(-7, 7)), style, voxel,
                               near=(r == 0))
        people.append(body)
        build_laptop(M, lap_mats[k % 5], (x + jitter * 0.5, y - 0.13, 0.7475), math.radians(float(rng.uniform(-6, 6))),
                     'lap%d' % k, float(rng.uniform(100, 110)), 'alu' if k % 3 else 'spacegrey')
        build_props(M, x, y, rng, k)
        k += 1
    for (r, x) in EMPTY_SEATS:
        y = ROWS[r]
        ch = empty('chair_e%d' % k, loc=(x + float(rng.uniform(-0.1, 0.1)), y - 0.5, 0),
                   rot=(0, 0, math.radians(float(rng.uniform(-15, 15)))))
        build_tchair(M, ch, 'chair_e%d' % k, M['shell'])
        if rng.random() < 0.6:
            build_laptop(M, lap_mats[k % 5], (x, y - 0.13, 0.7475), math.radians(float(rng.uniform(-8, 8))),
                         'lap%d' % k, 104.0, 'alu')
        k += 1

    # plants in the front corners
    build_snake_plant(M, 'snake1', (-3.9, 9.2, 0), 1.25, rng)
    build_snake_plant(M, 'snake2', (3.9, 9.25, 0), 1.1, rng)

    build_lights(M)
    graph = build_graph(M)
    link_people_lights()
    bake_modifiers()

    camd = bpy.data.cameras.new('cam')
    camd.lens = 50.0
    camd.sensor_width = 36.0
    camd.dof.use_dof = True
    camd.dof.focus_object = graph[0]
    camd.dof.aperture_fstop = 1.4
    camd.dof.aperture_blades = 7
    camd.dof.aperture_rotation = math.radians(10)
    camd.clip_start = 0.05
    camd.clip_end = 500
    cam = link_obj(bpy.data.objects.new('camera', camd))
    scn.camera = cam
    animate(cam, graph, people)


def setup_render(res, samples, preview):
    scn = bpy.context.scene
    r = scn.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y = res
    r.resolution_percentage = 100
    r.fps = FPS
    scn.frame_start, scn.frame_end = 1, NF
    r.use_persistent_data = True
    r.use_motion_blur = not preview
    r.motion_blur_shutter = 0.5
    r.film_transparent = False
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_depth = '16'
    r.image_settings.color_mode = 'RGB'
    c = scn.cycles
    c.device = 'CPU'
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.05 if not preview else 0.08
    c.adaptive_min_samples = 8
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    try:
        c.denoising_prefilter = 'ACCURATE'
        c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    except Exception:
        pass
    c.max_bounces = 3
    c.diffuse_bounces = 1
    c.glossy_bounces = 1
    c.transmission_bounces = 0
    c.transparent_max_bounces = 10
    c.volume_bounces = 0
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 4.0
    c.blur_glossy = 1.0
    try:
        c.use_fast_gi = True
        c.fast_gi_method = 'REPLACE'
        c.ao_bounces_render = 1
        scn.world.light_settings.distance = 6.0
    except Exception:
        pass
    try:
        c.use_light_tree = False      # ~15% faster here with no visible change in noise after OIDN
    except Exception:
        pass
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.use_animated_seed = True
    c.seed = 11
    vs = scn.view_settings
    vs.view_transform = 'AgX'
    for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try:
            vs.look = look
            break
        except Exception:
            continue
    vs.exposure = 1.3
    vs.gamma = 1.0

def finish(raw_path, out_path, frame):
    from PIL import Image
    img = bpy.data.images.load(raw_path)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    a = px.reshape(h, w, 4)[::-1, :, :3].copy()
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = (w - 1) / 2, (h - 1) / 2
    nx, ny = (xx - cx) / cx, (yy - cy) / cy * (h / w)
    r2 = nx * nx + ny * ny
    # lateral CA: scale red out, blue in, by a tiny amount at the edges
    def remap(ch, k):
        s = 1 + k * r2
        sx = np.clip(cx + (xx - cx) * s, 0, w - 1)
        sy = np.clip(cy + (yy - cy) * s, 0, h - 1)
        x0, y0 = np.floor(sx).astype(int), np.floor(sy).astype(int)
        x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
        fx, fy = sx - x0, sy - y0
        return (ch[y0, x0] * (1 - fx) * (1 - fy) + ch[y0, x1] * fx * (1 - fy) +
                ch[y1, x0] * (1 - fx) * fy + ch[y1, x1] * fx * fy)
    a[..., 0] = remap(a[..., 0], 0.0009)
    a[..., 2] = remap(a[..., 2], -0.0009)
    # indigo in the shadows so the image never goes grey/brown (brand ambient)
    lum0 = a.mean(-1, keepdims=True)
    a += np.array([0.010, 0.005, 0.024], np.float32) * np.clip(1 - lum0 / 0.3, 0, 1) ** 2
    vig = 1.0 - 0.20 * np.clip(r2 / 1.3, 0, 1) ** 1.4
    a *= vig[..., None]
    rng = np.random.default_rng(1000 + ((frame - 1) % NF))
    g = rng.normal(0, 1, (h, w)).astype(np.float32)
    lum = a.mean(-1, keepdims=True)
    a += g[..., None] * 0.010 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
    a = np.clip(a, 0, 1)
    dither = rng.random((h, w, 1)).astype(np.float32) / 255.0
    Image.fromarray(np.clip(a * 255 + dither * 255 - 0.5, 0, 255).round().astype(np.uint8)).save(out_path)



def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--end', type=int, default=NF)
    ap.add_argument('--res', default='1920x1080')
    ap.add_argument('--samples', type=int, default=16)
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--frames', default=None, help='optional comma list of frames (overrides start/end)')
    a = ap.parse_args(argv)
    res = tuple(int(v) for v in a.res.lower().split('x'))
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    build_scene(a.preview, a.out)
    setup_render(res, a.samples, a.preview)
    print('%s scene built in %.1fs' % (TAG, time.time() - t0), flush=True)
    try:
        cpu = [l.split(':', 1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')]
        print('%s cpu %s x%d' % (TAG, cpu[0] if cpu else '?', os.cpu_count() or 0), flush=True)
    except Exception:
        pass
    frames = [int(v) for v in a.frames.split(',')] if a.frames else range(a.start, a.end + 1)
    scn = bpy.context.scene
    for f in frames:
        t1 = time.time()
        scn.frame_set(f)
        raw = os.path.join(a.out, '.raw_%04d.png' % f)
        scn.render.filepath = raw
        bpy.ops.render.render(write_still=True)
        print('%s render-only %.1fs' % (TAG, time.time() - t1), flush=True)
        finish(raw, os.path.join(a.out, 'frame_%04d.png' % f), f)
        os.remove(raw)
        print('%s frame %d %.1fs' % (TAG, f, time.time() - t1), flush=True)
    for junk in ['.skyline.png', '.front.png'] + ['.lap%d.png' % i for i in range(5)]:
        try:
            os.remove(os.path.join(a.out, junk))
        except OSError:
            pass


if __name__ == '__main__':
    main()
