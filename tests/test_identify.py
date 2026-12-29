import numpy as np
import pytest

from setuscan import Recording, analyse, load_csv, save_csv
from setuscan.fem import Span, modes
from setuscan.ssi import identify
from setuscan.traffic import Traffic, deck_acceleration
from setuscan.virtual import Phone


@pytest.fixture(scope="module")
def bridge():
    rng = np.random.default_rng(11)
    span = Span()
    return modes(span).f[0], Phone().record(deck_acceleration(span, 300, Traffic(), rng), 240.0, rng)


def test_spectrum_method_finds_the_pitch(bridge):
    true, rec = bridge
    a = analyse(rec)
    assert a.ok, a.issues
    assert a.f == pytest.approx(true, rel=0.02)
    assert 0 < a.u < 0.03 * true


def test_subspace_method_agrees_and_gives_damping(bridge):
    true, rec = bridge
    m = min(identify(rec), key=lambda m: abs(m.f - true))
    assert m.f == pytest.approx(true, rel=0.02)
    assert 0.004 < m.damping < 0.03


def test_noise_alone_is_rejected():
    rng = np.random.default_rng(2)
    a = analyse(Phone().record(np.zeros(240 * 120), 240.0, rng))
    assert not a.ok


def test_moved_phone_is_reported(bridge):
    _, rec = bridge
    xyz = rec.xyz.copy()
    xyz[len(xyz) // 2:, 0] += 1.5
    assert "the phone moved" in analyse(Recording(rec.t, xyz)).issues


def test_lost_readings_are_reported(bridge):
    _, rec = bridge
    keep = (rec.t < 100) | (rec.t > 130)
    assert "readings dropped out" in analyse(Recording(rec.t[keep], rec.xyz[keep])).issues


def test_short_recording_is_rejected(bridge):
    _, rec = bridge
    keep = rec.t < 12
    assert "too short" in analyse(Recording(rec.t[keep], rec.xyz[keep])).issues[0]


def test_phone_orientation_does_not_matter(bridge):
    _, rec = bridge
    q, _ = np.linalg.qr(np.random.default_rng(5).normal(size=(3, 3)))
    assert analyse(Recording(rec.t, rec.xyz @ q)).f == pytest.approx(analyse(rec).f, rel=1e-6)


def test_csv_formats(tmp_path, bridge):
    _, rec = bridge
    save_csv(rec, tmp_path / "a.csv")
    a = load_csv(tmp_path / "a.csv")
    assert a.t == pytest.approx(rec.t, abs=1e-5)
    rows = "\n".join(";".join(f"{v:.5f}".replace(".", ",") for v in (t * 1000, *xyz)) for t, xyz in zip(rec.t, rec.xyz))
    (tmp_path / "b.csv").write_text("Time (ms);X;Y;Z\n" + rows)
    assert load_csv(tmp_path / "b.csv").t == pytest.approx(rec.t, abs=1e-5)
    (tmp_path / "c.csv").write_text("hello\nworld")
    with pytest.raises(ValueError):
        load_csv(tmp_path / "c.csv")
