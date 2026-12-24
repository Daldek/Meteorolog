"""The option shared by the commands that compute with data of a provider.

A command that takes a provider's data inline (a station's values) cannot see where
they came from: ``attribution`` gives it the lines the providers' terms require (Nogat
DEV-20), which its result then carries (:mod:`meteorolog._attribution`). The lines of an
input file are read without it.

This module is not a command group: the tool does not list it
(:attr:`meteorolog.tool.TOOL.groups`).
"""

from __future__ import annotations

from szkarpawa import Option

ATTRIBUTION = Option(
    name="attribution",
    type="string_list",
    split=False,
    description=(
        "Attribution lines of the providers of the data in the other options (Nogat "
        "DEV-20), e.g. the `attribution` and `terms_notice` of the hand-off or the "
        "export a series came from; on the command line one line per flag. The "
        "result's `attribution` and `terms_notice` carry them, with the lines the "
        "providers' terms add once data are processed. An input file's lines are read "
        "without it."
    ),
    description_pl=(
        "Wiersze przypisania dostawców danych podanych w innych opcjach (Nogat "
        "DEV-20), np. `attribution` i `terms_notice` przekazania albo eksportu, z "
        "którego pochodzi szereg; w wierszu poleceń jeden wiersz na flagę. Przenoszą "
        "je pola `attribution` i `terms_notice` wyniku, z wierszami, które regulaminy "
        "dostawców dodają po przetworzeniu danych. Wiersze pliku wejściowego "
        "Meteorolog czyta sam."
    ),
)
