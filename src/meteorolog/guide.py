"""The agent guide of Meteorolog: its texts, flows and the place of its templates.

Szkarpawa renders ``AGENTS.md``, ``llms.txt`` and the compact block for a consumer's
``AGENTS.md`` from the templates of ``meteorolog/_data/agents`` and from the catalog
(``meteorolog commands guide --format agents|llms|agents-md-block``); this module gives
what only Meteorolog can say. The guides in the repository's root are derived files:
regenerate them, never edit them by hand.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from szkarpawa import Flow, Guide, Step

__all__ = ["GUIDE"]

_DAILY: Final = "/data/meteorolog/meteo_daily.csv"
_WIND: Final = "/data/meteorolog/wind_hourly.csv"
_ROSE: Final = "/data/meteorolog/wind_rose.svg"
_EXAMPLE: Final[tuple[str, Mapping[str, object]]] = (
    "climate spells",
    {
        "dates": [
            "2024-07-01",
            "2024-07-02",
            "2024-07-03",
            "2024-07-04",
            "2024-07-05",
            "2024-07-06",
        ],
        "precipitation_mm": [0.0, 0.4, 12.5, 3.1, 0.0, 0.2],
    },
)

GUIDE: Final = Guide(
    templates=("meteorolog", "_data", "agents"),
    group_titles={
        "climate": "Climate statistics of a daily station series",
        "wind": "Wind: the rose, speed and direction statistics",
        "config": "Effective settings",
        "commands": "The command catalog and this guide",
    },
    principles=(
        "**Discover, do not guess:** `{cmd:commands list}` lists the commands, "
        "`{cmd:commands schema}` (option `{opt:command}`) gives options, units, bounds "
        "and examples; in MCP use `tools/list`.",
        "**Files, not arrays:** give a long series as a CSV/JSON file "
        "(`{opt:input_file}`): Obserwator's daily export for `climate`, its hourly or "
        "10-minute export for `wind`; the `*_column` options default to the "
        "export's column names.",
        "**Years:** `climate` counts calendar years unless `{opt:year_type}` is "
        "`hydrological` (November to October); `climate snow` counts winters "
        "(August to July, named after the year they end in); `wind` counts calendar "
        "years in UTC. `{opt:first_year}` and `{opt:last_year}` choose them.",
        "**Wind directions:** degrees from which the wind blows, clockwise from north "
        "(0 and 360 are north); speeds below `{opt:calm_ms}` are calms, counted "
        "apart.",
        "**Errors by code:** decide by `code`, `details.option` and `details.reason` "
        "(or the exit code), fix the argument as `hint` says and call again; never "
        "present an error as a result.",
        "**Absolute paths in allowed directories:** MCP refuses (`forbidden`) files "
        "outside `--allow-dir`, and every path option without it.",
        "**Read `notices`:** non-fatal warnings (a short reference period, a normal "
        "or an SPI fit not computed, accumulated totals); pass them on with the "
        "result, with the envelope's `attribution`.",
        "**Other tools:** series come from Obserwator; general statistics (the "
        "frequency of annual maxima, trends) are Statystyk's; Meteorolog computes "
        "offline.",
    ),
    error_advice={
        "validation_error": "wrong or missing option: fix `details.option` (`hint`)",
        "not_found": "unknown command (`details.suggestions`) or input file",
        "conflict": "output file exists: another `output` or `force`",
        "missing_dependency": "optional extra missing: install it (`hint`)",
        "data_error": "malformed input file: see `details.path`, `details.reason`",
        "io_error": "output cannot be written: check `details.path`",
        "forbidden": "path outside allowed directories (`details.allowed_dirs`)",
        "calculation_error": "valid input, no result: change the data or period",
        "cancelled": "interrupted (Ctrl+C): nothing half written; run again",
        "terminated": "ended by SIGTERM: nothing half written; run again",
        "internal_error": "bug in Meteorolog: report command, options, version",
    },
    example=_EXAMPLE,
    block_commands=(
        ("commands list", {}),
        ("commands schema", {"command": "climate precipitation"}),
        _EXAMPLE,
        ("climate precipitation", {"index": "sums", "input_file": _DAILY}),
        ("wind rose", {"input_file": _WIND}),
    ),
    flows=(
        Flow(
            "Precipitation normals and drought from an Obserwator daily export",
            "Obserwator's daily climate CSV (`date`, `P [mm]`, `P_flag`, `Tmax`, "
            "`Tmin`, `Tmean`, `snow_cover`) loads as it is; its attribution columns "
            "return in the envelope.",
            (
                Step(
                    "Obserwator: export one station (`CODE` from `obserwator stations "
                    "find`).",
                    external=(
                        "obserwator series export --dataset "
                        "pl.imgw.meteo_climate_daily --station CODE "
                        "--variables P,Tmax,Tmin,Tmean,snow_cover "
                        f"--format csv --output {_DAILY}"
                    ),
                ),
                Step(
                    "the monthly and annual sums with their normals "
                    "(`period.normal_mm`) and each year in % of it "
                    "(`years[].percent_of_normal`); a month with a missing day has "
                    "no sum (WMO-No. 1203).",
                    "climate precipitation",
                    {"index": "sums", "input_file": _DAILY},
                ),
                Step(
                    "the SPI of each month for 1, 3, 6 and 12 months "
                    "(`months[].spi`) and the class of each year's precipitation "
                    "(`years[].precipitation_class`, Kaczorowska).",
                    "climate spi",
                    {"input_file": _DAILY},
                ),
            ),
        ),
        Flow(
            "A wind rose and the wind's speed from an Obserwator hourly export",
            "Obserwator's hourly meteorological CSV (`time` in UTC, `wind_speed "
            "[m/s]`, `wind_direction [deg]`) loads as it is; a 10-minute series "
            "works the same.",
            (
                Step(
                    "Obserwator: export the wind of one station.",
                    external=(
                        "obserwator series export --dataset "
                        "pl.gdanskiewody.meteo_hourly --station CODE "
                        "--variables wind_speed,wind_direction "
                        f"--format csv --output {_WIND}"
                    ),
                ),
                Step(
                    "the shares of the observations by 16 sectors and Beaufort "
                    "classes, calms below 0.5 m/s apart (`tables[].shares`, "
                    "`tables[].calm_share`, `tables[].prevailing_sector`), and the "
                    "rose drawn as SVG.",
                    "wind rose",
                    {"input_file": _WIND, "output": _ROSE},
                ),
                Step(
                    "the mean speed, its percentiles and the Weibull fit "
                    "(`tables[].mean_ms`, `tables[].weibull`) with the mean power "
                    "density (`tables[].power_density_wm2`).",
                    "wind speed",
                    {"input_file": _WIND},
                ),
            ),
        ),
    ),
    external_tools=("obserwator",),
)
"""The guide of Meteorolog."""
