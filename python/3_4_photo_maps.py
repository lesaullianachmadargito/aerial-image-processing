"""Turn the photogrammetry output into web images and a few checked numbers.

python-qgis.bat python/3_4_photo_maps.py <odm_project>
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from osgeo import gdal
from PIL import Image
from scipy import ndimage as ndi

gdal.UseExceptions()
P = Path(sys.argv[1])
HERE = Path(__file__).resolve().parents[1]
files = dict(ortho=P / "odm_orthophoto/odm_orthophoto.tif", dsm=P / "odm_dem/dsm.tif", dtm=P / "odm_dem/dtm.tif")
info = {k: gdal.Open(str(f)) for k, f in files.items()}


def box(d):
    g = d.GetGeoTransform()
    return g[0], g[3] + g[5] * d.RasterYSize, g[0] + g[1] * d.RasterXSize, g[3]


for k, d in info.items():
    print(k, d.RasterXSize, d.RasterYSize, round(d.GetGeoTransform()[1], 4), [round(v, 1) for v in box(d)])
b = [box(d) for d in info.values()]
xmin, ymin, xmax, ymax = max(x[0] for x in b), max(x[1] for x in b), min(x[2] for x in b), min(x[3] for x in b)
W = 1500
res = (xmax - xmin) / W
H = int((ymax - ymin) / res)


def get(k, how):
    d = gdal.Warp("", str(files[k]), format="MEM", outputBounds=(xmin, ymin, xmin + W * res, ymin + H * res), width=W, height=H, resampleAlg=how, dstNodata=-9999 if k != "ortho" else None)
    return d.ReadAsArray()


o = get("ortho", "average")
rgb, alpha = np.moveaxis(o[:3], 0, -1), (o[3] > 0 if o.shape[0] > 3 else o[:3].sum(0) > 0)
dsm, dtm = get("dsm", "bilinear").astype("float32"), get("dtm", "bilinear").astype("float32")
ok = alpha & (dsm > -9000) & (dtm > -9000)
chm = np.where(ok, dsm - dtm, np.nan)


def shade(z):
    z = np.where(ok, z, np.nanmedian(z[ok]))
    gy, gx = np.gradient(ndi.gaussian_filter(z, 1), res)
    n = np.sqrt(gx ** 2 + gy ** 2 + 1)
    s = (-gx * -0.5 - gy * -0.5 * -1 + 0.707) / n
    return np.clip(0.55 + 0.55 * s, 0.35, 1.15)


def ramp(z, stops):
    v, c = np.array([s[0] for s in stops], float), np.array([[int(s[1][i:i + 2], 16) for i in (1, 3, 5)] for s in stops], float)
    return np.stack([np.interp(z, v, c[:, i]) for i in range(3)], -1)


def save(name, a, q=84):
    a = np.where(ok[..., None], a, 255)
    Image.fromarray(np.clip(a, 0, 255).astype("uint8")).save(HERE / "img" / f"{name}.jpg", quality=q, optimize=True)


lo, hi = np.percentile(dtm[ok], 1), np.percentile(dsm[ok], 99)
T = lambda f: lo + f * (hi - lo)
EL = [(T(0), "#1d5b79"), (T(.25), "#5fa777"), (T(.5), "#d9d38a"), (T(.75), "#c08552"), (T(1), "#f4efe6")]
CH = [(0, "#f3efe2"), (2, "#cfe0a8"), (8, "#7fb36b"), (16, "#2f7d4f"), (26, "#0d3b3a")]
save("ortho", np.where(alpha[..., None], rgb, 255), 86)
save("dsm", ramp(dsm, EL) * shade(dsm)[..., None])
save("dtm", ramp(dtm, EL) * shade(dtm)[..., None])
save("chm", ramp(np.nan_to_num(chm), CH) * (0.35 + 0.65 * shade(dsm))[..., None])
area = float(ok.sum() * res * res / 1e4)


def ground_unseen(limit=2.0, cell=0.5):
    """Share of the area farther than `limit` metres from any point classed as ground."""
    tif = P / "odm_dem/ground_count.tif"
    pdal = shutil.which("pdal") or str(Path(sys.executable).parents[2] / "bin/pdal.exe")
    pipe = [str(P / "odm_georeferencing/odm_georeferenced_model.laz"), dict(type="filters.expression", expression="Classification == 2"),
            dict(type="writers.gdal", filename=str(tif), output_type="count", resolution=cell, binmode=True, data_type="float32")]
    subprocess.run([pdal, "pipeline", "--stdin"], input=json.dumps(pipe), text=True, check=True)
    d = gdal.Warp("", str(tif), format="MEM", outputBounds=(xmin, ymin, xmin + W * res, ymin + H * res), xRes=cell, yRes=cell, resampleAlg="near", dstNodata=-1).ReadAsArray()  # not 0: GDAL nudges real zeros away from the nodata value
    far = ndi.distance_transform_edt(d < 1, sampling=cell) > limit
    zoom = (np.arange(H) * d.shape[0] // H)[:, None], (np.arange(W) * d.shape[1] // W)[None]
    far = far[zoom] & ok
    return float(far.sum() / ok.sum()), float((far & (chm > 2)).sum() / max(far.sum(), 1))


unseen, unseen_trees = ground_unseen()
out = dict(area_ha=round(area, 2), pixel_cm=round(info["ortho"].GetGeoTransform()[1] * 100, 2), dem_cm=round(info["dsm"].GetGeoTransform()[1] * 100, 1),
           ground_unseen=round(unseen * 100, 1), ground_unseen_under_trees=round(unseen_trees * 100, 1),
           elev_key=[[c, f"{v:.0f} m"] for v, c in EL], size=[W, H])
json.dump(out, open(HERE / "data/photo_maps.json", "w"), indent=1)
print(json.dumps(out, indent=1))
