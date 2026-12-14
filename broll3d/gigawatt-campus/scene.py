#!/usr/bin/env python3
"""gigawatt-campus v3: aerial establishing shot of a desert AI data-centre campus at golden hour (Gulf).

Everything is built from code (no .blend, no downloaded assets) and rendered with Cycles.

    python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Frames are 1-based; 300 frames = 10 s at 30 fps, seamless loop (frame 301 == frame 1).
Scale is real: data halls 200 m x 40 m x 14 m, lattice pylons 44 m, solar trackers 2.4 m modules.
"""
import argparse
import math
import os
import sys
import time

import numpy as np
import bpy
from mathutils import Vector, Matrix

FPS = 30
NF = 300
TAU = 2.0 * math.pi
HERE = os.path.dirname(os.path.abspath(__file__))

# ----------------------------------------------------------------------------------------------------------------
# palette (linear RGB of the show colours, used only as light)
# ----------------------------------------------------------------------------------------------------------------
def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)

CYAN = srgb('#22D3EE')
AZURE = srgb('#3B82F6')
MAGENTA = srgb('#D946EF')
AMBER = srgb('#F59E0B')
GOLD = srgb('#D9B13B')
WARMW = (1.0, 0.80, 0.62, 1.0)

# sun: low in the west-south-west. Sky texture convention: azimuth vector = (sin r, cos r)
WORLD_STRENGTH = 0.28
SUN_ELEV = math.radians(4.2)
SUN_ROT = math.radians(290.0)
SUN_DIR = Vector((math.sin(SUN_ROT) * math.cos(SUN_ELEV), math.cos(SUN_ROT) * math.cos(SUN_ELEV), math.sin(SUN_ELEV)))


# ----------------------------------------------------------------------------------------------------------------
# noise (numpy, deterministic)
# ----------------------------------------------------------------------------------------------------------------
def _hash(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF).astype(np.float64) / float(0xFFFFFF)


def vnoise(x, y, seed=0):
    ix = np.floor(x); iy = np.floor(y)
    fx = x - ix; fy = y - iy
    ux = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
    uy = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    ix = ix.astype(np.int64); iy = iy.astype(np.int64)
    a = _hash(ix, iy, seed); b = _hash(ix + 1, iy, seed)
    c = _hash(ix, iy + 1, seed); d = _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * ux) + ((c + (d - c) * ux) - (a + (b - a) * ux)) * uy


def fbm(x, y, octaves=4, seed=0):
    s = np.zeros_like(x); amp = 0.5; f = 1.0; norm = 0.0
    for o in range(octaves):
        s += amp * vnoise(x * f, y * f, seed + o * 17)
        norm += amp; amp *= 0.5; f *= 2.03
    return s / norm


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------------------------------------------
# layout (metres; X east, Y north, Z up)
# ----------------------------------------------------------------------------------------------------------------
HALL_N = 8
HALL_W, HALL_L, HALL_H = 40.0, 200.0, 14.0
HALL_X = [-330.0 + i * 78.0 for i in range(HALL_N)]
HALL_Y0, HALL_Y1 = -100.0, 100.0
SUB = (-575.0, -70.0, -400.0, 110.0)          # substation x0,y0,x1,y1
CAMPUS = (-600.0, -250.0, 300.0, 215.0)        # fenced campus pad
SOLAR = (300.0, 170.0, 980.0, 700.0)           # solar field pad
ROAD_MAIN = [(-600.0, -190.0), (-760.0, 300.0), (-1150.0, 1800.0), (-1900.0, 4800.0), (-2600.0, 9000.0), (-4200.0, 22000.0)]
ROAD_SOLAR = [(240.0, 132.0), (300.0, 150.0), (640.0, 150.0), (640.0, 720.0)]
HV1 = [(-3500.0, 17000.0), (-1800.0, 6000.0), (-800.0, 1500.0), (-545.0, 98.0)]
HV2 = [(11000.0, 13000.0), (3500.0, 4200.0), (200.0, 1050.0), (-450.0, 98.0)]


def sd_box(x, y, b):
    cx = 0.5 * (b[0] + b[2]); cy = 0.5 * (b[1] + b[3])
    hx = 0.5 * (b[2] - b[0]); hy = 0.5 * (b[3] - b[1])
    dx = np.abs(x - cx) - hx; dy = np.abs(y - cy) - hy
    return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0)


def sd_poly(x, y, pts):
    d = np.full_like(x, 1e9)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        px = x - ax; py = y - ay; vx = bx - ax; vy = by - ay
        t = np.clip((px * vx + py * vy) / (vx * vx + vy * vy), 0, 1)
        d = np.minimum(d, np.hypot(px - vx * t, py - vy * t))
    return d


def flat_mask(x, y):
    m = np.zeros_like(x)
    m = np.maximum(m, smoothstep(160.0, 0.0, sd_box(x, y, CAMPUS)))
    m = np.maximum(m, smoothstep(120.0, 0.0, sd_box(x, y, SOLAR)))
    m = np.maximum(m, smoothstep(70.0, 12.0, sd_poly(x, y, ROAD_MAIN)))
    m = np.maximum(m, smoothstep(60.0, 10.0, sd_poly(x, y, ROAD_SOLAR)))
    return m


def ridged(x, y, octaves, seed):
    s = np.zeros_like(x); amp = 0.5; f = 1.0; norm = 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(2.0 * vnoise(x * f, y * f, seed + o * 13) - 1.0)
        s += amp * n * n; norm += amp; amp *= 0.5; f *= 2.1
    return s / norm


def dune_profile(p):
    f = p - np.floor(p)
    k = 0.70  # gentle windward slope, steep slip face
    prof = np.where(f < k, 0.5 - 0.5 * np.cos(np.pi * f / k), 0.5 + 0.5 * np.cos(np.pi * (f - k) / (1 - k)))
    return prof ** 1.3


def terrain_flat_mask(x, y):
    return flat_mask(x, y)


def terrain_h(x, y):
    """Liwa-style desert: linear megadunes far away, irregular transverse dunes with slip faces nearer,
    small cross dunes, broad swells, and flat sabkha around the campus."""
    r = np.hypot(x + 100.0, y + 0.0)
    th = math.radians(-35.0)
    u = x * math.cos(th) + y * math.sin(th)
    v = -x * math.sin(th) + y * math.cos(th)
    # strong domain warp so crests meander, fork and break
    wx = fbm(x / 1400.0, y / 1400.0, 3, 3) - 0.5
    wy = fbm(x / 650.0 + 7.3, y / 650.0, 3, 9) - 0.5
    # megadunes (spacing ~1.1 km), growing with distance
    p1 = u / 1100.0 + 1.1 * wx + 0.25 * wy
    seg1 = smoothstep(0.25, 0.75, fbm(v / 1800.0, u / 2600.0, 3, 21))
    mega = (14.0 + 46.0 * smoothstep(1200.0, 9000.0, r)) * dune_profile(p1) * (0.35 + 0.65 * seg1)
    # transverse dunes on top (spacing ~190 m), crescentic segments
    p2 = u / 190.0 + 2.2 * wy + 0.8 * wx
    seg2 = smoothstep(0.30, 0.70, fbm(v / 260.0, u / 420.0, 3, 31))
    small = (4.0 + 7.0 * fbm(x / 900.0, y / 900.0, 2, 37)) * dune_profile(p2) * seg2
    # ridged star-dune peaks scattered on the megadunes
    star = 18.0 * ridged(x / 1500.0, y / 1500.0, 3, 45) ** 2.5 * smoothstep(1500.0, 6000.0, r)
    swell = 26.0 * (fbm(x / 5200.0, y / 5200.0, 3, 51) - 0.5) + 5.0 * (fbm(x / 800.0, y / 800.0, 3, 61) - 0.5)
    h = mega + small + star + swell
    m = flat_mask(x, y)
    # around the campus the dunes have been graded away to a sabkha-like flat
    near = smoothstep(40.0, 300.0, np.minimum(sd_box(x, y, CAMPUS), sd_box(x, y, SOLAR)))
    h = h * (0.2 + 0.8 * near)
    base = 0.8 * (fbm(x / 250.0, y / 250.0, 2, 71) - 0.5)
    return (h + base) * (1.0 - m) - 0.12 * m


def th1(x, y):
    return float(terrain_h(np.array([x], float), np.array([y], float))[0])


# ----------------------------------------------------------------------------------------------------------------
# blender helpers
# ----------------------------------------------------------------------------------------------------------------
def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mesh_object(name, verts, faces, mats=(), mat_idx=None, smooth=False, attrs=None):
    me = bpy.data.meshes.new(name)
    verts = np.asarray(verts, dtype=np.float32).reshape(-1, 3)
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co', verts.ravel())
    if isinstance(faces, np.ndarray) and faces.ndim == 2:
        nl = faces.shape[1]
        loops = faces.ravel().astype(np.int32)
        starts = np.arange(len(faces), dtype=np.int32) * nl
    else:
        loops = np.concatenate([np.asarray(f, dtype=np.int32) for f in faces]) if len(faces) else np.zeros(0, np.int32)
        sizes = np.array([len(f) for f in faces], dtype=np.int32)
        starts = np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32)
    me.loops.add(len(loops))
    me.loops.foreach_set('vertex_index', loops)
    me.polygons.add(len(starts))
    me.polygons.foreach_set('loop_start', starts)
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    for m in mats:
        me.materials.append(m)
    if mat_idx is not None and len(mat_idx):
        me.polygons.foreach_set('material_index', np.asarray(mat_idx, dtype=np.int32))
    me.polygons.foreach_set('use_smooth', np.full(len(me.polygons), smooth, dtype=bool))
    if attrs:
        for an, vals in attrs.items():
            a = me.attributes.new(an, 'FLOAT', 'POINT')
            a.data.foreach_set('value', np.asarray(vals, dtype=np.float32))
    ob = bpy.data.objects.new(name, me)
    return link(ob)


class MB:
    """Accumulates boxes / beams / cylinders into one mesh."""

    def __init__(self):
        self.v = []; self.f = []; self.mi = []; self.n = 0

    def _add(self, verts, faces, mi):
        verts = np.asarray(verts, float)
        self.v.append(verts)
        for f in faces:
            self.f.append([i + self.n for i in f]); self.mi.append(mi)
        self.n += len(verts)

    BOXF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

    def box(self, c, s, rz=0.0, mi=0):
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        p = np.array([[-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
                      [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz]])
        if rz:
            cz, sz = math.cos(rz), math.sin(rz)
            p = p @ np.array([[cz, sz, 0], [-sz, cz, 0], [0, 0, 1]])
        self._add(p + np.asarray(c), self.BOXF, mi)

    def beam(self, a, b, w, mi=0, h=None):
        a = np.asarray(a, float); b = np.asarray(b, float)
        d = b - a; L = np.linalg.norm(d)
        if L < 1e-6:
            return
        d /= L
        up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.95 else np.array([1.0, 0, 0])
        x = np.cross(d, up); x /= np.linalg.norm(x); y = np.cross(d, x)
        h = w if h is None else h
        ring = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
        pts = [a + x * u + y * vv for u, vv in ring] + [b + x * u + y * vv for u, vv in ring]
        self._add(pts, self.BOXF, mi)

    def cyl(self, c, r, hgt, n=12, mi=0, cap=True, r2=None):
        r2 = r if r2 is None else r2
        ang = np.linspace(0, TAU, n, endpoint=False)
        bot = np.stack([c[0] + r * np.cos(ang), c[1] + r * np.sin(ang), np.full(n, c[2])], 1)
        top = np.stack([c[0] + r2 * np.cos(ang), c[1] + r2 * np.sin(ang), np.full(n, c[2] + hgt)], 1)
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        if cap:
            faces.append(tuple(range(2 * n - 1, n - 1, -1))[::-1])
            faces.append(tuple(range(n - 1, -1, -1)))
        self._add(np.vstack([bot, top]), faces, mi)

    def build(self, name, mats, smooth=False):
        if not self.v:
            return None
        return mesh_object(name, np.vstack(self.v), self.f, mats, self.mi, smooth)


def add_bevel(ob, w=0.15, seg=2):
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = w; m.segments = seg; m.limit_method = 'ANGLE'; m.angle_limit = math.radians(40)
    m.harden_normals = False
    return m


# ---------------------------------------------------------------- materials
class NT:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.nt = self.m.node_tree
        self.nt.nodes.clear()
        self.out = self.n('ShaderNodeOutputMaterial')

    def n(self, t, **kw):
        node = self.nt.nodes.new(t)
        for k, v in kw.items():
            if k.startswith('_'):
                setattr(node, k[1:], v)
            else:
                node.inputs[k].default_value = v
        return node

    def l(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        node = self.n('ShaderNodeMath', _operation=op, _use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                node.inputs[i].default_value = x
            else:
                self.l(x, node.inputs[i])
        return node.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        node = self.n('ShaderNodeMix', _data_type='RGBA', _blend_type=blend)
        for sock, x in ((0, fac), (6, a), (7, b)):
            if isinstance(x, (int, float)):
                node.inputs[sock].default_value = x
            elif isinstance(x, tuple):
                node.inputs[sock].default_value = x
            else:
                self.l(x, node.inputs[sock])
        return node.outputs[2]

    def pos(self):
        return self.n('ShaderNodeNewGeometry').outputs['Position']

    def noise(self, vec, scale, detail=4.0, rough=0.55, dims='3D', out='Fac'):
        node = self.n('ShaderNodeTexNoise', Scale=scale, Detail=min(detail, 3.0), Roughness=rough, _noise_dimensions=dims)
        self.l(vec, node.inputs['Vector'])
        return node.outputs[out]

    def bsdf(self, color=None, rough=0.5, metal=0.0, spec=0.5, **kw):
        b = self.n('ShaderNodeBsdfPrincipled')
        if isinstance(color, tuple):
            b.inputs['Base Color'].default_value = color
        elif color is not None:
            self.l(color, b.inputs['Base Color'])
        if isinstance(rough, (int, float)):
            b.inputs['Roughness'].default_value = rough
        else:
            self.l(rough, b.inputs['Roughness'])
        b.inputs['Metallic'].default_value = metal
        b.inputs['Specular IOR Level'].default_value = spec
        for k, v in kw.items():
            if isinstance(v, (int, float, tuple)):
                b.inputs[k].default_value = v
            else:
                self.l(v, b.inputs[k])
        return b

    def bump(self, height, strength, dist=1.0, normal=None):
        node = self.n('ShaderNodeBump', Strength=strength, Distance=dist)
        self.l(height, node.inputs['Height'])
        if normal is not None:
            self.l(normal, node.inputs['Normal'])
        return node.outputs['Normal']

    def done(self, shader):
        self.l(shader.outputs[0] if hasattr(shader, 'outputs') else shader, self.out.inputs['Surface'])
        return self.m


def lin(r, g, b):
    return tuple(((c / 255 + 0.055) / 1.055) ** 2.4 for c in (r, g, b)) + (1.0,)


def time_node(t):
    """Value node whose value is seconds into the loop, driven by the frame number."""
    v = t.n('ShaderNodeValue')
    fc = v.outputs[0].driver_add('default_value')
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = '(frame - 1) / 30'
    return v.outputs[0]


def mat_sand():
    t = NT('sand')
    p = t.pos()
    # colour: Liwa-orange sand, lighter crests, iron-red streaks, pale dusty flats
    n1 = t.noise(p, 0.004, 5, 0.6)
    n2 = t.noise(p, 0.03, 4, 0.55)
    n3 = t.noise(p, 0.35, 3, 0.5)
    base = t.mix(n1, lin(196, 136, 84), lin(214, 160, 104))
    base = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.35), 0.8, True), base, lin(172, 108, 64))
    # flats near the campus are paler, wind-scoured
    geo = t.n('ShaderNodeNewGeometry')
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(geo.outputs['Normal'], sep.inputs[0])
    steep = t.math('SUBTRACT', 1.0, sep.outputs[2])
    base = t.mix(t.math('MULTIPLY', steep, 2.2, True), base, lin(178, 116, 70))
    base = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n3, 0.45), 0.6, True), base, lin(222, 176, 124))
    # mid-scale wind streaks (fine ripples are sub-pixel from the air)
    mp = t.n('ShaderNodeMapping', _vector_type='POINT')
    mp.inputs['Rotation'].default_value = (0, 0, math.radians(-35))
    mp.inputs['Scale'].default_value = (1.0, 0.25, 1.0)
    t.l(p, mp.inputs['Vector'])
    h = t.noise(mp.outputs[0], 0.02, 3, 0.6)
    nrm = t.bump(h, 0.22, 1.0)
    pad = t.n('ShaderNodeAttribute', _attribute_type='GEOMETRY', _attribute_name='pad').outputs['Fac']
    padn = t.math('MULTIPLY', pad, t.math('ADD', 0.55, t.math('MULTIPLY', n3, 0.6)), True)
    compact = t.mix(n2, lin(186, 158, 124), lin(166, 136, 104))
    patch = t.math('MULTIPLY', t.math('SUBTRACT', t.noise(p, 0.012, 3, 0.6), 0.58), 2.5, True)
    compact = t.mix(t.math('MULTIPLY', patch, 0.7), compact, lin(150, 124, 98))
    base = t.mix(padn, base, compact)
    nrm = t.bump(t.math('MULTIPLY', h, t.math('SUBTRACT', 1.0, t.math('MULTIPLY', pad, 0.8))), 0.22, 1.0)
    b = t.bsdf(base, 0.93, spec=0.35, Normal=nrm)
    b.inputs['Sheen Weight'].default_value = 0.15
    b.inputs['Sheen Tint'].default_value = lin(255, 220, 180)
    return t.done(b)


def mat_simple(name, col, rough=0.6, metal=0.0, noise_amt=0.12, nscale=0.4, bump=0.0, spec=0.5, darker=None):
    t = NT(name)
    p = t.pos()
    nz = t.noise(p, nscale, 4, 0.6)
    c = t.mix(t.math('MULTIPLY', nz, noise_amt * 4, True), col, darker or tuple(x * 0.78 for x in col[:3]) + (1,))
    r = t.math('ADD', rough - 0.08, t.math('MULTIPLY', nz, 0.16))
    kw = {}
    if bump:
        kw['Normal'] = t.bump(t.noise(p, nscale * 6, 3, 0.5), bump, 0.2)
    return t.done(t.bsdf(c, r, metal, spec, **kw))


def mat_wall():
    """Insulated metal panel facade: vertical ribs, panel joints, per-panel tone, dust at the base."""
    t = NT('hall_wall')
    p = t.pos()
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(p, sep.inputs[0])
    hor = t.math('ADD', sep.outputs[0], sep.outputs[1])
    rib = t.math('SINE', t.math('MULTIPLY', hor, TAU / 1.0))
    rib = t.math('POWER', t.math('ABSOLUTE', rib), 6.0)
    joint = t.math('LESS_THAN', t.math('FRACT', t.math('DIVIDE', sep.outputs[2], 3.5)), 0.012)
    h = t.math('SUBTRACT', t.math('MULTIPLY', rib, 0.5), t.math('MULTIPLY', joint, 1.0))
    # per-panel tone (panel = 1.0 m wide x 3.5 m high)
    cell = t.n('ShaderNodeCombineXYZ')
    t.l(t.math('FLOOR', hor), cell.inputs[0]); t.l(t.math('FLOOR', t.math('DIVIDE', sep.outputs[2], 3.5)), cell.inputs[1])
    wn = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(cell.outputs[0], wn.inputs['Vector'])
    base = t.mix(t.math('MULTIPLY', wn.outputs['Value'], 0.55), lin(186, 182, 172), lin(156, 152, 142))
    jt = t.math('LESS_THAN', t.math('FRACT', t.math('DIVIDE', sep.outputs[2], 3.5)), 0.03)
    base = t.mix(t.math('MULTIPLY', jt, 0.75), base, lin(70, 68, 64))                      # dark panel joints
    vj = t.math('LESS_THAN', t.math('FRACT', t.math('DIVIDE', hor, 4.0)), 0.012)
    base = t.mix(t.math('MULTIPLY', vj, 0.6), base, lin(84, 82, 78))                        # 4 m vertical joints
    base = t.mix(t.math('MULTIPLY', rib, 0.3), base, lin(120, 117, 110))                    # rib crease shading
    # streaks (vertical stretched noise) and sand dust at the base
    mp = t.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 1.0, 0.06); t.l(p, mp.inputs['Vector'])
    st = t.noise(mp.outputs[0], 0.9, 4, 0.6)
    base = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', st, 0.5), 0.9, True), base, lin(150, 146, 138))
    # per-hall tone: halls were clad in different phases (slightly warmer / cooler / greyer panels)
    obi = t.n('ShaderNodeObjectInfo')
    rnd = obi.outputs['Random']
    tint = t.mix(rnd, (0.90, 0.91, 0.93, 1.0), (1.05, 1.0, 0.92, 1.0))
    base = t.mix(1.0, base, tint, 'MULTIPLY')
    # wind-blown sand: a dusty skirt up to ~3 m, ragged with noise, heavier in the lowest metre
    dh = t.math('ADD', 1.6, t.math('MULTIPLY', t.noise(p, 0.12, 3), 2.2))
    dust = t.math('SUBTRACT', 1.0, t.math('DIVIDE', sep.outputs[2], dh), True)
    dust = t.math('MULTIPLY', t.math('POWER', dust, 1.6), t.math('ADD', 0.55, t.math('MULTIPLY', t.noise(p, 0.6, 3), 0.7)), True)
    base = t.mix(dust, base, lin(190, 150, 108))
    nrm = t.bump(h, 0.35, 0.06)
    return t.done(t.bsdf(base, 0.42, 0.0, 0.5, Normal=nrm))


def mat_louvre():
    """Extruded aluminium louvre bank: 120 mm blades with dark gaps behind, dusty low edges."""
    t = NT('louvre')
    p = t.pos()
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(p, sep.inputs[0])
    f = t.math('FRACT', t.math('DIVIDE', sep.outputs[2], 0.12))
    gap = t.math('GREATER_THAN', f, 0.72)
    c = t.mix(gap, lin(128, 128, 126), lin(22, 23, 25))
    c = t.mix(t.math('MULTIPLY', t.noise(p, 0.4, 3), 0.4), c, lin(150, 136, 116))
    nrm = t.bump(t.math('MULTIPLY', f, 1.0), 0.6, 0.05)
    return t.done(t.bsdf(c, 0.45, 0.4, 0.5, Normal=nrm))


def mat_shutter():
    """Roller shutter: 80 mm horizontal slats, galvanised grey, scuffed lower part."""
    t = NT('shutter')
    p = t.pos()
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(p, sep.inputs[0])
    f = t.math('FRACT', t.math('DIVIDE', sep.outputs[2], 0.08))
    sl = t.math('POWER', t.math('ABSOLUTE', t.math('SINE', t.math('MULTIPLY', f, math.pi))), 0.5)
    c = t.mix(t.math('MULTIPLY', t.noise(p, 1.2, 3), 0.5), lin(150, 152, 152), lin(118, 116, 110))
    low = t.math('SUBTRACT', 1.0, t.math('DIVIDE', sep.outputs[2], 2.0), True)
    c = t.mix(t.math('MULTIPLY', low, 0.6), c, lin(150, 124, 96))
    return t.done(t.bsdf(c, 0.4, 0.6, 0.5, Normal=t.bump(sl, 0.4, 0.04)))


def mat_car_paint():
    """Car paint whose colour is the object's colour (set per parked car); clear coat; a little desert dust."""
    t = NT('car_paint')
    obi = t.n('ShaderNodeObjectInfo')
    tc = t.n('ShaderNodeTexCoord')
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(tc.outputs['Object'], sep.inputs[0])
    nz = t.noise(tc.outputs['Object'], 2.5, 3)
    low = t.math('SUBTRACT', 1.0, t.math('DIVIDE', sep.outputs[2], 0.9), True)
    dust = t.math('ADD', t.math('MULTIPLY', low, 0.45), t.math('MULTIPLY', t.math('SUBTRACT', nz, 0.45), 0.25), True)
    c = t.mix(dust, obi.outputs['Color'], lin(176, 150, 118))
    b = t.bsdf(c, 0.26, 0.0, 0.6)
    b.inputs['Coat Weight'].default_value = 1.0
    b.inputs['Coat Roughness'].default_value = 0.04
    return t.done(b)


def mat_roof():
    t = NT('hall_roof')
    p = t.pos()
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(p, sep.inputs[0])
    seam = t.math('LESS_THAN', t.math('FRACT', t.math('DIVIDE', sep.outputs[0], 2.0)), 0.04)
    n1 = t.noise(p, 0.05, 4, 0.6)
    n2 = t.noise(p, 0.8, 3, 0.5)
    c = t.mix(n1, lin(168, 164, 156), lin(142, 138, 130))
    obi = t.n('ShaderNodeObjectInfo')
    c = t.mix(t.math('MULTIPLY', obi.outputs['Random'], 0.5), c, lin(150, 140, 124))   # per-hall weathering
    c = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.55), 1.2, True), c, lin(190, 160, 120))   # sand drifts
    nrm = t.bump(seam, 0.3, 0.05)
    return t.done(t.bsdf(c, 0.55, 0.0, 0.45, Normal=nrm))


def mat_steel(name='galv', col=(0.52, 0.53, 0.54, 1), rough=0.38):
    t = NT(name)
    p = t.pos()
    nz = t.noise(p, 1.5, 5, 0.65)
    c = t.mix(nz, col, tuple(x * 0.7 for x in col[:3]) + (1,))
    r = t.math('ADD', rough - 0.1, t.math('MULTIPLY', nz, 0.25))
    b = t.bsdf(c, r, 1.0, 0.5)
    b.inputs['Anisotropic'].default_value = 0.3
    return t.done(b)


def mat_emit(name, col, strength, base=(0.05, 0.05, 0.05, 1)):
    t = NT(name)
    b = t.bsdf(base, 0.3)
    b.inputs['Emission Color'].default_value = col
    b.inputs['Emission Strength'].default_value = strength
    return t.done(b)


def mat_solar():
    """Tracker modules: AR-coated glass over deep-blue cells, aluminium frame gaps, per-module waviness."""
    t = NT('solar_glass')
    p = t.pos()
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(p, sep.inputs[0])
    my = t.math('DIVIDE', sep.outputs[1], 1.134)
    mx = t.math('DIVIDE', t.math('SUBTRACT', sep.outputs[0], 60.0), 6.5)
    gap = t.math('LESS_THAN', t.math('FRACT', my), 0.03)
    cell = t.n('ShaderNodeCombineXYZ')
    t.l(t.math('FLOOR', my), cell.inputs[0]); t.l(t.math('FLOOR', mx), cell.inputs[1])
    wn = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(cell.outputs[0], wn.inputs['Vector'])
    wns = t.n('ShaderNodeSeparateColor'); t.l(wn.outputs['Color'], wns.inputs[0])
    tilt = t.math('MULTIPLY', t.math('SUBTRACT', wns.outputs[0], 0.5), t.math('FRACT', my))
    tilt2 = t.math('MULTIPLY', t.math('SUBTRACT', wns.outputs[1], 0.5), t.math('FRACT', mx))
    h = t.math('ADD', t.math('MULTIPLY', t.math('ADD', tilt, tilt2), 0.05), t.math('MULTIPLY', gap, 0.02))
    nrm = t.bump(h, 1.0, 1.0)
    dust = t.noise(p, 0.08, 4, 0.6)
    col = t.mix(gap, lin(26, 38, 70), lin(150, 152, 156))
    col = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', dust, 0.45), 0.5, True), col, lin(150, 120, 90))
    rough = t.math('ADD', 0.10, t.math('MULTIPLY', dust, 0.14))
    b = t.bsdf(col, rough, 0.0, 0.6, Normal=nrm)
    b.inputs['IOR'].default_value = 1.52
    return t.done(b)


def mat_conductor(name, speed, period, tail, strength, offset=0.0):
    """Aluminium conductor with gold energy pulses travelling along the attribute 's' (metres along the route).

    Loop: speed * 10 s is an integer multiple of the pulse period."""
    t = NT(name)
    attr = t.n('ShaderNodeAttribute', _attribute_type='GEOMETRY', _attribute_name='s')
    tm = time_node(t)
    head = t.math('MULTIPLY', tm, speed)
    d = t.math('DIVIDE', t.math('SUBTRACT', t.math('ADD', head, offset), attr.outputs['Fac']), period)
    d = t.math('FRACT', d)
    trail = t.math('EXPONENT', t.math('MULTIPLY', d, -period / tail))
    front = t.math('SUBTRACT', 1.0, t.math('DIVIDE', t.math('SUBTRACT', d, 0.985), 0.015), True)
    pulse = t.math('MULTIPLY', trail, front)
    b = t.bsdf((0.62, 0.62, 0.64, 1), 0.33, 1.0, 0.5)
    b.inputs['Emission Color'].default_value = GOLD
    t.l(t.math('MULTIPLY', pulse, strength), b.inputs['Emission Strength'])
    return t.done(b)


def mat_glass_dark():
    t = NT('car_glass')
    return t.done(t.bsdf((0.004, 0.005, 0.007, 1), 0.12, 0.0, 0.35))


def mat_contact():
    """Soft contact shadow / oil stain under a parked car: point attribute 'ao' 1 under the car -> 0 at the rim."""
    t = NT('car_contact')
    at = t.n('ShaderNodeAttribute', _attribute_type='GEOMETRY', _attribute_name='ao')
    fac = t.math('MULTIPLY', t.math('POWER', at.outputs['Fac'], 1.6), 0.9)
    dk = t.bsdf((0.012, 0.011, 0.010, 1), 0.9, 0.0, 0.2)
    tr = t.n('ShaderNodeBsdfTransparent')
    ms = t.n('ShaderNodeMixShader')
    t.l(fac, ms.inputs[0]); t.l(tr.outputs[0], ms.inputs[1]); t.l(dk.outputs[0], ms.inputs[2])
    return t.done(ms)


def mat_paint(name, col):
    t = NT(name)
    b = t.bsdf(col, 0.3, 0.0, 0.5)
    b.inputs['Coat Weight'].default_value = 0.6
    b.inputs['Coat Roughness'].default_value = 0.08
    return t.done(b)


def mat_porcelain():
    t = NT('porcelain')
    return t.done(t.bsdf(lin(112, 78, 58), 0.15, 0.0, 0.6))


def mat_fence():
    t = NT('fence_mesh')
    p = t.pos()
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(p, sep.inputs[0])
    b = t.bsdf((0.45, 0.46, 0.47, 1), 0.4, 1.0)
    tr = t.n('ShaderNodeBsdfTransparent')
    mixs = t.n('ShaderNodeMixShader')
    mixs.inputs[0].default_value = 0.72
    t.l(b.outputs[0], mixs.inputs[1]); t.l(tr.outputs[0], mixs.inputs[2])
    return t.done(mixs)


def mat_window_glow():
    """Office glazing: dark reflective glass with a faint warm interior."""
    t = NT('office_glass')
    p = t.pos()
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(p, sep.inputs[0])
    cell = t.n('ShaderNodeCombineXYZ')
    t.l(t.math('FLOOR', t.math('DIVIDE', t.math('ADD', sep.outputs[0], sep.outputs[1]), 3.0)), cell.inputs[0])
    t.l(t.math('FLOOR', t.math('DIVIDE', sep.outputs[2], 3.6)), cell.inputs[1])
    wn = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(cell.outputs[0], wn.inputs['Vector'])
    on = t.math('GREATER_THAN', wn.outputs['Value'], 0.7)
    b = t.bsdf((0.05, 0.065, 0.08, 1), 0.08, 0.0, 0.9)
    b.inputs['Emission Color'].default_value = WARMW
    t.l(t.math('MULTIPLY', on, 0.0), b.inputs['Emission Strength'])
    return t.done(b)


# ----------------------------------------------------------------------------------------------------------------
# scene parts
# ----------------------------------------------------------------------------------------------------------------
def build_terrain(M, preview):
    n = 520 if preview else 1000
    u = np.linspace(-1.0, 1.0, n)
    s = np.sign(u) * np.abs(u) ** 2.6
    cx, cy = -150.0, -500.0
    xs = cx + 30000.0 * s
    ys = cy + 30000.0 * s
    X, Y = np.meshgrid(xs, ys)
    Z = terrain_h(X, Y)
    verts = np.stack([X, Y, Z], -1).reshape(-1, 3)
    i = np.arange(n - 1)
    a = (i[None, :] + i[:, None] * n)
    quads = np.stack([a, a + 1, a + n + 1, a + n], -1).reshape(-1, 4)
    pad = flat_mask(X, Y).ravel()
    ob = mesh_object('terrain', verts, quads, [M['sand']], smooth=True, attrs={'pad': pad})
    return ob


def ribbon(name, pts, width, mat, z_off=0.08, step=6.0, attrs_s=False):
    """Road ribbon following the terrain."""
    P = []
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        L = math.hypot(bx - ax, by - ay); k = max(2, int(L / step))
        for j in range(k):
            P.append((ax + (bx - ax) * j / k, ay + (by - ay) * j / k))
    P.append(pts[-1])
    P = np.array(P)
    d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
    nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    L = P + nrm * width / 2; R = P - nrm * width / 2
    zl = terrain_h(L[:, 0], L[:, 1]); zr = terrain_h(R[:, 0], R[:, 1])
    zc = np.maximum(zl, zr) + z_off
    V = np.vstack([np.c_[L, zc], np.c_[R, zc]])
    m = len(P)
    F = np.array([(j, j + 1, m + j + 1, m + j) for j in range(m - 1)])
    return mesh_object(name, V, F, [mat])


def build_ground_pads(M):
    mb = MB()
    # campus gravel pad, substation gravel, solar pad (compacted sand is the terrain itself)
    x0, y0, x1, y1 = SUB
    mb.box(((x0 + x1) / 2, (y0 + y1) / 2, -0.03), (x1 - x0, y1 - y0, 0.2), mi=1)
    # concrete aprons at each hall end and the generator yards
    for hx in HALL_X:
        mb.box((hx, HALL_Y0 - 14, 0.04), (HALL_W + 6, 28, 0.2), mi=2)
        mb.box((hx + HALL_W / 2 + 9, 0, 0.04), (14, HALL_L, 0.2), mi=2)
    pads = mb.build('pads', [M['gravel'], M['gravel_sub'], M['concrete']])
    # asphalt: ring road, spine roads between halls, access roads
    a = MB()
    a.box((-150, HALL_Y0 - 40, 0.07), (760, 12, 0.2))
    a.box((-150, HALL_Y1 + 30, 0.07), (760, 12, 0.2))
    for hx in HALL_X:
        a.box((hx - HALL_W / 2 - 9.5, 0, 0.07), (8, HALL_L + 70, 0.2))
    a.box((-470, -150, 0.07), (10, 170, 0.2))
    asp = a.build('roads_campus', [M['asphalt']])
    r1 = ribbon('road_main', ROAD_MAIN, 11.0, M['asphalt'])
    r2 = ribbon('road_solar', ROAD_SOLAR, 7.0, M['gravel'])
    # parking lot
    p = MB(); p.box((-520, -200, 0.08), (90, 50, 0.2)); p.build('parking', [M['asphalt']])
    return pads


def chiller_mesh(M):
    """One air-cooled chiller: 11 m x 2.3 m x 2.4 m casing, 5 fan shrouds with dark throats."""
    mb = MB()
    mb.box((0, 0, 1.2), (2.3, 11.0, 2.4), mi=0)
    for j in range(5):
        y = -4.4 + j * 2.2
        mb.cyl((0, y, 2.4), 0.95, 0.55, 16, mi=0)
        mb.cyl((0, y, 2.951), 0.82, 0.01, 16, mi=1)
    # coil louvres (slightly inset dark panels on the long sides)
    mb.box((1.16, 0, 1.0), (0.02, 10.4, 1.4), mi=1)
    mb.box((-1.16, 0, 1.0), (0.02, 10.4, 1.4), mi=1)
    ob = mb.build('chiller_proto', [M['chiller'], M['dark']])
    me = ob.data
    bpy.context.scene.collection.objects.unlink(ob)
    return me


def generator_mesh(M):
    mb = MB()
    mb.box((0, 0, 1.9), (3.0, 12.2, 3.8), mi=0)
    mb.box((0, -2, 4.4), (1.6, 3.0, 1.2), mi=1)  # radiator hood
    mb.cyl((0.6, 3.0, 3.8), 0.3, 3.2, 10, mi=1)   # exhaust stack
    mb.box((1.51, 0, 1.6), (0.02, 11.6, 2.4), mi=2)
    ob = mb.build('genset_proto', [M['genset'], M['galv'], M['dark']])
    bpy.context.scene.collection.objects.unlink(ob)
    return ob.data


def instance(me, name, loc, rz=0.0, scale=1.0):
    ob = bpy.data.objects.new(name, me)
    ob.location = loc; ob.rotation_euler = (0, 0, rz); ob.scale = (scale, scale, scale)
    return link(ob)


def hall_mesh(M):
    """One data hall (centred on x = 0) with facade detail: structural pilasters, concrete plinth, flashing line,
    louvre banks, personnel doors with hoods, downpipes, a three-bay loading dock and an entrance block on the
    south gable, pipe rack on the east side. Built once and instanced for every hall (bevel applied)."""
    mb = MB()     # 0 wall, 1 roof, 2 dark, 3 galv, 4 dark, 5 plinth, 6 louvre, 7 shutter
    W2 = HALL_W / 2
    mb.box((0, 0, HALL_H / 2), (HALL_W, HALL_L, HALL_H), mi=0)
    mb.box((0, 0, HALL_H + 0.05), (HALL_W - 1.2, HALL_L - 1.2, 0.1), mi=1)
    for sgn in (-1, 1):
        mb.box((sgn * (W2 - 0.3), 0, HALL_H + 0.6), (0.6, HALL_L, 1.2), mi=0)
        mb.box((0, sgn * (HALL_L / 2 - 0.3), HALL_H + 0.6), (HALL_W, 0.6, 1.2), mi=0)
        # parapet coping (metal cap, catches the low sun)
        mb.box((sgn * (W2 - 0.3), 0, HALL_H + 1.25), (0.8, HALL_L + 0.2, 0.12), mi=3)
        mb.box((0, sgn * (HALL_L / 2 - 0.3), HALL_H + 1.25), (HALL_W + 0.2, 0.8, 0.12), mi=3)
    for j in range(4):
        mb.box((0, -75 + j * 50, HALL_H + 2.2), (8.0, 22.0, 4.4), mi=0)
    # ---- long walls: 10 m structural bays
    bays = np.arange(-HALL_L / 2, HALL_L / 2 + 0.1, 10.0)
    for sgn in (-1, 1):
        xo = sgn * W2
        # concrete plinth and the mid-height flashing line
        mb.box((xo + sgn * 0.08, 0, 0.55), (0.16, HALL_L + 0.3, 1.1), mi=5)
        mb.box((xo + sgn * 0.05, 0, 7.0), (0.1, HALL_L, 0.18), mi=3)
        for k, y in enumerate(bays):
            yy = float(np.clip(y, -HALL_L / 2 + 0.35, HALL_L / 2 - 0.35))
            mb.box((xo + sgn * 0.2, yy, 6.3), (0.4, 0.7, 12.6), mi=0)                 # pilaster
            mb.box((xo + sgn * 0.22, yy, 12.66), (0.5, 0.8, 0.12), mi=3)               # pilaster cap
            if k % 2 == 0 and 0 < k < len(bays) - 1:
                mb.cyl((xo + sgn * 0.18, yy + 0.65, 0.2), 0.11, HALL_H - 0.4, 8, mi=3)   # downpipe
        for k in range(len(bays) - 1):
            yc = float(bays[k] + 5.0)
            # high intake louvres in two of every three bays, big low louvre banks every fifth bay
            if k % 3 != 1:
                mb.box((xo + sgn * 0.06, yc, HALL_H - 3.2), (0.12, 8.4, 2.2), mi=6)
                mb.box((xo + sgn * 0.1, yc, HALL_H - 2.0), (0.2, 8.6, 0.14), mi=3)      # louvre head flashing
            if k % 5 == 2:
                mb.box((xo + sgn * 0.06, yc, 4.6), (0.12, 8.4, 4.4), mi=6)
                mb.box((xo + sgn * 0.1, yc, 6.9), (0.2, 8.6, 0.14), mi=3)
            if k in (3, 8, 12, 16):
                dy = yc - 2.0
                mb.box((xo + sgn * 0.06, dy, 1.35), (0.12, 1.3, 2.5), mi=2)              # door leaf (dark)
                mb.box((xo + sgn * 0.09, dy, 2.68), (0.18, 1.6, 0.16), mi=3)             # frame head
                for e in (-0.72, 0.72):
                    mb.box((xo + sgn * 0.09, dy + e, 1.35), (0.18, 0.12, 2.6), mi=3)     # frame jambs
                mb.box((xo + sgn * 0.6, dy, 3.0), (1.2, 2.2, 0.12), mi=3)                # weather hood
                mb.box((xo + sgn * 0.9, dy, 0.08), (1.8, 2.4, 0.16), mi=5)               # step / landing
            if k in (6, 14):
                # wall-mounted condenser / transformer cabinets at ground level
                mb.box((xo + sgn * 0.6, yc + 1.0, 1.2), (1.2, 3.0, 2.4), mi=3)
                mb.box((xo + sgn * 1.21, yc + 1.0, 1.2), (0.02, 2.6, 1.8), mi=6)
    # ---- south gable (camera side): pilasters, entrance block, three-bay loading dock, high louvres
    ys = -HALL_L / 2
    mb.box((0, ys - 0.08, 0.55), (HALL_W + 0.3, 0.16, 1.1), mi=5)
    mb.box((0, ys - 0.05, 7.0), (HALL_W, 0.1, 0.18), mi=3)
    for gx in (-20.0, -10.0, 0.0, 10.0, 20.0):
        gxx = float(np.clip(gx, -W2 + 0.35, W2 - 0.35))
        mb.box((gxx, ys - 0.2, 6.3), (0.7, 0.4, 12.6), mi=0)
    for gx in (-15.0, 15.0):
        mb.box((gx, ys - 0.06, 9.4), (7.6, 0.12, 2.0), mi=6)
    mb.box((-8, ys - 4, 3.2), (16, 8, 6.4), mi=0)                        # entrance block
    mb.box((-8, ys - 4, 6.5), (16.3, 8.3, 0.2), mi=3)
    mb.box((-8, ys - 9.5, 6.6), (18, 3.5, 0.35), mi=3)                   # entrance canopy
    for cx in (-16.0, 0.0):
        mb.box((cx, ys - 10.9, 3.3), (0.25, 0.25, 6.6), mi=3)             # canopy columns
    mb.box((-8, ys - 8.06, 1.4), (5.0, 0.1, 2.8), mi=2)                  # glazed entrance doors (dark)
    mb.box((-8, ys - 8.1, 2.9), (5.4, 0.12, 0.2), mi=3)
    for dx in (5.5, 10.5, 15.5):                                          # loading dock bays (dock height 1.2 m)
        mb.box((dx, ys - 0.1, 3.4), (3.6, 0.12, 4.4), mi=7)               # roller shutter
        mb.box((dx, ys - 0.35, 5.75), (4.4, 0.6, 0.5), mi=2)              # shelter head pad
        for e in (-2.0, 2.0):
            mb.box((dx + e, ys - 0.35, 3.4), (0.4, 0.6, 4.6), mi=2)       # shelter side pads
        for e in (-1.2, 1.2):
            mb.box((dx + e, ys - 0.25, 1.0), (0.35, 0.3, 0.5), mi=4)      # dock bumpers
        mb.box((dx, ys - 1.2, 1.15), (3.0, 2.2, 0.1), mi=3)               # dock leveller lip
    mb.box((10.5, ys - 2.4, 6.6), (16.5, 4.8, 0.25), mi=3)                # dock canopy
    mb.box((10.5, ys - 3.0, 0.6), (16.5, 6.0, 1.2), mi=5)                 # raised dock slab
    for cx in (2.6, 18.4):
        mb.box((cx, ys - 4.6, 3.3), (0.22, 0.22, 6.6), mi=3)
    # ---- north gable: plinth, flashing, louvres (seen only in passing)
    yn = HALL_L / 2
    mb.box((0, yn + 0.08, 0.55), (HALL_W + 0.3, 0.16, 1.1), mi=5)
    for gx in (-12.0, 0.0, 12.0):
        mb.box((gx, yn + 0.06, 9.4), (9.0, 0.12, 2.0), mi=6)
    # cable / pipe rack along the east side
    for j in range(14):
        y = -91 + j * 14
        mb.box((W2 + 2.5, y, 3.5), (0.3, 0.3, 7.0), mi=3)
    mb.box((W2 + 2.5, 0, 7.1), (2.2, HALL_L - 10, 0.5), mi=3)
    for dz in (6.5, 7.6):
        mb.beam((W2 + 1.9, -HALL_L / 2 + 5, dz), (W2 + 1.9, HALL_L / 2 - 5, dz), 0.35, mi=3)
    ob = mb.build('hall_proto', [M['wall'], M['roof'], M['dark'], M['galv'], M['dark'], M['plinth'], M['louvre'],
                                 M['shutter']])
    add_bevel(ob, 0.06, 1)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    bpy.data.objects.remove(ob)
    return me


def build_halls(M):
    chil = chiller_mesh(M)
    gen = generator_mesh(M)
    hme = hall_mesh(M)
    for i, hx in enumerate(HALL_X):
        instance(hme, f'hall{i}', (hx, 0.0, 0.0))
        # LED strips (cyan) just under the parapet coping, azure over the entrance
        led = MB()
        z = HALL_H - 0.6
        led.box((hx, HALL_Y0 - 0.06, z), (HALL_W - 1.0, 0.12, 0.22))
        led.box((hx, HALL_Y1 + 0.06, z), (HALL_W - 1.0, 0.12, 0.22))
        led.box((hx - HALL_W / 2 - 0.06, 0, z), (0.12, HALL_L - 1.0, 0.22))
        led.box((hx + HALL_W / 2 + 0.06, 0, z), (0.12, HALL_L - 1.0, 0.22))
        led.build(f'hall{i}_led', [M['led_cyan']])
        az = MB()
        az.box((hx - 8, HALL_Y0 - 11.3, 6.45), (17, 0.15, 0.12))
        az.box((hx - 8, HALL_Y0 - 8.06, 4.2), (6.0, 0.08, 0.6))
        az.build(f'hall{i}_azure', [M['led_azure']])
        # aviation / obstruction lights on the corners (steady warm white)
        av = MB()
        for sx in (-1, 1):
            for sy in (-1, 1):
                av.cyl((hx + sx * (HALL_W / 2 - 0.4), sy * (HALL_L / 2 - 0.4), HALL_H + 1.2), 0.25, 0.4, 8)
        av.build(f'hall{i}_av', [M['avlight']])
        # wall packs over the doors and on the gable, lit soffits under door hoods and canopies
        wp = MB()
        for sgn in (-1, 1):
            xo = hx + sgn * HALL_W / 2
            for k in (3, 8, 12, 16):
                dy = -HALL_L / 2 + 10.0 * k + 3.0
                wp.box((xo + sgn * 0.65, dy, 2.93), (1.0, 1.9, 0.03))           # hood soffit
                wp.box((xo + sgn * 0.12, dy, 3.4), (0.22, 0.45, 0.3))            # wall pack over the door
            for y in np.arange(-HALL_L / 2 + 20.0, HALL_L / 2, 30.0):
                wp.box((xo + sgn * 0.47, y, 6.0), (0.22, 0.4, 0.3))             # wall packs on pilasters
        ys = HALL_Y0
        wp.box((hx + 10.5, ys - 2.4, 6.46), (15.5, 4.2, 0.03))                   # dock canopy soffit
        wp.box((hx - 8, ys - 9.5, 6.41), (17.0, 3.0, 0.03))                      # entrance canopy soffit
        for gx in (-20.0, -10.0, 0.0, 10.0, 20.0):
            wp.box((hx + gx, ys - 0.47, 8.0), (0.4, 0.22, 0.3))
        wp.build(f'hall{i}_wallpacks', [M['wallpack']])
        for (lx, ly, lz, pw) in ((hx + 10.5, ys - 3.0, 6.2, 650.0), (hx - 8.0, ys - 9.0, 6.2, 500.0)):
            ld = bpy.data.lights.new(f'hall{i}_wash{lx:.0f}', 'SPOT')
            ld.energy = pw; ld.color = (1.0, 0.80, 0.60); ld.spot_size = math.radians(150); ld.spot_blend = 0.8
            ld.shadow_soft_size = 1.2
            lo = bpy.data.objects.new(ld.name, ld); lo.location = (lx, ly, lz); link(lo)
        # chillers: two rows of 15 on the roof
        for r, dx in enumerate((-12.5, 12.5)):
            for j in range(15):
                y = -88 + j * 12.6
                instance(chil, f'ch{i}_{r}_{j}', (hx + dx, y, HALL_H + 0.1))
        # generator yard along the east side (12 gensets per hall)
        for j in range(12):
            instance(gen, f'gen{i}_{j}', (hx + HALL_W / 2 + 9, -84 + j * 15.3, 0.12))


def build_campus_extras(M):
    mb = MB()
    # admin / operations building with glazing, near the west gate
    mb.box((-520, -140, 6), (70, 26, 12), mi=0)
    mb.box((-520, -140, 12.3), (68, 24, 0.6), mi=1)
    ob = mb.build('admin', [M['wall'], M['roof']])
    add_bevel(ob, 0.12, 2)
    g = MB()
    for z in (2.0, 6.0, 9.6):
        g.box((-520, -153.05, z), (66, 0.1, 2.6))
    g.build('admin_glass', [M['office_glass']])
    # water / fuel tanks east of the halls
    t = MB()
    for j, (x, y, r, h) in enumerate([(262, -70, 9, 11), (262, -40, 9, 11), (262, -10, 9, 11), (282, -55, 5, 13)]):
        t.cyl((x, y, 0), r, h, 40)
    ob = t.build('tanks', [M['tank']], smooth=True)
    # security light poles around the ring roads (amber heads)
    poles = MB(); heads = MB()
    for x in np.arange(-560, 290, 45.0):
        for y in (HALL_Y0 - 46.5, HALL_Y1 + 36.5):
            poles.cyl((x, y, 0), 0.14, 11.0, 6)
            heads.box((x, y, 11.1), (0.9, 0.45, 0.22))
    poles.build('light_poles', [M['galv']])
    heads.build('light_heads', [M['led_amber']])
    # perimeter fence: posts + semi-transparent mesh + top wire
    x0, y0, x1, y1 = CAMPUS
    x0 += 8; y0 += 8; x1 -= 8; y1 -= 8
    posts = MB(); fab = MB()
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    for (ax, ay), (bx, by) in zip(corners[:-1], corners[1:]):
        L = math.hypot(bx - ax, by - ay); k = int(L / 3.0)
        for j in range(k):
            px = ax + (bx - ax) * j / k; py = ay + (by - ay) * j / k
            posts.box((px, py, 1.4), (0.08, 0.08, 2.8))
        fab.box(((ax + bx) / 2, (ay + by) / 2, 1.3), (abs(bx - ax) + 0.02, abs(by - ay) + 0.02, 2.5))
    posts.build('fence_posts', [M['galv']])
    f = fab.build('fence_mesh', [M['fence']])
    # inverter skids + met mast in the solar field handled by build_solar
    return ob


def _prism(mb, prof, mis, cap_mi):
    """Extrude a side profile [(y, z, half_width), ...] (counter-clockwise seen from +x) across x.
    mis[k] = material of the strip between point k and k+1; cap_mi = material of the two side faces."""
    n = len(prof)
    L = [(-hw, y, z) for (y, z, hw) in prof]
    R = [(hw, y, z) for (y, z, hw) in prof]
    faces = [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
    fm = [cap_mi, cap_mi]
    for k in range(n):
        k1 = (k + 1) % n
        faces.append((k, k1, n + k1, n + k))
        fm.append(mis[k])
    base = mb.n
    mb.v.append(np.asarray(L + R, float))
    for f, m in zip(faces, fm):
        mb.f.append([i + base for i in f]); mb.mi.append(m)
    mb.n += 2 * n


def _wheel(mb, x, y, r, w, n=14):
    """Tyre (cylinder along x) with an inset alloy rim face on the outer side."""
    ang = np.linspace(0, TAU, n, endpoint=False)
    for (xa, xb, rr, mi) in ((x - w / 2, x + w / 2, r, 2), ):
        ring_a = [(xa, y + rr * math.cos(a), r + rr * math.sin(a)) for a in ang]
        ring_b = [(xb, y + rr * math.cos(a), r + rr * math.sin(a)) for a in ang]
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        faces += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        mb._add(ring_a + ring_b, faces, mi)
    so = 1 if x > 0 else -1
    xr = x + so * (w / 2 + 0.005)
    rim = [(xr, y + 0.62 * r * math.cos(a), r + 0.62 * r * math.sin(a)) for a in ang]
    mb._add(rim, [tuple(range(n)) if so > 0 else tuple(range(n - 1, -1, -1))], 3)


CAR_TYPES = {
    # body profile (y, z, half width), cabin profile, wheel radius, axle y, length
    'sedan': ([(-2.40, 0.30, 0.88), (2.40, 0.30, 0.88), (2.44, 0.62, 0.86), (2.20, 0.82, 0.90), (1.00, 0.92, 0.92),
               (-1.60, 0.95, 0.92), (-2.32, 0.90, 0.88), (-2.44, 0.62, 0.86)],
              [(-1.55, 0.93, 0.86), (1.00, 0.91, 0.86), (0.05, 1.43, 0.70), (-1.00, 1.44, 0.70)], 0.33, 1.42),
    'suv': ([(-2.45, 0.42, 0.95), (2.45, 0.42, 0.95), (2.50, 0.78, 0.94), (2.30, 1.02, 0.96), (1.30, 1.10, 0.97),
             (-2.40, 1.12, 0.97), (-2.50, 0.78, 0.95)],
            [(-2.38, 1.10, 0.92), (1.30, 1.08, 0.92), (0.55, 1.82, 0.82), (-2.28, 1.85, 0.83)], 0.39, 1.48),
    'pickup': ([(-2.65, 0.45, 0.94), (2.65, 0.45, 0.94), (2.70, 0.80, 0.93), (2.48, 1.04, 0.95), (1.40, 1.10, 0.95),
                (-2.62, 1.10, 0.95), (-2.70, 0.80, 0.94)],
               [(-0.62, 1.08, 0.90), (1.40, 1.08, 0.90), (0.78, 1.82, 0.80), (-0.56, 1.84, 0.82)], 0.39, 1.62),
    'hatch': ([(-2.08, 0.30, 0.86), (2.08, 0.30, 0.86), (2.12, 0.62, 0.84), (1.95, 0.82, 0.87), (0.90, 0.92, 0.88),
               (-2.02, 0.96, 0.88), (-2.12, 0.62, 0.86)],
              [(-2.02, 0.94, 0.84), (0.90, 0.91, 0.84), (-0.10, 1.46, 0.70), (-1.85, 1.47, 0.72)], 0.31, 1.30),
    'van': ([(-2.70, 0.40, 0.98), (2.70, 0.40, 0.98), (2.74, 0.82, 0.97), (2.50, 1.10, 0.98), (1.90, 1.15, 0.99),
             (-2.70, 1.15, 0.99)],
            [(-2.70, 1.13, 0.97), (1.90, 1.13, 0.97), (1.30, 2.26, 0.93), (-2.66, 2.30, 0.95)], 0.36, 1.75),
}


CAR_SHADOW = {}


def car_mesh(M, kind):
    """A parked car at real scale, length along +y (nose at +y): shaped body, glass cabin with tumblehome,
    roof panel, four tyres with alloy faces, bumpers, lamps, mirrors. mi: 0 paint (object colour), 1 glass,
    2 tyre, 3 rim, 4 black trim, 5 head lamp lens, 6 tail lamp lens."""
    body, cab, r, ax = CAR_TYPES[kind]
    mb = MB()
    nb = len(body)
    _prism(mb, body, [4] + [0] * (nb - 1), 0)
    _prism(mb, cab, [0, 1, 0, 1], 1)
    # roof skin over the glass house so the pillars / roof read as paint from above
    (ry0, rz0, rw0), (ry1, rz1, rw1) = cab[3], cab[2]
    mb.box((0, (ry0 + ry1) / 2, max(rz0, rz1) + 0.015), (2 * min(rw0, rw1) + 0.04, abs(ry1 - ry0) + 0.12, 0.04), mi=0)
    yF = max(p[0] for p in body); yR = min(p[0] for p in body); hw = max(p[2] for p in body)
    zb = min(p[1] for p in body)
    # bumpers / sills (black plastic), lamps, mirrors
    mb.box((0, yF + 0.04, zb + 0.14), (2 * hw - 0.1, 0.12, 0.22), mi=4)
    mb.box((0, yR - 0.04, zb + 0.14), (2 * hw - 0.1, 0.12, 0.22), mi=4)
    for s in (-1, 1):
        mb.box((s * (hw + 0.01), 0.0, zb + 0.06), (0.04, (yF - yR) - 2.2 * r - 0.4, 0.12), mi=4)
        zl = [p[1] for p in body if p[0] >= yF - 0.06]
        mb.box((s * (hw - 0.22), yF + 0.005, max(zl) - 0.1), (0.42, 0.04, 0.12), mi=5)
        zr = [p[1] for p in body if p[0] <= yR + 0.06]
        mb.box((s * (hw - 0.18), yR - 0.005, max(zr) - 0.12), (0.34, 0.04, 0.14), mi=6)
        my = cab[1][0] - 0.15
        mb.box((s * (hw + 0.1), my, cab[1][1] + 0.12), (0.18, 0.1, 0.12), mi=0)
    for s in (-1, 1):
        for yy in (ax, -ax if kind != 'van' else -ax - 0.1):
            _wheel(mb, s * (hw - 0.115), yy, r, 0.25)
    if kind == 'pickup':
        # open load bed: dark liner floor, side walls and tailgate in body colour
        mb.box((0, -1.62, 1.115), (1.62, 1.9, 0.03), mi=4)
        for s in (-1, 1):
            mb.box((s * 0.88, -1.62, 1.26), (0.12, 2.0, 0.32), mi=0)
        mb.box((0, -2.58, 1.26), (1.88, 0.1, 0.32), mi=0)
        mb.box((0, -0.66, 1.26), (1.88, 0.1, 0.32), mi=0)
    if kind == 'suv':
        for s in (-1, 1):
            mb.box((s * 0.66, -0.9, 1.89), (0.05, 2.4, 0.05), mi=4)          # roof rails
    ob = mb.build('car_' + kind, [M['car_paint'], M['car_glass'], M['tyre'], M['rim'], M['trim'], M['lens_head'],
                                  M['lens_tail']])
    # soft contact shadow plate (separate mesh, instanced with the car)
    yF0 = max(p[0] for p in body); yR0 = min(p[0] for p in body); hw0 = max(p[2] for p in body)
    V = []; AO = []
    for (a, b, v) in ((hw0 - 0.1, 0.0, 1.0), (hw0 + 0.55, 0.65, 0.0)):
        V += [(-a, yR0 + 0.1 - b, 0.004), (a, yR0 + 0.1 - b, 0.004), (a, yF0 - 0.1 + b, 0.004), (-a, yF0 - 0.1 + b, 0.004)]
        AO += [v] * 4
    F = [(0, 1, 2, 3), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)]
    sh = mesh_object('carsh_' + kind, V, F, [M['car_contact']], attrs={'ao': AO})
    CAR_SHADOW[kind] = sh.data
    bpy.data.objects.remove(sh)
    add_bevel(ob, 0.03, 1)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    bpy.data.objects.remove(ob)
    return me


CAR_PAINTS = [   # (sRGB, weight): a Gulf car park is mostly white / silver / black SUVs, with a few muted colours
    ((232, 232, 228), 26), ((218, 214, 202), 8), ((170, 172, 176), 14), ((104, 106, 110), 10), ((22, 23, 25), 14),
    ((190, 172, 138), 8), ((40, 54, 82), 5), ((96, 34, 34), 3), ((96, 96, 74), 3), ((122, 98, 72), 5),
    ((150, 152, 150), 4)]


def build_vehicles(M):
    rng = np.random.default_rng(7)
    kinds = ['suv', 'suv', 'sedan', 'pickup', 'hatch', 'suv', 'sedan', 'van']
    protos = {k: car_mesh(M, k) for k in set(kinds)}
    w = np.array([c[1] for c in CAR_PAINTS], float); w /= w.sum()
    rc = np.random.default_rng(1207)

    def place(k, x, y, rz, kind=None):
        kind = kind or kinds[int(rc.integers(0, len(kinds)))]
        ob = instance(protos[kind], f'car{k}', (x, y, 0.185), rz)
        instance(CAR_SHADOW[kind], f'carsh{k}', (x, y, 0.185), rz)
        col = CAR_PAINTS[int(rc.choice(len(CAR_PAINTS), p=w))][0]
        ob.color = lin(*col)
        return ob

    # car park (-565..-475, -225..-175): five rows of 90-degree bays (2.7 m x 5.5 m), 7 m aisles, painted lines
    lines = MB()
    rows = [(-215.75, 0.0), (-210.25, math.pi), (-196.75, 0.0), (-191.25, math.pi), (-179.0, 0.0)]
    xs = np.arange(-561.0, -478.0, 2.7)
    k = 0
    for ri, (yr, rz) in enumerate(rows):
        for j, x in enumerate(xs):
            lines.box((x - 1.35, yr, 0.185), (0.12, 5.0, 0.02))
            occ = 0.78 if ri < 2 else 0.6            # rows nearest the building fill first
            if rc.random() < occ:
                jitter = (rc.random() - 0.5) * 0.3
                place(k, x + jitter, yr + (rc.random() - 0.5) * 0.4, rz + (rc.random() - 0.5) * 0.05)
                k += 1
        lines.box((xs[-1] + 1.35, yr, 0.185), (0.12, 5.0, 0.02))
    lines.build('parking_lines', [M['line_paint']])
    # vehicles on the campus roads
    spots = [(-153.5, -180, 0.0), (-145.4, -60, math.pi), (HALL_X[2] - 9.5, 70, 0.0), (-470, -205, 0.0),
             (HALL_X[4] + 6, HALL_Y0 - 16, 0.4), (-210, HALL_Y1 + 30, math.pi / 2)]
    for (x, y, rz), kind in zip(spots, ['pickup', 'suv', 'van', 'suv', 'pickup', 'sedan']):
        place(k, x, y, rz, kind); k += 1
    return k


# ---------------------------------------------------------------- transmission
def pylon_mesh(M):
    """Double-circuit lattice tower, 44 m, with insulator strings. Returns mesh and local attachment points."""
    mb = MB()
    w = 0.22
    lv = [0.0, 5.0, 10.0, 15.0, 19.5, 23.5, 27.0, 31.5, 36.0, 40.0]

    def half(z):
        if z <= 27.0:
            return 4.6 + (1.35 - 4.6) * (z / 27.0)
        return 1.35 + (1.0 - 1.35) * ((z - 27.0) / 13.0)

    C = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for a, b in zip(lv[:-1], lv[1:]):
        ha, hb = half(a), half(b)
        for k in range(4):
            sx, sy = C[k]; tx, ty = C[(k + 1) % 4]
            mb.beam((sx * ha, sy * ha, a), (sx * hb, sy * hb, b), w * 1.4)          # leg
            mb.beam((sx * ha, sy * ha, a), (tx * hb, ty * hb, b), w * 0.7)          # X bracing
            mb.beam((tx * ha, ty * ha, a), (sx * hb, sy * hb, b), w * 0.7)
            mb.beam((sx * hb, sy * hb, b), (tx * hb, ty * hb, b), w * 0.8)          # horizontal
    # peak with earth-wire arm
    mb.beam((-1.0, 0, 40.0), (0, 0, 44.5), w); mb.beam((1.0, 0, 40.0), (0, 0, 44.5), w)
    mb.beam((-3.5, 0, 44.0), (3.5, 0, 44.0), w)
    attach = []
    for z, span in ((27.0, 9.5), (31.5, 7.5), (36.0, 9.5)):
        hz = half(z)
        for sgn in (-1, 1):
            tip = (sgn * span, 0.0, z)
            for yy in (-hz, hz):
                mb.beam((sgn * hz, yy, z), tip, w * 0.9)
                mb.beam((sgn * hz, yy, z + 2.4), tip, w * 0.7)
            mb.beam((sgn * hz, -hz, z + 2.4), (sgn * hz, hz, z + 2.4), w * 0.6)
            # insulator string (porcelain discs) hanging 3.6 m
            for q in range(14):
                mb.cyl((tip[0], 0, z - 0.4 - q * 0.23), 0.14, 0.06, 10, mi=1)
            mb.cyl((tip[0], 0, z - 3.6), 0.03, 3.4, 6, mi=0)
            attach.append((tip[0], 0.0, z - 3.6))
    attach.append((3.5, 0.0, 44.0)); attach.append((-3.5, 0.0, 44.0))
    ob = mb.build('pylon_proto', [M['galv'], M['porcelain']])
    bpy.context.scene.collection.objects.unlink(ob)
    return ob.data, attach


def resample_route(route, spacing):
    seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(route[:-1], route[1:])]
    total = sum(seg)
    n = max(1, int(round(total / spacing)))
    pts = []
    for k in range(n + 1):
        s = total * k / n
        acc = 0.0
        for (a, b), L in zip(zip(route[:-1], route[1:]), seg):
            if s <= acc + L + 1e-6:
                t = (s - acc) / L
                pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                break
            acc += L
    return pts


def wire_tube(points, radius, s0=0.0, sides=5):
    """Tube mesh along a polyline, with per-vertex 's' = metres along the route."""
    P = np.asarray(points, float)
    d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
    up = np.array([0, 0, 1.0])
    x = np.cross(d, up); x /= np.linalg.norm(x, axis=1)[:, None]; y = np.cross(d, x)
    ang = np.linspace(0, TAU, sides, endpoint=False)
    V = (P[:, None, :] + radius * (np.cos(ang)[None, :, None] * x[:, None, :] + np.sin(ang)[None, :, None] * y[:, None, :]))
    V = V.reshape(-1, 3)
    m = len(P)
    F = []
    for i in range(m - 1):
        for j in range(sides):
            a = i * sides + j; b = i * sides + (j + 1) % sides
            F.append((a, b, b + sides, a + sides))
    seglen = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    s = np.repeat(seglen + s0, sides)
    return V, np.array(F), s


def catenary(a, b, sag, n=24):
    a = np.asarray(a, float); b = np.asarray(b, float)
    t = np.linspace(0, 1, n)
    P = a[None, :] + (b - a)[None, :] * t[:, None]
    P[:, 2] -= sag * 4 * t * (1 - t)
    return P


class WireSet:
    def __init__(self):
        self.V = []; self.F = []; self.S = []; self.n = 0

    def add(self, pts, radius, s0):
        V, F, S = wire_tube(pts, radius, s0)
        self.V.append(V); self.F.append(F + self.n); self.S.append(S); self.n += len(V)

    def build(self, name, mat):
        return mesh_object(name, np.vstack(self.V), np.vstack(self.F), [mat], smooth=True,
                           attrs={'s': np.concatenate(self.S)})


def build_lines(M):
    pmesh, attach = pylon_mesh(M)
    ws = WireSet()      # phase conductors with pulses
    es = WireSet()      # earth wires (no pulses)
    for li, (route, spacing) in enumerate(((HV1, 400.0), (HV2, 420.0))):
        pts = resample_route(route, spacing)
        towers = []
        for k, (x, y) in enumerate(pts[:-1]):
            a = pts[max(0, k - 1)]; b = pts[min(len(pts) - 1, k + 1)]
            ang = math.atan2(b[1] - a[1], b[0] - a[0])  # line direction
            rz = ang - math.pi / 2                        # arms (local X) across the line
            z = th1(x, y)
            ob = instance(pmesh, f'pylon{li}_{k}', (x, y, z - 0.5), rz)
            R = Matrix.Rotation(rz, 3, 'Z')
            towers.append([Vector((x, y, z - 0.5)) + R @ Vector(p) for p in attach])
        # terminal gantry at the substation edge
        ex, ey = pts[-1]
        gz = 0.0
        ang = math.atan2(ey - pts[-2][1], ex - pts[-2][0]); R = Matrix.Rotation(ang - math.pi / 2, 3, 'Z')
        gant = [Vector((ex, ey, gz)) + R @ Vector((sx, 0, 18.0)) for sx in (-9.5, -6.0, -2.5, 2.5, 6.0, 9.5)]
        gant += [Vector((ex, ey, gz)) + R @ Vector((sx, 0, 22.0)) for sx in (4.0, -4.0)]
        towers.append(gant)
        # pulses travel from the horizon into the substation: s measured from the far end
        order = [0, 1, 2, 3, 4, 5]
        s_acc = 0.0
        for k in range(len(towers) - 1):
            A = towers[k]; B = towers[k + 1]
            span = (A[0] - B[0]).length
            for c in range(6):
                P = catenary(A[order[c]], B[order[c]], 0.022 * span, 28)
                ws.add(P, 0.11, s_acc)
            for c in (6, 7):
                es.add(catenary(A[c], B[c], 0.018 * span, 20), 0.06, 0.0)
            s_acc += span
    ws.build('hv_conductors', M['cond_hv'])
    es.build('earth_wires', M['cond_plain'])


def hframe_mesh(M):
    mb = MB()
    for sx in (-2.4, 2.4):
        mb.cyl((sx, 0, 0), 0.22, 17.0, 10, r2=0.16)
    mb.beam((-4.2, 0, 15.5), (4.2, 0, 15.5), 0.35, h=0.45)
    mb.beam((-2.4, 0, 9.0), (2.4, 0, 14.8), 0.12); mb.beam((2.4, 0, 9.0), (-2.4, 0, 14.8), 0.12)
    for sx in (-3.4, 0.0, 3.4):
        mb.cyl((sx, 0, 15.7), 0.12, 1.3, 8, mi=1)
    ob = mb.build('hframe_proto', [M['galv'], M['porcelain']])
    bpy.context.scene.collection.objects.unlink(ob)
    return ob.data, [(-3.4, 0, 17.0), (0, 0, 17.0), (3.4, 0, 17.0)]


def build_feeders(M):
    """Overhead feeder: substation -> along the south apron -> tap into each hall gable. Gold pulses ride it."""
    hm, att = hframe_mesh(M)
    ws = WireSet()
    yF = HALL_Y0 - 55.0
    poles = [(-430.0, -40.0), (-430.0, yF)] + [(hx, yF) for hx in HALL_X]
    tw = []
    for k, (x, y) in enumerate(poles):
        a = poles[max(0, k - 1)]; b = poles[min(len(poles) - 1, k + 1)]
        ang = math.atan2(b[1] - a[1], b[0] - a[0]); rz = ang - math.pi / 2
        if k == 1:
            rz = math.radians(-45) - math.pi / 2 + math.pi / 2
        instance(hm, f'hframe{k}', (x, y, 0.0), rz)
        R = Matrix.Rotation(rz, 3, 'Z')
        tw.append([Vector((x, y, 0.0)) + R @ Vector(p) for p in att])
    s_acc = 0.0
    s_at = [0.0]
    for k in range(len(tw) - 1):
        span = (tw[k][1] - tw[k + 1][1]).length
        for c in range(3):
            ws.add(catenary(tw[k][c], tw[k + 1][c], 0.02 * span, 24), 0.09, s_acc)
        s_acc += span; s_at.append(s_acc)
    # taps: from each hall pole up to the gable top of that hall (drop into the hall)
    for i, hx in enumerate(HALL_X):
        k = 2 + i
        for c in range(3):
            end = Vector((hx - 6 + c * 6, HALL_Y0 - 0.5, HALL_H - 1.6))
            ws.add(catenary(tw[k][c], end, 0.8, 16), 0.08, s_at[k])
    # solar collector line: inverter station -> substation, on H-frames along the solar road
    sp = resample_route([(292.0, 330.0), (262.0, 172.0), (-385.0, 172.0), (-440.0, 104.0)], 72.0)
    tw2 = []
    for k, (x, y) in enumerate(sp):
        a = sp[max(0, k - 1)]; b = sp[min(len(sp) - 1, k + 1)]
        rz = math.atan2(b[1] - a[1], b[0] - a[0]) - math.pi / 2
        instance(hm, f'hframe_s{k}', (x, y, 0.0), rz)
        R = Matrix.Rotation(rz, 3, 'Z')
        tw2.append([Vector((x, y, 0.0)) + R @ Vector(p) for p in att])
    s2 = 0.0
    for k in range(len(tw2) - 1):
        span = (tw2[k][1] - tw2[k + 1][1]).length
        for c in range(3):
            ws.add(catenary(tw2[k][c], tw2[k + 1][c], 0.02 * span, 20), 0.09, s2 - 900.0)
        s2 += span
    ws.build('feeders', M['cond_mv'])


def build_substation(M):
    x0, y0, x1, y1 = SUB
    mb = MB()       # 0 galv, 1 porcelain, 2 transformer paint, 3 concrete, 4 dark
    # transformers with radiator banks, conservators, bushings, fire walls
    for k in range(4):
        cx = x0 + 30 + k * 36; cy = y0 + 30
        mb.box((cx, cy, 0.6), (14, 10, 1.2), mi=3)                # plinth
        mb.box((cx, cy, 4.2), (9, 5.4, 6.0), mi=2)                # tank
        for j in range(9):                                        # radiator fins both sides
            mb.box((cx - 3.6 + j * 0.9, cy - 3.6, 3.8), (0.25, 1.6, 4.4), mi=2)
            mb.box((cx - 3.6 + j * 0.9, cy + 3.6, 3.8), (0.25, 1.6, 4.4), mi=2)
        mb.beam((cx - 3, cy + 1.8, 8.4), (cx + 3, cy + 1.8, 8.4), 1.1, mi=2)   # conservator
        for j in range(3):
            mb.cyl((cx - 2.6 + j * 2.6, cy - 1.0, 7.2), 0.32, 3.6, 10, mi=1, r2=0.18)
            mb.cyl((cx - 2.0 + j * 2.0, cy + 1.2, 7.2), 0.22, 1.6, 10, mi=1)
        if k < 3:
            mb.box((cx + 18, cy, 4.5), (0.5, 14, 9.0), mi=3)      # fire wall
    # bus gantries: lattice-like columns and beams
    for gy in (y0 + 62, y0 + 112, y0 + 158):
        cols = np.arange(x0 + 14, x1 - 8, 26.0)
        for cx in cols:
            mb.box((cx, gy, 9.0), (0.9, 0.9, 18.0), mi=0)
            for z in np.arange(1.5, 18, 2.2):
                mb.beam((cx - 0.45, gy - 0.45, z), (cx + 0.45, gy + 0.45, z + 2.0), 0.08, mi=0)
        mb.box(((cols[0] + cols[-1]) / 2, gy, 17.6), (cols[-1] - cols[0] + 1.0, 1.0, 0.9), mi=0)
        # tubular busbars on post insulators, disconnectors, breakers
        for bx in np.arange(x0 + 10, x1 - 6, 8.0):
            for ph in (-3.0, 0.0, 3.0):
                mb.box((bx, gy - 14 + ph, 1.5), (0.35, 0.35, 3.0), mi=0)
                mb.cyl((bx, gy - 14 + ph, 3.0), 0.18, 2.4, 10, mi=1)
        for ph in (-3.0, 0.0, 3.0):
            mb.beam((x0 + 10, gy - 14 + ph, 5.5), (x1 - 8, gy - 14 + ph, 5.5), 0.22, mi=0)
        for bx in np.arange(x0 + 20, x1 - 10, 26.0):
            for ph in (-3.0, 0.0, 3.0):
                mb.box((bx, gy - 24 + ph, 1.2), (0.5, 0.5, 2.4), mi=0)
                mb.box((bx, gy - 24 + ph, 3.0), (0.9, 0.9, 1.4), mi=4)
                mb.cyl((bx, gy - 24 + ph, 3.7), 0.2, 2.4, 10, mi=1)
    # control building
    mb.box((x1 - 22, y1 - 12, 3.0), (30, 12, 6.0), mi=3)
    ob = mb.build('substation', [M['galv'], M['porcelain'], M['trafo'], M['concrete'], M['dark']])
    add_bevel(ob, 0.05, 1)
    # fence around the substation
    posts = MB()
    corners = [(x0 + 3, y0 + 3), (x1 - 3, y0 + 3), (x1 - 3, y1 - 3), (x0 + 3, y1 - 3), (x0 + 3, y0 + 3)]
    fab = MB()
    for (ax, ay), (bx, by) in zip(corners[:-1], corners[1:]):
        L = math.hypot(bx - ax, by - ay); k = int(L / 3.0)
        for j in range(k):
            posts.box((ax + (bx - ax) * j / k, ay + (by - ay) * j / k, 1.4), (0.08, 0.08, 2.8))
        fab.box(((ax + bx) / 2, (ay + by) / 2, 1.3), (abs(bx - ax) + 0.02, abs(by - ay) + 0.02, 2.5))
    posts.build('sub_fence_posts', [M['galv']])
    fab.build('sub_fence', [M['fence']])
    # local busbar wiring from the gantries to the transformer bushings (plain)
    return ob


def build_solar(M):
    x0, y0, x1, y1 = SOLAR
    tilt = math.radians(28.0)  # backtracking trackers, low sun in the west: modules face west
    pitch = 6.5
    rows = np.arange(x0 + 4, x1 - 4, pitch)
    blocks = []
    yb = y0 + 6
    while yb + 140 < y1:
        blocks.append((yb, yb + 140)); yb += 152
    V = []; F = []; n = 0
    hw = 1.2
    c, s = math.cos(tilt), math.sin(tilt)
    posts = MB()
    for (ya, yb_) in blocks:
        for x in rows:
            if abs(x - 640.0) < 9.0:
                continue
            z = 2.1
            # panel slab corners: across-row direction rotated about Y by tilt (west edge down)
            p = [(x - hw * c, ya, z - hw * s), (x + hw * c, ya, z + hw * s), (x + hw * c, yb_, z + hw * s), (x - hw * c, yb_, z - hw * s)]
            q = [(px - 0.04 * s, py, pz + 0.04 * c) for px, py, pz in p]
            V += q + p
            F += [(n, n + 1, n + 2, n + 3), (n + 7, n + 6, n + 5, n + 4), (n, n + 4, n + 5, n + 1), (n + 2, n + 6, n + 7, n + 3),
                  (n + 1, n + 5, n + 6, n + 2), (n + 3, n + 7, n + 4, n)]
            n += 8
            for py in np.arange(ya + 3, yb_, 9.5):
                posts.box((x, py, 0.95), (0.16, 0.16, 1.9))
            posts.beam((x, ya + 0.5, 1.95), (x, yb_ - 0.5, 1.95), 0.14)
        # inverter skid + transformer at the block's west edge
        posts.box((x0 - 6, (ya + yb_) / 2, 1.4), (3.0, 12.0, 2.8), mi=1)
    mesh_object('solar_modules', np.array(V), F, [M['solar']])
    posts.build('solar_structure', [M['galv'], M['genset']])


def build_shrubs(M):
    """Sparse desert scrub (Calligonum / Haloxylon-like clumps) on the flats: gives the sand a true scale cue."""
    rng = np.random.default_rng(23)
    N = 2600
    X = rng.uniform(-1700.0, 1700.0, N); Y = rng.uniform(-1300.0, 1800.0, N)
    m = flat_mask(X, Y)
    keep = (m < 0.05) & (rng.random(N) < 0.75)
    X = X[keep]; Y = Y[keep]
    Z = terrain_h(X, Y)
    # base blob: low-poly squashed sphere
    n_lat, n_lon = 4, 10
    verts = []; faces = []
    for k in range(len(X)):
        r = rng.uniform(0.7, 1.5); hgt = r * rng.uniform(0.6, 0.95)
        base = len(verts)
        verts.append((X[k], Y[k], Z[k] + hgt))
        for i in range(1, n_lat + 1):
            ph = math.pi * 0.5 * i / n_lat
            for j in range(n_lon):
                th = TAU * j / n_lon + k
                rr = r * math.sin(ph) * rng.uniform(0.8, 1.15)
                verts.append((X[k] + rr * math.cos(th), Y[k] + rr * math.sin(th), Z[k] - 0.2 + hgt * math.cos(ph)))
        for j in range(n_lon):
            faces.append((base, base + 1 + j, base + 1 + (j + 1) % n_lon))
        for i in range(n_lat - 1):
            a0 = base + 1 + i * n_lon; a1 = a0 + n_lon
            for j in range(n_lon):
                faces.append((a0 + j, a1 + j, a1 + (j + 1) % n_lon, a0 + (j + 1) % n_lon))
    mesh_object('shrubs', np.array(verts), faces, [M['shrub']], smooth=True)


def build_world(scene):
    w = bpy.data.worlds.new('sky')
    scene.world = w
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'SINGLE_SCATTERING'       # Nishita
    sky.sun_disc = False                     # the sun lamp carries direct light (cleaner sampling)
    sky.sun_elevation = SUN_ELEV
    sky.sun_rotation = SUN_ROT
    sky.altitude = 200.0
    sky.air_density = 1.15
    sky.aerosol_density = 1.6                # dusty Gulf air
    sky.ozone_density = 2.6
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = WORLD_STRENGTH
    out = nt.nodes.new('ShaderNodeOutputWorld')
    # a hint of magenta high up in the sky, away from the sun
    grad = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(grad.outputs['Generated'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.02; mr.inputs['From Max'].default_value = 0.45
    nt.links.new(sep.outputs[2], mr.inputs['Value'])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    nt.links.new(mr.outputs[0], mix.inputs[0])
    nt.links.new(sky.outputs[0], mix.inputs[6])
    mix.inputs[7].default_value = (0.92, 0.70, 1.22, 1)
    mmul = nt.nodes.new('ShaderNodeMath'); mmul.operation = 'MULTIPLY'
    nt.links.new(mr.outputs[0], mmul.inputs[0]); mmul.inputs[1].default_value = 0.85
    nt.links.new(mmul.outputs[0], mix.inputs[0])
    nt.links.new(mix.outputs[2], bg.inputs['Color'])
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    # sun lamp, warm and low
    ld = bpy.data.lights.new('sun', 'SUN')
    ld.energy = 7.0
    ld.color = (1.0, 0.58, 0.30)
    ld.angle = math.radians(0.6)
    sun = bpy.data.objects.new('sun', ld)
    sun.rotation_mode = 'QUATERNION'
    sun.rotation_quaternion = SUN_DIR.to_track_quat('Z', 'Y')
    link(sun)


def build_haze(M):
    """Aerial perspective as a homogeneous absorption + emission volume (no scattering: cheap, noise free).
    The haze glows with the horizon colour of the Nishita sky in the direction of each ray, so it is warm
    toward the sun and lavender away from it, and distant dunes melt into the sky without a seam."""
    t = NT('haze')
    sigma = 0.00011
    geo = t.n('ShaderNodeNewGeometry')
    sep = t.n('ShaderNodeSeparateXYZ'); t.l(geo.outputs['Incoming'], sep.inputs[0])
    hd = t.n('ShaderNodeCombineXYZ')
    t.l(t.math('MULTIPLY', sep.outputs[0], -1.0), hd.inputs[0])
    t.l(t.math('MULTIPLY', sep.outputs[1], -1.0), hd.inputs[1])
    hd.inputs[2].default_value = 0.035
    nrm = t.n('ShaderNodeVectorMath', _operation='NORMALIZE'); t.l(hd.outputs[0], nrm.inputs[0])
    sky = t.n('ShaderNodeTexSky')
    sky.sky_type = 'SINGLE_SCATTERING'; sky.sun_disc = False
    sky.sun_elevation = SUN_ELEV; sky.sun_rotation = SUN_ROT
    sky.altitude = 200.0; sky.air_density = 1.15; sky.aerosol_density = 1.6; sky.ozone_density = 2.6
    t.l(nrm.outputs[0], sky.inputs['Vector'])
    col = t.mix(1.0, sky.outputs[0], (0.82, 0.70, 1.0, 1.0), 'MULTIPLY')
    bw = t.n('ShaderNodeRGBToBW'); t.l(sky.outputs[0], bw.inputs[0])
    lav = t.mix(1.0, bw.outputs[0], (0.86, 0.70, 1.08, 1.0), 'MULTIPLY')
    col = t.mix(0.55, col, lav)
    em = t.n('ShaderNodeEmission')
    t.l(col, em.inputs['Color'])
    em.inputs['Strength'].default_value = sigma * WORLD_STRENGTH * 1.05
    ab = t.n('ShaderNodeVolumeAbsorption')
    ab.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    ab.inputs['Density'].default_value = sigma
    add = t.n('ShaderNodeAddShader')
    t.l(ab.outputs[0], add.inputs[0]); t.l(em.outputs[0], add.inputs[1])
    t.l(add.outputs[0], t.out.inputs['Volume'])
    me = bpy.data.meshes.new('haze')
    S = 32000.0; Z0 = -60.0; Z1 = 700.0
    v = [(-S, -S, Z0), (S, -S, Z0), (S, S, Z0), (-S, S, Z0), (-S, -S, Z1), (S, -S, Z1), (S, S, Z1), (-S, S, Z1)]
    ob = mesh_object('haze', v, MB.BOXF, [t.m])
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_glossy = False
    t.m.cycles.volume_step_rate = 200.0   # optically homogeneous along a ray: no need to march
    return ob


def build_mist_comp(scene, haze_rgb=(0.62, 0.50, 0.62)):
    """Cheap aerial perspective: mist pass in the compositor instead of a volume. The sky comes back from the
    Environment pass (film transparent), so only geometry is hazed."""
    scene.render.film_transparent = True
    vl = scene.view_layers[0]
    vl.use_pass_mist = True
    vl.use_pass_environment = True
    ms = scene.world.mist_settings
    ms.start = 80.0; ms.depth = 30000.0; ms.falloff = 'INVERSE_QUADRATIC'
    ng = bpy.data.node_groups.new('comp', 'CompositorNodeTree')
    scene.compositing_node_group = ng
    ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new('CompositorNodeRLayers')
    out = ng.nodes.new('NodeGroupOutput')

    def mixn(blend, fac, a, b):
        m = ng.nodes.new('ShaderNodeMix'); m.data_type = 'RGBA'; m.blend_type = blend
        for idx, x in ((0, fac), (6, a), (7, b)):
            if isinstance(x, (int, float)):
                m.inputs[idx].default_value = x
            elif isinstance(x, tuple):
                m.inputs[idx].default_value = x
            else:
                ng.links.new(x, m.inputs[idx])
        return m.outputs[2]

    def mth(op, a, b):
        m = ng.nodes.new('ShaderNodeMath'); m.operation = op
        for idx, x in ((0, a), (1, b)):
            if isinstance(x, (int, float)):
                m.inputs[idx].default_value = x
            else:
                ng.links.new(x, m.inputs[idx])
        return m.outputs[0]

    f = mth('MULTIPLY', rl.outputs['Mist'], 0.92)
    f = mth('MULTIPLY', f, rl.outputs['Alpha'])
    hz = mixn('MIX', rl.outputs['Alpha'], (0.0, 0.0, 0.0, 1.0), haze_rgb + (1.0,))
    ground = mixn('MIX', f, rl.outputs['Image'], hz)
    inv = mth('SUBTRACT', 1.0, rl.outputs['Alpha'])
    sky = mixn('MIX', inv, (0.0, 0.0, 0.0, 1.0), rl.outputs['Environment'])
    fin = mixn('ADD', 1.0, ground, sky)
    ng.links.new(fin, out.inputs[0])


def build_camera(scene):
    cd = bpy.data.cameras.new('cam')
    cd.lens = 28.0
    cd.sensor_width = 36.0
    cd.clip_start = 1.0; cd.clip_end = 60000.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = 4.0
    cam = bpy.data.objects.new('cam', cd)
    link(cam)
    scene.camera = cam
    tgt = bpy.data.objects.new('cam_target', None)
    link(tgt)
    cd.dof.focus_object = tgt
    # slow hovering drone move: a closed ellipse (lateral sway + gentle push) over 10 s
    w = '((frame-1)*0.020943951023931956)'      # 2*pi/300
    base = (-700.0, -600.0, 230.0)
    exprs = {0: f'{base[0]} + 55*sin({w})', 1: f'{base[1]} + 30*cos({w})', 2: f'{base[2]} + 6*sin({w})'}
    for i, e in exprs.items():
        fc = cam.driver_add('location', i); fc.driver.type = 'SCRIPTED'; fc.driver.expression = e
    tb = (-60.0, 120.0, 0.0)
    texp = {0: f'{tb[0]} + 18*sin({w})', 1: f'{tb[1]} + 10*cos({w})', 2: f'{tb[2]}'}
    for i, e in texp.items():
        fc = tgt.driver_add('location', i); fc.driver.type = 'SCRIPTED'; fc.driver.expression = e
    con = cam.constraints.new('TRACK_TO')
    con.target = tgt; con.track_axis = 'TRACK_NEGATIVE_Z'; con.up_axis = 'UP_Y'
    return cam


def setup_render(scene, args):
    r = scene.render
    r.engine = 'CYCLES'
    W, H = map(int, args.res.lower().split('x'))
    r.resolution_x = W; r.resolution_y = H; r.resolution_percentage = 100
    r.fps = FPS
    scene.frame_start = 1; scene.frame_end = NF
    r.use_persistent_data = True
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_depth = '8'
    r.image_settings.color_mode = 'RGB'
    c = scene.cycles
    c.device = 'CPU'
    c.samples = args.samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.05
    c.adaptive_min_samples = 0
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.seed = 11
    c.use_animated_seed = True
    c.max_bounces = 3; c.diffuse_bounces = 1; c.glossy_bounces = 1; c.transmission_bounces = 2
    c.volume_bounces = 0; c.transparent_max_bounces = 4
    c.sample_clamp_direct = 0.0; c.sample_clamp_indirect = 4.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False; c.caustics_refractive = False
    c.use_light_tree = True           # sun + sky + the small gable wash lights; emissive fixtures are not sampled
    c.use_auto_tile = False
    c.volume_max_steps = 16
    vs = scene.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    vs.exposure = 0.0
    vs.use_white_balance = False
    scene.display_settings.display_device = 'sRGB'


def materials():
    M = {}
    M['sand'] = mat_sand()
    M['gravel'] = mat_simple('gravel', lin(168, 146, 120), 0.9, nscale=0.6, bump=0.3)
    M['gravel_sub'] = mat_simple('gravel_sub', lin(140, 136, 130), 0.9, nscale=1.2, bump=0.3)
    M['concrete'] = mat_simple('concrete', lin(176, 170, 160), 0.75, nscale=0.25, bump=0.1)
    M['asphalt'] = mat_simple('asphalt', lin(92, 88, 84), 0.8, nscale=0.15, darker=lin(120, 108, 92))
    M['wall'] = mat_wall()
    M['roof'] = mat_roof()
    M['dark'] = mat_simple('dark', lin(30, 31, 33), 0.6, noise_amt=0.05)
    M['galv'] = mat_steel()
    M['chiller'] = mat_simple('chiller', lin(196, 198, 198), 0.45, noise_amt=0.1, nscale=1.0)
    M['genset'] = mat_simple('genset', lin(184, 180, 172), 0.5, noise_amt=0.12, nscale=0.8)
    M['tank'] = mat_simple('tank', lin(214, 212, 206), 0.4, noise_amt=0.15, nscale=0.3)
    M['trafo'] = mat_simple('trafo', lin(116, 120, 124), 0.45, noise_amt=0.1)
    M['porcelain'] = mat_porcelain()
    M['solar'] = mat_solar()
    M['fence'] = mat_fence()
    M['office_glass'] = mat_window_glow()
    M['led_cyan'] = mat_emit('led_cyan', CYAN, 9.0)
    M['led_azure'] = mat_emit('led_azure', AZURE, 16.0)
    M['led_amber'] = mat_emit('led_amber', AMBER, 22.0)
    M['avlight'] = mat_emit('avlight', WARMW, 60.0)
    # HV: two pulses per 10 s per conductor span set; speed 160 m/s, period 800 m -> 1600 m in 10 s = 2 periods
    M['cond_hv'] = mat_conductor('cond_hv', 160.0, 800.0, 35.0, 8.0)
    # MV feeders: 60 m/s, period 200 m -> 600 m in 10 s = 3 periods
    M['cond_mv'] = mat_conductor('cond_mv', 60.0, 200.0, 10.0, 7.0)
    M['cond_plain'] = mat_steel('cond_plain', (0.6, 0.6, 0.62, 1), 0.35)
    M['paint_white'] = mat_paint('paint_white', lin(230, 230, 228))
    M['paint_silver'] = mat_paint('paint_silver', lin(160, 162, 166))
    M['paint_dark'] = mat_paint('paint_dark', lin(40, 42, 46))
    M['paint_sand'] = mat_paint('paint_sand', lin(190, 172, 140))
    M['car_glass'] = mat_glass_dark()
    M['car_paint'] = mat_car_paint()
    M['rim'] = mat_steel('rim', (0.62, 0.63, 0.64, 1), 0.3)
    M['trim'] = mat_simple('trim', lin(28, 29, 30), 0.6, noise_amt=0.03)
    M['lens_head'] = mat_simple('lens_head', lin(200, 204, 206), 0.15, noise_amt=0.02)
    M['lens_tail'] = mat_simple('lens_tail', lin(92, 26, 24), 0.2, noise_amt=0.02)
    M['car_contact'] = mat_contact()
    M['wallpack'] = mat_emit('wallpack', WARMW, 14.0)
    M['line_paint'] = mat_simple('line_paint', lin(196, 194, 184), 0.75, noise_amt=0.3, nscale=0.5)
    M['plinth'] = mat_simple('plinth', lin(168, 152, 128), 0.85, noise_amt=0.2, nscale=0.5, bump=0.2)
    M['louvre'] = mat_louvre()
    M['shutter'] = mat_shutter()
    M['tyre'] = mat_simple('tyre', lin(24, 24, 24), 0.85, noise_amt=0.02)
    M['shrub'] = mat_simple('shrub', lin(92, 84, 60), 0.9, noise_amt=0.25, nscale=2.0, darker=lin(70, 58, 44))
    return M


# ----------------------------------------------------------------------------------------------------------------
# post: gentle lens imperfections (vignette, faint lateral chromatic aberration, fine grain)
# ----------------------------------------------------------------------------------------------------------------
def post(path, frame):
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
    H, W, _ = im.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2) / (W / 2); ny = (yy - H / 2) / (H / 2)
    r2 = (nx * nx * 0.75 + ny * ny * 0.75)
    vig = 1.0 - 0.16 * r2 ** 1.3
    # lateral CA: scale R up and B down by a fraction of a pixel at the corners
    out = np.empty_like(im)
    for ch, k in ((0, 1.0 + 0.0006), (1, 1.0), (2, 1.0 - 0.0006)):
        sx = (xx - W / 2) * k + W / 2; sy = (yy - H / 2) * k + H / 2
        x0 = np.clip(np.floor(sx).astype(int), 0, W - 2); y0 = np.clip(np.floor(sy).astype(int), 0, H - 2)
        fx = np.clip(sx - x0, 0, 1); fy = np.clip(sy - y0, 0, 1)
        c = im[..., ch]
        out[..., ch] = (c[y0, x0] * (1 - fx) * (1 - fy) + c[y0, x0 + 1] * fx * (1 - fy) +
                        c[y0 + 1, x0] * (1 - fx) * fy + c[y0 + 1, x0 + 1] * fx * fy)
    out *= vig[..., None]
    rng = np.random.default_rng(1000 + frame)
    g = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    lum = out.mean(-1, keepdims=True)
    out += g[..., None] * 0.012 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=6)


# ----------------------------------------------------------------------------------------------------------------
def main():
    argv = sys.argv[1:]
    if '--' in argv:
        argv = argv[argv.index('--') + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--start', type=int, default=1)
    ap.add_argument('--end', type=int, default=1)
    ap.add_argument('--res', default='1920x1080')
    ap.add_argument('--samples', type=int, default=16)
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--threads', type=int, default=0)
    ap.add_argument('--no-haze', action='store_true')
    ap.add_argument('--dry', action='store_true', help='build the scene only, no render')
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, args)
    if args.threads:
        scene.render.threads_mode = 'FIXED'; scene.render.threads = args.threads
    M = materials()
    for m in bpy.data.materials:
        m.cycles.emission_sampling = 'NONE'   # fixtures are seen, not used as lights: keeps the light tree tiny
    build_world(scene)
    build_terrain(M, args.preview)
    build_ground_pads(M)
    build_halls(M)
    build_campus_extras(M)
    build_vehicles(M)
    build_substation(M)
    build_solar(M)
    build_shrubs(M)
    build_lines(M)
    build_feeders(M)
    if not args.no_haze:
        build_haze(M)
    build_camera(scene)

    if args.dry:
        print('dry build ok', len(bpy.data.objects), 'objects')
        return
    for f in range(args.start, args.end + 1):
        scene.frame_set(f)
        path = os.path.join(args.out, f'frame_{f:04d}.png')
        scene.render.filepath = path
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f'render_seconds {f} {time.time() - t0:.1f}', flush=True)
        post(path, f)
        print(f'wrote {path}', flush=True)


if __name__ == '__main__':
    main()
