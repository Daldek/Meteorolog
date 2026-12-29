"""A few values of a call must not keep a server busy for hours or fill its memory.

Each limit is at least five times the largest use known. The tests pin both sides, what
a client of the server is refused and what still runs, and that the command line and
Python have no such limit: there the computer is the caller's own.
"""

import datetime as dt

import pytest

pytest.importorskip("starlette")

from starlette.testclient import TestClient  # noqa: E402
from szkarpawa.server import create_app  # noqa: E402

from meteorolog.tool import TOOL  # noqa: E402


def days(count):
    start = dt.date(1900, 1, 1)
    return [(start + dt.timedelta(i)).isoformat() for i in range(count)]


CENTURY = {
    "dates": days(36_525),
    "precipitation_mm": [float(i * 7919 % 31) for i in range(36_525)],
}
FAR = {"dates": ["0001-01-01", "9999-12-30"], "precipitation_mm": [1.0, 2.0]}
MANY = [float(i) for i in range(1, 368)]

UNLIMITED = (
    "climate precipitation",
    {
        "dates": days(730),
        "precipitation_mm": [float(i % 31) for i in range(730)],
        "index": "days",
        "thresholds_mm": MANY,
    },
    "thresholds_mm",
)
REFUSED = [
    UNLIMITED,
    ("climate spells", FAR, "dates"),
    ("climate spi", FAR, "dates"),
    (
        "climate precipitation",
        {**CENTURY, "index": "maxima", "durations_days": list(range(1, 368))},
        "durations_days",
    ),
    (
        "climate precipitation",
        {**CENTURY, "index": "days", "thresholds_mm": MANY},
        "thresholds_mm",
    ),
    (
        "climate precipitation",
        {**CENTURY, "index": "heavy", "percentiles": [v / 4 for v in MANY]},
        "percentiles",
    ),
]
LARGE = [
    ("climate spells", CENTURY),
    (
        "climate precipitation",
        {**CENTURY, "index": "maxima", "durations_days": [1, 2, 3, 5, 10, 30, 90]},
    ),
    (
        "climate precipitation",
        {**CENTURY, "index": "days", "thresholds_mm": MANY[:100]},
    ),
]


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    """A client of the tool's server, whose runs its worker process computes."""
    app = create_app(TOOL, workers=1, request_limit=10_000)
    with TestClient(app, base_url="http://localhost") as made:
        yield made


def post(client, command, options):
    """Return the answer of the server to a call."""
    return client.post(f"/api/v1/{command.replace(' ', '/')}", json=options)


@pytest.mark.parametrize(("command", "options", "option"), REFUSED)
def test_a_client_that_asks_for_too_much_work_is_refused(
    client, command, options, option
):
    answer = post(client, command, options)

    details = answer.json()["details"]
    assert answer.status_code == 400
    assert (details["option"], details["reason"]) == (option, "too_much_work")
    assert details["count"] > details["maximum"]


@pytest.mark.parametrize(("command", "options"), LARGE)
def test_the_largest_realistic_call_still_runs(client, command, options):
    answer = post(client, command, options)

    assert (answer.status_code, answer.json()["status"]) == (200, "ok")


def test_on_the_own_computer_there_is_no_limit():
    command, options, _ = UNLIMITED

    assert TOOL.run_command(command, options).to_dict()["status"] == "ok"
