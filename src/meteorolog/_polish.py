"""The Polish texts of Meteorolog's own errors, by ``details.reason`` (Nogat AGI-9.2).

The command line shows them to a person; the error document stays in English. The
reasons of the options, the files and the tables are Szkarpawa's.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

__all__ = ["ERROR_TEXTS_PL"]

_TIME: Final = (
    "Zapisz czas jak 2026-01-31T13:00:00Z (UTC) albo z przesunięciem strefy, np. +01:00"
)
_SHAPE: Final = "Budowę opisuje --help"

ERROR_TEXTS_PL: Final[Mapping[str, Sequence[tuple[str, str]]]] = {
    "no_values": (
        ("Szereg nie ma ani jednej wartości", "Sprawdź kolumny: nie ma w nich liczb"),
    ),
    "dates_not_increasing": (
        (
            "Opcja {flag}, element {index} (licząc od 0): data {value} nie jest "
            "późniejsza od poprzedniej",
            "Daty szeregu mają rosnąć i nie mogą się powtarzać",
        ),
    ),
    "times_not_increasing": (
        (
            "Plik {path}, wiersz {row}: czas {value} nie jest późniejszy od "
            "poprzedniego",
            "Czasy szeregu mają rosnąć i nie mogą się powtarzać",
        ),
        (
            "Opcja {flag}, element {index} (licząc od 0): czas {value} nie jest "
            "późniejszy od poprzedniego",
            "Czasy szeregu mają rosnąć i nie mogą się powtarzać",
        ),
    ),
    "negative_value": (
        ("Plik {path}, wiersz {row}, kolumna {column}: {value} jest ujemne", ""),
    ),
    "outside_physical_range": (
        (
            "Element {index} (licząc od 0): {value} leży poza zakresem fizycznym "
            "zmiennej {variable}",
            "Sprawdź jednostkę i to, czy nie jest to kod braku danych, np. -999",
        ),
    ),
    "unit_mismatch": (
        (
            "Kolumna {column} pliku {path} jest w jednostce {unit}, której nie da się "
            "przeliczyć na {expected}",
            "Podaj wartości w {expected} i popraw jednostkę w nazwie kolumny",
        ),
    ),
    "thousands_separator": (
        (
            "Plik {path}, kolumna {column}: liczby mają i kropki, i przecinki, więc "
            "{value} w wierszu {row} może mieć separator tysięcy",
            "Zapisz liczby bez separatora tysięcy",
        ),
    ),
    "bad_time": (
        (
            "Plik {path}, wiersz {row}: {value} to nie jest data z godziną",
            _TIME,
        ),
        (
            "Opcja {flag}, pozycja {row}: {value} to nie jest data z godziną",
            _TIME,
        ),
    ),
    "handoff_payload": (
        (
            "Plik przekazania {path} nie zawiera szeregu, lecz {value}",
            "Podaj plik przekazania z szeregiem stacji",
        ),
    ),
    "wrong_type": (("Plik {path}: pole {field} szeregu ma zły typ", ""),),
    "invalid_value": (
        ("Plik {path}: niedozwolona wartość pola {field} szeregu: {value}", ""),
    ),
    "missing_field": (("Plik {path}: brakuje pól szeregu: {fields}", ""),),
    "ragged_columns": (("Plik {path}: kolumny mają różne długości", ""),),
    "shape": (("Plik {path} ma inną budowę niż ta, którą czyta polecenie", _SHAPE),),
    "too_few_wet_days": (
        (
            "Okres odniesienia ma {count} dni z opadem, a percentyle wymagają "
            "{minimum}",
            "Wybierz dłuższy okres odniesienia: --reference-years",
        ),
    ),
}
"""Meteorolog's wordings; a reason that is not here is shown in English."""
