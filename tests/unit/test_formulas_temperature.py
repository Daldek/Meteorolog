"""The temperature indices against their specs (Nogat CMP §6).

Range, type and property tests are generated from the specs (CMP-6.5); the reference
cases are those of ``tests/fixtures/formulas/meteo-indices-cases.json`` (CMP-6.1). The
functions are given to the assertions through
:func:`~szkarpawa.testing.formulas.as_standard`.
"""

from pathlib import Path

import numpy as np
import pytest
from hypothesis import example, given
from szkarpawa import InvalidParameterError
from szkarpawa.nogat_formulas import (
    Case,
    FormulaSpec,
    ReferenceCase,
    assert_case,
    assert_limits,
    assert_properties,
    assert_property_contract,
    load_cases,
    range_cases,
    run_case,
    strategies,
    type_cases,
)
from szkarpawa.testing.formulas import ERRORS, as_standard

from meteorolog.temperature import (
    DEGREE_DAYS,
    THRESHOLD_DAYS,
    daily_degree_days,
    degree_days,
    threshold_days,
)
from meteorolog.tool import TOOL

from ._warszawa import DATES, TMAX, TMEAN, TMIN

pytestmark = pytest.mark.formula

CASES = Path(__file__).parents[1] / "fixtures" / "formulas" / "meteo-indices-cases.json"
FAMILY: tuple[tuple[FormulaSpec, object], ...] = (
    (THRESHOLD_DAYS, threshold_days),
    (DEGREE_DAYS, daily_degree_days),
)
NAMES = [spec.name for spec, _ in FAMILY]


def _generated() -> list[object]:
    return [
        pytest.param(spec, function, case.values[0], id=f"{spec.name}-{case.id}")
        for spec, function in FAMILY
        for case in range_cases(spec) + type_cases(spec)
    ]


def _published() -> list[object]:
    return [
        pytest.param(spec, function, case, id=f"{spec.name}-{case.case_id}")
        for spec, function in FAMILY
        for case in load_cases(CASES, spec.name)
    ]


@pytest.mark.parametrize(("spec", "function", "case"), _generated())
def test_ranges_and_types(spec: FormulaSpec, function, case: Case):
    run_case(spec, as_standard(function), case, ERRORS)


@pytest.mark.parametrize(("spec", "function", "case"), _published())
def test_reference_cases(spec: FormulaSpec, function, case: ReferenceCase):
    assert_case(spec, as_standard(function), case, ERRORS)


@pytest.mark.parametrize(("spec", "function"), FAMILY, ids=NAMES)
def test_limits_and_oracles(spec: FormulaSpec, function):
    assert_limits(spec, as_standard(function), ERRORS)


@given(inputs=strategies(DEGREE_DAYS))
@example(  # 1 °C added to 3e-165 °C rounds to 1 °C, onto a threshold of 0 °C + 1
    inputs={
        "tmean_degc": np.array([3.15871518e-165]),
        "growing_base_degc": 0.0,
        "heating_base_degc": 18.0,
        "heating_limit_degc": 0.0,
    }
)
def test_degree_days_properties(inputs):
    function = as_standard(daily_degree_days)
    assert_property_contract(DEGREE_DAYS, function, inputs, ERRORS)
    assert_properties(DEGREE_DAYS, function, inputs, ERRORS)


def _same_days(inputs: dict[str, object]) -> dict[str, object]:
    """Cut both series to the shorter: the generator draws their lengths apart.

    Hand-written for what the generator cannot express: drawn independently, the
    lengths differ in most draws, which the precondition the_same_days refuses.
    """
    tmax, tmin = np.asarray(inputs["tmax_degc"]), np.asarray(inputs["tmin_degc"])
    days = min(tmax.size, tmin.size)
    return {**inputs, "tmax_degc": tmax[:days], "tmin_degc": tmin[:days]}


@given(inputs=strategies(THRESHOLD_DAYS).map(_same_days))
def test_threshold_days_properties(inputs):
    function = as_standard(threshold_days)
    assert_property_contract(THRESHOLD_DAYS, function, inputs, ERRORS)
    assert_properties(THRESHOLD_DAYS, function, inputs, ERRORS)


def test_a_heating_threshold_above_the_reference_temperature_is_refused():
    """CMP-9.1 (2): a limit above the base summed 18 - 19 = -1 a day, -365 a year."""
    days = np.arange(np.datetime64("2001-01-01"), np.datetime64("2002-01-01"))

    with pytest.raises(InvalidParameterError) as caught:
        degree_days(
            days,
            tmean_degc=np.full(days.size, 19.0),
            heating_base_degc=18.0,
            heating_limit_degc=20.0,
        )

    assert caught.value.details["reason"] == "precondition_failed"
    assert caught.value.details["constraint"] == "heating_limit_not_above_base"


def test_the_series_records_the_version_of_its_formula():
    envelope = TOOL.run_command(
        "climate temperature",
        {
            "index": "degree_days",
            "dates": [str(day) for day in DATES[:366]],
            "tmean_degc": TMEAN[:366].tolist(),
        },
    ).to_dict()

    assert envelope["formula_versions"] == {"degree_days": DEGREE_DAYS.formula_version}


def test_the_days_record_the_version_of_their_formula():
    envelope = TOOL.run_command(
        "climate temperature",
        {
            "index": "days",
            "dates": [str(day) for day in DATES[:366]],
            "tmax_degc": TMAX[:366].tolist(),
            "tmin_degc": TMIN[:366].tolist(),
        },
    ).to_dict()

    assert envelope["formula_versions"] == {
        "threshold_days": THRESHOLD_DAYS.formula_version
    }
