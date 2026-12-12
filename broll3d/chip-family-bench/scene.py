"""chip-family-bench: CPU, GPU module, TPU-style board and phone SoC (NPU) on a black anodised optical bench.

python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]

Everything is built from nothing in metres at real scale. The bench is a black anodised aluminium breadboard with
M6 holes on a 25 mm grid. Left to right: a desktop CPU (40 mm, nickel heat spreader with notches), a GPU module
(110 x 76 mm board, bare die + six HBM stacks inside a stiffener), a TPU-style accelerator card (lidded package,
two memory packages, gold edge fingers) and a phone logic-board fragment with a flip-chip SoC whose die carries the
NPU. Camera: 100 mm macro on a slider, f/5.6, sliding laterally on a cosine (period 300 frames = 10 s @ 30 fps) so
frame 301 == frame 1; focus racks to whichever package is under the centre of frame.
"""
import argparse
import math
import os
import sys
import time

import numpy as np

import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PERIOD = 300

# camera / slider
SLIDE_A = 0.100          # slider half travel (m)
CAM_DIST = 0.46
CAM_EL = math.radians(30.0)
AIM_Y = 0.004
AIM_Z = 0.004
FSTOP = 5.6


def parse_args():
    argv = sys.argv[1:]
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int, default=1)
    p.add_argument("--res", default="1920x1080")
    p.add_argument("--samples", type=int, default=128)
    p.add_argument("--preview", action="store_true")
    return p.parse_args(argv)


def srgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


CYAN = srgb("#22D3EE")
AZURE = srgb("#3B82F6")
MAGENTA = srgb("#D946EF")
AMBER = srgb("#F59E0B")
GOLD = srgb("#D9B13B")
WARM = (1.0, 0.90, 0.78)

# chip placements: (x, y, yaw_deg, top_z)  -- y is depth (away from camera)
CHIPS = {
    "cpu": (-0.142, 0.016, 9.0, 0.0047),
    "gpu": (-0.030, -0.006, -3.5, 0.0040),
    "tpu": (0.080, 0.014, 11.0, 0.0046),
    "npu": (0.148, -0.010, -16.0, 0.0022),
}


def cam_x(f):
    return -SLIDE_A * math.cos(2 * math.pi * f / PERIOD)


# ----------------------------------------------------------------------------------------------- textures
def offset_polyline(pts, d):
    pts = np.asarray(pts, float)
    out = []
    n = len(pts)
    for i in range(n):
        if i == 0 or i == n - 1:
            t = pts[1] - pts[0] if i == 0 else pts[-1] - pts[-2]
            t = t / np.linalg.norm(t)
            out.append(pts[i] + np.array([-t[1], t[0]]) * d)
        else:
            t0 = pts[i] - pts[i - 1]; t0 /= np.linalg.norm(t0)
            t1 = pts[i + 1] - pts[i]; t1 /= np.linalg.norm(t1)
            n0 = np.array([-t0[1], t0[0]]); n1 = np.array([-t1[1], t1[0]])
            m = n0 + n1
            m /= np.linalg.norm(m)
            out.append(pts[i] + m * d / max(0.3, float(np.dot(m, n0))))
    return np.array(out)


def make_board_tex(name, seed, W, H, ppmm, keepouts=(), gold_rects=(), gold_rings=(), nbus=40):
    """Board artwork in mm around the board centre. R = copper under mask (0..1, -1 = drilled hole),
    G = random per trace, A = exposed gold (ENIG)."""
    from PIL import Image, ImageDraw
    rng = np.random.default_rng(seed)
    Wm, Hm = W * 1000.0, H * 1000.0
    rx, ry = int(Wm * ppmm), int(Hm * ppmm)

    def px(p):
        return ((p[0] + Wm / 2) * ppmm, (Hm / 2 - p[1]) * ppmm)

    mask = Image.new("F", (rx, ry), 0.0)
    rnd = Image.new("F", (rx, ry), 0.0)
    gold = Image.new("F", (rx, ry), 0.0)
    dm, dr, dg = ImageDraw.Draw(mask), ImageDraw.Draw(rnd), ImageDraw.Draw(gold)

    def circ(d, c, r, fill):
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=fill)

    # copper pours (planes) under the mask: soft large shapes
    for _ in range(6):
        c = rng.uniform([-Wm / 2, -Hm / 2], [Wm / 2, Hm / 2])
        s = rng.uniform(6, 18, 2)
        a, b = px(c - s), px(c + s)
        dm.rectangle([min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])], fill=0.28)
    # buses of parallel traces with one 45-degree jog
    for _ in range(nbus):
        n = int(rng.integers(3, 12))
        pitch = float(rng.choice([0.25, 0.3, 0.4]))
        width = pitch * 0.5
        start = rng.uniform([-Wm / 2, -Hm / 2], [Wm / 2, Hm / 2])
        ang = float(rng.integers(0, 4)) * math.pi / 2
        turn = float(rng.choice([-1, 1])) * math.pi / 4
        l1, l2, l3 = rng.uniform(3, 14), rng.uniform(2, 7), rng.uniform(3, 16)
        d0 = np.array([math.cos(ang), math.sin(ang)])
        d1 = np.array([math.cos(ang + turn), math.sin(ang + turn)])
        p0 = start; p1 = p0 + d0 * l1; p2 = p1 + d1 * l2; p3 = p2 + d0 * l3
        cl = [p0, p1, p2, p3]
        rid = float(rng.random())
        w = max(1, int(round(width * ppmm)))
        for i in range(n):
            poly = offset_polyline(cl, (i - (n - 1) / 2) * pitch)
            pts = [px(p) for p in poly]
            dm.line(pts, fill=1.0, width=w, joint="curve")
            dr.line(pts, fill=(rid + 0.17 * i) % 1.0, width=w + 2)
            for e in (pts[0], pts[-1]):
                circ(dm, e, 0.30 * ppmm, 1.0)
    # stitching vias
    for _ in range(int(Wm * Hm / 40)):
        c = px(rng.uniform([-Wm / 2, -Hm / 2], [Wm / 2, Hm / 2]))
        circ(dm, c, 0.25 * ppmm, 0.85)
    for (cx, cy, hw, hh) in keepouts:
        a, b = px((cx - hw, cy + hh)), px((cx + hw, cy - hh))
        dm.rectangle([a[0], a[1], b[0], b[1]], fill=0.12)
    for (cx, cy, w_, h_) in gold_rects:
        a, b = px((cx - w_ / 2, cy + h_ / 2)), px((cx + w_ / 2, cy - h_ / 2))
        dg.rectangle([a[0], a[1], b[0], b[1]], fill=1.0)
    for (cx, cy, ro, ri) in gold_rings:
        c = px((cx, cy))
        circ(dg, c, ro * ppmm, 1.0)
        circ(dg, c, ri * ppmm, 0.0)
        circ(dm, c, ri * ppmm, -1.0)
    arr = np.stack([np.asarray(i, dtype=np.float32) for i in (mask, rnd, rnd, gold)], axis=-1)
    try:
        prev = (np.clip(arr[..., [0, 1, 3]], 0, 1) * 255).astype(np.uint8)
        Image.fromarray(prev).save(os.path.join(HERE, f"tex_{name}.png"))
    except Exception:
        pass
    return np.flipud(arr)


def make_die_floorplan(seed, w, h, cols, rows, npu_block=None):
    """Die backside floorplan, used as thin-film / roughness variation (not visible as text)."""
    rng = np.random.default_rng(seed)
    a = np.full((h, w), 0.5, np.float32)
    for i in range(cols):
        for j in range(rows):
            x0 = int(w * (0.05 + 0.90 * i / cols)) + 2
            x1 = int(w * (0.05 + 0.90 * (i + 1) / cols)) - 2
            y0 = int(h * (0.05 + 0.90 * j / rows)) + 2
            y1 = int(h * (0.05 + 0.90 * (j + 1) / rows)) - 2
            a[y0:y1, x0:x1] = 0.35 + 0.3 * rng.random()
    if npu_block is not None:  # one large regular array (the NPU MAC array) on the SoC die
        x0, y0, x1, y1 = (int(v) for v in (npu_block[0] * w, npu_block[1] * h, npu_block[2] * w, npu_block[3] * h))
        a[y0:y1, x0:x1] = 0.2
        for k in range(x0, x1, 6):
            a[y0:y1, k:k + 2] = 0.32
        for k in range(y0, y1, 6):
            a[k:k + 2, x0:x1] = 0.32
    m = max(4, w // 60)
    a[:m, :] = a[-m:, :] = 0.9
    a[:, :m] = a[:, -m:] = 0.9
    return np.flipud(np.clip(a, 0, 1))


def np_to_image(name, arr):
    h, w = arr.shape[:2]
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr, np.ones_like(arr)], -1)
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    img.pack()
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

    def mix(self, fac, a, b, blend="MIX"):
        m = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for sock, v in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, tuple):
                sock.default_value = (*v[:3], 1.0)
            else:
                self.l(v, sock)
        return m.outputs[2]

    def smooth(self, x, a, b):
        mr = self.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        mr.inputs[1].default_value = a
        mr.inputs[2].default_value = b
        self.l(x, mr.inputs[0])
        return mr.outputs[0]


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


def frame_driver(owner, path, expr, index=-1):
    fc = owner.driver_add(path, index) if index >= 0 else owner.driver_add(path)
    fc.driver.type = "SCRIPTED"
    fc.driver.expression = expr
    return fc


# ----------------------------------------------------------------------------------------------- materials
def mat_bench():
    """Black hard-anodised aluminium breadboard: M6 holes on a 25 mm grid with machined chamfers, fine
    directional grain, handling smudges, dust, a few hairline scratches."""
    m = new_mat("bench_anodised")
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    pitch = 0.025
    fx = nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", nb.math("ADD", sep.outputs[0], 0.0125), pitch)), 0.5)
    fy = nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", nb.math("ADD", sep.outputs[1], 0.0125), pitch)), 0.5)
    d = nb.math("MULTIPLY", nb.math("SQRT", nb.math("ADD", nb.math("MULTIPLY", fx, fx), nb.math("MULTIPLY", fy, fy))), pitch)
    hole = nb.math("SUBTRACT", 1.0, nb.smooth(d, 0.00255, 0.00275))          # 1 inside the bore
    chamf = nb.math("SUBTRACT", nb.smooth(d, 0.00255, 0.00275), nb.smooth(d, 0.0031, 0.0033))  # chamfer ring
    # thread hint inside the bore: rings by depth are not possible on a flat; use a darker, rougher disc
    grain_map = nb.n("ShaderNodeMapping")
    grain_map.inputs["Scale"].default_value = (1.0, 140.0, 1.0)
    nb.l(tc.outputs["Object"], grain_map.inputs[0])
    grain = nb.n("ShaderNodeTexNoise", i_Scale=260.0, i_Detail=6.0, i_Roughness=0.65)
    nb.l(grain_map.outputs[0], grain.inputs["Vector"])
    smudge = nb.n("ShaderNodeTexNoise", i_Scale=9.0, i_Detail=4.0, i_Roughness=0.6)
    nb.l(tc.outputs["Object"], smudge.inputs["Vector"])
    smr = nb.smooth(smudge.outputs["Fac"], 0.48, 0.70)
    # dust specks
    vor = nb.n("ShaderNodeTexVoronoi", i_Scale=700.0)
    nb.l(tc.outputs["Object"], vor.inputs["Vector"])
    dn = nb.n("ShaderNodeTexNoise", i_Scale=40.0, i_Detail=2.0)
    nb.l(tc.outputs["Object"], dn.inputs["Vector"])
    speck = nb.math("MULTIPLY", nb.math("LESS_THAN", vor.outputs["Distance"], 0.05),
                    nb.math("GREATER_THAN", dn.outputs["Fac"], 0.56))
    # hairline scratches: very thin distorted wave bands
    sc = nb.n("ShaderNodeTexWave", wave_type="BANDS", i_Scale=6.0, i_Distortion=18.0, i_Detail=3.0)
    nb.l(tc.outputs["Object"], sc.inputs["Vector"])
    scr = nb.math("MULTIPLY", nb.math("GREATER_THAN", sc.outputs["Fac"], 0.997),
                  nb.math("GREATER_THAN", smudge.outputs["Fac"], 0.5))

    base = (0.007, 0.007, 0.009)
    col = nb.mix(nb.math("MULTIPLY", grain.outputs["Fac"], 0.5), base, (0.012, 0.012, 0.015))
    col = nb.mix(chamf, col, (0.025, 0.025, 0.028))
    col = nb.mix(hole, col, (0.002, 0.002, 0.002))
    col = nb.mix(speck, col, (0.16, 0.16, 0.17))
    p = principled(nb, Metallic=0.15, Roughness=0.6, Anisotropic=0.5, IOR=1.5)
    nb.l(col, p.inputs["Base Color"])
    rough = nb.math("MULTIPLY_ADD", grain.outputs["Fac"], 0.14, 0.50)
    rough = nb.math("SUBTRACT", rough, nb.math("MULTIPLY", smr, 0.10))
    rough = nb.math("ADD", rough, nb.math("MULTIPLY", speck, 0.4))
    rough = nb.math("SUBTRACT", rough, nb.math("MULTIPLY", chamf, 0.12))
    rough = nb.math("ADD", rough, nb.math("MULTIPLY", hole, 0.45))
    nb.l(rough, p.inputs["Roughness"])
    nb.l(nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, hole), 0.15), p.inputs["Metallic"])
    tan = nb.n("ShaderNodeTangent", direction_type="RADIAL", axis="Y")
    nb.l(tan.outputs[0], p.inputs["Tangent"])
    h = nb.math("ADD", nb.math("MULTIPLY", nb.smooth(d, 0.0025, 0.0032), 1.0),
                nb.math("MULTIPLY", grain.outputs["Fac"], 0.02))
    bump = nb.n("ShaderNodeBump", i_Strength=1.0, i_Distance=0.0004)
    nb.l(h, bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])
    return m


def mat_board(name, img, W, H, mask_col, trace_col, coat=1.0, matte=0.38):
    m = new_mat(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    sep = nb.n("ShaderNodeSeparateXYZ")
    nb.l(tc.outputs["Object"], sep.inputs[0])
    comb = nb.n("ShaderNodeCombineXYZ")
    nb.l(nb.math("ADD", nb.math("DIVIDE", sep.outputs[0], W), 0.5), comb.inputs[0])
    nb.l(nb.math("ADD", nb.math("DIVIDE", sep.outputs[1], H), 0.5), comb.inputs[1])
    tex = nb.n("ShaderNodeTexImage", image=img, interpolation="Linear", extension="EXTEND")
    nb.l(comb.outputs[0], tex.inputs[0])
    sp = nb.n("ShaderNodeSeparateColor")
    nb.l(tex.outputs["Color"], sp.inputs[0])
    trace = nb.math("MAXIMUM", sp.outputs[0], 0.0)
    hole = nb.math("LESS_THAN", sp.outputs[0], -0.5)
    goldm = nb.math("MINIMUM", tex.outputs["Alpha"], 1.0)
    noise = nb.n("ShaderNodeTexNoise", i_Scale=50.0, i_Detail=5.0, i_Roughness=0.55)
    nb.l(tc.outputs["Object"], noise.inputs["Vector"])
    col = nb.mix(trace, mask_col, trace_col)
    col = nb.mix(nb.math("MULTIPLY_ADD", noise.outputs["Fac"], 0.5, -0.1), col,
                 tuple(c * 0.75 for c in mask_col))
    vor = nb.n("ShaderNodeTexVoronoi", i_Scale=1100.0)
    nb.l(tc.outputs["Object"], vor.inputs["Vector"])
    speck = nb.math("MULTIPLY", nb.math("LESS_THAN", vor.outputs["Distance"], 0.04),
                    nb.math("GREATER_THAN", noise.outputs["Fac"], 0.57))
    col = nb.mix(speck, col, (0.15, 0.15, 0.16))
    col = nb.mix(goldm, col, (0.93, 0.70, 0.33))
    col = nb.mix(hole, col, (0.0, 0.0, 0.0))
    p = principled(nb, Roughness=matte, IOR=1.5)
    nb.l(col, p.inputs["Base Color"])
    nb.l(goldm, p.inputs["Metallic"])
    nb.l(nb.math("MULTIPLY_ADD", goldm, -0.22, nb.math("MULTIPLY_ADD", speck, 0.4, matte)), p.inputs["Roughness"])
    nb.l(nb.math("MULTIPLY", nb.math("SUBTRACT", 1.0, goldm), coat), p.inputs["Coat Weight"])
    nb.l(nb.math("MULTIPLY_ADD", noise.outputs["Fac"], 0.12, 0.08), p.inputs["Coat Roughness"])
    bump = nb.n("ShaderNodeBump", i_Strength=0.35, i_Distance=0.00003)
    nb.l(nb.math("ADD", trace, nb.math("MULTIPLY", noise.outputs["Fac"], 0.15)), bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])
    return m


def mat_silicon(name, floor_img=None, base_film=380.0, film_amp=90.0, aniso=0.5, wafer_off=(0.09, -0.05)):
    m = new_mat(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    p = principled(nb, Base_Color=(0.40, 0.42, 0.46, 1), Metallic=1.0, Roughness=0.07, Anisotropic=aniso)
    p.inputs["Thin Film IOR"].default_value = 1.46
    noise = nb.n("ShaderNodeTexNoise", i_Scale=0.7, i_Detail=2.0)
    nb.l(tc.outputs["Generated"], noise.inputs["Vector"])
    film = nb.math("MULTIPLY_ADD", noise.outputs["Fac"], film_amp * 2.0, base_film - film_amp)
    rough_f = nb.math("ADD", 0.0, 0.07)
    if floor_img is not None:
        fi = nb.n("ShaderNodeTexImage", image=floor_img, interpolation="Linear", extension="EXTEND")
        nb.l(tc.outputs["Generated"], fi.inputs[0])
        film = nb.math("MULTIPLY_ADD", fi.outputs["Color"], 40.0, nb.math("SUBTRACT", film, 20.0))
        rough_f = nb.math("MULTIPLY_ADD", fi.outputs["Color"], 0.05, 0.045)
    nb.l(film, p.inputs["Thin Film Thickness"])
    sm = nb.n("ShaderNodeTexNoise", i_Scale=6.0, i_Detail=5.0, i_Roughness=0.6)
    nb.l(tc.outputs["Generated"], sm.inputs["Vector"])
    smr = nb.n("ShaderNodeMapRange")
    smr.inputs[1].default_value = 0.55
    smr.inputs[2].default_value = 0.75
    smr.inputs[3].default_value = 0.0
    smr.inputs[4].default_value = 0.10
    nb.l(sm.outputs["Fac"], smr.inputs[0])
    nb.l(nb.math("ADD", rough_f, smr.outputs[0]), p.inputs["Roughness"])
    tan = nb.n("ShaderNodeTangent", direction_type="RADIAL", axis="Z")
    nb.l(tan.outputs[0], p.inputs["Tangent"])
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (wafer_off[0], wafer_off[1], 0.0)
    nb.l(tc.outputs["Object"], mp.inputs[0])
    wave = nb.n("ShaderNodeTexWave", wave_type="RINGS", i_Scale=2500.0, i_Distortion=1.5, i_Detail=2.0)
    nb.l(mp.outputs[0], wave.inputs["Vector"])
    bump = nb.n("ShaderNodeBump", i_Strength=0.02, i_Distance=0.000002)
    nb.l(wave.outputs["Fac"], bump.inputs["Height"])
    nb.l(bump.outputs[0], p.inputs["Normal"])
    return m


def mat_simple(name, color, rough, metallic=0.0, coat=0.0, noise_bump=0.0, aniso=0.0, brushed=False,
               smudges=0.0, scale=1.0):
    m = new_mat(name)
    nb = NB(m)
    p = principled(nb, Base_Color=(*color, 1), Roughness=rough, Metallic=metallic, Coat_Weight=coat,
                   Anisotropic=aniso)
    tc = nb.n("ShaderNodeTexCoord")
    rough_s = None
    h = None
    if noise_bump > 0:
        nz = nb.n("ShaderNodeTexNoise", i_Scale=3000.0 * scale, i_Detail=3.0)
        nb.l(tc.outputs["Object"], nz.inputs["Vector"])
        h = nb.math("MULTIPLY", nz.outputs["Fac"], noise_bump)
        rough_s = nb.math("MULTIPLY_ADD", nz.outputs["Fac"], rough * 0.4, rough * 0.8)
    if brushed:
        mp = nb.n("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0, 60.0, 1.0)
        nb.l(tc.outputs["Object"], mp.inputs[0])
        nz = nb.n("ShaderNodeTexNoise", i_Scale=900.0, i_Detail=8.0, i_Roughness=0.7)
        nb.l(mp.outputs[0], nz.inputs["Vector"])
        rr = nb.math("MULTIPLY_ADD", nz.outputs["Fac"], 0.16, rough - 0.07)
        sc = nb.n("ShaderNodeTexWave", wave_type="BANDS", i_Scale=3.0, i_Distortion=25.0, i_Detail=4.0)
        nb.l(tc.outputs["Object"], sc.inputs["Vector"])
        scr = nb.math("GREATER_THAN", sc.outputs["Fac"], 0.985)
        rough_s = nb.math("MULTIPLY_ADD", scr, 0.12, rr)
        h = nb.math("MULTIPLY", nb.math("ADD", nz.outputs["Fac"], scr), 0.05)
        tan = nb.n("ShaderNodeTangent", direction_type="RADIAL", axis="Y")
        nb.l(tan.outputs[0], p.inputs["Tangent"])
    if smudges > 0:
        sm = nb.n("ShaderNodeTexNoise", i_Scale=180.0, i_Detail=5.0, i_Roughness=0.62)
        nb.l(tc.outputs["Object"], sm.inputs["Vector"])
        smr = nb.n("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        smr.inputs[1].default_value = 0.52
        smr.inputs[2].default_value = 0.72
        smr.inputs[3].default_value = 0.0
        smr.inputs[4].default_value = smudges
        nb.l(sm.outputs["Fac"], smr.inputs[0])
        base_r = rough_s if rough_s is not None else nb.math("ADD", 0.0, rough)
        rough_s = nb.math("ADD", base_r, smr.outputs[0])
    if rough_s is not None:
        nb.l(rough_s, p.inputs["Roughness"])
    if h is not None:
        b = nb.n("ShaderNodeBump", i_Strength=1.0, i_Distance=0.00001)
        nb.l(h, b.inputs["Height"])
        nb.l(b.outputs[0], p.inputs["Normal"])
    return m


def mat_lapped_nickel(name, rough=0.16):
    """Nickel-plated copper heat spreader / lid: lapped swirl texture, fingerprint smudges, edge wear."""
    m = new_mat(name)
    nb = NB(m)
    tc = nb.n("ShaderNodeTexCoord")
    p = principled(nb, Base_Color=(0.66, 0.64, 0.60, 1), Metallic=1.0, Roughness=rough, Anisotropic=0.35)
    # lapping arcs
    mp = nb.n("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (0.05, 0.03, 0.0)
    nb.l(tc.outputs["Object"], mp.inputs[0])
    wave = nb.n("ShaderNodeTexWave", wave_type="RINGS", i_Scale=700.0, i_Distortion=4.0, i_Detail=4.0,
                i_Detail_Roughness=0.7)
    nb.l(mp.outputs[0], wave.inputs["Vector"])
    tan = nb.n("ShaderNodeTangent", direction_type="RADIAL", axis="Z")
    nb.l(tan.outputs[0], p.inputs["Tangent"])
    sm = nb.n("ShaderNodeTexNoise", i_Scale=160.0, i_Detail=6.0, i_Roughness=0.62)
    nb.l(tc.outputs["Object"], sm.inputs["Vector"])
    smr = nb.smooth(sm.outputs["Fac"], 0.5, 0.72)
    fine = nb.n("ShaderNodeTexNoise", i_Scale=6000.0, i_Detail=2.0)
    nb.l(tc.outputs["Object"], fine.inputs["Vector"])
    r = nb.math("ADD", rough, nb.math("MULTIPLY", smr, 0.07))
    r = nb.math("ADD", r, nb.math("MULTIPLY", wave.outputs["Fac"], 0.05))
    nb.l(r, p.inputs["Roughness"])
    col = nb.mix(smr, (0.66, 0.64, 0.60), (0.58, 0.56, 0.53))
    nb.l(col, p.inputs["Base Color"])
    b = nb.n("ShaderNodeBump", i_Strength=1.0, i_Distance=0.000004)
    nb.l(nb.math("ADD", nb.math("MULTIPLY", wave.outputs["Fac"], 0.3), fine.outputs["Fac"]), b.inputs["Height"])
    nb.l(b.outputs[0], p.inputs["Normal"])
    return m


def mat_emit_card(name, c0, c1, strength):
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
    e1 = nb.math("MINIMUM", nb.math("MULTIPLY", nb.math("MULTIPLY", sep.outputs[1],
                                                        nb.math("SUBTRACT", 1.0, sep.outputs[1])), 6.0), 1.0)
    e2 = nb.math("MINIMUM", nb.math("MULTIPLY", nb.math("MULTIPLY", sep.outputs[0],
                                                        nb.math("SUBTRACT", 1.0, sep.outputs[0])), 8.0), 1.0)
    em = nb.n("ShaderNodeEmission")
    nb.l(ramp.outputs[0], em.inputs[0])
    nb.l(nb.math("MULTIPLY", nb.math("MULTIPLY", e1, e2), strength), em.inputs[1])
    nb.l(em.outputs[0], nb.out.inputs["Surface"])
    return m


# ----------------------------------------------------------------------------------------------- geometry
def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def boxes_object(name, boxes, mat, bevel=0.0001, segs=2, smooth=True, parent=None):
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
    if parent is not None:
        ob.parent = parent
    return ob


def cutter(name, boxes, parent=None, round_r=0.0):
    ob = boxes_object(name, boxes, bpy.data.materials[0], bevel=0, parent=parent)
    if round_r > 0:
        md = ob.modifiers.new("b", "BEVEL")
        md.width = round_r
        md.segments = 6
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(60)
    ob.hide_render = True
    ob.hide_viewport = True
    return ob


def boolean_cut(ob, cut, bevel=0.0002, segs=3):
    # keep cut before the bevel in the stack
    for md in list(ob.modifiers):
        ob.modifiers.remove(md)
    bo = ob.modifiers.new("bool", "BOOLEAN")
    bo.object = cut
    bo.solver = "EXACT"
    if bevel > 0:
        bv = ob.modifiers.new("bevel", "BEVEL")
        bv.width = bevel
        bv.segments = segs
        bv.limit_method = "ANGLE"
        bv.harden_normals = True
    return ob


def spheres_object(name, centers, r, mat, parent=None):
    """Many small spheres in one mesh: one template sphere, tiled with numpy (fast for thousands of balls)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=r)
    tv = np.array([v.co[:] for v in bm.verts])
    tf = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    C = np.asarray(centers, float)
    nv = len(tv)
    verts = (C[:, None, :] + tv[None, :, :]).reshape(-1, 3)
    faces = [[i + k * nv for i in f] for k in range(len(C)) for f in tf]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces)
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    ob = link(bpy.data.objects.new(name, me))
    me.materials.append(mat)
    if parent is not None:
        ob.parent = parent
    return ob


def mlcc_list(positions, size):
    L, W, H = size
    bodies, terms = [], []
    for (x, y, z, rz) in positions:
        R = Matrix.Rotation(rz, 3, "Z")
        bodies.append(((x, y, z + H / 2), (L * 0.62, W * 0.98, H * 0.97), rz))
        for sgn in (-1, 1):
            o = R @ Vector((sgn * L * 0.40, 0, 0))
            terms.append(((x + o.x, y + o.y, z + H / 2), (L * 0.2, W, H), rz))
    return bodies, terms


def caps(name, positions, size, M, parent, bevel):
    b, t = mlcc_list(positions, size)
    boxes_object(name + "_body", b, M["cer"], bevel=bevel, parent=parent)
    boxes_object(name + "_term", t, M["tin"], bevel=bevel * 1.2, parent=parent)


def board(name, W, H, T, tex_mat, M, parent, bevel=0.0003):
    ob = boxes_object(name, [((0, 0, T / 2), (W, H, T))], tex_mat, bevel=bevel, segs=3, parent=parent)
    ob.data.materials.append(M["lam"])
    for poly in ob.data.polygons:
        if abs(poly.normal.z) < 0.5:
            poly.material_index = 1
    return ob


def group(name, key):
    x, y, yaw, _ = CHIPS[key]
    e = link(bpy.data.objects.new(name, None))
    e.location = (x, y, 0.0)
    e.rotation_euler = (0, 0, math.radians(yaw))
    return e


# ----------------------------------------------------------------------------------------------- the four chips
def build_cpu(M, rng):
    """Desktop CPU, 40 x 40 mm LGA package lying top-up: dark substrate, nickel IHS with eight notches that
    expose clusters of decoupling caps, tiny grey pin-1 triangle."""
    g = group("CPU", "cpu")
    S, ST = 0.040, 0.0011
    sub = boxes_object("cpu_substrate", [((0, 0, ST / 2), (S, S, ST))], M["sub"], bevel=0.00015, segs=3, parent=g)
    sub.data.materials.append(M["lam"])
    for poly in sub.data.polygons:
        if abs(poly.normal.z) < 0.5:
            poly.material_index = 1
    # IHS: flange plate with notches + raised plateau
    IH, IT = 0.0375, 0.0012
    PT = 0.0021
    z0 = ST + 0.00008
    ihs = boxes_object("cpu_ihs", [((0, 0, z0 + IT / 2), (IH, IH, IT)),
                                   ((0, 0, z0 + IT + PT / 2 - 0.00005), (0.0345, 0.0345, PT))],
                       M["nickel"], bevel=0, parent=g)
    notches = []
    for side in range(4):
        R = Matrix.Rotation(side * math.pi / 2, 3, "Z")
        for t in (-0.0095, 0.0095):
            c = R @ Vector((t, IH / 2, 0))
            sz = (0.0062, 0.0064, 0.02) if side % 2 == 0 else (0.0064, 0.0062, 0.02)
            notches.append(((c.x, c.y, z0), sz))
    cut = cutter("cpu_ihs_cut", notches, parent=g, round_r=0.0012)
    boolean_cut(ihs, cut, bevel=0.00035, segs=4)
    # sealant bead under IHS
    boxes_object("cpu_sealant", [((0, 0, ST + 0.00004), (IH - 0.0004, IH - 0.0004, 0.00008))], M["under"],
                 bevel=0.00003, parent=g)
    # caps in notches
    cp = []
    for side in range(4):
        R = Matrix.Rotation(side * math.pi / 2, 3, "Z")
        for t in (-0.0095, 0.0095):
            for i in range(-2, 3):
                for j in range(2):
                    c = R @ Vector((t + i * 0.0011, IH / 2 - 0.0008 - j * 0.0014, 0))
                    cp.append((c.x, c.y, ST, side * math.pi / 2 + math.pi / 2))
    caps("cpu_caps", cp, (0.0010, 0.0005, 0.0005), M, g, 0.00005)
    # pin-1 triangle, pale grey ink
    bm = bmesh.new()
    v = [bm.verts.new((-S / 2 + 0.0008 + a, -S / 2 + 0.0008 + b, ST + 0.000005)) for a, b in
         ((0, 0), (0.0024, 0), (0, 0.0024))]
    bm.faces.new(v)
    me = bpy.data.meshes.new("cpu_pin1")
    bm.to_mesh(me)
    bm.free()
    ob = link(bpy.data.objects.new("cpu_pin1", me))
    me.materials.append(M["ink"])
    ob.parent = g
    # substrate gold test pads along the edges outside the IHS
    pads = []
    for k in range(26):
        t = -0.0175 + k * 0.0014
        pads.append(((t, -S / 2 + 0.0006, ST + 0.00001), (0.0006, 0.0004, 0.00002)))
    boxes_object("cpu_pads", pads, M["gold"], bevel=0.00001, segs=1, parent=g)
    return g


def build_gpu(M, rng, tex_mat):
    """GPU module: 110 x 76 mm black board, package with bare die + 6 HBM stacks, stiffener, VRM."""
    g = group("GPU", "gpu")
    BW, BH, BT = 0.110, 0.076, 0.0016
    board("gpu_board", BW, BH, BT, tex_mat, M, g)
    zb = BT
    SUB, SUB_T, BALL = 0.052, 0.0011, 0.00045
    Z_SUB = zb + BALL + SUB_T
    INT_X, INT_Y = 0.036, 0.030
    DIE_X, DIE_Y = 0.019, 0.025
    HBM_X, HBM_Y, HBM_GAP, DIE_GAP = 0.0062, 0.0082, 0.0006, 0.0010
    SI_T = 0.00075
    Z_INT = Z_SUB + 0.00009
    Z_SI = Z_INT + 0.00022
    Z_TOP = Z_SI + SI_T
    # BGA (outer rows)
    half = SUB / 2
    balls = []
    for ring in range(2):
        e = half - 0.0008 - ring * 0.001
        k = 0
        while -e + k * 0.001 <= e + 1e-6:
            t = -e + k * 0.001
            for (x, y) in ((t, -e), (t, e), (-e, t), (e, t)):
                balls.append((x, y, zb + BALL * 0.5))
            k += 1
    spheres_object("gpu_bga", balls, BALL * 0.62, M["solder"], parent=g)
    sub = boxes_object("gpu_substrate", [((0, 0, zb + BALL + SUB_T / 2), (SUB, SUB, SUB_T))], M["sub"],
                       bevel=0.00018, segs=3, parent=g)
    sub.data.materials.append(M["lam"])
    for poly in sub.data.polygons:
        if abs(poly.normal.z) < 0.5:
            poly.material_index = 1
    RO, RI, RH = 0.0505, 0.0425, 0.0021
    ring = boxes_object("gpu_stiffener", [((0, 0, Z_SUB + RH / 2), (RO, RO, RH))], M["ring"], bevel=0, parent=g)
    boolean_cut(ring, cutter("gpu_ring_cut", [((0, 0, Z_SUB + RH / 2), (RI, RI, RH * 3))], parent=g,
                             round_r=0.0015), bevel=0.0003)
    boxes_object("gpu_underfill", [((0, 0, Z_SUB + 0.00012), (INT_X + 0.0011, INT_Y + 0.0011, 0.00024))],
                 M["under"], bevel=0.00011, segs=4, parent=g)
    boxes_object("gpu_mould", [((0, 0, (Z_INT + Z_TOP - 0.00002) / 2), (INT_X, INT_Y, Z_TOP - 0.00002 - Z_INT))],
                 M["mould"], bevel=0.00012, segs=3, parent=g)
    boxes_object("gpu_die", [((0, 0, Z_SI + SI_T / 2 + 0.00001), (DIE_X, DIE_Y, SI_T))], M["die"],
                 bevel=0.00004, parent=g)
    hbms = []
    for sx in (-1, 1):
        cx = sx * (DIE_X / 2 + DIE_GAP + HBM_X / 2)
        for j in (-1, 0, 1):
            hbms.append(((cx, j * (HBM_Y + HBM_GAP), Z_SI + SI_T / 2 + 0.00001), (HBM_X, HBM_Y, SI_T)))
    boxes_object("gpu_hbm", hbms, M["hbm"], bevel=0.00004, parent=g)
    # package caps between interposer and ring
    cp = []
    for sy in (-1, 1):
        for row in range(3):
            y = sy * (INT_Y / 2 + 0.0015 + row * 0.0015)
            if abs(y) > RI / 2 - 0.0009:
                continue
            for k in range(17):
                x = -0.0176 + k * 0.0022 + (0.0011 if row % 2 else 0)
                if abs(x) > RI / 2 - 0.0011 or rng.random() < 0.08:
                    continue
                cp.append((x, y, Z_SUB, 0.0))
    for sx in (-1, 1):
        x = sx * (INT_X / 2 + 0.0015)
        for k in range(12):
            cp.append((x, -0.0132 + k * 0.0024, Z_SUB, math.pi / 2))
    caps("gpu_pkgcaps", cp, (0.0010, 0.0005, 0.0005), M, g, 0.00005)
    # VRM: inductors + caps on both long sides; board caps above/below
    ind, bc, sc = [], [], []
    for sx in (-1, 1):
        for j in range(5):
            y = -0.026 + j * 0.013
            ind.append(((sx * 0.044, y, zb + 0.0022), (0.0085, 0.0085, 0.0044)))
            for q in range(3):
                bc.append((sx * 0.0345, y - 0.0035 + q * 0.0035, zb, math.pi / 2))
    for sy in (-1, 1):
        for k in range(14):
            x = -0.026 + k * 0.004
            sc.append((x, sy * 0.0305, zb, 0.0))
            if k % 2 == 0:
                bc.append((x + 0.002, sy * 0.0335, zb, 0.0))
    boxes_object("gpu_inductors", ind, M["ferr"], bevel=0.0004, segs=3, parent=g)
    it = []
    for (c, s) in ind:
        for sgn in (-1, 1):
            it.append(((c[0] + sgn * s[0] * 0.38, c[1], zb + 0.0002), (s[0] * 0.25, s[1] * 0.9, 0.0004)))
    boxes_object("gpu_ind_terms", it, M["tin"], bevel=0.0001, parent=g)
    caps("gpu_bigcaps", bc, (0.0020, 0.00125, 0.00125), M, g, 0.00012)
    caps("gpu_smallcaps", sc, (0.0010, 0.0005, 0.0005), M, g, 0.00005)
    # power-stage QFNs next to inductors
    q = []
    for sx in (-1, 1):
        for j in range(5):
            q.append(((sx * 0.0505, -0.026 + j * 0.013, zb + 0.0004), (0.004, 0.005, 0.0008)))
    boxes_object("gpu_powerstages", q, M["mould"], bevel=0.0002, parent=g)
    return g, Z_TOP


def build_tpu(M, rng, tex_mat):
    """TPU-style accelerator card: 72 x 56 mm deep-blue board, lidded package (nickel lid), two memory
    packages, mezzanine connector and a row of gold edge fingers."""
    g = group("TPU", "tpu")
    BW, BH, BT = 0.072, 0.056, 0.0012
    board("tpu_board", BW, BH, BT, tex_mat, M, g)
    zb = BT
    # package
    PS, PT = 0.033, 0.0010
    px0 = -0.008
    spheres_object("tpu_bga", [(px0 + (-PS / 2 + 0.0008 + i * 0.001), -PS / 2 + 0.0008, zb + 0.0002)
                               for i in range(32)], 0.00028, M["solder"], parent=g)
    sub = boxes_object("tpu_substrate", [((px0, 0, zb + 0.0004 + PT / 2), (PS, PS, PT))], M["sub"],
                       bevel=0.00015, segs=3, parent=g)
    sub.data.materials.append(M["lam"])
    for poly in sub.data.polygons:
        if abs(poly.normal.z) < 0.5:
            poly.material_index = 1
    zl = zb + 0.0004 + PT
    LID, LT = 0.029, 0.0022
    lid = boxes_object("tpu_lid", [((px0, 0, zl + 0.0004 / 2), (LID, LID, 0.0004)),
                                   ((px0, 0, zl + LT / 2 + 0.0001), (LID - 0.0032, LID - 0.0032, LT))],
                       M["nickel_lid"], bevel=0.0, parent=g)
    lid.modifiers.clear()
    bv = lid.modifiers.new("bevel", "BEVEL")
    bv.width = 0.0005
    bv.segments = 4
    bv.limit_method = "ANGLE"
    bv.harden_normals = True
    # caps around the lid on the substrate
    cp = []
    for side in range(4):
        R = Matrix.Rotation(side * math.pi / 2, 3, "Z")
        for k in range(13):
            c = R @ Vector((-0.0132 + k * 0.0022, PS / 2 - 0.0011, 0))
            cp.append((px0 + c.x, c.y, zl, side * math.pi / 2))
    caps("tpu_pkgcaps", cp, (0.0010, 0.0005, 0.0005), M, g, 0.00005)
    # memory packages
    mem = [((0.0225, 0.0115, zb + 0.0006), (0.0105, 0.0135, 0.0012)),
           ((0.0225, -0.0115, zb + 0.0006), (0.0105, 0.0135, 0.0012))]
    boxes_object("tpu_mem", mem, M["mould"], bevel=0.0002, segs=2, parent=g)
    # mezzanine connector at the far edge
    boxes_object("tpu_conn", [((px0, 0.0225, zb + 0.0012), (0.030, 0.0045, 0.0024))], M["plastic"],
                 bevel=0.0002, parent=g)
    boxes_object("tpu_conn_slot", [((px0, 0.0225, zb + 0.0022), (0.027, 0.0012, 0.0006))], M["hole"],
                 bevel=0.0, parent=g)
    # gold edge fingers on the near edge (they read as gold plating, small)
    fingers = []
    for k in range(34):
        x = -0.031 + k * 0.0018
        if 16 <= k <= 17:
            continue
        fingers.append(((x, -BH / 2 + 0.0024, zb + 0.000012), (0.0011, 0.0042, 0.000025)))
    boxes_object("tpu_fingers", fingers, M["gold"], bevel=0.00002, segs=1, parent=g)
    # small parts
    sc = []
    for k in range(18):
        sc.append((0.031, -0.020 + k * 0.0024, zb, math.pi / 2))
    for k in range(12):
        sc.append((-0.030 + k * 0.0022, 0.0175, zb, 0.0))
    caps("tpu_caps", sc, (0.0010, 0.0005, 0.0005), M, g, 0.00005)
    ind = [((-0.031, 0.006, zb + 0.0015), (0.005, 0.005, 0.003)), ((-0.031, -0.004, zb + 0.0015), (0.005, 0.005, 0.003))]
    boxes_object("tpu_ind", ind, M["ferr"], bevel=0.0003, segs=3, parent=g)
    return g


def build_npu(M, rng, tex_mat):
    """Phone logic-board fragment: 50 x 22 mm, 0.8 mm board, flip-chip SoC with the die exposed (the NPU is
    the large regular array on that die), stainless shield frame, board-to-board connector, dense 0201s."""
    g = group("NPU", "npu")
    BW, BH, BT = 0.050, 0.022, 0.0008
    board("npu_board", BW, BH, BT, tex_mat, M, g, bevel=0.0002)
    zb = BT
    SX = -0.004
    S, ST = 0.0125, 0.0005
    sub = boxes_object("npu_substrate", [((SX, 0, zb + 0.00015 + ST / 2), (S, S, ST))], M["sub"],
                       bevel=0.0001, segs=2, parent=g)
    boxes_object("npu_underfill", [((SX, 0, zb + 0.00015 + ST + 0.0001), (0.0094, 0.0086, 0.0002))],
                 M["under"], bevel=0.00008, segs=3, parent=g)
    boxes_object("npu_die", [((SX, 0, zb + 0.00015 + ST + 0.00035), (0.0088, 0.0080, 0.0004))], M["npu_die"],
                 bevel=0.00003, parent=g)
    # shield frame (open top), stainless
    FW, FH, FT, FZ = 0.0200, 0.0180, 0.00012, 0.0011
    fr = boxes_object("npu_shield", [((SX, 0, zb + FZ / 2), (FW, FH, FZ))], M["steel"], bevel=0, parent=g)
    boolean_cut(fr, cutter("npu_shield_cut", [((SX, 0, zb + FZ / 2), (FW - 2 * FT, FH - 2 * FT, FZ * 3))], parent=g),
                bevel=0.00004, segs=2)
    # tiny QFNs and PMIC
    q = [((0.0135, 0.0045, zb + 0.0003), (0.0045, 0.0045, 0.0006)),
         ((0.0135, -0.0045, zb + 0.0003), (0.003, 0.0035, 0.0006)),
         ((-0.0195, 0.004, zb + 0.0003), (0.0035, 0.0035, 0.0006))]
    boxes_object("npu_ics", q, M["mould"], bevel=0.00012, parent=g)
    # board-to-board connector
    boxes_object("npu_b2b", [((0.0195, -0.0025, zb + 0.0004), (0.0035, 0.0105, 0.0008))], M["plastic"],
                 bevel=0.00012, parent=g)
    pins = []
    for k in range(14):
        for sx in (-1, 1):
            pins.append(((0.0195 + sx * 0.0019, -0.0072 + k * 0.0007, zb + 0.0002), (0.00035, 0.00025, 0.0004)))
    boxes_object("npu_b2b_pins", pins, M["gold"], bevel=0.00003, segs=1, parent=g)
    # dense 0201 passives inside the frame around the SoC and outside
    cp = []
    for side in range(4):
        R = Matrix.Rotation(side * math.pi / 2, 3, "Z")
        half_in = (FW if side % 2 else FH) / 2 - 0.0006
        span = (FH if side % 2 else FW) / 2 - 0.0012
        n = int(2 * span / 0.0008)
        for k in range(n):
            t = -span + k * 0.0008
            if rng.random() < 0.25:
                continue
            c = R @ Vector((t, half_in - 0.0005, 0))
            cp.append((SX + c.x, c.y, zb, side * math.pi / 2 + (math.pi / 2 if rng.random() < 0.3 else 0)))
    for _ in range(70):
        x = float(rng.uniform(0.008, 0.023)); y = float(rng.uniform(-0.009, 0.009))
        if abs(x - 0.0195) < 0.0028 and abs(y + 0.0025) < 0.0062:
            continue
        if abs(x - 0.0135) < 0.003 and abs(y) < 0.0075:
            continue
        cp.append((x, y, zb, float(rng.choice([0.0, math.pi / 2]))))
    caps("npu_caps", cp, (0.0006, 0.0003, 0.0003), M, g, 0.00003)
    return g


# ----------------------------------------------------------------------------------------------- scene
def build_scene(preview):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scn = bpy.context.scene
    rng = np.random.default_rng(5)
    bpy.data.materials.new("cutter_dummy")

    M = {}
    M["bench"] = mat_bench()
    M["sub"] = mat_simple("pkg_substrate", (0.010, 0.010, 0.014), 0.32, coat=0.8, noise_bump=0.1)
    M["lam"] = mat_simple("laminate_edge", (0.035, 0.032, 0.026), 0.7, noise_bump=0.3)
    M["nickel"] = mat_lapped_nickel("ihs_nickel", 0.20)
    M["nickel_lid"] = mat_lapped_nickel("lid_nickel", 0.24)
    M["ring"] = mat_simple("stiffener", (0.60, 0.60, 0.58), 0.24, metallic=1.0, brushed=True)
    M["gold"] = mat_simple("gold_plating", (0.93, 0.68, 0.30), 0.16, metallic=1.0, noise_bump=0.05)
    M["tin"] = mat_simple("tin_termination", (0.70, 0.70, 0.70), 0.30, metallic=1.0, noise_bump=0.2)
    M["cer"] = mat_simple("mlcc_ceramic", (0.22, 0.16, 0.10), 0.45, noise_bump=0.15)
    M["ferr"] = mat_simple("inductor_ferrite", (0.025, 0.025, 0.027), 0.55, noise_bump=0.5)
    M["solder"] = mat_simple("solder", (0.75, 0.75, 0.74), 0.2, metallic=1.0)
    M["mould"] = mat_simple("mould_compound", (0.008, 0.008, 0.009), 0.5, noise_bump=0.25, smudges=0.1)
    M["under"] = mat_simple("underfill", (0.03, 0.028, 0.03), 0.22, coat=0.6)
    M["plastic"] = mat_simple("lcp_plastic", (0.012, 0.012, 0.013), 0.35, noise_bump=0.1)
    M["hole"] = mat_simple("void", (0.0, 0.0, 0.0), 0.9)
    M["steel"] = mat_simple("stainless", (0.55, 0.55, 0.56), 0.22, metallic=1.0, brushed=True)
    M["ink"] = mat_simple("ink_grey", (0.35, 0.35, 0.35), 0.6)
    M["die"] = mat_silicon("gpu_die", np_to_image("gpu_floor", make_die_floorplan(11, 760, 1000, 8, 10)),
                           base_film=95.0, film_amp=25.0)
    M["hbm"] = mat_silicon("hbm_si", None, base_film=80.0, film_amp=20.0, aniso=0.35)
    M["npu_die"] = mat_silicon("npu_die", np_to_image("npu_floor", make_die_floorplan(
        23, 700, 640, 5, 4, npu_block=(0.52, 0.12, 0.92, 0.62))), base_film=110.0, film_amp=25.0,
        wafer_off=(-0.07, 0.04))

    # board artwork
    gpu_tex = np_to_image("gpu_pcb", make_board_tex(
        "gpu_pcb", 7, 0.110, 0.076, 14, keepouts=[(0, 0, 27, 27)],
        gold_rings=[(sx * 50.5, sy * 33.0, 2.6, 1.3) for sx in (-1, 1) for sy in (-1, 1)], nbus=70))
    tpu_tex = np_to_image("tpu_pcb", make_board_tex(
        "tpu_pcb", 13, 0.072, 0.056, 16, keepouts=[(-8, 0, 17, 17)],
        gold_rings=[(sx * 32.5, 24.5, 2.0, 1.0) for sx in (-1, 1)], nbus=45))
    npu_tex = np_to_image("npu_pcb", make_board_tex(
        "npu_pcb", 29, 0.050, 0.022, 24, keepouts=[(-4, 0, 10, 9)],
        gold_rects=[(-22.0 + k * 1.1, -9.6, 0.6, 0.9) for k in range(8)], nbus=40))
    m_gpu_board = mat_board("gpu_board_m", gpu_tex, 0.110, 0.076, (0.006, 0.006, 0.008), (0.014, 0.015, 0.02))
    m_tpu_board = mat_board("tpu_board_m", tpu_tex, 0.072, 0.056, (0.004, 0.009, 0.034), (0.010, 0.022, 0.065))
    m_npu_board = mat_board("npu_board_m", npu_tex, 0.050, 0.022, (0.007, 0.007, 0.009), (0.016, 0.017, 0.022),
                            coat=0.4, matte=0.5)

    # bench: 1.2 x 0.9 m plate, 12.7 mm thick, top at z = 0
    bench = boxes_object("bench", [((0, 0.15, -0.00635), (1.2, 0.9, 0.0127))], M["bench"], bevel=0.0008)

    build_cpu(M, rng)
    _, gpu_top = build_gpu(M, rng, m_gpu_board)
    build_tpu(M, rng, m_tpu_board)
    build_npu(M, rng, m_npu_board)

    # a pair of ESD tweezers lying behind, out of focus (scale cue)
    tw = link(bpy.data.objects.new("tweezers", None))
    tw.location = (0.03, 0.125, 0.0)
    tw.rotation_euler = (0, 0, math.radians(-14))
    for s in (-1, 1):
        arm = boxes_object(f"tweezer_arm{s}", [((0.0, s * 0.0028, 0.0008), (0.115, 0.0042, 0.0007))],
                           M["steel"], bevel=0.0002, parent=tw)
        tp = arm.modifiers.new("taper", "SIMPLE_DEFORM")
        tp.deform_method = "TAPER"
        tp.deform_axis = "X"
        tp.factor = 0.5
    boxes_object("tweezer_heel", [((-0.058, 0.0, 0.0009), (0.010, 0.0098, 0.0012))], M["steel"],
                 bevel=0.0004, parent=tw)

    # ------------------------------------------------------------------------------------------ lights
    def area(name, loc, target, size, color, energy, size_y=None, spread=180.0):
        ld = bpy.data.lights.new(name, "AREA")
        ld.shape = "RECTANGLE"
        ld.size = size
        ld.size_y = size_y or size
        ld.color = color
        ld.energy = energy
        ld.spread = math.radians(spread)
        ob = link(bpy.data.objects.new(name, ld))
        ob.location = loc
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return ob

    # soft overhead key (warm white, low) and cool rims grazing from behind
    area("key_soft", (0.0, -0.10, 0.45), (0.0, 0.02, 0.0), 0.60, WARM, 2.5, size_y=0.25)
    area("rim_cyan", (-0.22, 0.34, 0.06), (-0.10, 0.0, 0.003), 0.35, CYAN, 3.0, size_y=0.05, spread=55.0)
    area("rim_azure", (0.24, 0.34, 0.07), (0.10, 0.0, 0.003), 0.35, AZURE, 3.4, size_y=0.05, spread=55.0)
    area("side_azure", (0.42, -0.05, 0.05), (0.1, 0.0, 0.0), 0.15, AZURE, 1.5, size_y=0.05)
    # gold accent on the GPU: a snooted spot from behind-right
    gx, gy = CHIPS["gpu"][0], CHIPS["gpu"][1]
    sd = bpy.data.lights.new("gold_spot", "SPOT")
    sd.color = GOLD
    sd.energy = 9.0
    sd.spot_size = math.radians(11)
    sd.spot_blend = 0.6
    sd.shadow_soft_size = 0.02
    so = link(bpy.data.objects.new("gold_spot", sd))
    so.location = (gx + 0.12, gy + 0.30, 0.12)
    so.rotation_euler = (Vector((gx, gy, 0.0)) - so.location).to_track_quat("-Z", "Y").to_euler()

    # reflection cards (softboxes outside the frame, seen only in glossy)
    def card(name, loc, target, w, h, mat):
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        ob = link(bpy.data.objects.new(name, me))
        ob.scale = (w, h, 1)
        ob.location = loc
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("Z", "Y").to_euler()
        me.materials.append(mat)
        ob.visible_camera = False
        ob.visible_diffuse = False
        ob.visible_shadow = False
        return ob

    card("card_cyan", (-0.17, 0.40, 0.24), (-0.14, 0.0, 0.0), 0.16, 0.10,
         mat_emit_card("card_cyan_m", CYAN, (0.85, 0.9, 1.0), 1.0))
    card("card_gold", (-0.03, 0.40, 0.24), (-0.03, 0.0, 0.0), 0.11, 0.10,
         mat_emit_card("card_gold_m", GOLD, tuple(0.7 * c for c in GOLD), 2.2))
    card("card_azure", (0.12, 0.40, 0.24), (0.11, 0.0, 0.0), 0.18, 0.10,
         mat_emit_card("card_azure_m", (0.85, 0.9, 1.0), AZURE, 1.0))

    # the softbox cards light the parts, not the bench (light linking): keeps the anodised plate black
    try:
        nocard = bpy.data.collections.new("bench_only")
        nocard.objects.link(bench)
        for cname in ("card_cyan", "card_gold", "card_azure"):
            co = bpy.data.objects[cname]
            co.light_linking.receiver_collection = nocard
        for item in nocard.collection_objects:
            item.light_linking.link_state = "EXCLUDE"
    except Exception as e:
        print("light linking skipped:", e)

    # world: deep indigo ambient
    w = bpy.data.worlds.new("world")
    scn.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.0040, 0.0030, 0.0110, 1)
    bg.inputs[1].default_value = 1.0
    w.mist_settings.start = 0.40
    w.mist_settings.depth = 0.45
    w.mist_settings.falloff = "QUADRATIC"

    # ------------------------------------------------------------------------------------------ camera
    cam_d = bpy.data.cameras.new("macro100")
    cam_d.lens = 100.0
    cam_d.sensor_width = 36.0
    cam_d.clip_start = 0.01
    cam_d.clip_end = 5.0
    cam_d.dof.use_dof = True
    cam_d.dof.aperture_fstop = FSTOP
    cam_d.dof.aperture_blades = 9
    cam_d.dof.aperture_rotation = math.radians(10)
    cam = link(bpy.data.objects.new("camera", cam_d))
    scn.camera = cam
    cy = AIM_Y - CAM_DIST * math.cos(CAM_EL)
    cz = AIM_Z + CAM_DIST * math.sin(CAM_EL)
    cam.location = (0.0, cy, cz)
    cam.rotation_euler = (math.pi / 2 - CAM_EL, 0.0, 0.0)
    frame_driver(cam, "location", f"-{SLIDE_A}*cos(2*pi*frame/{PERIOD})", 0)
    # rack focus: distance along the view axis to the package under frame centre (blended by proximity)
    fwd = Vector((0.0, math.cos(CAM_EL), -math.sin(CAM_EL)))
    fc = cam_d.animation_data_create()
    for f in range(0, PERIOD + 2):
        x = cam_x(f)
        ws, ys, zs = 0.0, 0.0, 0.0
        for k, (px_, py_, _, pz_) in CHIPS.items():
            wgt = math.exp(-((x - px_) / 0.032) ** 2) + 1e-6
            ws += wgt; ys += wgt * py_; zs += wgt * pz_
        P = Vector((x, ys / ws, zs / ws))
        C = Vector((x, cy, cz))
        cam_d.dof.focus_distance = (P - C).dot(fwd)
        cam_d.dof.keyframe_insert("focus_distance", frame=f)
    for fcu in cam_d.animation_data.action.fcurves if hasattr(cam_d.animation_data.action, "fcurves") else []:
        for kp in fcu.keyframe_points:
            kp.interpolation = "LINEAR"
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
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.color_depth = "8"
    c = scn.cycles
    c.device = "CPU"
    c.samples = args.samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.adaptive_min_samples = 0
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "ACCURATE"
    c.max_bounces = 6
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.transmission_bounces = 2
    c.transparent_max_bounces = 4
    c.volume_bounces = 0
    c.sample_clamp_direct = 0.0
    c.sample_clamp_indirect = 3.0
    c.blur_glossy = 1.0
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.use_animated_seed = False
    c.seed = 17
    c.use_light_tree = True
    c.texture_limit_render = "OFF"
    vs = scn.view_settings
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = 0.1
    scn.view_layers[0].use_pass_mist = True
    setup_compositor(scn)


def setup_compositor(scn):
    """Indigo haze from the mist pass, slight lens dispersion, soft vignette, gentle cool/warm split."""
    try:
        ng = bpy.data.node_groups.new("grade", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        N = ng.nodes.new
        L = ng.links.new
        rl = N("CompositorNodeRLayers")
        out = N("NodeGroupOutput")
        haze = N("ShaderNodeMix"); haze.data_type = "RGBA"; haze.blend_type = "SCREEN"
        mf = N("ShaderNodeMath"); mf.operation = "MULTIPLY"; mf.inputs[1].default_value = 0.15
        L(rl.outputs["Mist"], mf.inputs[0])
        L(mf.outputs[0], haze.inputs[0])
        L(rl.outputs["Image"], haze.inputs[6])
        haze.inputs[7].default_value = (0.020, 0.016, 0.055, 1)
        lens = N("CompositorNodeLensdist")
        lens.inputs["Distortion"].default_value = 0.0
        lens.inputs["Dispersion"].default_value = 0.010
        lens.inputs["Fit"].default_value = False
        L(haze.outputs[2], lens.inputs["Image"])
        ell = N("CompositorNodeEllipseMask")
        ell.inputs["Size"].default_value = (0.95, 0.85)
        blur = N("CompositorNodeBlur")
        blur.inputs["Size"].default_value = (300, 300)
        L(ell.outputs[0], blur.inputs["Image"])
        vig = N("ShaderNodeMath"); vig.operation = "MULTIPLY_ADD"
        vig.inputs[1].default_value = 0.30
        vig.inputs[2].default_value = 0.70
        L(blur.outputs[0], vig.inputs[0])
        mul = N("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"
        mul.inputs[0].default_value = 1.0
        L(lens.outputs[0], mul.inputs[6])
        vc = N("CompositorNodeCombineColor")
        for i in range(3):
            L(vig.outputs[0], vc.inputs[i])
        L(vc.outputs[0], mul.inputs[7])
        cb = N("CompositorNodeColorBalance")
        cb.inputs["Factor"].default_value = 1.0
        cb.inputs[4].default_value = (0.99, 0.985, 1.02, 1)
        cb.inputs[6].default_value = (1.0, 1.0, 1.0, 1)
        cb.inputs[8].default_value = (1.03, 1.0, 0.975, 1)
        L(mul.outputs[2], cb.inputs["Image"])
        L(cb.outputs[0], out.inputs[0])
        scn.compositing_node_group = ng
        scn.render.use_compositing = True
    except Exception as e:
        print("compositor setup skipped:", e)


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()
    scn = build_scene(args.preview)
    setup_render(scn, args)
    print(f"scene built in {time.time() - t0:.1f}s", flush=True)
    for f in range(args.start, args.end + 1):
        t0 = time.time()
        scn.frame_set(f)
        scn.render.filepath = os.path.join(os.path.abspath(args.out), f"frame_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"frame {f} rendered in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
