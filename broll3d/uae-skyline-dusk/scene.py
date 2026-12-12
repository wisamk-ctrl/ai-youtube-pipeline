"""uae-skyline-dusk: a Gulf waterfront skyline at blue hour, seen from a drone gliding over a calm creek.
Built from nothing each run (factory settings), path-traced in Blender Cycles.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--dry]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s) and loops seamlessly (frame 301 == frame 1):
  * the camera rides a closed ellipse (one revolution per clip, keyed on every frame, linear in between);
  * water ripples are 4D noise whose 4th/3rd coordinates walk a circle once per clip;
  * boats and cars move in spatially periodic traffic patterns that shift by exactly one period per clip
    (linear keys + linear extrapolation, so there is never a jump inside a shutter interval);
  * window toggles use sin(2*pi*t) per cell; moored boats bob with integer cycles per clip.
Run every render through the shared lock:  flock /home/user/broll3d/cycles.lock python3 scene.py ...
Colour is light: warm-white windows, sodium-amber streets, violet/indigo blue-hour sky and haze, cyan/azure LED
crowns on a few towers, one gold crown (the hero tower). Surfaces keep real colours (glass, aluminium, concrete).
"""
import argparse, math, os, random, time
import numpy as np
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="out"); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--dry", action="store_true")
ap.add_argument("--threads", type=int, default=0); ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--no-post", action="store_true"); ap.add_argument("--frames", default="")
A = ap.parse_args()
if A.preview: A.res, A.samples = "640x360", 16
W, H = (int(v) for v in A.res.split("x"))
HERE = os.path.dirname(os.path.abspath(__file__))
FPS, NF = 30, 300
TAU = 2 * math.pi

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h, mult=1.0):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple([(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) * mult for x in c] + [1.0])

def gblur(a, sig):
    """numpy-only gaussian blur (FFT), reflect-padded"""
    p = int(3 * sig) + 1; b = np.pad(a, p, mode='reflect'); hh, ww = b.shape
    fy = np.fft.fftfreq(hh)[:, None]; fx = np.fft.rfftfreq(ww)[None, :]
    k = np.exp(-2 * (math.pi * sig) ** 2 * (fx ** 2 + fy ** 2))
    return np.fft.irfft2(np.fft.rfft2(b) * k, s=b.shape)[p:-p, p:-p]

def bilinear(ch, yy, xx):
    h, w = ch.shape; yy = np.clip(yy, 0, h - 1.001); xx = np.clip(xx, 0, w - 1.001)
    y0 = yy.astype(np.int32); x0 = xx.astype(np.int32); fy = yy - y0; fx = xx - x0
    return (ch[y0, x0] * (1 - fx) + ch[y0, x0 + 1] * fx) * (1 - fy) + (ch[y0 + 1, x0] * (1 - fx) + ch[y0 + 1, x0 + 1] * fx) * fy

# ------------------------------------------------------------------ node helper
class G:
    def __init__(s, nt): s.nt, s.N, s.L = nt, nt.nodes, nt.links
    def node(s, t, **kw):
        n = s.N.new(t)
        for k, v in kw.items(): setattr(n, k, v)
        return n
    def set(s, sock, x):
        if isinstance(x, bpy.types.NodeSocket): s.L.new(x, sock)
        else:
            try: sock.default_value = x
            except (ValueError, TypeError): sock.default_value = x[:3]
    def m(s, op, a, b=0.0, c=0.0, clamp=False):
        n = s.node("ShaderNodeMath", operation=op, use_clamp=clamp)
        s.set(n.inputs[0], a); s.set(n.inputs[1], b); s.set(n.inputs[2], c); return n.outputs[0]
    def v(s, op, a, b=None, scale=None):
        n = s.node("ShaderNodeVectorMath", operation=op); s.set(n.inputs[0], a)
        if b is not None: s.set(n.inputs[1], b)
        if scale is not None: s.set(n.inputs["Scale"], scale)
        return n.outputs["Value"] if op in ("DOT_PRODUCT", "LENGTH", "DISTANCE") else n.outputs["Vector"]
    def xyz(s, x, y, z):
        n = s.node("ShaderNodeCombineXYZ"); s.set(n.inputs[0], x); s.set(n.inputs[1], y); s.set(n.inputs[2], z); return n.outputs[0]
    def sep(s, vec):
        n = s.node("ShaderNodeSeparateXYZ"); s.set(n.inputs[0], vec); return n.outputs
    def mix(s, fac, a, b):
        n = s.node("ShaderNodeMix", data_type='RGBA'); s.set(n.inputs[0], fac); s.set(n.inputs[6], a); s.set(n.inputs[7], b); return n.outputs[2]
    def mapr(s, x, a, b, c, d, clamp=True):
        n = s.node("ShaderNodeMapRange"); n.clamp = clamp; s.set(n.inputs[0], x)
        for i, val in enumerate((a, b, c, d)): s.set(n.inputs[i + 1], val)
        return n.outputs[0]
    def wn(s, vec):
        n = s.node("ShaderNodeTexWhiteNoise", noise_dimensions='3D'); s.set(n.inputs["Vector"], vec); return n.outputs["Value"], n.outputs["Color"]
    def noise(s, vec, w=None, scale=1.0, detail=2.0, rough=0.5, dims=None):
        n = s.node("ShaderNodeTexNoise"); n.noise_dimensions = dims or ('4D' if w is not None else '3D')
        s.set(n.inputs["Vector"], vec)
        if w is not None: s.set(n.inputs["W"], w)
        n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
        return n.outputs["Fac"]
    def ramp(s, fac, stops):
        n = s.node("ShaderNodeValToRGB"); s.set(n.inputs[0], fac); el = n.color_ramp.elements
        while len(el) < len(stops): el.new(0.5)
        for e, (p, c) in zip(el, stops): e.position = p; e.color = c
        return n.outputs[0]

def new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, G(m.node_tree), m.node_tree.nodes["Principled BSDF"]

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0):
    m, g, b = new_mat(name)
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

def emit_mat(name, col, strength):
    m, g, b = new_mat(name); nt = m.node_tree; nt.nodes.remove(b)
    e = g.node("ShaderNodeEmission"); e.inputs[0].default_value = lin(col); e.inputs[1].default_value = strength
    g.L.new(e.outputs[0], nt.nodes["Material Output"].inputs["Surface"]); return m

def grime(m, scale=0.08, lo=0.3, hi=0.7, dark=0.75):
    """world-space roughness/albedo variation: stains, wear, weathering (breaks up big flat panels)"""
    g = G(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]
    geo = g.node("ShaderNodeNewGeometry")
    nz = g.noise(geo.outputs["Position"], scale=scale, detail=6, rough=0.6)
    g.set(b.inputs["Roughness"], g.mapr(nz, 0.3, 0.7, lo, hi))
    base = tuple(b.inputs["Base Color"].default_value)
    g.set(b.inputs["Base Color"], g.mix(g.mapr(nz, 0.35, 0.75, 0, 1), base, tuple(c * dark for c in base[:3]) + (1,)))
    return m

# ------------------------------------------------------------------ atmosphere (aerial perspective) on every material
DF, HF, FMAX = 1600.0, 380.0, 0.9
FOG_LOW, FOG_HIGH, FOG_S = lin("#c08c92"), lin("#5e5a94"), 0.24
def fogwrap(m):
    nt = m.node_tree; g = G(nt); out = nt.nodes["Material Output"]
    if not out.inputs["Surface"].links: return
    surf = out.inputs["Surface"].links[0].from_socket
    d = g.node("ShaderNodeCameraData").outputs["View Distance"]
    z = g.sep(g.node("ShaderNodeNewGeometry").outputs["Position"])[2]
    f1 = g.m('SUBTRACT', 1.0, g.m('EXPONENT', g.m('DIVIDE', d, -DF)))
    hz = g.m('MULTIPLY_ADD', g.m('EXPONENT', g.m('DIVIDE', g.m('MAXIMUM', z, 0.0), -HF)), 0.65, 0.35)
    f = g.m('MINIMUM', g.m('MULTIPLY', f1, hz), FMAX)
    e = g.node("ShaderNodeEmission"); g.set(e.inputs[0], g.mix(g.mapr(z, 0.0, 260.0, 0, 1), FOG_LOW, FOG_HIGH)); e.inputs[1].default_value = FOG_S
    mx = g.node("ShaderNodeMixShader"); g.set(mx.inputs[0], f); g.L.new(surf, mx.inputs[1]); g.L.new(e.outputs[0], mx.inputs[2])
    g.L.new(mx.outputs[0], out.inputs["Surface"])

TIME_NODES = []      # value nodes set to t = (frame-1)/300 before each render

# ------------------------------------------------------------------ curtain-wall facade (UV in metres: u along perimeter, v = height)
def facade_mat(name, fh, bw, room, sp, glass, spand, litfrac, inten, metal=0.35, mull=0.07, warmk=1.0, mullcol="#7d828c", fins=0.0):
    m, g, b = new_mat(name); litfrac *= 0.3; inten *= 0.42
    uv = g.sep(g.node("ShaderNodeUVMap").outputs[0]); u, v = uv[0], uv[1]
    seed = g.m('MULTIPLY', g.node("ShaderNodeObjectInfo").outputs["Random"], 997.0)
    fv = g.m('DIVIDE', v, fh); fl = g.m('FLOOR', fv); fvf = g.m('FRACT', fv)
    fu = g.m('DIVIDE', u, bw); bay = g.m('FLOOR', fu); fuf = g.m('FRACT', fu)
    rm = g.m('FLOOR', g.m('DIVIDE', u, bw * room))
    spm = g.m('LESS_THAN', fvf, sp); mul = g.m('LESS_THAN', fuf, mull)
    opq = g.m('MAXIMUM', spm, mul)
    T = g.node("ShaderNodeValue"); TIME_NODES.append(T)
    c1v, c1 = g.wn(g.xyz(rm, fl, seed)); r1 = g.sep(c1)
    c2v, c2 = g.wn(g.xyz(rm, fl, g.m('ADD', seed, 31.7))); r2 = g.sep(c2)
    fa, _ = g.wn(g.xyz(seed, fl, 7.0))
    fz, _ = g.wn(g.xyz(seed, g.m('FLOOR', g.m('DIVIDE', fl, 6.0)), 3.0))   # whole zones of floors busy / dark
    thr = g.m('MULTIPLY', litfrac, g.m('MULTIPLY', g.m('MULTIPLY_ADD', fa, 1.2, 0.3), g.m('MULTIPLY_ADD', fz, 0.8, 0.6)))
    thr = g.m('ADD', g.m('MULTIPLY', thr, 0.8), g.m('MULTIPLY', g.m('GREATER_THAN', fa, 0.92), 0.75))   # some fully lit office floors
    static = g.m('LESS_THAN', r1[0], thr)
    istog = g.m('LESS_THAN', c2v, 0.06)
    on = g.m('MULTIPLY_ADD', g.m('SINE', g.m('MULTIPLY', g.m('ADD', T.outputs[0], r2[1]), TAU)), 1.6, 0.5, clamp=True)
    lit = g.m('ADD', g.m('MULTIPLY', static, g.m('SUBTRACT', 1.0, istog)), g.m('MULTIPLY', on, istog))
    col = g.ramp(g.m('POWER', r1[1], warmk), [(0.0, lin("#ffc078")), (0.45, lin("#ffd8a6")), (0.75, lin("#fff0dc")),
                                             (0.9, lin("#e4ecff")), (1.0, lin("#cfdcff"))])
    win = g.mapr(fvf, sp, 1.0, 0.0, 1.0)
    vert = g.m('MULTIPLY_ADD', win, 0.55, 0.45)                                    # ceiling lights: brighter at the top
    blind = g.m('GREATER_THAN', win, g.m('MULTIPLY_ADD', r2[2], 0.7, 0.45))       # some blinds half down
    vert = g.m('MULTIPLY', vert, g.m('SUBTRACT', 1.0, g.m('MULTIPLY', blind, 0.6)))
    k = g.m('MULTIPLY', g.m('MULTIPLY', lit, g.m('SUBTRACT', 1.0, opq)), g.m('MULTIPLY', vert, g.m('MULTIPLY_ADD', g.m('POWER', r1[2], 2.2), 1.9 * inten, 0.12 * inten)))
    emis = g.v('ADD', g.v('SCALE', col, scale=k), g.v('SCALE', (0.010, 0.012, 0.020), scale=g.m('SUBTRACT', 1.0, opq)))
    g.set(b.inputs["Emission Color"], emis); b.inputs["Emission Strength"].default_value = 1.0
    base = g.mix(spm, lin(glass), lin(spand)); base = g.mix(mul, base, lin(mullcol))
    g.set(b.inputs["Base Color"], base)
    g.set(b.inputs["Metallic"], g.mix(opq, (min(metal + 0.2, 0.7),) * 3 + (1,), (0.25, 0.25, 0.25, 1)))
    rn = g.noise(g.node("ShaderNodeNewGeometry").outputs["Position"], scale=0.03, detail=3)
    g.set(b.inputs["Roughness"], g.m('ADD', g.m('MULTIPLY', opq, 0.3), g.mapr(rn, 0.3, 0.7, 0.025, 0.07)))
    _, cp = g.wn(g.xyz(bay, fl, g.m('ADD', seed, 5.0)))                          # per-panel tilt: imperfect reflections
    tilt = g.v('SCALE', g.v('SUBTRACT', cp, (0.5, 0.5, 0.5)), scale=0.045)
    nrm = g.node("ShaderNodeNewGeometry").outputs["Normal"]
    if fins:
        fin = g.m('MULTIPLY', g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', u, fins)), 0.18), 1.0)
        bmp = g.node("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.6; bmp.inputs["Distance"].default_value = 0.3
        g.set(bmp.inputs["Height"], fin); nrm = bmp.outputs[0]
    g.set(b.inputs["Normal"], g.v('NORMALIZE', g.v('ADD', nrm, tilt)))
    return m

F = {
    "blue":   facade_mat("f_blue",   4.0, 1.5, 2, 0.28, "#2d4357", "#1b2027", 0.33, 2.0, warmk=0.8),
    "silver": facade_mat("f_silver", 4.2, 1.6, 2, 0.32, "#4a525c", "#2a2d33", 0.30, 2.0, warmk=0.7, metal=0.45),
    "dark":   facade_mat("f_dark",   4.0, 1.5, 3, 0.22, "#151d27", "#121418", 0.26, 2.4, warmk=1.0),
    "bronze": facade_mat("f_bronze", 3.8, 1.8, 3, 0.30, "#3b3328", "#2b241c", 0.34, 2.0, warmk=1.6, mullcol="#6e5e48"),
    "resi":   facade_mat("f_resi",   3.3, 1.4, 2, 0.38, "#28343f", "#8a8274", 0.46, 1.5, warmk=2.2, metal=0.2),
    "white":  facade_mat("f_white",  3.4, 2.0, 2, 0.42, "#2a3440", "#b4b0a6", 0.50, 1.4, warmk=2.5, metal=0.15, mullcol="#c8c6c0"),
    "teal":   facade_mat("f_teal",   4.0, 1.5, 2, 0.26, "#21434a", "#1a2224", 0.30, 2.1, warmk=0.9, fins=3.0),
    "retail": facade_mat("f_retail", 9.0, 3.0, 1, 0.18, "#1e2730", "#2b2b2e", 0.85, 2.6, warmk=1.4),
}
M_ROOF = grime(mat("roof", "#3b3b3d", 0.85), 0.05)
M_FIN = grime(mat("fin", "#5c6068", 0.35, 0.8), 0.04, 0.25, 0.45, 0.85)
M_SPIRE = mat("spire", "#a4a9b0", 0.25, 1.0)
LED = {k: emit_mat("led_" + k, c, s) for k, (c, s) in dict(
    cyan=("#22D3EE", 2.6), azure=("#3B82F6", 3.2), white=("#fff1de", 2.2), magenta=("#D946EF", 2.4), gold=("#D9B13B", 3.4)).items()}

# ------------------------------------------------------------------ mesh builder (with UVs)
class MB:
    def __init__(s): s.v, s.f, s.mi, s.uv, s.sm = [], [], [], [], []
    def face(s, idx, mi, uvs=None, smooth=False):
        s.f.append(tuple(idx)); s.mi.append(mi); s.uv.extend(uvs or [(0.0, 0.0)] * len(idx)); s.sm.append(smooth)
    def box(s, x0, x1, y0, y1, z0, z1, mi=0):
        o = len(s.v)
        s.v += [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            s.face([o + i for i in f], mi)
    def obj(s, name, mats, coll=None, bevel=0.0, loc=(0, 0, 0), rot=(0, 0, 0)):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f)
        uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", [c for p in s.uv for c in p])
        me.polygons.foreach_set("material_index", s.mi); me.polygons.foreach_set("use_smooth", s.sm); me.update()
        for m in mats: me.materials.append(m)
        o = bpy.data.objects.new(name, me); (coll or sc.collection).objects.link(o)
        o.location = loc; o.rotation_euler = rot
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = 2; md.limit_method = 'ANGLE'; md.harden_normals = True
            for p in me.polygons: p.use_smooth = True
        return o

def densify(pts, maxlen=8.0, inset=2.0):
    out = []
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]; out.append(p)
        L = math.dist(p, q)
        if L > maxlen:
            for t in (inset / L, 1 - inset / L):
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out

def rrect(w, d, r, seg=3):
    hw, hd = w / 2, d / 2; r = max(0.05, min(r, hw * 0.95, hd * 0.95)); pts = []
    for cx, cy, a0 in ((hw - r, hd - r, 0), (-hw + r, hd - r, 90), (-hw + r, -hd + r, 180), (hw - r, -hd + r, 270)):
        for k in range(seg + 1):
            a = math.radians(a0 + 90 * k / seg); pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return densify(pts)

def ellipse(a, b, n=44):
    return [(a * math.cos(TAU * k / n), b * math.sin(TAU * k / n)) for k in range(n)]

def rpoly(k, R, rc, seg=5, a0=90.0):
    pts = []
    for i in range(k):
        th = math.radians(a0) + TAU * i / k; d = R - rc / math.cos(math.pi / k)
        cx, cy = d * math.cos(th), d * math.sin(th)
        for j in range(seg + 1):
            ph = th - math.pi / k + (TAU / k) * j / seg; pts.append((cx + rc * math.cos(ph), cy + rc * math.sin(ph)))
    return densify(pts)

def ring_pts(prof, sx, sy, rot):
    c, s_ = math.cos(rot), math.sin(rot)
    return [(x * sx * c - y * sy * s_, x * sx * s_ + y * sy * c) for x, y in prof]

def loft(mb, prof, rings, smooth=True, cap_mi=None):
    """rings: list of (z, sx, sy, rot, mi). Equal consecutive z -> ledge annulus (mi of the second ring)."""
    n = len(prof); idx_prev = None; P_prev = None; cum_prev = None
    for rr in rings:
        z, sx, sy, rot, mi = rr[:5]; ox, oy = (rr[5], rr[6]) if len(rr) > 5 else (0.0, 0.0)
        P = [(px + ox, py + oy) for px, py in ring_pts(prof, sx, sy, rot)]; o = len(mb.v); mb.v += [(x, y, z) for x, y in P]
        cum = [0.0]
        for i in range(n): cum.append(cum[-1] + math.dist(P[i], P[(i + 1) % n]))
        if idx_prev is not None:
            zp = mb.v[idx_prev][2]; ledge = abs(z - zp) < 1e-6
            for i in range(n):
                j = (i + 1) % n
                f = (idx_prev + i, idx_prev + j, o + j, o + i)
                if ledge: mb.face(f, 1 if mi in (0, 4) else mi, smooth=False)
                else:
                    ua0, ua1 = cum_prev[i], cum_prev[i + 1]; ub0, ub1 = cum[i], cum[i + 1]
                    mb.face(f, mi, [(ua0, zp), (ua1, zp), (ub1, z), (ub0, z)], smooth)
        idx_prev, P_prev, cum_prev = o, P, cum
    if cap_mi is not None:
        mb.face([idx_prev + i for i in range(n)], cap_mi)
    return idx_prev

def led_band(mb, prof, z0, z1, sx, sy, rot, mi, out=0.35):
    size = max(max(abs(x) for x, y in prof) * sx, 1.0)
    k = 1.0 + out / size
    loft(mb, prof, [(z0, sx * k, sy * k, rot, mi), (z1, sx * k, sy * k, rot, mi)], smooth=True)

def inst(coll, loc, rot=(0, 0, 0), scale=1.0, parent_coll=None):
    e = bpy.data.objects.new("i", None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = rot; e.scale = (scale,) * 3; (parent_coll or sc.collection).objects.link(e); return e

# ------------------------------------------------------------------ reflective curtain-wall glass (main towers): sky and neighbours in the glass,
# interior light only on some floors, seen dimly through tinted glass (no window-cell grid)
def glass_mat(name, tint, litfrac=0.16, inten=0.3, fh=4.0, bw=1.5, diagrid=0.0, metal=0.85):
    m, g, b = new_mat(name)
    uv = g.sep(g.node("ShaderNodeUVMap").outputs[0]); u, v = uv[0], uv[1]
    seed = g.m('MULTIPLY', g.node("ShaderNodeObjectInfo").outputs["Random"], 997.0)
    fv = g.m('DIVIDE', v, fh); fl = g.m('FLOOR', fv); fvf = g.m('FRACT', fv)
    fu = g.m('DIVIDE', u, bw); bay = g.m('FLOOR', fu); fuf = g.m('FRACT', fu)
    slab = g.m('LESS_THAN', fvf, 0.13); mul = g.m('LESS_THAN', fuf, 0.035)
    fa, fc = g.wn(g.xyz(seed, fl, 7.0)); fcs = g.sep(fc)
    T = g.node("ShaderNodeValue"); TIME_NODES.append(T)
    on = g.m('MULTIPLY_ADD', g.m('SINE', g.m('MULTIPLY', g.m('ADD', T.outputs[0], fcs[1]), TAU)), 1.6, 0.5, clamp=True)
    lit = g.m('MAXIMUM', g.m('LESS_THAN', fa, litfrac * 0.7), g.m('MULTIPLY', g.m('GREATER_THAN', fa, 0.965), on))
    var = g.mapr(g.noise(g.xyz(g.m('MULTIPLY', u, 0.06), g.m('MULTIPLY', fl, 0.37), seed), scale=1.0, detail=2.0), 0.45, 0.72, 0.0, 1.0)
    col = g.ramp(fcs[0], [(0.0, lin("#ffc27e")), (0.5, lin("#ffdcb0")), (0.85, lin("#fff2e0")), (1.0, lin("#e8eeff"))])
    k = g.m('MULTIPLY', g.m('MULTIPLY', lit, var), g.m('MULTIPLY', g.m('SUBTRACT', 1.0, g.m('MAXIMUM', slab, mul)), g.m('MULTIPLY_ADD', fcs[2], inten, 0.35 * inten)))
    line = None
    if diagrid:
        a1 = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', g.m('ADD', u, v), diagrid)), 0.03)
        a2 = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', g.m('SUBTRACT', u, v), diagrid)), 0.03)
        line = g.m('MAXIMUM', a1, a2); k = g.m('MULTIPLY', k, g.m('SUBTRACT', 1.0, line))
    g.set(b.inputs["Emission Color"], g.v('ADD', g.v('SCALE', col, scale=k), (0.003, 0.0035, 0.006)))
    b.inputs["Emission Strength"].default_value = 1.0
    base = g.mix(slab, lin(tint), lin(tint, 0.35)); base = g.mix(mul, base, lin("#9aa0aa"))
    met = g.mix(slab, (metal, metal, metal, 1), (0.45, 0.45, 0.45, 1))
    rn = g.noise(g.node("ShaderNodeNewGeometry").outputs["Position"], scale=0.02, detail=3)
    rough = g.m('ADD', g.mapr(rn, 0.3, 0.7, 0.012, 0.05), g.m('MULTIPLY', slab, 0.25))
    if line is not None:
        base = g.mix(line, base, lin("#b4b8c0")); rough = g.m('ADD', rough, g.m('MULTIPLY', line, 0.25))
    g.set(b.inputs["Base Color"], base); g.set(b.inputs["Metallic"], met); g.set(b.inputs["Roughness"], rough)
    _, cp = g.wn(g.xyz(bay, fl, g.m('ADD', seed, 5.0)))
    tilt = g.v('SCALE', g.v('SUBTRACT', cp, (0.5, 0.5, 0.5)), scale=0.05)
    g.set(b.inputs["Normal"], g.v('NORMALIZE', g.v('ADD', g.node("ShaderNodeNewGeometry").outputs["Normal"], tilt)))
    return m

GL = {
    "blue":   glass_mat("g_blue",   "#7a8cc8", 0.15),
    "violet": glass_mat("g_violet", "#8c86c4", 0.13),
    "teal":   glass_mat("g_teal",   "#6f9cae", 0.16),
    "silver": glass_mat("g_silver", "#a2aabd", 0.14, metal=0.8),
    "bronze": glass_mat("g_bronze", "#ae9572", 0.18),
    "dark":   glass_mat("g_dark",   "#5a6486", 0.12),
    "diag":   glass_mat("g_diag",   "#8090c4", 0.14, diagrid=16.0),
}
GL_PICK = ["blue", "blue", "violet", "violet", "teal", "silver", "bronze", "dark", "diag"]

# ------------------------------------------------------------------ sand / stone masonry (podiums, low-rise, villas, mosques)
def stone_mat(name, col, win=0.0, shop=0.0, inten=0.8, glow=0.0):
    m, g, b = new_mat(name)
    uv = g.sep(g.node("ShaderNodeUVMap").outputs[0]); u, v = uv[0], uv[1]
    seed = g.m('MULTIPLY', g.node("ShaderNodeObjectInfo").outputs["Random"], 991.0)
    P = g.node("ShaderNodeNewGeometry").outputs["Position"]
    nz = g.noise(P, scale=0.18, detail=5)
    base = g.mix(g.mapr(nz, 0.3, 0.7, 0, 1), lin(col), lin(col, 0.72))
    band = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', v, 4.2)), 0.06)
    base = g.mix(g.m('MULTIPLY', band, 0.5), base, lin(col, 0.5))
    emis = None
    if win:
        bay = g.m('FLOOR', g.m('DIVIDE', u, 4.5)); fl = g.m('FLOOR', g.m('DIVIDE', v, 4.2))
        fu = g.m('FRACT', g.m('DIVIDE', u, 4.5)); fvv = g.m('FRACT', g.m('DIVIDE', v, 4.2))
        opn = g.m('MULTIPLY', g.m('MULTIPLY', g.m('GREATER_THAN', fu, 0.3), g.m('LESS_THAN', fu, 0.72)),
                  g.m('MULTIPLY', g.m('GREATER_THAN', fvv, 0.32), g.m('LESS_THAN', fvv, 0.82)))
        opn = g.m('MULTIPLY', opn, g.m('GREATER_THAN', v, 5.0))
        rv, rc = g.wn(g.xyz(bay, fl, seed)); rcs = g.sep(rc)
        lit = g.m('MULTIPLY', opn, g.m('LESS_THAN', rv, win))
        wc = g.ramp(rcs[0], [(0.0, lin("#ffb064")), (0.6, lin("#ffd4a0")), (1.0, lin("#fff0dc"))])
        emis = g.v('SCALE', wc, scale=g.m('MULTIPLY', lit, g.m('MULTIPLY_ADD', g.m('POWER', rcs[1], 2.0), 1.4 * inten, 0.15 * inten)))
        base = g.mix(opn, base, lin("#141820"))
    if shop:
        sb = g.m('MULTIPLY', g.m('LESS_THAN', v, 4.6), g.m('GREATER_THAN', g.m('FRACT', g.m('DIVIDE', u, 7.0)), 0.1))
        rv2, _ = g.wn(g.xyz(g.m('FLOOR', g.m('DIVIDE', u, 7.0)), seed, 3.0))
        se = g.v('SCALE', lin("#ffc890"), scale=g.m('MULTIPLY', sb, g.m('MULTIPLY_ADD', rv2, shop, 0.3 * shop)))
        emis = se if emis is None else g.v('ADD', emis, se)
        base = g.mix(sb, base, lin("#151a20"))
    if glow:   # floodlit from below by ground fixtures: brighter near the base
        fe = g.v('SCALE', lin("#ffc890"), scale=g.mapr(v, 0.0, 40.0, glow, glow * 0.25))
        emis = fe if emis is None else g.v('ADD', emis, fe)
    if emis is not None:
        g.set(b.inputs["Emission Color"], emis); b.inputs["Emission Strength"].default_value = 1.0
    g.set(b.inputs["Base Color"], base); g.set(b.inputs["Roughness"], g.mapr(nz, 0.3, 0.7, 0.62, 0.9))
    return m

ST = {
    "st_sand":  stone_mat("st_sand",  "#c9b18c", win=0.16, glow=0.06),
    "st_white": stone_mat("st_white", "#dcd4c4", win=0.18, glow=0.06),
    "st_beige": stone_mat("st_beige", "#b8a184", win=0.13, glow=0.06),
}
POD = [stone_mat("pod_sand", "#c8b089", win=0.10, shop=0.55, glow=0.05), stone_mat("pod_stone", "#d6ccb8", win=0.08, shop=0.55, glow=0.05)]

def lens(a, b, n=20):
    R = (a * a + b * b) / (2 * b); pts = []
    for k in range(n):
        x = a - 2 * a * k / n; pts.append((x, math.sqrt(max(R * R - x * x, 0)) - (R - b)))
    for k in range(n):
        x = -a + 2 * a * k / n; pts.append((x, -(math.sqrt(max(R * R - x * x, 0)) - (R - b))))
    return pts

TOWER_MATS = None
def tower(name, x, y, H, shape, fac, crown="flat", led=None, twist=0.0, taper=1.0, setbacks=(), rot=0.0, podium=True, z0=2.2, seed=0, lean=0.0, retail=None):
    """material slots: 0 facade, 1 roof, 2 LED, 3 fin, 4 retail band, 5 spire. lean: sail-like offset of upper floors"""
    r = random.Random(seed); mb = MB()
    prof, smooth = shape
    sb = sorted(setbacks)
    def scale_at(zz):
        s = 1.0 + (taper - 1.0) * zz / H
        for zs, f in sb:
            if zz >= zs: s *= f
        return s
    rings = []
    rh = 9.0 if podium else 0.0
    rings.append((0.0, 1.0, 1.0, rot, 4 if podium else 0))
    if podium: rings.append((rh, 1.0, 1.0, rot + twist * rh / H, 4))
    zc = H if crown in ("flat", "spire") else H * 0.93
    steps = max(2, int((zc - rh) / 12.0))
    zs_list = [rh + (zc - rh) * k / steps for k in range(1, steps + 1)]
    for zs, f in sb:
        zs_list.append(zs - 1e-3)
    zs_list = sorted(set(round(zz, 4) for zz in zs_list))
    for zz in zs_list:
        for zs, f in sb:
            if abs(zz - (zs - 1e-3)) < 1e-3:
                s0 = scale_at(zs - 0.01); rings.append((zs, s0, s0, rot + twist * zs / H, 0))
                rings.append((zs, s0 * f, s0 * f, rot + twist * zs / H, 1)); break
        else:
            s = scale_at(zz); rings.append((zz, s, s, rot + twist * zz / H, 0))
    sT = scale_at(zc); rT = rot + twist * zc / H
    top = zc
    if crown == "fins":
        top = H; rings.append((H, sT, sT, rT, 3))
    elif crown == "slope":
        hc = H - zc
        for k in range(1, 4):
            t = k / 3; rings.append((zc + hc * t, sT * (1 - 0.72 * t), sT * (1 - 0.72 * t), rT, 3))
        top = H
    elif crown == "blade":                       # sloped, knife-edge top: rings shrink in one axis only
        hc = H - zc
        for k in range(1, 4):
            t = k / 3; rings.append((zc + hc * t * 1.6, sT * (1 - 0.85 * t), sT, rT, 0))
        top = zc + hc * 1.6
    elif crown == "flat":
        rings.append((zc + 2.5, sT, sT, rT, 3)); top = zc + 2.5
    elif crown == "spire":
        rings.append((zc + 3.0, sT, sT, rT, 3)); top = zc + 3.0
    if lean:
        rings = [rr[:5] + (lean * (rr[0] / H) ** 2, 0.0) for rr in rings]
    loft(mb, prof, rings, smooth, cap_mi=1)
    if led and not lean:
        if crown == "slope": led_band(mb, prof, zc + 0.3, zc + 1.6, sT, sT, rT, 2)
        elif crown == "fins": led_band(mb, prof, H - 1.4, H, sT, sT, rT, 2); led_band(mb, prof, zc, zc + 1.0, sT, sT, rT, 2)
        elif crown != "blade": led_band(mb, prof, top - 1.2, top, sT, sT, rT, 2)
    if crown == "spire":
        sh = r.uniform(45, 95); cp = ellipse(2.4, 2.4, 16); ox = lean if lean else 0.0
        loft(mb, cp, [(top, 1.0, 1.0, 0, 5, ox, 0), (top + sh * 0.5, 0.6, 0.6, 0, 5, ox, 0), (top + sh, 0.12, 0.12, 0, 5, ox, 0)], True, cap_mi=5)
        if led and not lean: led_band(mb, cp, top + 0.5, top + 2.0, 1.0, 1.0, 0, 2, out=0.25)
    mats = [fac, M_ROOF, LED[led] if led else M_ROOF, M_FIN, retail or F["retail"], M_SPIRE]
    o = mb.obj(name, mats, loc=(x, y, z0))
    return o

def podium_block(x, y, w, d, hp, rot, seed):
    mb = MB(); pf = rrect(w, d, 3.0, 3)
    loft(mb, pf, [(0.0, 1, 1, rot, 0), (hp, 1, 1, rot, 0), (hp + 1.2, 1.01, 1.01, rot, 0)], True, cap_mi=1)
    mb.obj("pod%d" % seed, [POD[seed % 2], M_ROOF], loc=(x, y, ZT0))

# ------------------------------------------------------------------ city layout
ZT0 = 2.2
ROAD_Y0, ROAD_DY, ROAD_X0, ROAD_DX, RW = 650.0, 150.0, -1500.0, 170.0, 16.0
QUAY_Y, PEN_Y, PEN_X = 520.0, 330.0, 90.0
rng = random.Random(7)
OCC = []
def free(x, y, r):
    return all(math.hypot(x - a, y - b) > r + c + 6 for a, b, c in OCC)

SHAPES = ["box", "rbox", "ellipse", "tri", "oct", "hex", "rbox", "blade", "sail", "box"]
def make_shape(kind, w, d):
    if kind == "box": return rrect(w, d, 0.8, 2), True
    if kind == "rbox": return rrect(w, d, min(w, d) * 0.28, 5), True
    if kind == "ellipse": return ellipse(w / 2, d / 2), True
    if kind == "tri": return rpoly(3, w * 0.62, w * 0.14, 6), True
    if kind == "oct": return rpoly(8, w * 0.55, 2.0, 2, 22.5), True
    if kind == "hex": return rpoly(6, w * 0.55, 3.0, 3, 0), True
    if kind in ("blade", "sail"): return lens(w * 0.62, d * 0.28), True
    return rrect(w, d, 1.0, 2), True

n_t = 0
def place_tower(x, y, H, size, style=None, led=None, crown=None, kind=None, hero=False, r_=rng):
    global n_t
    big = H >= 110
    kind = kind or (r_.choice(SHAPES) if big else "box")
    w = size; d = size * r_.uniform(0.7, 1.0) if kind in ("box", "rbox", "ellipse", "blade", "sail") else size
    if not free(x, y, max(w, d) * 0.6): return None
    OCC.append((x, y, max(w, d) * 0.6))
    if big: fac = GL[style if style in GL else r_.choice(GL_PICK)]
    else: fac = (ST.get(style) or F.get(style)) if style else ST[r_.choice(list(ST))]
    if crown is None:
        crown = r_.choice(["flat", "fins", "slope", "spire", "spire", "blade"]) if H > 200 else r_.choice(["flat", "flat", "fins", "slope"])
        if kind in ("blade", "sail") and r_.random() < 0.6: crown = "blade"
    twist = 0.0
    if kind in ("ellipse", "tri", "rbox", "blade", "oct") and r_.random() < 0.35 and not hero and big:
        twist = math.radians(r_.uniform(18, 45)) * r_.choice([-1, 1])
    taper = r_.choice([1.0, 1.0, r_.uniform(0.6, 0.85), r_.uniform(0.85, 0.97)]) if big else 1.0
    sb = []
    if H > 150 and r_.random() < 0.55:
        for k in range(r_.randint(1, 3)): sb.append((H * r_.uniform(0.4, 0.85), r_.uniform(0.8, 0.92)))
    lean = (size * r_.uniform(0.35, 0.6) * r_.choice([-1, 1])) if kind == "sail" else 0.0
    rot = math.radians(r_.uniform(-50, 50)) if kind in ("blade", "sail") else math.radians(r_.choice([0, 0, 0, r_.uniform(-40, 40)]))
    n_t += 1
    if big and not hero and r_.random() < 0.8:
        podium_block(x, y, w * 1.7, d * 1.6 + 8, r_.uniform(10, 22), rot if kind not in ("blade", "sail") else 0.0, n_t)
    return tower("t%d" % n_t, x, y, H, make_shape(kind, w, d), fac, crown, led if not lean else None, twist, taper, sb, rot,
                 podium=not big, seed=n_t, lean=lean, retail=POD[n_t % 2] if not big else None)

# two generic mosques in the low city along the waterfront (dome, drum, two minarets, floodlit from below)
M_MOSQ = stone_mat("mosque", "#ddd2bc", glow=0.22)
M_DOME = stone_mat("dome", "#e4dccb", glow=0.30)
M_LANT = emit_mat("lantern", "#ffcf96", 1.1)
def mosque(x, y, rot, s=1.0):
    OCC.append((x, y, 34 * s)); mb = MB()
    loft(mb, rrect(36 * s, 30 * s, 1.0, 2), [(0, 1, 1, rot, 0), (11 * s, 1, 1, rot, 0), (12 * s, 1.02, 1.02, rot, 0)], True, cap_mi=3)
    oc = rpoly(8, 10 * s, 0.5, 1, 22.5)
    loft(mb, oc, [(12 * s, 1, 1, rot, 0), (16 * s, 1, 1, rot, 0)], True)
    rings = []
    for k in range(9):
        ph = (math.pi / 2) * k / 8; rings.append((16 * s + 10.5 * s * math.sin(ph), 1.05 * math.cos(ph) + 0.02, 1.05 * math.cos(ph) + 0.02, rot, 1))
    loft(mb, ellipse(10 * s, 10 * s, 28), rings, True, cap_mi=1)
    mb.box(-0.15, 0.15, -0.15, 0.15, 26.4 * s, 29.5 * s, 2)
    c, sn = math.cos(rot), math.sin(rot)
    for sx_ in (-1, 1):
        px, py = sx_ * 20 * s, -13 * s; mx, my = px * c - py * sn, px * sn + py * c
        mp = [(a + mx, b + my) for a, b in rpoly(8, 2.3 * s, 0.3, 1, 22.5)]
        loft(mb, mp, [(0, 1, 1, 0, 0), (32 * s, 1, 1, 0, 0), (32 * s, 1, 1, 0, 0)], True)
        bp = [(a + mx, b + my) for a, b in rpoly(8, 3.4 * s, 0.3, 1, 22.5)]
        loft(mb, bp, [(32 * s, 1, 1, 0, 0), (33.2 * s, 1, 1, 0, 0)], True, cap_mi=0)
        up = [(a + mx, b + my) for a, b in rpoly(8, 1.8 * s, 0.3, 1, 22.5)]
        loft(mb, up, [(33.2 * s, 1, 1, 0, 0), (40 * s, 1, 1, 0, 2), (41 * s, 1, 1, 0, 0), (48 * s, 0.08, 0.08, 0, 0)], True, cap_mi=0)
    mb.box(-18 * s, 18 * s, -16.2 * s, -15.6 * s, 0.0, 0.35, 2)          # ground floodlight fixtures (the stone glow)
    mb.obj("mosque", [M_MOSQ, M_DOME, M_LANT, M_ROOF], loc=(x, y, ZT0))
mosque(-300, 615, 0.0); mosque(-40, 617, 0.0, 0.85)

# hero tower: the one gold crown, centre-left of the cluster
place_tower(-95, 1095, 430, 52, "blue", "gold", "fins", "rbox", hero=True)
specials = [(-330, 1240, 360, 46, "dark", "azure", "spire", "box"), (210, 1010, 330, 46, "violet", None, "blade", "sail"),
            (420, 1270, 300, 40, "diag", "white", "fins", "oct"), (-520, 980, 255, 42, "teal", None, "blade", "blade"),
            (80, 1330, 345, 36, "silver", "azure", "spire", "hex"), (-230, 900, 230, 40, "bronze", None, "flat", "tri"),
            (600, 1050, 240, 38, "violet", "magenta", "slope", "rbox"), (-700, 1300, 280, 44, "blue", "white", "spire", "box"),
            (330, 880, 210, 30, "teal", "cyan", "spire", "ellipse")]
for sx_, sy_, sh_, ss_, st_, sl_, sc_, sk_ in specials: place_tower(sx_, sy_, sh_, ss_, st_, sl_, sc_, sk_)
# cluster: one building per city block, taller toward the centre
for j in range(0, 6):
    for i in range(0, 19):
        bx = ROAD_X0 + i * ROAD_DX + ROAD_DX / 2; by = ROAD_Y0 + j * ROAD_DY + ROAD_DY / 2
        if abs(bx) > 1000: continue
        for k in range(rng.choice([1, 1, 2])):
            x = bx + rng.uniform(-40, 40); y = by + rng.uniform(-35, 35)
            rr = math.hypot((x + 60) / 1.3, y - 1120)
            Hh = 60 + 250 * math.exp(-rr ** 2 / (2 * 420 ** 2)) * rng.uniform(0.3, 1.0) ** 1.6
            led = rng.choice([None, None, None, "white", "azure", "cyan"]) if Hh > 200 else None
            place_tower(x, y, Hh, rng.uniform(24, 42), led=led)
# waterfront row (mainland) and peninsula: stone/sand mid-rises
for x in np.arange(-1400, 60, 48):
    xx = x + rng.uniform(-6, 6)
    place_tower(xx, 608 + rng.uniform(-6, 6), rng.uniform(18, 66), rng.uniform(22, 34), rng.choice(["st_sand", "st_white", "resi", "st_beige", "white"]), crown="flat", kind=rng.choice(["box", "box", "rbox"]))
for x in np.arange(150, 1500, 46):
    for y in (420.0, 495.0):
        place_tower(x + rng.uniform(-8, 8), y + rng.uniform(-8, 8), rng.uniform(22, 80) * (1.15 if y > 450 else 0.9), rng.uniform(22, 34),
                    rng.choice(["st_sand", "st_white", "resi", "st_beige", "white"]), crown="flat", kind=rng.choice(["box", "rbox", "box"]))
# background city receding into haze
for j in range(4, 20):
    for i in range(-6, 26):
        bx = ROAD_X0 + i * ROAD_DX + ROAD_DX / 2; by = ROAD_Y0 + j * ROAD_DY + ROAD_DY / 2
        if rng.random() < 0.45: continue
        Hh = rng.uniform(30, 90) + (rng.uniform(80, 220) if rng.random() < 0.3 else 0)
        if math.hypot(bx, by - 1100) < 900: Hh = min(Hh, rng.uniform(60, 160))
        place_tower(bx + rng.uniform(-30, 30), by + rng.uniform(-30, 30), Hh, rng.uniform(24, 44),
                    led=("white" if (Hh > 220 and rng.random() < 0.3) else None))
# low fill between towers: sand and stone 4-12 storey blocks
for j in range(0, 8):
    for i in range(-2, 22):
        bx = ROAD_X0 + i * ROAD_DX + ROAD_DX / 2; by = ROAD_Y0 + j * ROAD_DY + ROAD_DY / 2
        for k in range(3):
            place_tower(bx + rng.uniform(-55, 55), by + rng.uniform(-48, 48), rng.uniform(12, 40), rng.uniform(16, 28),
                        rng.choice(["st_sand", "st_white", "st_beige", "st_sand"]), crown="flat", kind="box")
print("towers:", n_t, flush=True)

# low-rise villas (instanced): two storeys, roof terraces, parapets
M_VILLA = [stone_mat("villa_a", "#ddd3bf", win=0.22, inten=0.7), stone_mat("villa_b", "#cbb491", win=0.2, inten=0.7)]
def villa(seed):
    r = random.Random(seed); mb = MB(); w, d = r.uniform(12, 18), r.uniform(10, 15)
    loft(mb, rrect(w, d, 0.2, 1), [(0, 1, 1, 0, 0), (7.4, 1, 1, 0, 0), (8.4, 1, 1, 0, 0)], True, cap_mi=1)
    ox = r.uniform(-2, 2)
    loft(mb, [(a + ox, b) for a, b in rrect(w * 0.55, d * 0.6, 0.2, 1)], [(8.4, 1, 1, 0, 0), (11.8, 1, 1, 0, 0), (12.6, 1, 1, 0, 0)], True, cap_mi=1)
    coll = bpy.data.collections.new("villa%d" % seed); mb.obj("villa%d" % seed, [M_VILLA[seed % 2], M_ROOF], coll)
    return coll
VILLAS = [villa(s) for s in range(6)]
vr = random.Random(23); nv = 0
for k in range(2600):
    x, y = vr.uniform(-2600, 2600), vr.uniform(640, 2900)
    if not free(x, y, 9): continue
    if (abs(((y - ROAD_Y0 + RW / 2) % ROAD_DY)) < RW + 9) or (abs(((x - ROAD_X0 + RW / 2) % ROAD_DX)) < RW + 9): continue
    OCC.append((x, y, 9)); nv += 1
    inst(VILLAS[vr.randrange(len(VILLAS))], (x, y, ZT0), (0, 0, vr.choice([0, math.pi / 2, math.pi, -math.pi / 2])))
print("villas:", nv, flush=True)

# ------------------------------------------------------------------ land, quay walls, roads
def land_mat():
    m, g, b = new_mat("land")
    p = g.sep(g.node("ShaderNodeNewGeometry").outputs["Position"]); x, y = p[0], p[1]
    ry = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', g.m('SUBTRACT', y, ROAD_Y0 - RW / 2), ROAD_DY)), RW / ROAD_DY)
    rx = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', g.m('SUBTRACT', x, ROAD_X0 - RW / 2), ROAD_DX)), RW / ROAD_DX)
    grid = g.m('MULTIPLY', g.m('MAXIMUM', rx, ry), g.m('GREATER_THAN', y, 600.0))
    wf1 = g.m('MULTIPLY', g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', y, 557.0)), 9.0), g.m('LESS_THAN', x, 75.0))
    wf2 = g.m('MULTIPLY', g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', y, 364.0)), 8.0), g.m('GREATER_THAN', x, 105.0))
    road = g.m('MAXIMUM', grid, g.m('MAXIMUM', wf1, wf2))
    nz = g.noise(g.node("ShaderNodeNewGeometry").outputs["Position"], scale=0.12, detail=5)
    pav = g.mix(g.mapr(nz, 0.3, 0.7, 0, 1), lin("#77726a"), lin("#615d57"))
    tile = g.m('MULTIPLY', g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', x, 1.2)), 0.04), 1.0)
    pav = g.mix(g.m('MULTIPLY', tile, 0.5), pav, lin("#4a4744"))
    g.set(b.inputs["Base Color"], g.mix(road, pav, g.mix(g.mapr(nz, 0.3, 0.7, 0, 1), lin("#222225"), lin("#1a1a1c"))))
    g.set(b.inputs["Roughness"], g.mapr(nz, 0.3, 0.7, 0.55, 0.85))
    pool = g.m('MULTIPLY', grid, g.m('MULTIPLY_ADD', g.mapr(nz, 0.3, 0.7, 0, 1), 0.5, 0.5))   # sodium-lit asphalt
    g.set(b.inputs["Emission Color"], g.v('SCALE', (1.0, 0.42, 0.12), scale=pool)); b.inputs["Emission Strength"].default_value = 0.35
    return m
def quay_mat():
    m, g, b = new_mat("quay"); P = g.node("ShaderNodeNewGeometry").outputs["Position"]; p = g.sep(P)
    seam = g.m('MAXIMUM', g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', p[0], 6.0)), 0.006), g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', p[1], 6.0)), 0.006))
    seam = g.m('MAXIMUM', seam, g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', p[2], 1.75)), 0.05))
    nz = g.noise(P, scale=0.4, detail=6)
    wet = g.mapr(p[2], 0.2, 0.9, 1.0, 0.0)
    c = g.mix(g.mapr(nz, 0.3, 0.7, 0, 1), lin("#8f8a80"), lin("#6d6961"))
    c = g.mix(g.m('MULTIPLY', wet, 0.85), c, lin("#2c2f2c")); c = g.mix(g.m('MULTIPLY', seam, 0.8), c, lin("#2a2826"))
    g.set(b.inputs["Base Color"], c); g.set(b.inputs["Roughness"], g.mapr(wet, 0, 1, 0.85, 0.35))
    return m
M_LAND, M_QUAY = land_mat(), quay_mat()
SHORE = [(-7000, QUAY_Y), (70, QUAY_Y), (PEN_X, QUAY_Y - 20), (PEN_X, PEN_Y + 20), (PEN_X + 20, PEN_Y), (7000, PEN_Y)]
mb = MB(); ZT, ZB = 2.2, -4.0
poly = SHORE + [(7000, 9000), (-7000, 9000)]
o = len(mb.v); mb.v += [(x, y, ZT) for x, y in poly]; mb.face(list(range(o, o + len(poly)))[::-1][::-1], 0)
for (x0, y0), (x1, y1) in zip(SHORE[:-1], SHORE[1:]):
    o = len(mb.v); mb.v += [(x0, y0, ZB), (x1, y1, ZB), (x1, y1, ZT), (x0, y0, ZT)]; mb.face([o, o + 1, o + 2, o + 3], 1)
    # coping stone along the edge
land = mb.obj("land", [M_LAND, M_QUAY])
# fix winding of the top face so its normal points up
lm = land.data
if lm.polygons[0].normal.z < 0: lm.polygons[0].flip()
for p in lm.polygons[1:]:
    c = p.center
    if (c.y - 4000) * p.normal.y > 0 and abs(p.normal.y) > 0.5: p.flip()
lm.update()
# wall normals must face the water (toward smaller y / smaller x)
for p in lm.polygons[1:]:
    if p.normal.y > 0.5 or p.normal.x > 0.5: p.flip()
lm.update()

# ------------------------------------------------------------------ street lights (sodium), lamp heads and poles
SODIUM = (1.0, 0.50, 0.17)
lamp_data = bpy.data.lights.new("sodium", 'POINT'); lamp_data.energy = 900; lamp_data.color = SODIUM; lamp_data.shadow_soft_size = 0.25
lamp_city = bpy.data.lights.new("sodium_c", 'POINT'); lamp_city.energy = 1100; lamp_city.color = SODIUM; lamp_city.shadow_soft_size = 0.25
M_LHEAD = emit_mat("lamphead", "#ffb066", 35.0); M_POLE = mat("pole", "#3d4045", 0.4, 0.8)
lights_coll = bpy.data.collections.new("lights"); sc.collection.children.link(lights_coll)
heads, poles = MB(), MB()
LAMPS = []
def lamp(x, y, h=9.0, data=None, pole=True, light=True):
    LAMPS.append((x, y))
    if light: lo = bpy.data.objects.new("L", data or lamp_data); lo.location = (x, y, ZT + h - 0.4); lights_coll.objects.link(lo)
    heads.box(x - 0.35, x + 0.35, y - 0.18, y + 0.18, ZT + h - 0.3, ZT + h - 0.15)
    if pole: poles.box(x - 0.09, x + 0.09, y - 0.09, y + 0.09, ZT, ZT + h - 0.1); poles.box(x - 0.05, x + 0.05, y - 0.05, y + 0.05, ZT + h - 0.15, ZT + h)
for x in np.arange(-1600, 70, 26): lamp(x, QUAY_Y + 3)
for x in np.arange(-1590, 70, 34): lamp(x, 568, light=False)
for x in np.arange(PEN_X + 16, 1600, 26): lamp(x, PEN_Y + 3)
for x in np.arange(PEN_X + 30, 1600, 34): lamp(x, 374, light=False)
for y in np.arange(PEN_Y + 26, QUAY_Y - 10, 26): lamp(PEN_X + 3, y)
for j in range(0, 7):
    yy = ROAD_Y0 + j * ROAD_DY - RW / 2 - 1.5
    for x in np.arange(-1400, 1400, 42): lamp(x + (j % 2) * 21, yy, 10.0, lamp_city, light=False)
for i in range(0, 18):
    xx = ROAD_X0 + i * ROAD_DX - RW / 2 - 1.5
    if abs(xx) > 1300: continue
    for y in np.arange(620, 1600, 42): lamp(xx, y + (i % 2) * 21, 10.0, lamp_city, light=False)
heads.obj("lampheads", [M_LHEAD]); poles.obj("poles", [M_POLE])
print("lamps:", len(LAMPS), flush=True)

# ------------------------------------------------------------------ palms along the promenades
M_TRUNK = grime(mat("trunk", "#6a5846", 0.9), 2.0, 0.8, 0.95, 0.7); M_FROND = mat("frond", "#3e4a30", 0.6)
M_UPL = emit_mat("uplight", "#ffd8a8", 12.0)
def uplit(m, col, top):
    g = G(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]
    z = g.sep(g.node("ShaderNodeNewGeometry").outputs["Position"])[2]
    nz = g.sep(g.node("ShaderNodeNewGeometry").outputs["Normal"])[2]
    k = g.m('MULTIPLY', g.mapr(z, 0.0, top, 1.0, 0.25), g.mapr(nz, 0.3, -0.6, 0.35, 1.0))
    g.set(b.inputs["Emission Color"], g.v('SCALE', lin(col), scale=k)); b.inputs["Emission Strength"].default_value = 1.0
uplit(M_TRUNK, "#4a3018", 14.0); uplit(M_FROND, "#5a4422", 16.0)
M_FROND.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 0.0
def make_palm(seed):
    r = random.Random(seed); mb = MB(); h = r.uniform(8, 12); lean = r.uniform(-0.6, 0.6)
    cp = ellipse(0.3, 0.3, 8)
    rings = []
    for k in range(7):
        t = k / 6; rings.append((h * t, 1.0 - 0.3 * t, 1.0 - 0.3 * t, 0, 0))
    o0 = len(mb.v); loft(mb, cp, rings, True)
    for i in range(o0, len(mb.v)):
        x, y, z = mb.v[i]; mb.v[i] = (x + lean * (z / h) ** 2, y, z)
    tx, tz = lean, h
    for k in range(15):
        a = TAU * k / 15 + r.uniform(-0.15, 0.15); L = r.uniform(3.6, 4.8); up = r.uniform(0.2, 0.9)
        ca, sa = math.cos(a), math.sin(a); o = len(mb.v); seg = 6
        for s in range(seg + 1):
            t = s / seg; dist = L * t; zz = tz + up * L * t - 1.6 * L * t * t * 0.55
            wdt = 0.45 * math.sin(math.pi * min(1.0, t * 1.15 + 0.05))
            cx, cy = tx + ca * dist, sa * dist
            mb.v += [(cx - sa * wdt, cy + ca * wdt, zz - 0.08), (cx + sa * wdt, cy - ca * wdt, zz - 0.08), (cx, cy, zz + 0.05)]
        for s in range(seg):
            b0 = o + 3 * s; b1 = b0 + 3
            mb.face([b0, b1, b1 + 2, b0 + 2], 1, smooth=True); mb.face([b0 + 2, b1 + 2, b1 + 1, b0 + 1], 1, smooth=True)
    mb.box(-0.25, 0.25, -0.25, 0.25, 0.0, 0.12, 2)                       # ground uplight at the trunk
    coll = bpy.data.collections.new("palm%d" % seed); mb.obj("palm%d" % seed, [M_TRUNK, M_FROND, M_UPL], coll)
    return coll
PALMS = [make_palm(s) for s in range(4)]
pr = random.Random(11)
for x in np.arange(-1600, 70, 9): inst(pr.choice(PALMS), (x + pr.uniform(-1.5, 1.5), QUAY_Y + 9 + pr.uniform(-1, 1), ZT), (0, 0, pr.uniform(0, TAU)), pr.uniform(1.25, 1.5))
for x in np.arange(PEN_X + 10, 1600, 9): inst(pr.choice(PALMS), (x + pr.uniform(-1.5, 1.5), PEN_Y + 9 + pr.uniform(-1, 1), ZT), (0, 0, pr.uniform(0, TAU)), pr.uniform(1.25, 1.5))
for y in np.arange(PEN_Y + 18, QUAY_Y - 10, 10): inst(pr.choice(PALMS), (PEN_X + 9, y, ZT), (0, 0, pr.uniform(0, TAU)), pr.uniform(1.2, 1.45))

# ------------------------------------------------------------------ water (looping 4D noise ripples) and wakes
def make_wake_texture(path):
    if os.path.exists(path): return
    nx, ny, Lw, Ww = 1024, 704, 96.0, 64.0
    s = np.linspace(0, Lw, nx)[None, :]; yl = np.linspace(-Ww / 2, Ww / 2, ny)[:, None]; ay = np.abs(yl)
    rs = np.random.RandomState(3)
    def fnoise(sig): n = gblur(rs.randn(ny, nx), sig); return (n - n.mean()) / (n.std() + 1e-9)
    n1, n2 = fnoise(6), fnoise(2)
    ta = math.tan(math.radians(19.47)); a = ay - s * ta
    wa = 1.2 + 0.10 * s
    env_out = np.exp(-(np.maximum(a, 0) / (0.5 * wa)) ** 2); env_in = np.exp(-(np.minimum(a, 0) / (2.2 * wa)) ** 2)
    env = env_out * env_in / np.sqrt(1 + s / 12.0) * (s > 1.0)
    b = math.radians(55); ph = (s * math.cos(b) + ay * math.sin(b)) / 3.2
    h_div = env * np.cos(TAU * ph + 0.6 * n1)
    st = np.clip(s - 7.0, 0, None)
    band = np.exp(-(yl / (1.1 + 0.05 * st)) ** 2) * np.exp(-st / 50.0) * (s > 7.0)
    h_c = band * (0.6 * n2 + 0.3 * n1)
    foam = band * np.clip(0.75 + 0.35 * n1 + 0.25 * n2, 0, 1.4) * 1.1
    foam += 0.9 * np.exp(-(a / 0.7) ** 2) * np.exp(-s / 9.0) * (s > 0.5)
    foam += 0.35 * env * np.clip(np.cos(TAU * ph + 0.6 * n1), 0, 1) ** 6 * np.exp(-s / 22.0)
    fade = np.clip((Lw - s) / 18.0, 0, 1) * np.clip((Ww / 2 - ay) / 6.0, 0, 1) * np.clip(s / 1.0, 0, 1)
    h = np.clip((0.9 * h_div + h_c) * fade, -1, 1); foam = np.clip(foam * fade, 0, 1)
    img = np.stack([0.5 + 0.5 * h, foam, np.zeros_like(h)], -1)
    from PIL import Image
    Image.fromarray((img * 255 + 0.5).astype(np.uint8)[::-1]).save(path)

WAKE_PNG = os.path.join(HERE, "tex", "wake.png"); os.makedirs(os.path.dirname(WAKE_PNG), exist_ok=True); make_wake_texture(WAKE_PNG)
WAKE_IMG = bpy.data.images.load(WAKE_PNG); WAKE_IMG.colorspace_settings.name = 'Non-Color'

def water_mat(name, wake=False):
    m, g, b = new_mat(name)
    P = g.node("ShaderNodeNewGeometry").outputs["Position"]; p = g.sep(P)
    T = g.node("ShaderNodeValue"); TIME_NODES.append(T)
    th = g.m('MULTIPLY', T.outputs[0], TAU); ct, st = g.m('COSINE', th), g.m('SINE', th)
    def layer(kx, ky, R, detail, amp, off):
        vec = g.xyz(g.m('MULTIPLY', p[0], kx), g.m('MULTIPLY', p[1], ky), g.m('MULTIPLY_ADD', ct, R, off))
        n = g.noise(vec, g.m('MULTIPLY_ADD', st, R, off * 1.7), scale=1.0, detail=detail, rough=0.55)
        return g.m('MULTIPLY', g.m('SUBTRACT', n, 0.5), amp)
    h = g.m('ADD', layer(1 / 20.0, 1 / 4.0, 0.45, 1.0, 1.0, 0.0), layer(1 / 2.6, 1 / 1.2, 0.8, 1.0, 0.6, 13.0))
    h = g.m('ADD', h, layer(1 / 0.7, 1 / 0.45, 1.3, 0.0, 0.25, 29.0))
    d = g.node("ShaderNodeCameraData").outputs["View Distance"]
    foam = None
    if wake:
        tex = g.node("ShaderNodeTexImage"); tex.image = WAKE_IMG; tex.extension = 'CLIP'; tex.interpolation = 'Cubic'
        g.L.new(g.node("ShaderNodeUVMap").outputs[0], tex.inputs[0]); rgb = g.sep(tex.outputs["Color"])
        h = g.m('ADD', h, g.m('MULTIPLY', g.m('SUBTRACT', rgb[0], 0.5), 2.4)); foam = rgb[1]
    bmp = g.node("ShaderNodeBump"); g.set(bmp.inputs["Height"], h); bmp.inputs["Distance"].default_value = 0.12
    g.set(bmp.inputs["Strength"], g.mapr(d, 150.0, 900.0, 0.32, 0.16))
    g.set(b.inputs["Normal"], bmp.outputs[0])
    b.inputs["IOR"].default_value = 1.333
    rough = g.mapr(d, 150.0, 900.0, 0.01, 0.04)
    base = lin("#03090d")
    if foam is not None:
        g.set(b.inputs["Base Color"], g.mix(g.m('MULTIPLY', foam, 0.9), base, lin("#b9c0c8")))
        g.set(b.inputs["Roughness"], g.m('ADD', rough, g.m('MULTIPLY', foam, 0.6)))
    else:
        b.inputs["Base Color"].default_value = base; g.set(b.inputs["Roughness"], rough)
    return m
M_WATER = water_mat("water"); M_WAKE = water_mat("wake", True)
mb = MB(); mb.v += [(-9000, -3000, 0), (9000, -3000, 0), (9000, QUAY_Y + 30, 0), (-9000, QUAY_Y + 30, 0)]; mb.face([0, 1, 2, 3], 0)
mb.obj("water", [M_WATER])

# ------------------------------------------------------------------ boats
M_GEL = grime(mat("gelcoat", "#e4e3de", 0.22, 0.0, coat=0.6), 0.6, 0.18, 0.3, 0.92)
M_HULLDK = mat("hulldark", "#1c2430", 0.3, 0.0, coat=0.5)
M_BGLASS = mat("boatglass", "#0b0f14", 0.05, 0.3)
M_CABIN = mat("cabinglow", "#101214", 0.3, 0.0, "#ffd29a", 1.1)
M_NAVW = emit_mat("navwhite", "#fff3e2", 30.0)
M_WOOD = grime(mat("wood", "#5b3b22", 0.55, 0.0, coat=0.3), 1.5, 0.45, 0.65, 0.8)
M_CANOPY = mat("canopy", "#d8d2c4", 0.7)
M_STRING = emit_mat("stringlights", "#ffb35c", 12.0)
def hull_prof(L, B):
    return [(-L/2, -B/2), (-0.1*L, -B/2), (0.25*L, -0.42*B), (0.42*L, -0.2*B), (L/2, 0.0), (0.42*L, 0.2*B), (0.25*L, 0.42*B), (-0.1*L, B/2), (-L/2, B/2)]
def boat(kind, coll):
    mb = MB()
    if kind == "speed":
        L, B = 9.5, 2.9; pf = hull_prof(L, B)
        loft(mb, pf, [(-0.5, 0.8, 0.5, 0, 1), (0.05, 0.95, 0.95, 0, 1), (0.25, 0.98, 0.98, 0, 0), (1.0, 1.0, 1.0, 0, 0)], True, cap_mi=0)
        mb.box(-0.6, 0.6, -0.8, 0.8, 1.0, 1.9, 2)                                   # console + windscreen
        mb.box(-2.4, 0.4, -1.1, 1.1, 2.55, 2.65, 0)                                  # T-top
        for x0 in (-2.2, 0.2):
            for y0 in (-1.0, 1.0): mb.box(x0, x0 + 0.06, y0 - 0.03, y0 + 0.03, 1.0, 2.55, 0)
        mb.box(-1.1, -0.9, -0.1, 0.1, 2.65, 2.85, 4)                                 # all-round white light
        mb.box(-0.55, 0.5, -0.7, 0.7, 1.9, 1.92, 3)                                  # console instrument glow (tiny)
        mats = [M_GEL, M_HULLDK, M_BGLASS, M_CABIN, M_NAVW]
    else:
        L, B = 12.5, 3.6; pf = hull_prof(L, B)
        loft(mb, pf, [(-0.6, 0.8, 0.5, 0, 1), (0.05, 0.95, 0.95, 0, 1), (0.3, 0.98, 0.98, 0, 0), (1.15, 1.0, 1.0, 0, 0)], True, cap_mi=0)
        cp = [(x * 0.55 - 0.9, y * 0.7) for x, y in pf]
        loft(mb, cp, [(1.15, 1.0, 1.0, 0, 0), (1.5, 1.0, 1.0, 0, 3), (2.15, 0.93, 0.93, 0, 2), (2.3, 0.9, 0.9, 0, 0)], True, cap_mi=0)
        mb.box(-0.6, -0.4, -0.1, 0.1, 2.3, 3.1, 0); mb.box(-0.6, -0.4, -0.1, 0.1, 3.1, 3.25, 4)
        mats = [M_GEL, M_HULLDK, M_BGLASS, M_CABIN, M_NAVW]
    o = mb.obj("boat_" + kind, mats, coll)
    # wake: a patch of the same water shader with the wake height/foam texture, trailing from the bow
    wb = MB(); x0 = L / 2 + 0.5; x1 = x0 - 96.0
    wb.v += [(x0, 32, 0.02), (x0, -32, 0.02), (x1, -32, 0.02), (x1, 32, 0.02)]
    wb.face([0, 1, 2, 3], 0, [(0.0, 1.0), (0.0, 0.0), (1.0, 0.0), (1.0, 1.0)])
    wb.obj("wake_" + kind, [M_WAKE], coll)
    return coll

def curves_of(o):
    ad = o.animation_data.action
    try: return list(ad.fcurves)
    except AttributeError: return [fc for l in ad.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
def linearize(o):
    for fc in curves_of(o):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'

def mover(coll, p0, direction, D, ks, z=0.0, phase=0.0):
    """one instance per k: position p0 + dir*(k*D + phase + D*t), t=(frame-1)/300; set shifts by exactly D per clip"""
    dx, dy = direction; yaw = math.atan2(dy, dx); out = []
    for k in ks:
        e = inst(coll, (0, 0, z), (0, 0, yaw))
        for f, t in ((1, 0.0), (NF + 1, 1.0)):
            s = k * D + phase + D * t; e.location = (p0[0] + dx * s, p0[1] + dy * s, z); e.keyframe_insert("location", frame=f)
        linearize(e); out.append(e)
    return out

C_SPEED = boat("speed", bpy.data.collections.new("speedboat"))
C_CRUISER = boat("cruiser", bpy.data.collections.new("cruiser"))
LANE_A = dict(y=228.0, v=19.0); LANE_B = dict(y=292.0, v=21.0)
mover(C_SPEED, (0.0, LANE_A["y"]), (1.0, 0.0), LANE_A["v"] * 10, range(-5, 5), 0.0, 37.0)
mover(C_CRUISER, (0.0, LANE_B["y"]), (-1.0, 0.0), LANE_B["v"] * 10, range(-5, 5), 0.0, 91.0)

# moored yachts and abras (bobbing gently, integer cycles per clip)
M_DECK = mat("teak", "#6b4a2e", 0.6)
def yacht(L, seed):
    r = random.Random(seed); mb = MB(); B = L * 0.24; pf = hull_prof(L, B)
    loft(mb, pf, [(-0.8, 0.8, 0.5, 0, 1), (0.05, 0.95, 0.95, 0, 1), (0.4, 0.98, 0.98, 0, 0), (2.0, 1.0, 1.0, 0, 0)], True, cap_mi=4)
    for lvl, (sx, z0) in enumerate(((0.62, 2.0), (0.42, 4.6))):
        cp = [(x * sx - L * 0.08 * (lvl + 1), y * 0.82) for x, y in pf]
        loft(mb, cp, [(z0, 1.0, 1.0, 0, 0), (z0 + 0.6, 1.0, 1.0, 0, 3), (z0 + 2.2, 0.97, 0.97, 0, 2), (z0 + 2.6, 0.95, 0.95, 0, 0)], True, cap_mi=0)
    coll = bpy.data.collections.new("yacht%d" % seed); mb.obj("yacht%d" % seed, [M_GEL, M_HULLDK, M_BGLASS, M_CABIN, M_DECK], coll)
    return coll
def abra(seed):
    mb = MB(); L, B = 10.5, 2.8; pf = hull_prof(L, B)
    loft(mb, pf, [(-0.4, 0.8, 0.5, 0, 0), (0.9, 1.0, 1.0, 0, 0)], True, cap_mi=0)
    mb.box(-L * 0.42, L * 0.3, -B * 0.42, B * 0.42, 2.9, 3.02, 1)
    for x0 in (-L * 0.4, -L * 0.05, L * 0.27):
        for y0 in (-B * 0.4, B * 0.4): mb.box(x0, x0 + 0.08, y0 - 0.04, y0 + 0.04, 0.9, 2.9, 0)
    mb.box(-L * 0.42, L * 0.3, -B * 0.4, -B * 0.38, 2.82, 2.86, 2); mb.box(-L * 0.42, L * 0.3, B * 0.38, B * 0.4, 2.82, 2.86, 2)
    coll = bpy.data.collections.new("abra%d" % seed); mb.obj("abra%d" % seed, [M_WOOD, M_CANOPY, M_STRING], coll)
    return coll
def bob(e, seed, amp=1.0):
    r = random.Random(seed); c1, c2 = r.choice([2, 3]), r.choice([3, 4]); p1, p2 = r.uniform(0, TAU), r.uniform(0, TAU)
    yaw = e.rotation_euler[2]; z0 = e.location[2]
    for f in range(-3, NF + 5):
        t = (f - 1) / NF
        e.rotation_euler = (math.radians(1.1 * amp) * math.sin(TAU * c1 * t + p1), math.radians(0.6 * amp) * math.sin(TAU * c2 * t + p2), yaw)
        e.location[2] = z0 + 0.08 * amp * math.sin(TAU * c2 * t + p1)
        e.keyframe_insert("rotation_euler", frame=f); e.keyframe_insert("location", frame=f)
    linearize(e)
    for fc in curves_of(e): fc.extrapolation = 'CONSTANT'
Y1, Y2 = yacht(24, 1), yacht(31, 2)
for k, (y, c) in enumerate(((372, Y1), (410, Y2), (452, Y1), (488, Y1))):
    e = inst(c, (PEN_X - 6.5 - (1.5 if c is Y2 else 0), y, 0.0), (0, 0, math.pi / 2 + (math.pi if k % 2 else 0))); bob(e, 50 + k, 0.6)
AB = [abra(s) for s in (1, 2)]
for k, x in enumerate((-160, -146, -132, -60, -46)):
    e = inst(AB[k % 2], (x, QUAY_Y - 3.4, 0.0), (0, 0, math.pi / 2 + random.Random(k).uniform(-0.08, 0.08))); bob(e, 70 + k, 1.0)

# ------------------------------------------------------------------ cars on the waterfront roads (headlights / tail-lights)
M_HEAD = emit_mat("headlight", "#fff4e4", 22.0); M_TAIL = emit_mat("taillight", "#e8522e", 9.0)
def car(seed):
    r = random.Random(seed); mb = MB()
    mb.box(-2.2, 2.2, -0.88, 0.88, 0.3, 1.0, 0); mb.box(-1.2, 1.0, -0.8, 0.8, 1.0, 1.45, 1)
    for yy in (-0.6, 0.45): mb.box(2.2, 2.24, yy, yy + 0.15, 0.65, 0.78, 2); mb.box(-2.24, -2.2, yy, yy + 0.15, 0.7, 0.82, 3)
    coll = bpy.data.collections.new("car%d" % seed)
    mb.obj("car%d" % seed, [mat("paint%d" % seed, r.choice(["#e8e8e8", "#141518", "#8c9096", "#1d2a44", "#c9c2b4"]), 0.2, 0.6, coat=1.0), M_BGLASS, M_HEAD, M_TAIL], coll, bevel=0.06)
    return coll
CARS = [car(s) for s in range(5)]
cr = random.Random(5)
for (y, dirx, v, x0) in ((553.0, 1, 14.0, 0.0), (561.0, -1, 13.0, 0.0), (360.0, 1, 12.0, 0.0), (368.0, -1, 15.0, 0.0)):
    D = v * 10
    for slot in range(3):
        mover(cr.choice(CARS), (x0, y), (dirx, 0.0), D, range(-int(2200 / D) - 1, int(2200 / D) + 2), ZT, cr.uniform(0, D))

# ------------------------------------------------------------------ sky: blue-hour gradient (violet/indigo, warm afterglow low in the west)
SUN = (-0.62, 0.78)
wd = bpy.data.worlds.new("sky"); sc.world = wd; wd.use_nodes = True; g = G(wd.node_tree)
d = g.v('NORMALIZE', g.node("ShaderNodeTexCoord").outputs["Generated"]); dx, dy, dz = g.sep(d)
lxy = g.m('MAXIMUM', g.m('SQRT', g.m('SUBTRACT', 1.0, g.m('MULTIPLY', dz, dz))), 1e-4)
cosaz = g.m('DIVIDE', g.m('ADD', g.m('MULTIPLY', dx, SUN[0]), g.m('MULTIPLY', dy, SUN[1])), lxy)
w01 = g.m('MULTIPLY_ADD', cosaz, 0.5, 0.5); wsun = g.m('POWER', w01, 2.5)
t = g.m('MAXIMUM', dz, 0.0)
c_sun = g.ramp(g.m('POWER', t, 0.6), [(0.0, lin("#f6a868", 0.75)), (0.10, lin("#e3877a", 0.42)), (0.22, lin("#a8649c", 0.22)),
                                      (0.42, lin("#5d4c9a", 0.11)), (0.7, lin("#2c3078", 0.06)), (1.0, lin("#161b52", 0.045))])
c_anti = g.ramp(g.m('POWER', t, 0.6), [(0.0, lin("#8c6c9c", 0.32)), (0.12, lin("#6c5a9c", 0.2)), (0.3, lin("#40428a", 0.11)),
                                       (0.6, lin("#252b6c", 0.06)), (1.0, lin("#141a4e", 0.045))])
col = g.mix(wsun, c_anti, c_sun)
# thin altocumulus/cirrus streaks catching the last light near the horizon
inv = g.m('DIVIDE', 1.0, g.m('ADD', t, 0.07))
cp = g.xyz(g.m('MULTIPLY', g.m('MULTIPLY', dx, inv), 0.55), g.m('MULTIPLY', g.m('MULTIPLY', dy, inv), 2.2), 0.0)
cn = g.noise(cp, scale=1.6, detail=4, rough=0.62, dims='3D')
cmask = g.m('MULTIPLY', g.mapr(cn, 0.55, 0.78, 0.0, 1.0), g.m('MULTIPLY', g.mapr(t, 0.015, 0.06, 0, 1), g.mapr(t, 0.18, 0.4, 1, 0)))
ccol = g.mix(wsun, lin("#4a3f66", 0.10), lin("#f0a088", 0.55))
col = g.mix(g.m('MULTIPLY', cmask, 0.5), col, ccol)
below = g.mapr(dz, -0.08, 0.0, 0.25, 1.0)
bg = wd.node_tree.nodes["Background"]; g.set(bg.inputs[0], g.v('SCALE', col, scale=below)); bg.inputs[1].default_value = 1.0

for m in list(bpy.data.materials): fogwrap(m)
# speed: emissive surfaces (windows, LED crowns, lamp heads, fog, road glow) are seen directly, never sampled as lights
for m in bpy.data.materials:
    m.cycles.emission_sampling = 'NONE'     # the ~220 waterfront point lights + sky do all the lighting

# ------------------------------------------------------------------ camera: drone on a closed ellipse, 26 mm, one revolution per clip
cam = bpy.data.cameras.new("cam"); cam.lens = 26; cam.sensor_width = 36; cam.clip_start = 1.0; cam.clip_end = 20000
cam.dof.use_dof = True; cam.dof.focus_distance = 900.0; cam.dof.aperture_fstop = 2.8; cam.dof.aperture_blades = 7
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
tgt = bpy.data.objects.new("target", None); sc.collection.objects.link(tgt)
def cam_pos(t):
    th = TAU * t
    return (34.0 * math.sin(th), -10.0 * math.cos(th), 50.0 + 2.5 * math.sin(th + 0.7))
def tgt_pos(t):
    th = TAU * t
    return (40.0 + 14.0 * math.sin(th), 1000.0, 135.0)
for f in range(-3, NF + 6):
    tt = (f - 1) / NF
    co.location = cam_pos(tt); co.keyframe_insert("location", frame=f)
    tgt.location = tgt_pos(tt); tgt.keyframe_insert("location", frame=f)
linearize(co); linearize(tgt)
tc = co.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'

# ------------------------------------------------------------------ render settings
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
cy.denoising_prefilter = 'ACCURATE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
cy.max_bounces = 2; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 0; cy.volume_bounces = 0
cy.transparent_max_bounces = 4; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0; cy.blur_glossy = 1.0; cy.seed = A.seed
try: cy.use_light_tree = True
except Exception: pass
sc.render.use_persistent_data = True
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = 0.6

def set_time(f):
    for n in TIME_NODES: n.outputs[0].default_value = (f - 1) / NF

def post(path, f):
    """lens and sensor: gentle vignette, faint lateral chromatic aberration, soft halation around bright
    practicals, fine luminance grain (seeded per frame -> deterministic)"""
    from PIL import Image
    im = np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255.0
    h, w, _ = im.shape; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy_ = (w - 1) / 2, (h - 1) / 2; rx, ry = (xx - cx) / cx, (yy - cy_) / cy_
    r2 = (rx * rx * (w / h) ** 2 + ry * ry) / ((w / h) ** 2 + 1)
    out = im.copy()
    for ch, k in ((0, 1.0 + 0.00045), (2, 1.0 - 0.00045)):
        out[..., ch] = bilinear(im[..., ch], cy_ + (yy - cy_) / k, cx + (xx - cx) / k)
    lum = out @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    hi = np.clip(lum - 0.55, 0, None)[..., None] * out
    sig = 2.0 * w / 1920; hs = hi[::2, ::2]
    hal = np.stack([gblur(hs[..., c], sig) + 0.8 * gblur(hs[..., c], sig * 5) + 0.5 * gblur(hs[..., c], sig * 16) for c in range(3)], -1)
    hal = np.repeat(np.repeat(hal, 2, 0), 2, 1)[:h, :w]
    out = out + hal * np.array([0.95, 0.78, 0.66], np.float32)
    out *= (1.0 - 0.22 * r2 ** 1.3)[..., None]
    rs = np.random.RandomState(1000 + f)
    gr = gblur(rs.randn(h, w).astype(np.float32), 0.6) * (0.010 * (1.0 + 0.0 * lum))
    out = out + gr[..., None] * (0.6 + 0.8 * np.sqrt(np.clip(1.0 - lum, 0, 1)))[..., None] * 0.9
    Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path)

if A.dry:
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    dg = bpy.context.evaluated_depsgraph_get()
    for f in (1, 75, 150, 225, 300):
        sc.frame_set(f)
        def pj(p): v = world_to_camera_view(sc, co, Vector(p)); return "(%.2f,%.2f)" % (v.x, v.y)
        def vis_range(y, z=0.0):
            xs = [x for x in range(-1500, 1500, 5) if 0 <= world_to_camera_view(sc, co, Vector((x, y, z))).x <= 1 and world_to_camera_view(sc, co, Vector((x, y, z))).y >= 0]
            return (min(xs), max(xs)) if xs else None
        print("f%d cam %s hero top %s horizon %s quay %s laneA %s laneB %s pen(%s)" % (f, tuple(round(c, 1) for c in co.matrix_world.translation),
              pj((-95, 1095, 432)), pj((0, 9000, 0)), pj((0, QUAY_Y, 2.2)), vis_range(LANE_A["y"]), vis_range(LANE_B["y"]), pj((PEN_X, PEN_Y, 2.2))))
    print("bottom-centre ground ->", [round(world_to_camera_view(sc, co, Vector((0, y, 0))).y, 3) for y in (150, 170, 190, 212)])
    raise SystemExit

os.makedirs(A.out, exist_ok=True)
FR = [int(x) for x in A.frames.split(',')] if A.frames else range(A.start, A.end + 1)
for f in FR:
    set_time(f); sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True); dt = time.time() - t0
    if not A.no_post: post(sc.render.filepath, f)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, dt, W, H, A.samples), flush=True)
