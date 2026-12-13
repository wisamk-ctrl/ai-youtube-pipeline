"""usage-bill-printer: a thermal receipt printer on a steel shelf bolted to the end of a server rack keeps feeding a
blank receipt strip that curls over, hangs to the floor and gathers in a loose pile. Built from nothing, Cycles.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--check]
Frames are 1-based; a clip is frames 1..300 (30 fps, 10 s). SEAMLESS LOOP: every animated value is a periodic
function of the frame with period 300, keyed on every frame from -2 to 304 (so motion blur matches at the seam).
- Five feed cycles per loop (every 2 s): a soft cyan pulse runs down the light bar on the rack door to printer
  height, the printer's gold status lamp brightens and the strip feeds 6 cm. The feed is a scroll of the paper
  texture along the hanging strip (ruled blocks repeat every 30 cm = 5 feeds), so 10 s of feed is exactly one
  texture period. The strip also gives a small push-and-settle sway each feed (a shape key, zero at both ends).
- The camera is a slow crane: from the rack lamp and the paper curl at the printer down to the pile on the floor
  (mid loop) and back up, focus pulling with it (one cosine cycle).
No text, logos or faces: the receipt carries only faint grey ruled blocks.
--preview : 960x540, 16 samples.  --check : build only, print where key points land in frame.
"""
import argparse, math, os, random, time
import numpy as np
import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="frames"); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--check", action="store_true")
ap.add_argument("--threads", type=int, default=0); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--no-post", action="store_true")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex"); os.makedirs(TEX, exist_ok=True)

FPS, NF, TAU = 30, 300, 2 * math.pi
NPULSE = 5; CYC = NF / FPS / NPULSE            # 2.0 s per feed cycle
FEED = 0.06; PERIOD = FEED * NPULSE            # 6 cm per feed, texture period 30 cm
PW = 0.080                                     # paper width (80 mm roll)
PHASE = 0.60                                   # s: where in the feed cycle frame 1 sits

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
try: bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'
except Exception: pass

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def smooth(x):
    x = min(max(x, 0.0), 1.0); return x * x * (3 - 2 * x)

# =====================================================================================================================
# receipt texture (PIL/numpy): faint thermal-grey ruled blocks only, no glyphs. 4 px/mm, one 30 cm period.
# =====================================================================================================================
def make_receipt():
    from PIL import Image, ImageFilter
    path = os.path.join(TEX, "receipt.png")
    PX = 4; Wp, Hp = int(PW * 1000 * PX), int(PERIOD * 1000 * PX)          # 320 x 1200
    ink = np.zeros((Hp, Wp), np.float32); r = random.Random(11)
    def bar(y0, h, x0, x1, v=1.0):
        ink[int(y0 * PX):int((y0 + h) * PX), int(x0 * PX):int(x1 * PX)] = np.maximum(
            ink[int(y0 * PX):int((y0 + h) * PX), int(x0 * PX):int(x1 * PX)], v)
    def dashes(y):
        x = 5.0
        while x < 75: bar(y, 0.45, x, min(x + 1.6, 75)); x += 2.6
    for rec in range(2):                                  # two receipts per period (15 cm each), unequal content
        y = 8.0 + rec * 150.0
        bar(y, 3.2, 26, 54, 0.9); y += 5.5                # header block (plain bar, no logo)
        bar(y, 1.1, 30, 50, 0.6); y += 4.5
        dashes(y); y += 4.0
        for i in range(r.randint(14, 18) if rec == 0 else r.randint(9, 12)):
            bar(y, 1.15, 6, 6 + r.uniform(14, 38), 0.75)
            bar(y, 1.15, 74 - r.uniform(7, 12), 74, 0.75)
            y += 3.3 + (1.6 if r.random() < 0.15 else 0)
        dashes(y + 0.5); y += 4.5
        bar(y, 2.2, 6, 30, 1.0); bar(y, 2.2, 56, 74, 1.0); y += 6.0      # the total row: heavier
        dashes(y); y += 5.0
        for i in range(3): bar(y, 0.9, 12, 68 - r.uniform(0, 20), 0.5); y += 2.8
    assert y < PERIOD * 1000 - 6, y
    img = Image.fromarray((ink * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.9))
    a = np.asarray(img).astype(np.float32) / 255.0
    rng = np.random.default_rng(3)                        # thermal fade: uneven head heat across and along the strip
    fade = 0.72 + 0.28 * np.interp(np.arange(Wp), np.linspace(0, Wp, 9), rng.uniform(0.4, 1.0, 9))[None, :]
    vv_ = rng.random(30); along = np.interp(np.arange(Hp), np.linspace(0, Hp, 31), np.r_[vv_, vv_[0]])   # periodic
    a = a * fade * (0.86 + 0.14 * along[:, None])
    out = (255 - a * 255).clip(0, 255).astype(np.uint8)  # white = paper, darker = ink
    tmp = path + ".%d.tmp" % os.getpid(); Image.fromarray(out).save(tmp, "PNG"); os.replace(tmp, path)
    return path
RECEIPT = make_receipt()

# =====================================================================================================================
# materials
# =====================================================================================================================
def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

def node(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        if k == "op": n.operation = v
        elif k == "dt": n.data_type = v
        elif k == "blend": n.blend_type = v
        else: n.inputs[k].default_value = v
    return n

def maprange(nt, src, a, b, c, d):
    n = node(nt, "ShaderNodeMapRange"); n.inputs[1].default_value = a; n.inputs[2].default_value = b
    n.inputs[3].default_value = c; n.inputs[4].default_value = d; nt.links.new(src, n.inputs[0]); return n.outputs[0]

def wear(m, scale=40.0, lo=0.3, hi=0.6, dust=0.0, dustcol="#6a6a70", bump=0.0, bscale=400.0, low_dust=0.0):
    """roughness variation (smudges, wipe marks), dust on up-facing faces (and near the floor), fine surface bump"""
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    nz = node(nt, "ShaderNodeTexNoise", Scale=scale, Detail=2.0, Roughness=0.6); L.new(tc.outputs["Object"], nz.inputs["Vector"])
    L.new(maprange(nt, nz.outputs[0], 0.35, 0.7, lo, hi), b.inputs["Roughness"])
    base = b.inputs["Base Color"].default_value[:]
    if dust or low_dust:
        geo = N.new("ShaderNodeNewGeometry"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], sep.inputs[0])
        up = maprange(nt, sep.outputs[2], 0.55, 0.95, 0.0, dust)
        pos = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Position"], pos.inputs[0])
        low = maprange(nt, pos.outputs[2], 0.02, 0.22, low_dust, 0.0)
        ad = node(nt, "ShaderNodeMath", op='ADD'); L.new(up, ad.inputs[0]); L.new(low, ad.inputs[1])
        dn = node(nt, "ShaderNodeTexNoise", Scale=scale * 12, Detail=2.0, Roughness=0.7); L.new(tc.outputs["Object"], dn.inputs["Vector"])
        k = node(nt, "ShaderNodeMath", op='MULTIPLY'); L.new(ad.outputs[0], k.inputs[0]); L.new(maprange(nt, dn.outputs[0], 0.4, 0.65, 0.0, 1.0), k.inputs[1])
        mx = node(nt, "ShaderNodeMix", dt='RGBA'); mx.inputs[6].default_value = base; mx.inputs[7].default_value = lin(dustcol)
        L.new(k.outputs[0], mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    if bump:
        fb = node(nt, "ShaderNodeTexNoise", Scale=bscale, Detail=2.0); L.new(tc.outputs["Object"], fb.inputs["Vector"])
        bp = node(nt, "ShaderNodeBump", Strength=bump, Distance=0.0005); L.new(fb.outputs[0], bp.inputs["Height"])
        L.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m

def hole_mask(nt, scale, radius, plane="XZ"):
    """1 inside the holes of a regular round-hole grid on a plane of object space (cheap math, no voronoi)"""
    N, L = nt.nodes, nt.links
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); com = N.new("ShaderNodeCombineXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])
    a, b = {"YZ": (1, 2), "XY": (0, 1), "XZ": (0, 2)}[plane]
    L.new(sep.outputs[a], com.inputs[0]); L.new(sep.outputs[b], com.inputs[1])
    s = node(nt, "ShaderNodeVectorMath", op='SCALE'); s.inputs["Scale"].default_value = scale; L.new(com.outputs[0], s.inputs[0])
    fr = node(nt, "ShaderNodeVectorMath", op='FRACTION'); L.new(s.outputs[0], fr.inputs[0])
    sub = node(nt, "ShaderNodeVectorMath", op='SUBTRACT'); sub.inputs[1].default_value = (0.5, 0.5, 0.0); L.new(fr.outputs[0], sub.inputs[0])
    ln = node(nt, "ShaderNodeVectorMath", op='LENGTH'); L.new(sub.outputs[0], ln.inputs[0])
    return maprange(nt, ln.outputs["Value"], radius + 0.03, radius - 0.03, 0.0, 1.0)

def perforated_door(name, col):
    m = wear(mat(name, col, 0.55, 0.35), 25.0, 0.45, 0.68, dust=0.4); nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    hole = hole_mask(nt, 150.0, 0.34)
    cd = N.new("ShaderNodeCameraData"); far = maprange(nt, cd.outputs["View Distance"], 2.0, 3.0, 0.0, 1.0)
    near = node(nt, "ShaderNodeMath", op='SUBTRACT'); near.inputs[0].default_value = 1.0; L.new(far, near.inputs[1])
    op = node(nt, "ShaderNodeMath", op='MULTIPLY'); L.new(hole, op.inputs[0]); L.new(near.outputs[0], op.inputs[1])
    dk = node(nt, "ShaderNodeMix", dt='RGBA'); dk.inputs[7].default_value = (0.004, 0.004, 0.006, 1)
    if b.inputs["Base Color"].links: L.new(b.inputs["Base Color"].links[0].from_socket, dk.inputs[6])
    else: dk.inputs[6].default_value = lin(col)
    L.new(hole, dk.inputs[0]); L.new(dk.outputs[2], b.inputs["Base Color"])
    tr = N.new("ShaderNodeBsdfTransparent"); mx = N.new("ShaderNodeMixShader")
    L.new(op.outputs[0], mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], N["Material Output"].inputs["Surface"])
    return m

def perforated_bezel(name, col, scale):
    m = mat(name, col, 0.38, 0.85); nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    hole = hole_mask(nt, scale, 0.33, plane="XZ")
    mx = node(nt, "ShaderNodeMix", dt='RGBA'); mx.inputs[6].default_value = lin(col); mx.inputs[7].default_value = (0.002, 0.002, 0.003, 1)
    nt.links.new(hole, mx.inputs[0]); nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    return m

def galvanised(name):
    """hot-dip galvanised sheet: spangle cells with varying roughness/tint, scuffs"""
    m = mat(name, "#a7abb2", 0.35, 1.0); nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    vo = node(nt, "ShaderNodeTexVoronoi", Scale=170.0); L.new(tc.outputs["Object"], vo.inputs["Vector"])
    L.new(maprange(nt, vo.outputs["Color"], 0.0, 1.0, 0.33, 0.37), b.inputs["Roughness"])
    mx = node(nt, "ShaderNodeMix", dt='RGBA'); mx.inputs[6].default_value = lin("#a4a8ae"); mx.inputs[7].default_value = lin("#acafb5")
    L.new(vo.outputs["Distance"], mx.inputs[0])
    nz = node(nt, "ShaderNodeTexNoise", Scale=18.0, Detail=2.0); L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mx2 = node(nt, "ShaderNodeMix", dt='RGBA'); mx2.inputs[7].default_value = lin("#6d7078")
    L.new(mx.outputs[2], mx2.inputs[6]); L.new(maprange(nt, nz.outputs[0], 0.55, 0.75, 0.0, 0.6), mx2.inputs[0])
    L.new(mx2.outputs[2], b.inputs["Base Color"])
    return m

def paper_mat(name, scroll=None, tint=0.0):
    """thermal paper: coated (slight sheen), faint grey print from the receipt texture, a little translucency"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.42; b.inputs["Specular IOR Level"].default_value = 0.45
    uv = N.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs["UV"], sep.inputs[0])
    vv = sep.outputs[1]
    if scroll is not None:
        ad = node(nt, "ShaderNodeMath", op='ADD'); L.new(sep.outputs[1], ad.inputs[0]); L.new(scroll.outputs[0] if hasattr(scroll, "outputs") else scroll, ad.inputs[1]); vv = ad.outputs[0]
    com = N.new("ShaderNodeCombineXYZ"); L.new(sep.outputs[0], com.inputs[0]); L.new(vv, com.inputs[1])
    im = N.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(RECEIPT, check_existing=True); im.extension = 'REPEAT'
    im.interpolation = 'Cubic'; im.image.colorspace_settings.name = 'Non-Color'; L.new(com.outputs[0], im.inputs["Vector"])
    ink = maprange(nt, im.outputs["Color"], 1.0, 0.0, 0.0, 0.42)            # faint
    paper = lin("#efeee8"); old = lin("#ddd9cd")
    oi = N.new("ShaderNodeObjectInfo")
    tn = node(nt, "ShaderNodeMix", dt='RGBA'); tn.inputs[6].default_value = paper; tn.inputs[7].default_value = old
    tfac = maprange(nt, oi.outputs["Random"], 0.0, 1.0, tint * 0.3, tint); L.new(tfac, tn.inputs[0])
    mx = node(nt, "ShaderNodeMix", dt='RGBA'); mx.inputs[7].default_value = lin("#5f5f66")
    L.new(tn.outputs[2], mx.inputs[6]); L.new(ink, mx.inputs[0]); L.new(mx.outputs[2], b.inputs["Base Color"])
    tc = N.new("ShaderNodeTexCoord")                    # paper fibre and handling crinkle
    fb = node(nt, "ShaderNodeTexNoise", Scale=2500.0, Detail=1.0); L.new(tc.outputs["Object"], fb.inputs["Vector"])
    cr = node(nt, "ShaderNodeTexNoise", Scale=40.0, Detail=2.0, Roughness=0.7); L.new(tc.outputs["Object"], cr.inputs["Vector"])
    hs = node(nt, "ShaderNodeMath", op='MULTIPLY_ADD'); L.new(cr.outputs[0], hs.inputs[0]); hs.inputs[1].default_value = 0.6; L.new(fb.outputs[0], hs.inputs[2])
    bp = node(nt, "ShaderNodeBump", Strength=0.12, Distance=0.0003); L.new(hs.outputs[0], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    L.new(maprange(nt, cr.outputs[0], 0.3, 0.7, 0.36, 0.5), b.inputs["Roughness"])
    tl = N.new("ShaderNodeBsdfTranslucent"); tl.inputs["Color"].default_value = lin("#f3e9d6"); L.new(bp.outputs["Normal"], tl.inputs["Normal"])
    ms = N.new("ShaderNodeMixShader"); ms.inputs[0].default_value = 0.22
    L.new(b.outputs[0], ms.inputs[1]); L.new(tl.outputs[0], ms.inputs[2]); L.new(ms.outputs[0], N["Material Output"].inputs["Surface"])
    return m

def emit_mat(name, col, strength, sample=False):
    m = mat(name, "#000000", 0.4, 0.0, col, strength)
    if not sample: m.cycles.emission_sampling = 'NONE'
    return m

# =====================================================================================================================
# mesh builder
# =====================================================================================================================
class MB:
    def __init__(s): s.v, s.f, s.mi = [], [], []
    def box(s, x0, x1, y0, y1, z0, z1, m=0):
        o = len(s.v)
        s.v += [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            s.f.append(tuple(o + i for i in f)); s.mi.append(m)
    def cyl(s, c, r, h, axis='z', n=16, m=0):
        o = len(s.v); cx, cy, cz = c
        for k in range(n):
            a = TAU * k / n; u, v = r * math.cos(a), r * math.sin(a)
            for t in (0, h):
                s.v.append({'z': (cx + u, cy + v, cz + t), 'y': (cx + u, cy + t, cz + v), 'x': (cx + t, cy + u, cz + v)}[axis])
        for k in range(n):
            a0, a1 = o + 2 * k, o + 2 * ((k + 1) % n)
            s.f.append((a0, a1, a1 + 1, a0 + 1)); s.mi.append(m)
        s.f.append(tuple(o + 2 * k for k in range(n))[::-1]); s.mi.append(m)
        s.f.append(tuple(o + 2 * k + 1 for k in range(n))); s.mi.append(m)
    def obj(s, name, mats, coll=None, bevel=0.0, seg=2, smooth=True):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        for m in mats: me.materials.append(m)
        for p, i in zip(me.polygons, s.mi): p.material_index = i
        o = bpy.data.objects.new(name, me); (coll or sc.collection).objects.link(o)
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = seg; md.limit_method = 'ANGLE'; md.harden_normals = True
            if smooth:
                for p in me.polygons: p.use_smooth = True
        return o

def instance(coll, loc, rot=(0, 0, 0)):
    e = bpy.data.objects.new("i", None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = rot; sc.collection.objects.link(e); return e

# =====================================================================================================================
# racks (template local frame: front at x=0 facing +x, depth -x, width along y; placed rotated -90 deg so fronts face -y)
# =====================================================================================================================
M = dict(
    frame=wear(mat("frame", "#141419", 0.55, 0.45), 18.0, 0.45, 0.7, dust=0.5),
    bez=perforated_bezel("bezel", "#4a4e5a", 240.0), bez2=perforated_bezel("bezel2", "#202129", 320.0),
    rail=mat("rail", "#9a9ca6", 0.3, 1.0), handle=mat("handle", "#d0d2da", 0.22, 1.0), blank=mat("blank", "#111117", 0.6, 0.2),
    ledc=emit_mat("ledc", "#22D3EE", 60), ledb=emit_mat("ledb", "#3B82F6", 60), leda=emit_mat("leda", "#F59E0B", 50),
    door=perforated_door("door", "#1a1a20"), doorframe=wear(mat("doorframe", "#121216", 0.55, 0.4), 20.0, 0.45, 0.7, dust=0.4),
    cab_g=mat("cab_g", "#26282e", 0.6), cab_b=mat("cab_b", "#1b2b5e", 0.6), cab_a=mat("cab_a", "#5a3f14", 0.6), mgr=mat("mgr", "#0e0e12", 0.6, 0.3),
)
RMATS = list(M.keys()); RI = {k: i for i, k in enumerate(RMATS)}
U = 0.0445; RW = 0.6

def make_rack(seed, door=True):
    r = random.Random(seed); mb, dm = MB(), MB(); D, Wd, Hh = 1.1, RW, 2.1
    B = lambda k, *a: mb.box(*a, RI[k]); Dd = lambda k, *a: dm.box(*a, RI[k])
    B("frame", -D, -0.03, -Wd/2, Wd/2, 0, Hh)
    B("frame", -0.03, 0.0, -Wd/2, -Wd/2 + 0.025, 0, Hh); B("frame", -0.03, 0.0, Wd/2 - 0.025, Wd/2, 0, Hh)
    B("frame", -0.03, 0.0, -Wd/2, Wd/2, Hh - 0.08, Hh); B("frame", -0.03, 0.0, -Wd/2, Wd/2, 0, 0.09)
    B("rail", -0.045, -0.02, -0.262, -0.245, 0.09, Hh - 0.08); B("rail", -0.045, -0.02, 0.245, 0.262, 0.09, Hh - 0.08)
    z = 0.10
    while z < Hh - 0.12:
        u = r.choice([1, 1, 2, 2, 2, 4]); h = u * U
        if z + h > Hh - 0.1: break
        if r.random() < 0.12: B("blank", -0.035, -0.022, -0.245, 0.245, z + 0.001, z + h - 0.001)
        else:
            B("bez" if r.random() < 0.6 else "bez2", -0.04, -0.012, -0.243, 0.243, z + 0.0015, z + h - 0.0015)
            B("handle", -0.012, 0.004, -0.243, -0.226, z + 0.004, z + h - 0.004); B("handle", -0.012, 0.004, 0.226, 0.243, z + 0.004, z + h - 0.004)
            for k in range(r.randint(1, 4)):
                y = -0.215 + k * 0.012
                if r.random() < 0.85:
                    B("leda" if r.random() < 0.15 else ("ledc" if r.random() < 0.55 else "ledb"), -0.012, -0.008, y, y + 0.004, z + h - 0.012, z + h - 0.009)
            if not door:
                for k in range(r.randint(0, 4)):
                    y = r.uniform(-0.05, 0.2); cm = r.choice(["cab_g", "cab_g", "cab_b", "cab_a"])
                    B(cm, -0.006, -0.002, y, 0.27, z + h * 0.5 - 0.0015, z + h * 0.5 + 0.0015)
        z += h
    coll = bpy.data.collections.new("rack%d" % seed); mats = [M[k] for k in RMATS]
    if not door:
        B("mgr", -0.03, 0.01, 0.262, 0.29, 0.1, Hh - 0.08)
        for k in range(6): B(["cab_g", "cab_b", "cab_g", "cab_a", "cab_g", "cab_b"][k], -0.004, 0.0, 0.265 + k * 0.004, 0.268 + k * 0.004, 0.1, Hh - 0.1)
        mb.obj("cab%d" % seed, mats, coll, bevel=0.0012); return coll
    Dd("door", 0.020, 0.023, -Wd/2 + 0.03, Wd/2 - 0.03, 0.12, Hh - 0.10)
    B("doorframe", 0.018, 0.026, -Wd/2 + 0.01, -Wd/2 + 0.03, 0.10, Hh - 0.08); B("doorframe", 0.018, 0.026, Wd/2 - 0.03, Wd/2 - 0.01, 0.10, Hh - 0.08)
    B("doorframe", 0.018, 0.026, -Wd/2 + 0.01, Wd/2 - 0.01, 0.10, 0.12); B("doorframe", 0.018, 0.026, -Wd/2 + 0.01, Wd/2 - 0.01, Hh - 0.10, Hh - 0.08)
    B("handle", 0.026, 0.040, -Wd/2 + 0.045, -Wd/2 + 0.06, 0.95, 1.25)
    mb.obj("cab%d" % seed, mats, coll, bevel=0.0012); dm.obj("door%d" % seed, mats, coll)
    return coll

ROT = (0, 0, -math.pi / 2)
hero_rack = make_rack(1, door=False)
protos = [make_rack(s, door=False) for s in (2, 3, 4)] + [make_rack(5, door=True)]
instance(hero_rack, (0.3, 0.0, 0.0), ROT)                               # row A: x 0..6, fronts at y=0 facing -y
for i in range(1, 10): instance(protos[(i * 7) % 4], (0.3 + i * RW, 0.0, 0.0), ROT)
for i in range(-6, 8): instance(protos[(i * 5 + 1) % 4], (0.3 + i * RW, 2.6, 0.0), ROT)   # row B across the main aisle

# hero rack: detailed side panel (x=0 plane, facing -x) with a seam, lock and dust low down
M_SIDE = wear(mat("side", "#16161b", 0.5, 0.3), 9.0, 0.32, 0.62, dust=0.6, low_dust=0.35, bump=0.25, bscale=900.0)
M_LOCK = mat("lock", "#b9bcc4", 0.25, 1.0)
mb = MB()
mb.box(-0.006, 0.0, 0.02, 1.08, 0.10, 1.02, 0); mb.box(-0.006, 0.0, 0.02, 1.08, 1.025, 2.02, 0)
mb.box(-0.010, -0.006, 0.50, 0.53, 1.55, 1.64, 0); mb.cyl((-0.011, 0.515, 1.62), 0.007, 0.004, 'x', 16, 1)
mb.box(-0.010, -0.006, 0.50, 0.53, 0.55, 0.64, 0); mb.cyl((-0.011, 0.515, 0.62), 0.007, 0.004, 'x', 16, 1)
mb.obj("sidepanel", [M_SIDE, M_LOCK], bevel=0.0015)

# cyan light bar on the hero door's left stile: aluminium channel + diffuser, pulse travels down to printer height
M_ALU = wear(mat("alu", "#b4b7bd", 0.3, 1.0), 60.0, 0.22, 0.38)
pulse_z = None
def bar_mat():
    global pulse_z, pulse_env
    m = mat("lightbar", "#cfe9ef", 0.3, 0.0, "#22D3EE", 1.0); m.cycles.emission_sampling = 'NONE'
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    b.inputs["Transmission Weight"].default_value = 0.0
    pulse_z = N.new("ShaderNodeValue"); pulse_z.label = "pulse_z"; pulse_env = N.new("ShaderNodeValue"); pulse_env.label = "pulse_env"
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sp.inputs[0])
    d = node(nt, "ShaderNodeMath", op='SUBTRACT'); L.new(sp.outputs[2], d.inputs[0]); L.new(pulse_z.outputs[0], d.inputs[1])
    q = node(nt, "ShaderNodeMath", op='DIVIDE'); L.new(d.outputs[0], q.inputs[0]); q.inputs[1].default_value = 0.09
    q2 = node(nt, "ShaderNodeMath", op='MULTIPLY'); L.new(q.outputs[0], q2.inputs[0]); L.new(q.outputs[0], q2.inputs[1])
    ng = node(nt, "ShaderNodeMath", op='MULTIPLY'); L.new(q2.outputs[0], ng.inputs[0]); ng.inputs[1].default_value = -1.0
    ex = node(nt, "ShaderNodeMath", op='EXPONENT'); L.new(ng.outputs[0], ex.inputs[0])
    e2 = node(nt, "ShaderNodeMath", op='MULTIPLY'); L.new(ex.outputs[0], e2.inputs[0]); L.new(pulse_env.outputs[0], e2.inputs[1])
    st = node(nt, "ShaderNodeMath", op='MULTIPLY_ADD'); L.new(e2.outputs[0], st.inputs[0]); st.inputs[1].default_value = 34.0; st.inputs[2].default_value = 0.55
    L.new(st.outputs[0], b.inputs["Emission Strength"])
    return m
M_BAR = bar_mat()
mb = MB()
BX = 0.016
mb.box(BX - 0.008, BX + 0.008, -0.040, -0.026, 0.22, 2.0, 0)
mb.obj("barchannel", [M_ALU], bevel=0.0012)
mb = MB(); mb.box(BX - 0.0055, BX + 0.0055, -0.0415, -0.039, 0.23, 1.99, 0); mb.obj("bardiffuser", [M_BAR], bevel=0.0008)

# =====================================================================================================================
# shelf (galvanised folded sheet) bolted to the side panel, and the printer on it
# =====================================================================================================================
SH_Z = 0.90; SX0, SX1, SY0, SY1 = -0.30, -0.006, -0.062, 0.27
M_GALV = galvanised("galv"); M_BOLT = mat("bolt", "#8c8f96", 0.35, 1.0)
mb = MB()
mb.box(SX0, SX1, SY0, SY1, SH_Z - 0.002, SH_Z, 0)                       # plate
mb.box(SX0, SX1, SY0, SY0 + 0.002, SH_Z - 0.028, SH_Z, 0)               # front lip folded down
mb.box(SX0, SX0 + 0.002, SY0, SY1, SH_Z - 0.028, SH_Z, 0)               # left lip
mb.box(SX1 - 0.002, SX1, SY0 + 0.01, SY1, SH_Z - 0.16, SH_Z + 0.03, 0)  # vertical flange against the side panel
for yy in (0.03, 0.22):                                                 # gussets (stepped to read as a triangle)
    for k in range(8):
        mb.box(SX1 - 0.02 - k * 0.022, SX1 - 0.002, yy, yy + 0.002, SH_Z - 0.15 + k * 0.018, SH_Z - 0.002, 0)
for yy in (0.06, 0.20):
    for zz in (SH_Z - 0.12, SH_Z - 0.01):
        mb.cyl((SX1 - 0.002, yy, zz), 0.0065, -0.006, 'x', 6, 1)
mb.obj("shelf", [M_GALV, M_BOLT], bevel=0.0008)

# printer: origin at the shelf, body centred at (PX, PY); paper exit slot at the front top
PX, PY, PZ = -0.150, 0.100, SH_Z + 0.004
BW, BD, BH = 0.145, 0.190, 0.108
def plastic(name, col, lo, hi, dust):
    return wear(mat(name, col, (lo + hi) / 2, 0.0), 30.0, lo, hi, dust=dust, dustcol="#7a7a7e", bump=0.10, bscale=1400.0)
M_ABS = plastic("abs", "#28292d", 0.42, 0.62, 0.18); M_LID = plastic("lid", "#2d2e33", 0.38, 0.58, 0.22)
M_PIANO = wear(mat("piano", "#060608", 0.12, 0.0, coat=0.6), 50.0, 0.08, 0.25)
M_RUB = mat("rubber", "#141416", 0.75); M_STEEL = wear(mat("tearbar", "#8e9198", 0.32, 1.0), 120.0, 0.25, 0.45)
M_GOLD = emit_mat("goldled", "#D9B13B", 6.0, sample=False)
M_GOLD.cycles.emission_sampling = 'NONE'
M_POW = emit_mat("powled", "#3B82F6", 4.0)
gold_val = None
def led_anim(m):
    global gold_val
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; gold_val = nt.nodes.new("ShaderNodeValue")
    nt.links.new(gold_val.outputs[0], b.inputs["Emission Strength"])
led_anim(M_GOLD)
mb = MB()
x0, x1, y0, y1 = PX - BW / 2, PX + BW / 2, PY - BD / 2, PY + BD / 2
mb.box(x0, x1, y0 + 0.012, y1, PZ, PZ + BH, 0)                          # main body
mb.box(x0 + 0.004, x1 - 0.004, y0, y0 + 0.014, PZ, PZ + BH - 0.012, 0)  # front block under the slot
mb.obj("body", [M_ABS], bevel=0.006, seg=3)
mb = MB()
mb.box(x0 + 0.001, x1 - 0.001, y0 + 0.024, y1 - 0.004, PZ + BH + 0.0015, PZ + BH + 0.030, 0)   # lid (separate, with a seam gap)
mb.obj("lid", [M_LID], bevel=0.008, seg=3)
mb = MB()
for i in range(7):                                                      # side vent slots, both sides
    yy = y0 + 0.06 + i * 0.011
    for xs in (x0 - 0.0006, x1 - 0.0016):
        mb.box(xs, xs + 0.0022, yy, yy + 0.0045, PZ + 0.035, PZ + 0.075, 0)
mb.obj("vents", [mat("vent", "#050506", 0.8)])
# front panel inset (gloss black) with feed button, status lamp (gold) and power lamp
mb = MB()
mb.box(x0 + 0.018, x1 - 0.018, y0 - 0.0012, y0 + 0.002, PZ + 0.030, PZ + 0.078, 0)
mb.obj("fpanel", [M_PIANO], bevel=0.002)
mb = MB(); mb.box(PX + 0.012, PX + 0.040, y0 - 0.006, y0, PZ + 0.042, PZ + 0.060, 0); mb.obj("button", [mat("btn", "#1d1e22", 0.55)], bevel=0.003, seg=3)
mb = MB(); mb.cyl((PX - 0.030, y0 - 0.002, PZ + 0.052), 0.0026, 0.0, 'y', 16, 0); mb.obj("goldled", [M_GOLD])
for o in (bpy.data.objects["goldled"],): o.scale = (1, 1, 1)
mb = MB(); mb.box(PX - 0.0345, PX - 0.0255, y0 - 0.0025, y0 - 0.0012, PZ + 0.0475, PZ + 0.0565, 0); mb.obj("goldlens", [M_GOLD], bevel=0.0012)
mb = MB(); mb.box(PX - 0.046, PX - 0.040, y0 - 0.0022, y0 - 0.0012, PZ + 0.049, PZ + 0.055, 0); mb.obj("powled", [M_POW], bevel=0.001)
# feet
mb = MB()
for fx in (x0 + 0.02, x1 - 0.02):
    for fy in (y0 + 0.03, y1 - 0.02): mb.cyl((fx, fy, PZ - 0.004), 0.009, 0.0045, 'z', 12, 0)
mb.obj("feet", [M_RUB])
# paper exit: dark slot between body lip and lid, serrated steel tear bar along the front edge
SLOT = Vector((PX, y0 + 0.010, PZ + BH + 0.010))
mb = MB(); mb.box(x0 + 0.010, x1 - 0.010, y0 + 0.006, y0 + 0.024, PZ + BH - 0.010, PZ + BH + 0.010, 0); mb.obj("slotdark", [mat("slot", "#020203", 0.9)])
tb = MB(); n_t = 46; tx0, tx1 = x0 + 0.012, x1 - 0.012
tb.box(tx0, tx1, y0 + 0.002, y0 + 0.005, PZ + BH - 0.001, PZ + BH + 0.004, 0)
vv = []; ff = []
for i in range(n_t):                                                    # saw teeth as thin triangular plates
    a = tx0 + (tx1 - tx0) * i / n_t; b2 = tx0 + (tx1 - tx0) * (i + 1) / n_t; o = len(tb.v)
    tb.v += [(a, y0 + 0.002, PZ + BH + 0.004), (b2, y0 + 0.002, PZ + BH + 0.004), ((a + b2) / 2, y0 + 0.0035, PZ + BH + 0.0058),
             (a, y0 + 0.0032, PZ + BH + 0.004), (b2, y0 + 0.0032, PZ + BH + 0.004)]
    tb.f += [(o, o + 1, o + 2), (o + 3, o + 2, o + 4)]; tb.mi += [0, 0]
tb.obj("tearbar", [M_STEEL])
# cables from the printer back, down behind the shelf, into the side panel
def cable(name, pts, r, m):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 3
    sp = cu.splines.new('BEZIER'); sp.bezier_points.add(len(pts) - 1)
    for bp_, p in zip(sp.bezier_points, pts):
        bp_.co = p; bp_.handle_left_type = bp_.handle_right_type = 'AUTO'
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); o.data.materials.append(m); return o
M_JACK = wear(mat("jacket", "#121214", 0.55), 80.0, 0.45, 0.65, dust=0.3)
cable("pwr", [(PX + 0.03, y1, PZ + 0.03), (PX + 0.04, y1 + 0.03, PZ + 0.01), (PX + 0.06, y1 + 0.05, SH_Z - 0.06),
              (-0.03, 0.33, SH_Z - 0.35), (-0.012, 0.40, 0.25), (-0.008, 0.42, 0.05), (-0.004, 0.44, 0.003)], 0.0028, M_JACK)
cable("data", [(PX - 0.02, y1, PZ + 0.04), (PX - 0.025, y1 + 0.04, PZ + 0.03), (PX - 0.01, y1 + 0.06, SH_Z + 0.05),
               (-0.04, 0.36, SH_Z + 0.20), (-0.012, 0.40, SH_Z + 0.42), (-0.004, 0.42, SH_Z + 0.48)], 0.0025, M["cab_b"])

# =====================================================================================================================
# paper strip: hanging part (scrolls) + pile on the floor (static); ribbons with cross-cupping and smooth frames
# =====================================================================================================================
def rodrigues(v, k, a):
    return v * math.cos(a) + np.cross(k, v) * math.sin(a) + k * np.dot(k, v) * (1 - math.cos(a))

def ribbon(name, P, Wd, mats, v0=0.0, ncross=6, cup=0.0025, flip=1.0, coll=None, keys=None):
    """quad strip along centreline P (N,3) with width directions Wd (N,3); v = arclength / PERIOD"""
    P = np.asarray(P, float); Wd = np.asarray(Wd, float)
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    Nn = np.cross(T, Wd); Nn /= np.linalg.norm(Nn, axis=1)[:, None]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    xs = np.linspace(-PW / 2, PW / 2, ncross + 1)
    def verts(Pc):
        return (Pc[:, None, :] + Wd[:, None, :] * xs[None, :, None] + flip * Nn[:, None, :] * (cup * (2 * xs / PW) ** 2)[None, :, None]).reshape(-1, 3)
    V = verts(P); nc = ncross + 1; F = []
    for i in range(len(P) - 1):
        for j in range(ncross): F.append((i * nc + j, i * nc + j + 1, (i + 1) * nc + j + 1, (i + 1) * nc + j))
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], F); me.update()
    uvl = me.uv_layers.new(name="UVMap")
    uvs = np.zeros((len(F) * 4, 2))
    for fi, f in enumerate(F):
        for c, vi in enumerate(f):
            i, j = divmod(vi, nc); uvs[fi * 4 + c] = (j / ncross, v0 + s[i] / PERIOD)
    uvl.data.foreach_set("uv", uvs.ravel())
    for p in me.polygons: p.use_smooth = True
    for m in mats: me.materials.append(m)
    o = bpy.data.objects.new(name, me); (coll or sc.collection).objects.link(o)
    if keys is not None:
        o.shape_key_add(name="Basis")
        for kn, Pk in keys.items():
            kb = o.shape_key_add(name=kn); kb.data.foreach_set("co", verts(np.asarray(Pk)).ravel()); kb.slider_min = -1.0
    return o, s

DS = 0.003
# ---- hanging strip: inside the slot -> curl over -> S-curve drop -> vertical at the join height
phi0 = math.radians(24); R1 = 0.050; ZJ = 0.046
d0 = np.array([0.0, -math.sin(phi0), math.cos(phi0)])
pts = [np.array(SLOT) - d0 * 0.035 + d0 * (k * DS) for k in range(int(0.035 / DS))]
p = np.array(SLOT, float); phi = phi0
while phi < math.pi:
    pts.append(p.copy()); phi += DS / R1; p = p + DS * np.array([0.0, -math.sin(phi), math.cos(phi)])
pc = p.copy(); NCURL = len(pts)
def drop(Lc):
    q = pc.copy(); out = []
    for k in range(int(Lc / DS) + 1):
        s = k * DS; dl = math.radians(6.5) * math.sin(TAU * s / Lc)
        t = np.array([0.028 * math.sin(math.pi * s / Lc), math.sin(dl), -math.cos(dl)]); t /= np.linalg.norm(t)
        out.append(q.copy()); q = q + DS * t
    return out
Lc = pc[2] - ZJ
for _ in range(6):
    dr = drop(Lc); Lc += dr[-1][2] - ZJ
dr = drop(Lc); pts += dr; HP = np.array(pts)
# frames: parallel transport from W=(1,0,0), then a growing twist below the curl
Tt = np.gradient(HP, axis=0); Tt /= np.linalg.norm(Tt, axis=1)[:, None]
Wf = [np.array([1.0, 0, 0])]
for i in range(1, len(HP)):
    w = Wf[-1] - np.dot(Wf[-1], Tt[i]) * Tt[i]; Wf.append(w / np.linalg.norm(w))
TW = 0.75
for i in range(NCURL, len(HP)):
    u = (i - NCURL) / (len(HP) - 1 - NCURL); Wf[i] = rodrigues(Wf[i], Tt[i], TW * smooth(u))
Wf = np.array(Wf)
# push-and-settle key: the paper bows forward a little as it is pushed out (zero inside the slot and at the join)
sh = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(HP, axis=0), axis=1))]); s_slot = 0.035; Ltot = sh[-1] - s_slot
prof = np.array([0.0 if s < s_slot else math.sin(math.pi * (s - s_slot) / Ltot) ** 1.3 * (1.0 - 0.45 * (s - s_slot) / Ltot) for s in sh])
push = HP + prof[:, None] * np.array([0.0, -0.011, 0.004])[None, :]
scroll_node = None
def hang_mat():
    global scroll_node
    m = paper_mat("paper_hang", scroll=None)
    nt = m.node_tree; N, L = nt.nodes, nt.links
    scroll_node = N.new("ShaderNodeValue")
    sep = [n for n in N if n.bl_idname == "ShaderNodeSeparateXYZ" and n.inputs[0].links and n.inputs[0].links[0].from_node.bl_idname == "ShaderNodeUVMap"][0]
    com = [n for n in N if n.bl_idname == "ShaderNodeCombineXYZ"][0]
    ad = node(nt, "ShaderNodeMath", op='ADD'); L.new(sep.outputs[1], ad.inputs[0]); L.new(scroll_node.outputs[0], ad.inputs[1]); L.new(ad.outputs[0], com.inputs[1])
    return m
M_HANG = hang_mat()
hang, s_hang = ribbon("strip_hang", HP, Wf, [M_HANG], v0=0.0, ncross=8, keys={"push": push})
KB_PUSH = hang.data.shape_keys.key_blocks["push"]

# ---- pile: turtle-drawn planar curves (monotonic curvature in the rolls, so no self-intersection)
def turtle(segs, psi0):
    """segs: list of (length, kappa(s_local, turned)) -> points (u, z) from (0,0)"""
    u = np.zeros(2); psi = psi0; out = [u.copy()]
    for Lseg, kf in segs:
        n = max(1, int(Lseg / DS)); turned = 0.0
        for k in range(n):
            kap = kf(k * DS, turned); psi += kap * DS; turned += kap * DS
            u = u + DS * np.array([math.cos(psi), math.sin(psi)]); out.append(u.copy())
    return np.array(out)

def roll_segs(r0, r1, turns):
    """roll that stops after exactly `turns` turns"""
    tot = turns * TAU; Lr = 0.0; tr = 0.0
    while tr < tot: Lr += DS; tr += DS / (r0 + (r1 - r0) * tr / tot)
    return (Lr, lambda s, t: 1.0 / (r0 + (r1 - r0) * min(t / tot, 1.0)))

M_PILE = paper_mat("paper_pile", tint=0.55)
J = HP[-1]; WJ = Wf[-1]; WJ = WJ - WJ[2] * np.array([0, 0, 1.0]); WJ /= np.linalg.norm(WJ)
UJ = np.cross(np.array([0, 0, 1.0]), WJ)
if np.dot(UJ, np.array([-0.78, -0.62, 0.0])) < 0: UJ = -UJ      # lies down toward the lens
RJ = ZJ - 0.0012
NARC = int(math.pi / 2 * RJ / DS) + 1
main2d = turtle([(math.pi / 2 * RJ, lambda s, t: 1.0 / RJ), (0.10, lambda s, t: 0.0),
                 roll_segs(0.065, 0.05, 0.55)], -math.pi / 2)
main2d[NARC:, 1] *= 0.55                                       # the loop has slumped
side = 1.0 if np.dot(np.cross(UJ, np.array([0, 0, 1.0])), WJ) > 0 else -1.0
P3 = J[None, :] + main2d[:, 0:1] * UJ[None, :] + main2d[:, 1:2] * np.array([0, 0, 1.0])[None, :]
P3[:, 2] = np.maximum(P3[:, 2], 0.0009)
pile_objs = []
o, _ = ribbon("pile_main", P3, np.repeat(WJ[None, :], len(P3), 0), [M_PILE], v0=s_hang[-1] / PERIOD); pile_objs.append(o)
E3 = np.concatenate([P3 + WJ * PW / 2, P3 - WJ * PW / 2])
foot = [(E3[:, 0].min() - 0.01, E3[:, 0].max() + 0.01, E3[:, 1].min() - 0.01, E3[:, 1].max() + 0.01)]

def free_piece(seed, cx, cy, yaw, kind, lift=0.0):
    r = random.Random(seed)
    Uv = np.array([math.cos(yaw), math.sin(yaw), 0.0]); Wv = np.array([-math.sin(yaw), math.cos(yaw), 0.0])
    if kind == "flat":                                     # a length lying almost flat, with soft lifts where it was folded
        n = int(r.uniform(0.18, 0.32) / DS); ph = r.uniform(0, 6)
        fq = r.uniform(14, 22)
        q = np.array([[k * DS, 0.008 * max(0, math.sin(k * DS * fq + ph)) ** 2] for k in range(n)])
        z0 = 0.0007 * (seed - 99)                              # each older length at its own height: no z-fighting
    else:
        segs = [(r.uniform(0.04, 0.16), lambda s, t: 0.0), roll_segs(r.uniform(0.035, 0.075), r.uniform(0.024, 0.04), r.uniform(0.7, 1.6))]
        q = turtle(segs, 0.0); z0 = lift
        q[:, 1] *= r.uniform(0.45, 0.9)                         # loops slump under their own weight
    q[:, 0] -= q[:, 0].mean()
    beta = r.uniform(-0.45, 0.45) if kind != "flat" else 0.0   # loops lean over sideways
    Zt = np.array([0, 0, 1.0]) * math.cos(beta) + Wv * math.sin(beta); Wt = Wv * math.cos(beta) - np.array([0, 0, 1.0]) * math.sin(beta)
    P = np.array([cx, cy, z0])[None, :] + q[:, 0:1] * Uv[None, :] + q[:, 1:2] * Zt[None, :]
    P[:, 2] += PW / 2 * abs(math.sin(beta))
    P[:, 2] = np.maximum(P[:, 2], 0.0009 + z0 + PW / 2 * abs(Wt[2]))
    ob, _ = ribbon("pile%d" % seed, P, np.repeat(Wt[None, :], len(P), 0), [M_PILE], v0=r.uniform(0, 1), cup=0.002 if kind != "flat" else 0.0006)
    E = np.concatenate([P + Wt * PW / 2, P - Wt * PW / 2])
    return ob, (E[:, 0].min() - 0.008, E[:, 0].max() + 0.008, E[:, 1].min() - 0.008, E[:, 1].max() + 0.008)

def overlaps(a, b): return not (a[1] < b[0] or b[1] < a[0] or a[3] < b[2] or b[3] < a[2])
rr = random.Random(5); CXP, CYP = J[0] - 0.02, J[1] - 0.10
flats = []
for k in range(6):                                            # older flat lengths underneath
    flats.append(free_piece(100 + k, CXP + rr.uniform(-0.22, 0.22), CYP + rr.uniform(-0.10, 0.22), rr.uniform(0, math.pi), "flat")[1])
placed = 0; tries = 0
while placed < 10 and tries < 1500:
    tries += 1
    cx, cy = CXP + rr.uniform(-0.30, 0.25), CYP + rr.uniform(-0.12, 0.30); yaw = rr.uniform(0, TAU)
    ob, fp = free_piece(200 + tries, cx, cy, yaw, "rollon")
    near = (cx - J[0]) * -0.78 + (cy - J[1]) * -0.62 > 0.04                 # nothing big between the lens and the strip
    if near or any(overlaps(fp, f) for f in foot) or fp[3] > -0.005 and fp[0] > -0.02:   # keep clear of the rack front
        bpy.data.objects.remove(ob); continue
    if any(overlaps(fp, f) for f in flats):                   # resting on the older lengths
        bpy.data.objects.remove(ob); ob, fp = free_piece(200 + tries, cx, cy, yaw, "rollon", lift=0.0052)
    foot.append(fp); placed += 1

# =====================================================================================================================
# floor: raised-floor tiles (speckled anti-static laminate, scuffs, dust), seams; far wall
# =====================================================================================================================
def tile_mat(name, perf):
    m = mat(name, "#868b99", 0.36, 0.0); nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    sp = node(nt, "ShaderNodeTexNoise", Scale=1400.0, Detail=1.0); L.new(tc.outputs["Object"], sp.inputs["Vector"])
    smg = node(nt, "ShaderNodeTexNoise", Scale=5.0, Detail=2.0, Roughness=0.65); L.new(tc.outputs["Object"], smg.inputs["Vector"])
    scf = node(nt, "ShaderNodeTexWave", Scale=9.0, Distortion=14.0, Detail=2.0); L.new(tc.outputs["Object"], scf.inputs["Vector"])
    rr_ = node(nt, "ShaderNodeMath", op='MULTIPLY'); L.new(maprange(nt, smg.outputs[0], 0.35, 0.7, 0.2, 0.55), rr_.inputs[0])
    L.new(maprange(nt, scf.outputs[0], 0.0, 0.25, 1.35, 1.0), rr_.inputs[1]); L.new(rr_.outputs[0], b.inputs["Roughness"])
    mixc = node(nt, "ShaderNodeMix", dt='RGBA'); mixc.inputs[6].default_value = lin("#686c77"); mixc.inputs[7].default_value = lin("#4f525c")
    L.new(maprange(nt, sp.outputs[0], 0.45, 0.6, 0.0, 1.0), mixc.inputs[0])
    dmx = node(nt, "ShaderNodeMix", dt='RGBA'); dmx.inputs[7].default_value = lin("#8a8680")
    L.new(mixc.outputs[2], dmx.inputs[6]); L.new(maprange(nt, smg.outputs[0], 0.55, 0.8, 0.0, 0.35), dmx.inputs[0])
    out = dmx.outputs[2]
    if perf:
        hole = hole_mask(nt, 55.0, 0.30, plane="XY")
        mx = node(nt, "ShaderNodeMix", dt='RGBA'); mx.inputs[7].default_value = (0.003, 0.003, 0.004, 1)
        L.new(out, mx.inputs[6]); L.new(hole, mx.inputs[0]); out = mx.outputs[2]
    L.new(out, b.inputs["Base Color"])
    bp = node(nt, "ShaderNodeBump", Strength=0.08, Distance=0.0004); L.new(sp.outputs[0], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m
T6 = 0.6; g = 0.0025
tcs = bpy.data.collections.new("tile"); tcp = bpy.data.collections.new("tileperf")
tm = MB(); tm.box(-T6/2 + g, T6/2 - g, -T6/2 + g, T6/2 - g, -0.03, 0.0); tm.obj("tile", [tile_mat("tile", False)], tcs, bevel=0.0015)
tm = MB(); tm.box(-T6/2 + g, T6/2 - g, -T6/2 + g, T6/2 - g, -0.03, 0.0); tm.obj("tileperf", [tile_mat("tileperf", True)], tcp, bevel=0.0015)
for i in range(-6, 12):
    for j in range(-5, 9):
        x, y = i * T6 + 0.0, j * T6 + 0.3
        perf = (j == -2 and i % 2 == 0) or (j == 3 and i % 3 == 1)
        inst = instance(tcp if perf else tcs, (x, y, 0.0), (0, 0, (i * 7 + j * 3) % 4 * math.pi / 2))
mb = MB(); mb.box(-4, 8, -4, 6, -0.4, -0.032, 0); mb.obj("void", [mat("void", "#040406", 0.9)])
M_WALL = wear(mat("wall", "#24242c", 0.7), 3.0, 0.6, 0.8)
mb = MB(); mb.box(-4, 8, 5.2, 5.3, 0, 3.6, 0); mb.box(-4.1, -4.0, -4, 6, 0, 3.6, 0); mb.obj("walls", [M_WALL])
# far fixtures: a glazed door and ceiling troffers glimpsed out of focus
mb = MB(); mb.box(-2.6, -1.5, 5.15, 5.19, 0.05, 2.2, 0); mb.obj("farglass", [emit_mat("farglass", "#9fe9f5", 1.4)])
mb = MB()
for i in range(-4, 9):
    mb.box(i * 0.9 - 0.3, i * 0.9 + 0.3, 1.25, 1.35, 3.18, 3.2, 0); mb.box(i * 0.9 - 0.3, i * 0.9 + 0.3, -1.0, -0.9, 3.18, 3.2, 0)
mb.obj("troffers", [emit_mat("troffer", "#eef3ff", 6.0)])
mb = MB(); mb.box(-4, 8, -4, 6, 3.2, 3.3, 0); mb.obj("ceiling", [mat("ceil", "#16161d", 0.8)])

# =====================================================================================================================
# lights: warm key pool from above, azure rim behind, violet fill, travelling cyan pulse
# =====================================================================================================================
def light(name, kind, loc, energy, col, size=0.1, aim=None, spot=None, blend=0.6, size_y=None):
    l = bpy.data.lights.new(name, kind); l.energy = energy; l.color = col[:3] if len(col) > 3 else col
    if kind == 'AREA':
        l.shape = 'RECTANGLE'; l.size = size; l.size_y = size_y or size
    elif kind in ('POINT', 'SPOT'): l.shadow_soft_size = size
    if kind == 'SPOT': l.spot_size = math.radians(spot); l.spot_blend = blend
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    if aim is not None: o.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o
WARM = (1.0, 0.80, 0.60)
light("key", 'SPOT', (-0.40, -0.46, 2.25), 520, WARM, 0.05, aim=(-0.16, -0.08, 0.45), spot=38, blend=0.55)
light("rim", 'AREA', (-0.30, 0.75, 1.85), 9, lin("#3B82F6"), 0.25, aim=(-0.15, -0.08, 0.55), size_y=0.25)
light("fill", 'AREA', (-1.8, -1.6, 2.4), 30, lin("#a052e8"), 2.0, aim=(-0.1, 0.0, 0.6))
pl = light("pulse", 'POINT', (BX, -0.075, 2.0), 0.0, lin("#22D3EE"), 0.012)

# world: studio HDRI (bundled with Blender) for reflections at low strength; the camera sees deep indigo
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
bg = N["Background"]; env = N.new("ShaderNodeTexEnvironment")
hdr = os.path.join(os.path.dirname(bpy.__file__), "%d.%d" % bpy.app.version[:2], "datafiles", "studiolights", "world", "interior.exr")
if os.path.exists(hdr): env.image = bpy.data.images.load(hdr); L.new(env.outputs[0], bg.inputs[0])
bg.inputs[1].default_value = 0.06
lp = N.new("ShaderNodeLightPath"); bg2 = N.new("ShaderNodeBackground"); bg2.inputs[0].default_value = lin("#160b30"); bg2.inputs[1].default_value = 0.4
mx = N.new("ShaderNodeMixShader"); L.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); L.new(bg.outputs[0], mx.inputs[1]); L.new(bg2.outputs[0], mx.inputs[2])
L.new(mx.outputs[0], N["World Output"].inputs[0])

# =====================================================================================================================
# animation: every value is a function of loop time (period 10 s), keyed on frames -2..304
# =====================================================================================================================
Z_TOP, Z_PRN = 1.98, SLOT[2] - 0.02
def cyc(t): return ((t + PHASE) % CYC)
def pulse(t):
    tc = cyc(t)
    zp = Z_TOP + (Z_PRN - Z_TOP) * smooth(tc / 0.75) if tc < 0.75 else Z_PRN
    env = smooth(tc / 0.15) if tc < 0.75 else max(0.0, 1.0 - (tc - 0.75) / 0.45) ** 2
    return zp, env
FEED_T0, FEED_T1 = 0.62, 1.02
def feed(t):
    n = math.floor((t + PHASE) / CYC); tc = cyc(t)
    return FEED * (n + smooth((tc - FEED_T0) / (FEED_T1 - FEED_T0)))
def push_v(t):
    tc = cyc(t) - FEED_T0
    if tc < 0: tc += CYC
    d = FEED_T1 - FEED_T0
    if tc < d: return smooth(tc / d)
    return math.exp(-(tc - d) / 0.33) * math.cos(TAU * (tc - d) / 0.75)
def gold(t):
    tc = cyc(t)
    b = 1.0 - smooth((tc - FEED_T1) / 0.5) if tc > FEED_T1 else smooth((tc - 0.5) / 0.15)
    return 2.2 + 9.0 * b
CAM_TOP = (Vector((-0.88, -0.60, 1.15)), Vector((-0.145, -0.05, 1.0)))
CAM_BOT = (Vector((-0.75, -0.55, 0.38)), Vector((-0.16, -0.11, 0.07)))
def cam(t):
    c = 0.5 * (1 + math.cos(TAU * t / 10.0)); c = smooth(c) * 0.5 + c * 0.5     # linger a little at both ends
    lat = 0.035 * math.sin(TAU * t / 10.0)
    pos = CAM_BOT[0].lerp(CAM_TOP[0], c) + Vector((lat, -lat * 0.4, 0))
    tgt = CAM_BOT[1].lerp(CAM_TOP[1], c)
    return pos, tgt
F0 = feed(0.0)

camd = bpy.data.cameras.new("cam"); camd.lens = 75; camd.sensor_width = 36
camd.dof.use_dof = True; camd.dof.aperture_fstop = 3.2; camd.dof.aperture_blades = 7; camd.dof.aperture_rotation = 0.3
co = bpy.data.objects.new("cam", camd); sc.collection.objects.link(co); sc.camera = co
tg = bpy.data.objects.new("target", None); sc.collection.objects.link(tg); camd.dof.focus_object = tg
cn = co.constraints.new('TRACK_TO'); cn.target = tg; cn.track_axis = 'TRACK_NEGATIVE_Z'; cn.up_axis = 'UP_Y'

for f in range(-2, NF + 5):
    t = (f - 1) / FPS
    zp, env = pulse(t)
    pulse_z.outputs[0].default_value = zp; pulse_z.outputs[0].keyframe_insert("default_value", frame=f)
    pulse_env.outputs[0].default_value = env; pulse_env.outputs[0].keyframe_insert("default_value", frame=f)
    pl.location = (BX - 0.004, -0.07, zp); pl.keyframe_insert("location", frame=f)
    pl.data.energy = 1.6 * env; pl.data.keyframe_insert("energy", frame=f)
    scroll_node.outputs[0].default_value = -(feed(t) - F0) / PERIOD; scroll_node.outputs[0].keyframe_insert("default_value", frame=f)
    KB_PUSH.value = push_v(t); KB_PUSH.keyframe_insert("value", frame=f)
    gold_val.outputs[0].default_value = gold(t); gold_val.outputs[0].keyframe_insert("default_value", frame=f)
    pos, tgt = cam(t)
    co.location = pos; co.keyframe_insert("location", frame=f); tg.location = tgt; tg.keyframe_insert("location", frame=f)

def all_fcurves(idblock):
    ad = idblock.animation_data
    if not ad or not ad.action: return []
    a = ad.action
    try: return list(a.fcurves)
    except AttributeError: return [fc for l in a.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
for idb in [co, tg, pl, pl.data, hang.data.shape_keys] + [m.node_tree for m in (M_BAR, M_HANG, M_GOLD)]:
    for fc in all_fcurves(idb):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        fc.extrapolation = 'CONSTANT'

# =====================================================================================================================
# render settings
# =====================================================================================================================
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.09; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try: cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
except Exception: pass
cy.max_bounces = 2; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 1; cy.volume_bounces = 0
cy.transparent_max_bounces = 4; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_direct = 0.0; cy.sample_clamp_indirect = 4.0; cy.blur_glossy = 1.0
cy.use_auto_tile = False; cy.seed = A.seed
sc.render.use_persistent_data = True
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = 0.35

if not A.no_post:     # mist pass -> violet haze (scene-linear), slight lateral chromatic aberration
    sc.view_layers[0].use_pass_mist = True
    ms = sc.world.mist_settings; ms.start = 0.7; ms.depth = 4.5; ms.falloff = 'QUADRATIC'
    ng = bpy.data.node_groups.new("post", 'CompositorNodeTree'); sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    Nn, Ll = ng.nodes, ng.links
    rl = Nn.new('CompositorNodeRLayers'); out = Nn.new('NodeGroupOutput')
    amt = Nn.new('ShaderNodeMapRange'); amt.inputs["To Max"].default_value = 0.75; Ll.new(rl.outputs["Mist"], amt.inputs["Value"])
    mxh = Nn.new('ShaderNodeMix'); mxh.data_type = 'RGBA'; mxh.blend_type = 'SCREEN'
    mxh.inputs[7].default_value = [c * 0.30 for c in lin("#7a52d0")[:3]] + [1.0]
    Ll.new(amt.outputs[0], mxh.inputs[0]); Ll.new(rl.outputs["Image"], mxh.inputs[6])
    ld = Nn.new('CompositorNodeLensdist')
    try: ld.inputs["Dispersion"].default_value = 0.008; ld.inputs["Distortion"].default_value = 0.0
    except Exception: pass
    Ll.new(mxh.outputs[2], ld.inputs["Image"]); Ll.new(ld.outputs[0], out.inputs[0])

if A.check:
    from bpy_extras.object_utils import world_to_camera_view
    for f in (1, 75, 150, 225, 290):
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
        for nm, p in (("slot", SLOT), ("join", Vector(J)), ("bar@printer", Vector((BX, -0.04, Z_PRN))), ("pile", Vector((CXP, CYP, 0.03)))):
            v = world_to_camera_view(sc, co, p); print("f%d %-12s x=%.2f y=%.2f d=%.2f" % (f, nm, v.x, v.y, v.z))
    print("hang len %.3f m, pile pieces %d, verts %d" % (s_hang[-1], len([o for o in sc.objects if o.name.startswith("pile")]),
          sum(len(o.data.vertices) for o in sc.objects if o.type == 'MESH')))
    raise SystemExit

os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
