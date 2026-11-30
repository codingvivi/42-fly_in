"""The planning graph: every zone split in two, every connection an arc.

Built once from a Network. Pathfinding pushes flow along its arcs; the
flow left on them at the end is the plan.
"""

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import Enum
from typing import NamedTuple

from fly_in.cost import Cost, entry_cost, neg
from fly_in.model import Network, Zone


class Side(Enum):
    """Which half of a split zone: drones arrive at IN, leave from OUT."""

    IN = "in"
    OUT = "out"


class Node(NamedTuple):
    """One half of a split zone."""

    zone: Zone
    side: Side


# doesn't create __eq__ function
# without == is True if same object
# ==  would compare all fields otherwise
# and endlessly recurse on twin
@dataclass(eq=False)
class Arc:
    """A one-way edge tail -> head that can carry up to cap drones.

    flow is how many lanes use it right now. twin is the reverse arc
    (cap 0, cost negated) that lets a later search undo that flow.
    """

    tail: Node
    head: Node
    cap: int
    cost: Cost
    flow: int = 0
    # dont print the twin arc to avoid infinite loop
    twin: "Arc|None" = field(default=None, repr=False)

    @property
    def residual(self) -> int:
        """Room left: how many more units of flow this arc can take."""
        return self.cap - self.flow

    def __post_init__(self) -> None:
        """Reject a negative capacity, which no map can produce."""
        if self.cap < 0:
            raise ValueError(f"negative capacity on {self.tail}->{self.head}")


class Graph:
    """The residual graph successive shortest paths runs on.

    source is start's OUT half, sink is end's IN half. Blocked zones are
    left out entirely, so no arc ever leads into one.
    """

    def __init__(self, network: Network):
        """Split every passable zone and add an arc per connection side."""
        self._arcs_from: dict[Node, list[Arc]] = defaultdict(list)

        self.source = Node(network.start, Side.OUT)
        self.sink = Node(network.end, Side.IN)
        # no zone can ever hold more than every drone at once
        nb_drones = len(network.drones)

        # add arcs
        for zone in network.zones:
            if not zone.attributes.type.is_passable:
                continue

            zone_tail = Node(zone, Side.OUT)
            # add inta-zone arc
            self._add_arc(
                Node(zone, Side.IN),
                zone_tail,
                min(zone.capacity, nb_drones),
                (0, 0),
            )

            # add zone.out -> neighbor.in arc
            for n, conn in network.adjacent[zone]:
                if not n.attributes.type.is_passable:
                    continue

                self._add_arc(
                    zone_tail,
                    Node(n, Side.IN),
                    conn.max_link_capacity,
                    entry_cost(n),
                )

    def arcs_from(self, node: Node) -> list[Arc]:
        """Every arc leaving node, twins included; [] if there are none."""
        # .get, not []: a lookup must not add keys to the defaultdict
        return self._arcs_from.get(node, [])

    def arcs(self) -> Iterator[Arc]:
        """Every arc in the graph, twins included."""
        for arcs in self._arcs_from.values():
            yield from arcs

    def opposing_flows(self) -> list[tuple[Arc, Arc]]:
        """Check if two drones cross same path in opposite directions"""
        # real arcs between zones only: twins have cap 0
        between = {
            (arc.tail.zone, arc.head.zone): arc
            for arc in self.arcs()
            if arc.cap > 0 and arc.tail.zone != arc.head.zone
        }
        pairs: list[tuple[Arc, Arc]] = []
        for (a, b), arc in between.items():
            back = between.get((b, a))
            # (a, b) < (b, a) by name: each pair once
            if back is None or a.name > b.name:
                continue
            if arc.flow > 0 and back.flow > 0:
                pairs.append((arc, back))
        return pairs

    def _add_arc(self, tail: Node, head: Node, cap: int, cost: Cost) -> Arc:
        """Add an arc tail -> head and its twin, return the arc."""
        arc = Arc(tail, head, cap, cost)
        # twin starts with no room
        # only opens up once arc carries flow
        twin = Arc(head, tail, 0, neg(cost))
        arc.twin = twin
        twin.twin = arc

        # each arc is stored under its own tail, so the twin goes under head
        self._arcs_from[tail].append(arc)
        self._arcs_from[head].append(twin)
        return arc
