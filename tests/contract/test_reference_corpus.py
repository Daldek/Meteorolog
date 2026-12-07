"""The reference corpus of Meteorolog's commands (Nogat CMP-2.9).

``tests/reference/<group>/<verb>.json`` holds, for each command, the options of its
cases and the canonical result or error each gave when it was recorded: the catalog
examples (``example-<n>``), which for the commands of the group ``climate`` are the
inputs of Hydrolog 0.12.0's ``meteo`` commands, and cases that reach the command's
other branches (every value of its choice options, inline and file inputs, periods,
its errors). The files a case reads are in ``tests/reference/<group>/<verb>/``, the
working directory of its run (:mod:`szkarpawa.testing.corpus`).
:func:`test_reference_corpus` runs every case and fails, naming the command, when a
result changed while the command's ``computation_version`` stayed: a value that is not
a float differs, or a float differs by more than its case's bound times
``max(1, |a|, |b|)``.

The bound is 1e-12, and 1e-6 for a case whose code path runs an iterative solver: its
record carries ``"iterative": "<the solver and what it solves>"``, set by the author
of the case and reviewed with it (Szkarpawa 0.3). Flag a case only when its own run
enters the solver; a case of the same command that takes a closed form stays
unflagged. A flagged case writes no file: the bytes of a file, its ``sha256`` and
``size_bytes``, would carry the solver's last digits, so the writing of each command
is covered by a case without a solver. On x86-64 the cases run on OpenBLAS's Haswell
kernels on one thread (:mod:`tests`).

The check runs on Linux only (:data:`RECORDING_PLATFORM`), where the corpus is recorded
(the priority platform, Nogat ECO-097): elsewhere the separators of the paths of the
written files differ, which is no change of a computation.

Record a new command, the cases of a raised ``computation_version``, or a dependency
update whose results all pass the check, with::

    uv run python -m tests.contract.test_reference_corpus ["<group> <verb>" ...]

(every command when none is named), which keeps the names, options and ``iterative``
flags of the recorded cases; a new command starts from its catalog examples. To add a
case, append ``{"name": ..., "options": {...}, "canonical": {}, "sha256": ""}`` (and
its ``iterative``) to the command's file, its files under ``<group>/<verb>/``, and
record the command.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Final

import pytest
from szkarpawa.testing import corpus

from meteorolog.tool import TOOL

REFERENCE: Final = Path(__file__).parents[1] / "reference"
"""The corpus: ``tests/reference``."""
RECORDING_PLATFORM: Final = "linux"
"""The ``sys.platform`` the corpus is recorded and checked on."""


@pytest.mark.skipif(
    sys.platform != RECORDING_PLATFORM,
    reason=(
        "the corpus is recorded and checked on Linux (Nogat ECO-097): elsewhere the "
        "path separators of written files differ, which are no change of a computation"
    ),
)
def test_reference_corpus() -> None:
    corpus.assert_corpus(TOOL, REFERENCE)


def record(commands: Sequence[str] = ()) -> list[Path]:
    """Record the cases of ``commands`` (every command when empty) as the test runs.

    Parameters
    ----------
    commands : sequence of str, optional
        Catalog names, e.g. ``"wind rose"``.

    Returns
    -------
    list of pathlib.Path
        The corpus files written.

    Raises
    ------
    RuntimeError
        Outside Linux, where the corpus is checked.
    """
    if sys.platform != RECORDING_PLATFORM:
        raise RuntimeError("Record the corpus on Linux, where the gate checks it")
    return corpus.record(TOOL, REFERENCE, commands=list(commands) or None)


if __name__ == "__main__":
    for written in record(sys.argv[1:]):
        print(written)
