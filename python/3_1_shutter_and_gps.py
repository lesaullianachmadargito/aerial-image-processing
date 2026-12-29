"""Prepare an OpenSfM project with stated RTK accuracy and rolling shutter data.

python 3_1_shutter_and_gps.py <solved_project> <new_project> <gcp_list.txt> <mrk_file> <control ids>

- Every photo gets the accuracy its RTK log reports (3 cm) in place of the 10 m default.
- Speed comes from the RTK log, so the 30 ms sensor readout can be corrected.
- Marks on the control points get the same shutter correction as the image features.
"""
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np

from rays import enu, rodrigues, solution, surveyed

src, dst, gcp_file, mrk_file = map(Path, sys.argv[1:5])
control = {int(x) for x in sys.argv[5].split(",")}
READOUT = 0.030
rec, ref = solution(src)
points = surveyed(gcp_file)

t, pos = {}, {}
for line in open(mrk_file):
    p = line.split("\t")
    k = int(p[0])
    t[k] = float(p[1])
    pos[k] = enu(ref, float(p[6].split(",")[0]), float(p[7].split(",")[0]), float(p[8].split(",")[0]))


def speed(k):
    """Speed over the shorter neighbouring gap; a turn between two photos would spoil a longer average."""
    c = [(t[b] - t[a], (pos[b] - pos[a]) / (t[b] - t[a])) for a, b in ((k - 1, k), (k, k + 1)) if a in t and b in t and t[b] > t[a]]
    return min(c, key=lambda q: q[0])[1] if c else np.zeros(3)


dst.mkdir(parents=True, exist_ok=True)
for f in ("camera_models.json", "image_list.txt", "reference_lla.json", "tracks.csv", "reconstruction.json"):
    shutil.copy(src / f, dst / f)
(dst / "exif").mkdir(exist_ok=True)
v = {}
for name in rec["shots"]:
    k = int(re.search(r"(\d+)", name).group(1))
    v[name] = speed(k)
    d = json.loads((src / "exif" / f"{name}.exif").read_text())
    d["gps"]["dop"] = 0.03
    d["rolling_shutter"] = READOUT * 1000
    d["speed"] = v[name].tolist()
    (dst / "exif" / f"{name}.exif").write_text(json.dumps(d))
json.dump({k: s.tolist() for k, s in v.items()}, open(dst / "speed.json", "w"))
s = np.array([np.linalg.norm(x) for x in v.values()])
print("speed m/s median", round(float(np.median(s)), 2), "max", round(float(s.max()), 2))


def project(cam, shot, X, origin):
    c = rodrigues(shot["rotation"]) @ (X - origin)
    x, y = c[0] / c[2], c[1] / c[2]
    r2 = x * x + y * y
    d = 1 + r2 * (cam["k1"] + r2 * (cam["k2"] + r2 * cam["k3"]))
    xd = x * d + 2 * cam["p1"] * x * y + cam["p2"] * (r2 + 2 * x * x)
    yd = y * d + 2 * cam["p2"] * x * y + cam["p1"] * (r2 + 2 * y * y)
    s = max(cam["width"], cam["height"])
    return np.array([(cam["focal_x"] * xd + cam["c_x"]) * s, (cam["focal_y"] * yd + cam["c_y"]) * s])


out, full, shifts = ["WGS84"], ["WGS84"], []
for pid, g in sorted(points.items()):
    lat, lon, h = g["lla"]
    for img, px, py in g["obs"]:
        shot = rec["shots"][img]
        cam = rec["cameras"][shot["camera"]]
        o = -rodrigues(shot["rotation"]).T @ np.array(shot["translation"])
        moved = o + v[img] * READOUT * (py - cam["height"] / 2) / cam["height"]
        X = enu(ref, lat, lon, h)
        dp = project(cam, shot, X, moved) - project(cam, shot, X, o)
        shifts.append(np.hypot(*dp))
        row = f"{lon}\t{lat}\t{h}\t{px - dp[0]}\t{py - dp[1]}\t{img}"
        full.append(row + f"\t{pid}")
        if pid in control:
            out.append(row)
(dst / "gcp_list.txt").write_text("\n".join(out) + "\n")
(dst / "gcp_all_corrected.txt").write_text("\n".join(full) + "\n")
print("shutter shift of the marks, pixels: median", round(float(np.median(shifts)), 1), "max", round(float(max(shifts)), 1))
cfg = (src / "config.yaml").read_text()
(dst / "config.yaml").write_text(re.sub(r"bundle_use_gcp:.*\n", "", cfg).rstrip() + "\nbundle_use_gcp: yes\n")
