"""Documents in the old and in the present field names are read alike (DAT-1.1)."""

from __future__ import annotations

import datetime as dt
import json
from importlib import resources

import numpy as np
import pytest
from jsonschema import Draft202012Validator

from meteorolog._climate import year_of, year_start
from meteorolog.tool import TOOL

DAYS = [str(dt.date(2023, 1, 1) + dt.timedelta(days=day)) for day in range(365)]
SERIES = {
    "schema": "hydrolog-series/1",
    "name": "Warszawa — P",
    "variable": "P",
    "unit": "mm",
    "step": "day",
    "dates": DAYS,
    "values": [float(day % 7) for day in range(365)],
}
FORMS = {
    "old": {"station": "352200375"},
    "present": {
        "provider": "IMGW",
        "station_code": "352200375",
        "interval": {"known": False},
    },
    "both": {"station": "352200375", "station_code": "352200375"},
}
WIND = {
    "times": ["2024-07-01T00:00Z", "2024-07-01T01:00Z", "2024-07-01T02:00Z"],
    "speed_m_per_s": [3.0, 5.0, 8.0],
    "direction_deg": [0.0, 90.0, 200.0],
}


def _precipitation(tmp_path, document):
    path = tmp_path / "warszawa.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    options = {"input_file": str(path), "index": "sums"}
    return TOOL.run_command("climate precipitation", options)


def _codes(result):
    return [notice.code for notice in result.notices]


@pytest.mark.parametrize("form", FORMS)
def test_a_series_in_either_form_gives_the_same_result(tmp_path, form):
    plain = _precipitation(tmp_path, SERIES)

    result = _precipitation(tmp_path, {**SERIES, **FORMS[form]})

    assert result.to_dict()["result"] == plain.to_dict()["result"]
    assert result.notices == plain.notices


def test_an_unknown_field_is_passed_over_and_named(tmp_path):
    document = {**SERIES, "statoin": "352200375"}

    alone = _precipitation(tmp_path, document)
    handed_off = _precipitation(
        tmp_path, {"schema": "nogat-handoff/1", "payload": document}
    )

    said = [n.details for n in alone.notices if n.code == "unknown_field"]
    assert said == [{"fields": ["statoin"]}]
    # A program wrote a hand-off: its next version may add a field (DAT-6.1).
    assert "unknown_field" not in _codes(handed_off)
    assert handed_off.to_dict()["result"] == alone.to_dict()["result"]


class TestTimesWithoutAZone:
    """DAT-3.2: read as UTC, and the result says so."""

    @staticmethod
    def _speed(tmp_path, zones):
        rows = [
            f"{time[:-1]}{zone},{speed}"
            for time, speed, zone in zip(
                WIND["times"], WIND["speed_m_per_s"], zones, strict=True
            )
        ]
        path = tmp_path / "wind.csv"
        path.write_text("\n".join(["time,wind_speed", *rows]), encoding="utf-8")
        return TOOL.run_command("wind speed", {"input_file": str(path)})

    def test_in_a_file(self, tmp_path):
        zoned = self._speed(tmp_path, ("Z", "Z", "+00:00"))

        assumed = self._speed(tmp_path, ("Z", "", ""))

        assert "assumed_utc" not in _codes(zoned)
        assert assumed.to_dict()["result"] == zoned.to_dict()["result"]
        said = [n.details for n in assumed.notices if n.code == "assumed_utc"]
        assert said == [{"column": "time", "count": 2}]

    def test_in_an_option(self):
        times = [time[:-1] for time in WIND["times"]]

        result = TOOL.run_command("wind rose", {**WIND, "times": times})

        said = [n.details for n in result.notices if n.code == "assumed_utc"]
        assert said == [{"column": "times", "count": 3}]

    def test_a_date_of_a_daily_series_has_no_zone_to_miss(self, tmp_path):
        assert "assumed_utc" not in _codes(_precipitation(tmp_path, SERIES))


RENAMED = {
    "calm_ms": "calm_m_per_s",
    "class_bounds_ms": "class_bounds_m_per_s",
}


def test_the_schema_of_the_rose_takes_both_forms():
    name = "meteorolog-wind-rose-1.schema.json"
    text = (resources.files("meteorolog") / "schemas" / name).read_text("utf-8")
    validator = Draft202012Validator(json.loads(text))
    written = TOOL.run_command("wind rose", WIND).to_dict()["result"]

    assert set(RENAMED) <= set(written)
    validator.validate(written)
    present = {RENAMED.get(name, name): value for name, value in written.items()}
    validator.validate(present)
    del present["calm_m_per_s"]
    assert not validator.is_valid(present)


def test_the_hydrological_year_is_statystyks():
    """DAT-3.4; the snow season keeps its own first month, August."""
    dates = np.array(["2023-10-31", "2023-11-01", "2024-08-01"], dtype="datetime64[D]")

    assert year_of(dates, "hydrological").tolist() == [2023, 2024, 2024]
    assert year_of(dates, "snow_season").tolist() == [2024, 2024, 2025]
    assert year_of(dates, "calendar").tolist() == [2023, 2023, 2024]
    assert str(year_start(2024, "hydrological")) == "2023-11-01"
    assert str(year_start(2024, "snow_season")) == "2023-08-01"
