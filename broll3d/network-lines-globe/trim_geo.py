"""Run after build_geo.py: drops the land that is never in the picture and rounds what is kept, so geo/globe.npz stays under the repo's 2 MB a file.

Kept: every triangle that is in the frame (with a margin) and not behind the globe in any fifth frame of the loop, and the land round each pin (the
wires start from its height). Usage: <python with bpy> trim_geo.py"""
import os, sys, lzma, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); F = os.path.join(HERE, "geo", "globe.npz")
src = open(os.path.join(HERE, "scene.py")).read().split("# ── render ─")[0]
sys.argv = ["scene.py", "--out", "/tmp/unused", "--preview"]; g = {"__file__": os.path.join(HERE, "scene.py"), "__name__": "scene"}; exec(compile(src, "scene.py", "exec"), g)
sc, co_, land, lp, lh, ld, lt = (g[k] for k in ("sc", "co", "land", "lp", "lh", "ld", "lt"))
import bpy
W, H = 960, 540; sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
v = np.empty(len(lp) * 3, np.float32); land.data.vertices.foreach_get("co", v); v = v.reshape(-1, 3).astype(np.float64); c = v[lt].mean(1); keep = np.zeros(len(lt), bool); M = 1.12
for f in range(1, 301, 5):
    sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); m = np.array(land.evaluated_get(dg).matrix_world); cam = co_.evaluated_get(dg); w = c @ m[:3, :3].T + m[:3, 3]; n = (c / np.linalg.norm(c, axis=1)[:, None]) @ m[:3, :3].T
    P = np.array(cam.calc_matrix_camera(dg, x=W, y=H)) @ np.array(cam.matrix_world.inverted()); q = np.c_[w, np.ones(len(w))] @ P.T; s = q[:, :2] / q[:, 3:]; e = np.array(cam.matrix_world)[:3, 3] - w; e /= np.linalg.norm(e, axis=1)[:, None]
    keep |= (q[:, 3] > 0) & (abs(s) < M).all(1) & ((e * n).sum(1) > -0.26)
pc = lp[lt].mean(1)
for lo, la in g["HUB"].values(): keep |= np.hypot(*(pc - g["unit2plane"](g["unit"](lo, la)[None])[0]).T) < 9
T = lt[keep]; u = np.unique(T); new = np.full(len(lp), -1); new[u] = np.arange(len(u)); T = new[T]; p, h, d = lp[u], lh[u], ld[u]; print("triangles", len(lt), "->", len(T), "points", len(lp), "->", len(u))
T = T[np.lexsort((T[:, 1], T[:, 0]))]; r = lambda a, s: np.round(a * s).astype(np.int64)
cols = [r(p[:, 0], 250), r(p[:, 1], 250), r(h, 1000), r(d, 100), T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]]
raw = b"".join(np.ascontiguousarray(np.diff(a, prepend=0).astype("<i4")).view(np.uint8).reshape(-1, 4).T.tobytes() for a in cols); z = np.frombuffer(lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME), np.uint8)
np.savez(F, z=z, n=np.array([len(u), len(T)]), cfg=np.load(F)["cfg"], scale=np.array([250.0, 1000.0, 100.0])); print(os.path.getsize(F))
