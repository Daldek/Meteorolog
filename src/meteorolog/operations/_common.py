"""Helpers shared by the operations: errors about options and the reading of series.

They raise :class:`~szkarpawa.exceptions.InvalidParameterError` with the same
``details`` vocabulary as the catalog's validation (``option`` and ``reason``), so an
error raised by an operation looks like one raised by the catalog. The readers of the
inline lists and of the files of ``climate`` and ``wind`` share :func:`inline_numbers`,
:func:`first_not_increasing` and :func:`has_column`.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from numpy.typing import NDArray
from szkarpawa.exceptions import InputDataError, InvalidParameterError

from meteorolog.catalog.inputs import Table

__all__ = [
    "first_not_increasing",
    "forbid_options",
    "has_column",
    "inline_numbers",
    "option_error",
]


def inline_numbers(
    option: str, values: Sequence[object] | NDArray[Any]
) -> NDArray[np.float64]:
    """Return the ``float64`` array of an inline list; ``None`` is a missing value.

    Raises
    ------
    InvalidParameterError
        If ``values`` is not a non-empty list of finite numbers or ``None``
        (``details.reason`` ``type``).
    """
    try:
        if isinstance(values, str) or any(
            isinstance(item, bool | str) for item in values
        ):
            raise TypeError
        array = np.asarray(
            [math.nan if item is None else item for item in values], dtype=np.float64
        )
    except (TypeError, ValueError):
        raise InvalidParameterError(
            f"Option {option!r}: must be a list of numbers",
            details={"option": option, "reason": "type"},
        ) from None
    if array.ndim != 1 or array.size == 0 or bool(np.isinf(array).any()):
        raise InvalidParameterError(
            f"Option {option!r}: must be a non-empty list of finite numbers",
            details={"option": option, "reason": "type"},
        )
    return array


def first_not_increasing(stamps: NDArray[np.datetime64]) -> int | None:
    """Return the 1-based row of the first date or time not after the one before."""
    if stamps.size < 2:
        return None
    bad = np.flatnonzero(stamps[1:] <= stamps[:-1])
    return int(bad[0]) + 2 if bad.size else None


def has_column(table: Table, name: str) -> bool:
    """Return whether a file has a column, by its name or without its unit.

    Raises
    ------
    InputDataError
        If the name is ambiguous.
    """
    try:
        table.resolve_column(name)
    except InputDataError as exc:
        if exc.details.get("reason") == "missing_column":
            return False
        raise
    return True


def option_error(
    option: str,
    reason: str,
    message: str,
    *,
    hint: str | None = None,
    **details: Any,
) -> InvalidParameterError:
    """Build a validation error about one option.

    Parameters
    ----------
    option : str
        Name of the offending option (``details["option"]``).
    reason : str
        Machine-readable reason (``required``, ``one_of``, ``choice``,
        ``not_applicable``, ``conflict``, ``type``...).
    message : str
        English message.
    hint : str, optional
        One-line remediation suggestion.
    **details
        Further JSON-compatible ``details`` entries.

    Returns
    -------
    InvalidParameterError
        The exception to ``raise``.
    """
    return InvalidParameterError(
        message,
        details={"option": option, "reason": reason, **details},
        hint=hint,
    )


def forbid_options(
    given: Mapping[str, object], *, context: str, hint: str | None = None
) -> None:
    """Fail when an option that does not apply to the chosen variant is given.

    Parameters
    ----------
    given : Mapping[str, object]
        Option values that must be absent (``None``) in this variant.
    context : str
        The variant, for the message (``"hyetograph_type is block"``).
    hint : str, optional
        Remediation suggestion.

    Raises
    ------
    InvalidParameterError
        With ``reason = "not_applicable"`` naming the first option that is given.
    """
    for option, value in given.items():
        if value is not None:
            raise option_error(
                option,
                "not_applicable",
                f"Option {option!r} does not apply when {context}",
                hint=hint,
            )
