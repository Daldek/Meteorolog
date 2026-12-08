# Meteorolog: the climatology of a station and its wind for engineers, researchers and AI agents

Meteorolog computes the climatology of a meteorological station from its daily series:
precipitation sums, normals, maxima, wet days and indices, dry and wet spells, the SPI
with the classes of relative precipitation, air temperature means, characteristic days
and degree days, the snow cover of each winter and Sielianinov's hydrothermal
coefficient; and from an hourly or 10-minute wind series the wind rose (a table and an
SVG drawing), the statistics of the wind's speed with the Weibull fit and gusts, and of
its direction with the resultant vector. Python library, CLI (`meteorolog`), MCP server
(`meteorolog mcp`) and REST server (`meteorolog server`), all generated from one command
catalog by the framework [Szkarpawa](https://github.com/Daldek/Szkarpawa), with the
general statistics of [Statystyk](https://github.com/Daldek/Statystyk); it runs
offline.

The climate statistics were Hydrolog's `meteo` commands until Hydrolog `0.12.0`;
Meteorolog was cut from it with their git history, under the group `climate`, and adds
the group `wind` ([ADR-001](docs/decisions/001-the-cut-from-hydrolog-and-the-wind.md)).
Its climate results equal Hydrolog `0.12.0`'s on the same inputs.

## When to use

- monthly, half-year, seasonal and annual precipitation with their normals and the
  percentage of normal, the largest 1- to n-day sums, days at or above thresholds,
  SDII, R95pTOT and R99pTOT, the regime with PCI and SI (`climate precipitation`);
- dry or wet spells, the longest of each year and their distribution (`climate
  spells`); the SPI of 1 to 48 months with Kaczorowska's classes of the years
  (`climate spi`);
- air temperature: means, normals and anomalies, frost, freeze-thaw, ice, summer and
  hot days and tropical nights, growing and heating degree days, the daily range
  (`climate temperature`); the snow cover of each winter (`climate snow`); the
  hydrothermal coefficient of April to September (`climate hydrothermal`);
- the wind rose by sectors and Beaufort classes, drawn as SVG (`wind rose`), the speed
  statistics with percentiles, power density, the Weibull fit and gusts (`wind
  speed`), the prevailing direction and the resultant wind with its steadiness (`wind
  direction`), for the whole period or per year, season or month.

The `climate` commands read calendar years (or hydrological years, November to October,
with `year_type`); the `wind` commands read calendar years in UTC. Missing days follow
the rules of WMO-No. 1203.

## When not to use

- Measurement series of IMGW-PIB, ČHMÚ and Gdańskie Wody: use
  [Obserwator](https://github.com/Daldek/Obserwator) (`obserwator series export` writes
  the CSV that `--input-file` reads).
- General statistics of a series (the frequency of annual maxima, trends, homogeneity,
  duration curves): use [Statystyk](https://github.com/Daldek/Statystyk), e.g.
  `statystyk series frequency` on the annual maxima of `climate precipitation --index
  maxima`.
- Design precipitation, hyetographs and hydrology: use
  [Hydrolog](https://github.com/Daldek/Hydrolog).

## Install

Python 3.12 or newer. The current release is `v0.1.1` (2026-12-08). Meteorolog is not
on PyPI; it depends on Szkarpawa and Statystyk by their tags
(`szkarpawa @ git+https://github.com/Daldek/Szkarpawa@v0.4.0`,
`statystyk @ git+https://github.com/Daldek/Statystyk@v0.2.1`, Nogat REL-5.1).

```sh
uv tool install "git+https://github.com/Daldek/Meteorolog.git@v0.1.1"                     # CLI: meteorolog
uv add "meteorolog @ git+https://github.com/Daldek/Meteorolog.git@v0.1.1"                 # Python library
uv tool install "meteorolog[all] @ git+https://github.com/Daldek/Meteorolog.git@v0.1.1"   # CLI with MCP and REST
```

With pip: `pip install "meteorolog @ git+https://github.com/Daldek/Meteorolog.git@v0.1.1"`.
Without extras the library, the CLI and every command run on NumPy, SciPy, Szkarpawa
and Statystyk.

| Extra | Brings | Needed for |
|---|---|---|
| `mcp` | `szkarpawa[mcp]` (MCP SDK v2) | the MCP server, `meteorolog mcp` |
| `server` | `szkarpawa[server]` (Starlette, uvicorn) | the REST server, `meteorolog server` |
| `all` | both | everything |

## Quick start

**CLI.** `--json` prints one `meteorolog-result/1` document on stdout and nothing else;
without it the CLI prints a summary, in Polish by default (`--lang en` for English).
A flag is the option name with `-` for `_`; `meteorolog <group> <verb> --help` lists
the options.

```bash
meteorolog climate spells --dates 2024-07-01,2024-07-02,2024-07-03,2024-07-04,2024-07-05,2024-07-06,2024-07-07,2024-07-08,2024-07-09,2024-07-10 --precipitation-mm 0,0.4,0,12.5,3.1,0,0,0,0,0.2 --json
```

```json output
{
  "schema": "meteorolog-result/1",
  "tool": "meteorolog",
  "version": "...",
  "command": "climate spells",
  "check": false,
  "status": "ok",
  "result": {
    "schema": "meteorolog-climate-spells/1",
    "kind": "dry",
    "threshold_mm": 1.0,
    "min_duration_days": 1,
    "year_type": "calendar",
    "first_year": 2024,
    "last_year": 2024,
    "period_years": 1,
    "n_spells": 2,
    "max_duration_days": 5,
    "spells": [
      {"start_date": "2024-07-01", "end_date": "2024-07-03", "duration_days": 3, "year": 2024, "open_start": true, "open_end": false},
      {"start_date": "2024-07-06", "end_date": "2024-07-10", "duration_days": 5, "year": 2024, "open_start": false, "open_end": true}
    ],
    "years": ["..."],
    "period": {"...": "..."}
  },
  "computation_version": 1,
  "formula_versions": {"spell_lengths": 1},
  "notices": [{"level": "info", "code": "short_reference_period", "...": "..."}],
  "inputs": {"kind": "dry", "threshold_mm": 1.0, "min_duration_days": 1, "dates": ["2024-07-01", "..."], "precipitation_mm": [0.0, "..."], "year_type": "calendar"}
}
```

`result` is the document of the command (its own `schema`; the unit is in each field's
name), `computation_version` the version of the command's computation, `notices` the
non-fatal warnings and `inputs` the options after normalization. A long series is a
file: Obserwator's daily export of a station loads unchanged, its hourly export feeds
the wind.

```bash
meteorolog climate precipitation --index sums --input-file /data/meteo_daily.csv --json
meteorolog wind rose --input-file /data/wind_hourly.csv --by season --output /data/wind_rose.svg --json
```

**Python.** `run_command` takes the command name (or its `operation_id`) and the
options as keyword arguments and returns the same envelope; an error raises a
`meteorolog.SzkarpawaError` subclass.

```python
import meteorolog

envelope = meteorolog.run_command(
    "climate precipitation", index="sums", input_file="tests/fixtures/meteo_daily.csv"
)
period = envelope.to_dict()["result"]["period"]
print(period["normal_mm"], period["normal_years"])
```

```text output
703.285 4
```

`list_commands`, `command_schema`, `validate_command`, `check_command`,
`format_command` and `parse_command` complete the catalog API. The typed function of
each command is in `meteorolog.operations`; the modules behind them
(`meteorolog.precipitation`, `meteorolog.spi`, `meteorolog.wind`, ...) are described in
[docs/USAGE.md](docs/USAGE.md).

## Capabilities

Nine analyses in two groups, all offline. The MCP tool is the `operation_id`; every
command is also `meteorolog.run_command("<command>", **options)` and
`POST /api/v1/<group>/<verb>`.

| Task | CLI command | MCP tool | Hydrolog `0.12.0` |
|---|---|---|---|
| Precipitation: sums and normals, maxima, days, intensity, heavy precipitation, regime | `climate precipitation` | `meteorolog_climate_precipitation` | `meteo precipitation` |
| Dry or wet spells, the longest of each year | `climate spells` | `meteorolog_climate_spells` | `meteo spells` |
| SPI of several scales, relative precipitation of months and years | `climate spi` | `meteorolog_climate_spi` | `meteo spi` |
| Air temperature: means and normals, characteristic days, degree days, range | `climate temperature` | `meteorolog_climate_temperature` | `meteo temperature` |
| Snow cover of each winter | `climate snow` | `meteorolog_climate_snow` | `meteo snow` |
| Sielianinov's hydrothermal coefficient of April to September | `climate hydrothermal` | `meteorolog_climate_hydrothermal` | `meteo hydrothermal` |
| Wind rose by sectors and speed classes, as a table and an SVG (writes a file with `--output`) | `wind rose` | `meteorolog_wind_rose` | new |
| Wind speed: statistics, percentiles, power density, Weibull fit, gusts | `wind speed` | `meteorolog_wind_speed` | new |
| Wind direction: prevailing direction, resultant wind and steadiness | `wind direction` | `meteorolog_wind_direction` | new |
| Effective settings and their sources | `config show` | `meteorolog_config_show` | `config show` |
| Run catalog calls of a JSON Lines file in one process (writes a file with `--output`) | `commands batch` | `meteorolog_commands_batch` | `commands batch` |
| Render AGENTS.md, llms.txt or a block (writes a file with `--output`) | `commands guide` | `meteorolog_commands_guide` | `commands guide` |
| List the commands | `commands list` | `meteorolog_commands_list` | `commands list` |
| Options, units, rules and examples of a command | `commands schema` | `meteorolog_commands_schema` | `commands schema` |

Meteorolog has no alias of Hydrolog's names; Hydrolog maps `hydrolog meteo <verb>` to
these commands through its `0.14.x`.

## Computation versions and the reference corpus

Each command publishes an integer `computation_version` (Nogat CMP-2.9), 1 for every
command of this release, in `commands list`, `commands schema` and every envelope. It
is raised whenever the command's result or error for the same input and options can
change, so a consumer that stores results knows which ones to compute again. The
reference corpus `tests/reference/<group>/<verb>.json` (`szkarpawa.testing.corpus`)
holds recorded cases of every command with their canonical results; the tests fail
when a result changes under an unchanged version.

## For AI agents

- [llms.txt](llms.txt) and [AGENTS.md](AGENTS.md) state the scope, the workflow, the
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
claude mcp add meteorolog -- uvx --from "meteorolog[mcp] @ git+https://github.com/Daldek/Meteorolog.git@v0.1.1" meteorolog mcp --allow-dir /path/to/data
```

Cursor (`.cursor/mcp.json`; VS Code's `.vscode/mcp.json` has the key `servers` and
`"type": "stdio"`):

```json
{
  "mcpServers": {
    "meteorolog": {
      "command": "uvx",
      "args": [
        "--from", "meteorolog[mcp] @ git+https://github.com/Daldek/Meteorolog.git@v0.1.1",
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

`meteorolog server` (extra `server`) serves the catalog over HTTP on `127.0.0.1:8070`
(`--host`, `--port`): each command at `/api/v1/<group>/<verb>` (`POST` with the
options as a JSON object for the analyses) answering the `meteorolog-result/1`
envelope, errors as `application/problem+json`, `GET /api/v1/server`
(`nogat-server/1`), `GET /api/v1/openapi.json` and the jobs of `commands batch` at
`POST /api/v1/jobs` (`nogat-job/1`). The server takes no file path: the data come in
the request (`dates` with the daily values, or `times` with the wind's values), and
`wind rose` returns its table without the SVG. `commands batch` and `config show` need
the key `METEOROLOG_API_KEY` in the header `X-API-Key`.

```bash
curl -s -X POST http://127.0.0.1:8070/api/v1/climate/spells -H 'Content-Type: application/json' -d '{"dates": ["2024-07-01", "2024-07-02", "2024-07-03", "2024-07-04"], "precipitation_mm": [0, 0.4, 12.5, 0]}'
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
| `validation_error` | 2 | missing, unknown or out-of-range option |
| `not_found` | 3 | unknown command or missing input file |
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
{"code": "validation_error", "exit_code": 2, "details": {"option": "scales_months", "reason": "maximum", "index": 0, "maximum": 48, "value": 60.0}}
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

Settings (`lang`, `log_level`, `data_dir`, `state_dir`, `request_limit`,
`request_window`) come from, in order: the command-line option, `METEOROLOG_<KEY>`,
`NOGAT_<KEY>`, `nogat.toml` (section `[meteorolog]`, then `[nogat]`) in the user config
directory or at `NOGAT_CONFIG`, then the default. The variables: `METEOROLOG_LANG`,
`METEOROLOG_LOG_LEVEL`, `METEOROLOG_DATA_DIR`, `METEOROLOG_STATE_DIR`,
`METEOROLOG_REQUEST_LIMIT`, `METEOROLOG_REQUEST_WINDOW` (each before its
`NOGAT_<KEY>`), `NOGAT_CONFIG`, and the server's key `METEOROLOG_API_KEY` or
`METEOROLOG_API_KEY_FILE`; [.env.example](.env.example) describes each.
`meteorolog config show` prints every setting with its source.

## Documentation

- [Usage guide](docs/USAGE.md): the inputs, each command, the Python modules, the
  interfaces, Hydrolog's names
- [Specification](docs/SPEC.md): what each command computes and returns
- [Changelog](CHANGELOG.md): changes per release
- [Decisions](docs/DECISIONS.md): Meteorolog's records and the inherited ones of
  Hydrolog
- [Formulas](docs/FORMULAS.md): the formulas with their ranges and sources, generated
  from their specs
- [Progress](docs/PROGRESS.md): the state of the work

## Development

[CLAUDE.md](CLAUDE.md) holds the instructions for working on the repository; set up
with `uv sync --locked --all-extras` and run `scripts/gate.sh` before every commit:
ruff format and check, mypy, the tests with coverage and the commit checks. See also
[CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

## Status, licence, author

Alpha: release `0.1.1` (tag `v0.1.1`). Semantic versioning applies: in
0.y a minor release may break the public interface, from 1.0.0 only a major one.
Licence: MIT. Author: Piotr de Bever ([Daldek](https://github.com/Daldek)). Meteorolog
is part of the [Nogat](https://github.com/Daldek/Nogat) ecosystem and follows its
standard 1.8.
