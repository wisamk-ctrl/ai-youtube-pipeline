"""linked-chips-gold-wire, Blender Cycles: four bare silicon dies on one ceramic carrier, joined to each other by loops of gold bonding wire.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Two things move, both pure functions of the frame number (stage_at, lamp_at):
  - the inspection stage: the module and its fixture slide slowly across the view and back, eased at both ends, under a fixed lens;
  - the lamp carriage of the microscope, out of shot: it travels along the wires and back, so that a soft highlight runs over each gold loop
    from one chip to the next.
Nothing glows by itself. The wires are the only gold.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T] [--border x0,x1,y0,y1]
  --preview: 960x540, 16 samples.   --loop-only: check the loop and the wire clearances, and stop.

One Blender unit is one MILLIMETRE here (the parts are hundredths of a millimetre). Carrier top z = 0. Dies about 3.4 mm wide and 0.36 mm thick,
wire 0.066 mm, clear gaps of 1.1 to 1.3 mm between dies. No logos, labels, digits or letters.
"""
import argparse, math, os, random, time
import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true")
ap.add_argument("--border", default="")          # look development only: x0,x1,y0,y1 as fractions of the frame
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

# ── the view and the motion ──────────────────────────────────────────────────
PSI = math.radians(34)                                               # the line of sight against the die edges
VD, VR = Vector((math.sin(PSI), math.cos(PSI), 0)), Vector((math.cos(PSI), -math.sin(PSI), 0))      # away from the lens; to the right in the picture
TRAVEL, SWEEP = 0.62, 8.0                                            # half the way of the stage and of the lamp, mm
def stage_at(f): return VR * (-TRAVEL * math.cos(2 * math.pi * (f - 1) / NF))                       # at rest at frames 1 and 151
def lamp_at(f): return -SWEEP * math.cos(2 * math.pi * (f - 1 - 40) / NF)                           # 40 frames behind the stage, so one of the two always moves

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── materials ────────────────────────────────────────────────────────────────
def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
def noise(N, L, vec, scale, detail=2.0, rough=0.5):
    n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
    L.new(vec, n.inputs["Vector"]); return n.outputs["Fac"]
def rng(N, L, src, a, b, c, d):
    m = N.new("ShaderNodeMapRange")
    for i, v in enumerate((a, b, c, d)): m.inputs[i + 1].default_value = v
    L.new(src, m.inputs[0]); return m.outputs[0]
def mth(N, L, op, a, b=None):
    m = N.new("ShaderNodeMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if v is None: continue
        if isinstance(v, (int, float)): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[0]
def mix(N, L, fac, a, b, mode='MIX'):
    m = N.new("ShaderNodeMix"); m.data_type = 'RGBA'; m.blend_type = mode
    for s, v in ((0, fac), (6, a), (7, b)):
        if isinstance(v, (int, float, list)): m.inputs[s].default_value = v
        else: L.new(v, m.inputs[s])
    return m.outputs[2]
def bump(N, L, b, h, dist, strength=0.6, prev=None):
    n = N.new("ShaderNodeBump"); n.inputs["Distance"].default_value = dist; n.inputs["Strength"].default_value = strength; L.new(h, n.inputs["Height"])
    if prev: L.new(prev, n.inputs["Normal"])
    L.new(n.outputs[0], b.inputs["Normal"]); return n.outputs[0]
def obco(N, L, stretch=(1, 1, 1)):
    t = N.new("ShaderNodeTexCoord").outputs["Object"]
    if stretch == (1, 1, 1): return t
    m = N.new("ShaderNodeMapping"); m.inputs["Scale"].default_value = stretch; L.new(t, m.inputs[0]); return m.outputs[0]
def surf(name, col, rough, met=0.0, spec=0.5, grain=0.0, gscale=40.0, var=0.12, vscale=3.0, stretch=(1, 1, 1), dr=0.06, col2=None):
    """One base colour with a broad, faint change of tone and of gloss, and a shallow grain."""
    m, N, L, b = new_mat(name); P = obco(N, L, stretch); n1 = noise(N, L, P, vscale, 3.0); n2 = noise(N, L, P, gscale, 3.0, 0.6)
    c = lin(col); c2 = lin(col2) if col2 else [v * (1 - 2.2 * var) for v in c[:3]] + [1]
    L.new(mix(N, L, rng(N, L, n1, 0.32, 0.68, 0, 1), c2, c), b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec
    L.new(rng(N, L, mth(N, L, 'ADD', n1, mth(N, L, 'MULTIPLY', n2, 0.6)), 0.5, 1.1, rough - dr, rough + dr), b.inputs["Roughness"])
    if grain: bump(N, L, b, n2, grain, 0.7)
    return m
def ceramic_mat():
    """dark alumina: fired grain, faint mottling, a few paler crystals"""
    m, N, L, b = new_mat("dark_ceramic"); P = obco(N, L); n1 = noise(N, L, P, 1.1, 4.0); n2 = noise(N, L, P, 36.0, 4.0, 0.62)
    v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 13.0; L.new(P, v.inputs["Vector"]); sp = rng(N, L, v.outputs["Distance"], 0.05, 0.16, 1, 0)
    c = mix(N, L, rng(N, L, n1, 0.3, 0.7, 0, 1), lin("#151413"), lin("#24211e")); c = mix(N, L, rng(N, L, n2, 0.42, 0.70, 0, 0.8), c, lin("#4a443d"))
    L.new(mix(N, L, mth(N, L, 'MULTIPLY', sp, 0.35), c, lin("#6b6862")), b.inputs["Base Color"])
    L.new(rng(N, L, n2, 0.3, 0.7, 0.50, 0.66), b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 0.28; bump(N, L, b, n2, 0.014, 0.7); return m
def gold_mat():
    """drawn gold: one even tone, satin"""
    m, N, L, b = new_mat("gold_wire"); P = obco(N, L); g = noise(N, L, P, 5.0, 2.0); b.inputs["Metallic"].default_value = 1.0
    b.inputs["Base Color"].default_value = (0.93, 0.57, 0.165, 1); L.new(rng(N, L, g, 0.3, 0.7, 0.37, 0.43), b.inputs["Roughness"]); return m
def edge_mat():
    """the sawn side of a die: blade marks along the cut, rougher low down, paler where it has chipped"""
    m, N, L, b = new_mat("sawn_silicon"); P = obco(N, L, (1.0, 1.0, 5.0)); n = noise(N, L, P, 11.0, 4.0, 0.7); q = noise(N, L, obco(N, L), 9.0, 3.0)
    L.new(mix(N, L, rng(N, L, n, 0.3, 0.7, 0, 1), lin("#5b5f63"), lin("#787c80")), b.inputs["Base Color"]); b.inputs["Metallic"].default_value = 0.55
    L.new(rng(N, L, q, 0.3, 0.7, 0.40, 0.56), b.inputs["Roughness"]); bump(N, L, b, n, 0.006, 0.5); return m

# ── the faces of the dies ────────────────────────────────────────────────────
PPMM = 560
TONES = dict(pale=["#6c6a62", "#7a776e", "#5c5a54", "#817a6c"], grey=["#3a3e40", "#4a4f50", "#2c3032", "#5a5c58"], olive=["#44463a", "#383e35", "#4f4f40", "#2f332c"], copper=["#5c473a", "#4c4038", "#665243", "#3a342f"], teal=["#2f4547", "#3b5352", "#27383b", "#4c5f5a"])
def die_face(k, sx, sy, seed, mixin):
    """Colour and height of one die, drawn in mm: an uneven floor plan of memory, logic, analogue blocks and wide metal. Nothing repeats over the die."""
    r = random.Random(seed); rs = np.random.RandomState(seed); w, h = int(sx * PPMM), int(sy * PPMM)
    im = Image.new("RGB", (w, h), "#24282a"); hm = Image.new("L", (w, h), 90); d, e = ImageDraw.Draw(im), ImageDraw.Draw(hm)
    def R(x0, y0, x1, y1, c, z):
        if x1 - x0 < 0.004 or y1 - y0 < 0.004: return
        q = [int(round(v * PPMM)) for v in (x0, y0, x1, y1)]; q[2] = max(q[0], q[2] - 1); q[3] = max(q[1], q[3] - 1); d.rectangle(q, fill=c); e.rectangle(q, fill=z)
    def tone(fam, f=1.0): c = TONES[fam][r.randrange(4)].lstrip('#'); g = f * r.uniform(0.9, 1.1); return tuple(min(255, int(int(c[i:i + 2], 16) * g)) for i in (0, 2, 4))
    def sh(c, g): return tuple(max(0, min(255, int(v * g))) for v in c)
    def block(x0, y0, x1, y1):
        fam = r.choice(mixin); bw, bh = x1 - x0, y1 - y0; fam = mixin[0] if r.random() < 0.74 else fam; kind = r.choice(['mem', 'mem', 'mem', 'logic', 'logic', 'logic', 'metal', 'analog']); c = tone(fam)
        R(x0, y0, x1, y1, sh(c, 0.55), 70)
        if kind == 'mem':
            nx, ny = max(1, int(bw / r.choice([0.08, 0.10, 0.14]))), max(1, int(bh / r.choice([0.09, 0.13, 0.2])))
            for i in range(nx):
                for j in range(ny): R(x0 + bw * i / nx + 0.006, y0 + bh * j / ny + 0.012, x0 + bw * (i + 1) / nx - 0.006, y0 + bh * (j + 1) / ny - 0.012, sh(c, r.uniform(0.96, 1.06) * (0.8 if j % 4 == 3 else 1)), 130)
        elif kind == 'logic':
            y = y0
            while y < y1 - 0.01:
                hh = min(r.choice([0.03, 0.045, 0.07]), y1 - y); x = x0
                while x < x1 - 0.01: ww = min(r.choice([0.05, 0.09, 0.16, 0.3]), x1 - x); R(x, y, x + ww - 0.006, y + hh - 0.008, sh(c, r.uniform(0.72, 1.12)), r.randint(90, 130)); x += ww
                y += hh
        elif kind == 'metal':
            m = tone('grey', 1.35); ver = r.random() < 0.5; t = 0.02; s_ = bw if ver else bh
            while t < s_ - 0.03:
                q = r.choice([0.03, 0.05, 0.09])
                if ver: R(x0 + t, y0 + 0.02, min(x0 + t + q, x1), y1 - 0.02, m, 170)
                else: R(x0 + 0.02, y0 + t, x1 - 0.02, min(y0 + t + q, y1), m, 170)
                t += q + r.choice([0.025, 0.04])
        else:
            for _ in range(int(bw * bh * 60) + 3): a, b_ = r.uniform(x0, x1 - 0.05), r.uniform(y0, y1 - 0.05); R(a, b_, min(x1, a + r.uniform(0.04, 0.24)), min(y1, b_ + r.uniform(0.04, 0.18)), sh(tone(fam), r.uniform(0.8, 1.35)), r.randint(90, 170))
    def split(x0, y0, x1, y1, n):
        bw, bh = x1 - x0, y1 - y0
        if n == 0 or max(bw, bh) < 0.55 or (n < 3 and r.random() < 0.18): block(x0 + 0.014, y0 + 0.014, x1 - 0.014, y1 - 0.014); return
        t = r.uniform(0.3, 0.7)
        if bw > bh * r.uniform(0.8, 1.2): split(x0, y0, x0 + bw * t, y1, n - 1); split(x0 + bw * t, y0, x1, y1, n - 1)
        else: split(x0, y0, x1, y0 + bh * t, n - 1); split(x0, y0 + bh * t, x1, y1, n - 1)
    R(0.05, 0.05, sx - 0.05, sy - 0.05, (92, 94, 90), 150); R(0.068, 0.068, sx - 0.068, sy - 0.068, (34, 38, 39), 80)            # the seal ring just inside the saw cut
    rim = 0.36; split(rim, rim, sx - rim, sy - rim, 6)
    for x0, y0, x1, y1 in ((0.1, 0.1, sx - 0.1, rim - 0.02), (0.1, sy - rim + 0.02, sx - 0.1, sy - 0.1), (0.1, rim, rim - 0.02, sy - rim), (sx - rim + 0.02, rim, sx - 0.1, sy - rim)):   # the input and output rim: drivers between the pads
        ver = y1 - y0 > x1 - x0; t = 0.0; n = (y1 - y0) if ver else (x1 - x0)
        while t < n - 0.05:
            q = r.choice([0.06, 0.09, 0.14]); c = tone(mixin[0], 0.72)
            if ver: R(x0, y0 + t, x1, min(y1, y0 + t + q - 0.012), c, 100)
            else: R(x0 + t, y0, min(x1, x0 + t + q - 0.012), y1, c, 100)
            t += q
    a = np.asarray(im, np.float32).copy(); lo = np.asarray(Image.fromarray(rs.randint(0, 255, (9, 9)).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
    a *= (0.86 + 0.28 * lo)[..., None]; a += rs.normal(0, 2.0, (h, w, 1))
    p, q = os.path.join(TEX, "die_%d.png" % k), os.path.join(TEX, "die_%d_h.png" % k)
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(p); hm.filter(ImageFilter.GaussianBlur(1.6)).save(q); return p, q
def face_mat(k, sx, sy, seed, mixin):
    p, q = die_face(k, sx, sy, seed, mixin); m, N, L, b = new_mat("die_face_%d" % k); uv = N.new("ShaderNodeUVMap").outputs[0]
    def tex(path, cs): t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path); t.image.colorspace_settings.name = cs; t.extension = 'EXTEND'; L.new(uv, t.inputs[0]); return t.outputs[0]
    P = obco(N, L); sm_ = noise(N, L, P, 0.9, 3.0); hh = tex(q, 'Non-Color'); L.new(tex(p, 'sRGB'), b.inputs["Base Color"]); b.inputs["Metallic"].default_value = 0.4; b.inputs["Specular IOR Level"].default_value = 0.3
    L.new(mth(N, L, 'ADD', rng(N, L, sm_, 0.35, 0.68, 0.25, 0.36), rng(N, L, hh, 0.25, 0.7, 0.07, 0.0)), b.inputs["Roughness"]); bump(N, L, b, hh, 0.006, 0.5); return m

MAKE = dict(CERAM=ceramic_mat, GOLD=gold_mat, EDGE=edge_mat,
    GLUE=lambda: surf("die_attach", "#262320", 0.50, grain=0.004, gscale=30.0, var=0.12, vscale=2.0),
    FILM=lambda: surf("thick_film_silver", "#6b6760", 0.52, met=0.7, grain=0.006, gscale=30.0, var=0.12, vscale=2.2),
    RES=lambda: surf("thick_film_resistor", "#15161a", 0.36, spec=0.5, grain=0.004, gscale=24.0), TRIM=lambda: surf("laser_cut", "#59554e", 0.7),
    PAD=lambda: surf("aluminium_pad", "#4b4d4e", 0.58, met=0.6, grain=0.003, gscale=40.0, var=0.06), PADRIM=lambda: surf("pad_opening", "#1b1e1f", 0.7, spec=0.2),
    MLCC=lambda: surf("capacitor_body", "#4f4338", 0.46, grain=0.004, gscale=30.0, var=0.08), TIN=lambda: surf("solder", "#8f8f8c", 0.45, met=1.0, grain=0.006, gscale=12.0, var=0.06),
    WALL=lambda: surf("nickel_wall", "#48494a", 0.44, met=1.0, grain=0.006, gscale=18.0, stretch=(0.15, 0.15, 2.0), var=0.1), STEEL=lambda: surf("fixture_steel", "#4a4d50", 0.42, met=1.0, grain=0.01, gscale=5.0, stretch=(0.1, 1, 1), vscale=0.4),
    BLACK=lambda: surf("anodised", "#15181a", 0.42, met=0.4, vscale=0.3), TOOL=lambda: surf("bonding_tool", "#6b6660", 0.42, grain=0.003, gscale=20.0, var=0.05), DUST=lambda: surf("dust", "#8d877c", 0.9, spec=0.1), IRON=lambda: surf("stand_paint", "#2c3331", 0.45, vscale=0.15), CHROME=lambda: surf("knob_metal", "#6c7073", 0.36, met=1.0, vscale=0.2))
MATS = {}
def mat(n):
    if n not in MATS: MATS[n] = MAKE[n]()
    return MATS[n]

# ── a small mesh kit ─────────────────────────────────────────────────────────
# In the scene the module stands still and the machine (lens, lamps, bonding tool, bench) slides the other way: the same picture as a moving stage, at half the render time.
STAGE = bpy.data.objects.new("stage", None); sc.collection.objects.link(STAGE); MACHINE = bpy.data.objects.new("machine", None); sc.collection.objects.link(MACHINE)
ACC = {}
def put(m, vs, fs, moves=True):
    """Collect faces by material; moves: lies on the stage (else it stands on the bench)."""
    V, F = ACC.setdefault((m, moves), ([], [])); o = len(V); V.extend(tuple(v) for v in vs); F.extend(tuple(o + i for i in f) for f in fs)
def flush():
    for (m, moves), (V, F) in ACC.items():
        me = bpy.data.meshes.new(m); me.from_pydata(V, [], F); me.update(); me.materials.append(mat(m))
        me.polygons.foreach_set("use_smooth", [True] * len(F)); me.set_sharp_from_angle(angle=math.radians(38))
        o = bpy.data.objects.new(m, me); sc.collection.objects.link(o)
        o.parent = STAGE if moves else MACHINE
        if not moves: o.cycles.use_motion_blur = False                # far out of focus
def rings(rs, cap0=True, cap1=True):
    n = len(rs[0]); vs = [p for r in rs for p in r]; fs = [(k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i) for k in range(len(rs) - 1) for i in range(n)]
    if cap0: fs.append(tuple(reversed(range(n))))
    if cap1: fs.append(tuple(range((len(rs) - 1) * n, len(rs) * n)))
    return vs, fs
def rrect(cx, cy, sx, sy, r, z, rot=0.0, seg=5):
    out = []; c, s = math.cos(rot), math.sin(rot); r = min(r, sx / 2 - 1e-5, sy / 2 - 1e-5)
    for ox, oy, a0 in ((sx / 2 - r, sy / 2 - r, 0), (-sx / 2 + r, sy / 2 - r, 90), (-sx / 2 + r, -sy / 2 + r, 180), (sx / 2 - r, -sy / 2 + r, 270)):
        for k in range(seg + 1): a = math.radians(a0 + 90 * k / seg); x, y = ox + r * math.cos(a), oy + r * math.sin(a); out.append((cx + x * c - y * s, cy + x * s + y * c, z))
    return out
def box(m, cx, cy, sx, sy, z0, z1, bev=0.02, r=0.03, rot=0.0, moves=True, seg=4):
    R_ = [rrect(cx, cy, sx, sy, r, z0, rot)]
    for k in range(seg + 1): a = math.pi / 2 * k / seg; i = bev * (1 - math.cos(a)); R_.append(rrect(cx, cy, sx - 2 * i, sy - 2 * i, max(r - i, 0.001), z1 - bev + bev * math.sin(a), rot))
    put(m, *rings(R_), moves)
def lathe(m, M, prof, n=48, moves=True, knurl=0.0):
    """prof: (radius, height) from the bottom up, about the z axis of M."""
    put(m, *rings([[M @ Vector(((rr + (knurl * (i % 2) if kn else 0)) * math.cos(2 * math.pi * i / n), (rr + (knurl * (i % 2) if kn else 0)) * math.sin(2 * math.pi * i / n), z)) for i in range(n)] for rr, z, kn in [(p + (0,))[:3] for p in prof]]), moves)
def tube(m, P, rad, n=12, flat=None):
    """A swept wire. flat(i) gives (width, height) factors of the section there."""
    P = [Vector(p) for p in P]; R_ = []
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); s = SIDE.normalized(); u = s.cross(t).normalized(); w, h = flat(i) if flat else (1, 1)
        R_.append([p + s * (rad * w * math.cos(2 * math.pi * k / n)) + u * (rad * h * math.sin(2 * math.pi * k / n)) for k in range(n)])
    put(m, *rings(R_))
SIDE = Vector((0, 1, 0))
rr = random.Random(11)
def wob(t, seed, k=5): return sum(math.sin(t * (i + 1) * 1.7 + seed * (i + 2.3)) / (i + 1) for i in range(k)) / 2.2

# ── the carrier and the dies ─────────────────────────────────────────────────
TH = 0.36                                                            # thickness of a die
DIES = [dict(c=(-2.25, -1.72), s=(3.4, 3.2), rot=0.25, seed=5, mixin=['grey', 'olive', 'grey', 'copper'], h=TH),
        dict(c=(2.25, -1.55), s=(3.3, 3.1), rot=-0.5, seed=23, mixin=['olive', 'grey', 'copper', 'teal'], h=TH),
        dict(c=(2.60, 2.85), s=(3.1, 3.3), rot=0.6, seed=41, mixin=['pale', 'copper', 'grey'], h=TH + 0.03),
        dict(c=(-1.95, 3.00), s=(3.5, 3.5), rot=-0.3, seed=58, mixin=['teal', 'grey', 'olive', 'grey'], h=TH - 0.03)]
def at(k, u, v, z=0.0):
    """A place on die k in mm from its centre, z above its face."""
    D = DIES[k]; a = math.radians(D['rot']); return Vector((D['c'][0] + u * math.cos(a) - v * math.sin(a), D['c'][1] + u * math.sin(a) + v * math.cos(a), D['h'] + z))
def outline(k, n_per_mm=42):
    D = DIES[k]; sx, sy = D['s']; c = [(-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2)]; out = []
    for i in range(4):
        p, q = c[i], c[(i + 1) % 4]; ln = math.hypot(q[0] - p[0], q[1] - p[1]); n = int(ln * n_per_mm); nx, ny = -(q[1] - p[1]) / ln, (q[0] - p[0]) / ln
        for j in range(n): t = j / n; out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, nx, ny, i, t * ln))
    return out
def die(k):
    D = DIES[k]; r = random.Random(D['seed']); O = outline(k); n = len(O); chip = np.zeros(n)
    for _ in range(80):                                              # chips along the saw cut, most of them tiny
        c, wd, dp = r.randrange(n), r.uniform(1.2, 4.5) * (2.2 if r.random() < 0.12 else 1), r.uniform(0.008, 0.026) * (2.2 if r.random() < 0.12 else 1)
        for j in range(-12, 13): x = abs(j) / wd; chip[(c + j) % n] = max(chip[(c + j) % n], dp * math.sqrt(max(0, 1 - x * x)) * r.uniform(0.8, 1.1))
    for i in range(n): chip[i] += 0.002 + 0.002 * r.random()
    def ring(f): return [at(k, x + nx * i_, y + ny * i_, z) for (x, y, nx, ny, e, t), (i_, z) in zip(O, [f(i) for i in range(n)])]
    top = ring(lambda i: (chip[i] * 1.0, 0.0))
    R_ = [ring(lambda i: (0.0, -D['h'] + 0.005)), ring(lambda i: (0.0, -0.20)), ring(lambda i: (-0.008, -0.198)), ring(lambda i: (0.003, -0.05 - chip[i])), ring(lambda i: (0.003 + chip[i] * 0.25, -0.004 - chip[i] * 0.8)), top]
    put("EDGE", *rings(R_, True, False))
    ix, iy = D['s'][0] / 2 - 0.06, D['s'][1] / 2 - 0.06; cl = lambda v, m: max(-m, min(m, v))      # a strip from the chipped rim to a straight line, and one quad inside it (a single polygon with a thousand corners shades badly)
    loc = [(x + nx * c, y + ny * c, 0.0) for (x, y, nx, ny, e, t), c in zip(O, chip)] + [(cl(x, ix), cl(y, iy), 0.0) for x, y, *_ in O] + [(sx * (ix + 0.004), sy * (iy + 0.004), -0.0003) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    me = bpy.data.meshes.new("die_face_%d" % k); me.from_pydata([tuple(at(k, *p)) for p in loc], [], [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)] + [(2 * n, 2 * n + 1, 2 * n + 2, 2 * n + 3)]); me.update(); ul = me.uv_layers.new(name="UVMap")
    for lp in me.loops: x, y, _ = loc[lp.vertex_index]; ul.data[lp.index].uv = (x / D['s'][0] + 0.5, y / D['s'][1] + 0.5)
    me.materials.append(face_mat(k, *D['s'], D['seed'], D['mixin'])); o = bpy.data.objects.new("die_face_%d" % k, me); sc.collection.objects.link(o); o.parent = STAGE
    sx, sy = D['s']; B_ = []                                         # the bead of die-attach glue squeezed out round the foot: (place, outward direction), quarter circles at the corners
    for i, (cx, cy, a0, ln) in enumerate(((sx / 2, -sy / 2, -90, sy), (sx / 2, sy / 2, 0, sx), (-sx / 2, sy / 2, 90, sy), (-sx / 2, -sy / 2, 180, sx))):
        for j in range(7): a = math.radians(a0 + 90 * j / 7); B_.append((cx, cy, math.cos(a), math.sin(a)))
        a = math.radians(a0 + 90); dx, dy = math.cos(a), math.sin(a); n2 = int(ln * 14)
        for j in range(n2): B_.append((cx - dy * ln * j / n2, cy + dx * ln * j / n2, dx, dy))
    m2 = len(B_); lump = [0.80 + 0.22 * math.sin(6.283 * i / m2 * 5 + D['seed']) + 0.13 * math.sin(6.283 * i / m2 * 11 + D['seed'] * 2) for i in range(m2)]
    def bead(a, z): return [at(k, x + nx * (a * max(0.35, l) if a > 0 else a), y + ny * (a * max(0.35, l) if a > 0 else a), 0) + Vector((0, 0, z * (0.55 + 0.45 * l) - D['h'])) for (x, y, nx, ny), l in zip(B_, lump)]
    put("GLUE", *rings([bead(0.200, -0.004), bead(0.196, 0.020), bead(0.182, 0.042), bead(0.155, 0.060), bead(0.12, 0.076), bead(0.08, 0.090), bead(0.04, 0.106), bead(0.008, 0.130), bead(-0.03, 0.134)], False, False))
for k in range(4): die(k)
box("CERAM", 0.6, 1.0, 21, 19, -1.0, 0.0, bev=0.05, r=0.4)

# ── the wires ────────────────────────────────────────────────────────────────
WR = 0.033                                                           # the radius of the wire
def pad(k, u, v, s=(0.21, 0.19)):
    a = math.radians(DIES[k]['rot']); p = at(k, u, v)
    box("PADRIM", p.x, p.y, s[0] + 0.035, s[1] + 0.035, p.z - 0.002, p.z + 0.0040, 0.002, 0.012, a, seg=1); box("PAD", p.x, p.y, *s, p.z, p.z + 0.0055, 0.002, 0.008, a, seg=1)
def wire(k0, u0, v0, k1, u1, v1, hgt, lean=0.0):
    """Ball bond on die k0, loop, stitch bond on die k1."""
    global SIDE
    pad(k0, u0, v0); pad(k1, u1, v1); a, b = at(k0, u0, v0, 0.005), at(k1, u1, v1, 0.005); d = Vector((b.x - a.x, b.y - a.y, 0)); ln = d.length; d /= ln; SIDE = Vector((-d.y, d.x, 0)); q = rr.uniform(0.94, 1.06)
    lathe("GOLD", Matrix.Translation(a), [(0.060 * q, 0), (0.078 * q, 0.010), (0.083 * q, 0.026), (0.078 * q, 0.042), (0.062 * q, 0.053), (0.050, 0.058), (0.043, 0.075), (0.036, 0.098), (WR, 0.12)], n=28)       # the squashed ball and the collar the capillary leaves
    top = Vector((0, 0, 1)); p0 = a + top * 0.11; p3 = b + top * 0.021 - d * 0.10; x1, x2 = rr.uniform(-0.02, 0.03), rr.uniform(0.50, 0.60)
    dz = p3.z - p0.z; c1 = p0 + d * (x1 * ln) + top * (hgt * 1.22) + SIDE * lean; c2 = p0 + d * (x2 * ln) + top * (hgt * 1.16 + dz * 0.5) + SIDE * lean; P = []
    n = 44
    for i in range(n + 1): t = i / n; P.append(p0 * (1 - t) ** 3 + c1 * 3 * t * (1 - t) ** 2 + c2 * 3 * t * t * (1 - t) + p3 * t ** 3)
    tail = [(-0.055, 0.014, 1.35, 0.62), (-0.01, 0.011, 1.75, 0.40), (0.035, 0.009, 1.95, 0.30), (0.075, 0.0075, 1.7, 0.22), (0.095, 0.006, 1.2, 0.14)]      # flattened onto the pad
    P += [b + d * x + top * z for x, z, w, h in tail]; tube("GOLD", P, WR, 14, lambda i: (1, 1) if i < n - 1 else (1.08, 0.9) if i == n - 1 else (1.15, 0.8) if i == n else tail[i - n - 1][2:])
    return P
LOOPS = []
ab = [(-1.36, 0.80, -1.34), (-0.98, 0.72, -0.94), (-0.58, 0.81, -0.52), (0.02, 0.70, 0.02), (0.38, 0.78, 0.40), (0.98, 0.73, 0.90), (1.36, 0.79, 1.30)]
for i, (v, h, v1) in enumerate(ab): LOOPS.append(wire(0, 1.52 - (0.24 if i in (1, 4, 6) else 0), v, 1, -1.47 + (0.22 if i in (2, 3, 6) else 0), v1, h * rr.uniform(0.97, 1.03), rr.uniform(-0.03, 0.03)))
bc = [(-1.30, 0.66, -1.35), (-0.92, 0.72, -1.02), (-0.55, 0.64, -0.70), (0.05, 0.70, -0.12), (0.42, 0.66, 0.22), (0.95, 0.72, 0.80), (1.30, 0.65, 1.20)]
for i, (u, h, u1) in enumerate(bc): LOOPS.append(wire(1, u, 1.37 - (0.22 if i in (1, 3, 5) else 0), 2, u1, -1.47 + (0.2 if i in (2, 5) else 0), h, rr.uniform(-0.03, 0.03)))
ad = [(-1.35, 0.68, -1.50), (-0.98, 0.62, -1.12), (-0.60, 0.70, -0.78), (0.10, 0.66, -0.05), (0.46, 0.63, 0.32), (1.0, 0.68, 0.9)]
for i, (u, h, u1) in enumerate(ad): LOOPS.append(wire(0, u, 1.42 - (0.22 if i in (0, 3) else 0), 3, u1, -1.57 + (0.2 if i in (1, 4) else 0), h, rr.uniform(-0.03, 0.03)))
dc = [(-1.2, 0.66, -1.15), (-0.84, 0.70, -0.8), (-0.3, 0.64, -0.25), (0.06, 0.69, 0.10), (0.7, 0.66, 0.66), (1.06, 0.70, 1.02)]
for i, (v, h, v1) in enumerate(dc): LOOPS.append(wire(3, 1.57, v, 2, -1.37, v1, h, rr.uniform(-0.03, 0.03)))
for k, edge, lst in ((0, 'b', (-1.3, -1.0, -0.55, -0.2, 0.15, 0.6, 0.95)), (1, 'b', (-1.1, -0.75, -0.3, 0.05, 0.5, 0.85, 1.3)), (1, 'r', (-1.2, -0.85, -0.3, 0.1, 0.45, 1.0)), (2, 'r', (-1.1, -0.7, 0, 0.4, 0.9))):      # pads for other builds, left open
    for u in lst: pad(k, *((u, -DIES[k]['s'][1] / 2 + 0.19) if edge == 'b' else (DIES[k]['s'][0] / 2 - 0.19, u)))

# ── printed conductors, resistors, capacitors ────────────────────────────────
def film(P, w, m="FILM", h=0.016):
    """A screen-printed line: soft shoulders and a slightly uneven edge."""
    Q_ = []
    for (x0, y0), (x1, y1) in zip(P[:-1], P[1:]):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 0.07)); Q_ += [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n)]
    Q_.append(P[-1]); R_ = []; s0 = rr.uniform(0, 50)
    for i, p in enumerate(Q_):
        a, b = Q_[max(0, i - 1)], Q_[min(len(Q_) - 1, i + 1)]; t = Vector((b[0] - a[0], b[1] - a[1], 0)).normalized(); s = Vector((-t.y, t.x, 0)); c = Vector((p[0], p[1], 0)); e = 0.008 * wob(i * 0.7, s0); g = 0.008 * wob(i * 0.6, s0 + 9); u = min(i, len(Q_) - 1 - i) * 0.07 / (w * 0.3); hw = w / 2 * math.sqrt(max(0.5, 1 - (1 - min(1, u)) ** 2))
        R_.append([c + s * (-hw + e) + Vector((0, 0, -0.01)), c + s * (-hw + e) + Vector((0, 0, h * 0.35)), c + s * (-hw * 0.86 + e) + Vector((0, 0, h * 0.9)), c + Vector((0, 0, h)), c + s * (hw * 0.86 + g) + Vector((0, 0, h * 0.9)), c + s * (hw + g) + Vector((0, 0, h * 0.35)), c + s * (hw + g) + Vector((0, 0, -0.01))])
    vs, fs = rings(R_); put(m, vs, [tuple(reversed(f)) for f in fs])
def cap(x, y, L_=0.60, W_=0.30, H_=0.30, rot=0.0):
    """A ceramic capacitor: fired body, tinned ends, solder drawn up in a hollow fillet."""
    a = math.radians(rot); M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, 'Z'); z0 = 0.03; e = L_ * 0.23
    box("MLCC", x, y, L_ - 2 * e + 0.02, W_ * 0.965, z0, z0 + H_ * 0.965, 0.02, 0.02, a)
    for s in (-1, 1):
        c = M @ Vector((s * (L_ / 2 - e / 2), 0, 0)); box("TIN", c.x, c.y, e, W_, z0 - 0.02, z0 + H_, 0.035, 0.035, a); R_ = []
        for q in range(8):
            t = q / 7; o = 0.17 * (1 - t) ** 2.1; z = 0.014 + (z0 + H_ * 0.78) * t ** 1.5; c2 = M @ Vector((s * (L_ / 2 - e / 2 + o / 2), 0, 0)); R_.append(rrect(c2.x, c2.y, e + o, W_ + o * 0.5, 0.05 + o * 0.3, z, a))
        put("TIN", *rings(R_, False, False))
def film_res(x, y, L_, W_, rot=0.0):
    a = math.radians(rot); box("RES", x, y, L_, W_, -0.01, 0.022, 0.014, 0.03, a, seg=3); M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, 'Z')
    for cx, cy, sx, sy in ((0.02, -W_ * 0.22, 0.022, W_ * 0.56), (0.02 + L_ * 0.12, W_ * 0.055, L_ * 0.24, 0.022)): c = M @ Vector((cx, cy, 0)); box("TRIM", c.x, c.y, sx, sy, 0.0, 0.0228, 0.0005, 0.005, a, seg=1)
film([(-5.6, -4.05), (-3.2, -4.05), (-2.6, -4.45), (6.5, -4.45)], 0.20); film([(-5.6, -4.45), (-3.4, -4.45), (-2.8, -4.85), (6.5, -4.85)], 0.16)
film([(0.95, -3.72), (3.55, -3.72)], 0.17); film([(4.0, -3.72), (6.5, -3.72)], 0.17); film([(1.6, -4.08), (6.5, -4.08)], 0.13)
for x, y, a_, b_ in ((0.95, -3.72, 0.36, 0.34), (1.6, -4.08, 0.28, 0.24), (0.02, -3.78, 0.34, 0.36)): box("FILM", x, y, a_, b_, -0.01, 0.019, 0.01, 0.05)          # lands for a test probe
film([(0.02, -3.78), (0.02, -0.55), (0.12, 0.35), (0.12, 5.2)], 0.26); film([(-4.6, 0.5), (-0.35, 0.5)], 0.17); film([(0.55, 0.62), (6.4, 0.62)], 0.17)
film([(4.45, -3.2), (4.45, 0.2), (4.9, 0.9), (4.9, 5.4)], 0.18); film([(4.9, -3.2), (4.9, 0.0), (5.35, 0.7), (5.35, 5.4)], 0.18); film([(-4.5, 0.9), (-4.5, 5.2)], 0.2); film([(-4.95, 0.9), (-4.95, 5.2)], 0.14)
film([(-4.2, 5.5), (5.8, 5.5)], 0.24); film([(-4.2, 6.1), (-0.6, 6.1)], 0.24); film([(0.7, 6.1), (5.8, 6.1)], 0.24); film_res(0.05, 6.1, 1.5, 0.62); film_res(3.78, -3.72, 0.62, 0.42)
for x, y, r_, L_ in ((-3.3, 5.8, 90, 0.6), (-2.5, 5.8, 90, 0.6), (-1.6, 5.8, 90, 0.6), (1.6, 5.8, 90, 0.6), (2.5, 5.8, 90, 0.6), (3.4, 5.8, 90, 0.6), (5.1, 2.0, 0, 0.6), (5.1, 2.7, 0, 0.6), (4.7, -1.0, 0, 0.6), (4.7, -1.75, 0, 0.6), (5.1, 3.9, 0, 0.6), (-4.7, 1.9, 0, 0.6), (-4.7, 2.7, 0, 0.6), (-4.7, -1.6, 0, 0.6)):
    cap(x + rr.uniform(-0.03, 0.03), y + rr.uniform(-0.03, 0.03), L_, L_ / 2, L_ / 2, r_ + rr.uniform(-2, 2))
for x, y in ((-3.0, 7.3), (-0.7, 7.4), (2.1, 7.3), (4.9, 7.4)): cap(x, y, 1.0, 0.5, 0.5, rr.uniform(-2, 2)); film([(x - 0.9, y), (x - 0.3, y)], 0.55); film([(x + 0.3, y), (x + 0.9, y)], 0.55)
for x, y, r_ in ((6.6, 1.2, 90), (7.5, 1.2, 90), (8.5, 1.3, 90), (6.7, 4.3, 0), (7.6, 6.2, 90), (8.6, 6.2, 90)): cap(x, y, 0.8, 0.4, 0.4, r_ + rr.uniform(-2, 2)); box("FILM", x, y, *((1.5, 0.46) if r_ == 0 else (0.46, 1.5)), -0.01, 0.016, 0.01, 0.04)
film([(5.9, -2.6), (9.4, -2.6)], 0.2); film([(5.9, -2.1), (7.2, -2.1), (7.8, -1.5), (9.4, -1.5)], 0.16); film([(5.9, -1.2), (6.8, -1.2), (7.4, -0.6), (9.4, -0.6)], 0.16); film([(5.9, 2.6), (9.4, 2.6)], 0.22); film([(5.9, 3.3), (9.4, 3.3)], 0.22); film_res(7.6, 2.95, 0.7, 0.95)
box("CERAM", 7.4, 8.6, 3.6, 0.9, 0.0, 0.55, 0.05, 0.1); box("CERAM", -5.5, 8.7, 4.6, 0.9, 0.0, 0.55, 0.05, 0.1)
for _ in range(95):                                                  # dust: dull specks and short fibres, on the carrier and on the dies
    x, y = rr.uniform(-5, 5.5), rr.uniform(-5, 4.5); k = next((k for k in range(4) if abs(x - DIES[k]['c'][0]) < DIES[k]['s'][0] / 2 + 0.24 and abs(y - DIES[k]['c'][1]) < DIES[k]['s'][1] / 2 + 0.24), None)
    if k is not None and (abs(x - DIES[k]['c'][0]) > DIES[k]['s'][0] / 2 - 0.05 or abs(y - DIES[k]['c'][1]) > DIES[k]['s'][1] / 2 - 0.05 or rr.random() < 0.45): continue
    z = 0.0 if k is None else DIES[k]['h']; s = rr.uniform(0.006, 0.015); lathe("DUST", Matrix.Translation((x, y, z)) @ Matrix.Rotation(rr.uniform(0, 6), 4, 'Z') @ Matrix.Diagonal((rr.uniform(0.7, 2.2), 1, 0.8, 1)), [(s * 0.6, -0.002), (s, s * 0.5), (s * 0.7, s * 1.1), (s * 0.2, s * 1.4)], n=7)

# ── the package wall, the fixture, the bench ─────────────────────────────────
box("WALL", 0.6, 10.0, 20.2, 0.9, 0.0, 1.05, 0.12, 0.3)
box("WALL", 10.3, 1.2, 0.9, 18, 0.0, 1.05, 0.12, 0.3); box("WALL", -9.3, 1.2, 0.9, 18, 0.0, 1.05, 0.12, 0.3)
def turned(m, p, axis, prof, n=64, moves=False, knurl=0.0): lathe(m, Matrix.Translation(p) @ Vector(axis).to_track_quat('Z', 'Y').to_matrix().to_4x4(), prof, n, moves, knurl)
box("STEEL", 4, 30, 90, 46, -5.0, -1.0, 0.5, 1.0)                     # the top of the stage
p = VD * 15.5 + VR * 5.2; box("STEEL", p.x, p.y, 3.0, 9.0, 1.1, 2.1, 0.25, 0.5, -PSI + 0.25)                                # a clamp finger on the package wall, with its screw
turned("BLACK", VD * 17.5 + VR * 5.0 + Vector((0, 0, 2.1)), (0, 0, 1), [(1.5, 0), (1.5, 1.3), (1.3, 1.5), (0.8, 1.5), (0.7, 1.0)], 40, True)
CAPIL = VD * 5.3 + VR * 1.9 + Vector((0, 0, 1.30))                       # the ceramic tool of the wire bonder, parked over the far die; it hangs from the machine, so it stays while the stage moves
lathe("TOOL", Matrix.Translation(CAPIL), [(0.04, 0.03), (0.075, 0.0), (0.105, 0.012), (0.125, 0.05), (0.36, 1.3), (0.79, 2.6), (0.79, 12)], 48, False)
lathe("GOLD", Matrix.Translation(CAPIL), [(0.004, -0.155), (0.04, -0.145), (0.062, -0.105), (0.05, -0.065), (WR, -0.05), (WR, 0.05)], 24, False)          # the end of its wire, melted to a ball
def bench(u, d, z): return VR * u + VD * d + Vector((0, 0, z))
turned("CHROME", bench(-4.6, 19, -1), (0, 0, 1), [(2.6, 0), (2.6, 1.2), (1.3, 1.3), (1.3, 2.0), (3.2, 2.1), (3.4, 2.4), (3.4, 9, 1), (3.2, 9.4)], 60, True, 0.14)            # a knurled thumb screw of the fixture
b_ = bench(3.5, 34, 0); box("IRON", b_.x, b_.y, 9, 9, -1, 40, 0.8, 1.5, -PSI, True); turned("BLACK", bench(3.5, 29.5, 1.2), -VD, [(0.1, -1), (1.7, 0), (1.9, 0.2), (1.9, 1.6), (1.6, 1.9), (0.4, 1.9)], 40, True)       # a post of the stage with its lock knob
turned("BLACK", bench(17, 36, -2), (VR * 0.30 + Vector((0, 0, 1))), [(3.6, 0), (3.6, 4), (4.4, 4.3), (4.4, 30)], 64)               # the barrel of a second lamp
flush()

# ── camera ───────────────────────────────────────────────────────────────────
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.1; cam.clip_end = 2000; cam.lens = 80
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
AIM, EL, DIST = Vector((0.30, -1.55, 1.05)) - VR * 0.28, math.radians(14.5), 15.9                                       # the middle of the near row of wires
LOC = AIM + DIST * (-VD * math.cos(EL) + Vector((0, 0, math.sin(EL)))); ROT = (AIM - LOC).to_track_quat('-Z', 'Y'); FOCUS = Vector((-0.2, -2.35, 0.9))
co.location = LOC; co.rotation_euler = ROT.to_euler(); cam.dof.focus_distance = (FOCUS - LOC).dot(ROT @ Vector((0, 0, -1)))
cam.dof.aperture_fstop = 0.080 / 0.42                                # an opening of 0.50 mm at 15 mm (the unit is the millimetre, so the f-number is not the lens maker's)

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, sx, sy, loc, target, spread=None, glossy=True):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = sx; l.size_y = sy
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = Vector(loc); o.visible_camera = False; o.visible_glossy = glossy
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
LBASE = Vector((0.0, 4.5, 8.5))                                       # the lamp carriage runs along the wires, above and a little behind the near row
lamp = area("carriage_lamp", (1.0, 0.78, 0.54), 1650, 5.0, 4.0, LBASE, (0, -1.0, 0), 110)
area("key", (1.0, 0.84, 0.62), 2300, 7, 5, VR * -17 + VD * 13 + Vector((0, 0, 7.5)), (0, 0, 0))
area("fill", (0.58, 0.76, 1.0), 600, 30, 16, VR * 26 + VD * 16 + Vector((0, 0, 16)), (1, 1, 0))
area("front", (0.78, 0.87, 1.0), 380, 26, 10, VR * 6 - VD * 26 + Vector((0, 0, 9)), (0, 0, 0))
area("bench_warm", (1.0, 0.78, 0.55), 40000, 30, 20, bench(-50, 30, 40), bench(0, 30, 2)); area("bench_cool", (0.6, 0.78, 1.0), 30000, 40, 30, bench(50, 20, 45), bench(8, 34, 2))
q_ = [bench(-150, 120, -60), bench(150, 120, -60), bench(150, 120, 120), bench(-150, 120, 120)]; me = bpy.data.meshes.new("room"); me.from_pydata([tuple(v) for v in q_], [], [(0, 1, 2, 3)]); me.materials.append(surf("room_wall", "#27302f", 0.7, vscale=0.02)); sc.collection.objects.link(bpy.data.objects.new("room", me))
area("room_lamp", (0.66, 0.82, 1.0), 150000, 60, 60, bench(20, 70, 90), bench(10, 120, 10))
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; wd.node_tree.nodes["Background"].inputs[0].default_value = (0.020, 0.024, 0.028, 1.0)

if A.loop_only:
    print("stage 301-1:", (stage_at(301) - stage_at(1)).length, "lamp:", lamp_at(301) - lamp_at(1), "| largest step: stage %.4f mm, lamp %.3f mm" % (max((stage_at(f + 1) - stage_at(f)).length for f in range(1, 301)), max(abs(lamp_at(f + 1) - lamp_at(f)) for f in range(1, 301))))
    near = 9
    for i in range(len(LOOPS)):
        for j in range(i): near = min(near, min((p - q).length for p in LOOPS[i] for q in LOOPS[j]))
    print("smallest distance between two wires, centre to centre %.3f mm (wire %.3f)" % (near, 2 * WR), "| tops", [round(max(p.z for p in P), 2) for P in LOOPS]); raise SystemExit(0)
for f in range(-4, NF + 8):                                          # the whole loop is keyed in every run
    MACHINE.location = -stage_at(f); MACHINE.keyframe_insert("location", frame=f); lamp.location = LBASE + Vector((lamp_at(f), 0, 0)); lamp.keyframe_insert("location", frame=f)

for o in sc.objects:
    if o.type in ('LIGHT', 'CAMERA') or o.name == "room": o.parent = MACHINE
bpy.data.objects["room"].cycles.use_motion_blur = False

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = False
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 3; cy.diffuse_bounces = 1; cy.glossy_bounces = 3; cy.transmission_bounces = 0; cy.transparent_max_bounces = 2
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
if A.border: b = [float(v) for v in A.border.split(",")]; sc.render.use_border = True; sc.render.use_crop_to_border = True; sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = b
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
