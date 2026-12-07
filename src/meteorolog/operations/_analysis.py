"""Helpers shared by the operations of the groups.

Private module (not part of the public operation layer). It holds what the operations
of ``climate`` and ``wind`` need:

* the years of a dated series: ``first_year`` not after ``last_year``
  (:func:`check_years`) and the notice of a period shorter than the recommended 30
  years (:func:`reference_period_notices`);
* the check the catalog applies to a choice (:func:`check_choice`), repeated here
  because the operations are also called directly from Python, without the catalog in
  front of them.
"""

from __future__ import annotations

from collections.abc import Sequence

from szkarpawa.catalog.envelope import Notice
from szkarpawa.exceptions import InvalidParameterError

from meteorolog.catalog.notices import notice

__all__ = [
    "MIN_REFERENCE_YEARS",
    "check_choice",
    "check_years",
    "reference_period_notices",
]

MIN_REFERENCE_YEARS = 30
"""Recommended shortest reference period [years]: a climatological standard normal
(WMO-No. 1203, 2017) and the author's minimum for characteristic values (plan
2026-11-13, D1)."""


def check_choice(option: str, value: str, allowed: Sequence[str]) -> str:
    """Require ``value`` to be one of ``allowed``.

    Parameters
    ----------
    option : str
        Name of the option (reported in ``details``).
    value : str
        Value to check.
    allowed : sequence of str
        Allowed values.

    Returns
    -------
    str
        ``value``, unchanged.

    Raises
    ------
    InvalidParameterError
        If ``value`` is not allowed (``details``: ``option``, ``reason="choice"``,
        ``allowed``, ``value``).
    """
    if value not in allowed:
        listed = ", ".join(allowed)
        raise InvalidParameterError(
            f"Option {option!r}: {value!r} is not one of: {listed}",
            details={
                "option": option,
                "reason": "choice",
                "allowed": list(allowed),
                "value": str(value),
            },
            hint=f"Allowed values: {listed}.",
        )
    return value


def check_years(first_year: int | None, last_year: int | None) -> None:
    """Require ``first_year`` not after ``last_year`` when both are given.

    Raises
    ------
    InvalidParameterError
        If ``first_year > last_year`` (``details``: ``option`` ``first_year``,
        ``reason`` ``range``, ``first_year``, ``last_year``).
    """
    if first_year is not None and last_year is not None and first_year > last_year:
        raise InvalidParameterError(
            f"Option 'first_year' ({first_year}) is after 'last_year' ({last_year})",
            details={
                "option": "first_year",
                "reason": "range",
                "first_year": first_year,
                "last_year": last_year,
            },
            hint="Give the first hydrological year of the period, then the last.",
        )


def reference_period_notices(
    period_years: int, first_year: int, last_year: int
) -> list[Notice]:
    """Return the notice of a reference period shorter than 30 years, if it is.

    Parameters
    ----------
    period_years : int
        Years with a value in the period.
    first_year, last_year : int
        The period.

    Returns
    -------
    list of Notice
        One ``short_reference_period`` notice (level ``info``) when ``period_years``
        is below :data:`MIN_REFERENCE_YEARS`, else none.
    """
    if period_years >= MIN_REFERENCE_YEARS:
        return []
    return [
        notice(
            "short_reference_period",
            years=period_years,
            first_year=first_year,
            last_year=last_year,
            minimum=MIN_REFERENCE_YEARS,
        )
    ]
