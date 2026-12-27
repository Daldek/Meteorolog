"""The group ``wind``: the rose counted by hand, the tables, the drawing, the errors.

``tests/fixtures/wind_rose_counted.csv`` holds sixteen observations in Obserwator's
sub-daily layout chosen to be counted by hand: north as 0 and as 360, directions on
and just below the edges of 16 sectors (11.25, 348.75, 191.25), speeds on and just
below the bounds of the Beaufort classes and of the calm threshold, a calm without a
direction, a speed without a direction and a direction without a speed. With the
defaults (16 sectors, the Beaufort classes from 0.5 m/s, calms below 0.5 m/s):

======  =====  ======  =========================  ======  =====
row     speed  dir.    counted as                 sector  class
======  =====  ======  =========================  ======  =====
1       3.0    0       north                      0       1
2       3.0    360     north                      0       1
3       3.0    11.24   below the edge             0       1
4       3.0    11.25   on the edge                1       1
5       3.0    348.75  on the edge                0       1
6       3.0    348.74  below the edge             15      1
7       0.4    90      a calm                     -       -
8       0.0    (none)  a calm                     -       -
9       0.5    90      the threshold: no calm     4       0
10      1.6    180     on a bound                 8       1
11      1.59   180     below the bound            8       0
12      32.7   270     the open last class        12      11
13      (none) 270     missing                    -       -
14      5.0    (none)  missing                    -       -
15      8.0    191.25  on the edge (July)         9       4
16      7.99   191.24  below it (July)            8       3
======  =====  ======  =========================  ======  =====
"""

import math
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import pytest
from szkarpawa import (
    CalculationError,
    ConflictError,
    InputDataError,
    InvalidParameterError,
)

from meteorolog import run_command
from meteorolog._rose_svg import MARK_PATHS
from meteorolog.wind import speed_classes, table_groups, wind_direction, wind_rose

FIXTURES = Path(__file__).parents[1] / "fixtures"
COUNTED = str(FIXTURES / "wind_rose_counted.csv")
TEN_MINUTES = str(FIXTURES / "wind_10min.csv")
SVG = "{http://www.w3.org/2000/svg}"


def _rose(**options):
    return run_command("wind rose", **options).to_dict()


def _hours(count: int, start: str = "2024-07-01T00:00Z") -> list[str]:
    first = np.datetime64(start.rstrip("Z"), "s")
    return [f"{first + np.timedelta64(hour, 'h')}Z" for hour in range(count)]


def test_the_rose_counts_sectors_classes_and_calms_as_by_hand():
    table = _rose(input_file=COUNTED)["result"]["tables"][0]

    nonzero = {
        (sector, cls): count
        for sector, row in enumerate(table["counts"])
        for cls, count in enumerate(row)
        if count
    }
    assert nonzero == {
        (0, 1): 4,
        (1, 1): 1,
        (15, 1): 1,
        (4, 0): 1,
        (8, 0): 1,
        (8, 1): 1,
        (8, 3): 1,
        (9, 4): 1,
        (12, 11): 1,
    }
    assert (table["total"], table["missing"], table["calm_count"]) == (14, 2, 2)
    assert table["class_counts"] == [2, 7, 0, 1, 1, 0, 0, 0, 0, 0, 0, 1]
    assert table["prevailing_sector"] == 0
    assert table["prevailing_direction_deg"] == 0.0
    assert table["calm_share"] == pytest.approx(2 / 14, rel=1e-15)
    assert table["shares"][0][1] == pytest.approx(4 / 14, rel=1e-15)
    assert math.fsum(table["sector_shares"]) + table["calm_share"] == pytest.approx(
        1.0, rel=1e-15
    )


def _variable(function):
    """Eight hours: a direction, a calm, four variable winds, two gaps."""
    nan = math.nan
    return function(
        [time.rstrip("Z") for time in _hours(8)],
        [3.0, 5.0, 0.2, 2.0, 2.0, 1.0, 4.0, nan],
        [90.0, 90.0, nan, nan, nan, nan, nan, 180.0],
        direction_variable=[0, 1, 1, 1, 1, 1, 0, nan],
    ).to_dict()["tables"]


def test_a_variable_wind_is_counted_apart_and_not_missing():
    (rose,) = _variable(wind_rose)
    (direction,) = _variable(wind_direction)

    # The direction beside the 1 of the second hour is not read; the third is a calm.
    assert rose["sector_counts"][4] == sum(rose["sector_counts"]) == 1
    assert (rose["calm_count"], rose["variable_count"], rose["missing"]) == (1, 4, 2)
    assert rose["total"] == 6
    assert rose["variable_share"] == pytest.approx(4 / 6, rel=1e-15)
    shares = [*rose["sector_shares"], rose["calm_share"], rose["variable_share"]]
    assert math.fsum(shares) == pytest.approx(1.0, rel=1e-15)
    assert math.fsum(rose["class_shares"]) == math.fsum(rose["sector_shares"])
    assert (direction["count"], direction["calm_count"]) == (1, 1)
    assert (direction["variable_count"], direction["missing"]) == (4, 2)
    assert direction["calm_share"] == rose["calm_share"]
    assert direction["prevailing_share"] == 1.0


def test_a_file_without_the_variable_column_counts_as_before(tmp_path: Path):
    text = Path(COUNTED).read_text(encoding="utf-8")
    table = _rose(input_file=COUNTED)["result"]["tables"][0]
    assert (table["variable_count"], table["variable_share"]) == (0, 0.0)

    # The row with a speed and no direction, now known to be a variable wind.
    lines = [line for line in text.splitlines() if not line.startswith("#")]
    header, rows = lines[0], lines[1:]
    names = [name.partition(" [")[0] for name in header.split(",")]
    speed, blows = names.index("wind_speed"), names.index("wind_direction")
    file = tmp_path / "wind.csv"
    out = [f"{header},wind_variable [0/1]"]
    for row in rows:
        cells = row.split(",")
        varied = cells[speed] not in ("", "0.0") and not cells[blows]
        out.append(f"{row},{int(varied)}")
    file.write_text("\n".join(out) + "\n", encoding="utf-8")
    drawing = tmp_path / "rose.svg"

    found = _rose(input_file=str(file))["result"]["tables"][0]
    _rose(input_file=str(file), output=str(drawing))

    assert (found["variable_count"], found["missing"]) == (1, table["missing"] - 1)
    assert found["counts"] == table["counts"]
    assert "variable direction" in drawing.read_text(encoding="utf-8")


@pytest.mark.parametrize("command", ["wind rose", "wind direction"])
def test_a_variable_wind_is_0_or_1(command):
    with pytest.raises(InvalidParameterError) as error:
        run_command(
            command,
            times=_hours(2),
            speed_m_per_s=[3.0, 4.0],
            direction_deg=[90.0, 90.0],
            direction_variable=[0, 0.5],
        )
    assert error.value.details["option"] == "direction_variable"
    assert error.value.details["index"] == 1


def test_the_classes_start_at_the_calm_threshold():
    result = _rose(input_file=COUNTED)["result"]

    assert result["calm_m_per_s"] == 0.5
    assert result["class_bounds_m_per_s"] == [
        0.5, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7,
    ]  # fmt: skip
    assert speed_classes([1.0, 2.0], 0.5) == [0.5, 1.0, 2.0]
    assert speed_classes([0.0, 0.3, 0.6], 0.3) == [0.3, 0.6]


def test_eight_sectors_centre_north_on_sector_zero():
    table = _rose(input_file=COUNTED, sectors=8)["result"]["tables"][0]

    # North spans 337.5 to 22.5: rows 1 to 6 all fall in it.
    assert table["sector_counts"][0] == 6
    assert sum(table["sector_counts"]) == 12


def test_a_season_pools_its_months_over_the_years():
    times = ["2023-12-31T23:00Z", "2024-01-01T00:00Z", "2024-02-29T23:00Z"]
    times += ["2024-03-01T00:00Z", "2024-12-01T00:00Z"]
    result = _rose(
        times=times,
        speed_m_per_s=[2.0, 3.0, 4.0, 5.0, 6.0],
        direction_deg=[90.0, 90.0, 90.0, 90.0, 90.0],
        by="season",
    )["result"]

    assert [(t["season"], t["total"]) for t in result["tables"]] == [
        ("DJF", 4),
        ("MAM", 1),
    ]
    assert (result["first_year"], result["last_year"]) == (2023, 2024)


def test_the_tables_of_years_and_months_follow_the_calendar_in_utc():
    stamps = np.array(
        ["2023-12-31T23:30:00", "2024-01-01T00:00:00", "2024-07-15T12:00:00"],
        dtype="datetime64[s]",
    )

    years = [(key.year, rows.tolist()) for key, rows in table_groups(stamps, "year")]
    months = [(key.month, rows.tolist()) for key, rows in table_groups(stamps, "month")]

    assert years == [(2023, [0]), (2024, [1, 2])]
    assert months == [(1, [1]), (7, [2]), (12, [0])]


def test_an_offset_is_read_as_its_utc_instant():
    result = _rose(
        times=["2024-01-01T00:30+01:00", "2024-01-01T01:00+01:00"],
        speed_m_per_s=[3.0, 4.0],
        direction_deg=[10.0, 20.0],
        by="year",
    )["result"]

    assert [t["year"] for t in result["tables"]] == [2023, 2024]
    assert result["first_time"] == "2023-12-31T23:30:00Z"


def test_a_table_whose_every_observation_is_missing_is_left_out_with_a_notice(
    tmp_path: Path,
):
    path = tmp_path / "wind.csv"
    path.write_text(
        "time,wind_speed [m/s],wind_direction [deg]\n"
        "2023-06-01T00:00:00Z,,\n"
        "2024-06-01T00:00:00Z,4.0,201\n",
        encoding="utf-8",
    )

    envelope = _rose(input_file=str(path), by="year")

    assert [t["year"] for t in envelope["result"]["tables"]] == [2024]
    assert envelope["result"]["tables_left_out"] == [2023]
    assert [(n["code"], n["details"]) for n in envelope["notices"]] == [
        ("groups_left_out", {"by": "year", "tables": [2023]})
    ]


def test_the_direction_statistics_leave_the_calms_out():
    result = run_command("wind direction", input_file=COUNTED).to_dict()["result"]
    table = result["tables"][0]

    assert (table["count"], table["calm_count"], table["missing"]) == (12, 2, 2)
    assert table["prevailing_sector"] == 0
    assert table["prevailing_share"] == pytest.approx(4 / 12, rel=1e-15)
    assert 0.0 <= table["steadiness"] <= 1.0
    assert 0.0 <= table["mean_resultant_length"] <= 1.0


def test_opposed_winds_of_equal_speed_have_no_steadiness():
    table = run_command(
        "wind direction",
        times=_hours(2),
        speed_m_per_s=[5.0, 5.0],
        direction_deg=[90.0, 270.0],
    ).to_dict()["result"]["tables"][0]

    assert table["steadiness"] == pytest.approx(0.0, abs=1e-15)
    assert table["resultant_speed_m_per_s"] == pytest.approx(0.0, abs=1e-14)
    assert table["mean_speed_m_per_s"] == 5.0


def test_a_table_of_calms_only_has_no_direction():
    table = run_command(
        "wind direction",
        times=_hours(2),
        speed_m_per_s=[0.2, 0.0],
        direction_deg=[0, 90],
    ).to_dict()["result"]["tables"][0]

    assert (table["count"], table["calm_count"], table["calm_share"]) == (0, 2, 1.0)
    assert table["prevailing_sector"] is None
    assert table["resultant_direction_deg"] is None


def test_the_weibull_fit_leaves_the_calms_out():
    rng = np.random.default_rng(20261207)
    speeds = np.round(rng.weibull(2.0, 3000) * 6.0, 2).clip(0.01).tolist()
    plain = run_command(
        "wind speed", times=_hours(3000), speed_m_per_s=speeds
    ).to_dict()
    calmer = run_command(
        "wind speed", times=_hours(3100), speed_m_per_s=[*speeds, *([0.0] * 100)]
    ).to_dict()

    fit = plain["result"]["tables"][0]["weibull"]
    with_calms = calmer["result"]["tables"][0]["weibull"]
    assert with_calms["shape_k"] == pytest.approx(fit["shape_k"], rel=1e-12)
    assert with_calms["scale_c_m_per_s"] == pytest.approx(
        fit["scale_c_m_per_s"], rel=1e-12
    )
    assert with_calms["count"] == fit["count"] == 3000
    assert fit["shape_k"] == pytest.approx(2.0, rel=0.05)
    assert fit["scale_c_m_per_s"] == pytest.approx(6.0, rel=0.05)


def test_a_table_without_two_different_speeds_has_no_weibull_fit():
    envelope = run_command(
        "wind speed", times=_hours(3), speed_m_per_s=[4.0, 4.0, 0.0], by="month"
    ).to_dict()

    assert envelope["result"]["tables"][0]["weibull"] is None
    assert [(n["code"], n["details"]) for n in envelope["notices"]] == [
        ("weibull_not_fitted", {"by": "month", "tables": [7]})
    ]


def test_the_speed_statistics_of_a_table():
    table = run_command(
        "wind speed",
        times=_hours(5),
        speed_m_per_s=[2.0, 4.0, 6.0, 8.0, 3.0],
        gust_m_per_s=[3.0, 6.0, 9.0, 16.0, 20.0],
        thresholds_m_per_s=[4.0, 8.5],
        percentiles=[50.0, 100.0],
        air_density_kg_per_m3=1.0,
    ).to_dict()["result"]["tables"][0]

    assert (table["count"], table["missing"]) == (5, 0)
    assert table["mean_m_per_s"] == pytest.approx(4.6, rel=1e-15)
    assert table["std_m_per_s"] == pytest.approx(math.sqrt(5.8), rel=1e-14)
    assert (table["max_m_per_s"], table["max_time"]) == (8.0, "2024-07-01T03:00:00Z")
    assert table["percentiles_m_per_s"] == [4.0, 8.0]
    assert table["threshold_shares"] == [0.6, 0.0]
    # 0.5 * 1.0 * (8 + 64 + 216 + 512 + 27) / 5 = 82.7 W/m²
    assert table["power_density_w_per_m2"] == pytest.approx(82.7, rel=1e-14)
    # The highest gust is beside 3 m/s; the factor takes only the mean speeds above
    # 4 m/s, 9/6 and 16/8, not 6/4.
    assert (table["gust_max_m_per_s"], table["gust_max_time"]) == (
        20.0,
        "2024-07-01T04:00:00Z",
    )
    assert table["gust_factor_pairs"] == 2
    assert table["gust_factor"] == pytest.approx((1.5 + 2.0) / 2, rel=1e-15)


def _codes(envelope):
    return [item["code"] for item in envelope["notices"]]


def test_a_gust_below_its_mean_speed_is_left_out_and_counted():
    envelope = run_command(
        "wind speed",
        times=_hours(5),
        speed_m_per_s=[5.0, 6.0, 8.0, 3.0, 5.0],
        gust_m_per_s=[7.5, 0.0, 7.9, 0.0, 5.0],
    ).to_dict()
    table = envelope["result"]["tables"][0]

    # 7.5 / 5 and 5 / 5; 3 m/s is no strong wind, so its gust of 0 is not counted.
    assert table["gust_factor"] == pytest.approx(1.25, rel=1e-15)
    assert (table["gust_factor_pairs"], table["gust_below_mean"]) == (2, 2)
    assert (table["gust_count"], table["gust_max_m_per_s"]) == (5, 7.9)
    found = {item["code"]: item["details"] for item in envelope["notices"]}
    assert found == {
        "gust_below_mean": {"by": "period", "tables": ["period"], "count": 2},
        "gust_period_unknown": {"step_minutes": 60.0},
    }


def test_only_impossible_gusts_leave_no_gust_factor():
    envelope = run_command(
        "wind speed", times=_hours(2), speed_m_per_s=[5.0, 6.0], gust_m_per_s=[0.0, 0.0]
    ).to_dict()
    table = envelope["result"]["tables"][0]

    assert (table["gust_factor"], table["gust_factor_pairs"]) == (None, 0)
    assert _codes(envelope) == ["gust_below_mean"]


def test_a_ten_minute_series_with_a_gap_has_known_gust_periods():
    times = [f"2024-07-01T{hour:02d}:{m}0Z" for hour in (0, 5) for m in range(6)]
    envelope = run_command(
        "wind speed", times=times, speed_m_per_s=[5.0] * 12, gust_m_per_s=[7.0] * 12
    ).to_dict()

    assert "gust_period_unknown" not in _codes(envelope)


def test_the_weibull_fit_counts_the_zeros_it_leaves_out():
    fit = run_command(
        "wind speed", times=_hours(5), speed_m_per_s=[0.0, 2.0, 0.0, 4.0, 3.0]
    ).to_dict()["result"]["tables"][0]["weibull"]

    assert (fit["count"], fit["zero_count"]) == (3, 2)


_SPEEDS = [4.0, 5.5, 8.0, 6.2, 7.1, 4.4, 5.0, 6.6]


@pytest.mark.parametrize("code", [999.9, 999.0, 99999.999])
@pytest.mark.parametrize("command", ["wind rose", "wind speed", "wind direction"])
def test_one_code_of_a_gap_in_the_speeds_is_refused(command, code):
    options = {"times": _hours(8), "speed_m_per_s": [*_SPEEDS[:3], code, *_SPEEDS[4:]]}
    if command != "wind speed":
        options["direction_deg"] = [200.0] * 8

    with pytest.raises(InvalidParameterError) as caught:
        run_command(command, **options)

    assert caught.value.details == {
        "option": "speed_m_per_s",
        "reason": "gap_code",
        "variable": "wind_speed",
        "value": code,
        "count": 1,
        "first_row": 4,
        "first_time": "2024-07-01T03:00:00Z",
    }


def test_a_code_of_a_gap_in_a_file_names_its_column(tmp_path):
    path = tmp_path / "wind.csv"
    rows = [f"{t},{v},-999" for t, v in zip(_hours(8), _SPEEDS, strict=True)]
    path.write_text("\n".join(["time,wind_speed [m/s],wind_gust [m/s]", *rows]))

    with pytest.raises(InvalidParameterError) as caught:
        run_command("wind speed", input_file=str(path))

    details = caught.value.details
    assert (details["reason"], details["column"]) == ("gap_code", "wind_gust [m/s]")
    assert (details["value"], details["count"]) == (-999.0, 8)


def test_a_speed_a_storm_can_have_is_a_code_only_when_it_repeats():
    """99.9 m/s is below the highest gust measured, 113.2 m/s."""
    storm = [60.0, 75.0, 99.9, 88.0, 99.9, 99.9, 80.0, 61.0]
    table = run_command("wind speed", times=_hours(8), speed_m_per_s=storm).to_dict()
    assert table["result"]["tables"][0]["max_m_per_s"] == 99.9

    gusts = [9.0, 99.9, 12.0, 99.9, 11.0, 8.0, 99.9, 10.0]
    with pytest.raises(InvalidParameterError) as caught:
        run_command(
            "wind speed", times=_hours(8), speed_m_per_s=_SPEEDS, gust_m_per_s=gusts
        )
    assert (caught.value.details["option"], caught.value.details["count"]) == (
        "gust_m_per_s",
        3,
    )


@pytest.mark.parametrize("command", ["wind rose", "wind direction"])
def test_directions_in_tens_are_named_per_table(command):
    """July in tens of degrees but for a calm, August with a direction of 45."""
    series = {
        "times": [
            *_hours(4),
            "2024-08-01T00:00Z",
            "2024-08-01T01:00Z",
        ],
        "speed_m_per_s": [3.0, 4.0, 5.0, 0.1, 3.0, 4.0],
        "direction_deg": [350.0, 10.0, 360.0, 33.0, 45.0, 90.0],
        "by": "month",
    }
    for sectors, most, fewest in ((16, 3, 2), (8, 5, 4)):
        notices = run_command(command, **series, sectors=sectors).to_dict()["notices"]
        assert [(item["code"], item["details"]) for item in notices] == [
            (
                "directions_in_tens",
                {
                    "by": "month",
                    "tables": [7],
                    "sectors": sectors,
                    "most": most,
                    "fewest": fewest,
                },
            )
        ]
    assert run_command(command, **series, sectors=36).to_dict()["notices"] == []


def _stepped(*parts: tuple[str, str, int]) -> dict[str, list]:
    """Return a wind of 4 and 8 m/s from each start to each end by its step [min]."""
    times = [
        str(time) + "Z"
        for start, end, step in parts
        for time in np.arange(start, end, step, dtype="datetime64[m]")
    ]
    count = len(times)
    return {
        "times": times,
        "speed_m_per_s": [4.0 + 4.0 * (n % 2) for n in range(count)],
        "direction_deg": [n * 7.0 % 360 for n in range(count)],
    }


def _step_changes(command: str, wind: dict[str, list], by: str) -> list[dict]:
    if command == "wind speed":
        wind = {name: wind[name] for name in ("times", "speed_m_per_s")}
    notices = run_command(command, **wind, by=by).to_dict()["notices"]
    return [item["details"] for item in notices if item["code"] == "step_changes"]


@pytest.mark.parametrize("command", ["wind rose", "wind speed", "wind direction"])
@pytest.mark.parametrize(
    ("by", "tables"), [("period", ["period"]), ("year", [2024]), ("season", ["DJF"])]
)
def test_a_step_that_changes_is_told(command, by, tables):
    """Hourly in December and January, every 10 minutes in February."""
    wind = _stepped(("2023-12-01", "2024-02-01", 60), ("2024-02-01", "2024-03-01", 10))
    assert _step_changes(command, wind, by) == [
        {
            "by": by,
            "tables": tables,
            "shortest_step_min": 10.0,
            "longest_step_min": 60.0,
            "first_change": "2024-02",
        }
    ]
    assert _step_changes(command, wind, "month") == []


@pytest.mark.parametrize(
    "parts",
    [
        [("2023-12-01", "2023-12-20", 60), ("2024-01-15", "2024-03-01", 60)],
        # a month with a few observations of a failing gauge shows no step
        [("2023-12-01", "2024-01-01", 60), ("2024-01-03", "2024-01-20", 4000)],
        [("2024-01-01", "2024-01-01T05:00", 60)],
    ],
)
def test_gaps_are_no_other_step(parts):
    assert _step_changes("wind speed", _stepped(*parts), "period") == []


def test_the_ten_minute_export_reads_its_gusts_and_lines():
    envelope = run_command("wind speed", input_file=TEN_MINUTES).to_dict()
    table = envelope["result"]["tables"][0]

    assert table["count"] == 288
    assert table["gust_count"] == 288
    assert envelope["attribution"][0].startswith("Źródło danych: Český")


# --- the drawing --------------------------------------------------------------------


def test_the_drawing_is_svg_with_the_providers_lines_and_the_same_bytes_twice(
    tmp_path: Path,
):
    first, second = tmp_path / "a" / "rose.svg", tmp_path / "rose.svg"
    one = _rose(input_file=TEN_MINUTES, by="month", output=str(first))
    _rose(input_file=TEN_MINUTES, by="month", output=str(second))

    data = first.read_bytes()
    root = ElementTree.fromstring(data)
    texts = [element.text or "" for element in root.iter(f"{SVG}text")]
    table = one["result"]["tables"][0]
    cells = sum(1 for row in table["shares"] for share in row if share > 0)
    assert data == second.read_bytes()
    assert root.tag == f"{SVG}svg"
    assert len(root.findall(f".//{SVG}path")) == cells + MARK_PATHS
    assert "November" in texts
    assert any(text.startswith("Źródło danych: Český") for text in texts)
    assert "Dane ČHMÚ zostały przetworzone" in texts
    assert b"\r" not in data and b' id="' not in data
    assert one["result"]["files"][0]["status"] == "written"


def test_check_plans_the_write_and_writes_nothing(tmp_path: Path):
    target = tmp_path / "rose.svg"

    plan = _rose(input_file=COUNTED, output=str(target), check=True)

    assert plan["check"] is True
    assert plan["result"]["targets"][0]["action"] == "write"
    assert not target.exists()


def test_an_existing_drawing_is_replaced_only_with_force(tmp_path: Path):
    target = tmp_path / "rose.svg"
    target.write_text("old", encoding="utf-8")

    with pytest.raises(ConflictError):
        _rose(input_file=COUNTED, output=str(target))
    planned = _rose(input_file=COUNTED, output=str(target), check=True)
    replaced = _rose(input_file=COUNTED, output=str(target), force=True)

    assert planned["result"]["targets"][0]["action"] == "conflict"
    assert replaced["result"]["files"][0]["status"] == "replaced"
    assert target.read_text(encoding="utf-8").startswith("<svg")


def test_the_drawing_must_not_replace_the_input(tmp_path: Path):
    copy = tmp_path / "wind.csv"
    copy.write_bytes(Path(COUNTED).read_bytes())

    with pytest.raises(InvalidParameterError):
        _rose(input_file=str(copy), output=str(copy), force=True)

    assert copy.read_bytes() == Path(COUNTED).read_bytes()


# --- the errors -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("options", "option", "reason"),
    [
        (
            {"times": ["2024-01-01T01:00Z", "2024-01-01T01:00Z"]},
            "times",
            "times_not_increasing",
        ),
        ({"speed_m_per_s": [3.0, -0.1]}, "speed_m_per_s", "out_of_range"),
        ({"direction_deg": [10.0, 360.5]}, "direction_deg", "out_of_range"),
        ({"speed_m_per_s": [3.0]}, "speed_m_per_s", "length_mismatch"),
        ({"sectors": 12}, "sectors", "not_allowed"),
        ({"speed_column": "wind_speed"}, "speed_column", "conflict"),
        (
            {"class_bounds_m_per_s": [0.0, 3.0, 2.0]},
            "class_bounds_m_per_s",
            "not_increasing",
        ),
    ],
    ids=[
        "times",
        "negative-speed",
        "direction",
        "length",
        "sectors",
        "column",
        "bounds",
    ],
)
def test_a_wrong_inline_option_is_named(options, option, reason):
    given = {
        "times": ["2024-01-01T00:00Z", "2024-01-01T01:00Z"],
        "speed_m_per_s": [3.0, 4.0],
        "direction_deg": [10.0, 20.0],
        **options,
    }

    with pytest.raises(InvalidParameterError) as caught:
        _rose(**given)

    assert (caught.value.details["option"], caught.value.details["reason"]) == (
        option,
        reason,
    )


def test_a_wrong_value_of_a_file_names_its_row_and_column(tmp_path: Path):
    path = tmp_path / "wind.csv"
    lines = Path(COUNTED).read_text(encoding="utf-8").splitlines()
    lines[3] = lines[3].replace(",11.24,", ",400,")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    with pytest.raises(InputDataError) as caught:
        _rose(input_file=str(path))

    details = caught.value.details
    assert (details["reason"], details["row"], details["column"]) == (
        "out_of_range",
        3,
        "wind_direction [deg]",
    )


def test_a_period_without_a_speed_is_a_calculation_error():
    with pytest.raises(CalculationError) as caught:
        _rose(input_file=COUNTED, years="2025-")

    assert caught.value.details["reason"] == "no_values_in_period"
    assert caught.value.details["available"] == [2024, 2024]


@pytest.mark.parametrize("function", [wind_rose, wind_direction])
def test_a_table_of_variable_winds_alone_is_counted(function):
    """They are observations of a wind without one direction, not missing ones."""
    nan = float("nan")
    found = function(
        ["2024-07-01T00", "2024-07-01T01", "2024-08-01T00", "2024-09-01T00"],
        [1.0, 1.5, 2.0, 2.0],
        [nan, nan, 90.0, nan],
        direction_variable=[1.0, 1.0, 0.0, 0.0],
        by="month",
    )
    july, august = found.tables
    assert (july.month, july.variable_count, july.calm_count, july.missing) == (
        7,
        2,
        0,
        0,
    )
    assert july.calm_share == 0.0
    assert july.prevailing_sector is None
    assert august.variable_count == 0
    assert found.tables_left_out == [9]
