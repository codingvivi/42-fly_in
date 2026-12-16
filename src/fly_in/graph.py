"""The planning graph: every zone split in two, every connection an arc.

Built once from a Network. The planner pushes flow along its arcs; the
flow left on them at the end is the plan.
"""

import logging
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import Enum
from typing import NamedTuple

from .cost import ZERO, Cost
from .lane import Lane
from .model import Network, Zone

logger = logging.getLogger(__name__)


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
    # don't print the twin arc to avoid infinite recursion
    twin: "Arc|None" = field(default=None, repr=False)

    @property
    def residual(self) -> int:
        """Room left: how many more units of flow this arc can take."""
        return self.cap - self.flow

    def __post_init__(self) -> None:
        """Reject a negative capacity, which no map can produce."""
        if self.cap < 0:
            raise ValueError(f"negative capacity on {self.tail}->{self.head}")

    def push(self) -> None:
        """Send one more unit of flow along this arc: flow +1, twin -1.

        Pushing a twin undoes one unit on the arc it mirrors.
        """
        # keep mypy happy
        assert self.twin is not None
        self.flow += 1
        self.twin.flow -= 1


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
                logger.debug("zone %r is blocked: left out", zone.name)
                continue

            zone_tail = Node(zone, Side.OUT)
            # add intra-zone arc
            self._add_arc(
                Node(zone, Side.IN),
                zone_tail,
                min(zone.capacity, nb_drones),
                ZERO,
            )

            # add zone.out -> neighbor.in arc
            for n, conn in network.adjacent[zone]:
                if not n.attributes.type.is_passable:
                    continue

                self._add_arc(
                    zone_tail,
                    Node(n, Side.IN),
                    conn.max_link_capacity,
                    Cost.entering(n),
                )

        # every _add_arc call stores an arc and its twin
        nb_arcs = sum(len(arcs) for arcs in self._arcs_from.values()) // 2
        logger.debug(
            "planning graph: %d node(s), %d arc(s) + %d twin(s), "
            "source %s_%s, sink %s_%s",
            len(self._arcs_from),
            nb_arcs,
            nb_arcs,
            self.source.zone.name,
            self.source.side.value,
            self.sink.zone.name,
            self.sink.side.value,
        )

    def arcs_from(self, node: Node) -> list[Arc]:
        """Every arc leaving node, twins included; [] if there are none."""
        # .get, not [] since a lookup must not add keys to the defaultdict
        return self._arcs_from.get(node, [])

    def arcs(self) -> Iterator[Arc]:
        """Every arc in the graph, twins included."""
        for arcs in self._arcs_from.values():
            yield from arcs

    def opposing_flows(self) -> list[tuple[Arc, Arc]]:
        """Pairs of opposite arcs a -> b and b -> a that both carry flow."""
        between = {
            (arc.tail.zone, arc.head.zone): arc
            for arc in self.arcs()
            #  exclude twins by having cap>0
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

    def decompose(self) -> list[Lane]:
        """Read the flow back as lanes.

        Walks from source along arcs with flow left, using up one unit per
        step, until the sink; once per unit leaving the source. The arcs'
        flow is not changed.
        """

        # get all arcs with flow
        remaining = {arc: arc.flow for arc in self.arcs() if arc.flow > 0}
        nb_lanes = sum(
            remaining.get(arc, 0) for arc in self.arcs_from(self.source)
        )

        lanes: list[Lane] = []
        for _ in range(nb_lanes):
            node = self.source
            zones = [node.zone]

            while node != self.sink:
                # get remaining arc with flow, or none
                arc = next(
                    # get a or 0 if a not in remaining
                    # then skip 0 instead of crashing
                    (
                        a
                        for a in self.arcs_from(node)
                        if remaining.get(a, 0) > 0
                    ),
                    # default if next gets nothing, instead of StopIteration
                    None,
                )
                # arc is none = none of the arcs leaving node have unused flow
                # dead ends can never have flow!
                if arc is None:
                    raise ValueError(f"flow stops at {node}")
                # remove flow
                remaining[arc] -= 1

                # z_in -> z_out arcs stay in the same zone
                # skip adding, to not have zone in there twice
                if arc.head.zone != arc.tail.zone:
                    zones.append(arc.head.zone)
                # skip to head of node
                node = arc.head

            # when sink reached,
            # add list of zones as lane
            lanes.append(Lane(tuple(zones)))
        return lanes

    def _add_arc(self, tail: Node, head: Node, cap: int, cost: Cost) -> Arc:
        """Add an arc tail -> head and its twin, return the arc."""
        arc = Arc(tail, head, cap, cost)
        # twin starts with no room
        # only opens up once arc carries flow
        twin = Arc(head, tail, 0, -cost)
        arc.twin = twin
        twin.twin = arc

        # each arc is stored under its own tail, so the twin goes under head
        self._arcs_from[tail].append(arc)
        self._arcs_from[head].append(twin)
        return arc
