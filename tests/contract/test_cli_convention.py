"""The command line keeps the convention of the ecosystem (Nogat AGI §3, AGI-3.21).

The checks are Nogat's reference module, ``szkarpawa.nogat_cli``, which runs the program
as a user does.
"""

import sys
from pathlib import Path

import pytest
from szkarpawa.nogat_cli import CHECKS, OldName, Program, problems

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FILE = ("--input-file", str(FIXTURES / "meteo_daily.csv"))
DAYS = ("--dates", "2024-07-01,2024-07-02", "--tmax-degc", "31.5,28")
RANGE = ("climate", "temperature", "--index", "range")
MEANS = ("climate", "temperature", "--index", "means", *FILE)
INSTANTS = ("--times", "2024-07-01T00:00Z,2024-07-01T01:00Z")
DATES = ("--dates", "2024-07-01,2024-07-02")
SPEED = ("wind", "speed", *INSTANTS)
ROSE = ("wind", "rose", *INSTANTS, "--direction-deg", "270,90")
SPEEDS = ("--speed-m-per-s", "3.2,5.8")


def _old(call: tuple[str, ...], old: str, value: str, unit: str) -> OldName:
    """Return a call by an old name, ``old`` of a flag that now ends in ``unit``."""
    stem = old.rpartition("-")[0]
    return OldName((*call, old, value), old, f"{stem}-{unit}")


PROGRAM = Program(
    tool="meteorolog",
    argv=(sys.executable, "-m", "meteorolog.cli"),
    call=(*RANGE, *DAYS, "--tmin-degc", "15,12"),
    single=("--index", "range"),
    missing_file=(*RANGE, "--input-file", "none.csv"),
    write=(*ROSE, *SPEEDS, "--output", "rose.svg"),
    old_names=(
        OldName(
            (*MEANS, "--first-year", "2020"),
            "--first-year",
            "--years",
            (*MEANS, "--years", "2020-"),
        ),
        OldName(
            (*MEANS, "--last-year", "2022"),
            "--last-year",
            "--years",
            (*MEANS, "--years", "-2022"),
        ),
        OldName(
            (*MEANS, "--reference-first-year", "2020"),
            "--reference-first-year",
            "--reference-years",
            (*MEANS, "--reference-years", "2020-"),
        ),
        OldName(
            (*MEANS, "--reference-last-year", "2022"),
            "--reference-last-year",
            "--reference-years",
            (*MEANS, "--reference-years", "-2022"),
        ),
        _old((*RANGE, *DAYS), "--tmin-c", "15,12", "degc"),
        _old((*RANGE, *DATES, "--tmin-degc", "15,12"), "--tmax-c", "31.5,28", "degc"),
        _old((*MEANS[:-2], *DATES), "--tmean-c", "20,21", "degc"),
        *(
            _old(("climate", "temperature", "--index", "days", *FILE), old, "1", "degc")
            for old in (
                *("--frost-tmin-c", "--ice-tmax-c", "--summer-tmax-c"),
                *("--hot-tmax-c", "--tropical-tmin-c"),
            )
        ),
        *(
            _old((*RANGE[:-1], "degree_days", *FILE), old, value, "degc")
            for old, value in (
                ("--growing-base-c", "6"),
                ("--heating-base-c", "20"),
                ("--heating-limit-c", "12"),
            )
        ),
        _old(SPEED, "--speed-ms", "3.2,5.8", "m-per-s"),
        _old((*SPEED, *SPEEDS), "--gust-ms", "5,9", "m-per-s"),
        _old((*SPEED, *SPEEDS), "--thresholds-ms", "3,5", "m-per-s"),
        _old((*SPEED, *SPEEDS), "--gust-factor-min-speed-ms", "3", "m-per-s"),
        _old((*SPEED, *SPEEDS), "--air-density-kgm3", "1.2", "kg-per-m3"),
        _old((*ROSE, *SPEEDS), "--calm-ms", "0.3", "m-per-s"),
        _old((*ROSE, *SPEEDS), "--class-bounds-ms", "0.5,2", "m-per-s"),
    ),
    waits={"box": "no command takes a box"},
)


@pytest.mark.parametrize("check", CHECKS)
def test_the_program_keeps_the_convention(check):
    if check in PROGRAM.waits:
        pytest.skip(PROGRAM.waits[check])
    assert problems(PROGRAM, check) == []
