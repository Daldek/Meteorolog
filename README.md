# Meteorolog: the climatology of a station and its wind

## What it is

Meteorolog computes the climate of a station from its daily measurements:
precipitation, air temperature, snow cover, dry and wet spells, the SPI and the
hydrothermal coefficient. From sub-daily measurements it computes wind speed and
direction statistics and draws the wind rose as SVG. It reads local files and
downloads nothing. Engineers and researchers use it through its CLI, its Python
library or its MCP and REST servers.

## Installation

Prerequisites: Git and [uv](https://docs.astral.sh/uv/getting-started/installation/).

```sh
uv tool install "git+https://github.com/Daldek/Meteorolog.git@v0.4.0"
meteorolog --version
```

## First use

1. List the commands: `meteorolog commands list`.
2. See the options of one command: `meteorolog commands schema --command "climate precipitation"`.
3. Compute the precipitation sums of your own daily station export:

   ```sh
   meteorolog climate precipitation --index sums --input-file meteo_daily.csv --json
   ```

4. Draw the wind rose of your own sub-daily wind export by season:

   ```sh
   meteorolog wind rose --input-file wind_hourly.csv --by season --output wind_rose.svg --json
   ```

## More

- [Usage guide](https://github.com/Daldek/Meteorolog/blob/main/docs/USAGE.md)
- [Handbook of applied hydrology](https://github.com/Daldek/Hydrolog/blob/main/docs/podrecznik/README.md) (Polish), with Meteorolog's formulas explained
- [Changelog](https://github.com/Daldek/Meteorolog/blob/main/CHANGELOG.md)
- [Licence](https://github.com/Daldek/Meteorolog/blob/main/LICENSE)

MIT licence · Author: Piotr de Bever ([Daldek](https://github.com/Daldek))
