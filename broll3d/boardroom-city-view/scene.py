"""boardroom-city-view, Blender Cycles: a closed leather document case at the head of a long walnut boardroom table, dusk.

The empty chairs and the city beyond the window wall are soft. Seamless 10 s / 30 fps loop (frames 1..300, 1-based;
frame 301 = frame 1). Everything that moves is a pure function of the frame number:
  - the sheer curtain by the window stirs in the air from the floor grille (whole sine waves, four shape keys);
  - the clouds drift, in the sky and in the table's lacquer (two drifting layers that hand over to each other);
  - a thin place in the cloud passes once: its light and its reflection travel down the table toward the lens;
  - the light from the window breathes with the clouds; the camera drifts on one closed ellipse.
Gold appears once: the brass turn-lock of the case.

Usage (bpy 5.x as a Python module):
  python3 scene.py --out DIR --start N --end M --step K --res WxH --samples S [--preview] [--threads T]
  --preview: 960x540, 16 samples.   --loop-only: compare the moving parts at frames 1 and 301 and stop.

Units are metres, at real size. z = 0 is the table top, the lens looks along +y from the head of the table. The street
lies at z = GROUND. The city is invented (its builder comes from telecom-tower-dusk). No texture files, logos or letters.
"""
import argparse, math, os, random, time
import bpy
import numpy as np
from mathutils import Vector, Matrix

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True); ap.add_argument("--start", type=int, default=1); ap.add_argument("--end", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--preview", action="store_true"); ap.add_argument("--threads", type=int, default=0)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--loop-only", action="store_true")
ap.add_argument("--border", default="", help="x0,x1,y0,y1 as fractions, y from the bottom: render only this part")
A = ap.parse_args()
if A.preview: A.res, A.samples = "960x540", 16
W, H = (int(v) for v in A.res.split("x"))
FPS, NF = 30, 300
GROUND = -150.0
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

# ── materials ────────────────────────────────────────────────────────────────
HAZE = [v * 0.80 for v in lin("#50605f")[:3]] + [1]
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
def mix(N, L, fac, a, b):
    m = N.new("ShaderNodeMix"); m.data_type = 'RGBA'
    for s, v in ((0, fac), (6, a), (7, b)):
        if isinstance(v, (int, float, list)): m.inputs[s].default_value = v
        else: L.new(v, m.inputs[s])
    return m.outputs[2]
def bump(N, L, b, h, dist, strength=0.6, prev=None):
    n = N.new("ShaderNodeBump"); n.inputs["Strength"].default_value = strength; n.inputs["Distance"].default_value = dist; L.new(h, n.inputs["Height"])
    if prev: L.new(prev, n.inputs["Normal"])
    L.new(n.outputs[0], b.inputs["Normal"]); return n.outputs[0]
def geo(N): return N.new("ShaderNodeNewGeometry")
def ocoord(N): return N.new("ShaderNodeTexCoord").outputs["Object"]
def scaled(N, L, P, s):
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = s; L.new(P, mp.inputs[0]); return mp.outputs[0]
def sep(N, L, v): s = N.new("ShaderNodeSeparateXYZ"); L.new(v, s.inputs[0]); return s.outputs
def haze(m, reach):
    """Evening air: seen from the lens, a surface fades toward the horizon's colour with distance. Cheap, and free of noise."""
    N, L = m.node_tree.nodes, m.node_tree.links; out = N["Material Output"]; b = N["Principled BSDF"]
    lp = N.new("ShaderNodeLightPath"); f = mth(N, L, 'SUBTRACT', 1.0, mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', lp.outputs["Ray Length"], -1.0 / reach)))
    f = mth(N, L, 'MULTIPLY', f, mth(N, L, 'MAXIMUM', lp.outputs["Is Camera Ray"], lp.outputs["Is Glossy Ray"])); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = HAZE; e.inputs[1].default_value = 1.0
    mx = N.new("ShaderNodeMixShader"); L.new(f, mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(e.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0]); return m
def cxyz(N, L, *v):
    c = N.new("ShaderNodeCombineXYZ")
    for i, a in enumerate(v):
        if isinstance(a, (int, float)): c.inputs[i].default_value = a
        else: L.new(a, c.inputs[i])
    return c.outputs[0]
def attr(N, n): a = N.new("ShaderNodeAttribute"); a.attribute_name = n; return a.outputs["Fac"]
def vmth(N, L, op, a, b):
    m = N.new("ShaderNodeVectorMath"); m.operation = op
    for i, v in enumerate((a, b)):
        if isinstance(v, tuple): m.inputs[i].default_value = v
        else: L.new(v, m.inputs[i])
    return m.outputs[0]
def plain(name, col, rough, met=0.0, spec=0.5):
    m, N, L, b = new_mat(name); b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = met; b.inputs["Specular IOR Level"].default_value = spec; return m
def walnut():
    """Dark walnut veneer under a satin lacquer that people have used: figure along the table, open pores, book-matched joints;
    the lacquer carries broad hand smears, wiping arcs and hairlines. They break up the window's reflection."""
    m, N, L, b = new_mat("walnut"); P = ocoord(N); x, y, z = sep(N, L, P)
    leaf = mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', mth(N, L, 'ADD', x, 0.07), 0.30)); fx = mth(N, L, 'PINGPONG', mth(N, L, 'ADD', x, 0.07), 0.30)   # book match: each leaf mirrors its neighbour
    Q = cxyz(N, L, fx, y, 0.0); warp = noise(N, L, scaled(N, L, Q, (3.0, 0.9, 1)), 1.6, 3.0, 0.5)
    u = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', fx, 30.0), mth(N, L, 'MULTIPLY', warp, 7.5)); ring = noise(N, L, cxyz(N, L, u, mth(N, L, 'MULTIPLY', y, 0.5), 0.0), 1.0, 3.0, 0.6)
    fine = noise(N, L, scaled(N, L, Q, (1, 0.022, 1)), 520.0, 3.0, 0.6); pore = rng(N, L, noise(N, L, scaled(N, L, Q, (1, 0.05, 1)), 900.0, 1.0, 0.5), 0.60, 0.68, 0.0, 1.0)
    c = mix(N, L, rng(N, L, ring, 0.33, 0.66, 0.0, 1.0), lin("#1f1510"), lin("#6a4a32")); c = mix(N, L, rng(N, L, fine, 0.3, 0.7, 0.0, 0.55), c, lin("#1d110b")); c = mix(N, L, mth(N, L, 'MULTIPLY', pore, 0.7), c, lin("#0e0805"))
    joint = rng(N, L, mth(N, L, 'MINIMUM', fx, mth(N, L, 'SUBTRACT', 0.30, fx)), 0.0, 0.0005, 0.6, 0.0); c = mix(N, L, joint, c, lin("#0c0705"))
    # the lacquer
    smear = rng(N, L, noise(N, L, scaled(N, L, P, (1.0, 0.45, 1)), 4.5, 3.0, 0.55), 0.40, 0.68, 0.0, 1.0); hand = rng(N, L, noise(N, L, P, 26.0, 4.0, 0.65), 0.50, 0.66, 0.0, 1.0)
    d = N.new("ShaderNodeVectorMath"); d.operation = 'LENGTH'; L.new(vmth(N, L, 'SUBTRACT', P, (1.9, -0.9, 0)), d.inputs[0]); arc = noise(N, L, cxyz(N, L, d.outputs["Value"], 0.0, 0.0), 190.0, 3.0, 0.7)      # the arc of a cloth
    wipe = mth(N, L, 'MULTIPLY', rng(N, L, arc, 0.40, 0.66, 0.0, 1.0), rng(N, L, noise(N, L, P, 3.0, 2.0), 0.40, 0.6, 0.15, 1.0))
    sc1 = N.new("ShaderNodeMapping"); sc1.inputs["Rotation"].default_value = (0, 0, 0.5); L.new(P, sc1.inputs[0]); hair = rng(N, L, noise(N, L, scaled(N, L, sc1.outputs[0], (1, 0.012, 1)), 420.0, 1.0, 0.4), 0.73, 0.77, 0.0, 0.6)
    sc2 = N.new("ShaderNodeMapping"); sc2.inputs["Rotation"].default_value = (0, 0, -0.9); L.new(P, sc2.inputs[0]); hair = mth(N, L, 'MAXIMUM', hair, rng(N, L, noise(N, L, scaled(N, L, sc2.outputs[0], (1, 0.010, 1)), 380.0, 1.0, 0.4), 0.74, 0.78, 0.0, 0.6))
    r_ = mth(N, L, 'ADD', 0.115, mth(N, L, 'MULTIPLY', smear, 0.10)); r_ = mth(N, L, 'ADD', r_, mth(N, L, 'MULTIPLY', hand, 0.055)); r_ = mth(N, L, 'ADD', r_, mth(N, L, 'MULTIPLY', wipe, 0.05)); r_ = mth(N, L, 'ADD', r_, mth(N, L, 'MULTIPLY', hair, 0.12))
    dust = rng(N, L, noise(N, L, P, 1100.0, 1.0, 0.5), 0.735, 0.765, 0.0, 0.5); c = mix(N, L, dust, c, lin("#a29a8c"))
    L.new(c, b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.55; b.inputs["Specular IOR Level"].default_value = 0.25
    b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat IOR"].default_value = 1.5; L.new(r_, b.inputs["Coat Roughness"])
    h = mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', noise(N, L, P, 14.0, 2.0, 0.5), 1.0), mth(N, L, 'ADD', mth(N, L, 'MULTIPLY', pore, -0.012), mth(N, L, 'MULTIPLY', hair, -0.006)))
    n = N.new("ShaderNodeBump"); n.inputs["Strength"].default_value = 1.0; n.inputs["Distance"].default_value = 0.00055; L.new(h, n.inputs["Height"]); L.new(n.outputs[0], b.inputs["Coat Normal"]); return m
def leather(name, col, worn, rough=0.42, grain=1250.0, hero=True):
    """Full-grain hide: pebbles between fine creases, edges rubbed to the brown under the dye, dust in the grain."""
    m, N, L, b = new_mat(name); P = ocoord(N); big = noise(N, L, P, 14.0, 4.0, 0.62); mid = noise(N, L, P, 70.0, 3.0, 0.6)
    if hero:
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 260.0; nz.inputs["Detail"].default_value = 1.0; L.new(P, nz.inputs["Vector"]); sv = N.new("ShaderNodeVectorMath"); sv.operation = 'SCALE'; sv.inputs["Scale"].default_value = 0.0016; L.new(nz.outputs["Color"], sv.inputs[0]); w = vmth(N, L, 'ADD', P, sv.outputs[0])
        v = N.new("ShaderNodeTexVoronoi"); v.feature = 'SMOOTH_F1'; v.inputs["Smoothness"].default_value = 0.35; v.inputs["Scale"].default_value = grain; L.new(w, v.inputs["Vector"]); peb = rng(N, L, v.outputs["Distance"], 0.15, 0.62, 1.0, 0.0)
    else: peb = noise(N, L, P, grain, 1.0, 0.5)
    c = mix(N, L, rng(N, L, big, 0.32, 0.68, 0.0, 1.0), [v * 0.72 for v in lin(col)[:3]] + [1], [v * 1.3 for v in lin(col)[:3]] + [1])
    c = mix(N, L, rng(N, L, peb, 0.0, 0.35, 0.30, 0.0), c, [v * 0.25 for v in lin(col)[:3]] + [1]); r = rng(N, L, big, 0.3, 0.7, rough - 0.07, rough + 0.10); r = mth(N, L, 'ADD', r, rng(N, L, peb, 0.0, 0.4, 0.15, 0.0))
    if hero:
        e = attr(N, "edge"); j = mth(N, L, 'ADD', e, mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', mid, 0.5), 0.5)); wear = rng(N, L, j, 0.60, 1.05, 0.0, 0.65); wear = mth(N, L, 'MULTIPLY', wear, rng(N, L, peb, 0.05, 0.4, 0.25, 1.0))
        c = mix(N, L, wear, c, lin(worn)); r = mth(N, L, 'ADD', r, mth(N, L, 'MULTIPLY', wear, 0.12))
        dust = rng(N, L, noise(N, L, P, 1500.0, 1.0, 0.5), 0.76, 0.79, 0.0, 0.3); c = mix(N, L, dust, c, lin("#9b9484"))
    L.new(c, b.inputs["Base Color"]); L.new(r, b.inputs["Roughness"]); b.inputs["Specular IOR Level"].default_value = 0.28 if hero else 0.5
    n1 = N.new("ShaderNodeBump"); n1.inputs["Strength"].default_value = 0.6; n1.inputs["Distance"].default_value = 0.00022; L.new(mth(N, L, 'ADD', mid, mth(N, L, 'MULTIPLY', big, 1.5)), n1.inputs["Height"])
    n2 = N.new("ShaderNodeBump"); n2.inputs["Strength"].default_value = 0.6; n2.inputs["Distance"].default_value = 0.00010; L.new(peb, n2.inputs["Height"]); L.new(n1.outputs[0], n2.inputs["Normal"]); L.new(n2.outputs[0], b.inputs["Normal"]); return m
def brass():
    """Solid brass, once polished: one even tone, darker where a cloth never reaches (the 'edge' attribute: round screws and in corners)."""
    m, N, L, b = new_mat("brass"); P = ocoord(N); b.inputs["Metallic"].default_value = 1.0; br = noise(N, L, scaled(N, L, P, (0.02, 1, 1)), 7000.0, 2.0, 0.6); fine = noise(N, L, P, 420.0, 3.0, 0.6)
    t = rng(N, L, mth(N, L, 'ADD', attr(N, "edge"), mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', fine, 0.5), 0.5)), 0.35, 0.95, 0.0, 0.85); L.new(mix(N, L, t, lin("#c4964a"), lin("#4a3518")), b.inputs["Base Color"])
    L.new(mth(N, L, 'ADD', rng(N, L, br, 0.3, 0.7, 0.25, 0.30), mth(N, L, 'MULTIPLY', t, 0.25)), b.inputs["Roughness"]); bump(N, L, b, br, 0.000004, 0.3); return m
def thread():
    m, N, L, b = new_mat("thread"); b.inputs["Base Color"].default_value = lin("#6b5c43"); b.inputs["Roughness"].default_value = 0.8; b.inputs["Sheen Weight"].default_value = 0.3; return m
def glassy(name, ior, tint=(1, 1, 1, 1), rough=0.0):
    """Real refraction for the lens; shadow and diffuse rays pass (no caustics are traced)."""
    m, N, L, b = new_mat(name); out = N["Material Output"]; g = N.new("ShaderNodeBsdfGlass"); g.inputs["Color"].default_value = tint; g.inputs["Roughness"].default_value = rough; g.inputs["IOR"].default_value = ior
    t = N.new("ShaderNodeBsdfTransparent"); t.inputs[0].default_value = (0.86, 0.89, 0.88, 1); lp = N.new("ShaderNodeLightPath"); mx = N.new("ShaderNodeMixShader"); L.new(mth(N, L, 'MAXIMUM', lp.outputs["Is Shadow Ray"], lp.outputs["Is Diffuse Ray"]), mx.inputs[0]); L.new(g.outputs[0], mx.inputs[1]); L.new(t.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0]); return m
def sheer():
    """A sheer blind: open weave that lets the dusk through and catches a little of it."""
    m, N, L, b = new_mat("sheer"); out = N["Material Output"]; P = ocoord(N); w = noise(N, L, scaled(N, L, P, (1, 1, 0.02)), 130.0, 2.0, 0.6)
    df = N.new("ShaderNodeBsdfDiffuse"); df.inputs[0].default_value = lin("#8d8a80"); tl = N.new("ShaderNodeBsdfTranslucent"); tl.inputs[0].default_value = lin("#a3a196"); a = N.new("ShaderNodeMixShader"); a.inputs[0].default_value = 0.5; L.new(df.outputs[0], a.inputs[1]); L.new(tl.outputs[0], a.inputs[2])
    tr = N.new("ShaderNodeBsdfTransparent"); lw = N.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = 0.35; op = mth(N, L, 'ADD', rng(N, L, w, 0.3, 0.7, 0.44, 0.66), mth(N, L, 'MULTIPLY', lw.outputs["Facing"], 0.55))
    mx = N.new("ShaderNodeMixShader"); L.new(op, mx.inputs[0]); L.new(tr.outputs[0], mx.inputs[1]); L.new(a.outputs[0], mx.inputs[2]); L.new(mx.outputs[0], out.inputs[0]); return m
def emit(name, col, s):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = s; L.new(e.outputs[0], N["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m
def pane():
    """The window glass: clear, a little grey."""
    m, N, L, b = new_mat("pane"); tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs[0].default_value = (0.92, 0.96, 0.95, 1); L.new(tr.outputs[0], N["Material Output"].inputs[0]); return m
def facade():
    """City fronts from the building's own grid (uv in metres, one offset per building): piers, floors, glass, a few lit rooms."""
    m, N, L, b = new_mat("facade"); uv = N.new("ShaderNodeUVMap").outputs[0]; s = sep(N, L, uv); at = N.new("ShaderNodeVertexColor"); at.layer_name = "kind"; k = list(sep(N, L, at.outputs[0])) + [1.0]
    bay = rng(N, L, k[0], 0.0, 1.0, 3.2, 7.5); u = mth(N, L, 'DIVIDE', s[0], bay); v = mth(N, L, 'DIVIDE', s[1], 3.7); fu, fv = mth(N, L, 'FRACT', u), mth(N, L, 'FRACT', v)
    pier = rng(N, L, k[0], 0, 1, 0.34, 0.14); gu = mth(N, L, 'GREATER_THAN', fu, pier); gv = mth(N, L, 'GREATER_THAN', fv, rng(N, L, k[1], 0, 1, 0.42, 0.20)); g = mth(N, L, 'MULTIPLY', gu, gv)
    c = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'FLOOR', u), c.inputs[0]); L.new(mth(N, L, 'FLOOR', v), c.inputs[1]); w = N.new("ShaderNodeTexWhiteNoise"); w.noise_dimensions = '2D'; L.new(c.outputs[0], w.inputs["Vector"])
    c2 = N.new("ShaderNodeCombineXYZ"); L.new(mth(N, L, 'FLOOR', mth(N, L, 'DIVIDE', u, 3.0)), c2.inputs[0]); L.new(mth(N, L, 'FLOOR', v), c2.inputs[1]); w2 = N.new("ShaderNodeTexWhiteNoise"); w2.noise_dimensions = '2D'; L.new(c2.outputs[0], w2.inputs["Vector"])
    on = mth(N, L, 'MULTIPLY', mth(N, L, 'GREATER_THAN', w2.outputs[0], mth(N, L, 'SUBTRACT', 1.0, k[2])), mth(N, L, 'GREATER_THAN', w.outputs[0], 0.35)); on = mth(N, L, 'MULTIPLY', on, g)
    wall = mix(N, L, k[1], lin("#6b706f"), lin("#353d42")); L.new(mix(N, L, g, wall, mix(N, L, w.outputs[0], lin("#0a0e11"), lin("#1c2429"))), b.inputs["Base Color"])
    L.new(rng(N, L, g, 0, 1, 0.85, 0.12), b.inputs["Roughness"]); L.new(mix(N, L, w.outputs[0], (*[1.0, 0.52, 0.20], 1), (*[1.0, 0.66, 0.36], 1)) if False else mix(N, L, w.outputs[0], [1.0, 0.50, 0.19, 1], [1.0, 0.66, 0.38, 1]), b.inputs["Emission Color"])
    es = mth(N, L, 'MULTIPLY', on, rng(N, L, w.outputs[0], 0.35, 1.0, 0.35, 1.7)); nx = sep(N, L, geo(N).outputs["Normal"])[0]
    side = rng(N, L, nx, 0.45, -0.75, 0.0, 1.0); body = mix(N, L, side, [0.018, 0.030, 0.037, 1], [0.110, 0.094, 0.070, 1])      # the last of the light from the left: each block shows a paler side and a dark one
    body = mix(N, L, g, body, mix(N, L, w.outputs[0], [0.006, 0.010, 0.013, 1], [0.030, 0.040, 0.043, 1])); body = mix(N, L, 1.0, [0, 0, 0, 1], body)
    lamp_ = N.new("ShaderNodeVectorMath"); lamp_.operation = 'SCALE'; L.new(b.inputs["Emission Color"].links[0].from_socket, lamp_.inputs[0]); L.new(es, lamp_.inputs["Scale"]); ad = N.new("ShaderNodeVectorMath"); ad.operation = 'ADD'; L.new(lamp_.outputs[0], ad.inputs[0]); L.new(body, ad.inputs[1])
    L.new(ad.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 1.0; return m
R = random.Random(7)
# ── meshes ───────────────────────────────────────────────────────────────────
def mesh(name, v, f, mat, parent=None, smooth=True, attrs=None):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(v, float).tolist(), [], [tuple(int(i) for i in q) for q in f]); me.materials.append(mat)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    for k, a in (attrs or {}).items(): at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set("value", np.asarray(a, np.float32).ravel())
    me.update(); o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); o.parent = parent; return o
def rbox(name, hx, hy, hz, r, mat, parent=None, step=0.004, loc=(0, 0, 0), wear_w=0.006, deform=None, dark=None):
    """A soft box (half sizes, fillet r) on a fine grid, so wear can follow its edges. 'edge' = 1 on an edge, 0 a few mm away."""
    V, F, n0 = [], [], 0; h = np.array((hx, hy, hz))
    def ax(H):
        m = max(2, int(2 * (H - r) / step)); c = np.linspace(-(H - r), H - r, m + 1); q = np.linspace(0, 1, 5)[1:]
        return np.concatenate([-(H - r) - r * np.tan(q[::-1] * math.pi / 4), c, H - r + r * np.tan(q * math.pi / 4)])
    for d in range(3):
        a, b = [i for i in range(3) if i != d]; A_, B_ = np.meshgrid(ax(h[a]), ax(h[b]), indexing='ij')
        for s in (-1, 1):
            p = np.zeros(A_.shape + (3,)); p[..., a] = A_; p[..., b] = B_; p[..., d] = s * h[d]; i = np.arange(A_.size).reshape(A_.shape) + n0
            q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); q = q if (s > 0) == (d != 1) else q[:, ::-1]; V.append(p.reshape(-1, 3)); F.append(q); n0 += A_.size
    V = np.concatenate(V); F = np.concatenate(F); C_ = np.clip(V, -(h - r), h - r); D = V - C_; V = C_ + r * D / np.maximum(np.linalg.norm(D, axis=1), 1e-9)[:, None]
    g = np.sort(h - np.abs(V), axis=1)[:, 1]; e = np.exp(-(g / wear_w) ** 2) if dark is None else dark(V)
    if deform is not None: V = deform(V)
    o = mesh(name, V, F, mat, parent, attrs=dict(edge=e)); o.location = loc
    w = o.modifiers.new("weld", 'WELD'); w.merge_threshold = 1e-6; return o
def lathe(name, prof, mat, seg=64, parent=None, loc=(0, 0, 0)):
    """Turned about z: prof = [(z, r)]."""
    a = np.arange(seg) * 2 * math.pi / seg; v = [(r * math.cos(t), r * math.sin(t), z) for z, r in prof for t in a]
    f = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(prof) - 1) for k in range(seg)]
    o = mesh(name, v, f, mat, parent); o.location = loc; return o
def tube(name, pts, r, mat, parent=None, seg=16, flat=1.0):
    P = [Vector(p) for p in pts]; C = [P[0]]
    for i in range(1, len(P) - 1):                                                                 # round every corner
        a = (P[i - 1] - P[i]); b = (P[i + 1] - P[i]); q = min(0.035, a.length * 0.45, b.length * 0.45); A0, B0 = P[i] + a.normalized() * q, P[i] + b.normalized() * q
        C += [A0.lerp(P[i], t).lerp(P[i].lerp(B0, t), t) for t in np.linspace(0, 1, 8)]
    C.append(P[-1]); v, f, nr = [], [], None
    for i, p in enumerate(C):
        t = (C[min(i + 1, len(C) - 1)] - C[max(i - 1, 0)]).normalized(); nr = t.orthogonal().normalized() if nr is None else (nr - t * nr.dot(t)).normalized(); bn = t.cross(nr); v += [tuple(p + nr * math.cos(k * 2 * math.pi / seg) * r + bn * math.sin(k * 2 * math.pi / seg) * r * flat) for k in range(seg)]
    f = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(len(C) - 1) for k in range(seg)] + [tuple(range(seg))[::-1], tuple(range(len(v) - seg, len(v)))]; return mesh(name, v, f, mat, parent)
def empty(name, loc=(0, 0, 0), rz=0.0): o = bpy.data.objects.new(name, None); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (0, 0, rz); return o
FL, CEIL, WINY = -0.74, 2.10, 7.3
AIR = 2700.0
WAL, HIDE, CHAIR, BRASS, THREAD = walnut(), leather("case_hide", "#12201a", "#5a4b36", 0.56), leather("chair_hide", "#3b2a20", "#5a4430", 0.40, 300.0, False), brass(), thread()
ALU, BLACK, DARK, GLASS, WATER = plain("aluminium", "#8b8f92", 0.28, 1.0), plain("black", "#0e0f10", 0.5), plain("slot_dark", "#020202", 0.9, spec=0.0), glassy("glass", 1.5), glassy("water", 1.333, (0.97, 0.985, 0.98, 1))

# ── the table: boat-shaped, 1.24 m wide in the middle, 6 m long ──
def half_w(y): return 0.57 - 0.10 * ((y - 2.5) / 3.0) ** 2
TY0, TY1, R_ = -0.5, 5.5, 0.018
ys = np.linspace(TY0, TY1, 61)
v, f = [], []
for y in ys:
    w = half_w(y); row = [(-w + i, y, z) for i, z in [(0.03, -0.045), (0.0, -0.038)]] + [(-w + R_ * (1 - math.cos(t)), y, -R_ * (1 - math.sin(t))) for t in np.linspace(0, math.pi / 2, 8)]
    v += row + [(-a, b, c) for a, b, c in row[::-1]]
n = len(v) // len(ys); f = [(i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k) for i in range(len(ys) - 1) for k in range(n - 1)] + [tuple(range(n)), tuple(range(len(v) - n, len(v)))[::-1]]
table = mesh("table", v, [q[::-1] for q in f], WAL)
for y in (0.9, 4.1): rbox("plinth", 0.22, 0.35, 0.34, 0.01, BLACK, loc=(0, y, -0.39), step=0.2)

# ── the hero: a rigid document case covered in dark green hide, closed ──
CASE = empty("case", (-0.288, 1.03, 0.0), math.radians(-24)); CW, CD, H0, H1 = 0.150, 0.110, 0.0195, 0.0135     # half width, half depth, height of the base and of the lid
def slump(V): V = V.copy(); V[:, 2] += np.where(V[:, 2] > 0, 0.0010 * np.sin(V[:, 0] * 21 + 1) * np.cos(V[:, 1] * 17), 0); return V
def puff(k):
    def g(V):
        V = V.copy(); top = np.clip(V[:, 2] / (H1 / 2), 0, 1); V[:, 2] += k * top * np.clip(1 - (V[:, 0] / CW) ** 4, 0, 1) * np.clip(1 - (V[:, 1] / CD) ** 4, 0, 1); return V      # the padded lid stands up a little
    return g
rbox("base", CW, CD, H0 / 2, 0.0045, HIDE, CASE, 0.003, (0, 0, H0 / 2 + 0.0015), 0.0028)
rbox("liner", CW - 0.003, CD - 0.003, 0.003, 0.001, BLACK, CASE, 0.02, (0, 0, H0 + 0.002))
rbox("lid", CW + 0.0015, CD + 0.0015, H1 / 2, 0.0055, HIDE, CASE, 0.003, (0, 0, H0 + 0.0030 + H1 / 2), 0.0032, puff(0.0035))
for sx in (-1, 1):
    for sy in (-1, 1): lathe("foot", [(0, 0.006), (0.0015, 0.0065), (0.002, 0.006)], BLACK, 24, CASE, (sx * (CW - 0.02), sy * (CD - 0.02), 0))
# stitches: a saddle stitch 5.5 mm in from the edges, each one a waxed thread lying in its own dent
sv, sf = [], []
def stitch(p, q, nrm):
    p, q, nrm = np.array(p), np.array(q), np.array(nrm); t = q - p; side = np.cross(t / np.linalg.norm(t), nrm); b = len(sv)
    for s in np.linspace(0, 1, 7):
        c = p + t * s; rr = 0.00052 * (0.45 + 0.55 * math.sin(math.pi * min(max(s, 0.04), 0.96)) ** 0.5); up = 0.00042 * math.sin(math.pi * s) - 0.00012
        for k in range(8): a = 2 * math.pi * k / 8; sv.append(c + nrm * (up + rr * math.sin(a)) + side * rr * math.cos(a))
    for i in range(6):
        for k in range(8): sf.append((b + i * 8 + k, b + i * 8 + (k + 1) % 8, b + (i + 1) * 8 + (k + 1) % 8, b + (i + 1) * 8 + k))
RS = random.Random(3)
def seam(p, q, nrm, pitch=0.0058, skip=None):
    p, q = np.array(p, float), np.array(q, float); ln = np.linalg.norm(q - p); m = int(ln / pitch); u = (q - p) / ln; sd = np.cross(u, np.array(nrm))
    for i in range(m):
        a = p + u * (i + 0.12) * ln / m; b_ = p + u * (i + 0.86) * ln / m
        if skip and skip(a): continue
        stitch(a + sd * RS.uniform(-1, 1) * 0.00012, b_ + sd * (0.0003 + RS.uniform(-1, 1) * 0.00012), nrm)
zl, zb = H0 + 0.0030, 0.0015; e_ = 0.0072; F_ = -CD - 0.0015; hasp = lambda p: abs(p[0]) < 0.0180
def lidz(x, y): return zl + H1 + 0.0035 * max(0, 1 - (x / CW) ** 4) * max(0, 1 - (y / CD) ** 4)
for a, b_ in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):                 # the lid's top, following its swell
    for t in range(12):
        p, q = [((a[0] + (b_[0] - a[0]) * s) * (CW - e_), (a[1] + (b_[1] - a[1]) * s) * (CD - e_)) for s in (t / 12, (t + 1) / 12)]; seam((*p, lidz(*p)), (*q, lidz(*q)), (0, 0, 1))
seam((-CW + e_, F_, zl + 0.0048), (CW - e_, F_, zl + 0.0048), (0, -1, 0), skip=hasp); seam((-CW + e_, -CD, zb + H0 - 0.0050), (CW - e_, -CD, zb + H0 - 0.0050), (0, -1, 0), skip=hasp)
seam((CW + 0.0015, -CD + e_, zl + 0.0048), (CW + 0.0015, CD - e_, zl + 0.0048), (1, 0, 0)); seam((CW, -CD + e_, zb + H0 - 0.0050), (CW, CD - e_, zb + H0 - 0.0050), (1, 0, 0))
mesh("stitches", sv, sf, THREAD, CASE)
# the turn-lock: a hinged hasp from the lid over a turning toggle on the base (turned across its slot: closed)
def plate(name, hx, hz, t, c, y, z, mat, dark=None, bev=0.0011, corner=0.008, hole=None):
    """A cast plate on the front face: a rounded outline, thick, its rim rounded over. dark = (points, reach) for tarnish."""
    rings = [(0.0, 0.0), (0.0, t - bev)] + [(bev * (1 - math.cos(a)), t - bev + bev * math.sin(a)) for a in np.linspace(0, math.pi / 2, 6)[1:]]; O = []
    for ccx, ccz, a0 in ((hx - corner, hz - corner, 0), (-hx + corner, hz - corner, 90), (-hx + corner, -hz + corner, 180), (hx - corner, -hz + corner, 270)):
        for a in np.linspace(0, 90, 13): O.append((ccx, ccz, math.radians(a0 + a)))
    V, E = [], []; n = len(O)
    for ins, up in rings: V += [(ccx + (corner - ins) * math.cos(a), -up, ccz + (corner - ins) * math.sin(a)) for ccx, ccz, a in O]
    F = [(i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n, (i + 1) * n + k) for i in range(len(rings) - 1) for k in range(n)]
    last = [(p[0], p[2]) for p in V[-n:]]                                                             # the face, filled ring by ring toward the middle, so that tarnish has points to sit on
    for q in np.linspace(1, 0.02, 26)[1:]:
        b0 = len(V); V += [(x * q, -t, z_ * q) for x, z_ in last]; F += [(b0 - n + k, b0 - n + (k + 1) % n, b0 + (k + 1) % n, b0 + k) for k in range(n)]
    F.append(tuple(range(len(V) - n, len(V)))); V = np.array(V); e = np.zeros(len(V))
    for (px, pz, rr) in (dark or []): d = np.hypot(V[:, 0] - px, V[:, 2] - pz); e = np.maximum(e, np.exp(-np.maximum(d - rr, 0) ** 2 / (2 * 0.0013 ** 2)))
    e = np.maximum(e, np.where(V[:, 1] > -t * 0.4, 0.9, 0)); o = mesh(name, V, F, mat, CASE, attrs=dict(edge=e)); o.location = (c, y, z); return o
YF = F_ + 0.0002; ZS = H0 + 0.0022
plate("hasp_top", 0.0155, 0.0046, 0.0028, 0, YF, zl + 0.0080, BRASS, [(-0.0095, 0.0004, 0.0026), (0.0095, 0.0004, 0.0026)], corner=0.0038)
kn = lathe("knuckle", [(-0.0150, 0.0), (-0.0150, 0.0021), (-0.0146, 0.0025), (-0.0052, 0.0025), (-0.0050, 0.0021), (-0.0048, 0.0021), (-0.0046, 0.0025), (0.0046, 0.0025), (0.0048, 0.0021), (0.0050, 0.0021), (0.0052, 0.0025), (0.0146, 0.0025), (0.0150, 0.0021), (0.0150, 0.0)], BRASS, 32, CASE, (0, YF - 0.0024, zl + 0.0022)); kn.rotation_euler = (0, math.pi / 2, 0)
ZT = zb + 0.0092
plate("hasp_leaf", 0.0155, 0.0114, 0.0030, 0, YF - 0.0006, ZT + 0.0038, BRASS, [(0, -0.0038, 0.0050), (0.006, -0.0038, 0.0025), (-0.006, -0.0038, 0.0025)], corner=0.0075)
plate("slot", 0.0036, 0.0060, 0.00325, 0, YF - 0.0006, ZT, DARK, bev=0.0001, corner=0.0035)
def shaft(name, r0, y0, y1, mat, x=0, z=0): o = lathe(name, [(0, r0), (y1 - y0 - 0.0005, r0), (y1 - y0, r0 - 0.0005), (y1 - y0, 0)], mat, 40, CASE, (x, YF - y0, z)); o.rotation_euler = (math.pi / 2, 0, 0); return o
shaft("post", 0.0034, 0, 0.0065, BRASS, 0, ZT)
def tog(V): V = V.copy(); V[:, 2] *= 1 - 0.28 * np.exp(-(V[:, 0] / 0.0035) ** 2) + 0.10 * np.abs(V[:, 0] / 0.0095); return V
tg = rbox("toggle", 0.0092, 0.0023, 0.0031, 0.0021, BRASS, CASE, 0.0007, (0, YF - 0.0072, ZT), deform=tog, dark=lambda V: np.zeros(len(V))); tg.rotation_euler = (0, math.radians(4), 0)
for sx, a in ((-1, 0.5), (1, 1.9)):
    s_ = shaft("screw", 0.0025, 0.0028, 0.0040, BRASS, sx * 0.0095, zl + 0.0084); sl = rbox("slit", 0.0023, 0.00035, 0.0003, 0.0001, BLACK, CASE, 0.002, (sx * 0.0095, YF - 0.0040, zl + 0.0084)); sl.rotation_euler = (math.pi / 2, a, 0)

# ── the glass of water, poured and not touched, on a leather coaster; the same at every seat ──
def tumbler(x, y, near=False, fill=0.066):
    r0, r1, h = 0.0310, 0.0365, 0.092; o = empty("tumbler", (x, y, 0.004)); ri = lambda z: r0 - 0.0016 + (r1 - r0) * z / h; T_ = 0.0085
    lathe("coaster", [(0, 0), (0, 0.047), (0.0035, 0.0475), (0.004, 0.0465), (0.004, 0)], CHAIR, 64, None, (x, y, 0))
    pr = [(0.0002, 0), (0.0002, r0 - 0.003), (0.0010, r0 - 0.0010), (0.0030, r0)] + [(z, r0 + (r1 - r0) * z / h) for z in np.linspace(0.006, h - 0.001, 14)] + [(h, r1 - 0.0004), (h + 0.0002, r1 - 0.0010), (h - 0.0002, r1 - 0.0016)]
    lathe("glass", pr + [(z, ri(z)) for z in np.linspace(h - 0.002, T_ + 0.004, 14)] + [(T_ + 0.0012, ri(T_) - 0.002), (T_, ri(T_) - 0.006), (T_, 0)], GLASS, 96 if near else 40, o)
    lathe("water", [(T_ + 0.0001, 0), (T_ + 0.0001, ri(T_) - 0.006), (T_ + 0.0013, ri(T_) - 0.0021)] + [(z, ri(z) - 0.0001) for z in np.linspace(T_ + 0.004, fill, 12)] + [(fill - 0.0007, ri(fill) - 0.0012), (fill - 0.0010, ri(fill) - 0.003), (fill - 0.0010, 0)], WATER, 96 if near else 40, o)
tumbler(-0.012, 1.17, True)

# ── the chairs: padded backs on polished arms, five seats a side; the nearest on the right is pulled out and turned ──
def back(V):
    """Lean, wrap and channels of a padded back."""
    V = V.copy(); x, y, z = V.T; ch = np.abs(np.sin((z + 0.30) * math.pi / 0.105)) ** 0.45; V[:, 1] = y * (0.72 + 0.30 * ch) - 0.045 * (1 - (x / 0.24) ** 2) + 0.055 * np.sin((z + 0.3) * 3.2); V[:, 0] = x * (1 - 0.10 * ((z + 0.3) / 0.6) ** 2); return V
def pad(V): V = V.copy(); V[:, 2] += 0.012 * (1 - (V[:, 0] / 0.25) ** 2) - 0.02 * np.clip(-V[:, 1] / 0.24, 0, 1) ** 3; return V
PARTS = {}
def chair(x, y, rz):
    o = empty("chair", (x, y, FL), rz)
    def put(n, mk):
        if n not in PARTS: PARTS[n] = mk(); PARTS[n].parent = o; return
        s = PARTS[n]; c = bpy.data.objects.new(n, s.data); sc.collection.objects.link(c); c.parent = o; c.location = s.location; c.rotation_euler = s.rotation_euler
        for md in s.modifiers: w = c.modifiers.new(md.name, md.type); w.merge_threshold = 1e-6
    def mb(): b = rbox("back", 0.24, 0.036, 0.31, 0.030, CHAIR, None, 0.010, (0, 0.235, 0.80), deform=back); b.rotation_euler = (math.radians(-9), 0, 0); return b
    put("back", mb); put("seat", lambda: rbox("seat", 0.25, 0.24, 0.045, 0.034, CHAIR, None, 0.012, (0, 0, 0.45), deform=pad))
    for s in (-1, 1):
        put("arm%d" % s, lambda: tube("arm", [(s * 0.262, 0.22, 0.44), (s * 0.268, -0.10, 0.44), (s * 0.275, -0.12, 0.655), (s * 0.275, 0.20, 0.672), (s * 0.252, 0.265, 0.70)], 0.012, ALU, None, flat=0.6)); put("armpad%d" % s, lambda: rbox("armpad", 0.022, 0.12, 0.010, 0.008, CHAIR, None, 0.03, (s * 0.275, 0.03, 0.676)))
    put("column", lambda: lathe("column", [(0.09, 0.03), (0.25, 0.03), (0.25, 0.018), (0.42, 0.018)], ALU, 32))
    for k in range(5): put("leg%d" % k, lambda: tube("leg", [(0, 0, 0.10), (0.30 * math.cos(k * 1.2566), 0.30 * math.sin(k * 1.2566), 0.075), (0.31 * math.cos(k * 1.2566), 0.31 * math.sin(k * 1.2566), 0.0)], 0.016, ALU))
RC = random.Random(5); SEATS = [1.55, 2.35, 3.15, 3.95, 4.75]
for i, y in enumerate(SEATS):
    chair(half_w(y) + (0.36 if i == 3 else 0.15) + RC.uniform(-.02, .02), y + 0.12, math.radians(-90) + (math.radians(38) if i == 3 else RC.uniform(-0.05, 0.22)))
    chair(-half_w(y) - 0.17 + RC.uniform(-.02, .02), y + 0.12, math.radians(90) + RC.uniform(-0.22, 0.05))
chair(0.10, TY1 + 0.30, math.radians(-32))                                                                  # the far head of the table
PAD = plain("notepad", "#35332f", 0.8)
for y in SEATS[1:]:
    for s in (-1, 1):
        w = half_w(y); a = RC.uniform(-0.06, 0.06); rbox("blotter", 0.105, 0.15, 0.003, 0.002, CHAIR, None, 0.05, (s * (w - 0.17), y + 0.12, 0.003)).rotation_euler = (0, 0, a); rbox("pad", 0.074, 0.105, 0.003, 0.0008, PAD, None, 0.05, (s * (w - 0.17), y + 0.12, 0.009)).rotation_euler = (0, 0, a + 0.02); tumbler(s * (w - 0.30), y + 0.36)

# ── the room: floor, ceiling, walls out of the light; a window wall in bronze frames ──
CARPET, WALL, FRAME = plain("carpet", "#17191b", 0.95, spec=0.1), plain("wall", "#2a2724", 0.8), plain("bronze", "#1a1b1b", 0.42, 0.4)
def slab(n, x0, x1, y0, y1, z0, z1, m): return rbox(n, (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2, 0.003, m, None, 5.0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
slab("floor", -4, 4, -3, WINY + 0.2, FL - 0.1, FL, CARPET); slab("ceiling", -4, 4, -3, WINY + 0.2, CEIL, CEIL + 0.1, WALL)
for x in (-3.1, 3.0): slab("wall", x - 0.05, x + 0.05, -3, WINY + 0.2, FL, CEIL, WALL)
slab("wall_back", -4, 4, -3.1, -3, FL, CEIL, WALL)
MULL = [-2.72, -1.22, 0.28, 1.78, 3.28]
for x in MULL: slab("mullion", x - 0.032, x + 0.032, WINY - 0.10, WINY + 0.05, FL, CEIL, FRAME); slab("cap", x - 0.020, x + 0.020, WINY - 0.115, WINY - 0.10, FL, CEIL, FRAME)
for z in (FL + 0.06, 1.55, CEIL - 0.05): slab("rail", -4, 4, WINY - 0.09, WINY + 0.05, z - 0.03, z + 0.03, FRAME)
mesh("glass_wall", [(-4, WINY, FL), (4, WINY, FL), (4, WINY, CEIL), (-4, WINY, CEIL)], [(0, 1, 2, 3)], pane(), smooth=False)

# ── the sheer blind at the left, stirring over the floor grille ──
nx, nz = 150, 40; X0, X1 = -1.30, -0.28; U, V_ = np.meshgrid(np.linspace(0, 1, nx + 1), np.linspace(0, 1, nz + 1)); hang = 1 - V_; HGT = CEIL - FL - 0.10
fold = lambda u: 0.040 * np.sin(2 * math.pi * 9 * u + 0.8 * np.sin(2 * math.pi * 2.3 * u)) + 0.014 * np.sin(2 * math.pi * 23 * u + 1)
base = np.stack([X0 + (X1 - X0) * U + 0.012 * np.cos(2 * math.pi * 9 * U), WINY - 0.24 + fold(U) * (0.75 + 0.25 * hang), FL + 0.03 + HGT * V_], -1)
i = np.arange((nx + 1) * (nz + 1)).reshape(nz + 1, nx + 1); cur = mesh("sheer", base.reshape(-1, 3), np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4), sheer())
cur.shape_key_add(name="rest"); SWAY = []
for n_, (amp, ku, kv, turns, pw) in enumerate(((0.30, 0.55, 0.9, 2, 1.0), (0.095, 1.6, 1.3, 3, 0.9))):                       # two travelling waves: whole turns a loop, larger toward the hem
    for q in (0, 1):
        ph = 2 * math.pi * (ku * U + kv * V_) + n_; w = amp * hang ** pw * (np.cos(ph) if q == 0 else np.sin(ph)); d = np.stack([0.95 * w * (0.35 + 0.65 * U), -0.85 * w - 0.02 * hang, 0 * w], -1); k = cur.shape_key_add(name="w%d%d" % (n_, q)); k.data.foreach_set("co", (base + d).ravel().astype(np.float32)); k.slider_min = -1; SWAY.append((k, turns, q))
def sway_at(f, turns, q): a = 2 * math.pi * turns * (f - 1) / NF; return math.cos(a) if q == 0 else math.sin(a)

# ── the city: placed by the angles at which the lens sees it (tangents) ──
CAM0 = Vector((-0.33, -0.14, 0.190)); LENS, FSTOP = 75, 9.0

class City:
    def __init__(s): s.v, s.f, s.uv, s.k, s.m = [], [], [], [], []
    def prism(s, pts0, z0, pts1, z1, kind, off):
        """A storey stack: outline pts0 at z0 to pts1 at z1, uv in metres along the wall."""
        n = len(pts0); b = len(s.v); s.v += [(x, y, z0) for x, y in pts0] + [(x, y, z1) for x, y in pts1]; run = 0.0
        for i in range(n):
            j = (i + 1) % n; w = math.dist(pts0[i], pts0[j]); s.f.append((b + i, b + j, b + n + j, b + n + i)); s.uv += [(off + run, z0 - GROUND), (off + run + w, z0 - GROUND), (off + run + w, z1 - GROUND), (off + run, z1 - GROUND)]; run += w; s.k += [kind] * 4; s.m.append(0)
        s.f.append(tuple(range(b + n, b + 2 * n))); s.uv += [(0, 0)] * n; s.k += [kind] * n; s.m.append(1)
C = City(); GRID = math.radians(33)
def outline(x, y, w, d, cut=0.0, rot=GRID, sx=1.0, dx=0.0):
    w *= sx; d *= sx; c = cut * min(w, d); p = [(-w / 2 + c, -d / 2), (w / 2 - c, -d / 2), (w / 2, -d / 2 + c), (w / 2, d / 2 - c), (w / 2 - c, d / 2), (-w / 2 + c, d / 2), (-w / 2, d / 2 - c), (-w / 2, -d / 2 + c)] if cut else [(-w / 2, -d / 2), (w / 2, -d / 2), (w / 2, d / 2), (-w / 2, d / 2)]
    ca, sa = math.cos(rot), math.sin(rot); return [(x + (a + dx) * ca - b * sa, y + (a + dx) * sa + b * ca) for a, b in p]
def tower(tx, top, dist, tw, style, lit=0.10, rot=GRID):
    """tx, top, tw: where it stands, how high it reaches and how wide it looks, as tangents from the lens."""
    q = dist; x, y = CAM0.x + tx * q, CAM0.y + dist; h = CAM0.z + top * q; w = tw * q / (abs(math.cos(rot)) + 0.7 * abs(math.sin(rot))); d = 0.7 * w; o = R.randrange(1000) * 7.5 * 3
    kind = (R.choice((0.0, 0.0, 0.35, 0.8)), R.random(), lit, 1.0); H = h - GROUND; O = lambda *a, **k: outline(x, y, w, d, *a, rot=rot, **k); g = GROUND
    solid = (0.0, 0.0, 0.0, 1.0)
    if style == "slab": C.prism(O(), g, O(), h - 3, kind, o); C.prism(O(sx=1.015), h - 3, O(sx=1.015), h - 1.5, solid, o); C.prism(O(sx=0.45, dx=w * 0.12), h - 1.5, O(sx=0.45, dx=w * 0.12), h + 4.5, solid, o); C.prism(O(sx=0.14, dx=-w * 0.3), h - 1.5, O(sx=0.14, dx=-w * 0.3), h + 2.5, solid, o)
    if style == "step":
        for a, b, s_ in ((0, 0.62, 1.0), (0.62, 0.84, 0.80), (0.84, 0.95, 0.58), (0.95, 1.0, 0.30)): C.prism(O(0.10, sx=s_), g + H * a, O(0.10, sx=s_), g + H * b, kind, o); C.prism(O(0.10, sx=s_ * 1.03), g + H * b - 1.2, O(0.10, sx=s_ * 1.03), g + H * b, solid, o)
    if style == "wedge":
        C.prism(O(), g, O(), g + H * 0.86, kind, o); p0 = O(); p1 = O(sx=1.0); b = len(C.v); z0, z1, z2 = g + H * 0.86, h, g + H * 0.90; C.v += [(px, py, z0) for px, py in p0] + [(px, py, z) for (px, py), z in zip(p1, (z2, z1, z1, z2))]
        for i in range(4): j = (i + 1) % 4; C.f.append((b + i, b + j, b + 4 + j, b + 4 + i)); wl = math.dist(p0[i], p0[j]); C.uv += [(o, z0 - g), (o + wl, z0 - g), (o + wl, H), (o, H)]; C.k += [kind] * 4; C.m.append(0)
        C.f.append((b + 4, b + 5, b + 6, b + 7)); C.uv += [(0, 0)] * 4; C.k += [solid] * 4; C.m.append(1)
    if style == "taper": C.prism(O(0.22), g, O(0.22), g + H * 0.45, kind, o); C.prism(O(0.22), g + H * 0.45, O(0.22, sx=0.74), g + H * 0.95, kind, o); C.prism(O(0.22, sx=0.70), g + H * 0.95, O(0.22, sx=0.60), h, solid, o)
    if style == "twin": C.prism(O(sx=1.0), g, O(sx=1.0), g + H * 0.90, kind, o); C.prism(O(sx=0.46, dx=-w * 0.26), g + H * 0.90, O(sx=0.46, dx=-w * 0.26), h, kind, o); C.prism(O(sx=0.40, dx=w * 0.28), g + H * 0.90, O(sx=0.40, dx=w * 0.28), g + H * 0.955, solid, o)
    if style in ("step", "taper"): r = 0.0010 * q; C.prism([(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)], h, [(x - r / 3, y - r / 3), (x + r / 3, y - r / 3), (x + r / 3, y + r / 3), (x - r / 3, y + r / 3)], h + H * 0.13, solid, o)
FACADE, ROOF, STREET = haze(facade(), AIR), haze(plain("roofs", "#1d2225", 0.9, spec=0.2), AIR), haze(plain("streets", "#12171a", 0.95, spec=0.1), AIR)
CITY = [(0.165, 0.052, 900, 0.034, "step", .11), (0.115, 0.030, 700, 0.040, "slab", .13), (0.215, 0.034, 640, 0.046, "twin", .12), (0.070, 0.044, 1150, 0.026, "taper", .11), (0.030, 0.016, 850, 0.036, "slab", .13), (0.138, 0.034, 1500, 0.020, "wedge", .07), (0.090, 0.040, 1700, 0.018, "slab", .05), (0.190, 0.040, 1600, 0.020, "taper", .05),
    (-0.010, 0.036, 1300, 0.024, "wedge", .09), (-0.045, 0.022, 900, 0.038, "twin", .12), (-0.080, 0.047, 1300, 0.024, "step", .09), (-0.115, 0.018, 1000, 0.036, "slab", .12), (-0.150, 0.040, 1250, 0.026, "taper", .09), (-0.185, 0.020, 800, 0.040, "slab", .12), (-0.225, 0.042, 1150, 0.028, "step", .10), (0.255, 0.028, 900, 0.040, "slab", .1), (-0.26, 0.026, 750, 0.040, "twin", .1)]
for t in CITY: tower(*t)
for i in range(46): d_ = R.uniform(1800, 3600); tower(-0.31 + i * 0.0138 + R.uniform(-.005, .005), R.uniform(0.002, 0.024), d_, R.uniform(0.010, 0.022), R.choice(("slab", "slab", "step", "wedge", "twin")), 0.03)
for i in range(34): d_ = R.uniform(430, 800); tower(-0.31 + i * 0.0186 + R.uniform(-.005, .005), R.uniform(-0.045, -0.006), d_, R.uniform(0.022, 0.042), R.choice(("slab", "slab", "twin", "step")), 0.10)
me = bpy.data.meshes.new("city"); me.from_pydata(C.v, [], C.f); me.materials.append(FACADE); me.materials.append(ROOF); me.polygons.foreach_set("material_index", C.m)
uvl = me.uv_layers.new(name="UVMap"); uvl.data.foreach_set("uv", np.array(C.uv, dtype=np.float32).ravel()); ca = me.color_attributes.new("kind", 'FLOAT_COLOR', 'CORNER'); ca.data.foreach_set("color", np.array(C.k, dtype=np.float32).ravel()); me.update()
FACADE.cycles.emission_sampling = ROOF.cycles.emission_sampling = STREET.cycles.emission_sampling = 'NONE'
city = bpy.data.objects.new("city", me); sc.collection.objects.link(city); city.visible_diffuse = city.visible_shadow = False
gr = mesh("ground", [(-9000, 60, GROUND), (9000, 60, GROUND), (9000, 16000, GROUND), (-9000, 16000, GROUND)], [(0, 1, 2, 3)], STREET, smooth=False); gr.visible_diffuse = gr.visible_shadow = False

# ── light ────────────────────────────────────────────────────────────────────
def area(name, col, energy, size, loc, target, sy=None, spread=None):
    l = bpy.data.lights.new(name, 'AREA'); l.color = col; l.energy = energy; l.shape = 'RECTANGLE'; l.size = size; l.size_y = sy or size
    if spread: l.spread = math.radians(spread)
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
WINL = 85.0
wl = area("window_light", (0.52, 0.76, 1.0), WINL, 5.6, (0, WINY + 0.12, 0.75), (0, 0, 0.3), sy=2.4); wl.visible_glossy = False; wl.visible_camera = wl.visible_transmission = False     # the dusk for matt surfaces; mirrors see the real sky and city
key = area("key", (1.0, 0.76, 0.52), 4.2, 0.22, (-1.02, 0.60, 0.62), (-0.34, 0.96, 0.02), sy=0.22, spread=60)               # a warm wall lamp behind the chair at the head
cardl = area("card", (1.0, 0.82, 0.62), 1.6, 0.5, (-0.88, -0.10, 0.34), (-0.33, 0.92, 0.02), sy=0.25)                              # what the brass mirrors
area("side_cool", (0.55, 0.78, 1.0), 11.0, 0.8, (1.9, 0.55, 0.75), (-0.3, 1.05, 0.03), sy=1.0)                                 # the dusk from the glazed corridor on the right
only = bpy.data.collections.new("brass_only"); [only.objects.link(o) for o in bpy.data.objects if o.type == 'MESH' and o.data.materials and o.data.materials[0] == BRASS]; cardl.light_linking.receiver_collection = only
PL = []
for x, y in ((0.0, 5.1), (0.75, 3.3), (-0.75, 4.3)): PL.append(area("down", (1.0, 0.76, 0.52), 8.0, 0.16, (x, y, CEIL - 0.03), (x * 1.05, y + 0.35, 0.1), spread=75)); PL[-1].visible_glossy = PL[-1].visible_transmission = False
for y in (2.0, 3.4, 4.8): PL.append(area("pool", (1.0, 0.74, 0.50), 5.0, 0.26, (0, y, CEIL - 0.03), (0, y, 0), spread=95)); PL[-1].visible_glossy = PL[-1].visible_transmission = False
wash = area("wash", (1.0, 0.80, 0.58), 12.0, 0.5, (-0.68, 6.25, CEIL - 0.03), (-0.80, WINY - 0.2, 0.25), sy=0.12, spread=80); wash.visible_glossy = wash.visible_transmission = False      # a ceiling washer on the blind, so that its folds show

# ── the sky: a dusk gradient, clouds in two drifting layers ──
wd = bpy.data.worlds.new("w"); sc.world = wd; wd.use_nodes = True; N, L = wd.node_tree.nodes, wd.node_tree.links
D = N.new("ShaderNodeTexCoord").outputs["Generated"]; s = sep(N, L, D); el = s[2]
rp = N.new("ShaderNodeValToRGB"); L.new(rng(N, L, el, -0.05, 0.95, 0.0, 1.0), rp.inputs[0]); cr = rp.color_ramp; cr.interpolation = 'EASE'
STOPS = [(0.0, "#4a4a44"), (0.052, "#a58c66"), (0.080, "#94896d"), (0.115, "#758385"), (0.20, "#71899a"), (0.36, "#546f80"), (1.0, "#2e4654")]
while len(cr.elements) < len(STOPS): cr.elements.new(0.5)
for e, (p, c) in zip(cr.elements, STOPS): e.position = p; e.color = lin(c)
LAY, tot = [], None
for q in (0, 1):
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1.0, 1.0, 5.5); L.new(D, mp.inputs[0]); n_ = noise(N, L, mp.outputs[0], 9.0, 5.0, 0.55); w = N.new("ShaderNodeValue"); LAY.append((mp, w)); t = mth(N, L, 'MULTIPLY', mth(N, L, 'SUBTRACT', n_, 0.5), w.outputs[0]); tot = t if tot is None else mth(N, L, 'ADD', tot, t)
cl = mth(N, L, 'ADD', tot, 0.5); L.new(mix(N, L, mth(N, L, 'MULTIPLY', rng(N, L, cl, 0.42, 0.62, 0.0, 0.85), rng(N, L, el, 0.012, 0.07, 0.45, 1.0)), rp.outputs[0], lin("#2a373e")), N["Background"].inputs[0])
GAPV, GAPW = N.new("ShaderNodeValue"), N.new("ShaderNodeValue")      # a thin place in the cloud: a paler band that climbs the sky, so its reflection comes down the table
gz = mth(N, L, 'DIVIDE', mth(N, L, 'SUBTRACT', mth(N, L, 'LOGARITHM', mth(N, L, 'MAXIMUM', el, 0.004), math.e), GAPV.outputs[0]), 0.38); gap = mth(N, L, 'ADD', 1.0, mth(N, L, 'MULTIPLY', GAPW.outputs[0], mth(N, L, 'EXPONENT', mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', gz, gz), -1.0))))
lp = N.new("ShaderNodeLightPath"); L.new(mth(N, L, 'MULTIPLY', mth(N, L, 'MULTIPLY', 0.8, gap), mth(N, L, 'SUBTRACT', 1.0, mth(N, L, 'MULTIPLY', lp.outputs["Is Diffuse Ray"], 0.97))), N["Background"].inputs[1]); wd.cycles.sampling_method = 'NONE'
DRIFT = 0.16
def cloud_at(f, q):
    """Layer q slides DRIFT over the loop and jumps back while its weight is nil; the weights keep the contrast even."""
    t = ((f - 1) / NF + 0.5 * q) % 1.0; w = math.sin(math.pi * t) ** 2; o = 1 - w; n_ = math.sqrt(w * w + o * o); return (0.7 * q + DRIFT * (t - 0.5), 0.31 * q, 1.7 * q), w / n_
sweep = area("sweep", (0.78, 0.90, 1.0), 1.0, 1.1, (0, 3, 1.95), (0, 3, 0), sy=0.8, spread=50); sweep.visible_glossy = sweep.visible_transmission = False; SWEEP = 20.0
def gap_at(f):
    """The passing light, once a loop: where it lies on the table (metres from the lens) and how strong it is (never quite nil)."""
    t = ((f - 1) / NF + 0.12) % 1.0; d = 5.6 * (0.75 / 5.6) ** t; return d, max(1e-5, math.sin(math.pi * t) ** 2)
def dusk_at(f): a = 2 * math.pi * (f - 1) / NF; return 1.0 + 0.16 * math.sin(a + 0.7) + 0.06 * math.sin(2 * a + 2.0)

# ── camera: a closed ellipse; everything is keyed on every frame, past both ends of the loop ──
cam = bpy.data.cameras.new("cam"); cam.sensor_width = 36; cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.clip_start = 0.02; cam.clip_end = 20000
co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co; cam.lens = LENS; cam.dof.aperture_fstop = FSTOP
AIM = Vector((-0.236, 1.0, 0.120)); FOCUS = Vector((-0.27, 0.905, 0.02))
def cam_at(f):
    ph = 2 * math.pi * (f - 1) / NF; push = 0.5 - 0.5 * math.cos(ph)
    loc = CAM0 + Vector((0.022 * math.sin(ph), 0.030 * push, 0.006 * push)); rot = (AIM - loc).to_track_quat('-Z', 'Y'); return loc, rot.to_euler(), (FOCUS - loc).dot(rot @ Vector((0, 0, -1)))
if A.loop_only:
    a, b = cam_at(1), cam_at(NF + 1); print("camera |301-1| %.2e m, %.2e rad" % ((a[0] - b[0]).length, max(abs(x - y) for x, y in zip(a[1], b[1])))); print("sheer", max(abs(sway_at(301, t, q) - sway_at(1, t, q)) for _, t, q in SWAY), "clouds", [abs(cloud_at(301, q)[1] - cloud_at(1, q)[1]) for q in (0, 1)], "dusk", abs(dusk_at(301) - dusk_at(1))); raise SystemExit(0)
prev = None
for f in range(-4, NF + 8):
    loc, rot, fd = cam_at(f)
    if prev: rot.make_compatible(prev)
    prev = rot.copy(); co.location = loc; co.rotation_euler = rot; cam.dof.focus_distance = fd; co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f); cam.dof.keyframe_insert("focus_distance", frame=f)
    for k, t, q in SWAY: k.value = sway_at(f, t, q); k.keyframe_insert("value", frame=f)
    for q, (mp, w) in enumerate(LAY): o, g = cloud_at(f, q); mp.inputs["Location"].default_value = o; mp.inputs["Location"].keyframe_insert("default_value", frame=f); w.outputs[0].default_value = g; w.outputs[0].keyframe_insert("default_value", frame=f)
    d, g = gap_at(f); GAPV.outputs[0].default_value = math.log(math.sin(math.atan(CAM0.z / d))); GAPV.outputs[0].keyframe_insert("default_value", frame=f); GAPW.outputs[0].default_value = 1.1 * g; GAPW.outputs[0].keyframe_insert("default_value", frame=f); sweep.location = (0, CAM0.y + d, 1.95); sweep.keyframe_insert("location", frame=f); sweep.rotation_euler = (0, 0, 0); sweep.data.energy = SWEEP * g; sweep.data.keyframe_insert("energy", frame=f)
    wl.data.energy = WINL * dusk_at(f); wl.data.keyframe_insert("energy", frame=f)

# ── render ───────────────────────────────────────────────────────────────────
sc.render.fps = FPS; sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.render.engine = 'CYCLES'; cy = sc.cycles; cy.device = 'CPU'
cy.samples = A.samples; cy.sample_clamp_indirect = 6.0; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.045; cy.adaptive_min_samples = 0
cy.use_denoising = True; cy.denoiser = 'OPENIMAGEDENOISE'; cy.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; cy.denoising_prefilter = 'ACCURATE'
cy.max_bounces = 8; cy.diffuse_bounces = 1; cy.glossy_bounces = 2; cy.transmission_bounces = 7; cy.transparent_max_bounces = 10
cy.caustics_reflective = cy.caustics_refractive = False; cy.blur_glossy = 0.5; cy.use_light_tree = False; cy.seed = A.seed
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
if A.threads: sc.render.threads_mode = 'FIXED'; sc.render.threads = A.threads
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
if A.border:
    sc.render.use_border = True; sc.render.use_crop_to_border = True
    sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = [float(v) for v in A.border.split(",")]
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '8'
sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = 0.5
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
os.makedirs(A.out, exist_ok=True)
for f in range(A.start, A.end + 1, A.step):
    sc.frame_set(f); sc.render.filepath = os.path.join(A.out, "frame_%04d.png" % f)
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print("FRAME %d  %.1f s  %dx%d samples=%d" % (f, time.time() - t0, W, H, A.samples), flush=True)
