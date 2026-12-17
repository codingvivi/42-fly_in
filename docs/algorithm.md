# Algorithm and implementation strategy

## The problem

Every drone has to find its way across a web of interconnected zones
and do so as quickly as possible.
However, most zones and connections have a limited throughput,
usually 1 drone per location.
Finding the shortest path across this map is not enough.
If all drones take the single shortest route,
they queue behind each other.
Waiting for the shortest path to free up
can take longer than using a different route with more throughput,
or several routes that share the load.

So the real question is:
**which set of routes, and how many drones on each,
gets the last drone home soonest?**

Luckily, there exists a whole field that studies networks like this:
**graph theory**.
In graph theory, a problem of routing resources through a graph is called
a **flow problem**,
in particular a **minimum cost flow problem**,
since routes have a cost associated with them
(number of turns)
that should be kept at a minimum.

## Graph basics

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

## Modelling the map as a planning graph

The map's own structure can't be used directly,
for two reasons:

- capacities are on zones *and* connections,
  but flow capacity only exists on arcs
- connections are undirected.

[`graph.py`](../src/fly_in/graph.py) builds a separate **planning graph**
that fixes both:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="readme-diagrams/03-node-splitting-dark.svg">
  <img alt="A zone split into IN and OUT halves, a connection turned into two arcs" src="readme-diagrams/03-node-splitting.svg">
</picture>
-->

![A zone split into IN and OUT halves, a connection turned into two arcs](readme-diagrams/03-node-splitting-dark.svg)

- **Every zone is split in two**,
  an IN half and an OUT half (a [`Node`](../src/fly_in/graph.py) is a `(zone, side)` pair),
  joined by one arc `zone_in -> zone_out`
  with capacity `max_drones` and cost 0.
- **Every connection `a-b` becomes two arcs**,
  `a_out -> b_in` and `b_out -> a_in`,
  each with capacity `max_link_capacity`
  and the cost of entering the zone at its head.
- **Blocked zones are left out.**
  No arc leads into them, so no route can use them.
- **Every zone's capacity is clamped to `nb_drones`**,
  since no zone can ever need to hold more than every drone.
  This matters for start and end, which are uncapped.
- The **source** is `start_out`,
  the **sink** is `end_in`.

The **cost** of an arc is a [`Cost`](../src/fly_in/cost.py);
a pair `(turns, priority)`,
turns to enter the head zone (2 for restricted, 1 otherwise),
and `-1` if the head zone is a priority zone, `0` if not.
Costs compare turns first,
then priority as a tie breaker.
That's how the priority zones get preferred,
without ever making a route slower to actually reach them.

With building the model out of the way
we can finally implement a solution for a min-cost flow.

## Successive shortest paths

The **Successive shortest paths** (SSP) algorithm is one such solution,
and it is the one chosen for this project.
It works as follows:

1. find the cheapest path from source to sink
   that still has room on every arc,
1. send one more unit of flow along it,
1. repeat.

After *k* rounds, the flow is the cheapest possible flow of size *k*,
in other words the *k* routes with the lowest total cost.

In more detail:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="readme-diagrams/05-ssp-loop-dark.svg">
  <img alt="The successive shortest paths loop" src="readme-diagrams/05-ssp-loop.svg">
</picture>
-->

![The successive shortest paths loop](readme-diagrams/05-ssp-loop-dark.svg)

The next sections will break this loop down.

### Dijkstra's algorithm

Finding the cheapest path is [`Planner.search`](../src/fly_in/planning.py), using
**Dijkstra's algorithm**.
It keeps a priority queue (`heapq`) of nodes ordered by the cheapest cost found so far,
always expands the cheapest one,
and records for every node the arc it was reached by,
so the path can be walked back from the sink
([`_walk_back`](../src/fly_in/planning.py)).

Dijkstra is fast (*O(E log V)*)
but only correct if no arc has a negative cost.
It assumes that once a node is the cheapest in the queue,
nothing found later can reach it more cheaply,
and a negative arc would break that.
We'll come back to that later.

#### Implementation detail notes

- Instead of updating a node's place in the heap when a cheaper route is found,
  the node is pushed again,
  and stale entries are skipped when popped
  (`if cost_to > best[node].cost_to: continue`).
- Heap entries are [`NodePq`](../src/fly_in/planning.py) tuples
  `(cost, tie, node)`,
  where `tie` is a running counter,
  so two entries with the same cost are ordered by the counter
  and nodes themselves never have to be compared.

### Residual capacity and twin arcs

An arc's **residual capacity** is the room it has left,
`capacity - flow`
([`Arc.residual`](../src/fly_in/graph.py)).
The search only follows arcs with residual > 0.

Every arc gets a **twin** pointing the other way,
with capacity 0 and the negated cost
([`Graph._add_arc`](../src/fly_in/graph.py)).
Pushing one unit along an arc
adds 1 to its flow and subtracts 1 from its twin's
([`Arc.push`](../src/fly_in/graph.py)),
so a twin's residual is exactly the flow on the arc it mirrors.
Following a twin means
"take back one unit that an earlier route sent along this arc",
and it pays the arc's cost back.
The planning graph plus all twins with room left is the **residual graph**.

### Undoing earlier choices

Without twins,
the first route found would be permanent,
and a greedy first choice can block every other route.
[`data/maps/edge/head_on.txt`](../data/maps/edge/head_on.txt)
is built to show this:

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="readme-diagrams/04-shortcut-trap-dark.svg">
  <img alt="The shortcut trap: round 1, round 2 taking a twin arc, and the two resulting lanes" src="readme-diagrams/04-shortcut-trap.svg">
</picture>
-->

![The shortcut trap: round 1, round 2 taking a twin arc, and the two resulting lanes](readme-diagrams/04-shortcut-trap-dark.svg)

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
(see [From flow to lanes](#decomposition---from-flow-to-lanes)).

### Why the cheapest path on the residual gives the best lanes

The first run of Dijkstra is easy to understand.
It just finds the lowest-cost (shortest) path from start to finish.
The second run however is less straightforward.
As visible in the example map,
the "path" chosen by the path search is very long,
backtracks across an already in use arc
and doesn't even get used by drones in the end,
instead transforming the old lane
and creating a new one.
What's going on?

#### Augmenting paths, graph theory's diffs

The graph after round 1 is a residual graph.
It lists every change in flow that's possible,
of which there are two per arc:

| change | allowed when | residual graph arc |
|---|---|---|
| +1 | flow < capacity (room left) | forward arc, cost `+w` |
| -1 | flow > 0 (a drone to take back) | twin, cost `-w` |

The path found by Dijkstra on such a graph isn't where a drone flies,
it's an **augmenting path**.
Augmenting paths work the same as diffs in git.
+1 means an addition to an arc's flow (like an added line in a git diff),
-1 a subtraction,
the augmenting path itself is akin to the whole list of changes,
the whole diff.
Add the augmenting path to a graph to get the changed one,
subtract the path from the changed one to get the original one.

A saturated arc can't take +1,
but it can still take -1, because its twin is there.
After round 1, `a -> b` is full,
so no augmentation can add a drone to it,
but round 2's diff takes its drone back.

An augmentation that adds a lane has to keep every node balanced,
except one extra unit out of `start` and into `goal`,
so its changes always chain into a `start -> goal` path
through the residual graph.

Applying a shortest path search like Dijkstra to a residual graph thus finds not an actual route
but the lowest cost changes that add another lane of throughput to it,
if such a change is possible.
This change is applied to the residual graph,
yielding a new iteration of it,
now with an extra lane of flow.

### Negative costs and Johnson potentials

Twins have negative costs,
and Dijkstra can't handle negative numbers.
The fix is **Johnson potentials**.
They give every node a number `h[node]`
and let the search use the **reduced cost**

$$
w'(u, v) = w(u, v) + h[u] - h[v]
$$


instead of the real cost `w(u, v)`
([`Planner.reduced_cost`](../src/fly_in/planning.py)),
where:

- $w(u, v)$ is the real cost of the arc $u \to v$ (`arc.cost`)
- $w'(u, v)$ is its reduced cost, the one the search uses
- $h[u]$ is node $u$'s potential

A reduced cost is never negative (0 at the lowest),
and the cheapest path stays the cheapest.
For a more detailed explanation, see [the Johnson potentials notes](notes/johnson-potentials.pdf).

<!--
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="readme-diagrams/07-johnson-potentials-dark.svg">
  <img alt="Potentials and reduced costs after round 1 on the trap map" src="readme-diagrams/07-johnson-potentials.svg">
</picture>
-->

![Potentials and reduced costs after round 1 on the trap map](readme-diagrams/07-johnson-potentials-dark.svg)

#### Implementation details
- The search does **not** stop when it reaches the sink.
  Every reachable node needs its final distance,
  or the next round could meet a negative reduced cost
  (see the impossible case in section 3 of [the Johnson potentials notes](notes/johnson-potentials.pdf)).
- If a reduced cost is ever negative anyway,
  the search raises instead of returning a wrong path.

This should be faster than the alternative,
running Bellman-Ford (which handles negative costs, in *O(VE)*) every round.

### Decomposition - from flow to lanes

After a round, all that's left is a flow number on each arc.
[`Graph.decompose`](../src/fly_in/graph.py) creates routes from them.
Starting at the source,
it follows any arc that still has flow left on a working copy,
uses up one unit,
and repeats until it reaches the sink.
That's one **lane**,
a [`Lane`](../src/fly_in/lane.py) of zones.
It does this once per unit of flow leaving the source.

### Scoring - How many lanes to use

A long lane only helps if enough drones would otherwise queue on the short ones.
[`Plan.from_lanes`](../src/fly_in/planning.py) figures out which balance to strike
by *scoring* a set of lanes.

- a lane of length *L* (restricted zones count 2)
  delivers its first drone on turn *L*,
  and one more every turn after that,
  so its *n*-th drone (from 0) lands on turn *L + n*;
- drones are handed out one at a time,
  each to the lane where it would land soonest
  (a heap of `(landing turn, lane)`);
- the plan's score is the turn the last drone lands.

A lane that would only make things slower simply never gets a drone.

[`Planner.run`](../src/fly_in/planning.py) runs one SSP round at a time,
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


### Why the schedule is collision-free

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
It checks every zone and connection capacity on every turn,
and raises if one is ever exceeded
(see [The main loop](code-walkthrough.md#the-main-loop-simulation)).

## Complexity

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
