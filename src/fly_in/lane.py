"""A lane: one route from start to end that drones fly one after another."""

from dataclasses import dataclass

from .cost import Cost
from .model import Zone


@dataclass(frozen=True)
class Lane:
    """The zones of one route, start to end, both included."""

    zones: tuple[Zone, ...]

    @property
    def length(self) -> int:
        """Turns for one drone to fly it, start to end.

        Every zone after start costs its entry turns (restricted = 2).
        """
        return sum(Cost.entering(zone).turns for zone in self.zones[1:])
