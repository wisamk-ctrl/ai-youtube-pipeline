#!/usr/bin/env python3
"""solar-power-ai v3: low drone pass over a vast Gulf desert solar farm at late afternoon.

Thousands of single-axis tracker rows (dusty AR glass, aluminium frames, torque tubes, H-piles), gravel
maintenance tracks, inverter skids, a 132 kV double-circuit lattice line running east toward a low AI data-centre
campus on the hazy horizon. Everything is built from code (no .blend, no downloads) and rendered with Cycles.

    python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Frames are 1-based; 300 frames = 10 s at 30 fps, seamless loop (frame 301 == frame 1).

How the loop works: the drone flies east at 12 m/s, i.e. exactly LOOP_D = 120 m per loop. Everything near is
world-fixed and periodic in x with period 120 m (two 60 m tracker blocks, one pylon span), and every procedural
texture in that region uses a periodic 4D noise mapping (x wrapped onto a circle of circumference 120 m), so the
world at frame 301 looks exactly like frame 1. Things at 1.7 km+ (campus, dunes, haze volume) ride with the
camera (their true parallax over 120 m is ~1 px). The farthest world pylon fades in over the loop inside the haze.
"""
import argparse
import math
import os
import sys
import time

import numpy as np
import bpy
from mathutils import Vector

FPS = 30
NF = 300
TAU = 2.0 * math.pi
LOOP_D = 120.0                 # metres flown per loop (period of the world)
SPEED = LOOP_D / NF            # metres per frame (12 m/s)
HERE = os.path.dirname(os.path.abspath(__file__))


def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


def lin(r, g, b):
    return tuple(((c / 255 + 0.055) / 1.055) ** 2.4 for c in (r, g, b)) + (1.0,)


CYAN = srgb('#22D3EE')
AZURE = srgb('#3B82F6')
MAGENTA = srgb('#D946EF')
AMBER = srgb('#F59E0B')
GOLD = srgb('#D9B13B')
WARMW = (1.0, 0.78, 0.58, 1.0)

# sun low in the west-south-west, behind the drone (sky texture convention: azimuth vector = (sin r, cos r))
SUN_ELEV = math.radians(7.5)
SUN_ROT = math.radians(256.0)
SUN_DIR = Vector((math.sin(SUN_ROT) * math.cos(SUN_ELEV), math.cos(SUN_ROT) * math.cos(SUN_ELEV), math.sin(SUN_ELEV)))

# ---- plant layout (metres; x = east = flight direction, y = north) -------------------------------------------
ROW_PITCH = 6.0
BLOCK = 60.0                   # 8 rows + 12 m maintenance track
ROWS_PER_BLOCK = 8
TRACK_X = 54.0                 # track centre inside a block
TRK_PITCH_Y = 60.0             # tracker length 58.7 m + 1.3 m gap
TRK_Y0 = 10.0
HUB = 1.55                     # torque-tube height
TILT = math.radians(17.0)      # backtracking tilt toward the west (late afternoon)
N_MOD_HALF = 25
MOD_W = 1.134                  # module width along the tube (y)
MOD_C = 2.384                  # module chord (portrait), across the tube (x)
MOD_GAP = 0.02
ROAD_Y = -26.0                 # east-west service road (in a widened tracker gap)
LINE_Y = 52.0                  # 132 kV line corridor (widened gap)
ROAD_EXTRA = 12.0
LINE_EXTRA = 24.0
PYLON_X0 = 27.0
FIELD_X = (-150.0, 1500.0)
FIELD_Y = (-700.0, 960.0)
CAMPUS_X = 1700.0              # camera-relative distance of the campus front
CAM_Z = 9.0

# ----------------------------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------------------------
def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mesh_object(name, verts, faces, mats=(), mat_idx=None, smooth=False, attrs=None, uvs=None, do_link=True):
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
        for an, (dom, vals) in attrs.items():
            a = me.attributes.new(an, 'FLOAT', dom)
            a.data.foreach_set('value', np.asarray(vals, dtype=np.float32))
    if uvs is not None:
        uv = me.uv_layers.new(name='UVMap')
        uv.data.foreach_set('uv', np.asarray(uvs, dtype=np.float32).ravel())
    ob = bpy.data.objects.new(name, me)
    return link(ob) if do_link else ob


class MB:
    """Accumulates boxes / beams / cylinders / quads into one mesh."""
    BOXF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

    def __init__(self):
        self.v = []; self.f = []; self.mi = []; self.n = 0; self.uv = []; self.fa = {}

    def _add(self, verts, faces, mi, uvs=None, fattr=None):
        verts = np.asarray(verts, float)
        self.v.append(verts)
        for k, f in enumerate(faces):
            self.f.append([i + self.n for i in f]); self.mi.append(mi)
            self.uv.extend(uvs[k] if uvs is not None else [(0.0, 0.0)] * len(f))
            for an in self.fa:
                self.fa[an].append((fattr or {}).get(an, 0.0))
        self.n += len(verts)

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
            faces.append(tuple(range(n, 2 * n)))
            faces.append(tuple(range(n - 1, -1, -1)))
        self._add(np.vstack([bot, top]), faces, mi)

    def quad(self, pts, mi=0, uv=None, fattr=None):
        self._add(pts, [(0, 1, 2, 3)], mi, [uv] if uv is not None else None, fattr)

    def build(self, name, mats, smooth=False, do_link=True, with_uv=False):
        if not self.v:
            return None
        attrs = {an: ('FACE', vals) for an, vals in self.fa.items()} if self.fa else None
        return mesh_object(name, np.vstack(self.v), self.f, mats, self.mi, smooth, attrs,
                           uvs=self.uv if with_uv else None, do_link=do_link)


def add_bevel(ob, w=0.15, seg=1, angle=40):
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = w; m.segments = seg; m.limit_method = 'ANGLE'; m.angle_limit = math.radians(angle)
    m.harden_normals = False
    return m


def drive(obj, path, index, expr):
    fc = obj.driver_add(path, index) if index is not None else obj.driver_add(path)
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = expr
    return fc


# ----------------------------------------------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------------------------------------------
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
            if isinstance(x, (int, float, tuple)):
                node.inputs[sock].default_value = x
            else:
                self.l(x, node.inputs[sock])
        return node.outputs[2]

    def pos(self):
        return self.n('ShaderNodeNewGeometry').outputs['Position']

    def xyz(self, vec):
        s = self.n('ShaderNodeSeparateXYZ'); self.l(vec, s.inputs[0])
        return s.outputs[0], s.outputs[1], s.outputs[2]

    def comb(self, x, y, z):
        c = self.n('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            if isinstance(v, (int, float)):
                c.inputs[i].default_value = v
            else:
                self.l(v, c.inputs[i])
        return c.outputs[0]

    def periodic(self):
        """World position mapped so that x wraps with period LOOP_D: returns (vec3, w) for 4D textures."""
        if not hasattr(self, '_per'):
            x, y, z = self.xyz(self.pos())
            th = self.math('MULTIPLY', x, TAU / LOOP_D)
            R = LOOP_D / TAU
            cx = self.math('MULTIPLY', self.math('COSINE', th), R)
            cy = self.math('MULTIPLY', self.math('SINE', th), R)
            self._per = (self.comb(cx, cy, y), z)
        return self._per

    def pnoise(self, scale, detail=4.0, rough=0.55, out='Fac', offset=0.0):
        vec, w = self.periodic()
        node = self.n('ShaderNodeTexNoise', Scale=scale, Detail=detail, Roughness=rough, _noise_dimensions='4D')
        self.l(vec, node.inputs['Vector'])
        if offset:
            self.l(self.math('ADD', w, offset), node.inputs['W'])
        else:
            self.l(w, node.inputs['W'])
        return node.outputs[out]

    def pvoronoi(self, scale, out='Distance', feature='F1'):
        vec, w = self.periodic()
        node = self.n('ShaderNodeTexVoronoi', Scale=scale, _voronoi_dimensions='4D', _feature=feature)
        self.l(vec, node.inputs['Vector']); self.l(w, node.inputs['W'])
        return node.outputs[out]

    def noise(self, vec, scale, detail=4.0, rough=0.55, out='Fac'):
        node = self.n('ShaderNodeTexNoise', Scale=scale, Detail=detail, Roughness=rough, _noise_dimensions='3D')
        self.l(vec, node.inputs['Vector'])
        return node.outputs[out]

    def objco(self):
        return self.n('ShaderNodeTexCoord').outputs['Object']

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

    def attr(self, name, kind='GEOMETRY'):
        return self.n('ShaderNodeAttribute', _attribute_type=kind, _attribute_name=name).outputs['Fac']

    def done(self, shader):
        self.l(shader.outputs[0] if hasattr(shader, 'outputs') else shader, self.out.inputs['Surface'])
        return self.m


def mat_solar_glass():
    """AR glass over deep-blue half-cut mono cells; per-module mounting tilt; tempered-glass waviness; desert dust
    (heavier toward the lower edge, varying row to row with the cleaning-robot schedule). Periodic in x."""
    t = NT('solar_glass')
    uvn = t.n('ShaderNodeUVMap'); uvn.uv_map = 'UVMap'
    u_raw, v, _ = t.xyz(uvn.outputs['UV'])
    u = t.math('FRACT', u_raw)
    x, y, z = t.xyz(t.pos())
    # identity of this module: row (period 20 rows = 120 m), tracker along y, module index along the tracker
    row = t.math('MODULO', t.math('FLOOR', t.math('DIVIDE', x, ROW_PITCH)), 20.0)
    row = t.math('MODULO', t.math('ADD', row, 20.0), 20.0)
    trk = t.attr('trk', 'INSTANCER')
    mid = t.attr('mid')
    wn = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(t.comb(row, trk, mid), wn.inputs['Vector'])
    r1, r2, r3 = t.xyz(wn.outputs['Color'])
    wr = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(t.comb(row, trk, 7.0), wr.inputs['Vector'])
    rowdust, _, _ = t.xyz(wr.outputs['Color'])
    wr2 = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(t.comb(row, 3.0, 11.0), wr2.inputs['Vector'])
    rowclean, _, _ = t.xyz(wr2.outputs['Color'])
    # cells: 6 across the width, 2 x 12 half cells along the chord, 3 mm gaps, centre split
    cu = t.math('FRACT', t.math('MULTIPLY', u, 6.0))
    cv = t.math('FRACT', t.math('MULTIPLY', v, 24.0))
    gu = t.math('LESS_THAN', t.math('ABSOLUTE', t.math('SUBTRACT', cu, 0.5)), 0.484)
    gv = t.math('LESS_THAN', t.math('ABSOLUTE', t.math('SUBTRACT', cv, 0.5)), 0.47)
    cellm = t.math('MULTIPLY', gu, gv)
    # thin busbars (subpixel most of the time: shows as a faint sheen)
    bb = t.math('LESS_THAN', t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('MULTIPLY', u, 6 * 9.0)), 0.5)), 0.06)
    cellcol = t.mix(t.math('MULTIPLY', r3, 0.6), lin(10, 14, 30), lin(14, 20, 40))
    cellcol = t.mix(t.math('MULTIPLY', bb, 0.25), cellcol, lin(120, 122, 126))
    base = t.mix(cellm, lin(150, 154, 160), cellcol)
    # dust: row-level amount (cleaning schedule), lower-edge accumulation, blotches, wind streaks along the chord
    amt = t.math('ADD', 0.07, t.math('MULTIPLY', rowdust, 0.26))
    amt = t.math('MULTIPLY', amt, t.math('ADD', 0.35, t.math('MULTIPLY', t.math('GREATER_THAN', rowclean, 0.22), 0.65)))
    edge = t.math('POWER', t.math('SUBTRACT', 1.0, v, True), 5.0)
    # dust noise in module space (keyed by the periodic module identity: cheap 3D noise, still loop-exact)
    mvec = t.comb(t.math('ADD', t.math('MULTIPLY', u, MOD_W), t.math('MULTIPLY', mid, MOD_W + MOD_GAP)),
                  t.math('MULTIPLY', v, MOD_C), t.math('ADD', t.math('MULTIPLY', row, 7.31), t.math('MULTIPLY', trk, 3.17)))
    blot = t.noise(mvec, 0.9, 2.0, 0.62)
    streak = t.noise(t.comb(t.math('MULTIPLY', u, 3.0), mid, t.math('ADD', row, trk)), 4.0, 0.0, 0.5)
    d = t.math('ADD', t.math('MULTIPLY', amt, t.math('ADD', 0.55, t.math('MULTIPLY', t.math('SUBTRACT', blot, 0.5), 1.6))),
               t.math('MULTIPLY', edge, 0.35))
    d = t.math('ADD', d, t.math('MULTIPLY', t.math('SUBTRACT', streak, 0.5), 0.18))
    d = t.math('MULTIPLY', d, 1.0, True)
    dcol = t.mix(blot, lin(176, 162, 140), lin(198, 186, 164))
    col = t.mix(t.math('MULTIPLY', d, 0.6), base, dcol)
    rough = t.math('ADD', 0.035, t.math('MULTIPLY', d, 0.55))
    # mounting tolerance tilt + glass waviness + fine dust grain
    tu = t.math('MULTIPLY', t.math('SUBTRACT', r1, 0.5), t.math('SUBTRACT', u, 0.5))
    tv = t.math('MULTIPLY', t.math('SUBTRACT', r2, 0.5), t.math('SUBTRACT', v, 0.5))
    wav = t.math('MULTIPLY', t.math('SINE', t.math('MULTIPLY', v, 18.0)), 0.0006)
    h = t.math('ADD', t.math('MULTIPLY', t.math('ADD', tu, tv), 0.022), wav)
    nrm = t.bump(h, 1.0, 1.0)
    b = t.bsdf(col, rough, 0.0, 0.55, Normal=nrm)
    b.inputs['IOR'].default_value = 1.5
    return t.done(b)


def mat_frame():
    t = NT('alu_frame')
    return t.done(t.bsdf(lin(184, 182, 176), 0.34, 0.9, 0.5))


def mat_galv(name='galv', fade=False):
    t = NT(name)
    n = t.pnoise(1.2, 2, 0.65)
    n2 = n
    col = t.mix(t.math('MULTIPLY', n, 1.0), lin(150, 152, 154), lin(118, 116, 110))
    col = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.45), 0.6, True), col, lin(168, 150, 124))
    b = t.bsdf(col, t.math('ADD', 0.38, t.math('MULTIPLY', n2, 0.25)), 0.75, 0.5)
    if not fade:
        return t.done(b)
    fv = t.n('ShaderNodeValue')
    fc = fv.outputs[0].driver_add('default_value')
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = '(((frame - 1) % 300) / 300) ** 1.5'
    tr = t.n('ShaderNodeBsdfTransparent')
    mx = t.n('ShaderNodeMixShader')
    t.l(fv.outputs[0], mx.inputs[0]); t.l(tr.outputs[0], mx.inputs[1]); t.l(b.outputs[0], mx.inputs[2])
    return t.done(mx)


def mat_dark_steel():
    t = NT('dark_steel')
    n = t.pnoise(3.0, 3, 0.5)
    return t.done(t.bsdf(t.mix(n, lin(46, 48, 50), lin(70, 66, 60)), 0.55, 0.6, 0.5))


def mat_ground():
    """Graded desert sand/gravel between rows: periodic noise, cleaning-vehicle ruts along the rows,
    darker compacted maintenance tracks, east-west service road (by attribute)."""
    t = NT('ground')
    x, y, z = t.xyz(t.pos())
    n1 = t.pnoise(0.05, 1, 0.6)
    n2 = t.pnoise(0.6, 2, 0.55, offset=2.0)
    n3 = t.pnoise(6.0, 1, 0.5, offset=4.0)
    base = t.mix(n1, lin(204, 166, 120), lin(218, 184, 138))
    base = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.4), 0.9, True), base, lin(178, 146, 108))
    # ruts between rows: two wheel lines per inter-row gap, broken up by noise
    xr = t.math('FRACT', t.math('DIVIDE', t.math('SUBTRACT', x, 3.0), ROW_PITCH))         # 0 at a row axis
    dr = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('ABSOLUTE', t.math('SUBTRACT', xr, 0.5)), 0.16))
    rut = t.math('LESS_THAN', dr, 0.035)
    inblock = t.math('LESS_THAN', t.math('FRACT', t.math('DIVIDE', x, BLOCK)), 0.79)
    rut = t.math('MULTIPLY', t.math('MULTIPLY', rut, inblock), t.math('GREATER_THAN', n2, 0.38))
    # maintenance track (attribute 'track' painted on the track strips), its own wheel ruts
    trk = t.attr('track')
    xt = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('DIVIDE', x, BLOCK)), TRACK_X / BLOCK)), 0.95 / BLOCK))
    trut = t.math('MULTIPLY', t.math('LESS_THAN', xt, 0.45 / BLOCK), trk)
    road = t.attr('road')
    yr = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('ABSOLUTE', t.math('SUBTRACT', y, ROAD_Y)), 1.7))
    rrut = t.math('MULTIPLY', t.math('LESS_THAN', yr, 0.5), road)
    comp = t.math('MAXIMUM', trk, road)
    gravel = t.mix(n3, lin(170, 150, 122), lin(192, 172, 142))
    base = t.mix(t.math('MULTIPLY', comp, 0.9), base, gravel)
    ruts = t.math('MAXIMUM', t.math('MAXIMUM', rut, trut), rrut)
    base = t.mix(t.math('MULTIPLY', ruts, 0.45), base, lin(160, 132, 100))
    # pebbles / grit
    vor = t.pnoise(18.0, 0.0, 0.5, offset=9.0)
    peb = t.math('LESS_THAN', t.math('SUBTRACT', 1.0, vor), t.math('ADD', 0.12, t.math('MULTIPLY', comp, 0.18)))
    base = t.mix(t.math('MULTIPLY', peb, 0.35), base, lin(120, 104, 86))
    h = t.math('ADD', t.math('MULTIPLY', peb, 0.6), t.math('MULTIPLY', n3, 0.8))
    h = t.math('SUBTRACT', h, t.math('MULTIPLY', ruts, 0.6))
    # no bump node here: it would evaluate the 4D-noise graph three times per sample (render budget); the grit
    # reads through the colour/roughness variation instead
    base = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', h, 0.6), 0.25, True), base, lin(150, 126, 98))
    b = t.bsdf(base, t.math('SUBTRACT', 0.95, t.math('MULTIPLY', ruts, 0.15)), 0.0, 0.35)
    return t.done(b)


def mat_sand_far():
    """Natural dune sand beyond the plant (object space: camera-locked dunes)."""
    t = NT('sand_far')
    p = t.objco()
    n1 = t.noise(p, 0.0015, 4, 0.6)
    n2 = t.noise(p, 0.01, 4, 0.55)
    base = t.mix(n1, lin(204, 162, 116), lin(222, 184, 138))
    base = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.4), 0.8, True), base, lin(190, 144, 98))
    return t.done(t.bsdf(base, 0.95, 0.0, 0.3))


def mat_simple(name, col, rough=0.6, metal=0.0, nscale=0.4, amt=0.12, spec=0.5, periodic=True, darker=None):
    t = NT(name)
    nz = t.pnoise(nscale, 4, 0.6) if periodic else t.noise(t.objco(), nscale, 4, 0.6)
    c = t.mix(t.math('MULTIPLY', nz, amt * 4, True), col, darker or tuple(x * 0.8 for x in col[:3]) + (1,))
    r = t.math('ADD', rough - 0.08, t.math('MULTIPLY', nz, 0.16))
    return t.done(t.bsdf(c, r, metal, spec))


def mat_container():
    """Corrugated steel (inverter container, cabinets): off-white paint, trapezoid ribs with crease shading,
    rust-brown grime streaks running down from the top rail, desert dust built up low."""
    t = NT('container')
    p = t.objco()
    x, y, z = t.xyz(p)
    ph = t.math('FRACT', t.math('DIVIDE', t.math('ADD', x, y), 0.28))
    tri = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('MULTIPLY', ph, 2.0), 1.0))        # 0..1 triangle
    rib = t.math('MULTIPLY', t.math('SUBTRACT', t.math('MULTIPLY', tri, 1.6), 0.3), 1.0, True)  # flattened trapezoid
    n = t.noise(p, 1.1, 4, 0.6)
    col = t.mix(t.math('MULTIPLY', n, 0.35), lin(196, 194, 186), lin(172, 170, 162))
    col = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', 1.0, rib), 0.22), col, lin(120, 120, 116))   # crease shade
    st = t.noise(t.comb(t.math('MULTIPLY', t.math('ADD', x, y), 3.0), 0.0, t.math('MULTIPLY', z, 0.15)), 2.0, 3, 0.55)
    top = t.math('DIVIDE', t.math('SUBTRACT', z, 1.2), 2.0)
    streak = t.math('MULTIPLY', t.math('SUBTRACT', st, 0.48), t.math('MULTIPLY', top, 3.0), True)
    col = t.mix(streak, col, lin(140, 120, 98))
    dust = t.math('SUBTRACT', 1.0, t.math('DIVIDE', t.math('SUBTRACT', z, 0.4), t.math('ADD', 0.7, t.math('MULTIPLY', n, 0.8))), True)
    col = t.mix(t.math('MULTIPLY', dust, 0.85), col, lin(186, 160, 124))
    ao = t.n('ShaderNodeAmbientOcclusion', Distance=0.3, _only_local=True, _samples=4)
    t.l(col, ao.inputs['Color'])
    col = t.mix(1.0, col, t.mix(ao.outputs['AO'], (0.3, 0.3, 0.3, 1.0), (1.0, 1.0, 1.0, 1.0)), 'MULTIPLY')
    return t.done(t.bsdf(col, t.math('ADD', 0.42, t.math('MULTIPLY', dust, 0.3)), 0.1, 0.5, Normal=t.bump(rib, 0.5, 0.03)))


def mat_louvre():
    """Louvre / grille panel: horizontal blades over a dark plenum."""
    t = NT('louvre')
    p = t.objco()
    x, y, z = t.xyz(p)
    f = t.math('FRACT', t.math('DIVIDE', z, 0.07))
    gap = t.math('GREATER_THAN', f, 0.62)
    col = t.mix(gap, lin(150, 150, 146), lin(26, 27, 29))
    return t.done(t.bsdf(col, 0.45, 0.3, 0.5, Normal=t.bump(f, 0.5, 0.02)))


def mat_trafo():
    """Transformer tank / fins: dark grey paint (RAL 7012-ish), local AO in the fin gaps and under the cover,
    dust low, oil weeps and rust-brown run-off streaks."""
    t = NT('trafo')
    p = t.objco()
    x, y, z = t.xyz(p)
    n = t.noise(p, 1.4, 4, 0.6)
    col = t.mix(t.math('MULTIPLY', n, 0.45), lin(96, 102, 102), lin(76, 80, 82))
    st = t.noise(t.comb(t.math('MULTIPLY', x, 5.0), t.math('MULTIPLY', y, 5.0), t.math('MULTIPLY', z, 0.25)), 2.2, 3)
    col = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', st, 0.5), 2.0, True), col, lin(58, 50, 42))
    st2 = t.noise(t.comb(t.math('MULTIPLY', x, 9.0), t.math('MULTIPLY', y, 9.0), t.math('MULTIPLY', z, 0.4)), 3.0, 2)
    col = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', st2, 0.6), 2.0, True), col, lin(118, 84, 56))
    dust = t.math('SUBTRACT', 1.0, t.math('DIVIDE', t.math('SUBTRACT', z, 0.4), 0.9), True)
    col = t.mix(t.math('MULTIPLY', dust, 0.75), col, lin(170, 148, 116))
    ao = t.n('ShaderNodeAmbientOcclusion', Distance=0.35, _only_local=True, _samples=4)
    t.l(col, ao.inputs['Color'])
    aof = t.math('POWER', ao.outputs['AO'], 1.5)
    col = t.mix(1.0, col, t.mix(aof, (0.15, 0.15, 0.15, 1.0), (1.0, 1.0, 1.0, 1.0)), 'MULTIPLY')
    return t.done(t.bsdf(col, t.math('ADD', 0.45, t.math('MULTIPLY', n, 0.2)), 0.15, 0.5))


def mat_emit(name, col, strength, base=(0.05, 0.05, 0.05, 1)):
    t = NT(name)
    b = t.bsdf(base, 0.4)
    b.inputs['Emission Color'].default_value = col
    b.inputs['Emission Strength'].default_value = strength
    t.m.cycles.emission_sampling = 'NONE'          # tiny distant fixtures: seen, not sampled as lights (render budget)
    return t.done(b)


def mat_wall(name='dc_wall', c0=(168, 166, 160), c1=(150, 140, 126)):
    """Insulated metal cladding: 1 m vertical seams, 4 m horizontal joints, louvre band, weathering."""
    t = NT(name)
    p = t.objco()
    x, y, z = t.xyz(p)
    hpos = t.math('ADD', x, y)
    seam = t.math('LESS_THAN', t.math('FRACT', hpos), 0.05)
    joint = t.math('LESS_THAN', t.math('FRACT', t.math('DIVIDE', z, 4.0)), 0.012)
    louv = t.math('MULTIPLY', t.math('GREATER_THAN', z, 15.5), t.math('LESS_THAN', z, 18.5))
    louv = t.math('MULTIPLY', louv, t.math('LESS_THAN', t.math('FRACT', t.math('DIVIDE', hpos, 24.0)), 0.7))
    n = t.noise(p, 0.05, 4, 0.6)
    col = t.mix(t.math('MULTIPLY', n, 0.8), lin(*c0), lin(*c1))
    col = t.mix(t.math('MAXIMUM', seam, joint), col, lin(150, 148, 144))
    col = t.mix(louv, col, lin(58, 60, 64))
    streak = t.noise(t.comb(t.math('MULTIPLY', hpos, 1.0), 0.0, t.math('MULTIPLY', z, 0.05)), 0.6, 3, 0.5)
    col = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', streak, 0.5), 0.6, True), col, lin(160, 150, 136))
    return t.done(t.bsdf(col, 0.5, 0.3, 0.5))


def mat_office_glass():
    """Office curtain wall: dark reflective glass with warm interior floors glowing through."""
    t = NT('office_glass')
    p = t.objco()
    x, y, z = t.xyz(p)
    floor = t.math('FRACT', t.math('DIVIDE', z, 4.2))
    band = t.math('MULTIPLY', t.math('GREATER_THAN', floor, 0.18), t.math('LESS_THAN', floor, 0.82))
    wn = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='2D')
    t.l(t.comb(t.math('FLOOR', t.math('DIVIDE', t.math('ADD', x, y), 6.0)), t.math('FLOOR', t.math('DIVIDE', z, 4.2)), 0.0), wn.inputs['Vector'])
    on = t.math('GREATER_THAN', wn.outputs['Value'], 0.35)
    e = t.math('MULTIPLY', t.math('MULTIPLY', band, on), 1.6)
    mull = t.math('LESS_THAN', t.math('FRACT', t.math('DIVIDE', t.math('ADD', x, y), 1.5)), 0.06)
    b = t.bsdf(t.mix(mull, lin(20, 24, 30), lin(120, 122, 126)), 0.06, 0.0, 0.7)
    b.inputs['Emission Color'].default_value = WARMW
    t.l(t.math('MULTIPLY', e, t.math('SUBTRACT', 1.0, mull)), b.inputs['Emission Strength'])
    t.m.cycles.emission_sampling = 'NONE'
    return t.done(b)


# ----------------------------------------------------------------------------------------------------------------
# solar trackers
# ----------------------------------------------------------------------------------------------------------------
def tracker_meshes(M):
    """Returns (top, base) objects, not linked: top = modules + torque tube, origin on the tube axis;
    base = H-piles, origin at tube height (so both instance on the same points)."""
    mb = MB()
    mb.fa = {'mid': []}
    z0, z1 = 0.125, 0.16
    f = 0.012
    hc, hw = MOD_C / 2, MOD_W / 2
    k = 0
    for side in (-1, 1):
        for i in range(N_MOD_HALF):
            yc = side * (0.5 + MOD_GAP / 2 + hw + i * (MOD_W + MOD_GAP))
            # glass
            mb.quad([(-hc + f, yc - hw + f, z1), (hc - f, yc - hw + f, z1), (hc - f, yc + hw - f, z1), (-hc + f, yc + hw - f, z1)],
                    mi=0, uv=[(0, 0), (0, 1), (1, 1), (1, 0)], fattr={'mid': k})
            # frame lip ring + sides + back
            O = [(-hc, yc - hw), (hc, yc - hw), (hc, yc + hw), (-hc, yc + hw)]
            I = [(-hc + f, yc - hw + f), (hc - f, yc - hw + f), (hc - f, yc + hw - f), (-hc + f, yc + hw - f)]
            for a in range(4):
                b = (a + 1) % 4
                mb.quad([(*O[a], z1), (*O[b], z1), (*I[b], z1), (*I[a], z1)], mi=1)
                mb.quad([(*O[b], z0), (*O[a], z0), (*O[a], z1), (*O[b], z1)], mi=1)
            mb.quad([(*O[3], z0), (*O[2], z0), (*O[1], z0), (*O[0], z0)], mi=2)
            # two purlins under the module
            for dy in (-0.42, 0.42):
                mb.box((0.0, yc + dy, 0.1), (2.2, 0.05, 0.05), mi=3)
            k += 1
    L = 2 * (0.5 + N_MOD_HALF * (MOD_W + MOD_GAP))
    mb.box((0, 0, 0), (0.15, L, 0.15), mi=3)                     # torque tube
    mb.box((0, 0, -0.04), (0.34, 0.4, 0.3), mi=3)                # slew drive housing (galvanised)
    mb.box((0.2, 0, -0.04), (0.08, 0.22, 0.22), mi=4)            # motor
    top = mb.build('tracker_top', [M['glass'], M['frame'], M['back'], M['galv'], M['dark_steel']], do_link=False, with_uv=True)
    add_bevel(top, 0.004, 1, 30)

    bb = MB()
    posts = np.linspace(-L / 2 + 1.5, L / 2 - 1.5, 9)
    for py in posts:
        big = abs(py) < 1.0
        w = 0.2 if big else 0.15
        # H-pile: two flanges + web, from the ground to under the bearing
        for dx in (-w / 2, w / 2):
            bb.box((dx, py, -HUB / 2 - 0.08), (0.012, 0.15 if not big else 0.2, HUB - 0.14), mi=0)
        bb.box((0, py, -HUB / 2 - 0.08), (w, 0.01, HUB - 0.14), mi=0)
        bb.box((0, py, -0.1), (0.26, 0.22, 0.06), mi=1)          # bearing housing
    base = bb.build('tracker_base', [M['galv'], M['dark_steel']], do_link=False)
    return top, base


def gn_instancer(name, points_obj, protos):
    """Geometry-nodes modifier on points_obj instancing each proto object on its points, rotated by the
    per-point 'tilt' attribute (protos flagged True) about y."""
    ng = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    try:
        ng.is_modifier = True
    except Exception:
        pass
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    N = ng.nodes; Lk = ng.links
    gi = N.new('NodeGroupInput'); go = N.new('NodeGroupOutput')
    join = N.new('GeometryNodeJoinGeometry')
    na = N.new('GeometryNodeInputNamedAttribute'); na.data_type = 'FLOAT'; na.inputs['Name'].default_value = 'tilt'
    cx = N.new('ShaderNodeCombineXYZ'); Lk.new(na.outputs['Attribute'], cx.inputs['Y'])
    try:
        e2r = N.new('FunctionNodeEulerToRotation'); Lk.new(cx.outputs[0], e2r.inputs[0]); rot = e2r.outputs[0]
    except Exception:
        rot = cx.outputs[0]
    for ob, tilted in protos:
        oi = N.new('GeometryNodeObjectInfo'); oi.inputs['Object'].default_value = ob
        oi.inputs['As Instance'].default_value = True
        iop = N.new('GeometryNodeInstanceOnPoints')
        Lk.new(gi.outputs[0], iop.inputs['Points'])
        Lk.new(oi.outputs['Geometry'], iop.inputs['Instance'])
        if tilted:
            Lk.new(rot, iop.inputs['Rotation'])
        Lk.new(iop.outputs['Instances'], join.inputs[0])
    Lk.new(join.outputs[0], go.inputs[0])
    mod = points_obj.modifiers.new(name, 'NODES')
    mod.node_group = ng
    return mod


def rand_periodic(a, b, seed):
    """Deterministic hash in [0,1) of integer arrays a, b."""
    h = (np.asarray(a, np.int64) * 73856093) ^ (np.asarray(b, np.int64) * 19349663) ^ (seed * 83492791)
    h = (h ^ (h >> 13)) * 1274126177
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF).astype(np.float64) / float(0x1000000)


def tracker_y(j):
    y = TRK_Y0 + j * TRK_PITCH_Y
    if j > 0:
        y += LINE_EXTRA
    elif j < 0:
        y -= ROAD_EXTRA
    return y


def build_trackers(M):
    top, base = tracker_meshes(M)
    for ob in (top, base):
        bpy.context.scene.collection.objects.link(ob)
        ob.hide_render = True; ob.hide_viewport = True
        ob.location = (0, -10000, -500)          # out of the way (instancing uses original space)
    pts = []; tilt = []; tj = []
    b0 = int(math.floor(FIELD_X[0] / BLOCK)); b1 = int(math.ceil(FIELD_X[1] / BLOCK))
    j0 = int(math.floor((FIELD_Y[0] - TRK_Y0) / TRK_PITCH_Y)); j1 = int(math.ceil((FIELD_Y[1] - TRK_Y0) / TRK_PITCH_Y))
    for b in range(b0, b1):
        for i in range(ROWS_PER_BLOCK):
            x = b * BLOCK + 3.0 + i * ROW_PITCH
            rid = int(math.floor(x / ROW_PITCH)) % 20
            for j in range(j0, j1 + 1):
                y = tracker_y(j)
                # a few trackers stowed differently / missing (deterministic, periodic in x)
                r = rand_periodic(rid, j, 1)
                if r < 0.004:
                    continue
                pts.append((x, y, HUB)); tj.append(float(j))
                tilt.append(-TILT + (rand_periodic(rid, j, 2) - 0.5) * math.radians(1.6) + (math.radians(9) if r > 0.997 else 0.0))
    P = np.array(pts, np.float32); TL = np.array(tilt, np.float32); TJ = np.array(tj, np.float32)
    # LOD: beyond LOD_X (world x, a whole number of loop periods) a slab tracker without gaps / purlins / posts.
    # The boundary drifts 120 m over the loop at 500+ m, where the two LODs are indistinguishable.
    farm = P[:, 0] > LOD_X
    ftop = tracker_far_mesh(M)
    bpy.context.scene.collection.objects.link(ftop)
    ftop.hide_render = True; ftop.hide_viewport = True; ftop.location = (0, -10000, -500)
    for nm, sel, protos in (('tracker_field', ~farm, [(top, True), (base, False)]), ('tracker_field_far', farm, [(ftop, True), (base, False)])):
        me = bpy.data.meshes.new(nm + '_pts')
        Q = P[sel]
        me.vertices.add(len(Q)); me.vertices.foreach_set('co', Q.ravel())
        a = me.attributes.new('tilt', 'FLOAT', 'POINT'); a.data.foreach_set('value', TL[sel])
        a = me.attributes.new('trk', 'FLOAT', 'POINT'); a.data.foreach_set('value', TJ[sel])
        ob = bpy.data.objects.new(nm, me); link(ob)
        gn_instancer(nm, ob, protos)
    return len(P)


LOD_X = 480.0


def tracker_far_mesh(M):
    """Far LOD: per half-tracker one glass quad (UV spans all 25 modules so the cell pattern continues), frame
    edges, back face and the tube."""
    mb = MB(); mb.fa = {'mid': []}
    z1 = 0.16; z0 = 0.125; hc = MOD_C / 2
    for side in (-1, 1):
        ya = side * 0.5; yb = side * (0.5 + N_MOD_HALF * (MOD_W + MOD_GAP))
        y0, y1 = min(ya, yb), max(ya, yb)
        mb.quad([(-hc, y0, z1), (hc, y0, z1), (hc, y1, z1), (-hc, y1, z1)], mi=0,
                uv=[(0, 0), (0, 1), (N_MOD_HALF, 1), (N_MOD_HALF, 0)], fattr={'mid': 0.0})
        mb.quad([(-hc, y1, z0), (-hc, y0, z0), (-hc, y0, z1), (-hc, y1, z1)], mi=1)
        mb.quad([(hc, y0, z0), (hc, y1, z0), (hc, y1, z1), (hc, y0, z1)], mi=1)
        mb.quad([(-hc, y1, z0), (hc, y1, z0), (hc, y0, z0), (-hc, y0, z0)], mi=2)
    L = 2 * (0.5 + N_MOD_HALF * (MOD_W + MOD_GAP))
    mb.box((0, 0, 0), (0.15, L, 0.15), mi=3)
    return mb.build('tracker_far', [M['glass'], M['frame'], M['back'], M['galv']], do_link=False, with_uv=True)


# ----------------------------------------------------------------------------------------------------------------
# ground, tracks, roads, inverter skids
# ----------------------------------------------------------------------------------------------------------------
def build_ground(M):
    # main plane (world-fixed, periodic texture) with track / road strips carrying attributes for the shader
    mb = MB()
    mb.fa = {'track': [], 'road': []}
    X0, X1, Y0, Y1 = -800.0, 2600.0, -9000.0, 9000.0
    mb.quad([(X0, Y0, 0), (X1, Y0, 0), (X1, Y1, 0), (X0, Y1, 0)])
    b0 = int(math.floor(FIELD_X[0] / BLOCK)) - 1; b1 = int(math.ceil(FIELD_X[1] / BLOCK)) + 1
    for b in range(b0, b1):
        xc = b * BLOCK + TRACK_X
        mb.quad([(xc - 4.0, FIELD_Y[0] - 30, 0.015), (xc + 4.0, FIELD_Y[0] - 30, 0.015),
                 (xc + 4.0, FIELD_Y[1] + 30, 0.015), (xc - 4.0, FIELD_Y[1] + 30, 0.015)], fattr={'track': 1.0})
    mb.quad([(X0, ROAD_Y - 6, 0.025), (CAMPUS_X + 150, ROAD_Y - 6, 0.025),
             (CAMPUS_X + 150, ROAD_Y + 6, 0.025), (X0, ROAD_Y + 6, 0.025)], fattr={'road': 1.0})
    mb.quad([(X0, LINE_Y - 3, 0.02), (FIELD_X[1] + 100, LINE_Y - 3, 0.02),
             (FIELD_X[1] + 100, LINE_Y + 3, 0.02), (X0, LINE_Y + 3, 0.02)], fattr={'track': 1.0})
    mb.build('ground', [M['ground']])


def skid_mesh(M):
    """One MV power station (origin at the pad centre on the ground, long axis along x, north = +y = road side
    facing the camera): concrete pad and steel skid; west: hermetic oil transformer with corrugated fin radiators
    on three sides and cable boxes; MV ring-main unit; east: a 20 ft containerised inverter (corrugated walls,
    corner posts and rails, personnel doors, louvred intakes, two wall AC units, a raised sunshade roof);
    galvanised cable trays between them; small status LEDs. Built once, bevel applied, instanced per station."""
    mb = MB()   # 0 concrete, 1 container, 2 trafo, 3 porcelain, 4 led cyan, 5 led amber, 6 galv, 7 dark steel, 8 louvre
    P = 0.3                                                          # pad top
    mb.box((0, 0, 0.15), (13.4, 5.2, 0.3), mi=0)                    # pad
    mb.box((-0.2, 0, P + 0.11), (12.4, 3.0, 0.22), mi=6)            # skid base frame (galvanised)
    # ---- inverter container (20 ft: 6.06 x 2.44 x 2.59) on the east half
    cx, L, Wd, H = 2.9, 6.06, 2.44, 2.59
    z0 = P + 0.22
    mb.box((cx, 0, z0 + H / 2), (L - 0.1, Wd - 0.1, H - 0.1), mi=1)  # corrugated shell (slightly inset)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((cx + sx * (L / 2 - 0.08), sy * (Wd / 2 - 0.08), z0 + H / 2), (0.16, 0.16, H), mi=1)   # corner posts
    for zz in (z0 + 0.08, z0 + H - 0.08):
        for sy in (-1, 1):
            mb.box((cx, sy * (Wd / 2 - 0.08), zz), (L, 0.16, 0.16), mi=1)      # long rails
        for sx in (-1, 1):
            mb.box((cx + sx * (L / 2 - 0.08), 0, zz), (0.16, Wd, 0.16), mi=1)  # end rails
    yN = Wd / 2 - 0.02
    # north side: two personnel doors, three louvre panels, two split AC units
    for dx in (-1.9, 1.3):
        mb.box((cx + dx, yN + 0.02, z0 + 1.08), (0.95, 0.05, 2.05), mi=1)      # door leaf (flat, proud)
        mb.box((cx + dx + 0.33, yN + 0.06, z0 + 1.0), (0.05, 0.05, 0.22), mi=7)   # handle
        mb.box((cx + dx, yN + 0.04, z0 + 2.17), (1.15, 0.06, 0.08), mi=6)      # drip strip
    for dx in (-0.75, 2.55):
        mb.box((cx + dx, yN + 0.02, z0 + 1.65), (0.9, 0.04, 0.8), mi=8)        # high louvres
    mb.box((cx + 0.3, yN + 0.02, z0 + 0.45), (1.1, 0.04, 0.5), mi=8)           # low louvre
    for dx in (-0.75, 2.55):
        ac = (cx + dx, yN + 0.22, z0 + 0.62)
        mb.box(ac, (0.85, 0.36, 0.62), mi=1)                                    # condenser unit
        mb.box((ac[0], ac[1] + 0.185, ac[2]), (0.6, 0.02, 0.42), mi=8)          # fan grille
        mb.box((ac[0], ac[1] - 0.05, z0 + 0.15), (0.75, 0.3, 0.3), mi=6)        # bracket
    # west end (faces the camera): two tall intake louvres, cable gland plate
    xW = cx - L / 2 - 0.02
    for dy in (-0.55, 0.55):
        mb.box((xW, dy, z0 + 1.55), (0.04, 0.8, 1.5), mi=8)
    mb.box((xW, 0, z0 + 0.4), (0.04, 1.6, 0.35), mi=7)
    # east end: cargo doors with lock bars
    xE = cx + L / 2 + 0.02
    for dy in (-0.6, 0.6):
        mb.box((xE, dy, z0 + H / 2), (0.04, 1.1, H - 0.4), mi=1)
        for e in (-0.25, 0.25):
            mb.box((xE + 0.03, dy + e, z0 + H / 2), (0.03, 0.04, H - 0.5), mi=6)
    # status LEDs on the north side
    mb.box((cx - 0.25, yN + 0.05, z0 + 2.25), (0.08, 0.02, 0.05), mi=4)
    mb.box((cx + 2.05, yN + 0.05, z0 + 2.25), (0.05, 0.02, 0.05), mi=5)
    # raised sunshade roof on four posts
    zr = z0 + H + 0.38
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((cx + sx * (L / 2 - 0.3), sy * (Wd / 2 - 0.25), z0 + H + 0.19), (0.08, 0.08, 0.38), mi=6)
    mb.box((cx, 0, zr), (L + 0.6, Wd + 0.7, 0.05), mi=6)
    for sy in (-1, 1):
        mb.box((cx, sy * (Wd / 2 + 0.33), zr - 0.06), (L + 0.6, 0.05, 0.16), mi=6)
    # ---- MV ring-main unit (switchgear cabinet)
    rx = -1.1
    mb.box((rx, 0.1, P + 0.22 + 0.95), (1.3, 1.0, 1.9), mi=1)
    mb.box((rx, 0.62, P + 0.22 + 1.0), (1.2, 0.04, 1.6), mi=1)                    # front doors
    mb.box((rx, 0.65, P + 0.22 + 1.0), (0.02, 0.02, 1.5), mi=7)                   # door split
    mb.box((rx, 0.1, P + 0.22 + 1.93), (1.45, 1.15, 0.06), mi=1)                  # rain hood
    # ---- oil transformer (hermetic), west end
    tx = -4.3
    zt = P + 0.22
    mb.box((tx, 0, zt + 0.9), (1.6, 1.2, 1.8), mi=2)                             # tank
    mb.box((tx, 0, zt + 1.86), (1.75, 1.35, 0.12), mi=2)                         # cover flange
    for k in range(12):                                                         # fin radiators N / S
        fx = tx - 0.74 + k * 0.135
        for sy in (-1, 1):
            mb.box((fx, sy * 0.86, zt + 0.85), (0.05, 0.52, 1.45), mi=2)
    for k in range(8):                                                          # fins on the west end
        fy = -0.5 + k * 0.143
        mb.box((tx - 1.06, fy, zt + 0.85), (0.52, 0.05, 1.45), mi=2)
    for sy in (-1, 1):
        mb.box((tx, sy * 0.82, zt + 1.62), (1.7, 0.47, 0.06), mi=2)              # fin headers
        mb.box((tx, sy * 0.82, zt + 0.1), (1.7, 0.47, 0.06), mi=2)
    mb.box((tx + 0.25, 0, zt + 2.12), (0.9, 0.9, 0.45), mi=2)                    # MV / LV cable boxes
    for q in range(3):
        mb.cyl((tx - 0.5, -0.35 + q * 0.35, zt + 1.92), 0.05, 0.28, 8, mi=3)       # LV bushings
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((tx + sx * 0.7, sy * 0.5, zt + 1.97), (0.1, 0.05, 0.12), mi=2)   # lifting lugs
    mb.box((tx - 0.3, 0.62, zt + 1.3), (0.18, 0.08, 0.18), mi=7)                 # gauge / thermometer
    # ---- cable trays: transformer -> RMU -> container (north side at 2.3 m) and down into the trench
    zc = P + 2.45
    for (xa, xb) in ((tx + 0.4, rx), (rx, cx - L / 2 - 0.05)):
        mb.box(((xa + xb) / 2, 0.35, zc), (abs(xb - xa), 0.4, 0.03), mi=6)
        for sy in (-1, 1):
            mb.box(((xa + xb) / 2, 0.35 + sy * 0.2, zc + 0.06), (abs(xb - xa), 0.02, 0.12), mi=6)
        mb.box(((xa + xb) / 2, 0.35, zc + 0.06), (abs(xb - xa), 0.3, 0.09), mi=7)     # cables in the tray
    for xx in (tx + 0.4, rx + 0.5, cx - L / 2 - 0.25):
        mb.box((xx, 0.35, (P + zc) / 2 + 0.1), (0.08, 0.08, zc - P - 0.1), mi=6)      # tray supports
    mb.box((cx - L / 2 - 0.25, -0.2, P + 1.2), (0.3, 0.4, 1.8), mi=6)                 # vertical riser
    mb.box((0.3, 2.35, 0.31), (11.0, 0.55, 0.04), mi=0)                               # trench cover slabs
    for k in range(10):
        mb.box((-5.0 + k * 1.1, 2.35, 0.335), (0.03, 0.56, 0.01), mi=7)
    # MV / LV cables: black, from the transformer cable box down into the trench, and from the container
    # gland plate and the RMU into the trench (curved, 50-90 mm)
    def cable(pts, r):
        pts = np.asarray(pts, float)
        tt = np.linspace(0, 1, 14)
        # quadratic Bezier through the three control points
        c = ((1 - tt) ** 2)[:, None] * pts[0] + (2 * (1 - tt) * tt)[:, None] * pts[1] + (tt ** 2)[:, None] * pts[2]
        for a, b in zip(c[:-1], c[1:]):
            mb.beam(a, b, r, mi=9)
    for q in range(3):
        dx = -0.25 + q * 0.25
        cable([(tx + 0.25 + dx, 0.46, zt + 2.05), (tx + 0.25 + dx, 1.9, zt + 2.0), (tx + 0.25 + dx, 2.3, 0.33)], 0.09)
    for q in range(4):
        cable([(rx - 0.45 + q * 0.3, 0.63, P + 0.5), (rx - 0.45 + q * 0.3, 1.8, P + 0.4), (rx - 0.45 + q * 0.3, 2.25, 0.33)], 0.07)
    for q in range(5):
        dy = -0.6 + q * 0.3
        cable([(xW - 0.02, dy, z0 + 0.4), (xW - 0.6, dy + 0.4, 0.5), (xW - 0.9, 2.25, 0.33)], 0.07)
    mb.beam((tx - 0.75, 0.7, zt + 0.3), (tx - 0.75, 1.3, 0.32), 0.03, mi=6)        # earthing strap
    # bollards at the pad corners
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.cyl((sx * 6.9, sy * 2.85, 0.0), 0.08, 1.0, 8, mi=6)
    ob = mb.build('skid_proto', [M['concrete'], M['container'], M['trafo'], M['porcelain'], M['led_cyan'],
                                 M['led_amber'], M['galv'], M['dark_steel'], M['louvre'], M['cable']])
    add_bevel(ob, 0.012, 1, 40)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    bpy.data.objects.remove(ob)
    return me


def build_skids(M):
    """Inverter / MV transformer stations beside the service road, one per 120 m (the world period), all
    instances of one mesh, so the world stays periodic."""
    me = skid_mesh(M)
    for k in range(-2, int(FIELD_X[1] / LOOP_D) + 1):
        ob = bpy.data.objects.new(f'skid{k}', me)
        ob.location = (k * LOOP_D + TRACK_X, ROAD_Y + 15.0, 0.0)
        link(ob)


# ----------------------------------------------------------------------------------------------------------------
# 132 kV double-circuit line
# ----------------------------------------------------------------------------------------------------------------
def pylon_mesh(M, mats):
    mb = MB()
    w = 0.16
    lv = [0.0, 3.5, 7.0, 10.5, 14.0, 17.0, 19.5, 21.5, 24.0, 26.0, 28.5, 30.5, 33.0]

    def half(z):
        if z <= 19.5:
            return 3.2 + (1.05 - 3.2) * (z / 19.5)
        return 1.05 + (0.75 - 1.05) * ((z - 19.5) / 13.5)

    C = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for a, b in zip(lv[:-1], lv[1:]):
        ha, hb = half(a), half(b)
        for k in range(4):
            sx, sy = C[k]; tx, ty = C[(k + 1) % 4]
            mb.beam((sx * ha, sy * ha, a), (sx * hb, sy * hb, b), w * 1.4)
            mb.beam((sx * ha, sy * ha, a), (tx * hb, ty * hb, b), w * 0.6)
            mb.beam((tx * ha, ty * ha, a), (sx * hb, sy * hb, b), w * 0.6)
            mb.beam((sx * hb, sy * hb, b), (tx * hb, ty * hb, b), w * 0.7)
    for sx, sy in C:                                                       # concrete muffs
        mb.box((sx * 3.2, sy * 3.2, 0.25), (0.9, 0.9, 0.5), mi=2)
    mb.beam((-0.75, 0, 33.0), (0, 0, 35.2), w); mb.beam((0.75, 0, 33.0), (0, 0, 35.2), w)
    attach = []
    for z, span in ((21.5, 4.6), (26.0, 4.2), (30.5, 4.6)):
        hz = half(z)
        for sgn in (-1, 1):
            tip = (0.0, sgn * span, z)
            for xx in (-hz, hz):
                mb.beam((xx, sgn * hz, z), tip, w * 0.8)
                mb.beam((xx, sgn * hz, z + 1.6), tip, w * 0.6)
            mb.beam((-hz, sgn * hz, z + 1.6), (hz, sgn * hz, z + 1.6), w * 0.5)
            for q in range(9):                                             # glass cap-and-pin discs
                mb.cyl((0.0, sgn * span, z - 0.35 - q * 0.17), 0.12, 0.05, 10, mi=1)
            mb.cyl((0.0, sgn * span, z - 1.9), 0.025, 1.8, 6, mi=0)
            attach.append((0.0, sgn * span, z - 1.9))
    attach.append((0.0, 0.0, 35.2))
    ob = mb.build('pylon_proto', mats, do_link=False)
    return ob.data, attach


def tube(points, radius, sides=6):
    P = np.asarray(points, float)
    d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
    up = np.array([0, 0, 1.0])
    x = np.cross(d, up); x /= np.linalg.norm(x, axis=1)[:, None]; y = np.cross(d, x)
    ang = np.linspace(0, TAU, sides, endpoint=False)
    V = (P[:, None, :] + radius * (np.cos(ang)[None, :, None] * x[:, None, :] + np.sin(ang)[None, :, None] * y[:, None, :]))
    V = V.reshape(-1, 3)
    F = []
    for i in range(len(P) - 1):
        for j in range(sides):
            a = i * sides + j; b = i * sides + (j + 1) % sides
            F.append((a, b, b + sides, a + sides))
    return V, F


def catenary(a, b, sag, n=28):
    a = np.asarray(a, float); b = np.asarray(b, float)
    t = np.linspace(0, 1, n)
    P = a[None, :] + (b - a)[None, :] * t[:, None]
    P[:, 2] -= sag * 4 * t * (1 - t)
    return P


def build_line(M):
    pm, attach = pylon_mesh(M, [M['galv'], M['insulator'], M['concrete']])
    pmf, _ = pylon_mesh(M, [M['galv_fade'], M['insulator_fade'], M['galv_fade']])
    ks = list(range(-3, 12))                 # world pylons: x = 27 + 120k  (k = 11 -> 1347 m)
    kf = 12                                  # fading pylon at 1467 m (rel 1467 -> 1347 over the loop)
    xs = {k: PYLON_X0 + LOOP_D * k for k in ks + [kf]}
    for k in ks + [kf]:
        ob = bpy.data.objects.new(f'pylon_{k}', pmf if k == kf else pm)
        ob.location = (xs[k], LINE_Y, 0.0)
        link(ob)

    def spans(klist, name, mat):
        V = []; F = []; n = 0
        for k in klist:
            for ai, (ax, ay, az) in enumerate(attach):
                a = (xs[k] + ax, LINE_Y + ay, az); b = (xs[k + 1] + ax, LINE_Y + ay, az)
                earth = ai == len(attach) - 1
                for dy in ((0.0,) if earth else (-0.2, 0.2)):              # twin bundle
                    P = catenary((a[0], a[1] + dy, a[2]), (b[0], b[1] + dy, b[2]), 2.6 if not earth else 2.0)
                    v, f = tube(P, 0.009 if earth else 0.0125)
                    V.append(v); F.extend([[i + n for i in q] for q in f]); n += len(v)
        return mesh_object(name, np.vstack(V), F, [mat], smooth=True)

    spans(ks[:-1], 'conductors', M['conductor'])
    spans([ks[-1]], 'conductors_fade', M['conductor_fade'])


# ----------------------------------------------------------------------------------------------------------------
# camera-locked far plate: campus, dunes, haze
# ----------------------------------------------------------------------------------------------------------------
def build_campus(M, lock):
    mb = MB()
    X = CAMPUS_X
    # perimeter wall (sand-coloured precast) and berm
    mb.box((X + 30, 330, 1.6), (0.4, 1000, 3.2), mi=3)
    # incoming substation: gantries + transformers, where the 132 kV line lands
    sx = X + 45
    for gy in (LINE_Y - 9, LINE_Y, LINE_Y + 9):
        for gx in (sx, sx + 18):
            mb.beam((gx, gy - 4.5, 0), (gx, gy - 4.5, 16), 0.5)
            mb.beam((gx, gy + 4.5, 0), (gx, gy + 4.5, 16), 0.5)
            mb.beam((gx, gy - 4.5, 15.5), (gx, gy + 4.5, 15.5), 0.6)
    for ty in (LINE_Y - 22, LINE_Y + 22):
        mb.box((sx + 30, ty, 3.0), (9, 7, 6), mi=4)
        mb.box((sx + 30, ty, 7.0), (3, 3, 2.5), mi=4)
    # data halls: two staggered rows, 22 m high, long side facing the camera (west)
    halls = [((X + 110, X + 170), (130, 350)), ((X + 110, X + 170), (370, 590)),
             ((X + 230, X + 290), (90, 310)), ((X + 230, X + 290), (330, 550)), ((X + 230, X + 290), (570, 790))]
    lights = []
    for hi, ((x0, x1), (y0, y1)) in enumerate(halls):
        hh = (21.0, 25.0, 19.0, 27.0, 23.0)[hi]
        wm = (0, 6, 7, 0, 6)[hi]
        mb.box(((x0 + x1) / 2, (y0 + y1) / 2, hh / 2), (x1 - x0, y1 - y0, hh), mi=wm)
        mb.box(((x0 + x1) / 2, (y0 + y1) / 2, hh + 0.6), (x1 - x0 + 0.6, y1 - y0 + 0.6, 1.2), mi=1)   # parapet cap
        # dark louvred plant bays breaking up the long façade
        for yy in np.arange(y0 + 30, y1 - 20, 55.0):
            mb.box((x0 - 0.3, yy, hh * 0.45), (0.6, 14.0, hh * 0.9), mi=1)
        # rooftop dry coolers / chiller rows -> serrated skyline
        for yy in np.arange(y0 + 8, y1 - 6, 13.0):
            mb.box(((x0 + x1) / 2, yy, hh + 2.4), (x1 - x0 - 14, 9.0, 3.4), mi=1)
        # stair/elevator cores
        mb.box((x0 + 6, y0 + 10, 13.5), (8, 8, 27), mi=0)
        mb.box((x0 + 6, y1 - 10, 13.5), (8, 8, 27), mi=0)
        # generator yard in front of the hall: containers with exhaust stacks
        for yy in np.arange(y0 + 6, y1 - 4, 9.0):
            mb.box((x0 - 14, yy, 2.2), (12, 3.2, 4.4), mi=2)
            mb.cyl((x0 - 10, yy, 4.4), 0.35, 6.5, 8, mi=1)
        # wall-pack lights along the façade (warm) every 18 m, and loading-bay lights
        for yy in np.arange(y0 + 9, y1, 18.0):
            lights.append(((x0 - 0.25, yy, 9.0), 0))
    # admin / NOC building near the gate (glass, warm interior), with an azure-lit canopy
    mb.box((X + 70, -10, 7.0), (24, 60, 14), mi=5)
    mb.box((X + 70, -10, 14.4), (25, 61, 0.8), mi=0)
    mb.box((X + 56, -10, 4.2), (4, 16, 0.4), mi=0)                     # entrance canopy
    lights.append(((X + 56, -10, 3.95), 1))
    # water / fuel tanks
    for ty in (640, 680):
        mb.cyl((X + 120, ty, 0), 9.0, 13.0, 24, mi=0)
    # telecom mast with steady amber obstruction lights
    mx, my = X + 190, 70
    for c in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        mb.beam((mx + c[0] * 1.4, my + c[1] * 1.4, 0), (mx + c[0] * 0.5, my + c[1] * 0.5, 48), 0.25, mi=1)
    for zz in np.arange(3, 48, 3.0):
        s = 1.4 - zz * (0.9 / 48)
        mb.beam((mx - s, my - s, zz), (mx + s, my + s, zz + 3), 0.1, mi=1)
        mb.beam((mx + s, my - s, zz), (mx - s, my + s, zz + 3), 0.1, mi=1)
    lights.append(((mx, my, 48.3), 2)); lights.append(((mx, my, 24.0), 2))
    for (x0, x1), (y0, y1) in halls[:2]:
        lights.append(((x0 + 6, y0 + 10, 27.4), 2))
    mats = [M['wall'], M['dark_steel'], M['genset'], M['concrete_far'], M['trafo'], M['office_glass'], M['wall2'], M['wall3']]
    ob = mb.build('campus', mats)
    ob.parent = lock
    # light fixtures (emissive) + small point lamps for the nearest glow
    lb = MB()
    for (p, kind) in lights:
        if kind == 0:
            lb.box(p, (0.5, 1.2, 0.5), mi=0)
        elif kind == 1:
            lb.box(p, (3.6, 15.0, 0.1), mi=1)
        else:
            lb.box(p, (0.9, 0.9, 0.9), mi=2)
    lo = lb.build('campus_lights', [M['wallpack'], M['canopy'], M['obstruction']])
    lo.parent = lock


def build_dunes(M, lock):
    """Low dunes beyond the campus (camera-locked), rising out of the flat plain."""
    nx, ny = 160, 140
    xs = np.linspace(2050.0, 12000.0, nx); ys = np.linspace(-9000.0, 9000.0, ny)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    rng = np.random.default_rng(7)
    H = np.zeros_like(X)
    for k in range(7):
        f = 0.0006 * 2 ** (k * 0.7); ang = rng.uniform(0, TAU); ph = rng.uniform(0, TAU)
        H += (1.0 / (1 + k)) * np.sin((X * math.cos(ang) + Y * math.sin(ang)) * f * TAU + ph)
    H = (H - H.min()) / (H.max() - H.min())
    ramp = np.clip((X - 2050.0) / 1800.0, 0, 1) ** 1.5
    Z = -0.5 + ramp * (6.0 + 22.0 * H * np.clip((X - 2500) / 4000, 0.2, 1.0))
    V = np.stack([X, Y, Z], -1).reshape(-1, 3)
    F = []
    for i in range(nx - 1):
        for j in range(ny - 1):
            a = i * ny + j
            F.append((a, a + ny, a + ny + 1, a + 1))
    ob = mesh_object('dunes', V, np.array(F), [M['sand_far']], smooth=True)
    ob.parent = lock


HAZE_SIGMA = 1.7e-4            # aerial-perspective extinction (1/m): ~6 km visibility in Gulf dust


def mat_depth():
    """Override material for the cheap transmittance pass: emits 0.02 + 0.98*exp(-sigma*distance)."""
    t = NT('depth_T')
    cam = t.n('ShaderNodeCameraData')
    T = t.math('EXPONENT', t.math('MULTIPLY', cam.outputs['View Distance'], -HAZE_SIGMA))
    v = t.math('ADD', 0.02, t.math('MULTIPLY', T, 0.98))
    em = t.n('ShaderNodeEmission')
    t.l(v, em.inputs['Strength'])
    em.inputs['Color'].default_value = (1, 1, 1, 1)
    return t.done(em)


def render_transmittance(scene, M, path):
    """Second, very cheap render: per-pixel haze transmittance (sky = 0). Used by post() for aerial perspective
    instead of a costly volume."""
    vl = scene.view_layers[0]
    c = scene.cycles; r = scene.render; vs = scene.view_settings
    keep = (c.samples, c.use_denoising, c.use_adaptive_sampling, r.use_motion_blur, scene.world, vs.view_transform,
            vs.look, r.image_settings.color_depth, r.image_settings.color_mode, r.filepath)
    blackw = bpy.data.worlds.get('black') or bpy.data.worlds.new('black')
    blackw.color = (0, 0, 0)
    try:
        blackw.node_tree.nodes.clear()
    except Exception:
        pass
    vl.material_override = M['depth']
    scene.world = blackw
    c.samples = 3; c.use_denoising = False; c.use_adaptive_sampling = False; r.use_motion_blur = False
    vs.view_transform = 'Standard'; vs.look = 'None'
    r.image_settings.color_mode = 'BW'; r.image_settings.color_depth = '16'
    r.filepath = path
    bpy.ops.render.render(write_still=True)
    vl.material_override = None
    (c.samples, c.use_denoising, c.use_adaptive_sampling, r.use_motion_blur, scene.world, vs.view_transform,
     vs.look, r.image_settings.color_depth, r.image_settings.color_mode, r.filepath) = keep


def build_haze(M, lock):
    t = NT('haze')
    vol = t.n('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.98, 0.86, 0.78, 1)
    vol.inputs['Density'].default_value = 0.00016
    vol.inputs['Anisotropy'].default_value = 0.45
    vol.inputs['Absorption Color'].default_value = (0.78, 0.74, 0.88, 1)    # violet-indigo shadow side of the dust
    t.l(vol.outputs[0], t.out.inputs['Volume'])
    S = 14000.0
    v = [(-900, -S, -5), (S, -S, -5), (S, S, -5), (-900, S, -5), (-900, -S, 450), (S, -S, 450), (S, S, 450), (-900, S, 450)]
    ob = mesh_object('haze', v, MB.BOXF, [t.m])
    ob.parent = lock
    ob.visible_shadow = False


# ----------------------------------------------------------------------------------------------------------------
# world, camera, render
# ----------------------------------------------------------------------------------------------------------------
def build_world(scene):
    w = bpy.data.worlds.new('sky')
    scene.world = w
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new('ShaderNodeTexSky')
    for st in ('MULTIPLE_SCATTERING', 'SINGLE_SCATTERING', 'NISHITA'):
        try:
            sky.sky_type = st
            break
        except TypeError:
            continue
    sky.sun_disc = False
    sky.sun_elevation = SUN_ELEV
    sky.sun_rotation = SUN_ROT
    sky.altitude = 50.0
    sky.air_density = 1.0
    sky.aerosol_density = 1.0
    sky.ozone_density = 1.5
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.30
    out = nt.nodes.new('ShaderNodeOutputWorld')
    # gentle indigo/violet bias high in the sky away from the sun (keeps shadows in the brand)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.0; mr.inputs['From Max'].default_value = 0.6
    nt.links.new(sep.outputs[2], mr.inputs['Value'])
    mmul = nt.nodes.new('ShaderNodeMath'); mmul.operation = 'MULTIPLY'; mmul.inputs[1].default_value = 0.55
    nt.links.new(mr.outputs[0], mmul.inputs[0])
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    nt.links.new(mmul.outputs[0], mix.inputs[0])
    nt.links.new(sky.outputs[0], mix.inputs[6])
    mix.inputs[7].default_value = (0.92, 0.90, 1.05, 1)
    nt.links.new(mix.outputs[2], bg.inputs['Color'])
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    ld = bpy.data.lights.new('sun', 'SUN')
    ld.energy = 7.5
    ld.color = (1.0, 0.66, 0.40)
    ld.angle = math.radians(0.55)
    sun = bpy.data.objects.new('sun', ld)
    sun.rotation_mode = 'QUATERNION'
    sun.rotation_quaternion = SUN_DIR.to_track_quat('Z', 'Y')
    link(sun)


W_EXPR = '((frame - 1) * 0.020943951023931956)'      # 2*pi/300


def build_camera(scene):
    cd = bpy.data.cameras.new('cam')
    cd.lens = 40.0
    cd.sensor_width = 36.0
    cd.sensor_fit = 'HORIZONTAL'
    cd.clip_start = 0.5; cd.clip_end = 30000.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = 2.8
    cd.dof.focus_distance = 220.0
    cam = bpy.data.objects.new('cam', cd)
    link(cam)
    scene.camera = cam
    w = W_EXPR
    drive(cam, 'location', 0, f'(frame - 1) * {SPEED}')
    drive(cam, 'location', 1, f'1.6*sin({w}) + 0.4*sin(2*{w} + 1.1)')
    drive(cam, 'location', 2, f'{CAM_Z} + 0.45*sin({w} + 0.7) + 0.15*sin(3*{w})')
    cam.rotation_mode = 'XYZ'
    d2r = math.pi / 180
    drive(cam, 'rotation_euler', 0, f'{(90 - 7.5) * d2r} + {0.35 * d2r}*sin({w} + 2.0)')
    drive(cam, 'rotation_euler', 1, f'{0.45 * d2r}*sin({w} + 0.4)')
    drive(cam, 'rotation_euler', 2, f'{(-90 + 3.5) * d2r} + {0.7 * d2r}*sin({w} + 1.3)')
    return cam


def build_lock():
    lock = bpy.data.objects.new('far_lock', None)
    link(lock)
    drive(lock, 'location', 0, f'(frame - 1) * {SPEED}')
    return lock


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
    c.seed = 23
    c.use_animated_seed = True
    # sky reflections in the glass come from direct (MIS) sampling of the world, so glossy bounces can be 0
    c.max_bounces = 1; c.diffuse_bounces = 1; c.glossy_bounces = 0; c.transmission_bounces = 0
    c.volume_bounces = 0; c.transparent_max_bounces = 4
    c.sample_clamp_direct = 0.0; c.sample_clamp_indirect = 3.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False; c.caustics_refractive = False
    c.use_light_tree = False                # only the sun + sky light the scene
    vs = scene.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    vs.exposure = 0.0
    scene.display_settings.display_device = 'sRGB'


def materials():
    M = {}
    M['glass'] = mat_solar_glass()
    M['frame'] = mat_frame()
    M['back'] = mat_simple('backsheet', lin(34, 36, 40), 0.6, amt=0.05)
    M['galv'] = mat_galv()
    M['galv_fade'] = mat_galv('galv_fade', fade=True)
    M['dark_steel'] = mat_dark_steel()
    M['ground'] = mat_ground()
    M['sand_far'] = mat_sand_far()
    M['concrete'] = mat_simple('concrete', lin(178, 172, 160), 0.8, nscale=0.8)
    M['concrete_far'] = mat_simple('concrete_far', lin(196, 178, 150), 0.8, nscale=0.05, periodic=False)
    M['container'] = mat_container()
    M['trafo'] = mat_trafo()
    M['louvre'] = mat_louvre()
    M['cable'] = mat_simple('cable', lin(20, 20, 21), 0.45, amt=0.04)
    M['porcelain'] = mat_simple('porcelain', lin(90, 84, 78), 0.2, amt=0.03)
    M['insulator'] = mat_simple('insulator', lin(70, 82, 84), 0.12, amt=0.03)
    t = NT('insulator_fade')
    M['insulator_fade'] = t.done(t.n('ShaderNodeBsdfTransparent'))
    M['conductor'] = mat_simple('conductor', lin(150, 150, 148), 0.35, metal=0.9, amt=0.05, nscale=0.2)
    M['conductor_fade'] = M['galv_fade']
    M['wall'] = mat_wall()
    M['wall2'] = mat_wall('dc_wall2', (176, 158, 130), (150, 132, 108))
    M['wall3'] = mat_wall('dc_wall3', (118, 122, 128), (98, 100, 104))
    M['genset'] = mat_simple('genset', lin(200, 196, 186), 0.5, nscale=0.1, periodic=False)
    M['office_glass'] = mat_office_glass()
    M['led_cyan'] = mat_emit('led_cyan', CYAN, 40.0)
    M['led_amber'] = mat_emit('led_amber', AMBER, 30.0)
    M['wallpack'] = mat_emit('wallpack', WARMW, 900.0)
    M['canopy'] = mat_emit('canopy', AZURE, 30.0)
    M['obstruction'] = mat_emit('obstruction', AMBER, 900.0)
    return M


# ----------------------------------------------------------------------------------------------------------------
# post: heat shimmer over the far plain, lens imperfections, gentle grade
# ----------------------------------------------------------------------------------------------------------------
def bilinear(c, sx, sy):
    H, W = c.shape
    x0 = np.clip(np.floor(sx).astype(int), 0, W - 2); y0 = np.clip(np.floor(sy).astype(int), 0, H - 2)
    fx = np.clip(sx - x0, 0, 1); fy = np.clip(sy - y0, 0, 1)
    return (c[y0, x0] * (1 - fx) * (1 - fy) + c[y0, x0 + 1] * fx * (1 - fy) +
            c[y0 + 1, x0] * (1 - fx) * fy + c[y0 + 1, x0 + 1] * fx * fy)


def horizon_line(scene, cam):
    from bpy_extras.object_utils import world_to_camera_view
    W = scene.render.resolution_x; H = scene.render.resolution_y
    p = cam.matrix_world.translation
    pts = []
    for dy in (-4000.0, 4000.0):
        q = world_to_camera_view(scene, cam, Vector((p.x + 9000.0, p.y + dy, 0.0)))
        pts.append((q.x * W, (1.0 - q.y) * H))
    (x0, y0), (x1, y1) = pts
    a = (y1 - y0) / (x1 - x0)
    return a, y0 - a * x0


def post(path, frame, hz, tpath=None):
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
    H, W, _ = im.shape
    s = H / 1080.0
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a, b = hz
    if tpath and os.path.exists(tpath):
        tv = np.asarray(Image.open(tpath)).astype(np.float32)
        tv = tv[..., 0] if tv.ndim == 3 else tv
        tv /= 65535.0 if tv.max() > 255 else 255.0
        if tv.shape != (H, W):                               # half-res pass -> full res
            tv = np.asarray(Image.fromarray(tv.astype(np.float32), mode='F').resize((W, H), Image.BILINEAR))
        tv = np.where(tv <= 0.04045, tv / 12.92, ((tv + 0.055) / 1.055) ** 2.4)        # sRGB -> linear
        geo = tv > 0.008
        T = np.clip((tv - 0.02) / 0.98, 0, 1)
        T = np.where(geo, T, 1.0)
        lin_im = im ** 2.2
        # haze colour = the rendered sky just above the horizon (dust-lit), nudged toward violet
        hrow = (a * xx + b)
        band = (yy < hrow - 6 * s) & (yy > hrow - 40 * s) & (~geo)
        hc = np.median(lin_im[band], axis=0) if band.sum() > 50 else np.array([0.55, 0.55, 0.6], np.float32)
        hc = hc * np.array([1.03, 0.97, 1.02], np.float32)
        lin_im = lin_im * T[..., None] + hc[None, None, :] * (1.0 - T[..., None])
        im = np.clip(lin_im, 0, None) ** (1 / 2.2)
        os.remove(tpath)
    # heat shimmer: band from just above the horizon to ~50 px (1080p) below it, strongest at the horizon
    d = (yy - (a * xx + b)) / s                       # px below horizon (1080p units)
    wgt = np.clip((d + 6.0) / 6.0, 0, 1) * np.exp(-np.clip(d, 0, None) / 22.0)
    ph = TAU * (frame - 1) / NF
    dx = np.zeros_like(xx); dy = np.zeros_like(xx)
    waves = [(0.11, 0.9, 23, 0.3, 0.55), (0.071, 1.7, 31, 1.9, 0.45), (0.043, 2.9, 17, 4.1, 0.35), (0.19, 0.5, 41, 2.6, 0.3)]
    for kx, ky, n, p0, amp in waves:
        arg = (xx / s) * kx + (yy / s) * ky + n * ph + p0
        dx += amp * np.sin(arg)
        dy += 0.6 * amp * np.cos(arg * 1.3 + 0.7)
    dx *= wgt * 0.9 * s; dy *= wgt * 0.7 * s
    out = np.empty_like(im)
    # lateral CA folded into the same remap
    for ch, k in ((0, 1.0 + 0.0005), (1, 1.0), (2, 1.0 - 0.0005)):
        sx = (xx - W / 2) * k + W / 2 + dx; sy = (yy - H / 2) * k + H / 2 + dy
        out[..., ch] = bilinear(im[..., ch], sx, sy)
    # vignette
    nx = (xx - W / 2) / (W / 2); ny = (yy - H / 2) / (H / 2)
    vig = 1.0 - 0.14 * (0.75 * (nx * nx + ny * ny)) ** 1.3
    out *= vig[..., None]
    # grade: indigo in the deep shadows, a touch of warmth in the highlights
    lum = (out * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
    sh = np.clip(1.0 - lum / 0.35, 0, 1) ** 2
    out += sh * np.array([0.013, 0.003, 0.022], np.float32)
    hi = np.clip((lum - 0.6) / 0.4, 0, 1)
    out *= 1.0 + hi * np.array([0.015, 0.004, -0.02], np.float32)
    # fine grain
    rng = np.random.default_rng(5000 + frame)
    g = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    out += g[..., None] * 0.010 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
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
    ap.add_argument('--samples', type=int, default=96)
    ap.add_argument('--preview', action='store_true')
    ap.add_argument('--threads', type=int, default=0)
    ap.add_argument('--check', action='store_true', help='build the scene and exit without rendering')
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, args)
    if args.threads:
        scene.render.threads_mode = 'FIXED'; scene.render.threads = args.threads
    M = materials()
    build_world(scene)
    lock = build_lock()
    build_ground(M)
    n = build_trackers(M)
    build_skids(M)
    build_line(M)
    build_campus(M, lock)
    build_dunes(M, lock)
    M['depth'] = mat_depth()
    cam = build_camera(scene)
    if True:                                   # phase timings into the render log (cheap)
        _last = {'k': None, 't': time.time()}

        def _stats(st):
            k = st.split('|')[-1].strip().split(' ')[0] if '|' in st else st[:20]
            if k != _last['k']:
                print(f'  [{time.time() - _last["t"]:.1f}s] {st.strip()[:140]}', flush=True)
                _last['k'] = k
        bpy.app.handlers.render_stats.append(_stats)
    print(f'scene built in {time.time() - t0:.1f}s, {n} trackers', flush=True)
    if args.check:
        scene.frame_set(1)
        dg = bpy.context.evaluated_depsgraph_get()
        ni = sum(1 for _ in dg.object_instances)
        print('instances', ni, 'cam', tuple(round(v, 2) for v in cam.matrix_world.translation))
        return

    for f in range(args.start, args.end + 1):
        tf = time.time()
        scene.frame_set(f)
        hz = horizon_line(scene, cam)
        path = os.path.join(args.out, f'frame_{f:04d}.png')
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        tr = time.time()
        tpath = os.path.join(args.out, f'_trans_{f:04d}.png')
        render_transmittance(scene, M, tpath)
        tp = time.time()
        post(path, f, hz, tpath)
        print(f'  beauty {tr - tf:.1f}s, haze pass {tp - tr:.1f}s, post {time.time() - tp:.1f}s', flush=True)
        print(f'wrote {path} in {time.time() - tf:.1f}s', flush=True)


if __name__ == '__main__':
    main()
