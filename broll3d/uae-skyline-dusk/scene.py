"""uae-skyline-dusk (pass 3): a Gulf corniche at blue hour, seen from a drone hovering low over the water.
Built from nothing each run (factory settings), path-traced in Blender Cycles.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview] [--dry] [--layout]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s) and loops seamlessly (frame 301 == frame 1):
  * the camera rides a small closed ellipse (one revolution per clip, keyed on every frame, linear in between);
  * water ripples are a real wave spectrum split into 5 frequency bands whose periods divide 10 s exactly
    (cos/sin of n*theta per band, theta = 2*pi*(frame-1)/300), so the sea state repeats every clip;
  * boats and cars move in spatially periodic traffic that shifts by exactly one period per clip;
  * office-floor toggles use sin(2*pi*t); moored boats bob and a crane slews with integer cycles per clip.
Composition: the corniche runs diagonally from the near left to the far right; a heritage quarter (wind towers,
a mosque) and detailed mid-rise residences line it; the glass towers rise behind; a dark, speckled far city
(cheap emissive cards, not geometry) fills the horizon. Colour is light: warm-white windows and lamps, the
blue-hour sky and humid haze; one gold crown on the hero tower, azure/cyan on two crowns, orange-red aircraft
warning lights. Surfaces keep real colours (glass, stone, concrete, steel).
"""
import argparse, math, os, random, time
import numpy as np
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="out"); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--dry", action="store_true")
ap.add_argument("--layout", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--no-post", action="store_true"); ap.add_argument("--frames", default="")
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
    def uv(s):
        o = s.sep(s.node("ShaderNodeUVMap").outputs[0]); return o[0], o[1]
    def pos(s): return s.node("ShaderNodeNewGeometry").outputs["Position"]
    def seed(s, k=997.0): return s.m('MULTIPLY', s.node("ShaderNodeObjectInfo").outputs["Random"], k)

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
    """world-space roughness/albedo variation: stains, wear, weathering"""
    g = G(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]
    nz = g.noise(g.pos(), scale=scale, detail=3, rough=0.6)
    g.set(b.inputs["Roughness"], g.mapr(nz, 0.3, 0.7, lo, hi))
    base = tuple(b.inputs["Base Color"].default_value)
    g.set(b.inputs["Base Color"], g.mix(g.mapr(nz, 0.35, 0.75, 0, 1), base, tuple(c * dark for c in base[:3]) + (1,)))
    return m

# time-dependent value nodes: (node, f(t)) with t = (frame-1)/300, set before each render
TIMED = []
def tnode(g, fn):
    n = g.node("ShaderNodeValue"); TIMED.append((n, fn)); return n.outputs[0]
T_LIN = lambda t: t

# ------------------------------------------------------------------ atmosphere: humid aerial perspective on every material
# (a shader-side mist: distance + height falloff toward a warm haze lit by the city, bluer higher up)
DF, HF, FMAX = 2100.0, 330.0, 0.93
FOG_LOW, FOG_HIGH, FOG_S = lin("#c4a2ac"), lin("#7c88bc"), 0.33
def fogwrap(m):
    nt = m.node_tree; g = G(nt); out = nt.nodes["Material Output"]
    if not out.inputs["Surface"].links: return
    surf = out.inputs["Surface"].links[0].from_socket
    d = g.node("ShaderNodeCameraData").outputs["View Distance"]
    z = g.sep(g.pos())[2]
    f1 = g.m('SUBTRACT', 1.0, g.m('EXPONENT', g.m('DIVIDE', d, -DF)))
    hz = g.m('MULTIPLY_ADD', g.m('EXPONENT', g.m('DIVIDE', g.m('MAXIMUM', z, 0.0), -HF)), 0.7, 0.3)
    f = g.m('MINIMUM', g.m('MULTIPLY', f1, hz), FMAX)
    e = g.node("ShaderNodeEmission"); g.set(e.inputs[0], g.mix(g.mapr(z, 0.0, 300.0, 0, 1), FOG_LOW, FOG_HIGH)); e.inputs[1].default_value = FOG_S
    mx = g.node("ShaderNodeMixShader"); g.set(mx.inputs[0], f); g.L.new(surf, mx.inputs[1]); g.L.new(e.outputs[0], mx.inputs[2])
    g.L.new(mx.outputs[0], out.inputs["Surface"])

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

def beam(mb, p0, p1, t, mi=0):
    """square-section member between two points (lattice, cables, fins)"""
    p0 = np.array(p0, float); p1 = np.array(p1, float); d = p1 - p0; d /= np.linalg.norm(d)
    a = np.array((0.0, 0.0, 1.0)) if abs(d[2]) < 0.9 else np.array((1.0, 0.0, 0.0))
    e1 = np.cross(d, a); e1 /= np.linalg.norm(e1); e2 = np.cross(d, e1); h = t / 2; o = len(mb.v)
    for p in (p0, p1):
        for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            mb.v.append(tuple(p + e1 * s1 * h + e2 * s2 * h))
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        mb.face([o + i for i in f], mi)

def obox(mb, p, t, n, w, d0, d1, z0, z1, mi, mib=None):
    """box aligned to a facade: centred at p along tangent t, from d0 to d1 out along normal n; mib = bottom-face material"""
    o = len(mb.v)
    for zz in (z0, z1):
        for a_, dd in ((-w / 2, d0), (w / 2, d0), (w / 2, d1), (-w / 2, d1)):
            mb.v.append((p[0] + t[0] * a_ + n[0] * dd, p[1] + t[1] * a_ + n[1] * dd, zz))
    for k, f in enumerate([(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]):
        mb.face([o + i for i in f], mib if (k == 0 and mib is not None) else mi)

def perim_at(P, fracs):
    """points on a closed (convex, origin-centred) polyline at perimeter fractions: (point, tangent, outward normal)"""
    n = len(P); cum = [0.0]
    for i in range(n): cum.append(cum[-1] + math.dist(P[i], P[(i + 1) % n]))
    per = cum[-1]; out = []; i = 0
    for f in fracs:
        s = (f % 1.0) * per
        while i < n - 1 and cum[i + 1] < s: i += 1
        if cum[i] > s: i = 0
        while i < n - 1 and cum[i + 1] < s: i += 1
        p0, p1 = P[i], P[(i + 1) % n]; L = max(1e-6, cum[i + 1] - cum[i]); t = (s - cum[i]) / L
        px, py = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
        tx, ty = (p1[0] - p0[0]) / L, (p1[1] - p0[1]) / L; nx_, ny_ = ty, -tx
        if nx_ * px + ny_ * py < 0: nx_, ny_ = -nx_, -ny_
        out.append(((px, py), (tx, ty), (nx_, ny_)))
    return out, per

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

def lens(a, b, n=20):
    R = (a * a + b * b) / (2 * b); pts = []
    for k in range(n):
        x = a - 2 * a * k / n; pts.append((x, math.sqrt(max(R * R - x * x, 0)) - (R - b)))
    for k in range(n):
        x = -a + 2 * a * k / n; pts.append((x, -(math.sqrt(max(R * R - x * x, 0)) - (R - b))))
    return pts

def ring_pts(prof, sx, sy, rot):
    c, s_ = math.cos(rot), math.sin(rot)
    return [(x * sx * c - y * sy * s_, x * sx * s_ + y * sy * c) for x, y in prof]

def loft(mb, prof, rings, smooth=True, cap_mi=None):
    """rings: list of (z, sx, sy, rot, mi[, ox, oy]). Equal consecutive z -> ledge annulus (mi of the second ring,
    roof material when that is 0 or 4). UVs: u = perimeter metres, v = z."""
    n = len(prof); idx_prev = None; cum_prev = None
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
        idx_prev, cum_prev = o, cum
    if cap_mi is not None:
        mb.face([idx_prev + i for i in range(n)], cap_mi)
    return idx_prev

def inst(coll, loc, rot=(0, 0, 0), scale=1.0, parent_coll=None):
    e = bpy.data.objects.new("i", None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = rot; e.scale = (scale,) * 3 if np.isscalar(scale) else scale
    (parent_coll or sc.collection).objects.link(e); return e

def curves_of(o):
    ad = o.animation_data.action
    try: return list(ad.fcurves)
    except AttributeError: return [fc for l in ad.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
def linearize(o):
    for fc in curves_of(o):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'

# ------------------------------------------------------------------ shared small materials
M_ROOF = grime(mat("roof", "#4a4947", 0.85), 0.05)
M_PLANT = grime(mat("plant", "#7b7e82", 0.45, 0.6), 0.3, 0.35, 0.6, 0.8)
M_FIN = grime(mat("fin", "#5c6068", 0.35, 0.8), 0.04, 0.25, 0.45, 0.85)
M_SPIRE = mat("spire", "#a4a9b0", 0.25, 1.0)
M_SLAB = grime(mat("slab", "#dcd8cf", 0.6), 0.12, 0.5, 0.78, 0.82)
M_RAIL = mat("rail", "#9aa0a8", 0.3, 0.9)
M_CONC = grime(mat("concrete", "#8e8a83", 0.85), 0.15, 0.75, 0.95, 0.7)
M_AV = emit_mat("aviation", "#F0472C", 0.0)          # strength driven below
def _av_drive():
    g = G(M_AV.node_tree); e = [n for n in M_AV.node_tree.nodes if n.type == 'EMISSION'][0]
    t = tnode(g, T_LIN); ph = g.node("ShaderNodeObjectInfo").outputs["Random"]
    # steady obstruction lights with a slow, soft swell on some (3 cycles per clip; never a hard flash)
    s = g.m('MULTIPLY_ADD', g.m('SINE', g.m('MULTIPLY', g.m('ADD', g.m('MULTIPLY', t, 3.0), ph), TAU)), 0.22, 0.78)
    g.set(e.inputs[1], g.m('MULTIPLY', s, 38.0))
_av_drive()

def crown_mat(name, col, strength):
    """architectural crown wash: metal fins washed by light from below (a gradient, not a neon ring)"""
    m, g, b = new_mat(name)
    b.inputs["Base Color"].default_value = lin("#6a6e76"); b.inputs["Metallic"].default_value = 0.8; b.inputs["Roughness"].default_value = 0.35
    u, v = g.uv(); P = g.pos()
    nz = g.noise(P, scale=0.15, detail=2)
    k = g.m('MULTIPLY', g.mapr(nz, 0.3, 0.7, 0.55, 1.15), strength)
    g.set(b.inputs["Emission Color"], g.v('SCALE', lin(col), scale=k)); b.inputs["Emission Strength"].default_value = 1.0
    return m
def gold_crown_mat(z0, z1):
    """the hero crown: brushed gold metal, vertical gold LED fins every 3 m bright at their foot, a warm uplight
    wash fading up the crown, the dusk sky caught between the fins. #D9B13B is used for this element only."""
    m, g, b = new_mat("crown_gold"); u, v = g.uv()
    fu = g.m('FRACT', g.m('DIVIDE', u, 3.0)); fin = g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', fu, 0.5)), 0.09)
    h = g.mapr(v, z0, z1, 0.0, 1.0)
    up = g.m('MULTIPLY_ADD', g.m('EXPONENT', g.m('MULTIPLY', h, -2.6)), 0.85, 0.15)
    nz = g.noise(g.pos(), scale=0.2, detail=2)
    wash = g.m('MULTIPLY', up, g.mapr(nz, 0.3, 0.7, 0.8, 1.1))
    k = g.m('ADD', g.m('MULTIPLY', wash, 0.16), g.m('MULTIPLY', fin, g.m('MULTIPLY', up, 1.3)))
    top = g.m('MULTIPLY', g.m('GREATER_THAN', h, 0.965), 0.9)                       # a thin lit cornice band
    g.set(b.inputs["Emission Color"], g.v('SCALE', lin("#D9B13B"), scale=g.m('ADD', k, top))); b.inputs["Emission Strength"].default_value = 1.0
    g.set(b.inputs["Base Color"], g.mix(fin, lin("#b8922e"), lin("#e8c870"))); b.inputs["Metallic"].default_value = 1.0
    g.set(b.inputs["Roughness"], g.mix(fin, (0.32,) * 3 + (1,), (0.18,) * 3 + (1,)))
    return m
CROWN = {"gold": gold_crown_mat(399.9, 430.0), "azure": crown_mat("crown_azure", "#3B82F6", 0.25),
         "cyan": crown_mat("crown_cyan", "#22D3EE", 0.4), "white": crown_mat("crown_white", "#fff1de", 0.6),
         "magenta": crown_mat("crown_magenta", "#D946EF", 0.22), "amber": crown_mat("crown_amber", "#F59E0B", 0.16)}

# LED accent light (contract palette as LIGHT): thin crown bands and vertical edge strips. Edge strips are uplights:
# bright at the foot of the run and fading with height (object-space z), steady, never flashing.
def led_mat(name, col, strength, fade=0.0):
    m, g, b = new_mat(name); nt = m.node_tree; nt.nodes.remove(b)
    e = g.node("ShaderNodeEmission"); e.inputs[0].default_value = lin(col)
    if fade:
        z = g.sep(g.node("ShaderNodeTexCoord").outputs["Object"])[2]
        g.set(e.inputs[1], g.m('MULTIPLY', g.m('MULTIPLY_ADD', g.m('EXPONENT', g.m('DIVIDE', z, -fade)), 0.85, 0.15), strength))
    else: e.inputs[1].default_value = strength
    g.L.new(e.outputs[0], nt.nodes["Material Output"].inputs["Surface"]); return m
LED = {c: led_mat("led_" + c, h, s) for c, h, s in (("azure", "#3B82F6", 3.2), ("cyan", "#22D3EE", 2.4), ("magenta", "#D946EF", 2.6),
                                                      ("amber", "#F59E0B", 2.6), ("gold", "#D9B13B", 2.6), ("white", "#fff1de", 3.0))}
EDGE = {c: led_mat("edge_" + c, h, s, fade=70.0) for c, h, s in (("azure", "#3B82F6", 1.5), ("cyan", "#22D3EE", 1.2),
                                                                  ("magenta", "#D946EF", 1.3), ("amber", "#F59E0B", 1.4))}

# ------------------------------------------------------------------ curtain-wall glass (towers). Each type is a real product family:
# blue-green reflective, bronze/gold tinted, dark smoked, clear/silver with the floor slabs showing, white horizontal bands,
# vertical fins, diagrid. Interior light is seen THROUGH the tint (lit colour x transmission tint), so a bronze tower glows
# gold, a blue-green one aqua-white, a smoked one dim. Offices light in wide floor zones (cool 4000-5000 K, whole floors
# dark); per-object random sets each tower's occupancy and colour temperature, so towers sharing a glass differ.
def glass_mat(name, refl, trans=(1.0, 1.0, 1.0), litfrac=0.3, fh=4.1, bw=1.5, diagrid=0.0, metal=0.8, inten=0.34, warm=0.5,
              span=0.16, spancol=None, spanmetal=0.4, spanrough=0.3, fin=0.04, fincol="#8d939c", zone=(30.0, 70.0),
              ceil=0.0, amb=0.004, darkfl=0.25, rough=0.025, ambcol=None, bayoff=0.3, skyk=1.0, core=0.35):
    m, g, b = new_mat(name)
    u, v = g.uv(); seed = g.seed(); orand = g.node("ShaderNodeObjectInfo").outputs["Random"]
    fv = g.m('DIVIDE', v, fh); fl = g.m('FLOOR', fv); fvf = g.m('FRACT', fv)
    fuf = g.m('FRACT', g.m('DIVIDE', u, bw)); bay = g.m('FLOOR', g.m('DIVIDE', u, bw))
    slab = g.m('LESS_THAN', fvf, span); mul = g.m('LESS_THAN', fuf, fin)
    rf, _ = g.wn(g.xyz(seed, fl, 1.7)); rf2, _ = g.wn(g.xyz(seed, fl, 4.1))
    zw = g.m('MULTIPLY_ADD', rf2, zone[1], zone[0])
    zone_i = g.m('FLOOR', g.m('DIVIDE', g.m('MULTIPLY_ADD', rf, 60.0, u), zw))
    rv, rc = g.wn(g.xyz(zone_i, fl, seed)); r = g.sep(rc)
    occ = g.mapr(g.wn(g.xyz(seed, g.m('FLOOR', g.m('DIVIDE', fl, 5.0)), 6.0))[0], 0.0, 1.0, 0.3, 1.5)
    occ = g.m('MULTIPLY', occ, g.mapr(orand, 0.0, 1.0, 0.35, 1.55))                       # per tower: busy or nearly dark
    fdark = g.m('GREATER_THAN', g.wn(g.xyz(seed, fl, 8.3))[0], darkfl)                    # whole floors off
    T = tnode(g, T_LIN)
    istog = g.m('LESS_THAN', r[2], 0.035)
    on = g.m('MULTIPLY_ADD', g.m('SINE', g.m('MULTIPLY', g.m('ADD', T, r[1]), TAU)), 1.6, 0.5, clamp=True)
    lit = g.m('ADD', g.m('MULTIPLY', g.m('LESS_THAN', rv, g.m('MULTIPLY', occ, litfrac)), g.m('SUBTRACT', 1.0, istog)), g.m('MULTIPLY', on, istog))
    lit = g.m('MULTIPLY', lit, fdark)
    # bay-level breakup inside a lit zone: runs of 1-3 bays dark (empty desks, blinds down), so no floor is one solid dash
    bgw = g.m('MULTIPLY_ADD', rf, 2.0, 1.0)
    bgi = g.m('FLOOR', g.m('DIVIDE', g.m('ADD', bay, g.m('FLOOR', g.m('MULTIPLY', rf2, 7.0))), bgw))
    lit = g.m('MULTIPLY', lit, g.m('GREATER_THAN', g.wn(g.xyz(bgi, fl, g.m('ADD', seed, 23.0)))[0], bayoff))
    litb = lit
    wexp = g.m('MULTIPLY', warm / 0.5, g.mapr(g.wn(g.xyz(seed, 3.3, 3.3))[0], 0.0, 1.0, 0.7, 1.4))
    col = g.ramp(g.m('POWER', r[0], wexp), [(0.0, lin("#ffc790")), (0.35, lin("#ffdfba")), (0.7, lin("#f6f1e8")), (1.0, lin("#dfe8ff"))])
    col = g.v('MULTIPLY', col, tuple(trans))
    iv = g.mapr(g.wn(g.xyz(bay, fl, g.m('ADD', seed, 11.0)))[0], 0.0, 1.0, 0.45, 1.15)      # per-bay blinds / depth
    vy = g.mapr(fvf, span, 1.0, 0.45, 1.0)
    # ceiling grid seen through the glass: rows of fixtures under the slab above
    fx = g.m('ABSOLUTE', g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', u, 1.2)), 0.5))
    grid = g.m('MULTIPLY', g.mapr(fx, 0.08, 0.3, 1.0, 0.0), g.mapr(fvf, 0.7, 0.86, 0.0, 1.0))
    vy = g.m('MULTIPLY', vy, g.m('MULTIPLY_ADD', grid, 0.9 + ceil, 0.7))
    dim = g.m('MULTIPLY', g.m('SUBTRACT', 1.0, lit), g.m('MULTIPLY', g.m('LESS_THAN', r[2], 0.45), 0.10))   # corridor / night lighting
    lit = g.m('ADD', lit, dim)
    k = g.m('MULTIPLY', g.m('MULTIPLY', lit, g.m('SUBTRACT', 1.0, g.m('MAXIMUM', slab, mul))),
            g.m('MULTIPLY', g.m('MULTIPLY', iv, vy), g.m('MULTIPLY_ADD', g.m('POWER', r[1], 2.0), 0.8 * inten, 0.45 * inten)))
    line = None
    if diagrid:
        a1 = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', g.m('ADD', u, v), diagrid)), 0.035)
        a2 = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', g.m('SUBTRACT', u, v), diagrid)), 0.035)
        line = g.m('MAXIMUM', a1, a2); k = g.m('MULTIPLY', k, g.m('SUBTRACT', 1.0, line))
    ambc = tuple(amb * t_ for t_ in (lin(ambcol)[:3] if ambcol else trans))   # deep interior spill through the tint
    glaz = g.m('MULTIPLY', g.m('SUBTRACT', 1.0, slab), g.m('SUBTRACT', 1.0, mul))
    unlit = g.m('SUBTRACT', 1.0, g.m('MINIMUM', litb, 1.0))
    # lift/stair core lobbies: a vertical run of dim warm light through most floors (breaks the horizontals)
    cw = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', g.m('MULTIPLY_ADD', g.m('FRACT', g.m('MULTIPLY', seed, 0.013)), 46.0, u), 46.0)), 0.13)
    coreon = g.m('MULTIPLY', g.m('MULTIPLY', cw, g.m('LESS_THAN', g.wn(g.xyz(fl, seed, 31.0))[0], 0.85)), g.m('MULTIPLY', unlit, glaz))
    corec = g.v('SCALE', g.v('MULTIPLY', lin("#ffe6c6"), tuple(trans)), scale=g.m('MULTIPLY', coreon, core * inten))
    # the dusk sky in the unlit glass: lavender low, deeper blue high, panel by panel (fake reflection, cheap)
    zw_ = g.sep(g.pos())[2]
    _, cpn = g.wn(g.xyz(bay, fl, g.m('ADD', seed, 5.0))); pv = g.mapr(g.sep(cpn)[0], 0.0, 1.0, 0.65, 1.3)
    skyc = g.mix(g.mapr(zw_, 20.0, 420.0, 0.0, 1.0), lin("#a08cb0", 0.055 * skyk), lin("#3e5aa0", 0.04 * skyk))
    skyc = g.v('MULTIPLY', skyc, g.mix(0.5, (1, 1, 1, 1), lin(refl, 2.2)))
    skyr = g.v('SCALE', skyc, scale=g.m('MULTIPLY', g.m('MULTIPLY', unlit, glaz), pv))
    em = g.v('ADD', g.v('ADD', g.v('SCALE', col, scale=k), g.v('SCALE', ambc, scale=g.m('SUBTRACT', 1.0, slab))), g.v('ADD', corec, skyr))
    g.set(b.inputs["Emission Color"], em)
    b.inputs["Emission Strength"].default_value = 1.0
    sc_ = spancol or refl
    base = g.mix(slab, lin(refl), lin(sc_, 1.0 if spancol else 0.3)); base = g.mix(mul, base, lin(fincol))
    met = g.mix(slab, (metal, metal, metal, 1), (spanmetal, spanmetal, spanmetal, 1)); met = g.mix(mul, met, (0.85, 0.85, 0.85, 1))
    rgh = g.mix(slab, (rough,) * 3 + (1,), (spanrough,) * 3 + (1,)); rgh = g.mix(mul, rgh, (0.3, 0.3, 0.3, 1))
    if line is not None:
        base = g.mix(line, base, lin("#b4b8c0")); rgh = g.mix(line, rgh, (0.3, 0.3, 0.3, 1))
    g.set(b.inputs["Base Color"], base); g.set(b.inputs["Metallic"], met); g.set(b.inputs["Roughness"], rgh)
    _, cp = g.wn(g.xyz(bay, fl, g.m('ADD', seed, 5.0)))                          # per-panel tilt: imperfect reflections
    tilt = g.v('SCALE', g.v('SUBTRACT', cp, (0.5, 0.5, 0.5)), scale=0.05)
    g.set(b.inputs["Normal"], g.v('NORMALIZE', g.v('ADD', g.node("ShaderNodeNewGeometry").outputs["Normal"], tilt)))
    return m

GL = {
    # blue-green reflective (the classic Gulf office tower)
    "bluegreen": glass_mat("g_bluegreen", "#5fa6ac", (0.72, 0.98, 1.0), 0.22, metal=0.9, warm=0.3, spancol="#2d5458", amb=0.035, ambcol="#3aa6ae"),
    # deeper teal with slim vertical fins
    "teal":      glass_mat("g_teal", "#4e8f9c", (0.75, 0.95, 1.0), 0.3, bw=1.25, fin=0.12, fincol="#c9d0d6", warm=0.35, spancol="#24444c", amb=0.03, ambcol="#2f8e9c"),
    # bronze / gold tinted: the floors glow gold through it
    "bronze":    glass_mat("g_bronze", "#b98a4e", (1.0, 0.76, 0.48), 0.32, metal=0.85, warm=0.7, spancol="#6a4a2a", spanmetal=0.8, inten=0.42, amb=0.04, ambcol="#c08038"),
    "champagne": glass_mat("g_champ", "#cdb38a", (1.0, 0.88, 0.68), 0.28, fh=3.8, bw=1.8, fin=0.09, fincol="#d8c8a6", warm=0.6, spancol="#8a7656", amb=0.035, ambcol="#c8a46c"),
    # dark smoked grey: mostly a dark mirror, dim floors
    "smoke":     glass_mat("g_smoke", "#3c4048", (0.62, 0.64, 0.7), 0.22, metal=0.92, warm=0.45, spancol="#1e2024", inten=0.3, darkfl=0.4, amb=0.012, ambcol="#5a5e66"),
    # clear / silver: low-iron glass, the slabs and lit ceilings read through it
    "silver":    glass_mat("g_silver", "#c6ccd2", (1.0, 1.0, 1.0), 0.42, metal=0.55, warm=0.3, span=0.13, spancol="#9ea2a6", spanmetal=0.2,
                           spanrough=0.5, ceil=0.6, amb=0.035, ambcol="#b4bcc6", rough=0.04),
    # white aluminium horizontal bands (spandrels) with ribbon glass between
    "bands":     glass_mat("g_bands", "#4c6a88", (0.85, 0.92, 1.0), 0.34, fh=3.9, span=0.42, spancol="#d6d6d0", spanmetal=0.0, spanrough=0.45,
                           warm=0.45, fin=0.03, amb=0.03, ambcol="#3c6c9c"),
    # deep blue glass behind wide white vertical fins
    "fins":      glass_mat("g_fins", "#40628c", (0.85, 0.92, 1.0), 0.3, bw=1.6, fin=0.22, fincol="#dcdcd6", warm=0.35, spancol="#22344a", amb=0.03, ambcol="#3a5c96"),
    "diag":      glass_mat("g_diag", "#8ea8c4", (0.9, 0.96, 1.0), 0.34, diagrid=16.0, warm=0.35, amb=0.03, ambcol="#7c9cc8"),
}

# ------------------------------------------------------------------ mid-rise facades: ribbon glazing between floor slabs; lighting by apartment
# unit (random widths and offsets per floor: no window grid), curtains, lamp pools, occupancy zones; optional
# mashrabiya screen panels (eight-point-star lattice with light behind) and warm floodlight on the stone
def bldg_mat(name, wall, fh=3.4, gz=0.60, litfrac=0.5, mull=1.35, screen=0.0, glass="#202a36", inten=0.48, warm=1.0, glow=0.0, wallrough=0.72):
    m, g, b = new_mat(name)
    u, v = g.uv(); seed = g.seed(); P = g.pos()
    fv = g.m('DIVIDE', v, fh); fl = g.m('FLOOR', fv); fvf = g.m('FRACT', fv)
    s0 = 0.14
    gl = g.m('MULTIPLY', g.m('GREATER_THAN', fvf, s0), g.m('LESS_THAN', fvf, s0 + gz))
    mul = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', u, mull)), 0.045)
    rf, _ = g.wn(g.xyz(seed, fl, 1.3)); rf2, _ = g.wn(g.xyz(seed, fl, 2.7))
    uw = g.m('MULTIPLY_ADD', rf2, 7.0, 4.5)
    unit = g.m('FLOOR', g.m('DIVIDE', g.m('MULTIPLY_ADD', rf, 50.0, u), uw))
    rv, rc = g.wn(g.xyz(unit, fl, seed)); r = g.sep(rc)
    occ = g.mapr(g.wn(g.xyz(seed, g.m('FLOOR', g.m('DIVIDE', fl, 4.0)), 0.5))[0], 0.0, 1.0, 0.5, 1.4)
    lit = g.m('LESS_THAN', rv, g.m('MULTIPLY', occ, litfrac))
    col = g.ramp(g.m('POWER', r[0], warm), [(0.0, lin("#ffb46c")), (0.45, lin("#ffd29c")), (0.8, lin("#ffeedc")), (1.0, lin("#e6edff"))])
    iv = g.mapr(g.wn(g.xyz(g.m('FLOOR', g.m('DIVIDE', u, 2.6)), fl, g.m('ADD', seed, 17.0)))[0], 0.0, 1.0, 0.6, 1.15)
    curt = g.m('GREATER_THAN', r[2], 0.62)                                        # curtains drawn: soft, even glow
    iv = g.m('ADD', g.m('MULTIPLY', iv, g.m('SUBTRACT', 1.0, curt)), g.m('MULTIPLY', curt, 0.75))
    vy = g.mapr(fvf, s0, s0 + gz, 0.45, 1.0)
    win = g.m('MULTIPLY', gl, g.m('SUBTRACT', 1.0, mul))
    k = g.m('MULTIPLY', g.m('MULTIPLY', lit, win), g.m('MULTIPLY', g.m('MULTIPLY', iv, vy), g.m('MULTIPLY_ADD', g.m('POWER', r[1], 2.0), 0.9 * inten, 0.3 * inten)))
    emis = g.v('SCALE', col, scale=k)
    nz = g.noise(P, scale=0.2, detail=2)
    wallc = g.mix(g.mapr(nz, 0.3, 0.75, 0, 1), lin(wall), lin(wall, 0.7))
    base = g.mix(win, wallc, lin(glass))
    rough = g.mix(win, (wallrough,) * 3 + (1,), (0.05,) * 3 + (1,))
    metal = g.m('MULTIPLY', win, 0.45)
    if screen:
        pnl = g.m('FLOOR', g.m('DIVIDE', u, 3.2)); sv, _ = g.wn(g.xyz(pnl, seed, 9.0))
        scr = g.m('MULTIPLY', g.m('LESS_THAN', sv, screen), g.m('GREATER_THAN', v, 7.0))
        px = g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', u, 0.8)), 0.5); py = g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', v, 0.8)), 0.5)
        d1 = g.m('MAXIMUM', g.m('ABSOLUTE', px), g.m('ABSOLUTE', py))
        d2 = g.m('MULTIPLY', g.m('MAXIMUM', g.m('ABSOLUTE', g.m('ADD', px, py)), g.m('ABSOLUTE', g.m('SUBTRACT', px, py))), 0.7071)
        hole = g.m('LESS_THAN', g.m('MINIMUM', d1, d2), 0.3)
        lscr = g.m('MULTIPLY', g.m('MULTIPLY', hole, g.m('MAXIMUM', lit, 0.08)), g.m('MULTIPLY_ADD', r[1], 0.6 * inten, 0.25 * inten))
        emis = g.mix(scr, emis, g.v('SCALE', lin("#ffcf98"), scale=lscr))
        base = g.mix(scr, base, g.mix(hole, lin(wall, 0.95), lin("#141414")))
        rough = g.mix(scr, rough, (0.6, 0.6, 0.6, 1)); metal = g.m('MULTIPLY', metal, g.m('SUBTRACT', 1.0, scr))
    if glow:
        wash = g.v('SCALE', lin("#ffc890"), scale=g.m('MULTIPLY', g.mapr(v, 0.0, 30.0, glow, glow * 0.12), g.m('SUBTRACT', 1.0, win)))
        emis = g.v('ADD', emis, wash)
    g.set(b.inputs["Emission Color"], emis); b.inputs["Emission Strength"].default_value = 1.0
    g.set(b.inputs["Base Color"], base); g.set(b.inputs["Roughness"], rough); g.set(b.inputs["Metallic"], metal)
    return m

# punched-window residential facade: a real window grid (bay width, window width, sill and head heights), stone/render
# piers between, optional pilasters every N bays (vertical rhythm) and a string course at the slab; apartments of 2-4
# bays light warm amber (curtains, lamp pools); per-object random shifts the cladding tone so neighbours differ
def facade_mat(name, wall, fh=3.4, bay=1.9, winw=0.58, sill=0.24, head=0.86, litfrac=0.45, warm=1.3, inten=0.5,
               glass="#1a222c", pil=0, pilcol=None, band=0.0, bandcol=None, glow=0.13, wallrough=0.72, frame="#4a4a48"):
    m, g, b = new_mat(name)
    u, v = g.uv(); seed = g.seed(); P = g.pos(); orand = g.node("ShaderNodeObjectInfo").outputs["Random"]
    fv = g.m('DIVIDE', v, fh); fl = g.m('FLOOR', fv); fvf = g.m('FRACT', fv)
    fu = g.m('FRACT', g.m('DIVIDE', u, bay)); bi = g.m('FLOOR', g.m('DIVIDE', u, bay))
    inw = g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', fu, 0.5)), winw / 2)
    inh = g.m('MULTIPLY', g.m('GREATER_THAN', fvf, sill), g.m('LESS_THAN', fvf, head))
    win = g.m('MULTIPLY', inw, inh)
    frm = g.m('MULTIPLY', g.m('LESS_THAN', g.m('ABSOLUTE', g.m('SUBTRACT', fu, 0.5)), winw / 2 + 0.03),
              g.m('MULTIPLY', g.m('GREATER_THAN', fvf, sill - 0.03), g.m('LESS_THAN', fvf, head + 0.02)))
    pmask = None
    if pil:
        pmask = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', g.m('ADD', bi, 0.5), float(pil))), 1.0 / pil)
        win = g.m('MULTIPLY', win, g.m('SUBTRACT', 1.0, pmask)); frm = g.m('MULTIPLY', frm, g.m('SUBTRACT', 1.0, pmask))
    rf, _ = g.wn(g.xyz(seed, fl, 1.3)); rf2, _ = g.wn(g.xyz(seed, fl, 2.7))
    nb = g.m('FLOOR', g.m('MULTIPLY_ADD', rf2, 3.0, 2.0))                       # 2-4 bays per apartment
    unit = g.m('FLOOR', g.m('DIVIDE', g.m('ADD', bi, g.m('FLOOR', g.m('MULTIPLY', rf, 7.0))), nb))
    rv, rc = g.wn(g.xyz(unit, fl, seed)); r = g.sep(rc)
    occ = g.mapr(g.wn(g.xyz(seed, g.m('FLOOR', g.m('DIVIDE', fl, 4.0)), 0.5))[0], 0.0, 1.0, 0.5, 1.4)
    occ = g.m('MULTIPLY', occ, g.mapr(orand, 0.0, 1.0, 0.6, 1.35))
    lit = g.m('LESS_THAN', rv, g.m('MULTIPLY', occ, litfrac))
    col = g.ramp(g.m('POWER', r[0], warm), [(0.0, lin("#ffad62")), (0.45, lin("#ffcf96")), (0.8, lin("#ffeedc")), (1.0, lin("#e6edff"))])
    iv = g.mapr(g.wn(g.xyz(bi, fl, g.m('ADD', seed, 17.0)))[0], 0.0, 1.0, 0.6, 1.15)
    curt = g.m('GREATER_THAN', r[2], 0.6)
    iv = g.m('ADD', g.m('MULTIPLY', iv, g.m('SUBTRACT', 1.0, curt)), g.m('MULTIPLY', curt, 0.72))
    vy = g.mapr(fvf, sill, head, 0.5, 1.0)
    k = g.m('MULTIPLY', g.m('MULTIPLY', lit, win), g.m('MULTIPLY', g.m('MULTIPLY', iv, vy), g.m('MULTIPLY_ADD', g.m('POWER', r[1], 2.0), 0.9 * inten, 0.3 * inten)))
    dimw = g.m('MULTIPLY', g.m('MULTIPLY', win, g.m('SUBTRACT', 1.0, lit)), 0.012)   # TV glow / hall light deep inside
    emis = g.v('ADD', g.v('SCALE', col, scale=k), g.v('SCALE', lin("#9fb4e0"), scale=dimw))
    nz = g.noise(P, scale=0.2, detail=2)
    tone = g.mapr(orand, 0.0, 1.0, 0.86, 1.08)
    wl = lin(wall)
    wallc = g.mix(g.mapr(nz, 0.3, 0.75, 0, 1), wl, lin(wall, 0.78))
    wallc = g.v('SCALE', wallc, scale=tone)
    if pmask is not None:
        wallc = g.mix(pmask, wallc, lin(pilcol or wall, 0.85))
    if band:
        bm = g.m('LESS_THAN', fvf, band); wallc = g.mix(bm, wallc, lin(bandcol or wall, 0.9))
    base = g.mix(frm, wallc, lin(frame)); base = g.mix(win, base, lin(glass))
    rough = g.mix(win, (wallrough,) * 3 + (1,), (0.05,) * 3 + (1,))
    metal = g.m('MAXIMUM', g.m('MULTIPLY', win, 0.5), g.m('MULTIPLY', g.m('SUBTRACT', frm, win), 0.7))
    if glow:   # light bouncing off the cladding (street level, neighbours, the city glow): tinted by the wall itself
        wash = g.v('SCALE', g.v('MULTIPLY', wallc, lin("#ffe2c4")), scale=g.m('MULTIPLY', g.mapr(v, 0.0, 45.0, glow * 2.6, glow * 1.0), g.m('SUBTRACT', 1.0, win)))
        emis = g.v('ADD', emis, wash)
    g.set(b.inputs["Emission Color"], emis); b.inputs["Emission Strength"].default_value = 1.0
    g.set(b.inputs["Base Color"], base); g.set(b.inputs["Roughness"], rough); g.set(b.inputs["Metallic"], metal)
    return m

FAC = {
    "white":  facade_mat("m_white",  "#e6e2d8", bay=1.9, winw=0.6, litfrac=0.5, warm=1.3, pil=4, pilcol="#d2ccbe"),
    "cream":  facade_mat("m_cream",  "#e2d3b2", bay=2.2, winw=0.5, litfrac=0.5, warm=1.5, band=0.1, bandcol="#cbb996", glow=0.14),
    "sand":   facade_mat("m_sand",   "#cdb38c", bay=2.0, winw=0.46, sill=0.3, head=0.84, litfrac=0.46, warm=1.6, glow=0.14, pil=3, pilcol="#b89c76"),
    "terra":  facade_mat("m_terra",  "#bc6c48", bay=1.8, winw=0.55, litfrac=0.45, warm=1.4, band=0.12, bandcol="#d8cbb4"),
    "grey":   facade_mat("m_grey",   "#9e9c97", bay=1.7, winw=0.62, sill=0.18, head=0.9, litfrac=0.42, warm=1.0, pil=5, pilcol="#c8c6c0", frame="#2e3034"),
    "office": bldg_mat("m_office", "#3c424a", fh=3.9, gz=0.7, litfrac=0.42, mull=1.5, warm=0.55, glass="#283444"),
    "hotel":  bldg_mat("m_hotel",  "#d6c6a6", litfrac=0.55, screen=0.6, warm=1.5, glow=0.07),
    "stone":  bldg_mat("m_stone",  "#bfae94", gz=0.5, litfrac=0.45, mull=1.1, screen=0.25, warm=1.6, glow=0.06),
}
# residential towers: light stone / white panel / cream render with balconies (geometry added in tower())
RES = {
    "res_white": facade_mat("r_white", "#e8e6e0", fh=3.3, bay=1.7, winw=0.66, sill=0.12, head=0.9, litfrac=0.42, warm=1.2, pil=6, pilcol="#d8d6d0"),
    "res_stone": facade_mat("r_stone", "#d4c3a2", fh=3.4, bay=2.0, winw=0.5, litfrac=0.42, warm=1.5, band=0.1, bandcol="#bfae8c"),
    "res_cream": facade_mat("r_cream", "#e4d8bf", fh=3.3, bay=1.8, winw=0.58, sill=0.16, head=0.88, litfrac=0.45, warm=1.4, pil=4, pilcol="#cfc2a6"),
    "res_grey":  facade_mat("r_grey", "#b2b0aa", fh=3.3, bay=1.6, winw=0.68, sill=0.1, head=0.92, litfrac=0.4, warm=1.1, frame="#2a2c30"),
}
GL.update(RES)

def retail_mat():
    m, g, b = new_mat("retail")
    u, v = g.uv(); seed = g.seed(31.0)
    bay = g.m('FLOOR', g.m('DIVIDE', u, 7.5)); fb = g.m('FRACT', g.m('DIVIDE', u, 7.5))
    rv, rc = g.wn(g.xyz(bay, seed, 3.0)); r = g.sep(rc)
    gz = g.m('MULTIPLY', g.m('MULTIPLY', g.m('GREATER_THAN', fb, 0.07), g.m('LESS_THAN', fb, 0.93)), g.m('MULTIPLY', g.m('GREATER_THAN', v, 0.25), g.m('LESS_THAN', v, 3.9)))
    mul = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', u, 2.45)), 0.03)
    lit = g.m('LESS_THAN', rv, 0.8)
    col = g.ramp(r[0], [(0.0, lin("#ffc488")), (0.6, lin("#ffe6c8")), (1.0, lin("#f2f4ff"))])
    k = g.m('MULTIPLY', g.m('MULTIPLY', gz, g.m('SUBTRACT', 1.0, mul)), g.m('MULTIPLY', lit, g.m('MULTIPLY', g.mapr(v, 0.3, 3.9, 0.7, 1.15), g.m('MULTIPLY_ADD', r[1], 1.6, 0.7))))
    g.set(b.inputs["Emission Color"], g.v('SCALE', col, scale=k)); b.inputs["Emission Strength"].default_value = 1.0
    g.set(b.inputs["Base Color"], g.mix(gz, lin("#b8ad9a"), lin("#151a20"))); g.set(b.inputs["Roughness"], g.mix(gz, (0.7,) * 3 + (1,), (0.06,) * 3 + (1,)))
    return m
M_RETAIL = retail_mat()

def soffit_mat():
    """balcony and canopy undersides: concrete with recessed downlights in some bays (world-space, no UVs)"""
    m, g, b = new_mat("soffit")
    P = g.pos(); p = g.sep(P)
    cx = g.m('FLOOR', g.m('DIVIDE', p[0], 3.0)); cy = g.m('FLOOR', g.m('DIVIDE', p[1], 3.0)); cz = g.m('FLOOR', g.m('DIVIDE', p[2], 3.0))
    rv, rc = g.wn(g.xyz(cx, cy, cz))
    fx = g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', p[0], 3.0)), 0.5); fy = g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', p[1], 3.0)), 0.5)
    spot = g.mapr(g.m('SQRT', g.m('ADD', g.m('MULTIPLY', fx, fx), g.m('MULTIPLY', fy, fy))), 0.06, 0.3, 1.0, 0.0)
    k = g.m('MULTIPLY', g.m('LESS_THAN', rv, 0.65), g.m('MULTIPLY_ADD', spot, 2.6, 0.12))
    g.set(b.inputs["Emission Color"], g.v('SCALE', lin("#ffd6a8"), scale=k)); b.inputs["Emission Strength"].default_value = 1.0
    b.inputs["Base Color"].default_value = lin("#c9c4ba"); b.inputs["Roughness"].default_value = 0.8
    return m
M_SOFF = soffit_mat()

def plaster_mat(name, col, glow=0.12, win=0.0, top=16.0):
    """sand plaster / limestone, floodlit warm from ground fixtures (world height), optional arched windows"""
    m, g, b = new_mat(name)
    P = g.pos(); p = g.sep(P); u, v = g.uv(); seed = g.seed(71.0)
    nz = g.noise(P, scale=0.35, detail=3)
    base = g.mix(g.mapr(nz, 0.3, 0.7, 0, 1), lin(col), lin(col, 0.72))
    emis = g.v('SCALE', lin("#ffc488"), scale=g.mapr(p[2], 2.2, 2.2 + top, glow, glow * 0.18))
    if win:
        bay = g.m('FLOOR', g.m('DIVIDE', u, 3.4)); fu = g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', u, 3.4)), 0.5)
        flr = g.m('FLOOR', g.m('DIVIDE', v, 4.0)); fv = g.m('FRACT', g.m('DIVIDE', v, 4.0))
        # arched opening: a rectangle with a round head
        rect = g.m('MULTIPLY', g.m('LESS_THAN', g.m('ABSOLUTE', fu), 0.17), g.m('MULTIPLY', g.m('GREATER_THAN', fv, 0.25), g.m('LESS_THAN', fv, 0.62)))
        dy = g.m('MULTIPLY', g.m('SUBTRACT', fv, 0.62), 4.0 / 3.4)
        head = g.m('LESS_THAN', g.m('ADD', g.m('MULTIPLY', fu, fu), g.m('MULTIPLY', dy, dy)), 0.17 * 0.17)
        opn = g.m('MULTIPLY', g.m('MAXIMUM', rect, head), g.m('GREATER_THAN', v, 0.5))
        rv, rc = g.wn(g.xyz(bay, flr, seed)); rcs = g.sep(rc)
        has = g.m('LESS_THAN', g.sep(g.wn(g.xyz(bay, seed, 5.0))[1])[0], 0.75)
        lit = g.m('MULTIPLY', g.m('MULTIPLY', opn, has), g.m('LESS_THAN', rv, win))
        wc = g.ramp(rcs[0], [(0.0, lin("#ffae60")), (0.7, lin("#ffd29c")), (1.0, lin("#fff0dc"))])
        emis = g.v('ADD', g.v('SCALE', emis, scale=g.m('SUBTRACT', 1.0, g.m('MULTIPLY', opn, has))), g.v('SCALE', wc, scale=g.m('MULTIPLY', lit, g.m('MULTIPLY_ADD', rcs[1], 1.4, 0.5))))
        base = g.mix(g.m('MULTIPLY', opn, has), base, lin("#18130e"))
    g.set(b.inputs["Emission Color"], emis); b.inputs["Emission Strength"].default_value = 1.0
    g.set(b.inputs["Base Color"], base); g.set(b.inputs["Roughness"], g.mapr(nz, 0.3, 0.7, 0.7, 0.92))
    return m
M_SOUK = [plaster_mat("souk_a", "#cfb48c", 0.10, win=0.6), plaster_mat("souk_b", "#d9c7a6", 0.10, win=0.55)]
M_MERLON = plaster_mat("merlon", "#d2b994", 0.06)
M_MOSQ = plaster_mat("mosque", "#e0d6c2", 0.22, top=30.0)
M_DOME = plaster_mat("dome", "#e6ddcc", 0.28, top=30.0)
M_LANT = emit_mat("lantern", "#ffcf96", 1.4)

def barjeel_mat():
    m, g, b = new_mat("barjeel"); u, v = g.uv(); P = g.pos()
    nz = g.noise(P, scale=0.5, detail=2)
    fu = g.m('FRACT', g.m('DIVIDE', u, 1.133))
    slot = g.m('MULTIPLY', g.m('MULTIPLY', g.m('GREATER_THAN', fu, 0.3), g.m('LESS_THAN', fu, 0.7)), g.m('MULTIPLY', g.m('GREATER_THAN', v, 3.6), g.m('LESS_THAN', v, 7.0)))
    g.set(b.inputs["Base Color"], g.mix(slot, g.mix(g.mapr(nz, 0.3, 0.7, 0, 1), lin("#d4bb95"), lin("#b59e7a")), lin("#140f0a")))
    em = g.v('ADD', g.v('SCALE', lin("#ffb870"), scale=g.m('MULTIPLY', slot, 0.9)), g.v('SCALE', lin("#ffc890"), scale=g.mapr(v, 0.0, 8.0, 0.14, 0.05)))
    g.set(b.inputs["Emission Color"], em); b.inputs["Emission Strength"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.85
    return m
M_BARJ = barjeel_mat()

# ------------------------------------------------------------------ layout helpers
ZT = 2.2                     # land level; the corniche quay is the line y = 0, water at y < 0
OCC = []
def free(x, y, r):
    return all(math.hypot(x - a, y - b) > r + c + 4 for a, b, c in OCC)
AVL = MB()                   # all aircraft-warning lights in one object
def av_light(x, y, z, s=1.3):
    AVL.box(x - s / 2, x + s / 2, y - s / 2, y + s / 2, z, z + s, 0)

# ------------------------------------------------------------------ supertall towers
M_BRAIL = mat("balcrail", "#2a343c", 0.08, 0.4)          # glass balustrade (dark, reflective)
def tower(name, x, y, H, shape, fac, crown="flat", led=None, twist=0.0, taper=1.0, setbacks=(), rot=0.0, z0=ZT, seed=0, lean=0.0,
          balc=None, bands=None, edges=None):
    """material slots: 0 facade, 1 roof, 2 crown wash, 3 fin, 4 podium retail, 5 spire, 6 balcony slab, 7 balustrade,
    8 LED crown band, 9 LED edge uplight. balc = (column spacing, balcony width, depth, stagger)."""
    r = random.Random(seed); mb = MB()
    prof, smooth = shape
    sb = sorted(setbacks)
    def scale_at(zz):
        s = 1.0 + (taper - 1.0) * zz / H
        for zs, f in sb:
            if zz >= zs: s *= f
        return s
    rh = 7.0
    rings = [(0.0, 1.0, 1.0, rot, 4), (rh, 1.0, 1.0, rot + twist * rh / H, 4)]
    zc = H if crown in ("flat", "spire") else (H * 0.86 if crown == "stepped" else H * 0.93)
    steps = max(2, int((zc - rh) / 12.0))
    zs_list = [rh + (zc - rh) * k / steps for k in range(1, steps + 1)]
    for zs, f in sb: zs_list.append(zs - 1e-3)
    zs_list = sorted(set(round(zz, 4) for zz in zs_list))
    for zz in zs_list:
        for zs, f in sb:
            if abs(zz - (zs - 1e-3)) < 1e-3:
                s0 = scale_at(zs - 0.01); rings.append((zs, s0, s0, rot + twist * zs / H, 0))
                rings.append((zs, s0 * f, s0 * f, rot + twist * zs / H, 1)); break
        else:
            s = scale_at(zz); rings.append((zz, s, s, rot + twist * zz / H, 0))
    shaft = [rr for rr in rings if rr[4] == 0]
    sT = scale_at(zc); rT = rot + twist * zc / H
    cm = 2 if led else 3
    top = zc
    if crown == "fins":
        top = H; rings.append((H, sT, sT, rT, cm))
    elif crown == "slope":
        hc = H - zc
        for k in range(1, 4):
            t = k / 3; rings.append((zc + hc * t, sT * (1 - 0.72 * t), sT * (1 - 0.72 * t), rT, cm))
        top = H
    elif crown == "blade":
        hc = H - zc
        for k in range(1, 4):
            t = k / 3; rings.append((zc + hc * t * 1.6, sT * (1 - 0.85 * t), sT, rT, 0))
        top = zc + hc * 1.6
    elif crown == "stepped":                         # three setbacks at the top, each ledge lit by the crown wash
        hc = (H - zc) * 1.25; z_ = zc; s_ = sT
        for f_ in (0.84, 0.7, 0.55):
            rings.append((z_, s_ * f_, s_ * f_, rT, 1)); s_ *= f_; z_ += hc / 3; rings.append((z_, s_, s_, rT, 0 if f_ > 0.6 else cm))
        top = z_
    elif crown == "flat":
        rings.append((zc + 2.5, sT, sT, rT, 3)); top = zc + 2.5
    elif crown == "spire":
        rings.append((zc + 3.0, sT, sT, rT, cm)); top = zc + 3.0
    def lean_at(zz): return lean * (zz / H) ** 2 if lean else 0.0
    if lean: rings = [rr[:5] + (lean_at(rr[0]), 0.0) for rr in rings]
    loft(mb, prof, rings, smooth, cap_mi=1)
    ox = lean if lean else 0.0
    # balconies in vertical stacks (columns at fixed perimeter fractions, so they line up floor to floor)
    if balc:
        sp, bwid, dep, stag = balc; fhb = 3.3
        _, per = perim_at(ring_pts(prof, 1, 1, rot), [0.0]); ncol = max(4, int(per / sp))
        fr = [(k + 0.5) / ncol for k in range(ncol)]
        for fi, zf in enumerate(np.arange(rh + 2 * fhb, zc - 2.0, fhb)):
            s = scale_at(zf); P = [(px + lean_at(zf), py) for px, py in ring_pts(prof, s, s, rot + twist * zf / H)]
            pts, _ = perim_at(P, fr)
            for k, (p, t, n) in enumerate(pts):
                if stag and (k + fi) % 2: continue
                obox(mb, p, t, n, bwid, -0.1, dep, zf - 0.22, zf, 6)
                obox(mb, p, t, n, bwid, dep - 0.06, dep, zf, zf + 1.05, 7)
    # LED crown bands: two thin rings just below the roof line
    if bands:
        for zb in (zc - 1.6, zc - 5.2):
            s = scale_at(zb) * 1.006; rb = rot + twist * zb / H
            loft(mb, prof, [(zb, s, s, rb, 8, lean_at(zb), 0.0), (zb + 0.55, s, s, rb, 8, lean_at(zb), 0.0)], smooth)
    # LED edge uplights: strips on the four outermost corners, following taper and twist
    if edges:
        cidx = sorted(set(max(range(len(prof)), key=lambda i: sx_ * prof[i][0] + sy_ * prof[i][1]) for sx_, sy_ in ((1, 1), (-1, 1), (-1, -1), (1, -1))))
        for ci in cidx:
            prev = None
            for rr in shaft:
                zz, s = rr[0], rr[1]; c_, s__ = math.cos(rr[3]), math.sin(rr[3]); px, py = prof[ci]
                q = np.array((px * s * c_ - py * s * s__, px * s * s__ + py * s * c_)); q = q * (1.0 + 0.35 / max(1.0, np.linalg.norm(q)))
                cur = (q[0] + lean_at(zz), q[1], zz)
                if prev is not None: beam(mb, prev, cur, 0.45, 9)
                prev = cur
    if crown == "spire":
        sh = r.uniform(45, 90); cp = ellipse(2.4, 2.4, 16)
        loft(mb, cp, [(top, 1.0, 1.0, 0, 5, ox, 0), (top + sh * 0.5, 0.6, 0.6, 0, 5, ox, 0), (top + sh, 0.12, 0.12, 0, 5, ox, 0)], True, cap_mi=5)
        top += sh
    elif crown in ("flat", "fins", "stepped") and H > 140:      # rooftop plant and a mast
        for k in range(r.randint(2, 4)):
            px, py = r.uniform(-6, 6) * (0.5 if crown == "stepped" else 1), r.uniform(-6, 6) * (0.5 if crown == "stepped" else 1)
            mb.box(px - 2, px + 2, py - 1.5, py + 1.5, top, top + r.uniform(2, 4), 3)
        mb.box(-0.4, 0.4, -0.4, 0.4, top, top + 14, 3); top += 14
    if H > 120: av_light(x + ox, y, z0 + top)
    mats = [fac, M_ROOF, CROWN[led] if led else M_FIN, M_FIN, M_RETAIL, M_SPIRE, M_SLAB, M_BRAIL,
            LED[bands] if bands else M_FIN, EDGE[edges] if edges else M_FIN]
    return mb.obj(name, mats, loc=(x, y, z0))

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

rng = random.Random(7); n_t = 0
# random towers draw from a weighted pool of facade types; a type, crown or shape already used by one of the nearest
# towers is avoided, so no two neighbours match. (The layout draws from r_ are kept exactly as before, so every tower
# stands where it stood; the look is chosen from a separate per-tower stream.)
STYLE_POOL = (["bluegreen"] * 3 + ["bronze"] * 2 + ["smoke"] * 2 + ["silver"] * 2 + ["teal", "champagne", "bands", "bands", "fins", "fins", "diag"]
              + ["res_white", "res_white", "res_stone", "res_stone", "res_cream", "res_grey"])
CROWNS = ["flat", "fins", "slope", "spire", "blade", "stepped"]
TOWERS = []
def neighbours(x, y, k=3, R=330.0):
    near = sorted((math.hypot(x - a, y - b), s, c) for a, b, s, c in TOWERS)
    return [(s, c) for d_, s, c in near[:k] if d_ < R]
def place_tower(x, y, H, size, style=None, led=None, crown=None, kind=None, hero=False, r_=rng, bands=None, edges=None, balc=None):
    global n_t
    kind = kind or r_.choice(SHAPES)
    w = size; d = size * r_.uniform(0.7, 1.0) if kind in ("box", "rbox", "ellipse", "blade", "sail") else size
    if y < 300 or not free(x, y, max(w, d) * 0.6): return None
    OCC.append((x, y, max(w, d) * 0.6))
    q = random.Random(9000 + 37 * n_t + int(x) * 3 + int(y)); nb = neighbours(x, y)
    if style is None: _old = r_.choice(GL_PICK_OLD)
    if style not in GL:
        avoid = {s for s, c in nb}
        style = q.choice([s for s in STYLE_POOL if s not in avoid] or STYLE_POOL)
    fac = GL[style]
    explicit_crown = crown is not None
    if crown is None:
        crown = r_.choice(["flat", "fins", "slope", "spire", "blade"]) if H > 200 else r_.choice(["flat", "flat", "fins", "slope"])
        if kind in ("blade", "sail") and r_.random() < 0.6: crown = "blade"
        avoid = {c for s, c in nb[:2]}
        if crown in avoid or q.random() < 0.25:
            opts = [c for c in (CROWNS if H > 170 else ["flat", "fins", "stepped", "slope"]) if c not in avoid and not (c == "blade" and kind not in ("blade", "sail", "box", "rbox"))]
            crown = q.choice(opts or CROWNS)
    twist = 0.0
    if kind in ("ellipse", "tri", "rbox", "blade", "oct") and r_.random() < 0.3 and not hero:
        twist = math.radians(r_.uniform(18, 45)) * r_.choice([-1, 1])
    if not hero and twist == 0.0 and kind in ("ellipse", "tri", "rbox", "oct", "hex") and q.random() < 0.18 and H > 180:
        twist = math.radians(q.uniform(35, 80)) * q.choice([-1, 1])
    taper = r_.choice([1.0, 1.0, r_.uniform(0.6, 0.85), r_.uniform(0.85, 0.97)])
    sb = []
    if H > 150 and r_.random() < 0.55:
        for k in range(r_.randint(1, 3)): sb.append((H * r_.uniform(0.4, 0.85), r_.uniform(0.8, 0.92)))
    lean = (size * r_.uniform(0.35, 0.6) * r_.choice([-1, 1])) if kind == "sail" else 0.0
    rot = math.radians(r_.uniform(-50, 50)) if kind in ("blade", "sail") else math.radians(r_.choice([0, 0, 0, r_.uniform(-40, 40)]))
    far = math.hypot(x - C0[0], y - C0[1]) > 2600
    if balc is None and not far and not lean:
        if style in RES: balc = (q.uniform(6.5, 9.5), q.uniform(3.2, 5.0), q.uniform(1.4, 2.0), q.random() < 0.35)
        elif style in ("bluegreen", "silver", "teal", "bands") and q.random() < 0.3: balc = (q.uniform(7.0, 10.0), q.uniform(3.5, 5.5), 1.6, q.random() < 0.3)
    if balc is False: balc = None
    if not hero and bands is None and edges is None and not far:
        u_ = q.random()
        if u_ < 0.07: bands = q.choice(["azure", "cyan", "magenta", "amber", "white"])
    TOWERS.append((x, y, style, crown))
    n_t += 1
    return tower("t%d" % n_t, x, y, H, make_shape(kind, w, d), fac, crown, led if not lean else None, twist, taper, sb, rot, seed=n_t, lean=lean,
                 balc=balc, bands=bands, edges=edges)
GL_PICK_OLD = ["blue", "blue", "violet", "teal", "silver", "bronze", "dark", "diag", "resi", "resi"]   # keeps the layout stream

# ------------------------------------------------------------------ mid-rise buildings (the mid-ground): podium with shopfronts and a lit canopy,
# floor slabs with balconies and rails, vertical fins, rooftop plant, pergola crowns
LAST_RES = [None]
def midrise(x, y, w, d, H, fac, kind="resi", seed=0, coll=None, shape="rrect", crown=None, fh=3.4, z0=ZT, setback=None):
    r = random.Random(seed); mb = MB()
    if kind == "resi":          # cladding chosen per building, never the same as the last one built
        opts = [k_ for k_ in ("white", "cream", "sand", "terra", "grey") if k_ != LAST_RES[0]]; LAST_RES[0] = r.choice(opts); fac = FAC[LAST_RES[0]]
    elif kind == "office":
        fac = r.choice([FAC["office"], GL["bronze"], GL["bluegreen"], GL["smoke"], GL["bands"]])
    if shape == "ellipse": prof = ellipse(w / 2, d / 2, 40)
    elif shape == "oct": prof = rpoly(8, w * 0.55, 3.0, 2, 22.5)
    else: prof = rrect(w, d, r.uniform(0.4, min(w, d) * 0.2), 3)
    ph = 2 * fh
    pw = 1.0 + 7.0 / min(w, d)
    loft(mb, prof, [(0.0, pw, pw, 0, 4), (ph - 1.4, pw, pw, 0, 4), (ph - 1.4, pw * 1.06, pw * 1.06, 0, 5), (ph - 0.9, pw * 1.06, pw * 1.06, 0, 2),
                    (ph - 0.9, pw, pw, 0, 2), (ph, pw, pw, 0, 2), (ph, 1.0, 1.0, 0, 1)])
    zt = H; rings = [(ph, 1.0, 1.0, 0, 0)]
    sbk = None
    if setback and H > 50:
        zs = fh * round(H * setback / fh); sbk = 0.82
        rings += [(zs, 1.0, 1.0, 0, 0), (zs, sbk, sbk, 0, 1), (H, sbk, sbk, 0, 0)]
    else:
        rings.append((H, 1.0, 1.0, 0, 0))
    sT = sbk or 1.0
    rings += [(H + 1.2, sT, sT, 0, 2)]
    loft(mb, prof, rings, True, cap_mi=1)
    if kind == "resi":
        # balconies in vertical stacks (not wrap-around bands), glass balustrades, soffit downlights; optional
        # full-height pilasters between the stacks for a vertical rhythm
        sp = r.uniform(6.0, 9.0); bwid = sp * r.uniform(0.5, 0.72); dep = r.uniform(1.3, 1.9); stag = r.random() < 0.4
        _, per = perim_at(ring_pts(prof, 1, 1, 0), [0.0]); ncol = max(4, int(per / sp)); fr = [(k + 0.5) / ncol for k in range(ncol)]
        for fi, zf in enumerate(np.arange(ph + fh, H - 1.0, fh)):
            sf = sbk if (sbk and zf >= zs) else 1.0
            pts, _ = perim_at(ring_pts(prof, sf, sf, 0), fr)
            for k, (p, t, n) in enumerate(pts):
                if stag and (k + fi) % 2: continue
                obox(mb, p, t, n, bwid, -0.1, dep, zf - 0.24, zf, 2, 5)
                obox(mb, p, t, n, bwid, dep - 0.06, dep, zf, zf + 1.05, 8)
                obox(mb, p, t, n, bwid, dep - 0.08, dep + 0.02, zf + 1.05, zf + 1.12, 3)
        if r.random() < 0.55:
            zt_ = zs if sbk else H
            pts, _ = perim_at(ring_pts(prof, 1, 1, 0), [k / ncol for k in range(ncol)])
            for p, t, n in pts:
                obox(mb, p, t, n, 0.6, -0.1, 0.55, ph, zt_ + 0.6, 2)
    elif kind == "office":
        # vertical aluminium fins on the facade (real depth against the lit floors)
        P = ring_pts(prof, 1.0, 1.0, 0); cx = [0.0]
        for i in range(len(P)): cx.append(cx[-1] + math.dist(P[i], P[(i + 1) % len(P)]))
        per = cx[-1]; nfin = int(per / 1.5)
        for kf in range(nfin):
            s = per * kf / nfin; i = max(j for j in range(len(P)) if cx[j] <= s); t = (s - cx[i]) / max(1e-6, cx[i + 1] - cx[i])
            p0 = P[i]; p1 = P[(i + 1) % len(P)]; px, py = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
            ex, ey = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(ex, ey) or 1; nx_, ny_ = ey / L, -ex / L
            if nx_ * px + ny_ * py < 0: nx_, ny_ = -nx_, -ny_
            beam(mb, (px + nx_ * 0.35, py + ny_ * 0.35, ph), (px + nx_ * 0.35, py + ny_ * 0.35, H), 0.12, 3)
    # rooftop: plant, water tanks, a lift overrun
    for k in range(r.randint(3, 6)):
        px, py = r.uniform(-w * 0.3, w * 0.3) * sT, r.uniform(-d * 0.3, d * 0.3) * sT
        sx_, sy_ = r.uniform(1.5, 4.5), r.uniform(1.5, 3.5); mb.box(px - sx_, px + sx_, py - sy_, py + sy_, H, H + r.uniform(1.4, 3.2), 6)
    mb.box(-3, 3, -2.5, 2.5, H, H + 4.5, 1)
    if crown == "pergola":                               # open frame crown, uplit
        hw, hd = w / 2 * sT, d / 2 * sT
        for cx_, cy_ in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd)): mb.box(cx_ - 0.4, cx_ + 0.4, cy_ - 0.4, cy_ + 0.4, H, H + 7, 7)
        for xx in np.linspace(-hw, hw, int(w / 2.2) + 1): mb.box(xx - 0.15, xx + 0.15, -hd, hd, H + 6.2, H + 7, 7)
        mb.box(-hw - 0.3, hw + 0.3, -hd - 0.3, -hd + 0.3, H + 6.2, H + 7, 7); mb.box(-hw - 0.3, hw + 0.3, hd - 0.3, hd + 0.3, H + 6.2, H + 7, 7)
    if H > 75 and coll is None: av_light(x, y, z0 + H + 4.6, 1.0)
    mats = [fac, M_ROOF, M_SLAB, M_RAIL, M_RETAIL, M_SOFF, M_PLANT, M_CROWNW, M_BRAIL]
    return mb.obj("mid%d" % seed, mats, coll, loc=(0, 0, 0) if coll else (x, y, z0))
M_CROWNW = plaster_mat("crownwash", "#e4dccb", 0.35, top=8.0)

# ------------------------------------------------------------------ heritage quarter: courtyard houses with wind towers (barjeel), crenellated
# parapets, arched windows, warm floodlight from the ground
def barjeel_coll():
    mb = MB(); prof = rrect(3.4, 3.4, 0.08, 1)
    loft(mb, prof, [(0.0, 1, 1, 0, 0), (7.4, 1, 1, 0, 0), (7.4, 1.14, 1.14, 0, 0), (7.9, 1.14, 1.14, 0, 0)], False, cap_mi=0)
    for sx_ in (-1, 1):
        for sy_ in (-1, 1): mb.box(sx_ * 1.75 - 0.18, sx_ * 1.75 + 0.18, sy_ * 1.75 - 0.18, sy_ * 1.75 + 0.18, 7.9, 8.6, 0)
    coll = bpy.data.collections.new("barjeel"); mb.obj("barjeel", [M_BARJ], coll); return coll
BARJ = barjeel_coll()
def souk_house(x, y, w, d, h, seed):
    r = random.Random(seed); mb = MB(); prof = rrect(w, d, 0.25, 1)
    loft(mb, prof, [(0.0, 1, 1, 0, 0), (h, 1, 1, 0, 0), (h + 1.1, 1, 1, 0, 0)], False, cap_mi=1)
    # merlons along the parapet
    P = prof; per = [0.0]
    for i in range(len(P)): per.append(per[-1] + math.dist(P[i], P[(i + 1) % len(P)]))
    n = int(per[-1] / 1.5)
    for k in range(n):
        s = per[-1] * k / n; i = max(j for j in range(len(P)) if per[j] <= s); t = (s - per[i]) / max(1e-6, per[i + 1] - per[i])
        p0, p1 = P[i], P[(i + 1) % len(P)]; px, py = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
        mb.box(px - 0.32, px + 0.32, py - 0.32, py + 0.32, h + 1.1, h + 1.75, 2)
    o = mb.obj("souk%d" % seed, [M_SOUK[seed % 2], M_ROOF, M_MERLON], loc=(x, y, ZT))
    for k in range(r.choice([1, 1, 2])):
        inst(BARJ, (x + r.uniform(-w * 0.3, w * 0.3), y + r.uniform(-d * 0.3, d * 0.3), ZT + h))
    OCC.append((x, y, max(w, d) * 0.55))
    return o

def mosque(x, y, rot, s=1.0):
    OCC.append((x, y, 34 * s)); mb = MB()
    loft(mb, rrect(36 * s, 30 * s, 1.0, 2), [(0, 1, 1, rot, 0), (11 * s, 1, 1, rot, 0), (12 * s, 1.02, 1.02, rot, 0)], True, cap_mi=3)
    oc = rpoly(8, 10 * s, 0.5, 1, 22.5)
    loft(mb, oc, [(12 * s, 1, 1, rot, 0), (16 * s, 1, 1, rot, 0)], True)
    rings = []
    for k in range(11):
        ph = (math.pi / 2) * k / 10; rings.append((16 * s + 10.5 * s * math.sin(ph), 1.05 * math.cos(ph) + 0.02, 1.05 * math.cos(ph) + 0.02, rot, 1))
    loft(mb, ellipse(10 * s, 10 * s, 32), rings, True, cap_mi=1)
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
    mb.obj("mosque", [M_MOSQ, M_DOME, M_LANT, M_ROOF], loc=(x, y, ZT))

# ------------------------------------------------------------------ tower cranes and a frame under construction
M_CRANE = grime(mat("crane", "#d2cdc0", 0.5, 0.3), 0.4, 0.4, 0.7, 0.75)
M_CAB = mat("cab", "#20262c", 0.15, 0.2, "#d8e4ff", 0.4)
M_WORK = emit_mat("worklight", "#eef2ff", 14.0)
def crane(name, x, y, z0, Hm, Lj, yaw, slew=0.0):
    mb = MB(); a = 0.9; t = 0.16
    C4 = [(-a, -a), (a, -a), (a, a), (-a, a)]
    for cx_, cy_ in C4: beam(mb, (cx_, cy_, 0), (cx_, cy_, Hm), t * 1.4, 0)
    nb = max(2, int(Hm / 3.2))
    for k in range(nb):
        za, zb = k * Hm / nb, (k + 1) * Hm / nb
        for i in range(4):
            p, q = C4[i], C4[(i + 1) % 4]
            if (k + i) % 2: beam(mb, (p[0], p[1], za), (q[0], q[1], zb), t)
            else: beam(mb, (p[0], p[1], zb), (q[0], q[1], za), t)
    zj = Hm + 2.2
    mb.box(-1.4, 1.4, -1.4, 1.4, Hm, zj, 0); mb.box(1.0, 3.2, -1.9, -0.2, Hm + 0.2, Hm + 2.6, 2)
    apex = (0.0, 0.0, zj + 9.0)
    for cx_, cy_ in C4: beam(mb, (cx_, cy_, zj), apex, t * 1.2, 0)
    nj = int(Lj / 3.0)
    for side in (-0.8, 0.8): beam(mb, (1.4, side, zj), (Lj, side * 0.6, zj), t * 1.2, 0)
    beam(mb, (1.4, 0.0, zj + 1.6), (Lj, 0.0, zj + 0.4), t * 1.2, 0)
    for k in range(nj):
        xa, xb = 1.4 + (Lj - 1.4) * k / nj, 1.4 + (Lj - 1.4) * (k + 1) / nj
        fa, fb = 1 - 0.4 * k / nj, 1 - 0.4 * (k + 1) / nj
        za_, zb_ = zj + 1.6 - 1.2 * k / nj, zj + 1.6 - 1.2 * (k + 1) / nj
        beam(mb, (xa, -0.8 * fa, zj), (xb, 0.0, zb_), t * 0.8); beam(mb, (xa, 0.8 * fa, zj), (xb, 0.0, zb_), t * 0.8)
        beam(mb, (xa, -0.8 * fa, zj), (xa, 0.8 * fa, zj), t * 0.8)
    Lc = 0.3 * Lj
    for side in (-0.9, 0.9): beam(mb, (-1.4, side, zj), (-Lc, side, zj), t * 1.4, 0)
    mb.box(-Lc, -Lc + 4.0, -1.3, 1.3, zj - 2.6, zj, 1)
    beam(mb, apex, (Lj * 0.62, 0.0, zj + 0.9), 0.07); beam(mb, apex, (-Lc + 1.0, 0.0, zj + 0.2), 0.07)
    tx = Lj * 0.55; mb.box(tx - 0.8, tx + 0.8, -0.7, 0.7, zj - 0.6, zj, 0)
    beam(mb, (tx, 0.0, zj - 0.6), (tx, 0.0, zj - 26.0), 0.05); mb.box(tx - 0.4, tx + 0.4, -0.3, 0.3, zj - 27.2, zj - 26.0, 1)
    for p in (apex, (Lj, 0.0, zj + 0.4), (-Lc, 0.0, zj + 0.2)):
        mb.box(p[0] - 0.6, p[0] + 0.6, p[1] - 0.6, p[1] + 0.6, p[2], p[2] + 1.2, 3)
    o = mb.obj(name, [M_CRANE, M_CONC, M_CAB, M_AV], loc=(x, y, z0), rot=(0, 0, yaw))
    if slew:
        for f in range(-3, NF + 6):
            o.rotation_euler[2] = yaw + slew * math.sin(TAU * (f - 1) / NF); o.keyframe_insert("rotation_euler", frame=f)
        linearize(o)
    return o

def frame_building(x, y, w, d, nfl, fh, clad, fac, seed):
    """concrete frame under construction: clad and lit below, bare slabs, columns and work lights above"""
    r = random.Random(seed); mb = MB()
    loft(mb, rrect(w, d, 0.5, 1), [(0.0, 1, 1, 0, 0), (clad * fh, 1, 1, 0, 0)], True, cap_mi=None)
    for k in range(clad, nfl + 1):
        z = k * fh; mb.box(-w / 2 - 0.3, w / 2 + 0.3, -d / 2 - 0.3, d / 2 + 0.3, z - 0.3, z, 1)
        if k == nfl: break
        for cx_ in np.linspace(-w / 2 + 0.5, w / 2 - 0.5, int(w / 7) + 1):
            for cy_ in np.linspace(-d / 2 + 0.5, d / 2 - 0.5, int(d / 7) + 1):
                if abs(cx_) < w / 2 - 1 and abs(cy_) < d / 2 - 1 and r.random() < 0.5: continue
                mb.box(cx_ - 0.35, cx_ + 0.35, cy_ - 0.35, cy_ + 0.35, z, z + fh - 0.3, 1)
        for j in range(r.randint(1, 3)):
            if r.random() < 0.6:
                px, py = r.uniform(-w / 2 + 2, w / 2 - 2), r.uniform(-d / 2 + 2, d / 2 - 2); mb.box(px - 0.5, px + 0.5, py - 0.2, py + 0.2, z + fh - 0.7, z + fh - 0.45, 2)
    mb.box(-4, 4, -3, 3, 0, (nfl + 2) * fh, 1)
    return mb.obj("frame%d" % seed, [fac, M_CONC, M_WORK], loc=(x, y, ZT))

# ==================================================================== THE CITY
C0 = (0.0, -230.0, 44.0)               # drone orbit centre (over the water)
YAW = math.radians(33.0)               # view azimuth from +y (north) toward +x
def polar(dist, daz):
    a = YAW + math.radians(daz); return C0[0] + dist * math.sin(a), C0[1] + dist * math.cos(a)

# heritage quarter, near left on the corniche
for k, (x, y, w, d, h) in enumerate([(12, 66, 22, 18, 8.5), (40, 60, 18, 16, 11.5), (66, 70, 24, 20, 8.0), (94, 62, 16, 18, 10.0),
                                     (20, 98, 20, 16, 9.0), (52, 100, 26, 18, 12.0), (84, 104, 22, 20, 8.5), (118, 70, 20, 22, 9.5)]):
    souk_house(x, y, w, d, h, k)
mosque(70, 170, 0.0, 0.95)

# row 1 along the corniche (y 55-150): fewer, larger, detailed mid-rises; far along the corniche, instanced variants
KINDS = [("resi", "white", "pergola", None), ("office", "office", None, None), ("resi", "sand", None, 0.75), ("screen", "hotel", "pergola", None),
         ("resi", "grey", None, 0.8), ("resi", "white", None, None), ("screen", "stone", None, 0.7), ("office", "office", "pergola", 0.85)]
mr = random.Random(19); nmid = 0
def detailed(x, y, H, kk, w=None, d=None):
    global nmid
    kind, f, cr, sbk = KINDS[kk % len(KINDS)]
    w = w or mr.uniform(30, 46); d = d or mr.uniform(20, 30)
    if not free(x, y, max(w, d) * 0.55): return
    OCC.append((x, y, max(w, d) * 0.55)); nmid += 1
    midrise(x, y, w, d, H, FAC[f], "resi" if kind == "resi" else ("office" if kind == "office" else "screen"), seed=100 + nmid,
            shape=mr.choice(["rrect", "rrect", "rrect", "ellipse"]) if kind != "office" else "rrect", crown=cr, fh=3.9 if kind == "office" else 3.4, setback=sbk)

x = 150.0; kk = 0
while x < 1050:
    w = mr.uniform(32, 48); detailed(x + w / 2, mr.uniform(78, 96), mr.uniform(28, 58) * (1.0 if kk % 3 else 1.35), kk, w); x += w + mr.uniform(18, 40); kk += 1
x = 140.0
while x < 1100:
    w = mr.uniform(30, 46); detailed(x + w / 2, mr.uniform(200, 250), mr.uniform(42, 84), kk + 3, w); x += w + mr.uniform(24, 50); kk += 1
print("detailed mid-rises:", nmid, flush=True)

# construction site with a crane in row 2, a second crane on a tower going up in the cluster
OCC.append((-10.0, 250.0, 24.0)); frame_building(-10, 250, 34, 26, 22, 3.6, 9, FAC["office"], 5)
crane("crane1", 22, 236, ZT, 104.0, 52.0, math.radians(200), slew=math.radians(3.5))

# instanced mid-rise variants for the far corniche and the gaps in the cluster
VAR = []
for i in range(8):
    kind, f, cr, sbk = KINDS[i]
    c = bpy.data.collections.new("var%d" % i)
    midrise(0, 0, [34, 40, 30, 38, 44, 32, 36, 42][i], [24, 26, 22, 28, 24, 22, 26, 30][i], [48, 64, 40, 70, 56, 84, 44, 60][i], FAC[f],
            "resi" if kind == "resi" else ("office" if kind == "office" else "screen"), seed=500 + i, coll=c, crown=cr,
            fh=3.9 if kind == "office" else 3.4, setback=sbk)
    VAR.append(c)
nvar = 0
def var_at(x, y, sc_=1.0, rot=0.0):
    global nvar
    if not free(x, y, 24 * sc_): return
    OCC.append((x, y, 24 * sc_)); nvar += 1
    inst(VAR[mr.randrange(len(VAR))], (x, y, ZT), (0, 0, rot), sc_)
x = 1080.0
while x < 4200:
    var_at(x, mr.uniform(70, 110), mr.uniform(0.9, 1.25), mr.choice([0, math.pi])); x += mr.uniform(50, 80)
x = 1100.0
while x < 4200:
    var_at(x, mr.uniform(190, 260), mr.uniform(1.0, 1.4), mr.choice([0, math.pi])); x += mr.uniform(50, 90)

fr_ = random.Random(29)
for k in range(70):
    x, y = fr_.uniform(-450, 520), fr_.uniform(300, 950)
    var_at(x, y, fr_.uniform(0.9, 1.35), fr_.choice([0, math.pi / 2, math.pi]))
# glass towers: the hero (one gold crown) and a cluster behind the corniche
hx, hy = polar(1180, -3.0)
place_tower(hx, hy, 430, 52, "teal", "gold", "fins", "rbox", hero=True)
for (dist, daz, Hh, size, st, led, cr, kd, acc) in [
        (1020, -16, 330, 44, "smoke", "azure", "spire", "box", {}), (1300, 9, 345, 40, "bronze", None, "blade", "sail", {}),
        (1550, -12, 300, 40, "diag", None, "fins", "oct", dict(bands="magenta")), (920, 6, 245, 38, "silver", None, "blade", "blade", {}),
        (1700, 2, 330, 36, "bluegreen", "cyan", "spire", "hex", {}), (860, -9, 210, 40, "res_white", None, "flat", "tri", {}),
        (1450, 21, 260, 38, "champagne", None, "stepped", "rbox", {}), (1250, -24, 280, 42, "bands", None, "spire", "box", dict(balc=False)),
        (990, 17, 200, 32, "res_cream", None, "flat", "ellipse", {}), (2100, -6, 290, 40, "fins", None, "fins", "rbox", dict(bands="amber"))]:
    place_tower(*polar(dist, daz), Hh, size, st, led, cr, kd, **acc)
cr_ = random.Random(3)
for k in range(100):
    dist = cr_.uniform(700, 2300); daz = cr_.uniform(-32, 36)
    x, y = polar(dist, daz)
    rr = math.hypot((daz + 3) / 22.0, (dist - 1250) / 650.0)
    Hh = 110 + 230 * math.exp(-rr * rr) * cr_.uniform(0.35, 1.0)
    if Hh < 135:
        if cr_.random() < 0.5 and y > 330: var_at(x, y, cr_.uniform(1.0, 1.5), cr_.uniform(0, TAU))
        continue
    place_tower(x, y, Hh, cr_.uniform(26, 42), r_=cr_)
# a second, lower cluster far along the corniche (the marina) and tall silhouettes deep in the haze
for k in range(25):
    x, y = cr_.uniform(1700, 3400), cr_.uniform(330, 900)
    place_tower(x, y, cr_.uniform(130, 270), cr_.uniform(26, 38), r_=cr_)
for k in range(18):
    dist = cr_.uniform(2400, 3600); daz = cr_.uniform(-30, 40); x, y = polar(dist, daz)
    place_tower(x, y, cr_.uniform(140, 330), cr_.uniform(28, 44), r_=cr_)
print("towers:", n_t, "instanced mid-rises:", nvar, flush=True)
cx2, cy2 = polar(1080, 3.0); OCC.append((cx2, cy2, 22))
tower("t_build", cx2, cy2, 150, make_shape("rbox", 36, 32), GL["silver"], "flat", seed=901)
frame_building(cx2, cy2, 36, 32, 12, 4.0, 0, GL["silver"], 902).location.z = ZT + 152.5
crane("crane2", cx2 + 20, cy2 - 4, ZT, 230.0, 60.0, math.radians(155))
cx3, cy3 = polar(1900, 28.0); crane("crane3", cx3, cy3, ZT, 150.0, 50.0, math.radians(120))
AVL.obj("aviation_lights", [M_AV])

# ------------------------------------------------------------------ far city: dark, light-speckled skyline cards (emission only, no geometry detail)
def far_mat(name, k_spk, k_glow, dark):
    m, g, b = new_mat(name); nt = m.node_tree; nt.nodes.remove(b); out = nt.nodes["Material Output"]
    u, v = g.uv()
    cu = g.m('FLOOR', g.m('DIVIDE', u, 4.0)); cv = g.m('FLOOR', g.m('DIVIDE', v, 3.6))
    rv, rc = g.wn(g.xyz(cu, cv, 3.0)); r = g.sep(rc)
    zone = g.mapr(g.noise(g.xyz(g.m('MULTIPLY', u, 0.004), g.m('MULTIPLY', v, 0.02), 1.0), scale=1.0, detail=2), 0.3, 0.7, 0.4, 1.6)
    spk = g.m('MULTIPLY', g.m('LESS_THAN', rv, g.m('MULTIPLY', 0.07, zone)), g.m('MULTIPLY_ADD', r[1], 1.2, 0.3))
    col = g.ramp(r[0], [(0.0, lin("#ffae62")), (0.55, lin("#ffd8a6")), (1.0, lin("#eef2ff"))])
    sky = g.v('SCALE', lin("#8c7f98"), scale=dark)
    glow = g.v('SCALE', lin("#ffa860"), scale=g.mapr(v, 0.0, 22.0, k_glow, 0.0))
    em = g.v('ADD', g.v('ADD', sky, glow), g.v('SCALE', col, scale=g.m('MULTIPLY', spk, k_spk)))
    e = g.node("ShaderNodeEmission"); g.set(e.inputs[0], em); e.inputs[1].default_value = 1.0
    g.L.new(e.outputs[0], out.inputs["Surface"]); m["nofog"] = 1
    return m
def skyline_card(name, R, a0, a1, hmin, hmax, spike, seed, m_):
    rr = random.Random(seed); mb = MB(); a = math.radians(a0); u = 0.0
    while a < math.radians(a1):
        segw = rr.uniform(20, 70); da = segw / R
        h = hmin + (hmax - hmin) * rr.random() ** 2.5
        if rr.random() < spike: h = rr.uniform(hmax * 1.4, hmax * 3.2); da *= 0.5
        pts = []
        for aa in (a, a + da):
            pts.append((C0[0] + R * math.sin(aa), C0[1] + R * math.cos(aa)))
        o = len(mb.v); mb.v += [(pts[0][0], pts[0][1], ZT - 1), (pts[1][0], pts[1][1], ZT - 1), (pts[1][0], pts[1][1], ZT + h), (pts[0][0], pts[0][1], ZT + h)]
        L = R * da; mb.face([o, o + 1, o + 2, o + 3], 0, [(u, 0), (u + L, 0), (u + L, h), (u, h)]); u += L; a += da
    mb.obj(name, [m_])
M_FAR1 = far_mat("far1", 0.55, 0.16, 0.13); M_FAR2 = far_mat("far2", 0.32, 0.12, 0.17)
skyline_card("far_a", 3400, -28, 80, 12, 55, 0.06, 1, M_FAR1)
skyline_card("far_b", 5200, -32, 82, 20, 80, 0.08, 2, M_FAR2)

# ------------------------------------------------------------------ land: corniche promenade, road, plots, far street grid
PROM_LAMP, ROAD_LAMP, LIGHT_X = 24.0, 32.0, 430.0    # lamps beyond LIGHT_X are emission + painted light pools only
def land_mat():
    m, g, b = new_mat("land")
    P = g.pos(); p = g.sep(P); x, y = p[0], p[1]
    nz = g.noise(P, scale=0.12, detail=2); nzm = g.mapr(nz, 0.3, 0.7, 0, 1)
    def band(a, b_): return g.m('MULTIPLY', g.m('GREATER_THAN', y, a), g.m('LESS_THAN', y, b_))
    coping = band(-1.0, 1.0); prom = band(1.0, 17.0); road = g.m('MAXIMUM', band(19.5, 27.5), band(30.0, 38.0)); med = band(27.5, 30.0)
    walk = band(38.0, 46.0)
    # promenade pavers: herringbone-ish small units, beige/terracotta
    tx = g.m('FRACT', g.m('DIVIDE', g.m('ADD', x, g.m('MULTIPLY', g.m('FLOOR', g.m('DIVIDE', y, 0.6)), 0.3)), 1.2))
    joint = g.m('MAXIMUM', g.m('LESS_THAN', tx, 0.03), g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', y, 0.6)), 0.05))
    pav = g.mix(nzm, lin("#b9a68a"), lin("#a3876a")); pav = g.mix(g.m('MULTIPLY', joint, 0.6), pav, lin("#6e6252"))
    asp = g.mix(nzm, lin("#2a2a2c"), lin("#202022"))
    dash = g.m('MULTIPLY', g.m('MAXIMUM', band(23.4, 23.6), band(33.9, 34.1)), g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', x, 9.0)), 0.4))
    asp = g.mix(g.m('MULTIPLY', dash, 0.7), asp, lin("#9c9a94"))
    plot = g.mix(nzm, lin("#4c4842"), lin("#3a3733"))
    c = plot
    c = g.mix(walk, c, g.mix(nzm, lin("#8e8676"), lin("#7a7262")))
    c = g.mix(med, c, lin("#26301f")); c = g.mix(road, c, asp); c = g.mix(prom, c, pav); c = g.mix(coping, c, lin("#cfc6b4"))
    g.set(b.inputs["Base Color"], c)
    g.set(b.inputs["Roughness"], g.mix(road, (0.75,) * 3 + (1,), g.mix(nzm, (0.42,) * 3 + (1,), (0.6,) * 3 + (1,))))
    # painted light pools where there are no real lamps (x > LIGHT_X) plus the far street grid
    far = g.m('GREATER_THAN', x, LIGHT_X)
    def pool(period, y0, sy):
        fx = g.m('MULTIPLY', g.m('SUBTRACT', g.m('FRACT', g.m('DIVIDE', x, period)), 0.5), period)
        dyy = g.m('SUBTRACT', y, y0)
        return g.m('EXPONENT', g.m('MULTIPLY', g.m('ADD', g.m('MULTIPLY', fx, fx), g.m('MULTIPLY', dyy, dyy)), -1.0 / (2 * sy * sy)))
    pools = g.m('MULTIPLY', far, g.m('ADD', g.m('MULTIPLY', pool(PROM_LAMP, 3.0, 6.0), 0.9), pool(ROAD_LAMP, 28.75, 8.5)))
    gx = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', g.m('ADD', x, 37.0), 160.0)), 0.1); gy = g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', y, 140.0)), 0.11)
    grid = g.m('MULTIPLY', g.m('MAXIMUM', gx, gy), g.m('GREATER_THAN', y, 320.0))
    k = g.m('ADD', g.m('MULTIPLY', pools, 0.18), g.m('MULTIPLY', grid, g.m('MULTIPLY_ADD', nzm, 0.03, 0.02)))
    g.set(b.inputs["Emission Color"], g.v('SCALE', lin("#ffb878"), scale=k)); b.inputs["Emission Strength"].default_value = 1.0
    return m
def quay_mat():
    m, g, b = new_mat("quay"); P = g.pos(); p = g.sep(P)
    seam = g.m('MAXIMUM', g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', p[0], 2.4)), 0.012), g.m('LESS_THAN', g.m('FRACT', g.m('DIVIDE', p[2], 0.8)), 0.03))
    nz = g.noise(P, scale=0.4, detail=3)
    wet = g.mapr(p[2], 0.1, 0.9, 1.0, 0.0)
    c = g.mix(g.mapr(nz, 0.3, 0.7, 0, 1), lin("#a69c8a"), lin("#857c6c"))
    c = g.mix(g.m('MULTIPLY', wet, 0.85), c, lin("#2a2d29")); c = g.mix(g.m('MULTIPLY', seam, 0.7), c, lin("#4a4338"))
    g.set(b.inputs["Base Color"], c); g.set(b.inputs["Roughness"], g.mapr(wet, 0, 1, 0.85, 0.3))
    return m
M_LAND, M_QUAY = land_mat(), quay_mat()
mb = MB()
mb.v += [(-9000, 0, ZT), (9000, 0, ZT), (9000, 9000, ZT), (-9000, 9000, ZT)]; mb.face([0, 1, 2, 3], 0)
mb.v += [(-9000, 0, -4.0), (9000, 0, -4.0), (9000, 0, ZT), (-9000, 0, ZT)]; mb.face([4, 5, 6, 7], 1)
mb.obj("land", [M_LAND, M_QUAY])
# a short marina pier with moored yachts in the near left
PIER_X, PIER_L = 150.0, 72.0
M_DECKP = grime(mat("pierdeck", "#7d6a55", 0.7), 0.8, 0.6, 0.85, 0.75)
pm = MB(); pm.box(PIER_X - 2.5, PIER_X + 2.5, -PIER_L, 0.0, 1.2, 1.6, 0)
for yy in np.arange(-PIER_L + 2, 0, 6):
    for sx_ in (-2.2, 2.2): pm.box(PIER_X + sx_ - 0.2, PIER_X + sx_ + 0.2, yy - 0.2, yy + 0.2, -2.0, 1.2, 1)
pm.obj("pier", [M_DECKP, M_CONC])

# ------------------------------------------------------------------ street lights: warm-white LED lamps (point lights only near the camera)
LAMPC = (1.0, 0.70, 0.42)
lamp_p = bpy.data.lights.new("lamp_p", 'POINT'); lamp_p.energy = 700; lamp_p.color = LAMPC; lamp_p.shadow_soft_size = 0.3
lamp_r = bpy.data.lights.new("lamp_r", 'POINT'); lamp_r.energy = 1100; lamp_r.color = LAMPC; lamp_r.shadow_soft_size = 0.3
M_LHEAD = emit_mat("lamphead", "#ffcf9a", 32.0); M_POLE = mat("pole", "#40444a", 0.4, 0.8)
lights_coll = bpy.data.collections.new("lights"); sc.collection.children.link(lights_coll)
heads, poles = MB(), MB(); NL = 0
def lamp(x, y, h, data, light=True, arms=1):
    global NL
    if light: lo = bpy.data.objects.new("L", data); lo.location = (x, y, ZT + h - 0.4); lights_coll.objects.link(lo); NL += 1
    for s_ in ((0,) if arms == 1 else (-1, 1)):
        hy = y + s_ * 1.6
        heads.box(x - 0.4, x + 0.4, hy - 0.2, hy + 0.2, ZT + h - 0.3, ZT + h - 0.15)
    poles.box(x - 0.09, x + 0.09, y - 0.09, y + 0.09, ZT, ZT + h)
    if arms == 2: poles.box(x - 0.05, x + 0.05, y - 1.7, y + 1.7, ZT + h - 0.15, ZT + h)
for x in np.arange(-300, 4200, PROM_LAMP): lamp(x, 3.0, 6.5, lamp_p, light=(x <= LIGHT_X))
for x in np.arange(-300, 4200, ROAD_LAMP): lamp(x + 8, 28.75, 10.0, lamp_r, light=(x + 8 <= LIGHT_X), arms=2)
lamp_pier = bpy.data.lights.new("lamp_pier", 'POINT'); lamp_pier.energy = 110; lamp_pier.color = LAMPC; lamp_pier.shadow_soft_size = 0.2
for yy in (-20.0, -46.0, -68.0): lamp(PIER_X + 2.2, yy, 4.0, lamp_pier)
heads.obj("lampheads", [M_LHEAD]); poles.obj("poles", [M_POLE])
print("point lights:", NL, flush=True)
# construction floodlights (cool) on the site

# ------------------------------------------------------------------ palms: promenade row and road median, uplit from the ground
M_TRUNK = grime(mat("trunk", "#6a5846", 0.9), 2.0, 0.8, 0.95, 0.7); M_FROND = mat("frond", "#45522f", 0.6)
M_UPL = emit_mat("uplight", "#ffd8a8", 12.0)
def uplit(m, col, top):
    g = G(m.node_tree); b = m.node_tree.nodes["Principled BSDF"]
    z = g.sep(g.pos())[2]; nz = g.sep(g.node("ShaderNodeNewGeometry").outputs["Normal"])[2]
    k = g.m('MULTIPLY', g.mapr(z, ZT, ZT + top, 1.0, 0.25), g.mapr(nz, 0.3, -0.6, 0.35, 1.0))
    g.set(b.inputs["Emission Color"], g.v('SCALE', lin(col), scale=k)); b.inputs["Emission Strength"].default_value = 1.0
uplit(M_TRUNK, "#4a3018", 14.0); uplit(M_FROND, "#5a4422", 16.0)
def make_palm(seed):
    r = random.Random(seed); mb = MB(); h = r.uniform(8, 12); lean = r.uniform(-0.6, 0.6)
    cp = ellipse(0.3, 0.3, 8); rings = []
    for k in range(7):
        t = k / 6; rings.append((h * t, 1.0 - 0.3 * t, 1.0 - 0.3 * t, 0, 0))
    o0 = len(mb.v); loft(mb, cp, rings, True)
    for i in range(o0, len(mb.v)):
        x, y, z = mb.v[i]; mb.v[i] = (x + lean * (z / h) ** 2, y, z)
    tx, tz = lean, h
    for k in range(17):
        a = TAU * k / 17 + r.uniform(-0.15, 0.15); L = r.uniform(3.6, 4.8); up = r.uniform(0.2, 0.9)
        ca, sa = math.cos(a), math.sin(a); o = len(mb.v); seg = 6
        for s in range(seg + 1):
            t = s / seg; dist = L * t; zz = tz + up * L * t - 1.6 * L * t * t * 0.55
            wdt = 0.5 * math.sin(math.pi * min(1.0, t * 1.15 + 0.05))
            cx, cy = tx + ca * dist, sa * dist
            mb.v += [(cx - sa * wdt, cy + ca * wdt, zz - 0.1), (cx + sa * wdt, cy - ca * wdt, zz - 0.1), (cx, cy, zz + 0.05)]
        for s in range(seg):
            b0 = o + 3 * s; b1 = b0 + 3
            mb.face([b0, b1, b1 + 2, b0 + 2], 1, smooth=True); mb.face([b0 + 2, b1 + 2, b1 + 1, b0 + 1], 1, smooth=True)
    mb.box(-0.25, 0.25, -0.25, 0.25, 0.0, 0.12, 2)
    coll = bpy.data.collections.new("palm%d" % seed); mb.obj("palm%d" % seed, [M_TRUNK, M_FROND, M_UPL], coll)
    return coll
PALMS = [make_palm(s) for s in range(5)]
pr = random.Random(11)
for x in np.arange(-300, 3000, 10.5): inst(pr.choice(PALMS), (x + pr.uniform(-1.2, 1.2), 10.0 + pr.uniform(-0.6, 0.6), ZT), (0, 0, pr.uniform(0, TAU)), pr.uniform(1.15, 1.45))
for x in np.arange(-300, 2000, 16.0): inst(pr.choice(PALMS), (x + 4 + pr.uniform(-1, 1), 28.75, ZT), (0, 0, pr.uniform(0, TAU)), pr.uniform(1.0, 1.25))

# ------------------------------------------------------------------ water: a wave spectrum in 5 looping frequency bands (image textures)
WL, WN = 40.0, 512
BANDS = [4, 6, 9, 13, 19]                      # cycles per 10 s clip -> exact loop
def float_image(name, arr):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=True, float_buffer=True)
    img.colorspace_settings.name = 'Non-Color'; img.alpha_mode = 'CHANNEL_PACKED'
    img.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel()); img.update()
    return img
def water_bands():
    rs = np.random.RandomState(11)
    f = np.fft.fftfreq(WN, WL / WN) * TAU
    kx, ky = np.meshgrid(f, f); k = np.hypot(kx, ky); k[0, 0] = 1e-6
    gg, Vw = 9.81, 3.2; Lp = Vw * Vw / gg
    wd = np.array((0.3, 0.95)); wd /= np.linalg.norm(wd)
    cw = (kx * wd[0] + ky * wd[1]) / k
    P = np.exp(-1.0 / (k * Lp) ** 2) / k ** 4 * np.clip(cw, 0, None) ** 2.5 * np.exp(-(k * 0.04) ** 2)
    P[k < TAU / 14.0] = 0.0; P[0, 0] = 0.0
    c = (rs.randn(WN, WN) + 1j * rs.randn(WN, WN)) * np.sqrt(P / 2)
    nk = np.sqrt(gg * k) * 10.0 / TAU
    lb = np.log(np.array(BANDS, float))
    idx = np.argmin(np.abs(np.log(np.maximum(nk, 1e-3))[..., None] - lb), axis=-1)
    arrs = []
    for bi in range(len(BANDS)):
        cb = np.where(idx == bi, c, 0)
        Fx = np.fft.ifft2(1j * kx * cb) * WN * WN; Fy = np.fft.ifft2(1j * ky * cb) * WN * WN
        arrs.append(np.stack([Fx.real, Fy.real, Fx.imag, Fy.imag], -1))
    rms = math.sqrt(sum(float(np.mean(a[..., 0] ** 2 + a[..., 1] ** 2)) for a in arrs))
    return [float_image("wband%d" % i, a * (0.085 / rms)) for i, a in enumerate(arrs)]
WBAND = water_bands()

def make_wake():
    nx, ny, Lw, Ww = 768, 432, 80.0, 44.0
    s = np.linspace(0, Lw, nx)[None, :]; yl = np.linspace(-Ww / 2, Ww / 2, ny)[:, None]; ay = np.abs(yl)
    rs = np.random.RandomState(3)
    def fnoise(sig): n = gblur(rs.randn(ny, nx), sig); return (n - n.mean()) / (n.std() + 1e-9)
    n1, n2 = fnoise(6), fnoise(2)
    ta = math.tan(math.radians(19.47)); a = ay - s * ta
    wa = 1.2 + 0.10 * s
    env = np.exp(-(np.maximum(a, 0) / (0.5 * wa)) ** 2) * np.exp(-(np.minimum(a, 0) / (2.2 * wa)) ** 2) / np.sqrt(1 + s / 12.0) * (s > 1.0)
    b = math.radians(55); ph = (s * math.cos(b) + ay * math.sin(b)) / 3.2
    h_div = env * np.cos(TAU * ph + 0.6 * n1)
    st = np.clip(s - 7.0, 0, None)
    band = np.exp(-(yl / (1.1 + 0.05 * st)) ** 2) * np.exp(-st / 45.0) * (s > 7.0)
    h_c = band * (0.6 * n2 + 0.3 * n1)
    foam = band * np.clip(0.75 + 0.35 * n1 + 0.25 * n2, 0, 1.4) * 1.1
    foam += 0.9 * np.exp(-(a / 0.7) ** 2) * np.exp(-s / 9.0) * (s > 0.5)
    foam += 0.35 * env * np.clip(np.cos(TAU * ph + 0.6 * n1), 0, 1) ** 6 * np.exp(-s / 22.0)
    fade = np.clip((Lw - s) / 16.0, 0, 1) * np.clip((Ww / 2 - ay) / 5.0, 0, 1) * np.clip(s / 1.0, 0, 1)
    h = (0.9 * h_div + h_c) * fade * 0.09; foam = np.clip(foam * fade, 0, 1)
    dhds = np.gradient(h, Lw / (nx - 1), axis=1); dhdy = np.gradient(h, Ww / (ny - 1), axis=0)
    return float_image("wake", np.stack([-dhds, dhdy, foam, np.ones_like(h)], -1))
WAKE_IMG = make_wake()

def water_mat(name, wake=False):
    m, g, b = new_mat(name)
    P = g.pos(); p = g.sep(P)
    uvw = g.xyz(g.m('DIVIDE', p[0], WL), g.m('DIVIDE', p[1], WL), 0.0)
    sx, sy = None, None
    for i, n in enumerate(BANDS):
        tex = g.node("ShaderNodeTexImage"); tex.image = WBAND[i]; tex.interpolation = 'Linear'; tex.extension = 'REPEAT'
        g.L.new(uvw, tex.inputs[0]); c = g.sep(tex.outputs["Color"]); al = tex.outputs["Alpha"]
        C = tnode(g, lambda t, n=n: math.cos(TAU * n * t)); S = tnode(g, lambda t, n=n: math.sin(TAU * n * t))
        xi = g.m('MULTIPLY_ADD', c[0], C, g.m('MULTIPLY', c[2], S)); yi = g.m('MULTIPLY_ADD', c[1], C, g.m('MULTIPLY', al, S))
        sx = xi if sx is None else g.m('ADD', sx, xi); sy = yi if sy is None else g.m('ADD', sy, yi)
    d = g.node("ShaderNodeCameraData").outputs["View Distance"]
    patch = g.mapr(g.noise(g.v('SCALE', P, scale=0.004), scale=1.0, detail=2.0), 0.3, 0.7, 0.35, 1.3)   # calm patches / cat's paws
    amp = g.m('MULTIPLY', patch, g.mapr(d, 120.0, 1800.0, 1.0, 0.45))
    sx = g.m('MULTIPLY', sx, amp); sy = g.m('MULTIPLY', sy, amp)
    foam = None
    if wake:
        tex = g.node("ShaderNodeTexImage"); tex.image = WAKE_IMG; tex.extension = 'CLIP'; tex.interpolation = 'Linear'
        g.L.new(g.node("ShaderNodeUVMap").outputs[0], tex.inputs[0]); rgb = g.sep(tex.outputs["Color"])
        vt = g.node("ShaderNodeVectorTransform"); vt.vector_type = 'VECTOR'; vt.convert_from = 'OBJECT'; vt.convert_to = 'WORLD'
        g.set(vt.inputs[0], g.xyz(rgb[0], rgb[1], 0.0)); ws = g.sep(vt.outputs[0])
        sx = g.m('ADD', sx, ws[0]); sy = g.m('ADD', sy, ws[1]); foam = rgb[2]
    g.set(b.inputs["Normal"], g.v('NORMALIZE', g.xyz(g.m('MULTIPLY', sx, -1.0), g.m('MULTIPLY', sy, -1.0), 1.0)))
    b.inputs["IOR"].default_value = 1.333
    rough = g.mapr(d, 120.0, 1800.0, 0.012, 0.05)
    base = lin("#04090c")
    if foam is not None:
        g.set(b.inputs["Base Color"], g.mix(g.m('MULTIPLY', foam, 0.85), base, lin("#aeb6be")))
        g.set(b.inputs["Roughness"], g.m('ADD', rough, g.m('MULTIPLY', foam, 0.6)))
    else:
        b.inputs["Base Color"].default_value = base; g.set(b.inputs["Roughness"], rough)
    return m
M_WATER = water_mat("water"); M_WAKE = water_mat("wake", True)
mb = MB(); mb.v += [(-9000, -7000, 0), (9000, -7000, 0), (9000, 1.0, 0), (-9000, 1.0, 0)]; mb.face([0, 1, 2, 3], 0)
mb.obj("water", [M_WATER])

# ------------------------------------------------------------------ boats
M_GEL = grime(mat("gelcoat", "#e4e3de", 0.22, 0.0, coat=0.6), 0.6, 0.18, 0.3, 0.92)
M_HULLDK = mat("hulldark", "#1c2430", 0.3, 0.0, coat=0.5)
M_HNAVY = grime(mat("hullnavy", "#1e2b40", 0.2, 0.0, coat=0.8), 0.6, 0.15, 0.3, 0.9)
M_HGREY = grime(mat("hullgrey", "#70767e", 0.25, 0.3, coat=0.8), 0.6, 0.2, 0.32, 0.9)
M_ANTIF = mat("antifoul", "#141a22", 0.6)
M_BGLASS = mat("boatglass", "#0b0f14", 0.05, 0.3)
M_CABIN = mat("cabinglow", "#101214", 0.3, 0.0, "#ffd29a", 0.25)
M_NAVW = emit_mat("navwhite", "#fff3e2", 30.0)
M_WOOD = grime(mat("wood", "#5b3b22", 0.55, 0.0, coat=0.3), 1.5, 0.45, 0.65, 0.8)
M_CANOPY = mat("canopy", "#d8d2c4", 0.7)
M_STRING = emit_mat("stringlights", "#ffb35c", 12.0)
M_DECK = mat("teak", "#6b4a2e", 0.6)
M_STEEL = mat("boatsteel", "#b8bcc2", 0.2, 1.0)
M_DECKLED = emit_mat("deckled", "#ffd9a8", 5.0)
def ywin_mat(name, period, lit=0.6, col="#ffd29a", k=1.1):
    """tinted cabin glass in panes, warm interior seen through some of them (u along the cabin side, metres)"""
    m, g, b = new_mat(name); u, v = g.uv()
    cell = g.m('FLOOR', g.m('DIVIDE', u, period)); fu = g.m('FRACT', g.m('DIVIDE', u, period))
    rv, _ = g.wn(g.xyz(cell, g.seed(13.0), 2.0))
    pane = g.m('MULTIPLY', g.m('GREATER_THAN', fu, 0.06), g.m('LESS_THAN', fu, 0.94))
    on = g.m('MULTIPLY', pane, g.m('LESS_THAN', rv, lit))
    g.set(b.inputs["Emission Color"], g.v('SCALE', lin(col), scale=g.m('MULTIPLY', on, g.m('MULTIPLY_ADD', rv, k * 0.6, k * 0.5))))
    b.inputs["Emission Strength"].default_value = 1.0
    g.set(b.inputs["Base Color"], g.mix(pane, lin("#c8ccd0"), lin("#0a0e13"))); g.set(b.inputs["Metallic"], g.mix(pane, (0.9,) * 3 + (1,), (0.35,) * 3 + (1,)))
    b.inputs["Roughness"].default_value = 0.06
    return m
M_YWIN = ywin_mat("yachtwin", 1.8, 0.65); M_FWIN = ywin_mat("ferrywin", 1.3, 0.9, "#fff0dc", 0.9); M_DWIN = ywin_mat("dhowwin", 1.2, 0.85, "#ffb868", 1.3)

def hull_plan(L, B, n=11, transom=0.86, full=0.5):
    """half-breadth plan from the transom (x=-L/2) to a fine bow (x=+L/2)"""
    def hb(x):
        t = (x + L / 2) / L
        if t < full: return B / 2 * (transom + (1 - transom) * math.sin(t / full * math.pi / 2))
        return B / 2 * max(0.0, math.cos((t - full) / (1 - full) * math.pi / 2)) ** 0.75
    xs = [-L / 2 + L * k / (n - 1) for k in range(n)]
    return [(x, -hb(x)) for x in xs] + [(x, hb(x)) for x in reversed(xs[:-1])]

def hull(mb, L, B, D, bow=0.6, stern=0.15, top_mi=0, boot_mi=1, deck_mi=4, vee=0.22, transom=0.86):
    """a real hull: deep-V sections, flared topsides, raked stem, a sheer line rising to the bow; deck cap on top"""
    pf = hull_plan(L, B, transom=transom)
    o0 = len(mb.v)
    i_top = loft(mb, pf, [(-0.55 * D, 0.86, vee, 0, boot_mi, -0.07 * L, 0.0), (-0.12 * D, 0.95, 0.72, 0, boot_mi, -0.025 * L, 0.0),
                          (0.12 * D, 0.985, 0.93, 0, top_mi), (D, 1.0, 1.0, 0, top_mi)], True, cap_mi=deck_mi)
    for i in range(i_top, len(mb.v)):
        x, y, z = mb.v[i]; t = x / (L / 2)
        mb.v[i] = (x, y, z + bow * max(0.0, t) ** 2 + stern * max(0.0, -t) ** 2)
    return pf

def deckhouse(mb, L, B, z0, levels, aft=0.0, glass_mi=2, body_mi=0, roof_mi=0, full=0.4):
    """stacked superstructure, each level narrower and shorter, its window band raked back at the front"""
    for (fx, fy, h, gb, rake, dx) in levels:
        pf = [(x - aft - dx, y) for x, y in hull_plan(L * fx, B * fy, n=9, transom=0.92, full=full)]
        loft(mb, pf, [(z0, 1.0, 1.0, 0, body_mi), (z0 + h * 0.3, 1.0, 1.0, 0, body_mi), (z0 + h * 0.3 + 0.02, 1.0, 1.0, 0, glass_mi),
                      (z0 + h * (0.3 + gb), 1.0 - rake, 0.97, 0, glass_mi, -rake * L * fx * 0.35, 0.0),
                      (z0 + h, 1.0 - rake * 1.1, 0.96, 0, roof_mi, -rake * L * fx * 0.4, 0.0)], True, cap_mi=roof_mi)
        z0 += h
    return z0

def mover(coll, p0, direction, D, ks, z=0.0, phase=0.0):
    """one instance per k: position p0 + dir*(k*D + phase + D*t), t=(frame-1)/300; the set shifts by exactly D per clip"""
    dx, dy = direction; yaw = math.atan2(dy, dx); out = []
    for k in ks:
        e = inst(coll, (0, 0, z), (0, 0, yaw))
        for f, t in ((1, 0.0), (NF + 1, 1.0)):
            s = k * D + phase + D * t; e.location = (p0[0] + dx * s, p0[1] + dy * s, z); e.keyframe_insert("location", frame=f)
        linearize(e); out.append(e)
    return out
def add_wake(coll, L, wz, name):
    wb = MB(); x0 = L / 2 + 0.5; x1 = x0 - 80.0
    wb.v += [(x0, 22, wz), (x0, -22, wz), (x1, -22, wz), (x1, 22, wz)]
    wb.face([0, 1, 2, 3], 0, [(0.0, 1.0), (0.0, 0.0), (1.0, 0.0), (1.0, 1.0)])
    wb.obj("wake_" + name, [M_WAKE], coll)

def speedboat(coll):
    """10.5 m centre-console: deep-V hull, navy topsides with a white sheer, console with a raked screen, T-top, outboards"""
    mb = MB(); L, B = 10.5, 3.1
    hull(mb, L, B, 1.05, bow=0.45, stern=0.05, top_mi=1, boot_mi=5, deck_mi=0, vee=0.12)
    mb.box(-0.6, 0.7, -0.75, 0.75, 1.05, 2.0, 0)                                  # console
    beam(mb, (0.7, -0.7, 2.0), (1.15, -0.7, 1.4), 0.05, 7); beam(mb, (0.7, 0.7, 2.0), (1.15, 0.7, 1.4), 0.05, 7)
    loft(mb, [(0.7, -0.72), (1.15, -0.72), (1.15, 0.72), (0.7, 0.72)], [(1.4, 1, 1, 0, 2), (2.05, 1, 1, 0, 2, -0.4, 0)], False)   # screen
    for x0 in (-1.5, 0.9):
        for y0 in (-0.9, 0.9): beam(mb, (x0, y0, 1.05), (x0 - 0.15, y0, 2.75), 0.07, 7)
    mb.box(-2.1, 1.0, -1.15, 1.15, 2.75, 2.88, 0); mb.box(-1.3, -1.1, -0.1, 0.1, 2.88, 3.1, 4)   # T-top + anchor light
    for y0 in (-0.45, 0.45): mb.box(-L / 2 - 0.9, -L / 2 - 0.1, y0 - 0.28, y0 + 0.28, 0.2, 1.6, 6)   # outboards
    mb.box(-3.6, -1.9, -1.1, 1.1, 1.05, 1.55, 0)                                  # aft bench
    mb.obj("speedboat", [M_GEL, M_HNAVY, M_BGLASS, M_CABIN, M_NAVW, M_ANTIF, M_HULLDK, M_STEEL], coll)
    add_wake(coll, L, 0.02, "speed"); return coll

def ferry(coll):
    """16 m water taxi / ferry: white hull, a long glazed cabin lit warm-white inside, a low wheelhouse, a roof light"""
    mb = MB(); L, B = 16.0, 4.6
    hull(mb, L, B, 1.35, bow=0.5, stern=0.1, top_mi=0, boot_mi=5, deck_mi=0, vee=0.3, transom=0.92)
    deckhouse(mb, L, B, 1.35 + 0.05, [(0.72, 0.84, 2.3, 0.62, 0.05, 0.6)], glass_mi=2, body_mi=0, roof_mi=0, full=0.55)
    mb.box(1.2, 3.6, -1.1, 1.1, 3.7, 4.5, 2); mb.box(1.0, 3.8, -1.25, 1.25, 4.5, 4.62, 0)
    mb.box(2.3, 2.5, -0.1, 0.1, 4.62, 5.4, 7); mb.box(2.25, 2.55, -0.15, 0.15, 5.4, 5.55, 4)
    mb.obj("ferry", [M_GEL, M_HULLDK, M_FWIN, M_CABIN, M_NAVW, M_ANTIF, M_HULLDK, M_STEEL], coll)
    add_wake(coll, L, 0.03, "ferry"); return coll

M_DGLOW = emit_mat("dhowglow", "#ffb466", 2.2)
M_WOODL = grime(mat("woodlight", "#8a5a32", 0.5, 0.0, coat=0.4), 1.5, 0.4, 0.6, 0.8)
def bulbs(mb, p0, p1, step, s, mi, sag=0.0):
    """a string of warm bulbs between two points, hanging in a shallow catenary"""
    p0 = np.array(p0, float); p1 = np.array(p1, float); n = max(2, int(np.linalg.norm(p1 - p0) / step))
    for k in range(n + 1):
        t = k / n; p = p0 + (p1 - p0) * t; p[2] -= sag * 4 * t * (1 - t)
        mb.box(p[0] - s, p[0] + s, p[1] - s, p[1] + s, p[2] - s, p[2] + s, mi)
def dhow(coll):
    """dinner-cruise dhow: dark varnished wooden hull with a strong sheer rising to a high stern castle, a light-wood
    rubbing strake, a raked stem post; an open main deck between wooden posts and balustrades, lit warm from the
    deckhead; an upper deck under a cloth canopy; a mast with a long raked lateen yard and the sail furled on it;
    strings of warm bulbs from the masthead to stem and stern, along the sheer and round the canopy"""
    mb = MB(); L, B, D = 24.0, 6.4, 1.7; bow, stern = 1.2, 1.9
    pf = hull(mb, L, B, D, bow=bow, stern=stern, top_mi=0, boot_mi=5, deck_mi=1, vee=0.35, transom=0.8)
    def sheer(x): t = x / (L / 2); return D + bow * max(0.0, t) ** 2 + stern * max(0.0, -t) ** 2
    half = [p for p in pf if p[1] < 0]                                                   # starboard, stern -> bow
    for s_ in (-1, 1):
        pts = [(x, -y * s_ * 1.01, sheer(x) - 0.35) for x, y in half]
        for p, q in zip(pts[:-1], pts[1:]): beam(mb, p, q, 0.22, 6)                     # rubbing strake
        bl = [(x, -y * s_ * 0.98, sheer(x) + 0.55) for x, y in half if x < L * 0.36]
        for p, q in zip(bl[:-1], bl[1:]): bulbs(mb, p, q, 0.9, 0.07, 4)                # bulbs along the gunwale
    beam(mb, (L / 2 - 0.4, 0, D + 0.6), (L / 2 + 2.4, 0, D + 3.4), 0.4, 0)              # stem post
    xa = -L / 2 + 0.4; xc = -L / 2 + 5.0; zs = sheer(xa)                                # stern castle
    mb.box(xa, xc, -B * 0.36, B * 0.36, D, zs + 0.5, 0); mb.box(xa - 0.1, xc + 0.1, -B * 0.38, B * 0.38, zs + 0.5, zs + 0.65, 6)
    for yy in (-B * 0.36, B * 0.36): mb.box(xa, xc, yy - 0.06, yy + 0.06, zs + 0.65, zs + 1.6, 6)
    z0, z1 = D + 0.25, D + 2.6                                                          # open main deck
    for xx in np.arange(xc + 0.5, L * 0.24, 2.4):
        for yy in (-B * 0.4, B * 0.4): mb.box(xx - 0.1, xx + 0.1, yy - 0.1, yy + 0.1, z0, z1, 6)
    for yy in (-B * 0.4, B * 0.4): mb.box(xc + 0.5, L * 0.24, yy - 0.05, yy + 0.05, z0 + 0.85, z0 + 0.95, 6)
    mb.box(xc + 0.3, L * 0.26, -B * 0.42, B * 0.42, z1, z1 + 0.22, 1)                   # upper deck
    mb.box(xc + 0.5, L * 0.24, -B * 0.4, B * 0.4, z1 - 0.06, z1, 2)                     # warm deckhead lighting
    for xx in np.arange(xc + 1.6, L * 0.2, 2.4):                                        # tables with lamps
        for yy in (-B * 0.2, B * 0.2):
            mb.box(xx - 0.5, xx + 0.5, yy - 0.5, yy + 0.5, z0 + 0.7, z0 + 0.78, 0); mb.box(xx - 0.06, xx + 0.06, yy - 0.06, yy + 0.06, z0 + 0.78, z0 + 0.95, 2)
    zc = z1 + 2.3                                                                        # canopy over the upper deck
    for xx in np.linspace(xc + 0.6, L * 0.2, 5):
        for yy in (-B * 0.38, B * 0.38): mb.box(xx - 0.07, xx + 0.07, yy - 0.07, yy + 0.07, z1 + 0.22, zc, 6)
    mb.box(xc + 0.4, L * 0.22, -B * 0.42, B * 0.42, zc, zc + 0.12, 3)
    cnr = [(xc + 0.4, -B * 0.43), (L * 0.22, -B * 0.43), (L * 0.22, B * 0.43), (xc + 0.4, B * 0.43)]
    for (ax, ay), (bx, by) in zip(cnr, cnr[1:] + cnr[:1]): bulbs(mb, (ax, ay, zc - 0.1), (bx, by, zc - 0.1), 0.7, 0.07, 4, sag=0.25)
    xm = L * 0.3; zt = z1 + 11.0                                                         # mast, lateen yard, furled sail
    beam(mb, (xm, 0, D), (xm + 0.5, 0, zt), 0.32, 0)
    ya, yb = (xm - 9.0, 0, z1 + 3.2), (xm + 8.0, 0, zt + 2.4)
    beam(mb, ya, yb, 0.16, 0)
    sa = np.array(ya) + (np.array(yb) - np.array(ya)) * 0.12; sb_ = np.array(ya) + (np.array(yb) - np.array(ya)) * 0.85
    beam(mb, tuple(sa - (0, 0, 0.3)), tuple(sb_ - (0, 0, 0.3)), 0.5, 3)
    mb.box(xm + 0.3, xm + 0.7, -0.2, 0.2, zt, zt + 0.35, 4)
    bulbs(mb, (xm + 0.5, 0, zt), (L / 2 + 2.4, 0, D + 3.4), 0.8, 0.07, 4, sag=0.6)    # masthead to stem
    bulbs(mb, (xm + 0.5, 0, zt), (xa + 0.3, 0, zs + 1.6), 0.8, 0.07, 4, sag=1.0)       # masthead to stern
    mb.obj("dhow", [M_WOOD, M_DECK, M_DGLOW, M_CANOPY, M_STRING, M_ANTIF, M_WOODL], coll)
    return coll

C_SPEED = speedboat(bpy.data.collections.new("speedboat"))
C_FERRY = ferry(bpy.data.collections.new("ferry"))
C_DHOW = dhow(bpy.data.collections.new("dhow"))
LANE_A = dict(y=-150.0, v=21.0); LANE_B = dict(y=-100.0, v=15.0)
mover(C_SPEED, (0.0, LANE_A["y"]), (1.0, 0.0), LANE_A["v"] * 10, range(-4, 12), 0.0, 37.0)
# every instance on a conveyor lane must be the same model (instance k at t=1 takes the place of k+1 at t=0), so lane B
# carries only ferries; the dinner dhow lies idling in the bay just off the lane, rocking in place (exactly periodic)
mover(C_FERRY, (0.0, LANE_B["y"]), (-1.0, 0.0), LANE_B["v"] * 10, range(-12, 4), 0.0, 61.0)

def yacht(L, seed):
    """motor yacht: deep-V hull with flare and sheer, a dark boot stripe, raked superstructure with continuous
    tinted glazing (warm cabins behind), a flybridge hardtop on the larger ones, teak swim platform, deck lights"""
    mb = MB(); B = L * 0.24; D = 1.6 + L * 0.03
    hm = [0, 9, 10][seed % 3]                                  # white / navy / grey topsides
    hull(mb, L, B, D, bow=0.55 + L * 0.01, stern=0.08, top_mi=hm, boot_mi=5, deck_mi=4, vee=0.2)
    mb.box(-L / 2 - 1.2, -L / 2 + 0.2, -B * 0.42, B * 0.42, 0.35, 0.55, 4)                   # swim platform
    lv = [(0.6, 0.84, 2.3, 0.55, 0.06, L * 0.06)]
    if L > 20: lv.append((0.38, 0.74, 2.0, 0.5, 0.1, L * 0.12))
    z = deckhouse(mb, L, B, D + 0.1, lv, glass_mi=2, body_mi=0, roof_mi=0)
    if L > 20:                                                 # hardtop on posts over the flybridge, LED strip under its edge
        pf = [(x - L * 0.16, y) for x, y in hull_plan(L * 0.36, B * 0.8, n=9, transom=0.95)]
        for xx in (-L * 0.3, -L * 0.05):
            for yy in (-B * 0.3, B * 0.3): beam(mb, (xx, yy, z), (xx + 0.3, yy, z + 2.0), 0.12, 7)
        loft(mb, pf, [(z + 2.0, 1.0, 1.0, 0, 0), (z + 2.15, 1.0, 1.0, 0, 0)], True, cap_mi=0)
        loft(mb, pf, [(z + 1.92, 0.99, 0.99, 0, 8), (z + 2.0, 0.99, 0.99, 0, 8)], True)
        z += 2.15
    beam(mb, (-L * 0.08, 0, z), (-L * 0.12, 0, z + 1.6), 0.12, 7); mb.box(-L * 0.12 - 0.12, -L * 0.12 + 0.12, -0.12, 0.12, z + 1.6, z + 1.8, 3)
    coll = bpy.data.collections.new("yacht%d" % seed)
    mb.obj("yacht%d" % seed, [M_GEL, M_HULLDK, M_YWIN, M_NAVW, M_DECK, M_ANTIF, M_CABIN, M_STEEL, M_DECKLED, M_HNAVY, M_HGREY], coll)
    return coll

def abra(seed):
    """the wooden water taxi: low varnished hull with a gentle sheer, a flat canopy on posts, a central engine box,
    a warm string of lights along the canopy edge"""
    mb = MB(); L, B = 10.5, 2.8
    hull(mb, L, B, 0.95, bow=0.4, stern=0.25, top_mi=0, boot_mi=3, deck_mi=4, vee=0.4, transom=0.7)
    mb.box(-1.0, 1.0, -0.55, 0.55, 0.95, 1.6, 0)
    for xx in (-L * 0.36, -L * 0.05, L * 0.26):
        for yy in (-B * 0.38, B * 0.38): mb.box(xx - 0.05, xx + 0.05, yy - 0.05, yy + 0.05, 0.95, 2.85, 0)
    mb.box(-L * 0.42, L * 0.32, -B * 0.44, B * 0.44, 2.85, 2.98, 1)
    mb.box(-L * 0.42, L * 0.32, -B * 0.45, -B * 0.43, 2.78, 2.83, 2); mb.box(-L * 0.42, L * 0.32, B * 0.43, B * 0.45, 2.78, 2.83, 2)
    mb.box(-L * 0.38, L * 0.25, -B * 0.42, -B * 0.3, 0.95, 1.35, 4); mb.box(-L * 0.38, L * 0.25, B * 0.3, B * 0.42, 0.95, 1.35, 4)   # benches
    coll = bpy.data.collections.new("abra%d" % seed); mb.obj("abra%d" % seed, [M_WOOD, M_CANOPY, M_STRING, M_ANTIF, M_DECK], coll)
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
YC = [yacht(22, 1), yacht(28, 2), yacht(18, 3)]
for k, yy in enumerate((-14.0, -34.0, -56.0)):
    for side in (-1, 1):
        c = YC[(k + (side > 0)) % 3]; Lh = 22 if c is YC[0] else (28 if c is YC[1] else 18)
        e = inst(c, (PIER_X + side * (2.5 + 0.24 * Lh / 2 + 1.2), yy - (k % 2) * 3, 0.0), (0, 0, -math.pi / 2)); bob(e, 50 + 2 * k + (side > 0), 0.6)
bob(inst(C_DHOW, (150.0, -118.0, 0.0), (0, 0, math.pi + 0.35)), 91, 1.2)
AB = [abra(s) for s in (1, 2)]
for k, x in enumerate((210, 224, 238, 290, 304)):
    e = inst(AB[k % 2], (x, -3.4, 0.0), (0, 0, math.pi / 2 + random.Random(k).uniform(-0.08, 0.08))); bob(e, 70 + k, 1.0)

# ------------------------------------------------------------------ cars on the corniche road: body with a waist, a raked glass cabin,
# wheels, head/tail lights; paint is picked per instance from a real-world palette (object random), so no two match
M_HEAD = emit_mat("headlight", "#fff4e4", 22.0); M_TAIL = emit_mat("taillight", "#e8522e", 9.0)
M_TYRE = mat("tyre", "#111214", 0.8)
# Paint is fixed per car model, never per instance: traffic is a mover() conveyor (instance k at t=1 stands where
# k+1 stood at t=0), so an Object Info Random colour popped at the loop seam (white SUV -> dark saloon on the
# 2026-12-14 master). Twelve model+colour combinations keep the same palette with every set seamless.
CAR_PAL = ["#e9e9e6", "#121316", "#8e9298", "#1f2c46", "#c8bea9", "#4a4d52", "#f4f2ec", "#5a2a2e", "#6b5a45", "#2e3a52", "#b9bcc0", "#2a2b2e"]
def paint_mat(hexcol, k):
    m, g, b = new_mat("carpaint%d" % k)
    b.inputs["Base Color"].default_value = lin(hexcol); b.inputs["Roughness"].default_value = 0.22; b.inputs["Metallic"].default_value = 0.55
    b.inputs["Coat Weight"].default_value = 1.0
    return m
M_PAINTS = [paint_mat(h, k) for k, h in enumerate(CAR_PAL)]
M_CARGL = mat("carglass", "#0a0d11", 0.04, 0.5)
def car(seed):
    r = random.Random(seed); mb = MB(); suv = seed % 3 == 2
    L, Wd = (4.8, 1.95) if suv else (4.65, 1.82); hb = 1.12 if suv else 0.92; ht = hb + (0.66 if suv else 0.5)
    body = rrect(L, Wd, 0.4, 3)
    loft(mb, body, [(0.3, 0.97, 0.92, 0, 0), (0.55, 1.0, 1.0, 0, 0), (hb, 0.985, 0.96, 0, 0)], True, cap_mi=0)
    cab = rrect(L * (0.56 if suv else 0.5), Wd * 0.88, 0.3, 3); oc = -0.25 if suv else -0.15
    loft(mb, cab, [(hb, 1.1, 1.0, 0, 1, oc + 0.15, 0), (ht - 0.06, 0.94 if suv else 0.8, 0.88, 0, 1, oc - 0.1, 0), (ht, 0.9 if suv else 0.76, 0.85, 0, 0, oc - 0.1, 0)], True, cap_mi=0)
    for xw in (L * 0.31, -L * 0.31):
        for s_ in (-1, 1): mb.box(xw - 0.34, xw + 0.34, s_ * Wd / 2 - 0.24, s_ * Wd / 2 + 0.02, 0.0, 0.68, 4)
    for yy in (-0.62, 0.45):
        mb.box(L / 2 - 0.05, L / 2 + 0.03, yy, yy + 0.17, 0.66, 0.78, 2); mb.box(-L / 2 - 0.03, -L / 2 + 0.05, yy, yy + 0.17, 0.72, 0.84, 3)
    coll = bpy.data.collections.new("car%d" % seed)
    mb.obj("car%d" % seed, [M_PAINTS[seed % len(M_PAINTS)], M_CARGL, M_HEAD, M_TAIL, M_TYRE], coll)
    return coll
CARS = [car(s) for s in range(len(CAR_PAL))]
cr = random.Random(5)
for (y, dirx, v) in ((21.5, 1, 15.0), (25.3, 1, 13.0), (32.2, -1, 14.0), (36.0, -1, 16.0)):
    D = v * 10
    for slot in range(2):
        mover(cr.choice(CARS), (0.0, y), (dirx, 0.0), D, range(-int(400 / D) - 1, int(1900 / D) + 2), ZT, cr.uniform(0, D))

# ------------------------------------------------------------------ sky: blue hour (deep blue zenith, lavender low sky, a thin warm afterglow
# behind the city, a faint amber light dome over the city), sparse thin cloud
SUN_AZ = math.radians(15.0); SUN = (math.sin(SUN_AZ), math.cos(SUN_AZ))
wd = bpy.data.worlds.new("sky"); sc.world = wd; wd.use_nodes = True; g = G(wd.node_tree)
d = g.v('NORMALIZE', g.node("ShaderNodeTexCoord").outputs["Generated"]); dx, dy, dz = g.sep(d)
lxy = g.m('MAXIMUM', g.m('SQRT', g.m('SUBTRACT', 1.0, g.m('MULTIPLY', dz, dz))), 1e-4)
cosaz = g.m('DIVIDE', g.m('ADD', g.m('MULTIPLY', dx, SUN[0]), g.m('MULTIPLY', dy, SUN[1])), lxy)
wsun = g.m('POWER', g.m('MULTIPLY_ADD', cosaz, 0.5, 0.5), 3.0)
t = g.m('MAXIMUM', dz, 0.0); tp = g.m('POWER', t, 0.55)
c_sun = g.ramp(tp, [(0.0, lin("#f2a072", 0.62)), (0.09, lin("#d99a8c", 0.34)), (0.2, lin("#9a90b8", 0.17)),
                    (0.4, lin("#5468aa", 0.095)), (0.7, lin("#2c4486", 0.058)), (1.0, lin("#17275c", 0.042))])
c_anti = g.ramp(tp, [(0.0, lin("#9088ac", 0.24)), (0.12, lin("#6e76aa", 0.155)), (0.3, lin("#46589c", 0.092)),
                     (0.6, lin("#2a3e80", 0.056)), (1.0, lin("#17275c", 0.042))])
col = g.mix(wsun, c_anti, c_sun)
# city light dome: warm, low, over the azimuths where the city is
az_c = g.m('DIVIDE', g.m('ADD', g.m('MULTIPLY', dx, math.sin(YAW)), g.m('MULTIPLY', dy, math.cos(YAW))), lxy)
dome = g.m('MULTIPLY', g.mapr(az_c, 0.2, 0.9, 0.0, 1.0), g.m('EXPONENT', g.m('DIVIDE', t, -0.045)))
col = g.v('ADD', col, g.v('SCALE', lin("#d49870", 0.07), scale=dome))
inv = g.m('DIVIDE', 1.0, g.m('ADD', t, 0.07))
cp = g.xyz(g.m('MULTIPLY', g.m('MULTIPLY', dx, inv), 0.7), g.m('MULTIPLY', g.m('MULTIPLY', dy, inv), 1.3), 0.0)
cn = g.noise(cp, scale=1.4, detail=3, rough=0.6, dims='3D')
cmask = g.m('MULTIPLY', g.mapr(cn, 0.58, 0.8, 0.0, 1.0), g.m('MULTIPLY', g.mapr(t, 0.02, 0.07, 0, 1), g.mapr(t, 0.2, 0.42, 1, 0)))
ccol = g.mix(wsun, lin("#4c4a70", 0.08), lin("#e8a28c", 0.42))
col = g.mix(g.m('MULTIPLY', cmask, 0.1), col, ccol)
below = g.mapr(dz, -0.08, 0.0, 0.25, 1.0)
bg = wd.node_tree.nodes["Background"]; g.set(bg.inputs[0], g.v('SCALE', col, scale=below)); bg.inputs[1].default_value = 1.5

for m in list(bpy.data.materials):
    if not m.get("nofog"): fogwrap(m)
# speed: emissive surfaces (windows, lamps, crowns, haze, far city) are seen directly, never sampled as lights
for m in bpy.data.materials: m.cycles.emission_sampling = 'NONE'

# ------------------------------------------------------------------ camera: drone hovering low over the water, 24 mm, one slow ellipse per clip
cam = bpy.data.cameras.new("cam"); cam.lens = 24; cam.sensor_width = 36; cam.clip_start = 1.0; cam.clip_end = 20000
cam.dof.use_dof = True; cam.dof.focus_distance = 600.0; cam.dof.aperture_fstop = 2.8; cam.dof.aperture_blades = 7
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
tgt = bpy.data.objects.new("target", None); sc.collection.objects.link(tgt)
FWD = (math.sin(YAW), math.cos(YAW)); RGT = (math.cos(YAW), -math.sin(YAW))
def cam_pos(t):
    th = TAU * t; a, b_ = 20.0 * math.sin(th), -7.0 * math.cos(th)
    return (C0[0] + RGT[0] * a + FWD[0] * b_, C0[1] + RGT[1] * a + FWD[1] * b_, C0[2] + 2.0 * math.sin(th + 0.7))
def tgt_pos(t):
    th = TAU * t; a = 9.0 * math.sin(th + 0.4); D = 1000.0
    return (C0[0] + FWD[0] * D + RGT[0] * a, C0[1] + FWD[1] * D + RGT[1] * a, C0[2] + 52.0)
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
cy.max_bounces = 1; cy.diffuse_bounces = 0; cy.glossy_bounces = 1; cy.transmission_bounces = 0; cy.volume_bounces = 0
cy.transparent_max_bounces = 2; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0; cy.blur_glossy = 1.0; cy.seed = A.seed
try: cy.use_light_tree = True
except Exception: pass
sc.render.use_persistent_data = True
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Base Contrast', 'Base Contrast', 'None'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.view_settings.exposure = 0.85

def set_time(f):
    t = (f - 1) / NF
    for n, fn in TIMED: n.outputs[0].default_value = fn(t)

def post(path, f):
    """lens and sensor: gentle vignette, faint lateral chromatic aberration, glow of practicals in the humid air
    (three scales, the widest is the haze), fine luminance grain (seeded per frame -> deterministic)"""
    from PIL import Image
    im = np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255.0
    h, w, _ = im.shape; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy_ = (w - 1) / 2, (h - 1) / 2; rx, ry = (xx - cx) / cx, (yy - cy_) / cy_
    r2 = (rx * rx * (w / h) ** 2 + ry * ry) / ((w / h) ** 2 + 1)
    out = im.copy()
    for ch, k in ((0, 1.0 + 0.0005), (2, 1.0 - 0.0005)):
        out[..., ch] = bilinear(im[..., ch], cy_ + (yy - cy_) / k, cx + (xx - cx) / k)
    lum = out @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    hi = np.clip(lum - 0.5, 0, None)[..., None] * out
    sig = 2.0 * w / 1920; hs = hi[::2, ::2]
    hal = np.stack([0.9 * gblur(hs[..., c], sig) + 0.8 * gblur(hs[..., c], sig * 5) + 0.7 * gblur(hs[..., c], sig * 18) for c in range(3)], -1)
    hal = np.repeat(np.repeat(hal, 2, 0), 2, 1)[:h, :w]
    out = out + hal * np.array([0.95, 0.80, 0.68], np.float32)
    out *= (1.0 - 0.22 * r2 ** 1.3)[..., None]
    rs = np.random.RandomState(1000 + f)
    gr = gblur(rs.randn(h, w).astype(np.float32), 0.6) * 0.010
    out = out + gr[..., None] * (0.6 + 0.8 * np.sqrt(np.clip(1.0 - lum, 0, 1)))[..., None] * 0.9
    Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path)

if A.dry or A.layout:
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    def pj(p): v = world_to_camera_view(sc, co, Vector(p)); return (round(v.x, 3), round(v.y, 3))
    for f in (1, 75, 150, 225, 300):
        sc.frame_set(f)
        print("f%d cam %s hero top %s shore L %s shore R %s pier %s laneA %s laneB %s" % (f, tuple(round(c, 1) for c in co.matrix_world.translation),
              pj((hx, hy, ZT + 450)), pj((0, 0, ZT)), pj((1500, 0, ZT)), pj((PIER_X, -PIER_L, 1.5)), pj((300, LANE_A["y"], 0)), pj((300, LANE_B["y"], 0))))
    if A.layout:
        from PIL import Image, ImageDraw
        sc.frame_set(A.start); dg = bpy.context.evaluated_depsgraph_get(); cl = co.matrix_world.translation
        im = Image.new("RGB", (W, H), (40, 50, 100)); dr = ImageDraw.Draw(im); polys = []
        def hull(pts):
            pts = sorted(set(pts))
            if len(pts) < 3: return pts
            def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
            lo, up = [], []
            for p in pts:
                while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
                lo.append(p)
            for p in reversed(pts):
                while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
                up.append(p)
            return lo[:-1] + up[:-1]
        for oi in dg.object_instances:
            ob = oi.object
            if ob.type != 'MESH' or ob.name.startswith(("land", "water", "far_", "wake", "crane", "aviation", "lamphead", "poles")): continue
            M = oi.matrix_world; cs = [M @ Vector(c) for c in ob.bound_box]
            pv = [world_to_camera_view(sc, co, c) for c in cs]
            if min(p.z for p in pv) < 1: continue
            pts = [(p.x * W, (1 - p.y) * H) for p in pv]
            if max(p[0] for p in pts) < 0 or min(p[0] for p in pts) > W: continue
            ctr = sum(cs, Vector()) / 8; nm = ob.name
            colr = (90, 110, 160) if nm.startswith("t") else (200, 170, 120) if nm.startswith(("souk", "mosque", "barjeel")) else \
                   (150, 150, 140) if nm.startswith(("mid", "var", "frame")) else (60, 120, 60) if nm.startswith("palm") else (230, 230, 230)
            polys.append(((ctr - cl).length, hull(pts), colr))
        sky_line = [(world_to_camera_view(sc, co, Vector((x, 0, 0))).x * W, (1 - world_to_camera_view(sc, co, Vector((x, 0, 0))).y) * H) for x in range(-200, 4000, 40)]
        for dist_, pts, colr in sorted(polys, key=lambda q: -q[0]):
            if len(pts) >= 3: dr.polygon(pts, fill=colr, outline=(0, 0, 0))
        dr.line(sky_line, fill=(255, 80, 80), width=2)
        for y in (LANE_A["y"], LANE_B["y"]):
            dr.line([(world_to_camera_view(sc, co, Vector((x, y, 0))).x * W, (1 - world_to_camera_view(sc, co, Vector((x, y, 0))).y) * H) for x in range(-200, 2000, 40)], fill=(80, 200, 255), width=1)
        mg = 0.08; dr.rectangle([W * mg, H * mg, W * (1 - mg), H * (1 - mg)], outline=(255, 255, 0))
        os.makedirs(A.out, exist_ok=True); im.save(os.path.join(A.out, "layout_%04d.png" % A.start)); print("layout written", flush=True)
    raise SystemExit

_ph = {"last": None, "t": time.time()}
def _stats(_s):
    st = str(_s); key = next((k for k in ("Synchroniz", "Building", "Loading", "Updating", "Sample", "Denois", "Finished") if k in st), None)
    if key and key != _ph["last"]:
        now = time.time(); print("  phase %-10s +%.1f s  (%s)" % (key, now - _ph["t"], st[:90].replace("\n", " ")), flush=True); _ph["last"] = key; _ph["t"] = now
bpy.app.handlers.render_stats.append(_stats)
os.makedirs(A.out, exist_ok=True)
FR = [int(x) for x in A.frames.split(',')] if A.frames else range(A.start, A.end + 1)
for f in FR:
    set_time(f); sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True); dt = time.time() - t0
    if not A.no_post: post(sc.render.filepath, f)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, dt, W, H, A.samples), flush=True)
