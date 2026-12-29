"""Finite-element model of a simply supported span.

Euler-Bernoulli beam elements with local stiffness loss and elastic bearings.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.linalg import eigh


@dataclass(frozen=True)
class Damage:
    """Bending stiffness reduced by ``loss`` between ``start`` and ``end`` (fractions of the span)."""

    loss: float
    start: float = 0.0
    end: float = 1.0

    def __post_init__(self):
        if not 0 <= self.loss < 1 or not 0 <= self.start < self.end <= 1:
            raise ValueError("need 0 <= loss < 1 and 0 <= start < end <= 1")


@dataclass(frozen=True)
class Span:
    length: float = 25.0           # m
    mass: float = 11_000.0         # kg per metre
    stiffness: float = 2.8e10      # EI, N m^2
    bearing: float = 4e9           # vertical stiffness of each support line, N/m
    damping: float = 0.012         # ratio, all modes
    damage: tuple[Damage, ...] = field(default=())

    @property
    def ideal_pitch(self) -> float:
        """First pitch on rigid supports: (pi / 2 L^2) sqrt(EI / m)."""
        return np.pi / (2 * self.length**2) * np.sqrt(self.stiffness / self.mass)


@dataclass(frozen=True)
class Modes:
    f: np.ndarray      # Hz
    x: np.ndarray      # node positions, m
    shape: np.ndarray  # mass-normalised vertical shapes, (nodes, modes)


def assemble(span: Span, elements: int = 40) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Global stiffness and consistent mass. Two freedoms per node: deflection and rotation."""
    h = span.length / elements
    k = np.array([[12, 6*h, -12, 6*h], [6*h, 4*h*h, -6*h, 2*h*h], [-12, -6*h, 12, -6*h], [6*h, 2*h*h, -6*h, 4*h*h]]) / h**3
    m = np.array([[156, 22*h, 54, -13*h], [22*h, 4*h*h, 13*h, -3*h*h], [54, 13*h, 156, -22*h], [-13*h, -3*h*h, -22*h, 4*h*h]]) * span.mass * h / 420
    n = 2 * (elements + 1)
    big_k, big_m = np.zeros((n, n)), np.zeros((n, n))
    edges = np.linspace(0, 1, elements + 1)
    for e in range(elements):
        ei = span.stiffness
        for d in span.damage:  # weight by the damaged share of the element
            overlap = max(0.0, min(d.end, edges[e + 1]) - max(d.start, edges[e])) / (edges[e + 1] - edges[e])
            ei *= 1 - d.loss * overlap
        i = slice(2 * e, 2 * e + 4)
        big_k[i, i] += ei * k
        big_m[i, i] += m
    big_k[0, 0] += span.bearing
    big_k[-2, -2] += span.bearing
    return big_k, big_m, edges * span.length


def modes(span: Span, count: int = 3, elements: int = 40) -> Modes:
    k, m, x = assemble(span, elements)
    lam, vec = eigh(k, m, subset_by_index=[0, count - 1])
    return Modes(np.sqrt(lam) / (2 * np.pi), x, vec[0::2])
