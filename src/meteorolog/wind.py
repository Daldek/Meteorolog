"""The wind of a station: its rose, its speed and its direction.

A sub-daily wind series (hourly or ten-minute: the instants in UTC, the mean speed of
each interval, the direction the wind blows from and, when measured, its gust) is
summed up per table (``by``): the whole period, each calendar year, each season (DJF,
MAM, JJA and SON, each over all years) or each calendar month over all years
(:func:`table_groups`). A share is a share of the observations counted, which for a
regular series is a share of time; hourly and ten-minute series are read alike.

* :func:`wind_rose` counts the observations of each table by direction sector and speed
  class (Statystyk's :func:`statystyk.rose`): the sectors centred on north,
  the classes of :func:`speed_classes` (by default the Beaufort scale of WMO-No. 8,
  Table 5.1) above the calm threshold, the calms apart whatever their direction.
* :func:`wind_speed` gives the moments, extremes, percentiles and threshold shares of
  the speeds, the mean power density (spec :data:`WIND_POWER_DENSITY`), the Weibull
  distribution fitted by maximum likelihood (:mod:`meteorolog.weibull`) and, with a
  gust series, the largest gust and the mean gust factor (spec :data:`GUST_FACTOR`).
* :func:`wind_direction` gives, the calms left out, the prevailing sector, the
  speed-weighted resultant wind with its steadiness and the mean direction of the unit
  vectors (Statystyk's :func:`statystyk.mean_vector`).

The power density and the gust factor are Tier A formulas of Nogat's computation
standard (:data:`SPECS`); the tables, classes and summaries around them are Tier B
(:data:`TIER_B`). ``docs/FORMULAS.md`` shows them.

References
----------
WMO (2024): Guide to Instruments and Methods of Observation, WMO-No. 8, Volume I,
    Chapter 5: 5.1.2 (the direction the wind blows from), Table 5.1 (the Beaufort
    scale), the Annex (gust factors of strong winds, U > 4 m/s).
WMO (2018): Guide to Climatological Practices, WMO-No. 100, sections 4.3 to 4.5.
Troen, I. & Lundtang Petersen, E. (1989): European Wind Atlas, eq. (5.3).
Berkovic, S. (2018): Wind regimes and their relation to synoptic variables using
    self-organizing maps. Adv. Sci. Res. 15, 1–9, eqs. (1) to (3).
Hyndman, R. J. & Fan, Y. (1996): Sample quantiles in statistical packages. The
    American Statistician 50, 361–365.

Examples
--------
Four hours of wind, one of them a calm, in four sectors and two classes:

>>> import numpy as np
>>> times = np.array(["2024-07-01T00", "2024-07-01T01", "2024-07-01T02",
...                   "2024-07-01T03"], dtype="datetime64[s]")
>>> found = wind_rose(times, [3.2, 0.3, 5.8, 7.1], [270.0, 90.0, 255.0, 10.0],
...                   sectors=8, class_bounds_m_per_s=[0.0, 5.0])
>>> found.class_bounds_m_per_s, found.tables[0].counts[6], found.tables[0].calm_count
([0.5, 5.0], [1, 1], 1)
>>> round(wind_power_density([2.0, 4.0], 1.25), 9)
22.5
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Any, Final, NamedTuple

import numpy as np
from numpy.typing import NDArray
from statystyk import check_bounds, mean_vector, rose, tens_in_sectors
from szkarpawa import (
    CalculationError,
    InvalidParameterError,
    JsonResultMixin,
    checked_inputs,
    checked_outputs,
)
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
    TierBSpec,
    Tolerance,
    Values,
    Variable,
    assert_within,
)

from meteorolog.weibull import weibull_maximum_likelihood, weibull_moments

__all__ = [
    "BEAUFORT_BOUNDS_MS",
    "BY_CHOICES",
    "DEFAULT_CALM_MS",
    "DEFAULT_PERCENTILES",
    "DEFAULT_SECTORS",
    "DEFAULT_THRESHOLDS_MS",
    "GUST_FACTOR",
    "GUST_FACTOR_MIN_SPEED_MS",
    "SEASONS",
    "SECTOR_CHOICES",
    "SPECS",
    "STANDARD_AIR_DENSITY_KGM3",
    "TIER_B",
    "WIND_POWER_DENSITY",
    "DirectionTable",
    "RoseTable",
    "SpeedTable",
    "SpeedWeibull",
    "TableKey",
    "TensOfDegrees",
    "WindDirection",
    "WindRose",
    "WindSpeed",
    "calendar_months",
    "calendar_years",
    "gust_factor",
    "speed_classes",
    "step_minutes",
    "table_groups",
    "tens_of_degrees",
    "wind_direction",
    "wind_power_density",
    "wind_rose",
    "wind_speed",
]

BEAUFORT_BOUNDS_MS: Final[tuple[float, ...]] = (
    0.0, 0.3, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7,
)  # fmt: skip
"""The lower bounds of the Beaufort forces 0 to 12 [m/s] (WMO-No. 8, Table 5.1)."""
DEFAULT_CALM_MS: Final = 0.5
"""A speed below it is a calm [m/s] (Berkovic, 2018)."""
SECTOR_CHOICES: Final[tuple[int, ...]] = (8, 16, 36)
"""The numbers of direction sectors a rose may have."""
DEFAULT_SECTORS: Final = 16
BY_CHOICES: Final[tuple[str, ...]] = ("period", "year", "season", "month")
"""The tables of a result: the period, each year, each season, each month."""
SEASONS: Final[tuple[str, ...]] = ("DJF", "MAM", "JJA", "SON")
"""The meteorological seasons, each over all years: December to February..."""
_SEASON_OF_MONTH: Final = np.array([0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3, 0])
"""The index in :data:`SEASONS` of each calendar month, January first."""
DEFAULT_PERCENTILES: Final[tuple[float, ...]] = (
    10.0, 25.0, 50.0, 75.0, 90.0, 95.0, 99.0,
)  # fmt: skip
DEFAULT_THRESHOLDS_MS: Final[tuple[float, ...]] = (5.0, 10.0, 15.0, 20.0)
STANDARD_AIR_DENSITY_KGM3: Final = 1.225
"""The density of the air at standard sea level pressure and 15 °C (European Wind
Atlas, section 6.1)."""
GUST_FACTOR_MIN_SPEED_MS: Final = 4.0
"""The gust factor takes the strong wind cases, U > 4 m/s (WMO-No. 8, Ch. 5, Annex)."""

_HALF: Final = 0.5

_WMO_8 = (
    "WMO (2024). Guide to Instruments and Methods of Observation, WMO-No. 8, Volume I: "
    "Measurement of Meteorological Variables, 2024 edition. World Meteorological "
    "Organization, Geneva"
)
_WMO_8_URL = "https://library.wmo.int/idurl/4/68695"
_BEAUFORT = Source(
    citation=_WMO_8,
    locator="Chapter 5, Table 5.1, Wind speed equivalents: Beaufort forces 0 (calm, "
    "0-0.2 m/s) to 12 (hurricane, 32.7 m/s and over) at 10 m above open flat ground",
    url=_WMO_8_URL,
)
_GUSTS = Source(
    citation=_WMO_8,
    locator="Chapter 5, Annex, p. 220: the strong wind cases, U > 4 m/s; the ratios of "
    "the maximum gusts to the averages of the same period (10 min or 1 h) are the gust "
    "factors",
    url=_WMO_8_URL,
)
_EUROPEAN_WIND_ATLAS = Source(
    citation="Troen, I. and Lundtang Petersen, E. (1989). European Wind Atlas. Risø "
    "National Laboratory, Roskilde",
    locator="chapter 5, eq. (5.3) E = (1/2) rho <u^3>, the mean power density of the "
    "wind; section 6.1: the standard density 1.225 kg m^-3",
    url="https://backend.orbit.dtu.dk/ws/portalfiles/portal/112135732/"
    "European_Wind_Atlas.pdf",
)
_WMO_100 = Source(
    citation="WMO (2018). Guide to Climatological Practices, WMO-No. 100, 2018 "
    "edition. World Meteorological Organization, Geneva",
    locator="section 4.3: wind roses of the frequencies of direction sectors and "
    "speed classes; section 4.4.2: the resultant vector and the prevailing (modal) "
    "direction; section 4.5.1: the joint frequency of wind speed and direction",
    url="https://library.wmo.int/viewer/60113",
)
_BERKOVIC = Source(
    citation="Berkovic, S. (2018). Wind regimes and their relation to synoptic "
    "variables using self-organizing maps. Advances in Science and Research 15, 1-9",
    locator="section 2, eqs. (1) to (3): the mean wind vector MV, the mean speed Msp "
    "and the steadiness S = MV / Msp; weak winds, speed < 0.5 m/s, left out",
    url="https://doi.org/10.5194/asr-15-1-2018",
)
_HYNDMAN_FAN = Source(
    citation="Hyndman, R. J. and Fan, Y. (1996). Sample quantiles in statistical "
    "packages. The American Statistician 50(4), 361-365",
    locator="definition 7: p(k) = (k - 1) / (n - 1), linear interpolation between "
    "the order statistics",
    url="https://doi.org/10.1080/00031305.1996.10473566",
)
_DROPPO_NAPIER = Source(
    citation="Droppo, J. G. and Napier, B. A. (2008). Wind direction bias in "
    "generating wind roses and conducting sector-based air dispersion modeling. "
    "Journal of the Air and Waste Management Association 58(7), 913-918",
    locator="abstract: a bias of about +30 % for the sectors of north, south, east "
    "and west and of about -10 % for the others",
    url="https://doi.org/10.3155/1047-3289.58.7.913",
)
_RECORD_REASON: Final = (
    "a speed is below the highest wind gust on record, 113.2 m/s at Barrow Island, "
    "Australia, 10 April 1996 (WMO Archive of Weather and Climate Extremes)"
)
_BASE_SPEEDS: Final = (5.2, 6.1, 8.0, 10.4, 4.3, 7.7)
_BASE_GUSTS: Final = (8.1, 9.0, 12.7, 15.3, 6.0, 11.8)


# --- the inputs -----------------------------------------------------------------------


def _choice(option: str, value: object, allowed: Sequence[object]) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, str | int | np.integer)
        or value not in allowed
    ):
        listed = ", ".join(str(item) for item in allowed)
        raise InvalidParameterError(
            f"Option {option!r}: {value!r} is not one of: {listed}",
            details={
                "option": option,
                "reason": "not_allowed",
                "allowed": list(allowed),
                "value": str(value),
            },
            hint=f"Allowed values: {listed}.",
        )


def _number(option: str, value: float, *, minimum: float, exclusive: bool) -> float:
    """Return a finite number at least (above) ``minimum``."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = math.nan
    if isinstance(value, bool) or not math.isfinite(number):
        raise InvalidParameterError(
            f"Option {option!r}: must be a finite number, got {value!r}",
            details={"option": option, "reason": "wrong_type"},
        )
    if number < minimum or (exclusive and number == minimum):
        word = "above" if exclusive else "at least"
        raise InvalidParameterError(
            f"Option {option!r}: must be {word} {minimum:g}, got {number:g}",
            details={
                "option": option,
                "reason": "out_of_range",
                "value": str(number),
            },
        )
    return number


def _series(
    option: str, values: Sequence[float] | NDArray[Any], size: int
) -> NDArray[np.float64]:
    """Return one value per instant as ``float64``; ``NaN`` is missing."""
    try:
        array = np.asarray(values, dtype=np.float64)
    except (TypeError, ValueError):
        raise InvalidParameterError(
            f"Option {option!r}: must be a list of numbers",
            details={"option": option, "reason": "wrong_type"},
        ) from None
    if array.ndim != 1 or bool(np.isinf(array).any()):
        raise InvalidParameterError(
            f"Option {option!r}: must be a list of finite numbers or NaN",
            details={"option": option, "reason": "wrong_type"},
        )
    if array.size != size:
        raise InvalidParameterError(
            f"Option {option!r}: {array.size} values for {size} times",
            details={
                "option": option,
                "reason": "length_mismatch",
                "times": size,
                "values": int(array.size),
            },
        )
    return array


def _outside(
    option: str, values: NDArray[np.float64], low: float, high: float | None
) -> None:
    """Refuse a value below ``low`` or above ``high``; ``NaN`` is not checked."""
    bad = values < low
    if high is not None:
        bad |= values > high
    found = np.flatnonzero(bad)
    if found.size:
        index = int(found[0])
        span = f"from {low:g} to {high:g}" if high is not None else f"at least {low:g}"
        raise InvalidParameterError(
            f"Option {option!r}: item {index} ({values[index]:g}) is not {span}",
            details={
                "option": option,
                "reason": "out_of_range",
                "index": index,
                "value": float(values[index]),
            },
        )


def _times(times: Sequence[object] | NDArray[Any]) -> NDArray[np.datetime64]:
    try:
        array = np.asarray(times, dtype="datetime64[s]")
    except (TypeError, ValueError):
        raise InvalidParameterError(
            "Option 'times': must be a list of instants",
            details={"option": "times", "reason": "wrong_type"},
        ) from None
    if array.ndim != 1 or bool(np.isnat(array).any()):
        raise InvalidParameterError(
            "Option 'times': must be a list of instants without gaps",
            details={"option": "times", "reason": "wrong_type"},
        )
    return array


def _iso(instant: np.datetime64) -> str:
    """Return an instant as ISO 8601 in UTC: ``2024-07-01T13:00:00Z``."""
    return f"{instant.astype('datetime64[s]')}Z"


def calendar_years(times: NDArray[np.datetime64]) -> NDArray[np.int64]:
    """Return the calendar year (UTC) of each instant."""
    return times.astype("datetime64[Y]").astype(np.int64) + 1970


def calendar_months(times: NDArray[np.datetime64]) -> NDArray[np.int64]:
    """Return the calendar month (UTC), 1 to 12, of each instant."""
    return times.astype("datetime64[M]").astype(np.int64) % 12 + 1


class TableKey(NamedTuple):
    """Which observations a table holds: none of the keys for the period.

    Attributes
    ----------
    year : int or None
        The calendar year of a table of ``by`` ``year``.
    season : str or None
        ``DJF``, ``MAM``, ``JJA`` or ``SON`` of a table of ``by`` ``season``.
    month : int or None
        The calendar month, 1 to 12, of a table of ``by`` ``month``.
    """

    year: int | None = None
    season: str | None = None
    month: int | None = None

    def value(self) -> int | str | None:
        """Return the key that is set: the year, the season or the month."""
        for item in self:
            if item is not None:
                return item
        return None


def table_groups(
    times: NDArray[np.datetime64], by: str
) -> list[tuple[TableKey, NDArray[np.intp]]]:
    """Return the rows of each table: the period, years, seasons or months.

    Parameters
    ----------
    times : numpy.ndarray
        ``datetime64`` instants in UTC.
    by : {"period", "year", "season", "month"}
        One table of every row, one per calendar year, one per season (DJF, MAM,
        JJA, SON, each over all years) or one per calendar month over all years.

    Returns
    -------
    list of (TableKey, numpy.ndarray)
        Each table that has a row, in time or calendar order, with the indices of
        its rows.

    Raises
    ------
    InvalidParameterError
        If ``by`` is not one of :data:`BY_CHOICES`.
    """
    _choice("by", by, BY_CHOICES)
    if by == "period":
        return [(TableKey(), np.arange(times.size))]
    if by == "year":
        years = calendar_years(times)
        return [
            (TableKey(year=int(year)), np.flatnonzero(years == year))
            for year in np.unique(years)
        ]
    months = calendar_months(times)
    if by == "month":
        return [
            (TableKey(month=int(month)), np.flatnonzero(months == month))
            for month in np.unique(months)
        ]
    seasons = _SEASON_OF_MONTH[months - 1]
    return [
        (TableKey(season=SEASONS[int(season)]), np.flatnonzero(seasons == season))
        for season in np.unique(seasons)
    ]


def speed_classes(
    class_bounds_m_per_s: Sequence[float] | NDArray[Any], calm_m_per_s: float
) -> list[float]:
    """Return the lower bounds of the speed classes of a rose, from the calm threshold.

    A bound at or below the calm threshold is dropped and the threshold becomes the
    first bound, so every speed that is not a calm falls in a class: the Beaufort
    scale with calms below 0.5 m/s starts ``[0.5, 1.6, 3.4, ...]``.

    Parameters
    ----------
    class_bounds_m_per_s : array_like of float
        Lower bounds of the classes [m/s], at least 0 and strictly increasing; the
        last class is open.
    calm_m_per_s : float
        A speed below it is a calm [m/s], at least 0.

    Returns
    -------
    list of float
        The bounds of the classes.

    Raises
    ------
    InvalidParameterError
        If a bound is missing, negative or not above the one before it, or
        ``calm_m_per_s`` is not a number of at least 0.

    Examples
    --------
    >>> speed_classes(BEAUFORT_BOUNDS_MS, 0.5)[:4]
    [0.5, 1.6, 3.4, 5.5]
    >>> speed_classes([0.0, 2.0, 4.0], 0.0)
    [0.0, 2.0, 4.0]
    """
    calm = _number("calm_m_per_s", calm_m_per_s, minimum=0.0, exclusive=False)
    bounds = check_bounds("class_bounds_m_per_s", class_bounds_m_per_s)
    return [calm, *(float(bound) for bound in bounds if bound > calm)]


def _period(
    times: NDArray[np.datetime64], speeds: NDArray[np.float64]
) -> tuple[int, int, str, str]:
    """Return the first and last year and instant with a speed.

    Raises
    ------
    CalculationError
        If no instant has a speed.
    """
    known = np.flatnonzero(~np.isnan(speeds))
    if not known.size:
        raise CalculationError(
            f"All {speeds.size} speeds of the series are missing; nothing to analyse",
            details={"reason": "no_values", "n_values": int(speeds.size)},
            hint="Check the columns: the speed holds no numbers.",
        )
    first, last = times[known[0]], times[known[-1]]
    years = calendar_years(np.array([first, last]))
    return int(years[0]), int(years[1]), _iso(first), _iso(last)


# --- the rose -------------------------------------------------------------------------


@dataclass
class RoseTable(JsonResultMixin):
    """The rose of one table: the observations by direction sector and speed class.

    Attributes
    ----------
    year, season, month : int, str or None
        The key of the table (:class:`TableKey`); all ``None`` for the period.
    total : int
        Observations counted, calms and variable winds included.
    missing : int
        Observations without a speed, or above the calm threshold with neither a
        direction nor the word that it varied.
    calm_count : int
        Calms: speeds below the threshold, whatever their direction.
    calm_share : float
        ``calm_count`` over ``total``.
    variable_count : int
        Variable winds: speeds at or above the threshold without one direction. They
        are in no sector and no class.
    variable_share : float
        ``variable_count`` over ``total``.
    counts : list of list of int
        Observations per sector (rows, the first centred on north) and speed class
        (columns), calms and variable winds left out.
    shares : list of list of float
        ``counts`` over ``total``.
    sector_counts, class_counts : list of int
        The sums of ``counts`` per sector and per class.
    sector_shares, class_shares : list of float
        Those sums over ``total``.
    prevailing_sector : int or None
        The sector with the most observations, the first of a tie; ``None`` when
        no observation has a direction.
    prevailing_direction_deg : float or None
        The centre of the prevailing sector [degrees].
    """

    year: int | None
    season: str | None
    month: int | None
    total: int
    missing: int
    calm_count: int
    calm_share: float
    variable_count: int
    variable_share: float
    counts: list[list[int]]
    shares: list[list[float]]
    sector_counts: list[int]
    sector_shares: list[float]
    class_counts: list[int]
    class_shares: list[float]
    prevailing_sector: int | None
    prevailing_direction_deg: float | None


@dataclass
class WindRose(JsonResultMixin):
    """The wind rose of a series, per table (``wind rose``).

    Attributes
    ----------
    by : str
        ``period``, ``year``, ``season`` or ``month``: what a table holds.
    first_year, last_year : int
        The calendar years (UTC) of the first and last observation with a speed.
    first_time, last_time : str
        Those observations' instants (ISO 8601, UTC).
    sectors : int
        The number of direction sectors.
    sector_width_deg : float
        Their width [degrees].
    sector_centres_deg : list of float
        The centre of each sector, the first north [degrees, where the wind blows
        from].
    sector_edges_deg : list of list of float
        The anticlockwise (included) and clockwise (excluded) edge of each sector.
    calm_m_per_s : float
        A speed below it is a calm [m/s].
    class_bounds_m_per_s : list of float
        The lower bound of each speed class [m/s], the first the calm threshold; the
        last class is open.
    tables : list of RoseTable
        One rose per table with an observation counted, a calm, a direction or a
        variable wind, in time or calendar order.
    tables_left_out : list of int or str
        The keys of the tables whose every observation is missing.
    """

    by: str
    first_year: int
    last_year: int
    first_time: str
    last_time: str
    sectors: int
    sector_width_deg: float
    sector_centres_deg: list[float]
    sector_edges_deg: list[list[float]]
    calm_m_per_s: float
    class_bounds_m_per_s: list[float]
    tables: list[RoseTable]
    tables_left_out: list[int | str]


def wind_rose(
    times: NDArray[np.datetime64] | Sequence[object],
    speeds_m_per_s: NDArray[np.float64] | Sequence[float],
    directions_deg: NDArray[np.float64] | Sequence[float],
    *,
    sectors: int = DEFAULT_SECTORS,
    class_bounds_m_per_s: Sequence[float] | NDArray[Any] = BEAUFORT_BOUNDS_MS,
    calm_m_per_s: float = DEFAULT_CALM_MS,
    by: str = "period",
    direction_variable: NDArray[np.float64] | Sequence[float] | None = None,
) -> WindRose:
    """Count the observations of each table by direction sector and speed class.

    Each table is :func:`statystyk.rose` of its observations: sector 0 centred on north,
    each sector half-open ``[c - w/2, c + w/2)`` and 360 north; the classes of
    :func:`speed_classes`, half-open, the last open; a speed below ``calm_m_per_s`` is a
    calm whatever its direction, and one at or above it whose direction varied
    (``direction_variable``) is counted apart like the calms. An observation without a
    speed, or above the calm threshold with neither, is missing.

    Parameters
    ----------
    times : array_like of datetime64
        The instants of the observations, UTC.
    speeds_m_per_s : array_like of float
        The mean speed of each [m/s], at least 0; ``NaN`` is missing.
    directions_deg : array_like of float
        The direction the wind blows from [degrees clockwise from north, 0 to 360];
        ``NaN`` is missing.
    sectors : {8, 16, 36}, optional
        The number of direction sectors, by default 16.
    class_bounds_m_per_s : array_like of float, optional
        The lower bounds of the speed classes [m/s], by default the Beaufort scale
        (:data:`BEAUFORT_BOUNDS_MS`).
    calm_m_per_s : float, optional
        The calm threshold [m/s], by default 0.5.
    by : {"period", "year", "season", "month"}, optional
        The tables (:func:`table_groups`), by default one of the whole period.
    direction_variable : array_like of float, optional
        1 where the wind had no one direction, else 0; ``NaN`` is not known. The
        direction beside a 1 is not read.

    Returns
    -------
    WindRose
        The sectors and classes, and the counts and shares of each table.

    Raises
    ------
    InvalidParameterError
        If an option is refused, the lists differ in length, a speed is negative or
        a direction lies outside 0 to 360.
    CalculationError
        If no observation has a speed, or every table's observations are missing.
    """
    _choice("sectors", sectors, SECTOR_CHOICES)
    stamps = _times(times)
    speeds = _series("speeds_m_per_s", speeds_m_per_s, stamps.size)
    directions = _series("directions_deg", directions_deg, stamps.size)
    _outside("speeds_m_per_s", speeds, 0.0, None)
    _outside("directions_deg", directions, 0.0, 360.0)
    classes = speed_classes(class_bounds_m_per_s, calm_m_per_s)
    varied, directions = _varied(direction_variable, speeds, directions, classes[0])
    groups = table_groups(stamps, by)
    first_year, last_year, first_time, last_time = _period(stamps, speeds)
    tables: list[RoseTable] = []
    left_out: list[int | str] = []
    found = None
    for key, rows in groups:
        try:
            found = rose(
                directions[rows],
                speeds[rows],
                sectors=int(sectors),
                bounds=classes,
                calm=classes[0],
            )
        except CalculationError:
            if not varied[rows].any():
                left_out.append(_key_value(key))
                continue
            # variable winds alone: a rose of zeros, from one calm taken out again
            one_calm = rose([0.0], [0.0], sectors=int(sectors), bounds=classes, calm=1)
            found = replace(
                one_calm, calm_count=0, total=0, missing=int(speeds[rows].size)
            )
        variable = int(varied[rows].sum())
        total = found.total + variable
        tables.append(
            RoseTable(
                year=key.year,
                season=key.season,
                month=key.month,
                total=total,
                missing=found.missing - variable,
                calm_count=found.calm_count,
                calm_share=found.calm_count / total,
                variable_count=variable,
                variable_share=variable / total,
                counts=found.counts,
                shares=[_shares(counts, total) for counts in found.counts],
                sector_counts=found.sector_counts,
                sector_shares=_shares(found.sector_counts, total),
                class_counts=found.class_counts,
                class_shares=_shares(found.class_counts, total),
                prevailing_sector=found.prevailing_sector,
                prevailing_direction_deg=found.prevailing_direction,
            )
        )
    if found is None:
        raise _all_missing(by)
    return WindRose(
        by=by,
        first_year=first_year,
        last_year=last_year,
        first_time=first_time,
        last_time=last_time,
        sectors=found.sectors,
        sector_width_deg=found.sector_width,
        sector_centres_deg=found.sector_centres,
        sector_edges_deg=found.sector_edges,
        calm_m_per_s=classes[0],
        class_bounds_m_per_s=classes,
        tables=tables,
        tables_left_out=left_out,
    )


def _shares(counts: Sequence[int], total: int) -> list[float]:
    return [count / total for count in counts]


def _varied(
    direction_variable: NDArray[np.float64] | Sequence[float] | None,
    speeds: NDArray[np.float64],
    directions: NDArray[np.float64],
    calm: float,
) -> tuple[NDArray[np.bool_], NDArray[np.float64]]:
    """Return the variable winds, no calms, and the directions without theirs."""
    if direction_variable is None:
        return np.zeros(speeds.size, dtype=bool), directions
    said = _series("direction_variable", direction_variable, speeds.size)
    neither = np.flatnonzero(~np.isnan(said) & (said != 0.0) & (said != 1.0))
    if neither.size:
        index = int(neither[0])
        raise InvalidParameterError(
            f"Option 'direction_variable': item {index} ({said[index]:g}) is neither "
            "0 nor 1",
            details={
                "option": "direction_variable",
                "reason": "out_of_range",
                "index": index,
                "value": float(said[index]),
            },
        )
    varies = said == 1.0
    return varies & (speeds >= calm), np.where(varies, np.nan, directions)


def _key_value(key: TableKey) -> int | str:
    value = key.value()
    return "period" if value is None else value


def _all_missing(by: str) -> CalculationError:
    return CalculationError(
        "Every observation of every table is missing; nothing to count",
        details={"reason": "no_values", "by": by},
        hint="Check the columns: the speeds or the directions hold no numbers.",
    )


# --- directions in tens of degrees ----------------------------------------------------


class TensOfDegrees(NamedTuple):
    """The tables whose directions, in tens of degrees, fill the sectors unevenly.

    Attributes
    ----------
    tables : list of int or str
        The keys of the tables.
    most, fewest : int
        The largest and the smallest number of the directions 10, 20, ..., 360 in one
        sector.
    """

    tables: list[int | str]
    most: int
    fewest: int


def tens_of_degrees(
    times: NDArray[np.datetime64],
    speeds_m_per_s: NDArray[np.float64],
    directions_deg: NDArray[np.float64],
    *,
    sectors: int,
    calm_m_per_s: float,
    by: str,
) -> TensOfDegrees | None:
    """Find the tables whose every direction is a multiple of ten degrees.

    Such directions fill sectors whose width is no multiple of ten degrees unevenly:
    of 16 sectors those on north, east, south and west hold three of them, the others
    two (Droppo and Napier, 2008; Statystyk's :func:`statystyk.tens_in_sectors`). No
    count is corrected for it.

    Parameters
    ----------
    times, speeds_m_per_s, directions_deg : numpy.ndarray
        The series, as :func:`wind_rose` takes it.
    sectors : int
        The number of direction sectors.
    calm_m_per_s : float
        The calm threshold: the directions of the calms are not looked at.
    by : str
        The tables (:func:`table_groups`).

    Returns
    -------
    TensOfDegrees or None
        The tables, ``None`` without one or when each sector holds as many tens.
    """
    counted = speeds_m_per_s >= calm_m_per_s
    tables: list[int | str] = []
    for key, rows in table_groups(times, by):
        held = tens_in_sectors(directions_deg[rows[counted[rows]]], sectors)
        if held is not None:
            tables.append(_key_value(key))
            most, fewest = held
    return TensOfDegrees(tables, most, fewest) if tables else None


# --- the power density and the gust factor (Tier A) ----------------------------------

_EXACT_IN_BINARY: Final = Tolerance(
    abs=1e-300,
    reason="powers of 2 multiply exactly in binary down to the smallest normal float, "
    "2.2e-308; a result below it keeps fewer digits",
)


def _finite_ratios(x: Values) -> bool:
    speeds, gusts = x.array("speeds_m_per_s"), x.array("gusts_m_per_s")
    if speeds.shape != gusts.shape:
        return True  # the constraint same_length refuses them
    with np.errstate(over="ignore", divide="ignore"):
        ratios = gusts / speeds
        return bool(np.isfinite(ratios).all()) and math.isfinite(float(np.mean(ratios)))


def _power_density(x: Values) -> dict[str, float]:
    speeds = x.array("speeds_m_per_s")
    density = x.real("air_density_kg_per_m3")
    return {"power_density_w_per_m2": _HALF * density * float(np.mean(speeds**3))}


def _exact_power_density(speeds: Sequence[float], density: float) -> float:
    cubes = sum((Fraction(v) ** 3 for v in speeds), Fraction(0))
    return float(Fraction(density) * cubes / (2 * len(speeds)))


def _power_density_oracle(run: Callable[..., Values]) -> None:
    rng = np.random.default_rng(20261207)
    samples: list[tuple[list[float], float]] = [
        (list(_BASE_SPEEDS), STANDARD_AIR_DENSITY_KGM3),
        ([0.0, 0.0, 0.1], 1.2),
        ([113.2], 1.5),
    ]
    for size in (1, 7, 100, 10_000):
        drawn = np.round(rng.weibull(2.0, size) * 7.0, 1)
        samples.append((drawn.tolist(), float(rng.uniform(0.9, 1.4))))
    for speeds, density in samples:
        out = run(speeds_m_per_s=speeds, air_density_kg_per_m3=density)
        assert_within(
            out.real("power_density_w_per_m2"),
            _exact_power_density(speeds, density),
            rel=1e-13,
            reason="each cube rounded twice and NumPy's pairwise sum of 10,000 of "
            "them, against the cubes summed exactly in fractions: a few ulps per "
            "level of the sum",
        )


WIND_POWER_DENSITY: Final = FormulaSpec(
    name="wind_power_density",
    title="The mean power density of the wind",
    function="meteorolog.wind.wind_power_density",
    family="statistic",
    equation="E = (1/2) rho (1/n) sum v_i^3",
    latex=r"E = \frac{1}{2}\,\rho\,\frac{1}{n}\sum_{i=1}^{n} v_i^3",
    variables=(
        Variable(
            name="speeds_m_per_s",
            symbol="v_i",
            unit="m/s",
            kind="real_array",
            description="Wind speeds, calms included, in any order.",
            physical=Range(low=0.0, test_high=113.2, test_reason=_RECORD_REASON),
            applicability="unstated",
            typical=Range(low=0.0, high=32.7, source=_BEAUFORT),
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
            name="power_density_w_per_m2",
            unit="W/m²",
            symbol="E",
            description="The mean power density of the wind.",
            physical=Range(low=0.0),
        ),
    ),
    sources=(_EUROPEAN_WIND_ATLAS,),
    properties=Properties(
        units="homogeneous",
        monotonic={"air_density_kg_per_m3": 1},
        scalings=(
            Scaling(
                name="speeds_in_another_unit",
                inputs={"speeds_m_per_s": 1.0},
                outputs={"power_density_w_per_m2": 3.0},
                tolerance=Tolerance(
                    abs=1e-300,
                    rel=1e-13,
                    reason="the platform's power function rounds v^3 and (2v)^3 on "
                    "their own, each within an ulp, and the sums of the cubes round "
                    "a few ulps per level of NumPy's pairwise sum; a result below the "
                    "smallest normal float, 2.2e-308, keeps fewer digits",
                ),
            ),
            Scaling(
                name="density_in_another_unit",
                inputs={"air_density_kg_per_m3": 1.0},
                outputs={"power_density_w_per_m2": 1.0},
                tolerance=_EXACT_IN_BINARY,
            ),
        ),
        symmetries=(
            Symmetry(
                name="speeds_in_another_order",
                text="the speeds in reverse order give the same power density",
                inputs=lambda x: {
                    "speeds_m_per_s": x.array("speeds_m_per_s")[::-1].copy(),
                    "air_density_kg_per_m3": x.real("air_density_kg_per_m3"),
                },
                outputs=lambda out: {
                    "power_density_w_per_m2": out.real("power_density_w_per_m2")
                },
                tolerance=Tolerance(
                    abs=1e-300,
                    rel=1e-13,
                    reason="the same cubes summed in another order: a few ulps per "
                    "level of NumPy's pairwise sum, and of 1e-300 for cubes below the "
                    "smallest normal float",
                ),
            ),
        ),
        limits=(
            Limit(
                name="steady_wind",
                text="a steady wind of 10 m/s in air of 1.225 kg/m³ carries (1/2) "
                "1.225 1000 = 612.5 W/m²",
                inputs={
                    "speeds_m_per_s": [10.0, 10.0, 10.0],
                    "air_density_kg_per_m3": 1.225,
                },
                expected={"power_density_w_per_m2": 612.5},
                tolerance=Tolerance(
                    rel=1e-15, reason="one rounding of rho, exact cubes and halving"
                ),
            ),
            Limit(
                name="calm",
                text="calm air carries no power",
                inputs={"speeds_m_per_s": [0.0, 0.0], "air_density_kg_per_m3": 1.225},
                expected={"power_density_w_per_m2": 0.0},
                tolerance=Tolerance(abs=0.0, reason="cubes of 0 are exactly 0"),
            ),
            Limit(
                name="exact_sums",
                text="E equals eq. (5.3) with the cubes summed exactly in fractions, "
                "on the typical speeds, calms, the record gust and seeded samples of "
                "up to 10,000 speeds",
                check=_power_density_oracle,
            ),
        ),
    ),
    validation="none: a moment of the observed speeds; the European Wind Atlas maps "
    "it from the stations' records",
    formula_version=1,
    status="oracle only",
    conventions=(
        "the mean of the cubes of the speeds as observed, calms (0) included, each "
        "observation of equal weight",
        "the air density is the caller's; 1.225 kg/m³, the standard density of the "
        "European Wind Atlas, is wind speed's default",
    ),
    assumptions=(
        "the observations are of equal duration: a regular series, so the mean over "
        "observations is the mean over time",
    ),
    traps={
        "gap_propagation": "type case speeds_m_per_s-nan: a gap is refused, the caller "
        "leaves missing speeds out",
        "many_small_terms": "limit exact_sums: 10,000 cubes against their exact sum "
        "in fractions",
    },
    oracles=(
        Oracle(
            kind="exact",
            description="eq. (5.3) with the cubes summed exactly in Python's fractions",
            test="tests/unit/test_formulas_wind.py (limit exact_sums)",
        ),
    ),
    base={"speeds_m_per_s": list(_BASE_SPEEDS), "air_density_kg_per_m3": 1.225},
)


def wind_power_density(
    speeds_m_per_s: NDArray[np.float64] | Sequence[float], air_density_kg_per_m3: float
) -> float:
    """Return the mean power density of wind speeds, spec wind_power_density.

    Half the density of the air times the mean of the cubes of the speeds: the
    kinetic energy that crosses a unit area per unit time, averaged over the
    observations. The second input is the density of the air in kilograms per
    cubic metre.

    Parameters
    ----------
    speeds_m_per_s : array_like of float
        Wind speeds [m/s], calms included, no gap.

    Returns
    -------
    float
        The mean power density [W/m²].

    Raises
    ------
    InvalidParameterError
        If an input is refused by the spec: no speed, a negative or missing speed,
        or a density that is not above zero.
    """
    x = checked_inputs(
        WIND_POWER_DENSITY,
        speeds_m_per_s=speeds_m_per_s,
        air_density_kg_per_m3=air_density_kg_per_m3,
    )
    out = checked_outputs(WIND_POWER_DENSITY, _power_density(x))
    return out.real("power_density_w_per_m2")


def _gust_factor(x: Values) -> dict[str, float]:
    ratios = x.array("gusts_m_per_s") / x.array("speeds_m_per_s")
    return {"gust_factor": float(np.mean(ratios))}


def _exact_gust_factor(speeds: Sequence[float], gusts: Sequence[float]) -> float:
    ratios = sum(
        (Fraction(g) / Fraction(u) for u, g in zip(speeds, gusts, strict=True)),
        Fraction(0),
    )
    return float(ratios / len(speeds))


def _gust_factor_oracle(run: Callable[..., Values]) -> None:
    rng = np.random.default_rng(20261207)
    samples: list[tuple[list[float], list[float]]] = [
        (list(_BASE_SPEEDS), list(_BASE_GUSTS)),
        ([4.1], [4.1]),
        ([113.2, 5.0], [113.2, 0.0]),
    ]
    for size in (2, 30, 1000, 10_000):
        drawn = np.round(rng.uniform(4.1, 25.0, size), 1)
        drawn_gusts = np.round(drawn * rng.uniform(1.1, 2.2, size), 1)
        samples.append((drawn.tolist(), drawn_gusts.tolist()))
    for speeds, gusts in samples:
        out = run(speeds_m_per_s=speeds, gusts_m_per_s=gusts)
        assert_within(
            out.real("gust_factor"),
            _exact_gust_factor(speeds, gusts),
            rel=1e-13,
            reason="each ratio rounded once and NumPy's pairwise sum of 10,000 of "
            "them, against the ratios summed exactly in fractions",
        )


GUST_FACTOR: Final = FormulaSpec(
    name="gust_factor",
    title="The mean gust factor of a wind series",
    function="meteorolog.wind.gust_factor",
    family="statistic",
    equation="G = (1/n) sum g_i / u_i",
    latex=r"G = \frac{1}{n}\sum_{i=1}^{n} \frac{g_i}{u_i}",
    variables=(
        Variable(
            name="speeds_m_per_s",
            symbol="u_i",
            unit="m/s",
            kind="real_array",
            description="The mean speed of each interval, in the order of the gusts.",
            physical=Range(
                low=0.0,
                low_inclusive=False,
                test_high=113.2,
                test_reason=_RECORD_REASON,
            ),
            applicability="unstated",
            typical=Range(low=4.0, high=32.7, source=_GUSTS),
        ),
        Variable(
            name="gusts_m_per_s",
            symbol="g_i",
            unit="m/s",
            kind="real_array",
            description="The largest gust of each interval.",
            physical=Range(low=0.0, test_high=113.2, test_reason=_RECORD_REASON),
            applicability="unstated",
            typical=Range(low=4.0, high=32.7, source=_BEAUFORT),
        ),
    ),
    outputs=(
        Output(
            name="gust_factor",
            unit="-",
            symbol="G",
            description="The mean ratio of the gusts to the mean speeds.",
            physical=Range(low=0.0),
        ),
    ),
    sources=(_GUSTS,),
    constraints=(
        Constraint(
            name="same_length",
            cls="physical",
            check=lambda x: (
                x.array("speeds_m_per_s").shape == x.array("gusts_m_per_s").shape
            ),
            text="one gust per mean speed",
            source=_GUSTS,
            satisfied={"gusts_m_per_s": list(_BASE_GUSTS)},
            violated={"gusts_m_per_s": list(_BASE_GUSTS[:-1])},
        ),
        Constraint(
            name="finite_ratios",
            cls="precondition",
            check=_finite_ratios,
            text="every gust over its mean speed, and their mean, is a finite number: "
            "no mean speed vanishingly small beside its gust",
            source=_GUSTS,
            satisfied={"speeds_m_per_s": list(_BASE_SPEEDS)},
            violated={"speeds_m_per_s": [5e-324, *_BASE_SPEEDS[1:]]},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="speeds_in_another_unit",
                inputs={"speeds_m_per_s": 1.0, "gusts_m_per_s": 1.0},
                outputs={"gust_factor": 0.0},
                tolerance=_EXACT_IN_BINARY,
            ),
            Scaling(
                name="gusts_doubled",
                inputs={"gusts_m_per_s": 1.0},
                outputs={"gust_factor": 1.0},
                tolerance=_EXACT_IN_BINARY,
            ),
        ),
        symmetries=(
            Symmetry(
                name="pairs_in_another_order",
                text="the pairs in reverse order give the same gust factor",
                inputs=lambda x: {
                    "speeds_m_per_s": x.array("speeds_m_per_s")[::-1].copy(),
                    "gusts_m_per_s": x.array("gusts_m_per_s")[::-1].copy(),
                },
                outputs=lambda out: {"gust_factor": out.real("gust_factor")},
                tolerance=Tolerance(
                    abs=1e-300,
                    rel=1e-13,
                    reason="the same ratios summed in another order: a few ulps per "
                    "level of NumPy's pairwise sum, and of 1e-300 for ratios below the "
                    "smallest normal float",
                ),
            ),
        ),
        limits=(
            Limit(
                name="steady_wind",
                text="gusts equal to the mean speeds give a gust factor of 1",
                inputs={
                    "speeds_m_per_s": [5.0, 7.5, 9.1],
                    "gusts_m_per_s": [5.0, 7.5, 9.1],
                },
                expected={"gust_factor": 1.0},
                tolerance=Tolerance(abs=0.0, reason="x / x is exactly 1"),
            ),
            Limit(
                name="exact_sums",
                text="G equals the mean of the ratios summed exactly in fractions, on "
                "the typical pairs, a single pair, a gust of 0 and seeded samples of "
                "up to 10,000 pairs",
                check=_gust_factor_oracle,
            ),
        ),
    ),
    validation="none: a description of the observed gustiness; WMO-No. 8 derives the "
    "roughness of the terrain from it",
    formula_version=1,
    status="oracle only",
    conventions=(
        "the pairs as given: the caller takes the strong wind cases, mean speeds "
        "above 4 m/s by default (WMO-No. 8, Chapter 5, Annex), with both values",
        "each pair of equal weight; a gust below its mean speed, which no instrument "
        "should give, lowers the factor: wind speed leaves such pairs out "
        "(gust_statistics)",
    ),
    assumptions=(
        "the gust and the mean speed of a pair belong to the same interval (10 min "
        "or 1 h)",
    ),
    traps={
        "singular_at_bound": "range cases of speeds_m_per_s at 0: a mean speed of 0 is "
        "refused, its ratio has no value",
        "gap_propagation": "type case speeds_m_per_s-nan: a gap is refused, the caller "
        "leaves incomplete pairs out",
        "many_small_terms": "limit exact_sums: 10,000 ratios against their exact sum "
        "in fractions",
    },
    oracles=(
        Oracle(
            kind="exact",
            description="the mean of the ratios summed exactly in Python's fractions",
            test="tests/unit/test_formulas_wind.py (limit exact_sums)",
        ),
    ),
    base={"speeds_m_per_s": list(_BASE_SPEEDS), "gusts_m_per_s": list(_BASE_GUSTS)},
)


def gust_factor(
    speeds_m_per_s: NDArray[np.float64] | Sequence[float],
    gusts_m_per_s: NDArray[np.float64] | Sequence[float],
) -> float:
    """Return the mean ratio of the gusts to the mean speeds, spec gust_factor.

    Each interval's largest gust over its mean speed, averaged over the pairs given:
    the gustiness of the wind, which the caller measures over the strong wind cases.

    Parameters
    ----------
    speeds_m_per_s : array_like of float
        The mean speed of each interval [m/s], above zero.
    gusts_m_per_s : array_like of float
        The largest gust of each interval [m/s].

    Returns
    -------
    float
        The mean gust factor.

    Raises
    ------
    InvalidParameterError
        If the pairs are refused by the spec: none, a gap, a mean speed that is not
        above zero, a negative gust or lists of different lengths.
    """
    x = checked_inputs(
        GUST_FACTOR, speeds_m_per_s=speeds_m_per_s, gusts_m_per_s=gusts_m_per_s
    )
    out = checked_outputs(GUST_FACTOR, _gust_factor(x))
    return out.real("gust_factor")


SPECS: Final[tuple[FormulaSpec, ...]] = (WIND_POWER_DENSITY, GUST_FACTOR)
"""The Tier A formulas of the module (Nogat CMP-2.1)."""


# --- the speed ------------------------------------------------------------------------


@dataclass
class SpeedWeibull(JsonResultMixin):
    """The Weibull distribution fitted to the speeds above zero of a table.

    Attributes
    ----------
    shape_k : float
        The shape parameter.
    scale_c_m_per_s : float
        The scale parameter [m/s].
    count : int
        The speeds above zero it was fitted to.
    zero_count : int
        The speeds of zero left out of the fit. ``mean_m_per_s`` and
        ``power_density_w_per_m2`` are those of the wind when it blows; times
        ``count / (count + zero_count)`` they stand for every observation.
    mean_m_per_s : float
        The distribution's mean speed, ``c Γ(1 + 1/k)`` [m/s].
    power_density_w_per_m2 : float
        Its mean power density, ``ρ c³ Γ(1 + 3/k) / 2`` [W/m²].
    """

    shape_k: float
    scale_c_m_per_s: float
    count: int
    zero_count: int
    mean_m_per_s: float
    power_density_w_per_m2: float


@dataclass
class SpeedTable(JsonResultMixin):
    """The speed statistics of one table.

    Attributes
    ----------
    year, season, month : int, str or None
        The key of the table (:class:`TableKey`); all ``None`` for the period.
    count : int
        Observations with a speed, calms included.
    missing : int
        Observations without one.
    mean_m_per_s : float
        The mean speed [m/s].
    std_m_per_s : float or None
        The sample standard deviation (n - 1) [m/s]; ``None`` for one speed.
    min_m_per_s, max_m_per_s : float
        The lowest and the highest speed [m/s].
    max_time : str
        The first instant of the highest speed (ISO 8601, UTC).
    percentiles_m_per_s : list of float
        The speed at each of the result's ``percentiles`` [m/s].
    threshold_shares : list of float
        The share of the speeds at or above each of the result's ``thresholds_m_per_s``.
    power_density_w_per_m2 : float
        The mean power density of the speeds, ``ρ mean(v³) / 2`` [W/m²].
    weibull : SpeedWeibull or None
        The Weibull fit; ``None`` with fewer than two different speeds above zero.
    gust_count : int or None
        Observations with a gust; ``None`` without a gust series.
    gust_max_m_per_s : float or None
        The highest gust [m/s].
    gust_max_time : str or None
        Its first instant (ISO 8601, UTC).
    gust_factor : float or None
        The mean gust factor of the pairs whose mean speed is above the result's
        ``gust_factor_min_speed_m_per_s`` and whose gust is not below it; ``None``
        without such a pair.
    gust_factor_pairs : int or None
        Those pairs.
    gust_below_mean : int or None
        The pairs above ``gust_factor_min_speed_m_per_s`` left out because their gust is
        below their mean speed; ``None`` without a gust series.
    """

    year: int | None
    season: str | None
    month: int | None
    count: int
    missing: int
    mean_m_per_s: float
    std_m_per_s: float | None
    min_m_per_s: float
    max_m_per_s: float
    max_time: str
    percentiles_m_per_s: list[float]
    threshold_shares: list[float]
    power_density_w_per_m2: float
    weibull: SpeedWeibull | None
    gust_count: int | None
    gust_max_m_per_s: float | None
    gust_max_time: str | None
    gust_factor: float | None
    gust_factor_pairs: int | None
    gust_below_mean: int | None


@dataclass
class WindSpeed(JsonResultMixin):
    """The speed statistics of a series, per table (``wind speed``).

    Attributes
    ----------
    by : str
        ``period``, ``year``, ``season`` or ``month``: what a table holds.
    first_year, last_year : int
        The calendar years (UTC) of the first and last observation with a speed.
    first_time, last_time : str
        Those observations' instants (ISO 8601, UTC).
    percentiles : list of float
        The percentiles of each table's ``percentiles_m_per_s`` [%].
    thresholds_m_per_s : list of float
        The thresholds of each table's ``threshold_shares`` [m/s].
    air_density_kg_per_m3 : float
        The density of the air of the power densities [kg/m³].
    gust_factor_min_speed_m_per_s : float
        The gust factor takes the pairs whose mean speed is above it [m/s].
    tables : list of SpeedTable
        One per table with a speed, in time or calendar order.
    tables_left_out : list of int or str
        The keys of the tables without a speed.
    """

    by: str
    first_year: int
    last_year: int
    first_time: str
    last_time: str
    percentiles: list[float]
    thresholds_m_per_s: list[float]
    air_density_kg_per_m3: float
    gust_factor_min_speed_m_per_s: float
    tables: list[SpeedTable]
    tables_left_out: list[int | str]


def step_minutes(times: NDArray[np.datetime64]) -> float | None:
    """Return the median step of a series [min], ``None`` for fewer than two instants.

    Parameters
    ----------
    times : numpy.ndarray
        The instants (UTC, ``datetime64``), strictly increasing.

    Returns
    -------
    float or None
        The median of the differences between neighbours, which gaps do not move.
    """
    if times.size < 2:
        return None
    steps = np.diff(times.astype("datetime64[s]")).astype(np.float64)
    return float(np.median(steps)) / 60.0


class ChangedStep(NamedTuple):
    """The tables that hold observations of different steps.

    Attributes
    ----------
    tables : list of int or str
        The keys of the tables.
    shortest, longest : float
        The shortest and the longest median step of a month of theirs [min].
    first_change : str
        The first month whose step is another than that of the month before,
        ``YYYY-MM``.
    """

    tables: list[int | str]
    shortest: float
    longest: float
    first_change: str


_STEP_RATIO: Final = 1.5
"""Two months differ in their step from this ratio on: clocks jitter, steps double."""
_MONTH_STEPS: Final = 10
"""The steps between neighbours that show the step of a month."""


def changed_step(
    times: NDArray[np.datetime64], speeds_m_per_s: NDArray[np.float64], by: str
) -> ChangedStep | None:
    """Find the tables whose months have different steps, hourly and then 10 minutes.

    A table counts observations, so the months of the shorter step weigh more in it. The
    step of a calendar month is the median distance between its neighbouring
    observations with a speed, which gaps do not move; a month with fewer than 10 such
    pairs has none.

    Parameters
    ----------
    times, speeds_m_per_s : numpy.ndarray
        The series, as :func:`wind_speed` takes it.
    by : str
        The tables (:func:`table_groups`).

    Returns
    -------
    ChangedStep or None
        The tables, ``None`` without one.
    """
    known = times[~np.isnan(speeds_m_per_s)]
    months = known.astype("datetime64[M]")
    inside = months[1:] == months[:-1]
    steps = np.diff(known.astype("datetime64[s]")).astype(np.float64)[inside] / 60.0
    names, starts, counts = np.unique(
        months[1:][inside], return_index=True, return_counts=True
    )
    enough = counts >= _MONTH_STEPS
    names = names[enough]
    medians = np.array(
        [
            np.median(steps[start : start + count])
            for start, count in zip(starts[enough], counts[enough], strict=True)
        ]
    )
    tables: list[int | str] = []
    held = np.zeros(names.size, dtype=bool)
    for key, rows in table_groups(known, by):
        mine = np.isin(names, months[rows])
        if mine.any() and medians[mine].max() >= _STEP_RATIO * medians[mine].min():
            tables.append(_key_value(key))
            held |= mine
    if not tables:
        return None
    found, of = medians[held], names[held]
    ratio = found[1:] / found[:-1]
    change = np.flatnonzero((ratio >= _STEP_RATIO) | (ratio <= 1.0 / _STEP_RATIO))
    first = int(change[0]) + 1 if change.size else int(np.argmax(found != found[0]))
    return ChangedStep(tables, float(found.min()), float(found.max()), str(of[first]))


def _weibull(speeds: NDArray[np.float64], density: float) -> SpeedWeibull | None:
    """Fit the speeds above zero; ``None`` with fewer than two different ones."""
    positive = speeds[speeds > 0.0]
    if positive.size < 2 or float(positive.min()) == float(positive.max()):
        return None
    try:
        fit = weibull_maximum_likelihood(positive)
        moments = weibull_moments(fit.shape_k, fit.scale_c_m_per_s, density)
    except InvalidParameterError:
        return None
    return SpeedWeibull(
        shape_k=fit.shape_k,
        scale_c_m_per_s=fit.scale_c_m_per_s,
        count=fit.count,
        zero_count=int(speeds.size - positive.size),
        mean_m_per_s=moments.mean_m_per_s,
        power_density_w_per_m2=moments.power_density_w_per_m2,
    )


def _percentiles(values: Sequence[float] | NDArray[Any] | None) -> list[float]:
    if values is None:
        return list(DEFAULT_PERCENTILES)
    array = _list("percentiles", values)
    _outside("percentiles", array, 0.0, 100.0)
    return [float(value) for value in array]


def _thresholds(values: Sequence[float] | NDArray[Any] | None) -> list[float]:
    if values is None:
        return list(DEFAULT_THRESHOLDS_MS)
    array = _list("thresholds_m_per_s", values)
    found = np.flatnonzero(array <= 0.0)
    if found.size:
        index = int(found[0])
        raise InvalidParameterError(
            f"Option 'thresholds_m_per_s': item {index} ({array[index]:g}) is not "
            "above 0",
            details={
                "option": "thresholds_m_per_s",
                "reason": "out_of_range",
                "index": index,
                "value": float(array[index]),
            },
        )
    return [float(value) for value in array]


def _list(option: str, values: Sequence[float] | NDArray[Any]) -> NDArray[np.float64]:
    try:
        array = np.asarray(values, dtype=np.float64)
    except (TypeError, ValueError):
        array = np.array([math.nan])
    if array.ndim != 1 or array.size == 0 or not bool(np.isfinite(array).all()):
        raise InvalidParameterError(
            f"Option {option!r}: must be a non-empty list of finite numbers",
            details={"option": option, "reason": "wrong_type"},
        )
    return array


def _speed_table(
    key: TableKey,
    stamps: NDArray[np.datetime64],
    speeds: NDArray[np.float64],
    gusts: NDArray[np.float64] | None,
    options: WindSpeed,
) -> SpeedTable | None:
    known = ~np.isnan(speeds)
    values = speeds[known]
    if not values.size:
        return None
    at = int(np.argmax(values))
    table = SpeedTable(
        year=key.year,
        season=key.season,
        month=key.month,
        count=int(values.size),
        missing=int(speeds.size - values.size),
        mean_m_per_s=float(np.mean(values)),
        std_m_per_s=float(np.std(values, ddof=1)) if values.size > 1 else None,
        min_m_per_s=float(values.min()),
        max_m_per_s=float(values[at]),
        max_time=_iso(stamps[known][at]),
        percentiles_m_per_s=np.percentile(values, options.percentiles).tolist(),
        threshold_shares=[
            float(np.mean(values >= threshold))
            for threshold in options.thresholds_m_per_s
        ],
        power_density_w_per_m2=wind_power_density(
            values, options.air_density_kg_per_m3
        ),
        weibull=_weibull(values, options.air_density_kg_per_m3),
        gust_count=None,
        gust_max_m_per_s=None,
        gust_max_time=None,
        gust_factor=None,
        gust_factor_pairs=None,
        gust_below_mean=None,
    )
    if gusts is not None:
        has_gust = ~np.isnan(gusts)
        table.gust_count = int(has_gust.sum())
        if table.gust_count:
            top = int(np.argmax(np.where(has_gust, gusts, -np.inf)))
            table.gust_max_m_per_s = float(gusts[top])
            table.gust_max_time = _iso(stamps[top])
        strong = known & has_gust
        strong[strong] = speeds[strong] > options.gust_factor_min_speed_m_per_s
        below = np.zeros(strong.size, dtype=bool)
        below[strong] = gusts[strong] < speeds[strong]
        table.gust_below_mean = int(below.sum())
        strong &= ~below
        table.gust_factor_pairs = int(strong.sum())
        if table.gust_factor_pairs:
            table.gust_factor = gust_factor(speeds[strong], gusts[strong])
    return table


def wind_speed(
    times: NDArray[np.datetime64] | Sequence[object],
    speeds_m_per_s: NDArray[np.float64] | Sequence[float],
    gusts_m_per_s: NDArray[np.float64] | Sequence[float] | None = None,
    *,
    percentiles: Sequence[float] | NDArray[Any] | None = None,
    thresholds_m_per_s: Sequence[float] | NDArray[Any] | None = None,
    air_density_kg_per_m3: float = STANDARD_AIR_DENSITY_KGM3,
    gust_factor_min_speed_m_per_s: float = GUST_FACTOR_MIN_SPEED_MS,
    by: str = "period",
) -> WindSpeed:
    """Summarise the speeds of each table: moments, percentiles, power, Weibull, gusts.

    Per table: the count, mean, sample standard deviation, minimum and maximum with
    its time; the percentiles (Hyndman and Fan's definition 7, NumPy's default);
    the share of the speeds at or above each threshold; the mean power density
    (:func:`wind_power_density`); the Weibull distribution of the speeds above zero
    by maximum likelihood with its mean and power density
    (:func:`meteorolog.weibull.weibull_maximum_likelihood`,
    :func:`meteorolog.weibull.weibull_moments`); with gusts, the highest with its
    time and the mean gust factor (:func:`gust_factor`) of the pairs whose mean speed is
    above ``gust_factor_min_speed_m_per_s``; a pair whose gust is below its mean speed
    is impossible, so it is left out and counted. Calms are speeds like any other.

    Parameters
    ----------
    times : array_like of datetime64
        The instants of the observations, UTC.
    speeds_m_per_s : array_like of float
        The mean speed of each [m/s], at least 0; ``NaN`` is missing.
    gusts_m_per_s : array_like of float, optional
        The largest gust of each [m/s], at least 0; ``NaN`` is missing.
    percentiles : array_like of float, optional
        Percentiles [%], 0 to 100; by default 10, 25, 50, 75, 90, 95 and 99.
    thresholds_m_per_s : array_like of float, optional
        Speeds [m/s], above 0; by default 5, 10, 15 and 20.
    air_density_kg_per_m3 : float, optional
        The density of the air, by default 1.225 kg/m³.
    gust_factor_min_speed_m_per_s : float, optional
        The gust factor takes the pairs whose mean speed is above it, by default
        4 m/s.
    by : {"period", "year", "season", "month"}, optional
        The tables (:func:`table_groups`), by default one of the whole period.

    Returns
    -------
    WindSpeed
        The options and the statistics of each table.

    Raises
    ------
    InvalidParameterError
        If an option is refused, the lists differ in length or a speed or gust is
        negative.
    CalculationError
        If no observation has a speed.
    """
    stamps = _times(times)
    speeds = _series("speeds_m_per_s", speeds_m_per_s, stamps.size)
    _outside("speeds_m_per_s", speeds, 0.0, None)
    gusts = None
    if gusts_m_per_s is not None:
        gusts = _series("gusts_m_per_s", gusts_m_per_s, stamps.size)
        _outside("gusts_m_per_s", gusts, 0.0, None)
    options = WindSpeed(
        by=by,
        first_year=0,
        last_year=0,
        first_time="",
        last_time="",
        percentiles=_percentiles(percentiles),
        thresholds_m_per_s=_thresholds(thresholds_m_per_s),
        air_density_kg_per_m3=_number(
            "air_density_kg_per_m3", air_density_kg_per_m3, minimum=0.0, exclusive=True
        ),
        gust_factor_min_speed_m_per_s=_number(
            "gust_factor_min_speed_m_per_s",
            gust_factor_min_speed_m_per_s,
            minimum=0.0,
            exclusive=False,
        ),
        tables=[],
        tables_left_out=[],
    )
    groups = table_groups(stamps, by)
    (
        options.first_year,
        options.last_year,
        options.first_time,
        options.last_time,
    ) = _period(stamps, speeds)
    for key, rows in groups:
        table = _speed_table(
            key,
            stamps[rows],
            speeds[rows],
            None if gusts is None else gusts[rows],
            options,
        )
        if table is None:
            options.tables_left_out.append(_key_value(key))
        else:
            options.tables.append(table)
    return options


# --- the direction --------------------------------------------------------------------


@dataclass
class DirectionTable(JsonResultMixin):
    """The direction statistics of one table, the calms left out.

    Attributes
    ----------
    year, season, month : int, str or None
        The key of the table (:class:`TableKey`); all ``None`` for the period.
    count : int
        Observations with a speed at or above the calm threshold and a direction.
    calm_count : int
        Calms: speeds below the threshold, whatever their direction.
    calm_share : float
        ``calm_count`` over the sum of ``count``, ``calm_count`` and
        ``variable_count``.
    variable_count : int
        Variable winds: speeds at or above the threshold without one direction. They
        are in no other number but ``calm_share``.
    missing : int
        Observations without a speed, or above the calm threshold with neither a
        direction nor the word that it varied.
    prevailing_sector : int or None
        The sector with the most observations, the first of a tie, sector 0 centred
        on north; ``None`` when no observation has a direction.
    prevailing_direction_deg : float or None
        Its centre [degrees].
    prevailing_share : float or None
        Its share of ``count``.
    resultant_direction_deg : float or None
        The direction of the speed-weighted mean wind vector, where it blows from
        [degrees]; ``None`` without one.
    resultant_speed_m_per_s : float or None
        Its length [m/s].
    mean_speed_m_per_s : float or None
        The mean speed without regard to direction [m/s].
    steadiness : float or None
        ``resultant_speed_m_per_s`` over ``mean_speed_m_per_s``: 1 when the wind always
        blows from one direction, 0 when the directions cancel.
    mean_direction_deg : float or None
        The direction of the mean of the unit vectors [degrees].
    mean_resultant_length : float or None
        The length of that mean, 0 to 1.
    """

    year: int | None
    season: str | None
    month: int | None
    count: int
    calm_count: int
    calm_share: float
    variable_count: int
    missing: int
    prevailing_sector: int | None
    prevailing_direction_deg: float | None
    prevailing_share: float | None
    resultant_direction_deg: float | None
    resultant_speed_m_per_s: float | None
    mean_speed_m_per_s: float | None
    steadiness: float | None
    mean_direction_deg: float | None
    mean_resultant_length: float | None


@dataclass
class WindDirection(JsonResultMixin):
    """The direction statistics of a series, per table (``wind direction``).

    Attributes
    ----------
    by : str
        ``period``, ``year``, ``season`` or ``month``: what a table holds.
    first_year, last_year : int
        The calendar years (UTC) of the first and last observation with a speed.
    first_time, last_time : str
        Those observations' instants (ISO 8601, UTC).
    sectors : int
        The number of direction sectors of the prevailing direction.
    sector_width_deg : float
        Their width [degrees].
    calm_m_per_s : float
        A speed below it is a calm [m/s], left out.
    tables : list of DirectionTable
        One per table with an observation counted, in time or calendar order.
    tables_left_out : list of int or str
        The keys of the tables whose every observation is missing.
    """

    by: str
    first_year: int
    last_year: int
    first_time: str
    last_time: str
    sectors: int
    sector_width_deg: float
    calm_m_per_s: float
    tables: list[DirectionTable]
    tables_left_out: list[int | str]


def _direction_table(
    key: TableKey,
    speeds: NDArray[np.float64],
    directions: NDArray[np.float64],
    sectors: int,
    calm: float,
    variable: int,
) -> DirectionTable | None:
    calms = speeds < calm
    used = ~calms & ~np.isnan(speeds) & ~np.isnan(directions)
    count, calm_count = int(used.sum()), int(calms.sum())
    if count + calm_count + variable == 0:
        return None
    table = DirectionTable(
        year=key.year,
        season=key.season,
        month=key.month,
        count=count,
        calm_count=calm_count,
        calm_share=calm_count / (count + calm_count + variable),
        variable_count=variable,
        missing=int(speeds.size) - count - calm_count - variable,
        prevailing_sector=None,
        prevailing_direction_deg=None,
        prevailing_share=None,
        resultant_direction_deg=None,
        resultant_speed_m_per_s=None,
        mean_speed_m_per_s=None,
        steadiness=None,
        mean_direction_deg=None,
        mean_resultant_length=None,
    )
    if not count:
        return table
    found = rose(directions[used], speeds[used], sectors=sectors, bounds=[0.0])
    if found.prevailing_sector is not None:
        table.prevailing_sector = found.prevailing_sector
        table.prevailing_direction_deg = found.prevailing_direction
        table.prevailing_share = found.sector_counts[found.prevailing_sector] / count
    weighted = mean_vector(directions[used], speeds[used])
    unit = mean_vector(directions[used])
    table.resultant_direction_deg = weighted.resultant_direction
    table.resultant_speed_m_per_s = weighted.resultant_magnitude
    table.mean_speed_m_per_s = weighted.mean_magnitude
    table.steadiness = weighted.steadiness
    table.mean_direction_deg = unit.resultant_direction
    table.mean_resultant_length = unit.resultant_magnitude
    return table


def wind_direction(
    times: NDArray[np.datetime64] | Sequence[object],
    speeds_m_per_s: NDArray[np.float64] | Sequence[float],
    directions_deg: NDArray[np.float64] | Sequence[float],
    *,
    sectors: int = DEFAULT_SECTORS,
    calm_m_per_s: float = DEFAULT_CALM_MS,
    by: str = "period",
    direction_variable: NDArray[np.float64] | Sequence[float] | None = None,
) -> WindDirection:
    """Summarise the directions of each table, the calms left out.

    Per table, of the observations at or above ``calm_m_per_s`` with a direction: the
    prevailing sector (the sector of :func:`statystyk.rose` with the most
    of them) and its share; the speed-weighted resultant wind, its speed, the mean
    speed and the steadiness (:func:`statystyk.mean_vector`; Berkovic,
    2018); the direction and length of the mean of the unit vectors. Directions are
    where the wind blows from, and so are the results'.

    Parameters
    ----------
    times : array_like of datetime64
        The instants of the observations, UTC.
    speeds_m_per_s : array_like of float
        The mean speed of each [m/s], at least 0; ``NaN`` is missing.
    directions_deg : array_like of float
        The direction the wind blows from [degrees, 0 to 360]; ``NaN`` is missing.
    sectors : {8, 16, 36}, optional
        The number of direction sectors, by default 16.
    calm_m_per_s : float, optional
        The calm threshold [m/s], by default 0.5.
    by : {"period", "year", "season", "month"}, optional
        The tables (:func:`table_groups`), by default one of the whole period.
    direction_variable : array_like of float, optional
        1 where the wind had no one direction, else 0; ``NaN`` is not known. Such an
        observation is counted, not missing, and the direction beside it not read.

    Returns
    -------
    WindDirection
        The options and the statistics of each table.

    Raises
    ------
    InvalidParameterError
        If an option is refused, the lists differ in length, a speed is negative or
        a direction lies outside 0 to 360.
    CalculationError
        If no observation has a speed, or every table's observations are missing.
    """
    _choice("sectors", sectors, SECTOR_CHOICES)
    calm = _number("calm_m_per_s", calm_m_per_s, minimum=0.0, exclusive=False)
    stamps = _times(times)
    speeds = _series("speeds_m_per_s", speeds_m_per_s, stamps.size)
    directions = _series("directions_deg", directions_deg, stamps.size)
    _outside("speeds_m_per_s", speeds, 0.0, None)
    _outside("directions_deg", directions, 0.0, 360.0)
    varied, directions = _varied(direction_variable, speeds, directions, calm)
    groups = table_groups(stamps, by)
    first_year, last_year, first_time, last_time = _period(stamps, speeds)
    tables: list[DirectionTable] = []
    left_out: list[int | str] = []
    for key, rows in groups:
        table = _direction_table(
            key,
            speeds[rows],
            directions[rows],
            int(sectors),
            calm,
            int(varied[rows].sum()),
        )
        if table is None:
            left_out.append(_key_value(key))
        else:
            tables.append(table)
    if not tables:
        raise _all_missing(by)
    return WindDirection(
        by=by,
        first_year=first_year,
        last_year=last_year,
        first_time=first_time,
        last_time=last_time,
        sectors=int(sectors),
        sector_width_deg=360.0 / int(sectors),
        calm_m_per_s=calm,
        tables=tables,
        tables_left_out=left_out,
    )


# --- the Tier B declarations (Nogat CMP-2.2) ------------------------------------------

TIER_B: Final = (
    TierBSpec(
        name="speed_classes",
        function="meteorolog.wind.speed_classes",
        definition="the lower bounds of the speed classes of a rose: the bounds given "
        "above the calm threshold, after it; by default the lower bounds of the "
        "Beaufort forces 0 to 12, 0, 0.3, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, "
        "24.5, 28.5 and 32.7 m/s",
        convention="a class [b_k, b_(k+1)), the last open; a bound at or below the "
        "calm threshold is dropped and the threshold is the first bound, so every "
        "speed that is not a calm has a class",
        source=_BEAUFORT,
    ),
    TierBSpec(
        name="wind_tables",
        function="meteorolog.wind.table_groups",
        definition="the observations of a table: every one of the period, those of a "
        "calendar year, of a season (DJF, MAM, JJA, SON) over all years or of a "
        "calendar month over all years",
        convention="the year and month of an instant in UTC; a table whose every "
        "observation is missing is left out and named (tables_left_out)",
        source=_WMO_100,
    ),
    TierBSpec(
        name="wind_rose",
        function="meteorolog.wind.wind_rose",
        definition="the observations of each table by direction sector and speed "
        "class (statystyk.rose), the calms apart, their shares of the "
        "observations counted, the sums per sector and per class and the prevailing "
        "sector",
        convention="sector 0 centred on north, each [c - w/2, c + w/2) and 360 north; "
        "a speed below the calm threshold is a calm whatever its direction; an "
        "observation without a speed, or above the threshold without a direction, is "
        "missing; the shares are of the observations counted, calms included",
        source=_WMO_100,
    ),
    TierBSpec(
        name="changed_step",
        function="meteorolog.wind.changed_step",
        definition="the tables with two calendar months whose steps differ by a factor "
        "of 1.5 or more; the step of a month is the median distance between its "
        "neighbouring observations with a speed",
        convention="the tables are named in a notice, their observations are not "
        "weighted by time; a month with fewer than 10 pairs of neighbours has no step; "
        "a table by calendar month over all years holds that month of each year",
        source=Source(
            citation="Meteorolog's own rule",
            locator="no source gives a number: a factor of 1.5 lies between a clock "
            "that jitters and a step that doubles, 10 pairs show the step of a month",
        ),
    ),
    TierBSpec(
        name="directions_in_tens_of_degrees",
        function="meteorolog.wind.tens_of_degrees",
        definition="the tables whose every direction, calms left out, is a multiple of "
        "10 degrees, while the sectors hold different numbers of the directions 10, "
        "20, ..., 360: 3 or 2 in 16 sectors, 5 or 4 in 8, 1 in 36",
        convention="the table is named in a notice, its counts are not corrected",
        source=_DROPPO_NAPIER,
    ),
    TierBSpec(
        name="wind_speed_statistics",
        function="meteorolog.wind.wind_speed",
        definition="per table the count, mean, sample standard deviation (n - 1), "
        "minimum, maximum and its time, the percentiles, the share at or above each "
        "threshold, the mean power density (wind_power_density) and the Weibull fit "
        "of the speeds above zero (weibull_maximum_likelihood, weibull_moments)",
        convention="the percentiles of Hyndman and Fan's definition 7 (NumPy's "
        "linear); calms are speeds like any other; the first instant of a tied "
        "maximum; no Weibull fit without two different speeds above zero",
        source=_HYNDMAN_FAN,
    ),
    TierBSpec(
        name="gust_statistics",
        function="meteorolog.wind.wind_speed",
        definition="per table the highest gust and its time, and the mean gust "
        "factor (gust_factor) of the pairs of gust and mean speed whose mean speed is "
        "above a threshold and whose gust is not below it",
        convention="the strong wind cases above 4 m/s by default; a pair needs both "
        "values; a gust below its mean speed is impossible (files write 0 for a gust "
        "not recorded), its pair is left out and counted; no factor without a pair",
        source=_GUSTS,
    ),
    TierBSpec(
        name="wind_direction_statistics",
        function="meteorolog.wind.wind_direction",
        definition="per table, of the observations that are not calms: the prevailing "
        "sector (statystyk.rose) and its share of them, the speed-weighted "
        "resultant wind with its speed, the mean speed and the steadiness, and the "
        "mean of the unit vectors (statystyk.mean_vector)",
        convention="calms below the threshold are left out and their directions not "
        "read; the steadiness is the resultant speed over the mean speed (Berkovic's "
        "S = MV / Msp); directions are where the wind blows from, as are the "
        "resultants'",
        source=_BERKOVIC,
    ),
)
"""The Tier B formulas of the module (CMP-2.2)."""
