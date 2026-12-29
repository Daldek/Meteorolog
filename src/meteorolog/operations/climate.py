"""Operations of the group ``climate``: statistics of a meteorological station.

Precipitation (sums and normals, maxima, days, intensity, heavy precipitation,
seasonality), dry and wet spells, the standardized precipitation index with the
relative precipitation, air temperature (means and normals, characteristic days,
degree days, the daily range), snow cover and Sielianinov's hydrothermal coefficient
of a daily series. The computations are in the statistics modules of Meteorolog
(:mod:`meteorolog.precipitation`, :mod:`meteorolog.spi`...).

A series comes from Obserwator's daily export of a meteorological station
(``obserwator series export``: ``date``, ``P [mm]``, ``P_flag``, ``Tmax [degC]``,
``Tmin [degC]``, ``Tmean [degC]``, ``snow_cover [cm]``, ``fresh_snow [cm]``...), each
variable from its column (``precipitation_column`` and the like, by default the
export's name; the unit suffix may be left out), or from inline lists with ``dates``.
A column in another unit of its quantity (``P [cm]``, ``Tmax [K]``) is converted, one in
a unit of another quantity refused (``unit_mismatch``).
A precipitation value flagged ``accumulated`` (``precipitation_flag_column``, by
default ``P_flag`` when the file has it) is a multi-day total of the missing days
before it: it stands for them in the monthly sums (WMO-No. 1203, 4.4.1 c) and is a
missing day for every daily statistic.

Years are calendar years by default and hydrological years (November - October, named
after the year in which they end) with ``year_type`` ``hydrological``; ``years``
choose the years of that kind (by default the whole record), and a
result that describes the period carries the notice ``short_reference_period`` when
it has fewer than 30 years with a value. The normals, the
percentiles of the wet days and the SPI's fits come from the reference period
``reference_years`` (by default the analysed years;
WMO-No. 1203, 2017), which has its own notice when it is another period of fewer than
30 years. Snow cover is counted per winter, a snow season August - July named after
the year in which it ends (the hydrological year of its winter); the hydrothermal
coefficient per calendar year. A provider's code of a gap in a series (99.9, -999) is a
``validation_error`` (``gap_code``, :func:`meteorolog.catalog.inputs.refuse_gap_codes`),
and so is, with ``not_applicable``, an option of some values of ``index`` only given
with another.
"""

from __future__ import annotations

import math
import os
import re
from collections.abc import Mapping, Sequence
from typing import Any, Literal, NamedTuple

import numpy as np
from numpy.typing import NDArray
from szkarpawa import (
    CalculationError,
    InputDataError,
    InvalidParameterError,
    Notice,
    OperationOutput,
    check_work,
    cite,
    year_bounds,
)

from meteorolog._climate import (
    SNOW_SEASON,
    WMO_NORMAL_SHARE,
    YEAR_TYPES,
    YearType,
    year_of,
)
from meteorolog.catalog.inputs import (
    Table,
    parse_dates,
    read_table,
    refuse_gap_codes,
)
from meteorolog.catalog.notices import notice
from meteorolog.hydrothermal import hydrothermal_coefficient
from meteorolog.operations._analysis import (
    check_choice,
    reference_period_notices,
)
from meteorolog.operations._common import (
    first_not_increasing,
    forbid_options,
    has_column,
    inline_numbers,
)
from meteorolog.precipitation import (
    PRECIPITATION_INDICES,
    heavy_precipitation,
    precipitation_days,
    precipitation_intensity,
    precipitation_maxima,
    precipitation_seasonality,
    precipitation_sums,
)
from meteorolog.snow import snow_cover
from meteorolog.spells import DEFAULT_SPELL_THRESHOLD_MM, precipitation_spells
from meteorolog.spi import DEFAULT_SCALES_MONTHS, standardized_precipitation_index
from meteorolog.temperature import (
    TEMPERATURE_INDICES,
    degree_days,
    temperature_days,
    temperature_means,
    temperature_range,
)

__all__ = [
    "climate_hydrothermal",
    "climate_precipitation",
    "climate_snow",
    "climate_spells",
    "climate_spi",
    "climate_temperature",
]

_UNIT_SUFFIX = re.compile(r"\s*\[[^\]]*\]\s*$")
_ACCUMULATED = "accumulated"
# What a client of a server may ask for (szkarpawa.check_work)
_MAX_DAYS = 500_000  # the longest daily series, since 1775, has 92,000
_MAX_LISTED = 366  # each duration, threshold or percentile is a pass over the series


class _Variable(NamedTuple):
    """A daily variable: its options, the export's name, its extremes and its unit."""

    inline: str
    column: str
    default: str
    limits: tuple[float, float]
    unit: str
    also: tuple[str, ...] = ()
    """Other texts of its unit, of this variable only."""


# The extremes ever measured, as in Obserwator's daily series (its ADR-060): 1825 mm in
# 24 hours at Foc-Foc, La Reunion, 1966; -89.2 degC at Vostok, 1983, and 56.7 degC at
# Furnace Creek, 1913 (WMO's archive of weather and climate extremes); 1182 cm of snow
# on Mount Ibuki, 1927. Only codes of a gap are compared with them.
_RAIN = (0.0, 1825.0)
_AIR = (-89.2, 56.7)
_DEPTH = (0.0, 1182.0)
# a kilogram of water on a square metre is a millimetre, and a daily value a day's sum
_DAILY_MM = (
    "mm/d",
    "mm/day",
    "mm/24h",
    "mm d-1",
    "mm day-1",
    "l/m2",
    "kg/m2",
    "kg m-2",
)
_P = _Variable("precipitation_mm", "precipitation_column", "P", _RAIN, "mm", _DAILY_MM)
_TMEAN = _Variable("tmean_degc", "tmean_column", "Tmean", _AIR, "degC")
_TMAX = _Variable("tmax_degc", "tmax_column", "Tmax", _AIR, "degC")
_TMIN = _Variable("tmin_degc", "tmin_column", "Tmin", _AIR, "degC")
_SNOW = _Variable("snow_cover_cm", "snow_cover_column", "snow_cover", _DEPTH, "cm")
_FRESH = _Variable("fresh_snow_cm", "fresh_snow_column", "fresh_snow", _DEPTH, "cm")


class _Wanted(NamedTuple):
    """A variable an operation reads: its inline values, its column, whether needed."""

    variable: _Variable
    values: Sequence[object] | NDArray[Any] | None
    column: str | None
    required: bool


class _Station(NamedTuple):
    """The daily series of a station: dates and values by inline option name."""

    dates: NDArray[np.datetime64]
    values: dict[str, NDArray[np.float64]]
    accumulated: NDArray[np.bool_] | None
    flag_column: str | None
    columns: dict[str, str]
    """The column of the file each series was read from, by inline option name."""


# --- loading --------------------------------------------------------------------------


def _file_dates(table: Table, date_column: str | None) -> NDArray[np.datetime64]:
    days = table.dates(date_column or "date", option="date_column")
    row = first_not_increasing(days)
    if row is not None:
        raise InputDataError(
            f"{table.source}: row {row}: date {days[row - 1]} does not come after "
            f"{days[row - 2]}",
            details={
                "path": str(table.source),
                "reason": "dates_not_increasing",
                "row": row,
                "value": str(days[row - 1]),
            },
            hint="Dates of a series must be strictly increasing (sorted, unique).",
        )
    return days


def _accumulated(
    table: Table, precipitation_column: str, flag_column: str | None
) -> tuple[NDArray[np.bool_] | None, str | None]:
    """Read the ``accumulated`` flags of a precipitation column, and their column."""
    if flag_column is None:
        name = _UNIT_SUFFIX.sub("", precipitation_column) + "_flag"
        if not has_column(table, name):
            return None, None
    else:
        name = flag_column
    resolved = table.resolve_column(name, option="precipitation_flag_column")
    cells = table.data[resolved]
    flags = np.array(
        [isinstance(cell, str) and cell.strip() == _ACCUMULATED for cell in cells],
        dtype=bool,
    )
    return flags, resolved


def _load(
    *,
    dates: Sequence[object] | NDArray[Any] | None,
    input_file: str | os.PathLike[str] | None,
    date_column: str | None,
    wanted: Sequence[_Wanted],
    flag_column: str | None = None,
) -> _Station:
    """Read the daily series an operation needs, from inline lists or a file.

    Raises
    ------
    InvalidParameterError
        If both or neither source is given, a needed series is missing, a file option
        is given with inline lists, the lengths differ, the dates do not increase, a
        series holds a provider's code of a gap (``gap_code``) or a column declares a
        unit of another quantity (``unit_mismatch``).
    NotFoundError, InputDataError
        If the file does not exist, cannot be read, lacks a needed column or has
        dates that do not increase.
    """
    inline = dates is not None or any(item.values is not None for item in wanted)
    if inline == (input_file is not None):
        groups = [
            ["dates", *(item.variable.inline for item in wanted if item.required)],
            ["input_file"],
        ]
        raise InvalidParameterError(
            "Give either inline 'dates' with the daily values or 'input_file'",
            details={
                "option": "input_file" if input_file is not None else "dates",
                "reason": "one_of",
                "groups": groups,
            },
        )
    values: dict[str, NDArray[np.float64]] = {}
    if input_file is not None:
        table = read_table(input_file)
        days = _file_dates(table, date_column)
        _check_span(days, "input_file")
        accumulated: NDArray[np.bool_] | None = None
        used_flags: str | None = None
        read: dict[str, str] = {}
        for item in wanted:
            name = item.column if item.column is not None else item.variable.default
            if (
                item.column is None
                and not item.required
                and not has_column(table, name)
            ):
                continue
            resolved = table.resolve_column(name, option=item.variable.column)
            values[item.variable.inline] = table.read(
                resolved,
                option=item.variable.column,
                variable=item.variable.default,
                unit=item.variable.unit,
                also=item.variable.also,
                limits=item.variable.limits,
                dates=days,
            )
            read[item.variable.inline] = resolved
            if item.variable is _P:
                accumulated, used_flags = _accumulated(table, resolved, flag_column)
        if len(read) == 1:
            table.describe(*read.values())
        return _Station(days, values, accumulated, used_flags, read)
    for option, given in (
        ("date_column", date_column),
        ("precipitation_flag_column", flag_column),
        *((item.variable.column, item.column) for item in wanted),
    ):
        if given is not None:
            raise InvalidParameterError(
                f"Option {option!r} applies to 'input_file', not to inline values",
                details={"option": option, "reason": "conflict"},
            )
    if dates is None:
        raise InvalidParameterError(
            "Inline daily values need 'dates'",
            details={"option": "dates", "reason": "missing_option"},
        )
    days = parse_dates(dates)
    row = first_not_increasing(days)
    if row is not None:
        raise InvalidParameterError(
            f"Option 'dates': item {row - 1} ({days[row - 1]}) does not come after "
            f"{days[row - 2]}",
            details={
                "option": "dates",
                "reason": "dates_not_increasing",
                "index": row - 1,
                "value": str(days[row - 1]),
            },
            hint="Dates of a series must be strictly increasing (sorted, unique).",
        )
    _check_span(days, "dates")
    for item in wanted:
        if item.values is None:
            if item.required:
                raise InvalidParameterError(
                    f"Option {item.variable.inline!r} is required with inline 'dates'",
                    details={
                        "option": item.variable.inline,
                        "reason": "missing_option",
                    },
                )
            continue
        array = inline_numbers(item.variable.inline, item.values)
        if array.size != days.size:
            raise InvalidParameterError(
                f"{days.size} dates for {array.size} values of "
                f"{item.variable.inline!r}",
                details={
                    "option": item.variable.inline,
                    "reason": "length_mismatch",
                    "dates": int(days.size),
                    "values": int(array.size),
                },
            )
        refuse_gap_codes(
            array,
            variable=item.variable.default,
            limits=item.variable.limits,
            option=item.variable.inline,
            dates=days,
        )
        values[item.variable.inline] = array
    return _Station(days, values, None, None, {})


def _check_span(days: NDArray[np.datetime64], option: str) -> None:
    """Refuse a series whose calendar, which it is laid on, is too long to hold."""
    if days.size:
        count = int((days[-1] - days[0]) // np.timedelta64(1, "D")) + 1
        check_work(option, count, _MAX_DAYS, "days from the first to the last")


def _check_not_negative(
    station: _Station, variable: _Variable, input_file: str | os.PathLike[str] | None
) -> None:
    """Refuse a negative precipitation or snow depth."""
    values = station.values.get(variable.inline)
    if values is None:
        return
    bad = np.flatnonzero(np.isfinite(values) & (values < 0))
    if not bad.size:
        return
    at = int(bad[0])
    if input_file is not None:
        column = station.columns[variable.inline]
        raise InputDataError(
            f"{input_file}: row {at + 1}: {column} = {values[at]:g} is negative",
            details={
                "path": str(input_file),
                "reason": "negative_value",
                "column": column,
                "row": at + 1,
                "value": f"{values[at]:g}",
            },
        )
    raise InvalidParameterError(
        f"Option {variable.inline!r}: item {at} is negative ({values[at]:g})",
        details={"option": variable.inline, "reason": "out_of_range", "minimum": 0},
    )


def _years_text(first_year: int | None, last_year: int | None) -> str:
    """Return a period in words, open at the end that is not given."""
    if last_year is None:
        return f"from {first_year}"
    return f"to {last_year}" if first_year is None else f"{first_year} to {last_year}"


def _select(
    station: _Station,
    year_type: str,
    first_year: int | None,
    last_year: int | None,
    keys: Sequence[str],
) -> _Station:
    """Keep the days of the years ``first_year`` to ``last_year`` of ``year_type``.

    Raises
    ------
    CalculationError
        If no value of ``keys`` is known at all (``no_values``) or in the years
        (``no_values_in_period``).
    """
    known = np.zeros(station.dates.size, dtype=bool)
    for key in keys:
        if key in station.values:
            known |= np.isfinite(station.values[key])
    if not known.any():
        raise CalculationError(
            f"All {station.dates.size} days of the series are missing; nothing to "
            "analyse",
            details={"reason": "no_values", "n_values": int(station.dates.size)},
            hint="Check the columns: they hold no numbers.",
        )
    years = year_of(station.dates, year_type)
    keep = np.ones(station.dates.size, dtype=bool)
    if first_year is not None:
        keep &= years >= first_year
    if last_year is not None:
        keep &= years <= last_year
    if not (keep & known).any():
        present = years[known]
        raise CalculationError(
            f"No value in the years {_years_text(first_year, last_year)}",
            details={
                "reason": "no_values_in_period",
                "first_year": first_year,
                "last_year": last_year,
                "available": [int(present.min()), int(present.max())],
            },
            hint="Choose years that the series covers.",
        )
    if keep.all():
        return station
    accumulated = None if station.accumulated is None else station.accumulated[keep]
    return station._replace(
        dates=station.dates[keep],
        values={key: values[keep] for key, values in station.values.items()},
        accumulated=accumulated,
    )


# --- notices --------------------------------------------------------------------------


def _accumulated_notices(station: _Station) -> list[Notice]:
    if station.accumulated is None:
        return []
    precipitation = station.values.get(_P.inline)
    flagged = station.accumulated
    if precipitation is not None:
        flagged = flagged & np.isfinite(precipitation)
    count = int(flagged.sum())
    if not count:
        return []
    return [notice("accumulated_totals", count=count, column=station.flag_column)]


def _normal_notices(
    normal_value: float | None,
    years: int,
    first_year: int,
    last_year: int,
) -> list[Notice]:
    if normal_value is not None:
        return []
    return [
        notice(
            "normal_not_computed",
            years=years,
            required=math.ceil(WMO_NORMAL_SHARE * (last_year - first_year + 1)),
            first_year=first_year,
            last_year=last_year,
        )
    ]


def _period_notices(result: Any) -> list[Notice]:
    return reference_period_notices(
        result.period_years, result.first_year, result.last_year
    )


def _year_type(year_type: str) -> str:
    return check_choice("year_type", year_type, YEAR_TYPES)


def _reference_period_notices(result: Any) -> list[Notice]:
    """Return ``short_reference_period`` of a reference period that is not the period.

    The analysed years have their own notice (:func:`_period_notices`); a reference
    period other than them gets one too when it has fewer than 30 years with a value.
    """
    reference = (result.reference_first_year, result.reference_last_year)
    if reference == (result.first_year, result.last_year):
        return []
    return reference_period_notices(result.reference_period_years, *reference)


def _in_periods(station: _Station, year_type: str, result: Any) -> _Station:
    """Keep the days of the analysed years and of the reference period of a result."""
    years = year_of(station.dates, year_type)
    keep = ((years >= result.first_year) & (years <= result.last_year)) | (
        (years >= result.reference_first_year) & (years <= result.reference_last_year)
    )
    if keep.all():
        return station
    accumulated = None if station.accumulated is None else station.accumulated[keep]
    return station._replace(
        dates=station.dates[keep],
        values={key: values[keep] for key, values in station.values.items()},
        accumulated=accumulated,
    )


def _only_for(
    index: str,
    given: Mapping[str, object],
    applies: Mapping[str, tuple[str, ...]],
) -> None:
    """Refuse an option given with an ``index`` it does not apply to.

    Parameters
    ----------
    index : str
        The chosen index.
    given : Mapping[str, object]
        The values of the variant options, ``None`` when not given.
    applies : Mapping[str, tuple of str]
        The indices each option applies to.

    Raises
    ------
    InvalidParameterError
        With ``reason`` ``not_applicable``, naming the first such option.
    """
    for option, value in given.items():
        if index not in applies[option]:
            names = " and ".join(f"'{name}'" for name in applies[option])
            forbid_options(
                {option: value},
                context=f"index is {index!r}",
                hint=f"{option} applies to index {names}.",
            )


def _given(options: Mapping[str, Any]) -> dict[str, Any]:
    """Return the options that were given: the library's defaults fill the others."""
    return {name: value for name, value in options.items() if value is not None}


# --- precipitation --------------------------------------------------------------------

_PRECIPITATION_VARIANTS: dict[str, tuple[str, ...]] = {
    "reference_years": ("sums", "heavy", "seasonality"),
    "durations_days": ("maxima",),
    "thresholds_mm": ("days",),
    "wet_day_mm": ("intensity", "heavy"),
    "percentiles": ("heavy",),
}
"""The options of ``climate precipitation`` that apply to some indices only."""


def climate_precipitation(
    *,
    index: Literal["sums", "maxima", "days", "intensity", "heavy", "seasonality"],
    dates: Sequence[str] | None = None,
    precipitation_mm: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    date_column: str | None = None,
    precipitation_column: str | None = None,
    precipitation_flag_column: str | None = None,
    year_type: YearType = "calendar",
    years: str | None = None,
    reference_years: str | None = None,
    durations_days: Sequence[int] | None = None,
    thresholds_mm: Sequence[float] | None = None,
    wet_day_mm: float | None = None,
    percentiles: Sequence[float] | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Precipitation statistics of a daily series (``climate precipitation``).

    One ``index`` per call (:mod:`meteorolog.precipitation`): ``sums``
    of months, half-years, seasons and years with the normals and the sums in % of
    them (M1); ``maxima``, the largest daily sums of each year and month and the
    largest sums of ``durations_days`` with dates (M2); ``days`` with P at or above
    ``thresholds_mm`` (M5); ``intensity``, the mean annual sum and the SDII (M4);
    ``heavy``, the sums above the ``percentiles`` of the wet days (R95p, R99p;
    M7); ``seasonality``, the regime of the normals, PCI and SI (M9). The normals of
    ``sums`` and ``seasonality`` and the percentiles of ``heavy`` come from the
    reference period, the values of each analysed year from its own days.

    Parameters
    ----------
    index : {"sums", "maxima", "days", "intensity", "heavy", "seasonality"}
        The statistic.
    dates : sequence of str, optional
        ISO dates of the inline values, strictly increasing.
    precipitation_mm : sequence of float, optional
        Inline daily precipitation [mm], one per date.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the daily series (Obserwator's export).
    date_column : str, optional
        Column of the dates, default ``date``.
    precipitation_column : str, optional
        Column of the precipitation [mm], default ``P``.
    precipitation_flag_column : str, optional
        Column of the flags of the precipitation; by default ``P_flag`` (the
        precipitation column's name and ``_flag``) when the file has it.
    year_type : {"calendar", "hydrological"}, optional
        Calendar years (default) or hydrological years (November - October).
    years : str, optional
        The years of the period, ``"1991-2020"``, ``"1991-"``, ``"-2020"`` or
        ``"2024"``, by default those of the record.
    reference_years : str, optional
        Only for ``sums``, ``heavy`` and ``seasonality``: the years of the reference
        period of the normals and percentiles, written as ``years``; an end left out
        is that of the analysed period as resolved (the result's ``first_year``,
        ``last_year``).
    durations_days : sequence of int, optional
        Only for ``maxima``: durations of the largest multi-day sums [days]; default
        2, 3, 5, 10.
    thresholds_mm : sequence of float, optional
        Only for ``days``: thresholds [mm]; default 0.1, 1, 10, 20.
    wet_day_mm : float, optional
        Only for ``intensity`` and ``heavy``: a wet day has at least this
        precipitation [mm]; default 1.
    percentiles : sequence of float, optional
        Only for ``heavy``: percentiles of the wet days [%]; default 95 and 99.
    attribution : list of str, optional
        Lines of the providers of the series (ADR-0028); the envelope carries them,
        with those of ``input_file``.

    Returns
    -------
    OperationOutput
        ``result`` is the index's result of the statistics modules; the notices
        report accumulated totals (``accumulated_totals``), a normal of ``sums`` that
        cannot be computed (``normal_not_computed``) and a period, or another reference
        period, shorter than 30 years (``short_reference_period``).

    Raises
    ------
    InvalidParameterError
        If an option is invalid, given with an index it does not apply to
        (``not_applicable``), the series options are inconsistent or a period starts
        after its last year (``range``).
    NotFoundError, InputDataError
        If the file does not exist, cannot be read or lacks a column.
    CalculationError
        If the series or a period has no value, or the reference period of ``heavy``
        has fewer than 100 wet days.
    """
    cite(attribution)
    check_choice("index", index, PRECIPITATION_INDICES)
    _year_type(year_type)
    wet = {"wet_day_mm": wet_day_mm}
    _only_for(
        index,
        {
            "reference_years": reference_years,
            "durations_days": durations_days,
            "thresholds_mm": thresholds_mm,
            **wet,
            "percentiles": percentiles,
        },
        _PRECIPITATION_VARIANTS,
    )
    for option, listed in (
        ("durations_days", durations_days),
        ("thresholds_mm", thresholds_mm),
        ("percentiles", percentiles),
    ):
        check_work(option, len(listed or ()), _MAX_LISTED, "values")
    station = _load(
        dates=dates,
        input_file=input_file,
        date_column=date_column,
        wanted=[_Wanted(_P, precipitation_mm, precipitation_column, True)],
        flag_column=precipitation_flag_column,
    )
    _check_not_negative(station, _P, input_file)
    first_year, last_year = year_bounds(years)
    first, last = year_bounds(reference_years, option="reference_years")
    reference = {"reference_first_year": first, "reference_last_year": last}
    selected = _select(station, year_type, first_year, last_year, [_P.inline])
    result: Any
    if index in ("sums", "heavy", "seasonality"):
        # the whole record: the reference period may lie outside the analysed years
        whole: dict[str, Any] = {
            "accumulated": station.accumulated,
            "year_type": year_type,
            "first_year": first_year,
            "last_year": last_year,
            **reference,
        }
        values = station.values[_P.inline]
        if index == "sums":
            result = precipitation_sums(values, station.dates, **whole)
        elif index == "heavy":
            result = heavy_precipitation(
                values,
                station.dates,
                **_given({**wet, "percentiles": percentiles}),
                **whole,
            )
        else:
            result = precipitation_seasonality(values, station.dates, **whole)
        notices = _accumulated_notices(_in_periods(station, year_type, result))
        if index == "sums":
            notices += _normal_notices(
                result.period.normal_mm,
                result.period.normal_years,
                result.reference_first_year,
                result.reference_last_year,
            )
        notices += _period_notices(result) + _reference_period_notices(result)
        return OperationOutput(result, notices)
    values = selected.values[_P.inline]
    common: dict[str, Any] = {
        "accumulated": selected.accumulated,
        "year_type": year_type,
    }
    if index == "maxima":
        result = precipitation_maxima(
            values,
            selected.dates,
            **_given({"durations_days": durations_days}),
            **common,
        )
    elif index == "days":
        result = precipitation_days(
            values,
            selected.dates,
            **_given({"thresholds_mm": thresholds_mm}),
            **common,
        )
    else:
        result = precipitation_intensity(
            values, selected.dates, **_given(wet), **common
        )
    notices = _accumulated_notices(selected) + _period_notices(result)
    return OperationOutput(result, notices)


def climate_spells(
    *,
    kind: Literal["dry", "wet"] = "dry",
    threshold_mm: float = DEFAULT_SPELL_THRESHOLD_MM,
    min_duration_days: int = 1,
    dates: Sequence[str] | None = None,
    precipitation_mm: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    date_column: str | None = None,
    precipitation_column: str | None = None,
    precipitation_flag_column: str | None = None,
    year_type: YearType = "calendar",
    years: str | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Dry or wet spells of a daily precipitation series (``climate spells``).

    Runs of days with P below ``threshold_mm`` (``dry``) or at least it (``wet``),
    found by the run logic of Statystyk's ``series threshold-events`` on the calendar
    of the series; per year the longest spell and the spells of at least 10, 15 and
    20 days, a spell counting whole in the year in which it ends (ETCCDI's software,
    ECA&D), and the distribution of durations
    (:func:`meteorolog.spells.precipitation_spells`, M6). ``spells`` lists the
    spells of at least ``min_duration_days``; the summaries take every spell.

    Parameters
    ----------
    kind : {"dry", "wet"}, optional
        Dry spells (default) or wet spells.
    threshold_mm : float, optional
        The threshold [mm], positive, default 1.
    min_duration_days : int, optional
        The shortest spell listed in ``spells`` [days], at least 1, default 1 (every
        spell).
    dates, precipitation_mm, input_file, date_column, precipitation_column, \
precipitation_flag_column
        The daily series, as for :func:`climate_precipitation`.
    year_type : {"calendar", "hydrological"}, optional
        The kind of year of the summaries.
    years : str, optional
        The years of the period, ``"1991-2020"``, ``"1991-"``, ``"-2020"`` or
        ``"2024"``, by default those of the record.
    attribution : list of str, optional
        As for :func:`climate_precipitation`.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~meteorolog.spells.PrecipitationSpells`.

    Raises
    ------
    InvalidParameterError
        If an option is invalid or the series options are inconsistent.
    NotFoundError, InputDataError
        If the file does not exist, cannot be read or lacks a column.
    CalculationError
        If the series or the period has no value.
    """
    cite(attribution)
    check_choice("kind", kind, ("dry", "wet"))
    _year_type(year_type)
    if not (math.isfinite(threshold_mm) and threshold_mm > 0):
        raise InvalidParameterError(
            f"Option 'threshold_mm': must be a positive number, got {threshold_mm!r}",
            details={
                "option": "threshold_mm",
                "reason": "out_of_range",
                "value": str(threshold_mm),
            },
        )
    if not min_duration_days >= 1:  # NaN too
        raise InvalidParameterError(
            f"Option 'min_duration_days': must be at least 1, got {min_duration_days}",
            details={
                "option": "min_duration_days",
                "reason": "out_of_range",
                "minimum": 1,
                "value": str(min_duration_days),
            },
        )
    station = _load(
        dates=dates,
        input_file=input_file,
        date_column=date_column,
        wanted=[_Wanted(_P, precipitation_mm, precipitation_column, True)],
        flag_column=precipitation_flag_column,
    )
    _check_not_negative(station, _P, input_file)
    station = _select(station, year_type, *year_bounds(years), [_P.inline])
    result = precipitation_spells(
        station.values[_P.inline],
        station.dates,
        kind=kind,
        threshold_mm=threshold_mm,
        min_duration_days=min_duration_days,
        accumulated=station.accumulated,
        year_type=year_type,
    )
    return OperationOutput(
        result, [*_accumulated_notices(station), *_period_notices(result)]
    )


def climate_spi(
    *,
    scales_months: Sequence[int] = DEFAULT_SCALES_MONTHS,
    dates: Sequence[str] | None = None,
    precipitation_mm: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    date_column: str | None = None,
    precipitation_column: str | None = None,
    precipitation_flag_column: str | None = None,
    year_type: YearType = "calendar",
    years: str | None = None,
    reference_years: str | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """SPI and the relative precipitation of months and years (``climate spi``).

    The SPI of each month for each scale, from a gamma distribution with the
    probability of zero fitted to the sums of each calendar month in the reference
    period (McKee et al., 1993; WMO-No. 1090), and the precipitation of each month and
    year in % of its normal with its class (Kaczorowska, 1962, for years)
    (:func:`meteorolog.spi.standardized_precipitation_index`, M8).

    Parameters
    ----------
    scales_months : sequence of int, optional
        Scales [months], each from 1 to 48, default 1, 3, 6, 12.
    dates, precipitation_mm, input_file, date_column, precipitation_column, \
precipitation_flag_column
        The daily series, as for :func:`climate_precipitation`.
    year_type : {"calendar", "hydrological"}, optional
        The kind of year of the periods and of the annual classes.
    years : str, optional
        The years of the period, ``"1991-2020"``, ``"1991-"``, ``"-2020"`` or
        ``"2024"``, by default those of the record.
    reference_years : str, optional
        The years of the reference period of the fits and normals, written as
        ``years``; an end left out is that of the analysed period as resolved.
    attribution : list of str, optional
        As for :func:`climate_precipitation`.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~meteorolog.spi.StandardizedPrecipitation`; the
        notices report months without a fit (``spi_not_fitted``), a normal that
        cannot be computed and a period, or another reference period, shorter than
        30 years.

    Raises
    ------
    InvalidParameterError
        If an option is invalid, the series options are inconsistent or a period
        starts after its last year (``range``).
    NotFoundError, InputDataError
        If the file does not exist, cannot be read or lacks a column.
    CalculationError
        If the series or a period has no value.
    """
    cite(attribution)
    _year_type(year_type)
    for item in scales_months:
        if isinstance(item, bool) or not 1 <= item <= 48 or int(item) != item:
            raise InvalidParameterError(
                f"Option 'scales_months': each must be a whole number from 1 to 48, "
                f"got {item!r}",
                details={
                    "option": "scales_months",
                    "reason": "out_of_range",
                    "value": str(item),
                },
            )
    station = _load(
        dates=dates,
        input_file=input_file,
        date_column=date_column,
        wanted=[_Wanted(_P, precipitation_mm, precipitation_column, True)],
        flag_column=precipitation_flag_column,
    )
    _check_not_negative(station, _P, input_file)
    # the analysed years must have a value; the whole record goes on, as the
    # reference period may lie outside them
    first_year, last_year = year_bounds(years)
    first, last = year_bounds(reference_years, option="reference_years")
    reference = {"reference_first_year": first, "reference_last_year": last}
    _select(station, year_type, first_year, last_year, [_P.inline])
    result = standardized_precipitation_index(
        station.values[_P.inline],
        station.dates,
        scales_months=[int(scale) for scale in scales_months],
        accumulated=station.accumulated,
        year_type=year_type,
        first_year=first_year,
        last_year=last_year,
        **reference,
    )
    notices = _accumulated_notices(_in_periods(station, year_type, result))
    for scale in result.period.scales:
        missing = [fit.month for fit in scale.fits if fit.alpha is None]
        if missing:
            notices.append(
                notice(
                    "spi_not_fitted", scale_months=scale.scale_months, months=missing
                )
            )
    notices += _normal_notices(
        result.period.normal_mm,
        result.period.normal_years,
        result.reference_first_year,
        result.reference_last_year,
    )
    notices += _period_notices(result) + _reference_period_notices(result)
    return OperationOutput(result, notices)


# --- temperature ----------------------------------------------------------------------


def _library(temperatures: Mapping[str, float | None]) -> dict[str, float]:
    """Return the temperatures that were given, by the names of the library [°C]."""
    return {
        f"{k}_degc": value for k, value in temperatures.items() if value is not None
    }


_TEMPERATURE_VARIANTS: dict[str, tuple[str, ...]] = {
    "reference_years": ("means",),
    "frost_tmin_degc": ("days",),
    "ice_tmax_degc": ("days",),
    "summer_tmax_degc": ("days",),
    "hot_tmax_degc": ("days",),
    "tropical_tmin_degc": ("days",),
    "growing_base_degc": ("degree_days",),
    "heating_base_degc": ("degree_days",),
    "heating_limit_degc": ("degree_days",),
}
"""The options of ``climate temperature`` that apply to some indices only."""


def climate_temperature(
    *,
    index: Literal["means", "days", "degree_days", "range"],
    dates: Sequence[str] | None = None,
    tmean_degc: Sequence[float] | None = None,
    tmax_degc: Sequence[float] | None = None,
    tmin_degc: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    date_column: str | None = None,
    tmean_column: str | None = None,
    tmax_column: str | None = None,
    tmin_column: str | None = None,
    year_type: YearType = "calendar",
    years: str | None = None,
    reference_years: str | None = None,
    frost_tmin_degc: float | None = None,
    ice_tmax_degc: float | None = None,
    summer_tmax_degc: float | None = None,
    hot_tmax_degc: float | None = None,
    tropical_tmin_degc: float | None = None,
    growing_base_degc: float | None = None,
    heating_base_degc: float | None = None,
    heating_limit_degc: float | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Air temperature statistics of a daily series (``climate temperature``).

    One ``index`` per call (:mod:`meteorolog.temperature`, M11):
    ``means`` (monthly and annual means of Tmean, Tmax and Tmin, the normal of the
    reference period and the anomaly of Tmean, the extremes), ``days`` (frost,
    freeze-thaw, ice, summer and hot days and tropical nights), ``degree_days``
    (growing above ``growing_base_degc``, heating by Eurostat's rule, over the whole
    year) and ``range`` (the mean daily range).

    Parameters
    ----------
    index : {"means", "days", "degree_days", "range"}
        The statistic. ``means`` and ``degree_days`` need Tmean, ``range`` Tmax and
        Tmin, ``days`` one of them.
    dates : sequence of str, optional
        ISO dates of the inline values, strictly increasing.
    tmean_degc, tmax_degc, tmin_degc : sequence of float, optional
        Inline daily mean, maximum and minimum temperature [°C].
    input_file : str or os.PathLike, optional
        CSV or JSON file with the daily series (Obserwator's export).
    date_column : str, optional
        Column of the dates, default ``date``.
    tmean_column, tmax_column, tmin_column : str, optional
        Columns of the temperatures [°C], default ``Tmean``, ``Tmax``, ``Tmin``; a
        column the index may use is read when the file has it.
    year_type : {"calendar", "hydrological"}, optional
        Calendar years (default) or hydrological years.
    years : str, optional
        The years of the period, ``"1991-2020"``, ``"1991-"``, ``"-2020"`` or
        ``"2024"``, by default those of the record.
    reference_years : str, optional
        Only for ``means``: the years of the reference period of the normals, written
        as ``years``; an end left out is that of the analysed period as resolved.
    frost_tmin_degc, ice_tmax_degc, summer_tmax_degc, hot_tmax_degc, tropical_tmin_degc
    : float
        Only for ``days``: thresholds [°C]; default 0, 0, 25, 30, 20.
    growing_base_degc, heating_base_degc, heating_limit_degc : float
        Only for ``degree_days``: bases and the heating limit [°C]; default 5, 18,
        15.
    attribution : list of str, optional
        As for :func:`climate_precipitation`.

    Returns
    -------
    OperationOutput
        ``result`` is the index's result of the statistics modules; the notices
        report a normal that cannot be computed (``means``) and a period, or another
        reference period, shorter than 30 years.

    Raises
    ------
    InvalidParameterError
        If an option is invalid, given with an index it does not apply to
        (``not_applicable``), the series options are inconsistent, the index lacks
        its series or a period starts after its last year (``range``).
    NotFoundError, InputDataError
        If the file does not exist, cannot be read or lacks a column.
    CalculationError
        If the series or a period has no value.
    """
    cite(attribution)
    check_choice("index", index, TEMPERATURE_INDICES)
    _year_type(year_type)
    thresholds = {
        "frost_tmin": frost_tmin_degc,
        "ice_tmax": ice_tmax_degc,
        "summer_tmax": summer_tmax_degc,
        "hot_tmax": hot_tmax_degc,
        "tropical_tmin": tropical_tmin_degc,
    }
    bases = {
        "growing_base": growing_base_degc,
        "heating_base": heating_base_degc,
        "heating_limit": heating_limit_degc,
    }
    given = {f"{name}_degc": value for name, value in {**thresholds, **bases}.items()}
    _only_for(
        index, {"reference_years": reference_years, **given}, _TEMPERATURE_VARIANTS
    )
    needs = {
        "means": ((_TMEAN, True), (_TMAX, False), (_TMIN, False)),
        "days": ((_TMAX, False), (_TMIN, False)),
        "degree_days": ((_TMEAN, True),),
        "range": ((_TMAX, True), (_TMIN, True)),
    }[index]
    inline = {_TMEAN: tmean_degc, _TMAX: tmax_degc, _TMIN: tmin_degc}
    columns = {_TMEAN: tmean_column, _TMAX: tmax_column, _TMIN: tmin_column}
    station = _load(
        dates=dates,
        input_file=input_file,
        date_column=date_column,
        wanted=[
            _Wanted(variable, inline[variable], columns[variable], required)
            for variable, required in needs
        ],
    )
    if not station.values:
        option = "tmax_column" if input_file is not None else "tmax_degc"
        raise InvalidParameterError(
            "Index 'days' needs the maximum or the minimum temperature",
            details={"option": option, "reason": "missing_option"},
        )
    first_year, last_year = year_bounds(years)
    first, last = year_bounds(reference_years, option="reference_years")
    reference = {"reference_first_year": first, "reference_last_year": last}
    selected = _select(station, year_type, first_year, last_year, list(station.values))
    series = selected.values
    result: Any
    if index == "means":
        # the whole record: the reference period may lie outside the analysed years
        result = temperature_means(
            station.dates,
            tmean_degc=station.values[_TMEAN.inline],
            tmax_degc=station.values.get(_TMAX.inline),
            tmin_degc=station.values.get(_TMIN.inline),
            year_type=year_type,
            first_year=first_year,
            last_year=last_year,
            **reference,
        )
        notices = _normal_notices(
            result.period.normal_degc,
            result.period.normal_years,
            result.reference_first_year,
            result.reference_last_year,
        )
        notices += _period_notices(result) + _reference_period_notices(result)
        return OperationOutput(result, notices)
    if index == "days":
        result = temperature_days(
            selected.dates,
            tmax_degc=series.get(_TMAX.inline),
            tmin_degc=series.get(_TMIN.inline),
            year_type=year_type,
            **_library(thresholds),
        )
    elif index == "degree_days":
        result = degree_days(
            selected.dates,
            tmean_degc=series[_TMEAN.inline],
            year_type=year_type,
            **_library(bases),
        )
    else:
        result = temperature_range(
            selected.dates,
            tmax_degc=series[_TMAX.inline],
            tmin_degc=series[_TMIN.inline],
            year_type=year_type,
        )
    return OperationOutput(result, _period_notices(result))


# --- snow and the hydrothermal coefficient --------------------------------------------


def climate_snow(
    *,
    dates: Sequence[str] | None = None,
    snow_cover_cm: Sequence[float] | None = None,
    fresh_snow_cm: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    date_column: str | None = None,
    snow_cover_column: str | None = None,
    fresh_snow_column: str | None = None,
    years: str | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Snow cover of each winter (``climate snow``).

    Per winter (a snow season August - July named after the hydrological year it
    ends in): days with snow cover, the largest depth with its day, the first and the
    last day with cover and the sum of fresh snow
    (:func:`meteorolog.snow.snow_cover`, M10).

    Parameters
    ----------
    dates : sequence of str, optional
        ISO dates of the inline values, strictly increasing.
    snow_cover_cm, fresh_snow_cm : sequence of float, optional
        Inline depth of the snow cover and of fresh snow [cm].
    input_file : str or os.PathLike, optional
        CSV or JSON file with the daily series (Obserwator's export).
    date_column : str, optional
        Column of the dates, default ``date``.
    snow_cover_column, fresh_snow_column : str, optional
        Columns of the depths [cm], default ``snow_cover`` and ``fresh_snow`` (read
        when the file has it).
    years : str, optional
        The years of the period, ``"1991-2020"``, ``"1991-"``, ``"-2020"`` or
        ``"2024"``, by default those of the record.
    attribution : list of str, optional
        As for :func:`climate_precipitation`.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~meteorolog.snow.SnowCover`.

    Raises
    ------
    InvalidParameterError
        If the series options are inconsistent.
    NotFoundError, InputDataError
        If the file does not exist, cannot be read, lacks a column or has a negative
        depth.
    CalculationError
        If the series or the period has no value.
    """
    cite(attribution)
    station = _load(
        dates=dates,
        input_file=input_file,
        date_column=date_column,
        wanted=[
            _Wanted(_SNOW, snow_cover_cm, snow_cover_column, True),
            _Wanted(_FRESH, fresh_snow_cm, fresh_snow_column, False),
        ],
    )
    for variable in (_SNOW, _FRESH):
        _check_not_negative(station, variable, input_file)
    station = _select(station, SNOW_SEASON, *year_bounds(years), [_SNOW.inline])
    result = snow_cover(
        station.dates,
        snow_cover_cm=station.values[_SNOW.inline],
        fresh_snow_cm=station.values.get(_FRESH.inline),
    )
    return OperationOutput(result, _period_notices(result))


def climate_hydrothermal(
    *,
    dates: Sequence[str] | None = None,
    precipitation_mm: Sequence[float] | None = None,
    tmean_degc: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    date_column: str | None = None,
    precipitation_column: str | None = None,
    precipitation_flag_column: str | None = None,
    tmean_column: str | None = None,
    years: str | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Sielianinov's hydrothermal coefficient (``climate hydrothermal``).

    k = P / (0.1 Σt) of the months April to September and of the days of April to
    September with a mean temperature above 10 °C (Miś, 2026), with the classes of
    Skowera and Puła (2004) (:func:`meteorolog.hydrothermal.hydrothermal_coefficient`,
    M14).

    Parameters
    ----------
    dates : sequence of str, optional
        ISO dates of the inline values, strictly increasing.
    precipitation_mm : sequence of float, optional
        Inline daily precipitation [mm].
    tmean_degc : sequence of float, optional
        Inline daily mean temperature [°C].
    input_file : str or os.PathLike, optional
        CSV or JSON file with the daily series (Obserwator's export).
    date_column, precipitation_column, precipitation_flag_column : str, optional
        As for :func:`climate_precipitation`.
    tmean_column : str, optional
        Column of the mean temperature [°C], default ``Tmean``.
    years : str, optional
        The years of the period, ``"1991-2020"``, ``"1991-"``, ``"-2020"`` or
        ``"2024"``, by default those of the record.
    attribution : list of str, optional
        As for :func:`climate_precipitation`.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~meteorolog.hydrothermal.HydrothermalCoefficient`.

    Raises
    ------
    InvalidParameterError
        If the series options are inconsistent.
    NotFoundError, InputDataError
        If the file does not exist, cannot be read or lacks a column.
    CalculationError
        If the series or the period has no value.
    """
    cite(attribution)
    station = _load(
        dates=dates,
        input_file=input_file,
        date_column=date_column,
        wanted=[
            _Wanted(_P, precipitation_mm, precipitation_column, True),
            _Wanted(_TMEAN, tmean_degc, tmean_column, True),
        ],
        flag_column=precipitation_flag_column,
    )
    _check_not_negative(station, _P, input_file)
    station = _select(
        station, "calendar", *year_bounds(years), [_P.inline, _TMEAN.inline]
    )
    result = hydrothermal_coefficient(
        station.dates,
        precipitation_mm=station.values[_P.inline],
        tmean_degc=station.values[_TMEAN.inline],
        accumulated=station.accumulated,
    )
    return OperationOutput(
        result, [*_accumulated_notices(station), *_period_notices(result)]
    )
