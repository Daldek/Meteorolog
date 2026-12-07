"""Operation layer: one public function per catalog command.

Every command of the catalog (:data:`meteorolog.tool.TOOL`) calls exactly one function
of this package (``Command.function`` = ``"meteorolog.operations.<name>"``). The
functions are the Python surface for Retman's handlers, so each one is

* public and documented (NumPy docstring, English),
* fully type-hinted, keyword-only, with ``Literal`` for choices,
* taking JSON-friendly inputs (numbers, strings, lists, paths as ``str``) whose names
  equal the catalog options,
* returning a :class:`~szkarpawa.OperationOutput` with its notices.

Operations compose the classes and functions of the statistics modules; they contain
no new statistics. Series are loaded with :mod:`meteorolog.catalog.inputs`.

Layout: one module per command group, named like its group module of
:mod:`meteorolog.catalog` (``operations/climate.py`` implements
``catalog/climate.py``). Operation functions are named ``<group>_<command>``
(``climate_spi``); they are re-exported here, so
``function="meteorolog.operations.<name>"`` resolves to this package, and listed in
``__all__``.
"""

from __future__ import annotations

from meteorolog.operations.climate import (
    climate_hydrothermal,
    climate_precipitation,
    climate_snow,
    climate_spells,
    climate_spi,
    climate_temperature,
)
from meteorolog.operations.wind import wind_direction, wind_rose, wind_speed

__all__ = [
    "climate_hydrothermal",
    "climate_precipitation",
    "climate_snow",
    "climate_spells",
    "climate_spi",
    "climate_temperature",
    "wind_direction",
    "wind_rose",
    "wind_speed",
]
