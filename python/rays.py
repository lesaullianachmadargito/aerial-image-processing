"""Camera rays and surveyed points, shared by scripts 3_1 and 3_2."""
import json
import math
from pathlib import Path

import numpy as np


def solution(project):
    """Largest solved block of an OpenDroneMap or OpenSfM project, in local metres, and its origin."""
    base = Path(project)
    base = base / "opensfm" if (base / "opensfm").exists() else base
    # OpenDroneMap later rewrites reconstruction.json in map coordinates and keeps the local solution beside it
    local = base / "reconstruction.topocentric.json"
    rec = max(json.loads((local if local.exists() else base / "reconstruction.json").read_text()), key=lambda r: len(r["shots"]))
    return rec, rec.get("reference_lla") or json.loads((base / "reference_lla.json").read_text())


def surveyed(gcp_file):
    """Points from a GCP list: lon, lat, height, pixel x, pixel y, photo, point number."""
    points = {}
    for line in Path(gcp_file).read_text().splitlines()[1:]:
        p = line.split()
        if len(p) >= 7:
            points.setdefault(int(p[6]), dict(lla=(float(p[1]), float(p[0]), float(p[2])), obs=[]))["obs"].append((p[5], float(p[3]), float(p[4])))
    return points


def ecef(lat, lon, h):
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    la, lo = math.radians(lat), math.radians(lon)
    n = a / math.sqrt(1 - e2 * math.sin(la) ** 2)
    return np.array([(n + h) * math.cos(la) * math.cos(lo), (n + h) * math.cos(la) * math.sin(lo),
                     (n * (1 - e2) + h) * math.sin(la)])


def enu(ref, lat, lon, h):
    la, lo = math.radians(ref["latitude"]), math.radians(ref["longitude"])
    r = np.array([[-math.sin(lo), math.cos(lo), 0],
                  [-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)],
                  [math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)]])
    return r @ (ecef(lat, lon, h) - ecef(ref["latitude"], ref["longitude"], ref["altitude"]))


def rodrigues(v):
    t = np.linalg.norm(v)
    if t < 1e-12:
        return np.eye(3)
    k = np.array(v) / t
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K


def bearing(cam, px, py):
    w, h = cam["width"], cam["height"]
    s = max(w, h)
    x = (px + 0.5 - w / 2) / s
    y = (py + 0.5 - h / 2) / s
    fx = cam.get("focal_x", cam.get("focal"))
    fy = cam.get("focal_y", fx)
    x = (x - cam.get("c_x", 0)) / fx
    y = (y - cam.get("c_y", 0)) / fy
    k1, k2, k3, p1, p2 = (cam.get(k, 0) for k in ("k1", "k2", "k3", "p1", "p2"))
    u, v = x, y
    for _ in range(30):  # invert the Brown lens model
        r2 = u * u + v * v
        d = 1 + r2 * (k1 + r2 * (k2 + r2 * k3))
        u, v = (x - (2 * p1 * u * v + p2 * (r2 + 2 * u * u))) / d, (y - (2 * p2 * u * v + p1 * (r2 + 2 * v * v))) / d
    b = np.array([u, v, 1.0])
    return b / np.linalg.norm(b)
