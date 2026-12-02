"""The registry of notice codes, :data:`NOTICES` (plan D16).

Every notice that Hydrolog puts in a ``hydrolog-result/1`` envelope has a code listed
here with its level, its English template and the keys of its ``details``, so that a
client can word each notice by its code (the GUI in Polish) and fall back to the
English ``message``, which is :meth:`NoticeSpec.message` of the details:

* an operation builds its notices with :func:`notice`: the message is the template
  filled with the details (:func:`hydrolog._warnings.render`), and the details are
  next to it in the envelope;
* a warning of the library (a :class:`hydrolog._warnings.HydrologWarning`, class
  ``OutsideApplicability`` for ``outside_applicability``) caught by
  :func:`~hydrolog.catalog.capture_warnings` becomes a notice with the code, message
  and details of its class; the specs of those codes are made from the classes and
  word the details as the class does (``HydrologWarning.message_of``: the template
  filled, or a form of the class's own, such as a range with one end);
* an ``own_text`` code carries the English text of its emitter and no details: the
  notices of the routing models (``tail_extended``...; the routing code is not changed,
  plan D1) and the warnings of other libraries (``user_warning``,
  ``runtime_warning``). Their template only says what such a notice means.

``route network`` starts the message of a node's notice with ``"<node id>: "`` and
gives it ``details.node_id``. A routing model or a library warning has no other
details there.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Final

from hydrolog._deprecation import REMOVED_IN
from hydrolog._warnings import (
    Deprecated,
    DistributionLeftOut,
    HydrologWarning,
    IncompleteYears,
    IntervalNotComputed,
    IuhPeakUndefined,
    KsTestApproximate,
    NegativeQuantiles,
    OutsideApplicability,
    OutsideSupport,
    OutsideUnverifiedRange,
    PositionsIgnored,
    ShortRecord,
    SmallSample,
    UhModelMismatch,
    UhSubsteps,
    UnknownHyetographType,
    UnreferencedFormula,
    render,
)
from hydrolog.catalog.envelope import Notice, NoticeLevel

__all__ = ["NOTICES", "NoticeSpec", "deprecated_notice", "notice"]


@dataclass(frozen=True)
class NoticeSpec:
    """One code of the registry :data:`NOTICES`.

    Parameters
    ----------
    code : str
        Stable ``snake_case`` identifier of the notice.
    level : {"info", "warning"}
        Level of every notice of the code.
    template : str
        English message whose ``{name}`` fields are keys of ``details`` (a list is
        written as its items, at most 10); for an ``own_text`` code, a sentence of what
        such a notice means.
    details : tuple of str, optional
        Keys of the ``details`` that every notice of the code carries (a value may be
        null), by default none.
    own_text : bool, optional
        The notice carries the English text of its emitter and no details, by
        default ``False``.
    warning : type of HydrologWarning or None, optional
        The library warning whose notices these are, which words them
        (:meth:`message`); ``None`` for a code of an operation, by default.
    """

    code: str
    level: NoticeLevel
    template: str
    details: tuple[str, ...] = ()
    own_text: bool = False
    warning: type[HydrologWarning] | None = None

    def message(self, details: Mapping[str, Any]) -> str:
        """Return the English message of a notice of the code with these details.

        Parameters
        ----------
        details : Mapping
            The values of the detail keys of the code.

        Returns
        -------
        str
            The template filled with the details (:func:`hydrolog._warnings.render`),
            or for a library warning the wording of its class
            (``HydrologWarning.message_of``), which words a range with one end of
            ``outside_applicability`` by that end.

        Examples
        --------
        >>> NOTICES["small_sample"].message({"years": 6, "minimum": 10})[:44]
        'Only 6 year(s) in the sample, fewer than 10:'
        >>> range_details = dict.fromkeys(NOTICES["outside_applicability"].details)
        >>> range_details |= {"method": "m", "parameter": "n", "field": "n"}
        >>> range_details |= {"value": 6, "minimum": 12}
        >>> NOTICES["outside_applicability"].message(range_details)
        'm: n=6 is below its applicability range, from 12. Results may be unreliable.'
        """
        if self.warning is not None:
            return self.warning.message_of(details)
        return render(self.template, details)


def _library(warning: type[HydrologWarning]) -> NoticeSpec:
    """Return the spec of a library warning class: its code, level, template, keys."""
    return NoticeSpec(
        warning.code(), warning.level, warning.template, warning.keys, warning=warning
    )


def _own_text(code: str, level: NoticeLevel, meaning: str) -> NoticeSpec:
    """Return the spec of a code whose notices carry their emitter's text."""
    return NoticeSpec(code, level, meaning, own_text=True)


_SPECS: Final[tuple[NoticeSpec, ...]] = (
    NoticeSpec(
        "missing_values_removed",
        "warning",
        "{missing} of {total} values are missing (NaN) and were removed before the "
        "analysis",
        ("missing", "total", "first_date"),
    ),
    NoticeSpec(
        "missing_pairs_removed",
        "warning",
        "{missing} of {total} measurement pairs have a missing value (NaN) and were "
        "removed before the fit",
        ("missing", "total"),
    ),
    NoticeSpec(
        "reference_level_not_computed",
        "warning",
        "The curve of period(s) {periods} gives no finite water level at the reference "
        "discharge of {reference_discharge_m3s:g} m³/s: their "
        "level_at_reference_discharge is null",
        ("periods", "reference_discharge_m3s"),
    ),
    NoticeSpec(
        "implausible_rating_curve",
        "warning",
        "Implausible rating curve(s), b outside 1 to 4 or H₀ below the lowest stage "
        "by more than the range of the stages: {curves} (b = {b}; H₀ = {h0}); the "
        "pairs may mix two stage–discharge relations",
        ("curves", "b", "h0"),
    ),
    NoticeSpec(
        "condition_defaulted",
        "info",
        "No hydrologic condition given for {land_cover!r}: 'fair' was used.",
        ("land_cover",),
    ),
    NoticeSpec(
        "condition_ignored",
        "info",
        "{land_cover!r} has a single CN: condition {condition!r} was ignored.",
        ("land_cover", "condition"),
    ),
    NoticeSpec(
        "tc_not_used",
        "info",
        "tc = {tc_min:g} min is not used by the {uh_model} model.",
        ("tc_min", "uh_model"),
    ),
    NoticeSpec(
        "slopes_from_relief",
        "info",
        "{option} = {given_m_per_m:g} m/m is not used here: the slope is computed "
        "from the relief, {computed_m_per_m:.4g} m/m. Of the given slopes, the time "
        "of concentration takes only the mean slope (NRCS).",
        ("option", "given_m_per_m", "computed_m_per_m"),
    ),
    NoticeSpec(
        "mean_elevation_approximated",
        "info",
        "elevation_mean_m is not given: the mean elevation is approximated by "
        "(elevation_min_m + elevation_max_m) / 2",
    ),
    NoticeSpec(
        "channel_length_defaulted",
        "info",
        "channel_length_km is not given: the channel slope is computed with the "
        "watershed length",
    ),
    NoticeSpec(
        "stations_without_polygon",
        "warning",
        "Gauges without a polygon area were not used: {stations}.",
        ("stations",),
    ),
    NoticeSpec(
        "pmaxtp_attribution",
        "info",
        "Every product of this PMAXTP depth carries the lines of the envelope's "
        "`attribution` and `terms_notice` (give them as `attribution` to the command "
        "the depth goes to); PMAXTP's terms: {terms_url}",
        ("attribution", "terms_url"),
    ),
    NoticeSpec(
        "ia_coefficient_nonstandard",
        "info",
        "ia_coefficient = {ia_coefficient:g}: the standard CN tables (TR-55) are "
        "calibrated for 0.2; other ratios need recalibrated CN values.",
        ("ia_coefficient",),
    ),
    NoticeSpec(
        "empty_area",
        "warning",
        "bbox does not overlap the raster: all counts and areas are zero",
    ),
    _library(IncompleteYears),
    NoticeSpec(
        "single_value_month",
        "warning",
        "Month(s) {months} hold a single value: their standard deviation, coefficient "
        "of variation, skewness and confidence interval are undefined (null)",
        ("months",),
    ),
    NoticeSpec(
        "single_year_month",
        "warning",
        "Month(s) {months} hold values of a single year: the confidence interval of "
        "their mean, built on the means of the month in separate years, is undefined "
        "(null)",
        ("months",),
    ),
    NoticeSpec(
        "homogeneity_rejected",
        "warning",
        "Homogeneity of the series rejected at alpha = {alpha:g} by: {tests}",
        ("tests", "alpha"),
    ),
    NoticeSpec(
        "short_reference_period",
        "info",
        "The reference period {first_year}-{last_year} has {years} year(s) with "
        "values; at least {minimum} years are recommended",
        ("years", "first_year", "last_year", "minimum"),
    ),
    NoticeSpec(
        "zero_flow_threshold",
        "warning",
        "The threshold from the series ({threshold_method}) is a discharge of 0: no "
        "day is below it, so no low-flow sequence is found; the river runs dry",
        ("threshold_method",),
    ),
    NoticeSpec(
        "normal_not_computed",
        "warning",
        "A monthly normal of {first_year}-{last_year} needs values in {required} of "
        "its years and the month with the fewest has {years} (WMO-No. 1203, 4.4.2): "
        "that normal, the annual, half-year and season normals made of it (4.3.3) "
        "and the percentages of them are null",
        ("years", "required", "first_year", "last_year"),
    ),
    NoticeSpec(
        "accumulated_totals",
        "info",
        "{count} values of {column} are accumulated totals of the missing days before "
        "them: they stand for those days in the monthly sums and are missing days in "
        "the daily statistics",
        ("count", "column"),
    ),
    NoticeSpec(
        "spi_not_fitted",
        "warning",
        "The {scale_months}-month sums of month(s) {months} have no gamma fit (sums "
        "in fewer than 80 % of the years or fewer than 3 positive): their SPI is null",
        ("scale_months", "months"),
    ),
    NoticeSpec(
        "years_with_missing_days",
        "warning",
        "{count} of {total} hydrological years have days without a value; their "
        "extremes are included and may be milder than the true ones: {years}",
        ("count", "total", "years"),
    ),
    NoticeSpec(
        "short_years_left_out",
        "info",
        "{count} hydrological year(s) of the period have fewer than {minimum} days "
        "with a value to use and no values of their own: {years}",
        ("count", "minimum", "years"),
    ),
    NoticeSpec(
        "years_without_fit",
        "info",
        "{count} hydrological year(s) of the period have the days with a value a fit "
        "needs but no fit of {harmonics} harmonic(s) of their own: their values are "
        "all equal or leave a gap of {max_gap_days} days or more: {years}",
        ("count", "harmonics", "max_gap_days", "years"),
    ),
    NoticeSpec(
        "undated_extremes",
        "warning",
        "{count} annual extreme(s) have no date in the half-year file and were left "
        "out: {years}",
        ("count", "years"),
    ),
    NoticeSpec(
        "large_result",
        "warning",
        "the result is {size_chars:,} characters, over the {page_chars:,} of a page "
        "that a client reads whole: give `nodes` to return fewer hydrographs, or "
        "`output_dir` to write one table per node",
        ("size_chars", "page_chars"),
    ),
    _library(OutsideApplicability),
    _library(OutsideUnverifiedRange),
    _library(SmallSample),
    _library(ShortRecord),
    _library(KsTestApproximate),
    _library(DistributionLeftOut),
    _library(OutsideSupport),
    _library(NegativeQuantiles),
    _library(IntervalNotComputed),
    _library(UnknownHyetographType),
    _library(UhModelMismatch),
    _library(UhSubsteps),
    _library(IuhPeakUndefined),
    _library(PositionsIgnored),
    _library(UnreferencedFormula),
    _library(Deprecated),
    NoticeSpec(
        "exposed_without_auth",
        "warning",
        "The server listens on {host}, beyond this computer, and has no sign-in: "
        "anyone who reaches {url} can use it. Expose it only behind an "
        "authenticating proxy.",
        ("host", "url"),
    ),
    NoticeSpec(
        "superseded",
        "info",
        "A newer run of the same channel replaced this one.",
    ),
    NoticeSpec(
        "timeout",
        "warning",
        "The run took longer than {timeout_s:g} s and was stopped.",
        ("timeout_s",),
    ),
    NoticeSpec(
        "job_cancelled",
        "info",
        "The job was cancelled at its client's request.",
    ),
    _own_text(
        "user_warning",
        "warning",
        "A warning of another library, in its own words.",
    ),
    _own_text(
        "runtime_warning",
        "warning",
        "A numerical warning (NumPy, SciPy), in its own words.",
    ),
    _own_text(
        "tail_extended",
        "info",
        "The time axis was extended after the last inflow ordinate for the outflow "
        "to settle.",
    ),
    _own_text(
        "lag_interpolated",
        "info",
        "The lag is not a whole number of time steps: the shifted ordinates are "
        "interpolated linearly, which flattens sharp peaks.",
    ),
    _own_text(
        "timestep_refined",
        "info",
        "Each time step was divided into sub-steps that the routing method needs; "
        "the volume balance has a sampling error.",
    ),
    _own_text(
        "substeps_added",
        "info",
        "No number of sub-reaches keeps the routing weights non-negative on this "
        "time step: each step was divided into sub-steps.",
    ),
    _own_text(
        "subreaches_adjusted",
        "info",
        "The number of distance steps of the NRCS rule was changed to keep the "
        "routing weights non-negative.",
    ),
    _own_text(
        "accuracy_limit",
        "info",
        "The grid of the NRCS rule is beyond the accuracy limit of NEH-630: the reach "
        "was routed on a grid inside the limit.",
    ),
    _own_text(
        "diffusion_dominated",
        "warning",
        "No Muskingum-Cunge grid keeps the weights non-negative on this time step: the "
        "reach was routed as linear reservoirs that keep the travel time and the "
        "spread of the diffusion wave, so its attenuation is approximate.",
    ),
    _own_text(
        "tail_truncated",
        "warning",
        "The outflow had not settled to within 0.1 % of the inflow peak at the end of "
        "the series.",
    ),
)

NOTICES: Final[Mapping[str, NoticeSpec]] = MappingProxyType(
    {spec.code: spec for spec in _SPECS}
)
"""Every notice code of Hydrolog and its :class:`NoticeSpec` (read-only).

The codes of operations come first, then those of the library warnings, the GUI
server, other libraries and the routing models.
"""


def notice(code: str, /, **details: Any) -> Notice:
    """Build a notice of a registered code from its details.

    Parameters
    ----------
    code : str
        A code of :data:`NOTICES` that is not ``own_text``.
    **details : Any
        Exactly the detail keys of the code (``NOTICES[code].details``); a value may
        be ``None``.

    Returns
    -------
    Notice
        The level of the code, its message (:meth:`NoticeSpec.message`, the template
        filled with the details) and the details in the order of the registry
        (``None`` when the code has none).

    Raises
    ------
    ValueError
        If the code is not in :data:`NOTICES`, carries the text of its emitter
        (``own_text``), or the details are not exactly its keys.

    Examples
    --------
    >>> item = notice("tc_not_used", tc_min=90.0, uh_model="nash")
    >>> item.message
    'tc = 90 min is not used by the nash model.'
    >>> item.to_dict()["details"]
    {'tc_min': 90.0, 'uh_model': 'nash'}
    """
    spec = NOTICES.get(code)
    if spec is None:
        raise ValueError(f"Unknown notice code {code!r}: it is not in NOTICES")
    if spec.own_text:
        raise ValueError(
            f"Notice {code!r} carries the text of its emitter: build a Notice directly"
        )
    if set(details) != set(spec.details):
        raise ValueError(
            f"Notice {code!r} takes the details {', '.join(spec.details) or '(none)'}; "
            f"got {', '.join(details) or '(none)'}"
        )
    ordered = {key: details[key] for key in spec.details}
    return Notice(spec.level, code, spec.message(ordered), ordered or None)


def deprecated_notice(
    name: str, replacement: str, removed_in: str | None = REMOVED_IN
) -> Notice:
    """Build the notice ``deprecated`` of a former name that a call gave.

    Parameters
    ----------
    name : str
        The former name, as given: a command, an MCP tool or an option.
    replacement : str
        The current name of the same kind.
    removed_in : str or None, optional
        The version that removes the former name (Hydrolog 0.12.0); ``None`` names
        none.

    Returns
    -------
    Notice
        A ``warning`` with the details ``name``, ``replacement`` and ``removed_in``.

    Examples
    --------
    >>> deprecated_notice("precip hietogram", "precip hyetograph").message
    "'precip hietogram' is deprecated: use 'precip hyetograph'; Hydrolog 0.12.0 removes it."
    """  # noqa: E501
    return notice(
        "deprecated", name=name, replacement=replacement, removed_in=removed_in
    )
