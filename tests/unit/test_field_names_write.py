"""Results carry the present names of the data model (Nogat DAT-4.1, DAT-7.1)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import pytest
from szkarpawa import InvalidParameterError

from meteorolog.tool import TOOL
from tests.unit.test_field_names_read import SERIES, WIND

ROOT = Path(__file__).resolve().parents[2]
OLD_ENDING = re.compile(r"_(c|ms|kgm3|wm2)$")


def _names(value: Any) -> set[str]:
    if isinstance(value, dict):
        return {*value, *(name for item in value.values() for name in _names(item))}
    if isinstance(value, list):
        return {name for item in value for name in _names(item)}
    return set()


@pytest.mark.parametrize("command", TOOL.commands(), ids=lambda c: c.name)
def test_no_result_of_an_example_has_a_field_of_the_old_form(command, monkeypatch):
    if not command.function.startswith("meteorolog."):
        pytest.skip("a command of the framework")
    monkeypatch.chdir(ROOT)
    for example in command.examples:
        if any(option.writes and option.name in example for option in command.options):
            continue
        result = TOOL.run_command(command, dict(example)).to_dict()["result"]
        assert not {name for name in _names(result) if OLD_ENDING.search(name)}


def test_the_fields_of_the_wind_end_in_their_units():
    speeds = [2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0]
    times = [f"2024-07-01T{hour:02d}:00Z" for hour in range(len(speeds))]
    options = {"times": times, "speed_m_per_s": speeds}

    envelope = TOOL.run_command("wind speed", options).to_dict()

    assert envelope["computation_version"] == 4
    (table,) = envelope["result"]["tables"]
    assert table["mean_m_per_s"] == 6.5
    assert table["power_density_w_per_m2"] > 0
    assert {"scale_c_m_per_s", "shape_k"} <= set(table["weibull"])


@pytest.mark.parametrize(
    ("command", "options"),
    [
        ("wind rose", {**WIND, "calm_ms": 0.5}),
        ("climate temperature", {"index": "days", "frost_tmin_c": 0.0}),
        ("climate temperature", {"index": "means", "first_year": 2020}),
    ],
)
def test_the_options_of_the_former_convention_are_gone(command, options):
    with pytest.raises(InvalidParameterError) as caught:
        TOOL.run_command(command, options)

    assert caught.value.details["reason"] == "unknown_option"


@pytest.mark.parametrize("form", ["csv", "series"])
def test_the_envelope_says_what_the_input_holds(tmp_path, form):
    path = tmp_path / ("p.csv" if form == "csv" else "p.json")
    if form == "csv":
        rows = zip(SERIES["dates"], SERIES["values"], strict=True)
        text = "\n".join(["date,P [mm]", *(f"{day},{value}" for day, value in rows)])
        known = {}
    else:
        text = json.dumps({**SERIES, "provider": "IMGW", "station": "352200375"})
        known = {"provider": "IMGW", "station_code": "352200375"}
    path.write_text(text, encoding="utf-8")
    options = {"input_file": str(path), "index": "sums"}

    envelope = TOOL.run_command("climate precipitation", options).to_dict()

    assert envelope["provenance"]["inputs"] == [
        {
            "option": "input_file",
            **known,
            "variable": "P",
            "unit": "mm",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    ]
