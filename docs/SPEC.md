# Meteorolog — specification

**Date:** 2026-12-13
**Status:** living specification of version `0.5.1` (tag `v0.5.1`, 2026-12-29): the
meteorological statistics cut from Hydrolog `0.12.0` and the wind; decisions:
[DECISIONS.md](DECISIONS.md); usage:
[USAGE.md](USAGE.md); formulas: [FORMULAS.md](FORMULAS.md) (generated from the specs).
**Dependencies:** Szkarpawa `v0.9.1` (git tag, Nogat REL-5.1): the `Tool` declaration,
the catalog and dispatch, the envelope `meteorolog-result/1`, the error registry, the
CLI, the MCP and REST servers, the guides, the formula machinery and
`szkarpawa.testing` (corpus, formulas). Statystyk `v0.6.1` (git tag): the run logic of
the spells (`statystyk.events`), the counting of the rose and the resultant vector
(`statystyk.directions`). NumPy and SciPy for the computations.
**Standard:** Nogat 1.8 (DEVELOPMENT_STANDARDS, AGENT_INTERFACE, COMPUTATIONS).

Document conventions: names of the code, options and fields in `code`; „ADR-001” is
Meteorolog's record, „ADR-00NN” (four digits) Hydrolog's, inherited; „CMP-”, „AGI-”,
„DEV-”, „ECO-” are Nogat's requirements and decisions.

## 1. Purpose and users

### 1.1 Problem

Hydrolog `0.12.0` held the meteorological statistics of a station (precipitation,
spells, SPI, air temperature, snow cover, the hydrothermal coefficient) beside its
hydrology. Obserwator calls them for the meteorological stations it stores, and the
wind was missing: its rose drawn as a picture, the statistics of its speed and
direction. Nogat ECO-105 makes the meteorology a tool of its own that uses Statystyk's
general statistics and no domain tool.

### 1.2 Purpose

Meteorolog computes the climatology of a station and its wind, offline, from numbers or
local files, through four interfaces with one catalog (Python, CLI, MCP, REST). Its
results for the moved commands equal Hydrolog `0.12.0`'s on the same inputs (M1's
check), and each command publishes a `computation_version` so that stored results can
be carried across releases (CMP-2.9).

### 1.3 Boundaries

Meteorolog is not:

- a source of data: it fetches nothing (Obserwator exports the series, Archiwista hands
  them off);
- a general statistics tool: the frequency of annual maxima, trends, homogeneity and
  duration curves are Statystyk's (`statystyk series frequency` on the maxima of
  `climate precipitation`);
- a hydrological tool: design precipitation (design storms, hyetographs) and
  everything about runoff stay in Hydrolog ([ADR-001](decisions/001-the-cut-from-hydrolog-and-the-wind.md));
- a store: it writes no file but the one named by `--output` of `wind rose`,
  `commands guide` and `commands batch`, and keeps no cache;
- a GUI: people use Obserwator's, which draws the rose from stored results (planned).

### 1.4 Users and modes

| User | Mode |
|---|---|
| An engineer or researcher | CLI, Python |
| An AI agent | MCP (`meteorolog mcp`), CLI with `--json`, the guides `AGENTS.md`, `llms.txt` |
| Obserwator | its registry runs `meteorolog climate ...` and `meteorolog wind ...` and stores the envelopes; its GUI shows the rose on the meteorological stations' cards |
| A web client, Latarnik | REST (`meteorolog server`) |

## 2. Glossary

| Term | Meaning |
|---|---|
| Calendar year | January to December; the default year of `climate` and the year of `wind` (in UTC) |
| Hydrological year | 1 November to 31 October, named after the year in which it ends (`year_type` `hydrological`) |
| Winter | the snow season 1 August to 31 July, named after the year in which it ends (`climate snow`) |
| Reference period | the years of the normals, percentiles and SPI fits (`reference_years`); by default the analysed period |
| Normal | the mean of a month's values over the reference period with values in at least 80 % of its years (WMO-No. 1203); a year's, half-year's or season's normal is the sum (for Tmean the mean) of its monthly normals |
| Accumulated total | a precipitation value flagged `accumulated`: the total of the missing days before it |
| Sector | one of 8, 16 or 36 equal direction ranges, sector 0 centred on north, each half-open [c − w/2, c + w/2) |
| Calm | an observation whose speed is below `calm_m_per_s`; its direction is not read |
| Variable wind | an observation that is no calm and whose wind had no one direction, as the station reported |
| Table | one summary of a `wind` command: the period, or a year, a season (DJF, MAM, JJA, SON over all years) or a calendar month over all years (`by`) |
| Envelope | the document `meteorolog-result/1` a command returns |
| Result schema | the id of a command's document, `meteorolog-<group>-<verb>/1` |
| Notice | a non-fatal warning in the envelope, `{level, code, message, details}` |
| Formula spec | the declaration of a formula (Tier A) or a calendar or run (Tier B) by Nogat's computation standard, with its version |
| Computation version | an integer per command, raised whenever its result for the same input can change (CMP-2.9) |
| Reference corpus | recorded cases per command with their canonical results, `tests/reference/` |
| Providers' lines | `attribution` and `terms_notice`, the lines a data provider's terms require (DEV §20) |

## 3. Use cases

- **UC-01. Precipitation climate of a station.** An Obserwator daily export →
  `climate precipitation` (`sums` with the normals of 1991–2020 as the reference,
  `maxima`, `days`, `heavy`, `seasonality`).
- **UC-02. Drought.** The same export → `climate spi` (SPI of 1, 3, 6, 12 months,
  Kaczorowska's class of each year) and `climate spells` (dry spells at 1 mm).
- **UC-03. Thermal climate.** The same export → `climate temperature` (`means` with
  anomalies, `days`, `degree_days`, `range`), `climate snow`, `climate hydrothermal`.
- **UC-04. A wind rose.** An Obserwator hourly or 10-minute export → `wind rose` per
  season with `--output rose.svg` (the table and the drawing).
- **UC-05. Wind resource and gusts.** The same export → `wind speed` (percentiles,
  power density, Weibull k and c, gust factor) and `wind direction` (prevailing
  direction, resultant wind and steadiness) per month.
- **UC-06. A registry of results.** Obserwator stores envelopes and recomputes a result
  only when the command's `computation_version` differs from the stored one (C3).
- **UC-07. An agent.** Discovers the commands (`commands list`, `commands schema`),
  checks, runs, reads `result` and `notices` (AGI-8).

## 4. Commands

Every command has a `computation_version`, which `meteorolog commands schema` gives, a route
`/api/v1/<group>/<verb>` (`POST` for the analyses) and the errors `validation_error`,
`not_found`, `data_error`, `calculation_error` and `forbidden` (`wind rose` also
`conflict` and `io_error` for its SVG). Every analysis takes the providers' lines as
`attribution` (a list of lines) besides those of its input. The input of a series is
one of two groups (the catalog's `one_of`): inline values, or a file with its columns.
An option that belongs to one `index` has no catalog default: its description says
„Only for …; default …”, and given with another `index` it is `validation_error`
`not_applicable` (Hydrolog's ADR-0033).

### 4.1 The daily series of `climate`

- **Inline:** `dates` (ISO `YYYY-MM-DD`, strictly increasing) with one list per
  variable: `precipitation_mm`, `tmean_degc`, `tmax_degc`, `tmin_degc`, `snow_cover_cm`,
  `fresh_snow_cm`.
- **File:** `input_file` (CSV or JSON; Obserwator's daily export of
  `pl.imgw.meteo_climate_daily`, `pl.imgw.meteo_precip_daily` or `cz.chmu.meteo_daily`
  loads unchanged) with `date_column` (`date`), `precipitation_column` (`P`, finds
  `P [mm]`), `precipitation_flag_column` (`P_flag` when present), `tmean_column`
  (`Tmean`), `tmax_column` (`Tmax`), `tmin_column` (`Tmin`), `snow_cover_column`
  (`snow_cover`), `fresh_snow_column` (`fresh_snow` when present); a daily
  `hydrolog-series/1`, alone or in a `nogat-handoff/1`, too (ADR-0068).
- **Period:** `year_type` (`calendar`, default, or `hydrological`) for `climate
  precipitation`, `spells`, `spi` and `temperature`; `climate snow` counts winters,
  `climate hydrothermal` calendar years; `years` (`1991-2020`, `1991-`, `-2020`,
  `2024`) are of that kind, by default every one with a value. A period keeps the days of its
  years only (ADR-0032).
- **Units:** the unit a column or a `hydrolog-series/1` declares is converted to the
  command's (`P [cm]`, `Tmax [K]`) or refused (`unit_mismatch`); without one the values are
  in the command's unit. The same holds for `wind`
  ([ADR-004](decisions/004-the-unit-in-the-header-of-a-column.md)).
- **Codes of a gap:** a series that holds a provider's code (99.9, 999, -999, 9999.9) is
  `validation_error` `gap_code` with the code, its count and first day. A number the
  variable can have (a day of 99.9 mm) is a code only when the series says so: it repeats
  more often than the values near it, or is 999 and stands alone
  ([ADR-003](decisions/003-a-providers-code-of-a-gap.md)).
- **Missing days** (WMO-No. 1203, section 4.4): a monthly mean or count needs fewer
  than 11 missing days and fewer than 5 in a row, and a count is scaled to the days of
  the month; a monthly sum needs every day (an accumulated total stands for the missing
  days before it); monthly extremes take any days; an annual value needs its 12
  months; annual maxima, percentile sums, spells and the hydrothermal season need
  every day of their year (season). A normal needs values in 80 % of the reference
  years, otherwise it is `null` with `normal_not_computed`.

### 4.2 `climate precipitation` (Hydrolog's `meteo precipitation`)

- **Options:** `index` (required: `sums`, `maxima`, `days`, `intensity`, `heavy`,
  `seasonality`); `reference_years` (`sums`, `heavy`,
  `seasonality`); `durations_days` (`maxima`; whole days, default 2, 3, 5, 10; 1 day is
  always given); `thresholds_mm` (`days`; default 0.1, 1, 10, 20); `wet_day_mm`
  (`intensity`, `heavy`; default 1); `percentiles` (`heavy`; default 95, 99).
- **Result `meteorolog-climate-precipitation/1`:** `index`, `year_type`, `first_year`,
  `last_year`, `period_years`, the options of the index, `years[]` and `period`:
  - `sums`: per year `total_mm`, `percent_of_normal`, `winter_mm`, `summer_mm`,
    `djf_mm`, `mam_mm`, `jja_mm`, `son_mm`, `months[]` (`total_mm`,
    `percent_of_normal`); `period` the normals (`normal_mm`, `normal_years`,
    `winter_normal_mm`, ..., `son_normal_mm`), `mean_mm`, `std_mm`, `cv`, `min_mm`,
    `max_mm` with their years, `months[]` (`normal_mm`, `n_years`, `mean_mm`, `min_mm`,
    `max_mm`);
  - `maxima`: per year `complete`, `durations[]` (`days`, `sum_mm`, `start_date`,
    `end_date`), `months[]` (`max_mm`, `date`); `period` `n_years`,
    `incomplete_years`, `durations[]` (`mean_mm`, `median_mm`, `min_mm`, `max_mm`,
    `max_start_date`, `max_end_date`), `months[]`;
  - `days`: per year and month `days` for each of `thresholds_mm`; `period` their
    means;
  - `intensity`: per year `total_mm`, `wet_days`, `wet_day_total_mm`, `sdii_mm`;
    `period` `mean_total_mm`, `mean_sdii_mm`;
  - `heavy`: per year `sums_mm` (R95p, which the ETCCDI's list calls R95pTOT),
    `shares_percent` (those sums in % of the wet days', ClimPACT's R95pTOT) and `days`
    above each percentile of the reference period's wet days; `period` `wet_days`, `thresholds_mm`,
    `mean_shares_percent`;
  - `seasonality`: per year `pci`, `pci_class`, `si`, `si_class`; `period` the regime of
    the monthly normals (`months[]` with `share_percent` and `coefficient`), the
    period's and the mean PCI and SI with their classes.
- **Rules:** a window of `maxima` counts in the year of its last day; percentiles of
  `heavy` are Hyndman and Fan's type 8 of at least 100 wet days, otherwise
  `calculation_error` (`too_few_wet_days`), and a day equal to the percentile is not
  above it ([ADR-002](decisions/002-gusts-tens-of-degrees-and-the-exact-percentile.md));
  ETCCDI's definitions for R10mm, R20mm, SDII and the sums R95p and R99p (ADR-0032,
  ADR-0044).
- **Notices:** `accumulated_totals`, `normal_not_computed`, `short_reference_period`.

### 4.3 `climate spells` (Hydrolog's `meteo spells`)

- **Options:** `kind` (`dry`, default, or `wet`), `threshold_mm` (default 1: a dry day
  has P below it, a wet day at least it; CDD and CWD of the ETCCDI), `min_duration_days`
  (default 1: the shortest spell listed).
- **Result `meteorolog-climate-spells/1`:** the options, `year_type`, `first_year`,
  `last_year`, `period_years`, `n_spells`, `max_duration_days`, `spells[]`
  (`start_date`, `end_date`, `duration_days`, `year`, `open_start`, `open_end`),
  `years[]` (`complete`, `n_spells`, `max_duration_days`, `max_start_date`,
  `max_end_date`, `spells_10_days`, `spells_15_days`, `spells_20_days`) and `period`
  (`n_years`, the means of those, `classes[]` of durations with `count` and
  `per_year`).
- **Rules:** a day without a value ends a spell (open); a spell over the start of a
  year counts whole in the year it ends (ETCCDI, ADR-0044); yearly counts need every
  day of the year; the summaries take every spell, `spells` lists only those of at
  least `min_duration_days` (ADR-0033).
- **Notices:** `accumulated_totals`, `short_reference_period`.

### 4.4 `climate spi` (Hydrolog's `meteo spi`)

- **Options:** `scales_months` (whole numbers 1 to 48; default 1, 3, 6, 12),
  `reference_years`.
- **Result `meteorolog-climate-spi/1`:** `scales_months`, `year_type`, the period and
  the reference period, `months[]` (`year`, `month`, `total_mm`, `percent_of_normal`,
  `precipitation_class`, `spi` per scale), `years[]` (`total_mm`,
  `percent_of_normal`, `precipitation_class`) and `period` (`normal_mm`,
  `normal_years`, `months_normal_mm`, `scales[]` with the gamma `fits[]` per calendar
  month: `alpha`, `beta`, `zero_probability`, `n_values`).
- **Rules:** a gamma distribution of the positive k-month sums per calendar month with
  the probability of zero, by Thom's estimates (McKee et al., 1993; WMO-No. 1090),
  fitted when the sums are known in at least 80 % of the reference years and 3 are
  positive; the sum of an analysed month takes the months of the file before the
  analysed years, those of the reference period stay within it; the SPI is held
  within ±3.09. Years are classed by Kaczorowska (1962), the
  percentage rounded to a whole percent, a half up; months by the monthly limits of
  Tomaszewska (1994) (ADR-0032, ADR-0059).
- **Notices:** `spi_not_fitted`, `normal_not_computed`, `accumulated_totals`,
  `short_reference_period`.

### 4.5 `climate temperature` (Hydrolog's `meteo temperature`)

- **Options:** `index` (required: `means`, `days`, `degree_days`, `range`);
  `reference_years` (`means`); `frost_tmin_degc` (default 0), `ice_tmax_degc` (0),
  `summer_tmax_degc` (25), `hot_tmax_degc` (30), `tropical_tmin_degc` (20) (`days`);
  `growing_base_degc` (5), `heating_base_degc` (18), `heating_limit_degc` (15)
  (`degree_days`).
- **Result `meteorolog-climate-temperature/1`:** `index`, `year_type`, the period, the
  options of the index, `years[]` and `period`, each with `months[]`:
  - `means`: `tmean_degc`, `anomaly_degc`, `tmax_degc`, `tmin_degc`, `max_degc` and `min_degc` with their
    dates; `period` `normal_degc`, `normal_years`;
  - `days`: `frost_days` (Tmin < `frost_tmin_degc`), `freeze_thaw_days` (Tmin <
    `frost_tmin_degc` and Tmax > `ice_tmax_degc`), `ice_days`, `summer_days`, `hot_days`,
    `tropical_nights`;
  - `degree_days`: `growing_degree_days` (above `growing_base_degc`) and
    `heating_degree_days` (`heating_base_degc` − Tmean on the days with Tmean at most
    `heating_limit_degc`, Eurostat), over every day of the year;
  - `range`: `dtr_degc`, the mean daily range.
- **Rules:** `means` and `degree_days` need Tmean, `days` Tmin and Tmax, `range` Tmax
  and Tmin (ADR-0032, ADR-0044).
- **Notices:** `normal_not_computed`, `short_reference_period`.

### 4.6 `climate snow` (Hydrolog's `meteo snow`)

- **Input:** `snow_cover_cm` (or `snow_cover_column`) and optionally `fresh_snow_cm`
  (`fresh_snow_column`); `years` are winters.
- **Result `meteorolog-climate-snow/1`:** `first_year`, `last_year`, `period_years`,
  `years[]` (`year`, `complete`, `short_months`, `cover_days` (cover at least 1 cm,
  scaled per month), `max_depth_cm`, `max_date`, `first_date`, `last_date`,
  `fresh_snow_cm`, `fresh_snow_days`) and `period` (`n_years`, `incomplete_years`,
  `mean_cover_days`, `mean_max_depth_cm`, `max_depth_cm`, `max_date`,
  `median_first_day`, `median_last_day`, `earliest_first_date`, `latest_last_date`,
  `years_without_cover`, `mean_fresh_snow_cm`, `mean_fresh_snow_days`, `months[]`).
- **Rules:** a winter counts only when every month from October to May has enough days;
  `short_months` names those that have not, in the winter's order (ADR-0079).
- **Notices:** `short_reference_period`.

### 4.7 `climate hydrothermal` (Hydrolog's `meteo hydrothermal`)

- **Input:** daily P and Tmean; `years` are calendar years.
- **Result `meteorolog-climate-hydrothermal/1`:** `first_year`, `last_year`,
  `period_years`, `years[]` (`months[]` of April to September with `coefficient` and
  `sielianinov_class`, `season_coefficient`, `season_class`, `season_days`) and
  `period` (`n_years`, `mean_season_coefficient`, `mean_season_class`, `months[]` with
  `mean_coefficient` and `class_counts`).
- **Rules:** k = P / (0.1 Σt) of each month (Skowera and Puła, 2004) and of the days of
  April to September with Tmean > 10 °C (Miś, 2026, eq. 4), with the nine classes of
  Skowera and Puła applied to the unrounded k; the season needs both values on every
  day of April to September (ADR-0044).
- **Notices:** `accumulated_totals`, `short_reference_period`.

### 4.8 The sub-daily series of `wind`

- **Inline:** `times` (ISO 8601 instants; `Z`, an offset, or no zone, which is UTC;
  strictly increasing) with `speed_m_per_s` [m/s] and, for `wind rose` and `wind
  direction`, `direction_deg` [°, where the wind blows from, clockwise from north; 0
  and 360 are north], for `wind speed`, which reads no direction, `gust_m_per_s` [m/s].
- **File:** `input_file` (CSV or JSON; Obserwator's hourly or 10-minute export loads
  unchanged) with `time_column` (`time`), `speed_column` (`wind_speed`, finds
  `wind_speed [m/s]`), `direction_column` (`wind_direction`; `wind rose`, `wind
  direction`), `gust_column` (`wind_gust` when the file has it; `wind speed`).
- **Codes of a gap:** a speed or a gust that holds a provider's code (999.9, -999, 99.9
  that repeats) is `validation_error` `gap_code`, by the rule of the daily series with the
  limits 0 to 113.2 m/s ([ADR-003](decisions/003-a-providers-code-of-a-gap.md)), with the
  code, its count and `first_time`.
- **Period and tables:** `years` (calendar years in UTC); `by`:
  `period` (default, one table), `year`, `season` (DJF, MAM, JJA, SON over all years)
  or `month` (each calendar month over all years).
- **Shares** are of the observations counted, which is of time for a regular series;
  hourly and 10-minute series are read alike. A calm needs no direction; an
  observation without a speed, or above the calm without a direction, is missing.
- **Variable wind** (`wind rose`, `wind direction`;
  [ADR-005](decisions/005-variable-wind.md)): `direction_variable`, 1 where the wind had
  no one direction, inline or from `direction_variable_column` (`wind_variable` when the
  file has it). Such an observation is counted apart, not missing, and the direction
  beside it is not read.
- **Notices:** `groups_left_out` (a table whose every observation is missing, left out
  of `tables` and named in `tables_left_out`; details `by`, `tables`).

### 4.9 `wind rose` (new)

- **Options:** `sectors` (8, 16 or 36; default 16), `class_bounds_m_per_s` (increasing
  lower bounds of the speed classes [m/s], the last class open; default the Beaufort
  scale of WMO-No. 8 (2024), Vol. I, Table 5.1: 0, 0.3, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9,
  17.2, 20.8, 24.5, 28.5, 32.7), `calm_m_per_s` (default 0.5), `output` (an SVG path),
  `force`, `check`.
- **Result `meteorolog-wind-rose/1`:** the options and the period, and per table its
  counts and shares by sector and class, the totals of each sector and each class, the
  calm and variable counts and shares, the missing observations and the prevailing
  sector.
- **Rules:** sector 0 is centred on north and each sector is half-open
  [c − w/2, c + w/2), 360 ≡ 0; the classes are half-open [b_k, b_k+1), the last open;
  the bounds at or below `calm_m_per_s` are dropped and `calm_m_per_s` is the first; a speed
  below `calm_m_per_s` is a calm, whatever its direction; shares are fractions of all
  observations counted, calms and variable winds included. The
  counting is Statystyk's `statystyk.rose` ([ADR-001](decisions/001-the-cut-from-hydrolog-and-the-wind.md)). With `output` the
  roses (one per table, as small multiples) are drawn as one SVG in the Nogat kit's
  colours with the data's attribution under them; `check` plans the write and an
  existing file is replaced only with `force`.
- **Notices:** `step_changes` (tables whose months have different steps, by their
  medians: they count observations, not time; so for the three commands),
  `directions_in_tens` (tables whose every direction is a multiple of 10°
  while the sectors hold different numbers of them: 3 or 2 in 16, 5 or 4 in 8; details
  `by`, `tables`, `sectors`, `most`, `fewest`; the counts are not corrected),
  `groups_left_out`.

### 4.10 `wind speed` (new)

- **Options:** `percentiles` (default 10, 25, 50, 75, 90, 95, 99), `thresholds_m_per_s`
  (default 5, 10, 15, 20), `air_density_kg_per_m3` (default 1.225),
  `gust_factor_min_speed_m_per_s` (default 4).
- **Result `meteorolog-wind-speed/1`:** per table the count, missing, mean, standard
  deviation, minimum, maximum and its time, the percentiles, the share at or above each
  threshold, the mean power density ½ρ·mean(v³), the Weibull fit (shape k, scale c, its
  mean cΓ(1 + 1/k) and power density ½ρc³Γ(1 + 3/k), the speeds fitted `count` and
  the zeros left out `zero_count`), and with a gust series the largest gust with its
  time, the mean gust factor, its pairs and the pairs left out (`gust_below_mean`).
- **Rules:** the Weibull fit is by maximum likelihood of the positive speeds (Seguro
  and Lambert, 2000, eqs. 4–5; the Global Wind Atlas report, eqs. 5.9–5.10), solved
  iteratively for k; the gust factor is the mean of gust / mean speed over the pairs
  whose mean speed is above `gust_factor_min_speed_m_per_s` (WMO-No. 8 (2024), Vol. I,
  Chapter 5, Annex); a pair whose gust is below its mean speed is impossible and left
  out ([ADR-002](decisions/002-gusts-tens-of-degrees-and-the-exact-percentile.md)).
- **Notices:** `weibull_not_fitted` (a table without two different speeds above zero;
  details `by`, `tables`), `gust_below_mean` (pairs left out; `by`, `tables`, `count`),
  `gust_period_unknown` (a gust factor from a series with a step above 10 minutes, whose
  gusts and means may be of different periods; `step_minutes`), `groups_left_out`.

### 4.11 `wind direction` (new)

- **Options:** `sectors` (8, 16 or 36; default 16), `calm_m_per_s` (default 0.5).
- **Result `meteorolog-wind-direction/1`:** per table, calms and variable winds
  excluded and counted (`calm_count`, `variable_count`), the prevailing
  direction (the sector with most observations and its share), the speed-weighted
  resultant (direction, speed, the mean speed and the steadiness, resultant speed /
  mean speed; Berkovic, 2018) and the unit-vector mean direction with its mean
  resultant length.
- **Rules:** the resultant vector is Statystyk's `statystyk.mean_vector`,
  its Tier A formula `resultant_vector` ([ADR-001](decisions/001-the-cut-from-hydrolog-and-the-wind.md)); directions are where the wind blows
  from, and so are the resultant's.
- **Notices:** `directions_in_tens` (as for `wind rose`: the prevailing sector),
  `groups_left_out`.

### 4.12 The framework's commands

`config show`, `commands list`, `commands schema`, `commands guide` and `commands
batch` are Szkarpawa's, the same in every tool on it (AGI-2.4, AGI-3.8, DEV-18.6).

## 5. Inputs

| Input | Read by | Notes |
|---|---|---|
| `dates` with daily values | `climate` | inline; dates ISO `YYYY-MM-DD`, strictly increasing; one list per variable |
| `times` with wind values | `wind` | inline; ISO 8601 instants, UTC when no zone is given, strictly increasing |
| CSV | `input_file` | comma or semicolon, a header row; a column found by its name without the unit (`P` → `P [mm]`); Obserwator's export unchanged, its attribution columns read as providers' lines |
| JSON table | `input_file` | records or columns |
| `hydrolog-series/1` | `input_file` (`climate`) | columns `date` and the variable (ADR-0068) |
| `nogat-handoff/1` | `input_file` (`climate`) | its payload `hydrolog-series/1`; its `attribution` and `terms_notice` the lines of the run |

Malformed input is `data_error` with `details.path` and `details.reason`; a path
outside the MCP server's `--allow-dir` is `forbidden`; the REST server refuses every
path option.

## 6. Architecture

```
meteorolog/
├── tool.py         # TOOL: the Tool of Szkarpawa (groups, notices, formula modules, providers' lines, guide)
├── catalog/        # climate.py, wind.py (Command, Option); inputs.py (readers); notices.py
├── operations/     # one function per command (climate.py, wind.py, _analysis.py, _common.py)
├── precipitation.py, spells.py, spi.py, temperature.py, snow.py, hydrothermal.py
├── seasonality_index.py, _climate.py               # Walsh and Lawler's index; the WMO-No. 1203 calendars
├── weibull.py, wind.py, _rose_svg.py               # the Weibull fit; the wind's statistics; the rose's SVG
├── _formulas.py, _attribution.py
├── guide.py, _data/agents/                         # the guide's texts and templates
├── schemas/        # the JSON Schemas of the result documents (generated)
└── cli.py          # main(): szkarpawa.cli.main(TOOL)
```

Szkarpawa makes the Python functions (`meteorolog.run_command`, ...), the CLI, the MCP
server and the REST server from `TOOL`; Meteorolog adds no interface code of its own.
Every published name carries the prefix `meteorolog` (`meteorolog-result/1`,
`meteorolog_<group>_<verb>`, `METEOROLOG_*`, `[meteorolog]` of `nogat.toml`).

## 7. Computation standard

- **Formulas.** Each Tier A formula (an index of a day, a sum or a class; the gamma fit
  of the SPI; the Weibull fit) is declared once by its `FormulaSpec` in the `SPECS` of
  its module, each Tier B formula (a calendar, a run, the missing-day rules) by its
  `TierBSpec` in `TIER_B`; `_formulas.FORMULA_MODULES` lists the modules (CMP-2.4).
  [`docs/FORMULAS.md`](FORMULAS.md) and `formulas/<name>.toml` are generated from them
  (`scripts/generate_formulas.py`); the envelope's `formula_versions` names the version
  of each spec a run used (ADR-0050, ADR-0059 of Hydrolog).
- **Generated tests.** `szkarpawa.testing.formulas` runs Nogat's range, type and
  property tests on each spec (CMP-6.5, CMP-6.9); frozen oracles (the SPI of
  `climate-indices` at Warszawa-Okęcie 1991–2020) are in `tests/oracles/`.
- **Computation versions.** `computation_version` per command (C1; a moved command keeps
  its version). It is raised whenever the result or
  error for the same input and options can change: a formula, a default, input
  handling, a dependency's numerics (Statystyk's rose and resultant vector among
  them); a new option whose default keeps the result needs none, a new output field
  does.
- **Reference corpus.** `tests/reference/<group>/<verb>.json` holds, per command, its
  version and cases with their canonical result (C2, `szkarpawa.testing.corpus`). A
  changed result under an unchanged version fails the tests and names the command; the
  floats are compared within 1e-12 relative, or 1e-6 for a case flagged `iterative`
  (the Weibull fit of `wind speed`), which writes no file. The corpus is recorded and
  checked on Linux (ECO-097), on OpenBLAS's Haswell kernels on one thread on x86-64. A
  dependency update whose cases all hold may be recorded again without a bump, in a
  commit that names the dependency.

## 8. Settings

From the command-line option, `METEOROLOG_<KEY>`, `NOGAT_<KEY>`, `nogat.toml`
(`[meteorolog]`, then `[nogat]`, at `NOGAT_CONFIG` or in the user config directory),
then the default (DEV-18.1): `lang` (`pl`), `log_level` (`warning`), `data_dir`,
`state_dir` (the REST server's logs in `<state_dir>/meteorolog/logs`), and those of the
REST server: `port` (8072; only `METEOROLOG_PORT` or `[meteorolog]`), `hosts` (none),
`request_limit` (300), `request_window` (60), `job_limit` (2). Credentials from key
files only (DEV-13.1): the server's run key, `keys/meteorolog-api.key` or the file
`METEOROLOG_API_KEY_FILE` names, and the keys of its clients,
`keys/meteorolog-front.key` or the file `METEOROLOG_FRONT_KEY_FILE` names. `config show`
lists each with its source; `.env.example` describes them.

## 9. Non-functional requirements

- Offline: no network request in any command.
- Deterministic: the same input and options give the same result on the same
  dependencies.
- Machine output is English JSON (`NaN` and infinities as `null`); human output Polish
  by default, English with `--lang en`.
- Errors carry the codes of Nogat's registry, the same in Python, the CLI's exit code,
  MCP and REST.
- The guides `AGENTS.md` (at most 200 lines and 16 KiB) and `llms.txt` are generated
  from the catalog and compared byte for byte in the tests.
- Python 3.12 or newer; `mypy --strict` on `src/`; coverage at least 80 %.

## 10. Versions

`0.1.0` is the first release, tagged on 2026-12-08; `0.1.1` (2026-12-08) only
re-pins Szkarpawa `v0.4.0` and Statystyk `v0.2.1`; `0.3.0` (2026-12-24) refuses a
provider's code of a gap; `0.4.0` (2026-12-26) gives the options the names of one
convention; `0.4.1` (2026-12-26) counts no missing freeze-thaw day where one temperature
rules it out, and judges an accumulated total on the whole record; `0.4.2` (2026-12-26)
reads a document under the former and the present names of its fields, and a wind in km/h or
knots; `0.5.0` (2026-12-27) writes the present names of the fields and takes the former names of options no more; `0.5.1` (2026-12-29) bounds the work a client of the server may ask for. Semantic versioning
(REL-1.1): in 0.y a minor release may break the interface. A new command, option or
optional result field is additive within a result schema's `/1` (AGI-4.1); a removed
or renamed one is a new schema version and a minor release of 0.y.
