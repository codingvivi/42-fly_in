"""A drone: nothing but its id."""

from pydantic.dataclasses import dataclass


@dataclass(frozen=True)
class Drone:
    """One drone, numbered from 1; hashable, so usable as a dict key."""

    id: int

    def __str__(self) -> str:
        """The name used in the output, e.g. D3."""
        return f"D{self.id}"
