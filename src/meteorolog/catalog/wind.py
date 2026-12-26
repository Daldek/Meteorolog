"""Group ``wind``: the rose, the speed and the direction of a station's wind.

A sub-daily wind series (hourly or ten-minute) is summed up per
table: the period, each calendar year, each season or each calendar month (``by``).
The operations are in :mod:`meteorolog.operations.wind`, the statistics in
:mod:`meteorolog.wind`.
"""

from __future__ import annotations

from dataclasses import replace

from szkarpawa import CHECK, FORCE, Command, Option

from meteorolog.catalog._attribution import ATTRIBUTION
from meteorolog.catalog._series import INPUT_FILE, YEARS

_HOURLY = "tests/fixtures/wind_hourly.csv"
_TEN_MINUTES = "tests/fixtures/wind_10min.csv"

# Errors of the commands that read a wind series.
_ERRORS = (
    "validation_error",
    "not_found",
    "data_error",
    "calculation_error",
    "forbidden",
)

_TIMES = Option(
    name="times",
    type="string_list",
    description_pl=(
        "Chwile obserwacji podanych w treści, ISO 8601 (`RRRR-MM-DDTGG:MM[:SS]` z `Z` "
        "albo przesunięciem), ściśle rosnące; tyle samo co "
        "każda lista wartości. Długie szeregi podawaj w pliku."
    ),
    description=(
        "Instants of the inline observations, ISO 8601 (`YYYY-MM-DDTHH:MM[:SS]` with "
        "`Z` or an offset), strictly increasing; as many as "
        "each list of values. Give long series in a file."
    ),
)
_SPEED_MS = Option(
    name="speed_m_per_s",
    type="number_list",
    description_pl="Średnia prędkość wiatru każdej obserwacji [m/s] w treści.",
    description="Inline mean wind speed of each observation [m/s].",
    minimum=0,
    unit="m/s",
)
_DIRECTION_DEG = Option(
    name="direction_deg",
    type="number_list",
    description_pl=(
        "Kierunek, z którego wieje wiatr, każdej obserwacji [°] w treści, zgodnie "
        "z ruchem wskazówek zegara od północy; 0 i 360 to północ."
    ),
    description=(
        "Inline direction the wind blows from of each observation [°], clockwise "
        "from north; 0 and 360 are north."
    ),
    minimum=0,
    maximum=360,
    unit="deg",
)
_GUST_MS = Option(
    name="gust_m_per_s",
    type="number_list",
    description_pl="Największy poryw każdej obserwacji [m/s] w treści.",
    description="Inline largest gust of each observation [m/s].",
    minimum=0,
    unit="m/s",
)
_INPUT_FILE = replace(
    INPUT_FILE,
    description_pl=(
        "Plik CSV albo JSON z szeregiem wiatru stacji, godzinowym albo "
        "dziesięciominutowym, np. eksport Obserwatora (`obserwator series export`): "
        "kolumny `time` (UTC), `wind_speed [m/s]`, `wind_direction [deg]` i, gdy są, "
        "`wind_gust [m/s]` i `wind_variable [0/1]`, znajdowane przez opcje "
        "`*_column`. Kod braku danych w prędkości albo porywie (999.9, -999) jest "
        "odrzucany (`gap_code`). Prędkości w km/h i węzłach (`wind_speed [km/h]`, "
        "`[kn]`) są przeliczane; kolumna w jednostce, której nie da się przeliczyć "
        "(`[rad]`), jest odrzucana (`unit_mismatch`)."
    ),
    description=(
        "CSV or JSON file with the station's hourly or ten-minute wind, e.g. "
        "Obserwator's export (`obserwator series export`): the columns `time` "
        "(UTC), `wind_speed [m/s]`, `wind_direction [deg]` and, when present, "
        "`wind_gust [m/s]` and `wind_variable [0/1]`, found by the `*_column` "
        "options. A provider's code of a gap in a speed or gust (999.9, -999) is "
        "refused (`gap_code`). Speeds in km/h and knots (`wind_speed [km/h]`, "
        "`[kn]`) are converted; a column in a unit that does not convert (`[rad]`) is "
        "refused (`unit_mismatch`)."
    ),
)
_TIME_COLUMN = Option(
    name="time_column",
    type="string",
    description_pl="Kolumna chwil ISO 8601 w `input_file`; domyślnie `time`.",
    description="Column of the ISO 8601 instants in `input_file`; default `time`.",
)
_SPEED_COLUMN = Option(
    name="speed_column",
    type="string",
    description_pl=(
        "Kolumna średniej prędkości wiatru [m/s]; domyślnie `wind_speed` (znajduje "
        "`wind_speed [m/s]`)."
    ),
    description=(
        "Column of the mean wind speed [m/s]; default `wind_speed` (finds "
        "`wind_speed [m/s]`)."
    ),
)
_DIRECTION_COLUMN = Option(
    name="direction_column",
    type="string",
    description_pl="Kolumna kierunku wiatru [°]; domyślnie `wind_direction`.",
    description="Column of the wind direction [°]; default `wind_direction`.",
)
_GUST_COLUMN = Option(
    name="gust_column",
    type="string",
    description_pl=(
        "Kolumna porywów [m/s]; domyślnie `wind_gust`, gdy plik ją ma (bez niej "
        "statystyki porywów są puste)."
    ),
    description=(
        "Column of the gusts [m/s]; default `wind_gust` when the file has it (without "
        "it the gust statistics are null)."
    ),
)
_VARIABLE = Option(
    name="direction_variable",
    type="number_list",
    description_pl=(
        "Wiatr zmienny każdej obserwacji w treści: 1, gdy wiatr nie miał jednego "
        "kierunku, inaczej 0. Kierunek przy 1 nie jest czytany."
    ),
    description=(
        "Variable wind of each inline observation: 1 where the wind had no one "
        "direction, else 0. The direction beside a 1 is not read."
    ),
    minimum=0,
    maximum=1,
)
_VARIABLE_COLUMN = Option(
    name="direction_variable_column",
    type="string",
    description_pl=(
        "Kolumna wiatru zmiennego [0/1]; domyślnie `wind_variable`, gdy plik ją ma."
    ),
    description=(
        "Column of the variable wind [0/1]; default `wind_variable` when the file has "
        "it."
    ),
)
_YEARS = replace(
    YEARS,
    description_pl=(
        "Lata kalendarzowe (UTC) okresu: `1991-2020`, `1991-`, `-2020` albo `2024`; "
        "domyślnie wszystkie z danymi."
    ),
    description=(
        "The calendar years (UTC) of the period: `1991-2020`, `1991-`, `-2020` or "
        "`2024`; by default every year with a value."
    ),
)
_BY = Option(
    name="by",
    type="choice",
    description_pl="Tabele wyniku: okres, lata, pory roku albo miesiące.",
    description="The tables of the result: the period, years, seasons or months.",
    choices=("period", "year", "season", "month"),
    meanings={
        "period": "One table of the whole period.",
        "year": "One table per calendar year.",
        "season": "One per season, DJF, MAM, JJA, SON, each over all years.",
        "month": "One per calendar month over all years.",
    },
    meanings_pl={
        "period": "Jedna tabela całego okresu.",
        "year": "Tabela każdego roku kalendarzowego.",
        "season": "Tabela każdej pory roku (XII–II, III–V, VI–VIII, IX–XI) ze "
        "wszystkich lat.",
        "month": "Tabela każdego miesiąca kalendarzowego ze wszystkich lat.",
    },
    default="period",
)
_SECTORS = Option(
    name="sectors",
    type="integer",
    description_pl=(
        "Liczba sektorów kierunku: 8, 16 albo 36; sektor 0 ma środek na północy. "
        "Kierunki w dziesiątkach stopni wymagają 36: 8 i 16 faworyzuje niektóre z nich."
    ),
    description=(
        "Number of direction sectors: 8, 16 or 36; sector 0 centred on north. "
        "Directions in tens of degrees need 36: 8 and 16 favour some of them."
    ),
    minimum=8,
    maximum=36,
    default=16,
)
_CALM_MS = Option(
    name="calm_m_per_s",
    type="number",
    description_pl=(
        "Cisza: prędkość poniżej tej wartości [m/s], liczona osobno bez względu na "
        "kierunek."
    ),
    description=(
        "Calm: a speed below this value [m/s], counted apart whatever its direction."
    ),
    minimum=0,
    default=0.5,
    unit="m/s",
)

_SERIES = (_TIMES, _SPEED_MS, _DIRECTION_DEG, _VARIABLE)
_FILE = (
    _INPUT_FILE,
    _TIME_COLUMN,
    _SPEED_COLUMN,
    _DIRECTION_COLUMN,
    _VARIABLE_COLUMN,
)
_TABLES = (_YEARS, _BY)
_ONE_OF = (("times", "speed_m_per_s", "direction_deg"), ("input_file",))

_INLINE_TIMES = [
    "2024-07-01T00:00Z",
    "2024-07-01T01:00Z",
    "2024-07-01T02:00Z",
    "2024-07-01T03:00Z",
    "2024-07-01T04:00Z",
    "2024-07-01T05:00Z",
]
_INLINE_SPEEDS = [3.2, 0.3, 5.8, 7.1, 6.4, 4.4]
_INLINE_DIRECTIONS = [270.0, 90.0, 255.0, 260.0, 348.75, 11.25]

COMMANDS: tuple[Command, ...] = (
    Command(
        name="wind rose",
        operation_id="meteorolog_wind_rose",
        computation_version=8,
        summary_pl=(
            "Policz różę wiatrów: udziały obserwacji w sektorach kierunku i klasach "
            "prędkości; rysunek SVG"
        ),
        summary=(
            "Count the wind rose: the shares of observations by direction sector and "
            "speed class; an SVG"
        ),
        description_pl=(
            "Obserwacje każdej tabeli (`by`) w `sectors` sektorach kierunku (sektor 0 "
            "na północy) i klasach prędkości `class_bounds_m_per_s` (domyślnie skala "
            "Beauforta, WMO-No. 8) od ciszy `calm_m_per_s`; cisze i wiatr zmienny "
            "osobno. `output`: róże w jednym SVG z przypisaniem danych."
        ),
        description=(
            "The observations of each table (`by`) in `sectors` direction sectors "
            "(sector 0 on north) and the speed classes `class_bounds_m_per_s` (default "
            "the Beaufort scale, WMO-No. 8) from the calm threshold `calm_m_per_s`; "
            "calms and variable winds apart. `output`: the roses as one SVG with the "
            "data's attribution."
        ),
        result_schema="meteorolog-wind-rose/1",
        cardinality="bounded",
        rules=(
            "Directions are where the wind blows from; 360 is north.",
            "Bounds at or below `calm_m_per_s` are dropped; it is the first.",
            "Shares are of every observation counted, calms and variable winds too.",
        ),
        rules_pl=(
            "Kierunek to ten, z którego wieje wiatr; 360 to północ.",
            "Granice nie większe niż `calm_m_per_s` odpadają; ona jest pierwszą.",
            "Udziały są częścią wszystkich policzonych, też cisz i wiatru zmiennego.",
        ),
        errors=(*_ERRORS, "io_error", "conflict"),
        example_results=(
            {
                "by": "period",
                "sectors": 16,
                "class_bounds_m_per_s": [0.5, 1.6, 3.4],
                "tables": [
                    {
                        "total": 4353,
                        "missing": 15,
                        "calm_count": 246,
                        "calm_share": 0.0565127,
                        "sector_counts": [55, 111, 194],
                        "prevailing_sector": 11,
                    }
                ],
            },
            {
                "by": "season",
                "sectors": 8,
                "tables": [
                    {"season": "DJF", "total": 2172, "prevailing_sector": 2},
                    {"season": "MAM", "total": 1461, "calm_count": 107},
                ],
                "files": [{"status": "written"}],
            },
            {"targets": [{"option": "output", "action": "write"}]},
            {
                "by": "period",
                "sectors": 16,
                "tables": [{"total": 6, "calm_count": 1, "prevailing_sector": 12}],
            },
        ),
        function="meteorolog.operations.wind_rose",
        options=(
            *_SERIES,
            *_FILE,
            *_TABLES,
            _SECTORS,
            Option(
                name="class_bounds_m_per_s",
                type="number_list",
                description_pl=(
                    "Dolne granice klas prędkości [m/s], rosnące, ostatnia klasa "
                    "otwarta; domyślnie skala Beauforta WMO-No. 8 (2024), tom I, "
                    "tab. 5.1: 0, 0,3, 1,6, 3,4, 5,5, 8,0, 10,8, 13,9, 17,2, 20,8, "
                    "24,5, 28,5, 32,7."
                ),
                description=(
                    "Lower bounds of the speed classes [m/s], increasing, the last "
                    "class open; default the Beaufort scale of WMO-No. 8 (2024), Vol. "
                    "I, Table 5.1: 0, 0.3, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, "
                    "24.5, 28.5, 32.7."
                ),
                minimum=0,
                unit="m/s",
            ),
            _CALM_MS,
            Option(
                name="output",
                type="path",
                path_role="output",
                description_pl=(
                    "Plik SVG z różami (po jednej na tabelę), do zapisania; brakujące "
                    "katalogi są tworzone, istniejący plik jest zastępowany tylko z "
                    "`force`. Bez niego nic nie jest zapisywane."
                ),
                description=(
                    "SVG file to draw the roses to (one per table); missing "
                    "directories are created, an existing file is replaced only with "
                    "`force`. Without it nothing is written."
                ),
            ),
            FORCE,
            CHECK,
            ATTRIBUTION,
        ),
        one_of=_ONE_OF,
        examples=(
            {"input_file": _HOURLY},
            {"input_file": _HOURLY, "by": "season", "sectors": 8, "output": "rose.svg"},
            {
                "input_file": _TEN_MINUTES,
                "by": "month",
                "class_bounds_m_per_s": [0.0, 2.0, 4.0, 6.0, 8.0, 10.0],
                "output": "rose.svg",
                "check": True,
            },
            {
                "times": _INLINE_TIMES,
                "speed_m_per_s": _INLINE_SPEEDS,
                "direction_deg": _INLINE_DIRECTIONS,
            },
        ),
    ),
    Command(
        name="wind speed",
        operation_id="meteorolog_wind_speed",
        computation_version=6,
        summary_pl=(
            "Oblicz statystyki prędkości wiatru: percentyle, gęstość mocy, rozkład "
            "Weibulla, porywy"
        ),
        summary=(
            "Compute wind speed statistics: percentiles, power density, the Weibull "
            "fit, gusts"
        ),
        description_pl=(
            "Dla każdej tabeli (`by`): liczba, średnia, odchylenie standardowe, "
            "minimum, maksimum z czasem, percentyle, udziały prędkości ≥ "
            "`thresholds_m_per_s`, średnia gęstość mocy ½ρ·śr(v³) (Europejski atlas "
            "wiatru), rozkład Weibulla metodą największej wiarygodności (Seguro i "
            "Lambert 2000) z jego średnią i gęstością mocy; z porywami największy "
            "poryw i średni współczynnik porywistości (WMO-No. 8)."
        ),
        description=(
            "Per table (`by`): count, mean, standard deviation, minimum, maximum "
            "with its time, percentiles, the shares of speeds ≥ `thresholds_m_per_s`, "
            "the mean power density ½ρ·mean(v³) (European Wind Atlas), the Weibull "
            "distribution by maximum likelihood (Seguro and Lambert, 2000) with its "
            "mean and power density; with gusts the largest and the mean gust factor "
            "(WMO-No. 8)."
        ),
        result_schema="meteorolog-wind-speed/1",
        cardinality="bounded",
        rules=(
            "Calms count as speeds; Weibull takes the speeds above zero.",
            (
                "The gust factor takes pairs whose mean speed is above "
                "`gust_factor_min_speed_m_per_s`."
            ),
        ),
        rules_pl=(
            "Cisze liczą się jak prędkości; Weibull bierze prędkości powyżej zera.",
            (
                "Współczynnik porywistości bierze pary ze średnią prędkością powyżej "
                "`gust_factor_min_speed_m_per_s`."
            ),
        ),
        errors=_ERRORS,
        example_results=(
            {
                "by": "period",
                "percentiles": [10.0, 25.0, 50.0, 75.0, 90.0, 95.0, 99.0],
                "tables": [
                    {
                        "count": 4356,
                        "missing": 12,
                        "mean_m_per_s": 4.72291,
                        "max_m_per_s": 15.1,
                        "max_time": "2024-04-15T20:00:00Z",
                        "power_density_w_per_m2": 130.7205,
                        "weibull": {"shape_k": 1.970804, "scale_c_m_per_s": 5.527750},
                    }
                ],
            },
            {
                "by": "month",
                "thresholds_m_per_s": [3.0, 5.0, 10.0],
                "tables": [{"month": 1, "count": 732, "mean_m_per_s": 4.118033}],
            },
            {
                "by": "period",
                "gust_factor_min_speed_m_per_s": 4.0,
                "tables": [
                    {
                        "count": 288,
                        "gust_max_m_per_s": 13.9,
                        "gust_factor": 1.373903,
                        "gust_factor_pairs": 199,
                    }
                ],
            },
            {
                "by": "period",
                "tables": [
                    {
                        "count": 6,
                        "mean_m_per_s": 4.533333,
                        "gust_max_m_per_s": 11.4,
                        "gust_factor_pairs": 4,
                    }
                ],
            },
        ),
        function="meteorolog.operations.wind_speed",
        options=(
            _TIMES,
            _SPEED_MS,
            _GUST_MS,
            _INPUT_FILE,
            _TIME_COLUMN,
            _SPEED_COLUMN,
            _GUST_COLUMN,
            *_TABLES,
            Option(
                name="percentiles",
                type="number_list",
                description_pl=(
                    "Percentyle prędkości [%], od 0 do 100; domyślnie 10, 25, 50, 75, "
                    "90, 95, 99."
                ),
                description=(
                    "Percentiles of the speed [%], 0 to 100; default 10, 25, 50, 75, "
                    "90, 95, 99."
                ),
                minimum=0,
                maximum=100,
                unit="%",
            ),
            Option(
                name="thresholds_m_per_s",
                type="number_list",
                description_pl=(
                    "Progi prędkości [m/s], dodatnie: udział prędkości co najmniej "
                    "każdego; domyślnie 5, 10, 15, 20."
                ),
                description=(
                    "Speed thresholds [m/s], positive: the share of speeds at or "
                    "above each; default 5, 10, 15, 20."
                ),
                exclusive_minimum=0,
                unit="m/s",
            ),
            Option(
                name="air_density_kg_per_m3",
                type="number",
                description_pl=(
                    "Gęstość powietrza gęstości mocy [kg/m³]; domyślnie 1,225 "
                    "(atmosfera standardowa, Europejski atlas wiatru)."
                ),
                description=(
                    "Air density of the power densities [kg/m³]; default 1.225 (the "
                    "standard atmosphere, European Wind Atlas)."
                ),
                exclusive_minimum=0,
                default=1.225,
                unit="kg/m3",
            ),
            Option(
                name="gust_factor_min_speed_m_per_s",
                type="number",
                description_pl=(
                    "Współczynnik porywistości bierze pary ze średnią prędkością "
                    "powyżej tej [m/s]; domyślnie 4 (silny wiatr, WMO-No. 8). Para z "
                    "porywem mniejszym od średniej jest pomijana i liczona "
                    "(`gust_below_mean`)."
                ),
                description=(
                    "The gust factor takes the pairs whose mean speed is above this "
                    "[m/s]; default 4 (strong wind, WMO-No. 8). A pair whose gust is "
                    "below its mean speed is left out and counted (`gust_below_mean`)."
                ),
                minimum=0,
                default=4.0,
                unit="m/s",
            ),
            ATTRIBUTION,
        ),
        one_of=(("times", "speed_m_per_s"), ("input_file",)),
        examples=(
            {"input_file": _HOURLY},
            {
                "input_file": _HOURLY,
                "by": "month",
                "thresholds_m_per_s": [3.0, 5.0, 10.0],
            },
            {"input_file": _TEN_MINUTES},
            {
                "times": _INLINE_TIMES,
                "speed_m_per_s": _INLINE_SPEEDS,
                "gust_m_per_s": [5.1, 0.9, 9.0, 11.4, 9.9, 6.8],
            },
        ),
    ),
    Command(
        name="wind direction",
        operation_id="meteorolog_wind_direction",
        computation_version=8,
        summary_pl=(
            "Oblicz statystyki kierunku wiatru: przeważający kierunek, wiatr "
            "wypadkowy, stałość"
        ),
        summary=(
            "Compute wind direction statistics: the prevailing direction, the "
            "resultant wind, its steadiness"
        ),
        description_pl=(
            "Dla każdej tabeli (`by`), bez cisz (`calm_m_per_s`): przeważający sektor "
            "z `sectors` i jego udział, wypadkowy wektor wiatru ważony prędkością "
            "(kierunek, prędkość, średnia prędkość, stałość = prędkość wypadkowa / "
            "średnia; Berkovic 2018) i średni kierunek wektorów jednostkowych. "
            "Wypadkowa: `statystyk.mean_vector`."
        ),
        description=(
            "Per table (`by`), calms (`calm_m_per_s`) left out: the prevailing sector "
            "of `sectors` with its share, the speed-weighted resultant wind "
            "(direction, speed, the mean speed, the steadiness = resultant speed / "
            "mean speed; Berkovic, 2018) and the mean direction of the unit vectors. "
            "The resultant is `statystyk.mean_vector`."
        ),
        result_schema="meteorolog-wind-direction/1",
        cardinality="bounded",
        rules=(
            "Directions are where the wind blows from, the resultant's too.",
            "Read the resultant's direction with its steadiness: near 0 it is noise.",
        ),
        rules_pl=(
            "Kierunek to ten, z którego wieje wiatr, także wypadkowej.",
            "Kierunek wypadkowej czytaj ze stałością: przy 0 jest szumem.",
        ),
        errors=_ERRORS,
        example_results=(
            {
                "by": "period",
                "sectors": 16,
                "calm_m_per_s": 0.5,
                "tables": [
                    {
                        "count": 4107,
                        "calm_count": 246,
                        "prevailing_direction_deg": 247.5,
                        "resultant_direction_deg": 191.9325,
                        "steadiness": 0.2159296,
                    }
                ],
            },
            {
                "by": "season",
                "sectors": 8,
                "tables": [
                    {
                        "season": "DJF",
                        "prevailing_direction_deg": 90.0,
                        "steadiness": 0.3749158,
                    }
                ],
            },
            {
                "by": "period",
                "tables": [
                    {
                        "count": 5,
                        "prevailing_direction_deg": 270.0,
                        "prevailing_share": 0.4,
                        "resultant_direction_deg": 295.8988,
                    }
                ],
            },
        ),
        function="meteorolog.operations.wind_direction",
        options=(*_SERIES, *_FILE, *_TABLES, _SECTORS, _CALM_MS, ATTRIBUTION),
        one_of=_ONE_OF,
        examples=(
            {"input_file": _HOURLY},
            {"input_file": _HOURLY, "by": "season", "sectors": 8},
            {
                "times": _INLINE_TIMES,
                "speed_m_per_s": _INLINE_SPEEDS,
                "direction_deg": _INLINE_DIRECTIONS,
            },
        ),
    ),
)
