#!/usr/bin/env python3
"""vendor-due-diligence: scrutinising an AI vendor before you buy.

Late evening, a boardroom high in a Gulf tower. Over the shoulder of a buyer (soft, seen from behind),
the camera pushes slowly along a walnut table toward a tabbed contract under a hard pool of warm light:
fountain pen, folded reading glasses, a finjan of gahwa, a dallah on a brass tray. Further down the table
the vendor's laptop and a small demo device glow cyan/azure; a second person sits turned to the window.
The city spreads out below as soft bokeh. No text, logos or faces.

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
TZ = 0.75          # table top height
CEIL = 2.9
GLASS_Y = 3.75     # far glazing
GLASS_X = 2.10     # right glazing
WALL_X = -1.90     # left (slatted) wall


# ----------------------------------------------------------------------------------------------
# small helpers
# ----------------------------------------------------------------------------------------------
def s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hexl(h, a=1.0):
    h = h.lstrip('#')
    return tuple(s2l(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4)) + (a,)


def kelvin(t):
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


def MIXC(nt, fac, a, b, blend='MIX'):
    n = nt.nodes.new('ShaderNodeMix')
    n.data_type = 'RGBA'
    n.blend_type = blend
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


def MIXVEC(nt, v, scale):
    n = nt.nodes.new('ShaderNodeVectorMath')
    n.operation = 'MULTIPLY'
    link(nt, v, n.inputs[0])
    n.inputs[1].default_value = scale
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


def obj_coords(nt):
    return nt.nodes.new('ShaderNodeTexCoord').outputs['Object']


def no_light(m):
    try:
        m.cycles.emission_sampling = 'NONE'
    except Exception:
        pass
    return m


def float_image(name, arr, colorspace='Linear Rec.709'):
    """numpy (H, W, 3|4) top-row-first -> in-memory float image (no files needed)."""
    h, w = arr.shape[:2]
    if arr.shape[2] == 3:
        arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], -1)
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=True)
    img.colorspace_settings.name = colorspace
    img.pixels.foreach_set(np.ascontiguousarray(arr[::-1]).astype(np.float32).ravel())
    try:
        img.pack()
    except Exception:
        pass
    return img


def srgb_to_lin(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).astype(np.float32)


def img_node(nt, img, vec=None, interp='Linear', ext='EXTEND'):
    t = nt.nodes.new('ShaderNodeTexImage')
    t.image = img
    t.interpolation = interp
    t.extension = ext
    if vec is not None:
        link(nt, vec, t.inputs[0])
    return t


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
        for mm in (mat if isinstance(mat, (list, tuple)) else [mat]):
            me.materials.append(mm)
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


def box(name, size, loc, mat, parent=None, bev=0.003, rot=(0, 0, 0), seg=3):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    ob = obj_from_bm(name, bm, mat, parent)
    ob.location = loc
    ob.rotation_euler = rot
    if bev > 0:
        bevel(ob, bev, seg)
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


def plane(name, w, h, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), xs=1, ys=1):
    bm = bmesh.new()
    bm.loops.layers.uv.new('UVMap')
    bmesh.ops.create_grid(bm, x_segments=xs, y_segments=ys, size=0.5, calc_uvs=True)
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


def lathe(name, prof, mat, parent=None, loc=(0, 0, 0), seg=64, smooth=True):
    """Surface of revolution about local Z from a (r, z) profile."""
    bm = bmesh.new()
    vs = [bm.verts.new((max(r, 0.0), 0.0, z)) for r, z in prof]
    for a, b in zip(vs[:-1], vs[1:]):
        bm.edges.new((a, b))
    bmesh.ops.spin(bm, geom=list(bm.verts) + list(bm.edges), cent=(0, 0, 0), axis=(0, 0, 1),
                   angle=2 * math.pi, steps=seg, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = obj_from_bm(name, bm, mat, parent, smooth=smooth)
    ob.location = loc
    return ob


def curve_obj(name, pts, radius, mat, parent=None, radii=None, closed=False, res=12, bres=4, kind='BEZIER'):
    cv = bpy.data.curves.new(name, 'CURVE')
    cv.dimensions = '3D'
    cv.bevel_depth = radius
    cv.bevel_resolution = bres
    cv.resolution_u = res
    cv.use_fill_caps = True
    if kind == 'BEZIER':
        sp = cv.splines.new('BEZIER')
        sp.bezier_points.add(len(pts) - 1)
        for i, (bp, p) in enumerate(zip(sp.bezier_points, pts)):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = 'AUTO'
            if radii is not None:
                bp.radius = radii[i]
    else:
        sp = cv.splines.new('NURBS')
        sp.points.add(len(pts) - 1)
        for i, (pp, p) in enumerate(zip(sp.points, pts)):
            pp.co = (p[0], p[1], p[2], 1.0)
            if radii is not None:
                pp.radius = radii[i]
        sp.use_endpoint_u = not closed
        sp.order_u = 3
    sp.use_cyclic_u = closed
    ob = link_obj(bpy.data.objects.new(name, cv))
    if mat is not None:
        cv.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def bm_ellip(bm, c, r, rot=None, us=20, vs=12):
    M = Matrix.Translation(Vector(c))
    if rot is not None:
        M = M @ rot.to_4x4()
    M = M @ Matrix.Diagonal((r[0], r[1], r[2], 1.0))
    bmesh.ops.create_uvsphere(bm, u_segments=us, v_segments=vs, radius=1.0, matrix=M)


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
# generated pictures (numpy / PIL): contract pages, laptop UI, table wear, the city below
# ----------------------------------------------------------------------------------------------
def page_image(seed, top=False, w=1240, h=1754):
    """A4 page with greeked 'text': word-shaped glyph strokes, clause numbers, a highlighter stroke and ink
    marks on the top page. Nothing is readable (no letterforms)."""
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(seed)
    S = 2
    W, H = w * S, h * S
    im = Image.new('RGB', (W, H), (240, 237, 229))
    d = ImageDraw.Draw(im, 'RGBA')
    ink = (38, 38, 44, 255)
    mx0, mx1 = int(0.12 * W), int(0.88 * W)
    xh = 13 * S // 2 * 2          # x-height in px (draw scale)
    lh = int(xh * 3.1)

    def word(x, y, n, bold=False):
        for _ in range(n):
            cw = int(xh * rng.uniform(0.45, 0.75))
            kind = rng.random()
            top_ = y - xh if kind < 0.72 else y - int(xh * 1.55)
            bot = y if rng.random() > 0.12 else y + int(xh * 0.45)
            sw = max(2, int(cw * (0.38 if bold else 0.26)))
            d.rectangle((x, top_, x + sw, bot), fill=ink)
            if rng.random() < 0.6:
                d.rectangle((x, y - xh, x + cw - 2, y - xh + sw - 1), fill=ink)
            if rng.random() < 0.5:
                d.rectangle((x + cw - sw - 1, y - xh, x + cw - 2, y), fill=ink)
            x += cw + max(2, int(xh * 0.12))
        return x

    def line(y, x0, x1, last=False, bold=False):
        x = x0
        words = []
        while True:
            n = int(rng.integers(2, 10))
            wlen = n * int(xh * 0.72)
            if x + wlen > x1:
                break
            words.append(n)
            x += wlen + int(xh * 0.55)
        x = x0
        for i, n in enumerate(words):
            x = word(x, y, n, bold) + int(xh * 0.55)
            if last and i > len(words) * rng.uniform(0.35, 0.8):
                break
        return x

    y = int(0.085 * H)
    lines_y = []
    if top:
        # title block: a short centred bold line and a rule
        line(y + xh, int(0.36 * W), int(0.64 * W), bold=True)
        y += int(lh * 1.6)
        d.rectangle((mx0, y, mx1, y + S), fill=(70, 70, 78, 255))
        y += lh
    clause = 0
    while y < 0.86 * H:
        clause += 1
        # clause number + bold heading
        d.rectangle((mx0, y - xh, mx0 + int(xh * 1.1), y), fill=ink)
        line(y, mx0 + int(xh * 2.2), int(mx0 + (mx1 - mx0) * rng.uniform(0.4, 0.7)), bold=True)
        y += lh
        nl = int(rng.integers(3, 8))
        for i in range(nl):
            if y > 0.88 * H:
                break
            line(y, mx0 + int(xh * 2.2), mx1, last=(i == nl - 1))
            lines_y.append(y)
            y += lh
        y += int(lh * 0.6)
    # footer: page rule and initials box
    fy = int(0.93 * H)
    d.rectangle((mx0, fy, mx1, fy + S), fill=(90, 90, 98, 255))
    d.rectangle((int(0.78 * W), fy + 20, int(0.88 * W), fy + 90), outline=(80, 80, 88, 255), width=S * 2)
    if top and lines_y:
        # highlighter over one clause line (amber, translucent) + blue-black ink: underline, margin tick, ring
        k = len(lines_y) // 3
        hy = lines_y[k]
        d.rounded_rectangle((mx0 + int(xh * 2.0), hy - int(xh * 1.35), int(0.80 * W), hy + int(xh * 0.55)),
                            radius=8, fill=(245, 178, 40, 95))
        hy2 = lines_y[min(k + 4, len(lines_y) - 1)]
        pts = [(mx0 + int(xh * 2.2) + i * 18, hy2 + int(xh * 0.45) + int(5 * math.sin(i * 0.7)) + int(rng.integers(-2, 3)))
               for i in range(int((0.62 * W - mx0) / 18))]
        d.line(pts, fill=(28, 40, 92, 230), width=5)
        tx, ty = int(0.065 * W), hy2 - xh
        d.line([(tx, ty), (tx + 18, ty + 22), (tx + 52, ty - 30)], fill=(28, 40, 92, 230), width=6)
        cx, cy = int(0.07 * W), lines_y[min(k + 9, len(lines_y) - 1)] - xh // 2
        d.ellipse((cx - 40, cy - 30, cx + 44, cy + 32), outline=(28, 40, 92, 220), width=5)
        # initials scribble in the box
        bx, by = int(0.795 * W), fy + 55
        sp = [(bx + i * 7, by + int(18 * math.sin(i * 0.9) * math.exp(-i / 30.0))) for i in range(26)]
        d.line(sp, fill=(28, 40, 92, 230), width=5)
    im = im.resize((w, h), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255.0
    # paper fibre / tone variation
    n = rng.normal(0, 1, (h // 8 + 1, w // 8 + 1)).astype(np.float32)
    n = np.kron(n, np.ones((8, 8), np.float32))[:h, :w]
    a *= (1.0 + 0.010 * n)[..., None]
    return srgb_to_lin(a)


def laptop_ui(w=1440, h=900):
    """Vendor demo dashboard: dark navy, cyan area chart, azure bars, magenta ring. Shapes only, no text."""
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (w, h), (8, 13, 28))
    d = ImageDraw.Draw(im, 'RGBA')
    rng = np.random.default_rng(5)
    d.rectangle((0, 0, 70, h), fill=(12, 19, 40))
    for i in range(6):
        d.rounded_rectangle((22, 120 + i * 70, 48, 146 + i * 70), radius=6, fill=(40, 70, 120, 255) if i else (34, 211, 238, 255))
    # cards
    for i in range(3):
        x0 = 110 + i * 430
        d.rounded_rectangle((x0, 60, x0 + 400, 200), radius=14, fill=(16, 26, 52))
        d.rounded_rectangle((x0 + 24, 90, x0 + 24 + int(rng.uniform(120, 220)), 108), radius=6, fill=(70, 100, 150))
        d.rounded_rectangle((x0 + 24, 135, x0 + 24 + int(rng.uniform(160, 330)), 165), radius=8,
                            fill=[(34, 211, 238), (59, 130, 246), (217, 70, 239)][i])
    # big area chart
    d.rounded_rectangle((110, 230, 940, 830), radius=16, fill=(13, 22, 46))
    xs = np.linspace(150, 900, 60)
    ys = 700 - 220 * (0.5 + 0.5 * np.sin(np.linspace(0, 5, 60))) * np.linspace(0.6, 1.0, 60) - rng.uniform(0, 30, 60)
    poly = [(float(x), float(y)) for x, y in zip(xs, ys)] + [(900, 790), (150, 790)]
    d.polygon(poly, fill=(34, 211, 238, 70))
    d.line([(float(x), float(y)) for x, y in zip(xs, ys)], fill=(34, 211, 238, 255), width=5)
    ys2 = ys + 70 + 20 * np.sin(np.linspace(0, 9, 60))
    d.line([(float(x), float(y)) for x, y in zip(xs, ys2)], fill=(59, 130, 246, 255), width=4)
    for gy in range(300, 800, 100):
        d.line([(150, gy), (900, gy)], fill=(40, 60, 100, 120), width=1)
    # bars + ring
    d.rounded_rectangle((970, 230, 1400, 520), radius=16, fill=(13, 22, 46))
    for i in range(9):
        bh = int(rng.uniform(40, 220))
        d.rounded_rectangle((1000 + i * 44, 490 - bh, 1028 + i * 44, 490), radius=5, fill=(59, 130, 246, 255))
    d.rounded_rectangle((970, 550, 1400, 830), radius=16, fill=(13, 22, 46))
    d.ellipse((1080, 590, 1290, 800), outline=(30, 45, 80), width=26)
    d.arc((1080, 590, 1290, 800), start=-90, end=170, fill=(217, 70, 239), width=26)
    d.arc((1080, 590, 1290, 800), start=170, end=235, fill=(34, 211, 238), width=26)
    a = np.asarray(im, np.float32) / 255.0
    return srgb_to_lin(a)


def table_wear(w=2048, h=512, seed=3):
    """Wear mask for the table top (x across, y along). R: smudge/fingerprint haze, G: cup rings, B: scratches."""
    from PIL import Image, ImageDraw, ImageFilter
    rng = np.random.default_rng(seed)
    sm = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(sm)
    for _ in range(90):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        rx, ry = rng.uniform(10, 60), rng.uniform(6, 30)
        d.ellipse((x - rx, y - ry, x + rx, y + ry), fill=int(rng.uniform(40, 140)))
    for _ in range(220):   # fingertip prints in clusters near the seats
        x, y = rng.uniform(0, w), rng.choice([rng.uniform(0, 0.12), rng.uniform(0.88, 1.0), rng.uniform(0, 1)]) * h
        r = rng.uniform(4, 8)
        d.ellipse((x - r, y - r * 1.3, x + r, y + r * 1.3), fill=int(rng.uniform(80, 200)))
    sm = sm.filter(ImageFilter.GaussianBlur(5))
    rg = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(rg)
    for (x, y, r) in [(0.18, 0.36, 22), (0.21, 0.40, 21), (0.70, 0.22, 24), (0.55, 0.78, 20)]:
        cx, cy = x * w, y * h
        for k in range(3):
            rr = r + k * 0.6
            d.arc((cx - rr, cy - rr, cx + rr, cy + rr), start=rng.uniform(0, 90), end=rng.uniform(250, 360),
                  fill=int(170 - 40 * k), width=2)
    rg = rg.filter(ImageFilter.GaussianBlur(0.8))
    sc = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(sc)
    for _ in range(900):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        L = rng.uniform(5, 60)
        a = rng.normal(0.0, 0.5) + (math.pi / 2 if rng.random() < 0.3 else 0.0)
        d.line((x, y, x + L * math.cos(a), y + L * math.sin(a)), fill=int(rng.uniform(60, 200)), width=1)
    arr = np.stack([np.asarray(sm, np.float32), np.asarray(rg, np.float32), np.asarray(sc, np.float32)], -1) / 255.0
    return arr


def disc_blur(img, radius):
    """Convolve every channel with a soft heptagonal (7-blade) disc via FFT (bokeh pre-blur)."""
    h, w = img.shape[:2]
    yy, xx = np.mgrid[-h // 2:h - h // 2, -w // 2:w - w // 2].astype(np.float32)
    ang = np.arctan2(yy, xx)
    n = 7
    k = math.pi / n
    poly_r = radius * math.cos(k) / np.cos(((ang + 0.17) % (2 * k)) - k)
    rr = np.hypot(xx, yy)
    ker = np.clip(poly_r - rr + 0.5, 0, 1)
    ker *= 0.75 + 0.25 * np.clip(rr / max(radius, 1), 0, 1)     # slightly brighter rim
    ker /= ker.sum()
    K = np.fft.rfft2(np.fft.ifftshift(ker))
    out = np.empty_like(img)
    for c in range(img.shape[2]):
        out[..., c] = np.fft.irfft2(np.fft.rfft2(img[..., c]) * K, s=(h, w))
    return np.maximum(out, 0)


# the city lives on the inside of a cylinder (radius R around the room) seen from ~200 m up
CYL_R = 300.0
PHI0, PHI1 = math.radians(-60), math.radians(115)
ZTOP, ZBOT = 120.0, -170.0
TOWER_H = 205.0


def city_image(W=4096, H=1536, seed=11):
    rng = np.random.default_rng(seed)
    img = np.zeros((H, W, 3), np.float32)
    span = PHI1 - PHI0

    def proj(x, y, z):
        phi = np.arctan2(x, y)
        D = np.hypot(x, y)
        zc = (z - TOWER_H) * CYL_R / D
        u = (phi - PHI0) / span * W
        v = (ZTOP - zc) / (ZTOP - ZBOT) * H
        return u, v, D

    def splat(u, v, col, inten):
        ok = (u >= 0) & (u < W - 1) & (v >= 0) & (v < H - 1)
        u, v, inten = u[ok], v[ok], inten[ok]
        col = col[ok] if col.ndim == 2 else np.broadcast_to(col, (len(u), 3))
        x0, y0 = np.floor(u).astype(int), np.floor(v).astype(int)
        fx, fy = (u - x0)[:, None], (v - y0)[:, None]
        val = col * inten[:, None]
        for dx, dy, wgt in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            np.add.at(img, (y0 + dy, x0 + dx), val * wgt)

    sodium = np.array(kelvin(2100), np.float32)
    warm = np.array(kelvin(2800), np.float32)
    white = np.array(kelvin(4300), np.float32)
    cool = np.array(kelvin(6500), np.float32)

    def is_sea(x, y):
        # the Gulf to the left: coastline curving away (no lights over water)
        phi = np.arctan2(x, y)
        D = np.hypot(x, y)
        coast = 2600 + 900 * np.sin(phi * 3.1 + 0.6) + 500 * np.sin(phi * 7.3)
        edge = math.radians(-8) + np.radians(14) * (1 - np.exp(-np.clip(D - coast, 0, None) / 3000.0))
        return (phi < edge) & (D > coast)

    # street grid (two orientations): broken runs of lamps, main roads every 5th, fading smoothly with distance
    pts, cols, ints = [], [], []
    for ang, spacing in ((0.32, 95.0), (0.32 + math.pi / 2, 120.0)):
        ca, sa = math.cos(ang), math.sin(ang)
        for k in range(-110, 111):
            off = k * spacing + 17.0
            main = (k % 5 == 0)
            tt = np.arange(-12000, 12000, 9.0 if main else 16.0, dtype=np.float32)
            tt = tt + rng.uniform(-3, 3, tt.shape).astype(np.float32)
            x = off * -sa + tt * ca
            y = off * ca + tt * sa
            D = np.hypot(x, y)
            # thin with distance (no hard edge), plus random dark stretches (parks, plots)
            keep = (y > 150) & (D > 330) & (rng.random(len(x)) < np.exp(-D / 5000.0))
            seg = np.floor((tt + k * 37.0) / 260.0)
            keep &= (np.sin(seg * 12.9898 + k * 78.233) * 43758.5453 % 1.0) > (0.25 if main else 0.45)
            x, y = x[keep], y[keep]
            if len(x) == 0:
                continue
            sea = is_sea(x, y)
            x, y = x[~sea], y[~sea]
            pts.append(np.stack([x, y, np.zeros_like(x) + 9.0], 1))
            c = np.where(rng.random(len(x))[:, None] < (0.7 if main else 0.5), sodium, white)
            cols.append(c)
            ints.append(np.full(len(x), 1.6 if main else 0.8, np.float32) * rng.uniform(0.5, 1.3, len(x)))
    # building windows/lots: random lights clustered in blocks
    nb = 90000
    D = 330 + rng.exponential(3500, nb)
    phi = rng.uniform(PHI0 - 0.1, PHI1 + 0.1, nb)
    x, y = D * np.sin(phi), D * np.cos(phi)
    sea = is_sea(x, y)
    x, y = x[~sea], y[~sea]
    z = rng.uniform(3, 60, len(x))
    pts.append(np.stack([x, y, z], 1))
    pal = np.stack([warm, white, cool, sodium])
    cols.append(pal[rng.choice(4, len(x), p=[0.45, 0.25, 0.15, 0.15])])
    ints.append(rng.uniform(0.4, 2.2, len(x)).astype(np.float32))
    P = np.concatenate(pts)
    C = np.concatenate(cols).astype(np.float32)
    I = np.concatenate(ints)
    u, v, Dd = proj(P[:, 0], P[:, 1], P[:, 2])
    # distant lights: smaller and dimmer per light, but there are many
    I = I * np.clip(1.0 / (1.0 + (Dd / 2500.0) ** 1.2), 0.15, 1.0) * 26.0
    splat(u, v, C, I)

    # coastline lights + their reflections on the water (vertical streaks below them)
    phs = np.linspace(PHI0, math.radians(-8), 900)
    Dc = 2600 + 900 * np.sin(phs * 3.1 + 0.6) + 500 * np.sin(phs * 7.3) - 25
    cx_, cy_ = Dc * np.sin(phs), Dc * np.cos(phs)
    cu, cv, _ = proj(cx_, cy_, np.full_like(cx_, 8.0))
    cc = np.where(rng.random(len(cu))[:, None] < 0.6, sodium, white)
    ci = rng.uniform(4, 10, len(cu)).astype(np.float32) * 26.0 / 2.6
    splat(cu, cv, cc, ci)
    refl = np.zeros_like(img)
    for k in range(1, 24):
        sh = (cv + k * 1.6 + rng.normal(0, 0.6, len(cv)))
        ok = (cu >= 0) & (cu < W - 1) & (sh >= 0) & (sh < H - 1)
        np.add.at(refl, (sh[ok].astype(int), cu[ok].astype(int)), cc[ok] * (ci[ok] * 0.05 * math.exp(-k / 9.0))[:, None])
    img += refl

    # a few towers between us and the horizon (silhouettes with sparse lit floors, crown lighting)
    towers = []
    for i in range(9):
        ph = rng.uniform(math.radians(-5), math.radians(95))
        Dt = rng.uniform(800, 3200)
        ht = rng.uniform(160, 430)
        wt = rng.uniform(45, 85)
        towers.append((Dt, ph, ht, wt, i))
    towers.sort(key=lambda t: -t[0])
    tower_mask = np.zeros((H, W), np.float32)
    tower_fill = []
    for (Dt, ph, ht, wt, i) in towers:
        x, y = Dt * math.sin(ph), Dt * math.cos(ph)
        u0, vtop, _ = proj(np.array([x]), np.array([y]), np.array([ht]))
        _, vbot, _ = proj(np.array([x]), np.array([y]), np.array([0.0]))
        hw = wt / 2 * CYL_R / Dt / ((PHI1 - PHI0) * CYL_R) * W
        a0, a1 = int(u0[0] - hw), int(u0[0] + hw)
        b0, b1 = int(vtop[0]), int(min(vbot[0], H - 1))
        if a1 < 0 or a0 >= W:
            continue
        a0, a1 = max(a0, 0), min(a1, W - 1)
        img[b0:b1, a0:a1] *= 0.15
        tower_mask[b0:b1, a0:a1] = 1
        tower_fill.append((a0, a1, b0, b1))
        # lit floors: rows of window dots
        fh = 3.8 * CYL_R / Dt / (ZTOP - ZBOT) * H
        nfl = int((b1 - b0) / max(fh, 0.6))
        tcol = [warm, white, cool][i % 3]
        for fl in range(nfl):
            if rng.random() < 0.55:
                continue
            yv = b0 + (fl + 0.5) * fh
            xs = np.arange(a0 + 1, a1 - 1, max(1.0, (a1 - a0) / 14.0))
            lit = rng.random(len(xs)) < rng.uniform(0.2, 0.7)
            if lit.any():
                splat(xs[lit].astype(np.float32), np.full(lit.sum(), yv, np.float32), tcol,
                      np.full(lit.sum(), rng.uniform(1.0, 3.0), np.float32))
        # crown: a lit band near the top, brand light colours on two of them
        crown = [np.array(hexl('#22D3EE')[:3], np.float32), np.array(hexl('#3B82F6')[:3], np.float32),
                 warm, white, np.array(hexl('#D946EF')[:3], np.float32) * 0.8 + warm * 0.2][i % 5]
        cu_ = np.arange(a0, a1, 0.7).astype(np.float32)
        splat(cu_, np.full(len(cu_), b0 + 1.5, np.float32), crown, np.full(len(cu_), 3.0, np.float32))
        splat(cu_, np.full(len(cu_), b0 + 4.0, np.float32), crown, np.full(len(cu_), 1.2, np.float32))

    # bokeh pre-blur (Cycles DOF adds its own blur on top; a smooth texture converges at low spp)
    img = disc_blur(img, 7.5)

    # sky, horizon glow and light-pollution haze
    vv = np.arange(H, dtype=np.float32)[:, None]
    zc = ZTOP - vv / H * (ZTOP - ZBOT)            # height on the cylinder
    hz = -0.0 * np.ones_like(zc)
    t_up = np.clip(zc / ZTOP, 0, 1)
    sky = (np.array(hexl('#3A3150')[:3]) * (1 - t_up) ** 2.2 + np.array(hexl('#0E1736')[:3]) * (1 - (1 - t_up) ** 2.2))
    sky = sky * (zc > hz)
    glow = np.exp(-np.abs(zc - hz) / 9.0) * np.array([0.050, 0.030, 0.034], np.float32)
    ground_haze = np.exp(-(np.clip(-zc, 0, None)) / 45.0) * np.array([0.020, 0.014, 0.022], np.float32) * (zc <= hz)
    base = np.broadcast_to((sky * 0.12 + glow + ground_haze).astype(np.float32)[:, None, :], (H, W, 3)).copy()
    glow = glow[:, None, :]
    # high thin clouds lit from below (very subtle)
    cl = rng.normal(0, 1, (H // 32 + 2, W // 32 + 2)).astype(np.float32)
    cl = np.kron(cl, np.ones((32, 32), np.float32))[:H, :W]
    cl = disc_blur(cl[..., None], 90)[..., 0]
    cl = np.clip(cl * 4 + 0.3, 0, 1) * 0.5 * (zc[:, 0:1] > 6) * np.clip(1 - zc[:, 0:1] / 110, 0, 1)
    base += cl[..., None] * np.array([0.012, 0.008, 0.012], np.float32)
    # sea: very dark, a touch of sky reflection
    img += base
    # aerial haze toward the horizon (lights near the horizon fade into the glow)
    fade = np.clip(1.0 - np.exp(-np.clip(-zc, 0, None) / 6.0), 0.35, 1.0)
    fz = np.where(zc < 0, fade, 1.0)[:, :, None]
    img = img * fz + glow * (1 - fz) * 1.5
    # tower silhouettes keep their darker body against the glow
    tm = disc_blur(tower_mask[..., None], 7.5)[..., 0]
    img = img * (1 - 0.55 * tm[..., None]) + 0.0
    return img.astype(np.float32)


# ----------------------------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------------------------
def walnut_mat(name, wear_img=None, coat=True, tint=1.0):
    m, nt, out = new_mat(name)
    oc = obj_coords(nt)
    w = nt.nodes.new('ShaderNodeTexWave')
    w.wave_type = 'BANDS'
    w.bands_direction = 'Y'
    w.inputs['Scale'].default_value = 1.4
    w.inputs['Distortion'].default_value = 12.0
    w.inputs['Detail'].default_value = 3.0
    w.inputs['Detail Roughness'].default_value = 0.6
    link(nt, MIXVEC(nt, oc, (7.0, 0.35, 7.0)), w.inputs['Vector'])
    pores = NOISE(nt, MIXVEC(nt, oc, (90.0, 4.0, 90.0)), 6.0, 2)[0]
    n2 = NOISE(nt, oc, 3.5, 3)[0]
    fac = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', w.outputs['Fac'], 0.7), MATH(nt, 'MULTIPLY', n2, 0.3))
    col = RAMP(nt, fac, [(0.10, hexl('#24160F')), (0.45, hexl('#3B2619')), (0.75, hexl('#523624')),
                         (0.95, hexl('#6A4830'))])
    col = MIXC(nt, MATH(nt, 'MULTIPLY', pores, 0.25), col, hexl('#1A0F09'))
    if tint != 1.0:
        col = MIXC(nt, 1.0, col, (tint, tint, tint, 1.0), 'MULTIPLY')
    coat_r = 0.10
    rough = MATH(nt, 'ADD', 0.38, MATH(nt, 'MULTIPLY', n2, 0.15))
    nrm = BUMP(nt, MATH(nt, 'ADD', w.outputs['Fac'], MATH(nt, 'MULTIPLY', pores, 0.6)), 0.03, 0.01)
    kw = {'Base Color': col, 'Roughness': rough, 'Normal': nrm}
    if coat:
        kw.update({'Coat Weight': 0.9, 'Coat Roughness': coat_r, 'Coat IOR': 1.5})
    b = principled(nt, **kw)
    if wear_img is not None:
        gen = nt.nodes.new('ShaderNodeTexCoord').outputs['Generated']
        t = img_node(nt, wear_img, gen)
        ch = SEP(nt, t.outputs['Color'])
        smudge, ring, scratch = ch[0], ch[1], ch[2]
        cr = MATH(nt, 'ADD', coat_r, MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', smudge, 0.28),
                                          MATH(nt, 'MULTIPLY', scratch, 0.35)))
        cr = MATH(nt, 'ADD', cr, MATH(nt, 'MULTIPLY', NOISE(nt, oc, 1.2, 2)[0], 0.06))
        link(nt, cr, b.inputs['Coat Roughness'])
        cn = BUMP(nt, MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', scratch, -1.0), MATH(nt, 'MULTIPLY', ring, -0.6)), 0.08, 0.002)
        link(nt, cn, b.inputs['Coat Normal'])
        col2 = MIXC(nt, MATH(nt, 'MULTIPLY', ring, 0.35), col, hexl('#5C4634'))
        link(nt, col2, b.inputs['Base Color'])
    link(nt, b.outputs[0], out.inputs[0])
    return m


def leather_mat(name, col, rough=0.45):
    m, nt, out = new_mat(name)
    oc = obj_coords(nt)
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 260.0
    link(nt, oc, vor.inputs['Vector'])
    big = NOISE(nt, oc, 6.0, 3)[0]
    h = MATH(nt, 'ADD', MATH(nt, 'POWER', vor.outputs['Distance'], 0.5), MATH(nt, 'MULTIPLY', big, 0.4))
    wear = MATH(nt, 'GREATER_THAN', NOISE(nt, oc, 4.0, 4)[0], 0.62)
    base = MIXC(nt, MATH(nt, 'MULTIPLY', wear, 0.4), col, MIXC(nt, 1.0, col, (1.5, 1.4, 1.3, 1), 'MULTIPLY'))
    b = principled(nt, **{'Base Color': base, 'Roughness': MATH(nt, 'ADD', rough, MATH(nt, 'MULTIPLY', wear, -0.12)),
                          'Normal': BUMP(nt, h, 0.25, 0.002), 'Sheen Weight': 0.15, 'Coat Weight': 0.15,
                          'Coat Roughness': 0.3})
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


def brass_mat(name, polish=0.22, patina=0.35):
    m, nt, out = new_mat(name)
    oc = obj_coords(nt)
    n1 = NOISE(nt, oc, 18.0, 4, 0.6)[0]
    hammer = nt.nodes.new('ShaderNodeTexVoronoi')
    hammer.inputs['Scale'].default_value = 140.0
    link(nt, oc, hammer.inputs['Vector'])
    pat = MATH(nt, 'MULTIPLY', MATH(nt, 'GREATER_THAN', n1, 0.56), patina)
    col = MIXC(nt, pat, hexl('#C99A4E'), hexl('#5E4A2C'))
    rough = MATH(nt, 'ADD', polish, MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', pat, 0.4), MATH(nt, 'MULTIPLY', n1, 0.08)))
    b = principled(nt, **{'Base Color': col, 'Metallic': 1.0, 'Roughness': rough,
                          'Normal': BUMP(nt, hammer.outputs['Distance'], 0.12, 0.002)})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def paper_mat(name, img):
    m, nt, out = new_mat(name)
    uv = nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
    t = img_node(nt, img, uv)
    oc = obj_coords(nt)
    fib = NOISE(nt, MIXVEC(nt, oc, (1.0, 1.0, 1.0)), 900, 2)[0]
    b = principled(nt, **{'Base Color': t.outputs['Color'], 'Roughness': 0.72, 'Specular IOR Level': 0.35,
                          'Subsurface Weight': 0.0, 'Normal': BUMP(nt, fib, 0.06, 0.001)})
    # thin paper: a little light comes through (cheap translucency)
    tl = nt.nodes.new('ShaderNodeBsdfTranslucent')
    link(nt, t.outputs['Color'], tl.inputs['Color'])
    mx = nt.nodes.new('ShaderNodeMixShader')
    mx.inputs[0].default_value = 0.12
    link(nt, b.outputs[0], mx.inputs[1])
    link(nt, tl.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs[0])
    return m


def paper_edge_mat():
    m, nt, out = new_mat('paper_edge')
    oc = obj_coords(nt)
    sx = SEP(nt, oc)
    lines = MATH(nt, 'SINE', MATH(nt, 'MULTIPLY', sx[2], 2 * math.pi / 0.0001))
    n = NOISE(nt, MIXVEC(nt, oc, (3.0, 3.0, 500.0)), 4.0, 2)[0]
    v = MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', lines, 0.15), MATH(nt, 'MULTIPLY', n, 0.5))
    col = RAMP(nt, v, [(0.0, hexl('#CFCBC0')), (0.6, hexl('#E9E5DA'))])
    b = principled(nt, **{'Base Color': col, 'Roughness': 0.85, 'Normal': BUMP(nt, v, 0.3, 0.0005)})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def screen_mat(name, img, strength):
    m, nt, out = new_mat(name)
    uv = nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
    tex = img_node(nt, img, uv)
    b = principled(nt, **{'Base Color': (0.004, 0.004, 0.005, 1), 'Roughness': 0.12, 'Specular IOR Level': 0.4,
                          'Emission Strength': strength})
    link(nt, tex.outputs['Color'], b.inputs['Emission Color'])
    link(nt, b.outputs[0], out.inputs[0])
    return no_light(m)


def emit_mat(name, colour, strength, base=(0.8, 0.8, 0.8, 1), sample=False):
    m, nt, out = new_mat(name)
    b = principled(nt, **{'Base Color': base, 'Roughness': 0.5, 'Emission Color': tuple(colour[:3]) + (1.0,),
                          'Emission Strength': strength})
    link(nt, b.outputs[0], out.inputs[0])
    return m if sample else no_light(m)


def glazing_mat():
    m, nt, out = new_mat('glazing')
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.12
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs['Color'].default_value = (0.78, 0.84, 0.86, 1)
    gl = nt.nodes.new('ShaderNodeBsdfGlossy')
    oc = obj_coords(nt)
    smear = NOISE(nt, oc, 3.0, 3)[0]
    link(nt, MATH(nt, 'ADD', 0.01, MATH(nt, 'MULTIPLY', MATH(nt, 'GREATER_THAN', smear, 0.6), 0.05)),
         gl.inputs['Roughness'])
    gl.inputs['Color'].default_value = (1, 1, 1, 1)
    fac = MATH(nt, 'ADD', 0.07, MATH(nt, 'MULTIPLY', lw.outputs['Fresnel'], 0.55), clamp=True)
    mx = nt.nodes.new('ShaderNodeMixShader')
    link(nt, fac, mx.inputs[0])
    link(nt, tr.outputs[0], mx.inputs[1])
    link(nt, gl.outputs[0], mx.inputs[2])
    link(nt, mx.outputs[0], out.inputs[0])
    return m


def lens_glass_mat():
    m, nt, out = new_mat('lens_glass')
    b = principled(nt, **{'Base Color': (0.95, 0.97, 0.96, 1), 'Roughness': 0.02, 'Transmission Weight': 1.0,
                          'IOR': 1.5, 'Coat Weight': 0.0, 'Thin Film Thickness': 280.0, 'Thin Film IOR': 1.38})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def tortoise_mat():
    m, nt, out = new_mat('tortoise')
    oc = obj_coords(nt)
    n1 = NOISE(nt, MIXVEC(nt, oc, (1.0, 1.0, 2.5)), 120.0, 3, 0.65, 1.5)[0]
    col = RAMP(nt, n1, [(0.38, hexl('#120804')), (0.55, hexl('#3A1C08')), (0.68, hexl('#7A4416'))])
    b = principled(nt, **{'Base Color': col, 'Roughness': 0.12, 'Coat Weight': 0.6, 'Coat Roughness': 0.05,
                          'Subsurface Weight': 0.1, 'Subsurface Radius': (0.6, 0.3, 0.1)})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def finjan_mat():
    """White porcelain with a thin gilt rim band and a muted blue pattern band (from object Z)."""
    m, nt, out = new_mat('finjan')
    oc = obj_coords(nt)
    sx = SEP(nt, oc)
    z = sx[2]
    rim = MATH(nt, 'MULTIPLY', MATH(nt, 'GREATER_THAN', z, 0.0405), MATH(nt, 'LESS_THAN', z, 0.0445))
    ang = nt.nodes.new('ShaderNodeVectorMath')
    band = MATH(nt, 'MULTIPLY', MATH(nt, 'GREATER_THAN', z, 0.028), MATH(nt, 'LESS_THAN', z, 0.035))
    at = MATH(nt, 'ARCTAN2', sx[1], sx[0])
    pat = MATH(nt, 'GREATER_THAN', MATH(nt, 'SINE', MATH(nt, 'MULTIPLY', at, 12.0)), 0.2)
    band = MATH(nt, 'MULTIPLY', band, pat)
    col = MIXC(nt, band, hexl('#F1EEE8'), hexl('#3E5C8C'))
    col = MIXC(nt, rim, col, hexl('#C9A24E'))
    b = principled(nt, **{'Base Color': col, 'Roughness': MATH(nt, 'ADD', 0.08, MATH(nt, 'MULTIPLY', rim, 0.1)),
                          'Metallic': rim, 'Coat Weight': 0.5, 'Coat Roughness': 0.04})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def carpet_mat():
    m, nt, out = new_mat('carpet')
    oc = obj_coords(nt)
    n = NOISE(nt, oc, 300, 2)[0]
    big = NOISE(nt, oc, 1.5, 3)[0]
    col = RAMP(nt, MATH(nt, 'ADD', MATH(nt, 'MULTIPLY', n, 0.5), MATH(nt, 'MULTIPLY', big, 0.5)),
               [(0.3, hexl('#18171C')), (0.7, hexl('#2A2830'))])
    b = principled(nt, **{'Base Color': col, 'Roughness': 0.95, 'Normal': BUMP(nt, n, 0.6, 0.003)})
    link(nt, b.outputs[0], out.inputs[0])
    return m


def build_materials():
    M = {}
    M['wear'] = float_image('table_wear', table_wear(), 'Non-Color')
    M['walnut_top'] = walnut_mat('walnut_top', M['wear'])
    M['walnut'] = walnut_mat('walnut', None)
    M['slat'] = walnut_mat('slat', None, coat=False, tint=0.8)
    M['carpet'] = carpet_mat()
    M['ceiling'] = simple_mat('ceiling', hexl('#2A2A2E'), 0.85)
    M['plaster'] = simple_mat('plaster', hexl('#3A3734'), 0.8)
    M['bronze'] = simple_mat('bronze', hexl('#2B2621'), 0.35, 0.9)
    M['glass'] = glazing_mat()
    M['leather'] = leather_mat('leather', hexl('#1B1512'))
    M['alu'] = simple_mat('alu', hexl('#B9BCC0'), 0.3, 1.0, **{'Anisotropic': 0.5})
    M['alu_dark'] = simple_mat('alu_dark', hexl('#3A3C40'), 0.32, 1.0)
    M['black_glass'] = simple_mat('black_glass', hexl('#060607'), 0.06, 0.0, **{'Coat Weight': 1.0, 'Coat Roughness': 0.03})
    M['black_matte'] = simple_mat('black_matte', hexl('#0E0E10'), 0.55)
    M['steel'] = simple_mat('steel', hexl('#C4C6C9'), 0.18, 1.0)
    M['binder'] = simple_mat('binder', hexl('#0B0B0C'), 0.28, 0.6)
    M['resin'] = simple_mat('pen_resin', hexl('#08080A'), 0.08, 0.0, **{'Coat Weight': 1.0, 'Coat Roughness': 0.02})
    M['gold'] = simple_mat('gold', hexl('#D9B13B'), 0.16, 1.0)
    M['brass'] = brass_mat('brass')
    M['brass_tray'] = brass_mat('brass_tray', 0.18, 0.2)
    M['finjan'] = finjan_mat()
    M['gahwa'] = simple_mat('gahwa', hexl('#7A4E22'), 0.04, 0.0, **{'Coat Weight': 1.0, 'Coat Roughness': 0.0})
    M['tortoise'] = tortoise_mat()
    M['lens'] = lens_glass_mat()
    M['paper_edge'] = paper_edge_mat()
    M['tab_amber'] = simple_mat('tab_amber', hexl('#E2A33C'), 0.35, **{'Subsurface Weight': 0.3})
    M['tab_azure'] = simple_mat('tab_azure', hexl('#4F7FD0'), 0.35, **{'Subsurface Weight': 0.3})
    M['tab_magenta'] = simple_mat('tab_magenta', hexl('#B65CC4'), 0.35, **{'Subsurface Weight': 0.3})
    M['tab_gold'] = simple_mat('tab_gold', hexl('#D9B13B'), 0.25, 0.6)
    M['kandura'] = fabric_mat('kandura', hexl('#E9E7E2'), 0.8, 12, sheen=0.5, wrinkle=0.25)
    M['ghutra'] = fabric_mat('ghutra', hexl('#EFEDE8'), 0.8, 18, sheen=0.5, wrinkle=0.35)
    M['agal'] = simple_mat('agal', hexl('#0A0A0A'), 0.6)
    M['suit'] = fabric_mat('suit', hexl('#1C1F27'), 0.7, 30, sheen=0.3, wrinkle=0.25)
    M['hair'] = simple_mat('hair', hexl('#120D0A'), 0.42, **{'Anisotropic': 0.5})
    M['skin'] = simple_mat('skin', hexl('#8C5E44'), 0.45, **{'Subsurface Weight': 0.25,
                                                             'Subsurface Radius': (0.8, 0.35, 0.2)})
    M['down_disc'] = emit_mat('down_disc', kelvin(3000), 20.0, hexl('#F0ECE6'))
    M['cove'] = emit_mat('cove', hexl('#7C5CF0'), 6.0, hexl('#202020'))
    M['led_cyan'] = emit_mat('led_cyan', hexl('#22D3EE'), 9.0, hexl('#101010'))
    return M


# ----------------------------------------------------------------------------------------------
# props
# ----------------------------------------------------------------------------------------------
def curled_sheet(name, mat, parent, w=0.210, h=0.297, lift=0.016, corner=(1, -1), z0=0.0, seed=0, wav=0.0008):
    """A sheet with UVs and a soft lifted corner."""
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    nx, ny = 22, 30
    vs = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            x, y = (u - 0.5) * w, (v - 0.5) * h
            cu = u if corner[0] > 0 else 1 - u
            cv = v if corner[1] > 0 else 1 - v
            t = max(0.0, (cu + cv - 1.35) / 0.65)
            z = z0 + lift * t * t + wav * math.sin(u * 5.0 + seed) * math.sin(v * 3.0 + 1.3 * seed)
            row.append(bm.verts.new((x, y, z)))
        vs.append(row)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            for lp, (ii, jj) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uvl].uv = (ii / nx, jj / ny)
    ob = obj_from_bm(name, bm, mat, parent, smooth=True)
    s = ob.modifiers.new('solid', 'SOLIDIFY')
    s.thickness = 0.0002
    s.offset = -1
    return ob


def build_contract(M, loc, rz):
    """Stack of ~140 sheets with index tabs, a black binder clip, a loose top sheet with a lifted corner."""
    root = empty('contract', loc=loc, rot=(0, 0, rz))
    W_, H_ = 0.210, 0.297
    th = 0.013
    pg = [float_image('page%d' % i, page_image(100 + i, top=(i == 0))) for i in range(3)]
    pm = [paper_mat('page%d' % i, pg[i]) for i in range(3)]
    # stack body: slightly irregular sheet edges (a few layers with small offsets)
    for k in range(5):
        dz = th * k / 5
        ox, oy = 0.0009 * math.sin(k * 2.3), 0.0007 * math.cos(k * 1.7)
        box('stack%d' % k, (W_, H_, th / 5 - 0.0001), (ox, oy, dz + th / 10), [M['paper_edge']], root, 0.0004, seg=1)
    # second page visible under the curl
    curled_sheet('sheet2', pm[1], root, lift=0.004, z0=th + 0.0003, seed=2, wav=0.0005)
    top = curled_sheet('sheet1', pm[0], root, lift=0.017, z0=th + 0.0008, seed=1)
    top.location = (0.002, -0.004, 0)
    top.rotation_euler = (0, 0, math.radians(-1.2))
    # index tabs on the right edge between pages, and one gold tab on the far edge (the clause that matters)
    tabs = [(-0.095, 0.003, 'tab_amber'), (-0.035, 0.006, 'tab_azure'), (0.030, 0.0085, 'tab_magenta'),
            (0.085, 0.011, 'tab_amber')]
    for (y, z, mname) in tabs:
        box('tab', (0.030, 0.042, 0.0003), (W_ / 2 + 0.002, y, z), M[mname], root, 0.0008, seg=1,
            rot=(0, math.radians(-1.5), 0))
    box('tab_gold', (0.040, 0.026, 0.0003), (0.045, H_ / 2 + 0.006, th - 0.0012), M['tab_gold'], root, 0.0008, seg=1)
    # binder clip (top-left), handles folded flat over the page
    clip = empty('clip', loc=(-0.055, H_ / 2 - 0.008, th / 2), parent=root)
    bm = bmesh.new()
    prof = [(-0.0105, 0.0095), (0.0, 0.0115), (0.0105, 0.0095), (0.012, -0.0005),
            (0.0105, -0.0105), (0.0, -0.0118), (-0.0105, -0.0105), (-0.012, -0.0005)]
    # triangular-ish section in the YZ plane, extruded along X (31 mm wide)
    vs0 = [bm.verts.new((-0.0155, y, z)) for (y, z) in prof]
    vs1 = [bm.verts.new((0.0155, y, z)) for (y, z) in prof]
    n = len(prof)
    for i in range(n):
        bm.faces.new((vs0[i], vs0[(i + 1) % n], vs1[(i + 1) % n], vs1[i]))
    bm.faces.new(vs0[::-1])
    bm.faces.new(vs1)
    cob = obj_from_bm('clip_body', bm, M['binder'], clip)
    bevel(cob, 0.0012, 2)
    cob.scale = (1.0, 0.9, 0.62)
    for sx in (-1, 1):
        pts = [(sx * 0.012, 0.004, 0.009), (sx * 0.013, -0.012, 0.010), (sx * 0.010, -0.030, th / 2 + 0.0015),
               (sx * 0.004, -0.034, th / 2 + 0.0015)]
        curve_obj('clip_wire', pts, 0.0007, M['steel'], clip, res=10)
    return root, top


def build_pen(M, parent, loc, rz):
    pen = empty('pen', loc=loc, rot=(0, math.radians(90), rz), parent=parent)
    r = 0.0068
    # body (barrel) and cap along local Z
    lathe('pen_barrel', [(0.0, -0.072), (0.0035, -0.071), (0.0058, -0.064), (r, -0.050), (r, 0.0),
                         (0.0066, 0.001), (0.0, 0.001)], M['resin'], pen, seg=40)
    lathe('pen_cap', [(0.0, 0.069), (0.0040, 0.068), (0.0064, 0.062), (0.0071, 0.050), (0.0072, 0.002),
                      (0.0, 0.002)], M['resin'], pen, seg=40)
    lathe('pen_band', [(0.0074, 0.0), (0.0076, 0.0015), (0.0076, 0.0055), (0.0074, 0.007)], M['gold'], pen, seg=40)
    lathe('pen_band2', [(0.0059, -0.0645), (0.0061, -0.064), (0.0061, -0.0625), (0.0059, -0.062)], M['gold'], pen,
          seg=32)
    # clip on the cap (gold), pointing toward the cap end
    clip = box('pen_clip', (0.0026, 0.0012, 0.046), (0.0, 0.0, 0.0), M['gold'], pen, 0.0005, seg=2)
    clip.location = (0.0, -(0.0072 + 0.0012), 0.040)
    box('pen_clip_root', (0.0034, 0.0030, 0.006), (0.0, -0.0072, 0.063), M['gold'], pen, 0.0008, seg=2)
    return pen


def rounded_rect_pts(a, b, n=4.0, k=40):
    pts = []
    for i in range(k):
        t = 2 * math.pi * i / k
        c, s = math.cos(t), math.sin(t)
        x = a * math.copysign(abs(c) ** (2 / n), c)
        y = b * math.copysign(abs(s) ** (2 / n), s)
        y *= 1.0 - 0.10 * (y < 0) * abs(x / a)       # slightly narrower at the bottom outer corner
        pts.append((x, y))
    return pts


def build_glasses(M, parent, loc, rz):
    """Folded reading glasses resting on their rims and folded temples."""
    g = empty('glasses', loc=loc, rot=(math.radians(-72), 0, rz), parent=parent)
    rim = rounded_rect_pts(0.025, 0.0175, 3.2, 44)
    for sx in (-1, 1):
        cx = sx * 0.0335
        pts = [(cx + sx * x, 0.0, y) for (x, y) in rim]
        curve_obj('rim', pts, 0.0021, M['tortoise'], g, closed=True, kind='NURBS', res=4, bres=2)
        bm = bmesh.new()
        lv = [bm.verts.new((cx + sx * x * 0.96, 0.0, y * 0.95)) for (x, y) in rim]
        bm.faces.new(lv)
        lo = obj_from_bm('lens', bm, M['lens'], g, smooth=True)
        s = lo.modifiers.new('solid', 'SOLIDIFY')
        s.thickness = 0.0016
        s.offset = 0
        # hinge block
        box('hinge', (0.004, 0.007, 0.006), (sx * 0.060, 0.003, 0.010), M['tortoise'], g, 0.0012, seg=2)
    curve_obj('bridge', [(-0.0095, 0.0, 0.006), (0.0, -0.002, 0.010), (0.0095, 0.0, 0.006)], 0.0019,
              M['tortoise'], g, res=8, bres=2)
    # folded temples behind the lenses (thin acetate arms crossing)
    for sx, dy, dz in ((1, 0.009, 0.004), (-1, 0.014, 0.008)):
        pts = [(sx * 0.061, 0.004, 0.010), (sx * 0.058, dy, 0.010 - dz * 0.3), (sx * 0.02, dy + 0.001, 0.006 - dz),
               (-sx * 0.035, dy + 0.002, 0.003 - dz), (-sx * 0.050, dy + 0.001, -0.004 - dz)]
        ob = curve_obj('temple', pts, 0.0014, M['tortoise'], g, res=10, bres=2)
        ob.data.bevel_mode = 'ROUND'
    return g


def build_finjan(M, parent, loc, fill=0.55):
    c = lathe('finjan', [(0.0, 0.0), (0.0175, 0.0), (0.019, 0.002), (0.0195, 0.006), (0.024, 0.020),
                         (0.0285, 0.040), (0.0298, 0.0445), (0.0290, 0.0450), (0.0280, 0.0440),
                         (0.0270, 0.040), (0.0228, 0.021), (0.0180, 0.008), (0.0, 0.0065)],
              M['finjan'], parent, loc=loc, seg=56)
    zf = 0.0065 + fill * 0.034
    rf = 0.0180 + (zf - 0.008) / (0.021 - 0.008) * (0.0228 - 0.018) if zf < 0.021 else \
        0.0228 + (zf - 0.021) / (0.040 - 0.021) * (0.027 - 0.0228)
    cyl('gahwa', rf - 0.0003, 0.0006, (0, 0, zf), M['gahwa'], c, seg=40)
    return c


def build_dallah(M, parent, loc, rz):
    d = empty('dallah', loc=loc, rot=(0, 0, rz), parent=parent)
    prof = [(0.0, 0.0), (0.060, 0.0), (0.064, 0.004), (0.062, 0.010), (0.052, 0.018), (0.050, 0.024),
            (0.062, 0.036), (0.073, 0.058), (0.076, 0.078), (0.072, 0.098), (0.060, 0.120), (0.046, 0.142),
            (0.036, 0.160), (0.033, 0.174), (0.036, 0.186), (0.046, 0.196), (0.049, 0.200), (0.046, 0.202),
            (0.042, 0.212), (0.034, 0.228), (0.022, 0.246), (0.013, 0.258), (0.009, 0.262), (0.012, 0.268),
            (0.012, 0.274), (0.006, 0.282), (0.009, 0.290), (0.006, 0.298), (0.0, 0.302)]
    lathe('dallah_body', prof, M['brass'], d, seg=72)
    # ring details
    lathe('dallah_ring', [(0.0745, 0.075), (0.0775, 0.078), (0.0745, 0.081)], M['brass'], d, seg=72)
    # crescent spout rising from the lower body to above the rim
    sp = [(0.062, 0.0, 0.060), (0.095, 0.0, 0.090), (0.125, 0.0, 0.150), (0.150, 0.0, 0.200), (0.185, 0.0, 0.222)]
    ob = curve_obj('dallah_spout', sp, 0.012, M['brass'], d, radii=[1.0, 0.85, 0.7, 0.55, 0.42], res=16, bres=4)
    ob.data.use_fill_caps = True
    # handle
    hp = [(-0.040, 0.0, 0.190), (-0.085, 0.0, 0.205), (-0.115, 0.0, 0.165), (-0.105, 0.0, 0.100),
          (-0.070, 0.0, 0.060)]
    h = curve_obj('dallah_handle', hp, 0.0055, M['brass'], d, res=14, bres=3)
    h.scale = (1, 1.9, 1)
    return d


def build_laptop(M, parent, loc, rz, ui_mat):
    lp = empty('laptop', loc=loc, rot=(0, 0, rz), parent=parent)
    box('lap_base', (0.304, 0.212, 0.0105), (0, 0, 0.0053), M['alu'], lp, 0.0035, seg=3)
    box('lap_deck', (0.27, 0.11, 0.0006), (0, 0.025, 0.0107), M['black_matte'], lp, 0)
    box('lap_pad', (0.12, 0.072, 0.0004), (0, -0.062, 0.0106), M['alu_dark'], lp, 0.001)
    hinge = empty('lap_hinge', loc=(0, 0.104, 0.010), rot=(math.radians(-14), 0, 0), parent=lp)
    box('lap_lid', (0.304, 0.0055, 0.208), (0, 0.003, 0.104), M['alu'], hinge, 0.003, seg=3)
    box('lap_bezel', (0.300, 0.0006, 0.204), (0, -0.0001, 0.104), M['black_glass'], hinge, 0)
    plane('lap_screen', 0.284, 0.178, ui_mat, hinge, loc=(0, -0.0008, 0.106), rot=(math.radians(90), 0, 0))
    # screen spill on the table / contract side
    L = bpy.data.lights.new('lap_spill', 'AREA')
    L.shape = 'RECTANGLE'
    L.size, L.size_y = 0.28, 0.17
    L.energy = 4.0
    L.color = (0.45, 0.72, 1.0)
    lo = link_obj(bpy.data.objects.new('lap_spill', L))
    lo.parent = hinge
    lo.location = (0, -0.01, 0.106)
    lo.rotation_euler = (math.radians(90), 0, 0)     # emits toward -Y (in front of the screen)
    return lp


def build_device(M, parent, loc, rz):
    dv = empty('device', loc=loc, rot=(0, 0, rz), parent=parent)
    box('dev_body', (0.105, 0.105, 0.026), (0, 0, 0.013), M['black_matte'], dv, 0.010, seg=5)
    box('dev_top', (0.092, 0.092, 0.0008), (0, 0, 0.0262), M['black_glass'], dv, 0.0, seg=1)
    bm = bmesh.new()
    bm_torus(bm, (0, 0, 0.0268), 0.030, 0.0009, n1=64, n2=6)
    obj_from_bm('dev_ring', bm, M['led_cyan'], dv, smooth=True)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl('dev_foot', 0.006, 0.002, (sx * 0.035, sy * 0.035, -0.0005), M['black_matte'], dv, seg=12)
    return dv


def build_exec_chair(M, parent, name, recline=-8.0):
    seat = box(name + '_seat', (0.52, 0.50, 0.10), (0, 0.02, 0.48), M['leather'], parent, 0.035, seg=4)
    back = box(name + '_back', (0.50, 0.09, 0.68), (0, -0.25, 0.90), M['leather'], parent, 0.04, seg=4,
               rot=(math.radians(recline), 0, 0))
    box(name + '_backshell', (0.47, 0.03, 0.62), (0, -0.30, 0.89), M['alu_dark'], parent, 0.012, seg=2,
        rot=(math.radians(recline), 0, 0))
    for sx in (-1, 1):
        box(name + '_armpost', (0.03, 0.05, 0.20), (sx * 0.28, 0.0, 0.58), M['alu'], parent, 0.008, seg=2)
        box(name + '_armpad', (0.07, 0.30, 0.035), (sx * 0.28, 0.02, 0.69), M['leather'], parent, 0.014, seg=3)
    cyl(name + '_gas', 0.028, 0.32, (0, 0, 0.27), M['alu'], parent, seg=24)
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        box(name + '_leg', (0.34, 0.045, 0.03), (0.17 * math.cos(a), 0.17 * math.sin(a), 0.08), M['alu'], parent,
            0.010, seg=2, rot=(0, math.radians(-5), a))
        cyl(name + '_caster', 0.024, 0.022, (0.32 * math.cos(a), 0.32 * math.sin(a), 0.025), M['black_matte'],
            parent, seg=16, rot=(math.radians(90), 0, a))
    return seat


def build_person(M, name, loc, rot_deg, style):
    """Seated figure seen from behind (faces +y in local space). Soft forms; no face modelled."""
    root = empty(name, loc=loc, rot=(0, 0, math.radians(rot_deg)))
    build_exec_chair(M, root, name + '_chair')
    body = empty(name + '_body', loc=(0, 0, 0.50), parent=root)
    o = Vector((0, 0, -0.45))

    def P(x, y, z):
        return tuple(Vector((x, y, z)) + o)

    cloth = bmesh.new()
    bm_ellip(cloth, P(0, 0.0, 0.57), (0.18, 0.16, 0.11))
    for sx in (-1, 1):
        bm_capsule(cloth, P(0.1 * sx, 0.02, 0.56), P(0.11 * sx, 0.42, 0.55), 0.08, 0.065)
        bm_capsule(cloth, P(0.11 * sx, 0.42, 0.53), P(0.12 * sx, 0.46, 0.08), 0.055, 0.045)
        bm_ellip(cloth, P(0.165 * sx, 0.045, 1.075), (0.075, 0.07, 0.058))
        bm_capsule(cloth, P(0.20 * sx, 0.05, 1.05), P(0.22 * sx, 0.22, 0.86), 0.05, 0.043)
        bm_capsule(cloth, P(0.22 * sx, 0.22, 0.86), P(0.13 * sx, 0.47, 0.83), 0.041, 0.034)
    bm_ellip(cloth, P(0, 0.02, 0.75), (0.16, 0.11, 0.16))
    bm_ellip(cloth, P(0, 0.035, 0.95), (0.18, 0.115, 0.16))
    if style == 'kandura':
        bm_capsule(cloth, P(0, 0.0, 0.50), P(0, 0.3, 0.12), 0.2, 0.2)
        head = bmesh.new()
        bm_ellip(head, P(0, 0.075, 1.345), (0.088, 0.1, 0.112))
        for i in range(9):
            t = i / 8.0
            bm_ellip(head, P(0, 0.02 - 0.085 * t, 1.37 - 0.36 * t), (0.085 + 0.105 * t, 0.022, 0.05),
                     Euler((math.radians(-12), 0, 0)).to_matrix())
        # side drapes of the ghutra down over the shoulders (hide the face from any rear 3/4 view)
        for sx in (-1, 1):
            for i in range(7):
                t = i / 6.0
                bm_ellip(head, P(sx * (0.075 + 0.05 * t), 0.08 - 0.03 * t, 1.33 - 0.25 * t),
                         (0.024, 0.06 + 0.02 * t, 0.06))
        agal = bmesh.new()
        bm_torus(agal, P(0, 0.07, 1.41), 0.088, 0.011, rot=Euler((math.radians(-12), 0, 0)).to_matrix())
        bm_torus(agal, P(0, 0.07, 1.385), 0.092, 0.011, rot=Euler((math.radians(-12), 0, 0)).to_matrix())
        obj_from_bm(name + '_agal', agal, M['agal'], body, smooth=True)
        remeshed(name + '_cloth', cloth, M['kandura'], body)
        remeshed(name + '_ghutra', head, M['ghutra'], body, voxel=0.009, smooth_iter=8)
    else:
        hair = bmesh.new()
        skin = bmesh.new()
        bm_ellip(hair, P(0, 0.07, 1.352), (0.084, 0.098, 0.1))
        bm_ellip(skin, P(0, 0.085, 1.325), (0.077, 0.092, 0.103))
        bm_capsule(skin, P(0, 0.06, 1.12), P(0, 0.075, 1.26), 0.052, 0.05)
        for sx in (-1, 1):
            bm_ellip(skin, P(0.079 * sx, 0.09, 1.325), (0.014, 0.026, 0.032))
        bm_ellip(cloth, P(0, 0.05, 1.13), (0.085, 0.075, 0.045))   # collar
        remeshed(name + '_suit', cloth, M['suit'], body)
        remeshed(name + '_hair', hair, M['hair'], body, voxel=0.008, smooth_iter=8)
        remeshed(name + '_skin', skin, M['skin'], body, voxel=0.008, smooth_iter=6)
    return root, body


# ----------------------------------------------------------------------------------------------
# room, city, lights
# ----------------------------------------------------------------------------------------------
def build_city_backdrop():
    img = float_image('city', city_image())
    m, nt, out = new_mat('city')
    no_light(m)
    uv = nt.nodes.new('ShaderNodeTexCoord').outputs['UV']
    t = img_node(nt, img, uv, interp='Cubic')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Strength'].default_value = 1.0
    link(nt, t.outputs['Color'], em.inputs['Color'])
    link(nt, em.outputs[0], out.inputs[0])
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    n = 96
    cols = []
    for i in range(n + 1):
        ph = PHI0 + (PHI1 - PHI0) * i / n
        x, y = CYL_R * math.sin(ph), CYL_R * math.cos(ph)
        cols.append((bm.verts.new((x, y, ZBOT)), bm.verts.new((x, y, ZTOP))))
    for i in range(n):
        f = bm.faces.new((cols[i][0], cols[i + 1][0], cols[i + 1][1], cols[i][1]))
        for lp, uvv in zip(f.loops, ((i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1))):
            lp[uvl].uv = uvv
    ob = obj_from_bm('city', bm, m)
    ob.visible_shadow = False
    return ob


def build_room(M):
    plane('floor', 12, 12, M['carpet'], loc=(0, 1.0, 0))
    plane('ceiling', 12, 12, M['ceiling'], loc=(0, 1.0, CEIL), rot=(math.radians(180), 0, 0))
    # far glazing + right glazing with bronze mullions
    plane('glass_far', 12, CEIL, M['glass'], loc=(0, GLASS_Y, CEIL / 2), rot=(math.radians(90), 0, 0))
    plane('glass_right', 8, CEIL, M['glass'], loc=(GLASS_X, 0.0, CEIL / 2), rot=(math.radians(90), 0, math.radians(90)))
    x = -1.9
    while x < GLASS_X:
        box('mullion', (0.055, 0.16, CEIL), (x, GLASS_Y + 0.03, CEIL / 2), M['bronze'], None, 0.004)
        x += 1.5
    y = -3.0
    while y < GLASS_Y:
        box('mullion_r', (0.16, 0.055, CEIL), (GLASS_X + 0.03, y, CEIL / 2), M['bronze'], None, 0.004)
        y += 1.5
    box('sill', (8, 0.22, 0.08), (0, GLASS_Y - 0.06, 0.04), M['bronze'], None, 0.004)
    box('sill_r', (0.22, 8, 0.08), (GLASS_X - 0.06, 0, 0.04), M['bronze'], None, 0.004)
    box('slab_out', (12, 1.0, 0.6), (0, GLASS_Y + 0.55, -0.3), M['bronze'], None, 0.01)
    box('slab_out_r', (1.0, 12, 0.6), (GLASS_X + 0.55, 0, -0.3), M['bronze'], None, 0.01)
    # left wall: dark backing + vertical walnut slats (one mesh via array) + violet cove
    plane('wall_l', 8, CEIL, M['plaster'], loc=(WALL_X - 0.04, 0.0, CEIL / 2),
          rot=(math.radians(90), 0, math.radians(-90)))
    sl = box('slat', (0.035, 0.040, CEIL - 0.12), (WALL_X, -3.2, CEIL / 2 - 0.03), M['slat'], None, 0.004, seg=2)
    a = sl.modifiers.new('array', 'ARRAY')
    a.count = 110
    a.use_relative_offset = False
    a.use_constant_offset = True
    a.constant_offset_displace = (0, 0.065, 0)
    box('cove', (0.03, 7.2, 0.02), (WALL_X + 0.08, 0.4, CEIL - 0.05), M['cove'], None, 0)
    L = bpy.data.lights.new('cove', 'AREA')
    L.shape = 'RECTANGLE'
    L.size, L.size_y = 0.08, 7.0
    L.energy = 70.0
    L.color = hexl('#7C5CF0')[:3]
    lo = link_obj(bpy.data.objects.new('cove_light', L))
    lo.location = (WALL_X + 0.12, 0.4, CEIL - 0.08)
    lo.rotation_euler = (0, math.radians(-160), 0)
    # back wall behind the camera (for reflections in the glass)
    plane('wall_back', 8, CEIL, M['plaster'], loc=(0, -2.8, CEIL / 2), rot=(math.radians(-90), 0, 0))
    # linear ceiling slot over the table (dim)
    box('ceil_slot', (0.05, 3.0, 0.01), (0, 1.4, CEIL - 0.006), M['down_disc'], None, 0)


def build_table(M):
    y0, y1 = -0.25, 3.0
    L_ = y1 - y0
    top = box('table_top', (1.40, L_, 0.045), (0, (y0 + y1) / 2, TZ - 0.0225), [M['walnut_top']], None, 0.008, seg=4)
    for yy in (0.35, 2.4):
        box('table_ped', (0.55, 0.40, TZ - 0.06), (0, yy, (TZ - 0.06) / 2), M['bronze'], None, 0.01)
    box('table_apron', (1.10, L_ - 0.4, 0.03), (0, (y0 + y1) / 2, TZ - 0.06), M['walnut'], None, 0.004)
    return top


def spot(name, loc, energy, angle_deg, blend, temp=3000, size=0.03, target=None):
    L = bpy.data.lights.new(name, 'SPOT')
    L.energy = energy
    L.color = kelvin(temp)
    L.spot_size = math.radians(angle_deg)
    L.spot_blend = blend
    L.shadow_soft_size = size
    ob = link_obj(bpy.data.objects.new(name, L))
    ob.location = loc
    if target is not None:
        d = Vector(target) - Vector(loc)
        ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return ob


def build_lights(M):
    # hero pool on the contract: tight, warm, hard falloff
    spot('hero_spot', (0.10, 0.55, CEIL - 0.02), 115.0, 24, 0.55, 3000, 0.025, target=(0.03, 0.50, TZ))
    spot('dallah_spot', (-0.40, 1.30, CEIL - 0.02), 45.0, 30, 0.6, 2900, 0.03, target=(-0.40, 1.30, TZ))
    spot('far_spot', (0.25, 2.45, CEIL - 0.02), 32.0, 34, 0.7, 3100, 0.03, target=(0.25, 2.45, TZ))
    for (x, y) in ((0.10, 0.55), (-0.40, 1.30), (0.25, 2.45), (-0.9, -0.9), (1.2, 1.6)):
        cyl('downlight_disc', 0.04, 0.004, (x, y, CEIL - 0.003), M['down_disc'], seg=24)
    # cool city fill through the glass (wide, dim)
    L = bpy.data.lights.new('city_fill', 'AREA')
    L.shape = 'RECTANGLE'
    L.size, L.size_y = 5.0, 2.2
    L.energy = 55.0
    L.color = (0.42, 0.52, 1.0)
    o = link_obj(bpy.data.objects.new('city_fill', L))
    o.location = (0.3, GLASS_Y + 0.4, 1.3)
    o.rotation_euler = (math.radians(-90), 0, 0)
    o.rotation_euler = (math.radians(90), 0, math.radians(180))
    L2 = bpy.data.lights.new('city_fill_r', 'AREA')
    L2.shape = 'RECTANGLE'
    L2.size, L2.size_y = 5.0, 2.2
    L2.energy = 30.0
    L2.color = (0.50, 0.50, 1.0)
    o2 = link_obj(bpy.data.objects.new('city_fill_r', L2))
    o2.location = (GLASS_X + 0.4, 1.0, 1.3)
    o2.rotation_euler = (math.radians(90), 0, math.radians(90))


def build_world():
    w = bpy.data.worlds.new('night')
    try:
        w.use_nodes = True
    except Exception:
        pass
    bpy.context.scene.world = w
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (0.010, 0.010, 0.022, 1)
    bg.inputs['Strength'].default_value = 1.0
    link(nt, bg.outputs[0], out.inputs[0])
    ms = w.mist_settings
    ms.start = 0.8
    ms.depth = 7.0
    ms.falloff = 'QUADRATIC'


# ----------------------------------------------------------------------------------------------
# camera & animation
# ----------------------------------------------------------------------------------------------
CAM_BASE = Vector((0.10, -0.86, 1.21))
TGT_BASE = Vector((0.07, 0.95, 0.86))


def cam_state(f):
    th = 2 * math.pi * ((f - 1) % NF) / NF
    push = 0.5 - 0.5 * math.cos(th)                       # 0 -> 1 -> 0 over the loop (slow push in, ease back)
    pos = CAM_BASE + Vector((0.045 * math.sin(th), 0.17 * push, -0.025 * push))
    tgt = TGT_BASE + Vector((0.025 * math.sin(th), 0.0, -0.01 * push))
    return pos, tgt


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


def animate(cam, people):
    for f in range(-2, NF + 4):
        pos, tgt = cam_state(f)
        cam.location = pos
        cam.rotation_euler = (tgt - pos).to_track_quat('-Z', 'Y').to_euler()
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', frame=f)
        th = 2 * math.pi * ((f - 1) % NF) / NF
        for i, b in enumerate(people):
            b.rotation_euler = (math.radians(0.8 * math.sin(th + i * 2.0) + 0.4 * math.sin(2 * th + i)), 0.0,
                                math.radians(1.2 * math.sin(th + i * 1.3)))
            b.keyframe_insert('rotation_euler', frame=f)
    for ob in [cam] + list(people):
        ad = ob.animation_data
        if ad and ad.action:
            for fc in iter_fcurves(ad.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'


# ----------------------------------------------------------------------------------------------
# scene assembly
# ----------------------------------------------------------------------------------------------
def build_scene(preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    M = build_materials()
    build_world()
    build_city_backdrop()
    build_room(M)
    build_table(M)
    build_lights(M)
    tbl = empty('table_ref', loc=(0, 0, TZ))

    # hero: the contract under the light pool, pen across it, glasses beside it
    croot, top_sheet = build_contract(M, (0.03, 0.50, TZ), math.radians(-7))
    build_pen(M, croot, (0.010, -0.030, 0.0145 + 0.0072), math.radians(38))
    build_glasses(M, tbl, (-0.205, 0.43, 0.0185), math.radians(16))
    build_finjan(M, tbl, (0.235, 0.36, 0.0))
    # coffee service further along: brass tray, dallah, two finjans
    tray = lathe('tray', [(0.0, 0.0), (0.185, 0.0), (0.195, 0.004), (0.205, 0.016), (0.201, 0.017),
                          (0.190, 0.006), (0.0, 0.005)], M['brass_tray'], tbl, loc=(-0.38, 1.30, 0.0), seg=72)
    build_dallah(M, tray, (0.03, 0.04, 0.005), math.radians(-150))
    build_finjan(M, tray, (-0.10, -0.08, 0.005), 0.0)
    build_finjan(M, tray, (0.12, -0.10, 0.005), 0.0)
    # the vendor's kit: open laptop with the demo, a small edge device, a closed proposal folder
    ui = float_image('laptop_ui', laptop_ui())
    build_laptop(M, tbl, (0.30, 1.78, 0.0), math.radians(158), screen_mat('laptop_screen', ui, 1.8))
    build_device(M, tbl, (0.02, 1.52, 0.0), math.radians(20))
    box('folder', (0.23, 0.31, 0.006), (0.36, 2.35, 0.003), M['leather'], tbl, 0.002, rot=(0, 0, math.radians(12)))

    # people: the buyer in the foreground (from behind, soft), a colleague turned to the window
    people = []
    _, b1 = build_person(M, 'buyer', (-0.10, -0.62, 0.0), 4.0, 'kandura')
    people.append(b1)
    _, b2 = build_person(M, 'colleague', (1.00, 2.72, 0.0), -38.0, 'suit')
    people.append(b2)
    # empty chairs along the table
    for (x, y, r) in ((1.00, 0.95, 90), (-1.00, 0.95, -90), (-1.00, 2.05, -88), (1.00, 1.85, 86)):
        ch = empty('chair', loc=(x, y, 0), rot=(0, 0, math.radians(r)))
        build_exec_chair(M, ch, 'chair')

    # focus point: the highlighted clause on the top page
    focus = empty('focus', loc=(-0.01, 0.06, 0.016), parent=croot)

    camd = bpy.data.cameras.new('cam')
    camd.lens = 40.0
    camd.sensor_width = 36.0
    camd.dof.use_dof = True
    camd.dof.focus_object = focus
    camd.dof.aperture_fstop = 2.0
    camd.dof.aperture_blades = 7
    camd.dof.aperture_rotation = math.radians(10)
    camd.clip_start = 0.03
    camd.clip_end = 2000
    cam = link_obj(bpy.data.objects.new('camera', camd))
    scn.camera = cam
    animate(cam, people)


def build_compositor(scn):
    """Depth haze from the mist pass (indigo, cheap; no volumes)."""
    vl = scn.view_layers[0]
    vl.use_pass_mist = True
    ng = bpy.data.node_groups.new('haze', 'CompositorNodeTree')
    scn.compositing_node_group = ng
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    N, Lk = ng.nodes, ng.links
    rl = N.new('CompositorNodeRLayers')
    out = N.new('NodeGroupOutput')
    amt = N.new('ShaderNodeMapRange')
    amt.inputs['To Max'].default_value = 0.20
    Lk.new(rl.outputs['Mist'], amt.inputs['Value'])
    mx = N.new('ShaderNodeMix')
    mx.data_type = 'RGBA'
    mx.blend_type = 'MIX'
    mx.inputs[7].default_value = (0.020, 0.017, 0.050, 1.0)
    Lk.new(amt.outputs[0], mx.inputs[0])
    Lk.new(rl.outputs['Image'], mx.inputs[6])
    Lk.new(mx.outputs[2], out.inputs[0])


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
    c.adaptive_threshold = 0.04
    c.adaptive_min_samples = 8
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    try:
        c.denoising_prefilter = 'ACCURATE'
        c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    except Exception:
        pass
    c.use_auto_tile = False
    c.max_bounces = 4
    c.diffuse_bounces = 1
    c.glossy_bounces = 2
    c.transmission_bounces = 4
    c.transparent_max_bounces = 8
    c.volume_bounces = 0
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 3.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.use_animated_seed = True
    c.seed = 17
    try:
        c.use_fast_gi = True
        c.fast_gi_method = 'ADD'
        c.ao_bounces_render = 1
        scn.world.light_settings.distance = 1.5
    except Exception:
        pass
    vs = scn.view_settings
    vs.view_transform = 'AgX'
    for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try:
            vs.look = look
            break
        except Exception:
            continue
    vs.exposure = 0.9
    vs.gamma = 1.0
    try:
        vs.use_white_balance = True
        vs.white_balance_temperature = 5600
        vs.white_balance_tint = 3
    except Exception:
        pass
    build_compositor(scn)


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

    def remap(ch, k):
        s = 1 + k * r2
        sx = np.clip(cx + (xx - cx) * s, 0, w - 1)
        sy = np.clip(cy + (yy - cy) * s, 0, h - 1)
        x0, y0 = np.floor(sx).astype(int), np.floor(sy).astype(int)
        x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
        fx, fy = sx - x0, sy - y0
        return (ch[y0, x0] * (1 - fx) * (1 - fy) + ch[y0, x1] * fx * (1 - fy) +
                ch[y1, x0] * (1 - fx) * fy + ch[y1, x1] * fx * fy)
    a[..., 0] = remap(a[..., 0], 0.0010)
    a[..., 2] = remap(a[..., 2], -0.0010)
    lum0 = a.mean(-1, keepdims=True)
    a += np.array([0.008, 0.004, 0.020], np.float32) * np.clip(1 - lum0 / 0.3, 0, 1) ** 2
    vig = 1.0 - 0.24 * np.clip(r2 / 1.3, 0, 1) ** 1.3
    a *= vig[..., None]
    rng = np.random.default_rng(1000 + ((frame - 1) % NF))
    g = rng.normal(0, 1, (h, w)).astype(np.float32)
    lum = a.mean(-1, keepdims=True)
    a += g[..., None] * 0.009 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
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
    ap.add_argument('--samples', type=int, default=24)
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--frames', default=None, help='optional comma list of frames (overrides start/end)')
    a = ap.parse_args(argv)
    res = tuple(int(v) for v in a.res.lower().split('x'))
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    build_scene(a.preview)
    setup_render(res, a.samples, a.preview)
    print('[vendor-due-diligence] scene built in %.1fs' % (time.time() - t0), flush=True)
    try:
        cpu = [l.split(':', 1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')]
        print('[vendor-due-diligence] cpu %s x%d' % (cpu[0] if cpu else '?', os.cpu_count() or 0), flush=True)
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
        print('[vendor-due-diligence] render-only %.1fs' % (time.time() - t1), flush=True)
        finish(raw, os.path.join(a.out, 'frame_%04d.png' % f), f)
        os.remove(raw)
        print('[vendor-due-diligence] frame %d %.1fs' % (f, time.time() - t1), flush=True)


if __name__ == '__main__':
    main()
