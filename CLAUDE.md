# Meteorolog: instructions for agents developing the project

Meteorolog computes the climatology of a station (precipitation, spells, SPI, air
temperature, snow cover, the hydrothermal coefficient; group `climate`) and its wind
(the rose with its SVG, speed and direction statistics; group `wind`). Profile `tool`
(DEV-1.1), on the framework Szkarpawa (pinned by its tag `v0.6.0`) and on Statystyk
(pinned by its tag `v0.3.0`): Meteorolog declares `meteorolog.tool.TOOL` and Szkarpawa
makes its Python API, CLI (`meteorolog`), MCP server (`meteorolog mcp`), REST server
(`meteorolog server`) and agent guides. It computes offline and keeps no store. It was
cut from Hydrolog `0.12.0` with its git history (ADR-001). User documentation:
[README.md](README.md). Nogat standard 1.8:
[DEVELOPMENT_STANDARDS](https://github.com/Daldek/Nogat/blob/main/standards/DEVELOPMENT_STANDARDS.md),
[AGENT_INTERFACE](https://github.com/Daldek/Nogat/blob/main/standards/AGENT_INTERFACE.md),
[COMPUTATIONS](https://github.com/Daldek/Nogat/blob/main/standards/COMPUTATIONS.md).

## Critical rules

- Work on a topic branch `<type>/<topic>` from `develop`; Conventional Commits in English
  (DEV-4.1); no AI attribution (DEV-4.3); git identity set per repository (DEV-4.2).
- Without the author's approval in the session never merge, tag, publish or rewrite
  shared history (DEV-3.3).
- Run `scripts/gate.sh` before every commit and do not commit while it fails (DEV-7.6).
- The catalog (`src/meteorolog/catalog/climate.py`, `wind.py`) is the single source of
  the Python API, CLI, MCP tools, REST routes and guides (AGI-1.1). Add a command
  there; the interfaces are Szkarpawa's, never Meteorolog's code.
- A change of a command's result or error for the same input and options raises its
  `computation_version` and records the corpus again in the same commit (CMP-2.9); a
  new option whose default keeps the result needs no bump, a new output field does. A
  new Statystyk whose `rose` or `resultant_vector` changes a wind result raises that
  command's version in the commit that re-pins it.
- A change of a command, option, result schema or error code is a public-interface
  change: start with a plan (DEV-17.4) and record the decision as an ADR (three digits,
  `docs/decisions/NNN-*.md`). Four-digit references (`ADR-0059`) are Hydrolog's records,
  inherited ([docs/DECISIONS.md](docs/DECISIONS.md)).
- Generated files are never edited by hand (DEV-10.4): `AGENTS.md`, `llms.txt`,
  `docs/FORMULAS.md`, `formulas/*.toml`, `src/meteorolog/schemas/*.json`, `interface/`;
  regenerate them (Environment and commands). Contract tests compare them with their
  generators.
- General statistics belong to Statystyk (the rose's counting, the resultant vector,
  threshold runs, frequency, trends), design precipitation and hydrology to Hydrolog.
  Meteorolog carries no alias of Hydrolog's former names.
- Code, docstrings, commits and docs are English (DEV-2.1), NumPy docstrings; the
  Polish texts of the catalog and the guide stand beside the English ones.
- Errors use the registry codes only (ERR-1), finer precision in `details.reason`; the
  classes are Szkarpawa's (`meteorolog.SzkarpawaError`).

## Environment and commands

```bash
uv sync --locked --all-extras        # environment in .venv (DEV-6.2, DEV-6.3)
scripts/gate.sh                      # ruff format, ruff check, mypy, pytest + coverage, commits
uv run pytest tests/unit -q          # a part of the tests
uv run meteorolog --help             # the CLI
uv run meteorolog mcp --allow-dir .  # the MCP server (stdio, extra [mcp])
METEOROLOG_API_KEY=k uv run meteorolog server --port 18073   # the REST server /api/v1 (extra [server])
# regenerate after changing the formulas, the catalog or the results:
uv run scripts/generate_formulas.py          # docs/FORMULAS.md, formulas/*.toml (--check: stale?)
uv run scripts/generate_result_schemas.py    # src/meteorolog/schemas/*.json
# the reference corpus (tests/reference/<group>/<verb>.json, C2), on Linux only:
uv run pytest tests/contract/test_reference_corpus.py
uv run python -m tests.contract.test_reference_corpus ["<group> <verb>" ...]   # record
# regenerate the guides after changing the catalog, src/meteorolog/guide.py or the templates:
uv run meteorolog commands guide --format agents --output AGENTS.md --force
uv run meteorolog commands guide --format llms --output llms.txt --force
# the interface snapshot (Nogat AGI-4.5) after changing the catalog, the CLI, the server or __all__:
uv run python -m szkarpawa.testing.interface write --tool meteorolog.tool:TOOL --directory interface
```

Record the corpus only for a new command or a raised version (or a dependency update
whose cases all hold, named in the commit), and on Linux: the check runs there
only (ECO-097), and on x86-64 every run takes OpenBLAS's Haswell kernels on one thread
(`tests/__init__.py`). A case whose run enters an iterative solver (the Weibull fit of
`wind speed`) carries `"iterative": "<the solver>"` and is compared within 1e-6; it
writes no file. Python 3.12 or newer. The tests are offline and never use the
developer's settings or `nogat.toml`. Coverage floor 80 %.

## Code map

```
src/meteorolog/
├── tool.py          # TOOL: the Tool of Szkarpawa (groups, notices, formula modules, providers' lines, guide)
├── cli.py           # main(): szkarpawa.cli.main(TOOL)
├── __init__.py      # run_command, check_command, validate_command, list_commands, command_schema,
│                    # format_command, parse_command; Szkarpawa's error classes
├── catalog/         # climate.py, wind.py (Command, Option); inputs.py (daily series, wind series,
│                    # tables, hydrolog-series/1, hand-offs); notices.py; _series.py, _attribution.py
├── operations/      # one function per command: climate.py, wind.py; _analysis.py, _common.py
├── precipitation.py, spells.py, spi.py       # precipitation indices, spells, SPI and its classes
├── temperature.py, snow.py, hydrothermal.py  # air temperature indices, snow cover, Sielianinov
├── seasonality_index.py, _climate.py         # Walsh and Lawler's index; WMO-No. 1203 calendars
├── weibull.py, wind.py, _rose_svg.py         # the Weibull fit; the wind's statistics; the rose drawn as SVG
├── _formulas.py     # FORMULA_MODULES, DELEGATED
├── _attribution.py
├── guide.py, _data/agents/                   # the guide's texts and flows; templates of AGENTS.md, llms.txt, block
└── schemas/         # JSON Schemas of the results (generated)
tests/{unit,contract}  tests/reference (the corpus)  tests/fixtures  tests/oracles (frozen)
scripts/  gate.sh, check-commits.sh, generate_formulas.py, generate_result_schemas.py
```

## Documentation map

| For | Read |
|---|---|
| What each command computes | [docs/SPEC.md](docs/SPEC.md) |
| Using it | [docs/USAGE.md](docs/USAGE.md), [README.md](README.md) |
| Why it is the way it is | [docs/DECISIONS.md](docs/DECISIONS.md) (and Hydrolog's inherited records) |
| Formulas and sources | [docs/FORMULAS.md](docs/FORMULAS.md) (generated) |
| Changes for users | [CHANGELOG.md](CHANGELOG.md) |
| Why it exists | Nogat ECO-105 to ECO-108 |

## Session workflow

Start (DEV-17.1): read this file and the progress note, run `git status` and
`git log --oneline -10`, confirm the branch, list the open GitHub issues labelled
`request`. The progress note and the plans are kept outside the repository (ECO-116);
the host's local agent configuration says where. Work on a topic branch from `develop`
(DEV-3.1). End: update the progress note (DEV-17.3) and the CHANGELOG (DOC-7.2) before
the last commit. Change only this repository (DEV-17.5); a need in another project is a
`request` issue there.

## Cross-project context

Registry entry: [ecosystem.yaml](https://github.com/Daldek/Nogat/blob/main/ecosystem.yaml)
(Meteorolog). Depends on Szkarpawa and Statystyk (tags). Inputs come from Obserwator
(daily and sub-daily CSV exports) and Archiwista (`hydrolog-series/1`,
`nogat-handoff/1`). Consumers: Hydrolog (its aliases `hydrolog meteo <verb>` through
`0.14.x`, removed in `0.15.0` with its dependency on Meteorolog; Hydrolog
`0.14.2` pins `v0.1.1`). Planned: Obserwator (its registry; the wind rose on the
meteorological stations' cards), Retman and Latarnik. Meteorolog `v0.1.1` is
a member of Nogat's release set `v0.9.0`, which installs it with Hydrolog.

## Deviations

- DEV-7.3: the tests have one relaxed mypy override (untyped test functions); `src/` is
  `strict`.
