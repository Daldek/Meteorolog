# Meteorolog: the climatology of a station and its wind

Meteorolog analyses precipitation, temperature, snow, dry and wet spells and the SPI
of a station, as well as wind speed and direction. Engineers and researchers can use
its CLI or Python library with daily and sub-daily measurements in local files.

## Install

1. Install Python 3.12 or newer, Git and [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. Install the tagged release (not on PyPI):

   ```sh
   uv tool install "git+https://github.com/Daldek/Meteorolog.git@v0.1.1"
   ```

3. Check the installed tool:

   ```sh
   meteorolog --version
   meteorolog commands list
   ```

For the Python library or optional MCP/REST servers, see the [usage guide](docs/USAGE.md).

## First use

```sh
meteorolog commands schema --command "climate precipitation"
meteorolog climate precipitation --index sums --input-file /data/meteo_daily.csv --json
meteorolog wind rose --input-file /data/wind_hourly.csv --by season --output /data/wind_rose.svg --json
```

Replace the example paths with your daily and sub-daily station exports. The [usage guide](docs/USAGE.md)
explains file formats, wind drawings and the other analyses.

## More

- [Usage guide](docs/USAGE.md) · [Changelog](CHANGELOG.md) · [MIT licence](LICENSE)
- [Specification](docs/SPEC.md) · [Decisions](docs/DECISIONS.md) · [Formulas](docs/FORMULAS.md)

Author: Piotr de Bever ([Daldek](https://github.com/Daldek)).
