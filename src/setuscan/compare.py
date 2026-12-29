"""Compare similar spans: match the mode, remove drift, learn the scatter, then test each span."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from .identify import Analysis


@dataclass(frozen=True)
class Reading:
    span: str | int
    time: float  # seconds; only differences matter
    analysis: Analysis


@dataclass(frozen=True)
class SpanResult:
    span: str | int
    f: float
    u: float
    difference: float  # relative to the median span
    limit: float       # three combined standard errors
    status: str        # "similar", "unclear" or "different"
    visits: int


@dataclass(frozen=True)
class SurveyResult:
    spans: tuple[SpanResult, ...]
    median: float
    scatter: float
    drift: float | None  # total relative change of the reference span
    drift_removed: bool
    warnings: tuple[str, ...]
    valid: bool

    @property
    def flagged(self) -> list:
        return [s.span for s in self.spans if s.status == "different"]


@dataclass
class _Point:
    span: object
    t: float
    f: float
    u: float
    matched: bool


def _shared_mode(readings, window):
    best = (-np.inf, 0.0, 0)
    for r in readings:
        for p in r.analysis.peaks:
            hit = {}
            for q in readings:
                for z in q.analysis.peaks:
                    if abs(z.f / p.f - 1) < window:
                        hit[q.span] = max(hit.get(q.span, -99.0), z.score)
            best = max(best, (len(hit) * 100 + np.mean(list(hit.values())), p.f, len(hit)))
    return best[1], best[2]


def _remove_drift(points):
    visits = defaultdict(list)
    for p in points:
        if p.matched:
            visits[p.span].append(p)
    ref = sorted(max(visits.values(), key=len), key=lambda p: p.t)
    if len(ref) < 2:
        return None, False
    t, f = np.array([p.t for p in ref]), np.array([p.f for p in ref])
    rel = float(np.median([p.u / p.f for p in ref]))
    size = float((f.max() - f.min()) / f[0])
    if size <= 2 * np.sqrt(2) * rel:
        return size, False
    for p in points:
        p.f /= float(np.interp(p.t, t, f) / f[0])
        p.u = float(np.hypot(p.u, rel * p.f))
    return size, True


def compare(readings: list[Reading], natural: float = 0.01, drift: bool = True, window: float = 0.15) -> SurveyResult:
    """Rank spans. ``natural`` is the smallest healthy span-to-span scatter to assume."""
    good = [r for r in readings if r.analysis.ok]
    if len({r.span for r in good}) < 4:
        raise ValueError("measure at least 4 similar spans with good recordings")
    mode, agree = _shared_mode(good, window)
    points = []
    for r in good:
        near = [p for p in r.analysis.peaks if abs(p.f / mode - 1) < window]
        p = max(near, key=lambda q: q.score) if near else r.analysis.peaks[0]
        points.append(_Point(r.span, r.time, p.f, p.u, bool(near)))
    size, removed = _remove_drift(points) if drift else (None, False)

    rows = []
    for span in dict.fromkeys(p.span for p in points):
        own = [p for p in points if p.span == span]
        use = [p for p in own if p.matched] or own
        f, w = np.array([p.f for p in use]), np.array([1 / p.u**2 for p in use])
        spread = np.std(f, ddof=1) / np.sqrt(f.size) if f.size > 1 else 0.0
        rows.append((span, float(f @ w / w.sum()), float(max(w.sum() ** -0.5, spread)), f.size))

    freq, rel = np.array([r[1] for r in rows]), np.array([r[2] / r[1] for r in rows])
    n, median = freq.size, float(np.median(freq))
    seen = 1.4826 * np.median(np.abs(freq / median - 1)) * np.sqrt(n / (n - 1.5))
    scatter = max(natural, float(np.sqrt(max(0.0, seen**2 - np.median(rel) ** 2))))
    u_median = 1.25 * np.sqrt(np.mean(rel**2 + scatter**2) / n)

    spans = []
    for (span, f, u, visits), r in zip(rows, rel):
        diff, limit = f / median - 1, 3 * float(np.sqrt(r**2 + scatter**2 + u_median**2))
        status = "different" if abs(diff) > limit else "unclear" if limit > 0.06 else "similar"
        spans.append(SpanResult(span, f, u, diff, limit, status, visits))
    odd, warnings = sum(s.status == "different" for s in spans), []
    if odd > n / 3:
        warnings.append("Many spans differ; they may not share a design.")
    if agree < np.ceil(0.6 * n):
        warnings.append("The spans do not share a clear common pitch.")
    if size is None:
        warnings.append("No repeated reference span, so drift was not checked.")
    spans.sort(key=lambda s: -abs(s.difference) / s.limit)
    return SurveyResult(tuple(spans), median, scatter, size, removed, tuple(warnings), bool(odd <= n / 3 and agree >= np.ceil(0.6 * n)))
