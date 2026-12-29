"""Look at every disagreement on the test blocks instead of tuning the model to them.

python 5_3_error_review.py <work_dir>            writes review sheets to look at
python 5_3_error_review.py <work_dir> <notes>    adds the reviewed classes to data/palm_error_review.json
notes: json {"extra_shadow": [ids on the sheet], "extra_debris": [ids]}; every other extra mark is a palm without a label
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment

from crowns import GSD, match, peaks

HERE = Path(__file__).resolve().parents[1]
work = Path(sys.argv[1])
thr = json.loads((HERE / "data/palm_count_test.json").read_text())["threshold"]
z, d = [{k: f[k] for k in f.files} for f in (np.load(work / "test_out.npz"), np.load(work / "test.npz", allow_pickle=True))]
M = 1 / GSD
near, extra, missed, tol = 0, [], [], {}
found = dict(healthy=[0, 0], sick=[0, 0])  # found, labelled; label centre at least 2.5 m inside the tile, match within 3 m
Q = [peaks(h.astype("float32"), thr) for h in z["H"]]
T = [np.array(p, float).reshape(-1, 5) for p in d["P"]]
for lim in (1.5, 2.0, 2.5, 3.0):
    s = np.sum([match(q, t, lim * M) for q, t in zip(Q, T)], 0)
    tol[str(lim)] = dict(tp=int(s[0]), fp=int(s[1]), fn=int(s[2]), f1=round(float(2 * s[0] / (2 * s[0] + s[1] + s[2])), 3))
for i, (q, t) in enumerate(zip(Q, T)):
    a, b = [], []
    if len(q) and len(t):
        dd = np.hypot(q[:, None, 0] - t[None, :, 0], q[:, None, 1] - t[None, :, 1])
        a, b = linear_sum_assignment(np.where(dd < 3 * M, dd, 1e4))
        ok = dd[a, b] < 3 * M
        a, b = a[ok], b[ok]
        near += int((dd[a, b] >= 1.5 * M).sum())
    for k in range(len(t)):
        if min(*t[k, :2], *(256 - t[k, :2])) >= 2.5 * M:
            g = found["sick" if t[k, 4] else "healthy"]
            g[0] += int(k in set(b))
            g[1] += 1
    extra += [(i, *q[k, :2]) for k in range(len(q)) if k not in set(a)]
    missed += [(i, *t[k, :4]) for k in range(len(t)) if k not in set(b)]


def sheet(items, name, cols=12, half=40, px=150):
    cells = []
    for n, it in enumerate(items):
        im = cv2.copyMakeBorder(d["X"][it[0]], half, half, half, half, cv2.BORDER_CONSTANT, value=(60, 60, 60))
        x, y = int(it[1]) + half, int(it[2]) + half
        c = cv2.resize(im[y - half:y + half, x - half:x + half], (px, px), interpolation=cv2.INTER_CUBIC)
        cv2.circle(c, (px // 2, px // 2), 5, (255, 255, 255) if len(it) == 3 else (255, 0, 255), 2)
        cv2.putText(c, str(n), (4, 18), 0, .6, (0, 0, 0), 4)
        cv2.putText(c, str(n), (4, 18), 0, .6, (255, 255, 255), 1)
        cells.append(c)
    cells += [np.zeros_like(cells[0])] * (-len(cells) % cols)
    cv2.imwrite(str(work / name), np.vstack([np.hstack(cells[k:k + cols]) for k in range(0, len(cells), cols)]))


sheet(extra, "review_extra.jpg")
sheet(missed, "review_missed.jpg")
edge = lambda it: min(it[1], it[2], 256 - it[1], 256 - it[2]) < 2.5 * M
out = dict(tolerance_m=tol, found=found, same_palm_label_off_centre=near, extra=len(extra), extra_near_edge=int(sum(map(edge, extra))), missed=len(missed), missed_near_edge=int(sum(map(edge, missed))))
if len(sys.argv) > 2:
    notes = json.loads(Path(sys.argv[2]).read_text())
    s, b = len(notes["extra_shadow"]), len(notes["extra_debris"])
    out |= dict(extra_shadow=s, extra_debris=b, extra_palm_without_label=len(extra) - s - b)
    json.dump(out, open(HERE / "data/palm_error_review.json", "w"), indent=1)
print(json.dumps(out))
