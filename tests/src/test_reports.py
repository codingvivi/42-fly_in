"""Per-turn reports: what -v and -vv print between the turn lines."""

from pathlib import Path

import pytest

from fly_in.model import Connection, Drone
from fly_in.output import format_fleet, format_occupancy, late_landings
from fly_in.parser import MapParser
from fly_in.planning import Planner
from fly_in.simulation import Simulation, TurnReport

MAPS_DIR = Path(__file__).parents[2] / "data" / "maps"
ALL_MAPS = sorted(MAPS_DIR.glob("*/*.txt"))


def _reports(path: Path) -> tuple[Simulation, list[TurnReport]]:
    """Run path with tracking on; return the simulation and its reports."""
    network = MapParser(path).parse_file()
    sim = Simulation(network, Planner(network).run(), track=True)
    log = sim.run()
    assert len(sim.reports) == len(log)
    return sim, sim.reports


def test_no_reports_without_track() -> None:
    """Tracking is off by default, so plain runs build no reports."""
    network = MapParser(MAPS_DIR / "easy/02_simple_fork.txt").parse_file()
    sim = Simulation(network, Planner(network).run())
    sim.run()
    assert sim.reports == []


@pytest.mark.parametrize("path", ALL_MAPS, ids=lambda p: p.stem)
def test_every_drone_lands_when_planned(path: Path) -> None:
    """Each drone lands exactly once, on the turn the plan predicted."""
    sim, reports = _reports(path)

    assert all(late_landings(r) == [] for r in reports)
    landed = [drone for r in reports for drone, _ in r.landed]
    assert sorted(d.id for d in landed) == sorted(
        f.drone.id for f in sim.flights
    )


@pytest.mark.parametrize("path", ALL_MAPS, ids=lambda p: p.stem)
def test_fleet_adds_up(path: Path) -> None:
    """Every drone is in exactly one of the four states, every turn."""
    sim, reports = _reports(path)
    nb_drones = len(sim.flights)

    for r in reports:
        assert r.waiting + r.in_zones + r.in_flight + r.delivered == nb_drones
        assert sum(used for _, used in r.zones) == r.in_zones
    assert reports[-1].delivered == nb_drones
    assert reports[-1].waiting == reports[-1].in_flight == 0


@pytest.mark.parametrize("path", ALL_MAPS, ids=lambda p: p.stem)
def test_reported_use_stays_within_capacity(path: Path) -> None:
    """No report ever shows a zone or connection over its capacity."""
    _, reports = _reports(path)

    for r in reports:
        assert all(used <= zone.capacity for zone, used in r.zones)
        assert all(used <= link.capacity for link, used in r.links)


def test_fork_first_turn() -> None:
    """Two drones leave together and fill the junction and its link."""
    _, reports = _reports(MAPS_DIR / "easy/02_simple_fork.txt")
    first = reports[0]

    assert format_occupancy(first) == [
        "turn 1 zones: junction 2/2 (full)",
        "turn 1 links: start-junction 2/2 (full)",
    ]
    assert format_fleet(first) == [
        "turn 1 fleet: 2 waiting, 2 in zones, 0 in flight, 0 delivered",
        "turn 1 departed: D1, D2",
    ]


def test_restricted_drone_is_in_flight() -> None:
    """Entering a restricted zone shows up as a drone on the connection."""
    _, reports = _reports(MAPS_DIR / "edge/restricted_bottleneck.txt")
    first = reports[0]

    assert first.in_flight == 1
    assert first.zones == []
    assert [(link.name, used) for link, used in first.links] == [
        ("start-gate", 1)
    ]
    assert isinstance(first.links[0][0], Connection)


def test_last_turn_lists_landings_with_plan() -> None:
    """The last turn reports its landings next to the planned turn."""
    _, reports = _reports(MAPS_DIR / "easy/02_simple_fork.txt")
    last = reports[-1]

    assert format_occupancy(last)[0] == "turn 4 zones: none"
    assert format_fleet(last)[-1] == (
        "turn 4 landed: D3 (planned 4), D4 (planned 4)"
    )


def test_long_lists_are_cut_off() -> None:
    """Report lines name at most 8 drones, then give the full count."""
    report = TurnReport(
        turn=1,
        departed=[Drone(id=i) for i in range(1, 11)],
        landed=[],
        waiting=0,
        in_zones=10,
        in_flight=0,
        delivered=0,
        zones=[],
        links=[],
    )

    assert format_fleet(report)[1] == (
        "turn 1 departed: D1, D2, D3, D4, D5, D6, D7, D8, ... (10 in all)"
    )
