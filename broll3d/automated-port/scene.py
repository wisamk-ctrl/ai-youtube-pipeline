#!/usr/bin/env python3
"""automated-port v3: high drone shot of a large automated container terminal on the Gulf coast at dusk.

Ship-to-shore cranes work a loaded container ship; driverless straddle carriers run cyclic lanes through the
stacking yard; floodlight masts are on; sea haze over the water. Everything is built from code (no .blend, no
downloaded assets) and rendered with Cycles.

    python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Frames are 1-based; 300 frames = 10 s at 30 fps, seamless loop (frame 301 == frame 1).
Scale is real (metres): 40 ft boxes 12.19 x 2.44 x 2.59, STS cranes with 65 m outreach and ~50 m lift height,
a 360 m x 48 m container ship, straddle carriers ~9.4 m long and ~14 m tall.
"""
import argparse
import time
import math
import os
import sys

import numpy as np
import bpy
from mathutils import Vector

FPS = 30
NF = 300
TAU = 2.0 * math.pi
HERE = os.path.dirname(os.path.abspath(__file__))
GROUND = 4.0          # quay deck level above sea (z = 0)


# ----------------------------------------------------------------------------------------------------------------
# palette (linear RGB; the show colours are used only as light)
# ----------------------------------------------------------------------------------------------------------------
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
WARMW = (1.0, 0.78, 0.55, 1.0)
COOLW = (0.86, 0.91, 1.0, 1.0)

# sun just below the sea horizon, ahead and to the right of the camera (camera looks roughly toward -Y)
SUN_ELEV = math.radians(0.6)
SUN_ROT = math.radians(212.0)   # sky texture azimuth convention: direction (sin r, cos r)
SUN_DIR = Vector((math.sin(SUN_ROT) * math.cos(SUN_ELEV), math.cos(SUN_ROT) * math.cos(SUN_ELEV), math.sin(SUN_ELEV)))

# ----------------------------------------------------------------------------------------------------------------
# layout
# ----------------------------------------------------------------------------------------------------------------
BOX40 = (12.19, 2.44, 2.59)
TIER = 2.62
YARD_X0 = -572.0          # first block starts here; 11 blocks of 84 m with 22 m roads
BLOCK_W = 84.0
BLOCK_P = 106.0
N_BLOCKS = 11
ROW_P = 4.2
YARD_Y0, YARD_Y1 = 80.0, 80.0 + 18 * 12.8
N_SLOT = 18
ROADS = [YARD_X0 + BLOCK_W + 11.0 + k * BLOCK_P for k in range(N_BLOCKS - 1)]   # road centre lines (x)
APRON_LANE = 48.0
WAIT_LANE = 40.0
BACK_LANE = 330.0
CRANES = [(-330.0, False), (-238.0, True), (-140.0, True), (-62.0, True), (14.0, True), (92.0, True),
          (168.0, False), (262.0, False), (356.0, False)]       # (x, boom down?)
SHIP_X0, SHIP_X1 = -205.0, 160.0
SHIP_YC = -31.0
SHIP_HB = 24.0
SHIP_DECK = 13.0


def phase(frame):
    return (frame - 1) / NF


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------------------------------------------
# blender helpers
# ----------------------------------------------------------------------------------------------------------------
def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mesh_from(name, verts, faces, mats=(), mat_idx=None, smooth=False, point_attrs=None, loop_uvs=None):
    me = bpy.data.meshes.new(name)
    verts = np.asarray(verts, dtype=np.float32).reshape(-1, 3)
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co', verts.ravel())
    if isinstance(faces, np.ndarray) and faces.ndim == 2:
        nl = faces.shape[1]
        loops = faces.ravel().astype(np.int32)
        starts = np.arange(len(faces), dtype=np.int32) * nl
    else:
        loops = np.concatenate([np.asarray(f, dtype=np.int32) for f in faces])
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
    if point_attrs:
        for an, vals in point_attrs.items():
            a = me.attributes.new(an, 'FLOAT', 'POINT')
            a.data.foreach_set('value', np.asarray(vals, dtype=np.float32))
    if loop_uvs:
        for un, uv in loop_uvs.items():
            lay = me.uv_layers.new(name=un)
            lay.data.foreach_set('uv', np.asarray(uv, dtype=np.float32).ravel())
    return me


def mesh_object(name, *a, **kw):
    me = mesh_from(name, *a, **kw)
    return link(bpy.data.objects.new(name, me))


# box faces with 4 unique verts each: (corner signs, u axis, v axis)
_FACES = [
    (((-1, -1, -1), (-1, 1, -1), (1, 1, -1), (1, -1, -1)), 0, 1),
    (((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)), 0, 1),
    (((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)), 0, 2),
    (((1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)), 0, 2),
    (((-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)), 1, 2),
    (((1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)), 1, 2),
]


def box_batch(name, C, S, mats, mi=None, point_attrs=None):
    return link(bpy.data.objects.new(name, box_batch_mesh(name, C, S, mats, mi, point_attrs)))


def box_batch_mesh(name, C, S, mats, mi=None, point_attrs=None):
    """Axis-aligned boxes (vectorised): 24 verts each, UV maps uvA/uvB = metres to near / far face edges."""
    C = np.asarray(C, float).reshape(-1, 3); S = np.asarray(S, float).reshape(-1, 3)
    n = len(C)
    corners = np.array([f[0] for f in _FACES], float).reshape(24, 3)           # (24,3)
    V = C[:, None, :] + 0.5 * S[:, None, :] * corners[None]                       # (n,24,3)
    uA = np.zeros((n, 24, 2)); uB = np.zeros((n, 24, 2))
    for fi, (cs, ua, va) in enumerate(_FACES):
        for ci, c in enumerate(cs):
            k = fi * 4 + ci
            su = (c[ua] + 1) * 0.5; sv = (c[va] + 1) * 0.5
            uA[:, k, 0] = su * S[:, ua]; uA[:, k, 1] = sv * S[:, va]
            uB[:, k, 0] = (1 - su) * S[:, ua]; uB[:, k, 1] = (1 - sv) * S[:, va]
    faces = (np.arange(n * 6)[:, None] * 4 + np.arange(4)[None]).astype(np.int32)
    attrs = {}
    if point_attrs:
        for k, v in point_attrs.items():
            attrs[k] = np.repeat(np.asarray(v, float), 24)
    mis = None
    if mi is not None:
        mis = np.repeat(np.asarray(mi, int), 6)
    return mesh_from(name, V.reshape(-1, 3), faces, mats, mis, False, attrs,
                     {'uvA': uA.reshape(-1, 2), 'uvB': uB.reshape(-1, 2)})


class MB:
    """Accumulates boxes / beams / cylinders into one mesh (8-vert boxes, shared corners)."""
    BOXF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

    def __init__(self):
        self.v = []; self.f = []; self.mi = []; self.n = 0

    def _add(self, verts, faces, mi):
        verts = np.asarray(verts, float)
        self.v.append(verts)
        for f in faces:
            self.f.append([i + self.n for i in f]); self.mi.append(mi)
        self.n += len(verts)

    def box(self, c, s, mi=0, rz=0.0):
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        p = np.array([[-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
                      [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz]])
        if rz:
            cz, sz = math.cos(rz), math.sin(rz)
            p = p @ np.array([[cz, sz, 0], [-sz, cz, 0], [0, 0, 1]])
        self._add(p + np.asarray(c, float), self.BOXF, mi)

    def bb(self, x0, y0, z0, x1, y1, z1, mi=0):
        self.box(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)), mi)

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
        self._add(pts, [(0, 1, 2, 3)[::-1], (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mi)

    def cyl(self, c, r, hgt, axis='z', n=12, mi=0):
        ang = np.linspace(0, TAU, n, endpoint=False)
        ca, sa = r * np.cos(ang), r * np.sin(ang)
        if axis == 'z':
            bot = np.stack([ca, sa, np.full(n, -hgt / 2)], 1); top = bot.copy(); top[:, 2] = hgt / 2
        elif axis == 'y':
            bot = np.stack([ca, np.full(n, -hgt / 2), sa], 1); top = bot.copy(); top[:, 1] = hgt / 2
        else:
            bot = np.stack([np.full(n, -hgt / 2), ca, sa], 1); top = bot.copy(); top[:, 0] = hgt / 2
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        faces.append(tuple(range(2 * n - 1, n - 1, -1))[::-1])
        faces.append(tuple(range(n - 1, -1, -1)))
        self._add(np.vstack([bot, top]) + np.asarray(c, float), faces, mi)

    def mesh(self, name, mats):
        return mesh_from(name, np.vstack(self.v), self.f, mats, self.mi, False)

    def build(self, name, mats):
        return link(bpy.data.objects.new(name, self.mesh(name, mats)))


def add_bevel(ob, w=0.06, seg=1):
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = w; m.segments = seg; m.limit_method = 'ANGLE'; m.angle_limit = math.radians(40)
    return m


def keyframes(ob, path, idx, values, frames):
    ob.keyframe_insert(path, index=idx, frame=float(frames[0]))
    from bpy_extras import anim_utils
    ad = ob.animation_data
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    fc = cb.fcurves.find(path, index=idx)
    kp = fc.keyframe_points
    kp.add(len(frames) - 1)
    kp.foreach_set('co', np.stack([np.asarray(frames, np.float32), np.asarray(values, np.float32)], 1).ravel())
    kp.foreach_set('interpolation', np.full(len(frames), 1, dtype=np.int32))   # LINEAR
    fc.update()


KEYF = np.arange(-1, NF + 3)      # keys cover motion-blur shutter at both loop ends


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
            elif isinstance(v, bpy.types.NodeSocket):
                self.nt.links.new(v, node.inputs[k])
            else:
                node.inputs[k].default_value = v
        return node

    def l(self, a, b):
        self.nt.links.new(a, b)

    def _in(self, sock, x):
        if isinstance(x, (int, float, tuple)):
            sock.default_value = x
        else:
            self.l(x, sock)

    def math(self, op, a, b=None, clamp=False):
        node = self.n('ShaderNodeMath', _operation=op, _use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if x is not None:
                self._in(node.inputs[i], x)
        return node.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        node = self.n('ShaderNodeMix', _data_type='RGBA', _blend_type=blend)
        for sock, x in ((0, fac), (6, a), (7, b)):
            self._in(node.inputs[sock], x)
        return node.outputs[2]

    def mixf(self, fac, a, b):
        node = self.n('ShaderNodeMix', _data_type='FLOAT')
        for sock, x in ((0, fac), (2, a), (3, b)):
            self._in(node.inputs[sock], x)
        return node.outputs[0]

    def ss(self, x, e0, e1):
        node = self.n('ShaderNodeMapRange', _interpolation_type='SMOOTHSTEP')
        node.inputs['From Min'].default_value = e0
        node.inputs['From Max'].default_value = e1
        self._in(node.inputs['Value'], x)
        return node.outputs[0]

    def pos(self):
        return self.n('ShaderNodeNewGeometry').outputs['Position']

    def geo(self, out):
        return self.n('ShaderNodeNewGeometry').outputs[out]

    def xyz(self, vec):
        s = self.n('ShaderNodeSeparateXYZ'); self.l(vec, s.inputs[0])
        return s.outputs[0], s.outputs[1], s.outputs[2]

    def vec(self, x, y, z):
        c = self.n('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self._in(c.inputs[i], v)
        return c.outputs[0]

    def vmath(self, op, a, b=None):
        node = self.n('ShaderNodeVectorMath', _operation=op)
        for i, x in enumerate((a, b)):
            if x is not None:
                self._in(node.inputs[i], x)
        return node.outputs[0] if op not in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else node.outputs[1]

    def noise(self, vec, scale, detail=4.0, rough=0.55, dims='3D', out='Fac', w=None):
        node = self.n('ShaderNodeTexNoise', Scale=scale, Detail=detail, Roughness=rough, _noise_dimensions=dims)
        self.l(vec, node.inputs['Vector'])
        if w is not None:
            self._in(node.inputs['W'], w)
        return node.outputs[out]

    def attr(self, name, out='Fac'):
        return self.n('ShaderNodeAttribute', _attribute_name=name).outputs[out]

    def bsdf(self, color=None, rough=0.5, metal=0.0, spec=0.5, **kw):
        b = self.n('ShaderNodeBsdfPrincipled')
        self._in(b.inputs['Base Color'], color if color is not None else (0.5, 0.5, 0.5, 1))
        self._in(b.inputs['Roughness'], rough)
        self._in(b.inputs['Metallic'], metal)
        b.inputs['Specular IOR Level'].default_value = spec
        for k, v in kw.items():
            self._in(b.inputs[k], v)
        return b

    def bump(self, height, strength, dist=1.0, normal=None):
        node = self.n('ShaderNodeBump', Strength=strength, Distance=dist)
        self.l(height, node.inputs['Height'])
        if normal is not None:
            self.l(normal, node.inputs['Normal'])
        return node.outputs['Normal']

    def done(self, shader, fog=True):
        sh = shader.outputs[0] if hasattr(shader, 'outputs') else shader
        if fog:
            sh = add_fog(self, sh)
        self.l(sh, self.out.inputs['Surface'])
        return self.m


HAZE_SIGMA = 0.0003      # 1/m: aerial perspective of humid Gulf sea air at dusk
HAZE_TINT = (0.80, 0.80, 1.0, 1.0)
SKY_STRENGTH = 0.32


def sky_node(nodes):
    sky = nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'MULTIPLE_SCATTERING'
    sky.sun_disc = False
    sky.sun_elevation = SUN_ELEV
    sky.sun_rotation = SUN_ROT
    sky.altitude = 150.0
    sky.air_density = 1.0
    sky.aerosol_density = 2.0
    sky.ozone_density = 2.2
    return sky


HAZE_BASE = (0.030, 0.030, 0.062, 1.0)     # violet-indigo dusk haze away from the sun
HAZE_GLOW = (0.150, 0.066, 0.028, 1.0)     # warm afterglow toward the set sun
HAZE_CORE = (0.110, 0.042, 0.014, 1.0)
SUN_H = (math.sin(SUN_ROT), math.cos(SUN_ROT), 0.0)


def haze_colour(t, d):
    """colour of the haze along view direction d (world): indigo base plus the warm afterglow toward the
    set sun. Shared by materials and the world so distance haze meets the sky seamlessly. Analytic (cheap)."""
    dx, dy, dz = t.xyz(d)
    hv = t.vmath('NORMALIZE', t.vec(dx, dy, 0.0))
    c = t.math('MAXIMUM', t.vmath('DOT_PRODUCT', hv, SUN_H), 0.0)
    g1 = t.math('POWER', c, 4.0); g2 = t.math('POWER', c, 28.0)
    col = t.mix(g1, HAZE_BASE, HAZE_GLOW, 'ADD')
    return t.mix(g2, col, HAZE_CORE, 'ADD')


def add_fog(t, sh):
    """cheap aerial perspective: blend the surface toward the haze colour by camera distance
    (replaces a scene-wide volume, which was far too slow for the 1440p budget)"""
    cam = t.n('ShaderNodeCameraData')
    dist = cam.outputs['View Distance']
    f = t.math('SUBTRACT', 1.0, t.math('EXPONENT', t.math('MULTIPLY', dist, -HAZE_SIGMA)))
    inc = t.geo('Incoming')
    d = t.vmath('SUBTRACT', (0.0, 0.0, 0.0), inc)
    em = t.n('ShaderNodeEmission', Strength=1.0)
    t.l(haze_colour(t, d), em.inputs['Color'])
    ms = t.n('ShaderNodeMixShader')
    t.l(f, ms.inputs[0]); t.l(sh, ms.inputs[1]); t.l(em.outputs[0], ms.inputs[2])
    return ms.outputs[0]


def time_value(t):
    """seconds into the loop, driven by the (sub)frame number"""
    v = t.n('ShaderNodeValue')
    fc = v.outputs[0].driver_add('default_value')
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = '(frame - 1) / 30'
    return v.outputs[0]


def grime(t, base, amt=0.35, scale=0.25, streak=True):
    """darkening dirt + vertical run-off streaks in world space"""
    p = t.pos()
    n1 = t.noise(p, scale, 2.0, 0.6)
    g = t.ss(n1, 0.42, 0.75)
    rnd = t.n('ShaderNodeObjectInfo').outputs['Random']          # every object weathers differently
    g = t.math('MULTIPLY', g, t.math('ADD', 0.5, rnd))
    col = t.mix(t.math('MULTIPLY', g, amt), base, t.mix(0.5, base, (0.08, 0.07, 0.06, 1), 'MULTIPLY'))
    if streak:
        px, py, pz = t.xyz(p)
        sp = t.vec(t.math('MULTIPLY', px, 3.0), t.math('MULTIPLY', py, 3.0), t.math('MULTIPLY', pz, 0.12))
        s = t.ss(t.noise(sp, 1.0, 1.0, 0.5), 0.5, 0.72)
        col = t.mix(t.math('MULTIPLY', s, amt * 0.6), col, (0.18, 0.12, 0.08, 1), 'MULTIPLY')
    return col, n1


def mat_paint(name, col, rough=0.5, amt=0.3, scale=0.25):
    t = NT(name)
    c, n1 = grime(t, col, amt, scale)
    r = t.math('ADD', rough, t.math('MULTIPLY', n1, 0.25))
    b = t.bsdf(c, r, 0.0, 0.5)
    return t.done(b)


def mat_simple(name, col, rough=0.6, metal=0.0):
    t = NT(name)
    return t.done(t.bsdf(col, rough, metal))


def mat_emit(name, col, strength):
    t = NT(name)
    e = t.n('ShaderNodeEmission', Color=col, Strength=strength)
    t.m.cycles.emission_sampling = 'NONE'
    return t.done(e)


def mat_container():
    t = NT('container')
    cid = t.attr('cid')
    ramp = t.n('ShaderNodeValToRGB')
    t.l(cid, ramp.inputs['Fac'])
    cr = ramp.color_ramp
    cr.interpolation = 'CONSTANT'
    cols = [lin(112, 46, 36), lin(122, 58, 40), lin(70, 104, 140), lin(44, 62, 96), lin(150, 152, 150),
            lin(206, 204, 196), lin(58, 84, 70), lin(166, 98, 52), lin(178, 150, 70), lin(48, 98, 104),
            lin(98, 54, 66), lin(128, 128, 122), lin(36, 40, 46), lin(186, 182, 168), lin(112, 46, 36),
            lin(70, 104, 140)]
    cr.elements[0].color = cols[0]
    cr.elements[1].position = 1.0 / len(cols); cr.elements[1].color = cols[1]
    for i in range(2, len(cols)):
        e = cr.elements.new(i / len(cols)); e.color = cols[i]
    base = ramp.outputs['Color']
    fade = t.attr('fade')
    base = t.mix(t.math('MULTIPLY', fade, 0.45), base, lin(176, 170, 160))
    # frame rails / corner posts: darker, rougher band near every face edge
    ua = t.attr('uvA', 'Vector'); ub = t.attr('uvB', 'Vector')
    ax, ay, _ = t.xyz(ua); bx, by, _ = t.xyz(ub)
    e = t.math('MINIMUM', t.math('MINIMUM', ax, ay), t.math('MINIMUM', bx, by))
    rail = t.math('SUBTRACT', 1.0, t.ss(e, 0.07, 0.17))
    base = t.mix(t.math('MULTIPLY', rail, 0.45), base, (0.05, 0.05, 0.05, 1), 'MULTIPLY')
    # corrugation shading as fine stripes (soft, below Nyquist at drone distance it averages out)
    # dust on roofs
    nz = t.xyz(t.geo('Normal'))[2]
    top = t.ss(nz, 0.5, 0.9)
    dust_n = t.noise(t.pos(), 0.9, 1.0, 0.6)
    base = t.mix(t.math('MULTIPLY', top, t.mixf(dust_n, 0.25, 0.65)), base, lin(170, 158, 140))
    c, n1 = grime(t, base, 0.35, 0.6, streak=False)
    r = t.math('ADD', 0.48, t.math('MULTIPLY', n1, 0.3))
    b = t.bsdf(c, r, 0.0, 0.45)
    return t.done(b)


def mat_ground():
    t = NT('ground')
    p = t.pos()
    px, py, pz = t.xyz(p)
    # zones
    apron = t.math('SUBTRACT', 1.0, t.ss(py, 61.0, 63.0))
    m = t.math('FLOORED_MODULO', t.math('SUBTRACT', px, YARD_X0), BLOCK_P)
    inblk_x = t.math('SUBTRACT', 1.0, t.ss(m, BLOCK_W - 0.3, BLOCK_W + 0.3))
    inx = t.math('MULTIPLY', t.ss(px, YARD_X0 - 0.5, YARD_X0 + 0.5), t.math('SUBTRACT', 1.0, t.ss(px, -YARD_X0 - 0.5, -YARD_X0 + 0.5)))
    iny = t.math('MULTIPLY', t.ss(py, YARD_Y0 - 1.0, YARD_Y0), t.math('SUBTRACT', 1.0, t.ss(py, YARD_Y1, YARD_Y1 + 1.0)))
    block = t.math('MULTIPLY', t.math('MULTIPLY', inblk_x, inx), iny)
    asphalt = t.math('MULTIPLY', t.math('SUBTRACT', 1.0, apron), t.math('SUBTRACT', 1.0, block))
    # base colours with large-scale variation
    big = t.noise(p, 0.012, 1.0, 0.5)
    mid = t.noise(p, 0.15, 2.0, 0.6)
    conc = t.mix(big, lin(150, 145, 136), lin(176, 170, 160))
    conc = t.mix(t.math('MULTIPLY', t.ss(mid, 0.45, 0.7), 0.35), conc, lin(120, 114, 104))
    asph = t.mix(big, lin(62, 61, 60), lin(84, 82, 80))
    asph = t.mix(t.math('MULTIPLY', t.ss(mid, 0.4, 0.7), 0.4), asph, lin(100, 96, 90))
    col = t.mix(asphalt, conc, asph)
    # slab joints (concrete only)
    jx = t.math('FRACT', t.math('DIVIDE', px, 7.5)); jy = t.math('FRACT', t.math('DIVIDE', py, 7.5))
    jd = t.math('MINIMUM', t.math('MINIMUM', jx, t.math('SUBTRACT', 1.0, jx)), t.math('MINIMUM', jy, t.math('SUBTRACT', 1.0, jy)))
    joint = t.math('MULTIPLY', t.math('SUBTRACT', 1.0, t.ss(jd, 0.0, 0.012)), t.math('SUBTRACT', 1.0, asphalt))
    col = t.mix(t.math('MULTIPLY', joint, 0.45), col, (0.1, 0.1, 0.1, 1), 'MULTIPLY')
    # yard slot lines between rows (faded white), along Y
    fr = t.math('FRACT', t.math('DIVIDE', m, ROW_P))
    fd = t.math('MINIMUM', fr, t.math('SUBTRACT', 1.0, fr))
    slot = t.math('MULTIPLY', t.math('SUBTRACT', 1.0, t.ss(fd, 0.004, 0.012)), block)
    # apron lane lines (dashed), along X
    def hline(y0, w=0.08, dash=True):
        d = t.math('ABSOLUTE', t.math('SUBTRACT', py, y0))
        ln = t.math('SUBTRACT', 1.0, t.ss(d, w, w + 0.06))
        if dash:
            ln = t.math('MULTIPLY', ln, t.math('LESS_THAN', t.math('FRACT', t.math('DIVIDE', px, 9.0)), 0.55))
        return ln
    lanes = t.math('MAXIMUM', t.math('MAXIMUM', hline(36.2), hline(44.0)), t.math('MAXIMUM', hline(52.0), hline(60.0, 0.1, False)))
    lanes = t.math('MAXIMUM', lanes, hline(BACK_LANE - 6.0))
    lanes = t.math('MAXIMUM', lanes, hline(BACK_LANE + 6.0))
    wear = t.ss(t.noise(t.vec(t.math('MULTIPLY', px, 0.3), py, pz), 0.5, 1.0, 0.6), 0.35, 0.65)
    paint = t.math('MULTIPLY', t.math('MAXIMUM', slot, lanes), t.math('MULTIPLY', wear, 0.55))
    col = t.mix(paint, col, lin(208, 204, 192))
    # yellow safety line at the quay edge
    ql = t.math('SUBTRACT', 1.0, t.ss(t.math('ABSOLUTE', t.math('SUBTRACT', py, 1.4)), 0.12, 0.18))
    col = t.mix(t.math('MULTIPLY', ql, 0.7), col, lin(190, 150, 50))
    # tyre polish along driving lanes (darker, slightly glossier)
    tyre = t.math('MULTIPLY', asphalt, t.ss(t.noise(t.vec(px, t.math('MULTIPLY', py, 0.05), pz), 0.6, 1.0, 0.5), 0.5, 0.75))
    col = t.mix(t.math('MULTIPLY', tyre, 0.35), col, (0.25, 0.25, 0.25, 1), 'MULTIPLY')
    rough = t.math('SUBTRACT', 0.85, t.math('MULTIPLY', tyre, 0.25))
    b = t.bsdf(col, rough, 0.0, 0.4)
    return t.done(b)


def mat_quaywall():
    t = NT('quaywall')
    p = t.pos(); px, py, pz = t.xyz(p)
    wet = t.math('SUBTRACT', 1.0, t.ss(pz, 0.6, 1.6))
    c = t.mix(t.noise(p, 0.3, 4.0, 0.6), lin(130, 126, 118), lin(160, 154, 144))
    c = t.mix(t.math('MULTIPLY', wet, 0.8), c, lin(40, 42, 40))
    return t.done(t.bsdf(c, t.mixf(wet, 0.8, 0.3), 0.0, 0.4))


def mat_water():
    t = NT('water')
    tm = time_value(t)
    w = t.math('MULTIPLY', tm, TAU / 10.0)
    cw, sw = t.math('COSINE', w), t.math('SINE', w)
    p = t.pos()
    px, py, pz = t.xyz(p)
    # two swell layers whose texture space travels around closed circles (loops in 10 s)
    o1 = t.vec(t.math('MULTIPLY', cw, 4.0), t.math('MULTIPLY', sw, 4.0), 0.0)
    o2 = t.vec(t.math('MULTIPLY', sw, -2.5), t.math('MULTIPLY', cw, 2.5), 0.0)
    q1 = t.vmath('ADD', t.vec(t.math('MULTIPLY', px, 0.35), py, 0.0), o1)
    q2 = t.vmath('ADD', t.vec(px, t.math('MULTIPLY', py, 0.6), 0.0), o2)
    h = t.math('ADD', t.noise(q1, 0.09, 1.0, 0.5),
               t.math('MULTIPLY', t.noise(q2, 0.45, 0.0, 0.55), 0.45))
    cam = t.n('ShaderNodeCameraData')
    dist = cam.outputs['View Distance']
    k = t.math('SUBTRACT', 1.0, t.ss(dist, 600.0, 3500.0))
    nb = t.bump(h, t.math('MULTIPLY', k, 0.32), 1.0)
    rough = t.math('ADD', 0.035, t.math('MULTIPLY', t.ss(dist, 400.0, 6000.0), 0.12))
    b = t.bsdf(lin(8, 20, 26), rough, 0.0, 0.5, IOR=1.333, Normal=nb)
    return t.done(b)


def mat_hull():
    t = NT('hull')
    p = t.pos(); px, py, pz = t.xyz(p)
    nz = t.math('ABSOLUTE', t.xyz(t.geo('Normal'))[2])
    boot = t.math('SUBTRACT', 1.0, t.ss(pz, 1.9, 2.1))
    c = t.mix(boot, lin(30, 36, 48), lin(104, 48, 40))
    # plate seams (faint) and rust run-off
    sx = t.math('FRACT', t.math('DIVIDE', px, 11.0)); sz = t.math('FRACT', t.math('DIVIDE', pz, 3.2))
    sd = t.math('MINIMUM', t.math('MINIMUM', sx, t.math('SUBTRACT', 1.0, sx)), t.math('MINIMUM', sz, t.math('SUBTRACT', 1.0, sz)))
    seam = t.math('SUBTRACT', 1.0, t.ss(sd, 0.0, 0.02))
    c = t.mix(t.math('MULTIPLY', seam, 0.25), c, (0.3, 0.3, 0.3, 1), 'MULTIPLY')
    # hull line: a light band 1.2 m under the main-deck edge
    band = t.math('MULTIPLY', t.ss(pz, SHIP_DECK - 1.9, SHIP_DECK - 1.8), t.math('SUBTRACT', 1.0, t.ss(pz, SHIP_DECK - 1.15, SHIP_DECK - 1.05)))
    c = t.mix(band, c, lin(206, 204, 196))
    # draught mark ladders (plain ticks, no numerals) fore, aft and amidships, 0.3 m tall every 1 m
    tick = t.math('MULTIPLY', t.ss(t.math('FRACT', pz), 0.0, 0.02), t.math('SUBTRACT', 1.0, t.ss(t.math('FRACT', pz), 0.28, 0.3)))
    tick = t.math('MULTIPLY', tick, t.math('MULTIPLY', t.ss(pz, 0.3, 0.4), t.math('SUBTRACT', 1.0, t.ss(pz, 9.0, 9.1))))
    lad = 0.0
    for xm in (SHIP_X0 + 4.0, -22.0, SHIP_X1 - 22.0):
        dxm = t.math('ABSOLUTE', t.math('SUBTRACT', px, xm))
        lad = t.math('MAXIMUM', lad, t.math('SUBTRACT', 1.0, t.ss(dxm, 0.55, 0.65))) if not isinstance(lad, float) else t.math('SUBTRACT', 1.0, t.ss(dxm, 0.55, 0.65))
    c = t.mix(t.math('MULTIPLY', tick, lad), c, lin(214, 212, 204))
    # hawse pipe recesses near the bow
    hv = t.vmath('LENGTH', t.vmath('SUBTRACT', p, (144.5, SHIP_YC + 0.95 * float(ship_hb(142.0)), 10.5)))
    c = t.mix(t.math('SUBTRACT', 1.0, t.ss(hv, 1.0, 1.15)), c, lin(14, 14, 16))
    c, n1 = grime(t, c, 0.4, 0.35)
    deck = t.ss(nz, 0.6, 0.9)
    c = t.mix(deck, c, lin(88, 92, 88))
    return t.done(t.bsdf(c, t.math('ADD', 0.45, t.math('MULTIPLY', n1, 0.3)), 0.0, 0.5))


def mat_deckhouse():
    t = NT('deckhouse')
    p = t.pos(); px, py, pz = t.xyz(p)
    nz = t.xyz(t.geo('Normal'))[2]
    base, n1 = grime(t, lin(214, 212, 204), 0.3, 0.4)
    # window bands: 2.9 m decks, windows 1.4 m pitch along x and y
    fz = t.math('FRACT', t.math('DIVIDE', t.math('SUBTRACT', pz, 0.4), 2.9))
    wz = t.math('MULTIPLY', t.ss(fz, 0.35, 0.4), t.math('SUBTRACT', 1.0, t.ss(fz, 0.78, 0.83)))
    u = t.math('ADD', px, py)
    fu = t.math('FRACT', t.math('DIVIDE', u, 1.6))
    wu = t.math('MULTIPLY', t.ss(fu, 0.15, 0.2), t.math('SUBTRACT', 1.0, t.ss(fu, 0.8, 0.85)))
    side = t.math('SUBTRACT', 1.0, t.ss(t.math('ABSOLUTE', nz), 0.3, 0.5))
    win = t.math('MULTIPLY', t.math('MULTIPLY', wz, wu), side)
    win = t.math('MULTIPLY', win, t.math('GREATER_THAN', pz, 16.0))
    cell = t.vec(t.math('FLOOR', t.math('DIVIDE', u, 1.6)), t.math('FLOOR', t.math('DIVIDE', pz, 2.9)), 0.0)
    wn = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(cell, wn.inputs['Vector'])
    lit = t.math('GREATER_THAN', wn.outputs['Value'], 0.9)
    c = t.mix(t.math('MULTIPLY', win, 0.8), base, lin(26, 30, 36))
    b = t.bsdf(c, t.mixf(win, 0.5, 0.08), 0.0, 0.5,
               **{'Emission Color': WARMW, 'Emission Strength': t.math('MULTIPLY', t.math('MULTIPLY', win, lit), 2.0)})
    return t.done(b)


def mat_glass():
    t = NT('glass_dark')
    return t.done(t.bsdf(lin(16, 20, 26), 0.06, 0.0, 0.8))


def mat_rock():
    t = NT('rock')
    p = t.pos()
    v = t.n('ShaderNodeTexVoronoi', Scale=0.6); t.l(p, v.inputs['Vector'])
    c = t.mix(t.noise(p, 0.4, 4.0, 0.6), lin(96, 92, 86), lin(150, 142, 130))
    nb = t.bump(v.outputs['Distance'], 0.6, 1.0)
    return t.done(t.bsdf(c, 0.85, 0.0, 0.3, Normal=nb))


def materials():
    M = {}
    M['container'] = mat_container()
    M['ground'] = mat_ground()
    M['quaywall'] = mat_quaywall()
    M['water'] = mat_water()
    M['hull'] = mat_hull()
    M['deckhouse'] = mat_deckhouse()
    M['glass'] = mat_glass()
    M['rock'] = mat_rock()
    M['crane'] = mat_paint('crane_paint', lin(206, 204, 194), 0.45, 0.35, 0.3)
    M['crane_blue'] = mat_paint('crane_blue', lin(70, 96, 128), 0.45, 0.3, 0.3)
    M['steel_dark'] = mat_paint('steel_dark', lin(46, 48, 52), 0.55, 0.25, 0.5)
    M['sc_paint'] = mat_paint('sc_paint', lin(214, 210, 198), 0.45, 0.3, 0.8)
    M['sc_dark'] = mat_paint('sc_dark', lin(52, 54, 58), 0.6, 0.2, 0.8)
    M['tyre'] = mat_simple('tyre', lin(22, 22, 22), 0.85)
    M['hatch'] = mat_paint('hatch', lin(92, 98, 100), 0.55, 0.35, 0.4)
    M['galv'] = mat_paint('galv', lin(150, 152, 154), 0.4, 0.25, 0.5)
    M['rail'] = mat_simple('rail', lin(70, 68, 66), 0.35, 0.8)
    M['rubber'] = mat_simple('rubber', lin(18, 18, 18), 0.8)
    M['lifeboat'] = mat_paint('lifeboat', lin(232, 112, 30), 0.45, 0.15, 0.6)
    M['rope'] = mat_simple('rope', lin(196, 186, 150), 0.7)
    M['hivis'] = mat_paint('hivis', lin(226, 178, 34), 0.5, 0.25, 0.8)
    M['sc_lamp'] = mat_emit('sc_lamp', COOLW, 30.0)
    M['lamp_warm'] = mat_emit('lamp_warm', WARMW, 40.0)
    M['lamp_cool'] = mat_emit('lamp_cool', COOLW, 40.0)
    M['amber'] = mat_emit('amber', AMBER, 30.0)
    M['cyan'] = mat_emit('cyan', CYAN, 12.0)
    M['gold'] = mat_emit('gold', GOLD, 30.0)
    M['azure'] = mat_emit('azure', AZURE, 14.0)
    return M


# ----------------------------------------------------------------------------------------------------------------
# lights
# ----------------------------------------------------------------------------------------------------------------
def spot(name, loc, power, col, size_deg=150.0, blend=0.6, rot=(0.0, 0.0, 0.0), radius=0.6, parent=None):
    ld = bpy.data.lights.new(name, 'SPOT')
    ld.energy = power
    ld.color = col[:3]
    ld.spot_size = math.radians(size_deg)
    ld.spot_blend = blend
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    ob.rotation_euler = rot
    if parent is not None:
        ob.parent = parent
    return link(ob)


def point(name, loc, power, col, radius=0.3):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.energy = power; ld.color = col[:3]; ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld); ob.location = loc
    return link(ob)


# ----------------------------------------------------------------------------------------------------------------
# land, quay, water
# ----------------------------------------------------------------------------------------------------------------
def build_land(M):
    # top surface (finely split near the camera so nothing else is needed), quay wall face
    X0, X1 = -5000.0, 5000.0
    Y1 = 3000.0
    v = [(X0, 0, GROUND), (X1, 0, GROUND), (X1, Y1, GROUND), (X0, Y1, GROUND)]
    mesh_object('land', v, [(0, 1, 2, 3)], [M['ground']])
    # quay wall from -1200..1200, rock revetment beyond
    mb = MB()
    mb.bb(-1200, -1.2, -3.0, 1200, 0.0, GROUND, 0)
    mb.build('quaywall', [M['quaywall']])
    rk = MB()
    for s in (-1, 1):
        xa, xb = (1200.0, X1) if s > 0 else (X0, -1200.0)
        # trapezoid revetment along the coast
        vv = np.array([[xa, -14.0, -3.0], [xb, -14.0, -3.0], [xb, 0.0, GROUND], [xa, 0.0, GROUND]])
        rk._add(vv, [(0, 1, 2, 3)], 0)
    rk.build('revetment', [M['rock']])
    # crane rails (two per crane track) and fenders
    mb = MB()
    for y in (3.0, 33.5):
        for dy in (-0.45, 0.45):
            mb.bb(-1200, y + dy - 0.09, GROUND, 1200, y + dy + 0.09, GROUND + 0.12, 0)
    mb.build('crane_rails', [M['rail']])
    fb = MB()
    for x in np.arange(-1180.0, 1181.0, 24.0):
        fb.bb(x - 1.4, -2.2, 0.2, x + 1.4, -1.2, 3.4, 0)
        fb.cyl((x + 12.0, 1.0, GROUND + 0.45), 0.35, 0.9, 'z', 10, 1)        # bollards
    fb.build('fenders', [M['rubber'], M['steel_dark']])


def build_water(M):
    S = 30000.0
    mesh_object('sea', [(-S, -S, 0), (S, -S, 0), (S, 0, 0), (-S, 0, 0)], [(0, 1, 2, 3)], [M['water']])


def build_breakwater(M):
    # rubble-mound breakwater far out, with a light at its head
    mb = MB()
    pts = [(-3200.0, -1500.0), (-1500.0, -1250.0), (-700.0, -1180.0)]
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        d = np.array([x1 - x0, y1 - y0]); L = np.linalg.norm(d); d /= L; nrm = np.array([-d[1], d[0]])
        a0 = np.array([x0, y0]); a1 = np.array([x1, y1])
        ring = [(-11.0, -2.0), (-3.0, 4.5), (3.0, 4.5), (11.0, -2.0)]
        V = [np.r_[a0 + nrm * o, z] for o, z in ring] + [np.r_[a1 + nrm * o, z] for o, z in ring]
        mb._add(V, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)], 0)
    mb.cyl((-700.0, -1180.0, 9.0), 1.5, 9.0, 'z', 12, 1)
    mb.box((-700.0, -1180.0, 14.2), (1.0, 1.0, 1.0), 2)
    mb.build('breakwater', [M['rock'], M['crane'], M['amber']])


# ----------------------------------------------------------------------------------------------------------------
# container ship
# ----------------------------------------------------------------------------------------------------------------
def ship_hb(x):
    """deck half-breadth along the ship"""
    hb = SHIP_HB
    t_st = np.clip((x - SHIP_X0) / 14.0, 0, 1)
    hb = hb * (0.93 + 0.07 * np.sin(t_st * np.pi / 2))
    t_b = np.clip((x - 92.0) / (SHIP_X1 - 92.0), 0, 1)
    return hb * np.maximum(1.0 - t_b ** 2.1, 0.012)


def ship_hw(x):
    """waterline half-breadth (finer at the bow: flare)"""
    t_b = np.clip((x - 82.0) / (SHIP_X1 - 8.0 - 82.0), 0, 1)
    return SHIP_HB * 0.985 * np.maximum(1.0 - t_b ** 1.8, 0.01)


def ship_deck_z(x):
    return SHIP_DECK + 3.0 * float(smoothstep(124.0, 136.0, x))


def build_ship(M, rng, xs=None, yc=SHIP_YC, name='ship', loaded=True, crane_xs=()):
    xs = np.linspace(SHIP_X0, SHIP_X1, 120)
    V = []; F = []
    for i, x in enumerate(xs):
        hb = max(float(ship_hb(x)), 0.15); hw = max(float(ship_hw(x)), 0.1); zd = ship_deck_z(x)
        sec = [(hb, zd), (0.5 * (hb + hw), 6.0), (hw, 0.0), (hw * 0.8, -4.0),
               (-hw * 0.8, -4.0), (-hw, 0.0), (-0.5 * (hb + hw), 6.0), (-hb, zd)]
        tb = max(0.0, (x - 100.0) / (SHIP_X1 - 100.0))
        for (yy, zz) in sec:
            rake = 7.0 * tb ** 2 * (zz + 4.0) / (zd + 4.0)      # stem raked forward toward the deck (flare)
            V.append((x + rake, yc + yy, zz))
    R = 8
    for i in range(len(xs) - 1):
        a, b = i * R, (i + 1) * R
        for j in range(R):
            j1 = (j + 1) % R
            F.append((a + j, b + j, b + j1, a + j1))
    F.append(tuple(range(R - 1, -1, -1)))                      # transom
    F.append(tuple(range((len(xs) - 1) * R, len(xs) * R)))     # bow cap
    ob = mesh_object(name + '_hull', V, F, [M['hull']])
    ge = MB()
    xg = np.linspace(SHIP_X0 + 1.0, SHIP_X1 - 8.0, 90)
    for sy in (-1, 1):
        for xa, xb in zip(xg[:-1], xg[1:]):
            tb_a = max(0.0, (xa - 100.0) / (SHIP_X1 - 100.0)); tb_b = max(0.0, (xb - 100.0) / (SHIP_X1 - 100.0))
            ya = yc + sy * (float(ship_hb(xa)) - 0.05); yb = yc + sy * (float(ship_hb(xb)) - 0.05)
            za, zb_ = ship_deck_z(xa), ship_deck_z(xb)
            xa2 = xa + 7.0 * tb_a ** 2; xb2 = xb + 7.0 * tb_b ** 2
            h = 1.1 if xa > 110 else 0.45
            ge._add([(xa2, ya, za), (xb2, yb, zb_), (xb2, yb, zb_ + h), (xa2, ya, za + h)], [(0, 1, 2, 3)], 0)
    for sy in (-1, 1):
        ya_ = 0.95 * float(ship_hb(142.0))
        ge.bb(143.2, yc + sy * (ya_ - 0.2), 8.6, 145.8, yc + sy * (ya_ + 0.5), 10.6, 1)     # anchors
    # mooring lines (head, breast, springs and stern) from fairleads to quay bollards
    lines = [(-200.0, -228.0), (-196.0, -204.0), (-150.0, -132.0), (95.0, 84.0), (140.0, 156.0), (146.0, 180.0)]
    for (xs_, xq) in lines:
        a = np.array([xs_ + 7.0 * max(0.0, (xs_ - 100.0) / (SHIP_X1 - 100.0)) ** 2, yc + float(ship_hb(xs_)) - 0.2,
                      ship_deck_z(xs_) + 0.6])
        b = np.array([xq, 1.0, GROUND + 0.8])
        n = 14
        pts = [a + (b - a) * k / n - np.array([0, 0, 1.2 * math.sin(math.pi * k / n)]) for k in range(n + 1)]
        for u, v in zip(pts[:-1], pts[1:]):
            ge.beam(u, v, 0.14, 2)
    ge.build(name + '_deckedge', [M['crane'], M['steel_dark'], M['rope']])
    # hatch covers, lashing bridges, containers
    hatch = MB()
    C = []; S = []; cid = []; fade = []
    bays = [SHIP_X0 + 37.0 + 6.5 + 13.0 * k for k in range(24)]
    for bx in bays:
        if bx + 6.5 > SHIP_X1 - 9:
            break
        hbm = float(min(ship_hb(bx - 6.5), ship_hb(bx + 6.5))) - 1.2
        if hbm < 4:
            continue
        zd = ship_deck_z(bx)
        nrow = int((2 * hbm) // 2.5)
        if nrow < 2:
            continue
        hatch.bb(bx - 6.4, yc - nrow * 1.25, zd, bx + 6.4, yc + nrow * 1.25, zd + 1.7, 0)
        hatch.bb(bx + 6.55, yc - nrow * 1.25, zd + 1.7, bx + 6.75, yc + nrow * 1.25, zd + 1.7 + 2 * TIER, 1)
        if not loaded:
            continue
        near = min([abs(bx - cx) for cx in crane_xs] + [999.0])
        base_t = 6 if bx < 120 else 4
        for r in range(nrow):
            y = yc - (nrow - 1) * 1.25 + r * 2.5
            edge = min(r, nrow - 1 - r)
            tiers = base_t - (1 if edge == 0 else 0) + int(rng.integers(-1, 2))
            if near < 7.0:
                tiers = int(rng.integers(0, 4)) if r > nrow * 0.3 else tiers   # this bay is being worked
            for k in range(max(tiers, 0)):
                C.append((bx, y, zd + 1.7 + 0.02 + BOX40[2] / 2 + k * TIER))
                S.append((BOX40[0], BOX40[1] - 0.06, BOX40[2]))
                cid.append(rng.random()); fade.append(rng.random() ** 3)
    hatch.build(name + '_hatches', [M['hatch'], M['galv']])
    if C:
        box_batch(name + '_boxes', C, S, [M['container']], point_attrs={'cid': cid, 'fade': fade})
    # accommodation block aft: stepped decks with walkways and bulwarks, full-width bridge with wings and a glass
    # front, sun visor, monkey island with radar mast and scanners, a separate funnel with exhaust pipes and a
    # louvred casing, lifeboats in davits on both sides, external stairs. (No rng use: keeps the rest identical.)
    dh = MB()      # 0 deckhouse (windows), 1 white paint, 2 dark steel, 3 glass, 4 lifeboat, 5 galv
    x0 = SHIP_X0 + 12.0
    xf = x0 + 15.0                                  # house front (faces the bow)
    zl = [0.55 + 2.9 * n for n in range(6, 16)]     # deck levels aligned with the window bands (17.95 .. 44.05)
    zb = zl[-2]                                     # bridge deck floor (41.15)
    zt = zl[-1]                                     # wheelhouse roof (44.05)
    dh.bb(x0 + 1.5, yc - 15.0, SHIP_DECK, xf, yc + 15.0, zb, 0)                 # accommodation tower
    dh.bb(x0 - 0.5, yc - 17.0, SHIP_DECK, x0 + 14.0, yc + 17.0, zl[0], 0)       # wider lower house (stores, ECR)
    for z in zl[:-2]:
        dh.bb(x0 + 1.0, yc - 16.4, z - 0.22, xf + 1.1, yc + 16.4, z, 1)         # deck slab / walkway
        dh.bb(xf + 1.05, yc - 16.4, z, xf + 1.1, yc + 16.4, z + 0.95, 1)        # front bulwark
        for sy in (-1, 1):
            dh.bb(x0 + 1.0, yc + sy * 16.35, z, xf + 1.1, yc + sy * 16.4, z + 0.95, 1)   # side bulwarks
    # wheelhouse with full-width bridge wings
    dh.bb(x0 + 2.0, yc - 15.0, zb, xf + 0.6, yc + 15.0, zt, 0)
    for sy in (-1, 1):
        dh.bb(xf - 6.0, yc + sy * 15.0, zb, xf + 0.6, yc + sy * 24.0, zt, 0)
        dh.beam((xf - 3.0, yc + sy * 15.5, zb - 4.0), (xf - 3.0, yc + sy * 23.0, zb - 0.1), 0.45, 1)   # wing brace
        dh.bb(xf - 6.0, yc + sy * 23.9, zb + 1.0, xf + 0.6, yc + sy * 24.05, zt - 0.5, 3)       # wing-end windows
    dh.bb(x0 + 1.5, yc - 24.3, zb - 0.25, xf + 1.0, yc + 24.3, zb, 1)                     # bridge deck slab
    dh.bb(xf + 0.55, yc - 23.8, zb + 1.05, xf + 0.75, yc + 23.8, zt - 0.3, 3)             # bridge front glass
    for k in range(25):                                                                    # window mullions
        yy = yc - 23.8 + k * (47.6 / 24)
        dh.bb(xf + 0.7, yy - 0.06, zb + 1.05, xf + 0.8, yy + 0.06, zt - 0.3, 2)
    dh.bb(x0 + 1.5, yc - 24.6, zt, xf + 1.6, yc + 24.6, zt + 0.35, 1)                     # roof / sun visor
    # monkey island, radar mast, scanners
    dh.bb(x0 + 4.0, yc - 6.0, zt + 0.35, x0 + 11.0, yc + 6.0, zt + 1.4, 1)
    for sy in (-1, 1):
        dh.bb(x0 + 4.0, yc + sy * 5.95, zt + 1.4, x0 + 11.0, yc + sy * 6.0, zt + 2.4, 1)   # rail plating
    dh.beam((x0 + 7.0, yc, zt + 1.4), (x0 + 7.0, yc, SHIP_DECK + 44.2), 0.55, 1)           # mast
    for sy in (-1, 1):
        dh.beam((x0 + 5.0, yc + sy * 2.5, zt + 1.4), (x0 + 7.0, yc, zt + 8.5), 0.22, 1)     # mast stays
    dh.beam((x0 + 7.0, yc - 3.5, SHIP_DECK + 41.5), (x0 + 7.0, yc + 3.5, SHIP_DECK + 41.5), 0.25, 1)   # yardarm
    for (sx, sy, ww) in ((9.5, 3.2, 5.0), (9.0, -3.2, 3.6)):
        dh.box((x0 + sx, yc + sy, zt + 2.0), (0.5, 0.5, 1.2), 2)                            # scanner pedestal
        dh.box((x0 + sx, yc + sy, zt + 2.75), (0.5, ww, 0.3), 2)                            # radar scanner
    dh.box((x0 + 5.0, yc + 4.5, zt + 2.0), (0.9, 0.9, 1.2), 5)                              # satcom dome base
    dh.cyl((x0 + 5.0, yc + 4.5, zt + 3.0), 0.7, 1.0, 'z', 12, 1)                            # satcom radome
    # funnel: separate casing aft of the house, rounded front, louvres, dark top, three exhaust pipes
    fx0, fx1, fw = x0 - 10.0, x0 - 3.0, 5.0
    ztop = SHIP_DECK + 37.5
    dh.bb(fx0, yc - fw, SHIP_DECK, fx1, yc + fw, ztop, 1)
    dh.cyl((fx1, yc, (SHIP_DECK + ztop) / 2), fw, ztop - SHIP_DECK, 'z', 20, 1)
    dh.bb(fx0 - 0.05, yc - fw - 0.05, ztop - 2.2, fx1 + 0.05, yc + fw + 0.05, ztop, 2)     # soot band
    dh.cyl((fx1, yc, ztop - 1.1), fw + 0.05, 2.2, 'z', 20, 2)
    for sy in (-1, 1):
        for k in range(4):
            dh.bb(fx0 + 0.6 + k * 1.6, yc + sy * (fw + 0.02), SHIP_DECK + 24.0, fx0 + 1.8 + k * 1.6,
                  yc + sy * (fw + 0.06), SHIP_DECK + 28.0, 2)                               # vent louvres
    for (ex, ey, er) in ((fx0 + 2.0, -1.8, 0.75), (fx0 + 2.0, 1.8, 0.75), (fx0 + 4.4, 0.0, 0.5)):
        dh.cyl((ex, yc + ey, ztop + 1.4), er, 2.8, 'z', 12, 2)
    dh.bb(x0 - 3.0, yc - 3.0, SHIP_DECK + 30.0, x0 + 1.5, yc + 3.0, SHIP_DECK + 30.6, 1)     # funnel access bridge
    # lifeboats in davits (both sides, on the boat deck): orange hull, white sheer line, orange canopy
    zbd = zl[2]
    for sy in (-1, 1):
        ly = yc + sy * 18.6
        dh.bb(x0 + 3.0, ly - 1.25, zbd + 0.9, x0 + 11.0, ly + 1.25, zbd + 1.5, 4)               # keel / lower hull
        dh.bb(x0 + 2.4, ly - 1.5, zbd + 1.5, x0 + 11.6, ly + 1.5, zbd + 2.4, 4)                 # hull
        dh.bb(x0 + 2.35, ly - 1.55, zbd + 2.4, x0 + 11.65, ly + 1.55, zbd + 2.7, 1)             # white canopy line
        dh.bb(x0 + 2.9, ly - 1.35, zbd + 2.7, x0 + 11.1, ly + 1.35, zbd + 3.5, 4)               # canopy
        dh.bb(x0 + 3.8, ly - 0.9, zbd + 3.5, x0 + 10.2, ly + 0.9, zbd + 3.9, 4)                 # canopy crown
        dh.bb(x0 + 6.2, ly - 0.5, zbd + 3.9, x0 + 7.8, ly + 0.5, zbd + 4.4, 1)                  # hatch / steering
        for dx in (2.6, 11.4):
            dh.bb(x0 + dx - 0.5, yc + sy * 16.2, zbd, x0 + dx + 0.5, yc + sy * 17.2, zbd + 1.6, 1)   # davit base
            dh.beam((x0 + dx, yc + sy * 16.7, zbd + 1.4), (x0 + dx, ly + sy * 0.3, zbd + 6.2), 0.75, 1)  # arm
            dh.beam((x0 + dx, ly + sy * 0.3, zbd + 6.2), (x0 + dx, ly, zbd + 3.6), 0.1, 2)           # falls
        dh.bb(x0 + 13.0, ly - 1.0, zbd + 1.4, x0 + 15.5, ly + 1.0, zbd + 2.3, 4)              # rescue boat
        dh.bb(x0 + 12.95, ly - 1.05, zbd + 2.3, x0 + 15.55, ly + 1.05, zbd + 2.5, 1)
    # external stairs on the front face (zig-zag between walkways)
    for k, z in enumerate(zl[:-3]):
        ya, yb = (yc + 9.0, yc + 13.0) if k % 2 == 0 else (yc + 13.0, yc + 9.0)
        dh.beam((xf + 0.6, ya, z), (xf + 0.6, yb, z + 2.9 - 0.22), 0.7, 5, 0.12)
    # forecastle breakwater (V wall)
    fx = 128.0
    for s in (-1, 1):
        dh.beam((fx, yc + s * 18.0, 16.0), (fx + 10.0, yc, 16.0), 0.5, 1, 4.0)
    dh.build(name + '_deckhouse', [M['deckhouse'], M['crane'], M['steel_dark'], M['glass'], M['lifeboat'], M['galv']])
    # deck lights: masthead + a few warm floods
    lm = MB()
    lm.box((x0 + 7.0, yc, SHIP_DECK + 44.4), (0.5, 0.5, 0.5), 0)
    lm.box((SHIP_X1 - 6.0, yc, 18.5), (0.4, 0.4, 0.4), 0)
    lm.build(name + '_lamps', [M['lamp_warm']])
    point(name + '_mast', (x0 + 7.0, yc, SHIP_DECK + 45.0), 400.0, WARMW)
    point(name + '_bowlight', (SHIP_X1 - 6.0, yc, 19.0), 300.0, WARMW)
    return ob


# ----------------------------------------------------------------------------------------------------------------
# ship-to-shore cranes
# ----------------------------------------------------------------------------------------------------------------
YW, YL = 3.0, 33.5            # waterside / landside rail
BZ = 48.6                     # boom girder centre height (above quay deck)
BOOM_TIP = -62.0
BACKREACH = 56.0
APEX = (10.0, 84.0)
BOOM_UP_ANG = math.radians(80.0)


def _rot_boom(p, up):
    """rotate a point of the forward boom (y < YW) about the hinge when the boom is raised"""
    if not up:
        return p
    x, y, z = p
    dy, dz = y - YW, z - BZ
    a = BOOM_UP_ANG
    return (x, YW + dy * math.cos(a) + dz * math.sin(a), BZ - dy * math.sin(a) + dz * math.cos(a))


def crane_mesh(M, up):
    mb = MB()    # mi: 0 paint, 1 blue paint, 2 dark steel, 3 warm lamp, 4 amber, 5 glass, 6 cool lamp
    for sx in (-1, 1):
        x = sx * 9.0
        for y in (YW, YL):
            # bogie group on the rail, leg, leg foot
            mb.bb(x - 6.0, y - 0.9, 0.3, x + 6.0, y + 0.9, 2.4, 2)
            for wx in (-4.5, -1.5, 1.5, 4.5):
                mb.cyl((x + wx, y, 0.6), 0.55, 1.2, 'y', 10, 2)
            mb.bb(x - 1.5, y - 1.3, 2.4, x + 1.5, y + 1.3, 4.5, 1)
            mb.bb(x - 1.15, y - 1.15, 4.5, x + 1.15, y + 1.15, 44.0, 0)
        # side frame: sill beam, diagonals, upper longitudinal
        mb.bb(x - 0.9, YW, 17.0, x + 0.9, YL, 19.2, 0)
        mb.beam((x, YW + 1.0, 19.2), (x, 0.5 * (YW + YL), 43.5), 1.0, 0)
        mb.beam((x, YL - 1.0, 19.2), (x, 0.5 * (YW + YL), 43.5), 1.0, 0)
        mb.bb(x - 1.1, YW - 1.1, 43.5, x + 1.1, YL + 1.1, 46.8, 0)
        # A-frame and stays
        ax = sx * 7.5
        mb.beam((x, YW, 46.8), (ax, APEX[0], APEX[1]), 1.6, 0)
        mb.beam((x, YL, 46.8), (ax, APEX[0], APEX[1]), 1.6, 0)
        mb.beam((sx * 8.6, YW + 1.5, 65.0), (sx * 8.4, YL - 9.0, 65.0), 0.8, 0)
        mb.beam((ax, APEX[0], APEX[1]), (sx * 4.2, BACKREACH - 1.0, BZ + 1.6), 0.7, 0)
        for yb in (-28.0, BOOM_TIP + 4.0):
            mb.beam((ax, APEX[0], APEX[1]), _rot_boom((sx * 4.2, yb, BZ + 1.6), up), 0.55, 0)
        # boom girders: fixed part (hinge -> backreach)
        gx = sx * 4.2
        mb.bb(gx - 0.7, YW - 0.5, BZ - 1.6, gx + 0.7, BACKREACH, BZ + 1.6, 0)
        mb.bb(gx - 0.95, YW - 0.5, BZ + 1.6, gx + 0.95, BACKREACH, BZ + 1.75, 2)          # catwalk plate
        # forward boom girder (rotated if up), built as a beam between rotated ends
        a = _rot_boom((gx, YW - 0.5, BZ), up); b = _rot_boom((gx, BOOM_TIP, BZ), up)
        mb.beam(a, b, 1.4, 0, 3.2)
        a2 = _rot_boom((gx, YW - 0.5, BZ + 1.68), up); b2 = _rot_boom((gx, BOOM_TIP, BZ + 1.68), up)
        mb.beam(a2, b2, 1.9, 2, 0.15)
        # truss diagonals under the fixed girder
        for y0 in np.arange(YW, BACKREACH - 6.0, 6.0):
            mb.beam((gx, y0, BZ - 1.6), (gx, y0 + 6.0, BZ - 3.4), 0.35, 0)
    # portal top beams across the gantry
    for y in (YW, YL):
        mb.bb(-10.2, y - 1.3, 43.5, 10.2, y + 1.3, 46.8, 0)
    mb.box((0.0, APEX[0], APEX[1] + 0.4), (17.0, 2.0, 2.0), 0)
    # cross ties between the girders along fixed and forward boom
    for y in np.arange(YW + 6.0, BACKREACH, 7.0):
        mb.bb(-3.6, y - 0.3, BZ - 1.9, 3.6, y + 0.3, BZ - 1.3, 0)
    for y in np.arange(YW - 7.0, BOOM_TIP, -7.0):
        mb.beam(_rot_boom((-3.6, y, BZ - 1.6), up), _rot_boom((3.6, y, BZ - 1.6), up), 0.6, 0)
    mb.beam(_rot_boom((-4.9, BOOM_TIP + 0.5, BZ), up), _rot_boom((4.9, BOOM_TIP + 0.5, BZ), up), 1.2, 0, 3.2)
    # machinery house on the backreach, electrical room below it, lift shaft on a landside leg
    mb.bb(-6.8, 37.0, BZ + 1.8, 6.8, BACKREACH - 1.0, BZ + 9.2, 0)
    mb.bb(-6.9, 37.5, BZ + 9.2, 6.9, BACKREACH - 1.5, BZ + 9.6, 2)
    mb.bb(-4.0, 39.0, BZ + 9.6, -1.0, 43.0, BZ + 11.0, 2)
    mb.bb(10.4, YL - 0.9, 4.5, 12.2, YL + 0.9, 46.0, 0)
    # floodlights under the boom, on the portal and the machinery house (lamp heads; light comes from spots)
    for y in list(np.arange(-56.0, -4.0, 10.0)):
        for sx in (-1, 1):
            c = _rot_boom((sx * 4.2, y, BZ - 1.75), up)
            mb.box(c, (0.9, 0.6, 0.25), 6)
    for y in np.arange(8.0, 54.0, 10.0):
        for sx in (-1, 1):
            mb.box((sx * 4.2, y, BZ - 1.75), (0.9, 0.6, 0.25), 6)
    for sx in (-1, 1):
        for y in (YW, YL):
            mb.box((sx * 9.0, y + (1.45 if y == YL else -1.45), 42.0), (0.8, 0.25, 0.6), 3)
    # obstruction lights (steady): apex ends, boom tip, machinery house corners
    for sx in (-1, 1):
        mb.box((sx * 8.4, APEX[0], APEX[1] + 1.8), (0.45, 0.45, 0.45), 4)
        mb.box(_rot_boom((sx * 4.9, BOOM_TIP + 0.5, BZ + 2.0), up), (0.45, 0.45, 0.45), 4)
    return mb.mesh('crane_up' if up else 'crane_down',
                   [M['crane'], M['crane_blue'], M['steel_dark'], M['lamp_warm'], M['amber'], M['glass'],
                    M['lamp_cool']])


def trolley_mesh(M):
    mb = MB()   # local: origin at trolley centre on the girders' top
    mb.bb(-5.6, -3.6, 0.0, 5.6, 3.6, 2.6, 0)
    mb.bb(-5.7, -3.7, 2.6, 5.7, 3.7, 2.8, 1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.cyl((sx * 4.2, sy * 2.6, -0.1), 0.45, 0.6, 'y', 8, 1)
    # operator cab hanging outboard, glass front
    mb.bb(5.9, -1.8, -5.6, 8.6, 1.8, -2.4, 0)
    mb.bb(5.85, -1.85, -5.0, 8.65, -1.75, -2.9, 3)
    mb.bb(6.2, -1.2, -2.4, 8.2, 1.2, 0.2, 1)
    mb.box((7.2, 0.0, -5.8), (2.4, 2.2, 0.2), 4)      # cyan status light strip under the cab
    return mb.mesh('trolley', [M['crane'], M['steel_dark'], M['lamp_cool'], M['glass'], M['cyan']])


def spreader_mesh(M, loaded, gold=False):
    mb = MB()    # origin at spreader centre, length along X
    mb.bb(-6.0, -1.2, 0.0, 6.0, 1.2, 0.55, 0)
    mb.bb(-1.4, -1.1, 0.55, 1.4, 1.1, 1.8, 0)
    for sx in (-1, 1):
        mb.bb(sx * 6.0 - 0.25, -1.3, -0.15, sx * 6.0 + 0.25, 1.3, 0.6, 1)
    mb.box((0.0, 1.15, 1.2), (0.5, 0.1, 0.3), 2)      # status lamp on the headblock
    me = mb.mesh('spreader' + ('_l' if loaded else '') + ('_g' if gold else ''),
                 [M['sc_paint'], M['steel_dark'], M['gold'] if gold else M['amber']])
    return me


def rope_mesh(M):
    mb = MB()    # unit height (z 0..-1), scaled in z by the hoist length
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.bb(sx * 1.0 - 0.05, sy * 0.8 - 0.05, -1.0, sx * 1.0 + 0.05, sy * 0.8 + 0.05, 0.0, 0)
    return mb.mesh('ropes', [M['steel_dark']])


def build_cranes(M, rng):
    me_up = crane_mesh(M, True); me_dn = crane_mesh(M, False)
    me_tr = trolley_mesh(M); me_rp = rope_mesh(M)
    hero = 14.0
    for ci, (cx, down) in enumerate(CRANES):
        ob = link(bpy.data.objects.new(f'crane_{ci}', me_dn if down else me_up))
        ob.location = (cx, 0.0, GROUND)
        add_bevel(ob, 0.05)
        # lights: under the boom over the ship, over the apron, portal
        if down:
            spot(f'crane_{ci}_boomflood', (cx, -26.0, GROUND + BZ - 2.2), 16000.0, COOLW, 130.0, 0.7)
        spot(f'crane_{ci}_backflood', (cx, 40.0, GROUND + BZ - 2.2), 10000.0, COOLW, 140.0, 0.7)
        # trolley / ropes / spreader (+ box) animation; parked cranes keep the trolley on the backreach
        tr = link(bpy.data.objects.new(f'trolley_{ci}', me_tr))
        rp = link(bpy.data.objects.new(f'ropes_{ci}', me_rp))
        loaded = down and (ci % 2 == 0)
        gold = abs(cx - hero) < 1.0
        sp = link(bpy.data.objects.new(f'spreader_{ci}', spreader_mesh(M, loaded, gold)))
        bx = None
        if loaded:
            col = float(rng.random())
            bx = box_batch(f'cranebox_{ci}', [(0, 0, -BOX40[2] / 2 - 0.16)], [BOX40], [M['container']],
                           point_attrs={'cid': [col], 'fade': [0.1]})
            bx.parent = sp
        ph = TAU * KEYF / NF
        if down:
            off = 0.9 * ci
            ty = -22.0 + 9.0 * np.sin(ph + off)               # slow trolley drift over the ship
            hz = 30.0 + 7.0 * np.sin(ph + off + 1.2) ** 2 * (1 if loaded else 0.6) + (4.0 if loaded else 0.0)
        else:
            ty = np.full(len(KEYF), 46.0); hz = np.full(len(KEYF), 40.0)
        tz = GROUND + BZ + 1.75
        for o in (tr, rp, sp):
            keyframes(o, 'location', 0, np.full(len(KEYF), cx), KEYF)
            keyframes(o, 'location', 1, ty, KEYF)
        keyframes(tr, 'location', 2, np.full(len(KEYF), tz), KEYF)
        keyframes(rp, 'location', 2, np.full(len(KEYF), tz), KEYF)
        keyframes(rp, 'scale', 2, (tz - (GROUND + hz + 1.8)), KEYF)
        keyframes(sp, 'location', 2, GROUND + hz, KEYF)
        if gold:
            spot(f'crane_{ci}_goldspot', (0.0, 0.0, -2.0), 6000.0, GOLD, 22.0, 0.4, radius=0.3, parent=tr)


# ----------------------------------------------------------------------------------------------------------------
# yard: container blocks, straddle carriers, floodlight masts
# ----------------------------------------------------------------------------------------------------------------
def block_rows():
    rows = []
    for b in range(N_BLOCKS):
        x0 = YARD_X0 + b * BLOCK_P
        for r in range(int(BLOCK_W // ROW_P)):
            rows.append(x0 + ROW_P / 2 + r * ROW_P)
    return rows


ROW_X = block_rows()


def build_yard(M, rng, busy_rows):
    C = []; S = []; cid = []; fade = []
    for xi, x in enumerate(ROW_X):
        nslot = N_SLOT
        # long runs of similar height (stacks are filled by row), some empty slots
        fill = rng.random()
        run_t = int(rng.integers(1, 4)); run_left = 0
        for s in range(nslot):
            if run_left <= 0:                      # stacks are built in runs: same height for a few slots
                run_t = int(rng.choice([0, 1, 2, 2, 3, 3] if xi not in busy_rows else [0, 1, 2, 2]))
                run_left = int(rng.integers(2, 7))
            run_left -= 1
            y = YARD_Y0 + 6.4 + s * 12.8
            if xi in busy_rows:
                maxt = 2
            else:
                maxt = 3
            u = rng.random()
            tiers = 0 if u < 0.04 + 0.12 * (1 - fill) else run_t - (1 if (u > 0.9 and run_t > 0) else 0)
            tiers = min(tiers, maxt)
            for k in range(tiers):
                z = GROUND + BOX40[2] / 2 + k * TIER + 0.01
                if rng.random() < 0.22:          # a pair of 20 ft boxes in this slot
                    for dy in (-3.06, 3.06):
                        C.append((x, y + dy, z)); S.append((BOX40[1], 6.06, BOX40[2]))
                        cid.append(rng.random()); fade.append(rng.random() ** 3)
                else:
                    C.append((x, y, z)); S.append((BOX40[1], BOX40[0], BOX40[2]))
                    cid.append(rng.random()); fade.append(rng.random() ** 3)
    # import/export buffer under the crane backreach
    for cx, down in CRANES:
        if not down:
            continue
        for k in range(int(rng.integers(1, 4))):
            x = cx - 13.0 + k * 13.0
            C.append((x, 56.0 + 0.0, GROUND + BOX40[2] / 2)); S.append((BOX40[0], BOX40[1], BOX40[2]))
            cid.append(rng.random()); fade.append(rng.random() ** 3)
    box_batch('yard_boxes', C, S, [M['container']], point_attrs={'cid': cid, 'fade': fade})
    # hatch covers set down on the apron landside of the parked cranes
    hb = MB()
    for x in (-420.0, -396.0, 300.0):
        hb.bb(x - 6.5, 6.0, GROUND, x + 6.5, 20.0, GROUND + 1.6, 0)
    hb.build('apron_hatches', [M['hatch']])


def carrier_mesh(M, mode):
    """mode: 'empty' (spreader high), 'low' (box carried low), 'high' (box lifted over a 2-high stack)"""
    mb = MB()   # mi: 0 paint, 1 dark, 2 tyre, 3 amber, 4 cyan, 5 warm lamp
    for sy in (-1, 1):
        y = sy * 1.95
        mb.bb(-4.7, y - 0.35, 1.3, 4.7, y + 0.35, 2.1, 1)
        for wx in (-3.7, -1.25, 1.25, 3.7):
            mb.cyl((wx, y, 0.62), 0.62, 0.5, 'y', 12, 2)
        for lx in (-3.9, 3.9):
            mb.bb(lx - 0.42, y - 0.32, 2.1, lx + 0.42, y + 0.32, 11.6, 0)
        mb.beam((-3.5, y, 2.6), (3.5, y, 10.6), 0.32, 0)
        mb.bb(-4.8, y - 0.42, 11.6, 4.8, y + 0.42, 12.6, 0)
        mb.bb(-3.0, y + sy * 0.43 - 0.03, 11.9, 3.0, y + sy * 0.43 + 0.03, 12.15, 4)   # cyan status strip
        mb.box((4.85, y, 2.6), (0.12, 0.35, 0.25), 5)                                   # headlights
        mb.box((-4.85, y, 2.6), (0.12, 0.35, 0.25), 3)                                  # rear (amber)
    for lx in (-4.35, 4.35):
        mb.bb(lx - 0.42, -2.37, 11.6, lx + 0.42, 2.37, 12.6, 0)
    mb.bb(-4.2, -2.1, 12.6, 0.6, 2.1, 14.0, 0)       # power pack housing
    mb.bb(-4.0, -1.9, 14.0, -1.0, 1.9, 14.3, 1)
    mb.bb(1.0, -1.6, 12.6, 3.6, 1.6, 13.5, 1)         # radiator / electrics
    mb.box((-3.7, 1.6, 14.55), (0.35, 0.35, 0.35), 3)  # amber beacons (steady)
    mb.box((-3.7, -1.6, 14.55), (0.35, 0.35, 0.35), 3)
    # driverless detail: hub caps, wheel bogie housings, hoist cylinders, lidar / radar pods, ladder, louvres
    for sy in (-1, 1):
        y = sy * 1.95
        for wx in (-3.7, -1.25, 1.25, 3.7):
            mb.cyl((wx, y + sy * 0.27, 0.62), 0.42, 0.04, 'y', 12, 0)                    # painted rims
            mb.cyl((wx, y + sy * 0.29, 0.62), 0.14, 0.04, 'y', 8, 7)                     # hub
        for bx in (-2.475, 2.475):
            mb.bb(bx - 1.9, y - 0.3, 1.1, bx + 1.9, y + 0.3, 1.32, 1)                   # bogie beams
        for lx in (-3.9, 3.9):
            mb.cyl((lx + (0.62 if lx < 0 else -0.62), y, 7.0), 0.13, 8.4, 'z', 8, 6)    # hoist cylinders
            mb.box((lx, y + sy * 0.38, 6.5), (0.3, 0.08, 0.22), 1)                       # leg radar
            mb.box((lx, y + sy * 0.43, 6.5), (0.16, 0.02, 0.08), 9)                      # radar status lamp
            mb.bb(lx - 0.43, y - 0.33, 2.15, lx + 0.43, y + 0.33, 2.75, 8)               # hi-vis band on the leg
            mb.box((lx + (0.5 if lx > 0 else -0.5), y, 2.3), (0.18, 0.25, 0.18), 1)       # bumper lidar
        mb.bb(-4.25, y + sy * 0.34, 2.2, -4.2, y + sy * 0.38, 11.5, 6)                    # ladder stiles
        mb.bb(-3.6, y + sy * 0.34, 2.2, -3.55, y + sy * 0.38, 11.5, 6)
        for z in np.arange(2.6, 11.4, 0.9):
            mb.bb(-4.25, y + sy * 0.34, z, -3.55, y + sy * 0.38, z + 0.05, 6)
        mb.bb(-4.0, sy * 2.1, 12.75, 0.4, sy * 2.14, 13.8, 7)                            # power-pack louvres
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.cyl((sx * 4.4, sy * 2.2, 12.82), 0.16, 0.25, 'z', 10, 1)                  # roof lidar pucks
            mb.cyl((sx * 4.4, sy * 2.2, 12.86), 0.165, 0.05, 'z', 10, 4)                 # lidar window ring
            mb.box((sx * 3.0, sy * 1.95, 11.57), (0.8, 0.3, 0.06), 9)                    # downward work lights
    for sy in (-1, 1):
        mb.bb(-4.7, sy * 1.95 + sy * 0.36, 1.45, 4.7, sy * 1.95 + sy * 0.4, 1.95, 8)       # hi-vis band on the sill
    mb.bb(-4.8, -0.08, 14.3, -3.0, 0.08, 15.2, 6)                                         # antenna mast
    mb.cyl((-3.9, 0.0, 15.3), 0.18, 0.25, 'z', 10, 1)                                     # GNSS antenna
    hz = {'empty': 10.4, 'low': 3.35, 'high': 8.3}[mode]
    mb.bb(-5.9, -1.25, hz, 5.9, 1.25, hz + 0.45, 1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.bb(sx * 3.0 - 0.04, sy * 1.2 - 0.04, hz + 0.45, sx * 3.0 + 0.04, sy * 1.2 + 0.04, 11.6, 1)
            mb.bb(sx * 5.9 - 0.18, sy * 1.25 - 0.18, hz - 0.12, sx * 5.9 + 0.18, sy * 1.25 + 0.18, hz + 0.05, 6)   # twistlock boxes
    for sx in (-1, 1):
        mb.bb(sx * 5.6 - 0.3, -1.3, hz + 0.45, sx * 5.6 + 0.3, 1.3, hz + 0.75, 6)              # end beams
    return mb.mesh('sc_' + mode, [M['sc_paint'], M['sc_dark'], M['tyre'], M['amber'], M['cyan'], M['lamp_warm'],
                                  M['galv'], M['steel_dark'], M['hivis'], M['sc_lamp']]), hz


def loop_path(xa, xb, ya, yb, r=12.0):
    """counter-clockwise rounded rectangle; returns dense points"""
    pts = []
    def arc(cx, cy, a0, a1):
        for a in np.linspace(a0, a1, 16, endpoint=False):
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    def seg(p0, p1, n):
        for t in np.linspace(0, 1, n, endpoint=False):
            pts.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t))
    seg((xa + r, ya), (xb - r, ya), 60); arc(xb - r, ya + r, -math.pi / 2, 0)
    seg((xb, ya + r), (xb, yb - r), 60); arc(xb - r, yb - r, 0, math.pi / 2)
    seg((xb - r, yb), (xa + r, yb), 60); arc(xa + r, yb - r, math.pi / 2, math.pi)
    seg((xa, yb - r), (xa, ya + r), 60); arc(xa + r, ya + r, math.pi, 1.5 * math.pi)
    P = np.array(pts + [pts[0]])
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    return P, s


def sample_path(P, s, d):
    L = s[-1]
    d = np.mod(d, L)
    x = np.interp(d, s, P[:, 0]); y = np.interp(d, s, P[:, 1])
    e = 1.5
    x2 = np.interp(np.mod(d + e, L), s, P[:, 0]); y2 = np.interp(np.mod(d + e, L), s, P[:, 1])
    x1 = np.interp(np.mod(d - e, L), s, P[:, 0]); y1 = np.interp(np.mod(d - e, L), s, P[:, 1])
    return x, y, np.unwrap(np.arctan2(y2 - y1, x2 - x1))


CARRIED = []


def add_carrier(name, me, x, y, hd, M, light=False, box=False, box_i=None):
    ob = link(bpy.data.objects.new(name, me))
    if box:
        hz = CARRY_HZ[me.name]
        bi = box_i if box_i is not None else len(bpy.data.objects) % len(CARRIED)
        bo = link(bpy.data.objects.new(name + '_box', CARRIED[bi]))
        bo.parent = ob
        bo.location = (0.0, 0.0, hz - 0.02 - BOX40[2] / 2)
    if np.ndim(x) == 0:
        ob.location = (x, y, GROUND); ob.rotation_euler = (0, 0, hd)
    else:
        keyframes(ob, 'location', 0, x, KEYF)
        keyframes(ob, 'location', 1, y, KEYF)
        keyframes(ob, 'location', 2, np.full(len(KEYF), GROUND), KEYF)
        keyframes(ob, 'rotation_euler', 2, hd, KEYF)
    if light:
        spot(name + '_head', (4.9, 0.0, 9.0), 1400.0, WARMW, 70.0, 0.6, rot=(0.0, math.radians(-40.0), 0.0),
             radius=0.25, parent=ob)
    return ob


CARRY_HZ = {}


def build_carriers(M, rng, busy_rows):
    me = {}
    for m in ('empty', 'low', 'high'):
        me[m], hz = carrier_mesh(M, m)
        CARRY_HZ[me[m].name] = hz
    pal = [0.16, 0.47, 0.34, 0.03, 0.53, 0.41, 0.59, 0.22, 0.66, 0.09]     # blue, orange, white, red-brown, ochre..
    for i in range(10):
        rng.random(); rng.random()                                         # keep the rng stream unchanged
        CARRIED.append(box_batch_mesh(f'carried_{i}', [(0, 0, 0)], [BOX40], [M['container']],
                                      point_attrs={'cid': [pal[i]], 'fade': [0.05]}))
    loops = [(ROADS[0], ROADS[2]), (ROADS[3], ROADS[5]), (ROADS[6], ROADS[8])]
    t = KEYF / NF
    n_on = 0
    for li, (xa, xb) in enumerate(loops):
        P, s = loop_path(xa, xb, APRON_LANE, BACK_LANE)
        L = s[-1]
        N = int(round(L / 36.0 / 2.0)) * 2
        sp = L / N
        for k in range(N):
            d = k * sp + 2.0 * sp * t + 5.0 * li     # two spacings per 10 s: loaded / empty alternate
            x, y, hd = sample_path(P, s, d)
            # all boxes on one loop share a colour: carrier k+2 takes carrier k's place after 10 s
            add_carrier(f'sc_loop{li}_{k}', me['low'] if k % 2 == 0 else me['empty'], x, y, hd, M,
                        box=(k % 2 == 0), box_i=li)
            n_on += 1
    # carriers shuttling on the other roads (in and out, smooth loop)
    for ri in (1, 4, 7, 9):
        xr = ROADS[ri]
        for j, (yc, amp) in enumerate(((140.0, 40.0), (250.0, 30.0))):
            ph = TAU * t + ri * 1.3 + j * 2.1
            y = yc + amp * np.sin(ph)
            hd = np.full(len(KEYF), math.pi / 2)      # straddle carriers drive both ways without turning
            add_carrier(f'sc_road{ri}_{j}', me['low'], np.full(len(KEYF), xr), y, hd, M, box=True)
    # carriers working inside blocks, straddling rows (slow in-row moves)
    for j, xi in enumerate(busy_rows):
        x = ROW_X[xi]
        yc = YARD_Y0 + 30.0 + (j * 37.0) % 170.0
        ph = TAU * t + j * 0.77
        y = yc + 6.0 * np.sin(ph)
        add_carrier(f'sc_row{j}', me['high'] if j % 2 else me['empty'], np.full(len(KEYF), x), y,
                    np.full(len(KEYF), math.pi / 2), M, box=bool(j % 2))
    # carriers waiting under the cranes for a box
    for ci, (cx, down) in enumerate(CRANES):
        if down:
            add_carrier(f'sc_wait{ci}', me['empty'], cx + 3.0, WAIT_LANE, 0.0, M)


def build_masts(M):
    mb = MB()
    lamps = MB()
    xs = [YARD_X0 - 12.0] + [r + 8.5 for r in ROADS] + [-YARD_X0 + 12.0]
    k = 0
    for x in xs:
        for y in (70.0, 0.5 * (YARD_Y0 + YARD_Y1), YARD_Y1 + 8.0):
            if y != 70.0 and y != YARD_Y1 + 8.0 and k % 2:
                k += 1
                continue
            mb.cyl((x, y, GROUND + 17.5), 0.45, 35.0, 'z', 10, 0)
            mb.bb(x - 2.2, y - 2.2, GROUND + 35.0, x + 2.2, y + 2.2, GROUND + 35.6, 0)
            for a in range(6):
                ang = a * TAU / 6
                lamps.box((x + 1.7 * math.cos(ang), y + 1.7 * math.sin(ang), GROUND + 34.8), (0.9, 0.9, 0.25), 0)
            warm = (k % 3) != 1
            spot(f'mast_{k}', (x, y, GROUND + 34.5), 52000.0, WARMW if warm else COOLW, 118.0, 0.45, radius=1.2)
            k += 1
    mb.build('masts', [M['galv']])
    lamps.build('mast_lamps', [M['lamp_warm']])


# ----------------------------------------------------------------------------------------------------------------
# distant terminal across the bay (depth cue in the haze)
# ----------------------------------------------------------------------------------------------------------------
def build_far_terminal(M, rng):
    mb = MB()
    mb.bb(500.0, -2700.0, -3.0, 4200.0, -1900.0, 3.0, 0)
    mb.build('far_land', [M['hatch']])
    me_up = bpy.data.meshes.get('crane_up')
    for i in range(6):
        ob = link(bpy.data.objects.new(f'far_crane_{i}', me_up))
        ob.location = (700.0 + i * 130.0, -1900.0, 4.0)
        ob.rotation_euler = (0, 0, math.pi)
    C = []; S = []; cid = []; fade = []
    for i in range(400):
        x = 600.0 + rng.random() * 1100.0; y = -2400.0 + rng.random() * 380.0
        C.append((x, y, 4.0 + 1.3 + 2.62 * int(rng.integers(0, 3)))); S.append(BOX40)
        cid.append(rng.random()); fade.append(0.4)
    box_batch('far_boxes', C, S, [M['container']], point_attrs={'cid': cid, 'fade': fade})
    for i in range(5):
        spot(f'far_mast_{i}', (650.0 + i * 260.0, -2200.0, 40.0), 90000.0, WARMW, 150.0, 0.5, radius=2.0)


# ----------------------------------------------------------------------------------------------------------------
# world, haze, camera, render
# ----------------------------------------------------------------------------------------------------------------
class WT(NT):
    def __init__(self, world):
        self.m = world
        self.nt = world.node_tree
        self.nt.nodes.clear()
        self.out = self.n('ShaderNodeOutputWorld')


def build_world(scene):
    w = bpy.data.worlds.new('sky')
    scene.world = w
    t = WT(w)
    d = t.n('ShaderNodeTexCoord').outputs['Generated']
    sky = sky_node(t.nt.nodes)
    t.l(d, sky.inputs['Vector'])
    dz = t.xyz(d)[2]
    # indigo/violet lift away from the horizon so the sky (and its reflections) sit in the brand
    lift = t.ss(dz, 0.0, 0.5)
    c = t.mix(t.math('MULTIPLY', lift, 0.55), sky.outputs['Color'], (0.92, 0.78, 1.15, 1), 'MULTIPLY')
    c = t.mix(1.0, c, (SKY_STRENGTH, SKY_STRENGTH, SKY_STRENGTH, 1.0), 'MULTIPLY')
    # sea haze swallows the lowest few degrees of sky (same colour the distance haze on surfaces uses)
    hz = t.math('SUBTRACT', 1.0, t.ss(dz, -0.01, 0.07))
    c = t.mix(t.math('MULTIPLY', hz, 0.85), c, haze_colour(t, d))
    bg = t.n('ShaderNodeBackground', Strength=1.0)
    t.l(c, bg.inputs['Color'])
    t.l(bg.outputs[0], t.out.inputs['Surface'])
    # residual sun just under the horizon: very weak, very warm
    ld = bpy.data.lights.new('sun', 'SUN')
    ld.energy = 0.25
    ld.color = (1.0, 0.45, 0.22)
    ld.angle = math.radians(1.5)
    sun = bpy.data.objects.new('sun', ld)
    sun.rotation_mode = 'QUATERNION'
    sun.rotation_quaternion = SUN_DIR.to_track_quat('Z', 'Y')
    link(sun)


CAM_BASE = (-120.0, 560.0, 150.0)
TGT_BASE = (-30.0, -40.0, 12.0)


def build_camera(scene):
    cd = bpy.data.cameras.new('cam')
    cd.lens = 30.0
    cd.sensor_width = 36.0
    cd.clip_start = 1.0; cd.clip_end = 40000.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = 5.6
    cam = bpy.data.objects.new('cam', cd)
    link(cam)
    scene.camera = cam
    tgt = bpy.data.objects.new('cam_target', None)
    link(tgt)
    cd.dof.focus_object = tgt
    # slow orbit: the drone travels a closed ellipse around the berth while the aim point drifts with it
    w = '((frame-1)*0.020943951023931956)'      # 2*pi/300
    b = CAM_BASE
    exprs = {0: f'{b[0]} + 70*sin({w})', 1: f'{b[1]} - 26*cos({w})', 2: f'{b[2]} + 5*sin({w}+0.7)'}
    for i, e in exprs.items():
        fc = cam.driver_add('location', i); fc.driver.type = 'SCRIPTED'; fc.driver.expression = e
    tb = TGT_BASE
    texp = {0: f'{tb[0]} - 22*sin({w})', 1: f'{tb[1]} + 8*cos({w})', 2: f'{tb[2]}'}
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
    c.seed = 7
    c.use_animated_seed = True
    c.max_bounces = 1; c.diffuse_bounces = 0; c.glossy_bounces = 1; c.transmission_bounces = 0
    c.volume_bounces = 0; c.transparent_max_bounces = 4
    c.sample_clamp_direct = 0.0; c.sample_clamp_indirect = 3.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False; c.caustics_refractive = False
    c.use_light_tree = True
    c.light_sampling_threshold = 0.05
    vs = scene.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    vs.exposure = 0.35
    scene.display_settings.display_device = 'sRGB'


# ----------------------------------------------------------------------------------------------------------------
# post: gentle lens imperfections and grade (vignette, faint lateral CA, fine grain, indigo toe)
# ----------------------------------------------------------------------------------------------------------------
_POST = {}


def post(path, frame):
    from PIL import Image
    img = Image.open(path).convert('RGB')
    W, H = img.size
    if (W, H) not in _POST:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        nx = (xx - W / 2) / (W / 2); ny = (yy - H / 2) / (H / 2)
        _POST[(W, H)] = (1.0 - 0.18 * (0.75 * (nx * nx + ny * ny)) ** 1.3)[..., None]
    vig = _POST[(W, H)]
    # faint lateral chromatic aberration: red scaled up, blue down by ~0.06 % about the centre (C resampler)
    r, g, b = img.split()
    def scaled(ch, k):
        w2, h2 = int(round(W * k)), int(round(H * k))
        big = ch.resize((w2, h2), Image.BILINEAR)
        if k >= 1:
            x0 = (w2 - W) // 2; y0 = (h2 - H) // 2
            return big.crop((x0, y0, x0 + W, y0 + H))
        out = ch.copy(); out.paste(big, ((W - w2) // 2, (H - h2) // 2)); return out
    img = Image.merge('RGB', (scaled(r, 1.0012), g, scaled(b, 0.9988)))
    out = np.asarray(img).astype(np.float32) / 255.0
    out *= vig
    lum = out.mean(-1, keepdims=True)
    toe = (1.0 - np.clip(lum / 0.35, 0, 1)) ** 2
    out += toe * np.array([0.010, 0.004, 0.026], np.float32)          # indigo in the deep shadows
    rng = np.random.default_rng(1000 + frame)
    gr = rng.standard_normal((H, W), dtype=np.float32)
    out += gr[..., None] * (0.011 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1))))
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=2)


# ----------------------------------------------------------------------------------------------------------------
def build_scene(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, args)
    rng = np.random.default_rng(20261212)
    M = materials()
    build_world(scene)
    build_land(M)
    build_water(M)
    build_breakwater(M)
    build_ship(M, rng, crane_xs=[cx for cx, d in CRANES if d])
    build_cranes(M, rng)
    busy = sorted(set(int(v) for v in rng.choice(len(ROW_X), 14, replace=False)))
    build_yard(M, rng, busy)
    build_carriers(M, rng, busy)
    build_masts(M)
    build_far_terminal(M, rng)
    build_camera(scene)
    return scene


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
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    T_START = time.time()
    scene = build_scene(args)
    if args.threads:
        scene.render.threads_mode = 'FIXED'; scene.render.threads = args.threads
    for f in range(args.start, args.end + 1):
        t0 = time.time()
        scene.frame_set(f)
        path = os.path.join(args.out, f'frame_{f:04d}.png')
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        t1 = time.time()
        post(path, f)
        print(f'wrote {path} in {time.time() - t0:.1f}s (render {t1 - t0:.1f}s, post {time.time() - t1:.1f}s, '
              f'build {t0 - T_START:.1f}s)', flush=True)


if __name__ == '__main__':
    main()
