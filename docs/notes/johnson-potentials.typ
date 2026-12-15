#set heading(numbering: (..n) => {
  let nums = n.pos()
  if nums.len() > 1 { numbering("1.1", ..nums.slice(1)) }
})
= Johnson potentials

$
  w'(u,v) = w(u,v) + h(u) - h(v)
$

where:
  - $w'()$ is the *new weight* between the two nodes passed
  - $w()$ is the *old weight* between the two nodes passed
  - *weights* are the numbers on the edges, ```python arc.cost```
  - $h()$ is the potential to a node
  - *potential* is the cheapest path to a node from the source
  - $u, v$ are nodes connected by an arc

== Why does this work?

Due to additions being undone along a path
every path says the same in overall cost.

For:

  - $x$ being the starting node
  - $y$ being the end node

Add up $w'$ along a path $x -> a -> b -> y$:

$
     & w'(x,a) + w'(a,b) + w'(b,y) \
  =  & w(x,a) + h(x) - cancel(h(a)) \
  "" + & w(a,b) + cancel(h(a)) - cancel(h(b)) \
  "" + & w(b,y) + cancel(h(b)) - h(y) \
  =  & w(x,a) + w(a,b) + w(b,y) + h(x) - h(y)
$

- every inner $h$ shows up once with $+$ and once with $-$, so they cancel
- only $h(x) - h(y)$ is left over
- every path from $x$ to $y$ gets shifted by that same amount
- ranking of paths doesn't change: the cheapest path with $w'$ is
  the cheapest path with $w$

== Why reduced costs are never negative

$h(v)$ is the *cheapest* way to reach $v$.
Going to $u$ the cheapest way and then along $u -> v$ is
one way to reach $v$, so it can't beat the cheapest:

$
            & h(u) + w(u,v) >= h(v) \
  <==> quad & w(u,v) + h(u) - h(v) >= 0 \
  <==> quad & w'(u,v) >= 0
$

- $w'(u,v) = 0$: the arc is a cheapest way into $v$,
  $h(v)$ is equal to $h(u)$ plus the arc in between them
- $w'(u,v) > 0$: the arc is a worse way into $v$,
  $h(u)$ is smaller
- $w'(u,v) < 0$: the arc would beat the cheapest, impossible



== Example: the shortcut trap after round 1

$h("a_out") = 1$, $h("b_in") = 2$, $h("q2_out") = 2$.

#table(
  columns: 4,
  align: (left, center, left, left),
  [*arc*], [*$w$*], [*$w' = w + h(u) - h(v)$*], [*meaning*],
  [`a_out -> b_in`], [$1$], [$1 + 1 - 2 = 0$], [cheapest way into `b`],
  [`q2_out -> b_in`], [$1$], [$1 + 2 - 2 = 1$], [one turn worse],
  [`b_in -> a_out` (twin)], [$-1$], [$-1 + 2 - 1 = 0$], [new twin, not negative],
)

