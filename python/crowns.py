"""Crown detector shared by scripts 5_1, 5_2, 5_3 and 8: network, peak finding and scoring."""
import cv2
import numpy as np

SIZE, STRIDE, GSD = 256, 4, 0.102  # tile size and heat map step in pixels, pixel size in metres


def net():
    import torch.nn as nn
    import torch

    def cb(i, o, s=1):
        return nn.Sequential(nn.Conv2d(i, o, 3, s, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(True))

    class Net(nn.Module):
        def __init__(self, w=20):
            super().__init__()
            self.a = nn.Sequential(cb(3, w, 2), cb(w, w * 2, 2), cb(w * 2, w * 2))
            self.b = nn.Sequential(cb(w * 2, w * 4, 2), cb(w * 4, w * 4))
            self.c = nn.Sequential(cb(w * 4, w * 6, 2), cb(w * 6, w * 6), cb(w * 6, w * 6))
            self.u1, self.u2 = cb(w * 6 + w * 4, w * 4), cb(w * 4 + w * 2, w * 3)
            self.out = nn.Conv2d(w * 3, 1, 1)
            nn.init.constant_(self.out.bias, -4)

        def forward(self, x):
            a = self.a(x)
            b = self.b(a)
            c = self.c(b)
            up = lambda t, r: torch.nn.functional.interpolate(t, size=r.shape[-2:], mode="nearest")
            b = self.u1(torch.cat([up(c, b), b], 1))
            return self.out(self.u2(torch.cat([up(b, a), a], 1)))[:, 0]

    return Net()


def load(d, s):
    z = np.load(d / f"{s}.npz", allow_pickle=True)
    return z["X"], z["P"]


def to_x(b):
    import torch
    return torch.from_numpy(np.ascontiguousarray(b[..., ::-1])).permute(0, 3, 1, 2).float() / 127.5 - 1


def peaks(h, thr, radius=6):
    m = cv2.dilate(h, np.ones((2 * radius + 1,) * 2))
    ys, xs = np.where((h == m) & (h > thr))
    return np.c_[(xs + 0.5) * STRIDE, (ys + 0.5) * STRIDE, h[ys, xs]]


def match(pred, true, limit=1.5 / GSD):
    """One prediction per crown, within 1.5 m of the labelled centre."""
    from scipy.optimize import linear_sum_assignment
    if not len(pred) or not len(true):
        return 0, len(pred), len(true)
    d = np.hypot(pred[:, None, 0] - true[None, :, 0], pred[:, None, 1] - true[None, :, 1])
    i, j = linear_sum_assignment(np.where(d < limit, d, 1e4))
    tp = int((d[i, j] < limit).sum())
    return tp, len(pred) - tp, len(true) - tp


def run(model, X):
    import torch
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(X), 16):
            out.append(torch.sigmoid(model(to_x(X[i: i + 16]))).numpy())
    return np.concatenate(out)


def score(H, P, thr):
    t = np.array([match(peaks(h, thr), np.array(p, float).reshape(-1, 5)) for h, p in zip(H, P)])
    tp, fp, fn = t.sum(0)
    return dict(tp=int(tp), fp=int(fp), fn=int(fn), precision=round(tp / max(tp + fp, 1), 4), recall=round(tp / max(tp + fn, 1), 4),
                f1=round(2 * tp / max(2 * tp + fp + fn, 1), 4), counted=int(tp + fp), labelled=int(tp + fn)), t
