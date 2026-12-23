# ADR-002: Impossible gusts, directions in tens of degrees and the exact percentile

Status: accepted · Date: 2026-12-24

## Context

An independent check of the computations found results that were wrong or misleading on
real data:

- The percentile of the wet days, interpolated in binary by NumPy, can lie a rounding
  below the observation it falls on. `P > percentile` then counted that day: with the 273
  wet days 1.0, 1.1, ..., 28.2 mm R95p took 14 days (385.7 mm) instead of 13 (358.8 mm).
- The gust factor took pairs whose gust is below their mean speed. Files that write 0
  for a gust not recorded gave factors far below 1.
- Hourly files may hold the largest gust of the hour beside a mean of 10 minutes, while
  WMO-No. 8 (Volume I, Chapter 5, Annex) defines the factor for one period.
- Directions given in tens of degrees fill 16 or 8 sectors unevenly (Droppo and Napier,
  2008), and nothing in the result said so.
- The Weibull fit leaves the speeds of zero out, and the result did not say how many.

## Decision

1. `wet_day_percentile` (formula version 2) computes the rank and the interpolation in
   fractions of the decimals the values are written in and rounds once. There is no
   tolerance: a day equal to the percentile has the same number and is not above it.
2. `wind speed` leaves a pair whose gust is below its mean speed out of the gust factor
   and counts it (`gust_below_mean`, with a notice). The largest gust still takes every
   gust. The formula `gust_factor` is unchanged.
3. The notice `gust_period_unknown` (info) comes with a gust factor from a series whose
   median step is above 10 minutes, or with one observation.
4. The notice `directions_in_tens` of `wind rose` and `wind direction` names each table
   whose every direction is a multiple of 10 degrees, when the sectors hold different
   numbers of them. The counts are not corrected.
5. `weibull.zero_count` gives the speeds of zero left out of the fit.
6. `climate precipitation`, `wind rose`, `wind speed` and `wind direction` have
   `computation_version` 2. The new result fields are additive.

## Alternatives

- A tolerance in the comparison with the percentile: it would also leave out days that
  are truly above it.
- Spreading each direction over 10 degrees, as openair's `windRose` does: the counts
  would no longer be numbers of observations.
- Statystyk's own check of the tens (`statystyk.directions.tens_in_sectors`): it is not
  a public name there, so the check here uses the public `statystyk.rose`.
