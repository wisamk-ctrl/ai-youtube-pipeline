#!/usr/bin/env python3
"""office-ai-work: AI changes the work in an office, it does not remove the people.

Premium Gulf office at blue hour. Slow looping dolly past the desks, shallow depth of field.
On the nearest monitor identical cool-blue task tiles flow off to one side, varied warm tasks
stay on the person's board, and one gold item arrives for them from the AI panel.

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Everything is built from nothing in code (Blender 5.3 bpy, Cycles CPU). 30 fps, 300-frame seamless loop.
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


C = {k: hexs(v) for k, v in dict(
    bg0='#0A101E', bg1='#0E1628', panel='#121A2B', panel2='#0F1A2A', track='#111827',
    grey='#5B667A', grey2='#3A4457', cream='#FFF3DC', white='#F4F7FB',
    azure='#3B82F6', azure2='#2F6BDA', azure_l='#4A8DF8', cyan='#22D3EE',
    amber='#F59E0B', amber2='#E38A0B', magenta='#D946EF', magenta2='#B735D2',
    coral='#FF8A5B', coral2='#F0704A', peach='#FFD2BC', gold='#D9B13B', gold_l='#F0D277',
    gold2='#B98F26', black='#000000', violet='#8B5CF6', sand='#E9C9A0').items()}


def draw_card(cv, kind, x, y, w, h, a=1.0, prog=0.0, glow=0.0):
    if a <= 0.003:
        return
    s = w / 290.0
    r = 20 * s
    cv.glow(x, y + 6 * s, w, h, r, C['black'], 0.55 * a, 10 * s)
    if kind == 'G' and glow > 0:
        cv.glow(x, y, w, h, r, C['gold'], 0.55 * glow * a, 26 * s)
    fills = {'B': (C['azure_l'], C['azure2']), 'W1': (C['amber'], C['amber2']),
             'W2': (C['magenta'], C['magenta2']), 'W3': (C['coral'], C['coral2']),
             'G': (C['gold_l'], C['gold2'])}
    c1, c2 = fills[kind]
    cv.rr(x, y, w, h, r, c1, a, c2)
    cv.rr(x + 2 * s, y + 2 * s, w - 4 * s, 3 * s, 2 * s, C['white'], 0.18 * a)  # top sheen
    X = lambda u: x + u * w
    Y = lambda v: y + v * h
    cr = C['cream']
    if kind == 'B':
        cv.rr(X(0.09), Y(0.11), 0.15 * w, 0.15 * w, 6 * s, C['white'], 0.85 * a)
        cv.rr(X(0.31), Y(0.13), 0.52 * w, 0.07 * h, 4 * s, C['white'], 0.75 * a)
        cv.rr(X(0.31), Y(0.26), 0.32 * w, 0.06 * h, 4 * s, C['white'], 0.45 * a)
        for i, ww in enumerate((0.80, 0.66, 0.74)):
            cv.rr(X(0.09), Y(0.52 + 0.13 * i), ww * w, 0.06 * h, 4 * s, C['white'], 0.32 * a)
    elif kind == 'W1':
        cv.rr(X(0.09), Y(0.11), 0.46 * w, 0.07 * h, 4 * s, cr, 0.85 * a)
        hs = (0.34, 0.58, 0.44, 0.78, 0.55, 0.66)
        for i, hh in enumerate(hs):
            bh = hh * 0.46 * h
            cv.rr(X(0.10 + i * 0.135), Y(0.80) - bh, 0.085 * w, bh, 4 * s, cr, 0.9 * a)
    elif kind == 'W2':
        cxx, cyy, ro = X(0.30), Y(0.46), 0.23 * h
        cv.arc(cxx, cyy, ro, ro * 0.62, 0, 2 * math.pi, cr, 0.28 * a)
        cv.arc(cxx, cyy, ro, ro * 0.62, 0, 4.4, cr, 0.95 * a)
        for i, ww in enumerate((0.34, 0.26, 0.30)):
            cv.rr(X(0.58), Y(0.30 + 0.14 * i), ww * w, 0.065 * h, 4 * s, cr, (0.85 - 0.2 * i) * a)
    elif kind == 'W3':
        cv.rr(X(0.08), Y(0.10), 0.84 * w, 0.46 * h, 10 * s, C['peach'], 0.92 * a)
        cv.poly([(X(0.14), Y(0.52)), (X(0.40), Y(0.24)), (X(0.62), Y(0.52))], C['coral2'], 0.9 * a)
        cv.poly([(X(0.46), Y(0.52)), (X(0.64), Y(0.33)), (X(0.84), Y(0.52))], C['coral'], 0.9 * a)
        cv.arc(X(0.75), Y(0.22), 0.055 * h, 0, 0, 2 * math.pi, cr, 0.95 * a)
        cv.rr(X(0.08), Y(0.64), 0.56 * w, 0.065 * h, 4 * s, cr, 0.85 * a)
    elif kind == 'G':
        cxx, cyy, rr_ = X(0.5), Y(0.40), 0.2 * h
        cv.arc(cxx, cyy, rr_ * 1.55, rr_ * 1.45, 0, 2 * math.pi, C['white'], 0.55 * a)
        cv.poly([(cxx, cyy - rr_), (cxx + rr_ * 0.8, cyy), (cxx, cyy + rr_), (cxx - rr_ * 0.8, cyy)], C['white'], 0.95 * a)
        cv.poly([(cxx, cyy - rr_ * 0.45), (cxx + rr_ * 0.36, cyy), (cxx, cyy + rr_ * 0.45), (cxx - rr_ * 0.36, cyy)],
                C['gold_l'], 0.9 * a)
        cv.rr(X(0.27), Y(0.74), 0.46 * w, 0.065 * h, 4 * s, C['white'], 0.8 * a)
    if kind in ('W1', 'W2', 'W3') and prog > 0:
        cv.rr(X(0.08), Y(0.88), 0.84 * w, 0.045 * h, 3 * s, C['black'], 0.22 * a)
        cv.rr(X(0.08), Y(0.88), 0.84 * w * prog, 0.045 * h, 3 * s, cr, 0.85 * a)


# ---- hero screen timeline (all in loop units T in [0,1)) ----
UI_W, UI_H = 1600, 1000
PAT = ['B', 'B', 'W1', 'B', 'B', 'G', 'B', 'B', 'W2', 'B', 'B', 'W3']
NS = len(PAT)
SP = 150.0              # lane spacing (px)
XE = -130.0             # lane entry x
XJ = 825.0              # junction x where warm cards lift to the board
LANE_Y, LW, LH = 588.0, 120.0, 104.0
BX, BY, BW, BH, BSP = 740.0, 185.0, 290.0, 250.0, 320.0
DL = 0.075              # lift / shift duration (loop units, 0.75 s)
DG = 0.10               # gold arrival duration
GSRC = (1320.0 - 4, 310.0 - 3.5, 8.0, 7.0)   # gold grows out of the AI panel from a point


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t) if t < 1 else 1.0


def ease3(t):
    t = min(max(t, 0.0), 1.0)
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def arrive_T(n):
    return (n + (XJ - XE) / SP) / NS


def lerp_rect(a, b, e):
    return tuple(a[i] + (b[i] - a[i]) * e for i in range(4))


def draw_static_chrome(cv):
    # header
    cv.rr(0, 0, UI_W, 70, 0, hexs('#0C1323'), 1.0)
    cv.arc(84, 35, 11, 0, 0, 2 * math.pi, C['grey'], 0.8)
    cv.rr(110, 28, 120, 14, 7, C['grey2'], 1.0)
    for i in range(4):
        cv.rr(300 + i * 110, 29, 80, 12, 6, C['grey2'], 0.8 if i else 1.0)
    cv.rr(300, 50, 80, 3, 1.5, C['cyan'], 0.8)
    cv.arc(1500, 35, 14, 0, 0, 2 * math.pi, hexs('#2A3346'), 1.0)
    cv.arc(1550, 35, 14, 0, 0, 2 * math.pi, hexs('#2A3346'), 1.0)
    # panels
    cv.rr(60, 100, 1000, 420, 22, C['panel'], 1.0)
    cv.rr(1100, 100, 440, 420, 22, C['cyan'], 0.45)
    cv.rr(1102, 102, 436, 416, 21, C['panel2'], 1.0)
    cv.rr(60, 560, 1540, 160, 22, C['track'], 1.0)
    cv.rr(90, 120, 90, 10, 5, C['grey2'], 1.0)
    cv.rr(1130, 120, 70, 10, 5, hexs('#1E4D5C'), 1.0)
    # bottom chart panel (static area chart)
    cv.rr(60, 750, 1480, 210, 22, hexs('#101828'), 1.0)
    xs = np.linspace(100, 1500, 60)
    ys1 = 900 - 70 * (0.5 + 0.35 * np.sin(xs / 140.0) + 0.15 * np.sin(xs / 47.0 + 1.0))
    ys2 = 900 - 55 * (0.45 + 0.3 * np.sin(xs / 190.0 + 2.0) + 0.12 * np.sin(xs / 61.0))
    for i in range(len(xs) - 1):
        cv.poly([(xs[i], ys1[i]), (xs[i + 1], ys1[i + 1]), (xs[i + 1], 930), (xs[i], 930)], C['cyan'], 0.16)
        cv.poly([(xs[i], ys1[i] - 1.6), (xs[i + 1], ys1[i + 1] - 1.6), (xs[i + 1], ys1[i + 1] + 1.6),
                 (xs[i], ys1[i] + 1.6)], C['cyan'], 0.9)
        cv.poly([(xs[i], ys2[i] - 1.4), (xs[i + 1], ys2[i + 1] - 1.4), (xs[i + 1], ys2[i + 1] + 1.4),
                 (xs[i], ys2[i] + 1.4)], C['magenta'], 0.75)


_CHROME = None


def hero_ui(frame):
    """RGB float32 (sRGB) image of the hero monitor for this frame. Exactly periodic over NF frames."""
    global _CHROME
    T = ((frame - 1) % NF) / float(NF)
    if _CHROME is None:
        cv = Canvas(UI_W, UI_H, C['bg0'], C['bg1'])
        draw_static_chrome(cv)
        _CHROME = cv.img.copy()
    cv = Canvas(UI_W, UI_H, C['bg0'], C['bg1'])
    cv.img = _CHROME.copy()

    # AI panel: soft waveform, periodic, swells gently when the gold item leaves it
    gold_ns = [n for n in range(int(NS * T) - 2 * NS, int(NS * T) + NS) if PAT[n % NS] == 'G']
    swell = sum(math.exp(-((T - arrive_T(n)) / 0.05) ** 2) for n in gold_ns)
    cv.clip = (1102, 102, 1538, 518)
    cv.glow(1250, 260, 140, 100, 50, C['cyan'], 0.10 + 0.10 * swell, 60)
    for i in range(22):
        ph = 2 * math.pi * (i * 0.11 + 2 * T)
        hh = 26 + 70 * (0.5 + 0.5 * math.sin(ph)) * (0.6 + 0.4 * math.sin(math.pi * i / 21)) * (1 + 0.35 * swell)
        cv.rr(1150 + i * 16, 310 - hh / 2, 8, hh, 4, C['cyan'], 0.75)
    cv.clip = (0, 0, UI_W, UI_H)

    # lane: rail glow on the right where the repetitive tiles flow off
    cv.clip = (60, 560, 1600, 720)
    cv.glow(1585, 560, 40, 160, 10, C['cyan'], 0.35, 40)
    cv.rr(1524, 572, 3, 136, 1.5, C['cyan'], 0.7)
    n_hi = int(math.floor(NS * T))
    n_lo = n_hi - int((UI_W - XE) / SP) - 2
    for n in range(n_lo, n_hi + 1):
        k = PAT[n % NS]
        x = XE + (NS * T - n) * SP
        if k == 'G':
            continue
        if k != 'B' and T >= arrive_T(n):
            continue
        a = 1.0
        sc = 1.0
        if k == 'B' and x > 1400:
            f = min((x - 1400) / 160.0, 1.0)
            a = 1.0 - f
            sc = 1.0 - 0.18 * f
        w, h = LW * sc, LH * sc
        draw_card(cv, k, x + (LW - w) / 2, LANE_Y + (LH - h) / 2, w, h, a)
    cv.clip = (0, 0, UI_W, UI_H)

    # board: warm cards and the gold item, a queue that shifts left as new ones arrive
    arrivals = [n for n in range(n_hi - 6 * NS, n_hi + 1) if PAT[n % NS] != 'B' and arrive_T(n) <= T]
    # also consider arrivals from the previous loop (negative n handled by modulo already)
    items = []
    for idx, n in enumerate(arrivals):
        later = arrivals[idx + 1:]
        kshift = sum(ease3((T - arrive_T(a)) / DL) for a in later)
        if kshift > 3.7:
            continue
        items.append((n, kshift))
    cv.clip = (60, 100, 1060, 520)
    for n, kshift in items:
        k = PAT[n % NS]
        ta = arrive_T(n)
        if T - ta < (DG if k == 'G' else DL):
            continue  # drawn in flight below
        x = BX - BSP * kshift
        a = min(max((x + 100) / 200.0, 0), 1)
        prog = min(max((T - ta - DL) / 0.55, 0), 1) * 0.9
        g = 1.0 - 0.45 * min(kshift, 1.0)
        draw_card(cv, k, x, BY, BW, BH, a, prog, glow=g)
    cv.clip = (0, 0, UI_W, UI_H)
    for n, kshift in items:
        k = PAT[n % NS]
        ta = arrive_T(n)
        if k == 'G' and T - ta < DG:
            e = ease3((T - ta) / DG)
            rct = lerp_rect(GSRC, (BX, BY, BW, BH), e)
            draw_card(cv, 'G', *rct, a=1.0, glow=e)   # opaque: no gold-over-cyan colour mixing
        elif k != 'G' and T - ta < DL:
            e = ease3((T - ta) / DL)
            rct = lerp_rect((XJ, LANE_Y, LW, LH), (BX, BY, BW, BH), e)
            draw_card(cv, k, *rct, a=1.0)
    # left rail
    cv.rr(0, 70, 40, UI_H - 70, 0, hexs('#0B1222'), 1.0)
    for i in range(5):
        cv.rr(10, 110 + i * 56, 20, 20, 6, C['grey2'] if i else C['cyan'], 0.9 if i else 0.7)
    return np.clip(cv.img, 0, 1)


def dashboard(variant, w=800, h=500, seed=0):
    rng = np.random.default_rng(100 + variant)
    cv = Canvas(w, h, hexs('#0B1120'), hexs('#0F172A'))
    s = w / 800.0
    cv.rr(0, 0, w, 36 * s, 0, hexs('#0C1323'), 1.0)
    cv.arc(24 * s, 18 * s, 7 * s, 0, 0, 2 * math.pi, C['grey'], 0.8)
    for i in range(3):
        cv.rr((60 + i * 70) * s, 13 * s, 50 * s, 9 * s, 4 * s, C['grey2'], 0.9)
    pal = [C['cyan'], C['azure'], C['magenta'], C['amber'], C['violet']]
    if variant == 0:
        cv.rr(20 * s, 56 * s, 480 * s, 420 * s, 14 * s, C['panel'], 1)
        for i in range(12):
            hh = (60 + 260 * rng.random()) * s
            c = pal[i % 2]
            cv.rr((48 + i * 37) * s, 450 * s - hh, 24 * s, hh, 4 * s, c, 0.9)
        cv.rr(520 * s, 56 * s, 260 * s, 200 * s, 14 * s, C['panel'], 1)
        cv.arc(650 * s, 156 * s, 70 * s, 46 * s, 0, 2 * math.pi, C['magenta'], 0.25)
        cv.arc(650 * s, 156 * s, 70 * s, 46 * s, 0, 4.0, C['magenta'], 0.95)
        cv.rr(520 * s, 276 * s, 260 * s, 200 * s, 14 * s, C['panel'], 1)
        for i in range(4):
            cv.rr(540 * s, (300 + i * 42) * s, (80 + 120 * rng.random()) * s, 18 * s, 6 * s, pal[(i + 1) % 4], 0.85)
    elif variant == 1:
        cv.rr(20 * s, 56 * s, 760 * s, 260 * s, 14 * s, C['panel'], 1)
        xs = np.linspace(40, 760, 40) * s
        ys = (260 - 120 * (0.5 + 0.3 * np.sin(xs / (90 * s)) + 0.2 * rng.random(40))) * s
        for i in range(39):
            cv.poly([(xs[i], ys[i]), (xs[i + 1], ys[i + 1]), (xs[i + 1], 300 * s), (xs[i], 300 * s)], C['cyan'], 0.2)
            cv.poly([(xs[i], ys[i] - 2 * s), (xs[i + 1], ys[i + 1] - 2 * s), (xs[i + 1], ys[i + 1] + 2 * s),
                     (xs[i], ys[i] + 2 * s)], C['cyan'], 0.95)
        for i in range(4):
            cv.rr((20 + i * 192) * s, 336 * s, 176 * s, 140 * s, 14 * s, C['panel'], 1)
            cv.rr((40 + i * 192) * s, 360 * s, 70 * s, 14 * s, 6 * s, C['grey2'], 1)
            cv.rr((40 + i * 192) * s, 400 * s, (60 + 70 * rng.random()) * s, 40 * s, 8 * s, pal[i], 0.9)
    elif variant == 2:
        for r_ in range(6):
            for c_ in range(10):
                v = rng.random()
                col = C['azure'] * (1 - v) + C['magenta'] * v
                cv.rr((24 + c_ * 52) * s, (60 + r_ * 66) * s, 46 * s, 58 * s, 8 * s, col, 0.35 + 0.6 * rng.random())
        cv.rr(560 * s, 60 * s, 220 * s, 420 * s, 14 * s, C['panel'], 1)
        for i in range(6):
            cv.rr(580 * s, (84 + i * 64) * s, 180 * s, 44 * s, 10 * s, pal[i % 4], 0.25)
            cv.rr(580 * s, (84 + i * 64) * s, (60 + 110 * rng.random()) * s, 44 * s, 10 * s, pal[i % 4], 0.85)
    else:
        for i in range(8):
            cv.rr(20 * s, (56 + i * 54) * s, 760 * s, 44 * s, 10 * s, C['panel'], 1)
            cv.arc(46 * s, (78 + i * 54) * s, 12 * s, 0, 0, 2 * math.pi, pal[i % 5], 0.9)
            cv.rr(72 * s, (70 + i * 54) * s, (160 + 200 * rng.random()) * s, 14 * s, 6 * s, C['grey2'], 1)
            cv.rr(620 * s, (68 + i * 54) * s, 130 * s, 20 * s, 10 * s, pal[(i + 2) % 5], 0.75)
    return np.clip(cv.img, 0, 1)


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


# ----------------------------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------------------------
def build_materials():
    M = {}
    # polished concrete floor with saw-cut joints, aggregate and wear
    m, nt, out = new_mat('concrete_floor')
    p = geo_pos(nt)
    big = NOISE(nt, p, 0.35, 3, 0.6)[0]
    mid = NOISE(nt, p, 3.0, 3, 0.6)[0]
    fine = NOISE(nt, p, 60.0, 1, 0.5)[0]
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 140
    link(nt, p, vor.inputs['Vector'])
    agg = MATH(nt, 'LESS_THAN', vor.outputs['Distance'], 0.12)
    base = RAMP(nt, MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', big, 0.7), MATH(nt, 'MULTIPLY', mid, 0.3)),
                [(0.30, hexl('#6E6C69')), (0.5, hexl('#86837E')), (0.72, hexl('#9A968F'))])
    base = MIXC(nt, MATH(nt, 'MULTIPLY', agg, 0.35), base, hexl('#5C5955'))
    sx = SEP(nt, p)
    jx = MATH(nt, 'PINGPONG', MATH(nt, 'ADD', sx[0], 0.2), 1.5)  # distance to joint every 3 m
    jy = MATH(nt, 'PINGPONG', MATH(nt, 'ADD', sx[1], 0.7), 1.5)
    joint = MATH(nt, 'MAXIMUM', MATH(nt, 'LESS_THAN', jx, 0.004), MATH(nt, 'LESS_THAN', jy, 0.004))
    base = MIXC(nt, MATH(nt, 'MULTIPLY', joint, 0.85), base, hexl('#2E2C2A'))
    rough = MATH(nt, 'ADD', 0.16, MATH(nt, 'MULTIPLY', NOISE(nt, p, 1.4, 2, 0.65)[0], 0.28))
    rough = MATH(nt, 'MAXIMUM', rough, MATH(nt, 'MULTIPLY', joint, 0.8))
    h = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', fine, 0.25), MATH(nt, 'MULTIPLY', joint, -1.0))
    nrm = BUMP(nt, h, 0.06, 0.01)
    b = principled(nt, **{'Base Color': base, 'Roughness': rough, 'Normal': nrm, 'Specular IOR Level': 0.55})
    link(nt, b.outputs[0], out.inputs[0])
    M['floor'] = m

    # oak desk top (wave grain along x)
    m, nt, out = new_mat('oak')
    oc = obj_coords(nt)
    w = nt.nodes.new('ShaderNodeTexWave')
    w.wave_type = 'BANDS'
    w.bands_direction = 'Y'
    w.inputs['Scale'].default_value = 2.2
    w.inputs['Distortion'].default_value = 14.0
    w.inputs['Detail'].default_value = 1.5
    link(nt, MIXVEC(nt, oc, (0.6, 9.0, 1.0)), w.inputs['Vector'])
    n2 = NOISE(nt, oc, 30, 1)[0]
    fac = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', w.outputs['Fac'], 0.75), MATH(nt, 'MULTIPLY', n2, 0.25))
    col = RAMP(nt, fac, [(0.15, hexl('#7E6650')), (0.55, hexl('#9A8166')), (0.9, hexl('#AE977C'))])
    b = principled(nt, **{'Base Color': col, 'Roughness': MATH(nt, 'ADD', 0.32, MATH(nt, 'MULTIPLY', n2, 0.2)),
                          'Coat Weight': 0.25, 'Coat Roughness': 0.12,
                          'Normal': BUMP(nt, w.outputs['Fac'], 0.03, 0.01)})
    link(nt, b.outputs[0], out.inputs[0])
    M['oak'] = m

    # black powder-coated steel
    m, nt, out = new_mat('powder_black')
    pn = NOISE(nt, obj_coords(nt), 400, 2)[0]
    b = principled(nt, **{'Base Color': hexl('#141516'), 'Roughness': 0.42, 'Normal': BUMP(nt, pn, 0.04, 0.005)})
    link(nt, b.outputs[0], out.inputs[0])
    M['black'] = m

    # brushed aluminium (anisotropic)
    m, nt, out = new_mat('alu')
    oc = obj_coords(nt)
    br = NOISE(nt, MIXVEC(nt, oc, (1.0, 400.0, 400.0)), 3.0, 2)[0]
    b = principled(nt, **{'Base Color': hexl('#C9CCCF'), 'Metallic': 1.0,
                          'Roughness': MATH(nt, 'ADD', 0.22, MATH(nt, 'MULTIPLY', br, 0.1)),
                          'Anisotropic': 0.6})
    link(nt, b.outputs[0], out.inputs[0])
    M['alu'] = m
    M['alu_dark'] = simple_mat('alu_dark', hexl('#3A3C40'), 0.35, 1.0)
    M['bezel'] = simple_mat('bezel', hexl('#0E0F11'), 0.38)
    M['keys'] = keyboard_mat()
    M['ceramic'] = simple_mat('ceramic', hexl('#E9E6E0'), 0.18, **{'Coat Weight': 0.4, 'Coat Roughness': 0.05})
    M['coffee'] = simple_mat('coffee', hexl('#2A1A10'), 0.08)
    M['leather'] = simple_mat('leather', hexl('#2B2420'), 0.55)
    M['paper'] = simple_mat('paper', hexl('#E8E4DA'), 0.8)
    M['pot'] = pot_mat()
    M['leaf'] = leaf_mat()
    M['soil'] = simple_mat('soil', hexl('#2A211A'), 0.95)
    M['trunk'] = simple_mat('trunk', hexl('#5A4632'), 0.8)
    M['wall'] = simple_mat('wall', hexl('#CFCAC2'), 0.85)
    M['ceiling'] = simple_mat('ceiling', hexl('#D8D6D2'), 0.9)
    M['mullion'] = simple_mat('mullion', hexl('#1C1E21'), 0.35, 0.8)
    M['chair'] = fabric_mat('chair_mesh', hexl('#1A1B1E'), 0.6, 300)
    M['chair_plastic'] = simple_mat('chair_plastic', hexl('#141416'), 0.45)
    M['glass'] = glass_mat()
    M['brass'] = simple_mat('brass', hexl('#C8A266'), 0.28, 1.0)
    M['shade'] = simple_mat('shade_black', hexl('#18181A'), 0.5)
    M['diffuser'] = emit_mat('diffuser', kelvin(2700), 9.0, hexl('#F2E8DA'))
    M['downlight'] = emit_mat('downlight', kelvin(3200), 12.0, hexl('#F2EEE8'))
    # people (cloth and hair)
    M['kandura'] = fabric_mat('kandura', hexl('#E9E7E2'), 0.8, 12, sheen=0.5, wrinkle=0.25)
    M['ghutra'] = fabric_mat('ghutra', hexl('#EFEDE8'), 0.8, 18, sheen=0.5, wrinkle=0.35)
    M['abaya'] = fabric_mat('abaya', hexl('#0D0D10'), 0.55, 14, sheen=0.8, wrinkle=0.3)
    M['shirt'] = fabric_mat('shirt', hexl('#9FB4CC'), 0.75, 16, sheen=0.3, wrinkle=0.3)
    M['trousers'] = fabric_mat('trousers', hexl('#24262B'), 0.8, 30, sheen=0.2, wrinkle=0.2)
    M['agal'] = simple_mat('agal', hexl('#0A0A0A'), 0.6)
    M['hair'] = simple_mat('hair', hexl('#120D0A'), 0.42, **{'Anisotropic': 0.5})
    M['skin'] = simple_mat('skin', hexl('#8C5E44'), 0.45, **{'Subsurface Weight': 0.25,
                                                             'Subsurface Radius': (0.8, 0.35, 0.2)})
    return M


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


def fabric_mat(name, col, rough, wscale, sheen=0.4, wrinkle=0.2):
    m, nt, out = new_mat(name)
    oc = obj_coords(nt)
    w = nt.nodes.new('ShaderNodeTexWave')
    w.bands_direction = 'X'
    w.inputs['Scale'].default_value = wscale * 0.25
    w.inputs['Distortion'].default_value = 6
    w.inputs['Detail'].default_value = 2
    link(nt, oc, w.inputs['Vector'])
    weave = NOISE(nt, oc, 900, 0)[0]
    h = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', w.outputs['Fac'], wrinkle), MATH(nt, 'MULTIPLY', weave, 0.05))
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


def emit_mat(name, colour, strength, base):
    m, nt, out = new_mat(name)
    no_light(m)
    b = principled(nt, **{'Base Color': base, 'Roughness': 0.6, 'Emission Color': colour + (1.0,),
                          'Emission Strength': strength})
    link(nt, b.outputs[0], out.inputs[0])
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


# ----------------------------------------------------------------------------------------------
# world, city
# ----------------------------------------------------------------------------------------------
SUN_DIR = Vector((-0.75, 1.0, 0.0)).normalized()
HORIZON = (0.15, 0.20, 0.34)


def build_world(strength):
    w = bpy.data.worlds.new('bluehour')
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
    d = tc.outputs['Generated']
    sx = SEP(nt, d)
    z = sx[2]
    fac = MATH(nt, 'POWER', MATH(nt, 'MAXIMUM', z, 0.0), 0.6)
    col = RAMP(nt, fac, [
        (0.0, HORIZON + (1,)),
        (0.12, (0.10, 0.16, 0.33, 1)),
        (0.35, (0.045, 0.09, 0.25, 1)),
        (0.70, (0.018, 0.04, 0.13, 1)),
        (1.0, (0.008, 0.017, 0.06, 1))])
    dp = nt.nodes.new('ShaderNodeVectorMath')
    dp.operation = 'DOT_PRODUCT'
    link(nt, d, dp.inputs[0])
    dp.inputs[1].default_value = tuple(SUN_DIR)
    g = MATH(nt, 'POWER', MATH(nt, 'MAXIMUM', dp.outputs['Value'], 0.0), 3.0)
    g = MATH(nt, 'MULTIPLY', g, MATH(nt, 'EXPONENT', MATH(nt, 'DIVIDE', MATH(nt, 'MAXIMUM', z, 0.0), -0.07)))
    warm = MIXC(nt, 1.0, (0, 0, 0, 1), (0.40, 0.17, 0.06, 1))
    add = nt.nodes.new('ShaderNodeMix')
    add.data_type = 'RGBA'
    add.blend_type = 'ADD'
    link(nt, g, add.inputs[0])
    link(nt, col, add.inputs[6])
    link(nt, warm, add.inputs[7])
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = strength
    link(nt, add.outputs[2], bg.inputs['Color'])
    link(nt, bg.outputs[0], out.inputs[0])


def haze_mix(nt, shader_out, out_sock, haze_col, dist):
    cam = nt.nodes.new('ShaderNodeCameraData')
    f = MATH(nt, 'SUBTRACT', 1.0, MATH(nt, 'EXPONENT', MATH(nt, 'DIVIDE', cam.outputs['View Distance'], -dist)))
    f = MATH(nt, 'MINIMUM', f, 0.93)
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = haze_col + (1,)
    em.inputs['Strength'].default_value = 1.0
    mx = nt.nodes.new('ShaderNodeMixShader')
    link(nt, f, mx.inputs[0])
    link(nt, shader_out, mx.inputs[1])
    link(nt, em.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out_sock)


def tower_mat(world_strength, win_strength):
    m, nt, out = new_mat('towers')
    no_light(m)
    g = nt.nodes.new('ShaderNodeNewGeometry')
    p, n = SEP(nt, g.outputs['Position']), SEP(nt, g.outputs['Normal'])
    ax, ay, nz = MATH(nt, 'ABSOLUTE', n[0]), MATH(nt, 'ABSOLUTE', n[1]), n[2]
    hcoord = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', p[0], ay), MATH(nt, 'MULTIPLY', p[1], ax))
    attr = nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'tid'
    attr.attribute_type = 'GEOMETRY'
    tid = attr.outputs['Fac']
    wpitch = MATH(nt, 'ADD', 1.5, MATH(nt, 'MULTIPLY', tid, 1.4))
    hc = MATH(nt, 'DIVIDE', hcoord, wpitch)
    vc = MATH(nt, 'DIVIDE', MATH(nt, 'ADD', p[2], 200.0), 3.7)
    cx, cy = MATH(nt, 'FLOOR', hc), MATH(nt, 'FLOOR', vc)
    fx, fy = MATH(nt, 'FRACT', hc), MATH(nt, 'FRACT', vc)
    winx = MATH(nt, 'MULTIPLY', MATH(nt, 'GREATER_THAN', fx, 0.1), MATH(nt, 'LESS_THAN', fx, 0.9))
    winy = MATH(nt, 'MULTIPLY', MATH(nt, 'GREATER_THAN', fy, 0.22), MATH(nt, 'LESS_THAN', fy, 0.92))
    side = MATH(nt, 'LESS_THAN', nz, 0.5)
    win = MATH(nt, 'MULTIPLY', MATH(nt, 'MULTIPLY', winx, winy), side)

    def wn(a, b, c):
        t = nt.nodes.new('ShaderNodeTexWhiteNoise')
        t.noise_dimensions = '3D'
        link(nt, COMB(nt, a, b, c), t.inputs['Vector'])
        return t.outputs['Value']

    t1000 = MATH(nt, 'MULTIPLY', tid, 1000.0)
    r1 = wn(cx, cy, t1000)
    r2 = wn(MATH(nt, 'ADD', cx, 17.3), cy, t1000)
    r3 = wn(MATH(nt, 'FLOOR', MATH(nt, 'DIVIDE', cx, 4.0)), cy, MATH(nt, 'ADD', t1000, 3.1))  # office clusters
    rfl = wn(0.0, cy, MATH(nt, 'ADD', t1000, 7.7))
    litfrac = MATH(nt, 'ADD', 0.12, MATH(nt, 'MULTIPLY', wn(t1000, 1.0, 2.0), 0.33))
    lit = MATH(nt, 'LESS_THAN', MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', r1, 0.45), MATH(nt, 'MULTIPLY', r3, 0.55)), litfrac)
    lit = MATH(nt, 'MULTIPLY', lit, MATH(nt, 'GREATER_THAN', rfl, 0.12))
    lit = MATH(nt, 'MULTIPLY', lit, win)
    wcol = RAMP(nt, r2, [(0.0, kelvin(2700) + (1,)), (0.5, kelvin(3300) + (1,)), (0.82, kelvin(4200) + (1,)),
                         (0.94, kelvin(6000) + (1,))], 'CONSTANT')
    inten = MATH(nt, 'MULTIPLY', MATH(nt, 'ADD', 0.35, MATH(nt, 'MULTIPLY', wn(cx, cy, 5.5), 0.65)), win_strength)
    emis_s = MATH(nt, 'MULTIPLY', lit, inten)
    glass_c = MIXC(nt, tid, hexl('#141C26'), hexl('#1E2630'))
    span_c = MIXC(nt, tid, hexl('#3C3E42'), hexl('#5A5650'))
    base = MIXC(nt, win, span_c, glass_c)
    rough = MATH(nt, 'ADD', 0.55, MATH(nt, 'MULTIPLY', win, -0.45))
    b = principled(nt, **{'Base Color': base, 'Roughness': rough, 'Emission Strength': emis_s,
                          'Specular IOR Level': 0.6})
    link(nt, wcol, b.inputs['Emission Color'])
    hz = tuple(c * world_strength * 0.9 for c in HORIZON)
    haze_mix(nt, b.outputs[0], out.inputs[0], hz, 1400.0)
    return m


def ground_mat(world_strength):
    m, nt, out = new_mat('city_ground')
    no_light(m)
    p = SEP(nt, geo_pos(nt))
    rx = MATH(nt, 'PINGPONG', p[0], 60.0)
    ry = MATH(nt, 'PINGPONG', p[1], 60.0)
    road = MATH(nt, 'MAXIMUM', MATH(nt, 'LESS_THAN', rx, 5.0), MATH(nt, 'LESS_THAN', ry, 5.0))
    lamps = MATH(nt, 'LESS_THAN', MATH(nt, 'PINGPONG', MATH(nt, 'ADD', p[0], p[1]), 14.0), 2.5)
    e = MATH(nt, 'MULTIPLY', road, MATH(nt, 'ADD', 1.2, MATH(nt, 'MULTIPLY', lamps, 2.0)))
    b = principled(nt, **{'Base Color': hexl('#16171A'), 'Roughness': 0.6, 'Emission Color': kelvin(2400) + (1,),
                          'Emission Strength': e})
    hz = tuple(c * world_strength * 0.9 for c in HORIZON)
    haze_mix(nt, b.outputs[0], out.inputs[0], hz, 1100.0)
    return m


def build_city(world_strength, win_strength):
    rng = np.random.default_rng(7)
    GZ = -62.0
    bm = bmesh.new()
    tids = []
    BLOCK = 120.0
    for bx in range(-14, 15):
        for by in range(3, 16):
            cx, cy = bx * BLOCK + BLOCK / 2, by * BLOCK + BLOCK / 2
            if cy < 330:
                continue
            # keep roughly inside a generous view cone to save geometry
            if abs(cx) > cy * 1.35 + 150:
                continue
            ntow = rng.integers(1, 4)
            for _ in range(ntow):
                fx, fy = rng.uniform(18, 46), rng.uniform(18, 46)
                ox, oy = rng.uniform(-BLOCK / 2 + 12 + fx / 2, BLOCK / 2 - 12 - fx / 2), \
                    rng.uniform(-BLOCK / 2 + 12 + fy / 2, BLOCK / 2 - 12 - fy / 2)
                dist = math.hypot(cx + 350, cy - 1150)
                downtown = math.exp(-(dist / 500.0) ** 2)
                hgt = float(np.clip(rng.lognormal(math.log(45 + 120 * downtown), 0.4), 18, 240))
                tid = float(rng.random())
                parts = [(fx, fy, hgt, 0.0)]
                if hgt > 110 and rng.random() < 0.55:
                    s2 = rng.uniform(0.6, 0.8)
                    parts.append((fx * s2, fy * s2, hgt * rng.uniform(0.15, 0.3), hgt))
                for (sx_, sy_, sz_, z0) in parts:
                    Mx = Matrix.Translation((cx + ox, cy + oy, GZ + z0 + sz_ / 2)) @ \
                        Matrix.Diagonal((sx_, sy_, sz_, 1.0))
                    r = bmesh.ops.create_cube(bm, size=1.0, matrix=Mx)
                    nf = len({f for v in r['verts'] for f in v.link_faces})
                    tids.extend([tid] * nf)
    me = bpy.data.meshes.new('city')
    bm.to_mesh(me)
    bm.free()
    attr = me.attributes.new('tid', 'FLOAT', 'FACE')
    attr.data.foreach_set('value', np.array(tids[:len(me.polygons)], np.float32))
    ob = link_obj(bpy.data.objects.new('city', me))
    me.materials.append(tower_mat(world_strength, win_strength))
    g = plane('city_ground', 6000, 6000, ground_mat(world_strength), loc=(0, 2000, GZ))
    return ob


# ----------------------------------------------------------------------------------------------
# office furniture & props
# ----------------------------------------------------------------------------------------------
def build_monitor(M, parent, img_mat, loc, rot_z=0.0, name='mon', w=0.60, h=0.375):
    e = empty(name, loc=loc, rot=(0, 0, rot_z), parent=parent)
    box(name + '_base', (0.24, 0.17, 0.010), (0, 0.04, 0.005), M['alu'], e, 0.004)
    box(name + '_neck', (0.06, 0.022, 0.33), (0, 0.075, 0.18), M['alu'], e, 0.004, rot=(math.radians(-6), 0, 0))
    box(name + '_body', (w + 0.014, 0.028, h + 0.016), (0, 0.045, 0.125 + h / 2), M['bezel'], e, 0.006)
    box(name + '_back', (0.2, 0.03, 0.16), (0, 0.065, 0.125 + h / 2), M['bezel'], e, 0.01)
    scr = plane(name + '_screen', w, h, img_mat, e, loc=(0, 0.0305, 0.125 + h / 2), rot=(math.radians(90), 0, 0))
    return e, scr


def build_laptop(M, parent, img_mat, loc, rot_z=0.0, name='lap'):
    e = empty(name, loc=loc, rot=(0, 0, rot_z), parent=parent)
    box(name + '_base', (0.31, 0.215, 0.012), (0, 0, 0.006), M['alu'], e, 0.004)
    hinge = empty(name + '_hinge', loc=(0, 0.105, 0.012), rot=(math.radians(-14), 0, 0), parent=e)
    box(name + '_lid', (0.31, 0.006, 0.212), (0, 0.003, 0.106), M['alu'], hinge, 0.003)
    plane(name + '_scr', 0.28, 0.18, img_mat, hinge, loc=(0, -0.0005, 0.108), rot=(math.radians(90), 0, 0))
    return e


def build_desk(M, name, x, y, rot_deg, rng, width=1.6):
    d = empty(name, loc=(x, y, 0), rot=(0, 0, math.radians(rot_deg)))
    box(name + '_top', (width, 0.8, 0.028), (0, 0, 0.736), M['oak'], d, 0.004)
    for sx in (-width / 2 + 0.06, width / 2 - 0.06):
        for sy in (-0.32, 0.32):
            box(name + '_leg', (0.04, 0.04, 0.70), (sx, sy, 0.372), M['black'], d, 0.004)
        box(name + '_foot', (0.045, 0.72, 0.03), (sx, 0, 0.015), M['black'], d, 0.004)
        box(name + '_rail', (0.04, 0.70, 0.03), (sx, 0, 0.705), M['black'], d, 0.004)
    box(name + '_beam', (width - 0.16, 0.04, 0.05), (0, 0.25, 0.69), M['black'], d, 0.004)
    return d


def build_keyboard(M, parent, loc, rz=0.0):
    k = box('kbd', (0.36, 0.12, 0.012), loc, M['alu'], parent, 0.003, rot=(math.radians(2.5), 0, rz))
    box('kbd_keys', (0.34, 0.10, 0.004), (0, 0, 0.007), M['keys'], k, 0.0005)
    return k


def build_mouse(M, parent, loc, rz=0.0):
    return sphere('mouse', (0.031, 0.056, 0.017), loc, M['alu_dark'], parent, rot=(0, 0, rz))


def build_cup(M, parent, loc):
    c = cyl('cup', 0.041, 0.095, loc, M['ceramic'], parent, caps=False, bev=0.0)
    s = c.modifiers.new('solid', 'SOLIDIFY')
    s.thickness = 0.0035
    cyl('cup_bottom', 0.041, 0.006, (0, 0, -0.045), M['ceramic'], c)
    cyl('coffee', 0.038, 0.004, (0, 0, 0.028), M['coffee'], c)
    bm = bmesh.new()
    bm_torus(bm, (0.048, 0, 0.0), 0.022, 0.005, rot=Euler((math.radians(90), 0, 0)).to_matrix())
    obj_from_bm('cup_handle', bm, M['ceramic'], c, smooth=True)
    return c


def build_notebook(M, parent, loc, rz):
    n = box('notebook', (0.21, 0.148, 0.013), loc, M['leather'], parent, 0.002, rot=(0, 0, rz))
    box('pages', (0.205, 0.144, 0.010), (0.003, 0, -0.0005), M['paper'], n, 0.001)
    cyl('pen', 0.0045, 0.14, (0.02, 0.0, 0.0115), M['alu_dark'], n, seg=16, rot=(0, math.radians(90), math.radians(20)))
    return n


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


def leaf_shape():
    bm = bmesh.new()
    n = 9
    L, W = 0.26, 0.17
    top = [bm.verts.new((0, 0, 0))]
    left, right, mid = [], [], []
    for i in range(1, n):
        t = i / n
        wdt = W / 2 * math.sin(math.pi * t ** 0.8) * (1.05 - 0.1 * t)
        y = L * t
        z = -0.04 * t * t + 0.015 * math.sin(math.pi * t)
        left.append(bm.verts.new((-wdt, y, z - 0.012 * wdt / W)))
        mid.append(bm.verts.new((0, y, z + 0.006)))
        right.append(bm.verts.new((wdt, y, z - 0.012 * wdt / W)))
    tip = bm.verts.new((0, L, -0.04))
    bm.faces.new((top[0], left[0], mid[0]))
    bm.faces.new((top[0], mid[0], right[0]))
    for i in range(n - 2):
        bm.faces.new((left[i], left[i + 1], mid[i + 1], mid[i]))
        bm.faces.new((mid[i], mid[i + 1], right[i + 1], right[i]))
    bm.faces.new((left[-1], tip, mid[-1]))
    bm.faces.new((mid[-1], tip, right[-1]))
    me = bpy.data.meshes.new('leaf')
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    return me


def build_desk_plant(M, name, loc, rng, parent):
    root = empty(name, loc=loc, parent=parent)
    cyl(name + '_pot', 0.062, 0.10, (0, 0, 0.05), M['ceramic'], root, seg=40, r2=0.068, bev=0.003)
    cyl(name + '_soil', 0.06, 0.006, (0, 0, 0.097), M['soil'], root, seg=24)
    leaf = leaf_shape()
    leaf.materials.append(M['leaf'])
    for i in range(16):
        az = 2 * math.pi * i / 16 + rng.uniform(-0.2, 0.2)
        ob = link_obj(bpy.data.objects.new(name + '_leaf', leaf))
        ob.parent = root
        ob.location = (0.012 * math.cos(az), 0.012 * math.sin(az), 0.10 + rng.uniform(0.0, 0.06))
        ob.rotation_euler = (rng.uniform(0.25, 0.85), 0, az - math.pi / 2)
        sc = rng.uniform(0.38, 0.55)
        ob.scale = (sc, sc, sc)
    return root


def build_fig(M, name, loc, rng):
    root = empty(name, loc=loc)
    cyl(name + '_pot', 0.26, 0.52, (0, 0, 0.26), M['pot'], root, seg=48, r2=0.28, bev=0.005)
    cyl(name + '_soil', 0.25, 0.01, (0, 0, 0.50), M['soil'], root)
    leaf = leaf_shape()
    leaf.materials.append(M['leaf'])
    trunks = []
    for k in range(3):
        a = k * 2.1 + 0.3
        top = Vector((0.12 * math.cos(a), 0.12 * math.sin(a), rng.uniform(1.45, 1.9)))
        bm = bmesh.new()
        bm_capsule(bm, (0.02 * math.cos(a), 0.02 * math.sin(a), 0.48), top, 0.022, 0.012)
        obj_from_bm(name + '_trunk', bm, M['trunk'], root, smooth=True)
        trunks.append(top)
    for i in range(70):
        tr = trunks[i % 3]
        t = rng.uniform(0.45, 1.0)
        base = Vector((tr.x * t, tr.y * t, 0.5 + (tr.z - 0.5) * t))
        ob = link_obj(bpy.data.objects.new(name + '_leaf', leaf))
        ob.parent = root
        az = rng.uniform(0, 2 * math.pi)
        ob.location = base + Vector((0.05 * math.cos(az), 0.05 * math.sin(az), 0))
        ob.rotation_euler = (rng.uniform(-0.6, 0.5), rng.uniform(-0.3, 0.3), az - math.pi / 2)
        s = rng.uniform(0.8, 1.25)
        ob.scale = (s, s, s)
    return root


def build_chair(M, parent, name):
    box(name + '_seat', (0.50, 0.48, 0.08), (0, 0, 0.46), M['chair'], parent, 0.03)
    box(name + '_back', (0.47, 0.055, 0.46), (0, -0.27, 0.80), M['chair'], parent, 0.025,
        rot=(math.radians(-9), 0, 0))
    box(name + '_spine', (0.06, 0.03, 0.34), (0, -0.30, 0.52), M['chair_plastic'], parent, 0.008,
        rot=(math.radians(-12), 0, 0))
    for sx in (-0.27, 0.27):
        box(name + '_armpost', (0.03, 0.04, 0.2), (sx, -0.02, 0.56), M['chair_plastic'], parent, 0.006)
        box(name + '_armpad', (0.07, 0.24, 0.028), (sx, 0.0, 0.665), M['chair_plastic'], parent, 0.01)
    cyl(name + '_gas', 0.026, 0.32, (0, 0, 0.26), M['alu_dark'], parent, seg=24)
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        box(name + '_leg', (0.32, 0.045, 0.03), (0.16 * math.cos(a), 0.16 * math.sin(a), 0.07),
            M['chair_plastic'], parent, 0.008, rot=(0, math.radians(-4), a))
        sphere(name + '_caster', (0.025, 0.025, 0.025), (0.31 * math.cos(a), 0.31 * math.sin(a), 0.03),
               M['chair_plastic'], parent)


def build_person(M, name, loc, rot_deg, style):
    """Seated figure seen from behind (faces +y in local space). Soft, simple forms; no face modelled."""
    root = empty(name, loc=loc, rot=(0, 0, math.radians(rot_deg)))
    build_chair(M, root, name + '_chair')
    body = empty(name + '_body', loc=(0, 0, 0.45), parent=root)   # pivot at seat for gentle sway
    o = Vector((0, 0, -0.45))

    def P(x, y, z):
        return tuple(Vector((x, y, z)) + o)

    cloth = bmesh.new()
    bm_ellip(cloth, P(0, 0.0, 0.57), (0.18, 0.16, 0.11))
    for sx in (-1, 1):
        bm_capsule(cloth, P(0.1 * sx, 0.02, 0.56), P(0.11 * sx, 0.42, 0.55), 0.08, 0.065)
        bm_capsule(cloth, P(0.11 * sx, 0.42, 0.53), P(0.12 * sx, 0.46, 0.08), 0.055, 0.045)
        bm_ellip(cloth, P(0.155 * sx, 0.045, 1.075), (0.07, 0.065, 0.055))
        bm_capsule(cloth, P(0.19 * sx, 0.04, 1.05), P(0.21 * sx, 0.2, 0.84), 0.047, 0.041)
        bm_capsule(cloth, P(0.21 * sx, 0.2, 0.84), P(0.13 * sx, 0.46, 0.80), 0.039, 0.032)
    bm_ellip(cloth, P(0, 0.02, 0.75), (0.15, 0.105, 0.15))
    bm_ellip(cloth, P(0, 0.035, 0.95), (0.17, 0.11, 0.15))
    if style == 'kandura':
        bm_capsule(cloth, P(0, 0.0, 0.50), P(0, 0.3, 0.12), 0.2, 0.2)   # robe falls over the legs
    head = bmesh.new()
    hair = None
    skin = None
    if style == 'kandura':
        # ghutra: cloth over the crown, then a flat wedge widening down the back to the shoulder blades
        bm_ellip(head, P(0, 0.075, 1.345), (0.088, 0.1, 0.112))
        for i in range(9):
            t = i / 8.0
            bm_ellip(head, P(0, 0.02 - 0.085 * t, 1.37 - 0.36 * t), (0.085 + 0.105 * t, 0.022, 0.05),
                     Euler((math.radians(-12), 0, 0)).to_matrix())
        agal = bmesh.new()
        bm_torus(agal, P(0, 0.07, 1.41), 0.088, 0.011, rot=Euler((math.radians(-12), 0, 0)).to_matrix())
        bm_torus(agal, P(0, 0.07, 1.385), 0.092, 0.011, rot=Euler((math.radians(-12), 0, 0)).to_matrix())
        obj_from_bm(name + '_agal', agal, M['agal'], body, smooth=True)
        remeshed(name + '_cloth', cloth, M['kandura'], body)
        remeshed(name + '_ghutra', head, M['ghutra'], body, voxel=0.009, smooth_iter=8)
    elif style == 'abaya':
        bm_ellip(head, P(0, 0.075, 1.33), (0.095, 0.108, 0.118))
        bm_ellip(head, P(0, 0.03, 1.15), (0.17, 0.11, 0.12))
        bm_ellip(head, P(0, -0.005, 1.08), (0.21, 0.09, 0.15))
        remeshed(name + '_cloth', cloth, M['abaya'], body)
        remeshed(name + '_shayla', head, M['abaya'], body, voxel=0.009, smooth_iter=8)
    else:
        hair = bmesh.new()
        skin = bmesh.new()
        bm_ellip(hair, P(0, 0.07, 1.352), (0.084, 0.098, 0.1))
        bm_ellip(skin, P(0, 0.085, 1.325), (0.077, 0.092, 0.103))
        bm_capsule(skin, P(0, 0.06, 1.12), P(0, 0.075, 1.26), 0.052, 0.05)
        for sx in (-1, 1):
            bm_ellip(skin, P(0.079 * sx, 0.09, 1.325), (0.014, 0.026, 0.032))
        bm_ellip(cloth, P(0, 0.05, 1.12), (0.08, 0.07, 0.04))   # collar
        legs = bmesh.new()
        bm_ellip(legs, P(0, 0.0, 0.55), (0.17, 0.15, 0.08))
        remeshed(name + '_shirt', cloth, M['shirt'], body)
        remeshed(name + '_hair', hair, M['hair'], body, voxel=0.008, smooth_iter=8)
        remeshed(name + '_skin', skin, M['skin'], body, voxel=0.008, smooth_iter=6)
        head.free()
        legs.free()
    return root, body


# ----------------------------------------------------------------------------------------------
# room
# ----------------------------------------------------------------------------------------------
GLASS_Y = 8.4
CEIL = 3.2


def build_room(M, rng):
    plane('floor', 30, 16, M['floor'], loc=(0, 1.4, 0))
    plane('ceiling', 30, 16, M['ceiling'], loc=(0, 1.4, CEIL), rot=(math.radians(180), 0, 0))
    plane('backwall', 30, CEIL, M['wall'], loc=(0, -6.0, CEIL / 2), rot=(math.radians(-90), 0, 0))
    # glazing with mullions, sill and head
    plane('glass', 30, CEIL, M['glass'], loc=(0, GLASS_Y, CEIL / 2), rot=(math.radians(90), 0, 0))
    x = -14.25
    while x < 14.5:
        box('mullion', (0.06, 0.14, CEIL), (x, GLASS_Y + 0.02, CEIL / 2), M['mullion'], None, 0.004)
        x += 1.5
    box('sill', (30, 0.2, 0.06), (0, GLASS_Y - 0.06, 0.03), M['mullion'], None, 0.004)
    box('head', (30, 0.25, 0.14), (0, GLASS_Y - 0.06, CEIL - 0.07), M['mullion'], None, 0.004)
    box('transom', (30, 0.08, 0.05), (0, GLASS_Y + 0.02, 2.55), M['mullion'], None, 0.003)
    # slab edge just outside, so the glass does not float
    box('slab_out', (30, 0.6, 0.5), (0, GLASS_Y + 0.35, -0.25), M['mullion'], None, 0.01)
    # a structural column on the right, mostly out of shot, for reflections
    cyl('column', 0.32, CEIL, (4.6, 5.2, CEIL / 2), M['wall'], seg=48)


def add_pendant(M, x, y, drop=1.15):
    zc = CEIL - drop
    cyl('cord', 0.003, drop, (x, y, CEIL - drop / 2), M['shade'], seg=8)
    shade = cyl('shade', 0.20, 0.17, (x, y, zc), M['shade'], r2=0.05, caps=False, seg=48)
    s = shade.modifiers.new('solid', 'SOLIDIFY')
    s.thickness = 0.004
    shade.data.materials.append(M['brass'])
    s.material_offset = 1
    cyl('cap', 0.05, 0.03, (x, y, zc + 0.09), M['brass'], seg=24)
    cyl('diffuser', 0.19, 0.008, (x, y, zc - 0.075), M['diffuser'], seg=48)
    L = bpy.data.lights.new('pendant', 'POINT')
    L.energy = 45.0
    L.color = kelvin(2700)
    L.shadow_soft_size = 0.12
    ob = link_obj(bpy.data.objects.new('pendant_light', L))
    ob.location = (x, y, zc - 0.11)


def add_downlight(M, x, y, power=110.0):
    L = bpy.data.lights.new('down', 'SPOT')
    L.energy = power
    L.color = kelvin(3300)
    L.spot_size = math.radians(85)
    L.spot_blend = 0.7
    L.shadow_soft_size = 0.05
    ob = link_obj(bpy.data.objects.new('downlight', L))
    ob.location = (x, y, CEIL - 0.02)
    cyl('downlight_disc', 0.055, 0.004, (x, y, CEIL - 0.003), M['downlight'], seg=24)


# ----------------------------------------------------------------------------------------------
# camera & animation
# ----------------------------------------------------------------------------------------------
CAM_BASE = Vector((-0.05, -0.15, 1.25))


def cam_state(f):
    th = 2 * math.pi * ((f - 1) % NF) / NF
    pos = CAM_BASE + Vector((0.20 * math.sin(th), 0.07 * (math.cos(th) - 1) * 0.5, 0.01 * math.sin(2 * th)))
    yaw = math.radians(2.5 + 5.0 * math.sin(th))   # partial pan that follows the hero monitor
    pitch = math.radians(-4.5 + 0.3 * math.cos(th))
    return pos, yaw, pitch


def animate(cam, people):
    for f in range(-2, NF + 4):
        pos, yaw, pitch = cam_state(f)
        cam.location = pos
        cam.rotation_euler = (math.pi / 2 + pitch, 0.0, yaw)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        th = 2 * math.pi * ((f - 1) % NF) / NF
        for i, b in enumerate(people):
            b.rotation_euler = (math.radians(1.2 * math.sin(th + i * 2.0) + 0.6 * math.sin(2 * th + i)), 0.0,
                                math.radians(1.5 * math.sin(th + i * 1.3)))
            b.keyframe_insert('rotation_euler', frame=f)
    for ob in [cam] + list(people):
        ad = ob.animation_data
        if ad and ad.action:
            for fc in iter_fcurves(ad.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'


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


# ----------------------------------------------------------------------------------------------
# scene assembly
# ----------------------------------------------------------------------------------------------
WORLD_STRENGTH = 1.6
WIN_STRENGTH = 1.3


def build_scene(preview, ui_dir):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    rng = np.random.default_rng(42)
    M = build_materials()
    build_world(WORLD_STRENGTH)
    build_city(WORLD_STRENGTH, WIN_STRENGTH)
    build_room(M, rng)

    # screen images
    dash_imgs = [np_to_image('dash%d' % i, dashboard(i), path=os.path.join(ui_dir, '.dash%d.png' % i)) for i in range(4)]
    dash_mats = [no_light(screen_mat('dash%d' % i, dash_imgs[i], 1.1)) for i in range(4)]
    for im in dash_imgs:
        im.pack()
    hero_img = np_to_image('hero_ui', hero_ui(1), path=os.path.join(ui_dir, '.ui_init.png'))
    hero_mat = screen_mat('hero_screen', hero_img, 1.6)

    # hero desk (nearest), monitor faces the camera at a three-quarter angle
    hd = build_desk(M, 'hero_desk', 0.20, 1.72, 12.0, rng)
    _, hero_scr = build_monitor(M, hd, hero_mat, (-0.12, 0.12, 0.75), 0.0, 'hero_mon')
    build_keyboard(M, hd, (-0.10, -0.17, 0.757))
    # soft cool spill from the hero screen onto the desk, keyboard and plant (the screen is a real fixture)
    sl = bpy.data.lights.new('screen_spill', 'AREA')
    sl.shape = 'RECTANGLE'
    sl.size, sl.size_y = 0.56, 0.34
    sl.energy = 7.0
    sl.color = (0.55, 0.75, 1.0)
    slo = link_obj(bpy.data.objects.new('screen_spill', sl))
    slo.parent = hd
    slo.location = (-0.12, 0.05, 0.75 + 0.125 + 0.1875)
    slo.rotation_euler = (math.radians(-90), 0, 0)   # emits toward -Y, away from the screen
    build_mouse(M, hd, (0.22, -0.16, 0.767), 0.1)
    build_cup(M, hd, (0.52, -0.02, 0.798))
    build_notebook(M, hd, (-0.55, -0.12, 0.757), math.radians(-14))
    build_desk_plant(M, 'deskplant', (-0.64, 0.16, 0.75), rng, hd)
    # cable from the monitor down through the desk
    cv = bpy.data.curves.new('cable', 'CURVE')
    cv.dimensions = '3D'
    cv.bevel_depth = 0.0035
    sp = cv.splines.new('BEZIER')
    sp.bezier_points.add(2)
    pts = [(-0.08, 0.20, 0.95), (-0.05, 0.26, 0.80), (0.05, 0.33, 0.752)]
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'AUTO'
    cob = link_obj(bpy.data.objects.new('cable', cv))
    cob.parent = hd
    cv.materials.append(M['bezel'])

    # rows of desks
    people = []
    row1 = [(-0.92, 3.85, 'abaya'), (0.62, 3.85, None), (-2.46, 3.85, None), (2.16, 3.85, None)]
    row2 = [(-2.30, 6.6, 'kandura'), (-0.75, 6.6, 'shirt'), (0.80, 6.6, None), (-3.85, 6.6, None), (2.35, 6.6, None)]
    k = 0
    for (x, y, who) in row1 + row2:
        d = build_desk(M, 'desk%d' % k, x, y, float(rng.uniform(-1.5, 1.5)), rng, width=1.4)
        build_monitor(M, d, dash_mats[k % 4], (float(rng.uniform(-0.2, 0.1)), 0.15, 0.75), 0.0, 'mon%d' % k)
        if k % 3 == 1:
            build_laptop(M, d, dash_mats[(k + 2) % 4], (0.40, -0.05, 0.75), math.radians(-12), 'lap%d' % k)
        else:
            build_keyboard(M, d, (-0.05, -0.15, 0.757))
        if k % 2 == 0:
            build_cup(M, d, (0.52, 0.05, 0.798))
        if who:
            _, body = build_person(M, 'person%d' % k, (x + float(rng.uniform(-0.1, 0.1)), y - 0.62, 0),
                                   float(rng.uniform(-8, 8)), who)
            people.append(body)
            add_pendant(M, x, y + 0.1)
        else:
            ch = empty('chair%d' % k, loc=(x + float(rng.uniform(-0.2, 0.2)), y - 0.55, 0),
                       rot=(0, 0, math.radians(float(rng.uniform(-20, 20)))))
            build_chair(M, ch, 'chair%d' % k)
        k += 1
    add_pendant(M, 0.62, 3.95)
    add_pendant(M, 0.80, 6.7)
    add_pendant(M, -3.85, 6.7)

    # plants by the glass
    build_fig(M, 'fig', (-4.3, 7.75, 0), rng)
    build_snake_plant(M, 'snake1', (1.7, 7.8, 0), 1.0, rng)
    build_snake_plant(M, 'snake2', (-2.15, 7.85, 0), 0.8, rng)

    # ceiling downlights
    for x in (-2.4, 1.0):
        for y in (1.0, 3.4, 5.8):
            add_downlight(M, x, y, 130.0)

    # camera
    camd = bpy.data.cameras.new('cam')
    camd.lens = 50.0
    camd.sensor_width = 36.0
    camd.dof.use_dof = True
    camd.dof.focus_object = hero_scr
    camd.dof.aperture_fstop = 2.0
    camd.dof.aperture_blades = 7
    camd.dof.aperture_rotation = math.radians(10)
    camd.clip_start = 0.05
    camd.clip_end = 8000
    cam = link_obj(bpy.data.objects.new('camera', camd))
    scn.camera = cam
    animate(cam, people)
    return hero_img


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
    c.adaptive_min_samples = 8   # auto-min would equal 16 here and disable adaptive stopping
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
    c.transmission_bounces = 1
    c.transparent_max_bounces = 6
    c.volume_bounces = 0
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 4.0
    c.blur_glossy = 1.0
    try:
        c.use_fast_gi = True            # AO-style approximation for indirect light: large speed win
        c.fast_gi_method = 'REPLACE'
        c.ao_bounces_render = 1
        scn.world.light_settings.distance = 6.0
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
    vs.exposure = 1.1
    vs.gamma = 1.0
    try:
        vs.use_white_balance = True
        vs.white_balance_temperature = 6300   # cool the whites a touch: blue hour
        vs.white_balance_tint = 4
    except Exception:
        pass


# ----------------------------------------------------------------------------------------------
# lens finishing: vignette, slight lateral chromatic aberration, fine grain (deterministic per frame)
# ----------------------------------------------------------------------------------------------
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
    ap.add_argument('--samples', type=int, default=160)
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--frames', default=None, help='optional comma list of frames (overrides start/end)')
    a = ap.parse_args(argv)
    res = tuple(int(v) for v in a.res.lower().split('x'))
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    hero_img = build_scene(a.preview, a.out)
    setup_render(res, a.samples, a.preview)
    print('[office-ai-work] scene built in %.1fs' % (time.time() - t0), flush=True)
    try:
        cpu = [l.split(':', 1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')]
        print('[office-ai-work] cpu %s x%d' % (cpu[0] if cpu else '?', os.cpu_count() or 0), flush=True)
    except Exception:
        pass
    frames = [int(v) for v in a.frames.split(',')] if a.frames else range(a.start, a.end + 1)
    scn = bpy.context.scene
    for f in frames:
        t1 = time.time()
        scn.frame_set(f)
        uip = os.path.join(a.out, '.ui_%04d.png' % f)
        np_to_image('hero_ui', hero_ui(f), hero_img, path=uip)
        raw = os.path.join(a.out, '.raw_%04d.png' % f)
        scn.render.filepath = raw
        t2 = time.time()
        bpy.ops.render.render(write_still=True)
        print('[office-ai-work] render-only %.1fs' % (time.time() - t2), flush=True)
        finish(raw, os.path.join(a.out, 'frame_%04d.png' % f), f)
        os.remove(raw)
        os.remove(uip)
        print('[office-ai-work] frame %d %.1fs' % (f, time.time() - t1), flush=True)
    for junk in ['.ui_init.png'] + ['.dash%d.png' % i for i in range(4)]:
        try:
            os.remove(os.path.join(a.out, junk))
        except OSError:
            pass


if __name__ == '__main__':
    main()
