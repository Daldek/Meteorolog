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

- Python: <!-- meteorolog:python_example --> (keyword arguments are the options). Also `check_command`, `validate_command`, `list_commands`, `command_schema`, `format_command` and `parse_command` of `meteorolog`. `run_command` returns the envelope (`to_dict()`, `to_json()`); errors raise `meteorolog.SzkarpawaError` subclasses (`code`, `hint`, `details`).
- CLI: `meteorolog <group> <verb> --option value --json`, e.g. <!-- meteorolog:cli_example -->. A flag is `--` and the option name with `-` for `_`; lists are comma-separated (`--scales-months 1,3,6,12`), objects JSON text. `--json` prints the envelope on one line of stdout; `--lang pl|en` only changes human output.
- MCP: `meteorolog mcp --allow-dir DIR [--allow-writes] [--tools FAMILIES]`. `--allow-dir` can be repeated; `--tools` selects families (a command group or `core`). A tool is named like the `operation_id`, its arguments are the options.
- REST: `meteorolog server [--host HOST] [--port PORT]` (127.0.0.1:8070): `POST /api/v1/<group>/<verb>` with the options as a JSON object, `GET /api/v1/server` (`nogat-server/1`) and `GET /api/v1/openapi.json`. The server takes no file path: give `dates` with the daily values, or `times` with the wind values, in the request.
- Settings: `meteorolog config show` prints each setting with its source.

## Workflow rules

Discover (`meteorolog commands list`, then `meteorolog commands schema --command "<name>"`), check (`--check` first for a command that writes a file: `wind rose` with `output`, `commands guide`, `commands batch` with `output`), run, read `result` and `notices`.

Rules:

<!-- meteorolog:rules -->

## Result envelope

A command returns `meteorolog-result/1`: `schema`, `tool` (`meteorolog`), `version`, `command`, `check` (true for a `--check` plan), `status` (`ok`; `partial` or `failed`, with `items`, for a batch with failed calls; a failing command raises an error), `result`, `computation_version`, `formula_versions`, `notices`, `inputs`, and `attribution` and `terms_notice` when the input carries providers' lines.

- `result`: the values of the command with its own `schema` (`meteorolog-<group>-<verb>/1`); the unit is in each field's name (`_mm`, `_c`, `_cm`, `_ms`); `NaN` and infinities are `null`.
- `computation_version`: an integer per command, raised whenever its result for the same input and options can change; store it with a result to know which results to compute again.
- `notices`: non-fatal `{level, code, message}` entries, values in `details`.
- `inputs`: the options after normalization (defaults filled in, paths absolute).

## Error codes

Errors are `meteorolog-error/1` documents (`schema`, `code`, `title`, `message`, `hint`, `details`, `exit_code`, `command`; with `--json` the last line of stderr). The code is the same in Python, the CLI exit code, MCP and REST. Registry: https://github.com/Daldek/Nogat/blob/main/standards/ERROR_REGISTRY.md

<!-- meteorolog:errors -->

## Command index

One line per command: name, `operation_id`, summary.

<!-- meteorolog:index -->

## Typical flows

CLI lines; in MCP call the tool `operation_id` with the same options as arguments. Paths under `/data/` are examples: give your own (absolute, inside an allowed directory). `obserwator` lines are another tool.

<!-- meteorolog:flows -->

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
