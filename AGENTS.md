# Meteorolog - guide for agents

> Generated from the command catalog: `meteorolog commands guide --format agents`. Do not edit it by hand.

## Purpose and scope

Meteorolog is a Python library, the `meteorolog` CLI, an MCP server and a REST server for the climatology of a station: precipitation sums, normals, maxima, days and indices, dry and wet spells, the SPI with relative precipitation classes, air temperature indices and degree days, snow cover, Sielianinov's hydrothermal coefficient (group `climate`), and the wind: the wind rose (table and SVG), speed statistics with the Weibull fit and gusts, direction statistics with the resultant vector (group `wind`). All interfaces come from one command catalog, on the framework Szkarpawa; the general statistics come from Statystyk.

Use it on numbers or local CSV/JSON files; it computes offline, with no network and no keys. `climate` reads a daily series by calendar years (or hydrological years, `year_type`), `wind` an hourly or 10-minute series by calendar years in UTC. Not for:

- measurement series of IMGW-PIB, ČHMÚ or Gdańskie Wody: Obserwator exports them (`obserwator series export`);
- general statistics of a series (frequency of annual maxima, trends, homogeneity): use Statystyk (`statystyk series frequency` on the maxima of `climate precipitation`);
- design precipitation and hydrology (design storms, hyetographs, runoff): use Hydrolog.

## Install

Python >= 3.12: `pip install "meteorolog @ git+https://github.com/Daldek/Meteorolog.git@v0.1.0"`. Extras: `mcp` (the MCP server), `server` (the REST server), `all`.

## Interfaces

- Python: `meteorolog.run_command("climate spells", dates=["2024-07-01", "2024-07-02", "2024-07-03", "2024-07-04", "2024-07-05", "2024-07-06"], precipitation_mm=[0.0, 0.4, 12.5, 3.1, 0.0, 0.2])` (keyword arguments are the options). Also `check_command`, `validate_command`, `list_commands`, `command_schema`, `format_command` and `parse_command` of `meteorolog`. `run_command` returns the envelope (`to_dict()`, `to_json()`); errors raise `meteorolog.SzkarpawaError` subclasses (`code`, `hint`, `details`).
- CLI: `meteorolog <group> <verb> --option value --json`, e.g. `meteorolog climate spells --dates 2024-07-01,2024-07-02,2024-07-03,2024-07-04,2024-07-05,2024-07-06 --precipitation-mm 0,0.4,12.5,3.1,0,0.2 --json`. A flag is `--` and the option name with `-` for `_`; lists are comma-separated (`--scales-months 1,3,6,12`), objects JSON text. `--json` prints the envelope on one line of stdout; `--lang pl|en` only changes human output.
- MCP: `meteorolog mcp --allow-dir DIR [--allow-writes] [--tools FAMILIES]`. `--allow-dir` can be repeated; `--tools` selects families (a command group or `core`). A tool is named like the `operation_id`, its arguments are the options.
- REST: `meteorolog server [--host HOST] [--port PORT]` (127.0.0.1:8070): `POST /api/v1/<group>/<verb>` with the options as a JSON object, `GET /api/v1/server` (`nogat-server/1`) and `GET /api/v1/openapi.json`. The server takes no file path: give `dates` with the daily values, or `times` with the wind values, in the request.
- Settings: `meteorolog config show` prints each setting with its source.

## Workflow rules

Discover (`meteorolog commands list`, then `meteorolog commands schema --command "<name>"`), check (`--check` first for a command that writes a file: `wind rose` with `output`, `commands guide`, `commands batch` with `output`), run, read `result` and `notices`.

Rules:

1. **Discover, do not guess:** `commands list` lists the commands, `commands schema` (option `command`) gives options, units, bounds and examples; in MCP use `tools/list`.
2. **Files, not arrays:** give a long series as a CSV/JSON file (`input_file`): Obserwator's daily export for `climate`, its hourly or 10-minute export for `wind`; the `*_column` options default to the export's column names.
3. **Years:** `climate` counts calendar years unless `year_type` is `hydrological` (November to October); `climate snow` counts winters (August to July, named after the year they end in); `wind` counts calendar years in UTC. `first_year` and `last_year` choose them.
4. **Wind directions:** degrees from which the wind blows, clockwise from north (0 and 360 are north); speeds below `calm_ms` are calms, counted apart.
5. **Errors by code:** decide by `code`, `details.option` and `details.reason` (or the exit code), fix the argument as `hint` says and call again; never present an error as a result.
6. **Absolute paths in allowed directories:** MCP refuses (`forbidden`) files outside `--allow-dir`, and every path option without it.
7. **Read `notices`:** non-fatal warnings (a short reference period, a normal or an SPI fit not computed, accumulated totals); pass them on with the result, with the envelope's `attribution`.
8. **Other tools:** series come from Obserwator; general statistics (the frequency of annual maxima, trends) are Statystyk's; Meteorolog computes offline.

## Result envelope

A command returns `meteorolog-result/1`: `schema`, `tool` (`meteorolog`), `version`, `command`, `check` (true for a `--check` plan), `status` (`ok`; `partial` or `failed`, with `items`, for a batch with failed calls; a failing command raises an error), `result`, `computation_version`, `formula_versions`, `notices`, `inputs`, and `attribution` and `terms_notice` when the input carries providers' lines.

- `result`: the values of the command with its own `schema` (`meteorolog-<group>-<verb>/1`); the unit is in each field's name (`_mm`, `_c`, `_cm`, `_ms`); `NaN` and infinities are `null`.
- `computation_version`: an integer per command, raised whenever its result for the same input and options can change; store it with a result to know which results to compute again.
- `notices`: non-fatal `{level, code, message}` entries, values in `details`.
- `inputs`: the options after normalization (defaults filled in, paths absolute).

## Error codes

Errors are `meteorolog-error/1` documents (`schema`, `code`, `title`, `message`, `hint`, `details`, `exit_code`, `command`; with `--json` the last line of stderr). The code is the same in Python, the CLI exit code, MCP and REST. Registry: https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md

| Code | Exit | What to do |
|---|---|---|
| `internal_error` | 1 | bug in Meteorolog: report command, options, version |
| `validation_error` | 2 | wrong or missing option: fix `details.option` (`hint`) |
| `not_found` | 3 | unknown command (`details.suggestions`) or input file |
| `conflict` | 4 | output file exists: another `output` or `force` |
| `missing_dependency` | 6 | optional extra missing: install it (`hint`) |
| `data_error` | 7 | malformed input file: see `details.path`, `details.reason` |
| `io_error` | 9 | output cannot be written: check `details.path` |
| `forbidden` | 12 | path outside allowed directories (`details.allowed_dirs`) |
| `calculation_error` | 13 | valid input, no result: change the data or period |
| `cancelled` | 130 | interrupted (Ctrl+C): nothing half written; run again |
| `terminated` | 143 | ended by SIGTERM: nothing half written; run again |

## Command index

One line per command: name, `operation_id`, summary.

### climate: Climate statistics of a daily station series
- `climate hydrothermal` (`meteorolog_climate_hydrothermal`): Compute Sielianinov's hydrothermal coefficient of the months IV–IX and of their days above 10 °C
- `climate precipitation` (`meteorolog_climate_precipitation`): Compute precipitation statistics: sums and normals, maxima, days, intensity, heavy, regime
- `climate snow` (`meteorolog_climate_snow`): Compute the snow cover of each winter: days, largest depth, first and last day, fresh snow
- `climate spells` (`meteorolog_climate_spells`): Find the dry or wet spells of daily precipitation, the longest and the counts of each year
- `climate spi` (`meteorolog_climate_spi`): Compute the SPI of several scales and the relative precipitation of months and years
- `climate temperature` (`meteorolog_climate_temperature`): Compute air temperature statistics: means and normals, characteristic days, degree days, range
### wind: Wind: the rose, speed and direction statistics
- `wind direction` (`meteorolog_wind_direction`): Compute wind direction statistics: the prevailing direction, the resultant wind, its steadiness
- `wind rose` (`meteorolog_wind_rose`): Count the wind rose: the shares of observations by direction sector and speed class; an SVG
- `wind speed` (`meteorolog_wind_speed`): Compute wind speed statistics: percentiles, power density, the Weibull fit, gusts
### config: Effective settings
- `config show` (`meteorolog_config_show`): Show the effective settings of the tool and the source of each.
### commands: The command catalog and this guide
- `commands batch` (`meteorolog_commands_batch`): Run catalog calls (a JSON Lines file or inline) in one process.
- `commands guide` (`meteorolog_commands_guide`): Render the agent guide (AGENTS.md, llms.txt, block) from the catalog.
- `commands list` (`meteorolog_commands_list`): List the catalog commands: name, operation id and summary.
- `commands schema` (`meteorolog_commands_schema`): Return options, result and rules of one command or a catalog page.

## Typical flows

CLI lines; in MCP call the tool `operation_id` with the same options as arguments. Paths under `/data/` are examples: give your own (absolute, inside an allowed directory). `obserwator` lines are another tool.

### 1. Precipitation normals and drought from an Obserwator daily export
Obserwator's daily climate CSV (`date`, `P [mm]`, `P_flag`, `Tmax`, `Tmin`, `Tmean`, `snow_cover`) loads as it is; its attribution columns return in the envelope.
1. `obserwator series export --dataset pl.imgw.meteo_climate_daily --station CODE --variables P,Tmax,Tmin,Tmean,snow_cover --format csv --output /data/meteorolog/meteo_daily.csv` - Obserwator: export one station (`CODE` from `obserwator stations find`).
2. `meteorolog climate precipitation --index sums --input-file /data/meteorolog/meteo_daily.csv` - the monthly and annual sums with their normals (`period.normal_mm`) and each year in % of it (`years[].percent_of_normal`); a month with a missing day has no sum (WMO-No. 1203).
3. `meteorolog climate spi --input-file /data/meteorolog/meteo_daily.csv` - the SPI of each month for 1, 3, 6 and 12 months (`months[].spi`) and the class of each year's precipitation (`years[].precipitation_class`, Kaczorowska).
### 2. A wind rose and the wind's speed from an Obserwator hourly export
Obserwator's hourly meteorological CSV (`time` in UTC, `wind_speed [m/s]`, `wind_direction [deg]`) loads as it is; a 10-minute series works the same.
1. `obserwator series export --dataset pl.gdanskiewody.meteo_hourly --station CODE --variables wind_speed,wind_direction --format csv --output /data/meteorolog/wind_hourly.csv` - Obserwator: export the wind of one station.
2. `meteorolog wind rose --input-file /data/meteorolog/wind_hourly.csv --output /data/meteorolog/wind_rose.svg` - the shares of the observations by 16 sectors and Beaufort classes, calms below 0.5 m/s apart (`tables[].shares`, `tables[].calm_share`, `tables[].prevailing_sector`), and the rose drawn as SVG.
3. `meteorolog wind speed --input-file /data/meteorolog/wind_hourly.csv` - the mean speed, its percentiles and the Weibull fit (`tables[].mean_ms`, `tables[].weibull`) with the mean power density (`tables[].power_density_wm2`).

## Things not to do

- Do not present a normal, an SPI or a class computed from fewer than 30 years without the `short_reference_period` notice, and do not compare normals of different reference periods (`reference_first_year`, `reference_last_year`).
- Do not draw a wind rose from daily means (IMGW-PIB's daily synop has no direction) or give directions where the wind blows to: `direction_deg` is where it blows from.
- Do not repeat a call unchanged after `validation_error`, `data_error` or `calculation_error`, and do not parse `message` or `hint`: decide by `code`, `details.option`, `details.reason` or the exit code.
- Do not call Hydrolog's former names here (`meteo precipitation`, `meteo spi`): they are `climate precipitation`, `climate spi` and so on (`docs/USAGE.md`).

## Working on this repository

Gate: `scripts/gate.sh`. To add a command:

1. Write the operation in `src/meteorolog/operations/<group>.py` and export it in `src/meteorolog/operations/__init__.py`.
2. Declare `Command` and `Option` in `src/meteorolog/catalog/<group>.py`; a new group goes into `groups` in `src/meteorolog/tool.py` and its title into `group_titles` in `src/meteorolog/guide.py`.
3. Record its reference cases (`tests/reference`) and regenerate the guides: `meteorolog commands guide --format agents --output AGENTS.md --force` and `meteorolog commands guide --format llms --output llms.txt --force`.

Developing this repository? Read CLAUDE.md.
