"""The declaration of Meteorolog as a tool on Szkarpawa (:data:`TOOL`).

Meteorolog declares its catalog (the groups ``climate`` and ``wind``), its notices,
formula modules, providers' lines and guide once; Szkarpawa makes from it the Python
functions of AGI-2.1, the command line (``meteorolog``), the MCP server
(``meteorolog mcp``), the REST server (``meteorolog server``) and the agent guides.
Every name it publishes carries the prefix ``meteorolog``: ``meteorolog-result/1``,
``meteorolog_<group>_<verb>``, ``METEOROLOG_*`` and ``[meteorolog]`` of ``nogat.toml``.
"""

from __future__ import annotations

from typing import Final

from szkarpawa import CONFIG_GROUP, META_GROUP, Tool

from meteorolog import __version__
from meteorolog._attribution import Attribution
from meteorolog._formulas import FORMULA_MODULES
from meteorolog._polish import ERROR_TEXTS_PL
from meteorolog.catalog.notices import NOTICES
from meteorolog.guide import GUIDE

__all__ = ["TOOL"]

TOOL: Final = Tool(
    name="meteorolog",
    title="Meteorolog",
    version=__version__,
    package="meteorolog",
    ref="meteorolog.tool:TOOL",
    summary=(
        "Climatology of a station: precipitation and temperature indices, SPI, dry "
        "and wet spells, snow cover, the hydrothermal coefficient; the wind rose, "
        "speed and direction statistics of the wind."
    ),
    summary_pl=(
        "Klimatologia stacji: wskaźniki opadu i temperatury, SPI, ciągi suche i "
        "mokre, pokrywa śnieżna, współczynnik hydrotermiczny; róża wiatrów, "
        "statystyki prędkości i kierunku wiatru."
    ),
    groups=(
        "meteorolog.catalog.climate",
        "meteorolog.catalog.wind",
        CONFIG_GROUP,
        META_GROUP,
    ),
    notices=NOTICES,
    formula_modules=FORMULA_MODULES,
    attribution=Attribution.from_lines,
    port=8072,
    # the options renamed under Nogat AGI §3 keep their old names for one minor
    removed_in="0.5.0",
    error_texts_pl=ERROR_TEXTS_PL,
    guide=GUIDE,
    mcp_instructions=(
        "Meteorolog computes offline on numbers or local CSV/JSON files: a "
        "meteorological station's series exported by Obserwator (daily for the "
        "group climate, hourly or ten-minute wind for the group wind). Years are "
        "calendar years unless year_type says hydrological."
    ),
)
"""Meteorolog."""
