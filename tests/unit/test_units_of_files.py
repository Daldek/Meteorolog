"""A file in another unit gives the result of the same file in the command's unit.

Each case writes one series twice, in the unit of the command and in another, and
compares the results; a unit that does not convert is refused.
"""

import json
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from szkarpawa import InputDataError, InvalidParameterError

from meteorolog.tool import TOOL

DAYS = np.arange("2020-08-01", "2022-08-01", dtype="datetime64[D]")
NUMBER = np.arange(DAYS.size)
SERIES = {
    "P": np.round(np.where(NUMBER % 3 == 0, NUMBER % 23 * 0.7, 0.0), 1),
    "Tmean": np.round(10.0 - 12.0 * np.cos(NUMBER * 0.0172) + NUMBER % 5, 1),
    "snow_cover": np.where(np.sin(NUMBER * 0.0172) > 0.5, NUMBER % 7, 0).astype(float),
}
SERIES["Tmax"] = np.round(SERIES["Tmean"] + 5.0, 1)
SERIES["Tmin"] = np.round(SERIES["Tmean"] - 5.0, 1)
UNITS = {"P": "mm", "Tmean": "degC", "Tmax": "degC", "Tmin": "degC", "snow_cover": "cm"}
TEMPERATURES = ("Tmean", "Tmax", "Tmin")

Conversion = Callable[[np.ndarray], np.ndarray]


def _file(
    path: Path,
    units: dict[str, str] | None = None,
    convert: Conversion = lambda values: values,
    header: str = "{name} [{unit}]",
) -> Path:
    """Write the series, those of ``units`` converted and named in their other unit."""
    units = units or {}
    columns = {
        header.format(name=name, unit=units[name])
        if name in units
        else f"{name} [{UNITS[name]}]": convert(values) if name in units else values
        for name, values in SERIES.items()
    }
    lines = [",".join(["date", *columns])]
    for row, day in enumerate(DAYS.astype(str)):
        lines.append(
            ",".join([day, *(repr(float(round(v[row], 9))) for v in columns.values())])
        )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _result(command: str, path: Path, **options: object) -> dict:
    run = TOOL.run_command(command, {"input_file": str(path), **options})
    return run.to_dict()["result"]


@pytest.mark.parametrize(
    ("command", "options", "units", "convert"),
    [
        ("climate precipitation", {"index": "sums"}, {"P": "cm"}, lambda p: p / 10),
        ("climate precipitation", {"index": "days"}, {"P": "in"}, lambda p: p / 25.4),
        ("climate spells", {}, {"P": "m"}, lambda p: p / 1000),
        ("climate spi", {"scales_months": [1]}, {"P": "cm"}, lambda p: p / 10),
        *(
            (
                "climate temperature",
                {"index": index},
                dict.fromkeys(TEMPERATURES, "K"),
                lambda t: t + 273.15,
            )
            for index in ("means", "days", "degree_days", "range")
        ),
        (
            "climate temperature",
            {"index": "days"},
            dict.fromkeys(TEMPERATURES, "°F"),
            lambda t: t * 1.8 + 32,
        ),
        ("climate snow", {}, {"snow_cover": "m"}, lambda depth: depth / 100),
        ("climate hydrothermal", {}, {"Tmean": "degF"}, lambda t: t * 1.8 + 32),
    ],
)
def test_a_converted_file_gives_the_same_result(
    tmp_path, command, options, units, convert
):
    expected = _result(command, _file(tmp_path / "a.csv"), **options)
    other = _file(tmp_path / "b.csv", units, convert)
    assert _result(command, other, **options) == expected


def test_a_day_of_zero_degrees_in_kelvin_is_no_frost(tmp_path):
    """273.15 is stored as 273.149999..., which must not become -2e-14 degC."""
    path = tmp_path / "k.csv"
    days = np.arange("2021-01-01", "2022-01-01", dtype="datetime64[D]").astype(str)
    path.write_text(
        "date,Tmin [K]\n" + "\n".join(f"{day},273.15" for day in days), encoding="utf-8"
    )
    found = _result("climate temperature", path, index="days")
    assert found["period"]["frost_days"] == 0.0


@pytest.mark.parametrize("unit", ["mm/d", "kg/m²", "MM"])
def test_other_texts_of_a_daily_sum_are_millimetres(tmp_path, unit):
    expected = _result("climate spells", _file(tmp_path / "a.csv"))
    assert _result("climate spells", _file(tmp_path / "b.csv", {"P": unit})) == expected


def test_a_known_unit_in_parentheses_is_read_and_a_remark_is_not(tmp_path):
    expected = _result("climate spells", _file(tmp_path / "a.csv"))
    header = "{name} ({unit})"
    path = _file(tmp_path / "b.csv", {"P": "cm"}, lambda p: p / 10, header)
    assert _result("climate spells", path, precipitation_column="P (cm)") == expected
    path = _file(tmp_path / "c.csv", {"P": "1 m"}, header=header)
    assert _result("climate spells", path, precipitation_column="P (1 m)") == expected


@pytest.mark.parametrize("unit", ["K", "k", "degF", "F"])
def test_the_end_of_a_name_states_the_unit_of_a_temperature(tmp_path, unit):
    to_other = (lambda t: t + 273.15) if unit in "Kk" else (lambda t: t * 1.8 + 32)
    options = {f"{name.lower()}_column": f"{name}_{unit}" for name in TEMPERATURES}
    path = _file(
        tmp_path / "b.csv",
        dict.fromkeys(TEMPERATURES, unit),
        to_other,
        "{name}_{unit}",
    )
    assert _result("climate temperature", path, index="days", **options) == _result(
        "climate temperature", _file(tmp_path / "a.csv"), index="days"
    )


@pytest.mark.parametrize(
    ("unit", "factor"), [("cm", 0.1), ("mm_per_d", 1.0), ("m", 1.0), ("mean", 1.0)]
)
def test_the_end_of_a_name_states_the_unit_of_a_precipitation(tmp_path, unit, factor):
    path = _file(tmp_path / "b.csv", {"P": unit}, lambda p: p * factor, "{name}_{unit}")
    found = _result("climate spells", path, precipitation_column=f"P_{unit}")
    assert found == _result("climate spells", _file(tmp_path / "a.csv"))


@pytest.mark.parametrize("name", ["P_mm_per_h", "P_m_per_s"])
def test_a_rate_in_a_name_is_no_daily_sum(tmp_path, name):
    path = _file(tmp_path / "a.csv", {"P": name[2:]}, header="{name}_{unit}")
    with pytest.raises(InvalidParameterError) as caught:
        _result("climate spells", path, precipitation_column=name)
    assert caught.value.details["reason"] == "unit_mismatch"


@pytest.mark.parametrize(
    ("end", "factor"),
    [("kmh", 3.6), ("km_per_h", 3.6), ("kn", 900 / 463), ("m_per_s", 1.0)],
)
def test_the_end_of_a_name_states_the_unit_of_a_wind(tmp_path, end, factor):
    path = tmp_path / "w.csv"
    rows = [f"2024-01-01T0{hour}:00Z,{speed}" for hour, speed in enumerate([3, 6, 9])]
    path.write_text("\n".join([f"time,wind_speed_{end}", *rows]), encoding="utf-8")
    found = _result("wind speed", path, speed_column=f"wind_speed_{end}")
    assert found["tables"][0]["mean_m_per_s"] == pytest.approx(6 / factor)


def test_miles_per_hour_in_a_name_are_refused(tmp_path):
    path = tmp_path / "w.csv"
    path.write_text("time,v_mph\n2024-01-01T00:00Z,3\n", encoding="utf-8")
    with pytest.raises(InvalidParameterError) as caught:
        _result("wind speed", path, speed_column="v_mph")
    assert caught.value.details["reason"] == "unit_mismatch"


@pytest.mark.parametrize(
    ("command", "options", "column", "unit"),
    [
        ("climate precipitation", {"index": "sums"}, "P", "0.1 mm"),
        ("climate precipitation", {"index": "sums"}, "P", "mm/h"),
        ("climate temperature", {"index": "means"}, "Tmean", "0.1 °C"),
        ("climate snow", {}, "snow_cover", "kg/m2"),
    ],
)
def test_a_unit_that_does_not_convert_is_refused(
    tmp_path, command, options, column, unit
):
    path = _file(tmp_path / "a.csv", {column: unit})
    with pytest.raises(InvalidParameterError) as caught:
        _result(command, path, **options)
    details = caught.value.details
    assert details["reason"] == "unit_mismatch"
    assert (details["unit"], details["expected"]) == (unit, UNITS[column])
    assert details["column"] == f"{column} [{unit}]"


def test_the_unit_of_a_series_document_is_heeded(tmp_path):
    def series(unit: str, factor: float) -> Path:
        path = tmp_path / f"{unit.replace('/', '')}.json"
        document = {
            "schema": "hydrolog-series/1",
            "name": "A",
            "variable": "P",
            "unit": unit,
            "step": "day",
            "dates": DAYS.astype(str).tolist(),
            "values": np.round(SERIES["P"] * factor, 9).tolist(),
        }
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    expected = _result("climate spells", series("mm", 1.0))
    assert _result("climate spells", series("cm", 0.1)) == expected
    with pytest.raises(InvalidParameterError) as caught:
        _result("climate spells", series("m3/s", 1.0))
    assert caught.value.details["reason"] == "unit_mismatch"


def test_the_codes_of_a_gap_are_looked_for_in_the_unit_of_the_file(tmp_path):
    """A depth of 999 mm is 99.9 cm; 99999 mm is above every depth, a code."""
    path = tmp_path / "a.csv"
    rows = [
        f"{day},{depth}"
        for day, depth in zip(DAYS[:4], (980, 990, 999, 985), strict=True)
    ]
    path.write_text("date,snow_cover [mm]\n" + "\n".join(rows))
    assert _result("climate snow", path)["years"][0]["max_depth_cm"] == 99.9
    path.write_text("date,snow_cover [mm]\n2021-01-01,99999\n")
    with pytest.raises(InvalidParameterError) as caught:
        _result("climate snow", path)
    assert caught.value.details["reason"] == "gap_code"
    assert caught.value.details["value"] == 99999.0


WIND = "time,wind_speed [{speed}],wind_direction [{direction}],wind_gust [{gust}]\n" + (
    "\n".join(
        f"2024-01-01T{hour:02d}:00Z,{hour % 7 + 1},{hour * 15},9" for hour in range(24)
    )
)


@pytest.mark.parametrize(
    ("command", "changed"),
    [
        ("wind speed", {"speed": "mph"}),
        ("wind speed", {"gust": "deg"}),
        ("wind rose", {"direction": "rad"}),
        ("wind direction", {"direction": "rad"}),
    ],
)
def test_a_wind_in_a_unit_that_does_not_convert_is_refused(tmp_path, command, changed):
    path = tmp_path / "wind.csv"
    units = {"speed": "m/s", "direction": "deg", "gust": "m/s"}
    path.write_text(WIND.format(**units), encoding="utf-8")
    assert _result(command, path)
    path.write_text(
        WIND.format(**units | {"speed": "m s⁻¹", "direction": "°"}), encoding="utf-8"
    )
    assert _result(command, path)
    path.write_text(WIND.format(**units | changed), encoding="utf-8")
    with pytest.raises(InvalidParameterError) as caught:
        _result(command, path)
    assert caught.value.details["reason"] == "unit_mismatch"
    assert caught.value.details["unit"] == next(iter(changed.values()))


@pytest.mark.parametrize(
    ("unit", "metres_per_second"),
    [("km/h", 1000 / 3600), ("kn", 1852 / 3600), ("knots", 1852 / 3600)],
)
@pytest.mark.parametrize("command", ["wind rose", "wind speed", "wind direction"])
def test_a_wind_in_km_per_h_or_knots_gives_the_same_result(
    tmp_path, command, unit, metres_per_second
):
    """Speeds on the bounds of the Beaufort classes stay in their classes."""
    speeds = [0.3, 0.5, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7]

    def table(name: str, text: str, factor: float) -> Path:
        rows = [
            f"2024-01-01T{hour:02d}:00Z,{speed / factor!r},{hour * 15}"
            for hour, speed in enumerate(speeds)
        ]
        path = tmp_path / name
        header = f"time,wind_speed [{text}],wind_direction [deg]"
        path.write_text("\n".join([header, *rows]), encoding="utf-8")
        return path

    expected = _result(command, table("a.csv", "m/s", 1.0))
    assert _result(command, table("b.csv", unit, metres_per_second)) == expected


def test_a_separator_of_thousands_is_refused(tmp_path):
    path = tmp_path / "a.csv"
    path.write_text('date,P [mm]\n2021-01-01,12.5\n2021-01-02,"1,234"\n')
    with pytest.raises(InputDataError) as caught:
        _result("climate spells", path)
    assert caught.value.details["reason"] == "thousands_separator"
    assert caught.value.details["row"] == 2
    path.write_text("date;P [mm]\n2021-01-01;12,5\n2021-01-02;1,234\n")
    assert _result("climate spells", path)["period_years"] == 1
