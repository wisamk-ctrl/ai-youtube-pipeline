#!/usr/bin/env python3
"""saudi-desert-buildout: aerial orbit over a giant AI data-centre construction site in red Najdi desert.

Morning, low winter sun from the east-south-east. Steel frame of a 200 m x 64 m data hall going up on its slab,
three tower cranes slewing, stacked air-cooled chiller modules in the laydown yard, a haul road with dump trucks
raising dust, low earth-toned Najdi buildings and palm groves in the middle distance, and a layered limestone
escarpment on the horizon.

Everything is built from code (no .blend, no downloaded assets) and rendered with Cycles.

    python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Frames are 1-based; 300 frames = 10 s at 30 fps, seamless loop (frame 301 == frame 1):
camera path and crane slewing are periodic functions of the frame; the trucks run a closed haul loop, evenly
spaced, and each covers exactly one spacing in 10 s, so the convoy at frame 301 is the convoy at frame 1.
"""
import argparse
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
WARMW = (1.0, 0.80, 0.62, 1.0)
FOG_DIST = 6500.0                       # metres for 63 % haze
FOG_COOL = (0.62, 0.58, 0.80, 1.0)      # shadowed-side haze: violet-indigo (brand ambient)
FOG_WARM = (1.0, 0.74, 0.52, 1.0)       # toward the sun: warm dust
FOG_I0, FOG_I1 = 0.22, 0.30

# winter morning sun over Najd: azimuth ~100 deg (east, slightly south), 10 deg high
SUN_ELEV = math.radians(10.0)
SUN_ROT = math.radians(100.0)
SUN_DIR = Vector((math.sin(SUN_ROT) * math.cos(SUN_ELEV), math.cos(SUN_ROT) * math.cos(SUN_ELEV), math.sin(SUN_ELEV)))


# ----------------------------------------------------------------------------------------------------------------
# deterministic numpy noise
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
    s = np.zeros_like(x, dtype=np.float64); amp = 0.5; f = 1.0; norm = 0.0
    for o in range(octaves):
        s += amp * vnoise(x * f, y * f, seed + o * 17)
        norm += amp; amp *= 0.5; f *= 2.03
    return s / norm


def ridged(x, y, octaves, seed):
    s = np.zeros_like(x, dtype=np.float64); amp = 0.5; f = 1.0; norm = 0.0
    for o in range(octaves):
        n = 1.0 - np.abs(2.0 * vnoise(x * f, y * f, seed + o * 13) - 1.0)
        s += amp * n * n; norm += amp; amp *= 0.5; f *= 2.1
    return s / norm


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def sd_box(x, y, b):
    cx = 0.5 * (b[0] + b[2]); cy = 0.5 * (b[1] + b[3])
    hx = 0.5 * (b[2] - b[0]); hy = 0.5 * (b[3] - b[1])
    dx = np.abs(x - cx) - hx; dy = np.abs(y - cy) - hy
    return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0)


def sd_poly(x, y, pts, closed=False):
    pts = list(pts) + ([pts[0]] if closed else [])
    d = np.full_like(x, 1e9, dtype=np.float64)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        px = x - ax; py = y - ay; vx = bx - ax; vy = by - ay
        t = np.clip((px * vx + py * vy) / (vx * vx + vy * vy), 0, 1)
        d = np.minimum(d, np.hypot(px - vx * t, py - vy * t))
    return d


# ----------------------------------------------------------------------------------------------------------------
# layout (metres; X east, Y north, Z up). Site centre at the origin.
# ----------------------------------------------------------------------------------------------------------------
SITE = (-270.0, -200.0, 300.0, 200.0)              # graded construction pad
BLD = (-160.0, -48.0, 160.0, 48.0)                  # data hall footprint
VILLAGE = (-200.0, 980.0, 340.0, 1300.0)            # Najdi village, graded
FARM = (440.0, 1300.0, 840.0, 1520.0)               # palm grove / farm plot
# haul road centreline: from the site's east turning bulb out north-east into the dunes (closed loop is built on it)
HAUL_C = [(262.0, -20.0), (330.0, 60.0), (430.0, 210.0), (560.0, 420.0), (700.0, 640.0), (820.0, 860.0),
          (900.0, 1060.0)]
ACCESS = [(-270.0, -150.0), (-420.0, -260.0), (-700.0, -420.0), (-1200.0, -640.0), (-2400.0, -1100.0)]


def flat_mask(x, y):
    m = smoothstep(90.0, 0.0, sd_box(x, y, SITE))
    m = np.maximum(m, smoothstep(80.0, 0.0, sd_box(x, y, VILLAGE)))
    m = np.maximum(m, smoothstep(70.0, 0.0, sd_box(x, y, FARM)))
    m = np.maximum(m, smoothstep(45.0, 14.0, sd_poly(x, y, HAUL_C)))
    m = np.maximum(m, smoothstep(40.0, 9.0, sd_poly(x, y, ACCESS)))
    return m


def dune_profile(p):
    f = p - np.floor(p)
    k = 0.72
    prof = np.where(f < k, 0.5 - 0.5 * np.cos(np.pi * f / k), 0.5 + 0.5 * np.cos(np.pi * (f - k) / (1 - k)))
    return prof ** 1.25


def escarp_profile(d, H=230.0, du=160.0, upk=1.0):
    """Tuwaiq-like cliffed escarpment vs signed distance d (positive = into the plateau)."""
    talus = 0.26 * H * smoothstep(-320.0, 30.0, d) ** 1.6
    low = 0.40 * H * smoothstep(10.0, 40.0, d)
    mid = 0.06 * H * smoothstep(40.0, du, d)
    up = 0.24 * H * smoothstep(du, du + 28.0, d) * upk
    back = 0.04 * H * smoothstep(du + 30.0, du + 900.0, d)
    return talus + low + mid + up + back


BUTTES = [(-1700.0, 1950.0, 140.0)]


def terrain_h(x, y):
    r = np.hypot(x, y)
    swell = 7.0 * (fbm(x / 2600.0, y / 2600.0, 3, 5) - 0.5) + 1.6 * (fbm(x / 420.0, y / 420.0, 3, 7) - 0.5)
    th = math.radians(18.0)
    u = x * math.cos(th) + y * math.sin(th)
    v = -x * math.sin(th) + y * math.cos(th)
    wx = fbm(x / 1300.0, y / 1300.0, 3, 3) - 0.5
    wy = fbm(x / 520.0 + 7.3, y / 520.0, 3, 9) - 0.5
    p = v / 240.0 + 1.3 * wx + 0.5 * wy
    seg = smoothstep(0.28, 0.72, fbm(u / 330.0, v / 520.0, 3, 31))
    amp = 3.0 + 15.0 * smoothstep(250.0, 1600.0, r)
    dunes = amp * dune_profile(p) * (0.25 + 0.75 * seg)
    p2 = v / 70.0 + 3.0 * wy
    dunes += (0.6 + 1.6 * smoothstep(200.0, 900.0, r)) * dune_profile(p2) * smoothstep(0.4, 0.7, fbm(u / 120, v / 160, 2, 41))
    plain = smoothstep(0.30, 0.55, fbm(x / 1900.0 + 3.1, y / 1900.0, 2, 11))   # gravel plain patches
    h = swell + dunes * (0.45 + 0.55 * plain)
    # escarpment across the northern horizon
    yc = 2350.0 + 230.0 * np.sin(x / 1650.0 + 0.7) + 300.0 * (fbm(x / 1200.0, 0.37 + 0 * x, 3, 23) - 0.5)
    d = y - yc + 380.0 * (fbm(x / 650.0, y / 650.0, 4, 29) - 0.5)
    Hh = 170.0 + 110.0 * fbm(x / 2300.0, 1.7 + 0 * x, 2, 77)
    du = 90.0 + 190.0 * fbm(x / 800.0, y / 800.0, 2, 83)
    upk = 0.25 + 0.75 * smoothstep(0.35, 0.62, fbm(x / 700.0 + 9.1, y / 700.0, 3, 87))
    esc = escarp_profile(d, Hh, du, upk)
    cz = smoothstep(-80.0, 20.0, d) * smoothstep(du + 60.0, 0.0, d)
    gw = 40.0 * (fbm(x / 300.0, y / 300.0, 2, 93) - 0.5)
    gm = smoothstep(0.35, 0.75, fbm(x / 450.0, y / 450.0, 2, 95))
    esc = esc - 26.0 * ridged((x + gw) / 75.0, y / 220.0, 3, 91) ** 2.5 * cz * (0.3 + 0.7 * gm)
    wadi = smoothstep(0.80, 0.96, ridged(x / 650.0, y / 900.0, 3, 37)) * smoothstep(-40.0, 120.0, d)
    esc = esc * (1.0 - 0.55 * wadi)
    for bx, by, br in BUTTES:
        dd = br - np.hypot((x - bx) * 0.6, (y - by) * 1.4) + 110.0 * (fbm(x / 120.0, y / 120.0, 3, 51) - 0.5)
        esc = np.maximum(esc, 0.82 * escarp_profile(dd - 5.0))
    pl = smoothstep(-260.0, 60.0, d)
    h = h * (1.0 - 0.8 * pl) + esc + 3.0 * (fbm(x / 160.0, y / 160.0, 3, 61) - 0.5) * smoothstep(150, 300, d)
    m = flat_mask(x, y)
    return h * (1.0 - m) + (0.25 * (fbm(x / 60.0, y / 60.0, 2, 71) - 0.5)) * m


def th1(x, y):
    return float(terrain_h(np.array([x], float), np.array([y], float))[0])


# ----------------------------------------------------------------------------------------------------------------
# blender helpers
# ----------------------------------------------------------------------------------------------------------------
def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mesh_object(name, verts, faces, mats=(), mat_idx=None, smooth=False, attrs=None, do_link=True):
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
    return link(ob) if do_link else ob


class MB:
    """Accumulates boxes / beams / cylinders into one mesh."""
    BOXF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

    def __init__(self):
        self.v = []; self.f = []; self.mi = []; self.n = 0

    def _add(self, verts, faces, mi):
        verts = np.asarray(verts, float)
        self.v.append(verts)
        for f in faces:
            self.f.append([i + self.n for i in f]); self.mi.append(mi)
        self.n += len(verts)

    def box(self, c, s, rz=0.0, mi=0):
        hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
        p = np.array([[-hx, -hy, -hz], [hx, -hy, -hz], [hx, hy, -hz], [-hx, hy, -hz],
                      [-hx, -hy, hz], [hx, -hy, hz], [hx, hy, hz], [-hx, hy, hz]])
        if rz:
            cz, sz = math.cos(rz), math.sin(rz)
            p = p @ np.array([[cz, sz, 0], [-sz, cz, 0], [0, 0, 1]])
        self._add(p + np.asarray(c), self.BOXF, mi)

    def beam(self, a, b, w, mi=0, h=None, roll_up=None):
        a = np.asarray(a, float); b = np.asarray(b, float)
        d = b - a; L = np.linalg.norm(d)
        if L < 1e-6:
            return
        d /= L
        up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.95 else np.array([1.0, 0, 0])
        if roll_up is not None:
            up = np.asarray(roll_up, float)
        x = np.cross(d, up); x /= np.linalg.norm(x); y = np.cross(d, x)
        h = w if h is None else h
        ring = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
        pts = [a + x * u + y * vv for u, vv in ring] + [b + x * u + y * vv for u, vv in ring]
        self._add(pts, self.BOXF, mi)

    def ibeam(self, a, b, depth, width, tf=0.04, tw=0.03, mi=0):
        """Rolled I/H section from a to b; web vertical for horizontal members, web along X for columns."""
        a = np.asarray(a, float); b = np.asarray(b, float)
        d = b - a; L = np.linalg.norm(d); d = d / L
        if abs(d[2]) > 0.95:          # column: web along X, flanges facing Y
            for s in (-1, 1):
                off = np.array([0, s * (depth / 2 - tf / 2), 0])
                self.beam(a + off, b + off, width, mi, tf, roll_up=(0, 1, 0))
            self.beam(a, b, tw, mi, depth - 2 * tf, roll_up=(0, 1, 0))
        else:
            for s in (-1, 1):
                off = np.array([0, 0, s * (depth / 2 - tf / 2)])
                self.beam(a + off, b + off, width, mi, tf)
            self.beam(a, b, tw, mi, depth - 2 * tf)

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

    def cylx(self, c, r, length, n=12, mi=0):
        """Cylinder along local Y (wheels)."""
        ang = np.linspace(0, TAU, n, endpoint=False)
        a = np.stack([c[0] + r * np.cos(ang), np.full(n, c[1] - length / 2), c[2] + r * np.sin(ang)], 1)
        b = np.stack([c[0] + r * np.cos(ang), np.full(n, c[1] + length / 2), c[2] + r * np.sin(ang)], 1)
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        faces.append(tuple(range(n - 1, -1, -1)))
        faces.append(tuple(range(n, 2 * n)))
        self._add(np.vstack([a, b]), faces, mi)

    def pyramid(self, c, s, h, mi=0):
        x, y, z = c
        v = [(x - s, y - s, z), (x + s, y - s, z), (x + s, y + s, z), (x - s, y + s, z), (x, y, z + h)]
        self._add(v, [(0, 3, 2, 1), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], mi)

    def build(self, name, mats, smooth=False, do_link=True):
        if not self.v:
            return None
        return mesh_object(name, np.vstack(self.v), self.f, mats, self.mi, smooth, do_link=do_link)


def add_bevel(ob, w=0.04, seg=1, angle=40):
    m = ob.modifiers.new('bevel', 'BEVEL')
    m.width = w; m.segments = seg; m.limit_method = 'ANGLE'; m.angle_limit = math.radians(angle)
    return m


def instance(me, name, loc, rz=0.0, scale=1.0, parent=None):
    ob = bpy.data.objects.new(name, me)
    ob.location = loc; ob.rotation_euler = (0, 0, rz)
    ob.scale = (scale, scale, scale) if np.isscalar(scale) else scale
    if parent is not None:
        ob.parent = parent
    return link(ob)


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

    def smooth(self, e0, e1, x):
        node = self.n('ShaderNodeMapRange', _interpolation_type='SMOOTHSTEP')
        node.inputs['From Min'].default_value = e0; node.inputs['From Max'].default_value = e1
        if isinstance(x, (int, float)):
            node.inputs['Value'].default_value = x
        else:
            self.l(x, node.inputs['Value'])
        return node.outputs[0]

    def pos(self):
        return self.n('ShaderNodeNewGeometry').outputs['Position']

    def xyz(self, v):
        s = self.n('ShaderNodeSeparateXYZ'); self.l(v, s.inputs[0])
        return s.outputs[0], s.outputs[1], s.outputs[2]

    def noise(self, vec, scale, detail=4.0, rough=0.55, dims='3D', out='Fac'):
        node = self.n('ShaderNodeTexNoise', Scale=scale, Detail=detail, Roughness=rough, _noise_dimensions=dims)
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

    def done(self, shader, fog=True):
        sh = shader.outputs[0] if hasattr(shader, 'outputs') else shader
        if fog:
            sh = self.fog(sh)
            # the haze emission is a camera-ray effect only: keep these meshes out of the light tree
            self.m.cycles.emission_sampling = 'NONE'
        self.l(sh, self.out.inputs['Surface'])
        return self.m

    def fog(self, sh):
        """Aerial perspective for camera rays: blend toward an in-scattered dust-haze radiance that is warm toward
        the sun and violet-grey away from it. Cheap stand-in for a volume over the whole valley."""
        cam = self.n('ShaderNodeCameraData')
        d = cam.outputs['View Distance']
        f = self.math('SUBTRACT', 1.0, self.math('EXPONENT', self.math('DIVIDE', d, -FOG_DIST)))
        lp = self.n('ShaderNodeLightPath')
        f = self.math('MULTIPLY', f, lp.outputs['Is Camera Ray'])
        geo = self.n('ShaderNodeNewGeometry')
        dp = self.n('ShaderNodeVectorMath', _operation='DOT_PRODUCT')
        self.l(geo.outputs['Incoming'], dp.inputs[0])
        dp.inputs[1].default_value = (-SUN_DIR.x, -SUN_DIR.y, -SUN_DIR.z)
        tow = self.smooth(-0.4, 1.0, dp.outputs['Value'])
        col = self.mix(tow, FOG_COOL, FOG_WARM)
        em = self.n('ShaderNodeEmission'); self.l(col, em.inputs['Color'])
        self.l(self.math('ADD', FOG_I0, self.math('MULTIPLY', tow, FOG_I1)), em.inputs['Strength'])
        ms = self.n('ShaderNodeMixShader')
        self.l(f, ms.inputs[0]); self.l(sh, ms.inputs[1]); self.l(em.outputs[0], ms.inputs[2])
        return ms.outputs[0]


def dust_over(t, base, amount=0.55, col=lin(196, 150, 112)):
    """Desert dust settling on up-facing surfaces and low on the object."""
    geo = t.n('ShaderNodeNewGeometry')
    _, _, nz = t.xyz(geo.outputs['Normal'])
    p = t.pos()
    nn = t.noise(p, 0.9, 4, 0.6)
    up = t.math('MULTIPLY', t.smooth(0.3, 0.95, nz), t.math('ADD', 0.2, nn))
    return t.mix(t.math('MULTIPLY', up, amount, True), base, col)


def mat_terrain():
    t = NT('terrain')
    p = t.pos()
    _, _, pz = t.xyz(p)
    geo = t.n('ShaderNodeNewGeometry')
    _, _, nz = t.xyz(geo.outputs['Normal'])
    slope = t.math('SUBTRACT', 1.0, nz)
    n1 = t.noise(p, 0.0035, 3, 0.6)
    n2 = t.noise(p, 0.025, 3, 0.55)
    n3 = t.noise(p, 0.3, 2, 0.5)
    # red Najdi sand: deep orange-red, paler on crests, darker iron streaks
    sand = t.mix(n1, lin(176, 88, 50), lin(214, 132, 80))
    sand = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.40), 1.2, True), sand, lin(164, 80, 46))
    sand = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n3, 0.5), 0.8, True), sand, lin(214, 138, 88))
    # gravel plain (desert pavement) on the flats between dunes
    gp = t.math('MULTIPLY', t.smooth(0.45, 0.62, t.noise(p, 0.0006, 2, 0.5)), t.smooth(0.06, 0.0, slope))
    grav = t.mix(n3, lin(150, 104, 74), lin(122, 84, 62))
    sand = t.mix(t.math('MULTIPLY', gp, 0.75), sand, grav)
    # limestone escarpment: strata bands in Z, wind-scoured, varnished cap
    mp = t.n('ShaderNodeMapping', _vector_type='POINT'); t.l(p, mp.inputs['Vector'])
    mp.inputs['Scale'].default_value = (0.08, 0.08, 1.0)
    wave = t.n('ShaderNodeTexWave', _wave_type='BANDS', _bands_direction='Z', Scale=0.05, Distortion=4.0,
               **{'Detail': 1.0, 'Detail Scale': 1.2})
    t.l(mp.outputs[0], wave.inputs['Vector'])
    strata = wave.outputs['Fac']
    rock = t.mix(t.math('MULTIPLY', strata, 0.3), lin(198, 168, 128), lin(150, 116, 86))
    rock = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.45), 1.0, True), rock, lin(214, 190, 150))
    rock = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n3, 0.55), 1.0, True), rock, lin(120, 88, 66))
    # desert-varnish streaks running down the cliff faces, and large-scale tonal patches
    mv = t.n('ShaderNodeMapping', _vector_type='POINT'); t.l(p, mv.inputs['Vector'])
    mv.inputs['Scale'].default_value = (1.0, 1.0, 0.07)
    vs_ = t.noise(mv.outputs[0], 0.12, 2, 0.5)
    rock = t.mix(t.math('MULTIPLY', t.smooth(0.5, 0.72, vs_), 0.7), rock, lin(118, 86, 64))
    rock = t.mix(t.math('MULTIPLY', t.smooth(0.4, 0.7, n1), 0.5), rock, lin(176, 128, 92))
    rmask = t.math('MULTIPLY', t.smooth(0.12, 0.40, slope), t.smooth(22.0, 45.0, pz))
    cap = t.math('MULTIPLY', t.smooth(185.0, 205.0, pz), t.smooth(0.12, 0.03, slope))
    col = t.mix(rmask, sand, rock)
    col = t.mix(t.math('MULTIPLY', cap, 0.8), col, t.mix(n3, lin(128, 96, 74), lin(104, 76, 58)))
    # graded construction pad / roads: compacted pale soil with tyre tracks (attribute 'pad')
    pad = t.n('ShaderNodeAttribute', _attribute_type='GEOMETRY', _attribute_name='pad').outputs['Fac']
    padc = t.mix(n2, lin(196, 150, 110), lin(176, 128, 92))
    padc = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n3, 0.45), 1.2, True), padc, lin(160, 112, 80))
    trk = 0
    for rot in (0.0, 90.0):
        mpt = t.n('ShaderNodeMapping', _vector_type='POINT'); t.l(p, mpt.inputs['Vector'])
        mpt.inputs['Rotation'].default_value = (0, 0, math.radians(rot))
        mpt.inputs['Scale'].default_value = (0.012, 1.0, 1.0)
        tn = t.noise(mpt.outputs[0], 0.35, 1, 0.5)
        tm_ = t.smooth(0.62, 0.78, tn)
        trk = tm_ if trk == 0 else t.math('MAXIMUM', trk, tm_)
    padc = t.mix(t.math('MULTIPLY', trk, 0.45), padc, lin(150, 104, 74))
    col = t.mix(t.smooth(0.55, 0.95, pad), col, padc)
    # bump: wind ripples on sand (faded with distance), strata ledges on rock, tracks on pad
    mr = t.n('ShaderNodeMapping', _vector_type='POINT'); t.l(p, mr.inputs['Vector'])
    mr.inputs['Rotation'].default_value = (0, 0, math.radians(18))
    # (wind ripples dropped: invisible beyond ~400 m and the bump node evaluates its input three times)
    h = t.math('MULTIPLY', t.noise(mr.outputs[0], 0.02, 2, 0.65), 1.2)
    nrm = t.bump(h, 0.25, 1.0)
    rough = t.math('ADD', 0.86, t.math('MULTIPLY', n3, 0.1))
    b = t.bsdf(col, rough, spec=0.35, Normal=nrm)
    b.inputs['Sheen Weight'].default_value = 0.12
    b.inputs['Sheen Tint'].default_value = lin(255, 214, 176)
    return t.done(b)


def mat_simple(name, col, rough=0.6, metal=0.0, noise_amt=0.12, nscale=0.4, bump=0.0, spec=0.5, darker=None,
               dust=0.0):
    t = NT(name)
    p = t.pos()
    nz = t.noise(p, nscale, 4, 0.6)
    c = t.mix(t.math('MULTIPLY', nz, noise_amt * 4, True), col, darker or tuple(x * 0.78 for x in col[:3]) + (1,))
    if dust:
        c = dust_over(t, c, dust)
    r = t.math('ADD', rough - 0.08, t.math('MULTIPLY', nz, 0.16))
    kw = {}
    if bump:
        kw['Normal'] = t.bump(t.noise(p, nscale * 6, 3, 0.5), bump, 0.2)
    return t.done(t.bsdf(c, r, metal, spec, **kw))


def mat_steel_frame():
    """Structural steel in grey shop primer: mill-scale mottling, rust bloom at joints, dust on top flanges."""
    t = NT('steel_primer')
    p = t.pos()
    nz = t.noise(p, 0.6, 5, 0.6)
    nf = t.noise(p, 6.0, 3, 0.5)
    c = t.mix(nz, lin(118, 120, 122), lin(92, 94, 98))
    c = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', t.noise(p, 0.25, 4, 0.7), 0.62), 2.0, True), c, lin(120, 84, 62))
    c = dust_over(t, c, 0.6)
    r = t.math('ADD', 0.42, t.math('MULTIPLY', nf, 0.2))
    b = t.bsdf(c, r, 0.35, 0.5, Normal=t.bump(nf, 0.08, 0.02))
    return t.done(b)


def mat_cladding():
    """Insulated metal panel: fine trapezoidal ribs, per-panel tone, run-off streaks, dust at the base."""
    t = NT('cladding')
    p = t.pos()
    px, py, pz = t.xyz(p)
    hor = t.math('ADD', px, py)
    rib = t.math('POWER', t.math('ABSOLUTE', t.math('SINE', t.math('MULTIPLY', hor, TAU / 0.333))), 8.0)
    cell = t.n('ShaderNodeCombineXYZ')
    t.l(t.math('FLOOR', t.math('DIVIDE', hor, 1.0)), cell.inputs[0])
    t.l(t.math('FLOOR', t.math('DIVIDE', pz, 2.5)), cell.inputs[1])
    wn = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(cell.outputs[0], wn.inputs['Vector'])
    base = t.mix(t.math('MULTIPLY', wn.outputs['Value'], 0.5), lin(214, 214, 210), lin(190, 192, 192))
    mp = t.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 1.0, 0.05); t.l(p, mp.inputs['Vector'])
    st = t.noise(mp.outputs[0], 1.2, 4, 0.6)
    base = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', st, 0.52), 0.8, True), base, lin(160, 150, 138))
    dust = t.math('SUBTRACT', 1.0, t.math('DIVIDE', pz, 3.0), True)
    base = t.mix(t.math('MULTIPLY', dust, 0.8), base, lin(196, 150, 110))
    nrm = t.bump(rib, 0.5, 0.03)
    return t.done(t.bsdf(base, 0.4, 0.15, 0.5, Normal=nrm))


def mat_deck():
    t = NT('roof_deck')
    p = t.pos()
    px, py, pz = t.xyz(p)
    rib = t.math('POWER', t.math('ABSOLUTE', t.math('SINE', t.math('MULTIPLY', px, TAU / 0.3))), 6.0)
    n1 = t.noise(p, 0.08, 4, 0.6)
    c = t.mix(n1, lin(176, 178, 178), lin(150, 152, 150))
    c = dust_over(t, c, 0.5)
    return t.done(t.bsdf(c, 0.38, 0.8, 0.5, Normal=t.bump(rib, 0.4, 0.03)))


def mat_concrete():
    t = NT('concrete')
    p = t.pos()
    n1 = t.noise(p, 0.08, 4, 0.6); n2 = t.noise(p, 1.5, 3, 0.6)
    c = t.mix(n1, lin(184, 178, 166), lin(156, 148, 136))
    c = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.55), 1.4, True), c, lin(132, 122, 110))
    c = dust_over(t, c, 0.4)
    return t.done(t.bsdf(c, 0.82, 0.0, 0.4, Normal=t.bump(n2, 0.1, 0.05)))


def mat_paint(name, col, dust=0.45, rough=0.35):
    t = NT(name)
    p = t.pos()
    nz = t.noise(p, 2.0, 3, 0.5)
    c = t.mix(t.math('MULTIPLY', nz, 0.2), col, tuple(x * 0.85 for x in col[:3]) + (1,))
    if dust:
        c = dust_over(t, c, dust)
    b = t.bsdf(c, rough, 0.0, 0.5)
    b.inputs['Coat Weight'].default_value = 0.3
    b.inputs['Coat Roughness'].default_value = 0.2
    return t.done(b)


def mat_emit(name, col, strength, base=(0.05, 0.05, 0.05, 1)):
    t = NT(name)
    b = t.bsdf(base, 0.3)
    b.inputs['Emission Color'].default_value = col
    b.inputs['Emission Strength'].default_value = strength
    m = t.done(b)
    m.cycles.emission_sampling = 'AUTO'
    return m


def mat_glass_dark():
    t = NT('glass_dark')
    return t.done(t.bsdf((0.012, 0.014, 0.018, 1), 0.06, 0.0, 0.8))


def mat_cabin_window(name, col, strength):
    """Site-office glazing: reflective dark glass, a few panes lit from inside by screens/LED panels."""
    t = NT(name)
    p = t.pos()
    px, py, pz = t.xyz(p)
    cell = t.n('ShaderNodeCombineXYZ')
    t.l(t.math('FLOOR', t.math('DIVIDE', t.math('ADD', px, py), 1.6)), cell.inputs[0])
    t.l(t.math('FLOOR', t.math('DIVIDE', pz, 2.9)), cell.inputs[1])
    wn = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(cell.outputs[0], wn.inputs['Vector'])
    on = t.math('GREATER_THAN', wn.outputs['Value'], 0.45)
    b = t.bsdf((0.03, 0.035, 0.045, 1), 0.1, 0.0, 0.8)
    b.inputs['Emission Color'].default_value = col
    t.l(t.math('MULTIPLY', on, strength), b.inputs['Emission Strength'])
    return t.done(b)


def mat_adobe(name, col):
    """Najdi mud plaster: hand-trowelled, straw-flecked, rain-streaked, darker at the base."""
    t = NT(name)
    p = t.pos()
    _, _, pz = t.xyz(p)
    obj = t.n('ShaderNodeObjectInfo')
    n1 = t.noise(p, 0.35, 5, 0.65); n2 = t.noise(p, 4.0, 3, 0.6)
    c = t.mix(n1, col, tuple(x * 0.80 for x in col[:3]) + (1,))
    tint = t.mix(obj.outputs['Random'], (1.06, 1.0, 0.95, 1), (0.92, 0.9, 0.9, 1))
    c = t.mix(1.0, c, tint, 'MULTIPLY')
    mp = t.n('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 1.0, 0.1); t.l(p, mp.inputs['Vector'])
    st = t.noise(mp.outputs[0], 1.5, 3, 0.6)
    c = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', st, 0.55), 1.0, True), c, tuple(x * 0.7 for x in col[:3]) + (1,))
    return t.done(t.bsdf(c, 0.92, 0.0, 0.3, Normal=t.bump(t.math('ADD', n1, t.math('MULTIPLY', n2, 0.3)), 0.25, 0.05)))


def mat_palm_frond():
    t = NT('palm_frond')
    p = t.pos()
    n = t.noise(p, 0.6, 3, 0.5)
    c = t.mix(n, lin(86, 98, 54), lin(120, 116, 70))
    b = t.bsdf(c, 0.7, 0.0, 0.4)
    b.inputs['Subsurface Weight'].default_value = 0.0
    tr = t.n('ShaderNodeBsdfTranslucent'); tr.inputs['Color'].default_value = lin(110, 120, 50)
    ms = t.n('ShaderNodeMixShader'); ms.inputs[0].default_value = 0.25
    t.l(b.outputs[0], ms.inputs[1]); t.l(tr.outputs[0], ms.inputs[2])
    return t.done(ms)


def mat_dust_plume():
    """Dust raised by a truck, as a soft translucent shell (a volume per truck cost ~4 s of octree build each).
    Opacity: plume shape along the truck's local axis x facing ratio (thick in the middle, soft at the
    silhouette) x world-anchored lumps, so the dust hangs where it was raised while the truck drives on."""
    t = NT('dust_plume')
    tc = t.n('ShaderNodeTexCoord')
    lx, ly, lz = t.xyz(tc.outputs['Object'])
    u = t.math('SUBTRACT', 0.0, lx)
    ub = t.math('MAXIMUM', t.math('SUBTRACT', u, 3.0), 0.0)
    fu = t.math('MULTIPLY', t.math('EXPONENT', t.math('DIVIDE', ub, -22.0)), t.smooth(3.0, 9.0, u))
    geo = t.n('ShaderNodeNewGeometry')
    dp = t.n('ShaderNodeVectorMath', _operation='DOT_PRODUCT')
    t.l(geo.outputs['Incoming'], dp.inputs[0]); t.l(geo.outputs['Normal'], dp.inputs[1])
    fac = t.math('POWER', t.math('ABSOLUTE', dp.outputs['Value']), 1.2)
    wp = t.pos()
    n1 = t.noise(wp, 0.08, 5, 0.6)
    n2 = t.noise(wp, 0.4, 3, 0.55)
    det = t.math('MULTIPLY', t.smooth(0.28, 0.72, n1), t.math('ADD', 0.55, t.math('MULTIPLY', n2, 0.7)))
    alpha = t.math('MINIMUM', t.math('MULTIPLY', t.math('MULTIPLY', t.math('MULTIPLY', fu, fac), det), 1.7), 0.92)
    col = t.mix(n2, lin(214, 168, 128), lin(230, 196, 160))
    dif = t.n('ShaderNodeBsdfDiffuse'); t.l(col, dif.inputs['Color'])
    trl = t.n('ShaderNodeBsdfTranslucent'); t.l(col, trl.inputs['Color'])
    m1 = t.n('ShaderNodeMixShader'); m1.inputs[0].default_value = 0.45
    t.l(dif.outputs[0], m1.inputs[1]); t.l(trl.outputs[0], m1.inputs[2])
    tr = t.n('ShaderNodeBsdfTransparent')
    m2 = t.n('ShaderNodeMixShader')
    t.l(alpha, m2.inputs[0]); t.l(tr.outputs[0], m2.inputs[1]); t.l(m1.outputs[0], m2.inputs[2])
    # no fog blend here: an emissive fog term would make the whole (mostly transparent) shell visible
    return t.done(m2, fog=False)


def materials():
    M = {}
    M['terrain'] = mat_terrain()
    M['steel'] = mat_steel_frame()
    M['clad'] = mat_cladding()
    M['deck'] = mat_deck()
    M['concrete'] = mat_concrete()
    M['galv'] = mat_simple('galv', lin(150, 152, 154), 0.35, 1.0, noise_amt=0.15, nscale=1.5, dust=0.35)
    M['dark'] = mat_simple('dark', lin(28, 29, 31), 0.6, noise_amt=0.05)
    M['crane'] = mat_paint('crane_white', lin(226, 224, 216), dust=0.35, rough=0.4)
    M['crane_grey'] = mat_paint('crane_grey', lin(96, 98, 102), dust=0.3)
    M['chiller'] = mat_paint('chiller', lin(206, 208, 206), dust=0.4, rough=0.45)
    M['coil'] = mat_simple('coil', lin(56, 60, 64), 0.5, 0.6, noise_amt=0.08, nscale=3.0)
    M['timber'] = mat_simple('timber', lin(140, 104, 70), 0.85, nscale=0.8)
    M['truck_cab'] = mat_paint('truck_cab', lin(222, 222, 218), dust=0.6)
    M['tipper'] = mat_simple('tipper', lin(122, 112, 100), 0.6, 0.5, noise_amt=0.2, nscale=0.7, dust=0.6)
    M['load'] = mat_simple('load', lin(196, 120, 76), 0.95, noise_amt=0.15, nscale=1.0, bump=0.4)
    M['tyre'] = mat_simple('tyre', lin(30, 28, 26), 0.85, noise_amt=0.02, dust=0.5)
    M['glass'] = mat_glass_dark()
    M['cabin'] = mat_paint('cabin', lin(214, 210, 198), dust=0.5, rough=0.5)
    M['win_cyan'] = mat_cabin_window('win_cyan', CYAN, 2.2)
    M['win_azure'] = mat_cabin_window('win_azure', AZURE, 2.4)
    M['beacon'] = mat_emit('beacon', AMBER, 6.0)
    M['silo'] = mat_paint('silo', lin(196, 198, 196), dust=0.5)
    t = NT('fence_mesh')
    fb = t.bsdf((0.42, 0.43, 0.44, 1), 0.4, 1.0)
    ftr = t.n('ShaderNodeBsdfTransparent')
    fms = t.n('ShaderNodeMixShader'); fms.inputs[0].default_value = 0.75
    t.l(fb.outputs[0], fms.inputs[1]); t.l(ftr.outputs[0], fms.inputs[2])
    M['fence'] = t.done(fms, fog=False)
    M['louvre'] = mat_simple('louvre', lin(74, 76, 80), 0.45, 0.6, noise_amt=0.1, nscale=2.0, dust=0.3)
    M['adobe1'] = mat_adobe('adobe1', lin(178, 128, 88))
    M['adobe2'] = mat_adobe('adobe2', lin(196, 152, 108))
    M['palm_trunk'] = mat_simple('palm_trunk', lin(104, 86, 66), 0.9, nscale=3.0, bump=0.5)
    M['frond'] = mat_palm_frond()
    M['dust'] = mat_dust_plume()
    M['pickup'] = mat_paint('pickup', lin(232, 232, 230), dust=0.4, rough=0.25)
    M['wood_door'] = mat_simple('wood_door', lin(92, 62, 40), 0.8)
    M['ct_rust'] = mat_paint('ct_rust', lin(120, 66, 46), dust=0.5, rough=0.6)
    M['ct_blue'] = mat_paint('ct_blue', lin(58, 76, 98), dust=0.5, rough=0.6)
    M['ct_white'] = mat_paint('ct_white', lin(210, 208, 200), dust=0.5, rough=0.6)
    M['ct_sand'] = mat_paint('ct_sand', lin(176, 150, 112), dust=0.5, rough=0.6)
    return M


# ----------------------------------------------------------------------------------------------------------------
# terrain
# ----------------------------------------------------------------------------------------------------------------
def axis(core, ds1, mid, ds2, lo, hi, grow=1.075):
    a, b = core; c, d = mid
    pts = list(np.arange(a, b, ds1))
    right = list(np.arange(b, d, ds2)); left = list(np.arange(a - ds2, c, -ds2))[::-1]
    out_r = []; s = ds2; x = d
    while x < hi:
        out_r.append(x); s *= grow; x += s
    out_r.append(hi)
    out_l = []; s = ds2; x = c
    while x > lo:
        out_l.append(x); s *= grow; x -= s
    out_l.append(lo)
    return np.array(out_l[::-1] + left + pts + right + out_r)


def build_terrain(M, preview):
    k = 1.6 if preview else 1.0
    xs = axis((-700, 900), 4.0 * k, (-3400, 3900), 9.0 * k, -32000, 32000)
    ys = axis((-900, 800), 4.0 * k, (-1500, 3700), 7.0 * k, -32000, 32000)
    X, Y = np.meshgrid(xs, ys)
    Z = terrain_h(X, Y)
    nx = len(xs); ny = len(ys)
    verts = np.stack([X, Y, Z], -1).reshape(-1, 3)
    i = np.arange(nx - 1); j = np.arange(ny - 1)
    a = (i[None, :] + j[:, None] * nx)
    quads = np.stack([a, a + 1, a + nx + 1, a + nx], -1).reshape(-1, 4)
    pad = flat_mask(X, Y).ravel()
    ob = mesh_object('terrain', verts, quads, [M['terrain']], smooth=True, attrs={'pad': pad})
    print(f'terrain {nx}x{ny} = {nx * ny} verts', flush=True)
    return ob


# ----------------------------------------------------------------------------------------------------------------
# data hall under construction
# ----------------------------------------------------------------------------------------------------------------
def build_hall(M):
    rng = np.random.default_rng(7)
    S = MB()     # steel (0) / galv (1)
    C = MB()     # cladding
    D = MB()     # deck
    K = MB()     # concrete
    x0, y0, x1, y1 = BLD
    XS = np.arange(x0, x1 + 0.1, 16.0)
    YS = list(np.arange(y0, y1 + 0.1, 16.0))
    Z0 = 0.45; L1 = 10.0; L2 = 20.0
    # slab, pile caps for the unbuilt end, edge kerb
    K.box(((x0 + x1 - 64) / 2, 0, Z0 / 2), (x1 - x0 + 4 - 64, y1 - y0 + 4, Z0))
    K.box((x1 - 30, 0, 0.12), (64, y1 - y0 + 4, 0.24))
    for x in XS:
        for y in YS:
            K.box((x, y, Z0 + 0.3), (1.4, 1.4, 0.6))

    def col_h(x):
        if x <= 96: return L2
        if x <= 112: return L2 if rng.random() > 0.3 else L1
        if x <= 128: return L1
        return 0.0
    tops = {}
    for x in XS:
        for y in YS:
            h = col_h(x)
            if h <= 0:
                continue
            S.ibeam((x, y, Z0 + 0.6), (x, y, Z0 + h), 0.6, 0.5, mi=0)
            tops[(x, y)] = h
    # first-floor beams (z=L1) and roof-level beams (z=L2)
    for lev, xmax in ((L1, 128.0), (L2, 96.0)):
        z = Z0 + lev
        for xa, xb in zip(XS[:-1], XS[1:]):
            if xb > xmax:
                continue
            for y in YS:
                if tops.get((xa, y), 0) >= lev and tops.get((xb, y), 0) >= lev:
                    S.ibeam((xa, y, z - 0.45), (xb, y, z - 0.45), 0.9, 0.35, mi=0)
        for x in XS:
            if x > xmax:
                continue
            for ya, yb in zip(YS[:-1], YS[1:]):
                if tops.get((x, ya), 0) >= lev and tops.get((x, yb), 0) >= lev:
                    S.ibeam((x, ya, z - 0.4), (x, yb, z - 0.4), 0.8, 0.3, mi=0)
        # secondary floor beams every 2.5 m in finished bays
        if lev == L1:
            for xa in XS[:-1]:
                if xa + 16 > 48:
                    continue
                for xs_ in np.arange(xa + 2.67, xa + 16, 2.67):
                    S.beam((xs_, y0, z - 0.25), (xs_, y1, z - 0.25), 0.18, 0, 0.5)
    # composite floor deck at L1 for x < -30 (concrete topping)
    K.box(((x0 + -48) / 2, 0, Z0 + L1 + 0.1), (-48 - x0, y1 - y0, 0.2))
    # roof trusses (Warren) across the width at each grid line x <= 30, depth 2.6 m
    zt = Z0 + L2
    for x in XS:
        if x > 48:
            continue
        S.beam((x, y0, zt + 2.6), (x, y1, zt + 2.6), 0.3, 0, 0.3)
        S.beam((x, y0, zt), (x, y1, zt), 0.3, 0, 0.3)
        ys_ = np.linspace(y0, y1, 25)
        for k_, (ya, yb) in enumerate(zip(ys_[:-1], ys_[1:])):
            za, zb = (zt, zt + 2.6) if k_ % 2 == 0 else (zt + 2.6, zt)
            S.beam((x, ya, za), (x, yb, zb), 0.14, 1)
            S.beam((x, ya, zt), (x, ya, zt + 2.6), 0.12, 1)
    # purlins between trusses x <= 0
    for xa, xb in zip(XS[:-1], XS[1:]):
        if xb > 0:
            continue
        for y in np.arange(y0, y1 + 0.1, 2.0):
            S.beam((xa, y, zt + 2.75), (xb, y, zt + 2.75), 0.12, 1, 0.25)
    # roof deck sheets for x < -40 (some sheets still missing near the working edge)
    for xa in np.arange(x0, -64.0, 16.0):
        for y in np.arange(y0, y1, 2.0):
            if xa > -100 and rng.random() < 0.35:
                continue
            D.box((xa + 8, y + 1, zt + 2.95), (15.96, 1.98, 0.06))
    # cross bracing in end bays on the long walls and at the gable
    for xa in (x0, 80.0):
        for y in (y0, y1):
            for zl, zh in ((Z0 + 0.6, Z0 + L1), (Z0 + L1, Z0 + L2)):
                S.beam((xa, y, zl), (xa + 16, y, zh), 0.1, 1)
                S.beam((xa, y, zh), (xa + 16, y, zl), 0.1, 1)
    # wall girts on long walls where frame is complete but not yet clad
    for y in (y0, y1):
        for xa, xb in zip(XS[:-1], XS[1:]):
            if xb > 96 or xa < -80:
                continue
            for z in np.arange(Z0 + 2.5, Z0 + L2, 2.5):
                S.beam((xa, y - 0.25 * np.sign(y), z), (xb, y - 0.25 * np.sign(y), z), 0.12, 1, 0.2)
    # cladding panels (1 m ribbed panels grouped in 5 m x 2.5 m sheets, with real joints)
    def clad_wall(y, xa, xb, ztop_fn, out):
        for x in np.arange(xa, xb, 5.0):
            zt_ = ztop_fn(x)
            for z in np.arange(Z0 + 0.6, zt_, 2.5):
                C.box((x + 2.5, y + out * 0.35, z + 1.25), (4.98, 0.12, 2.48))
    full = lambda x: Z0 + L2 + 0.2
    clad_wall(y0, x0, -80.0, full, -1)
    clad_wall(y1, x0, -80.0, full, 1)
    clad_wall(y0, -80.0, -32.0, lambda x: Z0 + 0.6 + 2.5 * (3 if x < -56 else 2), -1)
    clad_wall(y1, -80.0, -48.0, lambda x: Z0 + 0.6 + 2.5 * 4, 1)
    for y in np.arange(y0, y1, 5.0):        # west gable
        for z in np.arange(Z0 + 0.6, Z0 + L2 + 0.2, 2.5):
            C.box((x0 - 0.35, y + 2.5, z + 1.25), (0.12, 4.98, 2.48))
    # louvred equipment openings (dark) in the clad gable
    S.box((x0 - 0.45, -8, Z0 + 5), (0.1, 14, 6), mi=2)
    # stacked steel members on the ground at the east end, and a few loose bundles
    for k_ in range(7):
        bx = x1 + 18 + (k_ % 4) * 6.0; by = -12 + (k_ // 4) * 22.0
        for lyr in range(3):
            for m in range(6):
                S.box((bx, by + m * 0.7, 0.35 + lyr * 0.65), (12.0, 0.5, 0.6), mi=0)
            S.box((bx - 4, by + 1.8, 0.05 + lyr * 0.65), (0.25, 4.6, 0.2), mi=3)
            S.box((bx + 4, by + 1.8, 0.05 + lyr * 0.65), (0.25, 4.6, 0.2), mi=3)
    # facade articulation on the clad section: column pilasters, a louvre band, parapet, rooftop plant
    for y, out in ((y0, -1), (y1, 1)):
        for x in XS:
            if x > -80:
                continue
            S.box((x, y + out * 0.55, Z0 + 10.6), (0.9, 0.5, 20.6), mi=4)
        S.box(((x0 - 80) / 2, y + out * 0.47, Z0 + 15.5), (-80 - x0, 0.3, 2.2), mi=4)
        S.box(((x0 - 80) / 2, y + out * 0.5, Z0 + 21.6), (-80 - x0, 0.5, 1.3), mi=4)
    S.box((x0 - 0.5, 0, Z0 + 15.5), (0.3, y1 - y0, 2.2), mi=4)
    for xa in np.arange(x0 + 8, -88.0, 16.0):
        for yy in (-30.0, -10.0, 10.0, 30.0):
            if rng.random() < 0.25:
                continue
            S.cyl((xa, yy, zt + 3.0), 1.1, 1.4, 12, mi=1)
            S.cyl((xa, yy, zt + 4.4), 1.3, 0.25, 12, mi=4)
        S.box((xa + 6, 0, zt + 4.0), (4.0, 9.0, 2.0), mi=1)
    sm = S.build('hall_steel', [M['steel'], M['galv'], M['dark'], M['timber'], M['louvre']])
    cm = C.build('hall_cladding', [M['clad']])
    dm = D.build('hall_deck', [M['deck']])
    km = K.build('hall_concrete', [M['concrete']])
    for ob, w in ((sm, 0.03), (cm, 0.03), (km, 0.05)):
        add_bevel(ob, w)
    # scissor lifts / MEWPs along the south wall and two inside
    mw = MB()
    for (x, y) in ((-70, -54), (-43, -54.5), (-19, -53), (22, -53.5), (-99, -54)):
        mw.box((x, y, 0.6), (2.4, 1.2, 1.0), mi=0)
        for lv in range(5):
            mw.beam((x - 1.1, y, 1.1 + lv * 1.6), (x + 1.1, y, 2.7 + lv * 1.6), 0.08, 1)
            mw.beam((x + 1.1, y, 1.1 + lv * 1.6), (x - 1.1, y, 2.7 + lv * 1.6), 0.08, 1)
        mw.box((x, y, 9.3), (2.6, 1.3, 0.12), mi=1)
        mw.box((x, y, 9.8), (2.6, 1.3, 1.0), mi=1)
    mw.build('mewps', [M['crane_grey'], M['galv']])


# ----------------------------------------------------------------------------------------------------------------
# tower cranes (slew on drivers: cyclic, one swing per 10 s)
# ----------------------------------------------------------------------------------------------------------------
def lattice_mast(mb, x, y, z0, z1, w, panel=2.4, rc=0.16, rd=0.07, mi=0):
    h = w / 2
    cs = [(-h, -h), (h, -h), (h, h), (-h, h)]
    for cx, cy in cs:
        mb.beam((x + cx, y + cy, z0), (x + cx, y + cy, z1), rc, mi)
    zs = np.arange(z0, z1 + 1e-6, panel)
    for k_, (za, zb) in enumerate(zip(zs[:-1], zs[1:])):
        for i in range(4):
            ax, ay = cs[i]; bx, by = cs[(i + 1) % 4]
            mb.beam((x + ax, y + ay, za), (x + bx, y + by, za), rd, mi)
            if (k_ + i) % 2 == 0:
                mb.beam((x + ax, y + ay, za), (x + bx, y + by, zb), rd, mi)
            else:
                mb.beam((x + bx, y + by, za), (x + ax, y + ay, zb), rd, mi)


def lattice_jib(mb, x0, x1, w, hgt, z, panel=2.5, rc=0.13, rd=0.06, mi=0, taper_to=None):
    """Triangular jib along local X from x0 to x1: two bottom chords and one top chord."""
    xs = np.arange(x0, x1 + 1e-6, panel)
    if xs[-1] < x1 - 0.1:
        xs = np.append(xs, x1)

    def ht(xv):
        if taper_to is None:
            return hgt
        return hgt + (taper_to - hgt) * (xv - x0) / (x1 - x0)
    for k_, (xa, xb) in enumerate(zip(xs[:-1], xs[1:])):
        ha, hb = ht(xa), ht(xb)
        for s in (-1, 1):
            mb.beam((xa, s * w / 2, z), (xb, s * w / 2, z), rc, mi)
            mb.beam((xa, s * w / 2, z), (xa if k_ % 2 else xb, 0, z + (ha if k_ % 2 else hb)), rd, mi)
            mb.beam((xb, s * w / 2, z), (xa if k_ % 2 else xb, 0, z + (ha if k_ % 2 else hb)), rd, mi)
        mb.beam((xa, 0, z + ha), (xb, 0, z + hb), rc * 0.9, mi)
        mb.beam((xa, -w / 2, z), (xa, w / 2, z), rd, mi)


def build_crane(M, name, base, mast_h, jib_len, cjib_len, slew0, amp, phase, trolley, hook_z, load=None):
    x, y = base
    zg = th1(x, y) if not (SITE[0] < x < SITE[2] and SITE[1] < y < SITE[3]) else 0.0
    st = MB()
    st.box((x, y, zg + 0.9), (8.0, 8.0, 1.8), mi=2)                   # footing
    lattice_mast(st, x, y, zg + 1.8, zg + mast_h, 2.0, mi=0)
    st.box((x, y, zg + mast_h + 0.4), (2.6, 2.6, 0.8), mi=1)        # slewing ring support
    # mast ties to the frame for the tallest crane are omitted; climbing frame band
    st.box((x, y, zg + mast_h - 6), (2.7, 2.7, 1.6), mi=1)
    st.build(name + '_mast', [M['crane'], M['crane_grey'], M['concrete']])
    # slewing part as its own object rotating about the mast axis
    sl = MB()
    zt = mast_h + 0.8
    sl.box((0, 0, zt + 0.7), (2.4, 2.4, 1.4), mi=1)                  # slewing unit
    sl.box((1.2, -2.2, zt + 0.3), (2.2, 1.8, 2.3), mi=1)              # operator cab
    sl.box((2.31, -2.2, zt + 0.6), (0.02, 1.6, 1.3), mi=3)            # cab glass
    sl.box((1.2, -3.11, zt + 0.6), (1.9, 0.02, 1.2), mi=3)
    lattice_jib(sl, 1.2, jib_len, 1.9, 2.1, zt + 1.4, mi=0, taper_to=1.4)
    # counter-jib (flat platform with walkway) and counterweights
    for s in (-1, 1):
        sl.beam((-1.2, s * 1.0, zt + 1.5), (-cjib_len, s * 1.0, zt + 1.5), 0.35, 0, 0.5)
    for xx in np.arange(-2.0, -cjib_len, -1.5):
        sl.beam((xx, -1.0, zt + 1.5), (xx, 1.0, zt + 1.5), 0.08, 0)
    sl.box((-cjib_len * 0.55, 0, zt + 1.75), (cjib_len * 0.8, 2.2, 0.05), mi=4)   # grating
    for k_ in range(4):
        sl.box((-cjib_len + 1.2 + k_ * 0.75, 0, zt + 0.4), (0.7, 2.6, 2.4), mi=2)
    sl.box((-cjib_len + 5.5, 0, zt + 2.3), (2.4, 1.8, 1.4), mi=1)    # hoist winch
    # tower head (A-frame) and pendant ties
    apex = (0, 0, zt + 9.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            sl.beam((sx * 1.0, sy * 1.0, zt + 1.4), apex, 0.18, 0)
    sl.beam(apex, (jib_len * 0.62, 0, zt + 1.4 + 1.85), 0.06, 4)
    sl.beam(apex, (jib_len * 0.30, 0, zt + 1.4 + 2.0), 0.06, 4)
    sl.beam(apex, (-cjib_len + 1.0, 0, zt + 1.6), 0.06, 4)
    # trolley, hoist ropes, hook block
    hz = hook_z - zg
    sl.box((trolley, 0, zt + 1.2), (2.0, 1.8, 0.5), mi=1)
    for s in (-0.25, 0.25):
        sl.beam((trolley + s, 0, zt + 1.0), (trolley + s, 0, hz + 1.2), 0.045, 4)
    sl.box((trolley, 0, hz + 0.6), (0.9, 0.5, 1.2), mi=5)
    sl.beam((trolley, 0, hz), (trolley, 0, hz - 0.8), 0.15, 4)
    if load == 'chiller':
        for sx in (-1, 1):
            for sy in (-1, 1):
                sl.beam((trolley, 0, hz - 0.8), (trolley + sx * 4.6, sy * 0.9, hz - 7.0), 0.035, 4)
    elif load == 'steel':
        for sx in (-1, 1):
            sl.beam((trolley, 0, hz - 0.8), (trolley + sx * 4.0, 0, hz - 5.0), 0.035, 4)
        for m in range(5):
            sl.box((trolley, -1.0 + m * 0.5, hz - 5.25), (12.0, 0.42, 0.5), mi=6)
    # amber obstruction / work lamps at jib tip and apex (steady, not flashing)
    sl.box((jib_len - 0.2, 0, zt + 1.4 + 1.6), (0.3, 0.3, 0.3), mi=7)
    sl.box((0, 0, zt + 9.2), (0.3, 0.3, 0.3), mi=7)
    slo = sl.build(name + '_slew', [M['crane'], M['crane_grey'], M['concrete'], M['glass'], M['galv'],
                                    M['beacon'], M['steel'], M['beacon']])
    slo.location = (x, y, zg)
    if load == 'chiller':
        ch = instance(CHILLER_ME, name + '_load', (trolley, 0, hz - 7.0 - 2.4), 0.0, 1.0, parent=slo)
        ch.rotation_euler = (0, 0, math.pi / 2)
    fc = slo.driver_add('rotation_euler', 2)
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = f'{slew0:.5f} + {amp:.5f}*sin((frame-1)*{TAU / NF:.12f} + {phase:.4f})'
    return slo


CHILLER_ME = None
TRUCK_ME = None


def chiller_mesh(M):
    """Air-cooled chiller module: 11 m x 2.3 m x 2.4 m, 5 fan shrouds with guards, V-coil sides, control panel."""
    mb = MB()
    mb.box((0, 0, 0.15), (2.3, 11.0, 0.3), mi=1)                    # base rails
    mb.box((0, 0, 1.35), (2.3, 11.0, 2.1), mi=0)
    for j in range(5):
        yy = -4.4 + j * 2.2
        mb.cyl((0, yy, 2.4), 0.98, 0.45, 20, mi=0)
        mb.cyl((0, yy, 2.851), 0.86, 0.01, 20, mi=1)
        for g in range(4):
            a = g * math.pi / 4
            mb.beam((0.86 * math.cos(a), yy + 0.86 * math.sin(a), 2.87), (-0.86 * math.cos(a), yy - 0.86 * math.sin(a), 2.87),
                    0.03, 3)
    for s in (-1, 1):
        mb.box((s * 1.155, 0.4, 1.3), (0.02, 9.6, 1.7), mi=2)
        for k_ in range(9):
            mb.box((s * 1.17, -4.4 + k_ * 1.1, 1.3), (0.04, 0.06, 1.8), mi=0)
    mb.box((0, -5.4, 1.2), (1.8, 0.2, 1.5), mi=0)                    # control panel door
    mb.box((0.5, -5.52, 1.75), (0.08, 0.02, 0.08), mi=4)             # status LED (cyan)
    ob = mb.build('chiller_proto', [M['chiller'], M['dark'], M['coil'], M['galv'], M['led_cyan']], do_link=False)
    add_bevel(ob, 0.02)
    return ob.data


def build_chiller_yard(M):
    me = CHILLER_ME
    tm = MB()
    k = 0
    for row in range(4):
        for colm in range(6):
            x = 104.0 + colm * 11.8
            y = -158.0 + row * 4.4
            for lv in range(2 if (row + colm) % 5 else 1):
                z = 0.18 + lv * 2.95
                instance(me, f'chiller_{k}', (x, y, z), math.pi / 2)
                tm.box((x - 3.5, y, z - 0.09), (0.25, 2.6, 0.18))
                tm.box((x + 3.5, y, z - 0.09), (0.25, 2.6, 0.18))
                k += 1
    # installed units on the plant deck along the clad section's north side (on steel stools)
    for i in range(6):
        x = -150.0 + i * 12.0
        instance(me, f'chiller_inst_{i}', (x, 64.0, 1.2), math.pi / 2)
        tm.box((x, 64.0, 0.6), (11.5, 3.0, 1.2))
    tm.build('dunnage', [M['timber']])
    pl = MB(); pl.box((-120.0, 64.0, 0.3), (78.0, 6.0, 0.6)); pl.build('plant_pad', [M['concrete']])


# ----------------------------------------------------------------------------------------------------------------
# site furniture: cabins, batching plant, fence, parked vehicles
# ----------------------------------------------------------------------------------------------------------------
def build_site(M):
    rng = np.random.default_rng(3)
    cab = MB()
    # two-storey site office blocks (stacked 12 m x 3 m portacabins)
    for blk, (bx, by, mat) in enumerate(((-230.0, -168.0, 1), (-230.0, -150.0, 2))):
        for lv in range(2):
            for i in range(5):
                x = bx + i * 12.4; z = lv * 2.95
                cab.box((x, by, z + 1.45), (12.0, 3.0, 2.9), mi=0)
                for wdw in range(3):
                    cab.box((x - 4 + wdw * 4, by - 1.51, z + 1.6), (1.4, 0.02, 1.1), mi=mat)
        cab.box((bx + 26, by + 1.6, 3.0), (50.0, 0.9, 0.1), mi=3)     # walkway
    for i in range(8):                                                  # stores / welfare cabins
        cab.box((-150.0 + i * 7.0, -178.0, 1.3), (6.0, 2.5, 2.6), mi=0)
    cab.build('cabins', [M['cabin'], M['win_cyan'], M['win_azure'], M['galv']])
    # concrete batching plant: silos, mixer tower, aggregate bays
    bp = MB()
    for i in range(3):
        bp.cyl((-215.0 + i * 5.0, 140.0, 6.0), 1.9, 12.0, 20, mi=0)
        bp.cyl((-215.0 + i * 5.0, 140.0, 18.0), 1.9, 1.5, 20, mi=0, r2=0.3)
        bp.cyl((-215.0 + i * 5.0, 140.0, 0.0), 0.5, 6.0, 8, mi=1)
        for lg in range(4):
            a = lg * math.pi / 2 + 0.78
            bp.beam((-215.0 + i * 5.0 + 1.6 * math.cos(a), 140.0 + 1.6 * math.sin(a), 0),
                    (-215.0 + i * 5.0 + 1.3 * math.cos(a), 140.0 + 1.3 * math.sin(a), 6.2), 0.18, 1)
    bp.box((-196.0, 140.0, 7.0), (6.0, 6.0, 6.0), mi=0)
    bp.beam((-196.0, 130.0, 1.0), (-196.0, 137.0, 9.5), 1.0, 1, 0.6)
    for i in range(4):
        bp.box((-222.0 + i * 9.0, 112.0, 1.5), (0.4, 10.0, 3.0), mi=2)
    bp.build('batching', [M['silo'], M['galv'], M['concrete']])
    # aggregate heaps
    agg = MB()
    for i in range(3):
        agg.pyramid((-217.5 + i * 9.0, 112.0, 0.0), 3.8, 3.2)
    ag = agg.build('aggregate', [M['load']], smooth=True)
    # site hoarding fence with a gate on the east side
    fm = MB()
    x0, y0, x1, y1 = SITE
    x0 += 12; y0 += 12; x1 -= 12; y1 -= 12
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        L = math.hypot(bx - ax, by - ay); n = int(L / 3.0)
        for i in range(n):
            px = ax + (bx - ax) * (i + 0.5) / n; py = ay + (by - ay) * (i + 0.5) / n
            if px > x1 - 1 and -60 < py < 40:
                continue                                       # gate for the haul road
            if px < x0 + 1 and -180 < py < -120:
                continue                                       # access gate
            rz = math.atan2(by - ay, bx - ax)
            fm.box((px, py, 1.25), (2.96, 0.05, 2.5), rz=rz)
    fo = fm.build('fence', [M['fence']])
    fo.visible_shadow = False
    # parked pickups and a couple of concrete mixers near the offices
    pk = MB()
    for i in range(14):
        x = -240.0 + (i % 7) * 3.4; y = -128.0 - (i // 7) * 7.5
        if rng.random() < 0.15:
            continue
        pk.box((x, y, 0.75), (2.0, 5.3, 0.9), mi=0)
        pk.box((x, y + 0.7, 1.55), (1.9, 2.1, 0.8), mi=1)
        for sx in (-0.85, 0.85):
            for sy in (-1.7, 1.6):
                pk.box((x + sx, y + sy, 0.38), (0.3, 0.76, 0.76), mi=2)
    pk.build('pickups', [M['pickup'], M['glass'], M['tyre']])
    # shipping containers (muted real-world liveries), stacked up to two high
    ct = MB()
    for i in range(22):
        row = i // 8
        x = -150.0 + (i % 8) * 6.6 + rng.uniform(-0.3, 0.3)
        y = -142.0 - row * 13.0
        lv = 1 if (i % 5 == 1 and row == 0) else 0
        ct.box((x, y, 1.3), (2.44, 12.19, 2.59), mi=int(rng.integers(0, 4)))
        if lv:
            ct.box((x, y, 3.9), (2.44, 12.19, 2.59), mi=int(rng.integers(0, 4)))
    cto = ct.build('containers', [M['ct_rust'], M['ct_blue'], M['ct_white'], M['ct_sand']])
    add_bevel(cto, 0.05)
    # spoil heaps and sand stockpiles from the foundation dig
    hp = MB()
    for k_, (hx, hy, hr, hh) in enumerate(((215.0, 120.0, 14.0, 6.0), (240.0, 150.0, 10.0, 4.5), (190.0, 160.0, 12.0, 5.0),
                                           (-250.0, 60.0, 11.0, 4.0), (60.0, 150.0, 16.0, 6.5), (-40.0, 160.0, 9.0, 3.5))):
        # tipped heap: lumpy, slumped, elongated along the tipping direction
        nr, ns = 10, 28
        rr = np.linspace(0, 1, nr + 1)[1:]
        aa = np.linspace(0, TAU, ns, endpoint=False)
        R_, A_ = np.meshgrid(rr, aa, indexing='ij')
        lob = 1.0 + 0.22 * np.sin(2 * A_ + k_) + 0.12 * np.sin(5 * A_ + 2 * k_)
        X_ = hx + hr * R_ * lob * np.cos(A_) * 1.3; Y_ = hy + hr * R_ * lob * np.sin(A_)
        bump_ = 0.5 * (fbm(X_ / 3.0, Y_ / 3.0, 3, 300 + k_) - 0.5) * (1 - R_)
        Z_ = hh * np.clip(1 - R_, 0, 1) ** 0.85 + hh * bump_ - 0.05
        V_ = np.vstack([[hx, hy, hh * 1.0]] + [np.stack([X_.ravel(), Y_.ravel(), Z_.ravel()], 1)])
        F_ = [(0, 1 + j, 1 + (j + 1) % ns) for j in range(ns)]
        for i in range(nr - 1):
            for j in range(ns):
                a0 = 1 + i * ns + j; a1 = 1 + i * ns + (j + 1) % ns
                F_.append((a0, a0 + ns, a1 + ns, a1))
        hp._add(V_, F_, 0)
    hpo = hp.build('heaps', [M['load']], smooth=True)
    # parked tippers and a mixer line-up near the batching plant
    for i, (x, y, r) in enumerate(((-170.0, 105.0, 0.2), (-170.0, 92.0, 0.15), (-160.0, 80.0, 0.3), (210.0, -95.0, 1.7),
                                   (222.0, -96.0, 1.6), (234.0, -94.0, 1.65))):
        instance(TRUCK_ME, f'parked_{i}', (x, y, 0.08), r)


# ----------------------------------------------------------------------------------------------------------------
# haul road and trucks
# ----------------------------------------------------------------------------------------------------------------
def chaikin(pts, it=5, closed=True):
    P = np.asarray(pts, float)
    for _ in range(it):
        Q = []
        n = len(P)
        rng_ = range(n) if closed else range(n - 1)
        if not closed:
            Q.append(P[0])
        for i in rng_:
            a = P[i]; b = P[(i + 1) % n]
            Q.append(0.75 * a + 0.25 * b); Q.append(0.25 * a + 0.75 * b)
        if not closed:
            Q.append(P[-1])
        P = np.array(Q)
    return P


def resample_closed(P, step):
    Q = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    s = np.concatenate([[0], np.cumsum(seg)])
    L = s[-1]
    n = int(round(L / step))
    t = np.linspace(0, L, n, endpoint=False)
    x = np.interp(t, s, Q[:, 0]); y = np.interp(t, s, Q[:, 1])
    return np.stack([x, y], 1), L


def haul_loop():
    C = np.array(HAUL_C)
    d = np.gradient(C, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
    nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    lane = 5.0
    A = C + nrm * (-lane)                     # outbound keeps right
    B = (C + nrm * lane)[::-1]
    R = 17.0
    # turning bulbs: circles beyond the ends
    def bulb(p, dirv, side_from, n=7):
        c = p + dirv * R * 0.7
        a0 = math.atan2(side_from[1], side_from[0])
        return [c + R * np.array([math.cos(a0 + k * math.pi / (n - 1)), math.sin(a0 + k * math.pi / (n - 1))])
                for k in range(n)]
    far = bulb(C[-1], d[-1], -nrm[-1])
    near = bulb(C[0], -d[0], nrm[0])
    ctrl = list(A) + far + list(B) + near
    P = chaikin(ctrl, 5)
    P, L = resample_closed(P, 0.5)
    return P, L


def build_haul(M):
    P, L = haul_loop()
    # road surface: ribbon along the loop, 8.5 m wide, slightly raised compacted fill
    n = len(P)
    d = np.roll(P, -1, 0) - np.roll(P, 1, 0); d /= np.linalg.norm(d, axis=1)[:, None]
    nrm = np.stack([-d[:, 1], d[:, 0]], 1)
    step = 6
    idx = np.arange(0, n, step)
    Lp = P[idx] + nrm[idx] * 4.6; Rp = P[idx] - nrm[idx] * 4.6
    zl = terrain_h(Lp[:, 0], Lp[:, 1]); zr = terrain_h(Rp[:, 0], Rp[:, 1])
    zc = np.maximum(zl, zr) + 0.06
    V = np.vstack([np.c_[Lp, zc], np.c_[Rp, zc]])
    m = len(idx)
    F = np.array([(j, (j + 1) % m, m + (j + 1) % m, m + j) for j in range(m)])
    t = NT('haul_road')
    p = t.pos()
    n1 = t.noise(p, 0.05, 4, 0.6); n2 = t.noise(p, 1.2, 3, 0.6)
    c = t.mix(n1, lin(202, 160, 120), lin(180, 136, 98))
    c = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.5), 1.0, True), c, lin(164, 120, 86))
    road_mat = t.done(t.bsdf(c, 0.9, 0.0, 0.35, Normal=t.bump(n2, 0.15, 0.1)))
    ob = mesh_object('haul_road', V, F, [road_mat], smooth=True)
    ob.visible_shadow = False
    return P, L


def truck_mesh(M):
    """Rigid 3-axle tipper (~9.2 m), forward = +X."""
    mb = MB()
    mb.box((0.0, 0, 1.05), (8.6, 1.0, 0.35), mi=3)                    # chassis rails
    mb.box((3.35, 0, 2.05), (2.0, 2.45, 2.3), mi=0)                   # cab
    mb.box((4.36, 0, 2.45), (0.02, 2.2, 0.9), mi=4)                   # windscreen
    mb.box((3.6, -1.235, 2.5), (1.2, 0.02, 0.7), mi=4)
    mb.box((3.6, 1.235, 2.5), (1.2, 0.02, 0.7), mi=4)
    mb.box((4.4, 0, 1.15), (0.2, 2.45, 0.5), mi=3)                    # bumper
    mb.box((3.4, 0, 3.24), (1.6, 1.0, 0.08), mi=3)                    # roof rack
    mb.box((3.0, 0, 3.36), (0.22, 0.22, 0.16), mi=5)                  # amber beacon (steady)
    mb.box((-1.2, 0, 2.25), (5.6, 2.5, 1.7), mi=1)                    # tipper body
    mb.box((1.55, 0, 2.5), (0.1, 2.5, 2.2), mi=1)                     # headboard
    mb.pyramid((-1.2, 0, 3.0), 1.15, 0.9, mi=2)                       # load heap
    mb.box((-1.2, 0, 3.05), (5.3, 2.3, 0.2), mi=2)
    for ax in (3.2, -1.3, -2.75):
        for s in (-1, 1):
            mb.cylx((ax, s * 0.98, 0.56), 0.56, 0.62 if ax < 0 else 0.4, 14, mi=6)
    ob = mb.build('truck_proto', [M['truck_cab'], M['tipper'], M['load'], M['dark'], M['glass'], M['beacon'],
                                  M['tyre']], do_link=False)
    add_bevel(ob, 0.04)
    return ob.data


def plume_mesh():
    """Widening, slightly rising tube of dust behind the truck (local -X), resting on the ground."""
    rings = []
    us = np.concatenate([np.linspace(2.5, 10, 5), np.linspace(12, 72, 16)])
    n = 14
    for u in us:
        ub = max(u - 3.0, 0.0)
        ry = 1.3 + 0.26 * ub; rz = 0.9 + 0.17 * ub
        cz = rz * 0.55
        a = np.linspace(0, TAU, n, endpoint=False)
        rings.append(np.stack([np.full(n, -u), ry * np.cos(a), cz + rz * np.sin(a)], 1))
    V = np.vstack(rings)
    F = []
    for i in range(len(us) - 1):
        for j in range(n):
            F.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    me = bpy.data.meshes.new('plume')       # open tube: no end caps
    me.from_pydata([tuple(v) for v in V], [], F)
    me.shade_smooth()
    return me


def build_trucks(M, P, L):
    spacing_target = 95.0
    N = int(round(L / spacing_target))
    sp = L / N
    tm = TRUCK_ME
    pm = plume_mesh(); pm.materials.append(M['dust'])
    seg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)
    s_cum = np.concatenate([[0], np.cumsum(seg)])
    Q = np.vstack([P, P[:1]])

    def at(s):
        s = s % L
        x = np.interp(s, s_cum, Q[:, 0]); y = np.interp(s, s_cum, Q[:, 1])
        return x, y
    bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    for k in range(N):
        tr = bpy.data.objects.new(f'truck_{k:02d}', tm)
        link(tr)
        pl = bpy.data.objects.new(f'plume_{k:02d}', pm)
        pl.parent = tr
        pl.visible_shadow = False
        link(pl)
        fr = np.arange(-1, NF + 3)
        s = k * sp + (fr - 1) / NF * sp
        # uneven traffic: a monotonic warp of position along the loop (bunching, slowing in places). It depends
        # only on loop position, so truck k at frame 301 still lands exactly where truck k+1 was at frame 1.
        s = s + 40.0 * np.sin(TAU * 3 * s / L) + 12.0 * np.sin(TAU * 7 * s / L + 1.0)
        x, y = at(s); xf, yf = at(s + 3.0); xb, yb = at(s - 3.0)
        hd = np.unwrap(np.arctan2(yf - yb, xf - xb))
        zc = terrain_h(x, y); zf = terrain_h(xf, yf); zb = terrain_h(xb, yb)
        z = np.maximum(zc, 0.5 * (zf + zb)) + 0.08
        pitch = -np.arctan2(zf - zb, 6.0)
        for i, f in enumerate(fr):
            tr.location = (x[i], y[i], z[i])
            tr.rotation_euler = (0.0, pitch[i], hd[i])
            tr.keyframe_insert('location', frame=int(f))
            tr.keyframe_insert('rotation_euler', frame=int(f))
    print(f'haul loop {L:.0f} m, {N} trucks, {sp:.1f} m spacing = {sp / 10 * 3.6:.0f} km/h', flush=True)


# ----------------------------------------------------------------------------------------------------------------
# Najdi village, palms, shrubs
# ----------------------------------------------------------------------------------------------------------------
def build_village(M):
    rng = np.random.default_rng(21)
    A = MB(); B = MB(); W = MB()
    x0, y0, x1, y1 = VILLAGE
    placed = []
    tries = 0
    while len(placed) < 46 and tries < 3000:
        tries += 1
        w = rng.uniform(9, 24); d = rng.uniform(8, 20)
        x = rng.uniform(x0 + 20, x1 - 20); y = rng.uniform(y0 + 20, y1 - 20)
        ok = all(abs(x - px) > (w + pw) / 2 + 4 or abs(y - py) > (d + pd) / 2 + 4 for px, py, pw, pd in placed)
        if not ok:
            continue
        placed.append((x, y, w, d))
        mb = A if rng.random() < 0.55 else B
        h = rng.choice([3.8, 4.2, 7.2, 7.8]) + rng.uniform(-0.2, 0.3)
        mb.box((x, y, h / 2), (w, d, h))
        # parapet with stepped triangular crenellations (Najdi shurfat)
        ph = 0.9
        mb.box((x, y - d / 2 + 0.2, h + ph / 2), (w, 0.4, ph)); mb.box((x, y + d / 2 - 0.2, h + ph / 2), (w, 0.4, ph))
        mb.box((x - w / 2 + 0.2, y, h + ph / 2), (0.4, d, ph)); mb.box((x + w / 2 - 0.2, y, h + ph / 2), (0.4, d, ph))
        for xx in np.arange(x - w / 2 + 0.6, x + w / 2 - 0.3, 1.2):
            mb.pyramid((xx, y - d / 2 + 0.2, h + ph), 0.22, 0.75); mb.pyramid((xx, y + d / 2 - 0.2, h + ph), 0.22, 0.75)
        for yy in np.arange(y - d / 2 + 0.6, y + d / 2 - 0.3, 1.2):
            mb.pyramid((x - w / 2 + 0.2, yy, h + ph), 0.22, 0.75); mb.pyramid((x + w / 2 - 0.2, yy, h + ph), 0.22, 0.75)
        # small triangular vents / dark window slits and a timber door
        for xx in np.arange(x - w / 2 + 2.0, x + w / 2 - 1.5, 3.0):
            W.box((xx, y - d / 2 - 0.02, h - 1.2), (0.5, 0.06, 0.7), mi=0)
        W.box((x + rng.uniform(-w / 3, w / 3), y - d / 2 - 0.03, 1.2), (1.3, 0.06, 2.4), mi=1)
        if h > 7 and rng.random() < 0.4:      # roof stair-house
            mb.box((x + w / 4, y + d / 4, h + 1.6), (3.5, 3.5, 3.2))
    # watchtowers (tapered round mud towers) and a low compound wall
    for (tx, ty) in ((-160.0, 1010.0), (300.0, 1270.0), (100.0, 995.0)):
        A.cyl((tx, ty, 0), 3.4, 13.0, 18, r2=2.6)
        for k in range(14):
            a = k * TAU / 14
            A.pyramid((tx + 2.4 * math.cos(a), ty + 2.4 * math.sin(a), 13.0), 0.25, 0.8)
    for (ax, ay), (bx, by) in (((-180, 990), (320, 990)), ((320, 990), (320, 1290)), ((-180, 990), (-180, 1290))):
        L = math.hypot(bx - ax, by - ay)
        A.beam((ax, ay, 1.6), (bx, by, 1.6), 0.8, 0, 3.2)
    for ob in (A.build('najdi_a', [M['adobe1']]), B.build('najdi_b', [M['adobe2']])):
        add_bevel(ob, 0.08, 1)
    W.build('najdi_openings', [M['dark'], M['wood_door']])


def palm_mesh(M, seed):
    rng = np.random.default_rng(seed)
    mb = MB()
    H = 9.0
    lean = rng.uniform(-0.4, 0.4, 2)
    mb.cyl((0, 0, 0), 0.32, H, 8, mi=0, r2=0.24)
    top = np.array([0.0, 0.0, H])
    for k in range(16):
        a = k * TAU / 16 + rng.uniform(-0.15, 0.15)
        up = rng.uniform(-0.2, 0.9)
        L = rng.uniform(3.6, 4.6)
        pts = []
        for i in range(7):
            s = i / 6.0
            r = L * s
            droop = (up * s - 1.25 * s * s) * L * 0.55
            pts.append(top + np.array([r * math.cos(a), r * math.sin(a), droop]))
        side = np.array([-math.sin(a), math.cos(a), 0.0])
        for i in range(6):
            wa = 0.55 * math.sin(math.pi * (i + 0.5) / 6.5) + 0.05
            p0, p1 = pts[i], pts[i + 1]
            v = [p0 - side * wa, p0 + side * wa, p1 + side * wa, p1 - side * wa]
            mb._add([q + np.array([0, 0, -0.12]) for q in v[:2]] + v[2:], [(0, 1, 2, 3)], 1)
    ob = mb.build('palm_proto', [M['palm_trunk'], M['frond']], smooth=True, do_link=False)
    return ob.data


def build_palms(M):
    rng = np.random.default_rng(5)
    protos = [palm_mesh(M, s) for s in range(4)]
    x0, y0, x1, y1 = FARM
    k = 0
    for gx in np.arange(x0 + 10, x1 - 5, 9.0):
        for gy in np.arange(y0 + 10, y1 - 5, 9.0):
            if rng.random() < 0.12:
                continue
            instance(protos[k % 4], f'palm_{k}', (gx + rng.uniform(-1.2, 1.2), gy + rng.uniform(-1.2, 1.2), 0),
                     rng.uniform(0, TAU), rng.uniform(0.8, 1.15))
            k += 1
    # scattered palms inside and around the village
    vx0, vy0, vx1, vy1 = VILLAGE
    for i in range(70):
        x = rng.uniform(vx0 - 40, vx1 + 40); y = rng.uniform(vy0 - 40, vy0 + 40)
        instance(protos[i % 4], f'vpalm_{i}', (x, y, th1(x, y)), rng.uniform(0, TAU), rng.uniform(0.7, 1.2))
    # farm plot ground cover (irrigated, darker soil) and mud boundary wall
    f = MB(); f.box(((x0 + x1) / 2, (y0 + y1) / 2, 0.02), (x1 - x0, y1 - y0, 0.06))
    fo = f.build('farm_soil', [M['wood_door']])
    fw = MB()
    for (ax, ay), (bx, by) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x0, y0), (x0, y1))):
        fw.beam((ax, ay, 1.2), (bx, by, 1.2), 0.6, 0, 2.4)
    fw.build('farm_wall', [M['adobe1']])
    print(f'palms {k + 70}', flush=True)


def build_shrubs(M):
    rng = np.random.default_rng(9)
    N = 2600
    x = rng.uniform(-1400, 1800, N); y = rng.uniform(-900, 1800, N)
    keep = flat_mask(x, y) < 0.05
    x = x[keep]; y = y[keep]
    z = terrain_h(x, y)
    mb = MB()
    for i in range(len(x)):
        r = rng.uniform(0.5, 1.4)
        mb.cyl((x[i], y[i], z[i] - 0.1), r, r * rng.uniform(0.6, 1.0), 7, mi=0, r2=r * 0.35)
    t = NT('shrub')
    p = t.pos()
    c = t.mix(t.noise(p, 2.0), lin(96, 86, 60), lin(70, 66, 48))
    sm = t.done(t.bsdf(c, 0.9, 0.0, 0.3, Normal=t.bump(t.noise(p, 8.0, 3), 0.8, 0.2)))
    mb.build('shrubs', [sm], smooth=True)


# ----------------------------------------------------------------------------------------------------------------
# world, haze, camera, render
# ----------------------------------------------------------------------------------------------------------------
def build_world(scene):
    w = bpy.data.worlds.new('sky')
    scene.world = w
    nt = w.node_tree
    nt.nodes.clear()
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'SINGLE_SCATTERING'       # Nishita
    sky.sun_disc = False                     # the sun lamp carries the direct light
    sky.sun_elevation = SUN_ELEV
    sky.sun_rotation = SUN_ROT
    sky.altitude = 600.0                     # Najd plateau
    sky.air_density = 1.0
    sky.aerosol_density = 1.3                # dusty morning air
    sky.ozone_density = 2.0
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 0.34
    out = nt.nodes.new('ShaderNodeOutputWorld')
    # a whisper of violet high in the sky away from the sun (kept in the brand's indigo family)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value = 0.05; mr.inputs['From Max'].default_value = 0.6
    nt.links.new(sep.outputs[2], mr.inputs['Value'])
    mmul = nt.nodes.new('ShaderNodeMath'); mmul.operation = 'MULTIPLY'
    nt.links.new(mr.outputs[0], mmul.inputs[0]); mmul.inputs[1].default_value = 0.5
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    nt.links.new(mmul.outputs[0], mix.inputs[0])
    nt.links.new(sky.outputs[0], mix.inputs[6])
    mix.inputs[7].default_value = (0.95, 0.82, 1.08, 1)
    nt.links.new(mix.outputs[2], bg.inputs['Color'])
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    ld = bpy.data.lights.new('sun', 'SUN')
    ld.energy = 6.0
    ld.color = (1.0, 0.70, 0.44)
    ld.angle = math.radians(0.6)
    sun = bpy.data.objects.new('sun', ld)
    sun.rotation_mode = 'QUATERNION'
    sun.rotation_quaternion = SUN_DIR.to_track_quat('Z', 'Y')
    link(sun)


def build_haze(M):
    """Homogeneous dust haze for aerial perspective (warm toward the sun, violet-grey in the shadowed distance)."""
    t = NT('haze')
    vol = t.n('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.96, 0.86, 0.80, 1)
    vol.inputs['Density'].default_value = 0.00016
    vol.inputs['Anisotropy'].default_value = 0.5
    vol.inputs['Absorption Color'].default_value = (0.92, 0.90, 1.0, 1)
    t.l(vol.outputs[0], t.out.inputs['Volume'])
    S = 32000.0; Z0 = -80.0; Z1 = 900.0
    v = [(-S, -S, Z0), (S, -S, Z0), (S, S, Z0), (-S, S, Z0), (-S, -S, Z1), (S, -S, Z1), (S, S, Z1), (-S, S, Z1)]
    ob = mesh_object('haze', v, MB.BOXF, [t.m])
    ob.visible_shadow = False


CAM_LENS = 40.0
CAM_BASE = (-260.0, -560.0, 210.0)
CAM_TGT = (160.0, 500.0, -20.0)
CAM_ORBIT = (70.0, 30.0, 6.0)


def build_camera(scene):
    cd = bpy.data.cameras.new('cam')
    cd.lens = CAM_LENS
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
    # slow orbiting drone move: closed ellipse around the site (mostly tangential), one loop per 10 s
    w = f'((frame-1)*{TAU / NF:.12f})'
    base = Vector(CAM_BASE)
    piv = Vector((40.0, 30.0, 6.0))
    fwd = (piv - base); fwd.z = 0; fwd.normalize()
    side = Vector((fwd.y, -fwd.x, 0.0))
    A, Bf, Cz = CAM_ORBIT
    for i in range(3):
        e = f'{base[i]:.3f} + {A * side[i]:.4f}*sin({w}) + {Bf * fwd[i]:.4f}*(cos({w})-1)'
        if i == 2:
            e = f'{base[2]:.3f} + {Cz}*sin({w} + 1.2)'
        fc = cam.driver_add('location', i); fc.driver.type = 'SCRIPTED'; fc.driver.expression = e
    tb = Vector(CAM_TGT)
    for i in range(3):
        e = f'{tb[i]:.3f} + {-14.0 * side[i]:.4f}*sin({w})'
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
    c.adaptive_threshold = 0.06
    c.adaptive_min_samples = 6
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.seed = 11
    c.use_animated_seed = True
    c.max_bounces = 3; c.diffuse_bounces = 0; c.glossy_bounces = 1; c.transmission_bounces = 2
    c.volume_bounces = 0; c.transparent_max_bounces = 4
    c.sample_clamp_direct = 0.0; c.sample_clamp_indirect = 2.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False; c.caustics_refractive = False
    c.use_light_tree = True
    c.use_auto_tile = False                  # one tile: no overlap re-render / per-tile denoise at 2560 px
    try:
        c.volume_step_rate = 4.0; c.volume_max_steps = 256
    except Exception:
        pass
    vs = scene.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    vs.exposure = 0.0
    scene.display_settings.display_device = 'sRGB'


# ----------------------------------------------------------------------------------------------------------------
# post: gentle grade (indigo shadows, warm highlights) and lens imperfections (vignette, faint CA, grain)
# ----------------------------------------------------------------------------------------------------------------
def post(path, frame):
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
    H, W, _ = im.shape
    lum = (im * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
    sh = np.clip(1.0 - lum / 0.45, 0, 1) ** 1.6
    hi = np.clip((lum - 0.55) / 0.45, 0, 1) ** 1.5
    im = im + sh * np.array([0.010, -0.004, 0.030], np.float32) + hi * np.array([0.012, 0.004, -0.014], np.float32)
    im = np.clip(im, 0, 1)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2) / (W / 2); ny = (yy - H / 2) / (H / 2)
    r2 = (nx * nx * 0.75 + ny * ny * 0.75)
    vig = 1.0 - 0.15 * r2 ** 1.3
    out = np.empty_like(im)
    for ch, k in ((0, 1.0 + 0.0005), (1, 1.0), (2, 1.0 - 0.0005)):
        sx = (xx - W / 2) * k + W / 2; sy = (yy - H / 2) * k + H / 2
        x0 = np.clip(np.floor(sx).astype(int), 0, W - 2); y0 = np.clip(np.floor(sy).astype(int), 0, H - 2)
        fx = np.clip(sx - x0, 0, 1); fy = np.clip(sy - y0, 0, 1)
        c = im[..., ch]
        out[..., ch] = (c[y0, x0] * (1 - fx) * (1 - fy) + c[y0, x0 + 1] * fx * (1 - fy) +
                        c[y0 + 1, x0] * (1 - fx) * fy + c[y0 + 1, x0 + 1] * fx * fy)
    out *= vig[..., None]
    rng = np.random.default_rng(1000 + frame)
    g = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    l2 = out.mean(-1, keepdims=True)
    out += g[..., None] * 0.010 * (0.35 + 0.65 * np.sqrt(np.clip(l2, 0, 1)))
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=6)


# ----------------------------------------------------------------------------------------------------------------
def main():
    global CHILLER_ME, TRUCK_ME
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
    ap.add_argument('--build-only', action='store_true')
    ap.add_argument('--frames', default='', help='comma list of frames (overrides --start/--end)')
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)

    import time as _t
    _tb = _t.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, args)
    if args.threads:
        scene.render.threads_mode = 'FIXED'; scene.render.threads = args.threads
    M = materials()
    M['led_cyan'] = mat_emit('led_cyan', CYAN, 12.0)
    CHILLER_ME = chiller_mesh(M)
    TRUCK_ME = truck_mesh(M)
    build_world(scene)
    build_terrain(M, args.preview)
    build_hall(M)
    build_chiller_yard(M)
    build_site(M)
    P, L = build_haul(M)
    build_trucks(M, P, L)
    build_village(M)
    build_palms(M)
    build_shrubs(M)
    # three tower cranes: different heights so the jibs clear each other; slew swings with distinct phases
    build_crane(M, 'craneA', (-62.0, 64.0), 60.0, 58.0, 18.0, math.radians(-60), math.radians(28), 0.0, 34.0, 46.0, 'steel')
    build_crane(M, 'craneB', (30.0, -64.0), 72.0, 64.0, 20.0, math.radians(130), math.radians(24), 2.1, 40.0, 40.0, 'chiller')
    build_crane(M, 'craneC', (128.0, 62.0), 50.0, 52.0, 17.0, math.radians(200), math.radians(32), 4.0, 26.0, 30.0, None)
    build_camera(scene)
    print(f'scene built in {_t.time() - _tb:.1f} s', flush=True)
    try:
        print('cpu:', [l for l in open('/proc/cpuinfo') if l.startswith('model name')][0].strip(), os.cpu_count(), flush=True)
    except Exception:
        pass
    if args.build_only:
        print('build ok', flush=True)
        return

    _last = ['']
    _t0 = [_t.time()]

    import re as _re
    _seen = set()

    def _stats(st):
        # log each render stage once (digits stripped) with its start time, for profiling on the runner
        msg = str(st).split('|')[-1].strip()
        key = _re.sub(r'[0-9.]+', '#', msg)
        if key not in _seen or ('Sample' in msg and msg.endswith('/' + str(args.samples))):
            _seen.add(key)
            print(f'  [{_t.time() - _t0[0]:6.1f}s] {msg}', flush=True)
    bpy.app.handlers.render_stats.append(_stats)
    frames = [int(v) for v in args.frames.split(',') if v] or list(range(args.start, args.end + 1))
    import time
    for f in frames:
        t0 = time.time(); _t0[0] = t0; _seen.clear()
        scene.frame_set(f)
        # TEMP A/B profiling
        scene.render.use_motion_blur = (f != 151)
        scene.cycles.use_denoising = (f != 152)
        if f == 153:
            for m in bpy.data.materials:
                if m.name == 'terrain':
                    nt = m.node_tree; bs = [n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'][0]
                    for l in list(bs.inputs['Normal'].links): nt.links.remove(l)
        if f == 154:
            for o_ in bpy.data.objects:
                if o_.name.startswith(('palm', 'vpalm', 'plume')): o_.hide_render = True
        path = os.path.join(args.out, f'frame_{f:04d}.png')
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        post(path, f)
        print(f'wrote {path} in {time.time() - t0:.1f} s', flush=True)


if __name__ == '__main__':
    main()
