"""The formulas of Meteorolog: the modules that declare them and the delegated ones.

Every Tier A formula is declared once by its spec (Nogat CMP-2.1) in the ``SPECS`` of
its module, and every Tier B formula in its ``TIER_B``; :data:`FORMULA_MODULES` lists
those modules in the order of ``docs/FORMULAS.md``, and the tool declares them
(:attr:`szkarpawa.Tool.formula_modules`), so Szkarpawa reads the specs
(:meth:`szkarpawa.Tool.formula_specs`). :data:`DELEGATED` names the computations left
to a library, each with the smoke test that pins it (CMP-2.4), for
``scripts/generate_formulas.py``.
"""

from __future__ import annotations

from typing import Final

from szkarpawa.nogat_formulas import Delegated

__all__ = ["DELEGATED", "FORMULA_MODULES"]

FORMULA_MODULES: Final[tuple[str, ...]] = (
    "meteorolog.spi",
    "meteorolog.temperature",
    "meteorolog.spells",
    "meteorolog.precipitation",
    "meteorolog.hydrothermal",
    "meteorolog.snow",
    "meteorolog._climate",
    "meteorolog.seasonality_index",
    "meteorolog.weibull",
    "meteorolog.wind",
)
"""The modules whose ``SPECS`` (and ``TIER_B``) declare Meteorolog's formulas, in the
order of ``docs/FORMULAS.md``."""

DELEGATED: Final[tuple[Delegated, ...]] = (
    Delegated(
        name="weibull_shape_root",
        library="scipy.optimize.brentq",
        versions="scipy>=1.10 (1.18.1 locked)",
        smoke_case="the root x = 2^(1/3) of x^3 - 2 on [1, 2] with xtol 1e-300 and "
        "rtol 4 machine epsilons, within 1e-15 relative (spec "
        "weibull_maximum_likelihood)",
        test="tests/unit/test_formulas_weibull.py::"
        "test_the_delegated_root_finder_finds_a_known_root",
    ),
)
"""The computations Meteorolog leaves to SciPy, each pinned by a smoke test
(CMP-2.4)."""
