"""Clip public satellite layers to one 30 m grid (UTM 49S) for the landscape study.

Run with QGIS Python:  python-qgis.bat python/1_satellite_layers.py <raw_dir>

Landscape: 112.00-112.30 E, 2.60-2.30 S, western Central Kalimantan (33 x 33 km).
Every layer is read straight from its public cloud copy, only the window needed.
"""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from osgeo import gdal

gdal.UseExceptions()
for k, v in {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "GDAL_HTTP_MAX_RETRY": "5",
    "GDAL_HTTP_RETRY_DELAY": "2",
    "CPL_VSIL_CURL_ALLOWED_EXTENSIONS": ".tif",
    "GDAL_HTTP_MULTIRANGE": "YES",
}.items():
    gdal.SetConfigOption(k, v)

RAW = Path(sys.argv[1]) / "sat"
RAW.mkdir(parents=True, exist_ok=True)

EPSG = "EPSG:32749"
# 112.00-112.30 E / 2.60-2.30 S in UTM 49S, a whole number of 30 m cells
BOUNDS = (611160, 9712590, 644520, 9745770)

HANSEN = "/vsicurl/https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/Hansen_GFC-2025-v1.13_{}_00N_110E.tif"
S2 = "/vsicurl/https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/49/M/FT/{}/{}/{}/{}.tif"
SCENES = {
    "2018": (2018, 2, "S2A_49MFT_20180213_0_L2A"),
    "2026": (2026, 3, "S2C_49MFT_20260313_0_L2A"),
}

JOBS = []
for name in ("treecover2000", "lossyear", "datamask"):
    JOBS.append((HANSEN.format(name), f"hansen_{name}.tif", 30, "near"))
JOBS.append(("/vsicurl/https://storage.googleapis.com/global-surface-water/downloads2021/occurrence/occurrence_110E_0Nv1_4_2021.tif",
             "jrc_water_occurrence.tif", 30, "near"))
JOBS.append(("/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_S03_00_E112_00_DEM/Copernicus_DSM_COG_10_S03_00_E112_00_DEM.tif",
             "cop_dem.tif", 30, "bilinear"))
JOBS.append(("/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_S03E111_Map.tif",
             "worldcover_2021.tif", 30, "mode"))
for tag, (y, m, sid) in SCENES.items():
    for band, res in (("B02", 10), ("B03", 10), ("B04", 10), ("B08", 10), ("B05", 20), ("B11", 20), ("B12", 20), ("SCL", 20)):
        JOBS.append((S2.format(y, m, sid, band), f"s2_{tag}_{band}.tif", 10 if res == 10 else 20,
                     "near" if band == "SCL" else "bilinear"))
# More 2026 dates, only for NDVI: they fill places hidden by cloud in March
for tag, m, sid in (("2026b", 7, "S2C_49MFT_20260711_0_L2A"), ("2026c", 8, "S2B_49MFT_20260805_0_L2A"),
                    ("2026d", 9, "S2B_49MFT_20260914_0_L2A"), ("2026e", 9, "S2C_49MFT_20260919_0_L2A")):
    for band, res in (("B04", 20), ("B08", 20), ("SCL", 20)):
        JOBS.append((S2.format(2026, m, sid, band), f"s2_{tag}_{band}.tif", res, "near" if band == "SCL" else "average"))


def clip(job):
    src, out, res, how = job
    dst = RAW / out
    if dst.exists() and dst.stat().st_size > 10_000:
        return f"skip {out}"
    try:
        gdal.Warp(str(dst), src, dstSRS=EPSG, outputBounds=BOUNDS, xRes=res, yRes=res, resampleAlg=how,
                  creationOptions=["COMPRESS=DEFLATE", "TILED=YES"], multithread=True)
        return f"ok   {out} {dst.stat().st_size // 1024} kB"
    except Exception as err:  # report, keep the other layers going
        return f"FAIL {out}: {err}"


if __name__ == "__main__":
    with ThreadPoolExecutor(6) as pool:
        for line in pool.map(clip, JOBS):
            print(line, flush=True)

    # Oil palm planting year (Descals et al. 2024, Zenodo 11034131, CC BY 4.0): tiles 50608 and 50764 in sat/yop
    tiles = [str(p) for p in (RAW / "yop").glob("*.tif")]
    if tiles:
        gdal.Warp(str(RAW / "palm_year.tif"), tiles, dstSRS=EPSG, outputBounds=BOUNDS, xRes=30, yRes=30, resampleAlg="near",
                  creationOptions=["COMPRESS=DEFLATE"])
        print("ok   palm_year.tif")
