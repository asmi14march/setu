"""A virtual flyover and phone, used to test the detector against known faults."""
from __future__ import annotations

from dataclasses import dataclass, field, replace

import numpy as np

from .compare import Reading, SurveyResult, compare
from .fem import Damage, Span
from .identify import analyse
from .recording import Recording
from .traffic import Traffic, deck_acceleration


@dataclass(frozen=True)
class Phone:
    rate: float = 60.0
    noise: float = 0.012   # m/s^2 rms
    jitter: float = 0.2    # timing error as a share of the sample interval
    lost: float = 0.005    # share of readings that never arrive
    step: float = 0.0012   # resolution, m/s^2

    def record(self, acc: np.ndarray, fs: float, rng: np.random.Generator) -> Recording:
        n = int(acc.size / fs * self.rate)
        t = (np.arange(n) + self.jitter * rng.uniform(-1, 1, n)) / self.rate
        tilt = np.radians(rng.uniform(-1.5, 1.5, 2))  # the phone is never perfectly flat
        up = np.array([np.sin(tilt[0]), np.sin(tilt[1]), 0.0])
        up[2] = np.sqrt(1 - up @ up)
        xyz = np.outer(9.81 + np.interp(t, np.arange(acc.size) / fs, acc), up) + rng.normal(0, self.noise, (n, 3))
        keep = rng.random(n) > self.lost
        return Recording(t[keep], np.round(xyz[keep] / self.step) * self.step)


def visit_order(spans: int, every: int = 3) -> list[int]:
    """The app's order: span 1 first, again after every few spans, and last."""
    order = [1]
    for i, s in enumerate(range(2, spans + 1), 1):
        order.append(s)
        if i % every == 0 and s != spans:
            order.append(1)
    return [*order, 1]


@dataclass(frozen=True)
class Flyover:
    """Nominally identical spans. ``scatter`` is the standard deviation of healthy pitch."""

    design: Span = field(default_factory=Span)
    spans: int = 6
    scatter: float = 0.005
    fault: int | None = None
    damage: tuple[Damage, ...] = ()
    bearing_loss: float = 0.0

    def build(self, rng: np.random.Generator) -> dict[int, Span]:
        out = {}
        for i in range(1, self.spans + 1):
            s = replace(self.design, stiffness=self.design.stiffness * (1 + self.scatter * rng.normal()) ** 2)
            if i == self.fault:
                s = replace(s, damage=self.damage, bearing=s.bearing * (1 - self.bearing_loss))
            out[i] = s
        return out


def survey(flyover: Flyover, rng: np.random.Generator, minutes: float = 5.0, drift: float = 0.0,
           traffic: Traffic = Traffic(), phone: Phone = Phone(), correct_drift: bool = True) -> SurveyResult:
    """Walk the flyover with one phone. ``drift`` is the relative pitch change from first to last visit."""
    spans, order = flyover.build(rng), visit_order(flyover.spans)
    readings = []
    for i, s in enumerate(order):
        warm = replace(spans[s], stiffness=spans[s].stiffness * (1 + drift * i / (len(order) - 1)) ** 2)
        acc = deck_acceleration(warm, minutes * 60, traffic, rng)
        readings.append(Reading(s, i * minutes * 60, analyse(phone.record(acc, 240.0, rng))))
    return compare(readings, drift=correct_drift)
