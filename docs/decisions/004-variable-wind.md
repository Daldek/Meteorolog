# ADR-004: A variable wind is counted, not missing

Status: accepted · Date: 2026-12-25

## Context

A synoptic station reports a wind without one direction as variable. IMGW-PIB's hourly
files write it as the direction 999: 5 % of the observations of Warszawa-Okęcie in 1991 to
1995, 22 % in July 1994. The commands refused the code, and with the direction left empty
they counted the observation as missing. The rose then said that a fifth of July 1994 was
not observed, and gave the sectors shares of the rest alone. A variable wind is not
evenly spread over the speeds: it comes with weak winds.

## Decision

1. `wind rose` and `wind direction` take `direction_variable`, 1 where the wind had no one
   direction and 0 elsewhere, inline or from a column of the file, by default
   `wind_variable` when the file has it.
2. An observation at or above the calm threshold with that 1 is a variable wind. Each table
   counts them in `variable_count`, apart from the calms, the sectors and `missing`. A calm
   stays a calm. The direction beside the 1 is not read: a file leaves it empty, an inline
   list has to hold a number there.
3. `total` includes them, so in the rose the sector shares, `calm_share` and
   `variable_share` add up to 1, and every share is one of the time observed. `calm_share`
   of `wind direction` has the same base.
4. The drawing writes the share under the title of each rose that has one.
5. The codes themselves are still refused: what 999 means is for the reader of the
   provider's file.
6. The `computation_version` of both commands is 5. Without the column every number is as
   before.

## Alternatives

- Reading 999 in the direction column as variable: the same number is a gap in other
  providers' files.
- Spreading the variable winds over the sectors: it would show directions nobody saw.
- Keeping them out of the total and in `missing`, with a count beside: the shares would
  still be of a part of the time that leaves out weak winds more often than strong ones.
- A speed class per variable wind: no reader has asked for it, and the field can be added.
