"""Choosing lanes and turning them into a schedule.

Planner runs successive shortest paths on the planning graph; Plan is
what comes out: the lanes, and which drone flies which.
"""

import heapq
import logging
from collections import Counter
from itertools import count
from typing import NamedTuple, Self

from .cost import ZERO, Cost
from .graph import Arc, Graph, Node
from .lane import Lane
from .model import Network

logger = logging.getLogger(__name__)


class Plan(NamedTuple):
    """The chosen lanes and who flies them.

    turns      -- predicted turn the last drone lands
    lanes      -- the routes used
    assignment -- assignment[k] is the lane index of the k-th drone sent
    """

    turns: int
    lanes: list[Lane]
    assignment: list[int]

    @classmethod
    def from_lanes(cls, lanes: list[Lane], nb_drones: int) -> Self:
        """Hand the drones out over lanes and predict the turn count.

        Drones go out one at a time, each to the lane where it lands
        soonest: a lane of length L with n drones already on it delivers
        the next one on turn L + n. turns is the turn the last drone
        lands. A lane that would only slow things down gets no drones.
        """
        if not lanes:
            raise ValueError("no lanes to score")

        # lane length and lane (given number as ID)
        heap = [(lane.length, i) for i, lane in enumerate(lanes)]
        # turn the list into a heap
        heapq.heapify(heap)

        turns = 0
        assignment: list[int] = []

        for _ in range(nb_drones):
            # pop the lane where the next drone lands soonest
            lands, i = heapq.heappop(heap)
            # add drone (index of assignment) to lane no. i
            assignment.append(i)
            # update total turns
            turns = lands
            # put the lane back:
            # its next drone lands one turn later
            heapq.heappush(heap, (lands + 1, i))
        return cls(turns, lanes, assignment)


class NodePq(NamedTuple):
    """A heap entry for the search. Field order is sort order."""

    cost_to: Cost
    # breaks key ties, so two Nodes never get compared
    tie: int
    node: Node


class ArcVisit(NamedTuple):
    """Cheapest known way into a node, and the arc it came in on."""

    cost_to: Cost
    via: Arc | None


class Planner:
    """Picks the set of lanes that delivers every drone in the fewest turns.

    Successive shortest paths: each round adds one lane along the
    cheapest route that still has room (possibly rerouting earlier lanes
    through twins), then the flow is read back as lanes and scored. More
    lanes are not always better -- a long lane can be slower than
    queueing on a short one -- so every round is scored and the best
    one kept.

    graph -- the planning graph; its arcs' flow is the current set of lanes
    h     -- Johnson potentials, one per node (missing = ZERO); they keep
             every reduced cost >= 0 so Dijkstra works despite twins
             having negative costs
    """

    def __init__(self, network: Network) -> None:
        """Build the planning graph for network, with no lanes yet."""
        self.network = network
        self.graph = Graph(network)
        self.h: dict[Node, Cost] = {}

    def run(self) -> Plan:
        """Add lanes one at a time; return the best-scoring plan.

        Stops when the graph is saturated or there is one lane per drone.
        Raises ValueError if end can't be reached at all.
        """
        nb_drones = len(self.network.drones)
        best: Plan | None = None

        for round_ in range(1, nb_drones + 1):
            # fails if everything full
            if not self.add_lane():
                logger.info("graph saturated after %d lane(s)", round_ - 1)
                break

            opposing = self.graph.opposing_flows()
            if opposing:
                raise AssertionError(f"opposing flow on {opposing}")

            candidate = Plan.from_lanes(self.graph.decompose(), nb_drones)
            logger.debug(
                "round %d: %d lane(s), %d turns",
                round_,
                len(candidate.lanes),
                candidate.turns,
            )
            _log_lanes(candidate)
            # strict <: on a tie, fewer lanes is the simpler plan
            if best is None or candidate.turns < best.turns:
                logger.debug("round %d: new best plan", round_)
                best = candidate

        if best is None:
            raise ValueError(
                f"no route from {self.network.start.name} "
                f"to {self.network.end.name}"
            )
        logger.info("plan: %d lane(s), %d turns", len(best.lanes), best.turns)
        return best

    def add_lane(self) -> bool:
        """One round: search, push one unit along the path, update h.

        Returns False, changing nothing, if no route has room left.
        """
        # dijkstra, but on graph (with arcs)
        path, dist = self.search()
        if path is None:
            return False
        logger.debug("augmenting path: %s", _PathText(path))
        # add +1 to flow
        for arc in path:
            arc.push()
        # update johnson potentials
        self.update_potentials(dist)
        return True

    def search(self) -> tuple[list[Arc] | None, dict[Node, Cost]]:
        """Cheapest source -> sink path over arcs that still have room.

        Arcs are weighted by reduced cost (see reduced_cost), which the
        potentials keep >= 0 even on twins with negative cost.

        Returns (path, dist):
          path -- the arcs from source to sink, or None if sink is
                  unreachable
          dist -- reduced distance to every node reached, to fold into h
                  (update_potentials) before the next search
        The search does not stop at the sink: every reachable node needs
        its final distance, or the next search can meet negative reduced
        costs.
        """
        source = self.graph.source
        best: dict[Node, ArcVisit] = {source: ArcVisit(ZERO, None)}
        tie = count()
        heap = [NodePq(ZERO, next(tie), source)]

        while heap:
            cost_to, _, node = heapq.heappop(heap)
            if cost_to > best[node].cost_to:
                continue

            for arc in self.graph.arcs_from(node):
                if arc.residual <= 0:
                    continue

                reduced = self.reduced_cost(arc)
                # if johnsoning didn't work
                if reduced < ZERO:
                    raise ValueError(
                        f"negative reduced cost {reduced} on "
                        f"{arc.tail} -> {arc.head}"
                    )

                n_cost_to = cost_to + reduced
                if (
                    arc.head not in best
                    or n_cost_to < best[arc.head].cost_to
                ):
                    best[arc.head] = ArcVisit(n_cost_to, arc)
                    heapq.heappush(
                        heap, NodePq(n_cost_to, next(tie), arc.head)
                    )

        dist = {node: visit.cost_to for node, visit in best.items()}
        logger.debug("search reached %d node(s)", len(dist))
        if self.graph.sink not in best:
            logger.debug("sink unreachable in residual graph")
            return None, dist
        return self._walk_back(best, self.graph.sink), dist

    def reduced_cost(self, arc: Arc) -> Cost:
        """arc.cost + h[tail] - h[head]: the cost the search uses."""
        return (
            arc.cost
            + self.h.get(arc.tail, ZERO)
            - self.h.get(arc.head, ZERO)
        )

    def update_potentials(self, dist: dict[Node, Cost]) -> None:
        """Fold one search's distances into h: h[v] += dist[v].

        Nodes the search didn't reach keep their potential; they can't be
        reached by later searches either, since flow only removes room.
        """
        for node, d in dist.items():
            self.h[node] = self.h.get(node, ZERO) + d

    @staticmethod
    def _walk_back(best: dict[Node, ArcVisit], end: Node) -> list[Arc]:
        """Follow the via arcs back from end; return them source-first."""
        path: list[Arc] = []
        while (arc := best[end].via) is not None:
            path.append(arc)
            end = arc.tail
        return path[::-1]


def _node_text(node: Node) -> str:
    """A node as zone_in / zone_out."""
    return f"{node.zone.name}_{node.side.value}"


class _PathText:
    """An augmenting path, formatted only if the log line is emitted.

    Twins (cap 0) are drawn as ~>: following one takes back flow
    that an earlier lane sent the other way.
    """

    def __init__(self, path: list[Arc]) -> None:
        """Keep the path; nothing is formatted yet."""
        self.path = path

    def __str__(self) -> str:
        """start_out -> a_in -> ..., then the path's real cost."""
        parts = [_node_text(self.path[0].tail)]
        total = ZERO
        for arc in self.path:
            parts.append("~>" if arc.cap == 0 else "->")
            parts.append(_node_text(arc.head))
            total = total + arc.cost
        return f"{' '.join(parts)} (cost {total.turns}, {total.priority})"


def _log_lanes(plan: Plan) -> None:
    """Debug-log each lane of plan: its zones, length and drone count."""
    if not logger.isEnabledFor(logging.DEBUG):
        return
    drones = Counter(plan.assignment)
    for i, lane in enumerate(plan.lanes):
        logger.debug(
            "  lane %d: %s, %d turns, %d drone(s)",
            i,
            "-".join(zone.name for zone in lane.zones),
            lane.length,
            drones[i],
        )
