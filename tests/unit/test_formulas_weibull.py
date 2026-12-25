"""The Weibull fit and its moments against their specs (Nogat CMP §6).

Range, type and property tests are generated from the specs (CMP-6.5); the reference
case is Seguro and Lambert's (2000) Table 3, in
``tests/fixtures/formulas/wind-cases.json`` (CMP-6.1); the limits hold the oracles at
50 digits (CMP-6.2); SciPy's own maximum likelihood fit is the established oracle
(CMP-6.3), and the root finder the fit delegates to SciPy has its smoke test (CMP-2.4).
The functions are given to the assertions through
:func:`~szkarpawa.testing.formulas.as_standard`.
"""

import math
from pathlib import Path

import numpy as np
import pytest
from hypothesis import example, given
from scipy.optimize import brentq
from scipy.stats import weibull_min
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

from meteorolog.tool import TOOL
from meteorolog.weibull import (
    WEIBULL_MAXIMUM_LIKELIHOOD,
    WEIBULL_MOMENTS,
    weibull_maximum_likelihood,
    weibull_moments,
)

pytestmark = pytest.mark.formula

CASES = Path(__file__).parents[1] / "fixtures" / "formulas" / "wind-cases.json"
FAMILY: tuple[tuple[FormulaSpec, object], ...] = (
    (WEIBULL_MAXIMUM_LIKELIHOOD, weibull_maximum_likelihood),
    (WEIBULL_MOMENTS, weibull_moments),
)
NAMES = [spec.name for spec, _ in FAMILY]
SEGURO_LAMBERT = load_cases(CASES, WEIBULL_MAXIMUM_LIKELIHOOD.name)[0].inputs[
    "speeds_m_per_s"
]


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


@given(inputs=strategies(WEIBULL_MAXIMUM_LIKELIHOOD))
def test_fit_properties(inputs):
    function = as_standard(weibull_maximum_likelihood)
    assert_property_contract(WEIBULL_MAXIMUM_LIKELIHOOD, function, inputs, ERRORS)
    assert_properties(WEIBULL_MAXIMUM_LIKELIHOOD, function, inputs, ERRORS)


@example(  # the power function rounds c^3 and (2c)^3 apart: E differs by an ulp
    inputs={
        "shape_k": 3.0,
        "scale_c_m_per_s": 44.868318397676134,
        "air_density_kg_per_m3": 1.225,
    }
)
@given(inputs=strategies(WEIBULL_MOMENTS))
def test_moments_properties(inputs):
    function = as_standard(weibull_moments)
    assert_property_contract(WEIBULL_MOMENTS, function, inputs, ERRORS)
    assert_properties(WEIBULL_MOMENTS, function, inputs, ERRORS)


@pytest.mark.parametrize(
    "speeds",
    [
        SEGURO_LAMBERT,
        np.round(np.random.default_rng(7).weibull(2.2, 500) * 6.5, 1).clip(0.1),
        np.round(np.random.default_rng(8).weibull(1.3, 2000) * 3.0, 1).clip(0.1),
    ],
    ids=["seguro-lambert", "k2.2-c6.5", "k1.3-c3"],
)
def test_scipy_finds_the_same_maximum(speeds):
    """SciPy 1.18's maximum likelihood fit with the location fixed at 0 (CMP-6.3).

    SciPy maximises the likelihood with Nelder and Mead's simplex
    (``scipy.optimize.fmin``, ``xtol`` 1e-4), so its parameters agree within 1e-4;
    the root of the likelihood equation is the higher maximum.
    """
    shape, location, scale = weibull_min.fit(np.asarray(speeds), floc=0.0)
    found = weibull_maximum_likelihood(speeds)

    ours = weibull_min.logpdf(speeds, found.shape_k, scale=found.scale_c_m_per_s).sum()
    theirs = weibull_min.logpdf(speeds, shape, scale=scale).sum()
    assert location == 0.0
    assert found.shape_k == pytest.approx(shape, rel=1e-4)
    assert found.scale_c_m_per_s == pytest.approx(scale, rel=1e-4)
    assert ours >= theirs - 1e-9 * abs(theirs)


def test_a_known_weibull_sample_gives_its_parameters_back():
    """20,000 speeds drawn from k = 2 and c = 7 m/s give them within 2 %.

    The asymptotic standard errors of the maximum likelihood estimates,
    k sqrt(6 / (pi^2 n)) and c sqrt((1 + 6 (1 - gamma)^2 / pi^2) / n) / k, are 0.55 %
    of k and 0.37 % of c for n = 20,000, so 2 % is more than three of them.
    """
    speeds = np.random.default_rng(20261207).weibull(2.0, 20_000) * 7.0

    found = weibull_maximum_likelihood(speeds)

    assert found.count == 20_000
    assert found.shape_k == pytest.approx(2.0, rel=0.02)
    assert found.scale_c_m_per_s == pytest.approx(7.0, rel=0.02)


def test_the_delegated_root_finder_finds_a_known_root():
    """``scipy.optimize.brentq`` as the fit calls it finds the cube root of 2."""
    root = brentq(
        lambda x: x**3 - 2.0,
        1.0,
        2.0,
        xtol=1e-300,
        rtol=4.0 * np.finfo(np.float64).eps,
        maxiter=400,
    )

    assert root == pytest.approx(2.0 ** (1.0 / 3.0), rel=1e-15)


def test_the_wind_speed_records_the_versions_of_its_formulas():
    times = [f"2024-07-01T{hour:02d}:00Z" for hour in range(6)]
    envelope = TOOL.run_command(
        "wind speed",
        {
            "times": times,
            "speed_m_per_s": [3.2, 4.4, 5.8, 7.1, 6.4, 4.4],
            "gust_m_per_s": [5.1, 6.0, 9.0, 11.4, 9.9, 6.8],
        },
    ).to_dict()

    assert envelope["formula_versions"] == {
        "gust_factor": 1,
        "weibull_maximum_likelihood": WEIBULL_MAXIMUM_LIKELIHOOD.formula_version,
        "weibull_moments": WEIBULL_MOMENTS.formula_version,
        "wind_power_density": 1,
    }
    assert math.isfinite(envelope["result"]["tables"][0]["weibull"]["shape_k"])
