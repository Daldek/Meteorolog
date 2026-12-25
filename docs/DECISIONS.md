# Decisions

Architecture decision records (DOC-8.1). One file per decision in
[decisions/](decisions/); new records get the next number.

Meteorolog numbers its records with three digits (`ADR-001`). A four-digit reference
(`ADR-0059`) in the code, the tests or the docs is one of Hydrolog's records,
inherited with the code cut from Hydrolog `0.12.0`
([ADR-001](decisions/001-the-cut-from-hydrolog-and-the-wind.md)): it stays valid for
what moved here unless a record of Meteorolog replaces it, and it is read in Hydrolog's
repository, not copied.

| ID | Title | Status | Date |
|---|---|---|---|
| [001](decisions/001-the-cut-from-hydrolog-and-the-wind.md) | The cut from Hydrolog `0.12.0` and the wind: the meteorological statistics with their history, the group `climate`, no aliases, the group `wind` (`wind rose`, `wind speed`, `wind direction`) on Statystyk's rose, `computation_version` 1 | accepted | 2026-12-07 |
| [002](decisions/002-gusts-tens-of-degrees-and-the-exact-percentile.md) | Impossible gusts left out of the gust factor, notices of directions in tens of degrees and of unknown gust periods, the percentile of the wet days exact, `computation_version` 2 | accepted | 2026-12-24 |
| [003](decisions/003-a-providers-code-of-a-gap.md) | A provider's code of a gap in a daily series is refused (`gap_code`): always where the variable cannot have the value, else when it repeats more often than the values near it or is 999 and stands alone; `computation_version` + 1 for the six `climate` commands | accepted | 2026-12-24 |
| [004](decisions/004-the-unit-in-the-header-of-a-column.md) | The unit in the header of a file's column is heeded: converted, or refused (`unit_mismatch`); a separator of thousands is refused; `computation_version` + 1 for every command | accepted | 2026-12-25 |
| [005](decisions/005-variable-wind.md) | A variable wind, told by `direction_variable` or the column `wind_variable`, is counted apart like the calms in `wind rose` and `wind direction` instead of as missing; `computation_version` 7 of both | accepted | 2026-12-25 |

## Inherited records of Hydrolog

The records of Hydrolog that decided the statistics which moved here. Their command
names are Hydrolog's (`meteo precipitation` is `climate precipitation` here, `meteo
spi` is `climate spi`; [docs/USAGE.md](USAGE.md#hydrologs-names)).

| ID | Title | Date |
|---|---|---|
| [ADR-0020](https://github.com/Daldek/Hydrolog/blob/main/docs/decisions/0020-a-stations-series-through-the-handoff.md) | A station's series through the hand-off: `hydrolog-series/1` | 2026-11-05 |
| [ADR-0028](https://github.com/Daldek/Hydrolog/blob/main/docs/decisions/0028-the-providers-lines-in-every-product.md) | The providers' lines in every product: `attribution` and `terms_notice` | 2026-11-13 |
| [ADR-0032](https://github.com/Daldek/Hydrolog/blob/main/docs/decisions/0032-meteorological-statistics-of-a-station-the-group-meteo.md) | Meteorological statistics of a station: the group `meteo` (precipitation, spells, SPI, air temperature, snow cover, the hydrothermal coefficient) | 2026-11-13 |
| [ADR-0044](https://github.com/Daldek/Hydrolog/blob/main/docs/decisions/0044-normals-spells-frost-days-and-the-hydrothermal-season.md) | Multi-month normals from monthly normals (WMO-No. 1203, 4.3.3), spells in the year they end, frost and freeze-thaw days, the hydrothermal season of April to September | 2026-11-18 |
| [ADR-0050](https://github.com/Daldek/Hydrolog/blob/main/docs/decisions/0050-formulas-declared-by-specs.md) | Formulas declared by specs: Nogat's reference module, `formula_versions` in the envelope (the machinery is now Szkarpawa's) | 2026-11-18 |
| [ADR-0059](https://github.com/Daldek/Hydrolog/blob/main/docs/decisions/0059-the-meteorological-indices-by-specs.md) | The meteorological indices declared by specs: formulas of a day, a sum or a class beside the series; Kaczorowska's classes of whole percents rounded a half up | 2026-11-19 |
| [ADR-0068](https://github.com/Daldek/Hydrolog/blob/main/docs/decisions/0068-a-stations-series-as-an-input-file.md) | A station's series as an `input_file`: `hydrolog-series/1`, alone or in Archiwista's hand-off | 2026-11-21 |

Other records of Hydrolog shaped the moved commands too, for example ADR-0033 (the
reference period of normals, the list of spells and `min_duration_days`) and ADR-0079
(the `short_months` of a winter of `climate snow`); they are in Hydrolog's
[DECISIONS.md](https://github.com/Daldek/Hydrolog/blob/main/docs/DECISIONS.md).
