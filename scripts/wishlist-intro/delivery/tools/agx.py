"""Blender's AgX view (sRGB display) as numpy functions: the forward transform, scene-linear Rec.709 -> display
sRGB (0..1), and a numeric inverse (Gauss-Newton in log space, non-negative), for matching rendered colours to the
web page. Run with Blender's own Python (PyOpenColorIO and numpy are bundled)."""
import os

import numpy as np
import PyOpenColorIO as ocio

CFG = os.path.expanduser('~/blender-5.2.2/5.2/datafiles/colormanagement/config.ocio')
_cfg = ocio.Config.CreateFromFile(CFG)
_cpu = _cfg.getProcessor(ocio.DisplayViewTransform(src='Linear Rec.709', display='sRGB', view='AgX')) \
    .getDefaultCPUProcessor()


def F(x):
    a = np.ascontiguousarray(np.asarray(x, np.float32).reshape(-1, 3)).copy()
    _cpu.applyRGB(a)
    return a.astype(np.float64).reshape(np.shape(x))


_ramp_x = np.exp(np.linspace(np.log(1e-5), np.log(64.0), 2000))
_ramp_y = F(np.repeat(_ramp_x[:, None], 3, 1))[:, 0]


def grey_inv(c):
    """Per-channel inverse along the neutral axis (an initial guess)."""
    return np.interp(np.clip(c, _ramp_y[0], _ramp_y[-1]), _ramp_y, _ramp_x)


def Finv(c, iters=40):
    """Scene-linear x >= 0 with F(x) ~ c (display 0..1), plus the residual |F(x) - c| per sample."""
    c = np.asarray(c, np.float64).reshape(-1, 3)
    z = np.log(grey_inv(c))
    for _ in range(iters):
        x = np.exp(z)
        y = F(x)
        J = np.zeros((len(c), 3, 3))
        for k in range(3):
            dz = np.zeros_like(z)
            dz[:, k] = 1e-3
            J[:, :, k] = (F(np.exp(z + dz)) - y) / 1e-3
        r = (c - y)[..., None]
        JT = np.transpose(J, (0, 2, 1))
        step = np.linalg.solve(JT @ J + 1e-6 * np.eye(3), JT @ r)[..., 0]
        z = np.clip(z + np.clip(step, -1.0, 1.0), np.log(1e-6), np.log(1e3))
    x = np.exp(z)
    return x, np.abs(F(x) - c).max(axis=1)


def hexrgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255
