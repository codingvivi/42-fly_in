"""The whole parsed map: drones, zones, connections, start and end."""

from collections import defaultdict
from functools import cached_property
from typing import Self

from pydantic import model_validator
from pydantic.dataclasses import dataclass

from .connection import Connection
from .drones import Drone
from .occupiable import Occupiable
from .zone import Zone


@dataclass
class Network:
    """Everything a map file describes, validated as one graph."""

    drones: frozenset[Drone]
    start: Zone
    end: Zone
    zones: frozenset[Zone]
    connections: frozenset[Connection]

    @property
    def all_occupiables(self) -> frozenset[Occupiable]:
        """Every place a drone can be: all zones and all connections."""
        return self.zones | self.connections

    @cached_property
    def adjacent(self) -> dict[Zone, list[tuple[Zone, Connection]]]:
        """Each zone's neighbours, with the connection leading to each.

        Connections are undirected, so each one is listed from both ends.
        Built on first use, then cached.
        """
        adj: dict[Zone, list[tuple[Zone, Connection]]] = defaultdict(list)
        for c in self.connections:
            a, b = c.zones
            adj[a].append((b, c))
            adj[b].append((a, c))
        return dict(adj)

    @model_validator(mode="after")
    def _every_zone_is_connected(self) -> Self:
        """Reject zones that no connection touches."""
        # for _ in self.connections:
        #     for z in c.zones:
        linked: set[Zone] = {z for c in self.connections for z in c.zones}
        orphans: list[str] = sorted(z.name for z in self.zones - linked)
        if orphans:
            raise ValueError(f"unconnected zone(s): {', '.join(orphans)}")

        return self
