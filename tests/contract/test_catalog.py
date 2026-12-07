"""Contract tests of Meteorolog's commands in the catalog (AGI-2, AGI-4, Nogat CMP-2.9).

Meteorolog's commands are those of its groups ``climate`` and ``wind``; the groups
``config`` and ``commands`` are Szkarpawa's and tested there. Each command is named
after its group and verb: its result document ``meteorolog-<group>-<verb>/1``, whose
schema the package ships, and its operation ``meteorolog.operations.<group>_<verb>``
(``operation_id`` ``meteorolog_<group>_<verb>``, which Szkarpawa's ``Command`` checks);
it starts at computation version 1 (CMP-2.9); and its examples, at least one per
command (which ``Command`` requires), are valid calls that run offline from the
repository root, their output files moved into a scratch directory, to a result
holding the excerpt that the catalog publishes (``example_results``); the result of an
example with ``check`` is the plan of its writes.
"""

from __future__ import annotations

import math
from importlib import resources
from pathlib import Path
from typing import Any

import pytest
from szkarpawa import Command

from meteorolog.tool import TOOL

ROOT = Path(__file__).resolve().parents[2]
"""The repository root, which the examples name their input files from."""
SHIPPED = resources.files("meteorolog") / "schemas"
COMMANDS = tuple(c for c in TOOL.commands() if c.function.startswith("meteorolog."))
"""The catalog without Szkarpawa's groups ``config`` and ``commands``."""
EXAMPLES = [
    pytest.param(command, number, id=f"{command.name}#{number}")
    for command in COMMANDS
    for number in range(len(command.examples))
]
RELATIVE_TOLERANCE = 1e-5


def contains(actual: Any, excerpt: Any, path: str = "result") -> list[str]:
    """List how ``excerpt`` is not contained in ``actual`` (empty when it is).

    Containment: a mapping is a subset of the actual mapping, a list is a prefix of
    the actual list, numbers are equal within a relative tolerance of ``1e-5`` and
    everything else is equal.
    """
    if isinstance(excerpt, dict):
        if not isinstance(actual, dict):
            return [f"{path}: expected an object, got {type(actual).__name__}"]
        problems: list[str] = []
        for key, value in excerpt.items():
            if key not in actual:
                problems.append(f"{path}.{key}: missing")
            else:
                problems += contains(actual[key], value, f"{path}.{key}")
        return problems
    if isinstance(excerpt, list):
        if not isinstance(actual, list):
            return [f"{path}: expected a list, got {type(actual).__name__}"]
        if len(actual) < len(excerpt):
            return [f"{path}: {len(actual)} items, excerpt has {len(excerpt)}"]
        problems = []
        for index, value in enumerate(excerpt):
            problems += contains(actual[index], value, f"{path}[{index}]")
        return problems
    if isinstance(excerpt, bool) or excerpt is None or isinstance(excerpt, str):
        return (
            []
            if actual == excerpt and type(actual) is type(excerpt)
            else [f"{path}: {actual!r} != {excerpt!r}"]
        )
    if isinstance(actual, bool) or not isinstance(actual, int | float):
        return [f"{path}: {actual!r} is not a number"]
    if math.isclose(actual, excerpt, rel_tol=RELATIVE_TOLERANCE, abs_tol=0.0):
        return []
    return [f"{path}: {actual!r} != {excerpt!r}"]


def _scratch_example(command: Command, number: int, directory: Path) -> dict[str, Any]:
    """The example with its output paths moved into ``directory``."""
    example = dict(command.examples[number])
    for option in command.options:
        if option.writes and option.name in example:
            example[option.name] = str(directory / Path(str(example[option.name])).name)
    return example


@pytest.fixture
def repository_root(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run from the repository root: examples name their input files relative to it."""
    monkeypatch.chdir(ROOT)


def test_the_commands_of_both_groups_are_found():
    assert {"climate precipitation", "wind rose"} <= {c.name for c in COMMANDS}


@pytest.mark.parametrize("command", COMMANDS, ids=lambda command: command.name)
def test_the_names_follow_the_group_and_the_verb(command: Command):
    group, verb = command.name.split(" ")

    assert command.result_schema == f"meteorolog-{group}-{verb}/1"
    assert command.function == f"meteorolog.operations.{group}_{verb}".replace("-", "_")


@pytest.mark.parametrize("command", COMMANDS, ids=lambda command: command.name)
def test_the_computation_version_is_the_first(command: Command):
    """Meteorolog 0.1.0 is the first release of its commands (CMP-2.9)."""
    assert command.computation_version == 1


def test_every_result_document_has_a_shipped_schema():
    shipped = {
        entry.name for entry in SHIPPED.iterdir() if entry.name.endswith(".schema.json")
    }

    assert shipped == {
        command.result_schema.replace("/", "-") + ".schema.json" for command in COMMANDS
    }


@pytest.mark.usefixtures("repository_root")
@pytest.mark.parametrize(("command", "number"), EXAMPLES)
def test_every_example_is_a_valid_call(command: Command, number: int):
    example = dict(command.examples[number])

    validated = TOOL.validate_command(command, example)

    assert {name: validated[name] for name in example} == example


@pytest.mark.usefixtures("repository_root")
@pytest.mark.parametrize(("command", "number"), EXAMPLES)
def test_the_example_runs_to_the_excerpt_the_catalog_publishes(
    command: Command, number: int, tmp_path: Path
):
    example = _scratch_example(command, number, tmp_path)
    envelope = TOOL.run_command(command, example).to_dict()

    expected = TOOL.schema("plan") if example.get("check") else command.result_schema
    assert envelope["status"] == "ok"
    assert envelope["result"]["schema"] == expected
    assert contains(envelope["result"], dict(command.example_results[number])) == []
