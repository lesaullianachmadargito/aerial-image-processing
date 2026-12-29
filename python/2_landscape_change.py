"""Land-use change, river buffers and a drone inspection list for the study landscape.

Run with QGIS Python:  python-qgis.bat python/2_landscape_change.py <raw_dir>

Rules used
- Assessment periods: RSPO Guidance for Land Use Change Analysis, March 2017 (Annex 3), section 1.b.
- River buffers: PP 38/2011 Article 10, undiked rivers outside urban areas:
  100 m when the catchment is larger than 500 km2, 50 m otherwise.
- Oil palm planting year: Descals et al. 2024, 1990 to 2021, 30 m.
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
from osgeo import gdal, ogr, osr
from scipy import ndimage as ndi
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

gdal.UseExceptions()
RAW = Path(sys.argv[1]) / "sat"
HERE = Path(__file__).resolve().parents[1]
OUT = HERE / "data"
OUT.mkdir(exist_ok=True)
CRS = "EPSG:32749"
HA30 = 0.09


def read(name):
    ds = gdal.Open(str(RAW / name))
    return ds.ReadAsArray(), ds.GetGeoTransform()


cover, GT = read("hansen_treecover2000.tif")
loss, _ = read("hansen_lossyear.tif")
mask, _ = read("hansen_datamask.tif")
water, _ = read("jrc_water_occurrence.tif")
H, W = cover.shape
water = np.where(water > 100, 0, water)


def rasterize(gdf, shape_=(H, W), gt=GT):
    mem = gdal.GetDriverByName("MEM").Create("", shape_[1], shape_[0], 1, gdal.GDT_Byte)
    mem.SetGeoTransform(gt)
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(32749)
    mem.SetProjection(srs.ExportToWkt())
    vec = ogr.GetDriverByName("Memory").CreateDataSource("m")
    lyr = vec.CreateLayer("l", srs)
    for g in gdf:
        f = ogr.Feature(lyr.GetLayerDefn())
        f.SetGeometry(ogr.CreateGeometryFromWkb(g.wkb))
        lyr.CreateFeature(f)
    gdal.RasterizeLayer(mem, [1], lyr, burn_values=[1])
    return mem.ReadAsArray().astype(bool)


def osm(name):
    return json.loads((RAW / name).read_text(encoding="utf-8"))["elements"]


# --- rivers -----------------------------------------------------------------
lines, areas = [], []
for e in osm("osm_water.json"):
    tags = e.get("tags", {})
    if e["type"] == "way" and len(e.get("geometry", [])) > 1:
        pts = [(p["lon"], p["lat"]) for p in e["geometry"]]
        if tags.get("waterway") == "river":
            lines.append((tags.get("name") or "unnamed river", LineString(pts)))
        elif tags.get("natural") == "water" and tags.get("water") in (None, "river", "oxbow") and pts[0] == pts[-1] and len(pts) > 3:
            areas.append(Polygon(pts).buffer(0))
    if e["type"] == "relation":
        outer = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in e["members"]
                 if m.get("role") == "outer" and len(m.get("geometry", [])) > 1]
        from shapely.ops import polygonize
        areas += list(polygonize(unary_union(outer)))

riv = gpd.GeoDataFrame({"name": [n for n, _ in lines]}, geometry=[g for _, g in lines], crs=4326).to_crs(CRS)
wat = gpd.GeoDataFrame(geometry=areas, crs=4326).to_crs(CRS) if areas else gpd.GeoDataFrame(geometry=[], crs=CRS)

# Open water seen in at least half of the 1984-2021 satellite record, connected to a mapped river
occ = water >= 50
lab, n = ndi.label(occ, structure=np.ones((3, 3)))
near_river = rasterize(riv.buffer(60)) if len(riv) else np.zeros((H, W), bool)
keep = np.unique(lab[near_river & occ])
channel = np.isin(lab, keep[keep > 0])
if len(wat):
    channel |= rasterize(wat.geometry)
channel |= rasterize(riv.buffer(15)) if len(riv) else False

dist = ndi.distance_transform_edt(~channel) * 30
buffer100 = (dist > 0) & (dist <= 100)

# --- change by RSPO period ---------------------------------------------------
tree2000 = (cover >= 30) & (mask == 1)
PERIODS = [
    ("Before Nov 2005", range(1, 6)),
    ("Period 1: Nov 2005 - Nov 2007", range(6, 8)),
    ("Period 2: Dec 2007 - Dec 2009", range(8, 10)),
    ("Period 3: Jan 2010 - 9 May 2014", range(10, 14)),
    ("2014, split year: needs a dated image", range(14, 15)),
    ("Period 4: after 9 May 2014", range(15, 26)),
]
rows = []
for label, yrs in PERIODS:
    m = tree2000 & np.isin(loss, list(yrs))
    rows.append(dict(period=label, ha=round(float(m.sum() * HA30), 1),
                     ha_in_river_buffer=round(float((m & buffer100).sum() * HA30), 1)))
# Loss on land that already carried oil palm is replanting or old palm, not new clearing
palm, _ = read("palm_year.tif")
late = tree2000 & (loss >= 15)
old_palm = (palm > 0) & (palm <= 2013)
new_palm = (palm >= 2014) & (palm <= 2021)
split = {}
for key, zone in (("all", np.ones_like(late)), ("river_buffer", buffer100)):
    split[key] = dict(total=round(float((late & zone).sum() * HA30), 1),
                      palm_planted_before_2014=round(float((late & zone & old_palm).sum() * HA30), 1),
                      palm_planted_2014_2021=round(float((late & zone & new_palm).sum() * HA30), 1),
                      not_palm_by_2021=round(float((late & zone & ~old_palm & ~new_palm).sum() * HA30), 1))
yearly = {2000 + y: round(float((tree2000 & (loss == y)).sum() * HA30), 1) for y in range(1, 26)}

# --- Sentinel-2: what does the buffer look like now -------------------------
def s2(tag, band):
    a, gt = read(f"s2_{tag}_{band}.tif")
    return a.astype("float32"), gt


def index(tag):
    red, gt = s2(tag, "B04")
    nir, _ = s2(tag, "B08")
    off = 0
    red, nir = red + off, nir + off
    ndvi = (nir - red) / np.maximum(nir + red, 1)
    scl, _ = read(f"s2_{tag}_SCL.tif")
    scl = np.kron(scl, np.ones((2, 2), "uint8"))[: ndvi.shape[0], : ndvi.shape[1]]
    clear = ~np.isin(scl, [0, 1, 3, 8, 9, 10])
    return ndvi, clear, gt


ndvi18, ok18, GT10 = index("2018")
ndvi26, ok26, _ = index("2026")
buf10 = np.kron(buffer100, np.ones((3, 3), bool))[: ndvi26.shape[0], : ndvi26.shape[1]]
ok = ok18 & ok26
stats = dict(
    river_channel_ha=round(float(channel.sum() * HA30), 1),
    buffer_ha=round(float(buffer100.sum() * HA30), 1),
    clear_pct=round(float(ok.mean() * 100), 1),
    buffer_clear_pct=round(float(ok[buf10].mean() * 100), 1),
    ndvi_median_2018=round(float(np.median(ndvi18[ok & ~buf10])), 3),
    ndvi_median_2026=round(float(np.median(ndvi26[ok & ~buf10])), 3),
)

np.savez_compressed(RAW / "landscape.npz", loss=loss, cover=cover, channel=channel, buffer=buffer100,
                    tree=tree2000, old_palm=old_palm, ndvi18=ndvi18, ndvi26=ndvi26, ok18=ok18, ok26=ok26, gt=np.array(GT), gt10=np.array(GT10))
riv.to_file(OUT / "landscape.gpkg", layer="river_lines", driver="GPKG")
json.dump(dict(area_ha=round(H * W * HA30), tree_cover_2000_ha=round(float(tree2000.sum() * HA30)),
               periods=rows, after_2014=split, yearly=yearly, **stats), open(OUT / "luca_summary.json", "w"), indent=1)
print(json.dumps(dict(periods=rows, **stats), indent=1))
print(split)
