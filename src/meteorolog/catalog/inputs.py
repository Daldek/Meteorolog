"""Inputs from files or inline JSON: the daily and sub-daily series of a station.

Long data must not be pasted by agents, so every operation that takes a series accepts
either inline values or a file. This module turns both into the arrays the statistics
work with:

* :func:`read_table` -- the generic file reader: a CSV or JSON file as a
  :class:`Table` of columns, whose :meth:`Table.numbers`, :meth:`Table.dates` and
  :meth:`Table.times` read a column as numbers, ISO dates or UTC instants;
* :func:`parse_dates` -- a list of inline ISO dates, not necessarily increasing;
* :func:`parse_times` -- a list of inline ISO 8601 instants (the ``time`` of a
  sub-daily series), not necessarily increasing;
* :meth:`Table.read` -- a column as numbers in the unit a command computes in, its
  codes of a gap refused;
* :func:`refuse_gap_codes` -- the check of a series for a provider's code of a
  gap (99.9, -999), which is a number and no value.

Files
-----
CSV (comma or semicolon, detected from the header; UTF-8 with or without BOM; a header
row; quoted fields; CRLF or LF; rows without any content are skipped) and JSON. The CSV
written by Obserwator ``export_series``
(``date,year,P [mm],P_flag,...,attribution,terms_notice`` of a daily series,
``time,year,wind_speed [m/s],wind_speed_flag,wind_speed_tier,...`` of a sub-daily one;
3.0.x and older put ``attribution_source,attribution_processed`` before the lines)
loads without preprocessing.
JSON may be a list of records, an object of equal-length columns, or a plain list of
numbers (one column called ``values``); a missing JSON value is ``null`` (``NaN`` is
not JSON and is rejected). Obserwator's JSON export (``obserwator-series-export/1``) is
read as its CSV: the same columns, each variable with its unit in brackets.

A station's series ``hydrolog-series/1`` (ADR-0020), alone or as the payload of
Archiwista's hand-off ``nogat-handoff/1``, is read as two columns (ADR-0068): ``date``
(``step`` ``day``) or ``year`` (``step`` ``year``) and its ``variable`` (``Q``), its
``null`` values missing (:attr:`Table.series` names them); a hand-off's
``attribution`` and ``terms_notice`` are its lines. A hand-off with another payload is
refused (``details.reason`` ``handoff_payload``). A series may name its ``provider``,
``station_code`` (or ``station``), ``dataset`` and ``interval`` (Nogat DAT); a field the
reader does not know is passed over.

Attribution
-----------
The lines the data providers' terms require travel with the data (Nogat DEV-20.5,
DEV-20.6): the CSV columns ``attribution`` and ``terms_notice`` (one line per cell from
the first data row down, a cell may hold several lines) and the columns
``attribution_source`` and ``attribution_processed`` of the files of Obserwator 3.0.x
and older (3.1.0 no longer writes them, Nogat ECO-082) are not data: :func:`read_table`
leaves them out of the table, keeps their lines in :attr:`Table.attribution` and cites
them for the run (:func:`szkarpawa.cite`). The fields ``attribution`` and
``terms_notice`` of a JSON object (a table of columns, a series or its hand-off) are
cited the same way.

Numbers are read from ``12.5`` or ``12,5`` (decimal comma); an empty cell, ``NaN``,
``NA``, ``N/A``, ``null`` and ``none`` are missing values (``NaN``). A column name is
matched exactly or, when unique, by its name without the ``[unit]`` suffix (``Q``
finds ``Q [m3/s]``). A column of a file that has decimal points and a cell such as
``1,234`` holds separators of thousands and is refused (``thousands_separator``), and
so is one with decimal commas and ``1.234``. Dates are ISO ``YYYY-MM-DD`` (a midnight
time part is ignored).
Instants are ISO 8601 ``YYYY-MM-DDTHH:MM[:SS]`` with ``Z``, an offset (``+01:00``) or
no zone, which is read as UTC with the notice ``assumed_utc`` in a file and refused in
an option (``time_without_zone``, Nogat DAT-3.2); they are kept as UTC to the second.

Units
-----
The ``[unit]`` suffix declares the unit of a column (``P [mm]``, ``Tmax [degF]``), as a
known unit in parentheses does (``P (cm)``), and the ``unit`` of a
``hydrolog-series/1`` that of its variable (:meth:`Table.unit_of`). The values are
converted by Nogat's units table to the unit of the command (:meth:`Table.read`; ``cm``
to mm, ``K`` to degC), or refused when the declared unit does not convert to it
(``details.reason`` ``unit_mismatch``). A column that declares none is in the command's
unit.

Errors
------
A missing file is :class:`~szkarpawa.NotFoundError`; an unreadable or
malformed file (encoding, syntax, missing column, bad number or date) is
:class:`~szkarpawa.InputDataError` with ``details`` ``path`` and ``reason``
(and ``column``, ``row`` -- the 1-based data row -- ``value``, ``available`` where they
apply). A wrong combination of inline arguments is
:class:`~szkarpawa.InvalidParameterError` with ``details.option``.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import json
import math
import numbers
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import (
    Any,
    Final,
    NoReturn,
)

import numpy as np
from numpy.typing import NDArray
from szkarpawa import (
    AssumedUtc,
    InputDataError,
    InvalidParameterError,
    NotFoundError,
    UnknownField,
    cite,
    describe_input,
    notify,
    read_field,
    unknown_fields,
)
from szkarpawa.nogat_formulas import UNITS, Unit, convert

from meteorolog._attribution import (
    CSV_COLUMNS,
    Attribution,
    lines_of_columns,
    lines_of_document,
)

__all__ = [
    "GAP_CODES",
    "HANDOFF_SCHEMA",
    "SERIES_SCHEMA",
    "SeriesColumns",
    "Table",
    "parse_dates",
    "parse_times",
    "read_table",
    "refuse_gap_codes",
]

_NUMBER = re.compile(r"[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?")
_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:[T ]00:00(?::00(?:\.0+)?)?)?")
_TIME = re.compile(
    # Hours 00 to 23: Python 3.15's fromisoformat reads 24:00 as the next midnight.
    r"\d{4}-\d{2}-\d{2}[T ](?:[01]\d|2[0-3]):\d{2}(?::\d{2}(?:\.\d+)?)?"
    r"(?:Z|[+-]\d{2}:?\d{2})?",
    re.IGNORECASE,
)
_UNIT_SUFFIX = re.compile(r"\s*\[([^\]]*)\]\s*$")
_DECLARED_UNIT = re.compile(r"\[([^\]]*)\]\s*$")
_IN_PARENTHESES = re.compile(r"\(([^()]*)\)\s*$")
_THOUSANDS: Final = tuple(
    re.compile(rf"[+-]?[1-9]\d{{0,2}}[{mark}]\d{{3}}") for mark in ",."
)
"""A number whose mark may part its thousands (``1,234``, ``1.234``)."""
_MISSING_TOKENS = frozenset({"", "nan", "na", "n/a", "null", "none"})
_MAX_LISTED = 20
_SHOWN_CHARS = 60


@dataclass(frozen=True)
class _Source:
    """Where a value came from; decides the error class of a failure.

    A file gives :class:`InputDataError` (``details.path``); an inline option gives
    :class:`InvalidParameterError` (``details.option``).
    """

    path: Path | None = None
    option: str | None = None

    def fail(
        self, message: str, *, reason: str, hint: str | None = None, **details: object
    ) -> NoReturn:
        if self.path is not None:
            raise InputDataError(
                f"{self.path}: {message}",
                details={"path": str(self.path), "reason": reason, **details},
                hint=hint,
            )
        raise InvalidParameterError(
            f"Option {self.option!r}: {message}",
            details={"option": self.option, "reason": reason, **details},
            hint=hint,
        )


def _shown(value: object) -> str:
    text = str(value)
    return text if len(text) <= _SHOWN_CHARS else text[: _SHOWN_CHARS - 1] + "…"


def _listed(names: Sequence[str]) -> str:
    shown = ", ".join(names[:_MAX_LISTED])
    return shown + (", ..." if len(names) > _MAX_LISTED else "")


# --- units ----------------------------------------------------------------------------

_UNIT_SPELLINGS: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {
        "in": ("inch", "inches"),
        "degC": ("°c", "c", "deg c", "celsius", "degrees c", "st. c"),
        "degF": ("°f", "f", "deg f", "fahrenheit", "degrees f"),
        "K": ("kelvin",),
        "m/s": ("m s-1", "m s^-1", "m.s-1", "m/sec", "mps"),
        "km/h": ("km h-1", "kmh", "kph", "km/godz", "km/godz."),
        "kn": ("kt", "kts", "knot", "knots"),
        "deg": ("°", "degree", "degrees", "degrees_true", "deg true", "st.", "stopnie"),
    }
)
"""Other spellings of a unit in a header, in lower case."""
_UNITS_BY_TEXT: Final[Mapping[str, Unit]] = MappingProxyType(
    {
        spelling: unit
        for unit in UNITS.values()
        for spelling in (unit.text.lower(), *_UNIT_SPELLINGS.get(unit.text, ()))
    }
)
"""The units of Nogat's table by their texts and other spellings, in lower case."""
_NOT_CONVERTED: Final = frozenset(
    {"mph", "0.1 mm", "0,1 mm", "0.1 °c", "0.1 degc", "0,1 °c", "0,1 degc"}
)
"""Units of weather files that Nogat's table lacks, for a header in parentheses."""
_NOISE_DECIMALS: Final = 9
"""Converted values are rounded to them: 273.15 K, stored as 273.149999..., is 0 degC,
no frost."""


_NAME_ENDS: Final[Mapping[str, tuple[str, str]]] = MappingProxyType(
    {
        **{
            unit.suffix: (unit.text, unit.quantity)
            for unit in UNITS.values()
            if unit.suffix is not None and len(unit.suffix) > 1
        },
        "k": ("K", "temperature"),
        "f": ("degF", "temperature"),
        "kmh": ("km/h", "velocity"),
        "kph": ("km/h", "velocity"),
        "kt": ("kn", "velocity"),
        "kts": ("kn", "velocity"),
        "knots": ("kn", "velocity"),
        "mph": ("mph", "velocity"),
    }
)
"""The ends of a column's name that state a unit, with its quantity (Nogat DEV-8.2)."""


def _unit_of_name(column: str, quantity: str) -> str | None:
    """Return the unit that the end of a column's name states: ``wind_speed_kmh``.

    It counts when it is a unit of ``quantity``, or a rate (``P_mm_per_h``), which no
    name has by chance. ``_m`` and ``_in`` never do: ``P_m`` may be a mean.
    """
    name = column.strip().lower()
    ends = [end for end in _NAME_ENDS if name.endswith(f"_{end}")]
    if not ends:
        return None
    longest = max(ends, key=len)
    text, measured = _NAME_ENDS[longest]
    return text if measured == quantity or "_per_" in longest else None


def _plain(unit: str) -> str:
    """Return the text of a unit without its case, exponents and doubled spaces."""
    text = unit.lower().replace("³", "3").replace("²", "2").replace("⁻¹", "-1")
    return " ".join(text.replace("·", " ").replace("º", "°").split())


# --- reading files --------------------------------------------------------------------


def _file_path(path: str | os.PathLike[str], option: str | None = None) -> Path:
    text = os.fspath(path)
    if not text.strip():
        raise InvalidParameterError(
            "The input file path must not be empty",
            details={"option": option or "input_file", "reason": "empty"},
        )
    return Path(text).expanduser()


def _read_text(path: Path) -> str:
    """Text of a file; UTF-8, a leading BOM is dropped."""
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            return stream.read()
    except FileNotFoundError as exc:
        raise NotFoundError(
            f"Input file not found: {path}",
            details={"path": str(path), "reason": "path_missing"},
            hint="Check the path; a relative path is resolved against the working "
            "directory.",
        ) from exc
    except UnicodeDecodeError as exc:
        raise InputDataError(
            f"{path}: not valid UTF-8 text (byte {exc.start})",
            details={"path": str(path), "reason": "encoding", "position": exc.start},
            hint="Save the file as UTF-8 (with or without BOM).",
        ) from exc
    except OSError as exc:
        # Windows refuses to open a directory with PermissionError
        not_a_file = isinstance(exc, IsADirectoryError | NotADirectoryError)
        if not_a_file or os.path.isdir(path):
            raise InputDataError(
                f"{path} is not a file",
                details={"path": str(path), "reason": "not_a_file"},
            ) from exc
        raise InputDataError(
            f"{path} cannot be read: {exc.strerror or exc}",
            details={"path": str(path), "reason": "unreadable"},
        ) from exc


def _reject_constant(name: str) -> NoReturn:
    raise ValueError(f"{name} is not valid JSON; use null for a missing value")


def _parse_json(path: Path, text: str) -> Any:
    try:
        return json.loads(text, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise InputDataError(
            f"{path}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}",
            details={
                "path": str(path),
                "reason": "invalid_json",
                "line": exc.lineno,
                "column": exc.colno,
            },
        ) from exc
    except ValueError as exc:
        raise InputDataError(
            f"{path}: {exc}", details={"path": str(path), "reason": "invalid_json"}
        ) from exc


def _is_json(path: Path, text: str) -> bool:
    suffix = path.suffix.lower()
    if suffix == ".json":
        return True
    if suffix == ".csv":
        return False
    return text.lstrip()[:1] in ("[", "{")


def _detect_delimiter(header: str) -> str:
    """``,`` or ``;``: the one that splits the header line into more fields."""
    best, best_count = ",", 1
    for candidate in (",", ";"):
        rows = list(csv.reader([header], delimiter=candidate, skipinitialspace=True))
        count = len(rows[0]) if rows else 0
        if count > best_count:
            best, best_count = candidate, count
    return best


@dataclass(frozen=True)
class Table:
    """Columns of a CSV or JSON file.

    Attributes
    ----------
    source : pathlib.Path
        The file the table was read from.
    columns : tuple of str
        Column names in file order (names with surrounding whitespace stripped), the
        attribution columns left out.
    data : dict
        Cells by column name: strings for CSV, JSON values for JSON files. All lists
        have the same length.
    attribution : Attribution
        The providers' lines of the file's attribution columns or fields.
    series : SeriesColumns or None
        The columns of a ``hydrolog-series/1`` document; ``None`` for any other
        file.
    """

    source: Path
    columns: tuple[str, ...]
    data: dict[str, list[Any]]
    attribution: Attribution = Attribution()
    series: SeriesColumns | None = None

    @property
    def n_rows(self) -> int:
        """int: number of data rows."""
        return len(next(iter(self.data.values()), []))

    def describe(self, column: str) -> None:
        """Say that the running command computes from one variable (DAT-4.2, DAT-7.1).

        Parameters
        ----------
        column : str
            The name of its column in the file, ``P`` or ``P [mm]``.
        """
        unit = _UNIT_SUFFIX.search(column)
        describe_input(
            self.source,
            variable=_UNIT_SUFFIX.sub("", column),
            unit=None if unit is None else unit.group(1),
        )

    def resolve_column(self, name: str, *, option: str | None = None) -> str:
        """Find a column by name.

        The name matches a column exactly or, when exactly one column matches, as the
        column name without its ``[unit]`` suffix (``"Q"`` finds ``"Q [m3/s]"``).

        Parameters
        ----------
        name : str
            Requested column name.
        option : str, optional
            Name of the option that gave ``name`` (reported in ``details``).

        Returns
        -------
        str
            The name of the column as it appears in the file.

        Raises
        ------
        InputDataError
            If no column or several columns match; ``details.available`` lists the
            columns.
        """
        if name in self.data:
            return name
        wanted = name.strip()
        matches = [
            column
            for column in self.columns
            if column == wanted or _UNIT_SUFFIX.sub("", column) == wanted
        ]
        if len(matches) == 1:
            return matches[0]
        extra: dict[str, object] = {"column": name, "available": list(self.columns)}
        if option is not None:
            extra["option"] = option
        if matches:
            raise InputDataError(
                f"{self.source}: column {name!r} is ambiguous: {_listed(matches)}",
                details={
                    "path": str(self.source),
                    "reason": "ambiguous_column",
                    **extra,
                },
                hint="Use the full column name.",
            )
        raise InputDataError(
            f"{self.source}: no column {name!r}",
            details={"path": str(self.source), "reason": "missing_column", **extra},
            hint=f"Available columns: {_listed(self.columns)}.",
        )

    def numbers(self, name: str, *, option: str | None = None) -> NDArray[np.float64]:
        """Read a column as numbers.

        Parameters
        ----------
        name : str
            Column name (see :meth:`resolve_column`).
        option : str, optional
            Name of the option that gave ``name``.

        Returns
        -------
        numpy.ndarray
            ``float64`` values; ``NaN`` where the cell is empty or a missing-value
            token.

        Raises
        ------
        InputDataError
            If the column is missing or a cell is not a finite number
            (``details.row``, ``details.value``), or its marks part thousands
            (``thousands_separator``).
        """
        column = self.resolve_column(name, option=option)
        self._refuse_thousands(column)
        values = np.empty(self.n_rows, dtype=np.float64)
        for row, cell in enumerate(self.data[column]):
            try:
                values[row] = _to_float(cell)
            except ValueError:
                raise InputDataError(
                    f"{self.source}: row {row + 1}, column {column!r}: "
                    f"{_shown(cell)!r} is not a number",
                    details={
                        "path": str(self.source),
                        "reason": "bad_number",
                        "column": column,
                        "row": row + 1,
                        "value": _shown(cell),
                    },
                ) from None
        return values

    def _refuse_thousands(self, column: str) -> None:
        """Refuse a column with one mark for its decimals and the other in thousands."""
        cells = [cell for cell in self.data[column] if isinstance(cell, str)]
        if not (any("," in cell for cell in cells) and any("." in c for c in cells)):
            return
        for row, cell in enumerate(self.data[column]):
            text = cell.strip() if isinstance(cell, str) else ""
            if any(mark.fullmatch(text) for mark in _THOUSANDS):
                raise InputDataError(
                    f"{self.source}: column {column!r} has both points and commas in "
                    f"its numbers, so {text!r} of row {row + 1} may be thousands",
                    details={
                        "path": str(self.source),
                        "reason": "thousands_separator",
                        "column": column,
                        "row": row + 1,
                        "value": text,
                    },
                    hint="Write the numbers without a separator of thousands.",
                )

    def unit_of(self, column: str) -> str | None:
        """Return the unit the file declares for a column, ``None`` when it has none.

        A column declares its unit in square brackets at the end of its name (``P
        [mm]``), or in parentheses when they hold a unit (``P (cm)``, not ``wind (10
        m)``); the variable of a ``hydrolog-series/1`` has the document's ``unit``.

        Parameters
        ----------
        column : str
            The name of the column in the file.
        """
        if self.series is not None and column == self.series.value:
            return self.series.unit.strip() or None
        if found := _DECLARED_UNIT.search(column):
            return found[1].strip() or None
        if found := _IN_PARENTHESES.search(column):
            text = _plain(found[1])
            if text in _UNITS_BY_TEXT or text in _NOT_CONVERTED:
                return found[1].strip()
        return None

    def read(
        self,
        name: str,
        *,
        option: str,
        variable: str,
        unit: str,
        also: Sequence[str] = (),
        limits: tuple[float, float] | None = None,
        dates: NDArray[np.datetime64],
    ) -> NDArray[np.float64]:
        """Read a variable in the unit of the command, its codes of a gap refused.

        Parameters
        ----------
        name : str
            Column name (see :meth:`resolve_column`).
        option : str
            Name of the option that gives the column, for the errors.
        variable : str
            The variable, for the error of a code (``"Tmax"``).
        unit : str
            The unit of the command, a text of Nogat's units table (``"degC"``).
        also : sequence of str, optional
            Other texts, in lower case, that are the same as ``unit`` for this variable
            (``"mm/d"`` of a daily precipitation).
        limits : tuple of float, optional
            The lowest and the highest value the variable can have, in ``unit``
            (:func:`refuse_gap_codes`); ``None`` leaves the codes to the caller.
        dates : numpy.ndarray
            The day of each value, or its instant in UTC.

        Returns
        -------
        numpy.ndarray
            ``float64`` values in ``unit``; ``NaN`` where missing.

        Raises
        ------
        InputDataError
            As :meth:`numbers`.
        InvalidParameterError
            ``details.reason`` ``unit_mismatch`` (``unit``, the declared one, and
            ``expected``) if the declared unit does not convert to ``unit``;
            ``gap_code`` if the column holds a code of a gap.
        """
        column = self.resolve_column(name, option=option)
        values = self.numbers(column)
        target = _UNITS_BY_TEXT[unit.lower()]
        source = self._declared(column, target, also, option)
        if limits is not None:
            low, high = (convert(limit, target.name, source.name) for limit in limits)
            refuse_gap_codes(
                values,
                variable=variable,
                limits=(low, high),
                option=option,
                dates=dates,
                path=self.source,
                column=column,
            )
        if source is target:
            return values
        # + 0.0: a rounded -2e-14 is a negative zero
        converted = convert(values, source.name, target.name)
        rounded: NDArray[np.float64] = np.round(converted, _NOISE_DECIMALS) + 0.0
        return rounded

    def _declared(
        self, column: str, target: Unit, also: Sequence[str], option: str
    ) -> Unit:
        """Return the unit of a column: ``target`` when it declares none."""
        declared = self.unit_of(column) or _unit_of_name(column, target.quantity)
        if declared is None or _plain(declared) in also:
            return target
        source = _UNITS_BY_TEXT.get(_plain(declared))
        if source is not None and source.quantity == target.quantity:
            return source
        raise InvalidParameterError(
            f"{self.source}: the column {column!r} is in {declared}, which does not "
            f"convert to {target.text}, the unit of the command",
            details={
                "option": option,
                "reason": "unit_mismatch",
                "unit": declared,
                "expected": target.text,
                "path": str(self.source),
                "column": column,
            },
            hint=f"Give the values in {target.text}, and correct the unit in the "
            "column's name.",
        )

    def dates(self, name: str, *, option: str | None = None) -> NDArray[np.datetime64]:
        """Read a column as ISO dates.

        Parameters
        ----------
        name : str
            Column name (see :meth:`resolve_column`).
        option : str, optional
            Name of the option that gave ``name``.

        Returns
        -------
        numpy.ndarray
            ``datetime64[D]`` values.

        Raises
        ------
        InputDataError
            If the column is missing or a cell is not an ISO date ``YYYY-MM-DD``
            (``details.row``, ``details.value``).
        """
        column = self.resolve_column(name, option=option)
        return _to_dates(self.data[column], _Source(path=self.source), column)

    def times(self, name: str, *, option: str | None = None) -> NDArray[np.datetime64]:
        """Read a column as ISO 8601 instants (the ``time`` of a sub-daily series).

        Parameters
        ----------
        name : str
            Column name (see :meth:`resolve_column`).
        option : str, optional
            Name of the option that gave ``name``.

        Returns
        -------
        numpy.ndarray
            ``datetime64[s]`` instants in UTC.

        Raises
        ------
        InputDataError
            If the column is missing or a cell is not an ISO 8601 instant
            (``details.row``, ``details.value``).
        """
        column = self.resolve_column(name, option=option)
        return _to_times(self.data[column], _Source(path=self.source), column)

    def records(self) -> list[dict[str, Any]]:
        """Return the rows as dictionaries keyed by column name."""
        return [
            {column: self.data[column][row] for column in self.columns}
            for row in range(self.n_rows)
        ]


def _table_from_csv(path: Path, text: str) -> Table:
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise InputDataError(
            f"{path}: the file is empty",
            details={"path": str(path), "reason": "empty"},
        )
    delimiter = _detect_delimiter(lines[0])
    try:
        rows = [
            row
            for row in csv.reader(
                io.StringIO(text, newline=""),
                delimiter=delimiter,
                skipinitialspace=True,
            )
            if any(cell.strip() for cell in row)
        ]
    except csv.Error as exc:
        raise InputDataError(
            f"{path}: invalid CSV: {exc}",
            details={"path": str(path), "reason": "invalid_csv"},
        ) from exc
    header = [cell.strip() for cell in rows[0]]
    named = [name for name in header if name]
    duplicates = sorted({name for name in named if named.count(name) > 1})
    if duplicates:
        raise InputDataError(
            f"{path}: duplicate column names: {', '.join(duplicates)}",
            details={
                "path": str(path),
                "reason": "duplicate_column",
                "columns": duplicates,
            },
            hint="Make the column names unique.",
        )
    keep = [index for index, name in enumerate(header) if name]
    data: dict[str, list[Any]] = {header[index]: [] for index in keep}
    for number, row in enumerate(rows[1:], start=1):
        if len(row) < len(header) or any(cell.strip() for cell in row[len(header) :]):
            raise InputDataError(
                f"{path}: row {number} has {len(row)} cells, the header has "
                f"{len(header)}",
                details={
                    "path": str(path),
                    "reason": "ragged_row",
                    "row": number,
                    "cells": len(row),
                    "expected": len(header),
                },
            )
        for index in keep:
            data[header[index]].append(row[index].strip())
    cited: dict[str, list[Any]] = {
        name: data.pop(name) for name in CSV_COLUMNS if name in data
    }
    return Table(
        source=path,
        columns=tuple(header[index] for index in keep if header[index] not in cited),
        data=data,
        attribution=lines_of_columns(cited),
    )


SERIES_SCHEMA = "hydrolog-series/1"
"""The ``schema`` of a station's series (ADR-0020), read as a table (ADR-0068)."""
HANDOFF_SCHEMA = "nogat-handoff/1"
"""The ``schema`` of Nogat's hand-off, read when its payload is a series (ADR-0068)."""
_SERIES_OPTIONAL: Final = frozenset(
    {"provider", "station_code", "interval", "dataset", "provider_year"}
)
"""What a series may say beside its required fields (DAT-2.1, DAT-3.3): read by their
present or old names, kept out of the statistics, which take the dates as they are."""
EXPORT_SCHEMA: Final = "obserwator-series-export/1"
"""The ``schema`` of Obserwator's ``series export --format json``, read as its CSV."""
_SERIES_FIELDS: Final[Mapping[str, tuple[str, ...]]] = {
    "day": ("schema", "name", "variable", "unit", "step", "dates", "values"),
    "year": (
        "schema",
        "name",
        "variable",
        "unit",
        "step",
        "statistic",
        "year_type",
        "years",
        "values",
    ),
}
_SERIES_CHOICES: Final[Mapping[str, tuple[str, ...]]] = {
    "statistic": ("max", "min"),
    "year_type": ("hydrological", "calendar"),
}
_VARIABLE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")


@dataclass(frozen=True)
class SeriesColumns:
    """The columns of a table read from a ``hydrolog-series/1`` document.

    Attributes
    ----------
    value : str
        The column of the values, named by the document's ``variable``.
    date : str or None
        ``"date"`` for daily values (``step`` ``day``), else ``None``.
    year : str or None
        ``"year"`` for annual values (``step`` ``year``), else ``None``.
    unit : str
        The unit of the values, the document's ``unit``.
    """

    value: str
    date: str | None
    year: str | None
    unit: str


def _series_payload(document: Mapping[str, Any], source: _Source) -> object:
    """Return the series a document is or carries; ``None`` for another document.

    A ``nogat-handoff/1`` must carry a ``hydrolog-series/1``: another payload is
    refused, since no series option reads it.
    """
    kind = document.get("schema")
    if kind == SERIES_SCHEMA:
        return document
    if kind != HANDOFF_SCHEMA:
        return None
    payload = document.get("payload")
    carried = payload.get("schema") if isinstance(payload, Mapping) else None
    if carried != SERIES_SCHEMA:
        source.fail(
            f"the hand-off carries {_shown(carried) if carried else 'no schema'}, "
            f"not a series ({SERIES_SCHEMA})",
            reason="handoff_payload",
            value=_shown(carried),
            hint=(
                "A series option reads a hand-off of a station's series (Archiwista)."
            ),
        )
    return payload


def _origin(document: Mapping[str, Any], payload: object) -> dict[str, str]:
    """Return what a series and its hand-off say of its origin (DAT-7.1).

    The series itself comes first, then the hand-off's ``provenance``.
    """
    provenance = document.get("provenance")
    said = provenance.get("series") if isinstance(provenance, Mapping) else None
    known: dict[str, str] = {}
    for source in (payload, said):
        if not isinstance(source, Mapping):
            continue
        for name in ("provider", "station_code", "dataset", "variable", "unit"):
            value = read_field(source, name)
            if isinstance(value, str):
                known.setdefault(name, value)
        version = source.get("series_version")
        if isinstance(version, str):
            known.setdefault("version", version)
    return known


def _series_field(payload: Mapping[str, Any], name: str, source: _Source) -> str:
    """Return a text field of a series document, refusing anything else."""
    value = payload[name]
    if not isinstance(value, str) or (name == "name" and not value):
        source.fail(
            f"the series' {name!r} must be a{' non-empty' if name == 'name' else ''} "
            "text",
            reason="wrong_type",
            field=name,
        )
    if name == "variable" and not _VARIABLE.fullmatch(value):
        source.fail(
            f"the series' 'variable' {_shown(value)!r} is not a name (a letter, then "
            "letters, digits or _)",
            reason="invalid_value",
            field=name,
            value=_shown(value),
        )
    return value


def _series_list(
    payload: Mapping[str, Any], name: str, item: tuple[type, ...], source: _Source
) -> list[Any]:
    """Return a non-empty list field of a series document whose items are ``item``."""
    cells = payload[name]
    if not isinstance(cells, list) or not cells:
        source.fail(
            f"the series' {name!r} must be a non-empty list",
            reason="wrong_type",
            field=name,
        )
    for index, cell in enumerate(cells):
        if isinstance(cell, bool) or not isinstance(cell, item):
            source.fail(
                f"the series' {name!r}: item {index} is {_shown(cell)!r}",
                reason="wrong_type",
                field=name,
                index=index,
                value=_shown(cell),
            )
    return cells


def _table_from_series(
    path: Path, payload: object, attribution: Attribution, *, handed_off: bool
) -> Table:
    """Read a ``hydrolog-series/1`` as the column ``date`` or ``year`` and its variable.

    The document is checked as its schema (``hydrolog-series-1.schema.json``) checks
    it, with the lengths of its lists, since the run needs it whole. A field the reader
    does not know is passed over (DAT-6.1), with the notice ``unknown_field`` when the
    series is a file of its own, which a person may have written, not a hand-off.
    """
    source = _Source(path=path)
    if not isinstance(payload, Mapping):
        source.fail("the series must be a JSON object", reason="shape")
    step = payload.get("step")
    if not isinstance(step, str) or step not in _SERIES_FIELDS:
        source.fail(
            f"the series' 'step' is {_shown(step)!r}, expected 'day' or 'year'",
            reason="invalid_value",
            field="step",
            value=_shown(step),
        )
    allowed = _SERIES_FIELDS[step]
    unknown = unknown_fields(payload, {*allowed, *_SERIES_OPTIONAL})
    if unknown and not handed_off:
        notify(UnknownField(fields=unknown))
    missing = [name for name in allowed if name not in payload]
    if missing:
        source.fail(
            f"the series of step {step!r} lacks the fields: {_listed(missing)}",
            reason="missing_field",
            fields=missing,
        )
    _series_field(payload, "name", source)
    unit = _series_field(payload, "unit", source)
    variable = _series_field(payload, "variable", source)
    for name, choices in _SERIES_CHOICES.items():
        if name in allowed and payload[name] not in choices:
            source.fail(
                f"the series' {name!r} is {_shown(payload[name])!r}, expected one of "
                f"{', '.join(choices)}",
                reason="invalid_value",
                field=name,
                value=_shown(payload[name]),
            )
    key, kind = ("date", str) if step == "day" else ("year", int)
    keys = _series_list(payload, f"{key}s", (kind,), source)
    values = _series_list(payload, "values", (int, float, type(None)), source)
    if len(keys) != len(values):
        message = f"the series has {len(keys)} {key}s and {len(values)} values"
        if step == "day":
            source.fail(
                message, reason="length_mismatch", dates=len(keys), values=len(values)
            )
        source.fail(
            message, reason="length_mismatch", years=len(keys), values=len(values)
        )
    if variable == key:
        source.fail(
            f"the series' variable {variable!r} is the name of its {key} column",
            reason="duplicate_column",
            columns=[key],
        )
    return Table(
        source=path,
        columns=(key, variable),
        data={key: list(keys), variable: list(values)},
        attribution=attribution,
        series=SeriesColumns(
            value=variable,
            date=key if step == "day" else None,
            year=key if step == "year" else None,
            unit=unit,
        ),
    )


def _export_columns(document: Mapping[str, Any], source: _Source) -> dict[str, Any]:
    """Return the columns of an ``obserwator-series-export/1``, named as in its CSV.

    A variable's column gets its unit in brackets (``Q`` with ``m3/s`` is ``Q [m3/s]``),
    so the unit of the document is read like the one of a CSV header.
    """
    columns, variables = document.get("columns"), document.get("variables")
    if not isinstance(columns, Mapping) or not isinstance(variables, Mapping):
        source.fail(
            f"the {EXPORT_SCHEMA} has no 'columns' or no 'variables'", reason="shape"
        )
    named: dict[str, Any] = {}
    for name, values in columns.items():
        about = variables.get(name)
        unit = about.get("unit") if isinstance(about, Mapping) else None
        named[f"{name} [{unit}]" if unit else str(name)] = values
    return named


def _table_from_json(path: Path, document: Any) -> Table:
    source = _Source(path=path)
    shapes = (
        "a list of records, an object of equal-length columns, a list of numbers or "
        f"a {SERIES_SCHEMA} (alone or in a {HANDOFF_SCHEMA}) or a {EXPORT_SCHEMA}"
    )
    if isinstance(document, list):
        if not document:
            source.fail("the JSON list is empty", reason="empty")
        if all(isinstance(item, Mapping) for item in document):
            columns = tuple(dict.fromkeys(key for item in document for key in item))
            data = {c: [item.get(c) for item in document] for c in columns}
            return Table(source=path, columns=columns, data=data)
        if all(
            item is None or isinstance(item, int | float | str) for item in document
        ) and not any(isinstance(item, bool) for item in document):
            return Table(
                source=path, columns=("values",), data={"values": list(document)}
            )
        source.fail(f"unsupported list content; expected {shapes}", reason="shape")
    if isinstance(document, Mapping):
        attribution = lines_of_document(document)
        payload = _series_payload(document, source)
        if payload is not None:
            describe_input(path, **_origin(document, payload))
            return _table_from_series(
                path, payload, attribution, handed_off=payload is not document
            )
        if document.get("schema") == EXPORT_SCHEMA:
            document = _export_columns(document, source)
        document = {
            key: value
            for key, value in document.items()
            if key not in ("attribution", "terms_notice")
        }
    else:
        attribution = Attribution()
    if (
        isinstance(document, Mapping)
        and document
        and all(isinstance(value, list) for value in document.values())
    ):
        lengths = {len(value) for value in document.values()}
        if len(lengths) != 1:
            source.fail("the columns have different lengths", reason="ragged_columns")
        columns = tuple(str(key) for key in document)
        data = {str(key): list(value) for key, value in document.items()}
        return Table(source=path, columns=columns, data=data, attribution=attribution)
    source.fail(f"unsupported JSON structure; expected {shapes}", reason="shape")


def read_table(path: str | os.PathLike[str]) -> Table:
    """Read a CSV or JSON file into a :class:`Table`.

    Parameters
    ----------
    path : str or os.PathLike
        File to read. ``.json`` is JSON, ``.csv`` is CSV; other suffixes are
        recognized by their first character (``[`` or ``{`` -> JSON).

    Returns
    -------
    Table
        The columns of the file (see the module docstring for the accepted shapes);
        its attribution lines are cited for the run.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If the file cannot be read or parsed, is empty, has duplicate column names or
        ragged rows, is a ``hydrolog-series/1`` that breaks its schema or a
        ``nogat-handoff/1`` that carries no series.
    """
    resolved = _file_path(path)
    text = _read_text(resolved)
    if _is_json(resolved, text):
        table = _table_from_json(resolved, _parse_json(resolved, text))
    else:
        table = _table_from_csv(resolved, text)
    cite(table.attribution)
    return table


# --- codes of a gap -------------------------------------------------------------------

GAP_CODES: Final[tuple[float, ...]] = tuple(
    float("9" * digits + ("." + "9" * decimals if decimals else ""))
    for digits in range(2, 6)
    for decimals in range(4)
)
"""The numbers providers write where they have no value: two to five nines, with up to
three more behind the point (99.9, 999, 9999.9, 99999.999), and the same below zero
(-999). NOAA's Global Surface Summary of the Day says so of its files: "All 9's in a
field (e.g., 99.99 for PRCP) indicates no report or insufficient data"
(https://www.ncei.noaa.gov/data/global-summary-of-the-day/doc/readme.txt). A value is a
code only when it equals the number, never when it is near it."""

_REPEATS: Final = 3
"""The times a code occurs before its frequency tells it from a value."""
_ALONE: Final = 999.0
"""From this code on one occurrence is enough when no other value is half as large: a
day of 999 mm, or a depth of 999 cm, does not come alone in a record of small ones."""


def _mostly_beside(code: NDArray[np.bool_], large: NDArray[np.bool_]) -> bool:
    """Tell whether half the runs of a code or more follow or precede a large value.

    A snow cover of 99 cm that lasts comes from 90 and goes to 95; a gap does not.
    """
    edges = np.diff(code.astype(np.int8), prepend=0, append=0)
    around = np.concatenate(([False], large, [False]))
    beside = around[np.flatnonzero(edges > 0)] | around[np.flatnonzero(edges < 0) + 1]
    return 2 * int(np.count_nonzero(beside)) >= beside.size


def refuse_gap_codes(
    values: NDArray[np.float64],
    *,
    variable: str,
    limits: tuple[float, float],
    option: str,
    dates: NDArray[np.datetime64],
    path: Path | None = None,
    column: str | None = None,
) -> None:
    """Refuse a series that holds a provider's code of a gap (:data:`GAP_CODES`).

    A gap of a series is an empty cell or an absent date, which every command knows how
    to treat; a code is a number, which would be computed with. Two questions decide
    (ADR-003):

    * Can the variable have the value? A code outside ``limits``, the extremes ever
      measured, is refused.
    * Does the series hold values like it? A code inside them (a day of 99.9 mm, a snow
      cover of 99 cm) is refused when it occurs three times or more and more often than
      the other values within a tenth of it together; from 999 on also when it occurs
      once and no other value is half as large. It is kept when half its runs or more
      stand beside a value at least half as large, the missing days between left aside.

    Parameters
    ----------
    values : numpy.ndarray
        The values, ``NaN`` where missing.
    variable : str
        The variable, for the error (``"Tmax"``).
    limits : tuple of float
        The lowest and the highest value the variable can have.
    option : str
        The option that gave the values, for the error.
    dates : numpy.ndarray
        The day of each value, or its instant in UTC.
    path : pathlib.Path, optional
        The file the values come from, with their ``column``.
    column : str, optional
        The column of ``path``.

    Raises
    ------
    InvalidParameterError
        ``details.reason`` ``gap_code`` with ``variable``, ``value`` (the code),
        ``count``, ``first_row`` (from 1) and ``first_date``, of instants
        ``first_time``.

    Examples
    --------
    >>> days = np.arange("2024-07-01", "2024-07-05", dtype="datetime64[D]")
    >>> rain = {"variable": "P", "limits": (0.0, 1825.0), "option": "precipitation_mm"}
    >>> refuse_gap_codes(np.array([0.0, 99.9, 12.0, 0.0]), dates=days, **rain)
    >>> try:
    ...     refuse_gap_codes(np.array([99.9, 99.9, 12.0, 99.9]), dates=days, **rain)
    ... except InvalidParameterError as error:
    ...     print(error.details["reason"], error.details["value"])
    gap_code 99.9
    """
    coded = np.isin(np.abs(values), GAP_CODES)
    if not coded.any():
        return
    low, high = limits
    daily = np.datetime_data(dates.dtype)[0] == "D"
    known = ~np.isnan(values)
    for code in np.unique(values[coded]).tolist():
        same = values == code
        rows = np.flatnonzero(same)
        if low <= code <= high:
            half = ~coded & (values >= code / 2.0)
            near = half & (np.abs(values - code) <= code / 10.0)
            alone = code >= _ALONE and not half.any()
            repeats = rows.size >= _REPEATS and rows.size > np.count_nonzero(near)
            if not (alone or repeats) or _mostly_beside(same[known], half[known]):
                continue
        first = int(rows[0])
        when = str(dates[first]) if daily else f"{dates[first]}Z"
        origin = f"Option {option!r}" if path is None else f"{path}, column {column!r}"
        placed = {} if path is None else {"path": str(path), "column": column}
        raise InvalidParameterError(
            f"{origin}: {rows.size} value(s) of {variable} equal {code:.10g}, a code "
            f"of a gap and no measurement, the first {'on' if daily else 'at'} {when}",
            details={
                "option": option,
                "reason": "gap_code",
                "variable": variable,
                "value": code,
                "count": int(rows.size),
                "first_row": first + 1,
                "first_date" if daily else "first_time": when,
                **placed,
            },
            hint="Where there is no value, leave the cell empty or the row out.",
        )


# --- cell conversion ------------------------------------------------------------------


def _to_float(cell: object) -> float:
    """Parse the number of a cell (``NaN`` if missing); ``ValueError`` if malformed."""
    if cell is None:
        return math.nan
    if isinstance(cell, bool):
        raise ValueError("boolean is not a number")
    if isinstance(cell, numbers.Real):
        try:
            value = float(cell)
        except OverflowError as exc:
            raise ValueError("number out of range") from exc
        if math.isinf(value):
            raise ValueError("infinite number")
        return value
    if isinstance(cell, str):
        text = cell.strip()
        if text.lower() in _MISSING_TOKENS:
            return math.nan
        if not _NUMBER.fullmatch(text):
            raise ValueError("not a number")
        value = float(text.replace(",", "."))
        if math.isinf(value):
            raise ValueError("number out of range")
        return value
    raise ValueError("not a number")


def _to_dates(
    cells: Sequence[object], source: _Source, column: str | None
) -> NDArray[np.datetime64]:
    """``datetime64[D]`` array of ISO date cells (strings or ``datetime.date``)."""
    iso: list[str] = []
    for row, cell in enumerate(cells):
        text: str | None = None
        if isinstance(cell, dt.datetime):
            if cell.time() == dt.time(0):
                text = cell.date().isoformat()
        elif isinstance(cell, dt.date):
            text = cell.isoformat()
        elif isinstance(cell, np.datetime64):
            text = str(cell.astype("datetime64[D]"))
        elif isinstance(cell, str):
            match = _DATE.fullmatch(cell.strip())
            if match:
                try:
                    dt.date(*(int(part) for part in match.groups()))
                except ValueError:
                    match = None
            text = cell.strip()[:10] if match else None
        if text is None:
            where = f"row {row + 1}" + (f", column {column!r}" if column else "")
            source.fail(
                f"{where}: {_shown(cell)!r} is not an ISO date YYYY-MM-DD",
                reason="bad_date",
                hint="Dates must look like 2024-02-29.",
                row=row + 1,
                value=_shown(cell),
                **({"column": column} if column else {}),
            )
        iso.append(text)
    return np.array(iso, dtype="datetime64[D]")


def _to_times(
    cells: Sequence[object], source: _Source, column: str | None
) -> NDArray[np.datetime64]:
    """``datetime64[s]`` UTC instants of ISO 8601 cells (or ``datetime`` objects).

    A text without a zone is read as UTC, with the notice ``assumed_utc``; in an option
    it is refused (DAT-3.2). Fractions of a second are dropped.
    """
    seconds: list[int] = []
    assumed = 0
    for row, cell in enumerate(cells):
        instant: dt.datetime | None = None
        if isinstance(cell, dt.datetime):
            instant = cell
        elif isinstance(cell, np.datetime64):
            instant = cell.astype("datetime64[s]").item()
        elif isinstance(cell, str) and _TIME.fullmatch(cell.strip()):
            text = cell.strip()
            if text[-1] in "zZ":
                text = text[:-1] + "+00:00"
            try:
                instant = dt.datetime.fromisoformat(text)
            except ValueError:
                instant = None
            else:
                assumed += instant.tzinfo is None
        if instant is None:
            where = f"row {row + 1}" + (f", column {column!r}" if column else "")
            source.fail(
                f"{where}: {_shown(cell)!r} is not an ISO 8601 instant "
                "YYYY-MM-DDTHH:MM:SSZ",
                reason="bad_time",
                hint="Instants must look like 2026-01-31T13:00:00Z (UTC) or carry "
                "an offset such as +01:00.",
                row=row + 1,
                value=_shown(cell),
                **({"column": column} if column else {}),
            )
        if source.path is None and isinstance(cell, str) and instant.tzinfo is None:
            source.fail(
                f"row {row + 1}: the instant {_shown(cell)!r} has no zone",
                reason="time_without_zone",
                hint="Write UTC with Z, such as 2026-01-31T13:00:00Z, or an offset.",
                row=row + 1,
                value=_shown(cell),
            )
        if instant.tzinfo is not None:
            instant = instant.astimezone(dt.UTC).replace(tzinfo=None)
        seconds.append(int((instant.replace(microsecond=0) - _EPOCH).total_seconds()))
    if assumed:
        notify(AssumedUtc(column=column or "time", count=assumed))
    return np.array(seconds, dtype="datetime64[s]")


_EPOCH: Final = dt.datetime(1970, 1, 1)


def parse_dates(
    dates: Sequence[object] | NDArray[Any], *, option: str = "dates"
) -> NDArray[np.datetime64]:
    """Read a list of inline ISO dates; they need not increase.

    Parameters
    ----------
    dates : sequence of str
        ISO dates ``YYYY-MM-DD`` (``datetime.date`` objects and ``datetime64`` arrays
        are accepted too).
    option : str, optional
        The option that gave them, for ``details.option``.

    Returns
    -------
    numpy.ndarray
        ``datetime64[D]`` dates.

    Raises
    ------
    InvalidParameterError
        If ``dates`` is not a list or an item is not an ISO date.
    """
    source = _Source(option=option)
    if isinstance(dates, str) or not isinstance(dates, Sequence | np.ndarray):
        source.fail("must be a list of ISO dates", reason="wrong_type")
    cells = dates.tolist() if isinstance(dates, np.ndarray) else list(dates)
    return _to_dates(cells, source, None)


def parse_times(
    times: Sequence[object] | NDArray[Any], *, option: str = "times"
) -> NDArray[np.datetime64]:
    """Read a list of inline ISO 8601 instants; they need not increase.

    Parameters
    ----------
    times : sequence of str
        Instants ``YYYY-MM-DDTHH:MM[:SS]`` with ``Z`` or an offset;
        ``datetime.datetime`` objects (a naive one is UTC) and ``datetime64`` arrays are
        accepted too.
    option : str, optional
        The option that gave them, for ``details.option``.

    Returns
    -------
    numpy.ndarray
        ``datetime64[s]`` instants in UTC.

    Raises
    ------
    InvalidParameterError
        If ``times`` is not a list, or an item is not an ISO 8601 instant or has no
        zone (``time_without_zone``).
    """
    source = _Source(option=option)
    if isinstance(times, str) or not isinstance(times, Sequence | np.ndarray):
        source.fail("must be a list of ISO 8601 instants", reason="wrong_type")
    cells = times.tolist() if isinstance(times, np.ndarray) else list(times)
    return _to_times(cells, source, None)
