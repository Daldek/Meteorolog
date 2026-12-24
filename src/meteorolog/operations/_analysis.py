"""Helpers shared by the operations of the groups.

Private module (not part of the public operation layer). It holds what the operations
of ``climate`` and ``wind`` need:

* the notice of a period shorter than the recommended 30 years
  (:func:`reference_period_notices`);
* the check the catalog applies to a choice (:func:`check_choice`), repeated here
  because the operations are also called directly from Python, without the catalog in
  front of them.
"""

from __future__ import annotations

from collections.abc import Sequence

from szkarpawa import InvalidParameterError, Notice

from meteorolog.catalog.notices import notice

__all__ = [
    "MIN_REFERENCE_YEARS",
    "check_choice",
    "reference_period_notices",
]

MIN_REFERENCE_YEARS = 30
"""Recommended shortest reference period [years]: a climatological standard normal
(WMO-No. 1203, 2017) and the minimum for characteristic values."""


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
        If ``value`` is not allowed (``details``: ``option``, ``reason="not_allowed"``,
        ``allowed``, ``value``).
    """
    if value not in allowed:
        listed = ", ".join(allowed)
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
    return value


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
