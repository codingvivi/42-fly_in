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
| `-v` | map summary, the chosen plan, each zone's and connection's occupancy after every turn, and end-of-run stats |
| `-vv` | everything above, plus every parsed line, the planning graph, each round's augmenting path and lanes, which drones each lane sends, where the fleet is after every turn, who departed and landed (against the planned turn), and the full traceback on errors |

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
INFO __main__: turn 1 zones: fast_junction 1/2
INFO __main__: turn 1 links: start-fast_junction 1/1 (full), start-slow_path1 1/1 (full)
D1-fast_path D2-fast_junction D3-slow_path1 D5-start-slow_path1
INFO __main__: turn 2 zones: fast_junction 1/2, fast_path 1/1 (full), slow_path1 1/1 (full)
INFO __main__: turn 2 links: fast_junction-fast_path 1/1 (full), start-fast_junction 1/1 (full), start-slow_path1 1/1 (full)
D1-merge_point D2-fast_path D3-slow_path2 D4-fast_junction D5-slow_path1
INFO __main__: turn 3 zones: fast_junction 1/2, fast_path 1/1 (full), merge_point 1/3, slow_path1 1/1 (full), slow_path2 1/1 (full)
INFO __main__: turn 3 links: fast_junction-fast_path 1/1 (full), fast_path-merge_point 1/1 (full), slow_path1-slow_path2 1/1 (full), start-fast_junction 1/1 (full)
D1-goal D2-merge_point D3-merge_point D4-fast_path D5-slow_path2
INFO __main__: turn 4 zones: fast_path 1/1 (full), merge_point 2/3, slow_path2 1/1 (full)
INFO __main__: turn 4 links: fast_junction-fast_path 1/1 (full), fast_path-merge_point 1/1 (full), merge_point-goal 1/2, slow_path1-slow_path2 1/1 (full), slow_path2-merge_point 1/1 (full)
D2-goal D3-goal D4-merge_point D5-merge_point
INFO __main__: turn 5 zones: merge_point 2/3
INFO __main__: turn 5 links: fast_path-merge_point 1/1 (full), merge_point-goal 2/2 (full), slow_path2-merge_point 1/1 (full)
D4-goal D5-goal
INFO __main__: turn 6 zones: none
INFO __main__: turn 6 links: merge_point-goal 2/2 (full)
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

- Zones are painted in their map color.
  Colors are free-form words in the map format,
  so the known names
  (`red`, `blue`, `gold`, `crimson`, ...)
  map to 256-color ANSI codes in [`output.py`](src/fly_in/output.py),
  and unknown ones are printed uncolored instead of failing.
  `rainbow` gets one color per letter.
- Drones on a connection toward a restricted zone are dimmed.
- Color is only used when stdout is a terminal,
  not when stdout is piped or redirected
  (`sys.stdout.isatty()`).
- With `-v`, every turn line is followed by the zone states:
  each occupied zone and each connection used that turn,
  against its capacity, marked `(full)` when nothing more fits,
  for example `turn 1 zones: junction 2/2 (full)`.
  Zone names keep their map color when stderr is a terminal.
- Stats are printed when passing `-v`.
- Planning trace is shown with `-vv`.

![screenshot: colored output of a hard map](docs/20261212_23h41m09s_grim.png)

## Algorithm and implementation strategy


The full description,
with worked examples and all graph theory terms explained,
is in [docs/algorithm.md](docs/algorithm.md).

**TL;DR:**

Every zone on the map is split into an IN and an OUT half,
which are joined by an arc that carries the zone's capacity.
Every connection becomes arcs costing `(turns, priority)`.

Everything is preplanned before flight as min-cost flow,
solved with **successive shortest paths**:
each round, Dijkstra with Johnson potentials finds the cheapest augmenting path
in the residual graph and adds one lane,
rerouting earlier lanes through twin arcs when that's cheaper.
After every round the lanes are read back from the flow and scored in turns,
and the best plan is kept and replayed turn by turn by the simulation.

## Code walkthrough

A module-by-module tour of the code is in [docs/code-walkthrough.md](docs/code-walkthrough.md).

## Design decisions

Why the classes look the way they do (Pydantic, frozen models, `Occupiable`, enums, ...) is explained in [docs/design-decisions.md](docs/design-decisions.md).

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

Extra maps in [`data/maps/edge/`](data/maps/edge):

| map | what it checks | result |
|---|---|---|
| `no_route/unreachable_end.txt` | no route to end | error, exit 1 |
| `no_route/all_paths_blocked.txt` | every route blocked | error, exit 1 |
| `one_drone.txt` | a single drone | 2 turns |
| `many_drones.txt` | 1000 drones, 3 lanes | 335 turns |
| `restricted_bottleneck.txt` | restricted zone as the only way through | 5 turns |
| `head_on.txt` | the shortcut trap: needs a twin arc to reroute | 5 turns |

## Resources
Relevant resources I used when deciding on algorithms,
implementing
and debugging:

### References

1. Y. Nanda, “A\* vs. Dijkstra: A visual guide to why a ‘sense of direction’ matters,” *Medium*, Aug. 13, 2025. Accessed: Sep. 19, 2026. [Online]. Available: <https://medium.com/@nanda.yugandhar/a-vs-dijkstra-a-visual-guide-to-why-a-sense-of-direction-matters-ef9378d71a53>
2. F. E. Szabo, “M,” in *The Linear Algebra Survival Guide*. Boston, MA, USA: Academic Press, 2015, pp. 219–233, doi: [10.1016/B978-0-12-409520-5.50020-5](https://doi.org/10.1016/B978-0-12-409520-5.50020-5).
3. Elsevier, “Manhattan distance – an overview,” *ScienceDirect Topics*. Accessed: Sep. 19, 2026. [Online]. Available: <https://www.sciencedirect.com/topics/mathematics/manhattan-distance>
4. R. Stern, “Multi-agent path finding – An overview,” in *Artificial Intelligence: 5th RAAI Summer School, Tutorial Lectures*, G. S. Osipov, A. I. Panov, and K. S. Yakovlev, Eds., Lecture Notes in Computer Science, vol. 11866. Cham, Switzerland: Springer, 2019, pp. 96–115, doi: [10.1007/978-3-030-33274-7_6](https://doi.org/10.1007/978-3-030-33274-7_6).
5. S. Koenig, “Multi-agent path finding and its applications,” invited talk presented at the *Int. Conf. Automated Planning and Scheduling (ICAPS)*, 2022. [Online Video]. Available: <https://www.youtube.com/watch?v=BX4U5B_vx5c>. Accessed: Sep. 19, 2026.
6. R. Stern *et al.*, “Multi-agent pathfinding: Definitions, variants, and benchmarks,” in *Proc. Int. Symp. Combinatorial Search (SoCS)*, Napa, CA, USA, Jul. 2019, vol. 10, no. 1, pp. 151–158, doi: [10.1609/socs.v10i1.18510](https://doi.org/10.1609/socs.v10i1.18510).
7. Computerphile and M. Pound, *Dijkstra's Algorithm – Computerphile*. (Jan. 4, 2017). Accessed: Sep. 19, 2026. [Online Video]. Available: <https://www.youtube.com/watch?v=GazC3A4OQTE>
8. Computerphile and M. Pound, *A\* (A Star) Search Algorithm – Computerphile*. (Feb. 15, 2017). Accessed: Sep. 19, 2026. [Online Video]. Available: <https://www.youtube.com/watch?v=ySN5Wnu88nE>
9. L. Velden, “The A\* algorithm,” Technische Universität München, 2014. Accessed: Sep. 19, 2026. [Online]. Available: <https://algorithms.discrete.ma.tum.de/graph-algorithms/spp-a-star/index_en.html>
10. L. Velden, “Dijkstra's algorithm,” Technische Universität München, 2013. Accessed: Sep. 19, 2026. [Online]. Available: <https://algorithms.discrete.ma.tum.de/graph-algorithms/spp-dijkstra/index_en.html>
11. andrewdotn, “Answer to ‘Do files get closed during an exception exit?’,” *Stack Overflow*, Jul. 11, 2013. Accessed: Aug. 16, 2026. [Online]. Available: <https://stackoverflow.com/a/17584476>
12. The Molecular Sciences Software Institute (MolSSI), “File parsing,” *Python Scripting for Computational Molecular Science*. Accessed: Aug. 16, 2026. [Online]. Available: <https://education.molssi.org/python_scripting_cms/02-file_parsing/index.html>
13. A. Kaldewaij, *Programming: The Derivation of Algorithms* (Prentice Hall International Series in Computer Science). New York, NY, USA: Prentice Hall, 1990, reprinted 1992.
14. “Minimum-cost flow,” *Algorithms for Competitive Programming*, Sep. 18, 2026. Accessed: Oct. 14, 2026. [Online]. Available: <https://cp-algorithms.com/graph/min_cost_flow.html>
15. GeeksforGeeks, “Bellman–Ford algorithm,” *GeeksforGeeks*. Accessed: Oct. 23, 2026. [Online]. Available: <https://www.geeksforgeeks.org/dsa/bellman-ford-algorithm-dp-23/>
16. GeeksforGeeks, “Johnson's algorithm for all-pairs shortest paths,” *GeeksforGeeks*. Accessed: Oct. 23, 2026. [Online]. Available: <https://www.geeksforgeeks.org/dsa/johnsons-algorithm/>


### AI Usage
Claude Opus 5.5 was used for:
- Helping me understand SSP for MCF
  since none of the peers I talked to seemed to have heard of it
- Writing some of the tests towards the end of the project
- Writing docstrings
- Writing a first draft of the README
- Converting my references into markdown
  and filling out some missing information
- Proofreading some of my README text
- Generating some of the diagram code.
  I learned PlantUML during this project,
  comparing it with Mermaid.js and D2
  (both of which I had used before)
  to choose a tool for future projects.
  After a while I had enough of writing diagramming languages,
  at least for Fly-in.
