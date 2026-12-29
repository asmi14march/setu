"""Vehicles crossing a flexible span: coupled quarter-car and modal bridge equations."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .fem import Modes, Span, modes

try:
    from numba import njit
except ImportError:  # works without numba, only slowly
    def njit(*args, **_):
        return args[0] if args and callable(args[0]) else (lambda fn: fn)

G = 9.81
# body mass, suspension stiffness and damping, wheel mass, tyre stiffness, share of traffic.
# Representative textbook-style values, not measurements of Indian traffic.
FLEET = np.array([
    [1_100.0, 6.0e4, 5.0e3, 110.0, 5.0e5, 0.62],    # car or auto
    [9_000.0, 7.0e5, 4.0e4, 900.0, 3.5e6, 0.26],    # bus or light truck
    [19_000.0, 2.2e6, 9.0e4, 1_800.0, 7.5e6, 0.12],  # loaded truck
])


@dataclass(frozen=True)
class Traffic:
    per_minute: float = 18.0
    speed: tuple[float, float] = (7.0, 15.0)  # m/s
    roughness: float = 16e-6                  # ISO 8608 Gd(n0) in m^3; 16e-6 is class A, a good road


def road_profile(length: float, step: float, roughness: float, rng: np.random.Generator) -> np.ndarray:
    """Random road surface with the ISO 8608 spectrum Gd(n) = Gd(n0) (n / n0)^-2."""
    x = np.arange(0, length + step, step)
    n = np.linspace(0.05, 4.0, 200)  # cycles per metre
    amp = np.sqrt(2 * roughness * (n / 0.1) ** -2 * (n[1] - n[0]))
    return (amp * np.cos(2 * np.pi * np.outer(x, n) + rng.uniform(0, 2 * np.pi, n.size))).sum(axis=1)


@njit(cache=True)
def _march(steps, dt, keep, omega, zeta, phi, dx, at, enter, speed, car, road, droad, length, noise):
    """Semi-implicit Euler. Returns mean acceleration at mode-shape values ``at`` over each output step."""
    nm, nv = omega.size, enter.size
    q, qd, qdd = np.zeros(nm), np.zeros(nm), np.zeros(nm)
    z = np.zeros((nv, 4))  # body and wheel displacement, then their velocities
    out, first, total = np.zeros(steps // keep), 0, 0.0
    for s in range(steps):
        t = s * dt
        force = np.zeros(nm)
        while first < nv and (t - enter[first]) * speed[first] > length:
            first += 1
        for v in range(first, nv):
            if enter[v] > t:
                break
            pos = (t - enter[v]) * speed[v]
            if pos > length:
                continue
            i = min(int(pos / dx), phi.shape[0] - 2)
            w = pos / dx - i
            j = min(int(pos / droad), road.size - 2)
            surface = road[j] + (pos / droad - j) * (road[j + 1] - road[j])
            for m in range(nm):
                surface += ((1 - w) * phi[i, m] + w * phi[i + 1, m]) * q[m]
            ms, ks, cs, mu, kt = car[v, 0], car[v, 1], car[v, 2], car[v, 3], car[v, 4]
            susp = ks * (z[v, 0] - z[v, 1]) + cs * (z[v, 2] - z[v, 3])
            tyre = max(-(ms + mu) * G, kt * (surface - z[v, 1]))  # the wheel can lift off, not pull
            z[v, 2] += dt * (-susp / ms)
            z[v, 3] += dt * (susp + tyre) / mu
            z[v, 0] += dt * z[v, 2]
            z[v, 1] += dt * z[v, 3]
            load = -((ms + mu) * G + tyre)
            for m in range(nm):
                force[m] += ((1 - w) * phi[i, m] + w * phi[i + 1, m]) * load
        acc = 0.0
        for m in range(nm):
            qdd[m] = force[m] + noise[s % noise.shape[0], m] - 2 * zeta * omega[m] * qd[m] - omega[m] ** 2 * q[m]
            qd[m] += dt * qdd[m]
            q[m] += dt * qd[m]
            acc += at[m] * qdd[m]
        total += acc
        if (s + 1) % keep == 0:
            out[(s + 1) // keep - 1] = total / keep  # block average stands in for the sensor's own filter
            total = 0.0
    return out


def deck_acceleration(span: Span, seconds: float, traffic: Traffic, rng: np.random.Generator,
                      fs: float = 240.0, where: float = 0.5, mode_set: Modes | None = None) -> np.ndarray:
    """Vertical deck acceleration (m/s^2, up positive) at ``where``, sampled at ``fs``."""
    ms = mode_set or modes(span, 3)
    omega = 2 * np.pi * ms.f
    keep = max(1, int(np.ceil(1200 / fs)))
    dt = 1 / (fs * keep)
    count = rng.poisson(traffic.per_minute * seconds / 60)
    enter = np.sort(rng.uniform(-3, seconds, count))
    kind = rng.choice(len(FLEET), count, p=FLEET[:, 5] / FLEET[:, 5].sum())
    car = FLEET[kind, :5] * rng.uniform(0.8, 1.2, (count, 5))
    droad = 0.02
    road = road_profile(span.length, droad, traffic.roughness, rng)
    at = np.array([np.interp(where * span.length, ms.x, ms.shape[:, m]) for m in range(omega.size)])
    ambient = rng.normal(0, 20.0, (65_537, omega.size)) * np.abs(ms.shape).max(axis=0) * np.sqrt(1200)
    return _march(int(seconds * fs) * keep, dt, keep, omega, span.damping, ms.shape, ms.x[1] - ms.x[0], at,
                  enter, rng.uniform(*traffic.speed, count), car, road, droad, span.length, ambient)
