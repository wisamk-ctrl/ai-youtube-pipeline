"""Texture generator for mena-orbit-night (run once; outputs are cached in ./tex and committed).

Geography comes ONLY from PyPI-installed data:
  * land / ocean:   global-land-mask (GLOBE 30-arcsecond land mask)           pip install global-land-mask
  * lakes, rivers:  basemap-data (GSHHS high-res lakes, CIA WDB II rivers)     pip install basemap-data basemap-data-hires
  * relief detail:  basemap-data shadedrelief.jpg (Natural Earth shaded relief, used as a luminance modulation only)
City light clusters are placed at real city coordinates (lat/lon), sized by approximate metro population.
No borders and no labels are drawn anywhere.
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw

BM = None


def _bm_dir():
    global BM
    if BM is None:
        import mpl_toolkits.basemap_data as bd
        BM = list(bd.__path__)[0] + '/'
    return BM


def read_bm(name, res):
    d = _bm_dir()
    out = []
    with open(d + '%s_%s.dat' % (name, res), 'rb') as f:
        for line in open(d + '%smeta_%s.dat' % (name, res)):
            s = line.split()
            if not s:
                continue
            npts, south, north, off, bc = int(s[2]), float(s[3]), float(s[4]), int(s[5]), int(s[6])
            f.seek(off)
            b = np.frombuffer(f.read(bc), '<f4').astype(np.float64).reshape(npts, 2)
            out.append((int(s[0]), south, north, b))
    return out


# ------------------------------------------------------------------------------------------------
# small numpy helpers
# ------------------------------------------------------------------------------------------------
def box_blur(a, r):
    if r < 1:
        return a
    r = int(r)
    for ax in (0, 1):
        a = np.swapaxes(a, 0, ax)
        p = np.pad(a, ((r + 1, r),) + ((0, 0),) * (a.ndim - 1), mode='edge')
        c = np.cumsum(p, axis=0, dtype=np.float64)
        a = ((c[2 * r + 1:] - c[:-2 * r - 1]) / (2 * r + 1)).astype(np.float32)
        a = np.swapaxes(a, 0, ax)
    return a


def gblur(a, sigma):
    """~gaussian via three box passes"""
    if sigma < 0.5:
        return a
    r = max(1, int(round(math.sqrt(12 * sigma * sigma / 3 + 1) / 2 - 0.5)))
    for _ in range(3):
        a = box_blur(a, r)
    return a


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def value_noise(shape, cells, rng):
    """smooth value noise: random lattice upsampled bicubically"""
    h, w = shape
    ch, cw = max(2, int(cells * h / w) + 2), int(cells) + 2
    lat = rng.random((ch, cw)).astype(np.float32)
    im = Image.fromarray(lat, mode='F').resize((w, h), Image.BICUBIC)
    return np.asarray(im, dtype=np.float32)


def fbm(shape, base_cells, octaves, rng, gain=0.5):
    acc = np.zeros(shape, np.float32)
    amp, tot, cells = 1.0, 0.0, base_cells
    for _ in range(octaves):
        acc += amp * value_noise(shape, cells, rng)
        tot += amp
        amp *= gain
        cells *= 2.1
    return acc / tot


def bilinear(a, y, x):
    h, w = a.shape
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    x0 = x.astype(np.int32)
    y0 = y.astype(np.int32)
    fx, fy = x - x0, y - y0
    return (a[y0, x0] * (1 - fx) * (1 - fy) + a[y0, x0 + 1] * fx * (1 - fy) +
            a[y0 + 1, x0] * (1 - fx) * fy + a[y0 + 1, x0 + 1] * fx * fy)


# ------------------------------------------------------------------------------------------------
# cities: (lat, lon, metro population in millions, LED-white fraction, brightness factor)
# ------------------------------------------------------------------------------------------------
CITIES = [
    # Egypt
    (30.04, 31.24, 21, .25, 1), (31.20, 29.92, 5.5, .25, 1), (31.26, 32.30, .75, .25, 1), (30.60, 32.27, .4, .2, 1),
    (29.97, 32.53, .75, .2, 1), (30.79, 31.00, .5, .2, 1), (31.04, 31.38, .6, .2, 1), (30.59, 31.50, .4, .2, 1),
    (31.03, 30.47, .3, .2, 1), (31.11, 30.94, .2, .2, 1), (31.42, 31.81, .3, .2, 1), (30.55, 31.01, .2, .2, 1),
    (30.46, 31.18, .2, .2, 1), (29.31, 30.84, .5, .2, 1), (29.07, 31.10, .3, .2, 1), (28.10, 30.75, .3, .2, 1),
    (27.18, 31.18, .5, .2, 1), (26.56, 31.69, .3, .2, 1), (26.16, 32.72, .25, .2, 1), (25.69, 32.64, .5, .2, 1),
    (24.09, 32.90, .3, .2, 1), (27.26, 33.81, .25, .3, 1), (27.92, 34.33, .1, .3, 1), (31.35, 27.24, .1, .2, 1),
    (30.83, 28.95, .05, .3, 1), (31.13, 33.80, .15, .2, 1), (30.02, 31.75, .6, .5, 1),   # new capital, east of Cairo
    # Libya (dimmer grid)
    (32.12, 20.07, .8, .2, .7), (32.89, 13.19, 1.2, .2, .7), (32.08, 23.98, .15, .2, .7), (32.38, 15.09, .4, .2, .7),
    (32.76, 21.74, .1, .2, .7), (31.20, 16.59, .1, .2, .7),
    # Levant
    (32.08, 34.78, 4, .55, 1), (31.77, 35.21, 1, .5, 1), (32.79, 34.99, 1, .5, 1), (31.50, 34.47, .6, .2, .35),
    (31.25, 34.79, .2, .4, 1), (31.95, 35.93, 4, .35, 1), (32.07, 36.09, .6, .3, 1), (32.55, 35.85, .5, .3, 1),
    (29.53, 35.00, .15, .3, 1), (29.56, 34.95, .05, .5, 1), (33.89, 35.50, 2.2, .3, .8), (34.44, 35.83, .5, .3, .8),
    (33.51, 36.29, 2.5, .2, .55), (34.73, 36.72, .8, .2, .45), (35.13, 36.75, .6, .2, .45), (36.20, 37.13, 2, .2, .5),
    (35.52, 35.78, .4, .2, .5), (31.80, 34.65, .2, .5, 1), (32.33, 34.86, .2, .5, 1),
    # Cyprus
    (35.18, 33.38, .3, .4, 1), (34.68, 33.04, .2, .4, 1), (34.92, 33.63, .1, .4, 1), (35.12, 33.94, .05, .4, 1),
    (34.77, 32.42, .06, .4, 1),
    # Turkiye
    (41.01, 28.98, 16, .4, 1), (39.93, 32.86, 5.5, .4, 1), (38.42, 27.14, 4.3, .4, 1), (40.19, 29.06, 3, .4, 1),
    (36.90, 30.70, 2.5, .4, 1), (37.00, 35.32, 2.2, .35, 1), (37.87, 32.48, 2.2, .35, 1), (37.07, 37.38, 2, .35, 1),
    (36.80, 34.63, 1.8, .35, 1), (38.73, 35.48, 1.4, .35, 1), (39.78, 30.52, .9, .35, 1), (37.91, 40.23, 1, .3, 1),
    (41.29, 36.33, .7, .35, 1), (37.78, 29.09, .6, .35, 1), (37.16, 38.80, 1, .3, 1), (38.35, 38.31, .5, .3, 1),
    (41.00, 39.72, .4, .35, 1), (39.90, 41.27, .4, .3, 1), (40.77, 29.92, 1.2, .4, 1), (40.78, 30.40, .5, .35, 1),
    (40.98, 27.51, .3, .35, 1), (41.68, 26.56, .2, .35, 1), (40.15, 26.41, .15, .35, 1), (39.65, 27.88, .35, .35, 1),
    (38.61, 27.43, .4, .35, 1), (37.85, 27.84, .3, .35, 1), (37.03, 27.43, .15, .4, 1), (36.59, 36.17, .3, .3, 1),
    (36.20, 36.16, .3, .3, 1), (37.58, 36.94, .5, .3, 1), (39.75, 37.02, .35, .3, 1), (38.50, 43.38, .5, .3, 1),
    (41.45, 31.79, .2, .3, 1), (36.54, 32.00, .3, .4, 1), (37.76, 30.55, .25, .3, 1), (38.76, 30.54, .25, .3, 1),
    (39.42, 29.98, .25, .3, 1), (38.68, 29.41, .2, .3, 1), (40.55, 34.95, .25, .3, 1), (40.31, 36.55, .15, .3, 1),
    (40.98, 37.88, .2, .3, 1), (38.67, 39.22, .4, .3, 1), (37.89, 41.13, .4, .3, 1), (37.31, 40.74, .1, .3, 1),
    (37.76, 38.28, .25, .3, 1), (37.97, 34.68, .15, .3, 1), (38.37, 34.03, .2, .3, 1), (37.18, 33.22, .15, .3, 1),
    (39.82, 34.81, .1, .3, 1), (39.85, 33.51, .2, .3, 1), (40.73, 31.61, .15, .3, 1), (40.84, 31.16, .15, .3, 1),
    (40.65, 29.27, .1, .3, 1), (36.85, 28.27, .08, .4, 1), (36.63, 29.12, .1, .4, 1), (41.38, 33.78, .1, .3, 1),
    (40.60, 43.10, .1, .3, 1), (39.75, 39.49, .1, .3, 1), (41.18, 41.82, .05, .3, 1),
    # Greece, Balkans, Black Sea north, Caucasus
    (37.98, 23.73, 3.7, .35, 1), (40.64, 22.94, 1, .35, 1), (38.25, 21.73, .2, .3, 1), (35.34, 25.13, .2, .35, 1),
    (35.51, 24.02, .1, .35, 1), (36.43, 28.22, .06, .4, 1), (39.64, 22.42, .15, .3, 1), (39.36, 22.94, .1, .3, 1),
    (42.70, 23.32, 1.3, .35, 1), (42.14, 24.75, .35, .3, 1), (43.21, 27.91, .35, .3, 1), (42.50, 27.47, .2, .3, 1),
    (44.43, 26.10, 2, .35, 1), (44.18, 28.63, .3, .3, 1), (46.48, 30.72, 1, .3, .6), (44.60, 33.50, .4, .3, .8),
    (44.95, 34.10, .35, .3, .8), (45.04, 38.98, 1, .3, 1), (47.24, 39.71, 1.1, .3, 1), (43.60, 39.73, .4, .35, 1),
    (44.72, 37.77, .3, .3, 1), (41.72, 44.79, 1.1, .35, 1), (41.64, 41.63, .15, .4, 1), (40.18, 44.51, 1.1, .35, 1),
    (40.41, 49.87, 2.3, .45, 1), (40.68, 46.36, .3, .3, 1), (42.27, 42.70, .2, .3, 1), (43.02, 44.68, .3, .3, 1),
    (42.98, 47.50, .6, .3, 1), (46.35, 48.04, .5, .3, 1), (41.33, 19.82, .8, .3, 1), (41.99, 21.43, .6, .3, 1),
    (42.66, 21.17, .3, .3, 1), (39.67, 20.86, .1, .3, 1), (47.02, 28.83, .7, .3, .8),
    # Iraq
    (33.31, 44.36, 8, .25, 1), (30.51, 47.78, 1.4, .25, 1), (36.34, 43.13, 1.5, .25, .9), (36.19, 44.01, 1, .35, 1),
    (35.47, 44.39, .9, .25, 1), (35.56, 45.43, .8, .3, 1), (32.00, 44.33, .8, .25, 1), (32.62, 44.02, .7, .25, 1),
    (31.05, 46.26, .5, .25, 1), (32.48, 44.42, .5, .25, 1), (33.42, 43.30, .3, .25, 1), (31.84, 47.14, .4, .25, 1),
    (32.50, 45.82, .4, .25, 1), (34.20, 43.87, .2, .25, 1), (36.87, 43.00, .3, .3, 1), (33.35, 43.78, .25, .25, 1),
    (31.99, 45.07, .2, .25, 1), (33.75, 44.64, .2, .25, 1),
    # Kuwait, Saudi Arabia, Bahrain, Qatar, UAE, Oman
    (29.37, 47.98, 3, .5, 1), (29.34, 47.66, .4, .5, 1), (29.08, 48.08, .6, .5, 1),
    (24.71, 46.68, 7.5, .55, 1), (21.49, 39.19, 4.7, .5, 1), (21.39, 39.86, 2, .55, 1), (24.47, 39.61, 1.5, .55, 1),
    (26.43, 50.10, 1.2, .5, 1), (26.28, 50.21, .6, .55, 1), (26.29, 50.11, .2, .55, 1), (27.00, 49.66, .5, .5, 1),
    (25.38, 49.59, 1.2, .45, 1), (26.56, 50.01, .5, .45, 1), (28.38, 36.57, .6, .5, 1), (26.33, 43.97, .7, .5, 1),
    (26.08, 43.99, .2, .5, 1), (27.52, 41.69, .4, .5, 1), (21.27, 40.42, .7, .5, 1), (18.22, 42.51, .4, .5, 1),
    (18.31, 42.73, .5, .5, 1), (16.89, 42.55, .2, .5, 1), (17.49, 44.13, .3, .5, 1), (24.09, 38.06, .3, .5, 1),
    (24.15, 47.31, .4, .5, 1), (28.43, 45.96, .3, .5, 1), (30.97, 41.04, .2, .5, 1), (29.97, 40.20, .2, .5, 1),
    (22.80, 39.03, .1, .5, 1), (26.64, 50.16, .05, .5, 1), (28.43, 48.49, .1, .5, 1), (20.47, 44.78, .1, .5, 1),
    (20.00, 42.60, .2, .5, 1), (20.01, 41.47, .1, .5, 1), (31.33, 37.34, .15, .5, 1), (26.62, 37.92, .05, .5, 1),
    (25.90, 45.35, .1, .5, 1), (27.35, 35.69, .03, .5, 1), (25.86, 36.65, .03, .5, 1), (23.49, 46.86, .03, .5, 1),
    (26.22, 50.58, .7, .55, 1), (26.13, 50.55, .3, .55, 1),
    (25.29, 51.53, 2.3, .6, 1), (25.68, 51.50, .1, .55, 1), (25.90, 51.55, .1, .6, 1.3), (24.99, 51.55, .05, .5, 1),
    (25.43, 50.78, .03, .5, 1),
    (24.45, 54.38, 1.5, .6, 1), (25.20, 55.27, 3.6, .6, 1), (25.35, 55.42, 1.8, .55, 1), (25.40, 55.48, .5, .55, 1),
    (25.79, 55.94, .4, .5, 1), (25.13, 56.33, .2, .5, 1), (24.21, 55.75, .8, .55, 1), (24.11, 52.73, .05, .5, 1.2),
    (25.56, 55.55, .07, .5, 1), (25.34, 56.35, .05, .5, 1), (24.98, 55.08, .3, .6, 1),
    (23.59, 58.41, 1.6, .5, 1), (24.35, 56.71, .2, .5, 1), (22.93, 57.53, .1, .5, 1), (22.57, 59.53, .1, .5, 1),
    (23.22, 56.52, .1, .5, 1), (17.02, 54.09, .3, .5, 1), (23.68, 57.89, .1, .5, 1), (23.39, 57.42, .08, .5, 1),
    # Iran
    (35.69, 51.39, 9, .3, 1), (32.65, 51.67, 2.2, .3, 1), (29.59, 52.58, 1.9, .3, 1), (38.08, 46.29, 1.6, .3, 1),
    (36.30, 59.60, 3.3, .3, 1), (35.84, 50.94, 1.6, .3, 1), (31.32, 48.67, 1.3, .3, 1), (34.64, 50.88, 1.3, .3, 1),
    (34.31, 47.07, 1, .3, 1), (37.55, 45.08, .8, .3, 1), (37.28, 49.58, .7, .3, 1), (29.50, 60.86, .6, .3, 1),
    (30.28, 57.08, .6, .3, 1), (34.80, 48.51, .6, .3, 1), (31.90, 54.36, .6, .3, 1), (38.25, 48.30, .5, .3, 1),
    (27.18, 56.27, .6, .3, 1), (34.09, 49.69, .5, .3, 1), (36.68, 48.48, .4, .3, 1), (35.31, 47.00, .4, .3, 1),
    (36.27, 50.00, .4, .3, 1), (33.49, 48.35, .4, .3, 1), (36.84, 54.43, .35, .3, 1), (36.56, 53.06, .3, .3, 1),
    (28.97, 50.84, .25, .3, 1), (30.34, 48.30, .3, .3, 1), (33.98, 51.43, .3, .3, 1), (32.38, 48.40, .25, .3, 1),
    (26.56, 54.88, .03, .3, 1), (26.53, 53.98, .04, .4, 1), (25.29, 60.64, .1, .3, 1), (32.87, 59.22, .2, .3, 1),
    (35.58, 53.39, .2, .3, 1), (33.64, 46.42, .15, .3, 1), (30.67, 51.59, .1, .3, 1), (32.33, 50.86, .15, .3, 1),
    (36.54, 52.68, .25, .3, 1), (36.47, 52.35, .2, .3, 1), (38.55, 44.95, .2, .3, 1), (37.39, 46.24, .15, .3, 1),
    (36.21, 57.68, .25, .3, 1), (37.47, 57.33, .2, .3, 1), (29.10, 58.36, .15, .3, 1), (30.39, 56.01, .2, .3, 1),
    (28.92, 53.65, .1, .3, 1), (27.20, 60.69, .05, .3, 1),
    # Central Asia, Afghanistan, Pakistan (near the far horizon)
    (37.95, 58.38, 1, .4, 1), (39.65, 66.96, .5, .3, .8), (41.31, 69.24, 2.5, .3, .8), (34.53, 69.17, 4.5, .2, .35),
    (31.61, 65.71, .6, .2, .3), (34.35, 62.20, .6, .2, .3), (24.86, 67.00, 16, .3, .9), (30.18, 66.99, 1, .25, .8),
    (25.12, 62.33, .1, .3, .8), (27.70, 68.86, .5, .25, .8), (25.40, 68.36, 1.7, .25, .8), (30.20, 71.47, 1.9, .25, .8),
    (31.52, 74.36, 11, .3, .9), (33.68, 73.05, 2.2, .3, .9), (34.01, 71.58, 2, .25, .8), (31.42, 73.08, 3.2, .25, .8),
    (38.56, 68.79, .9, .25, .7), (40.38, 71.78, .3, .25, .7), (42.87, 74.59, 1, .3, .7), (43.24, 76.89, 2, .35, .8),
    (28.61, 77.21, 30, .3, .9), (26.91, 75.79, 4, .3, .8), (23.02, 72.57, 8, .3, .9), (19.08, 72.88, 21, .3, .9),
    (30.73, 76.78, 1.2, .3, .8), (26.85, 80.95, 3.5, .3, .8), (21.17, 72.83, 7, .3, .8),
    # Sudan, Eritrea, Yemen, Horn (dim)
    (19.62, 37.22, .4, .2, .45), (15.50, 32.56, 5, .2, .35), (17.70, 33.98, .1, .2, .3), (15.33, 38.93, .3, .2, .3),
    (15.37, 44.19, 2.5, .2, .2), (12.79, 45.03, .9, .2, .3), (14.80, 42.95, .5, .2, .2), (14.54, 49.13, .3, .2, .3),
    (11.59, 43.15, .6, .3, .6), (9.03, 38.74, 5, .2, .4), (13.50, 39.47, .3, .2, .25), (11.13, 39.63, .2, .2, .25),
    (9.56, 44.06, .8, .2, .25), (12.10, 15.04, 1.5, .2, .25), (13.18, 30.22, .4, .2, .2), (19.17, 30.47, .1, .2, .3),
    # Italy south, Malta, Tunisia (far right edge)
    (40.85, 14.27, 3, .4, 1), (38.12, 13.36, .8, .35, 1), (37.50, 15.09, .8, .35, 1), (35.90, 14.51, .4, .4, 1),
    (41.12, 16.87, .6, .35, 1), (40.47, 17.24, .2, .35, 1), (38.11, 15.65, .3, .35, 1), (36.81, 10.18, 2.5, .3, .9),
    (34.74, 10.76, .8, .3, .9), (35.83, 10.64, .3, .3, .9), (41.90, 12.50, 4.3, .4, 1), (39.22, 9.12, .4, .35, 1),
    (40.40, 18.00, .1, .35, 1), (39.30, 16.25, .15, .35, 1),
]

# gas flares (lat, lon, strength) - oil and gas fields; small, intense, orange
FLARES = [
    (30.35, 47.35, 1.0), (30.60, 47.50, .8), (30.10, 47.25, .7), (31.00, 47.30, .6), (35.48, 44.30, .7),
    (29.05, 47.90, .6), (28.95, 47.85, .4), (25.92, 51.58, .9), (27.48, 52.60, 1.2), (27.55, 52.45, .9),
    (31.05, 49.00, .7), (30.80, 48.80, .6), (30.45, 49.70, .5), (26.95, 52.05, .5), (26.62, 52.40, .4),
    (25.30, 53.00, .45), (25.05, 53.55, .4), (24.85, 52.40, .4), (29.00, 20.00, .5), (28.50, 21.50, .5),
    (29.70, 19.20, .4), (32.40, 45.70, .4), (25.40, 49.40, .3), (25.95, 49.60, .3), (26.20, 49.35, .25),
    (34.90, 40.70, .25), (27.80, 48.90, .3), (28.10, 48.70, .25), (23.80, 52.50, .4), (23.65, 53.60, .3),
    (27.30, 56.25, .2), (28.20, 51.20, .25), (29.95, 48.55, .3), (36.20, 41.95, .25), (36.70, 44.40, .2),
]

# highways: chains of faint lights between real places
ROADS = [
    ((30.04, 31.24), (31.20, 29.92)), ((30.04, 31.24), (29.97, 32.53)), ((30.04, 31.24), (30.60, 32.27)),
    ((31.26, 32.30), (29.97, 32.53)), ((24.71, 46.68), (26.43, 50.10)), ((24.71, 46.68), (26.33, 43.97)),
    ((24.71, 46.68), (21.49, 39.19)), ((21.49, 39.19), (24.47, 39.61)), ((21.49, 39.19), (21.39, 39.86)),
    ((21.39, 39.86), (21.27, 40.42)), ((24.47, 39.61), (26.33, 43.97)), ((26.43, 50.10), (29.37, 47.98)),
    ((29.37, 47.98), (30.51, 47.78)), ((24.45, 54.38), (25.20, 55.27)), ((25.20, 55.27), (24.21, 55.75)),
    ((24.45, 54.38), (24.21, 55.75)), ((24.45, 54.38), (24.11, 52.73)), ((25.35, 55.42), (25.79, 55.94)),
    ((25.29, 51.53), (24.99, 51.55)), ((25.29, 51.53), (25.90, 51.55)), ((24.71, 46.68), (24.15, 47.31)),
    ((25.38, 49.59), (26.43, 50.10)), ((24.71, 46.68), (25.38, 49.59)), ((23.59, 58.41), (24.35, 56.71)),
    ((24.35, 56.71), (25.13, 56.33)), ((23.59, 58.41), (22.93, 57.53)), ((21.49, 39.19), (18.22, 42.51)),
    ((24.47, 39.61), (28.38, 36.57)), ((26.33, 43.97), (27.52, 41.69)), ((27.52, 41.69), (29.97, 40.20)),
    ((33.31, 44.36), (30.51, 47.78)), ((33.31, 44.36), (36.34, 43.13)), ((33.31, 44.36), (35.47, 44.39)),
    ((36.19, 44.01), (36.34, 43.13)), ((33.31, 44.36), (33.42, 43.30)), ((41.01, 28.98), (39.93, 32.86)),
    ((39.93, 32.86), (37.87, 32.48)), ((39.93, 32.86), (38.73, 35.48)), ((37.00, 35.32), (37.07, 37.38)),
    ((38.42, 27.14), (40.19, 29.06)), ((38.42, 27.14), (36.90, 30.70)), ((37.87, 32.48), (37.00, 35.32)),
    ((32.08, 34.78), (31.77, 35.21)), ((31.95, 35.93), (29.53, 35.00)), ((33.51, 36.29), (36.20, 37.13)),
    ((35.69, 51.39), (32.65, 51.67)), ((32.65, 51.67), (29.59, 52.58)), ((35.69, 51.39), (38.08, 46.29)),
    ((35.69, 51.39), (36.30, 59.60)), ((34.31, 47.07), (35.69, 51.39)), ((31.32, 48.67), (30.34, 48.30)),
    ((31.20, 29.92), (31.35, 27.24)), ((27.26, 33.81), (29.97, 32.53)), ((32.12, 20.07), (32.08, 23.98)),
    ((32.89, 13.19), (32.38, 15.09)), ((32.38, 15.09), (31.20, 16.59)), ((31.20, 16.59), (32.12, 20.07)),
]

# populated rural belts: (lat0, lat1, lon0, lon1, villages per square degree, brightness)
RURAL = [
    (36.0, 42.2, 26.0, 33.0, 26, 1.0), (36.0, 41.6, 33.0, 38.5, 18, 1.0), (36.8, 41.3, 38.5, 44.8, 12, .9),
    (40.4, 41.6, 31.0, 41.8, 30, 1.0),                                   # Black Sea coast of Turkiye
    (35.0, 42.0, 19.5, 26.5, 22, 1.0), (41.5, 48.0, 20.0, 31.0, 22, .9), (43.0, 48.0, 31.0, 48.0, 14, .9),
    (39.0, 43.5, 41.0, 50.5, 16, .9),
    (31.0, 37.2, 34.2, 36.9, 30, 1.0), (34.5, 37.2, 36.9, 41.5, 10, .6),
    (36.3, 38.6, 48.8, 54.8, 40, 1.0),                                   # Caspian coast of Iran
    (33.0, 39.0, 44.5, 52.0, 14, .9), (29.0, 34.0, 47.0, 53.0, 9, .9), (34.5, 38.0, 55.0, 61.0, 7, .9),
    (24.0, 27.5, 55.5, 56.6, 10, .9), (22.5, 24.6, 56.5, 59.0, 8, .9),
    (31.0, 33.0, 10.0, 24.0, 3, .7), (15.0, 26.0, 36.0, 47.0, .5, .9), (24.0, 30.0, 38.0, 48.0, .7, .9),
    (13.0, 18.0, 42.5, 46.0, 3, .3), (38.0, 46.0, 9.0, 18.0, 30, 1.0), (24.0, 34.0, 66.0, 76.0, 20, .8),
    (20.0, 31.0, 72.0, 88.0, 40, .8),
]


def gen_maps(lon0, lon1, lat0, lat1, ppd, seed, with_relief=True, log=print):
    """returns dict of uint8 arrays (row 0 = north): albedo RGBA (A = land), lights RGB (sqrt-encoded), clouds L"""
    from global_land_mask import globe
    W, H = int(round((lon1 - lon0) * ppd)), int(round((lat1 - lat0) * ppd))
    rng = np.random.default_rng(seed)
    lons = (lon0 + (np.arange(W) + 0.5) / ppd).astype(np.float32)
    lats = (lat1 - (np.arange(H) + 0.5) / ppd).astype(np.float32)
    LON, LAT = np.meshgrid(lons, lats)

    def to_px(lat, lon):
        return (np.asarray(lon) - lon0) * ppd, (lat1 - np.asarray(lat)) * ppd

    # --- land mask (GLOBE) + lakes (GSHHS level 2 polygons, islands in lakes level 3)
    land = np.zeros((H, W), np.float32)
    lonw = ((LON + 180) % 360) - 180
    for r0 in range(0, H, 256):
        land[r0:r0 + 256] = globe.is_land(np.clip(LAT[r0:r0 + 256], -89.99, 89.99), lonw[r0:r0 + 256])
    res = 'h' if ppd >= 40 else 'i'
    lake = Image.new('L', (W, H), 0)
    dl = ImageDraw.Draw(lake)
    for lvl, s, n, b in read_bm('gshhs', res):
        if lvl not in (2, 3) or n < lat0 or s > lat1:
            continue
        lo = b[:, 0].copy()
        lo[lo > 180] -= 360
        if lo.max() < lon0 or lo.min() > lon1 or len(b) < 3:
            continue
        x, y = to_px(b[:, 1], lo)
        dl.polygon(list(zip(x.tolist(), y.tolist())), fill=255 if lvl == 2 else 0)
    lake = np.asarray(lake, np.float32) / 255
    land *= (1 - lake)
    # soften the 1 km stair-steps of the mask a touch
    land = smoothstep(0.25, 0.75, gblur(land, 0.6 * ppd / 80))
    log('land done %dx%d' % (W, H))

    # --- rivers (WDB II) rasterised as distance masks: Nile, Tigris/Euphrates
    def river_mask(box, width_px):
        im = Image.new('L', (W, H), 0)
        d = ImageDraw.Draw(im)
        for lvl, s, n, b in read_bm('rivers', res):
            lo, la = b[:, 0], b[:, 1]
            m = (lo > box[2]) & (lo < box[3]) & (la > box[0]) & (la < box[1])
            if m.mean() < 0.5:
                continue
            x, y = to_px(la, lo)
            d.line(list(zip(x.tolist(), y.tolist())), fill=255, width=max(1, int(width_px)))
        return np.asarray(im, np.float32) / 255

    nile = river_mask((22.5, 31.6, 29.5, 33.5), 0.10 * ppd)            # ~10 km wide cultivated band
    mesop = river_mask((29.8, 37.5, 38.0, 48.5), 0.07 * ppd)
    # Nile delta: land in the fan north of Cairo (apex at the city, edges to Alexandria and Port Said)
    tri = Image.new('L', (W, H), 0)
    x, y = to_px(np.array([30.10, 31.15, 31.62, 31.30, 30.10]), np.array([31.20, 29.95, 31.10, 32.30, 31.20]))
    ImageDraw.Draw(tri).polygon(list(zip(x.tolist(), y.tolist())), fill=255)
    delta = np.asarray(tri, np.float32) / 255 * land
    fay = smoothstep(0.35, 0.15, np.hypot(LAT - 29.35, (LON - 30.75) * 0.87))
    green = np.clip(gblur(nile, 0.05 * ppd) * 1.5 + delta + fay * land + gblur(mesop, 0.06 * ppd) * 1.2, 0, 1)
    green *= land
    log('rivers done')

    # --- albedo (sRGB), regional palette by latitude/known deserts, modulated by real relief
    def col(c):
        return np.array(c, np.float32)[None, None, :] / 255.0
    desert = col((196, 160, 116))
    n1 = fbm((H, W), 18 * (lon1 - lon0) / 44, 5, rng)
    n2 = fbm((H, W), 60 * (lon1 - lon0) / 44, 4, rng)
    alb = desert * (0.82 + 0.36 * n1[..., None])
    sand_r = col((214, 152, 98))
    # Rub al Khali, An Nafud, Ad Dahna: red-orange sand seas
    rub = smoothstep(2.6, 1.4, np.hypot((LAT - 20.0) / 1.0, (LON - 50.5) / 2.2)) * 1.0
    naf = smoothstep(1.4, 0.6, np.hypot((LAT - 28.4) / 0.9, (LON - 41.2) / 1.6))
    dah = smoothstep(1.0, 0.3, np.hypot((LAT - 24.5) / 3.5, (LON - 47.6 + (LAT - 24.5) * 0.25) / 0.35))
    sandw = np.clip(rub + naf + dah, 0, 1) * smoothstep(0.35, 0.65, n2)
    alb = alb * (1 - sandw[..., None] * 0.8) + sand_r * sandw[..., None] * 0.8
    # northern, wetter, browner lands; Sahel to the south
    north = smoothstep(35.0, 40.0, LAT + 2.5 * (n1 - 0.5)) * smoothstep(0, 1, 1.0)
    iran = smoothstep(30.0, 34.0, LAT) * smoothstep(44.0, 47.0, LON) * smoothstep(63, 60, LON) * 0.6
    nb = np.clip(north + iran, 0, 1)
    brown = col((128, 112, 88)) * (0.8 + 0.4 * n2[..., None])
    alb = alb * (1 - nb[..., None]) + brown * nb[..., None]
    olive = col((78, 84, 58))
    wet = smoothstep(40.3, 41.6, LAT) * smoothstep(30.0, 31.5, LON) * smoothstep(43.0, 41.5, LON)
    wet = np.maximum(wet, smoothstep(42.5, 45.5, LAT))
    wet = np.maximum(wet, smoothstep(36.4, 36.8, LAT) * smoothstep(38.8, 38.0, LAT) * smoothstep(48.5, 49.5, LON) *
                     smoothstep(55.5, 54.5, LON))
    alb = alb * (1 - wet[..., None] * 0.75) + olive * wet[..., None] * 0.75
    sahel = smoothstep(17.0, 12.0, LAT)
    alb = alb * (1 - sahel[..., None] * 0.6) + col((120, 108, 74)) * sahel[..., None] * 0.6
    farm = col((58, 64, 40))
    alb = alb * (1 - green[..., None] * 0.85) + farm * green[..., None] * 0.85
    # basalt harrats of western Arabia: dark patches
    harr = sum(smoothstep(r, r * 0.4, np.hypot(LAT - a, LON - o)) for a, o, r in
               ((22.8, 40.5, 1.3), (25.0, 39.4, 0.8), (26.6, 38.0, 0.9), (27.9, 37.3, 0.6), (31.6, 37.3, 1.0),
                (33.0, 36.6, 0.7), (20.0, 41.0, 0.5)))
    harr = np.clip(harr, 0, 1) * smoothstep(0.4, 0.6, n2)
    alb = alb * (1 - harr[..., None] * 0.6) + col((72, 62, 54)) * harr[..., None] * 0.6
    if with_relief:
        rel = Image.open(_bm_dir() + 'shadedrelief.jpg').convert('L')
        RW, RH = rel.size
        box = ((lon0 + 180) / 360 * RW, (90 - lat1) / 180 * RH, (lon1 + 180) / 360 * RW, (90 - lat0) / 180 * RH)
        rel = np.asarray(rel.resize((W, H), Image.BICUBIC, box=box), np.float32) / 255
        hp = rel / np.maximum(gblur(rel, 0.25 * ppd), 0.05)
        alb *= np.clip(1 + (hp - 1) * 0.9, 0.55, 1.5)[..., None]
    alb *= (0.9 + 0.2 * fbm((H, W), 200 * (lon1 - lon0) / 44, 2, rng))[..., None]
    alb = np.clip(alb, 0, 1)
    log('albedo done')

    # --- city lights
    DA = np.zeros((H, W), np.float32)    # sodium / amber
    DW = np.zeros((H, W), np.float32)    # LED / warm white

    def splat(lat, lon, wt, white):
        x, y = to_px(lat, lon)
        xi = np.round(x).astype(np.int64)
        yi = np.round(y).astype(np.int64)
        ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
        xi, yi, wt = xi[ok], yi[ok], np.broadcast_to(wt, ok.shape)[ok]
        wf = np.broadcast_to(white, ok.shape)[ok]
        np.add.at(DA, (yi, xi), wt * (1 - wf))
        np.add.at(DW, (yi, xi), wt * wf)

    def city(lat, lon, pop, white, bright, pts_scale=1.0):
        n = int((900 * pop ** 0.85 + 4) * pts_scale)
        rs = 0.035 * math.sqrt(pop) + 0.012
        k = 1 + int(2.5 * math.sqrt(pop))
        cl = np.cos(np.radians(lat))
        sub = rng.normal(0, 1, (k, 2)) * rs * 0.9
        sub[0] = 0
        subw = np.exp(-np.hypot(sub[:, 0], sub[:, 1]) / (rs + 1e-6))
        subw[0] *= 2.5
        subw /= subw.sum()
        idx = rng.choice(k, n, p=subw)
        r = rng.exponential(rs * 0.45, n) * (0.4 + 0.6 * rng.random(n))
        th = rng.random(n) * 2 * np.pi
        la = lat + sub[idx, 0] + r * np.sin(th)
        lo = lon + (sub[idx, 1] + r * np.cos(th)) / cl
        wt = bright * (0.6 + 0.8 * rng.random(n)).astype(np.float32)
        wh = (rng.random(n) < white).astype(np.float32)
        splat(la, lo, wt, wh)

    for la, lo, pop, white, br in CITIES:
        if lon0 - 3 < lo < lon1 + 3 and lat0 - 3 < la < lat1 + 3:
            city(la, lo, pop, white, br)
    # Nile valley + delta + Faiyum: continuous ribbon of villages
    def scatter_mask(mask, per_px, white, bright, popmax):
        p = mask.ravel().astype(np.float64)
        tot = p.sum()
        if tot <= 0:
            return
        n = int(tot * per_px)
        if n <= 0:
            return
        idx = rng.choice(p.size, n, p=p / tot)
        yy, xx = np.divmod(idx, W)
        la = lat1 - (yy + rng.random(n)) / ppd
        lo = lon0 + (xx + rng.random(n)) / ppd
        for a, o in zip(la, lo):
            bi = bright * min(float(rng.lognormal(-0.35, 0.9)), 4.0)   # towns differ a lot in brightness
            city(a, o, popmax * rng.random() ** 3 + 0.003, white, bi, pts_scale=1.0)

    dscale = (80.0 / ppd) ** 2           # villages per pixel scale with pixel area
    scatter_mask(nile * land, 0.08 * dscale, .2, 0.35, 0.05)
    scatter_mask(delta, 0.085 * dscale, .2, 0.28, 0.05)
    scatter_mask(fay * land, 0.10 * dscale, .2, 0.45, 0.04)
    scatter_mask(mesop * land, 0.025 * dscale, .25, 0.35, 0.04)
    # rural belts
    for a0, a1, o0, o1, dens, br in RURAL:
        m = ((LAT > a0) & (LAT < a1) & (LON > o0) & (LON < o1)).astype(np.float32) * land
        m *= (0.3 + 1.4 * smoothstep(0.35, 0.75, n2))
        scatter_mask(m, 0.55 * dens / (ppd * ppd), .3, br * 0.22, 0.03)
    log('cities + villages done')
    # roads
    for (a0, o0), (a1, o1) in ROADS:
        dist = math.hypot(a1 - a0, (o1 - o0) * math.cos(math.radians(a0)))
        n = max(2, int(dist / 0.025))
        t = np.linspace(0, 1, n)
        keep = rng.random(n) < 0.45
        mea = np.sin(t * np.pi) * (0.06 * dist * rng.normal() + 0.02 * dist * np.sin(t * np.pi * (2 + 3 * rng.random()) + rng.random() * 6))
        la = a0 + (a1 - a0) * t + rng.normal(0, 0.006, n) + mea
        lo = o0 + (o1 - o0) * t + rng.normal(0, 0.012, n)
        splat(la[keep], lo[keep], np.float32(0.12), np.float32(0.3))
        for j in np.where(rng.random(n) < 0.03)[0]:
            city(la[j], lo[j], 0.004 + 0.02 * rng.random(), 0.3, 1.0)
    # Suez Canal: a lit line Port Said - Ismailia - Suez, plus anchorages
    for (a0, o0), (a1, o1) in (((31.26, 32.31), (30.60, 32.33)), ((30.60, 32.33), (29.94, 32.56))):
        n = 160
        t = np.linspace(0, 1, n)
        splat(a0 + (a1 - a0) * t, o0 + (o1 - o0) * t, np.float32(0.5), np.float32(0.5))
    land_lights_mask = land.copy()
    # remove points that fell into the sea (coastal cities get clean, true coastlines)
    DA *= land_lights_mask
    DW *= land_lights_mask
    # ships at anchor / in lanes (on water, after the mask)
    for a, o, n, sp in ((31.45, 32.35, 14, 0.12), (29.80, 32.55, 10, 0.08), (26.2, 56.2, 18, 0.35),
                        (25.4, 55.0, 12, 0.25), (25.1, 56.5, 8, 0.2), (33.5, 31.5, 10, 1.5),
                        (34.5, 28.0, 8, 1.5), (27.5, 34.3, 6, 1.0), (24.0, 36.5, 5, 1.5), (40.9, 29.0, 12, .15),
                        (26.8, 51.0, 10, 0.8), (36.8, 27.5, 4, .8)):
        la = a + rng.normal(0, sp, n)
        lo = o + rng.normal(0, sp, n)
        wt = (0.25 + 0.4 * rng.random(n)).astype(np.float32)
        x, y = to_px(la, lo)
        xi = np.clip(np.round(x).astype(int), 0, W - 1)
        yi = np.clip(np.round(y).astype(int), 0, H - 1)
        sea = land[yi, xi] < 0.5
        splat(la[sea], lo[sea], wt[sea], np.float32(0.7))
    # flares (on land or offshore platforms)
    DF = np.zeros((H, W), np.float32)
    for a, o, s in FLARES:
        x, y = to_px(a, o)
        xi, yi = int(round(float(x))), int(round(float(y)))
        if 0 <= xi < W and 0 <= yi < H:
            DF[yi, xi] += 6 * s * (ppd / 80) ** 2
    log('roads, ships, flares done')

    # --- tone the point densities into a light map
    fine = 0.55 * ppd / 80
    da = gblur(DA, fine)
    dw = gblur(DW, fine)
    df = gblur(DF, 0.9 * ppd / 80)
    # sub-pixel street texture: break up the clusters a little
    grain = 0.75 + 0.5 * fbm((H, W), 500 * (lon1 - lon0) / 44, 2, rng)
    k = 0.14 * (80.0 / ppd) ** 2
    tot = (da + dw) * grain * k
    lum = 1 - np.exp(-tot)
    halo = gblur(lum ** 2, 2.2 * ppd / 80) * 0.25 + gblur(lum ** 2, 7 * ppd / 80) * 0.12
    fw = dw / np.maximum(da + dw, 1e-6)
    core = smoothstep(0.55, 0.98, lum)
    amber = np.array([1.0, 0.52, 0.16], np.float32)
    white = np.array([1.0, 0.80, 0.55], np.float32)
    hot = np.array([1.0, 0.90, 0.75], np.float32)
    rgb = (lum[..., None] * ((1 - fw[..., None]) * amber + fw[..., None] * white))
    rgb = rgb * (1 - core[..., None] * 0.5) + lum[..., None] * hot * core[..., None] * 0.5
    rgb += halo[..., None] * amber * 0.9
    # faint continuous wash between settlements (roads, farms, small lights below one pixel)
    rgb += (gblur(lum, 3.0 * ppd / 80) * 0.22 + gblur(lum, 9 * ppd / 80) * 0.10)[..., None] * amber
    fl = 1 - np.exp(-df)
    rgb += fl[..., None] * np.array([1.0, 0.45, 0.12], np.float32) + gblur(fl, 2 * ppd / 80)[..., None] * \
        np.array([1.0, 0.4, 0.1], np.float32) * 0.4

    # --- clouds: winter Mediterranean pattern; clear over Arabia/Egypt
    warp_a = fbm((H, W), 6 * (lon1 - lon0) / 44, 4, rng)
    warp_b = fbm((H, W), 6 * (lon1 - lon0) / 44, 4, rng)
    base = fbm((H, W), 10 * (lon1 - lon0) / 44, 6, rng, gain=0.55)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    wsc = 1.6 * ppd
    cl = bilinear(base, yy + (warp_a - 0.5) * wsc, xx + (warp_b - 0.5) * wsc * 1.6)
    region = (0.30 * smoothstep(38.0, 42.5, LAT) +                                      # Turkiye, Black Sea
              0.40 * smoothstep(3.0, 0.5, np.hypot((LAT - 34.2) / 1.1, (LON - 24.0) / 3.0)) +   # Crete front
              0.35 * smoothstep(2.5, 0.5, np.hypot((LAT - 34.0) / 1.5, (LON - 47.5) / 2.2)) +   # Zagros
              0.30 * smoothstep(2.5, 0.3, np.hypot((LAT - 19.5) / 2.0, (LON - 59.0) / 2.0)) +   # Arabian Sea
              0.20 * smoothstep(1.5, 0.2, np.hypot((LAT - 15.0) / 1.5, (LON - 41.0) / 2.5)))
    # keep the hero cities readable: Istanbul only partly veiled, Cairo/Nile/Gulf clear
    clear = (smoothstep(0.9, 0.3, np.hypot(LAT - 41.05, (LON - 29.0) * 0.75)) * 0.75)
    region = np.clip(region * (1 - clear), 0, 1)
    cov = smoothstep(0.42, 0.72, cl * 0.6 + region * 0.55 + 0.05 * n2) * smoothstep(0.02, 0.25, region)
    fine_c = fbm((H, W), 120 * (lon1 - lon0) / 44, 3, rng)
    cov = np.clip(cov * (0.6 + 0.6 * fine_c), 0, 1)
    cov = gblur(cov, 0.6 * ppd / 80)
    log('clouds done')
    # lights seen through cloud: dimmed and diffused
    rgb_b = np.stack([gblur(rgb[..., i], 5 * ppd / 80) for i in range(3)], -1)
    c3 = cov[..., None]
    rgb = rgb * (1 - c3 * 0.9) + rgb_b * c3 * 0.55
    rgb = np.clip(rgb, 0, 1)

    out = {}
    out['albedo'] = np.dstack([np.round(alb * 255), np.round(land * 255)]).astype(np.uint8)
    out['lights'] = np.round(np.sqrt(rgb) * 255).astype(np.uint8)
    out['clouds'] = np.round(cov * 255).astype(np.uint8)
    return out


REGION = (18.0, 62.0, 12.0, 48.0, 80)      # lon0, lon1, lat0, lat1, pixels per degree
WIDE = (-20.0, 110.0, -20.0, 72.0, 16)


AMBER = np.array([1.0, 0.52, 0.16])
WHITE = np.array([1.0, 0.80, 0.55])


def pack(albedo_rgba, lights_rgba):
    """repo limit is 2 MB per file: albedo -> JPEG (q92, no chroma subsampling); everything else -> one RGBA PNG:
    R = sqrt light intensity, G = LED-white fraction (8 levels), B = cloud cover (32 levels), A = land (16 levels).
    The shader rebuilds light colour as R^2 * mix(amber, warm white, G)."""
    def q(a, n):
        return (np.round(a.astype(np.float64) / 255 * (n - 1)) * (255 / (n - 1))).astype(np.uint8)
    li = lights_rgba
    r = (li[..., 0] / 255.0) ** 2
    bl = (li[..., 2] / 255.0) ** 2
    w = np.clip((bl / np.maximum(r, 1e-6) - AMBER[2]) / (WHITE[2] - AMBER[2]), 0, 1)
    w[li[..., 0] < 16] = 0
    data = np.dstack([li[..., 0], q(np.round(w * 255).astype(np.uint8), 8), q(li[..., 3], 32),
                      q(albedo_rgba[..., 3], 16)])
    return albedo_rgba[..., :3], data


def save_packed(texdir, tag, albedo_rgba, lights_rgba):
    rgb, data = pack(albedo_rgba, lights_rgba)
    Image.fromarray(rgb, 'RGB').save(os.path.join(texdir, 'albedo_%s.jpg' % tag), quality=92, subsampling=0,
                                     optimize=True)
    Image.fromarray(data, 'RGBA').save(os.path.join(texdir, 'data_%s.png' % tag), optimize=True)


def build_all(texdir, log=print):
    os.makedirs(texdir, exist_ok=True)
    for tag, (lo0, lo1, la0, la1, ppd), seed in (('reg', REGION, 7), ('wide', WIDE, 8)):
        m = gen_maps(lo0, lo1, la0, la1, ppd, seed, log=log)
        save_packed(texdir, tag, m['albedo'], np.dstack([m['lights'], m['clouds']]))
        log('wrote %s' % tag)


if __name__ == '__main__':
    import sys
    build_all(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tex'))
