"""sovereign-data-vault: walking through an in-country data vault, path-traced in Blender Cycles. Built from nothing.

  python3 scene.py --out DIR --start N --end M --res WxH --samples S [--preview]
Frames are 1-based; the clip is frames 1..300 (30 fps, 10 s). Run every render through the shared lock:
  flock /home/user/broll3d/cycles.lock python3 scene.py ...

What is seen: a board-formed concrete vault. A cage hall (server racks behind welded steel mesh, cool cyan light) ends in
a massive sliding blast door under amber threshold lights; as the camera walks forward the door leaves slowly part,
amber light spills out of the mantrap behind it (blank card readers, a second mesh gate) and the camera passes
through into the next cage hall, where the next blast door waits, closed.

Seamless loop: the vault is a chain of identical modules (blast wall + mantrap + gate + cage hall) of length L. The
camera walks exactly L from frame 1 to frame 301. Every door's opening is a function of its distance to the camera
only, so the next door at frame 301 is exactly where the previous one was at frame 1: frame 301 == frame 1. Door
motion is keyed on every frame (and frames 0 and 302) so motion blur matches at the loop point too.

Colour is light, not paint: amber bulkheads and a warm mantrap, cyan-tinted cage luminaires, cyan/azure server LEDs,
one rack with gold LEDs, a violet ambient in the haze. Surfaces are concrete, painted steel and galvanised mesh.
"""
import argparse, math, os, random, time
import bpy

ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "render")); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--build-only", action="store_true")
A = ap.parse_args()
if A.preview: A.res, A.samples = "640x360", 12
W, H = (int(v) for v in A.res.split("x"))
try: print("CPU:", [l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")][0], os.cpu_count(), "threads")
except Exception: pass

FPS, NF = 30, 300
L = 13.0                         # module length (m): blast wall 0..1, mantrap 1..4, gate wall 4..4.3, cage hall 4.3..13
KS = range(-1, 2)                # modules built (the camera never sees past a closed door into the others)
HW = 3.2                         # hall half width
HH = 3.6                         # hall height
AW, AH = 1.3, 2.9                # door aperture half width / height
CAM0 = -9.0                      # camera y at frame 1 (door 0 is at y = 0)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = lin(emit); b.inputs["Emission Strength"].default_value = estr
    return m

# ---------------- node helpers ----------------
class NB:
    def __init__(s, nt): s.nt, s.N, s.L = nt, nt.nodes, nt.links
    def link(s, a, b): s.L.new(a, b)
    def math(s, op, a, b=None, clamp=False):
        n = s.N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: s.L.new(v, n.inputs[i])
        return n.outputs[0]
    def mr(s, v, a, b, c=0.0, d=1.0, smooth=False):
        n = s.N.new("ShaderNodeMapRange")
        if smooth: n.interpolation_type = 'SMOOTHSTEP'
        s.L.new(v, n.inputs[0]); n.inputs[1].default_value = a; n.inputs[2].default_value = b
        n.inputs[3].default_value = c; n.inputs[4].default_value = d; return n.outputs[0]
    def noise(s, vec, scale, detail=4.0, rough=0.55, dim='3D'):
        n = s.N.new("ShaderNodeTexNoise"); n.noise_dimensions = dim; n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail; n.inputs["Roughness"].default_value = rough
        if vec is not None: s.L.new(vec, n.inputs["Vector"])
        return n.outputs[0]
    def vor(s, vec, scale, rand=1.0, dim='2D', out="Distance"):
        n = s.N.new("ShaderNodeTexVoronoi"); n.voronoi_dimensions = dim; n.inputs["Scale"].default_value = scale
        n.inputs["Randomness"].default_value = rand; s.L.new(vec, n.inputs["Vector"]); return n.outputs[out]
    def comb(s, x, y, z=None):
        n = s.N.new("ShaderNodeCombineXYZ")
        for i, v in enumerate((x, y, z)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: s.L.new(v, n.inputs[i])
        return n.outputs[0]
    def sep(s, v):
        n = s.N.new("ShaderNodeSeparateXYZ"); s.L.new(v, n.inputs[0]); return n.outputs
    def mixc(s, f, a, b, blend='MIX'):
        n = s.N.new("ShaderNodeMix"); n.data_type = 'RGBA'; n.blend_type = blend
        if isinstance(f, (int, float)): n.inputs[0].default_value = f
        else: s.L.new(f, n.inputs[0])
        for i, v in ((6, a), (7, b)):
            if isinstance(v, (list, tuple)): n.inputs[i].default_value = v
            else: s.L.new(v, n.inputs[i])
        return n.outputs[2]
    def gray(s, v):
        n = s.N.new("ShaderNodeCombineColor"); [s.L.new(v, n.inputs[i]) for i in range(3)]; return n.outputs[0]
    def bump(s, h, strength, dist, normal=None):
        n = s.N.new("ShaderNodeBump"); n.inputs["Strength"].default_value = strength; n.inputs["Distance"].default_value = dist
        s.L.new(h, n.inputs["Height"])
        if normal is not None: s.L.new(normal, n.inputs["Normal"])
        return n.outputs[0]

def planar_uv(nb):
    """object-space planar coordinates that follow the face orientation: walls facing x use (y, z), walls facing y
    use (x, z), floors and ceilings use (x, y). Returns (u, v, is_horizontal)."""
    tc = nb.N.new("ShaderNodeTexCoord"); geo = nb.N.new("ShaderNodeNewGeometry")
    p = nb.sep(tc.outputs["Object"]); n = nb.sep(geo.outputs["Normal"])
    ax = nb.math('GREATER_THAN', nb.math('ABSOLUTE', n[0]), 0.5)
    az = nb.math('GREATER_THAN', nb.math('ABSOLUTE', n[2]), 0.5)
    u = nb.math('ADD', p[0], nb.math('MULTIPLY', ax, nb.math('SUBTRACT', p[1], p[0])))
    v = nb.math('ADD', p[2], nb.math('MULTIPLY', az, nb.math('SUBTRACT', p[1], p[2])))
    return u, v, az, p

def seam_dist(nb, x, period, offset=0.0):
    """distance (m) from x to the nearest multiple of period"""
    t = nb.math('FRACT', nb.math('ADD', nb.math('DIVIDE', x, period), 0.5 + offset))
    return nb.math('MULTIPLY', nb.math('ABSOLUTE', nb.math('SUBTRACT', t, 0.5)), period)

def camera_only_detail(m, base, rough):
    """speed: the full procedural shader only for camera rays (and rays continuing through the cut-out mesh);
    bounce and reflection rays see a plain BSDF of the same average colour. Cycles skips the unused branch."""
    nb = NB(m.node_tree); out = nb.N["Material Output"]; full = nb.N["Principled BSDF"]
    simple = nb.N.new("ShaderNodeBsdfPrincipled"); simple.inputs["Base Color"].default_value = lin(base)
    simple.inputs["Roughness"].default_value = rough
    lp = nb.N.new("ShaderNodeLightPath"); mx = nb.N.new("ShaderNodeMixShader")
    nb.link(lp.outputs["Is Camera Ray"], mx.inputs[0]); nb.link(simple.outputs[0], mx.inputs[1]); nb.link(full.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs["Surface"])

def concrete(name, base="#8b8880", floor=False):
    """cast-in-place concrete: plywood formwork panels (seams with lips, per-panel tone, faint wood grain), snap-tie
    holes, bug holes, rust/water streaks running down from the ties, rising damp at the foot of the walls, mottling.
    floor=True: power-trowelled and sealed slab with saw-cut joints, aggregate speckle, scuffs and damp patches."""
    m = mat(name, base, 0.8); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]
    u, v, az, p = planar_uv(nb)
    uv = nb.comb(u, v, 0.0)
    mott = nb.noise(uv, 1.3, 3, 0.6, '2D'); mott2 = nb.noise(uv, 9.0, 2, 0.6, '2D')
    pores = nb.mr(nb.vor(uv, 90.0, 1.0), 0.04, 0.10, 1.0, 0.0)            # bug holes (1 inside)
    fine = nb.noise(uv, 260.0, 1, 0.5, '2D')
    if not floor:
        su = seam_dist(nb, u, 1.2); sv = seam_dist(nb, v, 0.6 * 4)
        seam = nb.math('MAXIMUM', nb.mr(su, 0.0012, 0.004, 1.0, 0.0), nb.mr(sv, 0.0012, 0.004, 1.0, 0.0))
        lip = nb.math('MAXIMUM', nb.mr(su, 0.004, 0.02, 1.0, 0.0, True), nb.mr(sv, 0.004, 0.02, 1.0, 0.0, True))
        # per-panel tone: white noise of the panel cell
        cell = nb.comb(nb.math('FLOOR', nb.math('DIVIDE', u, 1.2)), nb.math('FLOOR', nb.math('DIVIDE', v, 2.4)), 0.0)
        wn = nb.N.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = '3D'; nb.link(cell, wn.inputs["Vector"])
        tone = nb.mr(wn.outputs[0], 0.0, 1.0, 0.9, 1.08)
        # snap-tie holes on a 0.6 m grid
        td = nb.vor(uv, 1.0 / 0.6, 0.0)
        hole = nb.mr(td, 0.016, 0.022, 1.0, 0.0)
        ring = nb.math('SUBTRACT', nb.mr(td, 0.02, 0.05, 1.0, 0.0), hole)
        # streaks: vertical noise stretched along v, strongest just below the ties, fading with patchy noise
        sx = nb.comb(nb.math('MULTIPLY', u, 7.0), nb.math('MULTIPLY', v, 0.35), 3.7)
        streak = nb.mr(nb.noise(sx, 1.0, 3, 0.6, '2D'), 0.52, 0.68, 0.0, 1.0)
        patch = nb.mr(nb.noise(uv, 0.45, 2, 0.5, '2D'), 0.4, 0.65, 0.0, 1.0)
        streak = nb.math('MULTIPLY', streak, patch)
        # tie-hole rust tails: thin vertical runs under every tie
        tu = seam_dist(nb, u, 0.6, 0.5)
        tv = nb.math('FRACT', nb.math('DIVIDE', nb.math('SUBTRACT', v, 0.3), 0.6))   # 0 at tie, rises upward
        tail = nb.math('MULTIPLY', nb.mr(tu, 0.004, 0.012, 1.0, 0.0), nb.mr(tv, 0.55, 0.98, 0.0, 1.0))
        tail = nb.math('MULTIPLY', tail, nb.mr(nb.noise(nb.comb(u, nb.math('MULTIPLY', v, 6.0), 1.0), 3.0, 1, 0.5, '2D'), 0.35, 0.7, 0.0, 1.0))
        # rising damp at the base of walls (not on ceilings)
        dline = nb.math('ADD', 0.28, nb.math('MULTIPLY', nb.noise(nb.comb(nb.math('MULTIPLY', u, 2.0), 0.0, 0.0), 1.0, 2, 0.5, '2D'), 0.35))
        damp = nb.math('MULTIPLY', nb.mr(nb.math('SUBTRACT', v, dline), -0.05, 0.05, 1.0, 0.0, True), nb.math('SUBTRACT', 1.0, az))
        val = nb.math('MULTIPLY', tone, nb.mr(mott, 0.3, 0.7, 0.86, 1.1))
        val = nb.math('MULTIPLY', val, nb.mr(mott2, 0.3, 0.7, 0.94, 1.05))
        val = nb.math('MULTIPLY', val, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', streak, 0.32)))
        val = nb.math('MULTIPLY', val, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', damp, 0.3)))
        val = nb.math('MULTIPLY', val, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', seam, 0.35)))
        val = nb.math('MULTIPLY', val, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', hole, 0.75)))
        val = nb.math('MULTIPLY', val, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', ring, 0.12)))
        val = nb.math('MULTIPLY', val, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', pores, 0.5)))
        col = nb.mixc(1.0, lin(base), nb.gray(val), 'MULTIPLY')
        col = nb.mixc(nb.math('MULTIPLY', tail, 0.55), col, lin("#5a4532"))           # rust tails
        col = nb.mixc(nb.math('MULTIPLY', streak, 0.25), col, lin("#5b5a55"))
        nb.link(col, b.inputs["Base Color"])
        rough = nb.math('SUBTRACT', nb.mr(mott2, 0.3, 0.7, 0.72, 0.9), nb.math('MULTIPLY', streak, 0.12))
        nb.link(rough, b.inputs["Roughness"])
        grain = nb.N.new("ShaderNodeTexWave"); grain.wave_type = 'BANDS'; grain.bands_direction = 'Y'
        grain.inputs["Scale"].default_value = 3.0; grain.inputs["Distortion"].default_value = 9.0; grain.inputs["Detail"].default_value = 1
        nb.link(nb.comb(nb.math('MULTIPLY', u, 0.25), nb.math('MULTIPLY', v, 6.0), 0.0), grain.inputs["Vector"])
        h = nb.math('MULTIPLY', fine, 0.35)
        h = nb.math('ADD', h, nb.math('MULTIPLY', grain.outputs[1], 0.12))
        h = nb.math('ADD', h, nb.math('MULTIPLY', lip, 0.5))
        h = nb.math('SUBTRACT', h, nb.math('MULTIPLY', seam, 0.6))
        h = nb.math('SUBTRACT', h, nb.math('MULTIPLY', hole, 1.6))
        h = nb.math('SUBTRACT', h, nb.math('MULTIPLY', pores, 0.8))
        nb.link(nb.bump(h, 0.55, 0.004), b.inputs["Normal"])
    else:
        # saw-cut joints every L/4 across and along the aisle edges
        jy = seam_dist(nb, p[1], L / 4.0); jx = seam_dist(nb, nb.math('ADD', p[0], 1.5), 3.0)
        joint = nb.math('MAXIMUM', nb.mr(jy, 0.002, 0.0045, 1.0, 0.0), nb.mr(jx, 0.002, 0.0045, 1.0, 0.0))
        spk = nb.mr(nb.vor(uv, 160.0, 1.0, out="Distance"), 0.08, 0.16, 1.0, 0.0)
        wet = nb.mr(nb.noise(uv, 0.6, 3, 0.62, '2D'), 0.55, 0.66, 0.0, 1.0)            # damp / cleaned patches
        scuff = nb.mr(nb.noise(nb.comb(nb.math('MULTIPLY', p[0], 0.8), nb.math('MULTIPLY', p[1], 5.0), 2.0), 2.0, 3, 0.6, '2D'), 0.55, 0.7, 0.0, 1.0)
        val = nb.mr(mott, 0.3, 0.7, 0.82, 1.12)
        val = nb.math('MULTIPLY', val, nb.mr(mott2, 0.3, 0.7, 0.93, 1.06))
        val = nb.math('MULTIPLY', val, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', wet, 0.22)))
        val = nb.math('MULTIPLY', val, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', scuff, 0.18)))
        val = nb.math('MULTIPLY', val, nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', joint, 0.8)))
        val = nb.math('MULTIPLY', val, nb.math('ADD', 1.0, nb.math('MULTIPLY', spk, 0.25)))
        col = nb.mixc(1.0, lin(base), nb.gray(val), 'MULTIPLY'); nb.link(col, b.inputs["Base Color"])
        rough = nb.mr(nb.noise(uv, 3.0, 2, 0.6, '2D'), 0.3, 0.7, 0.2, 0.42)
        rough = nb.math('SUBTRACT', rough, nb.math('MULTIPLY', wet, 0.12))
        rough = nb.math('ADD', rough, nb.math('MULTIPLY', scuff, 0.15))
        rough = nb.math('ADD', rough, nb.math('MULTIPLY', joint, 0.4))
        nb.link(rough, b.inputs["Roughness"])
        h = nb.math('SUBTRACT', nb.math('MULTIPLY', fine, 0.15), nb.math('MULTIPLY', joint, 1.0))
        h = nb.math('SUBTRACT', h, nb.math('MULTIPLY', pores, 0.3))
        nb.link(nb.bump(h, 0.35, 0.003), b.inputs["Normal"])
    camera_only_detail(m, base, 0.35 if floor else 0.8)
    return m

def painted_steel(name, col, rough=(0.38, 0.62), scale=6.0, scratches=True, grime=False):
    """painted steel: roughness smudges, fine orange peel, light scratches that show bare metal"""
    m = mat(name, col, 0.5, 0.0); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]
    tc = nb.N.new("ShaderNodeTexCoord"); o = tc.outputs["Object"]
    sm = nb.noise(o, scale, 3, 0.65); nb.link(nb.mr(sm, 0.35, 0.7, rough[0], rough[1]), b.inputs["Roughness"])
    peel = nb.noise(o, 400.0, 2, 0.5); h = nb.math('MULTIPLY', peel, 0.2)
    col_out = nb.mixc(nb.mr(sm, 0.3, 0.7, 0.0, 0.25), lin(col), lin("#2a2a2c"))
    if scratches:
        sp = nb.sep(o)
        sv = nb.comb(nb.math('MULTIPLY', sp[0], 40.0), sp[1], nb.math('MULTIPLY', sp[2], 2.0))
        sc_ = nb.mr(nb.noise(sv, 6.0, 2, 0.5), 0.70, 0.74, 0.0, 1.0)
        sc_ = nb.math('MULTIPLY', sc_, nb.mr(nb.noise(o, 2.0, 2), 0.5, 0.62, 0.0, 1.0))
        col_out = nb.mixc(sc_, col_out, lin("#9a9a9e"))
        met = nb.math('MULTIPLY', sc_, 0.9); nb.link(met, b.inputs["Metallic"])
        h = nb.math('SUBTRACT', h, nb.math('MULTIPLY', sc_, 0.3))
    if grime:   # heavy door: dirt kicked up the lower third, run-down streaks, a lighter worn band at hand height
        sp = nb.sep(o)
        low = nb.math('MULTIPLY', nb.mr(sp[2], 0.0, 0.9, 1.0, 0.0, True), nb.mr(nb.noise(o, 3.0, 3, 0.6, '3D'), 0.3, 0.7, 0.4, 1.0))
        run = nb.mr(nb.noise(nb.comb(nb.math('MULTIPLY', sp[0], 14.0), nb.math('MULTIPLY', sp[2], 0.6), 0.0), 1.0, 3, 0.6, '2D'), 0.55, 0.75, 0.0, 0.6)
        dirt = nb.math('MAXIMUM', low, run)
        col_out = nb.mixc(nb.math('MULTIPLY', dirt, 0.7), col_out, lin("#2b2620"))
        hand = nb.math('MULTIPLY', nb.mr(nb.math('ABSOLUTE', nb.math('SUBTRACT', sp[2], 1.25)), 0.1, 0.35, 1.0, 0.0, True),
                       nb.mr(nb.math('ABSOLUTE', sp[0]), 0.0, 0.5, 1.0, 0.0, True))
        col_out = nb.mixc(nb.math('MULTIPLY', hand, 0.35), col_out, lin("#6b7078"))
        nb.link(nb.math('ADD', nb.mr(sm, 0.35, 0.7, rough[0], rough[1]), nb.math('MULTIPLY', dirt, 0.25)), b.inputs["Roughness"])
    nb.link(col_out, b.inputs["Base Color"])
    nb.link(nb.bump(h, 0.25, 0.0008), b.inputs["Normal"])
    camera_only_detail(m, col, sum(rough) / 2)
    return m

def galv(name, rough=0.42):
    """galvanised / zinc-plated steel: spangle mottling"""
    m = mat(name, "#9ea2a6", rough, 1.0); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]
    tc = nb.N.new("ShaderNodeTexCoord"); o = tc.outputs["Object"]
    sp = nb.vor(o, 30.0, 1.0, '3D', "Color")
    bw = nb.N.new("ShaderNodeRGBToBW"); nb.link(sp, bw.inputs[0])
    nb.link(nb.mr(bw.outputs[0], 0.0, 1.0, rough - 0.12, rough + 0.15), b.inputs["Roughness"])
    nb.link(nb.mixc(nb.mr(nb.noise(o, 4.0, 4), 0.3, 0.7, 0.0, 1.0), lin("#a5a9ad"), lin("#7d8085")), b.inputs["Base Color"])
    return m

class MB:
    def __init__(s): s.v, s.f, s.mi = [], [], []
    def box(s, x0, x1, y0, y1, z0, z1, m=0):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1)); o = len(s.v)
        s.v += [(x0,y0,z0),(x1,y0,z0),(x1,y1,z0),(x0,y1,z0),(x0,y0,z1),(x1,y0,z1),(x1,y1,z1),(x0,y1,z1)]
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            s.f.append(tuple(o + i for i in f)); s.mi.append(m)
    def quad(s, pts, m=0):
        o = len(s.v); s.v += pts; s.f.append(tuple(range(o, o + len(pts)))); s.mi.append(m)
    def cyl(s, cx, cy, z0, z1, r, n=16, m=0, axis='z'):
        o = len(s.v)
        for z in (z0, z1):
            for i in range(n):
                a = 2 * math.pi * i / n; c, d = r * math.cos(a), r * math.sin(a)
                s.v.append({'z': (cx + c, cy + d, z), 'y': (cx + c, z, cy + d), 'x': (z, cx + c, cy + d)}[axis])
        for i in range(n):
            j = (i + 1) % n; s.f.append((o + i, o + j, o + n + j, o + n + i)); s.mi.append(m)
        s.f.append(tuple(o + i for i in reversed(range(n)))); s.mi.append(m)
        s.f.append(tuple(o + n + i for i in range(n))); s.mi.append(m)
    def dome(s, cx, cy, cz, r, n=16, rings=6, m=0):
        o = len(s.v)
        for k in range(rings + 1):
            t = (math.pi / 2) * k / rings
            for i in range(n):
                a = 2 * math.pi * i / n
                s.v.append((cx + r * math.cos(t) * math.cos(a), cy + r * math.cos(t) * math.sin(a), cz - r * math.sin(t)))
        for k in range(rings):
            for i in range(n):
                j = (i + 1) % n; s.f.append((o + k*n + i, o + (k+1)*n + i, o + (k+1)*n + j, o + k*n + j)); s.mi.append(m)
    def obj(s, name, mats, coll=None, bevel=0.0, smooth=False, seg=2):
        me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.update()
        for m in mats: me.materials.append(m)
        for p, i in zip(me.polygons, s.mi): p.material_index = i
        o = bpy.data.objects.new(name, me); (coll or sc.collection).objects.link(o)
        if bevel:
            md = o.modifiers.new("bv", 'BEVEL'); md.width = bevel; md.segments = seg; md.limit_method = 'ANGLE'; md.harden_normals = True
        if bevel or smooth:
            for p in me.polygons: p.use_smooth = True
        return o

def wire_grid(mb, plane, at, a0, a1, z0, z1, pitch=0.05, w=0.0045, m=0):
    """welded wire mesh as real geometry (thin square wires): verticals on one side of the plane, horizontals
    on the other, welded where they cross. Rays simply miss the gaps, so it costs far less than a cut-out shader."""
    a0, a1 = sorted((a0, a1)); h = w / 2
    def bx(aa0, aa1, n0, n1, zz0, zz1):
        if plane == "YZ": mb.box(at + n0, at + n1, aa0, aa1, zz0, zz1, m)
        else: mb.box(aa0, aa1, at + n0, at + n1, zz0, zz1, m)
    k = 1
    while a0 + k * pitch < a1 - 0.01:
        a = a0 + k * pitch; bx(a - h, a + h, -w, 0.0, z0, z1); k += 1
    k = 1
    while z0 + k * pitch < z1 - 0.01:
        z = z0 + k * pitch; bx(a0, a1, 0.0, w, z - h, z + h); k += 1

def light(coll, kind, loc, energy, col, size=(0.1, 0.1), rot=(0, 0, 0), spot=None, shadow_soft=None):
    l = bpy.data.lights.new("l", kind); l.energy = energy; l.color = col[:3]
    if kind == 'AREA': l.shape = 'RECTANGLE'; l.size, l.size_y = size
    if kind in ('POINT', 'SPOT'): l.shadow_soft_size = shadow_soft if shadow_soft is not None else size[0]
    if kind == 'SPOT': l.spot_size, l.spot_blend = spot
    o = bpy.data.objects.new("l", l); coll.objects.link(o); o.location = loc; o.rotation_euler = rot
    return o

def instance(coll, loc, rot=(0, 0, 0), parent_coll=None):
    e = bpy.data.objects.new("i", None); e.instance_type = 'COLLECTION'; e.instance_collection = coll
    e.location = loc; e.rotation_euler = rot; (parent_coll or sc.collection).objects.link(e); return e

def blackbody(k):
    """approximate sRGB-linear colour of a black body (for warm white fixtures)"""
    t = k / 100.0
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * math.log(t) - 161.1 if t <= 66 else 288.1 * (t - 60) ** -0.0755
    bl = 255 if t >= 66 else (0 if t <= 19 else 138.5 * math.log(t - 10) - 305.0)
    return lin("#%02x%02x%02x" % tuple(int(max(0, min(255, c))) for c in (r, g, bl)))

# ---------------- materials ----------------

# ---------------- concrete walls from a texture generated here with numpy (cheaper to render than a noise stack) --------
import numpy as np
TILE = 4.8                     # metres covered by one texture tile (4 x 2 formwork panels of 1.2 x 2.4 m)
def _vnoise(n, cu, cv, rng):
    """tileable value noise, cu x cv cells over an n x n tile, smoothstep interpolation"""
    g = rng.random_sample((cv, cu))
    def axis(c):
        x = np.arange(n) * c / n; i0 = np.floor(x).astype(int); f = x - i0; f = f * f * (3 - 2 * f)
        return i0 % c, (i0 + 1) % c, f
    a0, a1, fu = axis(cu); b0, b1, fv = axis(cv)
    top = g[b0][:, a0] * (1 - fu) + g[b0][:, a1] * fu
    bot = g[b1][:, a0] * (1 - fu) + g[b1][:, a1] * fu
    return top * (1 - fv)[:, None] + bot * fv[:, None]
def _fbm(n, cu, cv, octaves, rng, gain=0.5):
    acc = np.zeros((n, n)); amp = 1.0; tot = 0.0
    for o in range(octaves):
        acc += amp * _vnoise(n, cu * 2 ** o, cv * 2 ** o, rng); tot += amp; amp *= gain
    return acc / tot
def _ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def concrete_tile(n=2048, seed=7):
    """RGBA float tile: R = brightness multiplier, G = rust amount, B = height, A = roughness. Rows run up (v)."""
    rng = np.random.RandomState(seed); px = TILE / n
    u = (np.arange(n) + 0.5) * px; v = u.copy(); U, V = np.meshgrid(u, v)
    mott = _fbm(n, 6, 6, 4, rng); mott2 = _fbm(n, 40, 40, 3, rng); fine = _fbm(n, 512, 512, 2, rng)
    su = np.abs((U / 1.2 + 0.5) % 1 - 0.5) * 1.2; sv = np.abs((V / 2.4 + 0.5) % 1 - 0.5) * 2.4
    seam = np.maximum(1 - _ramp(su, 0.0012, 0.004), 1 - _ramp(sv, 0.0012, 0.004))
    lip = np.maximum(1 - _ramp(su, 0.004, 0.02), 1 - _ramp(sv, 0.004, 0.02))
    tone = 0.9 + 0.18 * rng.random_sample((2, 4))[(V // 2.4).astype(int) % 2, (U // 1.2).astype(int) % 4]
    du = np.abs((U / 0.6) % 1 - 0.5) * 0.6; dv = np.abs((V / 0.6) % 1 - 0.5) * 0.6
    td = np.hypot(du, dv); hole = 1 - _ramp(td, 0.016, 0.022); ring = (1 - _ramp(td, 0.02, 0.05)) - hole
    streak = _ramp(_fbm(n, 34, 2, 3, rng), 0.52, 0.68) * _ramp(_fbm(n, 2, 2, 3, rng), 0.4, 0.65)
    tv = ((V - 0.3) / 0.6) % 1                                   # 0 at a tie, rising: tails run down from each tie
    tie_r = rng.random_sample((8, 8))[(V // 0.6).astype(int) % 8, (U // 0.6).astype(int) % 8]   # only some ties bleed
    tail = (1 - _ramp(du, 0.003, 0.022 + 0.01 * _fbm(n, 8, 40, 2, rng))) * _ramp(tv, 0.6, 0.97) * _ramp(tie_r, 0.6, 0.9)
    tail *= _ramp(_fbm(n, 10, 6, 3, rng), 0.3, 0.7)
    pores = (rng.random_sample((n, n)) > 0.9965).astype(float)
    pores = np.maximum(pores, np.roll(pores, 1, 0) * 0.6); pores = np.maximum(pores, np.roll(pores, 1, 1) * 0.6)
    grain = np.sin(V * 2 * np.pi * 6.0 + 9.0 * _fbm(n, 3, 24, 2, rng)) * 0.5 + 0.5
    val = tone * (0.86 + 0.24 * _ramp(mott, 0.3, 0.7)) * (0.94 + 0.11 * _ramp(mott2, 0.3, 0.7))
    val *= (1 - 0.32 * streak) * (1 - 0.35 * seam) * (1 - 0.75 * hole) * (1 - 0.12 * ring) * (1 - 0.5 * pores)
    h = 0.35 * fine + 0.10 * grain + 0.5 * lip - 0.6 * seam - 1.6 * hole - 0.8 * pores
    rough = 0.72 + 0.18 * _ramp(mott2, 0.3, 0.7) - 0.12 * streak
    img = np.dstack([val, np.clip(tail * 0.35 + streak * 0.08, 0, 1), (h + 2.0) / 3.0, rough]).astype(np.float32)
    im = bpy.data.images.new("concrete_tile", n, n, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'; im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(img.ravel()); im.pack()
    return im

def concrete_tex(name, base):
    """walls and ceilings: formwork tile texture + procedural rising damp and a large-scale break-up noise"""
    m = mat(name, base, 0.8); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]
    u, v, az, p = planar_uv(nb)
    tx = nb.N.new("ShaderNodeTexImage"); tx.image = CONCRETE_IMG; tx.interpolation = 'Linear'; tx.extension = 'REPEAT'
    nb.link(nb.comb(nb.math('DIVIDE', u, TILE), nb.math('DIVIDE', v, TILE), 0.0), tx.inputs["Vector"])
    sp = nb.N.new("ShaderNodeSeparateColor"); nb.link(tx.outputs["Color"], sp.inputs[0])
    big = nb.mr(nb.noise(nb.comb(nb.math('MULTIPLY', u, 0.37), nb.math('MULTIPLY', v, 0.37), 0.0), 1.0, 2, 0.5, '2D'), 0.3, 0.7, 0.9, 1.08)
    dline = nb.math('ADD', 0.28, nb.math('MULTIPLY', nb.noise(nb.comb(nb.math('MULTIPLY', u, 2.0), 0.0, 0.0), 1.0, 2, 0.5, '2D'), 0.35))
    damp = nb.math('MULTIPLY', nb.mr(nb.math('SUBTRACT', v, dline), -0.05, 0.05, 1.0, 0.0, True), nb.math('SUBTRACT', 1.0, az))
    val = nb.math('MULTIPLY', nb.math('MULTIPLY', sp.outputs[0], big), nb.math('SUBTRACT', 1.0, nb.math('MULTIPLY', damp, 0.3)))
    col = nb.mixc(1.0, lin(base), nb.gray(val), 'MULTIPLY')
    col = nb.mixc(sp.outputs[1], col, lin("#5a4532"))
    nb.link(col, b.inputs["Base Color"]); nb.link(tx.outputs["Alpha"], b.inputs["Roughness"])
    nb.link(nb.bump(sp.outputs[2], 0.5, 0.012), b.inputs["Normal"])
    camera_only_detail(m, base, 0.8)
    return m
CONCRETE_IMG = concrete_tile()

M_WALL = concrete_tex("concrete_wall", "#8d8a83")
M_FLOOR = concrete("concrete_floor", "#77746e", floor=True)
M_DOOR = painted_steel("door_paint", "#454a52", (0.34, 0.6), 4.0, grime=True)
M_DOOR2 = painted_steel("door_trim", "#2b2e34", (0.4, 0.65), 5.0, grime=True)
M_JAMB = painted_steel("jamb", "#4a4c50", (0.3, 0.55), 8.0)
M_STEEL = mat("steel", "#a4a7ab", 0.32, 1.0)
M_DARKSTEEL = painted_steel("darksteel", "#1c1d21", (0.45, 0.7), 8.0, False)
M_GALV = galv("galv")
M_WIRE = galv("wire", 0.4)
M_CHECKER = galv("checker", 0.35)
M_RUBBER = mat("rubber", "#141416", 0.85)
M_READER = mat("reader", "#0b0c0e", 0.25, 0.0, coat=0.6)
M_GLASS_DK = mat("glassdk", "#050506", 0.05, 0.0, coat=1.0)
M_AMBER_LENS = mat("amberlens", "#000000", 0.3, 0.0, "#F59E0B", 30.0)
M_WARM_LENS = mat("warmlens", "#000000", 0.4, 0.0, None)
M_WARM_LENS.node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = blackbody(3400)
M_WARM_LENS.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = 2.5
M_COOL_LENS = mat("coollens", "#000000", 0.4, 0.0, "#c9f4fb", 9.0)
M_CYAN_LENS = mat("cyanlens", "#000000", 0.4, 0.0, "#6fe2f3", 10.0)
M_LED_C = mat("ledc", "#000000", 0.4, 0, "#22D3EE", 60); M_LED_B = mat("ledb", "#000000", 0.4, 0, "#3B82F6", 60)
M_LED_A = mat("leda", "#000000", 0.4, 0, "#F59E0B", 50); M_LED_G = mat("ledg", "#000000", 0.4, 0, "#D9B13B", 40)
M_LED_W = mat("ledw", "#000000", 0.4, 0, "#e8f3ff", 25)
M_RACK = painted_steel("rack", "#151519", (0.45, 0.7), 10.0, False)
M_CABLE_B = mat("cable_b", "#1d3f9e", 0.5); M_CABLE_K = mat("cable_k", "#16171a", 0.55); M_CABLE_Y = mat("cable_y", "#b98a2a", 0.5)

def hole_mask(nb, scale, radius, a, c):
    """1 inside the holes of a regular round-hole grid (cell = 1/scale) in object space; pure math, no textures"""
    tc = nb.N.new("ShaderNodeTexCoord"); p = nb.sep(tc.outputs["Object"])
    da = nb.math('SUBTRACT', nb.math('FRACT', nb.math('MULTIPLY', p[a], scale)), 0.5)
    dc = nb.math('SUBTRACT', nb.math('FRACT', nb.math('MULTIPLY', p[c], scale)), 0.5)
    d = nb.math('SQRT', nb.math('ADD', nb.math('MULTIPLY', da, da), nb.math('MULTIPLY', dc, dc)))
    return nb.mr(d, radius + 0.03, radius - 0.03, 0.0, 1.0)

def perf_bezel(name, col, scale):
    m = mat(name, col, 0.4, 0.8); nb = NB(m.node_tree); b = nb.N["Principled BSDF"]
    hole = hole_mask(nb, scale, 0.33, 1, 2)
    nb.link(nb.mixc(hole, lin(col), (0.002, 0.002, 0.003, 1)), b.inputs["Base Color"])
    nb.link(nb.bump(nb.math('SUBTRACT', 1.0, hole), 0.8, 0.0015), b.inputs["Normal"])
    return m
M_BEZ = perf_bezel("bez", "#44474f", 240.0); M_BEZ2 = perf_bezel("bez2", "#1f2026", 320.0)

# ---------------- racks (prototype collections, front face at local x = 0 facing +x) ----------------
U = 0.0445
RACK_MATS = [M_RACK, M_BEZ, M_BEZ2, M_STEEL, M_LED_C, M_LED_B, M_LED_G, M_LED_W, M_CABLE_B, M_CABLE_K, M_CABLE_Y, M_GALV]
def make_rack(seed, gold=False):
    r = random.Random(seed); mb = MB(); D, Wd, Hh = 1.1, 0.6, 2.2
    mb.box(-D, -0.03, -Wd/2, Wd/2, 0, Hh, 0)
    mb.box(-0.03, 0.0, -Wd/2, -Wd/2 + 0.025, 0, Hh, 0); mb.box(-0.03, 0.0, Wd/2 - 0.025, Wd/2, 0, Hh, 0)
    mb.box(-0.03, 0.0, -Wd/2, Wd/2, Hh - 0.08, Hh, 0); mb.box(-0.03, 0.0, -Wd/2, Wd/2, 0, 0.09, 0)
    mb.box(-0.045, -0.02, -0.262, -0.245, 0.09, Hh - 0.08, 3); mb.box(-0.045, -0.02, 0.245, 0.262, 0.09, Hh - 0.08, 3)
    z = 0.10
    while z < Hh - 0.12:
        u = r.choice([1, 1, 2, 2, 2, 4]); h = u * U
        if z + h > Hh - 0.1: break
        if r.random() < 0.12: mb.box(-0.035, -0.022, -0.245, 0.245, z + 0.001, z + h - 0.001, 0)
        else:
            mb.box(-0.04, -0.012, -0.243, 0.243, z + 0.0015, z + h - 0.0015, 1 if r.random() < 0.6 else 2)
            mb.box(-0.012, 0.004, -0.243, -0.226, z + 0.004, z + h - 0.004, 3); mb.box(-0.012, 0.004, 0.226, 0.243, z + 0.004, z + h - 0.004, 3)
            for k in range(r.randint(1, 4)):
                y = -0.215 + k * 0.012
                if r.random() < 0.85:
                    mi = 6 if gold else (4 if r.random() < 0.6 else (5 if r.random() < 0.8 else 7))
                    mb.box(-0.012, -0.008, y, y + 0.004, z + h - 0.012, z + h - 0.009, mi)
            for k in range(r.randint(0, 3)):                 # patch cords to the side manager
                y = r.uniform(-0.05, 0.2); mi = r.choice([9, 9, 8, 10])
                mb.box(-0.006, -0.002, y, 0.27, z + h * 0.5 - 0.0015, z + h * 0.5 + 0.0015, mi)
        z += h
    mb.box(-0.03, 0.01, 0.262, 0.29, 0.1, Hh - 0.08, 0)
    for k in range(5): mb.box(-0.004, 0.0, 0.265 + k * 0.004, 0.268 + k * 0.004, 0.1, Hh - 0.1, [9, 8, 9, 10, 9][k])
    coll = bpy.data.collections.new("rack%d" % seed)
    mb.obj("rack%d" % seed, RACK_MATS, coll, bevel=0.0015, seg=1)
    return coll
RACKS = [make_rack(i) for i in range(5)]; RACK_GOLD = make_rack(77, gold=True)

# ---------------- the module (static parts, instanced along y) ----------------
MOD = bpy.data.collections.new("module")
mb = MB()   # concrete: 0 wall/ceiling, 1 floor
# blast wall y 0..1 with aperture
mb.box(-HW, -AW, 0.0, 1.0, 0.0, HH, 0); mb.box(AW, HW, 0.0, 1.0, 0.0, HH, 0); mb.box(-AW, AW, 0.0, 1.0, AH, HH, 0)
# mantrap y 1..4: side walls, ceiling
mb.box(-AW - 0.3, -AW, 1.0, 4.0, 0.0, 3.0, 0); mb.box(AW, AW + 0.3, 1.0, 4.0, 0.0, 3.0, 0); mb.box(-AW - 0.3, AW + 0.3, 1.0, 4.0, 3.0, 3.3, 0)
# gate wall y 4..4.3 with aperture
mb.box(-HW, -AW, 4.0, 4.3, 0.0, HH, 0); mb.box(AW, HW, 4.0, 4.3, 0.0, HH, 0); mb.box(-AW, AW, 4.0, 4.3, AH, HH, 0)
# cage hall y 4.3..L: side walls, ceiling, a downstand beam every 2.6 m
mb.box(-HW - 0.25, -HW, 4.3, L, 0.0, HH + 0.2, 0); mb.box(HW, HW + 0.25, 4.3, L, 0.0, HH + 0.2, 0)
mb.box(-HW - 0.25, HW + 0.25, 4.3, L, HH, HH + 0.3, 0)
for yb in (6.9, 9.5): mb.box(-HW, HW, yb - 0.2, yb + 0.2, HH - 0.45, HH, 0)
# floor (whole module)
mb.box(-HW - 0.25, HW + 0.25, 0.0, L, -0.25, 0.0, 1)
mb.obj("concrete", [M_WALL, M_FLOOR], MOD, bevel=0.012, seg=2)

# steel: jamb lining of both apertures, threshold plates, door track, floor guide
mb = MB()   # 0 jamb paint, 1 galv, 2 dark steel, 3 checker, 4 steel
for y0, y1 in ((0.0, 1.0), (4.0, 4.3)):
    mb.box(-AW - 0.02, -AW + 0.012, y0 - 0.02, y1 + 0.02, 0.0, AH + 0.012, 0); mb.box(AW - 0.012, AW + 0.02, y0 - 0.02, y1 + 0.02, 0.0, AH + 0.012, 0)
    mb.box(-AW - 0.02, AW + 0.02, y0 - 0.02, y1 + 0.02, AH - 0.012, AH + 0.02, 0)
mb.box(-AW, AW, -0.6, 1.05, -0.002, 0.006, 3)                               # checker plate threshold
mb.box(-HW + 0.05, HW - 0.05, -0.47, -0.43, 2.98, 3.24, 2)                   # door track beam (front web)
mb.box(-HW + 0.05, HW - 0.05, -0.47, 0.0, 3.20, 3.24, 2); mb.box(-HW + 0.05, HW - 0.05, -0.47, 0.0, 2.98, 3.01, 2)
for xb in (-2.9, -1.5, 1.5, 2.9): mb.box(xb - 0.06, xb + 0.06, -0.08, 0.0, 2.9, 3.3, 4)  # wall brackets
mb.box(-HW + 0.05, HW - 0.05, -0.42, -0.0, -0.002, 0.004, 4)                  # floor guide channel
mb.box(-HW + 0.05, HW - 0.05, -0.27, -0.24, 0.004, 0.025, 4)
mb.obj("doorsteel", [M_JAMB, M_GALV, M_DARKSTEEL, M_CHECKER, M_STEEL], MOD, bevel=0.003)

# amber threshold bulkheads above the blast door, on the hall side (guarded oval bulkheads)
mb = MB()
for xb in (-1.75, 1.75):                     # mounted on the front web of the track beam
    mb.box(xb - 0.16, xb + 0.16, -0.57, -0.47, 3.04, 3.22, 0); mb.box(xb - 0.13, xb + 0.13, -0.59, -0.57, 3.06, 3.20, 1)
    for k in range(4): mb.box(xb - 0.14 + k * 0.093, xb - 0.13 + k * 0.093, -0.605, -0.57, 3.05, 3.21, 0)
mb.obj("bulkheads", [M_DARKSTEEL, M_AMBER_LENS], MOD, bevel=0.004)
for xb in (-1.75, 1.75):
    # guarded bulkheads throw a cone down across the door leaves and the threshold, not into the hall
    light(MOD, 'SPOT', (xb, -0.62, 3.0), 220, lin("#F59E0B"), (0.06, 0.06), (math.radians(12), 0, 0), (math.radians(80), 0.6))

# card reader pedestal in front of the blast door and readers on mantrap walls (blank: no text, small status LED)
mb = MB()   # 0 darksteel, 1 reader body, 2 dark glass, 3 led amber, 4 led cyan, 5 galv
def reader_on_wall(x, y, z, side, led):
    t = 0.035 * side
    mb.box(x, x + t, y - 0.045, y + 0.045, z - 0.075, z + 0.075, 1)
    mb.box(x + t, x + t + 0.003 * side, y - 0.035, y + 0.035, z - 0.04, z + 0.055, 2)
    mb.box(x + t, x + t + 0.004 * side, y - 0.008, y + 0.008, z - 0.062, z - 0.054, led)
    mb.box(x, x + 0.025 * side, y - 0.012, y + 0.012, 0.02, z - 0.075, 5)          # conduit down to the floor
mb.box(1.72, 1.86, -1.02, -0.88, 0.0, 1.12, 0); mb.box(1.70, 1.88, -1.04, -0.86, 0.0, 0.02, 0)
mb.box(1.73, 1.85, -1.10, -1.02, 0.98, 1.18, 1); mb.box(1.745, 1.835, -1.103, -1.10, 1.0, 1.14, 2)
mb.box(1.78, 1.80, -1.106, -1.103, 0.99, 0.996, 3)
reader_on_wall(AW, 1.35, 1.15, -1, 3); reader_on_wall(-AW, 3.65, 1.15, 1, 4)
reader_on_wall(AW, 3.65, 1.15, -1, 4)
# CCTV dome in the mantrap ceiling, conduit runs along the hall walls
mb.cyl(0.0, 2.5, 2.97, 3.0, 0.09, 24, 0); mb.dome(0.0, 2.5, 2.97, 0.075, 24, 6, 2)
mb.obj("readers", [M_DARKSTEEL, M_READER, M_GLASS_DK, M_LED_A, M_LED_C, M_GALV], MOD, bevel=0.002)
mb = MB()
for side in (-1, 1):
    for zc in (3.0, 3.07, 3.14):
        o = len(mb.v); n = 10; r = 0.014; xc = side * (HW - 0.035)
        for y in (4.3, L):
            for i in range(n):
                a = 2 * math.pi * i / n; mb.v.append((xc + r * math.cos(a), y, zc + r * math.sin(a)))
        for i in range(n):
            j = (i + 1) % n; mb.f.append((o + i, o + j, o + n + j, o + n + i)); mb.mi.append(0)
    for y in [4.8 + 1.5 * i for i in range(6)]:
        mb.box(side * (HW - 0.06), side * HW, y, y + 0.03, 2.96, 3.18, 0)
mb.obj("conduits", [M_GALV], MOD, smooth=True)

# mantrap warm ceiling panel (amber-warm threshold light)
mb = MB()
for xl in (-0.42, 0.42):                       # recessed linear fittings: frame, opal lens set back, cross louvres
    mb.box(xl - 0.085, xl + 0.085, 1.58, 3.42, 2.988, 2.992, 0)                          # opal lens
    for side in (-1, 1): mb.box(xl + side * 0.085, xl + side * 0.11, 1.55, 3.45, 2.968, 3.0, 1)
    for y0 in (1.55, 3.42): mb.box(xl - 0.11, xl + 0.11, y0, y0 + 0.03, 2.968, 3.0, 1)
    for k in range(12): y = 1.66 + k * 0.15; mb.box(xl - 0.085, xl + 0.085, y, y + 0.006, 2.97, 2.988, 1)
mb.obj("mantrap_light", [M_WARM_LENS, M_DARKSTEEL], MOD)
for xl in (-0.42, 0.42):
    light(MOD, 'AREA', (xl, 2.5, 2.966), 38, blackbody(3400), (0.16, 1.8), (0, 0, 0))
light(MOD, 'AREA', (0, 2.5, 2.9), 12, lin("#F59E0B"), (1.6, 2.4), (0, 0, 0))

# cage hall: mesh fences, posts, rails; racks; trays; luminaires
mb = MB(); mm = MB()   # posts: 0 galv ; mesh panels in mm
Y0, Y1 = 4.9, 9.6            # cages; 9.6..13 is an open concrete approach to the next blast door
for side in (-1, 1):
    xf = side * 1.15
    ys = [Y0 + i * (Y1 - Y0) / 6 for i in range(7)]
    for y in ys: mb.box(xf - 0.025, xf + 0.025, y - 0.025, y + 0.025, 0.0, 2.65, 0); mb.box(xf - 0.05, xf + 0.05, y - 0.05, y + 0.05, 0.0, 0.008, 0)
    for z in (0.08, 1.35, 2.62): mb.box(xf - 0.02, xf + 0.02, Y0, Y1, z - 0.02, z + 0.02, 0)
    mb.box(xf - 0.02 + side * 0.0, xf + 0.02, Y0 - 0.025, Y0 + 0.025, 0.0, 2.65, 0)
    wire_grid(mm, "YZ", xf, Y0, Y1, 0.08, 2.62)
    # end panels of the cage back to the hall wall
    for y in (Y0, Y1):
        mb.box(side * 1.15, side * HW, y - 0.02, y + 0.02, 2.6, 2.64, 0)
        wire_grid(mm, "XZ", y, side * 1.15, side * (HW - 0.02), 0.08, 2.62)
    # top cable ladder over the racks with cable bundles
    xt = side * 2.0
    for dx in (-0.2, 0.2): mb.box(xt + dx - 0.006, xt + dx + 0.006, Y0, Y1, 2.66, 2.74, 0)
    for i in range(int((Y1 - Y0) / 0.3)): y = Y0 + i * 0.3; mb.box(xt - 0.2, xt + 0.2, y, y + 0.02, 2.66, 2.675, 0)
    for k in range(7): cx = xt - 0.17 + k * 0.05; mb.box(cx, cx + 0.034, Y0, Y1, 2.675, 2.70 + 0.012 * (k % 3), 1 + k % 3)
    for i in range(4): y = Y0 + 0.3 + i * 1.2; mb.box(xt - 0.008, xt + 0.008, y, y + 0.016, 2.74, HH - 0.45 if abs(y - 6.9) < 0.3 or abs(y - 9.5) < 0.3 else HH, 0)
mb.obj("cage", [M_GALV, M_CABLE_K, M_CABLE_B, M_CABLE_Y], MOD, bevel=0.003)
mo = mm.obj("cagemesh", [M_WIRE], MOD)
rr = random.Random(11); idx = 0
for side in (-1, 1):
    for i in range(12):
        y = Y0 + 0.13 + 0.3 + i * 0.6
        if y > Y1 - 0.3: break
        src = RACK_GOLD if (side == 1 and i == 4) else RACKS[rr.randrange(len(RACKS))]
        instance(src, (side * 1.48, y, 0.0), (0, 0, 0 if side == -1 else math.pi), MOD).visible_diffuse = False

# hall luminaires: a cool aisle line and cyan-tinted linear lights over each cage
mb = MB()
for y in (5.3, 7.9, 10.5):
    mb.box(-0.06, 0.06, y, y + 1.2, HH - 0.07, HH - 0.06, 1); mb.box(-0.075, 0.075, y - 0.01, y + 1.21, HH - 0.06, HH, 0)
    light(MOD, 'AREA', (0, y + 0.6, HH - 0.075), 30 if y > Y1 else 55, lin("#e2f1ff"), (0.12, 1.2))
    if y > Y1: continue
    for side in (-1, 1):
        x = side * 1.36                                   # over the gap between mesh and rack fronts
        mb.box(x - 0.05, x + 0.05, y, y + 1.2, 3.0, 3.01, 2); mb.box(x - 0.065, x + 0.065, y - 0.01, y + 1.21, 3.01, 3.07, 0)
        mb.box(x - 0.005, x + 0.005, y + 0.1, y + 0.11, 3.07, HH, 0); mb.box(x - 0.005, x + 0.005, y + 1.09, y + 1.1, 3.07, HH, 0)
        light(MOD, 'AREA', (x, y + 0.6, 2.995), 80, lin("#5fd8ec"), (0.1, 1.2), (0, math.radians(-side * 28), 0))
mb.obj("luminaires", [M_DARKSTEEL, M_COOL_LENS, M_CYAN_LENS], MOD, bevel=0.002)

# floor drain grate along the aisle centre and a painted walkway edge? (no paint: bare concrete reads more real)
mb = MB()
for i in range(int((Y1 - Y0) / 0.5)):
    y = Y0 + i * 0.5; mb.box(-0.08, 0.08, y + 0.005, y + 0.495, -0.004, 0.0015, 0)
mb.obj("drain", [M_CHECKER], MOD, bevel=0.002)
mb = MB(); mb.box(-0.06, 0.06, Y0, Y1, -0.06, -0.004, 0); mb.obj("drain_void", [mat("void", "#030304", 0.9)], MOD)

for k in KS: instance(MOD, (0, k * L, 0))

# ---------------- doors (real objects per module; animated) ----------------
def blast_leaf(side):
    """one sliding blast-door leaf, local origin at the meeting edge; leaf extends to x = side * 1.42"""
    mb = MB(); s = side; Wl = 1.42; T0, T1 = -0.40, -0.08
    mb.box(0, s * Wl, T0, T1, 0.012, 2.98, 0)
    for z in (0.35, 1.0, 1.65, 2.3, 2.85):                                  # horizontal stiffeners
        mb.box(s * 0.06, s * (Wl - 0.06), T0 - 0.035, T0, z - 0.05, z + 0.05, 0)
    for xx in (0.06, Wl - 0.12):                                            # vertical edge members
        mb.box(s * xx, s * (xx + 0.06), T0 - 0.04, T0, 0.05, 2.94, 1)
    mb.box(0, s * 0.03, T0 - 0.01, T1 + 0.0, 0.012, 2.98, 1)               # meeting-edge seal
    for z in (0.35, 1.0, 1.65, 2.3, 2.85):                                  # bolt heads
        for i in range(9):
            x = 0.16 + i * (Wl - 0.32) / 8
            mb.box(s * (x - 0.013), s * (x + 0.013), T0 - 0.048, T0 - 0.035, z - 0.013, z + 0.013, 2)
    for xr in (0.3, Wl - 0.3):                                              # roller carriages on the track
        mb.box(s * (xr - 0.12), s * (xr + 0.12), T0 + 0.02, T1 - 0.02, 2.98, 3.0, 1)
    mb.box(s * 0.04, s * 0.09, T0 - 0.09, T0 - 0.04, 1.0, 1.6, 2)          # pull handle
    mb.box(s * 0.04, s * 0.09, T0 - 0.06, T0 - 0.03, 0.98, 1.02, 2); mb.box(s * 0.04, s * 0.09, T0 - 0.06, T0 - 0.03, 1.58, 1.62, 2)
    mb.box(s * 0.2, s * (Wl - 0.2), T0 - 0.004, T0, 0.06, 0.2, 3)           # kick plate, scuffed
    return mb

def gate_leaf(side):
    """mesh gate leaf on the hall side of the gate wall, sliding sideways"""
    mb = MB(); mm = MB(); s = side; Wl = 1.36; y0, y1 = 4.31, 4.36
    mb.box(0, s * 0.05, y0, y1, 0.02, 2.88, 0); mb.box(s * (Wl - 0.05), s * Wl, y0, y1, 0.02, 2.88, 0)
    for z in (0.02, 1.4, 2.83): mb.box(0, s * Wl, y0, y1, z, z + 0.05, 0)
    mb.box(s * 0.05, s * 0.07, y1, y1 + 0.03, 1.05, 1.15, 1)
    wire_grid(mm, "XZ", 4.335, 0.0, s * Wl, 0.07, 2.83)
    return mb, mm

DOOR_MATS = [M_DOOR, M_DOOR2, M_STEEL, M_GALV]
leaf_me = {}
for s in (-1, 1):
    o = blast_leaf(s).obj("leafproto%d" % s, DOOR_MATS, None, bevel=0.004); leaf_me[s] = o.data; o.modifiers.clear()
    bpy.data.objects.remove(o)
gate_me = {}
for s in (-1, 1):
    a, b = gate_leaf(s)
    oa = a.obj("gateproto%d" % s, [M_JAMB, M_STEEL]); ob = b.obj("gatemesh%d" % s, [M_WIRE])
    gate_me[s] = (oa.data, ob.data); bpy.data.objects.remove(oa); bpy.data.objects.remove(ob)

def smooth01(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)
def cam_y(f): return CAM0 + L * (f - 1) / NF
def blast_open(d): return smooth01((8.6 - d) / (8.6 - 3.4))       # d = door y - camera y
def gate_open(d): return smooth01((6.8 - d) / (6.8 - 3.6))

def key_linear(obj):
    ad = obj.animation_data.action
    try: curves = ad.fcurves
    except AttributeError: curves = [fc for l in ad.layers for s in l.strips for cb in s.channelbags for fc in cb.fcurves]
    for fc in curves:
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        fc.extrapolation = 'LINEAR'

DOORS = []
for k in KS:
    for s in (-1, 1):
        o = bpy.data.objects.new("leaf%d_%d" % (k, s), leaf_me[s]); sc.collection.objects.link(o)
        bv = o.modifiers.new("bv", 'BEVEL'); bv.width = 0.004; bv.segments = 2; bv.limit_method = 'ANGLE'; bv.harden_normals = True
        DOORS.append((o, k * L, s, blast_open, 1.42))
        ga = bpy.data.objects.new("gate%d_%d" % (k, s), gate_me[s][0]); sc.collection.objects.link(ga)
        gm = bpy.data.objects.new("gatem%d_%d" % (k, s), gate_me[s][1]); sc.collection.objects.link(gm); gm.parent = ga
        DOORS.append((ga, k * L + 4.15, s, gate_open, 1.3))
for o, yd, s, fn, travel in DOORS:            # door meshes are in module coordinates: the object sits at the module origin
    for f in range(0, NF + 3):
        o.location = (s * travel * fn(yd - cam_y(f)), yd - (4.15 if fn is gate_open else 0.0), 0.0)
        o.keyframe_insert("location", frame=f)
    key_linear(o)

# ---------------- haze, violet ambient, world ----------------
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = lin("#0B0A2A"); wd.node_tree.nodes["Background"].inputs[1].default_value = 0.2
for k in KS:      # dim violet cove fill along each hall (soft, sourceless-looking ambient that keeps shadows in brand)
    for xv in (-2.6, 2.6):
        light(sc.collection, 'AREA', (xv, k * L + 8.6, HH - 0.5), 45, lin("#6a4bdc"), (0.3, 7.6))
# haze: a mist pass (camera distance) adds a faint violet veil in the compositor; far cheaper than a volume
wd.mist_settings.start = 1.5; wd.mist_settings.depth = 30.0; wd.mist_settings.falloff = 'LINEAR'
sc.view_layers[0].use_pass_mist = True

# ---------------- camera: 24 mm, f/2.8, steady walk of exactly one module, faint periodic drift ----------------
cam = bpy.data.cameras.new("cam"); cam.lens = 24; cam.sensor_width = 36
cam.dof.use_dof = True; cam.dof.focus_distance = 6.5; cam.dof.aperture_fstop = 2.8; cam.dof.aperture_blades = 7
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
for f in range(0, NF + 3):
    ph = 2 * math.pi * (f - 1) / NF
    co.location = (0.05 * math.sin(ph), cam_y(f), 1.52 + 0.012 * math.sin(2 * ph + 0.7))
    co.rotation_euler = (math.radians(90.6 + 0.25 * math.sin(ph + 1.3)), math.radians(0.15 * math.sin(ph + 0.4)), math.radians(-0.5 * math.sin(ph)))
    co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f)
key_linear(co)

# ---------------- render settings ----------------
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.05; cy.adaptive_min_samples = 8
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'
try: cy.denoising_prefilter = 'ACCURATE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
except Exception: pass
cy.max_bounces = 2; cy.diffuse_bounces = 1; cy.glossy_bounces = 1; cy.transmission_bounces = 2; cy.volume_bounces = 0
cy.transparent_max_bounces = 6; cy.volume_step_rate = 4.0; cy.caustics_reflective = cy.caustics_refractive = False
cy.sample_clamp_indirect = 6.0; cy.blur_glossy = 1.0; cy.use_auto_tile = False; cy.tile_size = 4096; cy.seed = A.seed
try: cy.use_light_tree = False      # measured: the light tree is slower here (few lights, many instances)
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
sc.view_settings.exposure = 0.0

# gentle grade in the compositor: blacks lifted a touch toward indigo, highlights a touch warm
try:
    ng = bpy.data.node_groups.new("grade", "CompositorNodeTree"); sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = ng.nodes.new("CompositorNodeRLayers"); out = ng.nodes.new("NodeGroupOutput")
    lgg = ng.nodes.new("CompositorNodeColorBalance")          # default type: lift / gamma / gain
    cols = [i for i in lgg.inputs if i.type == 'RGBA' and i.name != "Image"]
    cols[0].default_value = (0.985, 0.98, 1.03, 1.0); cols[2].default_value = (1.02, 1.0, 0.99, 1.0)   # lift, gain
    mk = ng.nodes.new("ShaderNodeMath"); mk.operation = 'MULTIPLY'; mk.inputs[1].default_value = 0.6
    ng.links.new(rl.outputs["Mist"], mk.inputs[0])
    hz = ng.nodes.new("ShaderNodeMix"); hz.data_type = 'RGBA'; hz.blend_type = 'ADD'
    hz.inputs[7].default_value = (0.022, 0.018, 0.048, 1.0)
    ng.links.new(mk.outputs[0], hz.inputs[0]); ng.links.new(rl.outputs["Image"], hz.inputs[6])
    ld = ng.nodes.new("CompositorNodeLensdist")                 # a whisper of lateral chromatic aberration
    for i in ld.inputs:
        if i.name == "Dispersion": i.default_value = 0.006
    ng.links.new(hz.outputs[2], ld.inputs["Image"]); ng.links.new(ld.outputs["Image"], lgg.inputs["Image"])
    ng.links.new(lgg.outputs["Image"], out.inputs[0])
except Exception as e:
    print("compositor grade skipped:", e)

if A.build_only:
    print("BUILD OK", len(bpy.data.objects), "objects", len([o for o in bpy.data.objects if o.type == 'LIGHT']), "lights"); raise SystemExit

# small emissive parts (LEDs, lenses, diffusers) are seen, not sampled as lights: the area lights do the lighting
for m in bpy.data.materials:
    try: m.cycles.emission_sampling = 'NONE'
    except Exception: pass

os.makedirs(A.out, exist_ok=True)
T0 = [time.time(), ""]
def _stats(sc_, *a):                    # log each render phase change with its time (sync / path tracing / denoise)
    st = a[0] if a and isinstance(a[0], str) else ""
    ph = st.split("|")[-1].strip().split(" ")[0] if st else ""
    if ph != T0[1]: print("  phase %-12s at %6.1f s" % (ph, time.time() - T0[0]), flush=True); T0[1] = ph
bpy.app.handlers.render_stats.append(_stats)
bpy.app.handlers.render_post.append(lambda *a: print("  render_post at %6.1f s" % (time.time() - T0[0]), flush=True))
for f in range(A.start, A.end + 1):
    sc.frame_set(f)
    sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = T0[0] = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
