"""contract-seal-desk, Blender Cycles still life: a signed contract with a gold foil seal on a walnut desk.

Seamless 10 s / 30 fps loop (frames 1..300, 1-based). Nothing in the scene moves but the camera and, very slightly,
the lamp: both are functions of ph = 2*pi*(f-1)/300, keyed on every frame so motion blur is real and frame 301 equals
frame 1. The camera runs a small closed ellipse (a lateral drift with a push-in toward the seal and signature).

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
  --preview: 960x540, 16 samples.

Real-world scale (metres): A4 sheets on a lacquered walnut desk, a capped black lacquer pen with gold trim, a gold
foil seal embossed in real geometry (notched rim, radial ridges, concentric rings; no emblem), a leather folder
edge in the foreground, a brass lamp base and two closed books far behind. 60 mm at f/4, focused on the seal.
Colour is light, not paint: one warm key (the desk lamp), a cool window fill, a small warm kicker. No violet.
Nothing to read: the page's "type" is generated cell by cell (x-height, ascender and descender blocks) with PIL, so
no letterform exists at any distance; the ink flourish is a loop curve that spells nothing.
"""
import argparse, math, os, random, time
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0)
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]

def add_obj(name, verts, faces, mat=None, smooth=True, uvs=None):
    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if uvs is not None:
        uvl = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices: uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    if smooth:
        for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    if mat: me.materials.append(mat)
    return o

def box(name, size, loc, mat, bevel=0.0, rot=0.0):
    sx, sy, sz = (s / 2 for s in size)
    v = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz), (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = add_obj(name, v, f, mat, smooth=False); o.location = loc; o.rotation_euler = (0, 0, rot)
    if bevel:
        b = o.modifiers.new("bevel", 'BEVEL'); b.width = bevel; b.segments = 4
        for p in o.data.polygons: p.use_smooth = True
    return o

def lathe(name, profile, mat, seg=64, axis='X'):
    """Surface of revolution of [(u, r)] about the axis; capped where r reaches 0 is left open (profiles end at r>0)."""
    verts, faces = [], []
    for u, r in profile:
        for k in range(seg):
            a = 2 * math.pi * k / seg
            verts.append((u, r * math.cos(a), r * math.sin(a)) if axis == 'X' else (r * math.cos(a), r * math.sin(a), u))
    n = len(profile)
    for i in range(n - 1):
        for k in range(seg):
            a, b = i * seg + k, i * seg + (k + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    faces.append(tuple(reversed(range(seg)))); faces.append(tuple(range((n - 1) * seg, n * seg)))
    return add_obj(name, verts, faces, mat)

# ── materials ────────────────────────────────────────────────────────────────
def wood_mat():
    """Lacquered dark walnut: stretched noise bands for the grain, a second noise for figure, bump and a clear coat."""
    m, N, L, b = new_mat("walnut")
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (22.0, 1.1, 1.0)
    mp.inputs["Rotation"].default_value = (0, 0, math.radians(4)); L.new(tc.outputs["Object"], mp.inputs[0])
    n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 9.0; n1.inputs["Detail"].default_value = 9.0
    n1.inputs["Roughness"].default_value = 0.62; n1.inputs["Distortion"].default_value = 0.9; L.new(mp.outputs[0], n1.inputs["Vector"])
    wv = N.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'; wv.inputs["Scale"].default_value = 1.4
    wv.inputs["Distortion"].default_value = 5.5; wv.inputs["Detail"].default_value = 3.0; wv.inputs["Detail Scale"].default_value = 1.6
    L.new(mp.outputs[0], wv.inputs["Vector"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'FLOAT'; mix.inputs[0].default_value = 0.22
    L.new(n1.outputs["Fac"], mix.inputs[2]); L.new(wv.outputs["Fac"], mix.inputs[3])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.25; e[0].color = lin("#0d0704"); e[1].position = 0.9; e[1].color = lin("#3b2314")
    mid = cr.color_ramp.elements.new(0.55); mid.color = lin("#1d1009")
    L.new(mix.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Base Color"])
    fine = N.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 260.0; fine.inputs["Detail"].default_value = 3.0
    mp2 = N.new("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (30.0, 1.0, 1.0); L.new(tc.outputs["Object"], mp2.inputs[0]); L.new(mp2.outputs[0], fine.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.28; rr.inputs[4].default_value = 0.46
    L.new(fine.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.12; bp.inputs["Distance"].default_value = 0.0004
    L.new(fine.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    b.inputs["Coat Weight"].default_value = 0.55; b.inputs["Coat Roughness"].default_value = 0.09
    return m

def page_image(path, seed=7, w=1240, h=1754):
    """Greeked type: every 'glyph' is a block of x-height, ascender or descender size, so no letter exists."""
    from PIL import Image, ImageDraw, ImageFilter
    r = random.Random(seed)
    im = Image.new("RGB", (w, h), (243, 239, 229)); d = ImageDraw.Draw(im)
    ink = (52, 50, 54)
    def line(x0, y, x1, size, weight=1.0):
        x = x0
        while x < x1 - size:
            n = r.randint(2, 9)                                  # a "word"
            for _ in range(n):
                gw = size * r.choice([0.42, 0.5, 0.5, 0.56, 0.3]); k = r.random()
                top = y - (size * 0.72 if k < 0.22 else 0); bot = y + size + (size * 0.36 if 0.22 <= k < 0.34 else 0)
                if x + gw > x1: break
                d.rectangle([x, top + size * 0.18, x + gw * 0.78, bot], fill=tuple(int(c + (243 - c) * (1 - weight) * 0.5) for c in ink))
                x += gw
            x += size * 0.5
    ml, mr = 150, w - 150
    line(ml, 150, ml + 520, 24, 1.0)                              # heading
    d.line([ml, 205, mr, 205], fill=(120, 116, 112), width=2)
    y = 262
    for para in range(7):
        rows = r.randint(3, 6)
        if para in (2, 5):                                         # a numbered clause: a marker block and an indent
            d.rectangle([ml, y + 3, ml + 16, y + 17], fill=ink)
        for i in range(rows):
            x0 = ml + (46 if para in (2, 5) else 0) + (38 if i == 0 and para not in (2, 5) else 0)
            x1 = mr - (r.randint(160, 560) if i == rows - 1 else 0)
            line(x0, y, x1, 14, 0.92); y += 30
        y += 22
    sy = 1470
    d.line([760, sy, mr, sy], fill=(70, 68, 72), width=3)        # the signature line
    line(760, sy + 22, 980, 11, 0.8)
    d.line([ml, sy, ml + 300, sy], fill=(70, 68, 72), width=3)   # a second line on the left, above the seal
    # the ink flourish: loops that spell nothing (blue-black), drawn as a smooth parametric curve
    pts = []
    for i in range(400):
        t = i / 399
        x = 790 + 250 * t + 34 * math.sin(2 * math.pi * 3.2 * t + 0.4) * (1 - 0.5 * t)
        yy = sy - 34 - 30 * math.sin(2 * math.pi * 2.6 * t) * (1 - 0.35 * t) - 16 * math.sin(2 * math.pi * 6.1 * t) * (1 - t)
        pts.append((x, yy))
    pts += [(1040 + 60 * k / 30, sy - 20 + 14 * math.sin(k / 30 * 2.4)) for k in range(31)]
    for i in range(len(pts) - 1):
        wdt = 3 + int(2 * abs(math.sin(i * 0.05)))
        d.line([pts[i], pts[i + 1]], fill=(24, 34, 78), width=wdt)
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    arr = np.asarray(im).astype(np.float32)
    rs = np.random.RandomState(seed); arr += rs.normal(0, 1.6, arr.shape[:2])[..., None]       # paper tooth
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(path)

def paper_mat(name, img_path=None):
    m, N, L, b = new_mat(name)
    if img_path:
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(img_path); t.extension = 'EXTEND'
        L.new(t.outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = lin("#f1ede3")
    b.inputs["Roughness"].default_value = 0.92; b.inputs["Sheen Weight"].default_value = 0.0
    b.inputs["Specular IOR Level"].default_value = 0.06      # at this low angle a glossier sheet mirrors the lamp and washes the type out
    b.inputs["Subsurface Weight"].default_value = 0.12; b.inputs["Subsurface Radius"].default_value = (0.002, 0.0017, 0.0012)
    b.inputs["Subsurface Scale"].default_value = 0.6
    tc = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 2600.0; n.inputs["Detail"].default_value = 2.0
    L.new(tc.outputs["Object"], n.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.22; bp.inputs["Distance"].default_value = 0.00006
    L.new(n.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def metal_mat(name, col, rough=0.2, scratch=0.0):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = col; b.inputs["Metallic"].default_value = 1.0; b.inputs["Roughness"].default_value = rough
    if scratch:
        tc = N.new("ShaderNodeTexCoord"); n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 900.0; n.inputs["Detail"].default_value = 4.0
        L.new(tc.outputs["Object"], n.inputs["Vector"])
        rr = N.new("ShaderNodeMapRange"); rr.inputs[3].default_value = max(0.02, rough - scratch); rr.inputs[4].default_value = rough + scratch
        L.new(n.outputs["Fac"], rr.inputs[0]); L.new(rr.outputs[0], b.inputs["Roughness"])
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08; bp.inputs["Distance"].default_value = 0.00003
        L.new(n.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

def lacquer_mat(name, col):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = 0.22
    b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.035
    return m

def leather_mat(name, col):
    m, N, L, b = new_mat(name)
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = 0.5
    tc = N.new("ShaderNodeTexCoord"); v = N.new("ShaderNodeTexVoronoi"); v.inputs["Scale"].default_value = 900.0
    L.new(tc.outputs["Object"], v.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.35; bp.inputs["Distance"].default_value = 0.00025
    L.new(v.outputs["Distance"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m

GOLD = (1.0, 0.72, 0.29, 1.0)        # linear reflectance of gold
BRASS = (0.83, 0.62, 0.30, 1.0)

# ── the desk ─────────────────────────────────────────────────────────────────
add_obj("desk", [(-1.6, -1.2, 0), (1.6, -1.2, 0), (1.6, 1.8, 0), (-1.6, 1.8, 0)], [(0, 1, 2, 3)], wood_mat(), smooth=False)

# ── the pages ────────────────────────────────────────────────────────────────
PW, PH = 0.210, 0.297
page_png = os.path.join(TEX, "page.png")
page_image(page_png)
def sheet(name, z, rot, off, mat, lift=0.0, seed=1):
    nx, ny = 42, 60; r = random.Random(seed); ph1, ph2 = r.uniform(0, 6.28), r.uniform(0, 6.28)
    verts, faces, uvs = [], [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            x, y = (u - 0.5) * PW, (v - 0.5) * PH
            zz = z + 0.00035 * math.sin(7 * u + ph1) * math.sin(5 * v + ph2)             # sheets never lie dead flat
            c = max(0.0, u + v - 1.55) / 0.45                                            # the far right corner lifts
            zz += lift * c * c
            verts.append((x, y, zz)); uvs.append((u, v))
    for j in range(ny):
        for i in range(nx):
            a = j * (nx + 1) + i; faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    o = add_obj(name, verts, faces, mat, uvs=uvs)
    s = o.modifiers.new("thick", 'SOLIDIFY'); s.thickness = 0.00011; s.offset = 1.0
    o.rotation_euler = (0, 0, rot); o.location = (off[0], off[1], 0)
    return o
plain = paper_mat("paper")
sheet("sheet3", 0.00040, math.radians(-3.5), (0.006, 0.004), plain, seed=3)
sheet("sheet2", 0.00125,     # 0.85 mm apart: closer than the sheets' own waviness and a lower sheet shows through the top one
       math.radians(2.2), (-0.004, -0.003), plain, seed=2)
ROT = math.radians(-6.0)
top = sheet("top", 0.00210, ROT, (0.0, 0.0), paper_mat("paper_top", page_png), lift=0.007, seed=1)
def on_page(px, py, z=0.0):
    """Page coordinates (metres from the page centre, +y up the page) to world."""
    c, s = math.cos(ROT), math.sin(ROT)
    return Vector((px * c - py * s, px * s + py * c, z))

# ── the seal: gold foil, embossed in real geometry ───────────────────────────
def seal(center, R=0.0235, t=0.00055):
    na, nr = 720, 120; verts, faces = [], []
    for j in range(nr + 1):
        q = j / nr
        for i in range(na):
            a = 2 * math.pi * i / na
            edge = 1.0 + 0.045 * (0.5 + 0.5 * math.cos(36 * a)) ** 1.5                  # the notched (scalloped) rim
            r = q * R * edge
            z = t
            if q > 0.985: z = t * max(0.0, (1.0 - q) / 0.015)                             # the rim rolls down to the page
            if 0.66 < q < 0.95:                                                          # radial ridges
                w = math.sin(math.pi * (q - 0.66) / 0.29)
                z += 0.00034 * w * (0.5 + 0.5 * math.cos(72 * a))
            for rc, wd, hh in ((0.60, 0.022, 0.00030), (0.53, 0.014, 0.00020), (0.20, 0.016, 0.00018)):   # raised rings
                z += hh * math.exp(-((q - rc) / wd) ** 2)
            if q < 0.47: z += 0.00012 * (1 - (q / 0.47) ** 2)                            # a shallow dome
            verts.append((r * math.cos(a), r * math.sin(a), z))
    for j in range(nr):
        for i in range(na):
            a, b = j * na + i, j * na + (i + 1) % na
            faces.append((a, b, b + na, a + na))
    o = add_obj("seal", verts, faces, metal_mat("goldfoil", GOLD, rough=0.19, scratch=0.07)); o.location = center
    return o
SEAL_P = on_page(-0.052, -0.098, 0.00235)
seal(SEAL_P)

# ── the pen: capped, black lacquer with gold trim, lying across the lower right of the page ──────────────────────
black = lacquer_mat("lacquer", "#060608"); gold = metal_mat("gold", GOLD, rough=0.12, scratch=0.03)
pen = bpy.data.objects.new("pen", None); sc.collection.objects.link(pen)
def part(name, profile, mat):
    o = lathe(name, profile, mat); o.parent = pen; return o
part("barrel", [(0.000, 0.0030), (0.002, 0.0046), (0.006, 0.0052), (0.060, 0.0058), (0.064, 0.0058)], black)
part("ring1", [(0.064, 0.0061), (0.0655, 0.0063), (0.067, 0.0061)], gold)
part("cap", [(0.067, 0.0064), (0.126, 0.0066), (0.132, 0.0060), (0.136, 0.0046), (0.138, 0.0028)], black)
part("ring2", [(0.0700, 0.0067), (0.0745, 0.0069), (0.0790, 0.0067)], gold)
part("tail", [(-0.0015, 0.0020), (0.000, 0.0031), (0.0018, 0.0046)], gold)
clip = box("clip", (0.046, 0.0034, 0.0011), (0.106, 0.0, 0.0077), gold, bevel=0.0004); clip.parent = pen
clipb = box("clip_ball", (0.005, 0.0040, 0.0022), (0.085, 0.0, 0.0070), gold, bevel=0.0009); clipb.parent = pen
pen.location = on_page(-0.022, -0.150, 0.0086); pen.rotation_euler = (math.radians(4), 0, ROT + math.radians(13))

# ── what gives the shot depth ────────────────────────────────────────────────
brass = metal_mat("brass", BRASS, rough=0.28, scratch=0.08)
lb = lathe("lamp_base", [(0.0, 0.085), (0.004, 0.088), (0.016, 0.084), (0.022, 0.060), (0.026, 0.018), (0.30, 0.011)], brass, seg=96, axis='Z')
lb.location = (-0.27, 0.36, 0.0)
book1 = box("book1", (0.17, 0.24, 0.034), (0.26, 0.42, 0.017), leather_mat("book_a", "#1b2430"), bevel=0.003, rot=math.radians(-12))
book2 = box("book2", (0.16, 0.225, 0.028), (0.265, 0.425, 0.048), leather_mat("book_b", "#3a1d14"), bevel=0.003, rot=math.radians(-4))
pages = box("book_pages", (0.158, 0.215, 0.022), (0.262, 0.418, 0.048), plain, rot=math.radians(-4))
glass_m, GN, GL, gb = new_mat("glass"); gb.inputs["Transmission Weight"].default_value = 1.0; gb.inputs["Roughness"].default_value = 0.02; gb.inputs["IOR"].default_value = 1.5
tumbler = lathe("tumbler", [(0.0, 0.030), (0.004, 0.034), (0.085, 0.037), (0.085, 0.0345), (0.008, 0.0315), (0.008, 0.0)], glass_m, seg=96, axis='Z')
tumbler.location = (0.06, 0.52, 0.0)

# ── light: a warm desk lamp, a cool window, a small warm kicker ───────────────
def area(name, col, energy, size, loc, target, sy=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
KEY_E = 7.5
key = area("key", (1.0, 0.80, 0.58), KEY_E, 0.16, (-0.24, 0.20, 0.36), tuple(SEAL_P), sy=0.10)
area("window", (0.72, 0.84, 1.0), 3.0, 0.9, (0.70, -0.30, 0.55), (0.0, -0.05, 0.0), sy=0.6)
area("kicker", (1.0, 0.72, 0.42), 0.7, 0.08, (0.30, -0.02, 0.07), tuple(SEAL_P))
# a far window for the background bokeh and the lacquer's reflection (seen by the camera, soft)
wm, WN, WL, wb = new_mat("window_glow"); em = WN.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (0.70, 0.83, 1.0, 1.0); em.inputs["Strength"].default_value = 1.1
WL.new(em.outputs[0], WN["Material Output"].inputs["Surface"])
for k, x in enumerate((-0.55, 0.0, 0.55)):
    box("pane%d" % k, (0.42, 0.02, 0.9), (0.35 + x, 2.3, 0.75), wm)

wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.020, 0.018, 0.016, 1.0); wd.node_tree.nodes["Background"].inputs[1].default_value = 1.0

# ── camera: a closed ellipse, keyed on every frame ───────────────────────────
cam = bpy.data.cameras.new("cam"); cam.lens = 60; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.aperture_fstop = 4.0; cam.dof.aperture_blades = 9
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
TGT = on_page(-0.004, -0.098, 0.003)
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF
    push = 0.5 - 0.5 * math.cos(ph)                                   # 0 at frame 1, 1 at frame 151
    loc = TGT + Vector((0.055 * math.sin(ph) - 0.015, -0.350 + 0.060 * push, 0.158 - 0.020 * push))
    tgt = TGT + Vector((0.008 * math.sin(ph) - 0.006 * push, 0.004 * push, 0))
    return loc, (tgt - loc).to_track_quat('-Z', 'Y').to_euler(), (SEAL_P.lerp(TGT, 0.45) - loc).length
prev = None
for f in range(0, NF + 3):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy()
    co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    key.data.energy = KEY_E * (1.0 + 0.03 * math.sin(2 * math.pi * (f - 1) / NF * 2)); key.data.keyframe_insert("energy", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 8.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.04; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 6; cy.diffuse_bounces = 2; cy.glossy_bounces = 3; cy.transmission_bounces = 6; cy.transparent_max_bounces = 4
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
