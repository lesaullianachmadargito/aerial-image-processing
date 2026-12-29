"""Build files/aerial-operations.xlsx: equipment, requests, flight log, quality gates, delivery, SOP.

python 7_operations_workbook.py
Fictional estate and simulated flights. Every status and total in the file is a live formula.
"""
import math
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

random.seed(41)
HERE = Path(__file__).resolve().parents[1]
wb = Workbook()
NAVY, BLUE, PALE, LINE = "14253D", "0000FF", "E4EDF3", "C9D3DB"
F = lambda **k: Font(name="Arial", size=k.pop("size", 10), **k)
thin = Border(bottom=Side(style="thin", color=LINE))


def sheet(title, note, heads, widths, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    ws["A1"] = title
    ws["A1"].font = F(size=15, bold=True, color=NAVY)
    ws["A2"] = note
    ws["A2"].font = F(color="4A5A68")
    for i, (h, w) in enumerate(zip(heads, widths), 1):
        c = ws.cell(4, i, h)
        c.font = F(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor=NAVY)
        c.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[L(i)].width = w
    if heads:
        ws.row_dimensions[4].height = 60
        ws.freeze_panes = "B5"
        ws.sheet_view.zoomScale = 90
    ws.sheet_view.showGridLines = False
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return ws


def put(ws, r, vals, fmts={}):
    for i, v in enumerate(vals, 1):
        c = ws.cell(r, i, v)
        formula = isinstance(v, str) and v.startswith("=")
        c.font = F(color="000000" if formula or isinstance(v, str) else BLUE)
        c.border = thin
        c.alignment = Alignment(vertical="top", wrap_text=isinstance(v, str) and not formula and len(v) > 26)
        if i in fmts:
            c.number_format = fmts[i]
        elif isinstance(v, date):
            c.number_format = "dd mmm yyyy"


def colour(ws, rng, first, good, bad):
    for words, fill in ((good, "CFE8D5"), (bad, "F6C9CF")):
        for w in words:
            ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{first}="{w}"'], fill=PatternFill("solid", bgColor=fill)))


# ---------------------------------------------------------------- Read me
ws = sheet("Read me", "Aerial survey operations workbook. Fictional estate, simulated flights, 2 to 27 November 2026.", [], [], True)
ws.column_dimensions["A"].width = 24
ws.column_dimensions["B"].width = 96
for r, (a, b) in enumerate([
    ("What it answers", "Which equipment can fly today, which map requests come first, which flights must be repeated and why, and when each map reaches the estate."),
    ("Dashboard", "Totals and reasons for repeat flights, all read from the other sheets."),
    ("Settings", "Aircraft data, quality limits and the report date. Change a blue number and every sheet follows."),
    ("Equipment", "Service, calibration and days available for 14 items."),
    ("Requests", "16 map requests with flying height, permit need and flight count worked out from the settings."),
    ("Flight log", "One row per flight. Six gates decide accept or repeat, and the first failed gate is named."),
    ("Delivery", "Dates from last flight to delivered map, counted in working days."),
    ("SOP checklist", "Steps before, during and after a flight, with who signs and what proof is kept."),
    ("Checks", "Totals counted in two ways. Every line should read OK."),
    ("Cells to edit", "Blue numbers are typed in. Black cells are formulas."),
    ("Rules used", "Height limit 120 m above ground for small unmanned aircraft: Minister of Transportation Regulation PM 63 of 2021 (PKPS Part 107). Flying higher needs approval first."),
    ("Limits", "Quality limits on the Settings sheet are working values for this example, not a company standard."),
], 4):
    ws.cell(r, 1, a).font = F(bold=True)
    c = ws.cell(r, 2, b)
    c.font = F()
    c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.cell(r, 1).alignment = Alignment(vertical="top")

# ---------------------------------------------------------------- Settings
st = sheet("Settings", "Blue numbers can be changed.", ["Setting", "Fixed-wing", "Multirotor", "Unit", "Note"], [40, 14, 14, 14, 64])
S = [("Sensor width", 35.9, 17.3, "mm", "Full-frame 42 MP mapper and 4/3-inch 20 MP camera"), ("Sensor height", 24.0, 13.0, "mm", ""),
     ("Focal length", 35, 12.29, "mm", ""), ("Image width", 7952, 5280, "pixels", ""), ("Image height", 5304, 3956, "pixels", ""),
     ("Cruise speed", 17, 12, "m/s", ""), ("Endurance", 75, 38, "minutes", "20% of the battery is kept in reserve"),
     ("Turn length", 260, 25, "m", "Extra distance to line up with the next flight line"), ("Climb, transit and landing", 6, 3, "minutes", "")]
for r, s in enumerate(S, 5):
    put(st, r, s)
G = [("Report date", date(2026, 11, 27), "", "End of the reporting period"), ("Period start", date(2026, 11, 2), "", ""),
     ("Ground resolution limit", 1.1, "x target", "Flown resolution may be at most 10% coarser"),
     ("Minimum front overlap on highest ground", 0.68, "", "Below this the surface model gets holes under palm crowns"),
     ("Minimum side overlap on highest ground", 0.58, "", ""), ("Motion blur limit", 0.5, "pixels", ""),
     ("Horizontal check-point limit", 1.5, "x pixel size", ""), ("Vertical check-point limit", 3, "x pixel size", ""),
     ("Height limit without extra approval", 120, "m", "PM 63 of 2021"), ("Working days from last flight to delivery", 5, "days", "")]
for r, (a, b, u, n) in enumerate(G, 16):
    put(st, r, [a, b, None, u, n])
REP, START, RGSD, RF, RS, RB, RXY, RZ, RH, RT = [f"Settings!$B${r}" for r in range(16, 26)]

# ---------------------------------------------------------------- Equipment
eq = sheet("Equipment", "An item is ready when service and calibration are in date and nobody has grounded it.",
           ["ID", "Item", "Type", "Hours since service", "Service interval (h)", "Last calibration", "Calibration interval (days)", "Next calibration",
            "Grounded (Y/N)", "Days out of use this period", "Working days this period", "Availability", "Status", "Action"],
           [14, 34, 16, 12, 12, 14, 13, 14, 11, 12, 12, 12, 20, 40])
D = date
E = [("WING-1", "Fixed-wing mapper", "Fixed-wing", 41, 50, D(2026, 9, 14), 180, "N", 1), ("WING-2", "Fixed-wing mapper", "Fixed-wing", 53, 50, D(2026, 8, 3), 180, "N", 4),
     ("MULTI-1", "Mapping multirotor", "Multirotor", 22, 60, D(2026, 10, 5), 180, "N", 0), ("MULTI-2", "Mapping multirotor", "Multirotor", 57, 60, D(2026, 6, 8), 180, "N", 2),
     ("MULTI-3", "Multispectral multirotor", "Multirotor", 18, 60, D(2026, 10, 12), 180, "Y", 9), ("CAM-RGB-1", "42 MP camera", "Sensor", 64, 200, D(2026, 5, 18), 180, "N", 0),
     ("CAM-RGB-2", "42 MP camera", "Sensor", 40, 200, D(2026, 9, 21), 180, "N", 0), ("CAM-MS-1", "5-band camera and grey panel", "Sensor", 18, 200, D(2026, 10, 12), 90, "N", 0),
     ("GNSS-BASE", "RTK base station", "Survey", 120, 500, D(2026, 2, 9), 365, "N", 0), ("GNSS-ROVER", "RTK rover and pole", "Survey", 131, 500, D(2025, 11, 10), 365, "N", 3),
     ("BATT-W", "Fixed-wing battery set, 6 packs", "Battery", 88, 150, D(2026, 10, 19), 60, "N", 0), ("BATT-M", "Multirotor battery set, 12 packs", "Battery", 139, 150, D(2026, 10, 19), 60, "N", 0),
     ("PC-1", "Processing workstation", "Computer", 210, 1000, D(2026, 11, 2), 365, "N", 1), ("RADIO", "Air-band and handheld radios", "Safety", 30, 500, D(2026, 7, 6), 365, "N", 0)]
for r, e in enumerate(E, 5):
    i, n, t, h, si, lc, ci, g, out = e
    put(eq, r, [i, n, t, h, si, lc, ci, f"=F{r}+G{r}", g, out, f"=NETWORKDAYS({START},{REP})", f"=1-J{r}/K{r}",
                f'=IF(I{r}="Y","Grounded",IF(D{r}>E{r},"Service overdue",IF(H{r}<{REP},"Calibration overdue","Ready")))',
                f'=IF(M{r}="Grounded","Repair, then test flight before release",IF(M{r}="Service overdue","Stop flying, book service",IF(M{r}="Calibration overdue","Calibrate before next flight",IF(H{r}-{REP}<=30,"Book calibration by "&TEXT(H{r},"dd/mm/yyyy"),IF(E{r}-D{r}<=5,"Book service, "&(E{r}-D{r})&" h left","None")))))'],
        {8: "dd mmm yyyy", 12: "0%"})
eN = 4 + len(E)
eq.add_data_validation(dv := DataValidation(type="list", formula1='"Y,N"'))
dv.add(f"I5:I{eN}")
colour(eq, f"M5:M{eN}", "$M5", ["Ready"], ["Grounded", "Service overdue", "Calibration overdue"])

# ---------------------------------------------------------------- Requests
rq = sheet("Requests", "Flying height, permit need and flight count come from the aircraft data on the Settings sheet.",
           ["Request", "Block", "Purpose", "Area (ha)", "Pixel size (cm)", "Relief above take-off (m)", "Front overlap", "Side overlap", "Due date", "Priority (1 high)",
            "Aircraft", "Flying height (m)", "Permit", "Flight lines", "Flights planned", "Side overlap on highest ground", "Overlap warning"],
           [10, 13, 40, 10, 10, 12, 10, 10, 13, 10, 13, 11, 22, 10, 10, 14, 34])
R = [("R-01", "North 1-4", "Palm count before manuring", 1400, 5, 18), ("R-02", "North 5-8", "Palm count before manuring", 1250, 5, 22), ("R-03", "River strip A", "River buffer check, 100 m strip", 110, 3, 9),
     ("R-04", "River strip B", "River buffer check, 100 m strip", 135, 3, 31), ("R-05", "Replant 2024", "Gap count, new planting", 260, 3, 12), ("R-06", "Replant 2025", "Gap count, new planting", 310, 3, 34),
     ("R-07", "East 1-6", "Terrain model for drains", 1700, 6, 26), ("R-08", "HCV hill", "Forest edge and access tracks", 640, 5, 95), ("R-09", "South 1-3", "Palm count before manuring", 980, 5, 15),
     ("R-10", "Peat east", "Water level and canal blocks", 900, 5, 4), ("R-11", "Fire plot 7", "Burnt area outline", 60, 5, 6), ("R-12", "West 2-5", "Palm count before manuring", 1150, 5, 48),
     ("R-13", "Mill yard", "Stockpile volume", 30, 2, 8), ("R-14", "River strip C", "River buffer check, 100 m strip", 160, 3, 38), ("R-15", "Nursery", "Multispectral crop health", 55, 5, 5),
     ("R-16", "South 4-7", "Terrain model for drains", 1500, 6, 20)]
prio = {"River": 1, "HCV h": 1, "Fire ": 1, "Repla": 2, "North": 2, "South": 2, "Peat ": 2}
MU = {"R-03", "R-04", "R-05", "R-06", "R-11", "R-13", "R-14", "R-15"}
req = {}
for r, (i, b, p, a, g, rel) in enumerate(R, 5):
    multi = i in MU
    due = START_D = D(2026, 11, 2) + timedelta(days=[11, 14, 8, 11, 11, 14, 23, 9, 16, 18, 4, 25, 16, 10, 18, 22][r - 5])
    col = "C" if multi else "B"
    s = {k: f"Settings!${col}${n}" for k, n in zip(["sw", "sh", "f", "px", "py", "v", "end", "turn", "tr"], range(5, 14))}
    fw, fh = f"(E{r}/100*{s['px']})", f"({s['sh']}*L{r}/{s['f']})"
    sp, tg = f"({fw}*(1-H{r}))", f"({fh}*(1-G{r}))"
    width, length = f"SQRT(D{r}*10000/1.6)", f"(SQRT(D{r}*10000/1.6)*1.6)"
    put(rq, r, [i, b, p, a, g, rel, 0.75, 0.65, due, prio.get(b[:5], 3), "Multirotor" if multi else "Fixed-wing",
                f"=E{r}/100*{s['f']}*{s['px']}/{s['sw']}", f'=IF(L{r}>{RH},"Approval needed","Within 120 m")',
                f"=ROUNDUP({width}/{sp},0)+1",
                f"=MAX(1,ROUNDUP((N{r}*({length}+2*{tg})+(N{r}-1)*{s['turn']})/{s['v']}/60/({s['end']}*0.8-{s['tr']}),0))",
                f"=MAX(0,1-(1-H{r})*L{r}/(L{r}-F{r}))",
                f'=IF(P{r}>={RS},"OK","Raise side overlap to "&TEXT(ROUNDUP(1-(1-{RS})*(L{r}-F{r})/L{r},2),"0%"))'],
        {7: "0%", 8: "0%", 12: "0", 16: "0%"})
    cam = dict(sw=17.3, sh=13.0, f=12.29, px=5280, py=3956, v=12, end=38, turn=25, tr=3) if multi else dict(sw=35.9, sh=24.0, f=35, px=7952, py=5304, v=17, end=75, turn=260, tr=6)
    H_ = g / 100 * cam["f"] * cam["px"] / cam["sw"]
    fw_, fh_ = g / 100 * cam["px"], cam["sh"] * H_ / cam["f"]
    w_ = math.sqrt(a * 1e4 / 1.6)
    ln = math.ceil(w_ / (fw_ * 0.35)) + 1
    fl = max(1, math.ceil((ln * (w_ * 1.6 + 2 * fh_ * 0.25) + (ln - 1) * cam["turn"]) / cam["v"] / 60 / (cam["end"] * 0.8 - cam["tr"])))
    req[i] = dict(row=r, a=a, g=g, rel=rel, H=H_, flights=fl, multi=multi, due=due, prio=prio.get(b[:5], 3))
rN = 4 + len(R)
colour(rq, f"M5:M{rN}", "$M5", ["Within 120 m"], ["Approval needed"])
rq.conditional_formatting.add(f"Q5:Q{rN}", FormulaRule(formula=['$Q5<>"OK"'], fill=PatternFill("solid", bgColor="F6C9CF")))

# ---------------------------------------------------------------- Flight log (simulated)
log = []
day = {("wing", 0): D(2026, 11, 2), ("multi", 0): D(2026, 11, 2)}
slots = {"wing": [D(2026, 11, 2), 0], "multi": [D(2026, 11, 2), 0]}
CAP = {"wing": 2, "multi": 4}


def next_slot(k):
    d, n = slots[k]
    if n >= CAP[k] or d.weekday() > 4 or random.random() < 0.05:
        d += timedelta(days=1)
        while d.weekday() > 4 or random.random() < 0.14:  # rain and wind days
            d += timedelta(days=1)
        n = 0
    slots[k] = [d, n + 1]
    return d


order = sorted(req.items(), key=lambda kv: (kv[1]["prio"], kv[1]["due"]))
last = {}
for i, q in order:
    k = "multi" if q["multi"] else "wing"
    share = q["a"] / q["flights"]
    for n in range(q["flights"]):
        side, front, tries, blow = 0.65, 0.75, 0, False
        while True:
            tries += 1
            wind = round(random.triangular(1.5, 9.5, 4), 1)
            relief = q["rel"] * (1 if n == 0 else random.uniform(0.35, 1))  # each flight covers part of the slope
            gsd = round(q["g"] * random.uniform(0.97, 1.05), 2)
            speed = 12 if k == "multi" else 17
            shutter = 1600 if random.random() > 0.06 or tries > 1 else 640
            sxy = random.uniform(0.45, 1.05) * q["g"]
            sz = random.uniform(0.9, 2.2) * q["g"]
            if random.random() < 0.05 and tries == 1:
                sz *= 2.4  # base station height typed wrong
            H_ = q["H"] * gsd / q["g"]
            sh_, fr_ = 1 - (1 - side) * H_ / (H_ - relief), 1 - (1 - front) * H_ / (H_ - relief)
            blur = speed / shutter / (gsd / 100)
            ok = gsd <= 1.1 * q["g"] and fr_ >= 0.68 and sh_ >= 0.58 and blur <= 0.5 and sxy <= 1.5 * q["g"] and sz <= 3 * q["g"]
            d = next_slot(k)
            craft = random.choice(["MULTI-1", "MULTI-2"] if k == "multi" else ["WING-1", "WING-2"])
            log.append([d, i, craft, round(share, 1), wind, q["g"], gsd, front, side, round(relief, 0), shutter, round(sxy, 1), round(sz, 1), tries])
            last[i] = max(last.get(i, d), d)
            if ok or tries == 3:
                break
            if sh_ < 0.58 or fr_ < 0.68:
                side = min(0.85, math.ceil((1 - 0.42 * (H_ - relief) / H_) * 100 + 1.5) / 100)
                front = max(front, min(0.88, math.ceil((1 - 0.32 * (H_ - relief) / H_) * 100 + 1) / 100))
log.sort(key=lambda x: x[0])
fl = sheet("Flight log", "Overlap is checked on the highest ground of the flight, where the photo footprint is smallest.",
           ["Flight", "Date", "Request", "Aircraft", "Area (ha)", "Wind (m/s)", "Target pixel (cm)", "Flown pixel (cm)", "Front overlap set", "Side overlap set", "Relief in this flight (m)",
            "Shutter (1/s)", "Check points, horizontal error (cm)", "Check points, vertical error (cm)", "Attempt", "Height (m)", "Front overlap, highest ground", "Side overlap, highest ground",
            "Motion blur (pixels)", "Result", "First failed gate"],
           [9, 13, 9, 11, 9, 9, 9, 9, 9, 9, 11, 9, 13, 13, 9, 9, 12, 12, 10, 10, 26])
for r, x in enumerate(log, 5):
    d, i, c, a, wnd, tg, gs, fr, sd, rel, shu, xy, zz, tr = x
    w = f'LEFT(D{r},4)="WING"'
    put(fl, r, [f"F-{r-4:03d}", d, i, c, a, wnd, tg, gs, fr, sd, rel, shu, xy, zz, tr,
                f"=H{r}/100*IF({w},Settings!$B$7*Settings!$B$8/Settings!$B$5,Settings!$C$7*Settings!$C$8/Settings!$C$5)",
                f"=1-(1-I{r})*P{r}/(P{r}-K{r})", f"=1-(1-J{r})*P{r}/(P{r}-K{r})", f"=IF({w},Settings!$B$10,Settings!$C$10)/L{r}/(H{r}/100)",
                f'=IF(U{r}="None","Accept","Repeat")',
                f'=IF(H{r}>{RGSD}*G{r},"Ground resolution",IF(R{r}<{RS},"Side overlap",IF(Q{r}<{RF},"Front overlap",IF(S{r}>{RB},"Motion blur",IF(M{r}>{RXY}*G{r},"Horizontal error",IF(N{r}>{RZ}*G{r},"Vertical error","None"))))))'],
        {9: "0%", 10: "0%", 16: "0", 17: "0%", 18: "0%", 19: "0.00", 5: "0.0"})
lN = 4 + len(log)
colour(fl, f"T5:T{lN}", "$T5", ["Accept"], ["Repeat"])
fl.auto_filter.ref = f"A4:U{lN}"

# ---------------------------------------------------------------- Delivery
de = sheet("Delivery", "Working days from the last accepted flight to the delivered map.",
           ["Request", "Purpose", "Due date", "Last flight", "Photos copied and backed up", "Orthophoto and surface model", "Quality check", "Delivered", "Working days", "On time", "Repeat flights", "Status"],
           [10, 40, 13, 13, 14, 14, 13, 13, 10, 10, 10, 16])


def wd(d, n):
    while n:
        d += timedelta(days=1)
        n -= d.weekday() < 5
    return d


FL = "'Flight log'!"
for r, (i, b, p, *_) in enumerate(R, 5):
    d0 = last[i]
    a_ = wd(d0, random.choice([0, 1, 1]))
    b_ = wd(a_, random.choice([1, 2, 2, 3]))
    c_ = wd(b_, 1)
    d_ = wd(c_, random.choice([0, 1, 1, 2]))
    ds = [x if x <= D(2026, 11, 27) else None for x in (a_, b_, c_, d_)]
    put(de, r, [i, p, f"=INDEX(Requests!$I$5:$I${rN},MATCH(A{r},Requests!$A$5:$A${rN},0))", f"=SUMPRODUCT(MAX(({FL}$C$5:$C${lN}=A{r})*{FL}$B$5:$B${lN}))", *ds,
                f'=IF(H{r}="","",NETWORKDAYS(D{r},H{r})-1)', f'=IF(H{r}="",IF({REP}>C{r},"Late","Open"),IF(H{r}<=C{r},"Yes","Late"))',
                f'=COUNTIFS({FL}$C$5:$C${lN},A{r},{FL}$T$5:$T${lN},"Repeat")', f'=IF(H{r}<>"","Delivered",IF(G{r}<>"","Ready to send",IF(F{r}<>"","Quality check",IF(E{r}<>"","Processing","Copy photos"))))'],
        {3: "dd mmm yyyy", 4: "dd mmm yyyy", 9: "0"})
colour(de, f"J5:J{rN}", "$J5", ["Yes"], ["Late"])

# ---------------------------------------------------------------- SOP
so = sheet("SOP checklist", "Print one copy per flight day. A step without its proof is not done.", ["Step", "Stage", "What to do", "Pass when", "Signed by", "Proof kept", "Done (Y/N)"], [7, 18, 58, 52, 18, 34, 10])
SOP = [("Plan", "Read the request and agree on the product, pixel size and due date", "Requester confirms in writing", "Coordinator", "Signed request"),
       ("Plan", "Check height, airspace and landowner access", "Height within 120 m, or approval in hand", "Coordinator", "Approval letter or map print"),
       ("Plan", "Set overlap from the highest ground, not from the take-off point", "Side overlap on highest ground at least 58%", "Pilot", "Mission file"),
       ("Plan", "Mark river buffers, conservation areas, homes and power lines on the mission map", "No line passes over people or homes", "Coordinator", "Mission map"),
       ("Before take-off", "Check equipment status on the Equipment sheet", "Status reads Ready for every item", "Pilot", "Equipment sheet"),
       ("Before take-off", "Measure wind and look at cloud and smoke", "Wind under 10 m/s, no rain within 5 km", "Pilot", "Photo of wind meter"),
       ("Before take-off", "Place and measure control and check points", "Fixed RTK solution, two readings within 2 cm", "Surveyor", "Point file and point photos"),
       ("Before take-off", "Photograph the grey panel for multispectral flights", "Panel fills a third of the frame, no shadow", "Pilot", "Panel photos"),
       ("In flight", "Keep the aircraft in sight and the radio on", "Observer in place for the whole flight", "Observer", "Flight log"),
       ("In flight", "Land at 20% battery", "Battery at landing written down", "Pilot", "Flight log"),
       ("After landing", "Count photos and open ten of them at full size", "Count matches the plan, no blur", "Pilot", "Photo count"),
       ("After landing", "Copy photos to two drives before clearing the card", "File counts match on both drives", "Pilot", "Copy report"),
       ("Processing", "Align photos, then add control points", "At least 95% of photos aligned", "Image officer", "Processing report"),
       ("Processing", "Measure error on check points that were not used in the solution", "Horizontal within 1.5 pixels, vertical within 3 pixels", "Image officer", "Check-point table"),
       ("Processing", "Make orthophoto, surface model and terrain model", "No holes inside the block", "Image officer", "Map files"),
       ("Quality check", "Have a second person count palms in 3 sample plots", "Count within 2% of the map", "Second officer", "Plot sheet"),
       ("Delivery", "Send map with date, pixel size, error and known limits", "Requester confirms the file opens", "Coordinator", "Delivery note"),
       ("Delivery", "Archive raw photos, mission file and log under the request number", "Folder complete", "Image officer", "Archive index")]
for r, s in enumerate(SOP, 5):
    put(so, r, [r - 4, *s, None])
    for c in so[r]:
        c.alignment = Alignment(wrap_text=True, vertical="top")
        c.font = F()
so.add_data_validation(dv2 := DataValidation(type="list", formula1='"Y,N"'))
dv2.add(f"G5:G{4+len(SOP)}")

# ---------------------------------------------------------------- Dashboard
da = wb.create_sheet("Dashboard", 1)
da.sheet_view.showGridLines = False
da["A1"], da["A2"] = "Dashboard", '="Fictional estate, simulated flights. Period "&TEXT(Settings!B17,"dd/mm/yyyy")&" to "&TEXT(Settings!B16,"dd/mm/yyyy")'
da["A1"].font, da["A2"].font = F(size=15, bold=True, color=NAVY), F(color="4A5A68")
for c, w in zip("ABCDEFG", (46, 14, 4, 30, 12, 14, 14)):
    da.column_dimensions[c].width = w
T, U = f"{FL}$T$5:$T${lN}", f"{FL}$U$5:$U${lN}"
K = [("Flights flown", f"=COUNTA({FL}$A$5:$A${lN})", "0"), ("Accepted flights", f'=COUNTIF({T},"Accept")', "0"), ("Flights to repeat", f'=COUNTIF({T},"Repeat")', "0"),
     ("First-time pass rate", f'=COUNTIFS({T},"Accept",{FL}$O$5:$O${lN},1)/COUNTIF({FL}$O$5:$O${lN},1)', "0.0%"),
     ("Area accepted (ha)", f'=SUMIFS({FL}$E$5:$E${lN},{T},"Accept")', "#,##0"), ("Area flown twice or more (ha)", f'=SUMIFS({FL}$E$5:$E${lN},{T},"Repeat")', "#,##0"),
     ("Equipment ready today", f'=COUNTIF(Equipment!$M$5:$M${eN},"Ready")&" of "&COUNTA(Equipment!$A$5:$A${eN})', "@"), ("Average equipment availability", f"=AVERAGE(Equipment!$L$5:$L${eN})", "0.0%"),
     ("Requests delivered", f'=COUNTIF(Delivery!$L$5:$L${rN},"Delivered")&" of "&COUNTA(Requests!$A$5:$A${rN})', "@"),
     ("Delivered on time", f'=COUNTIF(Delivery!$J$5:$J${rN},"Yes")', "0"), ("Late or past due", f'=COUNTIF(Delivery!$J$5:$J${rN},"Late")', "0"),
     ("Average working days, last flight to delivery", f"=AVERAGE(Delivery!$I$5:$I${rN})", "0.0"), ("Requests that need height approval", f'=COUNTIF(Requests!$M$5:$M${rN},"Approval needed")', "0"),
     ("Requests planned with too little side overlap", f'=COUNTIF(Requests!$Q$5:$Q${rN},"<>OK")', "0"),
     ("Repeat flights that fell in those requests", f'=SUMPRODUCT((Requests!$Q$5:$Q${rN}<>"OK")*COUNTIFS({FL}$C$5:$C${lN},Requests!$A$5:$A${rN},{T},"Repeat"))', "0"),
     ("Flights after the survey rover passed its calibration date", f'=COUNTIF({FL}$B$5:$B${lN},">"&INDEX(Equipment!$H$5:$H${eN},MATCH("GNSS-ROVER",Equipment!$A$5:$A${eN},0)))', "0")]
for r, (a, f, n) in enumerate(K, 4):
    da.cell(r, 1, a).font = F()
    c = da.cell(r, 2, f)
    c.font, c.number_format, c.alignment = F(bold=True, size=11), n, Alignment(horizontal="right")
    da.cell(r, 1).border = c.border = thin
for i, h in enumerate(["Reason for repeating", "Flights", "Area (ha)", "Share"], 4):
    c = da.cell(4, i, h)
    c.font, c.fill = F(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=NAVY)
for r, g in enumerate(["Side overlap", "Front overlap", "Motion blur", "Vertical error", "Horizontal error", "Ground resolution"], 5):
    for c, (v, n) in enumerate([(g, "@"), (f"=COUNTIF({U},D{r})", "0"), (f"=SUMIFS({FL}$E$5:$E${lN},{U},D{r})", "#,##0"), (f"=IF(SUM($E$5:$E$10)=0,0,E{r}/SUM($E$5:$E$10))", "0%")], 4):
        x = da.cell(r, c, v)
        x.font, x.number_format, x.border = F(), n, thin
da["A21"] = "Reading"
da["A21"].font = F(bold=True, size=11, color=NAVY)
da["A22"] = '="Side overlap caused "&E5&" of "&B6&" repeat flights. "&B18&" of "&B6&" repeats fell in "&"the "&B17&" requests whose plan already showed too little overlap on high ground. Check that column before take-off."'
da.merge_cells("A22:B26")
da["A22"].font, da["A22"].alignment = F(), Alignment(wrap_text=True, vertical="top")
ch = BarChart()
ch.type, ch.style, ch.height, ch.width = "bar", 10, 7.6, 15.5
ch.title = "Flights to repeat, by first failed gate"
ch.add_data(Reference(da, min_col=5, min_row=5, max_row=10))
ch.set_categories(Reference(da, min_col=4, min_row=5, max_row=10))
ch.legend, ch.roundedCorners, ch.gapWidth = None, False, 45
ch.title.overlay = False
ch.x_axis.scaling.orientation = "maxMin"
ch.x_axis.delete = ch.y_axis.delete = False
ch.y_axis.majorGridlines = None
ch.y_axis.numFmt = "0"
ch.series[0].graphicalProperties.solidFill = "B0115F"
da.add_chart(ch, "D12")
da.page_setup.orientation = "landscape"
da.page_setup.fitToWidth, da.page_setup.fitToHeight = 1, 1
da.sheet_properties.pageSetUpPr.fitToPage = True

# ---------------------------------------------------------------- Checks
ck = sheet("Checks", "The same number counted in two ways.", ["Check", "First count", "Second count", "Result"], [66, 16, 16, 10])
C = [("Accepted plus repeat flights equals flights flown", "=Dashboard!B5+Dashboard!B6", f"=ROWS({FL}$A$5:$A${lN})"),
     ("Reasons for repeating add up to repeat flights", "=SUM(Dashboard!E5:E10)", "=Dashboard!B6"),
     ("Repeat flights per request add up to the total", f"=SUM(Delivery!$K$5:$K${rN})", "=Dashboard!B6"),
     ("Every flight belongs to a request", f"=SUMPRODUCT(COUNTIF(Requests!$A$5:$A${rN},{FL}$C$5:$C${lN}))", "=Dashboard!B4"),
     ("Accepted area equals requested area", "=ROUND(Dashboard!B8,0)", f"=SUM(Requests!$D$5:$D${rN})"),
     ("No flight outside the period", f'=COUNTIFS({FL}$B$5:$B${lN},">="&{START},{FL}$B$5:$B${lN},"<="&{REP})', "=Dashboard!B4"),
     ("No map delivered before its last flight", f'=SUMPRODUCT((Delivery!$H$5:$H${rN}<>"")*(Delivery!$H$5:$H${rN}<Delivery!$D$5:$D${rN}))', 0),
     ("No flight with an aircraft that is not on the equipment list", f"=SUMPRODUCT(COUNTIF(Equipment!$A$5:$A${eN},{FL}$D$5:$D${lN}))", "=Dashboard!B4")]
for r, (a, b, c) in enumerate(C, 5):
    put(ck, r, [a, b, c, f'=IF(ABS(B{r}-C{r})<=IF(LEFT(A{r},13)="Accepted area",1,0),"OK","CHECK")'], {2: "#,##0", 3: "#,##0"})
colour(ck, f"D5:D{4+len(C)}", "$D5", ["OK"], ["CHECK"])

wb.properties.creator = "Les' Aullian Achmad Argito"
wb.properties.title = "Aerial survey operations workbook"
out = HERE / "files" / "aerial-operations.xlsx"
wb.save(out)
n = sum(1 for s in wb for row in s.iter_rows() for c in row if isinstance(c.value, str) and c.value.startswith("="))
print(len(wb.sheetnames), "sheets", n, "formulas", len(log), "flights", max(x[0] for x in log))
