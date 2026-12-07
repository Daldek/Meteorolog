"""The lines that the data providers' terms require on every product (Nogat DEV §20).

Meteorolog computes with the station series that Obserwator exports or Archiwista hands
off, data of IMGW-PIB and ČHMÚ whose terms bind every product made with them, so a
result carries, verbatim, the lines below (Nogat's standard, DEV-20.1 to DEV-20.10,
decisions ECO-060, ECO-065 and ECO-068). The table is Hydrolog's (cut from Hydrolog
0.12.0's ``hydrolog._attribution``), so a product of either tool from the same data
carries the same lines.

Meteorolog processes every input it computes with, so a product always has the
processed line of its provider: :class:`Attribution` turns the providers found in an
input into their complete lines, in the order of DEV-20.4 (S, P of IMGW-PIB; PS, PP, M
of PMAXTP; C, CP of ČHMÚ; G of GUGiK; SG of SoilGrids), and the terms lines in the
order of DEV-20.7 (RD, RH, RK). It recognises the lines it knows (a final full stop and
the surrounding blanks ignored; a ČHMÚ credit by its beginning) and carries any other
line verbatim, after the known ones, so no producer's line is ever dropped. The lines
Nogat retired (ECO-065) are read as what they stood for.

The tool declares :meth:`Attribution.from_lines` as its ``attribution``
(:attr:`szkarpawa.Tool.attribution`): Szkarpawa collects the lines of a run with it,
the readers of input files and the operations :func:`szkarpawa.cite` the lines they
meet (:func:`lines_of_columns`, :func:`lines_of_document`, the option
``attribution``), and the envelope gets the fields ``attribution`` and
``terms_notice``. The module is a leaf (standard library and Szkarpawa's protocol).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Final, Literal, get_args

from szkarpawa import AttributionLike

__all__ = [
    "ATTRIBUTION_COLUMN",
    "CHMU_PROCESSED",
    "CHMU_SOURCE",
    "CSV_COLUMNS",
    "IMGW_PROCESSED",
    "IMGW_SOURCE",
    "PMAXTP_MONOGRAPH",
    "PMAXTP_PROCESSED",
    "PMAXTP_SOURCE",
    "PMAXTP_TERMS_URL",
    "PROVIDERS",
    "SOILGRIDS_SOURCE",
    "TERMS_COLUMN",
    "TERMS_DANEPUBLICZNE",
    "TERMS_HYDRO",
    "TERMS_PMAXTP",
    "Attribution",
    "Provider",
    "lines_of_columns",
    "lines_of_document",
]

Provider = Literal["imgw", "imgw_hydro", "pmaxtp", "chmu", "soilgrids"]
"""A provider whose terms Meteorolog knows: IMGW-PIB's public data
(danepubliczne.imgw.pl), its hydrological service (hydro.imgw.pl), the PMAXTP project,
ČHMÚ's open data, ISRIC's SoilGrids."""
PROVIDERS: Final[tuple[str, ...]] = get_args(Provider)
"""The values of :data:`Provider`, in the order of their lines."""

_IMGW: Final = "Instytut Meteorologii i Gospodarki Wodnej – Państwowy Instytut Badawczy"
_IMGW_GENITIVE: Final = (
    "Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu Badawczego"
)
_PMAXTP_PAGE: Final = "https://klimat.imgw.pl/opady-maksymalne"

IMGW_SOURCE: Final = f"Źródłem pochodzenia danych jest {_IMGW}"
"""S: the source of IMGW-PIB's data (§5 ust. 3 of the terms)."""
IMGW_PROCESSED: Final = f"Dane {_IMGW_GENITIVE} zostały przetworzone"
"""P: the data of IMGW-PIB were processed (§5 ust. 4 of the terms)."""
_HYDRO_TERMS_PAGE: Final = "https://hydro.imgw.pl/#/regulamin"
PMAXTP_SOURCE: Final = f"{IMGW_SOURCE}, dane pochodzą ze strony {_PMAXTP_PAGE}"
"""PS: the source of PMAXTP's data and the project's address (ust. 1 of its terms)."""
PMAXTP_PROCESSED: Final = (
    f"Dane {_IMGW_GENITIVE} pochodzące ze strony {_PMAXTP_PAGE} zostały przetworzone"
)
"""PP: the data of PMAXTP were processed (ust. 2 of its terms)."""
PMAXTP_MONOGRAPH: Final = (
    "„Modele probabilistyczne opadów maksymalnych o określonym czasie trwania i "
    "prawdopodobieństwie przewyższenia – Projekt PMAXTP”, red. Bogdan Ozga-Zieliński, "
    f"{_IMGW}, Warszawa 2022"
)
"""M: the monograph of the PMAXTP project, which its terms require (ust. 1)."""
CHMU_SOURCE: Final = (
    "Źródło danych: Český hydrometeorologický ústav (ČHMÚ), https://opendata.chmi.cz, "
    "licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"
)
"""C: the creator, the address of the material and the licence with its link."""
CHMU_PROCESSED: Final = "Dane ČHMÚ zostały przetworzone"
"""CP: ČHMÚ's data were modified (CC BY 4.0, §3(a)(1)(B)), never how (ECO-071)."""
SOILGRIDS_SOURCE: Final = (
    "Źródło: ISRIC – World Soil Information, SoilGrids, licencja CC BY 4.0 "
    "(https://creativecommons.org/licenses/by/4.0/); dane przetworzone"
)
"""SG: the creator, the data, the licence with its link and their processing."""
TERMS_DANEPUBLICZNE: Final = (
    "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations"
)
"""RD: the terms of danepubliczne.imgw.pl."""
TERMS_HYDRO: Final = f"Regulamin serwisu hydrologicznego IMGW-PIB: {_HYDRO_TERMS_PAGE}"
"""RH: the terms of hydro.imgw.pl."""
TERMS_PMAXTP: Final = f"Regulamin danych PMAXTP: {_PMAXTP_PAGE}"
"""RK: the terms of PMAXTP, a dialog on the project's page."""
PMAXTP_TERMS_URL: Final = _PMAXTP_PAGE
"""The page of PMAXTP whose dialog holds its terms."""

ATTRIBUTION_COLUMN: Final = "attribution"
"""The CSV column of the attribution lines (DEV-20.5)."""
TERMS_COLUMN: Final = "terms_notice"
"""The CSV column of the terms notice (DEV-20.5)."""
_SOURCE_COLUMNS: Final = ("attribution_source", "attribution_processed")
"""The columns of the two lines of Obserwator 3.0.x and older, read like
``attribution`` (DEV-20.6): Obserwator 3.1.0 no longer writes them (Nogat ECO-082), but
its earlier exports exist."""
CSV_COLUMNS: Final = (ATTRIBUTION_COLUMN, TERMS_COLUMN, *_SOURCE_COLUMNS)
"""Every column that holds lines, not data."""

_CHMU_CREDIT: Final = "Źródło danych: Český hydrometeorologický ústav (ČHMÚ)"
"""How every ČHMÚ credit begins, whatever its producer wrote after it."""
_OLD_CHMU_PROCESSED: Final = re.compile(r"Dane ČHMÚ zostały przetworzone \(.*\)")
"""CP before ECO-071, which said in parentheses how the data were processed."""
_GUGIK_CREDIT: Final = "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK"
"""How every GUGiK credit (G) begins; it is carried before SG (DEV-20.4)."""
_TERMS_LINE: Final = re.compile(r"Regulamin [^:]+: \S")
"""The form of every terms line, „Regulamin <whose terms>: <address>” (DEV §20)."""
_RETIRED_TERMS_PREFIX: Final = "Regulamin: "
"""How a terms line began before ECO-065, without whose terms it links."""
_RETIRED_PROVIDER_OF: Final[Mapping[str, str]] = {
    "Dane pochodzą z serwisu hydrologicznego IMGW-PIB https://hydro.imgw.pl": (
        "imgw_hydro"
    ),
}
"""H, retired by ECO-065, and the provider it names."""
_RETIRED_TERMS: Final[Mapping[str, str]] = {
    "Regulamin: https://danepubliczne.imgw.pl/regulations": TERMS_DANEPUBLICZNE,
    f"Regulamin: {_HYDRO_TERMS_PAGE}": TERMS_HYDRO,
    f"Regulamin: {_PMAXTP_PAGE}": TERMS_PMAXTP,
}
"""The terms lines of before ECO-065 and the lines that replace them."""
_RETIRED_NOTICE: Final = (
    "Dane IMGW-PIB można wykorzystywać nieodpłatnie do celów prywatnych "
    "(niezarobkowych). Wykorzystanie w działalności gospodarczej, na stronach z "
    "reklamami lub do celów wymienionych w regulaminie (m.in. planowanie w "
    "gospodarowaniu wodami, art. 317 Prawa wodnego) wymaga umowy z IMGW-PIB."
)
"""N, IMGW-PIB's terms summarised, retired by ECO-065: recognised only to be dropped."""

_LINES: Final[Mapping[str, tuple[str, ...]]] = {
    "imgw": (IMGW_SOURCE, IMGW_PROCESSED),
    "imgw_hydro": (IMGW_SOURCE, IMGW_PROCESSED),
    "pmaxtp": (PMAXTP_SOURCE, PMAXTP_PROCESSED, PMAXTP_MONOGRAPH),
    "chmu": (CHMU_SOURCE, CHMU_PROCESSED),
    "soilgrids": (SOILGRIDS_SOURCE,),
}
_TERMS: Final[Mapping[str, tuple[str, ...]]] = {
    "imgw": (TERMS_DANEPUBLICZNE,),
    "imgw_hydro": (TERMS_HYDRO,),
    "pmaxtp": (TERMS_PMAXTP,),
    "chmu": (),
    "soilgrids": (),
}
_ORDER: Final = (
    IMGW_SOURCE,
    IMGW_PROCESSED,
    PMAXTP_SOURCE,
    PMAXTP_PROCESSED,
    PMAXTP_MONOGRAPH,
    CHMU_SOURCE,
    CHMU_PROCESSED,
)
"""The known attribution lines before GUGiK's (DEV-20.4)."""
_TERMS_ORDER: Final = (TERMS_DANEPUBLICZNE, TERMS_HYDRO, TERMS_PMAXTP)
"""The known terms lines, in the order of DEV-20.7."""
_PROVIDER_OF: Final[Mapping[str, str]] = {
    IMGW_SOURCE: "imgw",
    IMGW_PROCESSED: "imgw",
    PMAXTP_SOURCE: "pmaxtp",
    PMAXTP_PROCESSED: "pmaxtp",
    PMAXTP_MONOGRAPH: "pmaxtp",
    CHMU_SOURCE: "chmu",
    CHMU_PROCESSED: "chmu",
    SOILGRIDS_SOURCE: "soilgrids",
}


def _key(line: str) -> str:
    """Return the form a line is recognised by: no blanks around, no final full stop."""
    return line.strip().removesuffix(".").rstrip()


_KNOWN: Final[Mapping[str, str]] = {
    _key(line): provider
    for line, provider in (*_PROVIDER_OF.items(), *_RETIRED_PROVIDER_OF.items())
}
"""The provider each known attribution line names, by its recognised form."""
_KNOWN_TERMS: Final[Mapping[str, str]] = {
    **{_key(line): line for line in _TERMS_ORDER},
    **{_key(old): line for old, line in _RETIRED_TERMS.items()},
}
"""The current terms line each known terms line stands for, by its recognised form."""


def _split(lines: Iterable[object]) -> Iterator[str]:
    """Yield every non-empty line of ``lines``; a cell may hold several, one per row."""
    for item in lines:
        if not isinstance(item, str):
            continue
        for line in item.splitlines():
            if line.strip():
                yield line.strip()


def _union(*groups: Iterable[str]) -> tuple[str, ...]:
    """Return the lines of every group in their first order, each once."""
    return tuple(dict.fromkeys(line for group in groups for line in group))


@dataclass(frozen=True)
class Attribution:
    """The provider lines of a product: its attribution and the terms notice.

    Build it from providers (:meth:`of`) or from the lines of an input
    (:meth:`from_lines`), merge with ``|`` and read :attr:`lines` and
    :attr:`terms_notice`, each complete and in the order of DEV-20.4 and DEV-20.7.

    Attributes
    ----------
    providers : frozenset of str
        The providers (:data:`Provider`) whose data the product holds.
    other_lines : tuple of str
        Attribution lines Meteorolog does not know (another provider's credit),
        verbatim, in their first order.
    terms : frozenset of str
        The known terms lines given with the data.
    other_terms : tuple of str
        Terms lines Meteorolog does not know, verbatim, in their first order.
    """

    providers: frozenset[str] = frozenset()
    other_lines: tuple[str, ...] = ()
    terms: frozenset[str] = frozenset()
    other_terms: tuple[str, ...] = ()

    @classmethod
    def of(cls, *providers: Provider) -> Attribution:
        """Return the lines of data of ``providers``.

        Parameters
        ----------
        *providers : {"imgw", "imgw_hydro", "pmaxtp", "chmu", "soilgrids"}
            The providers of the data.

        Returns
        -------
        Attribution
            Their complete lines.

        Raises
        ------
        ValueError
            If a provider is not one of :data:`PROVIDERS`.
        """
        unknown = [name for name in providers if name not in PROVIDERS]
        if unknown:
            raise ValueError(f"unknown providers {unknown}; known: {list(PROVIDERS)}")
        return cls(providers=frozenset(providers))

    @classmethod
    def from_lines(
        cls, lines: Iterable[object] = (), terms: Iterable[object] = ()
    ) -> Attribution:
        """Recognise the lines of an input.

        A known line names its provider, whose complete lines the result then has (a
        ČHMÚ credit is known by its beginning and replaced by :data:`CHMU_SOURCE`, which
        has every element the licence asks for; a CP that said in parentheses how the
        data were processed is :data:`CHMU_PROCESSED`, ECO-071). A known terms line is
        a terms line wherever it is given; any other line is kept verbatim, as a terms
        line when it is given in ``terms`` or has the form „Regulamin <whose terms>:
        <address>”. A line retired by ECO-065 is read as what it stood for (see the
        module).

        Parameters
        ----------
        lines : iterable of str
            Attribution lines; a string may hold several, one per text line. Items that
            are not strings are skipped.
        terms : iterable of str
            Lines of a terms notice, the same way.

        Returns
        -------
        Attribution
            The providers found and the lines kept.
        """
        providers: set[str] = set()
        known_terms: set[str] = set()
        others: list[str] = []
        other_terms: list[str] = []
        given = [(line, False) for line in _split(lines)]
        given += [(line, True) for line in _split(terms)]
        for line, is_terms in given:
            key = _key(line)
            if key in _KNOWN:
                providers.add(_KNOWN[key])
            elif key in _KNOWN_TERMS:
                known_terms.add(_KNOWN_TERMS[key])
            elif key == _key(_RETIRED_NOTICE) or line.startswith(_RETIRED_TERMS_PREFIX):
                continue  # N, or the bare address of a terms not known here
            elif line.startswith(_CHMU_CREDIT) or _OLD_CHMU_PROCESSED.fullmatch(key):
                providers.add("chmu")
            elif is_terms or _TERMS_LINE.match(line):
                other_terms.append(line)
            else:
                others.append(line)
        return cls(
            providers=frozenset(providers),
            other_lines=_union(others),
            terms=frozenset(known_terms),
            other_terms=_union(other_terms),
        )

    def __or__(self, other: AttributionLike, /) -> Attribution:
        """Return the lines of both products, each once.

        Lines of another type (Szkarpawa's verbatim :class:`szkarpawa.Attribution`)
        are recognised first (:meth:`from_lines`).
        """
        if not isinstance(other, Attribution):
            other = Attribution.from_lines(other.lines, other.terms_notice)
        return Attribution(
            providers=self.providers | other.providers,
            other_lines=_union(self.other_lines, other.other_lines),
            terms=self.terms | other.terms,
            other_terms=_union(self.other_terms, other.other_terms),
        )

    def __bool__(self) -> bool:
        """Return ``True`` when the product has any line."""
        return bool(self.lines or self.terms_notice)

    @property
    def lines(self) -> tuple[str, ...]:
        """Tuple of str: the attribution lines, in the order of DEV-20.4."""
        known = {line for name in self.providers for line in _LINES[name]}
        gugik = [line for line in self.other_lines if line.startswith(_GUGIK_CREDIT)]
        rest = [line for line in self.other_lines if line not in gugik]
        soil = (SOILGRIDS_SOURCE,) if "soilgrids" in self.providers else ()
        before = (line for line in _ORDER if line in known)
        return _union(before, gugik, soil, rest)

    @property
    def terms_notice(self) -> tuple[str, ...]:
        """Tuple of str: the terms notice, in the order of DEV-20.7."""
        known = set(self.terms).union(*(_TERMS[name] for name in self.providers))
        return _union(
            (line for line in _TERMS_ORDER if line in known), self.other_terms
        )

    def to_dict(self) -> dict[str, list[str]]:
        """Return ``attribution`` and ``terms_notice`` as lists, each when not empty.

        Returns
        -------
        dict
            The fields of a JSON document (DEV-20.6, DEV-20.7).
        """
        fields: dict[str, list[str]] = {}
        if self.lines:
            fields["attribution"] = list(self.lines)
        if self.terms_notice:
            fields["terms_notice"] = list(self.terms_notice)
        return fields


def lines_of_columns(columns: Mapping[str, Sequence[object]]) -> Attribution:
    """Recognise the lines of the attribution columns of a table.

    Parameters
    ----------
    columns : Mapping[str, sequence]
        Cells by column name; columns other than those of :data:`CSV_COLUMNS` are
        ignored.

    Returns
    -------
    Attribution
        The lines of ``attribution``, ``terms_notice`` and, in a file of Obserwator
        3.0.x or older, ``attribution_source`` and ``attribution_processed``.
    """
    lines = [
        cell
        for name in (*_SOURCE_COLUMNS, ATTRIBUTION_COLUMN)
        for cell in columns.get(name, ())
    ]
    return Attribution.from_lines(lines, columns.get(TERMS_COLUMN, ()))


def lines_of_document(document: object) -> Attribution:
    """Recognise the fields ``attribution`` and ``terms_notice`` of a JSON document.

    Parameters
    ----------
    document : object
        A parsed JSON document; only an object's fields that are lists are read.

    Returns
    -------
    Attribution
        Their lines (empty for anything else).
    """
    if not isinstance(document, Mapping):
        return Attribution()
    lines = document.get(ATTRIBUTION_COLUMN)
    terms = document.get(TERMS_COLUMN)
    return Attribution.from_lines(
        lines if isinstance(lines, list) else (),
        terms if isinstance(terms, list) else (),
    )
