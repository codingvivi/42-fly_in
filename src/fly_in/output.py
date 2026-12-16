"""Turning the turn log into text: the required lines, colors, stats."""

from typing import Final, NamedTuple

from .model import Drone, Zone
from .planning import Plan
from .simulation import Turn, TurnReport

RESET = "\033[0m"
DIM = "\033[2m"

# map colors are free-form words (subject: "no fixed list"), so known ones
# get a 256-color code and anything else is printed uncolored
COLORS: dict[str, int] = {
    "black": 240,  # true black vanishes on a dark terminal, so dark gray
    "gray": 245,
    "grey": 245,
    "white": 15,
    "red": 196,
    "darkred": 88,
    "maroon": 88,
    "crimson": 161,
    "orange": 208,
    "brown": 130,
    "gold": 220,
    "yellow": 226,
    "lime": 118,
    "green": 40,
    "cyan": 51,
    "blue": 33,
    "purple": 129,
    "violet": 177,
    "magenta": 201,
    "pink": 213,
}
# "rainbow" gets one of these per letter
RAINBOW = (196, 208, 226, 40, 33, 129)

# 0 won't change thus final
# mypy would complain otherwise
DRONE_KEY: Final = 0


def _fg(code: int) -> str:
    """ANSI escape that sets the text color to 256-color code."""
    return f"\033[38;5;{code}m"


def paint(text: str, color: str | None) -> str:
    """Wrap text in the ANSI code for a map color; unknown -> unchanged."""
    if color is None:
        return text

    name = color.lower()
    if name == "rainbow":
        return (
            "".join(
                _fg(RAINBOW[i % len(RAINBOW)]) + ch
                for i, ch in enumerate(text)
            )
            + RESET
        )

    code = COLORS.get(name)
    if code is None:
        return text

    return f"{_fg(code)}{text}{RESET}"


def format_turn(turn: Turn, color: bool = False) -> str:
    """One output line: D<id>-<place> per drone that moved, by drone id.

    A drone still in flight toward a restricted zone shows the connection
    name. With color on, zones are painted in their map color and
    connections are dimmed; the text itself is the same either way.
    """
    parts: list[str] = []
    # sort by drone ID
    for drone, place in sorted(turn.items(), key=lambda kv: kv[DRONE_KEY].id):
        name = place.name
        if color:
            if isinstance(place, Zone):
                name = paint(name, place.attributes.color)
            else:
                name = f"{DIM}{name}{RESET}"
        parts.append(f"{drone}-{name}")
    return " ".join(parts)


# ~~~~~ stats ~~~~~
class Stats(NamedTuple):
    """Secondary metrics from the subject's scoring section.

    turns          -- total simulation turns, the main score
    drones         -- drones delivered
    lanes          -- lanes that carried at least one drone
    avg_turns      -- average turn a drone lands on
    avg_moves      -- average drones moving per turn
    path_cost      -- sum over drones of their lane's weighted length
    """

    turns: int
    drones: int
    lanes: int
    avg_turns: float
    avg_moves: float
    path_cost: int


def stats(log: list[Turn], plan: Plan) -> Stats:
    """Compute the stats of a finished run from its turn log and plan."""
    landed: dict[int, int] = {}
    for turn_nbr, turn in enumerate(log, start=1):
        # Loop and write until drone disappears
        # to get landing turn
        for drone in turn:
            landed[drone.id] = turn_nbr

    drones = len(landed)

    moves = sum(len(turn) for turn in log)

    return Stats(
        turns=len(log),
        drones=drones,
        lanes=len(set(plan.assignment)),  # remove dupes
        avg_turns=sum(landed.values()) / drones if drones else 0.0,
        avg_moves=moves / len(log) if log else 0.0,  # moves / turns
        path_cost=sum(plan.lanes[i].length for i in plan.assignment),
    )


def format_stats(s: Stats) -> str:
    """Stats as a short multi-line summary."""
    return "\n".join(
        (
            f"turns:            {s.turns}",
            f"drones:           {s.drones}",
            f"lanes used:       {s.lanes}",
            f"avg turns/drone:  {s.avg_turns:.2f}",
            f"avg moves/turn:   {s.avg_moves:.2f}",
            f"total path cost:  {s.path_cost}",
        )
    )


# ~~~~~ per-turn reports ~~~~~
# how many drone names a report line lists before cutting off
_MAX_LISTED = 8


def _names(drones: list[str]) -> str:
    """Comma-separated, cut off after _MAX_LISTED with the full count."""
    listed = ", ".join(drones[:_MAX_LISTED])
    if len(drones) > _MAX_LISTED:
        listed += f", ... ({len(drones)} in all)"
    return listed


def _usage(name: str, used: int, capacity: int) -> str:
    """'name used/capacity', marked (full) when nothing more fits."""
    full = " (full)" if used >= capacity else ""
    return f"{name} {used}/{capacity}{full}"


def format_occupancy(report: TurnReport, color: bool = False) -> list[str]:
    """Zone and connection use after one turn, against their capacity.

    Start and end are left out: they hold any number of drones. A
    connection counts the drones that started crossing it this turn,
    which is what max_link_capacity limits.
    """
    zones = [
        _usage(
            paint(zone.name, zone.attributes.color) if color else zone.name,
            used,
            zone.capacity,
        )
        for zone, used in report.zones
    ]
    links = [
        _usage(
            f"{DIM}{link.name}{RESET}" if color else link.name,
            used,
            link.capacity,
        )
        for link, used in report.links
    ]
    return [
        f"turn {report.turn} zones: {', '.join(zones) or 'none'}",
        f"turn {report.turn} links: {', '.join(links) or 'none'}",
    ]


def format_fleet(report: TurnReport) -> list[str]:
    """Where the fleet is after one turn, and who left and landed."""
    lines = [
        f"turn {report.turn} fleet: {report.waiting} waiting, "
        f"{report.in_zones} in zones, {report.in_flight} in flight, "
        f"{report.delivered} delivered"
    ]
    if report.departed:
        departed = [str(drone) for drone in report.departed]
        lines.append(f"turn {report.turn} departed: {_names(departed)}")
    if report.landed:
        landed = [
            f"{drone} (planned {planned})"
            for drone, planned in report.landed
        ]
        lines.append(f"turn {report.turn} landed: {_names(landed)}")
    return lines


def late_landings(report: TurnReport) -> list[tuple[Drone, int]]:
    """(drone, planned turn) for drones that landed off their plan."""
    return [
        (drone, planned)
        for drone, planned in report.landed
        if planned != report.turn
    ]
