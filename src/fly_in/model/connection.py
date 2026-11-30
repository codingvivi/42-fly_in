"""A connection: the edge between two zones."""

from pydantic import ConfigDict, Field
from pydantic.dataclasses import dataclass

from .occupiable import Capacity, Occupiable
from .zone import Zone


@dataclass(
    frozen=True,
    config=ConfigDict(extra="forbid"),
)
class Connection(Occupiable):
    """An undirected link between exactly two zones.

    Drones only sit on it while flying into a restricted zone, and at
    most max_link_capacity of them may use it in the same turn.
    """

    name: str
    zones: frozenset[Zone] = Field(min_length=2, max_length=2)
    # can't alias cuz alias needs populate_by_name,
    # which would also accept the field's own name,
    # letting a connection take the zone-only 'max_drones'
    max_link_capacity: Capacity = 1

    @property
    def capacity(self) -> Capacity:
        """The map's max_link_capacity, under the shared Occupiable name."""
        return self.max_link_capacity

    def connected_to(self, zone: Zone) -> Zone:
        """The zone at the other end; KeyError if zone isn't on this."""
        if zone not in self.zones:
            raise KeyError(f"{zone.name!r} not in this connection")
        # (element,) unpacks one element iterable
        # should complain if more than one member
        (other,) = self.zones - {zone}
        return other
