"""gpu-chip-macro: macro product shot of an AI accelerator package (Blender Cycles, built from nothing).

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Units are metres and everything is at real scale: the package substrate is 65 mm square, the die 24 x 30 mm,
0402 capacitors are 1.0 x 0.5 mm. The camera is a 100 mm macro lens at f/2.8 about 15 cm from the die, so the
depth of field is only a few millimetres deep. All motion is a function of the frame number with period 300
(30 fps, 10 s), so frame 301 == frame 1.
"""
import argparse
import math
import os
import sys

import numpy as np

import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PERIOD = 300  # frames per loop

# ----------------------------------------------------------------------------------------------- args
def parse_args():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=1)
    p.add_argument("--res", default="1920x1080")
    p.add_argument("--samples", type=int, default=96)
    p.add_argument("--preview", action="store_true")
    return p.parse_args(argv)


def srgb(h):
    """hex -> linear rgb tuple"""
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


CYAN = srgb("#22D3EE")
AZURE = srgb("#3B82F6")
MAGENTA = srgb("#D946EF")
AMBER = srgb("#F59E0B")
GOLD = srgb("#D9B13B")

# ----------------------------------------------------------------------------------------------- layout (metres)
SUB = 0.065          # substrate edge
SUB_T = 0.0012       # substrate thickness
BALL = 0.00045       # BGA stand-off
Z_SUB = BALL + SUB_T  # substrate top
INT_X, INT_Y = 0.045, 0.037   # interposer / mould footprint
DIE_X, DIE_Y = 0.024, 0.030
HBM_X, HBM_Y = 0.0075, 0.0105
HBM_GAP = 0.0006
DIE_GAP = 0.0012
SI_T = 0.00075
Z_INT = Z_SUB + 0.00009            # interposer bottom (on C4 bumps)
Z_SI = Z_INT + 0.00022             # silicon bottom
Z_TOP = Z_SI + SI_T                # die top
RING_OUT, RING_IN, RING_H = 0.0625, 0.0545, 0.0022

TEX_SPAN = 0.12      # PCB trace texture covers +-60 mm
TEX_RES = 4096


# ----------------------------------------------------------------------------------------------- textures (numpy / PIL)
def offset_polyline(pts, d):
    """Offset a polyline by distance d with mitred joints (keeps traces of a bus parallel)."""
    pts = np.asarray(pts, float)
    out = []
    n = len(pts)
    for i in range(n):
        if i == 0:
            t = pts[1] - pts[0]
            t /= np.linalg.norm(t)
            nrm = np.array([-t[1], t[0]])
            out.append(pts[0] + nrm * d)
        elif i == n - 1:
            t = pts[-1] - pts[-2]
            t /= np.linalg.norm(t)
            nrm = np.array([-t[1], t[0]])
            out.append(pts[-1] + nrm * d)
        else:
            t0 = pts[i] - pts[i - 1]; t0 /= np.linalg.norm(t0)
            t1 = pts[i + 1] - pts[i]; t1 /= np.linalg.norm(t1)
            n0 = np.array([-t0[1], t0[0]]); n1 = np.array([-t1[1], t1[0]])
            m = n0 + n1
            m /= np.linalg.norm(m)
            out.append(pts[i] + m * d / max(0.3, float(np.dot(m, n0))))
    return np.array(out)


def make_pcb_texture():
    """R = copper trace mask, G = distance along trace from the package (mm/200), B = per-trace random,
    A = exposed gold (ENIG pads, via rings, mounting rings)."""
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(7)
    res = TEX_RES
    span_mm = TEX_SPAN * 1000.0
    s = res / span_mm  # px per mm

    def px(p):
        return ((p[0] + span_mm / 2) * s, (span_mm / 2 - p[1]) * s)  # image row 0 = +y

    mask = Image.new("F", (res, res), 0.0)
    dist = Image.new("F", (res, res), 0.0)
    rnd = Image.new("F", (res, res), 0.0)
    gold = Image.new("F", (res, res), 0.0)
    dm, dd, dr, dg = (ImageDraw.Draw(i) for i in (mask, dist, rnd, gold))

    def draw_trace(poly, width_mm, rid, via_end=True):
        poly = np.asarray(poly)
        w = max(2, int(round(width_mm * s)))
        acc = 0.0
        for a, b in zip(poly[:-1], poly[1:]):
            seg = np.linalg.norm(b - a)
            nsub = max(1, int(seg / 0.4))
            for k in range(nsub):
                p0 = a + (b - a) * (k / nsub)
                p1 = a + (b - a) * ((k + 1) / nsub)
                dval = (acc + seg * (k + 0.5) / nsub) / 200.0
                dm.line([px(p0), px(p1)], fill=1.0, width=w)
                dd.line([px(p0), px(p1)], fill=dval, width=w + 2)
                dr.line([px(p0), px(p1)], fill=rid, width=w + 2)
            acc += seg
        for p in (poly[0], poly[-1]):  # round caps
            c = px(p)
            r = w / 2
            dm.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=1.0)
        if via_end:
            c = px(poly[-1])
            r_out = 0.32 * s
            r_in = 0.14 * s
            dm.ellipse([c[0] - r_out, c[1] - r_out, c[0] + r_out, c[1] + r_out], fill=1.0)
            if rng.random() < 0.35:  # some vias are left un-tented: gold ring
                dg.ellipse([c[0] - r_out, c[1] - r_out, c[0] + r_out, c[1] + r_out], fill=1.0)
                dg.ellipse([c[0] - r_in, c[1] - r_in, c[0] + r_in, c[1] + r_in], fill=0.25)

    half_pkg = SUB * 1000 / 2
    # fan-out buses on all four sides
    for side in range(4):
        rot = np.array([[math.cos(side * math.pi / 2), -math.sin(side * math.pi / 2)],
                        [math.sin(side * math.pi / 2), math.cos(side * math.pi / 2)]])
        along = -27.0
        while along < 27.0:
            n = int(rng.integers(6, 15))
            pitch = float(rng.choice([0.26, 0.30, 0.34]))
            width = pitch * 0.48
            bus_w = n * pitch
            if along + bus_w > 28.0:
                break
            centre_t = along + bus_w / 2
            start = 0.0
            # fan-out without crossings: buses turn away from the centre line, inner buses turn later,
            # every bus on a side shifts by the same diagonal so they stay parallel
            if abs(centre_t) < 7.0:
                turn, l1 = 0.0, 4.0
            else:
                turn = math.copysign(1.0, centre_t)
                l1 = 2.0 + (28.0 - abs(centre_t)) * 0.55
            l2 = 7.0
            l3 = float(rng.uniform(6.0, 22.0))
            o = half_pkg - 1.5  # traces start under the package edge
            cl = [np.array([o, centre_t]),
                  np.array([o + l1, centre_t]),
                  np.array([o + l1 + l2 * 0.7071, centre_t + turn * l2 * 0.7071]),
                  np.array([o + l1 + l2 * 0.7071 + l3, centre_t + turn * l2 * 0.7071])]
            rid_bus = float(rng.random())
            for i in range(n):
                off = (i - (n - 1) / 2) * pitch
                poly = offset_polyline(cl, off)
                # stagger the ends so the vias don't collide
                poly[-1] = poly[-2] + (poly[-1] - poly[-2]) * (1.0 - 0.06 * (i % 3))
                poly = poly @ rot.T
                rid = (rid_bus + 0.13 * i + 0.37 * float(rng.random())) % 1.0
                draw_trace(poly, width, rid, via_end=True)
            along += bus_w + float(rng.uniform(0.8, 3.0))

    # wide power planes / pours under the VRM area (soft rectangles under mask)
    for sx in (-1, 1):
        x0 = sx * 40.0
        for j in range(5):
            y0 = -26 + j * 12.5
            a = px((x0 - 5, y0 + 5)); b = px((x0 + 5, y0 - 5))
            dm.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], fill=0.3)
    # stitching via field
    for _ in range(900):
        p = rng.uniform(-58, 58, 2)
        if max(abs(p[0]), abs(p[1])) < half_pkg + 1.0:
            continue
        c = px(p)
        r_out = 0.25 * s
        dm.ellipse([c[0] - r_out, c[1] - r_out, c[0] + r_out, c[1] + r_out], fill=0.8)
    # gold: ENIG test pads in neat rows and mounting rings
    for sx in (-1, 1):
        for k in range(14):
            p = (sx * 36.5, -21 + k * 3.2)
            c = px(p)
            hw, hh = 0.55 * s, 0.35 * s
            dg.rectangle([c[0] - hw, c[1] - hh, c[0] + hw, c[1] + hh], fill=1.0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = px((sx * 47.0, sy * 47.0))
            ro, ri = 3.6 * s, 1.7 * s
            dg.ellipse([c[0] - ro, c[1] - ro, c[0] + ro, c[1] + ro], fill=1.0)
            dg.ellipse([c[0] - ri, c[1] - ri, c[0] + ri, c[1] + ri], fill=0.0)
            dm.ellipse([c[0] - ri, c[1] - ri, c[0] + ri, c[1] + ri], fill=-1.0)  # drilled hole marker

    arr = np.stack([np.asarray(i, dtype=np.float32) for i in (mask, dist, rnd, gold)], axis=-1)
    arr = np.flipud(arr)  # Blender images start at the bottom row
    try:
        prev = (np.clip(arr[..., [0, 1, 3]] * np.array([1.0, 8.0, 1.0]), 0, 1) * 255).astype(np.uint8)
        Image.fromarray(np.flipud(prev)[::4, ::4]).save(os.path.join(HERE, "tex_pcb_preview.png"))
    except Exception:
        pass
    return arr


def make_die_floorplan(w=1024, h=1280):
    """Compute-tile floorplan of the die backside, used only as subtle thin-film / roughness variation."""
    rng = np.random.default_rng(11)
    a = np.zeros((h, w), np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    a += 0.5
    # 8 x 9 grid of compute clusters with lanes between
    cols, rows = 8, 9
    for i in range(cols):
        for j in range(rows):
            x0 = int(w * (0.04 + 0.92 * i / cols)) + 3
            x1 = int(w * (0.04 + 0.92 * (i + 1) / cols)) - 3
            y0 = int(h * (0.03 + 0.94 * j / rows)) + 3
            y1 = int(h * (0.03 + 0.94 * (j + 1) / rows)) - 3
            a[y0:y1, x0:x1] = 0.35 + 0.3 * rng.random()
            # inner sub-blocks
            for _ in range(3):
                sx0 = rng.integers(x0, x1 - 8); sy0 = rng.integers(y0, y1 - 8)
                a[sy0:sy0 + rng.integers(6, 30), sx0:sx0 + rng.integers(6, 30)] += 0.12
    # seal ring / IO ring
    m = 14
    a[:m, :] = a[-m:, :] = 0.9
    a[:, :m] = a[:, -m:] = 0.9
    a[m:m + 8, m:-m] = a[-m - 8:-m, m:-m] = 0.15
    a[m:-m, m:m + 8] = a[m:-m, -m - 8:-m] = 0.15
    a = np.clip(a, 0, 1)
    try:
        from PIL import Image
        Image.fromarray((a * 255).astype(np.uint8)).save(os.path.join(HERE, "tex_die_floorplan.png"))
    except Exception:
        pass
    return np.flipud(a)


def np_to_image(name, arr):
    h, w = arr.shape[:2]
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr, np.ones_like(arr)], -1)
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    return img


# ----------------------------------------------------------------------------------------------- node helpers
class NB:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.nt.nodes.clear()
        self.out = self.n("ShaderNodeOutputMaterial")

    def n(self, t, **kw):
        node = self.nt.nodes.new(t)
        for k, v in kw.items():
            if k.startswith("i_"):
                node.inputs[k[2:].replace("_", " ")].default_value = v
            else:
                setattr(node, k, v)
        return node

    def l(self, a, b):
        self.nt.links.new(a, b)

    def math(self, op, a, b=None, c=None, clamp=False):
        m = self.n("ShaderNodeMath", operation=op, use_clamp=clamp)
        for idx, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[idx].default_value = v
            else:
                self.l(v, m.inputs[idx])
        return m.outputs[0]


def new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m


def principled(nb, **kw):
    p = nb.n("ShaderNodeBsdfPrincipled")
    for k, v in kw.items():
        p.inputs[k.replace("_", " ")].default_value = v
    nb.l(p.outputs[0], nb.out.inputs["Surface"])
    return p


def frame_driver(socket_owner, path, expr, index=-1):
    fc = socket_owner.driver_add(path, index) if index >= 0 else socket_owner.driver_add(path)
    fc.driver.type = "SCRIPTED"
    fc.driver.expression = expr
    return fc


# ----------------------------------------------------------------------------------------------- materials
def mat_pcb(tex_img):
    m = new_mat("pcb_soldermask")
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    u = nb.math("ADD", nb.math("DIVIDE", sep.outputs[0], TEX_SPAN), 0.5)
    v = nb.math("ADD", nb.math("DIVIDE", sep.outputs[1], TEX_SPAN), 0.5)
    comb = nb.n("ShaderNodeCombineXYZ")
    nb.l(u, comb.inputs[0]); nb.l(v, comb.inputs[1])
    img = nb.n("ShaderNodeTexImage", image=tex_img, interpolation="Linear", extension="REPEAT")
    nb.l(comb.outputs[0], img.inputs[0])
    sp = nb.n("ShaderNodeSeparateColor")
    nb.l(img.outputs["Color"], sp.inputs[0])
    trace = nb.math("MAXIMUM", sp.outputs[0], 0.0)
    hole = nb.math("LESS_THAN", sp.outputs[0], -0.5)
    goldm = nb.math("MINIMUM", img.outputs["Alpha"], 1.0)

    # base colour: deep-blue mask, copper under mask a touch lighter, dust specks
    mix_c = nb.n("ShaderNodeMix", data_type="RGBA")
    mix_c.inputs[6].default_value = (0.0045, 0.0085, 0.030, 1)
    mix_c.inputs[7].default_value = (0.010, 0.022, 0.060, 1)
    nb.l(trace, mix_c.inputs[0])
    # large-scale mottling of the mask thickness
    noise = nb.n("ShaderNodeTexNoise", i_Scale=60.0, i_Detail=2.0, i_Roughness=0.55)
    mott = nb.math("MULTIPLY_ADD", noise.outputs["Fac"], 0.5, 0.75)
    col = nb.n("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
    col.inputs[0].default_value = 1.0
    nb.l(mix_c.outputs[2], col.inputs[6])
    mottc = nb.n("ShaderNodeCombineColor")
    for i in range(3):
        nb.l(mott, mottc.inputs[i])
    nb.l(mottc.outputs[0], col.inputs[7])
    # dust specks
    vor = nb.n("ShaderNodeTexVoronoi", i_Scale=900.0)
    nb.l(tc.outputs["Object"], vor.inputs["Vector"])
    speck = nb.math("LESS_THAN", vor.outputs["Distance"], 0.035)
    noise2 = nb.n("ShaderNodeTexNoise", i_Scale=35.0, i_Detail=2.0)
    speck = nb.math("MULTIPLY", speck, nb.math("GREATER_THAN", noise2.outputs["Fac"], 0.58))
    col2 = nb.n("ShaderNodeMix", data_type="RGBA")
    nb.l(speck, col2.inputs[0])
    nb.l(col.outputs[2], col2.inputs[6])
    col2.inputs[7].default_value = (0.18, 0.18, 0.19, 1)
    # gold
    col3 = nb.n("ShaderNodeMix", data_type="RGBA")
    nb.l(goldm, col3.inputs[0])
    nb.l(col2.outputs[2], col3.inputs[6])
    col3.inputs[7].default_value = (0.92, 0.66, 0.26, 1)
    col4 = nb.n("ShaderNodeMix", data_type="RGBA")
    nb.l(hole, col4.inputs[0])
    nb.l(col3.outputs[2], col4.inputs[6])
    col4.inputs[7].default_value = (0.0, 0.0, 0.0, 1)

    p = principled(nb, Roughness=0.42, IOR=1.5)
    nb.l(col4.outputs[2], p.inputs["Base Color"])
    nb.l(goldm, p.inputs["Metallic"])
    rough = nb.math("MULTIPLY_ADD", goldm, -0.24, nb.math("MULTIPLY_ADD", speck, 0.4, 0.42))
    nb.l(rough, p.inputs["Roughness"])
    # glossy lacquer coat over the mask (off on the exposed gold)
    coat = nb.math("SUBTRACT", 1.0, goldm)
    nb.l(coat, p.inputs["Coat Weight"])
    coat_r = nb.math("MULTIPLY_ADD", noise.outputs["Fac"], 0.10, 0.06)
    nb.l(coat_r, p.inputs["Coat Roughness"])
    # bump: traces raise the mask, orange-peel of the mask
    bump_h = nb.math("ADD", nb.math("MULTIPLY", trace, 1.0), nb.math("MULTIPLY", noise.outputs["Fac"], 0.15))
    bump = nb.n("ShaderNodeBump", i_Strength=0.35, i_Distance=0.00003)
    nb.l(bump_h, bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])

    # data pulses travelling along traces toward the package (seamless: integer cycles per loop)
    tval = nb.n("ShaderNodeValue")
    frame_driver(tval.outputs[0], "default_value", f"frame/{PERIOD}")
    dist_mm = nb.math("MULTIPLY", sp.outputs[1], 200.0)
    phase = nb.math("ADD", nb.math("DIVIDE", dist_mm, 28.0), nb.math("MULTIPLY", sp.outputs[2], 9.0))
    phase = nb.math("ADD", phase, nb.math("MULTIPLY", tval.outputs[0], 3.0))
    f = nb.math("FRACT", phase)
    pulse = nb.math("POWER", nb.math("SUBTRACT", 1.0, f), 16.0)
    gate = nb.math("LESS_THAN", nb.math("FRACT", nb.math("MULTIPLY", sp.outputs[2], 7.31)), 0.45)
    # fade in over the first 10 mm from the outer end, full strength near the package
    fade = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
    fade.inputs[1].default_value = 34.0
    fade.inputs[2].default_value = 16.0
    nb.l(dist_mm, fade.inputs[0])
    tracecore = nb.math("GREATER_THAN", sp.outputs[0], 0.95)
    em = nb.math("MULTIPLY", nb.math("MULTIPLY", pulse, gate), nb.math("MULTIPLY", fade.outputs[0], tracecore))
    nb.l(nb.math("MULTIPLY", em, 6.0), p.inputs["Emission Strength"])
    p.inputs["Emission Color"].default_value = (*CYAN, 1)
    m.cycles.emission_sampling = "NONE"  # pulses are tiny; never treat the board as a light
    return m


def mat_silicon(name, floor_img=None, base_film=380.0, film_amp=120.0, aniso=0.55):
    """Ground silicon backside: grey mirror with oxide thin-film iridescence and grinding anisotropy."""
    m = new_mat(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    p = principled(nb, Base_Color=(0.40, 0.42, 0.46, 1), Metallic=1.0, Roughness=0.07, Anisotropic=aniso)
    p.inputs["Thin Film IOR"].default_value = 1.46
    # film thickness: slow gradient + floorplan blocks + smudges
    noise = nb.n("ShaderNodeTexNoise", i_Scale=0.7, i_Detail=2.0)
    nb.l(tc.outputs["Generated"], noise.inputs["Vector"])
    film = nb.math("MULTIPLY_ADD", noise.outputs["Fac"], film_amp * 2.0, base_film - film_amp)
    if floor_img is not None:
        fi = nb.n("ShaderNodeTexImage", image=floor_img, interpolation="Linear", extension="EXTEND")
        nb.l(tc.outputs["Generated"], fi.inputs[0])
        film = nb.math("MULTIPLY_ADD", fi.outputs["Color"], 70.0, nb.math("SUBTRACT", film, 35.0))
        rough_f = nb.math("MULTIPLY_ADD", fi.outputs["Color"], 0.035, 0.03)
    else:
        rough_f = nb.math("ADD", 0.0, 0.08)
    nb.l(film, p.inputs["Thin Film Thickness"])
    # handling smudges: low-frequency roughness blotches
    sm = nb.n("ShaderNodeTexNoise", i_Scale=7.0, i_Detail=2.0, i_Roughness=0.6)
    nb.l(tc.outputs["Generated"], sm.inputs["Vector"])
    smr = nb.n("ShaderNodeMapRange")
    smr.inputs[1].default_value = 0.55
    smr.inputs[2].default_value = 0.75
    smr.inputs[3].default_value = 0.0
    smr.inputs[4].default_value = 0.09
    nb.l(sm.outputs["Fac"], smr.inputs[0])
    nb.l(nb.math("ADD", rough_f, smr.outputs[0]), p.inputs["Roughness"])
    # grinding marks: tangent along x with fine noise in roughness
    tan = nb.n("ShaderNodeTangent", direction_type="RADIAL", axis="Z")
    nb.l(tan.outputs[0], p.inputs["Tangent"])
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.09, -0.05, 0.0)  # grind arcs centred off-die (wafer centre)
    nb.l(tc.outputs["Object"], mp.inputs[0])
    wave = nb.n("ShaderNodeTexWave", wave_type="RINGS", i_Scale=2500.0, i_Distortion=1.5, i_Detail=2.0)
    nb.l(mp.outputs[0], wave.inputs["Vector"])
    bump = nb.n("ShaderNodeBump", i_Strength=0.02, i_Distance=0.000002)
    nb.l(wave.outputs["Fac"], bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])
    return m


def mat_simple(name, color, rough, metallic=0.0, coat=0.0, noise_bump=0.0, aniso=0.0, brushed=False):
    m = new_mat(name)
    nb = NB(m)
    p = principled(nb, Base_Color=(*color, 1), Roughness=rough, Metallic=metallic, Coat_Weight=coat,
                   Anisotropic=aniso)
    tc = nb.n("ShaderNodeTexCoord")
    if noise_bump > 0:
        nz = nb.n("ShaderNodeTexNoise", i_Scale=3000.0, i_Detail=1.0)
        nb.l(tc.outputs["Object"], nz.inputs["Vector"])
        b = nb.n("ShaderNodeBump", i_Strength=noise_bump, i_Distance=0.00001)
        nb.l(nz.outputs["Fac"], b.inputs["Height"])
        nb.l(b.outputs[0], p.inputs["Normal"])
        rr = nb.math("MULTIPLY_ADD", nz.outputs["Fac"], rough * 0.4, rough * 0.8)
        nb.l(rr, p.inputs["Roughness"])
    if brushed:
        # brushed / lapped metal: stretched noise drives roughness + bump, plus a few scratches
        mp = nb.n("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0, 60.0, 1.0)
        nb.l(tc.outputs["Object"], mp.inputs[0])
        nz = nb.n("ShaderNodeTexNoise", i_Scale=900.0, i_Detail=3.0, i_Roughness=0.7)
        nb.l(mp.outputs[0], nz.inputs["Vector"])
        rr = nb.math("MULTIPLY_ADD", nz.outputs["Fac"], 0.18, rough - 0.07)
        sc = nb.n("ShaderNodeTexWave", wave_type="BANDS", i_Scale=3.0, i_Distortion=25.0, i_Detail=2.0)
        nb.l(tc.outputs["Object"], sc.inputs["Vector"])
        scr = nb.math("GREATER_THAN", sc.outputs["Fac"], 0.985)
        nb.l(nb.math("MULTIPLY_ADD", scr, 0.15, rr), p.inputs["Roughness"])
        b = nb.n("ShaderNodeBump", i_Strength=0.05, i_Distance=0.00001)
        nb.l(nb.math("ADD", nz.outputs["Fac"], scr), b.inputs["Height"])
        nb.l(b.outputs[0], p.inputs["Normal"])
    return m


def mat_emit_card(name, c0, c1, strength):
    """Large soft studio card: visible only in glossy reflections. Horizontal gradient c0 -> c1."""
    m = new_mat(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Generated"], sep.inputs[0])
    ramp = nb.n("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"
    ramp.color_ramp.elements[0].color = (*c0, 1)
    ramp.color_ramp.elements[1].color = (*c1, 1)
    nb.l(sep.outputs[0], ramp.inputs[0])
    # soft edges top/bottom so reflections fall off like a real diffusion panel
    e1 = nb.math("MULTIPLY", sep.outputs[1], nb.math("SUBTRACT", 1.0, sep.outputs[1]))
    e1 = nb.math("MINIMUM", nb.math("MULTIPLY", e1, 6.0), 1.0)
    e2 = nb.math("MULTIPLY", sep.outputs[0], nb.math("SUBTRACT", 1.0, sep.outputs[0]))
    e2 = nb.math("MINIMUM", nb.math("MULTIPLY", e2, 8.0), 1.0)
    em = nb.n("ShaderNodeEmission")
    nb.l(ramp.outputs[0], em.inputs[0])
    nb.l(nb.math("MULTIPLY", nb.math("MULTIPLY", e1, e2), strength), em.inputs[1])
    nb.l(em.outputs[0], nb.out.inputs["Surface"])
    m.cycles.emission_sampling = "NONE"  # only seen in glossy reflections
    return m


# ----------------------------------------------------------------------------------------------- geometry helpers
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def boxes_object(name, boxes, mat, bevel=0.0001, segs=2, smooth=True):
    """boxes: list of (center xyz, size xyz[, rot_z]) merged into one mesh with a bevel modifier."""
    bm = bmesh.new()
    for b in boxes:
        c, sz = b[0], b[1]
        rz = b[2] if len(b) > 2 else 0.0
        mat_ = Matrix.Translation(Vector(c)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Diagonal((*sz, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat_)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new(name, me))
    me.materials.append(mat)
    if bevel > 0:
        md = ob.modifiers.new("bevel", "BEVEL")
        md.width = bevel
        md.segments = segs
        md.limit_method = "ANGLE"
        md.harden_normals = True
    if smooth:
        for poly in me.polygons:
            poly.use_smooth = True
    return ob


def ring_object(name, outer, inner, z0, h, mat, bevel=0.00025):
    ob = boxes_object(name, [((0, 0, z0 + h / 2), (outer, outer, h))], mat, bevel=0)
    cut = boxes_object(name + "_cut", [((0, 0, z0 + h / 2), (inner, inner, h * 3))], mat, bevel=0)
    # rounded inner corners
    bm_md = cut.modifiers.new("b", "BEVEL")
    bm_md.width = 0.0015
    bm_md.segments = 6
    bm_md.limit_method = "ANGLE"
    bm_md.angle_limit = math.radians(60)
    cut.hide_render = True
    cut.hide_viewport = True
    bo = ob.modifiers.new("bool", "BOOLEAN")
    bo.object = cut
    bo.solver = "EXACT"
    bv = ob.modifiers.new("bevel", "BEVEL")
    bv.width = bevel
    bv.segments = 3
    bv.limit_method = "ANGLE"
    bv.harden_normals = True
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return ob


def spheres_object(name, centers, r, mat):
    """One low-poly sphere template replicated with numpy (bmesh ops on a growing mesh are quadratic)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=r)
    tv = np.array([v.co[:] for v in bm.verts])
    tf = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    nv = len(tv)
    verts = (np.asarray(centers)[:, None, :] + tv[None]).reshape(-1, 3)
    faces = [[i + k * nv for i in f] for k in range(len(centers)) for f in tf]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces)
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    ob = link(bpy.data.objects.new(name, me))
    me.materials.append(mat)
    return ob


def mlcc_list(positions, size):
    """0402 / 0603 / 0805 multilayer ceramic capacitors: body + two tin terminations."""
    L, W, H = size
    bodies, terms = [], []
    for (x, y, z, rz) in positions:
        R = Matrix.Rotation(rz, 3, "Z")
        bodies.append(((x, y, z + H / 2), (L * 0.62, W * 0.98, H * 0.97), rz))
        for sgn in (-1, 1):
            o = R @ Vector((sgn * L * 0.40, 0, 0))
            terms.append(((x + o.x, y + o.y, z + H / 2), (L * 0.2, W, H), rz))
    return bodies, terms


# ----------------------------------------------------------------------------------------------- scene
def build_scene(preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    rng = np.random.default_rng(3)

    pcb_img = np_to_image("pcb_tex", make_pcb_texture())
    die_img = np_to_image("die_floor", make_die_floorplan())

    m_pcb = mat_pcb(pcb_img)
    m_die = mat_silicon("die_silicon", die_img, base_film=430.0, film_amp=70.0)
    m_hbm = mat_silicon("hbm_silicon", None, base_film=320.0, film_amp=50.0, aniso=0.35)
    m_mold = mat_simple("mould_compound", (0.006, 0.006, 0.007), 0.5, noise_bump=0.25)
    m_under = mat_simple("underfill", (0.03, 0.028, 0.03), 0.22, coat=0.6)
    m_sub = mat_simple("substrate_mask", (0.006, 0.010, 0.022), 0.35, coat=0.8, noise_bump=0.1)
    m_lam = mat_simple("laminate_edge", (0.03, 0.028, 0.022), 0.7)
    m_ring = mat_simple("stiffener_nickel", (0.62, 0.62, 0.60), 0.24, metallic=1.0, brushed=True)
    m_gold = mat_simple("gold_plating", (0.93, 0.68, 0.30), 0.14, metallic=1.0, noise_bump=0.05)
    m_tin = mat_simple("tin_termination", (0.70, 0.70, 0.70), 0.28, metallic=1.0, noise_bump=0.2)
    m_capgold = mat_simple("gold_termination", (0.90, 0.64, 0.27), 0.22, metallic=1.0, noise_bump=0.2)
    m_cer = mat_simple("mlcc_ceramic", (0.24, 0.17, 0.10), 0.45, noise_bump=0.15)
    m_ferr = mat_simple("inductor_ferrite", (0.025, 0.025, 0.027), 0.55, noise_bump=0.5)
    m_solder = mat_simple("solder", (0.75, 0.75, 0.74), 0.2, metallic=1.0)

    # ---- PCB
    pcb = boxes_object("pcb", [((0, 0, -0.0008), (0.40, 0.40, 0.0016))], m_pcb, bevel=0)
    # ---- BGA balls (outer rows only, everything inside is hidden)
    half = SUB / 2
    balls = []
    pitch = 0.001
    n = int(SUB / pitch) - 1
    for ring in range(2):
        e = half - 0.0008 - ring * pitch
        for k in range(n - 2 * ring):
            t = -e + k * pitch
            if t > e + 1e-6:
                break
            for (x, y) in ((t, -e), (t, e), (-e, t), (e, t)):
                balls.append((x, y, BALL * 0.5))
    spheres_object("bga_balls", balls, BALL * 0.62, m_solder)
    # ---- substrate: dark build-up laminate with solder-mask top
    sub = boxes_object("substrate", [((0, 0, BALL + SUB_T / 2), (SUB, SUB, SUB_T))], m_sub, bevel=0.00018, segs=3)
    sub.data.materials.append(m_lam)
    for poly in sub.data.polygons:
        if abs(poly.normal.z) < 0.5:
            poly.material_index = 1
    # ---- stiffener / heat-spreader frame
    ring_object("stiffener", RING_OUT, RING_IN, Z_SUB, RING_H, m_ring, bevel=0.0003)
    # thin adhesive line under the frame
    boxes_object("frame_adhesive", [((0, 0, Z_SUB + 0.00003), (RING_OUT + 0.0003, RING_OUT + 0.0003, 0.00006))],
                 m_under, bevel=0.00003)
    # ---- underfill fillet + interposer + mould
    boxes_object("underfill", [((0, 0, Z_SUB + 0.00012), (INT_X + 0.0011, INT_Y + 0.0011, 0.00024))],
                 m_under, bevel=0.00011, segs=4)
    boxes_object("mould", [((0, 0, (Z_INT + Z_TOP - 0.00002) / 2), (INT_X, INT_Y, Z_TOP - 0.00002 - Z_INT))],
                 m_mold, bevel=0.00012, segs=3)
    # ---- die and HBM stacks (silicon slightly proud of the mould)
    boxes_object("die", [((0, 0, Z_SI + SI_T / 2 + 0.00001), (DIE_X, DIE_Y, SI_T))], m_die, bevel=0.00004)
    hbms = []
    for sx in (-1, 1):
        cx = sx * (DIE_X / 2 + DIE_GAP + HBM_X / 2)
        for j in (-1, 0, 1):
            cy = j * (HBM_Y + HBM_GAP)
            hbms.append(((cx, cy, Z_SI + SI_T / 2 + 0.00001), (HBM_X, HBM_Y, SI_T)))
    boxes_object("hbm", hbms, m_hbm, bevel=0.00004)

    # ---- substrate passives: 0402 decoupling caps in the band between interposer and frame
    cap_pos = []
    gold_pads = []
    for sy in (-1, 1):
        for row in range(4):
            y = sy * (INT_Y / 2 + 0.0016 + row * 0.0016)
            if abs(y) > RING_IN / 2 - 0.0009:
                continue
            for k in range(22):
                x = -0.0233 + k * 0.00222 + (0.0011 if row % 2 else 0)
                if abs(x) > RING_IN / 2 - 0.0012:
                    continue
                if rng.random() < 0.33:
                    gold_pads.append(((x - 0.0004, y, Z_SUB + 0.00001), (0.00042, 0.00058, 0.00003)))
                    gold_pads.append(((x + 0.0004, y, Z_SUB + 0.00001), (0.00042, 0.00058, 0.00003)))
                    continue
                cap_pos.append((x, y, Z_SUB, 0.0))
    for sx in (-1, 1):
        for row in range(2):
            x = sx * (INT_X / 2 + 0.0015 + row * 0.0016)
            if abs(x) > RING_IN / 2 - 0.0008:
                continue
            for k in range(15):
                y = -0.0168 + k * 0.0024
                cap_pos.append((x, y, Z_SUB, math.pi / 2))
    bodies, terms = mlcc_list(cap_pos, (0.0010, 0.0005, 0.0005))
    boxes_object("sub_caps_body", bodies, m_cer, bevel=0.00005)
    boxes_object("sub_caps_term", terms, m_capgold, bevel=0.00006)
    # gold pads under every cap (visible as a rim) and the empty footprints
    for (x, y, z, rz) in cap_pos:
        R = Matrix.Rotation(rz, 3, "Z")
        for sgn in (-1, 1):
            o = R @ Vector((sgn * 0.00042, 0, 0))
            sz = (0.00034, 0.00062, 0.00002) if rz == 0 else (0.00034, 0.00062, 0.00002)
            gold_pads.append(((x + o.x, y + o.y, z + 0.00001), sz, rz))
    # gold land row along the inner edge of the frame (test / probe lands)
    for k in range(40):
        t = -0.0245 + k * 0.00125
        for sy in (-1, 1):
            gold_pads.append(((t, sy * (RING_IN / 2 - 0.0004), Z_SUB + 0.00001), (0.0006, 0.0003, 0.00002)))
    boxes_object("gold_pads", gold_pads, m_gold, bevel=0.00001, segs=1)

    # ---- board-level power delivery around the package
    ind = []
    big_caps = []
    small_caps = []
    for sx in (-1, 1):
        for j in range(5):
            y = -0.026 + j * 0.0125
            ind.append(((sx * 0.044, y, 0.0022), (0.0085, 0.0085, 0.0044)))
            for q in range(3):
                big_caps.append((sx * 0.0368, y - 0.0035 + q * 0.0035, 0.0, math.pi / 2))
    for sy in (-1, 1):
        for k in range(16):
            x = -0.03 + k * 0.004
            small_caps.append((x, sy * 0.0365, 0.0, 0.0))
            if k % 2 == 0:
                big_caps.append((x + 0.002, sy * 0.0405, 0.0, 0.0))
    boxes_object("inductors", ind, m_ferr, bevel=0.0004, segs=3)
    # inductor terminations (tin)
    it = []
    for (c, s) in ind:
        for sgn in (-1, 1):
            it.append(((c[0] + sgn * s[0] * 0.38, c[1], 0.0002), (s[0] * 0.25, s[1] * 0.9, 0.0004)))
    boxes_object("inductor_terms", it, m_tin, bevel=0.0001)
    b2, t2 = mlcc_list(big_caps, (0.0020, 0.00125, 0.00125))
    boxes_object("board_caps_body", b2, m_cer, bevel=0.00012, segs=3)
    boxes_object("board_caps_term", t2, m_tin, bevel=0.00012, segs=3)
    b3, t3 = mlcc_list(small_caps, (0.0010, 0.0005, 0.0005))
    boxes_object("board_caps2_body", b3, m_cer, bevel=0.00005)
    boxes_object("board_caps2_term", t3, m_tin, bevel=0.00006)

    # ---- lighting: cool azure/cyan key, magenta rim, warm amber kicker, plus reflection cards
    def area(name, loc, target, size, color, energy, spread=180.0, size_y=None):
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape = "RECTANGLE"
        ld.size = size
        ld.size_y = size_y or size
        ld.color = color
        ld.energy = energy
        ld.spread = math.radians(spread)
        ob = link(bpy.data.objects.new(name, ld))
        ob.location = loc
        d = Vector(target) - Vector(loc)
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return ob

    key_col = tuple(0.55 * a + 0.45 * c for a, c in zip(AZURE, CYAN))
    area("key_azure", (-0.16, -0.20, 0.26), (0, 0, 0), 0.22, key_col, 5.0, size_y=0.12)
    area("rim_magenta", (0.22, 0.20, 0.07), (0, 0, 0.002), 0.18, MAGENTA, 0.7, size_y=0.05)
    area("kick_amber", (-0.25, 0.10, 0.05), (0, 0, 0.002), 0.10, AMBER, 5.0, size_y=0.04)
    area("fill_warm", (0.10, -0.28, 0.20), (0, 0, 0), 0.30, (1.0, 0.92, 0.82), 0.25)

    # reflection cards (camera-invisible): the die's mirror picks up these gradients
    def card(name, loc, target, w, h, mat):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        ob = link(bpy.data.objects.new(name, me))
        ob.scale = (w, h, 1)
        ob.location = loc
        d = Vector(target) - Vector(loc)
        ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        me.materials.append(mat)
        ob.visible_camera = False
        ob.visible_diffuse = False
        ob.visible_shadow = False
        return ob

    card("card_far", (0.06, 0.30, 0.17), (0, 0, 0), 0.55, 0.05,
         mat_emit_card("card_far_m", tuple(c * 1.0 for c in CYAN), MAGENTA, 0.9))
    card("card_strip", (-0.02, 0.16, 0.24), (0, 0, 0), 0.30, 0.012,
         mat_emit_card("card_strip_m", (0.85, 0.95, 1.0), CYAN, 2.5))
    card("card_side", (-0.30, 0.02, 0.12), (0, 0, 0), 0.30, 0.12,
         mat_emit_card("card_side_m", AMBER, tuple(0.6 * a for a in AMBER), 0.4))

    # ---- world: near black with a cold lift, mist for atmospheric depth
    w = bpy.data.worlds.new("world")
    scn.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.0010, 0.0016, 0.0032, 1)
    bg.inputs[1].default_value = 1.0
    w.mist_settings.start = 0.14
    w.mist_settings.depth = 0.30
    w.mist_settings.falloff = "QUADRATIC"

    # ---- camera rig: everything a function of frame with period 300
    tgt = link(bpy.data.objects.new("cam_target", None))
    frame_driver(tgt, "location", f"0.004*sin(2*pi*frame/{PERIOD})", 0)
    frame_driver(tgt, "location", f"0.002*cos(2*pi*frame/{PERIOD})", 1)
    tgt.location[2] = Z_TOP
    cam_d = bpy.data.cameras.new("macro100")
    cam_d.lens = 100.0
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.005
    cam_d.clip_end = 5.0
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = 7.1
    cam_d.dof.aperture_blades = 9
    cam_d.dof.aperture_rotation = math.radians(12)
    cam = link(bpy.data.objects.new("camera", cam_d))
    scn.camera = cam
    # orbit: azimuth sways +-15 deg, elevation and distance breathe a quarter cycle out of phase
    az = f"(-1.95+0.26*sin(2*pi*frame/{PERIOD}))"
    el = f"(0.50+0.07*cos(2*pi*frame/{PERIOD}))"
    rr = f"(0.175-0.010*sin(2*pi*frame/{PERIOD}+0.7))"
    frame_driver(cam, "location", f"{rr}*cos({el})*cos({az})", 0)
    frame_driver(cam, "location", f"{rr}*cos({el})*sin({az})", 1)
    frame_driver(cam, "location", f"{rr}*sin({el})+{Z_TOP}", 2)
    tc = cam.constraints.new("TRACK_TO")
    tc.target = tgt
    tc.track_axis = "TRACK_NEGATIVE_Z"
    tc.up_axis = "UP_Y"
    # focus glides across the die: from the near HBM column, over the die, to the far corner and back
    foc = link(bpy.data.objects.new("focus", None))
    frame_driver(foc, "location", f"0.011*sin(2*pi*frame/{PERIOD}-0.9)", 0)
    frame_driver(foc, "location", f"0.010*sin(2*pi*frame/{PERIOD}-0.9)", 1)
    foc.location[2] = Z_TOP
    cam_d.dof.focus_object = foc
    return scn


def setup_render(scn, args):
    w, h = (int(x) for x in args.res.lower().split("x"))
    r = scn.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = w, h
    r.resolution_percentage = 100
    r.fps = 30
    scn.frame_start, scn.frame_end = 1, PERIOD
    r.use_persistent_data = True
    r.use_motion_blur = not args.preview
    r.motion_blur_shutter = 0.5
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    r.film_transparent = False
    c = scn.cycles
    c.device = "CPU"
    c.samples = args.samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.05
    c.adaptive_min_samples = 8
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    c.denoising_quality = "BALANCED"
    c.max_bounces = 3
    c.diffuse_bounces = 1
    c.glossy_bounces = 2
    c.transmission_bounces = 0
    c.transparent_max_bounces = 4
    c.volume_bounces = 0
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 3.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.use_animated_seed = True
    c.seed = 17
    c.use_light_tree = False  # only 4 lights; emissive meshes are not sampled
    c.texture_limit_render = "OFF"
    vs = scn.view_settings
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = 0.0
    scn.view_layers[0].use_pass_mist = True
    setup_compositor(scn)


def setup_compositor(scn):
    """Gentle grade + lens: mist haze, slight chromatic aberration, soft vignette."""
    try:
        ng = bpy.data.node_groups.new("grade", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        N = ng.nodes.new
        L = ng.links.new
        rl = N("CompositorNodeRLayers")
        out = N("NodeGroupOutput")
        # atmospheric haze from mist (very cool, very low)
        haze = N("ShaderNodeMix"); haze.data_type = "RGBA"; haze.blend_type = "SCREEN"
        mf = N("ShaderNodeMath"); mf.operation = "MULTIPLY"; mf.inputs[1].default_value = 0.12
        L(rl.outputs["Mist"], mf.inputs[0])
        L(mf.outputs[0], haze.inputs[0])
        L(rl.outputs["Image"], haze.inputs[6])
        haze.inputs[7].default_value = (0.010, 0.020, 0.040, 1)
        # lens: tiny dispersion
        lens = N("CompositorNodeLensdist")
        lens.inputs["Distortion"].default_value = 0.0
        lens.inputs["Dispersion"].default_value = 0.012
        lens.inputs["Fit"].default_value = False
        L(haze.outputs[2], lens.inputs["Image"])
        # vignette from normalised image coordinates (resolution independent, no blur pass)
        ic = N("CompositorNodeImageCoordinates")
        L(rl.outputs["Image"], ic.inputs[0])
        vl = N("ShaderNodeVectorMath"); vl.operation = "LENGTH"
        L(ic.outputs["Normalized"], vl.inputs[0])
        v1 = N("ShaderNodeMath"); v1.operation = "MULTIPLY_ADD"
        v1.inputs[1].default_value = 1.1; v1.inputs[2].default_value = -0.6; v1.use_clamp = True
        L(vl.outputs["Value"], v1.inputs[0])
        v2 = N("ShaderNodeMath"); v2.operation = "POWER"; v2.inputs[1].default_value = 1.8
        L(v1.outputs[0], v2.inputs[0])
        vig = N("ShaderNodeMath"); vig.operation = "MULTIPLY_ADD"
        vig.inputs[1].default_value = -0.38
        vig.inputs[2].default_value = 1.0
        L(v2.outputs[0], vig.inputs[0])
        mul = N("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
        mul.inputs[0].default_value = 1.0
        L(lens.outputs[0], mul.inputs[6])
        vc = N("CompositorNodeCombineColor")
        for i in range(3):
            L(vig.outputs[0], vc.inputs[i])
        L(vc.outputs[0], mul.inputs[7])
        # gentle grade: cool shadows, warm highlights
        cb = N("CompositorNodeColorBalance")
        cb.inputs["Factor"].default_value = 1.0
        cb.inputs[4].default_value = (0.985, 0.995, 1.02, 1)   # lift
        cb.inputs[6].default_value = (1.0, 1.0, 1.0, 1)        # gamma
        cb.inputs[8].default_value = (1.03, 1.0, 0.975, 1)     # gain
        L(mul.outputs[2], cb.inputs["Image"])
        L(cb.outputs[0], out.inputs[0])
        scn.compositing_node_group = ng
        scn.render.use_compositing = True
    except Exception as e:  # never fail a render on compositor API drift
        print("compositor setup skipped:", e)


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    scn = build_scene(args.preview)
    setup_render(scn, args)
    import time
    for f in range(args.start, args.end + 1):
        t0 = time.time()
        scn.frame_set(f)
        scn.render.filepath = os.path.join(os.path.abspath(args.out), f"frame_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} rendered in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
