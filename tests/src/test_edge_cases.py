"""Hand-made edge-case maps in data/maps/edge, end to end.

Each map's header comment says what it checks and how many turns it
should take; these tests hold the program to that.
"""

from pathlib import Path

import pytest

from fly_in.__main__ import main
from fly_in.parser import MapParser
from fly_in.planning import Plan, Planner
from fly_in.simulation import Simulation

EDGE_DIR = Path(__file__).parents[2] / "data" / "maps" / "edge"


def _plan(name: str) -> tuple[Plan, int]:
    """Plan and replay one edge map; return the plan and turns flown."""
    network = MapParser(EDGE_DIR / f"{name}.txt").parse_file()
    p = Planner(network).run()
    log = Simulation(network, p).run()
    return p, len(log)


def _lane_names(p: Plan) -> list[list[str]]:
    """The plan's lanes as zone names, for readable asserts."""
    return [[z.name for z in lane.zones] for lane in p.lanes]


@pytest.mark.parametrize("name", ["unreachable_end", "all_paths_blocked"])
def test_no_route_is_a_clean_error(
    name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """No route: exit code 1, one line on stderr, nothing on stdout."""
    path = EDGE_DIR / "no_route" / f"{name}.txt"
    assert main(["fly_in", str(path)]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err == "ValueError: no route from start to goal\n"


def test_one_drone_takes_the_short_branch() -> None:
    p, turns = _plan("one_drone")
    assert _lane_names(p) == [["start", "short", "goal"]]
    assert turns == p.turns == 2


def test_many_drones_queue_three_wide() -> None:
    """mid holds 3: three identical lanes, 334 drones on the busiest."""
    p, turns = _plan("many_drones")
    assert len(p.lanes) == 3
    assert turns == p.turns == 335


def test_restricted_bottleneck_takes_two_turns_per_drone() -> None:
    p, turns = _plan("restricted_bottleneck")
    assert _lane_names(p) == [["start", "gate", "goal"]]
    assert turns == p.turns == 5


def test_head_on_lanes_swap_halves() -> None:
    """The a-b shortcut is undone: two lanes, neither uses a-b."""
    p, turns = _plan("head_on")
    assert sorted(_lane_names(p)) == [
        ["start", "a", "p1", "p2", "goal"],
        ["start", "q1", "q2", "b", "goal"],
    ]
    assert turns == p.turns == 5
