*This project has been created as part of the 42 curriculum by lrain.*

# Fly-in

## Description

Fly-in routes a fleet of drones
from a start zone to an end zone
through a network of connected zones,
in as few simulation turns as possible.

The map is a text file.
It lists the zones (with coordinates, a type, a color and a capacity),
the connections between them (with their own capacity),
and how many drones have to make the trip.
Zones can be `normal` (1 turn to enter),
`priority` (1 turn, but preferred),
`restricted` (2 turns to enter, spent on the connection)
or `blocked` (never enterable).
Every zone and connection holds a limited number of drones per turn,
except start and end, which hold any number.

The program reads the map,
plans which routes the drones take and when each one leaves,
then replays that plan turn by turn,
checking every movement and capacity rule as it goes.
It prints one line per turn,
listing every drone that moved and where it moved to.

Planning is done with a **min-cost flow** algorithm,
**successive shortest paths**,
which finds the best set of routes for the whole fleet at once
instead of sending every drone down the same shortest path.
Every provided map, including the optional challenger map,
finishes under its target turn count
(see [Benchmarks](#benchmarks)).

No graph library is used:
the graph, the search and the flow algorithm are all written from scratch.
The only runtime dependency is [pydantic](https://docs.pydantic.dev),
used to validate the parsed map.

## Instructions

### Requirements

- Python 3.11 or later
- [uv](https://docs.astral.sh/uv/) (installs everything else)

### Install

```sh
make install        # uv sync: creates .venv with pydantic + dev tools
```

### Run

```sh
make run MAP=data/maps/medium/02_circular_loop.txt
make run MAP=data/maps/hard/01_maze_nightmare.txt V=-v    # + stats
make run MAP=data/maps/hard/01_maze_nightmare.txt V=-vv   # + debug log
```

or directly:

```sh
uv run python -m fly_in [-v | -vv] <map-file>
```

| flag | prints (on stderr) |
|---|---|
| *(none)* | only warnings and errors |
| `-v` | map summary, the chosen plan, and end-of-run stats |
| `-vv` | everything above, plus every parsed line, every planning round, and the full traceback on errors |

The turn lines themselves always go to stdout,
so `python -m fly_in map.txt > out.txt` captures exactly the required output
and nothing else.

Exit codes:
`0` on success,
`1` if the map is invalid or the end can't be reached
(with a one-line message such as `ParseError: line 4: ...`),
`2` on wrong usage.

### Other Makefile rules

| rule | does |
|---|---|
| `make debug` | runs the program under `pdb` (same `MAP=` / `V=`) |
| `make lint` | `flake8` + `mypy` with the subject's flags |
| `make lint-strict` | `flake8` + `mypy --strict` |
| `make lint-all` | `ruff` + `flake8` + `mypy --strict` |
| `make test` | the pytest suite |
| `make clean` / `make fclean` | remove caches / also remove `dist/` |
| `sh scripts/turns.sh` | turn count of every provided map |

## Example input and output

### A fork

`data/maps/easy/02_simple_fork.txt`:

```text
nb_drones: 4

start_hub: start 0 0 [color=green]
hub: junction 1 0 [color=yellow max_drones=2]
hub: path_a 2 1 [color=blue]
hub: path_b 2 -1 [color=blue]
end_hub: goal 3 0 [color=red]

connection: start-junction [max_link_capacity=2]
connection: junction-path_a
connection: junction-path_b
connection: path_a-goal
connection: path_b-goal
```

```text
$ uv run python -m fly_in data/maps/easy/02_simple_fork.txt
D1-junction D2-junction
D1-path_b D2-path_a D3-junction D4-junction
D1-goal D2-goal D3-path_b D4-path_a
D3-goal D4-goal
```

Two drones leave every turn,
because the junction and the link into it both hold two.
They split at the junction,
one per branch,
so nobody ever waits.
4 turns, target ≤ 8.

### Priority and restricted zones

`data/maps/medium/03_priority_puzzle.txt`
has a fast route through two `priority` zones
and a slow one through a `restricted` zone:

```text
nb_drones: 5

start_hub: start 0 0 [color=green]
hub: slow_path1 1 -1 [zone=restricted color=red]
hub: slow_path2 2 -1 [color=red]
hub: fast_junction 1 0 [zone=priority color=blue max_drones=2]
hub: fast_path 2 0 [zone=priority color=blue]
hub: merge_point 3 0 [color=yellow max_drones=3]
end_hub: goal 4 0 [color=green]

connection: start-slow_path1
connection: start-fast_junction
connection: slow_path1-slow_path2
connection: slow_path2-merge_point
connection: fast_junction-fast_path
connection: fast_path-merge_point
connection: merge_point-goal [max_link_capacity=2]
```

```text
$ uv run python -m fly_in -v data/maps/medium/03_priority_puzzle.txt
INFO __main__: data/maps/medium/03_priority_puzzle.txt: 5 drones, 7 zones, 7 connections
INFO fly_in.planning: graph saturated after 2 lane(s)
INFO fly_in.planning: plan: 2 lane(s), 6 turns
D1-fast_junction D3-start-slow_path1
D1-fast_path D2-fast_junction D3-slow_path1 D5-start-slow_path1
D1-merge_point D2-fast_path D3-slow_path2 D4-fast_junction D5-slow_path1
D1-goal D2-goal D3-merge_point D4-fast_path D5-slow_path2
D2-goal D3-goal D4-merge_point D5-merge_point
D4-goal D5-goal
INFO __main__: stats:
turns:            6
drones:           5
lanes used:       2
avg turns/drone:  5.20
avg moves/turn:   3.67
total path cost:  22
```

`D3-start-slow_path1` is D3 sitting on the connection `start-slow_path1`:
entering a restricted zone takes two turns,
and the first one is spent in flight.
The fast lane is 4 turns long and the slow one 5,
so three drones take the fast lane and two the slow one,
and both lanes finish on turn 6.

### An invalid map

```text
$ uv run python -m fly_in bad.txt
ParseError: line 4: zone: Input should be 'priority', 'normal', 'restricted' or 'blocked'
```

Every parsing error names its line and its cause.
Errors that belong to no single line
(no `start_hub`, a zone nothing connects to)
are reported against `end of file`.

## Visual representation

The program's visual feedback is colored terminal output.

- **Zones are painted in their map color.**
  Every `D<id>-<zone>` has the zone part printed in the `color=` from the map,
  so you can follow a drone along a colored route
  without reading the zone names.
  Colors are free-form words in the map format,
  so the known names
  (`red`, `blue`, `gold`, `crimson`, ...)
  map to 256-color ANSI codes in [`output.py`](src/fly_in/output.py),
  and unknown ones are printed uncolored instead of failing.
  `rainbow` gets one color per letter.
- **Drones in flight are dimmed.**
  When a drone is on a connection toward a restricted zone,
  the connection name is printed dim,
  so you can see at a glance who is mid-transit
  and who has landed.
- **Color only when it's a terminal.**
  Colors switch off automatically when stdout is piped or redirected
  (`sys.stdout.isatty()`),
  so a file or a checking script gets exactly the plain format the subject specifies.
- **Stats with `-v`.**
  The secondary metrics from the subject's scoring section
  (turns, lanes used, average turns per drone, average moves per turn,
  total path cost)
  are printed after the run,
  on stderr so they never mix with the required output.
- **Planning trace with `-vv`.**
  Every planning round logs how many lanes it found and what they would score,
  so you can watch the planner decide how many routes to use.

<!-- screenshot: colored output of a hard map -->

## Algorithm and implementation strategy

The map becomes a planning graph:
every zone is split into an IN and an OUT half joined by an arc that carries its capacity,
and every connection becomes arcs costing `(turns, priority)`.
Planning is a min-cost flow, solved with **successive shortest paths**:
each round, Dijkstra with Johnson potentials finds the cheapest augmenting path
in the residual graph and adds one lane,
rerouting earlier lanes through twin arcs when that's cheaper.
After every round the lanes are read back from the flow and scored in turns,
and the best plan is kept and replayed turn by turn by the simulation.

The full description, with worked examples, is in [docs/algorithm.md](docs/algorithm.md).

## Code walkthrough

A module-by-module tour of the code is in [docs/code-walkthrough.md](docs/code-walkthrough.md).

## Design decisions

The subject asks for a fully object-oriented project
that passes `mypy` and `flake8`.
This section explains the main choices behind the classes,
for readers who haven't used these tools much.

### A few terms

- A **class** describes a kind of object;
  an **instance** is one object of that kind.
- **Inheritance**: a class built on another (`TerminalZone(Zone)`),
  getting everything from it and changing only what differs.
- An **abstract base class** (ABC) can't be instantiated itself.
  It lists methods its subclasses *must* provide.
- **Polymorphism**: code written against the base class
  (`place.capacity`)
  works on any subclass,
  and each subclass answers in its own way.
- **Encapsulation**: an object owns its data,
  and the rest of the code changes it only through its methods,
  which can enforce rules (`Occupancy.move` refuses to overfill).
- **Immutable** (or **frozen**): can't be changed after creation.
- **Hashable**: has a fixed hash,
  so it can be a dict key or a set member.
  In Python, immutable things are hashable
  (`tuple`, `frozenset`, frozen dataclasses);
  mutable ones usually aren't (`list`, `dict`, `set`).

### Pydantic at the boundary

[Pydantic](https://docs.pydantic.dev) checks data against the type hints of a class
when an object is created.
For example, `ZoneAttribute` declares `max_drones: Capacity = 1`,
where `Capacity` is an `int` that must be `>= 1`.
`ZoneAttribute.model_validate({"max_drones": "3"})` gives `max_drones=3`,
converted from the string,
while `"0"` or `"three"` raise a `ValidationError` naming the field.
`extra="forbid"` rejects unknown keys,
so a typo like `[max_drone=2]` fails instead of being silently ignored.

That makes it a good fit for the parser:
the map file is untrusted text,
and pydantic turns it into typed, checked objects,
with an error message for every field.

The model classes use pydantic;
the algorithm classes (`Cost`, `Lane`, `Arc`, `Plan`, ...) don't.
They're built from data that has already been validated,
pydantic's checks would only make them slower,
and they're created far more often.

Two details:

- `ZoneAttribute` is a pydantic `BaseModel`,
  validated straight from the parsed `key=value` dict
  with `ZoneAttribute.model_validate(...)`.
  Its type field uses an **alias**:
  the map calls it `zone=`,
  but `zone.attributes.zone` would be confusing,
  so the field is named `type` and reads `zone` from the input.
- `Capacity` is defined once in [`occupiable.py`](src/fly_in/model/occupiable.py)
  and reused for both `max_drones` and `max_link_capacity`,
  since they're the same concept under two names.

### Frozen model classes

`Location`, `ZoneAttribute`, `Zone`, `Connection` and `Drone` are all frozen.

- **The map doesn't change** while drones fly over it.
  Making that impossible, rather than just not doing it,
  rules out a whole class of bugs.
- **They have to be hashable.**
  A `Connection` stores its zones in a `frozenset`,
  `Occupancy` uses drones and places as dict keys,
  the planning graph keys everything by `Node(zone, side)`,
  and `Simulation` looks connections up by `frozenset({zone_a, zone_b})`.
  A mutable object can't safely be any of those:
  if its hash changed while it's in a dict,
  the dict would never find it again.
- **Equality by value.**
  A frozen dataclass compares its fields,
  so two `Location(1, 2)` are equal.

`Network` is not frozen,
because `adjacent` is a `cached_property`,
which stores its result on the instance after the first use,
and a frozen object can't be written to.
Its fields are `frozenset`s, though,
so its contents can't change either.

### `drone.location`, not `location.drone`

There are two ways to record where drones are:
each zone keeps a set of the drones in it,
or each drone is mapped to the place it's in.
This project does the second,
in a separate [`Occupancy`](src/fly_in/occupancy.py) object.

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme-diagrams/08-drone-to-place-dark.svg">
  <img alt="Occupancy maps each drone to its place, versus zones holding sets of drones" src="docs/readme-diagrams/08-drone-to-place.svg">
</picture>
-->

![Occupancy maps each drone to its place, versus zones holding sets of drones](docs/readme-diagrams/08-drone-to-place-dark.svg)

- **Zones stay frozen.**
  If a zone held its drones,
  it would change every turn,
  and couldn't be hashable,
  which everything above relies on.
- **The map and the state are separate things.**
  The `Network` is what the file says and never changes;
  `Occupancy` is what's happening on this turn.
  The planner only needs the first,
  the simulation needs both.
- **A drone can only be in one place.**
  With `drone -> place`, a drone is a single key with a single value.
  With `place -> drones`, nothing stops the same drone
  from ending up in two zones' sets after a bug.
- **Zones and connections are treated the same.**
  A drone in flight to a restricted zone is on a connection.
  Because `Occupancy` maps to an `Occupiable`,
  it doesn't care which kind of place it is.

The question the simulation asks most often
is "is there room in this place?",
which `place -> drones` would answer directly.
`Occupancy` answers it just as fast
by keeping a count per place next to the main mapping,
updated on every move.

`Occupancy` subclasses `Mapping`,
so it reads like a dict (`occupancy[drone]`, `len`, iteration),
but it has no `__setitem__`:
the only way to move a drone is through `move` and `move_all`,
which enforce capacity.

### `Occupiable`: one interface for zones and connections

Both zones and connections can hold drones,
up to a capacity.
`Occupiable` is an abstract base class with a `name`
and an abstract `capacity` property,
and both inherit from it.
`Occupancy` and `Simulation` only ever ask `place.capacity`,
and get the right answer for each kind:

- `Zone.capacity` is `max_drones`,
- `TerminalZone.capacity` is unlimited
  (the subject says a start or end zone's `max_drones` is ignored),
- `Connection.capacity` is `max_link_capacity`.

The special case for start and end lives in one subclass
instead of `if zone is start or zone is end` checks throughout the code.
`TerminalZone` still keeps the declared `max_drones` in its attributes,
it just doesn't report it.

### Enums that carry behaviour

`ZoneType` doesn't only list the four types,
it also answers `cost`, `is_passable` and `is_preferred`.
The rule "restricted costs 2" lives in exactly one place,
and every other module asks the type
instead of comparing strings.

Other enums:

- `Keyword` is a `StrEnum`,
  so the raw string from the file can be matched against it directly.
- `Verbosity` and `CliArgs` are `IntEnum`s,
  so they can be passed straight to `logging` or used as a list index.
  A plain `Enum` member is not an int,
  so `argv[CliArgs.PATH]` would raise.
- `Side` (`IN` / `OUT`) names the two halves of a split zone.

### NamedTuples for small result types

`Plan`, `Flight`, `Node`, `NodePq` and `ArcVisit` are `NamedTuple`s:
tuples whose fields have names and type hints.

- **Immutable and hashable**:
  `Node` is a dict key all over the planning graph.
- **Ordered like tuples**:
  `NodePq` sorts by its fields in order (cost, then tie-breaker),
  which is exactly what `heapq` needs.
- **Unpackable**:
  `cost_to, _, node = heapq.heappop(heap)`.
- **Lightweight**:
  they're created in large numbers in the search loop,
  and need no methods of their own.

`Plan` also has a classmethod, `Plan.from_lanes`,
an **alternative constructor**:
it builds a `Plan` from lanes by scoring them,
so the scoring logic lives with the type it produces.

### `Cost` instead of a plain tuple

A cost is two numbers compared like a tuple,
but tuples can't do the arithmetic:
`(1, 0) + (1, -1)` gives `(1, 0, 1, -1)`, not `(2, -1)`.
`Cost` is a dataclass with:

- `frozen=True`: it's a value, like an `int`;
- `order=True`: `<` compares fields in order, like a tuple,
  so it works with `heapq` and `min`;
- `slots=True`: no per-object `__dict__`,
  smaller and faster, since there are many;
- `__add__`, `__sub__`, `__neg__`: component-wise arithmetic,
  needed for path costs, reduced costs and twin costs.

### `Arc`: mutable, compared by identity

`Arc` is the one class in the planning graph that changes:
its `flow` goes up and down every round.
It's a dataclass with `eq=False`,
so two arcs are equal only if they're the same object:

- two different arcs can have identical fields
  (both zero flow, same cost),
  and must still be different dict keys
  (`decompose` keeps a working copy of every arc's flow in a dict);
- comparing fields would compare `twin`,
  whose `twin` is the original arc,
  and recurse forever.

For the same reason, `twin` is left out of `repr`.

### Each class does one thing

- `MapParser` turns text into a `Network`, and nothing else.
- `Graph` knows the planning graph, not the algorithm that runs on it.
- `Planner` runs the algorithm; `Plan` is what it produces.
- `Simulation` replays a `Plan`, without knowing how it was made.
- `Occupancy` tracks positions and enforces capacity.
- `output.py` formats; nothing else prints.

Each can be tested on its own,
and each can be changed without touching the others:
a different planner only needs to produce a `Plan`.

### Typing

Every function and variable is typed,
and the project passes `mypy --strict`.
A few places where types shaped the code:

- `Arc.twin` is `Arc | None`,
  because an arc exists for a moment before its twin is created.
  `Arc.push` asserts it's set before using it.
- `Turn = dict[Drone, Occupiable]` is a **type alias**,
  a name for a type used in several places.
- `UNLIMITED` is typed as `Capacity`,
  so it can stand in for any real capacity.

## Benchmarks

Turn counts from `sh scripts/turns.sh`:

| map | drones | target | turns |
|---|---:|---:|---:|
| easy/01_linear_path | 2 | ≤ 6 | 4 |
| easy/02_simple_fork | 4 | ≤ 8 | 4 |
| easy/03_basic_capacity | 4 | ≤ 6 | 4 |
| medium/01_dead_end_trap | 5 | ≤ 12 | 8 |
| medium/02_circular_loop | 6 | ≤ 15 | 10 |
| medium/03_priority_puzzle | 5 | ≤ 12 | 6 |
| hard/01_maze_nightmare | 8 | ≤ 30 | 13 |
| hard/02_capacity_hell | 12 | ≤ 35 | 16 |
| hard/03_ultimate_challenge | 15 | ≤ 45 | 26 |
| challenger/01_the_impossible_dream | 25 | < 45 | 43 |

### Edge cases

Extra maps in [`tests/maps/edge/`](tests/maps/edge):

| map | what it checks | result |
|---|---|---|
| `unreachable_end.txt` | no route to end | error, exit 1 |
| `all_paths_blocked.txt` | every route blocked | error, exit 1 |
| `one_drone.txt` | a single drone | 2 turns |
| `many_drones.txt` | 1000 drones, 3 lanes | 335 turns |
| `restricted_bottleneck.txt` | restricted zone as the only way through | 5 turns |
| `head_on.txt` | the shortcut trap: needs a twin arc to reroute | 5 turns |

## Resources
