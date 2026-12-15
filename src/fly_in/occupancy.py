"""Where every drone is, right now."""

from collections.abc import Iterator, Mapping

from .model import Drone, Occupiable, Zone


# mapping has no __setitem__
# unless you define it you can't assign with occupancy[drone] = zone
class Occupancy(Mapping[Drone, Occupiable]):
    """A drone -> place mapping"""

    def __init__(self, drones: frozenset[Drone], start: Zone) -> None:
        """Place every drone at start."""
        # build initial dict with all drones at start
        self._at: dict[Drone, Occupiable] = dict.fromkeys(drones, start)
        # so I don't have to scan each drone per count query
        # _at[Occupiable, Drone] would solve this but allow for drone dupes
        self._counts: dict[Occupiable, int] = {start: len(drones)}

    # allows for occupancy[drone]
    def __getitem__(self, drone: Drone) -> Occupiable:
        "dunder to get where drone is at"
        return self._at[drone]

    def __len__(self) -> int:
        """Number of drones tracked."""
        return len(self._at)

    def __iter__(self) -> Iterator[Drone]:
        """Iterate over the drones tracked."""
        return iter(self._at)

    def occupants(self, place: Occupiable) -> int:
        "Get occupants at place"
        return self._counts.get(place, 0)

    def has_room(self, place: Occupiable) -> bool:
        "Check if you can add new drones to this place"
        return self.occupants(place) < place.capacity

    def move(self, drone: Drone, target: Occupiable) -> None:
        """Relocate one drone, refusing a move that would overfill."""
        if not self.has_room(target):
            raise ValueError(f"{target.name} is full")

        origin = self._at[drone]
        self._counts[origin] -= 1
        self._counts[target] = self._counts.get(target, 0) + 1
        self._at[drone] = target

    def move_all(self, moves: Mapping[Drone, Occupiable]) -> None:
        """Apply one turn's moves at once, refusing any that overfill.

        All drones move at the same time, so a drone leaving a place frees
        its spot for one arriving there in the same turn. All or nothing:
        if any place would end up over capacity, no drone moves.
        """
        counts = dict(self._counts)

        # update counts
        # get mapping tuple
        for drone, target in moves.items():
            # update counts
            counts[self._at[drone]] -= 1
            # if the zone is not visited & has no curr value yet, use 0
            counts[target] = counts.get(target, 0) + 1

        for target in set(moves.values()):
            if counts[target] > target.capacity:
                raise ValueError(f"{target.name} is full")

        # overwrite counts dict
        self._counts = counts

        # move actual drones
        for drone, target in moves.items():
            self._at[drone] = target
