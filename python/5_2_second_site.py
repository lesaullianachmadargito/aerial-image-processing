"""Use the trained counter on a different estate, country and drone, then compare with plots marked by eye.

python 5_2_second_site.py <work_dir_with_crowns.pt> <image.jpg> <plots.json>

The plots were drawn at random and marked before the model was run on this image.
Palms whose centre lies within 1.5 m of a plot edge are only counted when both agree.
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import torch
from scipy.optimize import linear_sum_assignment

from crowns import GSD, net, peaks, to_x

HERE = Path(__file__).resolve().parents[1]
work, image, plots = sys.argv[1:4]

c = torch.load(Path(work) / "crowns.pt", weights_only=False)
m = net()
m.load_state_dict(c["state"])
m.eval()
img = cv2.imread(image)
H, W = img.shape[:2]
ph, pw = (32 - H % 32) % 32, (32 - W % 32) % 32
x = to_x(cv2.copyMakeBorder(img, 0, ph, 0, pw, cv2.BORDER_REFLECT)[None])
with torch.no_grad():
    h = torch.sigmoid(m(x))[0].numpy()
p = peaks(h, c["thr"])
p = p[(p[:, 0] < W) & (p[:, 1] < H)]
ha = H * W * GSD ** 2 / 1e4
out = dict(points=[[round(float(a) / W, 4), round(float(b) / H, 4)] for a, b, _ in p], ha=round(ha, 2), counted=len(p), per_ha=round(len(p) / ha))
ref = json.loads(Path(plots).read_text())
rows = []
E = 1.5
for (ox, oy), pts in zip(ref["origin_px"], ref["points_m"]):
    n = ref["size_m"]
    q = np.array([[(a - ox) * GSD, (b - oy) * GSD] for a, b, _ in p])
    q = q[(q > 0).all(1) & (q < n).all(1)]
    r = np.array(pts, float)
    d = np.hypot(q[:, None, 0] - r[None, :, 0], q[:, None, 1] - r[None, :, 1])
    i, j = linear_sum_assignment(np.where(d < 2, d, 1e4))
    ok = d[i, j] < 2
    inner = lambda v: ((v > E) & (v < n - E)).all(1)
    fp = [k for k in range(len(q)) if k not in set(i[ok]) and inner(q)[k]]
    fn = [k for k in range(len(r)) if k not in set(j[ok]) and inner(r)[k]]
    rows.append(dict(both=int(ok.sum()), model_only=len(fp), eye_only=len(fn)))
    print(rows[-1], "model only", q[fp].round(1).tolist(), "eye only", r[fn].tolist())
t = {k: sum(r[k] for r in rows) for k in rows[0]}
t["precision"], t["recall"] = round(t["both"] / (t["both"] + t["model_only"]), 3), round(t["both"] / (t["both"] + t["eye_only"]), 3)
t["f1"] = round(2 * t["both"] / (2 * t["both"] + t["model_only"] + t["eye_only"]), 3)
out |= dict(plots=rows, total=t, plot_m=ref["size_m"])
json.dump(out, open(HERE / "data/second_site.json", "w"))
print({k: v for k, v in out.items() if k != "points"})
cv2.imwrite(str(HERE / "img/block.jpg"), cv2.resize(img, (1764, 985), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 80])
v = img.copy()
for a, b, _ in p:
    cv2.circle(v, (int(a), int(b)), 9, (255, 255, 255), -1)
    cv2.circle(v, (int(a), int(b)), 9, (61, 37, 20), 2)
cv2.imwrite(str(Path(image).with_name("counted.jpg")), v)
