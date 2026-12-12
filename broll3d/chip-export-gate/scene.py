#!/usr/bin/env python3
"""chip-export-gate v3: customs inspection line for controlled AI chips (Blender Cycles).

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Builds everything from nothing: sealed anti-static cases with gold chip trays ride a roller
conveyor out of an X-ray tunnel, a shoe sorter splits them into lanes; two open lanes (cyan/azure)
run on into a container at the dock, the near lane's barrier stays down (amber) and its cases queue.
30 fps, 300 frames, seamless loop: every motion is a whole number of cycles of (frame-1)/300.
"""
import argparse
import math
import os
import sys

import bpy  # noqa: E402  (bpy must load before bmesh)
import bmesh
import numpy as np
from bpy_extras import anim_utils
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "tex")
FPS, NFRAMES = 30, 300
TAU = 2.0 * math.pi


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c) + (1.0,)


CYAN, AZURE, MAGENTA, AMBER, GOLD = (srgb(x) for x in ("#22D3EE", "#3B82F6", "#D946EF", "#F59E0B", "#D9B13B"))
WARM = (1.0, 0.80, 0.60, 1.0)

# ---------------------------------------------------------------------------------- layout
Z_TOP = 0.80                    # roller top height
LANES = {"closed": 0.0, "open_a": 1.5, "open_b": 3.0}
MAIN_Y = 1.5
TUN_X0, TUN_X1 = -4.4, -0.9     # x-ray tunnel housing extent
SORT_X0, SORT_X1 = -0.8, 0.7    # shoe sorter
LANE_X1 = 6.0
BARRIER_X = 2.6
WALL_X = 6.6
CASE_L, CASE_W, CASE_H = 0.60, 0.42, 0.26


# ---------------------------------------------------------------------------------- textures
def make_textures():
    """Chip tray maps (albedo / metallic / roughness / height) generated with numpy + PIL."""
    from PIL import Image
    os.makedirs(TEX, exist_ok=True)
    names = ["tray_col.png", "tray_met.png", "tray_rgh.png", "tray_hgt.png"]
    if all(os.path.exists(os.path.join(TEX, n)) for n in names):
        return
    rng = np.random.default_rng(7)
    W, H = 1600, 1000
    col = np.zeros((H, W, 3), np.float32)
    met = np.zeros((H, W), np.float32)
    rgh = np.full((H, W), 0.62, np.float32)
    hgt = np.full((H, W), 0.5, np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    # tray: black-navy anti-static plastic with faint mottling
    base = np.array([0.018, 0.021, 0.030])
    mott = (rng.random((H // 20 + 1, W // 20 + 1)) - 0.5)
    mott = np.kron(mott, np.ones((20, 20)))[:H, :W]
    col[:] = base
    col *= (1.0 + 0.25 * mott)[..., None]
    cols, rows = 3, 2
    pw, ph = W / cols, H / rows
    for r in range(rows):
        for c in range(cols):
            cx, cy = (c + 0.5) * pw, (r + 0.5) * ph
            # pocket (slightly recessed, darker)
            pk = (np.abs(xx - cx) < pw * 0.44) & (np.abs(yy - cy) < ph * 0.44)
            col[pk] *= 0.7
            hgt[pk] = 0.3
            # chip package: deep blue-black substrate
            s = min(pw, ph) * 0.38
            pkg = (np.abs(xx - cx) < s) & (np.abs(yy - cy) < s)
            col[pkg] = [0.012, 0.016, 0.035]
            rgh[pkg] = 0.42
            hgt[pkg] = 0.75
            # LGA gold pad field
            n = 26
            pad_area = s * 0.86
            gx = (xx - (cx - pad_area)) / (2 * pad_area) * n
            gy = (yy - (cy - pad_area)) / (2 * pad_area) * n
            inside = (gx >= 0) & (gx < n) & (gy >= 0) & (gy < n)
            fx, fy = gx - np.floor(gx), gy - np.floor(gy)
            pad = inside & (np.hypot(fx - 0.5, fy - 0.5) < 0.40)
            # leave a keep-out window in the middle (capacitor island)
            keep = (np.abs(xx - cx) < s * 0.22) & (np.abs(yy - cy) < s * 0.22)
            pad &= ~(keep & False)
            col[pad] = GOLD[:3]
            met[pad] = 1.0
            rgh[pad] = 0.2 + 0.06 * rng.random()
            hgt[pad] = 0.82
            # tiny capacitor island: steel-ish specks
            # gold-plated lid over the die area (the thing that glints)
            lid = (np.abs(xx - cx) < s * 0.58) & (np.abs(yy - cy) < s * 0.58)
            brush = 0.04 * np.sin(yy * 0.9 + rng.random() * 6.0)
            col[lid] = GOLD[:3]
            met[lid] = 1.0
            rgh[lid] = (0.16 + brush)[lid]
            hgt[lid] = 0.95
            edge_l = lid & ~((np.abs(xx - cx) < s * 0.55) & (np.abs(yy - cy) < s * 0.55))
            col[edge_l] = np.array(GOLD[:3]) * 0.55
            # gold frame ring
            ring = pkg & ~((np.abs(xx - cx) < s * 0.95) & (np.abs(yy - cy) < s * 0.95))
            col[ring] = GOLD[:3]
            met[ring] = 1.0
            rgh[ring] = 0.25
            # corner triangle mark (orientation), gold
            tri = pkg & ((xx - (cx - s)) + (yy - (cy - s)) < s * 0.16)
            col[tri] = GOLD[:3]
            met[tri] = 1.0
    # dust specks
    dust = rng.random((H, W)) > 0.9985
    col[dust] = [0.25, 0.25, 0.25]
    rgh[dust] = 0.9

    def save(a, name, mode):
        a = np.clip(a, 0, 1)
        if mode == "RGB":  # linear -> sRGB for storage
            a = np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(a, 1 / 2.4) - 0.055)
        img = Image.fromarray((a * 255 + 0.5).astype(np.uint8), mode)
        tmp = os.path.join(TEX, name + ".tmp%d.png" % os.getpid())
        img.save(tmp)
        os.replace(tmp, os.path.join(TEX, name))

    save(col, "tray_col.png", "RGB")
    save(met, "tray_met.png", "L")
    save(rgh, "tray_rgh.png", "L")
    save(hgt, "tray_hgt.png", "L")


# ---------------------------------------------------------------------------------- node helpers
class NB:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.n = self.nt.nodes
        self.l = self.nt.links
        for nd in list(self.n):
            self.n.remove(nd)
        self.out = self.n.new("ShaderNodeOutputMaterial")

    def node(self, t, **inputs):
        nd = self.n.new(t)
        for k, v in inputs.items():
            if k.startswith("_"):
                setattr(nd, k[1:], v)
            else:
                self.set(nd, k, v)
        return nd

    def set(self, nd, key, v):
        sock = nd.inputs[key]
        if isinstance(v, bpy.types.NodeSocket):
            self.l.new(v, sock)
        else:
            sock.default_value = v

    def link(self, a, b):
        self.l.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        m = self.node("ShaderNodeMath", _operation=op, _use_clamp=clamp)
        self.set(m, 0, a)
        if b is not None:
            self.set(m, 1, b)
        return m.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        m = self.node("ShaderNodeMix", _data_type="RGBA", _blend_type=blend)
        self.set(m, "Factor", fac)
        self.set(m, 6, a)
        self.set(m, 7, b)
        return m.outputs[2]

    def noise(self, scale, detail=4.0, rough=0.5, vec=None, dim="3D"):
        detail = min(detail, 2.0)  # speed budget: octaves dominate shading cost on the runners
        nz = self.node("ShaderNodeTexNoise", _noise_dimensions=dim, Scale=scale, Detail=detail, Roughness=rough)
        if vec is not None:
            self.set(nz, "Vector", vec)
        return nz

    def ramp(self, fac, stops):
        r = self.node("ShaderNodeValToRGB")
        self.set(r, "Fac", fac)
        el = r.color_ramp.elements
        el[0].position, el[0].color = stops[0][0], stops[0][1]
        el[1].position, el[1].color = stops[-1][0], stops[-1][1]
        for p, c in stops[1:-1]:
            e = el.new(p)
            e.color = c
        return r.outputs[0]

    def bsdf(self, **kw):
        b = self.node("ShaderNodeBsdfPrincipled", **kw)
        self.l.new(b.outputs[0], self.out.inputs[0])
        return b

    def bump(self, height, strength=0.2, dist=0.01, normal=None):
        b = self.node("ShaderNodeBump", Strength=strength, Distance=dist)
        self.set(b, "Height", height)
        if normal is not None:
            self.set(b, "Normal", normal)
        return b.outputs[0]

    def coord(self, kind="Object"):
        return self.node("ShaderNodeTexCoord").outputs[kind]


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, NB(m)


def g(v):
    return (v, v, v, 1.0)


# ---------------------------------------------------------------------------------- materials
def build_materials():
    M = {}

    # polished-worn concrete floor: mottling, stains, tyre scuffs, joints, damp low-rough patches
    m, b = new_mat("concrete")
    co = b.coord("Object")
    n1 = b.noise(0.35, 6, 0.6, co)
    n2 = b.noise(3.0, 8, 0.55, co)
    c1 = b.ramp(n1.outputs[0], [(0.3, g(0.135)), (0.5, g(0.17)), (0.72, g(0.12))])
    c2 = b.mix(b.math("MULTIPLY", n2.outputs[0], 0.35), c1, g(0.085), "MULTIPLY")
    stain = b.math("MAXIMUM", b.math("SUBTRACT", n1.outputs[0], 0.62), 0.0)
    c3 = b.mix(b.math("MULTIPLY", stain, 3.5, clamp=True), c2, g(0.05))
    # scuff streaks along the forklift aisle direction (x)
    sep = b.node("ShaderNodeSeparateXYZ", Vector=co)
    comb = b.node("ShaderNodeCombineXYZ", X=b.math("MULTIPLY", sep.outputs[0], 0.08), Y=b.math("MULTIPLY", sep.outputs[1], 3.0), Z=0.0)
    sc = b.noise(1.5, 3, 0.6, comb.outputs[0])
    scuff = b.math("MULTIPLY", b.math("SUBTRACT", sc.outputs[0], 0.58), 4.0, clamp=True)
    c4 = b.mix(b.math("MULTIPLY", scuff, 0.6), c3, g(0.04))
    # saw-cut joints every 6 m
    jx = b.math("PINGPONG", sep.outputs[0], 3.0)
    jy = b.math("PINGPONG", sep.outputs[1], 3.0)
    joint = b.math("MAXIMUM", b.math("LESS_THAN", jx, 0.006), b.math("LESS_THAN", jy, 0.006))
    c5 = b.mix(b.math("MULTIPLY", joint, 0.8), c4, g(0.02))
    rough = b.ramp(n1.outputs[0], [(0.36, g(0.16)), (0.5, g(0.42)), (0.68, g(0.7))])
    rough2 = b.math("ADD", rough, b.math("MULTIPLY", scuff, 0.15))
    bmp = b.bump(b.math("ADD", n2.outputs[0], b.math("MULTIPLY", joint, -1.0)), 0.08, 0.004)
    b.bsdf(**{"Base Color": c5, "Roughness": rough2, "Normal": bmp})
    M["concrete"] = m

    # painted floor marking (amber safety paint), worn
    def paint(name, color, hatch=False):
        m, b = new_mat(name)
        co = b.coord("Object")
        wear = b.noise(6.0, 6, 0.65, co)
        mask = b.math("GREATER_THAN", wear.outputs[0], 0.40)
        alpha = mask
        if hatch:
            sep = b.node("ShaderNodeSeparateXYZ", Vector=co)
            diag = b.math("ADD", sep.outputs[0], sep.outputs[1])
            stripe = b.math("LESS_THAN", b.math("PINGPONG", diag, 0.18), 0.09)
            col = b.mix(stripe, g(0.025), color)
        else:
            col = color
        bs = b.node("ShaderNodeBsdfPrincipled", **{"Base Color": col, "Roughness": 0.5})
        tr = b.node("ShaderNodeBsdfTransparent")
        mx = b.node("ShaderNodeMixShader")
        b.set(mx, 0, alpha)
        b.link(tr.outputs[0], mx.inputs[1])
        b.link(bs.outputs[0], mx.inputs[2])
        b.link(mx.outputs[0], b.out.inputs[0])
        return m
    M["paint"] = paint("paint", (0.62, 0.40, 0.035, 1))
    M["hatch"] = paint("hatch", (0.62, 0.38, 0.03, 1), hatch=True)

    # powder-coated steel (graphite blue-grey) with edge wear from pointiness
    def coated(name, color, rough=0.42):
        m, b = new_mat(name)
        co = b.coord("Object")
        geo = b.node("ShaderNodeNewGeometry")
        n = b.noise(14.0, 5, 0.6, co)
        edge = b.math("MULTIPLY", b.math("SUBTRACT", geo.outputs["Pointiness"], 0.56), 8.0, clamp=True)
        edge = b.math("MULTIPLY", b.math("MULTIPLY", edge, b.math("GREATER_THAN", n.outputs[0], 0.62)), 0.35)
        dirt = n
        c = b.mix(b.math("MULTIPLY", dirt.outputs[0], 0.5), color, (color[0] * 0.55, color[1] * 0.55, color[2] * 0.55, 1), "MIX")
        c = b.mix(edge, c, g(0.5))
        r = b.math("ADD", rough, b.math("MULTIPLY", n.outputs[0], 0.18))
        b.bsdf(**{"Base Color": c, "Roughness": r, "Metallic": b.math("MULTIPLY", edge, 1.0)})
        return m
    M["frame"] = coated("frame_steel", (0.055, 0.062, 0.075, 1))
    M["light_paint"] = coated("light_paint", (0.42, 0.43, 0.44, 1), 0.38)
    M["mid_paint"] = coated("mid_paint", (0.16, 0.17, 0.19, 1), 0.45)
    M["guard"] = coated("guard_amber", (0.58, 0.36, 0.03, 1), 0.4)

    # brushed stainless / aluminium
    def brushed(name, color, rough=0.28):
        m, b = new_mat(name)
        co = b.coord("Object")
        sep = b.node("ShaderNodeSeparateXYZ", Vector=co)
        comb = b.node("ShaderNodeCombineXYZ", X=b.math("MULTIPLY", sep.outputs[0], 2.0), Y=b.math("MULTIPLY", sep.outputs[1], 300.0),
                      Z=b.math("MULTIPLY", sep.outputs[2], 300.0))
        st = b.noise(1.0, 2, 0.5, comb.outputs[0])
        r = b.math("ADD", rough, b.math("MULTIPLY", st.outputs[0], 0.12))
        b.bsdf(**{"Base Color": color, "Metallic": 1.0, "Roughness": r, "Anisotropic": 0.3})
        return m
    M["steel"] = brushed("brushed_steel", (0.62, 0.62, 0.62, 1))
    M["alu"] = brushed("aluminium", (0.80, 0.81, 0.83, 1), 0.24)

    m, b = new_mat("rubber")
    co = b.coord("Object")
    n = b.noise(40.0, 3, 0.6, co)
    b.bsdf(**{"Base Color": (0.022, 0.022, 0.024, 1), "Roughness": b.math("ADD", 0.62, b.math("MULTIPLY", n.outputs[0], 0.2))})
    M["rubber"] = m
    m, b = new_mat("foam")
    n = b.noise(300.0, 2, 0.6, b.coord("Object"))
    b.bsdf(**{"Base Color": (0.012, 0.012, 0.013, 1), "Roughness": 0.95, "Normal": b.bump(n.outputs[0], 0.4, 0.001)})
    M["foam"] = m

    # case shell: anti-static dark grey polymer, fine pebble grain, slight gloss, scuffs and edge rub
    m, b = new_mat("case_shell")
    co = b.coord("Object")
    geo = b.node("ShaderNodeNewGeometry")
    peb = b.noise(650.0, 1, 0.5, co)  # pebble grain (noise: far cheaper than voronoi on the runners)
    sep = b.node("ShaderNodeSeparateXYZ", Vector=co)
    scv = b.node("ShaderNodeCombineXYZ", X=b.math("MULTIPLY", sep.outputs[0], 1.5), Y=b.math("MULTIPLY", sep.outputs[1], 1.5),
                 Z=b.math("MULTIPLY", sep.outputs[2], 60.0))
    scr = b.noise(9.0, 2, 0.5, scv.outputs[0])
    scuff = b.math("MULTIPLY", b.math("SUBTRACT", scr.outputs[0], 0.62), 8.0, clamp=True)
    big = b.noise(3.0, 2, 0.6, co)
    edge = b.math("MULTIPLY", b.math("SUBTRACT", geo.outputs["Pointiness"], 0.53), 9.0, clamp=True)
    c = b.mix(b.math("MULTIPLY", big.outputs[0], 0.5), (0.058, 0.060, 0.064, 1), (0.045, 0.047, 0.050, 1))
    c = b.mix(b.math("MULTIPLY", edge, 0.5), c, g(0.12))
    c = b.mix(b.math("MULTIPLY", scuff, 0.45), c, g(0.13))
    r = b.math("ADD", 0.30, b.math("ADD", b.math("MULTIPLY", edge, 0.25), b.math("MULTIPLY", scuff, 0.3)))
    r = b.math("ADD", r, b.math("MULTIPLY", big.outputs[0], 0.08))
    b.bsdf(**{"Base Color": c, "Roughness": r, "Specular IOR Level": 0.55,
              "Normal": b.bump(peb.outputs[0], 0.15, 0.0006)})
    M["shell"] = m

    # galvanised roller tubes: spangle roughness, grime and bearing grease toward the ends
    m, b = new_mat("galvanised")
    co = b.coord("Object")
    sep = b.node("ShaderNodeSeparateXYZ", Vector=co)
    spg = b.noise(30.0, 1, 0.5, co)  # zinc spangle variation
    endm = b.math("MULTIPLY", b.math("SUBTRACT", b.math("ABSOLUTE", sep.outputs[1]), 0.20), 9.0, clamp=True)
    gn = b.noise(18.0, 2, 0.6, co)
    grime = b.math("MULTIPLY", endm, b.math("ADD", 0.5, gn.outputs[0]), clamp=True)
    mid = b.math("MULTIPLY", b.math("SUBTRACT", gn.outputs[0], 0.55), 3.0, clamp=True)  # belt-polish streaks
    c = b.mix(b.math("MULTIPLY", spg.outputs[0], 0.6), (0.62, 0.63, 0.64, 1), (0.48, 0.49, 0.50, 1))
    c = b.mix(grime, c, (0.05, 0.045, 0.04, 1))
    r = b.math("ADD", 0.30, b.math("MULTIPLY", spg.outputs[0], 0.3))
    r = b.math("SUBTRACT", r, b.math("MULTIPLY", mid, 0.1))
    r = b.math("ADD", r, b.math("MULTIPLY", grime, 0.5))
    met = b.math("SUBTRACT", 1.0, b.math("MULTIPLY", grime, 0.85))
    b.bsdf(**{"Base Color": c, "Roughness": r, "Metallic": met})
    M["galv"] = m

    # case window glass: fresnel glossy over transparent (lets light reach the tray, no caustics needed)
    m, b = new_mat("glass")
    lw = b.node("ShaderNodeLayerWeight", Blend=0.03)
    gl = b.node("ShaderNodeBsdfGlossy", Roughness=0.035, Color=(1, 1, 1, 1))
    tr = b.node("ShaderNodeBsdfTransparent", Color=(0.93, 0.95, 0.97, 1))
    mx = b.node("ShaderNodeMixShader")
    smudge = b.noise(9.0, 4, 0.6, b.coord("Object"))
    fac = b.math("ADD", lw.outputs["Fresnel"], b.math("MULTIPLY", b.math("GREATER_THAN", smudge.outputs[0], 0.6), 0.05))
    b.set(mx, 0, fac)
    b.link(tr.outputs[0], mx.inputs[1])
    b.link(gl.outputs[0], mx.inputs[2])
    b.link(mx.outputs[0], b.out.inputs[0])
    M["glass"] = m

    # chip tray (generated image maps)
    m, b = new_mat("chip_tray")
    uv = b.coord("UV")

    def img(name, non_color):
        im = bpy.data.images.load(os.path.join(TEX, name), check_existing=True)
        if non_color:
            im.colorspace_settings.name = "Non-Color"
        t = b.node("ShaderNodeTexImage", _image=im, _interpolation="Cubic")
        b.set(t, "Vector", uv)
        return t.outputs[0]
    bs = b.bsdf(**{"Base Color": img("tray_col.png", False), "Metallic": img("tray_met.png", True),
                   "Roughness": img("tray_rgh.png", True)})
    b.set(bs, "Normal", b.bump(img("tray_hgt.png", True), 0.5, 0.0015))
    M["tray"] = m

    # cardboard + stretch wrap for background pallets
    m, b = new_mat("cardboard")
    co = b.coord("Object")
    n = b.noise(5.0, 5, 0.6, co)
    c = b.mix(b.math("MULTIPLY", n.outputs[0], 0.5), (0.30, 0.19, 0.10, 1), (0.20, 0.13, 0.07, 1))
    b.bsdf(**{"Base Color": c, "Roughness": 0.8, "Coat Weight": 0.6, "Coat Roughness": 0.15,
              "Normal": b.bump(b.noise(30, 3, 0.6, co).outputs[0], 0.08, 0.002)})
    M["cardboard"] = m
    m, b = new_mat("wood")
    co = b.coord("Object")
    sep = b.node("ShaderNodeSeparateXYZ", Vector=co)
    comb = b.node("ShaderNodeCombineXYZ", X=b.math("MULTIPLY", sep.outputs[0], 0.5), Y=b.math("MULTIPLY", sep.outputs[1], 30.0), Z=b.math("MULTIPLY", sep.outputs[2], 30.0))
    n = b.noise(2.0, 6, 0.6, comb.outputs[0])
    b.bsdf(**{"Base Color": b.mix(n.outputs[0], (0.25, 0.17, 0.09, 1), (0.14, 0.09, 0.05, 1)), "Roughness": 0.85})
    M["wood"] = m

    # wall: dark concrete tilt-up panels
    m, b = new_mat("wall")
    co = b.coord("Object")
    n = b.noise(0.8, 6, 0.6, co)
    n2 = b.noise(12, 4, 0.6, co)
    c = b.ramp(n.outputs[0], [(0.35, g(0.07)), (0.65, g(0.10))])
    c = b.mix(b.math("MULTIPLY", n2.outputs[0], 0.3), c, g(0.05))
    b.bsdf(**{"Base Color": c, "Roughness": 0.85})
    M["wall"] = m

    # corrugated steel (container, shutter), corrugation axis chosen by coordinate
    def corrugated(name, color, axis, period, rough=0.5, rust=True):
        m, b = new_mat(name)
        co = b.coord("Object")
        sep = b.node("ShaderNodeSeparateXYZ", Vector=co)
        wave = b.math("SINE", b.math("MULTIPLY", sep.outputs[axis], TAU / period))
        n = b.noise(1.5, 6, 0.65, co)
        streak_v = b.node("ShaderNodeCombineXYZ", X=b.math("MULTIPLY", sep.outputs[0], 6.0), Y=b.math("MULTIPLY", sep.outputs[1], 6.0),
                          Z=b.math("MULTIPLY", sep.outputs[2], 0.4))
        st = b.noise(2.0, 4, 0.6, streak_v.outputs[0])
        c = b.mix(b.math("MULTIPLY", n.outputs[0], 0.5), color, (color[0] * 0.6, color[1] * 0.6, color[2] * 0.6, 1))
        if rust:
            rmask = b.math("MULTIPLY", b.math("SUBTRACT", st.outputs[0], 0.6), 5.0, clamp=True)
            c = b.mix(rmask, c, (0.13, 0.06, 0.025, 1))
        b.bsdf(**{"Base Color": c, "Roughness": b.math("ADD", rough, b.math("MULTIPLY", n.outputs[0], 0.2)), "Metallic": 0.3,
                  "Normal": b.bump(wave, 0.6, 0.02)})
        return m
    M["container"] = corrugated("container", (0.045, 0.075, 0.11, 1), 0, 0.28)
    M["container_y"] = corrugated("container_y", (0.045, 0.075, 0.11, 1), 1, 0.28)
    M["shutter"] = corrugated("shutter", (0.30, 0.31, 0.32, 1), 2, 0.09, 0.4, rust=False)
    m, b = new_mat("plywood")
    b.bsdf(**{"Base Color": (0.16, 0.11, 0.07, 1), "Roughness": 0.7})
    M["plywood"] = m
    m, b = new_mat("asphalt")
    co = b.coord("Object")
    n = b.noise(20, 6, 0.7, co)
    b.bsdf(**{"Base Color": b.ramp(n.outputs[0], [(0.3, g(0.03)), (0.7, g(0.06))]), "Roughness": 0.5,
              "Normal": b.bump(n.outputs[0], 0.3, 0.005)})
    M["asphalt"] = m

    # barrier arm: light-grey / charcoal panels along its length
    m, b = new_mat("arm_panels")
    co = b.coord("Object")
    sep = b.node("ShaderNodeSeparateXYZ", Vector=co)
    stripe = b.math("LESS_THAN", b.math("PINGPONG", sep.outputs[1], 0.2), 0.1)
    n = b.noise(10, 4, 0.6, co)
    c = b.mix(stripe, (0.04, 0.04, 0.045, 1), (0.60, 0.60, 0.58, 1))
    c = b.mix(b.math("MULTIPLY", n.outputs[0], 0.3), c, g(0.2))
    b.bsdf(**{"Base Color": c, "Roughness": 0.35, "Coat Weight": 0.4, "Coat Roughness": 0.1})
    M["arm"] = m
    # the held lane's arm: amber / charcoal safety paint (reads amber even before its LEDs)
    m, b = new_mat("arm_amber")
    co = b.coord("Object")
    sep = b.node("ShaderNodeSeparateXYZ", Vector=co)
    stripe = b.math("LESS_THAN", b.math("PINGPONG", sep.outputs[1], 0.2), 0.1)
    n = b.noise(10, 4, 0.6, co)
    c = b.mix(stripe, (0.03, 0.03, 0.032, 1), (0.70, 0.36, 0.02, 1))
    c = b.mix(b.math("MULTIPLY", n.outputs[0], 0.2), c, g(0.15))
    b.bsdf(**{"Base Color": c, "Roughness": 0.35, "Coat Weight": 0.4, "Coat Roughness": 0.1})
    M["arm_amber"] = m

    # emissive practicals
    def emit(name, color, strength):
        m, b = new_mat(name)
        e = b.node("ShaderNodeEmission", Color=color, Strength=strength)
        b.link(e.outputs[0], b.out.inputs[0])
        return m
    M["led_cyan"] = emit("led_cyan", CYAN, 3.0)
    M["led_azure"] = emit("led_azure", AZURE, 4.0)
    M["led_amber"] = emit("led_amber", AMBER, 3.2)
    M["led_amber_soft"] = emit("led_amber_soft", AMBER, 3.0)
    M["led_magenta"] = emit("led_magenta", MAGENTA, 4.0)
    M["led_warm"] = emit("led_warm", WARM, 18.0)
    M["scan"] = emit("scan_sheet", AZURE, 4.0)
    M["led_white"] = emit("led_white", (0.85, 0.92, 1.0, 1), 6.0)
    M["lens_off"] = emit("lens_off", (0.02, 0.02, 0.025, 1), 0.3)
    M["screen"] = emit("screen_dim", (0.05, 0.25, 0.5, 1), 1.4)

    # signal lens: frosted emissive with slight spec
    def lens(name, color, strength):
        m, b = new_mat(name)
        e = b.node("ShaderNodeEmission", Color=color, Strength=strength)
        b.link(e.outputs[0], b.out.inputs[0])
        return m
    M["lens_amber"] = lens("lens_amber", AMBER, 3.5)
    M["lens_cyan"] = lens("lens_cyan", CYAN, 1.2)
    M["black"] = coated("black_plastic", (0.015, 0.015, 0.017, 1), 0.5)
    return M


# ---------------------------------------------------------------------------------- mesh helpers
COLL = None


def link(obj):
    COLL.objects.link(obj)
    return obj


def smooth_mesh(me, angle=35):
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(angle))


def box_mesh(name, sx, sy, sz, bevel=0.0, seg=2):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(me)
    bm.free()
    if bevel > 0:
        smooth_mesh(me)
    return me


def obj(name, me, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, me)
    o.location = loc
    o.rotation_euler = rot
    if mat is not None and me is not None:
        if isinstance(mat, (list, tuple)):
            for mm in mat:
                me.materials.append(mm)
        else:
            me.materials.append(mat)
    if parent is not None:
        o.parent = parent
    return link(o)


def box(name, size, loc, mat, bevel=0.004, seg=2, rot=(0, 0, 0), parent=None):
    return obj(name, box_mesh(name, *size, bevel=bevel, seg=seg), mat, loc, rot, parent)


def cyl_mesh(name, r, depth, verts=16, axis="Z"):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=verts, radius1=r, radius2=r, depth=depth)
    if axis == "X":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(math.pi / 2, 3, "Y"))
    elif axis == "Y":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=__import__("mathutils").Matrix.Rotation(math.pi / 2, 3, "X"))
    bm.to_mesh(me)
    bm.free()
    smooth_mesh(me, 40)
    return me


def cyl(name, r, depth, loc, mat, axis="Z", verts=16, rot=(0, 0, 0), parent=None):
    return obj(name, cyl_mesh(name, r, depth, verts, axis), mat, loc, rot, parent)


def plane_mesh(name, sx, sy):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-sx / 2, -sy / 2, 0), (sx / 2, -sy / 2, 0), (sx / 2, sy / 2, 0), (-sx / 2, sy / 2, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[i].uv = c
    return me


def array(o, count, offset, relative=False):
    md = o.modifiers.new("arr", "ARRAY")
    md.count = count
    md.use_relative_offset = relative
    md.use_constant_offset = not relative
    if relative:
        md.relative_offset_displace = offset
    else:
        md.constant_offset_displace = offset
    return md


def join(objs, name):
    """Join objects into one mesh (applying modifiers) and return the new mesh."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    mats = []
    for o in objs:
        ev = o.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(ev)
        me.transform(o.matrix_world)
        offs = []
        for m in me.materials:
            if m not in mats:
                mats.append(m)
            offs.append(mats.index(m))
        for p in me.polygons:
            p.material_index = offs[p.material_index] if offs else 0
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    for m in mats:
        out.materials.append(m)
    for o in objs:
        bpy.data.objects.remove(o)
    return out


# ---------------------------------------------------------------------------------- the case
def build_case_mesh(M):
    parts = []
    body = box("c_body", (CASE_L, CASE_W, CASE_H), (0, 0, CASE_H / 2), M["shell"], bevel=0.012, seg=3)
    cutter = box("c_cut", (0.40, 0.25, 0.06), (0, 0, CASE_H + 0.012), None, bevel=0.012, seg=3)
    md = body.modifiers.new("cut", "BOOLEAN")
    md.object = cutter
    md.operation = "DIFFERENCE"
    md.solver = "EXACT"
    bpy.context.view_layer.update()
    parts.append(body)
    # lid seam ridge
    parts.append(box("c_seam", (CASE_L + 0.010, CASE_W + 0.010, 0.016), (0, 0, CASE_H * 0.64 + 0.012), M["shell"], bevel=0.004, seg=2))
    parts.append(box("c_seam2", (CASE_L + 0.003, CASE_W + 0.003, 0.007), (0, 0, CASE_H * 0.64 - 0.001), M["foam"], bevel=0.001, seg=1))
    # moulded ribs on the long sides
    for sy in (-1, 1):
        for i in range(5):
            x = -0.22 + i * 0.11
            if abs(x) < 0.05:
                continue
            parts.append(box("c_rib", (0.022, 0.012, 0.11), (x, sy * (CASE_W / 2 + 0.002), 0.085), M["shell"], bevel=0.004, seg=2))
    # latches (two, front side facing -y) and hinge side
    for x in (-0.17, 0.17):
        parts.append(box("c_latch", (0.085, 0.024, 0.075), (x, -CASE_W / 2 - 0.010, CASE_H * 0.64), M["steel"], bevel=0.006, seg=2))
        parts.append(box("c_latchb", (0.06, 0.012, 0.03), (x, -CASE_W / 2 - 0.021, CASE_H * 0.64 + 0.015), M["black"], bevel=0.003, seg=1))
        parts.append(cyl("c_hinge", 0.010, 0.09, (x, CASE_W / 2 + 0.008, CASE_H * 0.64), M["black"], axis="X"))
    # fold-down handle (front)
    parts.append(cyl("c_handle", 0.011, 0.14, (0, -CASE_W / 2 - 0.022, CASE_H * 0.64 - 0.04), M["black"], axis="X"))
    for x in (-0.075, 0.075):
        parts.append(box("c_hb", (0.02, 0.025, 0.03), (x, -CASE_W / 2 - 0.010, CASE_H * 0.64 - 0.03), M["black"], bevel=0.003, seg=1))
    # pressure valve
    parts.append(cyl("c_valve", 0.016, 0.012, (0.245, 0.15, CASE_H + 0.004), M["steel"], verts=20))
    # feet
    for x in (-0.24, 0.24):
        for y in (-0.15, 0.15):
            parts.append(box("c_foot", (0.06, 0.04, 0.012), (x, y, -0.004), M["rubber"], bevel=0.004, seg=1))
    # window: tray and glass inside the recess
    tray = obj("c_tray", plane_mesh("c_tray", 0.385, 0.235), M["tray"], (0, 0, CASE_H - 0.016))
    parts.append(tray)
    parts.append(obj("c_glass", plane_mesh("c_glass", 0.395, 0.245), M["glass"], (0, 0, CASE_H - 0.006)))
    # rubber gasket frame around glass
    for (sx, sy, x, y) in ((0.40, 0.008, 0, 0.122), (0.40, 0.008, 0, -0.122), (0.008, 0.245, 0.197, 0), (0.008, 0.245, -0.197, 0)):
        parts.append(box("c_gask", (sx, sy, 0.006), (x, y, CASE_H - 0.007), M["rubber"], bevel=0.0, seg=1))
    bpy.context.view_layer.update()
    me = join(parts, "case_mesh")
    for i, m in enumerate(me.materials):
        if m is None:  # recess walls inherited from the boolean cutter
            me.materials[i] = M["shell"]
    bpy.data.objects.remove(cutter)
    return me


# ---------------------------------------------------------------------------------- conveyors
def roller_conveyor(name, x0, x1, y, M, led, width=0.72, legs=True, led_both=True):
    L = x1 - x0
    xc = (x0 + x1) / 2
    rail_h = 0.14
    for s in (-1, 1):
        box(f"{name}_rail{s}", (L, 0.045, rail_h), (xc, y + s * (width / 2 + 0.0225), Z_TOP - rail_h / 2 + 0.005), M["frame"], bevel=0.006)
        # lip
        box(f"{name}_lip{s}", (L, 0.012, 0.02), (xc, y + s * (width / 2 + 0.045), Z_TOP - 0.004), M["frame"], bevel=0.003)
        if led is not None and (led_both or s == -1):
            box(f"{name}_led{s}", (L, 0.006, 0.02), (xc, y + s * (width / 2 + 0.0485), Z_TOP - 0.065), M[led], bevel=0.0)
        # guide rail tube + brackets
        cyl(f"{name}_guide{s}", 0.014, L, (xc, y + s * (width / 2 + 0.015), Z_TOP + 0.085), M["alu"], axis="X", verts=12)
        br = box(f"{name}_gbr{s}", (0.02, 0.012, 0.09), (x0 + 0.3, y + s * (width / 2 + 0.03), Z_TOP + 0.04), M["steel"], bevel=0.002)
        array(br, max(1, int((L - 0.6) / 1.2) + 1), (1.2, 0, 0))
    # rollers: rubber sleeve + steel shaft
    n = int(L / 0.1)
    sleeve = cyl(f"{name}_sleeve", 0.030, width - 0.10, (x0 + 0.05, y, Z_TOP - 0.03), M["galv"], axis="Y", verts=16)
    array(sleeve, n, (0.1, 0, 0))
    shaft = cyl(f"{name}_shaft", 0.011, width + 0.01, (x0 + 0.05, y, Z_TOP - 0.03), M["steel"], axis="Y", verts=8)
    array(shaft, n, (0.1, 0, 0))
    endcap = cyl(f"{name}_cap", 0.031, 0.025, (x0 + 0.05, y - (width - 0.10) / 2 - 0.0125, Z_TOP - 0.03), M["steel"], axis="Y", verts=16)
    array(endcap, n, (0.1, 0, 0))
    if legs:
        nl = max(2, int(L / 1.6) + 1)
        step = (L - 0.3) / (nl - 1)
        for s in (-1, 1):
            lg = box(f"{name}_leg{s}", (0.05, 0.05, Z_TOP - 0.13), (x0 + 0.15, y + s * (width / 2 + 0.0), (Z_TOP - 0.13) / 2), M["frame"], bevel=0.004)
            array(lg, nl, (step, 0, 0))
            ft = box(f"{name}_foot{s}", (0.12, 0.12, 0.012), (x0 + 0.15, y + s * (width / 2), 0.006), M["steel"], bevel=0.002)
            array(ft, nl, (step, 0, 0))
            bolt = cyl(f"{name}_bolt{s}", 0.008, 0.02, (x0 + 0.15 + 0.04, y + s * (width / 2) + 0.04, 0.016), M["steel"], verts=6)
            array(bolt, nl, (step, 0, 0))
        cb = box(f"{name}_cross", (0.04, width, 0.04), (x0 + 0.15, y, 0.28), M["frame"], bevel=0.003)
        array(cb, nl, (step, 0, 0))
        # cable tray under the line with cables
        ty = y - width / 2 + 0.12
        box(f"{name}_tray_b", (L, 0.16, 0.004), (xc, ty, 0.36), M["steel"], bevel=0.0)
        for s in (-1, 1):
            box(f"{name}_tray_s{s}", (L, 0.004, 0.05), (xc, ty + s * 0.08, 0.385), M["steel"], bevel=0.0)
        for i, (dy, r, mat) in enumerate(((-0.04, 0.012, "black"), (0.0, 0.016, "black"), (0.042, 0.010, "mid_paint"))):
            cyl(f"{name}_cable{i}", r, L, (xc, ty + dy, 0.362 + r), M[mat], axis="X", verts=10)
    # drive box
    box(f"{name}_drive", (0.32, 0.16, 0.18), (x0 + 0.8, y + width / 2 + 0.13, Z_TOP - 0.2), M["mid_paint"], bevel=0.01)


def shoe_sorter(M):
    y0, y1 = -0.42, 3.42
    W = y1 - y0
    yc = (y0 + y1) / 2
    L = SORT_X1 - SORT_X0
    slat = box("sort_slat", (0.072, W - 0.1, 0.028), (SORT_X0 + 0.04, yc, Z_TOP - 0.014), M["alu"], bevel=0.004)
    array(slat, int(L / 0.08), (0.08, 0, 0))
    # pusher shoes riding the slats on a diagonal (static), dark polymer
    for i in range(int(L / 0.08)):
        x = SORT_X0 + 0.04 + i * 0.08
        t = i / (L / 0.08)
        for lane_y in (MAIN_Y + 1.5 * t, MAIN_Y - 1.5 * t):
            yy = lane_y - 0.38 if lane_y > MAIN_Y else lane_y + 0.38
            if y0 + 0.1 < yy < y1 - 0.1:
                box("sort_shoe", (0.06, 0.06, 0.03), (x, yy, Z_TOP + 0.012), M["black"], bevel=0.006)
    for s, yy in ((-1, y0), (1, y1)):
        box(f"sort_side{s}", (L, 0.06, 0.18), (SORT_X0 + L / 2, yy, Z_TOP - 0.09), M["frame"], bevel=0.008)
        box(f"sort_led{s}", (L, 0.006, 0.012), (SORT_X0 + L / 2, yy + s * 0.033, Z_TOP - 0.06), M["led_cyan"], bevel=0.0)
    for x in (SORT_X0 + 0.15, SORT_X1 - 0.15):
        for yy in (y0, yc, y1):
            box("sort_leg", (0.07, 0.07, Z_TOP - 0.18), (x, yy, (Z_TOP - 0.18) / 2), M["frame"], bevel=0.005)
    box("sort_skirt", (L - 0.3, W - 0.2, 0.22), (SORT_X0 + L / 2, yc, Z_TOP - 0.29), M["mid_paint"], bevel=0.01)


# ---------------------------------------------------------------------------------- x-ray tunnel
def xray_tunnel(M):
    L = TUN_X1 - TUN_X0
    xc = (TUN_X0 + TUN_X1) / 2
    y = MAIN_Y
    Wd, Hh = 1.5, 1.95
    ap_w, ap_h = 0.86, 0.62
    # housing as 4 slabs around the aperture + end panels
    zb = Z_TOP - 0.06
    box("xr_top", (L, Wd, Hh - (zb + ap_h)), (xc, y, zb + ap_h + (Hh - zb - ap_h) / 2), M["light_paint"], bevel=0.03, seg=3)
    box("xr_bot", (L, Wd, zb), (xc, y, zb / 2), M["light_paint"], bevel=0.02, seg=3)
    sw = (Wd - ap_w) / 2
    for s in (-1, 1):
        box(f"xr_side{s}", (L, sw, ap_h + 0.02), (xc, y + s * (ap_w / 2 + sw / 2), zb + ap_h / 2), M["light_paint"], bevel=0.02, seg=3)
    # dark inner liner so the aperture reads deep
    box("xr_liner", (L - 0.05, ap_w + 0.01, 0.01), (xc, y, zb + ap_h - 0.005), M["black"], bevel=0.0)
    # panel seams, vents, kick plate, status LED band
    for x in (TUN_X0 + L * 0.33, TUN_X0 + L * 0.66):
        box("xr_seam", (0.006, Wd + 0.004, Hh - 0.04), (x, y, Hh / 2), M["black"], bevel=0.0)
    vent = box("xr_vent", (0.32, 0.006, 0.012), (TUN_X0 + 0.5, y - Wd / 2 - 0.001, 1.45), M["black"], bevel=0.0)
    array(vent, 7, (0, 0, -0.03))
    box("xr_kick", (L, Wd + 0.01, 0.10), (xc, y, 0.05), M["mid_paint"], bevel=0.01)
    box("xr_ledband", (L * 0.8, 0.006, 0.014), (xc, y - Wd / 2 - 0.002, Hh - 0.18), M["led_azure"], bevel=0.0)
    # roof unit (generator housing) and cable conduit
    box("xr_roof", (L * 0.5, Wd * 0.6, 0.22), (xc - 0.2, y + 0.1, Hh + 0.11), M["mid_paint"], bevel=0.02)
    cyl("xr_conduit", 0.035, 2.2, (xc + 0.6, y + 0.45, Hh + 1.1), M["steel"], verts=12)
    # lead curtains at both apertures
    for xe in (TUN_X0 - 0.01, TUN_X1 + 0.01):
        strip = box("xr_curtain", (0.008, ap_w / 9 - 0.006, ap_h - 0.03), (xe, y - ap_w / 2 + ap_w / 18, zb + ap_h / 2 + 0.01), M["rubber"], bevel=0.0)
        array(strip, 9, (0, ap_w / 9, 0))
        box("xr_frame", (0.04, ap_w + 0.08, 0.04), (xe, y, zb + ap_h + 0.02), M["steel"], bevel=0.004)
    # operator console beside the exit (screen faces away from camera; glow only)
    box("xr_console", (0.5, 0.45, 1.05), (TUN_X1 - 0.3, y + Wd / 2 + 0.4, 0.525), M["mid_paint"], bevel=0.015)
    box("xr_screen", (0.42, 0.02, 0.28), (TUN_X1 - 0.3, y + Wd / 2 + 0.62, 1.25), M["screen"], rot=(0.25, 0, 0), bevel=0.0)
    # scanning sheet of light inside the tunnel (animated)
    sheet = obj("xr_scan", plane_mesh("xr_scan", ap_h * 0.95, ap_w * 0.98), M["scan"], (xc, y, zb + ap_h / 2), rot=(0, math.pi / 2, 0))
    sheet.visible_shadow = False
    return sheet


# ---------------------------------------------------------------------------------- barriers & signals
def stack_light(name, x, y, z0, lit, M):
    """Industrial stack light: thin pole, three slim tiers, only the top tier lit."""
    cyl(f"{name}_pole", 0.011, 0.30, (x, y, z0 + 0.15), M["steel"], verts=12)
    cyl(f"{name}_foot", 0.035, 0.02, (x, y, z0 + 0.01), M["black"], verts=20)
    for i in range(3):
        z = z0 + 0.32 + i * 0.058
        mat = M[lit] if i == 2 else M["lens_off"]
        cyl(f"{name}_tier{i}", 0.032, 0.052, (x, y, z), mat, verts=24)
        cyl(f"{name}_ring{i}", 0.034, 0.006, (x, y, z + 0.029), M["black"], verts=24)
    cyl(f"{name}_cap", 0.03, 0.02, (x, y, z0 + 0.32 + 3 * 0.058 - 0.01), M["black"], verts=24)
    return (x, y, z0 + 0.32 + 2 * 0.058)


def barrier(name, lane_y, closed, M):
    cab_y = lane_y + 0.55
    cab_h = 0.92
    box(f"{name}_cab", (0.22, 0.24, cab_h), (BARRIER_X, cab_y, cab_h / 2), M["light_paint"], bevel=0.006, seg=2)
    box(f"{name}_door", (0.004, 0.18, 0.62), (BARRIER_X - 0.111, cab_y, 0.42), M["black"], bevel=0.0)
    box(f"{name}_lock", (0.01, 0.02, 0.03), (BARRIER_X - 0.115, cab_y + 0.07, 0.55), M["steel"], bevel=0.002)
    vent = box(f"{name}_vent", (0.004, 0.14, 0.006), (BARRIER_X - 0.112, cab_y, 0.82), M["black"], bevel=0.0)
    array(vent, 4, (0, 0, -0.018))
    box(f"{name}_plinth", (0.30, 0.30, 0.02), (BARRIER_X, cab_y, 0.01), M["steel"], bevel=0.003)
    for dx in (-0.11, 0.11):
        for dy in (-0.11, 0.11):
            cyl(f"{name}_anchor", 0.008, 0.02, (BARRIER_X + dx, cab_y + dy, 0.025), M["steel"], verts=6)
    top = stack_light(f"{name}_sl", BARRIER_X + 0.04, cab_y + 0.04, cab_h, "lens_amber" if closed else "lens_cyan", M)
    if closed:
        # the beacon really lights the held cases
        lt = bpy.data.lights.new(f"{name}_beacon", "POINT")
        lt.color = AMBER[:3]
        lt.energy = 380
        lt.shadow_soft_size = 0.03
        lo = bpy.data.objects.new(f"{name}_beaconLo", lt)
        lo.location = top
        link(lo)
    # thin round boom on a pivot
    hub = bpy.data.objects.new(f"{name}_hub", None)
    hub.location = (BARRIER_X - 0.13, cab_y - 0.05, 0.86)
    hub.rotation_euler = (0 if closed else math.radians(-86), 0, 0)
    link(hub)
    cyl(f"{name}_hubc", 0.045, 0.05, (0.0, 0.0, 0.0), M["steel"], axis="X", verts=24, parent=hub)
    box(f"{name}_clamp", (0.05, 0.12, 0.07), (0, -0.07, 0), M["mid_paint"], bevel=0.006, parent=hub)
    arm_len = 1.25
    cyl(f"{name}_arm", 0.034, arm_len, (0, -0.1 - arm_len / 2, 0), M["arm_amber" if closed else "arm"], axis="Y", verts=20, parent=hub)
    box(f"{name}_armled", (0.012, arm_len - 0.12, 0.008), (0, -0.1 - arm_len / 2, 0.034), M["led_amber" if closed else "led_cyan"], bevel=0.0, parent=hub)
    cyl(f"{name}_tip", 0.03, 0.05, (0, -0.1 - arm_len, 0), M["rubber"], axis="Y", verts=20, parent=hub)
    if closed:
        # fork rest that the lowered boom sits in, on the near side
        cyl(f"{name}_rest", 0.022, 0.82, (BARRIER_X - 0.13, lane_y - 0.62, 0.41), M["light_paint"], verts=16)
        box(f"{name}_fork", (0.06, 0.02, 0.06), (BARRIER_X - 0.13, lane_y - 0.62 - 0.03, 0.84), M["rubber"], bevel=0.004)
        box(f"{name}_fork2", (0.06, 0.02, 0.06), (BARRIER_X - 0.13, lane_y - 0.62 + 0.03, 0.84), M["rubber"], bevel=0.004)


def gantry(M):
    """Slim steel bridge beyond the barriers carrying a cable tray and one linear LED high-bay per lane."""
    gx = BARRIER_X + 1.3
    y0, y1 = -0.8, 3.9
    box("gan_post", (0.12, 0.12, 3.1), (gx, y1, 1.55), M["frame"], bevel=0.004)
    box("gan_base", (0.3, 0.3, 0.02), (gx, y1, 0.01), M["steel"], bevel=0.003)
    box("gan_guard", (0.26, 0.26, 0.8), (gx, y1, 0.4), M["guard"], bevel=0.01)
    box("gan_beam", (0.1, y1 - y0, 0.14), (gx, (y0 + y1) / 2, 3.1), M["frame"], bevel=0.004)
    cyl("gan_hanger", 0.008, 4.4, (gx, y0 + 0.05, 5.3), M["steel"], verts=6)
    # cable ladder tray on the bridge
    for s_ in (-1, 1):
        box("gan_tray", (0.004, y1 - y0, 0.05), (gx + s_ * 0.12, (y0 + y1) / 2, 3.2), M["steel"], bevel=0.0)
    rung = box("gan_rung", (0.24, 0.02, 0.01), (gx, y0 + 0.1, 3.18), M["steel"], bevel=0.0)
    array(rung, int((y1 - y0) / 0.25), (0, 0.25, 0))
    for i, dy in enumerate((-0.07, 0.0, 0.06)):
        cyl("gan_cable", 0.014, y1 - y0, (gx + dy, (y0 + y1) / 2, 3.2), M["black"], axis="Y", verts=10)
    for name, y in LANES.items():
        # linear LED high-bay hung on chains below the bridge
        fx = gx - 0.9
        box(f"hb_{name}_body", (1.2, 0.16, 0.05), (fx, y, 2.95), M["mid_paint"], bevel=0.008)
        box(f"hb_{name}_diff", (1.14, 0.12, 0.006), (fx, y, 2.922), M["led_white"], bevel=0.0)
        for dx in (-0.5, 0.5):
            cyl(f"hb_{name}_chain", 0.004, 0.12, (fx + dx, y, 3.03), M["steel"], verts=6)


# ---------------------------------------------------------------------------------- building
def building(M):
    # floor
    fl = obj("floor", plane_mesh("floor", 60, 40), M["concrete"], (0, 0, 0))
    # markings: walkway edge line, closed-lane hatched zone and stop line, open-lane edges
    obj("mk_walk", plane_mesh("mk_walk", 18, 0.10), M["paint"], (WALL_X - 9.05, -1.25, 0.002))
    obj("mk_walk2", plane_mesh("mk_walk2", 18, 0.10), M["paint"], (WALL_X - 9.05, 4.25, 0.002))
    obj("mk_hatch", plane_mesh("mk_hatch", 2.0, 0.55), M["hatch"], (BARRIER_X - 0.3, -0.75, 0.002))
    obj("mk_stop", plane_mesh("mk_stop", 0.12, 1.9), M["paint"], (BARRIER_X + 0.15, 0.0, 0.002))
    for x in (4.6,):
        obj("mk_cross", plane_mesh("mk_cross", 0.10, 5.0), M["paint"], (x, 1.5, 0.002))
    # back (dock) wall at x = WALL_X with two openings: A (container) and B (closed shutter)
    H = 7.5
    doorA = (0.75, 3.75, 3.1)  # y0, y1, height
    doorB = (-2.1, 0.4, 3.1)
    segs = [(-14, doorB[0]), (doorB[1], doorA[0]), (doorA[1], 14)]
    for i, (y0, y1) in enumerate(segs):
        box(f"wall_seg{i}", (0.3, y1 - y0, H), (WALL_X + 0.15, (y0 + y1) / 2, H / 2), M["wall"], bevel=0.0)
    for (y0, y1, h), nm in ((doorA, "A"), (doorB, "B")):
        box(f"wall_lintel{nm}", (0.3, y1 - y0, H - h), (WALL_X + 0.15, (y0 + y1) / 2, h + (H - h) / 2), M["wall"], bevel=0.0)
        # dock seal pads + bumpers + steel edge guards
        for yy in (y0 + 0.08, y1 - 0.08):
            box(f"seal{nm}", (0.25, 0.16, h), (WALL_X - 0.1, yy, h / 2), M["rubber"], bevel=0.02)
            box(f"bump{nm}", (0.12, 0.25, 0.4), (WALL_X - 0.06, yy, 0.35), M["rubber"], bevel=0.02)
        box(f"sealtop{nm}", (0.25, y1 - y0, 0.25), (WALL_X - 0.1, (y0 + y1) / 2, h - 0.12), M["rubber"], bevel=0.02)
    # wall panel joints
    for y in np.arange(-13, 14, 3.0):
        if not (doorB[0] < y < doorB[1] or doorA[0] < y < doorA[1]):
            box("wall_joint", (0.01, 0.02, H), (WALL_X - 0.003, y, H / 2), M["black"], bevel=0.0)
    # services on the dock wall: sprinkler main with drops, a conduit run, a cable ladder, wall-pack lights
    cyl("spr_main", 0.05, 22.0, (WALL_X - 0.25, 0.0, 3.55), M["mid_paint"], axis="Y", verts=16)
    for yy in np.arange(-9.0, 10.0, 2.4):
        cyl("spr_drop", 0.016, 0.25, (WALL_X - 0.25, yy, 3.42), M["mid_paint"], verts=8)
        cyl("spr_head", 0.022, 0.02, (WALL_X - 0.25, yy, 3.29), M["steel"], verts=10)
        box("spr_clamp", (0.02, 0.03, 0.12), (WALL_X - 0.2, yy + 0.6, 3.62), M["steel"], bevel=0.0)
    for zc, r in ((3.3, 0.022), (3.38, 0.016)):
        cyl("dock_conduit", r, 22.0, (WALL_X - 0.06, 0.0, zc), M["steel"], axis="Y", verts=10)
    for s_ in (-1, 1):
        box("dock_tray", (0.004, 22.0, 0.06), (WALL_X - 0.45 + s_ * 0.15, 0.0, 3.85), M["steel"], bevel=0.0)
    rung = box("dock_rung", (0.3, 0.02, 0.01), (WALL_X - 0.45, -10.8, 3.83), M["steel"], bevel=0.0)
    array(rung, 72, (0, 0.3, 0))
    for i, dy in enumerate((-0.09, -0.02, 0.05, 0.1)):
        cyl("dock_cable", 0.016 if i % 2 else 0.012, 22.0, (WALL_X - 0.45 + dy, 0.0, 3.85), M["black"], axis="Y", verts=10)
    for nm, (y0, y1, h), e in (("A", doorA, 160), ("B", doorB, 60)):
        yc = (y0 + y1) / 2
        box(f"wp_{nm}", (0.14, 0.3, 0.18), (WALL_X - 0.07, yc, h + 0.55), M["mid_paint"], bevel=0.01)
        box(f"wp_{nm}_lens", (0.1, 0.26, 0.006), (WALL_X - 0.08, yc, h + 0.458), M["led_white"], bevel=0.0)
        wl = bpy.data.lights.new(f"wp_{nm}L", "SPOT")
        wl.color = (0.8, 0.88, 1.0)
        wl.energy = e
        wl.spot_size = math.radians(100)
        wl.spot_blend = 0.6
        wl.shadow_soft_size = 0.08
        wo = bpy.data.objects.new(f"wp_{nm}O", wl)
        wo.location = (WALL_X - 0.15, yc, h + 0.44)
        wo.rotation_euler = (0, math.radians(25), 0)
        link(wo)
    # roller shutter, closed, on door B
    box("shutter", (0.06, doorB[1] - doorB[0] - 0.3, doorB[2] - 0.15), (WALL_X - 0.02, (doorB[0] + doorB[1]) / 2, (doorB[2] - 0.15) / 2), M["shutter"], bevel=0.0)
    box("shutter_box", (0.4, doorB[1] - doorB[0], 0.45), (WALL_X - 0.2, (doorB[0] + doorB[1]) / 2, doorB[2] + 0.1), M["mid_paint"], bevel=0.02)
    # dock leveller plate A
    box("leveller", (1.2, doorA[1] - doorA[0] - 0.35, 0.03), (WALL_X - 0.3, (doorA[0] + doorA[1]) / 2, 0.015), M["steel"], bevel=0.003)
    # side wall (far, +y) with columns and a magenta wall-wash accent high up
    box("side_wall", (40, 0.3, H), (0, 8.2, H / 2), M["wall"], bevel=0.0)
    # insulated-panel seams, a dado band, conduits and electrical boxes so the wall is not a flat slab
    for x in np.arange(-14.0, WALL_X, 1.2):
        box("sw_seam", (0.012, 0.02, H), (x, 8.045, H / 2), M["black"], bevel=0.0)
    box("sw_dado", (WALL_X + 14, 0.03, 0.12), ((WALL_X - 14) / 2, 8.03, 1.25), M["mid_paint"], bevel=0.004)
    for zc, r in ((3.6, 0.03), (3.75, 0.022), (3.86, 0.022)):
        cyl("sw_conduit", r, WALL_X + 14, ((WALL_X - 14) / 2, 8.0, zc), M["steel"], axis="X", verts=12)
    for i, x in enumerate((-5.6, -3.4, -0.6, 2.2)):
        box("sw_panel", (0.6, 0.22, 0.8 + 0.2 * (i % 2)), (x, 7.93, 1.95), M["light_paint"], bevel=0.015)
        box("sw_panel_led", (0.03, 0.01, 0.03), (x + 0.2, 7.815, 2.25), M["led_cyan"] if i % 2 else M["led_amber"], bevel=0.0)
        cyl("sw_drop", 0.018, 3.6 - 2.35, (x, 7.96, 2.35 + (3.6 - 2.35) / 2), M["steel"], verts=10)
    box("side_led", (10, 0.04, 0.05), (WALL_X - 5.5, 8.03, 5.2), M["led_magenta"], bevel=0.0)
    for x in (-6.0, -1.0, 4.0):
        for y in (7.7,):
            box("col_web", (0.012, 0.3, H), (x, y, H / 2), M["frame"], bevel=0.0)
            for dy in (-0.15, 0.15):
                box("col_fl", (0.3, 0.014, H), (x, y + dy, H / 2), M["frame"], bevel=0.0)
            box("col_guard", (0.5, 0.45, 1.0), (x, y - 0.05, 0.5), M["guard"], bevel=0.03)
    # ceiling, trusses and high-bay lamps
    box("ceiling", (WALL_X + 25, 30, 0.2), ((WALL_X - 25) / 2, 0, H + 0.1), M["wall"], bevel=0.0)
    for x in np.arange(-10, WALL_X, 4.0):
        box("truss", (0.25, 24, 0.5), (x, 0, H - 0.4), M["frame"], bevel=0.0)
    lamp_pos = [(x, y) for x in (-1.0, 3.0, 6.2) for y in (-0.8, 3.2)]
    for i, (x, y) in enumerate(lamp_pos):
        cyl(f"hb_body{i}", 0.28, 0.2, (x, y, 6.3), M["mid_paint"], verts=24)
        cyl(f"hb_disk{i}", 0.25, 0.01, (x, y, 6.195), M["led_warm"], verts=24)
        cyl(f"hb_rod{i}", 0.01, 0.9, (x, y, 6.85), M["steel"], verts=6)
        sp = bpy.data.lights.new(f"hb{i}", "SPOT")
        sp.color = (0.86, 0.92, 1.0)
        sp.energy = 40
        sp.spot_size = math.radians(95)
        sp.spot_blend = 0.8
        sp.shadow_soft_size = 0.25
        lo = bpy.data.objects.new(f"hbL{i}", sp)
        lo.location = (x, y, 6.18)
        link(lo)
    # overhead cable ladder tray along the line
    for y in (0.75, 2.25):
        for s in (-1, 1):
            box("ct_rail", (WALL_X + 12, 0.02, 0.08), ((WALL_X - 12) / 2, y + s * 0.2, 3.4), M["steel"], bevel=0.0)
        rung = box("ct_rung", (0.03, 0.4, 0.015), (-12, y, 3.37), M["steel"], bevel=0.0)
        array(rung, int((WALL_X + 12) / 0.3), (0.3, 0, 0))
        for i, dy in enumerate((-0.12, -0.04, 0.05, 0.13)):
            cyl("ct_cable", 0.018 if i % 2 else 0.013, WALL_X + 12, ((WALL_X - 12) / 2, y + dy, 3.395), M["black"], axis="X", verts=10)
        rod = cyl("ct_rod", 0.006, 4.0, (-11, y - 0.22, 5.4), M["steel"], verts=6)
        array(rod, 7, (2.8, 0, 0))
        rod2 = cyl("ct_rod2", 0.006, 4.0, (-11, y + 0.22, 5.4), M["steel"], verts=6)
        array(rod2, 7, (2.8, 0, 0))
    # background pallets of wrapped cartons along the side wall
    for i, x in enumerate((-4.5, -2.9, 3.6, 5.2)):
        y = 6.6
        box("pal", (1.2, 1.0, 0.14), (x, y, 0.07), M["wood"], bevel=0.005)
        layers = 3 + (i % 2)
        for lz in range(layers):
            for cx_ in (-0.29, 0.29):
                for cy_ in (-0.24, 0.24):
                    jx = 0.012 * math.sin(i * 7 + lz * 3 + cx_ * 11)
                    jy = 0.012 * math.cos(i * 5 + lz * 2 + cy_ * 13)
                    box("carton", (0.56, 0.46, 0.33), (x + cx_ + jx, y + cy_ + jy, 0.14 + 0.165 + lz * 0.335),
                        M["cardboard"], bevel=0.012, seg=2)
            # strapping bands
        for cx_ in (-0.3, 0.3):
            box("strap", (0.025, 0.985, 0.006), (x + cx_, y, 0.14 + layers * 0.335 + 0.002), M["black"], bevel=0.0)
    # bollards on the near walkway
    for x in (5.4,):
        cyl("bollard", 0.07, 1.0, (x, -1.6, 0.5), M["guard"], verts=20)
        cyl("bollard_cap", 0.072, 0.06, (x, -1.6, 1.02), M["black"], verts=20)


def dock_outside(M):
    """Container backed onto door A, doors swung open; the yard beyond lit magenta and azure."""
    yc = 2.25
    x0 = WALL_X + 0.35
    L, W, H = 6.06, 2.44, 2.59
    zf = 0.0
    xc = x0 + L / 2
    box("cont_floor", (L, W, 0.04), (xc, yc, zf - 0.02), M["plywood"], bevel=0.0)
    box("cont_under", (L, W, 0.25), (xc, yc, zf - 0.165), M["frame"], bevel=0.0)
    for s in (-1, 1):
        box(f"cont_wall{s}", (L, 0.05, H), (xc, yc + s * (W / 2 - 0.025), zf + H / 2), M["container"], bevel=0.0)
    box("cont_roof", (L, W, 0.05), (xc, yc, zf + H + 0.025), M["container"], bevel=0.0)
    box("cont_front", (0.05, W, H), (x0 + L - 0.025, yc, zf + H / 2), M["container_y"], bevel=0.0)
    # corner posts and door frame
    for s in (-1, 1):
        box("cont_post", (0.16, 0.16, H + 0.1), (x0 + 0.08, yc + s * (W / 2 - 0.08), zf + H / 2), M["container"], bevel=0.01)
    box("cont_header", (0.16, W, 0.18), (x0 + 0.08, yc, zf + H - 0.05), M["container"], bevel=0.01)
    # open doors swung against the outside walls (seen edge-on through the opening)
    for s in (-1, 1):
        d = box(f"cont_door{s}", (W / 2, 0.06, H - 0.1), (x0 - 0.05, yc + s * (W / 2 + 0.6), zf + H / 2), M["container_y"], bevel=0.005,
                rot=(0, 0, math.radians(90)))
        d.location.x = x0 + 0.62
        d.location.y = yc + s * (W / 2 + 0.06)
    # telescopic boom conveyor into the container (cases ride on into the dark)
    # interior lights: a dim azure LED batten near the door
    box("cont_led", (2.0, 0.03, 0.02), (x0 + 1.4, yc + W / 2 - 0.08, H - 0.1), M["led_azure"], bevel=0.0)
    # a few cases already stacked inside
    # yard outside: asphalt, magenta-lit fence/yard, azure pole light
    obj("yard", plane_mesh("yard", 30, 30), M["asphalt"], (WALL_X + 15, 2, -0.01))
    mag = bpy.data.lights.new("yard_magenta", "AREA")
    mag.color = MAGENTA[:3]
    mag.energy = 2500
    mag.shape = "RECTANGLE"
    mag.size, mag.size_y = 6.0, 2.0
    mo = bpy.data.objects.new("yard_magentaO", mag)
    mo.location = (WALL_X + 9.0, 7.0, 4.0)
    mo.rotation_euler = (Vector((WALL_X + 4.0, 2.25, 0.5)) - Vector(mo.location)).to_track_quat("-Z", "Y").to_euler()
    link(mo)
    box("yard_wall", (0.3, 30, 4.0), (WALL_X + 14.0, 2, 2.0), M["wall"], bevel=0.0)
    box("yard_wall_led", (0.04, 10, 0.06), (WALL_X + 13.83, 6.0, 3.2), M["led_magenta"], bevel=0.0)


# ---------------------------------------------------------------------------------- animation
def keyframe_object(o, frames, locs, scales=None, rots=None):
    """Write one linear keyframe per frame for location (+scale, +z-rotation) via fcurves."""
    o.keyframe_insert("location", frame=frames[0])
    if scales is not None:
        o.keyframe_insert("scale", frame=frames[0])
    if rots is not None:
        o.keyframe_insert("rotation_euler", frame=frames[0])
    act = o.animation_data.action
    cb = anim_utils.action_get_channelbag_for_slot(act, o.animation_data.action_slot)

    def fill(path, idx, values):
        fc = cb.fcurves.find(path, index=idx)
        kp = fc.keyframe_points
        kp.clear()
        kp.add(len(frames))
        co = np.empty(2 * len(frames), np.float32)
        co[0::2] = frames
        co[1::2] = values
        kp.foreach_set("co", co)
        kp.foreach_set("interpolation", [1] * len(frames))  # LINEAR
        fc.update()
    locs = np.asarray(locs)
    for i in range(3):
        fill("location", i, locs[:, i])
    if scales is not None:
        for i in range(3):
            fill("scale", i, scales)
    if rots is not None:
        rots = np.asarray(rots)
        for i in range(3):
            fill("rotation_euler", i, rots[:, i])


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def case_path(s, lane):
    """Position along the line for path coordinate s (metres of travel, s == x on the main line)."""
    x = s
    ty = LANES[lane]
    t = smoothstep(SORT_X0 + 0.15, SORT_X1 - 0.1, x)
    y = MAIN_Y + (ty - MAIN_Y) * t
    dt = 6 * t * (1 - t) / ((SORT_X1 - 0.1) - (SORT_X0 + 0.15)) * (ty - MAIN_Y)
    yaw = np.arctan(dt) * 0.35
    return x, y, yaw


def animate(M, case_me, scan_sheet):
    frames = np.arange(-1, NFRAMES + 4, dtype=np.float64)  # covers motion-blur subframes and the wrap
    u = (frames - 1) / NFRAMES  # loop phase; frame 301 == frame 1
    # open-lane flow: N cases on a closed loop of length LOOP, advancing J spacings per 10 s
    S0, S1 = -12.5, WALL_X + 5.0
    LOOP = S1 - S0
    N, J = 18, 4
    for k in range(N):
        lane = "open_a" if k % 2 == 0 else "open_b"
        ph = (k / N + J * u / N) % 1.0
        s = S0 + ph * LOOP
        x, y, yaw = case_path(s, lane)
        z = np.full_like(x, Z_TOP + 0.006)
        visible = (s > S0 + 0.6) & (s < S1 - 0.6)
        sc = np.where(visible, 1.0, 0.0)
        jitter = 0.012 if k % 2 else -0.008  # never laid perfectly square (per lane, so the loop seam matches)
        o = obj(f"case_{k:02d}", case_me, None, (0, 0, 0))
        rots = np.stack([np.zeros_like(x), np.zeros_like(x), yaw + jitter], 1)
        keyframe_object(o, frames, np.stack([x, y, z], 1), sc, rots)
    # closed-lane queue, nose to the barrier arm, static
    for i in range(4):
        x = BARRIER_X - 0.08 - CASE_L / 2 - i * (CASE_L + 0.035)
        o = obj(f"queue_{i}", case_me, None, (x, LANES["closed"] + ((i * 7) % 5 - 2) * 0.006, Z_TOP + 0.006),
                rot=(0, 0, ((i * 5) % 7 - 3) * 0.006))
    # scan sheet sweeps the tunnel 5 times per loop (smooth cosine, never a flash)
    L = TUN_X1 - TUN_X0 - 0.5
    xs = (TUN_X0 + TUN_X1) / 2 + 0.5 * L * np.sin(TAU * 5 * u)
    loc = np.stack([xs, np.full_like(xs, MAIN_Y), np.full_like(xs, scan_sheet.location.z)], 1)
    keyframe_object(scan_sheet, frames, loc)
    sl = bpy.data.lights.new("scan_light", "AREA")
    sl.color = AZURE[:3]
    sl.energy = 45
    sl.shape = "RECTANGLE"
    sl.size, sl.size_y = 0.8, 0.05
    slo = bpy.data.objects.new("scan_lightO", sl)
    slo.rotation_euler = (math.pi, 0, 0)
    link(slo)
    keyframe_object(slo, frames, np.stack([xs, np.full_like(xs, MAIN_Y), np.full_like(xs, Z_TOP + 0.5)], 1))
    return frames, u


def camera_rig(frames, u):
    cam_d = bpy.data.cameras.new("cam")
    cam_d.lens = 24
    cam_d.sensor_width = 36
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = 2.0
    cam_d.dof.aperture_blades = 7
    cam_d.dof.aperture_rotation = 0.3
    cam = bpy.data.objects.new("camera", cam_d)
    link(cam)
    tgt = bpy.data.objects.new("cam_target", None)
    link(tgt)
    c = cam.constraints.new("TRACK_TO")
    c.target = tgt
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    # slow lateral slide along the line, one full there-and-back per loop (sine: no jerk at the seam)
    slide = np.sin(TAU * u)
    base = np.array(CAM_BASE)
    tb = np.array(CAM_TGT)
    cl = np.stack([base[0] + CAM_SLIDE * slide, base[1] + 0.12 * np.cos(TAU * u), base[2] + 0.05 * np.sin(TAU * u + 0.7)], 1)
    tl = np.stack([tb[0] + CAM_SLIDE * 0.55 * slide, np.full_like(slide, tb[1]), np.full_like(slide, tb[2])], 1)
    keyframe_object(cam, frames, cl)
    keyframe_object(tgt, frames, tl)
    cam_d.dof.focus_object = None
    cam_d.dof.focus_distance = FOCUS_DIST
    bpy.context.scene.camera = cam
    return cam


CAM_BASE = (-0.7, -2.15, 2.25)
CAM_TGT = (3.3, 1.5, 0.8)
CAM_SLIDE = 0.45
FOCUS_DIST = 4.0


# ---------------------------------------------------------------------------------- world / render
def world_and_atmosphere(M):
    w = bpy.data.worlds.new("night")
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Color"].default_value = (0.005, 0.0035, 0.016, 1)
    bg.inputs["Strength"].default_value = 1.0
    bpy.context.scene.world = w
    # hall haze: a low-density homogeneous volume gives light falloff and depth
    vm = bpy.data.materials.new("haze")
    vm.use_nodes = True
    vt = vm.node_tree
    for n in list(vt.nodes):
        vt.nodes.remove(n)
    out = vt.nodes.new("ShaderNodeOutputMaterial")
    pv = vt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = HAZE
    pv.inputs["Anisotropy"].default_value = 0.35
    pv.inputs["Color"].default_value = (0.8, 0.85, 0.95, 1)
    vt.links.new(pv.outputs[0], out.inputs["Volume"])
    # (heavy volumetrics dropped for the speed budget: depth comes from the mist pass in the compositor)
    w.mist_settings.start = 2.5
    w.mist_settings.depth = 22.0
    w.mist_settings.falloff = "QUADRATIC"
    bpy.context.view_layer.use_pass_mist = True


HAZE = 0.005


def render_setup(args):
    sc = bpy.context.scene
    W, H = (int(v) for v in args.res.lower().split("x"))
    r = sc.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.fps = FPS
    r.use_persistent_data = True
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.film_transparent = False
    cy = sc.cycles
    cy.device = "CPU"
    cy.samples = args.samples
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.1 if not args.preview else 0.12
    cy.adaptive_min_samples = 10  # auto would be >= 34 here, i.e. no adaptivity at 16 spp
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.denoising_prefilter = "ACCURATE"
    cy.seed = 11
    cy.use_animated_seed = False
    cy.max_bounces = 2
    cy.diffuse_bounces = 1
    cy.glossy_bounces = 1
    cy.transmission_bounces = 1
    cy.transparent_max_bounces = 3
    cy.volume_bounces = 0
    cy.sample_clamp_direct = 0.0
    cy.sample_clamp_indirect = 3.0
    cy.blur_glossy = 1.0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.volume_step_rate = 4.0
    cy.light_sampling_threshold = 0.03
    cy.use_light_tree = True
    r.motion_blur_position = "CENTER"
    try:
        r.threads_mode = "AUTO"
    except Exception:
        pass
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = EXPOSURE
    sc.view_settings.gamma = 1.0
    sc.frame_start, sc.frame_end = 1, NFRAMES
    compositor(sc)


EXPOSURE = 0.35


def compositor(sc):
    """Gentle grade + lens: slight chromatic dispersion, soft vignette, cool shadows / warm highlights."""
    ng = bpy.data.node_groups.new("grade", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = ng
    N = ng.nodes
    Lk = ng.links
    rl = N.new("CompositorNodeRLayers")
    # (lens-distortion dispersion dropped: ~10 s/frame at 1440p on the runners; DOF + 7-blade bokeh stay)
    src = rl.outputs["Image"]
    cb = N.new("CompositorNodeColorBalance")
    # lift/gamma/gain duplicated sockets: first are colour inputs
    cols = [s for s in cb.inputs if s.type == "RGBA"]
    try:
        cols[0].default_value = (0.985, 0.995, 1.02, 1)   # lift: cool shadows
        cols[1].default_value = (1.0, 1.0, 1.0, 1)
        cols[2].default_value = (1.02, 1.0, 0.975, 1)    # gain: warm highlights
    except Exception:
        pass
    cb.inputs["Factor"].default_value = 1.0
    hz = N.new("ShaderNodeMix")
    hz.data_type = "RGBA"
    hz.blend_type = "SCREEN"
    hmul = N.new("ShaderNodeMath")
    hmul.operation = "MULTIPLY"
    hmul.inputs[1].default_value = 0.55
    Lk.new(rl.outputs["Mist"], hmul.inputs[0])
    Lk.new(hmul.outputs[0], hz.inputs["Factor"])
    Lk.new(src, hz.inputs[6])
    hz.inputs[7].default_value = (0.020, 0.016, 0.060, 1)   # indigo night air
    Lk.new(hz.outputs[2], cb.inputs["Image"])
    # analytic vignette (no blur): 1 - 0.26 * smoothstep(0.55, 1.45, |uv|)
    ic = N.new("CompositorNodeImageCoordinates")
    Lk.new(src, ic.inputs["Image"])
    vl = N.new("ShaderNodeVectorMath")
    vl.operation = "LENGTH"
    Lk.new(ic.outputs["Normalized"], vl.inputs[0])
    mx = N.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mp = N.new("ShaderNodeMapRange")
    mp.interpolation_type = "SMOOTHSTEP"
    mp.inputs["From Min"].default_value = 0.55
    mp.inputs["From Max"].default_value = 1.45
    mp.inputs["To Min"].default_value = 1.0
    mp.inputs["To Max"].default_value = 0.74
    Lk.new(vl.outputs["Value"], mp.inputs["Value"])
    mx.inputs["Factor"].default_value = 1.0
    Lk.new(cb.outputs[0], mx.inputs[6])
    Lk.new(mp.outputs[0], mx.inputs[7])
    go = N.new("NodeGroupOutput")
    Lk.new(mx.outputs[2], go.inputs[0])


# ---------------------------------------------------------------------------------- main
def build(args):
    global COLL
    bpy.ops.wm.read_factory_settings(use_empty=True)
    COLL = bpy.context.scene.collection
    make_textures()
    M = build_materials()
    case_me = build_case_mesh(M)
    roller_conveyor("main", -16.0, TUN_X0 + 0.05, MAIN_Y, M, "led_azure")
    for name, y in LANES.items():
        led = "led_amber" if name == "closed" else "led_cyan"
        roller_conveyor(f"lane_{name}", SORT_X1, LANE_X1 if name == "closed" else WALL_X + 0.3, y, M, led)
    # telescopic boom into the container for the two open lanes
    for name in ("open_a", "open_b"):
        roller_conveyor(f"boom_{name}", WALL_X + 0.3, WALL_X + 5.2, LANES[name], M, None, legs=False)
        box(f"boom_body_{name}", (4.9, 0.78, 0.3), (WALL_X + 2.75, LANES[name], Z_TOP - 0.25), M["mid_paint"], bevel=0.01)
    # closed lane end stop
    box("endstop", (0.08, 0.84, 0.25), (LANE_X1 + 0.04, 0.0, Z_TOP + 0.05), M["guard"], bevel=0.01)
    shoe_sorter(M)
    scan = xray_tunnel(M)
    for name, y in LANES.items():
        barrier(f"bar_{name}", y, name == "closed", M)
    gantry(M)
    building(M)
    dock_outside(M)
    # soft key lights: amber above the queue, azure/cyan over the open lanes, a cool rim from behind
    def area(nm, color, energy, loc, size, aim, sy=None):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.color = color[:3]
        ld.energy = energy
        ld.shape = "RECTANGLE"
        ld.size = size
        ld.size_y = sy if sy else size
        lo = bpy.data.objects.new(nm + "O", ld)
        lo.location = loc
        lo.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        link(lo)
        ld.cycles.is_caustics_light = False
        return lo
    def spot(nm, color, energy, loc, aim, size_deg, blend=0.35, soft=0.12):
        sd = bpy.data.lights.new(nm, "SPOT")
        sd.color = color[:3]
        sd.energy = energy
        sd.spot_size = math.radians(size_deg)
        sd.spot_blend = blend
        sd.shadow_soft_size = soft
        so = bpy.data.objects.new(nm + "O", sd)
        so.location = loc
        so.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        link(so)
        return so
    # one hard overhead pool per lane from the linear high-bays, falling off to dark between lanes
    fx = BARRIER_X + 0.4
    spot("pool_open_a", (0.62, 0.80, 1.0, 1), 520, (fx, LANES["open_a"], 2.9), (fx - 0.6, LANES["open_a"], 0.8), 46)
    spot("pool_open_b", (0.62, 0.80, 1.0, 1), 520, (fx, LANES["open_b"], 2.9), (fx - 0.4, LANES["open_b"], 0.8), 46)
    spot("pool_closed", AMBER, 650, (fx, LANES["closed"], 2.9), (fx - 1.4, LANES["closed"], 0.8), 44)
    spot("pool_up_a", AZURE, 280, (0.0, LANES["open_a"], 3.2), (0.2, LANES["open_a"], 0.8), 40)
    spot("pool_up_b", AZURE, 280, (0.4, LANES["open_b"], 3.2), (0.6, LANES["open_b"], 0.8), 40)
    # cool practical spill out of the X-ray tunnel exit
    tl = area("tunnel_spill", (0.55, 0.75, 1.0, 1), 90, (TUN_X1 + 0.03, MAIN_Y, Z_TOP + 0.3), 0.8,
              (TUN_X1 + 2.0, MAIN_Y, Z_TOP - 0.2), 0.5)
    tl.visible_camera = False
    area("rim_cool", (0.55, 0.7, 1.0, 1), 70, (WALL_X - 1.0, 1.5, 3.2), 3.0, (2.0, 0.5, 1.0), 2.0)
    area("sky_indigo", (0.30, 0.22, 1.0, 1), 110, (1.0, 1.5, 6.8), 12.0, (1.0, 1.5, 0.0), 8.0)
    for nm in ("rim_cool", "sky_indigo", "pool_up_a", "pool_up_b"):
        bpy.data.objects[nm + "O"].visible_glossy = False
    # small hard spec light in the mirror direction of the case windows: gold glints, nothing else lit
    for i, loc in enumerate(((2.4, 2.4, 2.4),)):
        gd = bpy.data.lights.new(f"glint{i}", "POINT")
        gd.color = (1.0, 0.93, 0.82)
        gd.energy = 160
        gd.shadow_soft_size = 0.015
        go = bpy.data.objects.new(f"glint{i}O", gd)
        go.location = loc
        go.visible_diffuse = False
        go.visible_camera = False
        go.visible_transmission = False
        link(go)
    world_and_atmosphere(M)
    frames, u = animate(M, case_me, scan)
    camera_rig(frames, u)
    # magenta is a background accent only: keep it out of reflections (gold mirroring magenta reads red)
    for o in bpy.data.objects:
        if o.name.startswith(("side_led", "yard_wall_led", "yard_magenta")):
            o.visible_glossy = False
    # floor decals: camera and glossy only (no shadow/diffuse traversal through their transparent wear)
    for o in bpy.data.objects:
        if o.name.startswith("mk_"):
            o.visible_shadow = False
            o.visible_diffuse = False
            o.visible_transmission = False
    render_setup(args)


def main():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=1)
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    build(args)
    sc = bpy.context.scene
    import time
    for f in range(args.start, args.end + 1):
        t0 = time.time()
        sc.frame_set(f)
        sc.render.filepath = os.path.join(os.path.abspath(args.out), "frame_%04d.png" % f)
        bpy.ops.render.render(write_still=True)
        print("frame %d rendered in %.1fs" % (f, time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
