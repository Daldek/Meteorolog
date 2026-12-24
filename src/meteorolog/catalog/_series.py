"""Option declarations shared by the groups that read a station's series.

A series reaches a command either inline (lists of values with their ``dates`` or
``times``) or from a file (``input_file``, an Obserwator export, with column options);
see :mod:`meteorolog.catalog.inputs`. The groups derive their options from these with
:func:`dataclasses.replace`, each with its own wording.

This module is not a command group: the tool does not list it
(:attr:`meteorolog.tool.TOOL.groups`).
"""

from __future__ import annotations

from szkarpawa import MergedOptions, Option, year_range

DATES = Option(
    name="dates",
    type="string_list",
    description_pl=(
        "Daty kolejnych wartości w formacie ISO `RRRR-MM-DD`, ściśle rosnące; tyle "
        "samo co każda lista wartości."
    ),
    description=(
        "Dates of the values in ISO format `YYYY-MM-DD`, strictly increasing; as many "
        "as each list of values."
    ),
)

INPUT_FILE = Option(
    name="input_file",
    type="path",
    path_role="input",
    description_pl=(
        "Plik CSV (przecinek lub średnik, wiersz nagłówka) albo JSON z szeregiem "
        "stacji, np. eksport szeregu z Obserwatora."
    ),
    description=(
        "CSV file (comma or semicolon, header row) or JSON file with the station's "
        "series, e.g. an Obserwator series export."
    ),
)

FIRST_YEAR = Option(
    name="first_year",
    type="integer",
    description_pl="Pierwszy rok okresu; domyślnie pierwszy rok z danymi.",
    description="First year of the period; by default the first year with a value.",
    minimum=1,
)

LAST_YEAR = Option(
    name="last_year",
    type="integer",
    description_pl="Ostatni rok okresu; domyślnie ostatni rok z danymi.",
    description="Last year of the period; by default the last year with a value.",
    minimum=1,
)

YEARS = Option(
    name="years",
    type="years",
    description_pl="Lata okresu; domyślnie wszystkie z danymi.",
    description="The years of the period; by default every year with a value.",
    merges=MergedOptions((FIRST_YEAR, LAST_YEAR), year_range),
)
"""The period of a command, one range; the bounds are its old options."""
