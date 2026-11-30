"""Command line entry point: python -m fly_in [-v|-vv] <map-file>."""

import logging
import sys
from enum import IntEnum
from pathlib import Path

from .logs import Verbosity, configure
from .output import format_stats, format_turn, stats
from .parser import MapParser
from .planning import Planner
from .simulation import Simulation

logger = logging.getLogger(__name__)


# IntEnum, not Enum: these index sys.argv, and a plain Enum member is not
# an int, so argv[CliArgs.PATH] raises TypeError
class CliArgs(IntEnum):
    """Positions of the positional arguments in argv."""

    PATH = 1


def _split_flags(argv: list[str]) -> tuple[list[str], int]:
    """Split argv into positional args and a verbosity count.

    Every -v, -vv, -vvv... adds its number of v's to the count.
    """
    positional: list[str] = argv[:1]
    verbosity = 0

    for arg in argv[1:]:
        # if every character after after -v is v
        if arg.startswith("-") and set(arg[1:]) == {"v"}:
            verbosity += len(arg) - 1
        else:
            positional.append(arg)

    return positional, verbosity


def _fail(path: Path, e: Exception) -> int:
    """Report a failed run on stderr; return the exit code."""
    # full traceback only at -vv
    logger.debug("%s failed", path, exc_info=True)
    print(f"{type(e).__name__}: {e}", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    """Run simulation from a map file; return exit code."""
    argv, count = _split_flags(argv)
    configure(Verbosity.from_count(count))

    if len(argv) != 2:
        print("usage: python -m fly_in [-v|-vv] <map-file>", file=sys.stderr)
        return 2

    path = Path(argv[CliArgs.PATH])
    try:
        network = MapParser(path).parse_file()
    except Exception as e:
        # print out extra info
        return _fail(path, e)

    logger.info(
        "%s: %d drones, %d zones, %d connections",
        path,
        len(network.drones),
        len(network.zones),
        len(network.connections),
    )

    # only the expected failure (end unreachable); anything else is a bug
    try:
        p = Planner(network).run()
    except ValueError as e:
        return _fail(path, e)

    log = Simulation(network, p).run()

    # colors in a terminal, plain text when piped to a file or grader
    color = sys.stdout.isatty()
    for turn in log:
        print(format_turn(turn, color=color))

    logger.info("stats:\n%s", format_stats(stats(log, p)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
