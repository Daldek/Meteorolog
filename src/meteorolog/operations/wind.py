"""Operations of the group ``wind``: the rose, the speed and the direction of the wind.

A sub-daily wind series (hourly or ten-minute) comes from
Obserwator's export of a station (``obserwator series export``: ``time`` in UTC,
``wind_speed [m/s]``, ``wind_direction [deg]`` and, in some files, ``wind_gust
[m/s]`` and ``wind_variable [0/1]``, 1 where the direction varied), each variable from
its column (``speed_column`` and the like, by default the export's name; the unit
suffix may be left out), or from inline lists with ``times`` (ISO 8601 instants; ``Z``,
an offset, or no zone, which is UTC). The instants must
increase strictly; a speed or gust is at least 0 and a direction lies from 0 to 360,
or the call is refused naming the item or the row of the file. A speed in km/h or
knots is converted (``wind_speed [km/h]``), and a column in a unit that does not convert
refused (``wind_direction [rad]``). A provider's code of a gap in a speed or a gust
(999.9) is refused too (``gap_code``,
:func:`meteorolog.catalog.inputs.refuse_gap_codes`).

``years`` choose calendar years in UTC (by default the whole
record); ``by`` makes one table of the period, or one per year, season or calendar
month (:func:`meteorolog.wind.table_groups`). A table whose every observation is
missing is left out of the result with the notice ``groups_left_out``; a table of
``wind speed`` without two different speeds above zero has no Weibull fit
(``weibull_not_fitted``). The computations are in :mod:`meteorolog.wind`;
``wind rose`` draws its tables with :mod:`meteorolog._rose_svg` when given ``output``.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Final, Literal, NamedTuple

import numpy as np
from numpy.typing import NDArray
from szkarpawa import (
    CalculationError,
    InputDataError,
    InvalidParameterError,
    Notice,
    OperationOutput,
    OutputError,
    atomic_output,
    cite,
    conflict_error,
    current_attribution,
    plan_output,
    plan_outputs,
    refuse_input_as_output,
    year_bounds,
)

from meteorolog import wind as stats
from meteorolog._rose_svg import RosePanel, rose_svg
from meteorolog.catalog.inputs import (
    Table,
    parse_times,
    read_table,
    refuse_gap_codes,
)
from meteorolog.catalog.notices import notice
from meteorolog.operations._analysis import check_choice
from meteorolog.operations._common import (
    first_not_increasing,
    has_column,
    inline_numbers,
)

__all__ = ["wind_direction", "wind_rose", "wind_speed"]

_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


class _Variable(NamedTuple):
    """A wind variable: its options, the export's name and its unit.

    ``unit`` is None of a mark that has none, ``high`` its highest value, None where
    only a code of a gap has one, and ``wrong`` what a message says of a value outside 0
    to it.
    """

    inline: str
    column: str
    default: str
    unit: str | None
    high: float | None = None
    wrong: str = "is negative"
    hint: str | None = None


_SPEED = _Variable("speed_m_per_s", "speed_column", "wind_speed", "m/s")
_DIRECTION = _Variable(
    "direction_deg",
    "direction_column",
    "wind_direction",
    "deg",
    360.0,
    "is not a direction from 0 to 360",
    "Remove the codes of a missing or variable direction first.",
)
_VARIED = _Variable(
    "direction_variable",
    "direction_variable_column",
    "wind_variable",
    None,
    1.0,
    "is neither 0 nor 1",
)
_GUST = _Variable("gust_m_per_s", "gust_column", "wind_gust", "m/s")
_WIND_LIMITS: Final = (0.0, 113.2)
"""Up to the highest wind measured at the ground, a gust of 113.2 m/s on Barrow Island
in 1996 (WMO's archive of weather and climate extremes). Only codes of a gap are
compared with it."""


class _Wind(NamedTuple):
    """A station's wind: instants and values by inline option name."""

    times: NDArray[np.datetime64]
    values: dict[str, NDArray[np.float64]]


# --- loading --------------------------------------------------------------------------


def _file_times(table: Table, time_column: str | None) -> NDArray[np.datetime64]:
    stamps = table.times(time_column or "time", option="time_column")
    row = first_not_increasing(stamps)
    if row is not None:
        raise InputDataError(
            f"{table.source}: row {row}: time {stamps[row - 1]}Z does not come after "
            f"{stamps[row - 2]}Z",
            details={
                "path": str(table.source),
                "reason": "times_not_increasing",
                "row": row,
                "value": f"{stamps[row - 1]}Z",
            },
            hint="The instants of a series must be strictly increasing (sorted, "
            "unique).",
        )
    return stamps


def _impossible(variable: _Variable, values: NDArray[np.float64]) -> NDArray[np.intp]:
    """Return the items below 0 or above ``high``; of 0 or 1, also those between."""
    bad = values < 0.0
    if variable.high is not None:
        bad |= values > variable.high
    if variable is _VARIED:
        bad |= (values > 0.0) & (values < 1.0)
    return np.flatnonzero(bad)


def _check_file_values(
    table: Table, variable: _Variable, column: str, values: NDArray[np.float64]
) -> None:
    """Refuse a value of a file that its variable cannot have (:func:`_impossible`)."""
    found = _impossible(variable, values)
    if not found.size:
        return
    at = int(found[0])
    resolved = table.resolve_column(column)
    raise InputDataError(
        f"{table.source}: row {at + 1}, column {resolved!r}: {values[at]:g} "
        f"{variable.wrong}",
        details={
            "path": str(table.source),
            "reason": "negative_value" if variable.high is None else "out_of_range",
            "column": resolved,
            "row": at + 1,
            "value": f"{values[at]:g}",
        },
        hint=variable.hint,
    )


def _check_inline_values(variable: _Variable, values: NDArray[np.float64]) -> None:
    """Refuse an inline value that its variable cannot have (:func:`_impossible`)."""
    found = _impossible(variable, values)
    if not found.size:
        return
    at = int(found[0])
    if variable.high is None:
        raise InvalidParameterError(
            f"Option {variable.inline!r}: item {at} is negative ({values[at]:g})",
            details={
                "option": variable.inline,
                "reason": "out_of_range",
                "minimum": 0,
                "index": at,
            },
        )
    raise InvalidParameterError(
        f"Option {variable.inline!r}: item {at} ({values[at]:g}) {variable.wrong}",
        details={
            "option": variable.inline,
            "reason": "out_of_range",
            "minimum": 0,
            "maximum": int(variable.high),
            "index": at,
        },
        hint=variable.hint,
    )


def _load(
    *,
    times: Sequence[object] | NDArray[Any] | None,
    input_file: str | os.PathLike[str] | None,
    time_column: str | None,
    wanted: Sequence[tuple[_Variable, Sequence[object] | None, str | None, bool]],
) -> _Wind:
    """Read the wind an operation needs, from inline lists or a file.

    ``wanted`` lists each variable with its inline values, its column option and
    whether it is needed; one that is not is read from the export's column when the
    file has it.

    Raises
    ------
    InvalidParameterError
        If both or neither source is given, a needed list is missing, a file option
        is given with inline lists, the lengths differ, the instants do not increase,
        a value is out of its range, a speed or gust holds a provider's code of a gap
        (``gap_code``) or a column declares a unit that does not convert
        (``unit_mismatch``).
    NotFoundError, InputDataError
        If the file does not exist, cannot be read, lacks a needed column, has
        instants that do not increase or a value out of its range.
    """
    inline = times is not None or any(values is not None for _, values, _, _ in wanted)
    if inline == (input_file is not None):
        groups = [
            ["times", *(variable.inline for variable, _, _, need in wanted if need)],
            ["input_file"],
        ]
        raise InvalidParameterError(
            "Give either inline 'times' with the wind's values or 'input_file'",
            details={
                "option": "input_file" if input_file is not None else "times",
                "reason": "one_of",
                "groups": groups,
            },
        )
    values: dict[str, NDArray[np.float64]] = {}
    if input_file is not None:
        table = read_table(input_file)
        stamps = _file_times(table, time_column)
        for variable, _, column, need in wanted:
            name = column if column is not None else variable.default
            if column is None and not need and not has_column(table, name):
                continue
            if variable.unit is None:
                array = table.numbers(name, option=variable.column)
            else:
                array = table.read(
                    name,
                    option=variable.column,
                    variable=variable.default,
                    unit=variable.unit,
                    limits=None if variable is _DIRECTION else _WIND_LIMITS,
                    dates=stamps,
                )
            _check_file_values(table, variable, name, array)
            values[variable.inline] = array
        return _Wind(stamps, values)
    for option, given in (
        ("time_column", time_column),
        *((variable.column, column) for variable, _, column, _ in wanted),
    ):
        if given is not None:
            raise InvalidParameterError(
                f"Option {option!r} applies to 'input_file', not to inline values",
                details={"option": option, "reason": "conflict"},
            )
    if times is None:
        raise InvalidParameterError(
            "Inline wind values need 'times'",
            details={"option": "times", "reason": "missing_option"},
        )
    stamps = parse_times(times)
    row = first_not_increasing(stamps)
    if row is not None:
        raise InvalidParameterError(
            f"Option 'times': item {row - 1} ({stamps[row - 1]}Z) does not come after "
            f"{stamps[row - 2]}Z",
            details={
                "option": "times",
                "reason": "times_not_increasing",
                "index": row - 1,
                "value": f"{stamps[row - 1]}Z",
            },
            hint="The instants of a series must be strictly increasing (sorted, "
            "unique).",
        )
    for variable, given_values, _, need in wanted:
        if given_values is None:
            if need:
                raise InvalidParameterError(
                    f"Option {variable.inline!r} is required with inline 'times'",
                    details={"option": variable.inline, "reason": "missing_option"},
                )
            continue
        array = inline_numbers(variable.inline, given_values)
        if array.size != stamps.size:
            raise InvalidParameterError(
                f"{stamps.size} times for {array.size} values of {variable.inline!r}",
                details={
                    "option": variable.inline,
                    "reason": "length_mismatch",
                    "times": int(stamps.size),
                    "values": int(array.size),
                },
            )
        if variable in (_SPEED, _GUST):
            refuse_gap_codes(
                array,
                variable=variable.default,
                limits=_WIND_LIMITS,
                option=variable.inline,
                dates=stamps,
            )
        _check_inline_values(variable, array)
        values[variable.inline] = array
    return _Wind(stamps, values)


def _select(wind: _Wind, first_year: int | None, last_year: int | None) -> _Wind:
    """Keep the observations of the calendar years ``first_year`` to ``last_year``.

    Raises
    ------
    CalculationError
        If no speed is known at all (``no_values``) or in the years
        (``no_values_in_period``).
    """
    known = np.isfinite(wind.values[_SPEED.inline])
    if not known.any():
        raise CalculationError(
            f"All {known.size} speeds of the series are missing; nothing to analyse",
            details={"reason": "no_values", "n_values": int(known.size)},
            hint="Check the columns: the speed holds no numbers.",
        )
    years = stats.calendar_years(wind.times)
    keep = np.ones(years.size, dtype=bool)
    if first_year is not None:
        keep &= years >= first_year
    if last_year is not None:
        keep &= years <= last_year
    if not (keep & known).any():
        present = years[known]
        raise CalculationError(
            f"No speed in the years {first_year} to {last_year}",
            details={
                "reason": "no_values_in_period",
                "first_year": first_year,
                "last_year": last_year,
                "available": [int(present.min()), int(present.max())],
            },
            hint="Choose years that the series covers.",
        )
    if keep.all():
        return wind
    return _Wind(
        wind.times[keep], {key: array[keep] for key, array in wind.values.items()}
    )


# --- notices and the drawing ----------------------------------------------------------


def _left_out(by: str, tables: Sequence[int | str]) -> list[Notice]:
    if not tables:
        return []
    return [notice("groups_left_out", by=by, tables=list(tables))]


_GUST_PERIOD_MINUTES: Final = 10.0
"""A series with a step up to it holds gusts and mean speeds of its own steps."""


def _in_tens(wind: _Wind, by: str, sectors: int, calm_m_per_s: float) -> list[Notice]:
    """Return the notice of directions given in tens of degrees, if a table has them."""
    directions = wind.values[_DIRECTION.inline]
    if (varied := wind.values.get(_VARIED.inline)) is not None:
        directions = np.where(varied == 1.0, np.nan, directions)
    found = stats.tens_of_degrees(
        wind.times,
        wind.values[_SPEED.inline],
        directions,
        sectors=sectors,
        calm_m_per_s=calm_m_per_s,
        by=by,
    )
    if found is None:
        return []
    return [
        notice(
            "directions_in_tens",
            by=by,
            tables=found.tables,
            sectors=sectors,
            most=found.most,
            fewest=found.fewest,
        )
    ]


def _step_notices(wind: _Wind, by: str) -> list[Notice]:
    """Return the notice of tables that hold observations of different steps."""
    found = stats.changed_step(wind.times, wind.values[_SPEED.inline], by)
    if found is None:
        return []
    return [
        notice(
            "step_changes",
            by=by,
            tables=found.tables,
            shortest_step_min=found.shortest,
            longest_step_min=found.longest,
            first_change=found.first_change,
        )
    ]


def _gust_notices(wind: _Wind, result: stats.WindSpeed) -> list[Notice]:
    """Return the notices of impossible gusts and of a gust period not known."""
    notices = []
    below = [table for table in result.tables if table.gust_below_mean]
    if below:
        notices.append(
            notice(
                "gust_below_mean",
                by=result.by,
                tables=[_key(table) for table in below],
                count=sum(table.gust_below_mean or 0 for table in below),
            )
        )
    step = stats.step_minutes(wind.times)
    if any(table.gust_factor_pairs for table in result.tables) and (
        step is None or step > _GUST_PERIOD_MINUTES
    ):
        notices.append(notice("gust_period_unknown", step_minutes=step))
    return notices


def _key(table: Any) -> int | str:
    for value in (table.year, table.season, table.month):
        if value is not None:
            return value  # type: ignore[no-any-return]
    return "period"


def _panel_title(table: stats.RoseTable, result: stats.WindRose) -> str:
    if table.year is not None:
        return str(table.year)
    if table.season is not None:
        return table.season
    if table.month is not None:
        return _MONTHS[table.month - 1]
    if result.first_year == result.last_year:
        return str(result.first_year)
    return f"{result.first_year}–{result.last_year}"


def _drawing(result: stats.WindRose) -> str:
    """Return the SVG of a rose result, the run's providers' lines under it."""
    lines = current_attribution()
    first = result.first_time[:16].replace("T", " ")
    last = result.last_time[:16].replace("T", " ")
    panels = [
        RosePanel(
            title=_panel_title(table, result),
            sector_centres=result.sector_centres_deg,
            sector_width=result.sector_width_deg,
            shares=table.shares,
            calm_share=table.calm_share,
            variable_share=table.variable_share,
            total=table.total,
        )
        for table in result.tables
    ]
    return rose_svg(
        panels,
        class_bounds_m_per_s=result.class_bounds_m_per_s,
        title="Wind rose",
        subtitle=f"{first} to {last} UTC, {result.sectors} sectors",
        footer=(*lines.lines, *lines.terms_notice),
    )


def _write(text: str, output: Path) -> None:
    """Write the drawing atomically (written aside, then renamed)."""
    try:
        with atomic_output(output) as temporary:
            temporary.write_text(text, encoding="utf-8", newline="\n")
    except OSError as exc:
        raise OutputError(
            f"Cannot write the wind rose {output}: {exc}",
            details={"path": str(output), "reason": "output_unwritable"},
        ) from exc


# --- the commands ---------------------------------------------------------------------


def wind_rose(
    *,
    times: Sequence[str] | None = None,
    speed_m_per_s: Sequence[float] | None = None,
    direction_deg: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    time_column: str | None = None,
    speed_column: str | None = None,
    direction_column: str | None = None,
    direction_variable: Sequence[float] | None = None,
    direction_variable_column: str | None = None,
    years: str | None = None,
    by: Literal["period", "year", "season", "month"] = "period",
    sectors: int = stats.DEFAULT_SECTORS,
    class_bounds_m_per_s: Sequence[float] | None = None,
    calm_m_per_s: float = stats.DEFAULT_CALM_MS,
    output: str | os.PathLike[str] | None = None,
    force: bool = False,
    check: bool = False,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Count the wind rose of a series per table, and draw it (``wind rose``).

    The observations of each table by direction sector and speed class
    (:func:`meteorolog.wind.wind_rose`, Statystyk's ``statystyk.rose``):
    ``sectors`` sectors, sector 0 centred on north; the classes
    ``class_bounds_m_per_s`` (by default the Beaufort scale of WMO-No. 8, Table 5.1)
    from the calm threshold up; a speed below ``calm_m_per_s`` is a calm, counted apart.
    With ``output`` the roses are drawn as one SVG file, the lines of the data's
    providers under them; ``check`` plans the write, and an existing file is
    replaced only with ``force``.

    Parameters
    ----------
    times : list of str, optional
        The instants of the inline observations, ISO 8601, strictly increasing.
    speed_m_per_s, direction_deg : list of float, optional
        The inline mean speeds [m/s] and directions [degrees, where the wind blows
        from]; ``None`` items are missing.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the series, instead of the inline lists.
    time_column, speed_column, direction_column : str, optional
        Its columns; by default ``time``, ``wind_speed`` and ``wind_direction``.
    direction_variable : list of float, optional
        1 for each inline observation whose direction varied, else 0.
    direction_variable_column : str, optional
        Its column; by default ``wind_variable`` when the file has it.
    years : str, optional
        The calendar years (UTC) of the period, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``, by default those of the record.
    by : {"period", "year", "season", "month"}, optional
        The tables, by default one of the period.
    sectors : {8, 16, 36}, optional
        The number of direction sectors, by default 16.
    class_bounds_m_per_s : list of float, optional
        The lower bounds of the speed classes [m/s]; by default the Beaufort scale.
    calm_m_per_s : float, optional
        The calm threshold [m/s], by default 0.5.
    output : str or os.PathLike, optional
        The SVG file to draw the roses to.
    force : bool, optional
        Replace an existing ``output``.
    check : bool, optional
        Return the plan of the write of ``output`` and write nothing.
    attribution : list of str, optional
        The lines of the providers of inline values (Nogat DEV-20).

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~meteorolog.wind.WindRose`, or the plan of a
        ``check``; ``files`` the drawing written.

    Raises
    ------
    InvalidParameterError
        If an option is invalid, the series options are inconsistent or ``output``
        is the input file.
    ConflictError
        If ``output`` exists and ``force`` is not given.
    NotFoundError, InputDataError
        If the file does not exist, cannot be read or lacks a column.
    CalculationError
        If the series or the period has no speed, or every observation is missing.
    OutputError
        If the drawing cannot be written.
    """
    check_choice("by", by, stats.BY_CHOICES)
    bounds = (
        stats.BEAUFORT_BOUNDS_MS
        if class_bounds_m_per_s is None
        else class_bounds_m_per_s
    )
    stats.speed_classes(bounds, calm_m_per_s)
    if sectors not in stats.SECTOR_CHOICES:
        raise InvalidParameterError(
            f"Option 'sectors': {sectors!r} is not one of: 8, 16, 36",
            details={
                "option": "sectors",
                "reason": "not_allowed",
                "allowed": list(stats.SECTOR_CHOICES),
                "value": str(sectors),
            },
            hint="Allowed values: 8, 16, 36.",
        )
    target = None if output is None else Path(os.fspath(output))
    if target is not None:
        refuse_input_as_output(
            target,
            {"input_file": input_file},
            hint="Give another file name for the drawing of the rose.",
        )
    plan = plan_outputs({"output": target}, force=force)
    if check and target is not None:
        return plan_output(plan, tool="meteorolog")
    if (error := conflict_error(plan)) is not None:
        raise error
    cite(attribution)
    wind = _load(
        times=times,
        input_file=input_file,
        time_column=time_column,
        wanted=[
            (_SPEED, speed_m_per_s, speed_column, True),
            (_DIRECTION, direction_deg, direction_column, True),
            (
                _VARIED,
                direction_variable,
                direction_variable_column,
                direction_variable_column is not None,
            ),
        ],
    )
    wind = _select(wind, *year_bounds(years))
    result = stats.wind_rose(
        wind.times,
        wind.values[_SPEED.inline],
        wind.values[_DIRECTION.inline],
        sectors=sectors,
        class_bounds_m_per_s=bounds,
        calm_m_per_s=calm_m_per_s,
        by=by,
        direction_variable=wind.values.get(_VARIED.inline),
    )
    notices = [
        *_left_out(by, result.tables_left_out),
        *_step_notices(wind, by),
        *_in_tens(wind, by, sectors, calm_m_per_s),
    ]
    if target is None:
        return OperationOutput(result, notices)
    _write(_drawing(result), target)
    return OperationOutput(result, notices, files=(target,), replaced=plan.replaced)


def wind_speed(
    *,
    times: Sequence[str] | None = None,
    speed_m_per_s: Sequence[float] | None = None,
    gust_m_per_s: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    time_column: str | None = None,
    speed_column: str | None = None,
    gust_column: str | None = None,
    years: str | None = None,
    by: Literal["period", "year", "season", "month"] = "period",
    percentiles: Sequence[float] | None = None,
    thresholds_m_per_s: Sequence[float] | None = None,
    air_density_kg_per_m3: float = stats.STANDARD_AIR_DENSITY_KGM3,
    gust_factor_min_speed_m_per_s: float = stats.GUST_FACTOR_MIN_SPEED_MS,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Summarise the speeds of a series per table (``wind speed``).

    Per table the count, mean, standard deviation, minimum and maximum with its
    time, the percentiles, the shares at or above ``thresholds_m_per_s``, the mean power
    density, the Weibull fit by maximum likelihood with its mean and power density
    and, with gusts, the highest gust and the mean gust factor
    (:func:`meteorolog.wind.wind_speed`).

    Parameters
    ----------
    times : list of str, optional
        The instants of the inline observations, ISO 8601, strictly increasing.
    speed_m_per_s, gust_m_per_s : list of float, optional
        The inline mean speeds and gusts [m/s]; ``None`` items are missing.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the series, instead of the inline lists.
    time_column, speed_column, gust_column : str, optional
        Its columns; by default ``time``, ``wind_speed`` and ``wind_gust`` (when the
        file has it).
    years : str, optional
        The calendar years (UTC) of the period, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``, by default those of the record.
    by : {"period", "year", "season", "month"}, optional
        The tables, by default one of the period.
    percentiles : list of float, optional
        Percentiles [%], by default 10, 25, 50, 75, 90, 95 and 99.
    thresholds_m_per_s : list of float, optional
        Speed thresholds [m/s], by default 5, 10, 15 and 20.
    air_density_kg_per_m3 : float, optional
        The density of the air, by default 1.225 kg/m³.
    gust_factor_min_speed_m_per_s : float, optional
        The gust factor takes pairs whose mean speed is above it, by default 4 m/s.
    attribution : list of str, optional
        The lines of the providers of inline values (Nogat DEV-20).

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~meteorolog.wind.WindSpeed`.

    Raises
    ------
    InvalidParameterError
        If an option is invalid or the series options are inconsistent.
    NotFoundError, InputDataError
        If the file does not exist, cannot be read or lacks a column.
    CalculationError
        If the series or the period has no speed.
    """
    cite(attribution)
    check_choice("by", by, stats.BY_CHOICES)
    wind = _load(
        times=times,
        input_file=input_file,
        time_column=time_column,
        wanted=[
            (_SPEED, speed_m_per_s, speed_column, True),
            (_GUST, gust_m_per_s, gust_column, gust_column is not None),
        ],
    )
    wind = _select(wind, *year_bounds(years))
    result = stats.wind_speed(
        wind.times,
        wind.values[_SPEED.inline],
        wind.values.get(_GUST.inline),
        percentiles=percentiles,
        thresholds_m_per_s=thresholds_m_per_s,
        air_density_kg_per_m3=air_density_kg_per_m3,
        gust_factor_min_speed_m_per_s=gust_factor_min_speed_m_per_s,
        by=by,
    )
    notices = _left_out(by, result.tables_left_out)
    unfitted = [_key(table) for table in result.tables if table.weibull is None]
    if unfitted:
        notices.append(notice("weibull_not_fitted", by=by, tables=unfitted))
    notices.extend(_step_notices(wind, by))
    notices.extend(_gust_notices(wind, result))
    return OperationOutput(result, notices)


def wind_direction(
    *,
    times: Sequence[str] | None = None,
    speed_m_per_s: Sequence[float] | None = None,
    direction_deg: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    time_column: str | None = None,
    speed_column: str | None = None,
    direction_column: str | None = None,
    direction_variable: Sequence[float] | None = None,
    direction_variable_column: str | None = None,
    years: str | None = None,
    by: Literal["period", "year", "season", "month"] = "period",
    sectors: int = stats.DEFAULT_SECTORS,
    calm_m_per_s: float = stats.DEFAULT_CALM_MS,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Summarise the directions of a series per table (``wind direction``).

    Per table, the calms below ``calm_m_per_s`` left out: the prevailing sector of
    ``sectors`` and its share, the speed-weighted resultant wind with its speed,
    the mean speed and the steadiness, and the mean direction of the unit vectors
    (:func:`meteorolog.wind.wind_direction`, Statystyk's
    ``statystyk.mean_vector``).

    Parameters
    ----------
    times : list of str, optional
        The instants of the inline observations, ISO 8601, strictly increasing.
    speed_m_per_s, direction_deg : list of float, optional
        The inline mean speeds [m/s] and directions [degrees, where the wind blows
        from]; ``None`` items are missing.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the series, instead of the inline lists.
    time_column, speed_column, direction_column : str, optional
        Its columns; by default ``time``, ``wind_speed`` and ``wind_direction``.
    direction_variable : list of float, optional
        1 for each inline observation whose direction varied, else 0.
    direction_variable_column : str, optional
        Its column; by default ``wind_variable`` when the file has it.
    years : str, optional
        The calendar years (UTC) of the period, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``, by default those of the record.
    by : {"period", "year", "season", "month"}, optional
        The tables, by default one of the period.
    sectors : {8, 16, 36}, optional
        The number of direction sectors, by default 16.
    calm_m_per_s : float, optional
        The calm threshold [m/s], by default 0.5.
    attribution : list of str, optional
        The lines of the providers of inline values (Nogat DEV-20).

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~meteorolog.wind.WindDirection`.

    Raises
    ------
    InvalidParameterError
        If an option is invalid or the series options are inconsistent.
    NotFoundError, InputDataError
        If the file does not exist, cannot be read or lacks a column.
    CalculationError
        If the series or the period has no speed, or every observation is missing.
    """
    cite(attribution)
    check_choice("by", by, stats.BY_CHOICES)
    wind = _load(
        times=times,
        input_file=input_file,
        time_column=time_column,
        wanted=[
            (_SPEED, speed_m_per_s, speed_column, True),
            (_DIRECTION, direction_deg, direction_column, True),
            (
                _VARIED,
                direction_variable,
                direction_variable_column,
                direction_variable_column is not None,
            ),
        ],
    )
    wind = _select(wind, *year_bounds(years))
    result = stats.wind_direction(
        wind.times,
        wind.values[_SPEED.inline],
        wind.values[_DIRECTION.inline],
        sectors=sectors,
        calm_m_per_s=calm_m_per_s,
        by=by,
        direction_variable=wind.values.get(_VARIED.inline),
    )
    return OperationOutput(
        result,
        [
            *_left_out(by, result.tables_left_out),
            *_step_notices(wind, by),
            *_in_tens(wind, by, sectors, calm_m_per_s),
        ],
    )
