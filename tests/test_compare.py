import numpy as np
import pytest

from setuscan import Analysis, Peak, Reading, compare
from setuscan.report import html
from setuscan.virtual import Damage, Flyover, survey, visit_order


def reading(span, f, time=0.0, u=0.004, extra=()):
    return Reading(span, time, Analysis(tuple(Peak(v, u, 20 - i, 20 - i, 1) for i, v in enumerate((f, *extra)))))


HEALTHY = [3.50, 3.52, 3.49, 3.51, 3.50, 3.48]


def test_healthy_spans_are_similar():
    r = compare([reading(i, f) for i, f in enumerate(HEALTHY)])
    assert r.valid and not r.flagged


def test_low_span_is_flagged_and_ranked_first():
    f = [*HEALTHY[:3], 3.25, *HEALTHY[4:]]
    r = compare([reading(i, v) for i, v in enumerate(f)])
    assert r.flagged == [3] and r.spans[0].span == 3 and r.spans[0].difference < -0.06


def test_same_mode_is_compared_even_if_another_peak_is_stronger():
    data = [reading(i, f, extra=(7.0,)) for i, f in enumerate(HEALTHY)]
    data[2] = reading(2, 7.0, extra=(3.49,))
    assert not compare(data).flagged


def test_drift_is_removed():
    order, rate = visit_order(6), -0.08
    data = [reading(s, 3.5 * (1 + rate * i / (len(order) - 1)), i) for i, s in enumerate(order)]
    fixed, raw = compare(data), compare(data, drift=False)
    assert fixed.drift_removed and max(abs(s.difference) for s in fixed.spans) < 1e-3
    assert max(abs(s.difference) for s in raw.spans) > 0.02


def test_large_healthy_scatter_widens_the_limit():
    f = 3.5 * (1 + 0.03 * np.array([-1.2, 0.8, -0.5, 1.1, 0.2, -0.9]))
    r = compare([reading(i, v) for i, v in enumerate(f)])
    assert r.scatter > 0.02 and not r.flagged


def test_two_designs_are_not_a_valid_comparison():
    r = compare([reading(i, f) for i, f in enumerate([3.5, 3.5, 3.5, 3.5, 3.9, 3.9, 3.9])])
    assert not r.valid


def test_three_spans_are_not_enough():
    with pytest.raises(ValueError, match="at least 4"):
        compare([reading(i, 3.5) for i in range(3)])


def test_full_virtual_survey_names_the_hidden_fault():
    r = survey(Flyover(fault=4, damage=(Damage(0.3),)), np.random.default_rng(7))
    assert r.flagged == [4]


def test_visit_order_starts_and_ends_on_the_reference():
    for n in (4, 6, 10, 20):
        order = visit_order(n)
        assert order[0] == order[-1] == 1 and set(order) == set(range(1, n + 1))


def test_report_escapes_names_and_carries_the_warning():
    page = html(compare([reading(i, f) for i, f in enumerate(HEALTHY)]), "<script>x</script>")
    assert "<script>" not in page and "cannot show that a bridge is safe" in page
