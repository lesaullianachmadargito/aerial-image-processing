"""Where will the next dry-year fires start? A fire risk map tested on years it has not seen.

Run with QGIS Python for the grid, or any Python with GDAL:
    python-qgis.bat python/4_fire_risk.py <raw_dir>

Data: VIIRS S-NPP 375 m active fires (NASA FIRMS, yearly files), Hansen forest change,
Copernicus DEM, JRC surface water, ESA WorldCover, OpenStreetMap roads and villages.
Cells are 500 m. Training never uses anything recorded after the training years.
"""
import csv
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
from osgeo import gdal, osr
from scipy import ndimage as ndi
from scipy.optimize import minimize
from shapely.geometry import LineString, Point

gdal.UseExceptions()
RAW = Path(sys.argv[1])
HERE = Path(__file__).resolve().parents[1]
X0, Y0, X1, Y1 = 611160, 9712590, 644520, 9745770
C = 480  # 16 x 30 m
nx, ny = (X1 - X0) // C, (Y1 - Y0) // C


def read(name):
    return gdal.Open(str(RAW / "sat" / name)).ReadAsArray()


def block(a, f=np.mean):
    a = a[: ny * 16, : nx * 16].reshape(ny, 16, nx, 16)
    return f(a, axis=(1, 3))


loss, cover, mask = read("hansen_lossyear.tif"), read("hansen_treecover2000.tif"), read("hansen_datamask.tif")
dem, water = read("cop_dem.tif"), read("jrc_water_occurrence.tif")
if dem.shape != loss.shape:
    z = [s / d for s, d in zip(loss.shape, dem.shape)]
    dem = ndi.zoom(dem, z, order=1)
water = np.where(water > 100, 0, water)
land = block((water < 50).astype(float)) > 0.5

# --- hotspots on the grid ----------------------------------------------------
src, dst = osr.SpatialReference(), osr.SpatialReference()
src.ImportFromEPSG(4326)
src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
dst.ImportFromEPSG(32749)
tr = osr.CoordinateTransformation(src, dst)
years = list(range(2012, 2026))
hot = np.zeros((len(years), ny, nx), int)
detections = {}
for i, y in enumerate(years):
    pts = []
    with open(RAW / "firms" / f"{y}.csv", newline="") as f:
        for r in csv.DictReader(f):
            lat, lon = float(r["latitude"]), float(r["longitude"])
            if 111.9 < lon < 112.4 and -2.7 < lat < -2.2 and r["confidence"] in "nh" and r["type"] == "0":
                pts.append((lon, lat))
    n = 0
    for x, yy, _ in tr.TransformPoints(pts) if pts else []:
        c, r_ = int((x - X0) // C), int((Y1 - yy) // C)
        if 0 <= c < nx and 0 <= r_ < ny:
            hot[i, r_, c] += 1
            n += 1
    detections[y] = n
print("detections per year", detections)

# --- features known at the end of a given year -------------------------------
osm = json.loads((RAW / "sat/osm_roads.json").read_text(encoding="utf-8"))["elements"]
roads = [LineString([(p["lon"], p["lat"]) for p in e["geometry"]]) for e in osm if e["type"] == "way" and len(e.get("geometry", [])) > 1]
places = [Point(e["lon"], e["lat"]) for e in osm if e["type"] == "node"]
wat = json.loads((RAW / "sat/osm_water.json").read_text(encoding="utf-8"))["elements"]
canals = [LineString([(p["lon"], p["lat"]) for p in e["geometry"]]) for e in wat
          if e["type"] == "way" and e.get("tags", {}).get("waterway") in ("canal", "drain", "ditch") and len(e.get("geometry", [])) > 1]
gx, gy = np.meshgrid(X0 + C * (np.arange(nx) + 0.5), Y1 - C * (np.arange(ny) + 0.5))
cells = gpd.GeoSeries(gpd.points_from_xy(gx.ravel(), gy.ravel()), crs=32749)


def dist(geoms):
    u = gpd.GeoSeries(geoms, crs=4326).to_crs(32749).union_all()
    return cells.distance(u).to_numpy().reshape(ny, nx) / 1000


d_road, d_place, d_canal = dist(roads), dist(places), dist(canals)
channel = np.load(RAW / "sat/landscape.npz")["channel"] if (RAW / "sat/landscape.npz").exists() else water >= 50
d_river = block(ndi.distance_transform_edt(~channel) * 0.03)
height = block(dem)
low = height - ndi.minimum_filter(height, 9)  # height above the lowest ground within 2 km
tree = (cover >= 30) & (mask == 1)


def features(last):
    """Only information available at the end of year `last`."""
    k = last - 2000
    gone = block((tree & (loss > 0) & (loss <= k)).astype(float))
    recent = block((tree & (loss > k - 3) & (loss <= k)).astype(float))
    left = block((tree & ((loss == 0) | (loss > k))).astype(float))
    i = years.index(last) + 1
    past = (hot[:i] > 0).sum(0) / i
    near = ndi.uniform_filter((hot[:i] > 0).mean(0), 5)
    F = [left, gone, recent, left * (1 - left), np.log1p(d_road), np.log1p(d_place), np.log1p(d_canal),
         np.log1p(d_river), height, low, past, near]
    return np.stack([f.ravel() for f in F], 1)


NAMES = ["tree cover left", "cover lost since 2000", "cover lost in last 3 years", "forest edge", "distance to road",
         "distance to village", "distance to canal", "distance to river", "elevation", "height above local low ground",
         "years with fire", "fires nearby"]


def logit_fit(X, y, l2=1.0):
    m, s = X.mean(0), X.std(0) + 1e-9
    Z = np.c_[np.ones(len(X)), (X - m) / s]

    def f(w):
        t = Z @ w
        return np.logaddexp(0, t).sum() - y @ t + l2 * (w[1:] ** 2).sum() / 2, Z.T @ (1 / (1 + np.exp(-t)) - y) + l2 * np.r_[0, w[1:]]

    w = minimize(f, np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B").x
    return lambda Q: 1 / (1 + np.exp(-(np.c_[np.ones(len(Q)), (Q - m) / s] @ w))), w


def auc(y, p):
    o = np.argsort(p, kind="stable")
    ps = p[o]
    r = np.empty(len(p))
    u, inv, cnt = np.unique(ps, return_inverse=True, return_counts=True)
    r[o] = (np.cumsum(cnt) - (cnt - 1) / 2)[inv]
    n1 = y.sum()
    return float((r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1)))


def capture(y_count, p, share=0.2):
    """Share of detections inside the top `share` of the area; ties split evenly."""
    k = share * len(p)
    o = np.argsort(-p, kind="stable")
    ps, c = p[o], y_count[o].astype(float)
    for v in np.unique(ps):
        m = ps == v
        c[m] = c[m].mean()
    return float((c[: int(k)].sum() + c[int(k)] * (k - int(k))) / c.sum())


L = land.ravel()
res = []
maps = {}
for test in [2018, 2019, 2023, 2024]:
    if test not in years:
        continue
    fit_years = [y for y in range(2014, test)]
    X = np.concatenate([features(y - 1)[L] for y in fit_years])
    y = np.concatenate([(hot[years.index(v)] > 0).ravel()[L] for v in fit_years])
    predict, w = logit_fit(X, y.astype(float))
    Xt = features(test - 1)[L]
    cnt = hot[years.index(test)].ravel()[L]
    p = predict(Xt)
    base = Xt[:, 10] + 1e-6 * Xt[:, 11]
    if cnt.sum() < 10:
        continue
    r = dict(test_year=test, trained_on=f"{fit_years[0]}-{fit_years[-1]}", hotspots=int(cnt.sum()), burnt_cells=int((cnt > 0).sum()),
             cells=int(L.sum()), auc_model=round(auc(cnt > 0, p), 3), auc_past_fires_only=round(auc(cnt > 0, base), 3),
             top20_model=round(capture(cnt, p) * 100, 1), top20_past_fires_only=round(capture(cnt, base) * 100, 1))
    res.append(r)
    maps[test] = (p, cnt)
    print(r)
    if test == 2023:
        coef = sorted(zip(NAMES, w[1:].round(2)), key=lambda t: -abs(t[1]))
        print(coef)

# --- current map, trained on everything --------------------------------------
fit_years = list(range(2014, 2026))
X = np.concatenate([features(y - 1)[L] for y in fit_years])
y = np.concatenate([(hot[years.index(v)] > 0).ravel()[L] for v in fit_years])
predict, w = logit_fit(X, y.astype(float))
now = np.full(nx * ny, np.nan)
now[L] = predict(features(2025)[L])
full23 = np.full(nx * ny, np.nan)
full23[L] = maps[2023][0]
np.savez_compressed(RAW / "sat/fire.npz", now=now.reshape(ny, nx), p2023=full23.reshape(ny, nx), hot=hot, years=np.array(years),
                    extent=np.array([X0, X0 + nx * C, Y1 - ny * C, Y1]))
json.dump(dict(cell_m=C, detections=detections, tests=res, weights_2026={n: float(v) for n, v in zip(NAMES, w[1:].round(3))}),
          open(HERE / "data/fire_risk.json", "w"), indent=1)
