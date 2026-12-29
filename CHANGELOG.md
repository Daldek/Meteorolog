# Changelog

All notable changes to Meteorolog. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/) (Nogat REL-1.1).

## [0.5.1] - 2026-12-29

Update public servers to this release.

### Fixed

- The REST server bounds the work of a call. A client that asks for far more than any
  use of a command gets a `validation_error`, `too_much_work`, with the `count` and the
  `maximum`:

  | Command | Limit on the server |
  |---|---|
  | every `climate` command | 500,000 days from the first date to the last |
  | `climate precipitation` | 366 values each of `durations_days`, `thresholds_mm` and `percentiles` |

  The command line, Python and MCP over stdio have no such limit, and no result changes.
- Szkarpawa `v0.9.0` → `v0.9.1`, Statystyk `v0.6.0` → `v0.6.1`: an unexpected failure of
  the REST server answers one fixed sentence with an `error_id`, no longer the
  exception's text, in which a path of the server could stand; the server's log has the
  cause under that id. The memory of the server is bounded: of request bodies, of
  answers and of the results of ended jobs ([Szkarpawa's
  changelog](https://github.com/Daldek/Szkarpawa/blob/v0.9.1/CHANGELOG.md)).

## [0.5.0] - 2026-12-27

### Fixed

- A `nogat.toml` that is not valid TOML, not UTF-8 or cannot be read is told: the notice
  `settings_file_ignored` with the `problem`. The defaults hold, as before; nothing said so.
- In `commands schema` `--output`, `--force`, `--check`, `--limit`, `--cursor` and the options of `commands` have a `label`, their name for a person, in English and in
  Polish (Nogat AGI-2.3), which a form shows.
- **`climate spi` with `--years`: the sums of k months take the months of the file before the
  first analysed year.** They stopped at its January, so the SPI-12 of 2024 in a file of
  1991 to 2024 was null from January to November, and its SPI-24 all year. The fits of the
  reference period keep their sums within its years and do not change; neither does any
  SPI that had a number. `computation_version` rises.
- The refusal of a negative precipitation or snow depth names the column of the file, not the default one, and that of a period without a
  value is written as `from 2025` instead of `2025 to None`. `scales_months` and `min_duration_days` that are not numbers are refused as
  invalid.
- **`climate temperature`: a day without Tmax whose Tmin is not below 0 °C is no freeze-thaw
  day, not an unknown one** (and one without Tmin whose Tmax is not above 0 °C). Such days
  shortened the month that the count is scaled to, so a month could have more freeze-thaw
  than frost days: 11.9 for 10 with five days of a March without Tmax; five in a row left
  the month and the year without a number. Months without gaps keep theirs. Releases up to
  0.4.0 are affected.
- **`wind rose` and `wind direction`: a table of variable winds alone is counted** with its
  `variable_count`; it was left out (`tables_left_out`), and a whole record of them was
  refused as missing (`calculation_error`).
- The texts say that the DTR of a year weighs its months alike, where the ETCCDI weighs the
  days; that McKee et al. (1993) start at 3 months; and that the limits of `step_changes`
  are Meteorolog's own.
- `formula_version` 2 of `threshold_days`; `computation_version` rises for the three commands.
- The Polish errors read more plainly: a time is „data z godziną” with the forms that are read, and a value outside the physical range
  names a gap code as a possible cause.
- The Polish texts call a climate normal „norma”, as the handbook's glossary does; it was „normalna”.
- The cards of the formulas no longer name design decisions by number, nor the date of an audit; they say what the rule is.

### Added

- `wind rose` and `wind direction` count a variable wind apart instead of as missing
  ([ADR-005](docs/decisions/005-variable-wind.md)): `direction_variable`, 1 where the
  wind had no one direction, inline or from the file's column (`wind_variable` by
  default, `direction_variable_column`), as Obserwator's hourly series of IMGW-PIB's
  synoptic stations has it. The results gain `variable_count` and, in the rose,
  `variable_share`; the total and every share take these observations in, and the drawing
  names their share. Without the column no number changes. The `computation_version` of
  both commands is 7.

### The data model: the new names are written (Nogat DAT-4.1, AGI-4.1)

Fields of the results of `climate temperature` and of the three `wind` commands end in
their units. The numbers are the same; the `computation_version` of these four commands
rises by one, so a consumer that keeps results by it computes them once more.

| Before | Now |
|---|---|
| `…_c`: `tmax_c`, `normal_c`, `frost_tmin_c` … | `…_degc` |
| `…_ms`: `mean_ms`, `calm_ms`, `scale_c_ms` … | `…_m_per_s` |
| `air_density_kgm3` | `air_density_kg_per_m3` |
| `power_density_wm2` | `power_density_w_per_m2` |
- A time in `times` without a zone is refused (`time_without_zone`, Nogat DAT-3.2);
  write `Z` or an offset. In a file it is still read as UTC, with a notice.
- The options replaced by the convention of the command line are gone, with
  `first_year`, `last_year`, `reference_first_year` and `reference_last_year`: use the
  names of the table below.
- The functions of `meteorolog.temperature`, `.wind` and `.weibull` take the same names
  (`tmax_degc`, `speeds_m_per_s`).
- The envelope has `provenance.inputs`: the SHA-256 of the input file and what is known of
  it (DAT-7.1).

### Speeds in km/h and knots

- The unit at the end of a column's name counts too ([ADR-004](docs/decisions/004-the-unit-in-the-header-of-a-column.md)):
  `wind_speed_kmh`, `Tmean_K` and `P_cm` were taken in m/s, °C and mm without a word.
  Compute such files again.

## [0.4.2] - 2026-12-26

### The data model: both names are read (Nogat DAT)

- A series `hydrolog-series/1` may name its `provider`, `station_code` (or `station`),
  `dataset` and `interval`. A field the reader does not know no longer refuses the file:
  it is passed over, with the notice `unknown_field` when the series is a file of its own.
- The schemas of the `climate` and `wind` results name the fields that will end in
  `_degc`, `_m_per_s` and `_kg_per_m3` beside those with `_c`, `_ms` and `_kgm3`, which
  are `deprecated` in them and still written (Nogat AGI-4.1).
- Times without a zone are read as UTC, as before, and the result now says so
  (`assumed_utc`, DAT-3.2).
- The hydrological year is Statystyk's (`statystyk.hydrological_year`, DAT-3.4); the
  years are the same.

### Speeds in km/h and knots

- A `wind_speed` or `wind_gust` whose header declares `km/h` or `kn` (`knots`, `kt`, `kts`)
  is converted to m/s; Nogat's units table has them now. `computation_version` 5 of the
  three `wind` commands: such a file was refused before.

## [0.4.1] - 2026-12-26

A patch for daily series with gaps and with totals of several days. **After the upgrade,
compute again:**

- each `climate temperature` whose series has days with only one of Tmax and Tmin, if the
  freeze-thaw days are of use;
- each `climate precipitation` (`sums`, `seasonality`) and `climate spi` whose precipitation
  has totals of several days (`precipitation_flag`), when it was computed for chosen `years`
  or when the record begins with such a total.

Every other result stays as it is.

### Fixed

- **`climate temperature`: a day that the temperature it has rules out is no missing
  freeze-thaw day.** A day with a Tmin of 0 °C or more, or a Tmax of 0 °C or less, is not
  one whatever the other was, but it counted as missing. In a March of 10 frost days and
  five days without Tmax the month had 11.9 freeze-thaw days, more than frost days, or no
  number, and with it the year, when the five days came in a row. A series without gaps
  does not change. `formula_version` 2 of `threshold_days`, `computation_version` 4 of
  `climate temperature`. Release 0.4.0 and those before are affected.
- **A multi-day total at the start of the analysed years is judged on the days of the whole record.** With `years` 2020 a total
  measured on 1 January 2020 for five or more days counted whole in January, though it is of more days than WMO-No. 1203 allows (4.4.1 c)
  and is left out without `years`: January had a sum where it has none. A total that begins the record is left out too, since nothing
  says how many days it covers. `climate precipitation` has `computation_version` 5 and `climate spi` 4. Only the first months of such a
  period change, with the normals, quantiles and indices made of them. **Release 0.4.0 and those before are affected.** Compute
  `climate precipitation` (`sums`, `seasonality`) and `climate spi` again where the precipitation has accumulated totals (`precipitation_flag`).

## [0.4.0] - 2026-12-26

### Documentation

- USAGE and SPEC of 0.3.0 gave the `computation_version` of the `wind` commands as 2; in
  0.3.0 it is 3. Whoever compares a stored result with the number in the text, and not with
  `commands list`, keeps wind results that have to be computed again. Every command is one
  higher now (Fixed, below).

### Names of options: one convention (Nogat AGI §3, DEV-8.2)

| Old | New | Commands |
|---|---|---|
| `--first-year`, `--last-year` | `--years`: `1991-2020`, `1991-`, `-2020`, `2024` | every command of `climate` and `wind` |
| `--reference-first-year`, `--reference-last-year` | `--reference-years` | `climate precipitation`, `spi`, `temperature` |
| `--tmean-c`, `--tmax-c`, `--tmin-c` | `--tmean-degc`, `--tmax-degc`, `--tmin-degc` | `climate temperature`, `hydrothermal` |
| `--frost-tmin-c`, `--ice-tmax-c`, `--summer-tmax-c`, `--hot-tmax-c`, `--tropical-tmin-c` | `--frost-tmin-degc`, `--ice-tmax-degc`, `--summer-tmax-degc`, `--hot-tmax-degc`, `--tropical-tmin-degc` | `climate temperature` |
| `--growing-base-c`, `--heating-base-c`, `--heating-limit-c` | `--growing-base-degc`, `--heating-base-degc`, `--heating-limit-degc` | `climate temperature` |
| `--speed-ms`, `--gust-ms`, `--calm-ms`, `--class-bounds-ms`, `--thresholds-ms`, `--gust-factor-min-speed-ms` | `--speed-m-per-s`, `--gust-m-per-s`, `--calm-m-per-s`, `--class-bounds-m-per-s`, `--thresholds-m-per-s`, `--gust-factor-min-speed-m-per-s` | `wind` |
| `--air-density-kgm3` | `--air-density-kg-per-m3` | `wind speed` |

- The old names work until 0.5.0 in the command line, `run_command`, MCP and REST; each
  use says so (`deprecated`). `inputs` of a result has the new names; its fields keep
  theirs (`tmean_c`, `mean_ms`).
- The catalog writes units as the ecosystem does: `degC`, `deg`, `kg/m3`, and `mo` for
  `scales_months`.
- `details.reason` of a wrong option is one the tools share: `missing_option`,
  `wrong_type`, `out_of_range`, `not_allowed`.
- `--attribution` takes a line per flag and never splits it at commas.
- A person at the command line reads the notices and the errors in Polish or English
  (`--lang`); the notices go to stderr.
- No result changes by the names.
- **From the framework, Szkarpawa 0.8, in every interface:**
  - an option of one value given twice is refused (`repeated_option`, exit 2); the last value won
    without a word. Give it once;
  - `config show --json`: a setting has `name` in place of `detail`, its source is `env` in place of
    `environment`, and a credential has no `present`. Read `name` and the credential's `state`;
  - an unknown group or command is `validation_error`, `unknown_command`, exit 2; it was `not_found`,
    exit 3. Branch on the reason, not on the exit code.

### Added

- The notice `step_changes` of the three `wind` commands: a table whose months have
  different steps (hourly, later 10 minutes) counts observations, not time, so the months
  of the shorter step weigh more. The numbers stay as they were.

### Fixed

- The JSON of Obserwator's `series export --format json` (`obserwator-series-export/1`) loads
  as its CSV does, with the units and the providers' lines. The options said „CSV or JSON” of
  that export, but its JSON was refused (`data_error`, `shape`).
- **The unit in the header of a file's column was ignored**, in every release so far:
  `P [cm]` was read as mm, `Tmax [K]` and `Tmax [degF]` as °C, `snow_cover [m]` as cm,
  `wind_speed [km/h]` as m/s, `wind_direction [rad]` as degrees, and the `unit` of a
  `hydrolog-series/1` not at all. A unit of the same quantity is converted now, any other
  text in the brackets is refused (`unit_mismatch`; km/h and knots too), also a known unit
  in parentheses (`P (cm)`). A file in mm, °C, cm, m/s and degrees, as Obserwator writes
  them, gives the same result as before. To do: compute again what came from a file with
  another unit in its header.
- A column with decimal points and a number such as `1,234` is refused
  (`thousands_separator`); it was read as 1.234.
- `computation_version` rises by one for every command
  ([ADR-004](docs/decisions/004-the-unit-in-the-header-of-a-column.md)).

### Changed

- The code between two releases carries the development version `0.4.0.dev0` (Nogat REL-1.1); it
  called itself 0.3.0, a release it is not. The install commands of the documents name the
  last release until the next one.

## [0.3.0] - 2026-12-24

### Added

- `meteorolog.TOOL`, the catalog with the specs of its formulas, is public (Nogat AGI-7.1),
  as Statystyk's is: Hydrolog's handbook reads it.
- The settings `port`, `hosts` and `job_limit` of `meteorolog server`, and the keys of its
  clients (Nogat AGI-6.13): `keys/meteorolog-front.key` or the file
  `METEOROLOG_FRONT_KEY_FILE` names. `config show` gives each credential's `state`,
  `files`, `source` and `hidden`.
- Szkarpawa's contract suite runs on Meteorolog (`tests/contract/test_tool_contract.py`):
  the error of every command on the command line (Nogat ERR-3), the MCP server and the
  OpenAPI document against the catalog (AGI-5.13, AGI-6.6), the library (AGI-7.1)
  and the server against Tuga's conformance suite (AGI-6.13).

### Changed

- **`meteorolog server` listens on `127.0.0.1:8072`**, the port Nogat's registry gives
  Meteorolog (HUB-2.10), instead of 8070, which is Hydrolog's. To do: open the new address,
  or keep the old one with `--port`, `METEOROLOG_PORT` or `port` in `[meteorolog]`.
- **The run key of the server comes from a file only** (Nogat DEV-13.1). To do: move it to
  `~/.config/nogat/keys/meteorolog-api.key`, mode `0600`, or to the file
  `METEOROLOG_API_KEY_FILE` names, and unset `METEOROLOG_API_KEY`, which now stops the
  server and `config show`; a blank `METEOROLOG_API_KEY_FILE` stops them too.
- The server is that of Szkarpawa 0.7.0, whose CHANGELOG lists each
  change: it answers `403` for a host that is not `localhost`, a loopback address,
  `--host` or in `hosts`, `429` above 300 requests of a client in 60 s, and `api` of
  `nogat-server/1` is relative (`../v1`). To do: name a public name, a container's name
  or the address behind `--host 0.0.0.0` in `hosts`; raise `request_limit` for a client
  that sends more.
- The install commands of the README, USAGE and the agent guides name the
  release that runs (they named `v0.1.1`); the contract suite compares them with it.
- Meteorolog imports only Szkarpawa's and Statystyk's public names (Nogat AGI-7.1); it needs
  Szkarpawa 0.7.0 and Statystyk 0.4.0. A page of `commands schema`
  ends before 20,000 characters.
- The descriptions of `climate spells` and `wind speed` are within the 600 characters an
  MCP tool has.
- `wind rose` and `wind direction` give the notice `directions_in_tens` when directions
  given in tens of degrees fill the sectors unevenly
  ([ADR-002](docs/decisions/002-gusts-tens-of-degrees-and-the-exact-percentile.md)). The
  counts are the same.
- `wind speed` gives the speeds of zero left out of the Weibull fit
  (`weibull.zero_count`) and the notice `gust_period_unknown` for a gust factor from a
  series with a step above 10 minutes.
- **A provider's code of a gap in a daily series is refused** by the six `climate`
  commands ([ADR-003](docs/decisions/003-a-providers-code-of-a-gap.md)):
  `validation_error`, `details.reason` `gap_code`, with the code, its count and its first
  day. Before, a temperature of 99.9 °C or a precipitation of 999.9 mm was computed with.
  A day of 99.9 mm or a snow cover of 99 cm that can be true is still a value. A code
  below 0 in the precipitation or snow of a file (-999) has this reason too, where it was
  a `data_error` `negative_value`. To do: empty the cells of the codes. Obserwator's
  exports hold none. `computation_version` 3 for `climate precipitation`, 2 for the other
  five; results do not change.
- **A provider's code of a gap in a wind speed or a gust is refused** by `wind rose`, `wind
  speed` and `wind direction`, by the same rule: 999, 999.9 or -999 always, 99.9 when it
  repeats more often than the values near it. The error gives the code, its count and
  `first_time`. Before, such speeds were computed with: a mean of 55.7 m/s from hours of 4
  to 8 m/s. To do: empty the cells of the codes. `computation_version` 3 for the three;
  results do not change.
- The texts name R95p and its share as what they are: `sums_mm` is the ETCCDI's R95pTOT
  in mm, `shares_percent` is ClimPACT's index. USAGE says that the SPI is held within
  ±3.09.
- Szkarpawa is pinned at its release tag `v0.7.0` and Statystyk at `v0.4.0` (Nogat REL-5.3).

### Fixed

- `climate precipitation --index heavy`: a day equal to the percentile is no longer
  counted as above it. For the 95th percentile it could happen when the number of wet
  days is 13 more than a multiple of 20; the sum was then too large by that day. Formula `wet_day_percentile`
  version 1 → 2, `computation_version` 2: compute stored results of version 1 again.
- `wind speed`: a pair whose gust is below its mean speed no longer enters the gust
  factor; it is counted in `gust_below_mean`, with a notice. Hourly files that write 0
  for a gust not recorded gave a factor far below 1.
- The hint of a wrong period no longer speaks of hydrological years.

### Documentation

- The README links the Polish handbook of applied hydrology in Hydrolog's repository,
  which explains the formulas of Meteorolog.

## [0.2.0] - 2026-12-23

### Added

- `interface/`, the snapshot of Meteorolog's public interfaces (Nogat AGI-4.5): its
  catalog, command line, MCP tools, OpenAPI and routes, library, configuration
  defaults and error codes, written by Szkarpawa (`uv run python -m
  szkarpawa.testing.interface write --tool meteorolog.tool:TOOL --directory
  interface`); the gate fails while it is stale
  (`tests/contract/test_interface_snapshot.py`).

### Changed

- Pinned at the release tags: Szkarpawa `v0.6.0`, Statystyk `v0.3.0` (Nogat REL-5.3).

## [0.1.2] - 2026-12-19

### Changed

- The working documents (progress note, plans) are kept outside the repository and the
  documentation is neutral (Nogat ECO-116, DOC-1.9).

## [0.1.1] - 2026-12-08

A patch that only re-pins Szkarpawa to `v0.4.0` (a command replaced by another
program's command, for Hydrolog `0.14.0`'s aliases) and Statystyk to `v0.2.1` (the
same re-pin), so that Meteorolog installs beside the tools on Szkarpawa `0.4.0`: one
environment holds one Szkarpawa. Meteorolog declares no `replaced_by`; its catalog,
interfaces and results are unchanged. A hotfix from `v0.1.0` by Nogat REL-2.4. A tool
pins `meteorolog @ git+https://github.com/Daldek/Meteorolog@v0.1.1` (Nogat REL-5.1).

### Changed

- Szkarpawa `v0.3.0` → `v0.4.0` in the dependencies and the extras `mcp`, `server` and
  `all`, Statystyk `v0.2.0` → `v0.2.1`; `uv.lock` updated.

## [0.1.0] - 2026-12-08

The first release of Meteorolog: the meteorological statistics cut from Hydrolog
`0.12.0` (`cf9e0e1`) with their git history, and the wind, on the framework Szkarpawa
`v0.3.0` and on Statystyk `v0.2.0`
([ADR-001](docs/decisions/001-the-cut-from-hydrolog-and-the-wind.md)). On the inputs they
share, its climate results equal Hydrolog `0.12.0`'s. A tool depends on it by this tag,
`meteorolog @ git+https://github.com/Daldek/Meteorolog@v0.1.0` (Nogat REL-5.1). An
individual release by Nogat REL-2.1.

### Added

- Nine commands, each with `computation_version` 1 and a result schema
  `meteorolog-<group>-<verb>/1`, from the CLI (`meteorolog`), the MCP server
  (`meteorolog mcp`), the REST server (`meteorolog server`, `/api/v1/<group>/<verb>`)
  and Python (`meteorolog.run_command`):
  - `climate precipitation`: one `index` per call: `sums` (months, half-years,
    seasons, years, their normals and the percentage of normal), `maxima` (the largest
    1- and n-day sums with their dates), `days` (days at or above `thresholds_mm`),
    `intensity` (SDII), `heavy` (R95pTOT, R99pTOT), `seasonality` (the regime of the
    normals, PCI, SI);
  - `climate spells`: dry or wet spells, the longest and the counts of each year, the
    distribution of their lengths;
  - `climate spi`: the SPI of 1 to 48 months and the precipitation of months and years
    in % of normal with its class (Kaczorowska; the monthly limits of Tomaszewska);
  - `climate temperature`: one `index` per call: `means` (with normals, anomalies and
    extremes), `days` (frost, freeze-thaw, ice, summer, hot days, tropical nights),
    `degree_days` (growing, heating), `range` (the mean daily range);
  - `climate snow`: the snow cover of each winter (August to July): days, largest
    depth, first and last day, fresh snow, `short_months`;
  - `climate hydrothermal`: Sielianinov's coefficient of April to September and of its
    days above 10 °C, with the classes of Skowera and Puła;
  - `wind rose`: the shares of the observations by direction sector (8, 16 or 36) and
    speed class (by default the Beaufort scale of WMO-No. 8), calms below `calm_ms`
    (0.5 m/s) apart, the prevailing sector; with `output` the rose drawn as SVG, one
    per table, in the Nogat kit's colours with the data's attribution;
  - `wind speed`: count, missing, mean, standard deviation, minimum and maximum with
    its time, percentiles, the shares at or above thresholds, the mean power density,
    the Weibull fit by maximum likelihood (shape, scale, its mean and power density),
    and with gusts the largest gust and the mean gust factor;
  - `wind direction`: the prevailing direction, the speed-weighted resultant wind
    with its steadiness, and the unit-vector mean direction with its mean resultant
    length;
  - the `wind` commands give one table for the period, or per year, season or month
    (`by`), from inline `times` with `speed_ms` and `direction_deg` (`wind rose`,
    `wind direction`) or `gust_ms` (`wind speed`), or from Obserwator's hourly or
    10-minute export (`input_file`); the notices `groups_left_out` and
    `weibull_not_fitted`.
- The framework's commands `config show` and `commands list|schema|guide|batch`, the
  envelope `meteorolog-result/1`, the error document `meteorolog-error/1` and the
  settings `METEOROLOG_*` (Szkarpawa).
- The Python modules `meteorolog.precipitation`, `spells`, `spi`, `temperature`,
  `snow`, `hydrothermal`, `seasonality_index` (Walsh and Lawler's index), `wind`,
  `weibull` (the maximum-likelihood fit and the moments), `operations` (one function
  per command) and `catalog.inputs`.
- Inputs: values inline, CSV and JSON tables (Obserwator's daily and sub-daily exports
  load unchanged), `hydrolog-series/1` alone or in a `nogat-handoff/1`; the providers'
  lines of an input carried into the envelope.
- The reference corpus `tests/reference/<group>/<verb>.json`, which guards the
  computation versions (`szkarpawa.testing.corpus`, Nogat CMP-2.9), checked on Linux
  on OpenBLAS's Haswell kernels; the cases of the Weibull fit are flagged `iterative`
  (compared within 1e-6, the others within 1e-12).
- `AGENTS.md`, `llms.txt` and the block for a consumer's `AGENTS.md`, generated from
  the catalog (`meteorolog commands guide`).

### Changed (from Hydrolog `0.12.0`)

- Command names (by Statystyk's precedent, its ADR-001): `meteo
  precipitation` → `climate precipitation`, `meteo spells` → `climate spells`, `meteo
  spi` → `climate spi`, `meteo temperature` → `climate temperature`, `meteo snow` →
  `climate snow`, `meteo hydrothermal` → `climate hydrothermal`; the operation ids
  (`meteorolog_climate_<verb>`), the operations (`climate_precipitation`, ...,
  `climate_hydrothermal`), the result schemas (`hydrolog-meteo-precipitation/1` →
  `meteorolog-climate-precipitation/1`, ...) and the routes follow. Meteorolog has no
  alias of the former names; Hydrolog maps `hydrolog meteo <verb>` to them through
  `0.14.x`.
- `hydrolog.statistics.meteo_<x>` is `meteorolog.<x>`, `hydrolog.statistics._climate`
  is `meteorolog._climate`, and the seasonality index of `hydrolog.statistics.regime`
  is `meteorolog.seasonality_index`; the run logic of the spells is Statystyk's
  (`statystyk.events`).
- Errors are Szkarpawa's classes (`meteorolog.SzkarpawaError` for `HydrologError`),
  with the same codes, exit codes and details.
