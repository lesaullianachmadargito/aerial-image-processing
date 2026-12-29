"""Compare the settings on the same two check points, and leave each point out once for the final setting.

python 3_3_compare_settings.py <default> <rtk> <rtk_gcp> <final> <leave_one_out_dir>
Each argument is a project folder that 3_2_checkpoints.py has already measured.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
NAMES = ["Software default, no control points", "True RTK accuracy entered", "RTK accuracy and 3 control points", "Same, with shutter correction"]


def rmse(pts):
    e = np.array([[p["dx_cm"], p["dy_cm"], p["dz_cm"]] for p in pts])
    return dict(n=len(e), xy=round(float(np.sqrt((e[:, :2] ** 2).sum(1).mean())), 1), z=round(float(np.sqrt((e[:, 2] ** 2).mean())), 1))


R = lambda d: json.loads((Path(d) / "check_points.json").read_text())["points"]
table = [dict(name=n, **rmse([p for p in R(d) if p["point"] in (3, 4)])) for n, d in zip(NAMES, sys.argv[1:5])]
out = dict(photos=103, table=table, default_all_five=rmse(R(sys.argv[1])), rtk_all_five=rmse(R(sys.argv[2])))
loo = Path(sys.argv[5])
if (loo / "5" / "check_points.json").exists():
    held = [p for k in "12345" for p in R(loo / k) if p["point"] == int(k)]
    out["leave_one_out"] = rmse(held) | dict(points=held)
json.dump(out, open(HERE / "data/photogrammetry.json", "w"), indent=1)
print(json.dumps(out, indent=1))
