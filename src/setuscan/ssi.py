"""Covariance-driven stochastic subspace identification.

A second, independent estimator. It also returns damping, which the spectrum method does not.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, resample_poly, sosfiltfilt

from .recording import Recording, prepare


@dataclass(frozen=True)
class Mode:
    f: float
    damping: float
    support: int  # number of model orders that agree


def _poles(x, fs, lags, orders):
    n = x.size
    size = 1 << int(np.ceil(np.log2(2 * n)))
    spec = np.fft.rfft(x, size)
    cov = np.fft.irfft(spec * spec.conj(), size)[: 2 * lags + 1] / (n - np.arange(2 * lags + 1))
    hankel = cov[1 + np.arange(lags)[:, None] + np.arange(lags)]
    u, s, _ = np.linalg.svd(hankel)
    for order in orders:
        obs = u[:, :order] * np.sqrt(s[:order])
        a = np.linalg.lstsq(obs[:-1], obs[1:], rcond=None)[0]
        lam = np.log(np.linalg.eigvals(a).astype(complex)) * fs
        lam = lam[lam.imag > 0]
        yield np.abs(lam) / (2 * np.pi), -lam.real / np.abs(lam)


def identify(rec: Recording, fmin=1.0, fmax=12.0, orders=range(4, 31, 2), tolerance=0.01) -> list[Mode]:
    """Stable modes, best supported first."""
    p = prepare(rec)
    down = max(1, int(p.fs // (2.5 * fmax)))
    x, fs = (resample_poly(p.x, 1, down), p.fs / down) if down > 1 else (p.x, p.fs)
    x = sosfiltfilt(butter(4, 0.6 * fmin, "highpass", fs=fs, output="sos"), x)
    found = [(f, z) for fs_, zs in _poles(x, fs, 60, orders) for f, z in zip(fs_, zs) if fmin < f < fmax and 0 < z < 0.1]
    modes, left = [], sorted(found)
    while left:
        best = max(left, key=lambda a: sum(abs(b[0] / a[0] - 1) < tolerance for b in left))
        group = [b for b in left if abs(b[0] / best[0] - 1) < tolerance]
        if len(group) < len(orders) * 0.4:
            break
        modes.append(Mode(float(np.median([g[0] for g in group])), float(np.median([g[1] for g in group])), len(group)))
        left = [b for b in left if abs(b[0] / best[0] - 1) >= 3 * tolerance]
    return modes
