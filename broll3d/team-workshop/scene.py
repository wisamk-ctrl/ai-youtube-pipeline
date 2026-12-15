#!/usr/bin/env python3
"""team-workshop: engineers and sales team at a long table, laptops, wall screen of node diagrams, dusk.

A modern Gulf-style meeting room at dusk. The camera sits at the near end of a long walnut table and makes a slow
lateral truck while always looking down the table at a 2x2 video wall that shows an abstract node graph (data
packets travel along its edges). The team sits along both sides with laptops, seen from behind; a presenter in an
abaya stands at the screen, back to camera. On the right, corner glazing looks out over a low-rise and tower
silhouette against the last amber light; on the left a backlit geometric lattice wall. No text, no faces.

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Everything is built from nothing in code (Blender 5.3 bpy, Cycles CPU). 30 fps, 300-frame seamless loop.
Reusable helpers are adapted from ../office-ai-work/scene.py.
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
TAG = '[team-workshop]'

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
def build_laptop(M, parent, img_mat, loc, rot_z=0.0, name='lap'):
    e = empty(name, loc=loc, rot=(0, 0, rot_z), parent=parent)
    box(name + '_base', (0.31, 0.215, 0.012), (0, 0, 0.006), M['alu'], e, 0.004)
    hinge = empty(name + '_hinge', loc=(0, 0.105, 0.012), rot=(math.radians(-14), 0, 0), parent=e)
    box(name + '_lid', (0.31, 0.006, 0.212), (0, 0.003, 0.106), M['alu'], hinge, 0.003)
    plane(name + '_scr', 0.28, 0.18, img_mat, hinge, loc=(0, -0.0005, 0.108), rot=(math.radians(90), 0, 0))
    return e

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


# ==============================================================================================
# team-workshop specific code
# ==============================================================================================

# ---------------------------------------------------------------------------------------------
# extra 2D drawing: anti-aliased strokes accumulated into a mask (no double-blend beads at joints)
# ---------------------------------------------------------------------------------------------
def stroke_mask(mask, pts, wid):
    h, w = mask.shape
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]
        x1, y1 = pts[i + 1]
        xa = int(max(math.floor(min(x0, x1) - wid - 2), 0))
        ya = int(max(math.floor(min(y0, y1) - wid - 2), 0))
        xb = int(min(math.ceil(max(x0, x1) + wid + 2), w))
        yb = int(min(math.ceil(max(y0, y1) + wid + 2), h))
        if xb <= xa or yb <= ya:
            continue
        yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float32)
        xx += 0.5
        yy += 0.5
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy + 1e-9
        t = np.clip(((xx - x0) * dx + (yy - y0) * dy) / L2, 0, 1)
        d = np.hypot(xx - x0 - t * dx, yy - y0 - t * dy) - wid / 2
        al = np.clip(0.5 - d, 0, 1)
        mask[ya:yb, xa:xb] = np.maximum(mask[ya:yb, xa:xb], al)


def blend_mask(cv, mask, col, a=1.0):
    al = (mask * a)[..., None]
    cv.img = cv.img * (1 - al) + col * al


def soft_glow(cv, x, y, rad, col, a, soft):
    """Round glow around a disc of radius rad with exponential falloff; region large enough to never show a box."""
    ext = rad + soft * 7
    reg = cv._region(x - ext, y - ext, x + ext, y + ext)
    if reg is None or a <= 0.002:
        return
    d = np.maximum(np.hypot(reg[4] - x, reg[5] - y) - rad, 0)
    al = np.exp(-d / soft) * a * np.clip(1 - d / (soft * 7), 0, 1)
    cv._blend(reg, al, col)


def rr_outline(cv, x, y, w, h, r, wid, col, a):
    reg = cv._region(x - wid - 1, y - wid - 1, x + w + wid + 1, y + h + wid + 1)
    if reg is None:
        return
    d = Canvas._sdf_rr(reg[4], reg[5], x, y, w, h, r)
    al = np.clip(wid / 2 + 0.5 - np.abs(d), 0, 1) * a
    cv._blend(reg, al, col)


def bez(p0, p1, n=28):
    (x0, y0), (x1, y1) = p0, p1
    dx = x1 - x0
    c0 = (x0 + 0.5 * dx, y0)
    c1 = (x1 - 0.5 * dx, y1)
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((a * x0 + b * c0[0] + c * c1[0] + d * x1, a * y0 + b * c0[1] + c * c1[1] + d * y1))
    return out


def bez_at(path, s):
    """Point at arc-length fraction s of a sampled path."""
    p = np.array(path, np.float32)
    seg = np.hypot(*(p[1:] - p[:-1]).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    L = cum[-1] * s
    i = int(np.clip(np.searchsorted(cum, L) - 1, 0, len(seg) - 1))
    f = (L - cum[i]) / max(seg[i], 1e-6)
    return p[i] + (p[i + 1] - p[i]) * f


# ---------------------------------------------------------------------------------------------
# wall screen: abstract node graph (no text, no numbers), exactly periodic over NF frames
# ---------------------------------------------------------------------------------------------
UI_W, UI_H = 1920, 1080
GRAPH = None


def build_graph():
    rng = np.random.default_rng(5)
    layers = [3, 5, 6, 5, 3, 1]
    xs = [250, 540, 830, 1110, 1390, 1650]
    lc = ['azure', 'cyan', 'cyan', 'magenta', 'amber', 'gold']
    nodes = []
    for li, (n, x) in enumerate(zip(layers, xs)):
        span = min(720, 150 * (n - 1))
        for k in range(n):
            y = 540 + (-span / 2 + span * k / max(n - 1, 1) if n > 1 else 0) + rng.uniform(-22, 22) * (n > 1)
            xx = x + rng.uniform(-28, 28) * (li not in (0, 5))
            col = lc[li]
            if li == 2 and k in (1, 4):
                col = 'azure'
            if li == 3 and k == 2:
                col = 'cyan'
            r = 30 if li == 5 else (20 + 5 * rng.random())
            nodes.append(dict(x=xx, y=y, layer=li, col=col, r=r))
    edges = []
    for li in range(len(layers) - 1):
        A = [i for i, n in enumerate(nodes) if n['layer'] == li]
        B = [i for i, n in enumerate(nodes) if n['layer'] == li + 1]
        got = set()
        for a in A:
            order = sorted(B, key=lambda b: abs(nodes[b]['y'] - nodes[a]['y']))
            k = 2 if len(B) > 1 else 1
            if len(B) > 2 and rng.random() < 0.35:
                k = 3
            for b in order[:k]:
                edges.append((a, b))
                got.add(b)
        for b in B:
            if b not in got:
                a = min(A, key=lambda a: abs(nodes[a]['y'] - nodes[b]['y']))
                edges.append((a, b))
    E = []
    for (a, b) in edges:
        na, nb = nodes[a], nodes[b]
        path = bez((na['x'] + na['r'], na['y']), (nb['x'] - nb['r'], nb['y']))
        active = rng.random() < 0.72
        E.append(dict(a=a, b=b, path=path, col=na['col'], active=active,
                      k=int(rng.integers(1, 3)), ph=float(rng.random())))
    return nodes, E


def ui_static():
    nodes, E = GRAPH
    cv = Canvas(UI_W, UI_H, hexs('#070D1C'), hexs('#0B1430'))
    # faint dot grid
    g = np.zeros((UI_H, UI_W), np.float32)
    yy, xx = np.mgrid[0:UI_H, 0:UI_W]
    g[((xx % 48) < 2) & ((yy % 48) < 2)] = 1.0
    blend_mask(cv, g, hexs('#2A3A66'), 0.55)
    # soft vignette glow behind the graph
    cv.glow(300, 260, 1320, 560, 280, hexs('#1A2A5A'), 0.35, 200)
    # cluster boxes (sub-graphs)
    rr_outline(cv, 470, 150, 420, 780, 34, 2.0, C['cyan'], 0.22)
    rr_outline(cv, 1045, 200, 400, 680, 34, 2.0, C['magenta'], 0.22)
    cv.rr(470, 150, 420, 780, 34, C['cyan'], 0.035)
    cv.rr(1045, 200, 400, 680, 34, C['magenta'], 0.035)
    # small header chips + side rail (shapes only)
    for i in range(4):
        cv.rr(80 + i * 120, 52, 90, 12, 6, hexs('#25324F'), 1.0)
    cv.rr(80, 70, 90, 3, 1.5, C['cyan'], 0.8)
    cv.arc(1790, 58, 12, 0, 0, 2 * math.pi, hexs('#25324F'), 1.0)
    cv.arc(1830, 58, 12, 0, 0, 2 * math.pi, hexs('#25324F'), 1.0)
    # mini-map bottom right
    cv.rr(1560, 880, 280, 130, 18, hexs('#0E1830'), 1.0)
    rr_outline(cv, 1560, 880, 280, 130, 18, 1.5, hexs('#2A3A66'), 1.0)
    for n in nodes:
        cv.arc(1575 + (n['x'] - 200) * 0.16, 890 + n['y'] * 0.1, 3, 0, 0, 2 * math.pi, C[n['col']], 0.8)
    # edges, one mask per colour
    by_col = {}
    for e in E:
        by_col.setdefault(e['col'], []).append(e)
    for col, es in by_col.items():
        m = np.zeros((UI_H, UI_W), np.float32)
        for e in es:
            stroke_mask(m, e['path'], 2.6 if e['active'] else 1.8)
        blend_mask(cv, m, C[col], 0.42)
    # nodes
    for n in nodes:
        x, y, r = n['x'], n['y'], n['r']
        c = C[n['col']]
        soft_glow(cv, x, y, r, c, 0.35, r * 0.7)
        cv.arc(x, y, r, 0, 0, 2 * math.pi, hexs('#0D1630'), 1.0)
        cv.arc(x, y, r, r - 4.5, 0, 2 * math.pi, c, 0.95)
        cv.arc(x, y, r * 0.38, 0, 0, 2 * math.pi, c, 0.85)
    # video-wall tile seams (2x2)
    cv.rr(UI_W / 2 - 1, 0, 2, UI_H, 0, hexs('#05070C'), 0.85)
    cv.rr(0, UI_H / 2 - 1, UI_W, 2, 0, hexs('#05070C'), 0.85)
    return cv.img.copy()


_UI_STATIC = None


def wall_ui(frame):
    global GRAPH, _UI_STATIC
    if GRAPH is None:
        GRAPH = build_graph()
    if _UI_STATIC is None:
        _UI_STATIC = ui_static()
    nodes, E = GRAPH
    T = ((frame - 1) % NF) / float(NF)
    cv = Canvas(UI_W, UI_H, C['bg0'], C['bg1'])
    cv.img = _UI_STATIC.copy()
    pulse = np.zeros(len(nodes), np.float32)
    for e in E:
        if not e['active']:
            continue
        col = C[e['col']]
        light = col * 0.55 + C['white'] * 0.45
        for j in range(e['k']):
            s = (e['k'] * T + e['ph'] + j / e['k']) % 1.0
            a = min(1.0, s / 0.08, (1 - s) / 0.08)
            x, y = bez_at(e['path'], s)
            soft_glow(cv, x, y, 4, col, 0.55 * a, 7)
            cv.arc(x, y, 4.6, 0, 0, 2 * math.pi, light, 0.95 * a)
            pulse[e['b']] += math.exp(-((1 - s) / 0.05) ** 2) + math.exp(-(s / 0.05) ** 2)
    for i, n in enumerate(nodes):
        p = min(pulse[i], 1.0)
        if n['col'] == 'gold':
            p = 0.55 + 0.45 * (0.5 - 0.5 * math.cos(2 * math.pi * T))
        if p > 0.01:
            x, y, r = n['x'], n['y'], n['r']
            soft_glow(cv, x, y, r, C[n['col']], 0.45 * p, r * 1.1)
            cv.arc(x, y, r + 7, r + 4, 0, 2 * math.pi, C[n['col']], 0.6 * p)
    # gold node: a slow orbiting tick around it (exactly one turn per loop)
    g = [n for n in nodes if n['col'] == 'gold'][0]
    a0 = 2 * math.pi * T
    cv.arc(g['x'], g['y'], g['r'] + 16, g['r'] + 13, a0, a0 + 1.4, C['gold_l'], 0.85)
    return np.clip(cv.img, 0, 1)


def lattice_mask(n=512):
    """Tileable 8-point star lattice (one cell). 1 = solid timber, 0 = open (backlit)."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    x = (xx + 0.5) / n * 2 - 1
    y = (yy + 0.5) / n * 2 - 1
    a = 0.56
    sq = np.abs(np.maximum(np.abs(x), np.abs(y)) - a)
    u, v = (x + y) / math.sqrt(2), (x - y) / math.sqrt(2)
    rsq = np.abs(np.maximum(np.abs(u), np.abs(v)) - a)
    border = np.minimum(1 - np.abs(x), 1 - np.abs(y))
    diag = np.abs(np.abs(x) - np.abs(y)) / math.sqrt(2)
    diag = np.where(np.maximum(np.abs(x), np.abs(y)) > a * 1.08, diag, 9)   # star points to cell corners
    ring = np.abs(np.hypot(x, y) - 0.2)
    d = np.minimum.reduce([sq, rsq, border, diag, ring])
    t = 0.045
    return np.clip((t - d) / 0.012 + 0.5, 0, 1)


# ---------------------------------------------------------------------------------------------
# materials
# ---------------------------------------------------------------------------------------------
def build_materials(tex_dir):
    M = {}
    # large-format limestone tiles, running bond, polished, with grout and per-tile tone
    m, nt, out = new_mat('stone_floor')
    p = geo_pos(nt)
    sx = SEP(nt, p)
    row = MATH(nt, 'FLOOR', MATH(nt, 'DIVIDE', sx[1], 0.6))
    u2 = MATH(nt, 'ADD', sx[0], MATH(nt, 'MULTIPLY', row, 0.6))
    gx = MATH(nt, 'LESS_THAN', MATH(nt, 'PINGPONG', u2, 0.6), 0.0016)
    gy = MATH(nt, 'LESS_THAN', MATH(nt, 'PINGPONG', sx[1], 0.3), 0.0016)
    grout = MATH(nt, 'MAXIMUM', gx, gy)
    wn = nt.nodes.new('ShaderNodeTexWhiteNoise')
    wn.noise_dimensions = '2D'
    link(nt, COMB(nt, MATH(nt, 'FLOOR', MATH(nt, 'DIVIDE', u2, 1.2)), row, 0.0), wn.inputs['Vector'])
    tone = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', wn.outputs['Value'], 0.5),
                MATH(nt, 'MULTIPLY', NOISE(nt, p, 2.2, 3, 0.6)[0], 0.5))
    base = RAMP(nt, tone, [(0.25, hexl('#A99A84')), (0.55, hexl('#BCAE97')), (0.8, hexl('#C8BCA6'))])
    fos = NOISE(nt, p, 38, 2, 0.6)[0]
    base = MIXC(nt, MATH(nt, 'MULTIPLY', MATH(nt, 'GREATER_THAN', fos, 0.68), 0.35), base, hexl('#8F8170'))
    base = MIXC(nt, MATH(nt, 'MULTIPLY', grout, 0.9), base, hexl('#6C6255'))
    rough = MATH(nt, 'ADD', 0.12, MATH(nt, 'MULTIPLY', NOISE(nt, p, 1.1, 3, 0.65)[0], 0.25))
    rough = MATH(nt, 'MAXIMUM', rough, MATH(nt, 'MULTIPLY', grout, 0.8))
    nrm = BUMP(nt, MATH(nt, 'SUBTRACT', MATH(nt, 'MULTIPLY', NOISE(nt, p, 70, 1)[0], 0.2), grout), 0.05, 0.01)
    b = principled(nt, **{'Base Color': base, 'Roughness': rough, 'Normal': nrm})
    link(nt, b.outputs[0], out.inputs[0])
    M['floor'] = m

    # walnut (table, credenza, ceiling slats)
    def walnut(name, cols, scale=2.0):
        m, nt, out = new_mat(name)
        oc = obj_coords(nt)
        w = nt.nodes.new('ShaderNodeTexWave')
        w.wave_type = 'BANDS'
        w.bands_direction = 'X'
        w.inputs['Scale'].default_value = scale
        w.inputs['Distortion'].default_value = 12.0
        w.inputs['Detail'].default_value = 2.0
        link(nt, MIXVEC(nt, oc, (9.0, 0.5, 9.0)), w.inputs['Vector'])
        n2 = NOISE(nt, oc, 25, 2)[0]
        fac = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', w.outputs['Fac'], 0.7), MATH(nt, 'MULTIPLY', n2, 0.3))
        col = RAMP(nt, fac, cols)
        smudge = NOISE(nt, oc, 3.0, 3, 0.7)[0]
        b = principled(nt, **{'Base Color': col,
                              'Roughness': MATH(nt, 'ADD', 0.22, MATH(nt, 'MULTIPLY', smudge, 0.3)),
                              'Coat Weight': 0.35, 'Coat Roughness': MATH(nt, 'MULTIPLY', smudge, 0.18),
                              'Normal': BUMP(nt, w.outputs['Fac'], 0.025, 0.01)})
        link(nt, b.outputs[0], out.inputs[0])
        return m
    M['walnut'] = walnut('walnut', [(0.15, hexl('#3A2618')), (0.5, hexl('#55392A')), (0.9, hexl('#6E4E38'))])
    M['oak'] = walnut('oak_slat', [(0.15, hexl('#8A6B4E')), (0.6, hexl('#A7876A')), (0.95, hexl('#B89A7C'))], 1.0)

    # fluted travertine feature wall (flutes along x, pores)
    m, nt, out = new_mat('fluted_stone')
    p = geo_pos(nt)
    sx = SEP(nt, p)
    flute = MATH(nt, 'POWER', MATH(nt, 'ABSOLUTE', MATH(nt, 'SINE', MATH(nt, 'MULTIPLY', sx[0], 2 * math.pi / 0.07))), 0.5)
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.inputs['Scale'].default_value = 60
    link(nt, MIXVEC(nt, p, (1.0, 1.0, 3.0)), vor.inputs['Vector'])
    pores = MATH(nt, 'LESS_THAN', vor.outputs['Distance'], 0.08)
    vein = NOISE(nt, MIXVEC(nt, p, (1.0, 1.0, 6.0)), 1.6, 4, 0.6)[0]
    col = RAMP(nt, vein, [(0.3, hexl('#A39F98')), (0.55, hexl('#B5B1AA')), (0.75, hexl('#C4C0B8'))])
    col = MIXC(nt, MATH(nt, 'MULTIPLY', pores, 0.4), col, hexl('#8E7C63'))
    h = MATH(nt, 'SUBTRACT', flute, MATH(nt, 'MULTIPLY', pores, 0.15))
    b = principled(nt, **{'Base Color': col, 'Roughness': 0.62, 'Normal': BUMP(nt, h, 0.55, 0.006)})
    link(nt, b.outputs[0], out.inputs[0])
    M['fluted'] = m

    # plaster (walls / ceiling) with faint trowel variation
    def plaster(name, c0, c1):
        m, nt, out = new_mat(name)
        p = geo_pos(nt)
        n = NOISE(nt, p, 1.8, 4, 0.6)[0]
        col = RAMP(nt, n, [(0.3, hexl(c0)), (0.7, hexl(c1))])
        b = principled(nt, **{'Base Color': col, 'Roughness': 0.85,
                              'Normal': BUMP(nt, NOISE(nt, p, 30, 3)[0], 0.04, 0.01)})
        link(nt, b.outputs[0], out.inputs[0])
        return m
    M['wall'] = plaster('plaster', '#C9C0B3', '#D5CDC1')
    M['ceiling'] = plaster('ceiling', '#CFCAC3', '#D9D5CF')

    # rug: deep indigo-charcoal wool
    m, nt, out = new_mat('rug')
    oc = obj_coords(nt)
    pile = NOISE(nt, oc, 350, 2, 0.7)[0]
    big = NOISE(nt, oc, 2.5, 3, 0.6)[0]
    col = RAMP(nt, MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', big, 0.6), MATH(nt, 'MULTIPLY', pile, 0.4)),
               [(0.3, hexl('#1C1D2A')), (0.7, hexl('#2A2B3C'))])
    b = principled(nt, **{'Base Color': col, 'Roughness': 0.95, 'Sheen Weight': 0.6, 'Sheen Roughness': 0.5,
                          'Normal': BUMP(nt, pile, 0.5, 0.01)})
    link(nt, b.outputs[0], out.inputs[0])
    M['rug'] = m

    # mashrabiya lattice: timber where the mask is 1, warm backlight where 0
    from PIL import Image
    lp = os.path.join(tex_dir, '.lattice.png')
    Image.fromarray((lattice_mask() * 255).astype(np.uint8)).save(lp)
    limg = bpy.data.images.load(lp)
    limg.colorspace_settings.name = 'Non-Color'
    limg.pack()
    m, nt, out = new_mat('lattice')
    no_light(m)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (4.4 / 0.33, 2.3 / 0.33, 1.0)
    link(nt, tc.outputs['UV'], mp.inputs['Vector'])
    tx = nt.nodes.new('ShaderNodeTexImage')
    tx.image = limg
    tx.interpolation = 'Cubic'
    link(nt, mp.outputs[0], tx.inputs[0])
    mask = tx.outputs['Color']
    mk = MATH(nt, 'MULTIPLY', mask, 1.0)
    wood = RAMP(nt, NOISE(nt, obj_coords(nt), 14, 3)[0], [(0.3, hexl('#4A3222')), (0.7, hexl('#5E4130'))])
    col = MIXC(nt, mk, hexl('#2A1A10'), wood)
    em = MATH(nt, 'MULTIPLY', MATH(nt, 'SUBTRACT', 1.0, mk), 2.2)
    b = principled(nt, **{'Base Color': col, 'Roughness': 0.55, 'Emission Color': kelvin(2300) + (1,),
                          'Emission Strength': em, 'Normal': BUMP(nt, mk, 0.8, 0.02)})
    link(nt, b.outputs[0], out.inputs[0])
    M['lattice'] = m

    M['black'] = simple_mat('powder_black', hexl('#121314'), 0.4)
    m, nt, out = new_mat('alu')
    oc = obj_coords(nt)
    br = NOISE(nt, MIXVEC(nt, oc, (1.0, 400.0, 400.0)), 3.0, 2)[0]
    b = principled(nt, **{'Base Color': hexl('#B9BCC0'), 'Metallic': 1.0,
                          'Roughness': MATH(nt, 'ADD', 0.24, MATH(nt, 'MULTIPLY', br, 0.1)), 'Anisotropic': 0.5})
    link(nt, b.outputs[0], out.inputs[0])
    M['alu'] = m
    M['spacegrey'] = simple_mat('spacegrey', hexl('#4A4C50'), 0.32, 1.0)
    M['steel'] = simple_mat('steel', hexl('#B4B6B8'), 0.3, 1.0, **{'Anisotropic': 0.4})
    M['bezel'] = simple_mat('bezel', hexl('#0B0C0E'), 0.35)
    M['keys'] = keyboard_mat()
    M['ceramic'] = simple_mat('ceramic', hexl('#ECE8E1'), 0.18, **{'Coat Weight': 0.4, 'Coat Roughness': 0.05})
    M['coffee'] = simple_mat('coffee', hexl('#5A3A1A'), 0.1)
    M['leather'] = simple_mat('leather', hexl('#2B2420'), 0.55)
    M['paper'] = simple_mat('paper', hexl('#E8E4DA'), 0.8)
    M['pot'] = pot_mat()
    M['leaf'] = leaf_mat()
    M['soil'] = simple_mat('soil', hexl('#2A211A'), 0.95)
    M['trunk'] = simple_mat('trunk', hexl('#5A4632'), 0.8)
    M['mullion'] = simple_mat('mullion', hexl('#1A1C1F'), 0.35, 0.8)
    M['chair'] = fabric_mat('chair_mesh', hexl('#1B1C20'), 0.6, 300)
    M['chair_plastic'] = simple_mat('chair_plastic', hexl('#141416'), 0.45)
    M['glass'] = glass_mat()
    M['brass'] = simple_mat('brass', hexl('#C49A55'), 0.24, 1.0)
    M['alu_dark'] = simple_mat('alu_dark', hexl('#3A3C40'), 0.35, 1.0)
    M['pendant_led'] = emit_mat('pendant_led', kelvin(2900), 6.0, hexl('#F2EEE8'))
    M['downlight'] = emit_mat('downlight', kelvin(3200), 10.0, hexl('#F2EEE8'))
    M['cyan_led'] = emit_mat('cyan_led', tuple(hexl('#22D3EE')[:3]), 6.0, hexl('#22D3EE'))
    # people
    M['kandura'] = fabric_mat('kandura', hexl('#F3F2EF'), 0.8, 12, sheen=0.5, wrinkle=0.25)
    M['ghutra'] = fabric_mat('ghutra', hexl('#EFEDE8'), 0.8, 18, sheen=0.5, wrinkle=0.35)
    M['abaya'] = fabric_mat('abaya', hexl('#0E0E12'), 0.5, 14, sheen=0.12, wrinkle=0.3)
    M['shirt'] = fabric_mat('shirt', hexl('#9AA3AE'), 0.75, 16, sheen=0.3, wrinkle=0.3)
    M['blazer'] = fabric_mat('blazer', hexl('#262C3D'), 0.7, 20, sheen=0.15, wrinkle=0.2)
    M['charcoal'] = fabric_mat('charcoal', hexl('#36383D'), 0.75, 22, sheen=0.15, wrinkle=0.2)
    M['knit'] = fabric_mat('knit', hexl('#2E4A57'), 0.85, 40, sheen=0.3, wrinkle=0.25)
    M['denim'] = fabric_mat('denim', hexl('#4D6178'), 0.8, 30, sheen=0.2, wrinkle=0.25)
    M['agal'] = simple_mat('agal', hexl('#0A0A0A'), 0.6)
    m, nt, out = new_mat('hair')
    oc = obj_coords(nt)
    strands = NOISE(nt, MIXVEC(nt, oc, (220.0, 220.0, 25.0)), 1.0, 3, 0.6)[0]
    clump = NOISE(nt, oc, 40, 2)[0]
    b = principled(nt, **{'Base Color': MIXC(nt, clump, hexl('#0E0A08'), hexl('#2A1E16')),
                          'Roughness': MATH(nt, 'ADD', 0.35, MATH(nt, 'MULTIPLY', strands, 0.25)),
                          'Anisotropic': 0.7, 'Sheen Weight': 0.2,
                          'Normal': BUMP(nt, MATH(nt, 'ADD', strands, MATH(nt, 'MULTIPLY', clump, 0.6)), 0.6, 0.004)})
    link(nt, b.outputs[0], out.inputs[0])
    M['hair'] = m
    M['skin'] = simple_mat('skin', hexl('#6E4A36'), 0.45, **{'Subsurface Weight': 0.25,
                                                             'Subsurface Radius': (0.8, 0.35, 0.2)})
    return M


# ---------------------------------------------------------------------------------------------
# world (dusk) + city silhouette to the west (+x) and north (+y)
# ---------------------------------------------------------------------------------------------
SUN_AZ = Vector((1.0, 0.55, 0.0)).normalized()
HORIZON = (0.30, 0.17, 0.16)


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
    d = nt.nodes.new('ShaderNodeTexCoord').outputs['Generated']
    z = SEP(nt, d)[2]
    fac = MATH(nt, 'POWER', MATH(nt, 'MAXIMUM', z, 0.0), 0.55)
    col = RAMP(nt, fac, [
        (0.0, (0.20, 0.12, 0.16, 1)),
        (0.10, (0.12, 0.09, 0.20, 1)),
        (0.30, (0.050, 0.055, 0.20, 1)),
        (0.65, (0.020, 0.030, 0.11, 1)),
        (1.0, (0.008, 0.012, 0.05, 1))])
    dp = nt.nodes.new('ShaderNodeVectorMath')
    dp.operation = 'DOT_PRODUCT'
    link(nt, d, dp.inputs[0])
    dp.inputs[1].default_value = tuple(SUN_AZ)
    facing = MATH(nt, 'MAXIMUM', dp.outputs['Value'], 0.0)
    zpos = MATH(nt, 'MAXIMUM', z, 0.0)
    # amber band hugging the horizon toward the set sun, magenta above it
    g1 = MATH(nt, 'MULTIPLY', MATH(nt, 'POWER', facing, 2.5), MATH(nt, 'EXPONENT', MATH(nt, 'DIVIDE', zpos, -0.05)))
    g2 = MATH(nt, 'MULTIPLY', MATH(nt, 'POWER', facing, 1.5), MATH(nt, 'EXPONENT', MATH(nt, 'DIVIDE', zpos, -0.16)))

    def add(fac_s, a, c):
        n = nt.nodes.new('ShaderNodeMix')
        n.data_type = 'RGBA'
        n.blend_type = 'ADD'
        link(nt, fac_s, n.inputs[0])
        sock(nt, n.inputs[6], a)
        n.inputs[7].default_value = c
        return n.outputs[2]
    c = add(g2, col, (0.20, 0.05, 0.20, 1))
    c = add(g1, c, (0.95, 0.38, 0.08, 1))
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = strength
    link(nt, c, bg.inputs['Color'])
    link(nt, bg.outputs[0], out.inputs[0])


def build_city(world_strength, win_strength):
    rng = np.random.default_rng(17)
    GZ = -85.0
    bm = bmesh.new()
    tids = []
    BLOCK = 110.0
    for bx in range(-6, 20):
        for by in range(-6, 20):
            cx, cy = bx * BLOCK + BLOCK / 2, by * BLOCK + BLOCK / 2
            dist = math.hypot(cx, cy)
            ang = math.degrees(math.atan2(cy, cx))
            if dist < 260 or dist > 2000 or ang < -25 or ang > 110:
                continue
            for _ in range(int(rng.integers(1, 4))):
                fx, fy = rng.uniform(16, 44), rng.uniform(16, 44)
                ox = rng.uniform(-BLOCK / 2 + 10 + fx / 2, BLOCK / 2 - 10 - fx / 2)
                oy = rng.uniform(-BLOCK / 2 + 10 + fy / 2, BLOCK / 2 - 10 - fy / 2)
                dc = math.hypot(cx - 900, cy - 500)
                downtown = math.exp(-(dc / 450.0) ** 2)
                hgt = float(np.clip(rng.lognormal(math.log(32 + 150 * downtown), 0.45), 12, 300))
                tid = float(rng.random())
                parts = [(fx, fy, hgt, 0.0)]
                if hgt > 120 and rng.random() < 0.6:     # stepped crowns
                    s2 = rng.uniform(0.55, 0.75)
                    parts.append((fx * s2, fy * s2, hgt * rng.uniform(0.12, 0.25), hgt))
                    if rng.random() < 0.5:
                        parts.append((1.2, 1.2, hgt * 0.18, hgt * 1.2))   # thin spire / mast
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
    plane('city_ground', 6000, 6000, ground_mat(world_strength), loc=(1500, 1500, GZ))
    return ob


# ---------------------------------------------------------------------------------------------
# props
# ---------------------------------------------------------------------------------------------
def lathe(name, prof, mat, parent, loc, seg=48):
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0, z)) for r, z in prof]
    es = [bm.edges.new((vs[i], vs[i + 1])) for i in range(len(vs) - 1)]
    bmesh.ops.spin(bm, geom=vs + es, axis=(0, 0, 1), cent=(0, 0, 0), steps=seg, angle=2 * math.pi)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = obj_from_bm(name, bm, mat, parent, smooth=True)
    ob.location = loc
    return ob


def build_dallah(M, parent, loc):
    """Brass Arabic coffee pot with small cups on a tray (regional cue, no branding)."""
    root = empty('dallah', loc=loc, parent=parent)
    cyl('tray', 0.17, 0.012, (0, 0, 0.006), M['brass'], root, seg=64, bev=0.003)
    prof = [(0.0, 0.0), (0.052, 0.0), (0.058, 0.004), (0.074, 0.05), (0.072, 0.075), (0.05, 0.115),
            (0.042, 0.135), (0.046, 0.152), (0.040, 0.165), (0.028, 0.19), (0.030, 0.205), (0.046, 0.212),
            (0.040, 0.222), (0.034, 0.24), (0.020, 0.258), (0.008, 0.268), (0.012, 0.282), (0.0, 0.292)]
    lathe('dallah_body', prof, M['brass'], root, (-0.04, 0, 0.012))
    bm = bmesh.new()
    bm_capsule(bm, (0.02, 0, 0.09), (0.085, 0, 0.17), 0.012, 0.008)
    bm_capsule(bm, (0.085, 0, 0.17), (0.11, 0, 0.215), 0.008, 0.006)
    obj_from_bm('dallah_spout', bm, M['brass'], root, smooth=True)
    bm = bmesh.new()
    bm_torus(bm, (-0.115, 0, 0.13), 0.055, 0.006, rot=Euler((math.radians(90), 0, 0)).to_matrix(), n1=28, n2=8)
    h = obj_from_bm('dallah_handle', bm, M['brass'], root, smooth=True)
    for i in range(4):
        a = math.radians(200 + 40 * i)
        r = 0.12
        c = cyl('finjan', 0.022, 0.036, (r * math.cos(a) + 0.02, r * math.sin(a), 0.03), M['ceramic'], root,
                seg=32, r2=0.026, caps=False)
        s = c.modifiers.new('solid', 'SOLIDIFY')
        s.thickness = 0.002
        cyl('finjan_b', 0.021, 0.004, (0, 0, -0.016), M['ceramic'], c, seg=24)
    return root


def build_bottle(M, parent, loc):
    b = cyl('bottle', 0.034, 0.21, loc, M['steel'], parent, seg=40, bev=0.004)
    cyl('bottle_cap', 0.024, 0.03, (0, 0, 0.12), M['black'], b, seg=32, bev=0.003)
    return b


def build_table(M):
    T = empty('table')
    top = box('table_top', (1.30, 4.70, 0.045), (0, 2.75, 0.7425), M['walnut'], T, 0.01)
    for y in (1.15, 4.35):
        box('trestle_post', (0.10, 0.10, 0.68), (0, y, 0.38), M['black'], T, 0.006)
        box('trestle_foot', (0.95, 0.10, 0.04), (0, y, 0.02), M['black'], T, 0.006)
        box('trestle_head', (1.0, 0.09, 0.04), (0, y, 0.70), M['black'], T, 0.006)
    box('spine', (0.08, 3.3, 0.06), (0, 2.75, 0.66), M['black'], T, 0.006)
    # cable tray grommets on the centre line
    for y in (1.7, 3.0, 4.2):
        cyl('grommet', 0.045, 0.004, (0, y, 0.766), M['alu_dark'], T, seg=32)
        cyl('grommet_hole', 0.035, 0.003, (0, y, 0.768), M['black'], T, seg=32)
    return T


_FOLD_TEX = {}


def fold_tex(kind, scale):
    key = (kind, scale)
    if key not in _FOLD_TEX:
        t = bpy.data.textures.new('fold_%s_%g' % (kind, scale), kind)
        t.noise_scale = scale
        if kind == 'CLOUDS':
            t.noise_depth = 2
        _FOLD_TEX[key] = t
    return _FOLD_TEX[key]


def clothed(name, bm, mat, parent, voxel=0.011, folds=1.0, smooth_iter=5):
    """Remeshed soft body with cloth drape + wrinkles displaced into the surface (real geometry, not just bump)."""
    ob = obj_from_bm(name, bm, mat, parent)
    m = ob.modifiers.new('remesh', 'REMESH')
    m.mode = 'VOXEL'
    m.voxel_size = voxel
    m.use_smooth_shade = True
    s = ob.modifiers.new('presmooth', 'SMOOTH')
    s.factor = 0.7
    s.iterations = 4
    if folds > 0:
        for kind, sc, st in (('CLOUDS', 0.16, 0.016), ('MARBLE', 0.09, 0.008), ('CLOUDS', 0.045, 0.004)):
            d = ob.modifiers.new('fold', 'DISPLACE')
            d.texture = fold_tex(kind, sc)
            d.texture_coords = 'LOCAL'
            d.strength = st * folds
            d.mid_level = 0.5
    s = ob.modifiers.new('smooth', 'SMOOTH')
    s.factor = 0.5
    s.iterations = smooth_iter
    return ob


def build_person(M, name, loc, rot_deg, style, cloth='shirt', pose='lap', table_side=1):
    """Seated figure seen from behind (faces +y in local space), no face modelled.
    pose: 'lap' (hands in lap), 'laptop' (table-side hand on the laptop, leaning in), 'armrest' (leaning back)."""
    root = empty(name, loc=loc, rot=(0, 0, math.radians(rot_deg)))
    build_chair(M, root, name + '_chair')
    body = empty(name + '_body', loc=(0, 0, 0.45), parent=root)
    o = Vector((0, 0, -0.45))

    def P(x, y, z):
        return tuple(Vector((x, y, z)) + o)

    cl = bmesh.new()
    hands = bmesh.new()
    bm_ellip(cl, P(0, 0.0, 0.57), (0.18, 0.16, 0.11))
    for sx in (-1, 1):
        bm_capsule(cl, P(0.1 * sx, 0.02, 0.56), P(0.11 * sx, 0.42, 0.55), 0.08, 0.065)
        bm_capsule(cl, P(0.11 * sx, 0.42, 0.53), P(0.12 * sx, 0.46, 0.08), 0.055, 0.045)
        bm_ellip(cl, P(0.155 * sx, 0.045, 1.075), (0.07, 0.065, 0.055))
        ts = sx == table_side
        if pose == 'laptop' and ts:
            el = P(0.24 * sx, 0.16, 0.86)
            hd = P(0.30 * sx, 0.44, 0.83)
            bm_capsule(cl, P(0.19 * sx, 0.04, 1.05), el, 0.047, 0.041)
            bm_capsule(cl, el, hd, 0.039, 0.032)
            bm_ellip(hands, P(0.31 * sx, 0.49, 0.825), (0.034, 0.052, 0.018))
        elif pose == 'armrest':
            el = P(0.27 * sx, 0.0, 0.70)
            bm_capsule(cl, P(0.19 * sx, 0.04, 1.05), el, 0.047, 0.041)
            bm_capsule(cl, el, P(0.25 * sx, 0.26, 0.69), 0.039, 0.032)
            bm_ellip(hands, P(0.24 * sx, 0.31, 0.69), (0.032, 0.05, 0.02))
        else:
            bm_capsule(cl, P(0.19 * sx, 0.04, 1.05), P(0.215 * sx, 0.10, 0.80), 0.047, 0.041)
            bm_capsule(cl, P(0.215 * sx, 0.10, 0.80), P(0.13 * sx, 0.38, 0.68), 0.039, 0.032)
            bm_ellip(hands, P(0.115 * sx, 0.42, 0.67), (0.032, 0.05, 0.02))
    bm_ellip(cl, P(0, 0.02, 0.75), (0.15, 0.105, 0.15))
    bm_ellip(cl, P(0, 0.035, 0.95), (0.17, 0.11, 0.15))
    head = bmesh.new()
    if style == 'kandura':
        bm_capsule(cl, P(0, 0.0, 0.50), P(0, 0.3, 0.12), 0.2, 0.2)
        bm_ellip(head, P(0, 0.075, 1.345), (0.088, 0.1, 0.112))
        for i in range(9):
            t = i / 8.0
            bm_ellip(head, P(0, 0.02 - 0.085 * t, 1.37 - 0.36 * t), (0.085 + 0.105 * t, 0.022, 0.05),
                     Euler((math.radians(-12), 0, 0)).to_matrix())
        agal = bmesh.new()
        bm_torus(agal, P(0, 0.07, 1.41), 0.088, 0.011, rot=Euler((math.radians(-12), 0, 0)).to_matrix())
        bm_torus(agal, P(0, 0.07, 1.385), 0.092, 0.011, rot=Euler((math.radians(-12), 0, 0)).to_matrix())
        obj_from_bm(name + '_agal', agal, M['agal'], body, smooth=True)
        clothed(name + '_cloth', cl, M['kandura'], body, folds=1.2)
        clothed(name + '_ghutra', head, M['ghutra'], body, voxel=0.008, folds=0.9)
    elif style == 'abaya':
        bm_ellip(head, P(0, 0.075, 1.33), (0.095, 0.108, 0.118))
        bm_ellip(head, P(0, 0.03, 1.15), (0.17, 0.11, 0.12))
        bm_ellip(head, P(0, -0.005, 1.08), (0.21, 0.09, 0.15))
        clothed(name + '_cloth', cl, M['abaya'], body, folds=1.3)
        clothed(name + '_shayla', head, M['abaya'], body, voxel=0.008, folds=1.0)
    else:
        hair = bmesh.new()
        skin = bmesh.new()
        bm_ellip(hair, P(0, 0.07, 1.352), (0.086, 0.099, 0.101))
        bm_ellip(hair, P(0, 0.035, 1.30), (0.081, 0.06, 0.07))
        bm_ellip(hair, P(0.02, 0.10, 1.427), (0.072, 0.076, 0.036))
        bm_ellip(skin, P(0, 0.085, 1.325), (0.077, 0.092, 0.103))
        bm_capsule(skin, P(0, 0.06, 1.12), P(0, 0.075, 1.26), 0.052, 0.05)
        for sx in (-1, 1):
            bm_ellip(skin, P(0.079 * sx, 0.09, 1.325), (0.014, 0.026, 0.032))
        # collar band and a back yoke seam ridge
        bm_ellip(cl, P(0, 0.05, 1.125), (0.085, 0.075, 0.035))
        bm_ellip(cl, P(0, -0.07, 1.03), (0.15, 0.012, 0.012))
        clothed(name + '_top', cl, M[cloth], body, folds=1.0)
        h = clothed(name + '_hair', hair, M['hair'], body, voxel=0.006, folds=0.0, smooth_iter=3)
        d = h.modifiers.new('strands', 'DISPLACE')
        d.texture = fold_tex('STUCCI', 0.012)
        d.texture_coords = 'LOCAL'
        d.strength = 0.004
        h.modifiers.move(h.modifiers.find('strands'), len(h.modifiers) - 1)
        remeshed(name + '_skin', skin, M['skin'], body, voxel=0.008, smooth_iter=6)
        head.free()
    remeshed(name + '_hands', hands, M['skin'], body, voxel=0.007, smooth_iter=4)
    return root, body


def build_presenter(M, loc):
    """Standing woman in abaya and shayla at the wall screen, back to camera, explaining with a low open hand,
    a slim tablet in the other hand."""
    root = empty('presenter', loc=loc)
    body = empty('presenter_body', parent=root)
    cl = bmesh.new()
    bm_capsule(cl, (0, 0.0, 0.05), (0, 0.0, 1.10), 0.25, 0.165)
    bm_ellip(cl, (0, 0.0, 1.20), (0.18, 0.115, 0.2))
    for sx in (-1, 1):
        bm_ellip(cl, (0.16 * sx, 0.0, 1.37), (0.075, 0.07, 0.06))
    # left arm: holding a tablet against the body
    bm_capsule(cl, (-0.2, 0.0, 1.35), (-0.23, 0.04, 1.06), 0.05, 0.046)
    bm_capsule(cl, (-0.23, 0.04, 1.06), (-0.10, 0.17, 1.00), 0.046, 0.04)
    clothed('presenter_abaya', cl, M['abaya'], body, folds=1.4)
    hd = bmesh.new()
    bm_ellip(hd, (0, 0.03, 1.58), (0.098, 0.11, 0.122))
    bm_ellip(hd, (0, 0.0, 1.43), (0.17, 0.11, 0.12))
    bm_ellip(hd, (0, -0.03, 1.36), (0.21, 0.09, 0.16))
    clothed('presenter_shayla', hd, M['abaya'], body, voxel=0.008, folds=1.0)
    hl = bmesh.new()
    bm_ellip(hl, (-0.07, 0.19, 1.00), (0.04, 0.03, 0.05))
    remeshed('presenter_handl', hl, M['skin'], body, voxel=0.007, smooth_iter=4)
    box('presenter_tablet', (0.17, 0.008, 0.24), (-0.06, 0.205, 1.05), M['spacegrey'], body, 0.004,
        rot=(math.radians(-25), 0, math.radians(-15)))
    # right arm: relaxed, forearm forward at waist height, open hand toward the screen
    sh = empty('presenter_shoulder', loc=(0.2, 0.0, 1.36), parent=body)
    arm = bmesh.new()
    bm_capsule(arm, (0, 0, 0), (0.04, 0.05, -0.29), 0.05, 0.045)
    bm_capsule(arm, (0.04, 0.05, -0.29), (0.12, 0.30, -0.25), 0.045, 0.038)
    clothed('presenter_arm', arm, M['abaya'], sh, voxel=0.01, folds=1.0)
    hr = bmesh.new()
    bm_ellip(hr, (0.135, 0.35, -0.245), (0.03, 0.05, 0.016), Euler((0, math.radians(-30), 0.3)).to_matrix())
    remeshed('presenter_handr', hr, M['skin'], sh, voxel=0.007, smooth_iter=4)
    return root, body, sh


# ---------------------------------------------------------------------------------------------
# room
# ---------------------------------------------------------------------------------------------
X_L, X_R = -2.8, 2.8
Y_B, Y_F = -2.6, 6.25
CEIL = 3.0
CORNER_X = 1.45          # far wall: stone from X_L to here, glazing from here to X_R


def glazing_run(M, p0, p1, z0, z1, pitch, name):
    """Glass plane between p0 and p1 (xy), with mullions, transom and sill."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    L = d.length
    ang = math.atan2(d.y, d.x)
    mid = (p0 + p1) / 2
    plane(name + '_glass', L, z1 - z0, M['glass'], loc=(mid.x, mid.y, (z0 + z1) / 2),
          rot=(math.radians(90), 0, ang))
    n = max(int(round(L / pitch)), 1)
    for i in range(n + 1):
        q = p0 + d * (i / n)
        box(name + '_mullion', (0.06, 0.12, z1 - z0), (q.x, q.y, (z0 + z1) / 2), M['mullion'], None, 0.004,
            rot=(0, 0, ang))
    box(name + '_transom', (L, 0.07, 0.05), (mid.x, mid.y, 2.45), M['mullion'], None, 0.003, rot=(0, 0, ang))
    box(name + '_sill', (L, 0.16, 0.05), (mid.x, mid.y, 0.025), M['mullion'], None, 0.004, rot=(0, 0, ang))
    box(name + '_head', (L, 0.2, 0.12), (mid.x, mid.y, CEIL - 0.06), M['mullion'], None, 0.004, rot=(0, 0, ang))


def build_room(M):
    plane('floor', X_R - X_L, Y_F - Y_B, M['floor'], loc=(0, (Y_F + Y_B) / 2, 0))
    plane('ceiling', X_R - X_L, Y_F - Y_B, M['ceiling'], loc=(0, (Y_F + Y_B) / 2, CEIL), rot=(math.radians(180), 0, 0))
    plane('backwall', X_R - X_L, CEIL, M['wall'], loc=(0, Y_B, CEIL / 2), rot=(math.radians(-90), 0, 0))
    # left wall (plaster) with the lattice feature panel set into a timber frame
    plane('leftwall', Y_F - Y_B, CEIL, M['wall'], loc=(X_L, (Y_F + Y_B) / 2, CEIL / 2),
          rot=(math.radians(90), 0, math.radians(-90)))
    LY0, LY1, LZ0, LZ1 = 0.9, 5.3, 0.35, 2.65
    plane('lattice', LY1 - LY0, LZ1 - LZ0, M['lattice'], loc=(X_L + 0.03, (LY0 + LY1) / 2, (LZ0 + LZ1) / 2),
          rot=(math.radians(90), 0, math.radians(-90)))
    for (sy, sz, cy, cz) in [(LY1 - LY0 + 0.12, 0.06, (LY0 + LY1) / 2, LZ0 - 0.03),
                             (LY1 - LY0 + 0.12, 0.06, (LY0 + LY1) / 2, LZ1 + 0.03),
                             (0.06, LZ1 - LZ0, LY0 - 0.03, (LZ0 + LZ1) / 2),
                             (0.06, LZ1 - LZ0, LY1 + 0.03, (LZ0 + LZ1) / 2)]:
        box('lattice_frame', (0.07, sy, sz), (X_L + 0.035, cy, cz), M['walnut'], None, 0.006)
    # far wall: fluted stone up to the corner glazing
    fw = CORNER_X - X_L
    plane('farwall', fw, CEIL, M['fluted'], loc=((X_L + CORNER_X) / 2, Y_F, CEIL / 2), rot=(math.radians(90), 0, 0))
    box('corner_pier', (0.14, 0.14, CEIL), (CORNER_X, Y_F - 0.02, CEIL / 2), M['mullion'], None, 0.004)
    # glazing: far-right corner and the whole right wall
    glazing_run(M, (CORNER_X + 0.07, Y_F), (X_R, Y_F), 0.0, CEIL, 1.35, 'gf')
    glazing_run(M, (X_R, Y_F), (X_R, Y_B), 0.0, CEIL, 1.48, 'gr')
    box('slab_out_r', (0.6, Y_F - Y_B + 1.2, 0.5), (X_R + 0.35, (Y_F + Y_B) / 2, -0.25), M['mullion'], None, 0.01)
    box('slab_out_f', (X_R - CORNER_X + 1.2, 0.6, 0.5), ((X_R + CORNER_X) / 2, Y_F + 0.35, -0.25), M['mullion'],
        None, 0.01)
    # skirting
    box('skirt_l', (0.015, Y_F - Y_B, 0.08), (X_L + 0.008, (Y_F + Y_B) / 2, 0.04), M['black'], None, 0.002)
    # rug
    r = box('rug', (3.3, 5.9, 0.012), (0, 2.75, 0.006), M['rug'], None, 0.004)
    # ceiling: timber slat raft above the table with a shadow gap
    raft_w, raft_l = 2.9, 6.2
    sl = box('slat', (0.032, raft_l, 0.07), (-raft_w / 2, 2.7, CEIL - 0.06), M['oak'], None, 0.003)
    am = sl.modifiers.new('arr', 'ARRAY')
    am.use_relative_offset = False
    am.use_constant_offset = True
    am.constant_offset_displace = (0.09, 0, 0)
    am.count = int(raft_w / 0.09) + 1
    box('raft_back', (raft_w + 0.1, raft_l, 0.01), (0, 2.7, CEIL - 0.02), M['black'], None, 0.0)
    # recessed downlights along the walls (fixtures only; the light comes from real lamps below)
    for y in (0.3, 2.1, 3.9):
        cyl('dl_disc', 0.05, 0.004, (-2.25, y, CEIL - 0.003), M['downlight'], seg=24)
        cyl('dl_ring', 0.06, 0.004, (-2.25, y, CEIL - 0.001), M['alu_dark'], seg=24)


def build_wall_screen(M, ui_mat):
    W, H = 3.0, 3.0 * 9 / 16
    cx, cz = -0.65, 1.62
    box('vw_back', (W + 0.04, 0.06, H + 0.04), (cx, Y_F - 0.035, cz), M['bezel'], None, 0.004)
    scr = plane('vw_screen', W, H, ui_mat, None, loc=(cx, Y_F - 0.066, cz), rot=(math.radians(90), 0, 0))
    # credenza with cyan wash under it
    box('credenza', (2.7, 0.45, 0.5), (cx, Y_F - 0.26, 0.37), M['walnut'], None, 0.008)
    for i in range(3):
        box('cred_seam', (0.004, 0.005, 0.46), (cx - 0.45 + 0.9 * i, Y_F - 0.483, 0.37), M['black'], None, 0.0)
    plane('cred_led', 2.6, 0.03, M['cyan_led'], loc=(cx, Y_F - 0.3, 0.118), rot=(math.radians(180), 0, 0))
    L = bpy.data.lights.new('cred_wash', 'AREA')
    L.shape = 'RECTANGLE'
    L.size, L.size_y = 2.6, 0.06
    L.energy = 14.0
    L.color = tuple(hexl('#22D3EE')[:3])
    ob = link_obj(bpy.data.objects.new('cred_wash', L))
    ob.location = (cx, Y_F - 0.3, 0.11)
    # screen spill toward the room
    L = bpy.data.lights.new('vw_spill', 'AREA')
    L.shape = 'RECTANGLE'
    L.size, L.size_y = W, H
    L.energy = 170.0
    L.color = (0.42, 0.62, 1.0)
    ob = link_obj(bpy.data.objects.new('vw_spill', L))
    ob.location = (cx, Y_F - 0.12, cz)
    ob.rotation_euler = (math.radians(-90), 0, 0)
    return scr


def add_pendant(M, x, y, drop=1.0):
    zc = CEIL - drop
    cyl('cord', 0.003, drop, (x, y, CEIL - drop / 2), M['black'], seg=8)
    shade = cyl('shade', 0.18, 0.17, (x, y, zc), M['black'], r2=0.18, caps=False, seg=48)
    s = shade.modifiers.new('solid', 'SOLIDIFY')
    s.thickness = 0.004
    shade.data.materials.append(M['brass'])
    s.material_offset = 1
    cyl('shade_top', 0.18, 0.01, (x, y, zc + 0.085), M['black'], seg=48)
    cyl('canopy', 0.05, 0.03, (x, y, CEIL - 0.015), M['black'], seg=24)
    cyl('diffuser', 0.168, 0.006, (x, y, zc - 0.06), M['pendant_led'], seg=48)
    L = bpy.data.lights.new('pendant', 'SPOT')
    L.spot_size = math.radians(105)
    L.spot_blend = 0.65
    L.energy = 120.0
    L.color = kelvin(2900)
    L.shadow_soft_size = 0.15
    ob = link_obj(bpy.data.objects.new('pendant_light', L))
    ob.location = (x, y, zc - 0.10)


def build_lights(M):
    # three drum pendants over the table (dark shades, brass inside, opal diffuser)
    for y in (2.35, 3.95):
        add_pendant(M, 0.0, y, drop=0.62)
    # warm glow from the lattice wall (its open pattern is the fixture)
    L = bpy.data.lights.new('lattice_glow', 'AREA')
    L.shape = 'RECTANGLE'
    L.size, L.size_y = 4.3, 2.2
    L.energy = 16.0
    L.color = kelvin(2300)
    ob = link_obj(bpy.data.objects.new('lattice_glow', L))
    ob.location = (X_L + 0.06, 3.1, 1.5)
    ob.rotation_euler = (0, math.radians(-90), 0)
    # two wall downlights (left wall, near the camera) for a little fill on the near people
    for y in (0.3,):
        L = bpy.data.lights.new('down', 'SPOT')
        L.energy = 35.0
        L.color = kelvin(3400)
        L.spot_size = math.radians(80)
        L.spot_blend = 0.8
        L.shadow_soft_size = 0.05
        ob = link_obj(bpy.data.objects.new('downlight', L))
        ob.location = (-2.25, y, CEIL - 0.02)
    # last light of the sun, very low over the sea of towers to the west (+x)
    L = bpy.data.lights.new('sun', 'SUN')
    L.energy = 1.0
    L.angle = math.radians(2.0)
    L.color = (1.0, 0.52, 0.22)
    ob = link_obj(bpy.data.objects.new('sun', L))
    d = Vector((-SUN_AZ.x, -SUN_AZ.y, -0.075)).normalized()
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


# ---------------------------------------------------------------------------------------------
# camera & animation
# ---------------------------------------------------------------------------------------------
CAM_TGT = Vector((-0.45, Y_F, 1.42))


def cam_state(f):
    th = 2 * math.pi * ((f - 1) % NF) / NF
    pos = Vector((-0.12 + 0.34 * math.sin(th), -1.25 + 0.06 * (1 - math.cos(th)), 1.52 + 0.035 * math.cos(th)))
    tgt = CAM_TGT + Vector((0.10 * math.sin(th), 0, 0))
    return pos, tgt


def animate(cam, people, pres_body, pres_sh, leans):
    for f in range(-2, NF + 4):
        pos, tgt = cam_state(f)
        cam.location = pos
        q = (tgt - pos).to_track_quat('-Z', 'Y')
        cam.rotation_euler = q.to_euler('XYZ')
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        th = 2 * math.pi * ((f - 1) % NF) / NF
        for i, b in enumerate(people):
            b.rotation_euler = (math.radians(leans[i] + 1.0 * math.sin(th + i * 2.0) + 0.5 * math.sin(2 * th + i)), 0.0,
                                math.radians(1.6 * math.sin(th + i * 1.3)))
            b.keyframe_insert('rotation_euler', frame=f)
        pres_body.rotation_euler = (0, math.radians(0.8 * math.sin(th)), math.radians(2.0 * math.sin(th + 0.7)))
        pres_body.keyframe_insert('rotation_euler', frame=f)
        # arm: points at the graph and sweeps slowly along it (two calm sweeps per loop)
        pres_sh.rotation_euler = (math.radians(4 * math.sin(2 * th)), 0, math.radians(-6 + 6 * math.sin(2 * th + 0.5)))
        pres_sh.keyframe_insert('rotation_euler', frame=f)
    for ob in [cam, pres_body, pres_sh] + list(people):
        ad = ob.animation_data
        if ad and ad.action:
            for fc in iter_fcurves(ad.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'


# ---------------------------------------------------------------------------------------------
# scene assembly
# ---------------------------------------------------------------------------------------------
WORLD_STRENGTH = 1.5
WIN_STRENGTH = 1.2


def silhouette_people(objs):
    """Light linking: the warm room fixtures (pendants, wall downlight) do not light the people, so they read as
    back-view silhouettes rim-lit by the wall screen, the window and the lattice glow."""
    coll = bpy.data.collections.new('people_rx')
    for o in objs:
        coll.objects.link(o)
    for ob in bpy.data.objects:
        if ob.type == 'LIGHT' and ob.name.startswith(('pendant_light', 'downlight')):
            try:
                ob.light_linking.receiver_collection = coll
                for co in coll.collection_objects:
                    co.light_linking.link_state = 'EXCLUDE'
            except Exception as e:
                print(TAG, 'light linking unavailable:', e)


def seat_dir_rot(person_xy, laptop_xy):
    dx, dy = person_xy[0] - laptop_xy[0], person_xy[1] - laptop_xy[1]
    n = math.hypot(dx, dy)
    return math.atan2(dx / n, -dy / n)


def build_scene(preview, ui_dir):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    rng = np.random.default_rng(42)
    M = build_materials(ui_dir)
    build_world(WORLD_STRENGTH)
    build_city(WORLD_STRENGTH, WIN_STRENGTH)
    build_room(M)
    build_lights(M)

    dash_imgs = [np_to_image('dash%d' % i, dashboard(i), path=os.path.join(ui_dir, '.dash%d.png' % i)) for i in range(4)]
    dash_mats = [no_light(screen_mat('dash%d' % i, dash_imgs[i], 0.6)) for i in range(4)]
    for im in dash_imgs:
        im.pack()
    ui_img = np_to_image('wall_ui', wall_ui(1), path=os.path.join(ui_dir, '.ui_init.png'))
    ui_mat = no_light(screen_mat('wall_screen', ui_img, 2.0))
    scr = build_wall_screen(M, ui_mat)
    T = build_table(M)

    # the team: both sides, chairs turned toward the screen, all seen from behind
    seats = [  # (x, y, side, style, cloth, pose, lean_deg)
        (-1.02, 0.85, -1, 'shirt', 'blazer', 'armrest', 3),
        (1.00, 1.35, 1, 'shirt', 'charcoal', 'laptop', -9),
        (-1.00, 2.20, -1, 'abaya', None, 'laptop', -7),
        (1.02, 2.70, 1, 'shirt', 'denim', 'lap', -2),
        (-1.00, 3.55, -1, 'shirt', 'knit', 'laptop', -10),
        (1.00, 4.05, 1, 'kandura', None, 'armrest', 2),
    ]
    people = []
    people_objs = []
    leans = []
    for i, (x, y, side, style, cloth, pose, lean) in enumerate(seats):
        rot = (-18 if side < 0 else 18) + float(rng.uniform(-5, 5))
        root, body = build_person(M, 'p%d' % i, (x, y, 0), rot, style, cloth or 'shirt', pose, -side)
        people.append(body)
        leans.append(lean)
        people_objs.extend(o for o in root.children_recursive if '_chair' not in o.name and o.type == 'MESH')
        lx, ly = side * 0.36, y + 0.30
        rz = seat_dir_rot((x, y), (lx, ly)) + float(rng.uniform(-0.08, 0.08))
        lap = build_laptop(M, T, dash_mats[i % 4], (lx, ly, 0.765), rz, 'lap%d' % i)
        if i % 2 == 0:
            build_cup(M, T, (side * 0.48, y + 0.62, 0.8125))
        else:
            build_bottle(M, T, (side * 0.50, y + 0.66, 0.87))
        if i in (0, 3, 4):
            build_notebook(M, T, (side * 0.30, y - 0.12, 0.772), math.radians(float(rng.uniform(-20, 20))))
    # empty chair at the far end, pulled out toward the screen
    ch = empty('chair_end', loc=(0.35, 5.45, 0), rot=(0, 0, math.radians(160)))
    build_chair(M, ch, 'chair_end')
    build_dallah(M, T, (0.08, 1.95, 0.765))
    # phone face down, a second notebook near the far end
    box('phone', (0.075, 0.155, 0.008), (0.25, 3.35, 0.769), M['bezel'], T, 0.003, rot=(0, 0, 0.3))
    build_notebook(M, T, (-0.22, 4.55, 0.772), math.radians(8))
    proot, pres_body, pres_sh = build_presenter(M, (-1.75, 5.42, 0))
    people_objs.extend(o for o in proot.children_recursive if o.type == 'MESH')
    silhouette_people(people_objs)

    build_fig(M, 'fig', (-2.25, 5.75, 0), rng)
    build_snake_plant(M, 'snake', (2.3, 0.2, 0), 1.0, rng)

    # camera
    camd = bpy.data.cameras.new('cam')
    camd.lens = 40.0
    camd.sensor_width = 36.0
    camd.dof.use_dof = True
    foc = empty('focus', loc=(-1.0, 5.75, 1.4))
    camd.dof.focus_object = foc
    camd.dof.aperture_fstop = 1.6
    camd.dof.aperture_blades = 7
    camd.dof.aperture_rotation = math.radians(10)
    camd.clip_start = 0.05
    camd.clip_end = 8000
    cam = link_obj(bpy.data.objects.new('camera', camd))
    scn.camera = cam
    animate(cam, people, pres_body, pres_sh, leans)
    return ui_img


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
    c.transmission_bounces = 1
    c.transparent_max_bounces = 6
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
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.use_animated_seed = True
    c.seed = 23
    vs = scn.view_settings
    vs.view_transform = 'AgX'
    for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try:
            vs.look = look
            break
        except Exception:
            continue
    vs.exposure = 1.0
    vs.gamma = 1.0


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
    ap.add_argument('--ui-only', action='store_true', help='write the wall-screen images only (debug)')
    a = ap.parse_args(argv)
    res = tuple(int(v) for v in a.res.lower().split('x'))
    os.makedirs(a.out, exist_ok=True)
    frames = [int(v) for v in a.frames.split(',')] if a.frames else list(range(a.start, a.end + 1))
    if a.ui_only:
        from PIL import Image
        for f in frames:
            Image.fromarray((wall_ui(f) * 255).astype(np.uint8)).save(os.path.join(a.out, 'ui_%04d.png' % f))
        return
    t0 = time.time()
    ui_img = build_scene(a.preview, a.out)
    setup_render(res, a.samples, a.preview)
    print('%s scene built in %.1fs' % (TAG, time.time() - t0), flush=True)
    try:
        cpu = [l.split(':', 1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')]
        print('%s cpu %s x%d' % (TAG, cpu[0] if cpu else '?', os.cpu_count() or 0), flush=True)
    except Exception:
        pass
    scn = bpy.context.scene
    for f in frames:
        t1 = time.time()
        scn.frame_set(f)
        uip = os.path.join(a.out, '.ui_%04d.png' % f)
        np_to_image('wall_ui', wall_ui(f), ui_img, path=uip)
        raw = os.path.join(a.out, '.raw_%04d.png' % f)
        scn.render.filepath = raw
        t2 = time.time()
        bpy.ops.render.render(write_still=True)
        print('%s render-only %.1fs' % (TAG, time.time() - t2), flush=True)
        finish(raw, os.path.join(a.out, 'frame_%04d.png' % f), f)
        os.remove(raw)
        os.remove(uip)
        print('%s frame %d %.1fs' % (TAG, f, time.time() - t1), flush=True)
    for junk in ['.ui_init.png', '.lattice.png'] + ['.dash%d.png' % i for i in range(4)]:
        try:
            os.remove(os.path.join(a.out, junk))
        except OSError:
            pass


if __name__ == '__main__':
    main()
