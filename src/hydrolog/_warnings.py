"""Warnings of the library with a stable code and structured details (plan D16).

The library reports a non-fatal observation (a value outside the applicability range of
a formula, a short sample...) with ``warnings.warn`` of a :class:`HydrologWarning`. Each
observation has a subclass whose name is its code in CamelCase
(:class:`OutsideApplicability` has the code ``outside_applicability``), and an instance
is made from its details, the values that its English message holds::

    warnings.warn(SmallSample(years=6, minimum=10), stacklevel=2)

``HydrologWarning`` is a ``UserWarning``, so warning filters and
``pytest.warns(UserWarning)`` keep working. Inside an operation
:func:`hydrolog.catalog.capture_warnings` turns a captured warning into a notice with
its code, message and details; the registry :data:`hydrolog.catalog.notices.NOTICES`
lists every code with its level, template and detail keys.

The library imports it. Of Hydrolog it imports only :mod:`hydrolog._deprecation`, for
the old name of a class renamed in 0.11.1, which imports this module only when it warns.
"""

from __future__ import annotations

import re
import warnings
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING, Any, ClassVar, Final, Literal

from hydrolog._deprecation import renamed_attributes

__all__ = [
    "LIBRARY_WARNINGS",
    "MAX_LISTED",
    "Deprecated",
    "DistributionLeftOut",
    "HydrologWarning",
    "IncompleteYears",
    "IntervalNotComputed",
    "IuhPeakUndefined",
    "KsTestApproximate",
    "NegativeQuantiles",
    "OutsideApplicability",
    "OutsideSupport",
    "OutsideUnverifiedRange",
    "PositionsIgnored",
    "ShortRecord",
    "SmallSample",
    "UhModelMismatch",
    "UhSubsteps",
    "UnknownHyetographType",
    "UnreferencedFormula",
    "render",
    "typical_range_fields",
    "warn_outside_applicability",
    "warning_code",
]

MAX_LISTED: Final = 10
"""Items of a list detail that a message names; the rest are counted."""

_WORD_START = re.compile(r"(?<!^)(?=[A-Z])")


def warning_code(category: type[Warning]) -> str:
    """Return the name of a warning class in snake_case.

    Parameters
    ----------
    category : type
        A warning class.

    Returns
    -------
    str
        ``"user_warning"`` for ``UserWarning``, ``"outside_applicability"`` for
        :class:`OutsideApplicability`.
    """
    return _WORD_START.sub("_", category.__name__).lower()


def _shown(value: Any) -> Any:
    """Write a list or tuple as its items joined by ", " (the first ``MAX_LISTED``)."""
    if not isinstance(value, list | tuple):
        return value
    text = ", ".join(str(item) for item in value[:MAX_LISTED])
    hidden = len(value) - MAX_LISTED
    return f"{text}, and {hidden} more" if hidden > 0 else text


def render(template: str, details: Mapping[str, Any]) -> str:
    """Write a message from its template and details.

    Parameters
    ----------
    template : str
        English message with ``str.format`` fields named after the details; a field
        may have a conversion or a format spec (``{name!r}``, ``{tc_min:g}``).
    details : Mapping
        The values of the fields. A list or tuple is written as its items joined by
        ``", "``, at most :data:`MAX_LISTED` of them followed by ``", and N more"``;
        any other value is formatted as it is.

    Returns
    -------
    str
        The message.

    Raises
    ------
    KeyError
        If the template names a field that is not in ``details``.

    Examples
    --------
    >>> render("Gauges were not used: {stations}.", {"stations": ["A", "B"]})
    'Gauges were not used: A, B.'
    >>> render("tc = {tc_min:g} min", {"tc_min": 90.0})
    'tc = 90 min'
    >>> render("Years {years}", {"years": list(range(2001, 2013))})
    'Years 2001, 2002, 2003, 2004, 2005, 2006, 2007, 2008, 2009, 2010, and 2 more'
    """
    return template.format(**{key: _shown(value) for key, value in details.items()})


class HydrologWarning(UserWarning):
    """A non-fatal observation of the library, with a stable code and its details.

    The base of one subclass per code. A subclass sets the class attributes
    ``template`` and ``keys`` (and ``level`` when it is not ``"warning"``); an instance
    is made from exactly the details named by ``keys``, as keyword arguments, and its
    message is :meth:`message_of` them: the template filled with them (:func:`render`),
    or a wording of the subclass's own for a form the template cannot word (a range
    with one end of :class:`OutsideApplicability`). The registry of notices words a
    notice of the code by the same method. An instance pickles and copies.

    An instance is also made from its message alone, as ``warnings.warn(text, kind)``
    and ``warnings.warn_explicit(text, kind, ...)`` make it: code that records
    warnings and issues them again by their text and class does so (numba's
    ``WarningsFixer``, whose ``catch_warnings`` is process-wide and so may record a
    warning of another thread). Such a warning has its message and no details.

    Parameters
    ----------
    *message : object
        Its message alone, when the warning is made again from it; then no details.
    **details : Any
        The values of the keys of the class.

    Attributes
    ----------
    level : {"info", "warning"}
        Level of the notice that the warning becomes (class attribute).
    template : str
        English message with a field per detail (class attribute).
    keys : tuple of str
        Names of the details (class attribute).
    details : dict
        The details of this warning, in the order of ``keys``; empty for a warning
        made from its message.

    Raises
    ------
    TypeError
        If the details are not exactly ``keys``, details come with a message or more
        than one message is given, or the class is ``HydrologWarning`` itself (it has
        no code).

    Examples
    --------
    >>> warning = SmallSample(years=6, minimum=10)
    >>> warning.code(), warning.details
    ('small_sample', {'years': 6, 'minimum': 10})
    >>> str(warning).split(":")[0]
    'Only 6 year(s) in the sample, fewer than 10'
    >>> again = SmallSample(str(warning))
    >>> str(again) == str(warning), again.details
    (True, {})
    """

    level: ClassVar[Literal["info", "warning"]] = "warning"
    template: ClassVar[str] = ""
    keys: ClassVar[tuple[str, ...]] = ()

    def __init__(self, *message: object, **details: Any) -> None:
        kind = type(self)
        if kind is HydrologWarning:
            raise TypeError(
                "HydrologWarning has no code: warn with one of its subclasses"
            )
        self.details: dict[str, Any] = {}
        self._from_message = bool(message)
        if message:
            if len(message) > 1 or details:
                raise TypeError(
                    f"{kind.__name__} takes its details as keywords, or its message "
                    "alone"
                )
            super().__init__(message[0])
            return
        if set(details) != set(kind.keys):
            expected = ", ".join(kind.keys) or "(none)"
            raise TypeError(
                f"{kind.__name__} takes the details {expected}; "
                f"got {', '.join(details) or '(none)'}"
            )
        self.details = {key: details[key] for key in kind.keys}
        super().__init__(kind.message_of(self.details))

    @classmethod
    def message_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message of a warning of the class with these details.

        Parameters
        ----------
        details : Mapping
            The values of the keys of the class.

        Returns
        -------
        str
            The template filled with them (:func:`render`), unless a subclass words a
            form of its own.
        """
        return render(cls.template, details)

    @classmethod
    def code(cls) -> str:
        """Return the notice code: the class name in snake_case (:func:`warning_code`).

        Returns
        -------
        str
            The code (``"small_sample"`` for :class:`SmallSample`).
        """
        return warning_code(cls)

    def __reduce__(self) -> tuple[Any, ...]:
        """Rebuild the warning from its details or its message (pickle, copy)."""
        if self._from_message:
            return (type(self), self.args)
        return (_restore, (type(self), self.details))


def _restore(kind: type[HydrologWarning], details: dict[str, Any]) -> HydrologWarning:
    """Make a warning of ``kind`` from its details (see ``__reduce__``)."""
    return kind(**details)


class OutsideApplicability(HydrologWarning):
    """A parameter of a formula or a model is outside its applicability range.

    Details: ``method`` (the formula or the model: a time of concentration method,
    ``scs_cn_amc``, a unit hydrograph model, ``lutz``; the ranges are those of
    ``hydrolog._ranges.TYPICAL_RANGES``), ``parameter`` (its argument, the option of
    the command of the formula), ``field`` (the input the value came from: the option
    of the command that was run or the field of the watershed, see
    :func:`typical_range_fields`), ``value`` and the range ``minimum``, ``maximum``
    (in the unit of the parameter; ``None`` for an end without a bound). The notice
    ``outside_applicability`` of Nogat's computation standard (CMP-3.3). A condition
    of the applicability of a formula between its inputs gives this warning too:
    ``parameter`` is then the quantity the condition bounds (the number of
    ``gaugings`` of a rating curve), ``constraint`` the condition's name,
    ``condition`` its text and ``source`` its source; for a parameter outside its own
    range the three are ``None``. A range with one end gives the message of that end.
    """

    template = (
        "{method}: {parameter}={value} is outside its applicability range "
        "[{minimum}, {maximum}]. Results may be unreliable."
    )
    keys = (
        "method",
        "parameter",
        "field",
        "value",
        "minimum",
        "maximum",
        "constraint",
        "condition",
        "source",
    )
    _below: ClassVar[str] = (
        "{method}: {parameter}={value} is below its applicability range, from {minimum}"
    )
    _above: ClassVar[str] = (
        "{method}: {parameter}={value} is above its applicability range, up to "
        "{maximum}"
    )

    @classmethod
    def message_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message: of a range with both ends, or of its one end.

        A range with one end (the other ``None``) says the end it has, and a violated
        condition of a formula adds its text and source.
        """
        if details["minimum"] is not None and details["maximum"] is not None:
            return render(cls.template, details)
        text = render(cls._above if details["minimum"] is None else cls._below, details)
        if details["condition"] is not None:
            text += render(": {condition} ({source})", details)
        return f"{text}. Results may be unreliable."


class OutsideUnverifiedRange(OutsideApplicability):
    """A parameter is outside a typical range that has no published source yet.

    Such a range is kept and marked as to be verified (``verified`` false in
    ``hydrolog._ranges.TYPICAL_RANGES``; the author's decision of 2026-11-04: the given
    parameters of the Nash cascade). The details are those of
    :class:`OutsideApplicability`, ``field`` included, and a filter on that class
    catches this one too; the code and the message say that the range awaits
    verification.
    """

    template = (
        "{method}: {parameter}={value} is outside typical range [{minimum}, "
        "{maximum}], which has no published source and awaits verification. Results "
        "may be unreliable."
    )
    _below: ClassVar[str] = (
        "{method}: {parameter}={value} is below its typical minimum {minimum}"
    )
    _above: ClassVar[str] = (
        "{method}: {parameter}={value} is above its typical maximum {maximum}"
    )


_FIELDS: ContextVar[Mapping[str, str]] = ContextVar("hydrolog_typical_range_fields")


@contextmanager
def typical_range_fields(fields: Mapping[str, str]) -> Iterator[None]:
    """Name the inputs the parameters of :class:`OutsideApplicability` come from.

    Inside the block a warning about the parameter ``name`` has ``field``
    ``fields[name]``; outside every block, or for a parameter that no block names, it
    is the parameter itself. Blocks nest, the inner one first: the time of
    concentration of a watershed names its fields (``length_km`` is
    ``flow_path_length_km``) inside ``hydrograph generate``, which names its options
    (``ct`` is ``snyder_ct``). The names are kept in a context variable, so threads
    and tasks do not see each other's.

    Parameters
    ----------
    fields : Mapping of str to str
        Parameter name to input name.
    """
    token = _FIELDS.set({**_FIELDS.get({}), **fields})
    try:
        yield
    finally:
        _FIELDS.reset(token)


def warn_outside_applicability(
    method: str,
    parameter: str,
    value: float,
    minimum: float | None,
    maximum: float | None,
    *,
    verified: bool = True,
    constraint: str | None = None,
    condition: str | None = None,
    source: str | None = None,
    stacklevel: int = 2,
) -> None:
    """Warn if ``value`` is outside [minimum, maximum].

    Parameters
    ----------
    method : str
        The formula or the model.
    parameter : str
        Its argument, or the quantity a condition of the formula bounds; ``field`` is
        the input that :func:`typical_range_fields` names for it, else the parameter.
    value : float
        The value.
    minimum, maximum : float or None
        The range, bounds included; ``None`` for an end without a bound.
    verified : bool, optional
        Whether the range has a published source: :class:`OutsideApplicability` if so
        (the default), else :class:`OutsideUnverifiedRange`.
    constraint, condition, source : str or None, optional
        The name, text and source of the condition of the formula's applicability
        that bounds ``parameter``; ``None`` for a parameter outside its own range.
    stacklevel : int, optional
        As in ``warnings.warn``, counted from the caller of this function.
    """
    if (minimum is None or minimum <= value) and (maximum is None or value <= maximum):
        return
    kind = OutsideApplicability if verified else OutsideUnverifiedRange
    warnings.warn(
        kind(
            method=method,
            parameter=parameter,
            field=_FIELDS.get({}).get(parameter, parameter),
            value=value,
            minimum=minimum,
            maximum=maximum,
            constraint=constraint,
            condition=condition,
            source=source,
        ),
        stacklevel=stacklevel + 1,
    )


class UnreferencedFormula(HydrologWarning):
    """A formula has no reference case and no oracle: its result is unverified.

    Nogat's computation standard (CMP-5.1) puts this notice, at level ``info``, on
    every result of a Tier A formula whose spec has the status ``unreferenced``: no
    source publishes a case it could be checked against, and no independent oracle
    exists. Details: the ``formula`` (the name of its spec), its ``title`` and its
    ``formula_version``.
    """

    level = "info"
    template = (
        "{formula}: {title} has no reference case and no oracle, so its result is "
        "not verified against a source (Nogat CMP-5.1)."
    )
    keys = ("formula", "title", "formula_version")


class SmallSample(HydrologWarning):
    """A frequency analysis sample has fewer years than its estimates need.

    Details: ``years`` in the sample and the ``minimum`` number of years.
    """

    template = (
        "Only {years} year(s) in the sample, fewer than {minimum}: the frequency "
        "estimates may be unreliable."
    )
    keys = ("years", "minimum")


class ShortRecord(HydrologWarning):
    """A flood frequency sample is shorter than KZGW (2017) requires.

    Details: ``years`` in the sample and the ``minimum`` number of years.
    """

    template = (
        "KZGW (2017) requires at least {minimum} years of data for flood frequency "
        "analysis; the sample has {years}."
    )
    keys = ("years", "minimum")


class KsTestApproximate(HydrologWarning):
    """The Kolmogorov-Smirnov test of a fitted distribution is approximate.

    The parameters are estimated from the same data, so the critical values do not
    apply. No details.
    """

    template = (
        "Kolmogorov-Smirnov test critical values are invalid when parameters are "
        "estimated from the same data. Use AIC, or A² against the critical values "
        "of its fit (L-moments fits only), for model selection."
    )
    keys = ()


class DistributionLeftOut(HydrologWarning):
    """A fit method gives no parameters of a distribution, which is left out.

    Details: the ``distribution``, the ``fit_method``, the ``reason`` (the
    ``details.reason`` of the fit's error) and the ``cause``, that error's message.
    """

    template = "{cause}; the distribution is left out."
    keys = ("distribution", "fit_method", "reason", "cause")


class OutsideSupport(HydrologWarning):
    """Annual maxima have no density under a fitted distribution.

    Details: the ``distribution``, the ``fit_method`` that fitted it and the annual
    maxima (``values``) outside its support; its log-likelihood is -inf, so its AIC is
    infinite (null in JSON).
    """

    template = (
        "The {distribution} distribution fitted by {fit_method} gives no density to "
        "the annual maxima {values}: its AIC is undefined (null) and it ranks last."
    )
    keys = ("distribution", "fit_method", "values")


class NegativeQuantiles(HydrologWarning):
    """Low-flow quantiles would be negative discharges and are left out (NaN).

    Details: the ``return_periods`` [years] of the quantiles left out and the
    ``zero_return_period`` [years] at which the fitted distribution of the annual
    minima reaches a discharge of 0 (one over its probability of 0 or less).
    """

    template = (
        "The fitted Fisher-Tippett distribution reaches a discharge of 0 once in "
        "{zero_return_period:.4g} years: the quantiles of the return periods "
        "{return_periods} would be negative and are left out (null)."
    )
    keys = ("return_periods", "zero_return_period")


class IntervalNotComputed(HydrologWarning):
    """An interval of an estimate, or one bound of it, is not computed (null).

    The entries of ``intervals`` (ECO-091) whose method, bounds and samples are null,
    or the bounds a discharge or a precipitation cannot take. Details: the ``reason``,
    the ``confidence_levels`` it concerns, the ``distribution`` and ``fit_method`` of
    the fit (``None`` for the median annual flow-duration curve), the
    ``return_periods`` [years] whose bound is null (``below_physical_range`` only, else
    ``None``), and for ``too_few_complete_years`` the ``complete_years`` of the series
    and the ``required_years`` of each level (else ``None``). The reasons:

    - ``fit_method``: the method of moments and least squares have no interval;
    - ``bootstrap_failures``: fewer bootstrap samples of an L-moments fit could be
      refitted than the spec ``quantile_interval_bootstrap`` needs;
    - ``nonregular_fit``: a maximum-likelihood GEV whose likelihood is not regular
      (spec ``quantile_interval_delta``);
    - ``too_few_complete_years``: the median annual flow-duration curve has fewer
      complete hydrological years than its order statistics need at the level;
    - ``below_physical_range``: a bound of a discharge or a precipitation below 0.
    """

    template = (
        "The interval at confidence level(s) {confidence_levels} is not computed "
        "(null): {reason}."
    )
    keys = (
        "reason",
        "confidence_levels",
        "distribution",
        "fit_method",
        "return_periods",
        "complete_years",
        "required_years",
    )
    _texts: ClassVar[Mapping[str, str]] = {
        "fit_method": (
            "The {distribution} distribution fitted by {fit_method} has no "
            "confidence interval (an L-moments fit has the parametric bootstrap, a "
            "maximum-likelihood fit the delta method): its intervals at confidence "
            "level(s) {confidence_levels} are null."
        ),
        "bootstrap_failures": (
            "Too few bootstrap samples of the {distribution} distribution fitted by "
            "{fit_method} could be refitted: its intervals at confidence level(s) "
            "{confidence_levels} are not computed (null)."
        ),
        "nonregular_fit": (
            "The likelihood of the {distribution} distribution fitted by {fit_method} "
            "is not regular at its estimate (a GEV shape xi of -0.5 or less, scipy's "
            "c of 0.5 or more, or an observed information that is not positive "
            "definite): its intervals at confidence level(s) {confidence_levels} are "
            "not computed (null)."
        ),
        "too_few_complete_years": (
            "The median annual flow-duration curve has {complete_years} complete "
            "hydrological year(s); its interval at confidence level(s) "
            "{confidence_levels} needs {required_years}: not computed (null)."
        ),
        "below_physical_range": (
            "Bounds of the {distribution} distribution fitted by {fit_method} at the "
            "return periods {return_periods} and confidence level(s) "
            "{confidence_levels} lie below 0, which a discharge or a precipitation "
            "never takes: they are left out (null)."
        ),
    }

    @classmethod
    def message_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message worded for its ``reason``, else the template."""
        text = cls._texts.get(str(details["reason"]))
        return render(cls.template if text is None else text, details)


class IncompleteYears(HydrologWarning):
    """Hydrological years with a day without a value were skipped.

    Details: ``skipped`` and ``total`` years, the skipped ``years`` and, for each of
    them, ``days_with_data`` and ``days_in_year`` (lists in the order of ``years``).
    """

    template = (
        "Skipped {skipped} of {total} hydrological year(s) that are incomplete (a "
        "value is needed for every day of the year): {years}"
    )
    keys = ("skipped", "total", "years", "days_with_data", "days_in_year")


class UnknownHyetographType(HydrologWarning):
    """A report is configured with a hyetograph type that is not known.

    Details: ``hyetograph_type`` (the configured one) and the ``allowed`` types.
    """

    template = (
        "ReportConfig.hyetograph_type={hyetograph_type!r} is not one of {allowed}. "
        "Report may contain incorrect distribution labels."
    )
    keys = ("hyetograph_type", "allowed")


class UhModelMismatch(HydrologWarning):
    """A report is configured with another unit hydrograph model than the result's.

    Details: ``uh_model`` (the configured one) and ``result_uh_model`` (the model of
    the unit hydrograph of the result, which the report documents).
    """

    template = (
        "ReportConfig.uh_model={uh_model!r} is not the model of the unit hydrograph "
        "of the result ({result_uh_model!r}); the report documents "
        "{result_uh_model!r}."
    )
    keys = ("uh_model", "result_uh_model")


class UhSubsteps(HydrologWarning):
    """The SCS unit hydrograph of a long time step was computed on sub-steps.

    A step beyond its typical range (a share of the time to peak,
    ``hydrolog._ranges.TYPICAL_RANGES``) samples too few ordinates of the
    dimensionless unit hydrograph, which then loses volume (E5b-07). The step is
    divided into the fewest equal sub-steps inside the range, the rain of the step
    spread evenly over them, and the unit hydrograph is read at the step times.
    Details: ``timestep_min``, the longest step of the range ``maximum_min``, the
    number of ``substeps`` and their length ``substep_min``.
    """

    level = "info"
    template = (
        "The time step of {timestep_min:g} min is longer than {maximum_min:.4g} min, "
        "the typical range of the SCS unit hydrograph: it was computed on {substeps} "
        "sub-steps of {substep_min:.4g} min, the rain of each step spread evenly over "
        "them, and read at the step times, so it keeps its volume of 1 mm."
    )
    keys = ("timestep_min", "maximum_min", "substeps", "substep_min")


class IuhPeakUndefined(HydrologWarning):
    """Nash's IUH of n <= 1 reservoirs has no peak after the rainfall.

    Its density decreases from t = 0, where it is 1 / K for n = 1 and unbounded for
    n < 1: the time to peak and the peak ordinate of the spec ``nash_iuh_peak`` are
    undefined, and ``NashIUH`` gives them as None (null). Details: ``n`` and
    ``k_min``.
    """

    template = (
        "Nash's IUH of n = {n:g} reservoirs (K = {k_min:g} min) decreases from the "
        "instant of the rainfall: for n <= 1 it has no peak after it, so its time to "
        "peak and peak ordinate are undefined (null)."
    )
    keys = ("n", "k_min")


class PositionsIgnored(HydrologWarning):
    """The positions of a network's nodes cannot be drawn: its layout is computed.

    The schematic of a network is drawn at the positions of its nodes when every node
    has one and no two share a cell (ADR-0023); otherwise it is laid out as if none had
    one (ADR-0013). Details: the ``reason``, ``partial`` (``node_id`` has no position,
    while another node has one) or ``shared_cell`` (``node_id`` is on the cell of a
    node before it in the order of evaluation), and the ``node_id`` of the first node
    at fault.
    """

    template = (
        "Positions ignored at node {node_id!r} ({reason}): the layout is computed"
    )
    keys = ("reason", "node_id")


class Deprecated(HydrologWarning, DeprecationWarning):
    """A deprecated name was given and taken as the name that replaces it.

    Hydrolog 0.11.1 renamed its public names that held the Polish word ``hietogram``
    (``hyetograph``; Nogat ECO-101): through the 0.11.x line each old name still works
    as its replacement, with this warning. It is a ``DeprecationWarning`` as well, so
    Python's filters treat it as one: hidden by default outside ``__main__``, an error
    under ``-W error::DeprecationWarning``. Details: ``name`` (the old name, as given),
    ``replacement`` (the name to use) and ``removed_in`` (the version that removes the
    old name, or null when none is decided: the field of a network document, which
    people keep in their files).
    """

    template = (
        "{name!r} is deprecated: use {replacement!r}; Hydrolog {removed_in} removes it."
    )
    keys = ("name", "replacement", "removed_in")

    @classmethod
    def message_of(cls, details: Mapping[str, Any]) -> str:
        """Return the message; without ``removed_in`` it names no version."""
        if details.get("removed_in") is None:
            return render("{name!r} is deprecated: use {replacement!r}.", details)
        return render(cls.template, details)


LIBRARY_WARNINGS: Final[tuple[type[HydrologWarning], ...]] = (
    OutsideApplicability,
    OutsideUnverifiedRange,
    SmallSample,
    ShortRecord,
    KsTestApproximate,
    DistributionLeftOut,
    OutsideSupport,
    NegativeQuantiles,
    IntervalNotComputed,
    IncompleteYears,
    UnknownHyetographType,
    UhModelMismatch,
    UhSubsteps,
    IuhPeakUndefined,
    PositionsIgnored,
    UnreferencedFormula,
    Deprecated,
)
"""Every warning class of the library, one per code."""


if not TYPE_CHECKING:
    # UnknownHietogramType, with a warning; any other name is missing at once
    __getattr__ = renamed_attributes(__name__, globals())
