#!/usr/bin/env python3
"""qatar-bay-night v3: a crescent bay at night in the Gulf. Wooden dhows with lanterns and festoon bulbs are moored
in the foreground, a curved corniche promenade with lamps and palms sweeps round the bay, and a cluster of modern
towers (Gulf-inspired forms, no copies of named buildings) rises across the water. Slow lateral camera glide.

Everything is built from code (no .blend, no downloaded assets) and rendered with Cycles.

    python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Frames are 1-based; 300 frames = 10 s at 30 fps, seamless loop (frame 301 == frame 1): camera glide, dhow
bobbing and the water waves all complete whole cycles in 300 frames.
Scale is real (metres): dhows 15-18 m, corniche lamps 9 m, towers 120-265 m at 1.3-1.6 km.
"""
import argparse
import math
import os
import sys

import numpy as np
import bpy

FPS = 30
import time as _time
T_START = _time.time()
NF = 300
TAU = 2.0 * math.pi
HERE = os.path.dirname(os.path.abspath(__file__))
W300 = '(2*pi*(frame-1)/300)'          # loop phase used by every driver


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
WARMW = (1.0, 0.74, 0.47, 1.0)        # ~2900 K
WARMW2 = (1.0, 0.66, 0.36, 1.0)       # ~2400 K
FOG_K = 0.00036                       # 1/m
FOG_COL = (0.046, 0.031, 0.058, 1.0)  # matches the sky at the horizon
COOLW = (0.82, 0.88, 1.0, 1.0)        # ~5000 K office light
LANTERN = (1.0, 0.62, 0.24, 1.0)      # flame-coloured lantern light (gold glass)

# bay geometry: shoreline is an arc of a circle, the camera floats inside the crescent near its south end
BAY_C = np.array([500.0, 650.0])
BAY_R = 750.0
TH0, TH1 = math.radians(26.0), math.radians(214.0)


def shore_pt(th, d=0.0):
    r = BAY_R + d
    return BAY_C[0] + r * math.cos(th), BAY_C[1] + r * math.sin(th)


def ss(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------------------------------------------
# blender helpers
# ----------------------------------------------------------------------------------------------------------------
def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def mesh_object(name, verts, faces, mats=(), mat_idx=None, smooth=False, attrs=None, uvs=None):
    me = bpy.data.meshes.new(name)
    verts = np.asarray(verts, dtype=np.float32).reshape(-1, 3)
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co', verts.ravel())
    loops = np.concatenate([np.asarray(f, dtype=np.int32) for f in faces]) if len(faces) else np.zeros(0, np.int32)
    sizes = np.array([len(f) for f in faces], dtype=np.int32)
    starts = np.concatenate([[0], np.cumsum(sizes)[:-1]]).astype(np.int32)
    me.loops.add(len(loops))
    me.loops.foreach_set('vertex_index', loops)
    me.polygons.add(len(starts))
    me.polygons.foreach_set('loop_start', starts)
    me.update(calc_edges=True)
    for m in mats:
        me.materials.append(m)
    if mat_idx is not None and len(mat_idx):
        me.polygons.foreach_set('material_index', np.asarray(mat_idx, dtype=np.int32))
    me.polygons.foreach_set('use_smooth', np.full(len(me.polygons), smooth, dtype=bool))
    if attrs:
        for an, vals in attrs.items():
            a = me.attributes.new(an, 'FLOAT', 'POINT')
            a.data.foreach_set('value', np.asarray(vals, dtype=np.float32))
    if uvs is not None:
        uvl = me.uv_layers.new(name='UVMap')
        uvv = np.asarray(uvs, dtype=np.float32).reshape(-1, 2)
        uvl.data.foreach_set('uv', uvv[loops].ravel())
    me.validate(clean_customdata=False)
    ob = bpy.data.objects.new(name, me)
    return link(ob)


def rot_basis(d):
    d = np.asarray(d, float); d = d / np.linalg.norm(d)
    up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.95 else np.array([1.0, 0, 0])
    x = np.cross(d, up); x /= np.linalg.norm(x); y = np.cross(d, x)
    return x, y, d


class MB:
    """Accumulates primitives into one mesh with material indices."""
    BOXF = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

    def __init__(self):
        self.v = []; self.f = []; self.mi = []; self.n = 0

    def add(self, verts, faces, mi):
        verts = np.asarray(verts, float).reshape(-1, 3)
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
        self.add(p + np.asarray(c), self.BOXF, mi)

    def beam(self, a, b, w, mi=0, h=None):
        a = np.asarray(a, float); b = np.asarray(b, float)
        if np.linalg.norm(b - a) < 1e-6:
            return
        x, y, d = rot_basis(b - a)
        h = w if h is None else h
        ring = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
        pts = [a + x * u + y * vv for u, vv in ring] + [b + x * u + y * vv for u, vv in ring]
        self.add(pts, self.BOXF, mi)

    def tube(self, a, b, r1, r2=None, n=8, mi=0, cap=True):
        a = np.asarray(a, float); b = np.asarray(b, float)
        if np.linalg.norm(b - a) < 1e-6:
            return
        r2 = r1 if r2 is None else r2
        x, y, d = rot_basis(b - a)
        ang = np.linspace(0, TAU, n, endpoint=False)
        ca, sa = np.cos(ang)[:, None], np.sin(ang)[:, None]
        p0 = a + r1 * (ca * x + sa * y); p1 = b + r2 * (ca * x + sa * y)
        faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        if cap:
            faces.append(tuple(range(n - 1, -1, -1)))
            faces.append(tuple(range(n, 2 * n)))
        self.add(np.vstack([p0, p1]), faces, mi)

    def polyline(self, pts, r, mi=0, n=6):
        for a, b in zip(pts[:-1], pts[1:]):
            self.tube(a, b, r, n=n, mi=mi, cap=False)

    def ball(self, c, r, mi=0, nu=8, nv=5):
        c = np.asarray(c, float)
        verts = [c + (0, 0, -r)]
        for j in range(1, nv):
            ph = -math.pi / 2 + math.pi * j / nv
            for i in range(nu):
                th = TAU * i / nu
                verts.append(c + r * np.array([math.cos(ph) * math.cos(th), math.cos(ph) * math.sin(th), math.sin(ph)]))
        verts.append(c + (0, 0, r))
        faces = []
        for i in range(nu):
            faces.append((0, 1 + (i + 1) % nu, 1 + i))
        for j in range(nv - 2):
            b0 = 1 + j * nu; b1 = 1 + (j + 1) * nu
            for i in range(nu):
                faces.append((b0 + i, b0 + (i + 1) % nu, b1 + (i + 1) % nu, b1 + i))
        top = len(verts) - 1; b0 = 1 + (nv - 2) * nu
        for i in range(nu):
            faces.append((b0 + i, b0 + (i + 1) % nu, top))
        self.add(verts, faces, mi)

    def torus(self, c, axis, R, r, mi=0, nu=16, nv=8):
        x, y, d = rot_basis(axis)
        c = np.asarray(c, float)
        verts = []
        for i in range(nu):
            u = TAU * i / nu
            ce = c + R * (math.cos(u) * x + math.sin(u) * y)
            rad = math.cos(u) * x + math.sin(u) * y
            for j in range(nv):
                v = TAU * j / nv
                verts.append(ce + r * (math.cos(v) * rad + math.sin(v) * d))
        faces = []
        for i in range(nu):
            for j in range(nv):
                i1 = (i + 1) % nu; j1 = (j + 1) % nv
                faces.append((i * nv + j, i1 * nv + j, i1 * nv + j1, i * nv + j1))
        self.add(verts, faces, mi)

    def build(self, name, mats, smooth=False):
        if not self.v:
            return None
        return mesh_object(name, np.vstack(self.v), self.f, mats, self.mi, smooth)


def catenary(a, b, sag, n):
    a = np.asarray(a, float); b = np.asarray(b, float)
    t = np.linspace(0, 1, n)[:, None]
    p = a + (b - a) * t
    p[:, 2] -= sag * 4 * t[:, 0] * (1 - t[:, 0])
    return p


def add_driver(ob, path, idx, expr):
    fc = ob.driver_add(path) if idx is None else ob.driver_add(path, idx)
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = expr
    return fc


# ---------------------------------------------------------------- node-tree helper
class NT:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        try:
            self.m.use_nodes = True
        except Exception:
            pass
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

    def _in(self, sock, x):
        if isinstance(x, (int, float, tuple)):
            sock.default_value = x
        else:
            self.l(x, sock)

    def math(self, op, a, b=None, c=None, clamp=False):
        node = self.n('ShaderNodeMath', _operation=op, _use_clamp=clamp)
        for i, x in enumerate((a, b, c)):
            if x is not None:
                self._in(node.inputs[i], x)
        return node.outputs[0]

    def vmath(self, op, a, b=None):
        node = self.n('ShaderNodeVectorMath', _operation=op)
        for i, x in enumerate((a, b)):
            if x is not None:
                self._in(node.inputs[i], x)
        return node.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else node.outputs['Vector']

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

    def comb(self, x, y, z):
        node = self.n('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self._in(node.inputs[i], v)
        return node.outputs[0]

    def sep(self, vec):
        node = self.n('ShaderNodeSeparateXYZ')
        self.l(vec, node.inputs[0])
        return node.outputs[0], node.outputs[1], node.outputs[2]

    def coord(self, kind='Object'):
        return self.n('ShaderNodeTexCoord').outputs[kind]

    def attr(self, name):
        return self.n('ShaderNodeAttribute', _attribute_name=name).outputs['Fac']

    def scale(self, vec, s):
        node = self.n('ShaderNodeVectorMath', _operation='MULTIPLY')
        self.l(vec, node.inputs[0]); node.inputs[1].default_value = s
        return node.outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.55, out='Fac'):
        node = self.n('ShaderNodeTexNoise', Scale=scale, Detail=detail, Roughness=rough)
        self.l(vec, node.inputs['Vector'])
        return node.outputs[out]

    def white(self, vec):
        node = self.n('ShaderNodeTexWhiteNoise', _noise_dimensions='3D')
        self.l(vec, node.inputs['Vector'])
        return node.outputs['Value'], node.outputs['Color']

    def bsdf(self, color=(0.5, 0.5, 0.5, 1), rough=0.5, metal=0.0, spec=0.5, **kw):
        b = self.n('ShaderNodeBsdfPrincipled')
        self._in(b.inputs['Base Color'], color)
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
        sock = shader.outputs[0] if hasattr(shader, 'outputs') else shader
        if fog:
            # aerial perspective: blend toward the violet in-scattered city glow by distance from the camera
            # (cheap stand-in for a volume; View Distance is measured to the camera even for reflected hits)
            cd = self.n('ShaderNodeCameraData')
            f = self.math('SUBTRACT', 1.0, self.math('EXPONENT', self.math('MULTIPLY', cd.outputs['View Distance'], -FOG_K)))
            em = self.n('ShaderNodeEmission', Color=FOG_COL, Strength=1.0)
            mx = self.n('ShaderNodeMixShader')
            self.l(f, mx.inputs[0]); self.l(sock, mx.inputs[1]); self.l(em.outputs[0], mx.inputs[2])
            sock = mx.outputs[0]
        self.l(sock, self.out.inputs['Surface'])
        try:
            self.m.cycles.emission_sampling = 'NONE'
        except Exception:
            pass
        return self.m


# ----------------------------------------------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------------------------------------------
def mat_emit(name, col, strength, flicker=None):
    t = NT(name)
    em = t.n('ShaderNodeEmission', Color=col, Strength=strength)
    return t.done(em)


def mat_simple(name, col, rough, metal=0.0, nscale=2.0, namt=0.15, bump=0.0, spec=0.5):
    t = NT(name)
    p = t.coord('Object')
    nz = t.noise(p, nscale, 5.0, 0.6)
    c = t.mix(t.math('MULTIPLY', t.math('SUBTRACT', nz, 0.5), 2 * namt), col, tuple(x * 0.55 for x in col[:3]) + (1,))
    r = t.math('ADD', rough, t.math('MULTIPLY', t.math('SUBTRACT', nz, 0.5), 0.25))
    kw = {}
    if bump:
        kw['Normal'] = t.bump(t.noise(p, nscale * 12, 3.0), bump, 0.02)
    return t.done(t.bsdf(c, r, metal, spec, **kw))


def mat_hull_wood():
    """Oiled teak planking above, white 'chunam' lime coating below a stained waterline (Gulf dhow practice)."""
    t = NT('hull_wood')
    p = t.coord('Object')
    px, py, pz = t.sep(p)
    hs = t.attr('hs')                        # metres along the hull
    ht = t.attr('ht')                        # 0 keel .. 1 sheer
    strake = t.math('MULTIPLY', ht, 17.0)
    sid = t.math('FLOOR', strake)
    sfr = t.math('FRACT', strake)
    # butt joints staggered per strake
    seg = t.math('DIVIDE', t.math('ADD', hs, t.math('MULTIPLY', sid, 1.73)), 4.6)
    segid = t.math('FLOOR', seg); segfr = t.math('FRACT', seg)
    pv, pcol = t.white(t.comb(sid, segid, 3.0))
    seam_h = t.math('MULTIPLY', ss_node(t, 0.0, 0.06, sfr), ss_node(t, 1.0, 0.94, sfr))
    seam_b = t.math('MULTIPLY', ss_node(t, 0.0, 0.004, segfr), ss_node(t, 1.0, 0.996, segfr))
    seam = t.math('MULTIPLY', seam_h, seam_b)           # 1 on plank face, 0 in seams
    grain = t.noise(t.n('ShaderNodeMapping', Scale=(0.35, 22.0, 22.0)).outputs[0], 3.0, 3.0, 0.6)
    t.l(p, grain.node.inputs['Vector'].links[0].from_node.inputs['Vector']) if False else None
    mp = grain.node.inputs['Vector'].links[0].from_node
    t.l(p, mp.inputs['Vector'])
    teak = lin(92, 54, 30)
    teak2 = lin(122, 78, 44)
    wood = t.mix(t.math('ADD', t.math('MULTIPLY', pv, 0.7), t.math('MULTIPLY', grain, 0.5)), teak, teak2)
    # plank-to-plank tone: some boards replaced or re-oiled more recently than others
    wood = t.mix(t.math('MULTIPLY', t.math('GREATER_THAN', pv, 0.78), 0.55), wood, lin(140, 96, 58))
    wood = t.mix(t.math('MULTIPLY', t.math('LESS_THAN', pv, 0.16), 0.6), wood, lin(62, 38, 22))
    # darker varnished sheer strakes under the gunwale
    wood = t.mix(t.math('MULTIPLY', ss_node(t, 0.86, 0.9, ht), 0.7), wood, lin(48, 28, 16))
    # weathering: salt-greyed patches and darker oil streaks running down
    big = t.noise(p, 0.9, 3.0, 0.6)
    streak = t.noise(t.n('ShaderNodeMapping', Scale=(9.0, 9.0, 0.35)).outputs[0], 2.0, 2.0, 0.6)
    t.l(p, streak.node.inputs['Vector'].links[0].from_node.inputs['Vector'])
    wood = t.mix(t.math('MULTIPLY', ss_node(t, 0.55, 0.75, big), 0.45), wood, lin(120, 108, 92))
    wood = t.mix(t.math('MULTIPLY', ss_node(t, 0.5, 0.8, streak), 0.5), wood, lin(52, 32, 20))
    wood = t.mix(t.math('SUBTRACT', 1.0, seam), wood, lin(20, 12, 8))
    # fender wear: abraded pale wood and black rubber smudges in a patch behind each tyre
    hsn = t.attr('hsn')
    rub = None
    for sk in (0.3, 0.42, 0.55, 0.67):
        dd = t.math('DIVIDE', t.math('SUBTRACT', hsn, sk), 0.052)
        g = t.math('EXPONENT', t.math('MULTIPLY', t.math('MULTIPLY', dd, dd), -1.0))
        rub = g if rub is None else t.math('ADD', rub, g)
    rub = t.math('MULTIPLY', rub, t.math('MULTIPLY', ss_node(t, 0.55, 0.68, ht), ss_node(t, 0.97, 0.88, ht)))
    scuff = t.noise(t.n('ShaderNodeMapping', Scale=(1.0, 1.0, 6.0)).outputs[0], 7.0, 4.0, 0.6)
    t.l(p, scuff.node.inputs['Vector'].links[0].from_node.inputs['Vector'])
    rubm = t.math('MULTIPLY', rub, ss_node(t, 0.35, 0.6, scuff))
    wood = t.mix(t.math('MULTIPLY', rubm, 0.85), wood, lin(140, 126, 106))
    wood = t.mix(t.math('MULTIPLY', t.math('MULTIPLY', rub, ss_node(t, 0.62, 0.5, scuff)), 0.65), wood, lin(26, 24, 22))
    # worn, sun-bleached top strake where lines and hands rub over the gunwale
    wear = t.math('MULTIPLY', ss_node(t, 0.93, 0.99, ht), ss_node(t, 0.45, 0.7, t.noise(p, 2.2, 3.0)))
    wood = t.mix(t.math('MULTIPLY', wear, 0.6), wood, lin(128, 104, 78))
    # chunam below the line, with a dirty band at the water
    wl = t.math('ADD', 0.06, t.math('MULTIPLY', t.math('SUBTRACT', t.noise(p, 3.0, 2.0), 0.5), 0.08))
    below = t.math('LESS_THAN', pz, wl)
    chunam = t.mix(t.math('MULTIPLY', big, 0.6), lin(196, 188, 170), lin(150, 140, 120))
    stain = ss_node(t, 0.10, -0.05, pz)
    chunam = t.mix(t.math('MULTIPLY', stain, 0.85), chunam, lin(58, 52, 38))
    grime = t.math('MULTIPLY', ss_node(t, 0.55, 0.05, pz), t.math('ADD', 0.45, t.math('MULTIPLY', big, 0.5)))
    wood = t.mix(grime, wood, lin(40, 30, 20))
    wet = ss_node(t, 0.16, 0.02, pz)
    wood = t.mix(t.math('MULTIPLY', wet, 0.7), wood, lin(26, 18, 12))
    col = t.mix(below, wood, chunam)
    rough = t.mixf(below, t.math('ADD', 0.38, t.math('MULTIPLY', big, 0.25)), 0.8)
    rough = t.mixf(wet, rough, 0.12)
    rough = t.math('ADD', rough, t.math('MULTIPLY', t.math('SUBTRACT', 1.0, seam), 0.3))
    h = t.math('ADD', t.math('MULTIPLY', seam, 0.004), t.math('MULTIPLY', grain, 0.0008))
    nrm = t.bump(h, 1.0, 1.0)
    return t.done(t.bsdf(col, rough, 0.0, 0.45, Normal=nrm))


def ss_node(t, e0, e1, x):
    node = t.n('ShaderNodeMapRange', _interpolation_type='SMOOTHSTEP')
    node.inputs['From Min'].default_value = e0
    node.inputs['From Max'].default_value = e1
    t._in(node.inputs['Value'], x)
    return node.outputs[0]


def mat_deck():
    t = NT('deck')
    p = t.coord('Object')
    px, py, pz = t.sep(p)
    pl = t.math('DIVIDE', py, 0.13)
    pid = t.math('FLOOR', pl); pfr = t.math('FRACT', pl)
    pv, _ = t.white(t.comb(pid, 0.0, 9.0))
    seam = t.math('MULTIPLY', ss_node(t, 0.0, 0.08, pfr), ss_node(t, 1.0, 0.92, pfr))
    big = t.noise(p, 1.3, 4.0)
    col = t.mix(t.math('MULTIPLY', pv, 0.8), lin(110, 84, 60), lin(140, 112, 84))
    col = t.mix(t.math('MULTIPLY', ss_node(t, 0.4, 0.8, big), 0.6), col, lin(70, 52, 38))
    col = t.mix(t.math('SUBTRACT', 1.0, seam), col, lin(22, 18, 14))
    nrm = t.bump(t.math('MULTIPLY', seam, 0.003), 1.0, 1.0)
    return t.done(t.bsdf(col, t.math('ADD', 0.55, t.math('MULTIPLY', big, 0.2)), 0.0, 0.4, Normal=nrm))


def mat_darkwood():
    t = NT('darkwood')
    p = t.coord('Object')
    g = t.noise(p, 9.0, 6.0, 0.65)
    col = t.mix(g, lin(70, 44, 26), lin(104, 70, 42))
    return t.done(t.bsdf(col, t.math('ADD', 0.45, t.math('MULTIPLY', g, 0.25)), 0.0, 0.4,
                         Normal=t.bump(g, 0.15, 0.02)))


def mat_canvas():
    t = NT('canvas')
    p = t.coord('Object')
    n1 = t.noise(p, 2.5, 4.0)
    weave = t.noise(p, 140.0, 2.0)
    col = t.mix(t.math('MULTIPLY', ss_node(t, 0.45, 0.75, n1), 0.55), lin(206, 194, 168), lin(150, 132, 104))
    return t.done(t.bsdf(col, 0.88, 0.0, 0.3, Normal=t.bump(weave, 0.12, 0.01),
                         **{'Sheen Weight': 0.3, 'Subsurface Weight': 0.0}))


def mat_carpet():
    """Hand-woven floor carpet: banded field in madder, indigo and ochre, worn and dusty."""
    t = NT('carpet')
    p = t.coord('Object')
    px, py, pz = t.sep(p)
    b = t.math('FRACT', t.math('MULTIPLY', py, 1.6))
    w = t.math('SINE', t.math('MULTIPLY', px, 9.0))
    col = t.mix(t.math('GREATER_THAN', b, 0.55), lin(104, 32, 36), lin(34, 38, 74))
    col = t.mix(t.math('MULTIPLY', t.math('GREATER_THAN', w, 0.6), t.math('LESS_THAN', b, 0.3)), col, lin(160, 112, 46))
    col = t.mix(t.math('MULTIPLY', t.noise(p, 3.0, 3.0), 0.5), col, lin(120, 100, 80))
    return t.done(t.bsdf(col, 0.9, 0.0, 0.3, **{'Sheen Weight': 0.4}))


def mat_cushion():
    """Majlis cushions: each cushion its own colour (deep madder, indigo, ochre, sand), faded."""
    t = NT('cushion')
    p = t.coord('Object')
    px, py, pz = t.sep(p)
    r, _ = t.white(t.comb(t.math('FLOOR', t.math('DIVIDE', px, 0.7)), t.math('FLOOR', t.math('DIVIDE', py, 1.5)), 2.0))
    col = t.mix(t.math('LESS_THAN', r, 0.3), lin(150, 120, 86), lin(110, 34, 40))
    col = t.mix(t.math('MULTIPLY', t.math('GREATER_THAN', r, 0.55), t.math('LESS_THAN', r, 0.8)), col, lin(40, 46, 84))
    col = t.mix(t.math('GREATER_THAN', r, 0.8), col, lin(168, 122, 52))
    col = t.mix(t.math('MULTIPLY', t.noise(p, 4.0, 3.0), 0.4), col, lin(130, 112, 92))
    return t.done(t.bsdf(col, 0.85, 0.0, 0.3, **{'Sheen Weight': 0.5}))


def mat_brass():
    t = NT('brass')
    p = t.coord('Object')
    n1 = t.noise(p, 30.0, 4.0)
    col = t.mix(t.math('MULTIPLY', ss_node(t, 0.45, 0.7, n1), 0.7), lin(200, 150, 80), lin(70, 62, 44))
    return t.done(t.bsdf(col, t.math('ADD', 0.28, t.math('MULTIPLY', n1, 0.3)), 0.9, 0.5))


def mat_water():
    """Night water: dark, reflective, with a looping sum of directional gravity waves (deep-water dispersion,
    each wave's angular frequency quantised to whole cycles per 10 s) plus a slowly circling capillary noise."""
    t = NT('water')
    P = t.n('ShaderNodeNewGeometry').outputs['Position']
    Tn = t.n('ShaderNodeValue')
    add_driver(Tn.outputs[0], 'default_value', None, 'frame-1')
    T = Tn.outputs[0]
    rng = np.random.default_rng(7)
    wind = math.radians(105.0)
    sx = sy = None
    # domain warp: bends the straight crests of the directional waves into irregular, breaking lines
    wn = t.n('ShaderNodeTexNoise', Scale=1.0, Detail=1.0, Roughness=0.5)
    t.l(t.vmath('MULTIPLY', P, (0.11, 0.05, 0.0)), wn.inputs['Vector'])
    warp = t.vmath('MULTIPLY', t.vmath('SUBTRACT', wn.outputs['Color'], (0.5, 0.5, 0.5)), (3.2, 3.2, 0.0))
    PW = t.vmath('ADD', P, warp)
    nw = 12
    for i in range(nw):
        lam = 0.25 * (10.0 / 0.25) ** (i / (nw - 1))
        k = TAU / lam
        ang = wind + rng.normal(0.0, 0.95)
        omega = math.sqrt(9.81 * k)
        ncyc = max(1, int(round(omega * 10.0 / TAU)))
        wf = TAU * ncyc / NF
        steep = 0.06 if lam < 3.0 else 0.042
        amp = steep / k
        kx, ky = k * math.cos(ang), k * math.sin(ang)
        d = t.vmath('DOT_PRODUCT', PW, (kx, ky, 0.0))
        arg = t.math('MULTIPLY_ADD', T, -wf, d)
        c = t.math('COSINE', t.math('ADD', arg, float(rng.uniform(0, TAU))))
        # analytic slope of a*sin(k.p - wt): a*k*cos(...) -- no 3x re-evaluation as with a Bump node
        ax = t.math('MULTIPLY', c, amp * kx); ay = t.math('MULTIPLY', c, amp * ky)
        sx = ax if sx is None else t.math('ADD', sx, ax)
        sy = ay if sy is None else t.math('ADD', sy, ay)
    n0 = t.vmath('NORMALIZE', t.comb(t.math('MULTIPLY', sx, -1.0), t.math('MULTIPLY', sy, -1.0), 1.0))
    # circling capillary detail: offset along a closed circle once per loop
    cs = t.math('COSINE', t.math('MULTIPLY', T, TAU / NF))
    sn = t.math('SINE', t.math('MULTIPLY', T, TAU / NF))
    off = t.comb(t.math('MULTIPLY', cs, 0.9), t.math('MULTIPLY', sn, 0.9), 0.0)
    pz0 = t.vmath('MULTIPLY', P, (1.0, 1.0, 0.0))
    cap = t.noise(t.vmath('ADD', pz0, off), 2.2, 2.0, 0.5)
    nrm = t.bump(t.math('MULTIPLY', cap, 0.02), 1.0, 1.0, normal=n0)
    # wind patches: slightly rougher / calmer areas far out
    patch = t.noise(t.vmath('MULTIPLY', P, (0.004, 0.006, 0.0)), 1.0, 3.0)
    rough = t.math('ADD', 0.025, t.math('MULTIPLY', ss_node(t, 0.4, 0.7, patch), 0.05))
    b = t.bsdf((0.0035, 0.0062, 0.0085, 1), rough, 0.0, 0.5, Normal=nrm, IOR=1.333)
    return t.done(b)


def mat_stone_wall():
    t = NT('seawall')
    uv = t.coord('UV')
    br = t.n('ShaderNodeTexBrick', Scale=1.0, **{'Mortar Size': 0.025, 'Brick Width': 1.2, 'Row Height': 0.55})
    br.inputs['Color1'].default_value = lin(150, 134, 108)
    br.inputs['Color2'].default_value = lin(128, 116, 96)
    br.inputs['Mortar'].default_value = lin(70, 64, 56)
    t.l(uv, br.inputs['Vector'])
    u, v, _ = t.sep(uv)
    n1 = t.noise(uv, 3.0, 5.0)
    wet = ss_node(t, 0.9, 0.2, v)
    col = t.mix(wet, br.outputs['Color'], lin(36, 32, 26))
    col = t.mix(t.math('MULTIPLY', n1, 0.4), col, lin(80, 72, 60))
    rough = t.mixf(wet, 0.75, 0.25)
    nrm = t.bump(t.math('ADD', t.math('MULTIPLY', br.outputs['Fac'], -0.01), t.math('MULTIPLY', n1, 0.01)), 1.0, 1.0)
    return t.done(t.bsdf(col, rough, 0.0, 0.5, Normal=nrm))


def mat_paving():
    t = NT('paving')
    uv = t.coord('UV')
    br = t.n('ShaderNodeTexBrick', Scale=1.0, **{'Mortar Size': 0.01, 'Brick Width': 0.6, 'Row Height': 0.6})
    br.inputs['Color1'].default_value = lin(168, 156, 138)
    br.inputs['Color2'].default_value = lin(150, 140, 126)
    br.inputs['Mortar'].default_value = lin(90, 84, 76)
    t.l(uv, br.inputs['Vector'])
    n1 = t.noise(uv, 0.3, 4.0)
    col = t.mix(t.math('MULTIPLY', n1, 0.5), br.outputs['Color'], lin(100, 92, 82))
    return t.done(t.bsdf(col, 0.55, 0.0, 0.5))


def mat_facade(name, seed, lit=0.4, warm=0.75, fh=3.9, bay=1.6, htop=1e5, diag=False, panel=None, estr=1.1):
    """Curtain wall from UVs (u = metres round the plan, v = metres up). Per-window random occupancy with
    per-floor clustering, warm/cool interiors, lit lobby, dark plant floors at the top."""
    t = NT(name)
    uv = t.coord('UV')
    u, v, _ = t.sep(uv)
    uu = t.math('DIVIDE', u, bay); vv = t.math('DIVIDE', v, fh)
    cx = t.math('FLOOR', uu); cy = t.math('FLOOR', vv)
    fx = t.math('FRACT', uu); fy = t.math('FRACT', vv)
    r1, col = t.white(t.comb(cx, cy, float(seed)))
    rf, _ = t.white(t.comb(t.math('FLOOR', t.math('DIVIDE', cx, 7.0)), cy, float(seed) + 0.5))
    sc = t.n('ShaderNodeSeparateColor'); t.l(col, sc.inputs[0])
    thr = t.math('MULTIPLY_ADD', t.math('POWER', rf, 2.0), 1.3 * lit * 0.7, 0.1 * lit)
    litm = t.math('LESS_THAN', r1, thr)
    litm = t.math('MAXIMUM', litm, t.math('LESS_THAN', v, 5.5))
    litm = t.math('MULTIPLY', litm, t.math('LESS_THAN', v, htop - 8.0))
    litm = t.math('MULTIPLY', litm, t.math('GREATER_THAN', v, 0.3))
    wm = t.math('MULTIPLY', t.math('LESS_THAN', fx, 0.84),
                t.math('MULTIPLY', t.math('GREATER_THAN', fy, 0.24), t.math('LESS_THAN', fy, 0.94)))
    wm = t.math('MULTIPLY', wm, t.math('GREATER_THAN', v, 0.3))
    if diag:
        d1 = t.math('FRACT', t.math('DIVIDE', t.math('MULTIPLY_ADD', v, 0.8, u), 9.0))
        d2 = t.math('FRACT', t.math('DIVIDE', t.math('MULTIPLY_ADD', v, -0.8, u), 9.0))
        lines = t.math('MAXIMUM', t.math('LESS_THAN', d1, 0.16), t.math('LESS_THAN', d2, 0.16))
        wm = t.math('MULTIPLY', wm, t.math('SUBTRACT', 1.0, t.math('MULTIPLY', lines, 0.8)))
    wcol = t.mix(t.math('LESS_THAN', sc.outputs['Green'], warm), COOLW, WARMW)
    wcol = t.mix(t.math('LESS_THAN', sc.outputs['Red'], 0.1), wcol, WARMW2)
    bright = t.math('MULTIPLY_ADD', t.math('POWER', sc.outputs['Blue'], 1.6), 0.9, 0.25)
    es = t.math('MULTIPLY', t.math('MULTIPLY', t.math('MAXIMUM', litm, 0.07), wm), t.math('MULTIPLY', bright, estr))
    panel = panel or lin(70, 74, 80)
    base = t.mix(wm, panel, (0.012, 0.014, 0.02, 1))
    rough = t.mixf(wm, 0.38, 0.06)
    metal = t.mixf(wm, 0.55, 0.0)
    b = t.bsdf(base, rough, metal, 0.6, **{'Emission Color': wcol, 'Emission Strength': es})
    return t.done(b)


# curtain-wall glass: tint of what passes through (applied to the interior light) and of what it reflects
GLASS = {'bluegreen': (0.42, 0.80, 0.88, 1), 'bronze': (1.0, 0.72, 0.46, 1), 'smoke': (0.50, 0.52, 0.60, 1),
         'silver': (0.80, 0.88, 1.0, 1), 'clear': (1.0, 0.97, 0.94, 1), 'azure': (0.55, 0.74, 1.0, 1)}
# mullion / spandrel / fin finish: (albedo, metallic)
FRAME = {'alu': (lin(118, 122, 128), 0.85), 'bronze': (lin(78, 56, 38), 0.85), 'dark': (lin(24, 26, 30), 0.5),
         'stone': (lin(156, 146, 128), 0.0), 'white': (lin(176, 174, 168), 0.0), 'grey': (lin(92, 94, 98), 0.3)}
OFFICE = (0.86, 0.92, 1.0, 1.0)       # ~5500 K LED office
NEUTRAL = (1.0, 0.86, 0.70, 1.0)      # ~3500 K
SODIUMISH = (1.0, 0.58, 0.28, 1.0)    # ~2100 K amber residential


def mat_tower(name, seed, grid='punched', glass='clear', frame='alu', fh=3.9, bay=1.6, lit=0.4, zone=1,
              darkfl=0.08, c1=WARMW, c2=COOLW, p2=0.3, estr=1.0, spill=0.06, wash=None, htop=1e5, diag=9.5,
              core=None):
    """Tower facade from UVs (u = metres round the plan, v = metres up).
    grid: 'punched' (residential windows in a wall), 'bands' (ribbon windows between spandrel bands), 'fins'
    (glass between deep vertical fins), 'glass' (full-height glazing, the lit ceiling of each floor reads as a
    bright slab line), 'diagrid' (full glazing behind a diagonal structural grid).
    zone > 1: lighting is switched per zone of that many bays (offices: whole stretches of a floor on or off);
    zone == 1: per window (residential). darkfl: share of floors fully dark. c1/c2/p2: two colour temperatures
    and the share of the second. wash: (colour, strength, kind, size) architectural light on a minority of
    towers: 'crown' (wash fading down from the top), 'base' (uplight fading up), 'vlines' (vertical LED lines
    every `size` metres)."""
    t = NT(name)
    uv = t.coord('UV')
    u, v, _ = t.sep(uv)
    s = float(seed)
    uu = t.math('DIVIDE', u, bay); vv = t.math('DIVIDE', v, fh)
    cx = t.math('FLOOR', uu); cy = t.math('FLOOR', vv)
    fx = t.math('FRACT', uu); fy = t.math('FRACT', vv)
    r1, cw = t.white(t.comb(cx, cy, s))
    zx = t.math('FLOOR', t.math('DIVIDE', cx, float(zone)))
    rz, cz = t.white(t.comb(zx, cy, s + 0.37))
    rfl, _ = t.white(t.comb(cy, s + 0.71, 3.0))
    sw = t.n('ShaderNodeSeparateColor'); t.l(cw, sw.inputs[0])
    sz = t.n('ShaderNodeSeparateColor'); t.l(cz, sz.inputs[0])
    # occupancy clusters over groups of floors (tenants, hotel wings): a slow noise modulates the threshold
    nz = t.noise(t.comb(t.math('MULTIPLY', u, 0.010), t.math('MULTIPLY', v, 0.028), s * 0.173), 1.0, 2.0, 0.5)
    thr = t.math('MULTIPLY', t.math('MULTIPLY_ADD', nz, 2.6, -0.8, clamp=True), 2.0 * lit)
    key = rz if zone > 1 else r1
    litm = t.math('LESS_THAN', key, thr)
    litm = t.math('MULTIPLY', litm, t.math('GREATER_THAN', rfl, darkfl))
    if zone > 1:
        litm = t.math('MULTIPLY', litm, t.math('GREATER_THAN', r1, 0.08))
    litm = t.math('MAXIMUM', litm, t.math('LESS_THAN', v, 6.0))          # lobby
    litm = t.math('MULTIPLY', litm, t.math('LESS_THAN', v, htop - 8.0))  # plant floors at the top
    lt = lambda a, b: t.math('LESS_THAN', a, b)
    gt = lambda a, b: t.math('GREATER_THAN', a, b)
    mul = lambda a, b: t.math('MULTIPLY', a, b)
    if grid == 'punched':
        wm = mul(lt(fx, 0.70), mul(gt(fy, 0.30), lt(fy, 0.90)))
    elif grid == 'bands':
        wm = mul(lt(fx, 0.95), mul(gt(fy, 0.42), lt(fy, 0.94)))
    elif grid == 'fins':
        wm = mul(gt(fx, 0.20), mul(gt(fy, 0.10), lt(fy, 0.97)))
    else:  # glass, diagrid
        wm = mul(lt(fx, 0.965), mul(gt(fy, 0.11), lt(fy, 0.975)))
    wm = mul(wm, gt(v, 0.3))
    if grid == 'diagrid':
        d1 = t.math('FRACT', t.math('DIVIDE', t.math('MULTIPLY_ADD', v, 0.85, u), diag))
        d2 = t.math('FRACT', t.math('DIVIDE', t.math('MULTIPLY_ADD', v, -0.85, u), diag))
        lines = t.math('MAXIMUM', lt(d1, 0.085), lt(d2, 0.085))
        wm = mul(wm, t.math('SUBTRACT', 1.0, lines))
    # brightness per zone (offices) or per window (homes), blinds half drawn, bright ceiling line on glazing
    if zone > 1:
        bz = t.math('MULTIPLY_ADD', sz.outputs['Blue'], 0.7, 0.6)
        bz = mul(bz, t.math('MULTIPLY_ADD', sw.outputs['Blue'], 0.5, 0.7))   # desks, partitions, task lights
        # partitions: each 3-bay room within a zone at its own level, some rooms left dark
        rsub, _ = t.white(t.comb(t.math('FLOOR', t.math('DIVIDE', cx, 3.0)), cy, s + 0.93))
        bz = mul(bz, t.math('MULTIPLY_ADD', rsub, 0.75, 0.45))
        bz = mul(bz, t.math('MAXIMUM', gt(rsub, 0.12), 0.15))
        # floors with only the perimeter or cleaning lights on: dim and even
        half = mul(gt(rfl, darkfl), lt(rfl, darkfl + 0.14))
        bz = mul(bz, t.math('SUBTRACT', 1.0, mul(half, 0.62)))
        # ceiling luminaire grid: each bay brightest under its fitting, falling off to the mullions
        lum = t.math('SUBTRACT', 1.0, mul(t.math('ABSOLUTE', t.math('SUBTRACT', fx, 0.48)), 1.1))
        bz = mul(bz, lum)
        if core:
            # dark service core seen through the glass: one band per face, running up through the lit floors
            cf = t.math('FRACT', t.math('DIVIDE', u, core))
            cm = mul(gt(cf, 0.40), lt(cf, 0.62))
            bz = mul(bz, t.math('SUBTRACT', 1.0, mul(cm, 0.72)))
    else:
        bz = t.math('MULTIPLY_ADD', t.math('POWER', sw.outputs['Blue'], 1.5), 0.9, 0.3)
    if grid in ('punched', 'bands'):
        blind = t.math('MULTIPLY_ADD', sw.outputs['Green'], 0.9, 0.42)
        bz = mul(bz, t.math('SUBTRACT', 1.0, mul(gt(fy, blind), 0.62)))
    else:
        bz = mul(bz, t.math('MULTIPLY_ADD', ss_node(t, 0.55, 0.93, fy), 1.0, 0.42))
    selc = sz.outputs['Red'] if zone > 1 else sw.outputs['Red']
    wc = t.mix(lt(selc, p2), c1, c2)
    wc = t.mix(mul(lt(sz.outputs['Green'], 0.07), 0.8), wc, SODIUMISH)
    tint = GLASS[glass]
    lint = t.math('ADD', mul(litm, mul(bz, estr)), spill * estr)
    win = t.mix(1.0, wc, tint, blend='MULTIPLY')
    win = t.vmath('MULTIPLY', win, t.comb(lint, lint, lint))
    emis = t.vmath('MULTIPLY', win, t.comb(wm, wm, wm))
    if wash:
        wcol, wstr, kind, size = wash
        if kind == 'crown':
            m = ss_node(t, htop - size, htop - 1.0, v)
        elif kind == 'base':
            m = t.math('POWER', ss_node(t, size, 0.0, v), 1.6)
        else:  # vlines
            m = mul(lt(t.math('FRACT', t.math('DIVIDE', u, size)), 0.9 / size), gt(v, 4.0))
            m = mul(m, t.math('MULTIPLY_ADD', ss_node(t, 0.0, htop, v), 0.6, 0.4))
        m = mul(m, t.math('SUBTRACT', 1.0, mul(wm, 0.55)))
        we = t.vmath('MULTIPLY', t.comb(mul(m, wcol[0] * wstr), mul(m, wcol[1] * wstr), mul(m, wcol[2] * wstr)), (1, 1, 1))
        emis = t.vmath('ADD', emis, we)
    fcol, fmet = FRAME[frame]
    gdark = tuple(0.018 * x for x in tint[:3]) + (1,)
    base = t.mix(wm, fcol, gdark)
    rough = t.mixf(wm, 0.34, 0.035)
    metal = t.mixf(wm, fmet, 0.0)
    stint = t.mix(wm, (1, 1, 1, 1), tint)
    b = t.bsdf(base, rough, metal, 0.6, **{'Specular Tint': stint, 'Emission Color': emis, 'Emission Strength': 1.0})
    return t.done(b)


def mat_spire():
    """Steel mast: catches the city glow and its own crown lighting, so it reads against the night sky."""
    t = NT('spire')
    b = t.bsdf(lin(150, 154, 162), 0.3, 0.9, 0.5, **{'Emission Color': (0.62, 0.62, 0.78, 1), 'Emission Strength': 0.22})
    return t.done(b)


def mat_trunk():
    t = NT('palm_trunk')
    p = t.coord('Object')
    _, _, pz = t.sep(p)
    rings = t.math('FRACT', t.math('MULTIPLY', pz, 4.5))
    n1 = t.noise(p, 6.0, 4.0)
    col = t.mix(t.math('MULTIPLY', n1, 0.6), lin(92, 78, 62), lin(60, 50, 40))
    return t.done(t.bsdf(col, 0.85, 0.0, 0.3, Normal=t.bump(t.math('ADD', rings, n1), 0.4, 0.03)))


def mat_frond():
    t = NT('palm_frond')
    p = t.coord('Object')
    n1 = t.noise(p, 1.5, 3.0)
    col = t.mix(n1, lin(52, 62, 32), lin(78, 82, 46))
    b = t.bsdf(col, 0.6, 0.0, 0.4, **{'Subsurface Weight': 0.0})
    tr = t.n('ShaderNodeBsdfTranslucent', Color=lin(60, 72, 28))
    mx = t.n('ShaderNodeMixShader'); mx.inputs[0].default_value = 0.25
    t.l(b.outputs[0], mx.inputs[1]); t.l(tr.outputs[0], mx.inputs[2])
    return t.done(mx)


def materials():
    M = {}
    M['hull'] = mat_hull_wood()
    M['deck'] = mat_deck()
    M['darkwood'] = mat_darkwood()
    M['canvas'] = mat_canvas()
    M['rope'] = mat_simple('rope', lin(74, 58, 40), 0.85, nscale=40.0, namt=0.3)
    M['brass'] = mat_brass()
    M['rubber'] = mat_simple('rubber', lin(18, 18, 19), 0.7, nscale=8.0, namt=0.2)
    M['lantern_gold'] = mat_emit('lantern_gold', tuple(0.55 * a + 0.45 * b for a, b in zip(GOLD[:3], LANTERN[:3])) + (1,), 26.0)
    M['lantern_amber'] = mat_emit('lantern_amber', LANTERN, 22.0)
    M['bulb_warm'] = mat_emit('bulb_warm', WARMW, 20.0)
    M['bulb_amber'] = mat_emit('bulb_amber', AMBER, 34.0)
    M['bulb_cyan'] = mat_emit('bulb_cyan', CYAN, 26.0)
    M['bulb_azure'] = mat_emit('bulb_azure', AZURE, 34.0)
    M['bulb_magenta'] = mat_emit('bulb_magenta', MAGENTA, 30.0)
    M['cabin_win'] = mat_emit('cabin_win', WARMW2, 5.0)
    M['water'] = mat_water()
    M['carpet'] = mat_carpet()
    M['cushion'] = mat_cushion()
    M['plastic'] = mat_simple('plastic', lin(28, 52, 96), 0.45, nscale=3.0, namt=0.12)
    M['seawall'] = mat_stone_wall()
    M['paving'] = mat_paving()
    M['grass'] = mat_simple('grass', lin(34, 40, 24), 0.9, nscale=0.4, namt=0.3)
    M['asphalt'] = mat_simple('asphalt', lin(36, 36, 38), 0.7, nscale=0.3, namt=0.2)
    M['land'] = mat_simple('land', lin(54, 50, 44), 0.85, nscale=0.02, namt=0.3)
    M['lampmetal'] = mat_simple('lampmetal', lin(58, 60, 62), 0.4, metal=0.7, nscale=3.0)
    M['lamp_emit'] = mat_emit('lamp_emit', WARMW, 40.0)
    M['roadlamp_emit'] = mat_emit('roadlamp_emit', (1.0, 0.80, 0.58, 1), 30.0)
    M['trunk'] = mat_trunk()
    M['frond'] = mat_frond()
    M['concrete'] = mat_simple('concrete', lin(150, 142, 128), 0.7, nscale=0.5, namt=0.2)
    M['led_azure'] = mat_emit('led_azure', AZURE, 9.0)
    M['led_cyan'] = mat_emit('led_cyan', CYAN, 7.0)
    M['led_magenta'] = mat_emit('led_magenta', MAGENTA, 6.0)
    M['led_amber'] = mat_emit('led_amber', AMBER, 9.0)
    M['led_warm'] = mat_emit('led_warm', WARMW, 7.0)
    M['led_azure_soft'] = mat_emit('led_azure_soft', tuple(0.6 * a + 0.4 * b for a, b in zip(AZURE[:3], (1, 1, 1))) + (1,), 1.6)
    M['aviation'] = mat_emit('aviation', (1.0, 0.86, 0.66, 1.0), 90.0)
    M['spire'] = mat_spire()
    M['lowrise'] = mat_facade('lowrise', 11, lit=0.36, warm=0.8, fh=3.4, bay=2.3, panel=lin(150, 136, 114), estr=0.9)
    M['midrise'] = mat_facade('midrise', 23, lit=0.4, warm=0.7, fh=3.6, bay=1.8, panel=lin(110, 108, 104), estr=1.0)
    return M


# ----------------------------------------------------------------------------------------------------------------
# dhows
# ----------------------------------------------------------------------------------------------------------------
def hull_pt(L, B, s, t):
    D = L / 17.0
    s = np.asarray(s, float); t = np.asarray(t, float)
    zk = -1.45 * D * (1 - 0.9 * ss(0.80, 1.0, s) - 1.1 * ss(0.16, 0.0, s))
    zs = 1.45 * D + 1.5 * D * ss(0.5, 1.0, s) ** 1.5 + 1.0 * D * ss(0.4, 0.0, s)
    w = np.where(s < 0.45, 0.58 + 0.42 * np.sin(np.pi / 2 * np.clip(s / 0.45, 0, 1)),
                 np.cos(np.pi / 2 * np.clip((s - 0.45) / 0.55, 0, 1)) ** 0.85)
    w = np.maximum(w, 0.012)
    sec = np.sin(np.pi / 2 * t) ** 0.62 * (1 + 0.04 * t)
    hb = 0.5 * B * w * sec
    x = -0.5 * L + 0.8 * L * s + 0.2 * L * ss(0.62, 1.0, s) * t ** 1.15 - 0.05 * L * ss(0.25, 0.0, s) * t
    z = zk + (zs - zk) * t
    return x, hb, z, zk, zs


def deck_at(L, B, s):
    D = L / 17.0
    _, _, _, zk, zs = hull_pt(L, B, s, 1.0)
    zd = zs - 0.62 * D
    td = (zd - zk) / (zs - zk)
    x, hb, z, _, _ = hull_pt(L, B, s, td)
    return float(x), float(hb), float(zd)


def build_hull(name, M, L, B, nS, nT, tyres=False):
    s = np.linspace(0, 1, nS + 1)[:, None]
    j = np.arange(-nT, nT + 1)[None, :]
    tt = np.abs(j) / nT
    x, hb, z, _, _ = hull_pt(L, B, s, tt)
    y = np.sign(j) * hb
    V = np.stack(np.broadcast_arrays(x, y, z), -1)
    nJ = 2 * nT + 1
    idx = lambda i, jj: i * nJ + jj
    faces = [(idx(i, jj), idx(i + 1, jj), idx(i + 1, jj + 1), idx(i, jj + 1)) for i in range(nS) for jj in range(nJ - 1)]
    # orientation check on the starboard side at mid-length
    fi = (nS // 2) * (nJ - 1) + nT + nT // 2
    a, b, c = (V.reshape(-1, 3)[k] for k in faces[fi][:3])
    if np.cross(b - a, c - a)[1] < 0:
        faces = [f[::-1] for f in faces]
    tr = [idx(0, jj) for jj in range(nJ)]
    a, b, c = (V.reshape(-1, 3)[k] for k in tr[:3])
    faces.append(tuple(tr))
    hs = np.broadcast_to(s * L, (nS + 1, nJ)).ravel()
    ht = np.broadcast_to(tt, (nS + 1, nJ)).ravel()
    hsn = np.broadcast_to(s if tyres else np.full_like(s, -5.0), (nS + 1, nJ)).ravel()   # 0..1 along hull; -5: no fenders
    ob = mesh_object(name, V.reshape(-1, 3), faces, [M['hull']], smooth=True, attrs={'hs': hs, 'ht': ht, 'hsn': hsn})
    so = ob.modifiers.new('solid', 'SOLIDIFY')
    so.thickness = 0.07 * L / 17.0; so.offset = 0.0; so.use_even_offset = True
    return ob


def lantern(mb, hook, mi_glass, mi_brass, sc=1.0, drop=0.28):
    hook = np.asarray(hook, float)
    top = hook - (0, 0, drop * sc)
    mb.tube(hook, top, 0.008 * sc, n=4, mi=mi_brass)
    c = top - (0, 0, 0.19 * sc)
    mb.tube(top - (0, 0, 0.0), top - (0, 0, 0.07 * sc), 0.03 * sc, 0.12 * sc, n=8, mi=mi_brass)      # cap
    mb.tube(c - (0, 0, 0.12 * sc), c + (0, 0, 0.12 * sc), 0.085 * sc, n=8, mi=mi_glass)                 # glass
    mb.tube(c - (0, 0, 0.16 * sc), c - (0, 0, 0.12 * sc), 0.11 * sc, 0.1 * sc, n=8, mi=mi_brass)        # base
    for k in range(6):
        a = TAU * k / 6
        o = np.array([math.cos(a), math.sin(a), 0.0]) * 0.095 * sc
        mb.beam(c + o - (0, 0, 0.13 * sc), c + o + (0, 0, 0.12 * sc), 0.012 * sc, mi=mi_brass)
    return c


def point_light(name, loc, power, col, radius, parent=None, shadow=True):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.use_shadow = shadow
    ld.energy = power
    ld.color = col[:3]
    ld.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, ld)
    ob.location = tuple(float(c) for c in loc)
    link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def build_dhow(name, M, L, B, loc, heading, detail, palette, phase, lantern_mat='lantern_amber', nlights=0,
               bob=1.0):
    D = L / 17.0
    root = bpy.data.objects.new(name, None)
    link(root)
    root.location = (loc[0], loc[1], 0.0)
    root.rotation_euler = (0.0, 0.0, math.radians(heading))
    p1, p2, p3 = phase
    add_driver(root, 'location', 2, f'{0.035 * bob:.4f}*sin(2*{W300}+{p1:.3f})+{0.012 * bob:.4f}*sin(5*{W300}+{p2:.3f})')
    add_driver(root, 'rotation_euler', 0, f'{math.radians(1.1) * bob:.5f}*sin(3*{W300}+{p2:.3f})')
    add_driver(root, 'rotation_euler', 1, f'{math.radians(0.35) * bob:.5f}*sin(2*{W300}+{p3:.3f})')
    # which side faces the camera (camera near the origin)
    hr = math.radians(heading)
    ly = np.array([-math.sin(hr), math.cos(hr)])
    vis = 1.0 if np.dot(ly, -np.asarray(loc[:2], float)) > 0 else -1.0

    nS, nT = {'hero': (72, 16), 'near': (60, 14), 'mid': (36, 9), 'far': (20, 6)}[detail]
    hull = build_hull(name + '_hull', M, L, B, nS, nT, tyres=detail in ('hero', 'near'))
    hull.parent = root

    mats = [M['deck'], M['darkwood'], M['canvas'], M['rope'], M['brass'], M['rubber'], M[lantern_mat],
            M['bulb_warm'], M['bulb_amber'], M['bulb_cyan'], M['bulb_azure'], M['bulb_magenta'], M['cabin_win'],
            M['hull'], M['carpet'], M['cushion'], M['plastic']]
    DECK, DW, CANV, ROPE, BRASS, RUB, LGL, BW, BA, BC, BAZ, BM, CWIN, HW, CARP, CUSH, PLAS = range(17)
    pal_idx = {'w': BW, 'a': BA, 'c': BC, 'z': BAZ, 'm': BM}
    mb = MB()
    fine = detail in ('hero', 'near')

    # deck
    sd = np.linspace(0.015, 0.985, 40 if fine else 16)
    dk = [deck_at(L, B, s) for s in sd]
    verts = []
    for x, hb, zd in dk:
        verts += [(x, -hb + 0.03, zd), (x, hb - 0.03, zd)]
    faces = [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(dk) - 1)]
    mb.add(verts, faces, DECK)

    # gunwale cap and rub rails
    srail = np.linspace(0.006, 0.99, 64 if fine else 20)
    for tr_, w_, h_, off in ((1.0, 0.16, 0.08, 0.0), (0.86, 0.09, 0.11, 0.045), (0.70, 0.08, 0.1, 0.04)):
        if tr_ < 1.0 and not fine:
            continue
        x, hb, z, _, _ = hull_pt(L, B, srail, tr_)
        for sg in (-1, 1):
            pts = np.stack([x, sg * (hb + off), z + (0.03 if tr_ == 1.0 else 0.0)], 1)
            for a, b in zip(pts[:-1], pts[1:]):
                mb.beam(a, b, w_ * D, DW, h=h_ * D)

    # stem head (the raked bow post rises above the sheer) and transom cap
    xb, _, zb, zkb, zsb = hull_pt(L, B, 1.0, 1.0)
    xk0, _, _, _, _ = hull_pt(L, B, 1.0, 0.0)
    rk = np.array([float(xb - xk0), 0.0, float(zsb - zkb)]); rk /= np.linalg.norm(rk)
    stem_top = np.array([float(xb), 0.0, float(zb)]) + rk * 1.1 * D
    mb.beam((float(xb), 0, float(zb) - 0.4 * D), stem_top, 0.2 * D, DW)
    xs0, hbs, zst, _, _ = hull_pt(L, B, 0.0, 1.0)
    mb.beam((float(xs0), -float(hbs), float(zst) + 0.06), (float(xs0), float(hbs), float(zst) + 0.06), 0.18 * D, DW, h=0.12 * D)
    stern_post_top = np.array([float(xs0) - 0.05, 0.0, float(zst) + 1.2 * D])
    mb.beam((float(xs0), 0, float(zst)), stern_post_top, 0.12 * D, DW)

    # aft cabin with lit windows
    xa, hba, zda = deck_at(L, B, 0.04)
    xc1, hbc, zdc = deck_at(L, B, 0.21)
    cw = 2 * 0.78 * deck_at(L, B, 0.12)[1]
    zc = max(zda, zdc)
    mb.box(((xa + xc1) / 2, 0, zc + 0.55 * D), (xc1 - xa, cw, 1.3 * D), mi=HW)
    mb.box(((xa + xc1) / 2, 0, zc + 1.24 * D), (xc1 - xa + 0.3, cw + 0.3, 0.09 * D), mi=DW)
    if detail in ('hero', 'near'):
        for j, R in enumerate((0.3, 0.25, 0.2)):
            mb.torus((xa + 0.3 * (xc1 - xa), 0.25 * cw, zc + 1.3 * D + 0.05 * j), (0, 0, 1), R * D, 0.03 * D, mi=ROPE, nu=12, nv=5)
        mb.box((xa + 0.65 * (xc1 - xa), -0.2 * cw, zc + 1.42 * D), (0.6 * D, 0.45 * D, 0.28 * D), rz=0.2, mi=CANV)
    for k in range(3):
        xw = xa + (k + 0.5) / 3 * (xc1 - xa)
        for sg in (-1, 1):
            mb.box((xw, sg * (cw / 2 + 0.005), zc + 0.75 * D), (0.42 * D, 0.03, 0.3 * D), mi=CWIN)
    # canopy (awning) on four posts over the mid-aft deck
    xq0, hq0, zq0 = deck_at(L, B, 0.23)
    xq1, hq1, zq1 = deck_at(L, B, 0.45)
    zcan = max(zq0, zq1) + 2.1 * D
    hw = 0.92 * min(hq0, hq1)
    nu, nv = 8, 6
    cv = []
    for i in range(nu + 1):
        for k in range(nv + 1):
            u = i / nu; v = k / nv
            cv.append((xq0 + u * (xq1 - xq0), -hw + v * 2 * hw, zcan - 0.14 * D * math.sin(math.pi * v) * (0.5 + 0.5 * math.sin(math.pi * u))))
    cf = [(i * (nv + 1) + k, (i + 1) * (nv + 1) + k, (i + 1) * (nv + 1) + k + 1, i * (nv + 1) + k + 1)
          for i in range(nu) for k in range(nv)]
    mb.add(cv, cf, CANV)
    for xx, zz in ((xq0, zq0), (xq1, zq1)):
        for sg in (-1, 1):
            mb.tube((xx, sg * hw, zz), (xx, sg * hw, zcan), 0.045 * D, n=6, mi=DW)
    if detail in ('hero', 'near'):
        # canopy valance hanging along both edges
        for sg in (-1, 1):
            mb.box(((xq0 + xq1) / 2, sg * hw, zcan - 0.13 * D), (xq1 - xq0 + 0.1, 0.02, 0.24 * D), mi=CANV)
        # majlis under the awning: carpet, floor bolsters along both sides, back cushions, a brass tray
        zm = max(zq0, zq1) + 0.02
        cwid = 1.7 * hw
        mb.box(((xq0 + xq1) / 2, 0, zm + 0.015), (xq1 - xq0 - 0.2, cwid, 0.03), mi=CARP)
        nback = max(2, int((xq1 - xq0 - 0.5) / (0.72 * D)))
        for sg in (-1, 1):
            yb = sg * (cwid / 2 - 0.3 * D)
            mb.box(((xq0 + xq1) / 2, yb, zm + 0.14 * D), (xq1 - xq0 - 0.5, 0.56 * D, 0.22 * D), mi=CUSH)
            for k in range(nback):
                xk = xq0 + 0.25 + (k + 0.5) * (xq1 - xq0 - 0.5) / nback
                mb.box((xk, sg * (cwid / 2 - 0.06 * D), zm + 0.42 * D), (0.62 * D, 0.16 * D, 0.46 * D),
                       rz=0.05 * ((k % 3) - 1), mi=CUSH)
        xt = (xq0 + xq1) / 2
        mb.tube((xt, 0, zm + 0.03), (xt, 0, zm + 0.2 * D), 0.12 * D, n=8, mi=DW)
        mb.tube((xt, 0, zm + 0.2 * D), (xt, 0, zm + 0.23 * D), 0.38 * D, n=16, mi=BRASS)
        # cargo forward of the main mast: lashed crates, a plastic water drum, coiled lines
        xc_, hc_, zcd = deck_at(L, B, 0.70)
        for (dx, dy, dz, sx, sy, sz, rz) in ((0.0, -0.45, 0.0, 0.75, 0.6, 0.5, 0.05), (0.15, 0.35, 0.0, 0.7, 0.62, 0.55, -0.08),
                                             (0.05, -0.4, 0.5, 0.6, 0.5, 0.42, 0.12), (-0.8, 0.0, 0.0, 0.55, 0.45, 0.4, 0.3)):
            mb.box((xc_ + dx * D, dy * D, zcd + (dz + sz / 2) * D), (sx * D, sy * D, sz * D), rz=rz, mi=DW)
        xd_, _, zdd = deck_at(L, B, 0.64)
        mb.tube((xd_, 0.55 * D, zdd), (xd_, 0.55 * D, zdd + 0.85 * D), 0.28 * D, n=12, mi=PLAS)
        for (sk, yk) in ((0.8, -0.3), (0.5, -0.9)):
            xr_, _, zr_ = deck_at(L, B, sk)
            for j, R in enumerate((0.36, 0.31, 0.26, 0.2)):
                mb.torus((xr_, yk * D, zr_ + 0.04 + 0.055 * j), (0, 0, 1), R * D, 0.035 * D, mi=ROPE, nu=14, nv=5)

    # masts (raked forward), yards with furled sails
    def mast(s, H, rake_deg, r0):
        xm, _, zm = deck_at(L, B, s)
        rr = math.radians(rake_deg)
        base = np.array([xm, 0.0, zm])
        top = base + H * np.array([math.sin(rr), 0.0, math.cos(rr)])
        mb.tube(base - (0, 0, 0.3), top, r0, r0 * 0.55, n=10, mi=DW)
        return top
    mtop = mast(0.6, 0.72 * L, 7.0, 0.16 * D)
    ztop = mast(0.25, 0.44 * L, 3.0, 0.11 * D)

    def yard(top, fwd, aft, angle_deg, r, sail_r):
        a = math.radians(angle_deg)
        d = np.array([math.cos(a), 0.0, -math.sin(a)])
        piv = top - (0, 0, 0.7 * D) + (0, 0.28 * D, 0)
        pf = piv + d * fwd; pa = piv - d * aft
        mb.tube(piv, pf, r, r * 0.45, n=8, mi=DW)
        mb.tube(piv, pa, r, r * 0.5, n=8, mi=DW)
        # furled sail hangs just under the yard, thickest in the middle
        segs = 10
        for k in range(segs):
            u0 = -0.8 + 1.65 * k / segs; u1 = -0.8 + 1.65 * (k + 1) / segs
            rr0 = sail_r * (0.35 + 0.65 * math.sin(math.pi * (k / segs))); rr1 = sail_r * (0.35 + 0.65 * math.sin(math.pi * ((k + 1) / segs)))
            q0 = piv + d * (u0 * (fwd if u0 > 0 else aft)) - (0, 0, 0.75 * sail_r)
            q1 = piv + d * (u1 * (fwd if u1 > 0 else aft)) - (0, 0, 0.75 * sail_r)
            mb.tube(q0, q1, rr0, rr1, n=8, mi=CANV, cap=False)
        return pf, pa
    yf, ya = yard(mtop, 0.55 * L, 0.42 * L, 21.0, 0.14 * D, 0.26 * D)
    yard(ztop, 0.3 * L, 0.26 * L, 18.0, 0.09 * D, 0.17 * D)

    # standing rigging
    xg, hg, zg, _, _ = hull_pt(L, B, 0.5, 1.0)
    stays = [(mtop, stem_top), (mtop, ztop), (ztop, stern_post_top)]
    for sg in (-1, 1):
        stays.append((mtop - (0, 0, 0.3), np.array([float(xg), sg * float(hg), float(zg)])))
        stays.append((ztop - (0, 0, 0.2), np.array([float(deck_at(L, B, 0.2)[0]), sg * float(hg) * 0.9, float(zg) + 0.4])))
    stays.append((yf, stem_top + (0.5 * D, 0, 0)))
    for a, b in stays:
        mb.tube(a, b, 0.013 * D, n=4, mi=ROPE, cap=False)

    # festoon bulb strings
    spacing = 0.42 * D if fine else 0.7 * D
    rb = (0.032 if fine else 0.07) * D
    runs = [(stem_top, mtop, 0.5), (mtop, ztop, 0.35), (ztop, stern_post_top, 0.3), (mtop, ya, 0.3), (yf, mtop, 0.25)]
    k = 0
    for a, b, sag in runs:
        n = max(3, int(np.linalg.norm(np.asarray(b) - np.asarray(a)) / spacing))
        pts = catenary(a, b, sag * D, n)
        if fine:
            mb.polyline(pts, 0.006, mi=ROPE, n=4)
        for p in pts[1:-1]:
            mb.ball(p - (0, 0, rb * 1.4), rb, mi=pal_idx[palette[k % len(palette)]], nu=6, nv=4)
            k += 1

    lights_at = []
    if fine:
        # fenders: old tyres along the camera-facing side
        for s in (0.3, 0.42, 0.55, 0.67):
            x, hb, z, _, _ = hull_pt(L, B, s, 0.8)
            x1, hb1, z1, _, _ = hull_pt(L, B, s, 1.0)
            c = np.array([float(x), vis * (float(hb) + 0.14 * D), float(z)])
            mb.torus(c, (0, 1, 0), 0.34 * D, 0.12 * D, mi=RUB)
            mb.tube(c + (0, 0, 0.3 * D), (float(x1), vis * float(hb1), float(z1)), 0.012, n=4, mi=ROPE, cap=False)
        # anchor line from the forefoot and a stern line into the water
        mb.tube((0.36 * L, 0, 0.6 * D), (0.36 * L + 7.0 * D, 0.6, -1.2), 0.02 * D, n=5, mi=ROPE)
        mb.tube((float(xs0), 0.0, float(zst)), (float(xs0) - 6.5 * D, -vis * 2.0, -1.0), 0.02 * D, n=5, mi=ROPE)
        # lanterns: two on outboard brackets on the camera side, one under the awning, one at the stem
        for s in (0.31, 0.53):
            x, hb, z, _, _ = hull_pt(L, B, s, 1.0)
            base = np.array([float(x), vis * float(hb), float(z) + 0.05])
            arm = base + (0, vis * 0.5 * D, 0.32 * D)
            mb.beam(base, arm, 0.045 * D, DW)
            lights_at.append(lantern(mb, arm, LGL, BRASS, D))
        lights_at.append(lantern(mb, ((xq0 + xq1) / 2, 0.0, zcan - 0.12 * D), LGL, BRASS, D, drop=0.35))
        lights_at.append(lantern(mb, stem_top - (0.05, 0, 0.05), LGL, BRASS, D, drop=0.22))
    else:
        # one simple lantern glow at the stern for distant boats
        mb.ball(stern_post_top - (0, 0, 0.4 * D), 0.12 * D, mi=LGL, nu=6, nv=4)
    parts = mb.build(name + '_parts', mats)
    parts.parent = root
    for i, c in enumerate(lights_at[:nlights]):
        point_light(f'{name}_lantern{i}', c, 70.0 if i < 2 else 40.0, LANTERN, 0.06, parent=root)
    return root


# ----------------------------------------------------------------------------------------------------------------
# water, sky, haze
# ----------------------------------------------------------------------------------------------------------------
def build_water(M):
    S = 9000.0
    v = [(-S, -400.0, 0.0), (S, -400.0, 0.0), (S, S, 0.0), (-S, S, 0.0)]
    ob = mesh_object('water', v, [(0, 1, 2, 3)], [M['water']])
    return ob


def build_world(scene):
    w = bpy.data.worlds.new('night')
    scene.world = w
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    cr = ramp.color_ramp
    cr.interpolation = 'B_SPLINE'
    stops = [(0.0, (0.050, 0.030, 0.050, 1)), (0.035, (0.028, 0.019, 0.046, 1)), (0.13, (0.011, 0.010, 0.030, 1)),
             (0.5, (0.0032, 0.0038, 0.011, 1))]
    cr.elements[0].position = stops[0][0]; cr.elements[0].color = stops[0][1]
    cr.elements[1].position = stops[-1][0]; cr.elements[1].color = stops[-1][1]
    for pos, col in stops[1:-1]:
        e = cr.elements.new(pos); e.color = col
    nt.links.new(sep.outputs[2], ramp.inputs[0])
    # thin high cloud catching the city glow
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (1.0, 1.0, 5.0)
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 2.2
    nz.inputs['Detail'].default_value = 3.0; nz.inputs['Roughness'].default_value = 0.6
    nt.links.new(mp.outputs[0], nz.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = 0.42; mr.inputs['From Max'].default_value = 0.72
    mr.inputs['To Min'].default_value = 0.8; mr.inputs['To Max'].default_value = 1.45
    nt.links.new(nz.outputs['Fac'], mr.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'
    mul.inputs[0].default_value = 1.0
    nt.links.new(ramp.outputs[0], mul.inputs[6])
    cm = nt.nodes.new('ShaderNodeCombineColor')
    for i in range(3):
        nt.links.new(mr.outputs[0], cm.inputs[i])
    nt.links.new(cm.outputs[0], mul.inputs[7])
    bg = nt.nodes.new('ShaderNodeBackground')
    bg.inputs['Strength'].default_value = 1.0
    nt.links.new(mul.outputs[2], bg.inputs['Color'])
    try:
        w.cycles.sampling_method = 'NONE'     # dim night sky: not worth a shadow ray per bounce
    except Exception:
        pass
    out = nt.nodes.new('ShaderNodeOutputWorld')
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    # moonlight: weak, cool, from behind the camera's right shoulder
    ld = bpy.data.lights.new('moon', 'SUN')
    ld.energy = 0.16
    ld.color = (0.72, 0.80, 1.0)
    ld.angle = math.radians(0.6)
    sun = bpy.data.objects.new('moon', ld)
    sun.rotation_euler = (math.radians(52), 0.0, math.radians(-145))
    link(sun)
    # off-screen corniche floodlight behind the camera: soft warm fill that lets the hulls read as wood
    fl = bpy.data.lights.new('quay_fill', 'AREA')
    fl.shape = 'RECTANGLE'; fl.size = 8.0; fl.size_y = 2.0
    fl.energy = 5500.0
    fl.color = (1.0, 0.74, 0.50)
    fo = bpy.data.objects.new('quay_fill', fl)
    fo.location = (-3.0, -32.0, 6.5)
    d = np.array([-2.0, 40.0, 0.8]) - np.array(fo.location)
    from mathutils import Vector
    fo.rotation_mode = 'QUATERNION'
    fo.rotation_quaternion = Vector(-d).to_track_quat('Z', 'Y')
    link(fo)


def build_haze():
    t = NT('haze')
    vol = t.n('ShaderNodeVolumePrincipled')
    vol.inputs['Color'].default_value = (0.62, 0.56, 0.82, 1)
    vol.inputs['Density'].default_value = 0.00032
    vol.inputs['Anisotropy'].default_value = 0.45
    t.l(vol.outputs[0], t.out.inputs['Volume'])
    x0, x1, y0, y1, z0, z1 = -3200.0, 3600.0, 14.0, 4600.0, -2.0, 900.0
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    ob = mesh_object('haze', v, MB.BOXF, [t.m])
    ob.visible_shadow = False
    return ob


# ----------------------------------------------------------------------------------------------------------------
# shore: sea wall, corniche promenade, lamps, palms, roads, land
# ----------------------------------------------------------------------------------------------------------------
def ring_strip(name, mat, r0, r1, z0, z1, th0=TH0, th1=TH1, n=720, uvscale=1.0):
    th = np.linspace(th0, th1, n)
    c, s = np.cos(th), np.sin(th)
    p0 = np.stack([BAY_C[0] + r0 * c, BAY_C[1] + r0 * s, np.full(n, z0)], 1)
    p1 = np.stack([BAY_C[0] + r1 * c, BAY_C[1] + r1 * s, np.full(n, z1)], 1)
    V = np.vstack([p0, p1])
    arc = th * BAY_R
    w = math.hypot(r1 - r0, z1 - z0)
    uv = np.vstack([np.stack([arc, np.zeros(n)], 1), np.stack([arc, np.full(n, w)], 1)]) * uvscale
    if r0 == r1:      # vertical: v = height above z0 (for the wet band)
        uv = np.vstack([np.stack([arc, np.full(n, z0)], 1), np.stack([arc, np.full(n, z1)], 1)])
    F = [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)]
    return mesh_object(name, V, F, [mat], uvs=uv)


def palm_mesh(name, M, rng):
    mb = MB()
    H = rng.uniform(8.5, 11.5)
    lean = rng.uniform(0.2, 0.9)
    la = rng.uniform(0, TAU)
    nseg = 10
    pts = []
    for i in range(nseg + 1):
        z = H * i / nseg
        o = lean * (z / H) ** 2
        pts.append(np.array([o * math.cos(la), o * math.sin(la), z]))
    for i in range(nseg):
        r0 = 0.30 - 0.1 * i / nseg + (0.08 if i == 0 else 0.0)
        r1 = 0.30 - 0.1 * (i + 1) / nseg
        mb.tube(pts[i], pts[i + 1], r0, r1, n=8, mi=0, cap=False)
    top = pts[-1]
    mb.ball(top + (0, 0, 0.1), 0.45, mi=0, nu=8, nv=5)
    nf = 15
    for f in range(nf):
        az = TAU * f / nf + rng.uniform(-0.15, 0.15)
        el = rng.uniform(-0.55, 0.75) if f % 3 else rng.uniform(-0.1, 0.4)
        Lf = rng.uniform(3.4, 4.4)
        dirh = np.array([math.cos(az), math.sin(az), 0.0])
        side = np.array([-math.sin(az), math.cos(az), 0.0])
        spine = []
        ns = 14
        for k in range(ns + 1):
            d = Lf * k / ns
            p = top + dirh * d * math.cos(el) + np.array([0, 0, d * math.sin(el) - 0.42 * d * d / Lf])
            spine.append(p)
        for k in range(ns):
            mb.beam(spine[k], spine[k + 1], 0.05, mi=1, h=0.02)
        for k in range(2, ns + 1):
            d = Lf * k / ns
            ll = 0.95 * math.sin(math.pi * min(1.0, d / Lf * 0.95)) + 0.12
            along = spine[k] - spine[k - 1]; along /= np.linalg.norm(along)
            for sg in (-1, 1):
                tip = spine[k] + side * sg * ll * 0.85 + along * 0.3 * ll - np.array([0, 0, 0.35 * ll])
                w = 0.06
                q = [spine[k], spine[k] + along * w * 1.5, tip + along * 0.02, tip]
                mb.add(q, [(0, 1, 2, 3)], 1)
    return mb.build(name, [M['trunk'], M['frond']], smooth=False)


def build_shore(M, rng):
    R = BAY_R
    ring_strip('seawall', M['seawall'], R, R, -1.0, 1.9, n=900)
    ring_strip('coping', M['concrete'], R - 0.15, R + 0.7, 1.95, 1.95, n=900)
    ring_strip('coping_face', M['concrete'], R - 0.15, R - 0.15, 1.75, 1.95, n=900)
    ring_strip('promenade', M['paving'], R + 0.7, R + 15.0, 1.9, 1.9, n=900)
    ring_strip('lawn', M['grass'], R + 15.0, R + 30.0, 1.85, 1.85, n=600)
    ring_strip('road', M['asphalt'], R + 30.0, R + 50.0, 1.8, 1.8, n=600)
    # land behind: near-square cells (long sliver triangles would wreck the BVH), the bay mouth stays open water
    nth = 320
    rr = (R + 50.0) * (1.0 + (TH1 - TH0) / nth) ** np.arange(0, 400)
    rr = rr[rr < R + 4300.0]
    th = np.linspace(TH0, TH1, nth + 1)
    X = BAY_C[0] + rr[:, None] * np.cos(th)[None, :]
    Y = BAY_C[1] + rr[:, None] * np.sin(th)[None, :]
    V = np.stack([X, Y, np.full_like(X, 1.8)], -1).reshape(-1, 3)
    nr, nc = len(rr), nth + 1
    F = [(i * nc + j, i * nc + j + 1, (i + 1) * nc + j + 1, (i + 1) * nc + j) for i in range(nr - 1) for j in range(nc - 1)]
    mesh_object('land', V, F, [M['land']])

    # corniche lamps every 30 m along the water's edge
    lamps = MB()
    arc = (TH1 - TH0) * R
    nl = int(arc / 30.0)
    for i in range(nl):
        th = TH0 + (i + 0.5) / nl * (TH1 - TH0)
        x, y = shore_pt(th, 1.6)
        c, s = math.cos(th), math.sin(th)
        base = np.array([x, y, 1.9])
        top = base + (0, 0, 8.6)
        lamps.tube(base, top, 0.11, 0.07, n=8, mi=0)
        lamps.tube(base, base + (0, 0, 0.6), 0.2, 0.16, n=8, mi=0)
        tg = np.array([-s, c, 0.0])
        for sg in (-1, 1):
            head = top + tg * sg * 0.9 - (0, 0, 0.05)
            lamps.beam(top, head, 0.06, mi=0)
            lamps.box(head + (0, 0, 0.06), (0.55, 0.55, 0.16), rz=th, mi=0)
            lamps.box(head - (0, 0, 0.04), (0.42, 0.42, 0.04), rz=th, mi=1)
        # (no point lights here: at 500 m+ their pools on the promenade are invisible; heads are emissive)
    # street lamps on the road behind (emissive only)
    nr = int((TH1 - TH0) * (R + 40) / 42.0)
    for i in range(nr):
        th = TH0 + (i + 0.3) / nr * (TH1 - TH0)
        x, y = shore_pt(th, 40.0)
        base = np.array([x, y, 1.8])
        lamps.tube(base, base + (0, 0, 11.0), 0.12, 0.08, n=6, mi=0)
        lamps.box(base + (0, 0, 11.0), (0.7, 0.35, 0.12), rz=th, mi=2)
    lamps.build('corniche_lamps', [M['lampmetal'], M['lamp_emit'], M['roadlamp_emit']])

    # palms
    variants = [palm_mesh(f'palm_v{k}', M, rng) for k in range(4)]
    for ob in variants:
        ob.hide_render = True; ob.hide_viewport = True
    npalm = int(arc / 21.0)
    for i in range(npalm):
        th = TH0 + (i + rng.uniform(0.2, 0.8)) / npalm * (TH1 - TH0)
        for d in ((8.0,) if i % 2 else (8.0, 22.0)):
            x, y = shore_pt(th, d + rng.uniform(-0.6, 0.6))
            src = variants[int(rng.integers(0, 4))]
            ob = bpy.data.objects.new(f'palm{i}_{int(d)}', src.data)
            ob.location = (x, y, 1.85)
            ob.rotation_euler = (0, 0, rng.uniform(0, TAU))
            sc = rng.uniform(0.85, 1.15)
            ob.scale = (sc, sc, sc)
            link(ob)


# ----------------------------------------------------------------------------------------------------------------
# city: towers across the bay, low/mid-rise along the corniche
# ----------------------------------------------------------------------------------------------------------------
class UVB:
    def __init__(self):
        self.v = []; self.f = []; self.uv = []; self.mi = []; self.n = 0

    def prism(self, rings, uoff=0.0, cap=True, mi=0, vbase=None):
        """rings: list of (pts (N,2) world xy, z), z a scalar or one height per point (slanted tops).
        Seam vertices duplicated so u runs 0..perimeter; v = metres above vbase (default: the first ring)."""
        N = len(rings[0][0])
        base = self.n
        z00 = float(np.min(rings[0][1])) if vbase is None else vbase
        for pts, z in rings:
            pts = np.asarray(pts, float)
            zz = np.broadcast_to(np.asarray(z, float), (N,))
            P = np.vstack([pts, pts[:1]]); Z = np.concatenate([zz, zz[:1]])
            seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
            u = np.concatenate([[0], np.cumsum(seg)]) + uoff
            for (x, y), zi, uu in zip(P, Z, u):
                self.v.append((x, y, zi)); self.uv.append((uu, zi - z00))
        self.n += len(rings) * (N + 1)
        for k in range(len(rings) - 1):
            for i in range(N):
                a = base + k * (N + 1) + i
                b = base + (k + 1) * (N + 1) + i
                self.f.append((a, a + 1, b + 1, b)); self.mi.append(mi)
        if cap:
            pts, z = rings[-1]
            zz = np.broadcast_to(np.asarray(z, float), (N,))
            c0 = self.n
            for (x, y), zi in zip(pts, zz):
                self.v.append((x, y, zi)); self.uv.append((0.0, -100.0))
            self.n += N
            self.f.append(tuple(range(c0, c0 + N))); self.mi.append(mi)

    def build(self, name, mats):
        if not self.v:
            return None
        return mesh_object(name, self.v, self.f, mats, mat_idx=self.mi, uvs=self.uv)


def chamfer_rect(w, d, c):
    hw, hd = w / 2, d / 2
    return np.array([(-hw + c, -hd), (hw - c, -hd), (hw, -hd + c), (hw, hd - c), (hw - c, hd), (-hw + c, hd),
                     (-hw, hd - c), (-hw, -hd + c)])


def ellipse(rx, ry, n=32):
    a = np.linspace(0, TAU, n, endpoint=False)
    return np.stack([rx * np.cos(a), ry * np.sin(a)], 1)


def rounded_tri(side, rc, n=5):
    R0 = side / math.sqrt(3)
    pts = []
    for k in range(3):
        a0 = math.pi / 2 + TAU * k / 3
        cc = np.array([math.cos(a0), math.sin(a0)]) * (R0 - 2 * rc)
        for j in range(n):
            a = a0 - math.pi / 3 + (2 * math.pi / 3) * j / (n - 1)
            pts.append(cc + rc * np.array([math.cos(a), math.sin(a)]))
    return np.array(pts)


def xf(pts, ang, sc, cx, cy):
    c, s = math.cos(ang), math.sin(ang)
    p = np.asarray(pts) * sc
    return np.stack([p[:, 0] * c - p[:, 1] * s + cx, p[:, 0] * s + p[:, 1] * c + cy], 1)


def band(mb, pts, z0, z1, mi, grow=0.25):
    """Thin LED band hugging a ring of the facade."""
    P = np.asarray(pts, float)
    cen = P.mean(0)
    d = P - cen
    d = d / np.linalg.norm(d, axis=1, keepdims=True)
    Q = P + d * grow
    N = len(Q)
    verts = [(x, y, z0) for x, y in Q] + [(x, y, z1) for x, y in Q]
    faces = [(i, (i + 1) % N, N + (i + 1) % N, N + i) for i in range(N)]
    mb.add(verts, faces, mi)


def _skip_v3_tower_draws(rng):
    """The v3 skyline drew 127 numbers from the shared scene rng before the filler blocks. Replay exactly those
    draws so the filler blocks and everything built after the towers (dhow headings, lengths) stay identical."""
    for _ in range(6):
        rng.uniform(0, 500)
    for kind in ('step', 'box', 'box', 'box', 'box', 'box', 'cyl', 'box', 'cyl', 'box', 'box', 'box', 'box', 'box'):
        rng.uniform(-10, 10)
        if kind == 'cyl':
            rng.uniform(13, 17); rng.uniform(13, 17)
        elif kind == 'box':
            rng.uniform(24, 36); rng.uniform(20, 30); rng.uniform(0.5, 4)
        rng.uniform(0.25, 0.5); rng.uniform(0.55, 0.9); rng.uniform(3.6, 4.1); rng.uniform(1.4, 2.0)
        rng.uniform(0, 500)


def build_towers(M, rng):
    """West-Bay-style cluster of invented towers. Each tower gets its own curtain wall (glass tint, frame finish,
    window grid), its own occupancy and colour temperature, and its own silhouette; a minority carry restrained
    architectural light in the show palette (crown bands, a crown wash, an uplight, vertical edge lines)."""
    tr = np.random.default_rng(31)          # skyline-only randomness: the shared rng is replayed below
    led = MB()
    LED = {'azure': 0, 'cyan': 1, 'magenta': 2, 'amber': 3, 'warm': 4}
    led_mats = [M['led_azure'], M['led_cyan'], M['led_magenta'], M['led_amber'], M['led_warm'], M['led_azure_soft']]
    LED['azure_soft'] = 5
    metal = MB(); avl = MB()
    k_t = [0]

    def tower(rings, kw, name, extra_rings=()):
        k_t[0] += 1
        b = UVB()
        b.prism(rings, uoff=float(tr.uniform(0, 500)))
        for er in extra_rings:
            b.prism(er, uoff=float(tr.uniform(0, 500)), vbase=rings[0][1])
        zt = max(float(np.max(r[-1][1])) for r in [rings, *extra_rings])
        if kw.get('zone', 1) > 1 and kw.get('grid') != 'punched' and 'core' not in kw:
            P = np.asarray(rings[0][0], float)
            kw = dict(kw, core=float(np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1).sum()) / 4.0)
        m = mat_tower(f'facade_{name}', 100 + 7 * k_t[0], htop=zt - rings[0][1], **kw)
        return b.build(f'tower_{name}', [m])

    def place(th_deg, d):
        return shore_pt(math.radians(th_deg), d)

    def spire(x, y, za, length, r=0.9):
        metal.tube((x, y, za), (x, y, za + length), r, 0.1, n=8)
        avl.ball((x, y, za + length + 0.5), 0.75, nu=8, nv=5)           # steady obstruction light at the tip
        avl.ball((x, y, za + 0.55 * length), 0.6, nu=8, nv=5)

    def beacon(x, y, z):
        avl.ball((x, y, z + 0.6), 0.7, nu=8, nv=5)

    z0 = 1.8
    # 1. twisting tower: blue-green full-height glazing, office floors lit in cool white, azure crown bands
    cx, cy = place(108, 130); h = 232.0
    rings = []
    for z in np.arange(0, h + 0.01, 7.8):
        f = z / h
        rings.append((xf(chamfer_rect(34, 34, 6), math.radians(15 + 90 * f), 1 - 0.16 * f, cx, cy), z0 + z))
    tower(rings, dict(grid='glass', glass='bluegreen', frame='alu', fh=4.1, bay=1.5, zone=10, lit=0.44,
                      darkfl=0.12, c1=OFFICE, c2=NEUTRAL, p2=0.22, estr=1.25, spill=0.09), 'twist')
    for dz in (-3.0, -9.5, -16.0):
        f = (h + dz) / h
        band(led, xf(chamfer_rect(34, 34, 6), math.radians(15 + 90 * f), 1 - 0.16 * f, cx, cy), z0 + h + dz - 0.7, z0 + h + dz, LED['azure'])
    beacon(cx, cy, z0 + h)
    # 2. rounded 'bullet' tower: silver glass behind a pale diagrid, mixed neutral/cool, magenta ring, spire
    cx, cy = place(100.5, 95); hb_ = 158.0; H = 214.0
    rings = [(xf(ellipse(22, 22), 0, 1, cx, cy), z0 + z) for z in np.arange(0, hb_ + 0.1, 7.9)]
    for a in np.linspace(0.08, 1.0, 9):
        z = hb_ + (H - hb_) * math.sin(a * math.pi / 2)
        rings.append((xf(ellipse(22, 22), 0, max(0.06, math.cos(a * math.pi / 2)), cx, cy), z0 + z))
    tower(rings, dict(grid='diagrid', glass='silver', frame='white', fh=4.0, bay=1.6, zone=5, lit=0.30,
                      c1=NEUTRAL, c2=OFFICE, p2=0.45, estr=1.1, spill=0.07, diag=11.0), 'bullet')
    band(led, xf(ellipse(22, 22), 0, 1, cx, cy), z0 + hb_ - 1.0, z0 + hb_ + 0.2, LED['magenta'])
    spire(cx, cy, z0 + H - 2, 36.0)
    # 3. tapering triangular blade: bronze glass in ribbon bands, warm offices, cyan crown bands + crown wash
    cx, cy = place(114.5, 215); h = 262.0
    rings = [(xf(rounded_tri(48, 5), math.radians(-20), 1 - 0.42 * (z / h), cx, cy), z0 + z) for z in np.arange(0, h + 0.1, 7.8)]
    tower(rings, dict(grid='bands', glass='bronze', frame='bronze', fh=3.9, bay=1.6, zone=6, lit=0.36,
                      c1=WARMW, c2=NEUTRAL, p2=0.4, estr=1.35, spill=0.05,
                      wash=(CYAN, 0.38, 'crown', 30.0)), 'blade')
    band(led, rings[-2][0], rings[-2][1] - 0.2, rings[-2][1] + 1.0, LED['cyan'])
    band(led, rings[-4][0], rings[-4][1] - 0.2, rings[-4][1] + 0.9, LED['cyan'])
    beacon(*rings[-1][0].mean(0), rings[-1][1])
    # 4. square tower: smoked glass between dark vertical fins, sparse cool offices, open amber lattice crown
    cx, cy = place(96.5, 185); h = 186.0
    rings = [(xf(chamfer_rect(30, 30, 3), math.radians(8), 1, cx, cy), z0 + z) for z in np.arange(0, h + 0.1, 7.8)]
    tower(rings, dict(grid='fins', glass='smoke', frame='dark', fh=3.8, bay=3.0, zone=3, lit=0.32,
                      darkfl=0.15, c1=OFFICE, c2=COOLW, p2=0.3, estr=1.5, spill=0.05), 'crown')
    sq = xf(chamfer_rect(30, 30, 3), math.radians(8), 1, cx, cy)[::2]
    lat = MB()
    for lvl in range(4):
        zz = z0 + h + lvl * 6.5
        sc = 1 - 0.12 * lvl
        q = (sq - sq.mean(0)) * sc + sq.mean(0)
        for a, b in zip(q, np.roll(q, -1, 0)):
            lat.beam((a[0], a[1], zz), (b[0], b[1], zz), 0.7, mi=0)
        if lvl < 3:
            q2 = (sq - sq.mean(0)) * (sc - 0.12) + sq.mean(0)
            for a, b in zip(q, q2):
                lat.beam((a[0], a[1], zz), (b[0], b[1], zz + 6.5), 0.6, mi=0)
    lat.build('crown_lattice', [M['led_amber']])
    # 5/6. twin residential towers: stone and white frames with punched windows, warm and amber homes
    for nm, th_, d_, h_, kw in (
            ('twinA', 119.0, 105, 166.0, dict(grid='punched', glass='clear', frame='stone', fh=3.4, bay=1.9,
                                               lit=0.42, darkfl=0.04, c1=WARMW, c2=SODIUMISH, p2=0.3, estr=1.0)),
            ('twinB', 121.5, 150, 156.0, dict(grid='punched', glass='bronze', frame='white', fh=3.4, bay=2.1,
                                               lit=0.34, darkfl=0.06, c1=WARMW, c2=COOLW, p2=0.25, estr=1.1))):
        cx, cy = place(th_, d_)
        pts = xf(chamfer_rect(26, 26, 7), math.radians(30), 1, cx, cy)
        rings = [(pts, z0), (pts, z0 + h_ - 18), (xf(chamfer_rect(26, 26, 7), math.radians(30), 0.75, cx, cy), z0 + h_)]
        tower(rings, kw, nm)
        band(led, pts, z0 + h_ - 19.2, z0 + h_ - 18.0, LED['warm'])

    # 7..: supporting towers, each with its own form and skin
    def plan_box():
        return chamfer_rect(tr.uniform(24, 36), tr.uniform(20, 30), tr.uniform(0.5, 4))

    extra = [
        (104, 270, 176, 'step', dict(grid='bands', glass='silver', frame='alu', zone=8, lit=0.45, c1=OFFICE, c2=NEUTRAL, p2=0.3, estr=1.2)),
        (92, 120, 138, 'taper', dict(grid='punched', glass='bronze', frame='stone', fh=3.3, bay=2.0, lit=0.46, c1=SODIUMISH, c2=WARMW, p2=0.5, estr=1.05)),
        (125.5, 95, 124, 'slant', dict(grid='glass', glass='bluegreen', frame='alu', zone=12, lit=0.5, darkfl=0.1, c1=OFFICE, c2=COOLW, p2=0.3, estr=1.2, spill=0.1)),
        (111, 340, 150, 'box', dict(grid='fins', glass='clear', frame='grey', bay=3.2, zone=2, lit=0.36, c1=WARMW, c2=NEUTRAL, p2=0.5, estr=1.2)),
        (88.5, 230, 126, 'box', dict(grid='punched', glass='clear', frame='white', fh=3.3, bay=1.8, lit=0.5, c1=WARMW, c2=SODIUMISH, p2=0.35, estr=1.0)),
        (130, 205, 104, 'box', dict(grid='bands', glass='smoke', frame='dark', zone=6, lit=0.16, darkfl=0.25, c1=OFFICE, c2=COOLW, p2=0.5, estr=1.3)),
        (99, 370, 198, 'dome', dict(grid='glass', glass='azure', frame='alu', zone=9, lit=0.38, c1=OFFICE, c2=NEUTRAL, p2=0.35, estr=1.2, spill=0.08)),
        (116.5, 420, 132, 'offset', dict(grid='bands', glass='bronze', frame='bronze', zone=5, lit=0.4, c1=NEUTRAL, c2=WARMW, p2=0.5, estr=1.15)),
        (94, 300, 112, 'cyl', dict(grid='punched', glass='clear', frame='stone', fh=3.3, bay=2.0, lit=0.44, c1=WARMW2, c2=WARMW, p2=0.5, estr=1.0)),
        (123.5, 300, 160, 'taperspire', dict(grid='glass', glass='smoke', frame='dark', zone=8, lit=0.34, darkfl=0.15, c1=OFFICE, c2=COOLW, p2=0.4, estr=1.4, spill=0.06)),
        (106.5, 470, 120, 'box', dict(grid='glass', glass='bluegreen', frame='alu', zone=10, lit=0.3, c1=OFFICE, c2=NEUTRAL, p2=0.3, estr=1.2)),
        (85, 150, 92, 'box', dict(grid='bands', glass='clear', frame='white', zone=4, lit=0.4, c1=NEUTRAL, c2=WARMW, p2=0.5, estr=1.0)),
        (133, 120, 84, 'box', dict(grid='fins', glass='clear', frame='stone', fh=3.4, bay=2.6, lit=0.4, c1=SODIUMISH, c2=WARMW, p2=0.5, estr=1.0,
                                   wash=(AMBER, 1.1, 'base', 38.0))),
        (102.5, 200, 98, 'slant', dict(grid='glass', glass='silver', frame='alu', zone=7, lit=0.42, c1=OFFICE, c2=NEUTRAL, p2=0.3, estr=1.15)),
    ]
    for i, (th_, d_, h_, kind, kw) in enumerate(extra):
        cx, cy = place(th_, d_)
        ang = math.radians(th_ + tr.uniform(-10, 10))
        kw = dict(kw)
        kw.setdefault('fh', float(tr.uniform(3.7, 4.1)))
        kw.setdefault('bay', float(tr.uniform(1.4, 1.9)))
        extra_rings = ()
        if kind == 'cyl':
            pl = ellipse(tr.uniform(13, 17), tr.uniform(13, 17), 24)
            rings = [(xf(pl, ang, 1, cx, cy), z0), (xf(pl, ang, 1, cx, cy), z0 + h_)]
        elif kind == 'dome':
            # cylinder with a rounded top and a warm band where the shaft meets the dome
            pl = ellipse(16.5, 16.5, 28)
            hs = h_ * 0.86
            rings = [(xf(pl, ang, 1, cx, cy), z0), (xf(pl, ang, 1, cx, cy), z0 + hs)]
            for a in np.linspace(0.12, 1.0, 7):
                rings.append((xf(pl, ang, max(0.05, math.cos(a * math.pi / 2)), cx, cy), z0 + hs + (h_ - hs) * math.sin(a * math.pi / 2)))
            band(led, xf(pl, ang, 1, cx, cy), z0 + hs - 1.6, z0 + hs - 0.5, LED['warm'])
        elif kind == 'step':
            pl = chamfer_rect(38, 30, 2)
            rings = [(xf(pl, ang, 1, cx, cy), z0), (xf(pl, ang, 1, cx, cy), z0 + h_ * 0.55),
                     (xf(pl, ang, 0.8, cx, cy), z0 + h_ * 0.55), (xf(pl, ang, 0.8, cx, cy), z0 + h_ * 0.82),
                     (xf(pl, ang, 0.6, cx, cy), z0 + h_ * 0.82), (xf(pl, ang, 0.6, cx, cy), z0 + h_)]
        elif kind in ('taper', 'taperspire'):
            pl = chamfer_rect(30, 30, 5.5) if kind == 'taperspire' else plan_box()
            top = 0.62 if kind == 'taperspire' else 0.78
            rings = [(xf(pl, ang, 1 - (1 - top) * f, cx, cy), z0 + h_ * f) for f in np.linspace(0, 1, 9)]
            if kind == 'taperspire':
                spire(cx, cy, z0 + h_ - 1, 30.0, 0.8)
                # vertical azure edge lines on the four chamfer corners, following the taper
                for j in (1, 3, 5, 7):
                    for f0, f1 in zip(np.linspace(0, 1, 9)[:-1], np.linspace(0, 1, 9)[1:]):
                        a0 = xf(pl, ang, 1 - (1 - top) * f0, cx, cy); a1 = xf(pl, ang, 1 - (1 - top) * f1, cx, cy)
                        c0 = a0.mean(0); c1_ = a1.mean(0)
                        q0 = a0[j] + (a0[j] - c0) / np.linalg.norm(a0[j] - c0) * 0.35
                        q1 = a1[j] + (a1[j] - c1_) / np.linalg.norm(a1[j] - c1_) * 0.35
                        led.beam((q0[0], q0[1], z0 + h_ * f0 + 3.0 * (f0 == 0)), (q1[0], q1[1], z0 + h_ * f1), 0.4, mi=LED['azure_soft'])
        elif kind == 'slant':
            pl = plan_box()
            P = xf(pl, ang, 1, cx, cy)
            dvec = np.array([math.cos(ang + 0.4), math.sin(ang + 0.4)])
            proj = (P - P.mean(0)) @ dvec
            ztop = z0 + h_ - 0.45 * (proj - proj.min())
            rings = [(P, z0), (P, ztop)]
        elif kind == 'offset':
            pl = plan_box()
            P1 = xf(pl, ang, 1, cx, cy)
            P2 = xf(pl, ang, 0.66, cx, cy) + 0.17 * (P1[0] - P1.mean(0))
            rings = [(P1, z0), (P1, z0 + h_ * 0.62)]
            extra_rings = ([(P2, z0 + h_ * 0.62), (P2, z0 + h_)],)
        else:
            pl = plan_box()
            rings = [(xf(pl, ang, 1, cx, cy), z0), (xf(pl, ang, 1, cx, cy), z0 + h_)]
        tower(rings, kw, f'x{i}', extra_rings)
    led.build('led_bands', led_mats)
    metal.build('spires', [M['spire']])
    avl.build('aviation_lights', [M['aviation']])

    # mid-rise filler behind the cluster and low-rise along the whole corniche: same blocks as v3 (the shared
    # rng is replayed), now in several facade types instead of one
    _skip_v3_tower_draws(rng)
    mid_m = [M['midrise'],
             mat_tower('mid_office', 501, grid='bands', glass='silver', frame='alu', fh=3.8, bay=1.6, zone=6, lit=0.38,
                       c1=OFFICE, c2=NEUTRAL, p2=0.3, estr=1.1),
             mat_tower('mid_glass', 502, grid='glass', glass='bluegreen', frame='alu', fh=3.9, bay=1.5, zone=8, lit=0.3,
                       c1=OFFICE, c2=COOLW, p2=0.3, estr=1.1),
             mat_tower('mid_amber', 503, grid='punched', glass='bronze', frame='stone', fh=3.3, bay=2.0, lit=0.42,
                       c1=SODIUMISH, c2=WARMW, p2=0.5, estr=1.0),
             mat_tower('mid_dark', 504, grid='fins', glass='smoke', frame='dark', fh=3.8, bay=3.0, zone=3, lit=0.18,
                       c1=OFFICE, c2=WARMW, p2=0.5, estr=1.2)]
    low_m = [M['lowrise'],
             mat_tower('low_white', 511, grid='punched', glass='clear', frame='white', fh=3.3, bay=2.2, lit=0.4,
                       c1=WARMW, c2=SODIUMISH, p2=0.4, estr=0.95),
             mat_tower('low_shop', 512, grid='bands', glass='clear', frame='grey', fh=3.6, bay=2.0, zone=3, lit=0.35,
                       c1=NEUTRAL, c2=COOLW, p2=0.4, estr=0.95)]
    pm = [0.3, 0.25, 0.17, 0.18, 0.1]
    pl_ = [0.5, 0.3, 0.2]
    mid = UVB(); low = UVB()
    for i in range(70):
        th = math.radians(rng.uniform(78, 140))
        d = rng.uniform(260, 1400)
        cx, cy = shore_pt(th, d)
        h = rng.uniform(25, 95) * (1.0 if d > 500 else 0.8)
        pl = chamfer_rect(rng.uniform(16, 40), rng.uniform(14, 30), rng.uniform(0.2, 2))
        ang = th + rng.uniform(-0.3, 0.3)
        mid.prism([(xf(pl, ang, 1, cx, cy), 1.8), (xf(pl, ang, 1, cx, cy), 1.8 + h)], uoff=float(i * 137.0),
                  mi=int(tr.choice(5, p=pm)))
    for i in range(240):
        th = math.radians(rng.uniform(132, 212))
        d = rng.uniform(70, 900) if rng.uniform() < 0.8 else rng.uniform(900, 2500)
        cx, cy = shore_pt(th, d)
        tall = rng.uniform() < 0.1
        h = rng.uniform(40, 90) if tall else rng.uniform(7, 28)
        pl = chamfer_rect(rng.uniform(14, 40), rng.uniform(12, 30), 0.3)
        ang = th + rng.uniform(-0.15, 0.15)
        (mid if tall else low).prism([(xf(pl, ang, 1, cx, cy), 1.8), (xf(pl, ang, 1, cx, cy), 1.8 + h)],
                                     uoff=float(5000 + i * 91.0),
                                     mi=int(tr.choice(5, p=pm)) if tall else int(tr.choice(3, p=pl_)))
    for i in range(60):          # far right side of the bay
        th = math.radians(rng.uniform(30, 80))
        d = rng.uniform(80, 1200)
        cx, cy = shore_pt(th, d)
        h = rng.uniform(8, 45)
        pl = chamfer_rect(rng.uniform(14, 36), rng.uniform(12, 28), 0.3)
        low.prism([(xf(pl, th, 1, cx, cy), 1.8), (xf(pl, th, 1, cx, cy), 1.8 + h)], uoff=float(9000 + i * 77.0),
                  mi=int(tr.choice(3, p=pl_)))
    mid.build('midrise', mid_m)
    low.build('lowrise', low_m)


# ----------------------------------------------------------------------------------------------------------------
# camera
# ----------------------------------------------------------------------------------------------------------------
def build_camera(scene):
    cd = bpy.data.cameras.new('cam')
    cd.lens = 40.0
    cd.sensor_width = 36.0
    cd.clip_start = 0.3; cd.clip_end = 20000.0
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = 2.0
    cd.dof.aperture_blades = 7
    cd.dof.aperture_rotation = math.radians(12)
    cd.dof.focus_distance = 27.5
    cam = bpy.data.objects.new('cam', cd)
    link(cam)
    scene.camera = cam
    # slow lateral glide along a closed path (one cycle per 10 s), a breath of height change
    add_driver(cam, 'location', 0, f'2.3*sin({W300})')
    add_driver(cam, 'location', 1, f'-0.4*cos({W300})')
    add_driver(cam, 'location', 2, f'2.8+0.05*sin(2*{W300})')
    tgt = bpy.data.objects.new('cam_target', None)
    link(tgt)
    add_driver(tgt, 'location', 0, f'26.0+0.9*sin({W300})')
    tgt.location[1] = 300.0
    tgt.location[2] = 14.6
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
    c.seed = 5
    c.use_animated_seed = True
    c.max_bounces = 2; c.diffuse_bounces = 1; c.glossy_bounces = 1; c.transmission_bounces = 0
    c.volume_bounces = 0; c.transparent_max_bounces = 4
    c.sample_clamp_direct = 0.0; c.sample_clamp_indirect = 3.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False; c.caustics_refractive = False
    c.use_light_tree = True
    c.light_sampling_threshold = 0.03
    c.use_auto_tile = False                   # one tile: no tile stitching / disk round trip before denoising
    try:
        c.volume_step_rate = 4.0
    except Exception:
        pass
    vs = scene.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except TypeError:
        pass
    vs.exposure = 0.6
    scene.display_settings.display_device = 'sRGB'


# ----------------------------------------------------------------------------------------------------------------
# post: lens imperfections + gentle grade (indigo in the shadows, warm highlights); deterministic per frame
# ----------------------------------------------------------------------------------------------------------------
def post(path, frame):
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
    H, W, _ = im.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2) / (W / 2); ny = (yy - H / 2) / (H / 2)
    r2 = nx * nx * 0.75 + ny * ny * 0.75
    vig = 1.0 - 0.18 * r2 ** 1.3
    out = np.empty_like(im)
    for ch, k in ((0, 1.0 + 0.0006), (1, 1.0), (2, 1.0 - 0.0006)):
        sx = (xx - W / 2) * k + W / 2; sy = (yy - H / 2) * k + H / 2
        x0 = np.clip(np.floor(sx).astype(int), 0, W - 2); y0 = np.clip(np.floor(sy).astype(int), 0, H - 2)
        fx = np.clip(sx - x0, 0, 1); fy = np.clip(sy - y0, 0, 1)
        c = im[..., ch]
        out[..., ch] = (c[y0, x0] * (1 - fx) * (1 - fy) + c[y0, x0 + 1] * fx * (1 - fy) +
                        c[y0 + 1, x0] * (1 - fx) * fy + c[y0 + 1, x0 + 1] * fx * fy)
    out *= vig[..., None]
    lum = out.mean(-1, keepdims=True)
    shadow = np.clip(1.0 - lum * 4.0, 0, 1) ** 2
    out += shadow * np.array([0.006, 0.002, 0.016], np.float32)
    hi = np.clip((lum - 0.55) * 2.0, 0, 1)
    out *= 1.0 + hi * np.array([0.02, 0.0, -0.03], np.float32)
    rng = np.random.default_rng(1000 + frame)
    g = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    out += g[..., None] * 0.011 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=6)


def build_scene(preview=False):
    rng = np.random.default_rng(2027)
    M = materials()
    build_water(M)
    build_shore(M, rng)
    build_towers(M, rng)
    # foreground: hero dhow broadside, bow to the right, two more behind
    build_dhow('dhow_hero', M, 17.0, 5.0, (-4.0, 27.0), 0.0, 'hero', 'wwa', (0.0, 1.3, 2.1),
               lantern_mat='lantern_gold', nlights=4, bob=1.0)
    build_dhow('dhow_r', M, 15.0, 4.6, (14.5, 47.0), 193.0, 'near', 'wawwz', (2.2, 0.4, 4.0), nlights=2, bob=1.1)
    build_dhow('dhow_l', M, 16.0, 4.8, (-25.0, 61.0), 16.0, 'near', 'wwam', (4.1, 2.9, 0.7), nlights=1, bob=1.0)
    # mid-bay and moored along the corniche: festoon-lit silhouettes
    mids = [((-72.0, 235.0), 32.0, 16.0), ((96.0, 410.0), 166.0, 18.0), ((-150.0, 330.0), 78.0, 14.0)]
    for i, (p, hd, L) in enumerate(mids):
        build_dhow(f'dhow_m{i}', M, L, L * 0.29, p, hd, 'mid', ['wacwz', 'wwmaw', 'zwacw'][i],
                   (i * 1.7, i * 0.9 + 1, i * 2.3), bob=0.8)
    for i, thd in enumerate((157.0, 164.0, 171.5, 179.0, 186.0, 193.5, 117.0, 124.0)):
        th = math.radians(thd)
        x, y = shore_pt(th, -9.0)
        hd = math.degrees(th) + 90.0 + rng.uniform(-6, 6)
        L = float(rng.uniform(14.0, 19.0))
        build_dhow(f'dhow_f{i}', M, L, L * 0.29, (x, y), hd, 'far', ['wacmz', 'wazwc', 'wwcam'][i % 3],
                   (i * 0.7, i * 1.3, i * 0.4), bob=0.6)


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

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    setup_render(scene, args)
    if args.threads:
        scene.render.threads_mode = 'FIXED'; scene.render.threads = args.threads
    build_world(scene)
    build_scene(args.preview)
    build_camera(scene)
    import time
    print(f'scene built in {time.time() - T_START:.1f}s', flush=True)
    for f in range(args.start, args.end + 1):
        t0 = time.time()
        scene.frame_set(f)
        path = os.path.join(args.out, f'frame_{f:04d}.png')
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        post(path, f)
        print(f'wrote {path} in {time.time() - t0:.1f}s', flush=True)


if __name__ == '__main__':
    main()
