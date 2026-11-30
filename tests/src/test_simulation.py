from pathlib import Path

import pytest

from fly_in.parser import MapParser
from fly_in.planning import Planner
from fly_in.simulation import flights

MAPS_DIR = Path(__file__).parents[2] / "data" / "maps"
ALL_MAPS = sorted(MAPS_DIR.glob("*/*.txt"))


def test_flights_simple_fork() -> None:
    """4 drones, 2 equal branches: 2 per branch, leaving turns 1 and 2."""
    network = MapParser(MAPS_DIR / "easy/02_simple_fork.txt").parse_file()
    result = flights(network, Planner(network).run())

    assert [f.drone.id for f in result] == [1, 2, 3, 4]
    assert sorted(f.departure_turn for f in result) == [1, 1, 2, 2]
    by_branch: dict[str, list[int]] = {}
    for f in result:
        by_branch.setdefault(f.lane.zones[2].name, []).append(f.departure_turn)
    assert sorted(by_branch) == ["path_a", "path_b"]
    assert all(sorted(d) == [1, 2] for d in by_branch.values())


@pytest.mark.parametrize("path", ALL_MAPS, ids=lambda p: p.stem)
def test_flights_land_when_planned(path: Path) -> None:
    """The last landing, L + departs - 1, is the planner's score."""
    network = MapParser(path).parse_file()
    p = Planner(network).run()
    result = flights(network, p)

    assert len(result) == len(network.drones)
    assert (
        max(f.lane.length + f.departure_turn - 1 for f in result)
        == p.turns
    )
