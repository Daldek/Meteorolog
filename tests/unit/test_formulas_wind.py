"""The power density and the gust factor of the wind against their specs (Nogat CMP §6).

Range, type and property tests are generated from the specs (CMP-6.5); the limits
hold the exact oracles, sums in Python's fractions (CMP-6.2). The functions are given
to the assertions through :func:`~szkarpawa.testing.formulas.as_standard`.
"""

import pytest
from hypothesis import given
from szkarpawa.nogat_formulas import (
    Case,
    FormulaSpec,
    assert_limits,
    assert_properties,
    assert_property_contract,
    range_cases,
    run_case,
    strategies,
    type_cases,
)
from szkarpawa.testing.formulas import ERRORS, as_standard

from meteorolog.wind import (
    GUST_FACTOR,
    WIND_POWER_DENSITY,
    gust_factor,
    wind_power_density,
)

pytestmark = pytest.mark.formula

FAMILY: tuple[tuple[FormulaSpec, object], ...] = (
    (WIND_POWER_DENSITY, wind_power_density),
    (GUST_FACTOR, gust_factor),
)
NAMES = [spec.name for spec, _ in FAMILY]


def _generated() -> list[object]:
    return [
        pytest.param(spec, function, case.values[0], id=f"{spec.name}-{case.id}")
        for spec, function in FAMILY
        for case in range_cases(spec) + type_cases(spec)
    ]


@pytest.mark.parametrize(("spec", "function", "case"), _generated())
def test_ranges_and_types(spec: FormulaSpec, function, case: Case):
    run_case(spec, as_standard(function), case, ERRORS)


@pytest.mark.parametrize(("spec", "function"), FAMILY, ids=NAMES)
def test_limits_and_oracles(spec: FormulaSpec, function):
    assert_limits(spec, as_standard(function), ERRORS)


@given(inputs=strategies(WIND_POWER_DENSITY))
def test_power_density_properties(inputs):
    function = as_standard(wind_power_density)
    assert_property_contract(WIND_POWER_DENSITY, function, inputs, ERRORS)
    assert_properties(WIND_POWER_DENSITY, function, inputs, ERRORS)


@given(inputs=strategies(GUST_FACTOR))
def test_gust_factor_properties(inputs):
    function = as_standard(gust_factor)
    assert_property_contract(GUST_FACTOR, function, inputs, ERRORS)
    assert_properties(GUST_FACTOR, function, inputs, ERRORS)


def test_a_gust_factor_is_the_mean_of_the_ratios_not_the_ratio_of_the_means():
    """Gusts of 6 and 15 m/s over 4 and 5 m/s: (1.5 + 3) / 2 = 2.25, not 21 / 9."""
    assert gust_factor([4.0, 5.0], [6.0, 15.0]) == pytest.approx(2.25, abs=1e-15)
