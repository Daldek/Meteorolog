# Meteorolog: usage guide

Task-oriented guide to Meteorolog's commands, their inputs, the Python modules behind
them and the interfaces. Installation and the first run are in the
[README](../README.md); what each command computes and returns, field by field, in
[SPEC.md](SPEC.md); the formulas with their sources in [FORMULAS.md](FORMULAS.md).

1. [Interfaces](#1-interfaces)
2. [Inputs](#2-inputs)
3. [The climate of a station](#3-the-climate-of-a-station)
4. [The wind](#4-the-wind)
5. [Results, notices and versions](#5-results-notices-and-versions)
6. [Python modules](#6-python-modules)
7. [Batches, MCP and REST](#7-batches-mcp-and-rest)
8. [Hydrolog's names](#hydrologs-names)

## 1. Interfaces

Every command exists four times, generated from one catalog by Szkarpawa:

| Interface | Form |
|---|---|
| CLI | `meteorolog climate spi --input-file FILE --scales-months 1,3,6,12 --json` |
| Python | `meteorolog.run_command("climate spi", input_file=FILE, scales_months=[1, 3, 6, 12])` |
| MCP | the tool `meteorolog_climate_spi` with the options as arguments (`meteorolog mcp --allow-dir DIR`) |
| REST | `POST /api/v1/climate/spi` with the options as a JSON object (`meteorolog server`) |

A CLI flag is the option name with `-` for `_`; lists are comma-separated
(`--scales-months 1,3,6,12`) and objects JSON text. `--json` prints the
`meteorolog-result/1` envelope; without it the CLI prints a summary in Polish (`--lang
en` for English). `meteorolog <group> <verb> --help` lists the options,
`meteorolog commands schema --command "<name>"` gives them with units, bounds, rules
and examples, and `--check` validates a call without running it.

The examples below read the files `/data/meteorolog/meteo_daily.csv` (an Obserwator
daily export; the repository's `tests/fixtures/meteo_daily.csv` has that layout) and
`/data/meteorolog/wind_hourly.csv` (an Obserwator hourly export). In MCP the paths
must be absolute and inside `--allow-dir`. The REST server takes no path: its examples
give short series inline, whose incomplete months and years come back as `null`.

## 2. Inputs

### A daily series: the group `climate`

Inline, `dates` (ISO `YYYY-MM-DD`, strictly increasing) with one list per variable, as
many values as dates: `precipitation_mm`, `tmean_degc`, `tmax_degc`, `tmin_degc`,
`snow_cover_cm`, `fresh_snow_cm`. A command needs only its own variables.

`input_file` names a CSV file (comma or semicolon, a header row) or a JSON file.
Obserwator's daily export of a meteorological station
(`pl.imgw.meteo_climate_daily`, `pl.imgw.meteo_precip_daily`, `cz.chmu.meteo_daily`)
loads unchanged: the column options default to its names, and a name without the unit
in square brackets is enough (`P` finds `P [mm]`):

| Option | Default | Variable |
|---|---|---|
| `date_column` | `date` | ISO dates |
| `precipitation_column` | `P` | daily precipitation [mm] |
| `precipitation_flag_column` | `P_flag`, when present | its flags; `accumulated` marks the total of the missing days before it |
| `tmean_column`, `tmax_column`, `tmin_column` | `Tmean`, `Tmax`, `Tmin` | daily air temperature [°C] |
| `snow_cover_column` | `snow_cover` | snow depth [cm] |
| `fresh_snow_column` | `fresh_snow`, when present | fresh snow [cm] |

```bash
obserwator series export --dataset pl.imgw.meteo_climate_daily --station CODE --variables P,Tmax,Tmin,Tmean,snow_cover --format csv --output /data/meteorolog/meteo_daily.csv
meteorolog climate precipitation --index sums --input-file /data/meteorolog/meteo_daily.csv --json
```

The unit in a header is heeded ([ADR-004](decisions/004-the-unit-in-the-header-of-a-column.md)):
`P [cm]`, `Tmax [K]`, `Tmax [degF]` or `snow_cover [m]` is converted, and a unit that does
not convert is refused (`validation_error`, `details.reason` `unit_mismatch`), such as
`P [0.1 mm]`. So is the `unit` of a `hydrolog-series/1` and the end of a name
(`P_cm`, `Tmax_K`, `wind_speed_kmh`; not `_m` and `_in`). A column without a unit is taken
in the unit of the table above.

A missing value is an empty cell (`null` in a JSON file) or a day left out. A provider's
code of a gap is a number and is refused: `validation_error` with `details.reason`
`gap_code`, `variable`, `value` (the code), `count`, `first_row` and `first_date`. The
codes are the nines providers write, two to five with up to three more behind the point,
of either sign (99.9, 999, -999, 9999.9, 99999.999). What decides
([ADR-003](decisions/003-a-providers-code-of-a-gap.md)):

| Value | Refused |
|---|---|
| any code in a temperature (outside -89.2 to 56.7 °C) | always |
| a code below 0, or above 1825 mm or 1182 cm | always |
| 99 to 999.999 mm or cm | when it occurs three times or more, and more often than all the other values within a tenth of it |
| 999 to 999.999 mm or cm | also when it occurs once and no other value is half as large |

A code of the last two rows is kept as a value when half its runs or more stand beside a
value at least half as large: a deep snow cover comes from a depth like it. So a day of
99.9 mm is computed, and so is a month of 99 cm of snow. One or two codes of 99.9 in a
precipitation cannot be told from such days: look at the largest values of a file whose
codes you do not know. Obserwator's exports hold no codes.

A JSON file whose `schema` is `hydrolog-series/1` (Archiwista's series of a station),
alone or inside Archiwista's hand-off `nogat-handoff/1`, is read as the columns `date`
and its variable (`P`), with the hand-off's `attribution` and `terms_notice` as the
lines of the run (Hydrolog's ADR-0068).

### Years, periods and reference periods

`climate precipitation`, `spells`, `spi` and `temperature` count calendar years, or
hydrological years (1 November to 31 October, named after the year they end in) with
`year_type hydrological`; `climate snow` counts winters (1 August to 31 July, named
after the year they end in), `climate hydrothermal` calendar years. `years`
chooses the period, one range: `1991-2020`, `1991-`, `-2020` or `2024`, by default every
year with a value; a period keeps the days of its years only.

The normals of `climate precipitation` (`--index sums`, `heavy`, `seasonality`),
`climate spi` and `climate temperature --index means` are those of the period unless
`reference_years` chooses another reference, such as the standard normal `1991-2020`: the years of the period keep their own values, and only the
baselines come from the reference (the normals with the percentages of normal and the
anomalies, the percentiles of `heavy`, the gamma fits of the SPI). The normal of a
year, half-year or season is the sum of the monthly normals (their mean for Tmean;
WMO-No. 1203, 4.3.3). A reference period shorter than 30 years adds the notice
`short_reference_period`.

Missing days follow WMO-No. 1203: a monthly sum needs every day (an accumulated total
stands for the missing days before it), a monthly mean or count fewer than 11 missing
days and fewer than 5 in a row (a count is scaled to the month), an annual value its
12 months; annual maxima, percentile sums, spells and the hydrothermal season need
every day. A value without its days is `null`, and a normal from fewer than 80 % of the
reference years is `null` with `normal_not_computed`.

### A sub-daily wind series: the group `wind`

Inline, `times` (ISO 8601 instants, strictly increasing; `Z` or an offset, and an
instant without a zone is UTC) with `speed_m_per_s` [m/s], `direction_deg` [°, where the
wind blows from, clockwise from north; 0 and 360 are north] for `wind rose` and `wind
direction`, and `gust_m_per_s` [m/s] for `wind speed`, which reads no direction. From a
file, Obserwator's hourly or 10-minute export loads unchanged: `time_column` (`time`),
`speed_column` (`wind_speed`, finds `wind_speed [m/s]`), `direction_column`
(`wind_direction`, not for `wind speed`), `gust_column` (`wind_gust`, when the file has
it; `wind speed` only), `direction_variable_column` (`wind_variable`, when the file has
it; not for `wind speed`).

```bash
obserwator series export --dataset pl.gdanskiewody.meteo_hourly --station CODE --variables wind_speed,wind_direction --format csv --output /data/meteorolog/wind_hourly.csv
```

`years` are calendar years in UTC. `by` chooses the tables:
`period` (default, one table), `year`, `season` (DJF, MAM, JJA, SON, each over all
years) or `month` (each calendar month over all years). A share is a share of the
observations counted, which for a regular series is a share of time; hourly and
10-minute series are read alike. A series that goes from one step to another counts the
shorter one more: the notice `step_changes` names the tables that hold both, the steps
(the medians of the calendar months) and the first change. Choose `years` of one step. A speed below `calm_m_per_s` (0.5 m/s by default) is a
calm, counted apart whatever its direction.

A missing value is an empty cell (`null` in a JSON file). A provider's code of a gap in a
speed or a gust is refused as in a daily series (above), with `first_time` instead of
`first_date`: any code below 0 or above 113.2 m/s, the highest gust measured (999, 999.9,
-999), always; 99 to 99.999 when it occurs three times or more, and more often than all the
other values within a tenth of it, unless it stands beside values at least half as large.
A direction outside 0 to 360 (999) is refused as `out_of_range`. The unit in a header is
heeded as in a daily series: `wind_speed [km/h]` and `wind_gust [kn]` are converted
(`knots`, `kt` and `kts` too), `wind_direction [rad]` is refused (`unit_mismatch`).

A station may report a wind without one direction. Say so with 1 in `direction_variable`
(inline) or in the column `wind_variable` of the file (0 elsewhere): `wind rose` and `wind
direction` do not read the direction beside it and count the observation apart
(`variable_count`) instead of as missing. Inline, where every item of a list is a number,
give any direction there. Obserwator's `pl.imgw.meteo_subdaily` has that column.

### The providers' lines

The lines that a data provider's terms require (IMGW-PIB, ČHMÚ, Gdańskie Wody) come
from the input: the attribution columns of an Obserwator export (`attribution`,
`terms_notice`, and `attribution_source`, `attribution_processed` in a file of
Obserwator 3.0.x or older), the `attribution` and `terms_notice` of a hand-off, or the
option `attribution` (`--attribution '["..."]'` for inline values). They return in the
envelope's `attribution` and `terms_notice`; pass them on with the result (Hydrolog's
ADR-0028). `wind rose` also prints them under its drawing.

## 3. The climate of a station

### Precipitation: `climate precipitation`

One `index` per call: `sums` (months, half-years, seasons, years, their normals and
the percentage of normal), `maxima` (the largest daily and `durations_days` sums, by
default 2, 3, 5 and 10 days, with dates), `days` (days at or above each of
`thresholds_mm`, by default 0.1, 1, 10 and 20 mm), `intensity` (SDII of the wet days,
P ≥ `wet_day_mm`, 1 mm by default), `heavy` (R95p and R99p, the sums above `percentiles`, 95
and 99, of the wet days of the reference period; at least 100 wet days, otherwise
`calculation_error`) and `seasonality` (the regime of the monthly normals, PCI and SI
with their classes). An option of another `index` is refused (`not_applicable`).

```bash
meteorolog climate precipitation --index sums --input-file /data/meteorolog/meteo_daily.csv --reference-years 1991-2020 --json
meteorolog climate precipitation --index maxima --input-file /data/meteorolog/meteo_daily.csv --durations-days 2,3,5,10 --json
curl -s -X POST http://127.0.0.1:8072/api/v1/climate/precipitation -H 'Content-Type: application/json' -d '{"index": "days", "dates": ["2024-07-01", "2024-07-02", "2024-07-03", "2024-07-04", "2024-07-05"], "precipitation_mm": [0, 4.2, 12.5, 0, 0.3]}'
```

```python
import meteorolog

envelope = meteorolog.run_command(
    "climate precipitation", index="sums", input_file="/data/meteorolog/meteo_daily.csv"
)
period = envelope.to_dict()["result"]["period"]
print(period["normal_mm"], period["normal_years"])   # 703.285 4 on tests/fixtures/meteo_daily.csv
```

MCP: the tool `meteorolog_climate_precipitation` with `{"index": "maxima",
"input_file": "/data/meteorolog/meteo_daily.csv", "durations_days": [2, 5]}`.

Read `period.normal_mm` and `years[].percent_of_normal` (`sums`),
`years[].durations[]` and `period.durations[]` (`maxima`), `years[].days` per
threshold (`days`), `years[].sdii_mm` (`intensity`), `years[].sums_mm` and
`years[].shares_percent` (`heavy`), `period.pci_class` and `period.si_class`
(`seasonality`). `sums_mm` is in mm, the index R95pTOT of the ETCCDI's list;
`shares_percent` is the same sum in % of the precipitation of the wet days, which
ClimPACT calls R95pTOT. The quantiles of
the annual maxima are Statystyk's `series frequency` on the values of `--index maxima`.

### Dry and wet spells: `climate spells`

Runs of days with P below `threshold_mm` (`kind dry`, default) or at least it (`kind
wet`); the threshold is 1 mm by default (CDD and CWD of the ETCCDI). A day without a
value ends a spell (`open_start`, `open_end`); a spell over the start of a year counts
whole in the year it ends (as ETCCDI's software and ECA&D). `min_duration_days` lists
only the longer spells, while the yearly and period summaries count every spell, which
keeps the result of a long record small.

```bash
meteorolog climate spells --input-file /data/meteorolog/meteo_daily.csv --kind dry --threshold-mm 1 --min-duration-days 10 --json
curl -s -X POST http://127.0.0.1:8072/api/v1/climate/spells -H 'Content-Type: application/json' -d '{"kind": "wet", "dates": ["2024-07-01", "2024-07-02", "2024-07-03", "2024-07-04", "2024-07-05"], "precipitation_mm": [0, 4.2, 12.5, 0, 0.3]}'
```

```python
envelope = meteorolog.run_command(
    "climate spells", kind="wet", threshold_mm=0.1, input_file="/data/meteorolog/meteo_daily.csv"
)
result = envelope.to_dict()["result"]
print(result["n_spells"], result["max_duration_days"])
```

MCP: the tool `meteorolog_climate_spells` with `{"input_file":
"/data/meteorolog/meteo_daily.csv", "min_duration_days": 10}`.

Read `n_spells`, `max_duration_days`, `spells[]`, `years[]` (the longest and the spells
of at least 10, 15 and 20 days of each complete year) and `period.classes[]` (the
distribution of durations).

### SPI and relative precipitation: `climate spi`

The SPI of each month for `scales_months` (1 to 48; default 1, 3, 6, 12): per calendar
month a gamma distribution of the positive k-month sums with the probability of zero
(Thom's estimates; McKee et al., 1993; WMO-No. 1090), fitted on the reference period
when its sums are known in 80 % of its years; otherwise `null` with `spi_not_fitted`.
With `--years` the sums of the first months take the months of the file before those years.
The SPI is held within ±3.09 (probabilities of 0.001 and 0.999): every rarer sum reads
±3.09, so two of them cannot be ranked by it.
Each month and year also in % of its normal with its class: years by Kaczorowska
(1962), months by the monthly limits of Tomaszewska (1994).

```bash
meteorolog climate spi --input-file /data/meteorolog/meteo_daily.csv --scales-months 1,3,6,12 --json
meteorolog climate spi --input-file /data/meteorolog/meteo_daily.csv --year-type hydrological --scales-months 1,3 --json
curl -s -X POST http://127.0.0.1:8072/api/v1/climate/spi -H 'Content-Type: application/json' -d '{"scales_months": [1], "dates": ["2024-07-01", "2024-07-02", "2024-07-03", "2024-07-04", "2024-07-05"], "precipitation_mm": [0, 4.2, 12.5, 0, 0.3]}'
```

```python
envelope = meteorolog.run_command(
    "climate spi",
    input_file="/data/meteorolog/meteo_daily.csv",
    scales_months=[3, 12],
    reference_years="1991-2020",
)
for year in envelope.to_dict()["result"]["years"]:
    print(year["year"], year["percent_of_normal"], year["precipitation_class"])
```

MCP: the tool `meteorolog_climate_spi` with `{"input_file":
"/data/meteorolog/meteo_daily.csv", "scales_months": [1, 3, 6, 12]}`.

Read `months[].spi` (one value per scale), `months[].precipitation_class`,
`years[].precipitation_class` and `period.scales[].fits[]` (the gamma parameters).

### Air temperature: `climate temperature`

One `index` per call: `means` (monthly and annual Tmean, Tmax, Tmin, the normal and the
anomaly, the extremes with dates), `days` (FD `frost_days`, Tmin < 0 °C; the
freeze-thaw days `freeze_thaw_days`, Tmin < 0 °C < Tmax, IMGW-PIB's „dni
przymrozkowe”; ice, summer, hot days and tropical nights; each threshold an option),
`degree_days` (growing above `growing_base_degc`, 5 °C; heating `heating_base_degc` − Tmean,
18 °C, on the days with Tmean at most `heating_limit_degc`, 15 °C, Eurostat's rule) and
`range` (the mean daily range).

```bash
meteorolog climate temperature --index means --input-file /data/meteorolog/meteo_daily.csv --json
meteorolog climate temperature --index days --input-file /data/meteorolog/meteo_daily.csv --hot-tmax-degc 30 --json
curl -s -X POST http://127.0.0.1:8072/api/v1/climate/temperature -H 'Content-Type: application/json' -d '{"index": "range", "dates": ["2024-07-01", "2024-07-02", "2024-07-03", "2024-07-04", "2024-07-05"], "tmax_degc": [24.1, 22.0, 19.5, 23.8, 27.2], "tmin_degc": [12.3, 13.0, 11.8, 12.9, 15.1]}'
```

```python
envelope = meteorolog.run_command(
    "climate temperature",
    index="degree_days",
    input_file="/data/meteorolog/meteo_daily.csv",
    year_type="hydrological",
)
print(envelope.to_dict()["result"]["period"]["heating_degree_days"])
```

MCP: the tool `meteorolog_climate_temperature` with `{"index": "days",
"input_file": "/data/meteorolog/meteo_daily.csv"}`.

`means` and `degree_days` need Tmean, `days` Tmin and Tmax, `range` Tmax and Tmin. Read
`years[]` and `period` with their `months[]`: `tmean_degc`, `anomaly_degc`, `normal_degc`
(`means`); `frost_days`, `freeze_thaw_days`, `ice_days`, `summer_days`, `hot_days`,
`tropical_nights` (`days`); `growing_degree_days`, `heating_degree_days`; `dtr_degc`.

### Snow cover: `climate snow`

Each winter (1 August to 31 July, named after the year it ends in): the days with a
cover of at least 1 cm (scaled per month by WMO-No. 1203), the largest depth with its
day, the first and the last day with cover and the fresh snow. A winter counts only
when every month from October to May has enough days; `short_months` lists those that
have not, in the winter's order, and is `[]` for a complete winter.

```bash
meteorolog climate snow --input-file /data/meteorolog/meteo_daily.csv --json
curl -s -X POST http://127.0.0.1:8072/api/v1/climate/snow -H 'Content-Type: application/json' -d '{"dates": ["2024-01-10", "2024-01-11", "2024-01-12"], "snow_cover_cm": [0, 3, 5]}'
```

```python
envelope = meteorolog.run_command("climate snow", input_file="/data/meteorolog/meteo_daily.csv")
period = envelope.to_dict()["result"]["period"]
print(period["mean_cover_days"], period["max_depth_cm"], period["max_date"])
```

MCP: the tool `meteorolog_climate_snow` with `{"input_file":
"/data/meteorolog/meteo_daily.csv", "years": "2020-"}`.

### The hydrothermal coefficient: `climate hydrothermal`

Sielianinov's k = P / (0.1 Σt) of each month April to September (Skowera and Puła,
2004) and of the season, the days of April to September with Tmean > 10 °C (Miś, 2026,
eq. 4), with the nine classes of Skowera and Puła. The season needs both values on
every day of April to September.

```bash
meteorolog climate hydrothermal --input-file /data/meteorolog/meteo_daily.csv --json
curl -s -X POST http://127.0.0.1:8072/api/v1/climate/hydrothermal -H 'Content-Type: application/json' -d '{"dates": ["2024-07-01", "2024-07-02", "2024-07-03", "2024-07-04", "2024-07-05"], "precipitation_mm": [0, 4.2, 12.5, 0, 0.3], "tmean_degc": [18.2, 17.5, 15.6, 18.4, 21.0]}'
```

```python
envelope = meteorolog.run_command(
    "climate hydrothermal", input_file="/data/meteorolog/meteo_daily.csv"
)
for year in envelope.to_dict()["result"]["years"]:
    print(year["year"], year["season_coefficient"], year["season_class"])
```

MCP: the tool `meteorolog_climate_hydrothermal` with `{"input_file":
"/data/meteorolog/meteo_daily.csv", "years": "-2022"}`.

## 4. The wind

The three `wind` commands take the same series and the same `by` and `years`
([section 2](#a-sub-daily-wind-series-the-group-wind)); each returns one
table per period, year, season or month.

### The wind rose: `wind rose`

The shares of the observations by direction sector and speed class. `sectors` is 8, 16
(default) or 36; sector 0 is centred on north and each sector is half-open
[c − w/2, c + w/2), so with 16 sectors north runs from 348.75° to 11.25° and 360° is
north. `class_bounds_m_per_s` gives the lower bounds of the speed classes, by default the
Beaufort scale of WMO-No. 8 (2024), Vol. I, Table 5.1 (0, 0.3, 1.6, 3.4, 5.5, 8.0,
10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7 m/s), each class half-open and the last open;
a bound below `calm_m_per_s` is replaced by it. Calms (speed below `calm_m_per_s`, 0.5 m/s)
and variable winds are counted apart and belong to the total. The counting is Statystyk's `statystyk.rose`.

Directions given in tens of degrees need `sectors` 36: of 16 sectors those on north,
east, south and west hold three such directions and the others two, so they come out
about a third too large and the others a tenth too small, and the prevailing direction
may be wrong. The counts are not corrected; the notice `directions_in_tens` names the tables,
in `wind direction` too.

With `output` the roses are drawn as one SVG file (one rose per table, as small
multiples) in the Nogat kit's colours, with the data's attribution under them;
`--check` plans the write and an existing file is replaced only with `--force`.

```bash
meteorolog wind rose --input-file /data/meteorolog/wind_hourly.csv --json
meteorolog wind rose --input-file /data/meteorolog/wind_hourly.csv --by season --sectors 8 --output /data/meteorolog/wind_rose.svg --check --json
meteorolog wind rose --input-file /data/meteorolog/wind_hourly.csv --by season --sectors 8 --output /data/meteorolog/wind_rose.svg --force --json
curl -s -X POST http://127.0.0.1:8072/api/v1/wind/rose -H 'Content-Type: application/json' -d '{"times": ["2024-07-01T00:00Z", "2024-07-01T01:00Z", "2024-07-01T02:00Z", "2024-07-01T03:00Z"], "speed_m_per_s": [3.2, 0.3, 5.8, 7.1], "direction_deg": [270, 90, 255, 260], "sectors": 8}'
```

```python
envelope = meteorolog.run_command(
    "wind rose",
    input_file="/data/meteorolog/wind_hourly.csv",
    by="month",
    class_bounds_m_per_s=[0.5, 2.0, 4.0, 6.0, 8.0, 10.0],
    output="/data/meteorolog/wind_rose.svg",
    force=True,
)
```

MCP: the tool `meteorolog_wind_rose` with `{"input_file":
"/data/meteorolog/wind_hourly.csv", "by": "season", "output":
"/data/meteorolog/wind_rose.svg"}`; the server writes it only with `--allow-writes`,
otherwise it returns the plan. Over REST the rose comes back as its table only.

Read, per table, the counts and shares by sector and class with their sector and class
totals, the calm and the variable count and share, the missing observations and the
prevailing sector. The sector shares, `calm_share` and `variable_share` add up to 1.

### Speed statistics: `wind speed`

Per table the count, missing, mean, standard deviation, minimum and maximum with its
time, `percentiles` (default 10, 25, 50, 75, 90, 95, 99), the share at or above each of
`thresholds_m_per_s` (default 5, 10, 15, 20 m/s), the mean power density ½ρ·mean(v³)
(`air_density_kg_per_m3`, default 1.225 kg/m³) and the Weibull fit by maximum likelihood of
the positive speeds (Seguro and Lambert, 2000: shape k and scale c, with the fitted
mean cΓ(1 + 1/k) and power density ½ρc³Γ(1 + 3/k)). With a gust series (`gust_m_per_s` or
`gust_column`) also the largest gust with its time and the mean gust factor of the
pairs whose mean speed is above `gust_factor_min_speed_m_per_s` (default 4 m/s; WMO-No. 8
(2024), Vol. I, Chapter 5, Annex).

The Weibull distribution describes the wind when it blows: speeds of zero are left out
(`weibull.zero_count`), so its mean and power density exceed those of all
observations by about the factor (`count` + `zero_count`) / `count`.

The gust factor needs a gust and a mean speed of the same period. A pair whose gust is
below its mean speed is impossible (some files write 0 for a gust not recorded): it is
left out and counted in `gust_below_mean`, with the notice of the same name. In a
series with a step above 10 minutes the periods are not known, and the notice
`gust_period_unknown` says so: hourly files often hold the largest gust of the hour
beside the mean of 10 minutes.

```bash
meteorolog wind speed --input-file /data/meteorolog/wind_hourly.csv --json
meteorolog wind speed --input-file /data/meteorolog/wind_hourly.csv --by month --thresholds-m-per-s 3,5,10 --json
curl -s -X POST http://127.0.0.1:8072/api/v1/wind/speed -H 'Content-Type: application/json' -d '{"times": ["2024-07-01T00:00Z", "2024-07-01T01:00Z", "2024-07-01T02:00Z", "2024-07-01T03:00Z"], "speed_m_per_s": [3.2, 4.4, 5.8, 7.1], "gust_m_per_s": [6.0, 8.1, 10.2, 12.5]}'
```

```python
envelope = meteorolog.run_command(
    "wind speed",
    input_file="/data/meteorolog/wind_hourly.csv",
    by="year",
    air_density_kg_per_m3=1.2,
)
```

MCP: the tool `meteorolog_wind_speed` with `{"input_file":
"/data/meteorolog/wind_hourly.csv", "by": "season"}`.

The Weibull shape is solved iteratively (`meteorolog.weibull`), so its reference cases
are compared within 1e-6 across machines.

### Direction statistics: `wind direction`

Per table, calms excluded (`calm_m_per_s`, 0.5 m/s): the prevailing direction (the sector of
`sectors`, 8, 16 or 36, with most observations, and its share), the speed-weighted
resultant wind (its direction, speed, the mean speed and the steadiness, resultant
speed / mean speed, from 0 for opposed winds to 1 for one direction; Berkovic, 2018)
and the unit-vector mean direction with its mean resultant length. The resultant is
Statystyk's `resultant_vector`; every direction is where the wind blows from.

```bash
meteorolog wind direction --input-file /data/meteorolog/wind_hourly.csv --by season --json
curl -s -X POST http://127.0.0.1:8072/api/v1/wind/direction -H 'Content-Type: application/json' -d '{"times": ["2024-07-01T00:00Z", "2024-07-01T01:00Z", "2024-07-01T02:00Z", "2024-07-01T03:00Z"], "speed_m_per_s": [3.2, 4.4, 5.8, 7.1], "direction_deg": [270, 280, 255, 260]}'
```

```python
envelope = meteorolog.run_command(
    "wind direction", input_file="/data/meteorolog/wind_hourly.csv", by="month", sectors=8
)
```

MCP: the tool `meteorolog_wind_direction` with `{"input_file":
"/data/meteorolog/wind_hourly.csv", "by": "month"}`.

## 5. Results, notices and versions

A command returns `meteorolog-result/1`: `result` with its own `schema`
(`meteorolog-<group>-<verb>/1`, JSON Schemas in `src/meteorolog/schemas/`),
`computation_version`, `formula_versions` (the version of each formula spec used),
`notices`, `inputs` (the options after normalization) and, when the input carries them,
`attribution` and `terms_notice`. The unit is in each field's name (`_mm`, `_c`, `_cm`,
`_ms`); `NaN` and infinities are `null`. An error is a `meteorolog-error/1` document
with a code of Nogat's registry; in Python it is raised as a `meteorolog.SzkarpawaError`
subclass.

`notices` are non-fatal warnings (`level`, `code`, `message`, `details`); decide by
`code`. The climate commands' own codes: `accumulated_totals`, `normal_not_computed`,
`short_reference_period`, `spi_not_fitted`; the wind commands': `step_changes`,
`directions_in_tens`,
`gust_below_mean`, `gust_period_unknown`, `groups_left_out`, `weibull_not_fitted`; the
framework adds others
(`meteorolog commands schema` lists each command's).

`computation_version` is an integer per command (Nogat CMP-2.9), which
`meteorolog commands schema` gives. It is raised whenever the
command's result or error for the same input and options can change: store it with a
result and compute again when it differs. The reference corpus
`tests/reference/<group>/<verb>.json` guards it.

## 6. Python modules

`meteorolog.run_command` and the other catalog functions are the stable entry points, with
`meteorolog.TOOL`, the catalog as Szkarpawa's `Tool`, whose `formula_specs()` are the specs of
the formulas;
`meteorolog.operations` has one typed function per command (`climate_precipitation`,
..., `climate_hydrothermal`, `wind_rose`, `wind_speed`, `wind_direction`). The
computations behind them:

| Module | Contents |
|---|---|
| `meteorolog.precipitation` | `precipitation_sums`, `precipitation_maxima`, `precipitation_days`, `precipitation_intensity`, `heavy_precipitation`, `precipitation_seasonality`; the formulas `wet_day_intensity`, `wet_day_percentile`, `heavy_precipitation_share`, `precipitation_concentration_index`, `pci_class`, `si_class` |
| `meteorolog.spells` | `precipitation_spells`, `spell_lengths` |
| `meteorolog.spi` | `standardized_precipitation_index`; `fit_gamma`, `spi_values`, `year_precipitation_class`, `month_precipitation_class` |
| `meteorolog.temperature` | `temperature_means`, `temperature_days`, `degree_days`, `temperature_range`; `threshold_days`, `daily_degree_days` |
| `meteorolog.snow` | `snow_cover` |
| `meteorolog.hydrothermal` | `hydrothermal_coefficient`; `sielianinov_coefficient`, `sielianinov_class` |
| `meteorolog.seasonality_index` | `seasonality_index` (Walsh and Lawler) |
| `meteorolog.weibull` | `weibull_maximum_likelihood`, `weibull_moments` |
| `meteorolog.wind` | the rose tables, speed and direction statistics of `wind` |
| `meteorolog.catalog.inputs` | `read_table`, `parse_dates`, `parse_times`, `SeriesColumns`, `Table` |

Each formula is declared by its spec (Nogat's computation standard) in the `SPECS` or
`TIER_B` of its module; [FORMULAS.md](FORMULAS.md) is generated from them.

```python
from meteorolog.spi import year_precipitation_class
from meteorolog.weibull import weibull_moments

print(year_precipitation_class(74.5))       # Kaczorowska's class of 74.5 % of normal
print(weibull_moments(2.0, 2.0, 1.0))      # shape 2 (Rayleigh), scale 2 m/s, air density 1 kg/m3
```

## 7. Batches, MCP and REST

`commands batch` runs catalog calls of a JSON Lines file (`input_file`, one
`{"command": ..., "options": {...}}` per line) or inline (`calls`) in one process; the
envelope's `items` hold each call's outcome, `status` is `partial` or `failed` when
calls fail. With `--output` it writes the outcomes to a file (`--check` plans,
`--force` replaces).

`meteorolog mcp --allow-dir DIR [--allow-writes] [--tools FAMILIES]` serves the commands
as MCP tools over stdio; paths must be absolute and inside an allowed directory
(`forbidden` otherwise), and `wind rose` writes its SVG only with `--allow-writes`.
`meteorolog server [--host HOST] [--port PORT]` serves `/api/v1/<group>/<verb>`,
`GET /api/v1/server` and `GET /api/v1/openapi.json`; it takes no path, so give `dates`
with the daily values or `times` with the wind's values, and `commands batch` and
`config show` need the server's key ([below](#rest-server)). MCP client configurations
are [below](#mcp-server) too.

## Hydrolog's names

Meteorolog was cut from Hydrolog `0.12.0`
([ADR-001](decisions/001-the-cut-from-hydrolog-and-the-wind.md)) with its options and
results under new names; what changed since is in the [changelog](../CHANGELOG.md).
Meteorolog keeps no alias (Hydrolog mapped `hydrolog meteo <verb>` to these commands
through `0.14.x`).

| Hydrolog `0.12.0` | Meteorolog |
|---|---|
| `meteo precipitation`, `hydrolog_meteo_precipitation`, `hydrolog-meteo-precipitation/1` | `climate precipitation`, `meteorolog_climate_precipitation`, `meteorolog-climate-precipitation/1` |
| `meteo spells` | `climate spells` |
| `meteo spi` | `climate spi` |
| `meteo temperature` | `climate temperature` |
| `meteo snow` | `climate snow` |
| `meteo hydrothermal` | `climate hydrothermal` |
| `hydrolog.operations.meteo_precipitation`, ... | `meteorolog.operations.climate_precipitation`, ... |
| `hydrolog.statistics.meteo_<x>` | `meteorolog.<x>` |
| `hydrolog.statistics._climate` | `meteorolog._climate` |
| `hydrolog.statistics.regime` (`seasonality_index`) | `meteorolog.seasonality_index` |
| `hydrolog.catalog.inputs` | `meteorolog.catalog.inputs` |
| `hydrolog.HydrologError` | `meteorolog.SzkarpawaError` |
| `HYDROLOG_*` settings | `METEOROLOG_*` |

The operation ids and result schemas of the other commands follow the same pattern:
`hydrolog_meteo_<verb>` → `meteorolog_climate_<verb>`, `hydrolog-meteo-<verb>/1` →
`meteorolog-climate-<verb>/1`.

## Installation options

Meteorolog is not on PyPI; install it from its tag.
It needs Python 3.12 or newer. For a Python project use
`uv add "meteorolog @ git+https://github.com/Daldek/Meteorolog.git@v0.3.0"`;
for the CLI with MCP and REST dependencies use
`uv tool install "meteorolog[all] @ git+https://github.com/Daldek/Meteorolog.git@v0.3.0"`.
With pip: `pip install "meteorolog @ git+https://github.com/Daldek/Meteorolog.git@v0.3.0"`.
The optional extras are `mcp` (MCP SDK), `server` (Starlette and uvicorn), and `all`
(both); the ordinary install runs every analysis without them.

## For AI agents

- [llms.txt](../llms.txt) and [AGENTS.md](../AGENTS.md) state the scope, the workflow, the
  error codes and typical flows (precipitation normals and the SPI from an Obserwator
  daily export, a wind rose and the wind's speed from its hourly export); both are
  generated from the command catalog. `meteorolog commands guide --format agents` (or
  `llms`) prints them; `--format agents-md-block --inject AGENTS.md` puts a compact
  block into another repository's AGENTS.md.
- The catalog is served by the tool: `meteorolog commands list` and
  `meteorolog commands schema --command "climate precipitation"`; in MCP the tools
  `meteorolog_commands_list` and `meteorolog_commands_schema`; `--schema` after any
  command prints its description instead of running it.
- Work in four steps: discover, check, run, read. A result is a `meteorolog-result/1`
  envelope, an error a `meteorolog-error/1` document. `wind rose` writes its SVG only
  with `--output`, `commands guide` and `commands batch` theirs with `--output`;
  `--check` returns the plan and an existing file is replaced only with `--force`.

## MCP server

`meteorolog mcp` (extra `mcp`) serves the catalog over stdio: one tool per command,
named by its `operation_id`, with its input schema and the envelope as output. Replace
`/path/to/data` with the directory that holds your input files.

Claude Code:

```sh
claude mcp add meteorolog -- uvx --from "meteorolog[mcp] @ git+https://github.com/Daldek/Meteorolog.git@v0.3.0" meteorolog mcp --allow-dir /path/to/data
```

Cursor (`.cursor/mcp.json`; VS Code's `.vscode/mcp.json` has the key `servers` and
`"type": "stdio"`):

```json
{
  "mcpServers": {
    "meteorolog": {
      "command": "uvx",
      "args": [
        "--from", "meteorolog[mcp] @ git+https://github.com/Daldek/Meteorolog.git@v0.3.0",
        "meteorolog", "mcp", "--allow-dir", "/path/to/data"
      ]
    }
  }
}
```

- `--allow-dir DIR` (repeatable): the only directories in which tools read and write
  files; without it every path option is refused (`forbidden`), while values given
  inline still work.
- `--allow-writes`: lets `wind rose` (its SVG), `commands guide` and `commands batch`
  write inside the allowed directories; without it they run as `check` and return the
  plan.
- `--tools FAMILIES`: comma-separated families, a command group (`climate`, `wind`,
  `config`, `commands`) or `core` (`commands list`, `commands schema`).

## REST server

`meteorolog server` (extra `server`) serves the catalog over HTTP on `127.0.0.1:8072`
(`--host`, `--port`): each command at `/api/v1/<group>/<verb>` (`POST` with the options
as a JSON object for the analyses) answering the `meteorolog-result/1` envelope, errors
as `application/problem+json`, `GET /api/v1/server` (`nogat-server/1`),
`GET /api/v1/openapi.json` and the jobs of `commands batch` at `POST /api/v1/jobs`
(`nogat-job/1`). The server takes no file path: the data come in the request (`dates`
with the daily values, or `times` with the wind's values), and `wind rose` returns its
table without the SVG. `commands batch` and `config show` need the run key in the header
`X-API-Key`: the value alone in `~/.config/nogat/keys/meteorolog-api.key` (Linux; mode
`0600`), else in the file `METEOROLOG_API_KEY_FILE` names; without a key they answer
`401`.

The port is the setting `port`, else 8072. The server answers for `localhost`, the
loopback addresses and `--host`; name in `hosts` a public name, a container's name or
the address behind `--host 0.0.0.0`, or it answers `403`. One client gets
`request_limit` requests in `request_window` seconds and `job_limit` active jobs, else
`429`. With `keys/meteorolog-front.key` (else the file `METEOROLOG_FRONT_KEY_FILE`
names), a line `<client> <64 hexadecimal digits>` per key, every request but `/health`
needs `Authorization: Bearer <key>`, each key has the limits for itself, and
`commands batch` and `config show` answer `403`. A key in a variable, a blank `*_FILE`
variable or a file open to others stops the start. These rules are Szkarpawa's ([its
guide](https://github.com/Daldek/Szkarpawa/blob/main/docs/USAGE.md#the-server)).

```bash
curl -s -X POST http://127.0.0.1:8072/api/v1/climate/spells -H 'Content-Type: application/json' -d '{"dates": ["2024-07-01", "2024-07-02", "2024-07-03", "2024-07-04"], "precipitation_mm": [0, 0.4, 12.5, 0]}'
```

## Errors and exit codes

An error exits with a registry code and, with `--json`, ends stderr with a
`meteorolog-error/1` JSON line (`code`, `title`, `message`, `hint`, `details`,
`exit_code`); Python raises `meteorolog.SzkarpawaError` subclasses with the same
`code`, `details` and `hint`, MCP returns the document in an `isError` result and REST
in a problem document. The shared registry:
[ERROR_REGISTRY.md](https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md).

| Code | Exit | Typical cause |
|---|---|---|
| `validation_error` | 2 | unknown command; missing, unknown or out-of-range option; a provider's code of a gap in a daily series, a wind speed or a gust (`gap_code`) |
| `not_found` | 3 | missing input file (`path_missing`) |
| `conflict` | 4 | the SVG of `wind rose` or the output of `commands guide` or `commands batch` exists |
| `missing_dependency` | 6 | the extra `mcp` or `server` is not installed |
| `data_error` | 7 | malformed CSV or JSON, a missing column |
| `forbidden` | 12 | a path outside `--allow-dir` |
| `calculation_error` | 13 | valid input without a result (fewer than 100 wet days for `climate precipitation --index heavy`) |

Also `internal_error` (1), `io_error` (9), `cancelled` (130) and `terminated` (143).

```python
import json

import meteorolog

try:
    meteorolog.run_command("climate spi", dates=["2024-07-01"], precipitation_mm=[0.0], scales_months=[60])
except meteorolog.SzkarpawaError as error:
    print(json.dumps({"code": error.code, "exit_code": error.exit_code, "details": error.details}))
```

```json output
{"code": "validation_error", "exit_code": 2, "details": {"option": "scales_months", "reason": "out_of_range", "index": 0, "maximum": 48, "value": 60.0}}
```

## Data and settings

Meteorolog downloads nothing, needs no account and keeps no store or cache. Input is
numbers or local files: CSV (comma or semicolon) and JSON tables, Obserwator's daily
and sub-daily exports unchanged, and `hydrolog-series/1` alone or in Archiwista's
`nogat-handoff/1`. The data keep the licence of their source; the providers' lines of
an input (its attribution columns, a hand-off's `attribution` and `terms_notice`, or
the option `attribution`) are carried into the envelope, to pass on with the result,
and `wind rose` prints them under its drawing. A command writes only the file named by
`--output`.

Settings (`lang`, `log_level`, `data_dir`, `state_dir` and the server's `port`, `hosts`,
`request_limit`, `request_window`, `job_limit`) come from, in order: the command-line
option, `METEOROLOG_<KEY>`, `NOGAT_<KEY>`, `nogat.toml` (section `[meteorolog]`, then
`[nogat]`) in the user config directory or at `NOGAT_CONFIG`, then the default;
[.env.example](../.env.example) describes each variable. `port` is Meteorolog's own:
`METEOROLOG_PORT` or `[meteorolog]`, no shared key. The server's keys stand in files
([REST server](#rest-server)). `meteorolog config show` prints every setting with its
source.

