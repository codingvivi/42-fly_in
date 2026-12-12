# Design decisions

The subject asks for a fully object-oriented project
that passes `mypy` and `flake8`.
This document explains the main choices behind the classes,
for readers who haven't used these tools much.

## A few terms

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

## Pydantic at the boundary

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
- `Capacity` is defined once in [`occupiable.py`](../src/fly_in/model/occupiable.py)
  and reused for both `max_drones` and `max_link_capacity`,
  since they're the same concept under two names.

## Frozen model classes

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

## `drone.location`, not `location.drone`

There are two ways to record where drones are:
each zone keeps a set of the drones in it,
or each drone is mapped to the place it's in.
This project does the second,
in a separate [`Occupancy`](../src/fly_in/occupancy.py) object.

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="readme-diagrams/08-drone-to-place-dark.svg">
  <img alt="Occupancy maps each drone to its place, versus zones holding sets of drones" src="readme-diagrams/08-drone-to-place.svg">
</picture>
-->

![Occupancy maps each drone to its place, versus zones holding sets of drones](readme-diagrams/08-drone-to-place-dark.svg)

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

## `Occupiable`: one interface for zones and connections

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

## Enums that carry behaviour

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

## NamedTuples for small result types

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

## `Cost` instead of a plain tuple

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

## `Arc`: mutable, compared by identity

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

## Each class does one thing

- `MapParser` turns text into a `Network`, and nothing else.
- `Graph` knows the planning graph, not the algorithm that runs on it.
- `Planner` runs the algorithm; `Plan` is what it produces.
- `Simulation` replays a `Plan`, without knowing how it was made.
- `Occupancy` tracks positions and enforces capacity.
- `output.py` formats; nothing else prints.

Each can be tested on its own,
and each can be changed without touching the others:
a different planner only needs to produce a `Plan`.

## Typing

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
