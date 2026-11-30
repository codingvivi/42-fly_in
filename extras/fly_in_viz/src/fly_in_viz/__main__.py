"""fly-in-viz <map-file>: plan and simulate the map, then open the window."""

import sys
from pathlib import Path

from fly_in.parser import MapParser
from fly_in.planning import Planner
from fly_in.simulation import Simulation

from .visual import Visualizer


def main(argv: list[str]) -> int:
    """Run the map through fly_in and show it; return the exit code."""
    if len(argv) != 2:
        print("usage: fly-in-viz <map-file>", file=sys.stderr)
        return 2
    try:
        network = MapParser(Path(argv[1])).parse_file()
        log = Simulation(network, Planner(network).run()).run()
    except Exception as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return 1
    Visualizer(network, log).run()
    return 0


def cli() -> None:
    """Entry point for the fly-in-viz command."""
    sys.exit(main(sys.argv))


if __name__ == "__main__":
    cli()
