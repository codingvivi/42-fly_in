"""Replaying a plan turn by turn: who departs when, and every move."""

import logging
from typing import NamedTuple

from .lane import Lane
from .model import (
    Connection,
    Drone,
    Network,
    Occupiable,
    Zone,
    ZoneType,
)
from .occupancy import Occupancy
from .planning import Plan

logger = logging.getLogger(__name__)

# how many drone names a lane's debug line lists before cutting off
_MAX_LISTED = 8


class Flight(NamedTuple):
    """One drone's part of the plan.

    drone   -- who flies
    lane    -- the zones it visits, start to end
    departs -- the turn it leaves start (turns count from 1)
    """

    drone: Drone
    lane: Lane
    departure_turn: int


def flights(network: Network, plan: Plan) -> list[Flight]:
    """Give every drone its lane and the turn it takes off.

    Drones are sent in id order, the k-th one on lane plan.assignment[k].
    A lane takes one new drone per turn, so the n-th drone on a lane
    (counting from 0) departs on turn n + 1 and lands on turn L + n,
    the same number Plan.from_lanes predicted.
    """

    # The drone name is genned by ID but if it wasn't this would fix it
    drones = sorted(network.drones, key=lambda d: d.id)
    if len(drones) != len(plan.assignment):
        raise ValueError(
            f"{len(drones)} drones but {len(plan.assignment)} assigned"
        )

    # init list with 0s for every lane
    # numbers represent drones on a lane
    sent = [0] * len(plan.lanes)
    result: list[Flight] = []
    # zip up tuples with drones and their lane
    # assignment is indexed by sending order
    # we are sending by ID upwards so this is fine
    for drone, i in zip(drones, plan.assignment, strict=True):
        result.append(Flight(drone, plan.lanes[i], sent[i] + 1))
        sent[i] += 1

    if logger.isEnabledFor(logging.DEBUG):
        for i, n in enumerate(sent):
            if n == 0:
                logger.debug("lane %d: no drones", i)
                continue
            names = [str(f.drone) for f in result if f.lane is plan.lanes[i]]
            listed = ", ".join(names[:_MAX_LISTED])
            if n > _MAX_LISTED:
                listed += f", ... ({n} in all)"
            logger.debug("lane %d: %s, departing turns 1-%d", i, listed, n)
    return result


Turn = dict[Drone, Occupiable]
"""One turn's moves: where each drone that moved ended up."""


class TurnReport(NamedTuple):
    """The state of the fleet after one turn, for -v / -vv output.

    turn      -- the turn this describes, counting from 1
    departed  -- drones that left start this turn
    landed    -- (drone, planned landing turn) for drones that reached
                 end this turn
    waiting   -- drones still at start, not yet departed
    in_zones  -- drones in a zone other than start and end
    in_flight -- drones on a connection, flying into a restricted zone
    delivered -- drones at end, this turn's included
    zones     -- (zone, drones in it) for every occupied zone except
                 start and end, by name
    links     -- (connection, drones that started crossing it) for every
                 connection used this turn, by name
    """

    turn: int
    departed: list[Drone]
    landed: list[tuple[Drone, int]]
    waiting: int
    in_zones: int
    in_flight: int
    delivered: int
    zones: list[tuple[Zone, int]]
    links: list[tuple[Connection, int]]


class Simulation:
    """Replay a plan turn by turn, enforcing every capacity rule.

    Drones follow their flights exactly: no waiting, no rerouting. Each
    drone takes off on its departs turn and then moves every turn until
    it lands. If the plan is sound nothing ever collides; if it isn't,
    the turn that breaks a rule raises ValueError.

    With track on, every turn also appends a TurnReport to reports.
    """

    def __init__(
        self, network: Network, plan: Plan, track: bool = False
    ) -> None:
        """Turn the plan into flights and put every drone at start."""
        self.network = network
        self.flights = flights(network, plan)
        self.track = track
        self.reports: list[TurnReport] = []
        self.occupancy = Occupancy(network.drones, network.start)
        # index into its lane of the last zone each drone reached
        self._pos: dict[Drone, int] = {f.drone: 0 for f in self.flights}
        # the connection between two zones, either way round
        self._link: dict[frozenset[Zone], Connection] = {
            c.zones: c for c in network.connections
        }

    def done(self) -> bool:
        """True once every drone has reached the end of its lane."""
        return all(
            self._pos[f.drone] == len(f.lane.zones) - 1 for f in self.flights
        )

    def run(self) -> list[Turn]:
        """Step until every drone is delivered; return the turn log."""
        log: list[Turn] = []
        while not self.done():
            log.append(self.step(len(log) + 1))
        logger.debug("simulation done: %d turn(s)", len(log))
        return log

    def step(self, turn: int) -> Turn:
        """Play one turn: decide every move, check links, commit together."""
        moves: Turn = {}
        # drones using each connection this turn
        link_use: dict[Connection, int] = {}

        for f in self.flights:
            pos = self._pos[f.drone]

            # if not at departure turn
            # or delivered already
            if turn < f.departure_turn or pos == len(f.lane.zones) - 1:
                continue

            nxt = f.lane.zones[pos + 1]
            link = self._link[frozenset((f.lane.zones[pos], nxt))]
            # if drone is sitting on a connection
            # (only happens for restricted)
            if self.occupancy[f.drone] is link:
                moves[f.drone] = nxt
                continue

            # update link user number
            link_use[link] = link_use.get(link, 0) + 1

            if nxt.attributes.type is ZoneType.RESTRICTED:
                # move into link to extend turn
                moves[f.drone] = link
            else:
                # normal into next
                moves[f.drone] = nxt

        for link, n in link_use.items():
            if n > link.capacity:
                raise ValueError(
                    f"turn {turn}: {link.name} carries {n} drones, "
                    f"max {link.capacity}"
                )
        # move all drones according to previous code
        self.occupancy.move_all(moves)

        # if entered zone, advance in flight plan
        for drone, target in moves.items():
            if isinstance(target, Zone):
                self._pos[drone] += 1

        if self.track:
            self.reports.append(self._report(turn, moves, link_use))

        # return moves for printing and logging
        return moves

    def _report(
        self, turn: int, moves: Turn, link_use: dict[Connection, int]
    ) -> TurnReport:
        """Snapshot the fleet after turn's moves have been committed."""
        start, end = self.network.start, self.network.end
        departed = [f.drone for f in self.flights if f.departure_turn == turn]
        # n-th drone on a lane departs on n + 1
        # and lands on L + n
        landed = [
            (f.drone, f.departure_turn + f.lane.length - 1)
            for f in self.flights
            if moves.get(f.drone) == end
        ]
        waiting = sum(f.departure_turn > turn for f in self.flights)
        # if current occupancy is a connection
        in_flight = sum(
            isinstance(self.occupancy[f.drone], Connection)
            for f in self.flights
        )
        delivered = self.occupancy.occupants(end)
        zones = [
            (zone, self.occupancy.occupants(zone))
            for zone in sorted(self.network.zones, key=lambda z: z.name)
            if zone not in (start, end) and self.occupancy.occupants(zone)
        ]
        links = sorted(link_use.items(), key=lambda kv: kv[0].name)
        return TurnReport(
            turn,
            departed,
            landed,
            waiting,
            len(self.flights) - waiting - in_flight - delivered,
            in_flight,
            delivered,
            zones,
            links,
        )
