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

### The problem

Every drone has to find way across a web of interconnected zones
and do so as quickly as possible.
However, most zones and connections have a limited throughput,
usually 1 drone per location.
Finding the shortest path across this map is not enough.
If all drones take the single shortest route,
they queue behind each other.
The time they spend waiting
for the shortest path to be freed up
could possibly be slower than using a different route with more throughput
or even multipe routes that spread the drone load across each other

So the real question is:
**which set of routes, and how many drones on each,
gets the last drone home soonest?**

Luckily, there there exists a whole branch of study of interconnected nodes,
**graph theory**.
In graph theory, a problem of routing resources through a graph is called
a **flow problem**,
in particular a **minimum cost flow problem**,
since routes have a cost associated with them
(number of turns)
that should be kept at a minimum.

### Graph basics

To make it easier to talk about graphs,
here is a rundown of graph theory terms
and which part of fly_in they relate to:

- A **graph** is a set of **nodes** (here: zones)
  joined by **edges** (here: connections).
- In a **directed** graph every edge has a direction.
  A directed edge is called an **arc**,
  going from its **tail** to its **head**.
  The map's connections are undirected (a drone can fly either way),
  so every connection becomes two arcs, one per direction.
- An arc's **cost** (or weight) is what using it costs.
  Here: the turns it takes to enter the zone at its head.
- A **path** is a sequence of arcs, each starting where the last one ended.
  Its cost is the sum of its arcs' costs.
- An arc's **capacity** is how many units can use it at once.
  Here: how many drones a zone or connection can hold.
- A **flow** puts a number on every arc,
  how many units are using it,
  never more than its capacity.
  Every node except the **source** (start) and the **sink** (end)
  must have as much flow coming in as going out
  (**flow conservation**: drones don't appear or vanish mid-route).
- A **min-cost flow** is a flow of a given size
  whose total cost (flow × cost, summed over all arcs) is as small as possible.

A flow of size *k* through the map is exactly *k* routes that,
taken together,
respect every capacity.
That's why the problem fits.

### Modelling the map as a planning graph

The map's own structure can't be used directly,
for two reasons:

- capacities are on zones *and* connections,
  but flow capacity only exists on arcs
- connections are undirected.

[`graph.py`](src/fly_in/graph.py) builds a separate **planning graph**
that fixes both:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme-diagrams/03-node-splitting-dark.svg">
  <img alt="A zone split into IN and OUT halves, a connection turned into two arcs" src="docs/readme-diagrams/03-node-splitting.svg">
</picture>
-->

![A zone split into IN and OUT halves, a connection turned into two arcs](docs/readme-diagrams/03-node-splitting-dark.svg)

- **Every zone is split in two**,
  an IN half and an OUT half (a [`Node`](src/fly_in/graph.py) is a `(zone, side)` pair),
  joined by one arc `zone_in -> zone_out`
  with capacity `max_drones` and cost 0.
- **Every connection `a-b` becomes two arcs**,
  `a_out -> b_in` and `b_out -> a_in`,
  each with capacity `max_link_capacity`
  and the cost of entering the zone at its head.
- **Blocked zones are left out.**
  No arc leads into them, so no route can use them.
- **Start and end are uncapped**,
  but no zone can ever need to hold more than every drone,
  so their capacity is clamped to `nb_drones`.
- The **source** is `start_out`,
  the **sink** is `end_in`.

The **cost** of an arc is a [`Cost`](src/fly_in/cost.py);
a pair `(turns, priority)`,
turns to enter the head zone (2 for restricted, 1 otherwise),
and `-1` if the head zone is a priority zone, `0` if not.
Costs compare turns first,
then priority as a tie breaker.
That's how the priority zones get preferred,
without ever making a route slower to actually reach them.

With building the model out of the way
we can finally implement a solution for a min-cost flow.

### Successive shortest paths

The **Successive shortest paths** (SSP) algorithm is one such a solution,
and it is the one chosen for this project.
It works as follows:

1. find the cheapest path from source to sink
   that still has room on every arc,
1. send one more unit of flow along it,
1. repeat.

After *k* rounds, the flow is the cheapest possible flow of size *k*,
in other words the best set of *k* routes.

In more detail:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme-diagrams/05-ssp-loop-dark.svg">
  <img alt="The successive shortest paths loop" src="docs/readme-diagrams/05-ssp-loop.svg">
</picture>
-->

![The successive shortest paths loop](docs/readme-diagrams/05-ssp-loop-dark.svg)

The next sections will break this event loop down.

#### Dijkstra's algorithm

Finding the cheapest path is [`Planner.search`](src/fly_in/planning.py), using
**Dijkstra's algorithm**.
It keeps a priority queue (`heapq`) of nodes ordered by the cheapest cost found so far,
always expands the cheapest one,
and records for every node the arc it was reached by,
so the path can be walked back from the sink
([`_walk_back`](src/fly_in/planning.py)).

Dijkstra is fast (*O(E log V)*)
but only correct if no arc has a negative cost.
It assumes that once a node is the cheapest in the queue,
nothing found later can reach it more cheaply,
and a negative arc would break that.
We'll come back to that later

Two implementation details:

- Instead of updating a node's place in the heap when a cheaper route is found,
  the node is pushed again,
  and stale entries are skipped when popped
  (`if cost_to > best[node].cost_to: continue`).
- Heap entries are [`NodePq`](src/fly_in/planning.py) tuples
  `(cost, tie, node)`,
  where `tie` is a running counter,
  so two entries with the same cost are ordered by the counter
  and nodes themselves never have to be compared.

#### Residual capacity and twin arcs

An arc's **residual capacity** is the room it has left,
`capacity - flow`
([`Arc.residual`](src/fly_in/graph.py)).
The search only follows arcs with residual > 0.

Every arc gets a **twin** pointing the other way,
with capacity 0 and the negated cost
([`Graph._add_arc`](src/fly_in/graph.py)).
Pushing one unit along an arc
adds 1 to its flow and subtracts 1 from its twin's
([`Arc.push`](src/fly_in/graph.py)),
so a twin's residual is exactly the flow on the arc it mirrors.
Following a twin means
"take back one unit that an earlier route sent along this arc",
and it pays the arc's cost back.
The planning graph plus all twins with room left is the **residual graph**.

#### Undoing earlier choices

Without twins,
the first route found would be permanent,
and a greedy first choice can block every other route.
[`tests/maps/edge/head_on.txt`](tests/maps/edge/head_on.txt)
is built to show this:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme-diagrams/04-shortcut-trap-dark.svg">
  <img alt="The shortcut trap: round 1, round 2 taking a twin arc, and the two resulting lanes" src="docs/readme-diagrams/04-shortcut-trap.svg">
</picture>
-->

![The shortcut trap: round 1, round 2 taking a twin arc, and the two resulting lanes](docs/readme-diagrams/04-shortcut-trap-dark.svg)

- Round 1 finds the shortest route,
  `start-a-b-goal` (3 turns).
  It takes the shortcut `a-b`,
  and fills both `a` and `b` (capacity 1).
- Every other route has to go through `a` or `b`,
  so without twins the search would stop here:
  one lane, 4 drones, 3 + 3 = 6 turns.
- With twins, round 2 finds
  `start-q1-q2-b_in`, then the twin of `a_out -> b_in` back to `a_out`,
  then `p1-p2-goal`.
  It enters `b` from the other side,
  "un-sends" the flow on the shortcut,
  and continues on `a`'s other exit.
- The flow left on the arcs is now
  `start-a-p1-p2-goal` and `start-q1-q2-b-goal`
  (4 turns each),
  and nobody uses `a-b`.
  The two routes have swapped halves.
  4 drones on two lanes: 4 + 1 = 5 turns.

The search never had to know about "routes":
it found one path in the residual graph,
and the arithmetic on the arcs did the rerouting.
The two lanes only appear when the flow is read back
(see [From flow to lanes](#from-flow-to-lanes)).

#### Why the cheapest path on the residual gives the best lanes

The first run of Dijkstra is easy to understand.
It just finds the lowest cost (/shortest) path from start to finish.
The second run however is less straight forward.
As visible in the example map,
the "path" chosen by the path search is very long,
backtracks across an already in use arc
and doesn't even get used by drones in the end,
instead transforming the old lane
and yielding a new one.
What is going on

##### Augmenting paths, graph theory's diffs

The path a round finds isn't where a drone flies,
it's an **augmenting path**.
Augmenting path work the same as diffs in git:
+1 means an addition to an arc's flow (or a line's code),
-1 a subtraction.

##### The diff on the example map

Take the lanes before round 2 and after it
(IN and OUT halves folded into one node):

- **before:** `start-a-b-goal`, cost 3
- **after:** `start-a-p1-p2-goal` and `start-q1-q2-b-goal`, cost 4 + 4 = 8

Subtract before from after, arc by arc:

| arc | before | after | after - before |
|---|---|---|---|
| `start -> a` | 1 | 1 | 0, cancels |
| `a -> b` | 1 | 0 | **-1**, the twin `b -> a` |
| `b -> goal` | 1 | 1 | 0, cancels |
| `a -> p1` | 0 | 1 | **+1** |
| `p1 -> p2` | 0 | 1 | **+1** |
| `p2 -> goal` | 0 | 1 | **+1** |
| `start -> q1` | 0 | 1 | **+1** |
| `q1 -> q2` | 0 | 1 | **+1** |
| `q2 -> b` | 0 | 1 | **+1** |

Every node in what's left has one arc in and one arc out,
except `start` (one extra out) and `goal` (one extra in).
So the leftover arcs chain into a single path:

```text
start -> q1 -> q2 -> b -> a -> p1 -> p2 -> goal
```

That's exactly round 2's search path, twin included.
Its price is `1 + 1 + 1 - 1 + 1 + 1 + 1 = 5`,
which is `8 - 3`, the change in total cost.

##### The residual graph lists every diff

Each arc allows two single changes,
each only under one condition:

| change | allowed when | residual graph arc |
|---|---|---|
| +1 | flow < capacity (room left) | forward arc, cost `+w` |
| -1 | flow > 0 (a drone to take back) | twin, cost `-w` |

So the residual graph is the list of every single-arc change
currently allowed.
A saturated arc can't take +1 (its forward arc is gone)
but can still take -1 (its twin is there):
after round 1, `a -> b` is full,
so no diff can add a drone to it,
but round 2's diff takes its drone back.

A diff that adds a lane has to keep every node balanced,
except one extra unit out of `start` and into `goal`,
so its changes always chain into a `start -> goal` path
through the residual graph.

##### Why the search finds the best diff

1. Every diff that adds a lane is a `start -> goal` path
   in the residual graph,
   and every such path is a diff.
1. A path's price is how much more its result costs:
   `cost(path) = cost(after) - cost(before)`.
1. `cost(before)` is the same for every path,
   so the cheapest path leads to the cheapest result.

So Dijkstra isn't looking for a drone's route:
it picks the lowest-priced diff,
and applying it gives the cheapest set with one more lane.
On the example map there's only one diff to pick,
but on bigger maps the same rule chooses between many.

#### Negative costs and Johnson potentials

Twins have negative costs,
which is exactly what Dijkstra can't handle.
The fix is **Johnson potentials**:
give every node a number `h[node]`
and let the search use the **reduced cost**

```text
w'(u, v) = w(u, v) + h[u] - h[v]
```

instead of the real cost `w(u, v)`
([`Planner.reduced_cost`](src/fly_in/planning.py)).

Along any path from `x` to `y`,
every `h` in the middle is added once and subtracted once,
so the path's reduced cost is its real cost plus `h[x] - h[y]`.
That's the same shift for *every* path from `x` to `y`,
so the cheapest path stays the cheapest path.
Only the numbers on individual arcs change,
and the right potentials make all of them `>= 0`.

The right potentials turn out to be the distances from the last search:

- **Start:** `h = 0` everywhere.
  Before any flow, every twin has residual 0 (so it's invisible to the search)
  and every real arc costs `>= 0`,
  so the first search needs no correction at all.
- **After each search:** `h[v] += dist[v]`
  ([`Planner.update_potentials`](src/fly_in/planning.py)),
  where `dist` is the reduced distance the search found to each node.
  Dijkstra guarantees `dist[v] <= dist[u] + w'(u, v)` for every arc,
  which after the update means every reduced cost is still `>= 0`.
  For arcs *on* the shortest path, it's exactly 0,
  so their twins, which only just got room,
  also have reduced cost 0, not negative.

For example, after round 1 on the trap map,
`h[a_out] = 1` and `h[b_in] = 2`.
The twin `b_in -> a_out` costs -1,
so its reduced cost is `-1 + 2 - 1 = 0`.

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme-diagrams/07-johnson-potentials-dark.svg">
  <img alt="Potentials and reduced costs after round 1 on the trap map" src="docs/readme-diagrams/07-johnson-potentials.svg">
</picture>
-->

![Potentials and reduced costs after round 1 on the trap map](docs/readme-diagrams/07-johnson-potentials-dark.svg)

Two consequences in the code:

- The search does **not** stop when it reaches the sink.
  Every reachable node needs its final distance,
  or the next round could meet a negative reduced cost.
- `Cost` is a pair, so `h` is a pair too.
  Adding and subtracting pairs component by component
  and comparing them like tuples
  keeps all the steps above valid.
- If a reduced cost is ever negative anyway,
  the search raises instead of returning a wrong path.

This is cheaper than the alternative,
running Bellman-Ford (which handles negative costs, in *O(VE)*) every round.

#### From flow to lanes

After a round, the plan exists only as numbers on arcs.
[`Graph.decompose`](src/fly_in/graph.py) reads them back as routes:
starting at the source,
it follows any arc that still has flow left on a working copy,
uses up one unit,
and repeats until it reaches the sink.
That's one **lane**,
a [`Lane`](src/fly_in/lane.py) of zones.
It does this once per unit of flow leaving the source.

Flow conservation guarantees the walk never gets stuck:
every node except the sink has as much flow out as in,
so if a unit came in, one can leave.

> [!NOTE]
> **Lanes are never stored, only read back.**
> A search finds one connected path,
> `push` turns it into +1 and -1 on single arcs,
> and the path itself is forgotten.
> No lane is "the first one" or "the second one":
> the lanes are whatever routes the flow numbers allow,
> rebuilt from scratch after every round.
> That's why the shortcut trap needs no code for swapping halves.
> After round 2, `a -> b` holds 0 and its neighbours hold 1,
> so the only walks left are `start-a-p1-p2-goal` and `start-q1-q2-b-goal`.

#### How many lanes to use

More lanes isn't always better.
A long lane only helps if enough drones would otherwise queue on the short ones.
[`Plan.from_lanes`](src/fly_in/planning.py) scores a set of lanes:

- a lane of length *L* (restricted zones count 2)
  delivers its first drone on turn *L*,
  and one more every turn after that,
  so its *n*-th drone (from 0) lands on turn *L + n*;
- drones are handed out one at a time,
  each to the lane where it would land soonest
  (a heap of `(landing turn, lane)`);
- the plan's score is the turn the last drone lands.

A lane that would only make things slower simply never gets a drone.

[`Planner.run`](src/fly_in/planning.py) runs one SSP round at a time,
scores the lanes after every round,
and keeps the best plan seen.
On a tie, the plan with fewer lanes wins.
It stops when no more routes fit (the graph is **saturated**)
or after `nb_drones` lanes,
since more lanes than drones can't help.
That's what makes the algorithm adapt to each map:
a narrow map ends up with one lane,
a wide one with several,
without any special cases.

#### Why the cheapest flow is also the fastest

SSP minimizes total cost,
but the goal is the fewest turns.
For a fixed number of lanes *k*,
those are the same thing:
by turn *T*,
a lane of length *L* has delivered *T - L + 1* drones,
so *k* lanes together have delivered

```text
k(T + 1) - (L1 + L2 + ... + Lk)
```

The lanes with the smallest total length deliver the most drones by any turn.
SSP gives the cheapest *k* lanes for every *k*,
and the planner tries every *k*,
so the best plan is among the ones it scores.

#### Why drones never fly head-on

If one lane used a connection `a -> b`
and another used `b -> a`,
the two drones could meet in the middle.
In a min-cost flow, that can't happen:
removing one unit from both directions and swapping the lanes' ends
gives a valid flow that's cheaper by the cost of both arcs,
which contradicts it being the cheapest.
[`Graph.opposing_flows`](src/fly_in/graph.py)
checks this anyway after every round,
and the planner raises if it ever finds a pair.

#### Why the schedule is collision-free

Each drone follows its lane without stopping,
and drones on the same lane leave start one turn apart,
so they're always at different points of the lane.
That means each lane has at most one drone in any zone at any turn,
and the flow guarantees that no more lanes pass through a zone
than its capacity
(the `zone_in -> zone_out` arc),
and no more through a connection than its `max_link_capacity`.
So capacities hold on every turn, by construction.

Drones still **wait**,
but only at the start,
where capacity is unlimited:
a lane's *n*-th drone (from 0) leaves on turn *n + 1*.
Waiting anywhere else would block the drone behind it.

The simulation does not trust any of this.
It checks every rule on every turn,
and raises if one is ever broken
(see [The main loop](#the-main-loop-simulation)).

### Complexity

With *V* zones, *E* connections and *n* drones:

| step | cost |
|---|---|
| build the planning graph | *O(V + E)* |
| one Dijkstra search | *O(E log V)* |
| decompose *k* lanes | *O(k · E)* at worst |
| score *k* lanes for *n* drones | *O(n log k)* |
| SSP, at most *n* rounds | *O(n · (E log V + n·E))* at worst |
| simulation, *T* turns | *O(T · n)* |

In practice the number of rounds is limited by the graph's width,
not by *n*:
`many_drones.txt` routes 1000 drones in about 0.2 s,
because the graph saturates after 3 rounds.

**Memory:** the planning graph is *O(V + E)*
(two halves per zone, four arcs per connection with twins),
potentials *O(V)*,
the plan *O(n + total lane length)*,
and the turn log *O(T · n)*,
since every turn is kept until printing.

**Caching vs. recalculating:**
the graph is built once and updated in place;
potentials carry each search's result into the next
instead of rerunning Bellman-Ford;
a zone's neighbours are computed once
(`Network.adjacent` is a `cached_property`).
Lanes are recalculated from the flow every round,
which is cheap and avoids keeping two copies of the plan in sync.

## Code walkthrough

### Repository layout

```text
.
├── Makefile
├── pyproject.toml          project metadata, dependencies, tool config
├── uv.lock                 exact dependency versions
├── data/maps/              the subject's maps: easy/ medium/ hard/ challenger/
├── src/fly_in/
│   ├── __main__.py         command line entry point
│   ├── parser.py           map file -> Network
│   ├── model/              the parsed map (pydantic)
│   │   ├── occupiable.py   what zones and connections have in common
│   │   ├── zone.py         Zone, TerminalZone, ZoneType, ZoneAttribute, Location
│   │   ├── connection.py   Connection
│   │   ├── drones.py       Drone
│   │   └── network.py      Network: the whole map
│   ├── cost.py             Cost: (turns, priority)
│   ├── lane.py             Lane: one route
│   ├── graph.py            the planning graph: Node, Arc, Graph
│   ├── planning.py         Planner (SSP) and Plan
│   ├── occupancy.py        where every drone is right now
│   ├── simulation.py       the turn loop
│   ├── output.py           turn lines, colors, stats
│   └── logs.py             -v / -vv logging setup
├── tests/                  pytest suite + edge-case maps (not turned in)
├── scripts/turns.sh        turn count of every map
├── docs/
│   ├── readme-diagrams/    this README's diagrams (only the SVGs are turned in)
│   └── notes/              working notes (not turned in)
└── extras/fly_in_viz/      Tk replay window, a personal tool (not turned in)
```

The package lives under `src/`
(the **src layout**),
so tests and tools import the installed package
rather than whatever happens to be in the current directory.

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme-diagrams/06-module-layering-dark.svg">
  <img alt="Which module imports which" src="docs/readme-diagrams/06-module-layering.svg">
</picture>
-->

![Which module imports which](docs/readme-diagrams/06-module-layering-dark.svg)

Modules only import "downward":
`model` imports nothing else from the project,
`cost` only imports `model`,
`lane` imports `cost`,
`graph` imports those,
`planning` imports `graph`,
and so on up to `__main__`.
`cost.py` is its own module for exactly this reason:
`graph`, `lane` and `planning` all need `Cost`,
and putting it in any one of them would make the others import each other.

### The pipeline

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme-diagrams/01-pipeline-dark.svg">
  <img alt="Pipeline: map file, parser, network, graph, planner, plan, simulation, output" src="docs/readme-diagrams/01-pipeline.svg">
</picture>
-->

![Pipeline: map file, parser, network, graph, planner, plan, simulation, output](docs/readme-diagrams/01-pipeline-dark.svg)

[`__main__.main`](src/fly_in/__main__.py) runs the whole program
in five steps:

1. **Arguments and logging.**
   `-v` flags are counted and turned into a log level
   ([`Verbosity`](src/fly_in/logs.py)).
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
   One line per turn,
   colored if stdout is a terminal,
   then the stats at `-v`.

Expected failures (a bad map, an unreachable end)
are caught and printed as one line on stderr with exit code 1.
The full traceback is only shown at `-vv`.
Anything else is a bug and is left to crash loudly.

### Parsing

[`MapParser`](src/fly_in/parser.py) reads the file line by line.

- `_cleaned_data` opens the file with a `with` block
  (so it's always closed)
  and yields `(line number, text)` pairs,
  with comments and blank lines removed.
- Each line is dispatched on its keyword with `match`,
  using the [`Keyword`](src/fly_in/parser.py) enum.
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
  (see [Pydantic at the boundary](#pydantic-at-the-boundary)),
  and pydantic's errors are reworded into
  `ParseError("line N: cause")`.
- Once every line is read,
  `_build_network` checks the required lines are present
  and builds the `Network`,
  whose own validator rejects zones that no connection touches.

### The model

[`model/`](src/fly_in/model/__init__.py) is the map, as data:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme-diagrams/02-model-classes-dark.svg">
  <img alt="Class diagram of the model: Occupiable, Zone, TerminalZone, Connection, Network and friends" src="docs/readme-diagrams/02-model-classes.svg">
</picture>
-->

![Class diagram of the model: Occupiable, Zone, TerminalZone, Connection, Network and friends](docs/readme-diagrams/02-model-classes-dark.svg)

- [`Occupiable`](src/fly_in/model/occupiable.py):
  an abstract base class for anything a drone can be in,
  which is a name and a `capacity`.
- [`Zone`](src/fly_in/model/zone.py):
  a name, a [`Location`](src/fly_in/model/zone.py) (x, y)
  and a [`ZoneAttribute`](src/fly_in/model/zone.py)
  (type, color, `max_drones`).
  Its capacity is `max_drones`.
- [`TerminalZone`](src/fly_in/model/zone.py):
  a `Zone` whose capacity is always unlimited,
  used for start and end.
- [`ZoneType`](src/fly_in/model/zone.py):
  an enum of the four zone types,
  which also answers the questions the rest of the code asks about a type:
  `cost`, `is_passable`, `is_preferred`.
- [`Connection`](src/fly_in/model/connection.py):
  a name, exactly two zones (a `frozenset`) and `max_link_capacity`,
  plus `connected_to(zone)` for the zone at the other end.
- [`Drone`](src/fly_in/model/drones.py):
  just an id, printed as `D<id>`.
- [`Network`](src/fly_in/model/network.py):
  all of the above,
  plus `adjacent`, each zone's neighbours.

### Planning

[`graph.py`](src/fly_in/graph.py) and [`planning.py`](src/fly_in/planning.py)
implement the algorithm described above:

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

### The main loop: simulation

[`Simulation`](src/fly_in/simulation.py) replays the plan.

First, [`flights`](src/fly_in/simulation.py) turns the plan into one
`Flight` per drone:
its lane,
and the turn it leaves start
(drones are sent in id order, and a lane's *n*-th drone, counting from 0, leaves on turn *n + 1*).

Then `run` calls `step` once per turn
until every drone has reached the end of its lane.
Each `step`:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme-diagrams/09-simulation-turn-dark.svg">
  <img alt="One simulation turn: decide moves, check links, commit, advance" src="docs/readme-diagrams/09-simulation-turn.svg">
</picture>
-->

![One simulation turn: decide moves, check links, commit, advance](docs/readme-diagrams/09-simulation-turn-dark.svg)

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
   with [`Occupancy.move_all`](src/fly_in/occupancy.py).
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

### Occupancy

[`Occupancy`](src/fly_in/occupancy.py) is where every drone is right now:
a mapping from each `Drone` to the zone or connection it's in,
plus a count per place,
so `has_room(place)` doesn't have to scan every drone.

### Output and stats

[`output.py`](src/fly_in/output.py)
turns each turn's moves into `D<id>-<place>` sorted by drone id
(`format_turn`),
paints them (`paint`),
and computes the secondary metrics (`stats`, `Stats`).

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
