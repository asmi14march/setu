import numpy as np
import pytest

from setuscan.fem import Span, modes
from setuscan.traffic import G, Traffic, _march, deck_acceleration, road_profile


def test_slow_vehicle_gives_the_static_deflection():
    """A crawling vehicle on a smooth road should bend the span by P L^3 / 48 EI."""
    s = Span(bearing=1e15)
    m = modes(s, 3)
    omega, mass, wheel, speed, dt = 2 * np.pi * m.f, 9_000.0, 900.0, 1.0, 1e-3
    steps = int(12.5 / speed / dt)
    car = np.array([[mass, 7e5, 4e4, wheel, 3.5e6]])
    # Integrating acceleration twice is fragile, so recover the static part from the equilibrium of each mode.
    out = _march(steps, dt, 1, omega, 0.05, m.shape, m.x[1] - m.x[0], m.shape[20], np.array([0.0]), np.array([speed]),
                 car, np.zeros(2000), 0.02, s.length, np.zeros((1, 3)))
    velocity = np.cumsum(out) * dt
    deflection = np.sum(velocity) * dt
    weight = (mass + wheel) * G
    assert deflection == pytest.approx(-weight * s.length**3 / (48 * s.stiffness), rel=0.05)


def test_no_traffic_leaves_only_small_ambient_motion():
    rng = np.random.default_rng(1)
    quiet = deck_acceleration(Span(), 30, Traffic(per_minute=0), rng).std()
    busy = deck_acceleration(Span(), 30, Traffic(per_minute=30), rng).std()
    assert quiet < busy / 3


def test_rough_road_shakes_more():
    a, b = (deck_acceleration(Span(), 60, Traffic(roughness=r), np.random.default_rng(3)).std() for r in (4e-6, 64e-6))
    assert b > a


def test_road_profile_has_the_requested_spectrum():
    rng = np.random.default_rng(0)
    z = road_profile(4000, 0.05, 16e-6, rng)
    f = np.fft.rfftfreq(z.size, 0.05)
    psd = 2 * np.abs(np.fft.rfft(z)) ** 2 * 0.05 / z.size
    band = (f > 0.5) & (f < 1.5)
    expected = np.trapezoid(16e-6 * (f[band] / 0.1) ** -2, f[band]) if hasattr(np, "trapezoid") else np.trapz(16e-6 * (f[band] / 0.1) ** -2, f[band])
    assert psd[band].sum() * (f[1] - f[0]) == pytest.approx(expected, rel=0.1)
