"""desert-mirage: a long straight desert highway through Arabian dunes at golden hour, path-traced in Blender Cycles.
Built from nothing each run (factory settings), every asset modelled or generated in code.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s). Run every render through the shared lock:
  flock /home/user/broll3d/cycles.lock python3 scene.py ...
--preview : 640x360, 12 samples (look-dev).

SEAMLESS LOOP. The camera glides PERIOD = 80 m down the road in 300 frames (8 m/s), driven by the expression
(frame-1)*80/300, so frame 301 sits exactly one period further on. Everything in the world is periodic in Y with
that period:
  * every procedural texture on road and sand uses "circle" coordinates: Y is mapped onto a circle of radius
    R = s*PERIOD/2pi in 4D noise / voronoi space, so the pattern repeats exactly every 80 m;
  * dashes (10 m), delineator posts (20 m) and shrubs (same layout in every 80 m block) repeat with the period;
  * the road, terrain and phantom city travel with the camera; the terrain's geometry nodes evaluate dune heights
    at WORLD coordinates (local + own location), so dunes stay put in the world while the mesh resolution and
    the far horizon stay attached to the camera;
  * heat shimmer and the mirage ripple are driven by integer numbers of cycles per loop.

THE IDEA (S1.6 "AI hallucinations"): the hot asphalt ahead turns into a shimmering sheet of "water" that mirrors
the sky and an upside-down city skyline. The city does not exist: its towers are invisible to camera rays and
show up only in glossy reflections, i.e. only inside the mirage.
Colour as light: the low amber sun, an indigo/violet sky dome feeding the shadows, azure-cyan sky in the mirage,
gold glints on the phantom city; surfaces keep real colours (bleached asphalt, white posts, desert sand).
"""
import argparse, math, os, sys, time
import numpy as np
import bpy
from mathutils import Vector

argv = sys.argv[1:]
if '--' in argv:
    argv = argv[argv.index('--') + 1:]
ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=1); ap.add_argument("--res", default="1920x1080")
ap.add_argument("--samples", type=int, default=64); ap.add_argument("--preview", action="store_true")
ap.add_argument("--threads", type=int, default=0); ap.add_argument("--no-post", action="store_true")
ap.add_argument("--build-only", action="store_true")
A = ap.parse_args(argv)
if A.preview:
    A.res, A.samples = "640x360", 12
W, H = (int(v) for v in A.res.split("x"))

FPS, NF = 30, 300
PERIOD = 80.0                     # metres travelled per loop
TRAVEL = "(frame-1)*%g/%d" % (PERIOD, NF)
TWO_PI = 2.0 * math.pi
SUN_EL = math.radians(6.0)
SUN_ROT = math.radians(325.0)     # azimuth vector (sin r, cos r): ahead-left of the camera (+Y)
SUN_DIR = Vector((math.sin(SUN_ROT) * math.cos(SUN_EL), math.cos(SUN_ROT) * math.cos(SUN_EL), math.sin(SUN_EL)))
BG = 0.30                         # sky strength
MAX_DETAIL = 1.0                  # noise octave cap: shading cost is the render-time budget
CAM_H = 0.85                      # lens height above asphalt
LANE = 3.75                       # edge line offset from centre line
ROAD_HALF = 5.3                   # paved half-width (lanes + shoulders)
POST_X = 6.05

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
COL = sc.collection


def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple([x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0])


def add_driver(target, path, expr, index=-1):
    fc = target.driver_add(path, index) if index >= 0 else target.driver_add(path)
    fc.driver.type = 'SCRIPTED'; fc.driver.expression = expr
    return fc


# ------------------------------------------------------------------------------------------------ node helper
class E:
    """Tiny expression builder over shader/geometry node trees (math nodes are shared by both)."""

    def __init__(s, nt):
        s.nt, s.N, s.L = nt, nt.nodes, nt.links
        s._time = None

    def put(s, v, sock):
        if isinstance(v, (int, float)):
            if sock.type in ('VECTOR', 'RGBA'):
                n = len(sock.default_value); sock.default_value = [float(v)] * n
            else:
                sock.default_value = float(v)
        elif isinstance(v, (tuple, list)):
            sock.default_value = v
        else:
            s.L.new(v, sock)

    def m(s, op, a, b=0.0, c=0.0, clamp=False):
        n = s.N.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        s.put(a, n.inputs[0]); s.put(b, n.inputs[1]); s.put(c, n.inputs[2])
        return n.outputs[0]

    def add(s, a, b): return s.m('ADD', a, b)
    def sub(s, a, b): return s.m('SUBTRACT', a, b)
    def mul(s, a, b): return s.m('MULTIPLY', a, b)
    def mx(s, a, b): return s.m('MAXIMUM', a, b)
    def mn(s, a, b): return s.m('MINIMUM', a, b)
    def abs(s, a): return s.m('ABSOLUTE', a)
    def madd(s, a, b, c): return s.m('MULTIPLY_ADD', a, b, c)
    def clamp(s, a): return s.m('ADD', a, 0.0, clamp=True)
    def one_minus(s, a): return s.m('SUBTRACT', 1.0, a)
    def fmod(s, a, b): return s.m('FLOORED_MODULO', a, b)
    def pw(s, a, b): return s.m('POWER', a, b)

    def sstep(s, e0, e1, x, lo=0.0, hi=1.0):
        n = s.N.new('ShaderNodeMapRange'); n.interpolation_type = 'SMOOTHSTEP'; n.clamp = True
        s.put(x, n.inputs[0]); s.put(e0, n.inputs[1]); s.put(e1, n.inputs[2]); s.put(lo, n.inputs[3]); s.put(hi, n.inputs[4])
        return n.outputs[0]

    def remap(s, x, a0, a1, b0, b1, clamp=True):
        n = s.N.new('ShaderNodeMapRange'); n.clamp = clamp
        s.put(x, n.inputs[0]); s.put(a0, n.inputs[1]); s.put(a1, n.inputs[2]); s.put(b0, n.inputs[3]); s.put(b1, n.inputs[4])
        return n.outputs[0]

    def comb(s, x, y, z):
        n = s.N.new('ShaderNodeCombineXYZ'); s.put(x, n.inputs[0]); s.put(y, n.inputs[1]); s.put(z, n.inputs[2])
        return n.outputs[0]

    def sep(s, v):
        n = s.N.new('ShaderNodeSeparateXYZ'); s.put(v, n.inputs[0]); return n.outputs[0], n.outputs[1], n.outputs[2]

    def vm(s, op, a, b=None, scale=None):
        n = s.N.new('ShaderNodeVectorMath'); n.operation = op; s.put(a, n.inputs[0])
        if b is not None: s.put(b, n.inputs[1])
        if scale is not None: s.put(scale, n.inputs[3])
        return n.outputs[1] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs[0]

    def per(s, x, y, sx, sy, xoff=0.0, yshift=None):
        """4D-noise coordinates periodic in y with PERIOD: (x*sx+xoff, R cos th, R sin th)."""
        yy = y if yshift is None else s.add(y, yshift)
        th = s.mul(yy, TWO_PI / PERIOD); R = sy * PERIOD / TWO_PI
        xs = s.madd(x, sx, xoff) if not isinstance(x, (int, float)) else x * sx + xoff
        return s.comb(xs, s.mul(s.m('COSINE', th), R), s.mul(s.m('SINE', th), R))

    def noise(s, vec, w=0.0, detail=2.0, rough=0.5, dim='3D', distortion=0.0, color=False):
        n = s.N.new('ShaderNodeTexNoise'); n.noise_dimensions = dim
        s.put(vec, n.inputs['Vector'])
        if dim == '4D': s.put(w, n.inputs['W'])
        n.inputs['Scale'].default_value = 1.0; n.inputs['Detail'].default_value = min(detail, MAX_DETAIL)
        n.inputs['Roughness'].default_value = rough; n.inputs['Distortion'].default_value = distortion
        return n.outputs['Color'] if color else n.outputs['Factor']

    def vor(s, vec, w=0.0, feature='F1', rand=1.0, dim='3D'):
        n = s.N.new('ShaderNodeTexVoronoi'); n.voronoi_dimensions = dim; n.feature = feature
        s.put(vec, n.inputs['Vector'])
        if dim == '4D': s.put(w, n.inputs['W'])
        n.inputs['Scale'].default_value = 1.0; n.inputs['Randomness'].default_value = rand
        return n.outputs['Distance']

    def mixc(s, fac, a, b):
        n = s.N.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.clamp_factor = True
        s.put(fac, n.inputs[0]); s.put(a, n.inputs[6]); s.put(b, n.inputs[7])
        return n.outputs[2]

    def mixs(s, fac, a, b):
        n = s.N.new('ShaderNodeMixShader'); s.put(fac, n.inputs[0]); s.L.new(a, n.inputs[1]); s.L.new(b, n.inputs[2])
        return n.outputs[0]

    def time(s):
        """loop phase in [0,1): (frame-1)/300, a driver (simple expression, no Python needed)."""
        if s._time is None:
            v = s.N.new('ShaderNodeValue'); add_driver(v.outputs[0], 'default_value', "(frame-1)/%d" % NF)
            s._time = v.outputs[0]
        return s._time


def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out, E(nt)


def sky_node(nt, vec=None):
    sky = nt.nodes.new('ShaderNodeTexSky'); sky.sky_type = 'SINGLE_SCATTERING'; sky.sun_disc = False
    sky.sun_elevation = SUN_EL; sky.sun_rotation = SUN_ROT; sky.altitude = 120.0
    sky.air_density = 1.2; sky.aerosol_density = 2.2; sky.ozone_density = 1.0
    if vec is not None: nt.links.new(vec, sky.inputs['Vector'])
    return sky.outputs['Color']


def view_dir(e):
    g = e.N.new('ShaderNodeNewGeometry')
    return e.vm('SCALE', g.outputs['Incoming'], scale=-1.0)


def haze(e, shader, dist, k=1.0):
    """aerial perspective: blend towards the sky colour seen just above the horizon in the view direction."""
    vx, vy, vz = e.sep(view_dir(e))
    d = e.vm('NORMALIZE', e.comb(vx, vy, e.mx(vz, 0.025)))
    col = sky_node(e.nt, d)
    tint = e.mixc(1.0, col, (1.0, 1.0, 1.0, 1.0)); tint.node.blend_type = 'MULTIPLY'
    tint.node.inputs[7].default_value = (0.98 * BG, 0.93 * BG, 1.02 * BG, 1.0)
    em = e.N.new('ShaderNodeEmission'); e.L.new(tint, em.inputs['Color']); em.inputs['Strength'].default_value = 1.0
    f = e.mul(e.one_minus(e.m('EXPONENT', e.mul(dist, -1.0 / 2600.0))), 0.92 * k)
    return e.mixs(f, shader, em.outputs[0])


def mirage(e, shader, pos, dist, flat=None, start=26.0):
    """the heat mirage: beyond ~30 m the surface turns into a rippling mirror (total reflection of the hot air
    layer), with ragged, breathing edges. Two shimmer layers drift at integer periods per loop."""
    X, Y, Z = e.sep(pos)
    t = e.time()
    sh1 = e.noise(e.per(X, Y, 0.9, 0.35, 3.0, e.mul(t, -3.0 * PERIOD)), e.mul(e.m('SINE', e.mul(t, TWO_PI)), 0.4), 3.0, 0.55, dim='4D')
    sh2 = e.noise(e.per(X, Y, 2.6, 0.9, 17.0, e.mul(t, 5.0 * PERIOD)), 1.3, 2.0, 0.5)
    sh = e.madd(sh1, 0.65, e.mul(sh2, 0.35))
    m0 = e.sstep(start, start * 2.9, dist)
    edge_n = e.noise(e.per(X, Y, 0.25, 0.08, 29.0), 0.0, 1.0)
    m1 = e.sstep(0.42, 0.62, e.add(e.madd(e.sub(sh, 0.5), 0.8, m0), e.mul(e.sub(edge_n, 0.5), 0.9)))
    m = e.mul(m1, e.sstep(start * 0.7, start * 1.15, dist))
    if flat is not None:
        m = e.mul(m, flat)
    bump = e.N.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = 0.0035; e.put(sh, bump.inputs['Height'])
    gl = e.N.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.012
    gl.inputs['Color'].default_value = (0.86, 0.88, 0.93, 1.0)
    e.L.new(bump.outputs[0], gl.inputs['Normal'])
    return e.mixs(e.mul(m, 0.97), shader, gl.outputs[0])


def sand_color(e, X, Y, vary=1.0):
    n1 = e.noise(e.per(X, Y, 0.04, 0.05, 301.0), 0.3, 3.0, 0.6)
    n2 = e.noise(e.per(X, Y, 1.5, 1.5, 313.0), 0.7, 3.0, 0.55)
    c = e.mixc(e.remap(n1, 0.3, 0.7, 0.0, 1.0), lin('#bf8d5c'), lin('#d6a876'))
    c = e.mixc(e.mul(e.sub(n2, 0.5), 0.6 * vary), c, lin('#e2bf92'))
    return c


def ripple(e, X, Y, k=9.0):
    """wind ripples, crests running along Y (wind blows across the road)"""
    wob = e.noise(e.per(X, Y, 0.7, 0.7, 331.0), 0.2, 3.0, 0.6)
    ph = e.mul(e.add(e.mul(X, k), e.mul(wob, 2.2)), TWO_PI)
    r = e.add(e.mul(e.m('SINE', ph), 0.5), 0.5)
    return e.pw(r, 1.8)  # sharper crests


# ------------------------------------------------------------------------------------------------ materials
# ------------------------------------------------------------------------------------------------ road textures
HERE = os.path.dirname(os.path.abspath(__file__))
TEX_DIR = os.path.join(HERE, "tex")
TEX_VER = 3
RX0, RXW, RES = -5.4, 10.8, 0.02          # road texture covers x in [-5.4, 5.4], 2 cm texels, 80 m period in y


def _sstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _vnoise(rng, Hp, Wp, ny, nx):
    """value noise, ny cells over the 80 m period (wraps in y), nx cells across the road"""
    G = rng.random((ny, nx + 2)).astype(np.float32)
    yy = np.arange(Hp, dtype=np.float32) * ny / Hp; xx = np.arange(Wp, dtype=np.float32) * nx / Wp
    y0 = np.floor(yy).astype(np.int32); fy = _sstep(0, 1, yy - y0)[:, None]; y1 = (y0 + 1) % ny
    x0 = np.floor(xx).astype(np.int32); fx = _sstep(0, 1, xx - x0)[None, :]; x1 = x0 + 1
    a = G[y0][:, x0] * (1 - fx) + G[y0][:, x1] * fx
    b = G[y1][:, x0] * (1 - fx) + G[y1][:, x1] * fx
    return a * (1 - fy) + b * fy


def _fbm(rng, Hp, Wp, cy, cx, oct=4, g=0.5):
    """fractal value noise in [0,1]; cy/cx = cell size in metres (y cell count is forced to divide the period)"""
    out = np.zeros((Hp, Wp), np.float32); amp, tot = 1.0, 0.0
    for o in range(oct):
        ny = max(1, int(round(PERIOD / cy * 2 ** o))); nx = max(1, int(math.ceil(RXW / cx * 2 ** o)))
        out += amp * _vnoise(rng, Hp, Wp, ny, nx); tot += amp; amp *= g
    return out / tot


def _vor_edge(rng, X, Y, cell, wig=None):
    """distance (m) to the nearest voronoi edge, cells wrap in y over the period"""
    ny = int(round(PERIOD / cell)); cs = PERIOD / ny; nx = int(math.ceil(RXW / cs)) + 3
    P = rng.random((ny, nx, 2)).astype(np.float32)
    px = (X - RX0) / cs + 1.0; py = Y / cs
    if wig is not None:
        px = px + wig[0] / cs; py = py + wig[1] / cs
    ci = np.floor(px).astype(np.int32); cj = np.floor(py).astype(np.int32)
    f1 = np.full(X.shape, 1e9, np.float32); f2 = np.full(X.shape, 1e9, np.float32)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            jj = cj + dj; ii = np.clip(ci + di, 0, nx - 1)
            pt = P[jj % ny, ii]
            d = np.hypot(ii + pt[..., 0] - px, jj + pt[..., 1] - py)
            f2 = np.where(d < f1, f1, np.minimum(f2, d)); f1 = np.minimum(f1, d)
    return (f2 - f1) * 0.5 * cs


def _to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def road_textures():
    """bake the large-scale road surface (80 m tile): albedo (sRGB) and data (R roughness, G height, B sand)."""
    fa = os.path.join(TEX_DIR, "road_albedo_v%d.png" % TEX_VER); fd = os.path.join(TEX_DIR, "road_data_v%d.png" % TEX_VER)
    if os.path.exists(fa) and os.path.exists(fd):
        return fa, fd
    from PIL import Image
    os.makedirs(TEX_DIR, exist_ok=True)
    t0 = time.time()
    rng = np.random.default_rng(1601)
    Wp, Hp = int(round(RXW / RES)), int(round(PERIOD / RES))
    X, Y = np.meshgrid(RX0 + (np.arange(Wp) + 0.5) * RES, (np.arange(Hp) + 0.5) * RES)
    X = X.astype(np.float32); Y = Y.astype(np.float32); ax = np.abs(X)
    F = lambda cy, cx, o=4, g=0.5: _fbm(rng, Hp, Wp, cy, cx, o, g)
    speck = F(0.08, 0.08, 3, 0.6); stain = F(3.0, 3.0, 4, 0.55)
    tr = np.maximum(_sstep(0.5, 0.12, np.abs(ax - 0.98)), _sstep(0.5, 0.12, np.abs(ax - 2.72)))
    tr *= 0.55 + 0.45 * _sstep(0.3, 0.7, F(4.0, 1.2, 3))
    oil = _sstep(0.38, 0.05, np.abs(ax - 1.85)) * _sstep(0.45, 0.7, F(1.5, 0.35, 3))
    # block cracks (wiggly voronoi edges) in patches of distress
    wig = ((F(0.5, 0.5, 3) - 0.5) * 0.45, (F(0.5, 0.5, 3) - 0.5) * 0.45)
    cd = _vor_edge(rng, X, Y, 0.95, wig)
    cw = 0.0025 + 0.003 * F(1.0, 1.0, 2)
    crack = _sstep(cw, cw * 0.3, cd) * _sstep(0.47, 0.6, F(9.0, 9.0, 3))
    # alligator cracking in the wheel paths
    wig2 = ((F(0.12, 0.12, 2) - 0.5) * 0.08, (F(0.12, 0.12, 2) - 0.5) * 0.08)
    ad = _vor_edge(rng, X, Y, 0.24, wig2)
    crack = np.maximum(crack, _sstep(0.004, 0.001, ad) * tr * _sstep(0.5, 0.64, F(6.0, 6.0, 3)))
    # longitudinal construction joint near the centre line
    wob = (F(1.2, 50.0, 3)[:, :1] - 0.5) * 0.07
    joint = np.abs(X - wob)
    crack = np.maximum(crack, _sstep(0.005, 0.0015, joint) * _sstep(0.35, 0.5, F(6.0, 50.0, 2)[:, :1]))
    # tar snakes: crack sealant on some cracks and along the joint, slightly glossy
    wig3 = ((F(1.5, 1.5, 3) - 0.5) * 0.6, (F(1.5, 1.5, 3) - 0.5) * 0.6)
    td = _vor_edge(rng, X, Y, 2.6, wig3)
    tw = 0.009 + 0.012 * F(2.0, 2.0, 2)
    tar = _sstep(tw, tw * 0.55, td) * _sstep(0.53, 0.6, F(14.0, 14.0, 3))
    tar = np.maximum(tar, _sstep(0.045, 0.028, joint) * _sstep(0.45, 0.56, F(9.0, 50.0, 2)[:, :1]))
    crack *= 1 - tar
    # paint: 3 m dash / 7 m gap centre line, solid edge lines; worn, cracked, sanded
    fy = np.mod(Y, 10.0)
    dash = _sstep(0.082, 0.072, np.abs(X)) * _sstep(0.0, 0.02, fy) * _sstep(3.0, 2.98, fy)
    edge = _sstep(0.082, 0.072, np.abs(ax - LANE))
    wear = _sstep(0.3, 0.46, F(0.12, 0.12, 4, 0.6) + (F(2.0, 2.0, 3) - 0.5) * 0.5)
    paint = np.maximum(dash, edge) * wear * (1 - 0.9 * crack)
    # sand: ragged drift along the edges, tongues blown across from the windward (left) side
    en = F(1.8, 1.8, 4, 0.6)
    edgeS = _sstep(4.25, 5.2, ax + (en - 0.5) * 1.4)
    tong = _sstep(0.6, 0.71, F(1.1, 5.0, 4, 0.62) + (en - 0.5) * 0.15) * _sstep(3.0, -4.8, X)
    sand = np.clip(np.maximum(edgeS, tong), 0, 1)
    dust = np.clip(_sstep(0.45, 0.75, F(1.1, 1.1, 3)) * 0.35 + _sstep(2.6, 4.6, ax) * 0.35 + crack * 0.25, 0, 1)

    def L(h): return np.array(lin(h)[:3], np.float32)

    def mix(c, f, col): return c * (1 - f[..., None]) + col * f[..., None]
    base = mix(np.broadcast_to(L('#403d3a'), X.shape + (3,)).copy(), np.clip((speck - 0.2) / 0.6, 0, 1), L('#545049'))
    base = mix(base, _sstep(0.35, 0.65, stain) * 0.35, L('#33312e'))
    base = mix(base, tr * 0.6, L('#2f2d2b'))
    base = mix(base, oil * 0.35, L('#3a3734'))
    base = mix(base, crack, L('#1d1b19'))
    base = mix(base, tar, L('#101010'))
    base = mix(base, dust * 0.45, L('#a98b69'))
    base = mix(base, paint, L('#d4cfc1'))
    base = mix(base, sand, L('#c99a6a'))
    rough = 0.78 + 0.12 * speck - 0.16 * tr
    rough = rough * (1 - tar) + 0.42 * tar; rough = rough * (1 - paint) + 0.62 * paint; rough = rough * (1 - sand) + 0.95 * sand
    height = -0.004 * crack + 0.0012 * tar + 0.0008 * paint + 0.006 * sand + 0.0006 * (speck - 0.5)
    hn = np.clip((height + 0.005) / 0.017, 0, 1)
    Image.fromarray((_to_srgb(base) * 255 + 0.5).astype(np.uint8)).save(fa)
    data = np.stack([np.clip(rough, 0, 1), hn, sand], -1)
    Image.fromarray((data * 255 + 0.5).astype(np.uint8)).save(fd)
    print("road textures %dx%d in %.1f s" % (Wp, Hp, time.time() - t0), flush=True)
    return fa, fd


def road_material():
    fa, fd = road_textures()
    m, nt, out, e = new_mat("asphalt")
    g = e.N.new('ShaderNodeNewGeometry'); cam = e.N.new('ShaderNodeCameraData')
    pos = g.outputs['Position']; dist = cam.outputs['View Distance']
    X, Y, Z = e.sep(pos)
    uv = e.comb(e.mul(e.sub(X, RX0), 1.0 / RXW), e.mul(Y, 1.0 / PERIOD), 0.0)
    def img(path, cs):
        n = e.N.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(path, check_existing=True)
        n.image.colorspace_settings.name = cs; n.interpolation = 'Linear'; n.extension = 'REPEAT'
        e.L.new(uv, n.inputs['Vector']); return n
    ia = img(fa, 'sRGB'); idt = img(fd, 'Non-Color')
    rr, hh, sd = e.sep(idt.outputs['Color'])
    # fine aggregate: one cheap procedural layer for the sub-texel detail close to the lens
    agg = e.noise(e.per(X, Y, 90.0, 90.0, 0.0), 0.0, 0.0)
    stones = e.sstep(0.5, 0.72, agg)
    keep = e.one_minus(sd)
    base = e.mixc(e.mul(e.mul(stones, 0.35), keep), ia.outputs['Color'], lin('#6e6963'))
    base = e.mixc(e.mul(sd, 0.6), base, sand_color(e, X, Y, 0.6))
    rip = ripple(e, X, Y, 9.0)
    height = e.add(e.madd(hh, 0.017, -0.005), e.mul(e.mul(stones, 0.0018), keep))
    height = e.add(height, e.mul(sd, e.mul(rip, 0.0035)))
    bump = e.N.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0; bump.inputs['Strength'].default_value = 1.0
    e.put(height, bump.inputs['Height'])
    b = e.N.new('ShaderNodeBsdfPrincipled')
    e.put(base, b.inputs['Base Color']); e.put(rr, b.inputs['Roughness'])
    e.L.new(bump.outputs[0], b.inputs['Normal'])
    s = mirage(e, b.outputs[0], pos, dist)
    s = haze(e, s, dist)
    e.L.new(s, out.inputs['Surface'])
    return m



def sand_material(name="sand", with_mirage=True):
    m, nt, out, e = new_mat(name)
    g = e.N.new('ShaderNodeNewGeometry'); cam = e.N.new('ShaderNodeCameraData')
    pos = g.outputs['Position']; dist = cam.outputs['View Distance']
    X, Y, Z = e.sep(pos)
    nx, ny, nz = e.sep(g.outputs['Normal'])
    col = sand_color(e, X, Y)
    slope = e.sstep(0.98, 0.75, nz)                # steeper slip faces: richer, darker
    col = e.mixc(e.mul(slope, 0.35), col, lin('#b07a4c'))
    grit = e.vor(e.per(X, Y, 28.0, 28.0, 401.0), e.mul(Z, 28.0), 'F1')
    gmask = e.mul(e.sstep(0.16, 0.08, grit), e.sstep(0.45, 0.62, e.noise(e.per(X, Y, 0.6, 0.6, 411.0), 0.0, 2.0)))
    col = e.mixc(e.mul(gmask, 0.7), col, lin('#6d5a47'))
    dark = e.sstep(0.5, 0.7, e.noise(e.per(X, Y, 0.09, 0.09, 421.0), 0.0, 3.0, 0.6))   # wind-sorted coarse patches
    col = e.mixc(e.mul(dark, 0.22), col, lin('#9c7551'))
    streak = e.noise(e.per(X, Y, 0.035, 0.5, 431.0), 0.0, 1.0)
    col = e.mixc(e.mul(e.sub(streak, 0.5), 0.9), col, lin('#e0b886'))
    rip = ripple(e, X, Y, 8.0)
    rip2 = ripple(e, e.mul(X, 0.27), Y, 8.0)
    mega = ripple(e, e.mul(X, 0.11), Y, 8.0)
    fade = e.mul(e.sstep(45.0, 12.0, dist), e.sstep(0.80, 0.97, nz))
    height = e.mul(e.add(e.mul(rip, 0.004), e.mul(rip2, 0.006)), fade)
    height = e.add(height, e.mul(gmask, 0.0015))
    height = e.add(height, e.mul(mega, e.mul(0.035, e.mul(e.sstep(260.0, 60.0, dist), e.sstep(0.75, 0.93, nz)))))
    bump = e.N.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0
    e.put(height, bump.inputs['Height'])
    b = e.N.new('ShaderNodeBsdfPrincipled')
    e.put(col, b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.93
    b.inputs['Specular IOR Level'].default_value = 0.35
    e.L.new(bump.outputs[0], b.inputs['Normal'])
    s = b.outputs[0]
    if with_mirage:
        s = mirage(e, s, pos, dist, flat=e.sstep(0.9965, 0.9995, nz), start=120.0)
    s = haze(e, s, dist)
    e.L.new(s, out.inputs['Surface'])
    return m


def post_material():
    """road delineator: white UV-stabilised plastic, black top band, amber retro-reflector facing traffic,
    sand grime splashed up from the bottom."""
    m, nt, out, e = new_mat("post")
    tc = e.N.new('ShaderNodeTexCoord'); g = e.N.new('ShaderNodeNewGeometry'); cam = e.N.new('ShaderNodeCameraData')
    X, Y, Z = e.sep(tc.outputs['Object'])
    WX, WY, WZ = e.sep(g.outputs['Position'])
    band = e.mul(e.sstep(0.74, 0.745, Z), e.sstep(0.985, 0.98, Z))
    _, ony, _ = e.sep(tc.outputs['Normal'])
    face = e.sstep(-0.3, -0.7, ony)      # front face (object -Y, towards oncoming traffic)
    refl = e.mul(e.mul(e.sstep(0.80, 0.805, Z), e.sstep(0.93, 0.925, Z)), e.mul(face, e.sstep(0.03, 0.025, e.abs(X))))
    grime_n = e.noise(e.comb(e.mul(X, 30.0), e.mul(Y, 30.0), e.mul(Z, 6.0)), 0.0, 4.0, 0.6, dim='3D')
    grime = e.mul(e.sstep(0.42, 0.0, e.add(Z, e.mul(e.sub(grime_n, 0.5), 0.3))), 0.85)
    streak = e.noise(e.comb(e.mul(X, 90.0), e.mul(Y, 90.0), e.mul(Z, 1.5)), 4.0, 3.0, 0.5, dim='3D')
    col = e.mixc(e.remap(streak, 0.3, 0.7, 0.0, 0.25), lin('#e4e1d8'), lin('#c9c2b0'))
    col = e.mixc(band, col, lin('#18181a'))
    col = e.mixc(grime, col, lin('#b08a62'))
    col = e.mixc(refl, col, lin('#F59E0B'))
    rough = e.mixc(refl, e.mixc(grime, 0.42, 0.9), 0.18)
    b = e.N.new('ShaderNodeBsdfPrincipled')
    e.put(col, b.inputs['Base Color']); e.L.new(rough, b.inputs['Roughness'])
    b.inputs['Subsurface Weight'].default_value = 0.0
    bump = e.N.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = 1.0
    hgt = e.add(e.mul(streak, 0.0004), e.mul(refl, e.mul(e.vor(e.comb(e.mul(X, 400.0), e.mul(Z, 400.0), 0.0), 0.0, 'F1', 0.0, '3D'), 0.0006)))
    e.put(hgt, bump.inputs['Height']); e.L.new(bump.outputs[0], b.inputs['Normal'])
    s = haze(e, b.outputs[0], cam.outputs['View Distance'])
    e.L.new(s, out.inputs['Surface'])
    return m


def shrub_material():
    m, nt, out, e = new_mat("shrub")
    tc = e.N.new('ShaderNodeTexCoord'); cam = e.N.new('ShaderNodeCameraData')
    X, Y, Z = e.sep(tc.outputs['Object'])
    n = e.noise(e.comb(e.mul(X, 9.0), e.mul(Y, 9.0), e.mul(Z, 9.0)), 0.0, 3.0, 0.6, dim='3D')
    col = e.mixc(e.remap(n, 0.3, 0.7, 0.0, 1.0), lin('#5b4c3b'), lin('#8a8063'))
    col = e.mixc(e.sstep(0.55, 0.75, Z), col, lin('#77744f'))      # a little dusty sage at the tips
    b = e.N.new('ShaderNodeBsdfPrincipled'); e.put(col, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = 0.8
    s = haze(e, b.outputs[0], cam.outputs['View Distance'])
    e.L.new(s, out.inputs['Surface'])
    return m


def city_material():
    """the phantom skyline: only ever seen inside the mirage. Hazy azure-violet silhouettes slightly darker than
    the horizon sky, warm gold on the faces turned to the sun, a few cyan/amber lit windows."""
    m, nt, out, e = new_mat("phantom_city")
    g = e.N.new('ShaderNodeNewGeometry'); tc = e.N.new('ShaderNodeTexCoord')
    vx, vy, vz = e.sep(view_dir(e))
    d = e.vm('NORMALIZE', e.comb(vx, vy, e.mx(e.abs(vz), 0.03)))
    sky = sky_node(nt, d)
    base = e.mixc(1.0, sky, (1, 1, 1, 1)); base.node.blend_type = 'MULTIPLY'
    base.node.inputs[7].default_value = (0.30 * BG, 0.36 * BG, 0.62 * BG, 1.0)
    sunf = e.clamp(e.vm('DOT_PRODUCT', g.outputs['Normal'], tuple(SUN_DIR)))
    gold = e.mixc(e.mul(sunf, 0.7), base, (lin('#D9B13B')[0] * 0.42, lin('#D9B13B')[1] * 0.42, lin('#D9B13B')[2] * 0.42, 1))
    X, Y, Z = e.sep(g.outputs['Position'])
    win = e.vor(e.comb(e.mul(X, 0.25), e.mul(Y, 0.25), e.mul(Z, 0.33)), 0.0, 'F1', 0.0, '3D')
    wsel = e.noise(e.comb(e.mul(X, 0.9), e.mul(Y, 0.9), e.mul(Z, 0.9)), 0.0, 1.0, 0.5, dim='3D')
    lit = e.mul(e.sstep(0.2, 0.12, win), e.sstep(0.66, 0.7, wsel))
    wc = e.mixc(e.sstep(0.3, 0.7, e.noise(e.comb(X, Z, Y), 0.0, 1.0, 0.5, dim='3D')), lin('#22D3EE'), lin('#F59E0B'))
    col = e.mixc(e.mul(lit, 0.35), gold, wc)
    em = e.N.new('ShaderNodeEmission'); e.put(col, em.inputs['Color']); em.inputs['Strength'].default_value = 1.0
    e.L.new(em.outputs[0], out.inputs['Surface'])
    return m


# ------------------------------------------------------------------------------------------------ world + sun
def build_world():
    w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear(); e = E(nt)
    tc = e.N.new('ShaderNodeTexCoord')
    sky = sky_node(nt)
    vx, vy, vz = e.sep(tc.outputs['Generated'])
    # indigo / violet dome high up and away from the sun (keeps shadows in the brand), golden band near horizon
    hi = e.sstep(0.03, 0.55, vz)
    away = e.sstep(0.3, -0.6, e.vm('DOT_PRODUCT', tc.outputs['Generated'], tuple(SUN_DIR)))
    tint = e.mixc(e.mul(hi, e.add(0.55, e.mul(away, 0.45))), (1.0, 1.0, 1.0, 1.0), (0.72, 0.62, 1.15, 1.0))
    col = e.mixc(1.0, sky, tint); col.node.blend_type = 'MULTIPLY'
    bg = e.N.new('ShaderNodeBackground'); e.put(col, bg.inputs['Color']); bg.inputs['Strength'].default_value = BG
    out = e.N.new('ShaderNodeOutputWorld'); e.L.new(bg.outputs[0], out.inputs['Surface'])
    sd = bpy.data.lights.new("sun", 'SUN'); sd.energy = 5.5; sd.angle = math.radians(0.6)
    sd.color = (1.0, 0.70, 0.45)
    so = bpy.data.objects.new("sun", sd); COL.objects.link(so)
    so.rotation_euler = (-SUN_DIR).to_track_quat('-Z', 'Y').to_euler()


# ------------------------------------------------------------------------------------------------ geometry
def follow_camera(obj):
    add_driver(obj, "location", TRAVEL, 1)


def mesh_from_np(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts)); me.vertices.foreach_set("co", verts.astype(np.float32).ravel())
    nf = len(faces); nl = faces.shape[1]
    me.loops.add(nf * nl); me.loops.foreach_set("vertex_index", faces.astype(np.int32).ravel())
    me.polygons.add(nf); me.polygons.foreach_set("loop_start", (np.arange(nf) * nl).astype(np.int32))
    me.update(); me.validate()
    return me


def graded(lo, hi, base, ratio):
    """coordinates from lo to hi (lo<0<hi) with spacing max(base, ratio*|v|)"""
    def side(lim):
        v = [0.0]
        while v[-1] < lim:
            v.append(v[-1] + max(base, ratio * v[-1]))
        return v
    pos = side(hi); neg = side(-lo)
    return np.array([-x for x in neg[:0:-1]] + pos, dtype=np.float64)


def build_terrain(mat):
    global MAX_DETAIL
    _md, MAX_DETAIL = MAX_DETAIL, 4.0
    try:
        return _build_terrain(mat)
    finally:
        MAX_DETAIL = _md


def _build_terrain(mat):
    ys = graded(-14.0, 4600.0, 0.25, 0.017); ys = ys[ys >= -14.0]
    xs = graded(-2200.0, 2200.0, 0.18, 0.017)
    nx, ny = len(xs), len(ys)
    gx, gy = np.meshgrid(xs, ys)
    verts = np.stack([gx.ravel(), gy.ravel(), np.zeros(gx.size)], 1)
    idx = np.arange(nx * ny).reshape(ny, nx)
    faces = np.stack([idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()], 1)
    me = mesh_from_np("terrain", verts, faces)
    me.materials.append(mat)
    ob = bpy.data.objects.new("terrain", me); COL.objects.link(ob)
    follow_camera(ob)
    # geometry nodes: dune heights evaluated at world coordinates (periodic), corridor + horizon camera-relative
    ng = bpy.data.node_groups.new("dunes", 'GeometryNodeTree')
    ng.interface.new_socket("Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    e = E(ng)
    gi = e.N.new('NodeGroupInput'); go = e.N.new('NodeGroupOutput')
    selfo = e.N.new('GeometryNodeSelfObject'); oi = e.N.new('GeometryNodeObjectInfo')
    e.L.new(selfo.outputs[0], oi.inputs['Object'])
    _, oy, _ = e.sep(oi.outputs['Location'])
    p = e.N.new('GeometryNodeInputPosition')
    X, YL, _ = e.sep(p.outputs[0])
    Y = e.add(YL, oy)
    ax = e.abs(X)
    # road embankment: paved crown at 0, sand falls away to the plain
    emb = e.sub(-0.03, e.mul(e.sstep(ROAD_HALF + 0.05, 8.6, ax), 0.44))
    und = e.mul(e.mul(e.sub(e.noise(e.per(X, Y, 0.07, 0.07, 501.0), 0.0, 3.0, 0.55), 0.5), 0.22), e.sstep(6.5, 13.0, ax))
    # near dune field (world-periodic): crested transverse ridges + smaller superimposed dunes
    n1 = e.noise(e.per(X, Y, 0.0075, 0.016, 511.0), 0.0, 3.0, 0.5)
    ridge = e.pw(e.clamp(e.remap(n1, 0.32, 0.78, 0.0, 1.0)), 1.7)
    n2 = e.noise(e.per(X, Y, 0.03, 0.05, 523.0), 0.4, 3.0, 0.5)
    cr = e.one_minus(e.abs(e.sub(e.mul(n2, 2.0), 1.0)))          # sharp crests
    hn = e.add(e.mul(ridge, 19.0), e.mul(e.pw(cr, 2.0), 2.6))
    modn = e.noise(e.comb(e.mul(X, 0.0022), e.mul(YL, 0.0015), 7.0), 0.0, 1.0, 0.5, dim='3D')   # camera-relative, slow
    hn = e.mul(hn, e.remap(modn, 0.3, 0.7, 0.45, 1.35))
    cw = e.add(15.0, e.mul(e.mx(YL, 0.0), 0.06))
    dmask = e.sstep(cw, e.add(cw, 32.0), ax)
    # far horizon dunes (camera-relative = at "infinity"), a wide flat corridor ahead keeps the mirage clear
    fn = e.noise(e.comb(e.mul(X, 0.0016), e.mul(YL, 0.0024), 3.0), 0.0, 4.0, 0.5, dim='3D')
    hf = e.mul(e.pw(e.clamp(e.remap(fn, 0.3, 0.75, 0.0, 1.0)), 1.5), 55.0)
    fc = e.add(140.0, e.mul(YL, 0.085))
    hf = e.mul(hf, e.sstep(fc, e.add(fc, 520.0), ax))
    wf = e.sstep(700.0, 1900.0, YL)
    h = e.add(emb, und)
    h = e.add(h, e.mul(e.mul(hn, dmask), e.one_minus(wf)))
    h = e.add(h, e.mul(hf, wf))
    sp = e.N.new('GeometryNodeSetPosition')
    e.L.new(gi.outputs[0], sp.inputs['Geometry']); e.L.new(e.comb(0.0, 0.0, h), sp.inputs['Offset'])
    ss = e.N.new('GeometryNodeSetShadeSmooth'); e.L.new(sp.outputs[0], ss.inputs['Mesh'])
    e.L.new(ss.outputs[0], go.inputs[0])
    mod = ob.modifiers.new("dunes", 'NODES'); mod.node_group = ng
    # transform blur only: the mesh rides with the camera and shading is in world space, so the sand still blurs
    # correctly; skipping deformation blur avoids re-evaluating the dunes at every motion step.
    ob.cycles.use_deform_motion = False
    return ob


def build_road(mat):
    ys = graded(-14.0, 6000.0, 2.0, 0.05); ys = ys[ys >= -14.0]
    xs = np.array([-ROAD_HALF, -ROAD_HALF / 2, 0.0, ROAD_HALF / 2, ROAD_HALF])
    gx, gy = np.meshgrid(xs, ys)
    verts = np.stack([gx.ravel(), gy.ravel(), np.zeros(gx.size)], 1)
    nx, ny = len(xs), len(ys)
    idx = np.arange(nx * ny).reshape(ny, nx)
    faces = np.stack([idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()], 1)
    me = mesh_from_np("road", verts, faces); me.materials.append(mat)
    ob = bpy.data.objects.new("road", me); COL.objects.link(ob)
    follow_camera(ob)
    return ob


def build_posts(mat):
    """white delineator posts every 20 m on both shoulders (left side offset 10 m); 8 unique leans per period."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.105; v.co.y *= 0.05; v.co.z = -0.25 + (v.co.z + 0.5) * 1.3
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.012, segments=3, affect='EDGES', profile=0.5)
    me = bpy.data.meshes.new("post"); bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    rng = np.random.default_rng(11)
    leans = [(rng.normal(0, 1.4), rng.normal(0, 1.8), rng.normal(0, 4.0), rng.uniform(-0.04, 0.03)) for _ in range(8)]
    first = None
    for side in (1, -1):
        for k in range(-1, 76):
            y = k * 20.0 + (0.0 if side > 0 else 10.0)
            li = (k % 4) + (0 if side > 0 else 4)
            lx, ly, rz, dz = leans[li]
            ob = bpy.data.objects.new("post", me); COL.objects.link(ob)
            ob.location = (side * POST_X, y, -0.09 + dz)
            ob.rotation_euler = (math.radians(lx), math.radians(ly), math.radians(rz + (180.0 if side < 0 else 0.0)))


def shrub_mesh(name, seed, sand_mat, shrub_mat):
    """a desert shrub (Calligonum-like twiggy bush) on its own small nebkha (wind-built sand mound)."""
    import bmesh
    rng = np.random.default_rng(seed)
    bm = bmesh.new()
    # mound
    r = rng.uniform(0.8, 1.25); hgt = rng.uniform(0.22, 0.38)
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=10, radius=1.0)
    for v in bm.verts:
        z = v.co.z
        v.co.x *= r * (1.0 + 0.5 * max(0.0, -v.co.y) * 0.4); v.co.y *= r * 1.25
        v.co.z = (max(z, 0.0) ** 1.4) * hgt - 0.06
    for f in bm.faces: f.material_index = 0
    nmound = len(bm.faces)
    # stems
    n = int(rng.integers(34, 52))
    for i in range(n):
        ang = rng.uniform(0, TWO_PI); tilt = rng.uniform(0.05, 0.75)
        L = rng.uniform(0.35, 0.95) * (1.0 - 0.35 * tilt)
        base = Vector((rng.normal(0, 0.06), rng.normal(0, 0.06), hgt - 0.08))
        d = Vector((math.sin(tilt) * math.cos(ang), math.sin(tilt) * math.sin(ang), math.cos(tilt)))
        segs = 3; p0 = base; rad = rng.uniform(0.006, 0.012)
        for sgi in range(segs):
            d = (d + Vector((rng.normal(0, 0.18), rng.normal(0, 0.18), rng.normal(0.05, 0.1)))).normalized()
            p1 = p0 + d * (L / segs)
            mid = (p0 + p1) / 2
            res = bmesh.ops.create_cone(bm, cap_ends=False, segments=5, radius1=rad, radius2=rad * 0.7, depth=(L / segs))
            q = Vector((0, 0, 1)).rotation_difference(d)
            bmesh.ops.rotate(bm, verts=res['verts'], cent=(0, 0, 0), matrix=q.to_matrix())
            bmesh.ops.translate(bm, verts=res['verts'], vec=mid)
            rad *= 0.7
            # twigs
            if sgi > 0:
                for _ in range(int(rng.integers(2, 5))):
                    td = (d + Vector((rng.normal(0, 0.7), rng.normal(0, 0.7), rng.normal(0.2, 0.3)))).normalized()
                    tl = rng.uniform(0.06, 0.16)
                    tp = p0 + (p1 - p0) * rng.uniform(0.2, 1.0)
                    rr = bmesh.ops.create_cone(bm, cap_ends=False, segments=3, radius1=0.003, radius2=0.001, depth=tl)
                    bmesh.ops.rotate(bm, verts=rr['verts'], cent=(0, 0, 0), matrix=Vector((0, 0, 1)).rotation_difference(td).to_matrix())
                    bmesh.ops.translate(bm, verts=rr['verts'], vec=tp + td * tl / 2)
            p0 = p1
    for i, f in enumerate(bm.faces):
        f.material_index = 0 if i < nmound else 1
        f.smooth = i < nmound
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    me.materials.append(sand_mat); me.materials.append(shrub_mat)
    return me


def build_shrubs(sand_mat, shrub_mat):
    meshes = [shrub_mesh("shrub%d" % i, 100 + i, sand_mat, shrub_mat) for i in range(4)]
    rng = np.random.default_rng(5)
    layout = []
    for i in range(9):
        side = 1 if i % 2 == 0 else -1
        x = side * rng.uniform(9.5, 14.5); y = rng.uniform(0, PERIOD)
        layout.append((x, y, rng.uniform(0.7, 1.35), rng.uniform(0, 360), int(rng.integers(0, 4))))
    for k in range(-1, 15):
        for (x, y, s, rz, vi) in layout:
            ob = bpy.data.objects.new("shrub", meshes[vi]); COL.objects.link(ob)
            ob.location = (x, y + k * PERIOD, -0.47); ob.scale = (s, s, s)
            ob.rotation_euler = (0, 0, math.radians(rz))


def build_city(mat):
    """phantom skyline ~2 km ahead, glossy-ray only: it exists only as a reflection in the mirage."""
    import bmesh
    rng = np.random.default_rng(23)
    bm = bmesh.new()
    for i in range(70):
        x = rng.normal(0, 140.0); y = rng.uniform(1900.0, 2500.0)
        h = float(np.clip(rng.lognormal(3.7, 0.55), 16.0, 220.0))
        if abs(x) < 80: h *= 1.3
        w = rng.uniform(9.0, 26.0); dpt = rng.uniform(9.0, 24.0)
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res['verts']:
            v.co.x = x + v.co.x * w; v.co.y = y + v.co.y * dpt; v.co.z = -1.0 + (v.co.z + 0.5) * h
        bmesh.ops.rotate(bm, verts=res['verts'], cent=(x, y, 0), matrix=Vector((0, 0, 1)).rotation_difference(
            Vector((math.sin(rng.uniform(-0.4, 0.4)), 1, 0)).normalized()).to_matrix())
        if h > 70 and rng.uniform() < 0.6:   # slim crown / mast
            r2 = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=w * 0.18, radius2=0.8, depth=h * 0.35)
            bmesh.ops.translate(bm, verts=r2['verts'], vec=(x, y, -1.0 + h + h * 0.175))
    me = bpy.data.meshes.new("city"); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    ob = bpy.data.objects.new("phantom_city", me); COL.objects.link(ob)
    ob.visible_camera = False; ob.visible_diffuse = False; ob.visible_shadow = False
    ob.visible_transmission = False; ob.visible_volume_scatter = False; ob.visible_glossy = True
    follow_camera(ob)


def cloud_material():
    """high cirrus streaks, lit from behind by the low sun: emission sampled from the sky itself, warmed,
    over a transparent base. Lives in camera-relative space (clouds at ~infinity)."""
    m, nt, out, e = new_mat("cirrus")
    tc = e.N.new('ShaderNodeTexCoord'); cam = e.N.new('ShaderNodeCameraData')
    X, Y, Z = e.sep(tc.outputs['Object'])
    warp = e.noise(e.comb(e.mul(X, 0.00012), e.mul(Y, 0.00025), 2.0), 0.0, 2.0, 0.5)
    big = e.noise(e.comb(e.mul(e.add(X, e.mul(warp, 9000.0)), 0.00009), e.mul(Y, 0.0006), 5.0), 0.0, 4.0, 0.6)
    fib = e.noise(e.comb(e.mul(e.add(X, e.mul(warp, 6000.0)), 0.0006), e.mul(Y, 0.009), 9.0), 0.0, 5.0, 0.65)
    mask = e.mul(e.sstep(0.47, 0.66, big), e.remap(fib, 0.3, 0.75, 0.15, 1.0))
    mask = e.mul(mask, e.sstep(75000.0, 30000.0, cam.outputs['View Distance']))
    vx, vy, vz = e.sep(view_dir(e))
    sky = sky_node(nt, e.vm('NORMALIZE', e.comb(vx, vy, e.mx(vz, 0.02))))
    sunw = e.pw(e.clamp(e.vm('DOT_PRODUCT', view_dir(e), tuple(SUN_DIR))), 6.0)
    warm = e.mixc(e.add(0.35, e.mul(sunw, 0.6)), (0.92, 0.84, 1.0, 1.0), (1.0, 0.72, 0.42, 1.0))
    col = e.mixc(1.0, sky, warm); col.node.blend_type = 'MULTIPLY'
    em = e.N.new('ShaderNodeEmission'); e.put(col, em.inputs['Color'])
    em.inputs['Strength'].default_value = BG * 1.9
    tr = e.N.new('ShaderNodeBsdfTransparent')
    s = e.mixs(e.mul(mask, 0.75), tr.outputs[0], em.outputs[0])
    e.L.new(s, out.inputs['Surface'])
    return m


def build_clouds(mat):
    me = mesh_from_np("cirrus", np.array([[-40000, -6000, 2600], [40000, -6000, 2600], [40000, 90000, 2600], [-40000, 90000, 2600]], float),
                      np.array([[0, 1, 2, 3]]))
    me.materials.append(mat)
    ob = bpy.data.objects.new("cirrus", me); COL.objects.link(ob)
    ob.visible_shadow = False; ob.visible_diffuse = False
    follow_camera(ob)


def build_camera():
    cam = bpy.data.cameras.new("cam"); cam.lens = 50.0; cam.sensor_width = 36.0; cam.sensor_fit = 'HORIZONTAL'
    cam.clip_start = 0.05; cam.clip_end = 120000.0
    cam.dof.use_dof = True; cam.dof.focus_distance = 30.0; cam.dof.aperture_fstop = 4.0
    cam.dof.aperture_blades = 7; cam.dof.aperture_ratio = 1.0
    co = bpy.data.objects.new("cam", cam); COL.objects.link(co); sc.camera = co
    ph = "2*pi*(frame-1)/%d" % NF
    add_driver(co, "location", "1.78 + 0.035*sin(%s)" % ph, 0)
    add_driver(co, "location", TRAVEL, 1)
    add_driver(co, "location", "%g + 0.008*sin(2*%s + 1.0)" % (CAM_H, ph), 2)
    add_driver(co, "rotation_euler", "(88.6 + 0.06*sin(%s + 2.0))*pi/180" % ph, 0)
    add_driver(co, "rotation_euler", "(0.15*sin(%s + 0.7))*pi/180" % ph, 1)
    add_driver(co, "rotation_euler", "(0.25*sin(%s + 1.3))*pi/180" % ph, 2)
    return co


# ------------------------------------------------------------------------------------------------ render settings
def setup_render():
    sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
    sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
    cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05
    cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
    try:
        cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
    except Exception: pass
    cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 0
    cy.volume_bounces = 0; cy.transparent_max_bounces = 3
    cy.caustics_reflective = False; cy.caustics_refractive = False
    cy.sample_clamp_indirect = 6.0; cy.blur_glossy = 0.5
    cy.use_auto_tile = True; cy.tile_size = 1024; cy.seed = 0
    sc.render.use_persistent_data = True
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
    if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
    sc.render.film_transparent = False
    sc.view_settings.view_transform = 'AgX'
    for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
        try: sc.view_settings.look = look; break
        except Exception: pass
    sc.view_settings.exposure = -1.3


# ------------------------------------------------------------------------------------------------ post (numpy)
def horizon_row(co):
    from bpy_extras.object_utils import world_to_camera_view
    mw = co.matrix_world
    p = mw.translation + Vector((0.0, 6000.0, 0.0))
    v = world_to_camera_view(sc, co, p)
    return (1.0 - v.y) * H


def bilinear(img, sx, sy):
    h, w = img.shape[:2]
    x0 = np.clip(np.floor(sx).astype(np.int32), 0, w - 2); y0 = np.clip(np.floor(sy).astype(np.int32), 0, h - 2)
    fx = np.clip(sx - x0, 0, 1)[..., None]; fy = np.clip(sy - y0, 0, 1)[..., None]
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) +
            img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def post(path, frame, hrow):
    """heat shimmer (refraction wobble in a band at and below the horizon, integer cycles per loop), gentle
    grade (indigo in the deep shadows), vignette, faint lateral chromatic aberration, fine grain."""
    from PIL import Image
    im = np.asarray(Image.open(path).convert('RGB')).astype(np.float32) / 255.0
    h, w, _ = im.shape
    t = ((frame - 1) % NF) / NF
    s = h / 1080.0
    # --- heat shimmer
    r0 = int(max(0, hrow - 0.03 * h)); r1 = int(min(h, hrow + 0.16 * h))
    if r1 > r0 + 2:
        yy, xx = np.mgrid[r0:r1, 0:w].astype(np.float32)
        rel = (yy - hrow) / h
        wgt = np.where(rel < 0, np.exp(-(rel / 0.007) ** 2), np.exp(-((rel - 0.012) / 0.05) ** 2))
        rng = np.random.default_rng(77)
        dy = np.zeros_like(xx); dx = np.zeros_like(xx)
        for i in range(9):
            fx = rng.uniform(25, 70) * (w / 1920.0) / w * 1920.0 / 1920.0
            fy = rng.uniform(90, 220)
            n = int(rng.integers(14, 38)); ph = rng.uniform(0, TWO_PI); a = rng.uniform(0.5, 1.0)
            ang = TWO_PI * (fx * xx / w + fy * yy / h + n * t) + ph
            dy += a * np.sin(ang)
            dx += 0.35 * a * np.sin(ang * 0.7 + 1.3 * ph)
        amp = 0.42 * s
        sy = yy + dy * amp * wgt; sx = xx + dx * amp * wgt
        im[r0:r1] = bilinear(im, sx, sy)
    # --- grade
    lum = (im * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
    sh = np.clip(1.0 - lum / 0.35, 0, 1) ** 2
    im = im + sh * np.array([0.010, 0.004, 0.028], np.float32)
    # --- vignette + lateral CA
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx - w / 2) / (w / 2); ny = (yy - h / 2) / (h / 2)
    vig = 1.0 - 0.14 * (0.75 * (nx * nx + ny * ny)) ** 1.3
    out = np.empty_like(im)
    for ch, k in ((0, 1.0 + 0.0005), (1, 1.0), (2, 1.0 - 0.0005)):
        sx = (xx - w / 2) * k + w / 2; sy = (yy - h / 2) * k + h / 2
        out[..., ch] = bilinear(im[..., ch:ch + 1], sx, sy)[..., 0]
    out *= vig[..., None]
    rng = np.random.default_rng(1000 + (frame - 1) % NF)
    g = rng.normal(0.0, 1.0, (h, w)).astype(np.float32)
    lum = out.mean(-1, keepdims=True)
    out += g[..., None] * 0.010 * (0.35 + 0.65 * np.sqrt(np.clip(lum, 0, 1)))
    Image.fromarray((np.clip(out, 0, 1) * 255.0 + 0.5).astype(np.uint8)).save(path, compress_level=6)


# ------------------------------------------------------------------------------------------------ main
def _zr(me):
    a = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", a); z = a[2::3]
    return float(z.min()), float(z.max())


_ORIG = {}
def _variant(v):
    plain = bpy.data.materials.get("plain") or bpy.data.materials.new("plain")
    for name in ("road", "terrain"):
        ob = bpy.data.objects[name]
        _ORIG.setdefault(name, ob.data.materials[0])
        ob.data.materials[0] = _ORIG[name]
    for ob in bpy.data.objects:
        ob.hide_render = False
    sc.render.use_motion_blur = True; sc.camera.data.dof.use_dof = True
    if v == 2: bpy.data.objects["road"].data.materials[0] = plain
    if v == 3: bpy.data.objects["terrain"].data.materials[0] = plain
    if v == 4: bpy.data.objects["cirrus"].hide_render = True
    if v == 5: sc.render.use_motion_blur = False; sc.camera.data.dof.use_dof = False
    if v == 6:
        for ob in bpy.data.objects:
            if ob.name.startswith(("shrub", "post")): ob.hide_render = True
    if v == 7: bpy.data.objects["phantom_city"].hide_render = True


def main():
    t0 = time.time()
    setup_render()
    build_world()
    road = road_material(); sand = sand_material(); post_m = post_material(); shrub = shrub_material()
    sand_near = sand_material("sand_mound", with_mirage=False)
    city = city_material()
    build_terrain(sand)
    build_road(road)
    build_posts(post_m)
    build_shrubs(sand_near, shrub)
    build_city(city)
    build_clouds(cloud_material())
    co = build_camera()
    print("scene built in %.1f s" % (time.time() - t0), flush=True)
    if A.build_only:
        for f in (1, 151, 301):
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            ter = bpy.data.objects["terrain"].evaluated_get(dg)
            print("f", f, "cam", tuple(round(v, 3) for v in co.matrix_world.translation), "terrain y", round(ter.location.y, 3),
                  "hrow %.1f" % horizon_row(co), "verts", len(ter.data.vertices),
                  "zrange %.2f %.2f" % _zr(ter.data))
        return
    os.makedirs(A.out, exist_ok=True)
    for f in range(A.start, A.end + 1):
        if f > 1000:   # TEMP profiling variants
            _variant(f - 1000)
            sc.frame_set(150)
        else:
            sc.frame_set(f)
        hrow = horizon_row(co)
        path = os.path.join(A.out, "frame_%04d.png" % f)
        sc.render.filepath = path
        t1 = time.time(); bpy.ops.render.render(write_still=True); tr = time.time() - t1
        if not A.no_post:
            post(path, f, hrow)
        print("FRAME %d  render %.1f s  total %.1f s  %dx%d samples=%d" % (f, tr, time.time() - t1, W, H, A.samples), flush=True)


main()
