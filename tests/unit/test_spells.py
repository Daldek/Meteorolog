"""The list filter of ``climate spells`` and the period fields of spells and snow.

``min_duration_days`` shortens the list of spells only: the yearly and period
summaries are those of every spell, as CDD and CWD of the ETCCDI (Zhang et al., 2011)
have no minimum duration.
"""

import json
from pathlib import Path

import numpy as np
import pytest
from szkarpawa.exceptions import InvalidParameterError

from meteorolog.spells import precipitation_spells
from meteorolog.tool import TOOL

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "meteo_daily.csv"


def _days(first: str, count: int) -> list[str]:
    start = np.datetime64(first)
    return [str(start + np.timedelta64(n, "D")) for n in range(count)]


def _result(command: str, **options) -> dict:
    return TOOL.run_command(command, options).to_dict()["result"]


def _without_list(result: dict) -> str:
    rest = {
        key: value
        for key, value in result.items()
        if key not in ("spells", "min_duration_days")
    }
    return json.dumps(rest, sort_keys=True)


class TestMinDurationDays:
    """Only the list is filtered; the summaries take every spell."""

    @pytest.mark.parametrize(
        ("kind", "threshold_mm"), [("dry", 1.0), ("wet", 1.0), ("wet", 0.1)]
    )
    def test_the_list_shrinks_and_the_summaries_stay(self, kind, threshold_mm):
        options = {
            "input_file": str(FIXTURE),
            "kind": kind,
            "threshold_mm": threshold_mm,
        }
        every = _result("climate spells", **options)
        long = _result("climate spells", **options, min_duration_days=5)
        assert every["min_duration_days"] == 1
        assert long["min_duration_days"] == 5
        assert long["spells"] == [s for s in every["spells"] if s["duration_days"] >= 5]
        assert 0 < len(long["spells"]) < len(every["spells"]) == every["n_spells"]
        assert _without_list(long) == _without_list(every)

    def test_a_minimum_above_every_spell_leaves_an_empty_list(self):
        every = _result("climate spells", input_file=str(FIXTURE))
        none = _result(
            "climate spells",
            input_file=str(FIXTURE),
            min_duration_days=every["max_duration_days"] + 1,
        )
        assert none["spells"] == []
        assert _without_list(none) == _without_list(every)

    @pytest.mark.parametrize("value", [0, -3])
    def test_below_one_is_a_validation_error(self, value):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "climate spells",
                {"input_file": str(FIXTURE), "min_duration_days": value},
            )
        assert caught.value.code == "validation_error"
        assert caught.value.details["option"] == "min_duration_days"

    @pytest.mark.parametrize("value", [0, 1.5, True])
    def test_the_library_refuses_anything_but_an_integer_of_at_least_one(self, value):
        with pytest.raises(InvalidParameterError, match="min_duration_days"):
            precipitation_spells(
                [0.0, 2.0], _days("2001-01-01", 2), min_duration_days=value
            )


class TestSpellFields:
    """The fields of a spell, of a year and of the period, by hand."""

    def test_a_complete_year_and_an_incomplete_one(self):
        dates = _days("2001-01-01", 365 + 31)
        rain = [5.0] * len(dates)
        for first, count in ((9, 5), (59, 5), (151, 1), (365 + 19, 1)):
            rain[first : first + count] = [0.0] * count  # 10 Jan, 1 Mar, 1 Jun 2001
        result = _result(
            "climate spells", dates=dates, precipitation_mm=rain, min_duration_days=2
        )
        assert (result["n_spells"], result["max_duration_days"]) == (4, 5)
        assert [
            (s["start_date"], s["end_date"], s["duration_days"])
            for s in result["spells"]
        ] == [("2001-01-10", "2001-01-14", 5), ("2001-03-01", "2001-03-05", 5)]
        full, partial = result["years"]
        assert full == {
            "year": 2001,
            "complete": True,
            "n_spells": 3,
            "max_duration_days": 5,
            "max_start_date": "2001-01-10",  # the first of two equally long
            "max_end_date": "2001-01-14",
            "spells_10_days": 0,
            "spells_15_days": 0,
            "spells_20_days": 0,
        }
        assert (partial["year"], partial["complete"]) == (2002, False)
        assert partial["max_duration_days"] is None
        period = result["period"]
        assert period["n_years"] == 1
        assert period["mean_max_duration_days"] == 5.0
        assert period["mean_n_spells"] == 3.0
        assert [c["count"] for c in period["classes"][:4]] == [1, 0, 0, 2]

    def test_a_spell_over_new_year_counts_whole_in_the_year_it_ends(self):
        """ECA&D ATBD v11 p. 20 and climdex.pcic (``spells.can.span.years``)."""
        dates = _days("2001-01-01", 2 * 365)
        rain = [5.0] * len(dates)
        rain[353 : 365 + 10] = [0.0] * 22  # 20 December 2001 to 10 January 2002
        rain[100:105] = [0.0] * 5  # 11-15 April 2001
        result = _result("climate spells", dates=dates, precipitation_mm=rain)
        assert [s["year"] for s in result["spells"]] == [2001, 2002]
        first, second = result["years"]
        assert (first["n_spells"], first["max_duration_days"]) == (1, 5)
        assert (second["n_spells"], second["max_duration_days"]) == (1, 22)
        assert (second["max_start_date"], second["spells_20_days"]) == (
            "2001-12-20",
            1,
        )

    def test_a_year_inside_a_longer_spell_has_no_longest_spell(self):
        dates = _days("2001-12-31", 1 + 365 + 1)  # to 1 January 2003
        result = precipitation_spells([0.0] * len(dates), dates)
        year = next(row for row in result.years if row.year == 2002)
        assert (year.complete, year.n_spells, year.max_duration_days) == (True, 0, None)


class TestSnowPeriod:
    def test_an_incomplete_winter_is_listed_and_left_out(self):
        dates = _days("2020-08-01", 365 + 61)  # to 30 September 2021
        depth = [0.0] * len(dates)
        depth[180] = 12.0  # 28 January 2021
        depth[400] = 30.0  # 5 September 2021, winter 2022: incomplete
        period = _result("climate snow", dates=dates, snow_cover_cm=depth)["period"]
        assert period["n_years"] == 1
        assert period["incomplete_years"] == [2022]
        assert period["max_depth_cm"] == 12.0  # not the 30 cm of winter 2022


def _snow_period(winters: int, cover: list[tuple[str, str]]) -> dict:
    """``climate snow`` over complete winters from 1 August 2019, 5 cm on each span."""
    stop = np.datetime64(f"{2019 + winters}-08-01")
    dates = _days("2019-08-01", int((stop - np.datetime64("2019-08-01")).astype(int)))
    days = np.array(dates, dtype="datetime64[D]")
    depth = np.zeros(days.size)
    for first, last in cover:
        depth[(days >= np.datetime64(first)) & (days <= np.datetime64(last))] = 5.0
    return _result("climate snow", dates=dates, snow_cover_cm=depth.tolist())["period"]


class TestSnowMedianDaysOfLeapSeasons:
    """A calendar date is the same day of the season in every winter.

    The oracle is the calendar: the median of one winter is its own date; that of
    several is the middle date by hand. 29 February counts as 28 February.
    """

    def test_a_leap_winter_keeps_its_last_day(self):
        period = _snow_period(1, [("2019-12-10", "2020-04-15")])
        assert (period["median_first_day"], period["median_last_day"]) == (
            "12-10",
            "04-15",
        )

    def test_the_same_winter_a_year_later(self):
        period = _snow_period(2, [("2020-12-10", "2021-04-15")])
        assert period["n_years"] == 2
        assert period["years_without_cover"] == 1
        assert (period["median_first_day"], period["median_last_day"]) == (
            "12-10",
            "04-15",
        )

    def test_a_first_day_in_march_of_a_leap_winter(self):
        period = _snow_period(1, [("2020-03-05", "2020-03-07")])
        assert (period["median_first_day"], period["median_last_day"]) == (
            "03-05",
            "03-07",
        )

    def test_the_middle_of_leap_and_common_winters(self):
        period = _snow_period(
            3,
            [
                ("2019-12-01", "2020-04-15"),
                ("2020-12-01", "2021-04-10"),
                ("2021-12-01", "2022-04-20"),
            ],
        )
        assert period["median_last_day"] == "04-15"

    def test_an_even_count_takes_the_day_between(self):
        # 1 March of 2020 and 3 March of 2021: 2 March lies between them.
        period = _snow_period(
            2, [("2019-12-01", "2020-03-01"), ("2020-12-01", "2021-03-03")]
        )
        assert period["median_last_day"] == "03-02"

    def test_29_february_counts_as_28_february(self):
        period = _snow_period(1, [("2020-02-29", "2020-02-29")])
        assert (period["median_first_day"], period["median_last_day"]) == (
            "02-28",
            "02-28",
        )

    def test_the_latest_last_day_is_the_latest_date_of_the_season(self):
        period = _snow_period(
            2, [("2019-12-01", "2020-03-10"), ("2020-12-01", "2021-03-11")]
        )
        assert period["latest_last_date"] == "2021-03-11"
