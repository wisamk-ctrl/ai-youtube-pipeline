#!/usr/bin/env python3
"""saudi-desert-buildout (v4): low drone pass over the work front of a giant AI data-hall build in the Najd desert.

A drone hangs 38 m up, 50 mm lens, looking east along the steel frame of a 430 m data hall going up on its slab.
The near end is still rebar mats, pile caps and yellow formwork with crews tying steel; a mobile crane is setting
the next column; behind it the frame climbs to full height, then roof trusses (a tower crane is flying one in),
roof deck and cladding at the far end. A haul road with tippers raising dust runs beside it; a hazy Tuwaiq-style
escarpment with wadis and talus fans closes the horizon. Winter morning, sun low in the east-south-east (3/4
backlight), strong shadows, dust haze with depth.

Everything is built from code (no .blend, no downloaded assets) and rendered with Cycles.

    python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Frames are 1-based; 300 frames = 10 s at 30 fps, seamless loop (frame 301 == frame 1): every motion is a periodic
function of w = 2*pi*(frame-1)/300, and the tippers run a closed haul loop, evenly spaced, each covering exactly one
spacing in 10 s. Keyframes are baked only around the frames being rendered (closed-form, so deterministic).
"""
import argparse
import math
import os
import sys

import numpy as np
import bpy
from mathutils import Vector, Euler

FPS = 30
NF = 300
TAU = 2.0 * math.pi
HERE = os.path.dirname(os.path.abspath(__file__))
KEYF = [1]          # frames that get baked keyframes (set in main from the frames being rendered)


def srgb(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


def lin(r, g, b):
    return tuple(((c / 255 + 0.055) / 1.055) ** 2.4 for c in (r, g, b)) + (1.0,)


CYAN = srgb('#22D3EE')
AZURE = srgb('#3B82F6')
AMBER = srgb('#F59E0B')
GOLD = srgb('#D9B13B')
WARMW = (1.0, 0.80, 0.62, 1.0)

# winter morning over Najd: sun at compass azimuth 118 deg (ESE), 15 deg up. Camera looks ~east: 3/4 backlight.
SUN_ELEV = math.radians(15.0)
SUN_ROT = math.radians(118.0)
SUN_DIR = Vector((math.sin(SUN_ROT) * math.cos(SUN_ELEV), math.cos(SUN_ROT) * math.cos(SUN_ELEV), math.sin(SUN_ELEV)))

FOG_DIST = 2600.0                       # metres for 63 % haze (dusty winter morning)
FOG_COOL = (0.66, 0.60, 0.82, 1.0)      # away from the sun: violet-indigo dust haze (brand ambient)
FOG_WARM = (1.0, 0.72, 0.48, 1.0)       # toward the sun: warm backlit dust
FOG_I0, FOG_I1 = 0.20, 0.42


def wph(f):
    return TAU * (np.asarray(f, float) - 1.0) / NF


# ----------------------------------------------------------------------------------------------------------------
# deterministic numpy noise
# ----------------------------------------------------------------------------------------------------------------
def _hash(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF).astype(np.float64) / float(0xFFFFFF)


def vnoise(x, y, seed=0):
    x = np.asarray(x, float); y = np.asarray(y, float)
    ix = np.floor(x); iy = np.floor(y)
    fx = x - ix; fy = y - iy
    ux = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
    uy = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    ix = ix.astype(np.int64); iy = iy.astype(np.int64)
    a = _hash(ix, iy, seed); b = _hash(ix + 1, iy, seed)
    c = _hash(ix, iy + 1, seed); d = _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * ux) + ((c + (d - c) * ux) - (a + (b - a) * ux)) * uy


def fbm(x, y, octaves=4, seed=0):
    x = np.asarray(x, float); y = np.asarray(y, float)
    s = np.zeros(np.broadcast(x, y).shape); amp = 0.5; f = 1.0; norm = 0.0
    for o in range(octaves):
        s += amp * vnoise(x * f, y * f, seed + o * 17)
        norm += amp; amp *= 0.5; f *= 2.03
    return s / norm


def ridged(x, y, octaves, seed):
    s = np.zeros(np.broadcast(x, y).shape); amp = 0.5; f = 1.0; norm = 0.0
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


# ----------------------------------------------------------------------------------------------------------------
# layout (metres; X east, Y north, Z up)
# ----------------------------------------------------------------------------------------------------------------
GX = [-72.0 + 12.0 * k for k in range(37)]       # hall grid lines along X (12 m bays), -72 .. 360
GY = [0.0, 28.0, 56.0, 84.0]                     # three 28 m spans
POUR_X = -14.0                                   # slab poured east of this; rebar mats west of it
PAD = (-330.0, -150.0, 560.0, 230.0)             # graded site pad
ROAD_Y = -46.0                                   # haul road centre line (runs along X past the hall)
HEAPS = [(-60.0, -100.0, 16.0, 5.5), (-25.0, -112.0, 11.0, 4.0), (40.0, -118.0, 18.0, 6.5), (150.0, -110.0, 13.0, 4.5),
         (230.0, -122.0, 20.0, 7.0), (-120.0, 120.0, 14.0, 5.0), (430.0, 150.0, 22.0, 7.5), (380.0, -120.0, 15.0, 5.0)]
TRENCH = (-100.0, -9.0, -20.0, -6.0)             # service trench south of the unpoured bays (x0, y0, x1, y1)


def pad_mask(x, y):
    return smoothstep(18.0, 0.0, sd_box(x, y, PAD))


def road_v(x, y):
    """Signed lateral offset from the haul road centre, with a gentle meander."""
    return y - ROAD_Y - 1.2 * (vnoise(x / 90.0, 3.3, 5) - 0.5)


def terrain_h(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    # natural ground: gravel plain with long swells, low dune ridges further out (wind from the north)
    nat = 4.0 * (fbm(x / 700.0, y / 700.0, 4, 1) - 0.5) + 1.2 * (fbm(x / 120.0, y / 120.0, 3, 2) - 0.5)
    dz = ridged(x / 260.0, y / 90.0, 3, 3)
    dmask = smoothstep(0.45, 0.75, fbm(x / 1400.0, y / 1400.0, 2, 4)) * smoothstep(250.0, 700.0, sd_box(x, y, PAD))
    nat = nat + 7.0 * dz * dmask + 1.0
    # graded pad: cut flat with grader texture, cut bank at its edge
    pm = pad_mask(x, y)
    padz = 0.06 * (fbm(x / 4.0, y / 4.0, 3, 6) - 0.5) + 0.04 * np.sin(y * 1.7 + 2.0 * vnoise(x / 30.0, y / 30.0, 7))
    z = nat * (1.0 - pm) + padz * pm
    # haul road: slight crown, wheel ruts, windrow berms on both sides
    v = road_v(x, y); av = np.abs(v)
    road = smoothstep(7.5, 5.5, av) * smoothstep(-700.0, -660.0, x) * smoothstep(720.0, 680.0, x)
    ruts = sum(np.exp(-((v - c) / 0.45) ** 2) for c in (-3.6, -1.7, 1.7, 3.6))
    z = z + road * (0.05 - 0.004 * av * av / 4.0 - 0.07 * ruts)
    berm = np.exp(-((av - 8.6) / 1.1) ** 2) * (0.75 + 0.35 * fbm(x / 20.0, y, 2, 8))
    z = z + berm * smoothstep(-640.0, -600.0, x) * smoothstep(680.0, 640.0, x)
    # spoil heaps: lumpy tipped mounds
    z = np.array(np.broadcast_to(z, np.broadcast(x, y).shape), float)
    z -= 0.62 * smoothstep(0.6, -0.6, sd_box(x, y, (GX[0] - 8.0, -1.2, POUR_X, 85.2)))
    xb = np.broadcast_to(x, z.shape); yb = np.broadcast_to(y, z.shape)
    for k, (hx, hy, r, hh) in enumerate(HEAPS):
        m = (np.abs(xb - hx) < r * 1.5) & (np.abs(yb - hy) < r * 1.3)
        if not m.any():
            continue
        xm = xb[m]; ym = yb[m]
        d = np.hypot(xm - hx, (ym - hy) * 1.25)
        d = d * (1.0 + 0.28 * (fbm(xm / 6.0 + k * 7, ym / 6.0, 3, 20 + k) - 0.5))
        z[m] += hh * np.clip(1.0 - (d / r) ** 2, 0, 1) ** 0.75 * (0.9 + 0.2 * fbm(xm / 2.5, ym / 2.5, 2, 40 + k))
    # service trench with a spoil windrow beside it
    tx0, ty0, tx1, ty1 = TRENCH
    m = (xb > tx0 - 8) & (xb < tx1 + 8) & (yb > ty0 - 10) & (yb < ty1 + 4)
    if m.any():
        xm = xb[m]; ym = yb[m]
        inside = smoothstep(0.4, -0.4, sd_box(xm, ym, TRENCH))
        sp = np.exp(-((ym - (ty0 - 3.2)) / 1.3) ** 2) * smoothstep(tx0 - 2, tx0 + 3, xm) * smoothstep(tx1 + 2, tx1 - 3, xm)
        z[m] += -1.8 * inside + 1.3 * sp * (0.8 + 0.4 * fbm(xm / 3.0, ym, 2, 50))
    return z


def esc_h(x, y):
    """Distant limestone escarpment (Tuwaiq-like): talus apron, caprock cliff, re-entrant wadis with fans."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    base = 4.0 * (fbm(x / 700.0, y / 700.0, 4, 1) - 0.5) + 1.0
    xc0 = 3700.0 + 380.0 * (fbm(y / 1800.0, 3.1, 3, 60) - 0.5)
    xc = xc0.copy()
    wadis = [(-650.0, 380.0, 85.0), (180.0, 620.0, 120.0), (760.0, 300.0, 70.0), (1300.0, 760.0, 150.0),
             (2000.0, 420.0, 95.0), (2650.0, 560.0, 110.0), (3300.0, 350.0, 80.0)]
    fans = np.zeros_like(x)
    for k, (yk, A, wk) in enumerate(wadis):
        # V-shaped re-entrant: narrow at the head, wider at the mouth, meandering
        u = np.clip((xc0 - (xc0 - 0)) , 0, 1)
        yy = y - yk - 40.0 * (fbm(x / 400.0, k * 3.7, 2, 70 + k) - 0.5)
        xc = xc + A * np.exp(-np.abs(yy / wk) ** 1.4)
        # side gullies
        xc = xc + 0.35 * A * np.exp(-np.abs((y - yk - 1.8 * wk) / (0.4 * wk)) ** 1.6)
        mx = 3700.0 + 380.0 * (fbm(yk / 1800.0, 3.1, 3, 60) - 0.5)
        r = np.hypot((x - mx + 40.0) / 1.0, (y - yk) / 1.25)
        fans = np.maximum(fans, (18.0 + 0.03 * A) * np.clip(1.0 - r / (300.0 + 0.4 * A), 0, 1) ** 1.6)
    d = x - xc + 35.0 * (fbm(x / 220.0, y / 220.0, 3, 80) - 0.5)
    H = 230.0 + 40.0 * (fbm(x / 2500.0, y / 2500.0, 3, 81) - 0.5)
    talus_w = 230.0 + 90.0 * fbm(y / 500.0, 9.1, 2, 82)
    t = np.clip((d + talus_w) / talus_w, 0, 1)
    gul = 1.0 - 0.22 * ridged(y / 55.0, x / 300.0, 2, 83)       # gullies running down the talus
    zt = 0.55 * H * t ** 1.9 * gul
    zc = 0.55 * H + 0.45 * H * smoothstep(0.0, 26.0, d)          # caprock cliff
    zc = zc - 9.0 * smoothstep(0.0, 26.0, d) * np.clip(0.5 - np.abs(np.sin(d / 9.0)), 0, 1)  # bench ledges
    plateau = H + 8.0 * (fbm(x / 400.0, y / 400.0, 3, 84) - 0.5)
    z = np.where(d < 0, zt, np.minimum(zc, plateau + 0.0))
    z = np.where(d > 26.0, plateau, z)
    z = np.maximum(z + base, base + fans)
    return z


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
    me.polygons.foreach_set('use_smooth', np.broadcast_to(np.asarray(smooth, dtype=bool), (len(me.polygons),)).copy())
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
        self.v = []; self.f = []; self.mi = []; self.sm = []; self.n = 0

    def _add(self, verts, faces, mi, sm=False):
        verts = np.asarray(verts, float)
        self.v.append(verts)
        self.sm += [False] * (len(self.f) - len(self.sm))
        for j, f in enumerate(faces):
            self.f.append([i + self.n for i in f])
            self.mi.append(mi[j] if isinstance(mi, (list, tuple)) else mi)
            self.sm.append(sm[j] if isinstance(sm, (list, tuple)) else sm)
        self.n += len(verts)

    def quad(self, pts, mi=0):
        self._add(pts, [(0, 1, 2, 3)], mi)

    def prism(self, prof, y0, y1, mi=0):
        """Side profile [(x, z), ...] (a simple polygon, may be concave) extruded across Y from y0 to y1."""
        P = np.asarray(prof, float); n = len(P)
        a = np.stack([P[:, 0], np.full(n, y0), P[:, 1]], 1)
        b = np.stack([P[:, 0], np.full(n, y1), P[:, 1]], 1)
        faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        self._add(np.vstack([a, b]), faces, mi)

    def lathe(self, c, prof, n=16, mi=0, axis='y', cap0=False, cap1=False, sm=True, phase=0.0):
        """Surface of revolution: prof [(radius, offset along axis), ...] around an axis through c.
        mi may be a list with one entry per profile segment."""
        ang = np.linspace(0, TAU, n, endpoint=False) + phase
        ca, sa = np.cos(ang), np.sin(ang)
        rings = []
        for r, a in prof:
            if axis == 'y':
                rings.append(np.stack([c[0] + r * ca, np.full(n, c[1] + a), c[2] + r * sa], 1))
            elif axis == 'x':
                rings.append(np.stack([np.full(n, c[0] + a), c[1] + r * ca, c[2] + r * sa], 1))
            else:
                rings.append(np.stack([c[0] + r * ca, c[1] + r * sa, np.full(n, c[2] + a)], 1))
        m = len(prof)
        mis = list(mi) if isinstance(mi, (list, tuple)) else [mi] * (m - 1)
        F, MI, SM = [], [], []
        for i in range(m - 1):
            for j in range(n):
                F.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
                MI.append(mis[i]); SM.append(sm)
        if cap0:
            F.append(tuple(range(n - 1, -1, -1))); MI.append(mis[0]); SM.append(False)
        if cap1:
            F.append(tuple(range((m - 1) * n, m * n))); MI.append(mis[-1]); SM.append(False)
        self._add(np.vstack(rings), F, MI, SM)

    def merge(self, o, off=(0.0, 0.0, 0.0), rz=0.0):
        """Append another MB, rotated about Z by rz and moved by off."""
        if not o.v:
            return
        V = np.vstack(o.v)
        cz, sz = math.cos(rz), math.sin(rz)
        V = V @ np.array([[cz, sz, 0], [-sz, cz, 0], [0, 0, 1]]) + np.asarray(off, float)
        sm = o.sm + [False] * (len(o.f) - len(o.sm))
        self.sm += [False] * (len(self.f) - len(self.sm))
        self.v.append(V)
        for f, m_, s_ in zip(o.f, o.mi, sm):
            self.f.append([i + self.n for i in f]); self.mi.append(m_); self.sm.append(s_)
        self.n += len(V)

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

    def ibeam(self, a, b, depth, width, tf=0.03, tw=0.02, mi=0):
        """Rolled I/H section from a to b."""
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

    def blob(self, c, r, n=8, mi=0, seed=0, squash=0.7):
        """Low-poly lumpy ellipsoid (shrubs, stones, hard hats)."""
        rng = np.random.default_rng(seed)
        th = np.linspace(0, math.pi, n // 2 + 1)[1:-1]
        ph = np.linspace(0, TAU, n, endpoint=False)
        V = [(0, 0, -1)]
        for t in th:
            for p in ph:
                V.append((math.sin(t) * math.cos(p), math.sin(t) * math.sin(p), -math.cos(t)))
        V.append((0, 0, 1))
        V = np.array(V) * (1 + 0.18 * (rng.random((len(V), 1)) - 0.5))
        V = V * np.array([r, r, r * squash]) + np.asarray(c)
        F = []
        nr = len(th)
        for j in range(n):
            F.append((0, 1 + (j + 1) % n, 1 + j))
        for i in range(nr - 1):
            for j in range(n):
                a = 1 + i * n + j; b = 1 + i * n + (j + 1) % n
                F.append((a, b, b + n, a + n))
        top = len(V) - 1
        for j in range(n):
            F.append((1 + (nr - 1) * n + j, 1 + (nr - 1) * n + (j + 1) % n, top))
        self._add(V, F, mi)

    def build(self, name, mats, smooth=False, do_link=True):
        if not self.v:
            return None
        sm = self.sm + [False] * (len(self.f) - len(self.sm))
        if any(sm) and not smooth:
            smooth = np.array(sm, dtype=bool)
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


def bake(ob, fn):
    """Keyframe ob at the frames around those being rendered. fn(f) -> dict(location=, rotation_euler=, scale=)."""
    fr = sorted({g for f in KEYF for g in (f - 1, f, f + 1)})
    for f in fr:
        vals = fn(float(f))
        for path, v in vals.items():
            setattr(ob, path, v)
            ob.keyframe_insert(path, frame=f)


def bake_mesh(mb, name, mats, bevel=0.0, angle=35.0, seg=1):
    """Build an MB into a reusable mesh datablock (for linked duplicates): consistent normals, and an optional
    angle-limited bevel applied into the data so the instances stay plain shared meshes (Cycles instancing)."""
    import bmesh
    ob = mb.build(name + '_tmp', mats, do_link=True)
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    if bevel:
        m = add_bevel(ob, bevel, seg, angle)
        m.harden_normals = False
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        old = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(old)
    else:
        me = ob.data
        bpy.data.objects.remove(ob)
    me.name = name
    for i, mt in enumerate(mats):          # new_from_object keeps the slots; make sure they are the right ones
        if i < len(me.materials):
            me.materials[i] = mt
        else:
            me.materials.append(mt)
    return me


def place(me, name, loc, rz=0.0, color=(0.8, 0.8, 0.8, 1.0), parent=None):
    """Linked duplicate of a vehicle/plant mesh; its paint comes from the object colour (Object Info)."""
    ob = bpy.data.objects.new(name, me)
    ob.location = loc; ob.rotation_euler = (0, 0, rz)
    ob.color = color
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

    def mapping(self, vec, scale=(1, 1, 1), rot=(0, 0, 0)):
        mp = self.n('ShaderNodeMapping', _vector_type='POINT'); self.l(vec, mp.inputs['Vector'])
        mp.inputs['Scale'].default_value = scale; mp.inputs['Rotation'].default_value = rot
        return mp.outputs[0]

    def attr(self, name):
        return self.n('ShaderNodeAttribute', _attribute_type='GEOMETRY', _attribute_name=name).outputs['Fac']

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
        """Aerial perspective for camera rays: blend toward in-scattered dust-haze radiance, warm toward the sun
        and violet-grey away from it. Cheap stand-in for a volume over the whole plain."""
        cam = self.n('ShaderNodeCameraData')
        d = cam.outputs['View Distance']
        f = self.math('SUBTRACT', 1.0, self.math('EXPONENT', self.math('DIVIDE', d, -FOG_DIST)))
        lp = self.n('ShaderNodeLightPath')
        f = self.math('MULTIPLY', f, lp.outputs['Is Camera Ray'])
        geo = self.n('ShaderNodeNewGeometry')
        dp = self.n('ShaderNodeVectorMath', _operation='DOT_PRODUCT')
        self.l(geo.outputs['Incoming'], dp.inputs[0])
        dp.inputs[1].default_value = (-SUN_DIR.x, -SUN_DIR.y, -SUN_DIR.z)
        tow = self.math('POWER', self.smooth(-0.5, 1.0, dp.outputs['Value']), 1.6)
        col = self.mix(tow, FOG_COOL, FOG_WARM)
        em = self.n('ShaderNodeEmission'); self.l(col, em.inputs['Color'])
        self.l(self.math('ADD', FOG_I0, self.math('MULTIPLY', tow, FOG_I1)), em.inputs['Strength'])
        ms = self.n('ShaderNodeMixShader')
        self.l(f, ms.inputs[0]); self.l(sh, ms.inputs[1]); self.l(em.outputs[0], ms.inputs[2])
        return ms.outputs[0]


def dust_over(t, base, amount=0.55, col=lin(190, 160, 128)):
    """Desert dust settling on up-facing surfaces and low on the object."""
    geo = t.n('ShaderNodeNewGeometry')
    _, _, nz = t.xyz(geo.outputs['Normal'])
    p = t.pos()
    nn = t.noise(p, 0.9, 4, 0.6)
    up = t.math('MULTIPLY', t.smooth(0.3, 0.95, nz), t.math('ADD', 0.2, nn))
    return t.mix(t.math('MULTIPLY', up, amount, True), base, col)


PEB_MEAN = 0.3                       # mean pebble coverage / tone the near shader fades to with distance
PEBC_MEAN = lin(138, 118, 98)
FAR_R = 470.0                        # ground faces further than this from the camera get the cheap shader


def mat_ground(far=False):
    """Najd ground: gravel plain (desert pavement with wind streaks and sand drifts), a compacted grey-beige site
    pad with grader lines and tyre tracks, a haul road with wheel ruts and water-bowser damp patches.
    far=True: the cheap version for distant faces (no voronoi pebbles, 2 track layers, no bump); the near version
    fades its pebbles, extra tracks and bump to exactly that by 450 m, so there is no seam."""
    t = NT('ground_far' if far else 'ground')
    p = t.pos()
    px, py, pz = t.xyz(p)
    n1 = t.noise(p, 0.004, 3, 0.6, '2D')
    n2 = t.noise(p, 0.03, 3, 0.55, '2D')
    n3 = t.noise(p, 0.35, 3, 0.5, '2D')
    if far:
        fade = 1.0
        peb = PEB_MEAN; pebc = PEBC_MEAN
    else:
        cam = t.n('ShaderNodeCameraData')
        fade = t.smooth(300.0, 450.0, cam.outputs['View Distance'])
        # pebbles: voronoi cells with random tone (dark varnished flint, pale limestone, rusty ironstone)
        vor = t.n('ShaderNodeTexVoronoi', Scale=2.6, _feature='F1', _voronoi_dimensions='2D'); t.l(p, vor.inputs['Vector'])
        pcs = t.xyz(vor.outputs['Color'])
        peb = t.smooth(0.42, 0.2, vor.outputs['Distance'])
        pebc = t.mix(pcs[0], lin(84, 64, 50), lin(196, 184, 160))
        pebc = t.mix(t.smooth(0.8, 0.9, pcs[1]), pebc, lin(140, 78, 50))
        peb = t.math('ADD', t.math('MULTIPLY', peb, t.math('SUBTRACT', 1.0, fade)), t.math('MULTIPLY', fade, PEB_MEAN))
        pebc = t.mix(fade, pebc, PEBC_MEAN)
    # natural plain
    plain = t.mix(n1, lin(128, 96, 70), lin(166, 124, 86))
    streak = t.noise(t.mapping(p, (0.05, 1.0, 1.0)), 0.02, 3, 0.6, '2D')                    # wind streaks along X
    plain = t.mix(t.math('MULTIPLY', t.smooth(0.5, 0.75, streak), 0.6), plain, lin(196, 160, 116))
    drift = t.smooth(0.55, 0.72, t.noise(p, 0.006, 3, 0.6, '2D'))                             # orange sand drifts
    plain = t.mix(t.math('MULTIPLY', drift, 0.85), plain, lin(204, 140, 84))
    plain = t.mix(t.math('MULTIPLY', peb, t.math('MULTIPLY', t.math('SUBTRACT', 1.0, drift), 0.55)), plain, pebc)
    # dunes (steeper or higher): cleaner orange sand
    dune = t.math('MULTIPLY', t.smooth(4.0, 8.0, pz), 0.8)
    plain = t.mix(dune, plain, t.mix(n2, lin(206, 142, 86), lin(222, 164, 106)))
    # site pad: compacted marl, greyer and paler, with grader lines, tyre tracks and darker damp patches
    padv = t.attr('pad')
    padc = t.mix(t.smooth(0.3, 0.7, n1), lin(168, 146, 118), lin(140, 116, 90))
    padc = t.mix(t.math('MULTIPLY', t.smooth(0.45, 0.65, n2), 0.6), padc, lin(186, 166, 136))
    padc = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n3, 0.45), 1.4, True), padc, lin(124, 104, 82))
    grader = t.math('POWER', t.math('ABSOLUTE', t.math('SINE', t.math('ADD', t.math('MULTIPLY', py, 1.1),
                                                                        t.math('MULTIPLY', n2, 6.0)))), 6.0)
    padc = t.mix(t.math('MULTIPLY', grader, 0.22), padc, lin(196, 178, 150))
    trk = None
    for k, (rot, sc) in enumerate(((0.0, 0.010), (90.0, 0.012), (33.0, 0.008), (-58.0, 0.009))):
        if far and k >= 2:
            break
        tn = t.noise(t.mapping(p, (sc, 1.0, 1.0), (0, 0, math.radians(rot))), 0.32, 1, 0.5, '2D')
        tm_ = t.math('MULTIPLY', t.smooth(0.58, 0.64, tn), t.smooth(0.74, 0.66, tn))
        if k >= 2:
            tm_ = t.math('MULTIPLY', tm_, t.math('SUBTRACT', 1.0, fade))
        trk = tm_ if trk is None else t.math('MAXIMUM', trk, tm_)
    padc = t.mix(t.math('MULTIPLY', trk, 0.8), padc, lin(96, 80, 64))
    padc = t.mix(t.math('MULTIPLY', peb, 0.25), padc, pebc)
    col = t.mix(t.smooth(0.3, 0.9, padv), plain, padc)
    # haul road: ruts + damp patches from the water bowser
    rd = t.attr('road')
    rut = t.attr('rut')
    roadc = t.mix(t.math('MULTIPLY', rut, 0.85), col, lin(92, 74, 58))
    wet = t.math('MULTIPLY', t.smooth(0.48, 0.6, t.noise(t.mapping(p, (0.2, 1.0, 1.0)), 0.03, 3, 0.6, '2D')), rd)
    roadc = t.mix(t.math('MULTIPLY', wet, 0.85), roadc, lin(66, 52, 42))
    col = t.mix(rd, col, roadc)
    # spoil / fresh fill: slightly redder and looser
    sp = t.attr('spoil')
    col = t.mix(t.math('MULTIPLY', sp, 0.8), col, t.mix(n3, lin(196, 140, 96), lin(170, 120, 82)))
    rough = t.math('SUBTRACT', t.math('ADD', 0.9, t.math('MULTIPLY', n3, 0.08)), t.math('MULTIPLY', wet, 0.35))
    if far:
        b = t.bsdf(col, rough, spec=0.35)
    else:
        # bump evaluates its height input three times: one noise + the pebbles + the rut attribute; fades by 450 m
        h = t.math('ADD', t.math('MULTIPLY', n3, 0.6), t.math('MULTIPLY', peb, 0.5))
        h = t.math('SUBTRACT', h, t.math('MULTIPLY', rut, 0.5))
        bn = t.n('ShaderNodeBump', Distance=0.08)
        t.l(h, bn.inputs['Height'])
        t.l(t.math('MULTIPLY', t.math('SUBTRACT', 1.0, fade), 0.35), bn.inputs['Strength'])
        b = t.bsdf(col, rough, spec=0.35, Normal=bn.outputs['Normal'])
    b.inputs['Sheen Weight'].default_value = 0.1
    b.inputs['Sheen Tint'].default_value = lin(255, 220, 186)
    return t.done(b)


def mat_rock():
    t = NT('escarpment')
    p = t.pos()
    _, _, pz = t.xyz(p)
    geo = t.n('ShaderNodeNewGeometry')
    _, _, nz = t.xyz(geo.outputs['Normal'])
    slope = t.math('SUBTRACT', 1.0, nz)
    n1 = t.noise(p, 0.004, 3, 0.6); n2 = t.noise(p, 0.03, 3, 0.55)
    wave = t.n('ShaderNodeTexWave', _wave_type='BANDS', _bands_direction='Z', Scale=0.06, Distortion=3.0,
               **{'Detail': 1.0, 'Detail Scale': 1.0})
    t.l(t.mapping(p, (0.06, 0.06, 1.0)), wave.inputs['Vector'])
    rock = t.mix(t.math('MULTIPLY', wave.outputs['Fac'], 0.35), lin(204, 186, 152), lin(156, 128, 98))
    rock = t.mix(t.math('MULTIPLY', t.smooth(0.5, 0.72, t.noise(t.mapping(p, (1, 1, 0.08)), 0.1, 2, 0.5)), 0.7),
                 rock, lin(104, 80, 62))                                     # varnish streaks
    talus = t.mix(n2, lin(170, 136, 102), lin(140, 110, 84))
    plain = t.mix(n1, lin(160, 126, 92), lin(190, 150, 104))
    col = t.mix(t.smooth(0.25, 0.55, slope), plain, talus)
    col = t.mix(t.math('MULTIPLY', t.smooth(0.55, 0.8, slope), t.smooth(60.0, 130.0, pz)), col, rock)
    col = t.mix(t.math('MULTIPLY', t.smooth(200.0, 240.0, pz), t.smooth(0.3, 0.1, slope)), col,
                t.mix(n2, lin(150, 120, 92), lin(122, 96, 76)))
    return t.done(t.bsdf(col, 0.92, spec=0.3))


def mat_simple(name, col, rough=0.6, metal=0.0, noise_amt=0.12, nscale=0.4, bump=0.0, spec=0.5, dust=0.0):
    t = NT(name)
    p = t.pos()
    nz = t.noise(p, nscale, 4, 0.6)
    c = t.mix(t.math('MULTIPLY', nz, noise_amt * 4, True), col, tuple(x * 0.78 for x in col[:3]) + (1,))
    if dust:
        c = dust_over(t, c, dust)
    r = t.math('ADD', rough - 0.08, t.math('MULTIPLY', nz, 0.16))
    kw = {}
    if bump:
        kw['Normal'] = t.bump(t.noise(p, nscale * 6, 3, 0.5), bump, 0.2)
    return t.done(t.bsdf(c, r, metal, spec, **kw))


def mat_steel():
    """Structural steel in grey shop primer: mill-scale mottling, rust bloom, dust on top flanges."""
    t = NT('steel_primer')
    p = t.pos()
    nz = t.noise(p, 0.6, 5, 0.6)
    nf = t.noise(p, 6.0, 3, 0.5)
    c = t.mix(nz, lin(112, 114, 118), lin(84, 86, 90))
    c = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', t.noise(p, 0.25, 4, 0.7), 0.6), 2.0, True), c, lin(118, 80, 58))
    c = dust_over(t, c, 0.5)
    r = t.math('ADD', 0.42, t.math('MULTIPLY', nf, 0.2))
    return t.done(t.bsdf(c, r, 0.3, 0.5))


def mat_concrete(name='concrete', fresh=True):
    t = NT(name)
    p = t.pos()
    n1 = t.noise(p, 0.05, 4, 0.6); n2 = t.noise(p, 1.5, 3, 0.6)
    c = t.mix(n1, lin(176, 172, 164), lin(146, 142, 134))
    c = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', n2, 0.55), 1.4, True), c, lin(126, 120, 112))
    if fresh:
        # pour bays: curing patches still darker, saw-cut joints every 6 m
        px, py, _ = t.xyz(p)
        bay = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='2D')
        cc = t.n('ShaderNodeCombineXYZ')
        t.l(t.math('FLOOR', t.math('DIVIDE', px, 24.0)), cc.inputs[0])
        t.l(t.math('FLOOR', t.math('DIVIDE', py, 28.0)), cc.inputs[1])
        t.l(cc.outputs[0], bay.inputs['Vector'])
        c = t.mix(t.math('MULTIPLY', bay.outputs['Value'], 0.5), c, lin(118, 116, 112))
        wetp = t.smooth(0.55, 0.65, t.noise(p, 0.08, 3, 0.6))
        c = t.mix(t.math('MULTIPLY', wetp, 0.45), c, lin(92, 92, 92))
        j = t.math('MAXIMUM', t.smooth(0.06, 0.0, t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('DIVIDE', px, 6.0)), 0.5))),
                   t.smooth(0.06, 0.0, t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('DIVIDE', py, 7.0)), 0.5))))
        c = t.mix(t.math('MULTIPLY', j, 0.0), c, lin(80, 78, 76))
    c = dust_over(t, c, 0.35)
    return t.done(t.bsdf(c, 0.82, 0.0, 0.4, Normal=t.bump(n2, 0.08, 0.05)))


def mat_paint(name, col, dust=0.45, rough=0.35, coat=0.3, corr=0.0):
    t = NT(name)
    p = t.pos()
    nz = t.noise(p, 2.0, 3, 0.5)
    c = t.mix(t.math('MULTIPLY', nz, 0.2), col, tuple(x * 0.85 for x in col[:3]) + (1,))
    if dust:
        c = dust_over(t, c, dust)
    kw = {}
    if corr:
        px, py, _ = t.xyz(p)
        k = TAU / corr
        h = t.math('ADD', t.math('SINE', t.math('MULTIPLY', px, k)), t.math('SINE', t.math('MULTIPLY', py, k)))
        kw['Normal'] = t.bump(h, 0.4, 0.02)
    b = t.bsdf(c, rough, 0.0, 0.5, **kw)
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = 0.2
    return t.done(b)


def mat_vpaint(name, ramp=None, low=(1.1, 0.15), dust=0.5, rough=0.32, coat=0.35, wear=0.0, corr=0.0,
               dirt=lin(146, 120, 94)):
    """Vehicle / plant paint whose colour comes from the object (Object Info Color, or a palette picked by the
    object colour's alpha), so one shared mesh can carry many liveries. Road grime builds up low on the body
    (object-space height, streaky), dust settles on the up-facing panels, and optional wear shows bare/rusty steel.
    corr > 0 adds corrugated-sheet bump (period corr metres, object space)."""
    t = NT(name)
    oi = t.n('ShaderNodeObjectInfo')
    if ramp:
        cr = t.n('ShaderNodeValToRGB')
        cr.color_ramp.interpolation = 'CONSTANT'
        els = cr.color_ramp.elements
        els[0].position = 0.0
        els[1].position = 1.0 / len(ramp)
        for i in range(2, len(ramp)):
            els.new(i / len(ramp))
        for e, c in zip(sorted(els, key=lambda e: e.position), ramp):
            e.color = c
        t.l(oi.outputs['Alpha'], cr.inputs['Fac'])
        base = cr.outputs['Color']
    else:
        base = oi.outputs['Color']
    p = t.pos()
    nz = t.noise(p, 2.0, 3, 0.5)
    c = t.mix(t.math('MULTIPLY', nz, 0.22), base, (0.8, 0.8, 0.8, 1), 'MULTIPLY')
    tc = t.n('ShaderNodeTexCoord')
    ox, oy, oz = t.xyz(tc.outputs['Object'])
    gn = t.noise(t.mapping(tc.outputs['Object'], (1.0, 1.0, 0.3)), 1.4, 4, 0.6)
    low_ = t.math('MULTIPLY', t.smooth(low[0], low[1], oz), t.math('ADD', 0.3, gn))
    low_ = t.math('MULTIPLY', low_, t.math('ADD', 0.55, t.math('MULTIPLY', oi.outputs['Random'], 0.7)), True)
    c = t.mix(low_, c, dirt)
    if wear:
        sc = t.math('MULTIPLY', t.smooth(0.6, 0.68, t.noise(p, 2.5, 5, 0.7)), wear)
        c = t.mix(sc, c, lin(92, 72, 56))
    c = dust_over(t, c, dust)
    r = t.math('ADD', rough, t.math('MULTIPLY', low_, 0.45))
    kw = {}
    if corr:
        k = TAU / corr
        h = t.math('ADD', t.math('SINE', t.math('MULTIPLY', ox, k)), t.math('SINE', t.math('MULTIPLY', oy, k)))
        kw['Normal'] = t.bump(h, 0.35, 0.02)
    b = t.bsdf(c, r, 0.0, 0.5, **kw)
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = 0.25
    return t.done(b)


def mat_wrap(name):
    """Pallet shrink-wrap: glossy film over the load, tinted by the object colour, wrinkled."""
    t = NT(name)
    oi = t.n('ShaderNodeObjectInfo')
    p = t.pos()
    w = t.noise(t.mapping(p, (1.0, 1.0, 3.0)), 4.0, 4, 0.65)
    c = t.mix(t.math('MULTIPLY', w, 0.35), oi.outputs['Color'], (0.7, 0.7, 0.7, 1), 'MULTIPLY')
    c = dust_over(t, c, 0.35)
    b = t.bsdf(c, 0.22, 0.0, 0.6, Normal=t.bump(w, 0.35, 0.03))
    b.inputs['Coat Weight'].default_value = 0.6
    return t.done(b)


def mat_emit(name, col, strength, base=(0.05, 0.05, 0.05, 1)):
    t = NT(name)
    b = t.bsdf(base, 0.3)
    b.inputs['Emission Color'].default_value = col
    b.inputs['Emission Strength'].default_value = strength
    m = t.done(b, fog=False)
    m.cycles.emission_sampling = 'NONE'      # glows to the camera but stays out of the light tree
    return m


def mat_rebar():
    t = NT('rebar')
    p = t.pos()
    n = t.noise(p, 3.0, 3, 0.6)
    c = t.mix(n, lin(104, 58, 38), lin(70, 44, 32))
    return t.done(t.bsdf(c, 0.75, 0.4, 0.4))


def mat_deck():
    t = NT('deck')
    p = t.pos()
    px, py, pz = t.xyz(p)
    rib = t.math('POWER', t.math('ABSOLUTE', t.math('SINE', t.math('MULTIPLY', py, TAU / 0.3))), 6.0)
    n1 = t.noise(p, 0.08, 4, 0.6)
    c = t.mix(n1, lin(132, 134, 138), lin(104, 106, 110))
    c = dust_over(t, c, 0.5)
    return t.done(t.bsdf(c, 0.36, 0.85, 0.5, Normal=t.bump(rib, 0.4, 0.03)))


def mat_cladding():
    t = NT('cladding')
    p = t.pos()
    px, py, pz = t.xyz(p)
    rib = t.math('POWER', t.math('ABSOLUTE', t.math('SINE', t.math('MULTIPLY', px, TAU / 0.333))), 8.0)
    cell = t.n('ShaderNodeCombineXYZ')
    t.l(t.math('FLOOR', t.math('DIVIDE', px, 1.0)), cell.inputs[0])
    wn = t.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D'); t.l(cell.outputs[0], wn.inputs['Vector'])
    base = t.mix(t.math('MULTIPLY', wn.outputs['Value'], 0.5), lin(212, 210, 204), lin(188, 188, 184))
    dust = t.math('SUBTRACT', 1.0, t.math('DIVIDE', pz, 3.0), True)
    base = t.mix(t.math('MULTIPLY', dust, 0.7), base, lin(190, 160, 124))
    return t.done(t.bsdf(base, 0.4, 0.15, 0.5, Normal=t.bump(rib, 0.5, 0.03)))


def mat_formwork():
    """Yellow steel-framed formwork panels with grey-brown film-faced plywood, worn and concrete-splashed."""
    t = NT('formwork')
    p = t.pos()
    n = t.noise(p, 1.2, 4, 0.6)
    c = t.mix(n, lin(222, 170, 30), lin(190, 140, 28))
    splash = t.smooth(0.58, 0.7, t.noise(p, 2.5, 3, 0.6))
    c = t.mix(t.math('MULTIPLY', splash, 0.7), c, lin(150, 146, 138))
    return t.done(t.bsdf(c, 0.55, 0.0, 0.5))


def mat_dust_plume():
    """Dust raised by a truck, as a soft translucent shell. Opacity: plume shape along the truck's local axis x
    facing ratio x world-anchored lumps, so the dust hangs where it was raised while the truck drives on."""
    t = NT('dust_plume')
    tc = t.n('ShaderNodeTexCoord')
    lx, ly, lz = t.xyz(tc.outputs['Object'])
    u = t.math('SUBTRACT', 0.0, lx)
    ub = t.math('MAXIMUM', t.math('SUBTRACT', u, 3.0), 0.0)
    fu = t.math('MULTIPLY', t.math('EXPONENT', t.math('DIVIDE', ub, -26.0)), t.smooth(3.0, 9.0, u))
    geo = t.n('ShaderNodeNewGeometry')
    dp = t.n('ShaderNodeVectorMath', _operation='DOT_PRODUCT')
    t.l(geo.outputs['Incoming'], dp.inputs[0]); t.l(geo.outputs['Normal'], dp.inputs[1])
    # soft silhouette, but the plume is mostly seen end-on down the road: keep grazing faces fairly dense
    fac = t.math('POWER', t.math('ABSOLUTE', dp.outputs['Value']), 0.45)
    wp = t.pos()
    n1 = t.noise(wp, 0.09, 5, 0.6)
    n2 = t.noise(wp, 0.45, 3, 0.55)
    det = t.math('MULTIPLY', t.smooth(0.28, 0.72, n1), t.math('ADD', 0.55, t.math('MULTIPLY', n2, 0.7)))
    alpha = t.math('MINIMUM', t.math('MULTIPLY', t.math('MULTIPLY', t.math('MULTIPLY', fu, fac), det), 2.6), 0.85)
    col = t.mix(n2, lin(222, 182, 138), lin(240, 210, 172))
    dif = t.n('ShaderNodeBsdfDiffuse'); t.l(col, dif.inputs['Color'])
    trl = t.n('ShaderNodeBsdfTranslucent'); t.l(col, trl.inputs['Color'])
    m1 = t.n('ShaderNodeMixShader'); m1.inputs[0].default_value = 0.55
    t.l(dif.outputs[0], m1.inputs[1]); t.l(trl.outputs[0], m1.inputs[2])
    tr = t.n('ShaderNodeBsdfTransparent')
    m2 = t.n('ShaderNodeMixShader')
    t.l(alpha, m2.inputs[0]); t.l(tr.outputs[0], m2.inputs[1]); t.l(m1.outputs[0], m2.inputs[2])
    return t.done(m2, fog=False)


def mat_dust_bank():
    """Large low drifting dust banks over the site (same trick, object-space ellipsoid falloff)."""
    t = NT('dust_bank')
    tc = t.n('ShaderNodeTexCoord')
    lo = tc.outputs['Object']
    ln = t.n('ShaderNodeVectorMath', _operation='LENGTH'); t.l(lo, ln.inputs[0])
    core = t.smooth(1.0, 0.2, ln.outputs['Value'])
    _, _, lz = t.xyz(lo)
    low = t.smooth(0.9, -0.3, lz)
    geo = t.n('ShaderNodeNewGeometry')
    dp = t.n('ShaderNodeVectorMath', _operation='DOT_PRODUCT')
    t.l(geo.outputs['Incoming'], dp.inputs[0]); t.l(geo.outputs['Normal'], dp.inputs[1])
    fac = t.math('POWER', t.math('ABSOLUTE', dp.outputs['Value']), 0.6)
    wp = t.pos()
    n1 = t.noise(wp, 0.025, 4, 0.6)
    det = t.smooth(0.3, 0.75, n1)
    a = t.math('MULTIPLY', t.math('MULTIPLY', t.math('MULTIPLY', core, low), t.math('MULTIPLY', fac, det)), 0.45)
    col = lin(214, 184, 150)
    dif = t.n('ShaderNodeBsdfTranslucent'); dif.inputs['Color'].default_value = col
    dif2 = t.n('ShaderNodeBsdfDiffuse'); dif2.inputs['Color'].default_value = col
    m1 = t.n('ShaderNodeMixShader'); m1.inputs[0].default_value = 0.6
    t.l(dif2.outputs[0], m1.inputs[1]); t.l(dif.outputs[0], m1.inputs[2])
    tr = t.n('ShaderNodeBsdfTransparent')
    m2 = t.n('ShaderNodeMixShader')
    t.l(a, m2.inputs[0]); t.l(tr.outputs[0], m2.inputs[1]); t.l(m1.outputs[0], m2.inputs[2])
    return t.done(m2, fog=False)


def materials():
    M = {}
    M['ground'] = mat_ground()
    M['ground_far'] = mat_ground(far=True)
    M['rock'] = mat_rock()
    M['steel'] = mat_steel()
    M['concrete'] = mat_concrete()
    M['blinding'] = mat_concrete('blinding', fresh=False)
    M['rebar'] = mat_rebar()
    M['deck'] = mat_deck()
    M['clad'] = mat_cladding()
    M['form'] = mat_formwork()
    M['ply'] = mat_simple('plywood', lin(120, 84, 58), 0.6, nscale=0.8, dust=0.3)
    M['galv'] = mat_simple('galv', lin(150, 152, 154), 0.35, 1.0, noise_amt=0.15, nscale=1.5, dust=0.35)
    M['dark'] = mat_simple('dark', lin(28, 29, 31), 0.6, noise_amt=0.05)
    M['crane'] = mat_paint('crane_white', lin(226, 224, 216), dust=0.35, rough=0.4)
    M['crane_grey'] = mat_paint('crane_grey', lin(92, 94, 98), dust=0.3)
    M['crane_yel'] = mat_paint('crane_yellow', lin(226, 176, 40), dust=0.35, rough=0.4)
    M['timber'] = mat_simple('timber', lin(140, 104, 70), 0.85, nscale=0.8)
    M['truck_cab'] = mat_paint('truck_cab', lin(222, 222, 218), dust=0.6)
    M['tipper'] = mat_simple('tipper', lin(122, 112, 100), 0.6, 0.5, noise_amt=0.2, nscale=0.7, dust=0.6)
    M['load'] = mat_simple('load', lin(190, 140, 96), 0.95, noise_amt=0.15, nscale=1.0, bump=0.4)
    M['tyre'] = mat_simple('tyre', lin(30, 28, 26), 0.85, noise_amt=0.02, dust=0.5)
    t = NT('glass_dark'); M['glass'] = t.done(t.bsdf((0.012, 0.014, 0.018, 1), 0.08, 0.0, 0.8))
    M['cabin'] = mat_paint('cabin', lin(214, 210, 198), dust=0.5, rough=0.5)
    M['beacon'] = mat_emit('beacon', AMBER, 8.0)
    M['lamp'] = mat_emit('lamp', WARMW, 14.0, base=(0.6, 0.6, 0.6, 1))
    M['screen'] = mat_emit('screen', CYAN, 2.5)
    M['ct_rust'] = mat_paint('ct_rust', lin(120, 66, 46), dust=0.5, rough=0.6, corr=0.28)
    M['ct_blue'] = mat_paint('ct_blue', lin(58, 76, 98), dust=0.5, rough=0.6, corr=0.28)
    M['ct_white'] = mat_paint('ct_white', lin(146, 150, 156), dust=0.5, rough=0.6, corr=0.28)
    M['ct_sand'] = mat_paint('ct_sand', lin(176, 150, 112), dust=0.5, rough=0.6, corr=0.28)
    M['barrier_o'] = mat_paint('barrier_orange', lin(214, 96, 30), dust=0.5, rough=0.5)
    M['barrier_w'] = mat_paint('barrier_white', lin(220, 218, 210), dust=0.5, rough=0.5)
    M['shrub'] = mat_simple('shrub', lin(86, 78, 54), 0.9, noise_amt=0.2, nscale=1.0)
    # people: hi-vis orange vests, navy or khaki coveralls, white hard hats, dark skin tone (never a face: too small)
    M['vest'] = mat_paint('vest', lin(244, 104, 26), dust=0.2, rough=0.6, coat=0.0)
    M['vest_y'] = mat_paint('vest_yellow', lin(232, 210, 60), dust=0.2, rough=0.6, coat=0.0)
    M['cover'] = mat_simple('coverall', lin(40, 52, 76), 0.85, noise_amt=0.1, nscale=4.0, dust=0.3)
    M['cover_k'] = mat_simple('coverall_khaki', lin(140, 120, 90), 0.85, noise_amt=0.1, nscale=4.0)
    M['skin'] = mat_simple('skin', lin(96, 64, 46), 0.6, noise_amt=0.02)
    M['hat'] = mat_paint('hardhat', lin(236, 236, 230), dust=0.1, rough=0.3)
    # vehicles and plant (v5): liveries come from the object colour, so every model is one shared mesh
    M['vpaint'] = mat_vpaint('veh_paint')
    M['tbody'] = mat_vpaint('tipper_body', ramp=[lin(126, 118, 106), lin(204, 158, 54), lin(206, 202, 192),
                                                 lin(188, 104, 46), lin(178, 152, 114)],
                            low=(1.9, 1.3), dust=0.65, rough=0.5, coat=0.05, wear=1.0)
    M['ppaint'] = mat_vpaint('plant_paint', low=(0.9, 0.1), dust=0.55, rough=0.45, coat=0.15, wear=0.4)
    M['drum'] = mat_vpaint('drum_paint', low=(-0.7, -1.25), dust=0.5, rough=0.35, coat=0.4, wear=0.3)
    M['corr'] = mat_vpaint('cabin_corrugated', low=(0.7, 0.05), dust=0.5, rough=0.5, coat=0.1, corr=0.2)
    M['chassis'] = mat_simple('chassis', lin(36, 36, 38), 0.55, noise_amt=0.1, nscale=1.5, dust=0.6)
    M['trim'] = mat_simple('trim_black', lin(24, 24, 26), 0.45, noise_amt=0.05, dust=0.35)
    M['rim'] = mat_paint('wheel_rim', lin(158, 156, 150), dust=0.5, rough=0.4, coat=0.1)
    M['lens'] = mat_paint('lamp_lens', lin(214, 216, 214), dust=0.1, rough=0.08, coat=0.5)
    M['lens_amb'] = mat_paint('lamp_amber', lin(232, 150, 40), dust=0.1, rough=0.12, coat=0.5)
    M['tail'] = mat_paint('tail_lens', lin(132, 34, 26), dust=0.15, rough=0.12, coat=0.5)
    M['tyre_v'] = mat_simple('tyre_dusty', lin(30, 29, 28), 0.88, noise_amt=0.06, nscale=3.0, dust=0.45)
    M['wrap'] = mat_wrap('shrink_wrap')
    M['bags'] = mat_simple('cement_bags', lin(184, 174, 150), 0.9, noise_amt=0.2, nscale=3.0, bump=0.3, dust=0.4)
    M['dust'] = mat_dust_plume()
    M['dustbank'] = mat_dust_bank()
    return M


# ----------------------------------------------------------------------------------------------------------------
# terrain
# ----------------------------------------------------------------------------------------------------------------
def axis(core, ds1, mid, ds2, lo, hi, grow=1.07):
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


def grid_mesh(name, xs, ys, zf, mat, attrs_f=None, far_mat=None):
    X, Y = np.meshgrid(xs, ys)
    Z = zf(X, Y)
    nx = len(xs); ny = len(ys)
    verts = np.stack([X, Y, Z], -1).reshape(-1, 3)
    i = np.arange(nx - 1); j = np.arange(ny - 1)
    a = (i[None, :] + j[:, None] * nx)
    quads = np.stack([a, a + 1, a + nx + 1, a + nx], -1).reshape(-1, 4)
    attrs = attrs_f(X, Y) if attrs_f else None
    mats = [mat]; mi = None
    if far_mat is not None:
        q = verts[quads[:, 0]]
        mi = (np.hypot(q[:, 0] - CAM_POS[0], q[:, 1] - CAM_POS[1]) > FAR_R).astype(np.int32)
        mats = [mat, far_mat]
    ob = mesh_object(name, verts, quads, mats, mat_idx=mi, smooth=True, attrs=attrs)
    print(f'{name} {nx}x{ny} = {nx * ny} verts', flush=True)
    return ob


def ground_attrs(X, Y):
    pad = pad_mask(X, Y)
    v = road_v(X, Y); av = np.abs(v)
    road = smoothstep(7.8, 6.0, av) * smoothstep(-700.0, -660.0, X) * smoothstep(720.0, 680.0, X)
    rut = road * np.clip(sum(np.exp(-((v - c) / 0.55) ** 2) for c in (-3.6, -1.7, 1.7, 3.6)), 0, 1)
    spoil = np.zeros_like(X)
    for (hx, hy, r, hh) in HEAPS:
        m = (np.abs(X - hx) < r * 1.5) & (np.abs(Y - hy) < r * 1.3)
        spoil[m] = np.maximum(spoil[m], smoothstep(r * 1.15, r * 0.7, np.hypot(X[m] - hx, (Y[m] - hy) * 1.25)))
    spoil = np.maximum(spoil, np.exp(-((Y - (TRENCH[1] - 3.2)) / 1.8) ** 2) * (X > TRENCH[0] - 3) * (X < TRENCH[2] + 3))
    return {'pad': pad.ravel(), 'road': road.ravel(), 'rut': rut.ravel(), 'spoil': spoil.ravel()}


def build_terrain(M, preview):
    k = 1.6 if preview else 1.0
    xs = axis((-100.0, 150.0), 0.6 * k, (-300.0, 800.0), 2.0 * k, -3000.0, 3000.0, 1.05)
    ys = axis((-110.0, 130.0), 0.6 * k, (-400.0, 600.0), 2.0 * k, -9000.0, 12000.0, 1.05)
    grid_mesh('ground', xs, ys, terrain_h, M['ground'], ground_attrs, M['ground_far'])
    ex = np.concatenate([np.arange(2950.0, 5400.0, 7.0 * k), axis((5400.0, 5401.0), 1, (5400.0, 5401.0), 30.0, 5399.0, 30000.0, 1.08)[2:]])
    ey = np.arange(-2600.0, 5400.0, 7.0 * k)
    grid_mesh('escarpment', ex, ey, esc_h, M['rock'])


# ----------------------------------------------------------------------------------------------------------------
# data hall under construction: the work front comes toward the camera
# ----------------------------------------------------------------------------------------------------------------
def col_h(x):
    """Erected column height at grid line x (0 = none)."""
    if x < 12.0:
        return 0.0
    if x < 24.0:
        return 8.0
    return 16.0


def build_hall(M):
    rng = np.random.default_rng(7)
    st = MB()          # steel: 0 primer, 1 galv deck, 2 cladding
    cn = MB()          # concrete: 0 slab, 1 blinding, 2 pile caps
    rb = MB()          # rebar
    fw = MB()          # 0 yellow formwork, 1 plywood, 2 timber
    X0, X1 = GX[0], GX[-1]
    # slab (poured) and blinding under the rebar mats
    cn.box(((POUR_X + X1 + 6) / 2, 42.0, -0.15), (X1 + 6 - POUR_X, 86.0, 0.3), mi=0)
    cn.box(((X0 - 8 + POUR_X) / 2, 42.0, -0.42), (POUR_X - X0 + 8, 86.0, 0.06), mi=1)
    # pile caps with starter bars in the unpoured bays
    for x in GX:
        if x >= POUR_X:
            continue
        for y in GY:
            cn.box((x, y, -0.25), (2.6, 2.6, 0.5), mi=2)
            for sx in (-0.9, -0.3, 0.3, 0.9):
                for sy in (-0.9, 0.9):
                    rb.beam((x + sx, y + sy, 0.0), (x + sx, y + sy, 1.3), 0.04)
                    rb.beam((x + sy, y + sx, 0.0), (x + sy, y + sx, 1.3), 0.04)
    # rebar mats: two layers on chairs; the westmost bays only part-laid
    zb, zt = -0.33, -0.12
    xa, xb = POUR_X - 50.0, POUR_X - 0.5
    # Kept as real bars: a shaded-plane version (tried 2026-12-13, GitHub run 49073869786) read as a flat
    # terracotta floor and saved little time, so the approved look wins.
    for y in np.arange(-0.6, 84.6, 0.4):
        rb.beam((xa if y < 50 else xa + 14, y, zb), (xb, y, zb), 0.035)
        rb.beam((xa + 12 if y < 30 else xa + 26, y, zt), (xb, y, zt), 0.035)
    for x in np.arange(xa, xb, 0.4):
        rb.beam((x, -0.6, zb + 0.035), (x, 84.6 if x > xa + 14 else 50.0, zb + 0.035), 0.035)
        if x > xa + 12:
            rb.beam((x, -0.6 if x > xa + 26 else 30.0, zt + 0.035), (x, 84.6, zt + 0.035), 0.035)
    # loose bars laid out on the blinding beyond the mats
    for i in range(70):
        x = xa - 2 - rng.random() * 12; y = rng.random() * 84
        a = rng.normal(0, 0.05) + (0 if rng.random() < 0.6 else math.pi / 2)
        L = 6 + rng.random() * 6
        rb.beam((x, y, zb), (x + L * math.cos(a), y + L * math.sin(a), zb), 0.04)
    # edge formwork: yellow panels along the slab edges of the unpoured bays and the stop end at the pour line
    for x in np.arange(X0 - 6, POUR_X, 2.4):
        fw.box((x + 1.2, -1.15, 0.0), (2.35, 0.12, 0.7), mi=0)
        fw.box((x + 1.2, -1.45, -0.1), (0.08, 0.5, 0.5), mi=2)            # kicker braces
    for y in np.arange(-1.0, 85.0, 2.4):
        fw.box((POUR_X - 0.1, y + 1.2, 0.02), (0.06, 2.35, 0.45), mi=1)
    # stacks of panels and plywood waiting
    for (x, y) in ((-48.0, -5.0), (-30.0, -4.5), (-6.0, -6.0)):
        for k in range(6):
            fw.box((x, y, 0.08 + 0.13 * k), (2.7, 1.2, 0.12), rz=0.02 * k, mi=0 if k % 3 else 1)
    # base plates + anchor bolts in the poured bays not yet erected
    for x in GX:
        if POUR_X <= x:
            for y in GY:
                st.box((x, y, 0.02), (0.75, 0.75, 0.04), mi=0)
                if col_h(x) == 0.0:
                    for sx in (-0.25, 0.25):
                        for sy in (-0.25, 0.25):
                            st.beam((x + sx, y + sy, 0.0), (x + sx, y + sy, 0.35), 0.04)
    # columns, beams
    hcol = {}
    for x in GX:
        for y in GY:
            h = col_h(x)
            if x == 12.0 and y == 56.0:
                h = 0.0
            if x == 0.0 and y == 28.0:
                h = 8.0
            hcol[(x, y)] = h
            if h > 0:
                st.ibeam((x, y, 0.0), (x, y, h), 0.5, 0.35, 0.03, 0.02)
    for i in range(len(GX) - 1):
        xa_, xb_ = GX[i], GX[i + 1]
        for y in GY:
            for z in (8.0, 16.0):
                if hcol[(xa_, y)] >= z and hcol[(xb_, y)] >= z:
                    st.ibeam((xa_ + 0.2, y, z - 0.35), (xb_ - 0.2, y, z - 0.35), 0.6, 0.25)
    for x in GX:
        for j in range(len(GY) - 1):
            for z in (8.0, 16.0):
                if hcol[(x, GY[j])] >= z and hcol[(x, GY[j + 1])] >= z and not (z == 16.0 and x >= 108.0):
                    st.ibeam((x, GY[j] + 0.2, z - 0.4), (x, GY[j + 1] - 0.2, z - 0.4), 0.75, 0.28)
    # secondary floor beams at level 1 (every 3.5 m) where the mezzanine deck goes
    for i in range(len(GX) - 1):
        xa_, xb_ = GX[i], GX[i + 1]
        if xa_ < 60.0:
            continue
        for y in np.arange(3.5, 84.0, 3.5):
            if y % 28.0 == 0:
                continue
            st.ibeam((xa_ + 0.2, y, 7.75), (xb_ - 0.2, y, 7.75), 0.4, 0.18, 0.02, 0.015)
    # bracing in some wall bays (flat bar X)
    for xb0 in (36.0, 144.0, 252.0):
        for y in (0.0, 84.0):
            for z0, z1 in ((0.3, 7.6), (8.3, 15.6)):
                st.beam((xb0, y, z0), (xb0 + 12, y, z1), 0.08, 0, 0.16)
                st.beam((xb0 + 12, y, z0), (xb0, y, z1), 0.08, 0, 0.16)
    # roof trusses (Y-spanning on every grid line from 108), purlins and deck further east
    ztb, ztt = 16.0, 18.6
    for x in GX:
        if x < 108.0:
            continue
        for j in range(len(GY) - 1):
            y0, y1 = GY[j], GY[j + 1]
            st.beam((x, y0, ztt), (x, y1, ztt), 0.22, 0, 0.26)
            st.beam((x, y0, ztb), (x, y1, ztb), 0.22, 0, 0.22)
            ys = np.linspace(y0, y1, 11)
            for k_ in range(10):
                st.beam((x, ys[k_], ztb), (x, ys[k_], ztt), 0.1)
                if k_ < 5:
                    st.beam((x, ys[k_], ztt), (x, ys[k_ + 1], ztb), 0.1)
                else:
                    st.beam((x, ys[k_], ztb), (x, ys[k_ + 1], ztt), 0.1)
    for i in range(len(GX) - 1):
        xa_, xb_ = GX[i], GX[i + 1]
        if xa_ < 180.0:
            continue
        for y in np.arange(0.0, 84.01, 2.8):
            st.beam((xa_, y, ztt + 0.18), (xb_, y, ztt + 0.18), 0.12, 0, 0.2)
    # level-1 mezzanine deck from x=216, roof deck in strips from x=264 (laid as the work proceeds)
    st.box(((216.0 + X1) / 2, 42.0, 8.05), (X1 - 216.0, 84.0, 0.12), mi=1)
    for (xa_, xb_, ya_, yb_) in ((264.0, 300.0, 0.0, 42.0), (300.0, X1, 0.0, 84.0), (288.0, 300.0, 42.0, 70.0)):
        st.box(((xa_ + xb_) / 2, (ya_ + yb_) / 2, ztt + 0.34), (xb_ - xa_, yb_ - ya_, 0.08), mi=1)
    # south wall: girts from 288, cladding from 312 (part height near the front of that zone)
    for i in range(len(GX) - 1):
        xa_, xb_ = GX[i], GX[i + 1]
        if xa_ < 288.0:
            continue
        for z in (2.5, 5.5, 8.5, 11.5, 14.5):
            st.beam((xa_, -0.45, z), (xb_, -0.45, z), 0.12, 0, 0.2)
        if xa_ >= 312.0:
            top = 16.0 if xa_ >= 324.0 else 8.0
            st.box(((xa_ + xb_) / 2, -0.62, top / 2), (12.0, 0.12, top), mi=2)
    st.build('hall_steel', [M['steel'], M['deck'], M['clad']])
    cn.build('hall_concrete', [M['concrete'], M['blinding'], M['blinding']])
    rb.build('rebar', [M['rebar']])
    fw.build('formwork', [M['form'], M['ply'], M['timber']])


# ----------------------------------------------------------------------------------------------------------------
# people (tiny silhouettes, seen from 120-400 m)
# ----------------------------------------------------------------------------------------------------------------
PEOPLE_MATS = None


def person_mesh(pose, vest='vest', cover='cover'):
    """A worker built from beams; local +X = facing. Material slots: 0 coverall, 1 vest, 2 skin, 3 hat."""
    mb = MB()
    if pose == 'stand':
        hip = (0, 0, 0.92); sh = (0, 0, 1.45); head = (0.02, 0, 1.6)
        feet = [(0.02, -0.11, 0.0), (-0.04, 0.11, 0.0)]; knees = [(0.03, -0.1, 0.48), (0.0, 0.1, 0.48)]
        hands = [(0.08, -0.28, 0.85), (0.0, 0.28, 0.85)]
    elif pose == 'bend':
        hip = (0, 0, 0.86); sh = (0.42, 0, 1.16); head = (0.6, 0, 1.2)
        feet = [(-0.05, -0.16, 0.0), (0.05, 0.16, 0.0)]; knees = [(0.04, -0.14, 0.46), (0.08, 0.14, 0.46)]
        hands = [(0.6, -0.18, 0.22), (0.62, 0.18, 0.2)]
    else:  # crouch
        hip = (-0.12, 0, 0.42); sh = (0.08, 0, 0.92); head = (0.16, 0, 1.1)
        feet = [(0.05, -0.16, 0.0), (0.0, 0.16, 0.0)]; knees = [(0.32, -0.16, 0.48), (0.3, 0.16, 0.5)]
        hands = [(0.45, -0.16, 0.12), (0.42, 0.16, 0.14)]
    hip = np.array(hip); sh = np.array(sh); head = np.array(head)
    for f_, k_ in zip(feet, knees):
        h_ = hip + np.array([0, f_[1] * 0.8, 0])
        mb.beam(h_, k_, 0.15, 0, 0.17)
        mb.beam(k_, f_, 0.13, 0, 0.15)
        mb.box((f_[0] + 0.06, f_[1], 0.05), (0.27, 0.11, 0.1), mi=0)
    mb.beam(hip, sh, 0.27, 1, 0.42)                         # torso in a vest
    for s, hd in zip((-1, 1), hands):
        sp = sh + np.array([0, s * 0.22, -0.05])
        el = (sp + np.array(hd)) / 2 + np.array([0.04, s * 0.04, 0.02])
        mb.beam(sp, el, 0.1, 0, 0.1)
        mb.beam(el, hd, 0.09, 2 if pose != 'stand' else 0, 0.09)
    mb.beam(sh, head - np.array([0, 0, 0.08]), 0.1, 2)       # neck
    mb.box(head, (0.2, 0.17, 0.21), mi=2)
    mb.blob(head + np.array([0.0, 0, 0.1]), 0.155, 8, mi=3, seed=3, squash=0.62)   # hard hat
    mb.box(head + np.array([0.08, 0, 0.07]), (0.12, 0.26, 0.02), mi=3)            # brim
    M = PEOPLE_MATS
    ob = mb.build('p_' + pose + vest + cover, [M[cover], M[vest], M['skin'], M['hat']], do_link=False)
    return ob.data


def build_people(M):
    global PEOPLE_MATS
    PEOPLE_MATS = M
    rng = np.random.default_rng(21)
    meshes = {}
    for pose in ('stand', 'bend', 'crouch'):
        for v, c in (('vest', 'cover'), ('vest', 'cover_k'), ('vest_y', 'cover')):
            meshes[(pose, v, c)] = person_mesh(pose, v, c)
    keys = list(meshes.keys())
    n = 0

    def put(x, y, z, pose, rz=None):
        nonlocal n
        k = [kk for kk in keys if kk[0] == pose][rng.integers(0, 3)]
        instance(meshes[k], f'worker_{n:03d}', (x, y, z), rng.random() * TAU if rz is None else rz)
        n += 1

    # rebar crews on the mats (tying, crouched), clustered
    for (cx, cy, cnt) in ((-36.0, 8.0, 6), (-24.0, 30.0, 5), (-44.0, 46.0, 4), (-20.0, 60.0, 4), (-58.0, 18.0, 4),
                          (-30.0, 74.0, 3)):
        for i in range(cnt):
            put(cx + rng.normal(0, 3.0), cy + rng.normal(0, 2.5), -0.08,
                'crouch' if rng.random() < 0.45 else ('bend' if rng.random() < 0.7 else 'stand'))
    # crew at the column being set and around the poured bays
    for (x, y, pose) in ((1.6, 1.8, 'stand'), (-1.4, 1.2, 'stand'), (2.2, -1.6, 'stand'), (13.5, 2.0, 'stand'),
                         (-8.0, 12.0, 'bend'), (6.0, 20.0, 'stand'), (8.0, 44.0, 'crouch'), (30.0, 10.0, 'stand'),
                         (44.0, 1.5, 'stand'), (-10.0, -3.0, 'stand'), (-11.0, -3.6, 'stand'), (70.0, 30.0, 'stand'),
                         (95.0, 3.0, 'stand'), (120.0, 40.0, 'stand'), (150.0, 2.0, 'stand'), (160.0, 60.0, 'bend')):
        put(x, y, 0.0, pose)
    # ironworkers up on the steel (level-2 beams)
    for (x, y) in ((60.0, 0.0), (84.0, 28.0), (96.0, 56.0), (108.0, 0.0)):
        put(x + rng.normal(0, 2.0), y, 16.05 if x < 108 else 18.75, 'stand' if rng.random() < 0.5 else 'crouch')
    # by the haul road / laydown
    for (x, y) in ((-60.0, -36.0), (-58.5, -36.8), (20.0, -60.0), (66.0, -58.0), (110.0, -38.0)):
        put(x, y, 0.0, 'stand')
    return meshes


def build_walkers(M, meshes):
    """A few people walking (legs swing, they turn at the ends of short beats). Periodic: back and forth."""
    rng = np.random.default_rng(33)
    # beat length L must be a multiple of 0.75 m so the stride phase closes the loop (2L / 1.5 m strides)
    walks = [((-40.0, -3.0), 0.0, 9.0, 0.0), ((-8.0, 4.0), 1.57, 7.5, 1.3), ((20.0, -10.0), 0.2, 10.5, 2.2),
             ((-50.0, 26.0), -1.2, 6.0, 0.6), ((40.0, -6.0), 3.0, 7.5, 4.0), ((-16.0, 40.0), 1.4, 7.5, 3.1),
             ((-70.0, -40.0), 0.05, 12.0, 5.0)]
    for k, ((x0, y0), hd, L, ph) in enumerate(walks):
        mb = MB()
        hip = np.array([0, 0, 0.92]); sh = np.array([0.03, 0, 1.45]); head = np.array([0.05, 0, 1.6])
        mb.beam(hip, sh, 0.27, 1, 0.42)
        mb.beam(sh, head - np.array([0, 0, 0.08]), 0.1, 2)
        mb.box(head, (0.2, 0.17, 0.21), mi=2)
        mb.blob(head + np.array([0.0, 0, 0.1]), 0.155, 8, mi=3, seed=3, squash=0.62)
        mb.box(head + np.array([0.08, 0, 0.07]), (0.12, 0.26, 0.02), mi=3)
        v = 'vest' if k % 3 else 'vest_y'
        body = mb.build(f'walker_{k}', [M['cover'], M[v], M['skin'], M['hat']])
        limbs = []
        for s, (dz, ln, w) in ((s, d) for d in ((0.92, 0.92, 0.16), (1.42, 0.62, 0.1)) for s in (-1, 1)):
            lm = MB()
            lm.beam((0, 0, 0), (0, 0, -ln), w, 0, w * 1.1)
            if ln > 0.8:
                lm.box((0.06, 0, -ln + 0.05), (0.27, 0.11, 0.1), mi=0)
            lo = lm.build(f'walker_{k}_limb{len(limbs)}', [M['cover']])
            lo.parent = body
            lo.location = (0, s * (0.1 if ln > 0.8 else 0.23), dz)
            limbs.append((lo, s, ln > 0.8))
        dirv = np.array([math.cos(hd), math.sin(hd)])

        def pose(f, x0=x0, y0=y0, dirv=dirv, L=L, ph=ph, hd=hd):
            w = wph(f) + ph
            s = 0.5 * L * (1 - math.cos(w))                 # 0 -> L -> 0 with turns at the ends
            vel = math.sin(w)
            yaw = hd + math.pi * (0.5 - 0.5 * math.tanh(vel * 6.0))
            p = np.array([x0, y0]) + dirv * s
            on_hall = -1.0 < p[1] < 85.0 and p[0] > GX[0] - 8
            z = (0.0 if p[0] >= POUR_X else -0.1) if on_hall else float(terrain_h(p[0], p[1]))
            return {'location': (p[0], p[1], z + 0.02 * abs(math.sin(TAU * stride(f, L, ph)))),
                    'rotation_euler': (0, 0, yaw)}

        bake(body, pose)
        for lo, s, leg in limbs:
            def swing(f, s=s, leg=leg, L=L, ph=ph):
                spd = abs(math.sin(wph(f) + ph))
                a = (0.45 if leg else 0.35) * spd * math.sin(TAU * stride(f, L, ph)) * s * (1 if leg else -1)
                return {'rotation_euler': (0, a, 0)}
            bake(lo, swing)



def stride(f, L, ph):
    """Number of strides walked so far (stride 1.5 m), from the cumulative distance 0.5*L*(1-cos) unrolled."""
    w = wph(f) + ph
    # cumulative path length of s(w)=0.5L(1-cos w): 0.5L*(1-cos w) for w in [0,pi], then L + 0.5L(1+cos w)...
    wn = w % TAU
    base = math.floor(w / TAU) * 2 * L
    if wn <= math.pi:
        d = 0.5 * L * (1 - math.cos(wn))
    else:
        d = L + 0.5 * L * (1 + math.cos(wn))
    return (base + d) / 1.5


# ----------------------------------------------------------------------------------------------------------------
# cranes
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


def truss_mb(mb, L, depth, mi=0, axis_y=True):
    """A roof truss centred on the origin along local Y."""
    ys = np.linspace(-L / 2, L / 2, 11)
    mb.beam((0, -L / 2, 0), (0, L / 2, 0), 0.22, mi, 0.22)
    mb.beam((0, -L / 2, depth), (0, L / 2, depth), 0.22, mi, 0.26)
    for k_ in range(10):
        mb.beam((0, ys[k_], 0), (0, ys[k_], depth), 0.1, mi)
        if k_ < 5:
            mb.beam((0, ys[k_], depth), (0, ys[k_ + 1], 0), 0.1, mi)
        else:
            mb.beam((0, ys[k_], 0), (0, ys[k_ + 1], depth), 0.1, mi)


def pendulum(ob, ax, ay, ph1, ph2):
    """Slight load sway: a few tenths of a degree, two harmonics of the loop."""
    def fn(f):
        w = wph(f)
        return {'rotation_euler': (ax * math.sin(2 * w + ph1) + 0.3 * ax * math.sin(5 * w + ph2),
                                   ay * math.sin(3 * w + ph2) + 0.3 * ay * math.sin(4 * w + ph1), 0.0)}
    bake(ob, fn)


def build_tower_crane(M, name, base, mast_h, jib_len, cjib_len, slew0, amp, phase, trolley, hook_z, load=None):
    x, y = base
    st = MB()
    st.box((x, y, 0.9), (8.0, 8.0, 1.8), mi=2)
    lattice_mast(st, x, y, 1.8, mast_h, 2.0, mi=0)
    st.box((x, y, mast_h + 0.4), (2.6, 2.6, 0.8), mi=1)
    st.build(name + '_mast', [M['crane'], M['crane_grey'], M['concrete']])
    sl = MB()
    zt = mast_h + 0.8
    sl.box((0, 0, zt + 0.7), (2.4, 2.4, 1.4), mi=1)
    sl.box((1.2, -2.2, zt + 0.3), (2.2, 1.8, 2.3), mi=1)
    sl.box((2.31, -2.2, zt + 0.6), (0.02, 1.6, 1.3), mi=3)
    lattice_jib(sl, 1.2, jib_len, 1.9, 2.1, zt + 1.4, mi=0, taper_to=1.4)
    for s in (-1, 1):
        sl.beam((-1.2, s * 1.0, zt + 1.5), (-cjib_len, s * 1.0, zt + 1.5), 0.35, 0, 0.5)
    for xx in np.arange(-2.0, -cjib_len, -1.5):
        sl.beam((xx, -1.0, zt + 1.5), (xx, 1.0, zt + 1.5), 0.08, 0)
    sl.box((-cjib_len * 0.55, 0, zt + 1.75), (cjib_len * 0.8, 2.2, 0.05), mi=4)
    for k_ in range(4):
        sl.box((-cjib_len + 1.2 + k_ * 0.75, 0, zt + 0.4), (0.7, 2.6, 2.4), mi=2)
    sl.box((-cjib_len + 5.5, 0, zt + 2.3), (2.4, 1.8, 1.4), mi=1)
    apex = (0, 0, zt + 9.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            sl.beam((sx * 1.0, sy * 1.0, zt + 1.4), apex, 0.18, 0)
    sl.beam(apex, (jib_len * 0.62, 0, zt + 1.4 + 1.85), 0.06, 4)
    sl.beam(apex, (jib_len * 0.30, 0, zt + 1.4 + 2.0), 0.06, 4)
    sl.beam(apex, (-cjib_len + 1.0, 0, zt + 1.6), 0.06, 4)
    sl.box((trolley, 0, zt + 1.2), (2.0, 1.8, 0.5), mi=1)
    sl.box((jib_len - 0.2, 0, zt + 1.4 + 1.6), (0.3, 0.3, 0.3), mi=5)
    sl.box((0, 0, zt + 9.2), (0.3, 0.3, 0.3), mi=5)
    slo = sl.build(name + '_slew', [M['crane'], M['crane_grey'], M['concrete'], M['glass'], M['galv'], M['beacon']])
    slo.location = (x, y, 0.0)
    # hook + load hang from the trolley as a pendulum
    hz = hook_z
    hk = MB()
    top = zt + 1.0
    for s in (-0.25, 0.25):
        hk.beam((s, 0, 0), (s, 0, hz + 1.2 - top), 0.045, 1)
    hk.box((0, 0, hz + 0.6 - top), (0.9, 0.5, 1.2), mi=2)
    hk.beam((0, 0, hz - top), (0, 0, hz - 0.8 - top), 0.15, 1)
    if load == 'truss':
        for sy in (-1, 1):
            for sx in (-0.2, 0.2):
                hk.beam((0, 0, hz - 0.8 - top), (sx, sy * 7.5, hz - 6.0 - top + 2.6), 0.035, 1)
        tb = MB()
        truss_mb(tb, 28.0, 2.6)
        for v_, f_, m_ in zip([tb.v], [tb.f], [tb.mi]):
            pass
        base_n = hk.n
        for vv in tb.v:
            hk.v.append(np.asarray(vv) + np.array([0, 0, hz - 6.0 - top]))
        for ff, mm in zip(tb.f, tb.mi):
            hk.f.append([i + base_n for i in ff]); hk.mi.append(0)
        hk.n += tb.n
    hko = hk.build(name + '_hook', [M['steel'], M['galv'], M['crane_grey']])
    hko.parent = slo
    hko.location = (trolley, 0, top)
    pendulum(hko, math.radians(0.5), math.radians(0.35), phase, phase + 1.0)
    hko.rotation_mode = 'XYZ'

    def slew(f):
        return {'rotation_euler': (0, 0, slew0 + amp * math.sin(wph(f) + phase))}
    bake(slo, slew)
    if load == 'truss':
        # keep the truss turning slowly on its slings as the jib swings (tag lines)
        pass
    return slo


def build_mobile_crane(M):
    """All-terrain mobile crane setting the next column: carrier on outriggers, slewing superstructure,
    telescopic boom, hook block with a 16 m column hanging on two slings, slow sway and a small slew."""
    cx, cy = 3.0, -17.0
    car = MB()      # 0 crane yellow, 1 grey, 2 dark, 3 tyre, 4 glass, 5 beacon
    car.box((cx, cy, 1.5), (14.5, 2.75, 1.1), mi=0)
    car.box((cx + 7.6, cy, 2.0), (1.8, 2.75, 2.0), mi=0)                # carrier cab
    car.box((cx + 8.52, cy, 2.3), (0.02, 2.4, 1.0), mi=4)
    car.box((cx + 7.6, cy, 3.06), (0.2, 0.2, 0.12), mi=5)
    for s in (-1, 1):                                                   # carrier cab: side glass, mirrors, steps
        car.quad([(cx + 6.9, cy + s * 1.39, 1.95), (cx + 8.4, cy + s * 1.39, 1.95), (cx + 8.4, cy + s * 1.39, 2.85),
                  (cx + 6.9, cy + s * 1.39, 2.85)], 4)
        car.beam((cx + 8.4, cy + s * 1.35, 2.7), (cx + 8.7, cy + s * 1.6, 2.7), 0.05, 8)
        car.box((cx + 8.7, cy + s * 1.62, 2.4), (0.08, 0.18, 0.5), mi=8)
        car.box((cx + 7.4, cy + s * 1.3, 0.85), (0.5, 0.2, 0.05), mi=8)
        car.box((cx + 1.0, cy + s * 1.39, 1.55), (9.0, 0.03, 0.25), mi=2)   # side lockers / walkway edge
    car.box((cx + 8.56, cy, 1.4), (0.08, 2.2, 0.5), mi=2)                  # grille / bumper
    for s in (-1, 1):                                                   # deck: lockers, tanks, plates
        for k, (xx, ln) in enumerate(((-4.6, 1.6), (-2.7, 1.4), (2.6, 1.8), (4.6, 1.2))):
            car.box((cx + xx, cy + s * 1.05, 2.18), (ln, 0.6, 0.36), mi=1 if k % 2 else 0)
            car.box((cx + xx, cy + s * 1.36, 1.6), (ln - 0.2, 0.02, 0.6), mi=2)
        car.lathe((cx + 3.8, cy + s * 0.55, 2.3), [(0.28, -0.5), (0.28, 0.5)], 12, 2, axis='x', cap0=True, cap1=True)
    for k in range(9):
        car.box((cx - 6.0 + k * 1.4, cy, 2.06), (0.04, 2.6, 0.02), mi=2)    # tread-plate seams
    for s in (-1, 1):
        car.box((cx + 8.6, cy + s * 0.95, 1.5), (0.04, 0.35, 0.15), mi=9)
    for ax in (-5.4, -3.8, -1.2, 0.4, 5.2, 6.8):
        for s in (-1, 1):
            wheel(car, (cx + ax, cy + s * 1.1, 0.68), 0.68, 0.55, s, False, n=18, holes=8)
    for ox in (-5.8, 4.6):
        for s in (-1, 1):
            car.beam((cx + ox, cy, 1.2), (cx + ox, cy + s * 3.9, 1.0), 0.4, 1, 0.45)
            car.beam((cx + ox, cy + s * 3.9, 1.0), (cx + ox, cy + s * 3.9, 0.15), 0.3, 1)
            car.box((cx + ox, cy + s * 3.9, 0.08), (0.9, 0.9, 0.16), mi=2)
    co = car.build('mcrane_carrier', [M['crane_yel'], M['crane_grey'], M['dark'], M['tyre'], M['glass'], M['beacon'],
                                 M['tyre_v'], M['rim'], M['trim'], M['lens']])
    add_bevel(co, 0.03, 1, 40)
    # superstructure
    pv = (cx - 0.8, cy, 2.2)
    th = None
    blen = 36.0
    secs = [(0.0, 14.0, 1.5, 1.15), (13.0, 25.0, 1.28, 0.98), (24.0, 35.0, 1.08, 0.82), (34.0, blen, 0.9, 0.68)]
    p0 = np.array([1.0, 0.0, 2.4])
    # target: column line x=0, y=0 (south row, next to be set); boom angle puts the head over that radius
    tgt = np.array([0.0, 0.0]) - np.array(pv[:2])
    yaw0 = math.atan2(tgt[1], tgt[0])
    rad = float(np.hypot(*tgt))
    th2 = math.acos(np.clip((rad - 1.0) / blen, -1, 1))
    sup2 = MB()
    sup2.cyl((0, 0, 0), 1.3, 0.4, 16, mi=1)
    sup2.box((-1.0, 0, 1.0), (5.5, 2.6, 1.4), mi=0)
    for k in range(4):                                                  # counterweight slabs with seams
        sup2.box((-3.9, 0, 0.55 + k * 0.5), (1.6, 2.7, 0.46), mi=1)
    sup2.box((-3.05, 0, 2.38), (0.2, 1.2, 0.16), mi=2)                  # lifting lug
    for s in (-1, 1):                                                   # engine-deck louvres
        for k in range(6):
            sup2.box((-2.6 + k * 0.4, s * 1.31, 1.05), (0.25, 0.02, 0.7), mi=2)
        sup2.beam((-2.9, s * 1.25, 1.75), (1.0, s * 1.25, 1.75), 0.04, 1)  # handrail
    # operator cab: rounded-ish box, glass on front, side and roof
    sup2.box((1.6, -1.6, 1.3), (1.8, 0.9, 1.7), mi=0)
    sup2.box((2.51, -1.6, 1.5), (0.02, 0.8, 1.0), mi=4)
    sup2.quad([(0.9, -2.052, 1.05), (2.4, -2.052, 1.05), (2.4, -2.052, 2.0), (0.9, -2.052, 2.0)], 4)
    sup2.quad([(1.0, -1.98, 2.152), (2.4, -1.98, 2.152), (2.4, -1.22, 2.152), (1.0, -1.22, 2.152)], 4)
    sup2.beam((2.0, -2.06, 1.05), (2.0, -2.06, 2.0), 0.03, 2)
    sup2.beam((0.7, -2.06, 0.75), (0.7, -2.06, 1.9), 0.04, 2)           # grab rail
    bd = np.array([math.cos(th2), 0.0, math.sin(th2)])
    for a, b, w, h in secs:
        sup2.beam(p0 + bd * a, p0 + bd * b, w, 0, h, roll_up=(0, 1, 0))
    sup2.beam(p0 + bd * 2.0 + np.array([0.6, 0, -1.6]), p0 + bd * 10.0, 0.4, 1)
    tip = p0 + bd * blen
    sup2.box(tuple(tip + np.array([0.3, 0, 0.2])), (1.0, 0.7, 0.9), mi=1)
    sup2.box(tuple(tip + np.array([0.3, 0, 0.75])), (0.2, 0.2, 0.12), mi=5)
    so = sup2.build('mcrane_super', [M['crane_yel'], M['crane_grey'], M['dark'], M['tyre'], M['glass'], M['beacon']])
    add_bevel(so, 0.03, 1, 40)
    so.location = pv

    def slew(f):
        w = wph(f)
        return {'rotation_euler': (0, 0, yaw0 + math.radians(2.2) * math.sin(w + 0.7))}
    bake(so, slew)
    # hook block + hanging column (pendulum from the boom head)
    tz = tip[2] + pv[2]
    hook_z = 20.5
    hk = MB()
    for s in (-0.18, 0.18):
        hk.beam((0.3 + s, 0, 0), (0.3 + s, 0, hook_z - tz + 1.0), 0.04, 1)
    hk.box((0.3, 0, hook_z - tz + 0.5), (0.8, 0.5, 1.0), mi=2)
    hk.box((0.3, 0, hook_z - tz - 0.2), (0.3, 0.2, 0.5), mi=1)
    # slings to the column head (lifting lug), column hanging vertical, base 2.5 m above the slab
    ctop = hook_z - tz - 2.2
    hk.beam((0.3, 0, hook_z - tz - 0.4), (0.3, -0.15, ctop), 0.035, 1)
    hk.beam((0.3, 0, hook_z - tz - 0.4), (0.3, 0.15, ctop), 0.035, 1)
    colm = MB()
    colm.ibeam((0.3, 0, ctop), (0.3, 0, ctop - 16.0), 0.5, 0.35)
    colm.box((0.3, 0, ctop - 16.0), (0.75, 0.75, 0.05))
    base_n = hk.n
    for vv in colm.v:
        hk.v.append(vv)
    for ff, mm in zip(colm.f, colm.mi):
        hk.f.append([i + base_n for i in ff]); hk.mi.append(0)
    hk.n += colm.n
    hko = hk.build('mcrane_hook', [M['steel'], M['galv'], M['crane_grey']])
    hko.parent = so
    hko.location = (tip[0], 0.0, tip[2])
    pendulum(hko, math.radians(0.6), math.radians(0.5), 0.4, 2.0)
    # tag line from the column foot to a worker on the slab
    tl = MB()
    tl.beam((-1.2, 3.2, 0.95), (-0.2, 0.6, 3.2), 0.02, 0)
    tl.build('tagline', [M['timber']])


# ----------------------------------------------------------------------------------------------------------------
# vehicles, plant and site clutter
# ----------------------------------------------------------------------------------------------------------------
# heavy-vehicle material slots
PAINT, BODY, LOAD, CHAS, GLASS, BEAC, TYRE, RIM, TRIM, LENS, TAIL, ALU, AMBL = range(13)


def hv_mats(M):
    return [M['vpaint'], M['tbody'], M['load'], M['chassis'], M['glass'], M['beacon'], M['tyre_v'], M['rim'],
            M['trim'], M['lens'], M['tail'], M['galv'], M['lens_amb']]


def wheel(mb, c, r, w, side, dual=False, n=18, holes=6):
    """Tyre (+ second tyre if dual) with a dished rim on the outer face. c = wheel centre; side = +1/-1 (outer
    face towards +Y/-Y). Rim hand-holes and wheel nuts make the rotation readable."""
    cx, cy, cz = c
    tw = w
    centres = [cy] if not dual else [cy - side * (tw / 2 + 0.01), cy + side * (tw / 2 + 0.01)]
    for k, yc in enumerate(centres):
        h = tw / 2
        prof = [(0.66 * r, -h * 0.92), (0.9 * r, -h), (0.985 * r, -h * 0.8), (r, -h * 0.45), (r, h * 0.45),
                (0.985 * r, h * 0.8), (0.9 * r, h), (0.66 * r, h * 0.92)]
        if side < 0:
            prof = [(rr, -a) for rr, a in prof]
        mb.lathe((cx, yc, cz), prof, n, TYRE, axis='y')
    yo = centres[-1] + side * (tw / 2 * 0.92)           # outer bead plane
    # rim: recessed dish, hub boss, cap; inner face closed
    rp = [(0.66 * r, 0.0), (0.64 * r, -side * 0.06), (0.36 * r, -side * 0.09), (0.3 * r, -side * 0.02),
          (0.2 * r, side * 0.0)]
    mb.lathe((cx, yo, cz), rp, n, RIM, axis='y', cap1=True)
    yi = centres[0] - side * (tw / 2 * 0.92)
    mb.lathe((cx, yi, cz), [(0.66 * r, 0.0), (0.4 * r, 0.0)], n, RIM, axis='y', cap1=True, sm=False)
    for j in range(holes):
        a = TAU * j / holes
        mb.box((cx + 0.5 * r * math.cos(a), yo - side * 0.075, cz + 0.5 * r * math.sin(a)),
               (0.13 * r, 0.02, 0.13 * r), mi=TRIM)
    for j in range(8):
        a = TAU * (j + 0.5) / 8
        mb.box((cx + 0.26 * r * math.cos(a), yo - side * 0.0, cz + 0.26 * r * math.sin(a)),
               (0.05 * r + 0.012, 0.04, 0.05 * r + 0.012), mi=TRIM)


def axle_mesh(M, name, r, w, track, dual):
    """Both wheels of one axle, centred on the axle (origin = hub height), so the object can spin about Y."""
    mb = MB()
    for s in (-1, 1):
        wheel(mb, (0.0, s * track, 0.0), r, w, s, dual)
    return bake_mesh(mb, name, hv_mats(M), bevel=0.0)


def hv_cab(mb, XF, W=2.5, z0=1.2, H=2.35, D=2.25):
    """Forward-control (cab-over) heavy truck cab, front face at x = XF."""
    XR = XF - D; zt = z0 + H; zw = z0 + 1.02
    prof = [(XR, z0), (XF - 0.06, z0), (XF, z0 + 0.12), (XF, zw), (XF - 0.2, zt - 0.26), (XF - 0.4, zt),
            (XR + 0.06, zt), (XR, zt - 0.08)]
    mb.prism(prof, -W / 2, W / 2, PAINT)
    # windscreen on the raked front plane, inset from the A-pillars
    p0 = np.array([XF, 0.0, zw]); p1 = np.array([XF - 0.2, 0.0, zt - 0.26])
    d = p1 - p0; nrm = np.array([d[2], 0.0, -d[0]]); nrm /= np.linalg.norm(nrm)
    a = p0 + d * 0.05 + nrm * 0.014; b = p0 + d * 0.95 + nrm * 0.014
    hw = W / 2 - 0.14
    mb.quad([a + (0, -hw, 0), a + (0, hw, 0), b + (0, hw, 0), b + (0, -hw, 0)], GLASS)
    # wiper park line
    mb.beam(a + (0, -hw + 0.1, 0.03) + nrm * 0.01, a + (0, -0.1, 0.06) + nrm * 0.01, 0.03, TRIM)
    for s in (-1, 1):
        y = s * (W / 2 + 0.012)
        mb.quad([(XF - 1.0, y, zw + 0.06), (XF - 0.05, y, zw + 0.06), (XF - 0.21, y, zt - 0.34),
                 (XF - 1.0, y, zt - 0.34)], GLASS)
        mb.box((XF - 1.06, s * (W / 2 + 0.006), z0 + 0.95), (0.03, 0.014, 1.75), mi=TRIM)      # door shut line
        mb.box((XF - 0.55, s * (W / 2 + 0.03), z0 + 0.85), (0.2, 0.03, 0.05), mi=TRIM)        # door handle
        mb.beam((XF - 0.3, s * (W / 2 - 0.02), zt - 0.45), (XF + 0.14, s * (W / 2 + 0.3), zt - 0.42), 0.05, TRIM)
        mb.box((XF + 0.14, s * (W / 2 + 0.32), zt - 0.78), (0.1, 0.2, 0.62), mi=TRIM)          # main mirror
        mb.box((XF + 0.14, s * (W / 2 + 0.32), zt - 1.24), (0.09, 0.18, 0.24), mi=TRIM)        # wide-angle
        mb.quad([(XF + 0.2, s * (W / 2 + 0.24), zt - 1.06), (XF + 0.2, s * (W / 2 + 0.4), zt - 1.06),
                 (XF + 0.2, s * (W / 2 + 0.4), zt - 0.5), (XF + 0.2, s * (W / 2 + 0.24), zt - 0.5)], GLASS)
        mb.box((XF + 0.25, s * (W / 2 - 0.35), zt + 0.0), (0.22, 0.2, 0.12), mi=TRIM)          # kerb mirror
        for zz in (0.62, 0.95):                                                            # cab steps
            mb.box((XF - 0.6, s * (W / 2 - 0.06), zz), (0.55, 0.2, 0.05), mi=TRIM)
        mb.beam((XF - 1.12, s * (W / 2 + 0.04), z0 + 0.35), (XF - 1.12, s * (W / 2 + 0.04), z0 + 1.2), 0.035, TRIM)
        mb.box((XF + 0.02, s * (W / 2 - 0.34), z0 + 0.1), (0.06, 0.44, 0.2), mi=LENS)         # headlamp
        mb.box((XF + 0.02, s * (W / 2 - 0.07), z0 + 0.1), (0.06, 0.1, 0.2), mi=AMBL)          # indicator
        mb.box((XF - 0.9, s * (W / 2 + 0.01), z0 + 0.12), (0.1, 0.03, 0.06), mi=AMBL)         # side repeater
    # grille with bars in body colour, bumper, number-plate-free recess, sun visor
    mb.box((XF + 0.012, 0.0, z0 + 0.62), (0.03, W - 0.62, 0.66), mi=TRIM)
    for k in range(5):
        mb.box((XF + 0.035, 0.0, z0 + 0.36 + k * 0.13), (0.03, W - 0.68, 0.045), mi=PAINT)
    mb.box((XF + 0.1, 0.0, z0 - 0.2), (0.3, W + 0.02, 0.42), mi=CHAS)
    mb.box((XF + 0.26, 0.0, z0 - 0.38), (0.06, 1.2, 0.08), mi=CHAS)                       # tow pin plate
    mb.box((XF - 0.3, 0.0, zt + 0.02), (0.38, W - 0.1, 0.05), mi=PAINT)
    mb.box((XR + 0.9, 0.0, zt + 0.05), (0.7, 0.7, 0.08), mi=TRIM)                         # roof hatch
    for s in (-1, 1):
        mb.cyl((XR + 0.3, s * 0.78, zt), 0.09, 0.15, 8, mi=BEAC)                            # amber beacons
    return XR, zt


def hv_mudguard(mb, ax, r, y0, y1, a0=15.0, a1=165.0, n=6):
    ang = np.radians(np.linspace(a0, a1, n))
    pts = [(ax + (r + 0.1) * math.cos(a), (r + 0.1) * math.sin(a) + r) for a in ang]
    for (xa, za), (xb, zb) in zip(pts[:-1], pts[1:]):
        mb.beam((xa, (y0 + y1) / 2, za), (xb, (y0 + y1) / 2, zb), abs(y1 - y0), TRIM, 0.04)


def hv_chassis(mb, x0, x1, axles, r, XR):
    """Ladder frame, fuel tank, battery box, side guards, exhaust stack, rear under-run bar, lamps, mud flaps."""
    for s in (-1, 1):
        mb.box(((x0 + x1) / 2, s * 0.44, 1.0), (x1 - x0, 0.09, 0.28), mi=CHAS)
    for x in np.linspace(x0 + 0.2, x1 - 0.3, 6):
        mb.box((x, 0.0, 1.0), (0.1, 0.8, 0.2), mi=CHAS)
    ax_f = axles[0]; ax_r = axles[1]
    xm0 = ax_r + r + 0.25; xm1 = ax_f - r - 0.25                      # free length between the axle groups
    mb.lathe((xm1 - 0.75, -0.9, 0.85), [(0.3, -0.55), (0.3, 0.55)], 14, ALU, axis='x', cap0=True, cap1=True)
    for xx in (xm1 - 1.1, xm1 - 0.4):
        mb.box((xx, -0.9, 0.85), (0.05, 0.64, 0.64), mi=CHAS)                     # tank straps
    mb.box((xm1 - 0.6, 0.92, 0.85), (0.8, 0.5, 0.5), mi=CHAS)                     # battery / tool box
    mb.box((xm1 - 1.25, 0.9, 0.78), (0.35, 0.35, 0.4), mi=ALU)                    # air tank / AdBlue
    for s in (-1, 1):
        for zz in (0.6, 0.88):
            mb.box(((xm0 + xm1 - 1.4) / 2, s * 1.17, zz), (xm1 - 1.4 - xm0, 0.04, 0.1), mi=CHAS)
    mb.lathe((XR - 0.18, 1.0, 1.2), [(0.08, 0.0), (0.08, 2.45)], 10, ALU, axis='z', cap1=True)   # exhaust stack
    mb.lathe((XR - 0.18, 1.0, 3.6), [(0.1, 0.0), (0.1, 0.06)], 10, CHAS, axis='z', cap1=True)
    # rear: under-run bar, lamp clusters, mud flaps
    mb.box((x0 - 0.12, 0.0, 0.55), (0.14, 2.3, 0.16), mi=CHAS)
    for s in (-1, 1):
        mb.beam((x0 + 0.05, s * 0.44, 0.95), (x0 - 0.1, s * 0.44, 0.58), 0.08, CHAS)
        mb.box((x0 - 0.1, s * 0.96, 0.86), (0.05, 0.36, 0.15), mi=TAIL)
        mb.box((x0 - 0.1, s * 1.18, 0.86), (0.05, 0.1, 0.15), mi=AMBL)
        mb.box((x0 - 0.02, s * 0.96, 0.86), (0.12, 0.5, 0.22), mi=CHAS)
        mb.box((axles[-1] - r - 0.28, s * 1.0, 0.5), (0.02, 0.55, 0.62), mi=TRIM)
        mb.box((x0 + 0.02, s * 1.0, 0.5), (0.02, 0.55, 0.62), mi=TRIM)


def tipper_mesh(M):
    """Rigid 6x4 tipper (~9.3 m), forward = +X, ground at z = 0: cab-over cab, ladder frame, ribbed steel body
    with tailgate, loaded with fill; wheels are separate axle objects."""
    mb = MB()
    r = 0.53
    axles = (3.3, -1.3, -2.72)
    XR, zt = hv_cab(mb, 4.6)
    hv_chassis(mb, -4.45, 4.5, axles, r, XR)
    hv_mudguard(mb, axles[0], r, 0.85, 1.25)
    hv_mudguard(mb, axles[0], r, -1.25, -0.85)
    for s in (-1, 1):                                                       # flat guards over the tandem
        mb.box(((axles[1] + axles[2]) / 2, s * 1.0, 1.2), (2.9, 0.55, 0.04), mi=TRIM)
    x0, x1, W, zf, zt2 = -4.5, 2.15, 2.5, 1.42, 2.88
    L = x1 - x0; xc = (x0 + x1) / 2
    mb.box((xc + 0.1, 0.0, 1.27), (L - 0.3, 1.0, 0.16), mi=CHAS)                 # subframe
    mb.box((xc, 0.0, zf), (L, W, 0.12), mi=BODY)                               # floor
    for s in (-1, 1):
        mb.box((xc, s * (W / 2 - 0.03), (zf + zt2) / 2), (L, 0.06, zt2 - zf), mi=BODY)
        mb.box((xc, s * (W / 2), zt2), (L + 0.04, 0.14, 0.12), mi=BODY)       # top rail
        mb.box((xc, s * (W / 2 + 0.01), zf + 0.02), (L, 0.12, 0.18), mi=BODY)  # bottom rail
        mb.box((xc, s * (W / 2 + 0.03), zf + 0.78), (L, 0.06, 0.07), mi=BODY)  # mid rail
        for x in np.linspace(x0 + 0.25, x1 - 0.25, 9):
            mb.box((x, s * (W / 2 + 0.035), (zf + zt2) / 2), (0.09, 0.07, zt2 - zf - 0.04), mi=BODY)
    mb.box((x1 - 0.04, 0.0, (zf + zt2 + 0.4) / 2), (0.1, W, zt2 + 0.4 - zf), mi=BODY)      # headboard
    for zz in (zf + 0.5, zf + 1.1):
        mb.box((x1 + 0.03, 0.0, zz), (0.06, W - 0.1, 0.1), mi=BODY)
    mb.box((x1 + 0.2, 0.0, zt2 + 0.37), (0.42, W - 0.2, 0.06), mi=BODY)                    # cab-guard lip
    mb.lathe((x1 + 0.12, 0.0, 1.1), [(0.11, 0.0), (0.11, 0.9)], 10, ALU, axis='z', cap1=True)  # hoist ram
    # tailgate with ribs, edge posts, top hinge
    mb.box((x0 - 0.03, 0.0, (zf + zt2) / 2), (0.07, W - 0.04, zt2 - zf - 0.04), mi=BODY)
    for zz in (zf + 0.25, (zf + zt2) / 2, zt2 - 0.18):
        mb.box((x0 - 0.09, 0.0, zz), (0.06, W - 0.12, 0.1), mi=BODY)
    for s in (-1, 1):
        mb.box((x0 - 0.09, s * (W / 2 - 0.06), (zf + zt2) / 2), (0.09, 0.1, zt2 - zf), mi=BODY)
        mb.box((x0 - 0.12, s * (W / 2 - 0.25), zf + 0.15), (0.08, 0.12, 0.2), mi=CHAS)   # gate locks
    mb.beam((x0 - 0.05, -W / 2, zt2 + 0.05), (x0 - 0.05, W / 2, zt2 + 0.05), 0.12, CHAS)
    # load of fill heaped in the body (open grid surface)
    nx, ny = 16, 7
    xs = np.linspace(x0 + 0.1, x1 - 0.12, nx); ys = np.linspace(-W / 2 + 0.08, W / 2 - 0.08, ny)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    u = (X - (x0 + x1) / 2 + 0.3) / (L / 2); v = Y / (W / 2)
    Z = zt2 - 0.12 + 0.5 * np.clip(1 - np.abs(u) ** 1.7, 0, 1) * np.clip(1 - np.abs(v) ** 2.4, 0, 1) \
        + 0.06 * np.sin(X * 3.1 + Y * 2.3) * np.sin(Y * 4.0 - X * 1.3)
    V = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    F = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(nx - 1) for j in range(ny - 1)]
    mb._add(V, F, LOAD, True)
    return bake_mesh(mb, 'tipper', hv_mats(M), bevel=0.025, angle=40)


def mixer_mesh(M):
    """8 m3 truck mixer chassis + cab + water tank, drum pedestal, rear frame with rollers, hopper, chute and
    ladder. The drum itself is a separate spinning object (mixer_drum_mesh)."""
    mb = MB()
    r = 0.53
    axles = (3.3, -1.3, -2.72)
    XR, zt = hv_cab(mb, 4.6)
    hv_chassis(mb, -4.3, 4.5, axles, r, XR)
    hv_mudguard(mb, axles[0], r, 0.85, 1.25)
    hv_mudguard(mb, axles[0], r, -1.25, -0.85)
    for s in (-1, 1):
        mb.box(((axles[1] + axles[2]) / 2, s * 1.0, 1.2), (2.9, 0.55, 0.04), mi=TRIM)
    mb.box((-1.0, 0.0, 1.25), (6.4, 1.05, 0.14), mi=CHAS)                         # subframe
    mb.lathe((XR - 0.55, 0.0, 1.85), [(0.38, -0.85), (0.38, 0.85)], 16, PAINT, axis='y', cap0=True, cap1=True)
    for s in (-1, 1):                                                            # water tank straps
        mb.beam((XR - 0.55, s * 0.5, 1.3), (XR - 0.55, s * 0.5, 2.25), 0.06, CHAS)
    # front pedestal (gearbox end)
    mb.box((0.95, 0.0, 1.75), (0.35, 1.1, 1.0), mi=PAINT)
    mb.box((0.95, 0.0, 2.3), (0.45, 0.7, 0.2), mi=CHAS)
    # rear frame with rollers
    for s in (-1, 1):
        mb.beam((-2.9, s * 0.46, 1.3), (-2.95, s * 0.85, 2.45), 0.16, PAINT)
        mb.lathe((-2.95, s * 0.72, 2.42), [(0.14, -0.08), (0.14, 0.08)], 10, CHAS, axis='x', cap0=True, cap1=True)
    mb.beam((-2.95, -0.85, 2.0), (-2.95, 0.85, 2.0), 0.12, PAINT)
    # hopper (funnel) and chute at the raised rear opening
    mb.lathe((-3.95, 0.0, 3.3), [(0.22, -0.35), (0.34, 0.0), (0.72, 0.5), (0.74, 0.56)], 14, BODY, axis='z')
    mb.beam((-3.75, 0.0, 2.9), (-4.6, 0.0, 2.5), 0.42, BODY, 0.06)
    for s in (-1, 1):
        mb.beam((-3.75, s * 0.21, 2.92), (-4.6, s * 0.21, 2.52), 0.05, BODY, 0.18)
        mb.beam((-3.5, s * 0.6, 1.2), (-3.8, s * 0.6, 3.25), 0.12, PAINT)          # hopper frame
    # ladder + platform at the rear left
    for yy in (-0.95, -0.55):
        mb.beam((-4.25, yy, 0.45), (-3.85, yy, 3.6), 0.05, ALU)
    for k in range(9):
        t_ = k / 8.0
        mb.beam((-4.25 + 0.4 * t_, -0.95, 0.45 + 3.15 * t_), (-4.25 + 0.4 * t_, -0.55, 0.45 + 3.15 * t_), 0.035, ALU)
    mb.box((-3.6, -0.75, 3.65), (0.6, 0.5, 0.05), mi=ALU)
    return bake_mesh(mb, 'mixer', hv_mats(M), bevel=0.025, angle=40)


def mixer_drum_mesh(M):
    """Drum along local X (opening at -X), smooth body with two raised helical bands so the turning reads."""
    mb = MB()
    prof = [(0.34, -2.75), (0.5, -2.6), (0.66, -2.42), (1.0, -1.9), (1.19, -1.25), (1.23, -0.3), (1.2, 0.5),
            (1.08, 1.05), (0.78, 1.5), (0.36, 1.75)]
    mb.lathe((0, 0, 0), prof, 28, 0, axis='x', cap1=True)
    mb.lathe((0, 0, 0), [(0.34, -2.75), (0.25, -2.55)], 28, 2, axis='x', cap1=True)     # dark mouth
    pa = np.array([a for _, a in prof]); pr = np.array([rr for rr, _ in prof])
    for k in range(2):
        us = np.linspace(-2.3, 1.3, 64)
        ph = k * math.pi + TAU * 1.7 * (us - us[0]) / (us[-1] - us[0])
        rr = np.interp(us, pa, pr)
        inner = np.stack([us, (rr - 0.01) * np.cos(ph), (rr - 0.01) * np.sin(ph)], 1)
        outer = np.stack([us, (rr + 0.07) * np.cos(ph), (rr + 0.07) * np.sin(ph)], 1)
        side = np.stack([us + 0.12, (rr + 0.07) * np.cos(ph), (rr + 0.07) * np.sin(ph)], 1)
        n = len(us)
        V = np.vstack([inner, outer, side])
        F = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
        F += [(n + i, n + i + 1, 2 * n + i + 1, 2 * n + i) for i in range(n - 1)]
        mb._add(V, F, 1)
    mb.lathe((0, 0, 0), [(1.24, -0.95), (1.29, -0.92), (1.29, -0.72), (1.24, -0.69)], 28, 2, axis='x')
    return bake_mesh(mb, 'mixer_drum', [M['drum'], M['crane_yel'], M['chassis']], bevel=0.0)


def light_vehicle_mesh(M, kind):
    """Double-cab pickup or a large SUV, 5.3 m, forward = +X, wheels in the mesh (parked)."""
    mb = MB()
    r = 0.39; xf, xr = 1.5, -1.55; zb = 0.44
    mats = [M['vpaint'], M['trim'], M['glass'], M['tyre_v'], M['rim'], M['lens'], M['tail'], M['lens_amb'],
            M['chassis'], M['galv']]
    P_, TR, GL, TY, RM, LE, TL, AM, CH, AL = range(10)

    def arch(xc, R=0.47, zc=r):
        a1 = math.asin(np.clip((zb - zc) / R, -1, 1))
        return [(xc + R * math.cos(a), zc + R * math.sin(a)) for a in np.linspace(math.pi - a1, a1, 9)]
    prof = [(-2.6, zb)] + arch(xr) + arch(xf) + [(2.5, zb), (2.64, 0.6), (2.65, 0.92), (2.35, 1.04), (0.95, 1.12)]
    if kind == 'pickup':
        prof += [(-0.78, 1.13), (-0.78, 0.84), (-2.58, 0.84), (-2.66, 0.78), (-2.66, 0.52)]
    else:
        prof += [(-2.6, 1.13), (-2.67, 1.02), (-2.67, 0.52)]
    mb.prism(prof, -0.92, 0.92, P_)
    mb.box((0.0, 0.0, 0.36), (4.3, 1.5, 0.18), mi=CH)                                # underbody
    if kind == 'pickup':
        gh = [(-0.8, 1.12), (0.95, 1.12), (0.2, 1.74), (-0.68, 1.77), (-0.8, 1.7)]
    else:
        gh = [(-2.62, 1.12), (0.95, 1.12), (0.2, 1.77), (-2.42, 1.8), (-2.62, 1.7)]
    mb.prism(gh, -0.85, 0.85, P_)
    # glass
    p0 = np.array([0.95, 0.0, 1.12]); p1 = np.array([0.2, 0.0, gh[2][1]])
    d = p1 - p0; nrm = np.array([d[2], 0.0, -d[0]]); nrm /= np.linalg.norm(nrm)
    a = p0 + d * 0.07 + nrm * 0.012; b = p0 + d * 0.93 + nrm * 0.012
    mb.quad([a + (0, -0.74, 0), a + (0, 0.74, 0), b + (0, 0.74, 0), b + (0, -0.74, 0)], GL)
    zt_ = gh[2][1] - 0.06
    for s in (-1, 1):
        y = s * 0.862
        mb.quad([(-0.02, y, 1.2), (0.8, y, 1.2), (0.28, y, zt_), (-0.02, y, zt_)], GL)
        if kind == 'pickup':
            mb.quad([(-0.7, y, 1.2), (-0.12, y, 1.2), (-0.12, y, zt_), (-0.66, y, zt_)], GL)
        else:
            mb.quad([(-1.2, y, 1.2), (-0.12, y, 1.2), (-0.12, y, zt_), (-1.2, y, zt_)], GL)
            mb.quad([(-2.5, y, 1.22), (-1.3, y, 1.22), (-1.3, y, zt_), (-2.42, y, zt_)], GL)
            mb.box((-0.9, s * 0.7, gh[3][1] + 0.05), (2.6, 0.05, 0.05), mi=AL)            # roof rails
        mb.box((0.82, s * 1.0, 1.18), (0.12, 0.18, 0.14), mi=TR)                          # mirrors
        mb.box((2.63, s * 0.67, 0.9), (0.06, 0.34, 0.12), mi=LE)                          # headlamps
        mb.box((2.62, s * 0.86, 0.9), (0.06, 0.06, 0.1), mi=AM)
        mb.box((-2.68, s * 0.8, 0.92), (0.04, 0.14, 0.28), mi=TL)                         # tail lamps
        mb.box((-0.06, s * 0.93, 0.85), (0.02, 0.012, 0.75), mi=TR)                       # door shut line
        mb.box((0.55, s * 0.935, 0.98), (0.14, 0.02, 0.03), mi=TR)                        # door handles
        mb.box((-0.5, s * 0.935, 0.98), (0.14, 0.02, 0.03), mi=TR)
        mb.box((0.0, s * 0.95, 0.42), (2.0, 0.08, 0.06), mi=TR)                           # side step
        for xc in (xf, xr):                                                               # arch flares
            for a0, a1_ in ((20, 60), (60, 120), (120, 160)):
                pa = (xc + 0.5 * math.cos(math.radians(a0)), r + 0.5 * math.sin(math.radians(a0)))
                pb = (xc + 0.5 * math.cos(math.radians(a1_)), r + 0.5 * math.sin(math.radians(a1_)))
                mb.beam((pa[0], s * 0.92, pa[1]), (pb[0], s * 0.92, pb[1]), 0.06, TR, 0.07)
    if kind == 'pickup':
        mb.quad([(-0.805, -0.6, 1.24), (-0.805, 0.6, 1.24), (-0.805, 0.6, 1.64), (-0.805, -0.6, 1.64)], GL)
        mb.box((-1.7, 0.0, 0.85), (1.76, 1.72, 0.02), mi=TR)                            # bed liner
        for s in (-1, 1):
            mb.box((-1.7, s * 0.89, 0.99), (1.8, 0.06, 0.3), mi=P_)
        mb.box((-2.63, 0.0, 0.99), (0.06, 1.84, 0.3), mi=P_)
        for s in (-1, 1):                                                               # headache rack
            mb.beam((-0.86, s * 0.78, 1.12), (-0.86, s * 0.78, 1.82), 0.05, AL)
        mb.beam((-0.86, -0.78, 1.82), (-0.86, 0.78, 1.82), 0.05, AL)
        mb.box((-0.86, 0.0, 1.87), (0.14, 0.9, 0.07), mi=AM)                             # beacon bar
        mb.box((-1.4, 0.3, 0.98), (0.6, 0.45, 0.25), mi=TR)                              # tool box in the bed
    else:
        mb.quad([(-2.632, -0.64, 1.24), (-2.632, 0.64, 1.24), (-2.632, 0.64, 1.66), (-2.632, -0.64, 1.66)], GL)
        mb.lathe((-2.68, 0.0, 1.0), [(0.36, 0.0), (0.36, -0.22)], 14, TY, axis='x', cap1=True)   # rear spare
    mb.box((2.66, 0.0, 0.8), (0.04, 1.0, 0.24), mi=TR)                                  # grille
    mb.box((2.62, 0.0, 0.55), (0.16, 1.9, 0.18), mi=TR)                                 # bumpers
    mb.box((-2.66, 0.0, 0.55), (0.14, 1.9, 0.16), mi=TR)
    # wheels (static, parked)
    sub = MB()
    for xc in (xf, xr):
        for s in (-1, 1):
            wheel(sub, (xc, s * 0.79, r), r, 0.27, s, False, n=16, holes=5)
    remap = {TYRE: TY, RIM: RM, TRIM: TR}
    sub.mi = [remap.get(m_, m_) for m_ in sub.mi]
    mb.merge(sub)
    return bake_mesh(mb, 'lv_' + kind, mats, bevel=0.03, angle=40)


def genset_mesh(M):
    """Canopied diesel generator on its fuel-tank base: louvred doors, radiator grille, exhaust, lifting eye."""
    mb = MB()
    mats = [M['ppaint'], M['trim'], M['chassis'], M['galv'], M['glass']]
    P_, TR, CH, AL, GL = range(5)
    L, W, H, zb = 4.2, 1.6, 1.7, 0.4
    mb.box((0, 0, zb / 2), (L + 0.2, W + 0.14, zb), mi=CH)
    for x in (-0.8, 0.8):
        for s in (-1, 1):
            mb.box((x, s * (W + 0.14) / 2, 0.14), (0.4, 0.02, 0.14), mi=TR)
    mb.box((0, 0, zb + H / 2), (L, W, H), mi=P_)
    mb.box((0, 0, zb + H + 0.03), (L + 0.05, W + 0.05, 0.06), mi=P_)
    for s in (-1, 1):
        y = s * (W / 2)
        for xc in (-1.3, 0.0, 1.3):
            mb.box((xc, y + s * 0.012, zb + 0.82), (1.18, 0.02, 1.45), mi=P_)
            for dx in (-0.6, 0.6):
                mb.box((xc + dx, y + s * 0.008, zb + 0.82), (0.03, 0.012, 1.5), mi=TR)
            mb.box((xc, y + s * 0.026, zb + 1.18), (0.85, 0.01, 0.5), mi=TR)
            for k in range(5):
                mb.box((xc, y + s * 0.034, zb + 0.98 + k * 0.1), (0.85, 0.014, 0.035), mi=P_)
            mb.box((xc + 0.45, y + s * 0.04, zb + 0.75), (0.04, 0.03, 0.16), mi=TR)
    mb.box((L / 2 + 0.012, 0, zb + H / 2), (0.02, W - 0.24, H - 0.3), mi=TR)
    for k in range(9):
        mb.box((L / 2 + 0.03, 0, zb + 0.3 + k * 0.13), (0.02, W - 0.3, 0.04), mi=P_)
    mb.box((-L / 2 - 0.012, 0, zb + 1.1), (0.02, 0.42, 0.3), mi=GL)
    mb.box((-L / 2 - 0.012, 0, zb + 0.7), (0.02, 0.9, 1.3), mi=P_)
    mb.lathe((L / 2 - 0.8, 0.35, zb + H), [(0.1, 0.0), (0.1, 0.6)], 10, AL, axis='z', cap1=True)
    mb.lathe((L / 2 - 0.8, 0.35, zb + H + 0.62), [(0.15, 0.0), (0.15, 0.04)], 10, CH, axis='z', cap0=True, cap1=True)
    mb.box((0, 0, zb + H + 0.16), (0.36, 0.08, 0.22), mi=AL)
    mb.lathe((-1.6, -(W + 0.14) / 2, 0.3), [(0.06, 0.0), (0.06, -0.06)], 8, TR, axis='y', cap1=True)
    return bake_mesh(mb, 'genset', mats, bevel=0.03, angle=40)


def toilet_mesh(M):
    """Portable toilet: moulded box on a skid, light roof, door with recess lines and a vent strip, vent pipe."""
    mb = MB()
    mats = [M['ppaint'], M['trim'], M['cabin'], M['chassis']]
    P_, TR, RF, CH = range(4)
    mb.box((0, 0, 0.06), (1.24, 1.24, 0.12), mi=CH)
    mb.box((0, 0, 1.12), (1.14, 1.14, 2.0), mi=P_)
    mb.box((0, 0, 2.17), (1.24, 1.24, 0.1), mi=RF)
    mb.box((0, 0, 2.25), (0.9, 0.9, 0.06), mi=RF)
    mb.lathe((-0.38, -0.38, 2.2), [(0.05, 0.0), (0.05, 0.32)], 8, TR, axis='z', cap1=True)
    mb.box((0.585, 0, 1.05), (0.02, 0.84, 1.86), mi=P_)
    for dy in (-0.43, 0.43):
        mb.box((0.582, dy, 1.05), (0.012, 0.02, 1.9), mi=TR)
    mb.box((0.6, 0, 1.92), (0.01, 0.62, 0.14), mi=TR)
    mb.box((0.61, 0.3, 1.05), (0.03, 0.05, 0.14), mi=TR)
    for s in (-1, 1):
        for x in (-0.57, 0.57):
            mb.box((x, s * 0.57, 1.12), (0.05, 0.05, 2.0), mi=P_)
        mb.box((0.0, s * 0.575, 1.95), (0.5, 0.012, 0.1), mi=TR)
    return bake_mesh(mb, 'toilet', mats, bevel=0.02, angle=40)


def skip_mesh(M):
    """Tapered open skip with lifting lugs, top rim and a heap of rubble/offcuts."""
    mb = MB()
    mats = [M['ppaint'], M['chassis'], M['load'], M['timber'], M['rebar']]
    P_, CH, LD, TM, RB = range(5)
    prof = [(-1.45, 0.08), (1.45, 0.08), (2.25, 1.55), (-2.25, 1.55)]
    mb.prism(prof, -0.92, 0.92, P_)
    for s in (-1, 1):
        mb.box((0, s * 0.94, 1.55), (4.55, 0.08, 0.1), mi=P_)
        mb.box((0, s * 0.94, 0.85), (3.6, 0.06, 0.1), mi=P_)
        for x in (-0.8, 0.0, 0.8):
            mb.box((x, s * 0.94, 0.82), (0.08, 0.06, 1.45), mi=P_)
        for x in (-1.2, 1.2):
            mb.lathe((x, s * 0.98, 1.2), [(0.09, 0.0), (0.09, s * 0.12)], 8, CH, axis='y', cap1=True)
    for x in (-2.2, 2.2):
        mb.box((x, 0, 1.55), (0.1, 1.9, 0.1), mi=P_)
    for x in (-0.9, 0.9):
        mb.box((x, 0, 0.04), (0.16, 1.8, 0.08), mi=CH)
    nx, ny = 12, 6
    X, Y = np.meshgrid(np.linspace(-2.1, 2.1, nx), np.linspace(-0.85, 0.85, ny), indexing='ij')
    Z = 1.4 + 0.35 * np.clip(1 - np.abs(X / 2.1) ** 2, 0, 1) * np.clip(1 - np.abs(Y / 0.85) ** 2, 0, 1) \
        + 0.08 * np.sin(X * 5.0) * np.cos(Y * 6.0)
    V = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1)
    F = [(i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1) for i in range(nx - 1) for j in range(ny - 1)]
    mb._add(V, F, LD, True)
    for k in range(5):
        mb.box((-1.4 + 0.65 * k, 0.15 * ((k % 3) - 1), 1.68), (1.6, 0.1, 0.05), rz=0.4 * k, mi=TM)
    for k in range(3):
        mb.beam((-1.5 + k * 0.4, -0.6, 1.62), (1.2 + k * 0.2, 0.5, 1.7), 0.03, RB)
    return bake_mesh(mb, 'skip', mats, bevel=0.025, angle=40)


def light_tower_mesh(M, on):
    """Lighting tower trailer: canopy with vents, drawbar, road wheels, outrigger jacks, mast and four lamps."""
    mb = MB()
    mats = [M['ppaint'], M['crane_grey'], M['trim'], M['tyre_v'], M['rim'], M['lamp'] if on else M['glass'],
            M['chassis'], M['galv']]
    P_, GR, TR, TY, RM, LP, CH, AL = range(8)
    mb.box((0, 0, 0.62), (2.9, 1.4, 0.18), mi=CH)
    mb.box((0, 0, 1.12), (2.6, 1.36, 0.85), mi=P_)
    mb.box((0, 0, 1.57), (2.64, 1.4, 0.05), mi=P_)
    for s in (-1, 1):
        mb.box((0.5, s * 0.69, 1.12), (0.8, 0.01, 0.5), mi=TR)
        for k in range(4):
            mb.box((0.5, s * 0.697, 0.94 + k * 0.12), (0.8, 0.012, 0.035), mi=P_)
        mb.box((-0.6, s * 0.685, 1.12), (0.03, 0.01, 0.8), mi=TR)
    for s in (-1, 1):                                                              # drawbar A-frame
        mb.beam((1.3, s * 0.55, 0.6), (2.6, 0.0, 0.5), 0.08, CH)
    mb.lathe((2.65, 0.0, 0.5), [(0.06, 0.0), (0.06, 0.12)], 8, AL, axis='x', cap1=True)
    mb.beam((2.2, 0.0, 0.6), (2.2, 0.0, 0.12), 0.06, AL)
    mb.lathe((2.2, 0.0, 0.1), [(0.1, -0.04), (0.1, 0.04)], 8, TY, axis='y', cap0=True, cap1=True)
    sub = MB()
    for s in (-1, 1):
        wheel(sub, (-0.2, s * 0.86, 0.34), 0.34, 0.2, s, False, n=14, holes=4)
        mb.box((-0.2, s * 0.86, 0.75), (0.85, 0.26, 0.03), mi=TR)
    remap = {TYRE: TY, RIM: RM, TRIM: TR}
    sub.mi = [remap.get(m_, m_) for m_ in sub.mi]
    mb.merge(sub)
    for o in (-1.35, 1.35):                                                        # outrigger jacks
        for q in (-1, 1):
            mb.beam((o, q * 0.55, 0.62), (o, q * 1.35, 0.62), 0.08, GR)
            mb.beam((o, q * 1.35, 0.62), (o, q * 1.35, 0.06), 0.07, GR)
            mb.box((o, q * 1.35, 0.03), (0.22, 0.22, 0.05), mi=CH)
    mb.beam((-0.9, 0.0, 1.55), (-0.9, 0.0, 9.2), 0.16, GR)
    mb.beam((-0.9, 0.0, 1.55), (-0.9, 0.0, 6.0), 0.22, GR)
    mb.beam((-0.9, -0.8, 9.25), (-0.9, 0.8, 9.25), 0.1, GR)
    for k in range(4):
        o = -0.75 + 0.5 * k
        mb.box((-0.9, o, 9.55), (0.24, 0.42, 0.36), mi=TR)
        mb.box((-0.77, o, 9.55), (0.02, 0.36, 0.3), mi=LP)
    return bake_mesh(mb, 'lighttower_on' if on else 'lighttower', mats, bevel=0.02, angle=40)


def portacabin_mesh(M, screen=False):
    """6 x 2.5 m site cabin: steel corner frame, corrugated walls, two framed windows with bars, door, a split
    AC outdoor unit on the wall and its indoor head, roof edge. Front (windows, door) faces -Y."""
    mb = MB()
    mats = [M['corr'], M['chassis'], M['glass'], M['trim'], M['cabin'], M['screen'] if screen else M['glass']]
    P_, FR, GL, TR, WH, SC = range(6)
    L, W, H = 6.0, 2.5, 2.7
    mb.box((0, 0, H / 2 + 0.05), (L - 0.12, W - 0.12, H - 0.2), mi=P_)
    for x in (-L / 2 + 0.07, L / 2 - 0.07):
        for y in (-W / 2 + 0.07, W / 2 - 0.07):
            mb.box((x, y, H / 2), (0.14, 0.14, H), mi=FR)
    for y in (-W / 2 + 0.07, W / 2 - 0.07):
        mb.box((0, y, 0.08), (L, 0.14, 0.16), mi=FR)
        mb.box((0, y, H - 0.08), (L, 0.14, 0.16), mi=FR)
    for x in (-L / 2 + 0.07, L / 2 - 0.07):
        mb.box((x, 0, H - 0.08), (0.14, W, 0.16), mi=FR)
    mb.box((0, 0, H + 0.02), (L + 0.04, W + 0.04, 0.05), mi=FR)
    y = -W / 2 + 0.06
    for k, xc in enumerate((-1.6, 0.3)):
        mb.box((xc, y - 0.01, 1.6), (1.25, 0.03, 1.0), mi=WH)
        mb.box((xc, y - 0.03, 1.6), (1.12, 0.02, 0.88), mi=SC if (screen and k == 0) else GL)
        for dx in (-0.3, 0.0, 0.3):
            mb.box((xc + dx, y - 0.05, 1.6), (0.025, 0.02, 0.9), mi=TR)
    mb.box((1.95, y - 0.015, 1.12), (0.92, 0.03, 2.02), mi=WH)
    mb.box((1.65, y - 0.04, 1.1), (0.05, 0.03, 0.18), mi=TR)
    mb.box((1.95, y - 0.035, 1.75), (0.5, 0.02, 0.35), mi=GL)
    mb.box((-0.65, y - 0.17, 0.75), (0.8, 0.3, 0.6), mi=WH)                       # split AC outdoor unit
    mb.lathe((-0.75, y - 0.33, 0.75), [(0.22, 0.0), (0.2, 0.01)], 14, TR, axis='y', cap1=True)
    mb.beam((-0.3, y - 0.05, 1.05), (-0.3, y - 0.05, 2.35), 0.05, WH)
    mb.box((-0.65, y - 0.1, 2.35), (0.85, 0.16, 0.24), mi=WH)
    mb.box((1.95, y - 0.35, 0.1), (1.0, 0.6, 0.2), mi=FR)                         # step
    return bake_mesh(mb, 'portacabin_s' if screen else 'portacabin', mats, bevel=0.02, angle=40)


def pallet_meshes(M):
    """Loaded pallets: shrink-wrapped block (tinted by the object colour), cement bags, concrete blocks."""
    out = {}
    def base(mb, TM):
        for y in (-0.45, 0.0, 0.45):
            mb.box((0, y, 0.05), (1.2, 0.1, 0.1), mi=TM)
        for x in np.linspace(-0.52, 0.52, 7):
            mb.box((x, 0, 0.125), (0.12, 1.0, 0.025), mi=TM)
    mb = MB(); base(mb, 1)
    mb.box((0, 0, 0.55), (1.16, 0.96, 0.8), mi=0)
    mb.box((0, 0, 0.97), (1.08, 0.88, 0.06), mi=0)
    for x in (-0.3, 0.3):                                       # strapping bands over the top
        mb.box((x, 0, 0.55), (0.04, 0.985, 0.84), mi=2)
    out['wrapped'] = bake_mesh(mb, 'pallet_wrapped', [M['wrap'], M['timber'], M['trim']], bevel=0.05, angle=40)
    mb = MB(); base(mb, 1)
    for lv in range(6):
        for i in range(2):
            for j in range(2):
                rz = 0.0 if lv % 2 == 0 else 0.0
                mb.box(((i - 0.5) * 0.58 + 0.01 * ((lv + j) % 3 - 1), (j - 0.5) * 0.48, 0.2 + lv * 0.13),
                       (0.56, 0.44, 0.12), rz=rz, mi=0)
    out['bags'] = bake_mesh(mb, 'pallet_bags', [M['bags'], M['timber']], bevel=0.04, angle=40)
    mb = MB(); base(mb, 1)
    for lv in range(5):
        for i in range(3):
            for j in range(3):
                mb.box(((i - 1) * 0.4, (j - 1) * 0.32, 0.25 + lv * 0.2), (0.39, 0.2, 0.19), rz=0.0, mi=0)
    out['blocks'] = bake_mesh(mb, 'pallet_blocks', [M['blinding'], M['timber']], bevel=0.015, angle=40)
    return out


def plume_mesh():
    rings = []
    us = np.concatenate([np.linspace(2.5, 10, 5), np.linspace(12, 80, 16)])
    n = 14
    for u in us:
        ub = max(u - 3.0, 0.0)
        ry = 1.3 + 0.24 * ub; rz = 0.9 + 0.16 * ub
        cz = rz * 0.55
        a = np.linspace(0, TAU, n, endpoint=False)
        rings.append(np.stack([np.full(n, -u), ry * np.cos(a) + 0.08 * ub, cz + rz * np.sin(a)], 1))
    V = np.vstack(rings)
    F = []
    for i in range(len(us) - 1):
        for j in range(n):
            F.append((i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
    me = bpy.data.meshes.new('plume')
    me.from_pydata([tuple(v) for v in V], [], F)
    me.shade_smooth()
    return me


def chaikin(pts, it=5):
    P = np.asarray(pts, float)
    for _ in range(it):
        Q = np.empty((2 * len(P), 2))
        Pn = np.roll(P, -1, axis=0)
        Q[0::2] = 0.75 * P + 0.25 * Pn
        Q[1::2] = 0.25 * P + 0.75 * Pn
        P = Q
    return P


def haul_loop():
    """Closed loop: westbound...eastbound along the hall on the haul road, turning out of frame to the
    south-east and coming back along a hidden return road 400 m south (behind the laydown)."""
    ctrl = [(-900.0, ROAD_Y), (-300.0, ROAD_Y), (300.0, ROAD_Y), (640.0, ROAD_Y), (760.0, -120.0), (800.0, -330.0),
            (700.0, -460.0), (200.0, -470.0), (-600.0, -470.0), (-1000.0, -400.0), (-1080.0, -200.0),
            (-1020.0, -70.0)]
    P = chaikin(ctrl, 5)
    seg = np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1)
    return P, float(seg.sum())


CAB_PAL = [lin(234, 234, 230), lin(214, 208, 194), lin(234, 234, 230), lin(178, 180, 182), lin(200, 178, 140),
           lin(234, 234, 230), lin(194, 112, 50), lin(66, 88, 114), lin(212, 168, 54), lin(226, 226, 222),
           lin(72, 74, 78)]
WHEEL_R = 0.53
TRUCK_AXLES = (3.3, -1.3, -2.72)


def build_trucks(M):
    P, L = haul_loop()
    sp_target = 62.0
    N = int(round(L / sp_target)); sp = L / N
    tm = tipper_mesh(M)
    ax_f = axle_mesh(M, 'axle_front', WHEEL_R, 0.32, 1.03, False)
    ax_r = axle_mesh(M, 'axle_rear', WHEEL_R, 0.29, 0.86, True)
    pm = plume_mesh(); pm.materials.append(M['dust'])
    Q = np.vstack([P, P[:1]])
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    s_cum = np.concatenate([[0], np.cumsum(seg)])

    def at(s):
        s = s % L
        return np.interp(s, s_cum, Q[:, 0]), np.interp(s, s_cum, Q[:, 1])

    def path_s(k, f):
        s = k * sp + (f - 1) / NF * sp
        return s + 18.0 * math.sin(TAU * 4 * s / L) + 6.0 * math.sin(TAU * 9 * s / L + 1.0)

    nplume = 0
    for k in range(N):
        # One fleet livery for every tipper on the loop. The loop is a conveyor: truck k at frame 301 stands
        # exactly where truck k+1 stood at frame 1, so any per-k paint pops at the seam (orange cab -> white
        # cab, caught on the 2026-12-14 master). White cab, yellow body, like a contractor's own fleet.
        col = CAB_PAL[0]
        body = (1 + 0.5) / 5.0                               # tipper-body palette slot 1 (yellow)
        tr = place(tm, f'truck_{k:02d}', (0.0, 0.0, 0.0), color=col[:3] + (body,))

        def fn(f, k=k):
            s = path_s(k, f)
            x, y = at(s); xf, yf = at(s + 3.0); xb, yb = at(s - 3.0)
            hd = math.atan2(yf - yb, xf - xb)
            zc = float(terrain_h(x, y)); zf = float(terrain_h(xf, yf)); zb = float(terrain_h(xb, yb))
            z = max(zc, 0.5 * (zf + zb)) + 0.06
            return {'location': (float(x), float(y), z), 'rotation_euler': (0.0, -math.atan2(zf - zb, 6.0), hd)}
        tr.rotation_mode = 'XYZ'
        bake(tr, fn)
        # wheels roll with the distance driven along the loop: the angle is a function of the shared path
        # parameter, so truck k at frame 301 matches truck k+1 at frame 1 exactly (seamless)
        for j, (ax, me) in enumerate(zip(TRUCK_AXLES, (ax_f, ax_r, ax_r))):
            wo = place(me, f'truck_{k:02d}_ax{j}', (ax, 0.0, WHEEL_R), parent=tr)
            wo.rotation_mode = 'XYZ'
            bake(wo, lambda f, k=k: {'rotation_euler': (0.0, path_s(k, f) / WHEEL_R, 0.0)})
        # dust plume only where it can be seen: the truck (and its 80 m trail behind it) near the visible road.
        # The return leg and the far turn are out of frame; their shells only cost transparent bounces.
        vis = False
        for f in KEYF:
            x, y, _ = fn(float(f))['location']
            if -175.0 < x < 900.0 and y > -280.0:
                vis = True
        if vis:
            pl = bpy.data.objects.new(f'plume_{k:02d}', pm)
            pl.parent = tr
            pl.visible_shadow = False
            link(pl)
            nplume += 1
    print(f'plumes on {nplume} trucks in view', flush=True)
    print(f'haul loop {L:.0f} m, {N} trucks, {sp:.1f} m spacing = {sp / 10 * 3.6:.0f} km/h', flush=True)


def mixer_truck(M, VM, name, x, y, rz, phase, cab_col, drum_col):
    ob = place(VM['mixer'], name, (x, y, 0.0), rz, cab_col)
    for j, (ax, me) in enumerate(zip(TRUCK_AXLES, (VM['axf'], VM['axr'], VM['axr']))):
        place(me, f'{name}_ax{j}', (ax, 0.0, WHEEL_R), rz=0.0, parent=ob).rotation_euler = (0.0, 0.7 * j + phase, 0.0)
    do = place(VM['drum'], name + '_drum', (-0.95, 0.0, 2.62), color=drum_col, parent=ob)
    do.rotation_mode = 'XYZ'            # spin about the drum axis first, then the tilt (opening raised at the rear)

    def spin(f):
        return {'rotation_euler': (wph(f) + phase, math.radians(12.0), 0.0)}
    bake(do, spin)


def build_site(M):
    rng = np.random.default_rng(11)
    # v5: real plant models (shared meshes, liveries from the object colour) instead of boxes
    def gz(x, y):
        return float(terrain_h(x, y))
    PL_COL = [lin(214, 170, 52), lin(222, 218, 206), lin(190, 168, 128), lin(196, 110, 48)]
    # light towers (trailer, mast, 4 lamp heads); two are still on from the night shift
    towers = [(-26.0, -9.0, 0.3, True), (-64.0, 86.0, 2.0, False), (6.0, 88.0, 3.0, False), (60.0, -12.0, 0.8, True),
              (130.0, -12.0, 0.4, False), (200.0, 90.0, 2.4, False), (-80.0, -24.0, 1.2, False),
              (270.0, -12.0, 0.2, False)]
    lt = {True: light_tower_mesh(M, True), False: light_tower_mesh(M, False)}
    for k, (x, y, rz, on) in enumerate(towers):
        place(lt[on], f'lighttower_{k}', (x, y, gz(x, y)), rz, PL_COL[(0, 3, 2)[k % 3]])
    # generators
    gm = genset_mesh(M)
    for k, (x, y, rz) in enumerate(((-34.0, -14.0, 0.0), (52.0, -16.0, 0.0), (180.0, 96.0, 0.3))):
        place(gm, f'genset_{k}', (x, y, gz(x, y)), rz, (PL_COL[0], PL_COL[3], PL_COL[1])[k])
    cab = MB()   # 0 cabin, 1 glass, 2 container colours, 3, 4, 5, 6 screen
    pc = {False: portacabin_mesh(M, False), True: portacabin_mesh(M, True)}
    for i in range(7):                          # two-storey site-office row (one screen lit inside)
        x = -40.0 + i * 6.4
        for lvl in range(2 if i < 5 else 1):
            place(pc[(i + lvl) % 3 == 0], f'office_{i}_{lvl}', (x, 122.0, 0.05 + lvl * 2.75), 0.0,
                  (lin(222, 220, 212), lin(210, 204, 190), lin(222, 220, 212))[i % 3])
    def container(x, y, rz, mi):
        cb = MB()                                   # ISO container: corrugated shell, frame, castings, door bars
        cb.box((0, 0, 1.3), (5.98, 2.38, 2.47), mi=mi)
        for xx in (-3.0, 3.0):
            for yy in (-1.19, 1.19):
                cb.box((xx, yy, 1.3), (0.12, 0.12, 2.59), mi=mi)
                for zz in (0.06, 2.53):
                    cb.box((xx, yy, zz), (0.18, 0.16, 0.13), mi=7)
            for zz in (0.06, 2.53):
                cb.box((xx, 0, zz), (0.1, 2.38, 0.12), mi=mi)
        for yy in (-1.19, 1.19):
            for zz in (0.06, 2.53):
                cb.box((0, yy, zz), (5.9, 0.1, 0.12), mi=mi)
        for yy in (-0.95, -0.35, 0.35, 0.95):       # door end (+X): locking bars and the door split
            cb.beam((3.07, yy, 0.15), (3.07, yy, 2.45), 0.04, 7)
        cb.box((3.06, 0.0, 1.3), (0.02, 0.03, 2.4), mi=7)
        cab.merge(cb, (x, y, 0.0), rz)
    for i in range(14):
        x = 20.0 + (i % 7) * 7.0 + rng.normal(0, 0.3); y = 136.0 + (i // 7) * 3.0
        container(x, y, rng.normal(0, 0.02), 2 + i % 4)
    for i in range(10):
        x = 120.0 + i * 6.6 + rng.normal(0, 0.4); y = -74.0 + rng.normal(0, 0.4)
        container(x, y, math.pi / 2 + rng.normal(0, 0.03), 2 + (i * 3) % 4)
    cab.build('containers', [M['cabin'], M['glass'], M['ct_rust'], M['ct_blue'], M['ct_white'], M['ct_sand'], M['screen'], M['chassis']])
    # laydown: steel members stacked on dunnage, rebar bundles, timber
    ly = MB()   # 0 steel, 1 timber, 2 rebar, 3 formwork
    for (x0, y0, L, rows, h) in ((-8.0, -62.0, 14.0, 7, 4), (14.0, -64.0, 12.0, 6, 3), (40.0, -66.0, 16.0, 8, 5),
                                 (60.0, 100.0, 12.0, 6, 4), (96.0, 104.0, 14.0, 7, 3), (230.0, 104.0, 12.0, 5, 4),
                                 (-56.0, -62.0, 10.0, 5, 3)):
        for dx in (-0.35 * L, 0.0, 0.35 * L):
            ly.box((x0 + dx, y0, 0.1), (0.2, rows * 0.55 + 0.6, 0.2), mi=1)
        for lvl in range(h):
            for r_ in range(rows):
                ly.box((x0, y0 - rows * 0.275 + r_ * 0.55 + 0.27, 0.45 + lvl * 0.42), (L, 0.34, 0.4), mi=0)
            ly.box((x0, y0, 0.66 + lvl * 0.42), (0.12, rows * 0.55, 0.06), mi=1)
    for i in range(12):
        x = -20.0 + i * 3.2 + rng.normal(0, 0.3); y = -74.0 + rng.normal(0, 0.5)
        for k in range(2):
            ly.box((x, y, 0.2 + k * 0.34), (0.32, 12.0, 0.32), rz=rng.normal(0, 0.02), mi=2)
    ly.build('laydown', [M['steel'], M['timber'], M['rebar'], M['form']])
    # water-filled barriers along the inside edge of the haul road, survey/edge posts
    br = MB()
    for i, x in enumerate(np.arange(-120.0, 330.0, 2.05)):
        if (i // 30) % 3 == 2:
            continue
        br.box((x, ROAD_Y + 10.2, 0.4), (1.95, 0.48, 0.8), mi=i % 2)
    br.build('barriers', [M['barrier_o'], M['barrier_w']])
    # portable toilets, skips
    tm_ = toilet_mesh(M)
    for k, (x, y) in enumerate(((-46.0, -17.0), (-44.6, -17.0), (90.0, -16.0), (91.4, -16.0))):
        place(tm_, f'toilet_{k}', (x, y, gz(x, y)), -math.pi / 2,
              (lin(64, 92, 128), lin(64, 92, 128), lin(196, 186, 160), lin(64, 92, 128))[k])
    sk = skip_mesh(M)
    for k, (x, y, rz) in enumerate(((-16.0, -20.0, 0.06), (140.0, 96.0, -0.1))):
        place(sk, f'skip_{k}', (x, y, gz(x, y)), rz, (lin(206, 154, 44), lin(192, 104, 44))[k])
    # pallets of materials waiting by the pour line and the generators (own rng: keeps the shrub layout)
    pm_ = pallet_meshes(M)
    rp = np.random.default_rng(57)
    kinds = [('bags', None), ('blocks', None), ('wrapped', lin(66, 100, 148)), ('bags', None), ('blocks', None),
             ('wrapped', lin(160, 166, 172)), ('blocks', None), ('bags', None)]
    pk_i = 0
    for (x0, y0, n, rz0) in ((-31.0, -26.0, 8, 0.0), (-30.5, -28.0, 6, 0.0), (58.0, -22.0, 6, 0.05)):
        for q in range(n):
            kind, colr = kinds[pk_i % len(kinds)]; pk_i += 1
            x = x0 + q * 1.32 + rp.normal(0, 0.05); y = y0 + rp.normal(0, 0.08)
            place(pm_[kind], f'pallet_{pk_i}', (x, y, gz(x, y)), rz0 + rp.normal(0, 0.04),
                  colr if colr else (0.8, 0.8, 0.8, 1.0))
    # elevated work platforms at the steel: scissor lifts and articulated boom lifts with a worker in the basket
    mw = MB()     # 0 yellow, 1 grey, 2 tyre, 3 rim, 4 trim, 5 chassis, 6 galv
    for (x, y, h) in ((30.0, 6.0, 6.5), (54.0, 30.0, 7.2), (78.0, 4.0, 13.5)):
        sl = MB()                                    # slab scissor lift: chassis, wheels, scissor stack, deck, rails
        sl.box((0, 0, 0.45), (2.45, 1.15, 0.5), mi=0)
        sl.box((0, 0, 0.2), (2.2, 0.9, 0.12), mi=5)
        for s_ in (-1, 1):
            sl.box((0.0, s_ * 0.58, 0.45), (1.0, 0.02, 0.3), mi=4)          # side tray vents
            for xw in (-0.85, 0.85):
                wheel(sl, (xw, s_ * 0.5, 0.2), 0.2, 0.14, s_, False, n=12, holes=3)
        nst = max(2, int(round((h - 0.7) / 1.25)))
        dz = (h - 0.7) / nst
        for k in range(nst):
            z0 = 0.7 + k * dz
            for s_ in (-1, 1):
                sl.beam((-1.0, s_ * 0.5, z0), (1.0, s_ * 0.5, z0 + dz), 0.07, 1, 0.12)
                sl.beam((1.0, s_ * 0.5, z0), (-1.0, s_ * 0.5, z0 + dz), 0.07, 1, 0.12)
            sl.beam((0.0, -0.5, z0 + dz / 2), (0.0, 0.5, z0 + dz / 2), 0.06, 1)
        sl.box((0, 0, h + 0.1), (2.6, 1.15, 0.12), mi=0)
        sl.box((0, 0, h + 0.2), (2.5, 1.05, 0.06), mi=1)
        for s_ in (-1, 1):
            for zz in (h + 0.75, h + 1.25):
                sl.box((0, s_ * 0.55, zz), (2.6, 0.04, 0.04), mi=0)
                sl.box((s_ * 1.3, 0, zz), (0.04, 1.1, 0.04), mi=0)
            for xx in (-1.3, -0.43, 0.43, 1.3):
                sl.box((xx, s_ * 0.55, h + 0.75), (0.04, 0.04, 1.05), mi=0)
            sl.box((0, s_ * 0.55, h + 0.33), (2.6, 0.02, 0.15), mi=0)       # toe board
        sl.mi = [{TYRE: 2, RIM: 3, TRIM: 4}.get(m_, m_) for m_ in sl.mi]
        mw.merge(sl, (x, y, 0.0), 0.0)
    for (x, y, rz, top) in ((18.0, 4.0, 0.6, (14.0, 1.0, 7.4)), (96.0, -4.0, 2.4, (96.0, 1.5, 15.0))):
        bl = MB()                                    # articulated boom lift: 4x4 chassis, turntable, booms, basket
        bl.box((0, 0, 0.75), (3.4, 1.9, 0.55), mi=0)
        bl.box((0, 0, 0.42), (3.0, 1.5, 0.2), mi=5)
        for s_ in (-1, 1):
            for xw in (-1.15, 1.15):
                wheel(bl, (xw, s_ * 0.88, 0.45), 0.45, 0.32, s_, False, n=14, holes=5)
        bl.lathe((0.0, 0.0, 1.03), [(0.75, 0.0), (0.75, 0.12)], 16, 1, axis='z', cap1=True)
        bl.box((-0.55, 0.0, 1.55), (1.3, 1.6, 0.9), mi=0)                   # turret with engine cover
        bl.box((-1.15, 0.0, 1.45), (0.35, 1.5, 0.7), mi=5)                  # counterweight
        for k in range(4):
            bl.box((-0.55 + 0.28 * (k - 1.5), 0.81, 1.6), (0.12, 0.02, 0.6), mi=4)
        bl.mi = [{TYRE: 2, RIM: 3, TRIM: 4}.get(m_, m_) for m_ in bl.mi]
        mw.merge(bl, (x, y, 0.0), rz)
        knee = ((x + top[0]) / 2 + 1.0, (y + top[1]) / 2 - 1.0, top[2] * 0.62)
        mw.beam((x, y, 1.7), knee, 0.42, 0, 0.5)
        mw.beam((x + 0.1, y, 2.2), (knee[0] + 0.1, knee[1], knee[2] - 0.4), 0.12, 6)   # lift cylinder
        mw.beam(knee, (top[0], top[1], top[2] - 0.4), 0.34, 0, 0.4)
        mw.beam((top[0], top[1], top[2] - 0.4), (top[0], top[1], top[2] - 0.05), 0.2, 0)  # jib / leveller
        bk = MB()
        bk.box((0, 0, 0.0), (1.8, 0.9, 0.12), mi=1)
        for zz in (0.55, 1.05):
            for s_ in (-1, 1):
                bk.box((0, s_ * 0.45, zz), (1.8, 0.04, 0.04), mi=0)
                bk.box((s_ * 0.9, 0, zz), (0.04, 0.9, 0.04), mi=0)
        for xx in (-0.9, 0.9):
            for s_ in (-1, 1):
                bk.box((xx, s_ * 0.45, 0.55), (0.04, 0.04, 1.05), mi=0)
        bk.box((0, -0.45, 0.2), (1.8, 0.02, 0.2), mi=0)
        bk.box((0.6, -0.47, 0.8), (0.3, 0.05, 0.25), mi=4)                   # control box
        mw.merge(bk, (top[0], top[1], top[2]), rz)
    mo = mw.build('mewps', [M['crane_yel'], M['crane_grey'], M['tyre_v'], M['rim'], M['trim'], M['chassis'], M['galv']])
    add_bevel(mo, 0.015, 1, 40)
    # light vehicles: double-cab pickups and SUVs in real fleet colours (not all white)
    lvm = {'pickup': light_vehicle_mesh(M, 'pickup'), 'suv': light_vehicle_mesh(M, 'suv')}
    for k, (x, y, rz, kind, colr) in enumerate((
            (-52.0, -20.0, 0.2, 'pickup', lin(236, 236, 232)), (-40.0, -21.5, 0.1, 'suv', lin(176, 178, 180)),
            (100.0, -20.0, -0.1, 'pickup', lin(198, 178, 140)), (30.0, 114.0, 1.6, 'pickup', lin(70, 72, 76)),
            (36.0, 114.0, 1.55, 'suv', lin(236, 236, 232)), (-29.0, -22.5, 0.04, 'pickup', lin(62, 82, 108)),
            (107.0, -19.4, -0.06, 'suv', lin(70, 72, 76)), (-45.6, -22.4, 0.16, 'pickup', lin(112, 52, 46)))):
        place(lvm[kind], f'{kind}_{k}', (x, y, gz(x, y)), rz, colr)
    VM = {'mixer': mixer_mesh(M), 'drum': mixer_drum_mesh(M),
          'axf': axle_mesh(M, 'axle_front_m', WHEEL_R, 0.32, 1.03, False),
          'axr': axle_mesh(M, 'axle_rear_m', WHEEL_R, 0.29, 0.86, True)}
    mixer_truck(M, VM, 'mixer_a', -4.0, -9.0, 0.08, 0.0, lin(234, 234, 230), lin(228, 226, 220))
    mixer_truck(M, VM, 'mixer_b', 24.0, -26.0, 3.2, 2.0, lin(66, 88, 114), lin(200, 116, 50))
    # desert shrubs (rimth / arfaj) on the natural ground beyond the pad
    sh = MB()
    pts = rng.uniform((-900, -900), (1400, 1500), (2600, 2))
    rr = 0.4 + rng.random(len(pts)) * 0.8
    keep = (pad_mask(pts[:, 0], pts[:, 1]) < 0.1) & (np.abs(road_v(pts[:, 0], pts[:, 1])) > 14)
    zz = terrain_h(pts[:, 0], pts[:, 1])
    for i in np.nonzero(keep)[0]:
        sh.blob((pts[i, 0], pts[i, 1], zz[i] + rr[i] * 0.25), rr[i], 6, mi=0, seed=int(i) % 17, squash=0.55)
    sh.build('shrubs', [M['shrub']])


def build_dust_banks(M):
    """Large soft dust banks hanging over the haul road and the far site (static: they are huge and slow)."""
    me = bpy.data.meshes.new('dustbank')
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=1.0)
    bm.to_mesh(me); bm.free()
    me.materials.append(M['dustbank'])
    me.shade_smooth()
    for k, (x, y, sx, sy, sz) in enumerate(((180.0, -40.0, 120.0, 26.0, 14.0), (420.0, -50.0, 160.0, 40.0, 20.0),
                                            (600.0, 60.0, 220.0, 90.0, 30.0), (-40.0, -70.0, 60.0, 22.0, 8.0))):
        ob = instance(me, f'dustbank_{k}', (x, y, sz * 0.2), 0.05 * k, (sx, sy, sz))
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
    sky.sky_type = 'SINGLE_SCATTERING'
    sky.sun_disc = False
    sky.sun_elevation = SUN_ELEV
    sky.sun_rotation = SUN_ROT
    sky.altitude = 600.0
    sky.air_density = 1.0
    sky.aerosol_density = 2.0
    sky.ozone_density = 2.0
    out = nt.nodes.new('ShaderNodeOutputWorld')
    bg = nt.nodes.new('ShaderNodeBackground')
    # horizon dust band: the same radiance the surface haze converges to, so the far ground melts into the sky
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    dp = nt.nodes.new('ShaderNodeVectorMath'); dp.operation = 'DOT_PRODUCT'
    nt.links.new(tc.outputs['Generated'], dp.inputs[0])
    dp.inputs[1].default_value = tuple(SUN_DIR)
    tw = nt.nodes.new('ShaderNodeMapRange'); tw.interpolation_type = 'SMOOTHSTEP'
    tw.inputs['From Min'].default_value = -0.5; tw.inputs['From Max'].default_value = 1.0
    nt.links.new(dp.outputs['Value'], tw.inputs['Value'])
    tpw = nt.nodes.new('ShaderNodeMath'); tpw.operation = 'POWER'; tpw.inputs[1].default_value = 1.6
    nt.links.new(tw.outputs[0], tpw.inputs[0])
    fcol = nt.nodes.new('ShaderNodeMix'); fcol.data_type = 'RGBA'
    nt.links.new(tpw.outputs[0], fcol.inputs[0])
    fcol.inputs[6].default_value = FOG_COOL; fcol.inputs[7].default_value = FOG_WARM
    fstr = nt.nodes.new('ShaderNodeMath'); fstr.operation = 'MULTIPLY_ADD'
    nt.links.new(tpw.outputs[0], fstr.inputs[0]); fstr.inputs[1].default_value = FOG_I1; fstr.inputs[2].default_value = FOG_I0
    fog = nt.nodes.new('ShaderNodeMix'); fog.data_type = 'RGBA'; fog.blend_type = 'MULTIPLY'
    fog.inputs[0].default_value = 1.0
    nt.links.new(fcol.outputs[2], fog.inputs[6])
    fs3 = nt.nodes.new('ShaderNodeCombineXYZ')
    for i in range(3):
        nt.links.new(fstr.outputs[0], fs3.inputs[i])
    nt.links.new(fs3.outputs[0], fog.inputs[7])
    skys = nt.nodes.new('ShaderNodeMix'); skys.data_type = 'RGBA'; skys.blend_type = 'MULTIPLY'
    skys.inputs[0].default_value = 1.0
    nt.links.new(sky.outputs[0], skys.inputs[6]); skys.inputs[7].default_value = (0.20, 0.19, 0.235, 1)
    hz = nt.nodes.new('ShaderNodeMapRange'); hz.interpolation_type = 'SMOOTHSTEP'
    hz.inputs['From Min'].default_value = 0.16; hz.inputs['From Max'].default_value = -0.005
    nt.links.new(sep.outputs[2], hz.inputs['Value'])
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    nt.links.new(hz.outputs[0], mx.inputs[0])
    nt.links.new(skys.outputs[2], mx.inputs[6]); nt.links.new(fog.outputs[2], mx.inputs[7])
    nt.links.new(mx.outputs[2], bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    ld = bpy.data.lights.new('sun', 'SUN')
    ld.energy = 9.5
    ld.color = (1.0, 0.76, 0.52)
    ld.angle = math.radians(0.55)
    sun = bpy.data.objects.new('sun', ld)
    sun.rotation_mode = 'QUATERNION'
    sun.rotation_quaternion = SUN_DIR.to_track_quat('Z', 'Y')
    link(sun)


CAM_POS = (-150.0, -60.0, 38.0)
CAM_HEAD = math.radians(16.0)      # from +X toward +Y
CAM_PITCH = math.radians(-7.0)
CAM_LENS = 50.0


def build_camera(scene):
    cd = bpy.data.cameras.new('cam')
    cd.lens = CAM_LENS
    cd.sensor_width = 36.0
    cd.clip_start = 1.0; cd.clip_end = 60000.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = 5.6
    cd.dof.focus_distance = 200.0
    cam = bpy.data.objects.new('cam', cd)
    link(cam)
    scene.camera = cam
    cam.rotation_mode = 'XYZ'
    fwd = np.array([math.cos(CAM_HEAD), math.sin(CAM_HEAD), 0.0])
    right = np.array([math.sin(CAM_HEAD), -math.cos(CAM_HEAD), 0.0])
    base = np.array(CAM_POS)

    def fn(f):
        w = wph(f)
        # slow lateral glide (closed ellipse), small height breathing, yaw counter-pan toward the frame
        p = base + right * 9.0 * math.sin(w) + fwd * 4.0 * (math.cos(w) - 1.0) + np.array([0, 0, 1.4 * math.sin(w + 1.1)])
        yaw = CAM_HEAD + math.radians(1.3) * math.sin(w) + math.radians(0.03) * math.sin(7 * w + 0.5)
        pit = CAM_PITCH + math.radians(0.25) * math.sin(w + 2.0) + math.radians(0.025) * math.sin(11 * w + 1.3) \
            + math.radians(0.02) * math.sin(5 * w + 0.2)
        roll = math.radians(0.04) * math.sin(3 * w + 0.4) + math.radians(0.015) * math.sin(13 * w)
        return {'location': tuple(p), 'rotation_euler': (math.pi / 2 + pit, roll, yaw - math.pi / 2)}
    bake(cam, fn)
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
    c.adaptive_min_samples = 8
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    c.denoising_prefilter = 'ACCURATE'
    c.seed = 11
    c.use_animated_seed = True
    c.max_bounces = 2; c.diffuse_bounces = 0; c.glossy_bounces = 1; c.transmission_bounces = 2
    c.volume_bounces = 0; c.transparent_max_bounces = 8
    c.sample_clamp_direct = 0.0; c.sample_clamp_indirect = 2.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False; c.caustics_refractive = False
    c.use_light_tree = False                 # one sun + world; no sampled emitters left
    c.use_auto_tile = False
    vs = scene.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    vs.exposure = -0.15
    scene.display_settings.display_device = 'sRGB'


# ----------------------------------------------------------------------------------------------------------------
# post: gentle grade (indigo shadows, warm highlights) and drone-lens imperfections (vignette, faint CA, grain)
# ----------------------------------------------------------------------------------------------------------------
def post(path, frame):
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
    H, W, _ = im.shape
    lum = (im * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
    sh = np.clip(1.0 - lum / 0.4, 0, 1) ** 1.6
    hi = np.clip((lum - 0.55) / 0.45, 0, 1) ** 1.5
    im = im + sh * np.array([0.004, -0.004, 0.022], np.float32) + hi * np.array([0.010, 0.004, -0.012], np.float32)
    # a touch of contrast in the mids (drone footage straight from a log-to-709 LUT)
    im = np.clip(im, 0, 1)
    im = im + 0.10 * (im - 0.5) * (1 - np.abs(2 * im - 1))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2) / (W / 2); ny = (yy - H / 2) / (H / 2)
    r2 = (nx * nx * 0.75 + ny * ny * 0.75)
    vig = 1.0 - 0.16 * r2 ** 1.3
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
    out += g[..., None] * 0.009 * (0.35 + 0.65 * np.sqrt(np.clip(l2, 0, 1)))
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
    ap.add_argument('--build-only', action='store_true')
    ap.add_argument('--frames', default='', help='comma list of frames (overrides --start/--end)')
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    frames = [int(v) for v in args.frames.split(',') if v] or list(range(args.start, args.end + 1))
    KEYF[:] = frames

    import time as _t
    _tb = _t.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    scene = bpy.context.scene
    setup_render(scene, args)
    if args.threads:
        scene.render.threads_mode = 'FIXED'; scene.render.threads = args.threads
    M = materials()
    build_world(scene)
    build_terrain(M, args.preview)
    build_hall(M)
    meshes = build_people(M)
    build_walkers(M, meshes)
    build_site(M)
    build_trucks(M)
    build_mobile_crane(M)
    # tower crane A flies a roof truss to grid line 96; crane B works the far end
    build_tower_crane(M, 'craneA', (110.0, -15.0), 46.0, 60.0, 18.0, math.radians(118), math.radians(7), 0.0,
                      44.0, 27.0, 'truss')
    build_tower_crane(M, 'craneB', (276.0, 100.0), 54.0, 62.0, 20.0, math.radians(-120), math.radians(16), 2.1,
                      36.0, 40.0, None)
    build_camera(scene)
    print(f'scene built in {_t.time() - _tb:.1f} s', flush=True)
    try:
        print('cpu:', [l for l in open('/proc/cpuinfo') if l.startswith('model name')][0].strip(), os.cpu_count(), flush=True)
    except Exception:
        pass
    if args.build_only:
        print('build ok', flush=True)
        return

    import re as _re
    _seen = set()
    _t0 = [_t.time()]

    def _stats(st):
        msg = str(st).split('|')[-1].strip()
        key = _re.sub(r'[0-9.]+', '#', msg)
        if key not in _seen or ('Sample' in msg and msg.endswith('/' + str(args.samples))):
            _seen.add(key)
            print(f'  [{_t.time() - _t0[0]:6.1f}s] {msg}', flush=True)
    bpy.app.handlers.render_stats.append(_stats)
    for f in frames:
        t0 = _t.time(); _t0[0] = t0; _seen.clear()
        scene.frame_set(f)
        path = os.path.join(args.out, f'frame_{f:04d}.png')
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        post(path, f)
        print(f'wrote {path} in {_t.time() - t0:.1f} s', flush=True)


if __name__ == '__main__':
    main()
