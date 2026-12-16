"""Command line entry point: python -m fly_in [-v|-vv] <map-file>."""

import logging
import sys
from enum import IntEnum
from pathlib import Path

from .logs import Verbosity, configure
from .output import (
    format_fleet,
    format_occupancy,
    format_stats,
    format_turn,
    late_landings,
    stats,
)
from .parser import MapParser
from .planning import Planner
from .simulation import Simulation, TurnReport

logger = logging.getLogger(__name__)


# IntEnums index sys.argv
# plain enum is not an int and raises TypeError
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
        # if every character after the - is v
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


def _log_report(report: TurnReport, color: bool) -> None:
    """Log one turn's report: occupancy at -v, the fleet at -vv."""
    for line in format_occupancy(report, color=color):
        logger.info("%s", line)
    for line in format_fleet(report):
        logger.debug("%s", line)
    # the simulation should land every drone exactly when planned
    for drone, planned in late_landings(report):
        logger.warning(
            "%s landed on turn %d, planned %d", drone, report.turn, planned
        )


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

    try:
        p = Planner(network).run()
        # per-turn reports only cost time when -v will print them
        sim = Simulation(network, p, track=logger.isEnabledFor(logging.INFO))
        log = sim.run()
    except (ValueError, AssertionError) as e:
        return _fail(path, e)

    # colors in a terminal, plain text when piped to a file or grader
    color = sys.stdout.isatty()
    err_color = sys.stderr.isatty()
    for i, turn in enumerate(log):
        print(format_turn(turn, color=color))
        if sim.reports:
            _log_report(sim.reports[i], err_color)

    logger.info("stats:\n%s", format_stats(stats(log, p)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
