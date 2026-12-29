import numpy as np
import pytest

from setuscan.fem import Damage, Span, modes

RIGID = 1e15


def test_first_three_pitches_match_beam_theory():
    s = Span(bearing=RIGID)
    assert modes(s, 3).f == pytest.approx(s.ideal_pitch * np.array([1, 4, 9]), rel=1e-4)


def test_shapes_are_mass_normalised_sines():
    s = Span(bearing=RIGID)
    m = modes(s, 1)
    expected = np.sqrt(2 / (s.mass * s.length)) * np.sin(np.pi * m.x / s.length)
    assert np.abs(m.shape[:, 0]) == pytest.approx(expected, abs=1e-8)


def test_uniform_stiffness_loss_follows_square_root():
    s = Span(bearing=RIGID)
    hurt = modes(Span(bearing=RIGID, damage=(Damage(0.19),)), 1).f[0]
    assert hurt / modes(s, 1).f[0] == pytest.approx(0.9, rel=1e-6)


def test_midspan_damage_matters_more_than_damage_near_a_support():
    base = modes(Span()).f[0]
    middle = modes(Span(damage=(Damage(0.4, 0.45, 0.55),))).f[0] / base
    end = modes(Span(damage=(Damage(0.4, 0.0, 0.1),))).f[0] / base
    assert middle < 0.96 < end < 1


def test_partial_elements_are_weighted():
    a = modes(Span(damage=(Damage(0.3, 0.41, 0.59),)), elements=40).f[0]
    b = modes(Span(damage=(Damage(0.3, 0.41, 0.59),)), elements=200).f[0]
    assert a == pytest.approx(b, rel=2e-3)


@pytest.mark.parametrize("args", [(1.0,), (-0.1,), (0.2, 0.6, 0.4)])
def test_bad_damage_is_rejected(args):
    with pytest.raises(ValueError):
        Damage(*args)
