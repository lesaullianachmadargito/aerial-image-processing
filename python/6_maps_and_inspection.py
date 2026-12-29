"""Map layers for the page, the ranked drone inspection list and the ground-truth sample.

python-qgis.bat python/6_maps_and_inspection.py <raw_dir>

The inspection list uses grid references, not coordinates. A satellite signal is a reason
to look, not a finding against whoever holds the land.
"""
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
from osgeo import gdal
from PIL import Image
from scipy import ndimage as ndi

gdal.UseExceptions()
RAW = Path(sys.argv[1]) / "sat"
HERE = Path(__file__).resolve().parents[1]
IMG, DATA = HERE / "img", HERE / "data"
z = np.load(RAW / "landscape.npz")
loss, tree, buf, channel = z["loss"], z["tree"], z["buffer"], z["channel"]
old_palm = z["old_palm"]
n26, n18, ok26, ok18 = z["ndvi26"], z["ndvi18"], z["ok26"], z["ok18"]
H, W = loss.shape


def band(tag, b):
    return gdal.Open(str(RAW / f"s2_{tag}_{b}.tif")).ReadAsArray().astype("float32")


def rgb(tag):
    out = []
    for b in ("B04", "B03", "B02"):
        a = band(tag, b)
        a = a[: H * 3, : W * 3].reshape(H, 3, W, 3).mean((1, 3))
        lo, hi = np.percentile(a, [1, 98.5])
        out.append(np.clip((a - lo) / (hi - lo), 0, 1) ** 0.8)
    return (np.stack(out, -1) * 255).astype("uint8")


for tag in ("2018", "2026"):
    Image.fromarray(rgb(tag)).save(IMG / f"s2_{tag}.jpg", quality=82, optimize=True)

COL = {"p0": (108, 117, 125), "p1": (240, 196, 25), "p2": (240, 140, 0), "p3": (214, 64, 69), "p4": (190, 20, 110), "old": (46, 134, 171)}
CLS = np.zeros((H, W), "uint8")
for k, (a, b) in enumerate([(1, 5), (6, 7), (8, 9), (10, 14), (15, 25)], 1):
    CLS[tree & (loss >= a) & (loss <= b)] = k
CLS[(CLS == 5) & old_palm] = 6  # replanting of palm that stood before 2014
rgba = np.zeros((H, W, 4), "uint8")
for k, c in enumerate(COL.values(), 1):
    rgba[CLS == k] = (*c, 235)
Image.fromarray(rgba).quantize(16).save(IMG / "loss_periods.png", optimize=True)
r2 = np.zeros((H, W, 4), "uint8")
r2[buf] = (0, 170, 200, 150)
r2[channel] = (11, 72, 107, 255)
r2[buf & tree & (loss >= 15)] = (255, 45, 85, 255)
Image.fromarray(r2).quantize(8).save(IMG / "river_buffer.png", optimize=True)

# --- inspection list ---------------------------------------------------------
recent = buf & tree & (loss >= 19)
grown = ndi.binary_dilation(recent, iterations=2)
lab, n = ndi.label(grown, structure=np.ones((3, 3)))
n26b = n26[: H * 3, : W * 3].reshape(H, 3, W, 3)
okb = ok26[: H * 3, : W * 3].reshape(H, 3, W, 3)
ndvi = np.where(okb, n26b, np.nan)
with np.errstate(all="ignore"):
    ndvi = np.nanmean(ndvi, (1, 3))
# later 2026 dates (20 m), brought to the 30 m grid; newest clear view wins
date = np.where(np.isnan(ndvi), "", "2026-03-13").astype("U10")
yi, xi = ((np.arange(H) + 0.5) * 1.5).astype(int), ((np.arange(W) + 0.5) * 1.5).astype(int)
for tag, day in (("2026b", "2026-07-11"), ("2026c", "2026-08-05"), ("2026d", "2026-09-14"), ("2026e", "2026-09-19")):
    r, n = band(tag, "B04"), band(tag, "B08")
    s = band(tag, "SCL").astype(int)
    v = np.where(np.isin(s, [0, 1, 3, 8, 9, 10]), np.nan, (n - r) / np.maximum(n + r, 1))[np.ix_(yi, xi)]
    got = ~np.isnan(v)
    ndvi[got], date[got] = v[got], day
rows = []
for i, sl in enumerate(ndi.find_objects(lab), 1):
    m = (lab[sl] == i) & recent[sl]
    ha = m.sum() * 0.09
    if ha < 0.5:
        continue
    yy, xx = np.where(m)
    cy, cx = yy.mean() + sl[0].start, xx.mean() + sl[1].start
    v = ndvi[sl][m]
    d = date[sl][m]
    v, d = v[~np.isnan(v)], d[d != ""]
    on_palm = float(old_palm[sl][m].mean())
    last = int(np.bincount(loss[sl][m]).argmax()) + 2000
    rows.append(dict(cy=cy, cx=cx, ha=round(float(ha), 1), year=last, ndvi=round(float(np.median(v)), 2) if len(v) else None,
                     old_palm=round(on_palm, 2), seen=round(len(v) / m.sum(), 2), image=str(max(d)) if len(d) else None))
G = 2000 / 30  # 2 km grid


def ref(cy, cx):
    return f"{chr(65 + int(cx // G))}{int(cy // G) + 1:02d}"


for r in rows:
    bare = 0.5 if r["ndvi"] is None else float(np.clip((0.75 - r["ndvi"]) / 0.4, 0, 1))
    r["score"] = round(50 * min(r["ha"] / 5, 1) + 30 * bare + 20 * (r["year"] - 2018) / 7, 1)
    r["ask"] = ("Old palm: were new palms kept out of the buffer?" if r["old_palm"] >= 0.5 else
                "Bare ground: what cleared it, and is water carrying soil to the river?" if (r["ndvi"] or 0) < 0.5 else
                "Regrowth: is it native cover or a crop?")
    r["grid"] = ref(r["cy"], r["cx"])
rows.sort(key=lambda r: -r["score"])
for k, r in enumerate(rows, 1):
    r["rank"] = k
# one take-off point serves sites within 1.5 km
todo, stops = rows[:], []
while todo:
    c = max(todo, key=lambda q: sum(s["score"] for s in todo if math.hypot(s["cy"] - q["cy"], s["cx"] - q["cx"]) * 30 <= 1500))
    g = [s for s in todo if math.hypot(s["cy"] - c["cy"], s["cx"] - c["cx"]) * 30 <= 1500]
    stops.append(dict(stop=len(stops) + 1, grid=c["grid"], sites=len(g), ha=round(sum(s["ha"] for s in g), 1), score=round(sum(s["score"] for s in g), 1)))
    for s in g:
        s["stop"] = len(stops)
        todo.remove(s)
with open(DATA / "inspection_list.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["rank", "grid_2km", "take_off_stop", "area_ha", "year_of_change", "ndvi_2026", "newest_clear_image", "clear_view_share", "share_on_palm_planted_before_2014", "question_for_the_pilot", "score"])
    for r in rows:
        w.writerow([r["rank"], r["grid"], r["stop"], r["ha"], r["year"], r["ndvi"], r["image"], r["seen"], r["old_palm"], r["ask"], r["score"]])
tot = sum(r["ha"] for r in rows)
cum = np.cumsum([s["ha"] for s in stops])
k80 = int(np.searchsorted(cum, 0.8 * tot) + 1)
from collections import Counter
summary = dict(questions=Counter(r["ask"].split(":")[0] for r in rows), sites=len(rows), ha=round(tot, 1), stops=len(stops), stops_for_80pct=k80,
               recent_buffer_loss_ha=round(float(recent.sum() * 0.09), 1), all=rows, seen_sites=sum(r["ndvi"] is not None for r in rows), top=rows[:12], top_stops=stops[:10])
for r in rows:
    r["x"], r["y"] = round(r.pop("cx") / W, 4), round(r.pop("cy") / H, 4)

# --- ground-truth sample (RSPO guide names Yamane; 50 per class is the usual floor) ---
N = {k: int((CLS == i).sum()) for i, k in enumerate(["before 2005", "period 1", "period 2", "period 3 and 2014", "period 4", "period 4 on old palm"], 1)}
tot_px = sum(N.values())
ny = math.ceil(tot_px / (tot_px * 0.05 ** 2 + 1))
alloc = {k: max(50, round(ny * v / tot_px)) for k, v in N.items()}
summary["yamane_n"] = ny
summary["sample"] = alloc
summary["sample_total"] = sum(alloc.values())
json.dump(summary, open(DATA / "inspection.json", "w"), indent=1)
print(json.dumps({k: v for k, v in summary.items() if k not in ("top", "all")}, indent=1))
print(rows[:3])

# --- fire layers -------------------------------------------------------------
if (RAW / "fire.npz").exists():
    f = np.load(RAW / "fire.npz")
    for name, a in (("fire_2023", f["p2023"]), ("fire_now", f["now"])):
        q = np.full(a.shape, np.nan)
        m = ~np.isnan(a)
        q[m] = ndi_rank = (np.argsort(np.argsort(a[m])) + 0.5) / m.sum()
        im = np.zeros((*a.shape, 4), "uint8")
        for lo, hi, c in ((0.95, 1.01, (189, 0, 38, 215)), (0.8, 0.95, (240, 59, 32, 190)), (0.6, 0.8, (254, 178, 76, 150))):
            im[(q >= lo) & (q < hi)] = c
        Image.fromarray(im).save(IMG / f"{name}.png", optimize=True)
    hot, yrs = f["hot"], list(f["years"])
    ys, xs = np.where(hot[yrs.index(2023)] > 0)
    json.dump(dict(nx=int(hot.shape[2]), ny=int(hot.shape[1]), hot2023=[[int(x), int(y), int(hot[yrs.index(2023), y, x])] for y, x in zip(ys, xs)]),
              open(DATA / "fire_points.json", "w"))
