"""frames/crowds only: the pure part of the visualizer, no window."""

from pathlib import Path

from fly_in.model import Connection, Network
from fly_in.parser import MapParser
from fly_in.planning import Planner
from fly_in.simulation import Simulation, Turn
from fly_in_viz import crowds, frames

# one lane through a restricted zone: drones sit on the connection s-r
RESTRICTED_MAP = """nb_drones: 2
start_hub: s 0 0
hub: r 1 0 [zone=restricted]
end_hub: goal 2 0
connection: s-r
connection: r-goal
"""


def _run(tmp_path: Path) -> tuple[Network, list[Turn]]:
    path = tmp_path / "map.txt"
    path.write_text(RESTRICTED_MAP)
    network = MapParser(path).parse_file()
    return network, Simulation(network, Planner(network).run()).run()


def test_one_frame_per_turn_plus_start(tmp_path: Path) -> None:
    network, log = _run(tmp_path)
    assert len(frames(network, log)) == len(log) + 1


def test_frame_zero_is_everyone_at_start(tmp_path: Path) -> None:
    network, log = _run(tmp_path)
    first = frames(network, log)[0]
    assert set(first) == set(network.drones)
    assert all(place is network.start for place in first.values())


def test_last_frame_is_everyone_at_end(tmp_path: Path) -> None:
    network, log = _run(tmp_path)
    last = frames(network, log)[-1]
    assert all(place == network.end for place in last.values())


def test_drones_that_did_not_move_keep_their_place(
    tmp_path: Path,
) -> None:
    network, log = _run(tmp_path)
    result = frames(network, log)
    for i, turn in enumerate(log, start=1):
        for drone in network.drones:
            expected = turn.get(drone, result[i - 1][drone])
            assert result[i][drone] == expected


def test_restricted_entry_shows_the_connection(tmp_path: Path) -> None:
    network, log = _run(tmp_path)
    places = {p for frame in frames(network, log) for p in frame.values()}
    assert any(isinstance(p, Connection) for p in places)


def test_crowds_groups_by_place_in_id_order(tmp_path: Path) -> None:
    network, log = _run(tmp_path)
    groups = crowds(frames(network, log)[0])
    assert list(groups) == [network.start]
    assert groups[network.start] == sorted(
        network.drones, key=lambda d: d.id
    )
