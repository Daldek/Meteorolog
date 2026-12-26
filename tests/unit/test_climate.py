"""Meteorological statistics (``climate`` group).

Hand-computed sequences for each index, the WMO-No. 1203 rules on missing days, and
the ETCCDI counts of the fixture year 2021 (Zhang et al., 2011) counted directly from
the rows of ``tests/fixtures/meteo_daily.csv``.
"""

import csv
import math
from pathlib import Path

import numpy as np
import pytest
from szkarpawa import CalculationError, InputDataError, InvalidParameterError

from meteorolog.precipitation import precipitation_sums
from meteorolog.snow import snow_cover
from meteorolog.spells import precipitation_spells
from meteorolog.tool import TOOL

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "meteo_daily.csv"


def _days(first: str, count: int) -> list[str]:
    start = np.datetime64(first)
    return [str(start + np.timedelta64(n, "D")) for n in range(count)]


def _result(command: str, **options) -> dict:
    return TOOL.run_command(command, options).to_dict()["result"]


def test_a_refusal_names_the_column_and_the_years_as_they_were_given(tmp_path):
    path = tmp_path / "rain.csv"
    path.write_text("date,rain\n2020-01-01,1.0\n2020-01-02,-3.0\n", encoding="utf-8")
    with pytest.raises(InputDataError, match="row 2: rain = -3") as negative:
        _result(
            "climate precipitation",
            index="sums",
            input_file=str(path),
            precipitation_column="rain",
        )
    with pytest.raises(CalculationError, match="No value in the years from 2025$"):
        _result(
            "climate precipitation",
            index="sums",
            dates=["2020-01-01"],
            precipitation_mm=[1.0],
            years="2025-",
        )

    assert negative.value.details["column"] == "rain"


def _rows(year: int) -> list[dict[str, str]]:
    with FIXTURE.open(encoding="utf-8") as stream:
        return [row for row in csv.DictReader(stream) if row["year"] == str(year)]


def _numbers(rows: list[dict[str, str]], column: str) -> list[float]:
    return [float(row[column]) for row in rows]


class TestMonthlyRulesOfWmo1203:
    """Sums need every day; a counted accumulated total stands for its days."""

    @pytest.mark.parametrize(("missing", "january"), [(3, 25.0), (4, None)])
    def test_a_total_at_the_start_of_the_years_has_its_whole_length(
        self, missing, january
    ):
        """The days it covers in the year before were cut off with that year."""
        dates = np.arange("2019-01-01", "2021-01-01", dtype="datetime64[D]")
        values = np.zeros(dates.size)
        first = int(np.flatnonzero(dates == np.datetime64("2020-01-01"))[0])
        values[first - missing : first] = np.nan
        values[first] = 25.0
        flags = dates == np.datetime64("2020-01-01")

        whole = precipitation_sums(values, dates, accumulated=flags)
        year = precipitation_sums(
            values, dates, accumulated=flags, first_year=2020, last_year=2020
        )

        assert whole.years[1].months[0].total_mm == january
        assert year.years[0].months[0].total_mm == january

    def test_a_total_that_begins_the_record_covers_an_unknown_time(self):
        dates = np.arange("2020-01-01", "2020-03-01", dtype="datetime64[D]")
        values = np.zeros(dates.size)
        values[0] = 25.0
        flags = values > 0

        result = precipitation_sums(values, dates, accumulated=flags)

        assert [m.total_mm for m in result.years[0].months[:2]] == [None, 0.0]

    def test_a_month_with_a_missing_day_has_no_sum(self):
        dates = _days("2001-01-01", 31)
        values = [1.0] * 31
        values[10] = math.nan
        result = precipitation_sums(values, dates)
        assert result.years[0].months[0].total_mm is None

    def test_a_total_after_three_missing_days_stands_for_them(self):
        dates = _days("2001-01-01", 31)
        values = [1.0] * 31
        values[10:13] = [math.nan] * 3
        values[13] = 4.0  # the total of four days
        flags = [False] * 31
        flags[13] = True
        result = precipitation_sums(values, dates, accumulated=flags)
        assert result.years[0].months[0].total_mm == pytest.approx(31.0)

    def test_a_total_after_four_missing_days_does_not(self):
        dates = _days("2001-01-01", 31)
        values = [1.0] * 31
        values[10:14] = [math.nan] * 4
        values[14] = 5.0
        flags = [False] * 31
        flags[14] = True
        result = precipitation_sums(values, dates, accumulated=flags)
        assert result.years[0].months[0].total_mm is None

    def test_counts_are_scaled_and_missing_from_eleven_days(self):
        dates = _days("2001-04-01", 30)
        wet = [5.0 if day % 2 else 0.0 for day in range(30)]  # 15 wet days
        result = _result(
            "climate precipitation",
            index="days",
            dates=dates[3:],  # three absent days: 27 known, 14 of them wet
            precipitation_mm=wet[3:],
        )
        assert result["years"][0]["months"][3]["days"][0] == pytest.approx(14 / 27 * 30)
        many = wet.copy()
        many[0:11] = [math.nan] * 11
        days = TOOL.run_command(
            "climate precipitation",
            {"index": "days", "dates": dates[11:], "precipitation_mm": many[11:]},
        ).to_dict()["result"]
        assert days["years"][0]["months"][3]["days"][0] is None


class TestPrecipitationIndices:
    """Hand-computed sequences of the indices of ``climate precipitation``."""

    def test_the_normal_needs_eighty_percent_of_the_years_of_each_month(self):
        every = _days("2001-01-01", 1826)  # 2001-2005, 2004 a leap year
        dates = [day for n, day in enumerate(every) if n != 400]  # 2002-02-05 absent
        result = _result(
            "climate precipitation",
            index="sums",
            dates=dates,
            precipitation_mm=[1.0] * len(dates),
        )
        assert result["period"]["normal_mm"] == pytest.approx(365.25)
        assert result["period"]["normal_years"] == 4
        # 2002-02-05 and 2003-02-05 absent: February has sums in 3 of 5 years
        dates = [day for n, day in enumerate(every) if n not in (400, 765)]
        output = TOOL.run_command(
            "climate precipitation",
            {"index": "sums", "dates": dates, "precipitation_mm": [1.0] * len(dates)},
        )
        assert output.result.period.months[1].normal_mm is None
        assert output.result.period.normal_mm is None
        assert output.result.period.djf_normal_mm is None
        assert output.result.period.mam_normal_mm == pytest.approx(92.0)
        assert "normal_not_computed" in [item.code for item in output.notices]

    def test_annual_normal_is_the_sum_of_the_monthly_normals(self):
        """WMO-No. 1203 (2017), 4.3.3: annual normals from the monthly normals.

        2002-02-05 and 2003-03-12 absent: 3 of 5 years lack an annual sum, but every
        month has sums in 4 of 5 years, so every monthly normal and their sum exist
        (February 28.25 days of 1 mm, the others the days of the month).
        """
        every = _days("2001-01-01", 1826)
        dates = [day for n, day in enumerate(every) if n not in (400, 800)]
        output = TOOL.run_command(
            "climate precipitation",
            {"index": "sums", "dates": dates, "precipitation_mm": [1.0] * len(dates)},
        )
        period = output.result.period
        assert period.normal_mm == pytest.approx(365.25)
        assert period.normal_years == 4
        assert period.winter_normal_mm == pytest.approx(30 + 31 + 31 + 28.25 + 31 + 30)
        assert period.djf_normal_mm == pytest.approx(31 + 31 + 28.25)
        assert "normal_not_computed" not in [item.code for item in output.notices]

    def test_maxima_of_one_and_two_days_with_their_dates(self):
        dates = _days("2001-01-01", 365)
        values = [0.0] * 365
        values[100], values[101], values[200] = 20.0, 15.0, 30.0
        result = _result(
            "climate precipitation",
            index="maxima",
            dates=dates,
            precipitation_mm=values,
            durations_days=[2],
        )
        one, two = result["years"][0]["durations"]
        assert (one["sum_mm"], one["start_date"]) == (30.0, "2001-07-20")
        assert (two["sum_mm"], two["start_date"], two["end_date"]) == (
            35.0,
            "2001-04-11",
            "2001-04-12",
        )

    def test_intensity_heavy_and_days_of_a_known_year(self):
        dates = _days("2001-01-01", 365)
        values = [0.0] * 365
        for day in range(0, 360, 3):
            values[day] = float(day % 40) + 1.0  # 120 wet days of 1 to 40 mm
        days = _result(
            "climate precipitation",
            index="days",
            dates=dates,
            precipitation_mm=values,
            thresholds_mm=[1.0, 10.0, 20.0],
        )["years"][0]["days"]
        wet = [v for v in values if v >= 1.0]
        assert days == [
            120.0,
            float(sum(v >= 10 for v in wet)),
            float(sum(v >= 20 for v in wet)),
        ]
        intensity = _result(
            "climate precipitation",
            index="intensity",
            dates=dates,
            precipitation_mm=values,
        )["years"][0]
        assert intensity["sdii_mm"] == pytest.approx(sum(wet) / len(wet))
        heavy = _result(
            "climate precipitation", index="heavy", dates=dates, precipitation_mm=values
        )
        p95 = heavy["period"]["thresholds_mm"][0]
        ranked = sorted(wet)
        h = (len(ranked) + 1 / 3) * 0.95 + 1 / 3  # quantile type 8 by hand
        low = math.floor(h)
        expected = ranked[low - 1] + (h - low) * (ranked[low] - ranked[low - 1])
        assert p95 == pytest.approx(expected)
        above = sum(v for v in wet if v > p95)
        assert heavy["years"][0]["shares_percent"][0] == pytest.approx(
            100 * above / sum(wet)
        )


class TestSpells:
    """The run logic of Statystyk's ``series threshold-events`` on dry and wet days."""

    def test_spells_end_at_a_wet_day_and_at_a_missing_one(self):
        values = [0.0, 0.0, 5.0, 0.0, 0.0, 0.0, math.nan, 0.0, 2.0]
        result = precipitation_spells(values, _days("2001-01-01", 9))
        durations = [(s.start_date, s.duration_days, s.open_end) for s in result.spells]
        assert durations == [
            ("2001-01-01", 2, False),
            ("2001-01-04", 3, True),
            ("2001-01-08", 1, False),
        ]
        wet = precipitation_spells(values, _days("2001-01-01", 9), kind="wet")
        assert [s.duration_days for s in wet.spells] == [1, 1]


class TestTemperatureSnowHydrothermal:
    """Degree days, the snow season and the hydrothermal coefficient by hand."""

    def test_degree_days_of_eurostat(self):
        dates = _days("2001-01-01", 365)
        tmean = [10.0] * 365
        tmean[0], tmean[1] = 16.0, 15.0  # no heating on 16 °C, 3 on 15 °C
        year = _result(
            "climate temperature", index="degree_days", dates=dates, tmean_degc=tmean
        )["years"][0]
        assert year["heating_degree_days"] == pytest.approx(3.0 + 363 * 8.0)
        assert year["growing_degree_days"] == pytest.approx(11.0 + 10.0 + 363 * 5.0)

    def test_october_snow_starts_the_winter_it_belongs_to(self):
        dates = _days("2020-08-01", 365)
        depth = [0.0] * 365
        depth[87] = 3.0  # 27 October 2020
        depth[180] = 12.0  # 28 January 2021
        winter = _result("climate snow", dates=dates, snow_cover_cm=depth)["years"][0]
        assert winter["year"] == 2021
        assert (winter["first_date"], winter["last_date"]) == (
            "2020-10-27",
            "2021-01-28",
        )
        assert (winter["max_depth_cm"], winter["cover_days"]) == (12.0, 2.0)

    def test_the_short_months_of_a_winter_by_wmo_1203(self):
        dates = _days("2020-08-01", 3 * 365)  # the winters 2021, 2022 and 2023
        depth = np.zeros(len(dates))

        def missing(first: str, count: int, step: int = 1) -> None:
            for day in _days(first, (count - 1) * step + 1)[::step]:
                depth[dates.index(day)] = np.nan

        missing("2021-01-01", 11, step=2)  # 11 days, none in a row: too many
        missing("2022-03-10", 5)  # 5 in a row: too long a run
        missing("2022-12-01", 10, step=2)  # 10 days, none in a row: enough
        missing("2023-02-10", 4)  # 4 in a row: enough

        winters = snow_cover(
            np.array(dates, dtype="datetime64[D]"), snow_cover_cm=depth
        )

        assert [
            (winter.year, winter.complete, winter.short_months)
            for winter in winters.years
        ] == [(2021, False, [1]), (2022, False, [3]), (2023, True, [])]
        assert winters.period.incomplete_years == [2021, 2022]

    def test_short_months_follow_the_winter_order(self):
        dates = _days("2020-08-01", 365)
        depth = np.zeros(len(dates))
        for first in ("2020-10-01", "2020-12-01", "2021-05-01"):
            for day in _days(first, 15):
                depth[dates.index(day)] = np.nan

        (winter,) = snow_cover(
            np.array(dates, dtype="datetime64[D]"), snow_cover_cm=depth
        ).years

        assert winter.short_months == [10, 12, 5]

    def test_the_monthly_and_season_coefficients(self):
        dates = _days("2001-01-01", 365)
        tmean = [12.0] * 365
        rain = [0.0] * 365
        rain[120:151] = [2.0] * 31  # May: 62 mm at 12 °C
        year = _result(
            "climate hydrothermal", dates=dates, precipitation_mm=rain, tmean_degc=tmean
        )["years"][0]
        may = year["months"][1]
        assert may["coefficient"] == pytest.approx(10 * 62 / (12 * 31))
        # the season: the 183 days of April to September above 10 °C (Miś, 2026)
        assert year["season_coefficient"] == pytest.approx(10 * 62 / (12 * 183))
        assert year["season_days"] == 183


class TestEtccdiCountsOfTheFixtureYear:
    """FD, ID, SU, TR, R10mm, R20mm, CDD, CWD, PRCPTOT, SDII, R95pTOT of 2021."""

    def test_the_counts_equal_the_rows_of_the_file(self):
        rows = _rows(2021)
        assert len(rows) == 365
        tmax, tmin = _numbers(rows, "Tmax [degC]"), _numbers(rows, "Tmin [degC]")
        rain = _numbers(rows, "P [mm]")
        days = _result("climate temperature", index="days", input_file=str(FIXTURE))[
            "years"
        ]
        year = next(row for row in days if row["year"] == 2021)
        assert year["frost_days"] == sum(t < 0 for t in tmin)  # FD
        # the „dzień przymrozkowy” of the Słownik meteorologiczny and of IMGW-PIB
        assert year["freeze_thaw_days"] == sum(
            n < 0 < x for n, x in zip(tmin, tmax, strict=True)
        )
        assert year["ice_days"] == sum(t < 0 for t in tmax)  # ID
        assert year["summer_days"] == sum(t > 25 for t in tmax)  # SU
        assert year["hot_days"] == sum(t > 30 for t in tmax)
        assert year["tropical_nights"] == sum(t > 20 for t in tmin)  # TR
        counts = _result(
            "climate precipitation",
            index="days",
            input_file=str(FIXTURE),
            thresholds_mm=[10, 20],
        )["years"]
        assert next(r for r in counts if r["year"] == 2021)["days"] == [
            sum(p >= 10 for p in rain),  # R10mm
            sum(p >= 20 for p in rain),  # R20mm
        ]
        wet = [p for p in rain if p >= 1.0]
        intensity = _result(
            "climate precipitation", index="intensity", input_file=str(FIXTURE)
        )["years"]
        mine = next(r for r in intensity if r["year"] == 2021)
        assert mine["wet_day_total_mm"] == pytest.approx(sum(wet))  # PRCPTOT
        assert mine["sdii_mm"] == pytest.approx(sum(wet) / len(wet))  # SDII

        def longest(flags: list[bool]) -> int:
            best = run = 0
            for flag in flags:
                run = run + 1 if flag else 0
                best = max(best, run)
            return best

        for kind, flags in (
            ("dry", [p < 1 for p in rain]),
            ("wet", [p >= 1 for p in rain]),
        ):
            spells = _result("climate spells", input_file=str(FIXTURE), kind=kind)[
                "years"
            ]
            assert next(r for r in spells if r["year"] == 2021)[
                "max_duration_days"
            ] == longest(flags)  # CDD, CWD (no spell of 2021 crosses its ends)

    def test_r95ptot_with_the_percentile_of_the_period(self):
        heavy = _result("climate precipitation", index="heavy", input_file=str(FIXTURE))
        p95 = heavy["period"]["thresholds_mm"][0]
        rain = _numbers(_rows(2021), "P [mm]")
        wet = sum(p for p in rain if p >= 1)
        year = next(row for row in heavy["years"] if row["year"] == 2021)
        assert year["shares_percent"][0] == pytest.approx(
            100 * sum(p for p in rain if p > p95) / wet
        )


class TestYearsWithoutValuesAtTheEnds:
    """Whole years of missing days before or after the values change no result.

    An Obserwator export may begin or end with years whose every day is missing (a
    station's record padded to the exported period); each command reads the years with
    values, as from the file without those rows (they were an ``IndexError``).
    """

    FIRST, LAST = 2000, 2002
    """The years with values."""
    COMMANDS: tuple[tuple[str, dict[str, str]], ...] = (
        ("climate precipitation", {"index": "sums"}),
        ("climate spells", {}),
        ("climate spi", {}),
        ("climate temperature", {"index": "means"}),
        ("climate snow", {}),
        ("climate hydrothermal", {}),
    )

    def _export(self, path: Path, first: str, last: str) -> str:
        """Write an Obserwator daily export from ``first`` to ``last``; return its path.

        The days of the years ``FIRST`` to ``LAST`` have values that depend on the date
        alone; every other day is missing in every column.
        """
        rows = [
            "date,year,Tmax [degC],Tmax_flag,Tmin [degC],Tmin_flag,Tmean [degC],"
            "Tmean_flag,P [mm],P_flag,snow_cover [cm],snow_cover_flag,fresh_snow [cm],"
            "fresh_snow_flag"
        ]
        stop = np.datetime64(last) + np.timedelta64(1, "D")
        for day in np.arange(np.datetime64(first), stop):
            year = int(str(day)[:4])
            if not self.FIRST <= year <= self.LAST:
                rows.append(f"{day},{year}" + ",,missing" * 6)
                continue
            n = int((day - np.datetime64("2000-01-01")).astype(int))
            mean = round(8.0 + 12.0 * math.sin((n - 100) / 365.25 * 2 * math.pi), 1)
            rain = (n % 11) * 1.3 if n % 3 == 0 else 0.0
            snow = (n % 7) * 2.0 if mean < 0 else 0.0
            fresh = float(n % 3) if mean < -2 else 0.0
            values = (mean + 4.0, mean - 4.0, mean, rain, snow, fresh)
            rows.append(f"{day},{year}" + "".join(f",{v:.1f},value" for v in values))
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")
        return str(path)

    @pytest.mark.parametrize(
        "first, last",
        [
            pytest.param("1999-01-01", "2003-12-31", id="a-year-at-each-end"),
            pytest.param("1996-01-01", "2002-12-31", id="more-years-before-than-with"),
        ],
    )
    @pytest.mark.parametrize(
        "command, options", COMMANDS, ids=[name for name, _ in COMMANDS]
    )
    def test_the_result_is_that_of_the_years_with_values(
        self, tmp_path, command, options, first, last
    ):
        padded = self._export(tmp_path / "padded.csv", first, last)
        valued = self._export(tmp_path / "valued.csv", "2000-01-01", "2002-12-31")

        assert _result(command, **options, input_file=padded) == _result(
            command, **options, input_file=valued
        )


class TestErrors:
    """Errors of the operations, by registry code and reason."""

    def test_a_negative_precipitation_in_a_file_is_a_data_error(self, tmp_path):
        path = tmp_path / "bad.csv"
        path.write_text(
            "date,P [mm]\n2001-01-01,1.0\n2001-01-02,-2.0\n", encoding="utf-8"
        )
        with pytest.raises(InputDataError) as caught:
            TOOL.run_command(
                "climate precipitation", {"index": "sums", "input_file": str(path)}
            )
        assert caught.value.details["reason"] == "negative_value"

    @pytest.mark.parametrize("code", [99.0, 99.9, 999.9, 9999.0, -99.9, -999.0])
    def test_one_code_of_a_gap_in_a_temperature_is_refused(self, code):
        """No air was ever that warm or cold, so one occurrence is enough."""
        with pytest.raises(InvalidParameterError) as caught:
            _result(
                "climate temperature",
                index="days",
                dates=_days("2001-01-01", 4),
                tmax_degc=[1.0, code, 3.0, code],
                tmin_degc=[-1.0] * 4,
            )
        assert caught.value.details == {
            "option": "tmax_degc",
            "reason": "gap_code",
            "variable": "Tmax",
            "value": code,
            "count": 2,
            "first_row": 2,
            "first_date": "2001-01-02",
        }

    def test_a_code_below_0_in_a_file_is_a_gap_and_no_negative_depth(self, tmp_path):
        path = tmp_path / "snow.csv"
        path.write_text(
            "date,snow_cover [cm]\n2001-01-01,4\n2001-01-02,-999\n", encoding="utf-8"
        )
        with pytest.raises(InvalidParameterError) as caught:
            _result("climate snow", input_file=str(path))
        details = caught.value.details
        assert (details["reason"], details["column"]) == (
            "gap_code",
            "snow_cover [cm]",
        )

    @pytest.mark.parametrize(
        ("rain", "refused"),
        [
            ([0.0, 99.9, 12.0, 0.0, 4.0, 0.0], False),  # a day of heavy rain
            ([0.0, 99.9, 12.0, 99.9, 4.0, 0.0], False),  # two cannot be told
            ([99.9, 0.0, 99.9, 12.0, 0.0, 99.9], True),
            ([99.9, 0.0, 99.9, 0.0, 99.9, 70.0], True),  # heavy rain hides no code
            ([99.9, 61.0, 99.9, 50.0, 70.0, 99.9], False),  # beside heavy rain
            ([99.9, 95.0, 99.9, 98.0, 99.9, 105.0], False),  # no more than days alike
            ([99.8, 0.0, 99.8, 12.0, 0.0, 99.8], False),  # near a code is no code
            ([0.0, 999.9, 12.0, 0.0, 4.0, 0.0], True),  # nothing half as large
            ([0.0, 999.9, 520.0, 0.0, 4.0, 0.0], False),  # a cyclone
            ([0.0, 9999.0, 5200.0, 0.0, 4.0, 0.0], True),  # above the world's record
        ],
    )
    def test_a_precipitation_that_can_be_true_is_no_code(self, rain, refused):
        run = {"index": "sums", "dates": _days("2001-07-01", 6)}
        if not refused:
            assert _result("climate precipitation", **run, precipitation_mm=rain)
            return
        with pytest.raises(InvalidParameterError) as caught:
            _result("climate precipitation", **run, precipitation_mm=rain)
        assert caught.value.details["reason"] == "gap_code"

    def test_a_snow_cover_that_stays_at_99_cm_is_no_code(self, tmp_path):
        """More frequent than the depths near it, but it comes from one of them; the
        days without an observation between do not part them."""
        path = tmp_path / "snow.csv"
        depths = ["94", "", "99", "99", "99", "", "99"]
        rows = zip(_days("2001-02-01", 7), depths, strict=True)
        path.write_text(
            "date,snow_cover\n" + "".join(f"{d},{v}\n" for d, v in rows),
            encoding="utf-8",
        )
        years = _result("climate snow", input_file=str(path))["years"]
        assert years[0]["max_depth_cm"] == 99.0

    def test_too_few_wet_days_for_percentiles(self):
        with pytest.raises(CalculationError) as caught:
            TOOL.run_command(
                "climate precipitation",
                {
                    "index": "heavy",
                    "dates": _days("2001-01-01", 30),
                    "precipitation_mm": [5.0] * 30,
                },
            )
        assert caught.value.details["reason"] == "too_few_wet_days"

    @pytest.mark.parametrize("percentiles", [[100], [50, 100]])
    def test_percentile_100_is_refused_by_the_catalog(self, percentiles):
        """The declared range is the code's open interval (0, 100): the catalog
        refuses 100 before the operation runs."""
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "climate precipitation",
                {
                    "index": "heavy",
                    "dates": _days("2001-01-01", 30),
                    "precipitation_mm": [5.0] * 30,
                    "percentiles": percentiles,
                },
            )
        assert caught.value.code == "validation_error"
        assert caught.value.details["option"] == "percentiles"
        assert caught.value.details["reason"] == "out_of_range"
        assert caught.value.details["exclusive_maximum"] == 100
        assert caught.value.details["value"] == 100
        assert caught.value.details["index"] == len(percentiles) - 1

    def test_a_percentile_below_100_passes_the_catalog(self):
        command = TOOL.get_command("climate precipitation")
        options = TOOL.validate_command(
            command,
            {"index": "heavy", "input_file": str(FIXTURE), "percentiles": [99.9]},
        )
        assert options["percentiles"] == [99.9]
        schema = command.option("percentiles").json_schema(tool=TOOL.name)
        assert schema["items"]["exclusiveMaximum"] == 100
        assert "maximum" not in schema["items"]

    def test_a_period_without_values(self):
        with pytest.raises(CalculationError) as caught:
            TOOL.run_command(
                "climate spells",
                {"input_file": str(FIXTURE), "years": "1990-1991"},
            )
        assert caught.value.details["reason"] == "no_values_in_period"

    def test_range_needs_both_extremes(self):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "climate temperature",
                {"index": "range", "dates": ["2001-01-01"], "tmax_degc": [3.0]},
            )
        assert caught.value.details["option"] == "tmin_degc"
