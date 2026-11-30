"""Zones: the map's nodes, with their position and metadata."""

import sys
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field
from pydantic.dataclasses import dataclass

from .occupiable import Capacity, Occupiable

UNLIMITED: Capacity = sys.maxsize


@dataclass(frozen=True)
class Location:
    """A zone's integer x, y coordinates from the map file."""

    x: int
    y: int


class ZoneType(Enum):
    """The zone= metadata value; decides how a zone can be entered."""

    PRIORITY = "priority"
    NORMAL = "normal"
    RESTRICTED = "restricted"
    BLOCKED = "blocked"

    @property
    def cost(self) -> int:
        """Turns it takes to enter a zone of this type (restricted: 2)."""
        return 2 if self is ZoneType.RESTRICTED else 1

    @property
    def is_passable(self) -> bool:
        """False for blocked zones, which no drone may ever enter."""
        return self is not ZoneType.BLOCKED

    @property
    def is_preferred(self) -> bool:
        """True for priority zones, which win ties between routes."""
        return self is ZoneType.PRIORITY

    def __str__(self) -> str:
        """The name as written in the map file, e.g. 'restricted'."""
        return self.value


class ZoneAttribute(BaseModel):
    """A zone's [key=value] metadata, with defaults for what's left out."""

    model_config = ConfigDict(
        frozen=True, extra="forbid", populate_by_name=True
    )

    type: ZoneType = Field(default=ZoneType.NORMAL, alias="zone")
    color: str | None = None
    max_drones: Capacity = 1


@dataclass(frozen=True)
class Zone(Occupiable):
    """A hub on the map: a place drones rest between turns."""

    name: str
    coordinates: Location
    attributes: ZoneAttribute

    @property
    def capacity(self) -> Capacity:
        """The zone's max_drones."""
        return self.attributes.max_drones


@dataclass(frozen=True)
class TerminalZone(Zone):
    """A start or end zone. §VII.4: its declared max_drones is ignored."""

    @property
    def capacity(self) -> Capacity:
        """Always UNLIMITED: every drone may wait at start or end."""
        return UNLIMITED
