"""Find vibration pitches with uncertainty. Mirrors web/core.js; tests hold the two together."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.signal import get_window

from .recording import Recording, prepare


@dataclass(frozen=True)
class Peak:
    f: float      # Hz
    u: float      # standard uncertainty, Hz
    snr: float    # dB above the local background
    score: float  # snr with a penalty for weak peaks
    seen: float   # share of time blocks in which the peak appears


@dataclass(frozen=True)
class Analysis:
    peaks: tuple[Peak, ...] = ()
    issues: tuple[str, ...] = ()
    spectrum: tuple[np.ndarray, np.ndarray] | None = field(default=None, repr=False)

    @property
    def ok(self) -> bool:
        return not self.issues and bool(self.peaks)

    @property
    def f(self) -> float:
        return self.peaks[0].f if self.peaks else float("nan")

    @property
    def u(self) -> float:
        return self.peaks[0].u if self.peaks else float("nan")


def welch(x: np.ndarray, fs: float, seg_seconds: float) -> tuple[np.ndarray, float, float]:
    """Zero-padded Welch spectrum. Returns power, bin width and true resolution."""
    size = min(x.size, max(32, int(round(seg_seconds * fs))))
    n = 1 << int(np.ceil(np.log2(size * 4)))
    starts = np.arange(0, x.size - size + 1, max(1, size // 2))
    seg = x[starts[:, None] + np.arange(size)]
    seg = (seg - seg.mean(axis=1, keepdims=True)) * get_window("hann", size, fftbins=False)
    power = (np.abs(np.fft.rfft(seg, n, axis=1)) ** 2).mean(axis=0)
    return power, fs / n, fs / size


def _peaks(power, df, res, fmin, fmax, keep=6):
    half, out = max(1, round(res / df)), []
    lo, hi = max(2, int(np.ceil(fmin / df))), min(power.size - 3, int(fmax / df))
    for k in range(lo, hi + 1):
        if power[k] <= 0 or power[max(1, k - half):k + half + 1].max() > power[k]:
            continue
        idx = np.arange(max(1, int(k / 1.7)), min(power.size - 1, int(np.ceil(k * 1.7))) + 1, max(1, half >> 1))
        idx = idx[np.abs(idx - k) > 2 * half]
        if idx.size < 4:
            continue
        a, b, c = np.log(power[k - 1:k + 2])
        curve = a - 2 * b + c
        shift = np.clip(0.5 * (a - c) / curve, -0.5, 0.5) if curve else 0.0
        out.append(((k + shift) * df, 10 * np.log10(power[k] / np.median(power[idx])), power[k]))
    top = max((p for *_, p in out), default=1.0)
    scored = [(f, snr, snr + 5 * np.log10(p / top)) for f, snr, p in out]
    return sorted(scored, key=lambda v: -v[2])[:keep]


def analyse(rec: Recording, fmin: float = 1.0, fmax: float = 25.0, tapped: bool = False) -> Analysis:
    """Return the steady pitches in one recording, strongest first."""
    try:
        p = prepare(rec, tapped=tapped)
    except ValueError as err:
        return Analysis(issues=(str(err),))
    power, df, res = welch(p.x, p.fs, np.clip(p.duration / 5, 5, 30))
    size = p.x.size // 6
    blocks = [welch(p.x[i * size:(i + 1) * size], p.fs, min(20, size / p.fs / 2)) for i in range(6)]

    peaks = []
    for f, snr, score in _peaks(power, df, res, fmin, min(fmax, 0.42 * p.fs)):
        if snr < 6:
            continue
        found = []
        for bp, bdf, _ in blocks:
            lo, hi = int(f * 0.9 / bdf), int(np.ceil(f * 1.1 / bdf))
            k = lo + int(np.argmax(bp[lo:hi + 1]))
            if lo < k < hi:
                found.append(k * bdf)
        if len(found) / 6 < 0.6:
            continue
        floor = f * np.sqrt(0.01 / (4 * np.pi * f * p.duration))  # limit for a 1% damped mode
        peaks.append(Peak(f, max(floor, 1.3 * np.std(found, ddof=1) / np.sqrt(len(found))), snr, score, len(found) / 6))
    issues = p.issues if peaks else (*p.issues, "no steady pitch stood out")
    return Analysis(tuple(peaks), issues, (np.arange(power.size) * df, power))
