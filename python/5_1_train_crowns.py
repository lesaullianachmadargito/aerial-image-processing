"""Count oil palms from a drone orthophoto with a small network that runs on a laptop CPU.

python 5_1_train_crowns.py prep  <dataset_dir> <work_dir>
python 5_1_train_crowns.py train <work_dir> [minutes]
python 5_1_train_crowns.py test  <work_dir>

Dataset: UAV RGB oil palm Ganoderma dataset (Bina Nusantara University, Mendeley Data,
DOI 10.17632/s23jvbpnr3.2, CC BY 4.0). Tiles are 640 px at 4.08 cm; they are reduced to
256 px (10.2 cm) and the network marks one point at the centre of each crown.
The count threshold is chosen on the validation tiles. Test tiles are used once.
"""
import json
import math
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from crowns import GSD, SIZE, STRIDE, load, net, run, score, to_x

HERE = Path(__file__).resolve().parents[1]


def prep():
    src, out = Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    for ann in sorted(src.rglob("*.json")):
        d = json.loads(ann.read_text(encoding="utf-8"))
        if "annotations" not in d or "images" not in d:
            continue
        split = next((s for s in ("train", "val", "test") if f"instances_{s}" in ann.name), None)
        files = {p.name: p for p in src.rglob("*") if p.suffix.lower() in (".jpg", ".png", ".jpeg", ".tif")}
        by = {}
        for a in d["annotations"]:
            by.setdefault(a["image_id"], []).append(a)
        names = {c["id"]: c["name"] for c in d["categories"]}
        X, P, N = [], [], []
        for im in d["images"]:
            f = files.get(Path(im["file_name"]).name)
            if f is None:
                continue
            img = cv2.imdecode(np.fromfile(f, "uint8"), cv2.IMREAD_COLOR)
            s = SIZE / img.shape[0]
            X.append(cv2.resize(img, (SIZE, SIZE), interpolation=cv2.INTER_AREA))
            P.append([[(a["bbox"][0] + a["bbox"][2] / 2) * s, (a["bbox"][1] + a["bbox"][3] / 2) * s, a["bbox"][2] * s,
                       a["bbox"][3] * s, float("ganoderma" in names[a["category_id"]].lower())] for a in by.get(im["id"], [])])
            N.append(im["file_name"])
        if X and split:
            np.savez_compressed(out / f"{split}.npz", X=np.stack(X), P=np.array(P, dtype=object), N=np.array(N), allow_pickle=True)
            print(split, ann.name, len(X), "tiles", sum(map(len, P)), "crowns", names)


def heat(pts):
    n = SIZE // STRIDE
    h = np.zeros((n, n), "float32")
    yy, xx = np.mgrid[:n, :n]
    for x, y, w, hh, *_ in pts:
        s = max(1.2, 0.09 * (w + hh) / 2 / STRIDE)
        g = np.exp(-((xx - x / STRIDE + 0.5) ** 2 + (yy - y / STRIDE + 0.5) ** 2) / (2 * s * s))
        cy, cx = min(n - 1, max(0, int(y / STRIDE))), min(n - 1, max(0, int(x / STRIDE)))
        g[cy, cx] = 1
        h = np.maximum(h, g)
    return h


def train():
    import torch
    d = Path(sys.argv[2])
    minutes = float(sys.argv[3]) if len(sys.argv) > 3 else 25
    torch.manual_seed(7)
    rng = np.random.default_rng(7)
    torch.set_num_threads(6)
    X, P = load(d, "train")
    Xv, Pv = load(d, "val")
    Y = np.stack([heat(p) for p in P])
    m = net()
    opt = torch.optim.AdamW(m.parameters(), 3e-3, weight_decay=1e-4)
    t0, bs, step, best = time.time(), 16, 0, 0
    log = []
    ep = 0
    while time.time() - t0 < minutes * 60:
        m.train()
        for idx in np.array_split(rng.permutation(len(X)), len(X) // bs):
            frac = (time.time() - t0) / (minutes * 60)
            for g in opt.param_groups:
                g["lr"] = 3e-3 * min(1, (step + 1) / 60) * max(0.02, 0.5 * (1 + math.cos(math.pi * min(frac, 1))))
            x, y = X[idx], Y[idx]
            k = rng.integers(4)
            x, y = np.rot90(x, k, (1, 2)), np.rot90(y, k, (1, 2))
            if rng.random() < 0.5:
                x, y = x[:, :, ::-1], y[:, :, ::-1]
            x = to_x(x)
            # light, haze and colour vary between flights
            x = (x * (0.75 + 0.5 * torch.rand(len(x), 1, 1, 1)) + 0.4 * (torch.rand(len(x), 3, 1, 1) - 0.5)).clamp(-1.3, 1.3)
            y = torch.from_numpy(np.ascontiguousarray(y))
            z = m(x)
            p = torch.sigmoid(z).clamp(1e-5, 1 - 1e-5)
            pos = (y == 1).float()
            loss = -(pos * (1 - p) ** 2 * p.log() + (1 - pos) * (1 - y) ** 4 * p ** 2 * (1 - p).log()).sum() / pos.sum().clamp(min=1)
            opt.zero_grad()
            loss.backward()
            opt.step()
            step += 1
        ep += 1
        H = run(m, Xv)
        r = max((dict(thr=t, **score(H, Pv, t)[0]) for t in (0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5)), key=lambda r: r["f1"])
        log.append(dict(epoch=ep, minutes=round((time.time() - t0) / 60, 1), loss=round(float(loss), 3), **r))
        print(log[-1], flush=True)
        if r["f1"] >= best:
            best = r["f1"]
            torch.save(dict(state=m.state_dict(), thr=r["thr"], val=r), d / "crowns.pt")
    json.dump(log, open(d / "log.json", "w"))


def test():
    import torch
    d = Path(sys.argv[2])
    c = torch.load(d / "crowns.pt", weights_only=False)
    m = net()
    m.load_state_dict(c["state"])
    X, P = load(d, "test")
    t0 = time.time()
    H = run(m, X)
    sec = time.time() - t0
    r, t = score(H, P, c["thr"])
    n_true, n_pred = t[:, 0] + t[:, 2], t[:, 0] + t[:, 1]
    r |= dict(tiles=len(X), threshold=c["thr"], count_error_pct=round((n_pred.sum() / n_true.sum() - 1) * 100, 2),
              mean_abs_error_per_tile=round(float(np.abs(n_pred - n_true).mean()), 2), seconds_per_ha=round(sec / (len(X) * (SIZE * GSD) ** 2 / 1e4), 2),
              parameters=sum(p.numel() for p in m.parameters()), validation=c["val"])
    json.dump(r, open(HERE / "data/palm_count_test.json", "w"), indent=1)
    np.savez_compressed(d / "test_out.npz", H=H.astype("float32"), t=t)
    print(json.dumps(r, indent=1))


if __name__ == "__main__":
    dict(prep=prep, train=train, test=test)[sys.argv[1]]()
