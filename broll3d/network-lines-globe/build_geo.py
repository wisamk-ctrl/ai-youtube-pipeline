"""Builds geo/globe.npz and geo/coast.png for scene.py: the cast land plates of the globe and the distance to the coast for the sea.

Land and lakes: Natural Earth 1:10m (public domain; github.com/nvkelso/natural-earth-vector). Heights: AWS open Terrain Tiles, zoom 4 (SRTM, GMTED2010,
ETOPO1). Needs shapely, scipy, numpy, pillow. Physical coastlines only: no borders, no names.
All work is done in a stereographic plane centred on (LAT0, LON0), which keeps angles, so an inset is even all round; unit: mm on a globe of R mm.
"""
import json, os, sys, numpy as np, shapely
from shapely.geometry import shape, Point, Polygon
from shapely.ops import transform, unary_union
from scipy.spatial import Delaunay, cKDTree
from scipy.ndimage import gaussian_filter, map_coordinates
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.join(HERE, "geo_src"); OUT = os.path.join(HERE, "geo")
R, LAT0, LON0, CAP = 600.0, 24.0, 50.0, 112.0
THICK, RELIEF = 4.6, 7.0
p0, l0 = np.radians(LAT0), np.radians(LON0)
def fwd(lon, lat, z=None):
    lo, la = np.radians(np.asarray(lon, float)) - l0, np.radians(np.asarray(lat, float)); c = np.sin(p0) * np.sin(la) + np.cos(p0) * np.cos(la) * np.cos(lo)
    k = 2 * R / (1 + np.maximum(c, -0.98)); return k * np.cos(la) * np.sin(lo), k * (np.cos(p0) * np.sin(la) - np.sin(p0) * np.cos(la) * np.cos(lo))
def inv(x, y):
    r = np.hypot(x, y); c = 2 * np.arctan(r / (2 * R)); r = np.where(r < 1e-9, 1e-9, r)
    la = np.arcsin(np.clip(np.cos(c) * np.sin(p0) + y * np.sin(c) * np.cos(p0) / r, -1, 1)); lo = l0 + np.arctan2(x * np.sin(c), r * np.cos(p0) * np.cos(c) - y * np.sin(p0) * np.sin(c)); return np.degrees(lo), np.degrees(la)
RMAX = 2 * R * np.tan(np.radians(CAP / 2)); disc = Point(0, 0).buffer(RMAX, 128)
def load(n, keep=lambda p: True):
    gs = []
    for f in json.load(open(os.path.join(SRC, n)))["features"]:
        if not keep(f["properties"]): continue
        g = shape(f["geometry"])
        for q in (g.geoms if hasattr(g, "geoms") else [g]):
            q = q.segmentize(0.4); ln, la = np.asarray(q.exterior.coords)[:, :2].T; lo, l = np.radians(ln) - l0, np.radians(la)
            c = np.sin(p0) * np.sin(l) + np.cos(p0) * np.cos(l) * np.cos(lo)
            if c.max() < np.cos(np.radians(CAP)): continue                       # behind the globe
            if c.min() < -0.94:                                                     # reaches the far point: cut it off before projecting
                q = q.intersection(shapely.box(LON0 - 128, -62, LON0 + 128, 89.9))
            for s in (q.geoms if hasattr(q, "geoms") else [q]):
                if s.geom_type == "Polygon": gs.append(transform(fwd, s).buffer(0))
    return unary_union(gs).intersection(disc)
land = load("ne_10m_land.geojson"); print("land", land.area, flush=True)
lakes = load("ne_10m_lakes.geojson"); big = [g for g in getattr(lakes, "geoms", [lakes]) if g.area > 45]; print("lakes kept", len(big))
land = land.difference(unary_union(big))
# what a foundry can cast: no slit or spike under about 0.8 mm, no island under about 3 mm2
r = 0.42; land = land.simplify(0.12).buffer(r, 4).buffer(-2 * r, 4).buffer(r, 4)
land = unary_union([Polygon(g.exterior, [h for h in g.interiors if Polygon(h).area > 6]) for g in getattr(land, "geoms", [land]) if g.area > 3.2]); print("parts", len(land.geoms), flush=True)
# rings: (inset mm, height above the sea mm)
RINGS = [(0.0, -1.0), (0.38, THICK - 1.15), (0.75, THICK - 0.45), (1.35, THICK - 0.08), (2.1, THICK)]
pts, hts = [], []
for ins, h in RINGS:
    g = land if ins == 0 else land.buffer(-ins, 4)
    g = g.simplify(0.05); step = 0.62 if ins < 1 else 0.9
    ps = [q for q in getattr(g, "geoms", [g]) if q.area > 0.05 and (np.hypot(q.centroid.x, q.centroid.y) < 1450 or q.area > 2000)]
    for q in ps:
        for ring in [q.exterior] + list(q.interiors):
            c = np.asarray(ring.coords)[:, :2]; st = step * (1.0 if np.hypot(*c[0]) < 1100 else 2.0); sg = np.hypot(*np.diff(c, axis=0).T); L = np.r_[0, np.cumsum(sg)]; n = max(6, int(L[-1] / st)); t = np.arange(n) / n * L[-1]
            pts.append(np.stack([np.interp(t, L, c[:, 0]), np.interp(t, L, c[:, 1])], 1)); hts.append(np.full(n, h))
edge = np.concatenate(pts); eh = np.concatenate(hts); r0 = np.concatenate([p for p, h in zip(pts, hts) if h[0] < 0]); print("edge points", len(edge), flush=True)
kd = cKDTree(r0)
def hexgrid(s, rad):
    n = int(rad / s) + 2; i, j = np.meshgrid(np.arange(-n, n + 1), np.arange(-int(n * 1.16), int(n * 1.16) + 1)); g = np.stack([(i + 0.5 * (j % 2)).ravel() * s, j.ravel() * s * 0.866], 1); return g[np.hypot(*g.T) < rad]
fine = hexgrid(1.45, 600.0); co = hexgrid(3.4, RMAX - 1); co = co[np.hypot(*co.T) > 600.0]; grid = np.concatenate([fine, co]); d, _ = kd.query(grid)
grid = grid[(d > 2.7)]; shapely.prepare(land); grid = grid[shapely.contains_xy(land, grid[:, 0], grid[:, 1])]; print("grid", len(grid), flush=True)
P = np.concatenate([edge, grid]); hs = np.concatenate([eh, np.full(len(grid), THICK)])
T = Delaunay(P).simplices; ce = P[T].mean(1); ok = shapely.contains_xy(land.buffer(0.02), ce[:, 0], ce[:, 1]); T = T[ok]
a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]; ar = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); T[ar < 0] = T[ar < 0][:, ::-1]; T = T[np.abs(ar) > 1e-5]; print("tris", len(T), flush=True)
# heights
dem = np.zeros((4096, 4096), np.float32)
for x in range(16):
    for y in range(16): q = np.asarray(Image.open(os.path.join(SRC, "dem", "4_%d_%d.png" % (x, y))).convert("RGB"), np.float32); dem[y * 256:y * 256 + 256, x * 256:x * 256 + 256] = q[..., 0] * 256 + q[..., 1] + q[..., 2] / 256 - 32768
dem = np.clip(dem, 0, 7000); soft = gaussian_filter(dem, 1.3, mode="wrap"); wide = gaussian_filter(dem, 14, mode="wrap")
def at(im, lon, lat):
    X = ((lon + 180) % 360) / 360 * 4096 - 0.5; la = np.radians(np.clip(lat, -84, 84)); Y = (1 - np.arcsinh(np.tan(la)) / np.pi) / 2 * 4096 - 0.5; return map_coordinates(im, [Y, X], order=1, mode="wrap")
lon, lat = inv(P[:, 0], P[:, 1]); e = at(soft, lon, lat); w = at(wide, lon, lat)
rel = np.clip((np.maximum(e, 0) / 5200) ** 0.72 * 0.75 + np.clip((e - w) / 2900, -0.18, 0.42) * np.clip((e - 250) / 1300, 0.12, 1.0), -0.10, 1.25) * RELIEF
dist, _ = kd.query(P); s = np.clip((dist - 0.9) / 5.0, 0, 1); s = s * s * (3 - 2 * s); hgt = hs + rel * s
def pack(p, h, d, t):  # rows of neighbours, then differences, then bytes grouped by place: 5 MB instead of 19
    import lzma
    o = np.lexsort((p[:, 0], np.round(p[:, 1] / 1.3).astype(int))); inv_ = np.empty(len(o), np.int64); inv_[o] = np.arange(len(o)); p, h, d, t = p[o], h[o], d[o], inv_[t]
    k = t.argmin(1); t = np.stack([t[np.arange(len(t)), (k + i) % 3] for i in range(3)], 1); t = t[np.lexsort((t[:, 1], t[:, 0]))]; w = lambda a, s: np.round(a.astype(np.float32) * s).astype(np.int64)
    cols = [w(p[:, 0], 500), w(p[:, 1], 500), w(h, 2000), w(d, 500), t[:, 0], t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]]
    raw = b"".join(np.ascontiguousarray(np.diff(c, prepend=0).astype("<i4")).view(np.uint8).reshape(-1, 4).T.tobytes() for c in cols)
    return np.frombuffer(lzma.compress(raw, preset=6), np.uint8), np.array([len(p), len(t)])
z_, n_ = pack(P, hgt, np.minimum(dist, 60), T)
np.savez(os.path.join(OUT, "globe.npz"), z=z_, n=n_, cfg=np.array([R, LAT0, LON0, CAP, RMAX, THICK]))
# distance to the coast on the sea side, for dust and the darkened foot: 0..16 mm in 8 bits
N = 4096; ax = (np.arange(N) + 0.5) / N * 2 * RMAX - RMAX; im = np.zeros((N, N), np.uint8)
for j in range(0, N, 256):
    X, Y = np.meshgrid(ax, -ax[j:j + 256]); dd, _ = kd.query(np.stack([X.ravel(), Y.ravel()], 1), distance_upper_bound=16.0); im[j:j + 256] = np.clip(np.where(np.isfinite(dd), dd, 16) / 16 * 255, 0, 255).reshape(X.shape)
Image.fromarray(im).save(os.path.join(OUT, "coast.png"), optimize=True)
# a flat check picture
S = 0.75; g = Image.new("L", (1500, 1500), 40); D = ImageDraw.Draw(g); order = np.hypot(*ce[ok][:len(T)].T) < 990
q = P * [S, -S] + 750; v = np.clip(90 + (hgt[T].mean(1) - THICK) * 24, 60, 255).astype(int)
for t, k in zip(T, v):
    if abs(q[t[0]] - 750).max() < 760: D.polygon([tuple(q[i]) for i in t], fill=int(k))
g.save(os.path.join(OUT, "_check.png")); print("done")
