"""Meteorolog: the climatology of a station, as a Python library, a CLI and servers.

The statistics of a meteorological station's series: the precipitation and air
temperature indices with their normals, the standardized precipitation index, dry
and wet spells, snow cover and Sielianinov's hydrothermal coefficient of a daily
series, cut from Hydrolog 0.12.0 with their history (the group ``climate``), and the
wind of an hourly or ten-minute series (the group ``wind``): the wind rose with its
SVG drawing, the statistics of the speed with its Weibull fit and of the direction
(docs/decisions/001). The general
statistics they rest on come from Statystyk.

The public API is exactly :data:`__all__` (AGI-7.1): the error classes, the error
registry, the five functions that drive any command of the catalog (AGI-2.1) --
:func:`list_commands`, :func:`command_schema`, :func:`validate_command`,
:func:`check_command` and :func:`run_command` -- and the two that write and read its
command lines, :func:`format_command` and :func:`parse_command`. The catalog is
declared once in :data:`TOOL`, from which Szkarpawa makes the command line, the MCP and
REST servers and the agent guides; a program that reads the specs of the formulas, as
Hydrolog's handbook does, reads them from it. The statistics live in their
modules (:mod:`meteorolog.precipitation`, :mod:`meteorolog.spi`,
:mod:`meteorolog.wind`...) and the operation of each command in
:mod:`meteorolog.operations`.

Importing the package reads no files, uses no network and imports no numerical
library: the functions import the catalog when they are first called.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from szkarpawa import (
    ERROR_CODES,
    CalculationError,
    ConflictError,
    ForbiddenPathError,
    InputDataError,
    InvalidParameterError,
    MissingDependencyError,
    NotFoundError,
    OutputError,
    SzkarpawaError,
)

if TYPE_CHECKING:
    from szkarpawa import CommandResult, Document, ParsedCommand

    from meteorolog.tool import TOOL

__version__ = "0.4.2.dev0"
__author__ = "Piotr de Bever"

__all__ = [
    "ERROR_CODES",
    "CalculationError",
    "ConflictError",
    "ForbiddenPathError",
    "InputDataError",
    "InvalidParameterError",
    "MissingDependencyError",
    "NotFoundError",
    "OutputError",
    "SzkarpawaError",
    "TOOL",
    "__version__",
    "check_command",
    "command_schema",
    "format_command",
    "list_commands",
    "parse_command",
    "run_command",
    "validate_command",
]


def __getattr__(name: str) -> Any:
    """Import the catalog when :data:`TOOL` is first used."""
    if name != "TOOL":
        raise AttributeError(f"module 'meteorolog' has no attribute {name!r}")
    from meteorolog.tool import TOOL

    globals()["TOOL"] = TOOL
    return TOOL


def __dir__() -> list[str]:
    """List the public names, :data:`TOOL` among them."""
    return sorted(set(globals()) | set(__all__))


def list_commands(*, limit: int | None = None, cursor: str | None = None) -> Document:
    """List the commands of the catalog.

    Parameters
    ----------
    limit : int, optional
        Commands per page; ``None`` lists all of them.
    cursor : str, optional
        ``page.next_cursor`` of the previous page.

    Returns
    -------
    Document
        The ``meteorolog-command-list/1`` document (``to_dict()``, ``to_json()``).

    Raises
    ------
    InvalidParameterError
        If ``limit`` or ``cursor`` is invalid.

    Examples
    --------
    >>> import meteorolog
    >>> meteorolog.list_commands().to_dict()["schema"]
    'meteorolog-command-list/1'
    """
    from meteorolog.tool import TOOL

    return TOOL.list_commands(limit=limit, cursor=cursor)


def command_schema(command: str, /) -> Document:
    """Describe one command: options, result, effects, rules, examples and errors.

    Parameters
    ----------
    command : str
        Command name (``"climate spi"``) or ``operation_id``
        (``"meteorolog_climate_spi"``).

    Returns
    -------
    Document
        The ``meteorolog-commands/1`` document holding that command.

    Raises
    ------
    NotFoundError
        If the command does not exist; ``details.suggestions`` lists similar names.

    Examples
    --------
    >>> import meteorolog
    >>> meteorolog.command_schema("climate spi").to_dict()["commands"][0]["name"]
    'climate spi'
    """
    from meteorolog.tool import TOOL

    return TOOL.command_schema(command)


def validate_command(command: str, /, **options: Any) -> dict[str, Any]:
    """Validate the options of a command and fill in the defaults, without effects.

    Parameters
    ----------
    command : str
        Command name or ``operation_id``.
    **options
        The options of the command, named as in its catalog entry.

    Returns
    -------
    dict
        The normalized options with the defaults applied.

    Raises
    ------
    NotFoundError
        If the command does not exist.
    InvalidParameterError
        If an option is unknown, missing, of the wrong type or out of range
        (``details.option`` and ``details.reason`` say which).

    Examples
    --------
    >>> import meteorolog
    >>> meteorolog.validate_command("wind rose", input_file="wind.csv")["sectors"]
    16
    """
    from meteorolog.tool import TOOL

    return TOOL.validate_command(command, options)


def check_command(command: str, /, **options: Any) -> CommandResult:
    """Plan a writing command without effects (the plan of ``--check``).

    ``wind rose`` with ``output`` writes its SVG drawing, and the framework's
    ``commands guide`` with ``output`` its guide; the other commands are read-only.

    Parameters
    ----------
    command : str
        Command name or ``operation_id`` of a command that writes a file.
    **options
        The options of the command.

    Returns
    -------
    CommandResult
        The result envelope with ``check`` true.

    Raises
    ------
    InvalidParameterError
        If the command is read-only (it has no plan) or the options are invalid.
    """
    from meteorolog.tool import TOOL

    return TOOL.check_command(command, options)


def run_command(command: str, /, **options: Any) -> CommandResult:
    """Run a command of the catalog and return its result envelope.

    Parameters
    ----------
    command : str
        Command name or ``operation_id``.
    **options
        The options of the command, named as in its catalog entry.

    Returns
    -------
    CommandResult
        The ``meteorolog-result/1`` envelope (``to_dict()``, ``to_json()``).

    Raises
    ------
    SzkarpawaError
        The error of the command, with ``code``, ``details`` and ``hint``.

    Examples
    --------
    >>> import meteorolog
    >>> envelope = meteorolog.run_command(
    ...     "wind rose",
    ...     times=["2026-01-01T00:00:00Z", "2026-01-01T01:00:00Z"],
    ...     speed_m_per_s=[3.2, 0.2],
    ...     direction_deg=[270.0, 90.0],
    ... )
    >>> envelope.to_dict()["result"]["tables"][0]["calm_count"]
    1
    """
    from meteorolog.tool import TOOL

    return TOOL.run_command(command, options)


def format_command(
    command: str,
    options: Mapping[str, Any] | None = None,
    run: Mapping[str, Any] | None = None,
) -> str:
    """Write the canonical command line of a call (AGI-2.1).

    Parameters
    ----------
    command : str
        Command name (``"climate spi"``) or ``operation_id``.
    options : Mapping[str, Any], optional
        The options of the call, named as in the catalog entry (JSON-native values;
        ``None`` is "not given").
    run : Mapping[str, Any], optional
        Run flags: ``json``, ``verbose``, ``quiet`` (booleans) and ``lang``
        (``"pl"`` or ``"en"``).

    Returns
    -------
    str
        ``meteorolog <group> <verb> --option value ...``.

    Examples
    --------
    >>> import meteorolog
    >>> meteorolog.format_command("climate spi", {"scales_months": [1, 3]})
    'meteorolog climate spi --scales-months 1,3'
    """
    from meteorolog.tool import TOOL

    return TOOL.format_command(command, options, run=run)


def parse_command(line: str) -> ParsedCommand:
    """Read a command line of Meteorolog (AGI-2.1).

    Parameters
    ----------
    line : str
        A line of the program, ``meteorolog <group> <verb> --option value ...``.

    Returns
    -------
    ParsedCommand
        The command, its options and its run flags.

    Examples
    --------
    >>> import meteorolog
    >>> meteorolog.parse_command("meteorolog wind rose --sectors 8").command
    'wind rose'
    """
    from meteorolog.tool import TOOL

    return TOOL.parse_command(line)
