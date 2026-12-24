# ADR-003: A provider's code of a gap in a daily series

Status: accepted · Date: 2026-12-24

## Context

Some providers write a number where they have no value: NOAA's Global Surface Summary of
the Day fills the field with nines (99.99, 999.9, 9999.9; its
[readme](https://www.ncei.noaa.gov/data/global-summary-of-the-day/doc/readme.txt)),
others write -999. The `climate` commands computed with such numbers: a temperature of
99.9 °C became the maximum of its year. Hydrolog, Statystyk and Oceanolog refuse them
(`gap_code`).

A series of precipitation or snow adds a question the discharge and the stage do not
have: a day of 99.9 mm and a snow cover of 99 cm happen.

## Decision

1. **A code of a gap is refused by its name**: `validation_error` with `details.reason`
   `gap_code`, `variable`, `value`, `count`, `first_row` and `first_date` (and `path`,
   `column`), by the six `climate` commands, over the whole input. It is not read as a
   gap: a number dropped in silence hides a file that was read wrongly.
2. **The codes** (`GAP_CODES` of `meteorolog.catalog.inputs`) are the nines: two to five,
   with up to three more behind the point, of either sign. A value is a code only when it
   equals the number.
3. **A code the variable cannot have is always refused.** The limits are the extremes
   ever measured, as in Obserwator: -89.2 to 56.7 °C, 0 to 1825 mm in a day, 0 to 1182 cm
   of snow. Every code is outside the limits of a temperature. Other values outside them
   are not judged.
4. **A code the variable can have is refused when the series says that it is none of its
   values**: it occurs three times or more, and more often than all the other values within
   a tenth of it; or it is 999 or more and no other value is half as large. It is kept
   when half its runs or more stand beside a value at least half as large, missing days
   left aside: a deep snow cover comes from a depth like it and goes to one.
5. A code below 0 in the precipitation or snow of a file has this reason instead of
   `negative_value`. Inline, the catalog's `minimum` refuses it first, as every value
   below 0.
6. `computation_version` rises by one for the six commands: each can refuse a code. No
   result changes.
7. **The speeds and gusts of the three `wind` commands follow the same rule**, with the
   limits 0 to 113.2 m/s, the highest gust measured (Barrow Island, 1996;
   [WMO's archive](https://wmo.int/asu-map?map=Wind_028)), and `first_time` in the place of
   `first_date`. A mean speed has the limit of a gust: WMO's archive has no record of a mean.
   Before, twelve codes of 999.9 in 240 hours of 4 to 8 m/s made a mean of 55.7 m/s and a
   power density of 31 million W/m². A direction outside 0 to 360 was refused already
   (`out_of_range`). `computation_version` rises by one for the three.

## The rule on real series

Obserwator's daily series of IMGW-PIB, ČHMÚ, SMHI and FMI hold no codes, so every value of
theirs is one the rule must pass. Of 20,268 series (one variable of one station) at 6,185
stations it refuses none. Among them are 28 stations with a day of exactly 99 or 99.9 mm,
one with both, and 634 with a snow cover of 99 cm, on up to 82 days. None of the single
years (2,318, August to July) or months (2,968) that hold such a value is refused either. As
99 is only one number, every value of 60 to 200 that a series of precipitation or snow holds
three times or more was judged as if it were a code: none of 47,043 was refused.

The missing days of the same series, written as a code, show what it finds:

| Variable, code | One missing day | Three | Thirty | All |
|---|---|---|---|---|
| temperature, 99.9 | 100 % | 100 % | 100 % | 100 % |
| any, -999 or 9999 | 100 % | 100 % | 100 % | 100 % |
| precipitation, 999.9 | 99.8 % | 100 % | 100 % | 100 % |
| precipitation, 99.9 | 0 | 96 % | 99.9 % | 99.9 % |
| snow cover, 999 | 100 % | 100 % | 100 % | 100 % |
| snow cover, 99 | 0 | 73 % | 83 % | 93 % |

The last column counts the series with at least three missing days for 99 and 99.9.

## Consequences

- One or two codes of 99.9 in a precipitation or a wind speed, and few codes of 99 in the snow of a place
  where a metre is common, are computed with. The usage guide says so.
- A true day of 999.9 mm in a series without another of 500 mm would be refused.

## Alternatives

- **Statystyk's list and check**, the shared ones: they are not public there, and hold the
  codes of a discharge, a stage and a water temperature. 99.9 is a code there because the
  column is a water temperature; nothing in them tells a day of rain from a code.
- **Every 99.9 refused**: 29 real days of the series above would be.
- **Counting against every larger value**, not only those near the code: 64 missing days
  written as 99.9 at a mountain station with 123 days of 50 mm or more were not found.
- **Counting only**, without the neighbours in time: a month of snow that stays at 99 cm was
  refused.
- **A notice instead of the refusal**: the numbers would still be wrong.
