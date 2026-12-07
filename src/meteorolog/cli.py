"""The command line of Meteorolog: the console script ``meteorolog``.

Szkarpawa makes it from the catalog (:data:`meteorolog.tool.TOOL`):
``meteorolog <group> <verb> --option value``, ``--json``, ``--schema``, ``--lang``,
``meteorolog mcp`` and ``meteorolog server``.
"""

from __future__ import annotations

import sys

__all__ = ["main"]


def main(argv: list[str] | None = None) -> int:
    """Run the command line of Meteorolog.

    Parameters
    ----------
    argv : list of str, optional
        The arguments without the program name; ``sys.argv[1:]`` by default.

    Returns
    -------
    int
        The exit code.
    """
    from szkarpawa.cli import main as run

    from meteorolog.tool import TOOL

    return run(TOOL, sys.argv[1:] if argv is None else argv)


if __name__ == "__main__":
    sys.exit(main())
