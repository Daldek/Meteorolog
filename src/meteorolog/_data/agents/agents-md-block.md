<!-- BEGIN meteorolog -->
## Meteorolog

Meteorolog computes the climatology of a station locally: precipitation sums, normals, maxima and indices, dry and wet spells, SPI, air temperature indices, snow cover, the hydrothermal coefficient (daily series, group `climate`), and the wind rose with its SVG, speed statistics with the Weibull fit and direction statistics (hourly or 10-minute series, group `wind`). Not for fetching series (use Obserwator), general statistics such as the frequency of annual maxima (use Statystyk) or design precipitation (use Hydrolog).

Rule: discover, check, run, read.

1. Discover: `meteorolog commands list`, then `meteorolog commands schema --command NAME`; do not guess options.
2. Check: add `--check` to a command that writes a file (`wind rose` with `--output`, `commands guide`, `commands batch` with `--output`); an existing file is replaced only with `--force`.
3. Run with `--json`: the result is a `meteorolog-result/1` envelope with the command's `computation_version`, an error a `meteorolog-error/1` document (decide by `code`).
4. Read `result` and `notices`; pass the notices and the `attribution` on.

<!-- meteorolog:block_commands -->

Update this block: `meteorolog commands guide --format agents-md-block --inject AGENTS.md`.
Full guide: https://raw.githubusercontent.com/Daldek/Meteorolog/main/AGENTS.md
<!-- END meteorolog -->
