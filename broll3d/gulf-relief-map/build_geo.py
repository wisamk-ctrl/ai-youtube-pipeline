"""Build the geography textures for gulf-relief-map from PyPI-installed data only.

Data sources (all installed with pip, nothing downloaded from elsewhere):
  - global-land-mask 1.0.0  (GLOBE 1 km land/sea mask)      -> coastline / land mask
  - basemap-data-hires 2.0.0 (countries_h.dat, GSHHS/WDB II) -> country borders
  - basemap-data 2.0.0       (etopo1.jpg, ETOPO1 hypsometric tint + hillshade)
                                                             -> approximate relief (from tint hue)
Run once:  python3 build_geo.py   (writes geo/*.png next to this file)
"""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from global_land_mask import globe
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "geo")
os.makedirs(OUT, exist_ok=True)
import mpl_toolkits.basemap_data as _bd
BD = list(_bd.__path__)[0]

# Region and projection (equirectangular, x scaled by cos of the central latitude)
LON0, LON1, LAT0, LAT1 = 34.0, 61.0, 12.0, 32.5
LATC = 22.0
KX = math.cos(math.radians(LATC))
TW = 4096
TH = int(round(TW * (LAT1 - LAT0) / ((LON1 - LON0) * KX)))


def lonlat_grid(w, h):
    lon = LON0 + (np.arange(w) + 0.5) / w * (LON1 - LON0)
    lat = LAT1 - (np.arange(h) + 0.5) / h * (LAT1 - LAT0)
    return np.meshgrid(lon, lat)


def to_px(lon, lat, w, h):
    return ((lon - LON0) / (LON1 - LON0) * w, (LAT1 - lat) / (LAT1 - LAT0) * h)


def main():
    print("texture", TW, TH)
    # ---------------- land mask (supersampled x2 then box-filtered for soft edges)
    LON, LAT = lonlat_grid(TW * 2, TH * 2)
    land = globe.is_land(LAT, LON).astype(np.float32)
    land = land.reshape(TH, 2, TW, 2).mean(axis=(1, 3))
    # (land mask is kept in grids.npz at mesh resolution; no separate image needed)

    # ---------------- relief proxy from ETOPO1 tint
    et = np.asarray(Image.open(os.path.join(BD, "etopo1.jpg")).convert("RGB")).astype(np.float32) / 255
    s = et.shape[1] / 360.0
    # crop the source at its native 4 arc-min resolution (+margin), estimate elevation there
    xa, xb = int((LON0 - 2 + 180) * s), int((LON1 + 2 + 180) * s)
    ya, yb = int((90 - LAT1 - 2) * s), int((90 - LAT0 + 2) * s)
    rgb = et[ya:yb, xa:xb]
    rgb = np.stack([ndimage.gaussian_filter(rgb[..., c], 1.2) for c in range(3)], -1)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx = rgb.max(-1); mn = rgb.min(-1); d = mx - mn + 1e-6
    hue = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    # ETOPO tint calibrated on known points (Kuwait 50 m, Riyadh 600 m, Hejaz 2000 m, Asir 3000 m):
    # green = coastal lowland, pale yellow = low desert, tan = plateau, dark ochre = mountains
    e = 0.12 + 0.88 * np.clip((0.92 - mx) / 0.42, 0, 1)
    e = e * np.clip((72.0 - hue) / 22.0, 0, 1) + 0.03
    e = ndimage.gaussian_filter(e, 2.6)                 # hide JPEG 8x8 chroma blocks
    # resample to texture grid
    LONt, LATt = lonlat_grid(TW, TH)
    fx = (LONt + 180) * s - 0.5 - xa
    fy = (90 - LATt) * s - 0.5 - ya
    e = ndimage.map_coordinates(e.astype(np.float32), [fy, fx], order=3)
    coastramp = np.clip(ndimage.gaussian_filter(land, 10.0) * 1.25, 0, 1)
    elev = np.clip(e, 0, 1) * coastramp * (land > 0.02)
    elev = ndimage.gaussian_filter(elev, 1.5)
    elev = elev / max(elev.max(), 1e-6)
    # (the shader reads the elevation from the mesh grid in grids.npz; no separate height texture)

    # micro relief detail from the basemap shaded-relief image (high-pass of its hillshade)
    sr = np.asarray(Image.open(os.path.join(BD, "shadedrelief.jpg")).convert("L")).astype(np.float32) / 255
    s2 = sr.shape[1] / 360.0
    LONt, LATt = lonlat_grid(TW, TH)
    det = ndimage.map_coordinates(sr, [(90 - LATt) * s2 - 0.5, (LONt + 180) * s2 - 0.5], order=1)
    det = det - ndimage.gaussian_filter(det, 12)
    det = np.clip(det * 4 + 0.5, 0, 1) * land + 0.5 * (1 - land)
    # the source hillshade has ~30 px/deg (about 810 px across the map): store at 1024 wide, Blender upsamples
    dw = 1024; dh = int(round(dw * TH / TW))
    Image.fromarray((det * 255).astype(np.uint8)).resize((dw, dh), Image.BOX).save(os.path.join(OUT, "detail.png"), optimize=True)

    # ---------------- sea distance from coast (for resin depth tint)
    dist = ndimage.distance_transform_edt(land < 0.5)
    dist = np.clip(dist / 220.0, 0, 1)
    Image.fromarray((dist * 255).astype(np.uint8)).save(os.path.join(OUT, "seadist.png"))

    # ---------------- country borders (WDB II via basemap countries_h)
    meta = [l.split() for l in open(os.path.join(BD, "countriesmeta_h.dat"))]
    raw = open(os.path.join(BD, "countries_h.dat"), "rb").read()
    SS = 2
    bimg = Image.new("L", (TW * SS, TH * SS), 0)
    dr = ImageDraw.Draw(bimg)
    nseg = 0
    for m in meta:
        npts, south, north, off, nb = int(m[2]), float(m[3]), float(m[4]), int(m[5]), int(m[6])
        if north < LAT0 - 1 or south > LAT1 + 1:
            continue
        pts = np.frombuffer(raw, dtype="<f4", count=npts * 2, offset=off).reshape(-1, 2).astype(np.float64)
        if pts[:, 0].max() < LON0 - 1 or pts[:, 0].min() > LON1 + 1:
            continue
        px = np.stack(to_px(pts[:, 0], pts[:, 1], TW * SS, TH * SS), -1)
        dr.line([tuple(p) for p in px], fill=255, width=int(2.2 * SS), joint="curve")
        nseg += 1
    bimg = bimg.resize((TW, TH), Image.LANCZOS)
    barr = np.asarray(bimg).astype(np.float32) / 255 * (land > 0.5)   # borders only on land
    Image.fromarray((barr * 255).astype(np.uint8)).save(os.path.join(OUT, "borders.png"))
    print("border segments", nseg)

    # ---------------- vertex-resolution grids for the relief mesh (scene.py needs only numpy)
    GX = 1000
    GY = int(round(GX * TH / TW))
    def grid(a):
        return np.asarray(Image.fromarray(a.astype(np.float32), mode="F").resize((GX + 1, GY + 1), Image.BOX))
    # quantised + compressed: land fraction uint8, elevation uint16 (scene.py rescales to 0..1)
    np.savez_compressed(os.path.join(OUT, "grids.npz"),
                        land=np.round(np.clip(grid(land), 0, 1) * 255).astype(np.uint8),
                        elev=np.round(np.clip(grid(elev), 0, 1) * 65535).astype(np.uint16))
    print("grid", GX, GY)


if __name__ == "__main__":
    main()
