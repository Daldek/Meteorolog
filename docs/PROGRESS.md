# Meteorolog: progress

The current release is 0.1.1 (tag `v0.1.1`, 2026-12-08), a patch by Nogat REL-2.4 from
`hotfix/szkarpawa-0.4.0` off `v0.1.0` (`923ef96`) that only re-pins Szkarpawa to
`v0.4.0` and Statystyk to `v0.2.1`, approved by the author on 2026-12-08. Before it:
0.1.0 (tag `v0.1.0`, 2026-12-08), the first, an individual release by Nogat REL-2.1
from `chore/release-0.1.0` off `develop` (`6f2b617`), approved by the author on
2026-12-08 („Masz zgode na wydanie Hydrologa, Meterologa i Oceanologa.”). Repository
`https://github.com/Daldek/Meteorolog`; tools pin
`git+https://github.com/Daldek/Meteorolog@v0.1.1` (REL-5.1). Step M1 of Nogat's plan
`docs/plans/2026-12-06-computation-tools.md` (with its design W1, the wind, requested by
the author on 2026-12-07), approved by Fable on 2026-12-06 (delegated by the author);
the command names follow the precedent of the plan's question 4
([ADR-001](decisions/001-the-cut-from-hydrolog-and-the-wind.md)).

## Status

| Component | State | Note |
|---|---|---|
| The cut from Hydrolog `0.12.0` | done | `git filter-repo` from `v0.12.0` (`cf9e0e1`), 159 commits of history; `a304f49` the first own commit, renames only |
| Port to Szkarpawa and Statystyk | done | `meteorolog.tool.TOOL` on Szkarpawa `v0.4.0` (since 0.1.1; `v0.3.0` before); the spells' run logic from `statystyk.events`; Statystyk pinned at `v0.2.1` (`statystyk.directions`) |
| Six `climate` commands | done | `climate precipitation`, `spells`, `spi`, `temperature`, `snow`, `hydrothermal`, `computation_version` 1 each |
| Three `wind` commands (W1) | done | `wind rose` (with its SVG), `wind speed` (with `meteorolog.weibull`), `wind direction`, `computation_version` 1 each; fixtures: a synthetic hourly series, two days of ČHMÚ's 10-minute data (CC BY 4.0), a hand-counted rose |
| Reference corpus (C2) | done | `tests/reference/<group>/<verb>.json`, 89 cases (the catalog examples and branch cases), recorded on Linux on the Haswell kernels; the 9 `wind speed` cases that fit Weibull flagged `iterative` |
| Equality with Hydrolog `0.12.0` | done | the 20 catalog examples of Hydrolog's `meteo` commands and 32 branch cases, run by both programs: 52 of 52 equal ([ADR-001](decisions/001-the-cut-from-hydrolog-and-the-wind.md)) |
| Tests | done | 1,787 passed, coverage 95.85 %; Hydrolog's tests of the moved code adapted; the wind's unit tests; the contract tests (catalog, guides, formulas, result schemas, doctests, corpus) |
| Generated files | done | `AGENTS.md`, `llms.txt`, [`docs/FORMULAS.md`](FORMULAS.md), `formulas/*.toml`, the nine result schemas, each from its generator |
| Docs | done | README, [SPEC](SPEC.md), [USAGE](USAGE.md), [DECISIONS](DECISIONS.md) ([ADR-001](decisions/001-the-cut-from-hydrolog-and-the-wind.md) and the inherited records), CHANGELOG, CLAUDE, the guide's texts and templates |
| Gate and CI | done | 0.1.1: `scripts/gate.sh` green as a user unit on `hotfix/szkarpawa-0.4.0` (Szkarpawa `v0.4.0`, Statystyk `v0.2.1`: 1,787 passed, 95.85 %, as 0.1.0); 0.1.0: green as a user unit on the release branch (Python 3.15: 1,787 passed, 95.85 %); CI on Ubuntu, macOS and Windows, green on `develop` `6f2b617` |

## Next

- [x] H1 (Hydrolog `0.14.0`, 2026-12-08): `hydrolog meteo <verb>` for the six commands
  are aliases with the notice `deprecated` through `0.14.x`, removed in `0.15.0` with
  Hydrolog's dependency on Meteorolog. Hydrolog `0.14.2` pins `v0.1.1`.
- [x] Nogat's release set `v0.9.0` (2026-12-13) installs Meteorolog `v0.1.1` with
  Hydrolog `v0.14.2`.
- [ ] O1 (Obserwator): its registry calls `meteorolog climate ...` and fingerprints
  results by `(program, command, computation_version)` (C3).
- [ ] O-w (Obserwator): the hourly IMGW-PIB synop series (wind speed, direction,
  gusts) from `pl.imgw.meteo_synop_terms`.
- [ ] O3 (Obserwator): the wind rose on the meteorological stations' cards.
- [ ] R1 (Retman, Latarnik): the routes of Meteorolog.

## Open questions

- None of Meteorolog's own.
