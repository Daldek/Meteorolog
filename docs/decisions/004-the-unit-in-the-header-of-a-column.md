# ADR-004: The unit in the header of a file's column

Status: accepted · Date: 2026-12-25

## Context

A column is found by its name without the unit (`P` finds `P [cm]`), and the unit was
then dropped. A precipitation in cm gave a normal of 74.6 mm for 746 mm, a temperature in
kelvin a mean of 281 °C, a snow depth in m winters without snow, and a wind in km/h a mean
speed 3.6 times too high, each without a word. The `unit` of a `hydrolog-series/1` was
dropped too. Hydrolog converts the unit of a header or refuses it.

## Decision

1. **A declared unit is heeded.** It is the text in square brackets at the end of the
   column's name, the `unit` of a `hydrolog-series/1`, or a known unit in parentheses
   (`P (cm)`; `wind (10 m)` declares nothing). The end of a name declares one too, as
   Nogat's names do (DEV-8.2): `wind_speed_kmh`, `Tmean_K`, `P_cm`. It counts when it is a
   unit of the command's quantity, or a rate (`P_mm_per_h`, refused); `_m` and `_in` do
   not, since `P_m` may be a mean.
2. **Another unit of the same quantity is converted** by Nogat's units table: mm, cm, m,
   in; degC, K, degF; m/s, km/h, knots (the last two since the table has them). The result is rounded to 1e-9, so that 273.15 K is 0 °C and no
   frost.
3. **Any other text in the brackets is refused**: `validation_error` with
   `details.reason` `unit_mismatch`, `unit`, `expected`, `path`, `column`. That holds for
   units the table lacks (mph, 0.1 mm) and for directions in radians.
4. **A column without a unit is in the command's unit**, as the option's description says.
5. The codes of a gap are looked for before the conversion, with the limits of ADR-003 in
   the unit of the file.
6. **Numbers with both marks**: a column with decimal points and a `1,234`, or with decimal
   commas and a `1.234`, is refused (`thousands_separator`); it was read as 1.234.
7. `computation_version` rises by one for the nine commands. The result of a file in the
   units of the commands, as Obserwator writes them, does not change.

## Consequences

- A header with a text of its own in the brackets, which was ignored, is now an error that
  names the column.
- A column of whole numbers with `1,234` and no point stays 1.234: nothing in it tells the
  comma of thousands from a decimal one.
