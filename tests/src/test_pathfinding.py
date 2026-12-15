"""The search, pushing flow and reading lanes back: Planner and Graph."""

from pathlib import Path

import pytest
from helpers import WriteMap

from fly_in.cost import ZERO, Cost
from fly_in.graph import Arc, Graph, Side
from fly_in.model import Network
from fly_in.parser import MapParser
from fly_in.planning import Planner

MAPS_DIR = Path(__file__).parents[2] / "data" / "maps"
ALL_MAPS = sorted(MAPS_DIR.glob("*/*.txt"))


def _names(network: Network) -> list[str] | None:
    """Zones the first search visits, or None if there is no route."""
    planner = Planner(network)
    path, _ = planner.search()
    return None if path is None else _zone_names(planner.graph, path)


@pytest.fixture
def linear_network() -> Network:
    return MapParser(MAPS_DIR / "easy" / "01_linear_path.txt").parse_file()


def test_linear(linear_network: Network) -> None:
    planner = Planner(linear_network)
    path, _ = planner.search()
    assert path is not None
    assert path[0].tail == planner.graph.source
    assert path[-1].head == planner.graph.sink


def test_restricted_costs_more(write_map: WriteMap) -> None:
    """Both branches have one hop, but r costs 2 turns to enter."""
    map_txt = """nb_drones: 1
start_hub: start 0 0
hub: r 1 1 [zone=restricted]
hub: n 1 -1
hub: x 2 0
end_hub: goal 3 0
connection: start-r
connection: start-n
connection: r-x
connection: n-x
connection: x-goal
"""
    network = MapParser(write_map(map_txt)).parse_file()
    assert _names(network) == ["start", "n", "x", "goal"]


def test_priority_breaks_ties(write_map: WriteMap) -> None:
    """Equal turns both ways; the priority branch should win."""
    map_txt = """nb_drones: 1
start_hub: start 0 0
hub: n 1 1
hub: p 1 -1 [zone=priority]
end_hub: goal 2 0
connection: start-n
connection: start-p
connection: n-goal
connection: p-goal
"""
    network = MapParser(write_map(map_txt)).parse_file()
    assert _names(network) == ["start", "p", "goal"]


def test_blocked_is_avoided(write_map: WriteMap) -> None:
    map_txt = """nb_drones: 1
start_hub: start 0 0
hub: b 1 0 [zone=blocked]
hub: a 1 1
hub: c 2 1
end_hub: goal 2 0
connection: start-b
connection: b-goal
connection: start-a
connection: a-c
connection: c-goal
"""
    network = MapParser(write_map(map_txt)).parse_file()
    assert _names(network) == ["start", "a", "c", "goal"]


def test_unreachable_returns_none(write_map: WriteMap) -> None:
    map_txt = """nb_drones: 1
start_hub: start 0 0
hub: b 1 0 [zone=blocked]
end_hub: goal 2 0
connection: start-b
connection: b-goal
"""
    network = MapParser(write_map(map_txt)).parse_file()
    assert _names(network) is None


# ~~~~~ search ~~~~~
def _path_cost(path: list[Arc]) -> Cost:
    total = ZERO
    for arc in path:
        total = total + arc.cost
    return total


def _zone_names(graph: Graph, path: list[Arc]) -> list[str]:
    """Zones a path visits, in order; z_in -> z_out arcs add nothing."""
    names = [graph.source.zone.name]
    names += [a.head.zone.name for a in path if a.head.zone != a.tail.zone]
    return names


@pytest.mark.parametrize(
    "path", ALL_MAPS, ids=lambda p: f"{p.parent.name}/{p.stem}"
)
def test_first_search_distance_is_real_cost(path: Path) -> None:
    """With no flow and h = 0 it is plain Dijkstra on the split graph."""
    planner = Planner(MapParser(path).parse_file())
    graph = planner.graph
    arcs, dist = planner.search()
    assert arcs is not None
    assert arcs[0].tail == graph.source
    assert arcs[-1].head == graph.sink
    # with h = 0 reduced distances are real distances
    assert dist[graph.sink] == _path_cost(arcs)


def test_path_arcs_are_chained() -> None:
    network = MapParser(MAPS_DIR / "easy" / "02_simple_fork.txt").parse_file()
    arcs, _ = Planner(network).search()
    assert arcs is not None
    for prev, nxt in zip(arcs, arcs[1:], strict=False):
        assert prev.head == nxt.tail


def test_full_arcs_are_skipped() -> None:
    """Once the only exit from the source is full, there is no path."""
    network = MapParser(MAPS_DIR / "easy" / "01_linear_path.txt").parse_file()
    planner = Planner(network)
    graph = planner.graph
    for arc in graph.arcs_from(graph.source):
        arc.flow = arc.cap
    arcs, dist = planner.search()
    assert arcs is None
    assert graph.sink not in dist


def test_unreachable_sink(write_map: WriteMap) -> None:
    map_txt = """nb_drones: 1
start_hub: start 0 0
hub: b 1 0 [zone=blocked]
end_hub: goal 2 0
connection: start-b
connection: b-goal
"""
    planner = Planner(MapParser(write_map(map_txt)).parse_file())
    arcs, dist = planner.search()
    assert arcs is None
    assert set(dist) == {planner.graph.source}


# s-a-b-t is shortest, but taking it blocks b for s-x1-x2-b and leaves
# a-y1-y2-t stranded. The second search has to undo a->b via its twin.
REROUTE_MAP = """nb_drones: 2
start_hub: s 0 0
hub: a 1 0
hub: b 2 0
end_hub: t 3 0
hub: x1 0 1
hub: x2 1 1
hub: y1 2 -1
hub: y2 3 -1
connection: s-a
connection: a-b
connection: b-t
connection: s-x1
connection: x1-x2
connection: x2-b
connection: a-y1
connection: y1-y2
connection: y2-t
"""


def _a_to_b(graph: Graph) -> Arc:
    """The a_out -> b_in arc (not its twin, which has cap 0)."""
    (arc,) = [
        arc
        for node in graph._arcs_from
        if node.zone.name == "a" and node.side is Side.OUT
        for arc in graph.arcs_from(node)
        if arc.head.zone.name == "b"
    ]
    return arc


def _push(path: list[Arc]) -> None:
    for arc in path:
        arc.push()


def test_reroute_through_twin(write_map: WriteMap) -> None:
    planner = Planner(MapParser(write_map(REROUTE_MAP)).parse_file())
    graph = planner.graph

    first, dist = planner.search()
    assert first is not None
    assert _zone_names(graph, first) == ["s", "a", "b", "t"]
    _push(first)
    planner.update_potentials(dist)

    second, _ = planner.search()
    assert second is not None
    assert _zone_names(graph, second) == [
        "s", "x1", "x2", "b", "a", "y1", "y2", "t",
    ]
    _push(second)
    # the two lanes cross a->b in opposite directions: they cancel out
    assert _a_to_b(graph).flow == 0
    # 4 + 4 turns for s-a-y1-y2-t and s-x1-x2-b-t
    assert _path_cost(first) + _path_cost(second) == Cost(8, 0)


def test_reduced_costs_stay_non_negative(write_map: WriteMap) -> None:
    """After h += dist, every arc with room has reduced cost >= 0."""
    planner = Planner(MapParser(write_map(REROUTE_MAP)).parse_file())
    assert planner.add_lane()
    # add_lane doesn't return dist: the nodes it reached are those in h
    reached = set(planner.h)

    for arc in planner.graph.arcs():
        # unreached nodes can't be reached later either: skip them
        if arc.residual > 0 and arc.tail in reached:
            assert planner.reduced_cost(arc) >= ZERO


def test_stale_potentials_raise(write_map: WriteMap) -> None:
    """Skipping the potential update lets a twin's negative cost through."""
    planner = Planner(MapParser(write_map(REROUTE_MAP)).parse_file())
    first, _ = planner.search()
    assert first is not None
    _push(first)
    with pytest.raises(ValueError, match="negative reduced cost"):
        planner.search()


# ~~~~~ push ~~~~~
def test_push_moves_one_unit(linear_network: Network) -> None:
    path, _ = Planner(linear_network).search()
    assert path is not None
    _push(path)
    for arc in path:
        assert arc.twin is not None
        assert arc.flow == 1
        assert arc.twin.flow == -1
        # the twin now has room to undo this unit
        assert arc.twin.residual == 1


def test_add_lane_until_full(linear_network: Network) -> None:
    """Every lane uses up one unit of the bottleneck."""
    planner = Planner(linear_network)
    path, _ = planner.search()
    assert path is not None
    bottleneck = min(arc.cap for arc in path)
    for _ in range(bottleneck):
        assert planner.add_lane()
    assert not planner.add_lane()


def test_push_twin_undoes_arc(write_map: WriteMap) -> None:
    graph = Graph(MapParser(write_map(REROUTE_MAP)).parse_file())
    a_to_b = _a_to_b(graph)
    assert a_to_b.twin is not None
    a_to_b.push()
    a_to_b.twin.push()
    assert a_to_b.flow == 0
    assert a_to_b.twin.flow == 0


# ~~~~~ opposing flow ~~~~~
def _run_ssp(network: Network, nb_lanes: int) -> tuple[Graph, int]:
    """Add lanes until full or nb_lanes; no scoring, unlike Planner.run.

    Returns the graph and how many lanes were added.
    """
    planner = Planner(network)
    for added in range(nb_lanes):
        if not planner.add_lane():
            return planner.graph, added
    return planner.graph, nb_lanes


@pytest.mark.parametrize(
    "path", ALL_MAPS, ids=lambda p: f"{p.parent.name}/{p.stem}"
)
def test_no_opposing_flow(path: Path) -> None:
    network = MapParser(path).parse_file()
    graph, _ = _run_ssp(network, len(network.drones))
    assert graph.opposing_flows() == []


def test_no_opposing_flow_after_reroute(write_map: WriteMap) -> None:
    """The map built to make a lane run a->b backwards still ends clean."""
    network = MapParser(write_map(REROUTE_MAP)).parse_file()
    graph, _ = _run_ssp(network, len(network.drones))
    assert graph.opposing_flows() == []


def test_opposing_flow_is_found(write_map: WriteMap) -> None:
    graph = Graph(MapParser(write_map(REROUTE_MAP)).parse_file())
    a_to_b = _a_to_b(graph)
    (b_to_a,) = [
        arc
        for arc in graph.arcs()
        if arc.cap > 0
        and arc.tail.zone.name == "b"
        and arc.head.zone.name == "a"
    ]
    _push([a_to_b, b_to_a])
    assert graph.opposing_flows() == [(a_to_b, b_to_a)]


# ~~~~~ decompose ~~~~~
def _lane_names(graph: Graph) -> list[list[str]]:
    return [[z.name for z in lane.zones] for lane in graph.decompose()]


def test_decompose_no_flow(linear_network: Network) -> None:
    assert Graph(linear_network).decompose() == []


def test_decompose_one_lane_is_the_route(linear_network: Network) -> None:
    graph, _ = _run_ssp(linear_network, 1)
    assert _lane_names(graph) == [
        ["start", "waypoint1", "waypoint2", "goal"]
    ]


def test_decompose_fork_uses_both_branches() -> None:
    network = MapParser(MAPS_DIR / "easy" / "02_simple_fork.txt").parse_file()
    graph, added = _run_ssp(network, 2)
    assert added == 2
    lanes = _lane_names(graph)
    assert {lane[2] for lane in lanes} == {"path_a", "path_b"}


def test_decompose_repeats_shared_lane() -> None:
    """The bottleneck holds 2: the same route comes back as 2 lanes."""
    network = MapParser(
        MAPS_DIR / "easy" / "03_basic_capacity.txt"
    ).parse_file()
    graph, added = _run_ssp(network, len(network.drones))
    assert added == 2
    route = ["start", "bottleneck", "wide_area", "goal"]
    assert _lane_names(graph) == [route, route]


def test_decompose_after_reroute(write_map: WriteMap) -> None:
    """Lanes are the swapped halves, not the routes the searches found."""
    graph, _ = _run_ssp(MapParser(write_map(REROUTE_MAP)).parse_file(), 2)
    assert sorted(_lane_names(graph)) == [
        ["s", "a", "y1", "y2", "t"],
        ["s", "x1", "x2", "b", "t"],
    ]


def test_decompose_leaves_flow_alone(write_map: WriteMap) -> None:
    graph, _ = _run_ssp(MapParser(write_map(REROUTE_MAP)).parse_file(), 2)
    before = [arc.flow for arc in graph.arcs()]
    graph.decompose()
    assert [arc.flow for arc in graph.arcs()] == before


def test_decompose_dead_end_raises(write_map: WriteMap) -> None:
    """Flow out of the source that goes nowhere breaks flow in = out."""
    graph = Graph(MapParser(write_map(REROUTE_MAP)).parse_file())
    (s_to_a,) = [
        arc
        for arc in graph.arcs_from(graph.source)
        if arc.cap > 0 and arc.head.zone.name == "a"
    ]
    s_to_a.push()
    with pytest.raises(ValueError, match="flow stops"):
        graph.decompose()


@pytest.mark.parametrize(
    "path", ALL_MAPS, ids=lambda p: f"{p.parent.name}/{p.stem}"
)
def test_decompose_all_maps(path: Path) -> None:
    network = MapParser(path).parse_file()
    graph, added = _run_ssp(network, len(network.drones))
    lanes = graph.decompose()
    assert len(lanes) == added
    for lane in lanes:
        assert lane.zones[0] == network.start
        assert lane.zones[-1] == network.end
