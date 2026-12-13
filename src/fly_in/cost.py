"""What a move costs, and the arithmetic on costs.

Kept apart from graph, lane and planning so all of them can import it
without importing each other.
"""

from dataclasses import dataclass
from typing import Self

from .model import Zone


# frozen: costs are values, like ints; nothing should change one in place
# order: compares (turns, priority) left to right, like a tuple would,
# so < and heapq work on costs
# slots: no per-object __dict__; smaller and faster, and there are many
@dataclass(frozen=True, order=True, slots=True)
class Cost:
    """What a route costs: fewer turns first, then more priority zones.

    turns    -- turns to fly it
    priority -- minus the number of priority zones entered, so that more
                priority zones compare as smaller (cheaper)
    """

    turns: int
    priority: int

    @classmethod
    def entering(cls, zone: Zone) -> Self:
        """Cost of moving into zone: its turns, -1 if it's a priority zone."""
        z_type = zone.attributes.type
        return cls(z_type.cost, -int(z_type.is_preferred))

    # component-wise arithmetic
    # (a plain tuple's + would concatenate instead)
    def __add__(self, other: Self) -> Self:
        """Component-wise self + other."""
        return type(self)(
            self.turns + other.turns, self.priority + other.priority
        )

    def __sub__(self, other: Self) -> Self:
        """Component-wise self - other."""
        return type(self)(
            self.turns - other.turns, self.priority - other.priority
        )

    def __neg__(self) -> Self:
        """Component-wise -self: the cost of a twin arc."""
        return type(self)(-self.turns, -self.priority)


ZERO = Cost(0, 0)
