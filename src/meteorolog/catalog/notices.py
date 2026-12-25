"""The registry of Meteorolog's notices: every code its commands put in an envelope.

Every notice of a ``meteorolog-result/1`` envelope has a code of :data:`NOTICES` with
its level, its English template and the keys of its ``details``, so a client words each
notice by its code and falls back to the English ``message``. An operation builds its
notices with :func:`notice`; the statistics of Meteorolog issue no warnings of their
own.

The registry starts with Szkarpawa's own codes (:data:`szkarpawa.FRAMEWORK_NOTICES`:
the ranges of the formulas, ``deprecated``, the REST server's, the warnings of other
libraries), then the codes of the operations: those of Hydrolog 0.12.0's ``meteo``
commands, with their texts, and those of the group ``wind``.
"""

from __future__ import annotations

from typing import Any, Final

from szkarpawa import FRAMEWORK_NOTICES, Notice, NoticeRegistry, NoticeSpec

__all__ = ["NOTICES", "notice"]

_SPECS: Final[tuple[NoticeSpec, ...]] = (
    NoticeSpec(
        "short_reference_period",
        "info",
        "The reference period {first_year}-{last_year} has {years} year(s) with "
        "values; at least {minimum} years are recommended",
        ("years", "first_year", "last_year", "minimum"),
        template_pl=(
            "Okres {first_year}–{last_year} ma wartości w tylu latach: {years}; zaleca "
            "się co najmniej {minimum}"
        ),
    ),
    NoticeSpec(
        "normal_not_computed",
        "warning",
        "A monthly normal of {first_year}-{last_year} needs values in {required} of "
        "its years and the month with the fewest has {years} (WMO-No. 1203, 4.4.2): "
        "that normal, the annual, half-year and season normals made of it (4.3.3) "
        "and the percentages of them are null",
        ("years", "required", "first_year", "last_year"),
        template_pl=(
            "Normalna miesięczna z lat {first_year}–{last_year} wymaga wartości w "
            "{required} z nich, a najuboższy miesiąc ma je w {years} (WMO-No. 1203, "
            "4.4.2): ta normalna, złożone z niej normalne roczna, półroczne i pór roku "
            "(4.3.3) oraz procenty od nich są puste (null)"
        ),
    ),
    NoticeSpec(
        "accumulated_totals",
        "info",
        "{count} values of {column} are accumulated totals of the missing days before "
        "them: they stand for those days in the monthly sums and are missing days in "
        "the daily statistics",
        ("count", "column"),
        template_pl=(
            "Wartości kolumny {column}, które są sumą wcześniejszych dni bez pomiaru "
            "({count}): w sumach miesięcznych zastępują te dni, a w statystykach "
            "dobowych są brakiem"
        ),
    ),
    NoticeSpec(
        "spi_not_fitted",
        "warning",
        "The {scale_months}-month sums of month(s) {months} have no gamma fit (sums "
        "in fewer than 80 % of the years or fewer than 3 positive): their SPI is null",
        ("scale_months", "months"),
        template_pl=(
            "Sumy {scale_months}-miesięczne w miesiącach {months} nie mają dopasowania "
            "gamma (sumy w mniej niż 80 % lat albo mniej niż 3 dodatnie): ich SPI jest "
            "puste (null)"
        ),
    ),
    NoticeSpec(
        "groups_left_out",
        "warning",
        "Every observation of the table(s) {tables} (by {by}) is missing: they are "
        "left out of the result",
        ("by", "tables"),
        template_pl=(
            "W tabelach {tables} (według {by}) brakuje każdej obserwacji: pominięto je "
            "w wyniku"
        ),
    ),
    NoticeSpec(
        "weibull_not_fitted",
        "warning",
        "The table(s) {tables} (by {by}) have fewer than two different speeds above "
        "zero: their Weibull fit is null",
        ("by", "tables"),
        template_pl=(
            "Tabele {tables} (według {by}) mają mniej niż dwie różne prędkości powyżej "
            "zera: ich dopasowanie Weibulla jest puste (null)"
        ),
    ),
    NoticeSpec(
        "step_changes",
        "warning",
        "The months of the table(s) {tables} (by {by}) have different steps, "
        "{shortest_step_min:g} to {longest_step_min:g} min, the first change in "
        "{first_change}: means, shares, percentiles and fits count observations, not "
        "time, so the months of the shorter step weigh more. Choose `years` of one "
        "step",
        (
            "by",
            "tables",
            "shortest_step_min",
            "longest_step_min",
            "first_change",
        ),
        template_pl=(
            "Miesiące w tabelach {tables} (według {by}) mają różny krok, od "
            "{shortest_step_min:g} do {longest_step_min:g} min, pierwsza zmiana: "
            "{first_change}. Średnie, udziały, percentyle i dopasowania liczą "
            "obserwacje, a nie czas, więc miesiące o krótszym kroku ważą więcej. "
            "Wybierz `years` o jednym kroku"
        ),
    ),
    NoticeSpec(
        "directions_in_tens",
        "warning",
        "Every direction of the table(s) {tables} (by {by}) is a multiple of 10 "
        "degrees, and the {sectors} sectors hold {fewest} to {most} of these "
        "directions each: the sectors with more of them, and the prevailing "
        "direction, are favoured. 36 sectors have no such bias",
        ("by", "tables", "sectors", "most", "fewest"),
        template_pl=(
            "Każdy kierunek w tabelach {tables} (według {by}) jest wielokrotnością 10 "
            "stopni, a {sectors} sektorów mieści od {fewest} do {most} takich "
            "kierunków: sektory, które mają ich więcej, i kierunek przeważający są "
            "uprzywilejowane. 36 sektorów nie ma tego błędu"
        ),
    ),
    NoticeSpec(
        "gust_below_mean",
        "warning",
        "{count} gust(s) of the table(s) {tables} (by {by}) are below the mean speed "
        "beside them, which no gust can be (a zero often stands for a gust not "
        "recorded): these pairs are left out of the gust factor",
        ("by", "tables", "count"),
        template_pl=(
            "Porywy w tabelach {tables} (według {by}) mniejsze od średniej prędkości "
            "obok nich ({count}): poryw nie może być mniejszy, a zero często oznacza "
            "poryw nieodnotowany. Te pary pominięto we współczynniku porywistości"
        ),
    ),
    NoticeSpec(
        "gust_period_unknown",
        "info",
        "The gust factor is defined for a gust and a mean speed of the same period "
        "(WMO-No. 8, Volume I, Chapter 5, Annex), which a series with a step above "
        "10 minutes does not show: hourly data often hold the largest gust of the "
        "hour beside a mean of 10 minutes, and their factor is not comparable. Check "
        "the provider's definitions",
        ("step_minutes",),
        template_pl=(
            "Współczynnik porywistości dotyczy porywu i średniej z tego samego okresu "
            "(WMO-No. 8, tom I, rozdział 5, aneks), czego szereg o kroku ponad 10 "
            "minut nie pokazuje: dane godzinowe często mają największy poryw godziny "
            "obok średniej z 10 minut i ich współczynnik nie jest porównywalny. "
            "Sprawdź definicje dostawcy"
        ),
    ),
)

NOTICES: Final[NoticeRegistry] = FRAMEWORK_NOTICES.extended(_SPECS)
"""Every notice code of Meteorolog and its spec (read-only), the framework's first."""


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
        The level of the code, its message (the template filled with the details)
        and the details in the order of the registry (``None`` when the code has
        none).

    Raises
    ------
    ValueError
        If the code is not in :data:`NOTICES`, carries the text of its emitter
        (``own_text``), or the details are not exactly its keys.

    Examples
    --------
    >>> item = notice("spi_not_fitted", scale_months=3, months=[2])
    >>> item.code, item.to_dict()["details"]
    ('spi_not_fitted', {'scale_months': 3, 'months': [2]})
    """
    return NOTICES.notice(code, **details)
