"""The Weibull distribution of wind speeds: its fit and its moments.

The two-parameter Weibull distribution, of shape ``k`` and scale ``c``, is the usual
model of the distribution of wind speeds (Seguro and Lambert, 2000; Troen and Petersen,
1989). :func:`weibull_maximum_likelihood` fits it to a series of speeds by maximum
likelihood (spec :data:`WEIBULL_MAXIMUM_LIKELIHOOD`): the shape solves Seguro and
Lambert's eq. (4), the root of the derivative of the likelihood, and the scale
follows from eq. (5), over the speeds above zero. :func:`weibull_moments` gives the
mean speed and the mean power density of a distribution (spec
:data:`WEIBULL_MOMENTS`): ``c Γ(1 + 1/k)`` and ``ρ c³ Γ(1 + 3/k) / 2``. ``wind speed``
reports both (:mod:`meteorolog.wind`); ``docs/FORMULAS.md`` shows the equations, their
ranges and their sources.

The likelihood equation is solved on the speeds over the largest one, whose logarithms
are at most 0, so no power overflows: the shape is unchanged by the scaling, and the
scale is the largest speed times ``(mean of (v / v_max)^k)^(1/k)``. Its root is
bracketed by doubling the shape and found by SciPy's ``brentq``, both bounded.

References
----------
Seguro, J. V. & Lambert, T. W. (2000): Modern estimation of the parameters of the
    Weibull wind speed distribution for wind energy analysis. Journal of Wind
    Engineering and Industrial Aerodynamics 85, 75–84.
Badger, J. et al. (2015): The Global Wind Atlas: an EUDP project carried out by DTU
    Wind Energy. Final report, DTU Wind Energy.
Troen, I. & Lundtang Petersen, E. (1989): European Wind Atlas. Risø National
    Laboratory, Roskilde.

Examples
--------
The Rayleigh distribution is the Weibull distribution of shape 2:

>>> moments = weibull_moments(2.0, 2.0, 1.0)
>>> round(moments.mean_m_per_s, 9), round(moments.power_density_w_per_m2, 9)
(1.772453851, 5.317361553)
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import brentq
from szkarpawa import JsonResultMixin, checked_inputs, checked_outputs
from szkarpawa.nogat_formulas import (
    Constraint,
    FormulaSpec,
    Limit,
    Oracle,
    Output,
    Properties,
    Range,
    Scaling,
    Source,
    Symmetry,
    Tolerance,
    Values,
    Variable,
    assert_within,
)

__all__ = [
    "SPECS",
    "WEIBULL_MAXIMUM_LIKELIHOOD",
    "WEIBULL_MOMENTS",
    "WeibullFit",
    "WeibullMoments",
    "weibull_maximum_likelihood",
    "weibull_moments",
]

_SEGURO_LAMBERT: Final = Source(
    citation="Seguro, J. V. and Lambert, T. W. (2000). Modern estimation of the "
    "parameters of the Weibull wind speed distribution for wind energy analysis. "
    "Journal of Wind Engineering and Industrial Aerodynamics 85, 75-84",
    locator="section 4.1, eqs. (4) and (5): k from the likelihood equation, solved "
    "iteratively, then c = ((1/n) sum v_i^k)^(1/k), n the nonzero speeds; eq. (3): the "
    "mean speed c Gamma(1 + 1/k)",
    url="https://doi.org/10.1016/S0167-6105(99)00122-1",
)
_SEGURO_LAMBERT_SAMPLE: Final = Source(
    citation=_SEGURO_LAMBERT.citation,
    locator="Table 3: 72 hourly speeds of three days, 2.0 to 10.4 m/s; section 5.1: "
    "the maximum likelihood method gives k = 2.93 and c = 5.75 m/s",
    url=_SEGURO_LAMBERT.url,
)
_GWA: Final = Source(
    citation="Badger, J., Hahmann, A., Larsén, X. G., Badger, M., Kelly, M., Olsen, "
    "B. T. and Mortensen, N. G. (2015). The Global Wind Atlas: an EUDP project carried "
    "out by DTU Wind Energy. Final report, DTU Wind Energy",
    locator="section 5.6, eqs. (5.9) U = A Gamma(1 + 1/k) and (5.10) E = (1/2) rho "
    "A^3 Gamma(1 + 3/k), rho the mean density of the air",
    url="https://research-api.cbs.dk/ws/portalfiles/portal/96834776/"
    "GWA_64011_0347_FinalReport.pdf",
)
_EUROPEAN_WIND_ATLAS: Final = Source(
    citation="Troen, I. and Lundtang Petersen, E. (1989). European Wind Atlas. Risø "
    "National Laboratory, Roskilde",
    locator="chapter 5, eqs. (5.3) E = (1/2) rho <u^3> and (5.4), the mean power "
    "density in terms of the Weibull parameters; section 6.1: the standard density "
    "1.225 kg m^-3 of standard sea level pressure and 15 °C",
    url="https://backend.orbit.dtu.dk/ws/portalfiles/portal/112135732/"
    "European_Wind_Atlas.pdf",
)
_RECORD_REASON: Final = (
    "a speed is below the highest wind gust on record, 113.2 m/s at Barrow Island, "
    "Australia, 10 April 1996 (WMO Archive of Weather and Climate Extremes)"
)
_SAMPLE: Final = (
    3.3, 3.8, 4.2, 3.3, 2.8, 3.0, 4.0, 2.7, 5.2, 6.7, 6.8, 6.8,
    5.7, 8.5, 8.9, 9.3, 6.5, 4.2, 4.3, 3.7, 4.0, 2.8, 3.7, 3.3,
    4.0, 4.0, 2.0, 2.7, 2.7, 3.3, 2.7, 2.7, 5.8, 5.7, 6.2, 6.5,
    4.5, 5.8, 4.8, 4.8, 5.5, 5.7, 5.0, 4.3, 4.0, 3.5, 5.0, 3.7,
    4.7, 4.5, 4.2, 5.7, 2.7, 4.3, 4.3, 4.5, 4.5, 6.0, 10.4, 6.7,
    6.3, 9.4, 7.7, 6.0, 8.9, 7.7, 6.2, 5.7, 5.7, 7.5, 7.5, 5.3,
)  # fmt: skip
"""Seguro and Lambert's (2000) Table 3, day 1, day 2 and day 3, hours 1 to 24."""
_MAX_DOUBLINGS: Final = 1100
"""Doublings of the shape that bracket the root: from 2^-30 up to past the largest
float, so the search ends whatever the speeds."""
_XTOL: Final = 1e-300
_RTOL: Final = 4.0 * np.finfo(np.float64).eps
_MAXITER: Final = 400
_EXACT_IN_BINARY: Final = Tolerance(
    abs=1e-300,
    reason="powers of 2 multiply exactly in binary down to the smallest normal float, "
    "2.2e-308; a result below it keeps fewer digits",
)


@dataclass
class WeibullFit(JsonResultMixin):
    """The Weibull distribution fitted to a series of speeds.

    Attributes
    ----------
    shape_k : float
        The shape parameter.
    scale_c_m_per_s : float
        The scale parameter [m/s].
    count : int
        The speeds above zero it was fitted to.
    """

    shape_k: float
    scale_c_m_per_s: float
    count: int


@dataclass
class WeibullMoments(JsonResultMixin):
    """The mean speed and the mean power density of a Weibull distribution.

    Attributes
    ----------
    mean_m_per_s : float
        The mean speed [m/s].
    power_density_w_per_m2 : float
        The mean power density [W/m²].
    """

    mean_m_per_s: float
    power_density_w_per_m2: float


# --- the maximum likelihood fit -----------------------------------------------------


def _logs(speeds: NDArray[np.float64]) -> tuple[NDArray[np.float64], float]:
    """Return ln(v / v_max), each at most 0, and ln v_max.

    A ratio below the smallest normal float takes ln v - ln v_max instead, which
    does not underflow.
    """
    largest = float(np.max(speeds))
    ratios = speeds / largest
    tiny = ratios < np.finfo(np.float64).tiny
    logs = np.log(np.where(tiny, 1.0, ratios))
    if bool(tiny.any()):
        logs[tiny] = np.log(speeds[tiny]) - math.log(largest)
    return logs, math.log(largest)


def _likelihood_slope(shape: float, logs: NDArray[np.float64]) -> float:
    """Return eq. (4) as a root: sum w_i (L_i - mean L) - 1/k, w_i ∝ exp(k L_i).

    The weights are exp(k L_i) over their sum, L_i = ln(v_i / v_max) <= 0, so the
    largest weight is 1 before the division and nothing overflows; the deviations from
    the mean logarithm are taken first, so the difference of the weighted and the
    plain means of nearly equal logarithms does not cancel.
    """
    weights = np.exp(shape * logs)
    deviations = logs - float(np.mean(logs))
    return float(np.sum(weights * deviations) / np.sum(weights)) - 1.0 / shape


def _bracket(logs: NDArray[np.float64]) -> tuple[float, float]:
    """Return shapes whose slopes have opposite signs, by doubling from 2^-30."""
    low = 2.0**-30
    if _likelihood_slope(low, logs) >= 0.0:
        return low / 2.0**30, low
    high = low
    for _ in range(_MAX_DOUBLINGS):
        high *= 2.0
        if not math.isfinite(high):
            break
        if _likelihood_slope(high, logs) > 0.0:
            return high / 2.0, high
    raise ValueError("no bracket of the shape below the largest float")


def _fit(x: Values) -> dict[str, float]:
    speeds = x.array("speeds_m_per_s")
    logs, log_largest = _logs(speeds)
    low, high = _bracket(logs)
    shape = float(
        brentq(
            _likelihood_slope,
            low,
            high,
            args=(logs,),
            xtol=_XTOL,
            rtol=_RTOL,
            maxiter=_MAXITER,
        )
    )
    # eq. (5) on the logarithms: ln c = ln v_max + ln(mean exp(k L)) / k
    log_mean = math.log(float(np.mean(np.exp(shape * logs))))
    scale = math.exp(log_largest + log_mean / shape)
    return {"shape_k": shape, "scale_c_m_per_s": scale}


def _speeds_differ(x: Values) -> bool:
    speeds = x.array("speeds_m_per_s")
    return bool(np.max(speeds) > np.min(speeds))


def _slope_in_decimals(shape: Any, speeds: Sequence[float]) -> Any:
    """Return eq. (4) as a root at 50 digits (mpmath), from the speeds themselves."""
    import mpmath

    with mpmath.workdps(50):
        k = mpmath.mpf(shape)
        logs = [mpmath.log(mpmath.mpf(v)) for v in speeds]
        powers = [mpmath.e ** (k * log) for log in logs]
        weighted = mpmath.fsum(p * log for p, log in zip(powers, logs, strict=True))
        return weighted / mpmath.fsum(powers) - 1 / k - mpmath.fsum(logs) / len(logs)


def _decimal_fit(speeds: Sequence[float]) -> tuple[float, float]:
    """Return k and c of eqs. (4) and (5) by bisection in mpmath at 50 digits.

    The root is bracketed by doubling the shape from 1/1024 until the slope turns
    positive, then halved 400 times.
    """
    import mpmath

    with mpmath.workdps(50):
        low = high = mpmath.mpf(1) / 1024
        while _slope_in_decimals(high, speeds) <= 0:
            low, high = high, high * 2
        for _ in range(400):
            middle = (low + high) / 2
            if _slope_in_decimals(middle, speeds) > 0:
                high = middle
            else:
                low = middle
        k = (low + high) / 2
        powers = [mpmath.mpf(v) ** k for v in speeds]
        c = (mpmath.fsum(powers) / len(speeds)) ** (1 / k)
        return float(k), float(c)


def _likelihood_oracle(run: Callable[..., Values]) -> None:
    rng = np.random.default_rng(20261207)
    samples = [
        list(_SAMPLE),
        [0.5, 0.6],
        [1.0, 1.0 + 1e-6, 1.0 + 2e-6],
        *(
            np.round(rng.weibull(shape, size=size) * scale, 1).clip(0.1).tolist()
            for shape, scale, size in ((1.4, 4.0, 40), (2.0, 7.0, 60), (3.5, 9.0, 30))
        ),
    ]
    for speeds in samples:
        out = run(speeds_m_per_s=speeds)
        k, c = _decimal_fit(speeds)
        assert_within(
            out.real("shape_k"),
            k,
            rel=1e-9,
            reason="brentq to 4 machine epsilons of k, against the root at 50 digits; "
            "the logarithms of the speeds round to 1.1e-16 each",
        )
        assert_within(
            out.real("scale_c_m_per_s"),
            c,
            rel=1e-9,
            reason="c from k by eq. (5), whose exponent 1/k carries k's error",
        )


def _reversed_speeds(x: Values) -> dict[str, object]:
    return {"speeds_m_per_s": x.array("speeds_m_per_s")[::-1].copy()}


WEIBULL_MAXIMUM_LIKELIHOOD: Final = FormulaSpec(
    name="weibull_maximum_likelihood",
    title="The Weibull distribution of wind speeds by maximum likelihood",
    function="meteorolog.weibull.weibull_maximum_likelihood",
    family="statistic",
    equation="k solves sum v_i^k ln v_i / sum v_i^k - 1/k - (1/n) sum ln v_i = 0, "
    "then c = ((1/n) sum v_i^k)^(1/k), over the n speeds v_i above zero",
    latex=r"\frac{\sum_i v_i^k \ln v_i}{\sum_i v_i^k} - \frac{1}{k} - \frac{1}{n}"
    r"\sum_i \ln v_i = 0,\quad c = \left(\frac{1}{n}\sum_i v_i^k\right)^{1/k}",
    variables=(
        Variable(
            name="speeds_m_per_s",
            symbol="v_i",
            unit="m/s",
            kind="real_array",
            description="Wind speeds above zero, in any order.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=113.2,
                test_reason=_RECORD_REASON,
            ),
            applicability="unstated",
            typical=Range(low=2.0, high=10.4, source=_SEGURO_LAMBERT_SAMPLE),
            min_length=2,
        ),
    ),
    outputs=(
        Output(
            name="shape_k",
            unit="-",
            symbol="k",
            description="The shape parameter.",
            physical=Range(low=0.0, low_inclusive=False),
        ),
        Output(
            name="scale_c_m_per_s",
            unit="m/s",
            symbol="c",
            description="The scale parameter.",
            physical=Range(low=0.0, low_inclusive=False),
        ),
    ),
    sources=(_SEGURO_LAMBERT,),
    constraints=(
        Constraint(
            name="speeds_differ",
            cls="precondition",
            check=_speeds_differ,
            text="the speeds are not all equal: equal speeds have no finite shape",
            source=_SEGURO_LAMBERT,
            satisfied={"speeds_m_per_s": [3.0, 5.0]},
            violated={"speeds_m_per_s": [4.0, 4.0]},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="speeds_in_another_unit",
                inputs={"speeds_m_per_s": 1.0},
                outputs={"scale_c_m_per_s": 1.0},
                tolerance=Tolerance(
                    rel=1e-12,
                    reason="doubling every speed leaves each ratio to the largest "
                    "exact, so k is the same and c doubles; a ratio below the "
                    "smallest normal float takes two logarithms, each rounded",
                ),
            ),
        ),
        symmetries=(
            Symmetry(
                name="speeds_in_another_order",
                text="the speeds in reverse order give the same distribution",
                inputs=_reversed_speeds,
                outputs=lambda out: {
                    "shape_k": out.real("shape_k"),
                    "scale_c_m_per_s": out.real("scale_c_m_per_s"),
                },
                tolerance=Tolerance(
                    rel=1e-9,
                    reason="sums in another order change the slope's last digits, "
                    "and brentq stops within 4 machine epsilons of its root",
                ),
            ),
        ),
        limits=(
            Limit(
                name="likelihood_oracle",
                text="k and c equal the root of eq. (4) found by bisection at 50 "
                "digits and eq. (5), on Seguro and Lambert's sample, two speeds, "
                "nearly equal speeds and seeded Weibull samples",
                check=_likelihood_oracle,
            ),
            Limit(
                name="seguro_lambert_sample",
                text="the 72 hourly speeds of Seguro and Lambert's Table 3 give k = "
                "2.93 and c = 5.75 m/s",
                inputs={"speeds_m_per_s": list(_SAMPLE)},
                expected={"shape_k": 2.93, "scale_c_m_per_s": 5.75},
                tolerance=Tolerance(abs=0.005, reason="printed to two decimals"),
                source=_SEGURO_LAMBERT_SAMPLE,
            ),
        ),
    ),
    validation="none: a fit of a distribution; Seguro and Lambert (2000) show the "
    "method recovers known Weibull distributions",
    formula_version=1,
    status="referenced",
    conventions=(
        "speeds of zero (calms) are left out by the caller, as eq. (4) asks: the "
        "logarithm of 0 is not finite",
        "the root of eq. (4) by brentq between shapes found by doubling from 2^-30, "
        "to 4 machine epsilons relative; the logarithms are those of v_i / v_max",
    ),
    traps={
        "singular_at_bound": "precondition speeds_differ: equal speeds have an "
        "infinite shape",
        "exp_overflow": "limit likelihood_oracle: the powers are exp(k ln(v / v_max)) "
        "<= 1, never above",
        "unbounded_iteration": "limit likelihood_oracle: nearly equal speeds, whose "
        "shape is about 1e6, are bracketed within the bounded doublings",
        "moment_cancellation": "limit likelihood_oracle: speeds 1e-6 apart, whose "
        "weighted and plain mean logarithms nearly cancel, against 50 digits",
    },
    reference_cases=("tests/fixtures/formulas/wind-cases.json",),
    oracles=(
        Oracle(
            kind="algorithm",
            description="the root of eq. (4) by bisection in mpmath at 50 digits, "
            "and eq. (5)",
            test="tests/unit/test_formulas_weibull.py (limit likelihood_oracle)",
        ),
        Oracle(
            kind="established",
            description="scipy.stats.weibull_min.fit with floc=0 (SciPy 1.18.1): the "
            "maximum of the likelihood found by its own optimizer",
            test="tests/unit/test_formulas_weibull.py::"
            "test_scipy_finds_the_same_maximum",
            conventions=(
                "SciPy's location fixed at 0, so its fit is the two-parameter one",
            ),
        ),
    ),
)


def weibull_maximum_likelihood(
    speeds_m_per_s: NDArray[np.float64] | Sequence[float],
) -> WeibullFit:
    """Fit the Weibull distribution to wind speeds, spec weibull_maximum_likelihood.

    Parameters
    ----------
    speeds_m_per_s : array_like of float
        Wind speeds above zero [m/s], in any order.

    Returns
    -------
    WeibullFit
        The shape, the scale and the count of the speeds.

    Raises
    ------
    InvalidParameterError
        If the speeds are refused by the spec: fewer than two, a speed that is not
        above zero or not finite, or every speed equal (``precondition_failed``).
    """
    x = checked_inputs(WEIBULL_MAXIMUM_LIKELIHOOD, speeds_m_per_s=speeds_m_per_s)
    out = checked_outputs(WEIBULL_MAXIMUM_LIKELIHOOD, _fit(x))
    return WeibullFit(
        shape_k=out.real("shape_k"),
        scale_c_m_per_s=out.real("scale_c_m_per_s"),
        count=int(x.array("speeds_m_per_s").size),
    )


# --- the moments of a distribution ---------------------------------------------------

_HALF: Final = 0.5


def _moments(x: Values) -> dict[str, float]:
    shape = x.real("shape_k")
    scale = x.real("scale_c_m_per_s")
    density = x.real("air_density_kg_per_m3")
    return {
        "mean_m_per_s": scale * math.gamma(1.0 + 1.0 / shape),
        "power_density_w_per_m2": _HALF
        * density
        * scale**3
        * math.gamma(1.0 + 3.0 / shape),
    }


def _finite_moments(x: Values) -> bool:
    try:
        moments = _moments(x)
    except OverflowError:
        return False
    return all(math.isfinite(value) for value in moments.values())


def _moments_oracle(run: Callable[..., Values]) -> None:
    import mpmath

    cases = [
        (2.0, 7.0, 1.225),
        (1.0, 5.0, 1.0),
        (2.93, 5.75, 1.225),
        (0.6, 3.0, 1.29),
        (8.5, 12.0, 1.1),
    ]
    for shape, scale, density in cases:
        out = run(shape_k=shape, scale_c_m_per_s=scale, air_density_kg_per_m3=density)
        with mpmath.workdps(50):
            k, c, rho = mpmath.mpf(shape), mpmath.mpf(scale), mpmath.mpf(density)
            mean = float(c * mpmath.gamma(1 + 1 / k))
            power = float(rho * c**3 * mpmath.gamma(1 + 3 / k) / 2)
        assert_within(
            out.real("mean_m_per_s"),
            mean,
            rel=1e-14,
            reason="math.gamma (a Lanczos sum) to a few ulp, times c",
        )
        assert_within(
            out.real("power_density_w_per_m2"),
            power,
            rel=1e-14,
            reason="math.gamma to a few ulp, times rho c^3 / 2",
        )


WEIBULL_MOMENTS: Final = FormulaSpec(
    name="weibull_moments",
    title="The mean speed and the mean power density of a Weibull distribution",
    function="meteorolog.weibull.weibull_moments",
    family="statistic",
    equation="U = c Gamma(1 + 1/k); E = (1/2) rho c^3 Gamma(1 + 3/k)",
    latex=r"U = c\,\Gamma\!\left(1 + \frac{1}{k}\right),\quad E = \frac{1}{2}\,\rho\,"
    r"c^3\,\Gamma\!\left(1 + \frac{3}{k}\right)",
    variables=(
        Variable(
            name="shape_k",
            symbol="k",
            unit="-",
            description="The shape parameter.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=1000.0,
                test_reason="a shape of 1000 is a spread of about 0.1 % of the speeds, "
                "far narrower than any wind",
            ),
            applicability="unstated",
            typical=Range(low=2.0, high=3.0, source=_GWA),
        ),
        Variable(
            name="scale_c_m_per_s",
            symbol="c",
            unit="m/s",
            description="The scale parameter.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=113.2,
                test_reason=_RECORD_REASON,
            ),
            applicability="unstated",
            typical=Range(low=2.0, high=10.4, source=_SEGURO_LAMBERT_SAMPLE),
        ),
        Variable(
            name="air_density_kg_per_m3",
            symbol=r"\rho",
            unit="kg/m³",
            description="The mean density of the air.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=1.5,
                test_reason="air at sea level and -40 °C has 1.5 kg/m³, denser than "
                "any surface air",
            ),
            applicability="unstated",
            typical=Range(low=1.225, high=1.225, source=_EUROPEAN_WIND_ATLAS),
        ),
    ),
    outputs=(
        Output(
            name="mean_m_per_s",
            unit="m/s",
            symbol="U",
            description="The mean speed.",
            physical=Range(low=0.0, low_inclusive=False),
        ),
        Output(
            name="power_density_w_per_m2",
            unit="W/m²",
            symbol="E",
            description="The mean power density.",
            physical=Range(low=0.0, low_inclusive=False),
        ),
    ),
    sources=(_GWA, _SEGURO_LAMBERT, _EUROPEAN_WIND_ATLAS),
    constraints=(
        Constraint(
            name="finite_moments",
            cls="precondition",
            check=_finite_moments,
            text="Gamma(1 + 3/k) and c^3 are finite: a shape not vanishingly small",
            source=_GWA,
            satisfied={"shape_k": 0.1},
            violated={"shape_k": 0.01},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        monotonic={"scale_c_m_per_s": 1, "air_density_kg_per_m3": 1},
        scalings=(
            Scaling(
                name="speeds_in_another_unit",
                inputs={"scale_c_m_per_s": 1.0},
                outputs={"mean_m_per_s": 1.0, "power_density_w_per_m2": 3.0},
                tolerance=Tolerance(
                    abs=1e-300,
                    rel=1e-15,
                    reason="the platform's power function rounds c^3 and (2c)^3 on "
                    "their own, each within an ulp; a result below the smallest "
                    "normal float, 2.2e-308, keeps fewer digits",
                ),
            ),
            Scaling(
                name="density_in_another_unit",
                inputs={"air_density_kg_per_m3": 1.0},
                outputs={"power_density_w_per_m2": 1.0},
                tolerance=_EXACT_IN_BINARY,
            ),
        ),
        limits=(
            Limit(
                name="gamma_oracle",
                text="U and E equal the equations with the gamma function at 50 "
                "digits (mpmath)",
                check=_moments_oracle,
            ),
            Limit(
                name="exponential_distribution",
                text="k = 1 is the exponential distribution: U = c and E = 3 rho c^3",
                inputs={
                    "shape_k": 1.0,
                    "scale_c_m_per_s": 2.0,
                    "air_density_kg_per_m3": 1.0,
                },
                expected={"mean_m_per_s": 2.0, "power_density_w_per_m2": 24.0},
                tolerance=Tolerance(
                    rel=1e-15, reason="Gamma(2) and Gamma(4) to an ulp each"
                ),
            ),
            Limit(
                name="rayleigh_distribution",
                text="k = 2 is the Rayleigh distribution: U = c sqrt(pi) / 2 and E = "
                "3 sqrt(pi) rho c^3 / 8",
                inputs={
                    "shape_k": 2.0,
                    "scale_c_m_per_s": 2.0,
                    "air_density_kg_per_m3": 1.0,
                },
                expected={
                    "mean_m_per_s": math.sqrt(math.pi),
                    "power_density_w_per_m2": 3.0 * math.sqrt(math.pi),
                },
                tolerance=Tolerance(
                    rel=1e-15, reason="Gamma(3/2) and Gamma(5/2) to an ulp each"
                ),
            ),
        ),
    ),
    validation="none: moments of a distribution",
    formula_version=1,
    status="oracle only",
    conventions=(
        "the gamma function of Python's math module",
        "the air density is the caller's; 1.225 kg/m³, the standard density of the "
        "European Wind Atlas, is wind speed's default",
    ),
    traps={
        "exp_overflow": "precondition finite_moments: Gamma(1 + 3/k) overflows for k "
        "below about 0.0176",
    },
    oracles=(
        Oracle(
            kind="exact",
            description="the equations with mpmath's gamma function at 50 digits",
            test="tests/unit/test_formulas_weibull.py (limit gamma_oracle)",
        ),
    ),
)


def weibull_moments(
    shape_k: float, scale_c_m_per_s: float, air_density_kg_per_m3: float
) -> WeibullMoments:
    """Return the mean speed and power density of a distribution, spec weibull_moments.

    The third input is the mean density of the air in kilograms per cubic metre (its
    name carries the unit, so the standard's check of this docstring, which allows no
    digit, keeps it out of the list below).

    Parameters
    ----------
    shape_k : float
        The shape parameter.
    scale_c_m_per_s : float
        The scale parameter [m/s].

    Returns
    -------
    WeibullMoments
        The mean speed and the mean power density.

    Raises
    ------
    InvalidParameterError
        If an input is refused by the spec, a shape so small that the moments
        overflow among them (``precondition_failed``).
    """
    x = checked_inputs(
        WEIBULL_MOMENTS,
        shape_k=shape_k,
        scale_c_m_per_s=scale_c_m_per_s,
        air_density_kg_per_m3=air_density_kg_per_m3,
    )
    out = checked_outputs(WEIBULL_MOMENTS, _moments(x))
    return WeibullMoments(
        mean_m_per_s=out.real("mean_m_per_s"),
        power_density_w_per_m2=out.real("power_density_w_per_m2"),
    )


SPECS: Final[tuple[FormulaSpec, ...]] = (WEIBULL_MAXIMUM_LIKELIHOOD, WEIBULL_MOMENTS)
"""The Tier A formulas of the module (Nogat CMP-2.1)."""
