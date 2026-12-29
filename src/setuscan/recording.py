"""Phone recordings: loading, orientation, resampling and quality checks."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class Recording:
    """Raw accelerometer data. ``t`` in seconds, ``xyz`` in m/s^2 with shape (n, 3)."""

    t: np.ndarray
    xyz: np.ndarray

    def __post_init__(self):
        t, xyz = np.asarray(self.t, float), np.asarray(self.xyz, float)
        if t.ndim != 1 or xyz.shape != (t.size, 3):
            raise ValueError(f"need t of shape (n,) and xyz of shape (n, 3), got {t.shape} and {xyz.shape}")
        keep = np.isfinite(t) & np.isfinite(xyz).all(axis=1)
        order = np.argsort(t[keep], kind="stable")
        t, xyz = t[keep][order], xyz[keep][order]
        first = np.r_[True, np.diff(t) > 0] if t.size else np.zeros(0, bool)
        object.__setattr__(self, "t", t[first])
        object.__setattr__(self, "xyz", xyz[first])

    @property
    def duration(self) -> float:
        return float(self.t[-1] - self.t[0]) if self.t.size else 0.0

    def trimmed(self, seconds: float) -> Recording:
        if not self.t.size:
            return self
        keep = (self.t >= self.t[0] + seconds) & (self.t <= self.t[-1] - seconds)
        return Recording(self.t[keep], self.xyz[keep])


@dataclass(frozen=True)
class Prepared:
    """Evenly sampled vertical acceleration plus the problems found on the way."""

    x: np.ndarray
    fs: float
    duration: float
    issues: tuple[str, ...]


def prepare(rec: Recording, trim: float = 1.0, tapped: bool = False) -> Prepared:
    """Project on to gravity, resample evenly and run the quality gates."""
    rec, issues = rec.trimmed(trim), []
    if rec.t.size < 100:
        raise ValueError("too few sensor readings")
    if rec.duration < 15:
        raise ValueError("recording is too short; use at least 20 seconds")
    dt = np.diff(rec.t)
    fs = min(100.0, rec.t.size / rec.duration)
    if fs < 20:
        raise ValueError(f"the phone sampled too slowly ({fs:.0f} readings a second)")
    if dt[dt > 5 * np.median(dt)].sum() / rec.duration > 0.05:
        issues.append("readings dropped out")

    g = rec.xyz.mean(axis=0)
    if np.linalg.norm(g) > 5:  # gravity is present, so it shows which way is up
        up = g / np.linalg.norm(g)
        m = max(10, rec.t.size // 10)
        a, b = (v / np.linalg.norm(v) for v in (rec.xyz[:m].mean(axis=0), rec.xyz[-m:].mean(axis=0)))
        if np.degrees(np.arccos(np.clip(a @ b, -1, 1))) > 2:
            issues.append("the phone moved")
    else:
        up = np.array([0.0, 0.0, 1.0])

    n = int(rec.duration * fs)
    x = np.interp(rec.t[0] + np.arange(n) / fs, rec.t, rec.xyz @ up)
    energy = np.array([((p - p.mean()) ** 2).sum() for p in np.array_split(x, 24)])
    if energy.max() / energy.sum() > 0.6 and not tapped:
        issues.append("one jolt dominates the recording")
    return Prepared(x - x.mean(), fs, rec.duration, tuple(issues))


def load_csv(path: str | Path) -> Recording:
    """Read time, x, y, z. Accepts comma, semicolon or tab, decimal commas, and milliseconds."""
    text = Path(path).read_text(encoding="utf-8-sig").strip()
    head = text.splitlines()[0]
    sep = ";" if ";" in head else "\t" if "\t" in head else ","
    rows = []
    for row in csv.reader(text.splitlines(), delimiter=sep):
        try:
            rows.append([float(v if sep == "," else v.replace(",", ".")) for v in row[:4]])
        except ValueError:
            continue  # header or comment line
    data = np.array([r for r in rows if len(r) == 4])
    if len(data) < 100:
        raise ValueError(f"{path}: need at least 100 rows of time, x, y, z")
    label = head.split(sep)[0].lower()
    if "(ms)" in label or "milli" in label or np.median(np.diff(data[:, 0])) > 1:
        data[:, 0] /= 1000
    return Recording(data[:, 0], data[:, 1:])


def save_csv(rec: Recording, path: str | Path) -> None:
    np.savetxt(path, np.c_[rec.t, rec.xyz], delimiter=",", fmt="%.6f", header="time_s,x,y,z", comments="")
