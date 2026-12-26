"""The command line keeps the convention of the ecosystem (Nogat AGI §3, AGI-3.21).

The checks are Nogat's reference module, ``szkarpawa.nogat_cli``, which runs the program
as a user does.
"""

import sys
from pathlib import Path

import pytest
from szkarpawa.nogat_cli import CHECKS, Program, problems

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


PROGRAM = Program(
    tool="meteorolog",
    argv=(sys.executable, "-m", "meteorolog.cli"),
    call=(*RANGE, *DAYS, "--tmin-degc", "15,12"),
    single=("--index", "range"),
    missing_file=(*RANGE, "--input-file", "none.csv"),
    write=(*ROSE, *SPEEDS, "--output", "rose.svg"),
    waits={"box": "no command takes a box"},
)


@pytest.mark.parametrize("check", CHECKS)
def test_the_program_keeps_the_convention(check):
    if check in PROGRAM.waits:
        pytest.skip(PROGRAM.waits[check])
    assert problems(PROGRAM, check) == []
