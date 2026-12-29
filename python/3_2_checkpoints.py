"""Measure photogrammetry error at surveyed points.

python 3_2_checkpoints.py <odm_project> <gcp_list.txt> [ids used as control, e.g. 1,3,5]

Every surveyed point was marked in several photos. Those marks are turned into rays with
the camera model solved by the run, the rays are intersected, and the result is compared
with the survey (Emlid RS2, 1-2 cm). Points not used as control are true check points.
"""
import json
import sys
from pathlib import Path

import numpy as np

from rays import bearing, enu, rodrigues, solution, surveyed

proj = Path(sys.argv[1])
control = {int(x) for x in sys.argv[3].split(",")} if len(sys.argv) > 3 and sys.argv[3] else set()
rec, ref = solution(proj)
points = surveyed(sys.argv[2])

rows = []
for pid, g in sorted(points.items()):
    A, b, n = np.zeros((3, 3)), np.zeros(3), 0
    for img, px, py in g["obs"]:
        shot = rec["shots"].get(img)
        if not shot:
            continue
        cam = rec["cameras"][shot["camera"]]
        R = rodrigues(shot["rotation"])
        d = R.T @ bearing(cam, px, py)
        o = -R.T @ np.array(shot["translation"])
        P = np.eye(3) - np.outer(d, d)
        A += P
        b += P @ o
        n += 1
    if n < 2:
        continue
    err = np.linalg.solve(A, b) - enu(ref, *g["lla"])
    rows.append(dict(point=pid, role="control" if pid in control else "check", photos=n,
                     dx_cm=round(float(err[0]) * 100, 2), dy_cm=round(float(err[1]) * 100, 2), dz_cm=round(float(err[2]) * 100, 2)))
for r in rows:
    print(r)
out = dict(photos_used=len(rec["shots"]), points=rows)
for role in ("control", "check"):
    e = np.array([[r["dx_cm"], r["dy_cm"], r["dz_cm"]] for r in rows if r["role"] == role])
    if len(e):
        out[role] = dict(n=len(e), rmse_xy_cm=round(float(np.sqrt((e[:, :2] ** 2).sum(1).mean())), 2),
                         rmse_z_cm=round(float(np.sqrt((e[:, 2] ** 2).mean())), 2))
        print(role, out[role])
json.dump(out, open(proj / "check_points.json", "w"), indent=1)
