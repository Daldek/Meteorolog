# 001. The cut from Hydrolog `0.12.0` and the wind: the meteorological statistics with their history, the group `climate`, no aliases, the group `wind`

- Status: accepted
- Date: 2026-12-07
- Deciders: the names by the precedent of the plan's question 4 (Fable, under the
  author's delegation, 2026-12-07); the plan approved by Fable on 2026-12-06; the
  wind (design W1) requested by the author on 2026-12-07
- Builds on: Nogat's plan
  [`2026-12-06-computation-tools`](https://github.com/Daldek/Nogat/blob/main/docs/plans/2026-12-06-computation-tools.md),
  step M1, its design W (W1) and its questions 4 and 5; Nogat ECO-105 (the family of
  computation tools), ECO-106 (the framework Szkarpawa), ECO-107 (computation versions,
  CMP-2.9) and ECO-108 (Hydrolog's aliases through `0.14.x`); Statystyk's
  [ADR-001](https://github.com/Daldek/Statystyk/blob/main/docs/decisions/001-the-cut-from-hydrolog.md)

## Context

Hydrolog `0.12.0` carried, beside its hydrology, the meteorological statistics of a
station: the group `meteo` with six commands (precipitation, spells, SPI, air
temperature, snow cover, the hydrothermal coefficient; Hydrolog's ADR-0032, ADR-0044,
ADR-0059) and their modules `hydrolog.statistics.meteo_*` and `_climate`. No
hydrological package imported them. Obserwator's registry calls `hydrolog meteo …`
for the meteorological stations it stores.

The plan makes them a tool of their own, Meteorolog, on the framework Szkarpawa
(ECO-106) and on Statystyk, the general statistics cut from Hydrolog in step S1
(ECO-105): dependencies go one way, Meteorolog uses Statystyk and no domain tool. Step
M1 is Meteorolog `0.1.0`: the meteorological statistics cut from Hydrolog `0.12.0` with
their git history, each command with an integer `computation_version` guarded by a
reference corpus (C1, C2; ECO-107), and the wind (W1), which the author asked for on
2026-12-07 as required content of `0.1.0`: the wind rose drawn as a picture, the
statistics of the wind's speed and of its direction. Its check: on the inputs it shares
with Hydrolog, each moved command's result equals Hydrolog `0.12.0`'s; the rose equals a
hand-counted fixture (sectors, classes, calms); the speeds of a known Weibull sample
give its parameters within tolerance.

## Decision

1. **The cut keeps the history.** `git filter-repo` cut Hydrolog's tag `v0.12.0`
   (`cf9e0e1`) to the meteorological statistics, the operations and catalog of the
   `meteo` commands, their infrastructure (inputs, notices, warnings, typical ranges,
   provider lines), result schemas, tests, fixtures and oracles: 159 commits of
   Hydrolog. The first commit of Meteorolog, `a304f49`, only renames, so `git log
   --follow` reaches each file's Hydrolog history.
2. **What moved, and where.** `hydrolog.statistics.meteo_<x>` → `meteorolog.<x>`
   (`precipitation`, `temperature`, `spi`, `spells`, `hydrothermal`, `snow`);
   `hydrolog.statistics._climate` → `meteorolog._climate`; Walsh and Lawler's
   seasonality index of the monthly totals (`hydrolog.statistics.regime`'s
   `seasonality_index`) → `meteorolog.seasonality_index`, while the flow regime stays
   in Hydrolog; `hydrolog.operations.meteo_<x>` → `meteorolog.operations.climate_<x>`;
   the catalog group `meteo` → `meteorolog.catalog.climate`. The run logic of the
   spells (`threshold_runs`) is Statystyk's (`statystyk.events`); the framework (the
   formulas machinery, the errors, the envelope, the CLI, MCP and REST) is
   Szkarpawa's. Inputs and options are unchanged: inline `dates` with the value lists,
   or `input_file` (Obserwator's daily export) with its column options.
3. **What stayed in Hydrolog.** Design precipitation (`precipitation/`, the design
   storms and hyetographs): it is the input of the design hydrograph, Hydrograf and
   Hydraulik import it, and Meteorolog describes a station's climate, not a design
   storm; a dependency Meteorolog → Hydrolog is not opened (question 5). The flow
   regime and everything outside the meteorological statistics stay too.
4. **Names: the group `climate`, by question 4's precedent.** Question 4 gave Statystyk
   one real group with the verbs Hydrolog already used (`stats` became `series`). The
   verbs of the `meteo` commands were already neutral and stay; the group becomes
   `climate`, which names what the commands describe, a station's climate:

   | Hydrolog `0.12.0` | Meteorolog | `operation_id` | Result schema |
   |---|---|---|---|
   | `hydrolog meteo precipitation` | `meteorolog climate precipitation` | `meteorolog_climate_precipitation` | `meteorolog-climate-precipitation/1` |
   | `hydrolog meteo spells` | `meteorolog climate spells` | `meteorolog_climate_spells` | `meteorolog-climate-spells/1` |
   | `hydrolog meteo spi` | `meteorolog climate spi` | `meteorolog_climate_spi` | `meteorolog-climate-spi/1` |
   | `hydrolog meteo temperature` | `meteorolog climate temperature` | `meteorolog_climate_temperature` | `meteorolog-climate-temperature/1` |
   | `hydrolog meteo snow` | `meteorolog climate snow` | `meteorolog_climate_snow` | `meteorolog-climate-snow/1` |
   | `hydrolog meteo hydrothermal` | `meteorolog climate hydrothermal` | `meteorolog_climate_hydrothermal` | `meteorolog-climate-hydrothermal/1` |

   The route is `/api/v1/<group>/<verb>`, the corpus file
   `tests/reference/<group>/<verb>.json`.
5. **No aliases in Meteorolog.** A new tool has no past. The aliases live in Hydrolog
   (its step H1): `hydrolog meteo <verb>` dispatches to Meteorolog through `0.14.x` with
   the notice `deprecated`, and `0.15.0` removes them and with them Hydrolog's
   dependency on Meteorolog (ECO-108).
6. **The group `wind` (W1).** Three commands, each over an hourly or 10-minute series:
   inline `times` (ISO 8601 instants; `Z`, an offset or no zone, which is UTC; strictly
   increasing) with `speed_ms` [m/s], `direction_deg` [°] (`wind rose`, `wind
   direction`) and `gust_ms` [m/s] (`wind speed`, which reads no direction), or
   `input_file`, Obserwator's sub-daily export (`time`, `wind_speed [m/s]`,
   `wind_direction [deg]`, `wind_gust [m/s]` where present), with `time_column`
   (default `time`), `speed_column` (`wind_speed`), `direction_column`
   (`wind_direction`) and `gust_column` (`wind_gust` when the file has it).
   `first_year` and `last_year` are calendar years in UTC; `by` gives one table for the
   `period` (default), one per `year`, per `season` (DJF, MAM, JJA, SON over all years)
   or per `month` (each calendar month over all years). A share is a share of the
   observations, which is of time for a regular series. A table whose every
   observation is missing is left out with the notice `groups_left_out`; a table of
   `wind speed` without two different speeds above zero has no Weibull fit
   (`weibull_not_fitted`).

   The wind's conventions, the same in all three commands:
   - **From.** A direction is where the wind blows from, clockwise from north, as
     WMO-No. 8 (2024), Vol. I, 5.1.2 reports it; 0 and 360 are both north. The
     resultant's direction is a "from" direction too.
   - **UTC.** Instants without a zone are UTC, and years, seasons and months are
     those of UTC, so a series from any station groups alike.
   - **Calms below 0.5 m/s.** A speed below `calm_ms` (default 0.5 m/s, as Berkovic,
     2018, leaves weak winds out of the resultant) is a calm: counted apart, its
     direction not read, so a calm needs none. WMO-No. 8 reports a calm at 0.2 m/s or
     less; `calm_ms` 0.3 gives that reading for speeds in tenths of a metre per second.
   - **Beaufort classes.** The default speed classes are the forces of the Beaufort
     scale, WMO-No. 8 (2024), Vol. I, Table 5.1, from 0 to 12; the bounds at or below
     the calm threshold are dropped and the threshold is the first bound, so the first
     class of the default rose is 0.5 to 1.6 m/s.

   The commands:
   - `wind rose` (`meteorolog_wind_rose`, `meteorolog-wind-rose/1`): `sectors` 8, 16
     (default) or 36, sector 0 centred on north, each half-open
     [c − w/2, c + w/2), 360 ≡ 0; speed classes `class_bounds_ms`, by default the
     Beaufort scale of WMO-No. 8 (2024), Vol. I, Table 5.1 (0, 0.3, 1.6, 3.4, 5.5, 8.0,
     10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7 m/s), half-open, the last open, bounds
     below the calm threshold replaced by it; `calm_ms` 0.5 by default (a speed below it
     is a calm, counted apart, its direction not read). Per table the counts and shares
     by sector and class, the sector and class totals, the calms, the missing
     observations and the prevailing sector. With `output` (an SVG path; `force`
     replaces, `check` plans the write) it draws the rose, one per table as small
     multiples, in the Nogat kit's colours with the data's attribution under it.
   - `wind speed` (`meteorolog_wind_speed`, `meteorolog-wind-speed/1`): per table the
     count, missing, mean, standard deviation, minimum, maximum with its time,
     `percentiles` (default 10, 25, 50, 75, 90, 95, 99), the share at or above
     `thresholds_ms` (default 5, 10, 15, 20), the mean power density ½ρ·mean(v³)
     (`air_density_kgm3`, default 1.225), the Weibull fit by maximum likelihood of the
     positive speeds (Seguro and Lambert, 2000, eqs. 4–5: shape k, scale c, its mean
     cΓ(1 + 1/k) and power density ½ρc³Γ(1 + 3/k); the Global Wind Atlas report, eqs.
     5.9–5.10), and with a gust series the largest gust with its time and the mean gust
     factor of the pairs whose mean speed is above `gust_factor_min_speed_ms` (default
     4 m/s; WMO-No. 8 (2024), Vol. I, Chapter 5, Annex).
   - `wind direction` (`meteorolog_wind_direction`, `meteorolog-wind-direction/1`): per
     table, calms excluded (`calm_ms`, default 0.5), the prevailing direction (the
     sector of 8, 16 or 36 with most observations, and its share), the speed-weighted
     resultant (direction, speed, mean speed, steadiness = resultant speed / mean
     speed; Berkovic, 2018) and the unit-vector mean direction with its mean resultant
     length.
7. **The rose engine is Statystyk's.** The counting of the rose and the resultant
   vector are general statistics of directions, which Oceanolog needs as well (W2, the
   current rose by depth; W4, the wave rose): they are Statystyk `0.2.0`'s
   `statystyk.directions` (`rose`; `mean_vector`, the Tier A formula
   `resultant_vector`), agreed with Oceanolog on 2026-12-07. Meteorolog adds the
   wind's conventions (from where, m/s, the Beaufort classes, the calm threshold), the
   speed statistics and the drawing.
   Meteorolog pins Szkarpawa `v0.3.0` and Statystyk `v0.2.0` by their tags
   (REL-5.1).
8. **The corpus conventions.** The reference corpus (`szkarpawa.testing.corpus`) is
   recorded and checked on Linux only, the priority platform (ECO-097): elsewhere the
   path separators of written files differ, which is no change of a computation. On
   x86-64 every test run and recording takes OpenBLAS's Haswell kernels on one thread
   (`tests/__init__.py`), as Hydrolog's corpus does, since another kernel rounds a
   matrix product differently. A case whose run enters an iterative solver, the
   Weibull fit of `wind speed`, carries `"iterative": "<the solver>"` and is compared
   within 1e-6 instead of 1e-12 (Szkarpawa `0.3.0`); such a case writes no file.
9. **`computation_version` 1 for every command.** A moved command keeps its version
   (C1) and none was published before; the new commands start at 1. The corpus records
   each command at 1.

## Consequences

- Meteorolog `0.1.0` has nine analyses (`climate` six, `wind` three) and the
  framework's five commands; the six moved ones give Hydrolog `0.12.0`'s results on
  the shared inputs: before the release, the 20 catalog examples of Hydrolog's `meteo`
  commands and the 32 branch cases of Meteorolog's corpus (each `index`, year types,
  periods, reference periods, inline and file inputs, refusals) ran with both
  programs, and all 52 canonical forms (result, notices, errors) and providers' lines
  were equal. The corpus and the oracles kept from Hydrolog guard them from then on.
- Consumers move by name: Obserwator's registry (O1) calls `meteorolog climate …` and
  reads `meteorolog-climate-*/1`, and draws the wind rose on the meteorological
  stations' cards (O3); until then Hydrolog's aliases answer the old names.
- The code, tests and docs keep four-digit references to Hydrolog's records
  (`ADR-0059`), listed in [DECISIONS.md](../DECISIONS.md); Meteorolog's own records
  have three digits.
- The wind needs a sub-daily series with directions: Obserwator captures ČHMÚ's
  10-minute data and Gdańskie Wody's hourly meteorology, IMGW-PIB's hourly synop terms
  come with Obserwator's step O-w; IMGW-PIB's daily synop has speed only, so no rose
  can be drawn from it. The fixture `tests/fixtures/wind_10min.csv` is two days of
  ČHMÚ's open data of Milešovka (CC BY 4.0) in Obserwator's export layout.
- A change of Statystyk's `rose` or `resultant_vector` that changes a result raises the
  version of the wind command that uses it, in the release that re-pins Statystyk.

## Rejected alternatives

- **The group `meteo`** (`meteorolog meteo precipitation`): it keeps Hydrolog's word,
  but repeats the tool's name in every command and names no subject of its own.
- **Aliases of Hydrolog's names in Meteorolog**: a new tool has no past; one alias
  layer, Hydrolog's, is enough and ends with `0.15.0`.
- **Design precipitation in Meteorolog** (question 5): it would open a dependency
  Meteorolog → Hydrolog or move the design hydrograph's input out of Hydrolog.
- **The rose counted in Meteorolog**: Oceanolog would count the same sectors and
  classes again for currents and waves, with its own edge rules.
