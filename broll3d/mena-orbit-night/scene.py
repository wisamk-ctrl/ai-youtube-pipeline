"""mena-orbit-night - Earth from orbit at night over the Middle East, dawn approaching from the east.

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Builds everything from nothing (factory settings). Geography textures live in ./tex (generated once by
geo_textures.py from PyPI data: global-land-mask + basemap-data). This script needs only bpy, numpy, PIL, stdlib.
1 Blender unit = 1000 km. Earth centred at the origin. 30 fps, 300 frames, seamless loop (camera on a closed path).
"""
import argparse
import math
import os
import sys
import time

import numpy as np
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, 'tex')
FPS, NF = 30, 300
R = 6.371
REGION = (18.0, 62.0, 12.0, 48.0)     # must match geo_textures.REGION
WIDE = (-20.0, 110.0, -20.0, 72.0)    # must match geo_textures.WIDE

# camera: above the western Black Sea, looking south-south-east over Turkiye, the Levant, the Nile and Arabia
CAM = dict(lat=44.5, lon=29.0, alt=2.35, tlat=31.2, tlon=37.0, lens=17.0)
# sun below the eastern horizon: subsolar point far to the east (dawn line over Pakistan / eastern Iran)
SUN_LAT, SUN_LON = -20.0, 140.0
# moon: placed so its glint falls on the eastern Mediterranean
GLINT_LAT, GLINT_LON = 33.4, 27.6


def ll2v(lat, lon, r=R):
    la, lo = math.radians(lat), math.radians(lon)
    return Vector((r * math.cos(la) * math.cos(lo), r * math.cos(la) * math.sin(lo), r * math.sin(la)))


def sun_dir():
    return ll2v(SUN_LAT, SUN_LON, 1.0).normalized()


# ------------------------------------------------------------------------------------------------
# geometry: lat/lon grid spheres with exact lat/lon UVs (fine where visible, coarse elsewhere)
# ------------------------------------------------------------------------------------------------
def axis(lo, hi, fine_lo, fine_hi, fine, coarse):
    a = list(np.arange(lo, fine_lo, coarse)) + list(np.arange(fine_lo, fine_hi, fine)) + \
        list(np.arange(fine_hi, hi + 1e-6, coarse))
    return np.unique(np.round(np.array(a, np.float64), 6))


def grid_sphere(name, radius, fine=0.25, coarse=2.0, lat_fine=(-30, 75), lon_fine=(-30, 120)):
    lons = axis(-180.0, 180.0, lon_fine[0], lon_fine[1], fine, coarse)
    lats = axis(-89.0, 89.0, lat_fine[0], lat_fine[1], fine, coarse)
    nl, na = len(lons), len(lats)
    LO, LA = np.meshgrid(np.radians(lons), np.radians(lats))
    verts = np.stack([radius * np.cos(LA) * np.cos(LO), radius * np.cos(LA) * np.sin(LO),
                      radius * np.sin(LA)], -1).reshape(-1, 3)
    ii = np.arange(na - 1)[:, None] * nl + np.arange(nl - 1)[None, :]
    quads = np.stack([ii, ii + 1, ii + 1 + nl, ii + nl], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co', verts.astype(np.float32).ravel())
    me.loops.add(quads.size)
    me.loops.foreach_set('vertex_index', quads.astype(np.int32).ravel())
    me.polygons.add(len(quads))
    me.polygons.foreach_set('loop_start', (np.arange(len(quads)) * 4).astype(np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(quads), 4, np.int32))
    me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(quads), bool))
    vlon = np.repeat(lons[None, :], na, 0).ravel()
    vlat = np.repeat(lats[:, None], nl, 1).ravel()
    li = quads.ravel()
    for uvname, (lo0, lo1, la0, la1) in (('reg', REGION), ('wide', WIDE)):
        uv = me.uv_layers.new(name=uvname)
        u = (vlon[li] - lo0) / (lo1 - lo0)
        v = (vlat[li] - la0) / (la1 - la0)
        uv.data.foreach_set('uv', np.stack([u, v], -1).astype(np.float32).ravel())
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ------------------------------------------------------------------------------------------------
# node helpers
# ------------------------------------------------------------------------------------------------
class NB:
    def __init__(self, mat):
        mat.use_nodes = True
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.x = 0

    def n(self, typ, **props):
        nd = self.nt.nodes.new(typ)
        nd.location = (self.x, 0)
        self.x += 40
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.nt.links.new(a, b)

    def val(self, v):
        nd = self.n('ShaderNodeValue')
        nd.outputs[0].default_value = v
        return nd.outputs[0]

    def inp(self, x):
        return x if not isinstance(x, (int, float)) else self.val(float(x))

    def math(self, op, a, b=None, clamp=False):
        nd = self.n('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                nd.inputs[i].default_value = float(x)
            else:
                self.link(x, nd.inputs[i])
        return nd.outputs[0]

    def vmath(self, op, a, b=None, scale=None):
        nd = self.n('ShaderNodeVectorMath', operation=op)
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (tuple, list, Vector)):
                nd.inputs[i].default_value = tuple(x)
            else:
                self.link(x, nd.inputs[i])
        if scale is not None:
            if isinstance(scale, (int, float)):
                nd.inputs[3].default_value = scale
            else:
                self.link(scale, nd.inputs[3])
        out = 'Value' if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else 'Vector'
        return nd.outputs[out]

    def smooth(self, x, e0, e1):
        nd = self.n('ShaderNodeMapRange', interpolation_type='SMOOTHSTEP', clamp=True)
        self.link(x, nd.inputs['Value'])
        nd.inputs['From Min'].default_value = e0
        nd.inputs['From Max'].default_value = e1
        nd.inputs['To Min'].default_value = 0.0
        nd.inputs['To Max'].default_value = 1.0
        return nd.outputs['Result']

    def mixf(self, f, a, b):
        nd = self.n('ShaderNodeMix', data_type='FLOAT')
        for sock, x in ((nd.inputs[0], f), (nd.inputs[2], a), (nd.inputs[3], b)):
            if isinstance(x, (int, float)):
                sock.default_value = float(x)
            else:
                self.link(x, sock)
        return nd.outputs[0]

    def mixc(self, f, a, b, blend='MIX'):
        nd = self.n('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        for sock, x in ((nd.inputs[0], f), (nd.inputs[6], a), (nd.inputs[7], b)):
            if isinstance(x, (int, float)):
                sock.default_value = float(x)
            elif isinstance(x, tuple):
                sock.default_value = x if len(x) == 4 else tuple(x) + (1.0,)
            else:
                self.link(x, sock)
        return nd.outputs[2]

    def combine(self, r, g, b):
        nd = self.n('ShaderNodeCombineXYZ')
        for i, x in enumerate((r, g, b)):
            if isinstance(x, (int, float)):
                nd.inputs[i].default_value = float(x)
            else:
                self.link(x, nd.inputs[i])
        return nd.outputs[0]

    def sep(self, v):
        nd = self.n('ShaderNodeSeparateXYZ')
        self.link(v, nd.inputs[0])
        return nd.outputs[0], nd.outputs[1], nd.outputs[2]

    def image(self, path, colorspace, uvname, interp='Linear'):
        img = bpy.data.images.load(path, check_existing=True)
        img.colorspace_settings.name = colorspace
        nd = self.n('ShaderNodeTexImage', interpolation=interp, extension='EXTEND')
        nd.image = img
        uv = self.n('ShaderNodeUVMap', uv_map=uvname)
        self.link(uv.outputs[0], nd.inputs[0])
        return nd

    def region_mask(self):
        """1 inside the hi-res region texture, fading to 0 over ~1.3 degrees at its edges"""
        uv = self.n('ShaderNodeUVMap', uv_map='reg')
        u, v, _ = self.sep(uv.outputs[0])
        m = self.math('MINIMUM', self.math('MINIMUM', u, self.math('SUBTRACT', 1.0, u)),
                      self.math('MINIMUM', v, self.math('SUBTRACT', 1.0, v)))
        return self.smooth(m, 0.004, 0.03)

    def blended(self, name, colorspace, interp='Linear'):
        a = self.image(os.path.join(TEX, '%s_wide.png' % name), colorspace, 'wide', interp)
        b = self.image(os.path.join(TEX, '%s_reg.png' % name), colorspace, 'reg', interp)
        m = self.region_mask()
        col = self.mixc(m, a.outputs['Color'], b.outputs['Color'])
        alpha = self.mixf(m, a.outputs['Alpha'], b.outputs['Alpha'])
        return col, alpha


def vec_const(nb, v):
    return nb.combine(float(v[0]), float(v[1]), float(v[2]))


# ------------------------------------------------------------------------------------------------
# materials
# ------------------------------------------------------------------------------------------------
def earth_material(light_strength):
    mat = bpy.data.materials.new('earth')
    try:
        mat.cycles.emission_sampling = 'NONE'
    except Exception:
        pass
    nb = NB(mat)
    alb, land = nb.blended('albedo', 'sRGB')
    lights, _ = nb.blended('lights', 'Non-Color', 'Linear')
    lin = nb.mixc(1.0, lights, lights, 'MULTIPLY')                 # sqrt-encoded -> linear
    landf = nb.smooth(land, 0.3, 0.7)

    tc = nb.n('ShaderNodeTexCoord')
    nrm = nb.vmath('NORMALIZE', tc.outputs['Object'])
    s = nb.vmath('DOT_PRODUCT', nrm, vec_const(nb, sun_dir()))

    land_b = nb.n('ShaderNodeBsdfPrincipled')
    nb.link(alb, land_b.inputs['Base Color'])
    land_b.inputs['Roughness'].default_value = 0.93
    land_b.inputs['Specular IOR Level'].default_value = 0.25
    # fine relief bump so grazing dawn light rakes the desert
    noise = nb.n('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 900.0
    noise.inputs['Detail'].default_value = 6.0
    nb.link(tc.outputs['Object'], noise.inputs['Vector'])
    bump = nb.n('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.25
    bump.inputs['Distance'].default_value = 0.002
    nb.link(noise.outputs['Fac'], bump.inputs['Height'])
    nb.link(bump.outputs['Normal'], land_b.inputs['Normal'])

    sea = nb.n('ShaderNodeBsdfPrincipled')
    sea.inputs['Base Color'].default_value = (0.0035, 0.0065, 0.016, 1)
    sea.inputs['IOR'].default_value = 1.333
    sea.inputs['Specular IOR Level'].default_value = 0.5
    wind = nb.n('ShaderNodeTexNoise')
    wind.inputs['Scale'].default_value = 3.0
    wind.inputs['Detail'].default_value = 5.0
    nb.link(tc.outputs['Object'], wind.inputs['Vector'])
    rough = nb.n('ShaderNodeMapRange')
    nb.link(wind.outputs['Fac'], rough.inputs['Value'])
    rough.inputs['From Min'].default_value = 0.35
    rough.inputs['From Max'].default_value = 0.65
    rough.inputs['To Min'].default_value = 0.18
    rough.inputs['To Max'].default_value = 0.34
    nb.link(rough.outputs['Result'], sea.inputs['Roughness'])

    mix = nb.n('ShaderNodeMixShader')
    nb.link(landf, mix.inputs[0])
    nb.link(sea.outputs[0], mix.inputs[1])
    nb.link(land_b.outputs[0], mix.inputs[2])

    # city lights + civil-twilight skylight just beyond the terminator
    em = nb.n('ShaderNodeEmission')
    tw = nb.math('MULTIPLY', nb.smooth(s, -0.11, 0.0), nb.math('SUBTRACT', 1.0, nb.smooth(s, 0.02, 0.25)))
    twc = nb.mixc(1.0, alb, (0.30, 0.42, 0.85, 1), 'MULTIPLY')
    twc = nb.mixc(1.0, twc, nb.combine(tw, tw, tw), 'MULTIPLY')
    twc = nb.mixc(1.0, twc, nb.combine(landf, landf, landf), 'MULTIPLY')
    twc = nb.mixc(1.0, twc, (0.35, 0.35, 0.35, 1), 'MULTIPLY')
    lit = nb.mixc(1.0, lin, (light_strength,) * 3 + (1,), 'MULTIPLY')
    tot = nb.mixc(1.0, lit, twc, 'ADD')
    nb.link(tot, em.inputs['Color'])
    em.inputs['Strength'].default_value = 1.0
    add = nb.n('ShaderNodeAddShader')
    nb.link(mix.outputs[0], add.inputs[0])
    nb.link(em.outputs[0], add.inputs[1])
    out = nb.n('ShaderNodeOutputMaterial')
    nb.link(add.outputs[0], out.inputs['Surface'])
    return mat


def cloud_material():
    mat = bpy.data.materials.new('clouds')
    try:
        mat.cycles.emission_sampling = 'NONE'
    except Exception:
        pass
    nb = NB(mat)
    cov, _ = nb.blended('clouds', 'Non-Color', 'Linear')
    c = nb.sep(cov)[0]
    tc = nb.n('ShaderNodeTexCoord')
    det = nb.n('ShaderNodeTexNoise')
    det.inputs['Scale'].default_value = 55.0          # ~20-50 km cells and streets
    det.inputs['Detail'].default_value = 10.0
    det.inputs['Roughness'].default_value = 0.62
    det.inputs['Distortion'].default_value = 0.4
    nb.link(tc.outputs['Object'], det.inputs['Vector'])
    det2 = nb.n('ShaderNodeTexNoise')
    det2.inputs['Scale'].default_value = 260.0
    det2.inputs['Detail'].default_value = 6.0
    nb.link(tc.outputs['Object'], det2.inputs['Vector'])
    n = nb.math('ADD', nb.math('MULTIPLY', det.outputs['Fac'], 0.8), nb.math('MULTIPLY', det2.outputs['Fac'], 0.4))
    c = nb.math('MULTIPLY', c, nb.math('ADD', 0.1, nb.math('MULTIPLY', n, 1.3)))
    c = nb.math('MULTIPLY', nb.math('POWER', nb.smooth(c, 0.18, 0.70), 1.4), 0.9)
    bs = nb.n('ShaderNodeBsdfDiffuse')
    bs.inputs['Color'].default_value = (0.80, 0.81, 0.84, 1)
    bs.inputs['Roughness'].default_value = 1.0
    # billowed tops: bump from the cloud density itself so low moonlight rakes the cells
    bump = nb.n('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.9
    bump.inputs['Distance'].default_value = 0.004
    nb.link(nb.math('MULTIPLY', n, c), bump.inputs['Height'])
    nb.link(bump.outputs['Normal'], bs.inputs['Normal'])
    tr = nb.n('ShaderNodeBsdfTransparent')
    mix = nb.n('ShaderNodeMixShader')
    nb.link(c, mix.inputs[0])
    nb.link(tr.outputs[0], mix.inputs[1])
    nb.link(bs.outputs[0], mix.inputs[2])
    out = nb.n('ShaderNodeOutputMaterial')
    nb.link(mix.outputs[0], out.inputs['Surface'])
    return mat


def atmosphere_material(k_ray, k_mie, k_glow, k_night):
    """Analytic thin-shell atmosphere. For a ray through the shell: impact parameter b = |P x I|.
    Limb rays (b > R): optical depth ~ exp(-(b-R)/H). Ground rays: depth ~ 1/mu at the ground.
    Lit by the sun where the scattering point is above the earth's shadow (twilight reddening near it)."""
    mat = bpy.data.materials.new('atmosphere')
    try:
        mat.cycles.emission_sampling = 'NONE'
    except Exception:
        pass
    nb = NB(mat)
    geo = nb.n('ShaderNodeNewGeometry')
    P, I = geo.outputs['Position'], geo.outputs['Incoming']
    pdi = nb.vmath('DOT_PRODUCT', P, I)
    b = nb.vmath('LENGTH', nb.vmath('CROSS_PRODUCT', P, I))
    a = nb.math('SUBTRACT', b, R)
    limb = nb.math('GREATER_THAN', a, 0.0)
    a0 = nb.math('MAXIMUM', a, 0.0)       # clamp: exp() of a negative altitude overflows -> NaN in the mix
    # limb optical depth: two scale heights
    tl = nb.math('ADD', nb.math('MULTIPLY', nb.math('EXPONENT', nb.math('DIVIDE', a0, -0.0075)), 4.0),
                 nb.math('MULTIPLY', nb.math('EXPONENT', nb.math('DIVIDE', a0, -0.022)), 0.6))
    # ground rays: tau0 / mu
    br = nb.math('DIVIDE', b, R)
    mu = nb.math('SQRT', nb.math('MAXIMUM', nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', br, br)), 0.0))
    tg = nb.math('MINIMUM', nb.math('DIVIDE', 0.16, nb.math('MAXIMUM', mu, 0.01)), 4.6)
    tau = nb.mixf(limb, tg, tl)
    # scattering point X = P - I * t, t = P.I - sqrt(max(R^2 - b^2, 0))
    t = nb.math('SUBTRACT', pdi, nb.math('SQRT', nb.math('MAXIMUM',
                nb.math('SUBTRACT', R * R, nb.math('MULTIPLY', b, b)), 0.0)))
    X = nb.vmath('SUBTRACT', P, nb.vmath('SCALE', I, scale=t))
    S = vec_const(nb, sun_dir())
    s = nb.vmath('DOT_PRODUCT', nb.vmath('NORMALIZE', X), S)
    # sunlit if above the earth shadow; the higher the limb point, the further past the terminator it stays lit
    ahi = nb.math('MAXIMUM', a, 0.0)
    shadow_edge = nb.math('MULTIPLY', -1.0, nb.math('SQRT', nb.math('MULTIPLY', 2.0 / R, nb.math('ADD', ahi, 0.012))))
    lit = nb.smooth(nb.math('SUBTRACT', s, shadow_edge), -0.02, 0.10)
    warm = nb.smooth(s, -0.12, 0.10)
    illum = nb.mixc(warm, (1.0, 0.30, 0.06, 1), (1.0, 0.95, 0.88, 1))
    # phase: rayleigh + forward mie toward the sun (dawn limb brightest toward the sunrise)
    cos = nb.math('MULTIPLY', nb.vmath('DOT_PRODUCT', I, S), -1.0)
    ray = nb.math('MULTIPLY', nb.math('ADD', 1.0, nb.math('MULTIPLY', cos, cos)), 0.75)
    mie = nb.math('POWER', nb.math('MULTIPLY', nb.math('ADD', cos, 1.0), 0.5), 10.0)
    # rayleigh colour per channel: 1 - exp(-tau * beta)
    beta = (0.08, 0.30, 1.0)
    ch = [nb.math('SUBTRACT', 1.0, nb.math('EXPONENT', nb.math('MULTIPLY', tau, -bt))) for bt in beta]
    ext = [nb.math('EXPONENT', nb.math('MULTIPLY', tau, -bt * 0.35)) for bt in beta]
    scat = nb.combine(*ch)
    rcol = nb.mixc(1.0, scat, illum, 'MULTIPLY')
    rk = nb.math('MULTIPLY', nb.math('MULTIPLY', lit, ray), k_ray)
    rcol = nb.mixc(1.0, rcol, nb.combine(rk, rk, rk), 'MULTIPLY')
    mfac = nb.math('MULTIPLY', nb.math('MULTIPLY', nb.math('SUBTRACT', 1.0, nb.math('EXPONENT',
                   nb.math('MULTIPLY', tau, -0.25))), nb.math('MULTIPLY', lit, mie)), k_mie)
    mcol = nb.mixc(1.0, illum, nb.combine(mfac, mfac, mfac), 'MULTIPLY')
    # night: thin airglow line at ~95 km on the limb, and a faint indigo night-sky scatter
    d = nb.math('DIVIDE', nb.math('SUBTRACT', a, 0.095), 0.0075)
    glow = nb.math('MULTIPLY', nb.math('EXPONENT', nb.math('MULTIPLY', nb.math('MULTIPLY', d, d), -1.0)), limb)
    glow = nb.math('MULTIPLY', glow, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', lit, 0.8)))
    gk = nb.math('MULTIPLY', glow, k_glow)
    gcol = nb.mixc(1.0, (0.20, 0.62, 0.72, 1), nb.combine(gk, gk, gk), 'MULTIPLY')
    nk = nb.math('MULTIPLY', nb.math('SUBTRACT', 1.0, nb.math('EXPONENT', nb.math('MULTIPLY', tau, -0.5))), k_night)
    ncol = nb.mixc(1.0, (0.16, 0.10, 0.42, 1), nb.combine(nk, nk, nk), 'MULTIPLY')
    em_c = nb.mixc(1.0, nb.mixc(1.0, rcol, mcol, 'ADD'), nb.mixc(1.0, gcol, ncol, 'ADD'), 'ADD')
    front = nb.math('SUBTRACT', 1.0, geo.outputs['Backfacing'])
    em_c = nb.mixc(1.0, em_c, nb.combine(front, front, front), 'MULTIPLY')
    em = nb.n('ShaderNodeEmission')
    nb.link(em_c, em.inputs['Color'])
    tr = nb.n('ShaderNodeBsdfTransparent')
    tcol = nb.mixc(geo.outputs['Backfacing'], nb.combine(*ext), (1.0, 1.0, 1.0, 1))
    nb.link(tcol, tr.inputs['Color'])
    add = nb.n('ShaderNodeAddShader')
    nb.link(tr.outputs[0], add.inputs[0])
    nb.link(em.outputs[0], add.inputs[1])
    out = nb.n('ShaderNodeOutputMaterial')
    nb.link(add.outputs[0], out.inputs['Surface'])
    return mat


# ------------------------------------------------------------------------------------------------
# camera path (closed loop) and lights
# ------------------------------------------------------------------------------------------------
def cam_at(frame):
    ph = 2 * math.pi * ((frame - 1) % NF) / NF
    c = ll2v(CAM['lat'] + 0.22 * math.sin(ph), CAM['lon'] + 0.38 * math.cos(ph) - 0.38, R + CAM['alt'] +
             0.015 * math.sin(ph + 1.1))
    tgt = ll2v(CAM['tlat'] + 0.10 * math.sin(ph + 0.7), CAM['tlon'] + 0.16 * math.cos(ph + 0.7) - 0.16)
    f = (tgt - c).normalized()
    up = c.normalized()
    r = f.cross(up).normalized()
    u = r.cross(f)
    roll = math.radians(0.35 * math.sin(ph + 2.0))
    r2 = r * math.cos(roll) + u * math.sin(roll)
    u2 = u * math.cos(roll) - r * math.sin(roll)
    m = Matrix((r2, u2, -f)).transposed()
    return c, m.to_quaternion(), (tgt - c).length


def build_scene(preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    world = bpy.data.worlds.new('space')
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1)
    bg.inputs['Strength'].default_value = 0.0
    scn.world = world

    earth = grid_sphere('earth', R)
    earth.data.materials.append(earth_material(light_strength=7.0))
    clouds = grid_sphere('clouds', R + 0.007, fine=0.25)
    clouds.data.materials.append(cloud_material())
    atmo = grid_sphere('atmosphere', R + 0.16, fine=0.5, coarse=3.0)
    atmo.data.materials.append(atmosphere_material(k_ray=1.3, k_mie=1.2, k_glow=0.10, k_night=0.10))
    for ob in (clouds, atmo):
        try:
            ob.visible_shadow = False          # shadow rays never evaluate the shells (speed)
        except Exception:
            pass

    # sun: below the eastern horizon for most of the frame
    sd = bpy.data.lights.new('sun', 'SUN')
    sd.energy = 4.0
    sd.angle = math.radians(0.53)
    sd.color = (1.0, 0.96, 0.90)
    sun = bpy.data.objects.new('sun', sd)
    scn.collection.objects.link(sun)
    sun.rotation_euler = sun_dir().to_track_quat('Z', 'Y').to_euler()

    # moon: direction chosen so its specular glint sits on the eastern Mediterranean (frame 1 camera)
    c0, _, _ = cam_at(1)
    g = ll2v(GLINT_LAT, GLINT_LON)
    n = g.normalized()
    v = (g - c0).normalized()
    mdir = (v - 2 * v.dot(n) * n).normalized()
    md = bpy.data.lights.new('moon', 'SUN')
    md.energy = 0.14
    md.angle = math.radians(0.52)
    md.color = (0.70, 0.70, 1.0)
    moon = bpy.data.objects.new('moon', md)
    scn.collection.objects.link(moon)
    moon.rotation_euler = mdir.to_track_quat('Z', 'Y').to_euler()

    camd = bpy.data.cameras.new('cam')
    camd.lens = CAM['lens']
    camd.sensor_width = 36.0
    camd.sensor_fit = 'HORIZONTAL'
    camd.clip_start = 0.01
    camd.clip_end = 100.0
    camd.dof.use_dof = True
    camd.dof.aperture_fstop = 4.0
    camd.dof.aperture_blades = 6
    cam = bpy.data.objects.new('camera', camd)
    scn.collection.objects.link(cam)
    scn.camera = cam
    cam.rotation_mode = 'QUATERNION'
    try:
        bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
    except Exception:
        pass
    for fr in range(0, NF + 3):
        c, q, dist = cam_at(fr)
        cam.location = c
        cam.rotation_quaternion = q
        camd.dof.focus_distance = dist
        cam.keyframe_insert('location', frame=fr)
        cam.keyframe_insert('rotation_quaternion', frame=fr)
        camd.keyframe_insert('dof.focus_distance', frame=fr)
    return cam


def setup_render(res, samples, preview):
    scn = bpy.context.scene
    r = scn.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y = res
    r.resolution_percentage = 100
    r.fps = FPS
    scn.frame_start, scn.frame_end = 1, NF
    r.use_persistent_data = True
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
    r.film_transparent = False
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_depth = '16'
    r.image_settings.color_mode = 'RGB'
    c = scn.cycles
    c.device = 'CPU'
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.04 if not preview else 0.06
    c.adaptive_min_samples = 0
    c.use_denoising = True
    c.denoiser = 'OPENIMAGEDENOISE'
    try:
        c.denoising_prefilter = 'ACCURATE'
        c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    except Exception:
        pass
    # every light here is direct (sun, moon, emissive city lights, analytic atmosphere): no indirect bounces needed
    c.max_bounces = 0
    c.diffuse_bounces = 0
    c.glossy_bounces = 0
    c.transmission_bounces = 0
    c.transparent_max_bounces = 6
    c.volume_bounces = 0
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 2.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False
    c.caustics_refractive = False
    try:
        c.use_light_tree = False          # two distant lights only
    except Exception:
        pass
    c.use_animated_seed = True
    c.seed = 23
    try:
        c.texture_limit_render = 'OFF'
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
    vs.exposure = 0.3
    vs.gamma = 1.0


# ------------------------------------------------------------------------------------------------
# lens finishing: gentle grade (indigo shadows, warm highlights), slight lateral CA, vignette, fine grain
# ------------------------------------------------------------------------------------------------
def finish(raw_path, out_path, frame):
    from PIL import Image
    img = bpy.data.images.load(raw_path)
    img.colorspace_settings.name = 'Non-Color'
    img.reload()
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    a = px.reshape(h, w, 4)[::-1, :, :3].copy()
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    # grade: lift the deepest shadows toward indigo (never grey), a touch of warmth in the highlights
    sh = np.clip(1 - lum / 0.18, 0, 1)[..., None] ** 2
    a = a + sh * np.array([0.010, 0.006, 0.028], np.float32)
    hi = np.clip((lum - 0.6) / 0.4, 0, 1)[..., None]
    a = a * (1 + hi * np.array([0.02, 0.0, -0.03], np.float32))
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
    a[..., 0] = remap(a[..., 0], 0.0008)
    a[..., 2] = remap(a[..., 2], -0.0008)
    vig = 1.0 - 0.22 * np.clip(r2 / 1.3, 0, 1) ** 1.5
    a *= vig[..., None]
    rng = np.random.default_rng(1000 + ((frame - 1) % NF))
    g = rng.normal(0, 1, (h, w)).astype(np.float32)
    lum = a.mean(-1, keepdims=True)
    a += g[..., None] * 0.008 * (0.4 + 0.6 * np.sqrt(np.clip(lum, 0, 1)))
    a = np.clip(a, 0, 1)
    dither = rng.random((h, w, 1)).astype(np.float32)
    Image.fromarray(np.clip(a * 255 + dither - 0.5, 0, 255).round().astype(np.uint8)).save(out_path)


def ensure_textures():
    need = ['%s_%s.png' % (n, t) for n in ('albedo', 'lights', 'clouds') for t in ('reg', 'wide')]
    if all(os.path.exists(os.path.join(TEX, f)) for f in need):
        return
    # only reached on a machine without the committed textures (needs: pip install global-land-mask basemap-data
    # basemap-data-hires)
    sys.path.insert(0, HERE)
    import geo_textures
    geo_textures.build_all(TEX)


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
    a = ap.parse_args(argv)
    res = tuple(int(v) for v in a.res.lower().split('x'))
    os.makedirs(a.out, exist_ok=True)
    ensure_textures()
    t0 = time.time()
    build_scene(a.preview)
    setup_render(res, a.samples, a.preview)
    print('[mena-orbit-night] scene built in %.1fs' % (time.time() - t0), flush=True)
    frames = [int(v) for v in a.frames.split(',')] if a.frames else range(a.start, a.end + 1)
    scn = bpy.context.scene
    for f in frames:
        t1 = time.time()
        scn.frame_set(f)
        raw = os.path.join(a.out, '.raw_%04d.png' % f)
        scn.render.filepath = raw
        bpy.ops.render.render(write_still=True)
        finish(raw, os.path.join(a.out, 'frame_%04d.png' % f), f)
        os.remove(raw)
        print('[mena-orbit-night] frame %d %.1fs' % (f, time.time() - t1), flush=True)


if __name__ == '__main__':
    main()
