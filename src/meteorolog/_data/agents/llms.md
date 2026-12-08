# Meteorolog

> A Python library, CLI, MCP server and REST server for the climatology of a station: precipitation sums, normals, maxima and indices, dry and wet spells, the SPI, air temperature indices and degree days, snow cover, the hydrothermal coefficient, and the wind: the wind rose with its SVG, speed statistics with the Weibull fit and gusts, direction statistics. It computes offline on numbers or local CSV/JSON files.

Meteorolog does not fetch measurement series, which Obserwator exports to CSV, it leaves the general statistics of a series (frequency of annual maxima, trends) to Statystyk and design precipitation to Hydrolog. The `climate` commands read a daily series by calendar years (or hydrological years, November to October); the `wind` commands an hourly or 10-minute series by calendar years in UTC, directions in degrees from which the wind blows.

Interfaces: Python (<!-- meteorolog:python_example -->), the CLI (`meteorolog <group> <verb> --option value --json`), the MCP server (`meteorolog mcp --allow-dir DIR`; a tool is an `operation_id`) and the REST server (`meteorolog server`, `POST /api/v1/<group>/<verb>`). Install with `pip install "meteorolog @ git+https://github.com/Daldek/Meteorolog.git@v0.1.1"`; the extras are `mcp`, `server` and `all`.

Work in four steps: discover (`meteorolog commands list`, `meteorolog commands schema --command NAME`), check (`--check` for commands that write a file), run, read (`result`, `notices`). A result is a `meteorolog-result/1` envelope with the command's `computation_version`; an error is a `meteorolog-error/1` document whose `code` is one of: <!-- meteorolog:error_codes -->.

Command groups: <!-- meteorolog:group_names -->.

## Documentation

- [AGENTS.md](https://raw.githubusercontent.com/Daldek/Meteorolog/main/AGENTS.md): the full guide for agents: interfaces, envelope, error codes, command index, typical flows
- [README.md](https://raw.githubusercontent.com/Daldek/Meteorolog/main/README.md): what Meteorolog is for, installation, quick start and MCP client configuration
- [Usage](https://raw.githubusercontent.com/Daldek/Meteorolog/main/docs/USAGE.md): task-oriented guide to the commands, the inputs and the Python modules, and the names of Hydrolog 0.12.0
- [Specification](https://raw.githubusercontent.com/Daldek/Meteorolog/main/docs/SPEC.md): what each command computes, its inputs, results, notices and versions
- [Changelog](https://raw.githubusercontent.com/Daldek/Meteorolog/main/CHANGELOG.md): changes per release

## Optional

- [Formulas](https://raw.githubusercontent.com/Daldek/Meteorolog/main/docs/FORMULAS.md): the formulas of the computation standard, with their ranges and sources
- [Decisions](https://raw.githubusercontent.com/Daldek/Meteorolog/main/docs/DECISIONS.md): architecture decision records
