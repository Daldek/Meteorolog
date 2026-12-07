"""Walsh and Lawler's seasonality index of twelve monthly totals.

The index (Walsh and Lawler, 1981; :func:`seasonality_index`, spec
:data:`SEASONALITY_INDEX`, Hydrolog's ADR-0059) measures how unevenly a year's
precipitation falls over its months: 0 when every month has the same total, 11/6 when
one month has all of it. ``climate precipitation`` with ``index`` ``seasonality``
gives it for the normals of a reference period and for each year with all its months
(:func:`meteorolog.precipitation.precipitation_seasonality`). It was cut from
Hydrolog 0.12.0's ``hydrolog.statistics.regime``, whose flow regime stays in Hydrolog.
``docs/FORMULAS.md`` shows the equation, its ranges and its sources.

References
----------
Walsh, R. P. D. & Lawler, D. M. (1981): Rainfall seasonality: description, spatial
    patterns and change through time. Weather, 36(7), 201–208.
Sumner, G., Homar, V. & Ramis, C. (2001): Precipitation seasonality in eastern and
    southern coastal Spain. International Journal of Climatology 21, 219-247.

Examples
--------
>>> seasonality_index([10.0] * 12), seasonality_index([0.0] * 11 + [50.0])
(0.0, 1.8333333333333333)
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from fractions import Fraction
from typing import Final

import numpy as np
from numpy.typing import NDArray
from szkarpawa import checked_inputs, checked_outputs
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

__all__ = ["SEASONALITY_INDEX", "SPECS", "seasonality_index"]

_SUMNER = Source(
    citation="Sumner, G., Homar, V. and Ramis, C. (2001). Precipitation seasonality "
    "in eastern and southern coastal Spain. International Journal of Climatology 21, "
    "219-247",
    locator="eq. 1, p. 225: SI = (1/R) sum |x_n - R/12|, R the annual total; 0 when "
    "every month has the same total, 1.83 when one month has all of it",
)
_HYDROTSM = Source(
    citation="Zambrano-Bigiarini, M. hydroTSM: time series management and analysis "
    "for hydrological modelling, R package (CRAN)",
    locator="si(): the seasonality index of Walsh and Lawler (1981), from 0 to 1.83",
    url="https://cran.r-project.org/package=hydroTSM",
)
_WALSH_LAWLER = Source(
    citation="Walsh, R. P. D. and Lawler, D. M. (1981). Rainfall seasonality: "
    "description, spatial patterns and change through time. Weather 36(7), 201-208",
    locator="the index; not opened here: as Sumner et al. (2001) and hydroTSM print it",
    access="author-provided",
)
_MONTH_RECORD = (
    "a month holds less than the world's greatest 12-month rainfall, 26,470 mm at "
    "Cherrapunji, 1 August 1860 - 31 July 1861 (WMO Archive of Weather and Climate "
    "Extremes)"
)
_WARSZAWA = Source(
    citation="Meteorolog's test fixture "
    "tests/fixtures/warszawa_okecie_1991_2020.csv.gz: "
    "the daily data of IMGW-PIB's synop station Warszawa-Okęcie (352200375), 1991-2020",
    locator="the monthly sums of 1991-2020: 0.4 to 295.0 mm",
)


def _si(monthly: NDArray[np.float64]) -> float:
    """Return the index from the shares of the total: no sum near zero divides."""
    shares = monthly / float(np.sum(monthly))
    return float(np.sum(np.abs(shares - 1 / 12)))


def _exact_si(monthly: Sequence[float]) -> float:
    values = [Fraction(value) for value in monthly]
    total = sum(values, Fraction(0))
    deviations = [abs(value - total / 12) for value in values]
    return float(sum(deviations, Fraction(0)) / total)


def _si_oracle(run: Callable[..., Values]) -> None:
    rng = np.random.default_rng(20261119)
    samples = [
        [31.0, 29.8, 29.0, 35.1, 55.5, 63.9, 82.2, 60.6, 50.4, 40.2, 36.0, 36.1],
        [0.0] * 6 + [1e-300] + [0.0] * 5,
        *(np.round(rng.gamma(1.5, 30.0, size=12), 1).tolist() for _ in range(20)),
    ]
    for monthly in samples:
        assert_within(
            run(monthly_mm=monthly).real("si"),
            _exact_si(monthly),
            abs=1e-14,
            reason="exact fractions against twelve shares, each rounding 1.1e-16",
        )


def _reversed(x: Values) -> dict[str, object]:
    return {"monthly_mm": x.array("monthly_mm")[::-1].copy()}


SEASONALITY_INDEX: Final = FormulaSpec(
    name="seasonality_index",
    title="Walsh and Lawler's seasonality index of twelve monthly totals",
    function="meteorolog.seasonality_index.seasonality_index",
    family="index",
    equation="SI = (1/R) sum |x_n - R/12| over the twelve monthly totals x_n, R = "
    "sum x_n",
    latex=r"\mathrm{SI} = \frac{1}{R}\sum_{n=1}^{12}\left|x_n - \frac{R}{12}\right|,"
    r"\quad R = \sum_{n=1}^{12} x_n",
    variables=(
        Variable(
            name="monthly_mm",
            symbol="x_n",
            unit="mm",
            kind="real_array",
            description="The twelve monthly totals in any order: precipitation, or "
            "runoff volumes in any unit (the index has none).",
            physical=Range(low=0.0, test_high=26_470.0, test_reason=_MONTH_RECORD),
            applicability="unstated",
            typical=Range(low=0.4, high=295.0, source=_WARSZAWA),
            min_length=12,
            max_length=12,
        ),
    ),
    outputs=(
        Output(
            name="si",
            unit="-",
            symbol=r"\mathrm{SI}",
            description="The index: 0 for equal months, 11/6 for one wet month.",
            physical=Range(low=0.0, high=11 / 6),
            boundary_tolerance=1e-12,
        ),
    ),
    sources=(_SUMNER, _HYDROTSM, _WALSH_LAWLER),
    constraints=(
        Constraint(
            name="a_positive_total",
            cls="precondition",
            check=lambda x: float(np.sum(x.array("monthly_mm"))) > 0.0,
            text="the total of the twelve months is positive",
            source=_SUMNER,
            satisfied={"monthly_mm": [0.0] * 11 + [0.1]},
            violated={"monthly_mm": [0.0] * 12},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="totals_in_another_unit",
                inputs={"monthly_mm": 1.0},
                outputs={},
                tolerance=Tolerance(
                    abs=0.0, reason="doubling every total leaves each share exact"
                ),
            ),
        ),
        symmetries=(
            Symmetry(
                name="months_in_another_order",
                text="the months in reverse order give the same index",
                inputs=_reversed,
                outputs=lambda out: {"si": out.real("si")},
                tolerance=Tolerance(
                    abs=1e-14, reason="twelve terms summed in another order"
                ),
            ),
        ),
        limits=(
            Limit(
                name="exact_oracle",
                text="SI equals the equation in exact fractions",
                check=_si_oracle,
            ),
            Limit(
                name="one_wet_month",
                text="one month with all the precipitation gives 11/6",
                inputs={"monthly_mm": [0.0] * 11 + [50.0]},
                expected={"si": 11 / 6},
                tolerance=Tolerance(abs=1e-15, reason="twelve terms of 1/12 or 11/12"),
            ),
        ),
    ),
    validation="none: an index of the monthly totals",
    formula_version=1,
    status="referenced",
    conventions=(
        "computed as the sum of |x_n / R - 1/12|, which equals the equation without "
        "R/12, which underflows for a subnormal R",
        "precipitation_seasonality gives the twelve normals of a reference period or "
        "the twelve monthly sums of a year with all of them; a total of 0 has no "
        "index",
    ),
    traps={
        "difference_denominator": "precondition a_positive_total: R divides",
        "singular_at_bound": "limit exact_oracle: a single month of 1e-300 mm gives "
        "11/6",
    },
    reference_cases=("tests/fixtures/formulas/meteo-indices-cases.json",),
    oracles=(
        Oracle(
            kind="exact",
            description="the equation in exact fractions (fractions.Fraction) of the "
            "normals of Warszawa and of seeded monthly totals",
            test="tests/unit/test_formulas_precipitation.py (limit exact_oracle)",
        ),
    ),
)

SPECS: Final[tuple[FormulaSpec, ...]] = (SEASONALITY_INDEX,)
"""The Tier A formula of the module (Nogat CMP-2.1)."""


def seasonality_index(monthly_mm: NDArray[np.float64] | Sequence[float]) -> float:
    """Return Walsh and Lawler's seasonality index, spec seasonality_index.

    Parameters
    ----------
    monthly_mm : array_like of float
        The twelve monthly totals [mm], in any order; runoff volumes in any unit too.

    Returns
    -------
    float
        The index.

    Raises
    ------
    InvalidParameterError
        If the totals are refused by the spec, a total of zero among them
        (``precondition_failed``).
    """
    x = checked_inputs(SEASONALITY_INDEX, monthly_mm=monthly_mm)
    value = _si(x.array("monthly_mm"))
    return checked_outputs(SEASONALITY_INDEX, {"si": value}).real("si")
