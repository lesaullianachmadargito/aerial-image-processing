"""Collect every result into data.js for the page. Text is built from the result files, so page and data cannot drift apart.

python 8_web_data.py <palm_work_dir>
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import openpyxl
from scipy.optimize import linear_sum_assignment

from crowns import GSD, peaks

HERE = Path(__file__).resolve().parents[1]
R = lambda n: json.loads((HERE / "data" / n).read_text(encoding="utf-8"))
work = Path(sys.argv[1])
rv = R("palm_error_review.json")
ph, pm, pc, s2, ld, ins, fr, fp = R("photogrammetry.json"), R("photo_maps.json"), R("palm_count_test.json"), R("second_site.json"), R("luca_summary.json"), R("inspection.json"), R("fire_risk.json"), R("fire_points.json")
c0 = lambda v: f"{v:,.0f}"

# --- photogrammetry
a, z = ph["table"][0], ph["table"][-1]
lo = ph["leave_one_out"]
photo = dict(
    lead=f"I processed 103 public drone photos of a forest road and compared each setting with surveyed points. The software had read centimetre-grade RTK positions as ordinary 10 m GPS. That alone put the map about {a['z'] / 100:.0f} m too low. With the true accuracy, three control points and a shutter correction, the vertical error is {z['z']:.0f} cm. I then left out each of the five surveyed points in turn. The error stayed at {lo['z']:.0f} cm vertical and {lo['xy']:.0f} cm horizontal.",
    caption=f"{pm['area_ha']} ha, {pm['pixel_cm']} cm orthophoto and {pm['dem_cm']:.0f} cm height models, made with OpenDroneMap. On {pm['ground_unseen']:.0f}% of the area no ground was seen within 2 m, almost all of it under trees. The ground model is a guess there, and so is tree height.",
    table=ph["table"] + [dict(name="Final setting, each point left out once", n=lo["n"], xy=lo["xy"], z=lo["z"])],
    sop=["Read the accuracy field in the RTK log. Do not accept the software default.", "Keep at least three control points on the ground, even with an RTK aircraft. They remove the height bias.",
         "Hold back two or more points as check points and report their error with every map.", "For a camera with a rolling shutter, correct for flight speed or fly slower.", "Photos do not see ground under a closed canopy. For a terrain model of mature palm, use LiDAR or fly before the canopy closes."],
    layers=dict(dsm=dict(name="Surface model", key=pm["elev_key"]), dtm=dict(name="Ground model", key=pm["elev_key"]),
                chm=dict(name="Height above ground", key=[["#f3efe2", "0 m"], ["#cfe0a8", "2 m"], ["#7fb36b", "8 m"], ["#2f7d4f", "16 m"], ["#0d3b3a", "26 m"]])))

# --- palms: pick tiles by rule, not by looks
zf, d = [{k: f[k] for k in f.files} for f in (np.load(work / "test_out.npz"), np.load(work / "test.npz", allow_pickle=True))]
LIM = 1.5 / GSD
tiles, errs = [], []
for i, (h, p) in enumerate(zip(zf["H"].astype("float32"), d["P"])):
    q, t = peaks(h, pc["threshold"]), np.array(p, float).reshape(-1, 5)
    dd = np.hypot(q[:, None, 0] - t[None, :, 0], q[:, None, 1] - t[None, :, 1]) if len(q) and len(t) else np.zeros((len(q), len(t)))
    ii, jj = linear_sum_assignment(np.where(dd < LIM, dd, 1e4)) if dd.size else ([], [])
    ok = [(x, y) for x, y in zip(ii, jj) if dd[x, y] < LIM]
    fpi, fni = sorted(set(range(len(q))) - {x for x, _ in ok}), sorted(set(range(len(t))) - {y for _, y in ok})
    g = lambda arr, ix: [[round(float(arr[k][0]), 1), round(float(arr[k][1]), 1)] for k in ix]
    tiles.append(dict(i=i, tp=g(q, [x for x, _ in ok]), fp=g(q, fpi), fn=g(t, fni), labelled=len(t), counted=len(q), sick=int(t[:, 4].sum()) if len(t) else 0))
    errs.append(len(fpi) + len(fni))
errs = np.array(errs)
dense = [t["i"] for t in tiles if t["labelled"] >= 6]
med = float(np.median(errs[dense]))
typical = min(dense, key=lambda i: (abs(errs[i] - med), i))
worst = int(np.argmax(errs))
clean = max((i for i in dense if errs[i] == 0), key=lambda i: tiles[i]["labelled"], default=dense[0])
sick = max(dense, key=lambda i: (tiles[i]["sick"], -errs[i]))
pick = []
for name, i in (("Typical", typical), ("Most errors", worst), ("No error", clean), ("Most diseased", sick)):
    f = f"tile_{name.lower().replace(' ', '_')}.jpg"
    cv2.imwrite(str(HERE / "img" / f), cv2.resize(d["X"][i], (640, 640), interpolation=cv2.INTER_CUBIC), [cv2.IMWRITE_JPEG_QUALITY, 82])
    pick.append(dict(tiles[i], name=name, img=f))
T = s2["total"]
hl, sk = rv["found"]["healthy"], rv["found"]["sick"]
palm = dict(
    lead=f"A small network learned crown centres from 8,001 labelled palms, then counted separate plantation blocks once. It counted {pc['counted']} palms where {pc['labelled']} were labelled. The total looks almost perfect, and it hides real errors: at a tolerance of 1.5 m the position score F1 is only {pc['f1']:.2f}. So I looked at every disagreement.",
    table=[["Palms labelled", c0(pc["labelled"])], ["Palms counted", c0(pc["counted"])], ["F1 within 1.5 m, set before the test", f"{pc['f1']:.2f}"], ["F1 within 2.5 m", f"{rv['tolerance_m']['2.5']['f1']:.2f}"],
           ["Healthy palms found, away from tile edges", f"{hl[0]} of {hl[1]}"], ["Sick palms found, away from tile edges", f"{sk[0]} of {sk[1]}"], ["Second estate, F1 on 4 plots", f"{T['f1']:.2f}"], ["Time on a laptop, no graphics card", f"{pc['seconds_per_ha']:.1f} s per ha"]],
    limits=[f"Shadows. {rv['extra_shadow']} extra marks sit on the shadow of a palm on open ground. A shadow has no height, so check each mark against the height model, or fly when the sun is high.",
            f"Sick palms. The model finds {hl[0] / hl[1] * 100:.0f}% of healthy palms and {sk[0] / sk[1] * 100:.0f}% of sick ones. A low count can therefore mean disease, not empty points. Those places go to a field team first.",
            f"Labels. {rv['same_palm_label_off_centre']} pairs are the same palm with a label box drawn off the crown centre, and {rv['extra_palm_without_label']} extra marks are palms that nobody labelled. The reference needs checking as much as the model.",
            f"Another estate. The block at the top of this page is a different country, drone and palm age. On four random plots of {s2['plot_m']} x {s2['plot_m']} m, marked on the image before the model ran, it agreed on {T['both']} palms, added {T['model_only'] or 'none'} and missed {T['eye_only']}, mostly small palms under larger ones."],
    tiles=pick)

# --- land
A, B = ld["after_2014"]["all"], ld["after_2014"]["river_buffer"]
sh = A["palm_planted_before_2014"] / A["total"] * 100
short = {"Before Nov 2005": "Before Nov 2005", "Period 1: Nov 2005 - Nov 2007": "Nov 2005 to Nov 2007", "Period 2: Dec 2007 - Dec 2009": "Dec 2007 to Dec 2009",
         "Period 3: Jan 2010 - 9 May 2014": "Jan 2010 to 2013", "2014, split year: needs a dated image": "2014, needs dated image"}
per = [dict(name=short[p["period"]], ha=p["ha"], buf=p["ha_in_river_buffer"]) for p in ld["periods"][:-1]]
per += [dict(name="2015 to 2025, on palm planted before 2014", ha=A["palm_planted_before_2014"], buf=B["palm_planted_before_2014"], hot=True),
        dict(name="2015 to 2025, all other land", ha=A["total"] - A["palm_planted_before_2014"], buf=B["total"] - B["palm_planted_before_2014"])]
land = dict(
    title="Not all lost tree cover is new clearing",
    lead=f"Satellite records show {c0(A['total'])} ha of tree cover lost in this landscape from 2015 to 2025. {sh:.0f}% of it, {c0(A['palm_planted_before_2014'])} ha, already carried oil palm planted before 2014. That is replanting. Counting it as clearing would send people to the wrong place. Along the river the picture reverses: {B['total'] - B['palm_planted_before_2014']:.0f} of {B['total']:.0f} ha was not old palm.",
    periods=per, key=[["#6c757d", "Before Nov 2005"], ["#f0c419", "Nov 2005 to Nov 2007"], ["#f08c00", "Dec 2007 to Dec 2009"], ["#d64045", "2010 to 2014"], ["#be146e", "2015 to 2025"], ["#2e86ab", "2015 to 2025, old palm"]],
    sites=[{k: r[k] for k in ("rank", "grid", "stop", "ha", "year", "ndvi", "image", "ask", "x", "y")} for r in ins["all"]],
    stops=ins["top_stops"][:6], sample=ins["sample_total"],
    note=f"{ins['sites']} sites of half a hectare or more changed inside the 100 m buffer since 2019. {ins['stops']} take-off points reach all of them and {ins['stops_for_80pct']} cover 80% of the area. Turn on the sites and choose one to read what to check.")

# --- fire
t23, t19 = [next(t for t in fr["tests"] if t["test_year"] == y) for y in (2023, 2019)]
det = {int(k): v for k, v in fr["detections"].items()}
dry = sum(det[y] for y in (2015, 2019, 2023))
fire = dict(
    title="Prepare before the dry year, with the simplest map that works",
    lead=f"Three dry years, 2015, 2019 and 2023, hold {dry / sum(det.values()) * 100:.0f}% of all fire detections since 2012. I trained a risk model and tested it on years it had not seen. In 2023 the top 20% of land held {t23['top20_model']:.0f}% of detections, against {t23['top20_past_fires_only']:.0f}% for a plain map of past fires. The gain is small, and in the quiet year 2018 the plain map won. For patrol planning I would start with past fires and use the model as a second opinion.",
    tests=fr["tests"], years=sorted(det.items()), nx=fp["nx"], ny=fp["ny"], points=fp["hot2023"])

# --- operations workbook, read after Excel has calculated it
wb = openpyxl.load_workbook(HERE / "files/aerial-operations.xlsx", data_only=True)
w = wb["Dashboard"]
steps = [r[:3] for r in wb["SOP checklist"].iter_rows(values_only=True) if isinstance(r[0], int)]
stages = {"Plan and prepare": ("Plan", "Before take-off"), "Fly and process": ("In flight", "After landing", "Processing"), "Check and deliver": ("Quality check", "Delivery")}
v = lambda c: w[c].value
ops = dict(
    lead="A survey team loses time on repeat flights, equipment that is not ready and maps that arrive late. This workbook puts the three in one place. Six gates check every flight on the same evening, while the aircraft is still at the estate.",
    table=[["Flights flown", v("B4")], ["Accepted", v("B5")], ["To repeat", v("B6")], ["Area accepted", c0(v("B8")) + " ha"], ["Equipment ready today", v("B10")], ["Average equipment availability", f"{v('B11') * 100:.0f}%"],
           ["Requests delivered on time", f"{v('B13')} of {v('B13') + v('B14')}"], ["Working days from last flight to delivery", f"{v('B15'):.1f}"], ["Requests that need height approval", v("B16")], ["Flights after the survey rover passed its calibration date", v("B19")]],
    sop=[[h, [t for _, k, t in steps if k in g]] for h, g in stages.items()],
    reading=v("A22").replace("Check that column before take-off.", "The plan showed the problem before anyone took off, so the check moves to planning.") + f" {v('B19')} flights used a survey rover past its calibration date. Their maps stay on hold until the rover is checked.")
summ = [["Is the map accurate enough to measure from?", f"Vertical error {z['z']:.0f} cm at check points, down from {a['z']:.0f} cm. The cause was one accuracy setting, then the camera shutter."],
        ["Can the palm count be trusted?", f"{pc['counted']} counted against {pc['labelled']} labelled on unseen blocks. It finds {hl[0] / hl[1] * 100:.0f}% of healthy palms but {sk[0] / sk[1] * 100:.0f}% of sick ones, so a low count needs a visit."],
        ["Is lost tree cover new clearing?", f"Not always. {sh:.0f}% of the loss from 2015 to 2025 stood on palm planted before 2014."],
        ["Where should the drone fly first?", f"{ins['sites']} changed sites in the river buffer, reached from {ins['stops']} take-off points. {ins['stops_for_80pct']} of them cover 80% of the area."],
        ["Where should fire patrols prepare?", "In the 20% of land that held most past fires, before the next dry year. A trained model added little to that simple map."]]
D = dict(ops=ops, sum=summ, site=dict(points=s2["points"], ha=s2["ha"], per_ha=s2["per_ha"], counted=s2["counted"]), photo=photo, palm=palm, land=land, fire=fire,
         notes=dict(xlsx="Equipment status, 16 map requests, flight log with six quality gates, delivery dates and an 18-step SOP. 603 live formulas. The estate is fictional and the 47 flights are simulated.",
                    csv=f"{ins['sites']} river buffer sites in order of priority, with the question to answer at each one. Grid references only."),
         limits=["The photogrammetry test uses one site of a few hectares with five surveyed points, two of them held back. A plantation block needs its own check points.",
                 "Tree cover loss at 30 m misses small clearings and does not say who caused a change. Every site here is a reason to look, not a finding against anyone. Exact coordinates are left out for that reason.",
                 "The buffer is 100 m along the main river. Smaller streams need 50 m and a better stream map than the public one.",
                 "Oil palm planting year ends in 2021, so palm planted later is counted as other land.",
                 "Fire detections are heat signals of 375 m. Some fires are missed under cloud and smoke."])
(HERE / "data.js").write_text("window.D=" + json.dumps(D, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print(photo["lead"], palm["lead"], land["lead"], fire["lead"], *palm["limits"], sep="\n")
print({t["name"]: (len(t["tp"]), len(t["fp"]), len(t["fn"]), t["sick"]) for t in pick}, len((HERE / "data.js").read_text(encoding="utf-8")) // 1024, "kB")
