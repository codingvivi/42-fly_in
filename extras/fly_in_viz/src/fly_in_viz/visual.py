"""A window that replays the turn log on the map, one turn at a time."""

import tkinter as tk
from typing import Literal

from fly_in.model import Connection, Drone, Network, Occupiable, Zone
from fly_in.simulation import Turn

Frame = dict[Drone, Occupiable]
"""Where every drone is after one turn (frame 0 = before turn 1)."""

Point = tuple[float, float]

WIDTH, HEIGHT, MARGIN = 900, 600, 60
# largest sizes; dense maps get smaller ones (see _fit)
ZONE_R, DRONE_R = 14, 11
# below this many pixels between neighbouring zones, names start hidden
NAME_MIN_SPACING = 80
STEP_MS = 600


def frames(network: Network, log: list[Turn]) -> list[Frame]:
    """Every drone's place after each turn, starting from all at start.

    A turn only lists the drones that moved, so each frame is the one
    before it with those moves applied. len(result) == len(log) + 1.
    """
    current: Frame = dict.fromkeys(network.drones, network.start)
    result = [current]
    for turn in log:
        # copy, then overwrite only the drones that moved
        current = {**current, **turn}
        result.append(current)
    return result


def crowds(frame: Frame) -> dict[Occupiable, list[Drone]]:
    """Group a frame by place: who is where, drones in id order."""
    groups: dict[Occupiable, list[Drone]] = {}
    for drone in sorted(frame, key=lambda d: d.id):
        groups.setdefault(frame[drone], []).append(drone)
    return groups


class Visualizer:
    """Draws the map once, then redraws the drones for the shown turn.

    space: play / pause    right / left: one turn forward / back
    l: show / hide zone names
    """

    def __init__(self, network: Network, log: list[Turn]) -> None:
        self.frames = frames(network, log)
        self.network = network
        self.turn = 0
        self.playing = False
        # id of the scheduled next playback step, None when not playing
        self.pending: str | None = None

        self.root = tk.Tk()
        self.root.title("fly-in")
        self.canvas = tk.Canvas(
            self.root, width=WIDTH, height=HEIGHT, background="white"
        )
        self.canvas.pack()
        self.status = tk.Label(self.root, font=("Courier", 12))
        self.status.pack()

        self._fit(network.zones)
        self._draw_map()

        self.root.bind("<space>", lambda _e: self.toggle())
        self.root.bind("<Right>", lambda _e: self.show(self.turn + 1))
        self.root.bind("<Left>", lambda _e: self.show(self.turn - 1))
        self.root.bind("l", lambda _e: self.toggle_names())

    def _fit(self, zones: frozenset[Zone]) -> None:
        """Pick the scale and offset that fit every zone in the window."""
        xs = [z.coordinates.x for z in zones]
        ys = [z.coordinates.y for z in zones]
        self.min_x, self.min_y = min(xs), min(ys)
        # max(..., 1): a map that is one line or one point has no span
        span_x = max(max(xs) - self.min_x, 1)
        span_y = max(max(ys) - self.min_y, 1)
        self.scale = min(
            (WIDTH - 2 * MARGIN) / span_x, (HEIGHT - 2 * MARGIN) / span_y
        )
        # self.scale is also the pixel gap between neighbouring zones, so
        # shapes shrink with it: a zone takes at most 60% of that gap
        self.zone_r = min(ZONE_R, self.scale * 0.3)
        self.drone_r = min(DRONE_R, self.scale * 0.3)
        self.show_names = self.scale >= NAME_MIN_SPACING

    def _point(self, place: Occupiable) -> Point:
        """Canvas position: a zone's own spot, a connection's midpoint."""
        if isinstance(place, Connection):
            a, b = (self._point(z) for z in place.zones)
            return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        # only zones are left; the assert tells mypy so
        assert isinstance(place, Zone)
        return (
            MARGIN + (place.coordinates.x - self.min_x) * self.scale,
            MARGIN + (place.coordinates.y - self.min_y) * self.scale,
        )

    def _fill(self, zone: Zone) -> str:
        """The zone's map color if Tk knows that name, else light gray."""
        color = zone.attributes.color
        if color is None:
            return "lightgray"
        try:
            # raises if the name is not a Tk color ("rainbow", "mystery")
            self.root.winfo_rgb(color)
        except tk.TclError:
            return "lightgray"
        return color

    def _draw_map(self) -> None:
        """Connections first so the zones are drawn on top of them."""
        for c in self.network.connections:
            a, b = (self._point(z) for z in c.zones)
            self.canvas.create_line(*a, *b, fill="gray", width=2)

        for zone in self.network.zones:
            x, y = self._point(zone)
            r = self.zone_r
            self.canvas.create_oval(
                x - r, y - r, x + r, y + r,
                fill=self._fill(zone), outline="black",
            )
            # tagged "name" so toggle_names can hide them all in one call
            self.canvas.create_text(
                x, y + r + 8, text=zone.name, font=("Courier", 9),
                tags="name", state=self._name_state(),
            )

    def _name_state(self) -> Literal["normal", "hidden"]:
        """Tk item state for the zone names: shown or hidden."""
        return "normal" if self.show_names else "hidden"

    def toggle_names(self) -> None:
        """Show the zone names if hidden, hide them if shown."""
        self.show_names = not self.show_names
        self.canvas.itemconfigure("name", state=self._name_state())

    def show(self, turn: int) -> None:
        """Redraw the drones as they are after `turn` (clamped to range)."""
        self.turn = max(0, min(turn, len(self.frames) - 1))
        # every drone item carries the "drone" tag, so one call clears all
        self.canvas.delete("drone")

        for place, drones in crowds(self.frames[self.turn]).items():
            x, y = self._point(place)
            # up-right of the place, so the zone itself stays visible
            x, y = x + self.zone_r, y - self.zone_r
            # one marker per place: the name if alone, else the count
            label = str(drones[0]) if len(drones) == 1 else str(len(drones))
            r = self.drone_r
            self.canvas.create_oval(
                x - r, y - r, x + r, y + r, fill="black", tags="drone"
            )
            # font shrinks with the marker; 6pt is still readable
            size = max(6, round(r * 0.7))
            self.canvas.create_text(
                x, y, text=label, fill="white",
                font=("Courier", size, "bold"), tags="drone",
            )

        last = len(self.frames) - 1
        state = "playing" if self.playing else "paused"
        self.status.config(text=f"turn {self.turn}/{last}  ({state})")

    def toggle(self) -> None:
        """Play / pause. Playing from the last turn starts over."""
        self.playing = not self.playing
        if self.playing:
            if self.turn == len(self.frames) - 1:
                self.turn = 0
            self.show(self.turn)
            self._schedule()
        else:
            # drop the pending step, or a quick pause + play would
            # leave two playback chains running at once
            if self.pending is not None:
                self.root.after_cancel(self.pending)
                self.pending = None
            self.show(self.turn)

    def _schedule(self) -> None:
        """Ask Tk to call _tick once, STEP_MS from now."""
        self.pending = self.root.after(STEP_MS, self._tick)

    def _tick(self) -> None:
        """One step of playback; schedule the next unless at the end."""
        self.pending = None
        self.show(self.turn + 1)
        if self.turn == len(self.frames) - 1:
            self.playing = False
            # redraw once more so the status line says "paused"
            self.show(self.turn)
        else:
            self._schedule()

    def run(self) -> None:
        """Show turn 0 and hand control to Tk until the window closes."""
        self.show(0)
        self.root.mainloop()
