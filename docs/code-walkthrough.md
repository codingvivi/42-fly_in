# Code walkthrough

## Repository layout

```text
.
├── Makefile
├── pyproject.toml          project metadata, dependencies, tool config
├── uv.lock                 exact dependency versions
├── data/maps/              the subject's maps + edge/ (hand-made edge cases)
├── src/fly_in/
│   ├── __main__.py         command line entry point
│   ├── parser.py           map file -> Network
│   ├── model/              the parsed map (pydantic)
│   │   ├── occupiable.py   what zones and connections have in common
│   │   ├── zone.py         Zone, TerminalZone, ZoneType, ZoneAttribute, Location
│   │   ├── connection.py   Connection
│   │   ├── drones.py       Drone
│   │   └── network.py      Network, the map from the map file
│   ├── cost.py             Cost: (turns, priority)
│   ├── lane.py             Lane: one route
│   ├── graph.py            the planning graph: Node, Arc, Graph
│   ├── planning.py         Planner (SSP) and Plan
│   ├── occupancy.py        where every drone is right now
│   ├── simulation.py       the turn loop
│   ├── output.py           turn lines, colors, stats
│   └── logs.py             -v / -vv logging setup
├── tests/                  pytest suite (not turned in)
├── scripts/turns.sh        turn count of every map
├── docs/
│   ├── algorithm.md        how the planning works, with worked examples
│   ├── code-walkthrough.md this tour of the code
│   ├── design-decisions.md why the classes look the way they do
│   ├── readme-diagrams/    the docs' diagrams: plantuml sources + rendered SVGs
│   └── notes/              working notes
└── extras/fly_in_viz/      Tk replay window, a personal tool (not turned in)
```

The package lives under `src/`
(the **src layout**),
so tests and tools import the installed package
rather than whatever happens to be in the current directory.

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="readme-diagrams/06-module-layering-dark.svg">
  <img alt="Which module imports which" src="readme-diagrams/06-module-layering.svg">
</picture>
-->

![Which module imports which](readme-diagrams/06-module-layering-dark.svg)

Modules only import "downward",
avoiding circular dependencies.

## The pipeline

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="readme-diagrams/01-pipeline-dark.svg">
  <img alt="Pipeline: map file, parser, network, graph, planner, plan, simulation, output" src="readme-diagrams/01-pipeline.svg">
</picture>
-->

![Pipeline: map file, parser, network, graph, planner, plan, simulation, output](readme-diagrams/01-pipeline-dark.svg)

[`__main__.main`](../src/fly_in/__main__.py) runs the whole program
in five steps:

1. **Arguments and logging.**
   `-v` flags are counted and turned into a log level
   ([`Verbosity`](../src/fly_in/logs.py)).
1. **Parse.**
   `MapParser(path).parse_file()` returns a `Network`
   or raises `ParseError`.
1. **Plan.**
   `Planner(network).run()` returns a `Plan`:
   the lanes, and which drone flies which,
   or raises `ValueError` if the end can't be reached.
1. **Simulate.**
   `Simulation(network, plan).run()` returns the turn log.
1. **Print.**
   One line per turn on stdout,
   colored if stdout is a terminal.
   At `-v`, each turn line is followed on stderr
   by that turn's zone and connection use,
   and at `-vv` by where the fleet is and who departed and landed.
   The stats come last, at `-v`.

Failures are printed as one line on stderr with exit code 1:
any error while parsing (a bad map, a missing or unreadable file),
an unreachable end,
and the checks that guard against planning bugs
(a capacity broken during the simulation, opposing flow on a connection).
The full traceback is only shown at `-vv`.
Anything else is a bug and is left to crash loudly.

## Parsing

[`MapParser`](../src/fly_in/parser.py) reads the file line by line.

- `_cleaned_data` opens in a `with` block
  and yields `(line number, text)` pairs,
  with comments and blank lines removed.
- Each line is split into its first word and the rest.
  If the first word matches an entry of the [`Keyword`](../src/fly_in/parser.py) enum,
  the matching parse method runs.
- Rules that span several lines
  (unique names, connections only between known zones,
  no duplicate connection in either direction,
  exactly one start and one end)
  need what has been seen so far,
  so the parser is a class that accumulates that state.
  Connections are stored by the *unordered* pair of names
  (a `frozenset`),
  so `a-b` and `b-a` collide.
- Helpers that only transform text
  (`_split_metadata`, `_tokenize_metadata`, ...)
  are module-level functions,
  since they don't touch the parser's state.
- Metadata values are validated by pydantic
  (see [Pydantic](design-decisions.md#pydantic)),
  and pydantic's errors are reworded into
  `ParseError("line N: cause")`.
- Once every line is read,
  `_build_network` checks the required lines are present
  and builds the `Network`,
  whose own validator rejects zones that no connection touches.

## The model

[`model/`](../src/fly_in/model/__init__.py) is the map, as data:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="readme-diagrams/02-model-classes-dark.svg">
  <img alt="Class diagram of the model: Occupiable, Zone, TerminalZone, Connection, Network and friends" src="readme-diagrams/02-model-classes.svg">
</picture>
-->

![Class diagram of the model: Occupiable, Zone, TerminalZone, Connection, Network and friends](readme-diagrams/02-model-classes-dark.svg)

- [`Occupiable`](../src/fly_in/model/occupiable.py):
  an abstract base class for anything a drone can be in,
  which has a name and a `capacity`.
- [`Zone`](../src/fly_in/model/zone.py):
  a name, a [`Location`](../src/fly_in/model/zone.py) (x, y)
  and a [`ZoneAttribute`](../src/fly_in/model/zone.py)
  (type, color, `max_drones`).
  Its capacity is `max_drones`.
- [`TerminalZone`](../src/fly_in/model/zone.py):
  a `Zone` whose capacity is always unlimited,
  used for start and end.
- [`ZoneType`](../src/fly_in/model/zone.py):
  an enum of the four zone types,
  that stores  `cost`, `is_passable` and `is_preferred` from the spec.
- [`Connection`](../src/fly_in/model/connection.py):
  a name, exactly two zones (a `frozenset`) and `max_link_capacity`,
  plus `connected_to(zone)` for the zone at the other end.
- [`Drone`](../src/fly_in/model/drones.py):
  just an id, printed as `D<id>`.
- [`Network`](../src/fly_in/model/network.py):
  all of the above,
  plus `adjacent`, each zone's neighbours.

## Planning

[`graph.py`](../src/fly_in/graph.py) and [`planning.py`](../src/fly_in/planning.py)
implement the algorithm described in [algorithm.md](algorithm.md):

- `Graph` builds the planning graph from a `Network`,
  and can list arcs (`arcs_from`, `arcs`),
  read the flow back as lanes (`decompose`)
  and check for head-on flow (`opposing_flows`).
- `Planner` holds the graph and the potentials,
  and runs the SSP rounds:
  `run` → `add_lane` → `search` → `Arc.push` → `update_potentials`.
- `Plan` is the result:
  the predicted turn count,
  the lanes,
  and `assignment`, the lane of each drone in sending order.

## The main loop: simulation

[`Simulation`](../src/fly_in/simulation.py) replays the plan.

First, [`flights`](../src/fly_in/simulation.py) turns the plan into one
`Flight` per drone:
its lane,
and the turn it leaves start
(drones are sent in id order, and a lane's *n*-th drone, counting from 0, leaves on turn *n + 1*).

Then `run` calls `step` once per turn
until every drone has reached the end of its lane.
Each `step`:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="readme-diagrams/09-simulation-turn-dark.svg">
  <img alt="One simulation turn: decide moves, check links, commit, advance" src="readme-diagrams/09-simulation-turn.svg">
</picture>
-->

![One simulation turn: decide moves, check links, commit, advance](readme-diagrams/09-simulation-turn-dark.svg)

1. **Decides every move first**, without moving anyone.
   For each drone that has left and not landed:
   - if it's on a connection (flying into a restricted zone),
     it **must** land in that zone this turn;
   - if the next zone is restricted,
     it moves onto the connection;
   - otherwise it moves into the next zone.
1. **Checks connection capacity**:
   how many drones start crossing each connection this turn.
1. **Commits all moves at once**
   with [`Occupancy.move_all`](../src/fly_in/occupancy.py).
   All departures are counted before arrivals,
   so a drone leaving a zone frees its spot for a drone arriving in the same turn,
   as the subject requires.
   If any zone or connection would end up over capacity,
   nothing moves and it raises.
1. **Advances** every drone that landed in a zone to its next lane position,
   and returns the moves as that turn's log entry.

Drones that reach the end are no longer moved or printed.

Restricted zones, turn by turn:

| turn | drone is | printed as |
|---|---|---|
| t | on the connection | `D3-start-slow_path1` |
| t + 1 | in the restricted zone | `D3-slow_path1` |

The plan already predicted the turn count,
so the simulation is really a second, independent check:
a planning bug shows up as a capacity error,
not as silently wrong output.
The tests check that every drone lands on the turn the plan predicted.

With `track=True`,
which `main` sets whenever `-v` is on,
every `step` also appends a [`TurnReport`](../src/fly_in/simulation.py)
to `reports`:
who departed and landed this turn (with each landing's planned turn),
how many drones are waiting, in zones, in flight and delivered,
and how full every occupied zone and every used connection is.
Plain runs leave it off and build no reports.

## Occupancy

[`Occupancy`](../src/fly_in/occupancy.py) is where every drone is right now:
a mapping from each `Drone` to the zone or connection it's in,
plus a count per place,
so `has_room(place)` doesn't have to scan every drone.

## Output and stats

[`output.py`](../src/fly_in/output.py)
turns each turn's moves into `D<id>-<place>` sorted by drone id
(`format_turn`),
paints them (`paint`),
and computes the secondary metrics (`stats`, `Stats`).

It also turns each `TurnReport` into the lines printed between the turn lines:
`format_occupancy` for zone and connection use against capacity at `-v`,
`format_fleet` for the fleet, departures and landings at `-vv`.
`late_landings` lists drones that landed on a different turn than planned;
`main` logs each one as a warning, which should never happen.
